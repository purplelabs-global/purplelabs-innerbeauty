# 이너뷰티 레이더
1. GitHub 새 저장소에 이 폴더를 올립니다.
2. Settings → Secrets → Actions: `ANTHROPIC_API_KEY` 등록
3. Settings → Pages: Branch `main` / Folder `/docs`
4. Actions 탭에서 `daily-collect`를 수동 실행(Run workflow) → 이후 매일 한국시간 07:00 자동 실행
로컬 테스트: `pip install -r requirements.txt && ANTHROPIC_API_KEY=... python collect.py`, 이후 `cd docs && python -m http.server`
