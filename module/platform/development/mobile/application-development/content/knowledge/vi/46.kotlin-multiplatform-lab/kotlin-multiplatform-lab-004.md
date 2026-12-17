# Chuyển kết quả đồng bộ từ Kotlin sang Swift và thống nhất cách biểu diễn lỗi có thể thử lại

## Bối cảnh và mục tiêu thực hành

Ứng dụng giả định **Kho Di Động** dùng Kotlin Multiplatform (KMP) để chia sẻ quy trình đồng bộ phiếu giữa Android và iOS. Phần nghiệp vụ, outbox và API client nằm trong `commonMain`; Android UI gọi shared use case từ Kotlin; iOS UI dùng SwiftUI và gọi shared framework. Khi đồng bộ, service có thể hoàn tất toàn bộ, hoàn tất một phần, thất bại tạm thời, cần người dùng hành động hoặc bị hủy.

Vấn đề thường gặp là Kotlin trả về một `Throwable` hoặc `Result` khó dùng trực tiếp ở Swift, còn iOS tự diễn giải HTTP status và tạo một kiểu lỗi khác. Kết quả là Android retry một cách, iOS retry cách khác; lỗi xác thực bị retry vô hạn; lỗi mạng tạo operation trùng; hoặc Swift hiển thị thông báo không đúng với trạng thái nghiệp vụ.

Bài **“Chuyển kết quả đồng bộ từ Kotlin sang Swift và thống nhất cách biểu diễn lỗi có thể thử lại”** thuộc chương **Kotlin Multiplatform thực hành**, trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ offline và tác vụ nền. Bài này thực hành thiết kế contract Kotlin/Swift, chuyển kết quả qua ranh giới KMP và xây retry policy có kiểm soát. Không có ghi chú đặc biệt bổ sung. Tên app, dữ liệu và các số liệu trong bài là giả định học tập.

### Kết quả học tập

Sau bài, học viên có thể:

1. Phân biệt kết quả nghiệp vụ, lỗi hạ tầng, lỗi lập trình và cancellation.
2. Thiết kế `SyncOutcome` trong `commonMain` với các trạng thái completed/partial/failed/cancelled.
3. Chuẩn hóa failure code và retry directive thay vì truyền raw exception sang Swift.
4. Tạo DTO công khai ổn định, dễ tiêu thụ qua Kotlin/Native interop.
5. Ánh xạ DTO sang Swift `enum`/`struct` và xử lý trong SwiftUI.
6. Xây retry policy có exponential backoff, jitter, `Retry-After` và retry budget.
7. Giữ stable operation ID, account scope và idempotency khi retry.
8. Hủy coroutine đúng cách khi Swift `Task` bị cancel hoặc user rời màn hình.
9. Viết contract, unit, interop, integration và process-recovery tests.
10. Phân biệt lỗi cần tự retry với lỗi cần đăng nhập, cấp quyền, xử lý conflict hoặc sửa dữ liệu.

**Nguyên tắc:** **Kotlin sở hữu quy tắc đồng bộ và phân loại lỗi; Swift sở hữu cách trình bày và tương tác người dùng.** Hai phía dùng chung một contract có version, failure code và retry semantics. Swift không tự suy đoán retryability từ chuỗi exception hoặc HTTP status.

## 1. Mô hình bài lab

### 1.1. Luồng đồng bộ

Một lần đồng bộ có thể:

- Upload các operation đang chờ trong local outbox.
- Nhận server acknowledgement và cập nhật trạng thái local.
- Bỏ qua operation đã được server xử lý trước đó.
- Ghi nhận một số operation bị trì hoãn vì mạng, giới hạn tốc độ hoặc yêu cầu xác thực.
- Trả kết quả tổng hợp về UI.

Luồng kiến trúc:

```mermaid
flowchart TB
    UI["SwiftUI screen / ViewModel"]
    AD["Swift Sync Adapter"]
    DTO["Stable KMP result DTO"]
    F["Kotlin Sync Facade"]
    UC["commonMain Sync Use Case"]
    OUT["Outbox / Repository"]
    API["Remote API"]
    UI --> AD
    AD --> DTO
    DTO --> F
    F --> UC
    UC --> OUT
    OUT --> API
    API --> OUT
    OUT --> UC
    UC --> F
    F --> DTO
    DTO --> AD
    AD --> UI
```

Sơ đồ cho thấy đường đi của request và response. DTO là ranh giới công khai; các kiểu nội bộ của coroutine, HTTP client, database hoặc exception không cần đi qua Swift boundary.

### 1.2. Dữ liệu giả định

Một lần sync có `accountId`, `requestId` và một tập operation có `operationId` ổn định. Kết quả tổng hợp:

| Trường hợp | Ví dụ |
|---|---|
| Completed | 12 operation được xác nhận, 0 còn chờ |
| Partial | 9 operation được xác nhận, 3 operation bị trì hoãn |
| Failed | Không thể bắt đầu vì mạng không khả dụng |
| Needs action | Access token hết hạn hoặc user chưa cấp quyền |
| Cancelled | User rời màn hình và hủy thao tác |

Đây là các ví dụ độc lập; không cộng số operation giữa các dòng. `requestId` dùng để trace một lần chạy; `operationId` dùng để bảo đảm một nghiệp vụ không bị ghi hai lần.

### 1.3. Điều kiện hoàn thành lab

- Kotlin domain model phân biệt rõ outcome và failure.
- Swift nhận DTO và ánh xạ về model native có type.
- Lỗi tạm thời chỉ retry theo policy.
- Lỗi cần hành động không bị retry tự động.
- Cancellation không bị biến thành lỗi mạng.
- Retry dùng lại operation ID và không tạo duplicate.
- Các test chính chạy được trên common code và iOS boundary.

## 2. Phân biệt outcome, failure và exception

### 2.1. Outcome là kết quả nghiệp vụ

Một sync có thể không phải thành công toàn bộ hoặc thất bại toàn bộ:

| Outcome | Ý nghĩa | UI thường làm gì |
|---|---|---|
| `COMPLETED` | Mọi operation trong scope đã có kết quả cuối | Hiển thị hoàn tất |
| `PARTIAL` | Một phần hoàn tất, một phần được giữ lại để xử lý | Hiển thị số đã đồng bộ và số còn chờ |
| `FAILED` | Không đạt được kết quả đồng bộ hữu ích | Hiển thị lỗi và hành động phù hợp |
| `CANCELLED` | Công việc bị hủy theo yêu cầu | Dừng progress, giữ operation chưa commit |

Không dùng `COMPLETED` khi chỉ mới gửi request; chỉ đánh dấu operation `SYNCED` sau khi có server acknowledgement hoặc reconciliation chứng minh server đã commit.

### 2.2. Failure là lỗi có thể mô tả bằng contract

Failure nên chứa:

- `code`: mã ổn định, không phụ thuộc ngôn ngữ thông báo.
- `retryMode`: cách xử lý tiếp theo.
- `retryAfterMillis`: thời điểm/thời lượng tối thiểu trước lần thử tiếp theo nếu server yêu cầu.
- `operationId`: operation liên quan, nếu xác định được.
- `correlationId`: mã trace để điều tra.
- `messageKey`: khóa localization, không phải câu thông báo thô từ server.

Không truyền raw `NSError.localizedDescription`, stack trace hoặc HTTP body lên UI làm contract nghiệp vụ.

### 2.3. Exception không phải failure contract

Phân biệt:

| Loại | Ví dụ | Xử lý |
|---|---|---|
| Expected domain failure | Validation failed, conflict | Trả typed failure |
| Transient infrastructure failure | Timeout, network unavailable, 503 | Có thể retry theo policy |
| User/action required | Login expired, permission denied | Yêu cầu hành động trước |
| Cancellation | Swift task/user cancel | Propagate cancellation |
| Unexpected/programming failure | Illegal state, invariant broken | Log diagnostics, surface safe unknown error |

Không bắt mọi `Throwable` rồi biến thành `NETWORK_ERROR`. Làm vậy che lỗi lập trình và khiến client retry một operation vốn không thể thành công.

### 2.4. Failure code và retry mode

Ví dụ bảng chuẩn hóa:

| Failure code | Retry mode | Điều kiện |
|---|---|---|
| `NETWORK_UNAVAILABLE` | `AFTER_DELAY` | Có kết nối lại, cùng operation ID |
| `TIMEOUT` | `AFTER_DELAY` | Operation idempotent, retry budget còn |
| `SERVER_UNAVAILABLE` | `AFTER_DELAY` | 5xx/transient service failure |
| `RATE_LIMITED` | `AFTER_DELAY` | Tôn trọng `Retry-After` |
| `AUTH_REQUIRED` | `AFTER_AUTH` | Refresh/login thành công rồi mới thử |
| `PERMISSION_REQUIRED` | `AFTER_USER_ACTION` | User cấp quyền/cấu hình cần thiết |
| `CONFLICT` | `AFTER_RECONCILIATION` | Fetch/merge hoặc user resolution |
| `VALIDATION_FAILED` | `NEVER` | Sửa payload/field trước |
| `UNSUPPORTED_VERSION` | `NEVER` | Cập nhật app/config hoặc tắt feature |
| `CANCELLED` | `NEVER` | Không tự khởi chạy lại do cancellation |
| `UNKNOWN` | `NEVER` | Điều tra và phân loại trước |

`retryable: Boolean` đơn lẻ thường không đủ: lỗi xác thực có thể thử lại sau khi đăng nhập, conflict có thể thử lại sau reconciliation, còn lỗi mạng có thể retry tự động sau delay. Dùng `retryMode` giúp cả Kotlin và Swift hiểu **điều kiện** retry, không chỉ có/không.

## 3. Thiết kế domain model trong commonMain

### 3.1. Enum cho failure và retry semantics

Ví dụ trong `shared/src/commonMain/kotlin/.../sync/SyncFailure.kt`:

```kotlin
enum class SyncFailureCode {
    NETWORK_UNAVAILABLE,
    TIMEOUT,
    SERVER_UNAVAILABLE,
    RATE_LIMITED,
    AUTH_REQUIRED,
    PERMISSION_REQUIRED,
    CONFLICT,
    VALIDATION_FAILED,
    UNSUPPORTED_VERSION,
    CANCELLED,
    UNKNOWN
}

enum class RetryMode {
    AFTER_DELAY,
    AFTER_AUTH,
    AFTER_USER_ACTION,
    AFTER_RECONCILIATION,
    NEVER
}

data class SyncFailure(
    val code: SyncFailureCode,
    val retryMode: RetryMode,
    val retryAfterMillis: Long? = null,
    val operationId: String? = null,
    val correlationId: String,
    val messageKey: String
)
```

`retryAfterMillis` trong ví dụ là **thời lượng chờ tính bằng milliseconds** kể từ lúc nhận failure. Nếu hệ thống dùng absolute timestamp, đổi tên thành `retryAtEpochMillis`; không dùng một field vừa là duration vừa là epoch time.

### 3.2. Outcome nội bộ

```kotlin
data class SyncSummary(
    val uploadedCount: Int,
    val skippedCount: Int,
    val deferredCount: Int
)

sealed interface SyncOutcome {
    data class Completed(
        val summary: SyncSummary
    ) : SyncOutcome

    data class Partial(
        val summary: SyncSummary,
        val primaryFailure: SyncFailure
    ) : SyncOutcome

    data class Failed(
        val failure: SyncFailure
    ) : SyncOutcome

    data object Cancelled : SyncOutcome
}
```

