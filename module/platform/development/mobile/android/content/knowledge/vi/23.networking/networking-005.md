# Đặt chính sách thử lại theo loại lỗi và tính an toàn của thao tác

Khi ứng dụng Android gọi API, một yêu cầu có thể thất bại vì mất mạng, timeout, máy chủ quá tải, token hết hạn, payload không hợp lệ hoặc xung đột phiên bản. **Không phải lỗi nào cũng nên thử lại**, và **không phải yêu cầu nào cũng an toàn để gửi lại**. Cố retry mọi lỗi bằng một vòng lặp có thể khiến ứng dụng gửi hai ghi chú giống nhau, tính tiền hai lần hoặc tạo tải không cần thiết cho máy chủ.

Bài **“Đặt chính sách thử lại theo loại lỗi và tính an toàn của thao tác”** thuộc chương **Kết nối mạng** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Ta dùng ví dụ ứng dụng ghi chú viết bằng **Kotlin và Jetpack Compose**, trạng thái màn hình do **ViewModel/StateFlow** cung cấp, ghi chú và hàng đợi thay đổi lưu bằng **Room**, còn việc đồng bộ offline-first dùng **WorkManager**. Trọng tâm là thiết kế *retry policy* có thể giải thích, kiểm thử và vận hành an toàn.

> **Quy tắc cốt lõi:** Chỉ retry khi **lỗi có khả năng tạm thời**, **thao tác được phép phát lại**, **ngân sách retry chưa hết**, và **thời điểm retry không trái chỉ dẫn của máy chủ**. Với thao tác ghi mà kết quả chưa rõ, ưu tiên đối soát trạng thái hoặc cơ chế idempotency được server bảo đảm, thay vì gửi lại một cách mù quáng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại lỗi mạng, timeout, TLS và các nhóm mã HTTP theo khả năng khắc phục.
2. Phân biệt HTTP method **safe**, **idempotent** và thao tác **không bảo đảm idempotent**.
3. Giải thích vì sao timeout sau khi gửi dữ liệu có thể tạo **kết quả bất định**, nhất là với `POST`.
4. Áp dụng idempotency key đúng hợp đồng server: khóa ổn định theo **một thao tác logic**, không phải khóa mới mỗi lần retry.
5. Tính exponential backoff, jitter, giới hạn số lượt và ngân sách thời gian.
6. Tuân thủ `Retry-After`, kể cả khi thời gian chờ vượt ngân sách retry trực tiếp.
7. Viết một `RetryPolicy` thuần Kotlin, phân biệt retry, dừng, đăng nhập lại, giải quyết xung đột và đối soát.
8. Dùng coroutine `delay` đúng cách; không nuốt `CancellationException`.
9. Phân định trách nhiệm giữa retry của HTTP client, repository và **WorkManager** để tránh retry lồng nhau.
10. Thiết kế Room outbox lưu thay đổi và trạng thái đồng bộ bền vững, giữ bản sửa mới.
11. Viết test quyết định retry và test thời gian ảo với `kotlinx-coroutines-test`.

## 2. Hai câu hỏi độc lập trước khi retry

Khi API thất bại, đừng hỏi ngay “thử lại mấy lần?”. Hãy trả lời **hai câu hỏi khác nhau**:

1. **Nguyên nhân thất bại có thể tự biến mất không?** Ví dụ máy chủ `503` hoặc kết nối tạm thời mất. Một lỗi `422` do dữ liệu không hợp lệ không tự được chữa chỉ bằng chờ.
2. **Nếu phát lại cùng request, hệ quả có được chấp nhận không?** Một lệnh `GET` thông thường ít rủi ro hơn một lệnh `POST` tạo đơn hàng hoặc tạo bản ghi khi không có idempotency contract.

```mermaid
flowchart TD
    A[API thất bại] --> B{Lỗi có thể khắc phục bằng retry?}
    B -- Không --> C[Không retry: sửa dữ liệu / đăng nhập / xử lý xung đột]
    B -- Có --> D{Request có thể replay an toàn?}
    D -- Không / chưa biết --> E[Đối soát kết quả, không gửi lại mù]
    D -- Có --> F{Còn ngân sách?}
    F -- Không --> G[Dừng / lưu trạng thái pending / hẹn thử sau]
    F -- Có --> H{Có Retry-After?}
    H -- Có --> I[Tôn trọng thời điểm sớm nhất server cho phép]
    H -- Không --> J[Exponential backoff + jitter]
    I --> K[Thử lại có kiểm soát]
    J --> K
```

Một sơ đồ retry đúng phải có đường **dừng**. Nếu chỉ có nhánh “gặp lỗi → thử lại”, hệ thống có thể tạo vòng lặp vô hạn.

### 2.1. Ví dụ so sánh nhanh

| Thao tác | Kết quả | Có tự động retry không? | Vì sao |
| --- | --- | --- | --- |
| `GET /notes/42` | HTTP `503` | **Có thể**, giới hạn lượt và delay | Đọc dữ liệu; server có thể hồi phục. |
| `GET /notes/42` | HTTP `404` | Thường **không** | Ghi chú không tồn tại hoặc không được thấy; chờ không giải quyết nếu không có hợp đồng eventual consistency riêng. |
| `POST /notes` tạo ghi chú | Timeout sau khi gửi body | **Không tự động**, trừ khi có bảo vệ phát lại | Server có thể đã tạo ghi chú nhưng response bị mất. |
| `POST /notes` với idempotency key được server hỗ trợ | Timeout | **Có thể** | Server nhận diện cùng một thao tác và tránh tạo thêm bản ghi. |
| `PATCH /notes/42` tăng bộ đếm `+1` | Timeout | Thường **không** | Phát lại có thể tăng hai lần. |
| `PUT /notes/42` thay toàn bộ bản ghi | HTTP `503` | Có thể, **nếu** payload và hợp đồng cho phép | Gửi cùng đại diện trạng thái thường idempotent, nhưng vẫn phải xét version/ghi đồng thời. |
| `POST /payments` | Timeout | **Không** nếu thiếu contract chống trùng | Có thể tạo giao dịch tài chính lặp. |

**Cần nhớ:** “HTTP `200`” không luôn đồng nghĩa thay đổi đã được đồng bộ đến mọi hệ thống. Tùy API, `202 Accepted` chỉ có thể nghĩa yêu cầu đã được **nhận để xử lý**. Trạng thái “đã đồng bộ” trong app phải dựa vào **hợp đồng xác nhận nghiệp vụ**, không chỉ việc request không ném exception.

## 3. Ba khái niệm HTTP: safe, idempotent và retryable

### 3.1. Safe method

Một HTTP method được xem là **safe theo ngữ nghĩa** khi client không yêu cầu thay đổi trạng thái máy chủ như hệ quả của thao tác đó. `GET` và `HEAD` là các ví dụ tiêu biểu. Server có thể ghi log hoặc thống kê, nhưng không được biến một lệnh GET đọc ghi chú thành một nghiệp vụ thu tiền có side effect do người dùng yêu cầu.

“Safe” ở đây nói về **ngữ nghĩa thao tác**, không bảo đảm response luôn đúng, request không bị tấn công, hay TLS được cấu hình an toàn.

### 3.2. Idempotent method

Một phương thức **idempotent** khi thực hiện **cùng một yêu cầu** nhiều lần có **hiệu ứng mong muốn** lên tài nguyên giống như thực hiện một lần (trong phạm vi ngữ nghĩa HTTP). Các phương thức được xác định idempotent bao gồm `GET`, `HEAD`, `PUT` và `DELETE`.

Ví dụ:

```http
PUT /notes/42
Content-Type: application/json

{
  "title": "Kotlin Flow",
  "body": "Bản nội dung ổn định"
}
```

Nếu API thực sự định nghĩa `PUT` là thay thế trạng thái tài nguyên này, gửi lại **đúng payload** thường không tạo hai ghi chú. Nhưng:

- Response của các lần không nhất thiết giống nhau.
- Gửi lại request cũ sau khi người dùng đã lưu một phiên bản mới có thể **ghi đè bản mới**.
- Backend có thể không thực hiện đúng semantic HTTP; cần dựa trên hợp đồng thật.
- Nếu dùng `If-Match`/ETag, `412 Precondition Failed` đòi hỏi đối soát, không phải retry nguyên payload vô hạn.

### 3.3. Không phải POST hay PATCH nào cũng giống nhau

`POST` và `PATCH` **không được mặc định coi là idempotent**. Tuy nhiên, một endpoint có thể cung cấp cơ chế riêng để phát lại an toàn:

- `POST /notes` hỗ trợ `Idempotency-Key`.
- `PATCH /notes/42` cập nhật field dựa trên revision/ETag có kiểm soát.
- Một endpoint trả kết quả cho `clientMutationId` đã thấy trước đó.

**Không kết luận an toàn chỉ vì method là `PUT`**, và cũng không kết luận mọi `POST` đều không thể retry. Cần xem xét **hành vi nghiệp vụ và hợp đồng server**.

### 3.4. DELETE và trường hợp 404 sau retry

Một `DELETE /notes/42` có thể đã xóa thành công nhưng client mất response. Lần gửi lại nhận `404` vì tài nguyên không còn. Theo thiết kế API, client **có thể** coi trạng thái “không còn tồn tại” là đã đạt mục tiêu, nhưng chỉ khi hợp đồng cho phép và quyền truy cập không bị nhầm. `404` không phải mặc định luôn là thành công hay luôn là lỗi cần retry.

## 4. Phân loại lỗi trước khi quyết định

### 4.1. HTTP status không đồng nghĩa kết quả nghiệp vụ

