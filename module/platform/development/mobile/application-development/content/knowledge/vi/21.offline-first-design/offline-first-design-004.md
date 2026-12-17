# Ghi dữ liệu ngoại tuyến bằng hàng đợi thao tác bền vững

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao **lưu bản nháp cục bộ** khác với **ghi nhận một ý định phải đồng bộ về sau**, và vì sao hàng đợi thao tác bền vững (*durable operation queue*, thường triển khai bằng **transactional outbox**) là thành phần cốt lõi của ứng dụng offline-first.
- Thiết kế bản ghi thao tác với **operation ID, account/tenant, loại thao tác, payload snapshot, revision, trạng thái, số lần thử, thời điểm thử tiếp theo, phụ thuộc và thông tin xác nhận**.
- Định nghĩa bất biến **thay đổi nghiệp vụ và thao tác chờ gửi phải commit nguyên tử** trong cùng kho giao dịch khi có thể.
- Phân biệt **at-most-once attempt, at-least-once delivery attempt, effectively-once business effect** và hiểu vì sao client không thể tự bảo đảm *exactly once* qua mạng.
- Xây dựng **state machine**, claim/lease, retry/backoff, idempotency, xử lý timeout không rõ kết quả, phụ thuộc thứ tự và conflict.
- Tổ chức **Room/SQLite + WorkManager** trên Android và **Core Data/SQLite + BackgroundTasks/background URLSession** trên iOS theo giới hạn vòng đời nền tảng.
- Kiểm thử **process death, mạng chập chờn, gửi trùng, phản hồi đến muộn, đổi tài khoản, migration, đầy ổ đĩa, phụ thuộc ảnh và version conflict** bằng kịch bản kiểm soát được.
- Đánh giá UX, bảo mật dữ liệu, quan sát vận hành và giới hạn của một hệ thống offline-first.

## 1. Đặt vấn đề: “Đã lưu” không có nghĩa “Đã gửi”

Trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**, một ứng dụng kỹ thuật viên Android/iOS có thể cần ghi phiếu kiểm tra thiết bị ngay cả khi đang ở tầng hầm không có sóng. Người dùng nhấn **Lưu phiếu**, thêm ảnh và bấm **Hoàn tất**. Họ có thể rời màn hình, tắt ứng dụng hoặc chuyển mạng trước khi API phản hồi.

Ta xét tình huống xuyên suốt:

~~~text
Tài khoản:         technician-17
Tổ chức:           ORG-A
Phiếu:             EQ-204
Local revision:    7
Ghi chú:           "Đã kiểm tra ổ trục"
Thao tác:          SUBMIT_INSPECTION
Operation ID:      op-8f12
Kết nối:           Offline
~~~

Ứng dụng cần bảo đảm hai lời hứa **khác nhau**:

| Lời hứa | Ý nghĩa chính xác | Bằng chứng |
| --- | --- | --- |
| **Đã lưu trên thiết bị (LocalSaved)** | Dữ liệu đã được commit ở local storage theo hợp đồng lưu trữ | Local repository/database trả receipt sau commit |
| **Đã đồng bộ (Synced)** | Backend đã xác nhận thao tác tương ứng và trạng thái được ghi nhận | Server ACK/đối soát hợp lệ cho operation ID và version |

Các trạng thái trung gian như **Đang chờ mạng**, **Đang gửi**, **Chưa rõ đã nhận hay chưa**, **Cần xác thực lại**, **Xung đột** là hợp lệ. Không được biến mọi trạng thái này thành một Boolean duy nhất **isSaved**.

### 1.1. Ba thiết kế có vẻ giống nhau nhưng khác độ tin cậy

**Cách A — chỉ lưu vào RAM rồi gọi API:**

~~~text
Button click -> ViewModel giữ notes -> gọi POST
App bị hệ điều hành kết thúc -> mất pending intent
~~~

**Cách B — ghi DB trước, gọi API sau nhưng không có outbox:**

~~~text
UPDATE draft -> commit
Process chết trước POST
=> dữ liệu local có, nhưng không có bằng chứng cần gửi
~~~

**Cách C — lưu dữ liệu và outbox trong cùng transaction:**

~~~text
BEGIN TRANSACTION
    UPDATE draft revision=8
    INSERT outbox(operationID=op-8f12, revision=8)
COMMIT
Lên lịch worker (có thể bị trì hoãn)
~~~

Nếu process chết sau commit ở C, thao tác vẫn nằm trong DB. Khi ứng dụng/worker hoạt động lại, hệ thống có thể tìm **công việc còn chờ** mà không phụ thuộc ViewModel cũ.

**Nguyên tắc đầu tiên: ý định nghiệp vụ cần sống qua process death phải trở thành dữ liệu bền vững trước khi người dùng được hứa rằng hệ thống sẽ tiếp tục xử lý nó.**

### 1.2. Hàng đợi bền vững không phải một coroutine queue

Một channel, executor, actor mailbox, coroutine Job hay mảng trong singleton chỉ sống trong **process hiện tại**. Khi OS kết thúc process, chúng biến mất. Một **durable queue** ghi các thông tin đủ để:

- Xác định thao tác nào chưa được xác nhận.
- Gửi lại đúng payload/ID khi ứng dụng khởi động lại.
- Phân biệt lỗi tạm thời với lỗi cần người dùng xử lý.
- Không vô ý thực hiện một thao tác đã hủy hoặc đã được xác nhận.
- Phục hồi quyền xử lý nếu worker bị kill khi đang gửi.

Nó có thể dùng **SQLite/Room, Core Data hoặc một kho giao dịch bền vững thích hợp**, không nhất thiết là một message broker ngoài mạng.

## 2. Ngữ nghĩa cần hiểu trước khi thiết kế queue

### 2.1. Local persistence, queueing và remote acknowledgement

~~~mermaid
flowchart LR
    UI["Người dùng hoàn tất phiếu"] --> TX["Local transaction"]
    TX --> D["Lưu bản nháp revision 8"]
    TX --> Q["Outbox: operation X, Pending"]
    Q --> S["Scheduler/worker có điều kiện"]
    S --> API["Backend API"]
    API --> ACK["Xác nhận operation X"]
    ACK --> FINAL["Transaction local: X Completed"]
    FINAL --> VIEW["UI hiển thị Synced nếu revision còn khớp"]
~~~

Mỗi mũi tên biểu diễn **một điểm có thể lỗi**. Ví dụ, nhận ACK thành công nhưng process chết trước khi ghi **Completed**: khi mở lại, outbox vẫn Pending. Retry đúng operation ID phải an toàn theo **idempotency contract** của backend.

### 2.2. Delivery attempts không phải business effects

| Khái niệm | Có thể bảo đảm ở đâu? | Ý nghĩa |
| --- | --- | --- |
| **At-most-once attempt** | Client quyết định không retry | Có thể mất thao tác khi response không về |
| **At-least-once delivery attempt** | Durable queue + retry có điều kiện | Có thể gửi cùng thao tác nhiều lần |
| **Idempotent business effect** | Backend có operation ID/deduplication + transaction | Nhiều lần nhận cùng thao tác nhưng hiệu ứng nghiệp vụ không nhân đôi |
| **Effectively-once** | Phối hợp client retry, backend idempotency và reconciliation | Mục tiêu thực dụng: một hiệu ứng nghiệp vụ cho một ý định |
| **Exactly-once end-to-end** | Không thể tự kết luận chỉ vì có một hàng đợi client | Cần định nghĩa ngữ nghĩa và mọi thành phần tham gia; mạng có thể mất ACK |

Ví dụ server tạo phiếu rồi response mất: client không thể phân biệt “server chưa nhận” với “server đã commit” chỉ từ timeout. **Không có bảo đảm chính xác một lần chỉ nhờ WorkManager hoặc Room**.

### 2.3. Thao tác đọc và thao tác ghi không cùng chính sách

- Một GET danh sách phiếu có thể được retry/cached ngắn hạn theo ngữ cảnh.
- Một thao tác **tạo phiếu**, **chuyển trạng thái**, **xóa**, **thanh toán** hoặc **gửi ảnh** có tác động lâu dài cần ID, replay safety và quy tắc conflict rõ.
- Một thay đổi UI chưa được người dùng commit có thể được autosave như **bản nháp riêng**, nhưng không mặc định tạo một network operation cho từng ký tự.

**Hàng đợi thao tác là hàng đợi ý định nghiệp vụ**, không phải một bản sao của mọi lần Composable recompose hay mọi HTTP request ngẫu nhiên.

## 3. Các bất biến (invariants) phải được viết trước code

Một offline-first queue đúng cần những quy tắc có thể kiểm thử.

| Mã | Bất biến | Hậu quả nếu vi phạm |
| --- | --- | --- |
| INV-01 | **Local edit và outbox record commit cùng nhau** khi cùng một ý định cần đồng bộ | Phiếu đổi nhưng không có việc gửi, hoặc có việc gửi nhưng bản nháp chưa lưu |
| INV-02 | Mỗi thao tác logic có **operation ID ổn định** qua retry | Tạo dữ liệu trùng khi ACK mất |
| INV-03 | **Payload của operation đã enqueue là bất biến về nghĩa** | Retry cùng key nhưng gửi nội dung khác |
| INV-04 | **Worker không sở hữu trạng thái bằng RAM duy nhất** | Mất việc khi process chết |
| INV-05 | Một claim in-flight có đường **recovery khi worker chết** | Row kẹt vĩnh viễn |
| INV-06 | Chỉ backend ACK hoặc reconciliation hợp lệ mới cho phép **Completed/Synced** | UI báo đồng bộ sai |
| INV-07 | ACK cho revision cũ **không đánh dấu revision mới là Synced** | Che mất bản sửa mới |
| INV-08 | Lỗi terminal và conflict không tạo vòng retry vô hạn | Tốn pin, quota, lưu lượng |
| INV-09 | Hàng đợi có scope **account/tenant** và quyền hợp lệ | Rò phiếu của tổ chức A qua token B |
| INV-10 | Các thao tác có phụ thuộc **không vượt nhau sai thứ tự** | Gửi ảnh của phiếu chưa được tạo hoặc xóa trước khi tạo |
| INV-11 | Một thao tác được coi **đã hủy** phải có ngữ nghĩa cancel rõ | User tưởng server đã rollback khi thật ra đã commit |
| INV-12 | Migration không phá hủy **pending operations** của bản phát hành cũ | Mất dữ liệu sau cập nhật app |

### 3.1. Tách ba loại revision

~~~text
editGeneration:     thứ tự thay đổi raw input trong UI
localRevision:      version bản ghi đã commit trên thiết bị
serverRevision:     version được backend xác nhận
~~~

Một người dùng có thể gõ nhiều lần (editGeneration tăng 20 lần) nhưng chỉ commit một lần (localRevision tăng 1). Backend có thể dùng ETag hoặc version scheme riêng (không nhất thiết bằng localRevision).

**Không suy ra Synced chỉ bằng phép so sánh hai integer không cùng hệ quy chiếu.** Cần mapping của operation, ACK và contract rõ.

## 4. Mô hình bản ghi thao tác bền vững

Một record outbox có thể có những trường sau:

| Field | Kiểu gợi ý | Vai trò |
| --- | --- | --- |
| operation_id | TEXT/UUID | Định danh ổn định của thao tác |
| account_id, tenant_id | TEXT | Scope dữ liệu và credential được phép |
| aggregate_type, aggregate_id | TEXT | Đối tượng nghiệp vụ, ví dụ inspection/EQ-204 |
| operation_type | TEXT enum có version | CREATE, UPDATE, SUBMIT, DELETE, UPLOAD_ATTACHMENT... |
| payload_schema_version | INTEGER | Giải mã được thao tác cũ sau khi app nâng cấp |
| payload_snapshot | JSON/TEXT/BLOB có cấu trúc | Dữ liệu gắn với **đúng lần enqueue** |
| payload_digest | TEXT | Kiểm tra snapshot không bị tráo hoặc mutate sai |
| expected_server_version | TEXT/nullable | Điều kiện xung đột nếu API hỗ trợ |
| local_revision | INTEGER | Bản local mà operation đại diện |
| state | TEXT | Pending, InFlight, RetryScheduled, NeedsAuth... |
| attempt_count | INTEGER | Số lần thực sự khởi tạo attempt |
| next_attempt_at_ms | INTEGER | Không thử trước thời điểm dự kiến |
| lease_owner, lease_until_ms | TEXT/INTEGER | Claim/recovery khi có worker cạnh tranh |
| last_error_class | TEXT/nullable | Thông tin lỗi đã phân loại, không chứa secret |
| created_at_ms, updated_at_ms | INTEGER | Audit/budget/retention |
| dependency_ids hoặc bảng dependency | Nhiều ID | Chỉ xử lý khi prerequisite đạt điều kiện |

**Đây là một schema tham khảo, không phải tất cả trường đều bắt buộc.** Với ứng dụng nhỏ, có thể giảm bớt; với nghiệp vụ phức tạp cần bổ sung payload hash, transaction group, attempt deadline, content URI, yêu cầu auth scope, outcome evidence.

### 4.1. Operation ID khác HTTP request ID

~~~text
Logical operation:  op-8f12
HTTP attempt #1:    req-a1
HTTP attempt #2:    req-a2
HTTP attempt #3:    req-a3
~~~

Ba request attempts có thể cùng dùng **Idempotency-Key=op-8f12**, nhưng mỗi attempt có correlation ID riêng cho logging/tracing. **Không thay operation ID mỗi lần HTTP timeout**.

### 4.2. Snapshot nghĩa là đóng băng nội dung muốn gửi

Giả sử người dùng:

~~~text
T0: commit revision 8, notes="Đã kiểm tra" -> enqueue op-X
T1: tiếp tục sửa revision 9, notes="Cần thay vòng bi" -> enqueue op-Y
T2: worker xử lý op-X
~~~

Worker phải gửi **payload revision 8 của X**, không tự đọc draft mới nhất revision 9 rồi gắn vào key X. Nếu ứng dụng muốn **coalesce** nhiều thay đổi, phải có một hợp đồng compaction được thiết kế riêng, không đơn giản thay payload của operation đã có thể gửi tới server.

### 4.3. Tránh lưu credential trong queue

Không lưu access token, refresh token, mật khẩu hoặc authorization code trong payload snapshot. Worker lấy credential hiện hành từ **session manager** tại thời điểm cần gửi, và phải xác minh token thuộc **đúng account/tenant**. Khi credential hết hạn, hàng đợi chuyển **NeedsAuth** hoặc chờ refresh có giới hạn; không dùng token tài khoản khác.

## 5. Thiết kế state machine cho một operation

Một model phổ biến:

~~~mermaid
stateDiagram-v2
    [*] --> Pending: commit local + enqueue
    Pending --> InFlight: claim lease
    RetryScheduled --> InFlight: đến hạn, claim
    InFlight --> Completed: ACK/đối soát hợp lệ
    InFlight --> RetryScheduled: lỗi tạm thời / timeout
    InFlight --> NeedsAuth: xác thực không còn hợp lệ
    InFlight --> Conflict: version bị từ chối
    InFlight --> NeedsReview: dữ liệu không hợp lệ / lỗi terminal
    InFlight --> UnknownOutcome: backend có thể đã commit
    UnknownOutcome --> RetryScheduled: replay an toàn hoặc lookup
    UnknownOutcome --> NeedsReview: không có phương án đối soát an toàn
    NeedsAuth --> Pending: xác thực đúng account
    Conflict --> Pending: resolution tạo thao tác mới theo chính sách
    Pending --> Cancelled: hủy trước khi gửi
    RetryScheduled --> Cancelled: hủy có điều kiện
    InFlight --> Pending: lease hết hạn, recovery
    Completed --> [*]
    Cancelled --> [*]
~~~

**Sơ đồ minh họa nhóm phase**, không bắt buộc lưu UnknownOutcome như một state độc lập: có hệ thống gộp trạng thái này vào Pending với flag outcome. Nhưng **phải giữ được sự khác biệt giữa “chưa chắc chưa commit” và “chắc chắn bị backend từ chối”** để quyết định retry an toàn.

Trong sơ đồ, nhánh **Conflict → Pending** biểu diễn việc **giải quyết xung đột và tạo một thao tác mới** theo chính sách; không bắt buộc chuyển chính row operation cũ trở lại Pending hoặc tái sử dụng key cũ với payload mới. Thường giữ operation cũ ở Conflict/Resolved theo audit policy và tạo ID mới cho snapshot đã merge.

### 5.1. Các phase có ý nghĩa cụ thể

