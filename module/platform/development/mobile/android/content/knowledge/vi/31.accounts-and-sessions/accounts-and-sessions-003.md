# Làm mới phiên khi nhiều request cùng gặp thông tin xác thực hết hạn

## Mục tiêu học tập

Trong chương **Phiên và tài khoản** thuộc chương trình **Phát triển ứng dụng Android bằng Kotlin và Jetpack Compose**, bài này xử lý một tình huống thường gặp: màn hình Sổ tay đang gọi nhiều API Retrofit đồng thời; **access token hết hạn**, nên mọi request gần như cùng lúc nhận HTTP `401 Unauthorized`. Nếu mỗi request tự gọi API refresh token, ứng dụng có thể tạo “bão refresh”, làm vô hiệu refresh token xoay vòng, ghi đè phiên đăng nhập mới và buộc người dùng đăng nhập lại không cần thiết.

Sau bài học, bạn có thể:

1. Phân biệt access token, refresh token, phiên đăng nhập, HTTP `401`, `403` và lỗi mạng.
2. Giải thích nguyên tắc **single-flight**: nhiều request cùng nhận 401 từ token cũ nhưng **chỉ một request refresh** được gửi cho phiên đó.
3. Dùng `OkHttp Interceptor` để đính access token và `Authenticator` để xử lý challenge 401 có giới hạn.
4. Dùng `Mutex`, so sánh token đã gửi với token mới lưu và **atomic compare-and-set** khi refresh token bị xoay vòng.
5. Ràng buộc request bằng **accountId + sessionEpoch**, không cho 401/response của phiên cũ đổi token hoặc hiển thị dữ liệu tài khoản mới.
6. Xây dựng HTTP client riêng cho refresh endpoint, tránh đệ quy Authenticator và deadlock.
7. Phân biệt refresh thất bại tạm thời với `invalid_grant` có xác nhận; không tự xóa phiên do timeout/503.
8. Kết nối auth layer với Room/Flow, ViewModel, Jetpack Compose, WorkManager và chính sách dữ liệu ngoại tuyến.
9. Kiểm thử 3–20 request 401 đồng thời, token rotation, logout trong lúc refresh, auth retry loop và mất mạng.
10. Giải bài tập xác định số lần refresh, header HTTP và trạng thái token qua các mốc thời gian.

**Tình huống xuyên suốt:** ứng dụng Sổ tay có ba nguồn độc lập: `GET /v1/notes`, `GET /v1/recommendations`, `GET /v1/announcements`. Tài khoản A đang dùng access token `AT-1` đã hết hạn; refresh token `RT-1` còn hiệu lực. Cả ba API đều nhận 401. Trong khi hệ thống xác thực lại, người học vẫn có thể đọc ghi chú đã lưu Room ngoại tuyến theo chính sách tài khoản.

---

## 1. Vì sao nhiều request 401 lại gây lỗi?

### 1.1. Mẫu sai: mỗi nơi tự refresh

~~~kotlin
// SAI VỀ KIẾN TRÚC: mỗi Repository lại thực hiện điều này.
suspend fun fetchWithBadRetry(): List<Note> = try {
    api.getNotes()
} catch (error: HttpException) {
    if (error.code() == 401) {
        val tokens = authApi.refresh(refreshTokenStore.read())
        tokenStore.save(tokens)
        api.getNotes()
    } else {
        throw error
    }
}
~~~

Với ba API độc lập, ba `catch` có thể cùng đọc `RT-1` trước khi bất kỳ request refresh nào thành công.

~~~mermaid
sequenceDiagram
    participant N as Notes GET
    participant R as Recommendations GET
    participant A as Announcements GET
    participant Auth as Auth Server
    N->>Auth: Refresh RT-1
    R->>Auth: Refresh RT-1
    A->>Auth: Refresh RT-1
    Auth-->>N: AT-2, RT-2
    Auth-->>R: invalid_grant
    Auth-->>A: invalid_grant
    Note over Auth: Rotation làm RT-1 không còn dùng được
~~~

Tùy chính sách server, gọi lặp refresh token đã dùng có thể bị từ chối hoặc kích hoạt phát hiện reuse. Nếu các request lỗi đến muộn tự làm `clearSession()`, một request có thể xóa **cặp AT-2/RT-2 vừa được lưu thành công**.

### 1.2. Mẫu đúng: một lần refresh cho mỗi phiên/token cũ

~~~mermaid
sequenceDiagram
    participant N as Notes
    participant R as Recommendations
    participant A as Announcements
    participant Gate as Single-flight gate
    participant Auth as Auth Server
    N->>Gate: 401 từ AT-1
    R->>Gate: 401 từ AT-1
    A->>Gate: 401 từ AT-1
    Gate->>Auth: refresh(RT-1) một lần
    Auth-->>Gate: AT-2, RT-2
    Gate->>Gate: Atomic save cả cặp
    Gate-->>N: Retry với AT-2
    Gate-->>R: Retry với AT-2
    Gate-->>A: Retry với AT-2
~~~

Request đầu tiên vào cơ chế bảo vệ làm mới token. Các request sau **chờ** và **đọc lại session**. Nếu phát hiện token lưu hiện hành đã khác access token mà request vừa gửi, chúng **chỉ dùng token mới** để thử lại, không gọi refresh endpoint lần nữa.

### 1.3. Đừng đánh đồng các lỗi

| Sự kiện | Ý nghĩa có thể có | Hành động |
|---|---|---|
| Resource API `401` | Credential thiếu/hết hạn/bị từ chối | Xét refresh có giới hạn, theo contract |
| Resource API `403` | Thiếu quyền, policy từ chối | Không refresh mù |
| Resource API `429` | Rate limit | Backoff; xét Retry-After |
| Resource API `503` | Server tạm hỏng | Không xóa phiên |
| Refresh `invalid_grant` được xác nhận | Refresh credential không còn hiệu lực | Clear session **có điều kiện**; yêu cầu đăng nhập |
| Refresh `IOException`/timeout | Không rõ server đã xử lý hay chưa | Không khẳng định token invalid |
| Logout/đổi account | Phiên đã đổi | Loại kết quả refresh thuộc phiên cũ |
| API dùng token mới vẫn `401` | Lý do khác hoặc refresh không chữa được | Dừng theo retry limit |

**HTTP 401 không tự chứng minh access token đã hết hạn.** Backend có thể dùng mã lỗi `expired_token` hoặc challenge thích hợp để phân loại. Một hệ thống bảo mật tốt phải giới hạn refresh và tôn trọng quyền của server.

---

## 2. Phiên, tài khoản và các loại credential

### 2.1. Access và refresh token

**Access token** ngắn hạn được gửi cho resource server:

~~~http
GET /v1/notes HTTP/1.1
Authorization: Bearer AT-1
~~~

**Refresh token** chỉ gửi tới endpoint xác thực được cho phép để đổi credential:

~~~http
POST /oauth/token HTTP/1.1
Content-Type: application/json

{
  "grant_type": "refresh_token",
  "refresh_token": "RT-1"
}
~~~

Ví dụ chỉ minh họa contract. Một OAuth provider có thể yêu cầu `application/x-www-form-urlencoded`, PKCE cho login, redirect URI và các trường khác. Không giả định mọi backend đều dùng JSON này.

### 2.2. Session identity không phải access token

~~~kotlin
data class SessionTokens(
    val accountId: String,
    val epoch: Long,
    val accessToken: String,
    val refreshToken: String
)

data class AuthorizedRequestScope(
    val accountId: String,
    val epoch: Long
)

data class NewTokenPair(
    val accessToken: String,
    val refreshToken: String
)
~~~

- `accountId`: ID tài khoản để định danh cache/luồng thao tác.
- `epoch`: thế hệ phiên; **tăng khi logout/login/đổi tài khoản**.
- `accessToken`: credential gửi resource requests.
- `refreshToken`: credential để lấy cặp token mới, có thể bị rotate.
- `AuthorizedRequestScope`: metadata không chứa secret gắn với request khi gửi.

Với cùng tài khoản A, login lần mới vẫn nên có epoch mới để loại các response đến muộn từ phiên cũ. Không lấy access-token string làm định danh phiên vì server có thể thay token mà người dùng vẫn ở cùng session.

### 2.3. Kịch bản thay tài khoản giữa request

~~~text
T0: Session A, epoch 7: access=AT-A1
T1: GET /notes gửi AT-A1
T2: Người dùng logout A và login B, epoch 8
T3: GET A nhận 401
T4: Authenticator của GET A chạy
~~~

Ở T4, không được đọc refresh token hiện hành **của B** rồi áp nó vào request A. Ngay cả khi A logout rồi login lại A với epoch 9, request epoch 7 vẫn không được tự thao tác trên phiên mới.

---

## 3. Tách trách nhiệm đúng tầng ứng dụng Android

~~~mermaid
flowchart TD
    Compose[Compose] --> VM[ViewModel]
    VM --> Repo[Repositories]
    Repo --> Retrofit[Resource Retrofit]
    Retrofit --> Interceptor[Bearer Interceptor]
    Interceptor --> API[Resource API]
    API -->|401| Authenticator[OkHttp Authenticator]
    Authenticator --> Gate[SingleFlight Coordinator]
    Gate --> Store[(Secure Session Store)]
    Gate --> RefreshClient[Separate Refresh Client]
    RefreshClient --> AuthServer[Auth API]
    Store --> State[Session state Flow]
    State --> VM
    Repo --> Room[(Room cached data/outbox)]
    Worker[WorkManager Worker] --> Repo
    Room --> VM
~~~

