# Sử dụng công cụ HTTP phù hợp Android và URLSession trên iOS

Ứng dụng di động thường lấy danh sách từ API, gửi biểu mẫu, tải ảnh và đồng bộ dữ liệu khi có kết nối. Cùng một yêu cầu **“lấy phiếu F-204”** có thể thành công, trả `404`, bị từ chối `401`, nhận JSON không hợp lệ, mất mạng khi đang tải hoặc hoàn tất sau khi người dùng đã đổi tài khoản. **Chọn HTTP client đúng là bước đầu; thiết kế hợp đồng request, xử lý lỗi, bảo mật và lifecycle mới quyết định trải nghiệm đáng tin cậy.**

Trên **Android**, một ứng dụng Kotlin native có thể chọn **OkHttp** làm lớp HTTP thấp, **Retrofit** cho API interface khai báo, hoặc **Ktor Client** khi muốn một mô hình Kotlin Multiplatform; nền tảng Android cũng cung cấp các HTTP API cấp thấp. Trên **iOS**, **`URLSession`** là API Foundation chính để thực hiện các HTTP request, truyền dữ liệu, tải tệp và tích hợp chính sách kết nối của hệ điều hành.

Bài **“Sử dụng công cụ HTTP phù hợp Android và URLSession trên iOS”** thuộc chương **API và kết nối mạng**, phạm vi dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành Android/iOS với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời cân nhắc giải pháp đa nền tảng khi phù hợp.

> **Nguyên tắc:** UI gửi ý định, repository sử dụng HTTP client, domain hiểu kết quả nghiệp vụ. **HTTP 200 không tự đồng nghĩa dữ liệu đúng; request đã gửi không tự đồng nghĩa server đã xử lý; timeout không chứng minh thao tác chưa xảy ra.**

Mọi tên miền `api.example.invalid`, tài khoản `test-A`, mã phiếu `F-204` và dữ liệu trong bài là **ví dụ giả**. Các mã mẫu minh họa contract cần tích hợp dependencies/imports và cấu hình môi trường của dự án; không nên trỏ vào production hay dùng credential thật.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích đường đi **UI → ViewModel/Screen owner → use case → repository → HTTP client → HTTPS API** và vì sao không gọi mạng trực tiếp trong render.
2. Lựa chọn có lý do giữa Android `HttpsURLConnection`/OkHttp/Retrofit/Ktor và `URLSession` trên iOS, dựa trên API type safety, KMP, streaming, testability và vận hành.
3. Phân biệt **method, URL, query, headers, body, status, Content-Type, cache, timeout** và thông điệp lỗi ở tầng HTTP.
4. Triển khai Retrofit + OkHttp bằng Kotlin coroutines, kiểm tra response code, decode DTO và map sang lỗi ứng dụng.
5. Triển khai `URLSession.data(for:)`/`URLRequest` và `JSONDecoder` bằng Swift `async/await`, xử lý `HTTPURLResponse`, response rỗng và lỗi tải.
6. Thiết kế timeout, retry/backoff, rate limit, idempotency, auth header và token refresh không tạo request trùng hoặc leak dữ liệu.
7. Hiểu giới hạn lifecycle: cancel request chỉ phục vụ màn hình, còn lưu offline/background upload cần owner và hàng đợi bền vững.
8. Kiểm thử response success/error/malformed JSON/timeout/offline/cancellation bằng fake HTTP server hoặc `URLProtocol` test double.
9. Áp dụng HTTPS/TLS, Android Network Security Configuration, iOS App Transport Security (ATS), caching và log an toàn theo môi trường.
10. Xây ma trận test và checklist trước phát hành ứng dụng có API/network.

## 2. Một HTTP request di động đi qua những lớp nào?

~~~mermaid
flowchart TD
    UI["Compose / SwiftUI: user event"] --> OWNER["Screen owner: loading & UI state"]
    OWNER --> DOMAIN["Use case: policy/validation"]
    DOMAIN --> REPO["Repository"]
    REPO --> CLIENT["Android OkHttp/Retrofit/Ktor | iOS URLSession"]
    CLIENT --> TRANSPORT["HTTPS: DNS, TCP/QUIC, TLS, network"]
    TRANSPORT --> SERVER["API backend: auth, validation, persistence"]
    SERVER --> RESP["HTTP response: status, headers, body"]
    RESP --> CLIENT
    CLIENT --> REPO
    REPO --> DOMAIN
    DOMAIN --> OWNER
    OWNER --> UI
    REPO --> LOCAL["Local cache / outbox / database"]
~~~

Mỗi lớp có một trách nhiệm:

| Lớp | Nên biết | Không nên gánh |
| --- | --- | --- |
| Content/UI | `Loading/Ready/Error`, nút Retry và thông báo | Base URL, bearer token, cách parse JSON |
| Screen owner | Route ID, user events, lifecycle, chống kết quả cũ | Chính sách backend, TLS delegate |
| Use case | Quy tắc lưu, phân quyền theo session, idempotency | Chi tiết API annotations và UI composable |
| Repository | Đọc/ghi network và local, map DTO/domain, cache | Hiển thị dialog trực tiếp |
| HTTP client | HTTP transport, headers, body, timeout, TLS, pooling | Quyết định phiếu nào hợp lệ về nghiệp vụ |
| Backend | Xác thực, cấp quyền, concurrency, lưu bản ghi | Tin rằng nút client đã bị disable là bảo mật |

**Không đặt lệnh mạng trong Compose body hoặc SwiftUI `body`.** Render có thể xảy ra nhiều lần và khiến request lặp ngoài ý muốn. Request đọc chỉ phục vụ màn hình nên được owner khởi tạo theo lifecycle; lệnh upload đã cam kết cần cơ chế bền vững.

### 2.1. Hợp đồng API mẫu

Giả định server có các endpoint:

~~~http
GET /v1/drafts/F-204 HTTP/1.1
Host: api.example.invalid
Accept: application/json
Authorization: Bearer <redacted>
~~~

Thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "rev-4"

{"id":"F-204","note":"Kiểm tra kho","revision":4,"syncStatus":"SYNCED"}
~~~

Một yêu cầu cập nhật:

~~~http
PUT /v1/drafts/F-204 HTTP/1.1
Host: api.example.invalid
Content-Type: application/json
Authorization: Bearer <redacted>
If-Match: "rev-4"
Idempotency-Key: <operation-id>

{"note":"Đã kiểm tra thiết bị"}
~~~

`Idempotency-Key` và việc chấp nhận `If-Match` ở đây là **contract giả định do backend hỗ trợ**, không phải mọi API mặc định hiểu các header này. Khi server không hỗ trợ idempotency/conditional updates, client không thể tự tạo ra bảo đảm chính xác tương đương.

## 3. Các thành phần HTTP phải hiểu trước khi chọn thư viện

| Thành phần | Ý nghĩa | Sai lầm thường gặp |
| --- | --- | --- |
| **Scheme/host/port** | `https://api.example.invalid`, host phải nằm trong allowlist | Tạo URL từ chuỗi không tin cậy, cho phép redirect sang host độc |
| **Path** | `/v1/drafts/F-204`; ID cần encode theo segment | Ghép ID chứa `/`, `?` mà không encode |
| **Query** | `?page=2&limit=20`; lọc/phân trang | Đặt raw user input không encode |
| **Method** | GET, POST, PUT, PATCH, DELETE... | Gửi POST không-idempotent rồi retry vô hạn |
| **Header** | Accept, Content-Type, Authorization, ETag | Đưa token vào URL/log |
| **Body** | JSON, form, multipart, binary | Đọc file lớn hết vào memory vô hạn |
| **Status code** | Kết quả ở tầng HTTP | Coi mọi `200–299` là dữ liệu tự động parse đúng |
| **Response headers** | Cache-Control, Retry-After, Content-Type | Bỏ qua retry hint, đọc nhầm Content-Type |
| **Timeout** | Giới hạn thời gian/đợi kết nối | Coi timeout là bằng chứng server chưa xử lý |
| **Cancellation** | Hủy công việc client không còn ý nghĩa | Coi cancel là rollback giao dịch server |

### 3.1. Method và idempotency

- `GET`: lấy dữ liệu; nên an toàn về mặt ngữ nghĩa, không tạo một nghiệp vụ phá hủy.
- `POST`: thường tạo một resource/operation; **không mặc định idempotent**.
- `PUT`: cập nhật/thay thế một resource theo contract, có ngữ nghĩa idempotent khi áp dụng lặp cùng request; chú ý revision và side effects backend.
- `PATCH`: cập nhật một phần, **không tự idempotent** nếu operation kiểu “tăng số lần”.
- `DELETE`: ngữ nghĩa idempotent về trạng thái resource khi thực hiện lặp, nhưng mỗi API có thể trả status khác; vẫn cần authorization và UI xác nhận.

**Idempotent theo HTTP không đồng nghĩa mọi hệ quả phụ đều xảy ra đúng một lần.** Ví dụ backend gửi email ở mỗi request cập nhật có thể phá bảo đảm nghiệp vụ nếu không kiểm soát operation ID.

### 3.2. Các mã status thường gặp

| Status | Nhóm | Cách client cân nhắc |
| --- | --- | --- |
| `200 OK` | Thành công có thể có body | Kiểm tra Content-Type, decode và domain validation |
| `201 Created` | Đã tạo | Đọc Location/body nếu contract quy định |
| `202 Accepted` | Được nhận, có thể chưa hoàn tất | Theo dõi status operation, không báo hoàn tất ngay |
| `204 No Content` | Thành công, body rỗng | Không cố JSON decode một object |
| `304 Not Modified` | Có điều kiện với cache | Dùng dữ liệu cache hợp lệ theo HTTP cache/contract |
| `400/422` | Request/validation | Chỉ hiển thị thông tin đã được sanitize |
| `401 Unauthorized` | Thiếu/hết hạn auth | Flow refresh hoặc yêu cầu đăng nhập, không loop vô hạn |
| `403 Forbidden` | Không có quyền | Không thử refresh token mãi mãi |
| `404 Not Found` | Không thấy resource | Xem cả permission policy tránh leak resource existence |
| `409 Conflict` | Xung đột nghiệp vụ | Resolve/merge theo revision |
| `412 Precondition Failed` | `If-Match` không khớp | Tải bản mới, giải quyết xung đột |
| `429 Too Many Requests` | Rate limiting | Tôn trọng Retry-After và chính sách server |
| `500/502/503/504` | Server/gateway lỗi | Retry chọn lọc, có backoff/jitter |

**Lỗi HTTP là response hợp lệ của transport**; nó khác timeout, DNS failure hoặc TLS failure. Android Retrofit khi trả `Response<T>` có thể cho inspect `code()`/`isSuccessful`; Swift `URLSession.data(for:)` thường trả về `Data/URLResponse` kể cả khi HTTP status là 4xx/5xx — **phải tự kiểm tra**.

## 4. Chọn công cụ HTTP phù hợp trên Android

| Lựa chọn | Phù hợp | Ưu điểm | Điểm cần chú ý |
| --- | --- | --- | --- |
| **`HttpsURLConnection`** | Ứng dụng nhỏ/legacy, không cần nhiều tiện ích | API HTTPS cấp nền tảng, không buộc phụ thuộc ngoài | Tự xử lý JSON/stream/resource/error mapping |
| **`OkHttp`** | Cần HTTP transport mạnh, custom request, interceptors, pooling, WebSocket | Kiểm soát request/response, timeout, TLS, cache | Phải tự parse DTO và quản lý lifecycle/cancel khi dùng raw calls |
| **`Retrofit` + OkHttp** | REST/JSON APIs có nhiều endpoints và Kotlin coroutines | Interface typed, converters, `suspend`, test qua injected client | Dependency/converter versions; phải xử lý `Response` và schema errors đúng |
| **`Ktor Client`** | Kotlin-first/Kotlin Multiplatform, chung repository giữa Android/iOS | Có engines cho mỗi platform, plugins serialization/auth/logging | Chọn đúng engine/platform, version và ownership |
| **Cronet** | Trường hợp cần network stack riêng, protocol/performance đặc thù | Có API transport dựa Chromium | Phức tạp hơn; đánh giá hỗ trợ, kích thước app, test/compatibility |

