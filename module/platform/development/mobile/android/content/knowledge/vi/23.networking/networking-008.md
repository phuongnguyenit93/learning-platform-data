# Đọc trao đổi mạng mà không ghi token hay nội dung ghi chú vào log

Ứng dụng ghi chú học tập có thể gửi thay đổi lên API bằng **HTTPS**: `Repository` chuẩn bị dữ liệu, `Retrofit/OkHttp` thực hiện request, kết quả được lưu trở lại **Room**, còn **WorkManager** xử lý đồng bộ khi có mạng. Khi API trả 401, 409, 503 hoặc request timeout, người phát triển cần quan sát hoạt động mạng để tìm nguyên nhân.

Một cách làm nguy hiểm là bật `HttpLoggingInterceptor.Level.BODY` cho mọi request rồi sao chép toàn bộ Logcat vào báo lỗi. Request có thể chứa **Bearer token**, cookie, thông tin tài khoản và **nội dung ghi chú riêng tư**; response, URL hoặc exception cũng có thể lặp lại dữ liệu đó. Log trở thành một bản sao thông tin nhạy cảm nằm ngoài nơi lưu trữ được bảo vệ.

Bài thuộc chương **Kết nối mạng** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**, nơi ứng dụng Android được xây dựng bằng **Kotlin và Jetpack Compose**, tổ chức màn hình với **ViewModel/Flow**, lưu bằng **Room**, đồng bộ ngoại tuyến bằng **WorkManager**, rồi kiểm thử và phát hành qua **Google Play**. Chủ đề bài là **đọc được tín hiệu vận hành của trao đổi mạng mà không ghi token, URL nhạy cảm hoặc nội dung ghi chú vào log**.

> **Nguyên tắc:** Mặc định **không log request/response nguyên văn**. Khi cần quan sát, chỉ đưa các trường được cho phép trước (allowlist) vào telemetry: **loại thao tác cố định**, **nhóm kết quả** và **thời lượng**. Không đưa headers, body, raw URL hay nội dung exception vào chuỗi log.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt thông tin giao thức cần chẩn đoán với **bí mật xác thực và dữ liệu ghi chú**.
2. Chỉ ra vì sao `BASIC`, `HEADERS` và `BODY` của OkHttp logging interceptor có thể làm lộ dữ liệu.
3. Thiết kế **log allowlist**, không phụ thuộc vào việc che vài chuỗi nhạy cảm sau khi chúng đã được đọc.
4. Viết một **OkHttp interceptor** phát metric chỉ gồm enum và số, không đụng đến headers/body.
5. Dùng **MockWebServer** và canary để kiểm tra token, query, nội dung ghi chú không xuất hiện trong telemetry.
6. Kết nối cách quan sát này với **Retrofit → Repository → Room → ViewModel/StateFlow → Compose**.
7. Điều tra lỗi đồng bộ **WorkManager/offline** mà không ghi ID ghi chú, input data hoặc error body.
8. Chọn công cụ kiểm tra request bằng **môi trường/dữ liệu thử nghiệm**, không xuất log thật vào ticket hay CI.

## 2. Đọc trao đổi mạng nghĩa là đọc điều gì?

Một giao dịch HTTP có thể được hình dung như sau:

~~~text
Thiết bị / OkHttp                           Server
      │                                        │
      │ POST /v1/notes/sync                    │
      │ Authorization: Bearer <demo-token>     │
      │ JSON: các thay đổi ghi chú             │
      ├───────────────────────────────────────>│
      │                                        │
      │ HTTP 200 / 401 / 409 / 503             │
      │ Headers và JSON phản hồi               │
      │<───────────────────────────────────────┤
      │                                        │
      └─ Repository cập nhật Room              │
~~~

Các chuỗi trên là **minh họa**, không phải thông tin thực. Ngay trong môi trường thử nghiệm, nên dùng canary giả, không đưa khóa tài khoản thật vào tutorial hay test fixtures công khai.

Có ba mức quan sát:

| Mức | Ví dụ thông tin | Mức cần thiết |
| --- | --- | --- |
| **Tín hiệu vận hành** | “`NOTES_SYNC`, nhóm HTTP 5xx, mất 300 ms” | Thường đủ để phát hiện lỗi và độ trễ |
| **Metadata giao thức** | Raw URL, method, header, cookie, query, kích thước dữ liệu | Có thể tiết lộ tài khoản/từ khóa và phải xét kỹ |
| **Payload** | JSON request/response, token, tên và nội dung ghi chú | Rủi ro cao; không ghi vào telemetry của ứng dụng |

Câu hỏi log vận hành nên trả lời: *Thao tác nào đang lỗi? Lỗi HTTP hay transport? Nhóm status nào tăng? Mất bao lâu? Worker có retry không?*

Câu hỏi không nên giải bằng log: *Người dùng viết ghi chú gì? Token có giá trị nào? Người dùng đã tìm kiếm cụm từ nào? Error body chi tiết là gì?*

### Một ví dụ về tín hiệu đủ dùng

~~~text
operation=NOTES_SYNC
outcome=HTTP_5XX
duration_bucket=250-500ms
count=12
~~~

Đây là dữ liệu giả cho việc học. Nó không có URL thật, nội dung ghi chú hay token. Việc đo đạc trên hệ thống thật vẫn cần chính sách quyền truy cập, retention, giới hạn định danh và mục đích sử dụng.

## 3. Phân loại dữ liệu trước khi bật log

| Dữ liệu | Vị trí có thể xuất hiện | Có được ghi nguyên văn? | Thay thế |
| --- | --- | --- | --- |
| Access/refresh token | `Authorization`, body, đôi khi URL thiết kế sai | **Không** | Nhóm lỗi xác thực, không kèm token |
| Cookie/session | `Cookie`, `Set-Cookie` | **Không** | Bỏ khỏi telemetry |
| API key | Custom header, query | **Không** | Dùng nhãn thao tác cố định |
| Tiêu đề/nội dung ghi chú | Body JSON, response, lỗi server | **Không** | `NOTES_SYNC`, kết quả/bucket |
| `noteId` | URL path, body | **Không mặc định** | `NOTE_DETAIL`, không ghi ID |
| Email hoặc ID người dùng | Header, query, error message | **Không** | Mã lỗi tổng quát |
| Từ khóa tìm kiếm | `?search=...` hoặc `?q=...` | **Không** | `NOTES_SEARCH` |
| Raw URL | Path, query, đôi khi token | **Không** | Route template/enum |
| `Throwable.message`, stack trace | Exception/network/SDK | **Không mặc định** | `TRANSPORT_ERROR` |
| HTTP status group | Response code | Có thể, theo chính sách | `HTTP_2XX`, `HTTP_4XX` ... |
| Thời lượng | Đồng hồ monotonic | Có thể, nên bucket/aggregate nếu phù hợp | `durationMs` |
| Operation label cố định | Enum định nghĩa trong mã | Có thể | `NOTES_LIST`, `NOTES_SYNC` |

**Không coi `Content-Length`/byte count là luôn vô hại**: kích thước của ghi chú hoặc tải lên có thể gợi suy ra hành vi. Chỉ đo trường nào thực sự cần.

