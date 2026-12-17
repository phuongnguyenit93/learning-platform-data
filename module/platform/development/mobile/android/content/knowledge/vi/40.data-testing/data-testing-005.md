# Mô phỏng máy chủ đã ghi R1 rồi ngắt kết nối trước phản hồi

Ứng dụng sổ tay Android gửi một thay đổi lên máy chủ. **Máy chủ đã ghi thành công revision R1**, nhưng kết nối bị ngắt **trước khi phản hồi HTTP đến client**. Phía ứng dụng thấy một lỗi mạng. Câu hỏi: *Có nên gửi lại không? Nếu gửi lại thì làm thế nào để không tạo bản ghi trùng, không mất dữ liệu và không đánh dấu “đã đồng bộ” khi chưa nhận được xác nhận?*

Đây là tình huống **ambiguous commit** (kết quả commit chưa thể biết từ phía client): một lỗi kết nối không cho biết side effect trên máy chủ đã xảy ra hay chưa. Nếu client mặc định “lỗi mạng = máy chủ chưa ghi”, retry có thể ghi trùng. Nếu client mặc định “máy chủ chắc đã ghi”, có thể đánh dấu synced sai khi thực tế request chưa đến máy chủ.

Bài thuộc chương **Kiểm thử dữ liệu** của chương trình **ANDROID_APPLICATION_DEVELOPMENT**: phát triển Android bằng Kotlin và Jetpack Compose, quản lý trạng thái với ViewModel và Flow, lưu dữ liệu Room, đồng bộ ngoại tuyến bằng WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành Google Play. Bài này tập trung cụ thể vào **mô phỏng máy chủ đã ghi R1 rồi đóng kết nối trước phản hồi**, sau đó chứng minh việc retry của app giữ đúng dữ liệu.

> **Phạm vi và giả định:** Trong bài, **R1 là revision đầu tiên của một ghi chú trên máy chủ**, không phải mã HTTP, cũng không phải WorkManager retry lần 1. Dữ liệu thử nghiệm là giả định do bài đặt ra; không có máy chủ thật hoặc test được thực thi trong tài liệu. Mỗi trường hợp kiểm thử độc lập nếu không ghi rõ là một chuỗi.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Trình bày ba khả năng khi client gặp lỗi mạng trong thao tác ghi.
2. Mô tả chính xác thứ tự **server commit R1 → ngắt kết nối → client chưa có ACK**.
3. Phân biệt `network request completed`, `server transaction committed` và `client acknowledged`.
4. Giải thích vì sao timeout/EOF/connection reset không đồng nghĩa máy chủ đã rollback.
5. Thiết kế một thao tác ghi có `operationId`/`Idempotency-Key` ổn định khi retry.
6. Nêu điều kiện server phải lưu kết quả idempotency cùng thay đổi nghiệp vụ một cách nguyên tử.
7. Phân biệt số lần HTTP request, số lần xử lý request và số lần tạo bản ghi/revision thật.
8. Tạo một fault-injection server giả giữ “R1 đã tồn tại” rồi đóng socket trước khi gửi header HTTP.
9. Dùng `MockWebServer`/dispatcher hoặc một fake protocol có kiểm soát để tái hiện sự cố.
10. Giải thích vì sao chỉ `enqueue(DISCONNECT_AT_START)` không phải mô phỏng tương đương.
11. Kiểm thử client không đánh dấu `pendingSync=false` sau lỗi không rõ kết quả.
12. Kiểm thử retry gửi **cùng payload logic, cùng key** và nhận lại ACK cũ.
13. Kiểm thử server không tạo R2 hoặc một note remote thứ hai do cùng operation.
14. Kiểm thử cùng key nhưng payload thay đổi bị từ chối thay vì tái sử dụng nhầm.
15. Quản lý outbox và trạng thái đồng bộ trong Room qua app/process restart.
16. Phân biệt `localVersion`, `remoteRevision`, `operationId` và `clientNoteId`.
17. Ngăn ACK đến muộn của thao tác R1 làm note phiên bản local mới bị coi là synced.
18. Cấu hình retry/backoff/constraints WorkManager mà không tự nhân đôi side effects.
19. Xử lý đăng xuất/chuyển tài khoản trong khi có request chưa nhận ACK.
20. Tách unit policy tests, HTTP integration tests, Room persistence tests, WorkManager tests và E2E.
21. Viết các trường hợp lỗi trước commit, sau commit, phản hồi bị cắt và phản hồi đã nhận.
22. Nêu giới hạn của bộ giả lập in-memory so với server transaction bền vững thật.
23. Tạo ma trận nghiệm thu và báo cáo PASS/FAIL/NOT RUN trung thực.
24. Mô tả những tính chất **không thể bảo đảm chỉ bằng retry client** khi server không hỗ trợ idempotency.

## 2. Dữ liệu tình huống R1

Ứng dụng dùng một ghi chú cục bộ đã được lưu trong Room. Đây là fixture xuyên suốt:

| Thuộc tính | Giá trị giả định | Vai trò |
| --- | --- | --- |
| Tài khoản đã xác thực | `user-a` | Chủ sở hữu của thao tác. |
| Note cục bộ | `note-a-101` | `clientNoteId` ổn định. |
| Title | `Kế hoạch tuần` | Dữ liệu nghiệp vụ. |
| Body | `Chuẩn bị kế hoạch ngoại tuyến.` | Nội dung thử nghiệm không nhạy cảm. |
| Phiên bản local | `localVersion=1` | Phiên bản của bản nháp đã commit. |
| Outbox operation | `op-a-101-v1` | ID thao tác đồng bộ duy nhất, tạo tại local commit. |
| Idempotency key | `op-a-101-v1` | Key dùng **lại** trên mọi lần gửi của cùng thao tác. |
| Server remote ID | `remote-501` | ID ghi chú phía server trả về. |
| Revision sau commit | **`R1`** | Remote revision đầu tiên. |
| Trạng thái local ban đầu | `pendingSync=true` | Note được lưu trên thiết bị nhưng chưa có ACK. |
| Lần HTTP đầu | Request được gửi, server commit R1, socket bị đóng | Client không có response. |
| Lần HTTP thứ hai | Cùng operation ID và cùng nội dung | Server dedupe, trả lại ACK của R1. |

**Không giả định** R1 là mã request. R1 ở đây là giá trị **revision do máy chủ tạo/ghi thành công**. Nếu dịch vụ thật dùng version number, ETag hay sequence number khác, cần map sang tương đương theo hợp đồng API.

### 2.1. Kết quả kỳ vọng sau lượt 1

- Trên máy chủ giả: có **một** note remote `remote-501` ở revision `R1`.
- Trong idempotency ledger của server: `(user-a, op-a-101-v1)` đã có kết quả R1.
- Client: bắt được lỗi I/O khi đọc response; **không** có ACK hợp lệ.
- Trong Room của client: note vẫn tồn tại, `pendingSync=true`; outbox entry còn để retry.
- Không thông báo cho người dùng “đã đồng bộ” hoặc “máy chủ chưa hề lưu”.

### 2.2. Kết quả kỳ vọng sau lượt 2

- Client gửi **chính cùng operation**.
- Server phát hiện key đã commit, trả cùng `remote-501 / R1`.
- **Tổng request HTTP = 2**, nhưng **số lần ghi nghiệp vụ tạo R1 = 1**.
- Client xác minh ACK và cập nhật Room: `remoteRevision="R1"`, `pendingSync=false` **chỉ nếu note chưa có phiên bản local mới hơn**.
- Ghi chú trên máy không bị mất; không có remote note trùng.

## 3. Sơ đồ thời gian của lỗi mất phản hồi

```mermaid
sequenceDiagram
    participant UI as Compose / ViewModel
    participant DB as Room + Outbox
    participant WM as WorkManager
    participant C as HTTP client
    participant S as Server + Idempotency ledger

    UI->>DB: Commit note localVersion=1 + op-a-101-v1
    DB-->>UI: Đã lưu trên thiết bị
    WM->>DB: Lấy operation pending
    WM->>C: Gửi op-a-101-v1
    C->>S: POST, key=op-a-101-v1
    S->>S: Transaction commit remote-501, revision R1 + ledger
    S--xC: Đóng kết nối trước HTTP response
    C-->>WM: IOException / không có ACK
    WM->>DB: Giữ note pending, outbox còn
    Note over WM,DB: Retry có giới hạn, chờ mạng phù hợp
    WM->>C: Gửi lại cùng op-a-101-v1
    C->>S: POST, cùng key và cùng payload
    S->>S: Tìm ledger, không ghi R2
    S-->>C: 200 OK + remote-501 + R1
    C-->>WM: ACK đã xác thực
    WM->>DB: Transaction xác nhận op v1
    DB-->>UI: Sync state mới qua Flow
```

Hai mốc **không thể nhập làm một**:

1. `COMMITTED_ON_SERVER`: server đã ghi dữ liệu bền vững theo hợp đồng.
2. `ACK_OBSERVED_BY_CLIENT`: client đã thực sự nhận và kiểm tra phản hồi.

Kết nối có thể rơi **ở giữa** hai mốc. Bài phải test trạng thái ở đúng khoảng đó, không chỉ test một lần server trả `200 OK` bình thường.

## 4. Ba thế giới có cùng triệu chứng ở client

Giả sử client chỉ nhận một `IOException`. Có ít nhất ba khả năng:

| Trường hợp | Trên server | Tại client | Retry không idempotency có thể gây gì? |
| --- | --- | --- | --- |
| **F0: trước khi server nhận request** | Chưa có thay đổi. | Không có ACK. | Retry thường tạo bản ghi đầu tiên. |
| **F1: server nhận request nhưng rollback/lỗi trước commit** | Chưa có thay đổi được commit. | Không có ACK hoặc response lỗi. | Retry thường là thao tác đầu tiên thực sự ghi. |
| **F2: server đã commit R1, response thất lạc** | Đã có R1. | Không có ACK. | Retry có thể tạo R2/ghi trùng nếu server không dedupe. |

**Bài tập chính là F2**, không phải F0. Nếu test dùng mock cho HTTP client ném IOException **trước khi server chạy**, test chỉ chứng minh client biết retry khi có lỗi, **không chứng minh** cách ứng dụng tránh duplicate sau một lần ghi đã commit.

### 4.1. HTTP 500 không tương đương đứt kết nối

Một response `HTTP 500` **đã có status code** (và có thể body). Trong tình huống R1, client **không hề nhận response**; điều client quan sát được thường là EOF, socket closed, connection reset, stream reset hoặc timeout. Không test bằng cách server trả `500` rồi gọi đó là “ngắt kết nối trước phản hồi”.

Tuy nhiên, **HTTP 500 cũng có thể đến sau khi server đã ghi** nếu server lỗi trong bước tạo response. Vì vậy về mặt nghiệp vụ, status 5xx không phải bằng chứng chắc chắn thay đổi đã rollback. Protocol phải nói rõ các hợp đồng.

### 4.2. Tại sao không thể nhìn IOException để quyết định server state?

Lớp transport biết request/response bytes và trạng thái socket; nó **không biết** database transaction của server đã commit hay chưa. Không có một API OkHttp/Retrofit nào suy ra “server đã ghi R1” chỉ từ exception. Muốn đạt kết quả đúng cần hỗ trợ của **giao thức và phía server**.

## 5. Định nghĩa hợp đồng idempotency trước khi viết test

**Idempotent retry** nghĩa là gửi nhiều lần **cùng một thao tác logic** phải có kết quả nghiệp vụ tương đương gửi một lần. Với API ghi note có side effect, điều này phải được server triển khai rõ ràng.

### 5.1. Request minh họa

```http
POST /v1/notes/upsert HTTP/1.1
Authorization: Bearer <test-token-A>
Content-Type: application/json
Idempotency-Key: op-a-101-v1

{
  "clientNoteId": "note-a-101",
  "localVersion": 1,
  "baseRevision": null,
  "title": "Kế hoạch tuần",
  "body": "Chuẩn bị kế hoạch ngoại tuyến."
}
```

Token ở đây là **placeholder** trong tài liệu; không sử dụng token production hoặc log credentials trong test. Server xác định `accountId` từ **session đã được xác thực**, không tin một trường `accountId` do client tự điền làm quyền.

### 5.2. ACK minh họa

```json
{
  "operationId": "op-a-101-v1",
  "clientNoteId": "note-a-101",
  "remoteId": "remote-501",
  "revision": "R1"
}
```

**Chính sách retry:** Retry `op-a-101-v1` phải giữ nguyên key, payload logic, account context và precondition version đã chọn. Không tự tạo `op-a-101-v2` chỉ vì HTTP lần đầu bị timeout.

### 5.3. Scope key trên server

Key nên được định danh theo **principal/tenant đã xác thực + operation key**, không coi `op-a-101-v1` toàn cầu tự mang quyền. Một request có key trùng nhưng payload khác phải bị từ chối theo policy (ví dụ `409 Conflict` hoặc `422`), **không ghi lại rồi âm thầm thay đổi dữ liệu**.

Server cũng phải giữ ledger trong một **retention window** đủ dài so với retry window của client. Nếu ledger bị xóa trước khi retry, cùng key có thể bị xử lý như request mới. Không tuyên bố “exactly once mãi mãi” khi có TTL, dọn dữ liệu, cache loss hoặc thay đổi hợp đồng API.