**Lựa chọn thường hợp lý cho Android REST/JSON native:** Retrofit trên OkHttp, bởi service interface rõ, dễ inject và unit/integration test. Không có nghĩa mọi dự án cần Retrofit: một SDK có HTTP client riêng hoặc app Kotlin Multiplatform có thể chọn khác khi có bằng chứng.

### 4.1. Những tiêu chí ra quyết định

1. **Định dạng API:** JSON REST, protobuf, GraphQL, binary download, streaming?
2. **Mức độ trừu tượng:** cần một request đơn giản hay hàng chục endpoint với converters?
3. **Đa nền tảng:** Kotlin Multiplatform dùng Ktor hoặc platform adapters; nếu native riêng, Retrofit và URLSession có thể phù hợp hơn.
4. **Bảo mật:** TLS verification, header auth, cookie/session policy, redirect handling.
5. **Mạng di động:** retry, timeout, caching, metered/low-data mode, large uploads.
6. **Observability:** tracing, redacted logs, request ID, test doubles.
7. **Vòng đời và hủy:** API cho cancellation, coroutine integration, background transfers.
8. **Khả năng bảo trì:** license, compatibility, release cadence, transitive dependencies và tooling.

**Không chọn chỉ vì một framework “nhanh nhất” trong một benchmark không có cùng workload**. Đo latency/bytes/pin/battery theo API và devices thực tế.

## 5. Android: quyền mạng, HTTPS và cấu hình cơ sở

### 5.1. AndroidManifest.xml

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />

    <application android:usesCleartextTraffic="false">
        <!-- Activities / services cấu hình tại đây. -->
    </application>
</manifest>
~~~

`INTERNET` cho phép mở network sockets; `ACCESS_NETWORK_STATE` hữu ích khi cần quan sát thông tin kết nối. Cả hai là **normal permissions** trong các phiên bản Android áp dụng, không yêu cầu popup runtime như camera/location. Nếu app chỉ gọi HTTPS mà không cần quan sát network, `ACCESS_NETWORK_STATE` có thể không bắt buộc.

**Ứng dụng không cần xin quyền camera chỉ để GET API**, và `INTERNET` không đồng nghĩa user đã cấp quyền chia sẻ vị trí/hình ảnh. Quyền local network có thể có quy định riêng trên các Android/target SDK mới; app dùng LAN/IoT nên kiểm tra tài liệu Android theo mức SDK mục tiêu, không suy từ `INTERNET` rằng mọi kết nối LAN đều được cho phép vĩnh viễn.

### 5.2. HTTPS và network security configuration

Tối thiểu dùng HTTPS trong môi trường production và chứng chỉ server hợp lệ. Nếu cần test CA cho build debug, cấu hình Network Security Configuration theo tài liệu nền tảng, **không tắt TLS verification toàn cục** và không bật cleartext cho toàn bộ bản phát hành.

Ví dụ một rule giữ cleartext bị tắt:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false" />
</network-security-config>
~~~

File XML ở trên chỉ là **mẫu nội dung cấu hình**; nếu thực sự dùng `android:networkSecurityConfig="@xml/network_security_config"` thì phải tạo resource XML tương ứng trong dự án ở một bước triển khai riêng. Trong bài này **không tạo tệp cấu hình**.

### 5.3. Không đặt base URL bí mật trong APK

Base URL environment thường là cấu hình không nhạy cảm. Nhưng API keys/credentials thật **không trở nên bí mật chỉ vì đặt trong BuildConfig, local.properties rồi build vào APK**. Client app là môi trường có thể bị phân tích; dùng auth phù hợp, token ngắn hạn và backend bảo vệ dữ liệu.

## 6. Android OkHttp: một request thuần

OkHttp cung cấp `OkHttpClient`, `Request`, `Call` và `Response`; client nên **được tái sử dụng** để tận dụng connection pool thay vì khởi tạo mới mỗi lần render.

~~~kotlin
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.IOException

class RawDraftHttpClient(
    private val client: OkHttpClient,
    private val baseUrl: String
) {
    fun fetchDraftJson(id: String): String {
        val url = baseUrl.trimEnd('/') +
            "/v1/drafts/" +
            java.net.URLEncoder
                .encode(id, Charsets.UTF_8.name())

        val request = Request.Builder()
            .url(url)
            .header("Accept", "application/json")
            .get()
            .build()

        client.newCall(request).execute().use { response ->
            if (!response.isSuccessful) {
                throw IOException(
                    "HTTP request failed: " + response.code
                )
            }
            return response.body?.string()
                ?: throw IOException("Missing response body")
        }
    }
}
~~~

**Điều kiện quan trọng:** đoạn `execute()` ở trên là **blocking IO**, **không được gọi trên Main/UI thread**. Nếu dùng trong coroutine có thể chạy dưới `withContext(Dispatchers.IO)`, nhưng **chuyển thread đơn thuần chưa bảo đảm cancel coroutine sẽ hủy socket đang chờ**. Với use case cần cancellation, dùng asynchronous `Call.enqueue`/cancellable adapter, hoặc Retrofit `suspend` mà đã tích hợp tốt với coroutine cancellation.

`Response.use` giúp đóng response body/connection resources sau khi đọc. `body.string()` đọc toàn bộ body vào memory; phù hợp JSON nhỏ, **không dùng cho file vài GB**. URL encoding bằng `URLEncoder` ở đây chỉ để minh họa ý định encode dữ liệu nhỏ; production cần dùng builder/URL path segment API được thư viện hỗ trợ (ví dụ `HttpUrl.Builder.addPathSegment`) thay vì tự ghép URL, vì form encoding và path encoding không hoàn toàn giống nhau.

### 6.1. Cấu hình timeout và tái sử dụng client

~~~kotlin
import okhttp3.OkHttpClient
import java.util.concurrent.TimeUnit

val okHttpClient = OkHttpClient.Builder()
    .connectTimeout(10, TimeUnit.SECONDS)
    .readTimeout(20, TimeUnit.SECONDS)
    .writeTimeout(20, TimeUnit.SECONDS)
    .callTimeout(30, TimeUnit.SECONDS)
    .build()
~~~

Đây là **giá trị minh họa**, không phải chuẩn áp dụng cho mọi mạng và mọi endpoint. Upload ảnh lớn, long polling hoặc download file cần chính sách khác; timeout quá ngắn trên mạng di động yếu sẽ tạo lỗi giả, quá dài ảnh hưởng UX. Test giới hạn với network chậm và server trì hoãn phản hồi.

### 6.2. Interceptor không phải use case

OkHttp interceptor thường thích hợp cho:

- Gắn header chung/tracing ID.
- Gắn auth khi có session hợp lệ qua dependency rõ ràng.
- Kiểm tra/mapping transport diagnostics mức thấp.
- Logging đã redacted, chỉ trong cấu hình được phép.
- Một số cache/conditional header có contract.

Không nên đặt quy tắc như **“nếu note dài quá N ký tự thì từ chối lưu”** trong HTTP interceptor. Đó là validation/domain logic, và server cũng phải xác minh lại.

## 7. Android Retrofit + OkHttp: REST interface có kiểu

### 7.1. Contract DTO và service

Ví dụ API giả với JSON như:

~~~json
{"id":"F-204","note":"Kiểm tra kho","revision":4,"syncStatus":"PENDING"}
~~~

Với Retrofit và converter Gson (ví dụ cấu hình cụ thể):

~~~kotlin
import retrofit2.Response
import retrofit2.http.GET
import retrofit2.http.Path
import retrofit2.http.PUT
import retrofit2.http.Body

data class DraftDto(
    val id: String,
    val note: String,
    val revision: Long,
    val syncStatus: String
)

data class UpdateDraftBody(
    val note: String,
    val expectedRevision: Long
)

interface DraftApi {
    @GET("v1/drafts/{id}")
    suspend fun getDraft(
        @Path("id") draftId: String
    ): Response<DraftDto>

    @PUT("v1/drafts/{id}")
    suspend fun updateDraft(
        @Path("id") draftId: String,
        @Body body: UpdateDraftBody
    ): Response<DraftDto>
}
~~~

DTO không phải trực tiếp là domain model hoặc Room entity. Chỉ đưa các field server gửi/nhận theo hợp đồng; `nullability`, giá trị enum và schema evolution phải được định nghĩa rõ. Nếu server có `snake_case` hoặc giá trị nullable, cấu hình converter/annotations nhất quán; không giả định tên property Kotlin luôn map đúng.

### 7.2. Xây HTTP client và Retrofit một lần

~~~kotlin
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

fun createDraftApi(): DraftApi {
    val httpClient = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .callTimeout(30, TimeUnit.SECONDS)
        .build()

    val retrofit = Retrofit.Builder()
        .baseUrl("https://api.example.invalid/")
        .client(httpClient)
        .addConverterFactory(GsonConverterFactory.create())
        .build()

    return retrofit.create(DraftApi::class.java)
}
~~~

`createDraftApi()` là composition-root sample; **không gọi hàm này mỗi lần Composable render**. Trong app thật, inject một service HTTP client có lifecycle/connection pool và env configuration rõ, ví dụ qua DI graph. Các dependencies `com.squareup.retrofit2:retrofit`, `converter-gson`, `com.squareup.okhttp3:okhttp` phải được quản lý qua version catalog và version tương thích — không cố định phiên bản ngẫu nhiên trong tài liệu học.

### 7.3. Retrofit suspend và thread

`suspend` API của Retrofit được thiết kế để tích hợp Kotlin coroutines, vì vậy ViewModel/use case có thể gọi mà không tự blocking Main thread như một `Call.execute()` thuần. Tuy nhiên **coroutine cancellation** vẫn cần được tôn trọng từ UI owner tới network layer; không nuốt `CancellationException` rồi biến thành “Lỗi kết nối”.

## 8. Android repository: response mapping và error taxonomy

Một repository cần phân biệt ít nhất:

~~~kotlin
sealed interface DraftFetchResult {
    data class Success(val draft: Draft) : DraftFetchResult
    data object AuthenticationRequired : DraftFetchResult
    data object Forbidden : DraftFetchResult
    data object NotFound : DraftFetchResult
    data object RateLimited : DraftFetchResult
    data class NetworkFailure(val message: String) : DraftFetchResult
    data class ServerFailure(val status: Int) : DraftFetchResult
    data object InvalidResponse : DraftFetchResult
}

data class Draft(
    val id: String,
    val note: String,
    val revision: Long
)
~~~

Ví dụ chuyển `Response<DraftDto>` sang kết quả domain/presentation:

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.CancellationException

