# Xây hợp đồng máy chủ giả cho các tình huống lỗi cần kiểm tra

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **hợp đồng API** (*API contract*) với **máy chủ giả** (*mock server*) và dữ liệu giả chỉ trả về một danh sách thành công.
2. Mô tả chính xác **method, path, header, request body, HTTP status, response body, thời điểm phản hồi** và quy tắc retry cho một API ghi chú Android.
3. Xây dựng **ma trận lỗi có thể tái hiện**: 400/401/403/404/409/412/422/429/500/503, ngắt kết nối, timeout, JSON hỏng và dữ liệu thành công nhưng thiếu trường.
4. Sử dụng **OkHttp MockWebServer** cùng **Retrofit** trong kiểm thử Kotlin để điều khiển response mà không phải phụ thuộc máy chủ thật.
5. Kiểm tra cách **Repository, ViewModel, StateFlow, Jetpack Compose, Room và WorkManager** phản ứng với từng nhóm lỗi, nhất là khi người dùng đang ngoại tuyến.
6. Viết test có **assertion cho request** và kết quả xử lý nghiệp vụ, tránh những bài test chỉ kiểm tra một mã HTTP rồi kết luận ứng dụng đã đúng.
7. Tổ chức fixture và kịch bản đủ ổn định để chạy lặp lại trên CI trước khi kiểm thử thiết bị, đo hiệu năng và phát hành qua Google Play.

## 1. Bối cảnh: máy chủ giả phải tạo được lỗi, không chỉ trả 200

Giả sử nhóm đang xây dựng ứng dụng sổ tay Android. Màn hình ghi chú viết bằng **Jetpack Compose**; **ViewModel** quản lý UI state; **Room** lưu ghi chú và phiên bản dữ liệu; **WorkManager** đồng bộ thay đổi đang chờ khi có mạng.

Trong giai đoạn đầu, backend chưa hoàn thiện. Nhóm Android sử dụng máy chủ giả để kiểm thử:

- Tải danh sách ghi chú.
- Mở chi tiết ghi chú theo ID.
- Sửa ghi chú có kiểm soát phiên bản.
- Đồng bộ những thay đổi đã lưu trong Room.
- Hiển thị trạng thái đang tải, danh sách rỗng, lỗi và nút **Thử lại**.

Nếu máy chủ giả luôn trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"title":"Ôn Kotlin","body":"Flow và Compose","revision":7}
```

thì bạn chỉ đang kiểm tra **happy path**. Giao diện có thể trông đúng trong demo nhưng vẫn mắc lỗi khi API trả 401, dữ liệu xung đột, máy chủ quá tải hoặc JSON không hợp lệ.

**Hợp đồng máy chủ giả tốt không phải danh sách response tùy hứng.** Nó mô tả có thể kiểm chứng được: *với request X và điều kiện Y, máy chủ trả status Z, header H, body B hoặc xảy ra lỗi transport T; phía client phải phản ứng thế nào*.

### Hai mức hợp đồng cần thống nhất

| Mức | Điều cần xác định | Ví dụ |
| --- | --- | --- |
| **HTTP / wire contract** | Method, URI, header, JSON schema, HTTP code, thời gian/chính sách lỗi | `PUT /v1/notes/42` với `If-Match: "v7"` trả 412 khi revision không còn khớp. |
| **Client behavior contract** | Cách ứng dụng phân loại lỗi, giữ cache, phản hồi UI, retry và bảo toàn dữ liệu | Khi 412, giữ bản sửa cục bộ và mở luồng xử lý xung đột; không âm thầm ghi đè. |

Một bài kiểm thử mạnh nên xác nhận **cả hai**. Việc MockWebServer trả đúng 412 không chứng minh ViewModel đã giữ nội dung người dùng.

## 2. Chốt phạm vi API minh họa trước khi dựng fixture

Bài sử dụng một API **giả định**, không khẳng định đó là API công khai của dịch vụ nào. Domain `api.notes.example` chỉ để minh họa; trong test, URL thật được thay bằng `MockWebServer.url("/")`.

| Chức năng | Method/path | Thành công | Điều kiện lỗi chính |
| --- | --- | --- | --- |
| Danh sách | `GET /v1/notes` | 200 với `{"items":[...]}`, danh sách có thể rỗng | 401, 429, 503, timeout |
| Chi tiết | `GET /v1/notes/{noteId}` | 200 với object ghi chú | 401, 403, 404, 500, body lỗi schema |
| Tạo ghi chú | `POST /v1/notes` | 201 với ghi chú mới | 400, 401, 422, 429, mất kết nối sau khi server xử lý |
| Cập nhật | `PUT /v1/notes/{noteId}` | 200 với revision mới | 403, 409, 412, 422, 503 |
| Đồng bộ | `POST /v1/sync` | 200 với kết quả được xác nhận | 401, 409, 429, 503, disconnect |

Đặt quy tắc chung:

- **Request/response JSON:** `Content-Type: application/json` khi có body JSON.
- **Xác thực:** `Authorization: Bearer <access-token>` trong request cần xác thực. Test chỉ dùng token giả, không đưa token thật vào fixture hoặc log.
- **Định danh truy vết:** `X-Request-Id` trong phản hồi, không phải thông tin có thể dùng để cấp quyền.
- **Phiên bản ghi chú:** trường `revision` là số nguyên dương, dùng cùng `ETag`/`If-Match` theo quy ước API.
- **Thay đổi có thể gửi lại:** client có thể gửi `Idempotency-Key` theo hợp đồng của endpoint cần chống tạo bản ghi trùng; server phải thực sự thực thi tính idempotent, không chỉ nhận header.
- **Quyền truy cập:** server xác minh quyền theo token, account và note ID; ID trong URL không chứng minh người gọi được phép đọc.

**Không nhầm giao thức HTTP với yêu cầu sản phẩm.** Ví dụ, 401 thường chỉ ra thiếu/chưa hợp lệ thông tin xác thực; một số hệ thống cho phép refresh token rồi thử lại. 403 cho biết đã nhận diện request nhưng không được cấp quyền theo chính sách. 404 có thể được dùng để che giấu sự tồn tại của tài nguyên riêng tư. Ứng dụng phải thống nhất cách xử lý với backend.

## 3. Thiết kế phản hồi thành công rõ ràng

### 3.1. Chi tiết một ghi chú

```http
GET /v1/notes/42 HTTP/1.1
Host: api.notes.example
Authorization: Bearer <test-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v7"
X-Request-Id: req-demo-42

{
  "id": 42,
  "title": "Ôn Kotlin",
  "body": "StateFlow, Compose, Room",
  "revision": 7,
  "updatedAt": "2026-12-15T10:30:00Z"
}
```

**Bất biến của dữ liệu thành công:**

- `id` là số nguyên dương.
- `title` là chuỗi không rỗng theo yêu cầu nghiệp vụ.
- `body` có thể rỗng nếu sản phẩm cho phép.
- `revision` dương và được quản lý bởi server.
- `updatedAt` là thời điểm UTC theo định dạng ISO 8601/RFC 3339 mà contract đã chọn.
- `ETag` là opaque validator của representation; ở ví dụ này nó được quy ước là `"v7"` nhưng client nên xử lý nó như một giá trị không tự ý sửa.

### 3.2. Danh sách rỗng vẫn là thành công

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[]}
```

Đây là **200 với danh sách thật sự rỗng**, không phải 404 hay 503. Ở Compose, ViewModel có thể phát `Empty` sau khi Repository nhận và xác minh response hợp lệ.

Nếu sau này thêm phân trang, phải mô tả rõ ý nghĩa `items`, cursor và `hasMore`. Không tự coi một trang rỗng là lỗi, hoặc coi một trang rỗng là toàn bộ database rỗng nếu contract phân trang cho phép kết quả như vậy.

### 3.3. Cập nhật ghi chú bằng phiên bản

```http
PUT /v1/notes/42 HTTP/1.1
Authorization: Bearer <test-token>
Content-Type: application/json
If-Match: "v7"

{"title":"Ôn Kotlin nâng cao","body":"Flow và coroutine"}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v8"

{"id":42,"title":"Ôn Kotlin nâng cao","body":"Flow và coroutine","revision":8}
```

Bài này chọn **If-Match/ETag** cho kiểm soát ghi đè. Khi server đã lên `"v8"` mà client vẫn gửi `If-Match: "v7"`, status phù hợp là **412 Precondition Failed**. **409 Conflict** được dùng cho một dạng xung đột nghiệp vụ khác, không lẫn với điều kiện `If-Match`.

## 4. Chuẩn hóa error body mà client đọc được

Một body lỗi được thỏa thuận có thể là:

```json
{
  "error": {
    "code": "NOTE_VERSION_CONFLICT",
    "message": "Bản ghi đã được thay đổi trên thiết bị khác.",
    "requestId": "req-demo-43",
    "fields": {}
  }
}
```