### 5.4. Atomicity quan trọng hơn một cache key

Server nên commit:

```text
BEGIN TRANSACTION
  verify principal + request fingerprint + precondition
  if key already committed: reuse previous outcome
  else:
      apply business change: note remote-501 -> revision R1
      insert idempotency ledger:
          principal, key, request fingerprint, remote-501, R1, response
COMMIT TRANSACTION
-- CHỈ SAU COMMIT MỚI được gửi ACK
```

Nếu server **ghi note rồi crash trước khi ghi ledger**, retry không tìm được ledger và có thể ghi trùng. Nếu server **ghi ledger rồi không ghi note**, retry có thể trả ACK giả. Bởi vậy cả side effect và ledger phải được phối hợp nguyên tử theo cơ chế transaction/unique constraint đúng của backend.

## 6. Phân biệt ID của note, operation và revision

| Giá trị | Ai tạo? | Thời hạn | Dùng để làm gì? |
| --- | --- | --- | --- |
| `clientNoteId=note-a-101` | Client khi tạo note local. | Ổn định theo ghi chú. | Nhận diện thực thể note local. |
| `operationId=op-a-101-v1` | Client khi commit một thay đổi cần sync. | Ổn định **cho một thao tác**. | Key retry/idempotency. |
| `localVersion=1` | Client trong local transaction. | Tăng khi nội dung sửa. | Ngăn ACK cũ xóa trạng thái dirty của phiên bản mới. |
| `remoteId=remote-501` | Server sau khi ghi note. | Ổn định theo remote note. | Map local/remote. |
| `remoteRevision=R1` | Server khi commit lần đầu. | Thay đổi theo remote updates. | Đồng bộ theo revision/conflict. |
| `workRequestId` | WorkManager khi enqueue. | Theo một work request. | Theo dõi lịch và trạng thái Worker. |

**Không dùng `WorkRequest.id` làm idempotency key duy nhất** nếu mỗi retry/re-enqueue có thể tạo một work request mới. Operation key thuộc dữ liệu nghiệp vụ và phải **được giữ bền vững trong Room**.

### 6.1. Lượt chỉnh sửa mới phải có key mới

- Lượt đầu: local v1, op `op-a-101-v1`, server tạo R1.
- Người dùng sửa tiếp: local v2, op `op-a-101-v2`, gửi với baseRevision thích hợp sau khi v1 được hòa giải.
- Không reuse key v1 cho **payload v2**; server phải coi đó là mismatch, không tự cập nhật R1.

### 6.2. Không đồng nhất revision với số HTTP request

Hai request cùng key có thể đều được server nhận, nhưng ledger bảo đảm kết quả remote vẫn **R1**, không sinh R2. Phép đo có ích là **HTTP request count = 2; unique committed operation = 1; unique business write = 1**.

## 7. Trạng thái ứng dụng khi server đã commit nhưng client chưa biết

Một state model an toàn:

```kotlin
sealed interface SyncUiState {
    data object SavedLocally : SyncUiState
    data object Syncing : SyncUiState

    data object WaitingToRetry : SyncUiState

    data class Synced(
        val remoteRevision: String
    ) : SyncUiState

    data object NeedsLogin : SyncUiState
    data class Conflict(
        val reason: String
    ) : SyncUiState
}
```

Khi lượt đầu bị mất response, `WaitingToRetry` không nhất thiết có nghĩa server chưa nhận dữ liệu. UI phù hợp:

> “Đã lưu trên thiết bị. Chưa xác nhận được kết quả đồng bộ; ứng dụng sẽ thử lại khi đủ điều kiện.”

Không hiển thị “Không lưu được ghi chú” nếu Room đã commit. Cũng không hiển thị “Đã đồng bộ R1” chỉ vì test server fixture biết R1 tồn tại — **client thật chưa có bằng chứng ACK**.

### 7.1. WorkManager Result không phải đồng bộ nghiệp vụ

- `Result.retry()`: Worker sẽ được thử lại theo policy; **không** xác định server đã ghi hay chưa.
- `Result.success()`: Worker hoàn thành công việc theo hợp đồng code; không tự chứng minh note đã sync nếu code chưa kiểm tra ACK.
- `Result.failure()`: Lỗi không thể/không nên retry tự động theo policy; note local vẫn phải được bảo toàn.

Không dùng một boolean `networkError` để tự động đổi mọi note thành `pendingSync=false` hoặc xóa outbox.

## 8. Luồng đúng khi người dùng đang offline

```mermaid
flowchart LR
    A["Compose editor"] --> B["Room transaction: note + outbox"]
    B --> C["Flow hiển thị Đã lưu trên thiết bị"]
    C --> D["WorkManager chờ network"]
    D --> E["HTTP operationId ổn định"]
    E --> F{"Có ACK hợp lệ?"}
    F -- "Có" --> G["Room transaction ghi revision, cập nhật pending"]
    F -- "IOException / unknown" --> H["Giữ pending, retry cùng key"]
    F -- "409/401" --> I["Reconcile / reauth theo hợp đồng"]
    H --> D
```

**Room trước, network sau:** Đây là kiến trúc offline-first. Khi người dùng lưu note, app cần bền vững ngay trên thiết bị. Network sync có thể chậm, thất bại hoặc không rõ kết quả mà **không làm mất bản note đã commit local**.

### 8.1. Khi nào tạo outbox?

Tạo outbox operation **trong cùng transaction Room với thay đổi note**. Nếu tạo note mà không tạo outbox, process bị kill ngay sau đó có thể làm note không bao giờ sync. Nếu tạo outbox mà note chưa commit, Worker có thể gửi dữ liệu chưa tồn tại trong DB.

### 8.2. Worker có thể bị dừng ở mọi điểm

Ứng dụng không thể dựa vào một lambda/`viewModelScope` sống tới khi nhận HTTP response. Outbox phải lưu **key, payload hoặc dữ liệu snapshot đủ tái tạo đúng request, phiên bản, account** để Worker mới gửi lại sau process restart.

## 9. Mô hình hóa kết quả upload theo độ chắc chắn

```kotlin
sealed interface UploadOutcome {
    data class Acknowledged(
        val operationId: String,
        val clientNoteId: String,
        val remoteId: String,
        val remoteRevision: String
    ) : UploadOutcome

    data object UnknownAfterTransportError : UploadOutcome
    data object AuthenticationRequired : UploadOutcome
    data object ConflictNeedsReconciliation : UploadOutcome
    data class PermanentRejection(
        val reasonCode: String
    ) : UploadOutcome
}
```

Điều quan trọng là **UnknownAfterTransportError** không biến thành `FailedOnServer`. Transport error chứng minh **không có ACK hợp lệ đến client**, không chứng minh server có hay không có R1.

### 9.1. Mapping lỗi theo hợp đồng

| Client quan sát | Có biết server đã commit không? | Hướng xử lý |
| --- | --- | --- |
| `200/201` + ACK hợp lệ, operation/revision khớp | Có bằng chứng ACK theo hợp đồng | Ghi Room transaction ACK. |
| EOF/connection reset trước response | **Không** | Giữ pending; retry cùng key/hòa giải. |
| Read timeout khi chờ response | **Không** | Giữ pending; retry cùng key. |
| HTTP 503 | Theo API; nhiều khi vẫn không chắc | Không xóa note; retry idempotent. |
| HTTP 401 | Yêu cầu auth/relogin theo API | Không dùng token của tài khoản B để xử lý op A. |
| HTTP 409 key mismatch | Có mâu thuẫn trong giao thức thao tác | Không gửi tiếp bằng cùng key với payload khác; điều tra/reconcile. |
| HTTP 409 baseRevision conflict | Có xung đột cập nhật | Chính sách merge/conflict riêng. |
| HTTP 400 input invalid | Server từ chối theo contract | Thường không retry tự động mãi. |

Có thể có API thiết kế status codes khác; test phải bám **hợp đồng backend**, không kết luận từ HTTP status một cách trừu tượng.

## 10. Tại sao một mock IOException chưa đủ?

Ví dụ test thiếu bằng chứng:

```kotlin
class AlwaysFailingApi : SyncApi {
    override suspend fun upload(
        operation: PendingOperation
    ): UploadOutcome {
        return UploadOutcome.UnknownAfterTransportError
    }
}
```

Dù test client giữ `pendingSync=true`, **máy chủ trong fixture chưa hề ghi R1**. Test này chỉ kiểm tra policy khi transport error.

Để mô phỏng đúng đề bài, cần **một server fake có state**:

1. Request được server fake **nhận** và được validate.
2. Nó **commit một record R1** vào store/ledger fake.
3. Nó **đóng transport** trước khi gửi response.
4. Test kiểm tra **R1 đã tồn tại trong store giả**.
5. Client nhận lỗi I/O và vẫn giữ outbox.
6. Retry dùng key/payload không đổi.
7. Server trả ACK gốc mà không tăng số lần ghi.

### 10.1. Thời điểm fault injection phải nằm **sau commit**

```text
Không đúng mục tiêu: disconnect trước request → không biết server đã ghi.
Đúng mục tiêu:   nhận request → COMMIT R1 → disconnect trước response.
Khác mục tiêu:  trả HTTP 500 → vẫn có HTTP response.
Khác mục tiêu:  cắt body sau headers → client có thể đã thấy status 200.
```

Muốn bảo đảm ordering cần **điểm chèn fault rõ**, không chỉ bật airplane mode bất kỳ lúc nào rồi dựa vào may rủi.

## 11. Hai cách tạo server thử nghiệm

### 11.1. Cấp thấp: fake protocol thuần Kotlin

Một fake API không dùng socket có thể thực hiện:

```text
sync(op) lần 1:
    ledger.persist(op) thành R1
    throw SimulatedResponseLost

sync(op) lần 2:
    ledger.find(op.key) = R1
    return ACK(R1)
```

Ưu điểm: nhanh, deterministic, kiểm được chính sách retry/ledger. Giới hạn: **không kiểm thử serialization, HTTP headers, OkHttp IOException hay đóng socket thật**.

### 11.2. Cấp tích hợp HTTP: `MockWebServer`

Dùng `MockWebServer` trong test có client OkHttp/Retrofit thật. Một `Dispatcher` xử lý request, ghi state vào fake remote store **trước khi trả `MockResponse`** có chính sách ngắt socket.

Khi đó có thể kiểm thử:

- Request method/path/header/body thực sự được gửi.
- Server-side simulated commit đã xảy ra.
- Transport thực bị ngắt trước response.
- Client nhận lỗi I/O đúng nhánh.
- Retry tạo request thứ hai cùng key/payload.
- Server dedupe và trả ACK cũ.

**Giới hạn:** Store in-memory trong test **không chứng minh cơ sở dữ liệu remote chịu được crash**. Nếu yêu cầu “đã ghi bền vững” ở backend thật, cần test transaction/unique constraint trên một DB thật ở server và có thể test restart riêng.

## 12. Chọn một phiên bản API của MockWebServer

Các phiên bản MockWebServer **khác nhau về namespace và builder**:

| Dòng ví dụ | Kiểu API | Lưu ý |
| --- | --- | --- |
| OkHttp **4.x**, `okhttp3.mockwebserver` | `MockResponse().setSocketPolicy(...)`, `Dispatcher` | Dùng xuyên code ví dụ ở bài này. |
| OkHttp **5.x**, `mockwebserver3` | `MockResponse.Builder()`, socket effects và API mới | Cần chuyển đổi theo docs/release thực tế, không copy import 4.x. |

Ví dụ Gradle cho **bộ test minh họa 4.x**:

```kotlin
dependencies {
    // Chỉ là phiên bản cụ thể để khớp API snippet.
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
    testImplementation("com.squareup.okhttp3:okhttp:4.12.0")
    testImplementation("junit:junit:4.13.2")

    // Trong project thật dùng cùng OkHttp major version
    // với Retrofit/HTTP client của app và version catalog.
}
```

Các dependency chỉ nằm trong **test source set** phù hợp. Nếu dự án đã dùng OkHttp 5.x, không kéo 4.x vào song song mù quáng; port test sang `mockwebserver3`, builder/socket effect theo version đó. Điều quan trọng nhất là **thứ tự commit rồi disconnect**, không phải cú pháp riêng của thư viện.

## 13. Mô hình remote store giả có idempotency ledger

Trước hết viết một fake server store có state rõ và thread-safe **trong phạm vi một test**. Nó lưu cả kết quả nghiệp vụ và kết quả operation.

### 13.1. Kết quả ghi

```kotlin
data class RemoteAck(
    val operationId: String,
    val clientNoteId: String,
    val remoteId: String,
    val revision: String
) {
    fun toJson(): String =
        """
        {
          "operationId":"op-a-101-v1",
          "clientNoteId":"note-a-101",
          "remoteId":"remote-501",
          "revision":"R1"
        }
        """.trimIndent()
}

sealed interface CommitResult {
    data class Created(
        val ack: RemoteAck
    ) : CommitResult

    data class Replayed(
        val ack: RemoteAck
    ) : CommitResult

    data object PayloadMismatch : CommitResult
}
```

`toJson` ở đây là **fixture cố định đúng một operation** của bài, không phải serializer tổng quát. Trong project thật phải dùng JSON adapter production hoặc escape/serialize fields, không ghép strings thủ công cho dữ liệu người dùng.