`Completed` có thể có `skippedCount` nếu server xác nhận operation đã được xử lý từ trước; skipped không đồng nghĩa lỗi. `Partial` cần một failure đại diện cho lý do chính; nếu nhiều operation có nhiều loại lỗi, lưu failure per-operation trong outbox/diagnostics và tổng hợp theo contract riêng, không nhồi toàn bộ chi tiết nhạy cảm vào một DTO.

### 3.3. Phân loại lỗi ở tầng repository

Repository chuyển lỗi transport thành domain failure:

```kotlin
sealed interface TransportFailure {
    data object NetworkUnavailable : TransportFailure
    data object TimedOut : TransportFailure
    data class Http(
        val statusCode: Int,
        val serverCode: String?,
        val retryAfterMillis: Long? = null
    ) : TransportFailure
    data object Unknown : TransportFailure
}

fun classifyTransportFailure(
    failure: TransportFailure,
    correlationId: String,
    operationId: String?
): SyncFailure {
    return when (failure) {
        TransportFailure.TimedOut -> SyncFailure(
            code = SyncFailureCode.TIMEOUT,
            retryMode = RetryMode.AFTER_DELAY,
            operationId = operationId,
            correlationId = correlationId,
            messageKey = "sync.error.timeout"
        )
        TransportFailure.NetworkUnavailable -> SyncFailure(
            code = SyncFailureCode.NETWORK_UNAVAILABLE,
            retryMode = RetryMode.AFTER_DELAY,
            operationId = operationId,
            correlationId = correlationId,
            messageKey = "sync.error.network"
        )
        is TransportFailure.Http -> when {
            failure.statusCode == 429 -> SyncFailure(
                code = SyncFailureCode.RATE_LIMITED,
                retryMode = RetryMode.AFTER_DELAY,
                retryAfterMillis = failure.retryAfterMillis,
                operationId = operationId,
                correlationId = correlationId,
                messageKey = "sync.error.rate_limited"
            )
            failure.statusCode in 500..599 -> SyncFailure(
                code = SyncFailureCode.SERVER_UNAVAILABLE,
                retryMode = RetryMode.AFTER_DELAY,
                retryAfterMillis = failure.retryAfterMillis,
                operationId = operationId,
                correlationId = correlationId,
                messageKey = "sync.error.server"
            )
            failure.statusCode == 401 &&
                failure.serverCode == "TOKEN_EXPIRED" -> SyncFailure(
                code = SyncFailureCode.AUTH_REQUIRED,
                retryMode = RetryMode.AFTER_AUTH,
                operationId = operationId,
                correlationId = correlationId,
                messageKey = "sync.error.auth"
            )
            failure.statusCode == 403 &&
                failure.serverCode == "USER_PERMISSION_REQUIRED" -> SyncFailure(
                code = SyncFailureCode.PERMISSION_REQUIRED,
                retryMode = RetryMode.AFTER_USER_ACTION,
                operationId = operationId,
                correlationId = correlationId,
                messageKey = "sync.error.permission"
            )
            failure.statusCode == 409 -> SyncFailure(
                code = SyncFailureCode.CONFLICT,
                retryMode = RetryMode.AFTER_RECONCILIATION,
                operationId = operationId,
                correlationId = correlationId,
                messageKey = "sync.error.conflict"
            )
            failure.statusCode in setOf(400, 422) &&
                failure.serverCode == "VALIDATION_FAILED" -> SyncFailure(
                code = SyncFailureCode.VALIDATION_FAILED,
                retryMode = RetryMode.NEVER,
                operationId = operationId,
                correlationId = correlationId,
                messageKey = "sync.error.validation"
            )
            else -> SyncFailure(
                code = SyncFailureCode.UNKNOWN,
                retryMode = RetryMode.NEVER,
                operationId = operationId,
                correlationId = correlationId,
                messageKey = "sync.error.unknown"
            )
        }
        TransportFailure.Unknown -> SyncFailure(
            code = SyncFailureCode.UNKNOWN,
            retryMode = RetryMode.NEVER,
            operationId = operationId,
            correlationId = correlationId,
            messageKey = "sync.error.unknown"
        )
    }
}
```

Đây là abstraction dùng chung. Android/iOS HTTP adapter chuyển exception native/engine-specific thành `TransportFailure`; common code không cần import `SocketTimeoutException`, `UnknownHostException` hoặc UIKit/Foundation networking errors. Header `Retry-After` được parse ở adapter và chuyển riêng thành duration đã validate; không để parser phụ thuộc platform lọt vào domain classifier.

### 3.4. HTTP status phải được phân loại theo semantics

Ví dụ policy:

| HTTP/transport signal | Domain interpretation gợi ý |
|---|---|
| DNS/offline/connection lost | `NETWORK_UNAVAILABLE` |
| Request timeout | `TIMEOUT` |
| 429 | `RATE_LIMITED`, đọc `Retry-After` |
| 500/502/503/504 | `SERVER_UNAVAILABLE` nếu endpoint semantics cho phép |
| 401 | `AUTH_REQUIRED` sau khi xác định token hết hạn/không hợp lệ |
| 403 | `PERMISSION_REQUIRED` hoặc forbidden terminal theo API contract |
| 409 | `CONFLICT`, cần reconciliation |
| 400/422 | `VALIDATION_FAILED` nếu response xác định lỗi input |
| 404 | Có thể là not found, stale reference hoặc endpoint mismatch; không mặc định retry |

HTTP status không tự nói hết nghiệp vụ. Ví dụ 404 với một receipt đã xóa không giống 404 do sai endpoint; 403 có thể là policy denied chứ không phải permission prompt; 401 có thể chỉ refresh token một lần. Phải dùng API contract và response code đã chuẩn hóa.

## 4. Thiết kế DTO ổn định cho Kotlin/Native boundary

### 4.1. Vì sao không expose toàn bộ domain model?

Sealed hierarchies, generic `Result`, Kotlin collections, inline/value classes, coroutine internals hoặc exception types có thể gây API khó dùng ở Swift và thay đổi generated Objective-C/Swift surface khi compiler/plugin đổi. Domain model có thể tiếp tục idiomatic Kotlin; public interop surface nên nhỏ và ổn định.

### 4.2. Public DTO phẳng

Ví dụ `SyncResultDto`:

```kotlin
class SyncResultDto(
    val statusCode: String,
    val uploadedCount: Int,
    val skippedCount: Int,
    val deferredCount: Int,
    val failureCode: String?,
    val retryModeCode: String,
    val retryAfterMillis: Long?,
    val operationId: String?,
    val correlationId: String,
    val messageKey: String?
)
```

Lý do dùng code dạng string ở boundary:

- Không phụ thuộc cách Kotlin enum/sealed class được export trong một version cụ thể.
- Swift có thể map unknown value về `.unknown` an toàn.
- Contract dễ versioning và test bằng generated framework.
- Public surface không lộ HTTP client/database/coroutine types.

Trade-off: string code không type-safe bằng enum trong Kotlin; vì vậy Kotlin domain vẫn dùng enum/sealed types, chỉ mapper mới chuyển thành string ở boundary. Không cho UI tự phát minh code mới.

### 4.3. Mapper từ domain outcome sang DTO

```kotlin
fun SyncOutcome.toDto(
    correlationId: String
): SyncResultDto = when (this) {
    is SyncOutcome.Completed -> SyncResultDto(
        statusCode = "COMPLETED",
        uploadedCount = summary.uploadedCount,
        skippedCount = summary.skippedCount,
        deferredCount = summary.deferredCount,
        failureCode = null,
        retryModeCode = "NEVER",
        retryAfterMillis = null,
        operationId = null,
        correlationId = correlationId,
        messageKey = null
    )
    is SyncOutcome.Partial -> SyncResultDto(
        statusCode = "PARTIAL",
        uploadedCount = summary.uploadedCount,
        skippedCount = summary.skippedCount,
        deferredCount = summary.deferredCount,
        failureCode = primaryFailure.code.name,
        retryModeCode = primaryFailure.retryMode.name,
        retryAfterMillis = primaryFailure.retryAfterMillis,
        operationId = primaryFailure.operationId,
        correlationId = primaryFailure.correlationId,
        messageKey = primaryFailure.messageKey
    )
    is SyncOutcome.Failed -> SyncResultDto(
        statusCode = "FAILED",
        uploadedCount = 0,
        skippedCount = 0,
        deferredCount = 0,
        failureCode = failure.code.name,
        retryModeCode = failure.retryMode.name,
        retryAfterMillis = failure.retryAfterMillis,
        operationId = failure.operationId,
        correlationId = failure.correlationId,
        messageKey = failure.messageKey
    )
    SyncOutcome.Cancelled -> SyncResultDto(
        statusCode = "CANCELLED",
        uploadedCount = 0,
        skippedCount = 0,
        deferredCount = 0,
        failureCode = "CANCELLED",
        retryModeCode = "NEVER",
        retryAfterMillis = null,
        operationId = null,
        correlationId = correlationId,
        messageKey = null
    )
}
```

Mapper nhận correlation ID tường minh để tránh global mutable state. Code trên minh họa mapping; điều chỉnh constructor/type theo project và generated framework.

`SyncOutcome.Cancelled` ở DTO chỉ dành cho trường hợp domain có một kết quả cancel bình thường được trả về. Khi coroutine bị Swift Task/user cancel, façade phải propagate `CancellationException` qua suspend boundary; không bắt cancellation rồi biến thành DTO `FAILED` hoặc `CANCELLED`.

### 4.4. Không biến cancellation thành FAILED

Kotlin coroutine cancellation là control flow. Nếu catch `CancellationException` rồi trả `FAILED/UNKNOWN`, SwiftUI có thể hiện banner lỗi dù user chỉ đóng màn hình; coroutine parent cũng mất khả năng cancel đúng cách.

Quy tắc:

```kotlin
import kotlinx.coroutines.CancellationException

try {
    performSync()
} catch (cancelled: CancellationException) {
    throw cancelled
} catch (known: ExpectedTransportException) {
    return mapExpectedFailure(known)
}
```

Unexpected exception cần được log với correlation ID và chuyển thành safe unknown result ở façade boundary nếu API contract yêu cầu; không log token/payload nhạy cảm. Không bắt `Throwable` bao trùm cancellation hoặc fatal runtime errors.

### 4.5. Public façade

```kotlin
interface SyncCancellationRegistry {
    fun cancel(requestId: String)
}

class SyncFacade(
    private val syncUseCase: SyncUseCase,
    private val cancellationRegistry: SyncCancellationRegistry
) {
    suspend fun synchronize(
        accountId: String,
        requestId: String
    ): SyncResultDto {
        require(accountId.isNotBlank())
        require(requestId.isNotBlank())

        val outcome = syncUseCase.execute(accountId, requestId)
        return outcome.toDto(correlationId = requestId)
    }

    fun cancel(requestId: String) {
        cancellationRegistry.cancel(requestId)
    }
}
```

Trong production, `SyncUseCase` cần đảm bảo cancellation propagate và phân loại known failures trước khi mapper chạy. `require` có thể ném `IllegalArgumentException`; nếu invalid input là expected user/domain error, hãy trả `VALIDATION_FAILED` thay vì để nó thành unexpected exception.

`SyncCancellationRegistry` là port minh họa để façade export một hàm cancel đồng bộ cho Swift. Implementation phải dùng registry an toàn với concurrency model của target, cancel đúng `Job` theo request ID và xử lý race giữa register/cancel/finish. Không dùng một biến global `Job` cho mọi sync.

Nếu cancel đến trước khi job được register, registry cần nhớ cancellation request hoặc dùng handshake để job mới không chạy tiếp. Hàm cancel phải idempotent; gọi hai lần cùng request ID không được tạo callback/result thứ hai.

