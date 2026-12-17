# Phân biệt mã ghi chú với định danh gồm tài khoản và ghi chú

Một ứng dụng học tập Android cho phép nhiều tài khoản đăng nhập trên cùng thiết bị. Tài khoản **A** có ghi chú mang mã `42` với tiêu đề “Coroutine cơ bản”. Tài khoản **B** cũng có ghi chú mang mã `42` với tiêu đề “Room thực hành”. Nếu ứng dụng gọi API `GET /notes/42` hoặc truy vấn Room `WHERE noteId = '42'` mà không biết phạm vi tài khoản, yêu cầu này **không xác định duy nhất một bản ghi**.

Đó là khác biệt cốt lõi giữa **mã ghi chú** (*note ID*) và **định danh ghi chú đầy đủ** (*note identity*) trong hệ thống hỗ trợ nhiều tài khoản. Mã `42` có thể chỉ duy nhất **bên trong một tài khoản**. Khi đó, định danh đầy đủ phải gồm **`(accountId, noteId)`**. Không được dùng một mã ghi chú chưa biết phạm vi để đọc, ghi đè hoặc đồng bộ dữ liệu.

Trong chương **Hợp đồng API** của lộ trình **xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose**, bài này hướng dẫn xác định phạm vi của ID, biểu diễn khóa ghép trong hợp đồng REST, Kotlin, Room và Navigation Compose, xác minh phân quyền tại backend, xử lý đổi tài khoản, hỗ trợ đồng bộ ngoại tuyến bằng WorkManager và kiểm thử chống lẫn dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **mã bản ghi** và **định danh đủ phạm vi để chỉ đúng một bản ghi**.
2. Chứng minh bằng ví dụ vì sao hai tài khoản có thể cùng dùng `noteId = "42"`.
3. Phân biệt thiết kế **ID duy nhất toàn hệ thống** với **ID chỉ duy nhất trong một tài khoản**.
4. Thiết kế REST contract truyền `accountId` và `noteId` rõ ràng.
5. Xác định vai trò của URL path, request body, access token và danh tính phiên.
6. Tránh lỗi **Broken Object Level Authorization (BOLA)** khi client thay đổi ID trên URL.
7. Biểu diễn định danh ghép bằng Kotlin data class, Room composite primary key và DAO truy vấn theo cả hai mã.
8. Dùng Navigation Compose chỉ truyền khóa nhỏ và tải bản ghi qua repository/StateFlow.
9. Thiết kế đồng bộ WorkManager bảo toàn chủ sở hữu, phiên bản và trạng thái `pendingSync`.
10. Kiểm thử hợp đồng API với các ID trùng nhau ở hai tài khoản, deep link, mất mạng và đổi phiên.

## 2. Bài toán gốc: một mã ghi chú có thể trùng giữa hai tài khoản

Giả sử dữ liệu trên máy chủ:

| Tài khoản | Mã ghi chú | Tiêu đề | Định danh đầy đủ |
|---|---|---|---|
| A | `42` | Coroutine cơ bản | `(A, 42)` |
| A | `43` | StateFlow | `(A, 43)` |
| B | `42` | Room thực hành | `(B, 42)` |
| B | `43` | Compose state | `(B, 43)` |

Trong từng tài khoản, `noteId` là duy nhất. Nhưng **trên toàn hệ thống**, mã `42` có hai bản ghi khác nhau.

Nếu client chỉ biết:

~~~text
noteId = "42"
~~~

thì không thể suy ra đó là ghi chú của A hay B. Nếu biết:

~~~text
accountId = "A"
noteId    = "42"
~~~

thì định danh đã đủ trong mô hình dữ liệu được giả định:

~~~text
(A, 42) khác (B, 42)
(A, 42) khác (A, 43)
(A, 42) bằng (A, 42)
~~~

**Chú ý:** định danh đủ để **tìm đúng bản ghi** chưa phải bằng chứng người gọi **có quyền xem bản ghi**. Quyền truy cập còn phụ thuộc phiên xác thực và chính sách backend.

### 2.1. “Mã” khác “định danh” ở điều kiện duy nhất

Một giá trị chỉ có thể được gọi là định danh duy nhất khi nói rõ **phạm vi duy nhất**:

- Duy nhất trong một danh sách trên màn hình?
- Duy nhất trong cơ sở dữ liệu của tài khoản A?
- Duy nhất trong tất cả tài khoản của một tổ chức?
- Duy nhất toàn bộ hệ thống và mọi môi trường?

Một ID có thể là định danh đúng ở phạm vi này nhưng **không đủ** ở phạm vi rộng hơn.

Ví dụ `noteId="42"` đủ để tìm ghi chú trong repository **đã được khóa chặt vào tài khoản A**. Nhưng khi gửi giá trị đó cho một API đa tài khoản mà không có ngữ cảnh A, hợp đồng chưa đầy đủ.

### 2.2. Mã số không đồng nghĩa với định danh ổn định

Một ứng dụng offline có thể tạo mã tạm `42` trên thiết bị, sau đó máy chủ cấp mã khác. Nếu `noteId` có thể thay đổi khi đồng bộ, phải định nghĩa vòng đời mã đó; không tự coi “số đang dùng trong Room” là mã server cuối cùng.

Bài này chủ yếu dùng tình huống **`noteId` là chuỗi ổn định trong phạm vi account**. Phần 17 sẽ mở rộng sang mã cục bộ và mã từ xa khác nhau.

## 3. Hai chiến lược định danh hợp lệ

Không phải hệ thống nào cũng cần khóa ghép. Trước khi thiết kế API, phải biết backend đang dùng chiến lược nào.

| Tiêu chí | ID duy nhất toàn cục | ID duy nhất trong tài khoản |
|---|---|---|
| Ví dụ | `noteId="nt_8f9..."` không trùng ở mọi tài khoản | A/42 và B/42 đều có thể tồn tại |
| Định vị vật lý | `noteId` có thể đủ để tìm bản ghi | Cần `accountId + noteId` |
| Đường dẫn REST thường gặp | `/v1/notes/{noteId}` | `/v1/accounts/{accountId}/notes/{noteId}` |
| Ràng buộc database | `UNIQUE(note_id)` | `UNIQUE(account_id, note_id)` |
| Điều kiện phân quyền | Vẫn kiểm tra user được phép mở note | Vẫn kiểm tra user được phép mở account và note |
| Rủi ro nếu nhầm phạm vi | Mô hình hóa quyền sai | Truy vấn nhầm dữ liệu khi chỉ dùng noteId |

**Cả hai đều có thể đúng.** Sai lầm nằm ở việc backend dùng ID theo tài khoản nhưng client/API lại coi nó duy nhất toàn cục, hoặc ngược lại.

### 3.1. Khi ID duy nhất toàn cục

Nếu server phát một ID opaque duy nhất toàn bộ hệ thống, tài nguyên có thể được định vị bằng:

~~~http
GET /v1/notes/nt_a9c1
Authorization: Bearer <access-token>
~~~

Server dùng token xác định user rồi kiểm tra quyền trên tài nguyên `nt_a9c1`. Không cần để client đoán account từ tên ghi chú.

Tuy nhiên, có `noteId` duy nhất toàn cục **không bỏ qua kiểm tra chủ sở hữu**. Nếu người A gửi ID của B, server vẫn phải từ chối theo chính sách.

### 3.2. Khi ID chỉ duy nhất trong tài khoản

Đường dẫn nêu rõ phạm vi:

~~~http
GET /v1/accounts/A/notes/42
Authorization: Bearer <access-token>
~~~

Server có thể định vị theo khóa `(A, 42)`, rồi kiểm tra user hiện tại có quyền vào account A hay không. Chỉ vì URL chứa `A` không có nghĩa người gọi được ủy quyền như tài khoản A.

### 3.3. Trường hợp chỉ dùng /me/notes

Nếu sản phẩm **chỉ truy cập tài khoản hiện đang đăng nhập**, API có thể thiết kế:

~~~http
GET /v1/me/notes/42
Authorization: Bearer <access-token>
~~~

Lúc này account được rút từ phiên xác thực ở server, không lấy từ đường dẫn. Định danh dữ liệu nội bộ vẫn có thể là `(accountId, noteId)`, nhưng client không cần truyền accountId cho từng request.

**Đổi tài khoản** làm thay đổi ngữ cảnh `/me`. Client phải đảm bảo request cũ của A không được vô tình gửi bằng credentials mới của B hoặc ghi kết quả A vào state của B.

## 4. Hợp đồng API phải định nghĩa rõ “scope” của mã

Một API contract tốt không chỉ ghi “`noteId: string`” mà còn mô tả **độ duy nhất và phạm vi hiệu lực**.

Ví dụ tài liệu hợp đồng:

> `noteId` là mã ghi chú dạng chuỗi opaque, duy nhất trong phạm vi một `accountId`. Khóa tài nguyên là cặp `(accountId, noteId)`. Client không được giả định `noteId` duy nhất giữa hai tài khoản hoặc suy ra cấu trúc mã. Mọi thao tác đọc/ghi phải được xác thực và kiểm tra quyền truy cập account trên server.