| Lỗi / mã | Nguyên nhân thường gặp | Chính sách mặc định hợp lý |
| --- | --- | --- |
| Không có kết nối / kết nối bị ngắt | Offline, chuyển mạng, hạ tầng tạm lỗi | Chờ có mạng; retry có giới hạn **nếu replay an toàn**. |
| DNS hoặc connect thất bại | Mạng tạm lỗi, sai hostname, DNS sự cố | Retry ngắn nếu nghi tạm; sai cấu hình hostname cần sửa, không lặp mãi. |
| Read/write timeout | Không nhận response đúng hạn | **Kết quả có thể bất định**, nhất là với thao tác ghi. |
| TLS/certificate/pinning failure | Chứng chỉ không hợp lệ, lỗi cấu hình bảo mật | **Không retry mù**; không tắt xác minh TLS để “khắc phục”. |
| `400 Bad Request` | Payload/cú pháp sai | Không retry nguyên request; sửa đầu vào. |
| `401 Unauthorized` | Chưa xác thực, token hết hạn | Xử lý authentication; nếu có refresh token, refresh có kiểm soát rồi replay nếu hợp lệ. |
| `403 Forbidden` | Không đủ quyền | Không retry; xử lý quyền/truy cập. |
| `404 Not Found` | Tài nguyên không tìm thấy | Thường không retry, trừ trường hợp eventual consistency đã được API định nghĩa rõ. |
| `408 Request Timeout` | Server chờ request quá hạn | Có thể retry nếu request replay an toàn. |
| `409 Conflict` | Xung đột trạng thái/revision | Đối soát hoặc yêu cầu người dùng giải quyết, không retry mù. |
| `412 Precondition Failed` | ETag/version không khớp | Đọc version mới, giải quyết conflict. |
| `422 Unprocessable Content` | Dữ liệu không qua validation | Sửa dữ liệu trước khi thử lại. |
| `429 Too Many Requests` | Bị rate limit | Tôn trọng `Retry-After`/quota; retry chỉ khi replay được. |
| `500 Internal Server Error` | Lỗi server, không rõ đã commit hay chưa | Retry thận trọng với request replay an toàn; ghi unsafe có thể đã thực thi. |
| `502 Bad Gateway` | Gateway/upstream lỗi | Có thể retry có giới hạn nếu replay an toàn. |
| `503 Service Unavailable` | Tạm quá tải/bảo trì | Có thể retry; tôn trọng `Retry-After` nếu có. |
| `504 Gateway Timeout` | Gateway không nhận phản hồi kịp | **Không suy server chưa thực thi**; với ghi unsafe cần đối soát. |

**Không suy “mọi 5xx đều transient”**. Ví dụ lỗi lập trình phía server trả 500 liên tục hoặc API không được hỗ trợ sẽ không được chữa chỉ bằng retry. Quy tắc retry nên được hiệu chỉnh bằng hợp đồng API, quan sát vận hành và giới hạn số lần.

### 4.2. IOException không có nghĩa mọi trường hợp đều nên retry

Các client HTTP trên Android có thể ném các loại `IOException` khác nhau. Tránh:

```kotlin
// Phản ví dụ: mọi IOException đều thử lại vô hạn.
while (true) {
    try {
        api.createNote(request)
        break
    } catch (error: IOException) {
        continue
    }
}
```

Vấn đề:

- Không có delay hoặc giới hạn → tạo “retry storm”.
- Không xử lý coroutine cancellation.
- Với POST, không biết server đã tạo bản ghi hay chưa.
- Một số lỗi I/O không tạm thời, ví dụ lỗi TLS.
- Người dùng không biết request đã bị lặp bao nhiêu lần.

Chọn **loại lỗi** và **tính an toàn của thao tác** phải đi cùng nhau.

## 5. Kết quả bất định: timeout không chứng minh server chưa xử lý

Giả sử người dùng tạo ghi chú `"Học Compose"`:

```mermaid
sequenceDiagram
    participant UI as Compose / ViewModel
    participant R as Repository
    participant S as Server
    UI->>R: Tạo ghi chú mới
    R->>S: POST /notes
    S->>S: Ghi thành công note srv-42
    S--xR: Response 201 bị mất / timeout
    Note over R: Client chỉ biết timeout
    R-->>UI: Không rõ server đã tạo hay chưa
    Note over UI: Không được kết luận chắc "chưa tạo"
```

Nếu client gửi `POST` lại không có bảo vệ, server có thể tạo `srv-43` với cùng tiêu đề. Đây là **duplicate side effect**, không chỉ là một thông báo lỗi khó chịu.

### 5.1. Phân biệt điểm lỗi

- Lỗi xảy ra **trước khi request rời thiết bị**: có thể tương đối chắc request chưa được server nhận, nhưng không phải mọi HTTP client đều cung cấp bằng chứng đáng tin về ranh giới này.
- Timeout **trong lúc gửi body**: server có thể nhận một phần hoặc toàn bộ.
- Timeout **khi chờ response**: server có thể đã commit và response bị mất.
- HTTP `504` qua gateway: upstream có thể đã xử lý thành công dù gateway trả timeout.

Vì vậy, khi hệ thống không có tín hiệu chắc chắn, hãy **coi kết quả là chưa biết**. Tính an toàn của phát lại phải dựa vào giao thức, không dựa vào đoán “nếu timeout chắc chưa thành công”.

### 5.2. Cách đối soát khi không thể replay

Tùy API:

1. Kiểm tra trạng thái theo **client mutation ID** hoặc một endpoint truy vấn kết quả thao tác.
2. Truy vấn danh sách/tài nguyên qua ID tự nhiên **nếu hợp đồng cho phép nhận diện chính xác**.
3. Tải phiên bản server và so với thay đổi pending trong Room.
4. Đưa trạng thái “Cần xác minh kết quả” hoặc “Chờ đối soát” nếu chưa chắc.
5. Với thao tác có hậu quả lớn, tránh cho người dùng bấm tạo lại không có cảnh báo.

**Không dùng tiêu đề ghi chú làm khóa duy nhất để suy trùng**, vì hai ghi chú có thể trùng tiêu đề một cách hợp lệ.

## 6. Idempotency key cho thao tác ghi có nguy cơ trùng

Một server có thể hỗ trợ header `Idempotency-Key` hoặc một trường tương đương như `clientMutationId`. **Chỉ dùng khi API chính thức định nghĩa cơ chế đó**; tự thêm header vào request không khiến server tự nhiên chống trùng.

### 6.1. Ví dụ hợp đồng giả định

```http
POST /notes
Content-Type: application/json
Idempotency-Key: 7f3e1c6f-48e9-49fe-bd41-a5a33ea5a31d

{
  "title": "Học Compose",
  "body": "StateFlow và Room"
}
```

Giả định server hỗ trợ:

- Một key định danh **một thao tác tạo ghi chú logic**.
- Nếu cùng key và cùng payload được gửi lại trong phạm vi key có hiệu lực, server **không tạo thêm bản ghi**.
- Server lưu trạng thái xử lý và kết quả tương ứng một cách nguyên tử hoặc theo giao thức giải quyết request đang chạy.
- Nếu cùng key nhưng payload khác, server từ chối hoặc báo xung đột theo hợp đồng.
- Key có **phạm vi người dùng/endpoint và thời hạn lưu** được mô tả rõ.

Cơ chế cụ thể tùy backend. Không giả định server nào cũng dùng đúng tên header, giữ key mãi mãi hoặc trả đúng status code như nhau ở mọi lần.

### 6.2. Sinh khóa một lần cho một thao tác logic

```kotlin
import java.util.UUID

data class CreateNoteMutation(
    val mutationId: String,
    val title: String,
    val body: String
)

fun newCreateNoteMutation(
    title: String,
    body: String
): CreateNoteMutation =
    CreateNoteMutation(
        mutationId = UUID.randomUUID().toString(),
        title = title,
        body = body
    )
```

**Tạo khóa khi tạo mutation**, không tạo lại trong vòng lặp retry:

```kotlin
// Đúng: mutation có khóa ổn định.
val mutation = newCreateNoteMutation(
    title = "Học Compose",
    body = "StateFlow và Room"
)

repeat(3) {
    // Nếu retry được phép, gửi lại cùng mutationId
    // và cùng payload theo hợp đồng server.
    // Ví dụ này chỉ minh họa độ ổn định của khóa,
    // không phải thuật toán retry có delay.
}
```

**Phản ví dụ:**

```kotlin
// Sai: mỗi lần retry lại là một thao tác "mới".
repeat(3) {
    val key = UUID.randomUUID().toString()
    // Gửi POST với key khác mỗi lần.
}
```

Nếu người dùng chỉnh sửa nội dung sau khi đã tạo mutation, đó có thể là **một thay đổi logic mới** với payload/key mới, không được tái sử dụng key cũ cho payload khác.

### 6.3. Định nghĩa request DTO tách khỏi Room Entity

```kotlin
import kotlinx.serialization.Serializable
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST
import retrofit2.http.Path

@Serializable
data class CreateNoteRequestDto(
    val title: String,
    val body: String
)

@Serializable
data class NoteResponseDto(
    val id: String,
    val title: String,
    val serverRevision: Long
)

interface NotesApi {
    @GET("notes/{id}")
    suspend fun getNote(
        @Path("id") id: String
    ): NoteResponseDto

    @POST("notes")
    suspend fun createNote(
        @Header("Idempotency-Key") key: String,
        @Body request: CreateNoteRequestDto
    ): NoteResponseDto
}
```

Đoạn mã giả định Retrofit đã được cấu hình **JSON converter tương thích với DTO**, HTTPS base URL, timeout, authentication và dependency phù hợp. `Idempotency-Key` ở đây chỉ hợp lệ nếu backend hỗ trợ đúng contract.

**Không gửi** `Room Entity`, đường dẫn file nội bộ, token bảo mật hoặc UI state trong body chỉ vì có sẵn object.

### 6.4. Khóa chỉ là một phần của bảo đảm

Để phát lại an toàn, phía server phải định nghĩa cách xử lý **hai request cùng key đến đồng thời**, cùng user/endpoint nhưng khác payload, retention period và kết quả của request cũ chưa kết thúc. Nếu server chỉ lưu key sau khi tạo xong dữ liệu mà không xử lý race, hai request đồng thời vẫn có thể tạo trùng.

**Phía client** cũng phải lưu key bền vững trong Room nếu mutation có thể tiếp tục qua process death và được WorkManager gửi lại; không chỉ giữ UUID trong `remember` hoặc biến local của Composable.

## 7. Retry-After: nghe chỉ dẫn của máy chủ