### 13.2. Store giữ R1 và đếm lần ghi thật

```kotlin
class FakeRemoteLedger {
    private data class Entry(
        val requestBody: String,
        val ack: RemoteAck
    )

    private val lock = Any()

    private val completed =
        mutableMapOf<Pair<String, String>, Entry>()

    private val remoteRecords =
        mutableMapOf<Pair<String, String>, RemoteAck>()

    var physicalWrites: Int = 0
        private set

    fun commit(
        accountId: String,
        key: String,
        requestBody: String
    ): CommitResult = synchronized(lock) {
        val identity = accountId to key
        val existing = completed[identity]

        if (existing != null) {
            return@synchronized if (
                existing.requestBody == requestBody
            ) {
                CommitResult.Replayed(existing.ack)
            } else {
                CommitResult.PayloadMismatch
            }
        }

        // Chỉ fixture đầu trong bài được chấp nhận.
        require(accountId == "user-a")
        require(key == "op-a-101-v1")

        val ack = RemoteAck(
            operationId = key,
            clientNoteId = "note-a-101",
            remoteId = "remote-501",
            revision = "R1"
        )

        // Mô phỏng một transaction nguyên tử dưới lock
        // trong process test (KHÔNG phải disk DB thật).
        remoteRecords[accountId to ack.remoteId] = ack
        completed[identity] = Entry(requestBody, ack)
        physicalWrites += 1

        CommitResult.Created(ack)
    }

    fun findRecord(
        accountId: String,
        remoteId: String
    ): RemoteAck? = synchronized(lock) {
        remoteRecords[accountId to remoteId]
    }

    fun committedCount(): Int = synchronized(lock) {
        completed.size
    }
}
```

**Tính chất của fake này:**

- `physicalWrites` chỉ tăng khi operation mới được tạo, **không tăng vì request retry**.
- `completed[(accountId,key)]` lưu payload gốc và ACK.
- Cùng key + cùng request body → `Replayed(R1)`.
- Cùng key + body khác → `PayloadMismatch`, **không tự ghi R2**.
- Lock mô phỏng xử lý đồng thời trong **một process test**.

**Giới hạn rất quan trọng:** `synchronized` và map RAM **không** cung cấp durability/transaction thật qua server crash. Test này chứng minh logic idempotency giả trong điều kiện nêu, không chứng minh backend production đã dùng unique index, transaction hoặc fsync đúng. Với hệ thống phân tán, kiểm thử server DB và failover riêng.


## 14. Chèn lỗi HTTP đúng **sau** khi remote store đã ghi R1

Với API MockWebServer 4.x đã chọn, `SocketPolicy.DISCONNECT_AFTER_REQUEST` khiến server đóng socket sau khi nhận request nhưng trước khi gửi response. Để biết dữ liệu đã được ghi, `Dispatcher` phải **cập nhật fake remote store trước khi trả MockResponse** chứa chính sách ngắt.

### 14.1. Dispatcher của tình huống R1

```kotlin
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.RecordedRequest
import okhttp3.mockwebserver.SocketPolicy

class CommitR1ThenDropDispatcher(
    private val ledger: FakeRemoteLedger
) : Dispatcher() {

    override fun dispatch(
        request: RecordedRequest
    ): MockResponse {
        if (request.method != "POST" ||
            request.path != "/v1/notes/upsert"
        ) {
            return MockResponse()
                .setResponseCode(404)
        }

        // Test auth fixture, không phải hệ thống auth production.
        // Server thật phải xác minh credential, không nhận
        // accountId do client tự công bố.
        if (request.getHeader("Authorization") !=
            "Bearer token-test-A"
        ) {
            return MockResponse()
                .setResponseCode(401)
        }

        val operationId =
            request.getHeader("Idempotency-Key")
                ?: return MockResponse()
                    .setResponseCode(400)

        // clone() để giữ request body có thể đọc lại
        // ở server.takeRequest() trong test.
        val body = request.body.clone().readUtf8()

        val outcome = ledger.commit(
            accountId = "user-a",
            key = operationId,
            requestBody = body
        )

        return when (outcome) {
            is CommitResult.Created ->
                // Store đã ghi R1 ở trên.
                // Không gửi response header/body.
                MockResponse().setSocketPolicy(
                    SocketPolicy.DISCONNECT_AFTER_REQUEST
                )

            is CommitResult.Replayed ->
                MockResponse()
                    .setResponseCode(200)
                    .addHeader(
                        "Content-Type",
                        "application/json"
                    )
                    .setBody(outcome.ack.toJson())

            CommitResult.PayloadMismatch ->
                MockResponse()
                    .setResponseCode(409)
                    .setBody(
                        """{"error":"idempotency_key_reused"}"""
                    )
        }
    }
}
```

**Vì sao đây là fault injection đúng?** `ledger.commit(...)` trả `Created` **sau khi** fake store ghi `remote-501/R1` và lưu ledger. Chỉ sau bước đó dispatcher mới trả một `MockResponse` yêu cầu transport đóng kết nối. Nếu client gặp IOException, test có thể đọc ledger để chứng minh **remote R1 đã tồn tại trong fixture**.

**Chú ý:** Trong ví dụ này không tạo lỗi trước commit. Muốn test F0/F1 (mục 4), phải xây dispatcher riêng có thứ tự khác. Nếu phía server fake ném exception trước `ledger.commit` rồi test vẫn khẳng định đã ghi R1 thì đó là **test sai**.

### 14.2. Vì sao chỉ dùng `server.enqueue` là chưa đủ?

Một dòng:

```kotlin
server.enqueue(
    MockResponse().setSocketPolicy(
        SocketPolicy.DISCONNECT_AFTER_REQUEST
    )
)
```

chứng minh client bị mất response **sau khi request tới test server**, nhưng **không hề có nghiệp vụ ghi R1 được mô hình hóa**. Đây là test lỗi transport tốt, chưa thỏa đề bài “máy chủ đã ghi R1”.

Điểm khác của `Dispatcher` ở trên là **side effect giả và ACK được lưu trong server store**. Lần request thứ hai đọc ledger này để trả cùng R1.

## 15. HTTP client dùng operation key cố định

Giữ payload/key bất biến qua hai lần gửi. Dùng OkHttp API 4.x khớp thư viện đã nêu.

```kotlin
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response

const val OP_ID = "op-a-101-v1"

const val REQUEST_JSON =
    """
    {
      "clientNoteId":"note-a-101",
      "localVersion":1,
      "baseRevision":null,
      "title":"Kế hoạch tuần",
      "body":"Chuẩn bị kế hoạch ngoại tuyến."
    }
    """

fun postR1(
    client: OkHttpClient,
    url: String,
    operationId: String = OP_ID,
    json: String = REQUEST_JSON
): Response {
    val request = Request.Builder()
        .url(url)
        .header(
            "Authorization",
            "Bearer token-test-A"
        )
        .header(
            "Idempotency-Key",
            operationId
        )
        .post(
            json.toRequestBody(
                "application/json".toMediaType()
            )
        )
        .build()

    return client.newCall(request).execute()
}
```

Đây là **sync OkHttp API cho fixture test**, không phải code dùng trực tiếp trên Compose main thread. Trong app thật dùng Retrofit suspend API hoặc OkHttp trên `Dispatchers.IO`, xử lý cancellation và ownership đúng. Nếu app dùng request body serialization chuẩn, lưu operation snapshot đủ để lần retry tái tạo **cùng payload logic**, chứ không lấy title/body mới nhất rồi giữ key cũ.

### 15.1. Vì sao tắt tự động retry của HTTP client trong test?

OkHttp có cơ chế tự retry một số lỗi kết nối theo điều kiện. Để test chứng minh rõ **lượt thứ nhất** đã mất response, tạo client:

```kotlin
val client = OkHttpClient.Builder()
    .retryOnConnectionFailure(false)
    .build()
```

Nếu để tầng transport tự retry, một lần gọi `postR1` của test có thể tạo nhiều HTTP requests và nhận ACK R1, khiến bạn không còn quan sát được **trạng thái ambiguous ngay sau lần gửi đầu**. Trong sản phẩm, có thể giữ retry của client theo policy, nhưng server vẫn phải idempotent; test cần ghi rõ mỗi tầng retry đang hoạt động.

### 15.2. Không trộn test token với production token

`"Bearer token-test-A"` chỉ là credential giả để dispatcher map đúng account. Không log token thật, không hardcode secret trong app. Backend thật lấy principal từ auth middleware và scope ledger theo principal đó.

## 16. Integration test quan trọng: hai request, một remote write

Bài test dưới đây dùng HTTP thật trên loopback, MockWebServer 4.x và remote store giả. Nó **không cần server production hoặc Internet**.

### 16.1. Test bằng JUnit 4 + OkHttp + MockWebServer

```kotlin
import java.io.IOException
import java.util.concurrent.TimeUnit
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class CommitR1LostAckHttpTest {

    @Test
    fun serverCommittedR1ThenDroppedResponse() {
        val ledger = FakeRemoteLedger()

        val server = MockWebServer().apply {
            // Đơn giản hóa hành vi đóng socket trong fixture.
            protocols = listOf(Protocol.HTTP_1_1)
            dispatcher = CommitR1ThenDropDispatcher(ledger)
            start()
        }

        val client = OkHttpClient.Builder()
            .retryOnConnectionFailure(false)
            .build()

        try {
            val endpoint =
                server.url("/v1/notes/upsert").toString()

            // Lượt 1: server ghi R1 rồi ngắt trước response.
            var firstCallHadIoError = false
            try {
                postR1(client, endpoint).use {
                    fail(
                        "Lượt 1 không được có HTTP ACK."
                    )
                }
            } catch (expected: IOException) {
                firstCallHadIoError = true
            }

            assertTrue(firstCallHadIoError)

            // Đây là assertion QUYẾT ĐỊNH của đề bài:
            // client lỗi mạng, nhưng server store ĐÃ có R1.
            assertEquals(1, ledger.physicalWrites)
            assertEquals(1, ledger.committedCount())

            val saved = ledger.findRecord(
                accountId = "user-a",
                remoteId = "remote-501"
            )
            assertNotNull(saved)
            assertEquals("R1", saved!!.revision)

            // Lượt 2: cùng operationId và cùng JSON.
            postR1(client, endpoint).use { response ->
                assertEquals(200, response.code)
                val responseText =
                    checkNotNull(response.body).string()
                assertTrue(
                    responseText.contains(
                        """"revision":"R1""""
                    )
                )
                assertTrue(
                    responseText.contains(
                        """"operationId":"op-a-101-v1""""
                    )
                )
            }

            assertEquals(2, server.requestCount)

            // Hai HTTP requests nhưng chỉ một lần commit.
            assertEquals(1, ledger.physicalWrites)
            assertEquals("R1", saved.revision)

            val first = server.takeRequest(
                1, TimeUnit.SECONDS
            )
            val second = server.takeRequest(
                1, TimeUnit.SECONDS
            )
            assertNotNull(first)
            assertNotNull(second)

            assertEquals(
                OP_ID,
                first!!.getHeader("Idempotency-Key")
            )
            assertEquals(
                OP_ID,
                second!!.getHeader("Idempotency-Key")
            )

            assertEquals(
                first.body.clone().readUtf8(),
                second.body.clone().readUtf8()
            )
            assertEquals(
                REQUEST_JSON.trim(),
                first.body.clone().readUtf8().trim()
            )
        } finally {
            server.shutdown()
            client.connectionPool.evictAll()
        }
    }
}
```

### 16.2. Ba assertion bắt buộc

Một bài test chỉ được coi là đã mô phỏng **đúng R1 lost ACK** nếu khẳng định:

1. **Trước retry:** client nhận lỗi transport **và** remote fake store có R1 (`physicalWrites=1`).
2. **Sau retry:** client nhận ACK của **cùng operationId/remoteRevision R1**.
3. **Sau toàn bộ:** HTTP requests = 2 nhưng số lần ghi nghiệp vụ mới = **1**.

Nếu chỉ kiểm tra `assertEquals(2, server.requestCount)` mà không kiểm tra `physicalWrites`, test **không phát hiện ghi trùng**. Nếu chỉ kiểm tra `IOException` mà không đọc ledger, test **không chứng minh server đã ghi**.

### 16.3. Chú ý về chuỗi ACK

Mẫu `RemoteAck.toJson` trong mục 13 là serializer giả cố định cho R1. Test `contains` trong mục 16 kiểm tra payload ACK fixture ở cấp transport. Với app thật, thêm integration test **JSON parser production** để xác minh `operationId, clientNoteId, remoteId, revision` được parse đầy đủ và kiểm tra đúng kiểu dữ liệu; không dùng `contains` như một lớp xác thực JSON hoàn chỉnh.

### 16.4. Nếu test không ném IOException

Kiểm tra đã:

- Chọn MockWebServer 4.x tương ứng với code.
- Gắn `dispatcher` thay vì enqueue response khác.
- Bật `DISCONNECT_AFTER_REQUEST` trên nhánh `Created`.
- Đảm bảo client `retryOnConnectionFailure(false)` trong fixture.
- Ép HTTP/1.1 như test.
- Không vô tình gửi thử `postR1` trước khối assert lỗi.
- Không dùng cùng ledger đã được ghi từ test khác.
- Đọc lại số request và ledger khi chẩn đoán, không mặc định lỗi do Android app.