| Phase | Điều kiện vào | Hành động kế tiếp |
| --- | --- | --- |
| **Pending** | Transaction local vừa enqueue | Chờ scheduler/điều kiện |
| **InFlight** | Một runner claim được operation | Gửi hoặc đối soát |
| **RetryScheduled** | Lỗi có thể phục hồi, có nextAttemptAt | Không gửi trước khi đến hạn |
| **UnknownOutcome** | Response mất sau thời điểm server có thể commit | Lookup/retry **cùng key** theo contract |
| **NeedsAuth** | Không có credential hợp lệ cho scope | Yêu cầu user/refresh an toàn |
| **Conflict** | Server version/ETag không còn khớp | Resolution/merge có kiểm soát |
| **NeedsReview** | Validation, permission, dữ liệu hỏng hoặc lỗi terminal | Cung cấp phương án xử lý |
| **Completed** | Server xác nhận đúng operation/payload/version | Lưu receipt, dọn hàng đợi theo retention |
| **Cancelled** | Policy hủy an toàn | Không gửi nữa, chỉ nếu chưa có side effect không thể thu hồi |

### 5.2. Transition cần là thao tác nguyên tử

Nếu hai workers cùng cố đổi **Pending -> InFlight**, chỉ một bên được claim. Không kiểm tra:

~~~text
if row.state == "PENDING":
    row.state = "IN_FLIGHT"
    save(row)
~~~

trên hai snapshot RAM vì cả hai đều có thể đọc Pending. Dùng **conditional UPDATE** hoặc transaction/compare-and-set:

~~~sql
UPDATE outbox_operations
SET state = 'IN_FLIGHT',
    lease_owner = :runnerId,
    lease_until_ms = :leaseUntilMs
WHERE operation_id = :operationId
  AND state IN ('PENDING', 'RETRY_SCHEDULED')
  AND next_attempt_at_ms <= :nowMs;
~~~

Chỉ runner nhận **affectedRows=1** mới được xử lý. Cần thêm điều kiện scope/dependencies thích hợp; lease hết hạn phải có đường recovery riêng. Không giữ SQLite transaction mở trong khi chờ network.

## 6. Transactional outbox: giải quyết điểm chết giữa hai bước ghi

### 6.1. Bài toán dual-write

Client muốn thực hiện:

~~~text
A. Lưu bản nháp trong SQLite
B. Đưa một việc "gửi bản nháp" vào nơi có thể khôi phục
~~~

Nếu A và B là hai thao tác commit riêng, có thời điểm process chết sau A nhưng trước B. **Transactional outbox** đặt bản ghi nghiệp vụ và bản ghi pending operation **trong cùng một transaction local** để hai thay đổi hoặc cùng tồn tại, hoặc cùng rollback.

~~~mermaid
sequenceDiagram
    actor U as Kỹ thuật viên
    participant V as ViewModel
    participant R as Repository
    participant DB as SQLite
    participant SCH as Scheduler
    U->>V: Lưu và gửi phiếu revision 8
    V->>R: saveAndEnqueue(snapshot, expected=7)
    R->>DB: BEGIN TRANSACTION
    R->>DB: UPDATE draft WHERE revision=7
    R->>DB: INSERT outbox(operationID=X, revision=8)
    R->>DB: COMMIT
    DB-->>R: Commit thành công
    R-->>V: LocalSaved(revision=8, operationID=X)
    V-->>U: Đã lưu trên thiết bị - chờ đồng bộ
    R->>SCH: Yêu cầu thử công việc khi phù hợp
    Note over SCH,DB: App có thể chết ở đây
    SCH->>DB: Khi chạy: đọc lại pending từ DB
~~~

**Thứ tự có chủ đích:** thông báo LocalSaved sau commit; scheduler chỉ là một cơ chế đánh thức. Nếu crash xảy ra giữa commit và enqueue lịch nền, lần khởi chạy/schedule tiếp theo phải có cách quét outbox tồn đọng.

### 6.2. Transaction local không bao trùm server

SQLite có thể rollback thay đổi trong cùng database transaction; nó **không rollback HTTP POST đã gửi**. Không giữ transaction local mở trong lúc gọi mạng:

~~~text
BEGIN;
UPDATE draft;
await POST /inspections;  <-- nguy hiểm: I/O và lock trong transaction
UPDATE status;
COMMIT;
~~~

Thay bằng **hai transaction ngắn**:

1. **Transaction tạo ý định:** ghi domain data + Pending operation.
2. **Transaction áp kết quả:** sau khi backend phản hồi, ghi Completed/ack hoặc nextAttemptAt.

Phần network ở giữa **không nằm trong transaction SQLite**. Vì vậy cần **idempotency/reconciliation** để nối hai phía khi ACK bị mất.

### 6.3. Mỗi hành động nghiệp vụ cần xác định điểm commit

Ví dụ khi người dùng nhấn **Hoàn tất phiếu**, sản phẩm phải quyết định:

- **Local commit là đã chấp nhận ý định gửi**, và UI có thể rời màn hình, nhưng vẫn hiển thị PendingSync.
- Hay nghiệp vụ bắt buộc **server chấp nhận ngay** trước khi có thể coi thao tác hoàn tất, ví dụ một hành động không được phép offline.

Không dùng cùng một nút “Đã xong” mơ hồ cho cả hai nếu hậu quả pháp lý/nghiệp vụ khác nhau. **Offline-first không đồng nghĩa mọi chức năng phải cho phép ghi ngoại tuyến**: các thao tác cần kiểm tra tồn kho/giới hạn quyền thời gian thực có thể phải chặn ở chế độ offline.

## 7. Schema SQLite minh họa

Schema dưới đây tập trung vào **phiếu + outbox**. Ảnh đính kèm được thêm ở phần phụ thuộc thao tác.

~~~sql
CREATE TABLE inspection_drafts (
    id TEXT PRIMARY KEY NOT NULL,
    account_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    local_revision INTEGER NOT NULL DEFAULT 0
        CHECK(local_revision >= 0),
    sync_state TEXT NOT NULL DEFAULT 'LOCAL',
    updated_at_ms INTEGER NOT NULL
);

CREATE INDEX idx_drafts_account_tenant
ON inspection_drafts(account_id, tenant_id, updated_at_ms DESC);

CREATE TABLE outbox_operations (
    operation_id TEXT PRIMARY KEY NOT NULL,
    account_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    draft_id TEXT NOT NULL,
    operation_type TEXT NOT NULL,
    payload_version INTEGER NOT NULL,
    payload_json TEXT NOT NULL,
    payload_digest TEXT NOT NULL,
    local_revision INTEGER NOT NULL,
    expected_server_version TEXT,
    state TEXT NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0
        CHECK(attempt_count >= 0),
    next_attempt_at_ms INTEGER NOT NULL,
    lease_owner TEXT,
    lease_until_ms INTEGER,
    last_failure_class TEXT,
    created_at_ms INTEGER NOT NULL,
    updated_at_ms INTEGER NOT NULL
);

CREATE INDEX idx_outbox_due
ON outbox_operations(
    state, next_attempt_at_ms, account_id, tenant_id
);

CREATE INDEX idx_outbox_aggregate
ON outbox_operations(account_id, tenant_id, draft_id, created_at_ms);
~~~

**Lưu ý về tính toàn vẹn:**

- **PRIMARY KEY(operation_id)** tránh hai bản ghi local có cùng operation ID; backend cũng cần cơ chế chống replay phù hợp.
- **account_id/tenant_id** cần được kiểm tra ở repository, queries và worker, không chỉ ở UI.
- **payload_version** cho phép code sau nâng cấp đọc bản ghi được enqueue bởi app cũ.
- **payload_digest** không mặc nhiên tạo xác thực mật mã; nó phục vụ phát hiện payload không đổi. Nếu cần chống sửa dữ liệu có chủ đích, phải đánh giá threat model và khóa phù hợp.
- Outbox ở schema này **không khai báo cascade foreign key về draft**: việc xóa draft có thể cần gửi tombstone, nên cần retention riêng.
- Có thể đặt CHECK constraint cho danh sách state/type nếu schema cùng migration policy được quản lý.

### 7.1. Claim bằng SQL có điều kiện

~~~sql
UPDATE outbox_operations
SET state = 'IN_FLIGHT',
    attempt_count = attempt_count + 1,
    lease_owner = :runnerId,
    lease_until_ms = :leaseUntilMs,
    updated_at_ms = :nowMs
WHERE operation_id = :operationId
  AND account_id = :accountId
  AND tenant_id = :tenantId
  AND next_attempt_at_ms <= :nowMs
  AND state IN ('PENDING', 'RETRY_SCHEDULED');
~~~

**Affected rows = 1** nghĩa là claim thành công. Nếu bằng 0, có thể operation đã được runner khác xử lý, không đến hạn, sai account hoặc đã Completed. Không lặp một request mới khi claim không thành công.

### 7.2. Cập nhật kết quả chỉ khi lease vẫn thuộc runner

~~~sql
UPDATE outbox_operations
SET state = 'COMPLETED',
    lease_owner = NULL,
    lease_until_ms = NULL,
    updated_at_ms = :nowMs
WHERE operation_id = :operationId
  AND state = 'IN_FLIGHT'
  AND lease_owner = :runnerId;
~~~

Giới hạn của mẫu này: **runnerId phải đại diện cho lần claim duy nhất**, không chỉ tên tiến trình. Khi lease hết hạn rồi một runner khác claim lại, runner cũ không được cập nhật row dựa vào một runnerId tái sử dụng. Có thể thêm **lease_generation/fencing token** tăng nguyên tử trên mỗi claim và dùng cả token đó trong câu UPDATE. Đây là chi tiết quan trọng khi có nhiều worker/process.

### 7.3. Ack revision cũ không được che revision mới

Sau khi operation X (revision 8) được backend xác nhận:

~~~sql
UPDATE inspection_drafts
SET sync_state = 'SYNCED'
WHERE id = :draftId
  AND account_id = :accountId
  AND tenant_id = :tenantId
  AND local_revision = :ackedLocalRevision;
~~~

Nếu người dùng đã sửa thành revision 9, câu UPDATE tác động **0 hàng**, và UI vẫn phải hiển thị PendingSync cho revision 9. **Đánh dấu Completed cho operation X** và **Synced cho bản nháp hiện hành** là hai quyết định khác nhau.

## 8. Android: Entity và DAO cho hàng đợi Room

Để ví dụ dễ áp dụng với nhiều codebase hiện có, phần này minh họa **Room 2.x** với package **androidx.room** và API **withTransaction**. Room 3.x có namespace **androidx.room3** và API transaction/driver khác; **không copy lẫn imports**. Các invariant của outbox không phụ thuộc phiên bản Room.

### 8.1. Entity tối thiểu cho draft và outbox

~~~kotlin
import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(tableName = "inspection_drafts")
data class DraftEntity(
    @PrimaryKey val id: String,
    @ColumnInfo(name = "account_id") val accountId: String,
    @ColumnInfo(name = "tenant_id") val tenantId: String,
    val notes: String,
    @ColumnInfo(name = "local_revision") val localRevision: Long,
    @ColumnInfo(name = "sync_state") val syncState: String,
    @ColumnInfo(name = "updated_at_ms") val updatedAtMs: Long
)

@Entity(
    tableName = "outbox_operations",
    indices = [
        Index(value = ["state", "next_attempt_at_ms"]),
        Index(value = ["account_id", "tenant_id", "draft_id"])
    ]
)
data class OutboxEntity(
    @PrimaryKey @ColumnInfo(name = "operation_id")
    val operationId: String,
    @ColumnInfo(name = "account_id") val accountId: String,
    @ColumnInfo(name = "tenant_id") val tenantId: String,
    @ColumnInfo(name = "draft_id") val draftId: String,
    @ColumnInfo(name = "operation_type") val operationType: String,
    @ColumnInfo(name = "payload_version") val payloadVersion: Int,
    @ColumnInfo(name = "payload_json") val payloadJson: String,
    @ColumnInfo(name = "payload_digest") val payloadDigest: String,
    @ColumnInfo(name = "local_revision") val localRevision: Long,
    @ColumnInfo(name = "expected_server_version")
    val expectedServerVersion: String?,
    val state: String,
    @ColumnInfo(name = "attempt_count") val attemptCount: Int,
    @ColumnInfo(name = "next_attempt_at_ms") val nextAttemptAtMs: Long,
    @ColumnInfo(name = "lease_owner") val leaseOwner: String?,
    @ColumnInfo(name = "lease_until_ms") val leaseUntilMs: Long?,
    @ColumnInfo(name = "last_failure_class") val lastFailureClass: String?,
    @ColumnInfo(name = "created_at_ms") val createdAtMs: Long,
    @ColumnInfo(name = "updated_at_ms") val updatedAtMs: Long
)
~~~

Đây là các **data classes minh họa**, tương ứng với SQL schema tham khảo nhưng chưa khai báo toàn bộ index/constraint SQL thủ công. Nếu dùng Room để generate DB, hãy **dùng schema thực do Room tạo**, đối chiếu indexes và constraints; không vừa chạy script DDL này vừa kỳ vọng annotation sẽ tự coi hai schema tương đương.

### 8.2. DAO: sửa draft có revision và ghi outbox

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface DraftDao {
    @Query(
        "UPDATE inspection_drafts " +
        "SET notes = :notes, " +
        "local_revision = local_revision + 1, " +
        "sync_state = 'PENDING', updated_at_ms = :nowMs " +
        "WHERE id = :id AND account_id = :accountId " +
        "AND tenant_id = :tenantId " +
        "AND local_revision = :expectedRevision"
    )
    suspend fun updateIfCurrent(
        id: String,
        accountId: String,
        tenantId: String,
        expectedRevision: Long,
        notes: String,
        nowMs: Long
    ): Int

    @Query(
        "SELECT * FROM inspection_drafts " +
        "WHERE id = :id AND account_id = :accountId " +
        "AND tenant_id = :tenantId LIMIT 1"
    )
    suspend fun find(
        id: String,
        accountId: String,
        tenantId: String
    ): DraftEntity?
}

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(item: OutboxEntity)

    @Query(
        "SELECT * FROM outbox_operations " +
        "WHERE state IN ('PENDING', 'RETRY_SCHEDULED') " +
        "AND next_attempt_at_ms <= :nowMs " +
        "AND account_id = :accountId AND tenant_id = :tenantId " +
        "ORDER BY next_attempt_at_ms ASC, created_at_ms ASC " +
        "LIMIT :limit"
    )
    suspend fun findDue(
        nowMs: Long,
        accountId: String,
        tenantId: String,
        limit: Int
    ): List<OutboxEntity>

    @Query(
        "UPDATE outbox_operations " +
        "SET state = 'IN_FLIGHT', " +
        "attempt_count = attempt_count + 1, " +
        "lease_owner = :runnerId, " +
        "lease_until_ms = :leaseUntilMs, " +
        "updated_at_ms = :nowMs " +
        "WHERE operation_id = :operationId " +
        "AND account_id = :accountId AND tenant_id = :tenantId " +
        "AND state IN ('PENDING', 'RETRY_SCHEDULED') " +
        "AND next_attempt_at_ms <= :nowMs"
    )
    suspend fun claimIfDue(
        operationId: String,
        accountId: String,
        tenantId: String,
        runnerId: String,
        leaseUntilMs: Long,
        nowMs: Long
    ): Int
}
~~~

Lưu ý:

- **findDue** chỉ đọc candidates; mỗi candidate cần được **claimIfDue** trước khi gửi.
- **runnerId phải độc nhất theo lần xử lý/claim**, không reuse một chuỗi cố định giữa hai worker attempts.
- **Foreign keys, indices và constraints** phải được khai báo/kiểm tra thêm theo schema thật.
- **@Insert(ABORT)** phù hợp khi operation ID trùng là lỗi cần xử lý, tránh thay payload bằng REPLACE.
- Các DAO methods là suspend; hoạt động DB không được làm blocking trên UI thread.

### 8.3. RoomDatabase và version schema

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [DraftEntity::class, OutboxEntity::class],
    version = 1,
    exportSchema = true
)
abstract class FieldInspectionDb : RoomDatabase() {
    abstract fun drafts(): DraftDao
    abstract fun outbox(): OutboxDao
}
~~~

Trong dự án thực, version tăng khi schema thay đổi, migrations phải được kiểm tra từ mọi phiên bản có người dùng. **Không dùng destructive migration với outbox/draft chưa được đồng bộ** chỉ để app mở được.

## 9. Android: repository thực thi ghi và enqueue atomically

### 9.1. Một request ghi có nghĩa bất biến

~~~kotlin
data class SaveDraftCommand(
    val operationId: String,
    val draftId: String,
    val accountId: String,
    val tenantId: String,
    val expectedLocalRevision: Long,
    val newNotes: String
)

sealed interface SaveDraftResult {
    data class LocalSaved(
        val revision: Long,
        val operationId: String
    ) : SaveDraftResult

    data object Conflict : SaveDraftResult
}

data class EncodedPayload(val json: String, val digest: String)

interface DraftPayloadEncoder {
    // Pure, deterministic encoding; không làm network/file I/O.
    fun encode(command: SaveDraftCommand, revision: Long): EncodedPayload
}
~~~

