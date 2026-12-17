# Gọi API bằng Retrofit và OkHttp rồi ánh xạ JSON sang mô hình Kotlin

Ứng dụng sổ tay Android đã lưu được ghi chú trên thiết bị bằng **Room**. Khi có mạng, ứng dụng cần tải ghi chú từ máy chủ để hiển thị hoặc chuẩn bị đồng bộ. Máy chủ trả **JSON**, chẳng hạn:

```json
{
  "id": "note-02",
  "title": "Họp nhóm Android",
  "body": "Chuẩn bị bản demo Kotlin và Jetpack Compose.",
  "updated_at": "2026-12-15T10:30:00Z"
}
```

Đoạn JSON này **chưa phải** đối tượng Kotlin mà UI nên sử dụng trực tiếp. Ứng dụng cần gửi yêu cầu HTTP, đọc phản hồi, chuyển JSON thành **DTO (Data Transfer Object)**, kiểm tra dữ liệu, rồi ánh xạ sang **domain model** phù hợp. Khi không có mạng, server báo lỗi hoặc JSON thiếu trường, ứng dụng phải phản hồi có chủ đích thay vì crash hoặc biến lỗi thành “Danh sách trống”.

Bài thuộc chương **Kết nối mạng** của module **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng Android bằng Kotlin và Jetpack Compose, tổ chức ViewModel/luồng dữ liệu, lưu bằng Room, đồng bộ ngoại tuyến với WorkManager, kiểm thử và phát hành. Trọng tâm của bài là **Retrofit + OkHttp + chuyển đổi JSON sang Kotlin**. Việc đồng bộ hai chiều đầy đủ và xử lý xung đột được giới thiệu như bước phát triển tiếp theo, không nhầm với một lần gọi GET thành công.

> **Lưu ý:** `https://api.example.com/`, đường dẫn `/v1/notes` và các JSON dưới đây là **hợp đồng API giả định để học tập**, không phải dịch vụ công cộng có thể gọi trực tiếp. Bạn cần dùng backend của dự án hoặc **MockWebServer** trong bài thực hành. Ví dụ Gradle dùng tên dependency hoặc phiên bản minh họa; phải đối chiếu tính tương thích với cấu hình dự án.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt vai trò của **HTTP**, **OkHttp**, **Retrofit**, **converter JSON**, **DTO**, **domain model** và **repository**.
2. Khai báo quyền `INTERNET`, URL HTTPS và dependency phù hợp trong Android.
3. Định nghĩa API bằng `@GET`, `@POST`, `@Path`, `@Query`, `@Body` và hàm `suspend`.
4. Tạo `OkHttpClient` tái sử dụng với timeout, interceptor và cấu hình logging an toàn.
5. Tạo `Retrofit` sử dụng `OkHttpClient` và `GsonConverterFactory` để giải mã JSON.
6. Dùng `@SerializedName` ánh xạ `updated_at` của JSON sang thuộc tính Kotlin `updatedAt`.
7. Tách **DTO không tin cậy** khỏi **Note domain model**; kiểm tra id, title, body và những trường bắt buộc.
8. Phân biệt phản hồi HTTP không thành công, lỗi kết nối, JSON không hợp lệ và dữ liệu nghiệp vụ thiếu.
9. Đặt hoạt động gọi API trong tầng data/repository, không gọi trực tiếp khi composable recompose.
10. Đưa kết quả về ViewModel/StateFlow và biểu diễn `Loading`, `Data`, `Empty`, `Error` bằng Compose.
11. Biết cách để Room làm nguồn dữ liệu khi phát triển offline-first và WorkManager xử lý đồng bộ bền vững.
12. Kiểm thử yêu cầu HTTP và parser bằng MockWebServer, không phụ thuộc dịch vụ mạng thật.
13. Tránh đưa token hoặc nội dung ghi chú nhạy cảm vào log, dùng HTTP không mã hóa hay retry yêu cầu ghi thiếu idempotency.

**Điều kiện:** Đã có dự án Android với Kotlin, Jetpack Compose, coroutines, ViewModel; hiểu JSON cơ bản và khái niệm HTTP GET/POST. Không cần có backend thật để làm các bài test tĩnh với JSON mẫu.

## 2. Đường đi của dữ liệu từ UI đến HTTP

Ứng dụng có thể tổ chức:

```mermaid
flowchart TD
    UI["Compose UI"] -->|"Refresh"| VM["NotesViewModel"]
    VM --> REPO["NotesRepository"]
    REPO --> REMOTE["NotesRemoteDataSource"]
    REMOTE --> RETRO["Retrofit interface"]
    RETRO --> OK["OkHttpClient"]
    OK --> HTTPS["HTTPS / API server"]
    HTTPS -->|"HTTP + JSON"| OK
    OK --> RETRO
    RETRO -->|"NoteDto"| REMOTE
    REMOTE -->|"map/validate"| REPO
    REPO -->|"Note domain"| VM
    VM -->|"StateFlow"| UI
```

Một lần gọi API gồm các bước:

1. Người dùng mở màn hình ghi chú hoặc chọn Làm mới.
2. ViewModel yêu cầu repository lấy dữ liệu.
3. Repository dùng remote data source để gọi API.
4. Retrofit tạo HTTP request từ khai báo interface.
5. OkHttp xử lý kết nối, TLS, timeout, interceptor, cache nếu được cấu hình.
6. Server trả trạng thái HTTP, headers và JSON body.
7. Converter của Retrofit biến JSON thành DTO Kotlin.
8. Repository **kiểm tra DTO và ánh xạ** thành mô hình domain.
9. ViewModel cập nhật UI state.
10. Compose hiển thị theo state, **không tự thực hiện network I/O trong quá trình render**.

### 2.1. Trách nhiệm của từng thành phần

| Thành phần | Làm gì? | Không nên làm gì? |
| --- | --- | --- |
| **OkHttp** | Gửi yêu cầu HTTP, TLS, connection pooling, interceptor, timeout. | Tự quyết định quy tắc nghiệp vụ “tiêu đề ghi chú hợp lệ”. |
| **Retrofit** | Chuyển khai báo Kotlin interface thành yêu cầu HTTP, phối hợp converter. | Quyết định cách ViewModel hiện lỗi nhập liệu. |
| **JSON converter** | Đọc/ghi JSON theo DTO đã khai báo. | Tự bảo đảm mọi dữ liệu từ server đều hợp lệ về nghiệp vụ. |
| **DTO** | Mô tả hình dạng dữ liệu trên đường truyền. | Trở thành state UI chính chỉ vì converter tạo được đối tượng. |
| **Mapper** | Kiểm tra, chuẩn hóa và đổi DTO thành domain model. | Bỏ qua các trường quan trọng bị null rồi âm thầm dùng chuỗi rỗng. |
| **Repository** | Ẩn nguồn dữ liệu, xử lý lỗi/chính sách cache, cung cấp API cho ViewModel. | Buộc UI biết `ResponseBody` hay chi tiết interceptor. |
| **ViewModel** | Điều phối tải, giữ trạng thái màn hình bằng StateFlow. | Giữ Activity Context hoặc tự xây OkHttpClient trong `onClick`. |
| **Compose** | Hiển thị loading/data/empty/error và phát callback. | Gọi Retrofit trực tiếp trong thân composable. |

