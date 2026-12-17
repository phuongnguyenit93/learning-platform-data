# Thiết lập testability bằng abstraction cho mạng, lưu trữ và thời gian

Ứng dụng di động thường có những lỗi khó tái hiện: người dùng đang lưu báo cáo thì mất mạng; đồng bộ thành công trên server nhưng app bị kill trước khi cập nhật cơ sở dữ liệu; một tác vụ retry chạy chậm hơn dự kiến; dữ liệu của tài khoản A hiện trong phiên đăng nhập B; kiểm thử chỉ PASS khi máy lập trình viên có Internet và đồng hồ ở đúng ngày. Những lỗi này không được giải quyết bằng cách thêm nhiều lời gọi `Thread.sleep()` hoặc xây một mock server khổng lồ cho mọi màn hình.

**Testability** là khả năng thiết kế ứng dụng để chủ động tạo đầu vào, quan sát kết quả và lặp lại cùng một tình huống mà không phải phụ thuộc vào mạng thật, bộ nhớ thật, đồng hồ thật hoặc lịch chạy không chắc chắn của Android/iOS. Đối với mô-đun **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, offline và tác vụ nền, đồng thời xem xét phương án đa nền tảng — testability bắt đầu từ **ranh giới phụ thuộc** của mã nghiệp vụ.

Bài này thuộc chương **Chiến lược kiểm thử**. Trọng tâm là dựng các **abstraction (interface/protocol)** cho **mạng**, **lưu trữ** và **thời gian**, rồi dùng implementation thật ở runtime và **fake/spy/controlled implementation** trong test. Ví dụ sử dụng Kotlin/Android và Swift/iOS với một luồng lưu và đồng bộ báo cáo ngoại tuyến. Mã minh họa cần được điều chỉnh theo phiên bản SDK/deployment target của dự án và **chưa được chạy trên thiết bị thật**.

> **Nguyên tắc:** thay đổi phụ thuộc của hệ thống tại **điểm biên**, không giả toàn bộ thế giới. Logic nghiệp vụ phải có thể được chạy lại với cùng dữ kiện, trong khi một tập integration/device tests độc lập vẫn chứng minh rằng adapter mạng, database và SDK thực sự hoạt động đúng.

## 1. Mục tiêu học tập

Sau khi học, người học có thể:

1. Giải thích vì sao code gọi trực tiếp HTTP, SQLite/Room/Core Data và `Date()/System.currentTimeMillis()` khó kiểm thử tất định.
2. Xác định **ports** cho network request/response, persistent store, wall clock, monotonic clock, delay/scheduler, ID generator và connectivity.
3. Áp dụng **dependency inversion** và dependency injection thủ công/DI container đúng scope, tránh service locator/global singleton khó thay thế.
4. Thiết kế `FakeNetwork` điều khiển response, lỗi, delay, timeout và request cancellation; không dùng Internet thật cho unit test.
5. Thiết kế `FakeStore` có kiểm soát transaction, owner, crash window, optimistic revision và idempotency; biết các giới hạn không thể thay database thật.
6. Thiết kế `FakeClock` để kiểm TTL, deadline, retry, clock rollback, múi giờ và expiration mà không sleep thật.
7. Viết test Kotlin với coroutine test utilities và Swift với XCTest/async-await, kết hợp test doubles ở đúng tầng.
8. Phân biệt unit, component, contract, integration, instrumented/simulator và device tests; xác định claim nào từng tầng được phép đưa ra.
9. Kiểm thử luồng offline-first/outbox và background sync khi app bị kill, account đổi và server báo lỗi tạm.
10. Xây test matrix, tiêu chí nghiệm thu và cách báo cáo PASS/FAIL/BLOCKED trung thực.

## 2. Bài toán xuyên suốt: báo cáo hiện trường NOTE-042

Ứng dụng **Nhật ký hiện trường** cho kỹ thuật viên viết báo cáo, chụp ảnh, lưu trên máy trước và đồng bộ khi có mạng. Phần lớn code chạy trong ứng dụng Android native hoặc iOS native; backend sử dụng authenticated API, DB local giữ **draft** và **outbox**.

### 2.1. Fixture có kiểm soát

| Trường | Giá trị test giả định | Vai trò |
|---|---|---|
| Tài khoản đăng nhập | `test-A` | Owner của báo cáo và outbox |
| Tài khoản kế tiếp | `test-B` | Kiểm thử không lộ dữ liệu khi đổi phiên |
| Báo cáo | `NOTE-042` | Entity được lưu offline |
| Operation ID | `op-042` | Idempotency key ổn định qua retries |
| Dữ liệu | `"Kiểm tra van nước số 3"` | Payload text thử nghiệm, không chứa PII |
| Bắt đầu offline | **08:00:00** | User nhấn Save; phải commit local |
| Mạng trở lại | **08:05:00** | Có *cơ hội* khởi động sync, không phải lời hứa OS |
| Response lần 1 | HTTP **503** | Lỗi tạm có thể retry |
| Response lần 2 | HTTP **503** | Tiếp tục retry có giới hạn |
| Response lần 3 | HTTP **201** | Backend xác nhận operation đã được xử lý |
| Backoff nominal | **500 ms**, **1.000 ms** | Hai khoảng trước lần thử thứ 2 và 3 |
| Backend idempotency | Theo `op-042` + owner | Retry không tạo ba báo cáo |

**Đây là fixture giả định của bài học**, không phải bản ghi thực tế hay SLA của WorkManager/BGTaskScheduler. Trong unit test, ta dùng đồng hồ và scheduler ảo để suy lần thử tương ứng **08:05:00**, **08:05:00.500** và **08:05:01.500**. Trên thiết bị thật, OS, mạng, throttling và backoff library có thể khiến thời gian thực khác; chỉ đo actual runtime ở device/instrumented test.

### 2.2. Bốn bất biến phải giữ

1. **Save offline thành công** nghĩa là draft và outbox intent đã được ghi bền tại chỗ; không phụ thuộc HTTP đang hoạt động.
2. **Retry an toàn** nghĩa là nhiều lần gửi cùng `op-042` không tạo nhiều server effects.
3. **Không mất dữ liệu khi crash**: nếu backend đã commit nhưng ACK mất, lần sau retry/reconcile vẫn giữ idempotency; nếu local transaction chưa commit, không đánh dấu đã đồng bộ.
4. **Owner isolation**: khi `test-A` logout và `test-B` login, response của A không được ghi vào database/view của B hoặc gửi bằng token B.

### 2.3. Mục tiêu test phải là hành vi, không phải phương thức gọi

Kiểm thử tốt hỏi: “Sau hai lỗi 503 và một thành công, có đúng **một** server operation và local outbox chuyển `SYNCED` không?”. Kiểm thử giòn hỏi: “Repository đã gọi chính xác `RetrofitApiService.postNote` 3 lần theo đúng thứ tự code nội bộ chưa?”. Việc đếm lời gọi có ích khi đó là **hợp đồng** (ví dụ bảo vệ API quota), nhưng kết quả nghiệp vụ và invariants quan trọng hơn hình dạng implementation.

## 3. Vì sao code phụ thuộc trực tiếp gây test khó?

### 3.1. Phản ví dụ Android

```kotlin
// PHẢN VÍ DỤ: không dùng làm kiến trúc khuyến nghị.
class NoteUploader(private val context: android.content.Context) {
    suspend fun upload(noteText: String) {
        val now = System.currentTimeMillis()
        val roomDb = openAppDatabase(context)
        val api = createRealRetrofitService()
        if (hasRealInternet(context)) {
            api.postNote(noteText, now)
            roomDb.markSynced(noteText)
        }
    }
}
```

Đoạn này là **pseudocode Kotlin**: `openAppDatabase/createRealRetrofitService/hasRealInternet` chưa được định nghĩa. Nó minh họa các vấn đề:

- Mọi unit test phải có `Context`, Room, Retrofit và Internet hoặc phải can thiệp tĩnh/global.
- Không thể tạo chính xác lỗi 503 lần 1, 2 rồi 201 lần 3 bằng một tham số test.
- Thời gian do máy test quyết định; test expiry/retry cần đợi ngoài đời.
- UI/business logic có thể trực tiếp thao tác DB thay vì có một transaction boundary.
- Không có ổn định `operationId`, dẫn tới duplicate nếu ACK mất.
- Nếu app chết giữa HTTP và DB, chưa có state machine khôi phục.

### 3.2. Phản ví dụ Swift

```swift
// PHẢN VÍ DỤ: lẫn nhiều trách nhiệm.
final class NoteUploader {
    func upload(_ body: Data) async throws {
        let now = Date()
        let request = URLRequest(url:
            URL(string: "https://api.example.invalid/notes")!)
        _ = try await URLSession.shared.data(for: request)
        UserDefaults.standard.set(now, forKey: "lastSync")
    }
}
```

Ngoài việc chưa dùng `body` hay kiểm HTTP status, ví dụ này không định nghĩa owner, server response, idempotency hay durable outbox. Nếu mạng trả HTTP **500** mà transport không throw, code vẫn có thể ghi `lastSync` — một lỗi thiết kế phổ biến. `URLSession.data(for:)` có thể hoàn thành với HTTP error status và **không throw chỉ vì 4xx/5xx**; cần kiểm `HTTPURLResponse.statusCode` riêng.

### 3.3. Những loại nondeterminism quan trọng

| Nguồn không xác định | Tình huống | Giải pháp testability |
|---|---|---|
| HTTP/Internet | Server timeout, token hết hạn, TLS lỗi | Network gateway + scripted fake + integration tests |
| Persistent database | Commit chậm, I/O error, transaction rollback | Store port + fake for policy; real DB integration test |
| Wall clock | DST/timezone, chỉnh giờ máy, ngày hết hạn | Time source injection + server time policy |
| Monotonic duration | Timeout, elapsed duration giữa await/cancel | Monotonic clock / test scheduler |
| Scheduler | WorkManager/BGTaskScheduler quyết định start | Isolate work logic; explicit fake scheduler in unit |
| Randomness | Exponential backoff jitter, UUID | Random/ID source injectable |
| OS lifecycle | Process death, background suspension | Durable intent + restart/instrumented tests |
| Auth owner | A logout/B login giữa response | Session generation, owner-check at commit |
| Concurrency | Hai workers claim một outbox row | Atomic claim/lease, DB uniqueness, race tests |

## 4. Kiến trúc port-and-adapter cho chức năng cần test

### 4.1. Sơ đồ thiết kế

```mermaid
flowchart LR
    UI["Compose/SwiftUI screen"] --> UC["SaveNote / SyncOutbox use case"]
    UC --> NP["NoteUploadGateway port"]
    UC --> SP["LocalOutboxStore port"]
    UC --> TP["WallTime / MonotonicTime port"]
    UC --> RP["RetryPolicy / RandomSource port"]
    UC --> ID["OperationIdSource port"]
    NP --> NA["Retrofit/OkHttp or URLSession adapter"]
    SP --> SA["Room/SQLite or Core Data/SwiftData adapter"]
    TP --> SYS["System clocks in production"]
    RP --> SCH["WorkManager / BGTask scheduler"]
    NP -.-> FN["Scripted fake network in unit tests"]
    SP -.-> FS["In-memory fake storage"]
    TP -.-> FT["Virtual/fake time"]
```

**Dependency direction:** Use case chỉ biết **interface/protocol** và domain values; Android/iOS implementation cụ thể nằm ngoài domain core. UI state/view model phụ thuộc vào use case/repository, không tự quyết định retrofit/URLSession/Room instance ở mỗi lần render.

### 4.2. Ports tối thiểu, không tạo abstraction cho mọi dòng code

Tạo interface khi đó là một **đường biên thay đổi hoặc không xác định**: network API, durable storage, clock, OS scheduler, authentication. Không cần tạo `StringFormatterInterface` cho một hàm thuần `formatLabel()` để tăng testability hình thức. Abstraction tốt có:

- **Contract rõ ràng**: dữ liệu vào/ra, lỗi, cancellation, transaction semantics, owner scope.
- **Không lộ SDK ở core**: `HTTPURLResponse`, Room `Cursor` hay SwiftUI `View` không chui vào policy.
- **Tập trạng thái hữu hạn, có ý nghĩa**: retryable/terminal/auth-required thay vì một exception mơ hồ.
- **Khả năng fake**: dễ tạo response lỗi, không cần Android context hoặc tài khoản network thật.
- **Adapter thật có contract tests**: fake khớp behavior quan trọng của implementation thật.

### 4.3. Composition root

Ứng dụng production lắp dependencies tại **application/service layer**:

```text
Android:
  App/DI container -> RetrofitUploadGateway
                   -> RoomOutboxStore
                   -> AndroidSystemTime
                   -> WorkManager scheduling adapter
                   -> SyncUseCase

iOS:
  App composition root -> URLSessionUploadGateway
                       -> SQLite/CoreDataStore
                       -> SystemTimeSource
                       -> BackgroundTasks adapter
                       -> SyncUseCase

Unit tests:
  test fixture -> ScriptedFakeGateway
               -> InMemoryOutboxStore
               -> MutableFakeTime
               -> DeterministicRetryPolicy
               -> SyncUseCase
```

Không làm `SyncUseCase` tự đi tìm singleton qua `ServiceLocator.get()`; điều đó chỉ **giấu** phụ thuộc và khiến test phải đổi global state, dễ làm test chạy song song can thiệp nhau.

## 5. Abstraction cho mạng: đừng giả HTTP chỉ ở tầng UI

### 5.1. Chọn ranh giới thích hợp

Có hai loại kiểm thử khác nhau:

**Unit nghiệp vụ:** `UploadGateway` trả về kết quả domain, ví dụ `Accepted`, `Retryable`, `RequiresLogin`, `Rejected`. Test không cần biết Retrofit, OkHttp, URLSession hoặc mã JSON serializer cụ thể. Nó kiểm “retry 503 nhưng không retry 400”, “401 yêu cầu đăng nhập”, “retry giữ nguyên idempotency key”.