**operationId phải được tạo một lần cho ý định lưu/gửi và tái dùng nếu caller lặp lại cùng ý định do phản hồi UI bị mất.** Nếu đó là lần người dùng sửa mới thật sự, tạo một operation mới với revision mới.

### 9.2. Transaction cập nhật draft và insert outbox

~~~kotlin
import androidx.room.withTransaction

class OfflineDraftRepository(
    private val db: FieldInspectionDb,
    private val encoder: DraftPayloadEncoder
) {
    suspend fun saveAndEnqueue(
        command: SaveDraftCommand,
        nowMs: Long
    ): SaveDraftResult {
        require(command.operationId.isNotBlank())
        require(command.accountId.isNotBlank())
        require(command.tenantId.isNotBlank())
        require(command.expectedLocalRevision >= 0L)

        return db.withTransaction {
            val affected = db.drafts().updateIfCurrent(
                id = command.draftId,
                accountId = command.accountId,
                tenantId = command.tenantId,
                expectedRevision = command.expectedLocalRevision,
                notes = command.newNotes,
                nowMs = nowMs
            )
            if (affected != 1) {
                return@withTransaction SaveDraftResult.Conflict
            }

            val revision = checkNotNull(
                db.drafts().find(
                    command.draftId,
                    command.accountId,
                    command.tenantId
                )
            ).localRevision

            val payload = encoder.encode(command, revision)
            db.outbox().insert(
                OutboxEntity(
                    operationId = command.operationId,
                    accountId = command.accountId,
                    tenantId = command.tenantId,
                    draftId = command.draftId,
                    operationType = "UPSERT_DRAFT",
                    payloadVersion = 1,
                    payloadJson = payload.json,
                    payloadDigest = payload.digest,
                    localRevision = revision,
                    expectedServerVersion = null,
                    state = "PENDING",
                    attemptCount = 0,
                    nextAttemptAtMs = nowMs,
                    leaseOwner = null,
                    leaseUntilMs = null,
                    lastFailureClass = null,
                    createdAtMs = nowMs,
                    updatedAtMs = nowMs
                )
            )
            SaveDraftResult.LocalSaved(revision, command.operationId)
        }
    }
}
~~~

**Vì sao transaction cần thiết?** Nếu INSERT outbox ném exception, Room rollback UPDATE draft trong cùng transaction. Nếu revision đã cũ, affected=0 và không tạo operation sai. Nếu transaction trả **LocalSaved**, hai dòng dữ liệu đã được commit theo hợp đồng DB.

**Lưu ý thực tiễn:** nếu business action là tạo một draft lần đầu chứ không cập nhật, cần đường **INSERT draft + INSERT outbox** riêng. Đây là ví dụ **sửa draft đã có**, không cố xử lý mọi operation bằng cùng một hàm. **Payload encoder phải không có side effect và không chờ network**, vì chạy trong transaction.

### 9.3. Nếu response của saveAndEnqueue bị mất?

UI có thể bị hủy sau commit nhưng trước khi nhận receipt. Nếu nút Save được nhấn lại với **cùng operationId** mà code chỉ chạy UPDATE version cũ thì sẽ trả Conflict; đó không nhất thiết chứng minh lần lưu đầu thất bại. Một lớp **command handler idempotent local** có thể tra operation ID trước khi tạo mới và trả receipt đã commit cho đúng payload/tenant.

Đây là điểm cần thiết kế thêm:

~~~text
Given operationId X:
  nếu X đã tồn tại:
    verify account/tenant/digest/command identity
    trả receipt hiện có (không ghi revision thêm)
  nếu X chưa tồn tại:
    conditional update + insert X trong một transaction
~~~

**Không đơn giản bỏ qua mọi duplicate key error**: cùng ID nhưng payload khác là lỗi hợp đồng, phải được từ chối/điều tra.

## 10. Cấu trúc hệ thống: ViewModel, Room, WorkManager và backend

~~~mermaid
flowchart TB
    UI["Compose Screen"] --> VM["ViewModel: UI state + user events"]
    VM --> REP["Repository / Use case"]
    REP --> DB[("Room / SQLite\nDrafts + Outbox")]
    REP --> SCHED["WorkManager scheduling hint"]
    SCHED --> WORK["CoroutineWorker / Sync coordinator"]
    WORK --> DB
    WORK --> AUTH["Session/credential manager"]
    AUTH --> API["Backend API: idempotency + version"]
    WORK --> API
    API --> WORK
    WORK --> REP
    REP --> VM
    VM --> UI
~~~

### 10.1. Mỗi tầng sở hữu quyết định gì?

| Tầng | Sở hữu | Không nên làm |
| --- | --- | --- |
| **Compose UI** | Hiển thị dữ liệu, gửi event, khả năng retry/cancel theo UI | Ghi DB/network trong body Composable |
| **ViewModel** | Editing buffer, editGeneration, loading/error state | Giữ outbox chỉ trong RAM hoặc hứa Synced khi enqueue |
| **Use case / Repository** | Business validation, local transaction, receipt, tenant scope | Đổi trạng thái server khi chưa có ack |
| **Room/SQLite** | Schema, constraints, atomic writes, durable queue | Gọi network ngay trong transaction |
| **Scheduler/Worker** | Chọn thời điểm thực thi có điều kiện, claim, retry, recovery | Dựa vào Activity sống hoặc bảo đảm chạy đúng giây |
| **Auth/session manager** | Credential/tenant hợp lệ | Đưa token vào outbox hoặc đổi tài khoản tùy ý |
| **Backend** | Idempotency, authorization, version conflict, commit/ack | Mặc định tin client operation ID là bằng chứng quyền |

### 10.2. Không đồng nhất ba đơn vị công việc

Một người dùng nhấn nút **Gửi** có thể tạo:

1. Một **logical operation** có ID X.
2. Nhiều **HTTP attempts** của X theo policy.
3. Một hoặc nhiều **WorkManager invocations** để tiếp tục sau lỗi/process death.

Đếm số HTTP requests không đồng nghĩa số thao tác nghiệp vụ; một WorkManager invocation không nhất thiết chỉ xử lý một operation. Log và test cần phân biệt các định danh này.

## 11. Android WorkManager: đánh thức xử lý, không phải nguồn sự thật

**WorkManager** phù hợp với nhiều công việc cần chạy có điều kiện và tồn tại qua process restart, theo chính sách nền tảng. Tuy nhiên:

- WorkManager **không bảo đảm chạy đúng một thời điểm tuyệt đối** sau enqueue.
- Work có thể bị tạm dừng, retry hoặc chạy lại; code phải **idempotent**.
- Một Worker không tự biết operation nào cần xử lý nếu không truy vấn kho bền vững.
- **Result.success()** chỉ biểu diễn kết quả lần chạy Worker theo contract, **không đồng nghĩa tất cả phiếu đã Synced**.
- OS constraints như **network connected** có ích, nhưng mạng có thể ngắt ngay khi request bắt đầu.
- Không giữ một Activity/Fragment/Compose instance trong Worker.

### 11.1. Lên lịch sau local commit

~~~kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun requestOutboxDrain(context: Context) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<OutboxSyncWorker>()
        .setConstraints(constraints)
        .build()

    WorkManager.getInstance(context.applicationContext)
        .enqueueUniqueWork(
            "outbox-drain",
            ExistingWorkPolicy.KEEP,
            request
        )
}
~~~

**Chú ý tới KEEP và wake-up gap:** nếu một unique work với cùng tên đang chờ hoặc đang chạy, lời gọi KEEP có thể không tạo một lịch mới. Nếu operation được thêm **ngay lúc Worker đã scan xong và chuẩn bị kết thúc**, cần cơ chế đảm bảo **rescan/lên lịch bù** sau đó: ví dụ coordinator kiểm tra còn việc đến hạn ở cuối Worker, kết hợp app-start reconciliation hoặc một lịch định kỳ thích hợp. Không chỉ dựa vào một lời gọi enqueue duy nhất rồi mặc định không bao giờ có khoảng trống lịch.

Với nhiều account/tenant, **unique work name** có thể theo một scope hợp lệ hoặc dùng một worker quản lý nhiều scope theo chính sách. Đừng ghép ID nhạy cảm chưa được kiểm soát vào tên work rồi gửi toàn bộ tên đó lên analytics.

### 11.2. Cấu trúc CoroutineWorker tối giản

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

sealed interface DrainOutcome {
    data object Drained : DrainOutcome
    data object TransientFailure : DrainOutcome
    data object NeedsAccountAction : DrainOutcome
}

interface OutboxCoordinator {
    suspend fun drainDueBatch(): DrainOutcome
}

class OutboxSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val coordinator: OutboxCoordinator
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result =
        when (coordinator.drainDueBatch()) {
            DrainOutcome.Drained -> Result.success()
            DrainOutcome.TransientFailure -> Result.retry()
            DrainOutcome.NeedsAccountAction -> Result.success()
        }
}
~~~

Đây là **khung kiến trúc**, chưa phải một Worker được hệ thống tạo trực tiếp: cần **WorkerFactory/DI** phù hợp để truyền coordinator, vì WorkManager không tự biết cách tạo tham số thứ ba. Trong mẫu trên, **NeedsAccountAction → Result.success()** chỉ an toàn khi **các operation vẫn ở trạng thái NeedsAuth bền vững** và có event/đường lên lịch lại khi người dùng xác thực. Nó **không nói mọi operation đã hoàn thành**.

Với **TransientFailure**, Result.retry() dùng chính sách backoff của WorkManager; coordinator phải xét liệu có cần tôn trọng **Retry-After** của server dài hơn lịch đó không. Nếu chỉ trả retry và để WorkManager chạy sớm hơn 429 Retry-After, ta đang vi phạm lịch của server.

### 11.3. Quy trình drainDueBatch

~~~text
drainDueBatch():
    kiểm tra account/tenant session hiện hành
    đọc các operation đến hạn và không bị chặn bởi dependency
    với từng operation:
        claim bằng conditional UPDATE/transaction
        nếu claim thất bại: bỏ qua
        đọc immutable payload + version
        gửi/đối soát với operation ID không đổi
        lưu ACK, retry date hoặc lỗi terminal bằng transaction ngắn
        tôn trọng cancellation và giới hạn tổng batch
    bảo đảm có đường lên lịch cho những operation còn chờ
    trả outcome của lần chạy Worker
~~~

Không để một row **400/422 terminal** chặn toàn bộ các row khác hợp lệ trong cùng batch. Ngược lại, lỗi **429 rate limit theo tài khoản** có thể yêu cầu trì hoãn tất cả operations thuộc cùng account/API scope, thay vì chỉ row vừa gửi.

### 11.4. WorkManager retry so với retry của HTTP client

Nếu HTTP client tự retry 4 lần, coordinator retry batch 3 lần và WorkManager retry 5 lần:

\[
4 \times 3 \times 5 = 60
\]

Một logical operation có thể tạo **60 attempts** trong kịch bản xấu, chưa tính user bấm thêm. Thiết kế cần chỉ rõ **tầng nào sở hữu retry**, có **budget và deadline chung** khi khả thi, và không retry lỗi terminal.

Một lựa chọn thực dụng:

- HTTP client: **không auto retry write không có hợp đồng**, hoặc retry ngắn với budget rất nhỏ.
- Outbox coordinator: phân loại lỗi, tính **nextAttemptAt**, giữ operation ID và attempt_count.
- WorkManager: điều phối cơ hội chạy theo OS; khi cần retry, tôn trọng lịch server/coordinator và cơ chế backoff nền tảng.

### 11.5. Work bị dừng giữa network request

Khi Worker bị dừng, coroutine có thể nhận cancellation. Nhưng **cancellation của client không chứng minh server đã rollback**. Operation nên giữ khả năng **UnknownOutcome/RetryScheduled**, còn lease phải được phục hồi sau khi thời hạn hợp lệ kết thúc hoặc theo cơ chế recovery.

Nếu backend đã commit, replay với **cùng operation ID** phải dẫn đến **cùng kết quả nghiệp vụ** theo hợp đồng idempotency.

## 12. Claim, lease và recovery khi có nhiều runner

Một hàng đợi bền vững không mặc nhiên chỉ có một consumer: có thể có hai Worker jobs, hai process, hai cửa sổ trên tablet hoặc một lần chạy cũ trả callback sau khi lease đã bị lấy lại.

### 12.1. Vì sao cần lease thay vì chỉ IN_FLIGHT?

~~~text
T0: Worker A claim operation X -> IN_FLIGHT
T1: Worker A bị kill trước khi ghi kết quả
T2: App mở lại
T3: Nếu chỉ chọn WHERE state='PENDING' -> X kẹt mãi
~~~

**Lease** biểu diễn quyền xử lý có thời hạn. Khi lease hết hạn hoặc worker cũ được xác nhận đã mất quyền, một runner mới có thể **claim lại có điều kiện**.

### 12.2. Một lần claim cần có identity riêng

~~~text
operationID   = X
leaseOwner    = attempt-51
leaseVersion  = 3
leaseUntil    = 10:02:00
~~~

Nếu Worker B nhận claim mới:

~~~text
leaseOwner    = attempt-52
leaseVersion  = 4
~~~

Khi Worker A bất ngờ nhận kết quả sau timeout, nó **không được ghi Completed** bằng leaseVersion 3 lên row đang thuộc Worker B. Đây gọi là **fencing** ở tầng local.

Tuy nhiên, local fencing **không ngăn hai network requests đã được gửi**: backend vẫn cần idempotency.

### 12.3. Không chờ network bên trong transaction claim

~~~text
Transaction 1:
  candidate đủ điều kiện?
  UPDATE state, lease owner/version, attempt count
  COMMIT

Network:
  POST/lookup dùng đúng operation ID và snapshot

Transaction 2:
  validate operation/lease owner/version
  ghi ACK hoặc retry status
  COMMIT
~~~

Giữ transaction 1 mở trong suốt POST sẽ gây contention và không thể bao trùm server atomicity.

### 12.4. Lease duration phải ăn khớp với request timeout

Nếu một request có thể kéo dài 60 giây nhưng lease chỉ 5 giây, Worker B có thể claim sớm trong lúc Worker A vẫn gửi. Cần:

- Có **per-attempt timeout**.
- Chọn lease dài hợp lý hoặc dùng **heartbeat/extend lease** có điều kiện.
- Có **fencing token** để ngăn A ghi local state sau khi mất quyền.
- Chịu được overlap bằng backend idempotency.
- Dọn state kẹt sau crash/restart.

Không tự hứa sẽ không bao giờ có hai attempts gửi cùng lúc chỉ nhờ local lease.

### 12.5. Thời gian wall-clock và monotonic clock

- **Elapsed time của một attempt** nên dùng monotonic clock khi có thể.
- **nextAttemptAt bền vững qua process restart** thường cần một mốc lịch được lưu, nhưng wall clock của thiết bị có thể bị chỉnh.
- **Lease persisted** cần quy tắc khi đồng hồ tiến/lùi bất thường hoặc reboot.

Thiết kế production có thể lưu **wall-clock timestamp + boot/session marker + thời lượng policy**, giới hạn độ lệch bất thường và thực hiện reconciliation tại startup. Không xem epoch milliseconds trên thiết bị người dùng là một đồng hồ phân tán tin cậy tuyệt đối.

### 12.6. Claim nhiều row cần công bằng

Nếu luôn chọn operation sớm nhất nhưng nó liên tục retry 503, có thể làm các row sau bị đói (*starvation*). Một policy thực tế có thể:

- Chọn theo **nextAttemptAt**.
- Giới hạn attempts/batch và thời lượng xử lý.
- Bỏ qua row **NeedsAuth/Conflict/NeedsReview**.
- Xử lý những aggregate độc lập song song trong giới hạn.
- Giữ thứ tự cho thao tác cùng một aggregate khi cần.
- Có ưu tiên có kiểm soát và fairness giữa tenant/tài khoản.

## 13. Backend idempotency: nền tảng để retry không tạo thao tác trùng

### 13.1. Một request có identity bền vững

~~~http
POST /v1/inspections HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>
Idempotency-Key: op-8f12

{"draftId":"EQ-204","clientRevision":8,"notes":"Đã kiểm tra"}
~~~

Header **Idempotency-Key** chỉ có tác dụng khi backend hỗ trợ đúng contract. Một server có thể dùng field khác hoặc endpoint nhận operation ID trong body; **không có tiêu chuẩn rằng bất kỳ API nào cũng tự chống replay khi thấy header này**.

### 13.2. Server phải ràng buộc key với scope và payload

Một thiết kế server hợp lý:

| Khi server nhận | Cách xử lý theo contract |
| --- | --- |
| **Key X mới, payload P** | Xác thực user/tenant, validate P, commit nghiệp vụ và receipt theo transaction |
| **Key X cũ, payload P không đổi** | Trả lại receipt/kết quả đã lưu hoặc trạng thái đang xử lý |
| **Key X cũ, payload Q khác** | Từ chối key reuse sai, không coi là thao tác mới |
| **Key X không thuộc tenant của token** | Từ chối authorization; không truy vấn lộ receipt của tenant khác |
| **Key X chưa có nhưng request sai quyền** | Không tạo dữ liệu nghiệp vụ; báo lỗi phù hợp |

