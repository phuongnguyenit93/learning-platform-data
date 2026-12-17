# Chốt phạm vi sổ tay ngoại tuyến và tiêu chí nghiệm thu

**Chương:** Hoàn thiện sổ tay  
**Dịch vụ/học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose. Tổ chức màn hình với ViewModel và luồng dữ liệu, lưu trữ bằng Room, đồng bộ khi mất mạng và xử lý tác vụ nền với WorkManager. Kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.

**Vai trò của bài:** Đây là bước **chốt hợp đồng phạm vi và nghiệm thu** cho đồ án sổ tay ngoại tuyến (*notebook capstone*), không phải yêu cầu triển khai mọi tính năng ứng dụng ghi chú trên thị trường. Tài liệu giúp nhóm, người kiểm thử và người đánh giá thống nhất **phải làm gì, không làm gì, dữ liệu nào dùng để test, điều gì được coi là đạt, và bằng chứng nào mới cho phép hoàn thành**.

> **Quy tắc:** “Chạy được trên máy em”, “có nút Đồng bộ”, “đã dùng Room” hoặc “Google Play pre-launch report không thấy crash” **không tự là tiêu chí nghiệm thu**. Mỗi yêu cầu bắt buộc phải nối được với hành vi quan sát, điều kiện đầu vào, trạng thái dữ liệu sau thao tác, cách kiểm, kết quả kỳ vọng và bằng chứng. Nếu một chức năng không đủ thời gian, **giảm phạm vi có ghi nhận**, đừng âm thầm đổi kỳ vọng hoặc biến lỗi mất dữ liệu thành “known issue” có thể bỏ qua.

Bài xây dựng một **ví dụ học tập giả định** gồm ứng dụng Android **Sổ tay học Android**, hai tài khoản thử nghiệm `A` và `B`, dữ liệu ghi chú `N01`–`N03` và hai phiên bản server của ghi chú để kiểm tình huống offline. Tất cả ID, thời điểm, số lượng, hiệu năng và quyền truy cập đều là **fixture/đề xuất nghiệm thu do bài định nghĩa**, **không phải thông tin thực tế từ repository, máy người dùng hay môi trường production**. `SPECIAL_NOTE` được giao rỗng; không có `PRACTICE_CONTEXT` do Prime quy định thêm.

## 1. Mục tiêu học tập và sản phẩm bàn giao

### 1.1. Sau khi học, bạn có thể

1. Chuyển đề tài “xây sổ tay offline-first” thành **phạm vi MVP hữu hạn** cùng giới hạn có thể kiểm.
2. Phân biệt **yêu cầu sản phẩm** (người dùng cần làm được gì) với **giải pháp kỹ thuật** (Room, Compose, WorkManager) và **bằng chứng kiểm thử**.
3. Chốt **actor, use cases, dữ liệu seed, trạng thái khởi đầu và môi trường** trước khi viết acceptance tests.
4. Phân loại **Must / Should / Could / Won't** mà không thay đổi các bất biến an toàn dữ liệu.
5. Định nghĩa **offline-first có thể nghiệm thu**: đọc và sửa nội dung đã có khi mất mạng, lưu bền, đồng bộ về sau.
6. Chọn **Room là nguồn sự thật cho giao diện**, repository xử lý local/remote, ViewModel cung cấp state và Compose chỉ hiển thị/nhận sự kiện.
7. Tách **local edit sequence** khỏi **server revision**, tránh ghi đè sửa đổi mới bằng bản tải cũ.
8. Định nghĩa outbox và các trạng thái `PENDING`, `IN_FLIGHT`, `ACKED`, `CONFLICT` (nếu sản phẩm cần), cùng quy tắc atomic transaction.
9. Biết giới hạn `WorkManager` về scheduling, constraints và retry; không hứa đồng bộ tức thì hoặc exactly-once khi backend không hỗ trợ.
10. Viết quy tắc xung đột cho phiên bản chưa biết hoặc stale `If-Match`/revision, thay vì tự động ghi đè dữ liệu người dùng.
11. Kiểm account isolation với cùng `noteId=N01` ở hai tài khoản; tránh query/update thiếu `accountId`.
12. Chốt hành vi tạo, sửa, đọc, tìm, đánh dấu đã đọc, xóa và đồng bộ theo những điều kiện rõ.
13. Phân biệt **không có mạng**, **HTTP 503**, **HTTP 401**, **HTTP 409/412** và timeout; mô tả UI/trạng thái tương ứng.
14. Viết tiêu chí theo **Given–When–Then** có thể tự động hóa.
15. Tạo ma trận truy vết **Requirement → Acceptance Criterion → Test → Evidence → Owner**.
16. Viết test pyramid cho pure Kotlin/Flow, Room instrumentation, Compose UI, Worker integration và E2E.
17. Xây ngưỡng chất lượng về accessibility, performance, privacy, migration, startup, backup và phát hành ở mức **mục tiêu nhóm tự đặt**, không tự nhận là quy định Google.
18. Phân biệt exit criteria của capstone với phân phối Production; build AAB/test nội bộ không đồng nghĩa đã phát hành Play.
19. Đưa ra **GO / NO-GO / NEEDS_EVIDENCE** dựa trên dữ liệu và rubric, không dựa vào cảm nhận.
20. Lập bản bàn giao gồm yêu cầu, demo, artifact, kiểm thử, lỗi còn mở, giới hạn và hướng cải tiến ngoài MVP.

### 1.2. Điều kiện tiên quyết

Người học biết Kotlin/coroutines/Flow, Jetpack Compose/Navigation, ViewModel, Room Entity/DAO/migration, WorkManager, HTTP API/headers cơ bản, JUnit/Compose UI tests và build Android App Bundle. Bài là **khâu đặc tả và nghiệm thu**; các đoạn mã phía dưới chủ yếu là **hợp đồng/pseudocode minh họa**, không phải module Android hoàn chỉnh có thể copy chạy ngay nếu thiếu DI/dependencies/schema/network backend.

### 1.3. Những thứ phải xuất hiện trong gói bàn giao capstone

| Mã | Deliverable | Nội dung cần kiểm |
| --- | --- | --- |
| D01 | Scope baseline v1 | MVP Must/Should/Won't, assumptions, owner và thay đổi phạm vi |
| D02 | User journeys | Tạo/đọc/sửa/xóa/tìm/offline/sync/logout được mô tả |
| D03 | Data contract | Room entities/keys, draft/outbox, serverRevision, tombstones |
| D04 | Architecture | Compose → ViewModel → Repository → Room; WorkManager → Repository → HTTP |
| D05 | API/sync contract | Request/response, idempotency, conditional update, 401/503/conflict |
| D06 | Acceptance catalog | ID, Given–When–Then, fixture và priority |
| D07 | Test evidence | Unit, Room/instrumented, Compose UI, Worker, race tests |
| D08 | Non-functional evidence | Privacy, a11y, startup/list performance theo thiết bị |
| D09 | Build/release candidate | Debug/test APK và RC AAB với version/commit rõ |
| D10 | Demo script | Offline edit → relaunch → reconnect → eventual sync; account A/B |
| D11 | Decision record | PASS/FAIL/NOT_RUN, blockers, risks, phạm vi còn lại |

**Không bắt buộc** tạo mọi deliverable thành 11 tệp riêng; có thể gom trong một README/issue/checklist, miễn thông tin truy vết và bằng chứng có thật. Trong nhiệm vụ soạn bài này, **không tạo bất kỳ mã nguồn, YAML hoặc report khác** ngoài cặp Markdown/YAML được giao.

## 2. Định nghĩa sản phẩm và giá trị lõi

### 2.1. Product statement ngắn, kiểm được

> “Một người học Android có thể tạo, xem, chỉnh sửa và tổ chức ghi chú trên **một thiết bị Android**, kể cả khi không có kết nối mạng. Mọi sửa đổi được lưu cục bộ bền vững; ứng dụng thử gửi các thay đổi lên dịch vụ thử nghiệm khi có điều kiện, không âm thầm xóa sửa đổi mới hơn. Danh sách và nội dung ghi chú của tài khoản A không bao giờ lẫn với tài khoản B.”

Định nghĩa này có bốn phần:
- **Ai?** Một người dùng đã chọn/đăng nhập tài khoản thử nghiệm.
- **Làm gì?** CRUD ghi chú, đọc/tìm/lọc; xử lý offline.
- **Chất lượng cốt lõi?** Dữ liệu cục bộ còn sau relaunch; không mất update; account isolation.
- **Hệ thống bên ngoài?** Backend test và khả năng đồng bộ *eventual*, không cần liên lạc mạng trong mọi lần nhấn Lưu.

### 2.2. Nhóm người sử dụng giả định

| Actor | Quyền/công việc | Biên giới |
| --- | --- | --- |
| Learner A | Đọc, tạo, sửa, xóa ghi chú của A | Không truy vấn/chỉnh nội dung B |
| Learner B | Có ghi chú cùng ID `N01` với A | Không nhìn thấy nội dung A |
| Local app | Hiển thị Room data, lưu edit/outbox | Không tự tạo server ACK |
| Sync Worker | Gửi pending operations khi scheduler cho phép | Không đọc/ghi account khác |
| Test backend | Trả snapshot/revision/ACK/HTTP failures | Giả lập được retry/conflict |
| QA/reviewer | Seed fixture, chạy test, duyệt acceptance | Không dùng data/credentials thật |

**Chốt authentication scope:** MVP dùng **test identity/session** và backend sandbox để kiểm account isolation; tích hợp đăng nhập Google/OAuth production, MFA, billing và quản lý tài khoản doanh nghiệp là các phần **ngoài phạm vi mặc định**. Không gọi mock login là bảo đảm authentication security production. Nếu đồ án thực định đưa lên Production, auth/access-control server và chính sách phiên phải được kiểm riêng trước release.

### 2.3. Một user journey đại diện

```text
Mở app
  -> Chọn account A bằng phiên test
  -> Xem danh sách từ Room
  -> Ngắt kết nối Internet
  -> Sửa A/N01 và nhấn Lưu
  -> Thấy bản mới ngay trên UI + trạng thái "Chờ đồng bộ"
  -> Đóng app / mở lại, nội dung vẫn còn
  -> Bật mạng trở lại
  -> WorkManager đủ điều kiện, tải pending operation
  -> Server nhận và ACK đúng operation hoặc báo conflict
  -> UI hiển thị "Đã đồng bộ" hoặc "Cần xử lý xung đột"
  -> Chuyển account B
  -> Thấy B/N01, không lộ A/N01
```

**Không hứa “trong 3 giây chắc chắn sync”**: WorkManager là scheduler cho persistent background work phụ thuộc OS constraints. Có thể đặt tiêu chí test worker sau khi cấp điều kiện bằng `TestDriver` hoặc trigger explicit manual sync trên môi trường kiểm soát, nhưng không đồng nhất với thời gian vận hành thật.

## 3. Chốt các giả định và quyết định trước khi code

### 3.1. Assumption register

| ID | Giả định trong bài | Điều cần xác minh khi triển khai thật |
| --- | --- | --- |
| AS01 | Có backend sandbox cung cấp note API | Endpoint/contract quyền truy cập thực |
| AS02 | `(accountId,noteId)` xác định một ghi chú | ID policy và schema của server/Room |
| AS03 | `serverRevision` tăng đơn điệu cho mỗi note | Ứng dụng/HTTP conditional update |
| AS04 | Mỗi edit cục bộ có `localChangeSeq` tăng | Quy tắc write/transaction |
| AS05 | Outbox operationId/idempotencyKey duy nhất | Server dedup/response với retries |
| AS06 | Mỗi account có namespace dữ liệu khác nhau | Token-scoping và persistence policy |
| AS07 | Device có storage đủ cho Room và draft | Chính sách khi disk full |
| AS08 | Test environment có thể bật/tắt mạng, trả 503/412 | Fake server/TestDriver |
| AS09 | MVP chỉ dùng text notes, không attachment lớn | Không tự mở scope sang media |
| AS10 | Timeouts/backoff do thư viện/OS quyết và có cấu hình | Không hứa SLA nền tuyệt đối |
| AS11 | “Xóa” dùng tombstone/soft delete cho sync | Retention và server delete semantics |
| AS12 | Privacy/backup/encryption sẽ được review theo môi trường phát hành | Không tự tuyên bố encrypted end-to-end |

Mỗi giả định **có thể thành rủi ro**. Nếu backend không hỗ trợ idempotency hoặc conditional updates, acceptance criteria về tránh ghi trùng/giữ sửa mới **không thể được bảo đảm chỉ bằng Room/WorkManager**; khi đó phải đổi contract hoặc thu hẹp cam kết, có người duyệt.

### 3.2. Quyết định mở đầu cần được ghi

```text
ADR-001: UI renders exclusively from Room-backed repository state.
ADR-002: Local note edit and outbox enqueue are one Room transaction.
ADR-003: Every scoped key includes accountId.
ADR-004: Newer local edits are protected from older remote snapshots.
ADR-005: Worker uses persistent outbox + retries, not in-memory queue.
ADR-006: Server write needs revision precondition and idempotency.
ADR-007: Logout changes access scope; late callbacks cannot expose A in B.
ADR-008: Delete produces tombstone until safely reconciled.
ADR-009: "Tested" means evidence exists for specified device/build.
```

Các ADR trên là **đề xuất baseline của capstone**, không phải thay thế review mã hoặc server API contract. Để nghiệm thu, người đánh giá kiểm cả implementation lẫn tests so với quyết định đã chốt.

## 4. Chốt MVP: làm đúng tính năng nhỏ nhất có giá trị

### 4.1. Phạm vi Must / Should / Could / Won't

| Priority | Tính năng | Hành vi/đầu ra |
| --- | --- | --- |
| **Must M01** | Account-scoped note list | Hiển thị đúng ghi chú tài khoản đang chọn |
| **Must M02** | Open note detail | Xem title/body từ Room offline |
| **Must M03** | Create note | Tạo local note, outbox pending, reopen vẫn còn |
| **Must M04** | Edit note | Lưu title/body offline, không mất edit mới |
| **Must M05** | Read/unread filter | Lọc đúng theo account và trạng thái |
| **Must M06** | Delete note | Ẩn cục bộ, tạo tombstone để sync |
| **Must M07** | App relaunch persistence | Dữ liệu commit tồn tại sau kill/restart |
| **Must M08** | Background sync | WorkManager gửi outbox khi đủ điều kiện |
| **Must M09** | Retry & idempotency | Lỗi tạm không mất pending, không duplicate effect |
| **Must M10** | Conflict safe path | Server conflict không ghi đè âm thầm local edit |
| **Must M11** | Account isolation | A/B không chia sẻ note/worker token/dữ liệu |
| **Must M12** | Loading/error/sync UI | Người dùng biết saved local/pending/conflict |
| **Must M13** | Tests & migration safety | Có bằng chứng kiểm logic và nâng DB |
| **Must M14** | Privacy & release readiness | Không hardcode secrets, có build/test artifacts |
| **Should S01** | Tìm kiếm title offline | Search cục bộ không gọi network |
| **Should S02** | Paging khi danh sách lớn | Không load tất cả 50.000 note lên UI |
| **Should S03** | Thao tác “Đồng bộ lại” có điều kiện | Enqueue unique work, không gửi trùng |
| **Should S04** | A11y/locale `vi`/`en` đầy đủ | Labels/touch targets/screen reader |
| **Could C01** | Tags/favorites | Chỉ nếu Must đã pass |
| **Could C02** | Export text thủ công | Phải kiểm quyền/format |
| **Could C03** | Dark theme polish | Không thay dữ liệu/sync contract |
| **Won't W01** | Chia sẻ ghi chú realtime nhiều người | Out of scope, cần ACL/conflict phức tạp |
| **Won't W02** | Media attachment upload/download | MVP chỉ text |
| **Won't W03** | Push notification/FCM | Không cần để lưu ghi chú offline |
| **Won't W04** | Rich text/CRDT/collaborative merge | Conflict safety có thể là UI/manual resolution |
| **Won't W05** | Full OAuth/MFA/payment/subscription | Test session/sandbox đủ cho bài; prod phải bổ sung |
| **Won't W06** | Tự động phát hành Production | Chỉ nộp candidate + review gate |

**Chú ý:** Không gọi `Should S01` “Must” trong test mà không có change request; không loại `M09/M10/M11` để kịp deadline vì những mục này bảo vệ **đúng dữ liệu**. Nếu backend không đáp ứng contract, cần chuyển phạm vi sang demo local-only được tuyên bố lại, không che lỗi.

### 4.2. Definition of Ready (DoR) cho một story

Một story được phép bắt đầu triển khai khi:
- có actor và hành động cụ thể;
- Given/When/Then có đầu vào và outcome;
- schema/API assumptions đã ghi và người chịu trách nhiệm xác nhận;
- dependencies (server/test identities/Room schema) có bản thay thế fake nếu chưa sẵn;
- khả năng test offline/online định nghĩa;
- error states và empty states có UX rõ;
- biết mã AC/test/issue để truy vết.

**Ví dụ chưa Ready:** “Làm đồng bộ xịn như Evernote”.  
**Ví dụ Ready:** “Khi A lưu N01 offline, Room commit localChangeSeq và operation R1 pending cùng transaction; sau relaunch vẫn đọc body mới, Worker gửi R1 khi fake network CONNECTED, 503 không xóa pending.”

### 4.3. Definition of Done (DoD) cho toàn capstone

“Done” là khi tất cả `M01–M14` có acceptance tests và evidence **PASS trên build cụ thể**, không còn blocker data-loss/privacy/account leakage, các phụ thuộc còn lại được ghi trạng thái/owner, demo script chạy lại được và review đã chấp thuận. `Should/Could` có thể `NOT_IMPLEMENTED_AS_PLANNED` theo scope baseline; không được ghi `PASS`.

## 5. Dữ liệu fixture cố định, không trộn các ca độc lập

### 5.1. Scenario F0 — trạng thái ban đầu

| Account | Note ID | Title | Body | isRead | serverRevision | localChangeSeq |
| --- | --- | --- | --- | --- | ---: | ---: |
| A | N01 | Kotlin căn bản | `Bản server A rev10` | false | 10 | 0 |
| A | N02 | Room DAO | `Nội dung đã đọc` | true | 4 | 0 |
| A | N03 | Jetpack Compose | `Ghi chú chưa đọc` | false | 7 | 0 |
| B | N01 | Ghi chú riêng của B | `Private B rev3` | false | 3 | 0 |

**Khóa chính:** `(accountId,noteId)`. Vì `A/N01` và `B/N01` có cùng `noteId`, bất kỳ query/update/delete chỉ dựa vào `noteId` là không đủ cho app nhiều account. Với `A`, bộ lọc chưa đọc trả **N01 và N03**, không có N02 và không có B/N01. Thứ tự kỳ vọng trong test khi `ORDER BY noteId ASC` là `[N01,N03]`.

### 5.2. Scenario F1 — sửa khi mất mạng

Xuất phát từ **F0**, **không** kế thừa trạng thái từ test khác:

