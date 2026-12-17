# Theo dõi luồng dữ liệu bằng log có mã tương quan

> **Học phần:** Chẩn đoán lỗi  
> **Phạm vi:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; ViewModel và luồng dữ liệu một chiều; lưu dữ liệu bằng Room; đồng bộ offline qua WorkManager; kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.  
> **Trọng tâm:** thiết kế và sử dụng **log có mã tương quan (correlation ID)** để lần theo một thao tác nghiệp vụ qua các tầng của ứng dụng và backend, bao gồm **bất đồng bộ, retry, process death và chuyển tài khoản**, mà không làm lộ dữ liệu riêng tư.

## 1. Tình huống xuyên suốt: ghi chú báo đã lưu nhưng không đồng bộ

Ứng dụng **Sổ Tay** có màn chỉnh sửa ghi chú. Người dùng A sửa tiêu đề ghi chú `N01` từ “Kế hoạch A” thành “Kế hoạch A2” khi offline. Compose hiển thị “Đã lưu trên máy”; vài phút sau mạng trở lại, WorkManager gửi cập nhật lên server.

Tester báo lỗi: **“Tôi thấy đã lưu nhưng mở điện thoại thứ hai vẫn là tiêu đề cũ”**.

Những gì có thể đã xảy ra:

1. Button Lưu phát event nhưng ViewModel không xử lý.
2. ViewModel xử lý nhưng transaction Room rollback.
3. Room lưu note nhưng outbox không có command đồng bộ.
4. WorkManager chưa được enqueue hoặc bị trì hoãn vì constraints.
5. Worker đã chạy nhưng không lấy đúng account/command.
6. HTTP request gửi lên backend, server trả lỗi.
7. Server **đã commit**, nhưng ACK bị mất do timeout.
8. Worker nhận ACK nhưng cập nhật sai sequence hoặc nhầm owner.
9. UI hiển thị “Đã đồng bộ” khi vẫn còn command mới hơn.
10. Người dùng đã chuyển A→B→A, callback cũ bị áp vào phiên mới.

Nếu chỉ in “Save clicked”, “HTTP error”, “Worker success” mà **không có định danh chung**, rất khó biết dòng nào thuộc cùng thao tác giữa các thread, coroutine, lần khởi động app hoặc thiết bị.

**Giải pháp bài học:** mỗi lần chỉnh sửa tạo một **correlation ID đủ ngẫu nhiên** và truyền nó qua các ranh giới; mỗi command/attempt có ID riêng. Log gồm **sự kiện và metadata tối thiểu** chứ không chứa nội dung ghi chú.

## 2. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt correlation ID, operation ID, command ID, HTTP attempt ID, WorkRequest ID và distributed trace ID.
2. Quyết định **khi nào tạo mới** và **khi nào giữ nguyên** correlation ID trong chuỗi bất đồng bộ.
3. Dựng schema log cấu trúc để lọc theo operation qua Compose → ViewModel → Room → WorkManager → HTTP → backend.
4. Biết đặt log tại **ranh giới thực sự thay đổi trạng thái**, không dùng thông báo UI thay bằng chứng commit.
5. Lưu correlation ID bền vững cùng Room outbox để truy vết sau process death.
6. Dùng cùng command ID/idempotency key khi retry HTTP, tạo attempt ID mới cho từng lần thử.
7. Phân biệt timestamp wall clock, elapsed time và event order khi điều tra log từ nhiều máy.
8. Liên kết server request ID/trace ID với client correlation ID mà không coi header client là dữ liệu tin cậy.
9. Xử lý coroutine context/WorkManager context mà không trông đợi ThreadLocal tự theo luồng.
10. Che dữ liệu nhạy cảm: token, note body/title, thông tin tài khoản, payload, URL bí mật.
11. Điều tra tình huống ACK bị mất, enqueue gap, A/B cùng noteId, conflict và retry trùng.
12. Thiết kế unit/integration/device test cho **độ chính xác của log và privacy**.
13. Đưa ra bằng chứng trace cho một bug report và kết luận nguyên nhân từ dữ liệu, không đoán.
14. Lựa chọn mức log, sampling, lưu trữ, retention theo môi trường phát hành.

## 3. Tại sao chỉ có Logcat thông thường là chưa đủ?

Ví dụ log rời rạc:

```text
12:00:00.210  NotesVM     Save clicked
12:00:00.223  NoteRepo    Update successful
12:00:02.800  SyncWorker  Starting
12:00:02.900  Api         Timeout
12:00:05.000  SyncWorker  Starting
12:00:05.120  Api         HTTP 200
```

Trên thiết bị đang chạy nhiều coroutine và có thể có A/N01 lẫn B/N01, các dòng trên **không chứng minh**:

- Hai lần “Starting” thuộc cùng một command hay hai note khác nhau.
- Timeout xảy ra **trước hay sau** server đã commit.
- HTTP 200 thuộc tài khoản nào; response có mang ACK đúng sequence hay không.
- User đã sửa tiếp trong lúc Worker chờ hay không.
- Process có từng chết khiến WorkRequest đổi ID không.
- Dòng “Update successful” nghĩa là Room commit, server ACK hay chỉ function return.

**Log có correlation ID** giải quyết liên kết sự kiện. **Structured event names** giải quyết ngữ nghĩa. **Idempotency/ownership assertions** mới đảm bảo dữ liệu đúng; logging tự nó không sửa lỗi.

## 4. Một trace nghiệp vụ được mong đợi

```mermaid
sequenceDiagram
    participant UI as Compose
    participant VM as ViewModel
    participant DB as Room + Outbox
    participant WM as WorkManager
    participant API as HTTP / Backend
    UI->>VM: saveNote (correlation=C1)
    VM->>DB: transaction (C1, command=R1)
    DB-->>VM: commit A/N01 + R1
    VM-->>UI: LOCAL_SAVED (C1)
    Note over WM: Thiết bị đang offline
    WM->>DB: R1 pending (C1)
    WM->>API: attempt=H1, command=R1
    API--xWM: Timeout / mất ACK
    WM->>DB: R1 vẫn pending
    WM->>API: attempt=H2, cùng R1
    API-->>WM: Replay ACK của R1
    WM->>DB: ack R1, không ACK R2
    DB-->>UI: SYNCHRONIZED nếu không còn pending
```

Nối cùng một giao dịch bằng các giá trị:

```text
correlationId: C1       # Một hành động người dùng, xuyên nhiều tầng
commandId:     R1       # Một lệnh sync logic, bền vững/idempotent
attemptId:     H1       # Lần gửi HTTP thứ nhất
attemptId:     H2       # Lần gửi HTTP thứ hai (mới)
workRequestId: W17      # WorkManager scheduling run (có thể khác khi reschedule)
serverReqId:   SR99     # Một request mà backend nhận
```

Các giá trị C1/R1/H1/H2 ở đây **chỉ là ký hiệu để học**, production nên dùng định danh đủ ngẫu nhiên và không có nội dung nhận dạng người dùng.

## 5. Phân biệt các ID bằng bảng quyết định

| ID | Đại diện cho | Khi tạo | Khi giữ nguyên | Được dùng để |
|---|---|---|---|---|
| `correlationId` | Một luồng thao tác nghiệp vụ của người dùng. | Khi user bắt đầu hành động đã xác định, hoặc khi tạo background operation mới. | Qua ViewModel/Room/outbox/WorkManager/HTTP/backend liên quan. | Liên kết log; **không** làm quyền truy cập. |
| `commandId` | Một lệnh sửa dữ liệu logic (ví dụ R1). | Khi enqueue outbox mới, cùng payload bất biến. | Mọi retry của chính lệnh đó. | Server idempotency và ACK đúng lệnh. |
| `attemptId` | Một lần thử gửi/nhận cụ thể. | Mỗi lần HTTP attempt thực tế. | Trong log của attempt đó. | Phân biệt timeout/lần gửi lại. |
| `workRequestId` | Một WorkRequest cụ thể. | WorkManager tạo request. | Trong vòng đời request ấy. | Đối chiếu WorkInfo/state. |
| `serverRequestId` | Một HTTP request tới backend. | Server/edge tại ingress. | Trong xử lý request ấy. | Tra server logs/backend spans. |
| `traceId/spanId` | Trace và span theo hệ thống quan sát phân tán. | Tracer/SDK tạo theo trace context. | Propagate theo tracing standard. | Distributed tracing, duration/parent-child. |
| `accountScopeTag` | Nhãn account đã được pseudonymize cho observability. | Theo policy bảo vệ dữ liệu. | Theo phạm vi được cho phép. | Phân biệt owner **không lộ account ID**. |

**Không trộn chức năng:** `correlationId` giúp tìm log nhưng không chống được duplicate database mutation; `commandId`/idempotency key mới giải quyết chuyện retry có thể thực thi hai lần.

## 6. Quy tắc tạo correlation ID

Các nguyên tắc:

1. Mỗi **hành động nghiệp vụ độc lập** (user nhấn Lưu lần mới, tạo note mới) được gán correlation ID mới.
2. Các bước nội bộ phụ thuộc cùng hành động **dùng lại** correlation ID từ ngữ cảnh.
3. Khi tạo **lệnh sửa tiếp theo R2** từ UI mới, cấp correlation ID mới C2 (trừ khi rõ ràng là các bước của cùng một workflow được định nghĩa).
4. Khi **retry R1**, giữ C1 và R1, nhưng cấp attempt ID H2 mới.
5. Nếu Worker được khởi chạy lại sau process death, đọc C1 từ **outbox bền vững**.
6. Nếu sự kiện do hệ thống khởi phát (reconcile định kỳ), tạo correlation ID cho **reconcile run**, đồng thời log command correlation C1 khi xử lý từng R1; không ghi đè C1 thành correlation của scheduler.
7. Không tái sử dụng một correlation ID toàn bộ phiên đăng nhập hoặc toàn bộ thời gian app chạy — trace sẽ khổng lồ và khó chẩn đoán.

