# Fake, stub và mock tại các ranh giới phụ thuộc

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **test double** là gì và phân biệt đúng vai trò của **dummy, stub, fake, spy, mock**; nhận biết sự khác biệt giữa trả dữ liệu giả với xác minh tương tác.
2. Tìm **ranh giới phụ thuộc (dependency boundary/seam)** giữa logic ứng dụng và mạng, cơ sở dữ liệu, đồng hồ, tệp, quyền truy cập, thanh toán, dịch vụ nền hoặc hệ điều hành.
3. Thiết kế interface/protocol **theo nhu cầu của use case**, dùng dependency injection để thay adapter production bằng test double mà không đưa cờ `if (testing)` vào logic sản phẩm.
4. Viết **stub có phản hồi cố định** cho nhánh 200/401/403/409/503 và phân biệt stub phản hồi một lời gọi với fake giữ trạng thái nghiệp vụ.
5. Xây **in-memory fake repository** có luật tối thiểu về ID, tenant, revision, thứ tự ghi và idempotency; biết rõ fake không chứng minh được hành vi giao dịch SQL thật.
6. Sử dụng **spy/recording fake** để kiểm các side effects quan trọng như “gọi đúng một lần”, “không gửi dữ liệu khi offline”, “retry dùng lại operation ID”.
7. Sử dụng **mock** có kỳ vọng tương tác ở những hợp đồng thật sự yêu cầu số lần gọi/thứ tự/arguments, nhưng tránh mock mọi bước nội bộ khiến test dễ vỡ khi refactor.
8. Viết các ví dụ Kotlin/JUnit/coroutines và Swift/XCTest với callback/async-await, actors hoặc isolation phù hợp.
9. Tách **logic time/retry** qua clock và scheduler giả để kiểm deadline, backoff, cancellation, timeout, callback đến muộn mà không `sleep` tùy ý.
10. Phân biệt **fake HTTP client**, **MockWebServer/HTTP test server**, **URLProtocol interception** và bài kiểm thử contract thực giữa client–server.
11. Thiết lập strategy kiểm thử Room/SQLite, Core Data/SwiftData, Keychain/Keystore, WorkManager/BGTaskScheduler, permission, StoreKit/Play Billing mà không cho double che mất lỗi native.
12. Thiết kế mock/fake cho ứng dụng **offline-first**, đặc biệt operation ID, outbox bền, response mất sau server commit, conflict revision, đổi tài khoản và retry.
13. Phát hiện **mock drift, over-specification, interaction-order coupling, unrealistic stubs, accidental production call** và false confidence từ test chỉ xác minh mock.
14. Đặt tiêu chí nghiệm thu có **unit, component/integration, contract và E2E** rõ: unit chứng minh quyết định logic; integration chứng minh adapter production tuân hợp đồng; E2E chứng minh toàn luồng trên Android/iOS.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, chúng ta thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Bài thuộc chương **Kiểm thử logic và dữ liệu**; trọng tâm là **tách phụ thuộc khó kiểm soát khỏi nghiệp vụ** để có các bài test nhanh, xác định, nhưng **không đánh đồng giả lập với xác minh tích hợp thật**.

**Nguyên tắc:** *Thay một phụ thuộc bằng test double để kiểm thử quyết định của hệ thống dưới những phản hồi được điều khiển; sau đó kiểm chính adapter production tại ranh giới bằng những test thích hợp.* Fake/stub/mock hữu ích khi có **hợp đồng rõ**, không phải để làm mọi assertion chuyển xanh bằng cách viết response theo mong muốn.

## 1. Tình huống xuyên suốt: gửi biên bản kiểm tra khi mất mạng

Ứng dụng **FieldInspection Mobile** chạy Android (Kotlin, Room, WorkManager) và iOS (SwiftUI, Core Data/SwiftData theo target). Một nhân viên có quyền được phân công một biên bản cần xác nhận **SUBMITTED**. Khi không có mạng, ứng dụng cập nhật màn hình thành **PENDING_SYNC**, lưu một operation vào local outbox; khi có mạng, tác vụ đồng bộ gửi operation tới backend. Backend kiểm quyền/tenant và revision, có thể nhận, báo trùng đã áp dụng, báo conflict hoặc lỗi tạm.

### 1.1. Dữ kiện dùng cho ví dụ

| Thuộc tính | Giá trị giả định | Lý do cần trong test |
| --- | --- | --- |
| Tenant hợp lệ | `TENANT-NORTH` | Phân biệt dữ liệu theo tổ chức. |
| User được phép | `INSPECTOR-A` | Có quyền với biên bản thuộc TENANT-NORTH. |
| User không được phép | `INSPECTOR-B` thuộc `TENANT-SOUTH` | Kiểm không trộn dữ liệu tenant. |
| Biên bản | `INSP-204`, status `DRAFT`, revision **7** | Trạng thái khởi đầu của use case. |
| Operation | `OP-SUBMIT-204-1` | ID phải **ổn định giữa các lần retry**. |
| Đồng hồ kiểm thử | `2026-12-10T09:00:00Z` | Test repeatable, không phụ thuộc ngày chạy. |
| Network giai đoạn 1 | OFFLINE | Logic không thực hiện HTTP. |
| Backend giai đoạn 2 | ONLINE, chấp nhận operation | Trả canonical status SUBMITTED, revision **8**. |
| Cơ chế xử lý lại | Request đầu có thể đã commit nhưng response bị mất | Kiểm idempotency và outbox recovery. |

Tất cả ID, tenant và timestamps ở đây là **dữ liệu tổng hợp của ví dụ**, không phải tài khoản thực hay chuẩn API. Trong E2E với backend dùng chung, mỗi test cần namespace theo run/worker/case thay vì dùng các ID trên làm primary key cố định.

### 1.2. Ba điều cần chứng minh bằng ba loại test khác nhau

1. **Unit/domain:** khi người dùng nhấn Submit ở trạng thái hợp lệ, ứng dụng **stage một operation có ID cố định** trong local outbox; khi server trả kết quả, logic chuyển trạng thái đúng.
2. **Adapter/integration:** thao tác stage ở **Room/SQLite/Core Data/SwiftData thật** phải atomic; adapter HTTP phải mã hóa request, xử lý mã lỗi và parse response đúng; service backend phải enforce authorization/idempotency.
3. **E2E/device:** với mạng bị ngắt, app vẫn hiển thị pending; sau khi nối mạng, trạng thái được đồng bộ, callback không ghi nhầm tài khoản và app sống qua process recreation theo contract.

Nếu chỉ mock `localStore.stage()` trả thành công, ta **không chứng minh** hai bản ghi local được commit trong một transaction. Nếu chỉ mock `remote.submit()` trả revision 8, ta **không chứng minh** JSON của Retrofit/URLSession hay backend idempotency hoạt động.

### 1.3. Sơ đồ đường đi và vị trí test double

~~~mermaid
flowchart TD
    UI["Android / iOS UI"] --> UC["SubmitInspection use case"]
    UC --> LOC["LocalInspectionPort"]
    UC --> ID["OperationIdProvider + Clock"]
    LOC --> ROOM["Room / Core Data / SwiftData adapter"]
    UI --> SYNC["SyncPending use case"]
    SYNC --> QUEUE["OutboxPort"]
    SYNC --> GATE["SubmissionGateway"]
    QUEUE --> DB["Production local DB adapter"]
    GATE --> HTTP["Retrofit / URLSession adapter"]
    HTTP --> API["Backend API + auth"]
    TEST["Unit tests"] -. "Fake" .-> LOC
    TEST -. "Stub/spy/mock" .-> GATE
    TEST -. "Fake deterministic" .-> ID
    INTEG["Integration/contract tests"] -. "Real adapters" .-> ROOM
    INTEG -. "Controlled test server" .-> HTTP
~~~

Ở unit test, **thay adapter tại các ports**; ở integration, dùng adapter thật với database/file/test HTTP server được kiểm soát; ở E2E, chọn môi trường sandbox, thiết bị và tài khoản có thể dọn dữ liệu.

## 2. Từ điển test double: dummy, stub, fake, spy, mock

Các tên đôi khi được thư viện hoặc nhóm phát triển dùng khác nhau. Cách phân loại bên dưới theo **vai trò thực sự trong test** giúp tránh tranh luận từ ngữ.

| Loại | Hành vi chính | Câu hỏi test trả lời | Ví dụ |
| --- | --- | --- | --- |
| **Dummy** | Chỉ được truyền vào cho đủ tham số, không dùng trong kịch bản. | “Phụ thuộc này không liên quan đến case.” | Null/no-op object cho cổng analytics không được gọi. |
| **Stub** | Trả giá trị/exception đã lập trình, thường không mô phỏng state thật. | “Nếu API trả 409 thì use case xử lý ra sao?” | `SubmissionGateway` luôn trả `Conflict(8)`. |
| **Fake** | Có implementation hoạt động nhưng đơn giản hơn production. | “Luồng logic hoạt động với state tối giản ra sao?” | In-memory repository giữ jobs/outbox, có idempotency. |
| **Spy** | Ghi lại **những tương tác đã xảy ra** để test kiểm sau đó; có thể bọc real/fake/stub. | “Đã gửi bao nhiêu lần và với operation ID nào?” | Recording gateway lưu `calls`. |
| **Mock** | Được cấu hình **kỳ vọng tương tác** (arguments/count/order) và xác minh kỳ vọng. | “Contract yêu cầu gọi notification đúng một lần?” | MockK/`coVerify(exactly=1)`, hoặc mock thủ công. |

**Ví dụ thực tế:** một class `RecordingGateway` vừa trả response đã định vừa lưu danh sách calls là **stub + spy**; nếu test đưa các kỳ vọng số lần gọi và xác minh, nó đảm nhiệm **vai trò mock**. Tên class không tự quyết định loại double.

### 2.1. Phân biệt state verification và behavior verification

**State-based test** tập trung vào kết quả quan sát được:

~~~text
Given DRAFT rev 7
When user submits offline
Then local state becomes PENDING_SYNC
And outbox contains one operation with stable ID
~~~

**Interaction/behavior-based test** tập trung vào lời gọi:

~~~text
Given a pending operation
When sync runs online
Then remote.submit(operationId="OP-SUBMIT-204-1") is called once
And no remote call is made when no operation is pending
~~~

Hai loại không loại trừ nhau. Nhưng nếu hợp đồng chỉ yêu cầu “sau đồng bộ biên bản đúng trạng thái”, test không nên buộc use case gọi `repository.get()` **hai lần đúng thứ tự** chỉ vì implementation hiện tại làm vậy.

### 2.2. Stubbing không phải mocking dù cùng một library

Trong MockK, Mockito hoặc framework tương tự, dòng cấu hình `when(...).thenReturn(...)` / `coEvery {...} returns ...` là **stubbing hành vi phản hồi**. Phần `verify(...)/coVerify(...)` là **xác minh tương tác**. Một đối tượng do thư viện sinh ra có thể được dùng chỉ để stub. Vì thế khi review, hãy hỏi **test đang kiểm state hay lời gọi, và tại sao**.

### 2.3. Một dummy có thể phải fail nếu bị dùng

Thay vì dummy im lặng nuốt mọi lời gọi, với dependency “không bao giờ được sử dụng trong test này” có thể tạo **fail-on-use fake**:

~~~kotlin
interface Analytics {
    fun track(event: String)
}

class UnexpectedAnalytics : Analytics {
    override fun track(event: String): Nothing =
        error("Analytics must not be called in this test")
}
~~~

Đây là cách phát hiện test vô tình tạo side effect không thuộc mục tiêu. Tuy nhiên analytics có thể được phép ở nhiều use cases; chỉ dùng fail-on-use khi **đó là điều kiện của kịch bản**.

## 3. Ranh giới phụ thuộc: chọn chỗ thay, không mock mọi thứ

### 3.1. Ranh giới phù hợp

| Ranh giới | Production adapter | Double cho unit/domain | Test bổ sung bắt buộc |
| --- | --- | --- | --- |
| REST/GraphQL/gRPC | Retrofit, Ktor, URLSession, SDK client | Stub/fake gateway với typed results | Contract/API, serialization, auth, retries |
| Local database | Room/SQLite, Core Data, SwiftData | In-memory fake repository | DAO transaction, FK, migration, WAL/file persistence |
| Clock/time | Wall-clock/monotonic APIs | Fixed/advanceable clock | Time-zone/reboot/time-source tests |
| Retry/scheduling | Coroutines dispatcher, WorkManager, BGTaskScheduler | Virtual scheduler/fake worker queue | OS lifecycle/background restrictions |
| Identity/session | Credential store, auth SDK | Fake current session | Token expiration, logout, server authorization |
| Permissions | Android permission APIs, iOS authorization prompt | Stub permission state | Device permission prompts, denial/limited modes |
| Files/media | Camera, picker, ContentResolver, FileManager | In-memory or temp file adapter | URI grants, format/size, memory, OS policies |
| Notifications | NotificationManager, APNs/FCM adapters | Spy notification port | Real delivery/authorization, device behavior |
| Payments | Play Billing, StoreKit | Fake purchase coordinator | Store sandbox, server verification, refund/restore |
| Connectivity | Reachability/network callbacks | Fake online/offline signal | Real disconnect, captive portal, timeouts |

Mỗi double phải có **phạm vi đúng**. Một `FakePermissionChecker(alwaysGranted=true)` không chứng minh người dùng đã cấp quyền hoặc hệ điều hành không hiện dialog. Một `FakeBilling(purchased=true)` không chứng minh giao dịch hợp lệ, backend đã xác minh hay được store hoàn tiền.

### 3.2. Ranh giới nên thuộc về người gọi

Interface nên dùng từ ngữ nghiệp vụ:

~~~text
SubmissionGateway.submit(PendingSubmission) -> SubmitOutcome
LocalSubmissionStore.stageAtomically(Operation) -> StageOutcome
AccountSession.currentAccount() -> Account?
Clock.now() -> Instant
~~~

Thay vì để domain phụ thuộc trực tiếp vào `Retrofit.Response<ResponseBody>`, `Cursor`, `URLSessionTask` hoặc `BillingResult`, adapter chuyển chúng thành **typed domain outcomes**. Như vậy unit test không cần giả lập đầy đủ framework.

### 3.3. Không tạo interface chỉ vì “mọi class phải mock được”

Nếu hàm là pure function:

~~~kotlin
fun canSubmit(status: String, hasPermission: Boolean): Boolean =
    status == "DRAFT" && hasPermission
~~~

hãy test trực tiếp bảng đầu vào/đầu ra. Mocking `canSubmit()` chỉ lặp lại logic mà test phải kiểm, biến test thành tautology. Ưu tiên **test hành vi thuần với giá trị thật**, chỉ tạo seam ở I/O, clock, OS hoặc nondeterministic boundaries.

### 3.4. Đưa dependency vào bằng constructor

~~~kotlin
class InspectionService(
    private val local: LocalInspectionPort,
    private val remote: SubmissionGateway,
    private val clock: ClockPort
)
~~~

DI có thể dùng thủ công, Hilt/Koin hoặc container riêng, nhưng nguyên tắc không đổi: **production graph dùng adapters thật, test graph dùng doubles**. Không viết trong production:

~~~kotlin
// PHẢN MẪU
val result = if (BuildConfig.DEBUG || isRunningTest()) {
    "SUBMITTED" // Bỏ qua network và server rule.
} else {
    api.submit(...)
}
~~~

`DEBUG` không đồng nghĩa test, còn `isRunningTest` trong domain vừa tạo hành vi khác production vừa có nguy cơ bị bật sai khi release.

## 4. Hợp đồng trước khi tạo double

### 4.1. Viết contract thay vì nghĩ ngay về mocking framework

Với chức năng Submit:

| Port | Precondition | Success | Failure cần model |
| --- | --- | --- | --- |
| Local stage | Đúng tenant, DRAFT rev 7, op ID duy nhất | Ghi local PENDING_SYNC và outbox **atomically** | Không tồn tại, trạng thái sai, tenant mismatch |
| Remote submit | Operation ID/expected revision hợp lệ | Accepted(rev 8) hoặc AlreadyApplied(rev 8) | Conflict(rev 8), Unauthorized, TemporarilyUnavailable |
| Outbox query/ack | Pending op đang tồn tại | ACK/remove đúng op, apply canonical state | Partial write, stale operation, DB closed |
| Clock | Trusted test time set | Trả instant cố định/tiến thời gian có kiểm soát | Reboot/wall-clock drift ngoài scope unit |
| Session | User A đang đăng nhập | Trả đúng scope tài khoản/tenant | Logout/account switch, expired session |

Nếu contract nói **retry cùng operation ID**, spy có lý do để xác minh ID không đổi. Nếu contract không nói gateway được gọi trước logger hay sau logger, test không có lý do bắt buộc call order đó.

