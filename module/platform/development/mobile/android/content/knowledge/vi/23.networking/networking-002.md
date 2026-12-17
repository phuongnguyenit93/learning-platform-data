# Tách timeout, lỗi kết nối và lỗi phản hồi máy chủ

Trong ứng dụng Android dùng **Kotlin và Jetpack Compose**, người dùng mở danh sách ghi chú, nhấn đồng bộ, rồi thấy thông báo “Không tải được dữ liệu”. Cùng một dòng thông báo có thể che giấu nhiều tình huống rất khác nhau: thiết bị không phân giải được tên miền, đường truyền bị ngắt, máy chủ trả mã HTTP 503, hoặc một yêu cầu kéo dài quá thời gian cho phép.

Nếu tất cả đều bị xử lý thành “không có mạng”, ứng dụng có thể **retry sai**, khiến người dùng hiểu nhầm, ghi trùng dữ liệu hoặc che mất lỗi đăng nhập và lỗi dữ liệu cần sửa. Ngược lại, một chiến lược phân loại tốt giúp giao diện đưa ra thông báo hợp lý, cho phép thử lại khi có ích và giữ dữ liệu trong **Room** để tiếp tục làm việc ngoại tuyến.

Bài thuộc chương **Kết nối mạng** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình với **ViewModel/Flow**, lưu trữ bằng **Room**, đồng bộ khi mất mạng và xử lý tác vụ nền với **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.

Trọng tâm: **phân biệt timeout, lỗi kết nối/transport và phản hồi HTTP có mã lỗi; bảo toàn nguyên nhân để quyết định retry và trình bày cho người dùng đúng cách**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt một request **không nhận được phản hồi HTTP hợp lệ** với một request đã nhận HTTP **4xx/5xx**.
2. Giải thích timeout theo các giai đoạn **connect, write, read** và **toàn bộ call**, đồng thời phân biệt timeout ở tầng coroutine.
3. Nhận biết những exception Android/Java thường gặp: `SocketTimeoutException`, `UnknownHostException`, `ConnectException`, `SSLException`, `IOException`.
4. Sử dụng Retrofit `Response<T>` và phân biệt nó với API Retrofit trả trực tiếp `T` có thể ném `HttpException`.
5. Tạo kiểu kết quả riêng cho **Success / Timeout / Connectivity / TLS / HTTP failure / Invalid response** thay vì gom tất cả thành `null`.
6. Không nuốt `CancellationException` khi một coroutine bị hủy; xử lý deadline của ứng dụng có chủ đích.
7. Thiết kế retry dựa trên **nguyên nhân lỗi, phương thức HTTP, tính idempotent** và hướng dẫn của máy chủ.
8. Kết hợp **Room, ViewModel, StateFlow, WorkManager** để hiển thị dữ liệu cục bộ khi mạng không ổn định.
9. Viết test tái hiện timeout, DNS fail, HTTP 401/429/503, nội dung phản hồi sai và coroutine cancellation.
10. Ghi log/telemetry đủ chẩn đoán nhưng không làm lộ token hoặc nội dung ghi chú riêng tư.

## 2. Một request đi qua những giai đoạn nào?

Khi ứng dụng gọi API `GET /notes/42`, đường đi lý tưởng có thể gồm:

```mermaid
flowchart TD
    A["ViewModel yêu cầu làm mới ghi chú"] --> B["Repository / RemoteDataSource"]
    B --> C["Tìm địa chỉ DNS"]
    C --> D["Kết nối TCP / TLS"]
    D --> E["Gửi request HTTP"]
    E --> F["Chờ và đọc phản hồi"]
    F --> G{"Có phản hồi HTTP?"}
    G -- "Không" --> H["Timeout / IOException / TLS failure"]
    G -- "Có" --> I{"HTTP status?"}
    I -- "2xx" --> J["Kiểm tra body, chuyển DTO"]
    I -- "4xx/5xx" --> K["HTTP failure có mã cụ thể"]
    J --> L{"Dữ liệu hợp lệ?"}
    L -- "Có" --> M["Cập nhật repository / Room"]
    L -- "Không" --> N["Invalid response / parse error"]
```

Sơ đồ giản lược các tầng mạng: proxy, cache, interceptor hoặc redirect có thể làm luồng thực tế khác đi. Tuy nhiên, câu hỏi **“đã nhận HTTP response hay chưa?”** là ranh giới quan trọng đầu tiên.

### Ba nhóm chính

| Nhóm | Dấu hiệu | Ví dụ | Có HTTP status để xử lý không? |
| --- | --- | --- | --- |
| **Timeout** | Một hoạt động chờ quá hạn theo cấu hình | Không kết nối được trước `connectTimeout`; máy chủ giữ kết nối nhưng không gửi dữ liệu trước `readTimeout` | Thường **không**, nếu timeout xảy ra trước khi nhận response |
| **Lỗi kết nối / transport** | DNS, kết nối, mạng, TLS hoặc truyền dữ liệu thất bại | `UnknownHostException`, `ConnectException`, một số `IOException` | Thường **không** |
| **Lỗi phản hồi HTTP** | Server hoặc gateway **đã trả response** với status không thành công | HTTP 401, 422, 429, 503, 504 | **Có**: 401/422/429/503/504... |

**Điểm tinh tế:** HTTP **408 Request Timeout** và **504 Gateway Timeout** mang chữ *timeout* nhưng **là HTTP response có status**, không phải `SocketTimeoutException` trên thiết bị. Trong logic phân loại, chúng thuộc **nhóm HTTP failure**, sau đó chính sách retry mới xem xét ý nghĩa timeout của mã phản hồi.

### Không phải mọi lỗi đều nằm trọn trong ba nhóm

Nếu server trả HTTP 200 nhưng body sai schema, vấn đề là **parse/response validation**. Nếu coroutine bị hủy do người dùng rời màn hình, đó là **cancellation**, không phải mất mạng. Nếu TLS certificate không được tin cậy, đó là **TLS/security failure**: có thể xem như một nhánh transport nhưng **không nên retry mù quáng** như lỗi kết nối chập chờn.

Vì vậy, trong code nên giữ các nhánh phụ cần thiết thay vì ép tất cả vào một enum ba giá trị.

## 3. Timeout là gì?

**Timeout** xảy ra khi một giai đoạn hoặc toàn bộ request vượt quá thời gian chờ đã cấu hình. Nó trả lời câu hỏi **“đã chờ quá lâu ở đâu?”**, không trực tiếp trả lời **“máy chủ đã xử lý request hay chưa?”**.

Ví dụ: người dùng nhấn **Lưu** và request bị timeout sau khi toàn bộ body đã gửi. Máy chủ **có thể đã lưu ghi chú**, nhưng response về thiết bị bị mất. Nếu app lập tức gửi lại một POST không có khóa chống trùng, có thể sinh hai ghi chú.

### Các timeout thường gặp trong OkHttp

| Loại | Thường giới hạn bước nào? | Minh họa |
| --- | --- | --- |
| `connectTimeout` | Thời gian thiết lập kết nối TCP | Đích không hoàn thành kết nối trong thời gian quy định |
| `writeTimeout` | Thời gian chờ cho từng hoạt động ghi dữ liệu | Upload nội dung/ảnh bị nghẽn khi gửi |
| `readTimeout` | Thời gian chờ cho từng hoạt động đọc dữ liệu | Đã kết nối nhưng không đọc được dữ liệu tiếp trong khoảng chờ |
| `callTimeout` | Giới hạn tổng thời gian của **một call** (có thể gồm DNS, connect, ghi, đọc, redirect...) | Request kéo dài tổng cộng quá hạn |
| Deadline do coroutine đặt | Giới hạn logic của coroutine gọi API, thường bằng `withTimeout` | Màn hình chỉ muốn chờ tối đa một thời gian nhất định |

**Lưu ý quan trọng:** `readTimeout` và `writeTimeout` không nhất thiết là tổng thời gian toàn bộ download/upload; chúng liên quan các hoạt động I/O. Một response truyền nhỏ giọt có thể kéo dài dù từng lần đọc không vi phạm `readTimeout`. Muốn đặt giới hạn toàn call, xem `callTimeout` hoặc deadline ở tầng điều phối.

### Cấu hình OkHttp minh họa

```kotlin
import okhttp3.OkHttpClient
import java.util.concurrent.TimeUnit

val httpClient = OkHttpClient.Builder()
    .connectTimeout(10, TimeUnit.SECONDS)
    .readTimeout(20, TimeUnit.SECONDS)
    .writeTimeout(20, TimeUnit.SECONDS)
    .callTimeout(45, TimeUnit.SECONDS)
    .build()
```

Các con số **10/20/20/45 giây** ở đây là **ví dụ để minh họa**, không phải giá trị tối ưu cho mọi app. Hãy chọn dựa trên loại API, kích thước payload, điều kiện mạng thực tế và trải nghiệm người dùng. Một API lấy metadata thường cần chính sách khác upload file lớn.

Nếu dự án dùng nhiều `OkHttpClient` hoặc Retrofit service, cần xác định request thực đang sử dụng client nào. Thay timeout trên client **không dùng bởi service** sẽ không có tác dụng.

### `SocketTimeoutException` có ý nghĩa gì?

`java.net.SocketTimeoutException` là một ngoại lệ I/O liên quan đến hết thời gian chờ trong hoạt động socket. Với các request HTTP, đây là dấu hiệu rất thường gặp của timeout kết nối/đọc/ghi tùy thời điểm.

```kotlin
try {
    // Lời gọi mạng.
} catch (error: java.net.SocketTimeoutException) {
    // Phân loại timeout; ghi nhận pha nếu có thông tin đáng tin.
}
```

