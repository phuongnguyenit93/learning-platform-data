# STEP_4_NEW — PRIME ONLY: Viết Knowledge local và đồng bộ trạng thái

## Mục tiêu

STEP 3 NEW đã tạo cấu trúc Knowledge đầy đủ theo ngôn ngữ trong chính module
(`--lang vi` mặc định; dùng cùng một `--lang` ở STEP 3 và STEP 4):
`content/knowledge/<lang>/{menu.yml,menu-level-1-slug.yml,menu-detail-status.yml,
<index>.<chapter-slug>/<lesson-slug>.{yml,md}}`.

**Schema STEP 3 NEW:** YAML bài học chỉ có `menuLevel1`, `menuLevel2`,
`status`; không có `note.yml`, `topic`, `specialNote`. Để Worker có đủ ngữ
cảnh, **Prime trực tiếp đọc ba giá trị SERVICE_NAME, SERVICE_NAME_DESCRIBE,
SPECIAL_NOTE từ module-info.json và gửi nguyên nội dung cho Worker ở mỗi
lượt giao bài**. Không gửi file metadata, không yêu cầu Worker tự đọc metadata.

**STEP 4 NEW không PREPARE lại file, không dùng Google Sheets, không gọi Gradle,
không tạo rowXX/manifest hay nội dung Summary.** Chỉ giao Worker viết
Markdown cho từng bài, sau đó cập nhật `status: WRITTEN` trong YAML của bài.
Prime chỉ chạy `refresh_menu_status.py` khi **bắt đầu phiên / được resume /
sau restart** để đồng bộ `menu-detail-status.yml` làm queue, và **một lần nữa
ở cuối STEP 4** (kèm `--verify`) khi toàn bộ bài đã xong; **không chạy
`refresh_menu_status.py` sau từng bài lẻ trong lúc rolling dispatch**. QA Knowledge
chuyên sâu là STEP 6 NEW. Dù STEP 5 NEW theo thiết kế độc lập sau STEP 3 NEW,
**trong phiên chạy STEP 4 NEW, kết thúc STEP 4 là DỪNG (END) — Prime tuyệt đối
không được tự ý chuyển sang STEP 5 NEW, STEP 6 NEW hay STEP nào khác**.

**Bộ STEP_4.md và worker/STEP_4_WORKER.md cũ giữ nguyên cho workflow legacy**.
Khi chạy workflow NEW, các chỉ dẫn legacy về Sheet/J3/rowXX/Gradle không được
áp dụng cho tài liệu Knowledge mới; không tự chuyển sang STEP 5 legacy.

## 0. Prime preflight

1. Đọc `GENERAL_AGENT_RULES.md`, toàn bộ `rules/`,
   `STEP_4_NEW.md`, `worker/STEP_4_WORKER_NEW.md`; giới hạn pool
   **NORMAL tối đa 3**, SPECIAL chỉ N do người dùng chỉ rõ, ưu tiên Worker
   SLEEPING và một bài/Worker/lượt. Theo dõi ownership, QA/readback, BLOCKER.
2. Xác định duy nhất `<MODULE_LOCATION>` nằm trong `learning-platform-data/module/`,
   có `module_activate.json.isModule = true` và `module-info.json`. Xác nhận
   `MODULE_LANGUAGE.VALUE` có ngôn ngữ được giao. **Prime** lấy nguyên giá trị
   `SERVICE_NAME.VALUE`, `SERVICE_NAME_DESCRIBE.VALUE` và `SPECIAL_NOTE.VALUE`
   **từ module-info.json của chính module**. Không lấy từ `master.json`,
   `note.yml` hoặc suy từ tên thư mục. `SPECIAL_NOTE.VALUE` có thể rỗng hoặc
   nhiều dòng; giữ nguyên văn, không tự tóm tắt.
3. Đảm bảo `script/module-generate/step3/generate_menu_detail.py` đã chạy: tồn tại `menu-detail-status.yml`,
   đủ chapter và đủ cặp `<slug>.yml` / `<slug>.md`.