**Integration network adapter:** dùng mock HTTP server hoặc URL protocol fixture ở local test để kiểm base URL, HTTP headers, auth, JSON schema, status mapping, timeout/cancellation, TLS config phù hợp. Đây là nơi kiểm `503 -> Retryable` và `201 -> Accepted`. Nếu chỉ fake domain gateway mà không bao giờ kiểm adapter thật, một bug như “URLSession 500 được coi success” sẽ không bị phát hiện.

### 5.2. Hợp đồng gateway

| Đầu vào | Quy tắc | Ví dụ |
|---|---|---|
| Operation ID | Giữ ổn định qua retries; backend dedupe trong owner scope | `op-042` |
| Account/tenant | Auth lấy từ current session nhưng request được gắn owner | `test-A` |
| Payload | Dữ liệu domain đã validate, không chia sẻ PII vào logs | Report text |
| Expected revision | Có thể cần precondition/optimistic concurrency | `serverRevision=4` |
| Cancellation | Coroutine/Task bị hủy phải truyền cancellation đúng | User logout/process shutdown |
| Timeout | Phân biệt network timeout, HTTP status và application status | 5s client timeout fixture |
| Accepted response | Backend đã xác nhận operation, có server ID/receipt | HTTP 201 + `serverNoteId` |
| Retryable response | 408/429/5xx hoặc transport issue theo policy | 503, có thể có `Retry-After` |
| Terminal rejection | Validation/conflict/permission denied theo API contract | 400/403/409 |

**Không tự coi mọi 4xx là terminal hoặc mọi 5xx là retryable vô điều kiện**; 401 có thể cần refresh auth, 409 có thể nghĩa optimistic conflict cần merge, 429 có backoff từ server, còn API cụ thể có thể trả JSON business errors. Hãy **tập trung ánh xạ ở adapter**, không rải checks `if (status == ...)` khắp ViewModel.

### 5.3. Kotlin: domain gateway không phụ thuộc HTTP library

```kotlin
data class UploadCommand(
    val operationId: String,
    val ownerAccount: String,
    val noteId: String,
    val text: String
)

sealed interface UploadOutcome {
    data class Accepted(val serverNoteId: String) : UploadOutcome
    data class Retryable(val reason: String) : UploadOutcome
    data class RequiresLogin(val reason: String) : UploadOutcome
    data class Rejected(val reason: String) : UploadOutcome
}

interface NoteUploadGateway {
    suspend fun upload(command: UploadCommand): UploadOutcome
}
```

`reason` ở đây là **mã lỗi kỹ thuật đã giảm nhạy cảm** như `HTTP_503`, `NETWORK_TIMEOUT`; không truyền raw response body có thông tin người dùng lên UI/analytics. Với timeout/cancellation, exception phải được phân loại đúng; **không nuốt `CancellationException` thành retryable** làm một tác vụ đã hủy vẫn tiếp tục ghi DB.

### 5.4. Kotlin: fake network có kịch bản đáp ứng theo thứ tự

```kotlin
class ScriptedUploadGateway(
    outcomes: List<UploadOutcome>
) : NoteUploadGateway {
    private val queue = ArrayDeque(outcomes)
    val received = mutableListOf<UploadCommand>()

    override suspend fun upload(
        command: UploadCommand
    ): UploadOutcome {
        received += command
        check(queue.isNotEmpty()) {
            "No scripted network response left for test"
        }
        return queue.removeFirst()
    }
}
```

Test cấu hình:

```kotlin
val gateway = ScriptedUploadGateway(
    listOf(
        UploadOutcome.Retryable("HTTP_503"),
        UploadOutcome.Retryable("HTTP_503"),
        UploadOutcome.Accepted("server-note-042")
    )
)
```

Fake này **không gọi Internet**. Nó **thất bại rõ** khi test gọi nhiều lần hơn số responses được cấu hình, tránh false PASS do fake luôn mặc định trả `Accepted`. Nó cũng giữ bản ghi request để kiểm `operationId` ổn định. Đây là fake đơn giản, **chưa thread-safe** cho concurrency test; khi kiểm parallel hãy dùng actor/mutex/channel/synchronized fixture hoặc fake kiểm soát thứ tự.

### 5.5. Kiểm thời điểm response, không chỉ nội dung

Một fake mạnh hơn phải cho phép:

1. Nhận request và **chặn ở checkpoint** trước khi trả HTTP.
2. Test đổi account A→B rồi mở khóa response A.
3. Test quyết định owner/session fence ngay trước local DB commit.
4. Simulate `CancellationException` hoặc Task cancellation.
5. Simulate **server accepted nhưng response bị mất**, khác với 503 chưa được commit.

Ví dụ logic:

```text
fakeGateway.acceptAndHold(command op-042):
  serverLedger.addUnique(op-042)
  suspend before client response

test:
  start SyncUseCase.runOnce(account=A)
  await fakeGateway.requestStarted
  logout A / login B
  release response Accepted(server-note-042)
  assert local store for B does NOT get A response
  assert serverLedger count(op-042) == 1
```

Không được mô phỏng “HTTP timeout” bằng cách đảm bảo server **chưa** xử lý request; thực tế timeout có thể xảy ra **sau** server commit. Stable idempotency key và backend reconciliation là biện pháp đúng.

### 5.6. Contract tests giữa fake và adapter thật

| Trường hợp | Fake trả | Adapter thật phải ánh xạ |
|---|---|---|
| 201 với serverId hợp lệ | `Accepted(id)` | Parse JSON/schema, không bỏ qua server ID |
| HTTP 503 | `Retryable(HTTP_503)` | Không đánh dấu SYNCED |
| HTTP 429 + Retry-After | Retryable với delay info theo contract | Không retry ngay nóng |
| HTTP 401 | `RequiresLogin` | Không thử bằng token account khác |
| HTTP 403 | `Rejected(AUTHORIZATION)` | Không tự grant quyền |
| HTTP 409 conflict | Domain conflict hoặc rejection chuyên biệt | Không overwrite server revision |
| HTTP 200 nhưng body malformed | Controlled parse failure | Không biến thành accepted rỗng |
| Network timeout | Retryable hoặc typed transport error | Không suy server rollback |
| Request canceled | Cancellation propagate | Không queue vô hạn |
| TLS/certificate error | Security/connectivity failure | Không vô hiệu hóa TLS validation để test |

Adapter thật có thể được kiểm bằng **local mock HTTP server**/in-memory URLProtocol; test với API server staging chỉ khi được phép, dùng test credentials và không tác động production.

## 6. Abstraction cho lưu trữ: transaction trước, repository sau

### 6.1. Hai loại lưu trữ phải phân biệt

**Local draft** là dữ liệu người dùng nhập; không được mất chỉ vì network unavailable. **Outbox** là yêu cầu đồng bộ bền qua app restart, chứa idempotency key, owner, payload reference và retry metadata. Một server response thành công cũng không tự biến outbox thành SYNCED nếu DB local chưa commit.

```mermaid
flowchart TD
    SAVE["User Save NOTE-042"] --> TX["Local DB transaction"]
    TX --> DRAFT["Write draft + owner"]
    TX --> OUT["Write outbox op-042"]
    OUT --> READY["READY"]
    READY -->|"claim atomic lease"| RUN["IN_FLIGHT"]
    RUN -->|"HTTP 503"| DUE["RETRY_DUE"]
    DUE -->|"clock >= due, claim"| RUN
    RUN -->|"server ACK accepted"| SYNC["SYNCED + server ID"]
    RUN -->|"401 / owner conflict"| HOLD["BLOCKED / AUTH_REQUIRED"]
    RUN -->|"app crash / lease expiry"| RECOVER["Recover stale lease"]
    RECOVER --> READY
```

### 6.2. Không giả transaction bằng hai lần `save()` độc lập

Sai:

```text
saveDraft(note)
process killed
savePendingUpload(note)
```

Sau kill, draft có thể tồn tại mà không có outbox, dẫn tới một báo cáo **không bao giờ đồng bộ**. Đúng hơn:

```text
database transaction:
    insert/update Note owner=A, localRevision=7
    insert Outbox op-042, owner=A, state=READY
commit
```

Hợp đồng nên làm rõ khi nào transaction committed, có thể rollback ra sao và refresh UI dựa vào state nào. Fake store trong unit test có thể **mô phỏng logic**, nhưng **phải có integration test với Room/SQLite/Core Data/SwiftData thật** để chứng minh atomicity.

### 6.3. Các trạng thái outbox cần bền

| State | Ý nghĩa | Bất biến |
|---|---|---|
| `READY` | Có operation cần gửi, chưa được claim | Không bị mất khi app bị kill |
| `IN_FLIGHT` | Worker đã claim với claimId/lease | Không có hai workers tự ý fulfill cùng row |
| `RETRY_DUE` | Lỗi tạm, có dueAt và attempts | Không retry nóng hoặc xóa payload |
| `AUTH_REQUIRED` | Session không được phép upload | Không dùng credentials khác owner |
| `CONFLICT` | Backend báo revision conflict cần merge | Không overwrite bản sửa của user |
| `SYNCED` | Server ACK đã được local commit | Có serverId/receipt hoặc reconciliation marker |
| `DEAD_LETTER` | Vượt policy thử lại, cần user/support | Dữ liệu gốc vẫn có thể được giữ |

### 6.4. Kotlin: abstraction của outbox và lease

```kotlin
data class PendingOperation(
    val command: UploadCommand,
    val claimId: String,
    val failures: Int
)

interface OutboxStore {
    // Atomic claim: only one worker owns this lease.
    suspend fun claimNextReady(
        ownerAccount: String,
        nowEpochMillis: Long
    ): PendingOperation?

    suspend fun markDelivered(
        ownerAccount: String,
        operationId: String,
        claimId: String,
        serverNoteId: String
    ): Boolean

    suspend fun reschedule(
        ownerAccount: String,
        operationId: String,
        claimId: String,
        failures: Int,
        dueAtEpochMillis: Long
    ): Boolean

    suspend fun markBlocked(
        ownerAccount: String,
        operationId: String,
        claimId: String,
        reason: String
    ): Boolean
}
```

**Contract bắt buộc**: mỗi hàm update kiểm **owner + operationId + claimId** và chạy atomically với trạng thái row thích hợp. Nếu một claim đã hết lease và worker khác claim mới, worker cũ không được commit ACK với `claimId` cũ. Bản thật cần thêm claim expiration/lease renewal/reclaim policy và cả **session generation** khi tài khoản đổi.

### 6.5. Fake store có thể làm gì?

Một fake in-memory rất có ích cho:

- Kiểm trạng thái READY → RETRY_DUE → SYNCED.
- Kiểm không thể markDelivered bằng sai owner/claimId.
- Inject lỗi khi `reschedule()`, `markDelivered()` hoặc `commitDraftWithOutbox()`.
- Mô phỏng “database transaction fail before commit” bằng việc giữ state cũ.
- Kiểm nhánh retry không xóa operation khi lỗi 503.

Nhưng nó **không tự chứng minh**:

- SQLite transaction rollback khi process thật chết.
- File/DB durability sau OS kill/reinstall hoặc mất nguồn.
- Concurrent SQL claims/unique indexes, migration, VACUUM/low disk.
- Room `Flow`, SwiftData/Core Data observation, thread confinement.
- Locking/atomicity ngoài một process.

Những điểm đó cần **integration/instrumented tests với DB adapter thật** và failure injection cẩn trọng.

### 6.6. Test một transaction storage không cần Internet

```text
Given: local database empty, account A
When: save NOTE-042 with operation op-042
Then (same DB snapshot):
  Note(NOTE-042, owner=A, text=...) exists
  Outbox(op-042, owner=A, status=READY) exists
  No HTTP request was required

When: simulate DB write error before commit
Then:
  Note and Outbox both absent OR both unchanged
  UI reports retryable save failure without claiming synced
```

Nếu ứng dụng chọn kiến trúc ghi draft vào local DB và outbox vào một hệ thống khác (file/queue), không có transaction chung thì cần journal/recovery pattern. Phải test crash windows, không chỉ mong “hai lần write thường thành công”.

## 7. Abstraction cho thời gian: không chỉ thay `Date()` bằng `FakeDate()`

### 7.1. Ba khái niệm phải tách

| Khái niệm | Dùng cho | API ví dụ | Cảnh báo |
|---|---|---|---|
| **Wall-clock instant** | Thời điểm báo cáo được tạo, dueAt được lưu bền, ngày hiệu lực quyền | Android `System.currentTimeMillis()`; iOS `Date()` | User có thể chỉnh giờ, timezone/DST; không đơn điệu |
| **Monotonic elapsed time** | Đo duration của request trong cùng tiến trình/boot, timeout budget | Android `SystemClock.elapsedRealtime()`; iOS `ProcessInfo.processInfo.systemUptime` hoặc Swift `ContinuousClock` | Không nên lưu làm deadline qua reboot |
| **Scheduler/virtual delay** | Chờ retry, debounce, timeout, kiểm thử thứ tự task | Kotlin coroutines `TestCoroutineScheduler`; Swift test `Clock`/injectable sleeper | OS background scheduler không có exact wake guarantee |

**Đừng gọi `Date.now` mỗi nơi một kiểu**. Nếu một test TTL đặt wall time 08:00 rồi hệ thống test chạy qua DST hoặc CI chạy ở timezone khác, kết quả sẽ giòn. Thời gian của nghiệp vụ cần có **nguồn và semantics** rõ ràng.

### 7.2. Hai clocks trong Kotlin

```kotlin
interface WallTimeSource {
    fun epochMillis(): Long
}

interface ElapsedTimeSource {
    fun elapsedMillis(): Long
}

class AndroidSystemWallTime : WallTimeSource {
    override fun epochMillis(): Long =
        System.currentTimeMillis()
}

// Android-only implementation; not used by plain JVM unit tests.
class AndroidElapsedTime : ElapsedTimeSource {
    override fun elapsedMillis(): Long =
        android.os.SystemClock.elapsedRealtime()
}

class MutableFakeWallTime(
    var nowEpochMillis: Long
) : WallTimeSource {
    override fun epochMillis(): Long = nowEpochMillis

    fun advanceBy(deltaMillis: Long) {
        require(deltaMillis >= 0)
        nowEpochMillis += deltaMillis
    }

    fun setInstant(newEpochMillis: Long) {
        // Allows simulated wall-clock jumps/rollback tests.
        nowEpochMillis = newEpochMillis
    }
}

class MutableFakeElapsedTime(
    var nowElapsedMillis: Long = 0
) : ElapsedTimeSource {
    override fun elapsedMillis(): Long = nowElapsedMillis

    fun advanceBy(deltaMillis: Long) {
        require(deltaMillis >= 0)
        nowElapsedMillis += deltaMillis
    }
}
```