### 4.2. Phân biệt lỗi domain với lỗi transport

~~~text
HTTP 200 -> Accepted(revision=8)
HTTP 200 + already-applied semantic -> AlreadyApplied(revision=8)
HTTP 409 -> Conflict(currentRevision=8)
HTTP 401 -> Unauthorized / requires re-auth
HTTP 403 -> Forbidden / tenant or role denied
HTTP 503 or timeout -> TemporarilyUnavailable
Malformed response -> ProtocolError (not success)
~~~

Đây là **mapping minh họa của API ứng dụng**, không phải quy tắc rằng mọi server đều trả 200 cho duplicate hoặc 409 cho conflict. Contract phải được xác nhận bằng **test server/contract test**. Một stub không nên luôn trả success rồi chỉ test một nhánh lạc quan.

### 4.3. Sơ đồ chọn double dựa trên điều cần quan sát

~~~mermaid
flowchart TD
    A["Đang kiểm điều gì?"] --> B{"Pure deterministic logic?"}
    B -->|Có| P["Call real pure function, no double"]
    B -->|Không| C{"Need response/error branch only?"}
    C -->|Có| S["Stub"]
    C -->|Không| D{"Need mutable state/repository semantics?"}
    D -->|Có| F["Fake + separate DB integration test"]
    D -->|Không| E{"Need observable external interaction?"}
    E -->|Có| M["Spy / mock with business contract"]
    E -->|Không| I["Use real local object or revisit seam"]
    S --> V["Validate adapter contract separately"]
    F --> V
    M --> V
~~~

## 5. Quy tắc về độ trung thực và phạm vi của double

### 5.1. Không biến fake thành backend thứ hai

Một fake repository có thể dùng `MutableMap` để kiểm state và một số luật revision, nhưng không nên cố tự tái hiện toàn bộ:

- SQLite transaction isolation/WAL/foreign keys.
- Android `ContentResolver` URI grants.
- iOS Data Protection/Keychain/access groups.
- Mạng có chunking, TLS, proxy, packet loss.
- StoreKit/Google Play Billing lifecycle và quyền từ store.
- Scheduling của WorkManager/BGTaskScheduler khi app bị OS dừng.

Fake càng giống sản phẩm thật về mọi chi tiết càng tốn bảo trì và dễ **lệch contract**. Chỉ mô phỏng những luật cần cho test, sau đó xác minh adapter thật ở các tầng phù hợp.

### 5.2. Tính xác định quan trọng hơn “giống mạng thật” trong unit

Với unit test:

~~~text
test planned responses:
  1. TemporarilyUnavailable
  2. Accepted(revision=8)

expected:
  after first call outbox still PENDING
  retry uses same operationId
  after second call outbox ACKED and revision 8
~~~

Không dùng timer thật, random HTTP delay hay “có thể trả 200/503 bất kỳ” trong unit. Những nhiễu network và device nên được đưa vào **integration/fault-injection tests có kiểm soát**, để failure tái hiện được.

### 5.3. Test doubles cần được reset per-test

Nếu một RecordingGateway dùng singleton chứa danh sách `calls`, test sau có thể thấy calls từ test trước. Mỗi test nên có:

- **Fake store mới** hoặc reset rõ, không dùng static mutable map.
- Stub plan mới, retry script bắt đầu từ bước 1.
- Recording spy mới, calls rỗng.
- Fake clock mới với UTC instant cố định.
- Test account/tenant riêng.
- Cleanup pending coroutine/Task và cancel callbacks trước teardown.

**Một test chỉ pass khi chạy sau test khác là dấu hiệu fixture/double không độc lập**, không phải bằng chứng phải sắp xếp thứ tự suite.

## 6. Kotlin: thiết kế use case và các port có thể thay thế

### 6.1. Định nghĩa kiểu dữ liệu của nghiệp vụ

Đoạn mã dưới đây thiết kế để đặt trong source set nghiệp vụ Kotlin của một ứng dụng Android. Các ví dụ sau tái sử dụng các kiểu này; kết quả từ server là **contract tự thiết kế của FieldInspection**, không phải API chuẩn Android.

~~~kotlin
import java.time.Instant

enum class InspectionState {
    DRAFT, PENDING_SYNC, SUBMITTED, CONFLICT
}

data class InspectionRecord(
    val id: String,
    val tenantId: String,
    val revision: Long,
    val state: InspectionState
)

data class SubmitOperation(
    val operationId: String,
    val inspectionId: String,
    val tenantId: String,
    val expectedRevision: Long,
    val createdAt: Instant
)

enum class StageOutcome {
    STAGED, NOT_FOUND, TENANT_MISMATCH,
    INVALID_STATE, STALE_REVISION
}

sealed interface RemoteOutcome {
    data class Accepted(val newRevision: Long) : RemoteOutcome
    data class AlreadyApplied(val newRevision: Long) : RemoteOutcome
    data class Conflict(val serverRevision: Long) : RemoteOutcome
    data object Unauthorized : RemoteOutcome
    data object Forbidden : RemoteOutcome
    data object TemporarilyUnavailable : RemoteOutcome
}

enum class SyncOutcome {
    NO_WORK, SYNCED, CONFLICT,
    AUTH_REQUIRED, FORBIDDEN, RETRY_LATER
}
~~~

Ở đây operation là **ý định nghiệp vụ**: nó giữ ID, tenant và revision của bản local lúc người dùng thao tác. Nó không chứa JSON request/HTTP headers/SQLite cursor; các adapter production chịu trách nhiệm chuyển đổi.

### 6.2. Định nghĩa ports nhỏ

~~~kotlin
interface LocalSubmissionPort {
    // Contract production: local status and outbox insert
    // must be atomic in one local DB transaction.
    suspend fun stageAtomically(op: SubmitOperation): StageOutcome
    suspend fun firstPending(): SubmitOperation?
    suspend fun acknowledge(
        operationId: String,
        canonicalRevision: Long
    )
    suspend fun recordConflict(
        operationId: String,
        serverRevision: Long
    )
}

interface SubmissionGateway {
    suspend fun submit(op: SubmitOperation): RemoteOutcome
}

fun interface OperationIdProvider {
    fun newId(): String
}

fun interface ClockPort {
    fun now(): Instant
}
~~~

Ưu điểm của interfaces **thuộc tầng use case**:

- Android adapter có thể dùng Room + Retrofit.
- iOS có thể thực hiện cùng logic bằng Swift protocols tương đương, không cần ép class Android dùng trong Swift.
- Unit test chỉ thay `LocalSubmissionPort`/`SubmissionGateway`/`ClockPort`/`OperationIdProvider`.
- Domain không phải biết OS đang foreground hay WorkManager được hệ điều hành đánh thức lúc nào.

### 6.3. StageSubmission: tạo operation một lần

~~~kotlin
class StageSubmission(
    private val local: LocalSubmissionPort,
    private val ids: OperationIdProvider,
    private val clock: ClockPort
) {
    suspend fun execute(
        inspectionId: String,
        tenantId: String,
        expectedRevision: Long
    ): StageOutcome {
        require(inspectionId.isNotBlank())
        require(tenantId.isNotBlank())
        require(expectedRevision >= 0)

        val operation = SubmitOperation(
            operationId = ids.newId(),
            inspectionId = inspectionId,
            tenantId = tenantId,
            expectedRevision = expectedRevision,
            createdAt = clock.now()
        )

        // Production implementation must persist both changes
        // atomically. No HTTP is called in this use case.
        return local.stageAtomically(operation)
    }
}
~~~

Giữ operation ID sau `stageAtomically` **ở local outbox**. Khi đồng bộ retry, **không gọi `ids.newId()` lần nữa** cho chính thao tác này. Nếu người dùng nhấn Submit nhiều lần, adapter/domain có thể từ chối trạng thái `PENDING_SYNC`; test phải phân biệt *double-tap* và *network retry*.

### 6.4. SyncOneSubmission: xử lý các kết quả đã được định kiểu

~~~kotlin
class SyncOneSubmission(
    private val local: LocalSubmissionPort,
    private val remote: SubmissionGateway
) {
    suspend fun execute(): SyncOutcome {
        val op = local.firstPending()
            ?: return SyncOutcome.NO_WORK

        return when (val result = remote.submit(op)) {
            is RemoteOutcome.Accepted -> {
                local.acknowledge(op.operationId, result.newRevision)
                SyncOutcome.SYNCED
            }
            is RemoteOutcome.AlreadyApplied -> {
                local.acknowledge(op.operationId, result.newRevision)
                SyncOutcome.SYNCED
            }
            is RemoteOutcome.Conflict -> {
                local.recordConflict(
                    op.operationId, result.serverRevision
                )
                SyncOutcome.CONFLICT
            }
            RemoteOutcome.Unauthorized ->
                SyncOutcome.AUTH_REQUIRED
            RemoteOutcome.Forbidden ->
                SyncOutcome.FORBIDDEN
            RemoteOutcome.TemporarilyUnavailable ->
                SyncOutcome.RETRY_LATER
        }
    }
}
~~~

Trong contract này, `Unauthorized`, `Forbidden` và `TemporarilyUnavailable` **không tự xóa operation**, còn `Conflict` phải được đưa sang trạng thái cần xử lý thay vì retry vô hạn. Scheduler/worker phải **ngừng tự động retry** ở `AUTH_REQUIRED/FORBIDDEN` cho đến khi session/quyền thay đổi, không coi đó là 503 tạm thời. **Không chuyển CancellationException thành RETRY_LATER vô điều kiện**; nếu coroutine bị cancel bởi lifecycle/WorkManager, cần tôn trọng cancellation để không tiếp tục ghi DB sau khi test/app scope đã đóng.

### 6.5. Điều gì vẫn phải được kiểm ở adapter thật?

Code Kotlin không chứng minh:

- Room `@Transaction` bao quanh update record và insert outbox.
- Retrofit serialize đúng operation ID và expected revision.
- Backend từ chối `TENANT-SOUTH` không có quyền.
- Một request trùng được backend xử lý idempotent sau commit.
- Retry worker có được OS chạy khi app bị dừng và có mạng trở lại hay không.

Những kết luận này cần test **DAO/HTTP contract/server/device** riêng; giả lập đúng một `RemoteOutcome.Accepted(8)` không làm network thật đáng tin hơn.

## 7. Kotlin: Fake repository có trạng thái và luật tối thiểu

### 7.1. Một fake có ích hơn MutableMap trả dữ liệu tùy ý

Fake dưới đây giữ một biên bản và một outbox, kiểm các invariant cần cho bài học: **đúng tenant, revision, trạng thái DRAFT, operation ID không bị sử dụng lại với nội dung khác**. Đây là mô hình *tuần tự cho unit test*, không phải Room database thread-safe.

~~~kotlin
class FakeLocalSubmissionPort(
    initial: InspectionRecord
) : LocalSubmissionPort {
    private var record = initial
    private val pending = linkedMapOf<String, SubmitOperation>()

    fun inspection(): InspectionRecord = record
    fun pendingOperations(): List<SubmitOperation> =
        pending.values.toList()

    override suspend fun stageAtomically(
        op: SubmitOperation
    ): StageOutcome {
        if (op.inspectionId != record.id) {
            return StageOutcome.NOT_FOUND
        }
        if (op.tenantId != record.tenantId) {
            return StageOutcome.TENANT_MISMATCH
        }
        if (record.state != InspectionState.DRAFT) {
            return StageOutcome.INVALID_STATE
        }
        if (op.expectedRevision != record.revision) {
            return StageOutcome.STALE_REVISION
        }
        if (op.operationId in pending) {
            return StageOutcome.INVALID_STATE
        }

        // Fake applies both mutations in this one synchronous step.
        record = record.copy(state = InspectionState.PENDING_SYNC)
        pending[op.operationId] = op
        return StageOutcome.STAGED
    }

    override suspend fun firstPending(): SubmitOperation? =
        pending.values.firstOrNull()

    override suspend fun acknowledge(
        operationId: String,
        canonicalRevision: Long
    ) {
        val op = pending[operationId]
            ?: error("Cannot ACK unknown operation")
        require(canonicalRevision > op.expectedRevision)
        record = record.copy(
            revision = canonicalRevision,
            state = InspectionState.SUBMITTED
        )
        pending.remove(operationId)
    }

    override suspend fun recordConflict(
        operationId: String,
        serverRevision: Long
    ) {
        require(operationId in pending)
        require(serverRevision >= 0)
        pending.remove(operationId)
        record = record.copy(
            revision = serverRevision,
            state = InspectionState.CONFLICT
        )
    }
}
~~~

**Giới hạn giả định:** Một fake chỉ giữ **một inspection** và một luồng tuần tự, nên chưa hỗ trợ multi-entity transactions, isolation, many-to-many relationships, schema migration hay process death. `canonicalRevision > expectedRevision` là contract minh họa cho thao tác SUBMIT tạo revision mới. Một API thật có thể dùng ETag hoặc quy tắc version khác; hãy để adapter tests xác nhận.

### 7.2. Unit test Kotlin cho staging offline

~~~kotlin
import java.time.Instant
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class StageSubmissionTests {
    @Test
    fun offlineSubmitStagesExactlyOneOperation() = runTest {
        val local = FakeLocalSubmissionPort(
            InspectionRecord(
                id = "INSP-204",
                tenantId = "TENANT-NORTH",
                revision = 7L,
                state = InspectionState.DRAFT
            )
        )
        val useCase = StageSubmission(
            local = local,
            ids = OperationIdProvider { "OP-SUBMIT-204-1" },
            clock = ClockPort {
                Instant.parse("2026-12-10T09:00:00Z")
            }
        )

        val outcome = useCase.execute(
            "INSP-204", "TENANT-NORTH", expectedRevision = 7L
        )

        assertEquals(StageOutcome.STAGED, outcome)
        assertEquals(
            InspectionState.PENDING_SYNC,
            local.inspection().state
        )
        val ops = local.pendingOperations()
        assertEquals(1, ops.size)
        assertEquals("OP-SUBMIT-204-1", ops.single().operationId)
        assertEquals(7L, ops.single().expectedRevision)
    }
}
~~~

**Điểm đáng lưu ý:** test này không dùng `SubmissionGateway` nên **không tạo network double vô ích**. Nó kiểm state cuối của use case staging, **không buộc số lần repository đọc nội bộ**. Nếu implementation stage được refactor nhưng contract trạng thái giữ nguyên, test vẫn nên pass.

### 7.3. Negative path: tenant và revision

~~~kotlin
// Pseudocode assertions for independent fixtures, not sequential
// reuse of a mutated FakeLocalSubmissionPort:
//
// Given record tenant NORTH and user operation tenant SOUTH:
//   stageAtomically(...) => TENANT_MISMATCH
//   record remains DRAFT, pending count = 0
//
// Given record rev 7 and operation expected rev 6:
//   stageAtomically(...) => STALE_REVISION
//   record remains DRAFT, pending count = 0
//
// Given record CANCELLED:
//   stageAtomically(...) => INVALID_STATE
//   no operation is queued
~~~

**Cảnh báo bảo mật:** fake kiểm `tenantId` bằng chuỗi từ operation nhưng không biết **account đã xác thực**. Trên backend thật, tenant và quyền phải được suy ra/kiểm từ session, không tin giá trị user gửi trong payload. Cần test API authorization thật với user B.

## 8. Stub, spy và mock: điều khiển response và xác minh tương tác

### 8.1. Stub tối giản

Khi chỉ cần nhánh lỗi/success:

~~~kotlin
class StubSubmissionGateway(
    private val response: RemoteOutcome
) : SubmissionGateway {
    override suspend fun submit(
        op: SubmitOperation
    ): RemoteOutcome = response
}
~~~

Ví dụ test:

~~~text
Given one pending operation in fake store
And StubSubmissionGateway(TemporarilyUnavailable)
When SyncOneSubmission.execute()
Then result is RETRY_LATER
And pending operation still exists
~~~

Stub này không lưu calls, nên **không thể chứng minh** “submit được gọi đúng một lần”; nếu đó là yêu cầu, dùng recording spy hoặc mock.

### 8.2. Spy có danh sách calls và response script

~~~kotlin
class RecordingSubmissionGateway(
    planned: List<RemoteOutcome>
) : SubmissionGateway {
    private val responses = ArrayDeque(planned)
    val calls = mutableListOf<SubmitOperation>()

    override suspend fun submit(op: SubmitOperation): RemoteOutcome {
        calls += op
        check(responses.isNotEmpty()) {
            "Unexpected extra gateway call"
        }
        return responses.removeFirst()
    }
}
~~~