## 17. Test tính bất biến của operation key/payload

Bài toán idempotency không dừng ở “retry trả 200”. Phải có negative test rằng **cùng key nhưng payload khác không được âm thầm xử lý**.

### 17.1. Test server fake trực tiếp

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class FakeRemoteLedgerTest {

    @Test
    fun sameKeyAndPayloadReplaysR1() {
        val store = FakeRemoteLedger()

        val first = store.commit(
            "user-a", OP_ID, REQUEST_JSON
        )
        val second = store.commit(
            "user-a", OP_ID, REQUEST_JSON
        )

        assertTrue(first is CommitResult.Created)
        assertTrue(second is CommitResult.Replayed)
        assertEquals(1, store.physicalWrites)
    }

    @Test
    fun sameKeyWithModifiedPayloadIsRejected() {
        val store = FakeRemoteLedger()

        store.commit(
            "user-a", OP_ID, REQUEST_JSON
        )
        val changedBody =
            REQUEST_JSON.replace(
                "Kế hoạch tuần",
                "Kế hoạch đã sửa"
            )

        val result = store.commit(
            "user-a", OP_ID, changedBody
        )

        assertEquals(
            CommitResult.PayloadMismatch,
            result
        )
        assertEquals(1, store.physicalWrites)
    }
}
```

Đây là **unit test của fake ledger** để xác minh fixture. Không lầm tưởng test fake server cũng là bằng chứng backend thật đã dedupe; cần test server production contract riêng.

### 17.2. Test với hai requests gửi gần đồng thời

Trong app thật, hai Worker/HTTP client có thể cùng gửi `op-a-101-v1` vì scheduling/retry race. Một ledger server cần bảo đảm **unique constraint và transaction** chống concurrent duplicates. Trong fake bài này, `synchronized(lock)` khiến xử lý tuần tự; có thể test hai coroutine/thread gửi cùng key và assert `physicalWrites=1`.

**Giới hạn:** Điều đó chưa chứng minh database server nhiều node đã implement distributed locking/unique key đúng, hoặc cache TTL chưa hết. Đây là lý do cần integration test **server DB thật** ở đường release, không chỉ fake memory map.

### 17.3. Key reuse khác phiên bản

Nếu người dùng chỉnh sửa note thành localVersion=2, phải tạo operation `op-a-101-v2` với payload v2. Không reuse `op-a-101-v1` kèm body mới. Backend cần xử lý revision precondition để tránh overwrite remote R1 từ thiết bị khác.

## 18. Kiểm tra trường hợp chưa ghi, đã ghi và bị cắt phản hồi

Một suite nhỏ nhưng có ý nghĩa nên có ít nhất bốn fault points:

| Case | Chèn fault ở đâu? | Server đã có R1? | Client quan sát | Kỳ vọng retry |
| --- | --- | --- | --- | --- |
| **S0** | Trước khi request đi tới server. | Không. | IOException/connection failure. | Cùng key, lần gửi lại mới ghi R1. |
| **S1** | Server nhận nhưng transaction rollback trước commit. | Không. | Không ACK hoặc response lỗi. | Cùng key, không có duplicate. |
| **S2** | **Sau server commit R1, trước header HTTP.** | **Có.** | **IOException, không có HTTP status/ACK.** | **Trả lại R1 từ ledger, không tạo R2.** |
| **S3** | Sau khi server gửi status/header nhưng cắt body. | Có thể có. | Status có thể đã thấy; parse/transport fail. | Chưa có ACK hợp lệ; retry cùng key. |
| **S4** | Sau ACK hợp lệ đến client. | Có. | 200/201 với revision R1. | Ghi ack local; nếu Worker replay vẫn dedupe. |

**S2 là mục tiêu bài.** S0/S1/S3/S4 là tests đối chứng giúp không nhầm “lỗi mạng” với “chưa commit”. Không biến một S0 test thành S2 chỉ bằng cách đổi tên function.

### 18.1. Không dùng response truncated làm bằng chứng client chưa thấy gì

Nếu server đã gửi `200 OK` và một phần JSON thì client **có thể đã nhận status** trước khi body đọc lỗi. Đây là ranh giới khác S2. Tầng domain chỉ nên xác nhận sync sau **ACK hoàn chỉnh và đã xác minh**.

### 18.2. Khi server nhận request nhưng DB commit fail

Nếu transaction rollback, ledger cũng không được lưu ACK thành công. Nếu server ghi ledger R1 dù note rollback, lần retry trả false success. Test này phải chạy với persistence layer thật hoặc fake transaction state đủ chặt mới phát hiện được.

## 19. Room: lưu note và outbox một cách nguyên tử

Một ứng dụng offline-first không chỉ có bảng `notes`; để retry đúng thao tác, cần một **outbox** bền vững.

### 19.1. Hai entity minh họa

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "clientNoteId"]
)
data class NoteRow(
    val accountId: String,
    val clientNoteId: String,
    val title: String,
    val body: String,
    val localVersion: Long,
    val ackedLocalVersion: Long,
    val remoteId: String?,
    val remoteRevision: String?,
    val pendingSync: Boolean
)

@Entity(
    tableName = "sync_outbox",
    primaryKeys = ["accountId", "operationId"],
    indices = [
        Index(
            value = [
                "accountId",
                "clientNoteId",
                "localVersion"
            ],
            unique = true
        )
    ]
)
data class OutboxRow(
    val accountId: String,
    val operationId: String,
    val clientNoteId: String,
    val localVersion: Long,
    val requestJson: String,
    val baseRevision: String?,
    val createdAtMillis: Long
)
```

Một operation không nên chỉ giữ ID và đọc **body hiện hành** khi retry nếu body có thể đã bị sửa từ v1 sang v2. `requestJson` ở đây là **snapshot payload bất biến** do local commit tạo. Với dữ liệu nhạy cảm, cân nhắc mã hóa ở mức hệ thống/lưu trữ phù hợp và không log snapshot.

### 19.2. DAO cho test

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface SyncDataDao {
    @Upsert
    suspend fun upsertNote(note: NoteRow)

    @Upsert
    suspend fun upsertOperation(op: OutboxRow)

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND clientNoteId = :noteId
        LIMIT 1
        """
    )
    suspend fun note(
        accountId: String,
        noteId: String
    ): NoteRow?

    @Query(
        """
        SELECT * FROM sync_outbox
        WHERE accountId = :accountId
          AND operationId = :operationId
        LIMIT 1
        """
    )
    suspend fun operation(
        accountId: String,
        operationId: String
    ): OutboxRow?

    @Query(
        """
        DELETE FROM sync_outbox
        WHERE accountId = :accountId
          AND operationId = :operationId
        """
    )
    suspend fun removeOperation(
        accountId: String,
        operationId: String
    )

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
        ORDER BY clientNoteId
        """
    )
    fun observeNotes(
        accountId: String
    ): Flow<List<NoteRow>>
}
```

Ví dụ này chỉ dùng những truy vấn cần cho tình huống. Trong app thật cần lấy outbox theo thứ tự per-note, trạng thái leasing, retry timestamp và lập lịch theo account.

### 19.3. Room database

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteRow::class,
        OutboxRow::class
    ],
    version = 1,
    exportSchema = true
)
abstract class TestNotebookDatabase : RoomDatabase() {
    abstract fun syncDao(): SyncDataDao
}
```

`version=1` là schema **demo mới**, không phải thay thế migration version của app đã phát hành. Test persistence/migration cần DB file và schema thật tương ứng.

## 20. Tạo note + outbox trong một Room transaction

### 20.1. Use case local commit

```kotlin
import androidx.room.withTransaction

class CreateLocalNote(
    private val db: TestNotebookDatabase
) {
    suspend fun createFirstVersion(
        accountId: String,
        noteId: String,
        operationId: String,
        nowMillis: Long
    ) {
        val dao = db.syncDao()

        db.withTransaction {
            dao.upsertNote(
                NoteRow(
                    accountId = accountId,
                    clientNoteId = noteId,
                    title = "Kế hoạch tuần",
                    body = "Chuẩn bị kế hoạch ngoại tuyến.",
                    localVersion = 1,
                    ackedLocalVersion = 0,
                    remoteId = null,
                    remoteRevision = null,
                    pendingSync = true
                )
            )

            dao.upsertOperation(
                OutboxRow(
                    accountId = accountId,
                    operationId = operationId,
                    clientNoteId = noteId,
                    localVersion = 1,
                    requestJson = REQUEST_JSON,
                    baseRevision = null,
                    createdAtMillis = nowMillis
                )
            )
        }
    }
}
```

**Trong thực tế**, hàm phải validate user/owner/ID/title/body trước transaction; phiên bản đầu nên được tạo từ dữ liệu người dùng thay vì fixture hardcode. Nhưng nguyên tắc rõ: **Room note và outbox phải cùng thành công hoặc cùng rollback**.

### 20.2. Vì sao không chỉ `pendingSync=true`?

Nếu chỉ lưu boolean `pendingSync`, sau process restart client có thể phải tái tạo HTTP request từ note mới nhất. Nếu người dùng đã sửa title/body, client có thể gửi **payload v2 cùng key v1**, vi phạm idempotency. Outbox lưu version/key/payload làm rõ thao tác nào chưa có ACK.

### 20.3. Tạo key trước khi gửi

Một cách chọn ID:

```kotlin
interface OperationIdGenerator {
    fun next(): String
}

// Production: UUID hoặc định danh entropy đủ cao,
// được tạo một lần khi local transaction bắt đầu.
// Test: fixed "op-a-101-v1".
```

Key phải được lưu **trước** network effect. Không tạo `UUID.randomUUID()` bên trong mỗi lần `Worker.doWork()` retry; làm thế mỗi retry trông như operation mới với backend.

## 21. Client sync một operation và phân loại ACK

Trình tự:

1. Lấy `OutboxRow` từ Room theo account/operation.
2. Kiểm tra session hiện tại cho phép sync account đó.
3. Gửi payload snapshot + idempotency key.
4. Nếu transport error → `UnknownAfterTransportError`, **không xóa outbox**.
5. Nếu ACK hợp lệ → kiểm tra ID/revision/owner, apply trong Room transaction.
6. Nếu 401/409 → chuyển nhánh phù hợp, **không tạo operation mới ngay**.
7. Worker quyết định retry/reschedule sau theo policy.

### 21.1. Hợp đồng HTTP adapter

```kotlin
interface NoteSyncTransport {
    suspend fun send(
        operation: OutboxRow
    ): UploadOutcome
}
```

Adapter implementation dùng Retrofit/OkHttp và **phải giữ request snapshot** của `OutboxRow`. Nếu HTTP call ném `IOException`, nó trả `UnknownAfterTransportError` (hoặc ném để use case bắt và map), **không được** tự mark Room synced.

### 21.2. Verify ACK bằng chính operation

```kotlin
fun ackMatches(
    op: OutboxRow,
    ack: UploadOutcome.Acknowledged
): Boolean =
    ack.operationId == op.operationId &&
    ack.clientNoteId == op.clientNoteId &&
    ack.remoteId.isNotBlank() &&
    ack.remoteRevision.isNotBlank()
```

Trong sản phẩm thật, ACK cần được lấy từ **HTTPS/endpoint đã xác thực**, kiểm tra account authorization và schema; không coi một JSON trên kênh không tin cậy là chứng chỉ quyền. `ackMatches` chỉ là **một bước validation nghiệp vụ**.

### 21.3. Không đánh dấu synced nếu ACK sai

Nếu server trả `operationId=op-khac` hoặc `clientNoteId=note-b-001`, client không được xóa `op-a-101-v1` hoặc hạ pending. Phải giữ outbox, báo protocol error/telemetry không nhạy cảm, rồi điều tra. **Không** map mọi status 200 thành sync success mà bỏ qua response body.

## 22. Apply ACK vào Room đúng phiên bản

Có một race quan trọng: trong lúc R1 đang truyền, người dùng đã sửa note thành **local v2**. Sau đó ACK R1 đến. Nếu app cập nhật `pendingSync=false` vô điều kiện, UI sẽ báo đồng bộ xong dù v2 **chưa được gửi**.

### 22.1. ACK transaction có version guard

```kotlin
import androidx.room.withTransaction

enum class AckApplyResult {
    APPLIED,
    ALREADY_RESOLVED,
    REJECTED
}

class ApplyRemoteAck(
    private val db: TestNotebookDatabase
) {
    suspend fun apply(
        accountId: String,
        operationId: String,
        ack: UploadOutcome.Acknowledged
    ): AckApplyResult =
        db.withTransaction {
            val dao = db.syncDao()
            val op = dao.operation(
                accountId, operationId
            ) ?: return@withTransaction
                AckApplyResult.ALREADY_RESOLVED

            if (!ackMatches(op, ack)) {
                return@withTransaction
                    AckApplyResult.REJECTED
            }

            val note = dao.note(
                accountId, op.clientNoteId
            ) ?: return@withTransaction
                AckApplyResult.REJECTED

            if (op.localVersion > note.localVersion) {
                return@withTransaction
                    AckApplyResult.REJECTED
            }

            val newAckedVersion = maxOf(
                note.ackedLocalVersion,
                op.localVersion
            )

            dao.upsertNote(
                note.copy(
                    ackedLocalVersion = newAckedVersion,
                    remoteId = ack.remoteId,
                    remoteRevision = ack.remoteRevision,
                    pendingSync =
                        note.localVersion > newAckedVersion
                )
            )

            dao.removeOperation(
                accountId, operationId
            )

            AckApplyResult.APPLIED
        }
}
```