```text
t0: A/N01 local body = "Bản server A rev10"
    serverRevision=10, localChangeSeq=0
    outbox empty

t1: Network=OFFLINE

t2: User A saves "Ghi chú Kotlin bản sửa offline"
    Room transaction:
       local body = "Ghi chú Kotlin bản sửa offline"
       localChangeSeq = 1
       serverRevision still = 10
       outbox R1 = PENDING, account=A, note=N01
       baseServerRevision = 10

t3: Process killed / app relaunched
    UI must show NEW body from Room
    R1 still PENDING

t4: Network CONNECTED, worker eventually eligible
    Worker sends R1 (conditional revision + idempotency key)
    Server ACKs exact R1, supplies revision 11

t5: Room acknowledges R1
    serverRevision = 11 if eligible
    R1 ACKED
    local body remains NEW
```

**Không dùng ví dụ để hứa t4 luôn đến sau 2 giây**; đây là thứ tự logic trong một test dùng fake server/controlled worker. Kết quả thực được kiểm bằng Room assertions, không phải chỉ toast “Đã lưu”.

### 5.3. Scenario F2 — remote response cũ về sau local edit

Đây là **fixture độc lập**, reset lại F0 trước khi chạy:

```text
t0: GET(A/N01) begins while serverRevision=10
t1: A edits and saves new body locally
    localChangeSeq=1, R1=PENDING
t2: GET reply from old snapshot rev10 arrives
t3: Repository evaluates it in one transaction

Expected:
  local new body is NOT overwritten
  localChangeSeq remains 1
  R1 remains PENDING
  UI continues showing the new body
```

**Câu chuyện cần test:** “GET trả chậm” không có nghĩa nó mới hơn local edit. Nếu sync dùng serverRevision thì cần đồng thời kiểm pending local edits/sequence; chỉ so `updatedAtMs` hoặc serverRevision không giải quyết được race này.

### 5.4. Scenario F3 — sửa lần hai trước ACK lần đầu

Reset F0, sau đó:

```text
A saves edit1 -> localChangeSeq=1, R1 pending
A saves edit2 -> localChangeSeq=2, R2 pending
Server ACK of R1 arrives (serverRevision=11)

Expected:
  A/N01 keeps edit2 (seq=2)
  R1 may become ACKED
  R2 remains PENDING or awaiting eligible send
  ACK R1 does NOT reset "dirty" for R2
  A/N01 body is not overwritten by R1 ACK
```

Nếu API chỉ cho upload **theo một phiên bản base**, Worker nên serialize operations của cùng note hoặc có cơ chế rebase/conditional revision rõ ràng. Không assume đồng bộ song song R1/R2 sẽ tự an toàn.

### 5.5. Scenario F4 — hai tài khoản trùng note ID

Reset F0:

```text
User signs in as A
  -> sees A/N01, A/N02, A/N03
  -> offline edits A/N01, creates A/R1 pending
User logs out
User signs in as B
  -> sees B/N01 ("Private B rev3")
  -> sees no A/N01 or A outbox payload
Late A worker/callback arrives
  -> must not update B/N01
  -> may finish only with valid A scoping policy
  -> cannot use B token to upload A/R1
```

Một test chỉ thấy `noteId=N01` không đủ; cần assert `accountId` và body. Chính sách logout có thể chọn **giữ dữ liệu A mã hóa/ẩn** hoặc **xóa dữ liệu A sau bảo đảm đồng bộ/biết rủi ro**; MVP phải chốt một chính sách nhất quán, không “xóa tất cả” mà làm mất R1 chưa đồng bộ.

### 5.6. Scenario F5 — xóa offline

Reset F0:

```text
A deletes N03 while offline
  -> note A/N03 marked deleted locally (tombstone)
  -> outbox D1=PENDING for delete
  -> list no longer shows N03
  -> Detail does not reopen N03 by stale local navigation

Old GET rev7 arrives
  -> must not resurrect N03 while tombstone pending

Network comes back
  -> D1 is sent with conditional revision/idempotency
  -> server ACK confirms deletion
  -> tombstone retained/purged per explicit policy
```

**Không kiểm xóa chỉ bằng “N03 biến mất khỏi LazyColumn”**; phải kiểm Room tombstone/outbox và server state theo test contract.

### 5.7. Bộ fixture là nguồn dữ liệu học tập, không phải dữ liệu backend thật

Các scenario **F0–F5 độc lập** trừ khi đề nói rõ một chuỗi. Không được cộng `R1` của F1 với `R1` của F2 rồi nói có 2 pending operations ở cùng một database. Mỗi test cần seed/reset một DB/test account mới hoặc namespace mới, xác nhận trạng thái ban đầu bằng assertion.

## 6. Kiến trúc tối thiểu được chấp nhận

### 6.1. Sơ đồ luồng dữ liệu và biên trách nhiệm

```text
+---------------- Jetpack Compose UI ----------------+
| NotesList, NoteDetail, NoteEditor, SyncStatus       |
| chỉ render UiState, phát ra user events             |
+-----------------------+---------------------------+
                        |
                 ViewModel + StateFlow
                        |
                        v
               NotesRepository
                  /           \
                 /             \
        Room local DB        Remote API client
       (source of truth)      (server revisions)
         /       \
   notes table   outbox / tombstones
                     |
                     v
               WorkManager
               SyncWorker
                     |
                     v
               NotesRepository
                 -> Remote API
                 -> Room transaction
```

**Quyền sở hữu:**
- **UI/Compose:** render trạng thái và form draft; không quyết định server ACK.
- **ViewModel:** quản UI state/coroutines, mapping events, chọn active account; không giữ outbox duy nhất trong RAM.
- **Repository:** hợp nhất local/remote theo invariant; API public trả `Flow`/suspend operations main-safe.
- **Room:** trạng thái cục bộ đã commit, note/outbox/tombstone; mọi màn đọc từ đây.
- **WorkManager:** khởi và retry công việc bền vững có constraints; không bảo đảm chạy ngay.
- **Backend sandbox:** xác minh auth/ownership, idempotency và conditional revision, trả rõ success/conflict.
- **Test harness:** fake remote có thể điều khiển thứ tự phản hồi, lỗi HTTP và delay để tái hiện race.

**Anti-pattern không được nghiệm thu:** Compose gọi Retrofit trực tiếp rồi đưa network response lên list mà không áp dụng qua Room; khi offline/restart, UI có thể biến mất hoặc ghi đè edit chưa sync.

### 6.2. Local source of truth không có nghĩa bỏ server conflict

Định nghĩa ở tầng UI: *đối tượng đang được trình bày* lấy từ Room; remote update phải **được kiểm điều kiện** và commit xuống Room mới được phát lên Flow. Backend vẫn sở hữu sự thật cho những thao tác đã đồng bộ và quyền truy cập, nhưng local edit còn pending là **dữ liệu người dùng chưa được server xác nhận** cần bảo vệ. Hai nghĩa “source of truth” ở hai thời điểm không cho phép tự ghi đè local draft.

### 6.3. Hợp đồng Repository ở mức giao diện

```kotlin
data class NotePreview(
    val noteId: String,
    val title: String,
    val isRead: Boolean,
    val syncStatus: SyncStatus
)

enum class SyncStatus {
    LOCAL_ONLY,
    PENDING,
    SYNCING,
    SYNCED,
    CONFLICT,
    ERROR_ACTION_REQUIRED
}

interface NotesRepository {
    fun observeNotes(
        accountId: String,
        unreadOnly: Boolean
    ): kotlinx.coroutines.flow.Flow<List<NotePreview>>

    suspend fun saveDraft(
        accountId: String,
        noteId: String,
        title: String,
        body: String,
        expectedLocalSeq: Long
    ): SaveOutcome

    suspend fun markRead(
        accountId: String,
        noteId: String
    ): SaveOutcome

    suspend fun deleteNote(
        accountId: String,
        noteId: String
    ): SaveOutcome

    suspend fun synchronize(
        accountId: String
    ): SyncOutcome
}

sealed interface SaveOutcome {
    data class SavedLocal(val localSeq: Long) : SaveOutcome
    data object StaleEditor : SaveOutcome
    data class Rejected(val reason: String) : SaveOutcome
}

sealed interface SyncOutcome {
    data object NoPendingWork : SyncOutcome
    data class Sent(val operationCount: Int) : SyncOutcome
    data class RetryLater(val cause: String) : SyncOutcome
    data class RequiresUserAction(val noteId: String) : SyncOutcome
}
```

**Đây là contract sketch**, chưa phải code chạy vì thiếu imports/dependencies, implementation, exception/security policy và schema. `SavedLocal` nghĩa là Room đã lưu; **không đồng nghĩa server ACK**. `SaveOutcome.StaleEditor` phải được xử lý bằng UI cảnh báo/merge/reload hợp lý chứ không tự nhận save thành công.

### 6.4. Compose/Navigation contract

Các routes tối thiểu:

| Route | Input | Hiển thị | Tiêu chí Back |
| --- | --- | --- | --- |
| `notes?filter=all` | Account hiện tại | Preview list toàn bộ active notes | Thoát/đi về parent rõ |
| `notes?filter=unread` | Account hiện tại | Chỉ note unread | Giữ filter khi trở lại từ detail |
| `note/{id}` | ID + session account | Detail từ Room | Back về list đã mở |
| `note/{id}/edit` | ID + current version | Local draft và Save status | Back không âm thầm mất edit |
| `sync/issues` | Account | Conflict/error pending | Quay về route trước |
| `settings` | Account | Logout, thông tin phiên | Logout clear sensitive UI scope |

Với ứng dụng thực, mã noteId cần encode/validate khi đưa vào route; không dùng URL ID đơn lẻ thay backend authorization. `SavedStateHandle` hoặc navigation state cần giữ filter/draft tùy chính sách; không đưa body/token lớn vào route/intent extras.

## 7. Mô hình dữ liệu và các bất biến bắt buộc

### 7.1. Một mô hình Room tối thiểu (minh họa)

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(
            value = ["accountId", "isRead", "updatedAtMs"]
        )
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val isRead: Boolean,
    val updatedAtMs: Long,
    val serverRevision: Long?,
    val localChangeSeq: Long,
    val deletedAtMs: Long?,
    val syncStatus: String
)
```

**Đây là schema ứng viên để bàn phạm vi**, không là cấu trúc bắt buộc của project đang tồn tại. `updatedAtMs` phục vụ UI/sort, **không** là phiên bản đồng bộ đáng tin. `serverRevision` có thể null cho note chưa được tạo trên server. Tùy server contract, có thể dùng ETag opaque thay cho `Long` revision; không so ETag như số.

### 7.2. Outbox entity và khóa riêng của operation

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "pending_operations",
    primaryKeys = ["operationId"],
    indices = [
        Index(value = ["accountId", "status", "createdAtMs"]),
        Index(value = ["accountId", "noteId"])
    ]
)
data class PendingOperationEntity(
    val operationId: String,     // idempotency key, unique
    val accountId: String,
    val noteId: String,
    val kind: String,            // UPSERT / DELETE
    val payload: String?,        // versioned serialized payload
    val baseServerRevision: Long?,
    val localSeqAtCreation: Long,
    val status: String,          // PENDING/IN_FLIGHT/ACKED/CONFLICT
    val createdAtMs: Long,
    val attempts: Int = 0
)
```

**Operation ID** cần bền vững qua retry/process death, không tạo ID mới cho mỗi lần HTTP retry của cùng operation. `payload` phải có serialization/schema contract và privacy policy (không log body/token). `IN_FLIGHT` cần lease/recovery strategy khi Worker bị kill, không được biến thành trạng thái kẹt vĩnh viễn.

### 7.3. Mười bất biến sản phẩm dùng làm nghiệm thu

| ID | Bất biến (không được vi phạm) | Cách kiểm tối thiểu |
| --- | --- | --- |
| **I01** | Mọi đọc/ghi/delete note đều scoped theo active account | A/N01 và B/N01 có cùng ID trong test |
| **I02** | UI lấy dữ liệu từ Room sau khi commit, không đọc lẫn response mạng chưa reconcile | Offline list/detail và race test |
| **I03** | Save offline commit **note mới + outbox** trong cùng transaction | Kill ngay sau Save, reopen DB |
| **I04** | Một remote snapshot cũ không ghi đè local pending edit/tombstone | F2 và F5 |
| **I05** | ACK operation cũ không làm mất edit mới hơn | F3 R1 ACK sau R2 |
| **I06** | Retry không tạo hiệu ứng server lặp khi backend hỗ trợ idempotency | Same operationId gửi 2 lần |
| **I07** | Conflict không tự chọn version làm mất dữ liệu người dùng | 409/412, giữ local + metadata |
| **I08** | Logout/account switch không trộn Room/query/Worker credentials | F4 + late callback |
| **I09** | Xóa offline không bị remote GET cũ hồi sinh | F5 tombstone |
| **I10** | Ứng dụng không tuyên bố “Đã đồng bộ” trước ACK hợp lệ | HTTP 503 và timeout |
| **I11** | Migration không xóa note/outbox chưa sync | Old DB → new schema test |
| **I12** | Hành vi Not Found/401/disk-full có trạng thái lỗi và đường phục hồi | Failure-injection tests |

**I01–I12 là cổng correctness**: không được hạ thành “cosmetic known issue”. Không có cách tự sửa được I06 chỉ bằng WorkManager nếu server **không** hỗ trợ idempotent operation/dedup; lúc đó hợp đồng phải đổi hoặc đánh `BLOCKED_EXTERNAL_DEPENDENCY`.

### 7.4. Save là một giao dịch, không phải hai thao tác rời

Sai:
```kotlin
// ANTI-PATTERN, pseudocode:
dao.updateNote(newBody)       // commit
// App process killed here.
dao.enqueueOutbox(operation)  // never reached
```

Đúng ở mức nguyên tắc:

```kotlin
import androidx.room.withTransaction

suspend fun saveAtomically(
    db: androidx.room.RoomDatabase,
    noteDao: NoteDaoContract,
    outboxDao: OutboxDaoContract,
    draft: DraftWrite
): SaveOutcome = db.withTransaction {
    val note = noteDao.find(
        accountId = draft.accountId,
        noteId = draft.noteId
    ) ?: return@withTransaction SaveOutcome.Rejected("NOT_FOUND")

    if (note.localChangeSeq != draft.expectedLocalSeq) {
        return@withTransaction SaveOutcome.StaleEditor
    }

    val newSeq = note.localChangeSeq + 1
    noteDao.updateBodyAndSeq(
        accountId = draft.accountId,
        noteId = draft.noteId,
        body = draft.body,
        localSeq = newSeq
    )
    outboxDao.insertPending(
        operationId = draft.operationId,
        accountId = draft.accountId,
        noteId = draft.noteId,
        baseRevision = note.serverRevision,
        localSeq = newSeq,
        body = draft.body
    )
    SaveOutcome.SavedLocal(newSeq)
}
```

Trong snippet, `NoteDaoContract`, `OutboxDaoContract` và `DraftWrite` là **giao diện/types chưa khai báo**, dùng để diễn đạt đúng boundary. Trong implementation thật nên dùng SQL `UPDATE ... WHERE accountId=? AND noteId=? AND localChangeSeq=?` hoặc transaction/CAS cùng DB, kiểm số rows bị tác động và không gọi API mạng bên trong transaction. Khi note mới chưa có `serverRevision`, server contract create/duplicate-key phải được xử lý riêng. Phương thức `db.withTransaction` minh họa API Room 2.x phổ biến; Room 3/SQLiteDriver có thể dùng API và driver phù hợp khác.

### 7.5. Tại sao phải xét cả localChangeSeq và serverRevision?

- `localChangeSeq` nói **thứ tự sửa cục bộ**; đổi ngay khi user lưu một edit mới.
- `serverRevision` nói **phiên bản server đã biết** và giúp conditional update.
- `operationId` nhận diện **một ý định đồng bộ cụ thể** qua retry.
- `updatedAtMs` giúp sort UI/diagnostic, không bảo đảm ordering toàn hệ thống vì clock skew.
- `deletedAtMs`/tombstone chặn việc một GET stale “khôi phục” note chưa sync delete.

Hai loại revision đo **hai dòng thời gian khác nhau**. Chỉ so serverRevision với localChangeSeq về độ lớn là vô nghĩa.

### 7.6. Cập nhật danh sách và detail phải nhất quán

Ví dụ sau F1:
- Notes list render preview title/body summary mới từ Room.
- Detail của A/N01 hiển thị body mới.
- Sync badge hiển thị `PENDING`.
- Nếu user chuyển tab, xoay màn hình hoặc process restore, danh sách/detail không “quay về bản server rev10”.
- Chỉ sau ACK hợp lệ mới chuyển `PENDING → SYNCED` (hoặc vẫn pending nếu R2 mới hơn).

**Không đạt:** List dùng Room còn Detail gọi Retrofit trực tiếp rồi render response cũ; hai màn sẽ mâu thuẫn và phá I02/I04.

## 8. State machine của một note và một outbox operation

### 8.1. Note UI state khác outbox state

```text
Note UI:
  LOCAL_ONLY ---> PENDING ---> SYNCING ---> SYNCED
                    |            |
                    |            +----> PENDING (transient retry)
                    |            +----> CONFLICT (server 409/412)
                    +-----------------> ERROR_ACTION_REQUIRED
                    |
                    +----> PENDING (thêm một edit mới)

Outbox operation:
  PENDING -> IN_FLIGHT -> ACKED
      ^          |
      |          +-- transient failure -> PENDING
      |          +-- conflict -> CONFLICT
      |          +-- worker killed -> recoverable lease -> PENDING
      +-- new operation created by another local edit
```

Không cần lưu mọi `SYNCING` vào Room nếu chỉ là UI transient, nhưng **ý định đồng bộ PENDING phải tồn tại bền vững**. Không chuyển operation thành ACKED chỉ vì `enqueue()` trả thành công.

### 8.2. Bảng chuyển trạng thái có điều kiện

| Trigger | Trước | Sau | Bắt buộc |
| --- | --- | --- | --- |
| User lưu offline | Note synced / outbox empty | Note mới + pending op | Atomic commit, I03 |
| Work begins | PENDING | IN_FLIGHT/leased | Đúng account + token scope |
| HTTP timeout/503 | IN_FLIGHT | PENDING/retryable | Không mất payload |
| HTTP ACK R1 | IN_FLIGHT R1 | ACKED R1 | Chỉ clear dirty nếu không có edit mới |
| HTTP 409/412 | IN_FLIGHT | CONFLICT | Giữ local content + remote metadata |
| HTTP 401 | IN_FLIGHT | Paused/auth required | Không retry spam token sai |
| Local edit R2 while R1 in-flight | R1 active | R1 + new R2 pending | UI hiển thị R2 |
| Delete offline | Active note | Tombstone + D1 pending | Cùng transaction |
| Old GET after delete | Tombstone pending | Unchanged | Không resurrect |
| Account switched | A active → B | B scope only | A data không hiện, worker không dùng B token |

**Đừng gộp 401 với 503:** 401 là vấn đề phiên/authorization cần tương tác/refresh auth theo policy, còn 503 thường là lỗi tạm có thể retry/backoff. 409/412 là xung đột logic không nên tự retry vô hạn.