**Không khẳng định** chỉ từ class exception rằng đó luôn là “máy chủ phản hồi chậm”. Sự cố mạng, DNS, proxy, mất gói hoặc máy chủ xử lý chậm đều có thể góp phần làm call vượt hạn. Thông điệp của exception không nên là nguồn duy nhất để kết luận chính xác pha nào đã timeout.

### `InterruptedIOException` và call timeout

`SocketTimeoutException` là một nhánh của `InterruptedIOException`. Một số tình huống timeout ở toàn bộ call của OkHttp có thể biểu hiện dưới dạng `InterruptedIOException` thay vì đúng `SocketTimeoutException`, tùy phiên bản/đường đi.

Khi muốn phân loại chi tiết:

- Bắt `SocketTimeoutException` trước vì đây là tín hiệu timeout rõ.
- Có thể xử lý `InterruptedIOException` như **timeout/interrupted I/O** trong ngữ cảnh client đã cấu hình call timeout, nhưng **không suy luận mọi InterruptedIOException đều do máy chủ chậm**.
- Phải xử lý **coroutine cancellation** riêng, không biến một hành động hủy hợp lệ thành thông báo timeout.

## 4. Timeout ở coroutine không phải lúc nào cũng là timeout socket

Kotlin coroutines có `withTimeout` và `withTimeoutOrNull`. Khi giới hạn thời gian hết, coroutine con bị hủy theo cơ chế coroutines.

```kotlin
import kotlinx.coroutines.withTimeoutOrNull

suspend fun fetchWithUiDeadline(
    remote: RemoteNotesDataSource,
    noteId: Long
): FetchNoteResult {
    val result = withTimeoutOrNull(12_000L) {
        remote.fetchNote(noteId)
    }
    return result ?: FetchNoteResult.AppDeadline
}
```

Ở đây:

- `withTimeoutOrNull(12_000L)` hủy khối khi nó vượt deadline và trả `null` cho timeout do chính khối đó.
- `fetchNote` được thiết kế trả kết quả **không-null**, vì vậy `null` đại diện tình huống deadline của UI.
- Nếu coroutine **cha bị hủy từ bên ngoài** (ví dụ request tìm kiếm cũ bị thay thế), cancellation đó vẫn phải được tôn trọng, không biến thành sự cố mạng giả.
- Deadline của UI có thể **ngắn hơn** `callTimeout` của HTTP client. Khi đó, chính sách tại lớp gọi quyết định thời gian chờ tổng thể.

`withTimeout` thường ném `TimeoutCancellationException`, là một dạng `CancellationException`. Không viết `catch (CancellationException) { showNetworkError() }` và biến mọi tác vụ hủy thành thông báo “Không có mạng”.

**Nguyên tắc:** timeout do chính bạn đặt có thể được diễn đạt thành một kết quả timeout ở ranh giới gọi phù hợp; cancellation do lifecycle, `flatMapLatest` hoặc thao tác người dùng là tín hiệu **dừng công việc**, thường cần truyền tiếp.

## 5. Lỗi kết nối/transport là gì?

Lỗi kết nối xuất hiện khi request không thể tiếp tục qua các tầng mạng hoặc kết nối bảo mật. Một số ngoại lệ hay gặp:

| Exception | Tình huống thường gặp | Điều không được kết luận vội |
| --- | --- | --- |
| `UnknownHostException` | Không phân giải được tên host, DNS không có kết quả hoặc không truy cập được DNS | **Không chứng minh** người dùng đã bật chế độ máy bay; domain cũng có thể sai |
| `ConnectException` | Bị từ chối kết nối hoặc không thể thiết lập kết nối ở một số đường đi | Không khẳng định server ứng dụng đã crash; port/firewall/proxy có thể liên quan |
| `NoRouteToHostException` | Không có đường mạng phù hợp đến host | Không khẳng định mọi kết nối Internet khác đều hỏng |
| `SSLHandshakeException` | Bắt tay TLS thất bại (certificate, giao thức, trust...) | Không nên tự retry liên tục như mất sóng tạm thời |
| `SSLException` | Vấn đề bảo mật/truyền dữ liệu TLS rộng hơn | Không nên tắt kiểm tra certificate để “sửa mạng” |
| `IOException` | Nhóm rộng cho lỗi I/O/transport | Không thể suy chính xác loại lỗi chỉ vì có IOException |

**TLS là vấn đề cần tách trong quyết định retry.** Nếu chứng chỉ hết hạn, sai tên miền hoặc không được tin cậy, việc thay đổi `retryCount` không sửa nguyên nhân; phải chẩn đoán cấu hình server/client. Tuyệt đối không khắc phục bằng `HostnameVerifier { _, _ -> true }` hoặc `TrustManager` tin mọi chứng chỉ trong bản phát hành.

### Vì sao trạng thái “đã kết nối Wi-Fi” chưa chắc gọi API được?

Một thiết bị có thể:

- Kết nối Wi-Fi nhưng mạng có **captive portal** yêu cầu đăng nhập.
- Có kết nối mạng cục bộ mà không đi ra Internet.
- Phân giải DNS được nhưng server từ chối kết nối.
- Kết nối đến server được nhưng proxy trả lỗi.
- Dùng VPN/Firewall khiến chỉ một số host không truy cập được.

Vì vậy, việc đọc `ConnectivityManager`/`NetworkCapabilities` giúp cung cấp **tín hiệu**, không đảm bảo request đến API của ứng dụng sẽ thành công. Phần lớn trường hợp, hãy thực hiện request theo chính sách nghiệp vụ và xử lý kết quả thực nhận; không chặn tuyệt đối chỉ vì một lần kiểm tra trạng thái mạng trả kết quả cũ.

## 6. Đã có HTTP response thì phải đọc status

Khi Retrofit/OkHttp nhận được phản hồi HTTP với mã status, luồng mạng có thể đã diễn ra thành công về mặt transport dù kết quả nghiệp vụ không thành công.

Nhóm mã thường gặp:

| Status | Ý nghĩa thường gặp | Phản ứng của ứng dụng ghi chú |
| --- | --- | --- |
| `200 OK` | Request thành công, có thể có body | Parse DTO, kiểm tra hợp đồng và cập nhật Room |
| `201 Created` | Tạo tài nguyên thành công | Đọc ID/định danh từ response theo hợp đồng |
| `204 No Content` | Thành công nhưng **không có body** | Không coi body null là lỗi nếu API quy định 204 hợp lệ |
| `400 Bad Request` | Request không hợp lệ | Kiểm tra dữ liệu gửi, không retry y nguyên vô hạn |
| `401 Unauthorized` | Thiếu/không hợp lệ thông tin xác thực | Xử lý phiên đăng nhập/refresh token theo thiết kế |
| `403 Forbidden` | Không có quyền truy cập | Không mặc định retry sẽ đổi được quyền |
| `404 Not Found` | Tài nguyên không tồn tại ở endpoint đó | Hiển thị phù hợp, kiểm tra ID và tính nhất quán dữ liệu |
| `408 Request Timeout` | Server đã trả status timeout của request | **HTTP failure**, sau đó xem điều kiện retry |
| `409 Conflict` | Xung đột trạng thái/phiên bản | Cần conflict resolution; không ghi đè mù |
| `422 Unprocessable Content` | Dữ liệu đúng cú pháp nhưng không đạt quy tắc validation | Trả lỗi phù hợp tới các trường nhập |
| `429 Too Many Requests` | Rate limit | Giảm tần suất, xem header `Retry-After` nếu có |
| `500 Internal Server Error` | Lỗi phía server | Có thể retry có giới hạn nếu an toàn |
| `502 Bad Gateway` | Proxy/gateway nhận phản hồi lỗi từ upstream | Có thể là tạm thời |
| `503 Service Unavailable` | Dịch vụ tạm không khả dụng hoặc quá tải | Backoff, xem `Retry-After` |
| `504 Gateway Timeout` | Gateway không nhận phản hồi upstream đúng hạn | **HTTP failure**, không nhầm `SocketTimeoutException` |

**4xx không đồng nghĩa máy chủ hỏng.** Đó thường là lỗi liên quan request, quyền truy cập, dữ liệu hoặc rate limit. **5xx** thường báo vấn đề ở server/gateway. Tất cả vẫn thuộc nhóm **phản hồi HTTP** vì client đã nhận status.

### Không chỉ dựa vào số đầu 4/5

`401` cần xử lý xác thực; `422` cần chỉ lỗi trường; `409` cần giải quyết xung đột; `429` cần chờ có kiểm soát. Gom tất cả thành `HttpError("Thử lại")` có thể làm ứng dụng liên tục gửi request không hợp lệ hoặc vô tình làm trầm trọng tình trạng quá tải.

Các mã trên chỉ là ngữ nghĩa HTTP cơ bản. Hợp đồng API cụ thể có thể quy định error code nghiệp vụ trong JSON, cần xử lý theo tài liệu API đang tích hợp.

## 7. Retrofit: `Response<T>` khác với trả trực tiếp `T`

Đây là một điểm rất dễ nhầm khi bắt exception.

### Cách A — API trả `Response<T>`

```kotlin
import retrofit2.Response
import retrofit2.http.GET
import retrofit2.http.Path

data class NoteDto(
    val id: Long,
    val title: String,
    val body: String
)

interface NotesApi {
    @GET("notes/{id}")
    suspend fun getNote(
        @Path("id") id: Long
    ): Response<NoteDto>
}
```

Với signature này, trong cách dùng Retrofit thông thường, response HTTP **4xx/5xx** được trả về trong đối tượng `Response`; bạn cần gọi `response.isSuccessful` hoặc kiểm tra `response.code()`.

```kotlin
val response = api.getNote(42)

if (response.isSuccessful) {
    val dto = response.body()
    // Xử lý thành công theo hợp đồng endpoint.
} else {
    val status = response.code()
    // Đây là HTTP failure; không phải mặc định IOException.
}
```