**Ví dụ chỉ cho một note/đường ACK tuần tự.** Khi nhiều operation cùng note đang chờ, production phải điều phối theo thứ tự phiên bản hoặc có optimistic concurrency/baseRevision rõ. `remoteRevision=R1` sau ACK v1 là remote revision của bước đã xác nhận; **không có nghĩa v2 đã được sync**.

### 22.2. Hai tình huống bắt buộc

| Tình huống tại ACK R1 | localVersion | ackedLocalVersion trước | Sau apply | pendingSync |
| --- | ---: | ---: | --- | --- |
| Không sửa tiếp | 1 | 0 | acked=1, revision R1 | **false** |
| Đã sửa local v2 | 2 | 0 | acked=1, revision R1 | **true** |

Lưu ý outbox **v2** phải còn và được gửi với precondition phù hợp sau khi R1 được hòa giải. Nếu v2 đã được gửi song song với v1 mà server xử lý lệch thứ tự, cần thiết kế protocol riêng; không coi ví dụ một operation tuần tự là đủ cho đa thiết bị.

### 22.3. Nếu process chết giữa ACK và Room update

Client có thể đã nhận ACK R1 nhưng bị kill trước khi ghi Room. Lần khởi động tiếp theo outbox v1 vẫn còn, retry cùng key; server replay R1; client apply lại. Đây là một lý do nữa phải **giữ key ổn định đến khi transaction ACK local hoàn tất**.

### 22.4. ACK sai phiên/account

Không cập nhật note B từ ACK A. `accountId` lấy từ owner của operation/session đã xác thực và dùng trong mọi query/update. Nếu user A logout, B login, Worker cũ của A cần dừng/đợi xác thực lại phù hợp; không thay `accountId` thành B chỉ vì B là account hiện tại.


## 23. Fake transport: server đã ghi R1 nhưng client không nhận ACK

Để kiểm tra **Room và use case** mà không dùng socket thật trong mọi ca, tạo fake transport gọi `FakeRemoteLedger` ở mục 13 nhưng cố ý **không trả ACK trong lần ghi mới đầu tiên**.

```kotlin
class CommitButLoseAckTransport(
    private val ledger: FakeRemoteLedger
) : NoteSyncTransport {

    var calls = 0
        private set

    override suspend fun send(
        operation: OutboxRow
    ): UploadOutcome {
        calls += 1

        val result = ledger.commit(
            accountId = operation.accountId,
            key = operation.operationId,
            requestBody = operation.requestJson
        )

        return when (result) {
            is CommitResult.Created ->
                // Server đã ghi R1, response đã bị "mất".
                UploadOutcome.UnknownAfterTransportError

            is CommitResult.Replayed ->
                UploadOutcome.Acknowledged(
                    operationId = result.ack.operationId,
                    clientNoteId = result.ack.clientNoteId,
                    remoteId = result.ack.remoteId,
                    remoteRevision = result.ack.revision
                )

            CommitResult.PayloadMismatch ->
                UploadOutcome.ConflictNeedsReconciliation
        }
    }
}
```

**Ranh giới:** Fake này mô phỏng kết quả đã ghi và mất ACK theo hợp đồng, **không đóng socket thật**. Test MockWebServer ở mục 16 chịu trách nhiệm kiểm tra transport-level IOException. Hai test khác nhau là cần thiết khi lỗi có cả tầng dữ liệu và tầng mạng.

## 24. Use case đồng bộ một outbox operation

Worker nên gọi một use case có thể kiểm thử với Room thật hoặc fake mà không cần khởi tạo WorkManager trong mọi test.

### 24.1. Kết quả từng bước

```kotlin
sealed interface SyncStep {
    data object NothingPending : SyncStep
    data object Synced : SyncStep
    data object RetryLater : SyncStep
    data object WaitForLogin : SyncStep
    data object NeedsReconciliation : SyncStep
    data object PermanentError : SyncStep
}
```

### 24.2. Đọc outbox, gửi đúng operation, ghi ACK có điều kiện

```kotlin
import java.io.IOException
import kotlinx.coroutines.CancellationException

class SyncOneOutboxOperation(
    private val dao: SyncDataDao,
    private val transport: NoteSyncTransport,
    private val applyAck: ApplyRemoteAck,
    private val currentAccount: suspend () -> String?
) {
    suspend fun execute(
        accountId: String,
        operationId: String
    ): SyncStep {
        val op = dao.operation(
            accountId, operationId
        ) ?: return SyncStep.NothingPending

        // Không dùng token của user B để upload note A.
        if (currentAccount() != op.accountId) {
            return SyncStep.WaitForLogin
        }

        val outcome = try {
            transport.send(op)
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (lostResponse: IOException) {
            UploadOutcome.UnknownAfterTransportError
        }

        return when (outcome) {
            is UploadOutcome.Acknowledged -> {
                if (currentAccount() != op.accountId) {
                    SyncStep.WaitForLogin
                } else {
                    when (
                        applyAck.apply(
                            accountId,
                            operationId,
                            outcome
                        )
                    ) {
                        AckApplyResult.APPLIED,
                        AckApplyResult.ALREADY_RESOLVED ->
                            SyncStep.Synced

                        AckApplyResult.REJECTED ->
                            SyncStep.NeedsReconciliation
                    }
                }
            }

            UploadOutcome.UnknownAfterTransportError ->
                SyncStep.RetryLater

            UploadOutcome.AuthenticationRequired ->
                SyncStep.WaitForLogin

            UploadOutcome.ConflictNeedsReconciliation ->
                SyncStep.NeedsReconciliation

            is UploadOutcome.PermanentRejection ->
                SyncStep.PermanentError
        }
    }
}
```

**Giới hạn:** Kiểm tra `currentAccount` trước và sau HTTP giúp phát hiện thay đổi phiên, **không nguyên tử** với Room transaction hoặc HTTP call. Production cần session generation, account-scoped credentials, cancel/reconciliation khi logout và authorization kiểm tra lại trong data layer; không xem mẫu trên là cơ chế bảo mật hoàn chỉnh.

**Quan trọng hơn:** Lỗi transport hoặc logout **không gọi `applyAck` và không xóa outbox**. Nếu quá trình apply ACK bị lỗi SQLite, Worker cần xử lý lỗi DB và retry bằng cùng operation; không xóa outbox chỉ vì HTTP đã trả 200.

## 25. Integration test: R1 tồn tại trên remote, Room vẫn pending sau lỗi

Phần này kiểm tra việc kết hợp **Room thật** với fake transport đã ghi R1. Test nên chạy trong `androidTest` vì sử dụng Room Android runtime.

### 25.1. Test một vòng mất ACK và thử lại

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class R1LostAckRoomTest {

    @Test
    fun pendingSurvivesLostAckAndRetry() = runBlocking {
        val context =
            ApplicationProvider
                .getApplicationContext<Context>()

        val db = Room.inMemoryDatabaseBuilder(
            context,
            TestNotebookDatabase::class.java
        ).build()

        try {
            val dao = db.syncDao()
            CreateLocalNote(db).createFirstVersion(
                accountId = "user-a",
                noteId = "note-a-101",
                operationId = OP_ID,
                nowMillis = 1000L
            )

            val remote = FakeRemoteLedger()
            val transport =
                CommitButLoseAckTransport(remote)

            val sync = SyncOneOutboxOperation(
                dao = dao,
                transport = transport,
                applyAck = ApplyRemoteAck(db),
                currentAccount = { "user-a" }
            )

            val first =
                sync.execute("user-a", OP_ID)

            assertEquals(SyncStep.RetryLater, first)

            // Đây là bằng chứng remote R1 đã tồn tại.
            assertEquals(1, remote.physicalWrites)
            assertEquals(
                "R1",
                remote.findRecord(
                    "user-a", "remote-501"
                )?.revision
            )

            // Client CHƯA có ACK: Room phải giữ pending.
            val afterLoss = dao.note(
                "user-a", "note-a-101"
            )!!
            assertTrue(afterLoss.pendingSync)
            assertEquals(0L, afterLoss.ackedLocalVersion)
            assertEquals(null, afterLoss.remoteRevision)
            assertNotNull(
                dao.operation("user-a", OP_ID)
            )

            val second =
                sync.execute("user-a", OP_ID)

            assertEquals(SyncStep.Synced, second)
            assertEquals(2, transport.calls)
            assertEquals(1, remote.physicalWrites)

            val afterAck = dao.note(
                "user-a", "note-a-101"
            )!!
            assertFalse(afterAck.pendingSync)
            assertEquals(1L, afterAck.ackedLocalVersion)
            assertEquals("R1", afterAck.remoteRevision)
            assertEquals("remote-501", afterAck.remoteId)
            assertEquals(
                null,
                dao.operation("user-a", OP_ID)
            )
        } finally {
            db.close()
        }
    }
}
```

### 25.2. Test trên không kiểm tra điều gì?

- Không làm rơi socket thật: phần này thuộc `CommitR1LostAckHttpTest`.
- Không xác minh backend DB durability qua server crash.
- Không kiểm tra WorkManager đã enqueue theo constraints.
- Không mở màn hình Compose hoặc dùng backend production.
- Không kiểm tra chính sách auth thực với server.

**Tại sao vẫn cần nó?** Vì một bài HTTP test thành công với ledger R1 **không tự chứng minh Room pending/outbox có được giữ** sau lỗi và được xóa đúng sau ACK.

## 26. ACK R1 không được làm mất dữ liệu local v2

Trong lúc op v1 còn trên mạng, người dùng có thể sửa note. Sau khi ACK R1 đến, **chỉ v1 được xác nhận**, v2 vẫn là thay đổi chưa được đồng bộ.

### 26.1. Fixture chuyển từ local v1 sang local v2

Trong một test có `db` và `dao` đã seed note v1/outbox:

```kotlin
import androidx.room.withTransaction

db.withTransaction {
    val old = dao.note(
        "user-a", "note-a-101"
    )!!

    dao.upsertNote(
        old.copy(
            title = "Kế hoạch tuần đã sửa",
            localVersion = 2,
            pendingSync = true
        )
    )
    dao.upsertOperation(
        OutboxRow(
            accountId = "user-a",
            operationId = "op-a-101-v2",
            clientNoteId = "note-a-101",
            localVersion = 2,
            requestJson = "payload-v2-fixture",
            baseRevision = null,
            createdAtMillis = 2000L
        )
    )
}
```

**Đây là đoạn nằm trong suspend test**, không phải file Kotlin chạy độc lập. `requestJson` của v2 là marker cho test trạng thái DB; nếu gửi HTTP thật phải dùng JSON đầy đủ và chờ hòa giải baseRevision R1 trước khi gửi v2.

### 26.2. Apply ACK R1

```kotlin
val applied = ApplyRemoteAck(db).apply(
    "user-a",
    OP_ID,
    UploadOutcome.Acknowledged(
        operationId = OP_ID,
        clientNoteId = "note-a-101",
        remoteId = "remote-501",
        remoteRevision = "R1"
    )
)

assertEquals(AckApplyResult.APPLIED, applied)

val note = dao.note(
    "user-a", "note-a-101"
)!!

assertEquals(2L, note.localVersion)
assertEquals(1L, note.ackedLocalVersion)
assertTrue(note.pendingSync)
assertEquals("R1", note.remoteRevision)
assertNotNull(
    dao.operation("user-a", "op-a-101-v2")
)
```

**Không** coi R1 là ACK của v2. Khi phiên bản mới tồn tại, note vẫn pending, dù `remoteRevision` đã biết R1. Nếu sau đó v2 được gửi, nó cần operation key mới và precondition theo hợp đồng conflict/revision.

### 26.3. ACK duplicate hoặc đến muộn

Sau khi outbox v1 đã được xóa, ACK v1 lặp lại phải không làm thay đổi note v2 hay đẩy revision lùi. `ApplyRemoteAck` trả `ALREADY_RESOLVED` là một nhánh để test. Với nhiều operation song song, phải thiết kế thứ tự ACK cụ thể, không chỉ “response đến sau ghi đè response trước”.

## 27. Local transaction phải chứa cả note lẫn outbox

Để test **trước khi upload**, cố ý ném lỗi giữa bước ghi note và bước ghi outbox.

```kotlin
import androidx.room.withTransaction

try {
    db.withTransaction {
        dao.upsertNote(
            NoteRow(
                accountId = "user-a",
                clientNoteId = "note-a-101",
                title = "Kế hoạch tuần",
                body = "Nội dung",
                localVersion = 1,
                ackedLocalVersion = 0,
                remoteId = null,
                remoteRevision = null,
                pendingSync = true
            )
        )

        error("fixture: outbox insert never happened")
    }
} catch (expected: IllegalStateException) {
    // Lỗi giả đã được chèn có chủ đích.
}