class RemoteDraftRepository(
    private val api: DraftApi
) {
    suspend fun load(id: String): DraftFetchResult {
        return try {
            val response = api.getDraft(id)

            when {
                response.isSuccessful -> {
                    val dto = response.body()
                        ?: return DraftFetchResult.InvalidResponse

                    if (dto.id != id || dto.revision < 0) {
                        return DraftFetchResult.InvalidResponse
                    }

                    DraftFetchResult.Success(
                        Draft(
                            id = dto.id,
                            note = dto.note,
                            revision = dto.revision
                        )
                    )
                }
                response.code() == 401 ->
                    DraftFetchResult.AuthenticationRequired
                response.code() == 403 ->
                    DraftFetchResult.Forbidden
                response.code() == 404 ->
                    DraftFetchResult.NotFound
                response.code() == 429 ->
                    DraftFetchResult.RateLimited
                response.code() in 500..599 ->
                    DraftFetchResult.ServerFailure(response.code())
                else ->
                    DraftFetchResult.InvalidResponse
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (e: IOException) {
            DraftFetchResult.NetworkFailure("Kết nối thất bại")
        } catch (e: com.google.gson.JsonParseException) {
            DraftFetchResult.InvalidResponse
        }
    }
}
~~~

Đây là sườn cho **một endpoint JSON nhỏ**. Tùy converter, JSON lỗi có thể ném các exception khác (ví dụ `SerializationException`, `MalformedJsonException`) và schema mismatch cần được bắt tại boundary có kiểm soát. Không bắt mọi `Exception` rồi tự động coi là “mất mạng”; cách đó che programming errors và exception từ coroutine cancellation.

**Chú ý:** `Response.isSuccessful` là `2xx`, nhưng `204` cũng successful; với endpoint GET bắt buộc body, return `InvalidResponse` nếu body null là hợp lý. Với endpoint DELETE trả `204`, lại **phải coi body rỗng là đúng**. Mỗi endpoint phải có response contract riêng, không dùng một mapper cứng cho tất cả.

### 8.1. Error response body có thể chứa dữ liệu nhạy cảm

Không log toàn bộ `response.errorBody()?.string()` lên console/analytics rồi hiển thị thẳng cho người dùng. Error payload nên có schema an toàn (mã lỗi ổn định, message đã được chuẩn hóa), giới hạn kích thước và parse tại boundary. Backend có thể trả HTML từ proxy, JSON khác schema hoặc dữ liệu có PII; cần fallback chung.

### 8.2. Về kiểu trả của Retrofit

Nếu service khai báo `suspend fun getDraft(): DraftDto` thay vì `Response<DraftDto>`, các lỗi HTTP không-2xx thường đi theo exception path (`HttpException`); khi trả `Response<DraftDto>`, code thường phải **tự kiểm tra status**. Chọn một mô hình nhất quán và test đầy đủ, tránh trộn mapping lỗi giữa các endpoint.

## 9. Android auth header, interceptor và refresh token

Một request có thể cần bearer access token. **Không gắn token trực tiếp ở Content/UI** hoặc lưu trong URL. Tầng HTTP chỉ nhận token qua một abstraction có ownership rõ, ví dụ session repository.

~~~kotlin
import okhttp3.Interceptor
import okhttp3.Response

interface AccessTokenProvider {
    // Chỉ trả token sẵn có, không gọi mạng đồng bộ ở đây.
    fun currentAccessToken(): String?
}

class BearerTokenInterceptor(
    private val tokens: AccessTokenProvider
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()
        val token = tokens.currentAccessToken()

        val request = original.newBuilder().apply {
            if (!token.isNullOrBlank()) {
                header("Authorization", "Bearer $token")
            }
        }.build()

        return chain.proceed(request)
    }
}
~~~

Mẫu chỉ **gắn token đang có**, chưa làm refresh. Khi sử dụng thật cần:

- Chỉ gửi token đến **API host nằm trong allowlist**; không dùng chung interceptor Authorization trên client gọi URL tùy ý.
- Không log token hoặc đưa vào analytics/crash report/route/`BuildConfig`.
- Giải quyết race nếu token bị refresh/logout khi nhiều request đang chạy.
- Lưu credential lâu dài qua giải pháp bảo vệ phù hợp; HTTP interceptor không phải credential store.
- Nếu API dùng cookies, cấu hình `CookieJar`/account partition và dọn dữ liệu khi logout.

### 9.1. Refresh token: tránh vòng lặp 401

Có thể dùng session coordinator chủ động refresh hoặc OkHttp `Authenticator` cho challenge `401`. Một flow an toàn cần:

1. Phân biệt token hết hạn với quyền user đã bị thu hồi.
2. Chỉ thực hiện **một refresh cho một session tại một thời điểm** (single-flight) khi nhiều request nhận 401.
3. Gắn token mới theo nguyên tắc atomic và kiểm tra session generation.
4. Giới hạn retry, ngừng khi refresh không thành công.
5. Không refresh mãi với `403` hoặc khi người dùng đã logout.
6. Không thử lại POST phá hủy nếu backend không có idempotency contract.
7. Bảo vệ refresh token trong credential store, không cho vào log.

**Không vội `runBlocking` quanh network refresh tự dùng cùng dispatcher/connection resources của OkHttp**: có nguy cơ deadlock hoặc nghẽn. Nếu dùng `Authenticator`, thiết kế refresh client riêng và concurrency rõ; nếu dùng logic ở repository, giới hạn retry và tôn trọng cancellation. Một interceptor thêm header **không tự giải quyết** vấn đề refresh.

## 10. Timeout, retry và idempotency trên mạng di động

Mạng di động thay đổi: Wi-Fi → 4G/5G, radio sleep, captive portal, DNS lỗi, proxy doanh nghiệp hoặc server tạm quá tải. Các lỗi khác nhau không thể sửa chỉ bằng tăng timeout vô hạn.

### 10.1. Phân biệt timeout

| Loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Connect timeout** | Đợi thiết lập kết nối | Không liên lạc được với server |
| **Read timeout** | Đợi dữ liệu trong khoảng đọc tương ứng | Server hoặc stream dừng |
| **Write timeout** | Đợi gửi body/upload | Mạng upload chậm |
| **Call/overall timeout** | Giới hạn tổng thời gian một HTTP call | Tránh spinner vô hạn |
| **Application deadline** | Thời hạn sản phẩm/user chấp nhận | Search gợi ý ngắn, upload dài hơn |

Timeout **không chứng minh server chưa xử lý**. Với `POST create`, server có thể đã commit nhưng response bị mất; retry bằng một POST mới có thể tạo bản ghi trùng.

### 10.2. Chính sách retry theo request

| Request | Retry? | Điều kiện |
| --- | --- | --- |
| GET | Thường có thể | Lỗi transient, một số 5xx/429, backoff |
| PUT có revision/idempotency contract | Có thể | Backend xác nhận điều kiện và revision |
| DELETE | Thận trọng | User confirmation, backend status và operation policy |
| POST tạo phiếu/thanh toán | **Không tự động khi thiếu idempotency** | Operation ID và tra cứu kết quả khi timeout |
| Upload ảnh lớn | Có thể cần resume/chunking | Không gửi lại file lớn vô hạn |
| 401 | Refresh giới hạn | Không loop vô hạn |
| 403/422 | Không retry như lỗi mạng | Quyền hoặc validation |
| 429/503 | Có thể tôn trọng `Retry-After` | Retry budget, deadline và jitter |

### 10.3. Exponential backoff + jitter

~~~kotlin
import kotlin.math.min
import kotlin.random.Random

fun retryDelayMillis(
    attempt: Int,
    random: Random = Random.Default
): Long {
    require(attempt >= 0)

    val capped = attempt.coerceAtMost(6)
    val ceiling = min(
        30_000L,
        500L * (1L shl capped)
    )

    return random.nextLong(
        from = ceiling / 2,
        until = ceiling + 1
    )
}
~~~

Đây là policy tính độ trễ minh họa, tối đa 30 giây và có jitter. Production cần tôn trọng `Retry-After` nếu hợp lệ, deadline tổng, pin và số lần retry. **Không retry đồng thời ở interceptor, repository, ViewModel và WorkManager**, vì có thể làm số request tăng theo cấp số nhân.

### 10.4. Conditional update và operation ID

~~~text
Client operation ID: op-7e31 (sinh một lần, persist nếu cần)
Request:
    PUT /v1/drafts/F-204
    Idempotency-Key: op-7e31
    If-Match: "rev-4"

Backend:
    Verify session/permission
    Compare revision
    Apply operation at most once per key theo contract
    Return new revision/status
~~~

`If-Match` yêu cầu validator/ETag do backend hỗ trợ; `Idempotency-Key` là pattern hợp đồng API do backend triển khai. **Tự thêm header không đủ để đạt idempotency**. `409`/`412` phải đi vào conflict resolution, không retry không giới hạn.

## 11. Android: HTTP cache khác offline business cache

Có hai lớp:

- **HTTP cache:** `Cache-Control`, `ETag`, `Last-Modified`, `Vary`; có thể giảm số bytes tải xuống nếu response hợp lệ.
- **Domain/local cache:** Room giữ dữ liệu phục vụ UI offline theo account, revision và freshness policy.

HTTP cache không tự thay Room: UI có thể cần bản local đang chỉnh sửa PENDING ngay cả khi cache HTTP còn representation cũ.

### 11.1. OkHttp cache trên đĩa

~~~kotlin
import okhttp3.Cache
import okhttp3.OkHttpClient
import java.io.File

fun httpClientWithCache(cacheDir: File): OkHttpClient {
    val cache = Cache(
        directory = File(cacheDir, "http-cache"),
        maxSize = 20L * 1024L * 1024L
    )

    return OkHttpClient.Builder()
        .cache(cache)
        .build()
}
~~~

Cache directory phải nằm trong **app-private cache directory**; không dùng chung một directory cho nhiều cache objects. Hệ điều hành có thể xóa cache; cache không phải store bền vững. Với response có PII, server cần `Cache-Control` phù hợp (`no-store` nếu yêu cầu) và app cần account partition/xóa cache khi logout theo policy.

### 11.2. ETag và conditional request

~~~text
GET /v1/drafts/F-204
If-None-Match: "rev-4"

HTTP/1.1 304 Not Modified
~~~

`304` chỉ có ý nghĩa khi cache có representation hợp lệ để dùng lại. Không decode `304` thành object JSON rỗng; nếu không còn bản cache, fetch theo policy hoặc trả lỗi nhất quán. ETag có thể dùng cho cache và `If-Match` concurrency nhưng không tự động có nghĩa server xử lý authorization đúng.

### 11.3. Policy cache có owner rõ

- HTTP headers/server contract quyết định caching network.
- Offline-first repository quyết định dùng Room cũ, refresh nền và hiển thị freshness.
- UI có thể báo “Cập nhật lần cuối lúc...” hoặc “Chờ đồng bộ” khi cần.
- Không cache token nhạy cảm trong URL, log hay một store công khai.
- Nếu có nhiều account, đừng dùng một cache domain không phân vùng để phát dữ liệu A cho B.

## 12. Ktor Client và lựa chọn Kotlin Multiplatform

**Ktor Client** có `HttpClient` với platform engine và plugin. Một dự án Kotlin Multiplatform có thể giữ interface/repository chung, nhưng Android/iOS sử dụng engines khác nhau.

Ví dụ Ktor engine OkHttp trên Android (cần `ktor-client-core` và `ktor-client-okhttp`):

~~~kotlin
import io.ktor.client.HttpClient
import io.ktor.client.engine.okhttp.OkHttp
import io.ktor.client.request.get
import io.ktor.client.statement.bodyAsText

val ktorClient = HttpClient(OkHttp) {
    expectSuccess = true
}

suspend fun loadDraftText(): String {
    return ktorClient
        .get("https://api.example.invalid/v1/drafts/F-204")
        .bodyAsText()
}
~~~

`expectSuccess = true` khiến Ktor ném exception với response không thành công theo client policy; khi dùng `false` cần kiểm tra status. Mẫu chưa có auth, DTO mapping hoặc error handling. Ktor có engine **Android/OkHttp** và engine **Darwin** cho Kotlin/Native; chọn artifacts/version tương thích theo source sets. Nếu app native riêng trên Android/iOS, Retrofit/OkHttp + URLSession có thể đơn giản hơn.

`HttpClient` nên được reuse và gọi `close()` khi owner dài hạn kết thúc. Một KMP HTTP module **không xóa giới hạn OS** như Android permissions, iOS ATS, upload background hoặc app lifecycle.

## 13. iOS: URLSession, URLRequest và HTTPURLResponse

`URLSession` là lớp HTTP/networking trong Foundation, hỗ trợ `async/await`, callback và delegate, cùng các loại task để tải/đẩy dữ liệu.

- `URLRequest`: method, headers, body, timeout/cache policy của request.
- `URLSession`: kết nối, task, cookie/cache, cấu hình mạng và delegate.
- `URLResponse` / `HTTPURLResponse`: metadata, status và headers của response.
- `JSONDecoder` / `JSONEncoder`: chuyển Data ↔ DTO theo schema.
- `URLError` / `DecodingError`: lỗi kết nối/cancel hoặc dữ liệu, **không phải cách nhận biết status HTTP 404 tự động**.

### 13.1. DTO và lỗi API

~~~swift
import Foundation

struct DraftDTO: Decodable {
    let id: String
    let note: String
    let revision: Int
    let syncStatus: String
}

enum DraftAPIError: Error {
    case invalidDraftID
    case invalidHTTPResponse
    case unauthorized
    case forbidden
    case notFound
    case conflict
    case rateLimited
    case server(status: Int)
    case unexpectedStatus(Int)
    case invalidPayload
}
~~~

DTO khớp JSON minh họa. Trong app thực, `syncStatus` nên được map sang domain enum có xử lý giá trị mới/unknown theo contract; không để server thêm enum value khiến một chuỗi trạng thái lạ làm UI hỏng ngoài ý muốn.

### 13.2. GET một phiếu với URLSession.data(for:)

~~~swift
import Foundation

struct DraftHTTPClient {
    let session: URLSession
    let baseURL: URL

    func fetchDraft(id: String) async throws -> DraftDTO {
        // Mẫu chấp nhận ID theo contract giả.
        guard id.range(
            of: "^[A-Za-z0-9-]{1,64}$",
            options: .regularExpression
        ) != nil else {
            throw DraftAPIError.invalidDraftID
        }

        let url = baseURL
            .appendingPathComponent("v1")
            .appendingPathComponent("drafts")
            .appendingPathComponent(id)

        var request = URLRequest(url: url)
        request.httpMethod = "GET"
        request.setValue(
            "application/json",
            forHTTPHeaderField: "Accept"
        )

        let (data, rawResponse) =
            try await session.data(for: request)

        guard let response =
            rawResponse as? HTTPURLResponse else {
            throw DraftAPIError.invalidHTTPResponse
        }

        switch response.statusCode {
        case 200:
            do {
                let draft = try JSONDecoder().decode(
                    DraftDTO.self,
                    from: data
                )
                guard draft.id == id,
                      draft.revision >= 0 else {
                    throw DraftAPIError.invalidPayload
                }
                return draft
            } catch is DecodingError {
                throw DraftAPIError.invalidPayload
            }

        case 401:
            throw DraftAPIError.unauthorized
        case 403:
            throw DraftAPIError.forbidden
        case 404:
            throw DraftAPIError.notFound
        case 409, 412:
            throw DraftAPIError.conflict
        case 429:
            throw DraftAPIError.rateLimited
        case 500...599:
            throw DraftAPIError.server(
                status: response.statusCode
            )
        default:
            throw DraftAPIError.unexpectedStatus(
                response.statusCode
            )
        }
    }
}
~~~

**Quan trọng:** `URLSession.data(for:)` **không tự ném lỗi chỉ vì server trả HTTP 404/500**. Nếu transport nhận được response thì hàm thường trả `(Data, URLResponse)`; app cần tự kiểm tra `HTTPURLResponse.statusCode`. Ngược lại, các lỗi `URLError.notConnectedToInternet` và `URLError.timedOut` thuộc exception path.

Mẫu dùng `URLSession` inject được, `baseURL` HTTPS trusted và ID được validate. Khi dùng thật, cần kiểm soát host, redirects, schema, content type/body size và auth. **Không tạo URLSession mới trong SwiftUI body**.

### 13.3. Tạo session có cấu hình

~~~swift
import Foundation

func makeAPISession() -> URLSession {
    let config = URLSessionConfiguration.default
    config.timeoutIntervalForRequest = 20
    config.timeoutIntervalForResource = 60
    config.waitsForConnectivity = true

    return URLSession(configuration: config)
}
~~~

Timeout ở đây là **giá trị ví dụ**, không phải chuẩn mọi endpoint. `waitsForConnectivity` hỗ trợ một số task chờ điều kiện kết nối; **không phải queue offline bền vững** và không bảo đảm mọi upload tiếp tục sau khi process bị chấm dứt.

## 14. iOS: PUT, JSON encoding và response rỗng

Một API cập nhật phiếu có thể trả `200` kèm DTO mới hoặc `204` không body. Ví dụ dưới đây giả định server hỗ trợ `If-Match` theo ETag.

~~~swift
import Foundation

struct DraftUpdateBody: Encodable {
    let note: String
}

extension DraftHTTPClient {
    func updateDraft(
        id: String,
        note: String,
        expectedRevision: Int,
        accessToken: String
    ) async throws -> DraftDTO? {
        guard id.range(
            of: "^[A-Za-z0-9-]{1,64}$",
            options: .regularExpression
        ) != nil else {
            throw DraftAPIError.invalidDraftID
        }

        let url = baseURL
            .appendingPathComponent("v1")
            .appendingPathComponent("drafts")
            .appendingPathComponent(id)

        var request = URLRequest(url: url)
        request.httpMethod = "PUT"
        request.setValue(
            "application/json",
            forHTTPHeaderField: "Content-Type"
        )
        request.setValue(
            "Bearer " + accessToken,
            forHTTPHeaderField: "Authorization"
        )
        request.setValue(
            "\"rev-\(expectedRevision)\"",
            forHTTPHeaderField: "If-Match"
        )
        request.httpBody = try JSONEncoder().encode(
            DraftUpdateBody(note: note)
        )

        let (data, rawResponse) =
            try await session.data(for: request)

        guard let response =
            rawResponse as? HTTPURLResponse else {
            throw DraftAPIError.invalidHTTPResponse
        }

        switch response.statusCode {
        case 200:
            do {
                return try JSONDecoder().decode(
                    DraftDTO.self,
                    from: data
                )
            } catch is DecodingError {
                throw DraftAPIError.invalidPayload
            }
        case 204:
            return nil
        case 401:
            throw DraftAPIError.unauthorized
        case 403:
            throw DraftAPIError.forbidden
        case 409, 412:
            throw DraftAPIError.conflict
        case 429:
            throw DraftAPIError.rateLimited
        case 500...599:
            throw DraftAPIError.server(
                status: response.statusCode
            )
        default:
            throw DraftAPIError.unexpectedStatus(
                response.statusCode
            )
        }
    }
}
~~~

Truyền token vào hàm chỉ để minh họa header. Trong production, token nên được cung cấp qua session/credential abstraction sử dụng Keychain và host allowlist. **Không đặt token vào query URL hoặc lưu vào SwiftUI `@State` dùng cho Preview**.

`204` trả `nil` có chủ đích: repository phải có policy cập nhật revision từ ETag/metadata hoặc fetch lại, **không được bịa rằng server đã chấp nhận revision mới** nếu response không cung cấp thông tin tương ứng. Với GET bắt buộc có JSON, `204` lại có thể là invalid payload — contract của từng endpoint quyết định.

### 14.1. HTTP success khác business success

`202 Accepted` có thể chỉ nghĩa server đã tiếp nhận một job; UI không được nói upload/duyệt đã hoàn tất. `409`/`412` cần giải quyết conflict; `422` là validation theo schema; lỗi nghiệp vụ phải được map sang thông điệp an toàn, không hiển thị raw server body/stacktrace.

## 15. iOS: hủy request, timeout và mạng đổi trạng thái

Người dùng đang xem F-204 rồi chuyển F-205; request F-204 có thể về sau. **Không để kết quả cũ cập nhật UI của phiếu mới.**

### 15.1. Hủy Swift Task theo ID màn hình

~~~swift
import SwiftUI

struct DraftDetailView: View {
    let id: String
    let client: DraftHTTPClient

    @State private var draft: DraftDTO?
    @State private var errorMessage: String?

    var body: some View {
        VStack {
            if let draft {
                Text(draft.note)
            } else if let errorMessage {
                Text(errorMessage)
            } else {
                ProgressView("Đang tải")
            }
        }
        .task(id: id) {
            draft = nil
            errorMessage = nil

            do {
                let result = try await client.fetchDraft(
                    id: id
                )
                try Task.checkCancellation()
                draft = result
            } catch is CancellationError {
                // Không báo lỗi cho thao tác bị hủy.
            } catch let error as URLError
                where error.code == .cancelled {
                // URLSession có thể báo cancelled.
            } catch {
                errorMessage = "Không tải được phiếu"
            }
        }
    }
}
~~~

`.task(id:)` chạy theo identity/ID; SwiftUI có thể cancel khi ID thay đổi hoặc view biến mất. **Cancellation không bảo đảm server rollback request**. Với save/upload có cam kết, không để một `.task` của View là owner duy nhất.

Ví dụ trên đặt code tải trong View để minh họa lifecycle; ứng dụng lớn thường đặt state và networking trong ViewModel/Observable model/use case, View chỉ render. Mutations shared UI state cần được thực hiện trên MainActor khi dùng concurrency/Swift toolchain có isolation yêu cầu.

### 15.2. Những lỗi transport phổ biến

| Swift `URLError.Code` | Tình huống | Hành vi |
| --- | --- | --- |
| `.notConnectedToInternet` | Không có kết nối dùng được | Offline cache / thông báo có retry |
| `.timedOut` | Quá thời gian đợi | Retry chọn lọc nếu request an toàn |
| `.cannotFindHost` | Lỗi DNS/hostname | Không retry vô hạn |
| `.secureConnectionFailed` | TLS/security lỗi | Không tự tắt ATS/trust verification |
| `.cancelled` | Owner/user hủy task | Thường không báo lỗi kết nối |
| `.networkConnectionLost` | Network đứt giữa transfer | Retry/resume theo contract |

`URLError` có thể được bọc trong `NSError` hoặc lỗi nền tảng khác. App cần giữ thông tin kỹ thuật **an toàn** (request ID, status, loại lỗi), không log token/response nhạy cảm.

## 16. URLSessionConfiguration: default, ephemeral, background

| Configuration | Dùng khi | Giới hạn |
| --- | --- | --- |
| `URLSession.shared` | Request đơn giản | Ít kiểm soát DI, policies, delegate |
| `URLSessionConfiguration.default` | Session có cache/cookies/timeout/headers tùy biến | Không tự là background transfer |
| `URLSessionConfiguration.ephemeral` | Không lưu cache/cookies/credentials của session lên disk theo policy cấu hình | Không có nghĩa app/repository không lưu dữ liệu ở nơi khác |
| `URLSessionConfiguration.background(withIdentifier:)` | Upload/download file được giao cho hệ thống xử lý | Cần delegate, identifier, file-based tasks/lifecycle |

`default` và `ephemeral` không tự biến một `data(for:)` thành transfer có thể hoàn thành qua process death. Background transfer phải dùng loại task/URLSession config phù hợp và tuân thủ giới hạn OS.

### 16.1. Mạng di động và Low Data Mode

~~~swift
import Foundation

func makeConservativeSession() -> URLSession {
    let config = URLSessionConfiguration.default
    config.allowsExpensiveNetworkAccess = false
    config.allowsConstrainedNetworkAccess = false
    config.waitsForConnectivity = true

    return URLSession(configuration: config)
}
~~~

Đây chỉ là **chính sách ví dụ** cho việc tải không khẩn cấp muốn tránh cellular/Low Data Mode; nó **không phù hợp mặc định cho ứng dụng khảo sát** có thể phải dùng mạng di động ở hiện trường. Product policy cần cân bằng pin, dữ liệu và deadline.

### 16.2. Tái sử dụng session và delegate ownership

Tạo `URLSession` trong composition root/service, không tạo lại ở mỗi SwiftUI render. Nếu dùng custom delegate, `URLSession` có thể giữ delegate mạnh đến khi session invalidate hoặc app kết thúc; cần ownership, cleanup và xử lý task completions rõ ràng.

## 17. iOS ATS, TLS, credential và redirect

**App Transport Security (ATS)** áp chính sách bảo mật kết nối cho URL Loading System; với network Internet thông thường nên dùng HTTPS và server certificate hợp lệ. Tắt ATS toàn bộ chỉ để chạy một endpoint dev là anti-pattern. Khi bắt buộc có exception hẹp, phải review bảo mật và cấu hình phù hợp chính sách platform.

### 17.1. HTTPS không tự chứng minh mọi thứ an toàn

- Certificate chain/hostname phải được hệ thống xác minh.
- Phiên bản TLS và trust store phải hợp lệ theo OS policy.
- Redirect có thể chuyển sang host khác, cần kiểm soát với Authorization/cookies.
- Auth token cần storage an toàn; backend vẫn kiểm tra authorization từng resource.
- Downloaded file/cache có thể cần file protection/encryption at rest.
- Certificate pinning có thể tăng độ kiểm soát trong một số threat models, nhưng cần kế hoạch xoay key/certificate và recovery; **pin sai có thể làm app ngừng kết nối khi backend đổi chứng chỉ**.

**Tuyệt đối không viết URLSessionDelegate “luôn chấp nhận `serverTrust` bất kể chứng chỉ” chỉ để qua lỗi HTTPS.** Debug nên dùng HTTPS/CA cấu hình hợp lệ theo môi trường, không phát hành TLS bypass.

### 17.2. Keychain, cookies và session policy

- Bearer/refresh token nằm trong auth/session service, với Keychain nếu cần persist.
- Nếu API dùng cookie, xác định shared/ephemeral cookie policy, logout cleanup và account partition.
- Không chia sẻ URLSession gắn auth nội bộ với host bên thứ ba không tin cậy.
- Không log raw `Authorization`/`Cookie` hoặc URL query có PII.
- `401` có thể dẫn tới refresh/login có giới hạn; `403` là permission problem, không loop auth vô hạn.
- Khi user A logout/B login, task A trả về muộn không được ghi kết quả vào cache/UI của B.

## 18. Download/upload file lớn: không coi JSON API như binary stream

Một JSON response vài KB phù hợp với `Response<DraftDto>` hoặc `URLSession.data(for:)`. Ảnh hiện trường 50 MB hoặc video 2 GB **không nên bị đưa hết vào một String/Data/Bitmap trong RAM**.

### 18.1. Android: streaming với OkHttp

~~~kotlin
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File

fun downloadToFileBlocking(
    client: OkHttpClient,
    url: String,
    destination: File
) {
    val request = Request.Builder()
        .url(url)
        .get()
        .build()

    client.newCall(request).execute().use { response ->
        check(response.isSuccessful) {
            "HTTP download failed: " + response.code
        }

        val body = checkNotNull(response.body)
        destination.outputStream().use { output ->
            body.byteStream().use { input ->
                input.copyTo(output)
            }
        }
    }
}
~~~

Đây là **blocking sample**: phải chạy ngoài Main thread, có **cancellation-aware call**, giới hạn kích thước, kiểm tra Content-Length/MIME/checksum khi cần, ghi vào file tạm rồi đổi tên atomic và dọn file dở nếu thất bại. Không gọi trực tiếp từ Compose render. `copyTo` tránh nạp toàn bộ file vào memory nhưng không tự bảo đảm file an toàn hoặc hợp lệ. URL phải là HTTPS/allowlisted theo contract, không phải link tùy ý lấy từ query user.

Với transfer lớn cần tiếp tục khi app background, đánh giá Android WorkManager/foreground-service hoặc API chuyên dụng theo loại công việc và giới hạn OS/target SDK. Không giữ một Activity còn sống để “đợi tải xong”.

### 18.2. iOS: URLSession.download(for:)

~~~swift
import Foundation

func downloadAttachment(
    from remoteURL: URL,
    to destination: URL,
    using session: URLSession
) async throws {
    var request = URLRequest(url: remoteURL)
    request.httpMethod = "GET"

    let (temporaryURL, rawResponse) =
        try await session.download(for: request)

    guard let response =
        rawResponse as? HTTPURLResponse,
          response.statusCode == 200 else {
        throw DraftAPIError.invalidHTTPResponse
    }

    let fileManager = FileManager.default
    let directory = destination.deletingLastPathComponent()

    try fileManager.createDirectory(
        at: directory,
        withIntermediateDirectories: true
    )

    // Giả định destination chưa tồn tại.
    try fileManager.moveItem(
        at: temporaryURL,
        to: destination
    )
}
~~~

`download(for:)` trả URL của tệp tạm; **phải chuyển đến vùng lưu thích hợp trước khi session dọn tệp tạm**. Ví dụ giả định destination chưa tồn tại, thư mục thuộc app container, đã xác minh host/size/file type; production cần safe replace, checksum, file protection, error cleanup và metadata transaction. Việc chuyển file không tự chứng minh attachment đã được liên kết với draft thành công.

### 18.3. Background URLSession cho transfer file

~~~swift
import Foundation

func makeBackgroundTransferSession(
    delegate: URLSessionDownloadDelegate
) -> URLSession {
    let config = URLSessionConfiguration.background(
        withIdentifier: "com.example.fieldnotes.downloads"
    )
    config.sessionSendsLaunchEvents = true
    config.isDiscretionary = true

    return URLSession(
        configuration: config,
        delegate: delegate,
        delegateQueue: nil
    )
}
~~~

Ở đây `delegate` là object do ứng dụng thực cung cấp, có implementation callbacks và session restoration. **Đây chưa phải luồng background hoàn chỉnh.** Với background uploads, dùng file-based upload task theo contract; không giả định `URLSession.data(for:)` trong một default session sẽ tiếp tục qua mọi process termination. OS có chính sách lịch chạy, cellular, pin, network, discretionary, app force-quit; phải kiểm thử và đọc tài liệu platform. App cần map kết quả transfer về persistent outbox và xử lý callback/relauch một cách idempotent.

## 19. Offline-first: cache và outbox là trách nhiệm repository

Với ứng dụng khảo sát hiện trường, user có thể không có mạng trong nhiều giờ. Nếu mọi nút Lưu đòi HTTP 200 mới cho phép tiếp tục, UX có thể không đáp ứng phạm vi ứng dụng. Một mô hình **offline-first**:

~~~mermaid
flowchart TD
    USER["Người dùng bấm Lưu"] --> UC["SaveDraftUseCase"]
    UC --> DB["Transaction local: draft revision + PENDING"]
    DB --> UI["UI: Đã lưu ngoại tuyến, chờ đồng bộ"]
    DB --> OUTBOX["Persistent outbox"]
    OUTBOX --> SCHED["Android WorkManager / iOS background mechanism"]
    SCHED --> HTTP["HTTPS client"]
    HTTP --> RESP{"Server response"}
    RESP -->|"Ack revision"| SYNCED["Mark synced đúng revision"]
    RESP -->|"409/412"| CONFLICT["Resolve conflict"]
    RESP -->|"Transient failure"| RETRY["Backoff, retry budget"]
    RETRY --> OUTBOX
~~~

### 19.1. Thứ tự commit quan trọng

Không nên:

~~~text
1. UI: "Đã lưu thành công"
2. Bắt đầu gọi HTTP POST
3. App bị OS kill
4. Chưa ghi draft ở đâu → mất dữ liệu.
~~~

Nên (theo cam kết “lưu offline”):

~~~text
1. Validate và auth/session scope.
2. Transaction: ghi draft revision + outbox PENDING.
3. Chỉ khi commit thành công: UI "Đã lưu ngoại tuyến".
4. Scheduler xử lý các record PENDING khi điều kiện cho phép.
5. Ghi ack vào storage nếu backend xác nhận đúng operation/revision.
6. UI quan sát repository để hiện "Đã đồng bộ".
~~~

Một scheduler cũng có thể được gọi **sau** transaction; nếu app chết đúng lúc đó, cần **reconciliation** quét record PENDING và xếp lịch lại. Không giữ outbox chỉ trong RAM. Sự kiện user đổi tab, xoay máy hoặc đóng sheet không được làm mất yêu cầu nghiệp vụ đã được cam kết.

### 19.2. Android scheduling skeleton

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun schedulePendingSync(
    context: Context
) {
    val work = OneTimeWorkRequestBuilder<SyncPendingDraftWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "sync-pending-drafts",
        ExistingWorkPolicy.KEEP,
        work
    )
}
~~~