Android Developers khuyến nghị tầng data expose dữ liệu và thao tác qua repository, còn khi muốn offline-first thì thường chọn nguồn dữ liệu cục bộ làm nguồn sự thật. [Xem hướng dẫn Data layer](https://developer.android.com/topic/architecture/data-layer).

## 3. Cấu trúc HTTP và JSON cần hiểu

Giả sử hợp đồng backend sổ tay như sau:

| Phương thức | Đường dẫn | Ý nghĩa | Phản hồi minh họa |
| --- | --- | --- | --- |
| `GET` | `/v1/notes?limit=20` | Lấy trang đầu danh sách ghi chú. | `200` và JSON chứa `items`, `next_cursor`. |
| `GET` | `/v1/notes/note-02` | Lấy một ghi chú theo id. | `200` và Note JSON; `404` nếu không có. |
| `POST` | `/v1/notes` | Tạo một ghi chú trên server. | `201` và Note JSON. |
| `PUT` | `/v1/notes/note-02` | Thay thế/cập nhật theo hợp đồng server. | `200` hoặc `204` theo API thực tế. |

Đây là **hợp đồng ví dụ**, không khẳng định mọi REST API dùng đúng các status code này. Server phải định nghĩa cụ thể hành vi của POST/PUT/PATCH, versioning, idempotency và quyền truy cập.

### 3.1. Một JSON trang danh sách

```json
{
  "items": [
    {
      "id": "note-01",
      "title": "Kế hoạch học Compose",
      "body": "Viết màn hình danh sách ghi chú.",
      "updated_at": "2026-12-14T09:00:00Z"
    },
    {
      "id": "note-02",
      "title": "Họp nhóm Android",
      "body": "Thử gọi API bằng Retrofit và OkHttp.",
      "updated_at": "2026-12-15T10:30:00Z"
    }
  ],
  "next_cursor": null
}
```

Đọc ví dụ:

- `items` là mảng các đối tượng ghi chú.
- `id` là định danh logic của ghi chú; dùng để GET, lưu và đối chiếu Room.
- `title` và `body` là các trường văn bản.
- `updated_at` là tên khóa JSON **snake_case**.
- `next_cursor` là dấu chỉ trang tiếp theo; `null` trong ví dụ nghĩa là không có trang tiếp theo theo hợp đồng đã chọn.

### 3.2. Response HTTP không đồng nghĩa dữ liệu hợp lệ

Một response có ba nhóm thông tin:

1. **Status code:** ví dụ `200`, `401`, `404`, `500`.
2. **Headers:** ví dụ `Content-Type: application/json`, `ETag`, `Retry-After` nếu API cung cấp.
3. **Body:** JSON có thể hợp lệ, thiếu trường, sai kiểu hoặc rỗng.

`HTTP 200` nghĩa là lớp HTTP đã trả phản hồi thành công theo status, **không có nghĩa nội dung JSON đã đúng quy tắc nghiệp vụ**. Ngược lại `404` không nhất thiết là ứng dụng không có mạng; server có thể đã nhận request và trả lời “không thấy ghi chú”.

### 3.3. Phân biệt lỗi transport, HTTP và dữ liệu

| Trường hợp | Ví dụ | Tầng xử lý |
| --- | --- | --- |
| **Transport/network** | Mất Wi-Fi, DNS lỗi, kết nối bị reset, timeout. | OkHttp/Retrofit phát IOException; repository chuyển thành lỗi mạng. |
| **HTTP không thành công** | `401`, `403`, `404`, `429`, `500`. | Retrofit nhận response; repository phân nhánh theo status. |
| **JSON sai cấu trúc** | Server gửi `"items": 42` thay vì mảng. | Converter có thể ném lỗi parse/conversion. |
| **DTO thiếu trường** | JSON có `title: null`. | Mapper kiểm tra và trả lỗi dữ liệu. |
| **Dữ liệu hợp lệ** | JSON đúng schema và quy tắc domain. | DTO → domain; ViewModel hiển thị. |

**Không biến mọi ngoại lệ thành “Không có ghi chú”.** Một danh sách rỗng hợp lệ và một request thất bại cần có UX khác nhau.

## 4. Khai báo quyền mạng và HTTPS

Trong `AndroidManifest.xml`, ứng dụng muốn sử dụng internet cần khai báo:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.INTERNET" />

    <application
        ... >
        <!-- Activity của ứng dụng -->
    </application>
</manifest>
```

`INTERNET` là **normal permission**, không phải quyền cần hiện hộp thoại xin phép runtime. `ACCESS_NETWORK_STATE` cũng là normal permission nếu ứng dụng cần xem trạng thái kết nối qua API phù hợp; không bắt buộc chỉ để gửi một GET.

**Ưu tiên HTTPS** với chứng chỉ server hợp lệ. Đừng chuyển sang HTTP cleartext hoặc bỏ kiểm tra TLS chỉ vì emulator báo lỗi kết nối. Khi dùng backend phát triển tại máy tính riêng, cấu hình host, chứng chỉ và network security configuration cho đúng môi trường dev; không mở rộng ngoại lệ bảo mật sang bản phát hành mà không có lý do.

Tài liệu: [Connect to the network](https://developer.android.com/develop/connectivity/network-ops/connecting), [Android security best practices](https://developer.android.com/privacy-and-security/security-tips).

### 4.1. URL gốc khác đường dẫn API

Retrofit cần một `baseUrl` hợp lệ, ví dụ:

```text
Base URL:  https://api.example.com/
Endpoint:  v1/notes/note-02
Full URL:  https://api.example.com/v1/notes/note-02
```

**Base URL phải kết thúc bằng dấu `/`.** Nếu API có prefix `/v1/` trong baseUrl, cần nhất quán với đường dẫn ở annotation:

```text
Hợp lệ: baseUrl = https://api.example.com/v1/
        @GET("notes/{id}")

Hợp lệ: baseUrl = https://api.example.com/
        @GET("v1/notes/{id}")
```

Một đường dẫn annotation bắt đầu bằng dấu `/` sẽ được xử lý như đường dẫn tuyệt đối trên host và có thể bỏ prefix path của base URL. Không nối URL bằng chuỗi tùy tiện khi Retrofit đã hỗ trợ `@Path` và `@Query`.

## 5. Thêm Retrofit, OkHttp và Gson converter

Retrofit do Square phát triển; OkHttp là HTTP client nền tảng mà Retrofit thường sử dụng. Gson converter là một lựa chọn để giải mã JSON. **Moshi** hoặc **kotlinx.serialization** cũng có thể được dùng khi dự án đã thống nhất converter tương ứng; đừng cài đồng thời nhiều converter chỉ để “thử” rồi phụ thuộc vào thứ tự đăng ký.

Ví dụ dependency Kotlin DSL, dùng biến version để tránh ghi cứng một tập phiên bản không tương thích:

```kotlin
dependencies {
    // Phiên bản Retrofit 3.0.0 là một mốc phát hành
    // được kiểm tra trong tài liệu của Square.
    implementation("com.squareup.retrofit2:retrofit:3.0.0")
    implementation("com.squareup.retrofit2:converter-gson:3.0.0")

    // Chọn phiên bản OkHttp phù hợp với Retrofit/dự án,
    // hoặc dùng OkHttp BOM theo tài liệu phát hành hiện tại.
    implementation("com.squareup.okhttp3:okhttp:<compatible-version>")
    implementation(
        "com.squareup.okhttp3:logging-interceptor:<compatible-version>"
    )

    // Chỉ dùng trong kiểm thử: chọn cùng dòng version OkHttp.
    testImplementation(
        "com.squareup.okhttp3:mockwebserver3:<compatible-version>"
    )
}
```

**Phải thay `<compatible-version>` bằng một phiên bản thực tế trước khi build.** Không đưa literal placeholder này vào `build.gradle.kts` và mong Gradle resolve thành công. Nếu dùng version catalog, cấu hình `libs.retrofit`, `libs.okhttp`… rồi khai báo aliases thay vì hardcode.

Đối với Retrofit 3.0.0, các dependency cập nhật và API tương thích phải được kiểm tra trong release notes của Retrofit. OkHttp 5 có **MockWebServer3** khác package của các ví dụ MockWebServer cũ; phần kiểm thử dưới đây dùng kiểu API **mockwebserver3**.

- [Retrofit repository và releases](https://github.com/square/retrofit).
- [OkHttp documentation](https://square.github.io/okhttp/).
- [OkHttp GitHub và MockWebServer](https://github.com/square/okhttp).

### 5.1. Tại sao cần converter?

Nếu interface Retrofit trả về `NoteDto`, thư viện phải biết cách biến body JSON thành object. `GsonConverterFactory` cung cấp cơ chế này:

```kotlin
Retrofit.Builder()
    .baseUrl("https://api.example.com/")
    .addConverterFactory(GsonConverterFactory.create())
    .build()
```

Không có converter phù hợp, Retrofit có thể không tạo được service method trả về một DTO phức tạp. Với dữ liệu thô có thể dùng `ResponseBody`, nhưng bài học chủ ý phân biệt **JSON parsing** và **domain mapping**.

## 6. DTO: mô hình biên giới của dữ liệu JSON

Đầu tiên định nghĩa DTO để phản ánh các trường thực tế từ server.

```kotlin
import com.google.gson.annotations.SerializedName

data class NoteDto(
    @SerializedName("id")
    val id: String? = null,

    @SerializedName("title")
    val title: String? = null,

    @SerializedName("body")
    val body: String? = null,

    @SerializedName("updated_at")
    val updatedAt: String? = null
)

data class NotesPageDto(
    @SerializedName("items")
    val items: List<NoteDto>? = null,

    @SerializedName("next_cursor")
    val nextCursor: String? = null
)

data class CreateNoteRequest(
    @SerializedName("title")
    val title: String,

    @SerializedName("body")
    val body: String
)
```

**Vì sao hầu hết trường response được khai báo nullable?**

Một server có thể trả payload không như mong đợi: thiếu field, trả `null` hoặc chuyển đổi schema. Gson có thể tạo object mà thuộc tính Kotlin được khai báo non-null vẫn nhận giá trị null trên thực tế nếu bypass constructor/kiểm tra null ở runtime. Đó là lý do **DTO ở biên mạng nên biểu diễn được dữ liệu không hoàn chỉnh**, và mapper phải xác thực.

Với `CreateNoteRequest`, ứng dụng **tự kiểm soát** nội dung request nên thuộc tính có thể non-null và được validation trước khi gửi.

### 6.1. `@SerializedName` giải quyết chuyện gì?

Tên Kotlin dùng `updatedAt`, còn JSON dùng `updated_at`:

```json
{"updated_at":"2026-12-15T10:30:00Z"}
```

Gson đọc giá trị của `updated_at` vào `NoteDto.updatedAt` nhờ annotation. Cũng có thể cấu hình field naming policy toàn cục, nhưng annotation dễ nhìn khi chỉ có vài field.

Nếu server đổi field thành `last_modified`, bạn phải cập nhật DTO/contract mapping, **không nhất thiết sửa domain/UI**.

### 6.2. Nullable không phải thay thế validation

Đoạn sau giúp app không crash ở bước parse nhưng không đảm bảo dữ liệu đúng:

```kotlin
val title: String? = null
```

Mapper vẫn phải quyết định:

- Không có id → không thể định danh bản ghi.
- Title là chuỗi trống → dữ liệu có thể không hợp lệ theo quy tắc sổ tay.
- Body null → có thể là lỗi contract hoặc được phép như body rỗng, tùy API.
- Updated time không hợp lệ → cần chính sách parse hoặc error rõ.

**Đừng tự động thay mọi null thành `""`**; cách đó có thể biến một payload lỗi thành ghi chú tưởng như hợp lệ và ghi nhầm vào Room.

## 7. Định nghĩa domain model độc lập Retrofit/Gson

Model domain mô tả dữ liệu mà ứng dụng tin dùng:

```kotlin
data class Note(
    val id: String,
    val title: String,
    val body: String,
    val updatedAtIso: String
)

data class NotePage(
    val notes: List<Note>,
    val nextCursor: String?
)
```

Domain model:

- Không có `@SerializedName`.
- Không phụ thuộc `retrofit2.Response`.
- Không mang `android.content.Context`.
- Có id ổn định cho Room, Compose list key và điều hướng.
- Có thể được kiểm thử/khởi tạo thuần Kotlin.

`updatedAtIso` được giữ như chuỗi ISO 8601 để ví dụ tập trung vào mapping JSON. Với sản phẩm thật, cân nhắc parse thành một kiểu thời gian thích hợp, xử lý timezone và định dạng ở UI. Nếu dùng `java.time.Instant`, lưu ý yêu cầu API level hoặc core library desugaring của dự án.

### 7.1. Mapper kiểm tra dữ liệu trước khi tin

```kotlin
class InvalidNotePayload(
    message: String
) : IllegalArgumentException(message)

fun NoteDto.toDomain(): Note {
    val safeId = id
        ?.trim()
        ?.takeIf { it.isNotEmpty() }
        ?: throw InvalidNotePayload("Thiếu id ghi chú")

    val safeTitle = title
        ?.trim()
        ?.takeIf { it.isNotEmpty() }
        ?: throw InvalidNotePayload(
            "Thiếu hoặc rỗng tiêu đề ghi chú"
        )

    // Hợp đồng ví dụ yêu cầu body có mặt.
    // Nếu API cho body vắng mặt, thay chính sách ở đây.
    val safeBody = body
        ?: throw InvalidNotePayload("Thiếu body")

    val safeUpdatedAt = updatedAt
        ?.trim()
        ?.takeIf { it.isNotEmpty() }
        ?: throw InvalidNotePayload("Thiếu updated_at")

    return Note(
        id = safeId,
        title = safeTitle,
        body = safeBody,
        updatedAtIso = safeUpdatedAt
    )
}

fun NotesPageDto.toDomain(): NotePage {
    val dtos = items
        ?: throw InvalidNotePayload("Thiếu danh sách items")

    return NotePage(
        notes = dtos.map { it.toDomain() },
        nextCursor = nextCursor?.takeIf { it.isNotBlank() }
    )
}
```

Giải thích:

1. `id` và `title` không được thiếu hoặc toàn khoảng trắng.
2. `body` có thể là chuỗi rỗng **nếu API cho phép ghi chú trống**, nhưng field phải tồn tại trong hợp đồng ví dụ.
3. `updated_at` được yêu cầu có mặt; ví dụ **chưa kiểm tra cú pháp timestamp**. Bài thực hành nâng cao có thể dùng parser và trả lỗi khi ngày không hợp lệ.
4. Một item không hợp lệ khiến việc chuyển cả page thất bại. Đây là chính sách **fail-fast** để tránh âm thầm bỏ mất dữ liệu. Một ứng dụng feed có thể chọn bỏ qua item lỗi và ghi nhận số lượng lỗi, nhưng phải có quy tắc rõ.
5. Mapper không hiển thị Toast, không gọi `stringResource`, không biết Compose hoặc Room.

### 7.2. DTO và Room Entity cũng không nhất thiết giống nhau

Có thể có ba loại mô hình:

```text
NoteDto           ← JSON/server contract
   │ toDomain()
   ▼
Note              ← logic và state ứng dụng
   │ toEntity()
   ▼
NoteEntity        ← schema Room
```

Dù tên field giống nhau, mục đích khác nhau: DTO thay theo backend, entity thay theo schema cục bộ, domain thay theo nghiệp vụ. Tách chúng giúp thay đổi API không lan khắp app.

Một dự án nhỏ có thể giản lược số model khi phù hợp, nhưng **đừng để Compose trực tiếp thao tác với `Response<NoteDto>`** chỉ vì tiện trong bước đầu.

## 8. Retrofit interface: mô tả các endpoint

Tạo `NotesApi`:

```kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

interface NotesApi {
    @GET("v1/notes")
    suspend fun listNotes(
        @Query("limit") limit: Int = 20,
        @Query("cursor") cursor: String? = null
    ): Response<NotesPageDto>

    @GET("v1/notes/{id}")
    suspend fun getNote(
        @Path("id") id: String
    ): Response<NoteDto>

    @POST("v1/notes")
    suspend fun createNote(
        @Body request: CreateNoteRequest
    ): Response<NoteDto>
}
```

### 8.1. Giải thích annotation

| Annotation | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `@GET("v1/notes")` | HTTP GET đến đường dẫn tương đối. | Lấy danh sách. |
| `@Path("id")` | Thay placeholder `{id}` trong path. | `note-02` → `/notes/note-02`. |
| `@Query("limit")` | Thêm query parameter được mã hóa thích hợp. | `?limit=20`. |
| `@Query("cursor")` | Thêm dấu trang khi khác null. | `?cursor=abc`; null thường bị bỏ qua. |
| `@POST` | Gửi HTTP POST. | Tạo ghi chú mới. |
| `@Body` | Converter serialize request object sang body JSON. | `CreateNoteRequest`. |
| `Response<T>` | Cho phép kiểm tra status, header, body thành công. | `response.code()`, `body()`. |
| `suspend` | Tích hợp Kotlin coroutines, thuận tiện gọi bất đồng bộ. | `api.getNote(id)`. |

**Quan trọng:** `@Path` và `@Query` thực hiện encode theo API của Retrofit; không tự build URL bằng phép cộng chuỗi khi có tham số do người dùng nhập. Kiểm tra contract của backend đối với `@Path(encoded = true)` trước khi dùng; không bật chỉ để “khỏi lỗi slash” vì có thể thay đổi ý nghĩa đường dẫn.

### 8.2. Chọn `Response<T>` hay trả `T`?

Hai cách đều có ích:

```kotlin
@GET("v1/notes/{id}")
suspend fun getNote(
    @Path("id") id: String
): Response<NoteDto>
```

và:

```kotlin
@GET("v1/notes/{id}")
suspend fun getNoteDirect(
    @Path("id") id: String
): NoteDto
```

- Với `Response<T>`, bạn chủ động phân tích HTTP status và có thể xử lý `404`/`401` theo từng nhánh.
- Với `T` trực tiếp, Retrofit thường ném `HttpException` đối với HTTP error không thành công; thuận tiện với API rất đơn giản nhưng repository phải bắt/biến đổi đúng.
- **Cả hai vẫn có thể phát sinh lỗi mạng hoặc converter**; dùng `Response<T>` không có nghĩa không cần `try/catch`.

Bài chọn `Response<T>` để làm rõ tầng HTTP và tầng dữ liệu.

### 8.3. Hành vi `204 No Content`

Một response thành công `204` không có JSON body. Nếu khai báo `Response<NoteDto>` cho API đó, `response.body()` có thể null dù HTTP thành công. Với một endpoint tạo ghi chú yêu cầu server trả Note JSON, body null là lỗi contract. Với endpoint được định nghĩa trả 204, nên thiết kế kiểu trả/nhánh xử lý **không mong chờ object**.

Đừng dùng `response.body()!!` chỉ vì `isSuccessful == true`.

## 9. OkHttpClient: kết nối, timeout và interceptor

`OkHttpClient` nên là đối tượng **dùng chung** trong phạm vi phù hợp (ví dụ singleton của DI container). Nó quản lý connection pool, dispatcher và các thiết lập HTTP. Tạo client mới cho từng lần bấm nút sẽ gây lãng phí, khó dùng chung cấu hình và cache.

Ví dụ tạo client cơ bản:

```kotlin
import java.util.concurrent.TimeUnit
import okhttp3.Interceptor
import okhttp3.OkHttpClient

fun buildNotesOkHttpClient(): OkHttpClient {
    val jsonHeaders = Interceptor { chain ->
        val request = chain.request()
            .newBuilder()
            .header("Accept", "application/json")
            .build()
        chain.proceed(request)
    }

    return OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .callTimeout(30, TimeUnit.SECONDS)
        .addInterceptor(jsonHeaders)
        .build()
}
```

Các con số **10/20/30 giây** là mức mẫu để học, **không phải cấu hình mặc định tối ưu cho mọi sản phẩm**. Điều chỉnh theo trải nghiệm mạng di động, loại yêu cầu, giới hạn server và chính sách retry. 

### 9.1. Phân biệt các timeout

| Timeout | Khi nào áp dụng? | Lưu ý |
| --- | --- | --- |
| **Connect timeout** | Thời gian thiết lập kết nối tới server. | Không phải giới hạn tổng thời gian một request. |
| **Read timeout** | Chờ đọc dữ liệu qua socket trong một thao tác đọc. | Server gửi dữ liệu chậm có thể kích hoạt. |
| **Write timeout** | Chờ ghi dữ liệu qua socket trong thao tác ghi. | Quan trọng với upload/request body. |
| **Call timeout** | Giới hạn thời gian thực hiện một HTTP call tổng thể. | Có thể bao gồm DNS, connect, write, read, redirect/retry theo client. |

Có thể dùng `writeTimeout` nếu API có upload lớn hoặc kết nối chậm. Đừng tự phát hành một request retry mới chỉ vì UI chuyển portrait/landscape; retry thuộc repository/worker và cần chính sách idempotency.

### 9.2. Application interceptor dùng để làm gì?

Một `Interceptor` có thể:

- Thêm header `Accept` hoặc `User-Agent`.
- Đưa token xác thực vào header `Authorization` khi có cơ chế token hợp lệ.
- Đo một số thông tin phục vụ gỡ lỗi/telemetry.
- Điều chỉnh cache policy theo contract.
- Phân loại request hoặc retry theo chính sách được kiểm soát.

Nhưng nó **không nên** định dạng thông báo lỗi tiếng Việt cho Compose hoặc quyết định ghi chú nào hiển thị trên màn hình.

### 9.3. Token và quyền riêng tư

Ví dụ **minh họa**, giả sử có provider truy cập token đồng bộ và an toàn về lifetime:

```kotlin
interface AccessTokenProvider {
    fun currentToken(): String?
}

fun authInterceptor(
    tokenProvider: AccessTokenProvider
): Interceptor = Interceptor { chain ->
    val token = tokenProvider.currentToken()

    val request = chain.request().newBuilder().apply {
        if (!token.isNullOrBlank()) {
            header("Authorization", "Bearer " + token)
        }
    }.build()

    chain.proceed(request)
}
```

Đoạn code này **không triển khai đăng nhập/refresh token** và không phải lời khuyên đọc token từ một suspend DataStore trực tiếp trong interceptor. Nếu token storage là bất đồng bộ, cần thiết kế một cache/adapter thread-safe hoặc cơ chế auth phù hợp; tránh dùng `runBlocking` tùy tiện chặn thread mạng.

- **Không hardcode token** trong Kotlin source/BuildConfig phát hành.
- Không log header `Authorization` hoặc body chứa thông tin người dùng.
- Token mới hoặc hết hạn cần được quản lý theo vòng đời phiên đăng nhập.
- Khi server trả `401`, không tự retry vô hạn; có thể cần quy trình refresh token hoặc đưa người dùng tới đăng nhập.
- Khi dùng `Authenticator` của OkHttp, phải tránh refresh song song và vòng lặp yêu cầu không kết thúc.

**Không tắt xác minh chứng chỉ TLS** để “chữa” lỗi HTTPS. Chứng chỉ không đáng tin cần được xử lý ở cấu hình server/dev đúng cách.

### 9.4. Logging interceptor: giới hạn rõ trong debug

OkHttp có `HttpLoggingInterceptor`:

```kotlin
import okhttp3.logging.HttpLoggingInterceptor

val logging = HttpLoggingInterceptor().apply {
    // Chỉ nên bật khi đang phát triển/debug có kiểm soát.
    level = HttpLoggingInterceptor.Level.BASIC
    redactHeader("Authorization")
}
```

Sau đó có thể gọi `addInterceptor(logging)` trong debug client. Nhưng **BASIC vẫn có thể ghi URL, method và status**, bao gồm id hay query nhạy cảm. `redactHeader` không ẩn mọi thông tin riêng tư trong URL. Vì vậy:

- Bản phát hành nên không log nội dung request/response nhạy cảm.
- Không bật `BODY` với dữ liệu ghi chú thật.
- Cân nhắc dùng logging có điều kiện và dữ liệu thử nghiệm.
- Đừng copy log chứa token hoặc nội dung cá nhân vào báo cáo công khai.

## 10. Tạo Retrofit từ OkHttpClient

Retrofit được lắp trong tầng hạ tầng/data setup:

```kotlin
import com.google.gson.Gson
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import okhttp3.OkHttpClient

fun buildNotesApi(
    okHttpClient: OkHttpClient,
    baseUrl: String = "https://api.example.com/"
): NotesApi {
    val retrofit = Retrofit.Builder()
        .baseUrl(baseUrl)
        .client(okHttpClient)
        .addConverterFactory(
            GsonConverterFactory.create(Gson())
        )
        .build()

    return retrofit.create(NotesApi::class.java)
}
```

`buildNotesApi` không nên chạy mỗi khi composable recompose hoặc mỗi lần người dùng gõ ký tự. Tạo dependency qua Application container/DI scope phù hợp rồi inject vào data source/repository.

### 10.1. Vì sao phải cấu hình converter trước khi gọi API?

Retrofit sử dụng converter đăng ký để giải mã `Response<NoteDto>`. Nếu thiếu converter hỗ trợ `NoteDto`, có thể gặp lỗi khi Retrofit chuẩn bị/cố tạo service method. Nếu server trả JSON không phù hợp kiểu DTO, lỗi có thể xuất hiện khi đọc response.

Phân biệt:

- **Không có converter** → vấn đề cấu hình client.
- **HTTP 401** → vấn đề xác thực/quyền.
- **Timeout** → vấn đề transport.
- **JSON thiếu id** → vấn đề payload/contract/domain mapper.

Bốn lỗi này cần cách chẩn đoán khác nhau.

### 10.2. Converter khi có nhiều loại payload

Một backend có thể dùng JSON cho phần lớn endpoint và multipart cho upload. Không nhất thiết thêm converter cho mọi định dạng vào một Retrofit instance; hãy thiết kế service và body rõ ràng. Với file đính kèm, xem `@Multipart`/`@Part` và chính sách upload riêng.

Bài chỉ dùng JSON để tập trung vào DTO và mapping. Với Kotlin serialization, lựa chọn converter khác và annotation `@SerialName` thay `@SerializedName`; **không dùng lẫn hai hệ annotation rồi kỳ vọng Gson đọc annotation của Kotlin serialization**.

## 11. Remote data source và kết quả có kiểu

Một repository cần phân biệt **thành công**, **không tìm thấy**, **không được xác thực**, **HTTP lỗi**, **mạng lỗi** và **payload lỗi**. Định nghĩa kết quả rõ ràng:

```kotlin
sealed interface NoteFetchResult {
    data class Success(
        val note: Note
    ) : NoteFetchResult

    data object NotFound : NoteFetchResult
    data object Unauthorized : NoteFetchResult
    data object NetworkError : NoteFetchResult

    data class HttpError(
        val statusCode: Int
    ) : NoteFetchResult

    data class InvalidData(
        val reason: String
    ) : NoteFetchResult
}
```

Đây là **result type của ví dụ**, không phải class có sẵn trong Retrofit. Có thể đặt nó ở data/domain boundary. `reason` dùng để hỗ trợ chẩn đoán nội bộ trong ví dụ; không hiển thị nguyên văn payload, SQL hoặc stack trace cho người dùng.

### 11.1. Gọi API và kiểm tra HTTP status

```kotlin
import com.google.gson.JsonParseException
import java.io.IOException
import kotlinx.coroutines.CancellationException

class NotesRemoteDataSource(
    private val api: NotesApi
) {
    suspend fun fetchNote(id: String): NoteFetchResult {
        if (id.isBlank()) {
            return NoteFetchResult.InvalidData(
                "Id ghi chú không hợp lệ"
            )
        }

        return try {
            val response = api.getNote(id)

            if (!response.isSuccessful) {
                when (response.code()) {
                    401 -> NoteFetchResult.Unauthorized
                    404 -> NoteFetchResult.NotFound
                    else -> NoteFetchResult.HttpError(
                        response.code()
                    )
                }
            } else {
                val dto = response.body()

                if (dto == null) {
                    NoteFetchResult.InvalidData(
                        "Response không có body theo contract"
                    )
                } else {
                    try {
                        NoteFetchResult.Success(dto.toDomain())
                    } catch (invalid: InvalidNotePayload) {
                        NoteFetchResult.InvalidData(
                            invalid.message ?: "Payload lỗi"
                        )
                    }
                }
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (network: IOException) {
            NoteFetchResult.NetworkError
        } catch (json: JsonParseException) {
            NoteFetchResult.InvalidData(
                "Không đọc được JSON từ server"
            )
        }
    }
}
```

**Phân tích đường thực thi:**

1. `api.getNote(id)` là một hàm `suspend`. Retrofit phối hợp HTTP bất đồng bộ qua OkHttp; không cần tự quấn thêm `withContext(Dispatchers.IO)` chỉ để gọi hàm suspend Retrofit.
2. Nếu server trả `404`, kết quả là `NotFound`, không phải `NetworkError`.
3. Nếu `200` nhưng body thiếu trường quan trọng, `toDomain()` có thể ném `InvalidNotePayload`; mã mẫu biến nó thành `InvalidData`.
4. Nếu DNS hoặc connection timeout, `IOException` thường đại diện lỗi transport.
5. Nếu Gson không parse được JSON theo type đã khai báo, `JsonParseException` giúp phân biệt lỗi format với lỗi mạng trong trường hợp đó.
6. **`CancellationException` phải ném lại** để coroutine có thể được hủy khi người dùng rời màn hình hoặc ViewModel bị clear.

**Giới hạn của ví dụ:** Không phải mọi converter hoặc mọi runtime đều dùng cùng họ ngoại lệ. Một số lỗi decode có thể dùng exception khác; ứng dụng thực tế cần xác minh với converter đã chọn và có thể bổ sung mapping exception cụ thể ở boundary. Không bắt `catch (Exception)` rồi báo hết thành “Không có mạng”.

### 11.2. Các mã HTTP cần diễn giải theo contract

| HTTP code | Ý nghĩa phổ biến | Cách phản hồi sổ tay |
| --- | --- | --- |
| `200 OK` | Có response thành công. | Parse JSON, validate DTO, hiển thị note. |
| `201 Created` | Tạo mới thành công. | Nếu body theo contract, parse Note trả về. |
| `204 No Content` | Thành công nhưng không có body. | Không yêu cầu Note body nếu endpoint thiết kế như vậy. |
| `400 Bad Request` | Dữ liệu gửi chưa đúng yêu cầu. | Hiển thị thông báo phù hợp; kiểm tra validation/schema. |
| `401 Unauthorized` | Chưa được xác thực/hết phiên theo contract. | Refresh/re-auth nếu app có quy trình phù hợp. |
| `403 Forbidden` | Đã xác thực nhưng không có quyền (thường gặp). | Không hiển thị dữ liệu; hướng dẫn phù hợp. |
| `404 Not Found` | Ghi chú không tồn tại theo API. | Hiển thị trạng thái thiếu bản ghi hoặc đã xóa. |
| `409 Conflict` | Xung đột phiên bản/trạng thái. | Cần merge hoặc xử lý conflict; không ghi đè vô điều kiện. |
| `429 Too Many Requests` | Rate limit. | Tôn trọng `Retry-After` nếu có và áp dụng backoff. |
| `5xx` | Lỗi phía server/gateway. | Cho thử lại hoặc lịch retry có điều kiện. |

**Không đồng nhất 401 với 403**, hoặc 404 với danh sách rỗng. Một hệ thống thực tế có thể dùng status code theo policy riêng; phải theo tài liệu backend.

### 11.3. Khi nào dùng error body?

Một API có thể trả:

```json
{
  "code": "NOTE_TITLE_TOO_LONG",
  "message": "Title is too long",
  "field": "title"
}
```

`Response.errorBody()` có thể được đọc và parse thành Error DTO phù hợp. Nhưng đó là **một luồng xử lý riêng**: error body có thể rỗng, sai JSON hoặc không đáng tin. Hãy đặt giới hạn kích thước, không đưa nguyên message của server ra màn hình nếu cần bản địa hóa, và không ghi log dữ liệu nhạy cảm.

Với bài đầu tiên, phân loại bằng status code đủ để quan sát rõ HTTP; error body được xem là bài mở rộng.

## 12. Tải danh sách có phân trang và ánh xạ từng item

Một trang danh sách thường có `items` và `next_cursor`. Ta có thể dùng `NotesPageDto.toDomain()` đã định nghĩa để tạo `NotePage`.

```kotlin
sealed interface PageFetchResult {
    data class Success(
        val page: NotePage
    ) : PageFetchResult

    data class Failed(
        val code: Int?
    ) : PageFetchResult

    data object NetworkError : PageFetchResult
    data object InvalidData : PageFetchResult
}
```

Ví dụ data source:

```kotlin
suspend fun fetchPage(
    api: NotesApi,
    cursor: String? = null
): PageFetchResult {
    return try {
        val response = api.listNotes(
            limit = 20,
            cursor = cursor
        )

        if (!response.isSuccessful) {
            PageFetchResult.Failed(response.code())
        } else {
            val body = response.body()
                ?: return PageFetchResult.InvalidData

            try {
                PageFetchResult.Success(body.toDomain())
            } catch (invalid: InvalidNotePayload) {
                PageFetchResult.InvalidData
            }
        }
    } catch (cancel: CancellationException) {
        throw cancel
    } catch (network: IOException) {
        PageFetchResult.NetworkError
    } catch (json: JsonParseException) {
        PageFetchResult.InvalidData
    }
}
```

Đoạn này sử dụng import `kotlinx.coroutines.CancellationException`, `java.io.IOException` và `com.google.gson.JsonParseException` như mục 11. Đây là ví dụ một hàm để nhìn rõ đường JSON → DTO → domain, chưa xây toàn bộ thuật toán duyệt nhiều trang.

### 12.1. Vì sao không tải tất cả trang trong một `while(true)` ở UI?

Nếu API có hàng nghìn ghi chú, mỗi trang 20 item, việc tải toàn bộ ngay khi mở màn hình có thể:

- Gây chờ lâu, hao dữ liệu mạng và pin.
- Tạo request thừa nếu người dùng rời màn hình.
- Làm UI khó hiển thị tiến độ.
- Gặp lỗi giữa chừng và mất kết quả đã tải.

Repository/Paging có thể xử lý cursor, cache và cập nhật từng trang. Bài cơ bản chỉ lấy một trang, nhưng vẫn giữ `nextCursor` để thiết kế đúng dữ liệu.

### 12.2. Không nhầm trang trống và lỗi

Nếu response `200` với `"items":[]` đúng schema, `PageFetchResult.Success(NotePage(emptyList(), ...))` là **thành công với dữ liệu rỗng**. Nếu `items` thiếu hoặc null, mapper có thể trả `InvalidData`. Đó là hai trạng thái cần phân biệt.

## 13. Gửi JSON bằng POST

Retrofit có thể serialize request Kotlin thành JSON bằng Gson converter.

```kotlin
val request = CreateNoteRequest(
    title = "Kế hoạch học Compose",
    body = "Thử POST và kiểm tra JSON."
)

val response = api.createNote(request)
```

Nếu server nhận đúng contract, body gửi đi có thể là:

```json
{
  "title": "Kế hoạch học Compose",
  "body": "Thử POST và kiểm tra JSON."
}
```

**Lưu ý:** `@Body` không tự validate title/body. Validation nên xảy ra trước khi gọi API, ví dụ trong use case hoặc repository theo hợp đồng nghiệp vụ.

### 13.1. Không retry POST một cách mù quáng

Giả sử:

1. Client gửi POST.
2. Server đã tạo `note-04`.
3. Mạng bị ngắt trước khi client nhận response.
4. Client nghĩ request thất bại và gửi lại POST.
5. Server có thể tạo **note-05** trùng nội dung.

Một request không có idempotency guarantee sẽ có rủi ro nhân đôi. Với API có chức năng tạo ghi chú, cân nhắc:

- Id tạo ở client và endpoint `PUT` idempotent theo contract.
- Header `Idempotency-Key` do server hỗ trợ.
- Cơ chế client request id để server phát hiện trùng.
- Kiểm tra trạng thái server trước khi retry.
- Chiến lược xử lý xung đột và versioning.

**Không tự giả định OkHttp hoặc WorkManager sẽ bảo đảm đúng một lần (exactly once) cho mọi thao tác tạo server.** WorkManager giúp thực thi công việc bền vững theo điều kiện nhưng bạn vẫn cần idempotency ở nghiệp vụ.

### 13.2. Khi nào dùng PATCH hoặc PUT?

Đừng suy ra từ tên hàm Kotlin:

- `PUT` thường hướng tới thay thế/cập nhật tài nguyên tại URI ổn định.
- `PATCH` thường diễn tả cập nhật một phần.
- `POST` thường tạo tài nguyên hoặc thực hiện một thao tác server quy định.

Chỉ chọn annotation theo **API contract của backend**. Cùng một phương thức HTTP có thể có hành vi cụ thể khác nhau giữa các dịch vụ.

## 14. Repository là cổng vào cho ViewModel

Một ứng dụng sổ tay có thể có interface repository:

```kotlin
interface NotesRepository {
    suspend fun getNote(id: String): NoteFetchResult
}

class DefaultNotesRepository(
    private val remote: NotesRemoteDataSource
) : NotesRepository {
    override suspend fun getNote(
        id: String
    ): NoteFetchResult = remote.fetchNote(id)
}
```

ViewModel không cần biết địa chỉ API, JSON key `updated_at`, `Response<NoteDto>` hay cụ thể OkHttpClient.

### 14.1. Vì sao cần tách RemoteDataSource và Repository?

Trong ứng dụng nhỏ chỉ có một nguồn dữ liệu, bạn **có thể** viết repository gọi thẳng `NotesApi`. Việc tách là hữu ích khi:

- Có cả Room và HTTP.
- Cần cache hoặc hợp nhất dữ liệu offline/online.
- Cần kiểm tra token/403/404 và ánh xạ lỗi.
- Có nhiều màn hình cùng sử dụng dữ liệu.
- Muốn fake remote data source khi test repository.
- Cần đổi implementation HTTP trong tương lai mà không sửa ViewModel.

**Đừng thêm quá nhiều lớp wrapper không có trách nhiệm rõ**. Mục tiêu là giữ ranh giới, không phải tạo class vô hạn.

### 14.2. Một nguồn sự thật cho offline-first

Khi có Room, luồng thường được tổ chức:

```mermaid
flowchart LR
    API["Retrofit / OkHttp"] --> Remote["RemoteDataSource"]
    Remote --> Repo["NotesRepository"]
    Repo --> Room[("Room DAO")]
    Room -->|"Flow<List<NoteEntity>>"| Repo
    Repo -->|"Flow<List<Note>>"| VM["ViewModel"]
    VM --> UI["Compose"]

    WM["WorkManager"] -->|"sync request"| Repo
```

Trong kiến trúc offline-first, **Room thường là nguồn sự thật cho dữ liệu hiển thị**. Một lần GET sẽ:

1. Gọi remote.
2. Parse JSON thành DTO.
3. Validate/map sang domain.
4. Ghi hoặc hợp nhất vào Room theo chính sách.
5. Room `Flow` phát dữ liệu mới.
6. ViewModel/Compose cập nhật màn hình.

**Không tự thay Room bằng network response để vẽ UI**, rồi lại thay bằng Room cũ vài mili giây sau, nếu bạn chưa thiết kế chính sách đồng bộ rõ ràng.

### 14.3. Room entity là một loại model khác

```kotlin
@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val body: String,
    val updatedAtIso: String,
    val pendingSync: Boolean
)
```

Cần import `androidx.room.Entity` và `androidx.room.PrimaryKey`; `Room DAO`, schema migration, repository implementation và Gradle Room setup nằm ngoài đoạn minh họa này.

Trường `pendingSync` có thể biểu diễn thay đổi cục bộ chưa được đồng bộ. **Không dùng response GET đơn giản để ghi đè một bản nháp local đang pending**. Khi phát triển đồng bộ hai chiều, cần quy tắc conflict/version và transaction phù hợp.

### 14.4. Không tự tạo thread cho Retrofit suspend

`suspend fun getNote(...)` của Retrofit dùng cơ chế HTTP bất đồng bộ và tích hợp coroutine. Bạn không cần viết:

```kotlin
// Thường là không cần chỉ để gọi Retrofit suspend:
withContext(Dispatchers.IO) {
    api.getNote(id)
}
```

nếu bên trong chỉ thực hiện lệnh Retrofit suspend. Nhưng nếu repository có **công việc blocking thực sự** như đọc file theo API đồng bộ, mã hóa lớn hoặc xử lý dữ liệu nặng, hãy chuyển đúng dispatcher. Room DAO suspend cũng cung cấp API phù hợp với coroutine; thiết kế data layer vẫn cần an toàn khi gọi từ main thread.

## 15. ViewModel quản lý Loading, Data, Empty và Error

Một màn hình không nên chỉ có `notes: List<Note>`. Nó cần biết tải mạng đang diễn ra hay đã thất bại.

```kotlin
sealed interface NoteScreenState {
    data object Loading : NoteScreenState

    data class Data(
        val note: Note
    ) : NoteScreenState

    data object NotFound : NoteScreenState
    data object NeedsLogin : NoteScreenState

    data class Error(
        val message: String
    ) : NoteScreenState
}
```

Trong ứng dụng đa ngôn ngữ, nên trả **mã lỗi có kiểu** rồi để Compose dùng `stringResource` thay vì đưa chuỗi tiếng Việt trực tiếp vào ViewModel. Ở ví dụ này, `message` là chuỗi minh họa để nhìn rõ luồng trạng thái.

### 15.1. ViewModel mẫu

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class NoteDetailViewModel(
    private val repository: NotesRepository,
    private val noteId: String
) : ViewModel() {
    private val _uiState =
        MutableStateFlow<NoteScreenState>(
            NoteScreenState.Loading
        )

    val uiState: StateFlow<NoteScreenState> =
        _uiState.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            _uiState.value = NoteScreenState.Loading

            val result = try {
                repository.getNote(noteId)
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                // Bảo vệ ranh giới ViewModel trong trường hợp
                // collaborator phát lỗi chưa được map.
                _uiState.value = NoteScreenState.Error(
                    "Không thể tải ghi chú."
                )
                return@launch
            }

            _uiState.value = when (result) {
                is NoteFetchResult.Success ->
                    NoteScreenState.Data(result.note)

                NoteFetchResult.NotFound ->
                    NoteScreenState.NotFound

                NoteFetchResult.Unauthorized ->
                    NoteScreenState.NeedsLogin

                NoteFetchResult.NetworkError ->
                    NoteScreenState.Error(
                        "Không có kết nối hoặc yêu cầu đã hết hạn."
                    )

                is NoteFetchResult.InvalidData ->
                    NoteScreenState.Error(
                        "Dữ liệu từ máy chủ không hợp lệ."
                    )

                is NoteFetchResult.HttpError ->
                    NoteScreenState.Error(
                        "Máy chủ chưa thể xử lý yêu cầu."
                    )
            }
        }
    }
}
```

Điểm cần nhớ:

- `init { refresh() }` là một quyết định cho màn hình chi tiết; trong app có cache/Room có thể chỉ cần đọc dữ liệu local và refresh theo policy.
- `viewModelScope` giúp coroutine được quản lý theo vòng đời ViewModel.
- `CancellationException` được ném lại, không biến thao tác hủy thành lỗi.
- Một lệnh `refresh` có thể được bấm liên tiếp; sản phẩm cần cân nhắc chặn yêu cầu trùng hoặc hủy kết quả cũ để tránh phản hồi đến sai thứ tự.
- ViewModel nhận **repository interface** và id, không tự tạo Retrofit hoặc giữ Activity.

### 15.2. Tại sao không gọi Retrofit trong `@Composable`?

Sai về trách nhiệm:

```kotlin
@Composable
fun BadNoteDetail(api: NotesApi) {
    // Không gọi HTTP trực tiếp trong thân composable:
    // mỗi recomposition có thể dẫn đến lệnh ngoài ý muốn.
    // val note = api.getNote("note-02")
}
```

Trong Compose, composable có thể recompose nhiều lần. Việc gọi I/O từ thân render vừa khó kiểm soát, vừa có nguy cơ lặp request. Hãy để ViewModel/repository thực hiện hoạt động và expose state; Compose chỉ render và phát sự kiện.

## 16. Compose hiển thị trạng thái từ ViewModel

Tạo một content composable chỉ nhận state/callback:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteDetailContent(
    state: NoteScreenState,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        when (state) {
            NoteScreenState.Loading -> {
                CircularProgressIndicator()
                Text("Đang tải ghi chú...")
            }

            is NoteScreenState.Data -> {
                Text(
                    text = state.note.title,
                    style = MaterialTheme.typography.headlineSmall
                )
                Text(state.note.body)
            }

            NoteScreenState.NotFound -> {
                Text("Ghi chú không tồn tại hoặc đã bị xóa.")
            }

            NoteScreenState.NeedsLogin -> {
                Text("Phiên đăng nhập đã hết hiệu lực.")
            }

            is NoteScreenState.Error -> {
                Text(
                    state.message,
                    color = MaterialTheme.colorScheme.error
                )
                Button(onClick = onRetry) {
                    Text("Thử lại")
                }
            }
        }
    }
}
```

`NoteDetailContent` không biết JSON, Retrofit hay OkHttp. Nó có thể render được ở Preview với trạng thái mẫu:

```kotlin
@Preview(showBackground = true)
@Composable
private fun NoteDetailPreview() {
    MaterialTheme {
        NoteDetailContent(
            state = NoteScreenState.Data(
                Note(
                    id = "note-02",
                    title = "Họp nhóm Android",
                    body = "Kiểm tra Retrofit và ánh xạ JSON.",
                    updatedAtIso = "2026-12-15T10:30:00Z"
                )
            ),
            onRetry = {}
        )
    }
}
```

Cần import `androidx.compose.ui.tooling.preview.Preview`. Preview là **ảnh trạng thái tĩnh**; nó không xác nhận HTTP, TLS, timeout hoặc data mapping.

### 16.1. Route kết nối với lifecycle

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteDetailRoute(
    viewModel: NoteDetailViewModel
) {
    val state by viewModel.uiState
        .collectAsStateWithLifecycle()

    NoteDetailContent(
        state = state,
        onRetry = viewModel::refresh
    )
}
```

ViewModel có constructor nhận repository/noteId, nên project cần factory hoặc DI phù hợp. Không tự gọi `NoteDetailViewModel(...)` từ thân composable mỗi lần render rồi nghĩ instance có vòng đời ViewModel đúng.

## 17. Kiểm thử JSON mapper bằng unit test thuần Kotlin

Trước khi thử mạng, hãy xác nhận DTO → domain đúng, vì nếu mapping sai thì server trả `200` cũng không giúp UI hoạt động.

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class NoteMapperTest {
    @Test
    fun validDtoMapsToDomain() {
        val dto = NoteDto(
            id = "note-02",
            title = "  Họp nhóm Android  ",
            body = "Nội dung",
            updatedAt = "2026-12-15T10:30:00Z"
        )

        val note = dto.toDomain()

        assertEquals("note-02", note.id)
        assertEquals("Họp nhóm Android", note.title)
        assertEquals("Nội dung", note.body)
    }

    @Test
    fun missingIdIsRejected() {
        val dto = NoteDto(
            id = null,
            title = "Ghi chú",
            body = "Nội dung",
            updatedAt = "2026-12-15T10:30:00Z"
        )

        assertThrows(InvalidNotePayload::class.java) {
            dto.toDomain()
        }
    }
}
```

Những test này không cần Android Activity, network hay MockWebServer. Chúng chỉ xác nhận **quy tắc mapping**.

### 17.1. Test thêm các ca lỗi

| Test | DTO đầu vào | Mong đợi |
| --- | --- | --- |
| M1 | `id = null` | Từ chối payload. |
| M2 | `title = "   "` | Từ chối payload. |
| M3 | `body = null` | Từ chối vì contract yêu cầu field. |
| M4 | `body = ""` | Chấp nhận nếu ghi chú rỗng được phép. |
| M5 | `updatedAt = null` | Từ chối payload. |
| M6 | `title` có dấu tiếng Việt | Giữ Unicode đúng, không làm mất dấu. |
| M7 | `items = emptyList()` | Trang hợp lệ, có danh sách rỗng. |
| M8 | `items = null` | Trang không hợp lệ theo contract. |

**Không kết luận đã kiểm thử parser JSON chỉ từ mapper test.** Mapper test tạo DTO bằng tay; để kiểm tra converter, cần gửi chuỗi JSON thực qua Gson/Retrofit hoặc test trực tiếp converter.

## 18. Kiểm thử HTTP bằng MockWebServer3

MockWebServer cho phép dựng một HTTP server local trong bài test, trả các phản hồi đã chuẩn bị và ghi lại request đã nhận. Nhờ vậy test không phụ thuộc API server thật, mạng ngoài hoặc dữ liệu bất định.

Với OkHttp 5, package thường dùng là `mockwebserver3`; đừng lấy nguyên import của các hướng dẫn rất cũ dùng `okhttp3.mockwebserver` mà không kiểm tra version.

### 18.1. Test Retrofit GET + Gson + Mapper

```kotlin
import com.google.gson.Gson
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.OkHttpClient
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

class NotesApiIntegrationTest {
    private lateinit var server: MockWebServer

    @Before
    fun setup() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.close()
    }

    @Test
    fun getNoteMapsJsonToKotlin() = runTest {
        server.enqueue(
            MockResponse.Builder()
                .code(200)
                .addHeader("Content-Type", "application/json")
                .body(
                    """
                    {
                      "id": "note-02",
                      "title": "Họp nhóm Android",
                      "body": "Nội dung thử nghiệm",
                      "updated_at": "2026-12-15T10:30:00Z"
                    }
                    """.trimIndent()
                )
                .build()
        )

        val api = Retrofit.Builder()
            .baseUrl(server.url("/"))
            .client(OkHttpClient())
            .addConverterFactory(
                GsonConverterFactory.create(Gson())
            )
            .build()
            .create(NotesApi::class.java)

        val result = NotesRemoteDataSource(api)
            .fetchNote("note-02")

        assertTrue(result is NoteFetchResult.Success)
        val note = (result as NoteFetchResult.Success).note

        assertEquals("note-02", note.id)
        assertEquals("Họp nhóm Android", note.title)

        val request = server.takeRequest()
        assertEquals(
            "/v1/notes/note-02",
            request.url.encodedPath
        )
        assertEquals("GET", request.method)
    }
}
```

**Dependency thử nghiệm:**

- `testImplementation("com.squareup.okhttp3:mockwebserver3:<compatible-version>")`, phù hợp dòng OkHttp thực tế.
- JUnit và `kotlinx-coroutines-test` phiên bản tương thích.
- Retrofit/OkHttp/Gson converter nằm trong module test/runtime tương ứng.
- Nếu môi trường test dùng Java/Kotlin và Android Gradle khác nhau, cần cấu hình tương ứng.

**Điểm mạnh của test:** Nó kiểm tra cả request thực tế, response body JSON, Gson DTO và mapper; không cần backend thật.

### 18.2. Test HTTP 404

Thêm một bài test:

```kotlin
@Test
fun missingNoteReturnsNotFound() = runTest {
    server.enqueue(
        MockResponse.Builder()
            .code(404)
            .body("""{"code":"NOTE_NOT_FOUND"}""")
            .build()
    )

    val api = Retrofit.Builder()
        .baseUrl(server.url("/"))
        .client(OkHttpClient())
        .addConverterFactory(GsonConverterFactory.create())
        .build()
        .create(NotesApi::class.java)

    val result = NotesRemoteDataSource(api)
        .fetchNote("missing")

    assertEquals(NoteFetchResult.NotFound, result)
}
```

Đoạn này được đặt **bên trong cùng class test** để dùng `server` đã khởi tạo và import từ mục 18.1. Khi chuyển nó sang class khác, phải tạo server/test fixture riêng.

### 18.3. Test JSON lỗi và HTTP 200 body rỗng

Bạn nên có ca:

```kotlin
server.enqueue(
    MockResponse.Builder()
        .code(200)
        .addHeader("Content-Type", "application/json")
        .body("""{"id":"note-02","title":null}""")
        .build()
)
```

Theo hợp đồng và mapper của bài, `body` và `updated_at` còn thiếu, nên result phải là `InvalidData` chứ không phải `Success`.

Thêm các trường hợp JSON không hợp lệ về cú pháp hoặc sai kiểu:

```text
HTTP 200, body = "{invalid-json"
HTTP 200, body = {"id": 999, "title": "A", ...}
HTTP 200, body trống
HTTP 500, body có/không có JSON
```

Mục tiêu là xác nhận lỗi parse/conversion khác HTTP/transport và không làm app crash.

### 18.4. Cẩn thận khi test timeout

Không dùng `Thread.sleep` trong unit test nếu có cách xác định hơn. MockWebServer hỗ trợ cấu hình thời gian phản hồi/connection để tái tạo timeout tùy phiên bản API. Khi test, đặt timeout ngắn hợp lý cho client thử nghiệm và giới hạn thời gian chờ `takeRequest` để test không treo vô hạn khi request không được gửi.

Tránh thay client sản xuất bằng một client mới có timeout nhỏ chỉ để làm test chạy nhanh; dùng dependency injection để cung cấp client test riêng.

## 19. Khi không có mạng: thiết kế offline-first

Một màn hình sổ tay dựa vào network-only có thể hiển thị lỗi khi người dùng bật airplane mode. Nhưng nếu sản phẩm yêu cầu dùng được khi mất mạng, **Room nên là nguồn dữ liệu cục bộ** còn Retrofit là đường lấy/đẩy dữ liệu với server.

### 19.1. So sánh hai cách đọc

| Phương án | Cách hoạt động | Giới hạn |
| --- | --- | --- |
| **Network-only** | Mở màn hình → GET → hiển thị dữ liệu. | Không mạng thường không có dữ liệu trừ khi có HTTP cache phù hợp. |
| **Offline-first** | UI đọc Room Flow → hiển thị dữ liệu hiện có; background refresh từ API → hợp nhất vào Room. | Phải thiết kế schema, đồng bộ, conflict và đánh dấu dữ liệu đang chờ. |

OkHttp có HTTP cache theo header/HTTP semantics nhưng **không phải bản thay thế hoàn chỉnh cho Room** trong một ứng dụng ghi chú có sửa/xóa offline. HTTP cache có thể chỉ giữ response, còn Room quản lý bản ghi, truy vấn, chỉnh sửa và transaction theo nghiệp vụ.

### 19.2. Một luồng refresh an toàn ở mức khái niệm

```mermaid
flowchart TD
    UI["Compose: quan sát Room"] --> V["ViewModel"]
    V --> R["NotesRepository.observeNotes()"]
    R --> DB[("Room Flow / source of truth")]
    V -->|"Yêu cầu refresh"| R
    R --> API["Retrofit GET"]
    API --> DTO["Parse JSON → NoteDto"]
    DTO --> MAP["Validate/map → Note"]
    MAP --> CHECK{"Có xung đột với local pending?"}
    CHECK -- Không --> WRITE["DAO transaction/upsert"]
    CHECK -- Có --> POLICY["Chính sách merge/conflict"]
    WRITE --> DB
    POLICY --> DB