4. **Chỉ lúc bắt đầu phiên, khi được resume hoặc sau khi Prime restart:**
   chạy refresh `--dry-run` để kiểm tra cấu trúc, sau đó chạy refresh thật
   kèm `--pending-queue` để đồng bộ `menu-detail-status.yml` từ các `<lesson>.yml`
   trước đó và lấy **đúng danh sách đường dẫn `INFO`/`MARKDOWN` tuyệt đối thật trên đĩa**
   cho mọi bài `PENDING` (tránh tự ghép chuỗi dẫn tới thiếu prefix `<N>.` hoặc
   thiếu `<ABSOLUTE_MODULE_LOCATION>/content/knowledge/<lang>/`). Không chạy
   refresh lại sau từng bài Worker hoàn thành khi đang chạy liên tục; không tự
   reset bài đã viết.

## 1. Lệnh Python (chạy ở `learning-platform-data`)

```powershell
# Kiểm tra toàn bộ cấu trúc và xem số status cần cập nhật (không ghi file).
python script/module-generate/step4/refresh_menu_status.py --module "module/platform/development/programming/paradigm/data-oriented" --lang vi --dry-run

# Đồng bộ status từ YAML bài học vào menu-detail-status.yml và xuất queue đường dẫn thật cho các bài PENDING.
python script/module-generate/step4/refresh_menu_status.py --module "module/platform/development/programming/paradigm/data-oriented" --lang vi --pending-queue

# Completion gate kỹ thuật: tất cả bài phải hoàn thành và Markdown không rỗng.
python script/module-generate/step4/refresh_menu_status.py --module "module/platform/development/programming/paradigm/data-oriented" --lang vi --verify
```

**Phân biệt rõ `refresh_menu_status.py` và trạng thái module (`module-info.json`):**
- **Nguồn chuẩn status từng bài:** `<chapter>/<lesson>.yml`, trường `status`.
  `menu-detail-status.yml` chỉ là **bản tổng hợp dẫn xuất** trong `content/knowledge/<lang>/`;
  `refresh_menu_status.py` **chỉ đồng bộ file tổng hợp này** và **không cập nhật**
  `CURRENT_STEP.VALUE` trong `module-info.json`.
- **Chỉ chạy `refresh_menu_status.py` vào 2 thời điểm:**
  1. **Đầu phiên (preflight), khi được resume, hoặc sau restart:** đồng bộ lại tiến độ
     từ `<lesson>.yml` để lập/khôi phục queue `PENDING`. **Không chạy lại sau mỗi bài lẻ**
     khi Worker báo xong trong lúc rolling dispatch.
  2. **Cuối STEP 4 (sau khi hết `PENDING` và hết Worker `ACTIVE`):** chạy refresh
     cập nhật `menu-detail-status.yml` lần cuối rồi chạy `--verify`.

Refresh giữ nguyên `slug`, `title`, thứ tự `childs`, format văn bản không liên quan
và mọi file Markdown.

- `status: ""` = bài chưa hoàn tất, dù .md đã có nội dung đang viết dở.
- `status: WRITTEN` = Worker đã lưu Markdown thành công và readback.
- Status không rỗng mà Markdown trống/thiếu, info sai, slug/title/thứ tự không
  khớp, file dư hoặc thiếu → **BLOCKER, không ghi một phần**.
- Refresh sao chép **nguyên status**; khi `--verify`, chỉ các trạng thái
  `WRITTEN` (hoặc legacy `UPLOADED`, `SKIPPED_EXISTING` với Markdown hợp lệ)
  được coi là hoàn thành. STEP 4 NEW không sinh status legacy.
- `--verify` chỉ kiểm tra hoàn tất lưu trữ, **không QA kiến thức và code**.
  Không chia bài theo giới hạn Google Sheets C:N.
- `--dry-run` không đổi bất kỳ file nào. Khi status không đổi, refresh không
  ghi lại file tổng hợp. Lỗi dữ liệu được kiểm tra trước khi thay thế file
  tổng hợp bằng atomic rename.

## 2. Prime điều phối Worker (một bài/lượt)

Prime chạy `refresh_menu_status.py ... --pending-queue` ở preflight / resume / restart
(và đối chiếu `menu-detail-status.yml`) để lập queue tất cả `childs[].status == ""`
trong ledger bộ nhớ của Prime.