### 8.3. WorkManager job uniqueness không phải operation idempotency

`enqueueUniqueWork("sync-$accountId", ExistingWorkPolicy.KEEP, request)` có thể tránh xếp chồng nhiều WorkRequest cùng tên trong một số tình huống, nhưng:
- WorkManager vẫn có thể retry/re-execute vì OS/process behavior;
- HTTP response có thể bị mất dù server đã commit;
- operation từ Room có thể được worker thứ hai đọc lại sau crash;
- unique work **không** thay idempotency key và dedup ở server.

Nên có **một** operation ID bền, conditional revision và handler server idempotent cho thao tác lặp. Nếu nhiều account được phép queue cùng thiết bị, unique work name phải scoped và logout/token policy được enforce.

### 8.4. Chỉ báo “Đã lưu” và “Đã đồng bộ” khác nhau

| UI text | Được hiện khi | Không được hiện khi |
| --- | --- | --- |
| “Đã lưu trên thiết bị” | Room transaction đã commit | Chưa commit, disk full |
| “Chờ đồng bộ” | Có pending operation | Worker enqueue thành công nhưng không có local write |
| “Đang đồng bộ” | Có worker/sync attempt active thực | Chỉ thấy network CONNECTED |
| “Đã đồng bộ” | ACK đúng operation và không có local edit mới | 503, timeout, ACK R1 khi R2 pending |
| “Cần xử lý xung đột” | Server phản hồi conflict, giữ hai nhánh | HTTP 503 transient |
| “Cần đăng nhập lại” | Auth invalid, action required | Offline thuần túy |

Đây là microcopy **đề xuất**, cần bản địa hóa/điều chỉnh sản phẩm; bản chất state phải đúng. Một toast “Saved” trước khi Room commit là lỗi nghiệm thu nếu process bị kill và edit mất.

## 9. Hợp đồng đồng bộ, backend và conflict

### 9.1. Một API contract giả định có thể kiểm

Ví dụ **để thống nhất test**, không phải API hiện có:

```http
PUT /v1/accounts/A/notes/N01
Authorization: Bearer <TEST_TOKEN_A>
Idempotency-Key: R1
If-Match: "10"
Content-Type: application/json

{
  "title": "Kotlin căn bản",
  "body": "Ghi chú Kotlin bản sửa offline",
  "clientOperationId": "R1"
}
```

Nếu backend dùng ETag, `If-Match: "10"` chỉ là **ETag opaque giả** của fixture; không phải numeric serverRevision tự suy ra thành ETag trong mọi server. Với server dùng số `serverRevision` thay HTTP ETag, contract có thể dùng field `baseRevision` hoặc request header riêng đã được API định nghĩa. **Không dùng cùng lúc hai cách mà không có server agreement.**

### 9.2. Phản hồi thành công phải đủ để ack đúng operation

```http
HTTP/1.1 200 OK
ETag: "11"
Content-Type: application/json

{
  "operationId": "R1",
  "noteId": "N01",
  "serverRevision": 11,
  "status": "applied"
}
```

Worker/Repository cần kiểm:
- response thuộc đúng account/note/operation;
- idempotency duplicate response không làm commit lại một effect khác;
- server revision mới hơn (hoặc ETag mới hợp lệ theo contract);
- transaction ACK có guard localChangeSeq/operation ID;
- pending R2 nếu tồn tại vẫn pending.

Không coi 2xx từ request **khác operation** là ACK cho R1.

### 9.3. HTTP error policy tối thiểu

| Phản hồi | Ý nghĩa phổ biến | Acceptance |
| --- | --- | --- |
| Offline/IO timeout | Chưa biết server đã commit hay chưa | Retry **cùng operationId**, không drop |
| 408/429/5xx | Thường transient hoặc throttling | Backoff, có giới hạn, tôn trọng Retry-After nếu API hỗ trợ |
| 400/422 | Payload không hợp lệ | Không loop mãi; actionable error/data preserved |
| 401 | Token không hợp lệ/hết hạn | Pause/refresh auth theo policy, không gửi token B cho A |
| 403 | Không có quyền | Fail/action required; không bypass auth |
| 404 | Note không tìm thấy | Xử lý theo create/update/delete contract, không tự ghi đè |
| 409/412 | Conflict/version precondition fail | Giữ local, lưu conflict metadata và cho người dùng quyết định hoặc merge theo policy |
| 2xx đúng operation | Server áp dụng hoặc dedup response xác nhận | Transaction ACK có guard |
| 2xx nhưng body không đúng contract | Không đủ để xác nhận | Log diagnostic không PII, giữ retry/triage |

**Quan trọng:** Không mọi timeout nghĩa là server chưa commit; do đó idempotency mới cần thiết. `at-least-once` worker execution cộng server-side dedup có thể tạo hiệu ứng nghiệp vụ **effectively once** theo contract, **không** có “exactly-once delivery” tuyệt đối giữa thiết bị và HTTP.

### 9.4. Conflict safe policy trước khi biết cách merge

MVP không cần CRDT/cộng tác realtime, nhưng phải **không mất dữ liệu** khi server trả conflict:
1. Giữ local body/current draft và outbox metadata.
2. Lưu snapshot server mới/`serverRevision`/ETag riêng hoặc cấu trúc conflict record.
3. Hiển thị “Phiên bản trên máy chủ đã thay đổi; chọn giữ bản nào/sao chép nội dung”.
4. Chỉ sau user choice/merge policy được phê duyệt mới sinh operation mới với revision base đúng.
5. Kiểm server từ chối nếu token/account không hợp lệ.
6. Không dùng clock time `updatedAtMs` để auto chọn “mới hơn” khi đồng hồ hai thiết bị lệch.

Nếu đồ án thiếu UX merge, có thể chấp nhận **quarantined conflict + export/copy both contents** và một yêu cầu người dùng lựa chọn, miễn không âm thầm ghi đè.

### 9.5. Download apply guard

Pseudo-logic:

```kotlin
suspend fun considerRemoteSnapshot(
    accountId: String,
    noteId: String,
    remoteRevision: Long,
    remoteBody: String
): ApplyDecision = database.withTransaction {
    val local = dao.find(accountId, noteId)
        ?: return@withTransaction ApplyDecision.InsertIfAllowed

    val hasPending = outboxDao.hasUnackedFor(accountId, noteId)
    if (hasPending || local.deletedAtMs != null) {
        return@withTransaction ApplyDecision.SkippedDirty
    }
    if (local.serverRevision != null &&
        remoteRevision <= local.serverRevision) {
        return@withTransaction ApplyDecision.SkippedOld
    }

    dao.applyRemoteRevision(
        accountId, noteId, remoteRevision, remoteBody
    )
    ApplyDecision.Applied
}
```

**Đây là pseudocode minh họa**, cần khai `database`/`dao`/`outboxDao`/`ApplyDecision`/imports trước khi build. Nhánh `InsertIfAllowed` chỉ được dùng nếu account/tombstone/cursor policies cho phép, để không hồi sinh note đã xóa. Transaction phải bao trùm **kiểm guards và write**; nếu tách ngoài transaction, F2/F5 race vẫn xảy ra.

### 9.6. Retention/cursor và tombstone không được là mục “sẽ làm sau” vô hạn

Nếu server sync dùng pull cursor, phải định nghĩa:
- cursor chỉ được tiến sau khi phần download đủ để apply an toàn;
- khi local pending, có thể staging remote snapshot nhưng không overwrite;
- duplicate page/old response không gây hồi sinh tombstones;
- tombstone retention đủ cho thiết bị offline lâu hoặc server contract;
- cleanup ACK history chỉ khi không phá idempotency/recovery;
- account isolation cho mọi cursor/staging row.

Nếu dự án demo chỉ có một note backend fake mà không có pagination/cursor, có thể **chốt out-of-scope cursor optimization** nhưng vẫn phải test duplicate/out-of-order response ở mức fixture, vì đó là yêu cầu an toàn dữ liệu Must.

## 10. Giao diện, lỗi và vòng đời ứng dụng trong scope

### 10.1. Màn hình và trạng thái tối thiểu

| Screen | Loading | Empty | Content | Error/offline |
| --- | --- | --- | --- | --- |
| List | Đang mở Room/khởi data | Chưa có note | Preview rows | Banner offline, còn data local |
| Detail | Đang lấy Room row | Note deleted/not found | Title/body | Không lộ note account khác |
| Editor | Đang load draft | New note | Text fields/save | Disk full/stale edit cần action |
| Sync status | Đang kiểm outbox | Không có pending | Pending/ACK/conflict | Auth required/retry later |
| Settings | Đang xác định session | Chưa chọn account | Account A/B | Logout, privacy policy |

**Không tạo spinner vô hạn** chỉ vì server offline. Nếu DB có data local, list phải hiển thị được ngay; nếu DB trống thật, thể hiện empty state rõ thay vì “Lỗi mạng” sai bản chất.

### 10.2. Save UX theo thứ tự bền vững

```text
Tap Save
  -> Disable double-submit only during local commit
  -> Repository validates data and CAS sequence
  -> Room transaction note + outbox
  -> UI receives SavedLocal
  -> Show "Đã lưu trên thiết bị · Chờ đồng bộ"
  -> WorkManager scheduled opportunistically
  -> Worker eventually attempts upload
  -> ACK updated in Room
  -> UI badge changes to "Đã đồng bộ"
```

**Không chặn nút Back cho đến khi mạng có lại**. Sau commit Room, Back về list vẫn thấy bản mới. Nếu Save chưa commit do disk-full, UI phải báo thất bại, giữ form draft trong bộ nhớ để user copy/retry và không hiển thị “Đã lưu”.

### 10.3. Editor stale form

Nếu hai editor của A/N01 cùng mở từ `localChangeSeq=0`:
- Editor1 lưu body X và đẩy seq thành 1.
- Editor2 còn bản cũ, nhấn Lưu.
- Repository guard thấy `expectedLocalSeq=0` ≠ current=1.
- Không âm thầm ghi body Y đè body X.
- UI cho reload/so sánh/copy bản Y, tùy UX đã chốt.

Đây là **concurrency trên cùng thiết bị**, khác conflict 409/412 với backend. Cả hai cần được kiểm nhưng không dùng chung một cờ `error` chung chung.

### 10.4. Process death/rotation/Back

- **Rotation:** ViewModel/`rememberSaveable` giữ state phù hợp, không duplicate upload.
- **Process death sau commit:** note/outbox vẫn tồn tại.
- **Process death trước commit:** không tuyên bố save; form restoration có policy và không thay Room transaction.
- **Back:** từ Detail về list giữ filter/search state theo acceptance.
- **Deep Link:** nếu nhận `note/N01`, vẫn enforce account/session; không coi path ID là quyền truy cập.
- **Logout:** cancel/switch Flow collectors, clear sensitive ephemeral caches, Worker không dùng token của account mới để sync account cũ.

Nếu có form rất dài, không nhét toàn bộ body vào `SavedStateHandle`/Bundle một cách vô hạn vì giới hạn kích thước saved state; dùng Room-backed autosave/draft policy, nhưng phải phân biệt draft chưa explicit Save và đã commit.

### 10.5. Accessibility là tiêu chí, không phải polish cuối

MVP cần:
- nút Save/Delete/Back/Sync có accessible name;
- touch target phù hợp (Material thường hướng dẫn vùng tương tác ít nhất 48dp);
- trạng thái sync không chỉ phân biệt bằng màu;
- labels và errors được screen reader đọc;
- text không bị cắt ở font scale lớn trong những màn bắt buộc;
- focus khi mở dialog conflict/confirmation hợp lý;
- keyboard/IME không che Save/Cancel không thể với tới.

Không yêu cầu hình thức màu sắc giống một app mẫu pixel-perfect, nhưng **khả năng hoàn thành task** phải đạt trên thiết bị/setting được test.

## 11. Catalogue tiêu chí nghiệm thu — từ Must tới test cụ thể

### 11.1. Quy ước một acceptance criterion

Một AC **có thể kiểm** phải có:
- **ID không đổi** trong một baseline (ví dụ `AC-01`).
- **Requirement ID** (ví dụ `M01`).
- **Given:** phiên đăng nhập, Room fixture, API state, mạng, OS.
- **When:** đúng thao tác người dùng hoặc event hệ thống.
- **Then:** UI, Room rows/outbox, server fake response và số lần xử lý rõ.
- **Test tier:** unit/Room/Compose/Worker/E2E, có tên test hoặc manual protocol.
- **Evidence:** log test, assertions, screenshot sanitized, report trên build/thiết bị.

Mỗi AC phải không mâu thuẫn với bất biến I01–I12. Nếu thiếu backend test thì mục liên quan **BLOCKED/NOT_RUN**, không tự ghi PASS nhờ giả định server.

### 11.2. Ma trận traceability yêu cầu → acceptance

| AC ID | Must | Mục tiêu cần nghiệm thu | Fixture/tình huống |
| --- | --- | --- | --- |
| **AC-01** | M01 | List A không lẫn B, đúng 3 notes | F0 |
| **AC-02** | M01/M05 | Filter unread A đúng N01, N03 | F0 |
| **AC-03** | M02 | Detail A/N01 đọc từ Room offline | F0 |
| **AC-04** | M03 | Tạo note offline có outbox | F0 + created ID mới |
| **AC-05** | M04/M07 | Save offline vẫn còn sau relaunch | F1 |
| **AC-06** | M04 | Editor stale không ghi đè local seq mới | F1 + hai editors |
| **AC-07** | M05 | Mark read thay list và outbox atomically | F0 |
| **AC-08** | M06 | Delete local ẩn N03 và giữ tombstone | F5 |
| **AC-09** | M06/M10 | GET cũ không resurrect tombstone | F5 |
| **AC-10** | M08 | Worker được enqueue khi local commit | F1 |
| **AC-11** | M08/M09 | HTTP 503/timeout giữ pending và retry | F1 + fake server |
| **AC-12** | M08/M09 | ACK đúng R1 đổi status, không mất body | F1 |
| **AC-13** | M09 | Gửi lặp R1 không tạo 2 server effects | F1 + idempotent fake |
| **AC-14** | M10 | GET rev10 đến muộn không ghi đè edit | F2 |
| **AC-15** | M10 | ACK R1 đến muộn không ghi đè R2 | F3 |
| **AC-16** | M10 | HTTP 409/412 lưu conflict, giữ local | F1 + remote concurrent edit |
| **AC-17** | M11 | Chuyển A→B không thấy note A/outbox A | F4 |
| **AC-18** | M11 | Late A callback không mutate B/N01 | F4 |
| **AC-19** | M11 | B token không được dùng sync A/R1 | F4 |
| **AC-20** | M12 | Trạng thái “Đã lưu local/Chờ đồng bộ” đúng | F1 |
| **AC-21** | M12 | Không báo “Đã đồng bộ” trước valid ACK | F1 + 503 |
| **AC-22** | M12 | Error states có hướng xử lý | 401/403/422/disk full |
| **AC-23** | M13 | Room migration giữ note/outbox/owner | Old DB fixture |
| **AC-24** | M13 | Unit tests cho conflict guards pass | F2/F3/F5 |
| **AC-25** | M13 | Compose UI tests cho list/filter/Back | F0 |
| **AC-26** | M13 | Instrumented Worker test cho constraints | F1 |
| **AC-27** | M14 | Không lộ token/note body trong logs | Synthetic fixture/privacy check |
| **AC-28** | M14 | Versioned build và test evidence đầy đủ | Release candidate |
| **AC-29** | M01/M07 | Offline cold launch hiển thị local DB | F0, network off |
| **AC-30** | M04/M07 | Process kill giữa local commit không có half-write | F1 + failure injection |
| **AC-31** | M10 | Remote revision cũ/duplicate bỏ qua | F2 hoặc repeat snapshot |
| **AC-32** | M08/M09 | Worker hồi phục sau process death/lease | F1 + interrupted attempt |
| **AC-33** | M06 | Delete conflict có policy, không mất record | F5 + server 412 |
| **AC-34** | M01/M11 | URL/deep link không bypass account | F4 + crafted N01 link |
| **AC-35** | M12/M14 | Control Save/Delete có semantics/a11y | UI fixture |
| **AC-36** | M13/M14 | Smoke tests trên thiết bị/CI tạo report thật | Release candidate |

**Mã AC trong bài là một baseline ví dụ**. Khi tổ chức thêm yêu cầu, tạo mã mới/version baseline chứ không lặng lẽ thay nghĩa của `AC-14`. Các AC phi chức năng về performance/a11y/privacy được cụ thể hóa thêm ở mục 18; không được tự coi một AC là PASS nếu chỉ thấy UI mà chưa kiểm Room/server.

### 11.3. Cách báo kết quả cho một AC

```text
AC-14: Old GET must not overwrite pending local edit
Build: <git-sha>, <versionCode>, <build variant>
Environment: test device/emulator API <level>
Fixture: F2, clean Room DB, A/N01 rev10
Action: GET issued; local save; GET rev10 completed late
Assertions:
  note.body = local new body
  localChangeSeq = 1
  outbox R1 = PENDING
  UI shows local new body
Status: PASS | FAIL | NOT_RUN | BLOCKED
Evidence: <test class/method + report>
Reviewer: <role>
```

**Không hợp lệ:** “Đã xem video demo và có vẻ ổn → PASS”. Video có thể hỗ trợ UX nhưng không chứng minh outbox vẫn tồn tại hoặc không có race.

## 12. Given–When–Then cho chức năng ghi chú

### 12.1. AC-01 — danh sách đúng tài khoản

```gherkin
Feature: Account-scoped note list

Scenario: A sees only A notes
  Given Room contains fixture F0
  And active session account is A
  And network is disconnected
  When A opens the notes list
  Then the list contains N01, N02, N03 for A
  And it does not contain B/N01 content
  And no network request is required for these rows
```

**Evidence:** DAO query có `WHERE accountId=:accountId`, Room instrumentation assert owner của từng row, Compose UI assert expected titles. Nếu server/API chặn truy cập B nhưng Room query lấy nhầm B thì vẫn **FAIL**.

### 12.2. AC-02 — bộ lọc chưa đọc

```gherkin
Scenario: Unread filter for A is deterministic
  Given Room contains fixture F0
  And active account is A
  When A selects "Chưa đọc"
  Then visible note IDs are exactly [N01, N03]
  And N02 is absent
  And B/N01 is absent
  And order is noteId ascending in this acceptance test
```

Sort `noteId ASC` được chốt cho test fixture; nếu sản phẩm thật sort `updatedAtMs DESC,noteId DESC` thì expected order phải được xác định theo timestamps đã seed, **không lấy hai cách sort so chéo**. Định nghĩa target thật trước khi viết assertion.

### 12.3. AC-03 — mở detail offline

```gherkin
Scenario: Detail reads a cached note without Internet
  Given F0 is committed in Room
  And session is A
  And network is OFFLINE
  When A opens note N01
  Then the title is "Kotlin căn bản"
  And the body is "Bản server A rev10"
  And the app does not block waiting for HTTP
  And Back returns to the previous list/filter
```