assertEquals(
    null, dao.note("user-a", "note-a-101")
)
assertEquals(
    null, dao.operation("user-a", OP_ID)
)
```

Đây là **đoạn trong coroutine/instrumented test có `db`/`dao` riêng**. Nó kiểm tra Room rollback, không kiểm tra server transaction. Local và remote nằm trên hai hệ thống; **không có một Room transaction nào bao trùm HTTP commit của server**.

## 28. Process restart: giữ nguyên operation trong Room

Trong tình huống R1, Worker có thể bị kill sau khi server commit nhưng trước khi xử lý ACK. Nếu key chỉ nằm trong RAM/ViewModel, việc retry sau restart sẽ **không an toàn**.

### 28.1. File-backed Room test

1. Tạo DB file **riêng cho test**: `r1-outbox-test.db`.
2. Commit local note v1 + outbox `op-a-101-v1`.
3. Fake remote commit R1 rồi giả lập response lost.
4. Đóng DB instance thứ nhất.
5. Mở lại **cùng file database**.
6. Đọc outbox, assert operation ID, localVersion, requestJson không đổi.
7. Retry cùng operation; server replay R1.
8. Apply ACK; note pending=false, revision R1.
9. Dọn **chỉ** test DB sau khi đóng connections.

`Room.inMemoryDatabaseBuilder` không chứng minh persistence trên đĩa. `pm clear` cũng không phải cách test process death vì nó **xóa app data**.

### 28.2. IN_FLIGHT lease sau khi process bị kill

Nếu outbox có state `IN_FLIGHT` thì phải có recovery policy (lease expiry/reclaim) cho operation chưa có ACK. Lúc retry vẫn dùng operation ID cũ; không đổi key chỉ vì worker process được khởi tạo lại.

### 28.3. Server đã nhận ACK nhưng app chết trước khi Room commit

Cả khi client nhận đủ 200/R1, nếu process chết **trước transaction apply ACK local**, outbox vẫn pending. Retry lần sau bằng cùng key và server ledger trả R1; đó là cơ chế phục hồi mong muốn. Không xóa outbox lúc request vừa bắt đầu hoặc ngay khi response mới tới mà chưa commit local.

## 29. WorkManager: retry operation, không tạo key mới

`WorkManager` giúp lập lịch đồng bộ có network constraint và backoff. Nó **không tự bảo đảm idempotency của HTTP POST**.

### 29.1. Policy mapping

```kotlin
fun mapSyncStepToResult(
    step: SyncStep
): androidx.work.ListenableWorker.Result =
    when (step) {
        SyncStep.NothingPending,
        SyncStep.Synced ->
            androidx.work.ListenableWorker.Result.success()

        SyncStep.RetryLater ->
            androidx.work.ListenableWorker.Result.retry()

        SyncStep.WaitForLogin,
        SyncStep.NeedsReconciliation,
        SyncStep.PermanentError ->
            androidx.work.ListenableWorker.Result.failure()
    }
```

**Cần lưu ý:** `failure()` cho WaitForLogin **không được xóa Room/outbox**. Khi A xác thực lại, app có trách nhiệm enqueue lại operation pending theo policy; không retry vô hạn với token đã hết hạn.

### 29.2. Enqueue theo operation ID

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun enqueuePendingSync(
    manager: WorkManager,
    accountId: String,
    operationId: String
) {
    val request =
        OneTimeWorkRequestBuilder<SyncNoteWorker>()
            .setInputData(
                workDataOf(
                    "accountId" to accountId,
                    "operationId" to operationId
                )
            )
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30, TimeUnit.SECONDS
            )
            .build()

    manager.enqueueUniqueWork(
        "sync:" + accountId + ":" + operationId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

`SyncNoteWorker` ở trên là **application class cần viết** (ví dụ ở phần tiếp); `WorkRequest.id` là một ID của scheduler, không phải idempotency key. Vì thế mới cần `operationId` trong Room và inputData.

### 29.3. Worker skeleton và DI

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class SyncNoteWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {

    // PHẢI được gán bởi WorkerFactory/DI trước doWork.
    lateinit var sync: SyncOneOutboxOperation

    override suspend fun doWork(): Result {
        val account = inputData.getString("accountId")
            ?: return Result.failure()

        val op = inputData.getString("operationId")
            ?: return Result.failure()

        val step = sync.execute(account, op)
        return mapSyncStepToResult(step)
    }
}
```

Đây là **skeleton**, chưa là Worker hoàn chỉnh: `lateinit sync` cần Hilt `@HiltWorker`/assisted injection hoặc custom WorkerFactory. Copy nguyên snippet mà không inject sẽ crash; sản phẩm cần wiring, exception handling và cancellation đúng.

### 29.4. NetworkType.CONNECTED không có nghĩa đã ACK

Network “connected” vẫn có thể không đến được endpoint, TLS error, captive portal hoặc server cố tình đóng socket **sau R1 commit**. Worker phải xử lý lỗi theo outbox/idempotency, không tự mark synced chỉ vì `NetworkType.CONNECTED`.

### 29.5. Không retry server upload vô hạn

- Exponential backoff cho lỗi tạm thời.
- Giới hạn/quan sát `runAttemptCount` theo policy.
- 401 → chờ xác thực, không gửi bằng token user khác.
- 409 → phân loại key mismatch hay baseRevision conflict.
- Nếu lỗi server vĩnh viễn → hiển thị cần xử lý, giữ local data đúng policy.
- Có chiến lược reconciliation khi key hết retention hoặc server không dedupe nữa.

## 30. Các tầng test của WorkManager

| Mức kiểm thử | Thật | Fake/driver | Chứng minh |
| --- | --- | --- | --- |
| Policy unit | `SyncStep` → `Result` | Kết quả giả | Unknown → retry, Synced → success. |
| Worker implementation | `CoroutineWorker.doWork` | Fake sync use case/DI | Worker đọc đúng operation, trả Result. |
| WorkManager integration | Lịch/constraints/unique work | `WorkManagerTestInitHelper`, `TestDriver` | Constraint/backoff/enqueue theo policy. |
| HTTP integration | OkHttp + MockWebServer | Ledger giả | R1 commit rồi socket drop; retry không ghi trùng. |
| Room integration | Real DAO/transaction | Fake lost-ACK transport | Giữ pending/outbox và apply ACK. |
| Device E2E | App, Room, WorkManager, UI | Backend test/staging | Hành trình offline → sync có bằng chứng. |

### 30.1. Test scheduling không phải OS guarantee

`TestDriver.setAllConstraintsMet(workId)` làm thỏa constraints trong **WorkManager test mode**. Nó không hứa Android Doze, quota hoặc mọi OEM sẽ chạy work đúng thời điểm. Không dùng `Thread.sleep` nhiều giây/phút để test deterministic policy.

### 30.2. Đừng chỉ assert `Result.retry()`

Đối với R1, cần assert **cùng operationId** được đọc từ outbox ở lượt retry, không tạo key mới. Nếu Worker trả Retry mà code đã xóa outbox trước đó, retry không còn tác dụng.

## 31. Chuyển tài khoản giữa hai HTTP requests

Một race quan trọng:

```text
Account A: gửi op-a-101-v1
    → server A commit R1
    → mất response
    → A logout; B login
    → worker cũ thức dậy
    → KHÔNG dùng B token để upload operation A
    → KHÔNG cập nhật note B từ ACK A
    → giữ outbox A theo policy
    → A login trở lại: retry cùng key, nhận R1
```

### 31.1. Cần xác minh các điểm này

- Session owner đến từ auth middleware, **không tin JSON accountId tùy ý**.
- Query/update Room scope theo accountId + note ID.
- Worker chọn token **đúng owner** ở thời điểm gửi, không chỉ khi enqueue.
- Nếu account đổi trong lúc chờ HTTP, callback/ACK không cập nhật phiên sai.
- Logout không tự hủy dữ liệu local chưa sync nếu product chưa quy định điều đó.
- Bấm note hoặc nhận deep link cũ không cho B đọc dữ liệu A.

### 31.2. Hai lỗi khác nhau

**Gửi sai token:** Worker A lấy current token B và gửi note A. Client phải chặn, server thật cũng phải authorize theo principal.

**Apply sai ACK:** ACK A đến muộn khi B active. Nếu DAO update chỉ bằng noteId và không dùng accountId, có thể sửa note B trùng ID. Test SQL owner scope cùng session generation.

## 32. Server restart và giới hạn của in-memory ledger

`FakeRemoteLedger` dùng RAM và lock trong một test, nên không chứng minh remote transaction **bền vững qua server restart**. Một backend có idempotency thật cần kiểm thử ở tầng DB/server:

1. Dùng server DB test có bảng `notes` và `idempotency_ledger`, unique trên `(principal, operationId)`.
2. Transaction ghi R1 cùng entry ledger.
3. Sau commit, cắt socket trước HTTP response.
4. Restart server process **không xóa database**.
5. Retry cùng key, cùng payload, cùng principal.
6. Đọc ledger, trả ACK R1, không ghi lần thứ hai.
7. Gửi hai request cùng key đồng thời, assert unique commit.
8. Gửi cùng key khác payload, assert từ chối.
9. Test khoảng giữ key (retention TTL) và hành vi khi hết hạn.
10. Test account B không dùng key của A để đọc R1 ngoài quyền.

**Đây là kế hoạch test server-side**, không phải một test đã được chạy. Không tuyên bố “exactly once vĩnh viễn” khi hệ thống thực chỉ dedupe trong phạm vi principal/key và thời gian ledger còn hiệu lực. Kết luận chính xác hơn là **mỗi operation được áp dụng tối đa một lần trong cửa sổ idempotency được bảo đảm**.


## 33. Ma trận kiểm thử R1 đã ghi nhưng mất phản hồi

Mỗi ca dưới đây là **một fixture độc lập**, trừ khi chính dòng mô tả hai hoặc nhiều bước trong cùng ca. Không lấy trạng thái đã logout, xóa note, retry hoặc commit từ test trước làm tiền điều kiện ẩn cho test sau.

| Mã | Điều kiện/hành động | Bằng chứng kỳ vọng | Tầng chính |
| --- | --- | --- | --- |
| **R1-01** | Commit note local v1 + outbox. | Hai row cùng tồn tại, pending=true. | Room integration. |
| **R1-02** | Ném exception giữa note và outbox transaction. | Rollback cả hai, không tạo note lẻ. | Room integration. |
| **R1-03** | Ngắt kết nối trước khi request tới server. | Không có R1 trên server; client vẫn giữ outbox. | HTTP integration. |
| **R1-04** | Server nhận request nhưng DB rollback trước commit. | Không có R1/ledger, retry có thể tạo R1. | Server DB test. |
| **R1-05** | **Server commit R1 rồi đóng socket trước response.** | Server có R1, client nhận IOException. | **HTTP integration S2**. |
| **R1-06** | Sau R1-05, chưa retry. | Room pending=true, outbox v1 còn. | Room + fake lost ACK. |
| **R1-07** | Retry `op-a-101-v1` cùng JSON. | Server replay ACK R1, không tạo R2. | HTTP integration. |
| **R1-08** | Hai HTTP requests cùng operation. | Request count=2, physicalWrites=1. | HTTP/ledger. |
| **R1-09** | Retry key khác key ban đầu. | Test phát hiện client sai identity; không coi là retry hợp lệ. | Client contract. |
| **R1-10** | Retry giữ key nhưng body đã đổi. | Server từ chối mismatch; không ghi mới. | Server protocol. |
| **R1-11** | Retry giữ key nhưng khác whitespace JSON. | Theo hợp đồng fingerprint canonical/raw byte đã định. | Protocol test. |
| **R1-12** | Lượt 1 server ACK bị mất, lượt 2 trả body ACK R1. | Client parse đúng operationId/noteId/remoteId/revision. | HTTP + JSON adapter. |
| **R1-13** | Server trả HTTP 200 nhưng operationId sai. | Không apply ACK, outbox còn. | Unit + Room. |
| **R1-14** | Server trả 200 nhưng clientNoteId sai. | Không update note khác. | Unit + Room. |
| **R1-15** | Server trả 200 nhưng thiếu remoteRevision. | Không mark synced. | Parser/ACK validation. |
| **R1-16** | Server 503 sau khi xử lý request. | Không xóa pending; retry idempotent. | HTTP + Room. |
| **R1-17** | Server cắt response body sau header 200. | ACK chưa hoàn chỉnh, outbox còn. | HTTP integration S3. |
| **R1-18** | Client read timeout khi chờ response. | Trạng thái Unknown, không coi server rollback. | HTTP integration. |
| **R1-19** | Client nhận ACK R1 hợp lệ. | Note v1 synced, outbox v1 xóa trong transaction. | Room integration. |
| **R1-20** | ACK R1 xử lý hai lần. | Không tạo thêm note; version không lùi. | Room idempotency. |
| **R1-21** | ACK R1 đến sau khi local đã thành v2. | `ackedLocalVersion=1` nhưng `pendingSync=true`. | Room version guard. |
| **R1-22** | Outbox v1 đã xóa, v2 vẫn tồn tại. | Không xóa nhầm op v2. | Room integration. |
| **R1-23** | v2 gửi trước khi biết baseRevision R1. | Bị hoãn hoặc conflict được xử lý theo policy. | Sync coordinator. |
| **R1-24** | Client chết sau server commit R1 trước ACK. | Outbox v1 tồn tại qua reopen file DB. | Room persistence. |
| **R1-25** | Client chết sau ACK nhưng trước Room transaction. | Retry bằng key cũ, server replay R1. | E2E recovery. |
| **R1-26** | WorkManager báo network connected nhưng server drop. | Worker vẫn retry đúng key. | Worker + HTTP. |
| **R1-27** | Worker `Result.retry()`. | Không đổi operationId khi thực thi lại. | Worker implementation. |
| **R1-28** | Lịch WorkManager chưa có CONNECTED constraint. | Scheduling test phát hiện thiếu constraint. | WorkManager integration. |
| **R1-29** | Enqueue lại cùng operation khi work đang có. | Không có hai work active trái policy. | WorkManager integration. |
| **R1-30** | Server trả 401 cho A. | Ngừng retry tự động, giữ dữ liệu local. | Auth + WorkManager. |
| **R1-31** | A logout, B login khi op A đang pending. | Không gửi A bằng token B. | Security integration. |
| **R1-32** | ACK A đến khi B active, note ID trùng. | Không sửa note B. | Room account isolation. |
| **R1-33** | A đăng nhập lại sau logout. | Retry đúng op A, cùng key, nhận lại R1. | Auth + sync. |
| **R1-34** | Server restart sau commit, DB còn. | Ledger còn, retry không ghi R2. | Server DB durability. |
| **R1-35** | Hai request cùng key đồng thời. | Unique committed operation=1. | Server concurrency. |
| **R1-36** | Idempotency key quá thời gian retention. | Hệ thống thực hiện policy reconcile, không hứa dedupe vô hạn. | Backend contract. |
| **R1-37** | User mở app ngay sau lượt mất ACK. | UI “Đã lưu trên thiết bị, chờ xác nhận”. | Compose UI. |
| **R1-38** | User tắt mạng sau R1. | Note vẫn truy vấn Room được. | Offline E2E. |
| **R1-39** | Server ACK R1 khi user đổi thiết bị. | Không tự merge phiên bản khác nếu chưa có conflict policy. | Multi-device integration. |
| **R1-40** | Test thiếu backend thật nhưng report PASS durability. | Phải ghi NOT RUN cho server restart/DB test. | QA/reporting. |