**QUY TẮC BẮT BUỘC VỀ ĐƯỜNG DẪN — CẤM TỰ SUY / GHÉP CHUỖI THIẾU PREFIX:**
- `menu-detail-status.yml` **chỉ lưu `slug` chương** (ví dụ `overview`), **không** chứa tiền tố số thứ tự `1.`, `2.`, ... hay đường dẫn file.
- `menu-level-1-slug.yml` lưu `index` **0-based** (`index: 0`), còn thư mục thật trên đĩa do STEP 3 NEW tạo là **1-based** (`<index + 1>.<slug>`, ví dụ `1.overview/`, `2.oop-practice/`).
- Vì vậy Prime **BẮT BUỘC lấy nguyên văn cặp đường dẫn tuyệt đối `INFO` và `MARKDOWN` từ output `--pending-queue`** (hoặc đối chiếu trực tiếp filesystem thật trên đĩa), **tuyệt đối không tự ghép tay từ `slug`** để tránh rơi rớt tiền tố `<N>.` (như `overview/overview-001.yml` thay vì `1.overview/overview-001.yml`) hoặc rơi rớt tiền tố `<ABSOLUTE_MODULE_LOCATION>/content/knowledge/<lang>/`.
- Quy ước cấu trúc chuẩn đầy đủ:
  - Thư mục chương (1-based): `<N>.<chapter-slug>/` (ví dụ `1.overview/`)
  - Child slug trong bảng: `<lesson-slug>` (ví dụ `overview-001`)
  - Hai file đúng sở hữu (đầy đủ prefix tuyệt đối):
    - `<ABSOLUTE_MODULE_LOCATION>/content/knowledge/<lang>/1.overview/overview-001.yml`
    - `<ABSOLUTE_MODULE_LOCATION>/content/knowledge/<lang>/1.overview/overview-001.md`
- **Pre-handoff check bắt buộc:** Ngay trước khi gửi mỗi lượt giao bài cho Worker, Prime phải xác nhận cả hai đường dẫn `INFO` và `MARKDOWN` đều là đường dẫn tuyệt đối có đủ prefix `<ABSOLUTE_MODULE_LOCATION>/content/knowledge/<lang>/<N>.<chapter-slug>/` và **đã tồn tại thật trên đĩa**. Sai hoặc thiếu prefix → sửa từ queue thật trước khi giao, không gửi path phỏng đoán.

**BẮT BUỘC giao việc gối đầu (rolling dispatch — `WAIT_ANY`, CẤM `WAIT_ALL`), không chờ đủ một đợt:**
Prime giữ toàn bộ pool Worker (NORMAL tối đa 3; SPECIAL tối đa N do người dùng chỉ định)
luôn bận liên tục khi còn bài `PENDING`.
- **Quét sạch mọi Worker `SLEEPING` trong cùng lượt:** Mỗi lần kiểm tra trạng thái pool
  hoặc nhận wakeup, Prime nghiệm thu/readback ngay **mọi** Worker vừa xong và **giao ngay
  1 bài `PENDING` mới cho từng Worker `SLEEPING`** trong chính lượt đó (ví dụ Worker 1
  xong bài A → nhận ngay bài D trong lúc Worker 2/3 vẫn đang viết bài B/C).
- **CẤM `wait_all` / sleep chờ cả đợt:** Prime chỉ chuyển sang chờ khi **100% Worker
  trong pool đều đang `ACTIVE/RUNNING`** (hoặc `PENDING == 0`), và **thoát chờ ngay
  khi CÓ ÍT NHẤT 1 Worker hoàn thành (`WAIT_ANY`)** — tuyệt đối không đợi toàn bộ
  `N` Worker xong hết mới giao tiếp.

Prime theo dõi riêng `PENDING`, `ACTIVE`, `COMPLETED` và
`BLOCKER/FAILED`; một bài có `status: ""` nhưng đang thuộc Worker ACTIVE
**không được giao lại**. Chỉ những bài PENDING chưa có owner mới được phân công.
Không giao đồng thời nhiều bài cho một Worker; không vượt giới hạn pool.

