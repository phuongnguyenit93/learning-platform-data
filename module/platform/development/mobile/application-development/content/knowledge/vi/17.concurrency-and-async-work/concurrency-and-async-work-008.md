# Xử lý timeout, lỗi và dọn dẹp tài nguyên trong tác vụ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **timeout**, **deadline**, **cancellation**, **exception** và **tác vụ bị hệ điều hành dừng**, đồng thời giải thích những điều mỗi cơ chế **không** bảo đảm.
2. Thiết kế hợp đồng thời gian chờ cho một luồng ứng dụng di động gồm thao tác UI, truy cập mạng, đọc/ghi tệp, database, SDK bên thứ ba và đồng bộ nền.
3. Phân loại lỗi **có thể thử lại**, **không nên thử lại**, **do người dùng hủy** và **chưa biết kết quả**, không biến tất cả thành cùng thông báo “Có lỗi”.
4. Viết Kotlin coroutines với `withTimeout`, `withTimeoutOrNull`, `try/finally`, `use`, `CancellationException`, `NonCancellable` và supervisor theo phạm vi công việc.
5. Viết Swift concurrency với `Task.sleep`, `Task.checkCancellation`, `withThrowingTaskGroup`, `defer`, `withTaskCancellationHandler` và actor isolation khi cần.
6. Quản lý vòng đời listener, stream, tài nguyên tạm, file descriptor, transaction, session và callback để không giữ màn hình hoặc tài nguyên sau khi nhiệm vụ kết thúc.
7. Tách một **tác vụ UI có thể hủy** khỏi việc **lưu ngoại tuyến/đồng bộ phải bền vững**, và sử dụng WorkManager hoặc API nền của iOS theo hợp đồng hệ điều hành.
8. Kiểm thử timeout, lỗi, cleanup, retry, race condition, account switching và process death bằng test xác định được, rồi đưa bằng chứng vào tiêu chí phát hành.

**Phạm vi:** Đây là bài trong chương **Đồng thời và bất đồng bộ** của mô-đun phát triển ứng dụng di động Android/iOS. Các ví dụ Kotlin và Swift hướng tới một ứng dụng **FieldReports**: tạo biên bản hiện trường, chọn ảnh, lưu ngoại tuyến, đồng bộ khi mạng cho phép và hiển thị trạng thái chính xác. `SPECIAL_NOTE` của bài không có nội dung bổ sung; các tình huống là ví dụ học tập, không phải dữ liệu hay yêu cầu từ một hệ thống thật.

## 1. Vì sao xử lý timeout không chỉ là đặt một con số?

Giả sử người dùng bấm **Lưu biên bản** khi sóng yếu:

1. Ứng dụng bắt đầu ghi vào cơ sở dữ liệu cục bộ.
2. Công việc đồng bộ được đưa vào hàng đợi.
3. Khi có mạng, client gửi bản ghi lên server.
4. Server ghi thành công nhưng phản hồi bị mất.
5. Client chờ quá lâu, phát timeout.
6. Người dùng bấm **Thử lại**.

Nếu lập trình viên coi timeout là “server không làm gì” rồi gửi lại bằng một ID yêu cầu mới, ứng dụng có thể tạo **hai biên bản**. Nếu ngược lại, ứng dụng hiện “Đã đồng bộ” ngay khi bắt đầu gửi, người dùng cũng nhận thông tin sai.

**Timeout là giới hạn thời gian chờ của một bên quan sát, không phải bằng chứng xác định trạng thái của bên kia.**

### 1.1. Những thời điểm cần phân biệt

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Giao diện
    participant Repo as Repository
    participant DB as Local DB
    participant API as Server
    U->>UI: Bấm Lưu
    UI->>Repo: save(report)
    Repo->>DB: Transaction + outbox
    DB-->>Repo: Commit OK
    Repo-->>UI: SavedLocally
    Repo->>API: Gửi requestId ổn định
    API->>API: Commit lên server
    Note over Repo,API: Phản hồi có thể bị mất
    Repo--xAPI: Client timeout
    Repo->>DB: Giữ trạng thái chưa xác nhận
    UI-->>U: Đã lưu local, chờ xác minh đồng bộ
```

Ở thời điểm cuối, server **có thể đã commit** nhưng client chưa có xác nhận. Trạng thái phù hợp là **chưa xác minh/đang chờ đối chiếu**, không khẳng định đã hoặc chưa ghi.

### 1.2. Các câu hỏi phải đặt trước khi viết mã

- Hoạt động này chỉ cần trong lúc màn hình hiển thị hay phải hoàn tất sau khi màn hình đóng?
- Deadline dùng cho **một request**, cả **chuỗi thao tác**, hay một **hợp đồng nghiệp vụ**?
- Khi timeout, có thể hủy I/O và giải phóng tài nguyên nào?
- Nếu server đã nhận nhưng client chưa nhận kết quả, làm sao **retry an toàn**?
- Nếu timeout xảy ra khi ghi file, database hoặc chuyển tài khoản thì dữ liệu ở trạng thái nào?
- Một child thất bại có làm các sibling phải hủy không?
- Khi ứng dụng bị hệ điều hành kill, cái gì vẫn còn trên storage?

## 2. Phân biệt timeout, cancellation, failure và expiration

| Khái niệm | Nguyên nhân | Tín hiệu thường gặp | Điều không thể suy ra |
| --- | --- | --- | --- |
| **Timeout** | Một công việc vượt giới hạn chờ | `TimeoutCancellationException`, `URLError.timedOut`, lỗi network timeout, deadline error tự định nghĩa | Server chưa xử lý; transaction đã rollback |
| **Cancellation** | Owner không cần hoặc không được tiếp tục | `CancellationException`, `Task.isCancelled`, `CancellationError` | Công việc I/O đã dừng tức thời |
| **Failure** | Vi phạm điều kiện, lỗi network/storage, dữ liệu, quyền | Exception/Result/typed error | Mọi lỗi đều retryable |
| **Expiration/stop** | OS hạn chế thời gian hoặc thu hồi điều kiện nền | Worker stopped, BGTask expiration callback | Công việc nền đã hoàn tất |
| **Process death** | Process bị kết thúc | Không có callback cleanup đáng tin cậy | `finally`, `defer` hoặc `deinit` chắc chắn đã chạy |
| **User abort** | Người dùng chủ động hủy, đóng picker, rời màn hình | User action hoặc cancel signal | Cần hiển thị thông báo lỗi hệ thống |
| **Unknown outcome** | Client mất xác nhận sau khi gửi lệnh | Timeout/mất kết nối khi operation có side effect | Có thể gửi lại tùy ý với ID mới |

**Không đồng nhất “hết hạn” với “hủy”**: timeout thường **gây** tín hiệu cancellation vào phạm vi liên quan, nhưng API cụ thể có thể biểu diễn khác nhau.

### 2.1. Concurrency không cứu được việc chặn thread

Một API được bọc trong `async`/`suspend` vẫn có thể thực hiện I/O blocking. Khi đó:

- Tín hiệu cancel có thể chưa được quan sát;
- Timeout không cắt được ngay một lời gọi native đồng bộ;
- Main thread vẫn có thể đứng;
- `finally`/`defer` chỉ chạy khi luồng thực thi quay lại được.

Chọn **API bất đồng bộ hỗ trợ hủy** và dispatcher/executor phù hợp trước khi chỉ thêm một bộ đếm thời gian.

## 3. Các tầng timeout trong ứng dụng di động

Một luồng đồng bộ có thể có nhiều giới hạn, mỗi giới hạn phục vụ mục tiêu khác nhau:

```mermaid
flowchart TD
    UX["Thời gian chờ UI<br/>không treo vô hạn"] --> USE["Deadline của use case<br/>tổng ngân sách"]
    USE --> NET["Timeout transport/request<br/>connect/read/resource"]
    USE --> DB["Timeout transaction / lock<br/>nếu API hỗ trợ"]
    USE --> IMG["Giới hạn xử lý ảnh"]
    NET --> RETRY["Retry/backoff có deadline cuối"]
    RETRY --> BG["Work nền theo scheduler OS"]