HTTP `Retry-After` có thể xuất hiện, đặc biệt với `429` hoặc `503`. Giá trị có thể là:

- **Số giây chờ:** `Retry-After: 120`.
- **Ngày HTTP:** `Retry-After: Wed, 16 Dec 2026 09:00:00 GMT`.

Header diễn đạt thời điểm máy chủ muốn client **không thử sớm hơn**. Không lấy delay backoff nhỏ hơn để phớt lờ một `Retry-After` dài hơn.

### 7.1. Ví dụ tính thời gian chờ

Giả sử thuật toán backoff cho retry tiếp theo đề nghị **4 giây**, còn server gửi `Retry-After: 20`.

\[
d_{\text{chờ}} = \max(d_{\text{backoff có jitter}},\ d_{\text{Retry-After}})
\]

Vậy thời gian chờ tối thiểu là **20 giây**, không phải 4 giây.

Nếu server gửi `Retry-After: 600` (10 phút) nhưng màn hình chỉ cho phép chờ tối đa 30 giây ở foreground, **không rút 600 xuống 30 rồi gửi request sớm**. Hãy ngừng retry trực tiếp, lưu trạng thái cần thử lại và lên lịch một công việc phù hợp với thời điểm server cho phép.

### 7.2. Phân tích header ở tầng networking

```kotlin
import java.time.Duration
import java.time.Instant
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.time.format.DateTimeParseException

fun parseRetryAfterMillis(
    value: String?,
    now: Instant
): Long? {
    val raw = value?.trim()
        ?.takeIf { it.isNotEmpty() }
        ?: return null

    raw.toLongOrNull()?.let { seconds ->
        if (seconds < 0L) return null
        // Tránh overflow khi đổi giây thành milliseconds.
        return if (seconds > Long.MAX_VALUE / 1_000L) {
            Long.MAX_VALUE
        } else {
            seconds * 1_000L
        }
    }

    return try {
        val date = ZonedDateTime.parse(
            raw,
            DateTimeFormatter.RFC_1123_DATE_TIME
        ).toInstant()

        Duration.between(now, date)
            .toMillis()
            .coerceAtLeast(0L)
    } catch (error: DateTimeParseException) {
        null
    } catch (error: ArithmeticException) {
        null
    }
}
```

Hàm nhận `now` từ caller để dễ test. Đối với Android có min SDK thấp hơn 26, các API `java.time` cần **core library desugaring** phù hợp nếu chưa được hỗ trợ sẵn. Khi parse HTTP-date, hãy tính đến **lệch đồng hồ thiết bị**; có thể dùng thời gian server ở header `Date` theo chiến lược phù hợp nếu độ chính xác quan trọng. Giá trị quá lớn có thể được **defer** chứ không cần cấp một timer trong bộ nhớ đến tận thời điểm đó.

Nếu header sai định dạng, client áp dụng fallback an toàn theo contract; không retry liên tục với delay 0.

## 8. Exponential backoff, jitter và giới hạn lượt

### 8.1. Exponential backoff

Công thức minh họa:

\[
d_n = \min(d_{\max},\ d_0 \cdot 2^{n-1})
\]

Trong đó:

- `d_0`: độ trễ cơ sở, ví dụ **1.000 ms**.
- `n`: lần thất bại vừa xảy ra, đánh số từ **1**.
- `d_{\max}`: độ trễ tối đa, ví dụ **30.000 ms**.

Nếu chưa thêm jitter, các delay lần lượt có thể là:

| Lần thất bại | Backoff trước retry tiếp theo |
| --- | --- |
| 1 | 1 giây |
| 2 | 2 giây |
| 3 | 4 giây |
| 4 | 8 giây |
| 5 | 16 giây |
| 6 trở đi | Tối đa 30 giây |

**Bảng chỉ thể hiện công thức**, không có nghĩa ứng dụng nên cho phép sáu lần thử lại. Một chính sách riêng có thể giới hạn **tổng cộng 4 lần gửi**: lần đầu + tối đa 3 lần retry.

### 8.2. Jitter tránh nhiều client gửi lại cùng lúc

Khi một service hồi phục từ sự cố, hàng nghìn thiết bị có thể cùng đợi đúng 1, 2, 4 giây và gửi lại đồng loạt, gây **thundering herd**.

**Full jitter** chọn ngẫu nhiên một delay trong khoảng từ 0 đến giới hạn backoff của lượt đó. Ví dụ backoff cap là 4 giây thì jitter có thể tạo 2,7 giây. Độ trễ ngẫu nhiên quá thấp vẫn phải được điều chỉnh bởi `Retry-After` nếu server có quy định.

### 8.3. Ngân sách retry

Một chính sách cần giới hạn ít nhất:

1. **Số lần gửi tổng cộng** trong một execution.
2. **Thời gian chờ tối đa foreground** và/hoặc tổng elapsed time.
3. **Kích thước request** và số request đồng thời.
4. **Số lần retry xuyên WorkManager** (không lặp vô tận).
5. **Độ tuổi mutation** và thời hạn hiệu lực idempotency key.

Ví dụ dùng trong bài:

```text
MAX_ATTEMPTS              = 4 (1 lần đầu + 3 retry)
BASE_DELAY_MS             = 1_000
MAX_BACKOFF_MS            = 30_000
MAX_FOREGROUND_WAIT_MS    = 30_000 cho một lần chờ
SERVER_RETRY_AFTER        = ưu tiên làm thời điểm tối thiểu
```

Đây là **tham số học tập**, không phải giá trị bắt buộc cho tất cả API. Upload lớn, xác thực, chat realtime, lưu ghi chú và thanh toán thường cần ngân sách khác nhau.

## 9. Thiết kế RetryPolicy thuần Kotlin

Ta tách ba khía cạnh:

- **Failure**: lỗi gì đã xảy ra?
- **RequestSafety**: request có được phát lại không?
- **Decision**: retry sau bao lâu, defer, đăng nhập lại, giải quyết conflict, đối soát hay dừng?

Mô hình thuần Kotlin dễ kiểm thử hơn việc nhét mọi điều kiện vào `Interceptor` của OkHttp.

### 9.1. Kiểu dữ liệu cho kết quả

```kotlin
enum class ReplaySafety {
    // GET hoặc ghi có tính idempotent đã được xác nhận.
    REPLAYABLE,

    // Ghi có key và server bảo đảm dedup.
    PROTECTED_BY_SERVER_KEY,

    // Ghi không có bảo đảm phát lại.
    UNSAFE
}

data class RetryContext(
    val safety: ReplaySafety,
    val serverKeyContractVerified: Boolean = false
) {
    val canReplay: Boolean
        get() = when (safety) {
            ReplaySafety.REPLAYABLE -> true
            ReplaySafety.PROTECTED_BY_SERVER_KEY ->
                serverKeyContractVerified
            ReplaySafety.UNSAFE -> false
        }
}

sealed interface ApiFailure {
    data class Http(
        val code: Int,
        val retryAfterMillis: Long? = null
    ) : ApiFailure

    data object TemporaryNetwork : ApiFailure
    data object UnknownOutcomeTimeout : ApiFailure
    data object TlsFailure : ApiFailure
    data object Unexpected : ApiFailure
}

sealed interface RetryDecision {
    data class Wait(
        val delayMillis: Long
    ) : RetryDecision

    // Hẹn công việc về sau thay vì delay lâu trên màn hình.
    data class Defer(
        val minimumDelayMillis: Long
    ) : RetryDecision

    data object Reauthenticate : RetryDecision
    data object ResolveConflict : RetryDecision
    data object ReconcileOutcome : RetryDecision

    data class Stop(
        val reason: String
    ) : RetryDecision
}
```

`RetryContext` phải được xây dựa trên **hợp đồng endpoint và operation**, không dựa vào ý muốn retry của caller. Đừng gán `serverKeyContractVerified = true` chỉ vì client đã sinh UUID.

### 9.2. Chính sách retry có giới hạn

```kotlin
class RetryPolicy(
    private val maxAttempts: Int = 4,
    private val maxForegroundWaitMillis: Long = 30_000L,
    private val sampleJitter: (Long) -> Long =
        { upper -> kotlin.random.Random.nextLong(upper + 1L) }
) {
    init {
        require(maxAttempts in 1..10)
        require(maxForegroundWaitMillis >= 0L)
    }

    fun decide(
        context: RetryContext,
        failure: ApiFailure,
        attemptNumber: Int
    ): RetryDecision {
        require(attemptNumber >= 1)

        // Trước tiên phân loại những lỗi cần hành động khác.
        if (failure is ApiFailure.Http) {
            when (failure.code) {
                401 -> return RetryDecision.Reauthenticate
                409, 412 -> return RetryDecision.ResolveConflict
                400, 403, 404, 422 ->
                    return RetryDecision.Stop(
                        "Lỗi cần xử lý, không retry nguyên request"
                    )
            }
        }

        if (failure == ApiFailure.TlsFailure) {
            return RetryDecision.Stop("Lỗi bảo mật TLS")
        }

        if (failure == ApiFailure.Unexpected) {
            return RetryDecision.Stop("Lỗi không xác định")
        }

        val mayBeTransient = when (failure) {
            is ApiFailure.Http -> failure.code in setOf(
                408, 429, 500, 502, 503, 504
            )

            ApiFailure.TemporaryNetwork,
            ApiFailure.UnknownOutcomeTimeout -> true

            ApiFailure.TlsFailure,
            ApiFailure.Unexpected -> false
        }

        if (!mayBeTransient) {
            return RetryDecision.Stop(
                "Lỗi không thuộc nhóm retry tự động"
            )
        }

        if (!context.canReplay) {
            // Có thể đã có side effect ở server.
            return RetryDecision.ReconcileOutcome
        }

        if (attemptNumber >= maxAttempts) {
            return RetryDecision.Stop(
                "Đã hết ngân sách retry"
            )
        }

        // Với tối đa 10 attempts, dịch bit vẫn an toàn.
        val exponential = (1_000L shl (attemptNumber - 1))
            .coerceAtMost(30_000L)

        // Giá trị jitter được kẹp để dễ kiểm thử và
        // không vượt ngưỡng do implementation sinh ra.
        val jittered = sampleJitter(exponential)
            .coerceIn(0L, exponential)

        val serverMinimum =
            (failure as? ApiFailure.Http)
                ?.retryAfterMillis
                ?.coerceAtLeast(0L)
                ?: 0L

        val wait = maxOf(
            jittered,
            serverMinimum
        )

        return if (wait > maxForegroundWaitMillis) {
            RetryDecision.Defer(wait)
        } else {
            RetryDecision.Wait(wait)
        }
    }
}
```