### Cách B — API trả trực tiếp `T`

```kotlin
interface NotesBodyApi {
    @GET("notes/{id}")
    suspend fun getNote(
        @Path("id") id: Long
    ): NoteDto
}
```

Với kiểu API này, Retrofit thường ném `retrofit2.HttpException` khi response HTTP không thành công; bắt nó để lấy status:

```kotlin
import retrofit2.HttpException

try {
    val note = bodyApi.getNote(42)
    // Thành công, đã chuyển thành NoteDto.
} catch (error: HttpException) {
    val status = error.code()
    // 4xx hoặc 5xx: server đã trả response.
}
```

**Không áp dụng cùng một giả định cho cả hai kiểu khai báo.** `Response<NoteDto>` và `NoteDto` dẫn đến hai cách xử lý HTTP status khác nhau; ngoài ra network `IOException` và lỗi converter vẫn có thể xuất hiện ở cả hai.

### Thành công HTTP nhưng body không hợp lệ

`200` không tự bảo đảm nội dung JSON đúng schema. Có thể gặp:

- Body rỗng trong khi endpoint yêu cầu một `NoteDto`.
- JSON sai cấu trúc hoặc field thiếu/sai kiểu.
- Giá trị nghiệp vụ không hợp lệ, ví dụ ID âm khi domain không cho phép.
- Client/server dùng phiên bản schema không tương thích.

Đây thường là lỗi **protocol/parse/contract**, không được diễn đạt thành “Không có mạng”. Nếu dùng Retrofit converter, lỗi parse có thể được ném trong quá trình chuyển response thành DTO; loại exception cụ thể phụ thuộc thư viện converter (Gson, Moshi, kotlinx.serialization...) và cách cấu hình.

## 8. Tạo kiểu kết quả tách các nhóm lỗi

Một data source dễ kiểm thử nên trả về kiểu có các trường hợp rõ ràng thay vì `null` hoặc một chuỗi lỗi.

Ví dụ:

```kotlin
import java.io.IOException
import javax.net.ssl.SSLException

sealed interface FetchNoteResult {
    data class Success(
        val note: NoteDto
    ) : FetchNoteResult

    data class Timeout(
        val cause: IOException
    ) : FetchNoteResult

    data class Connectivity(
        val cause: IOException
    ) : FetchNoteResult

    data class TlsFailure(
        val cause: SSLException
    ) : FetchNoteResult

    data class HttpFailure(
        val statusCode: Int,
        val retryAfter: String?
    ) : FetchNoteResult

    data object MissingBody : FetchNoteResult
    data object AppDeadline : FetchNoteResult
}
```

Kiểu này có ưu điểm:

- **`Timeout`** tách khỏi **`Connectivity`** để UI/telemetry biết đã chờ quá lâu hay kết nối thất bại.
- **`TlsFailure`** vẫn là vấn đề transport, nhưng được tách vì chính sách bảo mật/retry khác.
- **`HttpFailure`** giữ **mã status** và tùy chọn `Retry-After`, giúp tầng quyết định hành vi không phải parse chuỗi thông báo.
- **`MissingBody`** thể hiện lỗi hợp đồng với endpoint đang đòi nội dung ghi chú.
- **`AppDeadline`** là timeout do chính sách của lời gọi (ví dụ `withTimeoutOrNull`), không phải socket exception.
- **`Success`** chỉ xuất hiện khi có dữ liệu tương ứng hợp đồng.

`data object` yêu cầu phiên bản Kotlin hỗ trợ cú pháp này. Trong dự án Kotlin cũ, có thể dùng `object MissingBody : FetchNoteResult` và `object AppDeadline : FetchNoteResult`.

### Có nên lưu exception vào Room hoặc UI state?

Không. `Throwable/IOException` nên được dùng cho **chẩn đoán nội bộ** hoặc ghi log bảo mật phù hợp, không phải dữ liệu nghiệp vụ bền vững. Tầng trình bày nên chuyển kết quả thành **mã lỗi hoặc trạng thái hiển thị**, không đưa `error.message` thẳng lên màn hình vì có thể chứa host, URL, dữ liệu kỹ thuật hoặc chi tiết không dành cho người dùng.

## 9. RemoteDataSource dùng Retrofit và phân loại có chủ đích

Ví dụ dưới đây nhận một `NotesApi` như ở mục 7 và trả `FetchNoteResult` ở mục 8.

```kotlin
import java.io.IOException
import java.io.InterruptedIOException
import java.net.ConnectException
import java.net.NoRouteToHostException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLException
import kotlinx.coroutines.CancellationException

class RemoteNotesDataSource(
    private val api: NotesApi
) {
    suspend fun fetchNote(noteId: Long): FetchNoteResult {
        return try {
            val response = api.getNote(noteId)

            if (!response.isSuccessful) {
                FetchNoteResult.HttpFailure(
                    statusCode = response.code(),
                    retryAfter = response.headers()["Retry-After"]
                )
            } else {
                val body = response.body()
                if (body == null) {
                    FetchNoteResult.MissingBody
                } else {
                    FetchNoteResult.Success(body)
                }
            }
        } catch (error: CancellationException) {
            // Lifecycle, flatMapLatest, người dùng hủy...
            throw error
        } catch (error: SocketTimeoutException) {
            FetchNoteResult.Timeout(error)
        } catch (error: InterruptedIOException) {
            // Có thể bao gồm timeout toàn call của OkHttp;
            // cần ghi nhận loại interrupted I/O khi chẩn đoán.
            FetchNoteResult.Timeout(error)
        } catch (error: SSLException) {
            FetchNoteResult.TlsFailure(error)
        } catch (error: UnknownHostException) {
            FetchNoteResult.Connectivity(error)
        } catch (error: ConnectException) {
            FetchNoteResult.Connectivity(error)
        } catch (error: NoRouteToHostException) {
            FetchNoteResult.Connectivity(error)
        } catch (error: IOException) {
            // I/O khác: đứt kết nối, stream thất bại...
            FetchNoteResult.Connectivity(error)
        }
    }
}
```

### Tại sao thứ tự `catch` quan trọng?

`SocketTimeoutException` là con của `InterruptedIOException`, và cả hai thuộc `IOException`. Tương tự, `UnknownHostException` và `SSLException` là những trường hợp cụ thể của `IOException`.

Nếu bắt `IOException` trước, những nhánh cụ thể phía dưới sẽ không còn cơ hội phân loại đúng. Với code ở trên:

1. **Cancellation** được truyền tiếp, không tạo kết quả mạng giả.
2. **Socket timeout** và interrupted I/O được tách.
3. **TLS** được tách vì cần chính sách bảo mật phù hợp.
4. **DNS/connect/no-route** được nhận diện.
5. **IOException còn lại** được gom vào sự cố transport chung.

**Giới hạn của mẫu:** Một số exception converter có thể thuộc `IOException` tùy thư viện, và một số lỗi timeout không cho biết chắc chắn pha đã hết hạn. Với hệ thống yêu cầu telemetry chính xác, cần bổ sung quan sát request/response và sự kiện từ HTTP client, không đoán giai đoạn chỉ bằng tên class.

### Vì sao không dùng `catch (Exception) { Connectivity(...) }`?

`Exception` có thể bao gồm lỗi logic, lỗi converter hoặc những sai sót lập trình không liên quan đường truyền. Bắt hết rồi gắn nhãn “mất kết nối” sẽ che lỗi thực, khiến app retry vô ích và khó chẩn đoán.

Ở mẫu này, lỗi không được phân loại sẽ nổi lên cho **tầng xử lý phù hợp**. Nếu converter đang dùng có exception parse xác định, hãy thêm **nhánh parse riêng** theo converter thực tế, rồi ánh xạ thành một kiểu như `InvalidPayload`, không gọi nó là mất mạng.

### Có cần đọc `errorBody`?

Chỉ khi API có **error schema** rõ và thật sự cần thông tin nghiệp vụ (ví dụ lỗi validation trường). `response.errorBody()?.string()` tiêu thụ response body dạng luồng và không nên đọc lặp lại. Cần giới hạn kích thước xử lý, parse theo schema và **không log nguyên nội dung riêng tư**. Với mục tiêu phân loại ba nhóm, **status code đã là thông tin đủ để tách HTTP failure khỏi IOException**.

## 10. HTTP success không luôn có body

Cần căn cứ vào **hợp đồng cụ thể của endpoint**:

| Endpoint ví dụ | Phản hồi thành công | Xử lý |
| --- | --- | --- |
| `GET /notes/42` | `200` với `NoteDto` | Body bắt buộc theo giả định của bài |
| `PUT /notes/42` | `200` với bản ghi cập nhật | Đọc body nếu hợp đồng quy định |
| `DELETE /notes/42` | `204 No Content` | Thành công mà **không cần body** |
| `POST /notes` | `201 Created` với ID hoặc location | Xác nhận định danh theo hợp đồng |

Nếu sao chép `MissingBody` của hàm `fetchNote` sang mọi API, bạn có thể biến `204` hợp lệ thành lỗi. Nên định nghĩa `RemoteResult` theo **hành vi của từng endpoint**, không chỉ sao chép máy móc một hàm phân loại.

Ví dụ:

```kotlin
interface NotesDeleteApi {
    @retrofit2.http.DELETE("notes/{id}")
    suspend fun deleteNote(
        @retrofit2.http.Path("id") id: Long
    ): retrofit2.Response<Unit>
}
```

Ở endpoint giả định này, **204** có thể được xem là thành công. Tuy nhiên, việc xóa trên mạng có thực sự là cách xử lý đúng cho ứng dụng offline-first hay không còn phụ thuộc chính sách lưu/xóa cục bộ và đồng bộ của sản phẩm.

