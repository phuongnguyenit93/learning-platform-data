# Kiểm thử mất mạng giữa chừng, tiến trình bị kết thúc và đồng bộ lặp

## 1. Vì sao offline-first phải kiểm thử đúng thời điểm hệ thống bị gián đoạn?

Một ứng dụng di động có thể hoạt động rất tốt trên Wi-Fi ổn định nhưng sai dữ liệu khi request bị cắt giữa chừng, người dùng đóng ứng dụng, hệ điều hành thu hồi process hoặc scheduler chạy cùng công việc nhiều lần. Trong thiết kế ngoại tuyến, câu hỏi không phải chỉ là **“request có retry được không?”**, mà là:

- Thay đổi người dùng đã lưu **có tồn tại bền vững sau gián đoạn** không?
- Sau khi server nhận thao tác nhưng response bị mất, client có gửi trùng đơn/biên bản không?
- Nếu ứng dụng bị kết thúc ngay giữa một transaction, cache/read cursor và outbox có nhất quán không?
- Nếu có hai worker, hai account hoặc hai request hoàn tất sai thứ tự, **đúng chủ sở hữu và đúng revision** có được giữ không?
- UI có phân biệt **Đã lưu offline**, **Đang chờ đồng bộ** và **Đã được server xác nhận** không?
- Hệ điều hành có thực sự cho chạy lại background job trong điều kiện đang test, hay bài test chỉ mô phỏng callback?

Bài **“Kiểm thử mất mạng giữa chừng, tiến trình bị kết thúc và đồng bộ lặp”** thuộc chương **Thiết kế ngoại tuyến**, module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi phù hợp công việc thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS với SDK gốc, lifecycle, quyền truy cập, lưu trữ ngoại tuyến, background task và lựa chọn giải pháp đa nền tảng. Bài tập sử dụng Kotlin/Android với Room, Coroutines và WorkManager; Swift/iOS với URLSession, persistence và XCTest. Các endpoint và số hiệu đơn dưới đây là **dữ kiện giả định**, không phải API có sẵn ở mọi SDK.

### 1.1. Tình huống xuyên suốt

Ứng dụng giao nhận giả định **Delivery** có nhân viên **A** thuộc tổ chức `org-1`. Trên thiết bị, A hoàn tất giao đơn **73**, nhập ghi chú, chọn ảnh chứng từ và nhấn **“Lưu biên bản”** trong lúc mất mạng.

- Bản ghi local `proof-73` phải lưu được mà không đợi server.
- Outbox tạo **operation ID ổn định `op-73`** để backend chống xử lý trùng.
- Server trả biên nhận **`BB-73`** khi thao tác nghiệp vụ được commit.
- Giả sử request R1 gửi `op-73` tới server, server đã commit nhưng **response bị cắt** trước khi client nhận `BB-73`.
- Worker hoặc app được khởi chạy lại, tiếp tục `op-73`. Kết quả đúng: server chỉ có **một kết quả nghiệp vụ** cho operation đó; client cuối cùng lưu đúng receipt.
- Nhánh độc lập: A chuyển sang tài khoản **B**, B không có quyền đơn 73. Job `op-73` phải giữ chủ sở hữu A; tuyệt đối không dùng token B.
- Nhánh độc lập: màn danh sách đơn có read cache revision 7 và refresh revision 8. Response cũ không được ghi đè dữ liệu mới.

Những nhánh này là **ca kiểm thử riêng**, không mặc định xảy ra đồng thời. Để chứng minh độ bền hệ thống, cần chạy mỗi ca với fault injection đúng điểm, trạng thái đầu vào rõ, kết quả đo được.

### 1.2. Kết quả học tập

Sau bài, người học có thể:

1. Phân loại mất mạng, timeout, đóng màn hình, process death, force-stop/force-quit và OS job stop.
2. Xây **invariants** cho offline write, local read cache, server ACK, idempotency, account scope và transaction.
3. Tạo fault injection có điều khiển thay vì dựa vào `sleep` và thử vận may.
4. Kiểm thử các **cửa sổ crash** quanh lưu file, commit DB, enqueue job, request/ACK và apply read sync.
5. Phân biệt retry “ít nhất một lần” với **đúng một kết quả nghiệp vụ**, xử lý response ACK bị mất.
6. Kiểm thử Android WorkManager/Room/Kotlin Coroutines và iOS URLSession/background task/Swift Concurrency theo đúng giới hạn OS.
7. Lập ma trận test tái lập được, đủ evidence cho release Android/iOS và giải pháp đa nền tảng.

## 2. Một lỗi mạng có thể nằm ở nhiều tầng khác nhau

~~~mermaid
flowchart LR
    UI["User action"] --> L["Local DB + file staging"]
    L --> Q["Durable outbox / scheduler"]
    Q --> H["HTTP client / network"]
    H --> S["Server handler"]
    S --> D["Server transaction / idempotency"]
    D --> A["HTTP response / ACK"]
    A --> C["Client save receipt"]
    C --> V["UI observes repository"]
~~~

Từng mũi tên là một **điểm có thể bị gián đoạn**. Cắt kết nối ở các thời điểm khác nhau tạo kết quả hoàn toàn khác nhau.

| Điểm lỗi | Điều có thể đã xảy ra | Không được kết luận vội |
| --- | --- | --- |
| Trước khi lưu local | User action chưa được persist | “Đã lưu offline” nếu chưa có commit |
| Sau lưu file staging nhưng trước DB | File mồ côi, DB chưa biết nó | Có outbox hợp lệ |
| Sau DB commit trước enqueue | Outbox đã có, scheduler có thể chưa được gọi | Mất bản ghi chỉ vì chưa có work |
| Sau enqueue trước gửi HTTP | Work có thể chạy muộn hoặc lặp | Scheduler chấp nhận = server ACK |
| Request body gửi một phần | Server có thể chưa xử lý hoặc đã lưu part | Retry từ byte 0 luôn đúng |
| Server commit nhưng response mất | **Kết quả remote có thể thành công** | Timeout = server chưa nhận |
| Client nhận ACK trước lưu local | Server có receipt, client vẫn Pending | ACK chỉ tồn tại trong RAM là đủ |
| Sau client commit receipt trước UI đổi | DB đã đúng, UI có thể đang cũ | Mất thao tác vì UI chưa hiện |
| Read-sync ghi rows trước ghi cursor | Nếu không transaction, trạng thái lệch | Được phép tiếp tục cursor mới |
| Process mất khi job chạy | Worker in-memory biến mất | Job không thể được chạy lại bao giờ |

**Timeout là trạng thái chưa biết**, không phải một kết luận nghiệp vụ thất bại. Chỉ một API truy vấn trạng thái theo operation ID hoặc một request idempotent đúng contract mới giúp client xử lý kết quả còn mơ hồ.

## 3. Phân biệt các tác nhân dừng: UI, process, package và thiết bị

| Tác động | Có thể mất gì? | Cần test riêng điều gì? |
| --- | --- | --- |
| **Rời màn hình/Back** | ViewModel, UI coroutine/Task, collector | Outbox/DB còn; không phụ thuộc UI scope |
| **Recreate Activity** | Activity instance và state UI | Không giả process bị kill |
| **Đưa app về nền** | UI không active; scheduler chịu OS constraints | Job có thể tiếp tục/trì hoãn |
| **OS process death** | RAM, coroutine, singleton, open connection | Reopen DB, hydrate worker, reconcile remote |
| **Android force-stop** | Package ở stopped state theo chính sách OS | Không kỳ vọng scheduled job tự chạy cho tới khi app được khởi động lại phù hợp |
| **iOS user force-quit** | App bị user chủ động kết thúc | Không hứa background relaunch/transfer tiếp tục như OS termination |
| **Thiết bị reboot** | Process, file handles và volatile state | Re-enqueue/reschedule theo OS, local DB bền vững |
| **Xóa dữ liệu/uninstall** | Local state theo quy tắc nền tảng | Đây không phải một dạng process death; cần backup/restore riêng |
| **App extension/process khác** | Có storage/lifecycle riêng | Cross-process store và ownership |

`ActivityScenario.recreate()` chỉ tạo lại Activity. `XCUITest.terminate()`/mô phỏng thoát app cũng **không đồng nhất** với một OS termination do thu hồi tài nguyên, và iOS force-quit có quy tắc nền riêng. Báo cáo QA phải ghi chính xác **cách đã làm process mất**, không dùng chung nhãn “kill app”.

### 3.1. Kết quả test phải ghi loại kết thúc

Một test “process death PASS” cần log hoặc bằng chứng:

- PID/process generation trước và sau khác nhau, hoặc harness xác nhận OS đã kết thúc process thật.
- Outbox/file/DB tồn tại sau cold start.
- Không có duplicate business operation dù worker có thể chạy lại.
- Result được đưa tới UI đúng account sau restore.
- Hành vi background job phù hợp chính sách OS và phiên bản Android/iOS đang test.

Nếu test chỉ gọi `onStop()` hoặc đóng một View, nó chỉ chứng minh lifecycle mức View, **chưa chứng minh tính bền qua process death**.

## 4. Định nghĩa invariants trước khi dựng test

Một bài test có giá trị cần **invariant**: điều luôn phải đúng dù exception, retry, đảo thứ tự callback hay process restart.

| Mã | Invariant | Bằng chứng |
| --- | --- | --- |
| I-01 | User action được báo “Đã lưu” chỉ sau local commit | DB row + file manifest |
| I-02 | Một operation ID gắn với một intent nghiệp vụ và owner cố định | Outbox unique key + account |
| I-03 | Pending/Retryable không bị biến thành Confirmed nếu thiếu ACK hợp lệ | State transition log/DB |
| I-04 | Server xử lý nhiều HTTP attempts của cùng operation **idempotently** | Remote business row/receipt duy nhất |
| I-05 | ACK mất được reconcile bằng cùng operation ID | Server lookup + local receipt |
| I-06 | Hai worker không cùng claim một outbox item không có guard | DB conditional update/lease |
| I-07 | Process death không xóa outbox đã commit | Reopen DB/cold start |
| I-08 | File chứng từ chưa được server ACK không bị cleanup như cache đọc | Local file retention |
| I-09 | Data và cursor/ETag của read-sync được commit cùng transaction | DB snapshot sau fault |
| I-10 | Read revision cũ không ghi đè revision mới | Version/generation guard |
| I-11 | Account A không bị sync bằng token B, kể cả khi B active | Request principal/auth assertion |
| I-12 | Retry có backoff/giới hạn, tôn trọng 429/Retry-After và OS | Fake clock/call count |
| I-13 | Cancelled không đồng nghĩa server chưa thực thi | Query server/op-state |
| I-14 | 401/403/revocation không bị che như lỗi mạng tạm | State NeedsAuth/Denied |
| I-15 | UI luôn phân biệt cached/local-pending/server-confirmed | Screenshot/semantics + DB |
| I-16 | Crash recovery không tự sinh operation ID mới cho cùng intent | Outbox/remote uniqueness |

**Hai cấp “đúng một lần”:** client có thể phải gửi HTTP **ít nhất một lần** và có thể gửi **nhiều lần**. Mục tiêu thực tế là **một kết quả nghiệp vụ** nhờ idempotency và transaction server. Không tuyên bố TCP, WorkManager hay URLSession tự cung cấp exactly-once delivery.