Tạo một UUID ngẫu nhiên:

```kotlin
import java.util.UUID

@JvmInline
value class CorrelationId(val value: String)

fun newCorrelationId(): CorrelationId =
    CorrelationId(UUID.randomUUID().toString())

fun newCommandId(): String =
    UUID.randomUUID().toString()

fun newAttemptId(): String =
    UUID.randomUUID().toString()
```

UUID là **correlation opaque ID**, không chứa account/note title. UUID random không nên dùng thay access token, quyền sở hữu hoặc server authorization.

## 7. Schema log cấu trúc tối thiểu

| Field | Loại | Ví dụ đã an toàn | Ý nghĩa |
|---|---|---|---|
| `tsUtc` | ISO-8601 UTC | `2026-12-15T07:00:00.000Z` | Lọc khoảng thời gian, không dùng làm thứ tự tuyệt đối giữa máy. |
| `level` | Enum | `INFO`, `WARN`, `ERROR` | Mức severity/khả năng hành động. |
| `event` | Enum/string ổn định | `note.local_commit.ok` | Sự kiện theo nghĩa nghiệp vụ. |
| `correlationId` | Opaque string | `cf1d...` | Nối các bước của một thao tác. |
| `commandId` | Opaque string | `R1` trong ví dụ | Liên kết command bền vững. |
| `attemptId` | Opaque string | `H2` | Phân biệt lần HTTP retry. |
| `workRequestId` | UUID | `w-17` trong ví dụ | Liên kết lịch chạy Worker. |
| `accountScopeTag` | Opaque pseudonym | `scope-q7` | Nhận biết đúng/sai owner mà không lộ email. |
| `noteRef` | Opaque/được chính sách cho phép | `ref-p6` | Tuỳ chọn; không log title/body. |
| `sessionGeneration` | Long | `41` | Phát hiện callback phiên cũ, không là credential. |
| `localRevision` | Long | `5` | Xác nhận local edit đúng version. |
| `serverRevision` | String đã kiểm | `S8` | Theo dõi ACK/conflict; validate/redact nếu untrusted. |
| `pendingCount` | Int | `2` | Đo outbox còn việc; scoped account. |
| `durationMs` | Long | `27` | Độ trễ đo bằng đồng hồ monotonic. |
| `outcome` | Enum | `COMMITTED`, `RETRYABLE` | Kết quả được chứng minh. |
| `appVersion` | String ngắn | `0.9.0-test` | Lọc theo bản phát hành. |
| `serverRequestId` | Opaque string | `SR99` | Tra log server cùng request. |

**Không phải event nào cũng cần mọi field.** Ví dụ `note.save.clicked` chưa có `commandId`; `sync.http.timeout` cần `commandId` và `attemptId`; `note.local_commit.ok` cần `commandId` và `localRevision`.

Các field từ backend/intent/HTTP phải được **sanitize, giới hạn chiều dài và whitelist** trước khi ghi. Không copy nguyên exception message hoặc response body vào event để “dễ tìm”.

## 8. Quy ước event names ổn định

Một tập từ vựng mẫu:

| Event | Thời điểm ghi | Chứng minh điều gì? |
|---|---|---|
| `note.save.requested` | ViewModel nhận yêu cầu Lưu. | Ý định của user đã vào UI layer. |
| `note.save.rejected_stale_session` | Request scope không còn active. | Không thực hiện save từ phiên cũ. |
| `note.local_commit.ok` | Room transaction đã commit. | Note + outbox bền vững. |
| `note.local_commit.failed` | Transaction ném lỗi, rollback. | Không được báo local saved. |
| `sync.work.enqueued` | WorkManager enqueue được yêu cầu/hoàn tất theo contract. | Có scheduling request, **chưa** chứng minh Work chạy. |
| `sync.work.started` | CoroutineWorker bắt đầu `doWork`. | Scheduler đã cho Worker chạy. |
| `sync.command.claimed` | Worker lấy command theo owner. | Đã chọn đúng lệnh để thực thi. |
| `sync.http.request_started` | Transport bắt đầu một attempt. | Một request đang được thử. |
| `sync.http.timeout` | Client không nhận kết quả kịp hạn. | **Không biết** server đã commit chưa. |
| `sync.http.response` | Đã nhận response, code/metadata đã kiểm. | Có response, chưa chắc ACK hợp lệ. |
| `sync.command.ack_commit.ok` | Room cập nhật đúng command/sequence. | Local outbox phản ánh server ACK. |
| `sync.command.conflict` | Backend trả conflict verified. | Cần resolve theo policy. |
| `sync.work.retry_scheduled` | Worker yêu cầu retry. | Retry còn phụ thuộc scheduler/constraints. |
| `ui.sync_state.rendered` | UI được giao một state đã gate. | Người dùng thấy local/sync/pending đúng scope. |

**Đặt log sau điểm commit thực**. Không log `note.local_commit.ok` ngay trước câu lệnh `db.withTransaction`, vì transaction có thể rollback.

## 9. Mức log: dùng đúng mục tiêu

| Mức | Khi dùng | Ví dụ |
|---|---|---|
| DEBUG | Chi tiết kỹ thuật cần khi đang điều tra cục bộ, có thể được tắt trong release. | Số row đã quét theo batch, tên state machine. |
| INFO | Các mốc nghiệp vụ bình thường giúp giải thích timeline. | Local commit, Worker started, ACK commit. |
| WARN | Tình huống bất thường nhưng có thể tự phục hồi. | Timeout, stale session result ignored, retry backoff. |
| ERROR | Sự cố cần theo dõi/khắc phục. | DB unavailable, invariants violated, server auth mismatch. |

Không log mọi event recomposition hoặc mọi ký tự gõ vào TextField: sẽ làm chậm UI, tăng nhiễu và tạo nguy cơ lộ dữ liệu. **Một operation có vài mốc rõ ràng thường hữu ích hơn hàng nghìn log dòng text**.

Trong release, định nghĩa allowlist, sampling, storage/retention và sự đồng ý/quyền riêng tư tương ứng. Logcat không nên được coi là kênh lưu trữ dài hạn hay hệ thống audit đáng tin tuyệt đối.

## 10. Không log thông tin nhạy cảm

**Không bao giờ đưa những thông tin sau vào log để chia sẻ/telemetry thông thường:**

- Tiêu đề và nội dung ghi chú, bản nháp, file đính kèm có dữ liệu cá nhân.
- Access token, refresh token, cookie, API key, service account key.
- Mã OTP, mật khẩu, email/số điện thoại/địa chỉ thực, URL chứa token.
- Toàn bộ request/response JSON nếu có note body hoặc thông tin auth.
- SQL query đã bind tham số chứa private text.
- Raw exception/stack trace khi message có thể chứa URL, payload hay user input mà chưa được kiểm soát.

**Cách đúng:** dùng event name, correlation ID ngẫu nhiên, command ID, outcome code, response status code, latency bucket và các số đếm tổng hợp.

```text
SAI:
D/Sync: POST /notes/N01 owner=email@domain.com
D/Sync: Bearer eyJ... body="Kế hoạch tài chính riêng..."
D/Sync: error="Request body ..."

ĐÚNG (minh họa):
I/NotesTrace: event=sync.http.timeout
              corr=C1 cmd=R1 attempt=H1
              ownerTag=scope-q7 retryable=true durationMs=3000
```

Một hash thuần của email/số điện thoại có thể bị dò bằng dictionary; nếu buộc cần liên kết owner phục vụ điều tra, cân nhắc **HMAC có secret giữ ở backend** hoặc opaque identifier nội bộ với phạm vi/retention rõ. Không log `accountId` thật mặc định.

## 11. Logging interface theo kiểu dữ liệu có giới hạn

Thay vì `Log.d(tag, arbitraryString)` rải rác, tạo một interface có schema cố định:

```kotlin
enum class LogLevel { DEBUG, INFO, WARN, ERROR }

enum class TraceEvent {
    NOTE_SAVE_REQUESTED,
    NOTE_LOCAL_COMMIT_OK,
    NOTE_LOCAL_COMMIT_FAILED,
    NOTE_SAVE_REJECTED_STALE,
    SYNC_WORK_STARTED,
    SYNC_COMMAND_CLAIMED,
    SYNC_HTTP_REQUEST_STARTED,
    SYNC_HTTP_TIMEOUT,
    SYNC_HTTP_IO_FAILED,
    SYNC_HTTP_RESPONSE,
    SYNC_ACK_COMMIT_OK,
    SYNC_CONFLICT,
    SYNC_WORK_RETRY_SCHEDULED
}

data class TraceFields(
    val correlationId: String,
    val commandId: String? = null,
    val attemptId: String? = null,
    val workRequestId: String? = null,
    val accountScopeTag: String? = null,
    val sessionGeneration: Long? = null,
    val durationMs: Long? = null,
    val httpStatus: Int? = null,
    val outcome: String? = null
)

interface SafeTraceLogger {
    fun record(
        level: LogLevel,
        event: TraceEvent,
        fields: TraceFields
    )
}
```

**Ưu điểm:** API không có field `noteBody`, `email`, `authorizationHeader`; lỗi nhập nhầm dữ liệu nhạy cảm khó xảy ra hơn so với logger nhận `Map<String,Any>` tùy ý.

**Không tuyệt đối an toàn**: `outcome` hoặc `accountScopeTag` vẫn là String, nên implementation phải kiểm enum/allowlist, độ dài, ký tự điều khiển và nguồn gốc dữ liệu.

## 12. Adapter cho Android Logcat — chỉ ví dụ tối thiểu