`SyncPendingDraftWorker` do ứng dụng cài đặt để đọc outbox và gọi repository; code chưa trình bày implementation Worker/DI/background retry. `CONNECTED` **không bảo đảm internet backend dùng được**; captive portal, VPN, DNS và server lỗi vẫn có thể xảy ra. WorkManager không cam kết chạy ngay tức thì.

### 19.3. iOS background không phải Android WorkManager đổi tên

Apple có `URLSessionConfiguration.background` cho file transfers và `BackgroundTasks` cho những loại công việc nền được OS lên lịch. Các API có mục đích/giới hạn khác nhau; một hàm `Task.detached` không được coi là persistent background worker sau process death. Có thể dùng outbox/database giống Android, nhưng phần scheduler/transfer adapter phải được thiết kế riêng theo iOS.

### 19.4. Retry một operation đúng một lần về mặt nghiệp vụ

Mỗi draft revision/operation có ID bền vững; khi request timeout, repository tìm trạng thái server hoặc retry **cùng operation key** theo backend contract. Nếu server đã commit mà response mất, lần retry không được tạo thêm một draft trùng. Nếu server ack revision 4 trong khi local đã lên revision 5, **không đánh dấu revision 5 là SYNCED**.

## 20. Lifecycle và race: response cũ không được ghi đè UI mới