### Vì sao không chỉ xóa chuỗi “Bearer”?

Một bộ lọc `replace("Bearer", "***")` không có tác dụng với cookie, custom token header, URL-encoded text, tên ghi chú trong path hoặc body JSON có trường mới. Nếu đưa toàn bộ object vào serializer/log rồi mới che, dữ liệu đã đi qua một pipeline không cần thiết. Thiết kế **allowlist từ đầu** cho kết quả dễ kiểm thử hơn.

## 4. URL và log BASIC cũng có thể chứa bí mật

Ngay cả khi không ghi request body, một URL vẫn có thể lộ dữ liệu. Ví dụ **chỉ dùng dữ liệu giả**:

~~~text
GET /v1/notes?search=ke-hoach-on-thi
GET /v1/notes/note-17?access_token=DEMO_SECRET
GET /v1/note-title/Ghi-chu-rieng-cua-toi
~~~

Do đó, log “method + URL” chưa chắc an toàn; không cần có body hoặc `Authorization` thì mới nhạy cảm.

Những thao tác dưới đây **không nên dùng** cho request chứa dữ liệu người dùng:

~~~kotlin
// PHẢN VÍ DỤ: lộ URL và query string.
Log.d("NET", "Request URL: " + request.url.toString())

// PHẢN VÍ DỤ: data class có thể in title/content/token.
Log.d("NET", "Payload: " + noteUploadDto.toString())

// PHẢN VÍ DỤ: một số exception có thể chứa URL/bối cảnh.
Log.e("NET", "Request failed: " + exception.message)
~~~

Với Kotlin `data class`, `toString()` mặc định in giá trị các trường. Nếu model có `title`, `content` hoặc `token` thì log cả object có nguy cơ để lộ tất cả. Tương tự, `response.errorBody()?.string()` có thể chứa dữ liệu người dùng do server phản hồi.

**Một nguyên tắc cần ghi nhớ:** chỉ nhận diện thao tác tại runtime rồi **chuyển thành một enum cố định**; không serialise ra thông tin request đã dùng để phân loại.

## 5. Các mức của OkHttp HttpLoggingInterceptor

`HttpLoggingInterceptor` hữu ích khi debug **API giả hoặc dữ liệu kiểm thử không nhạy cảm**, nhưng không phải lời giải mặc định cho production.

| Level | Có thể được ghi | Với ứng dụng ghi chú |
| --- | --- | --- |
| `NONE` | Không log HTTP từ interceptor này | **Mặc định nên chọn** |
| `BASIC` | Request/response line, URL, status, thời gian | Raw URL/query có thể nhạy cảm |
| `HEADERS` | BASIC và headers | Có thể lộ bearer, cookies và header tùy biến |
| `BODY` | HEADERS và payload khi đọc được | Có thể lộ toàn bộ nội dung ghi chú/token |

Cách cấu hình cho một client **không log raw HTTP**:

~~~kotlin
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor

fun clientWithRawLoggingDisabled(): OkHttpClient {
    val logger = HttpLoggingInterceptor().apply {
        level = HttpLoggingInterceptor.Level.NONE
    }
    return OkHttpClient.Builder()
        .addInterceptor(logger)
        .build()
}
~~~

Nếu không cần interceptor này, **không gắn nó** là lựa chọn đơn giản hơn. Một số phiên bản có API như `redactHeader("Authorization")`, nhưng che vài header **không bảo đảm** URL, body, error response hoặc header mới được an toàn. Đừng bật `BODY` rồi hy vọng danh sách redaction luôn đầy đủ.

**`BuildConfig.DEBUG` không phải cơ chế bảo vệ dữ liệu.** QA builds, thiết bị thử, tệp Logcat, screenshot, báo lỗi và artifact CI đều có thể được chia sẻ. Chỉ dùng logging payload khi làm việc với **fixture tổng hợp và môi trường đã được cho phép**, không dùng tài khoản thật.

## 6. Định nghĩa telemetry chỉ nhận các kiểu giá trị an toàn

Thay vì cho phép một hàm `log(message: String)` tự do nhận bất kỳ văn bản nào, hãy giới hạn API telemetry thành enum và số:

~~~kotlin
enum class SafeOperation {
    NOTES_LIST,
    NOTE_DETAIL,
    NOTES_SYNC,
    OTHER
}

enum class SafeOutcome {
    HTTP_1XX,
    HTTP_2XX,
    HTTP_3XX,
    HTTP_4XX,
    HTTP_5XX,
    HTTP_OTHER,
    TRANSPORT_ERROR
}

data class NetworkMetric(
    val operation: SafeOperation,
    val outcome: SafeOutcome,
    val durationMs: Long
)

fun interface NetworkMetricsSink {
    fun record(metric: NetworkMetric)
}

fun httpOutcome(statusCode: Int): SafeOutcome =
    when (statusCode / 100) {
        1 -> SafeOutcome.HTTP_1XX
        2 -> SafeOutcome.HTTP_2XX
        3 -> SafeOutcome.HTTP_3XX
        4 -> SafeOutcome.HTTP_4XX
        5 -> SafeOutcome.HTTP_5XX
        else -> SafeOutcome.HTTP_OTHER
    }
~~~

**Lợi ích:** Không thể vô tình truyền `request.url` hoặc `note.content` vào `SafeOperation`, vì trường yêu cầu enum có danh sách cho phép cố định. Không có `Map<String, Any>` tùy ý kèm theo mà một thư viện SDK có thể tự động “enrich” bằng dữ liệu riêng tư.

### Nhận diện route mà không ghi route thật

Giả sử ứng dụng có ba API:

~~~text
GET  /v1/notes
GET  /v1/notes/{noteId}
POST /v1/notes/sync
~~~

Có thể **đọc path trong bộ nhớ** để phân loại nhưng chỉ phát ra nhãn cố định:

~~~kotlin
import okhttp3.Request

fun safeOperation(request: Request): SafeOperation {
    val path = request.url.encodedPath

    return when {
        request.method == "GET" &&
            path == "/v1/notes" ->
            SafeOperation.NOTES_LIST

        request.method == "GET" &&
            path.startsWith("/v1/notes/") ->
            SafeOperation.NOTE_DETAIL

        request.method == "POST" &&
            path == "/v1/notes/sync" ->
            SafeOperation.NOTES_SYNC

        else -> SafeOperation.OTHER
    }
}
~~~

`path` **không** được đưa vào `NetworkMetric`. Nhánh `OTHER` phải giữ là một enum tĩnh, **không bao giờ thành “log full URL khi không nhận dạng được”**.

Ở dự án nhiều endpoint, phân loại bằng route template hoặc nhãn do API call site cung cấp sẽ chính xác hơn phép `startsWith`; điều kiện trên chỉ minh họa cách giữ giá trị đầu ra an toàn. Không để công việc phân loại thao tác trở thành logic xác thực quyền truy cập.

 

## 7. OkHttp application interceptor chỉ phát metric an toàn

