# Optimistic update và cơ chế hoàn tác khi máy chủ từ chối

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **optimistic update** (cập nhật lạc quan) trong ứng dụng mobile offline-first, phân biệt với **optimistic concurrency control** (điều khiển đồng thời lạc quan).
2. Mô tả vì sao UI có thể hiển thị thay đổi trước khi server xác nhận, nhưng không được coi đó là **thành công cuối cùng**.
3. Thiết kế vòng đời thao tác từ **ý định người dùng → lưu cục bộ → hiển thị tạm → gửi mạng → xác nhận/từ chối/không rõ kết quả → đối chiếu**.
4. Phân biệt phản hồi server **từ chối chắc chắn** với timeout/mất kết nối **chưa biết server đã commit hay chưa**; không rollback tùy tiện khi kết quả chưa xác định.
5. Thiết kế cơ chế **hoàn tác/rollback**, giữ bản nháp để sửa, xử lý conflict và cập nhật từ **canonical server response**.
6. Dùng **server snapshot + pending operation overlay** để tránh bản rollback cũ ghi đè chỉnh sửa mới và ngăn lỗi phản hồi đến sai thứ tự.
7. Áp dụng **version/ETag, If-Match, operation ID và idempotency key** để giải quyết cạnh tranh cập nhật, retry và khôi phục sau process death.
8. Xây dựng local repository và **outbox** bền vững với Room/SQLite, Flow, WorkManager trên Android và persistent store, Swift concurrency, URLSession trên iOS.
9. Thiết kế UX dễ hiểu và có khả năng tiếp cận: trạng thái **đã lưu trên máy**, **đang đồng bộ**, **đã xác nhận**, **bị từ chối**, **cần giải quyết xung đột**.
10. Viết test tình huống rollback, offline, account switching, lỗi quyền, timeout sau commit, nhiều cập nhật nối tiếp và tác vụ nền bị dừng.

**Bối cảnh:** Bài thuộc chương **Thiết kế ngoại tuyến**, mô-đun **MOBILE_APPLICATION_DEVELOPMENT**. Mô-đun hướng đến phát triển, kiểm thử và phát hành ứng dụng Android/iOS, xử lý SDK gốc, vòng đời, quyền, lưu ngoại tuyến và background work, đồng thời xem xét khi nào giải pháp đa nền tảng phù hợp.

**Ứng dụng xuyên suốt — FieldReports:** Nhân viên kiểm tra công trình chỉnh tên báo cáo, bổ sung ghi chú, gắn nhãn ưu tiên và đôi khi yêu cầu phê duyệt. Ứng dụng hỗ trợ lưu bản nháp khi offline, đồng bộ sau khi có mạng, có thể bị hệ điều hành dừng giữa chừng. Một người có thể sử dụng hai thiết bị hoặc đổi tài khoản.

**Thông điệp chính:** Optimistic update là một **lời hứa tạm thời của giao diện**, không phải bằng chứng server đã chấp nhận. Khi server từ chối, ứng dụng phải **đối chiếu trạng thái, bỏ hiệu ứng tạm không hợp lệ và giữ công sức người dùng trong giới hạn an toàn**; khi không rõ kết quả, phải xác minh thay vì “hoàn tác chắc chắn”.

## 1. Tình huống đầu tiên: màn hình đã đổi nhưng server từ chối

Người dùng An mở báo cáo R-104 có tên ban đầu “Kiểm tra khu A”:

1. An sửa tên thành “Kiểm tra khu A — bổ sung”.
2. UI đổi ngay để thao tác thấy nhanh.
3. Ứng dụng lưu ý định cập nhật vào cơ sở dữ liệu cục bộ.
4. Worker gửi PATCH tới server.
5. Server từ chối vì report đã bị người quản lý khóa.

Nếu UI vẫn giữ tiêu đề mới và báo “Đã cập nhật thành công”, người dùng sẽ hiểu sai trạng thái nghiệp vụ. Nhưng nếu app chỉ khôi phục tiêu đề cũ rồi xóa mọi thứ An vừa gõ, trải nghiệm cũng kém và có thể làm mất công việc.

**Thiết kế đúng hơn:**

- Dữ liệu đã được server chấp nhận vẫn giữ nguyên.
- Hiệu ứng “đã cập nhật trên server” của thao tác bị từ chối được **rút lại**.
- Nội dung người dùng đã nhập có thể được giữ dưới dạng **bản nháp chưa áp dụng**, nếu chính sách dữ liệu cho phép.
- UI giải thích lý do, cung cấp hành động phù hợp: xem bản mới nhất, sao chép ghi chú, yêu cầu quyền hoặc sửa lại.
- Không tự retry thao tác đã bị từ chối vĩnh viễn.

~~~mermaid
sequenceDiagram
    actor U as An
    participant UI as Mobile UI
    participant DB as Local DB
    participant W as Sync worker
    participant S as Server
    U->>UI: Đổi title R-104
    UI->>DB: Lưu operation OP-1
    DB-->>UI: Local commit OK
    UI-->>U: Hiển thị title mới + Chờ đồng bộ
    W->>S: PATCH R-104 (OP-1)
    S-->>W: 403 REPORT_LOCKED / 409 domain conflict
    W->>DB: OP-1 = REJECTED, giữ draft nếu được phép
    DB-->>UI: Recompute view từ server snapshot
    UI-->>U: Khôi phục title đã xác nhận + thông báo
~~~

**Chú ý:** Mã status HTTP phụ thuộc hợp đồng API. Trạng thái report đã khóa có thể dẫn đến `403`, `409` hoặc một mã domain khác. Client nên đọc **machine-readable error code** chứ không suy luận từ HTTP status duy nhất.

## 2. Optimistic UI khác optimistic concurrency

Hai khái niệm thường cùng xuất hiện nhưng giải quyết hai việc khác nhau.

| Khái niệm | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Optimistic UI update** | Phản hồi nhanh, không phải chờ mạng mới hiển thị thay đổi | An sửa tên, màn hình cập nhật ngay với nhãn pending |
| **Optimistic concurrency control** | Ngăn ghi đè thay đổi người khác khi cùng sửa dữ liệu | PATCH kèm `If-Match` dựa trên ETag/version |
| **Local-first persistence** | Giữ thao tác qua offline, process death và restart | Lưu payload snapshot + operation ID trong Room/SQLite |
| **Idempotency** | Retry cùng ý định không tạo thêm hiệu ứng | Gửi cùng operation ID/key sau timeout |
| **Reconciliation** | Đối chiếu sự thật server với local/pending state | Tải version mới rồi xác định phần còn áp dụng được |
| **Compensating action** | Tạo thao tác nghiệp vụ mới để đảo một hiệu ứng đã commit | Gửi lệnh hủy phê duyệt khi chính sách cho phép |

Có thể có **optimistic UI** mà không có version check: trường hợp này dễ làm mất cập nhật của người khác. Ngược lại, một form có thể chờ server xác nhận rồi mới hiển thị thay đổi nhưng vẫn dùng `If-Match` để chống xung đột.

### 2.1. Ba lớp “sự thật” phải phân biệt

1. **Confirmed server state:** dữ liệu server đã chấp nhận theo phiên bản xác định.
2. **Local pending intent:** những thao tác người dùng đã lưu trên máy, chưa có xác nhận cuối cùng.
3. **Rendered optimistic state:** kết quả hiển thị bằng cách áp các intent hợp lệ lên confirmed state.

Không nên dùng cùng một cột `status = "success"` cho cả ba.

## 3. Khi nào nên cập nhật lạc quan?

| Thao tác | Có nên optimistic? | Vì sao |
| --- | --- | --- |
| Đổi tiêu đề bản nháp | Thường có thể | Dễ thể hiện trạng thái chờ, dễ sửa và có bản nháp |
| Đánh dấu đã đọc | Thường có thể, tùy API | Tác dụng phụ nhỏ, có thể đồng bộ/đối chiếu |
| Thêm ghi chú cá nhân | Có thể, nếu được phép lưu offline | Cần giữ bản người dùng viết khi bị conflict |
| Gắn nhãn ưu tiên | Có thể, nếu domain cho phép | Có cách revert hoặc báo lỗi rõ |
| Xóa tài nguyên không thể khôi phục | Thận trọng | Khó hoàn tác; cần xác nhận hoặc workflow riêng |
| Phê duyệt báo cáo có giá trị pháp lý | Thường **không hiển thị là đã duyệt** trước ack | Quyền, audit, quy tắc nghiệp vụ và chữ ký |
| Thanh toán/chuyển tiền | Không coi đã thanh toán khi chưa xác nhận | Side effect khó đảo, cần idempotency và trạng thái riêng |
| Upload ảnh lớn | Có thể hiển thị thumbnail local/pending | Không đánh dấu attachment đã có trên server trước ack |
| Chỉnh quyền người dùng | Cần rất thận trọng | Rủi ro an ninh; server là điểm quyết định |

**Nguyên tắc:** Tính khả nghịch, chi phí sai lệch, quyền truy cập, tính nhạy cảm và khả năng khôi phục quyết định mức optimistic. Không phải mọi thao tác “nhanh hơn” đều nên làm optimistic.

### 3.1. Lựa chọn theo mức rủi ro

- **Optimistic full display:** hiển thị giá trị dự kiến kèm trạng thái pending.
- **Optimistic preview only:** xem trước thay đổi nhưng vẫn có nhãn “chưa áp dụng”.
- **Pessimistic commit:** chỉ thay trạng thái nghiệp vụ sau server xác nhận.
- **Hybrid:** lưu edit draft ngay trên thiết bị, nhưng trạng thái phê duyệt/khóa vẫn chờ server.

Với FieldReports, có thể optimistic cho **nội dung biên bản** nhưng không optimistic cho **quyết định phê duyệt**.

## 4. Mô hình thời gian: từ ý định đến kết quả cuối

