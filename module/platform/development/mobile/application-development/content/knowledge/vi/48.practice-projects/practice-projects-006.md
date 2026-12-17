# Xây dựng tính năng offline-first với hàng đợi và giải quyết xung đột

Người dùng không quan tâm request nào đang chạy khi họ ghi lại một sự cố tại hiện trường. Họ cần thấy nội dung vừa nhập, biết nội dung đã lưu ở đâu và tiếp tục làm việc khi thiết bị mất mạng. Khi mạng trở lại, ứng dụng phải gửi công việc còn thiếu, nhận thay đổi từ thiết bị khác và giữ được những chỉnh sửa chưa được người dùng quyết định bỏ.

Dự án này xây dựng **FieldLog Sync**, tính năng đồng bộ ghi chú công việc cho Android và iOS. Trọng tâm là hợp đồng giữa local database, hàng đợi bền vững và server: lúc nào một chỉnh sửa được coi là an toàn, request nào được phép thử lại, cách nhận diện cùng một tác động nghiệp vụ và cách giải quyết hai phiên bản cùng sửa một bản ghi.

Bài thuộc chương **Dự án thực hành** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, học về thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS; SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn giải pháp đa nền tảng. Đề bài trực tiếp là **“Xây dựng tính năng offline-first với hàng đợi và giải quyết xung đột”**.

Toàn bộ tài khoản, ghi chú, thời điểm, revision và kết quả dưới đây là dữ liệu tổng hợp phục vụ học tập. Code là khung triển khai có chủ ý, chưa được build hoặc chạy trên thiết bị trong repository này. Không có yêu cầu bổ sung trong SPECIAL_NOTE và không có backend thật được giả định đã tồn tại.

## 1. Mục tiêu và sản phẩm phải nộp

Sau dự án, người học cần chứng minh được các khả năng sau:

1. UI đọc dữ liệu local ngay cả khi không có mạng.
2. Một chỉnh sửa được lưu cùng dấu vết công việc cần đồng bộ trong một transaction.
3. Công việc còn nguyên sau khi process bị kết thúc.
4. Retry giữ nguyên định danh và nội dung của request đã đóng gói.
5. Server tránh tạo tác động nghiệp vụ lặp khi response bị mất.
6. Request mang revision kỳ vọng để phát hiện lost update.
7. Xung đột có đủ bản gốc, bản local và bản remote để xử lý.
8. Chỉnh sửa mới trong lúc request cũ đang gửi không bị ACK cũ ghi đè.
9. Delta sync không bỏ qua dữ liệu khi ứng dụng dừng giữa một page.
10. Logout, đổi tài khoản và callback cũ không làm trộn dữ liệu.
11. Android/iOS dùng cùng quy tắc đồng bộ dù khác scheduler và persistence adapter.
12. Báo cáo kiểm thử phân biệt thiết kế test với bằng chứng đã thực thi.

Sản phẩm nộp gồm một prototype có persistent store, fake server điều khiển lỗi, conflict UI, bộ test theo trace và báo cáo giới hạn. Người học có thể xây một nền tảng trước, nhưng phải ghi rõ nền tảng còn lại mới ở mức thiết kế nếu chưa triển khai.

### 1.1. Ranh giới của bài

Bài này bắt đầu với database hiện tại đã mở thành công. Không xây lại lịch sử migration nhiều phiên bản, không lặp quy trình khôi phục navigation sau xoay màn hình và không coi state restoration của OS là cơ chế lưu queue. Những chủ đề đó chỉ xuất hiện khi tạo ra ràng buộc cho sync.

Backend được mô tả đủ để viết fake server và contract test. Production còn cần authorization, vận hành, giới hạn tải và chính sách lưu dữ liệu riêng. Lab không triển khai realtime đồng biên tập từng ký tự, CRDT tổng quát hoặc upload video lớn.

### 1.2. Tình huống chính

Kỹ thuật viên An dùng điện thoại A, đồng nghiệp Bình dùng máy tính bảng B. Cả hai được phép sửa ghi chú `NOTE-420` trong phạm vi tài khoản học tập `ACCOUNT-A`.

| Thuộc tính | Giá trị ban đầu |
| --- | --- |
| ID | NOTE-420 |
| Title | Kiểm tra bơm tầng hầm |
| Body | Áp suất ổn định |
| Priority | NORMAL |
| Status | OPEN |
| Server revision | 7 |
| Deleted | false |

A mất mạng. An đổi body thành “Có rung khi khởi động”. B vẫn online và đổi priority thành HIGH. Khi A có mạng lại, hệ thống cần nhận ra hai thay đổi ở hai field khác nhau có thể hợp nhất.

Ở nhánh khác, B cũng sửa body thành “Đã thay vòng bi”. Hai mô tả khác nhau không được âm thầm chọn theo đồng hồ điện thoại. Người dùng phải thấy đủ ngữ cảnh để quyết định.

### 1.3. Hợp đồng trải nghiệm

- Sau local commit, UI hiển thị nội dung mới và nhãn “Đã lưu trên thiết bị”.
- Khi chưa có xác nhận cuối từ server, nhãn là “Chờ đồng bộ” hoặc trạng thái cụ thể hơn.
- Đóng app không hủy ý định đã lưu.
- Mất mạng không biến nội dung thành read-only nếu nghiệp vụ cho phép sửa offline.
- Conflict không làm biến mất bản local.
- “Đã đồng bộ” có nghĩa snapshot hiện tại đã được xác nhận và không còn công việc mới hơn cần gửi.

## 2. Kiến trúc: local projection, work queue và server authority

### 2.1. Phân chia trách nhiệm

```mermaid
flowchart LR
    U[Native UI] --> R[Repository]
    R --> D[(Local database)]
    D --> U
    D --> W[Durable sync work]
    W --> P[Request planner]
    P --> O[Immutable outbox request]
    O --> X[Dispatcher]
    X --> S[Server]
    S --> C[Canonical ACK or conflict]
    C --> R
    S --> L[Delta change feed]
    L --> I[(Durable remote inbox)]
    I --> R
```