**Giải thích thứ tự điều kiện:**

1. `401` là yêu cầu xử lý auth, không phải lỗi “chờ vài giây sẽ hết”.
2. `409`/`412` là conflict hoặc precondition; cần hiểu version mới trước khi gửi tiếp.
3. `400`/`403`/`404`/`422` không tự biến mất nếu request giữ nguyên, trừ trường hợp API công bố ngoại lệ cụ thể.
4. `TlsFailure` phải được xử lý đúng nguyên nhân, **không bỏ TLS verification**.
5. Với lỗi có thể tạm thời, kiểm tra `canReplay` **trước** khi tính delay.
6. Nếu hết lượt, dừng; không cho vòng retry vô hạn.
7. Nếu `Retry-After` lớn hơn backoff và ngân sách foreground, trả `Defer`; không cố gửi sớm.

**Giới hạn của mã học tập:** Đây là chính sách cho **một chuỗi gọi trong foreground**. Nó chưa quản lý tổng elapsed time, circuit breaker, timeout per-call, rate limit chung nhiều account hoặc nhiều worker. Tầng orchestration cần bổ sung các giới hạn đó khi sản phẩm yêu cầu. `RetryDecision.Defer` là **quyết định**, chưa tự tạo một công việc lên lịch.

### 9.3. Ví dụ đọc kết quả từ policy

```kotlin
val policy = RetryPolicy(
    sampleJitter = { cap -> cap } // Test: dễ tính số liệu.
)

val readContext = RetryContext(
    safety = ReplaySafety.REPLAYABLE
)

val result = policy.decide(
    context = readContext,
    failure = ApiFailure.Http(
        code = 503,
        retryAfterMillis = 5_000L
    ),
    attemptNumber = 1
)

// result == RetryDecision.Wait(5_000L)
```

Nếu đổi `retryAfterMillis = 90_000L`, kết quả sẽ là `Defer(90_000L)` vì không được rút thời gian server yêu cầu xuống ngân sách 30 giây.

Nếu chuyển sang `ReplaySafety.UNSAFE` với HTTP 504, policy trả `ReconcileOutcome`, không phải `Wait`. Đây là hành vi nhằm tránh lặp một thao tác ghi có kết quả bất định.

## 10. Phân loại lỗi từ Retrofit và mạng Android

Với một Retrofit service trả body trực tiếp và suspend function, HTTP không thành công thường được biểu diễn qua `HttpException`; lỗi transport có thể là các `IOException` cụ thể.

### 10.1. Ánh xạ exception sang ApiFailure

```kotlin
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.time.Instant
import javax.net.ssl.SSLException
import retrofit2.HttpException

fun classifyApiFailure(
    error: Throwable,
    now: Instant
): ApiFailure = when (error) {
    is HttpException -> ApiFailure.Http(
        code = error.code(),
        retryAfterMillis = parseRetryAfterMillis(
            value = error.response()
                ?.headers()
                ?.get("Retry-After"),
            now = now
        )
    )

    is SSLException ->
        ApiFailure.TlsFailure

    is SocketTimeoutException ->
        ApiFailure.UnknownOutcomeTimeout

    is UnknownHostException,
    is ConnectException ->
        ApiFailure.TemporaryNetwork

    else ->
        ApiFailure.Unexpected
}
```

**Chú ý:**

- Code này nhận `Throwable` để trình bày phân loại, nhưng ở executor ta chỉ bắt `Exception` (ngoại trừ cancellation). Không bắt những lỗi hệ thống nghiêm trọng như `OutOfMemoryError` để retry.
- `UnknownHostException` có thể là mạng tạm thời **hoặc hostname sai cấu hình**; policy phải có giới hạn, logging và không mặc định lặp vô hạn.
- `SocketTimeoutException` không cho biết chắc server có side effect hay chưa. Với `UNSAFE`, trả `ReconcileOutcome`.
- `SSLException` được đặt trước các lỗi I/O khác để tránh phân loại nhầm là tạm thời.
- Các loại `IOException` không nhận diện trong ví dụ được xem là `Unexpected`, không retry tự động. Dự án thật có thể mở rộng mapping theo telemetry và contract.
- Nếu Retrofit API trả `Response<T>` thay vì body trực tiếp, **caller phải kiểm tra `isSuccessful` và mã status**; không trông chờ mọi 4xx/5xx đều ném `HttpException`.

### 10.2. Không retry 401 vô hạn

Một số client có cơ chế refresh token. Khi gặp `401`:

1. Kiểm tra người dùng đã đăng nhập và còn refresh credential theo chính sách.
2. Nếu hợp đồng cho phép, thực hiện **một lần refresh có kiểm soát**; tránh nhiều request đồng thời cùng refresh token.
3. Nếu refresh thành công, **chỉ phát lại request khi việc phát lại an toàn** hoặc biết request đã bị từ chối trước side effect theo contract.
4. Nếu refresh thất bại, chuyển sang luồng đăng nhập; không retry vòng lặp `401 → refresh → 401` vô hạn.

Không log access token/refresh token hoặc đính chúng vào `RetryDecision.Stop.reason` hiển thị cho UI.

## 11. Executor coroutine: delay thay vì chặn thread

Coroutine `delay(...)` là suspend, không khóa main thread. Ngược lại, `Thread.sleep(...)` trong coroutine của UI có thể làm đóng băng giao diện nếu chạy trên main.

### 11.1. Executor cho retry trực tiếp

```kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import java.time.Clock

suspend fun <T> executeWithForegroundRetry(
    context: RetryContext,
    policy: RetryPolicy,
    clock: Clock,
    operation: suspend () -> T
): T {
    var attempt = 1

    while (true) {
        try {
            return operation()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            val failure = classifyApiFailure(
                error = error,
                now = clock.instant()
            )

            when (
                val decision = policy.decide(
                    context = context,
                    failure = failure,
                    attemptNumber = attempt
                )
            ) {
                is RetryDecision.Wait -> {
                    delay(decision.delayMillis)
                    attempt += 1
                }

                // Các tình huống còn lại cần caller xử lý
                // (đăng nhập, conflict, defer, đối soát...).
                else -> throw error
            }
        }
    }
}
```

**Hợp đồng của executor:** chỉ tự retry nhánh `Wait`. Các nhánh `Defer`, `Reauthenticate`, `ResolveConflict` và `ReconcileOutcome` **không được tự động “chờ rồi gửi lại”**; tầng repository/use case cần nhận quyết định và thực hiện chính sách tương ứng.

Trong đoạn code này, caller chỉ nhận lại exception gốc ở những nhánh không retry; để phân biệt chính xác lý do, production nên trả **result type** chứa `RetryDecision` hoặc chuyển sang exception domain có metadata an toàn. Không dùng log text của exception như giao thức giữa repository và UI.

### 11.2. Dùng retry cho GET

```kotlin
suspend fun loadNote(
    api: NotesApi,
    noteId: String,
    policy: RetryPolicy,
    clock: Clock
): NoteResponseDto =
    executeWithForegroundRetry(
        context = RetryContext(
            safety = ReplaySafety.REPLAYABLE
        ),
        policy = policy,
        clock = clock
    ) {
        api.getNote(noteId)
    }
```

Vì đây là request **đọc**, có thể thử lại trong ngân sách nếu gặp lỗi tạm thời. Nhưng đây chỉ là đường đọc foreground: ở ứng dụng offline-first, ViewModel nên quan sát bản sao Room, còn việc refresh mạng có thể được điều phối ở repository.

### 11.3. Dùng retry cho POST có key server hỗ trợ

```kotlin
suspend fun createNoteOnServer(
    api: NotesApi,
    mutation: CreateNoteMutation,
    policy: RetryPolicy,
    clock: Clock
): NoteResponseDto =
    executeWithForegroundRetry(
        context = RetryContext(
            safety = ReplaySafety.PROTECTED_BY_SERVER_KEY,
            serverKeyContractVerified = true
        ),
        policy = policy,
        clock = clock
    ) {
        api.createNote(
            key = mutation.mutationId,
            request = CreateNoteRequestDto(
                title = mutation.title,
                body = mutation.body
            )
        )
    }
```

**Điều kiện bắt buộc:** `serverKeyContractVerified = true` chỉ được thiết lập **sau khi** đã kiểm chứng API server thực sự chống tạo trùng theo khóa và payload. Không sao chép mã này sang endpoint bất kỳ rồi gán true theo mong muốn.

Ngay cả khi an toàn phát lại, nếu server yêu cầu chờ quá lâu hoặc đã hết lượt, app cần giữ mutation trong outbox/Room thay vì tuyên bố thất bại vĩnh viễn hay tạo mutation mới.

### 11.4. Cancellation không phải lỗi retry

Coroutine bị hủy khi người dùng rời màn hoặc WorkManager dừng worker phải **ngừng đúng cách**. Đừng viết:

```kotlin
// Sai: bắt Exception rồi "thử lại" cả khi bị hủy.
try {
    api.getNote("42")
} catch (error: Exception) {
    delay(1_000)
    api.getNote("42")
}
```

`CancellationException` thường là `Exception`, nên phải ném lại trước các trường hợp khác. Và cancellation của coroutine **không đảm bảo** request ghi đã bị rollback ở server — điều này càng quan trọng với POST unsafe.

## 12. Tránh retry xếp chồng giữa các tầng

Một stack có thể gồm:

```text
Compose
  → ViewModel
    → Repository retry 4 lần
      → OkHttp tự xử lý một số lỗi kết nối
        → WorkManager chạy lại cả Worker 4 lần
```