## 5. State machine của một outbox operation có thể phục hồi

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Pending: Local DB transaction committed
    Pending --> Leased: Worker claims operation
    Leased --> InFlight: HTTP request started
    InFlight --> Confirmed: Server ACK persisted
    InFlight --> Unknown: Timeout / connection cut
    InFlight --> WaitingAuth: Token revoked
    InFlight --> RetryWaiting: Definite transient error
    Unknown --> Confirmed: Lookup returns receipt
    Unknown --> RetryWaiting: Server says not committed
    RetryWaiting --> Leased: Backoff + constraints
    Leased --> Pending: Lease expires/reclaim
    WaitingAuth --> Pending: Same owner reauth
    Pending --> CancelRequested: User cancels
    InFlight --> CancelRequested: User cancels
    CancelRequested --> Confirmed: Server already committed, reconcile
    CancelRequested --> Cancelled: Abort/contract confirms no commit
    Confirmed --> [*]
    Cancelled --> [*]
~~~

Trong hệ thống thật, các state có thể được gộp khác nhau. **Điểm cốt lõi** là trạng thái không rõ hậu quả remote (`Unknown`) phải khác `Failed`; `Cancelled` sau request đã gửi phải được định nghĩa theo contract server.

| State | Nơi lưu | Có thể xuất hiện sau process restart? |
| --- | --- | --- |
| Draft/Prepared | DB và file app-private | Có, nếu đã commit |
| Pending/RetryWaiting | DB | Có |
| Leased/InFlight | DB chứa lease + attempt/version | Có nhưng cần kiểm tra lease timeout/owner |
| Unknown | DB ghi cần reconcile | Có |
| WaitingAuth | DB + account context, **không kèm raw token** | Có |
| Confirmed | DB kèm server receipt | Có |
| In-memory Progress 32% | Callback request hiện tại | Thường không; không phải checkpoint bền vững |

**Đừng persist raw access token vào outbox**. Worker đọc opaque `accountKey` và operation ID, dùng credential provider riêng theo account, kiểm tra session hợp lệ. Nếu B login, token B không bao giờ hợp thức hóa tác vụ A.

## 6. Crash windows: trước, trong và sau transaction local

Câu hỏi “app bị kill lúc lưu” chưa đủ. Cần xác định **mốc commit** và storage nào đã ghi.

### 6.1. Lưu dữ liệu nghiệp vụ cùng outbox trong một DB transaction

Ví dụ mô hình có hai bảng Room/SQLite:

~~~text
proofs(
  accountKey, proofId, orderId,
  fileId, localState, createdAt
)

outbox(
  accountKey, operationId, proofId,
  state, attemptCount, leaseUntil,
  serverReceipt, lastErrorCategory
)

UNIQUE(accountKey, operationId)
FOREIGN KEY (accountKey, proofId)
  REFERENCES proofs(accountKey, proofId)
~~~

Lưu **proof record và outbox record trong cùng DB transaction** tránh một proof đã được app báo lưu nhưng không bao giờ có job sync. Nếu transaction abort, cả hai nên rollback. Song **DB transaction không bao trùm việc ghi ảnh ra filesystem**.

### 6.2. File staging + manifest an toàn

Một trình tự có thể:

1. Ghi ảnh vào **file staging có tên do app sinh**, stream và flush theo chính sách độ bền cần thiết.
2. Kiểm tra kích thước/checksum/khả năng đọc, không tin URI/provider mãi mãi.
3. DB transaction thêm proof và outbox, reference tới file đã stage.
4. Sau commit, UI có thể báo **“Đã lưu trên thiết bị; chờ đồng bộ”**.
5. Nếu crash ở bước 2 trước bước 3: có file mồ côi → cleanup/recovery theo retention, **không sinh outbox giả**.
6. Nếu DB commit nhưng scheduler enqueue chưa chạy: outbox vẫn tồn tại; app/worker discovery có thể enqueue lại.
7. Nếu file bị xóa khi DB còn reference: đánh dấu `NeedsFile`/FailedRecoverable, không thử upload mảng byte rỗng.
8. Chỉ dọn file có chứng cứ đã server-confirmed và policy cho phép, không xem nó là cache tải lại được.

Việc `flush` của API/lớp đệm **không tự bảo đảm fsync bền qua mất điện**. Khi yêu cầu chống mất điện đột ngột, cần phân biệt process kill, reboot bình thường và power-loss, dùng API durability/filesystem phù hợp và test thật; bài học này chủ yếu kiểm thử **process/network failure**.

### 6.3. Ma trận điểm cắt trong ghi local

| Điểm cắt | Điều có thể còn sau restart | Kỳ vọng |
| --- | --- | --- |
| Trước staging | Không có DB/file | Không hiện “Đã lưu” |
| Giữa staging | File `.tmp` chưa hợp lệ | Không tham chiếu từ proof đã commit; cleanup |
| Sau staging trước DB | File hợp lệ nhưng không có row | Quarantine/cleanup hoặc recovery có policy |
| Giữa DB transaction | Transaction rollback hoặc commit nguyên khối | Không có nửa proof không outbox |
| Sau DB commit trước enqueue | Proof + outbox đầy đủ | Scanner/scheduler có thể phục hồi |
| Sau enqueue trước request | Work có thể được chạy một hoặc nhiều lần | Không tạo thêm outbox khác ID |
| Sau server ACK trước local commit | Remote đã xong, local Pending/Unknown | Lookup/response idempotent rồi lưu receipt |
| Sau receipt commit trước UI update | Remote + DB Confirmed | UI observe DB và hiện đúng sau mở lại |

**Không dàn cảnh bằng cách xóa toàn bộ storage giữa test**: làm vậy xóa chính bằng chứng cần kiểm tra.

## 7. Server idempotency và tình huống mất ACK

Giả sử request `POST /proofs` mang:

~~~http
POST /api/proofs HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <token-of-A>
Idempotency-Key: op-73
Content-Type: application/json

{"orderId":"73","proofId":"proof-73","note":"Đã giao"}
~~~

Server cần xác định scope của idempotency key — thường có principal/tenant, loại thao tác và operation ID — rồi commit **kết quả nghiệp vụ duy nhất**. Nếu client gửi lại đúng `op-73`, server trả lại receipt hiện có hoặc trạng thái có thể tra cứu, **không tạo biên bản thứ hai**. Cách xử lý payload khác nhau với cùng idempotency key phải được contract định nghĩa (thường từ chối mismatch), không tự chấp nhận một thao tác mới.

~~~mermaid
sequenceDiagram
    participant W as Worker A
    participant S as Server
    participant DB as Server DB
    participant L as Local DB
    W->>S: POST proof-73, Idempotency-Key op-73
    S->>DB: Atomic create-if-absent + receipt
    DB-->>S: receipt BB-73
    Note over S,W: Network cuts response / ACK lost
    W->>L: State Unknown (not Confirmed)
    Note over W: App/process may restart
    W->>S: GET operation op-73 (auth A)
    S->>DB: Lookup idempotent operation
    DB-->>S: BB-73 already committed
    S-->>W: receipt BB-73
    W->>L: Persist Confirmed(BB-73)
    L-->>W: UI observes server-confirmed
~~~

**Nếu backend không có lookup endpoint**, có thể retry cùng idempotency key với hạn dùng rõ, nhưng kết quả an toàn vẫn phụ thuộc server implementation. Nếu khóa idempotency hết hạn trước khi client retry, không thể tự hứa không tạo trùng mãi mãi; cần reconciliation bằng một business identifier duy nhất, policy expiration và server-side uniqueness.

### 7.1. ACK nghiệp vụ khác HTTP status

- `202 Accepted` có thể chỉ nghĩa đã vào hàng đợi server, chưa commit nghiệp vụ.
- `200/201` có thể kèm receipt, hoặc chỉ xác nhận part/upload; phải đọc **API contract**.
- Client gửi xong 100% body không đồng nghĩa backend đã lưu.
- Timeout/`IOException` không chứng minh server rollback.
- Một biên nhận chỉ hợp lệ khi gắn với đúng `operationId, account, tenant, payload version`.
- Khi response JSON lỗi/corrupt, không lưu receipt giả; query để reconcile.

**Câu kiểm thử quan trọng:** server business row count = 1 sau N HTTP attempts cùng operation ID, bất kể có bao nhiêu lần callback báo lỗi ở client.

## 8. Giữ operation ID ổn định qua các lần thử

Nếu mỗi lần retry hoặc app restart lại tạo UUID mới, server không nhận ra hai request là **cùng ý định**, khiến idempotency không còn hiệu lực.

~~~kotlin
data class SyncIntent(
    val accountKey: String,
    val operationId: String,
    val proofId: String,
    val payloadRevision: Long
)

// ID được sinh khi user tạo ý định và commit vào DB.
// KHÔNG sinh trong Worker.doWork() mỗi lần attempt.
// KHÔNG tạo từ current active account lúc callback về.
~~~

Một ý định mới do user chủ động tạo sau khi sửa biên bản có thể cần operation ID mới, nhưng phải quy định rõ policy **sửa trước ACK** và **sửa sau ACK**. Đừng biến việc thay đổi nội dung payload ngầm thành một retry giữ cùng idempotency key nếu server yêu cầu payload immutable.

### 8.1. Dữ liệu cần persist cho từng attempt

| Trường | Ý nghĩa |
| --- | --- |
| `operationId` | ID gắn với một intent nghiệp vụ |
| `accountKey`/`tenantKey` | Chủ sở hữu bất biến |
| `payloadRevision`/hash | Phát hiện payload đổi giữa các attempts |
| `state` | Pending, Leased, Unknown, Confirmed… |
| `attemptCount` | Phục vụ chính sách backoff/tracing |
| `leaseOwner`/`leaseUntil` | Phối hợp nhiều worker |
| `lastErrorCategory` | Network/HTTP/Auth/Integrity/Unknown |
| `serverReceipt` | Chỉ lưu khi có ACK đáng tin |
| `lastAttemptAt` | Quan sát, **không** là thời điểm server commit |
| `nextEligibleAt` | Retry delay đã tính theo policy |
| `createdAt` | Phân biệt dữ liệu quá hạn/hạn retention |

Credential và raw file bytes không nằm trong `WorkManager Data`; worker đọc qua DB/file owner-aware. Đồng hồ để tính backoff, lease và TTL cần chính sách rõ khi reboot/chỉnh giờ — không để một lease timestamp từ tương lai khóa job vô hạn.

## 9. Retry có kiểm soát: phân loại lỗi và lùi thời gian

