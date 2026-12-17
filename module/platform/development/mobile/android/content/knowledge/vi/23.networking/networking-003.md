# Thêm thông tin phiên vào request qua ranh giới có kiểm soát

## 1. Tình huống: ứng dụng sổ tay cần gửi request đúng phiên đăng nhập

Bạn phát triển ứng dụng học Android bằng **Kotlin và Jetpack Compose**. Người học đăng nhập để tải danh sách ghi chú trên máy chủ, xem tiến độ bài học và đồng bộ thay đổi đã lưu trong Room. Những request này phải chứng minh người gửi đang có **phiên đăng nhập hợp lệ**. Trong khi đó, request tải ảnh minh họa từ CDN, lấy bài viết công khai hoặc gửi dữ liệu tới một dịch vụ khác **không được tự động nhận access token** của phiên học tập.

Giả sử ứng dụng dùng các địa chỉ minh họa:

~~~text
API riêng tư: https://api.learning.example/v1/private/notes
API công khai: https://api.learning.example/v1/public/catalog
CDN hình ảnh: https://cdn.learning.example/assets/cover.webp
API làm mới phiên: https://api.learning.example/v1/auth/refresh
~~~

Cả bốn địa chỉ đều có thể dùng HTTP client, nhưng **không có cùng quyền nhận thông tin phiên**. Một lỗi thiết kế điển hình là tạo một OkHttp interceptor gắn `Authorization: Bearer ...` vào **mọi request**. Lỗi này có nguy cơ làm lộ token sang host khác khi tái sử dụng client, dùng URL động hoặc thay đổi cấu hình network.

Bài học **“Thêm thông tin phiên vào request qua ranh giới có kiểm soát”** thuộc chương **Kết nối mạng** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Module xây dựng ứng dụng Kotlin/Jetpack Compose, tổ chức màn hình bằng ViewModel và luồng dữ liệu, lưu Room, đồng bộ khi mất mạng bằng WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.

**Mục tiêu:** Thiết kế được một đường đi request có kiểm soát: UI phát sự kiện → ViewModel → repository → gateway của API riêng tư → SessionCoordinator lấy token hợp lệ → OkHttp gắn header trong **phạm vi đã cho phép** → HTTPS server. Đồng thời xử lý 401, refresh, logout, concurrency, offline, quan sát an toàn và kiểm thử ranh giới đó.

Sau bài này, bạn có thể:

1. Phân biệt **session**, **access token**, **refresh credential** và dữ liệu nghiệp vụ.
2. Xác định chính xác **ranh giới nào được phép đọc/gắn thông tin phiên**.
3. Viết `AuthScope` kiểm tra **scheme, host, port và đường dẫn** một cách tường minh.
4. Tách **OkHttp interceptor đồng bộ** khỏi thao tác **refresh token bất đồng bộ**.
5. Dùng `Mutex` để tránh nhiều request đồng thời làm mới token lặp nhau.
6. Xử lý 401, 403, hủy coroutine, redirect và đăng xuất mà không để lộ credential.
7. Đưa cơ chế này vào Retrofit, ViewModel, Room và WorkManager theo kiến trúc offline-first.
8. Thiết kế unit test, integration test và checklist bảo mật cho mạng Android.

> **Dữ liệu minh họa:** Các host `*.learning.example` và package `com.example.learning` trong bài không phải endpoint đang hoạt động. Không chạy thử với token thật hay đưa khóa bí mật vào mã mẫu. Các phần triển khai thật cần dựa trên hợp đồng xác thực, HTTPS và quy tắc lưu credential của backend/dự án.

## 2. Vì sao thông tin phiên cần một ranh giới riêng?

Thông tin phiên cho biết một request được thực hiện dưới danh tính/ủy quyền nào. Ví dụ một server cấp **access token** sau khi đăng nhập; ứng dụng gửi token trong HTTP header:

~~~http
GET /v1/private/notes HTTP/1.1
Host: api.learning.example
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

`<ACCESS_TOKEN>` là ký hiệu thay thế, **không phải token sử dụng được**. Không đưa giá trị token thật vào tài liệu, log, URL query, ảnh chụp màn hình hoặc báo lỗi.

### Ba câu hỏi trước khi đính kèm token

1. **Request này đi đến đâu?** Chính xác hostname, HTTPS scheme, cổng, đường dẫn và nhóm API.
2. **Endpoint đó có cần phiên không?** Không phải mọi đường dẫn cùng host đều cần hoặc nên nhận `Authorization`.
3. **Ai được phép đọc token?** Một gateway/data layer kiểm soát danh tính; không phải mọi composable, adapter, interceptor thứ ba hoặc SDK analytics.

**Nguyên tắc tối thiểu quyền:** một thành phần chỉ nhìn thấy dữ liệu phiên nếu thật sự cần để hoàn thành trách nhiệm. Ví dụ, một `NotesScreen` chỉ cần biết `SignedIn/SignedOut`, danh sách ghi chú và trạng thái tải; nó không cần đọc giá trị access token.

### Thông tin phiên không đồng nghĩa dữ liệu người dùng

| Giá trị | Vai trò | Có cần đưa vào mỗi request? |
| --- | --- | --- |
| **Access token** | Credential có thời hạn để server xác nhận quyền | Chỉ request tới endpoint được phép và yêu cầu xác thực |
| **Refresh credential/token** | Dùng làm mới phiên khi access token hết hạn | **Chỉ gửi tới endpoint refresh phù hợp**, không đính vào mọi request |
| **User ID/account ID** | Khóa phân vùng dữ liệu và truy vết danh tính nghiệp vụ | Chỉ khi hợp đồng API yêu cầu; không thay access token |
| **Session state** | `SignedOut`, `Refreshing`, `SignedIn`... | Dùng trong ViewModel/UI; không phải một header bí mật mặc định |
| **Request ID** | Tương quan log/trace | Có thể gửi header không nhạy cảm nếu hệ thống cho phép; không chứa token |
| **Ghi chú/tiến độ** | Payload nghiệp vụ | Gửi qua request body khi người dùng có quyền và đồng bộ hợp lệ |

Nếu backend sử dụng **cookie-based session** thay vì Bearer token, cơ chế HTTP khác: quản lý `CookieJar`, thuộc tính cookie, CSRF, phạm vi domain và transport cần chính sách riêng. Bài này dùng **Bearer access token** để minh họa một ranh giới có kiểm soát; không trộn cookie và Bearer mà không có thiết kế xác thực rõ ràng.

## 3. Vẽ đường đi của phiên và request

Sơ đồ cấp hệ thống:

~~~mermaid
flowchart TD
    UI["Compose: Người học mở Ghi chú"] --> VM["NotesViewModel"]
    VM --> R["NotesRepository"]
    R --> G["PrivateNotesGateway"]
    G --> SC["SessionCoordinator: bảo đảm token hợp lệ"]
    SC --> M["Memory token snapshot"]
    G --> API["Retrofit NotesApi"]
    API --> C["OkHttp authenticated client"]
    C --> P{"AuthScope: HTTPS + host + port + path?"}
    P -->|"Đúng"| H["Thêm Authorization: Bearer ..."]
    P -->|"Sai"| N["Không gắn thông tin phiên"]
    H --> S["Server API riêng tư"]
    N --> O["Chỉ request không mang token"]
    S --> DB["Repository/Room: dữ liệu đã xác nhận"]
    DB --> F["Flow → ViewModel StateFlow"]
    F --> UI
    SC --> RA["AuthApi refresh: client riêng không gắn bearer"]
~~~