```

| Tầng | Ví dụ quyết định | Owner | Rủi ro |
| --- | --- | --- | --- |
| Phản hồi thao tác UI | Sau một khoảng chờ, hiển thị tiến độ và đường hủy | ViewModel/presenter | Tắt form khi commit chưa xong |
| Request mạng | Cấu hình request/resource timeout của client | HTTP client/URLSession | Ngắt lúc server đang ghi |
| Use case tổng | Ngân sách cho tải profile + report + ảnh | Repository/use case | Child không hợp tác nên quá deadline |
| Truy cập local | Ghi DB/đọc file theo transaction và loại I/O | Repository | Để file dở dang, transaction kéo dài |
| Đồng bộ nền | Window/constraint/expiration do OS quản lý | WorkManager/BGTaskScheduler | Cố chạy mãi trong process RAM |
| Session bảo mật | Phiên hết hạn, cần xác thực lại | Auth/session service | Retry bằng danh tính không còn đúng |

**Không dùng một timeout duy nhất cho tất cả**. Một thumbnail có thể bị bỏ qua sau timeout ngắn, nhưng thao tác commit local không được tùy tiện coi là đã hoàn tất chỉ vì bộ đếm UI hết giờ.

### 3.1. Deadline khác timeout từng lần

Giả sử use case có ngân sách **12 giây** và mỗi lần retry HTTP được cho **8 giây**. Nếu luôn bắt đầu lại 8 giây sau mỗi retry thì tổng thời gian có thể vượt xa 12 giây.

- **Per-attempt timeout:** giới hạn cho một lần thử.
- **Overall deadline:** thời điểm tối đa cho toàn bộ thao tác được giám sát, gồm retry/backoff.
- **OS background window:** thời gian thực thi do hệ thống cấp, không đồng nhất với hai thời hạn trên.

Các con số là **ví dụ**, không phải cấu hình được khuyên áp dụng cho mọi thiết bị hoặc mạng.

## 4. Sở hữu tác vụ và tài nguyên theo cây

```mermaid
flowchart TD
    SCREEN["Screen scope"] --> LOAD["Load dashboard"]
    LOAD --> META["Metadata request"]
    LOAD --> PREVIEW["Ảnh xem trước"]
    SCREEN --> OBS["Observer trạng thái"]
    SAVE["Save use case"] --> LOCAL["Local transaction"]
    LOCAL --> OUTBOX["Persistent outbox"]
    OUTBOX --> WORKER["Background sync<br/>lifetime không phụ thuộc màn hình"]
```

**Có hai nhóm cần phân biệt:**

1. **UI work:** Tải xem trước, tìm kiếm, làm mới trang, lấy thumbnail. Khi người dùng chuyển màn hình, có thể hủy nếu không còn ích.
2. **Business work:** Lưu bản nháp được xác nhận, ghi outbox, đồng bộ retry. Cần ranh giới transaction/persistence và scheduler đúng; không thể dựa hoàn toàn vào task UI.

**Structured concurrency** giúp cha quản lý con khi process còn sống. Nó không khiến task trong RAM tự tồn tại qua process death.

### 4.1. Ba quyền sở hữu cần ghi rõ

- **Task owner:** Scope/TaskGroup/Job và ai có thể cancel.
- **Resource owner:** Ai đóng stream, file, transaction, listener, subscription.
- **Data owner:** Repository/database/server nào quyết định “đã lưu” hoặc “đã đồng bộ”.

Một ViewController có thể sở hữu Task tải preview, nhưng không nên là owner duy nhất của hàng đợi đồng bộ đã commit.

## 5. Phân loại lỗi trước khi retry

| Loại lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Dữ liệu không hợp lệ** | Thiếu title, file sai định dạng | Yêu cầu sửa, không retry tự động |
| **Không có quyền** | 401 cần re-auth, 403 bị từ chối | Đổi trạng thái phiên/hiển thị phù hợp; không gửi lại vô hạn |
| **Tạm thời** | Mất mạng, một số lỗi 5xx, rate limit | Retry có giới hạn, điều kiện và backoff |
| **Hệ thống local** | Hết dung lượng, DB lỗi, file không còn | Giữ input, báo lỗi, không tuyên bố commit |
| **Cancellation** | Người dùng rời màn hình hoặc OS stop | Dọn dẹp; thường không báo như lỗi nghiệp vụ |
| **Unknown result** | Timeout khi server có thể đã xử lý | Đối chiếu/truy vấn hoặc retry bằng cùng idempotency key |
| **Lỗi lập trình** | Data race, invariant bị vi phạm | Fail có quan sát/log an toàn; không nuốt bằng retry |
| **Không còn phù hợp** | Kết quả account A sau khi user chuyển B | Bỏ render, kiểm tra lại quyền, không ghi nhầm |

**Không retry mọi exception**: ví dụ token bị thu hồi, JSON schema sai hoặc file local đã mất không tự sửa được sau vài giây. Với HTTP 429, cân nhắc chính sách server và `Retry-After` khi có; không tự khởi tạo hàng trăm request đồng thời.

### 5.1. Typed errors giúp UI trung thực

Một mô hình ở tầng domain:

```text
SaveOutcome:
  SavedLocally(reportId)
  ValidationFailed(field)
  StorageUnavailable
  CancelledBeforeCommit
  UnknownAfterRemoteSend(requestId)
  Synced(serverRevision)

SyncFailure:
  Offline
  Unauthorized
  RetryableRemoteError
  PermanentRemoteError
  TimeoutUnknownOutcome
```

Không bắt UI chỉ dựa vào **message** của exception để suy lỗi; message có thể thay đổi, chứa dữ liệu nhạy cảm hoặc không phù hợp cho bản địa hóa.

## 6. Kotlin: withTimeout và withTimeoutOrNull

`withTimeout` tạo một phạm vi có thời gian chờ và gây cancellation khi vượt mốc, thường qua `TimeoutCancellationException` (một dạng `CancellationException`). Đó là **cancellation hợp tác**, không phải kill thread.

### 6.1. Ví dụ lấy dữ liệu tham khảo

```kotlin
import kotlinx.coroutines.withTimeout

data class ReportPreview(
    val id: String,
    val title: String
)

interface PreviewSource {
    suspend fun load(reportId: String): ReportPreview
}

suspend fun loadPreviewWithinBudget(
    source: PreviewSource,
    reportId: String
): ReportPreview =
    withTimeout(4_000L) {
        source.load(reportId)
    }
```

`withTimeout(4_000L)` yêu cầu ngân sách khoảng 4 giây, **không cam kết trả về đúng sau 4.000 ms** nếu code bên trong không hợp tác hoặc scheduler bị nghẽn.

Không làm thế này để “chắc chắn” đóng kết nối:

```kotlin
// Nguy hiểm: API blocking có thể không phản hồi hủy.
withTimeout(1_000L) {
    blockingSdkCall()
}
```

Phải kiểm tra tài liệu SDK và dùng cơ chế cancel/interrupt/request-scoped handle được hỗ trợ.

### 6.2. Khi timeout được coi như không có preview

```kotlin
import kotlinx.coroutines.withTimeoutOrNull

suspend fun loadOptionalPreview(
    source: PreviewSource,
    id: String
): ReportPreview? =
    withTimeoutOrNull(2_500L) {
        source.load(id)
    }
```

`withTimeoutOrNull` trả `null` khi timeout của phạm vi này; nó phù hợp nếu **thiếu preview là kết quả chấp nhận được**.

**Không dùng null để biểu diễn nhiều nghĩa** khi `null` cũng là kết quả dữ liệu hợp lệ. Khi đó dùng kiểu outcome rõ như `Ready`, `TimedOut`, `NotFound`.

### 6.3. Timeout nội bộ có thể bị nhầm với timeout bên ngoài

Một operation có thể chứa `withTimeout` lồng nhau. Nếu bắt một `TimeoutCancellationException` quanh mọi tầng, bạn có thể quy **timeout của SDK con** thành **deadline của use case cha**. Xử lý ở ranh giới sở hữu operation và giữ context của lỗi; không dùng tên loại exception duy nhất để suy chính xác nguồn timeout.

## 7. Kotlin: không nuốt CancellationException

Ví dụ sai:

```kotlin
suspend fun refresh() {
    try {
        repository.refresh()
    } catch (e: Exception) {
        showError(e)
    }
}
```

Nếu `refresh()` đang chạy trong coroutine gắn màn hình, việc bắt chung exception có thể nuốt `CancellationException`, làm coroutine tiếp tục hoặc hiển thị lỗi sau khi owner đã hủy.

Mẫu an toàn hơn:

```kotlin
import kotlinx.coroutines.CancellationException

suspend fun refresh() {
    try {
        repository.refresh()
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        showRecoverableError(e)
    }
}
```

`repository` và các hàm hiển thị ở đây là dependency của ứng dụng, chỉ minh họa cách phân nhánh.

**Không coi mọi CancellationException là “Mạng timeout”.** Người dùng có thể đã rời màn hình, session đã bị thu hồi, worker bị OS dừng hoặc một deadline có cấu trúc đã kết thúc.

### 7.1. Khi nào bắt lỗi?

- **Tầng data:** Chuyển lỗi SDK/HTTP/SQLite thành lỗi domain phù hợp.
- **Tầng use case:** Quyết định retry, fallback và yêu cầu quyền.
- **Tầng presentation:** Render loading, retry action, lỗi người dùng hiểu được.
- **Tầng boundary giám sát:** Log lỗi chưa xử lý bằng dữ liệu đã làm sạch.

**Đừng dùng `CoroutineExceptionHandler` như cơ chế phục hồi mọi lỗi**; với `async`, lỗi thường được quan sát qua `await`, và handler không tự rollback transaction.

## 8. Kotlin: try/finally, use và cleanup đồng bộ

Tài nguyên được mở trong một phạm vi cần đóng theo **owner**, kể cả khi operation lỗi hoặc bị hủy.

```kotlin
import java.io.InputStream
import java.io.OutputStream