| Thành phần | Trách nhiệm |
|---|---|
| `BearerInterceptor` | Chụp session hiện tại, gắn `Authorization` và account/epoch tag vào request bảo vệ |
| `RefreshingAuthenticator` | Chỉ xử lý 401 phù hợp, giới hạn số lượt retry |
| `SingleFlightRefreshCoordinator` | Mutex, kiểm tra token sau lock, refresh, CAS và epoch |
| `SecureSessionStore` | Snapshot token bền vững/bảo mật, cập nhật nguyên tử, session state |
| `RefreshTokenClient` | Endpoint refresh trên client riêng không có Authenticator phụ thuộc |
| `Repository` | Gọi API nghiệp vụ, map lỗi và cache dữ liệu đúng account |
| `ViewModel/Compose` | Hiển thị dữ liệu và trạng thái phiên; không giữ token |
| `WorkManager` | Chỉ dùng phiên phù hợp khi đồng bộ pending operations |

### 3.1. Interceptor khác Authenticator

- **Application interceptor** có thể thêm access token **trước khi** request gửi đi.
- **OkHttp Authenticator** có thể được gọi khi response đưa ra challenge, điển hình `401`, để trả về **Request mới** hoặc `null`.
- HTTP `403` thường là quyền từ chối, không phải tín hiệu “cứ refresh”.
- HTTP `407` thuộc proxy authentication, không phải auth của resource API trong bài.
- Lỗi timeout/TLS không biến thành 401 và không nên tự kích refresh.

Đặt refresh logic ở một coordinator chung của auth layer giúp mọi repository và worker dùng **cùng một quy trình**, thay vì mỗi API tự cập nhật token có thể ghi đè nhau.

---

## 4. Bất biến thiết kế

### 4.1. An toàn trước khi tối ưu

1. **Một refresh** cho các request cùng phiên có token cũ.
2. Sau khi lấy lock, request **đọc lại token hiện hành**.
3. Không ghi token của phiên cũ lên phiên mới.
4. Access/refresh token mới được lưu **cùng một thao tác commit**.
5. Retry request chỉ với bearer token mới, không thay URI/body nghiệp vụ.
6. Có **giới hạn** số lượt 401 → Authenticator, tránh vòng lặp.
7. Lỗi refresh mạng tạm thời **không clear session**.
8. Lỗi `invalid_grant` chỉ clear session **nếu snapshot bị lỗi vẫn là session hiện hành**.
9. Không log credential hoặc đặt token vào `SavedStateHandle`/`WorkManager.Data`.
10. Data Room và result của request cũ chỉ ghi đúng account/epoch.
11. Backend kiểm tra quyền thật; account scope ở client không thay thế authorization.
12. Token rotation qua nhiều **Android processes** cần cơ chế đồng bộ vượt khỏi một Mutex trong RAM.

### 4.2. Ma trận số lần refresh

| Trường hợp độc lập | Refresh requests kỳ vọng |
|---|---:|
| 3 GET cùng A/7/AT-1, cùng 401 | **1** |
| 20 GET cùng A/7/AT-1, cùng 401 | **1** |
| Token AT-2 đã lưu, một response 401 của AT-1 về muộn | **0 thêm** |
| AT-2 hết hạn lần sau, được challenge mới | 1 lần mới |
| A/7 401 sau khi login B/8 | **0** |
| A/7 401 sau khi logout/login lại A/9 | **0** với phiên A/7 |
| API trả `403` | **0** |
| API retry dùng AT-2 vẫn 401 | Dừng theo giới hạn; không refresh vô hạn |
| Refresh lỗi mạng/503 | Không xóa token; thử lại theo chính sách, tránh bão |
| Refresh trả invalid_grant đáng tin | Clear phiên cũ có điều kiện, không thử lặp vô hạn |

Mỗi dòng là một bài test độc lập, **không cộng các con số** như thể chúng là một timeline.

---

## 5. Token store cần atomic compare-and-set

### 5.1. Giao diện lưu session

~~~kotlin
interface SecureSessionStore {
    suspend fun read(): SessionTokens?

    // Chỉ ghi cặp token mới nếu session chưa đổi kể từ
    // khi refresh bắt đầu. Atomic ở tầng persistence.
    suspend fun replaceIfUnchanged(
        expected: SessionTokens,
        newTokens: NewTokenPair
    ): Boolean

    // Chỉ clear snapshot bị server xác nhận invalid,
    // tuyệt đối không xóa session mới của người dùng.
    suspend fun clearIfUnchanged(
        expected: SessionTokens
    ): Boolean
}
~~~

### 5.2. Tại sao phải so sánh lại?

~~~text
T0: Coordinator đọc A/epoch7/AT-1/RT-1.
T1: HTTP refresh(RT-1) đang bay.
T2: Người dùng logout A, login B/epoch8.
T3: HTTP refresh cũ trả AT-A2/RT-A2.
T4: Không được ghi cặp A mới lên session B.
~~~

`replaceIfUnchanged(expected=A/7/AT-1/RT-1)` phải thất bại nếu snapshot hiện hành đã là B/8. Với cùng A logout rồi login lại A/9, phép kiểm tra epoch cũng ngăn revive session cũ.

### 5.3. Không lưu access và refresh theo hai transaction

Sai:

~~~kotlin
tokenStore.saveAccessToken("AT-2")
tokenStore.saveRefreshToken("RT-2")
~~~

Nếu process chết giữa hai lời gọi, access token mới đi cùng refresh token cũ có thể đã bị server vô hiệu. Token pair cần được cập nhật **nguyên tử** theo hợp đồng store.

Với DataStore có thể sử dụng `updateData`/serializer và biểu diễn hai token trong **cùng một record**, với compare-and-set bên trong transaction cập nhật. `DataStore` mặc định **không tự mã hóa mọi credential**; cần có giải pháp bảo vệ dữ liệu bí mật phù hợp threat model, Android Keystore/secure storage và chính sách backup.

~~~kotlin
// PSEUDOCODE của tầng store, không phải DataStore API.
suspend fun replaceIfUnchanged(
    expected: SessionTokens,
    newTokens: NewTokenPair
): Boolean = secureStore.updateAtomically { current ->
    if (current != expected) {
        current to false
    } else {
        expected.copy(
            accessToken = newTokens.accessToken,
            refreshToken = newTokens.refreshToken
        ) to true
    }
}
~~~

Không gọi `secureStore.updateAtomically` như một API Kotlin có sẵn; đây là abstraction về yêu cầu **atomic conditional update**. Implementation thật phải hỗ trợ quyền truy cập nhất quán giữa các luồng và có kế hoạch nhiều process nếu ứng dụng dùng nhiều Android process.

### 5.4. Bảo vệ secret

- Resource/refresh endpoints dùng HTTPS; không gửi bearer token qua URL.
- Không đặt `Authorization` vào OkHttp logging level BODY hoặc log HTTP response chứa token.
- Không lưu token vào Room ghi chú, Compose `rememberSaveable`, analytics, clipboard hoặc WorkManager `Data`.
- Không tạo snapshot debug làm lộ access/refresh tokens.
- Token store cần chính sách xóa khi logout, rotation, khôi phục backup và khóa mã hóa.
- Nếu cần dùng ID tài khoản trong tag/cache, ưu tiên ID opaque, không phải email.

---

## 6. Refresh phải dùng một HTTP client riêng

### 6.1. Hai đường HTTP

~~~text
Protected Retrofit/OkHttp:
    BearerInterceptor
    RefreshingAuthenticator
    GET /v1/notes, /recommendations, ...

Refresh Retrofit/OkHttp:
    Không BearerInterceptor của resource
    Không RefreshingAuthenticator của resource
    POST /oauth/token
    Timeout hữu hạn, logging đã redacted
~~~

Nếu refresh endpoint nhận 401 và chính Authenticator lại dùng **cùng HTTP client**, có thể tạo vòng lặp:

~~~text
Resource GET -> 401
Authenticator -> Refresh POST -> 401
Authenticator -> Refresh POST -> 401 ...
~~~

Hoặc deadlock nếu refresh client tự cần vào một lock đang được giữ bởi request gốc.

### 6.2. Retrofit endpoint minh họa

~~~kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.POST

data class RefreshTokenBody(
    val grant_type: String = "refresh_token",
    val refresh_token: String
)

data class RefreshTokenResponse(
    val access_token: String,
    val refresh_token: String
)

interface SessionRefreshApi {
    @POST("oauth/token")
    suspend fun refresh(
        @Body body: RefreshTokenBody
    ): Response<RefreshTokenResponse>
}
~~~

Tên path/trường phụ thuộc backend; một số provider yêu cầu form encoding, không phải JSON. Các đoạn minh họa cần tương thích converter và OAuth contract thực của dự án.

### 6.3. Biểu diễn kết quả refresh có phân loại

~~~kotlin
sealed interface RefreshAttempt {
    data class NewTokens(
        val pair: NewTokenPair
    ) : RefreshAttempt

    data object InvalidGrant : RefreshAttempt

    data class TemporaryFailure(
        val reason: String
    ) : RefreshAttempt
}

interface RefreshTokenClient {
    suspend fun refresh(refreshToken: String): RefreshAttempt
}
~~~

### 6.4. Adapter Retrofit không xóa session chỉ vì HTTP 400

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.CancellationException