Nếu mỗi vòng WorkManager gọi repository retry bốn lần, số lần gửi có thể tăng rất nhiều. Một số HTTP client (như OkHttp) có cơ chế tự thử lại **một số** lỗi kết nối theo cấu hình; chính sách cụ thể phụ thuộc loại request và client. Không mặc định mọi lần gọi HTTP chỉ tạo một network attempt.

### 12.1. Một chủ sở hữu retry cho mỗi đường thực thi

| Đường thực thi | Chủ sở hữu chính | Đề xuất |
| --- | --- | --- |
| Người dùng làm mới danh sách ở foreground | Repository/use case | Ít lượt, delay có giới hạn; UI vẫn có cached Room. |
| Worker đồng bộ outbox | Sync scheduler/WorkManager + repository | Lưu trạng thái bền vững; quản lý retry theo worker và từng mutation. |
| Token refresh | Authenticator/auth layer | Giới hạn refresh, tránh refresh storm. |
| HTTP client tầng transport | OkHttp | Hiểu retry/recovery nội tại; tránh chồng policy không kiểm soát. |
| Conflict/đối soát nghiệp vụ | Repository/use case | Không biến thành một vòng retry HTTP thuần túy. |

**Quy ước hữu ích:** Trong một `SyncWorker` đã dùng `Result.retry()`, không đồng thời gọi executor foreground với bốn lượt retry cho mỗi item trừ khi bạn đã tính rõ **ngân sách gộp**. Có thể chọn để Worker thực hiện một lần flush, và WorkManager quyết định lịch chạy lại.

### 12.2. Đừng đưa policy vào Composable

Không nên:

```kotlin
@Composable
fun BadNotesScreen(
    api: NotesApi
) {
    // Sai: recomposition có thể tạo request mới.
    LaunchedEffect(Unit) {
        // Nếu không gắn đúng lifecycle và repository,
        // màn hình sẽ sở hữu retry, auth và caching.
        api.getNote("42")
    }
}
```

`LaunchedEffect(Unit)` không tự chạy ở **mọi** recomposition nếu key không đổi; nhưng màn hình có thể rời composition rồi vào lại, và việc để UI trực tiếp sở hữu network policy vẫn không phù hợp với kiến trúc offline-first. Nên đẩy refresh vào ViewModel/use case, có nguyên tắc tránh request trùng, còn Compose quan sát state.

## 13. Offline-first: Room outbox để retry tồn tại qua process death

Đối với thao tác ghi ghi chú khi mất mạng, việc chờ trên một coroutine chỉ sống trong ViewModel **không đủ**. Android có thể dừng app hoặc người dùng đóng màn hình; mutation vẫn cần được lưu để thử lại khi có mạng.

Một cách phổ biến là **outbox pattern**:

```mermaid
flowchart TD
    U[Người dùng sửa ghi chú] --> VM[ViewModel]
    VM --> R[Repository]
    R --> TX[Room transaction]
    TX --> N[(Notes: bản đã lưu cục bộ)]
    TX --> O[(Outbox: mutation + key + trạng thái)]
    O --> W[WorkManager / SyncWorker]
    W --> P{Retry policy}
    P -- Có thể phát lại --> API[Remote API]
    P -- Không chắc --> REC[Đối soát / chờ can thiệp]
    API --> ACK[ACK theo mutation / revision]
    ACK --> TX2[Room transaction cập nhật outbox + sync]
    TX2 --> N
    N --> FLOW[Flow → StateFlow → Compose]
```

### 13.1. Lưu dữ liệu cục bộ và mutation trong một transaction

Bảng ví dụ:

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "note_outbox")
data class OutboxMutationEntity(
    @PrimaryKey
    val mutationId: String,
    val noteLocalId: String,
    val operation: String,
    val payloadJson: String,
    val createdAtMillis: Long,
    val attemptCount: Int = 0,
    val nextEligibleAtMillis: Long = 0L,
    val state: String = "PENDING"
)
```

Các trường quan trọng:

- `mutationId`: ID ổn định của thao tác **logic**; dùng làm idempotency key nếu server hỗ trợ.
- `noteLocalId`: khóa ghi chú cục bộ ổn định, kể cả trước khi server cấp ID.
- `operation` và `payloadJson`: snapshot dữ liệu cần gửi theo hợp đồng.
- `attemptCount`: giới hạn retry **xuyên các lần worker chạy**, không reset sau process death.
- `nextEligibleAtMillis`: thời điểm sớm nhất có thể thử lại, dùng khi có `Retry-After`.
- `state`: trạng thái có nghĩa như `PENDING`, `IN_FLIGHT`, `NEEDS_AUTH`, `CONFLICT` hoặc `FAILED`.

**Lưu ý:** Đây là entity minh họa. Trong sản phẩm, ưu tiên enum/TypeConverter hoặc schema có ràng buộc thay vì lưu chuỗi trạng thái tùy tiện; cân nhắc mã hóa dữ liệu nhạy cảm, TTL, migration và giới hạn kích thước payload.

### 13.2. Vì sao transaction quan trọng?

Khi người dùng tạo ghi chú offline, cần:

1. Ghi bản ghi cục bộ vào Room.
2. Ghi một mutation tương ứng vào outbox.

Nếu chỉ thành công bước 1 và app bị dừng trước bước 2, ghi chú sẽ không được gửi lên server. Nếu chỉ thành công bước 2, Worker có thể gửi request không có dữ liệu local nhất quán.

Dùng `RoomDatabase.withTransaction { ... }` để thực hiện cả hai bước trong **một giao dịch database**. Không tạo mutation ID mới ở mỗi lần Worker thức dậy.

### 13.3. Cùng key, cùng payload

Một item đã bắt đầu gửi nên giữ nguyên:

```text
mutationId = "mut-123"
noteLocalId = "local-42"
payload = {"title":"Học Compose","body":"Bản A"}
```

Nếu người dùng đổi thành **B** trong khi mutation A đang gửi, không thay nội dung của `mut-123` rồi gửi lại bằng cùng key. Cần có cơ chế tạo **mutation mới** cho B hoặc một chiến lược compact outbox chỉ gộp mutation **chưa hề gửi**, theo quy tắc server/client đã định nghĩa.

**Đối với ghi chú có phiên bản**, nên lưu thêm client revision và server revision/ETag; khi ACK của A về muộn, không đánh dấu B là đã đồng bộ.

## 14. WorkManager: retry khi ứng dụng không còn foreground

WorkManager dành cho công việc có thể cần tiếp tục khi app không còn ở màn hình hiện tại. Nó hỗ trợ **constraints**, backoff và cơ chế chạy lại công việc, nhưng **không tự biết** thao tác HTTP của bạn có idempotent hay không.

### 14.1. Tạo một công việc đồng bộ có điều kiện mạng

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

fun enqueueOutboxSync(
    workManager: WorkManager
) {
    val request = OneTimeWorkRequestBuilder<OutboxSyncWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30,
            TimeUnit.SECONDS
        )
        .build()

    workManager.enqueueUniqueWork(
        "notes-outbox-sync",
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

**Giải thích:**

- `NetworkType.CONNECTED` chỉ cho biết điều kiện kết nối theo hệ thống, **không bảo đảm** API server truy cập được.
- `BackoffPolicy.EXPONENTIAL` áp cho lần chạy lại của WorkManager khi Worker trả `Result.retry()`.
- `ExistingWorkPolicy.KEEP` giúp tránh enqueue một công việc đồng bộ trùng nếu **công việc unique còn đang pending/running** theo trạng thái WorkManager.
- WorkManager không phải scheduler thời gian thực; OS có thể trì hoãn công việc vì constraints, Doze hoặc chính sách pin.

Tránh tạo một job mới sau mỗi lần recomposition. Việc lên lịch nên thuộc repository/sync scheduler theo các sự kiện có ý nghĩa.

### 14.2. Worker cần phân biệt lý do kết thúc

```kotlin
sealed interface SyncPass {
    data object AllDone : SyncPass
    data object TransientFailure : SyncPass
    data object NeedsLogin : SyncPass
    data object ConflictRecorded : SyncPass
}

interface OutboxSyncRepository {
    suspend fun flushDueMutations(): SyncPass
    suspend fun recordRetryBudgetExceeded()
}
```

Một Worker minh họa:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class OutboxSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val repository: OutboxSyncRepository
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        return when (
            repository.flushDueMutations()
        ) {
            SyncPass.AllDone ->
                Result.success()

            SyncPass.TransientFailure ->
                if (runAttemptCount < 3) {
                    Result.retry()
                } else {
                    repository.recordRetryBudgetExceeded()
                    Result.failure()
                }

            SyncPass.NeedsLogin,
            SyncPass.ConflictRecorded ->
                // Repository phải đã lưu trạng thái
                // các item cần đăng nhập/giải quyết.
                // WorkRequest không retry tự động.
                Result.success()
        }
    }
}
```

**Điều kiện triển khai:** Constructor có dependency `repository` đòi hỏi **custom WorkerFactory** hoặc Hilt WorkManager integration; WorkManager mặc định không tự khởi tạo Worker có tham số repository. Ví dụ tập trung vào chính sách `Result`.

**Quan trọng:**

- `runAttemptCount` bắt đầu từ **0** ở lần chạy đầu theo WorkManager. Với điều kiện `< 3`, worker có tối đa **4 lượt chạy** tính cả lượt đầu, khi các lượt trước trả `Result.retry()`.
- `Result.success()` ở `NeedsLogin` hoặc `ConflictRecorded` **không có nghĩa đồng bộ đã thành công**. Nó có nghĩa WorkRequest hiện tại không cần retry tự động; Room đã lưu trạng thái pending cần người dùng/đăng nhập xử lý. Sau khi điều kiện được giải quyết, sync scheduler phải enqueue lại công việc khi phù hợp.
- `Result.failure()` đánh dấu WorkRequest thất bại. Nếu một số mutation vẫn pending, repository phải **ghi trạng thái rõ ràng** trước khi worker kết thúc; không đánh mất hàng đợi.
- `CancellationException` cần được phép lan truyền, không biến thành `Result.retry()` không điều kiện.
- Nếu WorkManager dừng Worker khi đang gọi server, **vẫn có khả năng request đã được server xử lý**; idempotency key/outbox bảo vệ trường hợp đó.