| Kết quả/exception | Có thể làm gì? | Không nên làm |
| --- | --- | --- |
| Mất mạng trước khi gọi | Chờ network constraint hoặc retry hợp lệ | Spin retry liên tục khi offline |
| Timeout khi request đang gửi | Đánh dấu unknown/reconcile op ID | Kết luận server chắc chắn chưa xử lý |
| Socket đóng sau server commit | Lookup/retry idempotent | Tạo operation ID mới |
| 401 token expired | Refresh đúng account theo policy | Dùng token account B |
| 403 permission revoked | Dừng/Denied, ẩn data theo policy | Giữ retry vô hạn hoặc lộ cache |
| 408/429 | Retry với backoff, xem `Retry-After` | Gửi request storm |
| 409 conflict | Đối chiếu server state/key/payload | Ghi đè mù |
| 413 payload quá lớn | Cần sửa file/request, không retry y nguyên | Retry mãi cùng payload |
| 5xx | Retry có ngân sách, jitter và observability | Coi tất cả 5xx là chắc chắn không commit |
| Checksum mismatch | Không ACK; sửa/retry theo protocol | Publish file sai |
| Disk full/permission lỗi | Chờ phục hồi/quyền hợp lệ | Báo Confirmed giả |
| User cancel | Hủy client + reconcile nếu đã gửi | Coi cancel = server rollback |

Backoff exponential có thể có dạng:

\[d_n = \min(d_{\max},\,d_0\cdot 2^{n-1}) + \text{jitter},\]

với `n` là lần retry theo policy và `jitter` được chọn trong phạm vi có kiểm soát. Công thức là **một chiến lược minh họa**, không thay thế quyết định của scheduler. WorkManager, BGTaskScheduler và URLSession có lịch/hạn mức riêng; không đảm bảo request chạy chính xác sau `d_n`.

### 9.1. “Mạng đã kết nối” không chứng minh server sẵn sàng

Android ConnectivityManager hoặc Apple NWPathMonitor chỉ đưa **tín hiệu mạng**. Có Wi-Fi không nghĩa DNS, TLS, proxy, VPN, captive portal hoặc API server hoạt động. Test phải tạo lỗi ở HTTP layer và xác minh response; không đánh dấu sync success khi chỉ nhận callback `isConnected = true`.

### 9.2. Retry budget tránh làm cạn pin hoặc server

- Giới hạn attempts theo lỗi và nghiệp vụ.
- Có jitter để nhiều thiết bị không gửi cùng lúc sau outage.
- Tôn trọng giới hạn metered/unmetered/roaming của user và OS.
- Đưa trạng thái WaitingForNetwork/WaitingAuth/RetryLater vào repository.
- Không dùng vòng `while(true)` + delay cố định trong Activity làm background sync.
- Tách “user bấm Retry ngay” với retry tự động, vẫn giữ idempotency.

## 10. Thiết kế test seam: kiểm soát chính xác lúc lỗi xuất hiện

Một test không ổn định thường làm:

~~~kotlin
// Anti-pattern: không chứng minh được fault nằm ở đâu.
// launch { uploadProof() }
// delay(200)                 // đoán request đã bắt đầu
// turnOffWifiSomehow()       // có thể quá sớm hoặc quá muộn
// assertTrue(retried)
~~~

Đúng hơn, đặt **điểm chặn (barrier)** trong transport/repository/DB adapter để test tự điều khiển:

~~~text
1. Setup initial durable state và fake server
2. Start operation, chặn tại "before HTTP send"
3. Assert DB Pending + outbox tồn tại
4. Release send, chặn tại "server committed, before ACK response"
5. Inject IOException / terminate process tại đúng điểm
6. Recreate worker/repository từ durable store
7. Run recovery / reconcile với server
8. Assert remote business count = 1, local receipt persisted
9. Assert UI state đọc từ repository, không từ callback cũ
~~~

Các **điểm injection** nên tách:

- `beforeLocalCommit`
- `afterFileStagingBeforeDbCommit`
- `afterLocalCommitBeforeSchedule`
- `afterLeaseAcquiredBeforeNetwork`
- `afterRequestBodyStarted`
- `afterServerCommitBeforeAck`
- `afterAckBeforeLocalReceiptCommit`
- `afterReadRowsBeforeCursorCommit`
- `beforeUiApplyResult`

Mỗi injection có thể báo một expectation/Deferred, chờ test ra lệnh tiếp tục hoặc phát lỗi. Với test process death, barrier **bên trong process sẽ bị mất cùng process**; cần test harness bên ngoài process hoặc fault hook debug-only ghi trạng thái vào nơi kiểm soát độc lập. **Không đưa fault injection endpoint/debug hook vào bản phát hành công khai**.

### 10.1. Clock, network, storage và scheduler là dependency có thể thay thế

~~~kotlin
interface TimeSource {
    fun nowEpochMillis(): Long
}

interface ProofTransport {
    suspend fun lookupReceipt(
        accountKey: String,
        operationId: String
    ): String?

    suspend fun submit(
        accountKey: String,
        operationId: String,
        proofId: String
    ): String
}

interface SyncWorkStore {
    suspend fun claimNext(accountKey: String): SyncIntent?
    suspend fun markUnknown(intent: SyncIntent)
    suspend fun markConfirmed(
        intent: SyncIntent,
        receipt: String
    )
}
~~~

Sử dụng fake time cho delay/deadline, fake transport cho các outcome không phụ thuộc internet thật, fake/temporary DB cho transaction. **Đừng test thuần bằng cách làm rớt Wi-Fi thật**, vì phần lớn race không tái lập được; nhưng cũng **đừng chỉ dùng fake** nếu mục tiêu là chứng minh HTTP client và OS background behavior.

## 11. Kotlin test: response ACK bị mất sau khi server đã commit

Ví dụ sau xây một server giả trong RAM và transport “mất response lần đầu”. Nó chứng minh idempotency ở **model layer**, không chứng minh HTTP/Room/WorkManager thực tế.

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class FakeProofServer {
    private val receipts = mutableMapOf<String, String>()
    var businessWrites = 0
        private set

    fun handle(operationId: String): String {
        return receipts.getOrPut(operationId) {
            businessWrites += 1
            "BB-73"
        }
    }

    fun lookup(operationId: String): String? =
        receipts[operationId]
}

class AckLostTransport(
    private val server: FakeProofServer
) {
    private var dropFirstResponse = true

    suspend fun send(operationId: String): String {
        val receipt = server.handle(operationId)
        if (dropFirstResponse) {
            dropFirstResponse = false
            throw IOException("Simulated response lost after commit")
        }
        return receipt
    }

    suspend fun lookup(operationId: String): String? =
        server.lookup(operationId)
}

class LostAckTest {
    @Test
    fun recoverWithoutDuplicateBusinessWrite() = runTest {
        val server = FakeProofServer()
        val transport = AckLostTransport(server)
        val operationId = "op-73"  // Stable, persisted in real app
        var locallyConfirmed: String? = null

        try {
            locallyConfirmed = transport.send(operationId)
        } catch (expected: IOException) {
            // Outcome unknown: không tự tạo op ID mới.
        }
        assertNull(locallyConfirmed)
        assertEquals(1, server.businessWrites)

        // Mô phỏng một recovery coordinator mới.
        val recoveredReceipt = transport.lookup(operationId)
            ?: transport.send(operationId)
        locallyConfirmed = recoveredReceipt

        assertEquals("BB-73", locallyConfirmed)
        assertEquals(1, server.businessWrites)
    }
}
~~~

**Quan trọng:** test fake dùng RAM cho biến `locallyConfirmed`; nó **không mô phỏng thật process death**, không có DB transaction, account/tenant, idempotency key expiry hoặc lỗi API. Bản integration phải tạo outbox trong Room, đóng/mở repository sau fault, kiểm tra server DB thật/mock backend, và test nhiều request đồng thời. Tuy vậy, ví dụ làm rõ invariant: **mất ACK không được biến thành một giao dịch mới**.

### 11.1. Test thêm response duplicate

Có thể gọi `server.handle("op-73")` nhiều lần và assert `businessWrites == 1`. Nhưng chỉ kiểm tra tuần tự không chứng minh idempotency concurrency-safe. Backend phải test **hai request đồng thời cùng key**, cả hai đua insert: unique constraint/transaction trên server mới là cơ sở xử lý duy nhất. Mutex local không giải quyết hai thiết bị gửi cùng operation ID.

## 12. Android: kiểm thử HTTP cắt giữa chừng bằng MockWebServer

MockWebServer (hoặc một HTTP test server khác) giúp điều khiển response code, headers, body, độ trễ và socket policy mà không cần Internet. Một test có thể:

1. Cho một GET đọc cache trả 200 + ETag.
2. Ngắt response body sau một phần byte, client nhận IOException/partial body.
3. Assert Room **không commit snapshot thiếu dữ liệu** hay nhảy `lastValidatedAt`.
4. Cho request tiếp theo trả full body 200 hoặc 304 hợp lệ; xác minh recovery.
5. Với POST idempotent, để fake backend **commit trước** rồi đóng socket/trả lỗi; retry bằng cùng operation ID.
6. Kiểm tra header Authorization thuộc đúng account, không log raw token.

### 12.1. Mã giả lập test điều khiển response

~~~kotlin
// Phác thảo dùng MockWebServer theo phiên bản thư viện.
// Không giả định mọi phiên bản có cùng SocketPolicy API.
//
// val server = MockWebServer()
// server.enqueue(MockResponse().setResponseCode(200)
//     .setBody("""{"orders":[{"id":"73"}]}"""))
// server.enqueue(MockResponse()
//     .setSocketPolicy(/* ngắt giữa response theo version */))
// server.start()
//
// HTTP client trỏ tới server.url("/"), repository thật dùng Room test DB.
// Khi lỗi giữa response, assert DB vẫn là revision đã commit cũ.
// Khi retry, assert request headers/query/operation ID đúng.
// finally: server.shutdown()
~~~

Nếu test cần đóng socket **sau server commit nhưng trước client ACK**, một MockResponse đơn thuần không đủ đại diện server persistence: harness phải có **server-side store giả** với state commit độc lập với network response. Đừng gọi `DISCONNECT_AT_START` rồi kết luận đã mô phỏng “ACK lost after commit”.

### 12.2. Test byte stream/file attachment riêng

Với ảnh upload, ngắt socket sau vài KiB không đồng nghĩa remote chưa có byte nào. Nếu backend có resumable upload, test part ACK/offset/checksum; nếu chỉ hỗ trợ one-shot POST, retry phải theo idempotency của toàn request. Trong cả hai trường hợp, **byte progress tới 100% không phải receipt nghiệp vụ**.

## 13. Android Room: atomic claim và lease chống chạy trùng worker

WorkManager có thể chạy lại một WorkRequest, user có thể bấm retry hoặc hai trigger cùng enqueue sync. Một cách phòng vệ là **atomic claim** ở DB với điều kiện update; UI logic không đủ.

~~~kotlin
import androidx.room.Dao
import androidx.room.Query

@Dao
interface OutboxClaimDao {
    // Giá trị state là minh họa. Index theo accountKey/operationId.
    @Query(
        "UPDATE outbox SET state = 'LEASED', " +
        "leaseOwner = :workerId, leaseUntilEpochMs = :untilMs " +
        "WHERE accountKey = :accountKey " +
        "AND operationId = :operationId " +
        "AND (state IN ('PENDING','RETRY_WAITING') " +
        "OR (state = 'LEASED' AND leaseUntilEpochMs < :nowMs))"
    )
    suspend fun tryClaim(
        accountKey: String,
        operationId: String,
        workerId: String,
        nowMs: Long,
        untilMs: Long
    ): Int
}
~~~

**Kỳ vọng:** hai worker cùng gọi `tryClaim` cho một operation ở một thời điểm; chỉ một worker có update count = 1, worker còn lại = 0 trong phạm vi cùng DB/transaction. Đây là **điều kiện claim ở client**, không thay server idempotency.