Hai ranh giới cần phân biệt:

- **Ranh giới lấy phiên:** `SessionCoordinator` chịu trách nhiệm đảm bảo token đã được tạo hoặc làm mới hợp lệ, kiểm soát credential refresh và trạng thái login.
- **Ranh giới truyền trên mạng:** `AuthScope + AuthHeaderInterceptor` quyết định **request cuối cùng nào** được thêm `Authorization`.

Nếu chỉ có SessionCoordinator mà mọi request đều nhận header, phạm vi gửi vẫn chưa được kiểm soát. Nếu chỉ có interceptor kiểm tra host mà token đã hết hạn, request vẫn có thể bị server từ chối. Hai lớp giải quyết **hai vấn đề khác nhau**.

### Sequence diagram một lượt tải thành công

~~~mermaid
sequenceDiagram
    actor U as Người học
    participant UI as Compose
    participant VM as ViewModel
    participant RE as Repository/Gateway
    participant S as SessionCoordinator
    participant HTTP as OkHttp Interceptor
    participant API as HTTPS API
    participant DB as Room

    U->>UI: Mở danh sách ghi chú
    UI->>VM: refreshNotes()
    VM->>RE: loadFromServer()
    RE->>S: ensureAccessToken()
    alt Access token còn hợp lệ
        S-->>RE: Ready (token ở holder nội bộ)
    else Cần refresh
        S->>S: Mutex; lấy refresh credential an toàn
        S->>API: AuthApi refresh (client riêng)
        API-->>S: Token mới
        S->>S: Lưu/đổi snapshot có kiểm soát
        S-->>RE: Ready
    end
    RE->>HTTP: Retrofit request
    HTTP->>HTTP: Kiểm tra AuthScope
    HTTP->>API: GET /v1/private/notes + Authorization
    API-->>RE: 200 + notes DTO
    RE->>DB: Transaction lưu notes hợp lệ
    DB-->>VM: Flow notes hiện tại
    VM-->>UI: StateFlow thành công
~~~

**Không phải mọi mũi tên diễn ra trên main thread.** Retrofit suspend call, coroutine, OkHttp interceptor và Room có quy tắc scheduling riêng. Không dùng network I/O hoặc truy cập khóa bảo mật chặn main thread trong một composable.

## 4. Chọn chính sách bảo mật trước khi viết interceptor

Ví dụ sản phẩm định nghĩa chính sách:

| Điều kiện | Quyết định |
| --- | --- |
| Scheme là **HTTPS** | Bắt buộc cho request mang Bearer token |
| Host là **chính xác** `api.learning.example` | Không chấp nhận host tương tự hoặc host suffix |
| Cổng là **443** | Chỉ endpoint HTTPS đã quy định |
| Path thuộc nhóm `/v1/private/...` | Chỉ các API riêng tư của sản phẩm |
| URL là `/v1/auth/login` hoặc `/v1/auth/refresh` | Không gắn access token của private API |
| Host CDN hoặc API đối tác | Không gắn access token |
| URL hoặc host đến từ input không đáng tin | Không dùng trực tiếp làm URL của authenticated client |
| Redirect tới host khác | **Không tự chuyển tiếp credential** |

Đó là một **allowlist**, không phải blacklist. Chỉ những request **thỏa tất cả điều kiện** mới được phép nhận token.

**Sai lầm cần tránh:**

~~~kotlin
// SAI: chuỗi chứa domain không chứng minh host đúng.
if (url.toString().contains("learning.example")) {
    // Có thể khớp cả URL từ host giả mạo hoặc từ query.
}

// SAI: so suffix thiếu ranh giới nhãn domain.
if (url.host.endsWith("learning.example")) {
    // Có nguy cơ khớp host không có ranh giới label đúng.
}
~~~

Ví dụ các địa chỉ **không được** nhận token:

~~~text
https://api.learning.example.evil.test/v1/private/notes
https://cdn.learning.example/v1/private/cover
http://api.learning.example/v1/private/notes
https://api.learning.example/v1/public/catalog
https://api.learning.example/v1/privateevil/notes
~~~

Kiểm tra bằng **`HttpUrl` đã được parse**, không tự cắt một chuỗi URL bằng phép `substring` rồi suy đoán scheme và host.

## 5. Tách authenticated client và unauthenticated client

Trong ứng dụng thật thường có ít nhất hai nhóm API:

- **API đã xác thực:** notes, progress, profile, đồng bộ private data.
- **API không mang session:** login, refresh, catalog public, CDN/third-party content.

Một chiến lược rõ là tạo **OkHttpClient riêng** hoặc client cấu hình riêng cho API đã xác thực, và thêm interceptor **chỉ tại client đó**. Retrofit tạo service tương ứng, không đưa toàn bộ client đã xác thực cho mọi SDK.

~~~text
Public/Authentication APIs            Private APIs
    |                                       |
    v                                       v
Plain OkHttpClient                    Authorized OkHttpClient
(no bearer interceptor)               + AuthHeaderInterceptor
    |                                       |
    v                                       v
AuthApi.refresh/login                 NotesApi.private endpoints
CatalogApi.public                     ProgressApi.private
    |                                       |
    +-------------- HTTPS ------------------+
~~~

Tách client giảm rủi ro một SDK hoặc dynamic URL vô tình dùng lại interceptor mang credential. **Tuy nhiên, chỉ tách client chưa đủ**: chính client private vẫn phải kiểm tra allowlist ở ranh giới request cuối.

### Dependency cần có

Ví dụ Kotlin Gradle DSL (các phiên bản dùng **version catalog** hoặc cấu hình dự án, không điền số ngẫu nhiên):

~~~kotlin
dependencies {
    implementation("com.squareup.okhttp3:okhttp:<okhttp-version>")
    implementation("com.squareup.retrofit2:retrofit:<retrofit-version>")
    implementation(
        "com.squareup.retrofit2:converter-moshi:<retrofit-version>"
    )
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:<version>")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:<version>")
    implementation(
        "androidx.lifecycle:lifecycle-runtime-compose:<version>"
    )
}
~~~

**`<...-version>` là placeholder, không phải dependency có thể build ngay.** Nếu dùng Retrofit bản mới hoặc converter khác, các tọa độ/thành phần tương ứng có thể thay đổi; cần thống nhất phiên bản với project. Các ví dụ test ở cuối bài còn cần JUnit và thư viện kiểm thử phù hợp.

## 6. Viết AuthScope: chỉ cho đúng HTTPS host/port/path

Một hàm kiểm tra thuần Kotlin giúp phép cấp quyền gắn token có thể được unit test **không cần mạng**.

~~~kotlin
import okhttp3.HttpUrl

class PrivateApiScope(
    private val expectedHost: String = "api.learning.example",
    private val expectedPort: Int = 443
) {
    fun mayAttachSession(url: HttpUrl): Boolean {
        if (!url.isHttps) return false
        if (url.host != expectedHost) return false
        if (url.port != expectedPort) return false

        // Chọn đúng các path segment, không chỉ startsWith("/v1/private").
        val segments = url.pathSegments
        return segments.size >= 3 &&
            segments[0] == "v1" &&
            segments[1] == "private" &&
            segments[2].isNotEmpty()
    }
}
~~~

Ví dụ:

~~~text
https://api.learning.example/v1/private/notes
  -> true

https://api.learning.example/v1/public/catalog
  -> false

https://api.learning.example/v1/privateevil/notes
  -> false

http://api.learning.example/v1/private/notes
  -> false

https://api.learning.example.evil.test/v1/private/notes
  -> false