fun copyImage(
    input: InputStream,
    output: OutputStream
) {
    input.use { source ->
        output.use { target ->
            source.copyTo(target)
        }
    }
}
```

`use` đóng cả hai stream khi block thoát, kể cả khi ném exception. Đây là hàm **blocking**; không chạy trên main thread nếu I/O có thể kéo dài.

**Hợp đồng:** Hàm này sở hữu cả `input` và `output` nên đóng chúng. Nếu API caller sở hữu `output` và cần dùng tiếp, không được đóng hộ; thay đổi giao diện hàm để thể hiện rõ ai chịu trách nhiệm close.

### 8.1. Với cancellation trong suspend function

```kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ensureActive
import kotlin.coroutines.coroutineContext

suspend fun processChunks(
    chunks: List<ByteArray>,
    transform: (ByteArray) -> ByteArray
): List<ByteArray> {
    val result = mutableListOf<ByteArray>()

    try {
        for (chunk in chunks) {
            coroutineContext.ensureActive()
            result += transform(chunk)
        }
        return result
    } finally {
        // Giải phóng tài nguyên đồng bộ do hàm sở hữu,
        // kể cả khi một child/caller hủy operation.
    }
}
```

Việc kiểm tra giữa các chunk không ngắt được một `transform(chunk)` đang thực hiện blocking/CPU lâu. Với việc CPU nặng, cân nhắc dispatcher phù hợp và chia việc thành phần có thể kiểm tra hủy.

### 8.2. Không dùng finally như rollback từ xa

Nếu code đã gửi API ghi dữ liệu rồi timeout, `finally` có thể đóng stream/socket nhưng **không chứng minh server đã rollback**. Cleanup tài nguyên và trạng thái nghiệp vụ là **hai việc khác nhau**.

## 9. Kotlin: cleanup suspend và NonCancellable

Trong `finally`, coroutine có thể đã bị hủy. Nếu cleanup phải **suspend**, một số API cleanup có thể ném cancellation ngay. `withContext(NonCancellable)` cho phép một đoạn cleanup quan trọng chạy dù scope bên ngoài đã bị cancel.

```kotlin
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeout

interface Lease {
    suspend fun release()
}

suspend fun workWithLease(lease: Lease) {
    try {
        // Thực hiện công việc thực dưới cancellation bình thường.
        doWorkWithLease(lease)
    } finally {
        withContext(NonCancellable) {
            withTimeout(1_500L) {
                lease.release()
            }
        }
    }
}
```

`doWorkWithLease` là use case giả định. Đoạn cleanup được **giới hạn thời gian** vì release có thể suspend; nhưng timeout vẫn là cooperative. Trong dự án thật còn cần xử lý lỗi release để không **che mất lỗi gốc**, có logging an toàn và đường khôi phục.

### 9.1. Không dùng NonCancellable làm tấm khiên cho toàn bộ việc

Sai:

```kotlin
withContext(NonCancellable) {
    uploadAllReports()
}
```

Nếu upload kéo dài, app không còn phản hồi hủy theo kỳ vọng. Một lựa chọn tốt hơn là **lưu outbox**, để scheduler nền tiến hành upload với cơ chế stop/retry. Chỉ dùng NonCancellable cho **cleanup ngắn thật sự cần thiết**, không cho hoạt động nghiệp vụ không giới hạn.

### 9.2. Release/close cũng có thể thất bại

Nếu `doWorkWithLease()` ném lỗi A, rồi `lease.release()` ném lỗi B, lỗi B có thể che A. Tùy tầng, cần giữ nguyên nguyên nhân chính, đính kèm suppressed error hoặc ghi nhận cleanup failure an toàn.

Không `catch` rồi im lặng bỏ mọi lỗi giải phóng tài nguyên: file handle, lock hoặc kết nối không được đóng có thể làm lỗi sau khó chẩn đoán.

## 10. Kotlin: cấu trúc cha–con và ảnh hưởng của lỗi

```mermaid
flowchart TD
    P["coroutineScope"] --> A["async: tải metadata"]
    P --> B["async: tải ảnh"]
    P --> C["async: kiểm tra quyền"]
    B -- "throw non-cancellation error" --> FAIL["Scope failure"]
    FAIL -. "cancel siblings" .-> A
    FAIL -. "cancel siblings" .-> C
```

Trong `coroutineScope` với Job bình thường, một child fail bởi exception không phải cancellation có thể làm scope thất bại và hủy sibling. Sau đó scope đợi cleanup con trước khi trả lỗi.

Trong `supervisorScope`, một child fail **không tự làm các sibling hủy**. Nhưng:

- `await()` trên một `Deferred` đã fail vẫn **ném lỗi**.
- Nếu lỗi thoát khỏi body của `supervisorScope`, body thất bại và các child còn lại bị hủy.
- `launch` lỗi không được xử lý có thể tới exception handler.
- Parent bị cancel vẫn truyền hủy xuống các child của supervisor.

### 10.1. Partial failure: thumbnail lỗi không hủy danh sách

```kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.supervisorScope

sealed interface PhotoOutcome {
    data class Ready(val id: String, val bytes: ByteArray) :
        PhotoOutcome
    data class Failed(val id: String) : PhotoOutcome
}

interface PhotoSource {
    suspend fun load(id: String): ByteArray
}

suspend fun loadPhotos(
    ids: List<String>,
    source: PhotoSource
): List<PhotoOutcome> = supervisorScope {
    ids.map { id ->
        async {
            try {
                PhotoOutcome.Ready(id, source.load(id))
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                PhotoOutcome.Failed(id)
            }
        }
    }.awaitAll()
}
```

- Mỗi child chuyển **lỗi ảnh chấp nhận được** thành dữ liệu `Failed`.
- Cancellation được truyền đi, không biến thành “ảnh lỗi” khi user đã đóng màn hình.
- Tạo rất nhiều `async` cùng lúc có thể gây bão RAM/network; thêm giới hạn concurrency cho danh sách lớn.
- Quyền truy cập ảnh là **failure nghiêm trọng khác** với thumbnail tạm thiếu; phải phân loại ở source/use case trước khi quyết định fallback.

## 11. Kotlin: callback, listener và stream cần được gỡ

Một SDK có thể cung cấp API `addListener/removeListener`. Nếu chỉ tạo coroutine để chờ callback mà không remove listener, SDK sống lâu có thể giữ Activity, Fragment View hoặc context.

`callbackFlow` có `awaitClose` giúp đặt cleanup ngay tại ranh giới subscription.

```kotlin
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow

// Pseudocode có type thuộc SDK thật.
fun observeTransfers(sdk: TransferSdk): Flow<TransferEvent> =
    callbackFlow {
        val listener = TransferListener { event ->
            trySend(event)
        }

        sdk.addListener(listener)

        awaitClose {
            sdk.removeListener(listener)
        }
    }
```

`TransferSdk`, `TransferEvent` và `TransferListener` là interface minh họa. `awaitClose` sẽ chạy cleanup khi collection kết thúc hoặc bị cancel. Code thật cần kiểm tra:

1. SDK yêu cầu add/remove trên thread nào?
2. Callback có thể đến sau remove không?
3. Có event đồng thời không và buffer strategy là gì?
4. Nếu `addListener` ném lỗi trước khi `awaitClose`, cần cleanup gì?
5. Listener có giữ View/Activity hay chỉ đẩy event dữ liệu?
6. Có nhiều collector tạo nhiều đăng ký SDK không?

**Không dùng WeakReference thay unsubscribe**: có thể khiến listener mất sớm và không giải quyết hợp đồng callback.

### 11.1. Phân biệt flow completion và nghiệp vụ hoàn tất

Một Flow bị cancel vì UI đóng chỉ có nghĩa **collector đã dừng nhận**. Nó không nói gì về trạng thái upload thực. Khi cần hiển thị lại, đọc trạng thái đã lưu ở repository.

## 12. Android: lifecycle quyết định ai hủy tác vụ

| Công việc | Owner phù hợp | Điểm kết thúc |
| --- | --- | --- |
| Tải bản xem trước màn hình | `viewModelScope` hoặc scope UI thích hợp | ViewModel clear, yêu cầu mới hoặc màn hình không cần |
| Thu thập Flow để cập nhật Fragment View | `viewLifecycleOwner.lifecycleScope` + `repeatOnLifecycle` | View STOP/DESTROY theo hợp đồng |
| Animation/dialog | View/Fragment lifecycle owner | View bị hủy hoặc dialog đóng |
| Xử lý click vào nút Lưu | ViewModel/use case, tách transaction local | Khi operation kết thúc và có kết quả |
| Đồng bộ đã ghi outbox | WorkManager/repository có persistence | Theo stop/retry/result của scheduler |
| Subscription SDK nền | Service/application owner rõ | Khi service/feature được đóng hoặc hủy đăng ký |

### 12.1. repeatOnLifecycle có thể chạy lại

```kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(
        Lifecycle.State.STARTED
    ) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