Một `Interceptor` có thể quan sát kết quả HTTP mà **không đọc headers, body hay URL hoàn chỉnh**. Ví dụ sau sử dụng `safeOperation(request)` từ mục 6, chỉ gửi `NetworkMetric` vào sink và vẫn trả response nguyên vẹn cho Repository.

~~~kotlin
import java.io.IOException
import okhttp3.Interceptor
import okhttp3.Response

class SafeMetricsInterceptor(
    private val sink: NetworkMetricsSink,
    private val nowNanos: () -> Long = { System.nanoTime() }
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        val operation = safeOperation(request)
        val startedAt = nowNanos()

        return try {
            val response = chain.proceed(request)

            publish(
                NetworkMetric(
                    operation = operation,
                    outcome = httpOutcome(response.code),
                    durationMs = elapsedMs(startedAt)
                )
            )
            response
        } catch (failure: IOException) {
            publish(
                NetworkMetric(
                    operation = operation,
                    outcome = SafeOutcome.TRANSPORT_ERROR,
                    durationMs = elapsedMs(startedAt)
                )
            )
            // Để Repository quyết định lỗi và chính sách retry.
            throw failure
        }
    }

    private fun elapsedMs(startedAt: Long): Long =
        ((nowNanos() - startedAt) / 1_000_000L)
            .coerceAtLeast(0L)

    private fun publish(metric: NetworkMetric) {
        try {
            sink.record(metric)
        } catch (_: Exception) {
            // Telemetry lỗi không được phá hỏng request.
            // Không log exception của sink ở đây.
        }
    }
}
~~~

**Đặc điểm an toàn:** Đối tượng `NetworkMetric` **không có trường** cho token, note ID, request/response body, headers, raw URL hoặc `IOException.message`. Bộ phân loại chỉ đọc path để chọn **một enum**; nó không đưa path ra sink.

**Hai giới hạn về phép đo:**

- Với application interceptor, `chain.proceed(request)` trả về khi nhận được response, thường sau khi có **response headers**. Số `durationMs` ở đây **không đo toàn bộ thời gian tiêu thụ body**, đặc biệt với streaming response.
- Application interceptor đo một điểm trên **logical HTTP call** theo vị trí của nó; redirects, retries hoặc cache có thể làm số lần trao đổi mạng vật lý khác số metric. Đừng gọi thẳng metric này là “số gói tin” hay “tổng lượt kết nối”.

Trong ví dụ, nếu sink lỗi thì `publish` bắt exception để **không làm hỏng kết quả HTTP**. Sink vẫn phải tự tuân thủ chính sách riêng tư; không được tự động thêm thông tin tài khoản, advertising ID, device ID hoặc raw URL vào sự kiện.

## 8. Kết nối Retrofit mà không gắn logger chứa payload

Client dùng chung có thể được cấu hình qua DI:

~~~kotlin
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.moshi.MoshiConverterFactory

fun createNotesRetrofit(sink: NetworkMetricsSink): Retrofit {
    val client = OkHttpClient.Builder()
        .addInterceptor(SafeMetricsInterceptor(sink))
        // Không gắn BODY/HEADERS HTTP logger.
        .build()

    return Retrofit.Builder()
        .baseUrl("https://api.example.com/")
        .client(client)
        .addConverterFactory(MoshiConverterFactory.create())
        .build()
}
~~~

`https://api.example.com/` là địa chỉ giả cho bài học. Để triển khai, dự án cần dependency Retrofit, OkHttp và converter Moshi với phiên bản tương thích, cùng cấu hình Moshi/Kotlin adapters phù hợp với DTO thực tế.

Authentication interceptor có thể thêm `Authorization` ở tầng mạng, nhưng **không được in giá trị header**. Không lưu token trong URL. Dùng HTTPS với kiểm tra TLS chuẩn; không vô hiệu hóa certificate/hostname verification để tiện xem request. Nếu cần chặn traffic trong lab, chỉ làm ở **môi trường test do nhóm kiểm soát** và bằng dữ liệu tổng hợp, không bật cài đặt TLS thiếu an toàn trong bản phát hành.

### Vì sao không dùng một Logcat logger “thông minh”?

Một `Logger` nhận `String` tùy ý có thể bị gọi nhầm với `request.toString()`, DTO hoặc exception; cách tốt hơn là **API phân loại có kiểu**, sau đó hệ thống thu thập chỉ nhận aggregation. Nếu production không thực sự cần telemetry, **tắt gửi sự kiện** hoàn toàn là lựa chọn hợp lệ.

### Vị trí application và network interceptor

OkHttp có hai kiểu interceptor chính:

- **Application interceptor**: quan sát logical call ở tầng ứng dụng, phù hợp với metric tổng quan mà bài này minh họa.
- **Network interceptor**: có thể được gọi với từng network exchange, kể cả một số trường hợp redirect/retry. Nó không nhất thiết chạy khi response được phục vụ hoàn toàn từ cache.

Chọn loại theo **định nghĩa metric**, không gắn cả hai rồi cộng tổng mà không có cơ chế loại trùng. Dù thuộc loại nào, **đừng đọc body** để làm telemetry.

## 9. Khi cần quan sát toàn bộ vòng đời: OkHttp EventListener

Một `EventListener` có callback cho DNS, kết nối, bắt đầu/hoàn thành call và lỗi. Nó hỗ trợ theo dõi vòng đời mà **không yêu cầu đọc nội dung JSON**.

Vì `callEnd` không tự cung cấp HTTP status code, hãy tạo loại dữ liệu **khác** với `NetworkMetric` ở mục 7:

~~~kotlin
import java.io.IOException
import okhttp3.Call
import okhttp3.EventListener

enum class SafeCallSignal {
    CALL_COMPLETED,
    CALL_FAILED
}

data class SafeCallMetric(
    val operation: SafeOperation,
    val signal: SafeCallSignal,
    val durationMs: Long
)

fun interface SafeCallSink {
    fun record(metric: SafeCallMetric)
}

class SafeCallEventListener(
    private val operation: SafeOperation,
    private val sink: SafeCallSink,
    private val nowNanos: () -> Long = { System.nanoTime() }
) : EventListener() {

    private val start = nowNanos()

    override fun callEnd(call: Call) {
        publish(SafeCallSignal.CALL_COMPLETED)
    }

    override fun callFailed(call: Call, ioe: IOException) {
        // Không đọc ioe.message, Call.request().url hoặc headers.
        publish(SafeCallSignal.CALL_FAILED)
    }

    private fun publish(signal: SafeCallSignal) {
        val elapsed =
            ((nowNanos() - start) / 1_000_000L)
                .coerceAtLeast(0L)

        try {
            sink.record(SafeCallMetric(operation, signal, elapsed))
        } catch (_: Exception) {
            // Không làm hỏng lời gọi mạng và không log exception.
        }
    }
}
~~~

Để triển khai, `EventListener.Factory` tạo một listener **mới cho mỗi Call**. Nhãn operation có thể xác định qua `safeOperation(call.request())` rồi truyền vào constructor, nhưng chỉ truyền **enum**, tuyệt đối không gửi raw URL.