~~~mermaid
stateDiagram-v2
    [*] --> EDITING
    EDITING --> ACCEPTING: Người dùng xác nhận sửa
    ACCEPTING --> LOCAL_COMMITTED: Transaction local thành công
    ACCEPTING --> LOCAL_FAILED: Lưu máy thất bại
    LOCAL_COMMITTED --> PENDING: Vẽ optimistic overlay
    PENDING --> SENDING: Worker gửi operation
    SENDING --> CONFIRMED: Server commit + ack hợp lệ
    SENDING --> REMOTE_UNKNOWN: Timeout / mất response
    SENDING --> REJECTED: Server từ chối rõ ràng
    SENDING --> CONFLICT: Version mismatch
    SENDING --> RETRYABLE: Lỗi tạm / rate limit
    RETRYABLE --> SENDING: Backoff, cùng operation
    REMOTE_UNKNOWN --> RECONCILING: Tra trạng thái / retry an toàn
    RECONCILING --> CONFIRMED: Tìm thấy server result
    RECONCILING --> SENDING: Retry cùng key khi được phép
    REJECTED --> REVIEW_DRAFT: Bỏ overlay, giữ nội dung nếu được phép
    CONFLICT --> REVIEW_DRAFT: Tải phiên bản mới + so sánh
    REVIEW_DRAFT --> EDITING: Người dùng quyết định sửa tiếp
    CONFIRMED --> [*]
~~~

`LOCAL_COMMITTED` không đồng nghĩa `CONFIRMED`. Đó là hai mốc khác nhau.

### 4.1. “Rollback” có ít nhất ba nghĩa

- **UI rollback:** ngừng hiển thị hiệu ứng optimistic chưa được xác nhận.
- **Local transaction rollback:** trả một transaction cục bộ chưa commit về trạng thái cũ khi write thất bại.
- **Business compensation:** tạo thao tác mới để đảo một hành động **đã commit trên server**.

Ba thao tác không thay thế nhau. `ROLLBACK` trong database local không hủy một HTTP request đã đến server.

## 5. Định nghĩa trạng thái nên đủ rõ để không nói dối người dùng

| Trạng thái | Điều đã biết | Gợi ý thông điệp |
| --- | --- | --- |
| `EDITING` | Chưa commit ý định local | “Đang chỉnh sửa” |
| `LOCAL_SAVING` | Đang lưu vào storage | “Đang lưu trên thiết bị…” |
| `LOCAL_FAILED` | Chưa lưu được | “Chưa lưu được thay đổi” |
| `PENDING_SYNC` | Lưu máy thành công, chưa có ack server | “Đã lưu trên thiết bị · Chờ đồng bộ” |
| `SENDING` | Có HTTP attempt đang chạy | “Đang đồng bộ…” |
| `REMOTE_UNKNOWN` | Có thể server đã nhận/commit, chưa có ack | “Đang xác minh kết quả” |
| `RETRY_SCHEDULED` | Lỗi có thể thử lại | “Sẽ thử lại khi có kết nối” |
| `CONFIRMED` | Có xác nhận của server | “Đã đồng bộ” |
| `REJECTED` | Server từ chối dứt khoát theo contract | “Thay đổi chưa được chấp nhận” |
| `CONFLICT` | Phiên bản/điều kiện không khớp | “Có thay đổi mới, cần xem lại” |
| `NEEDS_AUTH` | Phiên không đủ điều kiện xác thực | “Cần đăng nhập lại để đồng bộ” |
| `NEEDS_PERMISSION` | Người dùng không còn quyền | “Bạn không có quyền áp dụng thay đổi này” |

Màu/icon có thể bổ trợ nhưng không được là tín hiệu duy nhất. Thông báo “Đã lưu” cần phân biệt **lưu trên thiết bị** và **lưu trên server**.

## 6. Tại sao chỉ lưu oldValue để rollback lại dễ sai?

Giả sử server title ban đầu là **A**:

~~~text
T0: confirmed server title = "A"

T1: user đổi A → B
    OP1 giữ oldValue=A, UI=B

T2: user đổi B → C
    OP2 giữ oldValue=B, UI=C

T3: server từ chối OP1
    code sai: title = OP1.oldValue = A

Kết quả: UI mất thay đổi C của OP2.
~~~

Một cách khác cũng sai:

~~~text
T1: user A → B, OP1 pending
T2: server gửi snapshot mới D từ thiết bị khác
T3: OP1 bị từ chối
T4: app khôi phục oldValue A
~~~

Server thật đang là **D**, nhưng app lại đưa UI về **A**.

**Kết luận:** Khôi phục snapshot cũ của một request có thể **ghi đè dữ liệu mới**, làm mất ý định người dùng hoặc phủ nhận cập nhật từ thiết bị khác.

## 7. Mô hình an toàn hơn: server snapshot + optimistic overlay

Dùng hai kho thông tin có trách nhiệm khác nhau:

~~~text
SERVER SNAPSHOT (đã xác nhận):
    reportId
    serverRevision / ETag
    title = "A"
    serverUpdatedAt

OUTBOX / PENDING OPERATIONS:
    OP1: SetTitle("B")
    OP2: SetTitle("C")

RENDERED VIEW:
    applyPendingOps(serverSnapshot, OP1, OP2)
    => title = "C", syncBadge = PENDING
~~~

Khi OP1 bị từ chối:

1. Không sửa `serverSnapshot` thành A một cách cưỡng bức.
2. Gắn OP1 là `REJECTED`; ghi lý do.
3. Đánh giá OP2 còn hợp lệ độc lập hay phụ thuộc OP1.
4. Nếu OP2 độc lập và policy cho phép, render overlay từ snapshot + OP2.
5. Nếu OP2 phụ thuộc revision/ý nghĩa của OP1, chuyển `BLOCKED_BY_PARENT` hoặc `CONFLICT`, yêu cầu rebase.
6. Giữ bản nội dung OP1 dưới dạng draft nếu được phép, tránh xóa không thể phục hồi.

~~~mermaid
flowchart TD
    S["Confirmed server snapshot"] --> PROJ["Projection / reducer"]
    P["Pending operations có thứ tự"] --> PROJ
    PROJ --> UI["Rendered optimistic state + sync status"]
    ACK["Server ack có version"] --> S
    REJECT["Definitive rejection"] --> P
    REJECT --> R["Loại/chặn overlay không hợp lệ"]
    R --> PROJ
~~~

### 7.1. Không áp dụng overlay khi business permission đã rõ ràng bị từ chối

Sau một `403` đáng tin cậy, không giữ giao diện như thể server đã áp dụng. Có thể giữ dữ liệu dưới **draft riêng** hoặc màn hình “thay đổi chưa gửi được” tùy chính sách, nhưng nhãn phải phản ánh sự thật.

### 7.2. Khi nào cần base snapshot tại thời điểm thao tác?

Có thể lưu:

- `baseRevision`/ETag để server phát hiện conflict;
- `baseValue` để hiển thị diff trước/sau;
- `desiredValue` để giữ ý định của người dùng.

`baseValue` hữu ích để so sánh, **không phải nguồn sự thật để overwrite** mọi lúc rollback.

## 8. Định danh ý định: operation ID khác request ID

| ID | Đối tượng | Quy tắc |
| --- | --- | --- |
| `localReportId` | Báo cáo local | Ổn định khi app restart |
| `serverReportId` | Resource server | Chỉ có khi được ánh xạ/xác nhận |
| `operationId` | Một thay đổi logic như SetTitle(B) | Sinh một lần khi chấp nhận ý định |
| `idempotencyKey` | Key API dedup các lần gửi cùng ý định | Giữ nguyên qua retry theo contract |
| `httpAttemptId` | Một lần gửi HTTP | Có thể đổi mỗi attempt |
| `baseRevision` / ETag | Phiên bản server mà người dùng đã thấy | Gắn với command snapshot |
| `clientDraftId` | Bản nháp UX | Có thể sống lâu hơn operation bị từ chối |
| `accountId` / `tenantId` | Phạm vi danh tính và dữ liệu | Không đổi tùy tiện khi retry |

**Sai:** Trong `catch IOException` sinh operationId mới rồi gửi lại. Nếu server đã commit lần đầu nhưng response thất lạc, request sau có thể tạo hiệu ứng khác.

**Đúng:** Một ý định được lưu cùng ID và payload ổn định, mọi retry của nó giữ cùng ID/key. **Một ý định đã được người dùng chỉnh sửa sau conflict** có thể trở thành operation mới và phải có key mới.

## 9. Local transaction là ranh giới đầu tiên

Nếu UI optimistic ngay nhưng local database chưa commit, process death sẽ khiến người dùng thấy đã sửa rồi mất dữ liệu.

### 9.1. Thứ tự an toàn

1. Người dùng hoàn tất/chấp nhận một edit.
2. Validate local schema/định dạng.
3. Sinh `operationId`.
4. Chụp `payloadSnapshot` và `baseRevision`.
5. Trong **một local transaction**, ghi command/outbox và dữ liệu projection cần thiết.
6. Khi transaction thành công, báo **“Đã lưu trên thiết bị”**.
7. Projection theo dõi DB để hiển thị optimistic state.
8. Worker gửi command khi điều kiện cho phép.

**Có thể** cập nhật UI tức thời trước khi local commit nếu thiết kế có trạng thái `LOCAL_SAVING` và rollback đúng khi lưu thất bại; nhưng **không được báo đã lưu thành công** trước commit.

~~~mermaid
sequenceDiagram
    actor U as User
    participant UI as UI
    participant Repo as Repository
    participant DB as Local DB
    participant Worker as Sync worker
    U->>UI: Edit title B
    UI->>Repo: acceptIntent(SetTitle B)
    Repo->>DB: Transaction: persist OP1 + context
    DB-->>Repo: COMMIT local OK
    Repo-->>UI: LocalSaved(OP1)
    UI-->>U: Title B, badge Chờ đồng bộ
    Worker->>DB: Load OP1
    Worker->>Worker: Send/retry under account context
~~~

### 9.2. Nếu local storage đầy

Không xóa bản nháp cũ và không chuyển `SYNCED`. Cần giữ input người dùng trên màn hình còn sống, báo “Chưa lưu được”, cho thử lại hoặc xuất dữ liệu theo chính sách.

## 10. Thiết kế schema local

Ví dụ với Android Room hoặc SQLite/Core Data tương đương:

~~~text
server_reports:
  account_id
  tenant_id
  report_id
  server_revision
  server_etag
  title
  notes
  authoritative_updated_at