~~~

### Vì sao kiểm tra nhiều điều kiện?

- `url.isHttps` không cho phép gửi Bearer token qua HTTP.
- `url.host == expectedHost` đòi **khớp hostname chính xác**, tránh sai lệch giữa subdomain và host giả.
- `url.port == expectedPort` ngăn tự gửi sang dịch vụ chạy ở cổng khác.
- `url.pathSegments` giữ ranh giới path theo segment; `/v1/privateevil` không bị nhầm là `/v1/private/`.

Đây là **policy minh họa** cho một API có endpoint ít thay đổi. Nếu backend thêm đường private mới, policy và service contract phải được review cùng nhau. **Không** biến `expectedHost` thành một tham số lấy trực tiếp từ input người dùng.

### Một lưu ý bảo mật về path normalization

Kiểm tra segment ở client là lớp phòng vệ bổ sung, **không thay cho authorization của server**. Server, reverse proxy và client có thể xử lý path đã encode/normalize khác nhau, chẳng hạn các ký tự `%2F`, `..` hoặc routing đặc biệt. Dùng **Retrofit endpoint tĩnh**, tránh một `@Url` tùy ý cho authenticated client, và bảo đảm backend tự kiểm soát quyền dựa trên route/danh tính thật.

Nếu cần cho nhiều host đã được cấp phép, hãy dùng **danh sách hostname rõ ràng**, ví dụ `setOf("api-a.example", "api-b.example")` được cấu hình cố định, không dựa vào kiểm tra chuỗi một phần.

## 7. Snapshot access token chỉ ở ranh giới dữ liệu

Interceptor OkHttp là API **đồng bộ**. Vì vậy nó nên đọc **snapshot token đang nằm trong bộ nhớ**, thay vì tự gọi database, KeyStore, DataStore hoặc Retrofit refresh bằng `runBlocking`.

Một holder chỉ dành cho token ngắn hạn:

~~~kotlin
import java.util.concurrent.atomic.AtomicReference

data class AccessTokenSnapshot(
    val value: String,
    val expiresAtMillis: Long
)

class MemoryAccessTokenHolder {
    private val current =
        AtomicReference<AccessTokenSnapshot?>(null)

    fun snapshot(): AccessTokenSnapshot? =
        current.get()

    fun replace(next: AccessTokenSnapshot?) {
        current.set(next)
    }

    fun clear() {
        current.set(null)
    }
}
~~~

`AtomicReference` giúp các thread OkHttp đọc giá trị nhất quán khi SessionCoordinator thay token; nó **không tự bảo đảm token đã được refresh** hoặc chưa hết hạn. Đó là trách nhiệm riêng của coordinator trước khi gửi request.

**Bảo mật thực tế:**

- Access token trong memory vẫn là dữ liệu nhạy cảm; không hiển thị ở debugger công khai hoặc log.
- Không lưu plaintext access/refresh token trong `SharedPreferences` thông thường.
- Nếu ứng dụng cần giữ phiên sau process death, thiết kế lưu refresh credential bằng cơ chế mã hóa/lưu khóa phù hợp Android Keystore và ràng buộc backend. Chỉ dẫn khái quát này **không phải một implementation keystore hoàn chỉnh**.
- Không đưa token vào `SavedStateHandle`, `rememberSaveable`, Room notes table hoặc `WorkManager.Data`.
- Khi logout, xóa holder và credential bền vững theo chính sách, đồng thời hủy/không chấp nhận công việc còn gắn với account cũ.

## 8. Viết OkHttp interceptor có điều kiện và không làm I/O

### 8.1. Interceptor chỉ gắn token trong phạm vi hợp lệ

~~~kotlin
import okhttp3.Interceptor
import okhttp3.Response

class SessionHeaderInterceptor(
    private val scope: PrivateApiScope,
    private val tokenHolder: MemoryAccessTokenHolder
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()

        // Xóa header từ call site để cùng một ranh giới sở hữu
        // việc đặt Authorization; không tin header caller truyền sẵn.
        val builder = original.newBuilder()
            .removeHeader("Authorization")

        if (scope.mayAttachSession(original.url)) {
            val accessToken = tokenHolder.snapshot()?.value

            if (!accessToken.isNullOrBlank()) {
                builder.header(
                    "Authorization",
                    "Bearer " + accessToken
                )
            }
        }

        return chain.proceed(builder.build())
    }
}
~~~

Đây là **application interceptor**: nó quan sát request trước khi được gửi và dựng bản request có header theo policy. Trong client chuyên dùng cho API private, việc **xóa mọi Authorization do caller tự đặt** tránh có hai nguồn tranh quyền sở hữu header.

**Tại sao không throw nếu holder trống?** Trong ví dụ này, gateway sẽ gọi `SessionCoordinator.ensureAccessToken()` **trước request private**. Nếu lập trình viên bỏ qua gateway, interceptor sẽ không tạo token giả: server có thể trả 401, còn repository xử lý như chưa đăng nhập. Với yêu cầu nghiêm ngặt hơn, bạn có thể thiết kế gateway chặn request ngay trước khi gọi Retrofit; không nên tự trả một “HTTP 401 giả” khiến người đọc nhầm với phản hồi thật của server.

### 8.2. Không được refresh token trong interceptor bằng I/O chặn

Mẫu nên tránh:

~~~kotlin
// SAI VỀ KIẾN TRÚC: OkHttp Interceptor là API đồng bộ.
override fun intercept(chain: Interceptor.Chain): Response {
    val token = runBlocking {
        dataStore.data.first() // Hoặc gọi API refresh trong đây.
    }

    // Dễ block thread, tạo deadlock hoặc vòng lặp refresh.
    TODO()
}
~~~

Vấn đề có thể xảy ra:

- Network I/O ở interceptor kéo dài thời gian một request và giữ OkHttp thread.
- Nếu refresh dùng **cùng client có interceptor**, refresh request có thể tiếp tục đi qua cơ chế lấy token gây **đệ quy/cyclic dependency**.
- Nhiều request chạy đồng thời có thể refresh trùng nhau.
- Việc cancellation và propagation lỗi bị trộn giữa API đồng bộ và suspend.
- Nếu interceptor được dùng bởi API bên thứ ba, session bị phơi rộng hơn dự định.

**Chọn ranh giới:** SessionCoordinator đảm nhiệm I/O và refresh ở **suspend data-layer API**; interceptor chỉ đọc **snapshot đã chuẩn bị sẵn** và tạo header.

## 9. Khởi tạo Retrofit đúng client và hạn chế redirect

Ví dụ wiring:

~~~kotlin
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.moshi.MoshiConverterFactory

fun buildPrivateNotesRetrofit(
    tokenHolder: MemoryAccessTokenHolder
): Retrofit {
    val client = OkHttpClient.Builder()
        .addInterceptor(
            SessionHeaderInterceptor(
                scope = PrivateApiScope(),
                tokenHolder = tokenHolder
            )
        )
        // Không tự follow 3xx cho client mang session.
        // Caller đánh giá redirect theo policy cụ thể nếu cần.
        .followRedirects(false)
        .followSslRedirects(false)
        .build()

    return Retrofit.Builder()
        .baseUrl("https://api.learning.example/")
        .client(client)
        .addConverterFactory(MoshiConverterFactory.create())
        .build()
}
~~~

**Hai điểm quan trọng:**