### 13.1. Cửa sổ lease hết hạn khi request vẫn đang chạy

Nếu worker A bị treo socket nhưng chưa chết, lease có thể hết hạn và worker B claim lại. A sau đó trả ACK. **Hai request remote có thể cùng diễn ra**, vì lease không phải một khóa phân tán xuyên client/server. Cần:

- Unique operation ID + server idempotency.
- Conditional DB update ở điểm mark confirmed (check owner/version/operation).
- Quy tắc lease renewal, timeout, abandoned job recovery.
- Không cho worker A đã mất lease ghi đè trạng thái mới hơn.
- Recovery query server sau lỗi mơ hồ.
- Đảm bảo `leaseUntilEpochMs` xử lý clock anomaly/reboot theo policy.

### 13.2. Kiểm thử bằng Room thật thay vì một MutableMap

Fake map có thể vô tình khiến mọi thao tác tuần tự và bỏ qua race. Test integration với Room in-memory hoặc file DB, chạy hai coroutine/worker cùng tranh claim, assert **một update thành công**. Với process death, dùng **file-backed DB** thực sự được mở lại; Room in-memory mất dữ liệu theo thiết kế và không phù hợp chứng minh durability.

## 14. Android WorkManager: scheduling và retry có nghĩa hạn chế

WorkManager hữu ích để quản lý tác vụ cần tiếp tục sau khi UI rời màn theo chính sách OS. Nhưng:

- WorkManager có thể **stop/retry/run again**, nên Worker phải idempotent.
- WorkRequest **ENQUEUED/RUNNING/SUCCEEDED** là trạng thái scheduler, không tự chứng minh remote business receipt nếu code Worker sai.
- Network constraint chỉ xét điều kiện do OS quan sát, không chứng minh backend có thể nhận request.
- Unique work giảm enqueue trùng theo tên, nhưng không thay DB claim/operation ID. Khi dùng nhiều account, tên work phải scope theo opaque account/operation.
- Long-running workers/foreground services có quota, giới hạn theo Android version; không hứa running vô hạn.
- Hủy work là best-effort; request đã gửi có thể đã commit trên server.
- Nếu force-stop package, OS có cơ chế stopped state; không dùng nó để kết luận periodic job vẫn chạy khi app không mở.

### 14.1. Testing WorkManager đúng lớp

- **Unit test:** thuật toán retry, định tuyến state, account guard, pure mapping.
- **Worker integration:** Worker với repository fake/file DB, WorkManager Test APIs và `TestDriver` để kiểm soát constraint/delay theo library version; assert result/DB/requests, không chỉ status work.
- **Device test:** WorkManager thật qua app background, process death, reboot, quota, Doze và đổi mạng. Test driver **không mô phỏng** chính sách real OS toàn diện.
- **Backend contract:** hai retries cùng key cho một thao tác không tạo duplicate.

### 14.2. Đừng đặt dữ liệu nghiệp vụ lớn vào Worker input

~~~kotlin
import androidx.work.Data

fun buildSyncInput(
    accountKey: String,
    operationId: String
): Data = Data.Builder()
    .putString("accountKey", accountKey)
    .putString("operationId", operationId)
    .build()
~~~

Worker đọc outbox row theo hai khóa trên rồi xác minh account/session/tenant/file trước HTTP. Input Data là metadata nhỏ, **không chứa token, ảnh hoặc toàn bộ JSON**; WorkManager không là database nghiệp vụ. Nếu app đổi từ A sang B, work của A không được đọc `currentToken` global.

## 15. Android: chạy bài test process death thật

Một test chứng minh **khôi phục sau process termination** nên tách pha chuẩn bị và pha xác minh:

~~~text
Pha 1 — trên app/process thứ nhất:
  1. Đăng nhập account test A.
  2. Lưu proof-73 và op-73; xác nhận local transaction commit.
  3. Dùng debug-only hook chặn tại điểm sau commit/trước ACK.
  4. Ghi operation ID/expected local state vào harness ngoài process.

Fault:
  5. Đưa app về nền rồi dùng harness/OS test tooling
     kết thúc process thật tại thời điểm được kiểm soát.
  6. Ghi PID trước/sau và không xóa app data.

Pha 2 — sau app cold start/process mới:
  7. Reopen file-backed Room và staged file.
  8. Assert proof-73/op-73 còn, state Pending hoặc Unknown.
  9. Khôi phục scheduler/reconcile bằng op-73.
 10. Đợi server lookup/ACK thực, không chờ bằng sleep tùy ý.
 11. Assert remote count=1; local receipt=BB-73;
     UI chỉ báo Confirmed sau khi DB commit.
~~~

**Giới hạn cụ thể:** Android `ActivityScenario.recreate()` chỉ kiểm thử Activity recreation; process kill bằng ADB/harness phải xác nhận kết quả trên thiết bị/phiên bản OS mục tiêu. `adb shell am force-stop` là một **tình huống riêng**: đưa package vào stopped state, có thể ảnh hưởng scheduling cho đến khi app được khởi chạy lại. Không trộn kết quả force-stop với OS background process reclaim.

### 15.1. Process death không thể được “đảm bảo” bằng một test trong cùng process

Khi process chết, chính thread chạy assert cũng có thể chết; vì vậy cần test orchestrator bên ngoài app, host-side harness hoặc **hai pha** qua các lần chạy instrumentation/cold start. Các flags/trigger debug-only chỉ được dùng trong test build; không để production expose API có thể giết process, xóa dữ liệu hoặc trả receipt giả.

### 15.2. Device matrix thực tế

Ít nhất thử trên các OS/API level trong support matrix và một thiết bị có chính sách pin chặt. Tách kết quả:

- OS kill khi app ở nền.
- User vuốt bỏ task (có thể khác force-stop tùy OS/OEM).
- Force-stop từ Settings/ADB.
- Reboot.
- App được foreground lại sau thời gian offline.
- Network chuyển Wi-Fi ↔ cellular.
- Storage gần đầy hoặc quyền file thay đổi.

Khi behavior phụ thuộc OS/OEM, test report cần ghi đầy đủ, không suy diễn từ một emulator.
## 16. Đồng bộ dữ liệu đọc khi request bị cắt: không phá cache đang hợp lệ

Offline-first có **hai pipeline khác nhau**:

- **Read sync:** lấy snapshot/delta/cursor từ server, cập nhật bản sao local. Khi lỗi, có thể giữ dữ liệu cache theo freshness và authorization policy.
- **Write sync:** gửi ý định người dùng đã được lưu trong outbox. Khi lỗi, giữ operation/payload bền vững và reconcile để không tạo duplicate.

Không dùng quy tắc của một bên thay cho bên kia. Một HTTP GET bị cắt giữa body thường không được ghi một nửa snapshot vào database; một POST đã gửi nhưng mất ACK không được coi là thất bại chắc chắn.

### 16.1. Fault matrix cho read sync

| Vị trí ngắt | Dữ liệu đã commit trước lỗi | Kết quả đúng |
| --- | --- | --- |
| Trước GET | Cache revision 7 | UI có thể hiển thị rev7 theo policy, refresh Pending |
| Trong HTTP header | Cache rev7 | Không cập nhật ETag/lastValidated |
| Giữa JSON/body | Cache rev7 | Không apply danh sách partial trừ khi protocol có chunk transaction |
| Sau nhận body, trước decode | Cache rev7 | Decode lỗi thì không commit |
| Sau decode, trước DB transaction | Cache rev7 | Không có metadata rev8 |
| Trong transaction upsert + cursor | Atomic rollback/commit | Không có rows rev8 với cursor rev7 hoặc ngược lại |
| Sau transaction commit trước UI render | Cache rev8 | UI quan sát DB và render rev8 khi mở lại |
| GET trả 304 có matching snapshot | Cache rev7 | Giữ rows, cập nhật validation timestamp |
| GET trả 304 nhưng cache đã bị xóa | Không đủ dữ liệu | Retry không validator, không hiển thị Empty giả |
| Server trả 403 | Quyền bị thu hồi | Ẩn/quarantine content theo policy, không chỉ banner stale |

### 16.2. Delta/cursor: giữ dữ liệu và cursor trong cùng transaction

Với API incremental sync:

~~~text
Request:
  GET /orders/changes?cursor=c7

Response:
  changed = [order 73 rev8]
  deleted = [order 74 tombstone rev8]
  nextCursor = c8

Trong CÙNG DB transaction:
  - check account/tenant/query/generation
  - apply changed rows
  - apply explicit deleted/tombstones
  - persist nextCursor c8 + revision metadata
  - commit

Nếu bị kill giữa transaction:
  - rollback hoặc commit nguyên khối
  - lần sau dùng c7 nếu rollback, c8 nếu commit
~~~

**Không xóa đơn 74 chỉ vì response delta không liệt kê nó**, trừ khi có tombstone/contract xóa rõ ràng. Với pagination, không coi một trang vừa tải là full snapshot. Nếu client persist `nextCursor=c8` trước upsert rồi crash, lần sau server chỉ trả thay đổi sau c8: dữ liệu rev8 có thể **mất vĩnh viễn khỏi cache**.

### 16.3. Hai request GET đến sai thứ tự

Giả sử R1 trả revision 7 nhưng bị chậm; R2 trả revision 8 và commit trước. R1 về sau không được rollback rev8. Test cần tạo **barrier trước DB commit của R1**, cho R2 commit trước rồi nhả R1; kiểm tra revision/generation trong transaction. `cancel()` trên R1 giúp tiết kiệm nhưng **không phải biện pháp nhất quán duy nhất**.

## 17. Coroutine test: virtual time và điều khiển retry không cần ngủ thật

Kotlin `kotlinx-coroutines-test` cung cấp `runTest`, `TestCoroutineScheduler` và khả năng điều khiển thời gian ảo. Điều này hữu ích để test exponential backoff, debounce, delayed retry **trong cùng coroutine scheduler**, nhưng không tự mô phỏng radio, TCP, OS process death hay WorkManager thật.

### 17.1. Fake retry loop với test clock

~~~kotlin
import kotlinx.coroutines.delay

interface RetryTransport {
    suspend fun send(): Boolean
}

suspend fun retryAtMostThreeTimes(
    transport: RetryTransport
): Boolean {
    repeat(3) { attempt ->
        if (transport.send()) return true
        if (attempt < 2) {
            val waitMs = if (attempt == 0) 1_000L else 2_000L
            delay(waitMs)
        }
    }
    return false
}
~~~

Test xác nhận thời gian ảo:

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class RetryVirtualTimeTest {
    @Test
    fun waitsUsingVirtualScheduler() = runTest {
        var attempts = 0
        val transport = object : RetryTransport {
            override suspend fun send(): Boolean {
                attempts += 1
                return attempts == 3
            }
        }

        val result = async {
            retryAtMostThreeTimes(transport)
        }

        runCurrent()                // Attempt 1
        assertEquals(1, attempts)
        advanceTimeBy(999)
        runCurrent()
        assertEquals(1, attempts)

        advanceTimeBy(1)            // First backoff complete
        runCurrent()
        assertEquals(2, attempts)

        advanceTimeBy(2_000)
        runCurrent()
        assertEquals(3, attempts)
        assertTrue(result.await())
    }
}
~~~