`callEnd` là tín hiệu call kết thúc bình thường, **không có nghĩa API trả HTTP 2xx**: một response 404 được nhận và tiêu thụ thành công vẫn là một call hoàn tất ở tầng transport. Cần phân biệt rõ **HTTP outcome** và **lifecycle outcome**. Khi đọc toàn bộ response body bằng các API thích hợp, số đo ở listener có thể bao gồm cả phần tiêu thụ body/đóng response; vì vậy nó cũng không tương đương thời lượng từ interceptor.

**Không cộng số lần `CALL_COMPLETED` với số lần `HTTP_2XX` rồi gọi là tổng request**: hai metric có thể cùng phát từ một lời gọi.

## 10. Map lỗi mạng sang dữ liệu nghiệp vụ, không map sang log thô

Dữ liệu mạng đến từ Retrofit phải đi qua tầng dữ liệu, không chạy thẳng vào Composable. Ví dụ một API đồng bộ:

~~~kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.POST

data class NoteChangeDto(
    val noteId: String,
    val title: String,
    val content: String,
    val revision: Long
)

data class SyncBatchDto(
    val changes: List<NoteChangeDto>
)

interface NotesApi {
    @POST("v1/notes/sync")
    suspend fun upload(
        @Body request: SyncBatchDto
    ): Response<Unit>
}
~~~

`NoteChangeDto` chứa **dữ liệu riêng tư**: dù nó là `data class`, **không gọi `toString()` để log**. Converter chỉ làm nhiệm vụ mã hóa request; nó không cần đưa JSON lên Logcat.

Dùng kết quả có ý nghĩa nghiệp vụ:

~~~kotlin
sealed interface SyncAttemptResult {
    data object SavedRemotely : SyncAttemptResult
    data object AuthenticationRequired : SyncAttemptResult
    data object ConflictNeedsResolution : SyncAttemptResult
    data object RetryLater : SyncAttemptResult
    data object Rejected : SyncAttemptResult
}
~~~

Data source có thể ánh xạ HTTP response và transport exception thành kết quả đó:

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.CancellationException