pending_mutations:
  operation_id
  account_id
  tenant_id
  report_id
  kind: SET_TITLE | SET_NOTES | SET_PRIORITY
  payload_snapshot
  base_revision_or_etag
  created_at
  order_index
  state
  attempts
  last_error_code
  depends_on_operation_id (nếu có)
  idempotency_key

rejected_drafts:
  draft_id
  operation_id
  account_id
  tenant_id
  saved_user_input
  rejection_reason
  review_status
~~~

Các trường `last_error_code` hoặc `errorType` chỉ giữ mã lỗi an toàn; **không lưu token, request body bí mật ngoài payload nghiệp vụ đã được bảo vệ hay raw server stack trace vào log**.

### 10.1. Unique constraints và thứ tự

- Unique `operation_id` trong phạm vi thích hợp.
- Có chỉ số phục vụ tìm mutation theo `(account, tenant, report, state)`.
- Thứ tự `order_index` hoặc sequence phải được định nghĩa **bền vững**, không dựa chỉ vào thời điểm đồng hồ thiết bị.
- Một mutating command phải gắn `baseRevision` khi endpoint dùng optimistic concurrency.
- Với lệnh phụ thuộc, phải biết **parent operation**.
- Trạng thái cần transition có điều kiện để hai worker không cùng nhận một operation không kiểm soát.

## 11. Android: các kiểu dữ liệu và trạng thái mutation

Ví dụ Kotlin/Room, một số thành phần do ứng dụng phải định nghĩa:

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

enum class MutationState {
    PENDING,
    SENDING,
    REMOTE_UNKNOWN,
    RETRY_SCHEDULED,
    ACKED,
    REJECTED,
    CONFLICT,
    NEEDS_AUTH,
    BLOCKED_BY_PARENT
}

@Entity(
    tableName = "server_reports",
    primaryKeys = ["accountId", "tenantId", "reportId"]
)
data class ServerReportEntity(
    val accountId: String,
    val tenantId: String,
    val reportId: String,
    val serverEtag: String,
    val title: String,
    val notes: String
)

@Entity(
    tableName = "pending_mutations",
    indices = [
        Index(value = ["accountId", "tenantId", "reportId"]),
        Index(value = ["idempotencyKey"], unique = true)
    ]
)
data class PendingMutationEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val tenantId: String,
    val reportId: String,
    val kind: String,
    val payloadJson: String,
    val baseEtag: String,
    val idempotencyKey: String,
    val orderIndex: Long,
    val state: String,
    val lastErrorCode: String?
)
~~~

**Lưu ý:** `state: String` giúp đoạn ngắn dễ đọc; production nên dùng converter hoặc typed enum có migration. `orderIndex` cần bộ cấp số có giao dịch. Unique index trên `idempotencyKey` giả định key được sinh duy nhất trong toàn local DB; nếu contract scope theo tenant, có thể chọn index ghép đúng phạm vi.

### 11.1. Vì sao không tạo cột `isSynced: Boolean` duy nhất?

Một boolean không biểu diễn được:

- Server từ chối;
- Conflict cần người dùng;
- Timeout có outcome chưa rõ;
- Thiếu quyền/phiên;
- Task đang gửi;
- Retry scheduled;
- ACK đã đến nhưng local transaction chưa commit.

Một state machine có kiểm soát dễ kiểm thử và ít làm sai UI hơn.

## 12. Android Kotlin: nhận thao tác và commit vào outbox

Giả sử repository đã có DAOs và `AppDatabase`, cùng hàm serialize payload:

~~~kotlin
import androidx.room.withTransaction
import java.util.UUID

data class SetTitlePayload(
    val title: String
)

class ReportMutationRepository(
    private val db: AppDatabase,
    private val reportDao: ReportDao,
    private val mutationDao: MutationDao
) {
    suspend fun requestTitleChange(
        accountId: String,
        tenantId: String,
        reportId: String,
        desiredTitle: String
    ): String {
        require(desiredTitle.isNotBlank())

        val operationId = UUID.randomUUID().toString()

        db.withTransaction {
            val server = reportDao.requireServerSnapshot(
                accountId, tenantId, reportId
            )
            val nextOrder = mutationDao.nextSequence(
                accountId, tenantId, reportId
            )

            mutationDao.insert(
                PendingMutationEntity(
                    operationId = operationId,
                    accountId = accountId,
                    tenantId = tenantId,
                    reportId = reportId,
                    kind = "SET_TITLE",
                    payloadJson = encodePayload(
                        SetTitlePayload(desiredTitle)
                    ),
                    baseEtag = server.serverEtag,
                    idempotencyKey = operationId,
                    orderIndex = nextOrder,
                    state = MutationState.PENDING.name,
                    lastErrorCode = null
                )
            )
        }

        return operationId
    }
}
~~~

**Các lớp/DAO/hàm `AppDatabase`, `ReportDao`, `MutationDao`, `nextSequence`, `encodePayload` là thành phần ứng dụng phải triển khai.** Đây là ví dụ minh họa transaction và payload snapshot, không phải một dự án Room chạy độc lập.

### 12.1. Transaction còn cần bảo đảm điều gì?

- `nextSequence` phải cấp số đúng khi nhiều coroutine đồng thời tạo edit.
- Có thể phải chặn/coalesce edit trùng ở use case/UI theo domain.
- Tại thời điểm nhận command, backend snapshot và quyền có thể đã cũ; vì thế **local validation không thay server validation**.
- Không tự coi việc insert outbox là server đã chấp nhận.
- Không sinh operation mới trong sync worker khi retry.

## 13. Android Kotlin: projection bằng Flow thay vì mutate/undo trực tiếp

Một cách nhìn dễ kiểm soát:

~~~kotlin
data class RenderedReport(
    val title: String,
    val notes: String,
    val syncState: String
)

fun applyOverlays(
    server: ServerReportEntity,
    operations: List<PendingMutationEntity>
): RenderedReport {
    var title = server.title
    var hasPending = false

    for (op in operations.sortedBy { it.orderIndex }) {
        val state = MutationState.valueOf(op.state)

        val showInOptimisticView = state in setOf(
            MutationState.PENDING,
            MutationState.SENDING,
            MutationState.REMOTE_UNKNOWN,
            MutationState.RETRY_SCHEDULED
        )
        if (!showInOptimisticView) continue

        if (op.kind == "SET_TITLE") {
            val payload: SetTitlePayload =
                decodeSetTitle(op.payloadJson)
            title = payload.title
            hasPending = true
        }
    }

    return RenderedReport(
        title = title,
        notes = server.notes,
        syncState = if (hasPending) "PENDING_SYNC" else "CONFIRMED"
    )
}
~~~

**Hàm `decodeSetTitle` phải được định nghĩa bởi serializer của dự án.** Một app thực thường cần hiển thị đồng thời `CONFLICT`/`REJECTED` banner và `draft` riêng, không chỉ chuỗi `PENDING_SYNC`.

`Flow` của Room có thể quan sát:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine

fun observeRenderedReport(
    serverFlow: Flow<ServerReportEntity>,
    mutationsFlow: Flow<List<PendingMutationEntity>>
): Flow<RenderedReport> =
    combine(serverFlow, mutationsFlow) { server, ops ->
        applyOverlays(server, ops)
    }
~~~

### 13.1. Lợi ích khi server từ chối

- Server snapshot **không đổi tùy tiện**.
- Mutation bị chuyển `REJECTED` sẽ không còn áp vào projection.
- Mutation mới hơn, nếu độc lập, có thể vẫn được áp.
- Nếu còn draft, UI hiển thị trong khu vực “Thay đổi chưa được chấp nhận”.
- Process restart sẽ reconstruct projection từ local DB, không cần nhớ một oldValue chỉ nằm trong RAM.

## 14. Rejection xử lý thế nào khi có nhiều pending operations?

Giả sử:

~~~text
Confirmed server:
  title="A", notes="N0", ETag="v7"

Pending:
  OP1 SetTitle("B")
  OP2 SetNotes("N1")
  OP3 SetTitle("C")
~~~

Nếu OP1 bị từ chối vì title không hợp lệ, OP2 có thể độc lập. OP3 có thể là intent sửa tiếp title và cần xem nó có phụ thuộc OP1 hay không.

Một policy hợp lý:

1. Đánh dấu OP1 là `REJECTED`, giữ desiredTitle B trong bản nháp lỗi nếu cần.
2. Không dùng `oldValue=A` ghi đè notes N1 hoặc title C.
3. Nếu OP2 chỉ thay notes và server có thể chấp nhận độc lập, gửi theo trình tự/ETag mới.
4. Nếu OP3 dựa vào title B hoặc cùng baseEtag cũ, chuyển sang kiểm tra/rebase trước khi gửi.
5. Recompute optimistic view từ server snapshot + những operations được phép.
6. Thông báo **chính xác operation nào bị lỗi**; không dùng banner chung “mọi thay đổi thất bại” nếu chỉ OP1 bị từ chối.

### 14.1. Dependency graph

~~~mermaid
flowchart LR
    S["Server snapshot v7"] --> O1["OP1: SetTitle B"]
    S --> O2["OP2: SetNotes N1"]
    O1 --> O3["OP3: SetTitle C nếu phụ thuộc"]
    O1 -- "Rejected" --> STOP["Block/rebase OP3"]
    O2 --> CONT["OP2 có thể tiếp tục theo policy"]
~~~

**Không mặc định mọi operations là độc lập**; với approve/submit, quan hệ phụ thuộc có thể rất nghiêm ngặt.

## 15. HTTP request: ETag/If-Match và Idempotency-Key giải quyết khác nhau

Ví dụ API giả định:

~~~http
PATCH /api/reports/R-104 HTTP/1.1
Host: reports.example.org
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "revision-7"
Idempotency-Key: "e4df5b25-8a37-4df2-b165-4a57a21dc2d8"

{"title":"Kiểm tra khu A — bổ sung"}
~~~

- `If-Match` yêu cầu server chỉ áp patch khi resource version/ETag **phù hợp**.
- `Idempotency-Key` theo hợp đồng server giúp retry cùng operation **không tạo lại hiệu ứng**.
- `Authorization` để xác thực caller; server vẫn phải kiểm tra **quyền trên R-104**.
- Payload phải ổn định cho cùng key.
- Header key là **ví dụ theo contract của API giả định**; cú pháp quoting phải đúng tài liệu endpoint thật.