### 4.6. Ranh giới expected failure và unexpected exception

Quy ước cho façade:

- Expected failure đã phân loại: trả `SyncResultDto` với status/failure/retry mode.
- Coroutine cancellation: rethrow `CancellationException`.
- Unexpected exception: ghi diagnostic an toàn với correlation ID; nếu public API yêu cầu không throw, map thành `UNKNOWN/NEVER` ở một lớp boundary có log/alert.
- Programmer error/invariant violation: không âm thầm retry; giữ đủ diagnostics để phát hiện defect.

Không vừa trả `FAILED` vừa ném exception cho cùng một failure. Chọn một biểu diễn nhất quán để Swift không xử lý hai lần.

## 5. Ánh xạ DTO sang kiểu lỗi Swift

### 5.1. Swift model không phụ thuộc generated Kotlin types

Trong iOS target, tạo native model:

```swift
enum SyncRetryMode: Equatable {
    case afterDelay
    case afterAuth
    case afterUserAction
    case afterReconciliation
    case never
}

enum SyncFailureCode: String, Equatable {
    case networkUnavailable = "NETWORK_UNAVAILABLE"
    case timeout = "TIMEOUT"
    case serverUnavailable = "SERVER_UNAVAILABLE"
    case rateLimited = "RATE_LIMITED"
    case authRequired = "AUTH_REQUIRED"
    case permissionRequired = "PERMISSION_REQUIRED"
    case conflict = "CONFLICT"
    case validationFailed = "VALIDATION_FAILED"
    case unsupportedVersion = "UNSUPPORTED_VERSION"
    case cancelled = "CANCELLED"
    case unknown = "UNKNOWN"
}

struct SyncFailure {
    let code: SyncFailureCode
    let retryMode: SyncRetryMode
    let retryAfter: TimeInterval?
    let operationId: String?
    let correlationId: String
    let messageKey: String?
}

struct SyncSummary {
    let uploaded: Int
    let skipped: Int
    let deferred: Int
}

enum SyncOutcome {
    case completed(SyncSummary)
    case partial(SyncSummary, SyncFailure)
    case failed(SyncFailure)
    case cancelled
}
```

Swift model không cần giữ `KotlinThrowable`, Ktor response hoặc Kotlin coroutine object. UI dùng `SyncOutcome`; adapter là nơi duy nhất biết generated DTO.

### 5.2. Map retry mode một cách fail-safe

```swift
func mapRetryMode(_ raw: String) -> SyncRetryMode {
    switch raw {
    case "AFTER_DELAY":
        return .afterDelay
    case "AFTER_AUTH":
        return .afterAuth
    case "AFTER_USER_ACTION":
        return .afterUserAction
    case "AFTER_RECONCILIATION":
        return .afterReconciliation
    case "NEVER":
        return .never
    default:
        // Unknown future values must not trigger blind retries.
        return .never
    }
}

func mapFailureCode(_ raw: String?) -> SyncFailureCode {
    guard let raw else { return .unknown }
    return SyncFailureCode(rawValue: raw) ?? .unknown
}
```

Nếu server/Kotlin thêm code mới mà app Swift cũ chưa biết, app phải giữ hành vi an toàn: hiển thị thông báo chung, ghi diagnostic code đã redact và **không tự retry**. Không suy ra `AFTER_DELAY` từ tên code hoặc HTTP status ở Swift.

### 5.3. Map kết quả tổng hợp

Đoạn dưới nhận các scalar fields từ DTO được generated framework export. Tên module/class/property và kiểu số cụ thể có thể khác theo Kotlin compiler, framework configuration và Swift import; kiểm header/generated API của chính project:

```swift
func mapSyncResult(
    statusCode: String,
    uploadedCount: Int,
    skippedCount: Int,
    deferredCount: Int,
    failureCode: String?,
    retryModeCode: String,
    retryAfterMillis: Int64?,
    operationId: String?,
    correlationId: String,
    messageKey: String?
) -> SyncOutcome {
    let summary = SyncSummary(
        uploaded: uploadedCount,
        skipped: skippedCount,
        deferred: deferredCount
    )

    let failure = SyncFailure(
        code: mapFailureCode(failureCode),
        retryMode: mapRetryMode(retryModeCode),
        retryAfter: retryAfterMillis.map {
            TimeInterval($0) / 1_000
        },
        operationId: operationId,
        correlationId: correlationId,
        messageKey: messageKey
    )

    switch statusCode {
    case "COMPLETED":
        return .completed(summary)
    case "PARTIAL":
        return .partial(summary, failure)
    case "FAILED":
        return .failed(failure)
    case "CANCELLED":
        return .cancelled
    default:
        return .failed(
            SyncFailure(
                code: .unknown,
                retryMode: .never,
                retryAfter: nil,
                operationId: operationId,
                correlationId: correlationId,
                messageKey: "sync.error.unknown"
            )
        )
    }
}
```

`retryAfterMillis` ở đây là duration; Swift đổi sang `TimeInterval` theo giây. Nếu contract thực tế đổi sang absolute epoch time, phải đổi tên field và mapping, không tái sử dụng phép chia duration này.

### 5.4. SwiftUI hiển thị outcome

Ví dụ enum UI mà ViewModel dùng:

```swift
enum SyncScreenState {
    case idle
    case running
    case completed(Int)
    case partial(
        uploaded: Int,
        deferred: Int,
        messageKey: String?
    )
    case failed(SyncFailure)
}
```

```swift
// Method inside the app's existing @MainActor ObservableObject.
func apply(_ outcome: SyncOutcome) {
    switch outcome {
    case .completed(let summary):
        state = .completed(summary.uploaded)
    case .partial(let summary, let failure):
        state = .partial(
            uploaded: summary.uploaded,
            deferred: summary.deferred,
            messageKey: failure.messageKey
        )
    case .failed(let failure):
        state = .failed(failure)
    case .cancelled:
        state = .idle
    }
}
```

`SyncScreenState` là enum UI do app định nghĩa. ViewModel không quyết định retry bằng cách tìm chữ “network” trong message; nó nhận `retryMode` và giao policy cho sync coordinator.

### 5.5. Thông báo cho người dùng không lấy từ server raw text

`messageKey` chỉ là localization key do shared contract trả về. Swift map key đã biết sang localized string:

| Message key | Thông báo gợi ý |
|---|---|
| `sync.error.network` | Không có kết nối. Phiếu vẫn được lưu để đồng bộ sau. |
| `sync.error.timeout` | Máy chủ phản hồi chậm. Ứng dụng sẽ thử lại theo lịch. |
| `sync.error.rate_limited` | Máy chủ đang giới hạn yêu cầu. Vui lòng chờ trước lần thử tiếp theo. |
| `sync.error.auth` | Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục. |
| `sync.error.permission` | Cần cấp quyền phù hợp để tiếp tục thao tác. |
| `sync.error.conflict` | Dữ liệu đã thay đổi. Cần tải lại hoặc giải quyết xung đột. |
| `sync.error.validation` | Một số thông tin chưa hợp lệ. Kiểm tra phiếu trước khi đồng bộ. |

Không hiển thị stack trace, URL nội bộ, raw server body, token hoặc thông tin định danh thiết bị trong alert.

## 6. Gọi suspend API từ Swift

### 6.1. Hiểu generated API trước khi viết adapter

Kotlin/Native framework export và Swift interop thay đổi theo Kotlin version, export mode và build configuration. Một `suspend fun` có thể được import dưới dạng completion-handler API trong Objective-C interop; các lựa chọn Swift export hoặc thư viện interop có thể tạo bề mặt khác. Vì vậy:

1. Build shared framework của project.
2. Mở generated header/Swift interface.
3. Kiểm tên method, optionality, numeric types và error callback.
4. Viết một adapter duy nhất che khác biệt generated API.
5. Không để SwiftUI/ViewModel phụ thuộc trực tiếp vào generated method signature.

Không giả định mọi KMP project đều import suspend function như cùng một `async throws` signature.

### 6.1.1. Chuyển generated DTO thành Swift domain model

Ví dụ pseudocode ở adapter; numeric conversion và optional boxing phải điều chỉnh theo generated header thực tế:

```swift
func mapGeneratedDto(_ dto: SharedSyncResultDto) -> SyncOutcome {
    return mapSyncResult(
        statusCode: dto.statusCode,
        uploadedCount: Int(dto.uploadedCount),
        skippedCount: Int(dto.skippedCount),
        deferredCount: Int(dto.deferredCount),
        failureCode: dto.failureCode,
        retryModeCode: dto.retryModeCode,
        retryAfterMillis: dto.retryAfterMillis,
        operationId: dto.operationId,
        correlationId: dto.correlationId,
        messageKey: dto.messageKey
    )
}
```

Đoạn trên thể hiện mapping fields, không cam kết rằng mọi generated framework đều expose `Int`, `Int32`, `Int64` hoặc nullable numbers cùng một cách. Xem generated interface; viết conversion tường minh và test boundary với giá trị lớn/null.

### 6.2. Adapter Swift với completion handler

Ví dụ sau minh họa dạng Objective-C completion-handler import. Thay `SharedSyncFacade` và `SharedSyncResultDto` bằng tên thật trong generated framework:

```swift
enum SyncBridgeError: Error {
    case emptyResponse
}

final class SyncBridgeAdapter {
    private let facade: SharedSyncFacade
    private let isSharedCancellation: (Error) -> Bool

    init(
        facade: SharedSyncFacade,
        isSharedCancellation: @escaping (Error) -> Bool
    ) {
        self.facade = facade
        self.isSharedCancellation = isSharedCancellation
    }

    func synchronize(
        accountId: String,
        requestId: String
    ) async throws -> SharedSyncResultDto {
        try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation {
                continuation in
                facade.synchronize(
                    accountId: accountId,
                    requestId: requestId
                ) { result, error in
                    if let error {
                        if isSharedCancellation(error) {
                            continuation.resume(
                                throwing: CancellationError()
                            )
                        } else {
                            continuation.resume(throwing: error)
                        }
                    } else if let result {
                        continuation.resume(returning: result)
                    } else {
                        continuation.resume(
                            throwing: SyncBridgeError.emptyResponse
                        )
                    }
                }
            }
        } onCancel: {
            facade.cancel(requestId: requestId)
        }
    }
}
```

Đây là **mẫu adapter**: nó giả định façade có `cancel(requestId:)` và callback completion đúng một lần. Generated selector có thể khác; nếu project dùng Swift async interop trực tiếp, adapter chỉ cần `try await facade.synchronize(...)` và giữ cùng mapping phía trên.

Tham số `isSharedCancellation` phải nhận diện cancellation theo error domain/code ổn định mà generated framework của project thực sự phát ra; không kiểm tra `localizedDescription`. Adapter chuyển lỗi cancellation đó thành Swift `CancellationError`, nhờ vậy `catch is CancellationError` trong ViewModel hoạt động đúng. Kiểm tra mapping này bằng một iOS integration test trên framework đã build.

### 6.3. Cancellation phải đi tới coroutine

Một Swift `Task.cancel()` không tự động dừng mọi Kotlin coroutine nếu bridge không nối cancellation. Public façade cần có cơ chế:

- Mỗi request có ID ổn định trong phạm vi lần chạy.
- Kotlin giữ mapping request ID → coroutine `Job`.
- `cancel(requestId)` cancel đúng job đang chạy.
- `CancellationException` được rethrow qua suspend boundary.
- Outbox record vẫn còn nếu server chưa commit/ack.
- Callback/continuation chỉ được complete một lần.