Các trường được hợp đồng hóa:

| Trường | Kiểu | Vai trò |
| --- | --- | --- |
| `error.code` | string, bắt buộc | Mã máy có thể phân loại ổn định, không phụ thuộc ngôn ngữ. |
| `error.message` | string, có thể thiếu | Thông tin chẩn đoán ở mức an toàn; **không mặc định đưa nguyên văn lên UI**. |
| `error.requestId` | string, có thể thiếu | Ghép log client/backend khi cần điều tra. |
| `error.fields` | object, có thể thiếu | Lỗi hợp lệ dữ liệu gắn với trường form, ví dụ `title`. |

**Ví dụ 422 cho một biểu mẫu:**

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json
X-Request-Id: req-form-77

{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Dữ liệu không hợp lệ.",
    "requestId": "req-form-77",
    "fields": {
      "title": "Tiêu đề không được để trống."
    }
  }
}
```

**Ví dụ 401 cho phiên cần xác thực:**

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
WWW-Authenticate: Bearer

{
  "error": {
    "code": "AUTH_REQUIRED",
    "message": "Cần xác thực để tiếp tục.",
    "requestId": "req-auth-11"
  }
}
```

Theo HTTP, **401 Unauthorized** liên quan xác thực và có quy tắc về `WWW-Authenticate`; còn **403 Forbidden** thường biểu thị bị từ chối quyền. Tên các mã lỗi máy như `AUTH_REQUIRED` và `VALIDATION_FAILED` là **quy ước ví dụ của backend**, không phải tên do Android tự cung cấp.

### Trường hợp error body không theo hợp đồng

Máy chủ lỗi có thể trả HTML, JSON hỏng, body rỗng hoặc một mã lỗi mới mà app chưa biết. Phía Android phải **có đường fallback**: không crash vì `error.code` null, không hiển thị stack trace, và không coi response 500 là thành công chỉ vì parse error body thất bại.

Có thể sử dụng chuẩn `application/problem+json` (Problem Details for HTTP APIs) thay schema tự thiết kế; nếu chọn chuẩn này, cả backend và client phải nhất quán. Bài dùng schema `error.code` đơn giản để tập trung vào dựng mock contract.

## 5. Ma trận các tình huống HTTP cần kiểm thử

| Trường hợp | Request minh họa | Response/điều kiện | Hành vi Android phải kiểm tra |
| --- | --- | --- | --- |
| **400 Bad Request** | `GET` với tham số sai quy ước | 400 + `INVALID_ARGUMENT` | Sửa request/không retry y nguyên vô hạn. |
| **401 Unauthorized** | Token hết hạn | 401 + `AUTH_REQUIRED` | Điều phối refresh token hoặc đăng nhập lại; tránh retry vô hạn. |
| **403 Forbidden** | Tài khoản không có quyền xem note 42 | 403 + `ACCESS_DENIED` | Không hiển thị dữ liệu riêng tư; không lặp request y nguyên. |
| **404 Not Found** | Note không tồn tại hoặc bị ẩn | 404 + `NOTE_NOT_FOUND` | Hiển thị không tìm thấy; không coi là mất Internet. |
| **409 Conflict** | Một yêu cầu ghi vi phạm quy tắc nghiệp vụ | 409 + `NOTE_EDIT_LOCKED` | Giữ bản sửa, hiển thị hướng xử lý xung đột. |
| **412 Precondition Failed** | `If-Match` cũ | 412 + `NOTE_VERSION_CONFLICT` | Không ghi đè bản mới; tải revision hoặc mở giao diện hợp nhất. |
| **422 Unprocessable Content** | Tiêu đề rỗng | 422 + `VALIDATION_FAILED` | Hiện lỗi cạnh trường; giữ nội dung form. |
| **429 Too Many Requests** | Quá giới hạn tần suất | 429 + `Retry-After` | Tạm chờ, giới hạn retry, giải thích cho người dùng. |
| **500 Internal Server Error** | Lỗi backend | 500 + `SERVER_ERROR` hoặc body khác | Giữ cache Room; cho thử lại an toàn nếu thao tác cho phép. |
| **503 Service Unavailable** | Backend bảo trì/quá tải | 503 + `Retry-After` tùy server | Backoff, không xóa ghi chú cục bộ. |
| **200 nhưng JSON hỏng** | Đọc note | Status 200, payload không parse được | Báo lỗi hợp đồng/parser, không coi là Empty. |
| **200 thiếu trường bắt buộc** | Đọc note | `{"id":42}` | Báo lỗi dữ liệu/protocol, không tạo ghi chú với field giả. |
| **Ngắt kết nối** | Bất kỳ request | Không có HTTP response | Xử lý IOException; không giả lập status 500. |
| **Timeout** | Server không phản hồi kịp | Không có HTTP response | Tránh spinner vô hạn; giữ dữ liệu local, retry có kiểm soát. |
| **200, danh sách rỗng** | GET danh sách | `{"items":[]}` | Phát Empty **nếu** đó là kết quả thành công hợp lệ. |

**Nhớ:** **status code** và **error code** là hai lớp khác nhau. Phía client nên ưu tiên HTTP status để quyết định nhóm hành vi, rồi dùng error code có contract để đưa ra xử lý cụ thể; không phụ thuộc vào việc `message` có từ ngữ nào.

## 6. Mô tả hợp đồng bằng OpenAPI trước khi viết mock

Một phần mô tả tối giản theo OpenAPI 3.1 có thể là:

```yaml
openapi: 3.1.0
info:
  title: Notebook API (example)
  version: "1.0"
servers:
  - url: https://api.notes.example
paths:
  /v1/notes/{noteId}:
    parameters:
      - name: noteId
        in: path
        required: true
        schema:
          type: integer
          format: int64
          minimum: 1
    get:
      operationId: getNote
      responses:
        "200":
          description: Ghi chú tồn tại và được phép đọc
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Note"
        "401":
          description: Cần xác thực
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ErrorEnvelope"
        "403":
          description: Không có quyền
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ErrorEnvelope"
        "404":
          description: Không tìm thấy ghi chú
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ErrorEnvelope"
        "429":
          description: Quá giới hạn yêu cầu
          headers:
            Retry-After:
              description: Số giây hoặc HTTP-date khi có thể thử lại
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ErrorEnvelope"
        "500":
          description: Lỗi máy chủ
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ErrorEnvelope"
    put:
      operationId: updateNote
      parameters:
        - name: If-Match
          in: header
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/UpdateNote"
      responses:
        "200":
          description: Cập nhật thành công
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Note"
        "409":
          description: Xung đột nghiệp vụ
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ErrorEnvelope"
        "412":
          description: ETag không còn khớp
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ErrorEnvelope"
        "422":
          description: Dữ liệu không hợp lệ
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ErrorEnvelope"
components:
  schemas:
    Note:
      type: object
      required: [id, title, body, revision]
      properties:
        id: {type: integer, format: int64, minimum: 1}
        title: {type: string, minLength: 1}
        body: {type: string}
        revision: {type: integer, format: int64, minimum: 1}
    UpdateNote:
      type: object
      required: [title, body]
      properties:
        title: {type: string}
        body: {type: string}
    ErrorEnvelope:
      type: object
      required: [error]
      properties:
        error:
          type: object
          required: [code]
          properties:
            code: {type: string}
            message: {type: string}
            requestId: {type: string}
            fields: {type: object}
```

Đây là **trích đoạn hợp đồng**, không phải đặc tả hoàn chỉnh của toàn bộ API: tài liệu đầy đủ còn phải mô tả bảo mật `securitySchemes`, POST/sync, các header ETag/response và tình huống 503. Không giả định đoạn trên có thể đưa vào production ngay.

### Hợp đồng phải kiểm được trên cả hai phía

- **Backend**: status, header, schema và quy tắc quyền đúng tài liệu.
- **Mobile**: request tuân thủ schema và xử lý được mọi nhóm response.
- **Mock**: phát ra response phù hợp hợp đồng, bao gồm tình huống lỗi.
- **Contract test**: phát hiện thay đổi phá tương thích trước khi hai phía tích hợp.

Một mock tự viết có thể **đúng với giả định của chính nó nhưng sai với backend thật**. Vì vậy cần so sánh với OpenAPI đã thống nhất, hoặc chạy consumer/provider contract tests thích hợp; mock không thể là nguồn sự thật duy nhất.

## 7. Các lớp lỗi: HTTP, transport và dữ liệu

Ba loại lỗi cần test độc lập:

```mermaid
flowchart TD
    R["Android gửi request"] --> C{"Có HTTP response?"}
    C -->|"Không"| T["Transport failure<br/>timeout, DNS, disconnect, TLS"]
    C -->|"Có"| S{"HTTP status?"}
    S -->|"2xx"| J{"Body hợp lệ theo schema?"}
    J -->|"Có"| O["Success / Empty"]
    J -->|"Không"| P["Protocol / decoding error"]
    S -->|"4xx"| E4["Auth / permission / validation / conflict / rate limit"]
    S -->|"5xx"| E5["Server temporarily unavailable / internal error"]
```

| Loại | Có HTTP status không? | Test cần xác minh |
| --- | --- | --- |
| **HTTP 4xx/5xx** | Có | `response.code()`, header, error body, mapping lỗi |
| **Không kết nối / timeout** | Không | `IOException` hoặc subtype thích hợp, không đọc body giả |
| **2xx nhưng body sai** | Có, status có thể là 200 | JSON parser hoặc schema validation từ chối dữ liệu hỏng |

**Đừng chuyển mọi `IOException` thành “Máy chủ trả 500”.** Timeout xảy ra trước hoặc trong quá trình nhận response; client thường **không biết chắc server đã xử lý thao tác ghi hay chưa**. Với POST tạo ghi chú, điều này liên quan trực tiếp tới idempotency.

## 8. Cài đặt MockWebServer để điều khiển response trong test

**OkHttp MockWebServer** chạy một HTTP server nhẹ ngay trong tiến trình kiểm thử và cho phép bạn:

- `enqueue()` response theo thứ tự.
- Đặt status, header, body, độ trễ hoặc mô phỏng lỗi socket.
- Lấy `RecordedRequest` để xác minh method/path/header/body client đã gửi.
- Dùng `Dispatcher` để trả response theo request mà không phụ thuộc thứ tự FIFO.

Ví dụ dependency Gradle theo phiên bản **đồng bộ với OkHttp/Retrofit của dự án**, không hardcode số phiên bản để tránh xung đột:

```kotlin
dependencies {
    implementation("com.squareup.okhttp3:okhttp:<okhttp-version>")
    implementation("com.squareup.retrofit2:retrofit:<retrofit-version>")
    implementation(
        "com.squareup.retrofit2:converter-gson:<retrofit-version>"
    )

    testImplementation(
        "com.squareup.okhttp3:mockwebserver:<okhttp-version>"
    )
    testImplementation("junit:junit:<junit4-version>")
    testImplementation(
        "org.jetbrains.kotlinx:kotlinx-coroutines-test:<coroutines-version>"
    )
}
```

Các chuỗi `<...-version>` chỉ là **placeholder tài liệu**, phải thay bằng phiên bản tương thích trong version catalog/Gradle của ứng dụng. Đây là ví dụ với API MockWebServer **3.x/4.x** thường thấy; các bản major mới có thể thay đổi package và API, cần đối chiếu tài liệu phiên bản bạn cài.

**Không chạy server trong production app** chỉ để “test”. MockWebServer phù hợp với unit/integration test. Đối với flavor dùng server giả trong quá trình demo trên emulator, đó là mô hình mock backend được triển khai riêng và cần ràng buộc môi trường, không đồng nghĩa chạy JUnit server trong ứng dụng thật.

## 9. Tạo client Retrofit có thể thay base URL

Với mô hình ghi chú:

```kotlin
data class NoteWire(
    val id: Long?,
    val title: String?,
    val body: String?,
    val revision: Long?
)

data class UpdateNoteWire(
    val title: String,
    val body: String
)
```

`NoteWire` cố tình dùng các trường nullable: một JSON thành công **thiếu field** cần bị client phát hiện là lỗi hợp đồng, thay vì tự giả định giá trị hợp lệ. Với converter Gson, các giá trị null/missing vẫn cần kiểm tra trong Repository vì Kotlin nullability không phải runtime schema validator.

Định nghĩa Retrofit API:

```kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.PUT
import retrofit2.http.Path

interface NotesApi {
    @GET("v1/notes/{noteId}")
    suspend fun getNote(
        @Path("noteId") noteId: Long
    ): Response<NoteWire>

    @PUT("v1/notes/{noteId}")
    suspend fun updateNote(
        @Path("noteId") noteId: Long,
        @Header("If-Match") etag: String,
        @Body body: UpdateNoteWire
    ): Response<NoteWire>
}
```

Trong test, khởi tạo Retrofit bằng URL của MockWebServer:

```kotlin
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockWebServer
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

fun createTestApi(server: MockWebServer): NotesApi {
    val client = OkHttpClient.Builder()
        // Chỉ dùng token giả trong test; production lấy từ AuthRepository.
        .addInterceptor { chain ->
            val request = chain.request().newBuilder()
                .header("Authorization", "Bearer test-token")
                .build()
            chain.proceed(request)
        }
        // Giúp test disconnect minh bạch; production có chính sách riêng.
        .retryOnConnectionFailure(false)
        .build()

    return Retrofit.Builder()
        .baseUrl(server.url("/"))
        .client(client)
        .addConverterFactory(GsonConverterFactory.create())
        .build()
        .create(NotesApi::class.java)
}
```

**Điểm mấu chốt:** test dùng `server.url("/")`, không dùng Internet thật. Interceptor ở trên chỉ gắn **token giả** để test header Authorization; trong production phải lấy thông tin xác thực từ tầng auth phù hợp và không hardcode token. Một test độc lập phải tự cấu hình response và dữ liệu, không dựa trên trạng thái/port/queue từ test khác.

### Đừng nhầm body lỗi với body thành công

Vì method trả `Response<NoteWire>`:

- Với **2xx**, dữ liệu thành công được đọc qua `response.body()` và vẫn cần kiểm tra trường.
- Với **4xx/5xx**, `response.body()` thường null; đọc `response.errorBody()` nếu cần parse schema lỗi.
- Với **transport error**, lời gọi suspend có thể **ném IOException**; thường không có đối tượng Response.
- Với JSON thành công sai cấu trúc, converter có thể ném lỗi parse hoặc tạo object thiếu giá trị; cần kiểm tra cả hai.

## 10. MockResponse: viết fixture lỗi chính xác

### 10.1. Phản hồi 200 thành công

```kotlin
import okhttp3.mockwebserver.MockResponse

fun successNote42(): MockResponse =
    MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setHeader("ETag", "\"v7\"")
        .setBody(
            """
            {
              "id": 42,
              "title": "Ôn Kotlin",
              "body": "Compose và Room",
              "revision": 7
            }
            """.trimIndent()
        )
```

### 10.2. Phản hồi lỗi 422

```kotlin
fun invalidTitle(): MockResponse =
    MockResponse()
        .setResponseCode(422)
        .setHeader("Content-Type", "application/json")
        .setBody(
            """
            {
              "error": {
                "code": "VALIDATION_FAILED",
                "message": "Dữ liệu không hợp lệ.",
                "fields": {
                  "title": "Tiêu đề không được để trống."
                }
              }
            }
            """.trimIndent()
        )
```

### 10.3. Phản hồi 429 với Retry-After

```kotlin
fun rateLimited(): MockResponse =
    MockResponse()
        .setResponseCode(429)
        .setHeader("Content-Type", "application/json")
        .setHeader("Retry-After", "30")
        .setBody(
            """
            {
              "error": {
                "code": "RATE_LIMITED",
                "message": "Hãy thử lại sau."
              }
            }
            """.trimIndent()
        )
```

Ở đây `Retry-After: 30` nghĩa là **30 giây**. Theo HTTP, `Retry-After` cũng có thể là **ngày giờ theo định dạng HTTP-date**; parser client không nên coi mọi giá trị đều là số mili giây.

### 10.4. 503, 200 sai JSON và socket disconnect

```kotlin
import okhttp3.mockwebserver.SocketPolicy

val maintenance = MockResponse()
    .setResponseCode(503)
    .setHeader("Retry-After", "60")
    .setHeader("Content-Type", "application/json")
    .setBody(
        """{"error":{"code":"SERVICE_UNAVAILABLE"}}"""
    )

val malformedJson = MockResponse()
    .setResponseCode(200)
    .setHeader("Content-Type", "application/json")
    .setBody("""{"id":42,"title":""")

val disconnect = MockResponse()
    .setSocketPolicy(SocketPolicy.DISCONNECT_AT_START)
```

**Đây là ba kịch bản riêng**, không được gộp thành một request hay suy ra cùng nguyên nhân. `malformedJson` kiểm parser, còn `disconnect` kiểm đường transport không có HTTP response.

### Kịch bản timeout

Có thể mô phỏng response đến muộn hơn timeout cấu hình của **test client**:

```kotlin
import java.util.concurrent.TimeUnit

val slowHeaders = MockResponse()
    .setResponseCode(200)
    .setHeadersDelay(2, TimeUnit.SECONDS)
    .setHeader("Content-Type", "application/json")
    .setBody("""{"id":42,"title":"Chậm","body":"","revision":7}""")
```