```

Đây là đoạn trong Fragment với imports và `render` do dự án cung cấp. Khi xuống dưới STARTED, block collection bị hủy; khi lên STARTED, block có thể chạy lại.

**Đừng đặt `createReport()` hay `upload()` trong block này** nếu không có hợp đồng idempotent. Nó sẽ chạy lại sau STOP→START, tạo side effect không mong muốn.

### 12.2. Fragment ViewBinding

Sau `onDestroyView`, đặt binding về null và hủy listener SDK sở hữu tham chiếu View cũ. **Scope Fragment không đồng nghĩa scope View**; một Fragment có thể nằm trên back stack trong khi View đã bị hủy.

### 12.3. ViewModel không sống qua process death

`viewModelScope` dùng để quản lý công việc trong process hiện tại. Khi hệ điều hành kill process, coroutine trong RAM không được khôi phục như chính object cũ. Nếu cần tiếp tục upload sau đó, lưu report/outbox trước, lập lịch theo cơ chế nền của Android.

## 13. Android WorkManager: stop, retry và kết quả

Một `CoroutineWorker` có thể bị stop khi OS thay đổi constraints hoặc scheduler cần dừng. `doWork()` là điểm thực thi có thể suspend, nhưng phải tôn trọng cancellation và trạng thái bền vững.

```kotlin
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import android.content.Context
import kotlinx.coroutines.CancellationException
import java.io.IOException

class SyncReportsWorker(
    appContext: Context,
    params: WorkerParameters,
    private val repository: SyncRepository
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        return try {
            // Repository đọc outbox theo đúng account/requestId.
            repository.syncPending()
            Result.success()
        } catch (e: CancellationException) {
            // Stop/cancel không phải một failure nghiệp vụ bình thường.
            throw e
        } catch (e: IOException) {
            Result.retry()
        } catch (e: InvalidSyncDataException) {
            Result.failure()
        }
    }
}
```

`SyncRepository` và `InvalidSyncDataException` là interface/kiểu ứng dụng phải định nghĩa; **Worker constructor với repository không tương thích trực tiếp Worker mặc định** nếu chưa cấu hình `WorkerFactory`/DI thích hợp. Đây là skeleton trình bày **cách phân loại** kết quả, không phải class cắm vào dự án là chạy ngay.

**Lưu ý:**

- `Result.retry()` chưa chứng minh worker sẽ được chạy ngay lập tức.
- `Result.success()` chỉ nên trả khi **contract của worker** đã hoàn tất; nếu cần xác nhận server, phải xác minh trước.
- `Result.failure()` có ý nghĩa lỗi không retry theo chính sách, không dùng cho mọi HTTP exception.
- Khi worker stop, dữ liệu outbox phải còn ở trạng thái phục hồi được.
- Công việc đã được server commit trước khi worker stop vẫn có thể retry; cần idempotency.

### 13.1. Đừng phát lại request theo tài khoản sai

Một worker được lập lịch trong phiên A có thể chạy khi app đã đăng nhập B. Repository phải kiểm tra account scope và credential đúng: không upload payload A bằng token B. Chính sách có thể hoãn, hủy hoặc dùng một cơ chế account-scoped được cấp quyền rõ.

## 14. Swift: Task cancellation là cooperative

Swift cung cấp `Task.isCancelled`, `Task.checkCancellation()` và các API async có thể phản hồi hủy. **Không có bảo đảm mọi hàm synchronous/native/SDK lập tức dừng khi Task bị cancel**.

```swift
import Foundation

func transformParts(
    _ parts: [Data],
    transform: @Sendable (Data) -> Data
) async throws -> [Data] {
    var outputs: [Data] = []

    for part in parts {
        try Task.checkCancellation()
        outputs.append(transform(part))
    }

    return outputs
}
```

Đoạn code kiểm tra hủy **giữa các phần**; một lần `transform(part)` vẫn có thể chạy lâu nếu synchronous. Xử lý CPU nặng cần chọn execution context phù hợp, không giữ main actor vô thời hạn.

### 14.1. Không nuốt CancellationError

```swift
do {
    try await service.refresh()
} catch is CancellationError {
    // Chủ sở hữu đã hủy; thường không hiển thị lỗi mạng.
} catch {
    // Phân loại lỗi có thể phục hồi và render phù hợp.
}
```

Đây là khung minh họa đặt trong một async context đã có `service`. Một API có thể báo lỗi hủy **bằng kiểu riêng** như URLSession/SDK; đừng chỉ dựa vào `CancellationError` để quyết định mọi trường hợp. Kiểm tra `Task.isCancelled` và contract của API khi cần.

### 14.2. Actor isolation không thay kiểm tra kết quả cũ

Một task `@MainActor` có thể `await`, trong thời gian đó người dùng đã chọn biên bản khác hoặc đăng xuất.

- `@MainActor` giúp cách ly truy cập UI, không xác nhận account/route còn đúng.
- Sau `await`, kiểm tra request generation, reportId và quyền trước khi render.
- Hủy request cũ khi không còn cần, nhưng không bỏ check identity vì hủy là hợp tác.

## 15. Swift: timeout có cấu trúc bằng task group

Swift không có một primitive `withTimeout` tương đương 1:1 với Kotlin cho mọi trường hợp. Một mẫu là **đua operation với một child sleep**, rồi hủy child còn lại. Cần hiểu rằng group vẫn **đợi toàn bộ child xử lý hủy trước khi thoát**.

```swift
import Foundation

enum DeadlineError: Error {
    case exceeded
}

func withDeadline<Value: Sendable>(
    _ duration: Duration,
    operation: @escaping @Sendable () async throws -> Value
) async throws -> Value {
    try await withThrowingTaskGroup(of: Value.self) { group in
        group.addTask {
            try await operation()
        }

        group.addTask {
            try await Task.sleep(for: duration)
            throw DeadlineError.exceeded
        }

        do {
            guard let first = try await group.next() else {
                throw DeadlineError.exceeded
            }
            group.cancelAll()
            return first
        } catch {
            group.cancelAll()
            throw error
        }
    }
}
```

Ví dụ dùng Swift concurrency/`Duration` và `Task.sleep(for:)` trong toolchain hỗ trợ. Nó minh họa **deadline hợp tác**, không phải một cơ chế “cắt cứng sau đúng N giây”.

### 15.1. Điểm khó quan trọng

1. Hai child bắt đầu gần như đồng thời.
2. Nếu operation trả kết quả trước, `group.next()` lấy kết quả.
3. Nếu timer đến trước, `group.next()` ném `DeadlineError.exceeded`.
4. `group.cancelAll()` gửi hủy tới child còn lại.
5. **Task group chờ các child kết thúc** trước khi trả hoặc ném ra ngoài.
6. Nếu operation gọi SDK blocking không hợp tác, tổng thời gian có thể vượt deadline.
7. Nếu operation có side effect lên server, timeout không chứng minh side effect chưa xảy ra.

**Không dùng mẫu này để hứa UI hoặc background worker sẽ đóng chính xác sau 5 giây.** Cần cấu hình transport timeout và cancellation hook của SDK khi phù hợp.

### 15.2. Lựa chọn khi có API timeout sẵn

- Với URLSession/network client, xem xét cấu hình timeout/request/resource theo hợp đồng API.
- Với SDK camera, Bluetooth, file picker, kiểm tra thời gian chờ riêng của SDK.
- Với một use case nhiều bước, đặt **overall deadline** và chuyển thời gian còn lại cho các bước nếu hệ thống hỗ trợ.
- Với BGTaskScheduler, dùng expiration/stop của OS thay vì tự cho rằng task có thể chạy vô hạn.

## 16. Swift: defer và tài nguyên tạm

`defer` chạy khi phạm vi thoát bình thường hoặc do throw, phù hợp dọn tài nguyên **đồng bộ**.

```swift
import Foundation