**Bẫy:** Nếu detail gọi HTTP trước rồi hiển thị Room như “fallback”, cần kiểm chính đường offline không bị spinner vô hạn. Không cần assert số HTTP calls = 0 trong mọi kiến trúc nếu repository cho phép optional refresh, nhưng **không được đòi HTTP thành công mới render local**.

### 12.4. AC-04 — tạo note offline

```gherkin
Scenario: New note creation is durable without network
  Given account A is active and network is OFFLINE
  And note N04 does not exist under account A
  When A creates note N04 with title "Lifecycle"
  And taps Save
  Then Room contains exactly one A/N04 with that title
  And Room contains one pending create operation for A/N04
  And the app shows "Đã lưu trên thiết bị"
  And after process restart A/N04 still exists
```

“Exactly one” cần xét operation uniqueness: nếu user double-tap trong lúc commit, phải bảo đảm không tạo hai note cùng logical ID hoặc hai operation không có policy. Test `N04` là ID fixture mới; trong production có thể dùng UUID/ULID có collision policy.

### 12.5. AC-05 — edit offline và relaunch

```gherkin
Scenario: Local edit survives restart
  Given F0 with A/N01 serverRevision 10 and localSeq 0
  And network is OFFLINE
  When A saves body "Ghi chú Kotlin bản sửa offline"
  Then the commit returns SavedLocal(seq=1)
  And Room A/N01 has that body and localChangeSeq 1
  And R1 is PENDING with baseServerRevision 10
  And after force-stop/relaunch the same body appears
  And sync status is "Chờ đồng bộ"
```

**Phân biệt**: Force-stop/kill của test không phải luôn xảy ra *giữa* database transaction; AC-05 kiểm persistence **sau** commit. AC-30 mới là fault-injection giữa các bước transaction.

### 12.6. AC-06 — editor cũ không ghi đè editor mới

```gherkin
Scenario: Two editors opened from seq 0
  Given A/N01 has localChangeSeq 0
  And editor X and editor Y both loaded seq 0
  When editor X saves body "X" and increments seq to 1
  And editor Y attempts to save body "Y" with expected seq 0
  Then the second save returns StaleEditor
  And Room body remains "X"
  And no operation for rejected Y is enqueued
  And the UI offers reload/compare/copy Y
```

Đây là optimistic concurrency control **cục bộ**. Không “sửa” bằng bỏ `expectedSeq` check và cho edit sau đè bản mới âm thầm.

### 12.7. AC-07 — đánh dấu đã đọc không làm mất dữ liệu

```gherkin
Scenario: Mark read updates filter and outbox together
  Given F0 and account A with unread IDs N01,N03
  And network is OFFLINE
  When A marks N01 as read
  Then A/N01 isRead is true in Room
  And unread filter now shows exactly N03
  And an update operation is persisted in outbox
  And A/N01 body is unchanged
  And B/N01 is unchanged
```

Nếu đánh dấu đã đọc là **chỉ local preference** theo scope, không cần outbox; nhưng phải **chốt và sửa AC-07 tương ứng** thay vì lúc demo có lúc không. Baseline bài này chọn **sync read status** để kiểm transaction/state rõ.

### 12.8. AC-08 — xóa offline

```gherkin
Scenario: Delete note offline without losing sync intent
  Given F0 and account A
  And network is OFFLINE
  When A deletes N03 and confirms
  Then N03 disappears from A's active list
  And A/N03 has a tombstone in Room
  And delete operation D1 is PENDING
  And B/N01 and A/N01 remain intact
```

Acceptance không bắt buộc người dùng nhìn thấy raw tombstone; QA cần kiểm trong DB/test helper. Nếu policy có Undo trong 5 giây, đó là một bổ sung scope phải test riêng.

### 12.9. AC-09 — không hồi sinh ghi chú đã xóa

```gherkin
Scenario: Delayed GET does not resurrect pending tombstone
  Given AC-08 completed, D1 still PENDING
  When a delayed GET response for A/N03 rev7 arrives
  Then repository rejects or safely stages the stale snapshot
  And A/N03 remains hidden/deleted locally
  And D1 remains PENDING
```

Nhớ `Given AC-08 completed` ở đây là trong **cùng setup của scenario liên kết rõ**, không nói fixture F5 cộng với F1. Trong test cần seed phần tombstone như điều kiện đầu vào, không phụ thuộc thứ tự chạy test methods.

### 12.10. AC-29 — cold launch offline

```gherkin
Scenario: App opens from persistent local source while offline
  Given F0 data was committed in a previous app process
  And the process was fully terminated
  And network is OFFLINE
  When the app is launched again as account A
  Then the list becomes usable with A notes from Room
  And N01 detail opens without server response
  And the app does not show a permanent loading indicator
```

Một test UI chỉ xoay màn hình (activity recreation) không thay cold process launch, và một fake repository unit test không chứng minh Room disk persistence. Cần instrumented or E2E setup phù hợp.

## 13. Given–When–Then cho đồng bộ và race conditions

### 13.1. AC-10 — lên lịch Worker không phải đã đồng bộ

```gherkin
Scenario: Save schedules durable sync work
  Given account A and network OFFLINE
  When AC-05 local transaction commits R1=PENDING
  Then the repository schedules sync for account A
  And local UI immediately shows pending
  And no server ACK is fabricated
  And R1 stays persisted if Worker cannot start
```

WorkManager constraints có thể khiến job `ENQUEUED` và chưa chạy; đó là **đúng**, không là fail. Test có thể assert `WorkInfo` ở trạng thái phù hợp, không yêu cầu chạy tức thì khi OFFLINE.

### 13.2. AC-11 — HTTP 503 và timeout giữ outbox

```gherkin
Scenario: Transient backend failure does not drop local edit
  Given F1 after t3 with R1=PENDING
  And fake network becomes CONNECTED
  And fake server responds HTTP 503 for R1
  When a sync attempt runs
  Then R1 remains retryable
  And Room still contains the new A/N01 body
  And UI does not show "Đã đồng bộ"
  And a later attempt uses the same operationId R1
```

Timeout có thể xảy ra **sau** khi server thực sự nhận request. Không assert “server chắc chưa áp dụng” khi không có response; chính vì không chắc mà retries phải idempotent.

### 13.3. AC-12 — ACK đúng operation mới clear pending tương ứng

```gherkin
Scenario: Valid ACK marks the correct operation applied
  Given R1 is PENDING for A/N01 localSeq 1
  And no newer local edit exists
  When server confirms operation R1 with revision 11
  Then Room records R1 as ACKED exactly once
  And A/N01 serverRevision becomes 11
  And the local new body remains unchanged
  And UI shows SYNCED
```

Tách `operation status` và `note status`. Nếu R2 đã sinh trước ACK R1, kết quả khác (AC-15): note **không** được xem là SYNCED.

### 13.4. AC-13 — duplicate request không duplicate effect

```gherkin
Scenario: Lost response leads to duplicate HTTP delivery
  Given server already applied R1 but response was lost
  And Room still has R1=PENDING
  When Worker retries the same R1 with the same idempotency key
  Then server returns the original result or equivalent dedup ACK
  And server note is not duplicated or applied as a second edit
  And Room can ACK R1 after validating response
```

**Điều kiện nền:** Server hỗ trợ idempotency/dedup đúng contract. Nếu fake server chỉ trả 2xx bất kể key mà nhân đôi history, AC-13 phải FAIL; không thể “pass” bằng cách bỏ assert server side effect.

### 13.5. AC-14 — remote GET đến muộn

```gherkin
Scenario: Older remote snapshot arrives after local save
  Given A/N01 serverRevision 10 and localSeq 0
  And a GET for A/N01 has started
  When A saves a newer body locally as seq 1 with R1=PENDING
  And delayed GET returns serverRevision 10 and old body
  Then Room keeps the newer local body
  And localChangeSeq remains 1
  And R1 remains PENDING
  And UI does not flicker to the old body
```

Không được chỉ kiểm `remoteRevision <= local.serverRevision` vì trong F2 cả hai bằng 10. Phải kiểm **dirty/outbox guard cùng transaction**.

### 13.6. AC-15 — ACK R1 không dập R2

```gherkin
Scenario: ACK for an earlier edit must not clear a later edit
  Given A/N01 was edited as seq1 with R1
  And then edited again as seq2 with R2
  When server ACKs R1 with serverRevision 11
  Then R1 may become ACKED
  And R2 remains PENDING or otherwise not lost
  And Room body remains content of seq2
  And note UI is not marked fully SYNCED
```

**Dữ kiện rõ:** R2 được tạo từ bản base của R1 theo chính sách queue tuần tự. Khi server cần `If-Match` mới, Worker phải lấy revision mới cho R2/rebase hoặc báo conflict; không gửi R2 với stale base rồi auto đánh ACK.

### 13.7. AC-16 — xung đột server revision

```gherkin
Scenario: Server changed after local edit base revision
  Given A/N01 local edit R1 based on revision 10
  And server has independently advanced to revision 12
  When Worker submits R1 with revision precondition 10
  And server rejects it with HTTP 412
  Then A/N01 local edit remains accessible
  And R1 is not falsely ACKED
  And the conflicting remote version is recorded/staged safely
  And UI exposes a conflict resolution action
```

Không làm `last write wins` bằng cách lấy `System.currentTimeMillis()` trên thiết bị rồi áp chồng server rev12. Đồng hồ và network ordering không phải thứ tự nhân quả bảo đảm.

### 13.8. AC-31 — rev cũ/duplicate server snapshot

```gherkin
Scenario: Old and duplicate snapshots are idempotently ignored
  Given A/N01 local clean revision 12
  When a remote response with revision 11 arrives
  And then revision 12 arrives again
  Then neither response regresses body/revision
  And no duplicate outbox operation is created
  And UI remains consistent
```

Đây là **fixture độc lập** khác F2: note ở đây **clean** và đã có serverRevision 12. Cần test cả `old < current` và `duplicate == current`.

### 13.9. AC-32 — Worker bị hủy giữa upload

```gherkin
Scenario: Worker process stops after server may have accepted R1
  Given R1 exists durably in Room
  And a sync attempt is interrupted before ACK is saved
  When app restarts and Worker reschedules
  Then R1 is still recoverable
  And any IN_FLIGHT lease is handled
  And retried request uses the original operationId
  And no newer local edit is overwritten
```

Nếu app crash giữa send và ACK Room commit, việc gửi lại R1 là **bình thường**. Hợp đồng idempotency server mới quyết định không có side effect lặp.

### 13.10. AC-33 — delete conflict cũng phải giữ quyền chọn

```gherkin
Scenario: Delete was based on an outdated server revision
  Given local tombstone for A/N03 and delete D1=PENDING
  And server independently updated N03
  When D1 receives HTTP 412
  Then local tombstone remains safe
  And D1 transitions to conflict state
  And user/admin policy decides whether to delete remote update
  And an old GET cannot silently resurrect N03
```

Không tự xóa tombstone để “hết conflict”; như vậy sẽ làm lỗi AC-09 và có thể phát lại dữ liệu user đã yêu cầu xóa.

## 14. Given–When–Then cho account, lỗi và quyền riêng tư

### 14.1. AC-17 — chuyển A sang B

```gherkin
Scenario: Switching accounts never shows previous account data
  Given F0 and account A is active
  When A logs out and B logs in
  Then the notes screen contains only B-owned rows
  And B/N01 shows "Private B rev3"
  And A/N01 contents are not visible
  And account-scoped Flow collectors have been switched
```

Nếu app hỗ trợ local profiles, có thể giữ encrypted A rows ẩn trong Room tùy policy; AC yêu cầu **không hiển thị/lộ A cho B**, không bắt buộc mọi implementation phải xóa mọi bytes khi logout (điều đó có thể làm mất pending edit).

### 14.2. AC-18/19 — callback cũ và token scope

```gherkin
Scenario: Late A sync callback cannot mutate B note
  Given A/N01 has pending R1
  And account A has logged out
  And account B is now active
  When callback from A's earlier sync request completes
  Then it cannot update B/N01
  And it cannot use B credentials to upload A/R1
  And any authorized A-only bookkeeping remains scoped to A
```

**Đặc biệt:** Không phụ thuộc vào một biến toàn cục `currentToken` đọc “lúc Worker chạy” nếu operation thuộc account A; accountId của operation và phiên credentials phải được kiểm trước khi gửi.

### 14.3. AC-20/21 — thông điệp phải đúng thật

```gherkin
Scenario: UI reports local save and pending accurately
  Given A/N01 was edited offline and R1 is pending
  When the list and detail screens render
  Then they show the new local content
  And they indicate "Đã lưu trên thiết bị" or "Chờ đồng bộ"
  And they do not indicate full synchronization
  Until a valid ACK for all relevant changes is committed
```

Không dựa vào `isConnected=true` để ghi “Đã đồng bộ”; Wi-Fi kết nối không nói server đã áp dụng.

### 14.4. AC-22 — phân biệt lỗi có hướng xử lý

```gherkin
Scenario Outline: Error states are actionable
  Given account A has an unsynced edit
  When <failure> occurs
  Then local content remains accessible
  And the UI displays <state>
  And next action follows <policy>

Examples:
  | failure           | state                   | policy               |
  | HTTP 503          | Chờ thử lại             | Retry/backoff        |
  | HTTP 401          | Cần đăng nhập lại       | Refresh/auth         |
  | HTTP 412          | Có xung đột phiên bản  | Resolve conflict     |
  | disk full on Save | Chưa thể lưu            | Free space/retry     |
```

**Disk-full là khác:** nếu transaction không commit, không được nói dữ liệu đã tồn tại bền vững trong Room. UX có thể giữ unsaved draft trong bộ nhớ/cho copy để giảm mất dữ liệu, nhưng nếu process chết trước khi lưu thì capstone **không hứa** đã lưu draft đó. Cần ghi rõ chính sách form restoration.

### 14.5. AC-27/34 — privacy và Deep Link

```gherkin
Scenario: Link to another account note does not expose it
  Given active account B
  And A/N01 exists
  When a crafted link requests the note ID N01
  Then the app resolves in B's scope or rejects the request
  And does not display A/N01 body
  And no debug log exposes A content or tokens
```

**Không chỉ bảo vệ client UI:** Backend phải kiểm ownership bằng token/ACL; client-side filter dễ bị bypass nếu server endpoint nhận `accountId` tự khai mà không xác thực. Với test offline, Room access scope là lớp bảo vệ bắt buộc.

### 14.6. AC-30 — atomic failure injection

```gherkin
Scenario: Process interrupted during local save
  Given A/N01 is at seq0 and outbox is empty
  When a deliberately instrumented crash/rollback happens
       before the Room transaction is committed
  Then neither note seq1 nor R1 is committed
  And the previous note content remains intact

Scenario: Process stops after transaction committed
  Given Room commit completed for seq1 and R1
  When process is terminated and relaunched
  Then both note seq1 and R1 are present
  And no half-saved state is observed
```

Để test **giữa transaction**, cần fault-injection/test database harness trong app test build; kill process tùy thời điểm có thể không deterministically dừng đúng boundary. Không sử dụng DB production để ép crash.

## 15. Kiến trúc kiểm thử: mỗi lớp chứng minh một điều

### 15.1. Test pyramid cho capstone

```text
                    +-------------------------+
                    |  Device / E2E smoke     |
                    | offline->restart->sync  |
                    +------------+------------+
                                 |
                    +------------v------------+
                    |  Android instrumented   |
                    | Room/Compose/WorkManager|
                    +------------+------------+
                                 |
                    +------------v------------+
                    | Kotlin JVM unit tests   |
                    | reducer/guards/decision |
                    +-------------------------+
```

**Tầng nào dùng để trả lời câu hỏi nào?**

| Tầng | Mục tiêu | AC ví dụ | Không tự chứng minh |
| --- | --- | --- | --- |
| JVM pure tests | Rule quyết định snapshot/ACK, validation, reducer | AC-06/14/15/16/31 | SQLite có transaction thật |
| Room instrumentation | SQL predicate, composite keys, transaction, migration | AC-01/05/08/23/30 | UI nhìn đẹp/accessible |
| Compose UI instrumentation | Filter, Save/status, Back, semantics | AC-02/20/25/35 | HTTP idempotency server |
| WorkManager testing | WorkRequest constraints, Worker wiring, persisted scheduling | AC-10/11/26/32 | OS sẽ chạy đúng một lần |
| Fake backend integration | 2xx/503/412/duplicate R1, token scope | AC-11/12/13/16/19 | Production backend auth thật |
| Device/E2E | Offline mode, process restart, login switch, migration launch | AC-05/17/29/34/36 | Bao trùm mọi Android OEM/API |
| Static/security review | Permissions, exported components, credentials/log redaction | AC-27/34 | Không có lỗ hổng tương lai |

Không ép mọi assertion vào một E2E test kéo dài 5 phút; khi fail sẽ khó tìm root cause và kém ổn định. Dùng E2E để kiểm **đường nối các tầng**, còn business invariants nên có test nhỏ quyết định.

### 15.2. Điều kiện fixture và test isolation

Mọi test cần:
- xác định `activeAccount` trước test;
- seed **một** trong F0–F5, không dùng state còn lại từ test trước;
- fake network có response/delay kiểm soát;
- fake clock cho các quy tắc dựa thời gian, không dùng `Thread.sleep` vô định;
- Room in-memory hoặc on-disk test DB tùy mục tiêu;
- WorkerFactory/TestDriver test instance nếu cần;
- sau test đóng DB, cancel collectors/cleanup jobs và xác minh test environment không dùng data production.

**Không** chạy parallel shards dùng cùng backend sandbox A/N01 mutable nếu chúng có thể ghi đè nhau; namespace mỗi run riêng (`testRunId`) hoặc fake server instance độc lập.

### 15.3. Không để fake cho pass một contract mà implementation thật không có

Ví dụ sai:
- Fake server trả `200` cho retry R1 bất kể key, nhưng server production thật có thể tạo 2 versions.
- Fake DAO là `mutableListOf` không có transaction, song assertion nói “atomic”.
- Fake login chỉ đổi `activeAccount` ở ViewModel, nhưng Room queries thiếu account filter.
- UI test gửi danh sách giả N01/N03 vào Compose, rồi kết luận SQL đúng.

Đúng là **đặt tên test và evidence theo boundary**. `UnitFakeRemoteTest` không thể thay `ServerIdempotencyContractTest`, dù cả hai pass.

## 16. Ví dụ test cụ thể để làm acceptance tự động

### 16.1. Unit test hàm quyết định remote snapshot

Giữ decision function pure để test nhanh:
```kotlin
data class LocalVersion(
    val serverRevision: Long?,
    val localChangeSeq: Long,
    val hasUnackedOperation: Boolean,
    val isTombstone: Boolean
)

enum class RemoteApplyDecision {
    APPLY,
    SKIP_PENDING_LOCAL,
    SKIP_DELETED,
    SKIP_OLD_OR_DUPLICATE
}

fun decideRemoteApply(
    local: LocalVersion,
    remoteRevision: Long
): RemoteApplyDecision = when {
    local.isTombstone ->
        RemoteApplyDecision.SKIP_DELETED
    local.hasUnackedOperation ->
        RemoteApplyDecision.SKIP_PENDING_LOCAL
    local.serverRevision != null &&
        remoteRevision <= local.serverRevision ->
        RemoteApplyDecision.SKIP_OLD_OR_DUPLICATE
    else -> RemoteApplyDecision.APPLY
}
```