### 15.1. Tại sao chỉ dùng ETag là chưa đủ?

Giả sử server commit OP1 nhưng response mất. Client retry cùng `If-Match: "revision-7"`; resource đã lên revision 8 nên có thể nhận `412` dù **chính OP1 là tác nhân đã commit**.

Nếu server hỗ trợ idempotency, backend có thể lookup operation ID/key và trả kết quả đã ghi. Nếu không, client cần **reconciliation theo operationId hoặc canonical resource**. Không được kết luận chỉ từ `412` rằng attempt 1 chưa bao giờ thành công.

### 15.2. Tại sao chỉ dùng idempotency cũng chưa đủ?

Hai thiết bị gửi hai operation khác nhau với hai keys khác nhau nhưng cùng base version. Cả hai đều có thể được server coi là lệnh hợp lệ nếu không có concurrency control, dẫn đến ghi đè thay đổi người khác.

**Kết hợp** idempotency với version/precondition và domain authorization theo thiết kế.

## 16. Xử lý HTTP status: phân biệt từ chối chắc chắn và chưa biết kết quả

| Kết quả | Ý nghĩa có thể có | Chính sách cơ bản |
| --- | --- | --- |
| `200/204` cùng server revision/ETag | Thao tác đã được server chấp nhận theo contract | Commit canonical snapshot + ACK local |
| `202 Accepted` | Server đã nhận, chưa chắc đã xử lý xong | Theo dõi operation status; **chưa CONFIRMED** |
| `400/422` validation | Payload không hợp lệ chắc chắn theo contract | REJECTED; giữ draft, gợi ý sửa |
| `401` | Chưa xác thực/hết phiên | NEEDS_AUTH; refresh/re-auth phù hợp |
| `403` | Không có quyền hoặc policy từ chối | NEEDS_PERMISSION/REJECTED, không retry mù |
| `404` | Resource không tồn tại hoặc bị ẩn | Reconcile, xử lý deleted/revoked |
| `409` | Domain conflict, hoặc in-progress/idempotency conflict | Dựa vào machine error code |
| `412` | Precondition `If-Match` không thỏa | Conflict/reconcile, nhưng vẫn xét timeout/replay trước đó |
| `429` | Rate limit | Giữ command, retry theo `Retry-After`/backoff |
| `500/502/503/504` | Lỗi server/gateway; effect có thể đã xảy ra | UNKNOWN hoặc RETRYABLE theo API, giữ operation ID |
| Socket reset/timeout | Không nhận được phản hồi | `REMOTE_UNKNOWN`, **không khẳng định server chưa commit** |
| App bị OS kill | Không biết attempt đến đâu | Khôi phục outbox và đối chiếu |

**Cảnh báo:** `409`, `422`, `403` ở các API khác nhau có semantics cụ thể khác nhau. Đừng phân loại “rollback” chỉ theo mã mà không xem hợp đồng endpoint, response body và business error code đáng tin.

### 16.1. Mẫu lỗi có cấu trúc

~~~json
{
  "type": "https://reports.example.org/problems/report-locked",
  "title": "Report cannot be modified",
  "status": 409,
  "code": "REPORT_LOCKED",
  "reportId": "R-104"
}
~~~

Đây là ví dụ contract tương tự Problem Details, **không phải cấu trúc chuẩn bắt buộc**. Mobile code nên ưu tiên `code`/`type` ổn định thay vì parse chuỗi tiếng Anh trong `title` hoặc `detail`.

## 17. Khi nào được rollback ngay?

**Có thể rút lại optimistic overlay** sau khi nhận kết quả **từ chối chắc chắn** có bằng chứng phù hợp:

- Server trả `REPORT_LOCKED` và xác định không áp thay đổi.
- Server trả validation error, thao tác không được commit.
- Server xác nhận user không còn quyền ghi.
- Server trả version conflict và API xác định thao tác không được áp.

**Không nên rollback chắc chắn** chỉ vì:

- Connection timeout sau khi đã gửi request.
- App đi vào nền hoặc Activity bị hủy.
- `CancellationException` tại client.
- SDK ném lỗi do response parsing sau khi server có thể đã xử lý.
- Người dùng đóng màn hình khi request đã đi ra.
- Gateway trả lỗi mà downstream có thể đã commit.

**Tiền đề:** rollback UI khác với hủy side effect remote. Chỉ khi server contract chứng minh không có hiệu ứng mới được kết luận remote không thay đổi.

### 17.1. Khi server báo `403` sau token hết hạn

Không tự chuyển command sang tài khoản khác. Có thể:

- Yêu cầu login lại đúng account;
- Xác minh membership hiện tại;
- Nếu vẫn bị từ chối, chuyển `NEEDS_PERMISSION` và giữ draft theo chính sách;
- Chỉ cho gửi lại sau quyền/policy đã thay đổi và command vẫn hợp lệ.

## 18. Timeout sau server commit: trường hợp quan trọng nhất

~~~mermaid
sequenceDiagram
    participant App as Mobile
    participant API as API
    participant DB as Server DB
    App->>API: PATCH OP1 key K, If-Match v7
    API->>DB: Update title B + store K outcome
    DB-->>API: COMMIT v8
    Note over API,App: Response bị mất
    App--xAPI: Transport timeout
    Note over App: Kết quả remote KHÔNG RÕ
    App->>API: Retry cùng key K hoặc query operation
    API->>DB: Lookup operation K
    DB-->>API: Đã commit → report v8
    API-->>App: Canonical result v8
    App->>App: ACK OP1 + cập nhật snapshot
~~~

**Sai:** Ngay khi timeout, hiển thị “Thay đổi đã bị máy chủ từ chối” và dùng `oldValue` để xóa bản đang chỉnh.

**Đúng:** Trạng thái tạm `REMOTE_UNKNOWN` hoặc “Đang xác minh”. Dựa vào operation ID/key hoặc API trạng thái để biết server có áp lệnh không. Nếu server không hỗ trợ idempotency, cần một chiến lược reconciliation cẩn thận; không bảo đảm tự giải quyết hoàn toàn mọi unknown outcome.

### 18.1. Retry có kiểm soát

- Giữ nguyên operation ID, key và payload của **cùng ý định**.
- Có retry/backoff và tổng ngân sách thử.
- Xem xét `Retry-After`.
- Nếu key hết hạn trên server, cần đối chiếu bằng version/domain operation identity.
- Không rebase thành thao tác mới trước khi biết thao tác cũ có thể đã commit.
- Không spam thông báo thất bại ở mỗi attempt.

## 19. Backend: precondition, quyền và transaction

Một backend xử lý lệnh sửa nên:

1. Xác thực principal và tenant membership.
2. Kiểm tra policy sửa R-104.
3. Nếu có idempotency key, lookup trong phạm vi đã xác minh; xử lý replay đúng contract.
4. Xác minh version/ETag hoặc invariant tương ứng.
5. Validate payload.
6. Commit update + operation outcome atomically theo storage được dùng.
7. Trả canonical result với version/ETag mới.
8. Với side effect downstream, dùng outbox/inbox và dedup phù hợp.

~~~sql
-- Pseudocode SQL cho resource có version nguyên tăng.
UPDATE reports
SET title = :new_title,
    revision = revision + 1
WHERE tenant_id = :verified_tenant
  AND id = :report_id
  AND revision = :base_revision;
~~~

Nếu số hàng update bằng 0, cần phân biệt report bị xóa, không có quyền hay version conflict bằng các kiểm tra phù hợp, **không tiết lộ dữ liệu tenant khác**.

**Lưu ý:** SQL trên chỉ minh họa compare-and-set resource. Idempotency ledger, transaction, input validation và authorization cần được triển khai bổ sung; không tự cho rằng UPDATE này bảo vệ cả hiệu ứng bên thứ ba.

### 19.1. Idempotency key không phải credential

Key dùng để định danh thao tác không cấp quyền. Khi trả outcome đã cache, server vẫn phải xác minh caller/tenant và không lộ report của account khác.

## 20. Xung đột 409/412: rebase hay đưa người dùng chọn?

Giả sử:

~~~text
Server v7:
    title = "Kiểm tra khu A"
    priority = NORMAL

Thiết bị 1 (An):
    đổi title thành "Kiểm tra khu A — bổ sung"
    baseRevision = v7

Thiết bị 2:
    đổi priority thành HIGH
    server lên v8

OP1 của thiết bị 1 gửi If-Match v7
    → 412 Precondition Failed
~~~

Điều này **không nhất thiết là xung đột semantic**: thay đổi title và priority có thể kết hợp được. Nhưng thiết bị 1 không được cứ gửi lại lệnh với version mới mà không kiểm tra policy và dependency.

### 20.1. Quy trình rebase có kiểm soát

1. Chuyển OP1 sang `CONFLICT`.
2. Lấy canonical server snapshot v8 đã được authorized.
3. So sánh `base=v7`, `local intent` và `remote=v8`.
4. Nếu field độc lập và domain cho phép, có thể chuẩn bị **một operation mới** với baseVersion v8.
5. **Không tái sử dụng key cũ cho payload/base mới** nếu hợp đồng key ràng buộc payload.
6. Nếu cùng field thay đổi hoặc có workflow phức tạp, hiển thị diff để người dùng chọn.
7. Chỉ retry operation cũ khi đó thật sự là retry của **cùng ý định/payload** và server cho phép.

### 20.2. Ba-way merge

~~~text
Base v7:
  title = "A"
  priority = NORMAL

Local desired:
  title = "B"
  priority = NORMAL

Remote v8:
  title = "A"
  priority = HIGH

Candidate merged:
  title = "B"
  priority = HIGH
~~~

Khi cả local và remote đều sửa **title** khác nhau, cần quy tắc merge do nghiệp vụ quyết định. Không mặc định last-write-wins theo thời gian thiết bị; đồng hồ có thể sai và nghiệp vụ có thể không cho phép mất nội dung.

## 21. Hoàn tác không đồng nghĩa “undo” sau khi server đã chấp nhận

Nếu OP1 chưa gửi và chỉ nằm ở local:

- Có thể xóa/hủy OP1 theo transaction local nếu chưa có consumer nào gửi và dependency an toàn.
- Recompute projection, có thể xem là **local undo**.
- Với local draft chưa đồng bộ, người dùng có thể sửa tiếp mà chưa cần tạo lệnh remote.

Nếu OP1 **đã gửi nhưng outcome chưa rõ**:

- Hủy coroutine không chứng minh server hủy transaction.
- Không xóa outbox và quên operation identity.
- Đánh dấu ý định undo, đối chiếu outcome cũ rồi xử lý tiếp.

Nếu OP1 **đã commit server**:

- Muốn đảo thay đổi thường cần **compensating command** mới với quyền, version và idempotency riêng.
- Server có thể từ chối lệnh bù vì report đã LOCKED hoặc domain không cho hoàn tác.
- Không thể đơn giản gọi “rollback remote” khi lịch sử nghiệp vụ đã có audit/event/notification.

### 21.1. Ví dụ thao tác “Đã duyệt”

Người dùng bấm Phê duyệt, server đã ký/ghi audit và phát thông báo. Nút Undo trên mobile không thể **xóa mọi hệ quả**. Nếu nghiệp vụ hỗ trợ thu hồi phê duyệt, đó là **một workflow mới**, không phải sửa một boolean cục bộ.

## 22. Server canonical response là nguồn hợp nhất

Sau khi backend chấp nhận edit, server có thể:

- Chuẩn hóa title (trim, normalize);
- Ghi timestamp server;
- Tăng revision;
- Áp default/domain fields;
- Từ chối một số field hoặc tự biến đổi theo policy;
- Trả representation rút gọn.

Vì vậy ACK handler không chỉ:

~~~text
operation.state = ACKED
~~~

mà cần:

~~~text
BEGIN LOCAL TRANSACTION
    validate operation belongs to account/tenant/report
    validate response corresponds to operation
    update confirmed snapshot to canonical server outcome
    mark command ACKED
    update mapping/revision and remove overlay
COMMIT
~~~

**Không ghi đè snapshot mới hơn bằng response cũ.** Với version số tăng đơn điệu theo resource, có thể đối chiếu thứ tự; với ETag opaque, cần xác minh quan hệ thứ tự qua server hoặc tuần tự hóa các lệnh, không so sánh từ điển chuỗi ETag.

### 22.1. Nếu có pending edits sau ACK

Ví dụ OP1 SetTitle(B) đã được ack, OP2 SetTitle(C) còn pending. Lúc local commit OP1:

- Confirmed snapshot có title B;
- OP1 không còn overlay;
- OP2 tiếp tục overlay title C;
- UI vẫn hiển thị C nhưng có nhãn pending;
- Không nhấp nháy B rồi C khi Flow emit giữa hai update trong một transaction.

## 23. Android Kotlin: cập nhật ACK và REJECT trong local transaction

Ví dụ các hàm DB wrapper đơn giản; production phải kiểm tra state transition, account, version và order:

~~~kotlin
import androidx.room.withTransaction

suspend fun applyAcceptedTitle(
    db: AppDatabase,
    mutationDao: MutationDao,
    reportDao: ReportDao,
    op: PendingMutationEntity,
    confirmedTitle: String,
    confirmedEtag: String
) {
    db.withTransaction {
        val current = reportDao.requireServerSnapshot(
            op.accountId, op.tenantId, op.reportId
        )

        // ETag là opaque; production phải dùng phiên bản có thứ tự
        // hoặc cơ chế tuần tự hóa để ngăn response cũ ghi đè mới.
        // Không so sánh ETag bằng phép so sánh chuỗi.

        reportDao.updateCanonicalTitle(
            accountId = op.accountId,
            tenantId = op.tenantId,
            reportId = op.reportId,
            title = confirmedTitle,
            etag = confirmedEtag
        )
        mutationDao.markAcked(op.operationId)
    }
}

suspend fun applyDefinitiveRejection(
    db: AppDatabase,
    mutationDao: MutationDao,
    draftDao: DraftDao,
    op: PendingMutationEntity,
    reason: String
) {
    db.withTransaction {
        draftDao.preserveRejectedInput(
            operationId = op.operationId,
            accountId = op.accountId,
            tenantId = op.tenantId,
            reportId = op.reportId,
            payloadJson = op.payloadJson,
            reasonCode = reason
        )
        mutationDao.markRejected(op.operationId, reason)
    }
}
~~~

**Quan trọng:** `current` trong ví dụ minh họa nơi cần kiểm tra snapshot; cần triển khai guard chống stale ACK thực tế trước khi update. Không dùng ví dụ này như implementation hoàn chỉnh của race control. Các DAO là interface do dự án định nghĩa.

### 23.1. Vì sao giữ rejected draft?

An đã gõ một đoạn ghi chú dài nhưng server từ chối vì report khóa. Dù không được coi đó là nội dung đã sync, app có thể:

- Giữ dưới dạng draft riêng, gắn nguyên nhân và account;
- Cho copy text nếu chính sách cho phép;
- Cho người dùng yêu cầu mở lại report;
- Xóa theo chính sách retention/quyền nếu nội dung không được giữ.

**Rollback hiệu ứng UI không nhất thiết xóa ý định người dùng.**

## 24. Android WorkManager: job có thể chạy lại

~~~kotlin
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun scheduleOutboxSync(workManager: WorkManager) {
    workManager.enqueueUniqueWork(
        "fieldreports-sync",
        ExistingWorkPolicy.KEEP,
        OneTimeWorkRequestBuilder<SyncOutboxWorker>()
            .build()
    )
}
~~~

`SyncOutboxWorker` cần được triển khai trong dự án; ví dụ chỉ là lịch unique work.

**Giới hạn:**

- Unique work **không** bảo đảm một HTTP request chỉ được server xử lý một lần.
- Một worker có thể bị stop sau server commit nhưng trước local ACK.
- Lần chạy sau đọc lại outbox và retry **cùng key**.
- Có thể có hai account hoặc hai thiết bị; phải scope command và credentials.
- Worker không được cập nhật `CONFIRMED` trong `finally`.
- Khi coroutine bị hủy, không nuốt cancellation như thành công.

### 24.1. Chiến lược claim command

Nếu có nhiều consumer:

1. Claim operation theo transaction/lease hoặc quy tắc actor duy nhất.
2. Đánh dấu `SENDING` với attempt info nhưng giữ operation key.
3. Nếu process chết, state cần có recovery khi lease hết hạn.
4. Đừng để operation kẹt `SENDING` vĩnh viễn.
5. Kết quả server đi qua reducer/repository có kiểm tra generation/ownership.

## 25. Retrofit: một thao tác, một key và một precondition

~~~kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.PATCH
import retrofit2.http.Path

data class ChangeTitleRequest(val title: String)
data class ReportResponse(
    val reportId: String,
    val title: String,
    val etag: String
)

interface ReportsApi {
    @PATCH("api/reports/{id}")
    suspend fun setTitle(
        @Path("id") reportId: String,
        @Header("Authorization") auth: String,
        @Header("If-Match") baseEtag: String,
        @Header("Idempotency-Key") key: String,
        @Body request: ChangeTitleRequest
    ): Response<ReportResponse>
}
~~~

Dự án phải thống nhất `If-Match` nhận ETag đã được định dạng đúng (ví dụ `"revision-7"` có dấu nháy theo HTTP), và `Idempotency-Key` theo contract của API hiện hành. **Không tự thêm quote nếu server/vendor yêu cầu dạng khác**.

### 25.1. Nguyên tắc adapter

- Lấy `key` và `baseEtag` từ **command snapshot**.
- Không sinh UUID mới trong interceptor mỗi lần retry.
- Không lấy title mới nhất từ một form đang chỉnh sửa để gửi với key cũ.
- Không coi HTTP 2xx khi body không parse được là chắc chắn chưa commit; có thể cần reconciliation.
- Không log Authorization token, payload riêng tư hoặc response đầy đủ.

## 26. Swift/iOS: lưu mutation trước khi tạo Task gửi mạng

Trên iOS, SwiftUI `.task` hay ViewController Task thường gắn với vòng đời màn hình. Để mutation sống qua process death, cần persistent store.

~~~swift
import Foundation

enum EditState: String, Codable, Sendable {
    case pending
    case sending
    case remoteUnknown
    case retryScheduled
    case confirmed
    case rejected
    case conflict
    case needsAuthentication
}

struct SetTitleMutation: Codable, Sendable {
    let operationID: UUID
    let accountID: String
    let tenantID: String
    let reportID: String
    let baseETag: String
    let desiredTitle: String
    let createdAt: Date
    var state: EditState
}

protocol MutationStorage: Sendable {
    func insert(_ mutation: SetTitleMutation) async throws
    func mark(_ id: UUID, state: EditState) async throws
}
~~~

**Giới hạn:** Protocol trên chỉ là skeleton. Production cần một transaction ghi mutation + local draft/metadata, account/tenant constraints, error codes, versioning, recovery và implementation bằng SQLite/Core Data/SwiftData hoặc persistent store phù hợp.

### 26.1. Swift actor để tuần tự hóa ý định trong process

~~~swift
import Foundation

actor EditCoordinator {
    private let storage: any MutationStorage

    init(storage: any MutationStorage) {
        self.storage = storage
    }

    func acceptTitleEdit(
        accountID: String,
        tenantID: String,
        reportID: String,
        currentETag: String,
        desiredTitle: String
    ) async throws -> UUID {
        let operationID = UUID()
        let command = SetTitleMutation(
            operationID: operationID,
            accountID: accountID,
            tenantID: tenantID,
            reportID: reportID,
            baseETag: currentETag,
            desiredTitle: desiredTitle,
            createdAt: Date(),
            state: .pending
        )

        try await storage.insert(command)
        return operationID
    }
}
~~~

**Không kết luận actor đã thay persistent transaction:** Actor giúp serialize một số thao tác trong process, nhưng không tự chống hai process/extension hoặc khôi phục sau kill. Trong hệ thực, có thể cần DB transaction và điều khiển thứ tự ở persistence layer.

## 27. Swift URLSession: phân loại response mà không vội rollback

~~~swift
import Foundation