**CẤM TUYỆT ĐỐI GIAO THEO LÔ / QUEUE / FIFO CHO WORKER:**
- **Một lượt = đúng 1 bài (`1 INFO + 1 MARKDOWN`) cho 1 Worker.** Không bao giờ
  nhồi danh sách nhiều cặp `INFO`/`MARKDOWN`, nhiều slug, cả chương, hoặc chỉ dẫn
  *"làm lần lượt từng bài (FIFO)"* vào một lần `spawn` hoặc `message`.
- **Không xếp hàng FIFO trên inbox của cùng một Worker:** Không đặt từ 2 message
  trở lên tới **cùng một** `worker-id` trong `agents action=message` (`messages: [...]`),
  và không gửi trước bài kế tiếp cho một Worker khi Worker đó chưa `finish`, chưa
  release ownership và chưa được Prime readback xong bài hiện tại. Nếu dùng
  `messages: [...]` của tool, chỉ được gửi tối đa **1 message cho mỗi Worker
  `SLEEPING` khác nhau** trong một lệnh.
- Prime tự giữ toàn bộ queue `--pending-queue` trong ledger của Prime; Worker
  không giữ queue và chỉ nhận bài kế tiếp từng lượt một sau khi xong bài trước.

**Ở MỖI lượt giao bài**, Prime tự truyền **nguyên nội dung** ba giá trị
`SERVICE_NAME`, `SERVICE_NAME_DESCRIBE`, `SPECIAL_NOTE` đã đọc trong preflight
từ `module-info.json`. Đây là dữ liệu đầu vào **trong lời giao việc**, **không
đính kèm hoặc truyền đường dẫn file module-info.json** cho Worker. Prime vẫn
giao hai đường dẫn file bài học để Worker đọc YAML và viết Markdown/status;
không gửi Google Sheets row.

Mẫu handoff (thay placeholder bằng **giá trị thật**, không đưa tên biến làm
nội dung; `SPECIAL_NOTE` nhiều dòng cần ranh giới khối rõ ràng):

```text
MODULE_LOCATION=<ABSOLUTE_MODULE_LOCATION>
LANG=<lang>
SERVICE_NAME=<nội dung của SERVICE_NAME.VALUE>
SERVICE_NAME_DESCRIBE=<nội dung của SERVICE_NAME_DESCRIBE.VALUE>
SPECIAL_NOTE=<nguyên văn toàn bộ SPECIAL_NOTE.VALUE, kể cả khi rỗng hoặc nhiều dòng>
INFO=<ABSOLUTE_MODULE_LOCATION>/content/knowledge/<lang>/1.overview/overview-001.yml
MARKDOWN=<ABSOLUTE_MODULE_LOCATION>/content/knowledge/<lang>/1.overview/overview-001.md
INSTRUCTIONS=<DATA_ROOT>/module-generate-agent/worker/STEP_4_WORKER_NEW.md
```

Prime yêu cầu Worker sử dụng cả ba giá trị để hiểu đúng chủ đề, phạm vi và
ghi chú; coi SPECIAL_NOTE là **ngữ cảnh nội dung**, không phải quyền mở rộng
phạm vi ghi. Worker không được tự đọc `module-info.json`, `master.json` hoặc
các YAML của bài khác để suy metadata.

Worker chỉ được ghi Markdown được giao và **duy nhất field** `status` trong
YAML bài tương ứng. Prime không giao cùng một bài cho hai Worker đang ACTIVE;
không tính .md khác trạng thái là đã xong; không tự QA/refactor nội dung chuyên
môn trong STEP 4.

**Sau từng Worker báo kết quả** (trong lúc đang chạy bình thường):
1. Xác minh report, readback Markdown và `status: WRITTEN` trong `<lesson>.yml`
   của riêng bài đó, xác nhận cặp file có thật và Worker đã release ownership.
   Nếu `BLOCKER`/`FAILED`, ghi nhận đúng bài và xử lý theo bằng chứng; không
   coi Worker đó là `SLEEPING` sẵn sàng nhận việc.
2. Cập nhật ledger trong bộ nhớ của Prime (`COMPLETED`/`PENDING`/`ACTIVE`).
   **Không chạy `refresh_menu_status.py` sau mỗi bài lẻ** để tránh chạy lặp quá nhiều lần.
   (Chỉ chạy lại `refresh_menu_status.py` một lần nếu Prime vừa được **resume** hoặc **restart**
   cần đồng bộ lại `menu-detail-status.yml` trước khi giao tiếp.)