Recording gateway vừa **stub response theo kịch bản**, vừa **spy lời gọi**. Dùng `List<RemoteOutcome>` làm plan giúp test deterministic; nếu code gọi HTTP thừa ngoài plan, test fail rõ. Với concurrency thật, `mutableListOf` không thread-safe; dùng actor/Mutex/thread-safe recorder hoặc test scheduler tuần tự theo nhu cầu.

### 8.3. Test Kotlin: retry giữ operation ID

~~~kotlin
import java.time.Instant
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class SyncOneSubmissionTests {
    @Test
    fun retryKeepsSameIdAfterTemporaryError() = runTest {
        val local = FakeLocalSubmissionPort(
            InspectionRecord(
                "INSP-204", "TENANT-NORTH", 7,
                InspectionState.DRAFT
            )
        )
        local.stageAtomically(
            SubmitOperation(
                "OP-SUBMIT-204-1",
                "INSP-204",
                "TENANT-NORTH",
                expectedRevision = 7,
                createdAt = Instant.parse(
                    "2026-12-10T09:00:00Z"
                )
            )
        )
        val gateway = RecordingSubmissionGateway(
            listOf(
                RemoteOutcome.TemporarilyUnavailable,
                RemoteOutcome.Accepted(newRevision = 8)
            )
        )
        val useCase = SyncOneSubmission(local, gateway)

        assertEquals(SyncOutcome.RETRY_LATER, useCase.execute())
        assertEquals(1, local.pendingOperations().size)
        assertEquals(SyncOutcome.SYNCED, useCase.execute())

        assertEquals(2, gateway.calls.size)
        assertEquals(
            listOf("OP-SUBMIT-204-1", "OP-SUBMIT-204-1"),
            gateway.calls.map { it.operationId }
        )
        assertEquals(0, local.pendingOperations().size)
        assertEquals(InspectionState.SUBMITTED, local.inspection().state)
        assertEquals(8L, local.inspection().revision)
    }
}
~~~

Đây là **behavior + state verification** có cơ sở: ID giữ nguyên vì backend xử lý idempotency. Không assert rằng internal method `firstPending()` phải được gọi đúng hai lần nếu contract không yêu cầu. Nếu muốn test **response mất sau backend COMMIT**, fake trên chưa đủ: nó chỉ báo `TemporarilyUnavailable`; cần test adapter/test server phát sinh **commit rồi mất ACK** (mục 10 và 20).

### 8.4. Mock theo kỳ vọng tương tác với MockK

Trong dự án có dependency **MockK** được cấu hình cho JUnit/coroutines:

~~~kotlin
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.mockk
import kotlinx.coroutines.test.runTest

class SubmissionInteractionTests {
    @Test
    fun sendsOnlyOnePendingOperation() = runTest {
        val remote = mockk<SubmissionGateway>()
        val op = SubmitOperation(
            "OP-SUBMIT-204-1", "INSP-204", "TENANT-NORTH",
            7, Instant.parse("2026-12-10T09:00:00Z")
        )
        coEvery {
            remote.submit(match { it.operationId == op.operationId })
        } returns RemoteOutcome.Accepted(8)

        val local = FakeLocalSubmissionPort(
            InspectionRecord(
                "INSP-204", "TENANT-NORTH", 7,
                InspectionState.DRAFT
            )
        )
        local.stageAtomically(op)

        val result = SyncOneSubmission(local, remote).execute()

        assertEquals(SyncOutcome.SYNCED, result)
        coVerify(exactly = 1) {
            remote.submit(match {
                it.operationId == "OP-SUBMIT-204-1" &&
                it.tenantId == "TENANT-NORTH" &&
                it.expectedRevision == 7L
            })
        }
    }
}
~~~

**Ghi chú biên dịch:** snippet giả định cùng source file/test scope đã import `java.time.Instant`, `org.junit.Test` và `org.junit.Assert.assertEquals` như các ví dụ trước; thư viện MockK cần có trong test dependencies đúng phiên bản Android/Kotlin. JUnit4 test nằm trong một test class; không dùng mock framework để tạo một `RemoteOutcome.Accepted` rồi kết luận Retrofit/Store SDK hoạt động.

### 8.5. Khi nào cần assert gọi đúng một lần?

Có những side effects mà số lần gọi là **contract**:

- Chỉ một operation ID được gửi cho một event có retry hợp lệ.
- Không gửi request khi permission chưa được cấp hoặc user không có quyền.
- Không phát hai thông báo thanh toán hoặc gửi hai yêu cầu tạo giao dịch do double-tap.
- Không lưu secret vào logger/analytics.
- Không gọi adapter của account A sau khi đã chuyển sang B.

Ngược lại số lần gọi `cache.read()`, `map()`, `render()` thường chỉ là **implementation detail**. Chỉ mock khi khác biệt đó làm thay đổi một hợp đồng quan sát được (chi phí, quyền riêng tư, side effect, concurrency).

### 8.6. Verify thứ tự khi thứ tự có ý nghĩa nghiệp vụ

Ví dụ cần bảo đảm **persist operation trước khi phát lịch chạy worker**:

~~~text
Required causal order:
  local transaction COMMIT
  THEN scheduler is notified to attempt sync

Unnecessary strict order:
  log.debug()
  THEN metrics.increment()
  THEN local.get()
  THEN mapper.toDto()
~~~

Tốt nhất đặt hợp đồng atomic tại adapter và test integration. Chỉ dùng ordered mock verification tại ranh giới **nếu thứ tự tác dụng phụ là bất biến sản phẩm**, không cứng hóa từng bước nội bộ.

### 8.7. Không cho mock “trả theo argument bất kỳ” che lỗi

Một stub quá dễ:

~~~text
for any request -> HTTP 200 / Accepted(8)
~~~

có thể che request gửi nhầm `tenantId`, revision hoặc operation ID. Với use case nhạy cảm, stub/spy nên **kiểm argument cần thiết**, và negative test phải có nhánh unauthorized/conflict. Không cần snapshot toàn bộ object JSON có timestamps không liên quan; giữ những fields bảo vệ invariant.

## 9. Đồng hồ, retry, bất đồng bộ và cancellation bằng test scheduler

### 9.1. Vì sao không dùng Thread.sleep trong unit test?

Nếu retry worker đợi 2 giây trước request thứ hai, test dùng `Thread.sleep(2000)` sẽ chậm, dễ flaky trên CI và không chắc coroutine đã chạy đúng. Thay vào đó tách:

- **Clock**: nguồn `Instant` dùng tính deadline/thời điểm tạo operation.
- **Delay/Scheduler**: phương thức đợi/đặt lịch thực thi lại.
- **Network gateway**: phản hồi đã định, không trộn việc chờ vào xử lý JSON.

**Thời gian tường (wall-clock) và thời gian trôi monotonic không đồng nghĩa.** Unit có thể giả thời gian; khi kiểm scheduling thực của OS phải dùng integration/device test.

### 9.2. Port cho delay thay vì gọi trực tiếp một global

~~~kotlin
import kotlinx.coroutines.delay

fun interface DelayPort {
    suspend fun waitMillis(ms: Long)
}

class CoroutineDelay : DelayPort {
    override suspend fun waitMillis(ms: Long) {
        require(ms >= 0)
        delay(ms)
    }
}

class RecordingDelay : DelayPort {
    val waits = mutableListOf<Long>()

    override suspend fun waitMillis(ms: Long) {
        require(ms >= 0)
        waits += ms // No real wait: unit test controls branch.
    }
}
~~~

Nếu nhiệm vụ là kiểm **backoff policy**, `RecordingDelay` đủ để chứng minh use case yêu cầu `1_000, 2_000, 4_000 ms` theo công thức. Nếu cần kiểm timing/cancellation thật của coroutine, dùng `runTest` và `TestCoroutineScheduler`.

### 9.3. Virtual-time test cho coroutine

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.advanceTimeBy
import org.junit.Assert.assertEquals
import org.junit.Test

class VirtualTimeTests {
    @Test
    fun delayedActionIsDrivenByTestScheduler() = runTest {
        val events = mutableListOf<String>()

        backgroundScope.launch {
            events += "started"
            delay(2_000)
            events += "resumed"
        }

        testScheduler.runCurrent()
        assertEquals(listOf("started"), events)

        advanceTimeBy(2_000)
        testScheduler.runCurrent()
        assertEquals(listOf("started", "resumed"), events)
    }
}
~~~

Ví dụ dùng **kotlinx-coroutines-test** tương thích với phiên bản Kotlin/coroutines của dự án. Trong cùng test, nếu production code dùng dispatcher hardcoded `Dispatchers.IO`, `advanceTimeBy` **không điều khiển** các coroutine đó; cần inject dispatcher hoặc scheduler. Không để task vô hạn chạy mà không cancel, vì test có thể treo ngay cả khi fake network trả thành công.

### 9.4. Cancellation là một nhánh quan trọng

Trong coroutine:

~~~kotlin
import kotlinx.coroutines.CancellationException
import java.io.IOException

suspend fun submitWithTransportMapping(
    api: suspend () -> RemoteOutcome
): RemoteOutcome {
    return try {
        api()
    } catch (cancelled: CancellationException) {
        throw cancelled // Do not turn cancellation into retry.
    } catch (io: IOException) {
        RemoteOutcome.TemporarilyUnavailable
    }
}
~~~

**Không** viết `catch (Exception) { return Accepted(8) }`; nó che exception parse/protocol/authorization và có thể biến lỗi hệ thống thành success. Một số lỗi có thể retry, một số phải fail hoặc đăng nhập lại. Test double nên mô phỏng **đúng loại**.

### 9.5. Test callback tới muộn sau logout

Kịch bản:

~~~text
09:00:00 Account A submits INSP-204, network request begins.
09:00:01 User logs out A and logs into B.
09:00:02 Old response for A arrives.

Expected:
  A response must not update B screen or repository scope.
  A-owned operation can be reconciled only inside A scope
  according to the app's account lifecycle policy.
~~~

Để kiểm, fake gateway có thể dùng `CompletableDeferred` (Kotlin) hoặc `CheckedContinuation`/actor (Swift) để giữ response tới khi test chủ động nhả. Test kiểm **generation/account/tenant của request** trước khi app cập nhật UI. Việc chỉ trả `Accepted` ngay lập tức sẽ không bao phủ race này.

### 9.6. Không lạm dụng mock trên hot Flow/StateFlow

Nếu ViewModel subscribe `StateFlow<List<Inspection>>`, fake repository nên cung cấp một **MutableStateFlow có thể điều khiển** với state khởi đầu xác định. Test thu collection trong `backgroundScope` hoặc turbine-style helper phù hợp, đẩy các trạng thái đã định, rồi cancel subscription. Không mock từng lần `collect()`; nó là implementation detail và dễ gây deadlock vì hot stream không tự kết thúc.

Kiểm thêm:

- Initial emission có đến đúng không?
- Out-of-order updates có bị stale revision ghi đè không?
- Collector bị cancel khi ViewModel/scene giải phóng không?
- Account switch có tách stream A/B không?
- Không có leak coroutine giữa tests.

## 10. Ranh giới HTTP: stub gateway khác MockWebServer và contract test

### 10.1. Ba tầng network test có mục tiêu khác nhau

| Tầng | Cách làm | Kiểm được | Không kiểm được |
| --- | --- | --- | --- |
| **Unit use case** | `StubSubmissionGateway` trả typed `RemoteOutcome` | Quyết định khi 200/409/503, offline retry, ACK | URL, JSON, headers, TLS, backend thật |
| **HTTP adapter integration** | Retrofit/OkHttp + `MockWebServer` hoặc Ktor test engine | Request method/path/headers/body, serializer, mapping status/error | Database/auth business rule thật của server |
| **API contract/backend test** | Sandbox API + seeded test account/data | Auth, tenant, idempotency, revision, API schema | OS network/lifecycle trên mọi thiết bị |

**`MockWebServer` là một HTTP server kiểm thử trong quá trình test**, không phải `mockk<SubmissionGateway>()`. Nó cho adapter thực gửi HTTP request tới một endpoint đã kiểm soát, vì thế phát hiện lỗi serialization/path mà stub typed result không phát hiện.

### 10.2. Kotlin: MockWebServer kiểm request thật của adapter

Giả sử adapter Retrofit trả `RemoteOutcome` từ một API riêng của ứng dụng. Đây là **skeleton kiểm hợp đồng HTTP**, không triển khai đầy đủ Retrofit interface trong đoạn:

~~~kotlin
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.HttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.Instant
import java.util.concurrent.TimeUnit

// This factory is the real serialization component used by
// the application's HTTP adapter, not a mocked interface.
class SubmissionRequestFactory(private val baseUrl: HttpUrl) {
    fun build(op: SubmitOperation): Request {
        val json = JSONObject()
            .put("operationId", op.operationId)
            .put("tenantId", op.tenantId)
            .put("expectedRevision", op.expectedRevision)
            .toString()
        val url = baseUrl.newBuilder()
            .addPathSegment("v1")
            .addPathSegment("inspections")
            .addPathSegment(op.inspectionId)
            .addPathSegment("actions")
            .build()
        return Request.Builder()
            .url(url)
            .post(json.toRequestBody(
                "application/json".toMediaType()
            ))
            .build()
    }
}

class SubmissionHttpRequestTests {
    @Test
    fun usesActualRequestFactoryAndSendsExpectedFields() {
        val server = MockWebServer()
        server.start()
        try {
            server.enqueue(
                MockResponse().setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody("""{"status":"accepted","revision":8}""")
            )
            val operation = SubmitOperation(
                "OP-SUBMIT-204-1", "INSP-204", "TENANT-NORTH",
                7L, Instant.parse("2026-12-10T09:00:00Z")
            )
            val request = SubmissionRequestFactory(
                server.url("/")
            ).build(operation)
            val client = OkHttpClient.Builder()
                .callTimeout(2, TimeUnit.SECONDS)
                .build()
            client.newCall(request).execute().use { response ->
                assertEquals(200, response.code)
            }
            val received = server.takeRequest(2, TimeUnit.SECONDS)
                ?: error("Expected HTTP request was not sent")
            assertEquals("POST", received.method)
            assertEquals(
                "/v1/inspections/INSP-204/actions",
                received.path
            )
            val body = JSONObject(received.body.readUtf8())
            assertEquals(
                "OP-SUBMIT-204-1",
                body.getString("operationId")
            )
            assertEquals("TENANT-NORTH", body.getString("tenantId"))
            assertEquals(7L, body.getLong("expectedRevision"))
        } finally {
            server.shutdown()
        }
    }
}
~~~

**Phạm vi:** đoạn test tạo request bằng **`SubmissionRequestFactory` thật**, đưa qua OkHttp tới MockWebServer và xác minh bytes/path bên nhận, không mock gateway. Nó chưa kiểm **response decoder** thành `RemoteOutcome.Accepted(8)`; cần thêm test cho adapter mapping 200/409/401/403/503 và malformed JSON. `org.json.JSONObject` cần JSON implementation dùng được trong test runtime (ví dụ Android instrumentation hoặc dependency org.json cho JVM test); OkHttp/MockWebServer APIs phải dùng phiên bản tương thích với build. Request authentication header được thêm bởi adapter/interceptor production và phải được kiểm bằng test riêng với test token synthetic.

### 10.3. Cần kiểm đủ lỗi transport và định dạng

Test HTTP adapter nên bao gồm:

| Response/event | Adapter cần trả/xử lý |
| --- | --- |
| `200` + JSON hợp lệ | Accepted canonical revision. |
| `200` + JSON thiếu revision | Protocol/decoding failure, **không** tự Accepted(0). |
| `409` + canonical revision | Conflict, giữ outbox theo resolution policy. |
| `401` | Session/auth required, không retry vô hạn không đổi token. |
| `403` | Forbidden/tenant denial, không fallback sang account khác. |
| `429` | Retry với backoff/Retry-After theo contract. |
| `500/503` | Temporary unavailability có giới hạn retry. |
| Network timeout | Unknown whether server committed; giữ ID để retry idempotently. |
| TLS/certificate failure | Không tắt xác thực TLS để test pass. |
| Response body quá lớn/khác Content-Type | Fail parse/size policy, không OOM. |

Test adapter cũng cần kiểm **không log raw Authorization headers, tokens hoặc PII** khi xảy ra lỗi.

### 10.4. Thử “server commit rồi mất ACK” bằng đúng loại test

Một scripted fake có thể giả:

~~~text
Call 1 -> TemporarilyUnavailable
Call 2 -> AlreadyApplied(revision=8)
~~~

nhưng **chưa chứng minh backend đã commit ở call 1**. Test contract/E2E cần một server test:

~~~text
Request #1 opId=OP-SUBMIT-204-1:
  backend transactional insert of operationId
  update inspection revision 7 -> 8
  deliberately drop HTTP response