Hợp đồng này có những quyết định cần ghi nhận:

1. `accountId` và `noteId` có bắt buộc trong URL hay không?
2. ID có phân biệt chữ hoa/chữ thường, có phải URL-safe và có thể đổi không?
3. Khi tạo offline, ID được client cấp hay server cấp?
4. Nếu client gửi cặp khóa không tồn tại, server trả `404` hay một trạng thái khác?
5. Nếu người dùng không có quyền trên account, server trả `403` hay cố ý trả `404` để không lộ sự tồn tại?
6. Khi account đã bị xóa hoặc khóa, đường dẫn cũ có còn hợp lệ không?
7. Định danh có thể tái sử dụng sau khi xóa không? Nếu có, cần chống việc URL cũ trỏ nhầm tài nguyên mới.

**Không suy đoán các quyết định trên từ việc ID là số nguyên.** Chúng là một phần của hợp đồng phiên bản API.

## 5. Chọn kiểu ID: số, UUID hay opaque string

Ví dụ bài học dùng:

~~~kotlin
data class NoteKey(
    val accountId: String,
    val noteId: String
)
~~~

Dùng `String` cho các mã bên ngoài API có một số lợi ích:

- Hỗ trợ `UUID`, `ULID`, mã có prefix và định dạng khác mà không đổi kiểu.
- Tránh suy đoán ID luôn liên tiếp hoặc có thể cộng/trừ.
- Tránh sự khác biệt cách biểu diễn các số nguyên 64-bit giữa nhiều ngôn ngữ client/server.
- Giúp tài liệu nhấn mạnh ID là **khóa opaque**, không phải số liệu cần tính toán.

Nếu hệ thống đã quy định rõ `noteId: Long`, Kotlin có thể sử dụng `Long`. Cần kiểm tra hợp đồng JSON và giới hạn của các hệ thống trung gian; không được âm thầm ép `Long` thành `Int`.

### 5.1. Không dùng title làm khóa

Tiêu đề ghi chú có thể:

- Không duy nhất.
- Chứa Unicode, dấu cách, dấu câu.
- Thay đổi khi người dùng sửa.
- Có nhiều bản dịch hoặc cách hiển thị khác nhau.

Do đó không lấy `title="Room thực hành"` làm định danh kỹ thuật. Dùng một mã ổn định và lưu title như dữ liệu nội dung.

### 5.2. So sánh ID theo quy tắc hợp đồng

Nếu hợp đồng nói ID phân biệt chữ hoa/chữ thường, `"A"` và `"a"` là hai account ID khác nhau. Không tự `lowercase()` hoặc `trim()` ID bên ngoài nếu backend không quy định chuẩn hóa như vậy.

Không nối ID thành một chuỗi rồi tự tách bằng ký tự `:` nếu ID có thể chứa dấu `:`; ưu tiên một kiểu dữ liệu có hai field rõ ràng. Nếu cần khóa cho cache/work name, dùng phép mã hóa có hợp đồng tránh xung đột, không chỉ ghép raw string tùy tiện.

## 6. Biểu diễn định danh ghép bằng Kotlin

Một kiểu value object làm rõ rằng đây là hai thành phần **không thể tách rời khi định vị ghi chú**:

~~~kotlin
data class NoteKey(
    val accountId: String,
    val noteId: String
) {
    init {
        require(accountId.isNotBlank()) {
            "accountId must not be blank"
        }
        require(noteId.isNotBlank()) {
            "noteId must not be blank"
        }
    }
}
~~~

Ví dụ:

~~~kotlin
val a42 = NoteKey(accountId = "A", noteId = "42")
val b42 = NoteKey(accountId = "B", noteId = "42")

check(a42 != b42)
check(a42 == NoteKey("A", "42"))
~~~

Kotlin data class cung cấp `equals()` và `hashCode()` dựa trên cả hai trường. Vì vậy khóa ghép có thể dùng làm key của map/cache mà không cần tự định nghĩa phép so sánh.

### 6.1. Cần tránh class có accountId và noteId bị đổi chỗ

Nếu cả hai đều là `String`, lời gọi vị trí `NoteKey("42", "A")` vẫn biên dịch dù sai ý nghĩa.

Ưu tiên **named arguments** khi tạo khóa từ dữ liệu có nhiều nguồn:

~~~kotlin
val key = NoteKey(
    accountId = selectedAccountId,
    noteId = selectedNoteId
)
~~~

Trong hệ thống lớn, có thể dùng typed wrappers:

~~~kotlin
@JvmInline
value class AccountId(val value: String)

@JvmInline
value class NoteId(val value: String)

data class NoteKey(
    val accountId: AccountId,
    val noteId: NoteId
)
~~~

Đây là **phương án thay thế** cho `NoteKey(String, String)`, không khai báo cả hai kiểu trùng tên trong cùng một file. Value classes giảm nguy cơ truyền nhầm tham số ở tầng Kotlin; còn serialization, Room type converters và Retrofit cần cấu hình rõ nếu bạn đưa chúng qua các ranh giới framework.

### 6.2. Lúc nào vẫn dùng noteId đơn lẻ?

Nếu hàm đang chạy trong một repository đã **được scope và bảo vệ** bằng tài khoản:

~~~kotlin
interface AccountNotesRepository {
    val accountId: String

    fun observeNote(noteId: String): Flow<Note?>
}
~~~

thì `noteId` có thể đủ trong **hợp đồng nội bộ của repository này**. Nhưng việc repository lấy `accountId` từ một phiên hợp lệ và ngăn đổi phiên là trách nhiệm bắt buộc.

Không bê nguyên chữ ký `observeNote(noteId)` sang một repository đa tài khoản rồi mặc định hành vi không đổi.

## 7. REST URL: tài nguyên lồng dưới tài khoản

Với note ID chỉ duy nhất theo account, một contract dễ hiểu là:

~~~text
GET    /v1/accounts/{accountId}/notes/{noteId}
PUT    /v1/accounts/{accountId}/notes/{noteId}
PATCH  /v1/accounts/{accountId}/notes/{noteId}
DELETE /v1/accounts/{accountId}/notes/{noteId}
POST   /v1/accounts/{accountId}/notes
~~~

Các phương thức có ý nghĩa:

- `GET` đọc trạng thái ghi chú.
- `PUT` thay thế trạng thái theo hợp đồng và có tính idempotent ở mức HTTP khi triển khai đúng.
- `PATCH` sửa một phần; semantics/idempotency cần do contract xác định.
- `DELETE` yêu cầu xóa theo chính sách; hành vi lặp lại cũng cần được xác định.
- `POST` tạo ghi chú trong account; server hoặc client có thể cấp mã tùy hợp đồng.

**Đường dẫn lồng tài khoản là cách biểu đạt phạm vi định danh**, không phải cơ chế phân quyền. Client có thể tự sửa `accountId` trong URL. Backend phải kiểm tra token/session và quyền trên account được yêu cầu.

### 7.1. Ví dụ request và response

~~~http
GET /v1/accounts/A/notes/42 HTTP/1.1
Host: api.learning.example
Authorization: Bearer <access-token>
Accept: application/json
~~~

Phản hồi thành công:

~~~json
{
  "accountId": "A",
  "noteId": "42",
  "lessonId": "lesson-7",
  "title": "Coroutine cơ bản",
  "content": "Ghi chú về suspend và cancellation",
  "pinned": false,
  "revision": 5,
  "updatedAt": "2026-12-15T09:10:00Z"
}
~~~

Câu trả lời trên là **dữ liệu minh họa giả định**, không mô tả API thật của dự án. Nó thể hiện cả hai ID để client có thể kiểm tra phản hồi có nhất quán với yêu cầu hay không.

### 7.2. Có cần lặp accountId trong response?

Không bắt buộc trong mọi API. Nhưng với hợp đồng nhiều tài khoản, trường `accountId` trong DTO có thể giúp:

- Cách ly cache theo chủ sở hữu.
- Kiểm tra mapping từ DTO sang Room.
- Phát hiện lỗi dữ liệu sai account trong test.
- Tạo log kỹ thuật có cấu trúc mà không ghi nội dung ghi chú.

Nếu response đã có một định danh toàn cục, một schema khác có thể thích hợp. Dù có lặp accountId, **client kiểm tra trùng ID chỉ là lớp phòng thủ bổ sung**; backend vẫn phải kiểm tra quyền.

### 7.3. Phần đường dẫn phải được encode đúng

Một ID opaque có thể chứa ký tự không an toàn trong URL. Sử dụng cơ chế URL encoding của HTTP client như Retrofit `@Path` thay vì tự nối raw string:

~~~kotlin
// Không nên tự nối nếu ID chưa được escape/validate.
val url = "/v1/accounts/$accountId/notes/$noteId"
~~~

Nếu ID được thiết kế chỉ gồm một tập ký tự URL-safe, hãy ghi rõ trong contract. Nhưng không nên dựa vào “ví dụ A/42” rồi giả định mọi ID thực đều an toàn để nối chuỗi.

## 8. OpenAPI: mô tả rõ hai path parameters