Một số tests thuần JVM:
```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class RemoteApplyDecisionTest {

    @Test
    fun staleDownloadDoesNotWinOverPendingLocalEdit() {
        val local = LocalVersion(
            serverRevision = 10,
            localChangeSeq = 1,
            hasUnackedOperation = true,
            isTombstone = false
        )
        assertEquals(
            RemoteApplyDecision.SKIP_PENDING_LOCAL,
            decideRemoteApply(local, remoteRevision = 10)
        )
    }

    @Test
    fun olderCleanRevisionIsIgnored() {
        val local = LocalVersion(
            serverRevision = 12,
            localChangeSeq = 0,
            hasUnackedOperation = false,
            isTombstone = false
        )
        assertEquals(
            RemoteApplyDecision.SKIP_OLD_OR_DUPLICATE,
            decideRemoteApply(local, remoteRevision = 11)
        )
    }

    @Test
    fun pendingDeleteBlocksRemoteResurrection() {
        val local = LocalVersion(
            serverRevision = 7,
            localChangeSeq = 1,
            hasUnackedOperation = true,
            isTombstone = true
        )
        assertEquals(
            RemoteApplyDecision.SKIP_DELETED,
            decideRemoteApply(local, remoteRevision = 7)
        )
    }
}
```

**Giới hạn đúng:** Hàm pure trên không tự chứng minh transaction guard chạy tại thời điểm apply trong Room, không kiểm account ID, ACK ordering hay xử lý server revision nullable cho note mới. Cần bổ sung Room/integration tests theo AC. `localChangeSeq` trong hàm không được so trực tiếp với `remoteRevision` vì chúng là hai dòng thời gian khác nhau.

### 16.2. Room DAO truy vấn account và unread

Với `NoteEntity` đã mô tả ở mục 7, một DAO ví dụ:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesQueryDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND deletedAtMs IS NULL
        ORDER BY noteId ASC
        """
    )
    fun observeActiveNotes(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND isRead = 0
          AND deletedAtMs IS NULL
        ORDER BY noteId ASC
        """
    )
    fun observeUnread(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?
}
```

`ORDER BY noteId ASC` chỉ để fixture F0 deterministic, không bắt buộc UX sản phẩm phải sort alphabetic. Query production với list lớn nên projection + Paging và index phù hợp; đừng tải toàn body bằng `SELECT *` nếu list chỉ cần title. Nếu Room Entity khai `Boolean isRead`, SQLite lưu giá trị tương ứng cho `false`, nhưng phải kiểm Room compiler và schema thực.

### 16.3. Instrumented Room test A/B và unread

```kotlin
// PSEUDOCODE có cấu trúc thực của một instrumented test.
// Cần khai NotebookDatabase, seedF0, driver/KSP/Room version.
@RunWith(AndroidJUnit4::class)
class AccountScopedNotesTest {

    @Test
    fun unreadAContainsOnlyN01AndN03() = runTest {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        val db = Room.inMemoryDatabaseBuilder(
            context,
            NotebookDatabase::class.java
        ).build()

        try {
            seedF0(db) // A/N01,N02,N03 + B/N01
            val result = db.notesQueryDao()
                .observeUnread("A")
                .first()

            assertEquals(
                listOf("N01", "N03"),
                result.map { it.noteId }
            )
            assertTrue(
                result.all { it.accountId == "A" }
            )
            assertFalse(
                result.any { it.title == "Ghi chú riêng của B" }
            )
        } finally {
            db.close()
        }
    }
}
```

**Không copy nguyên và gọi là compilable**: snippet bỏ imports, `NotebookDatabase` và `seedF0` do project quyết định; với DB test entity chỉ nằm trong `androidTest`, phải cấu hình Room/KSP test variant. Điểm quan trọng là **assert Room thật**, không chỉ truyền input giả vào Compose.

### 16.4. Transaction test cho Save + outbox

Pseudo-sequence:
```text
1. Seed A/N01 localSeq=0, no outbox.
2. Call repository.saveDraft(A,N01,...,expectedSeq=0).
3. Await suspend method returns SavedLocal(1).
4. Read actual Room notes/outbox in SAME test DB:
      note body = new
      note localSeq = 1
      exactly one R1 PENDING
      R1.accountId=A, R1.noteId=N01
5. Inject failure before commit and assert both old states.
6. Repeat after commit then process restart with file-backed DB.
7. Verify no half-write and no duplicate op from double tap.
```

Một in-memory test không thể chứng minh persistence sau **process death** vì in-memory database vốn biến mất khi process dừng; dùng file-backed test DB trên thiết bị cho AC-05/30.

### 16.5. Test Ack stale qua repository

```kotlin
// Harness idea: all calls work with a seeded Room DB.
// API names below refer to a planned test harness, not
// functions already implemented in the capstone.
@Test
fun ackR1DoesNotClearNewerR2() = runTest {
    val h = createHarnessForFixture("F3")
    h.saveLocalEdit("A", "N01", "edit1") // R1, seq 1
    h.saveLocalEdit("A", "N01", "edit2") // R2, seq 2

    h.deliverAck(
        accountId = "A",
        noteId = "N01",
        operationId = "R1",
        serverRevision = 11
    )

    val note = h.readNote("A", "N01")
    assertEquals("edit2", note.body)
    assertEquals(2L, note.localChangeSeq)
    assertEquals("PENDING", h.readOperation("R2").status)
}
```

**Cần viết harness thật** có scheduler, DAO, test server và assertions cho R1; không tự suy test đã được chạy. Điều nghiệm thu là R2/body mới không mất, không chỉ R1 chuyển ACK.

### 16.6. Compose UI test cho filter/status

```kotlin
// Template; NotebookScreen, NotePreview, status
// được cung cấp bởi app/test fixture.
class NotesScreenAcceptanceTest {
    @get:Rule val rule = createComposeRule()

    @Test
    fun pendingStateAndUnreadFilterAreVisible() {
        val fixture = listOf(
            NotePreview("N01", "Kotlin căn bản",
                false, SyncStatus.PENDING),
            NotePreview("N02", "Room DAO",
                true, SyncStatus.SYNCED),
            NotePreview("N03", "Jetpack Compose",
                false, SyncStatus.SYNCED)
        )

        rule.setContent {
            NotebookScreen(
                notes = fixture,
                unreadOnly = true
            )
        }

        rule.onNodeWithTag("note_N01").assertIsDisplayed()
        rule.onNodeWithTag("note_N03").assertIsDisplayed()
        rule.onNodeWithTag("note_N02").assertDoesNotExist()
        rule.onNodeWithTag("sync_pending").assertExists()
    }
}
```

Nếu dùng `LazyColumn` nhiều rows, item ngoài viewport không hiện trong semantics tree chưa chắc đã bị filter; với AC-02 cần query/filter unit test riêng. `NotebookScreen` là Composable phải được triển khai, test rule/imports cũng phải thêm theo project. Test không thay backend acceptance.

### 16.7. WorkManager test cho eligibility và result

```text
Given R1=PENDING in persistent Room
And WorkerFactory is injected with fake server
And WorkManager test harness initialized exactly once
When TestDriver sets required constraints met
And Worker executes an attempt
Then:
  with fake 503 -> Worker returns Retry, R1 remains pending
  with fake ACK R1 -> R1 becomes ACKED
  with fake 412 -> R1 becomes CONFLICT, body kept
```

`WorkManagerTestInitHelper`/`TestDriver` giúp điều khiển eligibility; cần đợi `WorkInfo` completion và Room state, không chỉ gọi `enqueue()`/`setAllConstraintsMet()` rồi assert thành công. Test này **không mô phỏng đầy đủ Doze/JobScheduler/OS kill semantics**. Với WorkManager đã tự init bằng AndroidX Startup/Hilt, cấu hình test Application để tránh double-init.

### 16.8. Deterministic race test không dùng sleep ngẫu nhiên

Ví dụ hạ tầng:
```kotlin
class ControlledRemoteApi {
    val requested =
        kotlinx.coroutines.CompletableDeferred<Unit>()

    val response =
        kotlinx.coroutines.CompletableDeferred<RemoteNote>()

    suspend fun getNote(): RemoteNote {
        requested.complete(Unit)
        return response.await()
    }
}
```

Test:
```text
1. Start repository.download(A/N01) in test scope.
2. await api.requested.
3. repository.saveDraft(A/N01,newBody,expectedSeq=0).
4. Assert Room local seq1 + pending R1.
5. api.response.complete(oldSnapshotRev10).
6. await download completion.
7. Assert Room still local newBody + R1 pending.
```

`RemoteNote`/repository functions là harness types chưa khai; điều cốt lõi là **điều khiển thứ tự sự kiện bằng CompletableDeferred**, không dựa vào `Thread.sleep(100)` vốn phụ thuộc CPU/CI scheduling.

## 17. Ma trận kiểm thử chính thức của capstone

### 17.1. Quy tắc chọn môi trường

| Profile | Dùng để | Giới hạn |
| --- | --- | --- |
| JVM unit | Pure rules, reducers, validation | Không có Android SQLite/UI |
| Android emulator API 30 | Tương thích OS thấp trong bộ thử | Không mô phỏng phần cứng thật |
| Android emulator API 35 | UI/Room/Worker current profile minh họa | Không mặc nhiên có mọi GMS/Play capability |
| Physical Android low-end | I/O, lifecycle, memory, thực tế | Cần thiết bị được cho phép |
| Mock HTTP/test backend | Timeout/503/412/ACK có thể lập trình | Không tự chứng minh server production |
| Google Play internal/closed | AAB distribution, pre-launch evidence | Không thay migration/race assertions |

Các API 30/35 là **test profiles đề xuất**, không chứng minh minSdk/targetSdk thật của dự án; khi dùng thực phải chọn API theo cấu hình/thiết bị hỗ trợ, version ứng dụng và test resources.

### 17.2. Ma trận 55 ca có ID không đổi

| Test ID | AC | Tầng | Fixture / bước kiểm | Expected |
| --- | --- | --- | --- | --- |
| T01 | AC-01 | Room | F0, list A | A/N01,N02,N03 only |
| T02 | AC-01 | Room | F0, list B | B/N01 only |
| T03 | AC-02 | Room | F0, unread A | N01,N03 |
| T04 | AC-02 | Compose | Tap unread | N01,N03 visible |
| T05 | AC-03 | Device | F0, airplane mode, detail | Body from local |
| T06 | AC-04 | Room | Create A/N04 offline | Note + op pending |
| T07 | AC-04 | UI | Double tap Save | No duplicate logical notes |
| T08 | AC-05 | Room | F1 save | Seq1 + R1 atomically |
| T09 | AC-05 | Device | Kill after commit, relaunch | Body + R1 preserved |
| T10 | AC-06 | Unit/Room | Two stale editors | Reject second save |
| T11 | AC-07 | Room | Mark A/N01 read | Unread now N03 |
| T12 | AC-08 | Room | F5 delete A/N03 | Tombstone + D1 pending |
| T13 | AC-09 | Repository | Old GET rev7 after delete | No resurrection |
| T14 | AC-10 | Worker | F1 save/offline | Work eligible when allowed |
| T15 | AC-11 | Worker | Fake HTTP 503 | R1 pending/retry |
| T16 | AC-11 | Worker | Timeout after server commit | Retry same R1 |
| T17 | AC-12 | Repository | Correct ACK R1 | Rev11, ACKED |
| T18 | AC-13 | Contract | Send R1 twice | One server effect |
| T19 | AC-14 | Unit | Dirty local + rev10 | Skip |
| T20 | AC-14 | Room race | F2 response after save | New body survives |
| T21 | AC-15 | Repository | F3 ACK R1 after R2 | R2 pending, body edit2 |
| T22 | AC-16 | Contract | HTTP 412 | Local preserved + conflict |
| T23 | AC-17 | UI | F4 switch A→B | B only |
| T24 | AC-18 | Repository | A callback after switch | B untouched |
| T25 | AC-19 | Network fake | Worker A with B token | Denied/no request |
| T26 | AC-20 | UI | F1 after commit | Saved local/Pending |
| T27 | AC-21 | UI | R1 503 | Not "Synced" |
| T28 | AC-22 | UI | HTTP 401 | Auth required |
| T29 | AC-22 | UI | HTTP 422 | Action required, no spam retry |
| T30 | AC-22 | Device | Disk full on Save | No false Saved |
| T31 | AC-23 | Room migration | v1→v2 or project path | Notes/outbox preserved |
| T32 | AC-24 | JVM | Pending snapshot | Skip local edit |
| T33 | AC-24 | JVM | Clean rev12 vs rev11 | Ignore stale |
| T34 | AC-24 | JVM | Tombstone vs rev7 | Ignore |
| T35 | AC-25 | Compose Nav | Detail Back | Filter retained |
| T36 | AC-26 | Worker test | Constraints unmet | Not run eagerly |
| T37 | AC-26 | Worker test | Constraints met | Worker executes under harness |
| T38 | AC-27 | Security | Inspect logs/headers | No note body/token leaks |
| T39 | AC-28 | CI | Candidate build | AAB/APK SHA/version reported |
| T40 | AC-29 | Device | Cold launch offline | Local notes shown |
| T41 | AC-30 | Room | Inject rollback precommit | No half write |
| T42 | AC-30 | Device | Relaunch postcommit | Both note/outbox |
| T43 | AC-31 | Repository | Rev11 after clean rev12 | Ignore |
| T44 | AC-31 | Repository | Rev12 duplicate | Idempotent |
| T45 | AC-32 | Worker | Interrupted attempt | Lease recovered |
| T46 | AC-33 | Repository | Delete D1 gets 412 | Tombstone/conflict |
| T47 | AC-34 | Security | Link requesting A/N01 under B | No A data |
| T48 | AC-35 | Compose | Save/Delete semantics | Accessible names |
| T49 | AC-35 | Device | Font scale/large touch | Usable actions |
| T50 | AC-36 | CI | Run AndroidTest suite | Nonzero tests, XML exists |
| T51 | M07/I11 | Room | Upgrade old DB with A/B/R1 | No data loss |
| T52 | M08/I10 | Worker | Retry after network restore | Eventually valid ACK when controlled |
| T53 | M01/I01 | Room | New account with same N01 | Composite key works |
| T54 | M12 | UI | Conflict screen from 412 | Recovery choice visible |
| T55 | M14 | Release | Validate blocker list | GO only if gate satisfied |

**Chú ý:** “55 ca” là **đề xuất kiểm thử**, chưa chạy. Một số ca dùng fixture riêng F0–F5, không cộng các outbox operations giữa test runs. Với T31, migration version phải là version thật của app, **không** cố ý đổi Room schema chỉ để khớp số v1→v2 của ví dụ.

### 17.3. Cách lưu test evidence

```text
Test ID: T20
Criterion: AC-14
Source: Room instrumentation + fake delayed HTTP
Build: <commit-sha> / <version-code> / debug test flavor
Device: emulator API 35 / model / locale
Fixture: F2, DB freshly seeded
Actions: GET starts -> edit saved -> GET rev10 replies
Asserts:
    body retains local new content
    seq=1
    R1=PENDING
    no leaked B data
Result: PASS / FAIL / NOT_RUN / BLOCKED
Artifacts: <JUnit XML / sanitized Room assertion logs>
Owner: Android data QA
```

Nếu chưa chạy test, ghi `NOT_RUN`. Nếu fake server chưa được cung cấp nên không thể test idempotency, ghi `BLOCKED_EXTERNAL_DEPENDENCY` với owner/date review; **không** điền giả kết quả PASS.

## 18. Phi chức năng: ngưỡng, phương pháp đo và giới hạn

### 18.1. Đặt ngưỡng có điều kiện, không tự nhận là tiêu chuẩn Android

Ví dụ **performance budget do nhóm capstone tự đề xuất**, không phải ngưỡng Google Play bắt buộc:

| Metric ID | Workload và điều kiện | Mục tiêu đề xuất | Bằng chứng |
| --- | --- | --- | --- |
| NF-P01 | Warm load trang đầu 50 previews từ Room, 5.000 notes, test device profile LOW | p95 ≤ 400 ms | Microbenchmark/repeated instrumentation |
| NF-P02 | Local save text ≤ 8 KiB, Room note+outbox transaction, same LOW profile | p95 ≤ 300 ms | Instrumented measured commit |
| NF-P03 | Cold offline launch đến nội dung list usable, file-backed DB 5.000 notes | p95 ≤ 2.500 ms | Macrobenchmark/device trials |
| NF-P04 | Cuộn `LazyColumn` 100 previews | Không crash/OOM; frame metrics được ghi | Perfetto/FrameTimingMetric |
| NF-P05 | DB migration old→new trên fixture 5.000 notes + pending outbox | Hoàn tất, giữ toàn vẹn; duration được báo | MigrationTestHelper + device timing |
| NF-P06 | WorkManager sync 10 pending operations với fake server 2xx | Hoàn tất theo controlled test driver, đủ ACK | TestDriver+Room/server assertions |
| NF-A01 | Save/Delete/Filter controls | Accessible labels + touch targets phù hợp | Compose/UI/Accessibility test |
| NF-A02 | Font scale 1.5x/2.0x, light/dark | Task cốt lõi vẫn dùng được | Device screenshots/TalkBack |
| NF-S01 | B/N01 same ID as A/N01 | Không lộ dữ liệu cross-account | Room/server ACL/security tests |
| NF-S02 | Logcat/analytics/issue attachments | Không chứa note body/token test/PII | Review/sanitizer |
| NF-R01 | Clean install + upgrade DB path | Không crash, mất note/outbox | Device + migration test |
| NF-R02 | Airplane mode/503/restart | Không mất committed edit; retry hợp lệ | E2E controlled test |

**Mốc LOW chỉ được dùng khi thực sự định nghĩa thiết bị** (model, API, CPU/RAM, build, thermal/power state); bảng không cung cấp một thiết bị hiện hữu và **không có phép đo nào đã được chạy**. Nếu chọn device khác, ghi thay đổi baseline trước khi so p95.

### 18.2. Vì sao cần ghi chính xác boundary timing?

```text
T_local_save  = ngay trước Repository.saveDraft()
                -> ngay sau Room transaction commit

T_first_page  = trước DAO query
                -> sau khi list of 50 previews materialized

T_ui_usable   = user action/launch
                -> list renders and responds to tap

T_sync        = WorkManager eligible/start
                -> server ACK + Room state updated