## 11. Chuyển kết quả mạng thành quyết định của Repository

`RemoteNotesDataSource` biết chuyện gì xảy ra ở **HTTP/transport**. Nhưng ViewModel cần biết **ứng dụng nên làm gì**:

- Nếu có bản ghi cục bộ trong Room, tiếp tục hiển thị nó.
- Nếu refresh thành công, cập nhật Room bằng dữ liệu hợp lệ.
- Nếu timeout, giữ dữ liệu cũ và cho phép thử lại khi thích hợp.
- Nếu HTTP 401, yêu cầu đăng nhập lại hoặc làm mới phiên.
- Nếu HTTP 409 khi đẩy cập nhật, thực hiện giải quyết xung đột.
- Nếu lỗi validation, cung cấp thông tin để sửa đầu vào.
- Nếu lỗi TLS, không bỏ qua kiểm tra bảo mật.

Tách tầng giúp **UI không cần hiểu loại Java exception**.

### Một kiểu trạng thái ứng dụng

```kotlin
enum class SyncProblem {
    TIMEOUT,
    CONNECTIVITY,
    TLS,
    AUTH_REQUIRED,
    FORBIDDEN,
    NOT_FOUND,
    CONFLICT,
    VALIDATION,
    RATE_LIMIT,
    SERVER_UNAVAILABLE,
    INVALID_RESPONSE,
    OTHER_HTTP
}

data class NoteUiState(
    val note: NoteDto? = null,
    val isRefreshing: Boolean = false,
    val problem: SyncProblem? = null
)
```

Đây là một mô hình UI state **minh họa**. Trong ứng dụng thật, `NoteDto` là model của tầng mạng; có thể chuyển thành `Note` của domain và `NoteEntity` của Room trước khi đưa lên UI. Không bắt buộc dùng DTO trong ViewModel.

### Ánh xạ không làm mất nguyên nhân

```kotlin
fun FetchNoteResult.toSyncProblem(): SyncProblem? =
    when (this) {
        is FetchNoteResult.Success -> null

        is FetchNoteResult.Timeout,
        FetchNoteResult.AppDeadline ->
            SyncProblem.TIMEOUT

        is FetchNoteResult.Connectivity ->
            SyncProblem.CONNECTIVITY

        is FetchNoteResult.TlsFailure ->
            SyncProblem.TLS

        is FetchNoteResult.MissingBody ->
            SyncProblem.INVALID_RESPONSE

        is FetchNoteResult.HttpFailure ->
            when (statusCode) {
                401 -> SyncProblem.AUTH_REQUIRED
                403 -> SyncProblem.FORBIDDEN
                404 -> SyncProblem.NOT_FOUND
                409 -> SyncProblem.CONFLICT
                400, 422 -> SyncProblem.VALIDATION
                429 -> SyncProblem.RATE_LIMIT
                500, 502, 503, 504 ->
                    SyncProblem.SERVER_UNAVAILABLE
                else -> SyncProblem.OTHER_HTTP
            }
    }
```

Để đoạn trên biên dịch trong dự án thật, các kiểu `FetchNoteResult` và `SyncProblem` phải tồn tại cùng module/package hoặc import đúng. Nếu app dùng quy ước error code riêng trong JSON, repository cần xem cả **HTTP status + API error code** thay vì chỉ status.

**Không suy rằng mọi HTTP 404 đều nên xóa bản ghi cục bộ.** API có thể đang eventual consistency, có dữ liệu trong cache hoặc request đi nhầm endpoint. Quyết định xóa dữ liệu Room là nghiệp vụ riêng và cần chính sách nhất quán.

## 12. Compose hiển thị lỗi có thể hành động, không đổ thẳng exception

Với `ViewModel` xuất `StateFlow<NoteUiState>`, màn hình Compose có thể đọc:

```kotlin
@Composable
fun NoteRoute(
    viewModel: NoteViewModel,
    onLoginRequired: () -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NoteScreen(
        state = state,
        onRetry = viewModel::refresh,
        onLoginRequired = onLoginRequired
    )
}
```

`NoteViewModel` trong đoạn trên là ViewModel của màn hình do dự án cung cấp, có thuộc tính `uiState` và hàm `refresh()`. Không phải lớp tự động có sẵn trong AndroidX.

### Mẫu nội dung thông báo

| Tình huống | Thông báo có ích | Hành động phù hợp |
| --- | --- | --- |
| Timeout | “Yêu cầu mất quá lâu. Nội dung đã lưu trên thiết bị vẫn an toàn.” | Thử lại hoặc dùng bản cục bộ |
| Không kết nối/DNS | “Không thể kết nối đến dịch vụ. Kiểm tra mạng rồi thử lại.” | Thử lại khi điều kiện thay đổi |
| HTTP 401 | “Phiên đăng nhập cần được xác nhận lại.” | Đăng nhập/làm mới phiên |
| HTTP 403 | “Bạn không có quyền xem ghi chú này.” | Quay lại hoặc yêu cầu quyền |
| HTTP 409 | “Ghi chú đã thay đổi ở nơi khác.” | Xem khác biệt/giải quyết xung đột |
| HTTP 422 | “Một số dữ liệu chưa hợp lệ.” | Sửa trường được chỉ ra |
| HTTP 429 | “Bạn đang thực hiện quá nhiều yêu cầu.” | Chờ có kiểm soát, tránh nhấn liên tục |
| HTTP 503 | “Dịch vụ đang tạm thời không khả dụng.” | Thử lại sau |
| TLS failure | “Không thể thiết lập kết nối bảo mật.” | Không bỏ qua TLS; kiểm tra hệ thống hoặc báo hỗ trợ |
| Body sai schema | “Ứng dụng chưa xử lý được dữ liệu trả về.” | Báo sự cố; tránh retry vô hạn |

### Resource string thay vì hard-code trong ViewModel

Trong app phát hành đa ngôn ngữ, nên ánh xạ `SyncProblem` đến `R.string.*` tại lớp UI:

```kotlin
@Composable
fun NetworkProblemText(problem: SyncProblem?) {
    val message = when (problem) {
        null -> return

        SyncProblem.TIMEOUT -> R.string.error_timeout
        SyncProblem.CONNECTIVITY -> R.string.error_connection
        SyncProblem.TLS -> R.string.error_secure_connection
        SyncProblem.AUTH_REQUIRED -> R.string.error_login_required
        SyncProblem.RATE_LIMIT -> R.string.error_rate_limit
        SyncProblem.SERVER_UNAVAILABLE -> R.string.error_server
        else -> R.string.error_generic
    }

    Text(stringResource(message))
}
```

Các khóa `R.string.error_*` là **tài nguyên dự án phải tự khai báo**, không phải resource có sẵn của Material 3. Tách mã lỗi khỏi lời văn giúp UI đổi ngôn ngữ mà không làm sai chính sách retry hoặc dữ liệu Room.

### Đừng cho mọi lỗi cùng một nút “Thử lại”

Với HTTP 401, người dùng có thể cần đăng nhập; HTTP 422 cần sửa dữ liệu; TLS failure cần giải quyết cấu hình tin cậy. Một nút Retry lặp đi lặp lại chỉ có ích khi **điều kiện thất bại có khả năng thay đổi** và thao tác retry an toàn.

## 13. Retry không phải là “hễ lỗi thì gọi lại”

Một request bị thất bại có thể do sự cố tạm thời hoặc do nguyên nhân **không thể tự hết**. Retry sai có thể:

- Làm server đang quá tải nhận thêm request.
- Tiêu thụ pin và dữ liệu di động.
- Gửi cùng một hành động tạo ghi chú nhiều lần.
- Ghi đè phiên bản ghi chú của thiết bị khác.
- Che lỗi validation bằng spinner vô hạn.

### Ma trận retry sơ bộ

| Kết quả | Có thể retry tự động? | Điều kiện cần cân nhắc |
| --- | --- | --- |
| Timeout đọc dữ liệu `GET` | Thường có, có giới hạn | GET an toàn; backoff và hủy request cũ |
| Lỗi DNS/đứt kết nối tạm | Có thể | Kết nối thực sự phục hồi, số lần giới hạn |
| Lỗi TLS/chứng chỉ | Thông thường **không** | Không bỏ qua kiểm tra bảo mật |
| HTTP 401 | Không retry nguyên request vô hạn | Có thể refresh token **một lần** theo chính sách rồi thử lại |
| HTTP 403 | Thông thường không | Quyền hạn không tự thay đổi |
| HTTP 404 | Tùy hợp đồng | Không mặc định retry ngay hoặc xóa cục bộ |
| HTTP 408 | Có thể | Đây là status HTTP; kiểm tra an toàn/idempotency |
| HTTP 409 | Không retry mù | Đọc và giải quyết xung đột |
| HTTP 422 | Không trước khi sửa dữ liệu | Cho người dùng biết trường sai |
| HTTP 429 | Có, theo giới hạn server | Tôn trọng `Retry-After`, giảm tần suất |
| HTTP 500/502/503/504 | Có thể, có giới hạn | Backoff; chỉ lặp thao tác an toàn |
| Body sai schema | Thường không | Cần sửa server/client, trừ khi có bằng chứng lỗi tạm |
| Coroutine bị hủy | **Không tự retry** | Hành động cũ có thể không còn cần thiết |

**Đây là chính sách khởi điểm, không phải quy tắc HTTP tuyệt đối.** Hợp đồng API, yêu cầu nghiệp vụ, tính quan trọng của dữ liệu và trạng thái đồng bộ quyết định hành vi thật.

### Idempotency quan trọng hơn cảm giác “request chưa thành công”