Một ví dụ OpenAPI 3.1 rút gọn:

~~~yaml
openapi: 3.1.0
info:
  title: Notes API
  version: 1.0.0
paths:
  /v1/accounts/{accountId}/notes/{noteId}:
    get:
      summary: Read a note scoped to one account
      description: >
        noteId is unique only within accountId.
        Authorization to access the account and note
        must be enforced by the server.
      security:
        - bearerAuth: []
      parameters:
        - name: accountId
          in: path
          required: true
          description: Account scope of the note identifier.
          schema:
            type: string
        - name: noteId
          in: path
          required: true
          description: Opaque identifier unique inside accountId.
          schema:
            type: string
      responses:
        '200':
          description: Note returned to an authorized caller
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Note'
        '401':
          description: Authentication is missing or invalid
        '403':
          description: Caller lacks permission
        '404':
          description: Note not found or not disclosed by policy
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Note:
      type: object
      required: [accountId, noteId, title, content]
      properties:
        accountId:
          type: string
        noteId:
          type: string
        title:
          type: string
        content:
          type: string
~~~

Tài liệu trên tập trung vào GET để minh họa **scope của ID**. Một hợp đồng triển khai đầy đủ còn cần schema PUT/PATCH/POST, mã lỗi máy đọc được, giới hạn kích thước nội dung, validation, versioning và cách xử lý xung đột.

### 8.1. Vì sao không chỉ mô tả noteId là integer?

Kể cả khi hiện tại ID có dạng `42`, contract cần nói **mức duy nhất của ID**. Khai báo:

~~~yaml
noteId:
  type: integer
  format: int64
~~~

chưa hề trả lời liệu có thể tồn tại `A/42` và `B/42` cùng lúc. Mô tả schema về kiểu dữ liệu là **cần**, nhưng chưa **đủ** để xác định định danh nghiệp vụ.

### 8.2. Status code không thể thay thế kiểm tra quyền

`401` thường dành cho tình huống thiếu/thất bại xác thực; `403` cho yêu cầu bị từ chối theo quyền; `404` cho tài nguyên không có hoặc trường hợp server cố ý không tiết lộ sự tồn tại theo chính sách.

Backend có thể chọn trả `404` thay vì `403` để tránh tiết lộ một note của người khác có tồn tại. Chính sách này cần nhất quán, không lộ dữ liệu trong thông điệp lỗi hay thời gian xử lý bất thường.

Không dùng status HTTP làm bằng chứng duy nhất rằng một ghi chú đã bị xóa khỏi mọi nguồn; ví dụ `404` từ một cache chưa đồng bộ có thể chỉ phản ánh trạng thái nguồn được truy vấn.

## 9. Retrofit: tạo HTTP request từ một NoteKey

Interface Retrofit có thể khai báo hai tham số đường dẫn:

~~~kotlin
import retrofit2.http.GET
import retrofit2.http.Path
import retrofit2.http.PUT
import retrofit2.http.Body

interface NotesApi {
    @GET("v1/accounts/{accountId}/notes/{noteId}")
    suspend fun getNote(
        @Path("accountId") accountId: String,
        @Path("noteId") noteId: String
    ): NoteDto

    @PUT("v1/accounts/{accountId}/notes/{noteId}")
    suspend fun replaceNote(
        @Path("accountId") accountId: String,
        @Path("noteId") noteId: String,
        @Body request: ReplaceNoteRequest
    ): NoteDto
}
~~~

DTO minh họa:

~~~kotlin
@kotlinx.serialization.Serializable
data class NoteDto(
    val accountId: String,
    val noteId: String,
    val lessonId: String,
    val title: String,
    val content: String,
    val pinned: Boolean,
    val revision: Long
)

@kotlinx.serialization.Serializable
data class ReplaceNoteRequest(
    val title: String,
    val content: String,
    val pinned: Boolean,
    val expectedRevision: Long
)
~~~

Khi dùng Kotlin Serialization, Retrofit cần một converter tương ứng (hoặc dùng Moshi/Gson với DTO phù hợp). Retrofit không tự thêm authorization hay kiểm tra quyền; một OkHttp interceptor hoặc cơ chế xác thực tương ứng có thể gắn token hợp lệ với từng request.

### 9.1. Repository nhận NoteKey thay vì hai string rời rạc

~~~kotlin
class RemoteNotesDataSource(
    private val api: NotesApi
) {
    suspend fun fetch(key: NoteKey): NoteDto {
        val dto = api.getNote(
            accountId = key.accountId,
            noteId = key.noteId
        )

        require(
            dto.accountId == key.accountId &&
                dto.noteId == key.noteId
        ) {
            "Server returned a mismatched note identity"
        }

        return dto
    }
}
~~~

Kiểm tra phản hồi khớp cặp khóa giúp phát hiện lỗi cache/mapper/server. Với dữ liệu không tin cậy, trong sản phẩm thực nên chuyển tình huống này thành một lỗi giao thức được phân loại và xử lý an toàn thay vì phát nguyên thông điệp exception cho người dùng.

**Đây không phải kiểm tra phân quyền thay server.** Nếu server trả dữ liệu B cho request A do lỗi bảo mật, so khớp DTO có thể bắt một số trường hợp nhưng không đủ bảo đảm client chỉ nhận dữ liệu hợp lệ. Backend phải xử lý ủy quyền trước khi trả payload.

### 9.2. Không lấy accountId từ ghi chú bất kỳ để gọi API

Nếu người dùng đang đăng nhập A nhưng một item UI bị lỗi gán `ownerId="B"`, việc lấy `note.ownerId` và gửi API B/42 có thể tạo request sai phiên. Repository cần đối chiếu với session hiện hành.

Với ứng dụng hỗ trợ nhiều account, lựa chọn account được hiển thị phải là một state có kiểm soát, không suy đoán từ ID trong payload không tin cậy.

## 10. Phân quyền: ID trên đường dẫn không phải bằng chứng sở hữu

Một lỗi nghiêm trọng gọi là **Broken Object Level Authorization (BOLA)** xảy ra khi API cho phép người dùng truy cập hoặc sửa một object chỉ bằng cách đổi ID mà server không kiểm tra quyền ở mức bản ghi.

Ví dụ người dùng A có token hợp lệ và gọi:

~~~http
GET /v1/accounts/A/notes/42
Authorization: Bearer <token-of-A>
~~~

Sau đó họ sửa URL thành:

~~~http
GET /v1/accounts/B/notes/42
Authorization: Bearer <token-of-A>
~~~

Nếu server trả ghi chú B, đó là lỗi phân quyền. **Route càng rõ hai ID càng không tự ngăn được lỗi**: mọi đối số do client gửi đều là đầu vào chưa đáng tin.

### 10.1. Luồng kiểm tra đúng ở backend

Một luồng khái niệm:

~~~text
1. Xác thực access token.
2. Xác định principal thực từ token/session.
3. Xác minh principal được phép truy cập accountId yêu cầu.
4. Tìm note bằng (accountId, noteId) với ràng buộc đúng scope.
5. Xác minh quyền trên note nếu chính sách cần finer-grained access.
6. Trả tài nguyên hoặc lỗi đã được định nghĩa.
~~~

Trong hệ thống thật, bước 3–5 có thể gộp trong một truy vấn có điều kiện chính sách để tránh đọc dữ liệu ngoài quyền trước khi kiểm tra. Điều quan trọng là **không có đường đi nào trả dữ liệu hoặc ghi đè dữ liệu trước khi kiểm tra quyền**.

### 10.2. Ví dụ giả mã backend sai và đúng

Sai:

~~~kotlin
// Giả mã backend không an toàn:
fun getNote(noteId: String): Note {
    return database.findFirstByNoteId(noteId)
}
~~~

Nếu note ID không unique toàn cục, có thể đọc nhầm account. Ngay cả khi unique, hàm này không kiểm tra caller.

Một dạng đúng hơn ở mức contract:

~~~kotlin
fun getNote(
    principal: AuthenticatedPrincipal,
    key: NoteKey
): AuthorizedNoteResult {
    authorization.requireCanReadAccount(
        principal,
        key.accountId
    )

    val note = database.findByAccountAndNoteId(
        accountId = key.accountId,
        noteId = key.noteId
    ) ?: return AuthorizedNoteResult.NotFound

    authorization.requireCanReadNote(
        principal,
        note
    )

    return AuthorizedNoteResult.Found(note)
}
~~~

`AuthenticatedPrincipal`, `authorization` và `AuthorizedNoteResult` là các kiểu/hàm minh họa, không phải thư viện có sẵn. Hệ thống thật cần xử lý ngoại lệ và chính sách 403/404 thống nhất, đồng thời kiểm tra quyền ghi cho PUT/PATCH/DELETE.

### 10.3. Phân quyền theo account chưa chắc đủ

Một tài khoản có thể là một tổ chức có nhiều vai trò: owner, editor, viewer. User thuộc account A nhưng chỉ có quyền xem ghi chú A/42, không được xóa hoặc sửa.