```

Đây là **mô hình nghiệp vụ**. Không dùng `dao.upsertAll(remoteNotes)` bừa bãi nếu các bản ghi local đang chờ đồng bộ. Cần phân biệt version, timestamp, server revision/ETag hoặc quy tắc merge.

### 19.3. WorkManager ở đâu?

Khi người dùng sửa ghi chú offline:

1. ViewModel lưu thay đổi vào Room.
2. Repository đánh dấu record `pendingSync`.
3. Ứng dụng lên lịch một công việc WorkManager phù hợp để đồng bộ khi điều kiện thỏa.
4. Worker gọi collaborator/repository để gửi dữ liệu qua Retrofit.
5. Khi server xác nhận, repository cập nhật trạng thái đồng bộ trong Room.
6. UI nhận thay đổi qua Flow.

**WorkManager không tự tạo idempotency hoặc conflict resolution.** Một worker có thể chạy lại, nên thao tác ghi lên server cần xử lý lặp an toàn. Một composable không nên trực tiếp enqueue công việc mới mỗi lần recomposition.

### 19.4. Connectivity ≠ bảo đảm Internet

Kiểm tra mạng đang kết nối (Wi-Fi/cellular) **không đảm bảo** API server có thể truy cập được. DNS có thể lỗi, captive portal tồn tại hoặc server đang dừng. Cách đúng là:

- Xử lý lỗi request thực tế.
- Có timeout và retry policy phù hợp.
- Nếu có local cache, hiển thị dữ liệu đã lưu và thông báo đang offline.
- Không chặn toàn bộ UI chỉ vì một cờ connectivity.

## 20. Bảo mật và hiệu năng khi gọi API

### 20.1. HTTPS và chứng chỉ

- Dùng URL HTTPS.
- Không dùng `HostnameVerifier { _, _ -> true }`, trust-all certificate hoặc bỏ TLS check để chạy demo.
- Cấu hình môi trường dev/test đúng host/certificate.
- Nếu sử dụng certificate pinning, cần chính sách rotate, backup pins và kiểm tra vận hành; không bật theo phong trào rồi làm app mất kết nối khi server đổi chứng chỉ.

### 20.2. Xác thực và phiên người dùng

- Không đặt bearer token vào URL/query vì URL dễ nằm trong log/cache/analytics.
- Không hardcode API secret trong app mobile rồi xem đó là bí mật không thể trích xuất.
- Khi `401`, có quy trình refresh token/đăng nhập lại đúng; `403` cần biểu diễn lỗi quyền khác.
- Phần dữ liệu nhạy cảm cần được backend kiểm tra **quyền theo người dùng**, không dựa vào việc client gửi id hợp lệ.
- Không gửi nội dung ghi chú của tài khoản A khi phiên hiện tại đã chuyển sang tài khoản B.

### 20.3. Logging, telemetry và dữ liệu người dùng

Nội dung ghi chú có thể chứa thông tin cá nhân. Không dùng body logging trong production; kiểm soát log từ OkHttp interceptors, Crashlytics, analytics và test report. Nếu cần telemetry, ưu tiên chỉ ghi **loại lỗi, thời gian, endpoint template** thay vì body và token.

### 20.4. Timeout, retry và rate limit

- Timeout quá ngắn làm tăng lỗi trên mạng chậm; quá dài làm UI chờ vô ích.
- Retry GET có thể phù hợp trong một số trường hợp, nhưng vẫn phải có giới hạn và backoff.
- Respect `429` và `Retry-After` khi API có quy định.
- Với POST tạo note, phải có chính sách idempotency như mục 13 trước khi retry tự động.
- Không khởi chạy nhiều request trùng khi người dùng bấm Làm mới liên tục; có thể dùng mutex/job cancellation hoặc last-request-wins theo policy.

### 20.5. Tái sử dụng OkHttpClient

Một OkHttpClient sống lâu giúp tận dụng:

- **Connection pooling**.
- **Dispatcher**.
- **HTTP/2 khi server hỗ trợ**.
- **HTTP cache nếu đã cấu hình**.

Tạo client tại app container/DI rồi dùng lại. Cũng nên tái sử dụng Retrofit/NotesApi; không khởi tạo mỗi lần màn hình Compose hiện lên. Điều này giúp giữ cấu hình interceptor/timeouts nhất quán và dễ test.

## 21. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Không kết nối được dù API chạy trên máy tính. | Sai host, emulator/network config, baseUrl không trỏ đúng nơi. | Kiểm tra host thực tế từ thiết bị/emulator, HTTPS và port. |
| `IllegalArgumentException` khi tạo Retrofit. | `baseUrl` thiếu dấu `/` ở cuối hoặc đường dẫn không hợp lệ. | Dùng URL hợp lệ, nhất quán prefix endpoint. |
| Không có mạng sau khi cài app. | Chưa khai báo `INTERNET` hoặc thiết bị không có connectivity. | Kiểm tra manifest; xử lý lỗi request thực tế. |
| HTTP `401` bị hiển thị “Không có mạng”. | Repository bắt chung lỗi. | Phân biệt `Response.code()` và `IOException`. |
| HTTP `404` làm app crash. | Dùng `response.body()!!` hoặc bỏ nhánh error. | Trả `NotFound` và fallback UI. |
| HTTP 200 nhưng title thành null. | DTO non-null được Gson tạo không đúng kỳ vọng/JSON thiếu field. | DTO nullable, mapper validate. |
| `updatedAt` luôn null. | JSON `updated_at` khác tên thuộc tính Kotlin. | `@SerializedName("updated_at")` hoặc field naming policy rõ. |
| Body JSON đổi schema làm lỗi parse. | DTO không còn khớp API. | Test contract, versioning và xử lý `JsonParseException`. |
| Text field gõ nhưng màn hình không cập nhật. | Compose state không được cập nhật qua callback. | Controlled field và ViewModel/StateFlow đúng. |
| Mỗi recomposition gửi một request. | Gọi API trực tiếp trong thân composable. | Đưa vào ViewModel/repository; dùng effect có key khi cần. |
| Bấm refresh liên tục tạo kết quả sai thứ tự. | Nhiều request song song ghi đè state. | Chính sách dedupe/cancel/last-request-wins. |
| Bấm POST khi timeout tạo hai note. | Retry không idempotent. | Idempotency key/id ổn định hoặc server contract. |
| Khi offline UI trắng dù Room có dữ liệu. | UI chỉ đọc Retrofit response. | Room làm nguồn sự thật, refresh riêng. |
| Lỗi login biến thành empty list. | Bắt exception rồi `emptyList()`. | Trả result có kiểu và thông báo cần đăng nhập. |
| App log toàn bộ ghi chú/token. | Bật `HttpLoggingInterceptor.Level.BODY`. | Tắt body logging, redact và hạn chế URL/PII. |
| MockWebServer test không compile. | Trộn OkHttp MockWebServer 3/4 package với 5 `mockwebserver3`. | Căn đúng dòng version/import theo dependency. |
| Worker sync gửi dữ liệu nhiều lần. | Chưa có idempotency/concurrency policy. | Server/client request id và xử lý retry phù hợp. |
| UI nói “Đã đồng bộ” ngay sau GET/Room save. | Lẫn remote fetch/local commit/server confirmation. | Tách trạng thái dữ liệu và đồng bộ. |

### 21.1. Trình tự gỡ lỗi nên đi từ ngoài vào trong

1. Thiết bị/emulator có truy cập được host và HTTPS không?
2. Manifest có `INTERNET` không?
3. Base URL có kết thúc bằng `/` và không sai prefix path không?
4. Retrofit interface đã khai báo đúng `@GET/@POST/@Path/@Query` chưa?
5. Response status là bao nhiêu? Header/body có đúng contract không?
6. Converter có parse được JSON thành DTO không?
7. DTO có trường null/missing/giá trị bất thường không?
8. Mapper có áp dụng quy tắc domain đúng không?
9. Repository trả lỗi có kiểu hay đã nuốt lỗi thành empty/null?
10. ViewModel có phát state đúng sau khi coroutine hoàn tất không?
11. Compose có thu thập StateFlow theo lifecycle và hiển thị đúng nhánh không?
12. Nếu offline-first, Room có bị overwrite bởi bản remote cũ không?

Làm theo thứ tự này giúp không nhầm **HTTP connection**, **JSON schema**, **domain validation** và **UI state**.

## 22. Bài thực hành: tải ghi chú từ API giả lập

**Tình huống:** Nhóm xây ứng dụng ghi chú Android. Dữ liệu hiển thị trên Compose đến từ ViewModel. Ứng dụng phải tải một ghi chú qua Retrofit + OkHttp, giải mã JSON, ánh xạ sang Kotlin và xử lý lỗi trước khi nối Room/WorkManager.

**Hợp đồng thực hành:**

- Base URL trong test được MockWebServer cung cấp.
- Endpoint: `GET /v1/notes/{id}`.
- Ghi chú hợp lệ: `note-02` có tiêu đề `"Họp nhóm Android"`.
- API trả `200` cho ghi chú hợp lệ, `404` cho id không tồn tại và `401` cho yêu cầu chưa xác thực.
- JSON server có các trường `id`, `title`, `body`, `updated_at`; tất cả bắt buộc theo mapper của bài.
- Không có backend ngoài; mọi ca dùng phản hồi từ MockWebServer theo thứ tự đã định.

### 22.1. Nhiệm vụ triển khai

1. Khai báo quyền `INTERNET` trong manifest.
2. Cấu hình Retrofit, Gson converter và OkHttp trong module Android.
3. Tạo `NoteDto`/`NotesPageDto` cùng `@SerializedName`.
4. Tạo domain `Note` và mapper `toDomain()` kiểm tra các trường bắt buộc.
5. Định nghĩa `NotesApi.getNote(@Path("id"))` là hàm `suspend`.
6. Tạo `OkHttpClient` dùng chung với `Accept: application/json` và timeout rõ ràng.
7. Tạo `Retrofit` với base URL của MockWebServer.
8. Viết `NotesRemoteDataSource.fetchNote` phân biệt success, 401, 404, HTTP error, lỗi mạng, JSON lỗi.
9. Dùng repository interface để ViewModel không biết Retrofit/DTO.
10. ViewModel phát `Loading`, `Data`, `NotFound`, `NeedsLogin`, `Error`.
11. Tạo Compose màn hình chỉ hiển thị UI state và nút Thử lại.
12. Chạy test JSON mapper và HTTP với MockWebServer.
13. Thử thêm một request POST ở môi trường test và xem JSON body, nhưng không bật retry tự động chưa có idempotency policy.
14. Nêu cách lưu dữ liệu vào Room và lên lịch WorkManager nếu mở rộng offline-first.

### 22.2. Dữ liệu giả lập

**Response hợp lệ — 200:**

```json
{
  "id": "note-02",
  "title": "Họp nhóm Android",
  "body": "Chuẩn bị demo Retrofit.",
  "updated_at": "2026-12-15T10:30:00Z"
}
```

**Response thiếu trường — 200:**

```json
{
  "id": "note-02",
  "title": null,
  "body": "Nội dung vẫn có",
  "updated_at": "2026-12-15T10:30:00Z"
}
```

**Response không tìm thấy — 404:**

```json
{
  "code": "NOTE_NOT_FOUND",
  "message": "Note does not exist"
}
```

Các ca độc lập. **Không cộng dồn response queue của ca trước vào ca sau** khi đánh giá. Mỗi test tạo server fixture hoặc reset phản hồi/hàng đợi phù hợp.

### 22.3. Ma trận kiểm thử

| Mã | Phản hồi/tình huống | Kết quả mong đợi | Quan sát | PASS/FAIL |
| --- | --- | --- | --- | --- |
| A01 | `200`, JSON hợp lệ. | `Success(Note("note-02", ...))`. | [Điền] | [Điền] |
| A02 | `200`, title null. | `InvalidData`, không hiện note hợp lệ giả. | [Điền] | [Điền] |
| A03 | `200`, thiếu id. | `InvalidData`. | [Điền] | [Điền] |
| A04 | `200`, JSON hỏng cú pháp. | Lỗi parse/invalid data, không crash UI. | [Điền] | [Điền] |
| A05 | `401`. | `Unauthorized`, UI yêu cầu đăng nhập. | [Điền] | [Điền] |
| A06 | `404`. | `NotFound`, UI ghi chú không tồn tại. | [Điền] | [Điền] |
| A07 | `500`. | `HttpError(500)`, có xử lý thử lại. | [Điền] | [Điền] |
| A08 | Server không phản hồi/timeout. | `NetworkError`. | [Điền] | [Điền] |
| A09 | `200`, body ghi chú rỗng nhưng field có mặt. | Thành công theo contract của bài. | [Điền] | [Điền] |
| A10 | Nhiều lần bấm Refresh. | Không cập nhật state sai thứ tự. | [Điền] | [Điền] |
| B01 | `GET /v1/notes/note-02`. | HTTP path và method đúng. | [Điền] | [Điền] |
| B02 | `POST /v1/notes`. | JSON body đúng title/body. | [Điền] | [Điền] |
| B03 | App offline có bản ghi Room. | UI vẫn đọc local, hiển thị trạng thái offline. | [Điền] | [Điền] |
| B04 | Room có pending edit, remote cũ. | Không ghi đè local thiếu conflict policy. | [Điền] | [Điền] |

### 22.4. Tiêu chí hoàn thành

- Một GET tới MockWebServer được Retrofit gửi qua OkHttp đúng URL/method.
- Gson parse đúng tên field JSON; `@SerializedName("updated_at")` hoạt động.
- Mapper không chấp nhận id/title bắt buộc bị thiếu.
- Repository phân biệt ít nhất HTTP 401, 404, 5xx, network failure và invalid payload.
- ViewModel/Compose không trực tiếp dùng `retrofit2.Response` hoặc `NoteDto`.
- Không có network call được tạo từ thân composable mỗi lần recompose.
- Có test hợp lệ và test lỗi, không chỉ chạy happy path.
- Không ghi token/nội dung riêng tư vào log.
- Biết rõ `Room` là đường lưu cục bộ và `WorkManager` là công việc nền, không đồng nghĩa đã hoàn tất đồng bộ.

### 22.5. Câu hỏi tự kiểm tra

1. Retrofit và OkHttp thực hiện những nhiệm vụ khác nhau như thế nào?
2. `GsonConverterFactory` giải quyết bước nào trong JSON → Kotlin?
3. Vì sao `NoteDto` không nên trở thành model UI duy nhất?
4. `@SerializedName("updated_at")` làm gì?
5. Tại sao DTO response nên xử lý thiếu field thay vì tin mọi Kotlin non-null?
6. `@GET`, `@Path` và `@Query` khác nhau ở đâu?
7. `Response<T>` có tự chuyển HTTP 404 thành exception không?
8. Vì sao `isSuccessful` chưa đủ để kết luận body có dữ liệu hợp lệ?
9. HTTP 404 và IOException khác nhau ở điểm nào?
10. Vì sao phải ném lại `CancellationException`?
11. Có cần luôn dùng `withContext(Dispatchers.IO)` quanh suspend Retrofit call không?
12. Vì sao không tạo `OkHttpClient` khi người dùng bấm nút Refresh?
13. Vì sao một POST có thể tạo bản ghi trùng khi retry sau timeout?
14. Khi JSON trả `"items":[]`, đó là lỗi mạng không?
15. Một MockWebServer test có xác nhận được contract của backend production thật không?
16. Khi app offline-first, nguồn dữ liệu nào thường cấp data cho UI?
17. Lý do không để network response ghi đè bản nháp pending trong Room là gì?
18. Tại sao không nên bật body logging trong bản phát hành?
19. Nếu server trả HTTP 200 nhưng `title = null`, tầng nào cần phát hiện?
20. WorkManager có tự giải quyết idempotency và xung đột dữ liệu không?

### 22.6. Gợi ý tự đối chiếu

1. Retrofit mô tả endpoint và chuyển đổi; OkHttp vận chuyển HTTP, quản lý kết nối/TLS/timeout/interceptor.
2. Chuyển response/request JSON sang/từ DTO.
3. DTO là contract của server, có thể thiếu trường hoặc thay đổi schema; UI/domain cần model được validate.
4. Liên kết JSON snake_case với thuộc tính Kotlin camelCase.
5. Server là đầu vào không tin cậy; converter có thể tạo null/bỏ qua kiểm tra non-null của Kotlin.
6. `@GET` chọn method/path, `@Path` điền placeholder, `@Query` thêm tham số URL.
7. Với `Response<T>`, HTTP error có thể được đọc qua `code/isSuccessful` thay vì mặc định ném `HttpException`.
8. Response 2xx có thể body null hoặc dữ liệu sai schema.
9. 404 là status từ server; IOException thường là lỗi transport.
10. Coroutine cancellation cần được lan truyền đúng, không hiển thị như lỗi mạng.
11. Thường không chỉ để gọi Retrofit suspend; network call đã được tích hợp bất đồng bộ.
12. Client dùng connection pool, dispatcher và cấu hình chung; tạo lại gây lãng phí.
13. Server có thể đã tạo note trước khi client nhận response; retry không idempotent tạo bản ghi nữa.
14. Không. Nếu đúng contract, đó là kết quả thành công với trang rỗng.
15. Chỉ xác nhận client/contract giả lập; cần thêm integration/contract test với backend thật.
16. Room/local database nếu được thiết kế làm source of truth.
17. Có thể làm mất sửa đổi offline chưa được đồng bộ.
18. Log có thể làm lộ nội dung ghi chú, token hoặc dữ liệu nhạy cảm.
19. Mapper/domain boundary sau converter; UI nhận `InvalidData`.
20. Không. Cần chính sách và hợp đồng server riêng.

## 23. Ghi nhớ

- **Retrofit** khai báo endpoint và phối hợp converter; **OkHttp** vận chuyển HTTP, TLS, connection pool, interceptor và timeout.
- Luồng dữ liệu đúng là **HTTP JSON → DTO → validate/map → domain model → repository → ViewModel → Compose**.
- `@SerializedName` nối tên JSON khác tên Kotlin, nhưng **không tự bảo đảm dữ liệu hợp lệ**.
- DTO response nên chịu được trường thiếu; **mapper phải kiểm tra** những gì domain yêu cầu.
- **HTTP error, IOException, JSON parse error và domain invalid data** là các nhóm lỗi khác nhau.
- `Response<T>` cho phép đọc status/body; `2xx` chưa đủ để dùng `body()!!`.
- `suspend` Retrofit phù hợp với coroutine; không gọi mạng trong thân composable.
- Tái sử dụng **OkHttpClient/Retrofit** từ DI/container thay vì tạo mới mỗi request.
- Bảo vệ **HTTPS, token và nội dung ghi chú**; logging ở production phải thận trọng.
- **POST retry cần idempotency**; WorkManager không tự đảm bảo exactly-once.
- Với offline-first, **Room thường là nguồn sự thật**, Retrofit lấy/đẩy dữ liệu, còn WorkManager điều phối nền khi cần.
- **MockWebServer + mapper unit tests** giúp thử response hợp lệ và lỗi mà không phụ thuộc backend thật.

### Tài liệu tham khảo chính thức

- [Android Developers — Connect to the network](https://developer.android.com/develop/connectivity/network-ops/connecting).
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer).
- [Android Developers — Get data from the internet with Retrofit](https://developer.android.com/codelabs/basic-android-kotlin-compose-getting-data-internet).
- [Retrofit — Square project](https://github.com/square/retrofit).
- [Retrofit — Documentation](https://square.github.io/retrofit/).
- [OkHttp — Official documentation](https://square.github.io/okhttp/).
- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/).
- [OkHttp — MockWebServer](https://github.com/square/okhttp/tree/master/mockwebserver).
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room).
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- [Android Developers — Security checklist](https://developer.android.com/privacy-and-security/security-tips).