func writeTemporaryPreview(_ bytes: Data) throws -> URL {
    let tempURL = FileManager.default.temporaryDirectory
        .appendingPathComponent(UUID().uuidString)

    // File tạm được sở hữu bởi hàm cho tới khi caller
    // nhận được một kết quả bền vững theo hợp đồng.
    do {
        try bytes.write(to: tempURL, options: .atomic)
        return tempURL
    } catch {
        try? FileManager.default.removeItem(at: tempURL)
        throw error
    }
}
```

Ví dụ này **trả URL file tạm cho caller** nên caller nhận trách nhiệm xóa file sau khi dùng. Nếu API sở hữu file trong phạm vi hàm, dùng `defer` để xóa; không xóa file trước khi trả URL khiến caller nhận đường dẫn không còn tồn tại.

### 16.1. Ví dụ cleanup trong cùng phạm vi

```swift
import Foundation

func inspectTempFile(
    _ contents: Data
) throws -> Int {
    let url = FileManager.default.temporaryDirectory
        .appendingPathComponent(UUID().uuidString)

    defer {
        try? FileManager.default.removeItem(at: url)
    }

    try contents.write(to: url, options: .atomic)
    let data = try Data(contentsOf: url)
    return data.count
}
```

Đây là code I/O **đồng bộ**; không gọi liên tục trên MainActor với file lớn. Với file lâu dài, cần chiến lược commit staging/atomic rename/recovery thích hợp. `defer` không chạy nếu process bị OS kill đột ngột; cần cơ chế dọn file rác ở lần khởi chạy sau.

### 16.2. Không thể await tùy ý trong defer

Nếu cleanup cần **async**, thiết kế do/catch và đường cleanup được `await` tường minh, hoặc tạo owner tài nguyên phù hợp. Không tạo một `Task.detached` trong `defer` rồi nghĩ cleanup chắc chắn xong trước khi hàm trả. Một task unstructured như vậy có thể bị bỏ rơi và không sống qua process death.

## 17. Swift: cancellation handler cho SDK callback

`withTaskCancellationHandler` có thể giúp **chuyển tín hiệu cancel** từ Swift Task tới một yêu cầu SDK có handle hủy riêng.

```swift
import Foundation

protocol TransferRequest: Sendable {
    func response() async throws -> Data

    // Contract của triển khai phải đồng bộ an toàn
    // và chỉ hủy đúng request này.
    func cancel()
}

func awaitTransfer(
    _ request: any TransferRequest
) async throws -> Data {
    try await withTaskCancellationHandler {
        try Task.checkCancellation()
        return try await request.response()
    } onCancel: {
        request.cancel()
    }
}
```

**Điều kiện quan trọng:**

- `onCancel` có thể chạy **đồng thời** với operation, không mặc định nằm trên MainActor.
- `request.cancel()` phải thread-safe và có thể được gọi **trước khi operation thực sự bắt đầu**.
- Handle phải là **request-scoped**, không hủy nhầm toàn bộ request của một SDK manager được chia sẻ.
- Nếu `response()` được tạo từ callback bằng continuation, triển khai phải bảo đảm continuation chỉ **resume một lần**.
- Hủy Task không chứng minh server rollback.
- `Sendable` là hợp đồng để thiết kế an toàn đồng thời, không tự làm mọi state mutable thread-safe.

Không dùng cancellation handler chỉ để gọi một phương thức UIKit không an toàn từ background context. Khi cần actor chuyển tiếp, thiết kế bridge/queue hợp lệ theo API của SDK.

### 17.1. Race giữa hoàn tất và hủy

Tình huống:

```text
T0: callback SDK báo thành công
T1: user đóng màn hình → Task.cancel()
T2: callback thành công và cancel handler gần đồng thời
```

Bộ bridge phải quản lý một state nhất quán: **pending → completed** hoặc **pending → cancelled**, không resume continuation hai lần, không giải phóng resource hai lần và không render vào View đã bị hủy. Dùng lock/actor hoặc API cancellation bridge đã kiểm chứng, tùy execution context.

## 18. Stream và subscription có vòng đời riêng

Một tác vụ chờ event có thể không bao giờ kết thúc nếu stream không có completion. Timeout cho một lần nhận event khác với lifetime của toàn bộ subscription.

### 18.1. Android Flow

- `callbackFlow` với `awaitClose` để unregister listener.
- `collect` gắn `viewLifecycleOwner`/`repeatOnLifecycle` nếu cập nhật View.
- `StateFlow` giữ state hiện tại; event bus chỉ phát một lần không thay thế source of truth.
- Khi collector bị cancel, producer có thể vẫn chạy nếu thuộc một scope khác: cần thiết kế ownership rõ.

### 18.2. Swift AsyncSequence/Combine

- `for await` có thể kết thúc khi stream kết thúc hoặc task được cancel, tùy implementation.
- Với `AsyncStream` hoặc `AsyncThrowingStream`, cấu hình cleanup/termination để tháo listener SDK.
- Với Combine, giữ `AnyCancellable` trong owner và cancel khi không cần.
- Một subscription do repository sở hữu có thể cần sống dài hơn ViewController; đừng tự hủy toàn bộ luồng nghiệp vụ chỉ vì màn hình đóng.

### 18.3. Đăng ký lặp

Nếu mỗi lần `onResume` hoặc `viewDidAppear` tạo listener mà không gỡ, một event có thể gây **nhiều callback**. Một phản hồi trạng thái đồng bộ bị đọc 4 lần cũng là vấn đề accessibility, dù memory leak chưa được chứng minh.

## 19. Tài nguyên cần được dọn: bảng thực hành

| Tài nguyên | Android/Kotlin | iOS/Swift | Điểm cleanup phù hợp |
| --- | --- | --- | --- |
| File input/output stream | `use`, `try/finally` | `defer`, close ở API tương ứng | Khi operation/file owner xong |
| File tạm/ảnh staging | `finally` + recovery khi khởi động | `defer` hoặc cleanup explicit + recovery | Sau commit/thất bại; quét rác sau crash |
| DB transaction | Room/database transaction API | Core Data/SQLite/store transaction API | Theo atomic commit/rollback contract |
| HTTP request | Client cancellation + scope | URLSessionTask.cancel/Task cancellation | Khi request không còn cần |
| SDK camera/Bluetooth listener | remove/unregister | delegate cleanup/token remove | Khi owner/context kết thúc |
| Lock/mutex | `withLock`, `finally` | actor/lock và scoped unlock | Không giữ qua chờ dài không kiểm soát |
| Flow collector | lifecycle scope | Task/AsyncSequence/Combine owner | Khi view/scope không còn cần |
| Thumbnails/cache | Giải phóng bitmap/buffer theo pipeline | Quản lý Data/Image cache theo chính sách | Khi cache evict/owner đóng |
| Background scheduler | WorkManager stop/retry | BGTask expiration/background URLSession | Theo OS và data persistence |
| Session/credential | Account-scoped repository | Keychain/session service | Logout, token revocation và policy |

**Process death:** `finally`/`defer` chỉ có thể chạy nếu runtime còn cơ hội thực thi. Với file tạm, lock trong database hoặc outbox, cần xử lý tình huống ứng dụng kết thúc bất ngờ, không dựa vào destructor/finalizer như bảo đảm duy nhất.

## 20. Lưu ngoại tuyến và dọn dẹp phải gắn transaction

Một luồng ghi báo cáo có thể gồm:

1. Lưu ảnh vào vùng staging.
2. Kiểm tra file/metadata có hợp lệ.
3. Ghi báo cáo và hàng đợi đồng bộ vào transaction local.
4. Di chuyển/đánh dấu ảnh chính thức khi an toàn.
5. Xóa staging rác.
6. Chỉ công bố `SAVED_LOCALLY` sau khi **hợp đồng commit của toàn bộ bản nháp** đạt yêu cầu.

**Database transaction không tự bao gồm file system operation**. Nếu chuyển file và commit DB không nguyên tử với nhau, có thể xuất hiện:

- Row đã ghi nhưng file ảnh còn ở staging;
- File đã di chuyển nhưng DB transaction rollback;
- App bị kill giữa bước chuyển file;
- Người dùng mở lại app thấy ảnh chưa đầy đủ.

Giải pháp là trạng thái chuyển tiếp, staging có ID, cleanup/reconciliation lúc khởi động và các bất biến dữ liệu rõ ràng, không phải “thêm `finally` là xong”.

### 20.1. Bất biến nên có

```text
DRAFT_PENDING
  → LOCAL_COMMITTING
  → SAVED_LOCALLY
  → PENDING_SYNC
  → SYNCING
  → SYNCED

Nhánh lỗi:
  LOCAL_COMMITTING → SAVE_FAILED
  SYNCING          → RETRY_PENDING / NEEDS_AUTH / CONFLICT