Backend cần xác định **TTL của idempotency keys**: nếu client có thể retry sau 30 ngày nhưng backend quên key sau 24 giờ, việc replay có thể tạo bản ghi thứ hai. Cần retention tương ứng hoặc API **lookup/reconciliation** theo operation ID và payload identity.

### 13.3. Ghi idempotency receipt cùng business effect

Ở backend:

~~~text
BEGIN DATABASE TRANSACTION
  verify tenant/account/business conditions
  claim unique key X với payload digest P
  create/update business record
  store result/receipt for X
COMMIT
~~~

Nếu server ghi business record trước rồi crash trước khi ghi deduplication key, replay sau này vẫn có thể tạo trùng. **Dedupe và effect phải cùng atomic boundary khi backend có thể làm được**, hoặc cần một saga/compensation contract phù hợp nếu side effect vượt khỏi một DB.

### 13.4. Client cần phân biệt ACK với “HTTP request kết thúc”

Không phải mọi HTTP 2xx đều đồng nghĩa business đã hoàn thành:

- **202 Accepted** có thể chỉ có nghĩa backend đã đưa vào queue của nó; cần polling/notification/lookup để biết kết quả cuối.
- **200/201** có thể là business receipt đầy đủ nếu API định nghĩa như vậy.
- **204** có thể là thành công nếu contract rõ, nhưng không cung cấp body version.
- Một số API có **operation status endpoint**, cần đọc trạng thái accepted/processing/succeeded/failed.

Vì thế, adapter API phải chuyển **HTTP result → domain acknowledgment** đúng hợp đồng, không đơn giản “status < 300 → mark Synced” cho mọi endpoint.

### 13.5. Timeout sau commit: UnknownOutcome

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant S as Backend
    participant DB as Server DB
    participant L as Local Outbox
    W->>S: POST key=X payload=P
    S->>DB: Commit business effect + receipt X
    DB-->>S: OK
    Note over S,W: Response bị mất
    W--xS: Read timeout
    W->>L: Mark UnknownOutcome/RetryScheduled(X)
    Note over W,L: Có thể process death
    W->>S: Lookup X hoặc retry X/P
    S->>DB: Lookup receipt X
    DB-->>S: Same committed result
    S-->>W: ACK(X, serverRevision=12)
    W->>L: Completed(X), lưu ack/version
~~~

**Không sinh operation Y sau timeout** nếu Y thực chất là replay của X. Nếu backend **không có idempotency/reconciliation**, client không thể bảo đảm an toàn cho việc tự động retry một thao tác không idempotent; cần thiết kế API hoặc quy trình xử lý thủ công.

## 14. Retry, backoff, rate limit và retry budget

Mục đích của retry là phục hồi khi nguyên nhân tạm thời biến mất, không phải gây tải liên tục lên backend.

### 14.1. Phân loại lỗi theo hợp đồng

| Lỗi | Chính sách điển hình | Điểm cần chú ý |
| --- | --- | --- |
| **Mất kết nối/offline** | Giữ Pending, chờ điều kiện mạng | Không spin/poll liên tục |
| **Connection/read timeout** | UnknownOutcome khi write có thể đã commit | Chỉ retry nếu replay safe |
| **HTTP 408, 502, 503, 504** | Có thể retry với budget/jitter | Server có thể đã commit write |
| **HTTP 429** | Tôn trọng Retry-After/quota | Có thể áp dụng quota theo account |
| **HTTP 500** | Chỉ retry nếu contract/telemetry hỗ trợ | Không mặc định mọi 500 là lỗi tạm |
| **HTTP 400, 422** | NeedsReview/validation | Không lặp payload sai nguyên trạng |
| **HTTP 401** | NeedsAuth, refresh có giới hạn nếu hỗ trợ | Không refresh token liên tục |
| **HTTP 403** | NeedsReview/AccessDenied | Quyền không tự đến bằng cách chờ |
| **HTTP 409, 412** | Conflict/version resolution | Không retry mù |
| **TLS certificate invalid** | Terminal/security issue | Không bỏ xác thực TLS |
| **Cancellation** | Dừng attempt theo lifecycle | Không đồng nghĩa server rollback |

### 14.2. Exponential backoff với jitter

Với base \(B\), cap \(C\), lần thất bại thứ \(k\), delay danh nghĩa:

\[
D_k=\min(C,B\cdot 2^{k-1}).
\]

**Full jitter** lấy ngẫu nhiên \(J_k\) trong khoảng từ 0 đến \(D_k\). Ví dụ \(B=500\) ms, \(C=8000\) ms, một chuỗi các upper bounds:

| Thất bại thứ | Upper bound | Một delay jitter minh họa |
| --- | ---: | ---: |
| 1 | 500 ms | 175 ms |
| 2 | 1.000 ms | 710 ms |
| 3 | 2.000 ms | 1.440 ms |
| 4 | 4.000 ms | 2.600 ms |
| 5 | 8.000 ms | 6.900 ms |

Jitter giúp hàng nghìn thiết bị không thử lại cùng lúc. Cần tránh overflow khi tăng delay và cho phép inject fake random trong test.

### 14.3. Retry-After và deadline

Nếu backend trả:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
~~~

giá trị **120 là giây**. Một thiết bị có max backoff 8 giây **không được cắt Retry-After về 8 giây rồi gửi sớm**. Có thể lưu **nextAttemptAt** tương ứng, và để scheduler thử sau khi có cơ hội; nếu ứng dụng bị kill, thời gian chờ vẫn nằm trong DB.

Với một header HTTP-date, client phải parse ngày theo cú pháp HTTP, không theo locale UI. Khi server yêu cầu thời gian vượt budget foreground, dừng/chuyển việc sang lịch nền thay vì giữ spinner nhiều phút.

### 14.4. Ba ngân sách khác nhau

1. **Per-attempt timeout:** không để một request chờ vô hạn.
2. **Foreground retry budget:** không giữ người dùng ở màn hình đang quay vô hạn.
3. **Durable operation policy:** có thể chờ lâu hơn nhiều (phút/giờ/ngày) nhưng cần TTL/retention, attempts và trạng thái NeedsReview nếu không thể hoàn thành.

Không chỉ đặt **maxAttempts=5** mà thiếu deadline: nếu mỗi attempt timeout 30 giây, trải nghiệm foreground có thể kéo dài quá lâu.

### 14.5. Những lỗi phải dừng tự động

- Validation không hợp lệ không tự phục hồi nếu payload vẫn như cũ.
- Version conflict cần merge/refetch và người dùng hoặc policy quyết định.
- Credential thiếu/thu hồi cần reauthentication.
- Payload schema cũ không được decoder hiểu cần migration/review.
- Ảnh bị mất hoặc không đọc được không thể được giải quyết bằng gửi lại cùng path trống.
- Server báo operation không còn hợp lệ theo policy cần xử lý nghiệp vụ.

**Đưa những lỗi này vào NeedsReview/NeedsAuth/Conflict**, không giữ Pending vô hạn để Worker bị đánh thức rồi thất bại mãi.

## 15. Thứ tự thao tác và dependency graph

Trong ứng dụng thực, không phải mọi operation đều độc lập.

Ví dụ:

~~~text
X = CREATE_INSPECTION EQ-204
Y = UPLOAD_PHOTO IMG-91, phụ thuộc X
Z = ATTACH_PHOTO IMG-91 vào EQ-204, phụ thuộc Y
W = SUBMIT_INSPECTION EQ-204, phụ thuộc Z
~~~

### 15.1. Biểu diễn DAG thay vì FIFO toàn cục

~~~mermaid
flowchart LR
    X["X Create inspection"] --> Y["Y Upload photo"]
    Y --> Z["Z Attach metadata"]
    Z --> W["W Submit inspection"]
    A["A Update EQ-205"] --> B["B Submit EQ-205"]
~~~

Các thao tác của **EQ-205** có thể xử lý song song với chuỗi của **EQ-204** nếu chính sách concurrency cho phép; không cần một FIFO toàn cục làm phiếu A kẹt chặn tất cả phiếu B.

### 15.2. Một operation chỉ ready khi dependency hợp lệ

Không đủ để chọn:

~~~sql
WHERE state = 'PENDING' AND next_attempt_at_ms <= :nowMs
~~~

Nếu operation có prerequisites, coordinator cần xét **dependency completion** và server identity cần thiết trước khi claim. Tùy thiết kế, dùng bảng **outbox_dependencies(operation_id, depends_on_id)** và truy vấn kiểm tra mọi dependency đã Completed, hoặc theo dõi **aggregate sequence** cho các thao tác cùng phiếu.

### 15.3. Các trường hợp phải suy nghĩ

| Tình huống | Chính sách hợp lý |
| --- | --- |
| CREATE chưa xong, UPLOAD chờ | Không gửi trước khi ID/endpoint cần thiết sẵn sàng |
| UPLOAD thất bại tạm thời | Retry UPLOAD; giữ ATTACH/SUBMIT chưa ready |
| UPLOAD bị lỗi terminal do file mất | Chặn dependent ops/NeedsReview, không quay vòng |
| Người dùng xóa draft trước khi CREATE lên server | Có thể cancel hoặc compact thao tác chưa gửi theo contract |
| CREATE đã gửi nhưng ACK mất | Đối soát CREATE trước khi thực thi DELETE/ATTACH |
| Hai phiếu khác nhau | Có thể cho chạy đồng thời trong giới hạn network/quota |

### 15.4. Phát hiện vòng phụ thuộc

Nếu X phụ thuộc Y và Y phụ thuộc X, cả hai sẽ chờ mãi. Khi enqueue, cần kiểm tra cấu trúc DAG hoặc dùng một sequence model không thể tạo cycle. Khi migration thêm dependency mới, phải kiểm tra những operation cũ vẫn có đường hoàn thành hoặc xử lý terminal.

### 15.5. Thứ tự và server version

Nếu cùng phiếu:

~~~text
op-X: UPDATE revision 8
op-Y: UPDATE revision 9
~~~

Server có thể yêu cầu **X hoàn tất trước Y**. Nếu server hỗ trợ last-write-wins hoặc version token khác, policy có thể khác, nhưng phải được viết rõ. **Không lấy thứ tự enqueue wall-clock làm đồng bộ tuyệt đối** khi nhiều nguồn có thể chèn operations cùng lúc; dùng per-aggregate sequence/revision và transaction.

## 16. Coalescing, compaction và hủy thao tác

Nếu người dùng sửa ghi chú 20 lần trong 10 giây, app không nhất thiết phải tạo 20 HTTP requests. Nhưng **gộp thao tác** không được làm hỏng tính idempotent hay audit.

### 16.1. Phân biệt autosave local và enqueue network

Một thiết kế:

~~~text
Input event -> UI Dirty
Debounce -> Local draft commit (revision tăng)
User nhấn Hoàn tất -> enqueue SUBMIT một snapshot đã commit
Worker -> gửi khi có mạng
~~~

Trong mô hình khác, mỗi edit đã được commit có thể tạo một **UPSERT_DRAFT**. Khi đó có thể cần compaction để giảm backlog, nhưng phải thiết kế rule riêng theo operation state.

### 16.2. Chỉ compact khi biết thao tác chưa đến server

Giả sử:

~~~text
op-X: Pending, payload revision 8
op-Y: Pending, payload revision 9
~~~

Nếu **chắc chắn X chưa được claim/sent**, server chỉ cần trạng thái cuối, và cả X/Y đều là **idempotent upsert** theo contract, có thể trong một transaction:

1. Hủy/bỏ X và Y theo retention/audit policy.
2. Tạo **op-Z** đại diện cho snapshot revision 9.
3. Di chuyển dependency phù hợp.
4. Giữ mapping local generation/revision và cập nhật UI.

Nhưng nếu X đang **InFlight, UnknownOutcome hoặc từng được gửi**, **không được tùy tiện thay payload của X**. Backend có thể đã commit X; cần đợi/đối soát trước khi áp thao tác mới.

### 16.3. Không compact mọi loại operation

| Loại thao tác | Có thể gộp không? | Lý do |
| --- | --- | --- |
| Đổi nội dung ghi chú trước khi gửi | Có thể, nếu backend cho phép state replacement và chưa gửi | Thường chỉ cần trạng thái cuối |
| Tăng bộ đếm lượt sử dụng (+1 hai lần) | Không mặc định | Hai event mang nghĩa cộng dồn |
| Thanh toán hai hóa đơn | Không | Mỗi giao dịch độc lập |
| Upload ảnh A và ảnh B | Không tùy tiện | Hai asset khác nhau |
| Chuyển trạng thái Approved rồi Rejected | Có thể không được | Quy trình/audit cần lịch sử |
| Tạo rồi xóa một phiếu chưa từng gửi | Có thể theo policy | Nhưng phải chứng minh CREATE chưa gửi |

**Coalescing là phép biến đổi nghiệp vụ**, không chỉ tối ưu kỹ thuật xóa các row cũ.

### 16.4. Hủy trước và sau khi gửi là hai hành vi khác

- **Pending, chưa bao giờ claim/sent:** có thể mark Cancelled theo contract và cleanup dependencies.
- **InFlight:** yêu cầu cancel coroutine chỉ làm client ngừng chờ; server có thể vẫn commit.
- **Completed:** muốn đảo ngược hiệu ứng cần một **compensating operation/undo API**, không xóa row Completed rồi coi như server rollback.
- **UnknownOutcome:** trước khi hủy/đảo ngược cần **đối soát** để biết trạng thái thật.

UI nên có nhãn/giải thích khác nhau cho **“Ngừng gửi”**, **“Xóa bản nháp cục bộ”**, **“Thu hồi phiếu đã gửi”** nếu đó là những nghiệp vụ khác nhau.

## 17. Conflict: xử lý khi server không chấp nhận trạng thái cũ

### 17.1. Có hai loại xung đột khác nhau

**Local conflict:** hai màn hình hoặc hai tác vụ cùng muốn cập nhật revision 7; một commit thành revision 8, bên còn lại phải xử lý **affectedRows=0** trong conditional UPDATE.

**Remote conflict:** client gửi phiên bản cũ trong lúc server đã được thiết bị khác cập nhật. Backend trả **409 Conflict**, **412 Precondition Failed** hoặc mã nghiệp vụ tương ứng.

Hai loại có điểm chung là **không nên overwrite mù**, nhưng khác owner: SQLite local transaction với local conflict; backend version/ETag và luật merge với remote conflict.

### 17.2. Ba chiến lược xung đột

| Chiến lược | Khi có thể phù hợp | Điều kiện |
| --- | --- | --- |
| **Server wins** | Dữ liệu authoritative phải theo server | Giữ bản local khác biệt để user xem, không xóa không hỏi khi quan trọng |
| **Client wins** | Server cho override có quyền, business cho phép | Phải có API/hợp đồng và audit, không bypass server authorization |
| **Merge theo field/domain** | Các trường độc lập, có quy tắc | Phải kiểm tra revision mới, conflict lặp, dữ liệu ảnh/quyền |
| **Manual resolution** | Dữ liệu nhạy cảm, hai sửa đổi mâu thuẫn | UI hiển thị hai phiên bản, người dùng quyết định |

**Last-write-wins theo timestamp thiết bị** dễ sai khi đồng hồ lệch và làm mất chỉnh sửa; chỉ dùng nếu đây thật sự là lựa chọn nghiệp vụ có thể chấp nhận.

### 17.3. Ví dụ conflict của phiếu EQ-204

~~~text
Server revision:    S12
Local draft:        revision 8, notes="Đã thay vòng bi"
Remote device khác: cập nhật server thành S13
Outbox X:           expectedServerVersion=S12
~~~

Backend trả **412** khi X gửi. Worker nên:

1. Mark X là **Conflict** và lưu metadata lỗi an toàn.
2. Tải/đối soát **server version S13** khi có quyền/mạng.
3. So sánh fields local/remote theo policy.
4. Nếu merge thành snapshot mới, tạo **operation mới Y** dựa trên S13, revision local mới thích hợp.
5. Chỉ Completed/Synced sau ACK của operation được chấp nhận.

Không tự retry X với cùng expectedServerVersion=S12 cứ sau 2 giây; server sẽ tiếp tục từ chối.

### 17.4. Phân loại conflict với trạng thái đã gửi

Nếu backend đã ghi X rồi phản hồi lỗi do một bước phụ, client có thể thấy timeout/500 chứ không phải 412. Vì vậy cần phân biệt:

- **ConfirmedConflict:** server khẳng định precondition không đạt.
- **UnknownOutcome:** không thể biết server đã ghi chưa.

Chỉ trường hợp đầu mới nên chuyển sang merge ngay; trường hợp thứ hai ưu tiên **đối soát operation X** để tránh tạo snapshot mới trên cơ sở sai.