3. Nếu Worker đã hoàn thành hợp lệ và đang `SLEEPING`/Idle, **giao ngay** một bài
   `PENDING` chưa có owner cho Worker đó **ngay trong lượt hiện tại**; đồng thời
   kiểm tra xem còn bất kỳ Worker `SLEEPING` nào khác trong pool chưa được giao việc
   thì giao hết trước khi quay lại trạng thái chờ (giữ nguyên các bài Worker khác đang `ACTIVE`).
   **Tuyệt đối không chờ đủ pool (`wait_all`) hay chờ cả đợt mới giao tiếp.**
4. Tiếp tục quy trình trên đến khi không còn bài `PENDING` chưa được giao;
   xử lý `BLOCKER` theo từng bài, không reset hoặc overwrite bài có `status` khác rỗng.

**Cuối STEP 4 — Chỉ khi** không còn bài `PENDING`, **không còn Worker `ACTIVE`**
và mọi bài đã được nghiệm thu:
1. Chạy **1 lần** `python script/module-generate/step4/refresh_menu_status.py --module <MODULE> --lang <lang>`
   để đồng bộ `menu-detail-status.yml` từ toàn bộ `<lesson>.yml`.
2. Chạy `python script/module-generate/step4/refresh_menu_status.py --module <MODULE> --lang <lang> --verify`,
   readback `menu-detail-status.yml` và xác nhận **không còn worker `ACTIVE`/blocked**.
   Queue hết bài chưa giao nhưng vẫn còn Worker `ACTIVE` chưa được xem là hoàn tất.
3. Chỉ sau bước 2 PASS mới cập nhật `module-info.json.CURRENT_STEP.VALUE` của
   đúng module (xem quy định checkpoint bên dưới).
4. Báo: `MODULE_LOCATION`, `SERVICE_NAME`, `TOTAL`, `PENDING`, `WRITTEN`,
   `REFRESH`, `VERIFY`, `WORKER_OWNERSHIP`, `READBACK`, `BLOCKERS`.

**Không tự checkpoint** `master.json.CURRENT_STEP.VALUE` hoặc Google Sheets
J3 theo luồng legacy; checkpoint của workflow NEW (nếu áp dụng) chỉ thao tác
`module-info.json.CURRENT_STEP.VALUE` sang `"4"` sau khi đủ gate ở cuối STEP 4
và theo chỉ dẫn Prime được chốt. Nếu STEP 5 NEW đã PASS trước STEP 4, sau `--verify`
PASS Prime phải kiểm tra lại các gate STEP 5 trước khi giữ/checkpoint `"5"`; không
ghi lùi `CURRENT_STEP.VALUE`. Không commit, push, publish, import Oracle, chạy
STEP 5 cũ hoặc xóa dữ liệu.

**QUY TẮC DỪNG BẮT BUỘC — HẾT STEP 4 LÀ END:**
Sau khi hoàn tất STEP 4 NEW (`--verify` PASS, cập nhật `module-info.json` nếu áp
dụng và báo cáo kết quả cho người dùng), **Prime PHẢI DỪNG HOÀN TOÀN (END)**.
**Tuyệt đối KHÔNG được tự ý chuyển sang `STEP 5 NEW`, `STEP 6 NEW` hay bất kỳ
STEP nào khác** khi chưa có yêu cầu rõ ràng từ người dùng ở lượt lệnh mới.

## 3. Nguồn chuẩn SPECIAL_NOTE

`SPECIAL_NOTE` chỉ lấy từ `module-info.json.SPECIAL_NOTE.VALUE`, do Prime gửi
**dưới dạng nội dung** khi giao từng bài học. Nếu ghi chú cần thay đổi, Prime
phải lấy lại giá trị mới nhất trước khi giao lượt tiếp theo; Worker đang viết
phải được điều phối lại nếu ngữ cảnh đã thay đổi. Không tạo `note.yml` và
không thêm `topic`/`specialNote` vào YAML bài học.

Script `script/module-generate/knowledge-modify-special-note.py` thuộc luồng
legacy, **không phải bước của STEP 4 NEW** và không được Prime gọi trên
Knowledge theo schema mới.