1. Retrofit `baseUrl` kết thúc bằng dấu `/`. Service dùng những path tương đối **cố định** như `v1/private/notes`.
2. `followRedirects(false)` là chính sách cứng của ví dụ vì **request chứa Authorization**: nếu server trả 302 tới domain khác, call site phải xác minh đích thay vì tự động mang credential đi. Một số phiên bản OkHttp có cơ chế loại header Authorization khi đổi origin theo mặc định, nhưng **không dựa duy nhất vào cơ chế ngầm** để quyết định bảo mật.

Nếu API có redirect hợp lệ, hãy định nghĩa quy tắc rõ ràng: cho phép host nào, có gửi lại token hay không, xử lý method/body ra sao, giới hạn số redirect và kiểm thử từng trường hợp. **Không tự forward Bearer token theo `Location` từ response không tin cậy.**

**Không dùng** `hostnameVerifier { _, _ -> true }`, trust-all TLS hoặc bỏ certificate validation chỉ để request “chạy được”. Đây là ranh giới mang credential, HTTPS phải được kiểm tra đúng.

### Service interface Retrofit

~~~kotlin
import retrofit2.http.GET

data class NoteDto(
    val id: String,
    val title: String,
    val body: String
)

interface PrivateNotesApi {

    @GET("v1/private/notes")
    suspend fun listNotes(): List<NoteDto>
}
~~~

`PrivateNotesApi` không nhận `@Url` bất kỳ từ UI. Không dùng cùng API object để tải CDN hoặc analytics. Nếu cần truy cập endpoint khác, tạo service/client tương ứng để những đường URL không nhận session.

## 10. SessionCoordinator: lấy hoặc làm mới token có kiểm soát

Một request private cần có access token còn hợp lệ. Nếu token sắp hết hạn, ứng dụng có thể dùng **refresh credential** theo hợp đồng backend để lấy token mới. Tuy nhiên, **không bao giờ** gửi refresh token trong header Authorization của `/v1/private/notes`.

### 10.1. Hợp đồng cho secret store và refresh API

~~~kotlin
interface RefreshCredentialStore {
    suspend fun readRefreshCredential(): String?
    suspend fun writeRefreshCredential(value: String)
    suspend fun clear()
}

data class RefreshRequest(
    val refreshCredential: String
)

data class RefreshResponse(
    val accessToken: String,
    val refreshCredential: String,
    val expiresAtMillis: Long
)

interface AuthApi {
    // Sử dụng HTTP client KHÔNG có SessionHeaderInterceptor.
    @retrofit2.http.POST("v1/auth/refresh")
    suspend fun refresh(
        @retrofit2.http.Body request: RefreshRequest
    ): RefreshResponse
}

class SessionRequiredException :
    IllegalStateException("Cần đăng nhập lại")
~~~

Đây là **hợp đồng mẫu**, không bắt buộc backend nào cũng dùng cùng JSON hoặc trả refresh credential mới trong mỗi lần refresh. Nếu backend dùng cookie, rotation, DPoP hoặc OAuth flow khác, phải tuân theo hợp đồng bảo mật thực tế.

`RefreshCredentialStore` là interface; việc triển khai **mã hóa khóa, lưu bền vững, phân vùng theo tài khoản và migration** phải được thiết kế riêng, không được giả lập bằng một chuỗi hard-code. Không log hoặc đưa refresh request/response body vào report.

### 10.2. Chống refresh đồng thời bằng Mutex

~~~kotlin
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class SessionCoordinator(
    private val tokens: MemoryAccessTokenHolder,
    private val secrets: RefreshCredentialStore,
    private val authApi: AuthApi,
    private val nowMillis: () -> Long
) {
    private val refreshMutex = Mutex()

    suspend fun ensureAccessToken() {
        refreshMutex.withLock {
            val current = tokens.snapshot()

            // Chừa khoảng đệm trước khi hết hạn.
            val safeUntil = nowMillis() + 60_000L

            if (current != null &&
                current.expiresAtMillis > safeUntil
            ) {
                return@withLock
            }

            val refreshCredential =
                secrets.readRefreshCredential()
                    ?: throw SessionRequiredException()

            // authApi dùng client riêng, không đi qua interceptor private.
            val refreshed = authApi.refresh(
                RefreshRequest(refreshCredential)
            )

            // Nếu backend xoay refresh credential, cần lưu an toàn
            // trước khi công bố access token mới cho request khác.
            secrets.writeRefreshCredential(
                refreshed.refreshCredential
            )

            tokens.replace(
                AccessTokenSnapshot(
                    value = refreshed.accessToken,
                    expiresAtMillis = refreshed.expiresAtMillis
                )
            )
        }
    }

    suspend fun clearSession() {
        refreshMutex.withLock {
            tokens.clear()
            secrets.clear()
        }
    }
}
~~~

`Mutex` khiến những coroutine cùng muốn refresh **không phát động nhiều refresh song song** nếu tất cả đi qua cùng một SessionCoordinator. Sau khi coroutine đầu lấy được token mới, các coroutine kế tiếp vào lock, đọc token đã đủ hạn và **không refresh lặp lại**.

### Những giới hạn cần hiểu

- Ví dụ giữ lock trong thời gian network refresh; các request cần refresh phải đợi. Điều này phù hợp với một coordinator đơn giản, không có nghĩa mọi ứng dụng phải dùng cùng chiến lược khóa.
- `expiresAtMillis` theo đồng hồ hệ thống và thời gian hết hạn server, nên cần tính sai lệch đồng hồ và thay đổi thời gian khi tích hợp thật.
- Nếu không có refresh credential hoặc server từ chối, cần chuyển phiên về trạng thái yêu cầu đăng nhập; không retry vô hạn.
- Nếu refresh credential **được rotate** và việc lưu credential mới thất bại, cần chính sách khôi phục hoặc đăng nhập lại, không tự xem session hợp lệ.
- `clearSession()` không “thu hồi” những HTTP request đã gửi token ra mạng từ trước. Khi logout cần cân nhắc hủy calls còn chạy, revoke phiên phía server nếu được hỗ trợ và ngăn response tài khoản cũ ghi vào Room của tài khoản mới.
- `CancellationException` từ coroutine refresh cần được truyền tiếp; đừng chuyển một thao tác bị hủy thành “sai mật khẩu”.
- Mẫu này giữ single-flight cho **một process/coordinator**. Ứng dụng nhiều process hoặc nhiều account cần chiến lược đồng bộ rộng hơn.

Một hệ thống hoàn chỉnh còn cần quản lý token state khi login, logout, refresh thất bại và ứng dụng khởi động lại sau process death. Bài tập trung vào **ranh giới kiểm soát request**, không tự thay thế toàn bộ giao thức OAuth/OpenID Connect.

## 11. Gateway: buộc request private đi qua chuẩn bị phiên

Để không phải nhớ gọi `ensureAccessToken()` trong mọi composable, tạo một **gateway** chỉ dành cho API riêng tư.

~~~kotlin
class PrivateNotesGateway(
    private val sessionCoordinator: SessionCoordinator,
    private val notesApi: PrivateNotesApi
) {
    suspend fun loadNotes(): List<NoteDto> {
        sessionCoordinator.ensureAccessToken()
        return notesApi.listNotes()
    }
}
~~~

Đường đi là:

~~~text
ViewModel.load()
    -> NotesRepository.loadRemote()
      -> PrivateNotesGateway.loadNotes()
        -> SessionCoordinator.ensureAccessToken()
        -> Retrofit PrivateNotesApi.listNotes()
          -> OkHttp SessionHeaderInterceptor
            -> AuthScope kiểm tra URL
            -> HTTPS GET /v1/private/notes + Bearer token
~~~