Request #2 SAME opId:
  backend finds already-processed operation
  returns canonical rev 8, no second side effect
~~~

Không tạo operation ID mới khi HTTP client retry. Nếu backend chỉ dùng duplicate body detection không có unique operation ID, rất dễ tạo side effect lần hai sau lost ACK.

### 10.5. Đừng mock những gì cần kiểm bằng contract

Nếu client và server dùng chung một interface DTO trong test, cả hai có thể **cùng hiểu sai một schema** rồi tests đều xanh. Nên có contract test độc lập đọc API specification (OpenAPI/Proto nếu dùng), verify server response thực, version fields và backward compatibility. Một mocked `SubmissionGateway` không phát hiện server đã đổi `revision` thành `versionNo`.

## 11. Ranh giới database: Fake repository không chứng minh transaction

### 11.1. Ba mức test dữ liệu

| Mức | Cách setup | Test phù hợp |
| --- | --- | --- |
| Pure unit | `FakeLocalSubmissionPort` và in-memory maps | Stage/ACK/conflict state machine, lựa chọn op ID |
| DAO/repository integration | Room in-memory SQLite hoặc SwiftData/Core Data in-memory | Queries, constraints, transactions, mappings |
| Persistent/instrumentation | File DB có schema/version, process recreation | Migration, WAL/SHM, reopen, data corruption/recovery |

Đừng thay `RoomDatabase` bằng một fake map rồi tuyên bố transaction đã atomic. Ngược lại, không cần mở database thật cho mỗi test một hàm kiểm trạng thái đơn giản.

### 11.2. Android Room: điều kiện bắt buộc của atomic stage

Production adapter phải bảo đảm hai thao tác trong **một transaction**:

~~~kotlin
import androidx.room.Transaction

// Illustrative repository-layer method: actual DAO and entities
// must be defined and injected in the application's DB module.
class RoomLocalSubmissionAdapter(
    private val database: AppDatabase,
    private val dao: InspectionDao,
    private val outboxDao: OutboxDao
) {
    suspend fun stageAtomically(op: SubmitOperation): StageOutcome {
        return database.withTransaction {
            val row = dao.getById(op.inspectionId)
                ?: return@withTransaction StageOutcome.NOT_FOUND
            if (row.tenantId != op.tenantId) {
                return@withTransaction StageOutcome.TENANT_MISMATCH
            }
            if (row.state != "DRAFT") {
                return@withTransaction StageOutcome.INVALID_STATE
            }
            if (row.revision != op.expectedRevision) {
                return@withTransaction StageOutcome.STALE_REVISION
            }
            dao.markPending(op.inspectionId)
            outboxDao.insert(op.toEntity())
            StageOutcome.STAGED
        }
    }
}
~~~

**Đây là skeleton phụ thuộc các lớp `AppDatabase/InspectionDao/OutboxDao/toEntity` do dự án tự định nghĩa**; `withTransaction` là extension của Room KTX và cần import `androidx.room.withTransaction` trong file thật. Test DAO/integration phải ép `outboxDao.insert()` thất bại (unique/FK/IO failure mô phỏng hợp lệ) rồi kiểm **cả trạng thái inspection và outbox rollback**.

### 11.3. Thử migration và process death

Room in-memory thường không chứng minh:

- Schema v3→v4 vẫn giữ dữ liệu cũ.
- Tệp SQLite được reopen sau khi process chết.
- WAL/SHM/temp files được xử lý.
- Mã hóa/backup policy áp dụng đúng.

Đối với các ca này, dùng **file-backed test DB + migration snapshot** trong test directory riêng, đóng connection và cleanup sau test. Ngăn test workers dùng cùng file path. Với iOS, dùng persistent store và model version phù hợp thay vì chỉ in-memory store.

### 11.4. Fake repository dễ che lỗi về query và uniqueness

Một map `jobs[id] = value` mặc định thay bản ghi cùng key, trong khi database production có thể **reject duplicate insert**. Fake phải có contract rõ: upsert hay insert unique? Nếu use case dựa trên lỗi unique index để chống trùng, phải có **DB integration test**. Tương tự một fake nhận tenant ID do client tự khai không chứng minh SQL query có filter/auth check đúng.

### 11.5. Local outbox và tác vụ nền có hai ranh giới khác nhau

Port `OutboxPort` có thể được fake ở unit; **WorkManager** trên Android và **BGTaskScheduler** trên iOS phải được kiểm ở tầng platform thích hợp. Một fake scheduler có thể giúp xác minh “request schedule đã được gửi một lần”, nhưng không chứng minh OS thực thi worker sau force-stop/force-quit hay khi pin yếu.

## 12. Android: permissions, background work, notifications và SDK boundaries

### 12.1. Permission checker và permission request không phải một hành động

Một abstraction tối thiểu:

~~~kotlin
enum class PermissionState {
    GRANTED, DENIED, SHOULD_EXPLAIN, UNKNOWN
}

interface PhotoPermissionPort {
    suspend fun currentState(): PermissionState
    suspend fun requestFromUser(): PermissionState
}
~~~

Trong unit test, stub `DENIED` để kiểm UI có hướng chọn file khác. Nhưng Android Photo Picker hoặc runtime permission prompt **không được chứng minh** chỉ bằng việc fake trả `GRANTED`. Với thiết bị thật, cần kiểm OS policy theo API level, quyền một phần và lifecycle callbacks.

### 12.2. Không gọi trực tiếp launcher/SDK trong domain test

Ví dụ khi user cần chọn ảnh, UI adapter sử dụng Android Activity Result APIs/Photo Picker theo version và trả một `SelectedPhotoResult` cho use case. Domain chỉ biết:

~~~text
PhotoSelectionResult:
  Selected(safeReference)
  Cancelled
  Unavailable
  PermissionDenied
~~~

Unit test có thể stub từng result. Integration/device test cần xác minh URI grants, MIME, file size và khả năng mở lại khi quyền tạm hết. Một URI string “trông đúng” trong fake không đồng nghĩa ContentResolver sẽ đọc được.

### 12.3. WorkManager: spy schedule, kiểm Worker thật riêng

~~~kotlin
interface SyncScheduler {
    fun requestSync(operationId: String)
}

class RecordingSyncScheduler : SyncScheduler {
    val requestedIds = mutableListOf<String>()

    override fun requestSync(operationId: String) {
        requestedIds += operationId
    }
}
~~~

Use case stage có thể gọi scheduler **sau khi local transaction hoàn tất**. Spy xác minh một yêu cầu schedule đối với operation ID đúng, nhưng:

- WorkManager có thể hợp nhất các works, retry hoặc defer theo OS.
- App có thể bị force-stopped hoặc thiếu constraints.
- Worker cần đọc outbox bền và không dựa vào một argument non-durable.
- Scheduler phải được test bằng **WorkManager testing APIs/driver** ở tầng integration phù hợp.

Không dùng `verify(exactly=1){ scheduler.requestSync(...) }` để tuyên bố hệ thống đã đồng bộ thành công với backend.

### 12.4. Notifications, haptics, camera và vị trí

Các side effects nên đi qua ports nếu là input/output của use case:

- Notification: spy thông báo được yêu cầu, test integration OS/channel/permission riêng.
- Haptic: stub/spy để unit không phát rung thật; UI/device test xác minh accessibility setting.
- Camera: fake một ảnh synthetic để kiểm pipeline; device test camera permission/capture/cancel.
- Location: fake một vị trí/timestamp có độ chính xác đã định, test permission và sensor availability thực.
- Biometric: fake kết quả domain `Authenticated/Cancelled/Unavailable`; Keychain/Keystore/LocalAuthentication/BiometricPrompt vẫn cần platform tests.

**Chỉ tạo abstraction khi use case cần quan sát hay điều khiển phụ thuộc đó.** Không dựng một mock cho từng class SDK chỉ để có nhiều `verify()`.

### 12.5. Khi dùng Compose và ViewModel

Ở Jetpack Compose, UI có thể nhận state từ `StateFlow` của ViewModel. Unit ViewModel test có thể dùng **fake repository emit Flow**, fake dispatcher và controllable clock. Compose UI tests nên kiểm semantics, accessibility, hành vi click/input; đừng mock internal recompositions hoặc số lần một composable được gọi. **Recomposition count** không nên là tiêu chí correctness của một form thông thường.

## 13. Swift/XCTest: protocol, actor fake, stub và recording spy

### 13.1. Giao thức Swift theo nhu cầu nghiệp vụ

Swift không cần dùng MockK hay Mockito để kiểm behavior; protocol và actor có thể làm test double nhỏ, kiểm được trong XCTest. Ví dụ sau tự chứa kiểu dữ liệu và interface riêng, tương đương **ý tưởng** ở Kotlin nhưng không cố dùng chung runtime.

~~~swift
import Foundation

struct Submission: Sendable, Equatable {
    let operationID: String
    let inspectionID: String
    let tenantID: String
    let expectedRevision: Int
}

enum SubmissionReply: Sendable, Equatable {
    case accepted(revision: Int)
    case alreadyApplied(revision: Int)
    case conflict(revision: Int)
    case unauthorized
    case forbidden
    case temporarilyUnavailable
}

protocol SubmissionTransport: Sendable {
    func send(_ op: Submission) async throws -> SubmissionReply
}

protocol PendingSubmissionStore: Sendable {
    func firstPending() async -> Submission?
    func acknowledge(id: String, revision: Int) async
    func recordConflict(id: String, revision: Int) async
}

enum FlushResult: Sendable, Equatable {
    case noWork
    case synced
    case conflict
    case needsAuthentication
    case forbidden
    case retryLater
}
~~~

Use case chỉ biết `SubmissionReply`, không biết `URLSession.DataTaskPublisher`, `NSError` của transport hay implementation Core Data. Điều này giữ cho test tập trung vào **quyết định nghiệp vụ**, đồng thời cho phép adapter iOS sử dụng URLSession thật và store thật trong các integration tests khác.

### 13.2. Swift use case async

~~~swift
struct FlushOneSubmission: Sendable {
    let store: any PendingSubmissionStore
    let remote: any SubmissionTransport

    func run() async throws -> FlushResult {
        guard let op = await store.firstPending() else {
            return .noWork
        }

        let response = try await remote.send(op)
        switch response {
        case .accepted(let revision),
             .alreadyApplied(let revision):
            await store.acknowledge(
                id: op.operationID,
                revision: revision
            )
            return .synced
        case .conflict(let revision):
            await store.recordConflict(
                id: op.operationID,
                revision: revision
            )
            return .conflict
        case .unauthorized:
            return .needsAuthentication
        case .forbidden:
            return .forbidden
        case .temporarilyUnavailable:
            return .retryLater
        }
    }
}
~~~

`async throws` cho phép transport báo lỗi thực sự không được ánh xạ, đồng thời Swift task cancellation có thể lan tới caller. Trong production cần định nghĩa **lỗi nào retry, lỗi nào fail protocol**, và không biến mọi `Error` thành “đã thành công”.

### 13.3. Actor fake store và scripted spy gateway

~~~swift
actor FakePendingStore: PendingSubmissionStore {
    private var pending: Submission?
    private var revision: Int
    private var conflicted = false

    init(operation: Submission, startingRevision: Int) {
        pending = operation
        revision = startingRevision
    }

    func firstPending() async -> Submission? {
        pending
    }

    func acknowledge(id: String, revision: Int) async {
        guard pending?.operationID == id else { return }
        self.revision = revision
        pending = nil
    }

    func recordConflict(id: String, revision: Int) async {
        guard pending?.operationID == id else { return }
        self.revision = revision
        conflicted = true
        pending = nil
    }

    func pendingCount() -> Int {
        pending == nil ? 0 : 1
    }

    func currentRevision() -> Int {
        revision
    }
}

actor ScriptedTransport: SubmissionTransport {
    private var responses: [SubmissionReply]
    private var calls: [Submission] = []

    init(_ responses: [SubmissionReply]) {
        self.responses = responses
    }

    func send(_ op: Submission) async throws -> SubmissionReply {
        calls.append(op)
        guard !responses.isEmpty else {
            throw TestTransportError.unexpectedCall
        }
        return responses.removeFirst()
    }

    func recordedCalls() -> [Submission] {
        calls
    }
}

enum TestTransportError: Error {
    case unexpectedCall
}
~~~

Các actors giúp serialize truy cập **state của chính fake** trong test concurrent; chúng không mô phỏng transaction SQL, network cancel semantics hay backend authorization. `guard ... else { return }` trong fake là một lựa chọn đơn giản để tránh crash test, nhưng production contract có thể đòi báo lỗi khi ACK operation không tồn tại. Hãy bảo đảm fake không **âm thầm chấp nhận lỗi mà real adapter sẽ từ chối**.

### 13.4. XCTest async: state và interaction

~~~swift
import XCTest
import Foundation

final class SubmissionDoublesTests: XCTestCase {
    func testRetryUsesSameOperationID() async throws {
        let op = Submission(
            operationID: "OP-SUBMIT-204-1",
            inspectionID: "INSP-204",
            tenantID: "TENANT-NORTH",
            expectedRevision: 7
        )
        let store = FakePendingStore(
            operation: op, startingRevision: 7
        )
        let gateway = ScriptedTransport([
            .temporarilyUnavailable,
            .accepted(revision: 8)
        ])
        let sut = FlushOneSubmission(
            store: store,
            remote: gateway
        )

        let first = try await sut.run()
        XCTAssertEqual(first, .retryLater)
        let afterFirst = await store.pendingCount()
        XCTAssertEqual(afterFirst, 1)

        let second = try await sut.run()
        XCTAssertEqual(second, .synced)
        let afterSecond = await store.pendingCount()
        let revision = await store.currentRevision()
        XCTAssertEqual(afterSecond, 0)
        XCTAssertEqual(revision, 8)

        let calls = await gateway.recordedCalls()
        XCTAssertEqual(calls.count, 2)
        XCTAssertEqual(
            calls.map(\.operationID),
            ["OP-SUBMIT-204-1", "OP-SUBMIT-204-1"]
        )
    }
}
~~~

**Lưu ý XCTest:** các giá trị `async/await` được lấy **trước** khi truyền vào `XCTAssertEqual`, tránh cố gọi `await` ngay bên trong một assertion autoclosure không hỗ trợ concurrency. Nếu test chạy Swift strict concurrency mới, cấu hình target/actor isolation của `XCTestCase` theo SDK dự án; không mặc định đặt toàn bộ test class dưới `@MainActor` rồi che actor hops.

### 13.5. Swift spy dùng để kiểm không ghi nhận lời gọi khi không có operation

Một test khác có thể tạo `FakePendingStore` ban đầu rỗng (cần overload init phù hợp), dùng ScriptedTransport với plan trống và kỳ vọng `.noWork`. `recordedCalls().count==0` là một assertion đúng vì **không có work thì tuyệt đối không phát HTTP**. Không cần mock từng lời gọi `firstPending()`.

## 14. iOS: URLSession, Core Data/SwiftData và SDK hệ thống

### 14.1. URLProtocol là interception tại lớp HTTP, không phải fake nghiệp vụ

Khi kiểm một `URLSessionSubmissionTransport` production, ta muốn biết JSON, status codes, headers và decoding được xử lý đúng. Một `URLProtocol` subclass có thể intercept URL requests trong **URLSession được cấu hình dành riêng cho test**.

Luồng:

~~~text
XCTest
  -> URLSession(configuration: custom URLSessionConfiguration)
  -> protocolClasses = [TestURLProtocol.self]
  -> production URLSession adapter
  -> TestURLProtocol delivers planned URLResponse + Data
  -> adapter decodes to SubmissionReply
~~~

### 14.2. Khung URLProtocol stub với URLSession riêng

~~~swift
import Foundation

final class TestURLProtocol: URLProtocol {
    static var responseProvider:
        ((URLRequest) throws -> (HTTPURLResponse, Data))?

    override class func canInit(
        with request: URLRequest
    ) -> Bool {
        request.url?.host == "api.test.invalid"
    }

    override class func canonicalRequest(
        for request: URLRequest
    ) -> URLRequest {
        request
    }

    override func startLoading() {
        guard let provider = Self.responseProvider else {
            client?.urlProtocol(
                self,
                didFailWithError: URLError(.badServerResponse)
            )
            return
        }
        do {
            let (response, data) = try provider(request)
            client?.urlProtocol(self, didReceive: response,
                                cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: data)
            client?.urlProtocolDidFinishLoading(self)
        } catch {
            client?.urlProtocol(self, didFailWithError: error)
        }
    }

    override func stopLoading() {}
}

func makeTestSession() -> URLSession {
    let configuration = URLSessionConfiguration.ephemeral
    configuration.protocolClasses = [TestURLProtocol.self]
    return URLSession(configuration: configuration)
}
~~~