UI quan sát local projection. Response mạng đi qua repository và transaction trước khi thay đổi UI. Đây cũng là hướng tổ chức data layer trong [hướng dẫn offline-first của Android](https://developer.android.com/topic/architecture/data-layer/offline-first): local source cung cấp dữ liệu đọc cho các tầng phía trên.

Server quyết định quyền truy cập và thứ tự revision của bản ghi dùng chung. Local projection có thể chứa ý định mới chưa có trên server; vì vậy “local là nguồn đọc của UI” không có nghĩa thiết bị tự quyết định trạng thái cuối của mọi tài nguyên.

### 2.2. Hai giai đoạn của hàng đợi

Lab tách hàng đợi thành hai giai đoạn để giải quyết trường hợp người dùng tiếp tục sửa trong lúc đang gửi:

| Giai đoạn | Nội dung | Có được thay đổi? |
| --- | --- | --- |
| `sync_work` | Bản ghi nào còn ý định local chưa xử lý, local sequence hiện tại | Có, cập nhật trong transaction với chỉnh sửa |
| `outbox_operations` | Một request cụ thể: method, path, revision kỳ vọng, payload và key | Bất biến sau khi seal |

`sync_work` là hàng đợi công việc bền vững, không chỉ là cờ trong memory. Planner đọc nó để tạo request khi record không còn request trước đang chờ xác định kết quả. Tách hai giai đoạn giúp gộp các lần gõ chưa gửi mà vẫn giữ request đã gửi nguyên vẹn.

Nếu implementation chọn một outbox duy nhất, vẫn cần biểu diễn riêng “ý định còn thay đổi” và “request đã có thể tới server”. Không được đổi payload dưới một idempotency key cũ.

### 2.3. Một lane cho mỗi bản ghi

Mỗi cặp `(accountId, noteId)` có tối đa một request chưa biết kết quả cuối. Hai ghi chú khác nhau có thể đồng bộ song song với giới hạn concurrency. Hai mutation của cùng ghi chú phải theo thứ tự nghiệp vụ.

Ví dụ, request đầu sửa title dựa trên revision 7. Chỉnh sửa body tiếp theo sẽ được đóng gói sau ACK, dựa trên revision mới mà server trả về. Không tạo trước hai request cùng dựa trên revision 7 rồi mong server tự suy ra thứ tự.

Một request conflict giữ lane ở trạng thái cần giải quyết. Các ghi chú không liên quan vẫn tiếp tục. Đây là thứ tự theo aggregate, không phải FIFO toàn bộ tài khoản.

### 2.4. Các thành phần cần hiện thực

```text
Feature/
  domain/Note, SyncState, MergeDecision
  local/NoteStore, WorkStore, OutboxStore, ConflictStore
  sync/Planner, Dispatcher, Puller, Reconciler
  network/NoteAPI, ChangeFeedAPI, OperationStatusAPI
  platform/AndroidScheduler hoặc IOSBackgroundAdapter
  test/FakeServer, FaultScript, TraceRecorder
```

Đây là sơ đồ logical, không buộc đặt thư mục theo đúng tên. Mỗi thành phần cần interface rõ để test với database trên đĩa và clock/transport được inject.

## 3. Invariants: điều kiện phải đúng ở mọi lần gián đoạn

### 3.1. Bảo toàn dữ liệu local

1. Note và work marker được ghi cùng transaction.
2. UI chỉ báo lưu local sau commit.
3. Queue không phụ thuộc vào vòng đời một màn hình.
4. Local sequence chỉ tăng trong phạm vi bản ghi.
5. Một ACK cho sequence cũ không xóa thay đổi sequence mới.
6. Conflict snapshot được lưu trước khi UI được yêu cầu giải quyết.

Nếu ghi note thành công rồi process chết trước khi enqueue, note có thể nằm local vĩnh viễn mà không có công việc gửi. Nếu enqueue trước nhưng note chưa commit, worker có thể gửi một snapshot chưa tồn tại. Atomicity giải quyết cả hai cửa sổ này.

### 3.2. Bảo toàn giao thức

1. Cùng request dùng cùng operation ID, key và payload qua mọi retry.
2. Key không được dùng cho hai nội dung khác nhau.
3. Server commit mutation và receipt dedup trong cùng transaction nghiệp vụ.
4. Revision được kiểm tra tại server, cùng lúc với write.
5. Timeout là kết quả chưa biết, không chứng minh server chưa nhận.
6. Response 202 chỉ xác nhận nhận việc nếu contract định nghĩa như vậy; chưa phải ACK hoàn tất.

“Exactly once” không phải thuộc tính có sẵn của mạng. Lab sử dụng delivery có thể lặp, kết hợp server dedup và state reconciliation để đạt một tác động nghiệp vụ cho một operation hợp lệ trong thời hạn hợp đồng.

### 3.3. Cô lập tài khoản và tiến độ pull

- Mọi row, cursor, lease và conflict đều có account scope.
- Worker lấy credential từ session phù hợp, không từ payload UI.
- Response cũ không được áp vào scope của tài khoản mới.
- Change page và cursor kế tiếp được lưu atomic.
- Cursor là token opaque; client không tự cộng hoặc so sánh từ chuỗi.
- Remote change chưa thể merge phải được lưu bền vững trước khi advance cursor.

Không dùng một biến `isSyncing` toàn cục để thay cho những điều kiện này. Biến đó biến mất khi process chết và không bảo vệ hai worker cùng chạy.

## 4. Mô hình dữ liệu tối thiểu cho dự án

### 4.1. Bốn giá trị cần phân biệt

| Giá trị | Chủ thể cấp | Ý nghĩa |
| --- | --- | --- |
| `local_seq` | Database local | Thứ tự ý định người dùng trên thiết bị |
| `server_revision` | Server | Phiên bản được chấp nhận của một note |
| `operation_id` | Client trước lần gửi đầu | Định danh một request bất biến |
| `change_cursor` | Server | Vị trí đọc change feed theo hợp đồng |

`local_seq=18` không có nghĩa mới hơn `server_revision=9`. Hai số thuộc hai không gian khác nhau. Device timestamp có thể dùng hiển thị hoặc chẩn đoán, không thay thế revision kiểm soát concurrency.

### 4.2. Local record và server base

Một note giữ cả bản đã biết từ server và bản người dùng muốn thấy:

```sql
CREATE TABLE notes (
    account_id TEXT NOT NULL,
    note_id TEXT NOT NULL,
    desired_json TEXT NOT NULL,
    base_json TEXT,
    server_revision INTEGER,
    local_seq INTEGER NOT NULL,
    acknowledged_local_seq INTEGER NOT NULL DEFAULT 0,
    deleted_locally INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (account_id, note_id)
);

CREATE TABLE sync_work (
    account_id TEXT NOT NULL,
    note_id TEXT NOT NULL,
    desired_seq INTEGER NOT NULL,
    blocked_reason TEXT,
    next_attempt_at_ms INTEGER,
    PRIMARY KEY (account_id, note_id),
    FOREIGN KEY (account_id, note_id)
        REFERENCES notes(account_id, note_id)
);
```

`base_json` là snapshot canonical dùng làm tổ tiên cho three-way merge. Không chỉ giữ revision vì revision không cho biết field nào đã thay đổi. Note chưa từng upload có base null và được xử lý theo nhánh create.

Schema minh họa bỏ bớt check constraint/serialization detail để tập trung giao thức. Trên Android có thể map bằng Room; trên iOS dùng một persistence adapter bảo đảm transaction tương đương.

### 4.3. Request đã seal

```sql
CREATE TABLE outbox_operations (
    account_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    note_id TEXT NOT NULL,
    request_method TEXT NOT NULL,
    request_path TEXT NOT NULL,
    expected_revision INTEGER,
    payload_json TEXT NOT NULL,
    payload_digest TEXT NOT NULL,
    submitted_local_seq INTEGER NOT NULL,
    submitted_snapshot_json TEXT NOT NULL,
    state TEXT NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at_ms INTEGER,
    lease_token TEXT,
    lease_owner TEXT,
    lease_until_ms INTEGER,
    last_error_code TEXT,
    PRIMARY KEY (account_id, operation_id)
);

CREATE INDEX outbox_due_idx
ON outbox_operations(account_id, state, next_attempt_at_ms);

CREATE UNIQUE INDEX one_active_operation_per_note
ON outbox_operations(account_id, note_id)
WHERE state IN (
    'READY', 'IN_FLIGHT', 'RETRY_WAIT',
    'ACK_UNKNOWN', 'BLOCKED_AUTH', 'CONFLICT'
);
```

Partial index là một cách enforce lane trong SQLite. ORM/engine khác có thể dùng active-operation pointer hoặc constraint tương đương; test phải chứng minh hai planner không tạo hai active requests.

`payload_digest` phát hiện việc client tái sử dụng key với nội dung khác. Server cũng phải tính và kiểm fingerprint, không tin digest do client tự khai. Fingerprint bao gồm những thành phần có ý nghĩa của request, kể cả precondition.

### 4.4. Conflict và remote inbox

```sql
CREATE TABLE conflicts (
    account_id TEXT NOT NULL,
    conflict_id TEXT NOT NULL,
    note_id TEXT NOT NULL,
    rejected_operation_id TEXT,
    base_json TEXT,
    local_json TEXT NOT NULL,
    remote_json TEXT NOT NULL,
    remote_revision INTEGER NOT NULL,
    local_seq_at_capture INTEGER NOT NULL,
    conflict_fields_json TEXT NOT NULL,
    state TEXT NOT NULL,
    PRIMARY KEY (account_id, conflict_id)
);

CREATE TABLE remote_inbox (
    account_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    note_id TEXT NOT NULL,
    server_revision INTEGER NOT NULL,
    snapshot_json TEXT NOT NULL,
    applied INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (account_id, event_id)
);

CREATE TABLE sync_cursors (
    account_id TEXT NOT NULL PRIMARY KEY,
    cursor_token TEXT NOT NULL
);
```

Inbox chứa snapshot đầy đủ trong contract của lab. Nếu server trả patch, cần thêm thứ tự, base revision và cách khôi phục patch bị thiếu; không được áp một patch lên bất kỳ local state nào.

### 4.5. Dữ liệu nào không ở queue?

Queue không chứa access token, refresh token, view instance, callback hoặc open file handle. Payload cần đủ để tái tạo request nghiệp vụ; credential được lấy tại thời điểm gửi từ session đã xác thực.

Ảnh nằm trong app-owned storage. Queue giữ attachment ID và tham chiếu bền vững tới file, không nhúng nhiều megabyte vào input của scheduler. Thiết kế file import và schema migration không phải nội dung cần triển khai lại trong lab này.

## 5. Ghi local và tạo request mà không mất ý định

### 5.1. Transaction của một chỉnh sửa

Repository nhận một command theo field, thay vì toàn bộ snapshot lấy từ UI cũ. Với note hiện có, transaction làm ba việc:

1. Đọc note trong đúng account scope.
2. Áp thay đổi và tăng `local_seq`.
3. Upsert `sync_work.desired_seq` bằng sequence mới.

```kotlin
suspend fun changeBody(
    scope: AccountScope,
    noteId: String,
    body: String
) {
    database.withTransaction {
        sessionFence.requireCurrent(scope)
        val current = notes.require(scope.accountId, noteId)
        val next = current.copy(
            desired = current.desired.copy(body = body),
            localSeq = current.localSeq + 1
        )
        notes.update(next)
        work.upsert(
            accountId = scope.accountId,
            noteId = noteId,
            desiredSeq = next.localSeq
        )
    }
    scheduler.signal(scope)
}
```

`AccountScope` chứa account ID và session generation. `requireCurrent` ở đây là contract của lab, không phải API framework. Kiểm fence và ghi database phải cùng cơ chế serialize với account transition, tránh một lần kiểm tra rời rạc rồi tài khoản đổi ngay trước commit.

Scheduler chỉ được gọi sau commit. Nếu app chết giữa commit và signal, dữ liệu vẫn an toàn; lần launch/foreground hoặc lịch đánh thức tiếp theo phải quét work chưa xử lý. Đây là lý do không được để scheduler là bằng chứng duy nhất cho việc còn công việc.

### 5.2. Tạo mới khi offline

Client cấp note ID ổn định trước local commit. Server chấp nhận ID do client cấp theo format và authorization của contract. Không chờ server cấp ID mới cho phép người dùng viết.

```text
Local create:
  note_id = NOTE-NEW-81
  base_json = null
  server_revision = null
  local_seq = 1
  desired = nội dung mới
  sync_work.desired_seq = 1

Planner later:
  operation_id = OP-CREATE-81
  kind = CREATE
  submitted_local_seq = 1 hoặc sequence mới nhất
```

Trong app thật nên dùng UUID/identifier có xác suất trùng phù hợp; các ID ngắn trong bài giúp đọc trace. Server vẫn cần unique constraint theo account/note ID. Một request create lặp lại với cùng operation key phải trả receipt cũ, không tạo note thứ hai.

### 5.3. Planner đóng gói request

Planner chỉ hoạt động nếu note có work, không có active operation và không đang conflict/block bởi policy. Nó chụp desired snapshot, base revision và local sequence trong transaction.

```text
BEGIN LOCAL TRANSACTION
  Assert account scope is usable
  Find next eligible sync_work row
  Assert no active operation for this note
  Read note desired + base + server revision + local sequence
  Build deterministic request bytes
  Allocate operation ID once
  Insert READY operation with submitted snapshot
  Keep work row until canonical acknowledgement
COMMIT
```

Giữ work row qua lúc gửi giúp nhìn thấy phần ý định mới hơn. Sau ACK, repository quyết định xóa work hoặc giữ lại để planner tạo operation kế tiếp. Không xóa work ngay khi request bắt đầu.

Nếu desired bằng base theo equality nghiệp vụ và không còn thay đổi cần gửi, planner có thể hoàn tất work mà không tạo request. Equality cần thống nhất về field có ý nghĩa; không so JSON khác thứ tự key rồi kết luận nội dung khác.

### 5.4. Coalescing an toàn

Người dùng gõ body ba lần trước khi planner chạy. Work marker chuyển từ seq 10 đến 12, còn desired chứa nội dung cuối. Planner tạo một request cho seq 12. Đây là coalescing trước khi seal.

Khi operation đã READY, lab coi nó bất biến dù chưa biết đã rời thiết bị hay chưa. Cách chọn này làm giao thức đơn giản hơn: chỉnh sửa seq 13 chỉ thay desired và work, request seq 12 vẫn giữ nguyên. Muốn tối ưu bằng cách hủy request chưa gửi, cần chứng minh nó chưa có thể tới server và lưu trạng thái superseded atomic.

Không coalesce các command có side effect độc lập như “tăng bộ đếm thêm 1”, “gửi thông báo” hoặc “ghi nhận thanh toán”. Snapshot cuối không thể thay thế lịch sử nghiệp vụ đó.

### 5.5. Xóa trước khi từng được gửi

Nếu note mới chưa có base và chưa có operation có thể tới server, create rồi delete có thể triệt tiêu local theo policy. Nếu create đã IN_FLIGHT hoặc ACK_UNKNOWN, không được xóa mọi dấu vết: server có thể đã tạo note.

Trong trường hợp chưa biết kết quả, giữ lane và xác định create trước. Khi create được xác nhận, gửi delete dựa trên revision canonical. UI có thể ẩn note khỏi danh sách mặc định, nhưng database vẫn giữ tombstone và công việc chưa hoàn tất.

## 6. Server contract: dedup và optimistic concurrency

### 6.1. Request update minh họa

```http
PATCH /v1/notes/NOTE-420 HTTP/1.1
Authorization: Bearer <credential for ACCOUNT-A>
Idempotency-Key: OP-420-A1
If-Match: "note-420-r7"
Content-Type: application/json

{
  "operationId": "OP-420-A1",
  "set": {
    "body": "Có rung khi khởi động"
  }
}
```

`Idempotency-Key` là hợp đồng ứng dụng được lab định nghĩa, không phải phép đảm bảo tự sinh từ tên header. `If-Match` dùng strong ETag để phát hiện resource đã thay đổi; HTTP định nghĩa precondition này nhằm ngăn ghi đè ngoài ý muốn và có thể trả 412 khi không khớp. [RFC 9110, mục If-Match](https://www.rfc-editor.org/rfc/rfc9110.html#name-if-match).

Lab quy định ETag được server cấp, thay đổi với representation dùng trong concurrency check. Client giữ nguyên token, không tự ghép chuỗi `r7` trong implementation production. Revision số trong body phục vụ trace và quy tắc merge của lab.

### 6.2. Thứ tự xử lý ở server

```text
Authenticate request and authorize access
Compute request fingerprint
Begin server transaction
  Find receipt by (account scope, operation ID)
  If receipt exists:
    reject if fingerprint differs
    otherwise return stored outcome
  Lock/read target resource or use atomic conditional write
  Validate expected revision and business rules
  Apply mutation once
  Increment server revision
  Append change event
  Insert operation receipt containing canonical outcome
Commit server transaction
Return canonical outcome
```

Dedup lookup phải đứng trước việc đánh lại revision của cùng operation đã commit. Nếu response đầu mất, retry vẫn mang precondition cũ. Nếu server chỉ kiểm revision trước rồi trả conflict, client có thể hiểu nhầm chính thao tác đã thành công của mình là thay đổi cạnh tranh.

Authorization vẫn diễn ra trên retry. Receipt không được cho phép một tài khoản khác xem dữ liệu chỉ nhờ biết operation ID. Dedup key và lookup phải nằm trong phạm vi đã xác thực.

### 6.3. Race ở server

Hai request khác operation ID cùng kỳ vọng revision 7 không thể cùng thành công chỉ vì cùng đọc được 7. Server cần row lock, compare-and-swap hoặc transaction isolation phù hợp để một write thành revision 8 và write còn lại bị từ chối.

```sql
UPDATE notes
SET body = :body,
    revision = revision + 1
WHERE account_id = :account_id
  AND note_id = :note_id
  AND revision = :expected_revision;
```

Kiểm row count, sau đó ghi receipt/change event trong cùng transaction. SQL này chỉ minh họa conditional update; production cần xử lý create/delete, quyền, unique constraints và isolation cụ thể.

Dedup receipt cần unique constraint. Hai retry đồng thời cùng key có thể cùng nhìn thấy chưa có receipt nếu không khóa/điều phối đúng. Unique conflict phải dẫn tới đọc lại receipt hợp lệ, không áp mutation lần hai.

### 6.4. ACK thành công

```json
{
  "operationId": "OP-420-A1",
  "outcome": "APPLIED",
  "noteId": "NOTE-420",
  "serverRevision": 8,
  "etag": "note-420-r8",
  "canonical": {
    "title": "Kiểm tra bơm tầng hầm",
    "body": "Có rung khi khởi động",
    "priority": "NORMAL",
    "status": "OPEN",
    "deleted": false
  }
}
```

ACK mang canonical snapshot vì server có thể normalize dữ liệu hoặc thêm field được tính. Client kiểm operation ID, account scope, schema và giá trị hợp lệ rồi mới apply. HTTP 200 với body sai contract không phải thành công ở tầng nghiệp vụ.

### 6.5. Conflict response

```json
{
  "operationId": "OP-420-A1",
  "outcome": "REVISION_MISMATCH",
  "currentRevision": 8,
  "currentETag": "note-420-r8",
  "current": {
    "title": "Kiểm tra bơm tầng hầm",
    "body": "Áp suất ổn định",
    "priority": "HIGH",
    "status": "OPEN",
    "deleted": false
  }
}
```

Lab chọn 412 cho ETag mismatch và dùng error code cụ thể trong body. HTTP 409 dành cho conflict nghiệp vụ được API định nghĩa, chẳng hạn transition không còn hợp lệ. Client không diễn giải mọi 409 thành một bài toán text merge.

Nếu conflict snapshot không nằm trong response, client tải current resource theo API được phép. Lần tải đó cũng có thể thay đổi; revision của snapshot phải đi cùng dữ liệu để lần retry có precondition chính xác.

### 6.6. Thời hạn receipt và thiết bị offline lâu

Lab đặt fixture receipt retention là **30 ngày kể từ lần server chấp nhận operation**. Đây là tham số học tập, không phải giá trị khuyến nghị chung. Với response mất lâu hơn thời hạn này, client không được kết luận retry vô hạn vẫn được dedup.

Contract cần một trong các phương án: receipt tồn tại ít nhất bằng thời gian retry hỗ trợ; operation ID được lưu trong business record/audit; hoặc endpoint reconciliation xác định outcome trước khi tái gửi. Nếu server không còn đủ lịch sử, operation vào trạng thái cần kiểm tra thay vì phát sinh request mới mù quáng.

## 7. Dispatcher, lease và retry

### 7.1. State machine của request

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> IN_FLIGHT: atomic claim + lease
    RETRY_WAIT --> IN_FLIGHT: due + claim
    ACK_UNKNOWN --> IN_FLIGHT: reconcile or repeat same request
    IN_FLIGHT --> ACKED: canonical outcome persisted
    IN_FLIGHT --> RETRY_WAIT: temporary rejection before success known
    IN_FLIGHT --> ACK_UNKNOWN: timeout or transport uncertainty
    IN_FLIGHT --> BLOCKED_AUTH: session cannot authorize
    IN_FLIGHT --> CONFLICT: revision mismatch persisted
    IN_FLIGHT --> REJECTED: permanent business rejection
    BLOCKED_AUTH --> READY: same account authorized again
    CONFLICT --> RESOLVED: user or deterministic merge decision
    ACKED --> [*]
    REJECTED --> [*]
    RESOLVED --> [*]
```

`REJECTED` kết thúc request, nhưng chưa chắc kết thúc ý định local. UI phải cho người dùng sửa dữ liệu, xuất bản local hoặc bỏ theo policy; không tự xóa note chỉ vì server validation fail.

`ACK_UNKNOWN` có thể dùng cùng đường retry với lỗi tạm thời, nhưng giữ nhãn riêng giúp vận hành hiểu request có thể đã commit. Không hiển thị “chưa gửi” cho một request đã timeout sau khi gửi bytes.

### 7.2. Atomic claim

Hai worker có thể thức cùng lúc từ foreground và background. Claim phải ở database, không chỉ ở một mutex trong process:

```text
BEGIN LOCAL TRANSACTION
  Select one due operation for this account
  Verify lease absent or expired under recovery policy
  Set state = IN_FLIGHT
  Set lease_token = newly generated fencing token
  Set lease_owner = current process session
  Set lease_until = now + lease duration
  Increment attempt_count
COMMIT
Send captured immutable request outside transaction
```

Không giữ database transaction mở trong suốt network request. Request có thể mất hàng chục giây; giữ transaction sẽ chặn UI và không biến local/remote thành một distributed transaction.

### 7.3. Lease hết hạn và response cũ

Lease giúp worker khác lấy lại công việc khi owner chết. Lease không ngăn request cũ đã tới server. Vì vậy nó cần cả idempotency và fencing token khi apply kết quả local.

```sql
UPDATE outbox_operations
SET state = :next_state,
    lease_token = NULL,
    lease_owner = NULL,
    lease_until_ms = NULL
WHERE account_id = :account_id
  AND operation_id = :operation_id
  AND lease_token = :claimed_token;
```

Nếu row count bằng 0, worker cũ không còn quyền chuyển trạng thái. Nó không được ghi đè trạng thái mới bằng lỗi timeout cũ. Canonical ACK có thể được đưa vào đường reconciliation idempotent theo operation ID; không áp tùy tiện ngoài transaction fence.

Lease dùng thời gian có giới hạn và policy cho clock jump. Trong process dùng monotonic clock cho deadline; sau restart dùng persisted deadline cùng sanity check hoặc session-owner recovery. Không so timestamp của hai thiết bị để quyết định lease local.

### 7.4. Phân loại lỗi

| Kết quả | Hành động local | Có tự retry? |
| --- | --- | --- |
| Không có network route | Giữ work/request, chờ điều kiện | Có |
| Timeout sau send | ACK_UNKNOWN, cùng key | Có, theo contract |
| 429 | Tôn trọng thời gian chờ của server | Có |
| 5xx | Retry có giới hạn và jitter | Thường có |
| 401 | Refresh có điều phối hoặc BLOCKED_AUTH | Không lặp credential cũ |
| 403 | Báo quyền không còn hợp lệ | Cần policy/người dùng |
| 412 revision mismatch | Lưu conflict và reconcile | Không retry nguyên trạng mãi |
| 422 validation | Lưu lỗi theo field/command | Sau khi dữ liệu được sửa |
| Response sai schema | Giữ bằng chứng, báo protocol error | Không đánh ACK |

Mỗi API cần định nghĩa error semantics riêng. Ví dụ 404 có thể là resource không tồn tại, không còn quyền xem hoặc route sai; không tự biến mọi 404 thành delete đã hoàn tất.

### 7.5. Exponential backoff và jitter

Lab dùng công thức học tập:

```text
cap(n) = min(15 phút, 2 giây × 2^(n-1))
delay(n) = random trong [0, cap(n)]
next_attempt_at = now + max(delay(n), retry_after nếu có)
```

Với attempt 1, cap là 2 giây; attempt 2 là 4 giây; attempt 3 là 8 giây. Đây là full jitter, không phải lịch chạy chính xác. Scheduler OS có thể trì hoãn thêm; UI không hứa đồng bộ vào đúng timestamp này.

Inject random và clock để test. Có thể đặt giới hạn cho một phiên chạy, nhưng đạt giới hạn không đồng nghĩa xóa operation. Chuyển sang retry sau/needs attention theo mức độ lỗi và lưu dữ liệu nguyên vẹn.

### 7.6. Connectivity chỉ là tín hiệu

Thiết bị báo có Wi-Fi vẫn có thể gặp captive portal, DNS fail hoặc server không truy cập được. Dùng connectivity để tránh lần thử vô ích và signal scheduler; kết quả request mới cho biết thao tác có thành công hay không.

Một lần “mạng trở lại” không reset mọi backoff và không mở hàng trăm kết nối đồng thời. Tôn trọng rate limit, giới hạn concurrency và ưu tiên work cũ theo policy đã chốt.

## 8. Áp ACK khi người dùng tiếp tục sửa

### 8.1. Cửa sổ gây mất dữ liệu phổ biến

```text
T0  desired body = "A", local_seq = 10
T1  seal OP-10 với submitted body = "A", submitted_seq = 10
T2  gửi OP-10
T3  người dùng đổi body = "B", local_seq = 11
T4  server ACK OP-10 với canonical body = "A"
```

Nếu handler T4 thay toàn bộ local note bằng canonical và đặt SYNCED, body B biến mất. Request thành công nhưng ứng dụng đã làm mất ý định mới hơn.

ACK phải được áp dựa trên snapshot đã gửi và sequence, không dựa trên assumption rằng note chưa đổi từ lúc send. Giữ `submitted_snapshot_json` cho phép phân biệt phần nào của desired hiện tại xuất hiện sau request.

### 8.2. Transaction ACK của lab

```text
BEGIN LOCAL TRANSACTION
  Validate account/session response fence
  Load operation by ID and validate response correlation
  If operation already ACKED, treat this as duplicate ACK
  Load current note
  Let S = submitted snapshot
  Let D = current desired snapshot
  Let R = canonical response
  If D has no edits newer than submitted sequence:
    desired = R
    base = R
    server_revision = response revision
    acknowledge submitted sequence
    remove completed work
  Else:
    rebase post-submit edits using merge(S, D, R)
    base = R
    server_revision = response revision
    keep work for remaining desired changes
    persist conflict if rebase is ambiguous
  mark operation ACKED
  clear its lease
COMMIT
```

`merge(S,D,R)` ở đây xử lý phần chỉnh sửa sau send; S là tổ tiên cho các chỉnh sửa đó. Khi xử lý remote conflict của một request chưa apply, tổ tiên lại là `base_json` trước request. Nhầm hai tổ tiên có thể áp lại thay đổi đã được server nhận hoặc bỏ sót thay đổi mới.

Nếu canonical response chuẩn hóa cùng field mà người dùng vừa sửa tiếp, rebase có thể cần quyết định thay vì tự nhận mọi chuẩn hóa là vô hại. Lab chỉ auto merge khi quy tắc field cho phép.

### 8.3. Ví dụ ACK không còn mới nhất về mặt UI

OP-10 gửi body A. Trước ACK, người dùng chỉ đổi priority từ NORMAL sang HIGH. Server trả body A và priority NORMAL ở revision 8.

| Thành phần | Body | Priority |
| --- | --- | --- |
| Submitted S | A | NORMAL |
| Desired D hiện tại | A | HIGH |
| Canonical R | A | NORMAL |
| Desired sau ACK | A | HIGH |
| Base sau ACK | A | NORMAL |

Operation cũ ACKED. Note vẫn chờ đồng bộ vì desired khác base. Planner tiếp theo tạo OP-11 với precondition revision 8 và thay đổi priority HIGH.

UI không hiển thị SYNCED giữa hai bước nếu trạng thái hiện tại còn work. WorkManager báo job hoàn thành cũng không thay đổi kết luận này.

### 8.4. Local sequence và acknowledged prefix

`acknowledged_local_seq` ghi phần sequence đã được một request xác nhận. Nó giúp trace, nhưng không phải phép tính duy nhất để xác định clean. Auto merge, canonical normalization hoặc user revert có thể làm desired bằng base dù sequence cao hơn.

Lab xác định clean bằng điều kiện đồng thời:

- Không có active operation chưa rõ kết quả.
- Không có conflict/rejection chưa được xử lý.
- Desired tương đương base theo domain equality.
- Không còn sync_work cần phát sinh mutation.

Khi merge làm thay đổi desired, repository tăng local sequence trong transaction. Sequence là thứ tự projection local, không dùng như revision global hoặc số tác động đã được server chấp nhận.

### 8.5. Remote delta xuất hiện trước ACK

Server có thể đưa revision 8 vào change feed trước khi response OP-10 về thiết bị. Lab lưu event đó vào remote inbox khi lane đang active, chưa ghi đè base hoặc desired của lane.

Sau khi xác định OP-10, reconciler xử lý inbox theo revision. Event revision bằng hoặc cũ hơn base đã biết được bỏ qua về mặt projection. Event mới hơn được merge tiếp. Cursor có thể tiến vì event đã nằm bền vững trong inbox, không vì client đã bỏ event đi.

Cách này ưu tiên cơ chế dễ kiểm chứng hơn việc áp đồng thời ACK và delta. Nếu cần hiển thị remote event ngay khi request đang gửi, implementation phải có causal correlation và thuật toán rebase phức tạp hơn.

## 9. Three-way merge và conflict policy

### 9.1. Ba phiên bản bắt buộc

- **Base B:** snapshot server mà local edit dựa vào.
- **Local L:** desired hiện tại, gồm cả chỉnh sửa chưa gửi mới nhất.
- **Remote R:** snapshot canonical cùng revision mới do server cung cấp.

Two-way merge chỉ nhìn L và R không biết bên nào đã đổi field nào. Nếu local priority vẫn NORMAL, đó có thể là chủ ý hạ ưu tiên hoặc chỉ là giá trị cũ chưa được cập nhật. Base cung cấp thông tin để phân biệt.

### 9.2. Quy tắc theo field của lab

Với một field scalar có equality được định nghĩa:

```text
Nếu L == R: chọn giá trị chung
Nếu L == B: local chưa đổi, chọn R
Nếu R == B: remote chưa đổi, chọn L
Còn lại: field conflict
```

Quy tắc này áp dụng cho title, body và priority trong lab. Body được xem là một field nguyên khối; không tự ghép hai đoạn văn chỉ vì có thể nối chuỗi. Với status, ngoài equality còn phải kiểm state transition nghiệp vụ.

### 9.3. Hàm merge thuần

```kotlin
sealed interface FieldMerge<out T> {
    data class Value<T>(val value: T) : FieldMerge<T>
    data class Conflict<T>(
        val base: T,
        val local: T,
        val remote: T
    ) : FieldMerge<T>
}

fun <T> mergeField(base: T, local: T, remote: T): FieldMerge<T> =
    when {
        local == remote -> FieldMerge.Value(local)
        local == base -> FieldMerge.Value(remote)
        remote == base -> FieldMerge.Value(local)
        else -> FieldMerge.Conflict(base, local, remote)
    }
```

Hàm thuần không ghi database và không gọi mạng. Note merger gọi nó cho từng field rồi áp validation domain. Vì vậy cùng fixture có thể chạy trên Kotlin, Swift hoặc một lõi chia sẻ và cho kết quả tương đương.

Phải phân biệt field không có trong patch với field hiện diện có giá trị null. Lab merge trên full domain snapshot đã decode, tránh dùng `null` làm cả hai ý nghĩa.

### 9.4. Nhánh tự hợp nhất được

Dùng dữ liệu NOTE-420 ở đầu bài:

| Field | Base r7 | Local | Remote r8 | Kết quả |
| --- | --- | --- | --- | --- |
| Title | Kiểm tra bơm tầng hầm | Giữ nguyên | Giữ nguyên | Giữ nguyên |
| Body | Áp suất ổn định | Có rung khi khởi động | Áp suất ổn định | Local |
| Priority | NORMAL | NORMAL | HIGH | Remote |
| Status | OPEN | OPEN | OPEN | OPEN |

Kết quả merged chưa tự nhiên trở thành server revision 9. Repository ghi base bằng remote r8, desired bằng merged và tạo work. Request mới dùng operation ID mới, precondition r8, gửi body cần thay đổi. Chỉ ACK mới cho biết server đã chấp nhận nó.

Trong khoảng chờ request mới, một thiết bị thứ ba có thể sửa note. Precondition vẫn cần giữ; auto merge không loại bỏ concurrency.

### 9.5. Nhánh cùng sửa body

```text
B.body = "Áp suất ổn định"
L.body = "Có rung khi khởi động"
R.body = "Đã thay vòng bi"
```

Cả L và R khác B và khác nhau. Ghi conflict field `body`, giữ đủ ba giá trị, remote revision, local sequence và operation bị từ chối. Không retry OP cũ sau khi người dùng chọn một giá trị khác.

Conflict UI có thể cho chọn “Giữ nội dung của tôi”, “Dùng nội dung mới trên server” hoặc chỉnh một bản kết hợp. Những nút này là quyết định nội dung, không phải bỏ qua authorization hay precondition.

### 9.6. Người dùng chọn local không có nghĩa force overwrite

Nếu người dùng chọn body local tại remote r8, request mới kỳ vọng r8. Nếu server hiện đã ở r9, tiếp tục conflict/reconcile. Không đổi sang API overwrite vô điều kiện chỉ vì người dùng đã bấm một lần.

UI cần nói rõ phiên bản được trình bày đã được lấy lúc nào theo dữ liệu server. Khi resolve mất nhiều thời gian, có thể refresh current snapshot trước submit và yêu cầu xem lại nếu field liên quan đổi.

### 9.7. Conflict resolution có compare-and-swap local

```text
Resolution input:
  conflict_id = C-420
  captured_local_seq = 12
  captured_remote_revision = 8
  chosen_body = nội dung người dùng chọn

Commit condition:
  conflict still OPEN
  current local_seq == captured_local_seq
  conflict remote_revision == captured_remote_revision
```

Nếu một scene khác sửa note thành seq 13 hoặc remote inbox cập nhật conflict, resolution cũ không được ghi đè. Trả kết quả `STALE_RESOLUTION`, tải lại conflict và bảo toàn nội dung người dùng đang soạn để họ đối chiếu.

Khi điều kiện đúng, transaction cập nhật base remote, desired đã chọn, sequence mới, đóng conflict và giải phóng operation bị từ chối thành RESOLVED. Planner tạo request mới nếu desired còn khác base.

### 9.8. Status và invariant chéo field

Giả sử trạng thái DONE yêu cầu body có kết quả kiểm tra. Merge theo field có thể chọn status DONE từ remote và body rỗng từ local. Từng field nhìn riêng có vẻ hợp lệ nhưng toàn bộ note không thỏa domain rule.

Vì vậy merge có hai bước: hợp nhất dữ liệu, rồi validate aggregate. Nếu invariant chéo field fail, tạo conflict nghiệp vụ với lý do cụ thể. Không tự chuyển DONE về OPEN hoặc tự sinh nội dung chỉ để validation pass.

### 9.9. Tập hợp và attachment

Không dùng phép union cho mọi collection. Nếu base có tag A, local xóa A còn remote thêm B, union L∪R có thể làm A sống lại nếu R vẫn chứa A.

Lab mở rộng theo quy tắc membership có tổ tiên: so sánh từng ID với base để xác định add/remove. Với attachment, quyền sở hữu, upload completion và delete retention vẫn là ràng buộc riêng. Hai file cùng tên không có nghĩa là cùng attachment; dùng stable asset ID.

Muốn hỗ trợ nhiều thiết bị thêm/xóa đồng thời trên tập hợp phức tạp, cần định nghĩa remove-wins/add-wins hoặc structure có metadata. Không gọi một phép union là CRDT nếu chưa chứng minh các thuộc tính và semantics cần thiết.

### 9.10. Vì sao không dùng timestamp lớn nhất?

Đồng hồ thiết bị có thể lệch, người dùng có thể đổi giờ và một thiết bị offline có thể gửi muộn. Giá trị `updatedAt` lớn nhất không chứng minh người dùng đã thấy hoặc có quyền ghi đè bản còn lại.

Last-write-wins có thể phù hợp preference ít rủi ro khi product chấp nhận mất một thay đổi. Với báo cáo hiện trường, lab chọn revision + three-way merge + quyết định tường minh. Đây là policy học tập có thể kiểm tra, không phải một thuật toán luôn đúng cho mọi ứng dụng.

## 10. Delete, tombstone và không làm dữ liệu sống lại

### 10.1. Delete là một mutation có version

Xóa offline đặt `deleted_locally=true`, tăng sequence và tạo work. UI ẩn note theo filter nhưng vẫn giữ dữ liệu cần gửi và base. Server delete tạo tombstone có revision mới và change event.

Không hard-delete row cùng pending request ngay khi người dùng bấm Xóa. Nếu ACK bị mất, client sẽ không còn biết key nào phải retry hoặc note đã bị server xóa hay chưa.

### 10.2. Ma trận update/delete

| Local intent | Remote sau base | Policy lab |
| --- | --- | --- |
| Không đổi | Delete | Nhận tombstone, ẩn note |
| Delete | Không đổi | Gửi delete với revision kỳ vọng |
| Delete | Delete | Hội tụ về deleted sau xác nhận thích hợp |
| Edit | Delete | Conflict, không tự hồi sinh note |
| Delete | Edit | Conflict, cần quyết định có xóa bản mới không |

“Khôi phục thành bản sao” tạo ID mới sau hành động người dùng, giữ provenance phù hợp và kiểm quyền. Nó khác với update ID cũ đã deleted. Không cho old outbox tự tạo lại resource sau tombstone.

### 10.3. Tombstone retention và full resync

Nếu server chỉ giữ tombstone 14 ngày mà thiết bị offline 40 ngày, delta cũ có thể không còn đủ để biết note nào đã xóa. Lab yêu cầu server trả `CURSOR_EXPIRED`, không lặng lẽ bắt đầu feed hiện tại như không có gì xảy ra.

Client giữ nguyên desired, active operations và conflicts, tải snapshot server mới vào khu vực reconciliation rồi đối chiếu. Full resync không được xóa sạch database có chỉnh sửa chưa gửi.

Thời hạn tombstone, cursor và operation receipt là ba hợp đồng khác nhau. Chúng có thể liên quan nhưng không được dùng một con số chung mà không giải thích.

## 11. Delta pull và remote inbox

### 11.1. Hợp đồng change feed

Lab định nghĩa feed theo account, append-only trong retention window. Mỗi event có ID duy nhất, note ID, revision và full snapshot/tombstone. Server trả cursor kế tiếp theo một thứ tự ổn định.

```json
{
  "events": [
    {
      "eventId": "EV-9001",
      "noteId": "NOTE-420",
      "revision": 8,
      "snapshot": {
        "title": "Kiểm tra bơm tầng hầm",
        "body": "Áp suất ổn định",
        "priority": "HIGH",
        "status": "OPEN",
        "deleted": false
      }
    }
  ],
  "nextCursor": "opaque-page-token-19",
  "hasMore": false
}
```

Client không parse `19` để suy ra còn 19 bản ghi. Token gắn scope/filter/protocol theo contract. Đổi account hoặc filter có thể cần cursor khác.

### 11.2. Transaction nhận một page

```text
Fetch page using persisted cursor C0
Decode and validate entire page
Begin local transaction
  Upsert each event into remote_inbox by event ID
  Persist next cursor C1
Commit local transaction
Signal reconciler
```

Process chết trước commit: C0 vẫn giữ, page được tải lại và dedup bằng event ID. Process chết sau commit: C1 đã tiến nhưng event nằm trong inbox để xử lý tiếp. Không có cửa sổ cursor tiến mà event chưa tồn tại ở local.

Nếu apply trực tiếp trong cùng transaction thay vì inbox, phải bảo toàn toàn bộ dirty local state và conflict. Inbox hữu ích khi một lane đang IN_FLIGHT hoặc cần chờ người dùng giải quyết.

### 11.3. Reconcile từng event

- Note clean: cập nhật desired/base bằng snapshot remote mới.
- Note dirty chưa có active request: merge base, desired và remote.
- Note có active request: defer event trong inbox.
- Note đang conflict: cập nhật remote branch có version, làm resolution cũ stale.
- Event revision bằng/cũ hơn revision đã biết: không regressing projection.

`applied=true` được ghi cùng transaction áp projection/conflict. Reconciler crash rồi chạy lại phải cho cùng kết quả. Không xóa event trước khi tác động local đã commit.

### 11.4. Nhiều page và snapshot boundary

Server cần quy định dữ liệu mới phát sinh trong lúc paging thuộc lượt hiện tại hay lượt kế tiếp. Lab giả định một high-water mark cho mỗi lượt đọc; cursor tiếp tục tới mốc đó rồi lượt sau nhận event mới.

Nếu API dùng pagination trên bảng theo updatedAt không ổn định, một row đổi giữa các page có thể bị lặp hoặc bị bỏ qua. Client không sửa được bằng cách tăng page number. Contract feed và test server phải bao gồm mutation trong lúc paging.

### 11.5. Push rồi pull hay pull rồi push?

Lab dùng vòng: nhận page vào inbox, reconcile lane đủ điều kiện, plan/dispatch một batch, rồi pull lại khi còn budget. Với lane đang active, inbox đợi outcome; những lane khác không bị chặn.

Không có thứ tự duy nhất loại bỏ mọi conflict. Pull trước giúp biết remote mới hơn, nhưng server vẫn có thể đổi ngay sau pull. Push trước cần xử lý precondition mismatch. Cả hai vẫn cần revision, idempotency và merge.

Vòng chạy có giới hạn số page, số request và thời gian. Khi hết budget, checkpoint đã commit giúp lượt sau tiếp tục; không cố drain toàn bộ backlog trước khi trả quyền cho OS.

## 12. Android: Room, CoroutineWorker và cơ hội chạy nền

### 12.1. Repository và scheduler adapter

Room giữ note, work, outbox, inbox và cursor trong cùng database để transaction có thể bao phủ các thay đổi cần atomicity. Network client không được DAO gọi trực tiếp. Worker sử dụng cùng sync engine với foreground action “Đồng bộ ngay”.

WorkManager hỗ trợ persistent scheduling và constraints; unique work giúp hạn chế lịch bị enqueue trùng. Tên unique work không thay thế dedup ở server hoặc lease ở database. [Android — Task scheduling](https://developer.android.com/develop/background-work/background-tasks/persistent), [Managing work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).

```kotlin
fun signalSync(context: Context, scope: AccountScope) {
    val request = OneTimeWorkRequestBuilder<SyncWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .setInputData(
            workDataOf(
                "account_id" to scope.accountId,
                "session_generation" to scope.generation
            )
        )
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "fieldlog-sync-" + scope.schedulerKey,
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

`scope.schedulerKey` là khóa opaque của lab, tránh đưa email/token vào tên lịch. Input data chỉ là gợi ý scope; worker vẫn validate current session và đọc work thực từ database.

KEEP phù hợp để gộp wake-up, nhưng cần xử lý race lúc worker sắp kết thúc: một work mới commit trong khi job cũ còn RUNNING có thể khiến signal mới bị bỏ qua. Lab bổ sung quét ở foreground/launch, lịch kiểm tra định kỳ theo policy và handshake của worker trước khi kết thúc. Nếu chọn APPEND_OR_REPLACE hoặc cơ chế khác, phải test cả chain cancellation/failure và tránh sinh chuỗi vô hạn.

### 12.2. Worker với budget

```kotlin
class SyncWorker(
    appContext: Context,
    parameters: WorkerParameters,
    private val engine: SyncEngine,
    private val sessions: SessionProvider
) : CoroutineWorker(appContext, parameters) {
    override suspend fun doWork(): Result {
        val scope = sessions.scopeMatching(inputData)
            ?: return Result.success()

        return try {
            when (engine.runPass(scope, PassBudget.mobileDefault())) {
                PassOutcome.COMPLETE -> Result.success()
                PassOutcome.WAITING_FOR_USER -> Result.success()
                PassOutcome.WAITING_FOR_AUTH -> Result.success()
                PassOutcome.TRANSIENT_FAILURE -> Result.retry()
                PassOutcome.BUDGET_EXHAUSTED -> Result.retry()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        }
    }
}
```

Đây là skeleton có dependency injection và các type do project định nghĩa. `Result.success()` chỉ nói lượt worker đã xử lý được trách nhiệm của nó; không tự đặt mọi note thành SYNCED. Conflict hoặc thiếu credential có thể cần người dùng, vì vậy không retry nóng chỉ để đổi job status.

Không nuốt `CancellationException` thành một lỗi mạng rồi tiếp tục loop. Khi dừng, engine kết thúc batch hiện tại theo cancellation semantics, giữ request bất biến và để lease/reconciliation phục hồi phần chưa rõ.

### 12.3. Hai tầng backoff

Outbox biết attempt của từng operation và thời điểm due; WorkManager biết lịch một lần đánh thức. Nếu mỗi tầng tự tăng backoff mà không có policy, một lỗi nhỏ có thể bị trì hoãn lâu ngoài dự kiến.

Lab coi database là nguồn sự thật về `next_attempt_at_ms`. Worker không gửi trước due; scheduler chỉ cung cấp cơ hội chạy. Test adapter phải chứng minh thao tác thủ công không phá `Retry-After`, và một lần retry job không làm mọi operation tăng attempt dù chưa được gửi.

### 12.4. Giới hạn lifecycle

App foreground có thể chạy một lượt sync ngắn để phản hồi nhanh. Khi UI đóng, không giữ Activity trong worker hay để ViewModel là owner duy nhất của queue. Khi process mới mở, engine đọc database để khôi phục request còn active từ owner cũ.

Force-stop và hạn chế pin có thể ảnh hưởng thời điểm background work được chạy. Lab không hứa “đồng bộ ngay sau khi có Wi-Fi” khi app không được OS cấp cơ hội thực thi. UI chỉ trình bày dữ liệu local và trạng thái chờ chính xác.

## 13. iOS: persistent store, actor và BackgroundTasks

### 13.1. Chọn persistence adapter

Core Data, SwiftData hoặc SQLite adapter đều có thể đáp ứng lab nếu bảo đảm transaction note/work và transaction ACK/inbox. Chọn một stack quản lý store, dùng context/actor phù hợp và không chia sẻ managed object tùy tiện qua concurrency boundary.

Một Swift actor serialize lời gọi trong process; nó không thay thế transaction, constraint hoặc lease bền vững. Nếu app extension cùng ghi store, thiết kế coordination riêng hoặc giới hạn extension chỉ ghi command vào đường đã được kiểm soát.

### 13.2. Interface sync engine

```swift
struct SyncScope: Sendable {
    let accountID: String
    let sessionGeneration: Int64
}

struct PassBudget: Sendable {
    let maximumRequests: Int
    let maximumPages: Int
    let softDeadline: ContinuousClock.Instant
}

enum PassOutcome: Sendable {
    case complete
    case waitingForUser
    case waitingForAuth
    case transientFailure
    case budgetExhausted
}

protocol SyncEngine: Sendable {
    func runPass(
        scope: SyncScope,
        budget: PassBudget
    ) async throws -> PassOutcome
}
```

Deadline monotonic phục vụ một process đang chạy. Không serialize `ContinuousClock.Instant` thành deadline dùng sau reboot. Retry time bền vững cần clock policy khác đã mô tả trong phần lease/backoff.

### 13.3. BackgroundTasks là adapter đánh thức

BackgroundTasks cung cấp các loại task và cơ chế đăng ký/schedule work. Chọn loại task theo workload và deployment target, hoàn tất checkpoint trong thời gian được cấp và xử lý expiration. [Apple — Background Tasks](https://developer.apple.com/documentation/backgroundtasks).

```swift
func handleProcessingTask(_ task: BGProcessingTask) {
    let runner = Task {
        do {
            guard let scope = await sessions.currentSyncScope() else {
                return true
            }
            let outcome = try await engine.runPass(
                scope: scope,
                budget: makeBackgroundBudget()
            )
            return outcome != .transientFailure
        } catch is CancellationError {
            return false
        } catch {
            return false
        }
    }

    task.expirationHandler = {
        runner.cancel()
    }

    Task {
        let completed = await runner.value
        task.setTaskCompleted(success: completed)
        await requestNextOpportunityIfNeeded()
    }
}
```

Đoạn này là wiring sketch: `sessions`, `engine` và helper do app cung cấp; cần hoàn thiện isolation/capture theo Swift concurrency mode đang dùng. Đăng ký identifier, cấu hình bundle/capability và submit request thuộc phần integration của app. Chỉ một owner gọi completion cho một BGTask.

`success` của BGTask phản ánh lượt xử lý, không phải trạng thái từng note. Hết thời gian có thể để lại ACK_UNKNOWN và lease cần recover; không biến cancellation thành việc xóa queue.

### 13.4. Foreground fallback bắt buộc

Khi app active, kiểm session rồi quét work, operation chưa rõ và inbox chưa apply. Nút “Thử đồng bộ lại” signal cùng engine. Người dùng không phải chờ một background request được OS lựa chọn mới có thể giải quyết conflict.

Không dùng timer lặp vô hạn hoặc audio/location mode ngoài mục đích sản phẩm để giữ sync sống. Thiết kế offline-first có ý nghĩa chính vì thời điểm chạy mạng có thể bị trì hoãn; local commit không phụ thuộc vào nền được chạy lâu.

### 13.5. File transfer và metadata

Nếu mở rộng upload ảnh, tạo upload operation riêng, có stable upload ID và dependency rõ trước request attach metadata. Network transfer task và note operation không tự nhiên nằm trong cùng transaction.

Sau relaunch, đối chiếu transfer task với durable row; không tạo upload mới chỉ vì Task object trong memory mất. Lab cốt lõi có thể bỏ phần ảnh và nộp trạng thái N/A cho những test attachment được mở rộng, kèm phạm vi đã chọn.

## 14. Session fencing, logout và an toàn dữ liệu

### 14.1. Kịch bản callback sai tài khoản

```text
T0  ACCOUNT-A session generation 5 gửi OP-A1
T1  người dùng logout A
T2  người dùng login ACCOUNT-B generation 6
T3  response OP-A1 quay về
```

Nếu callback chỉ đọc `currentAccountId` ở T3 rồi ghi canonical vào B, dữ liệu bị trộn. Response phải mang correlation tới scope đã chụp khi gửi. Không thay account ID trong request object bằng giá trị session mới.

Lab serialize account transition với local sync commit. Sau T1, worker A dừng claim mới; callback A không được cập nhật UI/projection của active B. Nếu store A được giữ theo policy, receipt có thể được reconcile trong scope A khi được phép, không gán sang B.

### 14.2. Logout không thu hồi request đã gửi

Cancel network task là best effort. Server có thể đã commit trước logout. Không nói “Đã hủy thay đổi trên server” chỉ vì local coroutine đã cancel.

Product cần chọn rõ giữ queue chờ cùng account đăng nhập lại, yêu cầu xử lý trước logout, hoặc xóa local theo chính sách dữ liệu. Nếu xóa local, người dùng cần được biết các thay đổi chưa đồng bộ sẽ mất và request đã gửi có thể vẫn hoàn tất. Lab mặc định giữ dữ liệu trong protected account scope, khóa khỏi UI tài khoản khác.

### 14.3. Refresh credential có điều phối

Hai worker nhận 401 không nên đồng thời refresh token rồi ghi đè credential mới bằng kết quả cũ. Session manager điều phối một refresh cho cùng session generation và cung cấp credential mới cho request tiếp theo.

Operation ID/payload giữ nguyên khi credential đổi nhưng account phải vẫn đúng. Refresh fail đưa request BLOCKED_AUTH; không tăng attempt liên tục khi người dùng chưa đăng nhập. 403 do quyền bị thu hồi cần giải thích nghiệp vụ, không tự retry bằng cách đổi account scope.

### 14.4. Xóa dữ liệu thiết bị và backup

Bảo vệ database và file theo khả năng nền tảng, lưu credential trong secure storage và xác định backup policy. Database restore từ backup có thể chứa queue cũ đã được server xử lý; đây là một tình huống reconciliation, không phải lý do phát lại mọi request bằng key mới.

Nếu bản backup cũ quay lại sau receipt retention, cần kiểm operation status/business identity trước resend. Không thể bảo đảm dedup vô hạn khi hợp đồng server đã hết dữ liệu nhận diện.

## 15. UI trạng thái và quan sát vận hành

### 15.1. State được suy ra từ dữ liệu

| UI label | Điều kiện chính | Hành động phù hợp |
| --- | --- | --- |
| Đang lưu trên thiết bị | Local transaction chưa hoàn tất | Giữ nội dung nhập và báo lỗi nếu fail |
| Đã lưu trên thiết bị, chờ đồng bộ | Có work, chưa gửi hoặc chờ lịch | Có thể tiếp tục sửa |
| Đang đồng bộ | Có active send trong lane | Không khóa editor vô lý |
| Đang xác minh kết quả | ACK_UNKNOWN | Giữ cùng operation identity |
| Cần đăng nhập để đồng bộ | BLOCKED_AUTH | Mở flow cùng account |
| Cần xem lại thay đổi | Conflict mở | Mở màn hình đối chiếu |
| Dữ liệu bị từ chối | Validation/quyền/nghiệp vụ | Hiển thị lý do và đường sửa |
| Đã đồng bộ | Clean theo điều kiện phần ACK | Hiển thị snapshot canonical |

Một chấm màu xanh theo `networkConnected=true` không thể biểu diễn các trạng thái này. Người dùng cần biết nội dung đã an toàn local hay chưa trước khi biết tiến độ mạng.

### 15.2. Conflict screen tối thiểu

Màn hình hiển thị tên note, các field conflict, giá trị local/remote và tùy chọn xem base. Không ép người dùng đọc toàn bộ JSON hoặc operation ID để quyết định nội dung.

- Giữ nội dung đang soạn nếu snapshot conflict được refresh.
- Có hành động xem thay đổi mới trước khi resolve stale version.
- Phân biệt “Dùng bản trên server” với xóa bản local vĩnh viễn theo policy.
- Không tạo request mỗi lần người dùng chuyển tab đối chiếu.
- Accessibility label phải nói rõ cột nào là bản trên thiết bị, cột nào là bản server.

### 15.3. Telemetry theo giao thức

```text
sync_work_committed    note=opaque seq=12
operation_sealed       op=opaque submitted_seq=12
operation_claimed      op=opaque attempt=2
transport_uncertain    op=opaque category=timeout
receipt_reconciled     op=opaque outcome=applied revision=8
conflict_opened        note=opaque fields_count=1
conflict_resolved      note=opaque resolution=manual
pull_page_committed    event_count=25 cursor_hash=opaque
```

Log correlation đủ để đọc trace nhưng không chứa body/title, token, file path cá nhân hoặc toàn bộ response. Ngay cả opaque ID cũng cần retention/access policy phù hợp.

### 15.4. Metrics có ý nghĩa

- Tuổi work chưa hoàn tất, phân theo chờ mạng/auth/conflict và lỗi.
- Tỷ lệ timeout có receipt APPLIED sau reconcile.
- Số duplicate mutation thực sự tạo thêm side effect.
- Số conflict tự merge và conflict cần người dùng.
- Số lần ACK cũ bị fence và số stale resolution.
- Thời gian từ local commit đến canonical ACK khi có cơ hội chạy.
- Inbox backlog và cursor-expired count.

Không đưa thời gian người dùng offline vào một chỉ số latency mà rồi kết luận server chậm. Báo denominator, khoảng đo và nhóm trạng thái để số liệu có thể giải thích được.

## 16. Fake server và fault-injection có kiểm soát

### 16.1. Backend giả phải có state thật

Một fake transport luôn trả 200 không kiểm tra được offline-first. Fake server cần giữ resource revisions, operation receipts, change events và authorization scope. Có thể chạy in-process trong integration test hoặc một service test riêng, nhưng hành vi phải theo contract.

Fault script chỉ định lỗi ở đúng boundary:

```text
BEFORE_SERVER_RECEIVE
AFTER_AUTH_BEFORE_TRANSACTION
AFTER_MUTATION_BEFORE_COMMIT
AFTER_COMMIT_BEFORE_RESPONSE
AFTER_RESPONSE_BEFORE_LOCAL_ACK_COMMIT
AFTER_INBOX_INSERT_BEFORE_CURSOR_COMMIT
AFTER_PAGE_COMMIT_BEFORE_RECONCILE
```

“Drop response” sau commit khác với trả 503 trước khi mutation được áp. Nếu test chỉ dùng một nhãn network error cho mọi điểm, nó bỏ qua tình huống quan trọng nhất: server đã thành công mà client chưa biết.

### 16.2. Trace timeout sau commit

Fixture độc lập, bắt đầu NOTE-420 r7 và local seq 10:

| Bước | Hành động | Server | Local |
| --- | --- | --- | --- |
| 1 | Seal OP-T1 | r7, chưa có receipt | submitted_seq=10 |
| 2 | Gửi lần đầu | Apply một lần, lên r8 | IN_FLIGHT |
| 3 | Drop response sau commit | Receipt OP-T1=APPLIED | ACK_UNKNOWN |
| 4 | Process client dừng | r8 giữ nguyên | Queue trên đĩa còn |
| 5 | Mở lại, retry OP-T1 | Dedup trả receipt cũ | Apply ACK transaction |
| 6 | Đối chiếu | mutation_count=1 | ACKED, clean nếu không có edit mới |

Expected output gồm cùng operation ID và cùng request fingerprint ở hai lần gửi, một server mutation, revision 8 và canonical local đúng. Chỉ đếm request HTTP sẽ thấy 2; điều đó không phải duplicate business mutation.

### 16.3. Trace crash giữa local write

Inject failure sau update desired nhưng trước upsert work trong cùng transaction. Đóng store theo harness và mở lại database trên đĩa.

Expected: cả note lẫn work ở trước transaction hoặc cả hai ở sau commit, không có desired mới mà thiếu work. Một unit test mock DAO không chứng minh atomicity này; cần database integration test với transaction engine thật.

Trường hợp process bị kill thực tế phải có orchestration bên ngoài app và xác minh process mới. Test rollback bằng exception hữu ích nhưng không được gọi đó là bằng chứng mọi kiểu OS termination đã chạy.

### 16.4. Trace conflict tự merge

Bắt đầu NOTE-420 r7; A offline đổi body, B online đổi priority HIGH thành r8. Khi A gửi request kỳ vọng r7, server trả mismatch và current r8.

Expected progression:

```text
OP-A1: CONFLICT -> RESOLVED by deterministic merge
base: remote r8, priority HIGH, old body
 desired: priority HIGH, new local body
OP-A2: new operation ID, expected r8
server after OP-A2: r9, priority HIGH, new local body
```

Dòng `desired` trong trace là projection local, không phải revision server mới. Nếu test thấy OP-A1 được sửa payload rồi gửi lại với key cũ, implementation fail dù kết quả cuối nhìn đúng trong một lần chạy.

### 16.5. Trace ACK và edit cạnh tranh

Dừng transport ngay trước trả ACK. Trong thời gian đó người dùng sửa priority. Cho ACK cũ về, rồi cho planner chạy tiếp.

Assertions cần đọc cả database và UI: priority mới còn nguyên, base là canonical của request cũ, work vẫn tồn tại, OP thứ hai dùng revision mới và nhãn chưa SYNCED trước ACK thứ hai. Kiểm riêng trường hợp server normalize field đã được sửa tiếp để thấy đường rebase conflict.

### 16.6. Clock và randomness

Inject clock để test next-attempt và lease; inject random để kiểm jitter boundary. Không dùng sleep dài rồi hy vọng request chạy đúng lúc. Scheduler device test có thể cần chờ thật, nhưng engine test phải điều khiển được thời gian.

Không ép clock local để mô phỏng “remote mới hơn”. Remote ordering đến từ revision và feed contract. Test clock jump tập trung vào deadline/backoff/lease recovery, không dùng nó để chọn bản ghi thắng.

## 17. Ma trận 40 ca kiểm thử giao thức

Các mã **OFS-01…OFS-40** dưới đây là test design, mặc định **NOT_RUN**. Chỉ đánh PASS sau khi chạy trên implementation cụ thể và lưu observed result. Một test có thể chạy ở nhiều platform; báo rõ mỗi execution thay vì suy ra iOS PASS từ Kotlin unit test.

### 17.1. Local write và queue (OFS-01…OFS-08)

| Mã | Tình huống | Assertion quan trọng |
| --- | --- | --- |
| OFS-01 | Đọc note khi airplane mode | UI lấy local snapshot, không đợi request timeout |
| OFS-02 | Update note và work cùng transaction | Không có desired mới thiếu work sau failure |
| OFS-03 | Local storage full | Không báo “Đã lưu” khi commit fail |
| OFS-04 | Ba edit trước seal | Một request chứa desired cuối, sequence đúng |
| OFS-05 | Edit sau seal | Payload/key cũ không đổi, work mới được giữ |
| OFS-06 | Hai planner cạnh tranh | Constraint chỉ cho một active operation mỗi lane |
| OFS-07 | Create offline rồi relaunch | Cùng note ID và work, không tạo note thứ hai |
| OFS-08 | Create chưa gửi rồi delete | Triệt tiêu chỉ khi chứng minh chưa có request có thể apply |

### 17.2. Gửi, retry và lease (OFS-09…OFS-16)

| Mã | Tình huống | Assertion quan trọng |
| --- | --- | --- |
| OFS-09 | Timeout trước server nhận | Retry cùng request, một mutation cuối |
| OFS-10 | Drop ACK sau server commit | Dedup trả outcome cũ, revision không tăng lần hai |
| OFS-11 | Hai retry đồng thời cùng key | Server unique receipt và mutation_count=1 |
| OFS-12 | Cùng key nhưng đổi payload | Server từ chối fingerprint mismatch |
| OFS-13 | Lease owner chết | Worker mới claim an toàn, operation ID giữ nguyên |
| OFS-14 | Response owner cũ về muộn | Fencing chặn state transition stale |
| OFS-15 | 429 với Retry-After | Không gửi trước due, không xóa queue |
| OFS-16 | Backoff và jitter | Delay trong biên, attempt chỉ tăng khi claim gửi |

### 17.3. ACK, conflict và delete (OFS-17…OFS-24)

| Mã | Tình huống | Assertion quan trọng |
| --- | --- | --- |
| OFS-17 | Edit local khi chờ ACK | ACK cũ không ghi đè edit mới |
| OFS-18 | Canonical normalization cạnh tranh edit | Rebase theo submitted snapshot, conflict khi cần |
| OFS-19 | Hai thiết bị sửa khác field | Auto merge giữ cả hai thay đổi |
| OFS-20 | Hai thiết bị sửa cùng field | Lưu B/L/R và không tự chọn theo timestamp |
| OFS-21 | Resolution UI bị stale | CAS local fail, nội dung soạn được bảo toàn |
| OFS-22 | Server đổi tiếp sau resolve | Request mới dùng precondition và phát hiện mismatch |
| OFS-23 | Local edit gặp remote delete | Không tự hồi sinh cùng ID |
| OFS-24 | Local delete gặp remote edit | Conflict có ngữ cảnh, không xóa bản mới âm thầm |

### 17.4. Pull, cursor và session (OFS-25…OFS-32)

| Mã | Tình huống | Assertion quan trọng |
| --- | --- | --- |
| OFS-25 | Crash trước page transaction commit | Cursor cũ, page tải lại được |
| OFS-26 | Crash sau page commit trước reconcile | Inbox còn event, cursor mới không gây mất dữ liệu |
| OFS-27 | Feed trả event lặp | Event ID dedup, projection không apply hai lần |
| OFS-28 | Delta của request tới trước ACK | Defer active lane, xử lý sau outcome |
| OFS-29 | Cursor expired | Full reconciliation giữ dirty local và outbox |
| OFS-30 | Logout/login B khi request A đang chạy | Callback A không ghi vào scope B |
| OFS-31 | Hai request cùng 401 | Session manager không refresh race |
| OFS-32 | Permission bị thu hồi | 403 có trạng thái rõ, không retry nóng |

### 17.5. Platform và vận hành (OFS-33…OFS-40)

| Mã | Tình huống | Assertion quan trọng |
| --- | --- | --- |
| OFS-33 | Android worker bị stop | Queue/lease phục hồi, cancellation không bị nuốt |
| OFS-34 | Android signal lúc worker kết thúc | Work không bị bỏ quên bởi wake-up race |
| OFS-35 | iOS background task hết thời gian | Checkpoint còn, completion chỉ một owner |
| OFS-36 | App không được chạy nền lâu | Foreground quét lại và tiếp tục được |
| OFS-37 | Backup queue cũ được restore | Reconcile receipt, không cấp key mới để gửi lại mù quáng |
| OFS-38 | Receipt hết retention | Needs reconciliation, không khẳng định dedup vô hạn |
| OFS-39 | Backlog lớn, một note conflict | Lane khác tiến, concurrency và budget được giới hạn |
| OFS-40 | Telemetry và UI state | Không lộ nội dung; false SYNCED bằng 0 trong trace |

### 17.6. Phân tầng test và giới hạn kết luận

Merge function, retry classification và state reducer phù hợp unit test. Transaction note/work, ACK và cursor cần integration test với store thật. Dedup/revision race cần server contract test. Scheduler, expiration và process termination cần platform integration hoặc device test.

Dùng persistent temporary store cho durability test. In-memory database tiện cho query logic nhưng không chứng minh reopen sau process restart. Fake server in-process không chứng minh production transaction isolation nếu backend triển khai bằng engine khác.

Khi test thiết kế nhưng chưa chạy, ghi NOT_RUN. Khi thiếu build/device/backend capability, ghi BLOCKED. Nếu tình huống OS cần thiết không xảy ra trong exploratory attempt, ghi NOT_REPRODUCED. Không dùng N/A để che một platform nằm trong phạm vi đã cam kết.

## 18. Bài tập trước khi xem phần tự đối chiếu

Các bài A–H là nhánh độc lập, không cộng dồn revision hoặc số liệu giữa các nhánh. Với mỗi bài, nộp state trước/sau, transaction boundary, request identity và một assertion có thể chạy.

### 18.1. Bài A — ACK mất

NOTE-A đang r4. OP-A1 gửi thay đổi title dựa trên r4. Server apply lên r5 nhưng client timeout. Người dùng chưa chỉnh thêm. Sau restart client tạo OP-A2 với payload giống OP-A1 và gửi lại.

Hãy chỉ ra lỗi thiết kế, operation nào cần giữ, server phải lookup gì và expected mutation count. Nếu server receipt đã hết retention, kết luận nào cần thay đổi?

### 18.2. Bài B — Hai thay đổi khác field

```text
Base r7:  body = "Ổn định", priority = NORMAL
Local:    body = "Có rung", priority = NORMAL
Remote r8:body = "Ổn định", priority = HIGH
```

Tính merged snapshot, base mới và precondition của request tiếp theo. Merged snapshot đã được coi là SYNCED chưa? Vì sao cần operation ID mới?

### 18.3. Bài C — Cùng field và đồng hồ lệch

```text
Base r3: body = "Chưa kiểm tra"
Local:   body = "Đã đo áp suất", device time = 18:20
Remote r4: body = "Đã thay van", device time = 18:05
```

Thiết bị local thực tế nhanh 30 phút. Thiết kế UI và dữ liệu conflict. Giải thích tại sao ngay cả khi không biết clock lệch, chọn 18:20 vẫn không đáp ứng policy của lab.

### 18.4. Bài D — Edit trong lúc gửi

OP-D1 gửi submitted seq 20, body A, priority NORMAL. Trước ACK, desired seq 21 có body A, priority HIGH. ACK trả r9, body A, priority NORMAL.

Ghi base, desired, work và trạng thái UI sau ACK. Chỉ ra lỗi nếu handler đặt desired bằng canonical rồi xóa work. Sau đó thay giả định: ACK normalize body A thành A*, còn người dùng vừa sửa body B; cần kiểm gì trước auto rebase?

### 18.5. Bài E — Cursor tiến trước dữ liệu

Client đang cursor C10. Page có 50 events và next cursor C11. Code ghi C11 trước, sau đó insert từng event, process chết sau event thứ 17.

Có bao nhiêu event có nguy cơ bị bỏ qua từ page này? Thiết kế lại transaction với inbox và nêu expected state khi crash trước/sau commit.

### 18.6. Bài F — Lease hết hạn

Worker W1 claim OP-F1 với token L1. Request chạy chậm. Lease hết hạn, W2 claim cùng operation với token L2 và nhận ACK. W1 sau đó nhận timeout và muốn chuyển operation RETRY_WAIT.

Hãy viết điều kiện update local và nêu server invariant cần có để hai request không tạo hai mutation. Một mutex trong W1 có giải quyết được tình huống này không?

### 18.7. Bài G — Logout và callback

A gửi một update, sau đó logout và đăng nhập B. Response A quay về khi B đang mở note có cùng note ID string trong database account B.

Chọn composite key, response correlation và session transition cần thiết. Cancel request lúc logout có đủ để bảo đảm server không apply không? UI nên báo điều gì nếu product cho phép bỏ local work khi logout?

### 18.8. Bài H — Conflict không được chặn mọi người

Tài khoản có 1.000 notes cần sync; note đầu tiên trong thứ tự tạo có body conflict. Một queue FIFO toàn cục dừng ở note này và không gửi 999 note còn lại.

Thiết kế scheduling theo lane, giới hạn concurrency và chính sách fairness. Nêu cách đo backlog để phân biệt một conflict lâu chưa resolve với một lỗi dispatcher không tiến.

## 19. Phần tự đối chiếu

### 19.1. Bài A

Retry OP-A1 cùng key và fingerprint. Server trả receipt đã commit, mutation count là 1, revision vẫn r5. OP-A2 làm mất khả năng nhận diện cùng request; precondition có thể chặn write nhưng không thay thế dedup và có thể tạo conflict giả.

Nếu receipt hết retention, cần operation-status/business-identity reconciliation theo contract. Không thể kết luận chắc chắn OP-A1 chưa apply chỉ vì client không có ACK.

### 19.2. Bài B

Merged có body “Có rung”, priority HIGH. Base mới là remote r8: body “Ổn định”, priority HIGH. Desired còn khác base nên tiếp tục pending. Request mới kỳ vọng r8 và có ID mới vì nó dựa trên snapshot/precondition khác request bị từ chối.

Nếu server chấp nhận request tiếp theo và không có thay đổi cạnh tranh, kết quả canonical lên r9 theo fixture revision tăng mỗi mutation của lab.

### 19.3. Bài C

Tạo conflict body với B/L/R và remote r4. UI cho xem hai nội dung, tùy chọn xem base, chọn/chỉnh bản kết hợp. Timestamp chỉ hỗ trợ ngữ cảnh khi có semantics rõ; không chứng minh người sửa sau đã thấy nội dung của bên kia.

### 19.4. Bài D

Base là ACK r9 với priority NORMAL. Desired vẫn priority HIGH, work giữ seq 21 và UI chờ đồng bộ. Planner tạo request priority HIGH kỳ vọng r9. Với body A* và B, dùng merge(S=A,D=B,R=A*) theo policy; hai bên cùng đổi body nên có thể cần conflict thay vì ghi đè B bằng A*.

### 19.5. Bài E

Có **33 event** chưa insert có nguy cơ bị bỏ qua khi lần sau bắt đầu C11. Con số này thuộc riêng fixture Bài E. Transaction đúng lưu toàn bộ 50 events vào inbox và C11 cùng commit; crash trước commit giữ C10, crash sau commit có đủ inbox để reconcile.

### 19.6. Bài F

Update phải match account, operation ID và `lease_token=L1`. Sau W2 claim, điều kiện không khớp nên W1 không được chuyển state. Server dedup bằng cùng operation key và atomic receipt/mutation. Mutex của W1 không bảo vệ W2 hoặc process khác.

### 19.7. Bài G

Dùng `(account_id,note_id)` cho note và `(account_id,operation_id)` cho operation; response gắn captured scope/session generation. Account transition serialize với commit fence. Cancel không thu hồi write đã commit; nếu xóa local work, UI phải giải thích phần chưa sync có thể mất và phần đã gửi có thể vẫn được xử lý.

### 19.8. Bài H

Một active operation mỗi note, các lane khác được chạy song song có giới hạn. Conflict chỉ block lane liên quan. Fair scheduler tránh một note nhiều edit chiếm mọi lượt; theo dõi tuổi work theo reason, throughput lane đủ điều kiện và inbox backlog để nhận diện dispatcher đứng yên.

## 20. Kế hoạch thực hiện và tiêu chí nộp bài

### 20.1. Các mốc triển khai

| Mốc | Kết quả review được | Điều kiện chuyển mốc |
| --- | --- | --- |
| M0 | Contract, state machine và merge policy | Mọi status/error có ý nghĩa rõ |
| M1 | Local note + durable work | Commit/reopen và failure atomicity đạt |
| M2 | Planner + immutable operation | Không đổi payload sau seal, lane constraint đạt |
| M3 | Fake server dedup/revision | Timeout-after-commit và concurrent requests đạt |
| M4 | Dispatcher/lease/retry | Recovery và fencing trace đạt |
| M5 | ACK rebase + conflict UI | Edit mới còn nguyên, stale resolution bị chặn |
| M6 | Pull inbox/cursor | Crash page không mất event |
| M7 | Native adapter + session transitions | Foreground/background và account isolation đạt |
| M8 | Evidence và demo | Báo rõ test đã chạy, giới hạn và lỗi còn lại |

Không cần thêm nhiều entity trước M3. Một note với ba field đủ bộc lộ phần lớn lỗi giao thức; thêm ảnh và nhiều command chỉ có ích sau khi identity/atomicity đã đúng.

### 20.2. Evidence cho một execution

```text
PROJECT: FieldLog Sync
TEST_ID: OFS-xx
PLATFORM / OS / DEVICE:
APP BUILD / STORE ENGINE:
SERVER BUILD / CONTRACT VERSION:
FIXTURE / INITIAL REVISION:
FAULT BOUNDARY:
OPERATION IDs / REQUEST FINGERPRINTS:
LOCAL SEQUENCES BEFORE / AFTER:
SERVER REVISION / MUTATION COUNT:
OUTBOX / WORK / INBOX STATE:
EXPECTED / OBSERVED:
RESULT: PASS / FAIL / NOT_RUN / BLOCKED / NOT_REPRODUCED
EVIDENCE LINKS:
LIMITATION / DEFECT:
```

Lưu trace có correlation và snapshot test đã scrubbed. Screenshot conflict screen hỗ trợ UX review nhưng không chứng minh mutation count hoặc atomic transaction; cần database/server assertions tương ứng.

### 20.3. Rubric

| Tiêu chí | Trọng số | Bằng chứng |
| --- | ---: | --- |
| Local durability và queue | 20% | Transaction, persistent reopen, immutable request |
| Server contract và retry | 25% | Dedup, revision race, timeout-after-commit |
| ACK/rebase/conflict | 25% | Không mất edit mới, B/L/R, CAS resolution |
| Pull/session/platform | 20% | Cursor crash, account fence, native adapter |
| Demo và evidence | 10% | Trace, observed results, giới hạn đúng |

Hard gates: không mất dữ liệu đã báo lưu local, không duplicate business mutation trong hợp đồng dedup, không cross-account write, không cursor tiến làm mất event và không false SYNCED trong các trace bắt buộc. Điểm số không bù được một hard gate thất bại.

## 21. Lỗi thường gặp và cách nhận diện

| Lỗi | Dấu hiệu quan sát | Cách sửa theo dự án |
| --- | --- | --- |
| UI gọi API rồi mới ghi local | Mất mạng làm nút Lưu treo | Local transaction trước, work cùng commit |
| Queue chỉ ở memory | Relaunch hết pending | Persistent work/outbox, quét lại khi mở app |
| Đổi key mỗi lần retry | Server thấy nhiều operation | Cấp key một lần khi seal |
| Đổi payload dưới key cũ | Fingerprint mismatch hoặc dedup sai | Operation bất biến, thay đổi mới thành operation mới |
| Dedup receipt không atomic với write | Crash tạo side effect nhưng không có receipt | Một server transaction cho mutation/receipt |
| Kiểm revision trước dedup retry | Own retry nhận conflict giả | Lookup receipt đã xác thực trước đánh lại precondition |
| Hai server writes cùng đọc revision cũ | Lost update dù có revision field | Conditional update/lock với isolation phù hợp |
| ACK thay toàn bộ desired | Edit khi gửi biến mất | Rebase từ submitted snapshot và current desired |
| Chỉ giữ local/remote | Không biết bên nào đổi field | Giữ base snapshot cho three-way merge |
| Chọn timestamp lớn nhất | Thiết bị clock lệch thắng vô lý | Policy theo revision và field conflict |
| Resolve bỏ precondition | Ghi đè thay đổi thứ ba | Request mới vẫn có revision kỳ vọng |
| Worker cũ ghi timeout sau ACK mới | Operation quay lại retry | Lease token fence khi chuyển state |
| Cursor commit trước event | Restart bỏ qua change | Inbox/page và cursor cùng transaction |
| Pull đè dirty local | Nội dung offline biến mất | Merge/defer theo lane và giữ conflict |
| FIFO toàn account dừng ở conflict đầu | Backlog đủ điều kiện không tiến | Thứ tự theo aggregate, fairness giữa lane |
| Coi job success là mọi note synced | UI xanh dù còn work | Derive trạng thái từ database/domain |
| Logout chỉ đổi biến account hiện tại | Response A ghi vào B | Captured scope, composite key, session fence |
| Xóa tombstone quá sớm | Note deleted sống lại | Retention/full-resync contract rõ |
| Retry ngoài receipt retention như bình thường | Không còn bằng chứng dedup | Operation-status/business reconciliation |
| Log body và credential để debug | Dữ liệu riêng tư nằm trong telemetry | Correlation opaque, error category, count |

Khi gặp lỗi, bắt đầu bằng một trace có một note và một operation. Ghi boundary trước/sau local commit, seal, server commit và ACK commit. Tránh sửa bằng cách thêm một boolean `alreadySent` khi chưa biết boolean đó được persist ở transaction nào và tồn tại qua crash ra sao.

## 22. Demo hoàn chỉnh và hướng mở rộng

Demo đạt yêu cầu chạy theo thứ tự: mở note không mạng, sửa và xác nhận local save, relaunch vẫn có nội dung, cho server apply nhưng làm mất ACK, retry cùng key, rồi tạo hai nhánh khác-field/cùng-field để trình bày auto merge và conflict UI. Cuối cùng đổi account trong lúc request đang bay và chứng minh callback không làm trộn store.

Một demo đáng tin cậy hiển thị cả trải nghiệm người dùng lẫn trace có revision, sequence, mutation count và queue state. Người xem cần phân biệt lần gọi mạng lặp với tác động nghiệp vụ lặp, local commit với server ACK và một conflict được giữ an toàn với một đồng bộ đã hoàn tất.

Sau khi lõi này ổn định, có thể mở rộng upload ảnh có dependency, ưu tiên công việc, batch API, database lớn hoặc một lõi domain chia sẻ giữa Android/iOS. Với giải pháp đa nền tảng, có thể chia sẻ merge policy, serialization và contract tests; persistence transaction, credential và background scheduler vẫn cần adapter được kiểm trên nền tảng thực. Một abstraction chỉ có giá trị khi giữ được invariants ở cả hai phía.

Các snippet, trace, **40 ca OFS** và **8 bài tập A–H** trong tài liệu là thiết kế học tập, chưa phải kết quả chạy trên build hay thiết bị. Trước khi tuyên bố hoàn thành prototype, người học phải hiện thực các helper, chạy test phù hợp, ghi observed result và nêu phần còn BLOCKED. Content QA chuyên môn của bài thuộc bước kiểm tra tiếp theo trong quy trình.

Cơ chế cốt lõi cần giữ là: **commit ý định local cùng work, đóng gói request bất biến, dedup và kiểm revision tại server, apply ACK mà không mất edit mới, rồi merge hoặc yêu cầu quyết định khi hai nhánh không thể tự hợp nhất**. Offline-first đáng tin cậy được chứng minh ở những cửa sổ gián đoạn giữa các bước này.