`GET` thường được thiết kế **safe** và idempotent; gửi lại không nên làm thay đổi nghiệp vụ. `PUT` và `DELETE` có tính idempotent theo ngữ nghĩa HTTP khi thiết kế endpoint đúng. `POST` thường **không tự có idempotency**.

Ví dụ tạo ghi chú:

```http
POST /notes
Idempotency-Key: note-create-8e9c...
Content-Type: application/json

{"title":"Mua sữa","body":"Hai hộp"}
```

`Idempotency-Key` là **minh họa một cơ chế nếu server hỗ trợ**. Giá trị khóa phải ổn định cho cùng một thao tác logic, và server phải thực sự lưu/so khớp khóa để tránh tạo bản ghi trùng. Client tự gửi header này **không tạo bảo đảm** nếu server không triển khai.

**Tình huống khó:** timeout khi POST **không chứng minh server chưa tạo ghi chú**. Nếu không có idempotency hoặc khả năng truy vấn kết quả theo ID client, cần thiết kế reconcile thay vì lập tức tạo lần hai.

## 14. Backoff, jitter và `Retry-After`

Gửi lại ngay lập tức sau mỗi lỗi có thể tạo “retry storm”. Chính sách phổ biến là **exponential backoff** với giới hạn và **jitter** để nhiều thiết bị không cùng retry đúng một thời điểm.

```text
Lần thử       Ví dụ độ trễ trước lần tiếp
1             1 giây
2             2 giây
3             4 giây
4             8 giây
...           Không vượt trần cấu hình

Jitter: thêm biến thiên ngẫu nhiên hợp lý
để giảm nguy cơ nhiều thiết bị retry đồng thời.
```

Các số trên là ví dụ minh họa, không phải lịch cố định phải áp dụng cho mọi API.

### Header `Retry-After`

HTTP `429` và một số response khác có thể cung cấp `Retry-After`. Header này có thể là:

- **Số giây** cần đợi, ví dụ `Retry-After: 120`.
- **Một ngày giờ HTTP-date**, không phải chỉ luôn là số nguyên.

Ứng dụng cần parse theo định dạng hợp đồng HTTP và áp giới hạn hợp lý, không đơn thuần gọi `toLong()` rồi coi mọi giá trị khác là 0. Nếu server cấp thời điểm hoặc chính sách rate limit nghiêm ngặt, cần tôn trọng nó; **WorkManager backoff** là cơ chế lên lịch gần đúng theo điều kiện hệ thống, không đảm bảo chạy tại một thời điểm chính xác đến mili giây.

### Bao nhiêu lần là đủ?

Không có con số cố định cho mọi endpoint. Với request tương tác UI, thường cần giới hạn số lần và cho người dùng quyền chọn **Thử lại**. Với đồng bộ nền, có thể để WorkManager retry với backoff nhưng phải có:

- Chính sách phân loại lỗi và điều kiện dừng/đánh dấu cần xử lý.
- Khóa ổn định để không gửi trùng dữ liệu.
- Cách thông báo công việc chờ lâu hoặc thất bại.
- Bản ghi/outbox bền vững để dữ liệu không mất khi worker dừng.

## 15. Offline-first: Room mới là nguồn dữ liệu hiển thị ổn định

Một ứng dụng ghi chú có thể hoạt động được khi mất mạng:

1. Người dùng tạo/sửa ghi chú trong UI.
2. Repository ghi thay đổi vào Room.
3. Giao diện quan sát Room qua `Flow`/`StateFlow` và hiển thị ngay bản cục bộ.
4. Outbox hoặc trạng thái đồng bộ ghi nhận thay đổi cần gửi.
5. WorkManager thử đồng bộ khi điều kiện phù hợp.
6. Nếu timeout/lỗi kết nối/HTTP 5xx, trạng thái đồng bộ có thể vẫn chờ và tiếp tục retry theo chính sách.
7. Khi server xác nhận, repository cập nhật trạng thái trong Room.

```mermaid
flowchart TD
    A["Compose: nhập ghi chú"] --> B["ViewModel"]
    B --> C["Repository ghi Room + outbox"]
    C --> D["Room Flow: hiển thị bản cục bộ"]
    C --> E["WorkManager"]
    E --> F["Remote API"]
    F -- "Success" --> G["Đánh dấu SYNCED trong Room"]
    F -- "Timeout / Connectivity" --> H["Giữ PENDING + retry có backoff"]
    F -- "HTTP 401/409/422" --> I["Giữ dữ liệu; xử lý auth/conflict/validation"]
    F -- "HTTP 429/503" --> J["Backoff / Retry-After có kiểm soát"]
    H --> E
    J --> E
    G --> D
    I --> D
```

**Lưu thành công vào Room không đồng nghĩa đã đồng bộ lên server.** Đây là hai sự kiện cần trình bày khác nhau:

- **Đã lưu trên thiết bị**: dữ liệu cục bộ bền vững theo hợp đồng lưu.
- **Chờ đồng bộ**: chưa có xác nhận từ máy chủ.
- **Đã đồng bộ**: server chấp nhận thao tác tương ứng.
- **Cần xử lý**: xác thực, xung đột hoặc validation khiến retry tự động không đủ.

Lỗi mạng không được làm mất nội dung ghi chú mà người dùng đã nhập. Nếu repository lưu cục bộ và outbox, cân nhắc **transaction** để tránh trạng thái đã lưu note nhưng quên ghi công việc cần đồng bộ.

## 16. WorkManager: chỉ retry những lỗi có khả năng hồi phục

WorkManager phù hợp cho công việc cần được lên lịch và quản lý theo chính sách Android, đặc biệt đồng bộ ghi chú ngoại tuyến. Tuy nhiên, `Result.retry()` **không hiểu HTTP**; chính bạn phải đưa ra quyết định.

### Kết quả đồng bộ ở tầng nghiệp vụ

```kotlin
sealed interface SyncAttempt {
    data object Done : SyncAttempt
    data object Timeout : SyncAttempt
    data object Connectivity : SyncAttempt
    data object TlsFailure : SyncAttempt
    data object InvalidPayload : SyncAttempt

    data class HttpFailure(
        val statusCode: Int
    ) : SyncAttempt
}

interface SyncNotesRepository {
    suspend fun pushPendingNotes(): SyncAttempt
}
```

`SyncAttempt` là bản rút gọn từ các phân loại mạng, dành riêng cho quyết định xử lý một đợt đồng bộ. `pushPendingNotes()` phải tự giải quyết mapping DTO, outbox, cập nhật Room và tính idempotent theo nghiệp vụ thực.

### Worker áp dụng chính sách retry

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class SyncNotesWorker(
    appContext: Context,
    params: WorkerParameters,
    private val repository: SyncNotesRepository
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val outcome = repository.pushPendingNotes()

        val transient = when (outcome) {
            SyncAttempt.Done -> return Result.success()

            SyncAttempt.Timeout,
            SyncAttempt.Connectivity -> true

            is SyncAttempt.HttpFailure ->
                outcome.statusCode in setOf(
                    408, 429, 500, 502, 503, 504
                )

            SyncAttempt.TlsFailure,
            SyncAttempt.InvalidPayload -> false
        }

        // runAttemptCount khởi đầu từ 0.
        // Đây là giới hạn ví dụ cho một work request.
        return if (transient && runAttemptCount < 5) {
            Result.retry()
        } else {
            Result.failure()
        }
    }
}
```

**Quan trọng:** constructor trên có thêm tham số repository. WorkManager **không tự tạo** được Worker ba tham số này nếu chưa cấu hình **WorkerFactory/dependency injection** phù hợp, ví dụ Hilt Worker integration hoặc custom factory. Đoạn mã chỉ minh họa phần phân loại retry; bạn phải cung cấp factory trong ứng dụng thật.

### Phải làm gì khi Worker trả `failure()`?

Đừng xóa outbox ngay. `Result.failure()` có nghĩa **work request hiện tại không được WorkManager retry tự động nữa**, không đồng nghĩa nội dung ghi chú phải bị xóa. Tùy nghiệp vụ, có thể:

- Giữ bản ghi chờ xử lý và thông báo cho người dùng.
- Đợi người dùng đăng nhập lại rồi lên lịch work mới.
- Cho phép giải quyết conflict rồi thử đồng bộ lại.
- Sửa dữ liệu validation theo hướng dẫn API.
- Nếu hệ thống quyết định retry lại sau khi cấu hình thay đổi, tạo công việc mới có kiểm soát.

Với HTTP 401/403/409/422, ví dụ trên trả `failure()` vì không coi chúng là transient mặc định. Một ứng dụng thực tế có thể **refresh token** rồi thử lại theo quy trình riêng, hoặc hiển thị conflict resolver; chính sách này phải được tích hợp trước khi kết luận fail vĩnh viễn.

### Có cần giới hạn retry count?

Có thể. Ví dụ dùng `runAttemptCount < 5` để tránh lặp vô hạn trong một work request, nhưng với ứng dụng offline lâu ngày, cần đảm bảo vẫn có cơ chế đồng bộ lại sau khi mạng phục hồi hoặc người dùng mở app. **Giới hạn worker không được làm mất dữ liệu chờ đồng bộ**.

### Ràng buộc mạng

```kotlin
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.BackoffPolicy
import java.util.concurrent.TimeUnit

val request = OneTimeWorkRequestBuilder<SyncNotesWorker>()
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .setBackoffCriteria(
        BackoffPolicy.EXPONENTIAL,
        30,
        TimeUnit.SECONDS
    )
    .build()