Nếu adapter không thể cancel coroutine, không được tuyên bố cancellation end-to-end; có thể chỉ ngừng chờ UI trong khi native/shared work vẫn chạy. Khi đó phải có owner và cleanup policy cho công việc tiếp tục.

Một implementation KMP có thể giữ request ID → `Job` trong registry được bảo vệ bằng mutex/lock phù hợp với concurrency model của project. Khi Swift gọi `cancel(requestId:)`, registry tìm đúng job và cancel; khi job kết thúc, xóa entry trong `finally`. Không dùng một global `Job` duy nhất nếu nhiều account/sync requests có thể chạy độc lập.

### 6.4. SwiftUI ViewModel quản lý Task

```swift
@MainActor
final class SyncViewModel: ObservableObject {
    @Published private(set) var state: SyncScreenState = .idle

    private let adapter: SyncBridgeAdapter
    private var activeTask: Task<Void, Never>?

    init(adapter: SyncBridgeAdapter) {
        self.adapter = adapter
    }

    func start(accountId: String, requestId: String) {
        guard activeTask == nil else { return }
        state = .running

        activeTask = Task {
            defer { activeTask = nil }
            do {
                let dto = try await adapter.synchronize(
                    accountId: accountId,
                    requestId: requestId
                )
                let outcome = mapGeneratedDto(dto)
                apply(outcome)
            } catch is CancellationError {
                state = .idle
            } catch {
                state = .failed(
                    SyncFailure(
                        code: .unknown,
                        retryMode: .never,
                        retryAfter: nil,
                        operationId: nil,
                        correlationId: requestId,
                        messageKey: "sync.error.unknown"
                    )
                )
            }
        }
    }

    func cancel() {
        activeTask?.cancel()
    }
}
```

`mapGeneratedDto` chuyển generated fields sang `mapSyncResult`. ViewModel chỉ quản lý UI state; retry schedule nên do sync coordinator/outbox worker quản lý để không phụ thuộc screen đang mở.

### 6.5. Không để screen lifecycle quyết định durability

User đóng SwiftUI screen không có nghĩa sync operation đã commit hoặc phải xóa pending record. Phân biệt:

- Cancel UI observation: View không còn chờ kết quả.
- Cancel in-flight request: coroutine/job được yêu cầu dừng.
- Cancel business operation: chỉ khi domain/API cho phép hủy.
- Persisted outbox operation: tiếp tục tồn tại cho lần reconciliation/retry sau.

Nếu sync cần tiếp tục khi app background, dùng scheduler/background mechanism phù hợp với iOS/Android; không dựa vào một SwiftUI `Task` hoặc view model để bảo đảm công việc chạy xuyên process termination.

## 7. Thiết kế retry policy dùng chung

### 7.1. Retry là quyết định có điều kiện

Một failure chỉ được tự retry nếu đồng thời thỏa:

1. Failure có `RetryMode.AFTER_DELAY`.
2. Operation có thể retry an toàn (idempotency key ổn định hoặc server hỗ trợ idempotency).
3. Account/session còn hợp lệ.
4. Retry budget và giới hạn thời gian còn.
5. Không có conflict hoặc user action đang chờ.
6. Outbox record vẫn tồn tại và trạng thái chưa được xác nhận `SYNCED`.

Nếu thiếu một điều kiện, giữ operation ở trạng thái phù hợp và đợi hành động/reconciliation. Không retry mọi exception.

### 7.2. Exponential backoff

Backoff tăng dần để tránh gửi liên tục khi server hoặc mạng đang gặp sự cố:

\[
d_n=\min(d_{\max},d_0\times2^{n-1})
\]

Trong đó:

- `d₀`: delay cơ sở.
- `n`: số lần thử, bắt đầu từ 1.
- `dmax`: delay local tối đa.
- Jitter ngẫu nhiên giúp các thiết bị không retry đồng loạt.

Ví dụ giáo dục với base 2 giây, cap 5 phút, trước jitter:

| Attempt | Delay local |
|---:|---:|
| 1 | 2 giây |
| 2 | 4 giây |
| 3 | 8 giây |
| 4 | 16 giây |
| 5 | 32 giây |
| 6 | 64 giây |

Đây là cấu hình minh họa, không phải giá trị bắt buộc cho mọi API. Chọn base/cap/retry budget theo SLO, rate limits và loại operation.

### 7.3. Jitter và Retry-After

Một cách đơn giản là multiplicative jitter quanh delay local:

\[
d_{\text{local}}=\operatorname{random}(0.5d_n,1.5d_n)
\]

Nếu server trả `Retry-After`, parse ở network adapter thành duration milliseconds hoặc absolute instant rõ ràng. Trong bài, `retryAfterMillis` là **duration**:

\[
d_{\text{scheduled}}=\max(d_{\text{local}},d_{\text{server-minimum}})
\]

Không retry sớm hơn server minimum. Nếu thời gian server yêu cầu vượt retry horizon của app, persist lịch và đợi; không ép xuống cap local rồi gửi sớm. Có thể thêm positive jitter sau server minimum để phân tán tải, miễn không chạy sớm hơn mức server cho phép.

### 7.4. Kotlin implementation của backoff

Đưa random source vào tham số để test deterministic:

```kotlin
fun calculateRetryDelayMillis(
    attempt: Int,
    serverMinimumMillis: Long?,
    randomUnit: Double,
    baseMillis: Long = 2_000,
    capMillis: Long = 5 * 60_000
): Long {
    require(attempt >= 1)
    require(baseMillis > 0)
    require(capMillis >= baseMillis)
    require(randomUnit >= 0.0 && randomUnit < 1.0)
    require(serverMinimumMillis == null || serverMinimumMillis >= 0)

    var exponential = baseMillis
    repeat((attempt - 1).coerceAtMost(20)) {
        exponential = if (exponential > capMillis / 2) {
            capMillis
        } else {
            (exponential * 2).coerceAtMost(capMillis)
        }
    }

    val jitterFactor = 0.5 + randomUnit
    val localDelay = (exponential * jitterFactor)
        .toLong()
        .coerceAtLeast(0)
        .coerceAtMost(capMillis)

    return maxOf(localDelay, serverMinimumMillis ?: 0L)
}
```

`randomUnit` nằm trong [0, 1); production truyền từ random generator của common code. Test truyền các giá trị cố định như 0.0, 0.5 và 0.999. Hàm này giả định server minimum đã được parse/validate không âm.

### 7.5. Retry coordinator theo retry mode

```kotlin
sealed interface RetryDecision {
    data class ScheduleAfter(
        val delayMillis: Long
    ) : RetryDecision

    data object RefreshAuthentication : RetryDecision
    data object WaitForUserAction : RetryDecision
    data object ReconcileConflict : RetryDecision
    data object DoNotRetry : RetryDecision
}

fun decideRetry(
    failure: SyncFailure,
    attempt: Int,
    randomUnit: Double,
    serverMinimumMillis: Long?
): RetryDecision {
    return when (failure.retryMode) {
        RetryMode.AFTER_DELAY -> {
            val delay = calculateRetryDelayMillis(
                attempt = attempt,
                serverMinimumMillis = serverMinimumMillis
                    ?: failure.retryAfterMillis,
                randomUnit = randomUnit
            )
            RetryDecision.ScheduleAfter(delay)
        }
        RetryMode.AFTER_AUTH ->
            RetryDecision.RefreshAuthentication
        RetryMode.AFTER_USER_ACTION ->
            RetryDecision.WaitForUserAction
        RetryMode.AFTER_RECONCILIATION ->
            RetryDecision.ReconcileConflict
        RetryMode.NEVER ->
            RetryDecision.DoNotRetry
    }
}
```

Coordinator thực tế còn kiểm attempt budget, app/account state và idempotency trước khi schedule. Nếu hết budget, giữ operation pending/deferred và chuyển sang scheduler/đợi policy tiếp theo; không xóa operation.

### 7.6. Retry budget và giới hạn

Một policy có thể có:

- Max attempts trong một foreground session.
- Max retry age cho từng loại operation.
- Max concurrent syncs theo account.
- Per-endpoint/per-account rate limit.
- Circuit breaker khi server liên tục lỗi.
- Network constraints cho background scheduling.

Không hard-code “retry mãi mãi” trong ViewModel. Persist attempt count/next eligible time nếu retry qua process death; tránh reset attempt count mỗi lần app mở.

## 8. Idempotency và outbox: điều kiện để retry an toàn

### 8.1. Stable operation ID

Khi user tạo một nghiệp vụ, sinh ID một lần và lưu cùng payload:

```kotlin
data class PendingOperation(
    val operationId: String,
    val accountId: String,
    val payload: String,
    val payloadHash: String,
    val attemptCount: Int,
    val nextAttemptAtEpochMillis: Long?,
    val status: OperationStatus
)
```

Khi timeout xảy ra, client không biết chắc server chưa commit. Vì vậy retry phải dùng cùng (accountId, operationId) và cùng logical payload. Nếu nội dung nghiệp vụ thay đổi, đó là operation mới hoặc một update có version/command riêng, không tái sử dụng key với payload khác.

### 8.2. State machine cho operation

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_FLIGHT: eligible and claimed
    IN_FLIGHT --> SYNCED: server ACK/reconciliation confirms
    IN_FLIGHT --> PENDING: transient failure + scheduled retry
    IN_FLIGHT --> NEEDS_ACTION: auth/permission/user action
    IN_FLIGHT --> CONFLICT: reconciliation required
    IN_FLIGHT --> FAILED_FINAL: terminal validation/policy error
    NEEDS_ACTION --> PENDING: prerequisite satisfied
    CONFLICT --> PENDING: resolved and revalidated
    FAILED_FINAL --> PENDING: explicit corrected/new operation