```

Nếu backend có thể đã nhận nhưng response mất, state phù hợp là **RETRY_PENDING/UNKNOWN_REMOTE_OUTCOME** theo thiết kế, không tự coi là `FAILED_PERMANENT`.

## 21. Retry, backoff và idempotency

### 21.1. Retry không phải gọi lại bừa

Một chính sách retry cần có:

- **Lỗi được phép thử lại**, ví dụ một số network error/5xx.
- Số lượt tối đa hoặc overall deadline.
- Exponential backoff và jitter khi cần tránh đồng loạt.
- Hỗ trợ `Retry-After` khi server chỉ định và phù hợp.
- Cancellation nếu công việc không còn hợp lệ.
- Điều kiện mạng/pin/battery/storage của platform nếu áp dụng.
- Ghi số lần thử và kết quả bằng telemetry không chứa dữ liệu nhạy cảm.

### 21.2. Idempotency key ổn định

Khi tạo một báo cáo:

```text
localReportId = local-784
requestId     = save-784-v1  (ổn định cho cùng lệnh nghiệp vụ)

Attempt 1 → server ghi nhưng response mất.
Attempt 2 → cùng requestId → server trả cùng kết quả/không tạo trùng.
```

**Idempotency không được client bảo đảm một mình**. Backend phải hỗ trợ cùng khóa/định danh theo một contract đủ mạnh, phạm vi tài khoản, thời gian tồn tại và quy tắc trả kết quả. Nếu backend không hỗ trợ, phải thiết kế cơ chế dò/truy vấn trạng thái hoặc reconciliation.

**Không tái sử dụng cùng key cho hai lệnh khác nhau**: ví dụ “Tạo R-104” và “Xóa R-104” không được dùng cùng requestId chỉ vì cùng reportId.

### 21.3. Timeout không có nghĩa cần retry ngay

Nếu lỗi timeout nhưng server có thể còn đang xử lý:

1. Giữ trạng thái “chưa có xác nhận”.
2. Đợi/backoff hoặc truy vấn kết quả nếu API hỗ trợ.
3. Retry cùng idempotency key.
4. Chỉ ghi `SYNCED` khi có xác nhận hợp lệ và local state đã được lưu.
5. Nếu conflict, chuyển trạng thái cần xử lý, không ghi đè bản khác tùy tiện.

## 22. Tài khoản đổi trong lúc chờ: vấn đề an toàn dữ liệu

Giả sử người dùng A đang tải báo cáo, sau đó logout và B login trước khi callback trả về.

```text
RequestContext:
  accountId = A
  reportId = R-104
  generation = 17

Sau await:
  currentAccount = B
  generation = 19
```

Không được render R-104 vào màn hình của B dù Task vẫn active và response là 200.

**Cần kết hợp:**

- Hủy task UI thuộc A khi logout.
- Kiểm tra account/report/generation trước render.
- Storage cache và outbox phân vùng theo account.
- Không lấy credential B để đồng bộ outbox A.
- Ghi nhận 401/403 theo chính sách; tránh retry vô hạn bằng token đã bị thu hồi.
- Với công việc đã được gửi lên server, cancellation không thay audit và trạng thái đối chiếu.

### 22.1. Lỗi đến muộn cũng cần kiểm tra identity

Một thông báo “Không thể tải dữ liệu A” sau khi UI đang hiển thị B có thể làm người dùng hiểu sai ngay cả khi không lộ nội dung A. Tất cả **thành công, thất bại và timeout UI** cần được gắn với identity của request tương ứng.

## 23. UI thông báo timeout và lỗi một cách tiếp cận được

| State | Thông điệp gợi ý | Hành động |
| --- | --- | --- |
| **Loading** | “Đang tải biên bản...” | Có thể hủy/đổi màn hình nếu phù hợp |
| **Slow** | “Kết nối chậm. Vẫn đang thử.” | Có đường quay lại hoặc xem cache |
| **TimedOutPreview** | “Chưa tải được ảnh xem trước.” | Thử lại ảnh, không xóa biên bản |
| **SavingLocally** | “Đang lưu trên thiết bị...” | Chỉ báo tiến trình, không tuyên bố thành công |
| **SavedLocally** | “Đã lưu trên thiết bị, chờ đồng bộ.” | Xem bản nháp |
| **UnknownRemoteOutcome** | “Đang xác minh kết quả đồng bộ.” | Không tạo lệnh ghi mới tùy tiện |
| **NeedsAuth** | “Phiên đã hết hạn. Vui lòng đăng nhập lại.” | Re-auth an toàn |
| **StorageFailed** | “Chưa lưu được. Hãy thử lại hoặc giải phóng dung lượng.” | Giữ input và hướng dẫn |
| **Synced** | “Đã đồng bộ.” | Chỉ khi backend xác nhận |

### 23.1. Không đánh đồng Cancel với Error

- User hủy picker: thường không phải lỗi.
- User rời màn hình: không cần hiện Snackbar “Tải thất bại”.
- OS dừng worker: không thông báo mất dữ liệu nếu outbox vẫn còn và được retry.
- Timeout xem trước: báo thiếu preview, không nói toàn bộ report đã lỗi.
- Timeout sau thao tác ghi: phản hồi phải nêu trạng thái **chưa xác nhận**.

### 23.2. Screen reader cần phản hồi có ý nghĩa

Với TalkBack/VoiceOver:

- Status có text, không chỉ spinner/màu.
- Không phát accessibility announcement sau mỗi byte tải hoặc mỗi lần backoff.
- Lỗi cần biết cách sửa hoặc thử lại.
- Nút hủy có nhãn rõ.
- Nếu upload tiếp tục nền, UI không cần khóa người dùng trong một màn hình vô hạn.

## 24. Quan sát và chẩn đoán sự cố

Một báo cáo “đồng bộ bị timeout” cần biết **timeout ở tầng nào**.

Mẫu sự kiện telemetry an toàn:

```text
operation = sync_report
operation_id = correlation-id
account_scope = pseudonymous
attempt = 3
deadline_type = per_request | overall | os_expiration
outcome = success | timeout | cancelled | retry | permanent_failure
elapsed_ms = ...
queue_delay_ms = ...
network_state = offline | metered | available
resource_cleanup = complete | failed | not_observed
remote_ack = confirmed | unknown | rejected
```

**Không log token, URL chứa secret, nội dung báo cáo, ảnh, tên khách hàng hoặc stack trace có dữ liệu riêng tư**. Nếu log ID, đánh giá chính sách dữ liệu cá nhân và retention.

### 24.1. Trình tự điều tra

1. Xác định **correlation/requestId** và operation type.
2. Phân biệt **request timeout**, **overall deadline**, **OS stop** hay **user cancel**.
3. Kiểm tra child scope có nhận cancellation không.
4. Kiểm tra cleanup: file handle, listener, session, temp file.
5. Kiểm tra local transaction/outbox còn nhất quán không.
6. Nếu có side effect server, đối chiếu acknowledgment/idempotency.
7. Kiểm tra UI có hiển thị đúng trạng thái không.
8. Tái hiện bằng fake API/scheduler/thiết bị.
9. Sửa đúng ranh giới sở hữu, bổ sung test hồi quy.
10. Theo dõi số lỗi và resource leak sau phát hành.

### 24.2. Cách dùng công cụ

- **Android Studio Profiler / Perfetto:** kiểm tra main thread bị blocking, CPU và tài nguyên.
- **Android heap/LeakCanary nếu có:** tìm listener/task giữ Activity sau lifecycle.
- **Xcode Instruments / Memory Graph:** tìm retention, file/network resource theo luồng công việc.
- **Network inspector/proxy của môi trường thử nghiệm:** làm chậm/trả lỗi theo kịch bản đã kiểm soát.
- **Backend tracing:** đối chiếu requestId với transaction thật.

Không kết luận “đã giải quyết timeout” chỉ từ việc UI spinner dừng đúng lúc; cần kiểm tra kết quả nghiệp vụ và cleanup.

## 25. Kiểm thử có kiểm soát thay vì sleep ngẫu nhiên

### 25.1. Kotlin: runTest và đồng hồ ảo

Với `kotlinx-coroutines-test`, có thể dùng `runTest` và virtual-time scheduler để kiểm tra một timeout dựa trên `delay` mà không chờ thời gian thực.

```kotlin
import kotlinx.coroutines.TimeoutCancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.withTimeout
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertTrue

class TimeoutTest {
    @Test
    fun timeoutIsObservable() = runTest {
        var caught = false

        try {
            withTimeout(1_000L) {
                delay(10_000L)
            }
        } catch (e: TimeoutCancellationException) {
            caught = true
        }

        assertTrue(caught)
    }
}
```

Đây là test timeout của coroutine **hợp tác qua delay**. Không chứng minh một SDK blocking sẽ bị ngắt đúng 1 giây. Dùng fake/clock thích hợp để test operation thật.

### 25.2. Kotlin: test cleanup khi hủy

```kotlin
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals

class CleanupTest {
    @Test
    fun cancellationRunsFinally() = runTest {
        var releases = 0

        val job = launch {
            try {
                awaitCancellation()
            } finally {
                releases += 1
            }
        }

        runCurrent()
        job.cancelAndJoin()

        assertEquals(1, releases)
    }
}
```

Đây là ví dụ về một coroutine được cho chạy tới điểm suspend rồi hủy; `finally` được thực hiện. Không suy rằng `finally` sẽ chạy khi **process bị kill**.

### 25.3. Swift: test qua fake có điều khiển

Với Swift Testing/XCTest, tạo fake service:

- Operation treo ở một continuation **có cơ chế resume/hủy đúng**.
- Có điểm ghi nhận `started`, `cancelRequested`, `completed`, `cleanupCompleted`.
- Cho kết quả success/error đúng thời điểm.
- Cho timer child thắng hoặc operation child thắng.
- Kiểm tra group **chờ cleanup** trước khi trả.
- Kiểm tra cancellation handler không resume continuation hai lần.
- Kiểm tra một SDK không hợp tác được báo như **giới hạn thiết kế**, không làm test treo vô thời hạn.

Test dùng thời gian thực với `sleep(100ms)` để đua thread có thể **flaky**. Ưu tiên barrier/controllable clock/scheduler theo công cụ.

## 26. Ma trận kiểm thử timeout, lỗi và cleanup

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **TMO01** | Request trả trước deadline | Nhận kết quả, tài nguyên giải phóng |
| **TMO02** | Timeout của phép xem trước | Fallback có nhãn, không coi report bị mất |
| **TMO03** | Timeout use case tổng | Hủy child có cấu trúc, trả lỗi đúng tầng |
| **TMO04** | SDK blocking không phản hồi hủy | Giới hạn được phát hiện, có phương án hợp đồng |
| **TMO05** | User rời màn hình giữa load | Hủy UI task, không render View cũ |
| **TMO06** | Parent coroutine bị cancel | Child nhận hủy và cleanup |
| **TMO07** | Kotlin catch Exception | CancellationException được rethrow |
| **TMO08** | Một child fail trong coroutineScope | Scope thất bại/sibling hủy theo policy |
| **TMO09** | Một thumbnail fail trong supervisorScope | Ảnh khác tiếp tục, hiển thị placeholder |
| **TMO10** | Async Deferred bị bỏ quên | Test phát hiện thiếu await/xử lý lỗi |
| **TMO11** | `NonCancellable` cleanup ngắn | Cleanup hoàn tất hoặc lỗi được báo, không chạy vô hạn |
| **TMO12** | Cleanup ném lỗi thứ hai | Lỗi gốc không bị che mà không có dấu vết |
| **TMO13** | File staging còn khi crash | Startup recovery phát hiện và dọn đúng |
| **TMO14** | Process kill trong transaction | Dữ liệu bền vững nhất quán theo contract DB |
| **TMO15** | callbackFlow collector bị hủy | SDK listener được remove |
| **TMO16** | Fragment View bị destroy | Không có callback sửa binding cũ |
| **TMO17** | Swift TaskGroup timer thắng | Group hủy operation còn lại và đợi kết thúc |
| **TMO18** | Swift TaskGroup operation thắng | Hủy child timer, không chờ toàn bộ duration |
| **TMO19** | Swift operation bỏ qua cancellation | Test chứng minh deadline không phải hard kill |
| **TMO20** | Swift cancellation handler bị race | Không double resume/cleanup |
| **TMO21** | UIKit task sau dismiss | Không cập nhật controller cũ |
| **TMO22** | SwiftUI `.task(id:)` đổi ID | Kết quả của ID cũ không ghi đè ID mới |
| **TMO23** | WorkManager bị stop | Outbox còn, retry theo policy |
| **TMO24** | BGTaskScheduler expiration | Cleanup, lưu checkpoint theo contract |
| **TMO25** | Không có mạng | Retryable và thông điệp đúng |
| **TMO26** | 401/403 | Không retry vô hạn, yêu cầu re-auth/forbidden |
| **TMO27** | Server commit rồi client timeout | Retry cùng idempotency key, không nhân đôi |
| **TMO28** | Tài khoản A → B giữa await | Không render/gửi sai account |
| **TMO29** | 1.000 ảnh | Giới hạn concurrency, không cạn RAM |
| **TMO30** | Đổi hệ điều hành/network conditions | Timeout/error policy còn hợp lý |
| **TMO31** | App offline rồi mở lại | SAVED_LOCALLY vẫn tồn tại |
| **TMO32** | Status update liên tục | Không spam TalkBack/VoiceOver |
| **TMO33** | Callback của SDK đến sau remove | Không double-action; state đã đóng |
| **TMO34** | Worker retry bị lặp | Không tạo nhiều lệnh nghiệp vụ cho cùng requestId |

### 26.1. Phân biệt unit test và kiểm thử thiết bị

Unit test kiểm chứng state machine và cancellation propagation khi dùng fake, nhưng **không chứng minh**:

- WorkManager/BGTaskScheduler sẽ được OS lên lịch ngay;
- Một background URLSession upload file có thể thành công sau khi app bị hệ thống kill trong mọi điều kiện;
- Server rollback khi client đóng kết nối;
- Một SDK native hỗ trợ cancellation;
- Điện thoại có đủ pin/dung lượng và background privileges.

Cần kiểm thử integration/thiết bị thật và đối chiếu server khi tính năng thực sự đòi hỏi.

## 27. Case study: biên bản offline bị timeout khi upload

### 27.1. Dữ kiện

Một nhân viên lưu **R-204** kèm 3 ảnh; app có local database và outbox.

1. Người dùng nhập form trên Android/iOS.
2. Repository lưu report + metadata ảnh ở local.
3. UI hiển thị “Đã lưu trên thiết bị, chờ đồng bộ”.
4. Khi có Wi-Fi, worker gửi R-204 kèm idempotency key `upload-R-204-v1`.
5. Server ghi R-204 thành công.
6. Đường truyền rớt trước khi client nhận response.
7. Client timeout.
8. Người dùng đóng app rồi đăng nhập tài khoản khác.

### 27.2. Phương án sai

```text
catch Timeout {
  markAsFailed()
  createNewRequestId()
  retryImmediately()
}
finally {
  report.status = SYNCED   // vì finally luôn chạy
}
```

Sai vì:

- Timeout **không chứng minh server chưa commit**.
- Request ID mới có thể tạo bản ghi trùng.
- `finally` chỉ là nơi cleanup, **không** phải bằng chứng nghiệp vụ.
- Đăng nhập account khác có thể làm sync sai dữ liệu.
- Retry ngay không tôn trọng network constraints hoặc rate limit.
- Không có đối chiếu kết quả sau unknown outcome.

### 27.3. Phương án đúng hơn

```mermaid
flowchart TD
    COMMIT["Local commit report + outbox"] --> PENDING["PENDING_SYNC"]
    PENDING --> SEND["Worker gửi với requestId ổn định"]
    SEND --> RESP{"Có phản hồi hợp lệ?"}
    RESP -- "Success" --> ACK["Ghi serverRevision/đánh dấu SYNCED"]
    RESP -- "Permanent error" --> NEEDS["Cần xử lý theo lỗi/ quyền"]
    RESP -- "Timeout / mất phản hồi" --> UNKNOWN["UNKNOWN_REMOTE_OUTCOME"]
    UNKNOWN --> CHECK["Đối chiếu server hoặc retry cùng key"]
    CHECK --> RESP
    NEEDS --> USER["Thông báo có thể tiếp cận"]
    ACK --> USER
```

**Owner rõ ràng:**

- UI sở hữu task làm mới/render.
- Repository sở hữu giao dịch local và bản ghi outbox.
- OS scheduler/worker điều phối lần chạy đồng bộ.
- Server là nguồn xác nhận remote commit.
- Khi đổi account, worker phải kiểm tra quyền và scope của R-204.

### 27.4. Tiêu chí nghiệm thu

- Không mất R-204 nếu app đóng sau local commit.
- Không tạo hai biên bản dù response upload lần đầu bị mất.
- Không hiển thị dữ liệu A trong phiên B.
- Timeout không tự đánh dấu SYNCED.
- File/stream/listener của một lần thử được cleanup đúng.
- Có đường thử lại hoặc phục hồi theo policy khi mạng quay lại.
- Người dùng biết dữ liệu **đã lưu trên máy** hay **đã đồng bộ**, không lệ thuộc màu spinner.
- Các trường hợp lỗi có requestId/correlation để điều tra, không log dữ liệu nhạy cảm.

## 28. Bài tập thực hành

### 28.1. Đề bài

Ứng dụng **FieldReports** chạy Android và iOS có những yêu cầu:

- Màn hình biên bản tải metadata, ảnh và kiểm tra quyền.
- Người dùng có thể đóng màn hình khi một request đang chạy.
- Phần tải ảnh xem trước có thể thất bại từng phần.
- Bản nháp phải lưu ngoại tuyến trước khi đồng bộ.
- Đồng bộ có retry và có thể tiếp tục sau app bị OS kill.
- Một tài khoản có thể logout khi upload chưa có kết quả.
- Backend có idempotency key theo một contract được công bố.
- Có SDK camera dùng listener và một SDK upload dùng callback.

Thiết kế ban đầu:

```text
Kotlin:
  GlobalScope.launch { upload() }
  withTimeout(500) { sdkBlockingCall() }
  catch (Exception) { showError("Có lỗi") }