```kotlin
import android.util.Log

class AndroidSafeTraceLogger : SafeTraceLogger {
    private val tag = "NotesTrace"

    override fun record(
        level: LogLevel,
        event: TraceEvent,
        fields: TraceFields
    ) {
        // Chỉ format các trường được allowlist.
        val message = buildString {
            append("event=")
            append(event.name)
            append(" corr=")
            append(safeId(fields.correlationId))
            fields.commandId?.let {
                append(" cmd=")
                append(safeId(it))
            }
            fields.attemptId?.let {
                append(" attempt=")
                append(safeId(it))
            }
            fields.workRequestId?.let {
                append(" work=")
                append(safeId(it))
            }
            fields.durationMs?.let {
                append(" durationMs=")
                append(it)
            }
            fields.httpStatus?.let {
                append(" status=")
                append(it)
            }
        }

        when (level) {
            LogLevel.DEBUG -> Log.d(tag, message)
            LogLevel.INFO -> Log.i(tag, message)
            LogLevel.WARN -> Log.w(tag, message)
            LogLevel.ERROR -> Log.e(tag, message)
        }
    }

    private fun safeId(raw: String): String {
        // Cho phép UUID/opaque IDs hợp lệ; thay giá trị bất thường.
        val safePattern = Regex("[A-Za-z0-9_-]{1,64}")
        return raw.takeIf { safePattern.matches(it) }
            ?: "invalid-id"
    }
}
```

**Giới hạn ví dụ:** logger này không phát tất cả metadata và không phải giải pháp central telemetry hoàn chỉnh. Nếu dùng UUID chuẩn có dấu `-` vẫn hợp lệ. `outcome` không được in trực tiếp vì chưa chuẩn hóa. Trong môi trường production nên có serializer JSON an toàn, chính sách sampling, giới hạn độ dài và cơ chế không ghi log nhạy cảm.

Nếu cần ID correlation là UUID dài 36 ký tự, pattern 64 ký tự đủ; tránh tự lấy 8 ký tự rồi coi là unique key vì dễ trùng. Có thể hiển thị bản rút gọn **chỉ để đọc** trong local debug, nhưng khi tra tìm log phải có ID đầy đủ.

## 13. Log từ Compose: sinh ID ở đúng nơi

Tạo correlation ID tại biên hành động người dùng hoặc ViewModel. **Không tạo trong body Composable**, vì recomposition có thể khiến ID thay đổi ngoài ý định.

```kotlin
@Composable
fun NoteEditor(
    titleDraft: String,
    onSaveClick: () -> Unit
) {
    Button(onClick = onSaveClick) {
        Text("Lưu")
    }
}
```

ViewModel tạo ID đúng **một lần cho một lệnh Lưu**:

```kotlin
class EditorViewModel(
    private val repository: NotesRepository,
    private val logger: SafeTraceLogger
) : ViewModel() {

    fun saveTitle(
        scope: AccountScope,
        noteId: String,
        draftTitle: String
    ) {
        val correlation = newCorrelationId()

        logger.record(
            LogLevel.INFO,
            TraceEvent.NOTE_SAVE_REQUESTED,
            TraceFields(
                correlationId = correlation.value,
                sessionGeneration = scope.generation
            )
        )

        viewModelScope.launch {
            repository.saveTitle(
                scope = scope,
                noteId = noteId,
                newTitle = draftTitle,
                correlation = correlation
            )
        }
    }
}
```

**Điều quan trọng:** một cú click tạo một correlation, nhưng nếu business logic debounce/autosave gộp nhiều ký tự thành **một logical edit**, correlation được tạo lúc edit được chốt. Không log `draftTitle`, không tạo correlation mới trong mỗi lần state/recomposition.

Đoạn ví dụ giả định ViewModel có imports/lớp DI, `AccountScope`, `NotesRepository` và lifecycle-ktx phù hợp.

## 14. Ngữ cảnh trace nên là immutable value, không là global mutable

Tạo dữ liệu ngữ cảnh:

```kotlin
data class OperationTrace(
    val correlationId: CorrelationId,
    val accountScopeTag: String,
    val sessionGeneration: Long,
    val commandId: String? = null
) {
    fun withCommand(id: String) = copy(commandId = id)
}
```

Từ ViewModel → Repository:

```kotlin
val trace = OperationTrace(
    correlationId = newCorrelationId(),
    accountScopeTag = "scope-q7",
    sessionGeneration = scope.generation
)
repository.saveTitle(scope, noteId, newTitle, trace)
```

**Không nên:**

```kotlin
object CurrentTrace {
    var correlationId: String? = null
}
```

Hai thao tác Lưu song song có thể ghi đè `CurrentTrace.correlationId` của nhau, làm log R1/R2 lẫn nhau. Tham số immutable/coroutine context được thiết kế đúng giúp tránh lỗi này.

## 15. ThreadLocal/MDC và coroutine: một bẫy thường gặp

Một số hệ logging JVM dùng **MDC (Mapped Diagnostic Context)** hoặc `ThreadLocal` để giữ trace ID. Với coroutine:

- Coroutine có thể suspend rồi resume trên thread khác.
- Thread pool được tái sử dụng giữa nhiều operation.
- WorkManager chạy worker sau khi app process mới khởi động.
- Bất đồng bộ callback từ SDK không nhất thiết giữ MDC như mong muốn.

Vì vậy, **đừng giả định** gọi `MDC.put("correlationId", C1)` ở ViewModel sẽ khiến mọi log trong `withContext(Dispatchers.IO)`, Retrofit callback và CoroutineWorker tự có C1.

Các lựa chọn:

1. **Truyền tham số trace** tường minh qua các tầng — đơn giản, dễ test, phù hợp bài.
2. Khi dùng thư viện hỗ trợ, gắn context qua coroutine-context element đã được kiểm thử để MDC được giữ đúng khi dispatcher đổi.
3. Dùng distributed tracing SDK (ví dụ OpenTelemetry) có context propagation phù hợp; vẫn phải **persist correlation ở outbox** vì process death làm mất memory context.
4. Với callback ngoài coroutine, wrap event ở ranh giới và copy trace từ request object.

**Không ghi correlation ID trong một singleton toàn ứng dụng** rồi lấy lại khi Worker chạy: ID có thể thuộc thao tác khác hoặc mất sau process death.

## 16. Trace tại Room transaction: ghi đúng trước và sau commit

Một command sync phải giữ được mối liên kết sau khi app bị kill:

```kotlin
@Entity(
    tableName = "sync_outbox",
    primaryKeys = ["accountId", "commandId"]
)
data class OutboxCommandEntity(
    val accountId: String,
    val commandId: String,
    val noteId: String,
    val correlationId: String,
    val frozenTitle: String,
    val localSequence: Long,
    val status: String
)
```

`correlationId` và `commandId` được tạo một lần cho logical edit, lưu bền **cùng lệnh**. Các thao tác phải có transaction:

```kotlin
suspend fun commitLocalTitle(
    db: NotesDatabase,
    scope: AccountScope,
    noteId: String,
    title: String,
    trace: OperationTrace,
    logger: SafeTraceLogger
): String {
    val commandId = newCommandId()

    try {
        db.withTransaction {
            check(db.sessionGateDao().isActive(scope))
            val note = db.notesDao().find(scope.accountId, noteId)
                ?: error("Missing note")

            val nextSeq = note.localSequence + 1L

            db.notesDao().updateTitle(
                scope.accountId,
                noteId,
                title,
                nextSeq
            )
            db.outboxDao().insert(
                OutboxCommandEntity(
                    accountId = scope.accountId,
                    commandId = commandId,
                    noteId = noteId,
                    correlationId = trace.correlationId.value,
                    frozenTitle = title,
                    localSequence = nextSeq,
                    status = "PENDING"
                )
            )
        }

        // Log sau khi withTransaction trả về thành công.
        logger.record(
            LogLevel.INFO,
            TraceEvent.NOTE_LOCAL_COMMIT_OK,
            TraceFields(
                correlationId = trace.correlationId.value,
                commandId = commandId,
                accountScopeTag = trace.accountScopeTag,
                sessionGeneration = trace.sessionGeneration
            )
        )
        return commandId
    } catch (e: Exception) {
        // Không log e.message nếu có thể chứa dữ liệu nhập của user.
        logger.record(
            LogLevel.ERROR,
            TraceEvent.NOTE_LOCAL_COMMIT_FAILED,
            TraceFields(
                correlationId = trace.correlationId.value,
                commandId = commandId,
                accountScopeTag = trace.accountScopeTag
            )
        )
        throw e
    }
}
```

`NotesDatabase`/DAOs/`AccountScope` là abstraction của ứng dụng, chưa phải một file có thể compile độc lập. Bản production phải phân biệt `CancellationException` (được truyền lại, không coi như lỗi nghiệp vụ cần retry vô hạn) và phân loại I/O/unique violations rõ.

**Chi tiết quan trọng:** nếu log `LOCAL_COMMIT_OK` thất bại vì logger lỗi, không được rollback transaction đã commit; logger là quan sát, không nên trở thành một điều kiện làm hỏng nghiệp vụ. Implementation logging cần fail-safe.

## 17. Không log “commit thành công” trong transaction chưa kết thúc

Ví dụ lỗi:

```kotlin
db.withTransaction {
    notesDao.updateTitle(...)
    logger.record(
        LogLevel.INFO,
        TraceEvent.NOTE_LOCAL_COMMIT_OK,
        fields
    )
    outboxDao.insert(...) // Có thể ném lỗi và rollback tất cả.
}
```

Log báo thành công ở thời điểm **sai**: transaction có thể rollback sau log. Điều này khiến điều tra bug bị đánh lạc hướng.

Một timeline tốt nên có:

```text
note.save.requested        corr=C1
note.local_commit.ok       corr=C1 cmd=R1
sync.work.enqueued         corr=C1 cmd=R1  # nếu enqueue thành công
sync.work.started          corr=C1 cmd=R1
...
```

Nếu Room commit xong nhưng app chết trước khi enqueue, **chính khoảng trống giữa `local_commit.ok` và `work.enqueued`** cho thấy lý do cần startup reconciliation. Nhưng khi logcat không còn do process kill, **outbox row** mới là bằng chứng còn tồn tại, không phải sự vắng mặt của log.