```

Đây là một **cấu hình work request**, chưa enqueue. Trong sản phẩm, cần sử dụng `WorkManager.enqueueUniqueWork(...)` hoặc cơ chế lập lịch phù hợp để tránh tạo nhiều tác vụ đồng bộ trùng nhau khi người dùng nhấn nút nhiều lần.

`NetworkType.CONNECTED` chỉ yêu cầu Android thấy một mạng đáp ứng constraint, **không đảm bảo API reachable**, chứng chỉ TLS đúng hoặc server đang hoạt động. Worker vẫn phải xử lý timeout, transport và HTTP error.

## 17. Retry thủ công ở UI khác retry nền

Một nút `Thử lại` trong Compose nên tương ứng với **ý định người dùng**, không phải gọi một vòng lặp vô hạn trong composable.

Mẫu ViewModel:

```kotlin
class NoteRefreshViewModel(
    private val remote: RemoteNotesDataSource
) : ViewModel() {

    private val _state = MutableStateFlow(NoteUiState())
    val state: StateFlow<NoteUiState> = _state.asStateFlow()

    fun refresh(noteId: Long) {
        if (_state.value.isRefreshing) return

        _state.update {
            it.copy(isRefreshing = true, problem = null)
        }

        viewModelScope.launch {
            try {
                val result = remote.fetchNote(noteId)

                _state.update { current ->
                    when (result) {
                        is FetchNoteResult.Success ->
                            current.copy(
                                note = result.note,
                                isRefreshing = false,
                                problem = null
                            )

                        else -> current.copy(
                            isRefreshing = false,
                            problem = result.toSyncProblem()
                        )
                    }
                }
            } catch (cancel: CancellationException) {
                throw cancel
            }
        }
    }
}
```

Cần import ViewModel, `viewModelScope`, `MutableStateFlow`, `StateFlow`, `asStateFlow`, `update`, `launch` và `CancellationException` tương ứng. Ví dụ đơn giản này giữ note trong state để minh họa phân loại; ứng dụng offline-first thực thường **đưa thành công vào Room** rồi UI quan sát Room. Khi đó, màn hình tiếp tục hiển thị bản local ngay cả khi refresh thất bại.

### Giới hạn của mẫu

- Không nên dùng cờ `isRefreshing` là cơ chế chống trùng toàn hệ thống nếu nhiều ViewModel/Worker cùng có thể chạy; đồng bộ cần quản lý ở repository/work manager.
- Với request tìm kiếm theo từ khóa, khi query đổi, nên hủy request cũ bằng luồng như `flatMapLatest` để kết quả cũ không đè kết quả mới.
- Nếu ViewModel bị clear khi người dùng rời màn hình, coroutine trong `viewModelScope` có thể bị hủy; đây **không phải một lỗi mạng**. Với thao tác phải tiếp tục dù màn hình biến mất, chuyển trách nhiệm sang tầng bền vững/WorkManager.

## 18. Chẩn đoán timeout sau khi request có thể đã được xử lý

Đây là tình huống đặc biệt với API **ghi dữ liệu**.

### Ví dụ

1. Người dùng bấm “Tạo ghi chú”.
2. Client gửi `POST /notes`.
3. Server tạo bản ghi `note-42`.
4. Phản hồi bị mất hoặc client `readTimeout` trước khi nhận được.
5. Client thấy timeout.

**Client không thể khẳng định server chưa tạo ghi chú.**

Nếu retry POST không có định danh cố định, server có thể tạo thêm `note-43`. Vì vậy chính sách đúng có thể gồm:

- Tạo **ID client** hoặc `Idempotency-Key` ngay khi bắt đầu thao tác tạo.
- Lưu thao tác và khóa đó trong **outbox Room**.
- Khi retry, dùng **cùng khóa** cho cùng một hành động.
- Server phải triển khai bảo đảm idempotency tương ứng.
- Nếu không có idempotency, có thể cần API truy vấn trạng thái tạo trước khi gửi lại.
- Không xóa bản nháp chỉ vì request đã được gửi.

### Đặc biệt với cập nhật ghi chú

`PUT /notes/42` có thể được thiết kế idempotent nhưng không tự giải quyết cập nhật cạnh tranh. Nếu hai thiết bị cùng sửa note 42, nên có `version`/`ETag` và điều kiện như `If-Match` theo hợp đồng server. HTTP `409` hoặc `412` có thể cần màn hình giải quyết conflict, không phải retry vô hạn.

**Timeout là điều client quan sát thấy; trạng thái thật trên server có thể chưa biết.** Đó là lý do lưu outbox/idempotency và cơ chế reconcile đặc biệt quan trọng với ứng dụng offline-first.

## 19. Xác thực và TLS: những lỗi không nên bị che

### HTTP 401 khác lỗi kết nối

Nếu server trả 401, nghĩa là client **đã nhận phản hồi HTTP**; vấn đề thường liên quan thông tin xác thực.

Một quy trình phổ biến:

1. Xác định request hiện có phiên hợp lệ không.
2. Nếu có cơ chế refresh token, thực hiện refresh theo chính sách và tránh nhiều request refresh đồng thời.
3. Nếu refresh thất bại không thể tự hồi phục, yêu cầu đăng nhập lại.
4. Không đưa access token/refresh token vào log.
5. Không retry 401 vô hạn bằng cùng token hết hạn.

### TLS failure không phải “cứ cho phép HTTP là chạy”

Với `SSLHandshakeException` hoặc `SSLException`:

- Kiểm tra chứng chỉ/trust chain, tên host và cấu hình server.
- Xác định app có dùng certificate pinning hay custom network security configuration.
- Nếu pinning có chính sách rotate, xử lý đúng quá trình cập nhật pin.
- Không tắt HTTPS, không chấp nhận tất cả chứng chỉ và không bỏ qua hostname verification trong bản phát hành.
- Chỉ chẩn đoán ở môi trường phát triển với công cụ kiểm thử phù hợp; không biến giải pháp thử nghiệm thành cấu hình production.

**HTTPS và việc xác thực đúng server là một phần của tính toàn vẹn dữ liệu ghi chú**, không chỉ vấn đề kỹ thuật của thư viện HTTP.

## 20. Quan sát mạng mà không làm lộ dữ liệu người dùng

Để biết vấn đề đến từ DNS, timeout, HTTP 503 hay JSON sai, nên ghi telemetry **có cấu trúc**, ví dụ:

| Trường telemetry | Ví dụ | Ghi chú |
| --- | --- | --- |
| `requestType` | `GET_NOTE` | Tên thao tác logic, không nhất thiết ghi URL đầy đủ |
| `outcomeKind` | `TIMEOUT`, `CONNECTIVITY`, `HTTP` | Phân loại ổn định |
| `httpStatus` | `503` nếu có | Không tự bịa status khi IOException |
| `durationMs` | `21450` | Thời gian quan sát của client |
| `attemptNumber` | `2` | Số lần thử của thao tác logic |
| `networkKind` | Wi-Fi/cellular nếu cần | Chỉ là bối cảnh, không kết luận nguyên nhân |
| `exceptionType` | `SocketTimeoutException` | Tránh log full message nếu chứa dữ liệu nhạy cảm |
| `requestId` | Mã truy vết an toàn | Dùng ID server/client được thiết kế cho log |

Tránh ghi:

- `Authorization` header hoặc token đăng nhập.
- Cookie phiên.
- Nội dung ghi chú, tiêu đề cá nhân hoặc body JSON không được redaction.
- Toàn bộ URL nếu query string chứa dữ liệu người dùng.
- Response error body chứa dữ liệu bí mật.
- Địa chỉ cá nhân hoặc thông tin định danh không cần cho chẩn đoán.

### Phân biệt lỗi mạng và lỗi hiệu năng

Một request chậm không nhất thiết do mạng. Nếu converter JSON hoặc xử lý Room làm việc nặng trên main thread, UI có thể giật dù HTTP response đến nhanh. Đo **thời gian request**, **parse**, **ghi Room** và **thời gian hiển thị** khi cần thay vì quy hết về timeout.

Không block main thread bằng `Thread.sleep` hoặc network call đồng bộ. Retrofit `suspend` và coroutines giúp tổ chức bất đồng bộ, nhưng bạn vẫn phải giữ xử lý CPU/DB phù hợp với dispatcher và API.

## 21. Kiểm thử từng nhóm lỗi bằng fake service

Một thiết kế tách `NotesApi` ra khỏi `RemoteNotesDataSource` giúp unit test được phân loại mà **không cần mạng thật**.

### Fake Retrofit interface

```kotlin
import retrofit2.Response

class FakeNotesApi(
    private val answer: suspend () -> Response<NoteDto>
) : NotesApi {

    override suspend fun getNote(
        id: Long
    ): Response<NoteDto> = answer()
}
```

Fake chỉ thay đổi response hoặc ném exception, còn bộ phân loại trong `RemoteNotesDataSource` giữ nguyên.

### Kiểm tra HTTP 503 vẫn là HTTP failure

```kotlin
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertIs
import kotlinx.coroutines.test.runTest
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody.Companion.toResponseBody
import retrofit2.Response

class RemoteNotesDataSourceTest {