Fake có hai phương thức khác nhau: `advanceBy` mô phỏng thời gian trôi; `setInstant` tạo **wall-clock jump** (ví dụ người dùng đổi giờ). Khi test timeout, nên dùng elapsed/virtual scheduler; khi test expiry có server timestamp, xử lý theo business clock và time-trust policy riêng.

### 7.3. Vì sao một `now()` chung đôi khi không đủ?

Ví dụ request bắt đầu ở wall time 10:00, sau đó user chỉnh máy lùi 1 giờ khi request đang chạy. Dùng `Date() - startDate` có thể ra **thời lượng âm**; nhưng network timeout sau 5 giây phải tiếp tục theo monotonic duration. Tương tự, retry dueAt lưu vào SQLite qua process restart dùng một timestamp tuyệt đối có timezone UTC hoặc số epoch; **không** lưu raw `elapsedRealtime()` như một deadline vĩnh viễn vì boot mới sẽ reset mốc.

### 7.4. Retry backoff và random jitter là hai dependency

Với lỗi 503 liên tiếp, một policy minh họa có:

\[
\operatorname{baseDelay}(n)
=\min(30{,}000,\ 500\times2^{n-1})\ \text{ms},
\]

trong đó \(n=1\) là lỗi retryable đầu tiên. Như vậy:

| Failure ordinal | Delay nominal | Ghi chú |
|---|---:|---|
| 1 | 500 ms | Sau lần gửi 1 |
| 2 | 1.000 ms | Sau lần gửi 2 |
| 3 | 2.000 ms | Sau lần gửi 3 |
| 4 | 4.000 ms | Sau lần gửi 4 |
| 5 | 8.000 ms | Sau lần gửi 5 |
| 6 | 16.000 ms | Sau lần gửi 6 |
| 7 | 30.000 ms | Bị chặn bởi max delay |

Trong môi trường thực, thêm **bounded jitter** tránh nhiều clients retry cùng lúc. Để test được, đưa random source vào policy hoặc dùng seed cố định; không dựa vào `Math.random()`/`Random.Default` toàn cục khi cần assert deadline chính xác. Server có `Retry-After` phải được xử lý theo API contract và rate-limit policy, không cố ghi đè bằng bảng trên.

### 7.5. Kotlin retry policy không sleep

```kotlin
interface RetryPolicy {
    fun delayAfterFailure(failureOrdinal: Int): Long
}

class CappedExponentialRetryPolicy(
    private val initialMillis: Long = 500L,
    private val maxMillis: Long = 30_000L
) : RetryPolicy {
    init {
        require(initialMillis > 0)
        require(maxMillis >= initialMillis)
    }

    override fun delayAfterFailure(
        failureOrdinal: Int
    ): Long {
        require(failureOrdinal >= 1)
        var delay = initialMillis
        repeat((failureOrdinal - 1).coerceAtMost(62)) {
            delay = if (delay >= maxMillis / 2) {
                maxMillis
            } else {
                delay * 2
            }
        }
        return delay.coerceAtMost(maxMillis)
    }
}
```

Mã này là **policy số học đơn giản**, không có jitter; production cần xử lý maxAttempts, Retry-After và request-specific constraints. **Không sleep trong policy**; policy chỉ trả thời gian, store/scheduler quyết định khi nào đủ điều kiện thử lại.

### 7.6. Tại sao không dùng `Thread.sleep(500)` để test?

- Chạy 200 ca test sẽ mất thêm thời gian và dễ flaky khi CI tải cao.
- Một thread có thể bị block thay vì cooperative cancellation.
- Test chỉ biết *đã đợi* nhưng không chứng minh retry job persist đúng dueAt.
- WorkManager/iOS background scheduler có thể không chạy vào thời điểm mong đợi, dù app đã chờ đủ.
- Test không dễ mô phỏng timezone/DST/clock jump.

Thay vào đó: **fake clock advance**, gọi `runOnce()`, assert next dueAt; nếu code cần `delay()`/sleep thật ở tầng async, dùng test scheduler điều khiển ảo.

### 7.7. Kotlin coroutine virtual time

```kotlin
import kotlinx.coroutines.delay

class DebouncedSearch(
    private val sink: suspend (String) -> Unit
) {
    suspend fun submitAfterPause(
        query: String
    ) {
        delay(300)
        sink(query)
    }
}
```

Test:

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class DebounceTimeTest {
    @Test
    fun emittedOnlyAfterVirtual300ms() = runTest {
        val emitted = mutableListOf<String>()
        val subject = DebouncedSearch { emitted += it }

        val task = async {
            subject.submitAfterPause("valve")
        }

        runCurrent()
        advanceTimeBy(299)
        runCurrent()
        assertEquals(emptyList<String>(), emitted)

        advanceTimeBy(1)
        runCurrent()
        assertEquals(listOf("valve"), emitted)
        task.await()
    }
}
```

**Giới hạn:** `runTest` virtual time tự điều khiển những `delay` chạy trong test dispatcher/scheduler của coroutine scope tương ứng. Nếu production code tự khởi tạo một `CoroutineScope(Dispatchers.IO)` giấu bên trong hoặc gọi Android OS scheduler, nó không được điều khiển bởi test scheduler. Nên inject scope/dispatcher ở boundary và test Worker actual execution bằng tầng riêng. Với test debounce thực, còn cần xử lý việc request mới **hủy request cũ**, không chỉ chờ 300 ms.

### 7.8. Test clock rollback

```text
Given:
  server says entitlement validUntil=2029-09-01T00:00Z
  device is offline; client has trusted lease issued at T0

When:
  user manually moves wall clock backward by 7 days

Then:
  app must NOT silently extend an offline lease by 7 days
  server-only operations still require server authorization
  policy can mark local time as UNTRUSTED and require online check
```

**Không có một fake clock nào biến thiết bị bị chỉnh sửa thành secure clock.** Test unit xác minh policy; device security review phải chọn phương pháp phù hợp và chấp nhận giới hạn nếu app cho phép hoạt động offline.

## 8. Abstraction cho ID, randomness và quyền người dùng

### 8.1. Idempotency không được là random mỗi lần retry

Khi user nhấn Save lần đầu:

```text
operationId = generate once -> op-042
database transaction stores Note + Outbox(op-042)
retry 1, 2, 3 -> same op-042
```

**Sai:** mỗi retry gọi `UUID.randomUUID()` rồi gửi ID mới, khiến backend nghĩ đây là ba operations. Trong test, inject một `OperationIdSource` trả `op-042`, assert ổn định. Production có thể dùng UUID/ULID theo product contract, nhưng ID phải được **persist trước lần gửi đầu tiên**.

### 8.2. Kotlin interface cho ID

```kotlin
interface OperationIdSource {
    fun nextId(): String
}

class UuidOperationIdSource : OperationIdSource {
    override fun nextId(): String =
        java.util.UUID.randomUUID().toString()
}

class FixedOperationIdSource(
    private val value: String
) : OperationIdSource {
    override fun nextId(): String = value
}
```

Nếu test tạo nhiều operations, fixed source giống nhau sẽ gây collision. Dùng queue fake IDs thay vì chỉ một constant; điều đó giúp test chứng minh UI double-tap không tạo cùng ID cho hai nghiệp vụ độc lập.

### 8.3. Account/session là một dependency khác

Đừng đọc `AuthManager.currentUser` global ở chỗ tạo request, rồi đọc lại user hiện tại khi ghi DB sau `await` mà không đối chiếu. Một sync run cần **session snapshot**:

```text
SessionSnapshot:
  accountScope=test-A
  authGeneration=17
  tokenRef=opaque

response received after user switches to B (generation=18)
  -> do not commit A response into B partition
```

Có thể cho phép hoàn tất operation thuộc A trong partition A khi policy cho phép và token A còn hợp lệ, nhưng không dùng auth B gửi A payload. Test cần tạo race A→B **tại thời điểm kiểm commit**, không chỉ lúc bắt đầu fetch.

### 8.4. Connectivity port không phải bảo đảm Internet

Android `ConnectivityManager` hoặc iOS `NWPathMonitor` có thể báo đang có network path, nhưng backend DNS/TLS/auth vẫn fail. `NetworkAvailability` abstraction hữu ích để tiết kiệm thử gửi offline, nhưng **không thay thế xử lý lỗi HTTP thực tế**. Test hai trường hợp:

- `isOnline=false`: scheduler có thể trì hoãn, outbox không biến mất.
- `isOnline=true` nhưng gateway trả timeout/503: retry policy vẫn hoạt động.

Không dựng một fake “online ⇒ upload success”, vì chính nó xóa mất các lỗi cần kiểm.

## 9. Kotlin: ghép ba ports thành một use case có thể kiểm

### 9.1. Mục tiêu của `SyncOnePendingNote`

Use case chạy đúng **một** operation đủ điều kiện. Nó không tự tạo thread/service, không gọi Retrofit, Room, WorkManager hoặc đọc đồng hồ global. Worker Android sẽ là **adapter gọi use case**, chứ domain không phụ thuộc ngược vào Worker.

Các kết quả có thể quan sát được:

| Kết quả | Ý nghĩa | State dự kiến |
|---|---|---|
| `NOTHING_DUE` | Chưa có operation tới hạn | Outbox giữ nguyên |
| `DELIVERED` | Server accepted và local ACK commit thành công | SYNCED |
| `RETRY_SCHEDULED` | Lỗi tạm, dueAt được ghi bền | RETRY_DUE |
| `AUTH_REQUIRED` | Không có phiên hợp lệ cho owner | AUTH_REQUIRED |
| `BLOCKED` | Rejection không retry theo policy | BLOCKED/CONFLICT |
| `LOST_CLAIM` | Worker không còn lease được quyền commit | Không overwrite worker mới |

### 9.2. Kotlin implementation minh họa

```kotlin
enum class SyncStep {
    NOTHING_DUE,
    DELIVERED,
    RETRY_SCHEDULED,
    AUTH_REQUIRED,
    BLOCKED,
    LOST_CLAIM
}