## 18. Phân biệt log của Room, Flow và UI

Một ViewModel có thể nhận liên tiếp:

```text
Room emits note title = A2
Outbox count = 1
UI renders "Đã lưu trên máy" (pending=1)
Worker starts
Outbox count = 0 after ACK R1
UI renders "Đã đồng bộ"
```

**Không đồng nhất:**

- Room `Flow` phát A2: local DB đã đổi, nhưng không chứng minh server biết.
- WorkManager `SUCCEEDED`: work kết thúc theo code, chưa chắc mọi command được ACK nếu code lỗi.
- HTTP status `200`: cần xác minh body/command ID/sequence và transaction ACK local.
- UI text “Đã đồng bộ”: chỉ là **kết quả chiếu state**; phải trace ngược về outbox/ACK.
- Compose recomposition: có thể diễn ra nhiều lần vì các state khác; không tạo thêm save command.

Một event `ui.sync_state.rendered` nên ghi **state enum + pending count + scope tag**, không in nội dung ghi chú hay toàn bộ danh sách notes.

## 19. Từ WorkManager WorkRequest sang command đã tồn tại

WorkManager chỉ là scheduler. Đừng lấy `WorkInfo.id` làm định danh nghiệp vụ của lệnh sync.

Ví dụ chuẩn bị WorkRequest:

```kotlin
val request = OneTimeWorkRequestBuilder<SyncWorker>()
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .build()

workManager.enqueueUniqueWork(
    "notes-outbox-sweep",
    ExistingWorkPolicy.KEEP,
    request
)
```

Khi log:

- `workRequestId` lấy từ `request.id` để biết WorkManager đã lên lịch cái gì.
- `commandId` vẫn nằm trong Room outbox, có thể **nhiều command trên một Worker**.
- `correlationId` của từng command được đọc từ outbox.
- Nếu Worker chưa chạy vì offline/Doze/constraint, không tự log `http.timeout`.
- `KEEP` có race: một Worker sắp kết thúc, edit mới đến làm enqueue thứ hai bị bỏ qua; **reconcile pending outbox** tại các điểm hợp lệ.

**Không nhét note content, token hoặc hàng trăm command vào WorkRequest `Data`** chỉ để mang correlation ID. Room làm nguồn bền vững; Data chỉ nên chứa routing metadata tối thiểu nếu cần.

## 20. Một Worker có thể xử lý nhiều correlation ID

Ví dụ:

```text
workRequestId = W17

R1 (corr C1) → A/N01 → HTTP H1 → ACK
R2 (corr C2) → A/N02 → HTTP H2 → timeout
R3 (corr C3) → A/N03 → deferred due to auth
```

Log đúng:

```text
sync.work.started    work=W17
sync.command.claimed work=W17 corr=C1 cmd=R1
sync.http.response   work=W17 corr=C1 cmd=R1 attempt=H1 status=200
sync.command.ack_commit.ok work=W17 corr=C1 cmd=R1
sync.command.claimed work=W17 corr=C2 cmd=R2
sync.http.timeout    work=W17 corr=C2 cmd=R2 attempt=H2
sync.work.retry_scheduled work=W17 corr=C2 cmd=R2
```

**Sai:** gán toàn bộ log Worker là `corr=C1` vì đó là command đầu tiên. Nếu một Worker xử lý nhiều command, **work-level context và command-level context là hai tầng khác nhau**.

## 21. Theo dõi attempt mới khi retry R1

Hai request cùng một command:

```text
Attempt 1:
  corr=C1 cmd=R1 attempt=H1
  request_started → timeout
  Kết luận: client chưa nhận ACK; server có thể đã commit.

Attempt 2:
  corr=C1 cmd=R1 attempt=H2
  request_started → response=200
  server có thể trả kết quả idempotent đã lưu.
  ack_commit.ok → R1 ACKED
```

**Giữ nguyên:**
- `correlationId=C1`;
- `commandId=R1`;
- payload bất biến (ví dụ title “Kế hoạch A2”, không log nội dung);
- key idempotency backend đã định nghĩa.

**Cấp mới:** `attemptId` mỗi HTTP attempt; `serverRequestId` cho từng request tới backend. WorkRequest ID có thể giữ hoặc thay theo cách scheduler/retry, **không dùng nó để xác định request là mới về nghiệp vụ**.

Một retry của R1 tạo correlation C9/command R9 mới là lỗi nếu server cần exactly-once effect. Một sửa tiếp của user thành “Kế hoạch A3” mới cần R2/C2.

## 22. Truyền correlation ID qua HTTP mà không biến nó thành quyền truy cập

Khi Worker đọc command R1 từ Room, nó lấy đúng `correlationId=C1` đã lưu cùng command, tạo `attemptId=H1` mới cho lần HTTP này và gửi kèm ngữ cảnh chẩn đoán. Ví dụ hệ thống tự định nghĩa header `X-Correlation-ID`; tên header **không phải yêu cầu bắt buộc của Android/Google**.

```kotlin
data class SendContext(
    val correlationId: String,
    val commandId: String,
    val attemptId: String
)

data class UpdateNoteRequest(
    val title: String,
    val localSequence: Long
)

data class ServerAck(
    val commandId: String,
    val accountId: String,
    val acknowledgedSequence: Long,
    val serverRevision: String
)

interface NotesHttpApi {
    @POST("v1/notes/{noteId}/update")
    suspend fun updateNote(
        @Header("Authorization") authorization: String,
        @Header("X-Correlation-ID") correlationId: String,
        @Header("Idempotency-Key") idempotencyKey: String,
        @Path("noteId") noteId: String,
        @Body body: UpdateNoteRequest
    ): ServerAck
}
```

`@POST`, `@Header`, `@Path` và `@Body` đến từ Retrofit. Đây là **contract minh họa**; server phải xác thực token, tenant/owner, revision và command bất biến trước khi cho sửa ghi chú.

- `X-Correlation-ID`: phục vụ **tìm log**; có thể được truyền đến backend và các service.
- `Idempotency-Key`: dùng **command ID** theo contract server để retry không gây hiệu lực hai lần.
- `Authorization`: xác thực danh tính. Correlation ID **không được** dùng thay permission/authentication.
- `attemptId`: có thể chỉ nằm ở log client, không cần gửi qua mạng trừ khi hệ thống cần; tạo mới ở **ranh giới một lần thử HTTP**.

Backend phải xem header do client gửi là **dữ liệu không tin cậy**: giới hạn chiều dài/ký tự, không đưa vào SQL động, không chấp nhận CRLF/control characters, không dùng làm quyền truy cập. Phía server có thể tạo `serverRequestId` riêng và trả lại cho client để hỗ trợ đối chiếu.

## 23. HTTP logging interceptor: phân biệt logical attempt và network exchange

Một HTTP request ở tầng repository có thể qua nhiều lớp:

```text
Worker: send R1 attempt H1
  → Retrofit call
    → OkHttp application interceptor
      → network exchange (có thể redirect/retry thấp hơn)
        → server receives request SR98
```

- Một **application interceptor** thường quan sát một logical call, không tự đếm chính xác mọi network exchange.
- Một **network interceptor** gần request mạng thực hơn, nhưng không chạy trong một số tình huống lỗi sớm/cache.
- WorkManager cũng có số lần chạy `runAttemptCount`, không đồng nghĩa số HTTP exchanges.
- Nếu bạn cần ID riêng cho từng **transport network exchange**, thiết kế instrumentation ở tầng network có ngữ nghĩa tương ứng; nếu chỉ cần retry nghiệp vụ, cấp attempt ID **mỗi lần Worker gọi gửi R1**.

Ví dụ interceptor đo độ trễ nhưng **không log body/header**:

```kotlin
import android.os.SystemClock
import java.io.IOException
import okhttp3.Interceptor
import okhttp3.Response

class SafeTimingInterceptor(
    private val trace: SafeTraceLogger,
    private val fieldsForCall: (String?) -> TraceFields
) : Interceptor {

    override fun intercept(
        chain: Interceptor.Chain
    ): Response {
        val request = chain.request()

        // Header chỉ được phép chứa opaque ID đã kiểm định.
        // Không dump request.headers hoặc body.
        val fields = fieldsForCall(
            request.header("X-Correlation-ID")
        )

        val startNs = SystemClock.elapsedRealtimeNanos()
        return try {
            val response = chain.proceed(request)
            val elapsedMs =
                (SystemClock.elapsedRealtimeNanos() - startNs) /
                    1_000_000L

            trace.record(
                LogLevel.INFO,
                TraceEvent.SYNC_HTTP_RESPONSE,
                fields.copy(
                    durationMs = elapsedMs,
                    httpStatus = response.code
                )
            )
            response
        } catch (e: IOException) {
            val elapsedMs =
                (SystemClock.elapsedRealtimeNanos() - startNs) /
                    1_000_000L

            // IOException bao gồm cả DNS/TLS/reset và timeout.
            // Phân loại thêm failure code khi có phase context.
            trace.record(
                LogLevel.WARN,
                TraceEvent.SYNC_HTTP_IO_FAILED,
                fields.copy(
                    durationMs = elapsedMs,
                    outcome = "IO_FAILURE_UNCLASSIFIED"
                )
            )
            throw e
        }
    }
}
```

**Phân loại đúng là quan trọng:** nhánh bắt mọi `IOException` ghi `SYNC_HTTP_IO_FAILED` (chưa xác định cụ thể), không tự gọi tất cả là timeout. Chỉ dùng `SYNC_HTTP_TIMEOUT` khi có bằng chứng phân loại là timeout; có thể thêm failure code sau khi xác định phase/lỗi. Log phân loại sai khiến báo cáo kết luận nhầm chất lượng mạng.

Một interceptor không nên đọc toàn bộ response body, parse JSON bất đồng bộ không cần thiết hay khiến stream bị tiêu thụ trước Retrofit.

## 24. Phân loại lỗi network có thể hành động