struct CanonicalTitle: Decodable, Sendable {
    let reportId: String
    let title: String
    let etag: String
}

enum TitleSendResult: Sendable {
    case accepted(CanonicalTitle)
    case processing
    case preconditionFailed
    case forbidden
    case invalidInput
    case retryLater
    case unknown
}

func sendTitleEdit(
    _ command: SetTitleMutation,
    accessToken: String,
    session: URLSession = .shared
) async -> TitleSendResult {
    guard let encodedID =
        command.reportID.addingPercentEncoding(
            withAllowedCharacters: .urlPathAllowed
        ),
        let url = URL(
            string: "https://reports.example.org/api/reports/"
                + encodedID
        )
    else {
        return .invalidInput
    }

    var request = URLRequest(url: url)
    request.httpMethod = "PATCH"
    request.setValue(
        "Bearer " + accessToken,
        forHTTPHeaderField: "Authorization"
    )
    request.setValue(
        "application/json",
        forHTTPHeaderField: "Content-Type"
    )
    request.setValue(
        command.baseETag,
        forHTTPHeaderField: "If-Match"
    )
    request.setValue(
        command.operationID.uuidString,
        forHTTPHeaderField: "Idempotency-Key"
    )

    struct Payload: Encodable { let title: String }
    do {
        request.httpBody = try JSONEncoder().encode(
            Payload(title: command.desiredTitle)
        )
        let (data, response) =
            try await session.data(for: request)

        guard let http = response as? HTTPURLResponse else {
            return .unknown
        }

        switch http.statusCode {
        case 200:
            guard let value = try? JSONDecoder().decode(
                CanonicalTitle.self, from: data
            ) else {
                return .unknown
            }
            return .accepted(value)
        case 202: return .processing
        case 401: return .retryLater // production: NEEDS_AUTH
        case 403: return .forbidden
        case 409, 412: return .preconditionFailed
        case 400, 422: return .invalidInput
        case 429, 503: return .retryLater
        default: return .unknown
        }
    } catch {
        return .unknown
    }
}
~~~

**Đây là skeleton transport cho một API giả định**, chưa phải client production:

- Phải validate report ID theo schema, không chỉ URL encode.
- `409` có thể không phải precondition conflict; cần **machine error code**.
- `401` cần nhánh `NEEDS_AUTH`, không đơn giản retry ngay.
- `204 No Content` có thể thành công theo API contract, ví dụ này chỉ nhận `200`.
- `202` phải poll operation status, không confirmed.
- `URLSession.data(for:)` ném khi mạng lỗi nhưng server có thể đã commit.
- `catch` cần phân biệt `CancellationError`, transport error và lỗi setup khi triển khai.
- Việc actor gọi `await` không bảo đảm response thuộc **account/session hiện tại**; cần generation check trước khi cập nhật store/UI.

## 28. iOS background processing và kết quả về muộn

- `BGTaskScheduler` cho phép đăng ký/yêu cầu công việc nền khi OS quyết định chạy; **không hứa chạy đúng giờ**.
- Background `URLSession` thích hợp cho một số file transfers; phải lưu mapping từ task sang operation ID.
- Với JSON PATCH nhỏ, không mặc định `URLSession.data(for:)` sẽ tiếp tục sau process death.
- Khi app được relaunch, đọc mutation từ persistent storage, giữ operation ID và tiếp tục reconciliation.
- SwiftUI view bị dismiss không được xóa outbox chỉ vì Task được cancel.
- Nếu server đã chấp nhận nhưng UI scene cũ không còn, repository vẫn phải xử lý ACK cho **đúng account/tenant**, còn UI hiện tại chỉ render dữ liệu có quyền.

### 28.1. Chuyển tài khoản A sang B

~~~mermaid
sequenceDiagram
    actor U as User
    participant UI as iOS/Android UI
    participant S as Session store
    participant API as API
    U->>UI: A chỉnh R-104, OP1 pending
    UI->>API: PATCH OP1 bằng token A
    U->>S: Logout A, login B
    S->>UI: Session generation thay đổi
    API-->>UI: ACK OP1 của A về trễ
    UI->>S: Kiểm tra account/tenant/generation
    S-->>UI: Không khớp với B
    UI-->>U: Không render dữ liệu A
~~~

ACK của A có thể được ghi đúng **account-scoped repository** nếu chính sách cho phép, nhưng **không** được cập nhật view/report B hay dùng token B để retry OP1.

## 29. UX khi server từ chối: giải thích, không xóa công sức

Một thiết kế UX có thể hiển thị:

~~~text
Tiêu đề đang hiển thị:
    Kiểm tra khu A

Banner:
    Thay đổi chưa được chấp nhận vì báo cáo đã bị khóa.

Thay đổi bạn đã nhập:
    Kiểm tra khu A — bổ sung

Hành động:
    [Xem bản hiện tại] [Sao chép nội dung] [Đóng]
~~~

Nếu user còn quyền ở report khác, có thể cho “Lưu thành bản nháp riêng” hoặc “Yêu cầu mở khóa” theo workflow, không tự gửi lại với account/role khác.

### 29.1. Không để lỗi kỹ thuật trở thành lỗi người dùng

- `VALIDATION_ERROR`: chỉ ra field vi phạm, giữ giá trị đã nhập.
- `REPORT_LOCKED`: giải thích thay đổi không được áp, cho xem canonical state.
- `PERMISSION_REVOKED`: không dùng từ “Sai mật khẩu”; có thể yêu cầu liên hệ người quản trị.
- `PRECONDITION_FAILED`: cho so sánh bản server với bản local.
- `REMOTE_UNKNOWN`: không nói chắc server đã từ chối.
- `RATE_LIMIT`: thông báo thử lại sau, không xóa edit.
- `LOCAL_STORAGE_FULL`: chưa lưu máy, cần xử lý dung lượng.

### 29.2. Accessibility

- Badge trạng thái cần có text, không chỉ màu đỏ/xanh.
- TalkBack/VoiceOver có thể đọc thông báo ngắn khi trạng thái **đổi quan trọng**.
- Không phát announcement liên tục với mỗi retry/backoff.
- Khi mở màn hình conflict, focus đến tiêu đề và nội dung quan trọng.
- Phân biệt “Đã lưu trên thiết bị” với “Đã đồng bộ lên máy chủ”.
- Nút “Hoàn tác” phải giải thích **đang hoàn tác bản xem trước local hay tạo lệnh bù trên server**.
- Hỗ trợ Dynamic Type/font scale, màn hình nhỏ, RTL khi có.

## 30. Kịch bản xóa và hoàn tác trong thời gian ngắn

Một số UI dùng “Undo” khi người dùng xóa một mục:

~~~text
Người dùng bấm Xóa
→ Ẩn item khỏi list (optimistic)
→ Hiển thị snackbar Undo trong một khoảng ngắn
→ Nếu chưa gửi và user Undo:
     Hủy pending delete command
     Recompute list projection
→ Nếu đã gửi hoặc server đã commit:
     Undo phải theo contract compensation/restore
~~~

**Vấn đề:** Nếu app ẩn ngay nhưng không lưu pending delete bền vững, process death có thể làm item hiện lại bất ngờ hoặc mất khả năng truy vết. Nếu server đã xóa, hủy HTTP không hoàn nguyên remote.

### 30.1. Tombstone thay vì xóa bản local ngay

Với delete cần sync:

- Lưu tombstone và operation ID trong outbox.
- Projection có thể ẩn item nhưng vẫn giữ dữ liệu cần khôi phục.
- Server từ chối → bỏ tombstone optimistic và hiển thị lại item theo canonical state.
- Server đã xóa → giữ tombstone đến lúc reconciliation/retention tương ứng.
- Undo sau server commit → workflow restore mới nếu API/domain hỗ trợ.

Cẩn thận quyền riêng tư: không giữ nội dung đã bị yêu cầu xóa lâu hơn retention cho phép.

## 31. Tối ưu hóa hàng đợi: coalesce phải hiểu nghiệp vụ

Người dùng gõ tiêu đề liên tục:

~~~text
A → AB → ABC → ABCD
~~~

Gửi bốn request ngay mỗi ký tự là tốn tài nguyên. Có thể:

1. Debounce trước khi nhận một **ý định lưu**.
2. Coalesce những pending `SetTitle` chưa gửi của cùng report theo rule.
3. Gửi final snapshot khi user xác nhận save.
4. Với bản nháp lớn, local autosave có thể ghi thường xuyên nhưng network sync theo batch.

**Tuy nhiên:**

- Không coalesce tùy tiện command **đã gửi** vì server có thể đã commit.
- Không gộp “Add quantity +1” thành “Set quantity=?” khi domain cần giữ từng event.
- Không bỏ qua một command có audit/business implication.
- Nếu OP2 phụ thuộc OP1, phải có mapping thay thế đúng.
- Khi coalesce làm đổi payload, phải dùng **operation mới/key mới** nếu key cũ đã gắn request bên ngoài.
- Nhận diện rõ **local draft saves** khác **business command đã chốt**.

## 32. Đồng thời và kết quả đến sai thứ tự

Ví dụ:

~~~text
T1: Client gửi OP1 SetTitle(B), base v7
T2: Client gửi OP2 SetTitle(C), base v7
T3: Server xử lý OP2 trước
T4: OP2 trả success, OP1 trả 412 sau
~~~

Nếu client xử lý các callback theo “đến sau thì thắng”, title có thể bị sai. Cần:

- Serialize mutations trên cùng resource khi có dependency.
- Hoặc kiểm soát version/ETag và operation order rõ.
- Không dùng `responseArrivalTime` như phiên bản dữ liệu.
- Không overwrite confirmed snapshot v9 bằng ACK cũ v8.
- Không xóa OP2 draft khi OP1 thất bại nếu OP2 vẫn còn ý nghĩa.
- Với opaque ETag, không so sánh lexical order, dùng server-defined revision hoặc sequencing.

### 32.1. Một nguồn phát ra lệnh, nhiều nguồn đọc trạng thái

Mô hình repository nên là **single source of truth** cho local projection:

~~~mermaid
flowchart TD
    UI["ViewModel / SwiftUI"] --> CMD["Use case nhận intent"]
    CMD --> DB["Local transaction + outbox"]
    DB --> FLOW["Flow / observable projection"]
    FLOW --> UI
    DB --> WORK["Worker / sync engine"]
    WORK --> API["Backend API"]
    API --> RESULT["Canonical ack / rejection / conflict"]
    RESULT --> REDUCER["Repository reducer transaction"]
    REDUCER --> DB
~~~

Tránh UI tự sửa một bản sao memory, worker sửa DB, rồi màn hình khác giữ cache riêng và tất cả tranh nhau quyết định “đã sync”.

## 33. Mạng yếu, retry và TTL của idempotency

Một operation có thể pending nhiều ngày nếu FieldReports dùng ngoài công trình không có mạng.

**Hệ quả:**

- Có thể đã được server chấp nhận nhưng response thất lạc.
- Khi retry sau lâu, idempotency key có thể hết TTL trên server.
- Resource có thể đã đổi revision hoặc bị người khác khóa.
- Quyền của người tạo có thể đã bị thu hồi.
- Cùng bản local có thể xuất hiện trên thiết bị khác với operation khác.

Giải pháp cần xem xét:

1. Giữ operation ID/domain ID ổn định.
2. Server có status lookup/reconciliation theo ID hoặc quan hệ nghiệp vụ phù hợp.
3. Nếu key cache đã hết hạn, không tự tạo request gây trùng mà chưa đối chiếu.
4. Không giữ optimistic overlay mãi như thể đã đồng bộ.
5. Khi quyền không còn, chuyển `NEEDS_PERMISSION`, không dùng account khác.
6. Nếu data quá cũ, hiển thị “Cần xem lại phiên bản mới nhất”.

**Không hứa exactly-once delivery** chỉ bằng WorkManager, URLSession hoặc một header: bản chất mạng có thể giao lại, phía server cần dedup effect theo hợp đồng.

## 34. Bảo mật: optimistic state không được vượt quyền

Đăng nhập và có quyền xem một report không bảo đảm có quyền sửa. Một số rủi ro:

- UI optimistic hiển thị “Đã duyệt” khi server từ chối vì thiếu quyền.
- Account B nhìn thấy draft A sau logout.
- Worker dùng access token B gửi pending command A.
- `tenantId` do client gửi bị server tin không kiểm tra.
- Cached server response của tenant X được render trong tenant Y.
- Bản rejected draft chứa thông tin nhạy cảm được đưa vào notification.
- Error log ghi request payload/token khi rollback.

**Bảo vệ cần có:**

- Local cache/outbox phân vùng theo account + tenant.
- Server AuthN/AuthZ cho từng resource/action.
- `sessionGeneration`/account check khi async callback về.
- Bảo vệ local storage theo phân loại dữ liệu; encrypt nếu threat model yêu cầu.
- Không log dữ liệu nhạy cảm; dùng error code và operation ID opaque có chính sách.
- Cleanup/logout theo retention và khả năng khôi phục bản nháp.

### 34.1. Đừng để optimistic quyền trở thành quyền thực

App có thể hiển thị bản nháp có dấu pending cho hành động nhạy cảm theo thiết kế, nhưng không cho UI/API **thực thi một hành động khác dựa trên trạng thái chưa được backend chấp nhận**. Ví dụ không được cho phép export “bản đã phê duyệt” chỉ vì một optimistic badge đang hiện.

## 35. Case study: nhiều chỉnh sửa, bản server mới và một từ chối

### 35.1. Dữ kiện

**Report R-104**, account A, tenant X:

~~~text
Server snapshot v7:
    title    = "Kiểm tra khu A"
    notes    = "Chưa có ghi chú"
    priority = NORMAL

Ở điện thoại:
    OP1 SetTitle("Kiểm tra khu A — bổ sung"), base v7
    OP2 SetNotes("Cần kiểm tra ảnh số 3"), base v7

Từ máy tính bảng:
    Manager cập nhật priority = HIGH, server lên v8.

Khi sync:
    OP1 được gửi với If-Match v7 → 412.
    OP2 chưa gửi.
~~~

### 35.2. Phân tích sai

~~~text
on OP1 fails:
    title = oldTitle
    notes = oldNotes
    priority = oldPriority
    clear all outbox
    show "Đã đồng bộ"
~~~

Điều này có thể:

- Mất ghi chú của OP2.
- Đưa priority về NORMAL, trái server v8.
- Xóa operation chờ.
- Thông báo sai trạng thái.
- Mất khả năng rebase.

### 35.3. Quy trình đúng hơn

1. OP1 sang `CONFLICT`, không đánh dấu đã đồng bộ.
2. Fetch canonical snapshot server v8 có `priority=HIGH`.
3. Giữ title mà An muốn sửa trong draft/conflict panel.
4. Giữ OP2 và xác định nó có thể rebase lên v8 không.
5. Nếu domain cho phép, tạo **một operation mới** cho `SetNotes` với base v8 và key mới, đồng thời đánh dấu OP2 cũ superseded **chỉ khi chắc chắn OP2 chưa được server xử lý**.
6. Cho An chọn giữ title mới của mình hay nội dung server nếu title cũng xung đột.
7. UI dùng server snapshot + pending overlays, không ghi đè priority mới.
8. Đồng bộ các operations được chấp nhận rồi render canonical result.

### 35.4. Vì sao phải lưu draft tách khỏi server snapshot?

Nếu title chưa được server chấp nhận, không được đưa nó vào confirmed snapshot. Tuy nhiên xóa hẳn title An đã gõ có thể làm mất công sức. Draft riêng cho phép hiển thị rõ ràng: **“Chưa áp dụng trên máy chủ”**.

### 35.5. Tiêu chí nghiệm thu

- Priority HIGH của server không mất.
- OP2 không bị xóa chỉ vì OP1 lỗi.
- Title bị conflict không được nói đã sync.
- Rebase dùng version mới và operation identity phù hợp.
- Không tái dùng key OP1 cho payload đã sửa khác.
- Nếu app bị kill, conflict/draft vẫn khôi phục được.
- Tài khoản B không thấy draft A.
- Server vẫn kiểm tra quyền và điều kiện nghiệp vụ.
- Không sinh hai hiệu ứng khi retry sau timeout.

## 36. Ma trận kiểm thử 40 tình huống

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **OPT01** | Edit title online, server ACK | UI optimistic trước, confirmed sau ACK |
| **OPT02** | Edit khi offline | Local commit và pending overlay sống qua offline |
| **OPT03** | Kill app sau local commit | Operation ID, payload và projection được phục hồi |
| **OPT04** | Storage full trước local commit | Không báo đã lưu; người dùng không mất input trong session |
| **OPT05** | Validation từ chối chắc chắn | Bỏ overlay, giữ draft và mã lỗi |
| **OPT06** | Report bị khóa | Không giữ badge đã sync; hướng người dùng xem bản hiện tại |
| **OPT07** | User mất quyền sửa | Rejected/needs permission; không tự retry bằng account khác |
| **OPT08** | HTTP 401 hết phiên | NEEDS_AUTH và re-auth đúng account |
| **OPT09** | HTTP 403 | Không refresh vô hạn hoặc tự tạo key mới |
| **OPT10** | HTTP 404 resource bị xóa/ẩn | Reconcile và hướng xử lý đúng policy |
| **OPT11** | HTTP 409 domain conflict | Đọc machine code, không tự coi mọi 409 giống nhau |
| **OPT12** | HTTP 412 version mismatch | Tải canonical snapshot, hiển thị diff |
| **OPT13** | HTTP 202 Accepted | Không đánh dấu CONFIRMED khi chưa có kết quả cuối |
| **OPT14** | HTTP 429 | Giữ command, retry theo backoff/Retry-After |
| **OPT15** | Timeout trước khi gửi | Retry an toàn với cùng operation |
| **OPT16** | Server commit rồi response mất | REMOTE_UNKNOWN, reconcile, không rollback chắc chắn |
| **OPT17** | Server 503 từ gateway sau downstream commit | Không suy chưa có effect; giữ key |
| **OPT18** | Retry cùng operation ID/key | Server chỉ một hiệu ứng theo contract |
| **OPT19** | Key hết TTL khi offline lâu | Reconcile tránh tạo hiệu ứng trùng |
| **OPT20** | OP1 và OP2 cùng sửa title | Không rollback OP2 khi OP1 bị từ chối |
| **OPT21** | OP1 sửa title, OP2 sửa notes | Đánh giá độc lập/dependency đúng |
| **OPT22** | ACK cũ về sau ACK mới | Không ghi đè confirmed snapshot mới |
| **OPT23** | ETag opaque | Không so sánh ETag như số hoặc chuỗi có thứ tự |
| **OPT24** | Hai thiết bị sửa cùng report | Conflict/version hoặc merge theo policy |
| **OPT25** | Remote update field độc lập | Rebase đúng, không mất thay đổi remote |
| **OPT26** | Cùng field sửa khác nhau | Hiển thị conflict/choice, không auto loss |
| **OPT27** | Undo trước khi command gửi | Hủy local command đúng transaction |
| **OPT28** | Undo khi request có thể đã commit | Không coi cancel coroutine là remote undo |
| **OPT29** | Undo sau server ACK | Tạo compensating command mới nếu domain cho phép |
| **OPT30** | Optimistic delete bị server từ chối | Bỏ tombstone, khôi phục item theo canonical data |
| **OPT31** | Worker Android bị stop/restart | Không xóa outbox, retry cùng operation |
| **OPT32** | iOS process relaunch khi pending | Persistent store khôi phục state |
| **OPT33** | A logout, B login, response A về trễ | Không render A ở UI B |
| **OPT34** | Worker A còn pending sau logout | Không dùng token B cho command A |
| **OPT35** | Server canonical title được normalize | UI nhận kết quả server, không giữ raw optimistic title như confirmed |
| **OPT36** | User gõ nhanh rồi debounce/coalesce | Không sửa payload của request đã gửi |
| **OPT37** | Data chứa PII bị rejected | Draft được bảo vệ và chỉ đúng account thấy |
| **OPT38** | TalkBack/VoiceOver gặp trạng thái lỗi | Có thông điệp rõ, không spam retry announcements |
| **OPT39** | UI xoay màn hình/scene đổi | Không mất local saved command hoặc render sai generation |
| **OPT40** | App update/migration khi có outbox | State/version/operation ID không mất, projection đúng |