class SyncOnePendingNote(
    private val network: NoteUploadGateway,
    private val store: OutboxStore,
    private val wallTime: WallTimeSource,
    private val retryPolicy: RetryPolicy
) {
    suspend fun runOnce(
        authenticatedOwner: String
    ): SyncStep {
        val op = store.claimNextReady(
            ownerAccount = authenticatedOwner,
            nowEpochMillis = wallTime.epochMillis()
        ) ?: return SyncStep.NOTHING_DUE

        // Cancellation is deliberately not caught here.
        val outcome = network.upload(op.command)
        val id = op.command.operationId

        return when (outcome) {
            is UploadOutcome.Accepted -> {
                val committed = store.markDelivered(
                    authenticatedOwner,
                    id,
                    op.claimId,
                    outcome.serverNoteId
                )
                if (committed) SyncStep.DELIVERED
                else SyncStep.LOST_CLAIM
            }

            is UploadOutcome.Retryable -> {
                val failures = op.failures + 1
                val dueAt = wallTime.epochMillis() +
                    retryPolicy.delayAfterFailure(failures)
                val committed = store.reschedule(
                    authenticatedOwner,
                    id,
                    op.claimId,
                    failures,
                    dueAt
                )
                if (committed) SyncStep.RETRY_SCHEDULED
                else SyncStep.LOST_CLAIM
            }

            is UploadOutcome.RequiresLogin -> {
                val committed = store.markBlocked(
                    authenticatedOwner,
                    id,
                    op.claimId,
                    "AUTH_REQUIRED"
                )
                if (committed) SyncStep.AUTH_REQUIRED
                else SyncStep.LOST_CLAIM
            }

            is UploadOutcome.Rejected -> {
                val committed = store.markBlocked(
                    authenticatedOwner,
                    id,
                    op.claimId,
                    outcome.reason
                )
                if (committed) SyncStep.BLOCKED
                else SyncStep.LOST_CLAIM
            }
        }
    }
}
```

**Đây là lõi minh họa**, chưa xử lý toàn bộ lỗi sản phẩm: transport exceptions không phải cancellation, maxAttempts, jitter, Retry-After, clock overflow, claim expiration/release, auth token refresh, server conflict merge và session generation. Những nhánh cần có policy/adapter riêng. Quan trọng là **mọi phụ thuộc có thể được thay bằng fake** mà use case vẫn giữ nguyên.

Lúc app logout, `markDelivered`/`reschedule` trong adapter production phải kiểm **đúng claim + owner + current session generation/authorization policy** trước khi commit. Kiểm owner chỉ ở `runOnce()` không ngăn được race B login ở giữa. Với network mutation, backend phải dedupe theo operation ID; lease local không bảo đảm exactly-once qua mạng.

### 9.3. Fake store một operation — test luồng đơn

```kotlin
class OneOperationOutboxFake(
    private val command: UploadCommand,
    private val leaseId: String = "claim-042"
) : OutboxStore {
    var state: String = "READY"
        private set
    var failures: Int = 0
        private set
    var nextDueAt: Long = 0
        private set
    var confirmedServerId: String? = null
        private set

    override suspend fun claimNextReady(
        ownerAccount: String,
        nowEpochMillis: Long
    ): PendingOperation? {
        if (ownerAccount != command.ownerAccount ||
            state !in setOf("READY", "RETRY_DUE") ||
            nowEpochMillis < nextDueAt
        ) return null

        state = "IN_FLIGHT"
        return PendingOperation(command, leaseId, failures)
    }

    private fun matches(
        owner: String,
        operationId: String,
        claimId: String
    ): Boolean =
        state == "IN_FLIGHT" &&
        owner == command.ownerAccount &&
        operationId == command.operationId &&
        claimId == leaseId

    override suspend fun markDelivered(
        ownerAccount: String,
        operationId: String,
        claimId: String,
        serverNoteId: String
    ): Boolean {
        if (!matches(ownerAccount, operationId, claimId))
            return false
        confirmedServerId = serverNoteId
        state = "SYNCED"
        return true
    }

    override suspend fun reschedule(
        ownerAccount: String,
        operationId: String,
        claimId: String,
        failures: Int,
        dueAtEpochMillis: Long
    ): Boolean {
        if (!matches(ownerAccount, operationId, claimId))
            return false
        this.failures = failures
        this.nextDueAt = dueAtEpochMillis
        state = "RETRY_DUE"
        return true
    }

    override suspend fun markBlocked(
        ownerAccount: String,
        operationId: String,
        claimId: String,
        reason: String
    ): Boolean {
        if (!matches(ownerAccount, operationId, claimId))
            return false
        state = reason
        return true
    }
}
```

**Giới hạn có chủ ý:** fake này chỉ có một row, một lease ID cố định, không thread-safe và không persist sau process restart. Nó phù hợp **unit test của use case**, không được dùng để “chứng minh” atomic SQL claim hoặc crash recovery. DB integration tests sẽ chịu trách nhiệm hai phần đó.

### 9.4. Unit test luồng 503 → 503 → 201 với fake clock

```kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class SyncOnePendingNoteTest {
    @Test
    fun twoTemporaryFailuresThenAccepted() = runTest {
        val command = UploadCommand(
            operationId = "op-042",
            ownerAccount = "test-A",
            noteId = "NOTE-042",
            text = "Kiểm tra van nước số 3"
        )
        val store = OneOperationOutboxFake(command)
        val network = ScriptedUploadGateway(
            listOf(
                UploadOutcome.Retryable("HTTP_503"),
                UploadOutcome.Retryable("HTTP_503"),
                UploadOutcome.Accepted("server-note-042")
            )
        )
        val time = MutableFakeWallTime(nowEpochMillis = 0L)
        val useCase = SyncOnePendingNote(
            network, store, time,
            CappedExponentialRetryPolicy()
        )

        assertEquals(SyncStep.RETRY_SCHEDULED,
            useCase.runOnce("test-A"))
        assertEquals(500L, store.nextDueAt)
        assertEquals("RETRY_DUE", store.state)

        // Not yet due: do not make a second HTTP request.
        assertEquals(SyncStep.NOTHING_DUE,
            useCase.runOnce("test-A"))
        assertEquals(1, network.received.size)

        time.advanceBy(500)
        assertEquals(SyncStep.RETRY_SCHEDULED,
            useCase.runOnce("test-A"))
        assertEquals(1500L, store.nextDueAt)

        time.advanceBy(1000)
        assertEquals(SyncStep.DELIVERED,
            useCase.runOnce("test-A"))
        assertEquals("SYNCED", store.state)
        assertEquals("server-note-042",
            store.confirmedServerId)
        assertEquals(3, network.received.size)
        assertEquals(
            setOf("op-042"),
            network.received.map { it.operationId }.toSet()
        )
    }
}
```

**Tính toán:** fake time bắt đầu tại epoch test `0 ms` cho dễ assert; không phải mốc UTC 08:05 ngoài đời. Sau 503 đầu: due `0+500=500`; sau lỗi thứ hai tại 500: due `500+1.000=1.500 ms`; lần thứ ba accepted lúc 1.500 ms. Nếu chuyển gốc test sang 08:05, mốc nominal tương ứng **08:05:00**, **08:05:00.500**, **08:05:01.500**. Trong unit test không có `Thread.sleep` và không claim rằng Android/iOS sẽ chạy worker đúng mốc đó.

### 9.5. Một test về sai tài khoản

```kotlin
@Test
fun anotherOwnerCannotClaimOperation() = runTest {
    val store = OneOperationOutboxFake(
        UploadCommand("op-042", "test-A", "NOTE-042", "Draft")
    )
    val network = ScriptedUploadGateway(emptyList())
    val useCase = SyncOnePendingNote(
        network,
        store,
        MutableFakeWallTime(0),
        CappedExponentialRetryPolicy()
    )

    assertEquals(SyncStep.NOTHING_DUE, useCase.runOnce("test-B"))
    assertEquals("READY", store.state)
    assertEquals(0, network.received.size)
}
```

Đoạn test là một phương thức cần đặt **bên trong test class có import JUnit/kotlinx.coroutines.test**; không phải file Kotlin đầy đủ độc lập. Nó chứng minh owner scoping ở fake; **không thay test logout A→login B giữa HTTP** ở tầng concurrent integration.

## 10. Swift/iOS: protocol, actor và dependency injection

### 10.1. Các ports cùng ý nghĩa, không ép giống cú pháp Kotlin

Trong Swift, protocol mô tả hành vi; struct/actor adapter triển khai. Đối với mô hình Swift Concurrency, cần xác định **actor isolation** và yêu cầu `Sendable` theo deployment target và Swift language mode. Một object fake chia sẻ trạng thái mutable giữa nhiều tasks phải đồng bộ bằng actor/lock, không cho hai tasks tự sửa `Array` gây data race.

```swift
import Foundation

struct NoteUpload: Sendable, Equatable {
    let operationId: String
    let accountScope: String
    let noteId: String
    let text: String
}

enum UploadResult: Sendable, Equatable {
    case accepted(serverId: String)
    case retryable(reason: String)
    case requiresLogin
    case rejected(reason: String)
}

protocol NoteUploadClient: Sendable {
    func send(_ command: NoteUpload) async throws -> UploadResult
}

protocol WallTimeProviding: Sendable {
    func now() async -> Date
}

protocol RetryDelays: Sendable {
    func afterFailure(_ count: Int) -> TimeInterval
}
```

`throws` cho phép network transport/decoding/cancellation và DB error được biểu diễn rõ. Nếu app muốn ánh xạ mọi lỗi mạng tạm sang `retryable`, hãy làm tại adapter cụ thể; **không bao giờ swallow `CancellationError` thành một outcome thành công**.

### 10.2. Swift: system time và actor fake time

```swift
import Foundation

struct SystemWallTime: WallTimeProviding {
    func now() async -> Date {
        Date()
    }
}

actor MutableTime: WallTimeProviding {
    private var instant: Date

    init(_ start: Date) {
        instant = start
    }

    func now() -> Date { instant }

    func advance(seconds: TimeInterval) {
        precondition(seconds >= 0)
        instant.addTimeInterval(seconds)
    }

    func jump(to value: Date) {
        instant = value
    }
}

struct ExponentialRetry: RetryDelays {
    let firstDelay: TimeInterval
    let maximumDelay: TimeInterval

    func afterFailure(_ count: Int) -> TimeInterval {
        precondition(count >= 1)
        let exponent = Double(min(count - 1, 50))
        return min(maximumDelay,
                   firstDelay * pow(2.0, exponent))
    }
}
```

Khi unit test gọi `await clock.advance(seconds: 0.5)`, nó không phải chờ 500 ms thật; chỉ tăng giá trị thời gian của actor. Đối với `Task.sleep` hoặc Swift `Clock.sleep`, cần injectable sleeper/Clock test adapter riêng. Không tự thay `Date()` trong UI bằng mutable global.

### 10.3. Fake network Swift có bảo vệ trạng thái

```swift
import Foundation

actor ScriptedUploadClient: NoteUploadClient {
    private var scripted: [UploadResult]
    private var calls: [NoteUpload] = []

    init(_ scripted: [UploadResult]) {
        self.scripted = scripted
    }

    func send(_ command: NoteUpload)
        async throws -> UploadResult {
        calls.append(command)
        guard !scripted.isEmpty else {
            throw FakeError.noScriptedResponse
        }
        return scripted.removeFirst()
    }

    func receivedCommands() -> [NoteUpload] {
        calls
    }
}

enum FakeError: Error {
    case noScriptedResponse
}
```

Actor đảm bảo serialized access tới queue và calls **trong actor isolation**, nhưng không tự kiểm retry scheduling, store transaction hoặc server deduplication. Khi muốn kiểm thứ tự interleaving, dùng một fake **controllable suspension point** (continuation/channel) có timeout trong test để tránh bài test treo vĩnh viễn.

### 10.4. Swift: port cho outbox

```swift
import Foundation

struct ClaimedNote: Sendable {
    let command: NoteUpload
    let leaseId: String
    let failures: Int
}

protocol PendingNoteStore: Sendable {
    func claimNextReady(
        owner: String,
        at now: Date
    ) async throws -> ClaimedNote?

    func markSynced(
        owner: String,
        operationId: String,
        leaseId: String,
        serverId: String
    ) async throws -> Bool

    func scheduleRetry(
        owner: String,
        operationId: String,
        leaseId: String,
        failures: Int,
        nextDue: Date
    ) async throws -> Bool

    func markBlocked(
        owner: String,
        operationId: String,
        leaseId: String,
        reason: String
    ) async throws -> Bool
}
```

Trong implementation thật, `claimNextReady`, `markSynced` và `scheduleRetry` phải atomically kiểm owner/lease/DB state; protocol tự nó không tạo transaction. Với actor fake, dễ đảm bảo một mức serialization; với SQLite/Core Data, cần kiểm isolation/transaction/migration bằng test thật.

### 10.5. Swift: một coordinator có thể kiểm tất định

```swift
import Foundation

enum SyncOutcome: Equatable {
    case nothingDue
    case delivered
    case retryScheduled
    case loginRequired
    case blocked
    case lostLease
}

struct SyncPendingNote: Sendable {
    let network: any NoteUploadClient
    let store: any PendingNoteStore
    let time: any WallTimeProviding
    let retries: any RetryDelays

    func runOnce(owner: String) async throws -> SyncOutcome {
        guard let op = try await store.claimNextReady(
            owner: owner, at: await time.now()
        ) else {
            return .nothingDue
        }

        let result = try await network.send(op.command)
        switch result {
        case .accepted(let serverId):
            let ok = try await store.markSynced(
                owner: owner,
                operationId: op.command.operationId,
                leaseId: op.leaseId,
                serverId: serverId
            )
            return ok ? .delivered : .lostLease

        case .retryable:
            let count = op.failures + 1
            let delay = retries.afterFailure(count)
            let now = await time.now()
            let next = now.addingTimeInterval(delay)
            let ok = try await store.scheduleRetry(
                owner: owner,
                operationId: op.command.operationId,
                leaseId: op.leaseId,
                failures: count,
                nextDue: next
            )
            return ok ? .retryScheduled : .lostLease

        case .requiresLogin:
            let ok = try await store.markBlocked(
                owner: owner,
                operationId: op.command.operationId,
                leaseId: op.leaseId,
                reason: "AUTH_REQUIRED"
            )
            return ok ? .loginRequired : .lostLease

        case .rejected(let reason):
            let ok = try await store.markBlocked(
                owner: owner,
                operationId: op.command.operationId,
                leaseId: op.leaseId,
                reason: reason
            )
            return ok ? .blocked : .lostLease
        }
    }
}
```

**Mã minh họa về trách nhiệm**, cần kiểm tương thích Swift compiler/deployment target của dự án. Đặc biệt ở production phải xử lý cancellation, transport errors, session generation, time/overflow và durable leases; đừng xem struct `Sendable` tự đảm bảo state nhất quán giữa network và SQLite.

### 10.6. Swift XCTest: kiểm gateway và fake time

```swift
import XCTest
import Foundation

final class NetworkAndClockTests: XCTestCase {
    func testScriptedNetworkAndFixedTime() async throws {
        let t0 = Date(timeIntervalSince1970: 1000)
        let clock = MutableTime(t0)
        let gateway = ScriptedUploadClient([
            .retryable(reason: "HTTP_503"),
            .accepted(serverId: "server-note-042")
        ])

        let command = NoteUpload(
            operationId: "op-042",
            accountScope: "test-A",
            noteId: "NOTE-042",
            text: "Kiểm tra van nước số 3"
        )

        let first = try await gateway.send(command)
        XCTAssertEqual(first, .retryable(reason: "HTTP_503"))

        await clock.advance(seconds: 0.5)
        let second = try await gateway.send(command)
        XCTAssertEqual(second,
                       .accepted(serverId: "server-note-042"))

        let requests = await gateway.receivedCommands()
        XCTAssertEqual(requests.count, 2)
        XCTAssertEqual(
            Set(requests.map(\.operationId)),
            Set(["op-042"])
        )
        let now = await clock.now()
        XCTAssertEqual(now.timeIntervalSince1970, 1000.5)
    }
}
```

Đây là **một unit test các fake ports**, chưa kiểm `SyncPendingNote` vì chưa cài `PendingNoteStore` fake. Để kiểm toàn luồng iOS tương đương Kotlin, triển khai `actor InMemoryPendingNoteStore` và assert READY→RETRY_DUE→SYNCED khi clock tăng 0.5 rồi 1.0 giây. Không chạy network/URLSession thật trong unit này.

### 10.7. URLSession adapter: kiểm HTTP status trước outcome

```swift
import Foundation

struct UploadReceipt: Decodable {
    let serverNoteId: String
}

struct URLSessionUploadClient: NoteUploadClient {
    let session: URLSession
    let endpoint: URL
    // In production, inject authenticated request construction.