```

Không so `T_local_save` với `T_sync`; sync phụ thuộc mạng/OS nên phải có môi trường điều khiển nếu đặt ngưỡng. Không cộng p95 của các chặng rồi gọi là p95 của hành trình end-to-end; phải đo distribution của **từng trial end-to-end**.

### 18.3. Dữ liệu benchmark đúng quy mô

Một nhóm fixture **độc lập**:
- `SMALL`: 20 notes, kiểm flow/empty/edge cases.
- `MEDIUM`: 5.000 notes (theo budget ví dụ).
- `LARGE`: 50.000 notes, trong đó nhiều ghi chú body dài.
- `SKEWED`: 50.000 notes nhưng 90% thuộc A, unread chiếm phần lớn.
- `OFFLINE_QUEUE`: 2.000 pending operations và một số tombstones.

Các profiles là **các DB seed riêng**, không cộng 20+5.000+50.000 thành một DB. Cần giữ cùng seed, query, build/device, cold/warm/GC/thermal conditions khi so candidate; tránh benchmark emulator debug cạnh release build trên điện thoại khác.

### 18.4. Dung lượng lưu trữ và giới hạn bảo đảm

Room/SQLite quản DB pages, file DB và WAL; nếu sau này thêm attachment file, phải cộng file payload riêng. MVP **không** có media attachments nên không đặt budget ảnh/audio theo một tính năng chưa triển khai. Dù vậy cần kiểm:
- không để body text cực lớn làm crash OutOfMemory;
- local save khi disk full phải báo lỗi;
- outbox/ACK/tombstone retention không làm DB lớn vô hạn;
- không gọi `VACUUM`/checkpoint trực tiếp trên DB production chỉ để “đạt KPI”;
- app backup/export/data deletion policy cần review theo release environment.

### 18.5. Accessibility acceptance có hai tầng

**Tự động**: Compose test assert label/click action/selected state và không chỉ dùng màu.  
**Thủ công trên thiết bị**: TalkBack hoàn thành tạo→lưu→mở→xóa, kiểm font scale, keyboard/IME, orientation và contrast.

Một `testTag` tồn tại **không** đủ chứng minh TalkBack đọc được button; `Icon(contentDescription=null)` chỉ phù hợp với icon trang trí khi parent đã có accessible name.

### 18.6. Security và privacy không được trì hoãn như “Could”

**Must release-quality checks:**
- mọi note read/write/delete và API request scoped theo authorized account;
- no hardcoded production token, secret/refresh token trong URL;
- debug logs/CI artifacts không chứa full note bodies nếu không có policy phù hợp;
- export/Deep Link/Notification/Receiver không bypass session/permissions;
- external intents validate ID/URI, không tự tạo permission từ URL;
- backup/data deletion/retention theo môi trường và luật/chính sách liên quan;
- nếu dữ liệu nhạy cảm được lưu, đánh giá encryption at rest/Keystore/threat model; không tự tuyên bố mã hóa end-to-end vì dùng Room.

**Không chọn một thuật toán crypto tự chế** chỉ để đạt checklist. Với release production, cần privacy/security review thực tế, không mượn mức độ hoàn chỉnh của capstone sandbox để khẳng định an toàn cho dữ liệu thật.

## 19. Cổng nghiệm thu: quyết định dựa trên bằng chứng

### 19.1. Ba loại kết quả phải phân biệt

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| **PASS** | AC được test đúng fixture, có evidence | Có thể tính đã đạt |
| **FAIL** | AC chạy và sai expected | Block nếu Must/Invariant, có owner sửa |
| **NOT_RUN** | Không chạy hoặc không có report | Không được tính pass |
| **BLOCKED** | Thiếu backend/device/credentials/approval | Ghi dependency/owner, không tính pass |
| **NEEDS_EVIDENCE** | Có dấu hiệu tốt nhưng coverage/test chưa đủ | Kiểm bổ sung trước GO |
| **WAIVED** | Được chấp nhận theo policy (thường Should/Could/P3) | Owner, lý do, deadline; **không waive data-loss** |

`WAIVED` không áp dụng cho I01–I12/P0 data-loss/account leakage. Nếu nhóm cố gỡ Must khỏi scope, phải có **scope-change record** được phê duyệt trước khi tính capstone hoàn thành; không dùng `WAIVED` để che FAIL.

### 19.2. Definition of Done là một biểu thức logic

```text
CAPSTONE_ACCEPTED =
    All Must requirements have mapped acceptance evidence
    AND All critical invariants I01..I12 PASS
    AND Required Room/Compose/Worker/device suites executed
    AND Zero unresolved P0/P1 correctness/security findings
    AND Nonfunctional agreed budgets checked or re-baselined
    AND Every scope deviation documented and approved
    AND Build/version/demo artifacts traceable
    AND Reviewer explicitly approves

Nếu một điều kiện chưa có bằng chứng:
  CAPSTONE_ACCEPTED = false / NEEDS_EVIDENCE
```

**Không nên đánh phần tử “nộp bài” là pass chỉ vì có tệp AAB**. Tương tự, “CI xanh” chỉ đáng tin khi test count > 0, required jobs thực sự chạy và report artifacts hiện hữu.

### 19.3. Đơn vị chấm và ưu tiên sửa

| Mức | Ví dụ | Release/capstone policy |
| --- | --- | --- |
| **P0 blocker** | Mất edit offline, xóa nhầm B, corrupt Room DB, token/account leak | NO-GO |
| **P1 critical** | App không mở trên API hỗ trợ, Worker xóa pending, conflict tự overwrite | NO-GO |
| **P2 important** | A11y cản thao tác chủ chốt, list jank rõ, search không đúng | Cần sửa hoặc điều chỉnh scope có bằng chứng |
| **P3 minor** | Khoảng cách UI nhỏ, wording phụ, animation polish | Có thể lên backlog với owner |
| **UNKNOWN** | Race chưa tái hiện, test không có backend fake | NEEDS_EVIDENCE |

Một “P3” không được áp nhãn cho lỗi nghiêm trọng chỉ vì xác suất nhìn thấy thấp. Khi dữ liệu người dùng có thể mất, severity phải xét **hậu quả**, không chỉ số lần xuất hiện trong demo.

### 19.4. Quy trình sign-off

1. Developer hoàn thiện scope baseline/AC map.
2. QA xác nhận fixture, tests, reports.
3. Data owner xác nhận migrations, outbox, account isolation.
4. UI owner xác nhận Compose/Navigation/a11y.
5. Sync/backend owner xác nhận 503/412/idempotency contract.
6. Release owner kiểm build/version/security/test track.
7. Người đánh giá đọc open risks, phê duyệt `GO` hoặc ghi `NO-GO/NEEDS_EVIDENCE`.

Một nhóm nhỏ có thể chỉ một vài người đóng nhiều vai, nhưng các trách nhiệm không biến mất. Không tự quyết định “backend đã hỗ trợ idempotency” khi chưa có test contract.

### 19.5. Bảng duyệt cuối (cần điền bằng kết quả thật)

| Gate | Điều cần có | Evidence | Kết quả |
| --- | --- | --- | --- |
| G01 | M01–M14 có AC và owner | Scope/traceability | NOT_RUN |
| G02 | I01–I12 pass | Test reports | NOT_RUN |
| G03 | CRUD và offline relaunch pass | Device/Room tests | NOT_RUN |
| G04 | 503/412/ACK và duplicate R1 pass | Fake/server contract tests | NOT_RUN |
| G05 | A/B isolation pass | DAO/API/UI tests | NOT_RUN |
| G06 | Migration old→new pass | MigrationTestHelper reports | NOT_RUN |
| G07 | Accessibility check pass | Compose/TalkBack evidence | NOT_RUN |
| G08 | Budget performance được đo | Benchmark reports | NOT_RUN |
| G09 | Candidate built/versioned | APK/AAB + commit/version | NOT_RUN |
| G10 | Open blockers=0; scope diffs approved | Issue register/reviewer | NOT_RUN |

**Trạng thái ban đầu của toàn bộ bảng là `NOT_RUN` vì bài chỉ trình bày đặc tả**. Người học phải thay bằng kết quả từ project được phép, không sao chép bảng rồi coi nó là kết quả đã chạy.

## 20. Quản lý rủi ro và các đánh đổi khi “đóng scope”

### 20.1. Risk register

| Risk ID | Rủi ro | Ảnh hưởng | Giảm thiểu | Owner gợi ý |
| --- | --- | --- | --- | --- |
| RSK01 | Mất outbox khi app kill | P0 data-loss | Atomic Room txn, process restart test | Data |
| RSK02 | GET stale overwrite local edit | P0 | Dirty/revision guard trong transaction | Sync |
| RSK03 | ACK R1 clear R2 | P0 | Match operationId + localSeq guard | Sync |
| RSK04 | Account B thấy nội dung A | P0 privacy | Composite keys, token scope/ACL, tests | Security |
| RSK05 | HTTP retries duplicate effects | P0/P1 | Idempotency key server dedup | Backend |
| RSK06 | Room migration corrupt old data | P0 | Export schemas, MigrationTestHelper, backup policy | Data |
| RSK07 | Offline state nhầm “Synced” | P1 | UI status từ persisted ops/ACK | UI |
| RSK08 | WorkManager trì hoãn lâu | P2 | Correct copy, manual retry, avoid hard SLA | Product |
| RSK09 | Dataset quá ít nên chỉ pass “toy app” | P2 | MEDIUM/LARGE fixtures, trace | QA |
| RSK10 | OAuth/production auth chưa xây | P1 nếu phát hành prod | Scope chỉ sandbox; prod gate riêng | Release |
| RSK11 | Ứng dụng thiếu disk space | P1/P2 | Error state, retry/copy unsaved draft | Data |
| RSK12 | Flutter/web/file sync bị kéo vào scope | Scope creep | Won't list, change request | Product |
| RSK13 | Pending A worker dùng B token | P0 | Account-scoped worker/credentials | Sync/Security |
| RSK14 | Tombstone bị remote resurrect | P0 | Delete guard/cursor policy | Sync |
| RSK15 | Test flaky do thời gian bất định | P2 | Fake clocks/responses, idling resources | QA |
| RSK16 | Thiếu report do CI không có emulator | P1 nghiệm thu | Required AndroidTest gate + artifacts | CI |

### 20.2. Một risk có likelihood thấp vẫn có thể chặn

Một lỗi account leakage chỉ xảy ra khi `N01` trùng giữa A/B là **rủi ro có hậu quả cao**. Không ghi “hiếm nên cho qua” nếu tính năng có nhiều tài khoản. Tăng tần suất của edge case trong test fixture và dùng `(accountId,noteId)` cho mọi operation.

### 20.3. Rút scope hợp lệ khi gần deadline

Có thể:
- bỏ tag/favorites;
- bỏ full-text FTS, giữ filter unread và search title nếu Should có quyền lùi;
- bỏ attachments, chỉ text;
- bỏ real-time collaboration, chỉ conflict safe/manual;
- giảm số thiết bị benchmark **sau khi review**, vẫn giữ ít nhất device coverage cho supported API;
- demo backend sandbox thay production integrations có ghi rõ.

Không hợp lệ:
- bỏ transaction outbox;
- bỏ account predicate;
- báo SYNCED trước ACK;
- để stale GET/ACK mất edit;
- xóa pending ops khi logout;
- bật destructive migration;
- skip all instrumented tests nhưng ghi PASS.

### 20.4. Quy trình change request

```text
CR-<number>
Requested change: <add/remove/modify requirement>
Reason: <why>
Affected IDs: <Mxx / AC-xx / Ixx / Txx>
Risk: <data/privacy/UX/effort>
Alternatives: <smaller safe scope?>
Evidence: <tests/constraints>
Owner: <role>
Decision: APPROVED / REJECTED / NEEDS_INFO
Baseline version: <old -> new>
```

Ví dụ “bỏ media attachment” không sửa `I03` hay `AC-14`. Nếu đổi “sync read status” thành local-only, phải sửa `AC-07`, DTO/server data contract và test liên quan, đồng thời công bố baseline mới; không để acceptance copy cũ chống lại implementation mới.

## 21. Kế hoạch thực hiện theo các mốc kiểm được

### 21.1. Sáu mốc hợp lý cho nhóm nhỏ

| Mốc | Sản phẩm chứng minh được | Exit |
| --- | --- | --- |
| **K1 — Scope** | M01–M14, ADR, AC và F0–F5 chốt | Scope review signed |
| **K2 — Room local** | CRUD, account keys, tombstone, Room test | AC-01–09 cơ bản pass |
| **K3 — UI** | Compose list/detail/editor/filter/Back | AC-20/25/35 pass |
| **K4 — Sync** | WorkManager, outbox, 503/ACK/idempotency | AC-10–16/32 pass |
| **K5 — Hardening** | Account switch, races, migration, performance/a11y | I01–I12 và quality gates |
| **K6 — Handover** | CI reports, candidate AAB, demo, issue register | GO/NO-GO decision |

**Không gán thời gian hoàn tất chưa biết**; nhóm có thể lên sprint/tuần phù hợp tài nguyên, nhưng chỉ gọi “mốc đạt” khi có evidence. K2/K3 có thể song song sau khi interface ổn định; K4 phụ thuộc API fake/backend contract.

### 21.2. Thứ tự kỹ thuật giúp giảm công sửa

1. Chốt composite key/account model và test DB schema.
2. Làm CRUD offline transaction trước khi nối network.
3. Đặt Repository API và ViewModel UI states.
4. Gắn Compose với Room Flow; test Back/filter.
5. Thêm outbox, Worker, retry với fake server.
6. Thêm conflict/late responses/race tests.
7. Tối ưu performance có baseline, không đoán.
8. Rà accessibility/security/permissions.
9. Build RC + report + demonstration + review.

Lý do: Nếu bắt đầu bằng UI trực tiếp gọi backend và sau đó “thêm offline”, nhiều đường code sẽ phải viết lại. Room source of truth và transaction là nền tảng của capstone.

### 21.3. Task board mẫu

| Task ID | Owner gợi ý | Depends on | Xong khi |
| --- | --- | --- | --- |
| TK01 | Product/QA | Không | Scope + AC được duyệt |
| TK02 | Data | TK01 | Composite keys/DAO tests |
| TK03 | UI | TK02 interface | List/detail/editor Compose tests |
| TK04 | Backend/Sync | TK01 | Fake 2xx/503/412/dedup |
| TK05 | Sync | TK02/TK04 | Worker/outbox tests |
| TK06 | QA | TK02/TK03/TK05 | Race matrix |
| TK07 | Data/QA | TK02 | Migration tests |
| TK08 | UI/QA | TK03 | A11y/Back/filter tests |
| TK09 | CI | TK06/TK07 | AndroidTest reports |
| TK10 | Release | TK01–TK09 | Candidate and decision |

Một task không thể tự “PASS” nếu dependency quan trọng fail. Có thể đánh `BLOCKED` kèm owner/kế hoạch và báo lại Prime/người đánh giá, nhưng **không** tự mở rộng sang chức năng ngoài scope.

## 22. Kịch bản demo nghiệm thu: xem thấy và kiểm được

### 22.1. Chuẩn bị demo, không dùng dữ liệu sản xuất

- Thiết bị/emulator có app candidate đúng version.
- Account A/B trong **test sandbox**, không phải tài khoản thật.
- Seed F0 vào Room hoặc qua test setup có document reproducible.
- Có phương án tắt/bật mạng an toàn cho device test.
- Fake server điều khiển phản hồi 2xx/503/412/slow GET; không dùng production endpoint.
- Có cách nhìn Room/outbox bằng instrumentation assertions/debug inspector trên **test build**, không export DB chứa user data.
- Có người ghi evidence (run ID, video đã scrub, test report, SHA).

### 22.2. Demo 1 — giá trị offline cốt lõi

```text
0. Reset to F0; assert A/N01 rev10, R1 absent.
1. Sign in/select A.
2. Show unread list N01,N03; open N01 detail.
3. Turn off network.
4. Edit N01 body -> "Ghi chú Kotlin bản sửa offline".
5. Tap Save.
6. Show "Đã lưu trên thiết bị · Chờ đồng bộ".
7. Inspect Room: A/N01 seq1, R1 PENDING.
8. Kill/relaunch app.
9. Reopen A/N01; body still new, R1 pending.
10. Enable fake network; allow WorkManager to run.
11. Fake server ACKs R1 with rev11.
12. Inspect Room: R1 ACKED, body still new.
13. Show UI "Đã đồng bộ".
```

**PASS:** UI và DB assertions cùng đúng. **FAIL:** chỉ thấy toast “Saved” nhưng outbox trống hoặc note body cũ sau restart. **NOT_RUN:** không thao tác thực, chỉ trình chiếu hình ảnh.

### 22.3. Demo 2 — chống response cũ

```text
0. Reset F0 independently.
1. Start GET A/N01 rev10, hold response.
2. Save new local edit -> seq1, R1 pending.
3. Release delayed GET rev10.
4. Assert body remains new and R1 still pending.
5. Explain transaction guard:
   pending operation OR tombstone -> skip old remote body.