Trên mobile, request thường gắn với điều hướng:

1. User mở F-204 → request A bắt đầu.
2. User mở F-205 → request B bắt đầu.
3. B trả về trước → màn hình hiện F-205.
4. A trả về muộn → nếu owner không kiểm tra ID, có thể ghi đè UI bằng F-204.

Cách kiểm soát:

- **Android:** `viewModelScope` và coroutine cancellation; khi thay query có thể dùng `flatMapLatest`/`collectLatest` phù hợp, nhưng không cancel operation ghi nghiệp vụ đã cam kết.
- **iOS:** `.task(id:)` hoặc Task handle/actor ở screen owner; kiểm tra `Task.isCancelled`/generation ID sau await.
- **Hai nền tảng:** gắn request với route ID, session/account và operation generation; bỏ kết quả cũ sau khi context đổi.
- Nếu user A logout rồi B login khi request A còn chạy, không phát A vào cache/UI B, ngay cả khi ID phiếu giống nhau.
- Với POST/PUT/DELETE, **cancel client không đồng nghĩa server rollback**; cần idempotency và đối soát để biết kết quả thật.

### 20.1. Phân biệt fetch khi View còn sống và sync đã cam kết

| Công việc | Owner hợp lý | Có thể cancel khi rời màn hình? |
| --- | --- | --- |
| Search suggestions | Screen owner | Thường có |
| GET chi tiết đang xem | Screen owner/repository | Có thể, nếu cache/owner policy cho phép |
| Load thumbnail | Image loader/cache | Theo số người dùng resource |
| Ghi phiếu ngoại tuyến đã báo thành công | Repository transaction | **Không được phụ thuộc lifecycle view** |
| Upload outbox | Persistent business queue + scheduler | Không chỉ cancel vì UI rời |
| Truy vấn quyền/session | Auth/domain layer | Phải bảo vệ account context |
| Live connection/WebSocket | Feature-level owner có visibility policy | Đóng khi không cần, không giữ resource vô hạn |

### 20.2. Network monitor không quyết định server reachability

Android `ConnectivityManager`/NetworkCallback và iOS `NWPathMonitor` có thể mô tả **điều kiện đường mạng**, nhưng không chắc endpoint HTTPS đã hoạt động. Không viết `if (isConnected) then success`. Một thiết bị có Wi-Fi nhưng DNS lỗi, captive portal hoặc server bị chặn. Repository vẫn phải xử lý request failure và UI có trạng thái offline/Retry thích hợp.

## 21. Quan sát hiệu năng và log mà không lộ dữ liệu

Khi ứng dụng chậm, cần biết thời gian ở các giai đoạn:

~~~text
Request created
  -> DNS/connect/TLS
  -> Request headers/body
  -> Server processing
  -> Response headers/body
  -> JSON parsing
  -> Repository/database update
  -> UI render
~~~

**Một request chậm không nhất thiết do HTTP client chậm**. Nó có thể do backend query, response payload quá lớn, parsing Main thread, ảnh decode, database lock hoặc render.

### 21.1. Android

OkHttp `EventListener` và các cơ chế tracing/metrics có thể quan sát thời gian DNS/connect/TLS/request/response theo cấu hình. Retrofit call adapter/OkHttp interceptors cũng có thể ghi metric, nhưng **tránh thêm logging body ở Release**. Nếu dùng `HttpLoggingInterceptor`, phải loại bỏ Authorization/Cookie và payload PII; ngay cả URL query/path cũng có thể nhạy cảm.

### 21.2. iOS

`URLSessionTaskMetrics`/delegate metrics và `URLSessionTask` properties có thể giúp hiểu network timing, response size, protocol. Cần cấu hình delegate/callback đúng và gom thống kê theo **request ID**/endpoint category; không đưa raw token/PII vào logs. Với iOS Instruments và Network profiler, chỉ dùng môi trường test theo chính sách bảo mật.