    func send(_ command: NoteUpload)
        async throws -> UploadResult {
        var request = URLRequest(url: endpoint)
        request.httpMethod = "POST"
        request.setValue(command.operationId,
                         forHTTPHeaderField: "Idempotency-Key")
        request.setValue("application/json",
                         forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONEncoder().encode(
            Payload(text: command.text, noteId: command.noteId)
        )

        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse else {
            throw UploadAdapterError.invalidResponse
        }
        switch http.statusCode {
        case 200...299:
            let receipt = try JSONDecoder()
                .decode(UploadReceipt.self, from: data)
            return .accepted(serverId: receipt.serverNoteId)
        case 401:
            return .requiresLogin
        case 408, 429, 500...599:
            return .retryable(reason: "HTTP_TEMPORARY")
        default:
            return .rejected(reason: "HTTP_REJECTED")
        }
    }

    private struct Payload: Encodable {
        let text: String
        let noteId: String
    }
}

enum UploadAdapterError: Error {
    case invalidResponse
}
```

**Cảnh báo:** đoạn này cố ý **chưa có Authorization header, timeout policy, validated baseURL/config, 409 conflict handler, Retry-After, transport error mapping, TLS settings và content-type validation**; vì vậy **không dùng trực tiếp trong production**. Mục tiêu là cho thấy HTTP 500 **không được parse thành Accepted** chỉ vì `URLSession.data(for:)` không throw. HTTP 200/201 chỉ là Accepted nếu server trả receipt hợp lệ theo API contract; backend phải enforce owner/idempotency key.

### 10.8. URLProtocol và Xcode testing

Trong iOS integration-style test, tạo `URLSessionConfiguration.ephemeral`, gắn một custom `URLProtocol` test class qua `protocolClasses` để trả response theo script. Khi đó kiểm được:

- URL path/query, method/headers và payload encode.
- `201` + valid JSON → `Accepted`.
- `503` → `Retryable`; `401` → `RequiresLogin`.
- Malformed JSON hoặc sai content-type → error có cấu trúc.
- Cancellation của `Task` được propagate/cleanup đúng.
- Không log token/PII và không gửi request tới Internet ngoài ý muốn.

Đây là integration adapter test trong process, **không chứng minh TLS pinning, background URLSession daemon, APNs scheduling hoặc thiết bị thật**. Các phần đó có test riêng.

## 11. Database adapter: test contract trước khi tin fake

### 11.1. Room transaction trong Android

Một adapter thật thường triển khai `OutboxStore` bằng Room DAO. Khi lưu bản nháp, có thể dùng:

```kotlin
import androidx.room.withTransaction

// Illustrative adapter code: NoteEntity, OutboxEntity,
// and AppDatabase are supplied by the actual project.
suspend fun persistNoteWithOutbox(
    db: AppDatabase,
    note: NoteEntity,
    outbox: OutboxEntity
) {
    require(note.ownerAccount == outbox.ownerAccount)
    db.withTransaction {
        db.noteDao().upsert(note)
        db.outboxDao().insert(outbox)
    }
}
```

**Đây là code trong ngữ cảnh dự án** vì `AppDatabase`/entities/DAO chưa định nghĩa ở bài. `withTransaction` của Room hỗ trợ chạy cả hai database operations trong cùng transaction. Một test integration cần **inject fail sau Note upsert, trước Outbox insert** và kiểm rollback: không có trạng thái draft tồn tại mà thiếu outbox (hoặc theo product recovery design).

### 11.2. Atomic claim cần điều kiện tại database

Giả sử hai Android workers cùng chạy:

```text
Worker 1: read READY row op-042
Worker 2: read READY row op-042
Worker 1: POST op-042
Worker 2: POST op-042
```

Chỉ dùng `SELECT ... WHERE state='READY'` rồi sau đó `UPDATE state='IN_FLIGHT'` **không atomic** tạo race. Adapter có thể dùng transaction với conditional update/CAS:

```sql
UPDATE outbox
SET state = 'IN_FLIGHT',
    claim_id = :claimId,
    lease_until_ms = :leaseUntil
WHERE owner_account = :owner
  AND operation_id = :operationId
  AND state IN ('READY', 'RETRY_DUE')
  AND due_at_ms <= :now;
```

Kiểm **affected row count == 1** trước khi coi lease đã có. Đây là SQL pattern minh họa; syntax binding/transaction và tính atomic của claim across rows/processes cần triển khai/test trong database thật. Nếu có expired leases, điều kiện reclaim phải được mở rộng an toàn để tránh lặp. Không dùng in-memory mutex của một `Repository` để bảo vệ nhiều processes/instances.

### 11.3. Finish/ACK bằng đúng claim token

```sql
UPDATE outbox
SET state = 'SYNCED',
    server_note_id = :serverId
WHERE owner_account = :owner
  AND operation_id = :operationId
  AND state = 'IN_FLIGHT'
  AND claim_id = :claimId;
```

Khi ảnh hưởng **0 rows**, worker không được tuyên bố đã commit local. Có thể lease đã đổi, account đã invalidated hoặc operation đã được xử lý ở nơi khác. Hãy fetch/reconcile state thay vì lặp câu update vô hạn. **Client-side claim không tạo exactly-once delivery**: backend vẫn cần unique idempotency operation key.

### 11.4. SQLite integration tests phải đo điều gì?

| Test DB | Expected | Tại sao fake chưa đủ |
|---|---|---|
| Note + Outbox insert transaction | Both commit or both rollback | Fake có thể giả atomic mà SQL thật sai |
| Unique operation ID | Duplicate insert không tạo hai rows | Constraint phải có trong schema |
| Hai workers claim cùng row | Một claim thực sự thành công | Race cần SQL transaction/conditional update |
| Stale claim ACK | 0 rows updated; current claim giữ | Conditional update có thể thiếu claimId |
| Process restart/reopen database | Pending rows còn sau restart | In-memory fake biến mất |
| Migration từ schema cũ | Outbox/owner/dueAt không mất | Fake không chạy migration |
| Low disk/disk full | Lỗi rõ; không đánh SYNCED giả | SQLite/file system có lỗi riêng |
| Account A/B | DB query và write đều scope đúng owner | Fake đơn có thể che bug SQL WHERE |

**In-memory Room DB** hữu ích để kiểm DAO/transaction logic nhanh, nhưng không hoàn toàn tương đương file-backed SQLite trong các trường hợp crash/durability/locking trên thiết bị. Dùng thêm file-backed database và instrumented tests khi cần chứng minh persistence qua process death.

### 11.5. Test migration không cần gọi backend

Một regression thường xảy ra khi thêm cột `ownerAccount` hoặc `nextDueAt`:

```text
Given database v1 on device:
  NOTE-042 exists, READY op-042 exists

When app updates to database schema v2:
  migration adds account scope and dueAt

Then:
  NOTE-042 + outbox still present
  owner mapping is correct or safely quarantined
  no duplicate op or accidental SYNCED
  local draft is not deleted
```

Không dùng `fallbackToDestructiveMigration()` như biện pháp mặc định để test “dễ PASS” với dữ liệu thực người dùng. Migration cần fixture schema cũ và kiểm tài liệu đúng chiều rollback/deploy.

## 12. iOS persistence: phân biệt fake actor với persistent store thật

### 12.1. Chọn điểm abstraction

Với Core Data, SwiftData hoặc SQLite, repository có thể cung cấp:

```swift
import Foundation

struct DraftNote: Sendable {
    let id: String
    let accountScope: String
    let body: String
}

protocol NotePersistence: Sendable {
    func persistDraftAndOutbox(
        _ draft: DraftNote,
        operationId: String
    ) async throws