| Loại | Ví dụ dấu hiệu | Có tự động retry? |
|---|---|---|
| `CONNECT_TIMEOUT` | Không thiết lập kết nối trong hạn. | Có thể, nếu command idempotent. |
| `READ_TIMEOUT` | Chờ server response quá lâu. | Có thể, nhưng **server có thể đã commit**. |
| `DNS_FAILURE` | Không phân giải host. | Thường retry có backoff, điều kiện mạng. |
| `TLS_FAILURE` | Lỗi xác thực certificate/handshake. | Không retry vô hạn; cần điều tra cấu hình. |
| `HTTP_401/403` | Credential không hợp lệ hoặc thiếu quyền. | Refresh/re-auth theo policy; không lấy token khác owner. |
| `HTTP_409/412` | Conflict/revision mismatch. | Resolve conflict, không retry y nguyên vô hạn. |
| `HTTP_429` | Rate limited. | Theo `Retry-After`/backoff và policy API. |
| `HTTP_5XX` | Server lỗi tạm thời. | Retry idempotent có giới hạn/backoff. |
| `CANCELLED` | Coroutine/job bị hủy. | Không biến thành HTTP error tự động. |

Một `java.net.SocketTimeoutException` có thể xảy ra ở nhiều pha transport; đừng luôn gán chính xác `READ_TIMEOUT` nếu thiếu phase information. Một exception message có thể chứa URL/query hoặc dữ liệu người dùng; **không in raw message** vào telemetry chưa qua kiểm soát.

Trong Kotlin coroutines, `CancellationException` cần được lan truyền đúng khi hủy có chủ đích. Không catch mọi `Exception` để log “network timeout” rồi `Result.retry()` vô hạn.

## 25. Timestamp UTC, monotonic và sai lệch đồng hồ

Ba mốc thường gặp:

| Loại | Công cụ | Dùng cho |
|---|---|---|
| Wall-clock UTC | `Instant.now()` ở client/server. | Lọc khoảng thời gian, hiển thị lịch trên dashboard. |
| Monotonic Android | `SystemClock.elapsedRealtimeNanos()`. | Tính duration local, không bị đổi giờ hệ thống. |
| Server ingress/commit | Timestamp backend + revision/sequence. | Xác minh server nhận và commit lệnh. |

Ví dụ:

```text
Client UTC 10:00:01.000 : HTTP request started
Server UTC 09:59:59.700 : DB commit R1
Client UTC 10:00:01.250 : received response

Nếu server lệch -1,5s, không có nghĩa server commit
trước khi client gửi request.
```

Đo duration ở Android:

```kotlin
val t0 = SystemClock.elapsedRealtimeNanos()
val response = api.updateNote(/* ... */)
val elapsedMs =
    (SystemClock.elapsedRealtimeNanos() - t0) / 1_000_000L
```

Không trừ đồng hồ monotonic Android với đồng hồ server. Để chứng minh ordering, ưu tiên **command sequence**, server revision, idempotency ledger, trace parent-child và ACK identity; wall-clock là công cụ xấp xỉ khi clock có skew.

## 26. Process death: correlation phải sống lâu hơn ViewModel

Một lỗi thường gặp:

```text
T0 ViewModel tạo C1.
T1 Room commit note + command R1, nhưng không lưu C1.
T2 Android kill process.
T3 Worker được tạo trong process mới.
T4 Worker tạo C99, không thể nối log với lần Lưu C1.
```

Thiết kế đúng:

```text
Room sync_outbox:
  accountId = A
  commandId = R1
  correlationId = C1
  frozenPayload = [được lưu, không ghi ra log]
  status = PENDING

Khi process khởi động lại:
  worker đọc C1/R1 từ outbox
  tạo attempt H2 mới
  log corr=C1 cmd=R1 attempt=H2
```

Không cần đặt correlation trong một singleton toàn process. Room outbox đã là nguồn bền vững của command; **logging context phải đi cùng command**. Nếu note đã commit nhưng app chết trước enqueue, phải có startup/sweep reconciliation tìm command pending. Logcat bị mất một phần **không có nghĩa** command đã mất.

## 27. Ví dụ điều tra: ACK bị mất sau server commit

Một timeline đã redact:

```text
Client:
10:00:00.001 note.save.requested         corr=C1 scopeTag=q7
10:00:00.022 note.local_commit.ok        corr=C1 cmd=R1
10:00:02.000 sync.work.started           work=W17
10:00:02.010 sync.command.claimed        corr=C1 cmd=R1 work=W17
10:00:02.020 sync.http.request_started   corr=C1 cmd=R1 attempt=H1
10:00:05.021 sync.http.timeout           corr=C1 cmd=R1 attempt=H1

Server:
09:59:59.650 request.received            corr=C1 cmd=R1 req=SR98
09:59:59.700 database.commit             cmd=R1 serverRev=S8

Client retry:
10:00:12.040 sync.http.request_started   corr=C1 cmd=R1 attempt=H2
10:00:12.100 sync.http.response          corr=C1 cmd=R1 attempt=H2 status=200
10:00:12.116 sync.command.ack_commit.ok  corr=C1 cmd=R1
```

Những kết luận có căn cứ:

1. Local commit thành công và có một command logic R1.
2. Server ledger xác nhận **R1 đã commit**, dù client H1 timeout.
3. H2 phải được server nhận diện là **retry cùng R1** và trả ACK mà không apply hiệu lực hai lần.
4. Sau ACK commit, R1 đã được ghi nhận local; nếu UI vẫn báo pending, cần kiểm R2 hoặc projection UI.
5. Timestamp server nhỏ hơn client không chứng minh sai thứ tự vì có clock skew.

Không được kết luận “server không nhận lệnh” chỉ vì log client có timeout.

## 28. Bug retry sinh command mới: nhận biết trên trace

```text
note.local_commit.ok corr=C1 cmd=R1
sync.http.timeout   corr=C1 cmd=R1 attempt=H1

Lần retry lỗi:
note.local_commit.ok corr=C9 cmd=R9
sync.http.response  corr=C9 cmd=R9 attempt=H2 status=200
```

Nếu user **không tạo một chỉnh sửa mới**, R9 là tín hiệu bug: Worker có thể gọi lại `saveTitle` thay vì gửi frozen outbox R1. Server có thể xem R1 và R9 là hai command độc lập → double effect hoặc ghi sai revision.

Cần xác minh bằng **Room outbox và server idempotency ledger**; log chỉ gợi ý vấn đề. Cách sửa: retry **R1/C1** với frozen payload cũ, chỉ tạo attempt ID mới.

## 29. Đổi tài khoản A→B→A: log hỗ trợ, không thay quyền

Fixture:

```text
A/N01 = "Kế hoạch A"
B/N01 = "Báo cáo B"

T0: A/gen41 lưu R1/C1, HTTP H1 đang pending.
T1: User chuyển B/gen42.
T2: User quay lại A/gen43.
T3: Response H1/A/gen41 đến muộn.
```

Event mẫu:

```text
session.switch.started    from=A41 to=B42
sync.result.ignored      corr=C1 cmd=R1 reason=STALE_SESSION
session.switch.started    from=B42 to=A43
sync.command.reconciled  corr=C1 cmd=R1 scopeTag=q7
```

Trong production, các ký hiệu A/B chỉ để học; nếu owner ID thật là thông tin riêng tư, dùng **scope tag đã pseudonymize** thay vì log account ID/email.

Bất biến:

- Response A/gen41 không được publish lên UI B/gen42 hoặc làm sai A/gen43.
- Không dùng credential B để gửi command R1 của A.
- ACK cập nhật theo `(accountId,commandId,sequence)`; A/N01 và B/N01 hợp lệ cùng note ID.
- Outbox R1 của A đã commit có thể được tiếp tục khi A đăng nhập lại gen43 theo chính sách; generation không phải lý do xóa command.
- Server phải kiểm identity/authorization thực tế, không tin header correlation hoặc field owner từ client.

## 30. Lỗi ABA: account giống nhau nhưng phiên đã đổi

```text
Captured at request: account=A, generation=41
Current at callback:  account=A, generation=43

So accountId thôi → tưởng hợp lệ.
So (accountId,generation) → phát hiện stale callback.
```

```kotlin
data class AccountScope(
    val accountId: String,
    val generation: Long
)

fun mayPublish(
    requested: AccountScope,
    current: AccountScope?
): Boolean = requested == current
```

Khi bỏ callback cũ, event nên là `sync.result.ignored`/`ui.result.ignored` và reason code `STALE_SESSION`, không log note body. Kiểm scope tại **biên publish/transaction**, vì một check trước một thao tác suspend dài vẫn có thể bị race sau đó.

## 31. Dùng log để xác định ranh giới lỗi

```mermaid
flowchart TD
    A["User báo note chưa sync"] --> B{"Có note.save.requested?"}
    B -->|Không| C["Kiểm Compose event/ViewModel dispatch"]
    B -->|Có| D{"Có note.local_commit.ok?"}
    D -->|Không| E["Kiểm transaction và DB thực"]
    D -->|Có| F{"Outbox command còn?"}
    F -->|Không| G["Kiểm atomicy, cleanup, corruption"]
    F -->|Có| H{"Worker từng chạy?"}
    H -->|Không rõ| I["Kiểm WorkInfo, constraints, app force-stop"]
    H -->|Có| J{"Có HTTP attempt?"}
    J -->|Không| K["Kiểm owner gate, claim, auth"]
    J -->|Có| L{"Server có commit command?"}
    L -->|Không rõ| M["Đối chiếu server request/ledger"]
    L -->|Có| N{"ACK local commit đúng?"}
    N -->|Không| O["Kiểm timeout/ACK DAO/sequence/retry"]
    N -->|Có| P["Kiểm R2 pending và UI projection"]
```

**Log vắng mặt không chắc sự kiện chưa xảy ra**: log level có thể tắt, Logcat buffer đã ghi đè, telemetry sampling bỏ event hoặc process chết. Đối chiếu Room, WorkInfo và server ledger để có bằng chứng tin cậy.