### 21.3. Những chỉ số hữu ích

| Metric | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| P50/P95 latency theo endpoint | Phân bố thời gian chờ | P95 cao có thể là tail latency/network |
| Timeout/cancel rate | Request hết hạn hoặc bị hủy | Cancel vì đổi màn hình không mặc định là lỗi |
| HTTP 401/403/429/5xx rate | Auth/quyền/quota/server | Phân nhóm; không gom tất cả vào “mất mạng” |
| Payload bytes | Dung lượng data | Ảnh cần streaming/caching |
| Retry count và backoff | Tần suất tái thử | Tăng vô hạn có thể DDoS backend |
| Cache hit/staleness | Hiệu quả cache | Cache nhanh nhưng quá cũ vẫn là lỗi UX |
| Offline pending age | Thời gian chờ sync | Cần minh bạch trạng thái nghiệp vụ |
| Auth refresh failures | Vấn đề session | Ngăn loop refresh |
| JSON parse failures | Drift trong API schema | Kiểm tra contract/version |

Giới hạn lượng log và thời gian retention, đặc biệt ở ứng dụng có dữ liệu hiện trường. **Không ghi toàn bộ request/response thực tế lên crash reporting để “dễ debug”.**

## 22. Thiết kế API contract để client Android/iOS đồng nhất

Một ứng dụng có hai client native cần **một API contract**, tránh Android chấp nhận một ý nghĩa còn iOS hiểu khác.

### 22.1. Các hợp đồng cần chốt

- **Endpoint:** base URL theo môi trường, version, method, route/query encoding.
- **Authentication:** token/cookie, expiry, refresh semantics, quyền theo account/tenant.
- **DTO:** required/optional fields, kiểu số, null, enum unknown, timestamp timezone, decimals.
- **Response:** status 200/201/202/204, error schema và Content-Type.
- **Pagination:** cursor/page size, thứ tự ổn định, end-of-list và duplicate handling.
- **Caching:** Cache-Control/ETag, freshness và invalidation.
- **Concurrency:** ETag/If-Match hoặc revision fields, conflict code.
- **Idempotency:** key generation, retention và cách truy vấn operation status.
- **Rate limit:** 429/Retry-After, per-user quota, retry budget.
- **Uploads:** chunked/resumable policy, file MIME/size/checksum, background constraints.

### 22.2. JSON có thể khác nhau dù cùng dữ liệu

~~~json
{
  "id": "F-204",
  "note": "Kiểm tra kho",
  "revision": 4,
  "syncStatus": "PENDING",
  "updatedAt": "2026-12-15T03:00:00Z"
}
~~~

Android Gson/Kotlin và iOS `JSONDecoder` có thể xử lý timestamp/enum/null khác nhau tùy converter config. **Đừng assume converter mặc định luôn decode được ISO-8601 date vào cùng model**. Nếu chỉ cần hiển thị thời điểm, có thể giữ ISO string trong DTO rồi map/validate; nếu dùng date model, cấu hình parser/format/timezone nhất quán.

### 22.3. Evolution và backward compatibility

Mobile app trên store có thể cập nhật chậm hơn backend. Khi server thêm field hoặc enum case, cần chiến lược backward compatibility; khi server bỏ field bắt buộc, client cũ có thể decode fail. API contract tests giữa backend và cả hai clients giúp giảm regression. Không biến mọi `DecodingError` thành màn hình trắng im lặng; giữ fallback UI an toàn và báo telemetry theo chính sách.

## 23. Android test: kiểm tra HTTP thật ở mức test bằng MockWebServer

Một HTTP adapter test nên dùng server **chỉ chạy local/test**, không trỏ production. Square `MockWebServer` cho phép trả status/body đã định trước và kiểm tra request method/path/headers.

Ví dụ JUnit sử dụng API `okhttp3.mockwebserver` thường thấy ở các dự án OkHttp 4.x; **OkHttp 5 có artifact/package MockWebServer mới**, nên chọn imports đúng dependency phiên bản đang dùng.

~~~kotlin
import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

class DraftApiNetworkTest {
    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    @Test
    fun getDraftDecodesAndUsesCorrectPath() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody(
                    """{"id":"F-204","note":"Test","revision":4,"syncStatus":"PENDING"}"""
                )
        )

        val api = Retrofit.Builder()
            .baseUrl(server.url("/"))
            .addConverterFactory(
                GsonConverterFactory.create()
            )
            .build()
            .create(DraftApi::class.java)

        val response = api.getDraft("F-204")
        assertTrue(response.isSuccessful)
        assertEquals("F-204", response.body()?.id)

        val request = server.takeRequest()
        assertEquals("GET", request.method)
        assertEquals("/v1/drafts/F-204", request.path)
    }
}
~~~

Đây là **integration-style unit/instrumented test HTTP client ↔ local test server**, không phải test backend production. Thư viện MockWebServer có các API cần đồng bộ với phiên bản OkHttp; test coroutine cần test runner phù hợp. Nếu bộ test chạy song song, mỗi test server có port/resource riêng; không tái sử dụng singleton server rồi vô tình trộn requests.

### 23.1. Các tình huống phải thử bằng MockWebServer

| Fixture | Expected |
| --- | --- |
| `200` body hợp lệ | DTO → domain mapping đúng |
| `204` không body ở GET bắt buộc JSON | InvalidResponse |
| `401` | AuthenticationRequired/refresh policy, không loop |
| `403` | Forbidden, không tự retry vô hạn |
| `404` | NotFound an toàn |
| `409/412` | Conflict/revision logic |
| `429` có Retry-After | Retry schedule phù hợp và giới hạn |
| `500` và response HTML | Không crash parse thành success |
| JSON thiếu required field | InvalidResponse/decoder error hợp đồng |
| Server trì hoãn body | Timeout/cancellation có xử lý |
| Socket disconnect khi đang upload | Retry chỉ khi idempotent |
| Redirect host lạ | Không leak Authorization |
| Dữ liệu vượt giới hạn | Giới hạn kích thước, không OOM |

### 23.2. Kiểm tra cancellation theo coroutine

Với `suspend` Retrofit, khi ViewModel job bị cancel, test cần xác minh không còn UI state mới hoặc fake completion cũ ghi đè context. **Đừng chỉ assert call.cancel được gọi** rồi kết luận server đã rollback; cancellation xử lý resource và UI semantics, còn nghiệp vụ đã gửi server cần idempotency.

## 24. iOS test: URLProtocol stub, XCTest và dependency injection

`URLProtocol` cho phép chặn network request trong một `URLSessionConfiguration` của test, trả lại dữ liệu/HTTP status giả. Đây là **test double**, không yêu cầu internet hoặc backend.

### 24.1. URLProtocol stub đơn giản

~~~swift
import Foundation

final class StubURLProtocol: URLProtocol {
    static var handler: (
        (URLRequest) throws -> (HTTPURLResponse, Data)
    )?

    override class func canInit(
        with request: URLRequest
    ) -> Bool {
        true
    }

    override class func canonicalRequest(
        for request: URLRequest
    ) -> URLRequest {
        request
    }

    override func startLoading() {
        guard let handler = Self.handler else {
            client?.urlProtocol(
                self,
                didFailWithError: URLError(.badServerResponse)
            )
            return
        }

        do {
            let (response, data) = try handler(request)
            client?.urlProtocol(
                self,
                didReceive: response,
                cacheStoragePolicy: .notAllowed
            )
            client?.urlProtocol(self, didLoad: data)
            client?.urlProtocolDidFinishLoading(self)
        } catch {
            client?.urlProtocol(
                self,
                didFailWithError: error
            )
        }
    }

    override func stopLoading() {}
}
~~~

Static handler này đơn giản nhưng là **shared mutable test state**; chạy test song song trên cùng process có thể gây race. Dùng test serial hoặc thiết kế stub/session factory cách ly mỗi test; với Swift 6 strict concurrency, có thể cần isolation mechanism hoặc cách inject được kiểm soát thay vì static mutable property không an toàn. `stopLoading()` ở sample chưa mô phỏng cancellation thực tế; test hủy request cần một stub hỗ trợ hủy/callback race.

### 24.2. XCTest với 200 và 404

~~~swift
import XCTest
import Foundation

final class DraftHTTPClientTests: XCTestCase {
    func testGetDraft200() async throws {
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [StubURLProtocol.self]

        StubURLProtocol.handler = { request in
            let response = HTTPURLResponse(
                url: try XCTUnwrap(request.url),
                statusCode: 200,
                httpVersion: "HTTP/1.1",
                headerFields: [
                    "Content-Type": "application/json"
                ]
            )!

            let body = Data(
                """
                {"id":"F-204","note":"Test","revision":4,"syncStatus":"PENDING"}
                """.utf8
            )
            return (response, body)
        }

        defer { StubURLProtocol.handler = nil }

        let session = URLSession(configuration: config)
        let client = DraftHTTPClient(
            session: session,
            baseURL: URL(string: "https://api.example.invalid/")!
        )

        let dto = try await client.fetchDraft(id: "F-204")
        XCTAssertEqual(dto.revision, 4)
        XCTAssertEqual(dto.id, "F-204")
    }

    func testGetDraft404() async throws {
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [StubURLProtocol.self]

        StubURLProtocol.handler = { request in
            let response = HTTPURLResponse(
                url: try XCTUnwrap(request.url),
                statusCode: 404,
                httpVersion: "HTTP/1.1",
                headerFields: nil
            )!
            return (response, Data())
        }

        defer { StubURLProtocol.handler = nil }

        let session = URLSession(configuration: config)
        let client = DraftHTTPClient(
            session: session,
            baseURL: URL(string: "https://api.example.invalid/")!
        )

        do {
            _ = try await client.fetchDraft(id: "F-204")
            XCTFail("Expected notFound")
        } catch DraftAPIError.notFound {
            // Expected.
        } catch {
            XCTFail("Unexpected error: " + String(describing: error))
        }
    }
}
~~~

**Điều kiện:** hai test phải chạy **không đồng thời** nếu dùng chung `StubURLProtocol.handler`; app thật nên dùng class có dữ liệu được cô lập hoặc test transport abstraction riêng, tránh static mutable state. Mẫu chỉ test success/404; chưa kiểm tra cancellation, redirect, TLS và background transfer. Mọi request sử dụng URL `api.example.invalid` đều được stub, không gọi mạng.

### 24.3. Ranh giới mỗi loại test

- **Unit tests:** pure request builder, status mapper, DTO validation, retry policy, user-facing error.
- **HTTP adapter tests:** MockWebServer/URLProtocol, method/path/headers, JSON, HTTP errors, timeout.
- **Repository integration:** Room/SwiftData/Core Data + fake transport, cache invalidation, outbox revision.
- **Backend contract/staging:** auth thật với test accounts, API version, ETag/idempotency, pagination.
- **Device E2E:** chuyển mạng, offline lâu, background upload, process death, permissions và release config.

Không dùng screenshot UI có dấu “Đã đồng bộ” làm bằng chứng backend thực sự lưu đúng; phải kiểm tra server ack/operation ID hoặc repository state đã được xác thực.

## 25. Ma trận kiểm thử mạng di động trước phát hành

Một unit test `200 OK` không đủ chứng minh client hoạt động ngoài hiện trường. Bộ kiểm thử nên kết hợp **transport, JSON, auth, app lifecycle và consistency**.