```

Không chuyển `IN_FLIGHT` thành `SYNCED` chỉ vì request đã được gửi hoặc socket đã đóng bình thường. Cần server acknowledgement hoặc reconciliation. Khi app bị kill, operation `IN_FLIGHT` quá hạn phải được reconcile trước khi gửi lại.

### 8.3. Account isolation

Mỗi operation phải gắn với account owner đã xác thực. Khi user logout hoặc đổi account:

- Không gửi operation của account A bằng token account B.
- Giữ queue A trong storage scope được bảo vệ hoặc xử lý theo retention policy.
- Khi login lại A, reconcile operation theo ID cũ.
- Không copy operation sang account khác.
- Kiểm authorization ở server, không tin `accountId` do Swift UI truyền.

### 8.4. Partial sync

Nếu một batch có 20 operations, 15 được server xác nhận và 5 bị rate limit:

- 15 operation chuyển `SYNCED`.
- 5 operation giữ `PENDING` với cùng IDs.
- Batch trả `PARTIAL`, `uploadedCount=15`, `deferredCount=5`, `retryMode=AFTER_DELAY`.
- Lần sau chỉ claim 5 operation còn lại.

Không rollback 15 operation đã commit chỉ vì 5 operation còn lại thất bại. Không gửi lại 15 operation đã `SYNCED` trừ khi server protocol yêu cầu reconciliation bằng cùng idempotency key.

### 8.5. Retry-After parsing

HTTP `Retry-After` thường có thể biểu diễn bằng số giây hoặc HTTP-date. Parse ở transport layer:

1. Đọc header từ response.
2. Nếu là delta seconds, đổi sang milliseconds.
3. Nếu là HTTP-date, parse theo UTC và tính duration so với clock hiện tại.
4. Reject giá trị âm/overflow/không hợp lệ.
5. Nếu không parse được, dùng local backoff.
6. Đưa giá trị đã chuẩn hóa vào `retryAfterMillis`; không chuyển raw header xuống Swift.

Đảm bảo test clock skew và timezone; HTTP-date là thời điểm UTC, không phải local wall-clock string.

## 9. Phân chia trách nhiệm giữa commonMain và iOS

### 9.1. commonMain sở hữu semantics

Common code nên quyết định:

- Domain outcome completed/partial/failed.
- Failure code và retry mode.
- Idempotency, operation state và reconciliation.
- Retry backoff policy và retry budget logic dùng chung.
- Error mapping từ transport abstraction sang domain failure.
- Contract version và message keys.

### 9.2. iOS/Swift sở hữu platform integration và UX

iOS layer thường đảm nhiệm:

- Gọi shared façade và bridge async/callback.
- SwiftUI state, progress, accessibility và localization.
- Authentication UI/user re-login flow.
- Permission/settings UI khi có native capability.
- Background task scheduling theo policy iOS.
- Mapping generated KMP DTO sang Swift model.
- Cancellation bridge nếu feature hỗ trợ cancel.

Không để Swift tự parse Ktor exception hoặc tự retry 5xx khác với Android. Không để commonMain import UIKit hoặc gọi SwiftUI.

### 9.3. Android cũng dùng cùng contract

Android UI có thể map cùng DTO hoặc dùng domain `SyncOutcome` trực tiếp. Dù hai UI khác nhau, failure code và retry mode phải giống nhau. Nếu Android và iOS cần hành vi khác vì OS scheduler, khác biệt nằm ở **thời điểm thực thi**, không làm thay đổi ý nghĩa domain failure.

### 9.4. Versioning contract

Khi thêm failure code:

- Thêm vào Kotlin domain enum.
- Thêm mapper sang string code.
- Cập nhật Swift mapping và localization.
- Cập nhật Android mapping/UX.
- Thêm test unknown-code fallback cho app cũ.
- Không đổi meaning của code hiện hữu.

Nếu app cũ gặp code mới, phải fallback `.unknown` + `.never`, không crash hoặc tự retry. Có thể có `contractVersion` nếu thay đổi nhiều field/semantics; với một số code additive, unknown fallback có thể đủ.

## 10. Kiểm thử common code và retry policy

### 10.1. Unit test cho backoff

Ví dụ dùng `kotlin.test`; random input được cố định để kết quả deterministic:

```kotlin
class RetryPolicyTest {
    @Test
    fun firstAttemptUsesBaseDelayAtMidpointJitter() {
        assertEquals(
            expected = 2_000L,
            actual = calculateRetryDelayMillis(
                attempt = 1,
                serverMinimumMillis = null,
                randomUnit = 0.5
            )
        )
    }

    @Test
    fun jitterCanReduceLocalDelay() {
        assertEquals(
            expected = 1_000L,
            actual = calculateRetryDelayMillis(
                attempt = 1,
                serverMinimumMillis = null,
                randomUnit = 0.0
            )
        )
    }

    @Test
    fun serverMinimumIsNeverIgnored() {
        assertEquals(
            expected = 12_000L,
            actual = calculateRetryDelayMillis(
                attempt = 1,
                serverMinimumMillis = 12_000L,
                randomUnit = 0.5
            )
        )
    }
}
```

### 10.2. Test retry mode

Kiểm từng failure code:

- `NETWORK_UNAVAILABLE` → `AFTER_DELAY`.
- `RATE_LIMITED` → `AFTER_DELAY` và có server minimum nếu header hợp lệ.
- `AUTH_REQUIRED` → `AFTER_AUTH`, không gửi request lặp trước refresh/login.
- `PERMISSION_REQUIRED` → `AFTER_USER_ACTION`.
- `CONFLICT` → `AFTER_RECONCILIATION`.
- `VALIDATION_FAILED`/`UNKNOWN` → `NEVER`.
- Coroutine cancellation → throw/rethrow cancellation, không map thành transient network failure.

### 10.3. Test outcome mapping

Test `SyncOutcome.Completed`, `Partial`, `Failed`, `Cancelled` sang DTO:

| Input | Expected status | Expected retry mode |
|---|---|---|
| Completed | `COMPLETED` | `NEVER` |
| Partial + rate limit | `PARTIAL` | `AFTER_DELAY` |
| Failed + timeout | `FAILED` | `AFTER_DELAY` |
| Failed + validation | `FAILED` | `NEVER` |
| Explicit domain cancellation | `CANCELLED` | `NEVER` |

Kiểm số đếm không âm, correlation ID giữ nguyên, operation ID không bị đổi và failure fields không bị mất.

### 10.4. Test idempotency/reconciliation

- Retry cùng operation ID và cùng payload.
- ACK bị mất sau server commit.
- App bị kill ở trạng thái `IN_FLIGHT`.
- Hai scheduler cùng claim một operation.
- Account switch khi queue còn pending.
- Partial batch: operation đã sync không bị upload lại như operation mới.
- Server trả cùng idempotency response cho retry.
- Payload hash thay đổi nhưng operation ID giữ nguyên phải bị chặn hoặc xử lý theo API contract.

### 10.5. Test thời gian và clock

Test:

- `Retry-After` dạng delta seconds.
- `Retry-After` dạng HTTP-date UTC.
- Header âm, malformed, overflow hoặc date đã qua.
- Device clock lệch server clock.
- App background qua thời điểm scheduled retry.
- App restart sau khi retry time đã đến.

Không dùng `Thread.sleep` dài trong unit test. Inject clock/random/scheduler để test nhanh và deterministic.

## 11. Kiểm thử Swift mapping và KMP interop

### 11.1. Swift unit tests

Ví dụ:

```swift
func testUnknownRetryModeNeverRetries() {
    XCTAssertEqual(
        mapRetryMode("FUTURE_RETRY_MODE"),
        .never
    )
}

func testUnknownFailureCodeMapsToUnknown() {
    XCTAssertEqual(
        mapFailureCode("NEW_SERVER_FAILURE"),
        .unknown
    )
}