### 33.1. Ba phép đo tối quan trọng của bài

**Không suy luận từ số request sang số lần ghi:**

| Mốc | HTTP requests | Remote business writes | Room pendingSync | Room outbox |
| --- | ---: | ---: | --- | --- |
| Trước gửi | 0 | 0 | true | v1 tồn tại |
| **Sau lỗi ở S2** | **1** | **1 (R1)** | **true** | **v1 tồn tại** |
| **Sau retry ACK R1** | **2** | **1 (vẫn R1)** | **false** nếu local vẫn v1 | v1 đã xóa |
| Nếu local đã là v2 lúc ACK R1 | 2 | 1 cho v1 | **true** vì v2 | v2 vẫn tồn tại |

**Đây là các số kỳ vọng theo fixture đã định**, không phải số đo lấy từ server thật. Một test có thể PASS ở tầng fake và NOT RUN ở tầng backend durability.

### 33.2. Thêm test riêng cho lỗi có xác suất thấp nhưng tác động lớn

- Account isolation sau logout/relogin.
- Hai request cùng key cạnh tranh tại unique index.
- Server commit thành công nhưng ledger commit thất bại (đáng ra phải rollback **cả hai**).
- ACK R1 đến trễ sau khi local v2 đã tạo.
- Key TTL hết trong khi client offline nhiều ngày.
- App bị kill giữa các bước cập nhật Room.
- HTTP client tự retry khiến log số lượt mạng khác số lượt Worker.

## 34. Không gán nhầm PASS cho một tầng khác

| Bằng chứng đã có | Bạn có thể kết luận | Không thể kết luận |
| --- | --- | --- |
| `FakeRemoteLedgerTest` PASS | Fake store dedupe theo key/payload đúng. | Backend production có transaction thật. |
| `CommitR1LostAckHttpTest` PASS | Loopback HTTP drop sau fake R1, retry nhận ACK cũ. | Room/Worker và server DB bền vững. |
| `R1LostAckRoomTest` PASS | Room giữ pending, apply ACK đúng với fake transport. | Socket thật, WorkManager constraints hoặc server failover. |
| `TestDriver` WorkManager PASS | WorkRequest có constraints/delay/test scheduling đúng. | Android scheduler thực thi đúng thời điểm trên mọi OEM. |
| E2E offline với staging PASS | Hành trình đã chạy trên môi trường staging/test được mô tả. | Production backend chắc chắn có cùng transactional guarantees. |
| Backend DB restart test PASS | Ghi/ledger còn sau restart trong môi trường kiểm thử. | Mọi tình huống partition, failover và retention vô hạn. |

**Một bài test nhỏ là bằng chứng của đúng ranh giới nó kiểm tra.** Kết hợp các bằng chứng để tiến đến độ tin cậy cao hơn, không biến một test xanh thành khẳng định tổng quát.

## 35. Những lỗi triển khai thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách sửa/kiểm thử |
| --- | --- | --- |
| Client báo “server không ghi” khi nhận EOF. | Coi transport error là rollback. | Dùng trạng thái Unknown + retry idempotent. |
| Gửi retry tạo R2. | Mỗi retry tạo operationId mới. | Lưu key trong Room outbox và reuse. |
| Gửi retry tạo hai remote note. | Server thiếu ledger/unique constraint. | Ghi business change + ledger trong cùng transaction. |
| Có ledger R1 nhưng remote note không tồn tại. | Ghi ledger trước, business transaction rollback. | Test atomicity server DB. |
| Remote note có R1 nhưng ledger rỗng. | Note commit nhưng ledger không commit. | Transaction/unique key chung. |
| Lượt đầu test không có IOException. | HTTP client auto retry hoặc sai SocketPolicy. | Tắt auto retry trong test; ép HTTP/1.1; kiểm tra Dispatcher. |
| Test pass nhưng server fake chưa ghi. | Chỉ dùng `enqueue(DISCONNECT_AFTER_REQUEST)`. | Dispatcher phải gọi `ledger.commit` trước khi drop. |
| Test trả HTTP 500 thay vì mất response. | Nhầm status error với transport loss. | Dùng socket close trước headers. |
| Client nhận status 200 rồi JSON truncated. | Cắt response body, không phải S2. | Phân loại S3; chưa ACK hợp lệ. |
| `server.requestCount=2` bị xem là hai lần ghi. | Nhầm network requests với business writes. | Assert riêng `physicalWrites`/remote rows. |
| Lượt 2 payload khác lượt 1. | Rebuild từ note mới nhất thay vì outbox snapshot. | Snapshot JSON/version ổn định. |
| Cùng key khác payload vẫn trả R1. | Server không so fingerprint. | Từ chối key mismatch, không cập nhật note. |
| Note local mất sau lỗi mạng. | Xóa note khi upload exception. | Room-first, giữ local và outbox. |
| UI báo synced sau IOException. | Không kiểm ACK. | Synced chỉ sau valid ACK + Room apply. |
| Worker retry nhưng không còn operation. | Xóa outbox trước ACK transaction. | Xóa chỉ trong transaction xác nhận. |
| Process restart tạo key mới. | Key nằm trong ViewModel/RAM. | Persist trong Room outbox. |
| ACK R1 làm local v2 pending=false. | Không so localVersion/ackedVersion. | Transaction version guard. |
| ACK của A sửa note B. | Query chỉ theo noteId. | Composite key/account-scoped SQL. |
| Op của A gửi bằng token B sau logout. | Worker luôn lấy current token. | Session owner/generation guard. |
| WorkManager retry vô hạn khi 401. | Coi auth expiry là lỗi mạng tạm. | WaitForLogin và re-enqueue khi hợp lệ. |
| WorkManager xếp hai job cùng operation. | Thiếu unique work policy. | Unique name theo account+op, test scheduler. |
| `NetworkType.CONNECTED` nhưng sync vẫn lỗi. | Endpoint/TLS/server không hoạt động. | Retry idempotent; connectivity ≠ ACK. |
| Một note upload trùng sau server restart. | Idempotency cache chỉ RAM. | Test ledger DB bền vững. |
| Retry sau nhiều ngày bị xử lý mới. | Key retention hết trước retry. | Tài liệu TTL/reconciliation, không hứa forever. |
| Data test dùng real user token. | Fixture không an toàn. | Tài khoản QA, token giả, redact logs. |
| Unit test PASS nhưng Room query sai. | Chỉ fake DAO, không test SQL. | Instrumented Room/transaction test. |
| E2E PASS nhưng server transaction race. | Staging server không có concurrent tests. | Server DB unique key/concurrency tests. |
| Báo cáo ghi “exactly once” nhưng chỉ có lock RAM. | Overclaim tính phân tán/durability. | Diễn đạt chính xác scope/TTL. |

### 35.1. Quy trình debug tuần tự

1. Lượt đầu có **cùng operationId** với outbox đã tạo khi local commit không?
2. HTTP request có đi tới `Dispatcher` không?
3. `ledger.commit` có chạy **trước** `DISCONNECT_AFTER_REQUEST` không?
4. `FakeRemoteLedger.physicalWrites` sau lượt 1 bằng mấy?
5. Server store có `remote-501/R1` không?
6. Client nhận lỗi I/O, hay đã có HTTP status/body?
7. OkHttp có đang tự retry trước khi test assert không?
8. Room note còn `pendingSync=true` và outbox v1 còn không?
9. Lần retry có cùng header `Idempotency-Key` không?
10. Body có thực sự không đổi, kể cả localVersion và baseRevision không?
11. Server trả `Replayed(R1)` hay `Created(R2)`?
12. Client parse ACK đủ bốn trường và match đúng operation/note không?
13. Apply ACK có nằm trong Room transaction không?
14. Note có bị sửa local thành v2 trước ACK không?
15. Worker có sử dụng token đúng account đang sở hữu operation không?
16. Test có thật sự khởi động server DB bền vững hay chỉ map RAM?
17. Kết quả đang xem là của unit, HTTP, Room, Worker hay E2E?
18. Có test nào chưa chạy nhưng đã bị đánh PASS không?

## 36. Bài thực hành: tái hiện R1 lost ACK theo bốn tầng

**Mục tiêu:** Viết test cho một ghi chú offline-first: server fake **ghi R1 trước**, response bị mất, client giữ local pending và retry **chỉ tạo một remote write**.

### 36.1. Dữ liệu bắt buộc

| Biến | Giá trị dùng trong bài |
| --- | --- |
| Account | `user-a` |
| Note | `note-a-101` |
| Title | `Kế hoạch tuần` |
| Body | `Chuẩn bị kế hoạch ngoại tuyến.` |
| Local version | `1` |
| Operation ID | `op-a-101-v1` |
| Remote ID | `remote-501` |
| Remote revision | **R1** |
| Lỗi mạng | `DISCONNECT_AFTER_REQUEST` sau fake commit |
| Kết quả sau lượt 1 | Không ACK, Room pending=true |
| Kết quả sau lượt 2 | ACK R1, Room pending=false nếu local chưa v2 |
| Số HTTP request | **2** |
| Số physical remote writes | **1** |

Tất cả là **fixture cho một chuỗi thử nghiệm duy nhất**. Các bài mở rộng (logout, v2, rollback) phải reset database/server giữa các ca hoặc nêu rõ chuỗi trạng thái.

### 36.2. Nhiệm vụ T1 — Thiết kế giao thức

Viết một hợp đồng gồm:

- HTTP method/path.
- Client note ID, local version, operation ID, payload.
- Cách tạo key và lúc lưu key.
- Cách server scope principal và kiểm payload.
- Transaction tạo R1 + idempotency ledger.
- ACK chứa operationId/clientNoteId/remoteId/revision.
- Retry cùng key/body.
- Chính sách 401/409/503 và retention.
- Điều kiện “synced” ở client.

**Đầu ra:** Một bảng invariant, không chỉ một chuỗi “POST /notes”.

### 36.3. Nhiệm vụ T2 — HTTP fault injection

Dùng MockWebServer API tương ứng phiên bản mà project chọn.

1. Tạo fake remote store có `physicalWrites`.
2. Tạo dispatcher nhận POST và validate key.
3. Khi key chưa có, gọi `commit(R1)` **trước**.
4. Đóng socket **trước gửi HTTP response**.
5. Dùng OkHttp client đã tắt retry tự động trong test.
6. Assert lượt 1 ném `IOException` và remote store có R1.
7. Gửi lại cùng request.
8. Assert lượt 2 trả 200/ACK R1.
9. Assert requests=2, writes=1.
10. Thử cùng key nhưng payload khác, server từ chối.

**Không tính T2 PASS** nếu chỉ mock hàm HTTP ném exception mà không có remote store đã ghi.

### 36.4. Nhiệm vụ T3 — Room pending và outbox

1. Commit note v1 + outbox bằng transaction Room.
2. Dùng fake transport commit R1 rồi làm mất ACK.
3. Đọc Room: note vẫn pending và operation vẫn còn.
4. Retry đọc từ outbox **cùng key/payload**.
5. ACK R1 được apply trong Room transaction.
6. Note local v1 synced, outbox v1 xóa.
7. Kiểm tra thêm local v2 trước ACK v1: v2 vẫn pending.
8. Test rollback khi lỗi xảy ra trước khi ghi outbox.
9. Test DB file-backed reopen giữ key/payload.