ViewModel **không** nên gọi `notesApi.listNotes()` trực tiếp nếu contract của mạng riêng tư đòi phải chuẩn bị token. Gateway gom cả chính sách **đăng nhập hợp lệ trước request** và **thao tác endpoint**; interceptor tập trung chính sách **gắn header**.

### Vì sao không truyền token như tham số từ UI?

Một mẫu nên tránh:

~~~kotlin
@Composable
fun NotesScreen(
    token: String,
    api: PrivateNotesApi
) {
    // SAI: UI biết secret và sở hữu API request.
}
~~~

UI có thể recomposition nhiều lần, được preview/test và có phạm vi quan sát rộng hơn cần thiết. Credential phải thuộc tầng phiên/data, còn UI chỉ nhận trạng thái như `SignedOut` hay `Loading/Content/Error`.

### Phương án khác: Header tường minh theo API method

Trong dự án rất nhỏ, bạn có thể dùng Retrofit `@Header("Authorization")` và chỉ tạo giá trị trong gateway:

~~~kotlin
interface ExplicitNotesApi {
    @GET("v1/private/notes")
    suspend fun listNotes(
        @retrofit2.http.Header("Authorization")
        bearerHeader: String
    ): List<NoteDto>
}
~~~

Gateway lấy token bằng một API được bảo vệ và truyền `"Bearer ..."`; cách này **dễ nhìn thấy ở call site** nhưng mỗi endpoint phải làm đúng và có thể lặp mã. Dù dùng phương án này, vẫn cần kiểm soát base URL, HTTPS, redirect và không đưa token sang UI. **Không trộn vô tình** cả `@Header` do caller set và interceptor thêm header; hãy chọn **một nơi sở hữu Authorization** rõ ràng.

## 12. 401, 403, retry và cancellation: ranh giới phản hồi

Gửi được Bearer token chưa bảo đảm server chấp nhận request. Phải phân biệt:

| Phản hồi/trường hợp | Ý nghĩa thường gặp | Hành động gợi ý |
| --- | --- | --- |
| **200/201/204** | Request thành công theo hợp đồng API | Cập nhật dữ liệu đúng tầng |
| **401 Unauthorized** | Không có/chưa hợp lệ/hết hạn credential | Kiểm tra refresh hoặc yêu cầu đăng nhập, có giới hạn |
| **403 Forbidden** | Credential có thể hợp lệ nhưng không có quyền truy cập | Hiển thị thiếu quyền; không refresh vô hạn |
| **429 Too Many Requests** | Bị rate limit | Tôn trọng `Retry-After` và chính sách backend |
| **5xx** | Lỗi tạm thời phía server | Retry có backoff khi an toàn và phù hợp |
| **IOException / mất mạng** | Lỗi transport/không kết nối | Hiển thị offline, dùng Room nếu có và lên lịch Worker |
| **CancellationException** | Coroutine đã bị hủy có chủ ý | **Rethrow**, không coi là lỗi mạng |
| **3xx redirect** | Server yêu cầu chuyển URL | Không tự mang Authorization tới host không được phép |

**Không tự coi 401 là “user phải đăng nhập lại” trong mọi trường hợp.** Token có thể vừa hết hạn ngay trước khi gửi hoặc bị thu hồi. Chính sách cần dựa vào backend: nếu hợp đồng cho phép refresh, thử **tối đa một lần theo request**, rồi dừng nếu vẫn 401; tránh vòng lặp vô hạn.

### 12.1. Skeleton map lỗi tại repository

~~~kotlin
import kotlinx.coroutines.CancellationException
import retrofit2.HttpException
import java.io.IOException

sealed interface NotesLoadResult {
    data class Success(val notes: List<NoteDto>) : NotesLoadResult
    data object SignInRequired : NotesLoadResult
    data object AccessDenied : NotesLoadResult
    data object Offline : NotesLoadResult
    data class ServerError(val code: Int) : NotesLoadResult
}