**Test này kiểm soát `delay` cùng `TestCoroutineScheduler`**; nó không chứng minh WorkManager chạy sau đúng 1.000/2.000 ms. Nếu production dùng `Dispatchers.IO` hard-coded, custom executor, timer khác hoặc SDK callback ngoài scheduler, virtual time có thể không kiểm soát được — cần dependency injection/adapter.

### 17.2. Hủy task không được nuốt CancellationException

~~~kotlin
import kotlinx.coroutines.CancellationException

suspend fun performSync(
    transport: RetryTransport
): Boolean {
    return try {
        transport.send()
    } catch (cancel: CancellationException) {
        throw cancel             // Không biến cancel thành retry lỗi
    } catch (e: java.io.IOException) {
        false                    // Repo phân loại/reconcile riêng
    }
}
~~~

Ví dụ thể hiện xử lý lỗi ở mức use case; **không** xử lý “outcome unknown after request sent” bằng một Boolean `false` trong production. Sự phân loại này cần biết transport có thể đã gọi server trước IOException hay chưa; persist Unknown/reconcile khi hậu quả remote chưa biết.

## 18. Swift Concurrency: fault injection vào URLSession và use case

Trên iOS, `URLSession` có thể trả lỗi mạng qua `URLError`, nhưng một lỗi như `.timedOut` hoặc `.networkConnectionLost` **không chứng minh server đã rollback**. Kiến trúc có thể inject transport vào actor/repository để test chính xác điểm lỗi và response.

~~~swift
import Foundation

struct SyncContext: Sendable, Equatable {
    let accountKey: String
    let tenantKey: String
    let operationId: String
}

protocol ProofTransport: Sendable {
    func lookupReceipt(
        for context: SyncContext
    ) async throws -> String?

    func submit(
        for context: SyncContext
    ) async throws -> String
}

enum SyncOutcome: Equatable {
    case confirmed(receipt: String)
    case waitingForAuthentication
    case unknownRemoteResult
}
~~~

**Vì sao dùng protocol?** Test có thể tạo transport ghi nhận `operationId` và giả lập ACK mất mà không cần tắt Internet thật. URLSession adapter production nhận account-bound token từ credential provider, cấu hình timeout, HTTPS, retry policy và response parsing. Không truyền raw token từ SwiftUI View vào object outbox bền vững.

### 18.1. URLSession là transport, không phải DB hoặc outbox

`URLSessionTask` có task ID và completion delegate, nhưng **task identifier không phải operation ID nghiệp vụ**. App vẫn phải persist mapping:

~~~text
backgroundSessionIdentifier
  -> taskIdentifier / taskDescription / local manifest
  -> operationId op-73
  -> account A, tenant org-1
  -> staged file and payload hash
  -> local state / server receipt
~~~

Không dùng `URLSession` completion handler như nguồn sự thật duy nhất sau process death. Nếu task hoàn tất lúc app process vắng mặt, app cần khôi phục metadata/session, xử lý event, kiểm tra server result rồi commit receipt vào store đúng account.

### 18.2. Phân biệt cancellation và kết quả remote

`Task.cancel()` trong Swift là cooperative. `URLSessionTask.cancel()` ngừng request theo cơ chế client nhưng **không đảo ngược** thao tác server đã commit. Dùng `withTaskCancellationHandler` hoặc cancellation propagation theo API ở nơi phù hợp và kiểm tra state/operation ID sau đó. Một test “user cancel ở 99%” phải kiểm tra **trạng thái server**, không chỉ `Task.isCancelled`.

## 19. Swift XCTest: nhiều lần gửi, một kết quả nghiệp vụ

Ví dụ actor fake thể hiện server idempotent. Request đầu tiên **được server commit**, transport cố ý vứt response. Client recovery **tra cứu operation ID cũ** và không sinh thao tác mới.

~~~swift
import Foundation
import XCTest

actor FakeProofBackend {
    private var receipts: [String: String] = [:]
    private(set) var businessWrites = 0

    func submit(operationId: String) -> String {
        if let existing = receipts[operationId] {
            return existing
        }
        businessWrites += 1
        receipts[operationId] = "BB-73"
        return "BB-73"
    }

    func lookup(operationId: String) -> String? {
        receipts[operationId]
    }
}

enum FakeConnectionError: Error {
    case responseLostAfterServerCommit
}

actor AckLostClient {
    let server: FakeProofBackend
    private var dropFirstAck = true

    init(server: FakeProofBackend) {
        self.server = server
    }

    func send(operationId: String) async throws -> String {
        let receipt = await server.submit(
            operationId: operationId
        )
        if dropFirstAck {
            dropFirstAck = false
            throw FakeConnectionError
                .responseLostAfterServerCommit
        }
        return receipt
    }

    func lookup(operationId: String) async -> String? {
        await server.lookup(operationId: operationId)
    }
}

final class LostAckSwiftTests: XCTestCase {
    func testRecoveryKeepsOneBusinessWrite() async throws {
        let server = FakeProofBackend()
        let client = AckLostClient(server: server)
        let operationId = "op-73"

        do {
            _ = try await client.send(operationId: operationId)
            XCTFail("Đáng lẽ ACK đầu tiên phải bị mất")
        } catch FakeConnectionError.responseLostAfterServerCommit {
            // Không có receipt local, outcome remote unknown.
        }

        let confirmed = await client.lookup(
            operationId: operationId
        )
        XCTAssertEqual(confirmed, "BB-73")

        // Kể cả gửi lại cùng key sau recovery, server
        // trả một receipt và không thêm business row.
        let retried = try await client.send(
            operationId: operationId
        )
        XCTAssertEqual(retried, "BB-73")

        let count = await server.businessWrites
        XCTAssertEqual(count, 1)
    }
}
~~~

**Giới hạn:** XCTest này kiểm tra logic actor fake khi các call tuần tự. Nó chưa test URLSession thật, persisted store, session expiry, account context hoặc concurrent server transactions. Để chứng minh idempotency khi hai request đến cùng lúc từ hai thiết bị, backend cần test unique constraint/transaction của chính nó.

### 19.1. Test Swift actor cancellation

Khi fake dùng `withCheckedContinuation` để chặn chờ, cần bảo đảm cancellation có cơ chế **resume continuation đúng một lần**; nếu cancel Task mà continuation không được resume, XCTest có thể treo. Không dùng `Task.sleep(100ms)` để “đợi fake đăng ký” rồi tự cho là deterministic. Tốt hơn: dùng actor gate có signal `waiterRegistered` và hoàn tất/cancel path được test độc lập, hoặc một expectation/barrier có timeout/harness đúng.

## 20. iOS: process death, background URLSession và user force-quit

iOS có **background URLSession** cho một số transfer được hệ thống tiếp tục ngoài process app; app có thể được relaunch để nhận events theo điều kiện/documentation. Tuy nhiên:

- **Upload từ file** là lựa chọn phù hợp để hệ thống tiếp tục sau khi app process kết thúc; upload từ `Data` hoặc stream không được coi là bền qua process termination.
- `URLSessionConfiguration.background(withIdentifier:)` cần session identifier ổn định; khi app relaunch, tái tạo session với identifier tương ứng, delegate và mapping task tới operation/account.
- Background URLSession **không bảo đảm chạy ngay** hay hoàn tất tại một thời điểm cụ thể.
- iOS **user force-quit** khác OS process termination: không khẳng định hệ thống sẽ relaunch app sau force-quit và xử lý mọi transfer như bình thường.
- `BGTaskScheduler`/`BGAppRefreshTask` là lập lịch best-effort, không phải một worker chạy vô hạn hoặc một timer chính xác.
- Keychain access class và Data Protection có thể khiến token/file/DB chưa đọc được khi thiết bị khóa. Không dùng token B làm fallback cho A; dùng WaitingForUnlock/NeedsAuth theo policy.

### 20.1. Bài test iOS hai pha

~~~text
Pha 1:
  1. Login test A, persist proof-73 + op-73.
  2. Stage file dưới app-owned location, ghi metadata/hash.
  3. Schedule background URLSession file upload (nếu use case).
  4. Hook test ngoài process ghi lại event đã bắt đầu.
  5. Kết thúc app theo scenario cụ thể (OS termination
     test và user force-quit là hai test khác nhau).

Pha 2:
  6. Relaunch app khi OS/host cho phép.
  7. Recreate background session bằng cùng identifier.
  8. Reconcile URLSession task/event -> op-73/account A.
  9. Lookup server receipt/commit, update persistent store.
 10. UI chỉ báo Confirmed nếu có BB-73 hợp lệ.
~~~

Một bài test chỉ gọi `XCUITest.terminate()` rồi mở lại có thể kiểm tra **cold launch/recovery**, nhưng không tự chứng minh OS đang tiếp tục transfer khi app vắng mặt hoặc user force-quit không chặn background relaunch. Cần dùng device/network/backend harness phù hợp và ghi rõ giới hạn bằng chứng.

### 20.2. Test download background khác upload business write

Khi `URLSessionDownloadDelegate` báo `didFinishDownloadingTo location`, phải xử lý/move temp file **trước khi callback trả về**. Sau đó verify checksum, HTTP status, content length và commit local file/manifest. Một download đã xong byte nhưng file chưa được move/verify **chưa phải Completed**. Resume data không đảm bảo luôn dùng được qua mọi OS/server; phải có fallback.

## 21. File upload/download giữa chừng: không đánh đồng percent với checkpoint

Một upload ảnh 30 MiB có thể được gửi một lần hoặc chia thành 5 part × 6 MiB **chỉ khi server hỗ trợ**. Test giữa chừng cần phân biệt:

- **Byte đã đọc** từ file.
- **Byte callback client báo đã gửi**.
- **Part server đã ACK**.
- **Receipt nghiệp vụ** sau khi finalize.
- **File/checksum local còn hợp lệ** sau process death.

Ví dụ server ACK 2 part = **12 MiB/30 MiB = 40% confirmed**. Client đang gửi part 3 và callback báo tổng attempt 18 MiB = **60% sent**, nhưng chưa có ACK part 3. Nếu app chết, manifest bền vững chỉ có 2 part confirmed; recovery phải query server trước khi giả định part 3 đã tồn tại.

### 21.1. Download HTTP Range và validator

Một download 80 MiB đã lưu 20 MiB có thể yêu cầu:

~~~http
GET /manuals/delivery-v7.pdf HTTP/1.1
Host: files.example.invalid
Range: bytes=20971520-
If-Range: "manual-v7"
~~~

Nếu server trả `206 Partial Content`, kiểm tra `Content-Range` đúng start 20971520, strong ETag/resource version phù hợp, size và file staging local; append đúng bytes rồi verify checksum trước publish. Nếu server trả `200 OK`, có thể đã bỏ qua Range/đổi version: **không append full body vào file 20 MiB cũ**. Với `416`, reconcile size/version/đã đủ file trước khi quyết định.

Test cần tiêm lỗi ở:

1. Sau khi stage 20 MiB nhưng trước persist offset.
2. Sau khi persist offset nhưng trước fsync file/checkpoint.
3. Trong HTTP `206` body.
4. Sau download đủ byte nhưng trước checksum.
5. Sau checksum nhưng trước file final commit.
6. Trước/sau cleanup temp.
7. Khi ETag đổi giữa các lần retry.
8. Khi storage hết dung lượng hoặc file permission bị thu hồi.