**Giới hạn lớn của ví dụ:** `static responseProvider` là mutable global test state, **không an toàn cho tests song song** và có thể bị sót giữa tests. Đây là khung minh họa API, không nên dùng nguyên dạng cho parallel test suite; hãy tạo registry/request ID có synchronization, test suite tuần tự cho phần interceptor, hoặc một local HTTP test server với state theo namespace. Teardown phải reset provider, invalidate session và cancel tasks. `stopLoading()` thực tế cũng cần cancellation logic nếu mock dùng task/timer bất đồng bộ.

### 14.3. URLSessionAdapter cần được test độc lập

Một test HTTP iOS nên kiểm:

- Method/path/body và authorization header được tạo đúng.
- 200 có revision hợp lệ → `.accepted(8)`.
- 409 → `.conflict(8)`; 401 → `.unauthorized`.
- 503/network timeout → `.temporarilyUnavailable` hoặc typed retry policy.
- JSON malformed → **decode error**, không mặc định success.
- Dữ liệu lỗi quá lớn không bị ghi toàn bộ vào logs.
- Cancellation của `URLSessionTask` được truyền qua async use case đúng.

Một `ScriptedTransport` trả `.accepted(8)` không chứng minh những điều trên.

### 14.4. Core Data và SwiftData: fake để test logic, persistent store để test dữ liệu

SwiftData (ở OS hỗ trợ) có `ModelContainer` memory-only; Core Data có `NSInMemoryStoreType`. Dùng khi test repository adapter thật với:

- Unique constraint và query/relationship.
- Save/rollback phù hợp.
- Actor/context confinement.
- Thứ tự visibility giữa contexts.

Với **migration, persistent file recovery, model version và process recreation**, dùng file-backed snapshot/store trong test container, không kết luận từ in-memory fake. Trước/ sau test tạo mới/đóng `ModelContainer/NSPersistentContainer`, xóa **chỉ test-owned files** và đảm bảo background context/task không ghi lại sau teardown.

### 14.5. Keychain, camera, permissions, notifications và background tasks

| API iOS | Double unit phù hợp | Cần kiểm thật riêng |
| --- | --- | --- |
| LocalAuthentication / biometric | Stub success/cancel/unavailable | OS prompt, policy, user presence |
| Keychain | Fake credential vault, never store real token in test log | Access group, Data Protection, persistence |
| Camera/Photos | Stub picker result, synthetic asset | Permissions, limited photo access, metadata |
| APNs/local notifications | Recording notification dispatcher | Authorization, delivery, extension behavior |
| BGTaskScheduler | Fake scheduled-work port | OS can defer/skip, app state constraints |
| Universal Links/URL handling | Stub parsed route | Real associated domains, multi-scene routing |
| StoreKit | Fake purchase outcome for UI/domain | StoreKit Testing/sandbox, transaction verification |

Đặc biệt **“giao dịch đã mua” trong fake không phải chứng cứ StoreKit server**, “đã cấp quyền biometric” trong fake không chứng minh Keychain access policies, và một fake background scheduler không bảo đảm iOS chạy tác vụ khi người dùng force-quit.

### 14.6. AsyncStream/Combine và lifecycle

Khi app nhận stream cập nhật bằng `AsyncStream` hoặc Combine, test double nên có:

- Stream có giá trị khởi đầu đã biết.
- Hàm gửi sự kiện có thể điều khiển từ test.
- Cơ chế kết thúc/cancel đúng để test không treo.
- Account/scene binding để event A không cập nhật scene B.
- Test observable state thay vì số lần SwiftUI `body` được tính lại.

Không tạo một `AsyncStream` không bao giờ kết thúc rồi dùng `for await` trong test mà không có cancellation/timeout; test sẽ kẹt dù UI thực tế đúng.

## 15. Race, cancellation, nhiều account và các test dễ đánh lừa

### 15.1. Out-of-order response không chỉ là delay ngẫu nhiên

Giả sử hai request được gửi cùng tài khoản:

~~~text
T1: GET inspection returns revision 7 (slow).
T2: Sync result returns revision 8 (fast).
T3: StateFlow/AsyncSequence emits revision 8.
T4: Old GET rev 7 arrives late.

Correct: client keeps revision 8; never overwrites it with 7.
~~~

Một stub có response delay ngẫu nhiên hiếm khi tái hiện được race. Tốt hơn dùng **deferred completion**: giữ response rev7, phát rev8 trước, rồi release rev7 và assert state cuối. Kiểm ở reducer/repository update boundary, không mock cả UI framework.

### 15.2. Fake biết gọi trước hay sau không có nghĩa production biết

Recording fake với `mutableListOf` được dùng trong một test tuần tự có thứ tự xác định. Nếu production sử dụng:

- Concurrent coroutine workers.
- Swift tasks và actors.
- WorkManager retry từ process khác.
- Server response không theo thứ tự request.

thì cần **synchronization, ordering policy và race tests riêng**. Không suy rằng fake có một thread duy nhất chứng minh DB/API handling concurrent chính xác.

### 15.3. Test logout và chuyển tenant

~~~text
Given:
  request for tenant NORTH started with account A generation=21
When:
  A logs out, B logs in generation=22
  old A response arrives
Then:
  B's state does not show A inspection or grant
  old callback cannot apply under B's auth/session
  any persisted result remains scoped to A only when policy allows
~~~

Ranh giới test thích hợp là `AccountSession`, `Repository`, `Gateway` và **state reducer**. Mock không được chỉ verify `repository.save(any())`; phải kiểm đúng `accountId/tenantId/generation`. Cần test backend quyền riêng bằng account B thật trong sandbox.

### 15.4. Cảnh giác với “exactly once” trong mạng phân tán

Spy có thể xác minh app gọi gateway đúng một lần **trong một lần chạy use case**. Không thể từ đó kết luận HTTP được gửi đúng một lần toàn hệ thống; retries, process death và queue redelivery có thể gửi lại. Contract quan trọng hơn là:

- Operation có **ID cố định**.
- Backend xử lý **idempotently** theo ID/account/tenant.
- Duplicate redelivery không tạo side effect lần hai.
- Client chỉ ACK local khi có canonical result/điều kiện được xác minh.

Đừng đặt expectation `submit() exactly once forever` khi kiến trúc cố ý cho retry; nó sẽ khiến test ép code bỏ retry và làm giảm độ tin cậy.

### 15.5. Khi fake thành công nhưng cancel trên OS thất bại

Một fake `SyncScheduler` có thể ghi nhận request, fake clock đẩy thời gian và gateway trả 200. Nhưng Android WorkManager/iOS BGTaskScheduler có thể bị trì hoãn vì constraints, OS state, foreground restrictions hoặc user force-stop/force-quit. Product phải coi background delivery là **best effort + durable work + retry**, không bảo đảm deadline tuyệt đối chỉ nhờ unit test.

### 15.6. Tách hai lỗi khi exception xảy ra

**Domain failure:** người dùng không được quyền Submit vì `status=CANCELLED` hoặc tenant khác. Test trả typed `INVALID_STATE/TENANT_MISMATCH`.

**Infrastructure failure:** backend 503, SQLite tạm lỗi, URLSession bị timeout. Test inject exception/transport result để kiểm retry/UX.

Không dùng `catch(Throwable){ return Success }` hoặc một generic `MockException` cho mọi lỗi; điều đó khiến code không phân biệt **không được phép** và **chưa xác minh được**.

## 16. Contract tests để fake không trôi xa adapter production

### 16.1. Khi fake “nói dối”, unit test vẫn xanh

Một fake có thể chấp nhận:

~~~text
new inspection revision = 8
tenantId = ""
operationId = "same-op-id" for two different actions
status = SUBMITTED without an outbox entry
~~~

trong khi production DB/backend từ chối. Nếu use case dựa vào những ràng buộc này, fake phải mô hình hóa các invariant quan trọng **và** có **contract/integration tests** xác minh cùng bộ hành vi với adapter thật.

### 16.2. Bộ “contract cases” tái sử dụng

Ví dụ các trường hợp:

| Contract case | Fake repository | Room/Core Data adapter |
| --- | --- | --- |
| Fetch nonexistent ID | NOT_FOUND/null | NOT_FOUND/null |
| Stage DRAFT đúng tenant/revision | STAGED | STAGED |
| Stage CANCELLED | INVALID_STATE | INVALID_STATE |
| Stage với wrong tenant | TENANT_MISMATCH | TENANT_MISMATCH |
| Stage với stale revision | STALE_REVISION | STALE_REVISION |
| Insert duplicate op ID | Reject/no duplicate | Unique constraint/typed reject |
| Fail giữa update và insert outbox | Không được commit nửa state | Transaction rollback |
| ACK operation không tồn tại | Defined error/no-op | Cùng contract được xác minh |

Hãy tạo **adapter contract suite** chạy với cả fake và implementation DB thật ở các ca có ý nghĩa. Không nhất thiết phải cùng framework cho Android và iOS; cùng dữ liệu và kỳ vọng nghiệp vụ có thể được biểu diễn riêng.

### 16.3. Không ép fake phải mô phỏng lỗi SQL mà nó không có

Test `Room.TransactionRollbackOnConstraintError` nên chạy với Room thật. Một fake có thể **inject failure ngay trước mutation** để kiểm use case có catch/UX đúng, nhưng không thay kiểm rollback **giữa hai SQL writes**. Contract suite phải tách các case **shared semantics** khỏi case **adapter-specific**.

### 16.4. Contract test HTTP không được dựa hoàn toàn vào DTO của client

Nếu client stub dùng đúng cùng JSON mẫu do client lập trình, nó có thể không nhận ra backend đã đổi field. Kiểm với backend contract độc lập:

- Request method/path/schema/version.
- Authorization/tenant scope.
- HTTP status/error mapping và retry semantics.
- Idempotency key placement, duplicate behavior.
- Backward compatibility với những bản mobile đã phát hành.

Test đơn giản `RemoteOutcome.Accepted(8)` không phát hiện được server thay đổi JSON error envelope.

### 16.5. Golden fixture và versioning

Nếu dùng JSON fixtures:

- Đặt tên theo schema version/feature và lưu dữ liệu synthetic.
- Phân biệt response hợp lệ, response thiếu trường, unknown enum, null, oversized body.
- Không sửa tất cả snapshots theo response mới nếu cần kiểm backward compatibility.
- Ghi rõ expected status/headers/content type thay vì chỉ substring text.
- Lưu failing seed/timestamp để tái hiện, không phụ thuộc `Date()` thực.

### 16.6. Định nghĩa độ tin cậy theo từng tầng

~~~text
Unit with fake:
  use-case state transition is correct for planned inputs

Adapter integration:
  actual Room/Retrofit/URLSession adapter satisfies expected contract

Backend contract:
  real service enforces authorization, idempotency, schema semantics

Device E2E:
  app recovers from realistic lifecycle/network/permission changes
~~~

**Không tầng nào một mình thay thế toàn bộ các tầng còn lại.** Càng mock nhiều SDK/platform components, càng phải có một tập integration nhỏ nhưng chọn đúng rủi ro để kiểm các kết nối thật.

## 17. Bảo mật, quyền riêng tư và dữ liệu nhiều tài khoản trong test doubles

### 17.1. Một fake cho kết quả success có thể che lỗi phân quyền

Ví dụ không an toàn:

~~~kotlin
class AlwaysSuccessfulInspectionGateway : SubmissionGateway {
    override suspend fun submit(op: SubmitOperation) =
        RemoteOutcome.Accepted(8)
}
~~~

Nếu code gửi operation của `TENANT-NORTH` khi account hiện tại thuộc `TENANT-SOUTH`, stub này vẫn trả thành công. Để kiểm logic **phía client**, dùng test với session fake/spy và yêu cầu không gửi sai tenant. Để kiểm **authorization thật**, phải dùng backend test account B với quyền thật và xác minh server từ chối, không lấy một mock 403 làm chứng cứ security enforcement.

### 17.2. Session boundary phải được kiểm độc lập

Một contract thực tế:

~~~text
CurrentAccount:
  accountId
  tenantId
  sessionGeneration
  isAuthenticated

SubmissionOperation:
  operationId
  inspectionId
  tenantId
  createdByAccountId
  createdUnderSessionGeneration
~~~

Khi callback của account A đến muộn:

1. So sánh account/generation với scope tạo operation.
2. Không chuyển A-owned result vào state/DB namespace của B.
3. Hủy/cô lập work theo chính sách logout.
4. Với backend thật, xác minh token và tenant từ **authenticated session**, không tin `tenantId` client gửi.
5. Khi test kết thúc, dọn fake session/cache và mọi deferred callbacks.

Không cần đưa raw access token vào `RecordingGateway.calls`; ghi **opaque account/test identifier** là đủ cho đa số assertion.

### 17.3. Không dùng dữ liệu thật trong recordings

Spy thường lưu tất cả arguments. Nếu argument chứa:

- Refresh token, access token, signed store transaction.
- Email, địa chỉ, số điện thoại, GPS.
- Ảnh ID, ảnh bệnh án, file chứng từ.
- Clipboard text hoặc nội dung mật khẩu.

thì test failure output hoặc `toString()` của đối tượng có thể làm lộ dữ liệu qua CI logs. Nên dùng **synthetic fixtures** và recorder chỉ giữ trường cần xác minh: operation ID, tenant giả, status, số lần gọi. Với telemetry/privacy test, tạo **fail-on-use recorder** hoặc kiểm không gửi raw secret, không lưu secret vào snapshot assertions.

### 17.4. Test doubles với payment không phải chứng cứ mua hàng

Ứng dụng có thể giả:

~~~text
FakePurchaseCoordinator.purchase("pro_monthly")
  -> PurchaseFlowResult.Completed
~~~

để kiểm UI đóng paywall, hiển thị trạng thái **đang chờ server xác minh** và xử lý error. Nhưng không được vì fake trả `Completed` mà test app set `isPremium=true` vĩnh viễn. Phải có test riêng về:

- StoreKit 2 verified transaction và App Store Server API/Notifications.
- Google Play Billing purchase token, PENDING/PURCHASED và server verification.
- Refund/revoke/expired/restore ở store sandbox/test account.
- Backend entitlement authorization trên API và bounded offline behavior.

Không để mock purchase coordinator bỏ qua bước server verify rồi được coi là E2E purchase test.

### 17.5. Biometric/credential fake chỉ kiểm điều hướng UI

~~~text
FakeBiometricAuthenticator.authenticate()
  -> Succeeded / UserCancelled / LockedOut / Unavailable
~~~

Unit test kiểm đúng UI/domain outcome; platform tests mới xác minh Android BiometricPrompt, iOS LocalAuthentication, Keychain/Keystore access control, thiết bị thiếu biometric, enrolled state và fallback. Fake không được lưu một khóa thật trong repository chỉ để “giả giống Keychain”. Với permission/secret, **đừng nhầm luồng UI với bảo đảm bảo mật phần cứng**.

### 17.6. Test-only endpoints và production isolation

Nếu backend có API seed/cleanup dữ liệu để chạy contract/E2E:

- Chỉ bật ở môi trường test tách biệt, không đưa credentials vào mobile release.
- Auth theo test-run/namespace, không cho xóa resource của người khác.
- Không cho seeder tự cấp business permission vượt quá policy khi test authorization.
- Chặn accidental production call từ integration suite bằng allowlisted base URL.
- Có TTL/janitor để dọn fixtures sau khi test runner crash.

Một unit test có fake gateway **nên không có khả năng gọi production network**. Nếu test đôi lúc cần credentials thật để pass, đó là dấu hiệu seam/DI setup chưa được cô lập.

### 17.7. Logging và assertions cần tránh over-sharing

Một spy tốt có thể lưu:

~~~json
{
  "event": "submit_inspection",
  "operationId": "OP-SUBMIT-204-1",
  "tenant": "TENANT-NORTH",
  "expectedRevision": 7,
  "callCount": 2
}
~~~

Không cần lưu HTTP Authorization header, signed JWT/JWS, full location, ảnh hoặc raw notes. Khi mocking SDK lỗi, không dump nguyên `Exception.toString()` nếu chứa payload/secret; ưu tiên redacted error code.

## 18. Anti-pattern và cách review thiết kế mock

### 18.1. Mock chính hàm cần kiểm

Phản mẫu:

~~~kotlin
// Phản mẫu: test chỉ chứng minh cấu hình mock của chính mình.
coEvery { useCase.submit(any()) } returns StageOutcome.STAGED
assertEquals(StageOutcome.STAGED, useCase.submit("INSP-204"))
~~~