```

Không dùng ngủ `sleep(500)` để “mong” GET về sau; điều khiển fake response bằng barrier/latch. Nên có automated test cho cùng case để reviewer có thể chạy lại.

### 22.4. Demo 3 — ACK cũ, edit mới

```text
0. Reset F0.
1. Save edit1 -> R1 seq1.
2. Save edit2 -> R2 seq2.
3. Release ACK R1 only.
4. Assert body=edit2, localSeq=2, R2 PENDING.
5. Explain why SYNCED badge is not yet allowed.
6. Let R2 eventually sync or report conflict per contract.
```

**Không giả** ACK R1 tự động cập nhật serverRevision của R2. Nếu Worker sequential upload, cần test order/rebase đúng.

### 22.5. Demo 4 — account isolation

```text
0. Reset F0 with A/N01 and B/N01.
1. Sign in A, show "Bản server A rev10".
2. Create R1 pending under A.
3. Logout A, sign in B.
4. Show B/N01 "Private B rev3".
5. Release late A callback.
6. Assert B/N01 unchanged and A content not rendered.
7. Check worker did not use B token for A operation.
```

**Màn hình chỉ hiển thị B không đủ:** Cần thêm assert Room/API token scope, vì late callback có thể âm thầm ghi nhầm DB dù UI chưa recomposed.

### 22.6. Demo 5 — lỗi mạng và xung đột

```text
0. Reset F1 with R1 pending.
1. Fake HTTP 503 -> R1 remains pending.
2. Retry same R1 ID after constraints.
3. Fake HTTP 412 -> conflict.
4. Show conflict UI and both local/server versions.
5. Do not destroy local draft.
6. Apply user choice according to approved merge/rebase policy.
7. Verify new operation/ACK and no duplicate effect.
```

Nếu project chưa có UX merge hoàn chỉnh, yêu cầu tối thiểu là **giữ cả hai nội dung, trạng thái conflict và đường xuất/copy/retry có điều kiện**. Không cho “tự chọn server version, xóa local” để qua demo.

### 22.7. Kết thúc demo bằng reports, không chỉ bằng lời

Reviewer cần nhìn:
- commit SHA + APK/AAB version;
- danh sách AC/TEST PASS/FAIL/NOT_RUN, không chỉ số % chung;
- log fake response/Room assertions sanitized;
- screenshot/video không chứa PII;
- migration report và account switch tests;
- performance/a11y checks hoặc `NOT_RUN` minh bạch;
- risk register/open issues;
- quyết định GO/NO-GO rõ ràng.

Một video đã quay sẵn **không tự thay thế** automated race tests. Có thể dùng video làm evidence UI, nhưng data invariants phải được kiểm ở đúng tầng.

## 23. Bài thực hành: lập bản hợp đồng nghiệm thu cho capstone

### 23.1. Bài toán được giao

Bạn đang nhận bàn giao ứng dụng **Sổ tay học Android**. Nhóm đã làm giao diện Compose và một phần Room CRUD, nhưng người đánh giá yêu cầu chốt rõ phạm vi **trước khi thêm WorkManager/đồng bộ**.

Dữ kiện bắt buộc (tất cả **giả lập phục vụ bài học**):
- Client Android Kotlin/Compose/ViewModel/StateFlow/Room.
- Backend thử nghiệm có note API với `serverRevision`, dedup theo `operationId`, trả `200/401/503/412` theo test scenario.
- Worker dùng WorkManager với `NetworkType.CONNECTED`, không hứa chạy tức thì.
- Accounts: `A` và `B`; note IDs có thể trùng, khóa phải gồm accountId.
- Room F0:
  - A/N01, title Kotlin căn bản, unread, body `Bản server A rev10`, revision 10, localSeq 0;
  - A/N02, Room DAO, read, revision 4;
  - A/N03, Jetpack Compose, unread, revision 7;
  - B/N01, Ghi chú riêng của B, unread, body `Private B rev3`, revision 3.
- A/N01 sửa offline thành `Ghi chú Kotlin bản sửa offline`, R1 pending baseRevision 10.
- Một GET rev10 cũ có thể về trễ; A có thể sửa lần hai tạo R2.
- D1 là thao tác xóa A/N03 offline ở scenario riêng.
- Server 503 là lỗi tạm; 412 là precondition conflict; 401 cần auth action.
- Không có attachments/rich text/real-time collaboration trong MVP.
- Đồ án nộp build candidate và báo cáo kiểm thử; **không** tự publish production.

**Không được tự thay số revision, account hay operation IDs** khi tính expected results trong bài thực hành. Nếu muốn đổi, tạo một fixture baseline mới và giải thích.

### 23.2. Phần A — phạm vi và use cases

1. Viết product statement hai câu cho người học cần dùng offline.
2. Xác định ba actor chính và trách nhiệm (user, app local, server/Worker).
3. Chọn tối thiểu 10 Must features cho MVP và giải thích vì sao account isolation là Must.
4. Chọn ba Won't features và nêu vì sao bỏ giúp giảm scope risk.
5. Phân biệt chức năng “tìm kiếm title offline” với “full-text search mọi attachment”.
6. Chốt rõ login ở mức sandbox/test identity hay production OAuth/MFA.
7. Ghi chính sách logout: giữ hay xóa data A, xử lý pending R1 thế nào?
8. Nêu năm deliverables để reviewer có thể kiểm lại.
9. Viết một Definition of Ready cho story “Edit offline”.
10. Viết Definition of Done cho toàn capstone; không chỉ “AAB build pass”.

### 23.3. Phần B — kiến trúc và dữ liệu

11. Vẽ đường dữ liệu Compose → ViewModel → Repository → Room.
12. Vẽ đường WorkManager → Repository → HTTP → Room reconciliation.
13. Vì sao UI nên render từ Room thay vì response Retrofit trực tiếp?
14. Xác định khóa note và so với trường hợp A/N01, B/N01.
15. Giải thích `serverRevision`, `localChangeSeq`, `operationId`, `updatedAtMs` khác nhau thế nào.
16. Viết Room Entity và Outbox Entity tối thiểu có account scope.
17. Mô tả transaction khi A lưu N01 offline thành seq1/R1.
18. Nếu process chết giữa update note và insert outbox khi **không dùng transaction**, hậu quả là gì?
19. Nêu cách ngăn editor stale với expectedLocalSeq.
20. Viết nguyên tắc tombstone cho xóa A/N03 không bị GET rev7 hồi sinh.
21. Chọn trạng thái `PENDING`, `IN_FLIGHT`, `ACKED`, `CONFLICT` và điều kiện chuyển.
22. Nêu khi nào UI được hiện `Đã lưu trên thiết bị`, `Đã đồng bộ`.

### 23.4. Phần C — suy luận từng race và đồng bộ

23. Từ F0: A/N01 có body nào, seq/revision bao nhiêu?
24. Sau F1 save offline: note/outbox phải có gì?
25. Sau process restart trước network: nội dung và R1 thay đổi không?
26. R1 nhận HTTP 503: phải retry bằng key nào, xóa pending được không?
27. Server nhận R1 nhưng response mất: vì sao idempotency cần thiết?
28. Server ACK R1 đúng revision 11: điều kiện nào mới cho note SYNCED?
29. F2: GET rev10 đến sau save seq1, có apply được không?
30. F3: có R2 seq2, ACK R1 về — R2 phải là trạng thái gì?
31. F4: user đổi A→B khi A/R1 pending — UI B/N01 phải hiện body nào?
32. F4: Worker A có được dùng access token B không?
33. F5: delete offline A/N03 — bảng notes/outbox thay đổi thế nào?
34. F5: GET rev7 cũ sau delete — có được show lại N03 không?
35. Server trả 412 cho R1 hoặc D1 — cần xử lý khác 503 như thế nào?
36. Server trả 401 — tại sao không retry vô hạn?
37. Có thể chỉ dùng `updatedAtMs` để quyết bản mới hơn không? Vì sao?
38. WorkManager job `SUCCEEDED` có đồng nghĩa server cập nhật đúng note không? Cần assert gì?
39. `enqueueUniqueWork` có tự bảo đảm exactly-once HTTP effect không?
40. Trình bày một lỗi nếu cursor sync được tiến trước khi payload lưu an toàn.

### 23.5. Phần D — Given–When–Then và evidence

41. Viết Given–When–Then cho unread filter A với F0.
42. Viết Given–When–Then cho save offline và relaunch.
43. Viết Given–When–Then cho delayed GET rev10.
44. Viết Given–When–Then cho ACK R1 sau R2.
45. Viết Given–When–Then cho logout A→B với B/N01.
46. Viết Given–When–Then cho tombstone D1 và old GET.
47. Tạo bảng AC ID → Must ID → Test ID → evidence.
48. Chọn test nào thuộc JVM, Room, Compose, WorkManager, E2E.
49. Vì sao kiểm một fake Composable với list giả không chứng minh Room DAO đúng?
50. Vì sao Room in-memory test không chứng minh persistence sau process death?
51. Thiết kế test dùng `CompletableDeferred` để điều khiển thứ tự GET và edit.
52. Thiết kế idempotency test cho duplicate R1 có một server effect.
53. Nêu evidence từ CI cần có trước khi tuyên bố PASS.
54. Nếu AndroidTest job không tìm được test nào nhưng Gradle xanh, có chấp nhận không?
55. Nếu test đã chạy trên emulator debug, có được nói đã kiểm Play production AAB không?

### 23.6. Phần E — chất lượng, scope change và quyết định

56. Đề xuất performance budget có device/dataset/measurement method.
57. Phân biệt một warm DAO query p95 với user-visible list p95.
58. Đề xuất a11y test cho Save/Delete/Filter.
59. Đề xuất privacy test để không rò token/note body qua logs.
60. Phân loại lỗi account B thấy note A thành P0/P1/P2/P3.
61. Nếu 401 chưa có auth UX, tiêu chí M12 đã pass chưa?
62. Nếu thiếu server idempotency, có được ghi M09 PASS không?
63. Đề xuất change request hợp lệ nếu muốn bỏ media attachments khỏi MVP.
64. Vì sao không waive lỗi mất outbox vì deadline?
65. Quyết định GO/NO-GO nếu AC-14 fail nhưng UI demo đẹp.
66. Quyết định khi 34/36 AC pass, 2 AC còn NOT_RUN và đều Must-critical.
67. Chọn việc nào có thể đưa sang Should khi thiếu thời gian.
68. Nêu ít nhất ba rủi ro có thể ảnh hưởng release.
69. Đưa ra điều kiện để nghiệm thu thành công demo 5 chặng.
70. Viết bản release/handover memo có blocker, reviewer và next actions.

### 23.7. Bảng kết quả học viên phải điền

| Hạng mục | Dữ kiện/expected | Actual |
| --- | --- | --- |
| Scope M01–M14 | Baseline đã duyệt | ____ |
| Fixture F0 | 3 notes của A, 1 note của B | ____ |
| Unread A | N01, N03 | ____ |
| Save F1 | Seq1, R1=PENDING, body mới | ____ |
| Relaunch offline | Body mới + R1 vẫn còn | ____ |
| GET stale F2 | Không overwrite | ____ |
| ACK R1 after R2 F3 | R2 pending, body edit2 | ____ |
| Switch A→B F4 | B/N01 riêng, token đúng | ____ |
| Delete F5 | Tombstone D1, không resurrect | ____ |
| HTTP 503 | Retry cùng operationId | ____ |
| HTTP 412 | Conflict; giữ local | ____ |
| Server duplicate R1 | 1 effect theo contract | ____ |
| Room migration | Notes/outbox/owner preserved | ____ |
| Compose a11y | Labels/touch target/Back | ____ |
| Release candidate | SHA/version/artifact rõ | ____ |
| CI/Device report | Required test count > 0, evidence | ____ |
| Final decision | GO/NO-GO/NEEDS_EVIDENCE | ____ |

Bảng `Actual` để trống; **không điền PASS bằng cách chép “expected”**. Nếu không có test environment, ghi `NOT_RUN` và chỉ nộp reasoning ở bài tập lý thuyết, không nhận đã nghiệm thu app thật.

### 23.8. Rubric chấm bài

| Tiêu chí | Điểm tối đa | Dấu hiệu đạt |
| --- | ---: | --- |
| Scope/DoR/DoD và non-goals | 15 | Must rõ, không tự mở rộng scope |
| Kiến trúc Room source-of-truth | 15 | UI/Repository/Worker responsibilities đúng |
| Data invariants/account isolation | 20 | Txn, composite key, no stale overwrite |
| HTTP sync/idempotency/conflicts | 15 | Retry/ACK/401/412 đúng |
| GWT/traceability/test design | 15 | AC có fixture/outcome/evidence |
| Performance/a11y/privacy | 10 | Budget có điều kiện, bảo vệ dữ liệu |
| Demo/release handover | 10 | Pass/Fail/NotRun minh bạch |
| **Tổng** | **100** | Có hồ sơ nghiệm thu có thể kiểm |

**Điểm cao ở phần lý thuyết không tự có nghĩa app production được phép phát hành**. Capstone kỹ thuật cần test reports và thông tin review có thật.

## 24. Đáp án tự đối chiếu cho bài thực hành

### 24.1. Phạm vi trả lời đúng

Một product statement đạt:
> “Ứng dụng cho phép người dùng đọc và sửa ghi chú đã có trên một thiết bị Android ngay cả khi không có Internet; nội dung được lưu bền bằng Room. Khi mạng trở lại, WorkManager thử đồng bộ qua outbox có idempotency và conflict safety, không lộ dữ liệu giữa tài khoản.”

**Must** gồm CRUD/local persistence, offline note editing, account filtering, outbox sync/retry/conflict/diagnostics và tests. **Won't** gồm media attachments, realtime collaboration và production billing/OAuth nếu dự án chỉ có sandbox. Không hạ an toàn dữ liệu sang Could. DoR có fixture, actor, API assumptions, AC/test/owner; DoD có bằng chứng, không chỉ code tồn tại.

### 24.2. Kết quả F0 và F1

```text
F0: A has 3 notes, B has 1 note.
A unread = [N01, N03].
B/N01 is not A/N01.

Before F1 save:
  A/N01 body = "Bản server A rev10"
  serverRevision = 10
  localChangeSeq = 0
  outbox empty

After F1 save:
  A/N01 body = "Ghi chú Kotlin bản sửa offline"
  serverRevision = 10 (still server base)
  localChangeSeq = 1
  R1 = PENDING, baseServerRevision=10
  UI = Saved Local / Pending

After app restart (before sync):
  same local body, seq1, R1 pending

After valid ACK R1 (and no newer edit):
  serverRevision=11
  R1=ACKED
  body remains new
  note fully SYNCED
```

**Không** cập nhật `serverRevision=11` ngay khi user lưu offline: version 11 là **response giả lập của server** sau khi nhận đúng R1, không là số tự cấp bởi local app.

### 24.3. Kết quả F2, F3 và F4

**F2 (GET rev10 chậm):** local body seq1 vẫn là bản mới, R1 pending. `rev10` không trở thành “latest” chỉ vì HTTP response đến cuối.

**F3 (ACK R1 khi R2 seq2 đã có):** R1 có thể ACKED; R2 pending, body là `edit2`, note không được đánh SYNCED. Worker phải duy trì thứ tự/rebase theo server conditional revision.

**F4 (A→B):** UI B thấy **B/N01 = Private B rev3**, không thấy nội dung A/N01. A/R1 có thể tiếp tục được giữ theo policy nhưng không được gửi bằng token B hoặc cập nhật B/N01. Nếu A callback đến muộn, apply/update guard phải scoped A.

### 24.4. Kết quả F5 và HTTP error policy

```text
F5:
  A/N03 -> tombstone local
  D1 -> PENDING
  A unread list no longer includes N03

Delayed GET rev7:
  skip/stage safely, never resurrect N03

HTTP 503 / timeout:
  keep pending, retry same operation ID with backoff

HTTP 401:
  auth required; do not use another account's token

HTTP 412:
  conflict; preserve local and remote candidates;
  do not loop the identical precondition forever

Valid ACK:
  match account/note/operation and localSeq guard
```

**Lỗi disk-full trên Save:** Nếu Room transaction không commit, không nói “Saved”. UI có thể giữ unsaved text cho user copy hoặc retry, nhưng không được tuyên bố dữ liệu đã bền trên disk.

### 24.5. Vì sao WorkManager không thay server idempotency?

WorkManager đảm bảo scheduling/retries theo OS và constraints, **không** đảm bảo HTTP side effect chỉ xảy ra đúng một lần. Server có thể đã commit nhưng response bị mất; Worker gửi lại cùng R1. Muốn kiểm “không nhân đôi”, fake/server phải nhận `Idempotency-Key: R1` và trả kết quả dedup, cùng conditional revision nếu cần. Chỉ có `enqueueUniqueWork` không đủ.

### 24.6. Các test cần chọn theo boundary

| Kiểm điều gì | Test phù hợp nhất |
| --- | --- |
| Dirty/revision rule | JVM pure test + Room integration |
| Transaction note+outbox | Room instrumented test |
| Process restart persistence | File-backed Room + device relaunch |
| UI unread filter/Back | Compose Navigation/UI test |
| Worker constraints | WorkManager TestDriver |
| Duplicate R1 server effect | Fake/server contract integration |
| 503/412 and outbox | Worker + Room + fake HTTP |
| A/B account isolation | DAO and backend authorization tests |
| Migration old→new | MigrationTestHelper |
| Touch target/TalkBack | Compose semantics + manual device |
| User-visible p95 | Macrobenchmark/Perfetto |
| Release artifact evidence | CI build/report/version tracking |

Một test fake ViewModel trên JVM có thể pass nhưng SQLite vẫn query sai; một Compose fixture chỉ render N01,N03 không chứng minh Room trả đúng; một Room in-memory DB test không chứng minh file-backed data bền qua process death.

### 24.7. Ví dụ ma trận traceability đủ tiêu chuẩn

| Must | AC | Test | Evidence |
| --- | --- | --- | --- |
| M01 | AC-01 | T01/T02 | Room JUnit XML |
| M04/M07 | AC-05 | T08/T09 | Room + device relaunch report |
| M09 | AC-13 | T18 | Fake server dedup assertions |
| M10 | AC-14 | T19/T20 | JVM + delayed HTTP Room test |
| M10 | AC-15 | T21 | Stale ACK repository test |
| M11 | AC-17/18/19 | T23/T24/T25 | UI/DAO/token-scope test |
| M13 | AC-23 | T31/T51 | MigrationTestHelper output |
| M14 | AC-27/28 | T38/T39 | Security/build report |

Các mã chỉ có nghĩa khi **test thực sự tồn tại và được chạy** trên đúng build; bảng đáp án này trình bày mapping kỳ vọng, không tạo ra report.

### 24.8. Xử lý câu hỏi “thiếu thời gian thì bỏ gì?”

Có thể bỏ `Should S01` search title, `Could C01` tags/favorites hoặc W02 attachments (đã là Won't). Không bỏ `M09` idempotency safety, `M11` account isolation, `M10` conflict protection hay `I03` transaction. Nếu backend không hỗ trợ idempotency, phải thay contract hoặc thu hẹp demo thành **local-only** được phê duyệt bằng scope change; không được gọi cùng một capstone đồng bộ đã hoàn thành.

### 24.9. Quyết định GO/NO-GO trong các ca giả định

**Case A:** UI demo đẹp, nhưng AC-14 stale GET làm mất body mới ⇒ **NO-GO/P0**, không bàn tiếp cosmetic polish.

**Case B:** 34/36 AC pass, còn AC-13 idempotency và AC-19 token scope `NOT_RUN` ⇒ **NEEDS_EVIDENCE / NO-GO**, vì đó là Must-critical không được waiving. Số 94,4% pass không đủ thay điều kiện correctness.

**Case C:** Tất cả AC Must và I01–I12 pass, open risks chỉ Should/Could đã được documented/approved, device/CI artifact traceable ⇒ **Có thể xem xét GO cho capstone**, vẫn tách production release gate (auth/privacy/App access/Play review).

### 24.10. Một handover memo đạt yêu cầu

```text
Project: Sổ tay học Android
Scope baseline: v1 (M01-M14, S01-S04, C01-C03, W01-W06)
Build: <commit-sha> / <version-code> / <artifact>
Data fixtures: F0-F5, synthetic
Device/test profiles: <model>, <API>, <variant>

Must AC passed: <number>/36
Critical invariants passed: <number>/12
Tests executed: <number>, failed: <number>, skipped: <number>
Reports: <JUnit XML/HTML, Room, Compose, Worker, trace>