Cặp khóa `(A, 42)` định vị tài nguyên. **Quyền thao tác** còn phụ thuộc role, policy của note, trạng thái khóa, phạm vi chia sẻ và điều kiện nghiệp vụ.

Không được suy từ “đăng nhập account A” thành “có mọi quyền trên mọi note của A”.

## 11. Room: thiết kế composite primary key

Ở thiết bị Android có thể lưu offline dữ liệu cho hai account cùng lúc. Nếu Room chỉ khai báo:

~~~kotlin
@Entity(tableName = "notes")
data class NoteEntityIncorrect(
    @PrimaryKey val noteId: String,
    val accountId: String,
    val title: String
)
~~~

thì A/42 và B/42 xung đột khóa. Một bản ghi có thể ghi đè, insert thất bại hoặc bị mất dữ liệu tùy chiến lược ghi.

Nếu noteId chỉ unique trong account, khai báo **composite primary key**:

~~~kotlin
import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val lessonId: String,
    val title: String,
    val content: String,
    val pinned: Boolean,
    val pendingSync: Boolean,
    val revision: Long
)
~~~

Định danh một hàng là cặp:

~~~text
PRIMARY KEY (accountId, noteId)
~~~

Cơ sở dữ liệu cho phép:

~~~text
(A, 42) -> Ghi chú Coroutine
(B, 42) -> Ghi chú Room
~~~

nhưng không cho hai hàng khác nhau có cùng cặp `(A, 42)`.

### 11.1. DAO phải truy vấn theo cả hai ID

~~~kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId LIMIT 1"
    )
    fun observeNote(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?>

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId " +
        "ORDER BY title COLLATE NOCASE ASC"
    )
    fun observeNotesForAccount(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        "DELETE FROM notes " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId"
    )
    suspend fun deleteNote(
        accountId: String,
        noteId: String
    ): Int
}
~~~

Đoạn code giả định `NoteEntity` đã được khai báo trong `RoomDatabase` và đã có schema version/migration phù hợp.

`Flow<NoteEntity?>` giúp màn chi tiết phản ứng khi ghi chú được tạo, sửa hoặc xóa. Nếu không có hàng tương ứng, DAO có thể phát `null`. Điều đó có nghĩa **không có bản ghi trong snapshot Room hiện tại**, chưa chắc chứng minh server đã xóa tài nguyên.

### 11.2. Ví dụ query sai

~~~kotlin
// Sai cho database mà noteId chỉ unique theo account.
@Query("SELECT * FROM notes WHERE noteId = :noteId LIMIT 1")
fun observeByNoteId(noteId: String): Flow<NoteEntity?>
~~~

Với A/42 và B/42, query không xác định account cần đọc. `LIMIT 1` chỉ che sự nhập nhằng, **không giải quyết nó**.

Tương tự, xóa bằng `WHERE noteId = :noteId` có thể xóa bản ghi của nhiều tài khoản nếu không giới hạn đúng; đây là lỗi nghiêm trọng hơn cả việc hiển thị sai.

### 11.3. Xóa, upsert và khóa ghép

Khi `dao.upsert()` chạy với `accountId="B", noteId="42"`, bản ghi thuộc khóa B/42 mới được chèn/cập nhật. Không được lấy entity A/42 rồi sửa `accountId` sang B chỉ để “chuyển tài khoản”; đó là tạo một khóa khác và có thể làm rò dữ liệu.

Nếu sản phẩm có tính năng **chuyển ghi chú sang tài khoản khác**, đó phải là nghiệp vụ được ủy quyền với quy tắc clone/move, ghi lịch sử và kiểm tra xung đột, không phải chỉnh trường khóa tùy tiện.

## 12. Định danh trong repository và cache

Với Room, một repository có thể công khai:

~~~kotlin
interface NotesRepository {
    fun observeNote(key: NoteKey): Flow<NoteLookup>
    suspend fun saveNote(key: NoteKey, draft: NoteDraft): SaveResult
}
~~~

Trong đó `NoteLookup` có thể là:

~~~kotlin
sealed interface NoteLookup {
    object Loading : NoteLookup
    object NotCached : NoteLookup
    object NotFound : NoteLookup
    object AccessDenied : NoteLookup

    data class Found(val note: Note) : NoteLookup

    data class Error(
        val canRetry: Boolean
    ) : NoteLookup
}
~~~

Lớp `NotesRepository` ở đây là hợp đồng ứng dụng, không phải một API framework có sẵn. `Note`, `NoteDraft` và `SaveResult` là các model miền cần được khai báo riêng.

### 12.1. Khóa cache phải đủ phạm vi

Sai:

~~~kotlin
// Không đủ nếu noteId có thể trùng giữa tài khoản.
val cache = mutableMapOf<String, Note>()
cache[noteId] = note
~~~

Đúng theo giả định của bài:

~~~kotlin
val cache = mutableMapOf<NoteKey, Note>()
cache[NoteKey("A", "42")] = noteA
cache[NoteKey("B", "42")] = noteB
~~~

Nếu repository không có quyền xem B, cache B không nên được tạo hoặc trả cho phiên A chỉ vì key khác. Khóa đúng ngăn **đụng độ dữ liệu**, nhưng không thay thế chính sách truy cập.

### 12.2. Hai loại cache dễ bị nhầm

- **Cache theo bản ghi**: lưu Note trong bộ nhớ/Room theo `NoteKey`.
- **Cache theo phiên**: chứa dữ liệu chỉ được xem khi session hợp lệ.

Khi đăng xuất, có thể cần dọn hoặc vô hiệu hóa cache riêng tư. Room có thể giữ offline dữ liệu đã được cấp quyền theo chính sách sản phẩm, nhưng giao diện không được tiếp tục hiển thị dữ liệu A khi đã chuyển sang B.

### 12.3. Đừng chỉ kiểm tra accountId trong ViewModel

Nếu repository có API `observeNote(noteId)` truy cập toàn bộ database, ViewModel A có thể quên ràng buộc account ở một đường đi. Đưa `NoteKey` vào tầng repository và DAO giúp ranh giới đó xuất hiện **trong chữ ký hàm**, dễ review và test hơn.

## 13. Navigation Compose: truyền NoteKey, không truyền đối tượng Note

Màn danh sách có thể điều hướng bằng ID nhỏ:

~~~kotlin
import kotlinx.serialization.Serializable

@Serializable
data class NoteDetailRoute(
    val accountId: String,
    val noteId: String
)
~~~

Graph:

~~~kotlin
@Composable
fun NotesNavHost(
    onUnauthorized: () -> Unit
) {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = NotesHomeRoute
    ) {
        composable<NotesHomeRoute> {
            NotesHomeScreen(
                onNoteSelected = { key: NoteKey ->
                    navController.navigate(
                        NoteDetailRoute(
                            accountId = key.accountId,
                            noteId = key.noteId
                        )
                    )
                }
            )
        }

        composable<NoteDetailRoute> {
            NoteDetailRouteScreen(
                onBack = { navController.popBackStack() },
                onUnauthorized = onUnauthorized
            )
        }
    }
}
~~~

Ví dụ giả định `@Serializable data object NotesHomeRoute`, các Composable `NotesHomeScreen` và `NoteDetailRouteScreen` được định nghĩa tại project, cùng các import Navigation Compose. Type-safe routes có trong Navigation 2.8.0 trở lên; dự án cần plugin Kotlin Serialization và dependency tương thích.

### 13.1. Đọc route trong ViewModel

~~~kotlin
class NoteDetailViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: NotesRepository
) : ViewModel() {

    private val route =
        savedStateHandle.toRoute<NoteDetailRoute>()

    private val key = NoteKey(
        accountId = route.accountId,
        noteId = route.noteId
    )

    val note: Flow<NoteLookup> =
        repository.observeNote(key)
}
~~~

ViewModel phải được tạo đúng **NavBackStackEntry/ViewModelStoreOwner** của destination và nhận SavedStateHandle từ factory/DI thích hợp. Đoạn mã tập trung vào cách lấy hai ID từ route; UiState/StateFlow đầy đủ sẽ được mở rộng ở mục 15.

### 13.2. Route không nên chứa dữ liệu lớn

Không dùng:

~~~kotlin
@Serializable
data class NoteDetailRouteIncorrect(
    val noteId: String,
    val title: String,
    val content: String,
    val attachmentBytes: ByteArray
)
~~~

Một object `Note` có thể thay đổi sau khi màn danh sách tải, trong khi Room/WorkManager đang cập nhật. Truyền cả nội dung tạo một bản sao dễ cũ và có thể quá lớn cho saved state.

Chỉ truyền **định danh** rồi màn đích quan sát Room. Nếu bản ghi không còn tồn tại, màn đích hiển thị trạng thái phù hợp thay vì tự dựng lại Note từ argument cũ.

### 13.3. Deep link là đầu vào không tin cậy

Một liên kết:

~~~text
https://learn.example.org/accounts/A/notes/42
~~~

có thể được bất kỳ ai sửa thành:

~~~text
https://learn.example.org/accounts/B/notes/42
~~~