Nếu `useCase` cũng là mock, code logic thật không chạy. Test này không có giá trị kiểm chứng behavior. Cần tạo **use case thật** và mock/fake **dependency bên ngoài use case**, sau đó assert state/outcome.

### 18.2. Verify mọi lời gọi nội bộ

Phản mẫu:

~~~text
verifyOrder {
  cache.get("INSP-204")
  metrics.start()
  logger.debug(any())
  mapper.toDTO(any())
  remote.submit(any())
  logger.debug(any())
  metrics.stop()
  cache.save(any())
}
~~~

Chỉ một refactor chuyển logger hoặc thêm cache read sẽ làm test fail dù nghiệp vụ vẫn đúng. Nên kiểm:

- **Side effect có ý nghĩa**: một operation với ID đúng được gửi, không gửi khi unauthenticated.
- **State cuối**: local outbox được ACK, revision hợp lệ.
- **Contract thực**: payload HTTP và transaction theo adapter tests.

### 18.3. Relaxed mock che lời gọi thiếu

Mock framework có thể hỗ trợ `relaxed=true` hoặc default return values. Điều này tiện cho phụ thuộc không trọng tâm, nhưng với `SubmissionGateway`, một lời gọi không stub có thể trả null/empty/default và tạo false confidence/exception khó hiểu. Ưu tiên **strict stub** cho kết quả quyết định nghiệp vụ và fail rõ nếu code gọi ngoài response plan.

### 18.4. Stub luôn thành công

Nếu chỉ có case 200, hệ thống có thể:

- Xóa operation khi server 503.
- Coi 403 như 503 và retry vô hạn.
- Đổi operation ID sau timeout.
- Ghi đè revision 8 bằng response 7 đến muộn.
- Xóa cache ngay khi app bị kill.

Xây bảng lỗi từ **API/domain contract** trước khi viết test. Không cần random lỗi để thấy đủ coverage; dùng **planned responses** deterministic.

### 18.5. Test quá sát cấu trúc class

Nếu mỗi class production có một mock tương ứng và tests chỉ xác minh “A gọi B, B gọi C”, không có assertion trên state hoặc contract, bạn đang **test wiring implementation** chứ không phải hành vi người dùng. Hãy viết test case theo ý nghĩa: “retry dùng ID cũ”, “tenant B không submit được phiếu A”, “server 409 không mất outbox”.

### 18.6. Một fake quá thông minh

Fake repository bắt đầu chỉ có `Map`; sau đó được thêm SQL parser, JWT verifier, network simulation, background scheduler và transaction locks. Độ phức tạp tăng tới mức phải debug fake gần như production. Khi đó nên:

1. Giữ fake đủ cho pure/domain tests.
2. Dùng SQLite/Room/Core Data/SwiftData thật cho persistence.
3. Dùng MockWebServer/URLProtocol/test HTTP server cho adapter.
4. Dùng sandbox backend/device E2E cho behavior liên ứng dụng.

**Một fake nhỏ với contract rõ thường đáng tin hơn fake khổng lồ không được đối soát.**

### 18.7. Test phụ thuộc thứ tự suite

Nếu Spy A giữ `calls` từ test trước hoặc shared FakeStore còn operation, test B pass/ fail tùy thứ tự. Giải pháp:

- Mỗi test tạo new fake/stub/spy.
- Không dùng global mutable clock và network state.
- Chạy đảo thứ tự và parallel shards khi phù hợp.
- Dọn pending callbacks/Tasks/Flows và temporary files.
- Với server fixtures, dùng run/worker/test namespace riêng, cleanup idempotent.

### 18.8. Mock SDK có API thay đổi nhưng không cập nhật contract

Một `FakeBillingClient` có method cũ vẫn compile trong test business, nhưng production SDK mới có pending state hoặc acknowledgement khác. Một `FakePermissionPort` có hai trạng thái GRANTED/DENIED có thể bỏ sót Android partial photo access hoặc iOS limited photo library. Cập nhật **contract adapter** cùng SDK/OS thay đổi và giữ **integration test** phản ánh thực tế.

### 18.9. Dùng mock cho thứ dễ test trực tiếp

Không mock `Regex.matches`, parser thuần, phép tính expiration hoặc hàm chuyển đơn vị; test trực tiếp với input đúng/sai/biên. Đôi khi đưa mọi thứ qua interface làm code nhiều lớp hơn nhưng giảm tín hiệu kiểm thử.

### 18.10. Checklist review trước khi viết một expectation

Hỏi:

1. Đây có phải **boundary I/O/time/OS** hay chỉ là helper thuần?
2. Test cần **state kết quả** hay **interaction quan sát được**?
3. Nếu mock trả desired result, code production thật có còn được chạy không?
4. Expectation này có gắn với **quy tắc nghiệp vụ/bảo mật** hay chỉ với số lần gọi nội bộ?
5. Fake đã mô hình hóa **invariants tối thiểu** chưa?
6. Có test adapter/contract bổ sung để chống **fake drift** không?
7. Khi test chạy song song, recorder/clock/fixture có an toàn không?
8. Test failure có thể tái hiện được với seed/clock/response script không?
9. Test logs có làm lộ bí mật/PII không?
10. Có đang thay một kiểm thử cần device/store/backend thật bằng mock rồi công bố coverage sai không?

## 19. Ma trận 64 ca kiểm thử cho fake, stub, mock và hợp đồng tích hợp

### 19.1. Cách đọc ma trận

Mỗi ca có mục tiêu, dữ liệu khởi tạo, loại double hoặc adapter thật và assertion **quan sát được**. Test report nên ghi: test ID, fixture ID/namespace, code/SDK version, random seed nếu có, fake clock, scripted responses và cleanup status. Không gộp toàn bộ thành một test cực dài: mỗi ca nên độc lập.

| ID | Tình huống | Kết quả đúng | Tầng |
| --- | --- | --- | --- |
| DBL-01 | Hàm thuần kiểm status DRAFT. | Test trực tiếp inputs/outputs, **không mock helper**. | Unit |
| DBL-02 | Analytics dummy không thuộc scenario. | Không được gọi; fail-on-use phát hiện phụ thuộc bất ngờ. | Unit |
| DBL-03 | Stub gateway `Accepted(8)`. | Use case ACK operation, local revision 8. | Unit/stub |
| DBL-04 | Stub gateway `TemporarilyUnavailable`. | Trả RETRY_LATER, outbox không bị xóa. | Unit/stub |
| DBL-05 | Stub gateway `Conflict(8)`. | Đánh dấu CONFLICT, không retry vô hạn. | Unit/stub |
| DBL-06 | Stub trả `Unauthorized`. | AUTH_REQUIRED, không coi là server success. | Unit/stub |
| DBL-07 | Stub trả `Forbidden`. | FORBIDDEN, không dùng lease/cache của tenant khác. | Unit/stub |
| DBL-08 | Remote decoder gặp JSON thiếu revision. | Báo protocol/decoding error, không Accepted mặc định. | HTTP adapter |
| DBL-09 | Fake store stage DRAFT rev7 hợp lệ. | Local PENDING_SYNC và đúng một outbox operation. | Unit/fake |
| DBL-10 | Fake store nhận tenant SOUTH cho job NORTH. | TENANT_MISMATCH, state không đổi. | Unit/fake |
| DBL-11 | Fake store nhận expected rev6 khi current rev7. | STALE_REVISION, không enqueue. | Unit/fake |
| DBL-12 | Fake store nhận trạng thái CANCELLED. | INVALID_STATE, không mark pending. | Unit/fake |
| DBL-13 | Một operation ID được sử dụng lại cho action khác. | Reject duplicate/mismatch, không tạo hai effects. | Unit/contract |
| DBL-14 | Fake store ACK accepted rev8. | Xóa đúng operation, local SUBMITTED rev8. | Unit/fake |
| DBL-15 | Fake store nhận conflict rev8. | State CONFLICT theo policy, không overwrite bằng rev7. | Unit/fake |
| DBL-16 | ACK operation ID không tồn tại. | Phản hồi rõ theo contract; không lặng lẽ mark job khác. | Unit/adapter |
| DBL-17 | Không có pending operation. | Sync trả NO_WORK, spy ghi **0 HTTP calls**. | Unit/spy |
| DBL-18 | Có đúng một operation. | Spy ghi đúng operation ID, tenant và revision. | Unit/spy |
| DBL-19 | Stub 503 rồi success. | Hai calls giữ nguyên operation ID, ACK sau success. | Unit/spy |
| DBL-20 | MockK xác minh đúng tham số hợp đồng. | `coVerify(exactly=1)` cho một attempt đã định. | Unit/mock |
| DBL-21 | Persist rồi schedule sync. | Chỉ xác minh order khi cần bảo đảm commit trước schedule. | Unit/integration |
| DBL-22 | Refactor thêm một cache read. | Test business vẫn pass nếu contract không đổi. | Unit/quality |
| DBL-23 | Strict stub nhận request ngoài plan. | Fail rõ, không relaxed default success. | Unit/mock |
| DBL-24 | Spy từ test trước vẫn chứa calls. | Setup/teardown tạo recorder mới, calls rỗng. | Unit/isolation |
| DBL-25 | Cùng test run nhưng hai CI shards. | Fixture IDs khác nhau; không trộn tenant/data. | CI |
| DBL-26 | Clock được fix 09:00 UTC. | Dữ liệu createdAt không đổi giữa runs. | Unit/time |
| DBL-27 | Deadline tại now-1ms, now, now+1ms. | Boundary policy chính xác, không flaky theo timezone. | Unit/time |
| DBL-28 | Retry delay 2 giây. | Virtual scheduler tiến thời gian, không sleep thật. | Unit/async |
| DBL-29 | Code hardcode `Dispatchers.IO`. | Test phát hiện không điều khiển được; refactor inject dispatcher. | Architecture |
| DBL-30 | Coroutine/Task bị cancel khi đang đợi. | Không convert cancellation thành success/retry vô hạn. | Unit/async |
| DBL-31 | Response rev7 đến sau rev8. | State cuối vẫn rev8; không stale overwrite. | Unit/race |
| DBL-32 | Hai requests chạy đồng thời với pending op. | Một effect theo contract, thread-safe store/operation ID. | Concurrency |
| DBL-33 | Account A logout, B login, callback A tới muộn. | B không thấy data A; account/generation scope đúng. | Security/race |
| DBL-34 | Fake `StateFlow` phát PENDING rồi SUBMITTED. | Collector nhận state hợp lệ, không bị rò callback. | Android/Flow |
| DBL-35 | AsyncStream/Combine stream không kết thúc. | Test cancel subscription/Task, không treo. | iOS/stream |
| DBL-36 | Recording spy bị gọi đồng thời. | Actor/Mutex hoặc scoped serialization; không data race. | Concurrency |
| DBL-37 | HTTP production request factory gửi POST. | MockWebServer kiểm path, JSON, ID và revision thật. | Android/HTTP |
| DBL-38 | HTTP request có Authorization header. | Đúng test auth header, không log token raw. | HTTP/privacy |
| DBL-39 | HTTP adapter nhận 200 JSON accepted rev8. | Decode đúng typed Accepted(8). | HTTP adapter |
| DBL-40 | HTTP adapter nhận 409 canonical rev8. | Decode Conflict(8) đúng, không gộp 500. | HTTP adapter |
| DBL-41 | HTTP adapter nhận 401 và 403. | Hai typed outcomes khác nhau, UX/action riêng. | HTTP adapter |
| DBL-42 | HTTP adapter timeout/503/429. | Retry/backoff theo policy, không báo success. | HTTP adapter |
| DBL-43 | HTTP response malformed/oversized. | Protocol/size guard, không crash hoặc log raw body. | HTTP/security |
| DBL-44 | Backend commit rồi drop HTTP ACK. | Retry same op ID, một server side effect. | Backend E2E |
| DBL-45 | Server đổi JSON schema/enum. | Contract test phát hiện fake/API drift. | Contract |
| DBL-46 | Room in-memory DB adapter stage đúng. | Query/transaction thực trả đúng trạng thái. | Android/DB |
| DBL-47 | DB unique constraint cho duplicate operation. | Không tạo hai outbox rows, lỗi typed đúng. | DB integration |
| DBL-48 | Outbox insert fail sau update inspection. | Local transaction rollback cả hai thay đổi. | DB integration |
| DBL-49 | App process chết rồi mở lại file DB. | Outbox bền và không tái sinh operation mới. | Device/persistence |
| DBL-50 | Migration DB schema cũ→mới. | Snapshot cũ được migrate đúng; không chỉ in-memory fake. | DB migration |
| DBL-51 | Spy scheduler nhận sync request sau stage. | Ghi đúng operation ID; không tuyên bố OS đã chạy. | Android/unit |
| DBL-52 | WorkManager bị constraints/force-stop. | Test framework/device kiểm lifecycle/retry thực. | Android/platform |
| DBL-53 | Permission stub trả denied/limited. | UI fallback đúng; OS prompt test riêng. | Platform/permission |
| DBL-54 | Photo content URI từ fake. | Unit kiểm validator; device test URI grant/MIME thực. | Android/file |
| DBL-55 | Notification spy ghi request. | Số lượng payload đúng; test OS delivery riêng. | Platform/notify |
| DBL-56 | Swift `ScriptedTransport` actor trả hai replies. | Calls đúng ID, không data race bên trong actor. | iOS/unit |
| DBL-57 | XCTest async gọi `FlushOneSubmission`. | Trả RETRY_LATER rồi SYNCED, pending giảm 1→0. | iOS/unit |
| DBL-58 | URLProtocol intercept URLSession riêng. | Adapter parse response và method/body đúng. | iOS/HTTP |
| DBL-59 | URLProtocol static global provider bị tranh chấp. | Test suite cô lập/quản concurrency, reset provider. | iOS/isolation |
| DBL-60 | Core Data/SwiftData fake vs in-memory store. | Unit kiểm logic; adapter thật kiểm save/query/relationship. | iOS/data |
| DBL-61 | Fake Billing/StoreKit trả “completed”. | UI chờ verify, backend/store sandbox kiểm proof thật. | Billing/security |
| DBL-62 | Fake biometric trả success. | Unit UI đúng; device/Keychain/Keystore kiểm bảo mật thực. | Auth/platform |
| DBL-63 | Spy records chứa token hoặc PII. | Redaction/synthetic input, test output không lộ secret. | Privacy |
| DBL-64 | Release-like test suite Android/iOS. | Unit + adapter + backend contract + device E2E đều có scope rõ. | Release |

### 19.2. Một lỗi có thể xuất hiện ở tầng nào?

| Lỗi | Unit double phát hiện được? | Cần test bổ sung |
| --- | --- | --- |
| Khi 503, code xóa outbox | **Có**, stub 503 + fake store state. | E2E một lần khi network timeout sau commit. |
| JSON key `operationId` bị đổi thành `opId` | Không, nếu chỉ stub typed outcome. | MockWebServer/URLProtocol + backend contract. |
| Room quên `withTransaction` | Không chắc; fake ghi tuần tự không crash. | Inject DB failure + Room integration rollback. |
| Permission OS bị từ chối khi mở camera | Stub DENIED kiểm UX, không kiểm prompt OS. | Android/iOS permission/device tests. |
| User B đọc được tenant A do backend không lọc | Fake có thể phát hiện client scope, **không chứng minh backend an toàn**. | Backend authorization tests với B. |
| Outbox ID đổi qua process recreation | Fake unit có thể kiểm tạo ID một lần. | File DB + process death E2E. |
| Push/WorkManager bị OS trì hoãn | Không. | Device/platform policy tests. |
| Mua hàng được hoàn tiền nhưng UI fake vẫn premium | Fake UI có thể mô phỏng REVOKED. | Store sandbox/backend entitlement lifecycle. |

### 19.3. Chiến lược chạy thử

Mỗi nhóm nên chọn:

1. **Pure/unit:** nhiều cases, nhanh, chạy liên tục, không dùng network/OS thật.
2. **Adapter tests:** ít nhưng tập trung vào serialization, DB invariants và error mappings.
3. **Backend contract tests:** account scope, idempotency, rev/forbidden/expired semantics.
4. **Device E2E:** đường người dùng quan trọng, lifecycle, permission, OS-specific edge cases.

Không khuyến khích mọi test chạy trên server production-like để chứng minh một câu lệnh `when` đơn giản; cũng không khuyến khích 100% tests dùng mocks rồi kết luận toàn hệ thống đã ổn.

### 19.4. Dữ liệu test và cleanup

Khi test dùng fake in-memory, mỗi test tạo instance mới và hủy Task/Flow. Khi dùng MockWebServer, dừng server và close client. Khi dùng Room/SwiftData, đóng DB/container và cleanup file. Khi dùng backend sandbox, tạo namespace/fixtures có TTL và **cleanup chỉ các resources thuộc test**. Nếu assertion fail, cleanup vẫn được chạy khi có thể; nếu runner chết, janitor server phải có đường thu hồi.