## 32. Logcat: lọc tag và correlation

Trên thiết bị test/ADB được phép:

```bash
adb logcat -s NotesTrace:I
```

Trong Android Studio Logcat, chọn process app, lọc tag `NotesTrace` và tìm chuỗi `corr=<correlation-id>`. Để đối chiếu backend, dùng server request ID được trả và tracing/log search theo contract.

Các lưu ý:

- Buffer Logcat có thể xoay vòng, không phải lưu trữ audit dài hạn.
- Logcat chứa dữ liệu của môi trường thiết bị; không chia sẻ dump thô chưa redact.
- DEBUG thường bị tắt trong release, không suy “không có log” = “không có hành động”.
- Khi cần chẩn đoán qua máy/phiên, thu thập telemetry theo privacy/consent/retention đúng chính sách.
- Đừng bật OkHttp body logging chứa token/note trên production chỉ để tìm vấn đề.

## 33. Đọc một correlation trace theo từng tầng

| Tầng | Event | Được phép kết luận |
|---|---|---|
| Compose/ViewModel | `note.save.requested` | Có ý định Lưu đi vào ViewModel. |
| Room | `note.local_commit.ok` | Note và outbox transaction đã commit. |
| WorkManager | `sync.work.enqueued` | Có yêu cầu scheduling; chưa chắc Worker chạy. |
| Worker | `sync.work.started` | `doWork` được scheduler kích hoạt. |
| Outbox | `sync.command.claimed` | Worker chọn command thuộc owner cụ thể. |
| HTTP | `sync.http.request_started` | Một attempt gửi được bắt đầu. |
| Server | `server.command.committed` | Backend ledger đã commit effect của command. |
| HTTP | `sync.http.response` | Client nhận response, chưa chắc ACK đã apply. |
| Room | `sync.command.ack_commit.ok` | Local outbox ACK đúng command/sequence. |
| UI | `ui.sync_state.rendered` | State được render sau session gate. |

Ở mỗi bước, đặt dấu thời gian/duration và outcome phù hợp; **đừng ghi thành công trước thao tác có thể rollback**. Khi không thấy event, xem nó là điểm điều tra chứ không là kết luận tuyệt đối.

## 34. Metric, log, tracing và ledger khác nhau

| Dạng | Mục đích tốt nhất | Giới hạn |
|---|---|---|
| **Structured logs** | Truy timeline một command qua ID. | Có thể thiếu do sampling/retention. |
| **Metrics** | Theo dõi tỷ lệ lỗi, p95 latency, backlog. | Không tự giải thích một giao dịch cụ thể. |
| **Distributed traces** | Xem span tree, cross-service latency. | Cần context propagation và sampling. |
| **DB/audit ledger** | Chứng minh dữ liệu/ACK/owner/hiệu lực. | Không ghi chi tiết mọi pha timing. |

Ví dụ metric hợp lý:

```text
sync_command_attempt_total{outcome="timeout"}
sync_command_attempt_total{outcome="ack"}
sync_outbox_pending_count{scope_class="active"}
sync_ack_latency_ms (histogram)
sync_stale_callback_ignored_total
```

**Không đặt `correlationId`, `commandId`, `noteId`, email hoặc account ID làm nhãn metric**: cardinality bùng nổ, tăng chi phí và có thể lộ metadata. Các ID nằm trong log/trace có policy bảo mật, còn metric chỉ dùng dimension ít giá trị.

## 35. Distributed tracing, W3C traceparent và OpenTelemetry

Một ứng dụng lớn có thể dùng distributed tracing:

- `traceId` định danh một trace; `spanId` cho một đơn vị công việc.
- `traceparent` theo W3C truyền trace context giữa các service đã instrument.
- `correlationId` là **ID nghiệp vụ**; không bắt buộc trùng traceId.
- `commandId` là **idempotency key**, không được thay bởi traceId.
- `baggage` có thể lan dữ liệu sang nhiều service, vì vậy **không đưa email, note title/body, token** vào baggage.

Với outbox offline và Worker chạy sau nhiều giờ, có thể tạo trace mới cho Worker, **link về correlation ID của command** hoặc dùng span link thay vì giữ một span mở trong thời gian offline vô hạn. Trace SDK cần được cấu hình phù hợp security/privacy; không tự chế header `traceparent` bằng chuỗi không hợp lệ.