Dù Navigation parse đúng route B/42, server/repository phải từ chối nếu phiên không có quyền. Không đưa nội dung ghi chú hoặc token vào deep link. Khi tạo Android App Links, còn cần manifest, domain verification và chính sách xử lý URL không hợp lệ.

## 14. ViewModel: kết hợp khóa yêu cầu với phiên hiện tại

Một lỗi phổ biến là ViewModel lấy route A/42 rồi thu thập Room A mãi mãi, trong khi người học đã đăng xuất A và đăng nhập B. Nếu UI vẫn render StateFlow cũ, dữ liệu riêng tư của A có thể còn xuất hiện.

Một chiến lược là để repository theo dõi **phiên xác thực**. Ví dụ:

~~~kotlin
sealed interface AccountSession {
    object SignedOut : AccountSession

    data class SignedIn(
        val accountId: String
    ) : AccountSession
}

interface SessionRepository {
    val session: Flow<AccountSession>
}

sealed interface NoteAccess {
    object Denied : NoteAccess
    object Missing : NoteAccess
    data class Found(val entity: NoteEntity) : NoteAccess
}
~~~

Repository quan sát note theo phiên:

~~~kotlin
class LocalNoteAccessRepository(
    private val sessionRepository: SessionRepository,
    private val dao: NoteDao
) {
    fun observeAccessibleNote(
        key: NoteKey
    ): Flow<NoteAccess> =
        sessionRepository.session.flatMapLatest { session ->
            when {
                session !is AccountSession.SignedIn ->
                    flowOf(NoteAccess.Denied)

                session.accountId != key.accountId ->
                    flowOf(NoteAccess.Denied)

                else ->
                    dao.observeNote(
                        accountId = key.accountId,
                        noteId = key.noteId
                    ).map { entity ->
                        if (entity == null) {
                            NoteAccess.Missing
                        } else {
                            NoteAccess.Found(entity)
                        }
                    }
            }
        }
}
~~~

Các import `Flow`, `flatMapLatest`, `flowOf` và `map` cần được thêm. Một số phiên bản coroutines yêu cầu opt-in cho `flatMapLatest`.

**Giới hạn bảo mật:** so sánh ID client-side trong ví dụ giúp UI không lấy nhầm account, nhưng backend vẫn phải kiểm tra token/quyền. Ngoài ra, `StateFlow` giữ snapshot gần nhất nên đổi session có thể còn một giá trị cũ trong thời gian ngắn trước khi collector cập nhật. Với nội dung nhạy cảm, lớp UI/root navigation phải **ẩn hoặc invalidates dữ liệu ngay tại ranh giới phiên**, không dựa duy nhất vào việc `flatMapLatest` sẽ cập nhật đủ nhanh.

### 14.1. Chuyển tài khoản phải là sự kiện rõ ràng

Một lần đổi từ A sang B cần:

1. Ngừng hoặc hủy các request/màn hình chỉ thuộc phiên A theo chính sách.
2. Làm vô hiệu token và quyền A đối với UI hiện tại.
3. Điều hướng về graph của B hoặc bước xác thực phù hợp.
4. Làm mới repository/query theo owner B.
5. Không nhập bản nháp hoặc trạng thái WorkManager A vào B.
6. Chỉ hiển thị Note B khi nguồn được phép đã xác nhận đúng account.

Truyền cả hai ID trong route **giúp kiểm tra**, nhưng không tự động xử lý vòng đời của phiên.

## 15. UiState của màn chi tiết và nguồn sự thật Room

Màn chi tiết cần mô tả đầy đủ các khả năng, vì có ID không chứng minh bản ghi tồn tại:

~~~kotlin
sealed interface NoteDetailUiState {
    object Loading : NoteDetailUiState
    object NotFound : NoteDetailUiState
    object AccessDenied : NoteDetailUiState

    data class Content(
        val note: Note
    ) : NoteDetailUiState

    data class Error(
        val retryable: Boolean
    ) : NoteDetailUiState
}
~~~

`NotFound` khác `AccessDenied` ở tầng nghiệp vụ; trong thông điệp gửi người dùng bên ngoài, sản phẩm có thể gộp chúng theo chính sách tránh tiết lộ tài nguyên.

### 15.1. Flow từ Room thay vì bản sao Note trong route

Sơ đồ:

~~~mermaid
sequenceDiagram
    participant User as Người học
    participant Nav as Navigation Compose
    participant VM as ViewModel
    participant Repo as Repository
    participant DB as Room
    User->>Nav: Chọn ghi chú A/42
    Nav->>VM: Route(accountId=A,noteId=42)
    VM->>Repo: observeAccessibleNote(A,42)
    Repo->>DB: WHERE accountId=A AND noteId=42
    DB-->>Repo: Flow<NoteEntity?>
    Repo-->>VM: Found / Missing / Denied
    VM-->>Nav: StateFlow<NoteDetailUiState>
    Nav-->>User: Content / NotFound / AccessDenied
~~~

Nếu Room có update do WorkManager đồng bộ hoặc người dùng sửa note, Flow phát snapshot mới. Màn đích không cần gọi navigate lại hay cập nhật argument chứa nội dung.

### 15.2. Không suy từ null trong Room thành 404 từ server

Một note chưa có bản cache cục bộ có thể tạo `null`. Nhưng server vẫn có thể chứa nó. Cần hợp đồng cụ thể:

- `NotCached`: không có trên thiết bị; có thể tải từ server khi mạng cho phép.
- `NotFound`: nguồn có thẩm quyền đã xác nhận không tồn tại/không được tiết lộ.
- `AccessDenied`: phiên thiếu quyền.
- `Error`: truy vấn hoặc network thực sự thất bại.

Mô hình UiState có thể mở rộng theo những phân biệt này. Không ép mọi null thành “đã xóa vĩnh viễn”.

### 15.3. Collect StateFlow theo lifecycle

Route Compose:

~~~kotlin
@Composable
fun NoteDetailRouteContent(
    viewModel: NoteDetailViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (state) {
        NoteDetailUiState.Loading ->
            CircularProgressIndicator()

        NoteDetailUiState.NotFound ->
            Text("Không tìm thấy ghi chú")

        NoteDetailUiState.AccessDenied ->
            Text("Không thể mở ghi chú này")

        is NoteDetailUiState.Content ->
            NoteDetailContent(state.note)

        is NoteDetailUiState.Error ->
            Text("Không tải được ghi chú")
    }
}
~~~

Đây là ví dụ trình bày, giả định ViewModel có `uiState: StateFlow<NoteDetailUiState>` được chuyển đổi từ `NoteAccess` và có xử lý lỗi. `NoteDetailContent()` là Composable do ứng dụng định nghĩa. Chuỗi hiển thị nên chuyển vào string resources khi bản địa hóa sản phẩm.

## 16. Cập nhật API: tránh ghi nhầm hoặc ghi đè bản mới

Khi người học sửa A/42, request phải định vị đúng khóa:

~~~http
PUT /v1/accounts/A/notes/42 HTTP/1.1
Authorization: Bearer <token-of-authorized-user>
Content-Type: application/json

{
  "title": "Coroutine nâng cao",
  "content": "Nội dung đã chỉnh sửa",
  "pinned": true,
  "expectedRevision": 5
}
~~~

Ở đây `expectedRevision=5` minh họa **kiểm soát phiên bản**, không phải tính năng tự có của PUT. Backend phải định nghĩa và thi hành điều kiện đó.

### 16.1. Khóa đúng chưa đủ để chống xung đột

Nếu hai thiết bị cùng sửa A/42, cả hai request có đúng accountId/noteId. Nhưng request cũ có thể đến sau request mới và ghi đè nội dung.

Một hợp đồng sửa có thể sử dụng:

- Số phiên bản `revision` trong body.
- HTTP `ETag` cùng `If-Match` theo chuẩn HTTP.
- Một cơ chế optimistic locking của server.
- Chiến lược hợp nhất xung đột được sản phẩm định nghĩa.

Ví dụ ý tưởng:

~~~http
PUT /v1/accounts/A/notes/42 HTTP/1.1
If-Match: "rev-5"
Authorization: Bearer <access-token>
Content-Type: application/json

{"title":"Kotlin Coroutine","content":"..."}
~~~

Server chỉ áp dụng nếu phiên bản hiện tại khớp điều kiện. Nếu không khớp, mã lỗi phù hợp có thể là `412 Precondition Failed` khi điều kiện HTTP thất bại; `409 Conflict` cũng có thể dùng theo hợp đồng xung đột nghiệp vụ.

### 16.2. API update nên lấy identity từ path hay body?

Một cách thiết kế rõ ràng:

- **Path:** `accountId` và `noteId` định danh tài nguyên.
- **Body:** những trường được phép sửa, ví dụ `title`, `content` và `pinned`.
- **Header/session:** thông tin xác thực và điều kiện phiên bản.

Nếu body cũng chứa `accountId` hoặc `noteId`, server phải quy định xử lý trường hợp chúng **không khớp** với path. Không được âm thầm lấy accountId từ body để đổi chủ sở hữu khi URL đang trỏ A/42.