### 17.5. CRDT không phải yêu cầu mặc định của offline-first

**CRDT** hoặc event sourcing có thể giải quyết một số mô hình cộng tác nhiều thiết bị, nhưng tăng phức tạp về semantics, lưu trữ và backend. Nhiều ứng dụng nghiệp vụ chỉ cần **per-record version, immutable operations, server conflict responses và UI resolution**. Chọn cơ chế theo nhu cầu đồng thời thực, không mặc định “offline-first = CRDT”.

## 18. Ảnh/tệp đính kèm: tách metadata bền vững và dữ liệu nhị phân

Một phiếu có thể có ảnh 20 MB. Đưa toàn bộ ảnh vào payload JSON của queue thường không phù hợp. Thay vào đó:

~~~text
Outbox operation UPLOAD_ATTACHMENT:
  operationID:          photo-op-91
  draftID:              EQ-204
  attachmentID:         IMG-91
  fileReference:        app-managed-relative-path
  contentSHA256:        ...
  contentLengthBytes:   20971520
  uploadSessionID:      nullable
  retryState:           Pending
~~~

**Queue ghi đường dẫn hoặc ID tham chiếu đủ bền vững**, không chỉ một URI tạm có thể hết quyền truy cập sau khi process chết.

### 18.1. Điểm commit đối với ảnh

Một trình tự minh họa:

~~~mermaid
flowchart TD
    PICK["Người dùng chụp/chọn ảnh"] --> TMP["Ghi tệp tạm trong vùng app có quyền"]
    TMP --> CHECK{"File hoàn chỉnh, checksum/size hợp lệ?"}
    CHECK -->|Không| FAIL["Không báo Saved; cleanup"]
    CHECK -->|Có| FINAL["Chuyển sang file được quản lý"]
    FINAL --> LOCAL["DB transaction: attachment metadata + outbox"]
    LOCAL --> OK{"DB commit?"}
    OK -->|Không| CLEAN["Cleanup file mồ côi sau recovery"]
    OK -->|Có| SAVED["LocalSaved + PendingUpload"]
    SAVED --> WORK["Scheduler upload khi điều kiện phù hợp"]
    WORK --> ACK["Backend xác nhận upload/finalize"]
~~~

**SQLite transaction không bao trùm filesystem.** Cần chiến lược tệp tạm, kiểm tra checksum, cleanup mồ côi và đối soát sau crash.

### 18.2. Android và quyền truy cập tệp

Ảnh từ **Photo Picker/Storage Access Framework** có URI và quyền truy cập theo hợp đồng API. Nếu worker phải đọc ảnh sau process death hoặc khi user đã rời màn hình, cần **sao chép vào app-managed storage** hoặc dùng persistent URI permission **khi loại URI/API hỗ trợ**. Không giả định mọi URI từ picker có thể persist permission.

Nếu URI đã hết quyền, worker không nên retry network vô hạn; chuyển **NeedsReview** hoặc yêu cầu người dùng chọn lại ảnh.

### 18.3. Resumable upload không phải tự gửi lại toàn tệp

Khi có API hỗ trợ:

1. Tạo upload session có ID.
2. Lưu session/attachment ID và checksum trong queue.
3. Hỏi backend đã nhận byte range/chunks nào.
4. Gửi phần còn thiếu theo protocol.
5. Finalize/attach metadata sau khi server xác nhận.

Đừng tự dùng **Content-Range** hoặc gửi offset tùy ý khi server không có resumable upload protocol. Một response từ endpoint **cấp upload URL** không phải ACK rằng ảnh đã được lưu hoàn chỉnh.

### 18.4. Queue liên quan ảnh cần dependencies

~~~text
op-CREATE (phiếu)
  -> op-UPLOAD-1 (ảnh IMG-91)
  -> op-ATTACH-1 (gắn ảnh vào phiếu)
  -> op-SUBMIT (hoàn tất phiếu)
~~~

Nếu người dùng thay ảnh trong lúc upload, cần quyết định **cancel/upload ảnh cũ, tạo operation mới, dọn file**, và không sử dụng một upload ID cũ cho dữ liệu mới có checksum khác.

## 19. iOS: durable outbox, BackgroundTasks và background URLSession

Nguyên lý outbox không phụ thuộc Android: **phải lưu intention + payload/identity vào persistent store trước khi mong chờ công việc nền**. Nhưng API và quy tắc chạy nền của iOS khác Android.

### 19.1. Phân lớp trên iOS

| Thành phần | Vai trò |
| --- | --- |
| **SwiftUI/Observable model** | Nhận user event, hiển thị LocalSaved/Pending/Synced |
| **Repository dùng Core Data/SQLite phù hợp** | Commit domain data + outbox trong persistent transaction |
| **Swift actor/coordinator** | Cách ly mutable state **trong process**, điều phối network attempts |
| **BackgroundTasks (BGTaskScheduler)** | Xin cơ hội thực hiện công việc nền có giới hạn, không phải đồng hồ chính xác |
| **Background URLSession** | Quản lý một số upload/download phù hợp với nền tảng khi app không foreground |
| **Keychain/session manager** | Lấy credential hợp lệ theo user/account, không lưu token vào queue |
| **Backend** | Idempotency, authorization, version và ACK |

**Swift actor không bền vững qua process death.** Một array trong actor chỉ là state RAM, không thay Core Data/SQLite. Tương tự, Task ngủ 15 phút không được coi là lịch nền bền vững.

### 19.2. Repository protocol và record Sendable

~~~swift
import Foundation

enum SyncPhase: String, Codable, Sendable {
    case pending
    case inFlight
    case retryScheduled
    case unknownOutcome
    case needsAuth
    case conflict
    case needsReview
    case completed
}

struct OfflineOperation: Codable, Sendable {
    let operationID: UUID
    let draftID: String
    let accountID: String
    let tenantID: String
    let payloadRevision: Int
    let payloadData: Data
    let payloadDigest: String
    let phase: SyncPhase
    let nextAttemptAt: Date
}

protocol DurableOutboxStore: Sendable {
    // Các method có contract persistent transaction và claim atomic.
    func loadDueOperations(limit: Int) async throws -> [OfflineOperation]
    func claim(
        operationID: UUID,
        runnerID: UUID
    ) async throws -> Bool
    func recordRetry(
        operationID: UUID,
        runnerID: UUID,
        nextAttemptAt: Date
    ) async throws
    func recordAcknowledgment(
        operationID: UUID,
        runnerID: UUID,
        serverRevision: String
    ) async throws
}
~~~

Đây là **contract minh họa**, chưa có implementation Core Data/SQLite. Trong bản thật, method claim/ack cần thêm **lease expiry, generation/fencing**, tenant scope, conflict/error status và transaction áp ACK phù hợp. **Sendable** là quy tắc chuyển giá trị qua concurrency boundary, **không bảo đảm database đã được commit**.

### 19.3. Vì sao cần persistent transaction, không chỉ actor isolation?

~~~text
@MainActor UI model
   -> await repository.saveLocalAndEnqueue(...)
        -> persistent transaction commit
   -> UI báo LocalSaved
~~~

Actor có thể bảo vệ việc hai Task trong process cùng cập nhật một biến, nhưng không tự tạo transaction bền vững của persistent store. Nếu lưu draft bằng một context rồi lưu outbox bằng context khác mà không có commit nguyên tử, vẫn có **dual-write gap**.

Khi dùng **Core Data**, cần cấu hình context/concurrency/transaction boundary đúng với **persistent store coordinator** và kiểm thử rollback/save errors. Nếu phần ghi sử dụng hai persistent stores riêng, không tự giả định một context save là atomic trên cả hai store. Với **SQLite**, dùng transaction DB bao gồm cả hai bảng.

### 19.4. Swift concurrency và suspension

Một actor method có thể **reentrant tại await**. Nếu coordinator đọc phase Pending, await network rồi quay lại để ghi Completed, phase có thể đã đổi trong lúc chờ. Vì thế:

1. Atomic claim/lease trước khi await.
2. Network I/O ở ngoài transaction.
3. Sau await, ghi kết quả với **conditional owner/generation**.
4. Nếu claim không còn thuộc task cũ, không ghi đè trạng thái mới.

### 19.5. BackgroundTasks không là lời hứa đúng giờ

Với **BGTaskScheduler** và các loại background task phù hợp:

- Đăng ký identifier/configuration theo iOS và app capabilities.
- Lưu outbox trước khi yêu cầu scheduling.
- Khi task được OS chạy, đọc due operations từ persistent store.
- Đặt xử lý expiration/cancellation và checkpoint.
- Gọi completion handler đúng contract API sau khi xử lý.
- Chấp nhận OS có thể trì hoãn hoặc không cho cơ hội chạy ngay.

Không hiển thị **“Sẽ gửi lúc 10:00”** như một cam kết tuyệt đối nếu chỉ dựa vào earliestBeginDate; đó chỉ là **thời điểm sớm nhất được đề xuất**, không phải lịch chính xác.

### 19.6. Background URLSession cho transfer tệp

Đối với upload/download được iOS hỗ trợ ở background session, hệ thống có thể tiếp tục quản lý transfer khi app không foreground theo policy. Tuy nhiên:

- **Transfer hoàn thành** không phải luôn là **business finalize/attach ACK**.
- Cần liên kết session/task identifier với operation ID/attachment ID trong durable store.
- Phải xử lý callback và app relaunch để đối soát kết quả.
- Một số loại request/streaming không phù hợp background URLSession.
- App bị người dùng force-quit hoặc OS hạn chế có thể ảnh hưởng việc tiếp tục/chạy lại; không hứa mọi tác vụ đều hoàn thành trong mọi trạng thái thiết bị.

### 19.7. iOS nhiều scene và account switch

Hai scene iPad có thể cùng sửa hoặc yêu cầu sync. Persistent transaction/version và claim/lease ngăn chạy sai ở tầng DB; một actor trong một process chỉ bảo vệ phạm vi phù hợp. **Không dùng kết quả sync từ account A để cập nhật UI account B**, dù scene B đang ở foreground khi callback trở lại.

## 20. UX offline-first: phản hồi nhanh nhưng không hứa sai

Người dùng không cần nhìn thấy HTTP request, nhưng cần biết **dữ liệu có còn an toàn không** và **khi nào cần hành động**.

### 20.1. Bảng trạng thái hiển thị

| Trạng thái nội bộ | Thông báo gợi ý | Người dùng có thể làm gì? |
| --- | --- | --- |
| Editing/Dirty | “Có thay đổi chưa lưu” | Lưu nháp |
| SavingLocal | “Đang lưu trên thiết bị…” | Đợi kết quả local commit |
| LocalSaved + Pending | “Đã lưu trên thiết bị. Sẽ gửi khi có mạng.” | Rời màn hình an toàn theo policy |
| RetryScheduled | “Đang chờ thử gửi lại” | Xem trạng thái; không phải bấm liên tục |
| InFlight | “Đang đồng bộ…” | Có thể tiếp tục làm việc nếu không cần chặn |
| UnknownOutcome | “Đang xác minh kết quả gửi” | Tránh bấm tạo bản phiếu mới do nóng ruột |
| NeedsAuth | “Cần đăng nhập lại để đồng bộ” | Đăng nhập đúng tài khoản |
| Conflict | “Phiếu đã thay đổi ở nơi khác” | Xem/sửa xung đột |
| NeedsReview | “Không thể gửi: cần chỉnh thông tin” | Sửa dữ liệu hoặc liên hệ hỗ trợ |
| Completed + đúng local revision | “Đã đồng bộ” | Không cần hành động |

Không hiển thị **“Thất bại hoàn toàn”** cho một HTTP timeout khi backend có thể đã commit. Thay vào đó, **UnknownOutcome** hoặc một trạng thái pending-reconcile đúng nghĩa giúp người dùng hiểu điều chưa chắc chắn.

### 20.2. Rời màn hình khi mạng chưa có

Nếu **LocalSaved** đã được chứng minh, ứng dụng có thể cho người dùng rời editor theo chính sách. Nếu nội dung mới **Dirty** chưa commit, phải có guard:

~~~text
Rời màn hình?
  - Lưu nháp trên thiết bị
  - Tiếp tục chỉnh sửa
  - Bỏ thay đổi chưa lưu (nếu sản phẩm cho phép)
~~~

Không để spinner mạng buộc người dùng ở lại một màn hình khi hệ thống đã có durable queue. Nhưng cũng **không hiển thị LocalSaved** nếu commit DB/file vẫn đang dở.

### 20.3. Mạng trở lại không đồng nghĩa đồng bộ xong

Android ConnectivityManager và iOS NWPathMonitor chỉ cung cấp **tín hiệu về kết nối**. Một đường mạng sẵn sàng không chứng minh backend truy cập được hay API có quyền hợp lệ. Khi có Internet:

1. Scheduler/coordinator có thể được đánh thức.
2. Worker claim operations đến hạn.
3. Backend được gọi và trả ACK/error.
4. UI quan sát state của repository.

**Chỉ bước 3/4 với ACK hợp lệ mới làm thao tác thành Completed/Synced.**

### 20.4. Nút “Thử ngay” phải tôn trọng policy

Một nút retry thủ công không được:

- Tạo **operation ID mới** cho cùng ý định chỉ vì user bấm thêm.
- Vượt qua **Retry-After** server đã yêu cầu.
- Gửi thao tác **NeedsReview** chưa sửa.
- Dùng token của tài khoản đang active cho operation thuộc tenant khác.
- Bỏ qua dependency hoặc claim lease.

Nó chỉ nên **yêu cầu đánh giá lại các operation đủ điều kiện** trong durable queue, hoặc khởi tạo một operation mới thật sự khi người dùng đã sửa/giải quyết lỗi.

### 20.5. Tiến trình đồng bộ có nhiều lớp

~~~text
Phiếu EQ-204
  Ghi chú:       LocalSaved
  Ảnh IMG-91:   80% upload
  Ảnh IMG-92:   Pending Wi-Fi
  Submit:       BlockedByDependency
~~~

Không gộp tất cả vào một tiến độ **80% phiếu đã đồng bộ**, vì 80% bytes upload không có nghĩa 80% business operations đã commit. Có thể dùng các số đếm có ý nghĩa: **3 thao tác chờ, 1 cần xử lý, 5 đã xác nhận**.

### 20.6. Accessibility và bản địa hóa

- Cập nhật thông báo trạng thái qua semantics phù hợp TalkBack/VoiceOver.
- Không dựa vào màu xanh/đỏ duy nhất để biểu diễn Pending/Synced/Conflict.
- Dùng ngôn ngữ dễ hiểu thay vì “HTTP 412” với người dùng cuối; giữ mã kỹ thuật cho telemetry.
- Không spam thông báo/notification cho từng lần retry ngắn.
- Nếu trạng thái đang chờ có thời gian ước lượng, nêu là **dự kiến**, không hứa một lịch nền chính xác.

## 21. Bảo mật, quyền và cách ly tài khoản

### 21.1. Mỗi operation thuộc một security principal

Một operation cần gắn với **account/tenant** mà người dùng có quyền lúc tạo. Trước khi gửi, worker phải xác định:

- Session/credential hiện tại có đúng **account** không?
- Token có đúng audience/scope/backend không?
- Operation có thuộc đúng **tenant** không?
- Backend có còn cho phép user thao tác lên đối tượng đó không?
- Policy cho phép gửi khi user đã logout không, hay phải chuyển **NeedsAuth**?

**Không đổi tenant_id trong outbox chỉ vì người dùng vừa chuyển workspace.** Nếu thao tác được phép chuyển người sở hữu, cần quy trình nghiệp vụ rõ, không sửa âm thầm.

### 21.2. Dữ liệu nhạy cảm trong payload

Outbox có thể chứa ghi chú, địa chỉ khách hàng, ảnh hoặc ID tài sản. Nó là dữ liệu tồn tại lâu hơn UI, có thể được backup/restore, crash dump hoặc truy xuất trên thiết bị đã bị xâm nhập.

Biện pháp:

- Ưu tiên app-private storage, thiết kế mã hóa at rest theo threat model.
- Android có **Keystore** để quản lý khóa; iOS có **Keychain** cho credential/key phù hợp. Cả hai không tự biến mọi database thành dữ liệu được mã hóa bằng khóa ứng dụng.
- Không lưu access/refresh token trực tiếp trong outbox.
- Không log raw payload, token, ảnh, secret, đường dẫn chứa thông tin riêng tư.
- Định nghĩa thời hạn lưu **Pending/Completed/Failed** và retention sau logout.
- Nếu dữ liệu chứa PII, phải có đường xử lý yêu cầu xóa, backup và audit theo quy định áp dụng cho sản phẩm.

### 21.3. Authentication và authorization là hai tầng

Client có thể có một access token hợp lệ nhưng backend vẫn từ chối operation vì user không có quyền sửa phiếu EQ-204. **Không retry 403 liên tục** như mất mạng, và không bỏ qua server-side authorization bằng cách đổi token khác không thuộc quyền dữ liệu.