| Kịch bản | Android | iOS | Điều cần xác minh |
| --- | --- | --- | --- |
| GET 200 JSON đúng schema | Retrofit/OkHttp test | URLProtocol test | DTO map đúng vào domain |
| HTTP 204 không body | Kiểm tra `Response<T>` | Kiểm tra `statusCode` | Endpoint nào được phép body rỗng |
| 401 token hết hạn | Authenticator/repository fake | Credential/session fake | Không loop refresh, không leak token |
| 403 forbidden | Status mapper | Status mapper | Không tự xem là offline |
| 404 draft không tồn tại | MockWebServer | URLProtocol | UI NotFound đúng, không crash |
| 409/412 revision mismatch | Repository fake/server sandbox | Repository + URLSession test | Conflict, không overwrite |
| 429 với Retry-After | Retry policy test | Retry policy test | Backoff/rate-limit, có retry budget |
| 500 hoặc proxy HTML | HTTP adapter test | Stub HTTP 500 + body HTML | Không decode HTML thành thành công |
| JSON thiếu `id`/`revision` | Converter test | `DecodingError` test | InvalidResponse và fallback UI |
| DNS không resolve | Instrumented/device | Simulator/device | NetworkFailure, không freeze UI |
| Kết nối ngắt giữa body | MockWebServer socket policy | URLProtocol hoặc controlled test server | Partial download cleanup |
| HTTPS certificate lỗi | Test/dev CA setup | ATS/trust test | Không có certificate bypass trong Release |
| Server chuyển redirect sang host lạ | Request/redirect test | URLSession delegate policy test | Không gửi token ra host ngoài |
| Retry POST sau timeout | Contract/staging | Contract/staging | Không tạo hai draft |
| Wi-Fi → cellular | Device/emulator network test | Device/simulator network test | Timeout/retry/fallback hợp lý |
| Captive portal | Device/manual | Device/manual | “Có Wi-Fi” không tự là backend reachable |
| Upload 50 MB | Streaming/WorkManager test | File upload/background session | Không nạp toàn bộ file vào memory |
| App background và OS kill | Job/repository tests | Background transfer/delegate tests | Work đã cam kết có state bền vững |
| Logout A, login B trong lúc GET | Session generation test | Actor/session owner test | Không hiển thị/cache data A cho B |
| API version mới | Contract tests | Contract tests | Schema backward compatibility |

### 25.1. Test đúng môi trường và kết quả

Khi chạy thử, ghi lại **Android/iOS version, target SDK/deployment target, network type, backend environment, build variant** và cách gián đoạn xảy ra. Không coi force-stop/force-quit tương đương system process death; cũng không coi “emulator báo Wi-Fi connected” là backend luôn reachable.

**Không để test network sử dụng credential production hoặc dữ liệu thật**. Các request phá hủy phải trỏ vào sandbox có tài khoản/bản ghi giả và policy reset rõ.

### 25.2. Một bộ kiểm tra ở CI

1. Pure unit tests: status/retry/DTO/validation.
2. HTTP adapter tests offline/local: requests/headers/schema/timeout.
3. Local repository tests: SQLite/Room/SwiftData/file commit/outbox/revision.
4. Backend contract tests khi có test server: auth/ETag/idempotency/version.
5. Một số device tests quan trọng: offline → online, background upload, session switch và bản build phát hành.

CI có thể tự động hóa phần lớn nhưng **không chứng minh mọi điều kiện radio, VPN, DNS hoặc hành vi OS**; giữ manual device checklist có kiểm chứng.

## 26. Case Study xuyên suốt: FieldNotes đồng bộ phiếu F-204

### 26.1. Dữ liệu và điều kiện giả định

Nhân viên nhập ghi chú khảo sát ngoài hiện trường, dùng app `FieldNotes`. Dữ liệu minh họa:

~~~text
Current account: test-A
Draft ID:        F-204
Local revision:  5
Remote revision: 4
Local note:      "Đã kiểm tra thiết bị"
Local sync:      PENDING
Operation ID:    op-7e31
Server base URL: https://api.example.invalid/
~~~

Giả định backend hỗ trợ `PUT` có `If-Match` cho revision và deduplicate bằng `Idempotency-Key`. Hai công cụ:

- Android: Retrofit + OkHttp, Room và WorkManager.
- iOS: URLSession, local database/file và nền tảng transfer/scheduling thích hợp.

**Không tạo hoặc dùng endpoint thực.** Ví dụ chỉ cho thấy hợp đồng API và trạng thái cần được thiết kế.

### 26.2. Luồng request có thể thành công rồi mất response

~~~mermaid
sequenceDiagram
    participant UI as Editor UI
    participant DB as Local Repository
    participant Job as Sync Coordinator
    participant HTTP as HTTP Client
    participant API as Backend
    UI->>DB: Save F-204 revision 5
    DB-->>UI: Local commit OK, PENDING
    DB->>Job: Outbox op-7e31
    Job->>HTTP: PUT If-Match rev-4, Idempotency-Key
    HTTP->>API: HTTPS request
    API->>API: Validate token, revision; commit rev-5
    API--xHTTP: Connection lost before ack arrives
    Job->>DB: Still PENDING; outcome unknown
    Job->>HTTP: Retry same operation key when allowed
    HTTP->>API: PUT same operation ID
    API-->>HTTP: Existing operation result rev-5
    HTTP-->>Job: Ack rev-5
    Job->>DB: Mark SYNCED only for matching revision
    DB-->>UI: Đã đồng bộ
~~~

Nếu backend không có idempotency key support, client cần tra cứu operation status/server record hoặc thiết kế khác; **không thể khẳng định hai PUT luôn an toàn chỉ vì HTTP ghi là idempotent**. Revision và operation ID phải được xử lý ở server và repository.

### 26.3. Một lỗi 412 nghĩa là gì?

Giả sử một thiết bị khác đã gửi revision mới trước khi op-7e31 chạy. Server có thể trả:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json

{"code":"REVISION_MISMATCH","currentRevision":5}
~~~

Client không được tự retry với `If-Match: "rev-5"` và ghi đè nội dung mới mà không giải quyết conflict. Repository đưa trạng thái `Conflict` tới use case/UI, có thể tải bản server mới và cho người dùng merge hoặc chọn bản theo policy. **Không mất working note** vì một HTTP error.

### 26.4. Mất mạng trong lúc upload ảnh

Phiếu F-204 có attachment `photo-1` 50 MB:

1. Local store có file hợp lệ trong app-private storage và metadata.
2. Outbox có operation upload ID bền vững.
3. Nếu backend hỗ trợ chunk/resume, client lưu progress/offset theo contract; nếu không, cân nhắc toàn bộ file upload và chính sách retry hạn chế.
4. Android sử dụng Worker/transfer adapter phù hợp, iOS đánh giá background file upload.
5. HTTP body/stream không được giữ toàn bộ bytes trong RAM chỉ vì dễ serialize.
6. Nếu OS gián đoạn, app mới khôi phục từ outbox/file; không tin `ProgressView`/Compose state cũ.
7. Chỉ báo ảnh “Đã tải lên” sau khi backend ack đủ file/checksum và record được cập nhật.

### 26.5. Khi người dùng chuyển tab hoặc logout

- **Đổi tab:** cancel GET chỉ phục vụ màn hình nếu không còn cần; không hủy local save đã commit hoặc xóa outbox.
- **Logout account A:** dừng/ràng buộc các request auth của A; không ghi callback vào UI B, tuân theo policy lưu/xóa offline data của A.
- **Mở F-204 dưới account B:** route ID không chứng minh quyền xem; backend authorization và repository partition mới quyết định.
- **App bị OS kill:** chỉ kết quả đã commit vào local store/outbox và transfer được OS hỗ trợ mới có cơ hội khôi phục đúng; không hứa UI `Task`/coroutine sống tiếp vô điều kiện.

### 26.6. Acceptance criteria

1. Android và iOS tạo cùng HTTP method/path/headers/body theo contract, khác cách code.
2. Kết quả `200` map DTO sang domain có kiểm tra ID/revision.
3. `204` không gây JSON decode crash ở endpoint được phép body rỗng.
4. `401` chỉ refresh có giới hạn; `403` không retry như lỗi mạng.
5. Timeout GET có thể retry có backoff; timeout POST không tự tạo trùng resource.
6. `409/412` giữ input và đưa Conflict, không overwrite dữ liệu mới.
7. Offline save trả “Đã lưu ngoại tuyến” sau local commit; server ack mới là “Đã đồng bộ”.
8. Response revision cũ không đánh dấu revision mới SYNCED.
9. Background transfer/OS interruption không làm mất outbox đã persist.
10. Auth token/PII không xuất hiện trong HTTP logs, URL query, screenshot hoặc error messages.
11. Bản Release dùng HTTPS/TLS validation, không có debug bypass.
12. Tests có 200/401/404/429/5xx/invalid JSON/cancel/offline/account switch.

## 27. Anti-patterns và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gọi HTTP trực tiếp trong Compose/SwiftUI body | Re-render tạo request lặp | Screen owner + repository, event/lifecycle phù hợp |
| Tạo OkHttpClient/URLSession cho từng click | Mất pooling, rò resource, khó test | DI singleton/owner dài hạn |
| Network blocking trên Main thread | UI freeze/ANR | Retrofit suspend/coroutine hoặc URLSession async |
| Dùng OkHttp `execute()` trong coroutine nhưng tưởng cancel tự hủy socket | Network call có thể còn chạy | Cancellable call adapter/`enqueue` và hủy `Call` |
| Coi HTTP 404 là IOException mất mạng | Thông điệp sai, retry không đúng | HTTP status mapping riêng |
| Coi 200 là JSON chắc chắn hợp lệ | Crash hoặc dữ liệu sai | Decode/schema/domain validation |
| Decode 204 vào DTO bắt buộc | Lỗi parse response rỗng | Contract trả no-content đúng |
| `URLSession.data(for:)` không check `HTTPURLResponse` | Nhầm 401/500 là thành công | Status switch rõ |
| Bắt mọi exception rồi retry | Che bug/cancellation, thác request | Phân loại IOException/HTTP/decoder/cancel |
| Retry POST tạo bản ghi vô hạn | Duplicate server operations | Operation ID/idempotency + status reconciliation |
| Timeout là coi request chưa từng xảy ra | Double submit/payment/upload | Query status và retry an toàn |
| Refresh token trong interceptor không giới hạn | Vòng lặp 401, nghẽn network | Auth/session owner và retry budget |
| Authorization header vào URL tùy ý | Token leak qua redirect/host | Host allowlist, auth client tách biệt |
| Tắt TLS verification/ATS trong Release | MITM và lộ dữ liệu | Sửa chứng chỉ, cấu hình HTTPS đúng |
| Log raw Authorization/Cookie/body | Rò PII/credential | Redaction, structured metrics |
| Đọc file 2 GB vào Data/String | OOM, pin và memory | Streaming/download tasks |
| UI “Saved” khi mới enqueue network in-memory | Mất dữ liệu khi process chết | Commit local + outbox trước |
| Cache HTTP chung giữa accounts | Lộ dữ liệu A cho B | Account isolation/clear on logout |
| Không kiểm tra permission/backend auth sau restore | Rò dữ liệu hoặc ghi trái quyền | Re-authorize theo session |
| Bỏ qua 429/Retry-After | Rate limit nặng hơn | Backoff và retry budget |
| Bắt JSON parse error rồi hiện danh sách rỗng | User tưởng không có phiếu | InvalidResponse/Error state |
| Client tự tạo retry không biết tầng khác retry | Số calls tăng phi tuyến | Một policy retry tại owner rõ |
| Force-stop giống system process kill | Test kết luận sai | Test từng loại lifecycle riêng |
| Dùng background Task thông thường cho upload dài iOS | Task có thể bị suspend/hủy | Background URLSession/file transfer phù hợp |
| Dùng KMP HTTP mà bỏ qua ATS/permission | Kết nối fail trên một OS | Adapter/config nền tảng |

## 28. Bài tập thực hành

### Bài A — Chọn HTTP client

Một ứng dụng Android có 25 endpoint REST/JSON và Retrofit/OkHttp đã hoạt động ổn định. Nhóm muốn thêm iOS native. So sánh hai lựa chọn: giữ Retrofit/OkHttp trên Android + URLSession iOS, hoặc chuyển tầng networking sang Ktor Multiplatform. Đánh giá code reuse, dependency cost, platform security, testing và khả năng bảo trì.

### Bài B — Phân loại lỗi

API GET phiếu trả lần lượt: `200` JSON hợp lệ, `204` không body, `401`, `403`, `404`, `429`, `503`, timeout và JSON sai schema. Với mỗi trường hợp, hãy xác định response/transport error, UI state và khả năng retry.

### Bài C — Chỉ ra lỗi trong Swift

Một Swift function viết:

~~~swift
let (data, _) = try await URLSession.shared.data(
    from: url
)
return try JSONDecoder().decode(DraftDTO.self, from: data)
~~~