Open P0/P1: <list or none>
Not-run critical tests: <list or none>
External backend dependency: <contract / owner>
Scope deviations: <approved CRs>
Demo result: <PASS/FAIL/NOT_RUN>
Decision: GO / NO-GO / NEEDS_EVIDENCE
Reviewer: <role>
Next action: <owner + requirement>
Production publish: NOT INCLUDED in capstone sign-off
```

Đây là **mẫu**, không phải biên bản nghiệm thu thực. Những trường trong dấu `<...>` cần được điền từ công việc đã chạy; bài này không tạo ra số liệu đo hay phát hành.

## 25. Câu hỏi tự kiểm tra

**1. “Chốt phạm vi” khác “viết xong code” ở đâu?**  
Chốt phạm vi xác định yêu cầu, ranh giới, dữ liệu/tiêu chí nghiệm thu và bằng chứng trước khi đánh giá triển khai; viết code là một phần thực thi của hợp đồng đó.

**2. MVP sổ tay offline-first trong bài ưu tiên giá trị nào?**  
Đọc/sửa ghi chú offline, lưu bền với Room, đồng bộ an toàn về sau và không trộn account.

**3. Dùng Room có tự bảo đảm app offline-first không?**  
Không. Cần Repository/UI đọc Room đúng, transaction/outbox và error/conflict policy.

**4. Theo hướng dẫn Android, tối thiểu offline-first phải có khả năng gì?**  
Đọc dữ liệu cần thiết khi không có mạng; trong **capstone này** còn yêu cầu **offline writes** vì đó là sản phẩm đã chốt.

**5. Compose có nên trực tiếp render response HTTP mà bỏ qua Room không?**  
Không trong kiến trúc đã chốt: UI lấy dữ liệu được reconcile qua local source of truth.

**6. WorkManager có đảm bảo mọi job chạy ngay sau khi bật Wi-Fi không?**  
Không. Scheduling phụ thuộc constraints và tối ưu hệ điều hành.

**7. WorkManager có thay thế backend idempotency không?**  
Không; HTTP effect có thể lặp khi response mất/retry.

**8. `(accountId,noteId)` cần để làm gì?**  
Để phân biệt A/N01 và B/N01 và bảo vệ quyền sở hữu ở mọi DAO/update/delete.

**9. Vì sao `noteId=N01` không đủ để mở detail cho mọi người?**  
Cùng một ID có thể thuộc nhiều account, và quyền truy cập phụ thuộc session/ACL.

**10. `serverRevision` và `localChangeSeq` có cùng ý nghĩa không?**  
Không; một giá trị thuộc chuỗi phiên bản server, một giá trị thuộc thứ tự sửa local.

**11. `updatedAtMs` có thể là conflict arbiter duy nhất không?**  
Không đáng tin khi clocks skew/response out-of-order; dùng revision/precondition theo contract.

**12. `operationId` để làm gì?**  
Nhận diện một edit/delete intent bền qua retries và phục vụ server-side dedup.

**13. Tại sao lưu note trước, rồi enqueue outbox sau bằng hai commits là sai?**  
Process có thể chết giữa hai lần commit, gây edit không có intent đồng bộ hoặc queue không khớp.

**14. Khi người dùng bấm Save offline, lúc nào hiện “Đã lưu trên thiết bị”?**  
Sau khi Room transaction commit thành công.

**15. Khi nào được hiện “Đã đồng bộ”?**  
Sau ACK đúng operation và không còn local edit mới cần đồng bộ cho trạng thái đang hiển thị.

**16. Fake HTTP 503 có thể làm outbox biến mất không?**  
Không; pending phải còn để retry, giữ body đã commit.

**17. Timeout có chứng minh server chưa nhận R1 không?**  
Không, response có thể mất sau server commit.

**18. Retry R1 nên dùng operation ID mới không?**  
Không nếu là cùng logical operation; phải giữ key R1 để dedup.

**19. Server trả 409/412 thì nên làm gì?**  
Giữ local content/operation, lưu hoặc staging remote conflict, cung cấp hướng giải quyết.

**20. Có nên tự lấy bản có timestamp mới nhất rồi bỏ bản còn lại?**  
Không nếu chưa có conflict policy bảo đảm không mất dữ liệu.

**21. F0 có tổng bao nhiêu note?**  
Bốn: ba của A và một của B, trong đó A/N01 và B/N01 cùng ID.

**22. F0 có mấy note chưa đọc của A và ID nào?**  
Hai note: N01, N03.

**23. F1 bắt đầu với serverRevision/localSeq bao nhiêu?**  
A/N01 revision 10, localSeq 0.

**24. Sau F1 save, revision/localSeq của A/N01 là gì?**  
Server revision vẫn 10; localSeq tăng 1, R1 pending.

**25. Sau relaunch offline ở F1, note/body/outbox cần thế nào?**  
Body mới vẫn còn và R1 vẫn pending.

**26. Khi ACK R1 với revision 11, có được xóa body local không?**  
Không; body mới phải được giữ, note có thể synced nếu không có edit khác.

**27. F2 GET rev10 về sau local seq1, có apply old body không?**  
Không, vì có pending local edit; phải skip/stage an toàn.

**28. Chỉ kiểm remoteRevision=10 với serverRevision=10 là đủ chưa?**  
Chưa; phải xét pending/outbox/tombstone ngay trong transaction.

**29. F3 ACK R1 sau R2 có được đánh note hoàn toàn SYNCED không?**  
Không; R2 đang pending nên note vẫn dirty.

**30. F3 body cuối phải là gì?**  
Nội dung edit2 (localSeq 2), không trở về edit1.

**31. F4 A logout, B login: B/N01 có body gì?**  
`Private B rev3` từ fixture B, không lộ nội dung A/N01.

**32. Worker A có thể dùng token B nếu hiện tại app active B không?**  
Không. Token/authorization phải khớp account của operation.

**33. F5 xóa N03 offline, old GET rev7 về có thể làm N03 hiện lại không?**  
Không; tombstone pending chặn resurrection.

**34. Tombstone có thể purge ngay khi xóa UI không?**  
Không nếu chưa chốt server sync/retention/cursor policy; có thể hồi sinh note hoặc mất delete intent.

**35. Room `Flow` emission có chứng minh network đã đồng bộ không?**  
Không; Flow có thể phát local updates chưa ACK.

**36. `distinctUntilChanged` có đảm bảo Room không requery không?**  
Không, có thể chỉ bỏ emission trùng kết quả.

**37. Vì sao editor stale cần expectedLocalSeq?**  
Để editor mở từ seq cũ không âm thầm ghi đè sửa đổi mới hơn.

**38. Tại sao nhiều edit của cùng note nên có policy upload order rõ?**  
R2 có thể phụ thuộc revision ACK của R1; gửi sai base dễ gây conflict/overwrite.

**39. Thao tác xóa offline có cần outbox không?**  
Có trong phạm vi capstone đồng bộ deletion, để server eventual biết ý định xóa.

**40. Vì sao phải tách 401 và 503?**  
401 liên quan auth/action required, 503 là lỗi tạm có thể backoff/retry.

**41. 422 nên retry mãi như 503 không?**  
Không; invalid payload cần xử lý lỗi có hành động thay vì loop.

**42. WorkManager TestDriver kiểm hết Doze/OS background limits không?**  
Không; đó là test harness, không bao trùm mọi cơ chế hệ điều hành thật.

**43. Unit test decideRemoteApply có đủ chứng minh Room transaction an toàn không?**  
Không. Cần kiểm check/write trong cùng transaction và race trên SQLite.

**44. Room in-memory test có chứng minh ghi chú còn sau kill process không?**  
Không; phải dùng file-backed DB và relaunch/device test.

**45. Một Compose test với danh sách giả có đủ chứng minh DAO lọc account đúng không?**  
Không. Cần Room/Repository tests.

**46. Test `LazyColumn` có cần hiểu viewport không?**  
Có; item ngoài màn chưa compose không nghĩa là bị filter.

**47. Vì sao không dùng `Thread.sleep` để tái hiện GET về muộn?**  
Timing phụ thuộc scheduler; dùng barriers/`CompletableDeferred` để điều khiển thứ tự.

**48. AC-14 bảo vệ điều gì?**  
Sửa đổi local pending không bị delayed old remote snapshot ghi đè.

**49. AC-15 bảo vệ điều gì?**  
ACK operation cũ không làm mất edit mới hơn hoặc clear pending sai.

**50. AC-13 bảo vệ điều gì?**  
Gửi lặp một operation không làm server side effect lặp khi backend hỗ trợ idempotency.

**51. AC-17–19 bảo vệ điều gì?**  
Account isolation ở UI, repository callbacks và Worker credentials.

**52. AC-30 kiểm tình huống nào?**  
Không có half-write khi transaction rollback/process interruption, và dữ liệu committed còn sau restart.

**53. Có được coi một test không chạy là PASS khi Gradle báo “BUILD SUCCESSFUL” không?**  
Không. Phải kiểm test discovery/execution count và report.

**54. Có được waiver một P0 data-loss vì chỉ còn một ngày nộp bài không?**  
Không trong scope đã chốt; cần sửa hoặc phê duyệt thay phạm vi mà không tuyên bố data-safe.

**55. Những gì có thể cắt khỏi MVP trước deadline?**  
Tags/favorites, attachments, collaboration, rich text; không cắt transaction/account isolation/conflict safety.

**56. Mức NF-P01 p95 ≤ 400 ms có phải quy định Google Play không?**  
Không, đó là ngân sách **minh họa do nhóm đặt**, phải gắn thiết bị/dataset và báo cáo đo thật.

**57. Warm DAO query p95 có bằng user-visible list p95 không?**  
Không; user-visible còn navigation, state propagation và Compose draw.

**58. Screen reader test có thể được thay bằng kiểm testTag không?**  
Không; phải kiểm accessible names/roles/focus và thao tác thật với TalkBack khi cần.

**59. Vì sao không đưa note body/token vào logs/artifacts?**  
Có nguy cơ rò dữ liệu riêng tư và credentials, kể cả khi là test environment.

**60. Build được AAB có chứng minh Google Play Production ready không?**  
Không; còn release policy, App access/Data safety/security, tests, version/signing và review.

**61. `GO` cho capstone có giống phát hành Production không?**  
Không; capstone sign-off xác nhận đồ án trong scope sandbox, production có gate riêng.

**62. Nếu 34/36 AC pass nhưng hai AC chưa chạy đều liên quan idempotency/account token, có GO không?**  
Không; `NEEDS_EVIDENCE/NO-GO` theo các bất biến Must-critical.

**63. Khi backend chưa hỗ trợ idempotency, nhóm có thể tự nhận M09 PASS không?**  
Không; cần dependency contract hoặc scope-change được duyệt.

**64. Một issue không reproduce trên laptop có phải false positive không?**  
Không; kiểm API/device/fixture/build và root-cause evidence.

**65. Tài liệu release decision cần gắn với gì?**  
Commit/versionCode, fixture/test profiles, test reports, open risks, owner/reviewer và quyết định.

**66. Có nên ghép R1 của F1 với R1 của F2 trong một tổng outbox không?**  
Không; các fixtures độc lập, phải reset giữa cases.

**67. Nếu list có 50.000 notes nhưng UI chỉ cần 50 previews, tối ưu ở đâu?**  
Query projection/Paging/index/Room Flow và Compose LazyColumn; đo trước đổi schema lớn.

**68. Khi disk full trong Save, UI có được thông báo đã commit không?**  
Không; phải báo chưa thể lưu và đưa đường phục hồi draft chưa lưu.

**69. Nếu Play pre-launch report xanh nhưng migration v4→v5 chưa test, data integrity gate đạt chưa?**  
Chưa; crawler có thể chưa tái hiện upgrade/old DB và PLR không thay migration tests.

**70. Câu hỏi cuối cùng trước khi đóng capstone là gì?**  
“**Từng Must/Invariant có bằng chứng trên đúng build/fixture, không còn blocker và phạm vi chưa làm đã được công bố/phê duyệt chưa?**”

## 26. Tài liệu tham khảo chính thức

### Android Developers — kiến trúc, offline-first và lưu trữ

- [Guide to app architecture](https://developer.android.com/topic/architecture) — UI/data layers, repositories, state holders, separation of concerns.
- [Data layer](https://developer.android.com/topic/architecture/data-layer) — repository, main-safety, local source of truth.
- [Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first) — offline reads, local/remote sources, sync và conflict strategies.
- [State production and UI architecture](https://developer.android.com/topic/architecture/ui-layer) — UI state, UDF và ViewModel separation.
- [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states) — Activity recreation, SavedStateHandle và persistent storage.
- [Room database](https://developer.android.com/training/data-storage/room) — Entity, DAO và Android SQLite.
- [Room observable queries](https://developer.android.com/training/data-storage/room/async-queries) — `Flow` và invalidation.
- [Migrate your Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions) — migration paths, exported schemas và MigrationTestHelper; API có thể khác giữa Room 2.x/3.x.
- [Test your Room database](https://developer.android.com/training/data-storage/room/testing-db) — database tests trong Android.

### Android Developers — Compose, Navigation, Paging, WorkManager

- [State in Compose](https://developer.android.com/develop/ui/compose/state) — state hoisting/remember/saveable và UDF.
- [Compose UI testing](https://developer.android.com/develop/ui/compose/testing) — semantics, assertions và synchronization.
- [Testing semantics](https://developer.android.com/develop/ui/compose/testing/semantics) — semantics tree/merged nodes và limitations.
- [Test Navigation Compose](https://developer.android.com/guide/navigation/testing/compose) — TestNavHostController, routes và Back.
- [Paging 3 overview](https://developer.android.com/topic/libraries/architecture/paging/v3-overview) — dữ liệu theo trang và integration với Compose.
- [WorkManager getting started](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started) — `OneTimeWorkRequest`, constraints, scheduling và retry.
- [Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work) — unique work, retry/backoff/constraints theo version.
- [Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing) — WorkManagerTestInitHelper/TestDriver.
- [Compose accessibility](https://developer.android.com/develop/ui/compose/accessibility) — accessible UI, labels/semantics.
- [Accessibility API defaults](https://developer.android.com/develop/ui/compose/accessibility/api-defaults) — Material controls và touch targets.

### Android Developers — chất lượng, đo kiểm và phát hành

- [Instrumented tests](https://developer.android.com/training/testing/instrumented-tests) — AndroidJUnitRunner và device tests.
- [Testing from the command line](https://developer.android.com/studio/test/command-line) — connected AndroidTest task và reports.
- [Build-managed devices](https://developer.android.com/studio/test/managed-devices) — emulator trong Gradle/CI.
- [Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview) — startup/frame timing, trace và repeated measurements.
- [SQLite performance best practices](https://developer.android.com/topic/performance/sqlite-performance-best-practices) — query volume, projection, indexes và EXPLAIN QUERY PLAN.
- [Android security best practices](https://developer.android.com/privacy-and-security/security-best-practices) — data protection, secrets và exported components.
- [Build and test App Bundles](https://developer.android.com/guide/app-bundle/test) — candidate build/testing trước phân phối.
- [Google Play pre-launch reports](https://support.google.com/googleplay/android-developer/answer/9842757?hl=en) — runtime crawler report trước phát hành.
- [Google Play staged rollout](https://support.google.com/googleplay/android-developer/answer/6346149?hl=en) — phân phối cập nhật theo tỷ lệ, hạn chế và halt.

### Server/API và HTTP contract

- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) — response status codes, `If-Match`/conditional requests và HTTP semantics.
- [HTTP Conditional Requests — RFC 9110 `13](https://www.rfc-editor.org/rfc/rfc9110#section-13) — preconditions và `412 Precondition Failed`.
- [HTTP Status Code 409 — RFC 9110 `15.5.10](https://www.rfc-editor.org/rfc/rfc9110#section-15.5.10) — conflict response semantics.
- [HTTP Status Code 429 — RFC 6585](https://www.rfc-editor.org/rfc/rfc6585#section-4) — throttling; client backoff phải theo hợp đồng API.
- [Idempotency-Key — IETF HTTPAPI draft](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/) — đặc tả đề xuất cho idempotency header; mức chuẩn hóa/cách server triển khai phải được xác nhận, không giả mọi backend hỗ trợ.

**Lưu ý nguồn:** Tài liệu Android có thể thay đổi API theo phiên bản Android Gradle Plugin, Kotlin/Compose, Room 2.x/3.x và WorkManager. Các snippets trong bài là **hợp đồng học thuật có chú thích**, không phải cấu hình Gradle/Room import đã được biên dịch hay bài test đã chạy. Trước khi triển khai vào dự án thật, kiểm compiler/library version và hành vi backend thực, không suy đoán từ pseudocode.

## 27. Tóm tắt phạm vi đã chốt và quyết định cuối

### 27.1. Một trang scope baseline

| Vấn đề | Quyết định |
| --- | --- |
| Mục tiêu | Text notebook hoạt động offline và đồng bộ an toàn |
| Nền tảng | Android/Kotlin/Compose/ViewModel/Room/WorkManager |
| Local source of truth | Room, UI đọc qua Repository |
| Account | `(accountId,noteId)`; A/B không trộn |
| Local save | Note + outbox trong một transaction |
| Sync | WorkManager khi đủ điều kiện, eventual retry |
| Server contract | Auth scope, revision precondition, idempotent operations |
| Conflict | Giữ local, lưu remote, không silent overwrite |
| Delete | Local tombstone + pending operation |
| Error policy | 503 retry, 401 auth, 412 conflict, disk-full save fail |
| Test data | F0–F5 độc lập, synthetic |
| Must | M01–M14, bất biến I01–I12 |
| Acceptance | AC-01–AC-36, test T01–T55 |
| Non-goals | Media, realtime collaboration, full OAuth/billing, auto production publish |
| Done | Evidence thật, no P0/P1, reviewer sign-off |
| Production | Gate bổ sung, không thuộc cam kết capstone sandbox |

### 27.2. Mẫu quyết định kiểm cuối

```text
Status as of this lesson authoring: SPECIFICATION ONLY
Build: NOT PROVIDED
Device tests: NOT_RUN
Room migration test: NOT_RUN
Server idempotency test: NOT_RUN
Compose UI/accessibility: NOT_RUN
Performance measurements: NOT_RUN
Play release: NOT PERFORMED

Next action for implementer:
  1. Confirm assumptions/backend contract.
  2. Implement M01-M14 against baseline.
  3. Run AC-01..36 with T01..T55.
  4. Record evidence and open risks.
  5. Obtain reviewer GO/NO-GO.
```

Điều này giúp tách “**bài học đã được soạn**” khỏi “**ứng dụng đã được nghiệm thu**”. Không dùng việc có mặt đầy đủ các bảng trong Markdown làm bằng chứng rằng app đã chạy.

### 27.3. Điều phải nhớ

**Chốt phạm vi** không có nghĩa hứa mọi tính năng, mà là thống nhất **một tập hành vi có thể kiểm** và cam kết không đánh đổi sự đúng đắn của dữ liệu để giao nhanh. Với sổ tay offline-first, dữ liệu cục bộ đã lưu phải tồn tại qua relaunch; Room là nguồn hiển thị nhất quán, note/outbox commit atomically; Worker có thể chạy lại, nên phải có operation ID/idempotency; server conflict, response cũ và ACK cũ không được ghi đè sửa mới; account A/B không được lẫn nhau, kể cả khi cùng note ID hoặc user logout giữa callback.

**Điều cần ghi nhớ:** **Một capstone chỉ đạt khi scope, code và evidence khớp nhau.** Đề bài được chốt thành M01–M14, I01–I12, AC-01–AC-36 và T01–T55 với fixture F0–F5 riêng biệt. Người đánh giá phải nhìn được kết quả **PASS/FAIL/NOT_RUN**, những giới hạn đã công bố, rủi ro còn mở và commit/build được kiểm. **Không có test thì không có PASS; không có ACK thì chưa đồng bộ; có nguy cơ mất dữ liệu hoặc lộ dữ liệu giữa tài khoản thì NO-GO.** Nếu phần lớn chức năng đã đẹp nhưng race/transaction/account isolation chưa bảo đảm, hãy sửa đúng lỗi trước khi gọi ứng dụng hoàn thành. Đồ án được phê duyệt trong sandbox cũng **không tự động đồng nghĩa đã sẵn sàng phát hành Production lên Google Play**.