Swift:
  Task.detached { upload(); updateUI() }
  withThrowingTaskGroup { ... }  // coi timeout là hard kill
  defer { markSynced() }

Cả hai:
  Mỗi retry tạo requestId mới.
  Sau timeout xóa luôn local draft.
  Không gỡ listener khi màn hình đóng.
```

**Nhiệm vụ:**

1. Chỉ ra ít nhất **mười vấn đề** thuộc timeout, lỗi, resource cleanup, UI state và dữ liệu.
2. Vẽ cây tác vụ và phân biệt phần **UI-cancellable** với **persistent business work**.
3. Viết Kotlin `withTimeout` cho preview và nêu điều kiện SDK cần hỗ trợ hủy.
4. Viết `try/finally` hoặc `use` để đóng tài nguyên và giải thích trường hợp cleanup suspend cần `NonCancellable`.
5. Phân loại `CancellationException`, network timeout, 401, 403, storage full, validation error.
6. Viết Kotlin supervisor scope để một thumbnail lỗi không hủy toàn bộ, nhưng parent cancel vẫn dừng hết.
7. Viết Swift `withThrowingTaskGroup` để đua operation/timer; giải thích tại sao không phải hard deadline.
8. Đề xuất bridge Swift `withTaskCancellationHandler` tới một request SDK có cancel handle thread-safe.
9. Thiết kế local transaction, staging ảnh và recovery nếu process chết giữa việc.
10. Thiết kế retry/idempotency sau khi server đã commit nhưng client timeout.
11. Nêu cách giữ dữ liệu theo account khi user A logout và B login.
12. Viết ít nhất 12 ca test trong đó có cleanup failure, SDK không cancel, process death và duplicate retry.

### 28.2. Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi tự giải</summary>

**Timeout:** Chỉ giới hạn thời gian chờ; không xác nhận server rollback. Với SDK blocking, cần API cancel/request timeout ở lớp thấp. `TaskGroup` đợi child cleanup nên không thể cắt cứng.

**Kotlin:** `withTimeout` ném `TimeoutCancellationException`; giữ `CancellationException` để scope hủy đúng. Dùng `use`/`finally`, và `NonCancellable` chỉ cho cleanup suspend ngắn có giới hạn. Supervisor giúp cô lập lỗi sibling, nhưng `await()` vẫn có thể ném.

**Swift:** `Task.checkCancellation` là hợp tác; `withTaskCancellationHandler` phải gọi handle cancel thread-safe và xử lý callback/cancel race. `defer` hợp với cleanup đồng bộ, không với một luồng upload bất đồng bộ dài.

**Persistence:** Local commit/outbox trước; trạng thái SAVED_LOCALLY không phải SYNCED. Dữ liệu ảnh và DB cần staging/reconciliation khi không thể có một transaction nguyên tử.

**Retry:** Cùng requestId và account scope; nếu timeout sau remote commit thì đối chiếu/retry có idempotency. Không lấy token của user B cho dữ liệu A.

**Test:** Child fail, cancel, timeout, partial thumbnails, listener remove, cleanup error, worker stop, account change, late result, response lost, process death và storage full.

</details>

## 29. Checklist triển khai

- [ ] Mọi tác vụ async có owner, scope, lifetime và điểm kết thúc rõ.
- [ ] Phân biệt timeout, cancellation, failure, OS stop và process death.
- [ ] Có per-attempt timeout và overall deadline khi cần; không tính lại deadline từ đầu mỗi retry.
- [ ] Không coi timeout là server chưa commit hoặc transaction đã rollback.
- [ ] Không chạy SDK blocking không kiểm soát trên main thread.
- [ ] Kotlin `withTimeout`/`withTimeoutOrNull` được dùng theo ngữ nghĩa rõ.
- [ ] Không nuốt `CancellationException` hoặc biến mọi cancel thành lỗi UI.
- [ ] Kotlin `use`/`finally` đóng tài nguyên thuộc phạm vi.
- [ ] `NonCancellable` chỉ dùng cho cleanup suspend nhỏ, không upload vô hạn.
- [ ] Cleanup failure có đường quan sát và không che lỗi gốc ngoài ý muốn.
- [ ] `coroutineScope` và `supervisorScope` được chọn theo policy sibling failure.
- [ ] `callbackFlow.awaitClose` hoặc unregister listener đúng vòng đời.
- [ ] Fragment collector theo view lifecycle; không giữ binding cũ.
- [ ] WorkManager stop/retry và data persistence được xử lý đúng contract.
- [ ] Swift `Task.checkCancellation`/`Task.isCancelled` được kiểm tra ở điểm thích hợp.
- [ ] Swift timeout group có `cancelAll` và hiểu group vẫn đợi child.
- [ ] Swift cancellation handler có thread-safe request-scoped cancel handle.
- [ ] Swift `defer`/cleanup không bị xem như callback chạy sau process death.
- [ ] UI update trên main actor/main thread và kiểm tra request identity.
- [ ] Tác vụ account A không render/ghi dưới phiên B.
- [ ] Resource staging có recovery khi app chết giữa thao tác.
- [ ] Local commit, pending sync, unknown remote outcome và server ack là các mốc khác nhau.
- [ ] Retry có giới hạn, backoff, điều kiện mạng và idempotency key ổn định.
- [ ] Không tạo requestId mới cho cùng một thao tác nghiệp vụ khi retry.
- [ ] Không làm mất bản nháp khi timeout network.
- [ ] UI thông báo lỗi/timeout có khả năng tiếp cận và không spam.
- [ ] Có test deterministic cho timeout, cancellation, finally và race.
- [ ] Có integration/device test cho background scheduler, SDK thật và process death.
- [ ] Telemetry làm sạch secret/payload và có correlation ID.
- [ ] Không đánh dấu `SYNCED` chỉ vì worker được lên lịch hoặc một `finally` đã chạy.

## Tài liệu tham khảo chính thức

Những API cụ thể phụ thuộc phiên bản Kotlin, AndroidX, Swift, Xcode và deployment target. Khi đưa code vào ứng dụng thực, đối chiếu toolchain và tài liệu SDK mà dự án đang dùng.

1. [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html).
2. [Kotlin — Coroutine exceptions handling](https://kotlinlang.org/docs/exception-handling.html).
3. [Kotlin — coroutineScope](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/coroutine-scope.html).
4. [Kotlin — supervisorScope](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/supervisor-scope.html).
5. [Kotlin — withTimeout](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/with-timeout.html).
6. [Kotlin — withTimeoutOrNull](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/with-timeout-or-null.html).
7. [Kotlin — NonCancellable](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/-non-cancellable/).
8. [Kotlin — callbackFlow](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/callback-flow.html).
9. [Android Developers — Kotlin coroutines](https://developer.android.com/kotlin/coroutines).
10. [Android Developers — Coroutines best practices](https://developer.android.com/kotlin/coroutines/coroutines-best-practices).
11. [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines).
12. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
13. [Android Developers — CoroutineWorker](https://developer.android.com/develop/background-work/background-tasks/persistent/threading/coroutineworker).
14. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
15. [Swift — Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/).
16. [Apple — Task](https://developer.apple.com/documentation/swift/task).
17. [Apple — Task.checkCancellation()](https://developer.apple.com/documentation/swift/task/checkcancellation()).
18. [Apple — withThrowingTaskGroup](https://developer.apple.com/documentation/swift/withthrowingtaskgroup(of:returning:isolation:body:)).
19. [Apple — withTaskCancellationHandler](https://developer.apple.com/documentation/swift/withtaskcancellationhandler(operation:oncancel:isolation:)).
20. [Apple — URLSessionConfiguration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration).
21. [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
22. [Apple — Background URLSession transfers](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
23. [Apple — MainActor](https://developer.apple.com/documentation/swift/mainactor).
24. [Android Developers — App responsiveness](https://developer.android.com/topic/performance/vitals/anr).

**Ghi nhớ:** Một tác vụ kết thúc vì **timeout** hoặc **cancellation** không có nghĩa mọi side effect đã được thu hồi. Giải phóng file, listener và stream là trách nhiệm của **resource owner**; xác nhận lưu/sync là trách nhiệm của **repository và server**; khôi phục công việc sau process death thuộc **storage và scheduler của OS**. Thiết kế tốt kết hợp deadline có giới hạn, truyền lỗi minh bạch, cancellation hợp tác, cleanup đúng phạm vi và retry có idempotency.