### 21.4. Outbox sau đăng xuất

Nếu người dùng đăng xuất khi còn 12 operation Pending:

| Lựa chọn sản phẩm | Điều kiện |
| --- | --- |
| Giữ thao tác dưới trạng thái NeedsAuth | Chỉ gửi lại khi chính account được xác thực phù hợp |
| Cho phép xuất dữ liệu cục bộ | Có quyền và cơ chế xuất an toàn, không lộ tenant |
| Xóa theo retention policy | Có thông báo/cơ chế bảo đảm không xóa nhầm nghĩa vụ chưa hoàn thành |
| Chặn logout cho đến khi người dùng quyết định | Có thể phù hợp nghiệp vụ nhưng không nên khóa người dùng vô thời hạn |

Không tự upload operations thuộc account A khi người dùng đã login account B, ngay cả khi cả hai cùng sử dụng một app instance.

### 21.5. Bảo vệ file reference

Nếu queue lưu đường dẫn ảnh:

- Chỉ cho phép file thuộc vùng app/URI có quyền hợp lệ.
- Không chấp nhận traversal như đường dẫn vượt ra ngoài thư mục quản lý.
- Kiểm tra content hash/size khi file có thể thay đổi.
- Giữ file khi đang Pending/InFlight theo retention.
- Chỉ cleanup sau khi chứng minh không còn thao tác/phụ thuộc nào cần nó.

## 22. Schema migration, app update và backup/restore

Durable queue có thể sống lâu hơn một bản phát hành ứng dụng. Nếu app nâng cấp khi có 400 operations Pending, phần mềm mới **phải hiểu và xử lý được chúng hoặc chuyển NeedsReview có kiểm soát**, không được âm thầm xóa.

### 22.1. Version hóa hai thứ riêng

~~~text
Database schema version:  4 -> 5
Operation payload version: 1 -> 2
~~~

- **Database migration** thay bảng/cột/index/constraint.
- **Payload migration** thay hình dạng JSON/binary mà worker gửi hoặc lưu.

Chúng **không nhất thiết đổi cùng một lúc**. Thay kiểu cột outbox có thể yêu cầu DB migration; backend thay contract payload có thể yêu cầu payload encoder/decoder version mới dù schema bảng không đổi.

### 22.2. Ví dụ migration payload v1 sang v2

~~~json
{
  "payloadVersion": 1,
  "draftId": "EQ-204",
  "notes": "Đã kiểm tra"
}
~~~

Phiên bản mới yêu cầu:

~~~json
{
  "payloadVersion": 2,
  "draftId": "EQ-204",
  "notes": "Đã kiểm tra",
  "inspectionCategory": "MAINTENANCE"
}
~~~

Nếu trường **inspectionCategory** không thể suy ra chính xác từ dữ liệu cũ, **không tự điền một giá trị giả** chỉ để gửi request. Có thể:

1. Giữ decoder/adapter cũ trong thời gian hỗ trợ.
2. Hỏi người dùng bổ sung dữ liệu khi online/offline theo policy.
3. Chuyển operation thành NeedsReview và giữ payload cũ để không mất dữ liệu.
4. Thỏa thuận backend chấp nhận v1 trong giai đoạn chuyển đổi.

### 22.3. Không dùng destructive migration cho outbox chưa xong

Nếu Room/Core Data migration thất bại:

~~~text
Delete database
Recreate empty tables
Show "Everything is synced"
~~~

là một lỗi nghiêm trọng. Nếu dữ liệu chưa đồng bộ bị xóa, server không có cách tự biết những ý định đó tồn tại. Cần **migration test từ tất cả schema đã phát hành, backup/recovery policy và thông báo lỗi chính xác**.

### 22.4. Backup không chỉ là copy một file

SQLite có thể dùng WAL, còn app có file attachments và encryption keys:

- Copy riêng .db khi DB đang mở có thể không bao gồm trạng thái mới nhất trong WAL.
- File ảnh và metadata cần snapshot/manifest nhất quán.
- Khóa Keystore/Keychain hoặc quyền URI có thể **không khôi phục theo cùng cách** trên thiết bị khác.
- Operation đã Pending có thể nằm cả trên thiết bị cũ và thiết bị mới sau restore, khiến hai client cùng gửi **cùng operation ID**.
- Backend vẫn cần idempotency và account binding để xử lý replay sau restore.

Quy trình backup/restore phải được kiểm thử theo API/platform thực, không chỉ kiểm tra file tồn tại.

### 22.5. Dọn queue và retention an toàn

Khi operation Completed:

- Có thể giữ receipt trong một khoảng thời gian để hỗ trợ dedupe, audit, reconciliation và crash recovery.
- Không xóa operation trước khi cập nhật trạng thái domain liên quan và lưu bằng chứng ACK theo transaction.
- Không giữ toàn bộ payload chứa PII vĩnh viễn nếu không có lý do/retention phù hợp.
- Không xóa sớm hơn window mà backend có thể cần lookup hoặc mà client cần phục hồi.

Một chiến lược thường dùng: **completed receipt metadata** lưu trong thời hạn nhất định, payload nhạy cảm xóa/giảm bớt theo policy sau khi không còn cần để retry. Cần bảo đảm phụ thuộc và audit không tham chiếu một row đã bị xóa trước thời điểm cho phép.

### 22.6. Khi database đầy hoặc hỏng

Nếu local transaction thất bại vì thiếu dung lượng, corruption hoặc permission:

1. **Không báo LocalSaved**.
2. Giữ editing buffer nếu còn sống và cung cấp hành động người dùng có thể thực hiện.
3. Không tạo một operation trong RAM rồi giả định nó bền vững.
4. Có error taxonomy và telemetry không lộ dữ liệu.
5. Với dữ liệu chưa lưu, cân nhắc cơ chế xuất/khôi phục an toàn theo sản phẩm, không phá DB tùy tiện.

Một ngoại lệ từ DB không thể được “sửa” chỉ bằng retry HTTP.

## 23. Telemetry và vận hành durable queue

### 23.1. Đếm theo operation, không chỉ HTTP status

| Chỉ số | Ý nghĩa |
| --- | --- |
| Pending operations count | Tổng ý định còn chờ |
| Oldest pending age | Thao tác chờ lâu nhất |
| Attempts per logical operation | Phát hiện retry amplification |
| First-attempt success rate | Chất lượng kết nối/backend trước retry |
| Time from LocalSaved to Completed | Trải nghiệm đồng bộ thực |
| UnknownOutcome count | Server/client thiếu ACK hoặc khả năng đối soát |
| NeedsAuth/Conflict/NeedsReview count | Việc cần hành động, không thể tự retry |
| Lease expiration/reclaim count | Worker bị dừng hoặc lease không phù hợp |
| Dependency-blocked count | Hàng đợi kẹt do prerequisites |
| Duplicate-operation prevented | Giá trị thực của backend idempotency |
| DB migration/backlog recovery errors | Rủi ro mất công việc sau nâng cấp |

Một hệ thống có “HTTP success 99% sau retry” vẫn có thể có **hàng nghìn phiếu chờ 5 ngày**. Cần nhìn **oldest pending age** và business completion rate.

### 23.2. Ví dụ structured log

~~~json
{
  "event": "outbox_operation_retry_scheduled",
  "correlationId": "trace-r4",
  "operationType": "SUBMIT_INSPECTION",
  "attemptNumber": 3,
  "failureClass": "HTTP_503",
  "delayReason": "retry_after",
  "nextDelayMs": 12000,
  "outcome": "PENDING_RETRY"
}
~~~

Log nên dùng correlation ID không chứa raw PII, và không đưa notes, authorization header, mã phiếu nhạy cảm hoặc toàn bộ JSON payload vào telemetry. Nếu cần quan sát một operation qua các attempts, dùng một **ID được kiểm soát chính sách** thay vì copy mọi giá trị thật lên analytics.

### 23.3. Phát hiện queue bị kẹt

Tín hiệu cảnh báo:

- InFlight lâu hơn lease policy nhưng không được recovery.
- NeedsAuth tăng sau một bản phát hành.
- Nhiều operations bị phụ thuộc vào một operation đã NeedsReview.
- Tỷ lệ 429 tăng nhưng worker vẫn gửi với tốc độ cao.
- Database phình to vì không cleanup completed receipts/file orphan.
- Các bản đã migration xong không decode được payload v1.

Phản ứng phù hợp có thể là **giảm concurrency, sửa policy retry, migration lại payload hoặc cung cấp UX giải quyết lỗi**, không chỉ tăng maxAttempts.

### 23.4. Correlation ID và Operation ID

| ID | Vòng đời | Có thể ghi log? |
| --- | --- | --- |
| Operation ID | Từ lúc enqueue đến receipt/retention | Chỉ trong phạm vi và chính sách phù hợp; có thể băm hoặc thay bằng internal correlation |
| HTTP request/trace ID | Một attempt | Có thể ghi dạng không chứa PII |
| Draft ID | Tồn tại theo phiếu nghiệp vụ | Tùy mức nhạy cảm; tránh analytics công khai |
| Account/tenant ID | Danh tính/quyền | Không đưa raw vào log nếu không cần; sử dụng scope được bảo vệ |
| Credential/token | Bí mật | **Không log** |

Một điều tra sự cố phải xác định được **“operation X đã gửi mấy attempts, lần nào nhận ACK, tại sao vẫn pending?”**, nhưng không cần công khai toàn bộ nội dung phiếu.

## 24. Kiểm thử durable queue bằng fault injection

Không thể chứng minh durable queue đúng chỉ bằng kiểm thử “gửi thành công khi có Wi-Fi”. Các lỗi nguy hiểm thường nằm ở khoảng trống **trước/sau commit**, **trước/sau server ACK** hoặc **khi lease bị mất**.

### 24.1. Test matrix theo ranh giới tin cậy

| Tầng | Kiểm thử nên có |
| --- | --- |
| UI/ViewModel | Dirty/LocalSaved/Pending/Synced, sửa trong khi save, bấm hai lần |
| Repository/SQLite | Atomic transaction, revision conflict, unique operation ID, tenant scope |
| Coordinator | Due query, dependency gate, claim/lease, retry, cancellation |
| Network fake | Timeout sau commit, 429 Retry-After, 5xx, 401, 409/412, 422 |
| Backend staging | Idempotency key + digest, scope, server version, 202/poll/ACK |
| Android OS | WorkManager constraints, process kill, reboot, background restrictions |
| iOS OS | BackgroundTasks expiration, URLSession relaunch, multiple scenes |
| Persistence lifecycle | Migration, backup/restore, file attachment, disk full |

### 24.2. Fake clock và random

Không cần để test ngủ thật 5 giây chỉ để chứng minh backoff:

~~~kotlin
interface RetryTime {
    fun wallNowMs(): Long
    suspend fun delayFor(ms: Long)
}

class FakeRetryTime(initialMs: Long = 0L) : RetryTime {
    var nowMs = initialMs
        private set
    val waits = mutableListOf<Long>()

    override fun wallNowMs(): Long = nowMs

    override suspend fun delayFor(ms: Long) {
        require(ms >= 0)
        waits.add(ms)
        nowMs += ms
    }
}
~~~

**FakeRetryTime** chỉ là test double cho retry delay; không mô phỏng hoàn toàn wall-clock change, reboot hay WorkManager scheduling. Với production, cần tách elapsed clock khỏi persisted wall-clock như đã phân tích ở mục 12.5.

### 24.3. Test nguyên tử draft + outbox

~~~text
Given:
  EQ-204: notes="A", revision=7
  Outbox: không có X

When:
  saveAndEnqueue(notes="AB", expectedRevision=7, operationID=X)
  Giả lập INSERT outbox X bị vi phạm khóa chính hoặc DB error

Expect:
  Transaction rollback
  Draft vẫn notes="A", revision=7
  Không có một X mới bị ghi nửa chừng
  UI không báo LocalSaved("AB")
~~~

**Không chỉ assert có exception**; phải đọc lại row và outbox bằng database thật để chứng minh rollback.

### 24.4. Test backend commit rồi mất response

~~~text
Given:
  Operation X, payload P, state Pending
  Fake backend chưa có X

When:
  Attempt 1: server commit X/P, fake network làm mất ACK
  Client lưu UnknownOutcome/RetryScheduled(X)
  Process restart
  Attempt 2: client lookup hoặc retry X/P

Expect:
  Backend chỉ có một business record
  Không có operation Y được tạo để thay X
  Outbox chỉ Completed sau receipt hợp lệ
  UI không báo Synced trong giai đoạn UnknownOutcome
~~~

Test này phải có **fake backend idempotency thực sự**, không chỉ trả một Boolean succeeded để che đi trường hợp side effect bị nhân đôi.

### 24.5. Test lease bị reclaim

~~~text
T0: Worker A claim X với leaseVersion=3
T1: A bị treo network
T2: Lease hết hạn, Worker B claim X với version=4
T3: B nhận ACK, commit Completed
T4: A nhận callback cũ, cố ghi RetryScheduled

Expected:
  A không cập nhật được row vì fence version=3 đã cũ
  Completed không bị lùi thành RetryScheduled
  Backend không tạo thêm effect cho X
~~~

Đây là **logical race** ngay cả khi Kotlin coroutine/Swift actor không có data race trong RAM.

### 24.6. Test ACK của revision cũ

~~~text
T0: op-X chứa localRevision=8, worker gửi
T1: user sửa, DB thành localRevision=9, op-Y Pending
T2: server ACK X/revision 8

Expected:
  X Completed
  op-Y vẫn Pending
  Current draft revision 9 không được đánh dấu Synced
~~~

### 24.7. Test dependency khi prerequisite terminal

~~~text
X: CREATE, state NeedsReview do validation
Y: UPLOAD, dependsOn=X
Z: SUBMIT, dependsOn=Y

Expected:
  Y/Z không bao giờ được gửi trước khi X được giải quyết
  UI hiển thị nguyên nhân chặn, không lặp polling vô hạn
~~~