Việc chuyển note sang account khác phải là nghiệp vụ riêng có ủy quyền và kiểm tra xung đột, không phải một tác dụng phụ của PUT.

### 16.3. Idempotency khi retry

WorkManager hoặc mạng yếu có thể khiến client gửi lại một request dù server đã xử lý lần đầu. Với API **tạo ghi chú**, retry POST có nguy cơ tạo hai note nếu không có cơ chế chống lặp.

Có thể chọn một trong các chiến lược:

- Client tạo ID ổn định từ đầu, dùng PUT lên tài nguyên với khóa đó theo hợp đồng.
- Backend hỗ trợ **idempotency key** cho request tạo mới.
- Server dùng một khóa nghiệp vụ duy nhất để nhận biết thao tác lặp.

Idempotency key nên gắn với đúng **tài khoản và hành động**, tránh tình trạng hai tài khoản dùng chung một key client-generated rồi server trả nhầm kết quả. Không dùng `noteId` đơn lẻ làm khóa idempotency toàn hệ thống khi noteId chỉ unique trong account.

## 17. Tạo ghi chú offline: local ID, remote ID và khóa chuẩn

Khi không có mạng, người học vẫn muốn tạo ghi chú mới và lưu vào Room. Có ít nhất hai mô hình:

### 17.1. Client-generated ID ổn định

Ứng dụng tự tạo ID khó đụng độ, ví dụ UUID:

~~~kotlin
val newKey = NoteKey(
    accountId = activeAccountId,
    noteId = java.util.UUID.randomUUID().toString()
)
~~~

Room lưu theo `(accountId, noteId)`. Khi mạng trở lại, Worker gửi cặp khóa đó đến server nếu API cho phép **client-assigned noteId**.

Ưu điểm: màn hình, outbox và WorkManager đều dùng một định danh ổn định từ khi note mới được tạo. Nhược điểm: backend phải chấp nhận cơ chế cấp ID đó và kiểm tra uniqueness, quyền, replay; không tự giả định server luôn cho client tự chọn ID.

### 17.2. Server-assigned ID khác local ID

Một mô hình khác:

~~~kotlin
data class LocalNoteIdentity(
    val accountId: String,
    val localId: String,
    val remoteNoteId: String?
)
~~~

Trước lần đồng bộ đầu, `remoteNoteId = null`. Khi server tạo note và trả ID, repository ghi mapping giữa local ID và remote ID vào Room.

**Không dùng một field `noteId` với lúc đầu là ID cục bộ, lúc sau tự biến thành ID server mà không kiểm soát ràng buộc**. Nếu đổi khóa chính, các quan hệ với bài học, bản nháp, outbox, điều hướng và attachment có thể bị đứt.

Giải pháp có thể là:

- Giữ `localId` bất biến làm primary key cục bộ; `remoteNoteId` là thuộc tính có thể null.
- Hoặc chuyển đổi khóa trong transaction có quản lý toàn bộ foreign keys/reference.
- Lưu mapping đủ để mở note từ deep link server ID và vẫn xác định đúng bản ghi Room.
- Làm rõ liệu route điều hướng dùng local ID hay remote ID.

### 17.3. Hai account có thể sinh cùng localId?

Nếu local ID là auto-increment trong bảng chỉ scoped theo account, A/1 và B/1 có thể cùng tồn tại. Mô hình vẫn đúng nếu mọi nơi dùng cặp `(accountId, localId)`. Nếu dùng UUID toàn cục, có thể giảm khả năng đụng độ nhưng vẫn cần ràng buộc owner và quyền.

**Đừng trộn** `localId=1` với `remoteNoteId="1"` chỉ vì hai giá trị tình cờ giống văn bản. Chúng thuộc hai **namespace định danh** khác nhau, phải có tên và hợp đồng rõ ràng.

## 18. WorkManager: đồng bộ đúng tài khoản và đúng ghi chú

WorkManager xử lý công việc bền vững, có thể chạy khi màn hình ghi chú đã đóng hoặc sau khi tiến trình ứng dụng được khởi động lại. Worker không nên mang toàn bộ nội dung ghi chú dài trong `Data`; chỉ cần khóa nhỏ rồi đọc Room.

~~~kotlin
import androidx.work.Data
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.workDataOf

val key = NoteKey(accountId = "A", noteId = "42")

val work = OneTimeWorkRequestBuilder<SyncNoteWorker>()
    .setInputData(
        workDataOf(
            "account_id" to key.accountId,
            "note_id" to key.noteId
        )
    )
    .build()
~~~

`SyncNoteWorker` là Worker được ứng dụng triển khai. Trong thực tế cần ràng buộc mạng, chiến lược retry, unique work phù hợp và dependency injection cho repository/session provider. Đây chỉ là ví dụ Data đầu vào.

### 18.1. Không lấy token của account B để đồng bộ note A

Tình huống:

1. Người học lưu note A/42 vào Room, `pendingSync=true`.
2. WorkManager lên lịch công việc cho A/42.
3. Người học đăng xuất A, đăng nhập B.
4. Worker A/42 bắt đầu chạy.

Nếu Worker lấy một biến global `currentToken` hiện là token của B và gửi nội dung A/42, ứng dụng đã **trộn ranh giới tài khoản**. Backend phải từ chối nếu token B không có quyền A; client cũng cần chính sách dừng/hủy/hoãn đồng bộ A.

Các lựa chọn tùy sản phẩm:

- Hủy hoặc vô hiệu hóa công việc A khi đăng xuất.
- Hoãn A đến khi có phiên A hợp lệ.
- Dùng cơ chế xác thực tác vụ nền tách biệt được ủy quyền rõ ràng và bảo vệ cẩn thận.
- Xóa hoặc mã hóa cache offline của A theo chính sách dữ liệu.

Không tự động giả định “thiết bị có mạng” đồng nghĩa Worker **có quyền gửi** mọi bản ghi trên thiết bị.

### 18.2. Phân biệt cờ pending theo chủ sở hữu

Room có thể lưu:

~~~text
(A,42,pendingSync=true)
(B,42,pendingSync=false)
~~~

Khi A/42 đồng bộ xong, câu lệnh update phải có cả hai điều kiện:

~~~sql
UPDATE notes
SET pendingSync = 0
WHERE accountId = 'A'
  AND noteId = '42';
~~~

Nếu chỉ `WHERE noteId = '42'`, Worker có thể đánh dấu nhầm note B/42 đã đồng bộ, khiến UI thông báo sai dù bản ghi B chưa được gửi.

### 18.3. Cạnh tranh giữa chỉnh sửa mới và xác nhận cũ

Giả sử Worker gửi **revision 5** của A/42. Trong khi chờ phản hồi, người học chỉnh sửa tạo **revision 6**. Nếu Worker chỉ cập nhật `pendingSync=false` cho A/42 khi server xác nhận revision 5, phiên bản 6 có thể bị đánh dấu sai là đã đồng bộ.

Cần điều kiện phiên bản:

~~~sql
UPDATE notes
SET pendingSync = 0
WHERE accountId = :accountId
  AND noteId = :noteId
  AND revision = :uploadedRevision;
~~~

Hoặc thiết kế outbox/revision riêng được transaction bảo vệ. Khóa ghép xác định đúng **bản ghi**, revision xác định đúng **phiên bản dữ liệu** được server xác nhận.

### 18.4. WorkManager Data và navigation argument đều nên nhỏ

Hai cơ chế khác nhau nhưng cùng bài học:

- Navigation `SavedStateHandle` giữ khóa màn hình, không giữ Note lớn.
- WorkManager `Data` giữ khóa công việc, không giữ bản sao dữ liệu phải đồng bộ.

Khi tác vụ chạy, repository đọc lại Room để có phiên bản phù hợp và xác minh owner/phiên. Không dùng WorkManager Data để truyền token hoặc payload nhạy cảm chưa được thiết kế bảo vệ.

## 19. Migration khi schema cũ dùng noteId là khóa đơn

Một dự án đã phát hành có thể từng chỉ hỗ trợ **một tài khoản trên thiết bị**. Schema cũ:

~~~sql
CREATE TABLE notes (
    noteId TEXT PRIMARY KEY NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL
);
~~~

Sau khi thêm nhiều tài khoản, nếu chỉ thêm cột `accountId` mà giữ primary key `noteId`, A/42 và B/42 vẫn không thể cùng tồn tại.

Schema mục tiêu:

~~~sql
CREATE TABLE notes_new (
    accountId TEXT NOT NULL,
    noteId TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    PRIMARY KEY(accountId, noteId)
);
~~~

Một migration cần trả lời **dữ liệu cũ thuộc account nào**. Không được tự gán mọi bản ghi cũ cho account A hoặc account hiện tại mà không có căn cứ.

### 19.1. Các bước migration khái niệm

1. Xác định schema version cũ và những bản ghi đã tồn tại.
2. Xác định nguồn dữ liệu đáng tin để map bản ghi cũ sang owner.
3. Thiết kế bảng mới với composite key.
4. Di chuyển dữ liệu theo transaction và xử lý trường hợp owner không xác định.
5. Cập nhật foreign keys, indexes, outbox và các bảng quan hệ.
6. Xác minh số lượng/hàm băm dữ liệu theo các bản ghi trước/sau.
7. Chỉ hoàn tất migration sau khi dữ liệu được kiểm chứng; có chính sách rollback/phục hồi phù hợp.
8. Kiểm thử nâng cấp từ các phiên bản app cũ có dữ liệu thực.