class RetrofitRefreshTokenClient(
    private val api: SessionRefreshApi
) : RefreshTokenClient {

    override suspend fun refresh(
        refreshToken: String
    ): RefreshAttempt {
        return try {
            val response = api.refresh(
                RefreshTokenBody(refresh_token = refreshToken)
            )

            if (response.isSuccessful) {
                val body = response.body()
                when {
                    body == null -> RefreshAttempt.TemporaryFailure(
                        "EMPTY_REFRESH_BODY"
                    )
                    body.access_token.isBlank() ||
                        body.refresh_token.isBlank() ->
                        RefreshAttempt.TemporaryFailure(
                            "INVALID_REFRESH_RESPONSE"
                        )
                    else -> RefreshAttempt.NewTokens(
                        NewTokenPair(
                            accessToken = body.access_token,
                            refreshToken = body.refresh_token
                        )
                    )
                }
            } else {
                when (response.code()) {
                    400, 401 -> {
                        // Chỉ InvalidGrant khi error body xác nhận
                        // error.code == "invalid_grant".
                        RefreshAttempt.TemporaryFailure(
                            "AUTH_ERROR_NEEDS_CLASSIFICATION"
                        )
                    }
                    429 -> RefreshAttempt.TemporaryFailure(
                        "RATE_LIMIT"
                    )
                    in 500..599 -> RefreshAttempt.TemporaryFailure(
                        "SERVER_UNAVAILABLE"
                    )
                    else -> RefreshAttempt.TemporaryFailure(
                        "OTHER_REFRESH_FAILURE"
                    )
                }
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (io: IOException) {
            RefreshAttempt.TemporaryFailure("NETWORK")
        }
    }
}
~~~

**Tại sao không lập tức trả `InvalidGrant` cho mọi 400/401?** Một response lỗi khác có thể do thiếu tham số, proxy hoặc provider đang lỗi. Production cần parse error body có schema của auth provider:

~~~kotlin
// PSEUDOCODE theo contract backend:
val error = decodeOAuthError(response.errorBody())
if (
    response.code() in listOf(400, 401) &&
    error.code == "invalid_grant"
) {
    return RefreshAttempt.InvalidGrant
}
~~~

`decodeOAuthError` là helper cần tự triển khai, **không phải API mặc định của Retrofit**. Khi đã xác nhận invalid_grant, coordinator mới cân nhắc clear session theo snapshot. Với HTTP 503, 429 hoặc timeout, giữ token và cung cấp thông báo/scheduling retry phù hợp.

---

## 7. Single-flight coordinator dùng Mutex

### 7.1. Thuật toán

~~~kotlin
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import android.os.SystemClock

class SingleFlightRefreshCoordinator(
    private val sessions: SecureSessionStore,
    private val refreshClient: RefreshTokenClient,
    private val mutex: Mutex = Mutex(),
    private val elapsedMs: () -> Long = {
        SystemClock.elapsedRealtime()
    }
) {
    private data class Cooldown(
        val accountId: String,
        val epoch: Long,
        val accessToken: String,
        val untilElapsedMs: Long
    )

    // Cooldown trong RAM khi refresh gặp lỗi tạm thời.
    private var cooldown: Cooldown? = null

    suspend fun tokenAfterUnauthorized(
        scope: AuthorizedRequestScope,
        authorizationSent: String
    ): String? = mutex.withLock {
        val current = sessions.read()
            ?: return@withLock null

        if (
            current.accountId != scope.accountId ||
            current.epoch != scope.epoch
        ) {
            // 401 từ session cũ; không đổi phiên mới.
            return@withLock null
        }

        val authorizationNow =
            "Bearer ${current.accessToken}"

        if (authorizationNow != authorizationSent) {
            // Request khác đã lưu token mới.
            // Không refresh lại, chỉ dùng access mới.
            return@withLock current.accessToken
        }

        val blocked = cooldown
        if (
            blocked != null &&
            blocked.accountId == current.accountId &&
            blocked.epoch == current.epoch &&
            blocked.accessToken == current.accessToken &&
            elapsedMs() < blocked.untilElapsedMs
        ) {
            return@withLock null
        }

        when (
            val outcome = refreshClient.refresh(
                current.refreshToken
            )
        ) {
            is RefreshAttempt.NewTokens -> {
                val saved = sessions.replaceIfUnchanged(
                    expected = current,
                    newTokens = outcome.pair
                )

                if (!saved) {
                    // Logout/đổi account trong lúc HTTP bay.
                    return@withLock null
                }

                cooldown = null
                outcome.pair.accessToken
            }

            RefreshAttempt.InvalidGrant -> {
                cooldown = null
                sessions.clearIfUnchanged(current)
                null
            }

            is RefreshAttempt.TemporaryFailure -> {
                // Không để nhiều request 401 lần lượt refresh
                // cùng token cũ ngay sau lỗi mạng/503.
                cooldown = Cooldown(
                    accountId = current.accountId,
                    epoch = current.epoch,
                    accessToken = current.accessToken,
                    untilElapsedMs = elapsedMs() + 20_000L
                )
                null
            }
        }
    }
}
~~~

### 7.2. Đọc lại trong mutex tạo sự khác biệt

~~~text
T0  Notes, Recommendations, Announcements cùng gửi AT-1.
T1  Notes vào Mutex, đọc AT-1 và refresh(RT-1).
T2  Hai request khác nhận 401 và chờ Mutex.
T3  Refresh thành công, Notes lưu AT-2/RT-2.
T4  Recommendations vào Mutex, đọc AT-2.
    Token đã gửi = Bearer AT-1, hiện tại = Bearer AT-2.
    => Reuse AT-2, KHÔNG refresh.
T5  Announcements vào Mutex, tương tự reuse AT-2.
T6  Ba GET thử lại với Authorization Bearer AT-2.
~~~

**Một refresh** và ba GET retry là hoàn toàn bình thường. Single-flight chỉ điều tiết **refresh token endpoint**, không thay thế việc mỗi resource request có response riêng.

### 7.3. Singleton trong process, không phải mutex per call

Sai:

~~~kotlin
// Sai: tạo Mutex mới cho mỗi request/repository.
fun newCoordinatorEveryTime() =
    SingleFlightRefreshCoordinator(
        sessions,
        refreshClient,
        Mutex()
    )
~~~

Với DI, coordinator nên được chia sẻ bởi các API bảo vệ của một session (ví dụ singleton process). Khi app nhiều process, `Mutex` không bảo vệ được các process khác; cần điều phối liên process hoặc một process duy nhất được phép refresh.

### 7.4. Giữ lock trong HTTP: lợi và hại

Cách trên giữ lock suốt refresh HTTP và persistence: đơn giản, tránh hai request đồng thời dùng RT-1, dễ test. Nhưng request refresh chậm sẽ khiến nhiều caller chờ. Cần timeout mạng hợp lý, không refresh trên main thread, và chú ý giới hạn thread OkHttp. Một thiết kế nâng cao có thể dùng shared `Deferred`/in-flight task để các caller chờ cùng kết quả, nhưng vẫn phải giải quyết **token CAS và session epoch** như trên.

`runCatching` bọc coroutine refresh mà không xử lý riêng `CancellationException` có thể biến hành vi hủy thành lỗi phiên. Với coroutines, ném tiếp cancellation như adapter ví dụ.

---

## 8. OkHttp Interceptor: gắn access token và session scope

### 8.1. Đính token từ cùng một snapshot

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import okhttp3.Interceptor
import okhttp3.Response

class BearerSessionInterceptor(
    private val sessions: SecureSessionStore
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val snapshot = runBlocking(Dispatchers.IO) {
            sessions.read()
        }

        val builder = chain.request().newBuilder()
        if (snapshot == null) {
            builder.removeHeader("Authorization")
        } else {
            builder.tag(
                AuthorizedRequestScope::class.java,
                AuthorizedRequestScope(
                    accountId = snapshot.accountId,
                    epoch = snapshot.epoch
                )
            )
            builder.header(
                "Authorization",
                "Bearer ${snapshot.accessToken}"
            )
        }

        return chain.proceed(builder.build())
    }
}
~~~

**Vì sao chụp cùng snapshot?** Nếu header `Bearer AT-A1` lại đi kèm tag account B do đọc các nguồn khác thời điểm, Authenticator không thể biết request thuộc session nào. Tại interceptor, account/epoch và token được lấy từ **một session record**.

### 8.2. Không làm refresh vô điều kiện trong interceptor

~~~kotlin
// SAI: mỗi HTTP call lại làm mới credential.
override fun intercept(chain: Interceptor.Chain): Response {
    val pair = refreshTokenNow()
    return chain.proceed(
        chain.request().newBuilder()
            .header("Authorization", "Bearer ${pair.accessToken}")
            .build()
    )
}
~~~

Hành vi này khiến mọi API phụ thuộc một request refresh và tăng nguy cơ refresh token rotation race. Nếu muốn refresh trước expiry, phải dùng **cùng coordinator** với reactive refresh, không tạo một đường làm mới riêng.

### 8.3. Lưu ý về runBlocking

`Interceptor.intercept` là hàm đồng bộ; ví dụ sử dụng `runBlocking(Dispatchers.IO)` để đọc session store có API suspend. Nó sẽ **chặn thread đang thực thi HTTP call** trong thời gian đọc. Không gọi `OkHttpCall.execute()` trên main thread. Trong app production, có thể duy trì một snapshot in-memory thread-safe được đồng bộ với secure store để giảm I/O, nhưng không được để snapshot lệch khi logout/rotation hoặc đa process.

### 8.4. Không có session thì không refresh

Khi `sessions.read() == null`, interceptor bỏ header. Protected API có thể trả 401, nhưng không có `AuthorizedRequestScope` hoặc access token đã gửi nên Authenticator phải **trả null**; UI chuyển sang trạng thái yêu cầu đăng nhập theo session layer. Không tự lấy credential của tài khoản đã logout.

---

## 9. OkHttp Authenticator: một lượt retry có giới hạn

### 9.1. Đếm các response follow-up

~~~kotlin
import okhttp3.Response

fun responseCount(response: Response): Int {
    var count = 1
    var current = response.priorResponse

    while (current != null) {
        count += 1
        current = current.priorResponse
    }

    return count
}
~~~

`priorResponse` có thể bao gồm redirect và những HTTP follow-up khác. Đếm cả chain là chính sách **bảo thủ** nhằm chặn vòng lặp, nhưng app có redirect/phức tạp cần test và có thể đếm riêng auth challenges theo protocol.

### 9.2. Authenticator dùng coordinator chung

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import okhttp3.Authenticator
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route

class RefreshingAuthenticator(
    private val coordinator: SingleFlightRefreshCoordinator
) : Authenticator {

    override fun authenticate(
        route: Route?,
        response: Response
    ): Request? {
        if (response.code != 401) return null
        if (responseCount(response) >= 2) return null

        val original = response.request
        val scope = original.tag(
            AuthorizedRequestScope::class.java
        ) ?: return null

        val headerSent = original.header("Authorization")
            ?: return null

        val freshToken = runBlocking(Dispatchers.IO) {
            coordinator.tokenAfterUnauthorized(
                scope = scope,
                authorizationSent = headerSent
            )
        } ?: return null

        val nextAuthorization = "Bearer $freshToken"

        if (nextAuthorization == headerSent) return null

        return original.newBuilder()
            .header("Authorization", nextAuthorization)
            .build()
    }
}
~~~

**Diễn biến:**

1. Request A/epoch7 mang AT-1 và tag đúng scope.
2. Resource server trả HTTP 401.
3. Authenticator xác nhận đây là lần thử đầu.
4. Coordinator có thể refresh RT-1 **một lần** hoặc reuse token AT-2 mà request khác đã lưu.
5. Authenticator tạo follow-up từ **request gốc** với Authorization mới.
6. Nếu lần follow-up vẫn 401, dừng, không lặp vô hạn.

Không đặt URL/path/body mới vào Authenticator: nó đang trả một **phiên bản xác thực lại của request gốc**, không phải tự khởi tạo thao tác nghiệp vụ khác.

### 9.3. Body của HTTP request có thể không replayable

Với GET, retry bằng Authorization mới thường trực tiếp. Với POST/PUT có body stream one-shot, body có thể không phát lại được; với endpoint side effect, gửi lại có thể tạo bản ghi trùng nếu server xử lý mutation trước khi trả response sai contract.

Vì vậy:

- Protected endpoint nên xác thực **trước** khi ghi state.
- Request body cần replayable nếu cho phép automatic follow-up.
- Các mutation quan trọng cần `operationId`/Idempotency-Key/outbox và server deduplication theo hợp đồng.
- Nếu response mạng mơ hồ không chắc đã commit, không chỉ dựa vào Authenticator để bảo đảm exactly-once effect.
- Không xóa thay đổi offline trong Room khi request cuối cùng trả 401.

### 9.4. Threading và timeout của Authenticator

`Authenticator.authenticate` là API đồng bộ, nên ví dụ dùng `runBlocking` trên thread xử lý HTTP. Điều kiện triển khai:

- Dùng **refresh client khác** với dispatcher/connection pool và interceptor chain không gọi lại cùng Authenticator.
- Thiết lập HTTP connect/read/call timeout hợp lý để tránh giữ lock vô hạn.
- Không dùng blocking refresh trên Main hoặc trong thân Composable.
- Đảm bảo network call không vô tình khởi chạy trên dispatcher bị bão resource request gây deadlock.
- Khi store/refresh lỗi tạm, không tự clear session; tầng request nhận 401 cuối và phân loại tình trạng auth theo state riêng.
- Có thể nâng cấp sang shared in-flight Deferred/queue để giảm thread blocking, nhưng vẫn phải giữ session CAS/epoch.

---

## 10. Wiring Retrofit/OkHttp không tạo dependency cycle

### 10.1. Sơ đồ hai client

~~~text
SecureSessionStore
    ├─ BearerSessionInterceptor
    └─ SingleFlightRefreshCoordinator
            └─ RefreshTokenClient
                    └─ Refresh Retrofit
                            └─ Refresh OkHttp (NO auth)

Protected Retrofit (Notes, Recommendations, Announcements)
    └─ Protected OkHttp
            ├─ BearerSessionInterceptor
            └─ RefreshingAuthenticator(coordinator)
~~~

**Không** tạo RefreshTokenClient từ chính Protected Retrofit có Authenticator phụ thuộc vào RefreshTokenClient. Nếu refresh endpoint tự gặp 401 và đi vào cùng Authenticator/mutex, hệ thống có thể deadlock hoặc refresh lặp vô hạn.

### 10.2. Ví dụ kết nối phụ thuộc

~~~kotlin
import okhttp3.Authenticator
import okhttp3.OkHttpClient
import retrofit2.Retrofit

// authBaseUrl, resourceBaseUrl, jsonConverterFactory,
// secureStore do DI/environment cung cấp.
val refreshOkHttp = OkHttpClient.Builder()
    .authenticator(Authenticator.NONE)
    .build()

val refreshRetrofit = Retrofit.Builder()
    .baseUrl(authBaseUrl)
    .client(refreshOkHttp)
    .addConverterFactory(jsonConverterFactory)
    .build()

val refreshClient = RetrofitRefreshTokenClient(
    refreshRetrofit.create(SessionRefreshApi::class.java)
)

val coordinator = SingleFlightRefreshCoordinator(
    sessions = secureStore,
    refreshClient = refreshClient
)

val protectedOkHttp = OkHttpClient.Builder()
    .addInterceptor(BearerSessionInterceptor(secureStore))
    .authenticator(RefreshingAuthenticator(coordinator))
    .build()

val resourceRetrofit = Retrofit.Builder()
    .baseUrl(resourceBaseUrl)
    .client(protectedOkHttp)
    .addConverterFactory(jsonConverterFactory)
    .build()
~~~

Ví dụ chỉ minh họa wiring; các URL/converter/store và dependency version phải đến từ cấu hình hợp lệ của app. Không chứa credential/endpoint thực. Tất cả protected repositories cần chia sẻ **cùng coordinator**; tạo client và mutex mới cho mỗi call vẫn gây bão refresh.

### 10.3. Redact logs ở cả hai client

~~~kotlin
// Với HttpLoggingInterceptor nếu dùng:
loggingInterceptor.redactHeader("Authorization")
loggingInterceptor.redactHeader("Cookie")
~~~

Redact header **không che refresh token nằm trong JSON request/response body**. Đối với refresh endpoint, đừng bật body logging, hoặc áp dụng redaction thật sự. Không gửi bearer/refresh token vào Crashlytics, analytics, Room hoặc WorkManager.Data. Log metadata an toàn như loại lỗi/latency/count, không nội dung credential.

---

## 11. Trường hợp refresh lỗi: tránh bão yêu cầu nối tiếp

### 11.1. Mutex thuần túy chưa đủ khi refresh lỗi

~~~text
20 resource requests dùng AT-1 cùng nhận 401.

Request #1 vào mutex, refresh RT-1 -> 503.
Request #2 vào mutex, token vẫn AT-1, refresh -> 503.
Request #3 vào mutex, token vẫn AT-1, refresh -> 503.
...
~~~

Mutex tránh **đồng thời**, nhưng nếu không có cơ chế **negative cache/cooldown**, 20 request có thể refresh **lần lượt** cùng token lỗi. Do đó coordinator phần 7 lưu cooldown sau lỗi tạm thời theo account/epoch/access token.

### 11.2. Cooldown theo session/token cũ

~~~text
Refresh(A/epoch7, AT-1) -> TemporaryFailure
    -> Ghi cooldown đến elapsedMs + 20_000
    -> Trong thời gian đó, request khác cùng AT-1 trả null
    -> Không xóa token/session

Nếu user logout/login B/epoch8:
    -> Cooldown A/7 không áp dụng cho B/8.
Nếu refresh thành công:
    -> Clear cooldown.
~~~

Giá trị **20 giây chỉ là minh họa**; cần backoff/jitter, `Retry-After` nếu API có, và bảo đảm clock dùng để đo khoảng thời gian là monotonic (`SystemClock.elapsedRealtime()`) thay vì dựa hoàn toàn vào đồng hồ tường có thể bị người dùng chỉnh.

### 11.3. Authenticator trả null không đồng nghĩa phiên bị xóa

`Authenticator.authenticate(...) == null` chỉ có nghĩa **OkHttp không thực hiện follow-up authentication**. Những tình huống khác nhau:

- `InvalidGrant` đã được xác minh và `clearIfUnchanged` thành công → **SignedOut/NeedsLogin**.
- Refresh gặp `IOException`/503 và cooldown đang hoạt động → **TemporaryAuthProblem**, session vẫn còn.
- 401 tiếp tục xảy ra sau một retry → lỗi cuối cùng của resource, cần phân loại.
- Request thuộc phiên A đã logout → không dùng token phiên B, có thể bỏ kết quả cũ.

**Không** viết `catch(HttpException(401)) { store.clearAll() }` ở mỗi repository. Hành vi đó phá cơ chế phân loại lỗi và có thể xóa phiên mới.

### 11.4. Retry policy

| Sự kiện | Xử lý |
|---|---|
| Resource 401 từ AT-1, refresh thành công | Thử lại đúng request một lần với AT-2 |
| Resource 401 đến muộn từ AT-1 khi AT-2 đã lưu | Dùng AT-2, không refresh thêm |
| Resource retry bằng AT-2 vẫn 401 | Dừng theo limit, log lỗi không chứa secret |
| Refresh timeout/503 | Giữ session, cooldown/backoff |
| Refresh 429 | Tôn trọng Retry-After, không spam |
| Refresh invalid_grant xác nhận | Clear đúng snapshot, yêu cầu login |
| Resource 403 | Giải thích quyền, không dùng refresh như 401 |
| Logout trong lúc refresh | Không áp token phiên cũ vào phiên mới |
| Chưa đăng nhập | Không tự refresh bằng token cũ |

Nếu backend cung cấp `WWW-Authenticate`/error code như `invalid_token`, có thể chỉ refresh theo điều kiện hợp đồng. Đừng parse lỗi một cách mơ hồ rồi làm token rotation lặp lại.

---

## 12. Refresh-token rotation và cửa sổ mất phản hồi

### 12.1. Single-flight không thể loại bỏ mọi sự cố crash

Ngay cả khi client dùng Mutex và lưu token nguyên tử, vẫn có cửa sổ giữa **transaction của auth server** và **transaction của Android storage**:

~~~text
T0  Client đang lưu AT-1, RT-1.
T1  Auth server nhận refresh(RT-1).
T2  Server rotate thành AT-2, RT-2, vô hiệu RT-1.
T3  Android process bị hủy trước khi ghi cặp AT-2/RT-2.
T4  Ứng dụng mở lại; local storage vẫn chỉ có RT-1.
~~~

Client **không thể tái tạo RT-2** nếu response chưa được nhận/lưu. Đây không phải lỗi của Kotlin Mutex; đó là ranh giới giao dịch hai hệ thống độc lập. Khi RT-1 đã bị vô hiệu, retry có thể thất bại hoặc kích hoạt phát hiện reuse của provider.

### 12.2. Những cơ chế cần thống nhất với backend

Tùy rủi ro bảo mật, backend có thể hỗ trợ:

- Rotation có **grace window hạn chế** theo chính sách provider, tránh race hợp lệ mà vẫn chống token replay.
- Idempotency/request ID cho lần refresh nếu server hỗ trợ, có cơ chế truy xuất kết quả trước đó an toàn.
- Kiểm tra server-side session family và chính sách xử lý một refresh result bị mất.
- Cho người dùng đăng nhập lại khi không thể khôi phục mà vẫn giữ an toàn.
- Thu hồi token family sau logout theo giao thức chính thức.

**Không tự mặc định “cứ gửi lại RT-1 là sẽ có AT-2”**: một số provider chặn reuse và thu hồi cả phiên khi refresh token đã dùng lại. Tầng auth client phải được thiết kế theo contract provider, không lách cơ chế bảo mật bằng retry vô hạn.

### 12.3. Token response của A về sau logout

~~~text
T0: A/epoch7 đang refresh RT-A1.
T1: Người dùng logout A, login B/epoch8.
T2: Auth server trả AT-A2/RT-A2.
T3: replaceIfUnchanged(expected=A/7/AT-A1/RT-A1) -> false.
T4: B/epoch8 giữ nguyên token.
~~~

Không nên “để dành” token A mới để ghi lên session B. Tùy backend, logout có thể cần revoke credential cũ nhưng không tự làm một request refresh khác để bù đắp. Auth lifecycle và account data retention là quyết định riêng của hệ thống.

### 12.4. Proactive refresh không thay thế xử lý 401

Nếu access token có `expiresAt`, app có thể refresh sớm một khoảng đệm để giảm 401:

~~~text
expiresAt - now <= safetyWindow
    → xét refresh qua coordinator chung
~~~

Nhưng đồng hồ máy có thể sai; server có thể revoke token trước hạn; một request vẫn có thể nhận 401. **Cả proactive và reactive refresh phải chia sẻ lock/flight và CAS**, không tạo hai bộ xoay refresh token khác nhau. Không dùng riêng `JWT exp` do client đọc để kết luận quyền truy cập đã được server chấp nhận.

---

## 13. Room, ViewModel và Compose: không để lỗi auth xóa cache

### 13.1. UI vẫn có thể dùng dữ liệu đã lưu hợp lệ

~~~text
Room: Có 12 ghi chú local thuộc A.
Notes GET: 401, Authenticator đang refresh.
Recommendations GET: 401, đang chờ.
Announcements GET: 401, đang chờ.

Giao diện:
  - Tiếp tục hiển thị notes đã được phép đọc từ Room.
  - Gợi ý/thông báo có Loading hoặc lỗi cục bộ.
  - Không biến 401 thành "Danh sách trống".
  - Không xóa database để chữa lỗi phiên.
~~~

**Lỗi xác thực không phải lỗi schema Room**. Không gọi `clearAllTables()` hoặc `deleteDatabase()` khi access token hết hạn. Nếu user logout, chính sách bảo mật thiết bị dùng chung có thể yêu cầu ẩn/xóa cache thuộc account đó; hành vi ấy cần thiết kế rõ, **không được đồng nhất** với một lần refresh tạm thất bại.

### 13.2. Account-scoped Room cache

~~~kotlin
import androidx.room.Entity

@Entity(
    tableName = "cached_notes",
    primaryKeys = ["accountId", "noteId"]
)
data class CachedNoteEntity(
    val accountId: String,
    val noteId: Long,
    val title: String
)
~~~

Nếu A và B có cùng noteId 42, chúng là hai hàng. Khi request của A nhận response **sau khi user chuyển sang B**, repository không được lấy `currentAccount=B` để ghi response A vào Room B. Ghi/đọc theo scope của request và kiểm tra epoch tại transaction.

Với Paging 3, tạo `Pager`/`RemoteMediator` theo account và query; khi account/epoch đổi, thay thế generation (ví dụ `flatMapLatest`), hủy request cũ và xác minh epoch trước khi commit cache. Phải bảo vệ cả **read model trên UI** để dữ liệu của A không hiển thị khi user đã chuyển B.

### 13.3. State đưa lên UI không chứa credential

~~~kotlin
sealed interface SessionUiState {
    data object SignedOut : SessionUiState

    data class SignedIn(
        val accountId: String
    ) : SessionUiState

    data class TemporaryAuthProblem(
        val accountId: String,
        val reasonCode: String
    ) : SessionUiState
}
~~~

Đây là **model UI**, không chứa AT/RT. Tầng coordinator/session repository nên có event/state riêng báo rằng lần refresh thất bại tạm thời, bởi khi Authenticator trả null, một HTTP 401 cuối **không đủ** để phân biệt SignedOut với TemporaryAuthProblem. Ở phiên bản thực, lý do hiển thị nên là enum/mã tài nguyên, không dùng exception thô chứa URL/secret.

### 13.4. Ví dụ Compose thông báo tình trạng

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun SessionNotice(
    state: SessionUiState,
    onSignIn: () -> Unit,
    onRetryOnline: () -> Unit
) {
    Column {
        when (state) {
            SessionUiState.SignedOut -> {
                Text("Cần đăng nhập để truy cập tính năng trực tuyến.")
                Button(onClick = onSignIn) {
                    Text("Đăng nhập")
                }
            }
            is SessionUiState.SignedIn -> {
                Text("Phiên đăng nhập đang hoạt động.")
            }
            is SessionUiState.TemporaryAuthProblem -> {
                Text(
                    "Chưa thể làm mới phiên. " +
                        "Ghi chú đã lưu trên máy vẫn có thể đọc."
                )
                Button(onClick = onRetryOnline) {
                    Text("Thử kết nối lại")
                }
            }
        }
    }
}
~~~

Đây là ví dụ hiển thị; app thật cần `strings.xml`, TalkBack, test font scale và retry button tôn trọng cooldown/backoff. **Không gọi refresh token trong thân Composable** vì một lần recompose không phải một yêu cầu người dùng cần refresh.

### 13.5. Bảo vệ thời điểm gửi, không chỉ lúc nhận response

Interceptor chụp session tại **thời điểm request thực thi**, nhưng request nghiệp vụ có thể được tạo từ ViewModel A rồi mới bắt đầu network **sau khi** user login B. Khi request đó phải thuộc account A:

1. Repository giữ `expectedScope=(A,epoch7)` ngay từ lúc user action/worker operation được tạo.
2. Trước khi gọi API, so sánh session hiện hành với expectedScope.
3. Không tự gắn token B vào một operation account A chỉ vì B đang đăng nhập.
4. Nếu scope thay đổi khi HTTP bay, kiểm tra lại trước khi ghi Room/ACK.
5. Authenticator vẫn dùng tag gắn với token thực tế đã gửi; không tự biến scope A thành B.

**Không chỉ dựa vào interceptor** để bảo đảm một thao tác được khởi tạo cho A không vô tình chạy bằng token B khi nó chờ lâu trong hàng đợi.

---

## 14. WorkManager và hàng đợi đồng bộ thuộc đúng account

### 14.1. Worker chạy không cùng lúc với màn hình

~~~text
Room outbox: account A, note 42, operation op-42-6.
WorkManager wake-up sau khi có mạng.

Worker:
  expectedAccount = A
  session = current snapshot
  if session == null hoặc session.accountId != A:
      PAUSE / retry theo policy, KHÔNG gửi bằng token B
  else:
      send request với session A/epoch hiện hành
      nếu resource 401 -> Authenticator/coordinator chung xử lý
      nếu logout/đổi epoch trong khi gửi:
          không ACK hoặc ghi payload A dưới account B
~~~

WorkManager input Data chỉ nên chứa ID định tuyến nhỏ (ví dụ account ID/operation ID), không chứa access token hoặc refresh token. Worker lấy token hiện hành từ session repository phù hợp khi chạy.

### 14.2. Phân biệt authentication với idempotent network effects

| Trách nhiệm | Cơ chế |
|---|---|
| Refresh access token | Authenticator + single-flight coordinator |
| Retry request sau HTTP 401 | OkHttp follow-up có giới hạn |
| Lưu mutation offline | Room transactional outbox |
| Ngăn server ghi trùng khi response mất | Operation ID + idempotency contract |
| Chờ kết nối và lập lịch nền | WorkManager constraints + backoff |
| Không ghi ACK sau logout | Account scope + session epoch fencing |

Không coi WorkInfo `RUNNING` là server ACK. Authenticator giải quyết quyền gửi request; outbox và server xử lý việc mutation có thể đã commit nhưng response bị mất.

### 14.3. Logout trong lúc worker đang gửi

Nếu worker đã bắt đầu gửi op-A, sau đó user logout A và login B, việc hủy coroutine không thể chắc chắn **thu hồi tác dụng ở server**. Khi đăng nhập lại A, outbox có thể cần đối soát operation cũ. Không dùng token B cho op-A, và không tự xóa outbox chưa ACK chỉ vì login đã đổi.

Lỗi refresh 401/invalid_grant có thể đưa outbox của A vào trạng thái **PAUSED_AUTH**, giữ bản nháp local để người dùng xử lý. Lỗi refresh tạm thời 503/timeout thì dùng backoff, không xóa phiên hoặc data.

---

## 15. Những trường hợp cấu hình đặc biệt

### 15.1. Nhiều resource audiences hoặc host

Một account có thể cần access token khác cho API notes và API analytics. Khi đó danh tính auth coordination có thể cần mở rộng thành:

~~~text
(accountId, epoch, issuer, audience / resourceScope)
~~~

Không gửi token dành cho host X tới host Y. Có allowlist host/resource, tránh gắn credential vào URL tùy ý hoặc redirect sang domain không được tin cậy. Mutex per account chỉ đủ nếu refresh token/authorization scope thực sự chung.

### 15.2. HTTP/2 multiplexing

HTTP/2 cho phép nhiều HTTP streams trên một kết nối nhưng **không tự serialize refresh token**. Các stream cùng nhận 401 vẫn cần single-flight ở tầng auth.

### 15.3. Nhiều Android processes

`Mutex` chỉ bảo vệ các coroutine trong **một process**. Nếu app chạy service `android:process=":sync"` và UI ở main process, mỗi process có thể giữ Mutex riêng và cùng refresh RT-1.

Các lựa chọn:

- Ưu tiên một process duy nhất thực hiện refresh.
- Nếu cần đa process, dùng khóa/điều phối liên process cùng secure store atomic CAS và hợp đồng server hỗ trợ rotation/recovery.
- Không cache token vĩnh viễn trong RAM của từng process mà không nhận thay đổi.
- Kiểm thử thực sự hai process gửi 401 đồng thời; unit test `Mutex` đơn process không chứng minh đủ.

### 15.4. Redirect và header Authorization

OkHttp có quy tắc follow-up và có thể bỏ header Authorization khi chuyển host; app vẫn cần kiểm tra host allowlist, redirect và tag handling. Không tạo một Authenticator tự động gắn bearer của người dùng vào mọi host; refresh client không được bị đưa qua protected interceptor.

### 15.5. Server revoke trước expiry

Ngay cả khi `expiresAt` còn xa, server có thể revoke access token khi người dùng đổi mật khẩu hoặc đăng xuất thiết bị khác. Reactive 401 vẫn cần thiết. Khi server xác nhận refresh token bị revoke hoặc invalid_grant, chuyển SignedOut **đúng account/epoch**, không retry liên tục.

### 15.6. Secrets trong log/Crashlytics

Kiểm tra cả đường thành công và đường lỗi `400`/`500` của refresh endpoint: không được log body chứa `refresh_token`, Authorization header hoặc token trả về. Header redaction không tự che JSON body; tốt nhất tắt BODY logging của refresh client hoặc có redactor được test kỹ.

---

## 16. Unit test single-flight bằng Kotlin Coroutines

### 16.1. Fake secure store có atomic compare-and-set

~~~kotlin
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class FakeSessionStore(initial: SessionTokens?) :
    SecureSessionStore {

    private val gate = Mutex()
    private var value: SessionTokens? = initial

    override suspend fun read(): SessionTokens? =
        gate.withLock { value }

    override suspend fun replaceIfUnchanged(
        expected: SessionTokens,
        newTokens: NewTokenPair
    ): Boolean = gate.withLock {
        if (value != expected) {
            false
        } else {
            value = expected.copy(
                accessToken = newTokens.accessToken,
                refreshToken = newTokens.refreshToken
            )
            true
        }
    }

    override suspend fun clearIfUnchanged(
        expected: SessionTokens
    ): Boolean = gate.withLock {
        if (value != expected) {
            false
        } else {
            value = null
            true
        }
    }

    suspend fun setForTest(newSession: SessionTokens?) {
        gate.withLock { value = newSession }
    }
}
~~~

Fake này chỉ kiểm tra logic ở một process và không lưu dữ liệu bền vững. Nó **không chứng minh** DataStore/Keystore thật đã có transaction an toàn qua process death. Cần test implementation persistence riêng.

### 16.2. Test 20 request cùng 401 chỉ refresh đúng một lần

~~~kotlin
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class RefreshCoordinatorTest {

    @Test
    fun twentyUnauthorizedCalls_refreshOnce() = runTest {
        val store = FakeSessionStore(
            SessionTokens("A", 7, "AT-1", "RT-1")
        )
        val refreshCalls = AtomicInteger()

        val client = object : RefreshTokenClient {
            override suspend fun refresh(
                refreshToken: String
            ): RefreshAttempt {
                assertEquals("RT-1", refreshToken)
                refreshCalls.incrementAndGet()
                delay(50)
                return RefreshAttempt.NewTokens(
                    NewTokenPair("AT-2", "RT-2")
                )
            }
        }

        val coordinator = SingleFlightRefreshCoordinator(
            sessions = store,
            refreshClient = client,
            elapsedMs = { 0L }
        )

        val tokens = List(20) {
            async {
                coordinator.tokenAfterUnauthorized(
                    scope = AuthorizedRequestScope("A", 7),
                    authorizationSent = "Bearer AT-1"
                )
            }
        }.awaitAll()

        assertTrue(tokens.all { it == "AT-2" })
        assertEquals(1, refreshCalls.get())
        assertEquals("AT-2", store.read()?.accessToken)
        assertEquals("RT-2", store.read()?.refreshToken)
    }
}
~~~

Test kiểm tra **hai kết quả**: refresh endpoint chỉ được gọi một lần và cả 20 caller nhận access token mới. Nếu 19 request chờ lần lượt gọi refresh RT-2, test sẽ fail.

### 16.3. Test lỗi refresh tạm thời không gây bão tuần tự

Thêm method trong cùng lớp test:

~~~kotlin
@Test
fun temporaryFailure_keepsSessionAndCoolsDownBurst() =
    runTest {
        val store = FakeSessionStore(
            SessionTokens("A", 7, "AT-1", "RT-1")
        )
        val calls = AtomicInteger()

        val client = object : RefreshTokenClient {
            override suspend fun refresh(
                refreshToken: String
            ): RefreshAttempt {
                calls.incrementAndGet()
                delay(20)
                return RefreshAttempt.TemporaryFailure(
                    "SERVER_UNAVAILABLE"
                )
            }
        }

        val coordinator = SingleFlightRefreshCoordinator(
            sessions = store,
            refreshClient = client,
            elapsedMs = { 1000L }
        )

        val results = List(10) {
            async {
                coordinator.tokenAfterUnauthorized(
                    AuthorizedRequestScope("A", 7),
                    "Bearer AT-1"
                )
            }
        }.awaitAll()

        assertTrue(results.all { it == null })
        assertEquals(1, calls.get())
        assertEquals("RT-1", store.read()?.refreshToken)
    }
~~~

`elapsedMs = {1000L}` là fake monotonic clock không trôi nên cooldown vẫn có hiệu lực trong test. Khi cần test hết cooldown, thay bằng biến clock có thể điều khiển, tăng hơn 20.000 ms và xác minh một đợt refresh mới được cho phép. Không dùng `Thread.sleep(20000)`.

### 16.4. Test logout A / login B khi refresh đang bay

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import org.junit.Assert.assertNull

@Test
fun lateRefreshOfA_cannotOverwriteLoggedInB() = runTest {
    val store = FakeSessionStore(
        SessionTokens("A", 7, "AT-A1", "RT-A1")
    )

    val started = CompletableDeferred<Unit>()
    val continueRefresh = CompletableDeferred<Unit>()

    val client = object : RefreshTokenClient {
        override suspend fun refresh(
            refreshToken: String
        ): RefreshAttempt {
            started.complete(Unit)
            continueRefresh.await()
            return RefreshAttempt.NewTokens(
                NewTokenPair("AT-A2", "RT-A2")
            )
        }
    }

    val coordinator = SingleFlightRefreshCoordinator(
        sessions = store,
        refreshClient = client,
        elapsedMs = { 0L }
    )

    val oldCall = async {
        coordinator.tokenAfterUnauthorized(
            AuthorizedRequestScope("A", 7),
            "Bearer AT-A1"
        )
    }

    started.await()
    store.setForTest(
        SessionTokens("B", 8, "AT-B1", "RT-B1")
    )
    continueRefresh.complete(Unit)

    assertNull(oldCall.await())
    assertEquals("B", store.read()?.accountId)
    assertEquals("AT-B1", store.read()?.accessToken)
    assertEquals("RT-B1", store.read()?.refreshToken)
}
~~~

Test chứng minh `replaceIfUnchanged` ngăn AT-A2/RT-A2 hồi sinh phiên A cũ. Biến thể quan trọng khác: logout A/7 rồi **login lại A/9**. Dù cùng accountId A, epoch mới phải khiến CAS của request A/7 thất bại.

### 16.5. Unit test cần bổ sung

- Sau khi AT-2 được lưu, một 401 đến muộn từ request mang AT-1 **reuse AT-2** và không gọi refresh mới.
- `InvalidGrant` chỉ xóa đúng phiên hiện hành; invalid_grant của A đến muộn không xóa phiên B.
- Request A/7 nhận 401 khi session hiện hành B/8: refresh count = 0.
- `cooldown` của A không áp lên B hoặc một access token mới.
- Refresh trả token rỗng/JSON sai: không commit.
- Refresh lỗi IOException: không clear session.
- Token AT-2 vẫn 401 sau retry: Authenticator dừng.
- Session store update nguyên tử cả access/refresh, không chỉ một field.
- Cancellation trong coroutine refresh không trở thành sự kiện SignedOut.

---

## 17. HTTP integration test và process lifecycle

### 17.1. MockWebServer kiểm tra Interceptor + Authenticator

Unit test coordinator chưa chứng minh **OkHttp thật** gửi đúng header hoặc retry đúng một lần. Dùng MockWebServer/fake HTTP backend điều khiển phản hồi:

~~~text
GET /v1/notes           Bearer AT-1 → 401
GET /v1/recommendations Bearer AT-1 → 401
GET /v1/announcements   Bearer AT-1 → 401

POST /oauth/token với RT-1 → 200 {AT-2,RT-2}

GET /v1/notes           Bearer AT-2 → 200
GET /v1/recommendations Bearer AT-2 → 200
GET /v1/announcements   Bearer AT-2 → 200
~~~

Nếu mock server trả tuần tự quá nhanh, test có thể không tạo cạnh tranh. Sử dụng barrier có kiểm soát để **cả ba GET ban đầu gửi AT-1 và nhận 401** trước khi cho endpoint refresh hoàn tất.

Kiểm tra:

1. Refresh endpoint được gọi **một lần**.
2. Ba GET ban đầu có Authorization Bearer AT-1.
3. Ba GET follow-up có Authorization Bearer AT-2.
4. Refresh client không tự kèm Bearer AT-1 như protected client.
5. Không có refresh lần hai từ RT-1/RT-2 của cùng burst.
6. Một GET follow-up vẫn trả 401 thì Authenticator **không tạo vòng lặp**.
7. Logs của hai OkHttp clients **không chứa refresh token/access token**.

### 17.2. Test retry AT-2 vẫn nhận 401

~~~text
Protected GET AT-1 → 401
Refresh RT-1      → AT-2/RT-2
Protected GET AT-2 → 401
~~~

Kỳ vọng: final 401 đến repository, response chain được giới hạn, không gọi refresh RT-2 vô hạn. UI không được tự tuyên bố “đã hết quyền đăng nhập” chỉ từ một 401 cuối cùng khi chưa xét auth state.

### 17.3. Test refresh tạm lỗi

~~~text
GET AT-1 → 401
Refresh RT-1 → 503
10 GET khác cùng AT-1 → 401
~~~

Kỳ vọng: cooldown không tạo thêm mười request refresh nối tiếp; store vẫn có RT-1. UI có thể ghi “Chưa thể làm mới phiên, thử lại sau”, không xóa account.

### 17.4. Test account switch

1. Gửi request với tag A/7 và token AT-A1.
2. Cho response tới trễ.
3. Logout A, login B/8.
4. Hoàn tất HTTP của A.
5. Authenticator không dùng refresh token B cho request A.
6. Store vẫn là B/8; Room không ghi response A vào scope B.
7. Compose không hiển thị dữ liệu A dưới phiên B.

### 17.5. Kiểm tra process death

Activity recreation không tự tương đương process death. Khi kiểm thử persistence:

- Lưu session bằng store thật theo chính sách bảo mật.
- Giữ dữ liệu ứng dụng; tái khởi tạo process/DI.
- Xác minh token pair đã commit đọc lại nhất quán.
- Thử cửa sổ server đã rotate RT-1→RT-2 nhưng process chết trước local commit: **không được giả định có thể phục hồi RT-2 nếu server không hỗ trợ**.
- Với WorkManager, phân biệt process kill thông thường và force-stop do người dùng/hệ thống; scheduler không bảo đảm chạy ngay nếu app bị force-stop.

### 17.6. Compose UI Test là một tầng riêng

Compose UI Test xác nhận SignedOut/TemporaryAuthProblem và nút thử lại, cache Room vẫn được hiển thị. Nó không chứng minh số lần gọi refresh hoặc tính nguyên tử token pair: cần unit, MockWebServer và persistence tests.

---

## 18. Ma trận nghiệm thu

| Mã | Tình huống | Kết quả |
|---|---|---|
| AS-01 | 3 GET cùng AT-1, 401 | Một refresh, ba retry AT-2 |
| AS-02 | 20 GET cùng AT-1, 401 | Một refresh, 20 caller nhận AT-2 |
| AS-03 | 401 của AT-1 về muộn sau AT-2 | Reuse AT-2, không refresh mới |
| AS-04 | Protected GET không có session tag | Không refresh |
| AS-05 | Resource trả 403 | Không refresh |
| AS-06 | Retry AT-2 vẫn 401 | Không loop |
| AS-07 | Refresh 503 | Không clear session |
| AS-08 | Refresh timeout/IOException | Không nhầm invalid_grant |
| AS-09 | 10 requests cùng chờ khi refresh lỗi | Cooldown, không bão tuần tự |
| AS-10 | Cooldown hết | Chỉ một refresh mới theo policy |
| AS-11 | Refresh 429 | Backoff theo Retry-After |
| AS-12 | invalid_grant xác nhận | Clear đúng snapshot |
| AS-13 | InvalidGrant A/7 đến sau login B/8 | Không clear B |
| AS-14 | AT-A2/RT-A2 về sau logout A | Không overwrite B |
| AS-15 | Logout/login lại cùng A epoch mới | Chặn response cũ |
| AS-16 | Server rotate RT-1→RT-2 | Lưu nguyên cặp AT-2/RT-2 |
| AS-17 | Process death trước local commit rotation | Backend recovery/login lại |
| AS-18 | Refresh đi client riêng | Không đệ quy Authenticator |
| AS-19 | HTTP/2 nhiều streams | Vẫn single-flight |
| AS-20 | Hai repository cùng dùng auth | Coordinator shared |
| AS-21 | Worker của A chạy khi login B | Không dùng B token |
| AS-22 | HTTP A trả muộn sau account switch | Không ghi cache B |
| AS-23 | Room có notes cache, refresh lỗi | Cache còn theo policy |
| AS-24 | 401 mạng bị coi list rỗng | Test phải phát hiện lỗi |
| AS-25 | POST/PUT có idempotency | Không duplicate mutation |
| AS-26 | Body một lần/streaming | Không retry mù |
| AS-27 | Worker chờ token đổi | Lấy token đúng scope |
| AS-28 | Ứng dụng nhiều process | Không dựa Mutex đơn process |
| AS-29 | HTTP logs | Không chứa AT/RT |
| AS-30 | Compose auth UI states | Temporary khác SignedOut |
| AS-31 | Refresh treo | Timeout hữu hạn |
| AS-32 | Request host khác | Không tự gửi bearer sai audience |
| AS-33 | Token bị revoke trước exp | Reactive 401 vẫn hoạt động |
| AS-34 | OAuth provider dùng form encoding | Refresh tuân hợp đồng |
| AS-35 | HTTP 400 thiếu invalid_grant rõ | Không clear phiên vội |

Từng hàng là một test case độc lập; test theo tầng coroutine, OkHttp, Room, WorkManager và UI. Không lấy thành công của một request GET tuần tự làm bằng chứng xử lý được 20 request đồng thời.

---

## 19. Bài thực hành: bốn request 401 và một lần đổi tài khoản

### 19.1. Dữ kiện ban đầu

Người học đang dùng **tài khoản A**, `sessionEpoch = 7`:

~~~text
accessToken  = AT-1  (đã hết hạn)
refreshToken = RT-1  (còn hiệu lực)
~~~

Bốn request đã được gửi từ cùng phiên A/7 bằng `Bearer AT-1`:

| Request | Endpoint | Lúc gửi | Lúc nhận 401 |
|---|---|---|---|
| N | `GET /v1/notes` | T0 | T1 |
| R | `GET /v1/recommendations` | T0 | T2 |
| T | `GET /v1/announcements` | T0 | T3 |
| P | `GET /v1/progress` | T0 | T5, đến muộn |

Thời gian và sự kiện:

1. **T1:** N nhận 401, vào mutex và bắt đầu `refresh(RT-1)`.
2. **T2:** R nhận 401, chờ mutex.
3. **T3:** T nhận 401, chờ mutex.
4. **T4:** Auth server trả **AT-2/RT-2**. Coordinator lưu cặp token mới nguyên tử; N/R/T hoàn tất bước xác thực lại.
5. **T5:** P vừa nhận response 401 từ request cũ dùng AT-1, trong khi current token đã là AT-2.
6. **T6, một thời điểm sau đó:** AT-2 thực sự hết hiệu lực. Request S (tìm kiếm) gửi AT-2, nhận 401, refresh RT-2 và nhận **AT-3/RT-3**.
7. **T7:** Request Q của A/7/AT-2 đang chờ response, nhưng người học **logout A rồi login B/epoch8**, cặp token **AT-B1/RT-B1**.
8. **T8:** Q nhận 401 đến muộn. Authenticator của Q chạy với tag **A/epoch7**.

Giả định server chấp nhận hai lần refresh hợp lệ đã nêu. Không có lỗi kết nối hoặc 403 trong timeline chính; các câu hỏi mở rộng sẽ xét độc lập.

### 19.2. Câu hỏi tự làm

1. Trong T1–T4 có bao nhiêu request refresh? Dùng refresh token nào?
2. Sau T4, store có account/epoch, access/refresh token gì?
3. R và T có nên refresh RT-2 ngay sau khi vào mutex không? Vì sao?
4. Ở T5, P có cần refresh không? Header retry phải là gì?
5. Ở T6, S dùng RT-1 hay RT-2 để refresh? Store thay đổi thành gì?
6. Nếu request retry của S dùng AT-3 vẫn 401, có nên refresh tiếp nhiều lần không?
7. Ở T8, Q có được lấy token B/8 để thử lại request gốc của A/7 không?
8. Sau T8, store nên giữ token nào và session epoch bao nhiêu?
9. Tổng số lần gọi endpoint refresh trong timeline T1–T8 là bao nhiêu?
10. Nếu tại T4 refresh RT-1 trả `503` thay vì AT-2/RT-2, R và T có nên tiếp tục gọi refresh mỗi người một lần không?
11. Nếu refresh trả `invalid_grant` đã xác nhận khi store vẫn là A/7, nên xử lý ra sao?
12. Vì sao chỉ so sánh accountId không đủ khi user logout A rồi login lại A?
13. Nêu năm test để kiểm tra các bất biến trong bài.
14. Nếu server rotate RT-1→RT-2 nhưng Android process chết trước khi local store nhận RT-2, có thể đảm bảo client tự tái tạo RT-2 không?

### 19.3. Bảng lời giải

| Mốc | Session store | Hành vi refresh | Header retry |
|---|---|---|---|
| T0 | A/7: AT-1, RT-1 | Chưa gọi | N/R/T/P ban đầu dùng AT-1 |
| T1–T3 | A/7: AT-1, RT-1 | **Một** refresh RT-1, các request khác chờ | Chưa có token mới |
| T4 | **A/7: AT-2, RT-2** | Refresh #1 thành công | N/R/T dùng AT-2 |
| T5 | A/7: AT-2, RT-2 | **Không refresh thêm** vì P gửi AT-1 | P dùng AT-2 |
| T6 | **A/7: AT-3, RT-3** | Refresh #2 bằng RT-2 | S dùng AT-3 |
| T7 | **B/8: AT-B1, RT-B1** | Người học đổi phiên | Q vẫn là request cũ A/7 |
| T8 | **B/8: AT-B1, RT-B1** | **Không refresh** vì scope Q=A/7 không còn hợp lệ | Q không retry bằng token B |

**Tổng số lần refresh trong toàn bộ timeline = 2.** Một lần đổi RT-1→RT-2 ở T4; một lần đổi RT-2→RT-3 ở T6. P và Q không yêu cầu refresh mới.

### 19.4. Lời giải giải thích

- **T1–T4:** N là caller đầu vào mutex, refresh RT-1. R và T vào sau, thấy current AT-2 khác header đã gửi AT-1, nên reuse AT-2; không tự refresh RT-2.
- **T5:** P chỉ vừa nhận 401 đến muộn, nhưng header nó đã gửi là AT-1; coordinator thấy AT-2 hiện hành và không cần refresh.
- **T6:** Đây là một đợt expiry *mới* của AT-2. Dùng RT-2 đã lưu sau rotation, không quay lại RT-1.
- **Sau retry AT-3 vẫn 401:** Authenticator phải dừng theo retry limit; không xoay token vô hạn.
- **T8:** Q có tag A/epoch7, trong khi store đã là B/epoch8. Coordinator trả null; không dùng refresh token B cho request A hoặc ghi result A dưới account B.
- **Nếu T4 là 503:** không xóa RT-1 và phải dùng cooldown/backoff để R/T không nối tiếp tạo bão refresh cùng token.
- **Nếu invalid_grant xác nhận:** `clearIfUnchanged(A/7/AT-1/RT-1)`; chỉ chuyển SignedOut nếu snapshot đang lỗi vẫn hiện hành. Nếu session đã thành B, tuyệt đối không xóa B.
- **Logout A → login lại A:** accountId giống nhau, **epoch khác nhau**; chỉ kiểm tra accountId có thể hồi sinh response/token cũ.
- **Rotation bị process death:** không thể tự suy ra RT-2 khi chưa lưu và server không có cơ chế recovery; có thể phải login lại.

### 19.5. Đáp án năm test tối thiểu

1. N/R/T cùng nhận 401 → đúng **một** refresh, cả ba retry AT-2.
2. 401 cũ của P tới sau token mới → **không** gọi refresh thêm.
3. Logout A/login B khi refresh A đang bay → **CAS thất bại**, token B còn nguyên.
4. Refresh gặp 503 trong khi nhiều caller chờ → cooldown hạn chế số refresh; RT-1 còn trong store.
5. Resource retry với AT-2 vẫn 401 → Authenticator dừng, không loop.

Nên thêm test invalid_grant, rotation pair atomic, multi-process nếu có, request body replayability, WorkManager account scope và HTTP logging không lộ secret.

### 19.6. Bài tập mở rộng: announcements 403

Sau T4, N retry bằng AT-2 thành công, R thành công, nhưng T trả `403 Forbidden`.

**Hỏi:** có nên refresh RT-2 thêm lần nữa chỉ vì T nhận 403?

**Đáp án:** **không**. 403 thường phản ánh quyền hoặc chính sách với endpoint T. Phần notes và recommendations vẫn có thể hiển thị, còn announcements báo lỗi đúng section; không khóa toàn màn hình và không rotate toàn bộ session do một quyền thiếu.

### 19.7. Bài tập mở rộng: Worker account A chạy khi đã login B

WorkManager đã enqueue thao tác đồng bộ note của tài khoản A. Khi Worker bắt đầu chạy, session hiện hành là B.

**Hỏi:** Worker có được gửi payload A bằng bearer AT-B1 không?

**Đáp án:** **không**. WorkRequest/outbox gắn account A; nếu không có session phù hợp, tạm dừng hoặc đặt lại lịch theo policy. Không lấy access token hiện hành bất kỳ để gửi thay đổi thuộc account khác.

---

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Mỗi Repository tự refresh khi 401 | Token rotation race, nhiều request | Coordinator chung |
| Mỗi HTTP request có Mutex riêng | Không chặn bão refresh | Shared single-flight |
| Có Mutex nhưng không đọc lại token | Refresh tuần tự RT-2, RT-3 thừa | So sánh header đã gửi với current token |
| Mutex chỉ xử lý khi refresh thành công | Lỗi 503 gây bão nối tiếp | Cooldown/negative cache |
| Refresh endpoint dùng protected HTTP client | Authenticator đệ quy/deadlock | Client riêng |
| Không giới hạn retry của Authenticator | Vòng lặp 401 | Response count/attempt limit |
| Logout khi refresh mà không CAS | Token A ghi đè B | CAS theo account/epoch/credential |
| Clear session khi mọi refresh 400/503 | Logout giả | Parse invalid_grant đáng tin |
| Chỉ kiểm tra accountId, bỏ epoch | A/7 có thể ghi lên A/9 | Session generation |
| Ghi access rồi refresh token riêng | Crash tạo cặp lệch | Atomic token pair |
| Lưu token vào ViewModel/SavedStateHandle | Lộ secret/vòng đời sai | Secure session store |
| Ghi token trong WorkManager.Data | Rò credential | Lưu ID định tuyến, tra session lúc chạy |
| Coi access token từ header là định danh account | Rủi ro scope | Account/epoch từ session snapshot |
| Retry body one-shot hoặc POST không idempotent | Gửi trùng/broken stream | Replay safety và idempotency |
| Response A ghi cache theo current account B | Trộn dữ liệu | Request-scoped account/epoch |
| Worker A dùng token B | Lỗi quyền, lộ dữ liệu | Validate expected account |
| Chỉ test request GET tuần tự | Không thấy concurrency bug | 3–20 concurrent test |
| Chỉ test UI “đã đăng nhập” | Không đo refresh count | MockWebServer + unit test |
| Một Mutex nhưng app nhiều process | Concurrent refresh liên process | Single auth process/coordination |
| Log body refresh trên debug | Lộ refresh token | Redaction/tắt BODY logging |
| Hứa luôn phục hồi được RT-2 sau crash | Sai ranh giới giao dịch | Backend recovery hoặc login lại |

---

## 21. Checklist nghiệm thu

- [ ] Có model session xác định accountId, epoch, access token và refresh token.
- [ ] Protected HTTP request dùng header và account/epoch tag từ **cùng snapshot**.
- [ ] Authenticator chỉ xử lý 401 phù hợp, có giới hạn retry, không dùng 403 như refresh trigger.
- [ ] Refresh HTTP client độc lập, không có vòng Authenticator.
- [ ] Coordinator/Mutex được chia sẻ giữa các API bảo vệ trong process.
- [ ] Sau khi có lock, đọc lại token; reuse access mới nếu header đã gửi là token cũ.
- [ ] Có cooldown/backoff khi refresh tạm lỗi, tránh bão nối tiếp.
- [ ] Access và refresh tokens được ghi **cùng atomic update** khi rotate.
- [ ] CAS chống token refresh phiên A cũ ghi đè phiên B/epoch mới.
- [ ] InvalidGrant chỉ clear phiên hiện hành đã được xác minh không còn hợp lệ.
- [ ] HTTP 503/429/timeout refresh không tự xóa session.
- [ ] Authenticator trả null không bị UI suy diễn ngay thành SignedOut.
- [ ] ViewModel/Compose dùng state không chứa secret; phân biệt SignedOut với TemporaryAuthProblem.
- [ ] Request retry giữ đúng method/URI/body và kiểm tra replay/idempotency cho mutation.
- [ ] Không đưa token vào logs, URLs, SavedStateHandle, Room notes hoặc WorkManager.Data.
- [ ] Không thực thi blocking HTTP trên main thread.
- [ ] Room và Paging cache tách theo account/query; response phiên cũ không ghi vào B.
- [ ] Worker chỉ gửi operation thuộc đúng account/session hợp lệ.
- [ ] Có chính sách khi server rotate token nhưng process chết trước local commit.
- [ ] Có test 20 requests cùng 401 chỉ gọi refresh một lần.
- [ ] Có test 401 đến muộn reuse token mới.
- [ ] Có test refresh temporary failure nhiều caller vẫn bị cooldown.
- [ ] Có test logout/login B trong lúc refresh A đang bay.
- [ ] Có test logout/login lại cùng account với epoch khác.
- [ ] Có test invalid_grant, 403, retry limit và refresh client riêng.
- [ ] Có MockWebServer test xác minh headers, 401, retry và số refresh.
- [ ] Nếu app có nhiều Android processes, đã dùng cơ chế coordination phù hợp và test nhiều process.

**Kết luận:** xử lý nhiều request cùng gặp token hết hạn không phải là “thêm refresh vào mọi `catch (401)`”. Giải pháp đúng cần **single-flight coordinator**, **đọc lại token sau mutex**, **ghi atomic cặp token xoay vòng**, **session epoch fencing** và **OkHttp Authenticator retry giới hạn** cùng HTTP client refresh riêng. Đồng thời phải phân biệt refresh lỗi tạm với phiên thật sự không hợp lệ, bảo vệ Room/outbox theo account và kiểm thử đồng thời để không rò dữ liệu hay làm người học bị logout giả.

---

## Tài liệu tham khảo

- [Android Developers — Android app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer)
- [Android Developers — Offline-first apps](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore)
- [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Testing Compose](https://developer.android.com/develop/ui/compose/testing)
- [OkHttp — Authenticator](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-authenticator/)
- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/)
- [Retrofit — HTTP API definitions](https://square.github.io/retrofit/)
- [Kotlin Coroutines — Shared mutable state](https://kotlinlang.org/docs/shared-mutable-state-and-concurrency.html)
- [Kotlin Coroutines — Cancellation](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
- [IETF RFC 9110 — HTTP 401](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2)
- [IETF RFC 9110 — HTTP 403](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.4)
- [IETF RFC 6749 — Refresh token grant](https://www.rfc-editor.org/rfc/rfc6749.html#section-6)
- [IETF RFC 9700 — OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700)