func testRetryAfterMillisConvertsToSeconds() {
    let outcome = mapSyncResult(
        statusCode: "FAILED",
        uploadedCount: 0,
        skippedCount: 0,
        deferredCount: 1,
        failureCode: "RATE_LIMITED",
        retryModeCode: "AFTER_DELAY",
        retryAfterMillis: 12_500,
        operationId: "op-42",
        correlationId: "req-9",
        messageKey: "sync.error.rate_limited"
    )

    guard case .failed(let failure) = outcome else {
        return XCTFail("Expected failed outcome")
    }
    XCTAssertEqual(failure.retryAfter, 12.5)
    XCTAssertEqual(failure.operationId, "op-42")
}
```

### 11.2. Framework integration tests

Kiểm trên iOS test target:

- Generated framework import thành công.
- Public DTO fields đúng optionality/numeric conversion.
- Suspend function success callback trả DTO.
- Expected failure trả DTO, không ném exception.
- Unexpected exception được map theo façade policy.
- Cancellation callback hoàn tất một lần và coroutine dừng.
- Framework Debug/Release có cùng public API contract.
- App host đóng/mở feature nhiều lần không giữ stale callback.

### 11.3. Kiểm Swift concurrency

- Swift `Task` cancel trước khi Kotlin job start.
- Cancel trong lúc request đang chờ mạng.
- Cancel sau server commit nhưng trước ACK.
- Callback đến đồng thời với cancellation.
- ViewModel deinit trong lúc task chạy.
- Hai sync requests có request IDs khác nhau.
- Không resume continuation hai lần.
- UI state update trên MainActor.

### 11.4. Kiểm version skew

Test Swift app cũ gặp:

- Failure code mới.
- Retry mode mới.
- Status code mới.
- Optional field bị null.
- `retryAfterMillis` lớn hơn `Int32` range nếu generated mapping dùng Int32.
- DTO contract version mới.

Unknown status/failure/retry mode phải có fallback rõ; không crash hoặc retry tự động.

## 12. Ma trận 50 mục tiêu kiểm thử

Các mã KMS-001 đến KMS-050 là mục tiêu kiểm thử; không có nghĩa chúng đã được chạy. Mỗi case ghi KMP/compiler/framework version, Android/iOS build, expected/actual, evidence và PASS/FAIL/UNKNOWN/N/A có lý do.

### 12.1. Domain outcomes và failure mapping

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| KMS-001 | Sync không có pending operations | Completed với count bằng 0 |
| KMS-002 | Tất cả operations được ACK | Completed và SYNCED |
| KMS-003 | Một phần batch bị rate limit | Partial với deferred count chính xác |
| KMS-004 | Network unavailable | `NETWORK_UNAVAILABLE/AFTER_DELAY` |
| KMS-005 | Request timeout | `TIMEOUT/AFTER_DELAY` |
| KMS-006 | HTTP 429 có Retry-After | `RATE_LIMITED`, server minimum được giữ |
| KMS-007 | HTTP 503 transient | `SERVER_UNAVAILABLE/AFTER_DELAY` theo API policy |
| KMS-008 | Token hết hạn | `AUTH_REQUIRED/AFTER_AUTH` |
| KMS-009 | User permission/policy denied | `PERMISSION_REQUIRED/AFTER_USER_ACTION` hoặc terminal theo API |
| KMS-010 | Validation error 422 | `VALIDATION_FAILED/NEVER` |

### 12.2. Retry policy và timing

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| KMS-011 | Attempt 1, midpoint jitter | Delay bằng base |
| KMS-012 | Attempt tăng | Exponential delay tăng đến cap |
| KMS-013 | Random input 0 | Jitter thấp nhất trong range |
| KMS-014 | Random input gần 1 | Jitter cao nhất trong range |
| KMS-015 | Server minimum lớn hơn local delay | Không retry sớm hơn server minimum |
| KMS-016 | Retry-After malformed | Dùng local policy, ghi diagnostic |
| KMS-017 | Retry-After date trong quá khứ | Duration không âm |
| KMS-018 | Retry budget hết | Defer/persist, không xóa operation |
| KMS-019 | Unknown retry mode | NEVER |
| KMS-020 | Auth required | Chờ auth success rồi retry có điều kiện |

### 12.3. KMP/Swift interop

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| KMS-021 | Generated framework import | Swift target build pass |
| KMS-022 | DTO nullable fields | Nil được map đúng |
| KMS-023 | Numeric fields | Conversion không overflow/truncate |
| KMS-024 | Unknown status code | Safe unknown outcome |
| KMS-025 | Unknown failure code | Safe unknown failure |
| KMS-026 | Suspend success callback | DTO nhận đúng một lần |
| KMS-027 | Expected failure | Trả DTO, không thành bridge exception |
| KMS-028 | Unexpected exception | Façade policy và diagnostics đúng |
| KMS-029 | Swift task cancellation | Kotlin job nhận cancellation |
| KMS-030 | Callback/cancel race | Continuation complete exactly once |

### 12.4. Offline, idempotency và lifecycle

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| KMS-031 | ACK mất sau commit | Reconcile cùng operation ID |
| KMS-032 | Retry pending operation | Payload/ID không đổi |
| KMS-033 | App process death | Outbox còn nguyên |
| KMS-034 | Partial sync | Chỉ claim operation chưa SYNCED |
| KMS-035 | Account switch | Không gửi queue A bằng token B |
| KMS-036 | Two workers claim cùng record | Claim/lease bảo đảm không duplicate side effect |
| KMS-037 | User rời màn hình | UI task cancel theo policy |
| KMS-038 | App background | Scheduler/platform constraints được tôn trọng |
| KMS-039 | Permission/auth thay đổi | Re-check trước retry |
| KMS-040 | Server trả conflict | Reconcile, không blind retry |

### 12.5. Observability và release

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| KMS-041 | Correlation ID qua Kotlin→Swift | Trace liên tục |
| KMS-042 | Error log | Không có token/payload nhạy cảm |
| KMS-043 | Retry event | Attempt count và next retry time chính xác |
| KMS-044 | Analytics outcome | Không double-count partial/completed |
| KMS-045 | Debug vs Release framework | Public DTO contract tương thích |
| KMS-046 | KMP framework architecture slice | iOS device/simulator link pass |
| KMS-047 | Swift source map/symbols | Crash diagnostics truy vết được |
| KMS-048 | App upgrade khi outbox pending | Schema/data tương thích |
| KMS-049 | New failure code với app cũ | Safe unknown/no auto retry |
| KMS-050 | Final release candidate | Signed iOS app test sync end-to-end |

## 13. Thực hành: sáu tình huống độc lập

### 13.1. Quy ước

Sáu nhánh A–F độc lập hoàn toàn. Không cộng operation, attempt, thời gian hoặc lỗi giữa các nhánh. Tất cả số liệu là giả định học tập. Khi thiếu evidence, ghi UNKNOWN; không tự suy diễn PASS.

### 13.2. Nhánh A — Phân loại failure và retry directive

Kotlin common service nhận các tín hiệu độc lập:

| Case | Transport/domain signal |
|---|---|
| A1 | DNS lookup thất bại, chưa gửi request |
| A2 | Request timeout; server có thể đã commit |
| A3 | HTTP 429, header Retry-After có giá trị 12 seconds |
| A4 | HTTP 401, access token hết hạn; refresh token còn hiệu lực |
| A5 | HTTP 403, account không có quyền ghi phiếu |
| A6 | HTTP 409, receipt revision trên server mới hơn |
| A7 | HTTP 422, mã sản phẩm không hợp lệ |
| A8 | Swift Task bị cancel khi coroutine đang chờ response |
| A9 | Server trả failure code mới DEVICE_ATTESTATION_REQUIRED, app Swift chưa biết code |

Câu hỏi:

1. Với A1–A9, chọn failure code/retry mode tương ứng.
2. Case nào được tự schedule sau delay?
3. Case nào phải refresh/login hoặc đợi user action?
4. Case nào cần reconciliation?
5. A8 có nên trở thành FAILED/NETWORK_UNAVAILABLE không?
6. A9 nên fallback thế nào trong app Swift cũ?
7. Với A2, tại sao cần giữ operation ID dù client không biết server đã commit?
8. Dữ liệu nào cần đưa vào diagnostics mà không log payload/token?

### 13.3. Nhánh B — Tính backoff và Retry-After

Policy giả định:

- Base delay: **2.000 ms**.
- Local cap: **300.000 ms**.
- Công thức jitter factor: `0,5 + randomUnit`.
- Attempt bắt đầu từ 1.
- Server Retry-After là minimum delay; không retry sớm hơn.

Các case độc lập:

| Case | Attempt | randomUnit | Server minimum |
|---|---:|---:|---:|
| B1 | 1 | 0,5 | Không có |
| B2 | 3 | 0,25 | 12.000 ms |
| B3 | 6 | 0,5 | 30.000 ms |
| B4 | 20 | 0,999 | Không có |

Câu hỏi:

1. Tính exponential delay trước jitter của B1–B4.
2. Tính local delay sau jitter và cap.
3. Tính scheduled delay cuối cùng.
4. Case nào server minimum lớn hơn local delay?
5. Vì sao không ép server minimum xuống local cap?
6. Test nào chứng minh hàm delay deterministic?
7. Nếu header là HTTP-date trong quá khứ, delay được chuẩn hóa thế nào?
8. Retry budget hết thì xử lý operation ra sao?

### 13.4. Nhánh C — Kết quả partial sync

Một batch có **24 operations**:

- 17 operations được server ACK.
- 2 operations được server xác nhận đã xử lý từ lần trước (idempotent replay).
- 5 operations bị HTTP 429 và được giữ pending.

Mỗi operation có ID ổn định; không có validation/conflict errors. Server yêu cầu retry sau **20 giây**.

Câu hỏi:

1. uploadedCount, skippedCount, deferredCount là bao nhiêu?
2. Outcome là COMPLETED, PARTIAL hay FAILED?
3. Có bao nhiêu operation được đánh dấu SYNCED?
4. Có bao nhiêu operation vẫn pending?
5. Retry mode và retry-after duration?
6. Lần sync sau nên claim bao nhiêu operation?
7. Có cần gửi lại 19 operations đã có kết quả không?
8. UI nên mô tả kết quả partial thế nào?

### 13.5. Nhánh D — Lost ACK và idempotency

Một outbox có **500 logical operations**:

- 320 đã được ACK và local SYNCED.
- 80 đã commit ở backend nhưng app bị kill trước khi nhận ACK.
- 100 chưa được backend commit.

Backend idempotency key là (accountId, operationId). Giả định các operation IDs và payloads ban đầu đã được lưu bền vững.

Câu hỏi:

1. Trước recovery, local có bao nhiêu SYNCED và PENDING/IN_FLIGHT?
2. Backend đã commit bao nhiêu logical operations?
3. Cần xử lý 80 lost ACK như thế nào?
4. Cần gửi 100 operations chưa commit như thế nào?
5. Sau recovery đúng, backend có bao nhiêu unique operations?
6. Nếu tạo operation ID mới cho 80 lost ACK, backend có thể có bao nhiêu records và bao nhiêu duplicates?
7. Vì sao không xóa outbox khi process chết?
8. Test invariant nào chứng minh retry không tạo duplicate?

### 13.6. Nhánh E — App Swift cũ gặp failure code mới

Shared Kotlin mới thêm:

`failureCode = DEVICE_ATTESTATION_REQUIRED`

Server/Kotlin đánh dấu code này cần user/device action trước khi tiếp tục. App Swift hiện tại chỉ biết các code trong contract cũ; mapper không có case tương ứng.

Câu hỏi:

1. App Swift cũ map code và retry mode chưa biết thế nào?
2. Có được mặc định AFTER_DELAY vì lỗi có thể thử lại sau user action không?
3. Cách nào để app cũ không retry mù?
4. Khi nâng app, cần thêm Swift enum/mapping/UI action/test nào?
5. Có cần contract version không? Khi nào?
6. Cách ghi telemetry để biết code mới đang xuất hiện?
7. Có được hiển thị raw server message không?
8. Backend nên duy trì compatibility thế nào trong thời gian app cũ còn được hỗ trợ?

### 13.7. Nhánh F — Cancellation giữa batch

Một batch có **20 operations** khi user rời màn hình:

- 7 operations đã có ACK và local SYNCED.
- 3 operations đã commit ở backend nhưng ACK chưa về.
- 10 operations chưa commit ở backend.

Swift Task cancel trong khi Kotlin coroutine đang chờ response. Outbox lưu cùng stable IDs và server hỗ trợ idempotency.

Câu hỏi:

1. UI nên thể hiện cancellation thế nào?
2. Có được đánh dấu cả 20 operations là CANCELLED không?
3. 7 operations đã ACK giữ state nào?
4. 3 lost ACK cần reconciliation ra sao?
5. 10 chưa commit được retry thế nào?
6. Có được tạo request IDs/operation IDs mới khi resume không?
7. Điều gì xảy ra nếu bridge chỉ cancel Swift continuation mà không cancel Kotlin Job?
8. Nêu thứ tự recovery và điều kiện để kết luận batch đã hoàn tất.

### 13.8. Hồ sơ học viên cần nộp

1. Failure taxonomy và retry mode table.
2. Kotlin common DTO/domain model và mapper.
3. Swift native model, generated DTO adapter và SwiftUI state.
4. Retry/backoff function có injected clock/random.
5. Cancellation contract và outbox/idempotency plan.
6. Unit/interop/integration test cases.
7. Đáp án A–F với công thức, đơn vị và quyết định.

## 14. Đáp án và tự đối chiếu sáu nhánh

### 14.1. Nhánh A — Retry mode theo semantics

| Case | Failure code | Retry mode | Hành động |
|---|---|---|---|
| A1 | NETWORK_UNAVAILABLE | AFTER_DELAY | Đợi mạng và retry cùng operation ID |
| A2 | TIMEOUT | AFTER_DELAY | Reconcile hoặc retry idempotently cùng ID |
| A3 | RATE_LIMITED | AFTER_DELAY | Chờ ít nhất 12 giây |
| A4 | AUTH_REQUIRED | AFTER_AUTH | Refresh token, sau đó retry nếu refresh thành công |
| A5 | PERMISSION_REQUIRED/forbidden policy | AFTER_USER_ACTION hoặc terminal theo API | Yêu cầu quyền phù hợp; không prompt nếu policy không cho phép |
| A6 | CONFLICT | AFTER_RECONCILIATION | Fetch revision mới, merge/resolve |
| A7 | VALIDATION_FAILED | NEVER | Sửa payload |
| A8 | Cancellation control flow | Không tạo failure DTO | Propagate coroutine cancellation |
| A9 | Unknown code | UNKNOWN/NEVER ở app cũ | Không retry; log diagnostic và cập nhật mapping |

A1–A3 có thể schedule sau delay. A4 cần auth trước; A5 cần user/policy action; A6 cần reconciliation. A8 không phải network failure. A9 không được mặc định retry. A2 cần giữ ID vì timeout không chứng minh backend chưa commit. Diagnostics nên có failure code, status class, correlation ID, operation ID đã pseudonymize, attempt, retry mode và component version; không log token/payload.

### 14.2. Nhánh B — Delay theo exponential + jitter

```text
Base = 2,000 ms
Local cap = 300,000 ms
Jitter factor = 0.5 + randomUnit

B1:
  attempt 1 exponential = 2,000
  factor = 1.0
  local = 2,000 ms
  scheduled = 2,000 ms

B2:
  attempt 3 exponential = 8,000
  factor = 0.75
  local = 6,000 ms
  server minimum = 12,000 ms
  scheduled = 12,000 ms

B3:
  attempt 6 exponential = 64,000
  factor = 1.0
  local = 64,000 ms
  server minimum = 30,000 ms
  scheduled = 64,000 ms

B4:
  attempt 20 exponential reaches cap = 300,000
  factor = 1.499
  jittered local exceeds cap, so local = 300,000 ms
  scheduled = 300,000 ms
```

B2 là case server minimum lớn hơn local delay. Không ép server minimum xuống local cap; nếu server minimum lớn hơn cap, vẫn đợi ít nhất mức server yêu cầu. Test deterministic bằng cách inject randomUnit, clock và server minimum; không gọi random generator/time thật trong unit test. HTTP-date đã qua chuyển thành duration 0, sau đó local backoff vẫn áp dụng. Khi retry budget hết, persist pending/deferred state và đợi scheduler/foreground retry policy; không xóa operation.

### 14.3. Nhánh C — 19 synced, 5 pending

```text
uploadedCount = 17
skippedCount = 2
deferredCount = 5
total = 17 + 2 + 5 = 24

Outcome = PARTIAL
Retry mode = AFTER_DELAY
retryAfterMillis = 20,000

SYNCED = 17 + 2 = 19
PENDING = 5
```

Lần sau chỉ claim 5 operation pending. Không gửi lại 19 operation đã có kết quả, trừ reconciliation/idempotent query cần thiết. UI nên nói “Đã đồng bộ 19 mục; còn 5 mục sẽ được thử lại sau”, không hiển thị thất bại toàn bộ.

### 14.4. Nhánh D — 500 unique operations sau recovery

```text
Before recovery:
  Local SYNCED = 320
  Local PENDING/IN_FLIGHT = 80 + 100 = 180
  Backend committed = 320 + 80 = 400