Nguồn: [W3C Trace Context](https://www.w3.org/TR/trace-context/) và [OpenTelemetry](https://opentelemetry.io/docs/).

## 36. Log volume, sampling và chi phí

Giả sử 10.000 lần Lưu/ngày, mỗi lần tạo 8 sự kiện INFO, kích thước trung bình mỗi sự kiện sau serializer ~250 byte:

```text
10.000 × 8 = 80.000 events/ngày
80.000 × 250 = 20.000.000 bytes/ngày
≈ 19,1 MiB/ngày trước index, network, metadata khác.
```

**Đây là ước lượng minh họa**, không phải dung lượng hệ thống thật.

- Chỉ giữ events có ích; không log mỗi phím gõ hoặc recomposition.
- DEBUG có thể sampling/tắt ở release; lỗi nghiêm trọng cần tín hiệu phù hợp.
- Rate limit khi retry lỗi liên tục, không ghi file vô hạn.
- Xác định retention, truy cập, consent và chính sách dữ liệu trước khi gửi telemetry.
- Log formatting/serialization không được block main thread hay giữ toàn bộ notes trong RAM.
- Có cơ chế xóa dữ liệu quan sát theo policy riêng, không nhầm với xóa note trong Room.

## 37. Test đơn vị: giữ C1/R1, thay H1/H2

Dùng logger trong bộ nhớ để assert schema:

```kotlin
data class RecordedEvent(
    val level: LogLevel,
    val event: TraceEvent,
    val fields: TraceFields
)

class InMemoryTraceLogger : SafeTraceLogger {
    val events = mutableListOf<RecordedEvent>()

    override fun record(
        level: LogLevel,
        event: TraceEvent,
        fields: TraceFields
    ) {
        events += RecordedEvent(level, event, fields)
    }
}
```

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class RetryTraceTest {
    @Test
    fun retryPreservesLogicalIdentity() {
        val logger = InMemoryTraceLogger()

        for (attempt in listOf("H1", "H2")) {
            logger.record(
                LogLevel.INFO,
                TraceEvent.SYNC_HTTP_REQUEST_STARTED,
                TraceFields(
                    correlationId = "C1",
                    commandId = "R1",
                    attemptId = attempt
                )
            )
        }

        val attempts = logger.events.map { it.fields }
        assertEquals(2, attempts.size)
        assertTrue(
            attempts.all {
                it.correlationId == "C1" &&
                    it.commandId == "R1"
            }
        )
        assertTrue(
            attempts[0].attemptId != attempts[1].attemptId
        )
    }
}
```

**Giới hạn:** test tự ghi log không chứng minh repository/Worker thật giữ ID. Test integration phải drive **code production** với fake transport và assert event do code thực phát, không chỉ tự gọi logger.

## 38. Kiểm thử Room sau process death và WorkManager retry

Một kế hoạch integration test:

```text
Given:
  A/N01 và B/N01 khác owner, cùng noteId
  Repository save A/N01 → Room outbox R1 corr=C1
  Fake server được cấu hình commit R1 nhưng timeout response H1

When:
  Đóng Room database, khởi tạo DB instance mới trên cùng file
  Worker truy vấn pending R1
  Worker retry H2 và backend trả ACK idempotent

Then:
  R1.correlationId vẫn C1
  R1.commandId vẫn R1
  H1 và H2 khác nhau
  Room ACK đúng (A,R1,sequence)
  Room B/N01 không thay đổi
  Backend chỉ có một effective commit
```

Không dùng database in-memory đơn thuần để giả lập process death và kết luận dữ liệu bền. Nếu test có process restart thật, kiểm PID/lifecycle và thử thêm trường hợp chết giữa DB commit và enqueue WorkManager.

## 39. Test privacy ở cả nhánh thành công và nhánh lỗi

Một logger có schema tốt vẫn có thể bị sử dụng sai bởi các adapter hoặc thư viện HTTP khác. Kiểm sự vắng mặt của dữ liệu nhạy cảm tại **sink thực**:

```text
Synthetic test data:
  noteTitle = "PRIVATE_FAKE_TITLE_SENTINEL_123"
  accessToken = "FAKE_TOKEN_SENTINEL_789"
  email = "fake-private@example.invalid"

Drive:
  save success
  Room rollback
  HTTP 401
  HTTP timeout sau server commit
  WorkManager retry
  crash report breadcrumb

Assert:
  Không sink nào chứa PRIVATE_FAKE_TITLE_SENTINEL_123
  Không sink nào chứa FAKE_TOKEN_SENTINEL_789
  Không sink nào chứa fake-private@example.invalid
  Log vẫn có C1/R1/H1/H2/outcome an toàn.
```

Khi viết test JVM:

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Test

fun assertNoSensitiveMarkers(
    serializedSink: String,
    markers: List<String>
) {
    markers.forEach { marker ->
        assertFalse(
            "Sensitive test marker leaked",
            serializedSink.contains(marker)
        )
    }
}
```

**Cần thu output từ logger/telemetry interceptor/Crashlytics test adapter thật**, không chỉ dựng một log sạch rồi assert nó không chứa secret. Đặc biệt, `Throwable.message`, URL có query và SDK network-body logging có thể vô tình đưa dữ liệu vào log mà kiểu `TraceFields` của ứng dụng không có.

## 40. Test A→B→A: nhìn cả dữ liệu và correlation

Sắp đặt thứ tự bằng fake HTTP response barrier:

```text
A/gen41:
  note.save.requested corr=C1
  note.local_commit.ok corr=C1 cmd=R1
  sync.http.request_started corr=C1 cmd=R1 attempt=H1

B/gen42:
  session switched
  UI phải chỉ hiện B/N01 hoặc state trung tính
  A/41 response đến muộn và bị bỏ ở UI

A/gen43:
  authenticated lại
  reconcile R1 pending/ACK từ server theo owner A
  retry H2 giữ corr=C1 cmd=R1
```

Assertions:

1. Không có state UI đã render nào chứa title/body A khi session B active.
2. Room B/N01 không đổi, kể cả note ID trùng N01.
3. Không có request chứa command R1 với credential B.
4. Callback A/gen41 không ghi đè state A/gen43.
5. Có đường recover R1 của A hợp lệ, không xóa command đã commit vì generation cũ.
6. Log có đủ C1/R1/H1/H2 và reason `STALE_SESSION` để điều tra, nhưng **không chứa private note text hoặc token**.

Một trace hoàn chỉnh không thể thay thế assertions ở Room/backend/UI. Nó giúp biết lỗi nằm đâu khi assertion thất bại.

## 41. Ma trận kiểm thử log có mã tương quan

| ID | Điều kiện/sự kiện | Kết quả cần quan sát |
|---|---|---|
| T01 | User bấm Lưu một lần | Một logical correlation C1. |
| T02 | Compose recompose nhiều lần | Không sinh thêm command/correlation vì render. |
| T03 | Room note + outbox commit | `local_commit.ok` chỉ sau commit, cùng C1/R1. |
| T04 | Room transaction rollback | Không có success giả, không orphan command. |
| T05 | Offline lúc enqueue | Outbox R1 còn, Work chờ constraint. |
| T06 | Process chết, Worker chạy lại | Worker đọc C1/R1 từ Room, không tạo C9/R9. |
| T07 | WorkRequest ID thay khi reschedule | Command ID bền vững vẫn R1. |
| T08 | Một Worker xử lý R1/R2 | C1/C2 tách biệt ở command-level logs. |
| T09 | HTTP timeout trước server commit | Retry command R1 có H2, không double-effect. |
| T10 | HTTP timeout **sau** server commit | Backend replay idempotent cho R1. |
| T11 | Server trả 200 nhưng Room ACK rollback | Không có `ack_commit.ok`, outbox chưa ACK. |
| T12 | R1 ACK còn R2 PENDING | UI không báo toàn note “Đã đồng bộ”. |
| T13 | A/N01, B/N01 trùng ID | Logs scoped; DB B không bị A ghi đè. |
| T14 | A→B→A, A/gen41 callback muộn | Không publish lên A/gen43 hoặc B/gen42. |
| T15 | Credential A hết hạn | Worker không lấy credential B cho R1. |
| T16 | Correlation header quá dài/chứa newline | Backend reject/sanitize, không injection. |
| T17 | HTTP error có URL chứa secret | Không log raw URL/exception message. |
| T18 | Force-stop ứng dụng | Không yêu cầu Worker chạy khi app còn stopped. |
| T19 | Commit Room trước enqueue, app kill | Startup reconciliation tìm lại pending R1. |
| T20 | Room migration thêm correlation field | ID được giữ/backfill theo policy, migration không mất note. |
| T21 | Server trả 409/412 | Event conflict, không log ACK và không tự xóa R1. |
| T22 | HTTP 401/403 | Log mã lỗi/owner tag, không Bearer token. |
| T23 | HTTP 429/503 | Retry/backoff có giới hạn, giữ R1. |
| T24 | H1/H2 là hai HTTP attempts | Attempt ID và server request ID khác nhau. |
| T25 | Backend đã ACK, UI cache cũ | Đối soát Room pending/revisions trước khi đổ lỗi server. |
| T26 | Hai thiết bị cùng account | Correlation khác nhau; backend dedup command đúng. |
| T27 | SDK bật request-body logging | Negative privacy test phát hiện leak. |
| T28 | Crash reporting breadcrumbs | Metadata allowlist, không raw note/token. |
| T29 | Khối lượng log cao | Rate limit/sampling, không OOM hoặc jank. |
| T30 | Thu evidence beta | Có build/time/device/trace được redact. |

Các case quan trọng nhất cho mục tiêu bài là **T03–T04, T06, T08, T10–T14, T17 và T27** vì chúng dễ tạo sai kết luận hoặc lộ dữ liệu khi debug.

## 42. Runbook điều tra lỗi đồng bộ bằng correlation

1. **Tiếp nhận:** ghi bản build, thiết bị/API, trạng thái mạng, phiên test; không yêu cầu người dùng gửi token/nội dung ghi chú nhạy cảm.
2. **Chọn ID:** lấy correlation ID từ lần user nhấn Lưu hoặc tìm server request ID theo quy trình xác thực, không đoán từ note title.
3. **Lọc UI:** tìm `note.save.requested` và các trạng thái UI/rendered theo đúng scope.
4. **Lọc Room:** đối chiếu `note.local_commit.ok` với row note/outbox; kiểm transaction thực đã commit.
5. **Lọc scheduling:** kiểm `sync.work.enqueued`, WorkInfo, constraints/Doze/force-stop, gap sau commit.
6. **Lọc Worker:** xác định commandId, owner tag, work ID, attempt ID và policy active session.
7. **Lọc backend:** tra server request ID, idempotency ledger, revision và auth result.
8. **Lọc ACK:** xác nhận `(accountId, commandId, sequence)` được ACK, không chỉ HTTP 200.
9. **Lọc UI projection:** liệu R2 còn pending, có cache/StateFlow cũ hoặc ABA generation không?
10. **Tái hiện:** dùng fake server/barrier để giữ/nhả response, thêm regression test rồi mới kết luận nguyên nhân.
11. **Báo cáo:** nêu bằng chứng, giới hạn log do sampling/retention, fix và kết quả test trên đúng build.

**Lưu ý:** một trace gồm nhiều dòng log hợp lý không chứng minh bản thân code không có bug; cần kiểm dữ liệu và bất biến nghiệp vụ.

## 43. Mẫu bug report đã redact

```text
BUG: SYNC-ACK-014
BUILD: 0.9.0-test (commit <sha>; artifact <hash>)
DEVICE: Emulator Android API <api>, network controlled
ACCOUNT: scopeTag=q7 (test account only)
CORRELATION: C1
COMMAND: R1
STEPS:
  1. A lưu N01 khi offline; note+outbox commit.
  2. Bật mạng, Worker gửi R1/H1.
  3. Fake server commit R1 và drop response.
  4. Worker timeout rồi retry R1/H2.
EXPECTED:
  Server một hiệu lực R1; local ACK đúng R1;
  không có duplicate command, UI synced khi hết pending.
ACTUAL:
  R1 vẫn PENDING sau H2 (nếu đó là lỗi tái hiện).
EVIDENCE:
  client structured events C1/R1/H1/H2
  Room status query (no note contents)
  backend request IDs SR98/SR99 and idempotency ledger
  device/build/test run metadata
ROOT CAUSE:
  Chưa kết luận cho đến khi xem ACK Room transaction.
SEVERITY:
  Theo policy của sản phẩm và tác động dữ liệu thực tế.
```

Không ghi raw response body, Authorization, note text, email hoặc API endpoint có secret trong tài liệu hỗ trợ. Nếu vụ việc liên quan dữ liệu thật, phải tuân thủ quy trình quyền truy cập và retention riêng.

## 44. Bài tập thực hành

### Bài 1 — Hai ID khác vai trò

Một lần Lưu tạo C1/R1, lần gửi H1 timeout, retry H2. ID nào giữ nguyên, ID nào đổi? `workRequestId` có thể làm idempotency key không?

### Bài 2 — Viết một log an toàn

Hãy viết event metadata cho một `sync.http.timeout` của C1/R1/H1 với duration 3.000 ms. Nêu ít nhất năm trường/giá trị không được xuất hiện trong log.

### Bài 3 — Commit sai thời điểm

Developer log `note.local_commit.ok` trước khi outbox insert. Outbox insert ném lỗi và transaction rollback. Vì sao event sai? Hãy đề xuất vị trí ghi đúng.

### Bài 4 — ACK bị mất

Server xác nhận commit R1 nhưng client H1 timeout; H2 retry nhận ACK 200. Cần kết luận gì và kiểm dữ liệu nào để chắc R1 không được server apply hai lần?

### Bài 5 — Process death

App bị kill sau Room commit và trước khi WorkManager enqueue. Vì sao correlation chỉ nằm trong ViewModel sẽ mất? Dữ liệu nào phải còn trong Room?

### Bài 6 — R1 và R2

User sửa N01 thành A2 (C1/R1) rồi A3 (C2/R2), ACK R1 đã có nhưng R2 pending. UI có được báo “Đã đồng bộ” không?

### Bài 7 — Nhiều command trong một Worker

W17 xử lý R1/C1 và R2/C2. Có thể gắn correlation C1 lên mọi event của Worker không? Giải thích phân cấp work/command.

### Bài 8 — A/B cùng note ID

A/gen41 có R1 đang upload; user switch B/gen42. ACK A về muộn. Những field nào phải kiểm ở Room/worker/UI trước khi update?

### Bài 9 — ABA

Request A/gen41 đến khi Active(A/gen43). Account ID giống nhau, có được publish không? Log event nào hỗ trợ điều tra?

### Bài 10 — MDC trong coroutine

ViewModel gắn C1 vào một `ThreadLocal` rồi gọi `withContext(Dispatchers.IO)`. Có thể giả định C1 tự theo mọi log không? Nêu hai giải pháp.

### Bài 11 — Clock skew

Client log request lúc 10:00:01, backend log commit 09:59:59. Điều gì **không thể kết luận** và nên đo duration như thế nào?

### Bài 12 — Metric cardinality

Nhóm đưa `correlationId` vào metric label cho từng request. Nêu rủi ro và cách thay bằng labels phù hợp.

### Bài 13 — Log privacy

OkHttp interceptor đang in `Authorization`, request body ghi chú và toàn bộ URL trong release. Cần sửa thế nào để vẫn tìm được lỗi?

### Bài 14 — Worker chưa chạy

Có `sync.work.enqueued` nhưng không thấy `sync.work.started`. Có được kết luận Android scheduler lỗi? Cần kiểm thêm dữ liệu nào?

### Bài 15 — Test end-to-end correlation

Thiết kế integration test chứng minh C1 đi qua local commit, DB reopen, Worker timeout, retry H2, ACK và được log đúng.

### Bài 16 — Viết bug report

Từ timeline H1 timeout, server đã commit R1, H2 nhận 200, Room vẫn pending, hãy viết một bug report với expected/actual/evidence và hai giả thuyết root cause hợp lý.

### Bài 17 — HTTP 200 nhưng R2 còn pending

HTTP 200 xác nhận R1, R2 chưa được gửi. Điều kiện nào phải đạt trước khi UI báo note synchronized?

### Bài 18 — Vắng log

Không thấy `note.local_commit.ok` trong release logs. Có chắc Room chưa commit không? Hãy nêu bốn nguyên nhân khác có thể xảy ra.

## 45. Lời giải gợi ý và tự đối chiếu

**Bài 1.** C1/R1 giữ nguyên khi retry cùng logical edit; H1→H2 đổi. WorkRequest ID thuộc scheduler, có thể thay khi reschedule, **không** làm idempotency key.

**Bài 2.** `event=sync.http.timeout corr=C1 cmd=R1 attempt=H1 durationMs=3000 failure=TIMEOUT_UNCLASSIFIED retryable=true`. Không ghi note title/body, email, full account ID, token/cookie, raw URL/response JSON.

**Bài 3.** Room transaction có thể rollback, nên log “commit OK” trước outbox insert sai sự thật. Chỉ log sau khi `withTransaction` trả về thành công và có thể chứng minh note+outbox commit.

**Bài 4.** H1 timeout chỉ nghĩa client chưa nhận kết quả; backend đã commit theo ledger. Server phải dedup R1 bằng idempotency, replay ACK; test backend chỉ có **một effective effect**, revision không tăng hai lần.

**Bài 5.** Correlation trong ViewModel RAM mất sau process death; outbox phải giữ C1/R1, owner, sequence, frozen payload/status trong Room transaction. Startup reconciliation enqueue lại từ pending.

**Bài 6.** Không: R2 vẫn pending. ACK R1 không đồng nghĩa mọi sửa trên note đã sync; log/DAO phải thể hiện R1 ACKED và R2 PENDING theo account.

**Bài 7.** Không. Work-level event có W17, mỗi command-level event có correlation riêng C1/R1 hoặc C2/R2. Gán C1 cho R2 làm đứt trace và sai nguyên nhân.

**Bài 8.** Kiểm owner, commandId, sequence, request attempt scope/generation, credential và server ACK identity. B/N01/Room/outbox/UI phải giữ nguyên; không dùng mỗi `noteId=N01`.

**Bài 9.** Không; account A giống nhưng generation 41 ≠ 43. Log `STALE_SESSION` cùng generation tương ứng qua scope tag; coordinator bỏ callback ở biên publish.

**Bài 10.** Không. Coroutine có thể chuyển thread, MDC/ThreadLocal không tự theo nếu không có propagation. Dùng tham số immutable `OperationTrace` hoặc coroutine-context/MDC element hay tracing SDK đã được test; persist correlation ở outbox.

**Bài 11.** Không thể nói server commit trước khi client gửi vì clocks có thể lệch. Đo duration bằng `SystemClock.elapsedRealtimeNanos()` ở client, kiểm server revision/trace spans cho thứ tự commit.

**Bài 12.** Correlation là dimension có cardinality cực cao, gây tốn chi phí và lộ metadata. Metrics dùng outcome/status class/feature, trace ID chỉ trong log/trace có policy.

**Bài 13.** Tắt body/header logging chứa dữ liệu nhạy cảm; structured events allowlist corr/command/attempt/status/duration/failureClass, redact URL/query, có sampling/retention và privacy test sink thực.

**Bài 14.** Không. Kiểm WorkInfo, constraints/network, Doze, force-stop, quá trình enqueue, outbox pending, log level/buffer/sampling và trạng thái app; log thiếu không đủ chứng minh scheduler lỗi.

**Bài 15.** Seed Room file A/N01, tạo C1/R1 bằng repository, close/reopen DB, Worker đọc C1/R1, fake transport timeout H1 sau commit, retry H2 ACK idempotent, assert log giữ C1/R1 và DB ACK đúng owner.

**Bài 16.** Expected: H2 có ACK thì R1 local ACKED. Actual: R1 vẫn PENDING. Evidence: C1/R1/H1/H2 client logs, backend request/ledger, DAO ACK row count, Room transaction result. Giả thuyết: response ACK bị bỏ do stale scope hoặc DAO predicate/transaction ACK fail.

**Bài 17.** Server ACK đúng owner/command/sequence, Room ACK commit hợp lệ, không còn R2 hoặc command liên quan pending; HTTP 200 một mình không đủ.

**Bài 18.** Không. Có thể logging bị tắt, sampling/drop event, Logcat buffer bị ghi đè, process kill, event chưa instrument hoặc fail-safe logger gặp lỗi. Kiểm Room/outbox và tái hiện có instrumentation.

## 46. Checklist triển khai trước khi dùng ở bản thử nghiệm

- [ ] Một logical edit tạo **một** correlation ID; không tạo trong body Compose/recomposition.
- [ ] Command ID sinh một lần cùng frozen outbox payload và được giữ khi retry.
- [ ] Attempt ID mới cho mỗi lần gửi nghiệp vụ; WorkRequest ID tách khỏi command ID.
- [ ] `correlationId` được lưu bền với command trong Room transaction.
- [ ] Structured log schema có enum events, mức độ, metadata allowlist.
- [ ] `note.local_commit.ok` chỉ ghi sau transaction commit thực.
- [ ] Event timeout phân biệt trạng thái **không biết server đã commit chưa**.
- [ ] HTTP error phân loại theo network/auth/conflict/rate limit, không catch mọi lỗi thành timeout.
- [ ] Server xác minh auth/owner riêng, không tin correlation header làm permission.
- [ ] Retry command R1 giữ idempotency key và frozen payload; không tạo R9.
- [ ] Backend ledger và ACK Room đối chiếu theo owner/command/sequence.
- [ ] UI local saved và server synced là trạng thái khác nhau; R2 pending vẫn hiện pending.
- [ ] WorkManager lấy command correlation từ Room; một Worker có thể xử lý nhiều correlation.
- [ ] Có recovery khi process death sau commit trước enqueue.
- [ ] Cùng N01 của A/B không bị update nhầm; A→B→A dùng generation gate.
- [ ] Không log note title/body, token, account real ID, raw HTTP bodies hoặc URL chứa secret.
- [ ] Exception messages/stack traces được đánh giá privacy trước khi ship telemetry.
- [ ] Không dùng correlation/command IDs làm nhãn metric cardinality cao.
- [ ] Đồng hồ UTC và monotonic được dùng đúng mục đích, không trừ clock khác máy.
- [ ] Có sampling/rate limit/retention, logger không block main thread.
- [ ] Đã chạy test Room persistence, WorkManager retry, timeout-after-commit và ABA account switch.
- [ ] Đã chạy privacy test trên **sink thực** với synthetic secrets và error paths.
- [ ] Có runbook Logcat/server traces, bug template đã redact, build và device metadata.

## 47. Tài liệu và tiêu chuẩn tham khảo

1. [Android Developers — Logcat](https://developer.android.com/studio/debug/logcat) — thu thập/lọc logs.
2. [Guide to app architecture](https://developer.android.com/topic/architecture) — ViewModel, repository và data flow.
3. [Room](https://developer.android.com/training/data-storage/room) — entity, DAO, transaction.
4. [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — scheduling, constraints và retry.
5. [WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing) — test driver và Worker state.
6. [Android Network Security Configuration](https://developer.android.com/privacy-and-security/security-config) — mạng và cấu hình bảo mật.
7. [Kotlin coroutine context](https://kotlinlang.org/docs/coroutine-context-and-dispatchers.html) — dispatcher/context.
8. [OkHttp Interceptors](https://square.github.io/okhttp/features/interceptors/) — application/network interceptor.
9. [OpenTelemetry](https://opentelemetry.io/docs/) — observability context, tracing.
10. [W3C Trace Context](https://www.w3.org/TR/trace-context/) — `traceparent`.

Các code snippets là **minh họa của một mô hình**, chưa bao gồm đầy đủ imports, DI, schema migrations, backend auth và test setup để biên dịch thành ứng dụng độc lập. Không chạy Gradle hoặc vòng Content QA chuyên môn ở bước viết tài liệu.

## 48. Tổng kết

**Theo dõi luồng dữ liệu bằng log có mã tương quan** giúp biến các event rời rạc thành **bằng chứng theo một thao tác nghiệp vụ**. Trong ứng dụng Android Kotlin/Jetpack Compose dùng Room, WorkManager và HTTP, hãy tạo correlation ID **một lần tại logical edit**, lưu nó cùng command outbox, rồi dùng lại qua ViewModel, repository, Worker, backend và các lần khởi động app. **Command ID ổn định qua retry**, còn attempt ID mới ở từng lần gửi; WorkRequest ID và server request ID mô tả các lớp thực thi khác.

Log cần ghi tại **điểm thay đổi trạng thái thật**, không ghi “commit OK” trước khi transaction kết thúc, không đánh đồng HTTP 200 với ACK Room hoặc “đã lưu local” với “đã sync”. Với lỗi timeout, process death và A→B→A, kết hợp **correlation + owner/sequence + Room state + server ledger** để tìm nguyên nhân. Một hệ thống logging tốt phải **giúp tái hiện lỗi, không bóp méo semantics và không tạo thêm lỗ hổng riêng tư**.