    @Test
    fun http503IsNotClassifiedAsConnectionError() = runTest {
        val fake = FakeNotesApi {
            Response.error<NoteDto>(
                503,
                """{"error":"unavailable"}"""
                    .toResponseBody("application/json".toMediaType())
            )
        }

        val actual = RemoteNotesDataSource(fake).fetchNote(42)

        val failure =
            assertIs<FetchNoteResult.HttpFailure>(actual)
        assertEquals(503, failure.statusCode)
    }
}
```

Các import/test dependency phụ thuộc phiên bản OkHttp, Retrofit và `kotlinx-coroutines-test` đang dùng. Đoạn này minh họa kiểm tra ngữ nghĩa phân loại; chạy trong module test có các dependencies tương ứng.

### Kiểm tra timeout

```kotlin
@Test
fun socketTimeoutIsClassifiedSeparately() = runTest {
    val fake = FakeNotesApi {
        throw java.net.SocketTimeoutException(
            "simulated read timeout"
        )
    }

    val result = RemoteNotesDataSource(fake).fetchNote(42)
    assertIs<FetchNoteResult.Timeout>(result)
}
```

### Kiểm tra lỗi DNS

```kotlin
@Test
fun unknownHostIsConnectivityFailure() = runTest {
    val fake = FakeNotesApi {
        throw java.net.UnknownHostException("test.invalid")
    }

    val result = RemoteNotesDataSource(fake).fetchNote(42)
    assertIs<FetchNoteResult.Connectivity>(result)
}
```

### Kiểm tra hủy coroutine không biến thành lỗi kết nối

```kotlin
@Test
fun cancellationPropagates() = runTest {
    val fake = FakeNotesApi {
        throw kotlinx.coroutines.CancellationException(
            "request replaced"
        )
    }

    kotlin.test.assertFailsWith<
        kotlinx.coroutines.CancellationException
    > {
        RemoteNotesDataSource(fake).fetchNote(42)
    }
}
```

Những hàm test riêng lẻ trong ví dụ được đặt **bên trong một test class** khi sử dụng thực tế; nếu chia tệp, bảo đảm có import `Test`, `runTest` và các hàm assert. Test cancellation quan trọng vì nhiều màn hình tìm kiếm dùng `flatMapLatest` hoặc bị hủy khi điều hướng; không được hiện banner lỗi mạng cho mọi request bị thay thế hợp lệ.

## 22. Kiểm thử HTTP client thật bằng mock server

Fake interface kiểm tra cách **code phân loại** hoạt động. Để kiểm tra Retrofit/OkHttp xử lý **response code, timeout hoặc body thực sự**, có thể dùng một mock HTTP server trong test như **OkHttp MockWebServer**.

Kịch bản nên thử:

| Kịch bản mock | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| `200` + JSON hợp lệ | Response body đúng schema | `Success` với note |
| `503` | Trả status 503 ngay | `HttpFailure(503)` |
| `429` + `Retry-After: 60` | Trả header, status 429 | Giữ mã 429 và header để retry policy quyết định |
| `401` | Trả status 401 | Không hiện thông báo “mất mạng”, yêu cầu auth |
| `200` + body rỗng | Với API GET yêu cầu DTO | `MissingBody` hoặc converter/contract error theo cấu hình |
| Không trả dữ liệu đúng hạn | Trễ quá `readTimeout` hoặc `callTimeout` | Kết quả timeout/Interrupted I/O phù hợp |
| Ngắt kết nối giữa chừng | Mock socket disconnect | `IOException` transport |
| TLS handshake thất bại | Mock server/certificate phù hợp test | `TlsFailure`, không tự tắt kiểm tra bảo mật |
| JSON sai kiểu | Body sai schema converter | Phân loại parse/invalid response theo converter |
| Hủy job | Cancel coroutine trong khi request chạy | Cancellation được truyền tiếp, call được hủy theo tích hợp thư viện |

**Không lấy việc gửi một request đến Internet công cộng làm unit test ổn định.** Các test đó phụ thuộc DNS, tốc độ mạng thật và dịch vụ bên ngoài; nên sử dụng fake hoặc mock server có điều kiện được điều khiển.

### Mock server có thể nhận được request rồi vẫn timeout

Một bài kiểm thử quan trọng cho POST là:

1. Mock server nhận request tạo ghi chú.
2. Mock server giữ response cho đến khi client timeout.
3. Client nhận timeout.
4. Test xác nhận client **không tự kết luận thao tác tạo chắc chắn chưa xảy ra**.
5. Nếu có idempotency key, kiểm tra lần retry dùng đúng cùng một khóa.

Kịch bản này giải thích rõ tại sao phân loại “timeout” **không đồng nghĩa** “server không hề nhận request”.

## 23. Ma trận kiểm thử trên thiết bị Android

Ngoài unit test, cần thử với mạng và lifecycle thực tế.

| Điều kiện | Thao tác thử | Điều phải quan sát |
| --- | --- | --- |
| Wi-Fi tốt | Mở ghi chú đã lưu | Tải bình thường, không hiện lỗi |
| Chế độ máy bay | Refresh dữ liệu từ server | Giữ bản Room, hiện thông báo kết nối phù hợp |
| Wi-Fi có captive portal | Gọi API | Không kết luận “đã có Wi-Fi là thành công” |
| DNS sai | Gọi endpoint giả định không phân giải được | Lỗi connection, không gán HTTP status |
| Port đóng | Gọi endpoint không có service ở port đó trong test | Connection failure, không giả thành HTTP 503 |
| Server trả 503 | Refresh | Phản hồi HTTP có mã 503, có thể retry theo chính sách |
| Server trả 401 | Refresh | Quy trình auth, không retry vô hạn |
| Server trả 422 | Lưu dữ liệu sai | Phản hồi lỗi trường, giữ bản nháp |
| Timeout khi GET | Dữ liệu đọc quá lâu | Cho retry có giới hạn, không mất bản cục bộ |
| Timeout khi POST | Server có thể đã tạo bản ghi | Cơ chế idempotency/reconcile tránh trùng |
| Chuyển app sang nền | Request UI bị hủy | Không biến cancellation thành mất mạng |
| Mất mạng giữa sync Worker | WorkManager nhận lỗi I/O | Outbox còn, retry có backoff |
| Đổi Wi-Fi sang dữ liệu di động | Request/worker đang chạy | Xử lý lỗi và làm mới theo trạng thái thực |
| Xoay màn hình | ViewModel có request đang chạy | Không tạo nhiều request vô ích hoặc mất trạng thái |
| Không có response body hợp lệ | HTTP 200 nhưng JSON sai | Parse error, không hiển thị “mất mạng” |

### Cách ghi một bug report hữu ích

Ghi lại:

- Hành động logic: tải danh sách, tải ghi chú, tạo hay cập nhật.
- Phương thức HTTP và endpoint **đã ẩn dữ liệu nhạy cảm**.
- Loại lỗi (timeout, transport, HTTP, parse, cancellation).
- HTTP status nếu **có**.
- Thời gian chờ và số lần retry.
- Môi trường: Android version, emulator/thiết bị, điều kiện mạng, VPN/proxy nếu liên quan.
- Trạng thái Room/outbox trước và sau request.
- Khả năng tái hiện bằng fake hoặc mock server.

Không gắn bản chụp log có token, body ghi chú hoặc cookie vào bug công khai.

## 24. Những lỗi lập trình thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| `catch(Exception) { "Không có mạng" }` | Che HTTP 4xx, parse error và cancellation | Phân loại theo tầng và exception cụ thể |
| Xem HTTP 504 là `SocketTimeoutException` | Mất status và chính sách HTTP | Giữ `HttpFailure(504)` |
| Xem mọi `IOException` là mất Wi-Fi | Sai nguyên nhân DNS/TLS/proxy | Ghi subtype, tách TLS và timeout |
| Bắt `IOException` trước `SocketTimeoutException` | Timeout bị gom mất | Bắt lớp cụ thể trước |
| Bắt `CancellationException` rồi retry | Request cũ vẫn tiếp diễn, UI hiện lỗi giả | Rethrow cancellation |
| Bỏ `response.isSuccessful` với `Response<T>` | Coi response lỗi như thành công | Kiểm tra status và body theo hợp đồng |
| Bắt `HttpException` nhưng Retrofit trả `Response<T>` | Không đi vào catch cho 4xx/5xx | Dùng nhánh `!response.isSuccessful` |
| Body null ở `204` bị coi là lỗi | Xử lý sai endpoint delete/update | Định nghĩa success contract theo endpoint |
| Retry HTTP 422 ngay lập tức | Không sửa được dữ liệu | Ánh xạ lỗi validation về biểu mẫu |
| Retry HTTP 401 mãi | Tốn mạng và không xử lý phiên | Refresh token/đăng nhập lại theo chính sách |
| Retry POST sau timeout không có khóa chống trùng | Có thể tạo ghi chú hai lần | Idempotency/reconcile với server |
| Cho phép mọi certificate TLS | Mất bảo mật truyền dữ liệu | Giữ xác thực TLS đúng chuẩn |
| Dùng `ConnectivityManager` để khẳng định chắc chắn online | Có thể gặp captive portal/firewall | Xử lý kết quả request thật |
| Gọi API trong thân composable | Request có thể lặp theo recomposition | Đưa side effect vào ViewModel/repository |
| Dùng `Thread.sleep` trước retry trên main thread | Đơ UI, không tôn trọng hủy | Coroutines delay hoặc WorkManager backoff |
| Worker trả `Result.retry()` cho mọi lỗi | Lỗi vĩnh viễn lặp không dứt | Retry theo phân loại/status |
| Worker trả failure rồi xóa outbox | Mất ghi chú chờ đồng bộ | Giữ dữ liệu, xử lý trạng thái failure riêng |
| Ghi token/response body vào log | Rò rỉ thông tin | Redact, log mã lỗi an toàn |
| Hiện `error.message` trực tiếp | Gây hiểu nhầm, lộ thông tin kỹ thuật | UI message qua resources và error code |
| Gọi API thành công nhưng lưu Room lỗi vẫn báo đã đồng bộ | Trạng thái cục bộ/server lệch nhau | Tách kết quả network, transaction và update Room |

## 25. Các quyết định cần làm rõ trước khi triển khai thật

Bài học đưa ra nguyên tắc chung, nhưng app phát hành cần trả lời những câu hỏi nghiệp vụ:

1. **Dữ liệu nào có thể thao tác offline?** Tạo/sửa/xóa ghi chú có thể ghi cục bộ trước không?
2. **Khi nào coi “Lưu” thành công?** Sau Room commit hay sau server xác nhận?
3. **Có idempotency key cho POST không?** Nếu không, làm sao xử lý kết quả không chắc chắn sau timeout?
4. **Có outbox bền vững không?** WorkManager có thể chạy muộn; thao tác chờ được lưu ở đâu?
5. **Phiên đăng nhập hết hạn xử lý ra sao?** Có refresh token một lần không, có cần dừng sync để đăng nhập lại không?
6. **HTTP 409/412 giải quyết thế nào?** Last-write-wins, merge có điều kiện hay người dùng chọn phiên bản?
7. **HTTP 429/503 có Retry-After không?** Lịch thử lại phải hạn chế tần suất như thế nào?
8. **Khi sync thất bại quá số lần**, ai thông báo và ai lên lịch công việc mới?
9. **Dữ liệu nào được phép ghi log?** Có chính sách redact và retention rõ không?
10. **Ứng dụng cần hoạt động trên Android phiên bản nào?** Cấu hình networking, TLS và background restrictions tương ứng ra sao?

Nếu chưa có câu trả lời, không nên viết một hàm `retryAllErrors()` để thay cho chính sách. Hãy giữ nguyên nhân lỗi trong model và đưa quyết định về đúng tầng.

## 26. Bài thực hành

### Bài 1 — Phân loại tám tình huống

Cho tám kết quả khi app tải ghi chú:

1. `UnknownHostException`.
2. `SocketTimeoutException` khi chờ dữ liệu.
3. HTTP 503 với body JSON báo bảo trì.
4. HTTP 504 từ gateway.
5. HTTP 401 do token hết hạn.
6. `SSLHandshakeException` do certificate không tin cậy.
7. HTTP 200 nhưng body không khớp schema.
8. `CancellationException` vì người dùng nhập một query tìm kiếm khác.

Hãy phân loại thành **Timeout / Connectivity / TLS / HTTP / Invalid response / Cancellation**. Với từng tình huống, cho biết có HTTP status hay không và một hành động xử lý phù hợp.

### Bài 2 — Sửa hàm gom lỗi sai

```kotlin
suspend fun loadNote(): NoteDto? {
    return try {
        api.getNote(42).body()
    } catch (e: Exception) {
        null
    }
}
```

Giả sử `api.getNote` trả `Response<NoteDto>`.

Hãy chỉ ra ít nhất bốn vấn đề và thiết kế lại bằng `FetchNoteResult` để giữ HTTP status, timeout, lỗi kết nối, missing body và cancellation đúng nghĩa.

### Bài 3 — Timeout khi tạo ghi chú

Người dùng tạo ghi chú mới bằng POST. Server có thể đã lưu nhưng response bị mất và client timeout.

Vì sao retry ngay POST có thể tạo hai bản ghi? Đề xuất cơ chế idempotency/outbox và cách trả lời người dùng mà không khẳng định sai rằng server chưa nhận request.

### Bài 4 — Retry có kiểm soát

Một Worker đồng bộ nhận các kết quả sau qua nhiều lần chạy: HTTP 422, HTTP 429 có `Retry-After: 120`, `UnknownHostException`, HTTP 409, HTTP 503.

Với từng loại, quyết định **retry / đợi / yêu cầu can thiệp / giải quyết xung đột**, đồng thời giải thích lý do không retry tự động mãi mãi.

### Bài 5 — Hai kiểu khai báo Retrofit

So sánh:

```kotlin
suspend fun getA(): Response<NoteDto>
suspend fun getB(): NoteDto
```

Khi server trả HTTP 404, code dùng mỗi khai báo sẽ phát hiện HTTP failure bằng cách nào? Phân biệt `Response.isSuccessful` và `HttpException`.

### Bài 6 — Cancellation và timeout coroutine

Một ViewModel dùng `flatMapLatest` để tìm ghi chú. Request cũ bị hủy sau khi người dùng nhập từ khóa mới.

Giải thích vì sao không nên catch `CancellationException` rồi đưa lên UI thành “Lỗi kết nối”. Khi ứng dụng chủ động đặt deadline 12 giây, có thể dùng API coroutine nào để biểu diễn timeout của deadline mà vẫn tôn trọng cancellation từ ngoài?

### Bài 7 — Test HTTP 503 và mất DNS

Dùng fake `NotesApi` ở mục 21 để viết hai test:

- Server trả `Response.error(503, ...)`, kết quả phải giữ `statusCode = 503`.
- API ném `UnknownHostException`, kết quả phải là `Connectivity`.

Giải thích vì sao hai test này không cần Wi-Fi thật và một test bổ sung nào cần mock HTTP server.

### Bài 8 — Offline-first với Room và WorkManager

Ghi chú “Mua sữa” đã lưu vào Room nhưng server chưa nhận do mất mạng. Người dùng mở app, tắt mạng, thay tiêu đề thành “Mua sữa và bánh”, nhấn Lưu.

Mô tả:

1. UI nên hiển thị nội dung nào?
2. Khi nào được báo **“Đã lưu trên thiết bị”**?
3. Outbox và WorkManager giữ công việc chờ ra sao?
4. Nếu server trả 409 khi mạng trở lại, có nên xóa bản cục bộ hoặc retry mù không?
5. Người dùng cần thấy trạng thái nào sau từng bước?

### Bài 9 — Ma trận thiết kế test thực tế

Hãy xây dựng bảng test ít nhất sáu hàng gồm **loại lỗi, cách tạo lỗi, kết quả mong đợi của data source, phản ứng UI và chính sách retry**. Bắt buộc có timeout, lỗi kết nối DNS, HTTP 401, HTTP 429, HTTP 503 và cancellation.

### Tự đối chiếu

**Bài 1:** `UnknownHostException` → Connectivity, không HTTP status; `SocketTimeoutException` → Timeout, thường không HTTP status; 503 và 504 → HTTP failure có status; 401 → HTTP auth; `SSLHandshakeException` → TLS; 200 + schema sai → invalid response/parse; `CancellationException` → cancellation, không thông báo mạng giả. Retry phụ thuộc tính an toàn, mã lỗi và yêu cầu nghiệp vụ.

**Bài 2:** Hàm cũ bỏ qua `isSuccessful`, mất status, biến timeout/transport/parse thành null, nuốt cancellation và không phân biệt body null của endpoint. Trả `FetchNoteResult`, kiểm tra `Response` trước; bắt exception cụ thể và rethrow cancellation.

**Bài 3:** Server có thể đã ghi thành công trước khi response bị mất. Một POST mới có thể tạo ghi chú thứ hai. Lưu ID thao tác/idempotency key ổn định trong outbox, server thực thi khử trùng, hoặc truy vấn kết quả theo khóa; hiển thị trạng thái chưa xác nhận thay vì khẳng định thất bại tuyệt đối.

**Bài 4:** 422 cần sửa dữ liệu; 429 tôn trọng Retry-After và giới hạn tần suất; UnknownHost có thể retry khi điều kiện mạng phục hồi; 409 cần giải quyết conflict; 503 có thể retry theo backoff và giới hạn. Không xóa dữ liệu chờ khi worker kết thúc failure.

**Bài 5:** Với `Response<NoteDto>`, nhận `Response` và kiểm tra `!isSuccessful`/`code()`; với `NoteDto`, Retrofit thường ném `HttpException` cho 404. `IOException` có thể xảy ra ở cả hai đường đi.

**Bài 6:** `flatMapLatest` hủy request cũ có chủ đích; cancellation không phải lỗi mạng nên phải truyền tiếp. Có thể dùng `withTimeoutOrNull` và một kết quả `AppDeadline` tại ranh giới gọi nếu giá trị trả về non-null, hoặc dùng `withTimeout` và bắt đúng timeout do mình tạo trong phạm vi thích hợp.

**Bài 7:** Fake `NotesApi` điều khiển trực tiếp response/exception; không cần kết nối thật. Dùng MockWebServer để kiểm thử HTTP client parse header, thực thi read/call timeout hoặc ngắt socket thực tế.

**Bài 8:** UI tiếp tục hiển thị “Mua sữa và bánh” sau khi ghi Room thành công. Outbox lưu thao tác chờ; WorkManager thử khi có điều kiện, có backoff. 409 cần conflict resolution, không xóa nội dung cục bộ hay retry ghi đè mù. Phân biệt “đã lưu cục bộ”, “chờ đồng bộ”, “cần xử lý”.

**Bài 9:** Có thể dựa vào ma trận ở mục 22–23; mỗi hàng cần ghi rõ test double/mock setup, kết quả phân loại, trạng thái UI và retry policy. Với cancellation, kỳ vọng **không có banner lỗi mạng và không retry**.

## 27. Ghi nhớ

**Timeout, lỗi kết nối và lỗi phản hồi HTTP không phải một loại sự cố.** Timeout là vượt quá thời gian chờ của một giai đoạn/call/deadline; lỗi kết nối là DNS, TCP, TLS hoặc transport thất bại; lỗi HTTP xảy ra khi server/gateway **đã trả mã status** như 401, 409, 429, 503 hoặc 504. Những trường hợp như 204 không có body, dữ liệu JSON sai và coroutine cancellation cần được xử lý theo **hợp đồng riêng**, không dồn vào “mất mạng”.

Trong ứng dụng **Kotlin + Compose + ViewModel + Room + WorkManager**, hãy phân loại tại **RemoteDataSource**, đưa quyết định retry/conflict/auth về **Repository/Worker**, và trình bày thông báo có ích ở **UI**. Giữ bản ghi trong Room khi mạng thất bại, retry có giới hạn/idempotency/backoff, tôn trọng `CancellationException` và không giảm bảo mật TLS. Kiểm thử bằng fake, mock server và thiết bị thật để mỗi lỗi được nhận diện đúng, không tạo ghi chú trùng và không làm mất dữ liệu người dùng.