**Mốc committed local** chỉ cập nhật sau khi file staging/checkpoint nhất quán. Một tệp trộn version v7/v8 không được coi success vì có đủ 80 MiB.

## 22. Thay đổi tài khoản, credential và quyền trong lúc retry

A tạo `op-73` rồi chuyển sang B hoặc logout. Nếu worker lấy `currentAccessToken` từ singleton, request của A có thể bị gửi dưới token B, gây lộ dữ liệu hoặc backend reject sai.

| Tình huống | Hành vi cần kiểm chứng |
| --- | --- |
| A switch sang B nhưng A vẫn login hợp lệ | Job A tiếp tục/hoãn theo policy, **nếu gửi thì dùng token A** |
| A logout trong lúc request A in-flight | Không phát request mới bằng token A đã revoke hoặc token B; reconcile kết quả đã gửi theo policy |
| Token A hết hạn | Refresh bằng credential A theo scope, không refresh storm |
| Server trả 401 cho A | NeedsAuth/refresh; không gọi Confirmed |
| Server trả 403 vì A mất quyền đơn 73 | Denied/ẩn hoặc quarantine dữ liệu theo policy, không retry vô hạn |
| B active, deep link đơn 73 đến | Chọn/reauth A rồi server-authorize, không đọc cache A từ UI B |
| App restore backup có DB A nhưng Keychain/Keystore key không còn | Reauth, không gán dữ liệu A cho B |
| Server receipt về sau khi account đã logout | Persist/hiển thị theo policy account A, không phát vào UI B |

### 22.1. Guard cần nằm ở điểm commit, không chỉ lúc bắt đầu

Một worker có thể xác minh account A hợp lệ lúc 10:00, chờ network đến 10:10, trong khi A bị revoke lúc 10:05. Khi response tới, repo phải kiểm tra session/owner/generation và server authorization policy tại **điểm commit**. Với dữ liệu đã server xác nhận trước logout, vẫn cần reconcile theo contract; không được dùng một Boolean `isActive` để “xóa lịch sử” hoặc ghi nhầm B.

### 22.2. Không ghi secret vào logs hoặc test artifacts

- WorkManager input, saved state, notification và analytics **không chứa raw token/password**.
- Fault injection logs dùng opaque operation ID giả/hashed identifier theo policy.
- TLS/HTTPS không bị vô hiệu hóa chỉ để mô phỏng lỗi mạng; dùng test server/certificate trust dành cho build test.
- Backend test account A/B là fixture; không dùng dữ liệu khách hàng thật.
- Network request snapshots trong CI phải redact `Authorization`, signed URLs, payload nhạy.

## 23. Hai worker và nhiều trigger đồng bộ lặp

Một hoạt động có thể được đồng bộ lặp qua nhiều đường:

- User bấm Retry hai lần.
- Network connectivity callback và WorkManager cùng chạy.
- Worker bị stop và retry lại sau lease timeout.
- App foreground gọi sync trong lúc periodic job đang chạy.
- OS khôi phục job sau reboot.
- Hai thiết bị đăng nhập cùng một account gửi ý định có operation ID tương đương (nếu backend contract cho).
- iOS background URLSession callback và app refresh lại state cùng một lúc.

**Chỉ dựa vào unique work trên một thiết bị là chưa đủ.** Test cần cả **local claim** lẫn **backend idempotency**.

### 23.1. Kiểm thử concurrency bằng barrier

~~~text
Setup:
  outbox(op-73, state=PENDING)
  server business count=0

Two concurrent workers:
  W1 waits at beforeTryClaim
  W2 waits at beforeTryClaim
  release both together

Assert:
  - at most one local worker successfully claims,
    hoặc hệ thống chứng minh safe duplicate handling;
  - nếu lease trôi/hết hạn và hai HTTP attempts xảy ra,
    server vẫn chỉ tạo một business row;
  - client cuối cùng persist cùng receipt;
  - UI không hiện hai "biên bản đã gửi".
~~~

Nếu cần chứng minh race thật, dùng **file-backed Room** và nhiều connections/threads (theo khả năng library), hoặc server integration có hai clients đồng thời. Một fake `MutableMap` không có transaction có thể test sai nếu code tự chạy tuần tự. Với backend, dùng DB unique constraint theo scope và idempotency key, kiểm thử cùng payload/khác payload với cùng key.

### 23.2. Lease expiration không đồng nghĩa worker đã chết

Lease thời gian 60 giây có thể hết khi upload đang rất chậm; worker cũ vẫn sống và callback ACK về sau. Vì vậy local receipt write phải có **compare-and-set phiên bản/owner** hoặc cơ chế idempotent update; không để callback cũ chuyển row mới từ Confirmed trở lại Pending/Unknown. Khi clock nhảy hoặc reboot, lease recovery cần chính sách riêng, không trông chờ epoch time luôn chính xác.

## 24. Recovery engine: trình tự sau cold start

App khởi động lại sau process death nên có một **reconciliation pass** trước khi khẳng định công việc đã hoàn tất.

~~~mermaid
flowchart TD
    START["Cold start / worker scheduled"] --> OPEN["Open durable DB + file manifests"]
    OPEN --> OWN{"Account/session/tenant valid?"}
    OWN -->|No| AUTH["WaitingForAuth / hide sensitive data"]
    OWN -->|Yes| CHECK{"Outbox state?"}
    CHECK -->|Confirmed| DONE["Expose receipt in owner UI"]
    CHECK -->|Pending / RetryWaiting| ELIG["Check constraints/backoff"]
    CHECK -->|Leased / InFlight / Unknown| RECON["Check lease, query server opId"]
    RECON -->|Receipt found| SAVE["Atomic save Confirmed"]
    RECON -->|Not found| ELIG
    RECON -->|Not certain| UNKNOWN["Keep Unknown, retry/reconcile safely"]
    ELIG --> FILE{"Source file valid?"}
    FILE -->|No| RESTORE["NeedsFile / user action"]
    FILE -->|Yes| CLAIM["Atomic claim and send same opId"]
    CLAIM --> RECON
    SAVE --> DONE
~~~

**Invariant khi recovery:** không tạo `op-74` chỉ vì `op-73` đang Unknown; không coi WorkInfo SUCCEEDED là server receipt nếu Worker code chưa lưu receipt; không đưa bản ghi account A vào list B.

### 24.1. Crash tại điểm commit receipt

Nếu client nhận `BB-73` và định ghi `Confirmed`, process có thể chết giữa thao tác. Với DB transaction đúng, sau restart:

- Hoặc row vẫn `Unknown`: query backend `op-73` và ghi receipt.
- Hoặc row `Confirmed(BB-73)`: không gửi lại nghiệp vụ.
- **Không** tồn tại trạng thái “Confirmed nhưng receipt không có” nếu schema/invariant yêu cầu receipt bắt buộc.

DB constraints/checks hoặc reducer nên ngăn chuyển state sai. Nếu backend receipt và cache read model được cập nhật cùng database, có thể thực hiện trong một transaction; file staged cleanup nằm ngoài DB cần được làm idempotent sau đó.

### 24.2. Recovery cần giới hạn và lối thoát

Nếu server không còn giữ idempotency record hoặc signed URL/attachment session hết hạn, client phải báo người dùng/nhân viên hỗ trợ hoặc thực hiện contract recovery rõ. Không retry vĩnh viễn trong nền làm tiêu hao pin/dữ liệu. Có thể cần một **manual conflict resolution** hoặc server query theo business ID bền vững.

## 25. Kiểm thử nhiều tầng: một test không chứng minh cả hệ thống

| Tầng | Có thể chứng minh | Không tự chứng minh |
| --- | --- | --- |
| Pure unit/fake clock | State reducer, retry logic, timestamp/backoff | Socket thật, DB transaction, OS |
| Fake transport/actor | ACK lost, response reorder, duplicate callback | Server DB idempotency thật |
| Room/Core Data integration | Atomic save, lease claim, reopening store | Android/iOS background scheduler chính sách thật |
| Mock HTTP server | Timeout/headers/body/redirect/socket error | Process death hoặc backend data durability |
| Backend integration | Idempotency DB, auth, receipt, two-client races | UI privacy, OS job scheduling |
| Worker/BGTask test APIs | Hành vi worker dưới constraints do test điều khiển | Timing/quotas thực của thiết bị |
| Device lifecycle/system harness | Cold start, network change, process kill, notification | Tất cả phiên bản OS/OEM và trường hợp server |
| End-to-end với backend test | Một intent qua network/DB/UI cùng account | Không đảm bảo mọi rare race nếu không fault injection |

**Cách làm hiệu quả:** một invariant có nhiều **test evidence** ở tầng khác nhau. Ví dụ I-04 cần test fake nhanh và backend DB concurrency; I-07 cần file-backed DB + real process kill; I-11 cần repository-level test và backend authorization denial khi B gọi đơn A.

### 25.1. Test order gợi ý trong CI

1. Chạy unit/fake clock/state machine trước (nhanh, deterministic).
2. Chạy DB/repository/Mock HTTP với fixture cô lập.
3. Chạy backend idempotency/permission contract.
4. Chạy UI/instrumentation/XCTest với network fault injection có kiểm soát.
5. Chạy device farm/manual OS process/background/low-storage matrix theo release gate.
6. Lưu evidence/counterexample để tái hiện test flaky.

**Không đánh dấu đỏ tất cả khi một test OS bị máy không hỗ trợ**; phân loại `PASS/FAIL/BLOCKED/NOT_APPLICABLE` cùng lý do. Nhưng không dùng BLOCKED để tuyên bố requirement đã đạt.

## 26. Thu thập bằng chứng mà không làm rò dữ liệu

Một bản ghi test có thể chứa:

| Field | Ví dụ fixture | Ý nghĩa |
| --- | --- | --- |
| `testCaseId` | `OF-17` | Đường kiểm thử cụ thể |
| `deviceOS` | Android API được test / iOS release cụ thể | Quy tắc lifecycle |
| `accountKey` | Opaque fixture A | Xác minh ownership |
| `operationId` | `op-73` | Định danh intent bền vững |
| `clientAttemptId` | `attempt-2` | HTTP attempt riêng |
| `serverReceipt` | `BB-73` hoặc null | Bằng chứng ACK |
| `faultPoint` | `AFTER_SERVER_COMMIT_BEFORE_ACK` | Vị trí inject |
| `localStateBefore/After` | Pending → Unknown → Confirmed | State transition |
| `serverRowCount` | 1 | Không trùng nghiệp vụ |
| `requestCount` | 2 | Phân biệt attempts với business writes |
| `processGeneration` | PID/session marker test | Chứng minh process khác |
| `fileHash` | SHA-256 fixture, không chứa payload | Integrity |
| `elapsedVirtualMs` | 3000 | Retry/backoff điều khiển |
| `readCacheRevision` | 7 → 8 | Chống stale overwrite |

**Đừng log raw token, ảnh chứng từ, PII, số điện thoại, địa chỉ khách hoặc toàn bộ HTTP body.** Nếu ETag/query/URL chứa thông tin nhạy, redact theo allowlist. Tập metric nên đủ giúp điều tra lỗi “đã gửi hai lần” mà không làm tăng rủi ro privacy.