### 24.8. Ma trận 56 ca kiểm thử hồi quy

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| OFQ-01 | Lưu draft và enqueue thành công | Hai row cùng commit, LocalSaved có receipt |
| OFQ-02 | Draft update fail | Không tạo outbox giả |
| OFQ-03 | Outbox INSERT fail | Draft update rollback |
| OFQ-04 | Hai màn hình ghi cùng revision | Một thành công, một conflict hoặc merge đúng policy |
| OFQ-05 | UI bấm Submit hai lần nhanh | Không tạo hai business operations trái hợp đồng |
| OFQ-06 | Cùng operation ID và payload | Trả receipt cũ/không tăng revision thêm theo thiết kế idempotent local |
| OFQ-07 | Cùng ID nhưng payload khác | Reject/detect, không âm thầm đổi snapshot |
| OFQ-08 | Worker scan rồi app crash | Pending vẫn tồn tại sau restart |
| OFQ-09 | App crash sau commit trước scheduling | Startup/reconciliation lên lịch phần còn chờ |
| OFQ-10 | App crash trước commit | Không thấy trạng thái ghi nửa chừng |
| OFQ-11 | Worker A và B cùng claim X | Chỉ một claim được chấp nhận |
| OFQ-12 | Claim IN_FLIGHT rồi process kill | Lease/recovery trả operation về xử lý được |
| OFQ-13 | Lease hết hạn trong khi A gửi | Fencing chặn A ghi state cũ |
| OFQ-14 | Runner cố hoàn tất operation không thuộc lease | AffectedRows=0, không overwrite |
| OFQ-15 | HTTP thành công với ACK hợp lệ | Completed và receipt được commit |
| OFQ-16 | HTTP 202 chỉ Accepted/Processing | Không báo Synced nếu API chưa xác nhận business success |
| OFQ-17 | Server commit rồi ACK mất | Retry cùng key, không tạo dữ liệu trùng |
| OFQ-18 | Backend idempotency key + payload khác | Server từ chối, không tạo effect thứ hai |
| OFQ-19 | Backend key thuộc tenant khác | Không tiết lộ receipt/cross-tenant effect |
| OFQ-20 | Key TTL ngắn hơn client retry window | Policy phát hiện/tăng retention hoặc có lookup an toàn |
| OFQ-21 | Offline khi Worker khởi chạy | Không loop nhanh, giữ Pending |
| OFQ-22 | Mạng trở lại | Chỉ schedule/retry khi đến hạn, không tự Synced |
| OFQ-23 | HTTP 429 có Retry-After=120s | Không gửi lại sau cap 8s trái chỉ dẫn |
| OFQ-24 | HTTP 503 tạm thời | Retry có backoff/jitter và budget |
| OFQ-25 | HTTP 400/422 | NeedsReview, không retry mù |
| OFQ-26 | HTTP 401 token hết hạn | NeedsAuth/refresh có giới hạn, giữ operation |
| OFQ-27 | HTTP 403 bị từ chối quyền | Không gửi lặp liên tục |
| OFQ-28 | HTTP 409/412 | Conflict, không retry nguyên snapshot cũ |
| OFQ-29 | TLS certificate lỗi | Không bypass bảo mật |
| OFQ-30 | Coroutine/Task cancel giữa request | Không tự kết luận server rollback |
| OFQ-31 | Request timeout trước ACK | UnknownOutcome đúng policy |
| OFQ-32 | X Completed khi local revision đã mới hơn | Chỉ X Completed, draft mới không Synced |
| OFQ-33 | File ảnh bị xóa khi PendingUpload | NeedsReview, không retry bằng path rỗng |
| OFQ-34 | App crash sau file commit trước DB | Cleanup/recovery file mồ côi |
| OFQ-35 | DB metadata thiếu file sau restore | Phát hiện và báo trạng thái nhất quán |
| OFQ-36 | UPLOAD phụ thuộc CREATE | Không upload/attach sai thứ tự |
| OFQ-37 | CREATE NeedsReview | Dependent operations bị chặn và hiển thị nguyên nhân |
| OFQ-38 | Hai aggregates không phụ thuộc | Có thể tiến hành độc lập trong giới hạn |
| OFQ-39 | Dependency graph có cycle | Reject/detect cycle, không kẹt âm thầm |
| OFQ-40 | Coalesce operations chưa từng gửi | Kết quả business cuối đúng, dependencies được cập nhật |
| OFQ-41 | Coalesce operation đã InFlight | Không sửa payload/key đã có thể tới server |
| OFQ-42 | Cancel Pending chưa gửi | Không gửi nữa theo policy và có audit |
| OFQ-43 | Cancel InFlight/Completed | Không tự tuyên bố rollback server |
| OFQ-44 | Logout account A, login B | Outbox A không gửi bằng credential B |
| OFQ-45 | Role thay đổi server-side | Backend vẫn từ chối thao tác không có quyền |
| OFQ-46 | App update khi có pending v1 | Migration giữ operation/payload/ID |
| OFQ-47 | Payload v1 thiếu field mới bắt buộc | NeedsReview/compatibility, không tự bịa dữ liệu |
| OFQ-48 | Database full khi enqueue | Không báo LocalSaved, không làm mất state đã commit |
| OFQ-49 | Backup/restore DB khi WAL hoạt động | Snapshot nhất quán theo API hỗ trợ |
| OFQ-50 | Restore queue cùng X trên thiết bị khác | Backend idempotency ngăn double effect |
| OFQ-51 | Android WorkManager rerun | Đọc DB, không lệ thuộc ViewModel cũ |
| OFQ-52 | Android KEEP wake-up gap | Có rescan/reconciliation cho việc thêm khi worker sắp kết thúc |
| OFQ-53 | iOS BGTask expiration | Checkpoint/lease recovery, không mất queue |
| OFQ-54 | iOS background upload kết thúc | Chỉ Synced sau finalize/ACK nghiệp vụ |
| OFQ-55 | Clock thiết bị đổi lớn | Retry/lease có recovery policy, không kẹt nhiều năm |
| OFQ-56 | Telemetry một operation nhiều attempts | Có correlation hữu ích, không lộ token/PII |

### 24.9. Kiểm thử thật ở nền tảng nào?

**Room/SQLite transaction, foreign key, constraints, migration** cần test với database thực trong môi trường integration/instrumented. Fake repository không chứng minh DB rollback.

**Android WorkManager constraints, process death, reboot** cần kiểm thử với WorkManager test APIs và thiết bị/emulator theo OS phù hợp; test unit coroutine không chứng minh hệ thống cho chạy nền đúng như kỳ vọng.

**iOS BGTaskScheduler và background URLSession** cần thử trên thiết bị/OS mục tiêu, xác minh callback, expiration và restoration; một fake actor không chứng minh app được chạy sau khi bị suspend/terminate.

**Backend idempotency và version** cần contract test/staging: chỉ mock HTTP response 200 không kiểm chứng server không tạo dữ liệu trùng.

### 24.10. Tiêu chí PASS phải là dữ liệu, không chỉ “không crash”

Mọi test nên nêu:

- Trạng thái **trước và sau** trong DB.
- Operation ID/payload digest/version cụ thể.
- Số lần business effect thực sự ở backend.
- Điều kiện để UI hiển thị LocalSaved, Pending và Synced.
- Việc có/không có hành động cần người dùng xử lý.

“Không crash khi mạng mất” là cần thiết, nhưng **không đủ** để chứng minh durable queue đúng.

## 25. Những sai lầm thường gặp

**“Chỉ cần lưu draft vào Room rồi WorkManager sẽ biết phải gửi.”** Sai. Worker cần một record durable thể hiện thao tác, payload, ID và trạng thái; chỉ cập nhật draft không tự enqueue được nghiệp vụ.

**“Một List trong ViewModel là queue bền vững.”** Sai. Nó mất khi process bị kết thúc.

**“Gọi API ngay sau khi commit DB đủ an toàn, vì hai dòng code liền nhau.”** Sai. Process có thể chết giữa hai dòng; cần outbox cùng transaction với domain write.

**“Room transaction cũng rollback HTTP request.”** Sai. Transaction chỉ bao các thao tác database trong boundary của nó.

**“WorkManager bảo đảm sẽ chạy chính xác lúc server Retry-After hết hạn.”** Sai. OS có thể trì hoãn; cần lịch bền vững và policy không gửi sớm.

**“Đã enqueue WorkRequest thì dữ liệu đã Synced.”** Sai. Scheduler không phải server ACK.

**“Result.success() có nghĩa tất cả phiếu đã đồng bộ.”** Sai. Nó chỉ nói lần Worker đó hoàn tất theo cách được định nghĩa; row NeedsAuth vẫn có thể tồn tại.

**“Mọi HTTP 2xx là ACK nghiệp vụ cuối.”** Không chắc: HTTP 202 có thể chỉ là Accepted cho xử lý bất đồng bộ.

**“Timeout chứng minh server chưa nhận POST.”** Sai. Server có thể đã commit trước khi response mất.

**“Retry tạo UUID mới để không trùng request.”** Sai đối với cùng logical operation; key mới có thể tạo effect trùng.

**“Có Idempotency-Key header là backend chắc chắn chống trùng.”** Sai. Backend phải thực hiện key/payload/scope/TTL semantics.

**“HTTP client retry 5 lần, repository 5 lần, worker 5 lần là an toàn hơn.”** Sai. Có thể tạo 125 attempts cho một thao tác, gây retry storm.

**“Cứ lỗi 422 thì chờ 10 giây rồi gửi lại.”** Sai khi payload không hợp lệ, cần người dùng sửa hoặc policy migration.

**“409/412 giống mất mạng.”** Sai. Đó thường là vấn đề trạng thái/version, không tự hết sau backoff.

**“401 có thể giải quyết bằng token của account đang đăng nhập bất kỳ.”** Sai. Operation phải được gửi trong account/tenant scope đúng.

**“Một Mutex của Android hoặc Swift actor thay thế database transaction.”** Sai. Mutex/actor bảo vệ mutable state trong phạm vi runtime, không tự bảo vệ process crash và DB atomicity.

**“IN_FLIGHT có thể giữ mãi, worker nào chạy lại thì không cần đụng.”** Sai. Cần lease/recovery để không kẹt vĩnh viễn.

**“Lease bảo đảm chỉ có một HTTP request tới server.”** Không nhất thiết: request cũ có thể đang bay khi lease hết hạn. Cần backend idempotency.

**“Runner A nhận ACK muộn luôn được ghi Completed.”** Sai nếu runner A đã mất lease và kết quả không còn phù hợp; cần fencing/conditional update và reconciliation.

**“Snapshot outbox nên luôn đọc từ draft mới nhất cho tiện.”** Sai. Payload của operation X phải đại diện một intention/version cố định.

**“Operation đã InFlight có thể bị coalesce bằng cách thay payload.”** Sai vì server có thể đã nhìn thấy payload cũ dưới cùng key.

**“Mọi thao tác của mọi phiếu phải gửi đúng FIFO toàn cục.”** Không cần thiết nếu các aggregate độc lập; FIFO toàn cục dễ gây starvation.

**“Thao tác có dependency mà predecessor lỗi thì chỉ cần retry liên tục.”** Sai. Cần block/NeedsReview và phương án resolution.

**“Xóa draft local sẽ tự xóa bản tương ứng trên server.”** Sai. Thao tác delete cần tombstone/outbox/API policy.

**“Database transaction bảo đảm file ảnh đã tồn tại và đúng checksum.”** Sai. Filesystem cần quy trình commit/reconcile riêng.

**“Storage Access Framework trả URI thì worker mãi mãi đọc được.”** Không được mặc định; quyền/lifetime phụ thuộc API và việc copy/persist phù hợp.

**“Đã có background URLSession thì toàn bộ business submit tự hoàn tất.”** Sai. Upload transfer có thể cần finalize/attach API.

**“Khi user logout nên sửa account_id của mọi pending row sang user mới.”** Sai. Đây là nguy cơ rò dữ liệu và vi phạm quyền.

**“Migration outbox không quan trọng bằng migration draft.”** Sai. Mất outbox có thể làm mất những thay đổi server chưa từng nhận.

**“Nếu app release mới không hiểu payload v1 thì cứ xóa các row ấy.”** Sai. Cần compatibility/migration/NeedsReview có kiểm soát.

**“Sao lưu một file .db đang mở với WAL là luôn đủ.”** Không bảo đảm nhất quán; cần backup API/procedure thích hợp.

**“Flow phát dữ liệu mới là một lý do tự động tạo POST.”** Sai. Room Flow phục vụ quan sát state, không phải nguồn sinh business event.

**“Mạng có tín hiệu tốt tức là đã đồng bộ.”** Sai. Cần backend ACK đúng operation.

**“Tăng retry không giới hạn sẽ giúp queue hết kẹt.”** Sai. Có thể tăng tải, hao pin và không sửa được validation/auth/conflict.

## 26. Quy trình triển khai cho sản phẩm

### 26.1. Quy trình 16 bước

1. **Liệt kê những nghiệp vụ được phép thực hiện offline**, và những thao tác buộc cần xác nhận online ngay.
2. **Định nghĩa lời hứa LocalSaved và Synced** theo business contract, cùng thông báo UI.
3. **Thiết kế schema/domain version** cho draft, attachment, aggregate và outbox.
4. **Định nghĩa identity của một thao tác**: operation ID, account/tenant, payload snapshot/digest, revision.
5. **Thiết kế DB transaction** lưu domain mutation + operation atomically.
6. **Thiết kế optimistic concurrency local** bằng expectedRevision và affected rows.
7. **Thiết kế state machine** Pending/InFlight/RetryScheduled/UnknownOutcome/NeedsAuth/Conflict/Completed.
8. **Thêm claim/lease/recovery/fencing**, không gọi network trong transaction.
9. **Xây backend idempotency/reconciliation** ràng buộc key, scope, payload và business receipt.
10. **Phân loại lỗi/retry policy**, tôn trọng Retry-After và tránh nhiều tầng retry độc lập.
11. **Thiết kế dependencies** và thứ tự theo aggregate; xác định quy tắc coalescing/cancel.
12. **Tích hợp scheduler theo OS**: WorkManager trên Android, BackgroundTasks/background URLSession khi phù hợp trên iOS.
13. **Tích hợp auth/tenant** để không gửi nhầm operations khi chuyển tài khoản hoặc offline lâu.
14. **Thiết kế file attachment lifecycle**, checksum, cleanup và resumable upload.
15. **Lập migration/backup/retention policy** cho queue và payload nhiều phiên bản.
16. **Test crash windows và giám sát vận hành**, không chỉ kiểm thử happy path.

### 26.2. Checklist kiến trúc

- [ ] Có kho bền vững cho mỗi operation cần tiếp tục sau process death.
- [ ] Domain write và enqueue commit trong cùng transaction khi chúng thuộc một ý định.
- [ ] Operation ID được tạo một lần, ổn định qua retry.
- [ ] Payload snapshot không bị đổi sau khi có thể đã gửi.
- [ ] Account/tenant scope có mặt ở record và query/worker.
- [ ] Có local revision, expected server version hoặc tương đương theo contract.
- [ ] Có trạng thái UnknownOutcome cho write không rõ kết quả.
- [ ] Có version/digest của payload cho migration và idempotency.
- [ ] Có claim/lease/fencing hoặc cơ chế điều phối tương đương.
- [ ] Có đường phục hồi operation InFlight sau crash.
- [ ] Có dependency gating và handling khi predecessor terminal.
- [ ] Coalescing/cancel chỉ theo điều kiện replay safety được xác định.
- [ ] Lỗi terminal không bị retry vô hạn.
- [ ] Backend idempotency ràng buộc key + scope + payload + retention.
- [ ] ACK chỉ đánh dấu Synced cho version phù hợp.

### 26.3. Checklist Android/iOS

- [ ] Android WorkManager được tạo sau commit hoặc có startup rescan.
- [ ] Unique work policy không để tồn tại wake-up gap kéo dài.
- [ ] WorkManager constraints là tín hiệu điều kiện, không phải bảo đảm thành công.
- [ ] Coroutine cancellation không được hiểu là rollback server.
- [ ] Room/SQLite transaction kiểm tra bằng real DB test.
- [ ] iOS repository dùng persistent transaction, không chỉ Swift actor RAM.
- [ ] BGTaskScheduler có expiration/cancellation/checkpoint phù hợp.
- [ ] Background URLSession gắn transfer task với durable operation.
- [ ] Không hứa scheduler sẽ chạy đúng vào một thời điểm cụ thể.
- [ ] Multiple scenes, process restart và foreground/background được test.

### 26.4. Checklist dữ liệu và vận hành

- [ ] Payload chứa PII được bảo vệ theo threat model, không log thô.
- [ ] Không lưu token/refresh token trong hàng đợi.
- [ ] Outbox account A không bao giờ được gửi bằng credential B.
- [ ] File/URI reference tồn tại đủ lâu hoặc có recovery rõ.
- [ ] App update giữ và giải mã được pending operations của version cũ.
- [ ] Không dùng destructive migration cho dữ liệu chưa đồng bộ.
- [ ] Backup/restore xét WAL, file attachments và khóa mã hóa.
- [ ] Có telemetry oldest pending age, attempts, conflict và lease reclaim.
- [ ] Có UX giải quyết NeedsAuth/NeedsReview/Conflict.
- [ ] Có test timeout sau commit, ACK cũ, double claim và process death.

## 27. Bài tập thực hành

### Bài tập 1 — Phân biệt ý định cần queue và state UI

Ứng dụng Field Inspection có sáu tình huống:

~~~text
A. Người dùng gõ một chữ vào ô ghi chú
B. Người dùng bấm "Lưu trên thiết bị"
C. Người dùng bấm "Hoàn tất phiếu" khi không có mạng
D. Compose recompose vì đổi font
E. Người dùng thêm ảnh và yêu cầu upload về server
F. Người dùng mở lại danh sách phiếu đã cache
~~~

Hãy phân loại tình huống nào chỉ thuộc UI state, tình huống nào cần local commit, và tình huống nào cần tạo **durable operation**. Nêu một lý do vì sao không được enqueue một thao tác server cho mỗi recomposition.

### Bài tập 2 — Crash giữa hai ghi không nguyên tử

Một repository thực hiện:

~~~text
1. UPDATE draft EQ-204 revision=8 -> commit
2. INSERT outbox operation X
~~~

Giả sử process chết ngay sau bước 1. Điều gì xảy ra khi app mở lại? Hãy viết lại bằng một transaction để bảo vệ bất biến **local write + outbox**.

### Bài tập 3 — Thiết kế một operation record

Thiết kế các field tối thiểu cho một thao tác:

~~~text
Loại:          SUBMIT_INSPECTION
Phiếu:          EQ-204
Tài khoản:      technician-17
Tenant:         ORG-A
Local revision: 8
Đang offline
~~~

Field nào dùng chống duplicate? Field nào dùng bảo vệ tenant? Field nào dùng đảm bảo một retry không vô tình gửi nội dung revision 9? Tại sao không lưu access token trong operation?

### Bài tập 4 — Bài toán at-least-once và idempotency

Client gửi operation X ba lần. Backend nhận cả ba request:

~~~text
Request 1: X, payload P -> commit
Request 2: X, payload P -> duplicate
Request 3: X, payload P -> duplicate
~~~

Hãy giải thích số **network attempts** và số **business effects** mong đợi. Nếu request 3 dùng payload Q khác P nhưng vẫn key X, backend nên phản ứng ra sao?

### Bài tập 5 — Claim hai worker

Hai workers đọc cùng operation X đang Pending:

~~~text
T0: Worker A SELECT X
T1: Worker B SELECT X
T2: A UPDATE X -> IN_FLIGHT
T3: B UPDATE X -> IN_FLIGHT
~~~