**Không tính T3 PASS** nếu chỉ assert một value trong `StateFlow` của fake repository mà không chạy Room DAO/transaction thật.

### 36.5. Nhiệm vụ T4 — Worker và phục hồi

1. Định nghĩa `SyncNoteWorker` sử dụng outbox operation.
2. Mất ACK → `Result.retry()`, giữ operation.
3. Cấu hình network constraint/backoff và unique work.
4. Test WorkManager scheduling bằng `TestDriver` khi phù hợp.
5. Simulate A logout trước retry; không dùng B credential.
6. Simulate process restart bằng Room file-backed.
7. Kiểm tra server restart bằng database test riêng (nếu backend/hạ tầng có).
8. Ghi rõ tầng nào PASS, tầng nào **NOT RUN**.

### 36.6. Biên bản nghiệm thu học viên

| Mã | Kết quả kỳ vọng | Quan sát thực | PASS/FAIL/NOT RUN |
| --- | --- | --- | --- |
| **E01** | Note/outbox cùng Room transaction. | [Điền] | [Điền] |
| **E02** | Lượt 1 server fake ghi R1. | [Điền] | [Điền] |
| **E03** | Lượt 1 ngắt trước HTTP response. | [Điền] | [Điền] |
| **E04** | Client lượt 1 nhận IOException. | [Điền] | [Điền] |
| **E05** | Room vẫn pending và outbox tồn tại. | [Điền] | [Điền] |
| **E06** | Lượt 2 gửi cùng key/body. | [Điền] | [Điền] |
| **E07** | Lượt 2 nhận ACK R1. | [Điền] | [Điền] |
| **E08** | Tổng request 2, write 1. | [Điền] | [Điền] |
| **E09** | Same key/different body bị reject. | [Điền] | [Điền] |
| **E10** | ACK v1 → pending=false nếu local v1. | [Điền] | [Điền] |
| **E11** | ACK v1 không xóa pending local v2. | [Điền] | [Điền] |
| **E12** | Worker Retry không tạo key mới. | [Điền] | [Điền] |
| **E13** | Room DB file-backed reopen giữ outbox. | [Điền] | [Điền] |
| **E14** | A logout/B login không gửi A bằng B token. | [Điền] | [Điền] |
| **E15** | Server restart còn ledger và R1. | [Điền] | [Điền] |
| **E16** | Không dùng dữ liệu thật trong log/test. | [Điền] | [Điền] |

**Đặc biệt:** E15 cần backend persistence test thật; fake ledger trong RAM **không đủ** để đánh PASS. Nếu môi trường không có server DB test, ghi `NOT RUN — SERVER_DB_FIXTURE_UNAVAILABLE`, không bịa kết quả.

## 37. Hướng dẫn tự đối chiếu bài thực hành

### 37.1. T1: hợp đồng idempotency đúng

- Operation key `op-a-101-v1` được tạo **một lần khi Room commit**.
- Server scope theo principal `user-a` và fingerprint payload.
- Note remote R1 + ledger được commit nguyên tử.
- Retry cùng key/payload trả lại ACK remote-501/R1.
- Same key/payload khác bị từ chối.
- Có retention/reconciliation policy rõ.

### 37.2. T2: xác định đúng mốc ngắt

- `MockWebServer.Dispatcher.dispatch` đã chạy `ledger.commit`.
- `Created` trả response với `SocketPolicy.DISCONNECT_AFTER_REQUEST`.
- Client đã tắt auto retry để quan sát đúng IOException lượt 1.
- R1 tồn tại **trước lượt retry**.
- Lượt 2 là `Replayed`, không tăng `physicalWrites`.

Nếu only `server.enqueue(MockResponse().setSocketPolicy(...))`, vẫn chưa chứng minh fake server ghi R1.

### 37.3. T3: đúng trạng thái Room

- Sau lỗi: pendingSync=true, ackedLocalVersion=0, outbox `op-a-101-v1` còn.
- Sau ACK hợp lệ: ackedLocalVersion=1; remoteRevision=R1.
- Local v1: pendingSync=false.
- Local v2: pendingSync=true, outbox v2 còn; ACK v1 không báo v2 đã sync.
- Tạo note và operation cùng transaction, xóa outbox sau ACK transaction.

### 37.4. T4: WorkManager và account

- Worker đọc operation từ Room; không tạo key theo số lần retry.
- Lỗi transport → retry/backoff, không tự đánh dấu synced.
- 401/đổi account → chờ đúng session, giữ dữ liệu local phù hợp chính sách.
- Test scheduling bằng WorkManager tooling riêng.
- Reopen Room file-backed phải còn outbox.
- Backend DB durability phải được xác nhận bằng server test thực nếu muốn tuyên bố tính chất đó.

### 37.5. Đừng coi “hai request, một write” là chuyện của riêng client

Client retry cùng key **chỉ tạo điều kiện** cho idempotency. Server phải có transaction/unique index/ledger và phản hồi đúng. Nếu server xử lý mọi POST như thao tác tạo mới, client không có cách thần kỳ biến hai POST thành một commit chỉ bằng `WorkManager`.

## 38. Câu hỏi tự kiểm tra

1. R1 trong tình huống bài có nghĩa gì?
2. Lỗi `IOException` có chứng minh server chưa nhận request không?
3. Ba khả năng xảy ra với server khi client mất response là gì?
4. `DISCONNECT_AFTER_REQUEST` khác `DISCONNECT_AT_START` ở điểm nào?
5. Tại sao `HTTP 500` không tương đương không có response?
6. Vì sao phải gọi `ledger.commit` trước khi trả MockResponse disconnect?
7. Vì sao chỉ enqueue một socket policy không chứng minh đã ghi R1?
8. `clientNoteId` khác `operationId` ở đâu?
9. `operationId` có nên tạo mới khi Worker retry không?
10. WorkRequest.id có phải idempotency key của nghiệp vụ không?
11. Vì sao server phải scope ledger theo principal?
12. Nếu cùng key nhưng payload khác, server nên làm gì?
13. Transaction server nên ghi những gì cùng lúc?
14. Nếu note đã ghi nhưng ledger chưa ghi, nguy cơ nào xuất hiện?
15. Tại sao phải có key retention đủ dài?
16. Hai HTTP requests có đồng nghĩa hai remote writes không?
17. Sau server commit R1 nhưng ACK mất, Room nên ở trạng thái gì?
18. Client có được báo “đã đồng bộ R1” ngay sau IOException không?
19. Retry cùng operation phải giữ lại những trường nào?
20. Vì sao cần `requestJson` snapshot trong outbox?
21. Một note được sửa thành v2 trước ACK v1 thì pendingSync thế nào?
22. `ackedLocalVersion` giải quyết race nào?
23. Vì sao phải update note và xóa outbox trong cùng Room transaction?
24. Room in-memory test có chứng minh persistence qua process death không?
25. `pm clear` có phù hợp test process restart không?
26. Khi process chết sau server commit trước ACK, key được lấy từ đâu?
27. WorkManager `Result.retry()` có xác nhận server đã rollback không?
28. `NetworkType.CONNECTED` có chứng minh server ACK không?
29. Worker A được phép dùng token B khi A logout không?
30. Khi retry gặp HTTP 409, vì sao cần phân biệt idempotency mismatch và revision conflict?
31. FakeRemoteLedger có chứng minh database server bền vững qua restart không?
32. Vì sao một server có idempotency cache RAM nhưng DB note bền vững có thể ghi trùng sau restart?
33. Test nào xác minh HTTP bytes và socket drop thật?
34. Test nào xác minh Room vẫn pending sau lỗi?
35. Test nào xác minh lịch WorkManager và constraints?
36. Làm sao assert không có R2 sau retry?
37. Tại sao client retry cùng key chưa đủ nếu backend thiếu ledger?
38. Khi key hết TTL nhưng client còn pending, nên làm gì?
39. Có nên ghi token thật và body ghi chú thật trong test report không?
40. Nếu chưa test server restart, báo QA thế nào?

### 38.1. Đáp án ngắn

1. Remote revision đầu tiên của note đã được server commit.
2. Không.
3. Chưa nhận, nhận nhưng rollback, đã commit nhưng response thất lạc.
4. Một cái sau request (test còn cần commit nghiệp vụ), một cái trước request.
5. 500 là response có status; lỗi mất ACK không có response hợp lệ.
6. Để tái hiện **commit trước drop**.
7. Không có simulated business write/ledger trong test đó.
8. Một ID của note, một ID của thao tác ghi có thể retry.
9. Không; giữ cùng key cho cùng operation.
10. Không, work ID thuộc scheduler.
11. Tránh lẫn principal/quyền và key collision.
12. Từ chối/reconcile, không ghi lại âm thầm.
13. Business state R1 và ledger outcome.
14. Retry có thể ghi R2 hoặc duplicate.
15. Retry có thể xảy ra sau nhiều giờ/ngày.
16. Không; requests=2 có thể writes=1.
17. Pending=true, outbox còn.
18. Không, vì chưa quan sát ACK.
19. Key, account context, payload logic, local version, precondition.
20. Retry không gửi nhầm body v2 bằng key v1.
21. Vẫn true cho v2 chưa ACK.
22. ACK cũ không xóa trạng thái dirty phiên bản mới.
23. Không để state nửa synced/nửa pending sau crash.
24. Không, cần file-backed/persistence test.
25. Không; `pm clear` xóa app data.
26. Outbox trong Room đã commit.
27. Không, chỉ yêu cầu retry job.
28. Không.
29. Không.
30. Hai lỗi có cách khôi phục khác nhau.
31. Không, chỉ map/lock RAM trong test.
32. Ledger RAM mất, retry trông như operation mới.
33. MockWebServer + OkHttp integration.
34. Room DAO/use case integration.
35. WorkManager test init/driver.
36. Assert physicalWrites=1, ledger/remoteRevision R1.
37. Server mới quyết định side effects có dedupe thật không.
38. Reconciliation/lookup remote theo hợp đồng, không blind create.
39. Không, dùng fixture/redaction.
40. `NOT RUN`, nêu thiếu server DB fixture và giới hạn bằng chứng.

## 39. Ghi nhớ

- **Bài toán:** Server đã commit **R1**, kết nối bị đóng **trước response**, client chỉ thấy **không có ACK**.
- **Không suy server state từ lỗi mạng.** Timeout/EOF/reset không chứng minh rollback.
- **Hai request không đồng nghĩa hai write.** Test phải assert riêng request count, remote record và physical write count.
- **Idempotency key được tạo một lần cho một operation**, lưu trong Room outbox, dùng lại trên mọi retry.
- **Server phải dedupe bằng ledger + transaction**; cùng key khác payload không được âm thầm thành ghi chú mới.
- **Fault injection đúng mốc:** commit R1 trước rồi mới áp `DISCONNECT_AFTER_REQUEST`; một test chỉ mock IOException là chưa đủ.
- **Sau lost ACK:** note Room vẫn tồn tại và pending=true, operation v1 vẫn còn; không báo đồng bộ thành công.
- **Sau retry ACK:** kiểm tra đúng operation/note/revision và commit Room transaction trước khi xóa outbox.
- **ACK R1 không phải ACK v2.** Dùng localVersion/ackedLocalVersion để tránh đánh dấu đồng bộ sai.
- **WorkManager lập lịch retry chứ không cung cấp exactly-once HTTP**. Có network không có nghĩa server đã ACK.
- **Không trộn tài khoản.** Operation A phải có owner/credential A, kể cả khi B đang đăng nhập.
- **Phân tầng kiểm thử:** pure policy/fake ledger, HTTP socket test, Room transaction/persistence, Worker/scheduling, E2E và server DB durability.
- **Không overclaim:** In-memory ledger không chứng minh server crash recovery; “exactly once mãi mãi” cần hợp đồng mạnh và test thực tế.
- **Chỉ báo PASS khi đã quan sát thật**, còn thiếu hạ tầng phải ghi NOT RUN kèm lý do.

### Tài liệu tham khảo

- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- [Android Developers — Room database](https://developer.android.com/training/data-storage/room).
- [Android Developers — Access data with Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data).
- [Android Developers — Test and debug Room databases](https://developer.android.com/training/data-storage/room/testing-db).
- [Android Developers — Room transactions](https://developer.android.com/reference/kotlin/androidx/room/package-summary).
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager).
- [Android Developers — Testing Worker implementation](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl).
- [Android Developers — Integration tests with WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing).
- [Android Developers — TestDriver API](https://developer.android.com/reference/kotlin/androidx/work/testing/TestDriver).
- [Android Developers — Testing Android apps](https://developer.android.com/training/testing).
- [Square — OkHttp documentation](https://square.github.io/okhttp/).
- [Square — MockWebServer README and APIs](https://github.com/square/okhttp/tree/master/mockwebserver).
- [IETF RFC 9110 — Idempotent methods (HTTP semantics)](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

> **Phạm vi chuẩn HTTP:** `POST` không mặc định idempotent chỉ vì app gửi `Idempotency-Key`. Dedupe phải được **giao thức dịch vụ và backend thực hiện**; RFC về idempotent methods không tự cấp exactly-once semantics cho một endpoint POST tùy ý.