class NotesRemoteDataSource(
    private val api: NotesApi
) {
    suspend fun uploadBatch(
        batch: SyncBatchDto
    ): SyncAttemptResult {
        return try {
            val response = api.upload(batch)

            when (response.code()) {
                in 200..299 ->
                    SyncAttemptResult.SavedRemotely

                401 ->
                    SyncAttemptResult.AuthenticationRequired

                409 ->
                    SyncAttemptResult.ConflictNeedsResolution

                408, 429 ->
                    SyncAttemptResult.RetryLater

                in 500..599 ->
                    SyncAttemptResult.RetryLater

                else ->
                    SyncAttemptResult.Rejected
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (networkError: IOException) {
            // Timeout/transport error; không đọc message.
            SyncAttemptResult.RetryLater
        }
    }
}
~~~

**Đây là policy minh họa**, không phải quy tắc chung cho mọi API:

- 401 thường cần xử lý đăng nhập/làm mới phiên có kiểm soát, **không** retry vô hạn cùng token đã hết hạn.
- 403 có thể là từ chối quyền, 404 là endpoint/đối tượng không tồn tại; cần quy tắc nghiệp vụ cụ thể.
- 409 thường yêu cầu giải quyết xung đột revision, **không** chỉ gửi lại body cũ.
- 408/429/5xx có thể retry với **backoff**, giới hạn thử lại và `Retry-After` hợp lệ khi có.
- Lỗi JSON parsing/converter có thể không phải `IOException`; cần có chiến lược xử lý lỗi dữ liệu riêng, không bắt mọi `Exception` rồi gọi là “mạng yếu”.
- HTTP 2xx chỉ xác nhận thành công theo hợp đồng API; trạng thái “đã đồng bộ” còn phải cập nhật Room nhất quán.

Không đưa `response.errorBody()?.string()`, `networkError.message` hay đối tượng `batch` vào UI error hoặc logging SDK. ViewModel chỉ nhận kết quả nghiệp vụ và hiển thị một câu ngắn có thể bản địa hóa.

## 11. Flow từ Room đến Compose không cần biết raw response

Màn đồng bộ không nên nhận `Response<Unit>` hoặc `IOException` từ API rồi tự quyết định hiển thị. Đường đi hợp lý:

~~~mermaid
flowchart TD
    A["Người dùng sửa ghi chú trong Compose"] --> B["ViewModel gửi action Save"]
    B --> C["Repository ghi Room và outbox"]
    C --> D["Room Flow: bản ghi đã lưu cục bộ"]
    D --> E["ViewModel StateFlow<UiState>"]
    E --> F["Compose: Đã lưu / Chờ đồng bộ / Lỗi"]
    C --> G["WorkManager đọc mục chờ"]
    G --> H["Retrofit và OkHttp HTTPS"]
    H --> I{"Kết quả?"}
    I -->|2xx hợp lệ| J["Repository đánh dấu synced trong Room"]
    I -->|429, 5xx, IO| K["Retry có backoff"]
    I -->|401 hoặc 409| L["Cần đăng nhập/giải quyết conflict"]
    J --> D
    K --> D
    L --> D
    H --> M["SafeMetricsInterceptor"]
    M --> N["Chỉ operation + outcome + duration"]
~~~

**Hai luồng độc lập nhưng tương tác:**

1. **Luồng dữ liệu nghiệp vụ:** Retrofit response được Repository xử lý, Room cập nhật `SyncState`, ViewModel/Compose render.
2. **Luồng đo vận hành:** interceptor tạo metric an toàn, không làm thay đổi state nghiệp vụ, không lưu note content.

Ví dụ state cho UI:

~~~kotlin
sealed interface NoteSyncUiState {
    data object LocallySaved : NoteSyncUiState
    data object WaitingForNetwork : NoteSyncUiState
    data object Syncing : NoteSyncUiState
    data object Synced : NoteSyncUiState
    data object SignInRequired : NoteSyncUiState
    data object Conflict : NoteSyncUiState
    data object SyncFailed : NoteSyncUiState
}
~~~

Trạng thái đó có thể được ViewModel phát qua `StateFlow`, Compose collect bằng `collectAsStateWithLifecycle()`. Không cần đưa token, request body, note ID hoặc thông báo exception vào `UiState` chỉ để người dùng xem tiến độ đồng bộ.

**Thông điệp “Đã lưu trên thiết bị” khác “Đã đồng bộ”.** Việc enqueue WorkManager thành công không chứng minh server đã xác nhận; phải dựa trên dữ liệu do Repository cập nhật sau phản hồi hợp lệ.

## 12. Worker cần retry nhưng không để lộ InputData và exception

WorkManager được thiết kế để chạy tác vụ nền có thể trì hoãn, với ràng buộc mạng và retry; Worker có thể chạy khi không có màn Compose. Tránh truyền toàn bộ nội dung ghi chú, access token hoặc batch JSON qua `Data` của WorkManager. Nên lưu các thay đổi cần gửi tại Room/outbox rồi để Worker truy vấn dữ liệu đó khi chạy.

Ví dụ luồng xử lý Worker:

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

interface PendingNotesSync {
    suspend fun syncPending(): SyncAttemptResult
}

class SyncNotesWorker(
    context: Context,
    params: WorkerParameters,
    private val sync: PendingNotesSync
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        return try {
            when (sync.syncPending()) {
                SyncAttemptResult.SavedRemotely ->
                    Result.success()

                SyncAttemptResult.RetryLater ->
                    Result.retry()

                SyncAttemptResult.AuthenticationRequired,
                SyncAttemptResult.ConflictNeedsResolution,
                SyncAttemptResult.Rejected ->
                    Result.failure()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (network: IOException) {
            Result.retry()
        }
    }
}
~~~

Mã giả định có **WorkerFactory/DI** tạo Worker với `PendingNotesSync`. WorkManager không tự biết cách inject dependency qua constructor ba tham số; cấu hình factory của dự án là bắt buộc.

`Result.failure()` ở đây có nghĩa **không retry tự động lần này**. Nó **không được xóa outbox trái phép** hoặc khiến ứng dụng quên trạng thái “cần đăng nhập”, “xung đột” và “bị từ chối”. Data layer phải ghi trạng thái cần người dùng xử lý trong Room trước khi Worker kết thúc; khi người dùng đăng nhập lại hoặc giải quyết conflict, có thể lên lịch một lượt phù hợp khác.

**Không làm những việc sau trong Worker:**

~~~kotlin
// PHẢN VÍ DỤ: InputData có thể chứa dữ liệu riêng tư.
Log.d("Sync", "input=" + inputData.toString())

// PHẢN VÍ DỤ: exception.message có thể chứa URL.
Log.e("Sync", "retry because " + error.message)

// PHẢN VÍ DỤ: không log cả batch JSON từ Room.
Log.d("Sync", "pending=" + pendingNotes.toString())
~~~

Nếu cần chẩn đoán, chỉ ghi các trạng thái tĩnh như `SYNC_RETRY_SCHEDULED`, `SYNC_AUTH_REQUIRED` và số đếm tổng hợp **khi đã đánh giá quyền riêng tư**; không thêm note ID hoặc độ dài nội dung.

## 13. Khi mất mạng: quan sát chính sách thay vì quan sát nội dung

Một luồng offline-first có thể được kiểm tra mà không biết người dùng ghi gì:

~~~text
UI: Người học nhấn Lưu
  ↓
Repository: Room transaction lưu ghi chú và outbox
  ↓
UI: "Đã lưu trên thiết bị, chờ đồng bộ"
  ↓
WorkManager: chỉ chạy khi đủ điều kiện mạng
  ↓
OkHttp: TRANSPORT_ERROR hoặc HTTP_5XX
  ↓
Worker: Result.retry(), áp dụng backoff
  ↓
Sau khi có mạng: server phản hồi thành công
  ↓
Repository: xác nhận outbox và cập nhật Room
  ↓
UI: "Đã đồng bộ"
~~~

Các câu hỏi chẩn đoán:

- **Mạng vắng mặt:** WorkManager đã có constraint network phù hợp chưa? Outbox có còn mục chờ không?
- **HTTP 401:** phiên đăng nhập còn hợp lệ không? Có chính sách đăng nhập lại thay vì retry vô hạn không?
- **HTTP 409:** Repository có phát hiện revision conflict và giữ bản nháp cục bộ không?
- **HTTP 429:** có tôn trọng giới hạn tốc độ và backoff không?
- **HTTP 5xx:** có lỗi server tạm thời không? Tỉ lệ lỗi theo operation có tăng không?
- **UI báo đã đồng bộ quá sớm:** có đang nhầm “đã ghi Room” hoặc “đã enqueue Worker” thành “server đã xác nhận” không?

Không câu hỏi nào đòi hỏi phải log **nội dung ghi chú** hoặc **giá trị token**. Khi cần tái hiện, tạo bản ghi giả có cấu trúc tương tự và thao tác trên server thử nghiệm.

## 14. Kiểm thử rò rỉ với MockWebServer và chuỗi canary

Một interceptor được gọi là “an toàn” cần có **test chứng minh dữ liệu riêng tư không đi vào sink**. Cách làm là tạo các chuỗi giả **chỉ có trong test**, cố tình đặt chúng ở nhiều vị trí mà logger thường vô tình in:

- Header `Authorization` chứa `TOKEN_CANARY_FOR_TEST`.
- Header `Cookie` chứa `COOKIE_CANARY_FOR_TEST`.
- Query string chứa `SEARCH_CANARY_FOR_TEST`.
- Body JSON có `PRIVATE_TITLE_CANARY` và `PRIVATE_CONTENT_CANARY`.
- Response body cũng có `RESPONSE_CANARY`.

**Canary không phải bí mật thật.** Nó là dữ liệu kiểm thử để phát hiện hành vi ghi ngoài hợp đồng. Không dùng access token của nhà phát triển hoặc nội dung người dùng thật trong fixture.

### Test 1 — request/response có dữ liệu riêng nhưng metric chỉ có enum

Dùng `MockWebServer` để xử lý request cục bộ và không cần internet:

~~~kotlin
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class SafeNetworkMetricsTest {

    private class RecordingSink : NetworkMetricsSink {
        val events = mutableListOf<NetworkMetric>()

        override fun record(metric: NetworkMetric) {
            events.add(metric)
        }
    }

    @Test
    fun requestAndResponseSecretsNeverEnterMetric() {
        val server = MockWebServer()
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody("RESPONSE_CANARY")
        )
        server.start()

        try {
            val sink = RecordingSink()
            val client = OkHttpClient.Builder()
                .addInterceptor(SafeMetricsInterceptor(sink))
                .build()

            val payload =
                """{"id":"note-17","title":"PRIVATE_TITLE_CANARY","content":"PRIVATE_CONTENT_CANARY"}"""

            val request = Request.Builder()
                .url(
                    server.url(
                        "/v1/notes/sync?search=SEARCH_CANARY_FOR_TEST"
                    )
                )
                .header(
                    "Authorization",
                    "Bearer TOKEN_CANARY_FOR_TEST"
                )
                .header(
                    "Cookie",
                    "session=COOKIE_CANARY_FOR_TEST"
                )
                .post(
                    payload.toRequestBody(
                        "application/json".toMediaType()
                    )
                )
                .build()

            client.newCall(request).execute().use { response ->
                assertEquals(200, response.code)
                // Đọc body trong test để bao phủ response nhạy cảm.
                assertEquals(
                    "RESPONSE_CANARY",
                    response.body?.string()
                )
            }

            assertEquals(1, sink.events.size)
            assertEquals(
                SafeOperation.NOTES_SYNC,
                sink.events.single().operation
            )
            assertEquals(
                SafeOutcome.HTTP_2XX,
                sink.events.single().outcome
            )

            // Chỉ serialize chính các metric, KHÔNG serialize request.
            val exported = sink.events.toString()

            listOf(
                "TOKEN_CANARY_FOR_TEST",
                "COOKIE_CANARY_FOR_TEST",
                "SEARCH_CANARY_FOR_TEST",
                "PRIVATE_TITLE_CANARY",
                "PRIVATE_CONTENT_CANARY",
                "RESPONSE_CANARY"
            ).forEach { secret ->
                assertFalse(exported.contains(secret))
            }
        } finally {
            server.shutdown()
        }
    }
}
~~~

Test này cố tình cung cấp dữ liệu nhạy cảm cho **HTTP stack giả** để chắc chắn interceptor không đưa chúng vào **RecordingSink**. Nó chỉ kiểm tra **sink đã thiết kế**, không chứng minh tất cả SDK khác hoặc hệ điều hành đều không ghi log. Cần kiểm tra thêm cấu hình logging toàn ứng dụng.

`MockWebServer` thường được thêm như một dependency **testImplementation** riêng, theo artifact và phiên bản tương thích dự án; JUnit 4 dùng `testImplementation("junit:junit:...")`. Nếu dự án dùng OkHttp/MockWebServer phiên bản mới có namespace hoặc API khác, điều chỉnh import theo dependency thực tế.

### Test 2 — ID/query trong đường dẫn vẫn không xuất hiện

Cũng với `MockWebServer`, có thể tạo thêm một test:

~~~kotlin
@Test
fun noteIdInPathIsNotWrittenToMetric() {
    val server = MockWebServer()
    server.enqueue(
        MockResponse()
            .setResponseCode(404)
            .setBody("PRIVATE_RESPONSE_CANARY")
    )
    server.start()

    try {
        val events = mutableListOf<NetworkMetric>()
        val sink = NetworkMetricsSink { events.add(it) }
        val client = OkHttpClient.Builder()
            .addInterceptor(SafeMetricsInterceptor(sink))
            .build()

        val request = Request.Builder()
            .url(
                server.url(
                    "/v1/notes/PRIVATE_NOTE_ID_CANARY?q=PRIVATE_QUERY_CANARY"
                )
            )
            .get()
            .build()

        client.newCall(request).execute().use { response ->
            assertEquals(404, response.code)
        }

        assertEquals(SafeOperation.NOTE_DETAIL, events.single().operation)
        assertEquals(SafeOutcome.HTTP_4XX, events.single().outcome)

        val exported = events.toString()
        assertFalse(exported.contains("PRIVATE_NOTE_ID_CANARY"))
        assertFalse(exported.contains("PRIVATE_QUERY_CANARY"))
        assertFalse(exported.contains("PRIVATE_RESPONSE_CANARY"))
    } finally {
        server.shutdown()
    }
}
~~~

Trong bài học, đoạn này được đặt **trong cùng class test** với các import `MockWebServer`, `MockResponse`, `Request`, `OkHttpClient` và `Assert` của ví dụ trước. Kết quả mong đợi chỉ là `NOTE_DETAIL`/`HTTP_4XX`; không phải một dòng log chứa `/v1/notes/PRIVATE_NOTE_ID_CANARY`.

### Test 3 — IOException có message nhạy cảm

Một interceptor mô phỏng transport exception có thể ném `IOException` chứa canary; `SafeMetricsInterceptor` phải **chỉ phát `TRANSPORT_ERROR`** mà không đọc `message`.

~~~kotlin
import java.io.IOException
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.Request
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

@Test
fun exceptionMessageIsNotIncludedInMetric() {
    val events = mutableListOf<NetworkMetric>()
    val client = OkHttpClient.Builder()
        .addInterceptor(
            SafeMetricsInterceptor(NetworkMetricsSink { events.add(it) })
        )
        .addInterceptor(
            Interceptor {
                throw IOException("URL_HAS_TOKEN_CANARY_FOR_TEST")
            }
        )
        .build()

    val request = Request.Builder()
        .url("https://example.invalid/v1/notes")
        .build()

    try {
        client.newCall(request).execute().close()
        throw AssertionError("Expected IOException")
    } catch (_: IOException) {
        // Lỗi transport giả lập đúng như dự kiến.
    }

    assertEquals(
        SafeOutcome.TRANSPORT_ERROR,
        events.single().outcome
    )
    assertFalse(
        events.toString().contains("URL_HAS_TOKEN_CANARY_FOR_TEST")
    )
}
~~~

Test này không gọi mạng thật vì interceptor thứ hai ném lỗi trước khi gọi `chain.proceed`. Khi tích hợp vào file test, đặt method có `@Test` **bên trong class test** cùng các import tương ứng. Không dùng `Log.e("...", exception)` trong test, vì nó có thể in message và stack trace nhạy cảm ra output CI ngay cả khi sink vẫn an toàn.

### Thêm kiểm soát ở nhiều tầng

Canary tests nên được bổ sung cho:

- Một API trả `401` kèm error body chứa chuỗi giả.
- Một API trả `409` kèm trường conflict có dữ liệu giả.
- Một batch upload có nhiều ghi chú với content dài.
- Một URL có percent-encoded query hoặc giá trị ID phức tạp.
- Một lỗi converter/serialization; đảm bảo crash reporter không tự gửi body/DTO.
- Một Worker nhận trạng thái chờ đồng bộ; kiểm tra metric không chứa `inputData` hay outbox row.
- Sự kiện được gửi từ SDK quan sát bên thứ ba: schema được **allowlist**, không cho tự thêm request fields.

Đặc biệt: nếu test thất bại, **không in toàn bộ request/response** để hỗ trợ gỡ lỗi vì điều đó vô tình tạo đúng rò rỉ cần tránh. Trong test fixture có thể dùng dữ liệu giả; trong test với dữ liệu thật không bao giờ dump object chứa thông tin cá nhân.

## 15. Khi nào dùng Android Studio Network Inspector hoặc proxy?

**Android Studio Network Inspector** và công cụ proxy/HTTP inspector có thể giúp nhìn thấy request, response, headers và đôi khi body tùy client/cấu hình. Đây là công cụ **phục vụ phát triển và thử nghiệm**, không phải lý do để ghi toàn bộ traffic production.

Quy trình an toàn khi cần kiểm tra chi tiết một request:

1. Chạy **emulator hoặc thiết bị test được phép**, dùng **tài khoản giả** và ghi chú tổng hợp.
2. Xóa dữ liệu cũ nhạy cảm khỏi test database hoặc dùng bản database được tạo mới.
3. Tái hiện đúng hành vi: giả lập 401, 409, 429, timeout hoặc 503 bằng **mock server/staging**.
4. Dùng Network Inspector/MockWebServer kiểm tra chi tiết **trong môi trường đó**. Không copy body/headers thực sang Slack, issue tracker hay crash attachment.
5. Ghi vào báo cáo chỉ **bản tóm tắt đã được kiểm duyệt**: operation, kết quả, điều kiện tái hiện bằng dữ liệu giả, phiên bản build và bước khắc phục.
6. Nếu thực sự cần export file trace/HAR, kiểm tra quyền truy cập, dữ liệu có trong file, thời hạn lưu, xóa metadata/identifiers theo quy trình được duyệt. Không mặc định “đã che Authorization là đủ”.
7. Không thay đổi TLS trust manager/hostname verifier của bản release hoặc tắt kiểm tra chứng chỉ để tiện xem traffic.

Việc ứng dụng **không gọi `Log.d`** không có nghĩa một công cụ network inspection đã được kích hoạt sẽ không đọc được payload. Đây là **hai kênh quan sát khác nhau**; mỗi kênh cần quyền hạn và cách xử lý dữ liệu riêng.

### Debug an toàn không yêu cầu dữ liệu thật

Dùng `MockWebServer`, fake DTO, test JWT đã bị vô hiệu hoặc chuỗi canary tự tạo. Phần lớn lỗi HTTP có thể tái hiện bằng **status code, delay và lỗi IO giả** mà không cần nội dung thật của ghi chú. Nếu lỗi chỉ xảy ra với dữ liệu cụ thể, hãy **biến đổi dữ liệu thành fixture tối giản không nhận diện được người dùng** trước khi đưa vào nhóm debug, theo chính sách tổ chức.

## 16. Ghi log an toàn trên Android không chỉ là OkHttp

Một request có thể đi qua nhiều nguồn logging khác nhau:

| Vị trí | Ví dụ lỗi | Cách phòng ngừa |
| --- | --- | --- |
| Retrofit/OkHttp | `HttpLoggingInterceptor.Level.BODY` | Không bật trên dữ liệu thật; dùng metric allowlist |
| Repository | `Log.d("DATA", uploadDto.toString())` | Không log DTO, entity, batch hoặc ghi chú |
| ViewModel | In nguyên exception/response vào `UiState` | Ánh xạ thành mã lỗi nghiệp vụ hoặc message an toàn |
| WorkManager | In `inputData`, pending outbox, `Throwable` | Chỉ đếm/tổng hợp trạng thái cố định |
| Crash reporting | Gắn request headers hoặc response body vào custom key | Schema chặt chẽ, chỉ dùng nhãn cố định; kiểm tra SDK và breadcrumb |
| Analytics SDK | Event với user ID, note ID, URL | Không gửi các trường không cần thiết; audit cấu hình enrichment |
| Logcat debug | `println` hoặc `Timber.d` log DTO | Rà soát mã debug/release và CI artifacts |
| Test/CI | Test thất bại rồi dump cả `RecordedRequest` | Thông báo lỗi test bằng enum/assertion, không dump raw data |
| Screenshot/video | Chụp Network Inspector có payload | Chỉ dùng dữ liệu giả; kiểm tra trước khi chia sẻ |
| Server/proxy | Reverse proxy tự log raw path/query | Phối hợp backend để giảm/che ở log server, không chỉ Android |

**Đặt trách nhiệm ở nhiều tầng:** mobile client phải tránh tự log, backend cũng phải tránh lưu raw URL/body không cần thiết, pipeline analytics/crash reports phải kiểm soát thuộc tính dữ liệu. Token không được xem là “đã an toàn” chỉ vì Android không ghi nó trong Logcat.

### Đừng chỉ bật/tắt logger dựa vào build type

Release không có `Log.d` nhưng debug lại ghi thông tin thật vẫn có thể gây rò rỉ qua QA tickets. Nếu cần có logging ở debug build, vẫn giữ **schema safe**. Với payload inspection, chỉ bật trong **fixture/staging test không có dữ liệu thật** và tắt mặc định. Một feature flag có thể bị bật sai, vì vậy phải có ranh giới dữ liệu và quyền, không chỉ dựa vào tên biến.

## 17. Checklist trước khi phát hành qua Google Play

| Kiểm tra | Câu hỏi xác minh | Kết quả mong muốn |
| --- | --- | --- |
| HTTP logging | Có interceptor `HEADERS`/`BODY` trong client production không? | Không |
| URL logging | Có in `request.url` hoặc `HttpUrl.toString()` không? | Không |
| Header logging | Có in Authorization, Cookie, Set-Cookie, custom auth headers không? | Không |
| Payload logging | Có log DTO/entity/JSON/error body không? | Không |
| Exception logging | Có đưa `message`/stack trace chưa phân loại vào telemetry không? | Không mặc định |
| Observability | Các trường metric có allowlist, typed enum và không có identifier không? | Có |
| WorkManager | Worker có log `inputData`/outbox hoặc token không? | Không |
| CI/test | Canary tests chạy trên client thực sự dùng ở build release không? | Có |
| SDK thứ ba | Analytics/crash SDK có tự gửi request metadata/breadcrumbs nhạy cảm không? | Đã kiểm tra |
| Mạng | App dùng HTTPS và TLS verification chuẩn không? | Có |
| Quyền truy cập | Telemetry có quyền, retention, sampling và chính sách bảo vệ không? | Có |
| Ticket hỗ trợ | Báo lỗi có chứa network capture thô từ tài khoản thật không? | Không |
| Offline | HTTP errors và retries không làm mất bản ghi Room/outbox không? | Đã kiểm chứng |
| Giao diện | Lỗi được trình bày rõ mà không lộ token/nội dung riêng tư không? | Có |

**Lưu ý về crash reports:** Một crash SDK có thể ghi exception message/stack trace. Điều này đôi khi hữu ích để xác định bug, nhưng phải đánh giá dữ liệu có thể xuất hiện trong các trường đó. Khi kiểm soát được ứng dụng, ưu tiên **lỗi có mã an toàn và ngữ cảnh phân loại**, không đính nguyên request hoặc response vào exception được báo cáo.

## 18. Lỗi thường gặp và hậu quả

| Sai lầm | Hậu quả | Thay thế |
| --- | --- | --- |
| Bật BODY logger để “dễ debug” | Nội dung ghi chú và token có thể ra Logcat | Mock server + canary, metrics tối giản |
| Nghĩ BASIC an toàn vì không có JSON | URL/query/path vẫn có thể nhạy cảm | Không log raw URL |
| Chỉ redact Authorization | Cookie, query, ID, error body vẫn lọt | Allowlist fields, không đọc body |
| `Log.e(tag, exception.message)` | Exception có thể chứa URL/bối cảnh | Event `TRANSPORT_ERROR` |
| Log toàn bộ `data class` | `toString()` in content/token | Map sang enum/status an toàn |
| Gửi `noteId` trong mọi analytics event | Tạo dấu vết hành vi liên kết giữa các lần sử dụng | Không gửi ID nếu không cần |
| Tự log body khi HTTP 4xx/5xx | Error payload có thể phản chiếu dữ liệu riêng tư | Map mã lỗi nghiệp vụ, không log errorBody |
| Gửi token qua query | Có thể bị lộ trong history, proxy và access logs | Header Authorization qua HTTPS |
| Để Worker log outbox | Tạo bản sao dữ liệu offline | Chỉ log loại kết quả tổng hợp |
| Dùng Logcat là nguồn sự thật của sync | Log thiếu hoặc bị xóa, không có giao dịch | Room/outbox làm nguồn dữ liệu |
| Đọc 401 là “mạng yếu” | Retry vô hạn, bỏ qua đăng nhập hết hạn | Phân loại auth failure |
| Coi enqueue thành công là synced | UI báo sai trạng thái dữ liệu | Cập nhật Room sau xác nhận server |
| Giữ telemetry sink thực thi I/O blocking trong interceptor | Có thể tăng độ trễ request | Tập hợp metric nhẹ và xử lý phù hợp |
| Sửa certificate verifier để inspect nhanh | Làm suy yếu bảo mật kết nối | Chỉ dùng môi trường test/công cụ được phép |

## 19. Bài thực hành: quan sát đồng bộ ghi chú nhưng không lộ dữ liệu

**Tình huống.** Một ứng dụng ghi chú học tập đang có bản ghi trong Room:

| Trường | Giá trị giả định |
| --- | --- |
| `noteId` | `note-17` |
| Tiêu đề | “Room ngoại tuyến” |
| Nội dung | “Chú thích về Flow và WorkManager” |
| `pendingSync` | `true` |
| API | `POST /v1/notes/sync` |
| Xác thực | Header `Authorization: Bearer TOKEN_CANARY_FOR_TEST` |
| Mạng | Khi bắt đầu, không có kết nối |
| WorkManager | Đã lên lịch đồng bộ khi mạng trở lại |

**Các bước giả định:** khi có mạng, Worker đọc bản ghi còn chờ và gửi API. Lần đầu nhận `HTTP 503`, sau backoff thử lại thì nhận `HTTP 200`. Repository cập nhật Room sau lần 200. Trong bài tập, token chỉ là **canary giả**, không có phiên đăng nhập thật.

### Nhiệm vụ

1. Liệt kê dữ liệu **tuyệt đối không được ghi nguyên văn** từ request/response của bài toán.
2. Viết ba giá trị enum `SafeOperation`, `SafeOutcome` và một metric `durationMs`; giải thích trường nào là dữ liệu từ app cố định, trường nào đo từ request lifecycle.
3. Với request `POST /v1/notes/sync`, cho biết `safeOperation(...)` phải trả giá trị gì. Nếu query chứa `search=PRIVATE_QUERY_CANARY`, telemetry có được lưu nó không?
4. Với lần API trả `503`, metric outcome là gì? Với lần trả `200`, outcome là gì?
5. Khi Worker nhận 503, hành vi retry/backoff nào phù hợp? Có được đánh dấu `pendingSync=false` không?
6. Khi server xác nhận 200 theo hợp đồng, Repository cập nhật Room ra sao để UI có thể hiển thị trạng thái chính xác?
7. Viết một test dùng MockWebServer đưa token/nội dung canary vào request và assert rằng sink không chứa chúng.
8. Nếu cần inspect body thật của giao dịch, đề xuất một cách dùng **fixture và server test** thay vì chụp dữ liệu thật từ người học.
9. Nêu ít nhất hai nơi **ngoài OkHttp** cần rà soát nguy cơ logging.
10. Giải thích vì sao chỉ tắt `HttpLoggingInterceptor` chưa chứng minh ứng dụng không còn rò dữ liệu qua crash/analytics/WorkManager.

### Gợi ý tự đối chiếu

- **Không ghi:** bearer token, cookie, raw URL/path/query, mã ghi chú nếu không cần, tiêu đề/nội dung, request/response body, error body, exception message và `inputData`/outbox raw.
- **Metric cho lần đầu:** `operation=NOTES_SYNC`, `outcome=HTTP_5XX`, `durationMs` đo theo định nghĩa interceptor; **không** có ID/title/body.
- **Metric cho lần sau:** `operation=NOTES_SYNC`, `outcome=HTTP_2XX`.
- **503:** coi là lỗi tạm thời theo policy bài tập; Worker retry với backoff. **Room vẫn giữ `pendingSync=true`** để không quên thay đổi cần gửi.
- **200:** sau khi Repository xác nhận đồng bộ, cập nhật trạng thái bản ghi/outbox trong Room; ViewModel/StateFlow và Compose quan sát kết quả, không dựa vào log.
- **Test:** `MockWebServer` trả 503/200, `RecordingSink` chỉ chứa enum và thời lượng. Canary phải không xuất hiện khi serialize **metric**, không bao giờ dùng secret thật.
- **Điều tra body:** dùng payload giả trong staging/mock server và tài khoản kiểm thử, giới hạn việc export capture.
- **Rà soát thêm:** repository logger, WorkManager, Crashlytics/SDK crash, analytics, CI logs, server/proxy.
- **Phân biệt trạng thái:** `pendingSync=false` chỉ nên được gán sau xác nhận thích hợp, không phải khi `Result.retry()` hoặc enqueue work.

### Bài mở rộng

Hãy thêm một endpoint `GET /v1/notes/{noteId}` với `noteId` là chuỗi nhạy cảm, có thể chứa dấu gạch chéo đã được URL encode. Điều chỉnh cách phân loại route để không log path, và viết test xác nhận `NOTE_DETAIL` được phát ra mà không xuất lộ ID. Nếu route không nhận dạng được, **chỉ phát `OTHER`**; không tự ghi URL để “đủ thông tin”.

Hãy thiết kế thêm một metric **tỉ lệ lỗi theo thao tác**. Phân tích vì sao chỉ số tổng hợp theo `NOTES_SYNC` vẫn có thể cần hạn chế retention và tránh liên kết với user ID, dù bản thân nó không chứa body.

## 20. Tài liệu tham khảo

- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/): application/network interceptors và thứ tự xử lý.
- [OkHttp — Events](https://square.github.io/okhttp/features/events/): `EventListener`, thời điểm kết nối và hoàn tất call.
- [OkHttp — Calls](https://square.github.io/okhttp/features/calls/): vòng đời call, response body và quản lý tài nguyên.
- [OkHttp — Logging Interceptor](https://github.com/square/okhttp/tree/master/okhttp-logging-interceptor): thư viện HTTP logger và giới hạn khi sử dụng.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/): test HTTP client với server giả.
- [Android Developers — Network Inspector](https://developer.android.com/studio/debug/network-profiler): quan sát traffic trong Android Studio ở môi trường được phép.
- [Android Developers — Network security configuration](https://developer.android.com/privacy-and-security/security-config): cấu hình bảo mật mạng và TLS trên Android.
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): phân chia trách nhiệm Repository và data source.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room làm nguồn sự thật cục bộ và đồng bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền, ràng buộc, retry.
- [Android Developers — Logcat](https://developer.android.com/studio/debug/logcat): cách Android Studio hiển thị log.
- [Android Developers — App security best practices](https://developer.android.com/privacy-and-security/security-best-practices): bảo vệ dữ liệu và cấu hình ứng dụng.

**Tổng kết:** Đọc trao đổi mạng **không đồng nghĩa lưu lại trao đổi mạng**. Với Retrofit/OkHttp, đừng log raw URL, headers, body, token, DTO hoặc nội dung ghi chú. Thiết kế telemetry **allowlist** bằng nhãn thao tác cố định, nhóm kết quả và thời lượng; dùng MockWebServer/canary để kiểm thử điều **không bao giờ được xuất hiện**. Repository/Room và WorkManager chịu trách nhiệm đồng bộ bền vững; ViewModel/StateFlow/Compose hiển thị trạng thái cho người học. Khi cần phân tích body chi tiết, chỉ dùng **dữ liệu tổng hợp trong môi trường kiểm thử được phép**, không lấy thông tin thật làm dữ liệu debug.