### 26.1. Chỉ số chất lượng trước release

- Tỷ lệ recovery thành công sau process death.
- Số **duplicate business rows** sau N attempts cùng ID (phải là 0 ngoài 1 kết quả hợp lệ).
- Số outbox items kẹt Unknown/WaitingAuth quá ngưỡng theo policy.
- Thời gian xử lý từ local commit đến server receipt; phân biệt offline duration.
- Số lần rollback DB transaction/failed file verify.
- Stale read rollback incidents (rev8 bị ghi đè rev7).
- Cross-account exposure incidents (mục tiêu 0).
- Số retry storms sau outage.
- Tỷ lệ hoàn thành background sync theo OS/constraints — không là guarantee.

Dùng metrics để đặt cảnh báo về **stuck jobs/duplicate remote writes**, không chỉ tỷ lệ HTTP 200.

## 27. Ma trận 40 ca kiểm thử lỗi mạng, process và đồng bộ lặp

Mọi ca dưới đây **độc lập** trừ khi ghi rõ bước kế tiếp. Dữ liệu giả định là account A/org-1, chứng từ `op-73`, receipt `BB-73`, và read cache đơn 73 revision 7/8; các ca account B là nhánh tách riêng.

| ID | Điều kiện / thao tác fault injection | Kỳ vọng kiểm chứng |
| --- | --- | --- |
| OF-01 | Mất mạng **trước** khi lưu local | Chỉ báo “Đã lưu” sau commit, không báo giả |
| OF-02 | Ngắt giữa ghi file staging | Không có proof committed tham chiếu file hỏng |
| OF-03 | Crash sau staging trước DB commit | File mồ côi có cleanup/recovery đúng |
| OF-04 | Crash **trong** DB transaction proof+outbox | Cả hai rollback/commit, không một nửa |
| OF-05 | Crash sau DB commit trước enqueue | Scanner phục hồi outbox `op-73` |
| OF-06 | Enqueue cùng operation hai lần | Không tạo hai intent nghiệp vụ |
| OF-07 | Network offline trước request POST | Chờ constraint/backoff, outbox còn |
| OF-08 | Mất mạng khi body upload mới một phần | Không gọi Completed; retry theo protocol |
| OF-09 | Server commit `op-73` rồi cắt response | Local Unknown, query/retry cùng ID |
| OF-10 | Retry `op-73` sau ACK lost | Remote business count = 1 |
| OF-11 | Server trả lại receipt `BB-73` ở lần retry | Local Confirmed sau lưu receipt |
| OF-12 | Crash sau nhận ACK nhưng trước local receipt commit | Reconcile, cuối cùng Confirmed một lần |
| OF-13 | Crash sau local receipt commit trước UI | UI quan sát Confirmed sau cold start |
| OF-14 | Hai workers claim cùng op | Chỉ một claim hợp lệ theo lease/DB, server vẫn idempotent |
| OF-15 | Lease hết hạn khi W1 vẫn gửi | W2 không tạo duplicate remote business |
| OF-16 | R1 retry timeout, server trả 429 Retry-After | Backoff/giới hạn, không storm |
| OF-17 | Fake clock kiểm tra backoff 1s, 2s | Attempt count/time chính xác |
| OF-18 | Cancellation giữa delay | Cancellation propagation, không tự retry vô hạn |
| OF-19 | Android Activity recreate khi outbox pending | Không mất outbox, không giả process death |
| OF-20 | Android **OS process death** | Reopen Room/file; `op-73` phục hồi |
| OF-21 | Android force-stop package | Không kỳ vọng job tự chạy trong stopped state |
| OF-22 | Android reboot khi Pending | Job/recovery policy đúng, không tạo ID mới |
| OF-23 | Android WorkManager constraint offline | Không gửi khi chưa thỏa, UI Waiting |
| OF-24 | Android Worker stop ở socket | Đóng call, lưu Unknown/retry state |
| OF-25 | iOS cold restart sau kết thúc app | Manifest/URLSession mapping đúng owner |
| OF-26 | iOS user force-quit | Không hứa background relaunch như OS kill |
| OF-27 | iOS background file upload task completes | Delegate/recreate session/reconcile receipt |
| OF-28 | iOS BGTask expiration | Dừng hợp lệ, không mark success giả |
| OF-29 | iOS download temp URL callback | Move/stage trước return, verify trước publish |
| OF-30 | Read GET body bị cắt | Không commit nửa snapshot/cursor |
| OF-31 | Read delta rows cập nhật nhưng crash trước cursor | Atomic transaction, không lệch |
| OF-32 | R2 read rev8 commit trước R1 rev7 | Không rollback rev8 |
| OF-33 | 304 khi matching cache còn | Revalidate metadata, không xóa data |
| OF-34 | 304 khi cache bị clear | GET lại không validator, không Empty giả |
| OF-35 | Delta không liệt kê order 74 | Không tự xóa vì vắng mặt |
| OF-36 | Delta có tombstone order 74 | Xóa/ẩn theo contract và commit cursor |
| OF-37 | A logout khi job A đang in-flight | Không dùng token B, reconciliation theo policy |
| OF-38 | B active, response/cache/notification A tới muộn | Không rò nội dung A qua UI B |
| OF-39 | Disk full/URI grant revoked ở giữa upload | File/outbox còn nhất quán, FailedRecoverable |
| OF-40 | TalkBack/VoiceOver, Reduced Motion, offline lâu | Nhãn Pending/Unknown/Confirmed rõ, không dựa animation |

### 27.1. Biên bản kiểm thử một ca

Với **OF-09**, báo cáo đạt tối thiểu:

~~~text
Setup: DB(op-73)=PENDING, server has no proof-73
Injected fault: AFTER_SERVER_COMMIT_BEFORE_ACK
Observed: first client attempt throws network error
Local result: state UNKNOWN, no receipt yet
Server result: operation op-73 has BB-73, businessRows=1
Recovery: new coordinator queries op-73
Local final: CONFIRMED(BB-73), persisted in DB
Server final: businessRows=1 after any retries
Account: A, tenant org-1 (never token B)
Evidence: request log redacted, DB snapshots, server test counter
~~~

Không chỉ assert HTTP retry count = 2: số HTTP attempts là khác với số kết quả nghiệp vụ. Với **OF-20**, bổ sung bằng chứng PID/process generation, DB file reopen, network/scheduler conditions và OS/API.

## 28. Bài thực hành: mất ACK, process death và đồng bộ lặp trong Delivery

### 28.1. Dữ kiện bắt đầu (giả định)

App **Delivery** hoạt động trên Android và iOS. A thuộc tenant `org-1`, có quyền đơn **73**; B không có quyền đơn 73. Ảnh chứng từ của A có kích thước **30 MiB = 31.457.280 byte**, được stage trong app-private storage và có hash hợp lệ. Server hỗ trợ giao thức upload **5 phần × 6 MiB** *theo contract bài tập* và endpoint xác minh operation ID. Idempotency record `op-73` được lưu đủ lâu trong thời gian test; server cuối cùng cấp `BB-73` nếu file và nghiệp vụ hoàn tất.

**Timeline chính (chỉ kịch bản thực hành này):**

1. **T0:** User A lưu `proof-73` và outbox `op-73` trong một DB transaction, UI báo “Đã lưu trên thiết bị”.
2. **T1:** Worker A được claim, part 1 và 2 đã server ACK; **12 MiB confirmed**.
3. **T2:** Worker gửi part 3; client callback báo thêm 6 MiB đã gửi, **part 3 chưa có ACK**. Số byte attempt sent trong ví dụ là **18 MiB**.
4. **T3:** Sau khi gửi/nhận nốt phần còn lại, server finalize và commit `op-73`, sinh receipt `BB-73`, **nhưng response ACK bị cắt** trước khi client lưu receipt.
5. **T4:** OS kết thúc process ứng dụng. DB vẫn chứa operation ID và trạng thái Unknown, file staging còn nguyên. Không xóa dữ liệu ứng dụng.
6. **T5:** App được mở lại; recovery worker query server bằng `op-73`, nhận `BB-73` và commit local Confirmed.
7. **T6:** User A xem màn biên bản; UI được phép báo “Đã gửi” nhờ receipt đã persist.

**Các nhánh bổ sung độc lập**, không cộng dồn vào timeline chính:

- **Nhánh A:** Hai worker cố claim `op-73` cùng lúc trước T1.
- **Nhánh B:** Account B được chọn làm active giữa T2 và T3; không có quyền đơn 73.
- **Nhánh C:** Read cache đơn 73 có revision 7, hai GET cạnh tranh R1 rev7 và R2 rev8, R2 về trước.
- **Nhánh D:** Server trả 429/Retry-After sau một lần thất bại, test dùng fake scheduler.
- **Nhánh E:** Device hết dung lượng khi ghi file staging; DB transaction chưa commit.

**Quan trọng:** số liệu T2 dùng hai thước đo khác nhau, không lấy 18 MiB làm server-confirmed; T3 là **một thời điểm sau** với server đã nhận đầy đủ và commit. Chỉ có receipt `BB-73` khi T3/T5 xác nhận nghiệp vụ thành công.

### 28.2. Nhiệm vụ người học

1. Vẽ state machine Pending → Leased → InFlight → Unknown/RetryWaiting → Confirmed và giải thích CancelRequested.
2. Tại T2, tính `p_sent` và `p_confirmed` theo tổng 30 MiB; nêu thông tin nào được dùng để resume sau app restart.
3. Liệt kê ít nhất 8 **cửa sổ crash** từ staging tới DB commit, enqueue, server ACK, local receipt commit; nêu trạng thái phục hồi.
4. Viết schema Room/outbox với `UNIQUE(accountKey, operationId)` và method `tryClaim` atomic; test hai worker.
5. Tạo fake server idempotent giữ `op-73` và receipt; khi ACK lost, client không tự sinh operation ID mới.
6. Viết Kotlin `runTest` test retry 1s/2s bằng virtual scheduler, không dùng `Thread.sleep`.
7. Dựng Mock HTTP test cho body bị cắt, 429/Retry-After và response lost after server commit.
8. Trình bày test **real process death** Android gồm hai pha, PID/Room reopen; phân biệt với Activity recreate và force-stop.
9. Viết XCTest với actor fake backend, kiểm tra `businessWrites == 1` sau resend cùng key.
10. Trình bày iOS background URLSession file upload và session relaunch, nêu điều kiện user force-quit không thể hứa tiếp tục.
11. Với nhánh B, chứng minh token A/B và file staging/account scope không thể trộn, kể cả khi UI B active.
12. Với nhánh C, kiểm tra R1 rev7 không ghi đè rev8 và cursor/rows commit cùng transaction.
13. Với nhánh D, kiểm thử retry budget/backoff và không phát request storm khi offline.
14. Với nhánh E, chứng minh không có DB proof “đã lưu” tham chiếu file staging hỏng.
15. Chọn ít nhất **20 ca OF-01…OF-40**, phân loại unit/integration/device/backend và ghi evidence cụ thể.

### 28.3. Hướng tự đối chiếu