### 14.3. Retry-After dài và WorkManager

Giả sử server yêu cầu `Retry-After: 600`. Chỉ trả `Result.retry()` theo backoff WorkManager **không bảo đảm** lần chạy kế tiếp sẽ cách ít nhất 600 giây, vì đó là một cơ chế backoff riêng.

Một thiết kế an toàn:

1. Persist `nextEligibleAtMillis` cho mutation trong Room.
2. Không gửi mutation trước thời điểm đó.
3. Hẹn unique work phù hợp bằng `setInitialDelay(...)` hoặc một scheduler khác có quyền sở hữu trạng thái.
4. Nếu Worker bị đánh thức sớm, **kiểm tra lại điều kiện trong Room** và không gọi API trước thời điểm cho phép.
5. Khi app khởi động hoặc hệ thống lên lịch lại, dùng trạng thái persisted để tránh mất retry.
6. Không giả định `setInitialDelay` là thời gian thực thi chính xác; OS có thể chạy trễ hơn.

Thay `nextEligibleAtMillis` bằng thời gian thực tế cần xét đồng hồ thiết bị thay đổi. Với khoảng thời gian máy chủ yêu cầu dài, có thể lưu cả metadata nguồn và đối chiếu lại theo policy khi thực thi. **Không tự cắt `Retry-After` để retry sớm**.

## 15. Không nhầm retry request với retry toàn bộ batch

Worker thường lấy nhiều mutation từ outbox. Giả sử:

```text
mut-01: tạo ghi chú A   -> thành công
mut-02: cập nhật B     -> HTTP 503
mut-03: xóa ghi chú C  -> chưa xử lý
```

Nếu Worker trả `Result.retry()` và lần sau chạy lại cả batch từ đầu mà không lưu ACK, có thể gửi lại `mut-01` và tạo bản ghi trùng.

Vì vậy:

- Đánh dấu từng mutation **ACKED** bằng transaction ngay khi có xác nhận hợp lệ.
- Không gửi lại item ACKED khi worker chạy lại.
- Dùng khóa ổn định cho những item đã gửi nhưng chưa rõ kết quả.
- Chọn thứ tự theo quan hệ phụ thuộc, ví dụ **CREATE notebook trước CREATE note** cần remote ID.
- Xử lý lỗi từng item: `401` có thể dừng toàn bộ batch cho tới khi đăng nhập, `409` có thể chỉ chặn một item/chuỗi phụ thuộc.
- Giới hạn số item và thời gian mỗi lượt để tránh một Worker giữ tài nguyên quá lâu.

Đối với cập nhật phiên bản, ACK cũ về sau ACK mới **không được giảm** local revision được đánh dấu đã đồng bộ. Cần đối soát theo `mutationId` và revision đã gửi.

## 16. ViewModel, StateFlow và UI: hiển thị trạng thái thật

Một retry policy chỉ tốt về kỹ thuật nhưng làm người dùng thấy “Lỗi” vô hạn hoặc “Đã đồng bộ” sai cũng chưa đủ.

### 16.1. UI state có ý nghĩa

```kotlin
sealed interface NoteSyncUiState {
    data object Loading : NoteSyncUiState
    data object LocalOnly : NoteSyncUiState
    data object Syncing : NoteSyncUiState

    data class Waiting(
        val message: String
    ) : NoteSyncUiState

    data object NeedsLogin : NoteSyncUiState
    data object Conflict : NoteSyncUiState

    data class Failed(
        val message: String
    ) : NoteSyncUiState

    data object Synced : NoteSyncUiState
}
```

Ví dụ mapping:

| Trạng thái nghiệp vụ | Cách nói với người dùng |
| --- | --- |
| Ghi Room xong, còn outbox | “Đã lưu trên thiết bị, chờ đồng bộ”. |
| Worker đang gửi mutation | “Đang đồng bộ”. |
| Server yêu cầu chờ lâu | “Máy chủ đang bận. Sẽ thử lại khi có thể.” |
| Token hết hạn, cần login | “Đăng nhập lại để tiếp tục đồng bộ”. |
| Conflict với server | “Có thay đổi xung đột cần kiểm tra”. |
| Không còn quyền | “Không có quyền đồng bộ ghi chú này”. |
| Đã có ACK đúng mutation/version | “Đã đồng bộ”. |

**Đừng đưa toàn bộ kỹ thuật retry vào UI**, như “HTTP 503 lần 3, base delay 4.000 ms”, trừ khi sản phẩm có màn hình chẩn đoán dành cho lập trình viên. Người dùng cần biết dữ liệu có an toàn trên thiết bị không và cần làm gì tiếp.

### 16.2. Composable chỉ nhận state và callback

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable

@Composable
fun NoteSyncStatus(
    state: NoteSyncUiState,
    onRetry: () -> Unit,
    onLogin: () -> Unit
) {
    when (state) {
        NoteSyncUiState.Loading ->
            Text("Đang kiểm tra trạng thái đồng bộ")

        NoteSyncUiState.LocalOnly ->
            Text("Đã lưu trên thiết bị, chờ đồng bộ")

        NoteSyncUiState.Syncing ->
            Text("Đang đồng bộ")

        is NoteSyncUiState.Waiting ->
            Text(state.message)

        NoteSyncUiState.NeedsLogin ->
            TextButton(onClick = onLogin) {
                Text("Đăng nhập để đồng bộ")
            }

        NoteSyncUiState.Conflict ->
            Text("Có xung đột cần giải quyết")

        is NoteSyncUiState.Failed ->
            Column {
                Text(state.message)
                TextButton(onClick = onRetry) {
                    Text("Thử đồng bộ lại")
                }
            }

        NoteSyncUiState.Synced ->
            Text("Đã đồng bộ")
    }
}
```

Component không gọi Retrofit, DAO hoặc WorkManager trực tiếp. ViewModel/use case nhận callback, kiểm tra policy, quyền, trạng thái mutation và tiến hành enqueue khi hợp lệ.

**Không dùng chỉ màu hoặc biểu tượng** để thể hiện retry thất bại/thành công. TalkBack và người dùng không phân biệt màu phải hiểu trạng thái từ nhãn có nghĩa.

### 16.3. Một hình thức ViewModel quan sát từ repository

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

interface NoteSyncRepository {
    fun observeSyncState(
        noteId: String
    ): kotlinx.coroutines.flow.Flow<NoteSyncUiState>

    fun requestSync(noteId: String)
}

class NoteSyncViewModel(
    repository: NoteSyncRepository,
    noteId: String
) : ViewModel() {

    val uiState: StateFlow<NoteSyncUiState> =
        repository.observeSyncState(noteId)
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NoteSyncUiState.Loading
            )

    fun onRetry() {
        repository.requestSync(noteId)
    }
}
```

Đây là skeleton minh họa; `requestSync` cần xử lý các điều kiện replay/auth/conflict và tránh enqueue trùng. Trước khi Room phát dữ liệu, `Loading` giúp UI không phát biểu sai rằng ghi chú đã được lưu hoặc đồng bộ. Chỉ chuyển sang `LocalOnly` hoặc `Synced` sau khi repository có trạng thái tương ứng.

## 17. Cách chọn retry policy cho từng nhóm API

| Use case | Tính an toàn | Policy gợi ý |
| --- | --- | --- |
| Tải danh sách ghi chú | `GET` safe/idempotent | Vài lượt retry nhanh, jitter; fallback Room khi offline. |
| Tải chi tiết ghi chú | `GET` safe/idempotent | Retry transient; 404 có nghĩa theo contract, không lặp mãi. |
| Đồng bộ ghi chú mới | `POST` có key được server bảo đảm | Lưu outbox/key, retry có giới hạn, ACK theo mutation ID. |
| Tạo ghi chú không có key | `POST` unsafe | Sau timeout cần đối soát, không tự gửi lại như một thao tác mới. |
| Thay nội dung toàn bộ note | `PUT` với revision/ETag | Retry nếu đúng contract; `412` giải quyết conflict. |
| Cập nhật số lần xem | `PATCH` tăng đếm | Không replay nếu không có hợp đồng bảo vệ. |
| Xóa một note | `DELETE` idempotent về effect theo HTTP | Có thể retry nếu contract cho phép; diễn giải 404 theo nghiệp vụ. |
| Upload ảnh | Phụ thuộc upload protocol | Chunk/resume ID, checksums, upload token; tránh gửi file lớn từ đầu không cần thiết. |
| Thanh toán | Side effect rủi ro cao | Bắt buộc hợp đồng idempotency/transaction status; không retry mù. |
| Refresh token | Thuộc auth | Single-flight, số lượt giới hạn; không phát lại unsafe request khi kết quả không chắc. |

**Không nên đặt policy chỉ dựa trên HTTP method** trong một enum duy nhất nếu endpoint có semantics đặc thù. Một `POST` có `Idempotency-Key` được server hỗ trợ khác với `POST` không có key. Một `GET` chứa side effect không phù hợp HTTP semantics cũng là dấu hiệu cần sửa API.

## 18. Kiểm thử RetryPolicy không cần gọi mạng thật

Vì `RetryPolicy` là logic thuần, ta có thể kiểm tra chính xác một lỗi sẽ dẫn đến quyết định nào, không cần chờ vài chục giây.