Vì sao code có thể fail/mapping sai khi backend trả `404`, `204` hoặc proxy HTML? Viết bổ sung xử lý `HTTPURLResponse.statusCode`, response body và URL validation.

### Bài D — Retrofit Response hay DTO trực tiếp?

Một API dùng `suspend fun getDraft(): Response<DraftDto>`, nhưng repository luôn gọi `response.body()!!`. Nêu lỗi tiềm ẩn với 204/404/500 và schema drift. Khi nào dùng `Response<T>`, khi nào chọn DTO trực tiếp có `HttpException` path?

### Bài E — Retry sau timeout

Client gửi `POST /drafts` để tạo phiếu, server đã lưu nhưng response thất lạc. Client retry bằng POST mới. Hãy thiết kế `Idempotency-Key`, operation status và logic UI không tạo phiếu trùng.

### Bài F — Auth và bảo mật

Một OkHttp interceptor đặt `Authorization` cho mọi request đến mọi host; app có chức năng tải ảnh từ URL bên ngoài. Nêu nguy cơ và cách tách HTTP client/host allowlist. Bổ sung đề xuất token refresh chống loop 401 và xử lý logout trong khi request đang chạy.

### Bài G — Ảnh 50 MB trên iOS

Ứng dụng gọi `URLSession.data(for:)` rồi giữ ảnh bytes trong `@State`, sau đó chuyển background. Hãy đề xuất `download(for:)`/file storage, background URLSession khi phù hợp, checksum/size validation, status và cleanup.

### Bài H — Đồng bộ offline

Một phiếu F-204 local revision 5 đang PENDING; server ack revision 4 đến muộn sau khi người dùng đổi note. Repository nên cập nhật thế nào? Thiết kế transaction/outbox và UI state đúng.

### Bài I — Test không có mạng thật

Viết kế hoạch test Android MockWebServer và iOS `URLProtocol` cho `GET /v1/drafts/F-204` với 200/404/500/JSON lỗi, rồi bổ sung test cancellation/timeout. Nêu vì sao các test đó chưa chứng minh auth backend thực hay background transfer trên device.

### Bài J — Chọn timeout và caching

Một app dùng `callTimeout=2s` cho mọi endpoint, không có cache và tự retry 10 lần liên tục. Với người dùng ở vùng sóng yếu, hành vi này dẫn đến gì? Hãy đề xuất deadline theo loại request, retry budget/jitter và cache/offline policy.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** Native riêng ít migration, dễ dùng công cụ chuẩn nền tảng nhưng duplicate một số DTO/repository. KMP có thể dùng chung logic HTTP nhưng cần engines, phiên bản, interop và vẫn phải xử lý ATS/permission/background theo OS. Không chuyển chỉ vì xu hướng.
- **B:** 200 → decode/validate; 204 ở GET cần body có thể InvalidResponse; 401 → auth flow có giới hạn; 403 → Forbidden; 404 → NotFound; 429/503 → retry có backoff/Retry-After; timeout là transport uncertainty; JSON lỗi → InvalidResponse. Không retry vô hạn.
- **C:** `URLSession` không tự ném cho HTTP 4xx/5xx. Cần cast `HTTPURLResponse`, switch status, kiểm tra type/body và decode khi endpoint yêu cầu. Không tin URL ngoài allowlist.
- **D:** `body()!!` có thể null, crash. `Response<T>` thích hợp khi cần inspect headers/status; DTO trực tiếp có thể đơn giản nhưng phải map `HttpException` và decoder exceptions. Quy tắc phải nhất quán theo API.
- **E:** Sinh operation ID **một lần**, backend lưu kết quả theo key, retry cùng key khi an toàn, hoặc query operation status; không tự tạo ID mới khi timeout. UI chờ/đối soát.
- **F:** Header token có thể bị gửi đến endpoint không tin cậy. Tách client auth và public, chỉ gắn cho allowlist, refresh single-flight có giới hạn, session generation chống callback A sau logout.
- **G:** Download task trả file tạm, chuyển vào app-private storage sau kiểm tra; background session cần delegate/file task/lifecycle phù hợp; không giữ bytes lớn trong @State. Không hứa task hoàn tất sau mọi force-quit.
- **H:** Ack rev4 không được đánh dấu rev5 SYNCED; outbox revision/operation vẫn PENDING. Commit local atomic, so revision và reconcile.
- **I:** Test adapter HTTP status/DTO offline tốt nhưng không thay backend auth/ETag contract, OS radio/TLS, process/background tests.
- **J:** Deadline 2s gây failure giả, 10 retry liên tục tăng pin/traffic và quá tải backend. Chọn policy cho GET/search/upload, backoff+jitter, HTTP/local cache, retry budget và offline state trung thực.

</details>

## 29. Checklist review trước phát hành

**Chọn và cấu hình client**

- [ ] HTTP library được chọn theo tiêu chí thực tế; không trộn nhiều client stack vô cớ.
- [ ] Android khai báo `INTERNET` và các quyền liên quan khi cần; iOS dùng ATS/HTTPS đúng chính sách.
- [ ] OkHttpClient/Retrofit/URLSession/Ktor HttpClient được reuse, có owner và DI/test seam.
- [ ] Base URL là HTTPS/trusted, path/query được encode đúng và validate.
- [ ] Không có TLS trust-all, cleartext release hoặc debug host bypass còn sót.
- [ ] Không có access/refresh token hardcoded hay đưa vào URL, logs, UI state.

**Request/response**

- [ ] Method, headers, Content-Type, body và status contract được định nghĩa từng endpoint.
- [ ] Retrofit trả `Response<T>` có code/body checks; iOS kiểm tra `HTTPURLResponse.statusCode`.
- [ ] `200/201/202/204` khác ngữ nghĩa, không decode body rỗng sai.
- [ ] DTO null/enum/schema drift và invalid JSON có fallback.
- [ ] Transport failure, HTTP failure, authorization, validation, conflict và cancellation được phân loại.
- [ ] 401/403/429/409/412/5xx có hành vi và thông điệp phù hợp.

**Mạng di động và hiệu năng**

- [ ] Timeout/deadline theo endpoint; retry có giới hạn, jitter và Retry-After khi hợp đồng hỗ trợ.
- [ ] POST/operation có side effect chỉ retry khi có idempotency/reconciliation.
- [ ] Không giữ network call blocking trên Main thread.
- [ ] Large downloads/uploads dùng streaming/file và kiểm tra dung lượng/loại tệp.
- [ ] HTTP cache và offline database có policy freshness/account isolation.
- [ ] Metrics có request ID, không log PII/Authorization/headers nhạy cảm.
- [ ] Hành vi Low Data Mode/metered/cellular phù hợp yêu cầu người dùng.

**Lifecycle và nghiệp vụ**

- [ ] GET/search theo screen owner có cancellation/stale response guard.
- [ ] Dữ liệu đã “Lưu ngoại tuyến” nằm trong durable store/outbox, không chỉ RAM.
- [ ] Background transfer có mechanism Android/iOS thích hợp, không phụ thuộc một View.
- [ ] Không tự retry upload đã hoàn tất do response đến muộn.
- [ ] Ack theo revision; logout/account switch không rò dữ liệu của session cũ.
- [ ] UI phân biệt Loading/Offline/Pending/Synced/NotFound/AuthRequired/Conflict/Error.

**Kiểm thử**

- [ ] Android MockWebServer, iOS URLProtocol hoặc fake transport có 200/204/401/403/404/409/412/429/5xx.
- [ ] Có test invalid JSON, timeout, cancellation, redirect và rate limit.
- [ ] Có test Room/SwiftData/Core Data/file commit, outbox/retry và revision conflict.
- [ ] Có test backend contract/staging với tài khoản giả.
- [ ] Có test đổi mạng, offline, background, device constraints và process death đúng loại.
- [ ] Bản Release/TestFlight hoặc cấu hình tương đương được thử, không chỉ Preview.
- [ ] Không dùng credential production hoặc dữ liệu khách hàng thật trong fixture/log/screenshot.

## 30. Tổng kết

- **Android không bắt buộc dùng một HTTP client duy nhất**: OkHttp kiểm soát transport; Retrofit rất phù hợp cho REST APIs có kiểu và coroutines; Ktor phù hợp khi cần mô hình Kotlin-first/KMP; native API và Cronet có các use cases riêng.
- **iOS URLSession** là nền tảng cho request/download/upload, với `URLRequest`, `URLSessionConfiguration`, `HTTPURLResponse` và `async/await`. **HTTP error status không tự là Swift thrown error**, cần kiểm tra rõ.
- **Transport, HTTP và business error là những lớp khác nhau**. Mapping đúng giúp retry và UI trung thực.
- **Timeout/cancel không chứng minh server rollback**. Với POST/PUT/DELETE có side effect, idempotency và reconciliation quyết định tính đúng.
- **HTTPS/TLS, ATS, auth và host policy** phải được thiết kế từ đầu; tắt trust checks hoặc log token không phải cách debug chấp nhận được.
- **Caching và offline-first cần owner rõ**: HTTP cache giúp tiết kiệm bytes, repository + persistent outbox giữ cam kết dữ liệu, scheduler nền xử lý khi điều kiện OS cho phép.
- **Test không cần backend production**: MockWebServer và URLProtocol giúp kiểm soát status/response/cancellation; integration/staging/device tests kiểm tra thêm auth, persistence, radio và background.
- **Giải pháp đa nền tảng** có thể dùng chung DTO/logic HTTP, nhưng quyền, ATS, transfer nền và lifecycle vẫn là trách nhiệm của từng hệ điều hành.

Sử dụng HTTP đúng không chỉ là gọi một URL và parse JSON. Một ứng dụng mobile đáng tin phải **biết request nào cần hủy, thao tác nào phải được lưu bền vững, response nào thực sự chứng minh thành công và điều gì an toàn để retry**, kể cả khi mạng yếu hoặc app rời foreground.

## Tài liệu tham khảo chính thức

- Android Developers — [Connect to the network](https://developer.android.com/develop/connectivity/network-ops/connecting).
- Android Developers — [Network security configuration](https://developer.android.com/privacy-and-security/security-config).
- Android Developers — [Security tips](https://developer.android.com/privacy-and-security/security-tips).
- Android Developers — [Manage network usage](https://developer.android.com/develop/connectivity/network-ops/managing).
- Android Developers — [Monitor connectivity status and connection metering](https://developer.android.com/develop/connectivity/network-ops/reading-network-state).
- Android Developers — [Room persistence library](https://developer.android.com/training/data-storage/room).
- Android Developers — [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [WorkManager for persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Android Developers — [Local network permission](https://developer.android.com/privacy-and-security/local-network-permission).
- Square — [OkHttp documentation](https://square.github.io/okhttp/).
- Square — [OkHttp recipes](https://square.github.io/okhttp/recipes/).
- Square — [Retrofit documentation](https://square.github.io/retrofit/).
- Square — [MockWebServer project](https://github.com/square/okhttp/tree/master/mockwebserver).
- Ktor — [Creating and configuring an HTTP client](https://ktor.io/docs/client-create-and-configure.html).
- Ktor — [Client engines](https://ktor.io/docs/client-engines.html).
- Ktor — [Multiplatform client development](https://ktor.io/docs/client-create-multiplatform-application.html).
- Apple Developer — [URLSession](https://developer.apple.com/documentation/foundation/urlsession).
- Apple Developer — [URLRequest](https://developer.apple.com/documentation/foundation/urlrequest).
- Apple Developer — [URLSessionConfiguration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration).
- Apple Developer — [URL Loading System](https://developer.apple.com/documentation/foundation/url-loading-system).
- Apple Developer — [Fetching website data into memory](https://developer.apple.com/documentation/foundation/fetching-website-data-into-memory).
- Apple Developer — [Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
- Apple Developer — [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
- Apple Developer — [App Transport Security](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity).
- Apple Developer — [URLProtocol](https://developer.apple.com/documentation/foundation/urlprotocol).
- Apple Developer — [JSONDecoder](https://developer.apple.com/documentation/foundation/jsondecoder).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- IETF RFC Editor — [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html).
- IETF RFC Editor — [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html).