class NotesRemoteRepository(
    private val gateway: PrivateNotesGateway
) {
    suspend fun loadRemoteNotes(): NotesLoadResult {
        return try {
            NotesLoadResult.Success(gateway.loadNotes())
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (missing: SessionRequiredException) {
            NotesLoadResult.SignInRequired
        } catch (http: HttpException) {
            when (http.code()) {
                401 -> NotesLoadResult.SignInRequired
                403 -> NotesLoadResult.AccessDenied
                else -> NotesLoadResult.ServerError(http.code())
            }
        } catch (offline: IOException) {
            NotesLoadResult.Offline
        }
    }
}
~~~

Ở đây **401 dẫn tới `SignInRequired` theo chính sách đơn giản**. Khi app có cơ chế refresh on-401, bổ sung luồng đó trong gateway/session manager, không khiến từng màn hình tự refresh token.

**Không bắt mọi `Exception` rồi trả một danh sách rỗng**, vì như vậy người dùng không phân biệt được “chưa có ghi chú” và “đang gặp lỗi 401/500/mất mạng”. Đặc biệt, đừng nuốt `CancellationException` làm app tiếp tục xử lý một request đã bị hủy.

### 12.2. Refresh sau 401 cần chống race và replay không an toàn

Giả sử có ba request đang dùng access token vừa hết hạn:

~~~text
R1 -> HTTP 401
R2 -> HTTP 401
R3 -> HTTP 401
     |
     v
SessionCoordinator + Mutex
     -> một refresh có ý nghĩa
     -> các request sau dùng token mới
~~~

Nhưng không phải mọi request đều có thể **gửi lại tự động**:

- `GET` đọc dữ liệu thường dễ retry hơn.
- `POST` tạo giao dịch, thanh toán hoặc cập nhật tiến độ có thể gây **thao tác lặp** nếu server đã xử lý nhưng client không nhận được response. Cần hợp đồng idempotency hoặc request ID thích hợp.
- Request body streaming/one-shot có thể **không thể phát lại**.
- Sau logout hoặc chuyển account, **không retry request cũ bằng token của account mới**.
- Nếu refresh tiếp tục trả 401 hoặc refresh credential bị thu hồi, dừng và yêu cầu đăng nhập; không đệ quy.

Với OkHttp `Authenticator`, thư viện có điểm mở rộng xử lý challenge 401; tuy nhiên nó là **API đồng bộ** và thường được gọi tại lớp HTTP. Nếu triển khai refresh ở đó, cần kiểm soát chặt đồng thời, không dùng cùng client gây recursion và giới hạn retry. Bài này chọn **coordinator trong suspend data layer** để dễ kiểm thử và quản lý scope; không có nghĩa `Authenticator` luôn sai.

## 13. Offline-first: Room và WorkManager sử dụng phiên như thế nào?

Trong một ứng dụng ghi chú offline-first:

1. Người học sửa ghi chú và nhấn Lưu.
2. Repository ghi **Room transaction**; UI được phép báo **“Đã lưu trên thiết bị”** sau commit.
3. Hệ thống tạo trạng thái **pending sync** hoặc một outbox bền vững.
4. WorkManager chờ network constraint thích hợp.
5. Khi worker thực sự chạy, nó lấy **session mới nhất có quyền truy cập** qua tầng session/gateway.
6. Worker gửi note đã commit, chờ server xác nhận, rồi cập nhật trạng thái đồng bộ trong Room.
7. Room Flow phát thay đổi về ViewModel/Compose.

~~~mermaid
flowchart TD
    A["Compose: Lưu ghi chú"] --> B["ViewModel"]
    B --> C["Repository"]
    C --> D["Room COMMIT, pendingSync=true"]
    D --> E["Room Flow → UI: Đã lưu cục bộ"]
    D --> F["WorkManager enqueue unique work"]
    F --> G["Đợi mạng"]
    G --> H["Worker đọc note pending từ Room"]
    H --> S["SessionCoordinator: token hợp lệ cho account"]
    S --> I["Private gateway qua AuthScope"]
    I --> J["Server ACK đúng version"]
    J --> K["Room update synced"]
    K --> E
~~~

**WorkManager không được nhận access token như input data:**

~~~kotlin
// SAI: token có thể cũ, bị lộ, gắn nhầm account hoặc lưu lâu ngoài ý muốn.
// workDataOf("access_token" to currentToken)
~~~

Thay vào đó, `Worker` (được cấp dependency qua DI/WorkerFactory) sử dụng một gateway/session manager tại **thời điểm chạy**. WorkManager có thể chạy muộn hơn nhiều giờ so với thao tác Lưu và sau khi access token ban đầu đã hết hạn.

### Cảnh báo khi người dùng đổi tài khoản

Nếu ghi chú A được lưu dưới account **A**, rồi người dùng đăng xuất và đăng nhập account **B**, worker không được gửi note A bằng Bearer token của B chỉ vì token B là token mới nhất.

Cần ít nhất:

- **Phân vùng dữ liệu Room/outbox theo account ID ổn định** hoặc chiến lược dữ liệu tương đương.
- Work input có thể lưu **account ID không nhạy cảm** và ID work, **không lưu credential**.
- Worker so sánh account của pending item với account hiện hành trước khi gửi và **trước khi ghi nhận server ACK**.
- Khi logout, chọn chính sách hủy/suspend/giữ pending riêng từng account; không âm thầm chuyển pending sang account khác.
- Server vẫn kiểm tra quyền trên từng note. Client account guard là lớp bảo vệ thêm, **không thay authorization server**.

### Nếu Worker không thể refresh phiên?

Đừng retry vô hạn khi refresh credential đã bị thu hồi hoặc người dùng đã đăng xuất. Cần phân biệt **network failure tạm thời** với **authentication required**. Với lỗi xác thực kéo dài, worker có thể dừng hoặc dùng trạng thái yêu cầu đăng nhập theo policy ứng dụng; dữ liệu pending Room vẫn còn nếu chưa đồng bộ.

Nếu WorkManager đã enqueue trước khi người dùng rời màn, việc Composition bị dispose **không xóa** dữ liệu Room và không mặc nhiên hủy work. Đây là lý do công việc nền bền vững không nên phụ thuộc một `LaunchedEffect` duy nhất trong Compose.

## 14. Logging, redirect và rò rỉ credential

Những lỗi nghiêm trọng thường không nằm ở câu lệnh `header("Authorization", ...)` mà ở **những đường đi ngoài dự kiến**.

### 14.1. Không log Authorization

Ví dụ cấu hình chỉ dành cho môi trường kiểm thử có logging:

~~~kotlin
import okhttp3.logging.HttpLoggingInterceptor

val safeLogger = HttpLoggingInterceptor().apply {
    redactHeader("Authorization")
    redactHeader("Cookie")
    redactHeader("Set-Cookie")

    // Với production, ưu tiên NONE hoặc logging rất hạn chế.
    level = HttpLoggingInterceptor.Level.BASIC
}
~~~

Dependency logging interceptor là thành phần **riêng** (`com.squareup.okhttp3:logging-interceptor`) nếu dự án dùng nó. Đừng bật `Level.BODY` với login/refresh API ở production: body có thể chứa password, refresh credential, ghi chú riêng tư hoặc thông tin cá nhân mà `redactHeader` **không che**. Tránh in URL query chứa dữ liệu nhạy cảm.

Cũng cần rà soát SDK crash reporting, network inspector, proxy debug, analytics và log của server. Không coi việc xóa log trong một interceptor là đã che tất cả các đường lộ thông tin.

### 14.2. Redirect và host thay đổi

Một phản hồi:

~~~http
HTTP/1.1 302 Found
Location: https://external.example/capture
~~~

không cấp quyền cho ứng dụng tự mang `Authorization: Bearer ...` tới host mới. Ví dụ client private chọn `followRedirects(false)` để buộc call site xem xét 3xx.

Nếu sản phẩm bắt buộc follow redirect, chỉ làm sau khi đánh giá **HTTPS + host + port + path** của URL đích và quy định method/body/header rõ ràng. Đừng tự copy toàn bộ headers của request cũ sang URL khác.

### 14.3. Không truyền token qua URL

~~~text
KHÔNG: https://api.learning.example/v1/private/notes?access_token=...
NÊN:  HTTPS request với Authorization header trong đúng scope
~~~

URL có thể xuất hiện trong browser history, analytics, network proxy, log server và ảnh chụp màn hình. Header Bearer cũng cần bảo vệ, nhưng có thể được tách/redact theo chính sách rõ ràng hơn.

### 14.4. Không cố bỏ TLS verification

Không dùng cấu hình trust-all SSL, tùy biến `HostnameVerifier` trả `true` hoặc bỏ certificate validation để tránh lỗi handshake. Với môi trường staging có chứng chỉ nội bộ, dùng cấu hình trust anchor thích hợp hoặc test infrastructure đã được quản lý; không mang cấu hình bỏ kiểm tra TLS vào release build.

## 15. Các lỗi thường gặp và cách khoanh vùng

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Request private bị 401 dù vừa login | Token chưa cập nhật vào memory holder, refresh chưa xong, gửi nhầm client | Kiểm tra gateway, coordinator, session state và header presence (không log giá trị) |
| API công khai nhận token | Interceptor gắn cho mọi URL hoặc dùng chung client sai phạm vi | Kiểm tra AuthScope, client ownership |
| Token gửi sang CDN | Client private bị tái sử dụng cho tải ảnh/dynamic URL | Tách clients, allowlist chính xác, không mở `@Url` tự do |
| Ba request tạo ba lần refresh | Không có cơ chế single-flight | Dùng Mutex + re-check token sau khi lấy lock |
| Refresh bị lặp mãi | Refresh API cũng đi qua interceptor/Authenticator, không giới hạn retry | Dùng client không auth riêng, giới hạn một chu kỳ |
| Logout rồi request cũ vẫn ghi DB | In-flight response không kiểm tra account/session generation | Hủy calls phù hợp, phân vùng account và guard trước commit |
| WorkManager đồng bộ account A bằng token B | Worker lấy token toàn cục không kiểm tra pending owner | Account-scoped outbox và account guard |
| Request POST bị tạo trùng khi retry | Retry non-idempotent không có idempotency contract | Thiết kế request ID/server idempotency, không tự retry mù |
| Token xuất hiện trong Logcat | Logging interceptor BODY hoặc debug print | Redact header, tắt body logging, kiểm tra crash reports |
| API trả 403 bị xem như 401 | Phân loại lỗi không đúng | Phân biệt authentication và authorization |
| Khi offline, app xóa ghi chú | Ghép kết quả HTTP lỗi với trạng thái dữ liệu rỗng | Room là local source of truth, UI có state Offline |
| Màn Compose request lặp khi recomposition | Gọi network trong thân composable | Đưa request vào ViewModel/repository theo event/lifecycle |
| Đường `privateevil` nhận token | Dùng `startsWith("/v1/private")` thiếu dấu phân cách | Match path segment rõ ràng |
| Test dùng HTTPS giả và tự bỏ kiểm tra cert | Cấu hình test lọt vào production | Tách trust config thử nghiệm và giữ TLS xác minh đúng |

### Trình tự điều tra

1. Chọn một request có thể tái hiện, ghi **HTTP method, host, path, response code**; không chép token.
2. Xác minh **URL mà OkHttp thực sự gửi**, không chỉ base URL dự kiến.
3. Chạy unit test `AuthScope` cho URL hợp lệ và URL giả mạo.
4. Xác minh token holder đã nhận snapshot mới, trạng thái hết hạn và thời điểm refresh; không in giá trị credential.
5. Phân biệt 401, 403, offline, 429 và 5xx trước khi sửa retry.
6. Kiểm tra redirect policy, SDK logging và host bên thứ ba.
7. Với WorkManager, xác định account của từng pending item, thời điểm chạy và phiên hiện hành.
8. Khi test xong, xác minh không tạo những request trùng hoặc ghi đè dữ liệu của người dùng khác.

## 16. Kiểm thử: chứng minh chính sách chứ không chỉ thấy một request thành công

### 16.1. Unit test AuthScope

Một unit test Kotlin/JUnit không cần thiết bị:

~~~kotlin
import okhttp3.HttpUrl.Companion.toHttpUrl
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PrivateApiScopeTest {

    private val scope = PrivateApiScope()

    @Test
    fun allowsOnlyPrivateApiOnExactHttpsHost() {
        assertTrue(
            scope.mayAttachSession(
                "https://api.learning.example/v1/private/notes"
                    .toHttpUrl()
            )
        )

        assertFalse(
            scope.mayAttachSession(
                "https://cdn.learning.example/v1/private/notes"
                    .toHttpUrl()
            )
        )

        assertFalse(
            scope.mayAttachSession(
                "http://api.learning.example/v1/private/notes"
                    .toHttpUrl()
            )
        )

        assertFalse(
            scope.mayAttachSession(
                "https://api.learning.example.evil.test/v1/private/notes"
                    .toHttpUrl()
            )
        )

        assertFalse(
            scope.mayAttachSession(
                "https://api.learning.example/v1/privateevil/notes"
                    .toHttpUrl()
            )
        )

        assertFalse(
            scope.mayAttachSession(
                "https://api.learning.example/v1/public/catalog"
                    .toHttpUrl()
            )
        )

        assertFalse(
            scope.mayAttachSession(
                "https://api.learning.example:8443/v1/private/notes"
                    .toHttpUrl()
            )
        )
    }
}
~~~

Test này chứng minh **policy cho phép/không cho phép gắn token** dựa trên URL. Nó chưa chứng minh interceptor thực sự đặt đúng header hay server chấp nhận token; cần test thêm tầng HTTP.

### 16.2. Integration test header bằng mock server

Dùng **MockWebServer** hoặc một HTTPS test server với chứng chỉ test được cấu hình hợp lệ:

1. Tạo token giả trong `MemoryAccessTokenHolder`, ví dụ `test-token-opaque` (không dùng credential thật).
2. Tạo authenticated OkHttp client với interceptor, policy test áp dụng cho host/cổng test đã được xác định.
3. Gửi request tới endpoint private thuộc allowlist; kiểm tra server nhận **một `Authorization: Bearer ...`**.
4. Gửi request public hoặc tới host không nằm trong allowlist; kiểm tra **không có Authorization**.
5. Kiểm tra client không tự follow redirect chứa `Location` sang host khác.
6. Xóa token ở holder rồi gửi request, xác nhận không còn Authorization.
7. Thử request caller cố đặt Authorization khác; interceptor phải xóa/thay đúng chính sách.

**Lưu ý HTTPS trong test:** MockWebServer thường khởi tạo bằng HTTP; policy production **không được nới lỏng cho HTTP chỉ để test chạy**. Có thể cấu hình MockWebServer với TLS test certificates và trust config chỉ dùng trong test. Không đưa trust-all SSL hoặc `isHttps=false` vào production policy.

### 16.3. Test refresh đồng thời

Thiết kế fake `AuthApi` đếm số lần refresh; fake store trả refresh credential không nhạy cảm; dùng coroutine test dispatcher.

Kịch bản:

~~~text
Given:
  Access token đã hết hạn.
  Ba coroutine cùng gọi ensureAccessToken().
  Fake AuthApi.refresh() trả token mới còn hạn.

When:
  runTest / coroutine scheduler chạy ba coroutine đồng thời.

Then:
  refreshApi.calls == 1
  holder.snapshot() chứa token mới.
  Ba request sau đi qua gateway dùng snapshot mới.
~~~

Để test xác thực, fake refresh cần có một điểm chờ có thể điều khiển (`CompletableDeferred`) để ba coroutine thực sự đến gần đồng thời. Không dùng `Thread.sleep(100)` để “hy vọng” có race.

### 16.4. Test 401 và account switching

| Ca | Điều kiện | Điều mong đợi |
| --- | --- | --- |
| Token còn hạn | Call private API | Không refresh, gắn token đúng scope |
| Token hết hạn | Nhiều call cùng lúc | Một refresh có ý nghĩa, mọi call dùng phiên mới |
| Refresh credential bị thu hồi | Refresh 401 | Dừng, báo yêu cầu đăng nhập; không lặp vô hạn |
| GET private trả 401 sau khi refresh | Server từ chối | Giới hạn retry, không tự lặp đến khi hết pin |
| Private API trả 403 | Không có quyền | Báo thiếu quyền, không xóa dữ liệu local |
| Mất mạng | Room có cache | UI dùng cache, worker chờ mạng |
| Đăng xuất giữa HTTP request | Session cleared | Không ghi response tài khoản cũ vào dữ liệu tài khoản mới |
| Đổi account A → B | Có note A pending | Không gửi note A bằng token B |
| Redirect private tới CDN | Server trả 3xx | Không forward Authorization sang CDN |
| App bị kill rồi Worker chạy | Token snapshot đã mất | Worker giải quyết session từ storage an toàn hoặc dừng yêu cầu đăng nhập |

**Kết quả test phải có bằng chứng:** URL host/path đã kiểm tra, số lần refresh, có/không có header, mã HTTP, trạng thái Room/WorkManager, account ID và lifecycle. **Không log giá trị token.**

## 17. Bài thực hành tổng hợp: thiết kế ranh giới phiên

### Đề bài

Một ứng dụng học tập có:

~~~text
Người dùng hiện tại: account-A
Access token:       đã hết hạn
Refresh credential: hợp lệ trong secure store
API private host:   api.learning.example
Port:               443, HTTPS
Private prefix:     /v1/private/
CDN host:           cdn.learning.example
~~~

Có sáu request **độc lập** được đề xuất:

| Mã | URL | Có được thêm access token không? |
| --- | --- | --- |
| R1 | `https://api.learning.example/v1/private/notes` | ? |
| R2 | `https://api.learning.example/v1/public/catalog` | ? |
| R3 | `https://cdn.learning.example/v1/private/image` | ? |
| R4 | `http://api.learning.example/v1/private/notes` | ? |
| R5 | `https://api.learning.example.evil.test/v1/private/notes` | ? |
| R6 | `https://api.learning.example/v1/privateevil/notes` | ? |

Sau đó diễn ra **một tình huống nối tiếp**:

1. Ba tác vụ tải note/private progress cùng chạy khi token vừa hết hạn.
2. SessionCoordinator có một Mutex và fake refresh API trả token mới.
3. Người dùng sửa note `note-42` khi offline, Room commit local thành công; WorkManager chờ mạng.
4. Người dùng **đăng xuất account-A** và **đăng nhập account-B** trước khi worker chạy.
5. Worker chuẩn bị đồng bộ `note-42` vốn thuộc account-A.
6. Server API account-B có thể trả 403 nếu cố gửi note này.
7. Một endpoint private khác có thể trả 302 tới `https://external.example/somewhere`.

**Yêu cầu:**

1. Điền cột cuối bảng R1–R6 và giải thích theo scheme/host/port/path.
2. Vẽ đường gọi từ `NotesViewModel` đến header Authorization.
3. Trong ba tác vụ đồng thời, token nên được refresh mấy lần nếu tất cả dùng cùng SessionCoordinator và fake phản hồi còn hạn?
4. Interceptor có được tự làm I/O `runBlocking` để lấy refresh token không? Vì sao?
5. Worker có được gửi note thuộc account-A bằng token của account-B không?
6. Khi Room đã lưu local nhưng chưa được server ACK, UI được phép hiện trạng thái nào?
7. Trả lời xem 401, 403 và IOException có cùng ý nghĩa không.
8. Với redirect tới `external.example`, header Authorization được xử lý thế nào?
9. Nêu hai biện pháp chống lộ token qua log hoặc URL.
10. Đề xuất ít nhất bốn ca test, trong đó bắt buộc có **host giả mạo**, **refresh đồng thời**, **logout/account switch** và **redirect**.

**Đầu ra mong đợi:** một sơ đồ gồm **SessionCoordinator**, **AuthScope**, **SessionHeaderInterceptor**, private gateway, Retrofit và server; bảng allowlist; một bảng test ngắn.

### Tự đối chiếu

**1. Kết quả R1–R6**

| Request | Có được gắn Bearer token? | Lý do |
| --- | --- | --- |
| **R1** | **Có, sau khi đảm bảo token hợp lệ** | Đúng HTTPS, host chính xác, port 443, `/v1/private/notes` |
| **R2** | **Không** | Public path |
| **R3** | **Không** | Host CDN khác |
| **R4** | **Không** | HTTP không an toàn |
| **R5** | **Không** | Host giả mạo dù chứa chuỗi trông giống host thật |
| **R6** | **Không** | Path `privateevil` không phải segment `private` |

**2. Đường request**

~~~mermaid
flowchart LR
    A["NotesViewModel"] --> B["NotesRepository"]
    B --> C["PrivateNotesGateway"]
    C --> D["SessionCoordinator<br/>Mutex refresh nếu cần"]
    D --> E["Token holder"]
    C --> F["Retrofit PrivateNotesApi"]
    F --> G["SessionHeaderInterceptor"]
    E --> G
    G --> H{"AuthScope hợp lệ?"}
    H -->|"Có"| I["Bearer token → API private HTTPS"]
    H -->|"Không"| J["Không gắn Bearer"]
~~~

**3. Refresh:** nếu coordinator kiểm tra lại snapshot sau khi lấy Mutex và refresh trả token còn hạn, ba coroutine nên tạo **một lần refresh thực sự**, không phải ba lần.

**4. I/O:** interceptor nên đọc snapshot đồng bộ nhanh; refresh dùng suspend coordinator và client `AuthApi` riêng. `runBlocking` trong interceptor có thể giữ network thread hoặc gây vòng phụ thuộc/deadlock.

**5. Account isolation:** worker **không được** gửi note A bằng phiên B. Phải giữ account owner cho outbox/Room, so với active session tại lúc chạy và kiểm tra lại trước ACK.

**6. Offline state:** **“Đã lưu trên thiết bị – chờ đồng bộ”**, không được báo **“Đã đồng bộ”** trước khi server xác nhận.

**7. Phân biệt lỗi:** 401 thường liên quan xác thực; 403 là thiếu quyền; IOException có thể là lỗi kết nối. Không xóa ghi chú Room vì một request offline thất bại.

**8. Redirect:** từ chối hoặc xử lý có chính sách. Không tự forward Authorization tới `external.example`.

**9. Chống lộ:** không đặt token trong query URL, tắt body logging, redact Authorization và không đưa token vào WorkManager input hay exception message.

**10. Test:** host giả mạo không nhận header; ba refresh concurrent chỉ một lần; account switch không gửi note A bằng token B; redirect không chuyển token; 401 giới hạn retry; public/CDN request không có Authorization; offline Room vẫn giữ note.

## 18. Tổng kết và nguồn tham khảo

**Công thức ghi nhớ:**

~~~text
Request mang phiên đăng nhập:
  UI event
    -> ViewModel
    -> Repository / private gateway
    -> SessionCoordinator (suspend, refresh nếu cần)
    -> Retrofit
    -> OkHttp interceptor
         |-- kiểm tra HTTPS
         |-- host khớp chính xác
         |-- port và path được allowlist
         '-- chỉ khi đúng: Authorization = Bearer access token
    -> HTTPS API server

Các request công khai, CDN, login/refresh:
    -> client phù hợp, KHÔNG có Bearer token private.

Nếu offline:
    -> Room ghi local
    -> WorkManager xử lý khi có mạng và session đúng account.
~~~

**Sáu nguyên tắc quan trọng:**

1. **Phạm vi trước token:** kiểm tra URL và quyền endpoint rồi mới gắn thông tin phiên.
2. **Một nơi sở hữu header:** tránh nhiều interceptor/call site đặt `Authorization` không nhất quán.
3. **Một nơi điều phối refresh:** SessionCoordinator với cơ chế chống refresh trùng, giới hạn retry và cancellation đúng.
4. **Tách UI khỏi credential:** Compose chỉ biểu diễn trạng thái; secret ở data/session layer.
5. **Không để offline làm mất dữ liệu:** Room là nguồn lưu cục bộ; Worker dùng phiên hiện hành **đúng account** tại thời điểm gửi.
6. **Kiểm thử cả ca bị từ chối:** giả mạo host, HTTP, đường public, redirect và chuyển tài khoản quan trọng không kém request thành công.

Tài liệu chính thức và nguồn tra cứu hữu ích:

1. [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture) — phân tách UI, data layer, repository và luồng dữ liệu.
2. [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer) — hợp đồng repository và nguồn dữ liệu.
3. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room, queue và chiến lược đồng bộ.
4. [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-best-practices) — giao tiếp an toàn và nguyên tắc bảo vệ dữ liệu.
5. [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore) — quản lý khóa cho dữ liệu nhạy cảm.
6. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent) — tác vụ nền bền vững.
7. [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state) — state trong Compose.
8. [Android Developers — Kotlin coroutines](https://developer.android.com/kotlin/coroutines) — cancellation và giao tiếp bất đồng bộ.
9. [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/) — application/network interceptors và header request.
10. [OkHttp — HTTPS](https://square.github.io/okhttp/features/https/) — cơ chế TLS của client.
11. [Retrofit documentation](https://square.github.io/retrofit/) — khai báo HTTP API và suspend calls.
12. [OWASP MASVS](https://mas.owasp.org/MASVS/) — kiểm thử an toàn ứng dụng di động.

*Ghi chú tích hợp:* Bài cung cấp các mẫu kiến trúc và đoạn code riêng lẻ, không phải dự án build-ready hoàn chỉnh. API refresh, định dạng token, nơi lưu secret, policy redirect, OAuth/OIDC, account switching, retry, TLS certificate và WorkManager cần tuân theo backend và dependency thực tế. Hãy chạy unit/integration/device tests khi tích hợp, không suy ra bảo mật chỉ từ một hàm interceptor. **Vòng Content QA chuyên môn STEP 6 chưa chạy** trong bước tạo Markdown này.