Không chép SQL ví dụ làm migration thật nếu dữ liệu cũ không có accountId. **Không có dữ liệu owner thì không thể suy ra một cách an toàn**; cần quyết định sản phẩm và có thể yêu cầu người dùng liên kết lại dữ liệu.

### 19.2. Những nơi khác cần đổi theo khóa ghép

Không chỉ bảng `notes`:

- `note_attachments` tham chiếu note.
- `note_tags` và bảng nối nhiều-nhiều.
- `pending_sync_operations` / outbox.
- Local cache keys và in-memory maps.
- Navigation routes hoặc deep links cũ.
- WorkManager request names và input Data.
- Analytics events chỉ được giữ ID đã ẩn danh/an toàn theo policy.
- Server request deduplication/idempotency.
- Tất cả DAO `UPDATE/DELETE/SELECT` dùng noteId.

Một migration chỉ đổi entity nhưng quên `DELETE WHERE noteId = ...` có thể gây lỗi mất dữ liệu sau phát hành.

## 20. Những lỗi thiết kế thường gặp

### 20.1. Nghĩ noteId là duy nhất toàn cục vì dữ liệu test chưa trùng

Test với chỉ A/1, A/2, A/3 sẽ không làm lộ lỗi. Luôn thêm B/1 vào fixture để xác minh ranh giới.

### 20.2. Truyền accountId trong URL rồi tin đó là danh tính người gọi

Client có thể sửa URL. Backend phải xác định principal từ cơ chế xác thực và kiểm tra quyền trên account/note.

### 20.3. Để DAO đọc noteId đơn lẻ

Khi database có nhiều tài khoản, `WHERE noteId = ?` có thể trả dữ liệu sai chủ. Dùng khóa ghép hoặc một repository đã khóa scope hợp lệ.

### 20.4. Cache bằng noteId và không xóa sau logout

Một map `cache["42"]` có thể chứa note A nhưng được hiển thị khi B mở note 42. Key phải đủ phạm vi, đồng thời cache có chính sách vô hiệu hóa theo phiên.

### 20.5. Dùng title hoặc list index làm noteId

Danh sách có thể sắp xếp lại; title có thể đổi và trùng. ID phải ổn định theo contract.

### 20.6. Đổi kiểu ID ngầm từ Long sang String

Khi backend đổi định dạng mã, client có thể làm tròn/ép sai giá trị hoặc làm mất số 0 đầu. Thống nhất kiểu JSON/Kotlin/Room theo hợp đồng.

### 20.7. Trộn localId với remoteNoteId

Nếu server cấp mã sau khi tạo offline, một local row có thể cần mapping. Không tự overwrite key mà bỏ quên foreign keys, pending work hoặc route đang mở.

### 20.8. Mark pendingSync=false khi server chỉ nhận request

Chỉ đánh dấu đồng bộ khi đã có xác nhận đúng bản ghi/phiên bản. HTTP request thành công nhưng logic server chưa commit theo contract cần được phân biệt.

### 20.9. Worker chạy A nhưng lấy credential B

Account identity phải gắn với work item và quyền hiện hành. Không dùng token global bất kỳ để gửi dữ liệu từ owner khác.

### 20.10. Chỉ kiểm tra quyền trong Compose

UI có thể bị gọi qua deep link hoặc API trực tiếp. Hãy bảo vệ ở repository/backend và kiểm tra từng object tại server.

### 20.11. Không định nghĩa hành vi 403/404

Client có thể nhầm “không có quyền” với “đã xóa”, rồi xóa nhầm bản cache. Hợp đồng phải quy định trạng thái lỗi và khả năng làm mới.

### 20.12. Truyền dữ liệu lớn qua Navigation hoặc WorkManager Data

Cả hai nên mang định danh nhỏ trong tình huống này, rồi tải dữ liệu từ Room. Không sử dụng route làm cơ sở dữ liệu tạm.

### 20.13. Thay accountId của NoteEntity như một field thông thường

Với composite primary key, đổi accountId là đổi định danh. Chuyển dữ liệu giữa tài khoản cần nghiệp vụ riêng, kiểm tra quyền và xử lý xung đột.

### 20.14. Bỏ qua revision khi xử lý retry

Khóa `(accountId, noteId)` chỉ giúp gửi đúng bản ghi; không bảo đảm phiên bản được gửi là mới nhất. Cần snapshot/revision hoặc cơ chế đồng bộ chống ghi đè.

## 21. Kiểm thử hợp đồng và tính cô lập tài khoản

Một bộ test tốt phải kiểm tra **định vị đúng bản ghi**, **phân quyền đúng**, **dữ liệu đúng phiên** và **đồng bộ đúng version**.

### 21.1. Ma trận test

| Tình huống | Dữ liệu / thao tác | Kỳ vọng |
|---|---|---|
| Hai account trùng noteId | A/42 và B/42 | Được lưu thành hai bản ghi độc lập |
| GET đúng phạm vi | Token A, GET A/42 | Trả nội dung A/42 |
| GET sai phạm vi | Token A, GET B/42 | Bị từ chối theo policy, không trả B/42 |
| UPDATE sai phạm vi | Token A, PUT B/42 | Không làm thay đổi B/42 |
| DELETE thiếu account scope | Thử query chỉ noteId 42 | Test phát hiện thao tác có thể ảnh hưởng cả hai |
| Room DAO A/42 | Có A/42, B/42 | Chỉ phát A/42 |
| Cache hai khóa | Lưu A/42 và B/42 | Không ghi đè nhau |
| Navigation typed route | Mở A/42 | Đọc đúng hai ID từ back stack |
| Deep link bị sửa | Đổi A/42 thành B/42 | Không vượt qua xác thực/phân quyền |
| Đăng xuất A, đăng nhập B | Màn A/42 còn trong back stack | Không hiển thị dữ liệu riêng tư A |
| System process recreation | Route A/42 được khôi phục | Truy vấn lại Room; không cần serialized Note |
| Offline, note đã cache | A/42 trong Room, mất mạng | Có thể đọc A/42 nếu phiên được phép |
| Offline, chưa có cache | A/99 không có trong Room | Trạng thái NotCached/không tải được, không tự suy 404 server |
| Worker A/42 chạy sau logout | B hiện là active session | Không gửi A/42 bằng token B |
| Worker ack revision cũ | Server ack rev 5, Room có rev 6 | Vẫn pending cho rev 6 |
| Retry POST tạo note | Cùng idempotency key | Không tạo bản ghi trùng |
| Cùng noteId ở hai account khi migrate | Bảng mới có A/42 và B/42 | Không xung đột composite key |
| API response sai khóa | GET A/42 nhưng body ghi B/42 | Client phát hiện lỗi giao thức, không ghi nhầm Room |

### 21.2. Room test với dữ liệu A/42 và B/42

Một fixture đơn giản:

~~~kotlin
val noteA = NoteEntity(
    accountId = "A",
    noteId = "42",
    lessonId = "7",
    title = "Coroutine cơ bản",
    content = "A content",
    pinned = false,
    pendingSync = true,
    revision = 2
)

val noteB = noteA.copy(
    accountId = "B",
    title = "Room thực hành",
    content = "B content",
    pendingSync = false
)
~~~

Kiểm thử khái niệm:

~~~kotlin
@Test
fun twoAccountsCanOwnTheSameNoteId() = runTest {
    dao.upsert(noteA)
    dao.upsert(noteB)

    val a = dao.observeNote("A", "42").first()
    val b = dao.observeNote("B", "42").first()

    assertEquals("Coroutine cơ bản", a?.title)
    assertEquals("Room thực hành", b?.title)
    assertEquals("A", a?.accountId)
    assertEquals("B", b?.accountId)
}
~~~

Test này cần setup Room in-memory database, DAO thật, JUnit, coroutine-test và import `first()`. Trong production, test thêm `deleteNote("A","42")` không được xóa B/42.

### 21.3. Contract test cho authorization

Với fake server hoặc môi trường test:

~~~text
Given:
  Account A owns note 42.
  Account B owns another note 42.
  Token T_A only has permission on A.

When:
  T_A requests GET /v1/accounts/B/notes/42

Then:
  Response follows the 403/404 concealment policy.
  Response never contains the title/content of B/42.
  No mutation is applied.
~~~

Không chỉ assert HTTP status. Cần xác minh **không có nội dung riêng tư**, không có side effect ghi dữ liệu và log/analytics không vô tình để lộ payload.

### 21.4. Test đổi tài khoản trong ViewModel

Trình tự:

~~~text
1. Session = A, route = A/42.
2. Repository phát Found(A/42).
3. UI hiển thị ghi chú A.
4. Session chuyển SignedOut.
5. UI ngừng hiển thị Content A.
6. Session = B.
7. Route A/42 phải bị từ chối hoặc chuyển về graph hợp lệ.
8. Nếu mở route B/42, UI chỉ nhận Found(B/42).
9. Một Flow/request A cũ hoàn tất muộn không được ghi đè B.
~~~