### 18.1. Test lỗi tạm thời và Retry-After

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class RetryPolicyTest {
    private val policy = RetryPolicy(
        sampleJitter = { cap -> cap }
    )

    private val readContext = RetryContext(
        safety = ReplaySafety.REPLAYABLE
    )

    @Test
    fun serviceUnavailableHonorsRetryAfter() {
        val decision = policy.decide(
            context = readContext,
            failure = ApiFailure.Http(
                code = 503,
                retryAfterMillis = 20_000L
            ),
            attemptNumber = 1
        )

        assertEquals(
            RetryDecision.Wait(20_000L),
            decision
        )
    }

    @Test
    fun longRetryAfterMustBeDeferred() {
        val decision = policy.decide(
            context = readContext,
            failure = ApiFailure.Http(
                code = 429,
                retryAfterMillis = 90_000L
            ),
            attemptNumber = 1
        )

        assertEquals(
            RetryDecision.Defer(90_000L),
            decision
        )
    }
}
```

### 18.2. Test thao tác ghi unsafe không được phát lại

```kotlin
@Test
fun timeoutOnUnsafeCreateNeedsReconciliation() {
    val decision = policy.decide(
        context = RetryContext(
            safety = ReplaySafety.UNSAFE
        ),
        failure = ApiFailure.UnknownOutcomeTimeout,
        attemptNumber = 1
    )

    assertEquals(
        RetryDecision.ReconcileOutcome,
        decision
    )
}
```

### 18.3. Test xung đột và yêu cầu đăng nhập

```kotlin
@Test
fun conflictCannotBeFixedByBlindRetry() {
    val decision = policy.decide(
        context = readContext,
        failure = ApiFailure.Http(code = 409),
        attemptNumber = 1
    )

    assertEquals(
        RetryDecision.ResolveConflict,
        decision
    )
}