**Không dùng dữ liệu production thật** chỉ vì muốn mock “giống thực tế”: tạo IDs, tokens, biên bản, file và accounts synthetic với định dạng có ý nghĩa, không chứa PII.

## 20. Tình huống nghiệm thu: Submit offline và retry sau mất ACK

### 20.1. Phạm vi case study

Trở lại **FieldInspection Mobile**. Cần bảo đảm người dùng `INSPECTOR-A` có thể submit biên bản khi offline, backend không bị ghi trùng sau timeout, và dữ liệu tenant khác không bị sửa. Đây là **một tình huống tích hợp**; việc xác minh network/DB thật được tách khỏi unit stubs, không mặc định fake thay mọi tầng.

| Thành phần | Giá trị | Vai trò |
| --- | --- | --- |
| Test run/namespace | `run-804_android2_submit204` | Cô lập server test data; mỗi CI run có ID mới. |
| Tài khoản | `INSPECTOR-A`, tenant `TENANT-NORTH` | Owner hợp lệ. |
| Tài khoản phủ định | `INSPECTOR-B`, tenant `TENANT-SOUTH` | Kiểm 403/tenant separation. |
| Inspection | `INSP-204`, `DRAFT`, revision **7** | Bản gốc server/local trước test. |
| Operation | `OP-SUBMIT-204-1` | Stable operation ID trong retry. |
| Đồng hồ thử nghiệm | `2026-12-10T09:00:00Z` | Deterministic timestamp. |
| Mạng bước 1 | OFFLINE | Chỉ ghi local staging. |
| Mạng bước 2 | ONLINE, HTTP ACK của request đầu bị mất **sau server COMMIT** | Đường retry idempotent. |
| Server canonical result | `SUBMITTED`, revision **8** | Một business effect duy nhất. |
| Cleanup | Test namespace + local DB/files/tasks | Không ảnh hưởng dữ liệu test khác. |

**Lưu ý:** `INSP-204` và `OP-SUBMIT-204-1` là **logical labels cho case**; backend E2E cần gắn namespace và dùng IDs thực do fixture seeder trả về. Một unit test có thể dùng các chuỗi cố định vì không chạm backend chia sẻ.

### 20.2. Bộ test dùng những doubles nào?

| Thành phần | Trong unit test | Trong integration/E2E |
| --- | --- | --- |
| Inspection state | `FakeLocalSubmissionPort` | Room/SQLite hoặc Core Data/SwiftData adapter thật. |
| Remote outcome | `RecordingSubmissionGateway` với plan [Unavailable, AlreadyApplied(8)] | HTTP test server và backend sandbox có idempotent operation ledger. |
| Clock/ID generator | Fixed clock, fixed ID provider | Production adapters với test-run inputs theo contract. |
| Auth/session | Fake account A và account B đổi được | Sandbox auth accounts với tenant enforcement thật. |
| Sync scheduling | Recording scheduler/test coroutine dispatcher | WorkManager/OS runner integration phù hợp. |
| Cleanup | New fake per test, cancel scopes | Namespace cleanup + DB/file teardown. |

**Không tuyên bố spy plan chứng minh backend COMMIT**. Plan chỉ mô phỏng *phản hồi tương đương* để kiểm use case. Đường server commit–lost ACK cần một bài kiểm thử backend thật với fault injection ở network response.

### 20.3. Các bước theo mốc thời gian

| Thời điểm giả UTC | Sự kiện | Local | Backend |
| --- | --- | --- | --- |
| **09:00:00** | Seed hoàn tất. | DRAFT rev7; outbox 0. | DRAFT rev7. |
| **09:00:10** | A nhấn Submit khi OFFLINE. | PENDING_SYNC; outbox chứa đúng 1 operation ID. | DRAFT rev7. |
| **09:00:30** | Network chuyển ONLINE, sync thử lần đầu. | Operation còn pending. | Commit SUBMITTED rev8, drop HTTP response. |
| **09:00:31** | Client thấy timeout. | **Giữ outbox** vì chưa có ACK. | Vẫn SUBMITTED rev8. |
| **09:00:40** | Retry với **cùng** operation ID. | Nhận AlreadyApplied(8), ACK outbox. | Không xử lý lần hai, vẫn rev8. |
| **09:00:45** | UI nhận state mới. | SUBMITTED rev8; outbox 0. | SUBMITTED rev8. |
| **09:01:00** | Assert và cleanup. | DB/files test được dọn. | Chỉ xóa resources thuộc namespace. |

Các mốc là **script do test điều khiển**, không phải cam kết WorkManager/iOS BGTaskScheduler sẽ chạy đúng giây ngoài đời. Khi kiểm E2E, dùng timeout/condition đợi trạng thái thật và ghi thời gian quan sát; đừng giả mọi OS scheduling được kiểm soát bằng fake clock.

### 20.4. Sequence diagram

~~~mermaid
sequenceDiagram
    participant U as UI
    participant L as Local Store / Outbox
    participant R as Sync Worker
    participant N as HTTP Boundary
    participant B as Test Backend
    U->>L: Stage op OP-SUBMIT-204-1 in local transaction
    L-->>U: PENDING_SYNC
    Note over U,B: Device remains OFFLINE initially
    R->>N: POST same operation ID after ONLINE
    N->>B: Submit expectedRevision 7
    B->>B: Commit SUBMITTED revision 8 once
    B--xN: Drop first HTTP response
    N-->>R: Timeout/unknown result
    R->>L: Keep operation pending
    R->>N: Retry same operation ID
    N->>B: Duplicate operation ID
    B-->>N: ALREADY_APPLIED revision 8
    N-->>R: Canonical ACK
    R->>L: ACK operation and update local revision 8
    L-->>U: SUBMITTED and synchronized
~~~

### 20.5. Unit assertions với fake/spy

Trong **unit test**:

1. Tạo `FakeLocalSubmissionPort` ở state DRAFT rev7.
2. `StageSubmission` với fixed ID và clock tạo đúng một operation.
3. Khẳng định state PENDING_SYNC và local outbox count=1.
4. Tạo `RecordingSubmissionGateway` với `[TemporarilyUnavailable, AlreadyApplied(8)]`.
5. Chạy `SyncOneSubmission.execute()` lần đầu → RETRY_LATER; pending count vẫn 1.
6. Chạy lại lần hai → SYNCED; pending count=0, revision8.
7. Recording calls có **hai lần cùng operation ID**, không trộn tenant/inspection.
8. Cùng fixture trạng thái `CANCELLED` trong test **độc lập** phải từ chối stage.

Nếu expectation bắt gateway gọi **đúng một lần trên toàn bộ hai attempts**, test đã sai mô hình retry. Điều đúng là **một logical business effect**, chứ không phải chỉ một HTTP request.

### 20.6. Adapter và backend contract assertions

Trong **HTTP/DB/backend test**:

- Request JSON chứa `operationId`, `expectedRevision=7`, đúng inspection ID.
- Backend xác thực user A/tenant NORTH và authorization cho phiếu.
- Local DB transaction ghi **job state và outbox row cùng lúc** hoặc rollback cả hai khi lỗi.
- Request đầu COMMIT và response mất; record server revision thực sự là 8.
- Request thứ hai cùng operation ID được nhận ra đã áp dụng; không tạo revision9.
- Request với account B khác tenant phải bị từ chối theo contract.
- JSON/HTTP status được adapter chuyển đúng thành `RemoteOutcome`.
- Callback đến chậm sau logout không cập nhật data B.
- Mọi backend fixture và local test state được dọn sau assertions.

### 20.7. Bốn lỗi nếu chỉ dùng fake quá dễ

**Lỗi 1 — JSON sai:** Fake luôn `Accepted(8)`, nhưng HTTP adapter gửi `expectedRev` thay vì `expectedRevision`. Unit xanh, backend 400. Cần HTTP adapter test.

**Lỗi 2 — Không atomic:** Fake stage một bước, nhưng Room production update local trước rồi insert outbox ngoài transaction. Kill process để lại status pending không có operation. Cần DB transaction test/process death.

**Lỗi 3 — Retry tạo ID mới:** Stub luôn 200 che việc operation ID thay đổi. Cần spy kiểm cùng ID và backend idempotency test.

**Lỗi 4 — Tenant leak:** Fake kiểm tenant theo chuỗi operation, server production quên kiểm JWT/session ownership. Cần backend authorization test dùng user B, không tin mock 403.

### 20.8. Ma trận 16 tiêu chí nghiệm thu

| ID | Tiêu chí | Bằng chứng mong đợi |
| --- | --- | --- |
| CASE-01 | Use case thật được tạo với ports inject. | Không mock chính `StageSubmission/SyncOneSubmission`. |
| CASE-02 | Dữ liệu synthetic có trạng thái biết trước. | INSP-204 DRAFT rev7, outbox0, đúng tenant. |
| CASE-03 | Unit stage với fixed ID/clock. | PENDING_SYNC và đúng OP-SUBMIT-204-1. |
| CASE-04 | Không gọi gateway khi offline staging. | Không có dependency HTTP trong StageSubmission. |
| CASE-05 | Double-tap/stale revision được từ chối. | Không tạo thêm operation ngoài policy. |
| CASE-06 | Unit stub lỗi tạm. | RETRY_LATER, outbox còn 1. |
| CASE-07 | Unit spy retry. | Hai calls giữ cùng operation ID và tenant. |
| CASE-08 | Unit AlreadyApplied(8). | SYNCED, local rev8, outbox0. |
| CASE-09 | Mock interaction kiểm tham số quan trọng. | Đúng operation ID/revision; không oververify logger. |
| CASE-10 | Room/Core Data thật stage atomic. | Rollback được khi outbox insert fail. |
| CASE-11 | HTTP adapter sản xuất request đúng. | Test HTTP method/path/body/status mappings. |
| CASE-12 | Backend commit rồi mất response. | Server giữ SUBMITTED rev8 sau request đầu. |
| CASE-13 | Backend idempotent trên retry. | Request thứ hai không nâng thành rev9. |
| CASE-14 | Account B khác tenant. | Backend từ chối, không rò phiếu A. |
| CASE-15 | Callback cũ đến sau account switch. | Không ghi state A sang B. |
| CASE-16 | Cleanup và rerun độc lập. | Không còn test-owned resources/Task; parallel không va. |

**Kết luận tình huống:** test double giúp xác minh **quyết định logic khi nhận response đã biết**, trong khi adapter/contract/E2E xác minh **thế giới thật có tạo được response và bảo vệ các bất biến đó hay không**. Cả hai mới cho phép tin rằng tính năng offline-submit an toàn khi timeout và retry.

## 21. Bài tập thực hành độc lập: xác nhận phiếu kho trên Android và iOS

### 21.1. Đề bài

Thiết kế test doubles và bộ kiểm thử nhiều tầng cho ứng dụng **WarehouseAudit Mobile**, hỗ trợ Android/iOS và hoạt động offline-first. Đây là **bài tập độc lập**, không cộng dồn với tài khoản, ID, revision hoặc mốc thời gian của FieldInspection ở mục 20.

| Thành phần | Dữ kiện bài tập |
| --- | --- |
| Tài khoản hợp lệ | `AUDITOR-C`, tenant `DEPOT-WEST`. |
| Tài khoản phủ định | `AUDITOR-D`, tenant `DEPOT-SOUTH`. |
| Phiếu kiểm tra | `AUDIT-509`, status `OPEN`, revision **3**. |
| Phiếu khóa | `AUDIT-510`, status `LOCKED`, revision **2**. |
| Ý định nghiệp vụ | Submit phiếu `AUDIT-509` khi offline, sau đó đồng bộ. |
| Operation ID cố định | `OP-SUBMIT-509-1`. |
| Fake clock | `2026-12-12T14:00:00Z`. |
| Network ban đầu | `OFFLINE`. |
| Server sau sync thành công | `AUDIT-509 CLOSED`, revision **4**. |
| Lỗi thử nghiệm chính | Backend commit rev4 nhưng HTTP response đầu bị mất; lần hai trả `AlreadyApplied(4)`. |
| Lỗi thử nghiệm riêng | Backend đã có rev5 và trả `Conflict(5)` cho một **fixture khác**. |
| Dữ liệu tệp | Synthetic `audit-note.txt` 128 bytes, không có PII. |
| Test namespace | CI tự tạo từ run/worker/case, không dùng ID cứng trên server chia sẻ. |

**Giả định contract riêng cho bài tập:** Local transaction giữ một bản phiếu và một outbox operation; retry cùng operation ID là idempotent ở backend. Không được sửa phiếu `LOCKED`, không được submit phiếu của tenant khác. `OPEN→PENDING_SYNC→CLOSED` là state domain của sản phẩm giả định, không phải enum được cung cấp sẵn trong StoreKit/Android SDK.

### 21.2. Nhiệm vụ thực hiện

1. Vẽ sơ đồ **UI → SubmitAudit use case → LocalAuditPort → Room/SwiftData adapter**, cùng nhánh **SyncOutbox → AuditGateway → HTTP/backend**.
2. Liệt kê 8 dependency boundaries: network, local DB, clock, ID provider, session, scheduler, file storage, analytics/notification.
3. Chọn **dummy/stub/fake/spy/mock hoặc real adapter** cho từng boundary trong một unit test và giải thích vì sao.
4. Viết data classes/Swift structs cho `AuditRecord`, `SubmitOperation`, `ServerResult`; trường bắt buộc: account, tenant, revision, op ID.
5. Viết `FakeLocalAuditPort` kiểm trạng thái OPEN, đúng tenant, expectedRevision 3, chỉ một pending operation.
6. Dùng **fake clock** tại `14:00:00Z` và operation ID provider cố định; test không dùng `Date()`/`Instant.now()` thực.
7. Viết unit test stage khi offline: local `PENDING_SYNC`, outbox count1, gateway calls0.
8. Viết stub cho `Accepted(4)`, `AlreadyApplied(4)`, `Conflict(5)`, unauthorized, forbidden, temporary unavailable.
9. Viết **recording spy** với response script hai lần: Unavailable → AlreadyApplied(4); assert operation ID **không đổi** và local ACK sau lần hai.
10. Viết một mock expectation hợp lệ về **ID và revision**; loại bỏ những verify số lần gọi logger/cache mapper không mang ý nghĩa nghiệp vụ.
11. Thêm test negative: `AUDIT-510 LOCKED` không được enqueue, và user D không được submit phiếu C.
12. Tạo test adapter Android dùng MockWebServer, kiểm method/path/body và error mapping 200/401/403/409/503.
13. Tạo test adapter iOS dùng URLSession custom configuration + URLProtocol hoặc local test HTTP server; không dùng `URLSession.shared` hardcoded trong unit.
14. Tạo Room/SwiftData integration test ép lỗi khi insert outbox, kiểm update phiếu **rollback atomic**.
15. Tạo file-backed DB/process-death test để xác minh pending operation còn sau restart và không đổi ID.
16. Tạo backend sandbox test: commit rev4 rồi drop ACK, retry same ID trả AlreadyApplied(4), server chỉ có **một business effect**.
17. Với **fixture độc lập** đã có server revision 5, test Conflict(5), client không overwrite canonical state bằng rev3.
18. Thiết kế concurrency test: hai callbacks có revisions 3 và 4 đến ngược thứ tự, final state vẫn revision 4.
19. Thiết kế account switch test: AUDITOR-C logout, D login rồi response của C tới, D không nhìn thấy data C.
20. Viết tối thiểu **20 test cases** chia unit, HTTP, database, backend, device và privacy; mỗi case có bằng chứng PASS.
21. Định nghĩa cleanup fake store/spy/clock/Tasks/DB/files/backend namespace, có TTL janitor nếu runner chết.
22. Soạn **một ADR ngắn** giải thích khi nào dùng fake thay DB, khi nào phải test Room/SwiftData thật, và vì sao không dùng mock để khẳng định server authorization.

### 21.3. Dòng thời gian của nhánh thành công

| Mốc giả UTC | Sự kiện | Kỳ vọng quan sát |
| --- | --- | --- |
| **14:00:00** | Seed phiếu AUDIT-509 OPEN rev3, outbox0. | Fixture READY, quyền AUDITOR-C hợp lệ. |
| **14:00:10** | C nhấn Submit khi OFFLINE. | Local PENDING_SYNC, đúng 1 operation. |
| **14:00:20** | Network ONLINE. | Outbox vẫn giữ OP-SUBMIT-509-1. |
| **14:00:21** | Backend COMMIT CLOSED rev4, drop response. | Client không có ACK, backend đã thay đổi. |
| **14:00:30** | Retry same operation ID. | AlreadyApplied(4), không có revision5. |
| **14:00:40** | Local ACK. | Local CLOSED rev4, outbox0. |
| **14:01:00** | Teardown + post-verify. | Không còn test-owned data/files/tasks. |