Nếu test client được cấu hình `callTimeout(250, TimeUnit.MILLISECONDS)` (hoặc read timeout phù hợp), request có thể thất bại do timeout trước khi nhận đủ response. **Không dùng các giá trị timeout rất ngắn trong production chỉ vì test cần lỗi nhanh**. Test timeout và test 503 nên tách riêng, tránh tình huống retry tự động làm một request đọc nhiều fixture.

## 11. Kiểm tra request, không chỉ kiểm response

MockWebServer có thể đọc yêu cầu đã gửi:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import java.util.concurrent.TimeUnit

server.enqueue(successNote42())

val response = api.getNote(42L)

assertTrue(response.isSuccessful)
assertEquals(42L, response.body()?.id)

val request = requireNotNull(
    server.takeRequest(1, TimeUnit.SECONDS)
)

assertEquals("GET", request.method)
assertEquals("/v1/notes/42", request.path)
```

Với request cập nhật:

```kotlin
server.enqueue(successNote42())

api.updateNote(
    noteId = 42L,
    etag = "\"v7\"",
    body = UpdateNoteWire(
        title = "Ôn Kotlin",
        body = "Flow và Room"
    )
)

val sent = requireNotNull(
    server.takeRequest(1, TimeUnit.SECONDS)
)

assertEquals("PUT", sent.method)
assertEquals("/v1/notes/42", sent.path)
assertEquals("\"v7\"", sent.getHeader("If-Match"))
assertTrue(sent.body.readUtf8().contains("Ôn Kotlin"))
```

Đoạn cuối chỉ kiểm tra **một phần** request body cho mục đích minh họa. Contract test nghiêm túc cần parse body JSON rồi so sánh cấu trúc, không phụ thuộc thứ tự trường trong JSON. Cũng nên kiểm `Content-Type`, Authorization được gắn đúng bằng token **giả**, và Idempotency-Key khi endpoint yêu cầu.

**Đừng đưa access token thật, mật khẩu hoặc nội dung ghi chú nhạy cảm vào snapshot của test.**

## 12. Dùng Dispatcher để tạo mock theo request thay vì theo thứ tự

`server.enqueue()` thích hợp khi một test chỉ gửi một request, hoặc thứ tự request đã được kiểm soát. Nhưng một màn hình có thể gọi nhiều API song song, và thứ tự hoàn thành thay đổi giữa các lần chạy.

Nếu bạn xếp fixture theo FIFO:

```text
1. 401 cho GET /v1/notes/42
2. 200 cho GET /v1/profile
```

mà request profile đến trước, test có thể nhận nhầm response. Khi cần điều khiển theo method/path, dùng `Dispatcher`:

```kotlin
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest

fun configureScenarioServer(server: MockWebServer) {
    server.dispatcher = object : Dispatcher() {
        override fun dispatch(
            request: RecordedRequest
        ): MockResponse {
            return when {
                request.method == "GET" &&
                    request.path == "/v1/notes/42" ->
                    successNote42()

                request.method == "PUT" &&
                    request.path == "/v1/notes/42" &&
                    request.getHeader("If-Match") == "\"v7\"" ->
                    MockResponse()
                        .setResponseCode(200)
                        .setHeader("Content-Type", "application/json")
                        .setBody(
                            """{"id":42,"title":"Đã sửa","body":"Nội dung","revision":8}"""
                        )

                request.method == "PUT" &&
                    request.path == "/v1/notes/42" ->
                    MockResponse()
                        .setResponseCode(412)
                        .setHeader("Content-Type", "application/json")
                        .setBody(
                            """{"error":{"code":"NOTE_VERSION_CONFLICT"}}"""
                        )

                else ->
                    MockResponse()
                        .setResponseCode(404)
                        .setHeader("Content-Type", "application/json")
                        .setBody(
                            """{"error":{"code":"UNKNOWN_ROUTE"}}"""
                        )
            }
        }
    }
}
```

Ưu điểm: request khác path không “ăn” nhầm fixture. Nhưng Dispatcher vẫn cần kiểm tra **method, path, header và body hợp lệ** theo contract; ví dụ trên chỉ minh họa nhánh của một note ID.

**Chính sách test:** một test nên sở hữu `MockWebServer` riêng, chạy với bộ fixture riêng. Không dùng một biến trạng thái toàn cục của mock chung cho các test chạy song song nếu không có đồng bộ và reset rõ ràng.

## 13. Chuyển HTTP response thành kết quả nghiệp vụ có kiểu

Nếu Repository chỉ phát `"Có lỗi"` cho mọi tình huống, UI không thể biết lúc nào nên mời người dùng đăng nhập, lúc nào nên mở biểu mẫu sửa, lúc nào có thể thử lại.

Một mô hình kết quả đọc ghi chú:

```kotlin
data class NoteData(
    val id: Long,
    val title: String,
    val body: String,
    val revision: Long
)

sealed interface LoadNoteResult {
    data class Success(val note: NoteData) : LoadNoteResult
    data object AuthenticationRequired : LoadNoteResult
    data object AccessDenied : LoadNoteResult
    data object NotFound : LoadNoteResult

    data class RetryableHttpError(
        val statusCode: Int,
        val retryAfterHeader: String?
    ) : LoadNoteResult

    data class OtherHttpError(
        val statusCode: Int
    ) : LoadNoteResult

    data object ConnectionFailure : LoadNoteResult
    data object InvalidServerData : LoadNoteResult
}
```

Lớp `LoadNoteResult` là kết quả đã **được chuẩn hóa** sau khi giao tiếp HTTP, không phải model cho một màn hình cụ thể. ViewModel sẽ chuyển nó sang các trạng thái UI khác nhau.

### Ví dụ Repository dùng Retrofit

```kotlin
import com.google.gson.JsonParseException
import com.google.gson.stream.MalformedJsonException
import kotlinx.coroutines.CancellationException
import java.io.IOException