| Bước/tình huống | Kết quả đúng |
| --- | --- |
| T0 local save | Proof+outbox cùng transaction, `op-73` tồn tại |
| T1 part ACK | **12/30 MiB = 40% server-confirmed** |
| T2 bytes sent | **18/30 MiB = 60% attempt sent**, part 3 chưa ACK |
| T2 durable checkpoint | 2 part ACK (40%), không tự đánh dấu part 3 |
| T3 server commit | `op-73` có một receipt `BB-73` trên server |
| T3 ACK bị mất | Local Unknown/PendingReconcile, chưa Confirmed |
| T4 OS process death | DB/file persisted còn; singleton/Task mất |
| T5 recovery | Query `op-73` bằng quyền A; ghi `BB-73` đúng account |
| T6 UI | “Đã gửi” chỉ sau local DB Confirmed |
| Nhánh A hai workers | Claim guard + server idempotency, business count 1 |
| Nhánh B account switch | Worker A không dùng token B, UI B không hiện proof A |
| Nhánh C read revision | Giữ revision 8, không rollback xuống 7 |
| Nhánh D retry 429 | Backoff theo policy, tôn trọng Retry-After |
| Nhánh E disk full | Không có false local commit, staging được xử lý |
| Bị force-stop | Không coi như OS process reclaim; lịch nền khác |
| User cancel khi in-flight | Cần reconcile vì server có thể đã commit |

**Tiêu chí đạt:** người học chứng minh được **durability local**, **idempotency server**, **đúng account/tenant**, **đúng thứ tự revision**, **retry bounded**, và UI không đánh đồng local save với remote ACK. Kết quả chỉ có một screenshot progress 100% hoặc một test `delay(1000)` là chưa đạt.

## 29. Các sai lầm phổ biến khi kiểm thử offline-first

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Tắt Wi-Fi một lần rồi gọi “chaos testing” | Không kiểm soát điểm fault, khó tái hiện | Fault hooks/barriers theo phase + device test |
| `sleep(500)` để “chờ request gửi” | Flaky theo CPU/network/CI | Barrier/expectation/test scheduler |
| Timeout = server chưa nhận | Có thể ACK response bị mất sau commit | Unknown + lookup/idempotency |
| Retry sinh operation ID mới | Remote tạo duplicate | Persist ID ngay khi user tạo intent |
| Chỉ dùng unique WorkManager work | Không ngăn remote duplicate, lease race | DB claim + server idempotency |
| Worker đọc `currentToken` | Account B có thể gửi dữ liệu A | Account-bound credential/owner |
| Hủy HTTP = rollback server | Cancel chỉ ở phía client | Reconcile theo operation |
| Activity recreate = process death | Không mất process/RAM như OS kill | Hai pha external process harness |
| Android force-stop = OS background reclaim | Stopped state khác scheduling | Test và báo cáo riêng |
| iOS terminate = mọi force-quit/OS termination | Background relaunch policy khác nhau | Tách scenario và giới hạn bằng chứng |
| RAM fake = durability test | RAM bị reset khi process death | File-backed DB + reopen |
| Server fake tuần tự = concurrency-safe idempotency | Không thử hai request đồng thời | Unique DB transaction/backend race test |
| WorkInfo SUCCEEDED = receipt | Worker có thể return success sai | Assert server receipt và local DB |
| Read delta thiếu item = deleted | Delta chỉ chứa thay đổi | Tombstone/contract |
| Lưu cursor trước upsert rows | Crash làm mất data khi resume | Transaction atomic |
| Revision response cuối ghi đè | Arrival order không là server order | Revision/generation check |
| Refresh UI trực tiếp từ HTTP rồi cache DB | Hai nguồn sự thật nhấp nháy | UI observe local SSOT |
| Data offline A hiện khi B login | Rò account/tenant | Privacy shell + scoped DB/cache |
| 401/403 đều retry như DNS | Che revoke/quyền không hợp lệ | NeedsAuth/Denied riêng |
| Dùng log raw Authorization/payload trong CI | Lộ secret/PII | Redact/fixture/allowlist |
| Crash giữa file/DB mà vẫn báo “Đã lưu” | Local state không hoàn chỉnh | Staging + transaction + recovery |
| Gắn nút Pause khi server không hỗ trợ resume | Lời hứa sai với user | Cancel/Retry đúng protocol |
| Retry vô hạn khi server 429 | Pin và server bị quá tải | Budget/jitter/Retry-After |
| Background jobs chạy đúng giờ như cron | OS quota/expiration không đảm bảo | Best-effort + foreground revalidation |

## 30. Checklist trước khi phát hành và nguồn tham khảo

### 30.1. Checklist kỹ thuật

- [ ] Có state machine Outbox/Unknown/Confirmed và các invariants được định nghĩa.
- [ ] User chỉ nhận “Đã lưu offline” sau DB/file commit đúng contract.
- [ ] Proof, outbox và manifest có owner/account/tenant/operation ID bất biến.
- [ ] Client không tạo operation ID mới khi retry/relaunch cùng một ý định.
- [ ] Backend có idempotency/unique constraint và test cùng key tuần tự/đồng thời.
- [ ] ACK lost after server commit được reconcile, không chuyển timeout thành remote failure chắc chắn.
- [ ] Local receipt chỉ được ghi Confirmed sau response/lookup đã được kiểm tra và commit DB.
- [ ] DB claim/lease, retry state và stale callback có conditional update/generation guard.
- [ ] Room/Core Data/SQLite transaction bảo đảm proof/outbox và read rows/cursor nhất quán.
- [ ] File staging, checksum, quota, cleanup và lỗi disk/URI grant được kiểm thử.
- [ ] Không xóa pending write outbox bằng cache eviction của dữ liệu đọc.
- [ ] Read delta/tombstone/pagination/ETag/304 có recovery riêng khi fault.
- [ ] Đã có fake clock, fake transport, barrier và test không phụ thuộc sleep tùy tiện.
- [ ] Mock HTTP test mô phỏng response partial, socket cut và rate limiting.
- [ ] Android WorkManager Test APIs đã kiểm tra job flow; device tests có real process death.
- [ ] Android force-stop/reboot/OS kill/recreate được báo cáo thành các scenario khác nhau.
- [ ] iOS URLSession/background session, file upload, delegate relaunch và BGTask expiration được test.
- [ ] iOS user force-quit không bị tuyên bố tương đương OS process death.
- [ ] Token, cache, outbox và file luôn scoped theo account/tenant, không dùng active token cho job cũ.
- [ ] Hành vi 401/403/revoke khác lỗi mạng offline tạm; có reauthorization policy.
- [ ] UI có Pending/Waiting/Unknown/Confirmed và nhãn accessibility, không dựa vào animation.
- [ ] Test fixtures/telemetry không lộ token, signed URL, ảnh hoặc PII.
- [ ] Ma trận OF-01…OF-40 có bằng chứng phù hợp từng tầng, kết quả PASS/FAIL/BLOCKED minh bạch.
- [ ] Framework đa nền tảng nếu sử dụng vẫn kiểm thử native WorkManager, URLSession, file/permission và lifecycle.

### 30.2. Câu hỏi tự kiểm tra

1. Vì sao timeout sau POST có thể là “outcome unknown” thay vì “server chưa nhận”?
2. Nếu server đã tạo `BB-73` và HTTP response bị cắt, client nên dùng ID nào để recovery?
3. Tại sao một WorkManager unique work không đủ bảo đảm exactly-once business effect?
4. Nếu crash sau DB commit trước enqueue, outbox có cần bị mất không?
5. Vì sao process death khác Activity recreation và Android force-stop?
6. Vì sao iOS force-quit khác OS termination với background URLSession?
7. Nếu W1 mất lease sau 60s nhưng request vẫn chạy, W2 gửi lại có bắt buộc sinh duplicate không?
8. Read cache có rows revision 8 nhưng cursor revision 7 thì transaction đang vi phạm gì?
9. Vì sao delta không có đơn 74 chưa đủ để xóa đơn 74?
10. Sau A logout/B login, background operation `op-73` được phép dùng token B không?
11. Với upload 18 MiB sent và 12 MiB ACK, progress nào thực sự có checkpoint?
12. Test fake in-memory có chứng minh file/DB vẫn còn sau process death không?
13. Khi HTTP trả 403 revoke, có được hiện cached data như một lỗi offline bình thường không?
14. Khi user bấm Cancel ở 99%, có thể khẳng định server rollback không?
15. Khi iOS download callback nhận temp file, có thể đợi sang một callback sau mới move file không?

**Đáp án định hướng:** (1) server có thể đã commit nhưng response mất; (2) **`op-73`**, không sinh ID mới; (3) OS có retry/lease race, backend cần idempotency; (4) không, scanner có thể enqueue lại; (5) khác vòng đời/process/package stopped state; (6) user intent/OS relaunch policy khác; (7) không nếu server idempotent; (8) cursor/data phải commit atomic; (9) xóa phải có tombstone/contract; (10) không; (11) **12/30 = 40% ACK**, 18/30 = 60% sent chỉ là attempt; (12) không, cần file-backed DB/reopen/real kill; (13) không, xử lý quyền; (14) không, phải reconcile; (15) phải move/stage khi callback còn hiệu lực.

### 30.3. Tài liệu chính thức để đối chiếu theo SDK/OS

- Android — [Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first): local SSOT, read/write sync, offline recovery.
- Android — [Room persistence library](https://developer.android.com/training/data-storage/room): transaction, DAO, migrations và durable storage.
- Android — [WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent): persistent work, constraints, retry, stop/cancel.
- Android — [Testing WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent): test driver, worker tests, controlled constraints.
- Android — [Long-running workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running): foreground and job quota restrictions.
- Kotlin — [Coroutine test tools](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): virtual scheduler, `runTest`, delay control.
- OkHttp — [MockWebServer](https://square.github.io/okhttp/): Mock HTTP server trong bộ thư viện OkHttp (kiểm tra dependency/version).
- Apple — [URLSession](https://developer.apple.com/documentation/foundation/urlsession): HTTP task lifecycle, cancellation, background transfer.
- Apple — [Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background): session relaunch, file-based upload, download temp.
- Apple — [Background Tasks](https://developer.apple.com/documentation/backgroundtasks): `BGTaskScheduler`, expiration, scheduling limits.
- Apple — [Core Data](https://developer.apple.com/documentation/coredata): persisted model, transaction/background context.
- Apple — [XCTest asynchronous tests](https://developer.apple.com/documentation/xctest/asynchronous-tests-and-expectations): test async, expectations và timeouts.
- HTTP — [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110): request semantics, 202/304/conditional requests và status.
- HTTP — [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111): HTTP cache semantics và revalidation.

**Kết luận:** một ứng dụng offline-first đáng tin không cần mạng luôn tốt, nhưng cần **kết quả có thể giải thích và khôi phục ở từng điểm cắt**. Khi local transaction và file staging đúng, server xử lý idempotently, client không nhầm mất ACK thành thất bại, dữ liệu đọc được commit cùng metadata, background job giữ đúng account và test phân biệt thật các loại process/OS termination, người dùng có thể tin vào cả “Đã lưu trên thiết bị” lẫn “Đã được server xác nhận” — ngay cả sau khi mất mạng hoặc app được mở lại nhiều lần.