Những mốc này là **test-controlled times**. Chúng không phải cam kết scheduling OS. Khi test WorkManager/BGTaskScheduler trên thiết bị thật, test phải có timeout và chú ý OS có thể defer công việc.

### 21.4. Gợi ý tự đối chiếu: chọn double phù hợp

| Đối tượng cần kiểm | Cách kiểm được khuyến nghị | Vì sao |
| --- | --- | --- |
| Chuyển trạng thái OPEN→PENDING_SYNC | Real use case + **FakeLocalAuditPort** | Kiểm state/domain nhanh, không cần DB. |
| Backend trả 409 Conflict(5) | **Stub** | Điều khiển đúng nhánh lỗi. |
| Operation ID trong hai retries | **Spy** | Có call history và kiểm ID không đổi. |
| Không gọi notification khi unauthorized | **Mock/fail-on-use dummy** | Đây là interaction contract. |
| Room transaction rollback | **Room thật** với DB test | Fake map không chứng minh SQL atomicity. |
| SwiftData persistent reopen | **File-backed adapter test** | Memory fake không sống qua process. |
| Retrofit method/path/headers | **MockWebServer** + request factory/adapter thật | Kiểm bytes/HTTP serialization. |
| URLSession decoding | **URLProtocol/test HTTP server** + adapter thật | Kiểm status/error mapping. |
| Backend idempotency sau lost ACK | **Sandbox backend** | Chỉ server thật chứng minh một business effect. |
| Hệ điều hành chạy background task | **Device/platform test** | Scheduler fake không điều khiển OS. |

### 21.5. Gợi ý tự đối chiếu: nhánh lỗi

**Case LOCKED:** dùng fixture riêng `AUDIT-510 LOCKED rev2`; không được stage. Outbox giữ 0, không gọi network.

**Case tenant:** nếu AUDITOR-D thuộc DEPOT-SOUTH cố thao tác AUDIT-509 thuộc DEPOT-WEST, UI/domain có thể reject sớm, nhưng **backend phải tự kiểm** authenticated user/tenant. Mock 403 chỉ kiểm UX, không chứng minh server enforce.

**Case Conflict:** server rev5 là **fixture độc lập** với happy path rev4. Stub Conflict(5) để kiểm UI resolution/outbox; backend contract test xác nhận revision precondition và response payload.

**Case timeout-after-commit:** unit plan Unavailable→AlreadyApplied(4) kiểm retry không đổi operation ID; backend test commit thật rồi drop HTTP ACK mới chứng minh operation idempotency.

**Case account switch:** fake session có generation, response cũ không được vào state D. Test backend dùng account D thật ở sandbox để kiểm phân quyền.

### 21.6. Câu hỏi tự kiểm tra

1. Fake, stub, spy và mock khác nhau ở **hành vi thực tế** hay chỉ tên class?
2. Khi nào một recording fake đồng thời đóng vai trò stub và spy?
3. Nếu `MockK` được dùng để trả 200 mà không verify, nó đang phục vụ mục tiêu gì?
4. Khi test một pure function, vì sao mocking function ấy là phản mẫu?
5. Mock `RoomDao.insert()` trả true có chứng minh SQL transaction atomic không?
6. Một test nào cần MockWebServer thay vì fake `SubmissionGateway`?
7. Vì sao timeout không chứng minh backend chưa xử lý request?
8. Vì sao retry cùng operation ID nhưng gọi HTTP hai lần vẫn có thể đúng?
9. Vì sao test không nên verify số lần `logger.debug()` nếu logger không thuộc hợp đồng?
10. `Dispatchers.IO` hardcoded làm virtual-time tests khó kiểm soát thế nào?
11. Trong Swift, actor fake giải quyết vấn đề gì và không mô phỏng được điều gì?
12. Vì sao không gọi `await` trực tiếp trong mọi XCTest assertion autoclosure?
13. Dùng `URLProtocol` static provider có rủi ro gì khi chạy nhiều tests song song?
14. Nếu user A logout/B login trước khi callback về, phải kiểm điều gì?
15. StoreKit fake purchase success có phải chứng cứ entitlement server đã cấp không?
16. Fake permission trả GRANTED có bảo đảm camera thật đang được OS cấp quyền không?
17. Làm sao giữ contract của fake không lệch so với adapter thật?
18. Khi nào response plan/clock seed giúp test xác định hơn delay ngẫu nhiên?
19. Tại sao một bộ tests chỉ toàn mocks có thể đạt coverage cao nhưng vẫn bỏ sót lỗi network/schema/authorization?
20. Sau khi test fail, làm sao đảm bảo test tiếp theo không dùng state/Task/file của test trước?

## 22. Checklist áp dụng, đánh giá coverage và tài liệu tra cứu

### 22.1. Chọn loại double theo mục đích

- [ ] Đã xác định **use case thật được test**; không mock chính phương thức đang cần kiểm.
- [ ] Nếu logic là pure function, test trực tiếp input/output, không tạo interface chỉ để mock.
- [ ] Dummy chỉ dùng cho phụ thuộc ngoài scope; fail-on-use khi contract quy định không được gọi.
- [ ] Stub có response plan cho success, unauthorized, forbidden, conflict, timeout và malformed khi liên quan.
- [ ] Fake lưu **state/invariants quan trọng**, không chỉ map chấp nhận mọi dữ liệu.
- [ ] Spy chỉ ghi những arguments cần kiểm; không lưu raw token/PII vào snapshots.
- [ ] Mock kỳ vọng **tương tác nghiệp vụ thực** (operation ID, số side effects, không gọi API khi unauthorized).
- [ ] Không verify từng cache read, logger, mapper hoặc thứ tự nội bộ không thuộc contract.
- [ ] Mỗi test dùng instance double riêng, response script/reset/cancellation rõ.
- [ ] Có test adapter/contract bổ sung để **fake drift** không tồn tại âm thầm.

### 22.2. Kotlin, Android và coroutine tests

- [ ] Ports/interface được inject bằng constructor hoặc DI graph rõ, production không dùng `isRunningTest()`.
- [ ] `StageSubmission` giữ operation ID đã stage trong outbox, retry không tạo ID mới.
- [ ] `SyncOneSubmission` phân biệt `Accepted, AlreadyApplied, Conflict, Unauthorized, Forbidden, TemporarilyUnavailable`.
- [ ] `AUTH_REQUIRED/FORBIDDEN` không được retry như lỗi 503 vô hạn.
- [ ] `runTest` và test scheduler được dùng khi kiểm timing, dispatchers được inject.
- [ ] Không dùng `Thread.sleep` để đợi coroutine ngẫu nhiên; test có timeout rõ.
- [ ] CancellationException được truyền tiếp đúng, không bị convert thành success.
- [ ] Fake `Flow/StateFlow` có stream lifecycle và collector cleanup.
- [ ] Recording spy thread-safe hoặc test scope tuần tự đúng khi có nhiều coroutine.
- [ ] MockK/`coEvery/coVerify` kiểm đúng suspend methods, đúng version framework.
- [ ] MockWebServer test sử dụng **request factory/HTTP adapter thật**, kiểm method, path, JSON, headers và lỗi HTTP.
- [ ] Room integration kiểm `@Transaction/withTransaction` thật, unique constraints và rollback.
- [ ] File-backed DB test kiểm migration/process recreation, không dùng fake map thay thế.
- [ ] WorkManager scheduling spy được phân biệt với test Worker/OS behavior bằng framework thích hợp.
- [ ] Permission, URI grants, clipboard, camera, notifications và biometric phải có **device/platform tests** ở mức rủi ro yêu cầu.

### 22.3. Swift, iOS và async tests

- [ ] Ports dùng Swift protocols có typed outcomes, không để domain phụ thuộc trực tiếp `URLSession`/Core Data khi không cần.
- [ ] Fake/spy sử dụng `actor` hoặc isolation phù hợp khi state có concurrent access.
- [ ] XCTest `async throws` đọc actor properties bằng `await` trước assertions.
- [ ] Fake stream/AsyncStream/Combine có cancellation/end signal để không treo test.
- [ ] URLSession adapter được inject `URLSessionConfiguration` riêng hoặc HTTP test server, không hardcode `URLSession.shared` trong use case.
- [ ] Test `URLProtocol` không để static mutable response provider bị tranh chấp khi parallel.
- [ ] Core Data/SwiftData memory store có context/container mới mỗi test, save/query và teardown đúng.
- [ ] DB file/migration/process-death tests không bị thay bằng in-memory store.
- [ ] Keychain, LocalAuthentication, Photos, push/local notifications và BGTaskScheduler được kiểm ở đúng tầng native.
- [ ] StoreKit fake chỉ kiểm logic/UI; store verification/refund/restore cần StoreKit Testing/sandbox và backend contract.
- [ ] Multi-scene/account switch không bị callback cũ tác động nhầm.
- [ ] SwiftUI view tests kiểm state/accessibility, không mock `body` recomposition count.

### 22.4. HTTP, backend và offline-first

- [ ] Contract request có stable operation ID, expected revision và tenant/account scope theo API.
- [ ] HTTP 200/401/403/409/429/503, timeout, malformed JSON và payload size được test riêng khi áp dụng.
- [ ] Lỗi 401 không bị gộp thành 403, và hai lỗi không được coi là 503.
- [ ] MockWebServer/URLProtocol test **phần mã hóa request/giải mã response thật**, không chỉ typed stub.
- [ ] Backend sandbox có test authorization user B đối với data user A, không tin client tenant ID.
- [ ] Backend xử lý duplicate operation ID idempotently trong cùng account/tenant.
- [ ] Fault injection **commit rồi mất ACK** chứng minh retry không gây duplicate side effects.
- [ ] Response rev cũ đến muộn không ghi đè rev mới, kể cả account switch.
- [ ] Local staging và outbox insert atomic; DB failure giữa hai bước rollback.
- [ ] Outbox sống qua process recreation theo contract.
- [ ] Retry giữ operation ID và tôn trọng WorkManager/BGTaskScheduler execution constraints.
- [ ] Không dùng fakes để tuyên bố server API, native permission hoặc file-grant đã được kiểm.

### 22.5. Dữ liệu kiểm thử, bảo mật và CI

- [ ] Fixture synthetic, có clock/seed/IDs rõ, không dùng tài khoản/PII/token production.
- [ ] Test backend resources có namespace theo `runId/workerId/testCaseId` và ownership rõ.
- [ ] Test fake/stub/spy/clock/DI graph được tạo mới/reset mỗi lần chạy.
- [ ] Có cleanup cho Room/file/cache/Task/Flow/WorkManager/test server/client sessions.
- [ ] Backend fixture cleanup idempotent, có TTL janitor khi CI crash.
- [ ] Test order đảo hoặc chạy parallel không làm đổi logic result.
- [ ] Snapshot/test failure logs không chứa signed JWT/JWS, bearer token, địa chỉ hoặc ảnh nhạy cảm.
- [ ] Không có test-only API credentials trong APK/IPA phát hành.
- [ ] Mọi sandbox network test đều dùng endpoint allowlisted, không gọi production ngoài dự kiến.
- [ ] Test kết thúc với state CLEAN/cleanup result rõ, không chỉ có assertion PASS.

### 22.6. Bảng quyết định nhanh

| Câu hỏi | Công cụ nên chọn |
| --- | --- |
| Nếu backend trả `Conflict(8)`, local xử lý gì? | Stub gateway + use case thật + fake local state. |
| Retry có dùng cùng operation ID? | Recording spy + deterministic response sequence. |
| Lời gọi notification có xảy ra đúng một lần? | Mock/spy tại notification boundary nếu là requirement. |
| Hàm `canSubmit` có đúng không? | Direct pure-function unit test, không double. |
| SQL transaction có rollback? | Room/SQLite/Core Data integration. |
| Retrofit/URLSession có encode đúng? | MockWebServer/URLProtocol + adapter thật. |
| Server có từ chối tenant khác? | Backend auth test với sandbox account khác. |
| App có sync được khi thực sự offline? | Device E2E/fault injection, work scheduler test. |
| App nhận transaction mua hàng thật? | StoreKit Testing / Play Billing test + backend verification. |
| API/SDK đổi schema liệu client có vỡ? | Contract tests và versioned fixtures. |

### 22.7. Checklist release coverage

Trước phát hành Android/iOS, nhóm nên có:

1. **Unit suite** chạy nhanh, dùng fake/stub/spy/mock có chủ đích, không network thật.
2. **Adapter suite** chạy Room/SQLite và Core Data/SwiftData thật; HTTP test server có response scripts.
3. **Backend contract suite** cho authentication, authorization, idempotency, revision, tenant isolation.
4. **Device suite** cho những đường quan trọng: offline reconnect, background/lifecycle, permissions, file access, app restart.
5. **Security/privacy checks** tránh leak token và kiểm account switch/late callbacks.
6. **CI isolation/cleanup** giúp rerun/parallel không dựa test khác.
7. **SDK compatibility checks** khi cập nhật AndroidX/Kotlin, Swift/iOS, StoreKit hoặc Billing Library.
8. **Coverage report giải thích giới hạn**: được test bằng double gì và còn dependency thực nào chưa xác minh.

Nếu suite có rất nhiều mocked interactions nhưng **không có test HTTP serializer, DB transaction hay backend auth**, chất lượng chưa đủ chỉ vì test count/coverage percentage cao.

### 22.8. Kotlin Multiplatform, Flutter và React Native

Nếu đội dùng giải pháp đa nền tảng, **hợp đồng boundary vẫn cần thiết**:

- **Kotlin Multiplatform:** shared domain có thể dùng common interfaces/fake repositories, nhưng Android Room/WorkManager/Play Billing và iOS platform-specific adapters vẫn cần test native.
- **Flutter:** Dart repositories/services có thể fake/mock cho widget/unit tests; các plugin qua MethodChannel/platform APIs và permissions vẫn cần integration/device tests.
- **React Native:** Jest mocks có thể kiểm logic/components, nhưng TurboModules/native bridges, background work, Keychain/Keystore, notification và StoreKit/Play Billing không được coi là đã test nhờ JS mock.
- **Native Android/iOS:** có thể tận dụng các test double riêng nhưng vẫn cần contract thống nhất ở backend và data model.

Đánh giá công nghệ đa nền tảng không dựa vào câu “framework có mock library không” mà dựa vào **có thể đặt seam đúng chỗ và có test adapter/SDK thực hay không**.

### 22.9. Tài liệu tra cứu chính thức

Khi cập nhật thư viện hoặc deployment target, kiểm hướng dẫn hiện hành của framework và test trên SDK version thực tế của dự án. Tài liệu tham khảo:

- [Android Developers — Test your app](https://developer.android.com/training/testing)
- [Android Developers — Local unit tests](https://developer.android.com/training/testing/local-tests)
- [Android Developers — Instrumented tests](https://developer.android.com/training/testing/instrumented-tests)
- [Android Developers — Test and debug your Room database](https://developer.android.com/training/data-storage/room/testing-db)
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing)
- [Kotlin — kotlinx-coroutines-test](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/)
- [MockK — Kotlin mocking library](https://mockk.io/)
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/)
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest)
- [Apple Developer — URLProtocol](https://developer.apple.com/documentation/foundation/urlprotocol)
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession)
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata)
- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata)
- [Apple Developer — Background Tasks](https://developer.apple.com/documentation/backgroundtasks)
- [Apple Developer — StoreKit](https://developer.apple.com/documentation/storekit)

**Ghi nhớ:** **Fake** mô phỏng state với một implementation đơn giản; **stub** kiểm soát phản hồi; **spy** ghi nhận tương tác; **mock** xác minh các lời gọi theo hợp đồng; **dummy** chỉ chiếm chỗ khi phụ thuộc không được sử dụng. Đặt double ở **ranh giới phụ thuộc**, test **use case thật**, ưu tiên assertions về kết quả và side effects có ý nghĩa. Đừng mock toàn bộ database, HTTP và SDK rồi tưởng đã xác minh được rollback, schema, quyền hệ điều hành hoặc backend authorization. Kết hợp unit deterministic với **adapter integration, contract tests và E2E thiết bị**; dùng dữ liệu synthetic, cô lập tài khoản/tenant, và bảo đảm test dọn sạch. Với ứng dụng mobile offline-first, các bất biến quan trọng nhất là **operation ID không đổi khi retry, trạng thái local/outbox bền, phản hồi đến muộn không làm sai revision hoặc account, và server xử lý trùng một cách idempotent**.