### 36.1. Viết test có kiểm soát thứ tự

Dùng fake transport/barrier, repository in-memory có transaction simulation hoặc integration DB để tạo:

~~~text
A. Server commit → response bị drop
B. OP2 ACK đến trước OP1
C. Local insert thành công → process bị kill
D. App đổi account giữa network await
E. Server trả 412 → canonical snapshot mới đến
F. Worker stop → schedule lại
G. A/B cùng patch nhưng khác ETag
H. Storage full → local transaction fail
~~~

Không dùng `Thread.sleep` và hy vọng race xảy ra ngẫu nhiên; fault injection rõ ràng giúp test lặp lại ổn định.

## 37. Bài tập thực hành

### 37.1. Đề bài

Bạn phát triển **FieldReports** Android/Kotlin và iOS/Swift, offline-first, có:

- Local database và outbox để lưu title, notes, priority.
- API PATCH có authorization, `If-Match`, idempotency contract và trả canonical response.
- Hai thiết bị có thể sửa cùng một report.
- Một tài khoản có thể logout và tài khoản khác login trên cùng thiết bị.
- Process có thể bị OS kill; network có thể timeout ngay sau server commit.
- Thao tác approve là workflow nghiệp vụ cần server xác nhận; không được hiển thị như đã duyệt từ trước.

**Thiết kế ban đầu bị lỗi:**

~~~text
onTitleChanged:
    oldTitle = ui.title
    ui.title = desiredTitle
    POST /report/update
    if error:
        ui.title = oldTitle

retry:
    operationId = randomUUID()
    send again

server:
    update unconditionally
    return success

worker:
    send mutations from global queue
    use token of currently signed-in account

onHTTPTimeout:
    clear pending command
    show "Server rejected"
~~~

### 37.2. Yêu cầu

1. Chỉ ra **ít nhất 12 lỗi** thuộc UI, local state, API, concurrency, authorization và retry.
2. Phân biệt optimistic update, optimistic concurrency, idempotency và compensation.
3. Vẽ state machine từ local commit đến confirmed/rejected/conflict/unknown.
4. Thiết kế local schema cho server snapshot, pending mutation và rejected draft.
5. Giải thích vì sao không nên dùng `oldTitle` để rollback khi còn OP2.
6. Viết reducer projection áp các pending operations theo thứ tự.
7. Thiết kế transaction Room/SQLite khi nhận edit.
8. Viết adapter Retrofit gửi `If-Match` và stable idempotency key.
9. Viết Swift URLSession request cho mutation có operation ID lưu bền vững.
10. Thiết kế `403`, `409`, `412`, `422`, `429`, `202` và timeout branch.
11. Phân tích server commit thành công nhưng response mất; nêu vì sao không rollback ngay.
12. Thiết kế three-way merge với base/local/remote, có hướng giải quyết cùng field.
13. Phân biệt local undo trước gửi với compensation sau ACK.
14. Thiết kế account-scoped outbox và late result gating.
15. Viết ít nhất **20 test** từ OPT01–OPT40, gồm crash, response reordering, conflict và offline.
16. Đề xuất UX trạng thái, accessibility và release gate.

### 37.3. Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi tự giải</summary>

**Kiến trúc:** Confirmed server snapshot khác optimistic pending overlay; projection được tính từ hai nguồn. Operation ID/key/payload ổn định qua retry, local commit trước khi báo đã lưu trên máy.

**Rollback:** Server từ chối chắc chắn → loại/chặn overlay và giữ draft theo policy. Timeout/response lost → REMOTE_UNKNOWN, phải reconcile/retry an toàn, không khẳng định server đã từ chối.

**Conflict:** 409/412 theo machine code, tải canonical snapshot, rebase khi an toàn hoặc để người dùng giải quyết. Với operation rebase mới, không tái sử dụng key của request cũ khi payload khác.

**Concurrency:** Không dùng oldValue ghi đè dữ liệu mới; không để ACK cũ làm snapshot lùi revision; dependency graph bảo vệ các lệnh liên quan.

**Offline:** Room/SQLite outbox sống qua process death, WorkManager/BGTaskScheduler không bảo đảm đúng giờ hoặc exactly once. Mọi command gắn account/tenant, không dùng token B cho A.

**Undo:** Hủy local command chưa gửi khác với compensating server operation sau commit.

**Testing:** Response drop sau commit, hai pending ops, cross-device, account switching, lock/revoke, 202, 412, storage full và lifecycle.

</details>

## 38. Checklist trước khi phát hành

- [ ] Đã chọn thao tác nào đủ rủi ro thấp để optimistic; thao tác nhạy cảm chờ server.
- [ ] Phân biệt optimistic UI với optimistic concurrency.
- [ ] Không coi render thành công là server commit.
- [ ] Local commit bền vững trước nhãn “Đã lưu trên thiết bị”.
- [ ] Có server snapshot canonical riêng với pending operations.
- [ ] Có projection/reducer tái tạo được sau process death.
- [ ] Mỗi operation có ID, payload snapshot, base version/ETag và account/tenant scope.
- [ ] Retry cùng operation dùng cùng key, không sinh operation mới.
- [ ] HTTP adapter tuân thủ contract If-Match/Idempotency-Key.
- [ ] Backend xác minh AuthN/AuthZ và precondition tại điểm ghi.
- [ ] Có server idempotency/reconciliation cho timeout sau commit.
- [ ] 202, timeout, 5xx không tự bị coi là definitive rejection.
- [ ] Validation/permission/locked-state rejection được phân loại theo machine code.
- [ ] Rejected overlay không bị hiển thị như đã sync.
- [ ] Rejected draft được giữ/xóa theo chính sách và có UX rõ.
- [ ] Rollback không dùng oldValue để ghi đè các edits mới.
- [ ] Khi có nhiều pending edits, xét dependency và thứ tự.
- [ ] Conflict 409/412 được xử lý bằng refresh/rebase/choice.
- [ ] Rebase ra operation mới khi payload/base version đổi; không lạm dụng key cũ.
- [ ] ACK nhận canonical server snapshot và version.
- [ ] ACK cũ không ghi đè snapshot phiên bản mới.
- [ ] ETag opaque không được so sánh lexical order.
- [ ] Local undo và compensating remote command được phân biệt.
- [ ] Optimistic delete có tombstone/recovery phù hợp.
- [ ] WorkManager/Swift background có persistent outbox và recovery.
- [ ] Scheduler retry theo điều kiện, không spam request.
- [ ] Logout/account switch không trộn dữ liệu hoặc token.
- [ ] Pending drafts chứa PII được bảo vệ theo threat model.
- [ ] UI có nhãn “chờ đồng bộ”, “đã xác nhận”, “cần xử lý” và không chỉ dùng màu.
- [ ] TalkBack/VoiceOver có thông báo quan trọng mà không spam.
- [ ] Có test server commit nhưng response mất.
- [ ] Có test nhiều edits, ACK đảo thứ tự, conflict và merge.
- [ ] Có test process death, storage full và offline kéo dài.
- [ ] Có test 401/403, tenant isolation và permission revocation.
- [ ] Có test account A logout, B login, late callback.
- [ ] Có telemetry theo operation/error code không ghi secret/PII.
- [ ] Release gate không cho pass nếu app báo SYNCED khi chưa có ack hoặc rollback làm mất nội dung hợp lệ.

## Tài liệu tham khảo

Các tài liệu dưới đây là điểm bắt đầu để đối chiếu **API và thuật ngữ**. Khi triển khai, kiểm tra phiên bản SDK, backend contract và chính sách dữ liệu thực tế.

1. [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first).
2. [Android Developers — Data layer architecture](https://developer.android.com/topic/architecture/data-layer).
3. [Android Developers — State holders and UI state](https://developer.android.com/topic/architecture/ui-layer/stateholders).
4. [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer).
5. [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow).
6. [Android Developers — Kotlin Flow](https://developer.android.com/kotlin/flow).
7. [Android Developers — Room](https://developer.android.com/training/data-storage/room).
8. [Android Developers — Database transactions](https://developer.android.com/reference/androidx/room/RoomDatabase).
9. [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager).
10. [Android Developers — Managing work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).
11. [Android Developers — CoroutineWorker](https://developer.android.com/develop/background-work/background-tasks/persistent/threading/coroutineworker).
12. [Android Developers — Handle data and process state](https://developer.android.com/topic/libraries/architecture/saving-states).
13. [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession).
14. [Apple Developer — Swift concurrency](https://developer.apple.com/documentation/swift/concurrency).
15. [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata).
16. [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata).
17. [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
18. [Apple Developer — Background URLSession transfers](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
19. [HTTP Semantics — RFC 9110, Conditional Requests và If-Match](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1).
20. [HTTP Semantics — RFC 9110, ETag](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.8.3).
21. [Problem Details for HTTP APIs — RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html).
22. [HTTP 428 Precondition Required — RFC 6585](https://www.rfc-editor.org/rfc/rfc6585.html#section-3).
23. [HTTP 429 Too Many Requests — RFC 6585](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).
24. [OWASP API1:2023 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/).
25. [Apple Human Interface Guidelines — Feedback](https://developer.apple.com/design/human-interface-guidelines/feedback).
26. [Android Developers — Accessibility](https://developer.android.com/guide/topics/ui/accessibility).

**Ghi nhớ:** **Optimistic update giúp giao diện nhanh, không thay kết quả server.** Khi server **từ chối chắc chắn**, rút lại hiệu ứng tạm, giữ phần nhập của người dùng nếu được phép và giải thích cách xử lý. Khi **timeout hoặc mất phản hồi**, chưa biết server đã commit hay chưa: giữ operation identity và **đối chiếu**, đừng rollback mù. Với nhiều chỉnh sửa liên tiếp, mô hình **server snapshot + pending overlay + outbox bền vững** giúp tránh hoàn tác ghi đè nội dung mới. Android/iOS cần cùng một nguyên tắc: **trạng thái trung thực, thao tác có định danh, đồng bộ an toàn, quyền dữ liệu đúng tài khoản và có thể phục hồi sau lỗi**.