Correct recovery:
  80 lost ACK -> query/reconcile with original IDs
  100 not committed -> submit with original IDs
  after server ACK/reconciliation:
    Local SYNCED = 500
    Local PENDING = 0
    Backend unique operations = 500

Wrong recovery:
  new IDs for 80 already-committed operations
  backend can store 500 + 80 = 580 records
  duplicate logical operations = 80
```

Outbox không được xóa khi process chết vì 80 operation đã commit nhưng local chưa biết và 100 chưa commit. Invariant: một (accountId, operationId) chỉ có một logical effect; retry cùng key/payload trả cùng kết quả hoặc server reconciliation xác nhận trạng thái.

### 14.5. Nhánh E — Unknown code phải an toàn

App cũ map DEVICE_ATTESTATION_REQUIRED thành UNKNOWN và retry mode NEVER. Không mặc định AFTER_DELAY: nếu code cần user action, retry tự động sẽ lặp vô ích và có thể gây rate-limit. Khi nâng app:

- Thêm failure code/typed case và retry mode thích hợp.
- Thêm localization key/hướng dẫn action.
- Thêm Swift mapping và Android mapping.
- Thêm unit/interop tests.
- Thêm telemetry code/version đã redact.

Contract version hữu ích khi thay đổi cấu trúc/meaning nhiều field; với code additive, unknown fallback có thể đủ nếu semantics của field cũ vẫn tương thích. Không hiển thị raw server message. Backend duy trì response tương thích và không yêu cầu app cũ thực hiện một flow mà nó không thể hỗ trợ; có thể disable feature/đưa thông báo cập nhật app theo policy.

### 14.6. Nhánh F — Hủy UI, giữ durable operations

```text
At cancellation:
  7 operations = SYNCED
  3 operations = outcome unknown locally (commit may have happened)
  10 operations = not committed
  total = 20

Recovery:
  3 -> reconcile with original operation IDs
  10 -> retry with original operation IDs
  after confirmation:
    20 unique logical operations are accounted for
    no duplicate effects
```

UI có thể trở về idle/cancelled; không đánh dấu cả 20 operation là business CANCELLED. 7 đã ACK giữ SYNCED. 3 lost ACK phải query/reconcile; 10 chưa commit retry với cùng ID. Nếu chỉ cancel Swift continuation mà không cancel Kotlin Job, công việc native có thể tiếp tục chạy dù UI không chờ; phải có cancellation bridge hoặc ghi rõ work được phép tiếp tục và quản lý owner/cleanup. Recovery kết thúc khi 20 operation đều có server result cuối và local outbox đã reconcile, không chỉ khi coroutine kết thúc.

### 14.7. Mười nhận định đúng/sai

1. “Mọi exception đều nên map thành NETWORK_UNAVAILABLE.” — **Sai**.
2. “HTTP 429 cần tôn trọng Retry-After nếu header hợp lệ.” — **Đúng**.
3. “401 luôn retry ngay lập tức bằng cùng token.” — **Sai**.
4. “Unknown retry mode nên mặc định AFTER_DELAY.” — **Sai**.
5. “Coroutine cancellation là control flow, không phải network failure.” — **Đúng**.
6. “Timeout chứng minh server chưa commit.” — **Sai**.
7. “Retry phải giữ stable operation ID.” — **Đúng**.
8. “SwiftUI ViewModel nên sở hữu durable retry schedule qua process death.” — **Sai**.
9. “Partial sync có thể có operation đã SYNCED và operation vẫn PENDING.” — **Đúng**.
10. “Kotlin và Swift nên có cùng failure semantics dù UI khác nhau.” — **Đúng**.

## 15. Anti-patterns khi chuyển sync result và retry qua KMP boundary

| Anti-pattern | Hậu quả | Cách xử lý |
|---|---|---|
| Expose raw Throwable sang Swift | Swift phụ thuộc exception implementation | Typed failure DTO |
| Expose generic Kotlin Result làm public contract | Interop/version surface khó kiểm soát | Public DTO phẳng |
| Dùng message string làm error code | Localization/wording thay đổi làm hỏng logic | Stable code + message key |
| Map mọi exception thành network error | Che programmer defects | Phân loại expected/unknown/cancellation |
| Catch CancellationException như lỗi thường | Coroutine không dừng đúng | Rethrow cancellation |
| Dùng retryable Boolean đơn lẻ | Không biểu đạt auth/user action/conflict | Retry mode/disposition |
| Mặc định unknown code là retryable | Retry mù/rate-limit | Unknown → NEVER |
| Retry HTTP 4xx hàng loạt | Lặp validation/auth/permission failure | API-specific classification |
| Retry 401 trước khi refresh/login | Gửi lại token hết hạn | AFTER_AUTH |
| Retry 409 ngay lập tức | Conflict không được giải quyết | Reconcile trước |
| Bỏ qua Retry-After | Vi phạm server backoff | Parse/normalize server minimum |
| Coi Retry-After duration là epoch | Delay sai hàng giờ/ngày | Field name/units rõ ràng |
| Dùng Thread.sleep trong common sync | Block thread và test chậm | Scheduler/clock injection |
| Không có jitter | Thundering herd | Randomized backoff |
| Retry vô hạn trong ViewModel | Không bền qua process death | Durable coordinator/outbox |
| Tạo operation ID mới sau timeout | Duplicate backend record | Stable idempotency key |
| Đánh dấu SYNCED khi gửi request | Mất dữ liệu nếu ACK chưa commit | Server ACK/reconciliation |
| Xóa outbox khi user cancel UI | Mất operation chưa commit | Tách UI cancel và business cancel |
| Cancel Swift Task nhưng không cancel Kotlin Job | Work tiếp tục ngoài ý muốn | Explicit cancellation bridge |
| Resume continuation hai lần | Crash/runtime invariant violation | Exactly-once callback gate |
| SwiftUI tự phân loại HTTP status | Android/iOS semantics drift | Common domain classifier |
| Đưa Ktor exception vào common domain | Platform/network coupling | TransportFailure abstraction |
| Expose raw HTTP body/message | Leakage và unstable UX | Safe message key |
| Không có correlation ID | Khó trace host→Kotlin→backend | Stable request/correlation ID |
| Log token/payload trong diagnostics | Privacy/security incident | Redaction/data minimization |
| Đổi meaning của failure code | App cũ xử lý sai | Additive versioned codes |
| Unknown enum gây force unwrap | App cũ crash khi backend mới deploy | Unknown fallback |
| Swift numeric bridge không kiểm overflow | Count/delay bị truncate | Explicit conversion tests |
| Retry-After parse theo local timezone | Schedule lệch | UTC parsing/clock abstraction |
| Mỗi platform có backoff khác nhau | Retry traffic không nhất quán | Shared policy, platform scheduler |
| Screen lifecycle sở hữu durable sync | App background/termination làm mất job | Outbox + platform scheduler |
| Partial batch bị rollback toàn bộ | Operation đã commit bị gửi lại | Per-operation state |
| Gộp conflict vào unknown | Không thể hướng dẫn reconciliation | Conflict-specific code |
| Gộp permission denied vào network | User không biết cần hành động | Action-required semantics |
| Ghi raw failure detail vào analytics | PII/security leakage | Codes + aggregate metrics |
| Không test generated framework release | Debug pass nhưng iOS release fail | Signed release integration test |

### 15.1. Bốn invariant cần giữ

1. **Semantic consistency:** một failure code/retry mode có cùng ý nghĩa trên Android và iOS.
2. **Cancellation correctness:** cancellation được propagate; không biến thành transient failure.
3. **Data integrity:** operation ID và account scope ổn định qua retry/restart.
4. **Safe fallback:** code/status/retry mode không biết không gây crash hoặc blind retry.

## 16. Runbook xử lý sự cố sync bridge

### 16.1. Runbook A — Swift nhận exception thay vì DTO

**Triệu chứng:** Kotlin sync trả lỗi nhưng Swift completion handler nhận error hoặc app hiển thị unknown.

1. Thu app/KMP compiler/framework version và correlation ID.
2. Kiểm generated header/Swift interface của đúng binary.
3. Xác định lỗi có phải expected domain failure hay unexpected exception.
4. Kiểm repository đã map transport error thành domain failure chưa.
5. Kiểm façade có bắt nhầm cancellation hoặc ném exception cho expected failure không.
6. Kiểm DTO mapper và callback signature/optional fields.
7. Thêm contract test cho failure code tương ứng.

Không sửa bằng cách parse `localizedDescription` để suy ra retry mode.

### 16.2. Runbook B — Retry lặp liên tục hoặc quá sớm

**Triệu chứng:** nhiều request cùng operation, 429 liên tục hoặc client retry trước thời gian server yêu cầu.

- Kiểm failure code và retry mode.
- Kiểm `Retry-After` parsing, units và clock.
- Kiểm attempt count có persist qua process death không.
- Kiểm local cap không ghi đè server minimum.
- Kiểm jitter/random source và retry budget.
- Kiểm nhiều scheduler/worker có claim cùng record không.
- Tạm dừng rollout/worker nếu có duplicate side effects.

### 16.3. Runbook C — Operation bị duplicate sau timeout

**Triệu chứng:** server có hai phiếu/operation trong khi client chỉ thấy một lần bấm.

1. Đối chiếu account ID, operation ID, payload hash và server receipts.
2. Xác định ACK bị mất sau commit hay request chưa commit.
3. Kiểm retry có tạo operation ID mới không.
4. Kiểm server idempotency key có account-scoped và durable không.
5. Kiểm native/shared implementations có cùng ghi outbox không.
6. Reconcile duplicate records theo business policy.
7. Thêm lost-ACK/process-death regression tests.

### 16.4. Runbook D — Cancellation không dừng coroutine

**Triệu chứng:** user rời screen nhưng network request/CPU work tiếp tục.

- Trace Swift Task ID, request ID và Kotlin Job registry.
- Kiểm adapter gọi `cancel(requestId:)`.
- Kiểm Kotlin cancel đúng Job, không cancel global scope.
- Kiểm `CancellationException` được rethrow.
- Kiểm `finally` cleanup listeners/registry entries.
- Kiểm outbox giữ operation chưa commit.
- Phân biệt user cancel với background sync được phép tiếp tục.

### 16.5. Runbook E — Swift mapping unknown code hoặc sai delay

**Triệu chứng:** app cũ gặp failure mới hoặc schedule sai hàng giờ/ngày.

- Thu raw code/retry mode đã redact, contract version và app version.
- Kiểm unknown fallback là `.unknown/.never`.
- Kiểm field duration hay absolute epoch.
- Kiểm generated numeric/nullability mapping.
- Kiểm server/Kotlin code và localization release.
- Thêm test cho code mới và old-app compatibility.
- Không bật retry tự động cho unknown.

### 16.6. Runbook F — Partial sync hiển thị như thất bại toàn bộ

**Triệu chứng:** UI báo lỗi dù một số operation đã commit.

- So `uploadedCount`, `skippedCount`, `deferredCount`.
- Kiểm status `PARTIAL` và primary failure.
- Kiểm UI mapper không ép `PARTIAL` thành `FAILED`.
- Kiểm outbox từng operation; operation ACK phải `SYNCED`.
- Chỉ retry operation pending/deferred.
- Thêm batch partial regression test.

### 16.7. Runbook G — iOS framework build/link khác Debug và Release

**Triệu chứng:** KMP API import được trong Debug nhưng Release archive fail hoặc DTO symbols thiếu.

1. Ghi source revision, Kotlin/Gradle/Xcode versions và framework artifact hash.
2. Kiểm framework export/public declarations.
3. Kiểm device/simulator slices, linker flags và embedding.
4. Kiểm generated header/Swift interface có cùng API.
5. Kiểm dSYM/symbolication.
6. Cài signed Release build lên thiết bị và chạy sync flow.
7. Pin toolchain và lưu artifact provenance.

### 16.8. Mẫu incident report

```text
Incident: KMP-SYNC-INC-004
Feature: Offline receipt sync
Platform: iOS / Android
Kotlin compiler + KMP plugin: exact versions
App/framework build: exact versions
Symptom: Swift retries a committed operation after timeout.