    func loadDrafts(
        accountScope: String
    ) async throws -> [DraftNote]
}
```

Fake actor:

```swift
import Foundation

actor InMemoryNotePersistence: NotePersistence {
    private var notes: [String: DraftNote] = [:]
    private var operationIds = Set<String>()
    private var failBeforeCommit = false

    func setFailure(_ shouldFail: Bool) {
        failBeforeCommit = shouldFail
    }

    func persistDraftAndOutbox(
        _ draft: DraftNote,
        operationId: String
    ) async throws {
        if failBeforeCommit {
            throw FakeStorageError.injectedFailure
        }
        // Simulated atomic commit inside actor isolation.
        notes[draft.id] = draft
        operationIds.insert(operationId)
    }

    func loadDrafts(
        accountScope: String
    ) async throws -> [DraftNote] {
        notes.values.filter {
            $0.accountScope == accountScope
        }
    }

    func hasOperation(_ id: String) -> Bool {
        operationIds.contains(id)
    }
}

enum FakeStorageError: Error {
    case injectedFailure
}
```

**Phạm vi rõ ràng:** actor fake này không có disk persistence, rollback của SQLite, timeout DB, owner checks trong outbox operations hoặc claim logic. Trong thực tế, `notes[draft.id]` nếu chỉ index theo ID toàn cục cần ID không trùng giữa accounts hoặc composite key; fake đơn giản ở đây phục vụ save failure và basic filtering, **không đủ để xác minh tenant isolation toàn diện**.

### 12.2. Swift XCTest: một lần fail không tạo state nửa chừng

```swift
import XCTest

final class NotePersistenceTests: XCTestCase {
    func testFakeFailureLeavesNoDraftOrOutbox()
        async throws {
        let store = InMemoryNotePersistence()
        await store.setFailure(true)

        let draft = DraftNote(
            id: "NOTE-042",
            accountScope: "test-A",
            body: "Kiểm tra van nước số 3"
        )

        do {
            try await store.persistDraftAndOutbox(
                draft, operationId: "op-042"
            )
            XCTFail("Expected injected failure")
        } catch FakeStorageError.injectedFailure {
            // Expected.
        }

        let notes = try await store.loadDrafts(
            accountScope: "test-A"
        )
        let hasOutbox = await store.hasOperation("op-042")
        XCTAssertTrue(notes.isEmpty)
        XCTAssertFalse(hasOutbox)
    }
}
```

Test này chỉ kiểm **fake behavior được lập trình**, không chứng minh một Core Data save transaction thật đúng. Tạo thêm integration test với persistent store:

- Dựng test Core Data stack/SQLite store hoặc SwiftData model container tương ứng schema thật.
- Tiêm lỗi ở transaction/validation boundary theo khả năng hỗ trợ.
- Fetch bằng context khác sau commit để xác minh dữ liệu đã persist.
- Restart app/container hoặc reopen SQLite file trong test chuyên biệt khi muốn kiểm durability.
- Kiểm migration khi đổi schema, concurrency/actor isolation, low storage nếu có phòng test.

### 12.3. Một lưu ý về Keychain/UserDefaults

Không xem `UserDefaults.standard` là database transactional cho outbox quan trọng, hoặc là nơi lưu raw tokens nhạy cảm. Dùng Keychain cho secrets khi thích hợp và persistent database cho dữ liệu nghiệp vụ; viết adapter/test riêng cho những boundary này. Trong unit test, fake Keychain/store có thể inject trạng thái unavailable/locked, nhưng hành vi access groups, accessibility và protected data phải kiểm trên thiết bị/simulator phù hợp.

## 13. OS background scheduler: unit test intent, device test execution

### 13.1. Đưa orchestration ra ngoài domain

```text
SaveNoteUseCase:
  persist draft/outbox atomically
  return SavedLocally
  notify scheduling port that work exists

Android:
  SchedulingAdapter -> WorkManager unique work with constraints
  Worker -> SyncOnePendingNote.runOnce(account scope)

iOS:
  SchedulingAdapter -> BGTaskScheduler request or app-owned trigger
  BGTask handler -> SyncPendingNote.runOnce(account scope)
```

**Wording quan trọng:** `WorkManager.enqueue()` hoặc `BGTaskScheduler.submit()` thành công nghĩa là **yêu cầu lịch được ghi/đệ trình**, không phải công việc đã chạy hoặc server đã ACK. Nếu task bị cancel/expired, bền vững của outbox mới là đường phục hồi.

### 13.2. Kotlin: scheduling port

```kotlin
interface SyncScheduling {
    fun requestSync(ownerAccount: String)
}

class RecordingSyncScheduler : SyncScheduling {
    val owners = mutableListOf<String>()
    override fun requestSync(ownerAccount: String) {
        owners += ownerAccount
    }
}
```

Unit test Save use case có thể assert sau DB transaction thành công, scheduler đã nhận **ý định** sync cho A; sau DB failure không được phát lệnh cho một operation không tồn tại. Tuy nhiên nếu process chết sau DB commit nhưng trước enqueue, cần foreground/startup recovery quét outbox; test riêng crash window đó. Thay vì hy vọng hai systems “cùng lúc”, dùng durable flag/journal và idempotent reschedule.

### 13.3. Android WorkManager tests

Sử dụng test utilities phù hợp version WorkManager/AndroidX của dự án để kiểm Worker invocation, input data, constraints, cancellation và Result mapping. **Không** kết luận “Worker sẽ chạy đúng sau 500 ms” từ một fake clock unit test; WorkManager chịu Doze, App Standby, background restrictions, battery/network. Với test policy:

- `Result.retry()` không nên xóa outbox; chỉ áp nếu worker thực có công việc cần retry.
- Network constraint có thể ngăn start khi offline, **nhưng** network monitor báo online không chứng minh HTTPS thành công.
- Các queued jobs phải được scope owner, không dùng auth B cho job A.
- Unique work và new hints có race khi worker sắp finish; durable refresh-generation hoặc re-enqueue khi cần.
- WorkManager cancellation không bảo đảm backend rollback nếu request đã tới server.

### 13.4. iOS BGTaskScheduler và background URLSession

BGTaskScheduler cho **cơ hội** thực thi khi hệ điều hành cấp lượt, không phải timer chính xác. Trong test:

1. Unit test scheduling adapter gọi đúng request type/identifier/constraints khi phù hợp.
2. Test task handler trực tiếp bằng fake network/store/clock, kiểm expiration/cancellation.
3. Integration test metadata và background task registration đúng cấu hình app.
4. On-device test OS scheduling/Low Power Mode/Background App Refresh/force-quit với expected hợp lý.
5. Nếu cần upload tệp lớn, dùng **background URLSession** và file-based transfer contract theo platform, không cho rằng BGAppRefreshTask giữ arbitrary coroutine chạy vô hạn.

Một fake task callback thành công không chứng minh iOS production sẽ gọi callback khi người dùng force-quit hoặc thiết bị offline.

### 13.5. Cách không để scheduler làm mất công việc

```mermaid
flowchart TD
    A["Local commit Note + Outbox"] --> B["Attempt to enqueue platform scheduler"]
    B -->|"Accepted scheduling"| C["OS may execute later"]
    B -->|"Enqueue failure/crash"| D["Outbox remains READY"]
    C --> E["Claim due operation & upload"]
    E -->|"Success"| F["Mark SYNCED"]
    E -->|"Temporary failure"| G["Persist RETRY_DUE"]
    D --> H["App startup/foreground scans outbox"]
    H --> B
    G --> H
```

**Không phụ thuộc một lệnh enqueue vừa xảy ra trong RAM.** Durable outbox được quét lại sau process restart hoặc khi user foreground, và backend idempotency xử lý duplicate HTTP requests. Đây là giao điểm giữa testability và resilience: chỉ khi có abstraction cho DB, scheduler và network, các điểm crash mới kiểm được độc lập.

## 14. Chiến lược test doubles: fake, stub, spy và mock

### 14.1. Phân loại theo hành vi, không theo tên class

| Test double | Làm gì | Ví dụ | Dễ dùng sai khi |
|---|---|---|---|
| **Stub** | Trả giá trị cố định theo cấu hình | `clock.now()=08:05` | Trả success cho mọi path và che lỗi |
| **Fake** | Có state đơn giản đủ dùng trong test | In-memory outbox READY→SYNCED | Tưởng fake chứng minh SQL thật |
| **Spy** | Ghi nhận request/calls | `RecordingSyncScheduler.owners` | Assert chi tiết implementation không phải contract |
| **Mock** | Kiểm kỳ vọng tương tác theo script | Network gọi một request với opId cố định | Mock quá nhiều nội bộ làm refactor phá test |
| **Fault injector** | Cố tình tạo lỗi/timeout/crash window | DB fail before commit | Quên test đường khôi phục |
| **Virtual clock** | Điều khiển thời gian | 0→500→1500 ms | Dùng wall clock để suy OS background timing |

Một class có thể đóng vai nhiều vai trò (fake + spy); tên không quan trọng bằng **behavior contract** được test bảo đảm. Đừng để fake implementation “thông minh hơn” adapter thật, ví dụ fake tự retry dù production gateway chỉ gửi một request.

### 14.2. Khi nào cần mock calls?

Các tương tác có ý nghĩa nghiệp vụ:

- **Chính xác một lần enqueue** khi Save transaction commit nếu đó là contract, kèm recovery nếu enqueue fail.
- **Không gọi network** khi `AUTH_REQUIRED` hay owner mismatch.
- **Không tạo operation ID mới** cho mỗi retry.
- **Không gọi API Premium** khi offline policy không cho phép.
- **Không log raw token/payload** ra analytics.

Nhưng không cần mock thứ tự `repository.get()` rồi `repository.set()` nếu đổi sang một SQL transaction vẫn đúng domain behavior. Test nên ưu tiên state transitions, ownership, idempotency và user-visible effects.

### 14.3. Fake drift và contract test

Một fake lỗi có thể cho “upload 500 -> Accepted” vì nó không mô phỏng HTTP status. Để tránh:

1. Định nghĩa contract rõ bằng bảng input/output/error.
2. Dùng cùng các **contract scenarios** chạy trên fake và adapter được test qua mock server/DB.
3. Kiểm cancellation và malformed response, không chỉ success.
4. Có integration tests cho ORM/HTTP serializations.
5. Khi thay schema/API, update contract tests trước khi xem unit fake PASS là đủ.

Tốt nhất dùng test data builders chung **trong codebase thực** khi cần, nhưng trong bài học này không tự tạo file phụ hay thêm dependency vào repo ngoài hai tệp được giao.

## 15. Chọn tầng kiểm thử theo mục tiêu chứng minh

### 15.1. Test pyramid phù hợp app mobile

| Tầng | Dùng | Khả năng kiểm | Không bảo đảm |
|---|---|---|---|
| **Pure unit** | Kotlin/JVM, Swift XCTest; fake ports | Policy, state machine, owner, TTL, retry math | SDK/store/server/OS chạy thật |
| **Component/use case** | In-memory store, scripted fake network/time | Multi-step offline flows, cancellation | SQL durability, native scheduler |
| **Contract/adapter** | Local HTTP server, URLProtocol, Room in-memory | DTO/status mapping, SQL query/transaction semantics | Network production, process death toàn hệ thống |
| **Integration** | Real SQLite/Room/Core Data/SwiftData, staging API có phép | DB migrations, persistence, auth headers, API schema | Doze/OEM/physical device variations |
| **UI/instrumented** | Android Espresso/Compose test, iOS XCTest UI tests | Screen state, navigation, accessibility labels, lifecycle paths | Tất cả OS background behavior trong tương lai |
| **Device E2E** | Android/iPhone thật, network/power scenarios | Background constraints, process death, offline/restore | Hard guarantee mọi lần scheduling đúng giờ |
| **Field observation** | Sanitized telemetry/diagnostics | Regressions về latency/failures theo model/OS | Kết quả chính xác cho mọi device/user |

Một test **unit fake clock PASS** không chứng minh iOS sẽ chạy BGAppRefresh đúng 08:05:00. Một **device test PASS** với một Android OEM không chứng minh các OEM khác hành xử giống. Ghi **đúng mức bằng chứng** là một phần testability.

### 15.2. Tiêu chí cho một test tốt

Một test nên có:

- **Arrange/Given**: fixture rõ owner, opId, initial DB state, clock và scripted outcomes.
- **Act/When**: chỉ một hành động hoặc một chuỗi có thứ tự xác định, có checkpoint.
- **Assert/Then**: kết quả domain, không chỉ số lần callback.
- **Isolation**: mỗi test có fake/DB độc lập, không dùng singleton shared state.
- **Determinism**: không real sleep/network/timezone ngầm trong unit.
- **Negative cases**: lỗi HTTP, DB, cancellation, malformed data, wrong owner.
- **Cleanup**: close DB/client, cancel TestScope/Tasks và dọn sandbox fixtures phù hợp.
- **Evidence**: output PASS/FAIL với tên case/fixture; không claim test chưa chạy.

### 15.3. “Fast unit” không đủ cho các thuộc tính hệ thống

Đặc biệt có ba thuộc tính cần layer cao:

**Persistence:** chỉ có file-backed store/instrumented app restart mới cho bằng chứng về dữ liệu qua process death. In-memory fake không có.

**Network/server idempotency:** chính server test database phải có unique `(owner, operationId)` hoặc operation identity theo contract. Đếm calls trong fake client không bảo đảm không tạo duplicate server rows.

**OS scheduling:** WorkManager/BGTaskScheduler quyết định khi nào hệ thống cho chạy; test fake chỉ xác minh app request một lịch hợp lệ. Không tạo SLA từ behavior test fake.

## 16. Ma trận kiểm thử testability của ứng dụng offline-first

Các mã **TST-01..TST-80** dưới đây là **test cases đề xuất, chưa chạy**. Với mỗi test, ghi:

- **PASS** chỉ khi đã chạy trên đúng tầng và có bằng chứng phù hợp.
- **FAIL** nếu kết quả sai contract/invariant.
- **BLOCKED** khi thiếu dependency, thiết bị, quyền mạng hoặc fixture cần thiết.
- **N/A** khi feature/platform không hỗ trợ, kèm lý do.

Không gộp `PASS(fake)` với `PASS(real database)` hoặc `PASS(Android device)`. Một ca có thể có các **kết quả theo tầng** khác nhau; ghi scope của bằng chứng.

### 16.1. Mạng và adapter HTTP

| Mã | Tình huống | Expected | Tầng |
|---|---|---|---|
| **TST-01** | Gateway trả HTTP 201 + receipt hợp lệ | `Accepted(serverNoteId)`; không parse lỗi | Adapter |
| **TST-02** | Gateway trả HTTP 503 | `Retryable`; outbox không SYNCED | Unit + adapter |
| **TST-03** | Gateway trả 503 hai lần rồi 201 | Một operation ID, ba attempts, SYNCED một lần | Unit |
| **TST-04** | Gateway trả 401 | AUTH_REQUIRED; không dùng token khác owner | Unit + adapter |
| **TST-05** | Gateway trả 403 | Rejected authorization, không grant quyền | Adapter |
| **TST-06** | Gateway trả 409 revision conflict | Không overwrite server; chuyển conflict/merge policy | Adapter + integration |
| **TST-07** | Gateway trả 429 + Retry-After | Retry theo server policy, không storm | Adapter |
| **TST-08** | HTTP 200 nhưng JSON malformed | Không mark SYNCED; parse error có cấu trúc | Adapter |
| **TST-09** | HTTP response không có server ID bắt buộc | Reject invalid receipt; giữ pending | Adapter |
| **TST-10** | DNS/transport timeout trước response | Không suy server chưa commit; retry stable op ID | Integration |
| **TST-11** | Backend commit rồi HTTP ACK mất | Retry cùng opId trả existing result, một server effect | Server integration |
| **TST-12** | Coroutine/Swift Task bị cancel giữa request | Cancellation không bị nuốt như Accepted | Unit + adapter |
| **TST-13** | Network báo online nhưng TLS handshake fail | Lỗi được xử lý dù connectivity=true | Adapter/device |
| **TST-14** | Request chứa idempotency key | Same opId qua retries, auth/headers đúng contract | HTTP contract |
| **TST-15** | Scripted fake hết response | Test fail rõ, không tự mặc định 200 | Unit |
| **TST-16** | URLSession trả HTTP 500 mà không throw transport error | Adapter phân loại lỗi, không ghi lastSync success | iOS adapter |

### 16.2. Local storage, transaction và claim

| Mã | Tình huống | Expected | Tầng |
|---|---|---|---|
| **TST-17** | Save NOTE-042 khi offline | Local Note + Outbox READY cùng tồn tại | Unit + DB |
| **TST-18** | Fail sau Note insert trước Outbox insert | DB rollback hoặc journal recover, không partial state | DB integration |
| **TST-19** | Save hai lần cùng opId trái hợp đồng | Unique key chặn duplicate | DB integration |
| **TST-20** | Claim READY khi dueAt đã tới | Một worker nhận claim lease hợp lệ | DB integration |
| **TST-21** | Hai workers claim cùng row đồng thời | Tối đa một CAS/lease claim thành công | Concurrency DB |
| **TST-22** | Claim ID cũ gọi markDelivered sau lease đổi | Update false/0 rows, không overwrite worker mới | DB integration |
| **TST-23** | Lỗi 503 sau claim | Row RETRY_DUE, payload không mất | Unit + DB |
| **TST-24** | App crash sau reschedule commit | dueAt/failure count vẫn còn sau restart | File-backed DB |
| **TST-25** | Crash sau server ACK trước local markDelivered | Retry opId an toàn, không duplicate backend | E2E |
| **TST-26** | SQL markDelivered fail sau HTTP 201 | Không tuyên bố local SYNCED; recover | DB + server |
| **TST-27** | Process restart khi IN_FLIGHT lease chưa hết | Không claim trùng ngay trái contract | DB/instrumented |
| **TST-28** | Lease hết hạn sau kill | Reclaim theo policy, không mất outbox | DB/instrumented |
| **TST-29** | Migration schema đổi owner/dueAt | Draft/outbox giữ đúng data; không destructive fallback | Migration |
| **TST-30** | Low disk/quota khi commit | Lỗi rõ; không fake saved/synced | Device/storage |
| **TST-31** | Query Note theo account B | Không đọc Note/Outbox của A | Unit + DB |
| **TST-32** | iOS actor fake failBeforeCommit | Không có nửa state trong fake; DB thật test riêng | Swift unit |

### 16.3. Thời gian, retry và scheduler ảo

| Mã | Tình huống | Expected | Tầng |
|---|---|---|---|
| **TST-33** | Failure #1 của retry policy | Delay = 500 ms | Unit |
| **TST-34** | Failure #2 | Delay = 1.000 ms | Unit |
| **TST-35** | Failure #3 | Delay = 2.000 ms | Unit |
| **TST-36** | Delay vượt max | Capped at 30.000 ms | Unit |
| **TST-37** | Retry at fake t=0, dueAt=500 | Không gọi network lại khi t<500 | Unit |
| **TST-38** | Fake time t=500, lỗi lần 2 | dueAt=1.500 ms | Unit |
| **TST-39** | Fake time t=1.500, HTTP 201 | Outbox SYNCED, request count 3 | Unit |
| **TST-40** | Coroutine `delay(300)` trong runTest | Emit sau virtual 300 ms, không sleep thật | Kotlin coroutine unit |
| **TST-41** | Swift fake actor advance 0.5s | `now` tăng 0.5s không network/sleep | Swift unit |
| **TST-42** | User chỉnh wall clock lùi 7 ngày | Timeout/lease không tự kéo dài sai policy | Unit + security |
| **TST-43** | User đổi timezone/DST | Expiry UTC không đổi semantics | Unit |
| **TST-44** | Monotonic elapsed time qua wall-clock jump | Duration không âm do chỉnh wall time | Unit/device |
| **TST-45** | DueAt persist qua reboot | Recompute theo wall/server policy; không dùng raw elapsed time | DB/device |
| **TST-46** | Retry-After từ server dài hơn nominal delay | Policy bảo vệ rate limit | Adapter + unit |
| **TST-47** | Jitter được seed/fake | Assert delay trong bound, deterministic trong unit | Unit |
| **TST-48** | OS không cấp worker đúng dueAt | Outbox còn pending; không ghi synced giả | Device/OS |

### 16.4. Concurrency, lifecycle và bảo mật phiên

| Mã | Tình huống | Expected | Tầng |
|---|---|---|---|
| **TST-49** | Account A logout khi HTTP A đang bay | A response không commit sang B | Integration race |
| **TST-50** | B login, worker A lấy auth hiện tại B | Ngăn gửi payload A bằng token B | Auth integration |
| **TST-51** | Same device store data A nhưng user B | B không thấy A notes/queue | UI + DB |
| **TST-52** | Server response A tới sau sessionGeneration đổi | Fencing tại commit, không chỉ lúc request start | Integration |
| **TST-53** | WorkManager/OS task bị cancel | Không swallow cancellation; durable op còn | Worker unit/device |
| **TST-54** | WorkManager constraint offline | Không giả request HTTP đã gửi; operation vẫn READY | Android test |
| **TST-55** | WorkManager enqueued, app kill trước run | Startup/OS retry có đường quét outbox | Android device |
| **TST-56** | DB commit xong, crash trước enqueue | Foreground restart thấy outbox và schedule lại | Integration crash |
| **TST-57** | Unique Work KEEP khi hint mới tới cuối worker | Refresh generation/remaining work không bị kẹt | Android race |
| **TST-58** | Android Doze/App Standby trì hoãn | Không hứa OS start đúng giây | Android device |
| **TST-59** | BGTask expiration ngay khi HTTP đang bay | iOS cancellation/continuation an toàn, không xóa outbox | iOS device |
| **TST-60** | iPhone user force-quit | Không hứa BGTask tự chạy; foreground recovery | iOS device |
| **TST-61** | Background URLSession transfer bị gián đoạn | Không xóa durable source file trước server ACK | iOS integration |
| **TST-62** | Worker retry ngay sau response 401 | Block AUTH_REQUIRED, không retry bằng user khác | Unit |
| **TST-63** | Two workers cùng operation gửi request | Backend idempotency giữ một server note | Server integration |
| **TST-64** | Fake network hold, release response sau logout | Không race/giới thiệu dữ liệu vào UI B | Deterministic concurrency |

### 16.5. UI, adapter integration, QA và phát hành

| Mã | Tình huống | Expected | Tầng |
|---|---|---|---|
| **TST-65** | Note đã save local nhưng chưa online | UI “Đã lưu trên thiết bị”, không “Đã đồng bộ” | UI unit/instrumented |
| **TST-66** | Retry dueAt trong tương lai | UI có trạng thái pending, không spinner vô hạn | UI |
| **TST-67** | HTTP 201 nhưng DB ACK fail | UI chưa đánh SYNCED; có recovery | Integration/UI |
| **TST-68** | Network HTTP 503 và fake clock | Unit deterministic; adapter contract ánh xạ 503 đúng | Contract |
| **TST-69** | URLProtocol trả JSON/schema malformed | iOS adapter reject, không nhận success giả | iOS integration |
| **TST-70** | Room migration trên DB version cũ | Không mất NOTE-042/outbox/owner | Android migration |
| **TST-71** | Core Data/SQLite context reopen | Đọc lại note+outbox đã commit bền | iOS integration |
| **TST-72** | SwiftData/Core Data background context concurrent writes | Isolation/conflict policy hoạt động đúng | iOS integration |
| **TST-73** | Accessibility, TalkBack/VoiceOver | Pending/error/synced state có text accessible | UI/device |
| **TST-74** | Dark mode, rotation, Activity recreation | UI quan sát repository thay vì mất progress | Android UI |
| **TST-75** | SwiftUI navigation/view recreation | Coordinator không nhân update listener và state vẫn nhất quán | iOS UI |
| **TST-76** | Unicode/chuỗi dài trong NOTE-042 | Payload/DB encode đúng, không lỗi JSON | Adapter/DB |
| **TST-77** | API key/token bị log ở fake/real failure | Logs được redact, không leak secret | Security |
| **TST-78** | Unit PASS nhưng device chưa chạy | Ghi DEVICE BLOCKED/NOT_RUN, không nâng claim | QA evidence |
| **TST-79** | Test suite chạy 100 lần/CI parallel | Không phụ thuộc shared clock/DB/singleton global; không flaky | CI |
| **TST-80** | Fixture NOTE-042 hai 503 và 201, A/B switch/crash riêng | Các bất biến đúng theo từng scenario; không cộng dồn độc lập | E2E test plan |

### 16.6. Ưu tiên test theo nguy cơ

Nếu phải chọn nhanh một tập regression trước release:

1. **Giữ dữ liệu offline:** `TST-17..29`, `TST-56`, `TST-67`, `TST-70..71`.
2. **Không cấp nhầm quyền/gửi nhầm dữ liệu:** `TST-04..06`, `TST-31`, `TST-49..52`, `TST-62..64`.
3. **Retry không duplicate:** `TST-03`, `TST-10..11`, `TST-20..22`, `TST-33..39`, `TST-63`.
4. **OS và UI:** `TST-54..61`, `TST-65..75`.

Đánh giá rủi ro theo sản phẩm: ứng dụng có upload video cần thêm file retention/transfer tests; app y tế/tài chính có thể cần audit/quy định nghiêm ngặt hơn. **Không gán PASS cho cả dải mã** nếu thiếu tầng test tương ứng.

### 16.7. Mẫu biên bản test Android

```text
Case: TST-24 / TST-55
Run ID: ANDROID-OUTBOX-042
App build, target SDK, Android API, OEM: [actual]
WorkManager version: [actual]
Database version: [actual]
Account: test-A
Note/op ID: NOTE-042 / op-042
Network state: [observed]

Before:
  note state: [...]
  outbox state: READY/RETRY_DUE/IN_FLIGHT
  claimId, dueAt: [sanitized]

Action:
  device/process termination or network fault at checkpoint: [...]

After reopen:
  note persisted?: [...]
  outbox persisted?: [...]
  server operation effect count: [...]
  worker actual start time: [...] / NOT_OBSERVED
  local sync state: [...]

Result: PASS / FAIL / BLOCKED / N/A
Evidence: instrumented DB snapshot, WorkInfo, API test ledger
Limitations: [OS scheduling, device scope]
```

### 16.8. Mẫu biên bản test iOS

```text
Case: TST-59 / TST-61 / TST-71
Run ID: IOS-OUTBOX-042
iPhone/iOS/app build: [actual]
Store framework: Core Data / SwiftData / SQLite [actual]
Task type: BGAppRefresh / BGProcessing / URLSession transfer
Account: test-A
Note/op ID: NOTE-042 / op-042

Given:
  current DB outbox state: [...]
  test network/fault: [...]

Observe:
  handler actual start: [...] / NOT_OBSERVED
  expiration/cancellation: [...]
  DB commit and file status: [...]
  server ACK/operation effect count: [...]
  foreground recovery outcome: [...]

Expected:
  no false synced, no lost draft, no cross-account write,
  no background scheduling guarantee inferred from fake
Result: PASS / FAIL / BLOCKED / N/A
Evidence: sanitized logs, local DB, backend test records
```

### 16.9. Mẫu biên bản unit cho fake time

```text
Case: TST-03 / TST-37 / TST-38 / TST-39
Run ID: FAKE-RETRY-042
Fixture time t0: 0 ms
Network sequence:
  503 at t=0
  503 at t=500 ms
  201 at t=1500 ms
Backoff policy:
  failure 1 -> +500 ms
  failure 2 -> +1000 ms

Assertions:
  opId stays op-042
  outbox after failure 1: RETRY_DUE at 500
  outbox after failure 2: RETRY_DUE at 1500
  outbox after accepted: SYNCED, serverId stored
  network calls: 3, no extra call before due
Result: PASS / FAIL / BLOCKED / N/A
Limit: simulated clock does not predict OS scheduler time
```

## 17. Bài thực hành: biến luồng đồng bộ thành thứ có thể test

### 17.1. Đề bài

Nhóm phát triển ứng dụng **Nhật ký hiện trường** đang gặp lỗi ngẫu nhiên “báo cáo đã lưu trên thiết bị nhưng chưa lên server”. Tính năng Save/Sync hiện dùng Retrofit/URLSession trực tiếp trong ViewModel, Room/Core Data trong cùng màn hình, `System.currentTimeMillis()/Date()` và một lệnh scheduler. Test cần Internet thật; CI thỉnh thoảng fail sau khi sleep 2 giây.

Hãy refactor dưới các ràng buộc:

- Giữ đúng báo cáo `NOTE-042`, operation `op-042`, account `test-A`.
- Người dùng Save offline lúc **08:00**; Note + Outbox phải bền cùng transaction.
- Mạng khả dụng lại lúc **08:05**; chỉ là **cơ hội sync**.
- Test fake gateway trả **503, 503, 201** theo thứ tự.
- Backoff nominal **500 ms** và **1.000 ms**, chưa có jitter trong fixture.
- Server dùng idempotency key `op-042` với owner để không tạo duplicate.
- Có tài khoản `test-B` để thử logout/login race.
- Phân biệt những nhánh test độc lập, không giả mọi sự cố cùng xảy ra trong một request.

### 17.2. Nhiệm vụ thiết kế

1. Vẽ phụ thuộc trước/sau; chỉ rõ đoạn code nào là domain và đoạn nào thuộc OS/HTTP/DB adapter.
2. Xây interfaces/protocols `NoteUploadGateway`, `OutboxStore`, `WallTimeSource` và `RetryPolicy`.
3. Xây `OperationIdSource`, chỉ sinh một lần khi Save; persist operation ID cùng outbox.
4. Tạo `FakeUploadGateway` trả outcomes theo script; test phải fail nếu hết responses.
5. Tạo `FakeTime` có thể advance và set wall-clock jump.
6. Tạo `FakeOutboxStore` với state transitions; không giả nó chứng minh Room/SQLite durability.
7. Viết `SyncOnePendingNote.runOnce()` không tạo scheduler/HTTP client bên trong.
8. Viết unit test 503 → 503 → 201; assert calls=3, dueAt 500/1500, state SYNCED.
9. Viết DB integration test transaction Save Note + Outbox; inject commit error.
10. Viết server integration test idempotent POST có ACK loss.
11. Viết test account A/B response race bằng controllable fake.
12. Kiểm startup recovery khi DB commit trước nhưng enqueue schedule chưa xảy ra.
13. Kiểm Android WorkManager và iOS BGTask/URLSession theo contract OS, không claim exact ETA.
14. Báo cáo từng tầng PASS/FAIL/BLOCKED và evidence cụ thể.

### 17.3. Đáp án tự đối chiếu cho nhánh thành công sau retry

Giả định **ba lần gửi là ba attempts của cùng một operation**, không phải ba lần người dùng nhấn Save:

| Bước | Fake time từ 08:05 | Network | Local outbox |
|---|---|---|---|
| Lưu offline | **08:00:00** | Không gọi network | Note + op-042 `READY` |
| Có cơ hội sync | **08:05:00.000** | Attempt 1 → 503 | `RETRY_DUE` đến 08:05:00.500 |
| Sau +500 ms | **08:05:00.500** | Attempt 2 → 503 | `RETRY_DUE` đến 08:05:01.500 |
| Sau +1.000 ms | **08:05:01.500** | Attempt 3 → 201 | Local DB `SYNCED` nếu ACK commit thành công |

Phép tính:

\[
\Delta_1=500\ \text{ms},\quad
\Delta_2=1{,}000\ \text{ms},\quad
\Delta_{\mathrm{total}}=500+1{,}000=1{,}500\ \text{ms}.
\]

\[
\text{Nominal elapsed từ attempt 1 đến attempt 3}
=\boxed{1.5\ \text{giây}}.
\]

**Không dùng 08:05:01.500 như cam kết thời gian thực của Android/iOS.** Đó là timeline trong virtual test không có network latency/OS scheduling. Nếu HTTP mỗi lần mất 200 ms thực, dueAt tính từ **thời điểm lỗi được nhận** sẽ khác. Production ghi `nextDueAt` dựa trên current clock sau failure, không giả response trả tức thì.

### 17.4. Nhánh độc lập: server đã commit, ACK mất

```text
08:05:00  Client POST op-042
08:05:00+ Server inserts note and commits idempotency op-042
           Network drops the server ACK
08:05:xx  Client sees timeout; state remains retryable/pending
Later      Client retries POST with same op-042
Server     Returns original accepted receipt (no second note)
Client     Commits local SYNCED under owner/claim checks
```

Tại test này, **không yêu cầu fake gateway trả 503, 503, 201** cùng lúc; đây là một **failure mode khác** và có fixture server response riêng. Kiểm server table có **đúng một** note hoặc effect cho idempotency key `(test-A, op-042)`. **HTTP timeout không chứng minh server rollback**.

### 17.5. Nhánh độc lập: DB lỗi sau HTTP 201

Sau server response Accepted, fake store/real integration DB được tiêm lỗi tại `markDelivered`:

```text
HTTP 201 accepted by server
Local DB commit of SYNCED fails
Expected local:
  op-042 is NOT marked SYNCED
  original note/payload still available
On recovery:
  retry/reconcile op-042 and server receipt idempotently
```

Không xóa local outbox vì server đã success; trạng thái client chỉ được xác nhận khi local transaction/claim hợp lệ commit.

### 17.6. Nhánh độc lập: A logout, B login khi request A đang chờ

```text
T0: authenticated account A, generation 17
T1: upload A op-042 starts
T2: fake network holds response before returning
T3: user logs out A, logs in B, generation 18
T4: fake releases Accepted(server-note-042)
```

**Expected:** không hiện NOTE-042 hoặc SYNCED của A trong UI/cache B. Không dùng token B để gửi/retry operation A. Nếu policy cho lưu kết quả dưới partition A khi session A không active, cần owner+generation fencing và không leak sang B; nếu không, bỏ local commit đã bị invalidated và phục hồi A khi đăng nhập lại.

Test với fake phải tạo **đúng một checkpoint hold/release**, không sleep ngẫu nhiên vài milliseconds và hy vọng account switch xảy ra trước response.

### 17.7. Nhánh độc lập: WorkManager/BGTask không chạy sau khi mạng về

Ở 08:05, mạng có lại nhưng OS không lập tức cấp lượt worker. Expected:

- Local outbox vẫn `READY` hoặc `RETRY_DUE`.
- UI phân biệt “Đã lưu trên thiết bị” với “Đã đồng bộ”.
- Khi user mở app, foreground reconciliation kiểm due/pending và xin sync theo policy.
- Khi OS sau đó cho chạy worker, upload dùng cùng opId.
- Không làm mất note hoặc tự tạo duplicate vì worker tới trễ.

**Không sửa test để assert callback tại 08:05:00.000**. Test unit chỉ xác minh schedule intent/nextDueAt; thiết bị thật đo actual run và báo riêng.

### 17.8. Nhánh độc lập: đồng hồ bị chỉnh lùi

User chỉnh wall clock lùi 7 ngày trong lúc ứng dụng offline:

- UI note createdAt có thể hiển thị thời gian local sai nếu không có chính sách server-adjusted time.
- Timeout cần dùng monotonic measurement, không lấy wall-clock diff âm.
- Retry dueAt đã persisted cần chính sách xử lý clock drift/reboot để tránh bị kẹt một tuần.
- Entitlement/lease hoặc server-side authorization không tự gia hạn bởi user chỉnh giờ.
- Fake clock unit test tạo wall-clock jump, device test xác minh behavior thực nếu sản phẩm nhạy cảm.

### 17.9. Phiếu nghiệm thu cho bài thực hành

```text
EXERCISE: NOTE-042 TESTABILITY REFACTOR
Platform: Android / iOS / shared domain policy
Test level: UNIT / CONTRACT / DB / DEVICE / BACKEND

Given:
  account: test-A
  note: NOTE-042
  operationId: op-042
  initial state: READY
  network: 503, 503, 201
  fake clock: t0=0ms; advance 500ms, 1000ms

Measured:
  request count and all operation IDs: [...]
  nextDueAt after failure #1/#2: [...]
  final local state: [...]
  server effect count if integration: [...]
  result after DB failure: [...]
  owner A/B fencing: [...]
  actual OS worker time if device: [...] / NOT_OBSERVED

Expected:
  no external network in unit
  no real sleep in virtual retry tests
  single server effect and safe recovery
  persistent Note + Outbox
  no cross-account data leak
  OS scheduling not treated as a hard deadline

Result: PASS / FAIL / BLOCKED / N/A
Evidence: [sanitized logs, DB snapshot, test artifacts]
```

## 18. Các lỗi thiết kế testability dễ gặp

| Phản mẫu | Vì sao nguy hiểm | Giải pháp |
|---|---|---|
| Gọi `URLSession.shared`/Retrofit singleton từ ViewModel | Unit test phải dùng mạng thật hoặc monkey patch | Inject gateway qua use case |
| Gọi `Date()`/`System.currentTimeMillis()` ở mọi nơi | Test TTL/retry phụ thuộc ngày giờ CI | Inject wall time, đo duration bằng monotonic |
| Dùng `Thread.sleep`/`Task.sleep` thật trong mọi unit | Chậm, flaky, phụ thuộc scheduler | Virtual time/test clock hoặc injectable sleeper |
| Fake luôn trả HTTP 200 | Bỏ sót 503, 401, malformed body | Scripted fake có exhausted-state failure |
| Mock 10 lớp nội bộ chỉ để assert call order | Test vỡ khi refactor không đổi behavior | Assert domain outcomes/contract |
| Fake network thành công nếu connectivity=true | Connectivity path không chứng minh backend hoạt động | Fake có timeout/TLS/503 độc lập |
| Chỉ test fake DB rồi tuyên bố crash-safe | Fake không có SQL commit/persistence | Real DB transaction/migration/instrumented tests |
| Lưu Note và Outbox bằng hai writes độc lập | Crash window tạo draft mất pending sync | DB transaction hoặc recovery journal |
| Claim queue bằng read-then-write | Hai workers claim một row | Atomic claim/CAS/lease/unique constraints |
| Không kiểm claimId khi nhận HTTP ACK | Worker cũ ghi đè worker mới | Conditional update theo owner/opId/claimId |
| Mỗi retry tạo UUID mới | Backend tạo duplicate records | Persist operation ID một lần |
| HTTP timeout coi server chưa nhận | Có thể server đã commit nhưng ACK mất | Backend idempotency + reconciliation |
| 401 tự retry bằng user B | Rò dữ liệu giữa account | Auth generation/owner fencing |
| Clock `elapsedRealtime()` persisted qua reboot | Base monotonic đổi sau boot | Persist wall deadline kèm drift policy |
| Timezone địa phương dùng làm timestamp server | DST/clock drift làm sai expiry | UTC instant/server authority |
| WorkManager enqueue success coi report SYNCED | Job chưa chạy, server chưa ACK | Outbox state + verified server receipt |
| BGTaskScheduler có earliest date coi cron | iOS không hứa chạy đúng giờ | Best-effort scheduling + foreground catch-up |
| Gọi real HTTP trong unit test CI | Mạng thay đổi, quota, credentials, flakiness | Local fake/server adapter test tách riêng |
| Test fake PASS rồi claim production-ready | Chưa kiểm adapter/DB/OS | Bằng chứng theo tầng và device |
| Đặt DI scope là toàn app cho account cache | User B có thể thấy data A | Account-scoped repository/session fencing |
| Global mutable fake chia sẻ giữa tests | Parallel CI tạo race không liên quan sản phẩm | Mỗi test tự tạo fixture và cleanup |
| Swallow mọi exception thành success | Cancellation/error được che | Typed errors, preserve cancellation |
| Dùng `fallbackToDestructiveMigration()` để sửa lỗi DB test | Mất draft/outbox production | Test migration đúng schema |
| URLSession 500 được coi thành công vì không throw | HTTP 4xx/5xx có response hợp lệ | Kiểm HTTP status và body schema |
| Chụp màn hình UI là bằng chứng server effect | UI local có thể stale | Kiểm backend idempotency ledger |
| In raw token/payload vào test logs | Rò dữ liệu nhạy cảm | Opaque IDs, redaction, retention |

### 18.1. Khi nào không cần tạo abstraction?

Không nên phức tạp hóa một hàm thuần chỉ để dùng mock:

```kotlin
fun canDisplayDraft(isOwner: Boolean, deleted: Boolean): Boolean =
    isOwner && !deleted
```

Hàm này đã deterministic, có thể test trực tiếp. Abstraction được ưu tiên ở các **phụ thuộc gây side effect hoặc không xác định**. Nếu một `Clock` chỉ phục vụ một use case, một interface đơn giản tốt hơn một framework thời gian tự xây hàng nghìn dòng.

### 18.2. Khi nào không được chỉ dùng fake?

Cần ít nhất một adapter integration test khi:

- HTTP wire format, auth headers, TLS, redirect, content-type/error JSON có thể sai.
- Room DAO/SQL transaction/indices/migrations có tác động dữ liệu bền.
- Core Data/SwiftData/SQLite concurrency, context isolation hoặc migration có tác động.
- Android/iOS background lifecycle và permission/constraints quyết định behavior.
- Backend idempotency/authorization thực phải chống hai requests trùng hoặc account khác.

Đó là những hợp đồng **của công nghệ thật** mà fake đơn giản không kiểm được.

## 19. Checklist trước khi đưa một feature vào CI/release

### 19.1. Thiết kế

- [ ] Use case không tự tạo Retrofit/URLSession/Room/Core Data/Clock toàn cục.
- [ ] Ranh giới network gateway có typed outcomes, cancellation và HTTP status mapping rõ.
- [ ] Local repository có API transaction cho Note + Outbox, không lưu hai bước rời rạc.
- [ ] Đồng hồ wall/monotonic/delay được phân biệt theo semantics.
- [ ] Retry policy quyết định delay bằng hàm thuần, không sleep thật.
- [ ] Operation ID sinh **một lần khi Save**, được persisted và gửi qua mọi attempts.
- [ ] Request/DB operations được scope theo account/tenant và session generation.
- [ ] OS scheduler chỉ là adapter; business truth nằm trong durable state.
- [ ] Mọi abstraction có contract đủ rõ để tạo fake **và** test adapter thực.

### 19.2. Test Kotlin/Android

- [ ] `kotlinx.coroutines.test.runTest` dùng test scheduler cho `delay`/coroutine scopes phù hợp.
- [ ] Không tạo `Dispatchers.IO` hoặc `GlobalScope` giấu trong use case khiến test không điều khiển được.
- [ ] Scripted fake HTTP phân biệt 503, 401, 409, 201 và timeout.
- [ ] Test fake clock t=0→500→1500 ms, không gọi real sleep.
- [ ] Unit test retry giữ nguyên `op-042` qua 3 attempts.
- [ ] Test Room DAO/transaction, unique op ID, CAS claim và stale lease.
- [ ] Test migration không mất dữ liệu người dùng.
- [ ] WorkManager test utilities xác minh input, constraints và cancellation đúng version.
- [ ] Device testing kiểm Doze/App Standby/force-stop theo môi trường hỗ trợ.
- [ ] Activity/Compose recreation không xóa outbox hoặc gắn SYNCED giả.

### 19.3. Test Swift/iOS

- [ ] Swift protocols được inject từ composition root, không phụ thuộc URLSession.shared giấu bên trong.
- [ ] Fake network/DB/time có concurrency safety (actor/lock) khi test nhiều tasks.
- [ ] XCTest async tests có timeout/cancellation và cleanup rõ.
- [ ] HTTP adapter kiểm `HTTPURLResponse.statusCode`, không chỉ xử lý thrown transport error.
- [ ] URLProtocol local fixture kiểm URL/headers/body/status/JSON parsing.
- [ ] In-memory fake persistence không bị coi thay real SQLite/Core Data/SwiftData integration.
- [ ] Có test reopen persistent store/migration nếu sản phẩm yêu cầu data durability.
- [ ] BGTaskScheduler/URLSession background được kiểm thiết bị thật khi có.
- [ ] SwiftUI view recreation không làm duplication listener/task, không mất state.
- [ ] Account switch chặn A response commit vào B repository.

### 19.4. Hệ thống và QA

- [ ] Backend có unique idempotency key contract, không tạo duplicate server records.
- [ ] ACK loss và request timeout được test như hai crash/network windows riêng.
- [ ] Fault injection có thể target network, storage, clock và scheduler độc lập.
- [ ] Server auth kiểm owner, không tin header/user ID client tự khai.
- [ ] Không dùng real credentials/PII trong unit fixtures; log đã redact.
- [ ] Các test chạy song song không tranh cùng fake global, DB hoặc clock.
- [ ] Có phân tầng kết quả Unit/Adapter/DB/Device/Backend, không nâng bằng chứng fake.
- [ ] CI timeout và flaky tests được ghi nhận/cách ly có kế hoạch sửa, không bỏ qua vĩnh viễn.
- [ ] Đủ **TST-01..TST-80** có test owner, expected, result/evidence hoặc BLOCKED/N/A rõ ràng.
- [ ] Khi app có nhiều tài khoản/thiết bị, test cả owner transition và process death.

## 20. Câu hỏi tự kiểm tra

1. Vì sao code gọi thẳng Retrofit/URLSession từ UI khó unit test?
2. Dependency inversion khác service locator/global singleton ở điểm nào?
3. Khi nào nên tạo interface/protocol, khi nào một hàm thuần là đủ?
4. Một gateway kết quả domain cần phân biệt `Accepted`, `Retryable`, `Rejected` và `RequiresLogin` vì sao?
5. HTTP 500 có làm `URLSession.data(for:)` throw tự động không?
6. Một fake gateway tốt cần làm gì khi hết scripted responses?
7. Vì sao network path available không bảo đảm backend API reachable?
8. Làm sao mô phỏng “server commit nhưng ACK mất” chính xác hơn HTTP 503?
9. Vì sao `operationId` phải giữ nguyên qua retries?
10. Vì sao server idempotency vẫn cần nếu client đã lock một outbox row?
11. Local draft và outbox cần được lưu trong cùng transaction vì sao?
12. Fake in-memory có chứng minh được SQLite crash durability không?
13. Vì sao hai workers cần atomic claim/lease?
14. `claimId` ngăn lỗi gì khi worker cũ nhận response muộn?
15. Khi database bị full giữa commit, UI nên báo gì?
16. Vì sao test migration quan trọng với ứng dụng offline-first?
17. Wall-clock instant khác monotonic elapsed time ở điểm nào?
18. Có nên lưu `SystemClock.elapsedRealtime()` như dueAt qua reboot không?
19. Test TTL khi user chỉnh wall clock lùi 7 ngày cần kiểm điều gì?
20. Vì sao không dùng `Thread.sleep` trong retry unit tests?
21. `runTest/advanceTimeBy/runCurrent` điều khiển được loại coroutine nào?
22. Nếu domain tự tạo `Dispatchers.IO`, virtual time test có vấn đề gì?
23. Retry delay sau hai lần 503 với policy 500ms nhân đôi là bao nhiêu?
24. Từ t=0 tới lần gửi thứ ba t=1500ms là bao nhiêu giây?
25. Tại sao thời gian 1,5 giây trong fake test không là ETA của WorkManager?
26. Swift actor fake network giải quyết data race nào?
27. `NoteUploadClient` protocol khác với một fake mặc định luôn trả accepted ra sao?
28. URLProtocol integration test iOS có chứng minh background URLSession daemon không?
29. Tại sao cần device test để đánh giá iOS BGTaskScheduler?
30. WorkManager enqueue success có chứng minh note đã SYNCED không?
31. App crash sau local DB commit nhưng trước enqueue sẽ được phục hồi ra sao?
32. Khi A logout/B login giữa request A, nơi nào phải kiểm lại owner?
33. Vì sao chỉ kiểm owner ở request start chưa đủ?
34. Fake store actor unit PASS có thay test Core Data/SQLite transaction không?
35. Khi nào nên dùng spy assertion đếm lời gọi, khi nào ưu tiên state assertion?
36. Contract test giúp phát hiện fake drift như thế nào?
37. Khi backend nhận ba requests cùng op-042, giá trị idempotency nên được scope thế nào?
38. Kết quả một simulator/emulator có bảo đảm tất cả thiết bị OEM giống nhau không?
39. Một test “không thấy OS callback” có nhất thiết là lỗi ứng dụng không?
40. Một release test report cần phân biệt PASS, FAIL, BLOCKED và N/A thế nào?

**Kết luận:** thiết lập testability không phải “mock mọi SDK”, mà là **tách ranh giới mạng, lưu trữ và thời gian thành hợp đồng rõ**. Kotlin/Android và Swift/iOS đều có thể để use case chạy với scripted network, fake persistent-state model và virtual clock, rồi kiểm cùng hợp đồng bằng HTTP adapter, database thật và thiết bị. Với `NOTE-042`, unit test cần chứng minh **503 → 503 → 201**, dueAt **500 → 1500 ms**, operation ID `op-042` không đổi và local state chỉ SYNCED khi ACK commit hợp lệ; integration/device tests xác minh transaction, idempotency, crash recovery và OS scheduling riêng. **Phân biệt bằng chứng từ fake và bằng chứng từ hệ thống thật** là điều kiện để kiểm thử nhanh mà vẫn đáng tin trong ứng dụng mobile offline-first.