class RemoteNotesRepository(
    private val api: NotesApi
) {
    suspend fun loadNote(noteId: Long): LoadNoteResult {
        return try {
            val response = api.getNote(noteId)

            if (!response.isSuccessful) {
                when (response.code()) {
                    401 -> LoadNoteResult.AuthenticationRequired
                    403 -> LoadNoteResult.AccessDenied
                    404 -> LoadNoteResult.NotFound

                    429, 503 -> LoadNoteResult.RetryableHttpError(
                        statusCode = response.code(),
                        retryAfterHeader = response.headers()["Retry-After"]
                    )

                    in 500..599 -> LoadNoteResult.RetryableHttpError(
                        statusCode = response.code(),
                        retryAfterHeader = response.headers()["Retry-After"]
                    )

                    else -> LoadNoteResult.OtherHttpError(
                        statusCode = response.code()
                    )
                }
            } else {
                val wire = response.body()

                // Validate thay vì tin một 200 mặc nhiên hợp lệ.
                val title = wire?.title
                val body = wire?.body
                val revision = wire?.revision

                if (
                    wire == null ||
                    wire.id != noteId ||
                    title.isNullOrBlank() ||
                    body == null ||
                    revision == null ||
                    revision <= 0L
                ) {
                    LoadNoteResult.InvalidServerData
                } else {
                    LoadNoteResult.Success(
                        NoteData(
                            id = noteId,
                            title = title,
                            body = body,
                            revision = revision
                        )
                    )
                }
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (parse: JsonParseException) {
            LoadNoteResult.InvalidServerData
        } catch (parse: MalformedJsonException) {
            LoadNoteResult.InvalidServerData
        } catch (network: IOException) {
            LoadNoteResult.ConnectionFailure
        }
    }
}
```

**Giới hạn có chủ đích của ví dụ:**

- Các tình huống 400/409/412/422 khi cập nhật ghi chú cần một phương thức **`updateNote()`** với nhánh phân loại riêng, không ép tất cả vào `loadNote()` vốn chỉ đọc.
- Lỗi parse có thể xuất hiện dưới các exception khác nhau tùy converter/cấu hình; cần test converter thực tế, kể cả body null và lỗi JSON trường hợp biên.
- Bài chưa parse `error.code` vì việc này cần DTO lỗi riêng và chiến lược khi body hỏng. Tuy nhiên status HTTP vẫn cho phép phân loại an toàn.
- `RetryableHttpError` nghĩa là **có thể cân nhắc thử lại**, không phải chỉ thị retry ngay và vô hạn. Với các thao tác ghi, phải xác nhận tính idempotent.
- `IOException` có thể bao gồm timeout, mất mạng và lỗi đọc socket. Nếu UX cần thông điệp cụ thể hơn, có thể phân subtype, nhưng đừng đưa tên exception kỹ thuật lên UI.

### Lỗi request và lỗi hợp đồng có giống nhau không?

**Không.** Nếu backend trả **HTTP 200 với `revision` thiếu**, việc thử lại có thể tình cờ lấy được dữ liệu mới, nhưng lỗi gốc là **vi phạm hợp đồng**. Test nên ghi nhận rõ tình huống để backend và mobile cùng sửa. Đừng mặc định lấy `revision=0` rồi tiếp tục gửi `If-Match` sai.

## 14. Xử lý 409 và 412 khi cập nhật: phải giữ bản sửa người dùng

Để kiểm tra tình huống thay đổi đồng thời, định nghĩa chính sách hai loại conflict:

| Status | Khi nào dùng trong ví dụ | Ứng dụng phải làm gì |
| --- | --- | --- |
| **409 Conflict** | Ghi chú bị khóa chỉnh sửa theo một quy tắc nghiệp vụ | Giữ bản sửa, giải thích trạng thái, đề xuất thao tác phù hợp |
| **412 Precondition Failed** | ETag từ `If-Match` đã cũ | Giữ bản sửa và phiên bản cũ; tải phiên bản mới, cho người dùng hợp nhất hoặc chọn cách giải quyết được phép |

Fixture 412:

```kotlin
fun revisionMismatch(): MockResponse =
    MockResponse()
        .setResponseCode(412)
        .setHeader("Content-Type", "application/json")
        .setBody(
            """
            {
              "error": {
                "code": "NOTE_VERSION_CONFLICT",
                "message": "Phiên bản ghi chú đã thay đổi.",
                "requestId": "req-conflict-12"
              }
            }
            """.trimIndent()
        )
```

Chuỗi tình huống:

```mermaid
sequenceDiagram
    participant A as Android (bản v7)
    participant M as Mock Server (bản v8)
    participant VM as ViewModel
    participant DB as Room

    A->>M: PUT /v1/notes/42, If-Match v7
    M-->>A: 412 NOTE_VERSION_CONFLICT
    A->>VM: UpdateResult.Conflict
    VM->>DB: Giữ bản sửa đang chờ / nháp
    VM-->>A: Hiển thị xử lý xung đột
    Note over A: Không ghi đè server v8 tự động
```

Không nên khi gặp 412 **bỏ `If-Match` rồi gửi lại ngay**: hành vi đó có thể làm mất thay đổi mới của thiết bị khác. Nếu sản phẩm cho phép “ghi đè”, nó phải là hành động có thông tin và quyền phù hợp, không phải workaround âm thầm của HTTP client.

### Khi nào nên kiểm thử ETag chính xác?

MockWebServer nên ghi lại request và kiểm tra:

```kotlin
val sent = requireNotNull(
    server.takeRequest(1, TimeUnit.SECONDS)
)

assertEquals("PUT", sent.method)
assertEquals("\"v7\"", sent.getHeader("If-Match"))
```

Nếu client gửi `If-Match` thiếu dấu ngoặc kép so với contract ETag, test phải thất bại. Nếu lựa chọn là sử dụng revision trong body thay vì ETag, thì **cả hai phía phải thống nhất một cơ chế duy nhất** hoặc mô tả rõ tương tác giữa chúng.

## 15. Thiết kế retry theo lỗi, không theo cảm tính

Không phải mọi lỗi đều nên retry; ngay cả lỗi **có thể retry** cũng cần chính sách giới hạn.

| Tình huống | Có nên tự retry? | Lưu ý |
| --- | --- | --- |
| 400 / 422 do request không hợp lệ | **Không**, trừ khi dữ liệu đã được sửa | Phải thay request, không gửi lại y nguyên |
| 401 | Theo luồng refresh/auth có giới hạn | Không lặp refresh token vô hạn; chặn khi đăng xuất |
| 403 | Thường **không** | Cần quyền khác, không phải chờ một chút |
| 404 | Thường **không** | Không có note theo ngữ cảnh request |
| 409 / 412 | **Không tự ghi đè** | Cần giải quyết xung đột |
| 429 | Có thể **sau** khoảng chờ thích hợp | Tôn trọng Retry-After, giới hạn retry |
| 500 / 502 / 503 / 504 | Có thể với request an toàn/idempotent | Backoff, giới hạn số lượt, tránh tải máy chủ |
| Timeout / disconnect trên GET | Có thể | Không có HTTP status; giới hạn retry và báo lỗi nếu quá lâu |
| Timeout / disconnect trên POST | **Phải thận trọng** | Server có thể đã tạo ghi chú; cần idempotency/reconciliation |
| 2xx + body sai schema | Không nên coi như lỗi mạng thường | Ghi nhận lỗi hợp đồng và fallback an toàn |

### Retry-After là gì?

`Retry-After` có thể là:

- **Số giây**: `Retry-After: 30` nghĩa là chờ khoảng 30 giây.
- **HTTP-date**: thời điểm mà server khuyến nghị thử lại.

Một parser cần kiểm tra định dạng, giá trị âm/quá lớn, clock skew và chính sách giới hạn. Không lấy trực tiếp header do bên ngoài gửi rồi ngủ tùy ý một khoảng không giới hạn trong UI coroutine.

**WorkManager backoff không tự động bảo đảm tôn trọng Retry-After chính xác.** Nếu backend yêu cầu khoảng chờ cụ thể, tầng đồng bộ cần chính sách scheduling tương ứng; tối thiểu không retry nhanh hơn điều kiện đã thỏa thuận khi có thể thực hiện.

### Mất kết nối trên POST: tại sao nguy hiểm?

Giả sử ứng dụng gửi:

```http
POST /v1/notes HTTP/1.1
Idempotency-Key: create-req-abc123
Content-Type: application/json

{"title":"Ôn Kotlin","body":"Flow"}
```

Server có thể **đã tạo note 42**, nhưng kết nối bị ngắt **trước khi client nhận 201**. Nếu client tạo key mới và gửi lại, server có thể tạo **note 43** trùng.

Một hợp đồng idempotency cần xác định:

1. Client tái sử dụng **cùng Idempotency-Key** cho **cùng thao tác nghiệp vụ** khi retry.
2. Server lưu và nhận ra key đã xử lý, trả cùng kết quả hoặc kết quả tương đương theo quy ước.
3. Key không được tái sử dụng cho payload khác mà không có quy tắc xử lý.
4. Phạm vi key theo account/endpoint và thời gian lưu key trên server phải được ghi trong hợp đồng.
5. Khi không biết chắc trạng thái của request, client có đường **đối soát** thay vì tự tạo mới vô hạn.

**Chỉ thêm header Idempotency-Key vào mock không đủ:** test cần xác nhận backend/mock thực sự xử lý **hai request cùng key** theo hợp đồng. Với `PUT` tới một resource xác định, HTTP mang ý nghĩa idempotent ở mức phương thức; nhưng việc sử dụng `If-Match` và xử lý revision vẫn cần kiểm thử.

## 16. Kết nối với Room: lỗi server không được xóa cache hợp lệ

Một ứng dụng offline-first có thể đọc ghi chú từ Room trong lúc vẫn cố làm mới dữ liệu từ mạng.

```mermaid
flowchart LR
    API["Máy chủ thật / MockWebServer"] --> REM["Remote data source"]
    REM --> REPO["NotesRepository"]
    REPO --> ROOM["Room: nguồn dữ liệu trên máy"]
    ROOM --> DAO["DAO Flow"]
    DAO --> VM["ViewModel / StateFlow"]
    VM --> UI["Compose: Loading / Empty / Content / Error"]
    WM["WorkManager: sync pending"] --> REPO
```

Khi người dùng đang có **3 ghi chú cục bộ** và API trả **503**:

- Không xóa ba ghi chú.
- Không thay toàn màn hình bằng “Chưa có ghi chú”.
- Hiển thị **Content** với danh sách cũ và một cảnh báo “Không thể cập nhật, đang dùng dữ liệu đã lưu”.
- Cung cấp nút Thử lại hoặc chính sách refresh thích hợp.
- Nếu các ghi chú có thay đổi đang chờ gửi, giữ trạng thái `pendingSync` trong Room.

Nếu Room rỗng, nhưng API chưa phản hồi, UI vẫn chưa thể xác nhận danh sách server trống. **Empty** chỉ xuất hiện sau khi nguồn dữ liệu đủ điều kiện xác định kết quả thành công rỗng. Quy tắc cụ thể phải phân biệt trạng thái **“chưa đồng bộ lần nào”** và **“đã đồng bộ thành công với 0 bản ghi”**.

### Mô hình trạng thái UI

```kotlin
data class NoteSummaryUi(
    val id: Long,
    val title: String
)

sealed interface NotesScreenState {
    data object Loading : NotesScreenState
    data object Empty : NotesScreenState

    data class Content(
        val notes: List<NoteSummaryUi>,
        val isRefreshing: Boolean = false,
        val warning: String? = null
    ) : NotesScreenState

    data class BlockingError(
        val message: String
    ) : NotesScreenState
}
```

Đây là UI state riêng của màn hình danh sách, khác `LoadNoteResult` (kết quả remote) ở mục 13.

Một phương thức refresh có thể nhận `LoadNoteResult`, cập nhật Room khi thành công và giữ cache khi lỗi. ViewModel nên quan sát Room bằng Flow/StateFlow để nhận cập nhật từ WorkManager, thay vì chỉ giữ một snapshot trong RAM. Giao diện Compose thu `StateFlow` bằng `collectAsStateWithLifecycle()` trong tầng route khi phù hợp.

### Không trộn dữ liệu giữa các tài khoản

Nếu người dùng đổi tài khoản, không hiển thị cache ghi chú của người dùng trước chỉ vì API cho tài khoản mới trả 503. Mọi bảng/query và công việc đồng bộ phải ràng buộc theo **account ID đáng tin** hoặc database riêng theo tài khoản. Offline fallback phải bảo toàn **quyền truy cập**, không chỉ sự tiện lợi.

## 17. WorkManager khi backend trả 429 hoặc 503

WorkManager phù hợp với công việc đồng bộ **cần tiếp tục** dù người dùng rời màn hình. Khi worker đọc bản ghi `pendingSync` từ Room và gửi lên server, cách xử lý lỗi phải được hợp đồng hóa.

| Kết quả gọi backend trong worker | Hướng xử lý thường phù hợp |
| --- | --- |
| 200/201 và dữ liệu xác nhận hợp lệ | Cập nhật trạng thái đồng bộ trong Room, `Result.success()` khi công việc đã hoàn tất. |
| 400/422 do dữ liệu đang chờ không hợp lệ | Ghi nhận lỗi vĩnh viễn cho bản ghi hoặc hàng đợi cần người dùng sửa; tránh retry vô hạn. |
| 401 do phiên cần đăng nhập lại | Không gửi dữ liệu bằng tài khoản khác; chuyển công việc sang trạng thái cần xác thực theo kiến trúc. |
| 403 | Dừng thao tác không có quyền, không lặp vô hạn. |
| 409/412 | Đưa bản ghi vào trạng thái xung đột, giữ dữ liệu chưa đồng bộ. |
| 429/503 | Backoff, ràng buộc điều kiện và xử lý Retry-After theo thỏa thuận. |
| Timeout/disconnect khi ghi | Đối soát idempotency để tránh gửi trùng, sau đó mới retry. |
| 2xx body thiếu thông tin xác nhận | Không xóa pending chỉ vì HTTP status thành công; cần validation kết quả. |

Ví dụ Worker tối giản minh họa **phân nhánh quyết định** (không phải worker hoàn chỉnh):

```kotlin
import androidx.work.ListenableWorker.Result

sealed interface SyncAttempt {
    data object Completed : SyncAttempt
    data object RetryLater : SyncAttempt
    data object RequiresUserAction : SyncAttempt
}

fun chooseWorkerResult(attempt: SyncAttempt): Result =
    when (attempt) {
        SyncAttempt.Completed -> Result.success()
        SyncAttempt.RetryLater -> Result.retry()
        SyncAttempt.RequiresUserAction -> Result.failure()
    }
```

Trong Worker thật, `Result` ở đây là `androidx.work.ListenableWorker.Result` (hoặc sử dụng `Result` từ API Worker tương ứng). Hàm minh họa phân loại kết quả sau khi Repository đã xử lý network và cập nhật Room.

**Không tự coi `Result.failure()` là “xóa bản ghi đã chờ”.** Nó chỉ xác định trạng thái công việc trong WorkManager. Repository vẫn phải giữ lỗi/chỉnh sửa trong Room và có đường để người dùng khắc phục hoặc kích hoạt đồng bộ lại theo chính sách.

### Điều gì không thuộc bài toán mock server?

MockWebServer không thay thế scheduler thật của Android. Unit test có thể kiểm tra **WorkRepository phân loại HTTP 429 thành RetryLater**. Nhưng test ràng buộc mạng, hành vi WorkManager sau process death và retry/backoff thực tế cần được kiểm tra bằng **WorkManager testing library**, instrumentation/emulator hoặc các môi trường phù hợp.

## 18. Viết JUnit test dùng MockWebServer: thành công, 403, 412, 429

Bộ test sau dùng **JUnit 4**, `runBlocking`, Retrofit và MockWebServer như các ví dụ trên. Mỗi test có server riêng qua `@Before/@After`, không dùng network công khai.

```kotlin
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.util.concurrent.TimeUnit

class NotesApiContractTest {
    private lateinit var server: MockWebServer
    private lateinit var api: NotesApi

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        api = createTestApi(server)
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    @Test
    fun getNote200ReadsFieldsAndUsesCorrectPath() = runBlocking {
        server.enqueue(successNote42())

        val response = api.getNote(42L)

        assertEquals(200, response.code())
        assertEquals(42L, response.body()?.id)
        assertEquals("Ôn Kotlin", response.body()?.title)
        assertEquals(7L, response.body()?.revision)
        assertEquals("\"v7\"", response.headers()["ETag"])

        val sent = requireNotNull(
            server.takeRequest(1, TimeUnit.SECONDS)
        )
        assertEquals("GET", sent.method)
        assertEquals("/v1/notes/42", sent.path)
        assertEquals("Bearer test-token", sent.getHeader("Authorization"))
    }

    @Test
    fun getNote403DoesNotBecomeSuccess() = runBlocking {
        server.enqueue(
            MockResponse()
                .setResponseCode(403)
                .setHeader("Content-Type", "application/json")
                .setBody(
                    """{"error":{"code":"ACCESS_DENIED"}}"""
                )
        )

        val response = api.getNote(42L)

        assertFalse(response.isSuccessful)
        assertEquals(403, response.code())
        assertNotNull(response.errorBody())
    }

    @Test
    fun outdatedIfMatchReturns412() = runBlocking {
        server.enqueue(revisionMismatch())

        val response = api.updateNote(
            noteId = 42L,
            etag = "\"v7\"",
            body = UpdateNoteWire("Sửa tiêu đề", "Nội dung")
        )

        assertEquals(412, response.code())

        val sent = requireNotNull(
            server.takeRequest(1, TimeUnit.SECONDS)
        )
        assertEquals("PUT", sent.method)
        assertEquals("\"v7\"", sent.getHeader("If-Match"))
    }

    @Test
    fun response429HasRetryAfterSeconds() = runBlocking {
        server.enqueue(rateLimited())

        val response = api.getNote(42L)

        assertEquals(429, response.code())
        assertEquals("30", response.headers()["Retry-After"])
    }
}
```

**Phạm vi của các test trên:** chúng kiểm tra kết quả và một phần request HTTP ở tầng Retrofit. Để chứng minh giao diện không xóa cache hay thao tác không tự retry, cần test thêm Repository/ViewModel với phản hồi tương ứng.

**Tránh viết test chỉ có `assertEquals(429, response.code())` rồi tuyên bố “ứng dụng xử lý rate limit đúng”.** Test còn phải xác nhận chính sách không retry ngay, hiển thị cảnh báo và giữ dữ liệu người dùng.

## 19. Test lỗi mạng và body vi phạm hợp đồng

### 19.1. Ngắt kết nối không có HTTP status

```kotlin
import java.io.IOException
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.SocketPolicy
import org.junit.Assert.fail
import org.junit.Test

@Test
fun disconnectIsTransportErrorNotHttp500() = runBlocking {
    server.enqueue(
        MockResponse()
            .setSocketPolicy(SocketPolicy.DISCONNECT_AT_START)
    )

    try {
        api.getNote(42L)
        fail("Expected an IOException from the disconnected socket.")
    } catch (error: IOException) {
        // Đúng: không có response.code() để kiểm tra.
    }
}
```

Đoạn trên là **method nằm trong class test** của mục 18, nơi `server` và `api` đã được tạo trước. `retryOnConnectionFailure(false)` ở `createTestApi()` giúp giảm việc OkHttp tự thử lại và làm kịch bản dễ đoán.

### 19.2. JSON hỏng và payload thiếu trường

Cần test **hai trường hợp riêng**:

```kotlin
val malformed = MockResponse()
    .setResponseCode(200)
    .setHeader("Content-Type", "application/json")
    .setBody("""{"id":42,"title":""")

val missingRequiredField = MockResponse()
    .setResponseCode(200)
    .setHeader("Content-Type", "application/json")
    .setBody("""{"id":42,"title":"Ôn Kotlin"}""")
```

- **Malformed:** converter có thể ném lỗi decode; đảm bảo Repository chuyển thành `InvalidServerData` và UI không crash. Kiểu exception chi tiết tùy converter.
- **Thiếu trường:** Gson có thể tạo `NoteWire` với `body`/`revision` null; Repository phải kiểm tra schema, không coi HTTP 200 là đủ.
- **Hai trường hợp khác 503:** chúng là **lỗi hợp đồng dữ liệu**, không phải bằng chứng server đang bảo trì.

Một unit test Repository nên khẳng định:

```kotlin
// Với missingRequiredField trong MockWebServer:
val result = RemoteNotesRepository(api).loadNote(42L)
assertEquals(LoadNoteResult.InvalidServerData, result)
```

Mã trên là đoạn assertion nằm trong một test `runBlocking` sau khi đã enqueue fixture đúng; không nên tự đặt nó trong production code.

### 19.3. Timeout có thể xảy ra giữa các giai đoạn

Server có thể chậm ở lúc thiết lập kết nối, bắt đầu gửi header hoặc truyền body. Trong kiểm thử, có thể dùng `setHeadersDelay()`, `setBodyDelay()`, throttle hoặc socket policy phù hợp.

**Đừng đưa thời gian chờ cố định vào logic ViewModel** để giả vờ request hoàn tất. HTTP client chịu trách nhiệm timeout thực tế; ViewModel chỉ phản ánh trạng thái yêu cầu đang chạy hoặc kết quả lỗi đã nhận. Khi dùng coroutine test, phân biệt **virtual time** của dispatcher với độ trễ socket của server test đang chạy thật.

## 20. Kiểm thử đồng thời và độ xác định của fixture

Một test có thể sai dù status và JSON được mô phỏng đúng, nếu response bị phân phối không đúng request.

### FIFO hay Dispatcher?

| Loại bài test | Cách mock phù hợp | Rủi ro |
| --- | --- | --- |
| Một request độc lập | `server.enqueue(response)` | Đơn giản, dễ kiểm soát |
| Hai request nối tiếp có thứ tự cố định | `enqueue` theo thứ tự + assertion | Thứ tự thay đổi nếu client có retry/refresh token |
| Request song song khác path | `Dispatcher` theo method/path | Cần xử lý rõ URL lạ |
| Retry cùng request | Dispatcher có state cho attempt, hoặc queue kiểm soát | Phải đếm và reset số lần |
| Timeout/disconnect | Socket policy/delay + client timeout test | Retry tự động có thể làm sai số request |
| Phân trang | Response theo cursor/page | Không được trả cùng trang bất kể query |

Khi kiểm retry, có thể để dispatcher trả **503 lần đầu và 200 lần thứ hai** cho cùng request, đồng thời đếm số lần:

```kotlin
import java.util.concurrent.atomic.AtomicInteger

val callCount = AtomicInteger(0)

server.dispatcher = object : Dispatcher() {
    override fun dispatch(request: RecordedRequest): MockResponse {
        if (
            request.method != "GET" ||
            request.path != "/v1/notes/42"
        ) {
            return MockResponse().setResponseCode(404)
        }

        return if (callCount.incrementAndGet() == 1) {
            MockResponse()
                .setResponseCode(503)
                .setHeader("Retry-After", "1")
        } else {
            successNote42()
        }
    }
}
```

**Lưu ý:** setup này *chỉ mô phỏng* server 503 → 200. Retrofit/OkHttp theo các snippet trước **không tự retry HTTP 503**. Để test client tự thử lại, phải có logic retry của ứng dụng và chính sách thời gian đã được xác định. Nếu chỉ gọi `api.getNote()` một lần, `callCount` sẽ là 1.

### Khi test chạy song song

Mỗi test cần server/config/recorded requests riêng. Không dùng biến `callCount` chia sẻ giữa các test nếu không reset đúng. Tránh `Thread.sleep()` để đợi request; ưu tiên `takeRequest(timeout)`, coroutine test, fake clock và tín hiệu đồng bộ có thể kiểm soát.

## 21. Kiểm tra contract ở phía server thật khi tích hợp

MockWebServer giúp test phía Android, nhưng chỉ đúng theo fixture bạn đã viết. Trước khi phát hành, cần có vòng xác thực với server thật hoặc provider contract test:

1. **Kiểu request:** method, path, query, header Authorization/If-Match/Idempotency-Key và JSON body.
2. **Response success:** schema, optional/required fields, ETag, giá trị null, ngày giờ, pagination.
3. **Response lỗi:** đúng status, error.code ổn định, Content-Type và Retry-After khi có.
4. **Auth/permission:** 401, 403 và 404 theo chính sách, không lộ nội dung của tài khoản khác.
5. **Concurrency:** hai phiên bản sửa ghi chú, 412 không ghi đè và 409 đúng quy tắc nghiệp vụ.
6. **Idempotency:** cùng key/payload không tạo trùng ở server theo thỏa thuận.
7. **Rate limiting:** client tôn trọng chính sách backend, không spam retry sau 429.
8. **Backward compatibility:** ứng dụng cũ vẫn hoạt động khi server thêm trường optional hoặc error code mới.
9. **Telemetry:** request ID hỗ trợ điều tra nhưng log không chứa token hoặc dữ liệu riêng tư.
10. **Môi trường:** staging/production có thể khác nhau về TLS, proxy, load balancing; mock local không chứng minh mọi đường mạng thật đều đúng.

### Mock contract và consumer contract test

Nếu đội có OpenAPI hoặc hệ thống consumer-driven contracts, có thể sinh/kiểm tra fixture từ schema chung. Khi backend thay đổi một trường bắt buộc, pipeline phải phát hiện rằng mobile client không còn phù hợp **trước khi phát hành**.

**Một mock luôn làm test xanh nhưng không phản ánh server thật gây tự tin sai.** Việc thống nhất version, schema, tình huống lỗi và chủ sở hữu hợp đồng quan trọng hơn số lượng fixture.

## 22. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Mock chỉ có 200 OK | Chưa kiểm 401/403/xung đột/offline | Có ma trận status + transport + schema |
| Viết error body tùy hứng cho mỗi fixture | Client parser khó tin cậy | Chuẩn hóa schema lỗi và exception fallback |
| Trả 404 cho tất cả lỗi | UI nhầm mất dữ liệu với mất quyền/server lỗi | Phân loại theo contract HTTP |
| Nhầm 409 với 412 của If-Match | Hành vi conflict không nhất quán | Dùng 412 cho precondition failure, 409 cho conflict nghiệp vụ |
| Chỉ kiểm status mà không kiểm request | Client có thể gửi thiếu header/body | Assert method, path, headers, JSON body |
| Luôn dùng enqueue cho request song song | Response bị áp cho nhầm request | Dispatcher theo route và điều kiện |
| Retry POST sau timeout với key mới | Có thể tạo bản ghi trùng | Idempotency/reconciliation với server |
| Retry 422 vô hạn | Gửi lại payload sai, tốn pin/mạng | Sửa dữ liệu trong form |
| Cho 401 mở login lặp vô hạn | Vòng lặp auth và UX tệ | Refresh/auth có giới hạn, hủy khi logout |
| Coi 200 JSON hỏng là Empty | Che lỗi contract, UI hiển thị sai | Validate schema, InvalidServerData |
| Xóa cache Room vì 503 | Mất chế độ offline-first | Giữ data local, hiển thị warning |
| WorkManager dùng token tài khoản khác | Rò rỉ dữ liệu chéo tài khoản | Scope dữ liệu/công việc theo account |
| Coi MockWebServer thay được backend security test | Bỏ sót lỗ hổng ủy quyền | Test server thật và object-level authorization |
| Dùng sleep cố định cho test async | Flaky, tốn thời gian | Đồng hồ giả, coroutine test, takeRequest có timeout |
| Quên teardown server | Rò rỉ socket/test nhiễu nhau | `@After server.shutdown()` |
| Chụp fixture chứa token thật | Lộ bí mật | Dùng token giả và sanitize log/test output |

## 23. Bài thực hành: dựng hợp đồng lỗi cho sổ tay ngoại tuyến

Giả sử:

- Một ghi chú **ID 42**, title **“Ôn Kotlin”**, nội dung **“Flow và Room”**, server revision **7**.
- Thiết bị đã lưu bản ghi chú này ở **Room**.
- Người dùng đang đăng nhập bằng tài khoản **A**; note 42 thuộc A.
- Client muốn sửa note 42 bằng `PUT /v1/notes/42` và `If-Match: "v7"`.
- Một thay đổi ở thiết bị khác có thể nâng revision lên **8**.
- Khi offline, người dùng vẫn có thể xem ghi chú đã lưu; trạng thái sửa chờ đồng bộ được giữ trong Room.
- Quy tắc bài tập: **các tình huống A–H độc lập**, không lấy kết quả của một tình huống làm dữ liệu đầu vào tình huống khác.

### Đề bài A — danh sách rỗng hay lỗi?

Máy chủ trả `200 {"items":[]}` cho `GET /v1/notes`. Hãy xác định đó là success hay error và trạng thái UI phù hợp khi không có dữ liệu cục bộ.

### Đề bài B — token hết hạn

`GET /v1/notes/42` trả 401 và `AUTH_REQUIRED`. Ứng dụng có được xóa nội dung Room của A hoặc hiển thị ghi chú A cho tài khoản B vừa đăng nhập không? Client nên điều phối gì?

### Đề bài C — không có quyền

Máy chủ trả 403 cho tài khoản B khi B cố mở note 42 của A. Ứng dụng nên hiển thị gì và có nên tự thử lại mỗi giây không?

### Đề bài D — xung đột revision

Client gửi `If-Match: "v7"`, server đã ở revision 8 và trả 412. Bạn cần mô phỏng những gì trong MockWebServer, và bản sửa người dùng trên thiết bị phải được xử lý thế nào?

### Đề bài E — quá giới hạn request

`GET /v1/notes/42` trả 429 kèm `Retry-After: 30`. Header có nghĩa gì? Có nên lập tức retry 10 lần không?

### Đề bài F — server lỗi khi còn cache

Room có note 42, API trả 503. ViewModel nên phát Empty, BlockingError hay Content có cảnh báo?

### Đề bài G — JSON sai hợp đồng

Máy chủ trả 200 với `{"id":42,"title":"Ôn Kotlin"}` (thiếu `body` và `revision`). Có nên tự tạo revision 0 và báo tải thành công không?

### Đề bài H — mất kết nối khi tạo ghi chú

Người dùng gửi `POST /v1/notes`; server có thể đã tạo ghi chú nhưng socket bị ngắt trước response 201. Khi retry, cần giữ nguyên thông tin nào và phải thống nhất điều gì với server?

### Đáp án tự đối chiếu

| Câu | Kết quả/chiến lược đúng |
| --- | --- |
| **A** | Đây là **thành công với danh sách rỗng**. UI có thể hiển thị Empty sau khi xác nhận dữ liệu cần thiết đã được tải hợp lệ. |
| **B** | 401 là vấn đề xác thực. Thử refresh token theo chính sách hoặc yêu cầu đăng nhập lại; không tự xóa bản ghi Room do 401, nhưng phải bảo vệ cache theo account và không đưa dữ liệu A vào UI của B. |
| **C** | 403 là không có quyền. Không hiển thị nội dung riêng tư; đưa ra thông báo/đường xử lý phù hợp. Retry y nguyên vô hạn không giúp tăng quyền. |
| **D** | Mock trả **412 + NOTE_VERSION_CONFLICT** khi `If-Match` không khớp; test còn phải assert request gửi ETag cũ. Giữ bản sửa local, tải revision mới và cho giải quyết conflict, không âm thầm ghi đè. |
| **E** | `Retry-After: 30` gợi ý chờ **30 giây** trước lần thử tiếp theo. Không retry liên tục; kết hợp giới hạn số lần và backoff hợp lệ. |
| **F** | Giữ **Content(note 42)** với cảnh báo lỗi cập nhật. 503 không làm dữ liệu đã ghi trong Room biến mất. |
| **G** | Đây là **lỗi hợp đồng/validation** dù HTTP 200. Từ chối payload, không tự tạo revision 0 hoặc hiển thị thành công giả. |
| **H** | Không biết chắc server đã tạo ghi chú hay chưa. Cần **Idempotency-Key ổn định** cho cùng thao tác hoặc cơ chế đối soát do server hỗ trợ; không tạo key mới rồi POST bừa bãi. |

### Bài tập nâng cao: từ fixture tới test chính sách UI

Tạo một fake Repository/Moshi hoặc Retrofit adapter đọc response từ MockWebServer. Thực hiện từng tình huống riêng:

1. **GET 200 hợp lệ:** kiểm tra NoteData nhận ID 42 và revision 7.
2. **GET 403:** kiểm tra `LoadNoteResult.AccessDenied`.
3. **GET 429:** kiểm tra `RetryableHttpError(429, "30")`; ViewModel không tự gọi lại ngay.
4. **GET 200 thiếu revision:** kiểm tra `InvalidServerData`.
5. **GET disconnect:** kiểm tra `ConnectionFailure` hoặc một subtype IOException được chuẩn hóa.
6. **PUT 412:** kiểm tra trạng thái conflict và Room giữ bản sửa chưa gửi.
7. **GET 503 với cache:** kiểm tra danh sách cũ còn được hiển thị.
8. **POST mất response:** test cơ chế idempotency thực sự với mock state hoặc provider contract test.

Với mỗi test, xác minh **response**, **request được gửi**, **kết quả Repository**, **state UI**, và **side effect lưu dữ liệu**. Đừng khẳng định hoàn thành chỉ vì đã gọi `server.enqueue()`.

## 24. Checklist trước khi sử dụng hợp đồng mock server

- [ ] Mỗi endpoint có method, path, header, request schema và response schema rõ ràng.
- [ ] Có fixture 2xx thành công, danh sách rỗng, 4xx/5xx phù hợp, timeout/disconnect và body JSON sai.
- [ ] Có phân biệt 401, 403, 404, 409, 412, 422, 429 theo nghiệp vụ.
- [ ] Kiểm thử `Retry-After`, backoff và tính idempotent khi request có thể được gửi lại.
- [ ] MockWebServer test có setup/teardown độc lập, không phụ thuộc thứ tự chạy test.
- [ ] Dispatcher được dùng khi request song song, có xác minh request thực nhận.
- [ ] Repository phân biệt HTTP error, transport error và invalid payload.
- [ ] ViewModel giữ dữ liệu Room trong lỗi refresh; không nhầm Empty với Error.
- [ ] WorkManager không xóa pending dữ liệu khi server chưa xác nhận.
- [ ] Auth/cache/sync được ràng buộc theo tài khoản; test truy cập chéo account.
- [ ] Fixture không chứa token thật hoặc dữ liệu riêng tư.
- [ ] Mock contract được đối chiếu định kỳ với OpenAPI/backend thật.
- [ ] Tất cả thay đổi breaking có test phát hiện trước khi đưa lên môi trường thật.

## 25. Ghi nhớ

- **Hợp đồng API** định nghĩa điều máy chủ phải trả và điều client được phép giả định; **mock server** chỉ là công cụ thực thi các kịch bản có thể kiểm thử.
- Tình huống lỗi gồm **HTTP 4xx/5xx, lỗi transport không có status và 2xx sai schema**. Chúng cần ba hướng xử lý khác nhau.
- **401 khác 403**, **409 khác 412**, **429 có thể có Retry-After**; không gom tất cả vào thông báo “Mất mạng”.
- **MockWebServer** cho phép điều khiển status, body, header, latency, socket policy và xác minh `RecordedRequest`. Dùng `Dispatcher` khi request có thể chạy song song.
- **Retrofit Response** cần kiểm tra status, body và dữ liệu bắt buộc. HTTP 200 không bảo đảm object hợp lệ.
- **Retry phải có điều kiện và giới hạn**. Với request ghi mất kết nối sau khi gửi, hãy dùng cơ chế **idempotency/đối soát**, không tạo request mới tùy ý.
- **Room** giữ dữ liệu ngoại tuyến và trạng thái pending; **ViewModel/StateFlow** phản ánh Content, Empty, Loading và lỗi; **WorkManager** đồng bộ nền theo chính sách.
- **Không để cache tài khoản A xuất hiện trong tài khoản B**; mock success không thay thế kiểm tra quyền trên backend thật.
- Để kiểm thử đáng tin cậy, xác nhận **request + response + mapping lỗi + dữ liệu cục bộ + hành vi UI**, rồi đối chiếu hợp đồng với nhà cung cấp API trước khi phát hành.

### Tài liệu tham khảo

- [OkHttp — MockWebServer](https://square.github.io/okhttp/4.x/mockwebserver/): mô phỏng HTTP, kiểm tra request và điều khiển lỗi kết nối (tài liệu bản OkHttp 4.x).
- [Retrofit](https://square.github.io/retrofit/): khai báo HTTP service và converter.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): mô tả endpoint, schema và status bằng hợp đồng có thể kiểm tra.
- [MDN — HTTP response status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status): ý nghĩa các nhóm mã phản hồi.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): phương thức HTTP, status, ETag/If-Match và Retry-After.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): định dạng lỗi HTTP tiêu chuẩn khi nhóm chọn dùng.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): tách UI/ViewModel/Repository và data layer.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): UI state và sự kiện.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu trữ và quan sát dữ liệu cục bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền cần tiếp tục qua các lần rời màn hình.