Đặt ràng buộc này ở cấp ViewModel/repository/root navigation; test UI chỉ là một phần. `flatMapLatest` hỗ trợ hủy nguồn cũ, nhưng cần test cả tình huống StateFlow đã cache giá trị trước khi session đổi.

### 21.5. Test WorkManager và revision

Giả lập:

~~~text
Room: (A,42,revision=5,pending=true)
Worker snapshot rev 5 -> server.
User saves rev 6 -> Room revision=6,pending=true.
Server acknowledges rev 5.
Worker executes conditional update revision=5.
Affected rows = 0.
Room still revision=6,pending=true.
~~~

Đây là một kết quả **đúng**: revision 6 vẫn cần đồng bộ. Nếu test thấy `pending=false`, WorkManager hoặc DAO đang đánh dấu sai phiên bản.

## 22. Bài thực hành: thiết kế hợp đồng API cho hai tài khoản

**Bối cảnh:** Một ứng dụng học tập Android bằng Kotlin và Jetpack Compose có đăng nhập nhiều tài khoản. Room lưu ghi chú để dùng khi không có mạng. WorkManager đồng bộ những thay đổi khi kết nối quay lại. Máy chủ quy định `noteId` chỉ duy nhất trong mỗi account.

Dữ liệu:

| accountId | noteId | title | revision | pendingSync |
|---|---|---|---:|---|
| A | 42 | Coroutine cơ bản | 5 | true |
| A | 43 | StateFlow | 1 | false |
| B | 42 | Room thực hành | 3 | false |
| B | 44 | Navigation | 2 | true |

**Yêu cầu thực hành:**

1. Giải thích vì sao `noteId=42` không xác định được một ghi chú duy nhất trong toàn hệ thống.
2. Viết `data class NoteKey(val accountId: String, val noteId: String)` và tạo các khóa cho A/42, B/42.
3. Đề xuất GET/PUT/DELETE endpoints với accountId và noteId trong path.
4. Viết mô tả OpenAPI về phạm vi duy nhất của noteId; xác định response 200, 401, 403/404.
5. Viết Retrofit interface nhận hai path parameters, không truyền toàn bộ Note qua URL.
6. Tạo Room entity với composite primary key và DAO query theo cả hai ID.
7. Thiết kế repository chỉ phát dữ liệu khi phiên hiện hành được phép truy cập account.
8. Viết type-safe Navigation Compose route truyền đúng hai mã.
9. Xác định hành vi khi token A yêu cầu B/42, khi route A/42 vẫn còn sau logout và khi deep link bị sửa.
10. Thiết kế đồng bộ A/42 revision 5 nhưng người học đã sửa lên revision 6 trước khi server trả kết quả.
11. Chỉ ra khi nào cần phân biệt localId và remoteNoteId trong chức năng tạo ghi chú ngoại tuyến.
12. Viết ít nhất tám ca test bao gồm ID trùng account khác, xóa đúng scope, retry và unauthorized.

### 22.1. Gợi ý tự đối chiếu

Cặp khóa đúng:

~~~kotlin
data class NoteKey(
    val accountId: String,
    val noteId: String
)

check(NoteKey("A", "42") != NoteKey("B", "42"))
~~~

Room:

~~~kotlin
@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String
)
~~~

DAO:

~~~kotlin
@Query(
    "SELECT * FROM notes " +
    "WHERE accountId = :accountId AND noteId = :noteId"
)
fun observe(
    accountId: String,
    noteId: String
): Flow<NoteEntity?>
~~~

REST:

~~~text
GET    /v1/accounts/A/notes/42
PUT    /v1/accounts/A/notes/42
DELETE /v1/accounts/A/notes/42
~~~

**Điểm quan trọng:** các đoạn code trong phần tự đối chiếu là phương án rút gọn; trong ứng dụng thật cần thêm xác thực, kiểm tra quyền ở backend, phiên bản bản ghi, xử lý lỗi và trạng thái offline. Nếu test cho token A gửi B/42 trả về nội dung B, đó là lỗi phân quyền, không chỉ lỗi điều hướng.

### 22.2. Câu hỏi mở rộng

Giả sử kiến trúc backend thay đổi từ noteId là số tăng trong account sang ID opaque duy nhất toàn cục. Bạn có bỏ accountId khỏi URL không? Hãy nêu **các điều kiện** khiến quyết định đó an toàn, các schema/database indexes phải thay đổi và lý do **không được bỏ kiểm tra quyền**. Với những deep link cũ dạng A/42, bạn sẽ giữ khả năng mở lại bằng cách nào mà không trỏ nhầm note mới?

## 23. Checklist rà soát khi triển khai

- [ ] Đã ghi rõ phạm vi duy nhất của noteId: toàn cục hay theo account.
- [ ] Nếu noteId theo account, định danh đầy đủ là cặp `(accountId, noteId)`.
- [ ] Mã trong REST path, Kotlin, Room và WorkManager cùng một hợp đồng kiểu dữ liệu/phạm vi.
- [ ] Không dùng title, list index hoặc chuỗi hiển thị làm note ID.
- [ ] Không tự suy rằng accountId trên URL chứng minh quyền truy cập.
- [ ] Backend xác thực token và kiểm tra quyền trên account/note cho mọi GET/PUT/PATCH/DELETE.
- [ ] Có chính sách nhất quán cho 401/403/404 và việc che sự tồn tại tài nguyên.
- [ ] Room dùng composite primary key nếu mã chỉ unique trong account.
- [ ] Tất cả SELECT/UPDATE/DELETE có điều kiện đúng phạm vi.
- [ ] Cache và repository không dùng noteId đơn lẻ khi có thể đụng độ giữa tài khoản.
- [ ] Navigation chỉ truyền khóa nhỏ, không serializing Note lớn hoặc token.
- [ ] SavedStateHandle phục hồi route nhỏ; màn đích truy vấn lại Room.
- [ ] Đổi account/logout vô hiệu hóa quyền xem dữ liệu cũ, gồm cả cached StateFlow/back stack.
- [ ] Offline tạo note có chiến lược localId/remoteId rõ ràng.
- [ ] WorkManager chỉ gửi dữ liệu khi có quyền tương ứng với owner.
- [ ] Worker xác nhận đúng revision trước khi xóa cờ pendingSync.
- [ ] Tác vụ retry có idempotency/optimistic locking theo hợp đồng phù hợp.
- [ ] Migration từ noteId đơn sang composite key có mapping owner đáng tin.
- [ ] Test có ít nhất A/42 và B/42, không chỉ dữ liệu một account.
- [ ] Deep link, lỗi parse và các ID không hợp lệ được xử lý như đầu vào không tin cậy.
- [ ] Đã kiểm thử offline, process recreation, cập nhật Room và đồng bộ nền trên thiết bị.

## 24. Tài liệu tham khảo

- [OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): kiểm tra quyền theo từng đối tượng được truy cập qua API.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): mô tả đường dẫn, parameters, response schema và security.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html): ý nghĩa các phương thức và mã trạng thái HTTP.
- [Android Developers — Room entities](https://developer.android.com/training/data-storage/room/defining-data): primary key, composite primary keys và cấu trúc entity.
- [Android Developers — Access data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data): DAO, queries, suspend và Flow.
- [Android Developers — Architecture data layer](https://developer.android.com/topic/architecture/data-layer): repository, nguồn sự thật và offline-first.
- [Android Developers — Navigation type safety](https://developer.android.com/guide/navigation/design/type-safety): route theo kiểu và tham số nhỏ.
- [Android Developers — Pass data between destinations](https://developer.android.com/guide/navigation/use-graph/pass-data): dùng khóa tối thiểu, tải dữ liệu ở màn đích.
- [Android Developers — SavedStateHandle](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate): khôi phục tham số màn hình trong ViewModel.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền có ràng buộc, retry và persistence.
- [Retrofit — Declarative HTTP API](https://square.github.io/retrofit/): cách định nghĩa các HTTP methods và `@Path`.
- [Kotlin — Data classes](https://kotlinlang.org/docs/data-classes.html): equality và value-object với nhiều trường.

**Ghi nhớ:** `noteId` chỉ là **mã ghi chú**; nó chỉ trở thành định danh đủ khi biết phạm vi duy nhất mà hệ thống cam kết. Nếu noteId chỉ unique trong một tài khoản, hãy dùng **`NoteKey(accountId, noteId)`** xuyên suốt REST, repository, Room, navigation và WorkManager. Mặt khác, **định danh đúng không đồng nghĩa có quyền truy cập**: client phải dùng phiên hiện hành, backend phải kiểm tra ủy quyền trên tài nguyên. Thiết kế rõ ràng từ hợp đồng API giúp tránh đọc nhầm, ghi đè hoặc đồng bộ dữ liệu giữa hai tài khoản, nhất là khi ứng dụng Android chạy offline và người dùng chuyển phiên.