Evidence:
  failure code + retry mode
  request/correlation ID
  account-scoped operation ID
  attempt count + Retry-After
  server commit/ACK state
  native/shared bridge versions

Containment:
  stop retry ramp if duplicate risk exists;
  preserve outbox and reconcile same operation IDs.

Resolution:
  fix idempotency/retry mapping;
  add lost-ACK and cancellation regression tests.

Status: INVESTIGATING until reconciliation is verified.
```

Đây là mẫu giả định. Không ghi access token, raw payload hoặc thông tin cá nhân vào incident ticket.

## 17. Cấu trúc module, CI và release validation

### 17.1. Project layout gợi ý

```text
shared/
  src/
    commonMain/kotlin/.../sync/
      SyncOutcome.kt
      SyncFailure.kt
      SyncUseCase.kt
      RetryPolicy.kt
      SyncResultDto.kt
      SyncFacade.kt
    commonTest/kotlin/.../sync/
      RetryPolicyTest.kt
      SyncOutcomeMapperTest.kt
      IdempotencyTest.kt
    androidMain/kotlin/.../
      AndroidTransportAdapter.kt
    iosMain/kotlin/.../
      IosTransportAdapter.kt
iosApp/
  Sources/
    SyncBridgeAdapter.swift
    SyncOutcomeMapper.swift
    SyncViewModel.swift
    SyncBridgeAdapterTests.swift
androidApp/
  src/test/...
  src/androidTest/...
```

Đây là một cách chia folder tham khảo. Không phải mọi project phải tạo `iosMain` transport adapter; nếu dùng Ktor common engine và common exception abstraction, adapter có thể nhỏ hơn. Điều quan trọng là platform exception được chuyển thành contract common trước khi đi vào domain.

### 17.2. Build shared framework

Build theo Kotlin/KMP plugin version đang pin. Kiểm:

- `commonMain` chỉ dùng API/dependencies hỗ trợ target đã khai báo.
- `commonTest` chạy trên JVM/Native targets phù hợp.
- iOS framework export đúng public façade/DTO.
- Generated Objective-C header/Swift interface được inspect sau khi đổi compiler/plugin.
- Device và simulator framework slices có mặt.
- Linker/export không kéo nhầm implementation Android-only vào iOS.
- Framework Debug/Release cùng expose contract tương thích.

Không copy Gradle snippet cũ từ blog mà chưa kiểm Kotlin plugin version và framework packaging strategy của project.

### 17.3. CI pipeline gợi ý

1. Static analysis/format và compile common source sets.
2. Chạy common unit tests cho mapper/retry/idempotency.
3. Build Android app và chạy Android integration tests.
4. Build iOS framework và inspect generated interface.
5. Build iOS app/test target và chạy Swift mapping/interop tests.
6. Chạy integration test cho cancellation, partial batch và lost ACK.
7. Build signed Release artifact; install trên thiết bị thật.
8. Chạy smoke test offline/online, app background/resume và account switch.
9. Lưu build provenance, dependency versions, symbols và test evidence.

### 17.4. Release gate

Không release nếu:

- Unknown failure mode có thể tự retry.
- `Retry-After` bị bỏ qua hoặc units không rõ.
- Cancellation tạo FAILED giả hoặc coroutine không được quản lý.
- Lost ACK có thể tạo duplicate.
- DTO numeric/nullability mapping chưa được kiểm.
- iOS signed Release build không import/link đúng framework.
- Outbox pending bị mất sau app upgrade/process death.

## 18. Checklist 50 điểm cho sync result Kotlin→Swift

Mỗi mục ghi PASS/FAIL/UNKNOWN/N/A, evidence, app/framework version và owner. UNKNOWN không được tự chuyển thành PASS.

### 18.1. Domain result và error taxonomy

1. [ ] Completed/partial/failed/cancelled được phân biệt.
2. [ ] Business outcome tách khỏi transport exception.
3. [ ] Failure code ổn định, không dùng localized message làm logic.
4. [ ] Retry mode mô tả điều kiện thử lại.
5. [ ] Unknown code có fallback an toàn.
6. [ ] Auth, permission, conflict và validation có semantics riêng.
7. [ ] Cancellation không bị map thành network failure.
8. [ ] Unexpected exception có correlation ID và diagnostics.

### 18.2. DTO và Swift interop

9. [ ] Public DTO phẳng và nhỏ.
10. [ ] DTO không expose raw Throwable/Ktor/database/coroutine types.
11. [ ] Field units/nullability được ghi rõ.
12. [ ] Generated header/Swift interface được kiểm.
13. [ ] Numeric conversion/overflow có test.
14. [ ] Unknown status/failure/retry mode không crash.
15. [ ] Swift adapter là nơi duy nhất biết generated API.
16. [ ] Completion/continuation chỉ hoàn tất một lần.

### 18.3. Retry và timing

17. [ ] Exponential backoff có base/cap rõ.
18. [ ] Jitter source có thể inject để test.
19. [ ] Retry-After delta seconds được parse.
20. [ ] Retry-After HTTP-date được parse UTC.
21. [ ] Server minimum không bị local cap ghi đè.
22. [ ] Attempt count/retry age có persistence.
23. [ ] Retry budget và concurrency limits được định nghĩa.
24. [ ] Auth/user action/conflict không bị blind retry.

### 18.4. Data integrity và cancellation

25. [ ] Operation ID sinh một lần và được persist.
26. [ ] Retry giữ account scope, operation ID và payload identity.
27. [ ] Server idempotency được xác minh.
28. [ ] SYNCED chỉ sau ACK/reconciliation.
29. [ ] Partial batch giữ riêng trạng thái từng operation.
30. [ ] Process death không xóa outbox.
31. [ ] Account switch không gửi queue sai token.
32. [ ] Swift Task cancellation nối tới Kotlin Job theo contract.

### 18.5. Testing, observability và release

33. [ ] Common unit tests bao phủ error mapping/backoff.
34. [ ] Swift tests bao phủ unknown-code fallback.
35. [ ] KMP generated framework integration tests pass.
36. [ ] Cancellation/callback race được test.
37. [ ] Lost ACK/reconciliation được test.
38. [ ] Retry-After/clock skew được test.
39. [ ] Correlation ID xuyên Kotlin→Swift→backend.
40. [ ] Logs không chứa token/payload nhạy cảm.
41. [ ] Analytics không double-count partial/completed.
42. [ ] Platform/version segmentation có trong metrics.
43. [ ] Debug và signed Release framework/API tương thích.
44. [ ] iOS device/simulator slices và linking pass.
45. [ ] Old app/new server code compatibility được kiểm.
46. [ ] Outbox pending sống qua app upgrade.
47. [ ] Background scheduling không dựa vào UI task.
48. [ ] Support/runbook có owner.
49. [ ] Failure/retry contract được version và review.
50. [ ] Release sign-off lưu build, test evidence và unresolved UNKNOWN.

### 18.6. Hard blockers

- Retry unknown/permanent failures tự động.
- Cancellation bị nuốt hoặc tạo side effects không kiểm soát.
- Retry tạo operation ID mới sau lost ACK.
- `Retry-After` bị bỏ qua.
- Swift mapping sai numeric units/optional fields.
- Outbox mất hoặc account ownership bị phá.
- Signed Release build không link/execute shared framework.

Nếu có hard blocker, không release sync flow dù unit tests khác PASS.

## 19. Tài liệu kỹ thuật chính thức

Các tài liệu sau giúp kiểm tra chi tiết theo Kotlin/KMP/Swift version. API export, framework packaging và interop có thể thay đổi; luôn đối chiếu generated interface của project.

| Chủ đề | Nguồn |
|---|---|
| Kotlin/Native Objective-C and Swift interoperability | [Kotlin — Objective-C and Swift interoperability](https://kotlinlang.org/docs/native-objc-interop.html) |
| KMP iOS integration | [Kotlin — iOS integration overview](https://kotlinlang.org/docs/multiplatform-ios-integration-overview.html) |
| KMP share code across platforms | [Kotlin — Share code on platforms](https://kotlinlang.org/docs/multiplatform-share-on-platforms.html) |
| Kotlin coroutine cancellation | [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html) |
| Kotlin cancellation exception API | [kotlinx.coroutines — CancellationException](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.cancellation/-cancellation-exception/) |
| Swift concurrency | [The Swift Programming Language — Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/) |
| Swift Task cancellation | [Apple — Task.cancel()](https://developer.apple.com/documentation/swift/task/cancel()) |
| Apple background execution | [Apple — Background Tasks](https://developer.apple.com/documentation/backgroundtasks) |
| HTTP Retry-After semantics | [RFC 9110 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after) |

### 19.1. Khi nâng version cần kiểm lại

1. Kotlin compiler/Kotlin Gradle plugin và Objective-C/Swift export behavior.
2. Suspend function import shape và exception mapping.
3. Swift export/interop library nếu project có sử dụng.
4. Coroutine cancellation propagation và memory/lifecycle behavior.
5. XCFramework device/simulator slices, linking và symbolication.
6. Generated DTO numeric/nullability names.
7. HTTP client exception taxonomy và Retry-After parser.
8. iOS background task constraints và app lifecycle.
9. API/server failure codes, retry policy và backward compatibility.
10. Privacy/logging/analytics policy cho sync diagnostics.

## 20. Kết luận

**Chuyển kết quả đồng bộ từ Kotlin sang Swift và thống nhất cách biểu diễn lỗi có thể thử lại** đòi hỏi một contract rõ ràng giữa domain KMP và iOS UI. Kotlin common code nên sở hữu outcome, failure code, retry mode, backoff, idempotency và reconciliation; Swift adapter chuyển generated DTO sang Swift model có type, còn SwiftUI chịu trách nhiệm hiển thị progress, localized message và user action.

Không expose raw exceptions làm business contract. Dùng DTO ổn định, field units rõ ràng và unknown fallback an toàn. Lỗi mạng/timeout/server/rate limit có thể retry sau delay nếu operation idempotent; lỗi auth cần refresh/login; permission cần user action; conflict cần reconciliation; validation/unknown không được blind retry. `Retry-After` là minimum server yêu cầu, jitter giảm thundering herd, retry budget giới hạn tải và stable operation ID ngăn duplicate khi ACK mất.

Cancellation phải đi xuyên Swift Task → bridge → Kotlin Job; đồng thời outbox phải sống qua process death và không bị xóa khi UI đóng. Một batch có thể partial: các operation đã ACK giữ SYNCED, phần còn lại tiếp tục pending. Đừng dùng trạng thái của một screen để quyết định durability của business operation.

**Điểm cần nhớ:** **Một lỗi chỉ được retry khi contract nói rõ cách retry, điều kiện đã sẵn sàng, operation có thể lặp an toàn và dữ liệu được giữ bền vững.** Android và iOS có thể khác cách schedule/background execution, nhưng phải hiểu cùng một failure code, retry mode và operation identity.