@Test
fun unauthorizedRequiresAuthHandling() {
    val decision = policy.decide(
        context = readContext,
        failure = ApiFailure.Http(code = 401),
        attemptNumber = 1
    )

    assertEquals(
        RetryDecision.Reauthenticate,
        decision
    )
}
```

Hai test này dùng cùng class `RetryPolicyTest`. Không có vòng retry nào tự biến `409` thành thành công nếu trạng thái dữ liệu đã xung đột.

### 18.4. Test hết ngân sách

```kotlin
@Test
fun stopAfterFourthAttemptFails() {
    val decision = policy.decide(
        context = readContext,
        failure = ApiFailure.Http(code = 503),
        attemptNumber = 4
    )

    assertEquals(
        RetryDecision.Stop(
            "Đã hết ngân sách retry"
        ),
        decision
    )
}
```

Với `maxAttempts = 4`, khi **lần gửi thứ tư** thất bại sẽ không có lần thứ năm. Lưu ý ở đây `attemptNumber` là **lần gửi vừa thất bại**, đánh số từ 1; không phải chỉ số retry bắt đầu từ 0.

## 19. Test coroutine với thời gian ảo

Để test executor, dùng `kotlinx.coroutines.test.runTest` và dispatcher test. Các lệnh `delay` được điều khiển bằng **thời gian ảo**, không phải `Thread.sleep`.

### 19.1. Ví dụ operation thất bại hai lần rồi thành công

```kotlin
import java.net.ConnectException
import java.time.Clock
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class RetryExecutorTest {

    @Test
    fun readRetriesTwiceThenSucceeds() = runTest {
        var calls = 0
        val policy = RetryPolicy(
            sampleJitter = { cap -> cap }
        )

        val result = backgroundScope.async {
            executeWithForegroundRetry(
                context = RetryContext(
                    safety = ReplaySafety.REPLAYABLE
                ),
                policy = policy,
                clock = Clock.systemUTC()
            ) {
                calls += 1

                if (calls <= 2) {
                    throw ConnectException(
                        "Kết nối tạm thời lỗi"
                    )
                }

                "Thành công"
            }
        }

        runCurrent()
        assertEquals(1, calls)

        advanceTimeBy(1_000L)
        runCurrent()
        assertEquals(2, calls)

        advanceTimeBy(2_000L)
        runCurrent()

        assertEquals(3, calls)
        assertEquals("Thành công", result.await())
    }
}
```

Để ví dụ trên dùng `backgroundScope.async`, cần import `kotlinx.coroutines.async`. Đây là cách khởi chạy coroutine trong test scope có scheduler được chia sẻ với `runTest`. Vì error được phân loại thành `TemporaryNetwork`, executor dùng các delay 1 giây rồi 2 giây.

Nếu API test không có `advanceTimeBy` hoặc dispatchers cụ thể khác nhau theo phiên bản, điều chỉnh theo thư viện `kotlinx-coroutines-test` đang dùng. **Không cố khiến test xanh bằng cách thêm `Thread.sleep`**: như vậy mất tính lặp lại và có thể khiến CI chậm, flaky.

### 19.2. Test cancellation

Một test bổ sung nên xác nhận:

1. Executor đang chờ `delay` sau lỗi tạm thời.
2. Test hủy coroutine cha.
3. `CancellationException` được truyền lên.
4. Không có lần gọi mạng bổ sung sau cancellation.

Với thao tác ghi đang chạy, test phải ghi nhận rằng việc hủy client **không chứng minh** server chưa commit. Do đó test cancellation và test idempotency/outbox là hai lớp kiểm tra khác nhau.

## 20. Ma trận quyết định retry cho ứng dụng ghi chú

Một ma trận thực tế giúp code review không phụ thuộc cảm tính:

| Mã ca | Request | Lỗi | Replay safety | Kết quả mong đợi |
| --- | --- | --- | --- | --- |
| R1 | GET note | `503`, không Retry-After | Replayable | Wait jitter/backoff nếu còn lượt. |
| R2 | GET note | `429`, Retry-After 90 s | Replayable | Defer tối thiểu 90 s; không gọi lại sau 30 s. |
| R3 | GET note | `404` | Replayable | Stop; xử lý not found theo contract. |
| R4 | GET note | TLS certificate error | Replayable | Stop và xử lý bảo mật. |
| R5 | GET note | DNS/connect tạm lỗi | Replayable | Retry giới hạn, không lặp vô hạn. |
| W1 | POST create note **không key** | Timeout | Unsafe | Reconcile outcome; không tạo lại mù. |
| W2 | POST create note **key được server bảo đảm** | Timeout | Protected | Có thể retry với **cùng key/payload**. |
| W3 | POST create note | `422` | Bất kỳ | Stop; sửa payload. |
| W4 | PUT update với ETag | `412` | Replayable có điều kiện | Resolve conflict/version. |
| W5 | PATCH tăng số đếm | `504` | Unsafe | Reconcile; không tăng hai lần. |
| A1 | Bất kỳ | `401` | Bất kỳ | Xử lý auth, giới hạn refresh. |
| A2 | Bất kỳ | `403` | Bất kỳ | Stop; không retry lỗi thiếu quyền. |
| O1 | Outbox pending | Không có mạng | Có key | Chờ constraints, không xóa mutation. |
| O2 | Outbox pending | `503`, Retry-After 600 s | Có key | Lưu thời điểm chờ, không gửi sớm. |
| O3 | Mutation A ACK, mutation B còn pending | Worker restart | Có key | B chỉ được gửi nếu eligible; A không tạo lại. |
| O4 | ACK cũ sau bản sửa mới | Network delay | Có key/revision | Không hạ revision hay ghi đè bản mới. |

**PASS** khi policy phân loại đúng và dữ liệu cuối cùng nhất quán. Một test chỉ xác nhận “đã gọi API ba lần” chưa đủ nếu kết quả là hai ghi chú bị tạo trùng.

## 21. Bài thực hành: thiết kế retry cho đồng bộ ghi chú

### 21.1. Bối cảnh

Ứng dụng **Notes Offline** có bảng ghi chú trong Room và outbox. WorkManager đồng bộ khi có mạng. UI hiển thị dữ liệu Room qua ViewModel/StateFlow và Compose.

Backend có **hợp đồng giả định**:

- `GET /notes/{id}` chỉ đọc, không thay đổi dữ liệu.
- `POST /notes` hỗ trợ `Idempotency-Key` và server bảo đảm cùng key/cùng payload không tạo bản ghi mới trong thời gian key còn hiệu lực.
- `PUT /notes/{id}` thay thế nội dung theo `If-Match` với ETag.
- `PATCH /notes/{id}/views` tăng bộ đếm `views += 1`, **không** có idempotency key.
- HTTP `429`/`503` có thể trả `Retry-After`.
- Nếu trả `202` cho một thao tác, phải truy vấn/trông chờ kết quả nghiệp vụ theo contract trước khi coi dữ liệu đã đồng bộ.

Một snapshot cụ thể:

```text
Local note ID       = local-42
Title               = "Học Kotlin Flow"
Body                = "StateFlow và SharedFlow"
Local revision      = 7
Outbox mutation ID  = mut-7
Pending operation   = POST /notes
Idempotency-Key     = mut-7
Attempt number      = 1
BASE_DELAY          = 1 giây
MAX_ATTEMPTS        = 4
MAX_FOREGROUND_WAIT = 30 giây
```

**Giả định để tính số:** jitter trong câu hỏi được cố định bằng giá trị backoff tối đa của lượt tương ứng, để không cần số ngẫu nhiên.

Các tình huống **độc lập**, không cộng dồn thành một lịch sử duy nhất:

| Ca | Yêu cầu | Kết quả |
| --- | --- | --- |
| A | GET note | `503` với `Retry-After: 5` giây ở lần gửi 1. |
| B | POST note có key `mut-7` | Timeout sau khi client gửi body, chưa có ACK. |
| C | POST note **không** được server hỗ trợ key | Timeout sau khi gửi body. |
| D | PUT note với `If-Match` | `412 Precondition Failed`. |
| E | PATCH tăng `views` | `504 Gateway Timeout`. |
| F | GET note | `429`, `Retry-After: 90` giây. |
| G | GET note | `401` vì access token đã hết hạn. |
| H | Outbox mutation đã gửi lần thứ tư | `503` và không có Retry-After. |

### 21.2. Nhiệm vụ

1. Với ca A, tính thời gian chờ tối thiểu theo retry policy của bài và giải thích.
2. Với ca B, có thể retry không? Key và payload phải thay đổi hay giữ nguyên?
3. Với ca C, timeout có chứng minh server chưa tạo ghi chú không? Hành động tiếp theo?
4. Với ca D, tại sao không retry ngay với cùng `If-Match`?
5. Với ca E, nếu gửi lại PATCH, rủi ro nghiệp vụ gì xảy ra?
6. Với ca F, policy nên trả `Wait(30_000)` hay `Defer(90_000)`? Vì sao?
7. Với ca G, authentication cần xử lý thế nào để không rơi vào vòng lặp `401`?
8. Với ca H, còn được gửi lần thứ năm trong cùng execution không?
9. Vẽ luồng Room note → outbox → WorkManager → API → ACK, chỉ rõ nơi lưu key và revision.
10. Nếu sau mutation `mut-7` người dùng sửa thành revision 8, ACK của revision 7 về sau thì UI có được báo “Đã đồng bộ bản mới nhất” không?
11. Thiết kế ít nhất sáu unit test cho policy: status code, replay safety, Retry-After và giới hạn lượt.
12. Nêu ít nhất ba trường hợp cần thử trên thiết bị/emulator thay vì chỉ unit test logic.

### 21.3. Tự đối chiếu

<details>
<summary>Đáp án và giải thích</summary>

**1.** Ca A: backoff lần đầu theo giá trị giả định là **1 giây**; server yêu cầu **5 giây**. Phải chờ **ít nhất 5 giây**, sau đó mới retry nếu còn ngân sách.

**2.** Ca B: **có thể retry** vì server đã được giả định hỗ trợ idempotency key đúng contract. Phải gửi **cùng `mut-7` và cùng payload snapshot revision 7**; không tạo UUID mới cho mỗi lần thử.

**3.** Ca C: **không**. Timeout có thể xảy ra sau khi server đã tạo note. Cần đối soát qua endpoint/status ID nếu có, hoặc giữ trạng thái chưa rõ và yêu cầu xử lý phù hợp. Không gửi lại POST tạo mới mù quáng.

**4.** Ca D: `412` nghĩa precondition/version không khớp. Cần lấy trạng thái/ETag mới và giải quyết xung đột, không lặp request với precondition đã lỗi.

**5.** Ca E: nếu server đã tăng `views` một lần trước khi gateway timeout, replay có thể tăng **lần thứ hai**.

**6.** Ca F: `Defer(90_000)` vì server đòi 90 giây, vượt ngân sách 30 giây cho foreground wait. Không rút xuống 30 giây rồi gửi sớm.

**7.** Ca G: xử lý `401` bằng refresh token theo hợp đồng (nếu còn hợp lệ), giới hạn lần refresh và tránh race; nếu không thành công thì chuyển đăng nhập. Chỉ replay request nếu an toàn và phù hợp với contract.

**8.** Ca H: không. `MAX_ATTEMPTS = 4` tính **lần gửi đầu và ba lần retry**. Sau thất bại ở lần gửi thứ tư, dừng trong execution hiện tại; nếu outbox vẫn còn pending, policy cấp cao phải quyết định có lên lịch công việc mới trong ngân sách dài hạn hay cần can thiệp.

**9.** Local note và outbox được ghi trong cùng Room transaction. `mutationId`/key được lưu bền vững và giữ cố định qua retry. ACK cập nhật đúng mutation/revision; không tạo note local mới chỉ vì server vừa cấp remote ID.

**10.** Không. ACK revision 7 chỉ xác nhận revision 7; revision 8 vẫn pending. Không được xóa thay đổi mới hoặc hạ trạng thái trong Room.

**11.** Test `503` với Retry-After, `429` dài phải defer, timeout unsafe cần reconcile, timeout protected có thể retry, `409` và `412` phải xử lý conflict, `401` phải auth, `422` không retry, hết lần 4 thì dừng.

**12.** Thử mất mạng/bật lại mạng khi Worker đang chạy; kill process rồi mở lại để kiểm tra outbox/key; mô phỏng server trả 429/503 lâu; thử chuyển Wi-Fi ↔ mobile; thử nhiều ghi chú đồng bộ đồng thời; kiểm tra UI hiển thị “đã lưu cục bộ” khi chưa có ACK.

</details>

## 22. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Retry mọi HTTP error | Lặp `400`/`422` vô ích, gây tải server. | Phân loại status trước. |
| Retry mọi `IOException` | Có thể lặp lỗi bảo mật hoặc POST đã commit. | Phân loại transport và request replay safety. |
| Coi timeout là request chưa đến server | Có thể tạo dữ liệu trùng. | Đối soát hoặc dùng server idempotency. |
| Sinh key mới mỗi lần thử | Hủy tác dụng chống trùng. | Một mutation ID ổn định. |
| Reuse cùng key với payload khác | Server có thể trả conflict hoặc áp dữ liệu sai. | Một key cho một thao tác logic và snapshot cố định. |
| Đánh đồng “PUT idempotent” với “không cần revision” | Request cũ có thể ghi đè dữ liệu mới. | ETag/version và chính sách concurrent writes. |
| Thấy `409`/`412` liền retry | Xung đột không biến mất. | Resolve conflict theo dữ liệu mới. |
| Retry `401` vô hạn | Refresh storm, user không đăng nhập được. | Auth flow riêng, giới hạn và single-flight. |
| Bỏ qua `Retry-After` | Vi phạm rate limit, có thể bị chặn lâu hơn. | Dùng max(backoff, server minimum). |
| Cắt Retry-After 10 phút còn 30 giây | Gửi sớm hơn máy chủ cho phép. | Defer và persist thời điểm chờ. |
| Không có jitter | Nhiều thiết bị retry đồng loạt. | Jitter trong backoff. |
| Không có max attempts/elapsed budget | Vòng retry vô hạn, hao pin. | Ngân sách theo use case. |
| Repository retry nhiều lần trong mỗi WorkManager retry | Số request nhân lên ngoài dự kiến. | Một chủ sở hữu retry và ngân sách tổng. |
| WorkManager `Result.success()` bị hiểu là server ACK | Báo “Đã đồng bộ” sai. | Phân biệt WorkRequest xong và mutation ACK. |
| Worker restart tạo lại mutation/key | Tạo ghi chú trùng. | Room outbox và idempotency key persisted. |
| Mark cả batch thành công khi một item thành công | Mất item chưa đồng bộ. | ACK theo mutation. |
| Worker chạy trước `nextEligibleAtMillis` | Vi phạm Retry-After dù có scheduling. | Kiểm tra eligibility tại lúc gửi. |
| UI gọi HTTP trực tiếp khi recompose | Request trùng và logic khó test. | Repository/use case + ViewModel/StateFlow. |
| Nuốt `CancellationException` | Coroutine tiếp tục làm việc sau khi bị hủy. | Ném lại cancellation. |
| Log raw auth token/payload nhạy cảm | Rò rỉ thông tin người dùng. | Redact logs và giới hạn telemetry. |

## 23. Checklist triển khai trước khi phát hành

- [ ] Endpoint đã được phân loại theo **hợp đồng nghiệp vụ**, không chỉ HTTP method.
- [ ] Request unsafe không được tự retry khi kết quả bất định.
- [ ] Có idempotency contract server thật nếu retry POST có side effect.
- [ ] Key ổn định qua retry, process death và worker restart.
- [ ] Payload gắn key không bị đổi trong lúc retry.
- [ ] Đã xử lý `400`/`401`/`403`/`404`/`409`/`412`/`422` phù hợp.
- [ ] `408`/`429`/`500`/`502`/`503`/`504` chỉ retry khi replay an toàn và còn ngân sách.
- [ ] Timeout sau khi gửi request được coi là **kết quả có thể chưa rõ**.
- [ ] Lỗi TLS/certificate không bị xử lý bằng cách tắt kiểm tra bảo mật.
- [ ] Retry có backoff, jitter, max attempts và giới hạn thời gian.
- [ ] `Retry-After` (delta seconds/HTTP date) được phân tích, không bị cắt thấp hơn yêu cầu server.
- [ ] Nếu cần defer, trạng thái `nextEligibleAt` được persist và kiểm tra trước mỗi lần gửi.
- [ ] Không có retry lồng nhau không kiểm soát giữa client/repository/WorkManager.
- [ ] WorkManager có constraints phù hợp và unique work nếu cần.
- [ ] Outbox được ghi cùng dữ liệu cục bộ trong một transaction Room.
- [ ] ACK được đánh dấu theo mutation/revision, không ghi đè bản mới bằng kết quả cũ.
- [ ] Có lộ trình auth lại, xử lý conflict và đối soát kết quả không rõ.
- [ ] `CancellationException` được truyền lên.
- [ ] UI hiển thị “Đã lưu trên thiết bị” khác “Đã đồng bộ server”.
- [ ] Có test policy theo bảng trạng thái và test coroutine thời gian ảo.
- [ ] Có test worker restart, offline/online, 429/503, lỗi TLS và server duplicate protection.
- [ ] Metrics không ghi token/payload nhạy cảm, có theo dõi số lượt và lý do dừng.
- [ ] Chiến lược retry đã được rà soát theo đúng API và rủi ro của sản phẩm trước khi phát hành Google Play.

## 24. Tài liệu tham khảo chính thức

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): safe/idempotent methods, HTTP status codes và `Retry-After`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `429 Too Many Requests`.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): tách UI/data/repository.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn sự thật cục bộ và đồng bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền bền vững.
- [Android Developers — WorkManager: Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): constraints, backoff, unique work.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): database, transaction và Flow.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel và UI state.
- [Kotlin Coroutines — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): `CancellationException` và `delay`.
- [Kotlin Coroutines — Testing](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): test thời gian ảo.
- [OkHttp — Recipes](https://square.github.io/okhttp/recipes/): cấu hình request và xử lý response.
- [Retrofit — API declaration](https://square.github.io/retrofit/): ánh xạ HTTP service vào Kotlin interfaces.

**Ghi nhớ:** Một retry policy đúng **không chỉ chọn delay**. Nó phải trả lời **lỗi có thể phục hồi không**, **gửi lại có an toàn không**, **server yêu cầu chờ bao lâu**, **ngân sách còn bao nhiêu** và **điều gì xảy ra nếu app bị dừng**. Với Android offline-first, hãy giữ dữ liệu đã lưu trong Room, lưu mutation/key bền vững, cho WorkManager xử lý việc nền, và để Compose nhận trạng thái chính xác từ ViewModel. Chỉ báo “đã đồng bộ” khi có ACK phù hợp; với thao tác ghi không an toàn có kết quả bất định, **đối soát trước khi thử lại**.