Hãy viết điều kiện WHERE để chỉ một lệnh UPDATE thành công, và nêu vì sao chỉ kiểm tra state trong RAM là không đủ.

### Bài tập 6 — Lease hết hạn và callback cũ

~~~text
T0: A claim X, leaseGeneration=3
T1: Lease hết hạn, B claim X, leaseGeneration=4
T2: B nhận ACK, commit Completed
T3: A nhận callback timeout, muốn mark RetryScheduled
~~~

Hãy thiết kế **fencing condition** ngăn A ghi đè kết quả của B. Backend có còn cần idempotency không?

### Bài tập 7 — Tính backoff và số lần thử

Cho policy:

~~~text
baseDelay=400 ms
maxDelay=3.000 ms
maxAttempts=6 (bao gồm lần đầu)
~~~

Hãy tính các delay danh nghĩa cho năm lần thất bại đầu và nêu số khoảng chờ tối đa nếu request luôn thất bại. Nếu **full jitter**, mốc thứ ba có thể chọn giá trị trong khoảng nào?

### Bài tập 8 — Retry-After vượt budget foreground

Ứng dụng GET hoặc POST có backend idempotency, nhận:

~~~text
HTTP 429
Retry-After: 120
Local jitter: 1.500 ms
maxBackoffDelay: 8.000 ms
Foreground budget còn: 25 giây
~~~

Client được thử lại sau 8 giây không? Nếu công việc phải sống qua lúc app đóng, cần lưu thông tin gì và đưa sang scheduler thế nào?

### Bài tập 9 — Backend đã commit nhưng ACK bị mất

Backend đã tạo phiếu EQ-204 từ operation X, nhưng mạng làm mất response. Client khởi động lại và thấy X chưa Completed.

Hãy vẽ chuỗi **lookup/retry dùng cùng X**, mô tả trạng thái UI trước và sau ACK, và giải thích hậu quả nếu client tạo operation Y mỗi lần timeout.

### Bài tập 10 — Local revision mới hơn ACK

~~~text
T0: op-X gửi revision 8
T1: user lưu revision 9, tạo op-Y
T2: backend ACK X/revision 8
~~~

Hãy viết SQL cập nhật trạng thái Synced **có điều kiện revision**. Sau T2, operation X và Y nên ở phase nào? Có được báo phiếu hiện tại đã Synced không?

### Bài tập 11 — Server trả conflict

~~~text
Outbox X: expectedServerVersion=S12
Server:   revision hiện tại đã S13
Response: HTTP 412
~~~

Hãy thiết kế hướng xử lý có kiểm soát: cập nhật phase X, tải snapshot mới, so sánh thay đổi và tạo operation mới nếu merge hợp lệ. Tại sao retry X với cùng ETag không giải quyết xung đột?

### Bài tập 12 — Dependency graph

Cho:

~~~text
CREATE-1 -> UPLOAD-2 -> ATTACH-3 -> SUBMIT-4
UPDATE-5 cho phiếu khác
~~~

Hãy trả lời:

1. Nếu CREATE-1 chưa Completed, operation nào được phép gửi?
2. Nếu UPLOAD-2 rơi vào NeedsReview, ATTACH-3/SUBMIT-4 ra sao?
3. UPDATE-5 có thể chạy song song không?
4. Làm sao phát hiện một chu trình phụ thuộc?

### Bài tập 13 — Coalescing không an toàn

Có:

~~~text
X: UPDATE notes="A", revision 8, state=IN_FLIGHT
Y: UPDATE notes="AB", revision 9, state=PENDING
~~~

Một lập trình viên muốn sửa payload của X thành “AB” và xóa Y để giảm số request. Hãy giải thích vì sao nguy hiểm. Có tình huống nào có thể compact X/Y an toàn không, và cần chứng minh điều gì?

### Bài tập 14 — Hủy sau khi đã gửi

Người dùng bấm **“Ngừng gửi”** khi POST X đã rời thiết bị, nhưng response chưa về. Hãy phân biệt:

- Cancel coroutine/URLSession task.
- Hủy pending operation chưa gửi.
- Rollback transaction local.
- Thu hồi business effect đã commit trên server.

Nếu server đã nhận X nhưng response bị mất, UI nên nói gì thay vì “Đã hủy hoàn toàn”?

### Bài tập 15 — Ảnh và crash recovery

App lưu ảnh IMG-91 20 MB:

~~~text
1. Ghi file tạm
2. Chuyển thành file quản lý
3. Insert attachment metadata + outbox
4. Worker upload
~~~

Process chết sau bước 2 nhưng trước bước 3. Khi mở lại, cần làm gì? Vì sao database transaction không tự xóa file mồ côi? Nếu URI gốc từ Photo Picker đã hết quyền đọc, worker phải phản ứng thế nào?

### Bài tập 16 — Android WorkManager wake-up gap

Worker W đã đọc hết pending và sắp trả Result.success(). Ngay lúc đó người dùng tạo operation Z; app gọi **enqueueUniqueWork(KEEP)** nhưng Work W vẫn active nên request mới không được enqueue.

Hãy đề xuất ít nhất hai đường **reconciliation** để Z không kẹt vô thời hạn, và cho biết WorkManager có bảo đảm chạy đúng thời điểm đến hạn hay không.

### Bài tập 17 — iOS nhiều scene và background

Trên iPad:

~~~text
Scene A: tạo operation X
Scene B: nhìn thấy outbox X
BGTask: được chạy khi app background
~~~

Hãy xác định owner của durable state, cách tránh hai runner cùng commit X, và vì sao Swift actor/Task.sleep không đủ thay persistent store/BackgroundTasks. Nếu BGTask hết thời gian, những dữ liệu nào cần được checkpoint?

### Bài tập 18 — Chuyển tài khoản trong lúc offline

Tài khoản A/ORG-A có ba phiếu Pending. Người dùng logout rồi login tài khoản B/ORG-B. Hãy mô tả:

- Có được đổi tenant_id của ba operation sang B không?
- Worker cần kiểm tra những gì trước gửi?
- Phương án UI cho người dùng xem lại dữ liệu A?
- Policy retention và bảo mật nào cần được xác định?

### Bài tập 19 — Nâng cấp schema/payload khi còn hàng đợi

Ứng dụng bản cũ lưu payload v1 của SUBMIT nhưng bản mới yêu cầu trường category bắt buộc; dữ liệu v1 không chứa category.

Hãy thiết kế migration/compatibility, cách xử lý dữ liệu không thể suy ra, và test cần chạy trước release. Có nên dùng destructive migration để làm ứng dụng không crash?

### Bài tập 20 — Thiết kế kế hoạch kiểm thử có fault injection

Lập ít nhất mười ca test có **Given–When–Expect** cho:

- Atomic draft/outbox commit.
- Duplicate local operation ID.
- Hai worker claim cùng row.
- Lease hết hạn và callback muộn.
- HTTP 429/503/422/412.
- Backend commit rồi mất ACK.
- File ảnh crash.
- Process death.
- Account switch.
- Migration payload cũ.

Phân biệt **unit/reducer test**, **SQLite integration test**, **backend contract test** và **thiết bị Android/iOS thực**. Điều kiện PASS phải chỉ ra dữ liệu trong DB/backend, không chỉ “không crash”.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** A/D thuộc UI state, không tự tạo network operation; B cần local commit tùy policy; C cần local commit + outbox atomically nếu được phép offline; E cần lưu metadata/file và operation upload bền vững; F là đọc dữ liệu cache, không tự tạo write. Recomposition có thể lặp, không phải một business event.

**Bài 2:** Nếu crash giữa hai commit, revision 8 tồn tại nhưng không có dấu hiệu cần gửi. Đặt UPDATE draft và INSERT X trong một DB transaction; nếu INSERT lỗi, cả hai rollback.

**Bài 3:** Operation ID chống replay trùng; account/tenant + authorization kiểm soát scope; payload snapshot/digest + localRevision=8 giữ chính xác dữ liệu gửi; state/attemptCount/nextAttemptAt phục vụ retry; không lưu access token vì token có thể hết hạn, bị thu hồi và bị lộ qua DB/backup.

**Bài 4:** Có 3 HTTP attempts nhưng chỉ **1 business effect** khi backend idempotency đúng. X/P được trả lại receipt; X/Q khác phải bị từ chối theo hợp đồng, không thay payload cũ âm thầm.

**Bài 5:** UPDATE X SET state='IN_FLIGHT' WHERE operation_id=X AND state='PENDING' (cùng điều kiện đến hạn/scope). Chỉ affectedRows=1 mới gửi. RAM snapshot của A/B đều có thể thấy Pending.

**Bài 6:** Conditional UPDATE có WHERE operation_id=X AND lease_generation=expected AND lease_owner=runner, kèm phase thích hợp. A với version 3 không được ghi sau khi B claim version 4. Backend idempotency vẫn cần vì cả A/B có thể đã gửi mạng.

**Bài 7:** Delay danh nghĩa lần lượt **400, 800, 1.600, 3.000, 3.000 ms**, tối đa 5 khoảng chờ cho maxAttempts=6. Full jitter ở mốc thứ ba nằm trong **[0, 1.600] ms**.

**Bài 8:** Không gửi sau 8 giây vì server yêu cầu ít nhất 120 giây. Foreground budget chỉ 25 giây; dừng/cất nextAttemptAt và operation identity bền vững, scheduler chạy sau khi có cơ hội mà không hứa đúng giây.

**Bài 9:** Giữ X cùng payload và tenant; lookup hoặc retry X theo backend contract. Trong lúc chưa rõ outcome, UI báo đang xác minh/chờ đồng bộ, không Synced. Sau ACK hợp lệ mới Completed/Synced đúng revision. Key Y mới có thể tạo phiếu trùng.

**Bài 10:** UPDATE draft SET sync_state='SYNCED' WHERE id=:id AND account_id=:accountId AND tenant_id=:tenantId AND local_revision=:ackedRevision. X Completed; Y Pending/InFlight theo diễn biến; revision 9 chưa được xác nhận nên không báo Synced.

**Bài 11:** 412 là confirmed conflict, không phải lỗi mạng. Mark X Conflict, tải S13 và đối chiếu, merge theo business rule rồi tạo operation Y với expectedServerVersion=S13 nếu được phép. Retry X trên S12 tiếp tục xung đột.

**Bài 12:** UPLOAD/ATTACH/SUBMIT chờ prerequisites; UPDATE-5 của phiếu khác có thể chạy độc lập trong giới hạn; cycle detection bằng DFS/kiểm tra topology hoặc sequence model. Khi UPLOAD-2 NeedsReview, các dependent ops không được tự chạy.

**Bài 13:** X đã InFlight nên server có thể đã nhận payload A dưới key X. Đổi thành AB cùng key làm hỏng idempotency và phiên bản. Chỉ compact những operations **được chứng minh chưa từng sent** và có semantics an toàn, với transaction cập nhật dependency/receipt phù hợp.

**Bài 14:** Cancel network task không rollback server; Cancelled Pending chưa gửi có thể chặn attempt mới; rollback DB chỉ có thể nếu DB transaction chưa commit; undo trên server cần operation/API bù riêng. Nếu outcome chưa rõ, UI cần thông báo chờ xác minh.

**Bài 15:** Sau crash giữa file và DB, file IMG-91 có thể mồ côi; quét/đối soát theo retention, xóa khi chắc không tham chiếu. SQLite transaction không bao trùm filesystem. Nếu URI hết quyền, NeedsReview hoặc cho chọn lại, không retry network vô hạn.

**Bài 16:** Rescan ở cuối Worker kèm bảo đảm scheduling phù hợp, rescan khi app resume/start, hoặc lịch reconciliation định kỳ phù hợp; tránh KEEP gap. WorkManager không bảo đảm chạy đúng thời điểm tuyệt đối.

**Bài 17:** Persistent database/repository giữ outbox; conditional claim/lease/fencing ngăn hai runner ghi state sai, backend idempotency chống double effect. Actor không tồn tại qua process death. Checkpoint operation/attempt/nextAttemptAt/lease/transfer mapping theo policy khi BGTask bị dừng.

**Bài 18:** Không đổi tenant của outbox A sang B. Worker chỉ dùng credential đúng principal, nếu thiếu thì NeedsAuth/Paused. UI phải cô lập dữ liệu A, giải thích cách giữ/xóa/xuất theo policy; retention/backup/PII phải được định nghĩa.

**Bài 19:** Giữ decoder/adapter v1 hoặc migration có thông tin đủ; nếu category không thể suy ra, NeedsReview và yêu cầu user bổ sung, không tự bịa. Test từ schema cũ với pending operation thực. Không destructive migration cho dữ liệu chưa đồng bộ.

**Bài 20:** DB integration test chứng minh atomicity/conditional UPDATE/lease; backend contract test chứng minh idempotency/ACK/version; unit test kiểm tra classification/state transitions/backoff; device test chứng minh process restart, WorkManager/BGTask, file permissions. Mọi ca đều đọc lại state và đếm business effects.

</details>

## 28. Tài liệu tham khảo và hướng mở rộng

Các nguồn sau hữu ích khi áp dụng bài học vào những phiên bản Android/iOS và driver thực tế:

1. **Android Developers — WorkManager overview:** https://developer.android.com/topic/libraries/architecture/workmanager
2. **Android Developers — Room persistence library:** https://developer.android.com/training/data-storage/room
3. **Android Developers — Save data in a local database using Room:** https://developer.android.com/training/data-storage/room
4. **Apple Developer — BackgroundTasks:** https://developer.apple.com/documentation/backgroundtasks
5. **Apple Developer — URLSession:** https://developer.apple.com/documentation/foundation/urlsession
6. **SQLite — Transactions:** https://www.sqlite.org/lang_transaction.html
7. **SQLite — Write-Ahead Logging:** https://www.sqlite.org/wal.html
8. **HTTP Semantics (RFC 9110):** https://www.rfc-editor.org/rfc/rfc9110

Khi tra tài liệu, hãy đối chiếu **phiên bản thư viện Room (2.x/3.x), WorkManager, Android API level, iOS deployment target và hợp đồng backend** của dự án. API cụ thể có thể thay đổi, nhưng những invariant **atomic local write, stable operation ID, server idempotency, conditional ACK, crash recovery và account isolation** vẫn là trọng tâm.

### Những câu hỏi nên mang vào buổi thiết kế hệ thống

- **Business contract:** Người dùng được phép làm gì hoàn toàn offline? Thao tác nào cần server xác nhận trước?
- **Server API:** Có idempotency key/lookup, precondition version, response 202 bất đồng bộ và TTL receipt không?
- **Reliability:** Nếu app chết sau local commit nhưng trước enqueue Worker, ai đánh thức queue?
- **Concurrency:** Nếu hai runners claim cùng một operation hoặc một runner trả callback muộn, fencing hoạt động ra sao?
- **Data integrity:** File ảnh, draft, outbox và ack có những ranh giới transaction nào?
- **Security:** Operation thuộc account/tenant nào? Khi logout/restore hoặc đổi account sẽ xử lý gì?
- **Observability:** Hệ thống có đo được *oldest pending age*, những operation mắc conflict và việc gửi trùng đã bị chặn không?
- **Lifecycle:** Android/iOS có thể tạm dừng hay trì hoãn công việc trong trường hợp nào? UX có hứa quá khả năng nền tảng không?

## Tổng kết

**Ghi dữ liệu ngoại tuyến bằng hàng đợi thao tác bền vững là cách biến ý định của người dùng thành một cam kết có thể khôi phục**, thay vì đặt hy vọng vào một coroutine, Swift Task hoặc HTTP request đang chạy. Thiết kế cốt lõi là **commit dữ liệu cục bộ và outbox cùng một transaction**, mỗi operation có **ID, snapshot, version và account/tenant scope ổn định**. Worker phải **claim có điều kiện, quản lý lease, retry có kiểm soát, phục hồi sau crash và tôn trọng phụ thuộc**, còn backend phải có **idempotency, authorization, version conflict và acknowledgment** đủ mạnh để xử lý tình huống server đã commit nhưng client mất response. Khi có nhiều bản sửa hoặc các ảnh đính kèm, **ACK của version cũ không được đánh dấu bản mới là Synced**, và file storage cần cơ chế nhất quán riêng ngoài SQLite transaction. Trên Android và iOS, **WorkManager, BackgroundTasks và background URLSession** giúp tận dụng những cơ hội chạy nền mà hệ điều hành cho phép; chúng **không hứa chạy đúng thời điểm hay tự thay thế kho bền vững**. Một hệ thống offline-first đáng tin cậy phải đồng thời đúng về **data integrity, trải nghiệm người dùng, bảo mật phiên/tenant, migration, quan sát vận hành và kiểm thử lỗi có chủ đích** — để người dùng tiếp tục làm việc khi mất mạng mà không nhận những lời hứa “Đã lưu” hoặc “Đã đồng bộ” sai sự thật.
