# Tích hợp Credential Manager với luồng đăng nhập phù hợp

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **Credential Manager** giải quyết vấn đề gì, và phân biệt credential do hệ thống trả về với **phiên đăng nhập thực sự của ứng dụng**.
2. Chọn luồng đăng nhập phù hợp với sản phẩm: **passkey**, **mật khẩu đã lưu**, **Sign in with Google** qua bottom sheet hay nút riêng; giữ đường dự phòng khi không có credential hoặc người dùng từ chối.
3. Cấu hình thư viện AndroidX Credentials, Google ID, **Digital Asset Links**, OAuth client ID và máy chủ xác thực, tránh nhầm ứng dụng Android với relying party.
4. Gọi `getCredential()` an toàn từ Activity/Compose, phân loại `PublicKeyCredential`, `PasswordCredential` và `CustomCredential`; xử lý trường hợp hủy, không có credential và lỗi cấu hình.
5. Thực hiện luồng passkey **đăng ký → tạo assertion → backend xác minh challenge/chữ ký → tạo session**, không xác thực WebAuthn chỉ bằng cách parse JSON phía client.
6. Gửi **Google ID token** tới backend để xác minh issuer, audience, chữ ký, hạn dùng và nonce; không xem email hay ảnh đại diện là bằng chứng đăng nhập.
7. Lưu/truy cập session có kiểm soát và triển khai **đăng xuất, đổi tài khoản, xử lý 401, WorkManager và dữ liệu Room ngoại tuyến** mà không lẫn dữ liệu giữa các người dùng.
8. Kiểm thử luồng happy path, passkey/password/Google fallback, process death, lỗi mạng, nhấn nút liên tục và credential trả về muộn bằng fake backend cùng kiểm thử thực tế trên thiết bị.

## 1. Bối cảnh: người dùng mở sổ tay trên thiết bị mới

Ứng dụng **ANDROID_APPLICATION_DEVELOPMENT** trong bài là một **sổ tay Android** viết bằng Kotlin, Jetpack Compose và ViewModel; ghi chú lưu vào Room, hàng đợi đồng bộ được WorkManager xử lý khi mạng sẵn sàng.

Giả sử người dùng đã có tài khoản **A** và ghi chú **N01** trên server. Khi cài ứng dụng lên một điện thoại mới, họ cần đăng nhập để tải ghi chú. Ứng dụng có thể hỗ trợ:

- Passkey đã tạo trên điện thoại hoặc được đồng bộ bởi credential provider.
- Mật khẩu được lưu trong trình quản lý mật khẩu.
- Tài khoản Google để đăng nhập qua Google ID.
- Trường email/mật khẩu thủ công nếu người dùng không có thông tin tự động phù hợp.

Vấn đề không chỉ là “hiện một nút Google”. Một hệ thống đăng nhập tốt cần đảm bảo:

- Chọn một cách xác thực **được cả người dùng lẫn backend hỗ trợ**.
- Có thể đăng nhập sau khi người dùng **đóng bottom sheet**, không khóa màn hình.
- Không yêu cầu nhập lại mật khẩu khi credential provider có lựa chọn hợp lệ.
- Không coi credential trả về từ Android là phiên API đã được backend cấp.
- Khi người dùng đổi A → B, UI Room và outbox không lộ dữ liệu A hoặc dùng token B để gửi thay A.
- Khi đang offline, không thông báo đã xác thực với server nếu chỉ lấy được một dữ liệu credential cũ.

**Đề bài trực tiếp:** tích hợp **Credential Manager vào đúng luồng đăng nhập**, thay vì chỉ gọi API lấy credential ở bất kỳ thời điểm nào.

## 2. Credential Manager làm gì, và không làm gì?

**Credential Manager** là API Jetpack của Android tạo giao diện thống nhất để lấy/tạo credential từ các provider được hỗ trợ: mật khẩu, passkey và một số credential tùy chỉnh như Sign in with Google.

Nó giúp giảm công việc tự tích hợp nhiều loại trình chọn tài khoản riêng biệt.

| Thành phần | Việc nó chịu trách nhiệm | Điều nó **không** tự đảm bảo |
| --- | --- | --- |
| **Credential Manager** | Yêu cầu provider tìm/tạo credential, hiển thị UI và trả loại kết quả | Không cấp token phiên cho backend sổ tay |
| **Credential provider** | Quản lý passkey/mật khẩu, xác nhận người dùng theo cơ chế hỗ trợ | Không quyết định quyền truy cập ghi chú N01 |
| **Google ID token** | Chứa danh tính Google được ký theo giao thức | Không phải access token tùy ý cho API sổ tay |
| **Backend xác thực** | Xác minh credential và gắn nó với account nội bộ | Không biết dữ liệu Room trên điện thoại đã đồng bộ hay chưa |
| **Session repository** | Quản lý token phiên, account hiện hành, logout/refresh | Không phải bản sao của trình quản lý mật khẩu |
| **Room + WorkManager** | Lưu ghi chú, outbox và xử lý dữ liệu offline theo account | Không được tự tin mở dữ liệu riêng tư chỉ vì có một credential trả về |

### Phân biệt ba danh tính

1. **Danh tính provider:** ví dụ Google có `sub` là ID tài khoản tại Google.
2. **Danh tính tài khoản ứng dụng:** backend sổ tay có `accountId="A"`, có thể liên kết nhiều phương thức đăng nhập cùng một tài khoản.
3. **Phạm vi dữ liệu local:** Room chứa ghi chú/outbox của `accountId=A`; một credential Google mới được chọn không được mặc định đồng nhất với A cho tới khi **backend xác minh và trả account ID**.

Không dùng email để làm primary key tài khoản: email có thể thay đổi, không phải định danh nội bộ ổn định và chưa tự chứng minh đã xác thực.

### Credential Manager không tự thay thế phân quyền

Ngay cả khi passkey đã xác minh thành công, backend vẫn phải kiểm người dùng có quyền truy cập **ghi chú N01** hay không. Xác thực (authentication) và phân quyền (authorization) là hai bước khác nhau.

## 3. Trải nghiệm đăng nhập nên được thiết kế như thế nào?

Một luồng phù hợp với app sổ tay có thể là:

```mermaid
flowchart TD
    OPEN["Mở ứng dụng"] --> SESSION{"Có phiên app hợp lệ?"}
    SESSION -->|"Có / refresh hợp lệ"| NOTES["Vào sổ tay của account"]
    SESSION -->|"Không"| CHOOSER["Màn đăng nhập"]
    CHOOSER --> SUGGEST["Gợi ý Credential Manager<br/>passkey / password / Google đã cho phép"]
    SUGGEST --> GET{"Có credential được chọn?"}
    GET -->|"Có"| VERIFY["Gửi credential / assertion tới backend"]
    VERIFY --> VALID{"Backend xác minh thành công?"}
    VALID -->|"Có"| SAVE["Thiết lập session + account scope"]
    SAVE --> NOTES
    VALID -->|"Không"| ERROR["Báo lỗi và cho thử cách khác"]
    GET -->|"Hủy / không có"| FALLBACK["Nút Google riêng / email mật khẩu / tạo tài khoản"]
    ERROR --> FALLBACK
    FALLBACK --> VERIFY
```

### Không làm phiền người dùng

Có thể đề xuất bottom sheet trong màn sign-in khi phù hợp, nhưng:

- Không mở lại bottom sheet **mỗi lần Compose recompose**.
- Không ép gọi tự động ngay sau khi người dùng bấm **Hủy**.
- Không chạy hai lượt `getCredential()` đồng thời từ hai nút.
- Luôn có hành động hiển thị rõ để người dùng chọn lại khi không có credential.
- Không gửi dữ liệu chưa xác minh vào Room như thể đã đăng nhập.

### Khi nào hiển thị form thủ công?

Nếu backend có tài khoản mật khẩu, người dùng cần được phép nhập email/mật khẩu khi:

- Không có mật khẩu lưu trong provider.
- Không có passkey cho relying party.
- Màn chọn credential bị hủy hoặc thiết bị không hỗ trợ.
- Người dùng muốn dùng **tài khoản khác**.
- App cần dùng một phương thức khác vì policy tổ chức hoặc backend.

**Không xem `NoCredentialException` là lỗi hệ thống nghiêm trọng:** đó thường là trường hợp bình thường khi chưa có credential phù hợp.

## 4. Chọn kiểu credential theo nhu cầu nghiệp vụ

| Lựa chọn | Luồng Android | Yêu cầu backend | Lưu ý UX |
| --- | --- | --- | --- |
| **Passkey** | `GetPublicKeyCredentialOption` / `CreatePublicKeyCredentialRequest` | WebAuthn challenge, RP ID, xác minh assertion/attestation | Đề xuất khi đã có server WebAuthn và domain liên kết |
| **Mật khẩu đã lưu** | `GetPasswordOption` | HTTPS endpoint kiểm username/password | Luôn có form nhập thủ công dự phòng |
| **Google trong bottom sheet** | `GetGoogleIdOption` | Google ID token verification + account linking | Ưu tiên tài khoản đã từng cấp quyền; fallback khi chưa có |
| **Google qua nút riêng** | `GetSignInWithGoogleOption` | Cùng cơ chế xác minh Google ID token | Thích hợp khi người dùng chủ động bấm nút Google |
| **Phiên ứng dụng hiện có** | Không cần gọi Credential Manager mỗi lần mở app | Refresh/revalidate session theo policy | Đi thẳng sổ tay nếu phiên vẫn hợp lệ |
| **Tạo tài khoản** | Đăng ký backend, sau đó mời lưu mật khẩu/tạo passkey | Tạo/verify account trước khi tin credential | Phân biệt sign-up và sign-in |

**Không thêm passkey chỉ bằng việc import dependency.** Phía server phải triển khai WebAuthn theo RP ID, challenge, key registration, assertion verification và mapping tài khoản.

**Không dùng Google ID token như mã thông báo truy cập tài nguyên của ứng dụng.** Backend xác minh token rồi cấp session/API access token theo chính sách của chính ứng dụng.

## 5. Kiến trúc đề xuất cho Kotlin + Compose + Room + WorkManager

```mermaid
flowchart LR
    UI["Compose login UI"] --> COORD["SignInCoordinator<br/>Activity context"]
    COORD --> CM["CredentialManager"]
    CM --> PROVIDER["Credential providers"]
    PROVIDER --> COORD
    COORD --> AUTH["AuthRepository"]
    AUTH --> SERVER["Backend /auth"]
    SERVER --> AUTH
    AUTH --> SESSION["SessionStore<br/>token bảo vệ phù hợp"]
    SESSION --> STATE["SessionState Flow"]
    STATE --> VM["Root ViewModel"]
    VM --> UI
    STATE --> NOTES["NotesRepository<br/>Room scope accountId"]
    STATE --> WORK["WorkManager<br/>outbox theo account"]
```

### Tách đúng trách nhiệm

**Composable:**

- Hiển thị loading, lỗi và các nút đăng nhập.
- Nhận cú bấm, không tự verify token.
- Không lưu passkey/password vào state dài hạn hoặc log.

**SignInCoordinator:**

- Tạo `GetCredentialRequest` và gọi `CredentialManager.getCredential()` từ ngữ cảnh Activity.
- Chuyển kết quả thành dữ liệu có kiểu, không tự đánh dấu đã đăng nhập.
- Phân loại hủy/không có credential/lỗi provider.

**AuthRepository:**

- Trao đổi credential với backend qua HTTPS.
- Chỉ nhận session đã xác minh từ response backend.
- Quản lý refresh, revoke, logout và thay đổi account scope.

**Root ViewModel:**

- Đọc `SessionState` để điều hướng SignIn/Home/Reauth.
- Không tạo CredentialManager trong mỗi composable con.

**Room/WorkManager:**

- Dùng `accountId` do backend xác minh để chọn dữ liệu.
- Không lấy token tài khoản B để upload outbox cũ của A.

## 6. Điều kiện chuẩn bị trước khi viết code

### Android project

- Android Studio và Kotlin đã được cấu hình.
- Ứng dụng có Activity/Composable để hiển thị giao diện đăng nhập.
- Kết nối HTTPS tới backend xác thực do ứng dụng quản lý.
- Chọn phiên bản tương thích của `androidx.credentials`, `credentials-play-services-auth` nếu cần hỗ trợ qua Google Play services trên thiết bị cũ, và `googleid` nếu dùng Sign in with Google.
- Có đường dự phòng nếu thiết bị/provider không sẵn có.

### Backend

Tùy luồng được chọn, backend cần hỗ trợ:

- Endpoint xác thực username/password.
- Endpoint **trao đổi Google ID token đã được xác minh** để cấp session.
- Endpoint phát WebAuthn registration/authentication challenge và xác minh response nếu dùng passkey.
- Endpoint refresh/revoke session và lấy thông tin account.
- Policy logout, hết hạn session và kiểm quyền ghi chú.

**Không sao chép private signing key của server vào Android app.** App công khai với người dùng; mọi bí mật nhúng trong APK đều có nguy cơ bị trích xuất.

### Sign in with Google

Cần cấu hình OAuth client đúng loại trong dự án Google Cloud của ứng dụng:

- Android app/package và chứng chỉ SHA theo cấu hình xác thực.
- **Web client ID** phù hợp audience mà backend chấp nhận.
- Backend kiểm `aud` của ID token, không tin chuỗi token chỉ vì Android đã nhận.

Web client ID **không phải client secret**; có thể cung cấp public ID cho app. **Không** nhúng client secret vào APK.

### Passkey và website liên kết

Nếu dùng passkey chung cho website và Android app:

- Có relying party domain HTTPS thuộc quyền kiểm soát của dịch vụ.
- Có **Digital Asset Links** trên domain tương ứng.
- Có đúng package name và SHA-256 fingerprint của **chứng chỉ ký thực tế**, kể cả cấu hình phát hành qua Google Play App Signing.
- Server kiểm đúng **RP ID, origin, challenge, credential ID, public key, user verification và signature** theo WebAuthn.

Không tự đặt `rpId` bằng một chuỗi khác domain hợp lệ hoặc một `localhost` không phù hợp chỉ để bỏ qua lỗi.

## 7. Gradle: phụ thuộc theo phiên bản dự án

Ví dụ cấu hình trong `app/build.gradle.kts`:

```kotlin
dependencies {
    implementation("androidx.credentials:credentials:<credentials-version>")

    // Hỗ trợ Credential Manager qua Google Play services nếu áp dụng:
    implementation(
        "androidx.credentials:credentials-play-services-auth:" +
            "<credentials-version>"
    )

    // Chỉ khi triển khai Sign in with Google:
    implementation(
        "com.google.android.libraries.identity.googleid:" +
            "googleid:<googleid-version>"
    )

    // UI ViewModel/Compose và network client lấy từ
    // dependency catalog đã được kiểm tra của dự án.
}
```

**Đây là cấu hình mẫu, chưa phải file build có thể chạy ngay:** thay các giá trị trong dấu `<...>` bằng **phiên bản đã được project kiểm thử**. Không đoán số phiên bản thư viện hoặc trộn các phiên bản AndroidX Credentials không tương thích chỉ vì một blog dùng số mới hơn.

Credential Manager hiện có các tính năng và overload khác nhau giữa phiên bản. Khi nâng library, đối chiếu tài liệu API tương ứng; một bài học không thay thế việc xác nhận compile bằng Gradle.

### Không trộn hai Credential Manager khác nhau

Bài này dùng:

```kotlin
import androidx.credentials.CredentialManager
```

Không trộn với `android.credentials.CredentialManager` ở framework trong cùng ví dụ; AndroidX là lớp tương thích được sử dụng ở đây.

## 8. Mô hình trạng thái đăng nhập: credential ≠ session

Một màn đăng nhập không nên chỉ có `isLoggedIn: Boolean`. Cần phân biệt đang gọi provider, đang chờ server, đã có session và lỗi.

```kotlin
sealed interface SignInUiState {
    data object Idle : SignInUiState
    data object ChoosingCredential : SignInUiState
    data object VerifyingWithServer : SignInUiState

    data class Authenticated(
        val accountId: String
    ) : SignInUiState

    data class Error(
        val message: String,
        val allowRetry: Boolean = true
    ) : SignInUiState
}
```

Trong app thực tế, Root ViewModel quan sát `SessionState` từ AuthRepository:

```kotlin
sealed interface SessionState {
    data object Loading : SessionState
    data object SignedOut : SessionState

    data class SignedIn(
        val accountId: String
    ) : SessionState

    data class ReauthenticationRequired(
        val lastAccountId: String?
    ) : SessionState
}
```

**Quan trọng:** `Authenticated` của SignInUiState chỉ được phát **sau khi backend xác minh và SessionStore commit**. Một `GetCredentialResponse` thành công chưa đủ để chuyển tới màn ghi chú.

### Vì sao cần hai state?

- `SignInUiState` mô tả **giao diện của thao tác đăng nhập đang diễn ra**.
- `SessionState` mô tả **phiên của ứng dụng** được xác minh và lưu bền theo chính sách.

Một phiên có thể hết hạn khi người dùng đang ở màn Notes. Lúc đó SessionState chuyển sang ReauthenticationRequired mà không cần mở lại một sign-in request cũ.

## 9. Google ID: bottom sheet ưu tiên tài khoản đã dùng

Một luồng Sign in with Google có thể dùng `GetGoogleIdOption` trong Credential Manager. Để giảm phiền nhiễu, thường bắt đầu với tài khoản đã từng cho phép ứng dụng.

```kotlin
import android.content.Context
import androidx.credentials.CredentialManager
import androidx.credentials.GetCredentialRequest
import androidx.credentials.GetCredentialResponse
import com.google.android.libraries.identity.googleid.GetGoogleIdOption

class GoogleCredentialSource(
    private val manager: CredentialManager
) {
    suspend fun getGoogleIdFromAuthorizedAccount(
        activityContext: Context,
        webClientId: String,
        nonce: String
    ): GetCredentialResponse {
        val option = GetGoogleIdOption.Builder()
            .setServerClientId(webClientId)
            .setFilterByAuthorizedAccounts(true)
            .setAutoSelectEnabled(true)
            .setNonce(nonce)
            .build()

        val request = GetCredentialRequest.Builder()
            .addCredentialOption(option)
            .build()

        return manager.getCredential(
            context = activityContext,
            request = request
        )
    }
}
```

Để tạo manager ở app scope:

```kotlin
val credentialManager = CredentialManager.create(
    applicationContext
)
```

**Điểm cần biết:**

- `webClientId` phải là Web OAuth client ID đúng audience.
- `nonce` được backend/cơ chế xác thực của ứng dụng ràng buộc với một lần đăng nhập. Phải kiểm ở server; không sinh một nonce rồi bỏ qua việc xác minh.
- `setFilterByAuthorizedAccounts(true)` chỉ hiển thị những tài khoản Google đáp ứng tiêu chí đã cho phép.
- `setAutoSelectEnabled(true)` chỉ cho phép chọn tự động **khi các điều kiện sản phẩm/provider thỏa mãn**, không có nghĩa luôn bỏ qua UI hoặc người dùng đã cho phép lần này.
- Nếu không có credential, thường nhận `NoCredentialException`, cần fallback thay vì crash.

**Ngữ cảnh Activity:** khi gọi UI, truyền Activity còn ở foreground. Hướng dẫn Android hiện tại cũng nêu cơ chế `MutableContextWrapper` bọc Activity để xử lý tạo lại cấu hình; nếu dự án dùng cách này, phải giữ wrapper theo vòng đời thích hợp và không giữ Activity chết trong singleton. Không dùng application context làm thay thế cho một Activity đang hiển thị dialog.

## 10. Google ID: tài khoản mới và nút riêng

### Khi không có tài khoản Google đã cho phép

Nếu lời gọi chỉ lọc tài khoản đã cho phép trả `NoCredentialException`, ứng dụng có thể mở luồng có thể chọn tài khoản khác **sau một thao tác phù hợp**:

```kotlin
fun allGoogleAccountRequest(
    webClientId: String,
    nonce: String
): GetCredentialRequest {
    val option = GetGoogleIdOption.Builder()
        .setServerClientId(webClientId)
        .setFilterByAuthorizedAccounts(false)
        .setNonce(nonce)
        .build()

    return GetCredentialRequest.Builder()
        .addCredentialOption(option)
        .build()
}
```

**Không gộp “không có tài khoản” với “người dùng hủy”:** nếu người dùng đã bấm Hủy, không tự mở một dialog mới vô hạn. Cho họ dùng nút Sign in with Google, passkey hoặc form khác.

### Nút “Tiếp tục với Google”

Một nút Google riêng thường dùng `GetSignInWithGoogleOption`:

```kotlin
import androidx.credentials.GetCredentialRequest
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption

fun explicitGoogleButtonRequest(
    webClientId: String,
    nonce: String
): GetCredentialRequest {
    val option = GetSignInWithGoogleOption.Builder(
        serverClientId = webClientId
    )
        .setNonce(nonce)
        .build()

    return GetCredentialRequest.Builder()
        .addCredentialOption(option)
        .build()
}
```

**Nút riêng là đường fallback quan trọng** khi bottom sheet bị dismiss, thiết bị không có tài khoản đã cho phép hoặc Google account cần xác thực lại. Không nên giấu tất cả phương thức đăng nhập phía sau một prompt tự động có thể bị hủy.

Khi hiện nút có nhãn/logo Google, tuân thủ chính sách thương hiệu hiện hành; tránh tự chế logo sai hoặc gây hiểu nhầm rằng Google là nhà phát hành ứng dụng sổ tay.

### Nút riêng và bottom sheet có khác backend không?

Cả hai thường trả về **Google ID token** để backend xác minh. Đường UI khác nhau, nhưng không được có một nhánh dễ dãi “nút Google thì tin luôn email” và một nhánh khác có server verify.

## 11. Xử lý GetCredentialResponse theo loại thực tế

Khi gọi `CredentialManager.getCredential()`, kết quả có thể là:

- `PasswordCredential`.
- `PublicKeyCredential` (passkey authentication response).
- `CustomCredential` của Google ID token hoặc loại provider khác.

Tạo model trung gian **chỉ mang thông tin sang backend**, không được gọi là session:

```kotlin
sealed interface AuthProof {
    class Password(
        val username: String,
        val password: String
    ) : AuthProof

    class GoogleIdToken(
        val idToken: String
    ) : AuthProof

    class PasskeyAssertion(
        val responseJson: String
    ) : AuthProof
}
```

Hàm chuyển dữ liệu:

```kotlin
import androidx.credentials.CustomCredential
import androidx.credentials.GetCredentialResponse
import androidx.credentials.PasswordCredential
import androidx.credentials.PublicKeyCredential
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import com.google.android.libraries.identity.googleid.GoogleIdTokenParsingException

fun extractAuthProof(
    response: GetCredentialResponse
): AuthProof {
    return when (val credential = response.credential) {
        is PasswordCredential -> AuthProof.Password(
            username = credential.id,
            password = credential.password
        )

        is PublicKeyCredential -> AuthProof.PasskeyAssertion(
            responseJson = credential.authenticationResponseJson
        )

        is CustomCredential -> {
            if (
                credential.type ==
                    GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL
            ) {
                try {
                    val google = GoogleIdTokenCredential.createFrom(
                        credential.data
                    )
                    AuthProof.GoogleIdToken(google.idToken)
                } catch (e: GoogleIdTokenParsingException) {
                    throw IllegalArgumentException(
                        "Không đọc được Google ID token.",
                        e
                    )
                }
            } else {
                throw IllegalArgumentException(
                    "Ứng dụng chưa hỗ trợ kiểu credential này."
                )
            }
        }

        else -> throw IllegalArgumentException(
            "Kiểu credential chưa được hỗ trợ."
        )
    }
}
```

**Không log** `password`, `idToken` hoặc `authenticationResponseJson`. Mẫu dùng lớp thường thay vì `data class` cho các proof chứa bí mật để tránh `toString()` tự sinh chứa nguyên văn credential; vẫn tuyệt đối không tự log các field đó. Khi có lỗi, log mã ngoại lệ hoặc mã trạng thái không nhạy cảm, không ghi credential vào Crashlytics hay analytics.

**Không tin client-side parse:** `GoogleIdTokenCredential.createFrom()` chỉ diễn giải dữ liệu do provider trả về; nó **không thay thế kiểm tra chữ ký và claim ở backend**.

**Giới hạn mẫu:** `AuthProof.Password` chứa mật khẩu tạm trong RAM để truyền qua HTTPS. Không lưu đối tượng này trong `SavedStateHandle`, Room, DataStore, Bundle, WorkManager Data hoặc file log; giải phóng tham chiếu sau khi auth hoàn tất.

## 12. Backend là nơi xác nhận cuối cùng

Mọi phương thức đi tới bước **server-side authentication**:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant CM as Credential Manager
    participant APP as AuthRepository
    participant API as Backend
    participant DB as Room/Session

    U->>CM: Chọn passkey/password/Google
    CM-->>APP: Credential / assertion / ID token
    APP->>API: POST /auth/... qua HTTPS
    API->>API: Xác minh theo đúng loại credential
    API-->>APP: Session + accountId (nếu hợp lệ)
    APP->>DB: Lưu session theo chính sách và scope account
    DB-->>U: Mở dữ liệu đúng account
```

### Contract giả định của ứng dụng sổ tay

```http
POST /api/auth/google HTTP/1.1
Host: api.notebook.example
Content-Type: application/json

{
  "idToken": "<google-id-token>",
  "loginAttemptId": "<opaque-attempt-id>"
}
```

Sau xác minh hợp lệ, backend **có thể** trả:

```json
{
  "accountId": "A",
  "accessToken": "<app-access-token>",
  "expiresInSeconds": 900,
  "refreshToken": "<app-refresh-token>"
}
```

Đây là **hợp đồng API giả định để học**, không phải endpoint của Google. Có hệ thống dùng cookie HttpOnly và không trả refresh token trong JSON; lựa chọn thực tế tùy threat model và backend.

**Không dùng Google ID token để gọi API ghi chú** thay `<app-access-token>`; quyền, audience và vòng đời của chúng khác nhau.

### Tránh tin tài khoản từ client

App không được gửi `accountId="A"` rồi yêu cầu server cấp token cho A. Backend phải suy ra tài khoản từ credential đã xác minh và quy tắc liên kết tài khoản được bảo vệ.

Đối với Sign in with Google, backend cần kiểm chữ ký Google, `iss`, `aud`, `exp`, `nonce` nếu được sử dụng và xác định danh tính bằng claim `sub` đáng tin. Email chỉ phục vụ display/account-linking theo policy; không thay `sub` làm khóa nhận dạng Google.

### Nếu đăng nhập lần đầu khi mạng mất

Có thể hiển thị dữ liệu local **đã được phép giữ** theo chính sách offline của sản phẩm nếu có phiên trước được bảo vệ, nhưng không thể tự xác minh **một credential Google mới** với backend khi hoàn toàn không có mạng.

Nếu không có phiên hợp lệ và không có policy offline cho account cũ, UI nên báo “Không thể xác minh đăng nhập khi không có kết nối; thử lại khi có mạng”, không tạo một session giả từ email hoặc token chưa kiểm.


## 13. Digital Asset Links: điều kiện trước khi dùng passkey cho app và web

Passkey dựa trên **WebAuthn/Relying Party**. Một Android app gắn với website không thể tùy ý nhận passkey thuộc website khác.

### Một cấu hình minh họa

Giả sử website quản lý tài khoản ở:

```text
https://accounts.notes.example
```

Relying Party ID giả định là:

```text
accounts.notes.example
```

Tại domain có HTTPS, triển khai file:

```text
https://accounts.notes.example/.well-known/assetlinks.json
```

Nội dung **minh họa** (thay package và SHA thật):

```json
[
  {
    "relation": [
      "delegate_permission/common.get_login_creds"
    ],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.notebook",
      "sha256_cert_fingerprints": [
        "REPLACE_WITH_REAL_SHA256_CERT_FINGERPRINT"
      ]
    }
  }
]
```

**Quan trọng:** JSON chỉ biểu diễn cấu trúc; `REPLACE_WITH_REAL_SHA256_CERT_FINGERPRINT` không phải fingerprint hợp lệ. Cần lấy SHA-256 của chứng chỉ ký app, bao gồm trường hợp Play App Signing dùng chứng chỉ phân phối khác upload key.

### Những điều dễ cấu hình sai

- Đặt `assetlinks.json` ở domain khác RP ID mà không có cơ chế liên kết phù hợp.
- Trả file qua HTTP hoặc redirect không hợp lệ, sai MIME/truy cập.
- Dùng package name debug trong file dành cho bản release.
- Lấy fingerprint của upload key thay vì **app signing certificate** thực tế trên thiết bị.
- Dùng Android OAuth client ID thay cho Web OAuth client ID của Google sign-in.
- Bỏ qua kiểm server về challenge, origin, RP ID hoặc chữ ký WebAuthn.

Cấu hình Digital Asset Links là một phần của **tin cậy giữa website và app**. Nó không cấp session backend và không cho phép bỏ kiểm WebAuthn phía server.

### Trước khi viết code, hãy xác định phạm vi

**Passkey là để đăng nhập vào tài khoản dịch vụ của bạn**, không phải để unlock riêng một hàng Room của N01 mà không có chính sách phân quyền. Nếu user đã có phiên được xác minh từ backend, có thể đăng ký thêm passkey để lần đăng nhập tiếp theo thuận tiện hơn.

## 14. Tạo passkey cho tài khoản đã xác thực

Tạo passkey (*registration*) và sử dụng passkey để đăng nhập (*authentication*) là **hai luồng khác nhau**.

### Thứ tự chuẩn

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant APP as Android app
    participant CM as Credential Manager
    participant API as Backend
    participant DB as Backend account store

    U->>APP: Chọn "Tạo passkey"
    APP->>API: Xin WebAuthn registration options
    API->>API: Sinh challenge và lưu phiên challenge
    API-->>APP: PublicKeyCredentialCreationOptions JSON
    APP->>CM: createCredential(CreatePublicKeyCredentialRequest)
    CM-->>APP: registrationResponseJson
    APP->>API: Gửi response + registration attempt
    API->>API: Kiểm challenge/origin/RP/attestation theo policy
    API->>DB: Lưu credentialId và public key cho account
    API-->>APP: Đăng ký passkey thành công
    APP-->>U: "Đã tạo passkey"
```

**Đừng tạo passkey trước khi backend biết tài khoản nào được đăng ký.** Với thao tác thêm passkey vào tài khoản đang đăng nhập, backend nên yêu cầu session hợp lệ và nếu cần **xác thực lại gần đây (step-up)** để giảm rủi ro thiết bị bị chiếm quyền.

### Mã Android

Giả sử backend trả đúng **registrationOptionsJson** theo WebAuthn. Khi người dùng chủ động chọn tạo passkey:

```kotlin
import android.app.Activity
import androidx.credentials.CreatePublicKeyCredentialRequest
import androidx.credentials.CreatePublicKeyCredentialResponse
import androidx.credentials.CredentialManager

suspend fun createPasskey(
    activity: Activity,
    manager: CredentialManager,
    registrationOptionsJson: String,
    submitRegistration: suspend (String) -> Unit
) {
    val request = CreatePublicKeyCredentialRequest(
        requestJson = registrationOptionsJson
    )

    val response = manager.createCredential(
        context = activity,
        request = request
    )

    val passkeyResponse =
        response as? CreatePublicKeyCredentialResponse
            ?: error("Credential provider trả kiểu không mong đợi.")

    // Server xác minh rồi mới xác nhận hoàn thành.
    submitRegistration(
        passkeyResponse.registrationResponseJson
    )
}
```

Trong ví dụ:

- `submitRegistration` là hàm gọi **backend** xác minh registration response; chưa hiện thực HTTP cụ thể.
- Nên gọi `createPasskey()` trong coroutine có vòng đời phù hợp với màn/Activity; xử lý `CreateCredentialException` để người dùng có fallback.
- Không lưu private key vào Room/DataStore: private key của passkey được quản lý bởi credential provider.
- Backend lưu **public key** và credential ID sau khi xác minh; app không tự đánh dấu đã đăng ký khi `createCredential()` vừa trả response.
- `requestJson` phải lấy từ backend cho lần đăng ký cụ thể, không hardcode cùng challenge cho mọi người dùng.
- Nếu user hủy màn tạo passkey, đó không phải dấu hiệu tài khoản bị xóa; cho tiếp tục dùng phương thức đăng nhập khác.

### Gợi ý sau khi đăng nhập bằng mật khẩu

Sau khi **backend đã xác minh mật khẩu**, có thể hiển thị lời mời “Thêm passkey để đăng nhập nhanh lần sau”. Không tự động tạo passkey trong khi người dùng chưa hiểu hành động nếu UX/chính sách hiện tại không phù hợp; một số phiên bản API có *conditional creation*, nhưng cần thiết kế riêng và kiểm tương thích thay vì giả định mọi thiết bị đều giống nhau.

## 15. Đăng nhập bằng passkey

Khi sign-in, Android cần **authentication request options** có challenge từ backend. Không dùng lại challenge đã dùng ở lần trước.

```json
{
  "challenge": "<server-generated-base64url-challenge>",
  "rpId": "accounts.notes.example",
  "allowCredentials": [],
  "userVerification": "required"
}
```

**Đây là JSON cấu trúc minh họa**, không phải challenge hợp lệ để copy và chạy. `allowCredentials=[]` có thể dùng khi cần discoverable credentials phù hợp policy. Server quyết định challenge, RP ID, user verification và việc hạn chế credential IDs.

### Gọi Credential Manager

```kotlin
import android.app.Activity
import androidx.credentials.CredentialManager
import androidx.credentials.GetCredentialRequest
import androidx.credentials.GetPublicKeyCredentialOption
import androidx.credentials.PublicKeyCredential

suspend fun getPasskeyAssertion(
    activity: Activity,
    manager: CredentialManager,
    authenticationOptionsJson: String
): String {
    val option = GetPublicKeyCredentialOption(
        requestJson = authenticationOptionsJson
    )

    val request = GetCredentialRequest.Builder()
        .addCredentialOption(option)
        .build()

    val response = manager.getCredential(
        context = activity,
        request = request
    )

    val credential = response.credential as? PublicKeyCredential
        ?: error("Không nhận được passkey assertion.")

    return credential.authenticationResponseJson
}
```

Backend sau đó phải xác minh:

- Challenge trùng một yêu cầu còn hiệu lực và chỉ dùng theo chính sách.
- Credential ID thuộc tài khoản được phép.
- Chữ ký bằng public key đã lưu, dữ liệu xác thực WebAuthn và các flag cần thiết.
- RP ID hash và origin hợp lệ.
- User presence / user verification theo yêu cầu.
- Signature counter và chính sách chống cloning nếu áp dụng.
- Chỉ sau xác minh mới tạo session cho account tương ứng.

**Không tự decode base64url rồi tin rằng có thể đăng nhập.** JSON assertion là dữ liệu cần xác minh bằng WebAuthn server implementation đúng chuẩn.

### Passkey + mật khẩu trong cùng request

Nếu backend hỗ trợ **cả hai**, có thể hiển thị hai loại credential trong cùng chooser:

```kotlin
import androidx.credentials.GetCredentialRequest
import androidx.credentials.GetPasswordOption
import androidx.credentials.GetPublicKeyCredentialOption

fun passkeyOrPasswordRequest(
    authenticationOptionsJson: String
): GetCredentialRequest =
    GetCredentialRequest.Builder()
        .addCredentialOption(
            GetPublicKeyCredentialOption(
                requestJson = authenticationOptionsJson
            )
        )
        .addCredentialOption(
            GetPasswordOption()
        )
        .build()
```

Lúc này response có thể là `PublicKeyCredential` **hoặc** `PasswordCredential`; dùng hàm `extractAuthProof()` ở mục 11 để phân loại. Không được ép cast mọi response sang passkey.

### Tại sao cần gọi backend trước chooser?

Passkey cần **challenge do server cấp** để chống replay. Không có mạng hoặc endpoint challenge thất bại thì không thể thực hiện một passkey sign-in mới theo flow server này. Có thể cho người dùng mở **ghi chú cache thuộc phiên trước** theo chính sách offline, nhưng không tự đánh dấu backend đã xác minh passkey.

## 16. Mật khẩu đã lưu và form thủ công

Credential Manager có thể đưa mật khẩu đã lưu ra cho ứng dụng mà không phải tự xây trình quản lý mật khẩu.

```kotlin
import android.app.Activity
import androidx.credentials.CredentialManager
import androidx.credentials.GetCredentialRequest
import androidx.credentials.GetPasswordOption
import androidx.credentials.PasswordCredential

suspend fun getSavedPassword(
    activity: Activity,
    manager: CredentialManager
): PasswordCredential {
    val request = GetCredentialRequest.Builder()
        .addCredentialOption(GetPasswordOption())
        .build()

    val response = manager.getCredential(
        context = activity,
        request = request
    )

    return response.credential as? PasswordCredential
        ?: error("Không nhận được mật khẩu đã lưu.")
}
```

Sau đó gửi **username/password qua HTTPS** tới backend. Không so sánh mật khẩu với một hash tự lưu trong Android để tự công nhận tài khoản đã đăng nhập; backend phải có cơ chế xác thực, rate limit, bảo vệ brute force, lockout/risk policy phù hợp.

### Form thủ công vẫn cần thiết

```kotlin
@Composable
fun ManualPasswordForm(
    username: String,
    password: String,
    onUsernameChanged: (String) -> Unit,
    onPasswordChanged: (String) -> Unit,
    onSubmit: () -> Unit,
    busy: Boolean
) {
    Column {
        OutlinedTextField(
            value = username,
            onValueChange = onUsernameChanged,
            label = { Text("Email hoặc tên đăng nhập") },
            enabled = !busy
        )
        OutlinedTextField(
            value = password,
            onValueChange = onPasswordChanged,
            label = { Text("Mật khẩu") },
            visualTransformation = PasswordVisualTransformation(),
            enabled = !busy
        )
        Button(
            onClick = onSubmit,
            enabled = !busy &&
                username.isNotBlank() &&
                password.isNotBlank()
        ) {
            Text("Đăng nhập")
        }
    }
}
```

Đoạn này chỉ minh họa UI, cần import Compose Foundation/layout, Material3 TextField/Button/Text và `androidx.compose.ui.text.input.PasswordVisualTransformation` tương ứng. Để hoàn thiện, thêm keyboard options, accessibility, string resources, phản hồi lỗi và nút hiện/ẩn mật khẩu theo UX. **Không lưu mật khẩu vào `rememberSaveable` hoặc SavedStateHandle** vì chúng có thể được đưa vào saved state/Bundle; chỉ giữ tạm khi người dùng nhập.

### Lưu mật khẩu vào provider sau khi đăng nhập thành công

Khi người dùng **đăng nhập/đăng ký mật khẩu thành công tại backend**, có thể cho provider lưu credential:

```kotlin
import android.app.Activity
import androidx.credentials.CreatePasswordRequest
import androidx.credentials.CredentialManager

suspend fun offerToSavePassword(
    activity: Activity,
    manager: CredentialManager,
    username: String,
    password: String
) {
    manager.createCredential(
        context = activity,
        request = CreatePasswordRequest(
            id = username,
            password = password
        )
    )
}
```

**Quan trọng:** phản hồi thành công của `CreatePasswordRequest` có nghĩa credential được xử lý theo provider, **không** tạo ra phiên đăng nhập backend. Luồng lưu này **không** thay thế cuộc gọi server xác thực. Bắt lỗi tạo credential; nếu người dùng bỏ qua lưu mật khẩu, phiên đã đăng nhập vẫn có thể tiếp tục.

Không lưu bản sao plaintext mật khẩu trong Room, Preferences DataStore, logging, WorkManager input hoặc SharedPreferences.

## 17. Google ID token: nonce và xác minh server

### Mã tạo nonce ngẫu nhiên an toàn

Một cách tạo nonce để dùng với `GetGoogleIdOption` hoặc nút Google:

```kotlin
import android.util.Base64
import java.security.SecureRandom

fun generateGoogleNonce(byteLength: Int = 32): String {
    require(byteLength >= 16)

    val bytes = ByteArray(byteLength)
    SecureRandom().nextBytes(bytes)

    return Base64.encodeToString(
        bytes,
        Base64.URL_SAFE or
            Base64.NO_WRAP or
            Base64.NO_PADDING
    )
}
```

**Cần ràng buộc nonce với một login attempt ở backend**. Ví dụ:

1. Client yêu cầu backend `POST /auth/google/begin`.
2. Backend trả `attemptId` và `nonce` được liên kết, còn hạn.
3. App đưa nonce vào `GetGoogleIdOption`.
4. Credential Manager trả Google ID token.
5. App gửi `idToken + attemptId` tới backend.
6. Backend xác minh nonce trong ID token bằng nonce đã lưu, đồng thời kiểm signature, issuer, audience, expiry và anti-replay theo policy.
7. Backend suy ra account bằng claim Google `sub` đáng tin, sau đó cấp session riêng.

Nếu app tự sinh nonce, phải có cách an toàn để **đăng ký nonce này với backend trước khi nó được sử dụng** và ngăn client tự chọn lại cùng nonce không giới hạn. Không chỉ so sánh nonce trong client rồi tin token.

### Giá trị cần kiểm

| Claim / yếu tố | Kiểm tra | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Chữ ký Google | Kiểm theo public keys, thư viện verifier đúng chuẩn | Token giả |
| `iss` | Issuer Google được chấp nhận | Token từ issuer không hợp lệ |
| `aud` | Web client ID của ứng dụng | Token cấp cho app khác |
| `exp` / thời gian | Chưa hết hạn; kiểm thêm thời gian hợp lệ theo policy | Replay token cũ |
| `nonce` | Đúng login attempt còn hiệu lực | Replay/mix-up luồng |
| `sub` | Định danh Google ổn định | Trộn hai tài khoản có email giống/đổi |
| `email_verified` | Khi quyết định gắn email theo policy | Tin một email chưa được xác nhận |
| Account linking | Quyết định gắn vào account A/B sau xác minh và consent | Chiếm tài khoản khi ghép theo email tùy tiện |

**ID token khác OAuth access token**: ID token chứng minh danh tính với đối tượng nhận cụ thể khi được server xác minh; access token dùng cấp quyền cho tài nguyên của một API có scope/audience khác.

### Khi người dùng đổi Google account

Nếu tài khoản Google khác được chọn, **không giữ nguyên accountId A bằng biến nhớ cũ**. Chỉ sau khi backend trao đổi ID token mới, app mới biết accountId được cấp. Có thể là A nếu backend đã liên kết danh tính, hoặc B nếu là một account khác.

## 18. AuthRepository: trao đổi proof thành session có kiểu

Để bài học rõ ràng, định nghĩa hợp đồng giả giữa app và backend:

```kotlin
data class AppSession(
    val accountId: String,
    val accessToken: String,
    val refreshToken: String?,
    val expiresAtEpochMillis: Long
)

interface NotebookAuthApi {
    suspend fun signInWithPassword(
        username: String,
        password: String
    ): AppSession

    suspend fun signInWithGoogle(
        idToken: String,
        attemptId: String
    ): AppSession

    suspend fun signInWithPasskey(
        assertionJson: String,
        attemptId: String
    ): AppSession
}

interface AppSessionStore {
    suspend fun replaceSession(session: AppSession)
    suspend fun clearSession()
}
```

Các interface này **không phải API của Credential Manager**; đây là lớp nghiệp vụ do ứng dụng tự triển khai với Retrofit/OkHttp, HTTPS và storage bảo vệ. Code minh họa dùng AppSession chứa token để ngắn gọn; trong production, không đưa object này lên UI hoặc analytics.

### Hàm trao đổi credential

```kotlin
class AuthRepository(
    private val api: NotebookAuthApi,
    private val store: AppSessionStore
) {
    suspend fun exchange(
        proof: AuthProof,
        attemptId: String?
    ): String {
        val session = when (proof) {
            is AuthProof.Password ->
                api.signInWithPassword(
                    username = proof.username,
                    password = proof.password
                )

            is AuthProof.GoogleIdToken ->
                api.signInWithGoogle(
                    idToken = proof.idToken,
                    attemptId = requireNotNull(attemptId)
                )

            is AuthProof.PasskeyAssertion ->
                api.signInWithPasskey(
                    assertionJson = proof.responseJson,
                    attemptId = requireNotNull(attemptId)
                )
        }

        require(session.accountId.isNotBlank()) {
            "Backend không cấp account ID hợp lệ."
        }

        // Chỉ ghi session trả về từ backend đã xác minh.
        store.replaceSession(session)

        return session.accountId
    }
}
```

**Điều kiện then chốt:** ở hàm trên, `api` phải dùng backend đã xác thực qua TLS, tự kiểm nội dung response và quy tắc bảo mật. Một `AppSession` giả lập được tạo trong UI **không** được chấp nhận như session hợp lệ chỉ vì `accountId` không rỗng.

**Khi thay session A bằng B** cần một quy trình điều phối account switch ở mức ứng dụng, không chỉ gọi `replaceSession()` rồi để UI của A sống tiếp. Mục 24 sẽ trình bày.

### Không để hai lượt đăng nhập ghi đè nhau

Giả sử người dùng nhấn Google hai lần: attempt 1 chọn A và attempt 2 chọn B. Nếu response A đến sau response B, mà cả hai tự gọi `replaceSession()`, account A có thể ghi đè lựa chọn B.

Giải pháp: dùng một **login attempt ID/generation** và chỉ chấp nhận response của **attempt hiện hành**; vô hiệu hóa nút trong khi đang chờ, hủy tác vụ cũ khi chuyển sang attempt khác và kiểm generation **ngay trước khi commit session**. Nếu có nhiều entry point đăng nhập, giới hạn cạnh tranh ở một lớp điều phối dùng chung, không chỉ dựa vào `busy` của một nút riêng.

## 19. Điều phối một login attempt an toàn

Định nghĩa lỗi ở tầng UI:

```kotlin
sealed interface CredentialOutcome {
    data class Received(
        val proof: AuthProof,
        val attemptId: String?
    ) : CredentialOutcome

    data object Cancelled : CredentialOutcome
    data object NoMatch : CredentialOutcome
    data class Unavailable(val explanation: String) : CredentialOutcome
}
```

Một coordinator có thể gọi Credential Manager và trả outcome mà **chưa tự đăng nhập**:

```kotlin
import android.app.Activity
import androidx.credentials.CredentialManager
import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialException
import androidx.credentials.exceptions.NoCredentialException
import kotlinx.coroutines.CancellationException

class CredentialSignInCoordinator(
    private val manager: CredentialManager
) {
    suspend fun request(
        activity: Activity,
        request: GetCredentialRequest,
        attemptId: String? = null
    ): CredentialOutcome {
        return try {
            val response = manager.getCredential(
                context = activity,
                request = request
            )
            CredentialOutcome.Received(
                proof = extractAuthProof(response),
                attemptId = attemptId
            )
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (cancel: GetCredentialCancellationException) {
            CredentialOutcome.Cancelled
        } catch (missing: NoCredentialException) {
            CredentialOutcome.NoMatch
        } catch (error: GetCredentialException) {
            CredentialOutcome.Unavailable(
                "Không thể mở trình chọn tài khoản."
            )
        } catch (error: IllegalArgumentException) {
            // Kiểu credential lạ hoặc Google ID token parse thất bại.
            CredentialOutcome.Unavailable(
                "Không đọc được thông tin đăng nhập đã chọn."
            )
        }
    }
}
```

**Điểm giới hạn của mã:** `extractAuthProof()` có thể ném `IllegalArgumentException` cho credential không nhận diện hoặc Google token không parse được; production coordinator cần bắt lỗi **dữ liệu/loại credential không hỗ trợ** và hiển thị fallback tương ứng, không crash. Nó vẫn không được nuốt `CancellationException` của coroutine.

### Tại sao không lưu Activity trong coordinator?

Coordinator chỉ nhận `Activity` cho **một lần gọi**; không giữ property `private val activity` trong singleton hoặc ViewModel lâu dài. Khi Activity bị destroy/recreate, luồng UI có thể bị hủy hoặc framework/AndroidX xử lý tiếp tùy phiên bản; thiết kế phải có đường đăng nhập lại, không giữ tham chiếu đến Activity cũ.

### Chống request lặp

Ở cấp màn hình, trạng thái `ChoosingCredential` / `VerifyingWithServer` dùng để disable nút. Ở cấp coordinator, nếu có nhiều nơi cùng gọi, dùng Mutex/attempt generation thích hợp.

**Không tự hứa “exactly once login” dựa trên một Boolean.** Backend cũng cần chặn reuse challenge và trao đổi credential không hợp lệ.

## 20. Compose route: khởi động picker từ hành động rõ ràng

Một ví dụ cho người dùng bấm nút Google. Ở đây **hoàn toàn không gọi Credential Manager trong thân Composable**.

```kotlin
import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.platform.LocalContext
import kotlinx.coroutines.launch

fun Context.findHostActivity(): Activity? {
    var current: Context = this

    while (current is ContextWrapper) {
        if (current is Activity) return current
        current = current.baseContext
    }

    return current as? Activity
}

@Composable
fun GoogleSignInButton(
    coordinator: CredentialSignInCoordinator,
    request: GetCredentialRequest,
    busy: Boolean,
    onOutcome: (CredentialOutcome) -> Unit
) {
    val activity = LocalContext.current.findHostActivity()
    val scope = rememberCoroutineScope()

    Button(
        enabled = !busy && activity != null,
        onClick = {
            val host = activity ?: return@Button
            scope.launch {
                onOutcome(
                    coordinator.request(
                        activity = host,
                        request = request
                    )
                )
            }
        }
    ) {
        Text("Tiếp tục với Google")
    }
}
```

**Lưu ý tích hợp:** `request` được truyền từ caller đã bắt đầu một login attempt và tạo nonce phù hợp ở backend. Với `GetGoogleIdOption`, có thể dùng cùng component và label khác (“Dùng tài khoản đã lưu”) nếu đúng UX.

- `rememberCoroutineScope()` gắn với composition, có thể hủy khi màn bị tháo.
- `onOutcome` đưa proof cho ViewModel/AuthRepository gọi backend; không phải callback báo login thành công.
- `busy` ngăn người dùng bấm lại khi một lượt đang hoạt động, nhưng cần thêm khóa ở coordinator nếu nhiều entry point.
- Không truyền token/credential vào `rememberSaveable`.
- Trong bản đầy đủ, tách component giao diện thuần khỏi route có Activity và coordinator để preview/test dễ hơn.
- Nếu user bấm nút khi chưa có backend login attempt hợp lệ, hãy tạo attempt trước, không tự dùng nonce mẫu hardcode.

### Không chạy tự động vô hạn

Sai:

```kotlin
@Composable
fun WrongSignInScreen() {
    // Sai: một lời gọi credential ở đây bị gắn với recomposition.
    // credentialManager.getCredential(...)
}
```

Nếu cần thử hiện bottom sheet một lần khi vào màn sign-in, dùng `LaunchedEffect` hoặc bộ điều phối theo lifecycle cùng flag “đã thử cho phiên UI này”, **không tự gọi lại sau cancellation**. Bảo đảm còn nút riêng cho người dùng chọn lại.

## 21. Xử lý ngoại lệ để người dùng luôn có đường đi tiếp

Phân loại lỗi giúp UX chính xác:

| Tình huống | Dấu hiệu | Hành động |
| --- | --- | --- |
| Người dùng hủy | `GetCredentialCancellationException` | Giữ màn đăng nhập, không gọi lại ngay |
| Không tìm thấy credential | `NoCredentialException` | Hiện Google button, form thủ công, tạo tài khoản |
| Provider không hỗ trợ | `GetCredentialUnsupportedException` hoặc trường hợp tương tự | Giải thích và đưa phương thức khác |
| Thiếu provider/config | `GetCredentialProviderConfigurationException` | Kiểm dependency/config khi phát triển; fallback UI |
| Gián đoạn | `GetCredentialInterruptedException` | Cho người dùng thử lại, không loop |
| Google token không parse được | `GoogleIdTokenParsingException` | Không gửi token rỗng; cập nhật thư viện/config |
| Passkey request lỗi | `GetPublicKeyCredentialDomException` | Kiểm challenge/RP/Digital Asset Links; fallback |
| Backend 401 cho credential | Xác thực từ server thất bại | Không tạo session; thông báo phù hợp |
| Backend 503 hoặc offline | Lỗi mạng/server | Không tự coi credential sai; cho thử khi có mạng |
| Người dùng hủy tạo passkey | `CreateCredentialCancellationException` | Giữ phiên hiện hành, không báo tạo thành công |
| Không có credential provider | `CreateCredentialNoCreateOptionException` hoặc cấu hình thiếu | Cho dùng phương thức khác, không crash |

Tên exception và hành vi chi tiết có thể thay đổi theo phiên bản AndroidX và provider. **Không viết catch `Throwable` rồi chuyển mọi lỗi thành “Sai mật khẩu”**; như vậy che cả lỗi cấu hình, mất mạng và lỗi lập trình.

### Quy tắc retry

- **Không** tự mở lại provider UI ngay sau khi user bấm Hủy.
- **Có thể** cho thử lại khi bị gián đoạn và người dùng chủ động bấm.
- 401 do password sai là lỗi kiểm chứng đăng nhập; không retry không giới hạn.
- 429 nên tuân thủ backoff/rate-limit từ backend.
- Passkey WebAuthn challenge hết hạn cần **xin challenge mới**, không reuse cũ.
- Token Google hết hạn cần lấy một credential response mới theo flow thích hợp, không cố gửi lại token đã cũ.

### Không có mạng khác với không có tài khoản

Nếu backend lỗi 503 trong lúc đã có Google ID token, câu trả lời đúng là “Chưa xác minh được đăng nhập; thử lại khi có mạng”, không phải “Tài khoản Google không tồn tại”. Thông điệp này quan trọng vì người dùng có thể có ghi chú offline đang chờ đồng bộ.


## 22. Quản lý session sau khi backend xác minh

Credential Manager **không quản lý access token/refresh token của API sổ tay**. Sau khi backend cấp phiên, app cần một `SessionRepository` thực hiện:

1. Lưu và truy xuất phiên theo chính sách bảo mật.
2. Phát `SessionState` cho ViewModel và Navigation.
3. Biết `accountId` của phiên hiện hành.
4. Làm mới access token theo cơ chế refresh hợp lệ.
5. Phân biệt lỗi mạng tạm với refresh token bị thu hồi.
6. Đăng xuất và đổi tài khoản mà không để token cũ bị dùng nhầm.

### Lưu token ở đâu?

| Loại dữ liệu | Gợi ý lưu | Không nên |
| --- | --- | --- |
| Access token ngắn hạn | Trong RAM khi phù hợp; storage bảo vệ nếu cần tồn tại qua process death | Log, SavedStateHandle, Intent extras |
| Refresh token dài hạn | Thiết kế lưu trữ **mã hóa, có khóa được bảo vệ** theo threat model, có rotation và revoke | Plaintext Preferences DataStore, plain SharedPreferences, Room chưa mã hóa |
| `accountId` / trạng thái hiển thị | Lưu state theo phiên, hoặc metadata nhỏ không nhạy cảm theo policy | Dùng account ID làm “mật khẩu” |
| Password/passkey private key | Do credential provider quản lý khi được người dùng cho phép | Tự copy passkey private key vào Room/SQLite |
| Outbox của sổ tay | Room, có `accountId` và cơ chế auth theo account | Gửi bằng token của tài khoản đang mở nếu owner khác |
| Ghi chú local riêng tư | Room/storage với chính sách quyền riêng tư/encryption thích hợp | Hiển thị mặc định sau logout khi chưa được phép |

**Preferences DataStore không tự mã hóa dữ liệu.** Nếu dùng DataStore để ghi refresh token không mã hóa, đó không phải giải pháp bảo mật chỉ vì file nằm trong vùng private. Cần một lớp storage mã hóa có key lifecycle rõ ràng (thường dựa trên Android Keystore/giải pháp được kiểm chứng), chính sách backup và mất khóa, và không chép ví dụ mã hóa tự chế từ Internet.

### Một SessionRepository tối giản

```kotlin
import kotlinx.coroutines.flow.StateFlow

interface SessionRepository {
    val state: StateFlow<SessionState>

    suspend fun saveVerifiedSession(session: AppSession)
    suspend fun accessTokenFor(accountId: String): String?
    suspend fun signOutCurrent()
}
```

Trong triển khai thật:

- `saveVerifiedSession()` chỉ được gọi **sau backend xác minh credential**.
- Khi refresh token hết hiệu lực, chuyển state sang `ReauthenticationRequired`.
- `accessTokenFor("A")` **không bao giờ** trả token chỉ thuộc B.
- Có thể dùng `Mutex` hoặc cơ chế tương đương để tránh nhiều request 401 cùng làm refresh token một lúc.
- Token refresh/rotation cần cập nhật atomically; nếu server thay refresh token, không giữ hai bản mà không có chính sách.

### 401 khác mất mạng

**401 hợp lệ từ backend** có thể cho biết cần xác thực lại; nhưng nếu chính sách có refresh token, tầng client có thể thử refresh an toàn theo contract. **IOException/timeout** không chứng minh token đã hết hiệu lực; đừng xóa phiên chỉ vì điện thoại mất Internet.

### Trạng thái session khi mạng mất

Nếu app đã từng xác thực thành công và có dữ liệu cache của tài khoản A, sản phẩm có thể **cho phép đọc/sửa offline** theo policy. Tuy nhiên cần xác định:

- Có yêu cầu mở khóa ứng dụng lại trên thiết bị không?
- Session cũ có được chấp nhận offline trong bao lâu?
- Có dữ liệu nào bắt buộc kiểm quyền online trước khi hiển thị không?
- Nếu server thu hồi quyền khi app đang offline, app không thể biết ngay; threat model phải ghi nhận giới hạn.
- Khi đổi B → A hoặc logout, không được dùng một Boolean `wasSignedIn=true` để mở dữ liệu của A cho B.

**Offline-first không đồng nghĩa vô hiệu hóa kiểm soát quyền truy cập.**

## 23. Đăng xuất: xóa phiên app và thông báo credential provider

Đăng xuất là một chuỗi hành động nghiệp vụ, không đơn thuần là `navController.navigate("login")`.

Luồng điển hình:

1. Ngăn hành động ghi mới của phiên cũ và gắn session generation mới.
2. Xóa/vô hiệu hóa access token và refresh token cục bộ theo chính sách.
3. Gọi revoke/logout server khi có thể, xử lý nếu mạng mất và token trước đó cần được thu hồi; không hứa revoke đã hoàn thành khi chưa có ACK.
4. Thông báo Credential Manager để provider **xóa trạng thái phiên gợi ý hiện hành**.
5. Đưa UI sang màn đăng nhập và không hiển thị dữ liệu account cũ trong phiên mới.
6. Áp dụng chính sách cho **ghi chú/draft/outbox chưa đồng bộ**; không tự xóa dữ liệu người dùng ngoài ý muốn.

### clearCredentialState

```kotlin
import androidx.credentials.ClearCredentialStateRequest
import androidx.credentials.CredentialManager
import androidx.credentials.exceptions.ClearCredentialException

suspend fun clearProviderSignInState(
    manager: CredentialManager
): Boolean {
    return try {
        manager.clearCredentialState(
            ClearCredentialStateRequest()
        )
        true
    } catch (error: ClearCredentialException) {
        // App session phải vẫn bị vô hiệu hóa tại client
        // dù không xóa được provider active state.
        false
    }
}
```

**Cách hiểu đúng:** `clearCredentialState()` giúp credential providers biết app đã đăng xuất để lần chọn credential sau hiện các tùy chọn phù hợp. Nó **không** xóa mật khẩu hoặc passkey do người dùng lưu trong trình quản lý mật khẩu, **không** thay `signOutCurrent()`, và **không** tự revoke access/refresh token phía backend.

Cũng không nên dùng `clearCredentialState()` khi người dùng chỉ rời màn hình hoặc một request mạng thất bại tạm thời.

### Vấn đề Restore Credentials trong các app hỗ trợ tính năng này

Một số phiên bản Credential Manager còn hỗ trợ **Restore Credentials** để khôi phục phiên trên thiết bị mới. Đây là **tính năng riêng**, không đồng nhất với passkey sign-in thông thường.

Nếu ứng dụng **có tạo restore credential**, đăng xuất có thể cần **hai bước clear riêng**: xóa active credential state và xóa restore credential theo request type `TYPE_CLEAR_RESTORE_CREDENTIAL`, đồng thời thu hồi credential ID tương ứng trên backend. `ClearCredentialStateRequest()` mặc định **không bảo đảm xóa restore key**. Cần dùng đúng API/version mà app đã triển khai; bài này **không tự bật Restore Credentials**.

### Tại sao logout cần quan tâm outbox?

Tài khoản A có thể có 3 lệnh chưa gửi khi offline. Nếu người dùng logout A:

- Không dùng token B để gửi chúng.
- Không vô tình xóa lệnh theo mặc định rồi báo mọi ghi chú đã sync.
- Nếu sản phẩm buộc xóa cache khi logout, phải có thông báo/cơ chế xử lý rõ ràng với dữ liệu chưa đồng bộ trước khi xóa, tùy yêu cầu bảo mật.
- Với chính sách giữ dữ liệu account-scoped local, phải khóa truy cập phù hợp và chỉ resume queue của A khi có auth hợp lệ cho A.

## 24. Đổi tài khoản A → B: nguyên tắc không trộn dữ liệu

Giả sử:

- A có `N01` trong Room, title **“Ôn Compose”**, và 2 outbox command chưa gửi.
- B có một ghi chú cũng mang `noteId="N01"`, title **“Lịch mua sắm”**.
- Người dùng đang đăng nhập A, rồi chọn đăng nhập B từ Credential Manager.

**Không dùng tên ghi chú hoặc noteId đơn để phân quyền.** Cả A và B có cùng ID N01, nhưng đó là hai tài nguyên khác nhau.

### Entity và DAO minh họa

```kotlin
import androidx.room.Entity
import androidx.room.Query
import androidx.room.Dao
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String
)

@Dao
interface NoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
        ORDER BY noteId
        """
    )
    fun observeForAccount(
        accountId: String
    ): Flow<List<NoteEntity>>
}
```

DAO phải lọc account được xác minh; tuy nhiên **thực sự bảo mật** còn yêu cầu tầng điều phối session/người dùng không được chọn accountId tùy ý để vượt quyền.

### SessionState điều khiển nguồn dữ liệu

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest

fun observeCurrentAccountNotes(
    sessionStates: Flow<SessionState>,
    dao: NoteDao
): Flow<List<NoteEntity>> =
    sessionStates.flatMapLatest { state ->
        when (state) {
            is SessionState.SignedIn ->
                dao.observeForAccount(state.accountId)

            else -> kotlinx.coroutines.flow.flowOf(emptyList())
        }
    }
```

`flatMapLatest` sẽ ngừng thu Flow của A khi SessionState đổi sang B và thay nguồn quan sát theo B. **Lưu ý về bảo mật UI:** phát `emptyList()` cho trạng thái SignedOut chỉ là một ví dụ nguồn dữ liệu; màn hình thật nên hiển thị **SignedOut/Loading** riêng và **không render snapshot của A** trong quá trình chuyển account.

Có thể dùng `mapLatest` / `flatMapLatest` với `@OptIn(ExperimentalCoroutinesApi::class)` tùy phiên bản kotlinx.coroutines được dùng.

### Ba rào chắn cần giữ

1. **UI source:** Root/NavGraph được scope theo phiên/account; chuyển account phải dọn/đổi collector đúng, tránh state cũ hiển thị trước khi B loaded.
2. **Repository:** mọi query và thao tác ghi gắn account được xác thực; không lấy `accountId` từ deep link không kiểm chứng.
3. **Worker:** lấy token đúng account đã lưu trong command; nếu không có phiên A, dừng/park lệnh A, không tự dùng token B.

### Response đến muộn

Một Google login attempt A có thể hoàn tất **sau** khi người dùng đã chọn B. Dùng login generation để từ chối response stale ngay trước khi commit session. Tương tự, một API GET notes của A đến sau khi UI đã chuyển B không được chèn dữ liệu A vào state B.

Đừng chỉ hủy coroutine mà bỏ kiểm identity ở tầng ghi Room; một request có thể đã hoàn tất ở backend trước khi cancellation và callback/worker vẫn có thể chạy ở một phạm vi khác.

## 25. WorkManager: đồng bộ đúng session, không giữ token cũ trong InputData

Ứng dụng sổ tay có outbox cho các thao tác CREATE/UPDATE/DELETE ghi chú. Khi WorkManager chạy sau nhiều giờ, token có thể đã đổi hoặc người dùng đã logout.

### Sai

```kotlin
val data = workDataOf(
    "accountId" to accountId,
    "accessToken" to accessToken // Sai: không đưa token vào WorkData.
)
```

### Đúng về kiến trúc

```kotlin
data class OutboxCommand(
    val commandId: String,
    val accountId: String,
    val payloadJson: String
)

sealed interface SyncAuthDecision {
    data class Ready(val accessToken: String) : SyncAuthDecision
    data object NeedsLogin : SyncAuthDecision
}

suspend fun authForCommand(
    command: OutboxCommand,
    sessions: SessionRepository
): SyncAuthDecision {
    val token = sessions.accessTokenFor(command.accountId)
        ?: return SyncAuthDecision.NeedsLogin

    return SyncAuthDecision.Ready(token)
}
```

Trong thực tế cần:

- Lấy token mới nhất/được refresh hợp lệ **ngay trước request**, không cache access token ở Worker đầu giờ rồi dùng sau nhiều giờ.
- Gắn token với **accountId của command**, không account vừa được người dùng chọn tại thời điểm worker chạy.
- Nếu token đã bị revoke, park command theo chính sách và đưa UI về ReauthenticationRequired.
- Với timeout/503, retry an toàn theo backoff và idempotency, không tự xóa outbox.
- Không xem `WorkManager.Result.success()` là tất cả dữ liệu đã sync; chỉ server ACK và Room commit mới xác nhận nghiệp vụ.
- Khi lệnh còn SENDING sau crash, phải xử lý trạng thái chưa rõ kết quả server, không gửi trùng bằng ID mới.

### Hai phiên trên cùng thiết bị?

Nếu app có chế độ **đa tài khoản đăng nhập đồng thời**, SessionRepository có thể lưu các phiên hợp lệ cho nhiều account theo chính sách, nhưng mọi token phải được tách rõ. Nếu app chỉ cho **một account active**, worker của A phải chờ khi B active và phiên A không còn hợp lệ.

Không dùng Credential Manager trong Worker để mở UI đăng nhập không có Activity đang foreground. Đăng nhập lại là việc người dùng thực hiện ở một màn hình thích hợp.

## 26. Điều hướng Compose theo phiên đã xác minh

Root UI lấy SessionState, không tự coi Google credential là trạng thái sign-in hoàn tất.

```kotlin
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.flow.StateFlow

@Composable
fun NotebookRoot(
    sessionState: StateFlow<SessionState>,
    signInScreen: @Composable () -> Unit,
    notesScreen: @Composable (String) -> Unit
) {
    val state by sessionState.collectAsStateWithLifecycle()

    when (val current = state) {
        SessionState.Loading ->
            CircularProgressIndicator()

        SessionState.SignedOut ->
            signInScreen()

        is SessionState.ReauthenticationRequired -> {
            Text("Cần xác thực lại tài khoản.")
            signInScreen()
        }

        is SessionState.SignedIn ->
            notesScreen(current.accountId)
    }
}
```

**Giới hạn:** `NotebookRoot` là ví dụ điều phối UI, không phải giải pháp đầy đủ cho NavHost, back stack, deep link hay animation. Trong ứng dụng thật cần dọn back stack có chứa dữ liệu nhạy cảm khi logout/switch và sử dụng **key theo account/session generation** cho graph hoặc owner phù hợp để không giữ ViewModel A khi chuyển B.

### Nói gì khi đăng nhập thành công nhưng chưa tải ghi chú?

- “Đã đăng nhập tài khoản A. Đang tải ghi chú...” nếu cache A chưa có.
- “Đang ngoại tuyến. Bạn vẫn có thể xem ghi chú đã lưu trên thiết bị.” nếu policy cho phép đọc local.
- “Đã đăng nhập. Chưa có ghi chú trên thiết bị.” nếu local empty nhưng chưa sync lần đầu.
- “Đã đồng bộ” **chỉ khi** quá trình sync đã được server xác nhận theo metadata; đăng nhập thành công không tự hoàn tất outbox.

Không nhầm **SignedIn** với **NotesSynced**.

## 27. Kiểm thử Credential Manager bằng cách tách biên hệ thống

Không nên cố giả lập toàn bộ UI hệ thống bằng một fake credential luôn trả về success. Kiểm thử ở ba tầng:

**Tầng 1 — logic Kotlin thuần:**

- Mapping credential → `AuthProof`.
- Chọn fallback khi NoCredential/Cancelled.
- AuthRepository chỉ ghi session sau backend success.
- Không commit response stale khi login generation thay đổi.

**Tầng 2 — tích hợp API/Repository:**

- MockWebServer kiểm endpoint nhận Google ID token/attemptId, password hoặc passkey assertion.
- Backend fake trả 401/403/429/503 và response session giả hợp lệ.
- Room test kiểm account A/B không trộn; outbox không dùng token sai.

**Tầng 3 — thiết bị/emulator:**

- Dùng tài khoản/credential provider thực hoặc môi trường test có cấu hình an toàn.
- Test hiển thị UI, hủy/đổi phương thức, cấu hình assetlinks, khóa màn hình/passkey và app lifecycle.
- Test việc thực sự gọi Credential Manager; unit fake không chứng minh provider của Android hoạt động đúng.

### Tạo seam để test Credential Manager

```kotlin
import android.app.Activity
import androidx.credentials.GetCredentialRequest
import androidx.credentials.GetCredentialResponse

interface CredentialPicker {
    suspend fun get(
        activity: Activity,
        request: GetCredentialRequest
    ): GetCredentialResponse
}

class AndroidCredentialPicker(
    private val manager: CredentialManager
) : CredentialPicker {
    override suspend fun get(
        activity: Activity,
        request: GetCredentialRequest
    ): GetCredentialResponse =
        manager.getCredential(
            context = activity,
            request = request
        )
}
```

Trong unit test, thay `CredentialPicker` bằng fake trả `GetCredentialResponse` hợp lệ, hoặc ném exception tương ứng. Nhờ đó có thể kiểm **fallback policy** mà không cần mở hệ thống picker.

**Không tạo giả Google ID token ở test rồi khẳng định đã kiểm chữ ký Google thật**. Điều đó thuộc backend/server verification và các test với khóa/trust chain phù hợp.

### Test AuthRepository chỉ commit sau backend xác minh

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.fail
import org.junit.Test
import kotlinx.coroutines.runBlocking

class InMemorySessionStore : AppSessionStore {
    var value: AppSession? = null

    override suspend fun replaceSession(session: AppSession) {
        value = session
    }

    override suspend fun clearSession() {
        value = null
    }
}

class FakeNotebookAuthApi : NotebookAuthApi {
    var reject = false

    private fun session(): AppSession {
        if (reject) throw IllegalStateException("401 test")
        return AppSession(
            accountId = "A",
            accessToken = "fake-access-token",
            refreshToken = "fake-refresh-token",
            expiresAtEpochMillis = 2_000_000_000_000L
        )
    }

    override suspend fun signInWithPassword(
        username: String,
        password: String
    ) = session()

    override suspend fun signInWithGoogle(
        idToken: String,
        attemptId: String
    ) = session()

    override suspend fun signInWithPasskey(
        assertionJson: String,
        attemptId: String
    ) = session()
}

class AuthRepositoryTest {
    @Test
    fun googleBackendSuccess_createsAppSession() = runBlocking {
        val api = FakeNotebookAuthApi()
        val store = InMemorySessionStore()
        val repository = AuthRepository(api, store)

        val account = repository.exchange(
            AuthProof.GoogleIdToken("test-id-token"),
            attemptId = "attempt-1"
        )

        assertEquals("A", account)
        assertEquals("A", store.value?.accountId)
    }

    @Test
    fun backendReject_doesNotCreateSession() = runBlocking {
        val api = FakeNotebookAuthApi().apply {
            reject = true
        }
        val store = InMemorySessionStore()
        val repository = AuthRepository(api, store)

        try {
            repository.exchange(
                AuthProof.GoogleIdToken("bad-test-token"),
                attemptId = "attempt-1"
            )
            fail("Expected backend rejection.")
        } catch (error: IllegalStateException) {
            assertEquals("401 test", error.message)
        }

        assertNull(store.value)
    }
}
```

**Đây là unit test cho quy tắc commit session**, không phải test bảo mật của backend. `FakeNotebookAuthApi` cố ý không parse/verify token thật; production backend phải làm đầy đủ.

### Test quan trọng nhưng dễ quên

Nếu test bắt đầu với **session A đang có**, rồi backend từ chối login B, app phải có policy rõ: giữ A hay khóa chuyển account và trở về SignedOut? Không được để UI hiển thị “Đã vào B” trong khi SessionStore vẫn là A. Test nên kiểm cả accountId, generation và nơi điều hướng, không chỉ token có null hay không.

## 28. Bảng kiểm thử cho các nhánh đăng nhập

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Mở màn có passkey được hỗ trợ | Chọn được passkey, server verify, tạo session đúng account |
| 2 | Không có passkey | Có mật khẩu/Google/form dự phòng |
| 3 | Người dùng hủy credential chooser | Không gọi lại liên tục, vẫn có nút đăng nhập |
| 4 | Không có Google authorized account | Không crash; có đường chọn tài khoản khác hoặc nút Google |
| 5 | Nhấn nút Google riêng | Dùng option dành cho button, gửi ID token đến backend |
| 6 | Google ID token `aud` không khớp | Backend từ chối, không có app session |
| 7 | Nonce cũ được dùng lại | Backend từ chối replay, không tạo phiên |
| 8 | Google ID token hết hạn | Backend từ chối; có đường đăng nhập lại |
| 9 | Provider trả custom type lạ | Không cast bừa, fallback thân thiện |
| 10 | Có password credential nhưng backend báo sai | Không đánh dấu SignedIn; mở form thủ công/khôi phục |
| 11 | Người dùng nhập mật khẩu thủ công đúng | Backend cấp session; có thể mời lưu credential |
| 12 | Người dùng từ chối lưu mật khẩu | Vẫn giữ session đã xác thực |
| 13 | Tạo passkey xong nhưng backend verify lỗi | Không báo đã đăng ký thành công |
| 14 | Digital Asset Links package/SHA sai | Passkey flow lỗi; hướng dẫn kiểm cấu hình, fallback |
| 15 | Mất mạng giữa getCredential và backend POST | Không có session mới giả; cho thử sau |
| 16 | Backend 503 | Không hiển thị “Sai mật khẩu” khi chưa có xác nhận |
| 17 | Người dùng bấm Google hai lần | Chỉ một attempt active hoặc response stale bị từ chối |
| 18 | Activity bị tạo lại trong lúc picker hiển thị | Không crash/leak Activity cũ, có thể retry |
| 19 | App bị kill trước khi store commit session | Mở lại theo trạng thái session thực, không suy đoán đã login |
| 20 | Logout từ A | Vô hiệu hóa phiên A, clear provider active state, khóa UI A |
| 21 | A logout rồi login B | Room và Worker scope theo B; A outbox không dùng token B |
| 22 | A có ghi chú chưa sync khi logout | Chính sách giữ/xóa được thông báo, không âm thầm báo synced |
| 23 | Có restore credential và logout | Clear restore key theo API riêng + server revoke nếu app dùng tính năng này |
| 24 | Phiên hết hạn khi offline | Theo offline policy, không tạo phiên giả từ credential cũ |
| 25 | Refresh token bị thu hồi | Về reauthentication, không retry vô hạn |
| 26 | OAuth email thay đổi nhưng Google `sub` không đổi | Backend vẫn định danh đúng tài khoản theo policy |
| 27 | User B có cùng noteId N01 với A | Không render note của A trong màn của B |
| 28 | UI login đang hiển thị và session A tự refresh thành công | Không mở chooser không cần thiết, điều hướng theo session |

### Instrumentation trên thiết bị

Vì credential provider là UI do hệ thống/provid er điều khiển, kết quả trên emulator có thể khác thiết bị thật:

- Dùng thiết bị có/không có Google Play services theo yêu cầu hỗ trợ của app.
- Kiểm Android API level mục tiêu, cấu hình mật khẩu/passkey provider, màn khóa thiết bị và Google account.
- Kiểm bản release ký bằng chứng chỉ phân phối qua Google Play, không chỉ bản debug ký bằng debug key.
- Test xác minh backend có log mã request/attempt ID an toàn để điều tra lỗi, **không log raw credential**.

## 29. Bài thực hành: chọn luồng đăng nhập cho sổ tay N01

### Dữ kiện đầu vào chung

Ứng dụng sổ tay có:

- Tài khoản backend **A**, ghi chú `N01` đã lưu trong Room của A, và **2 lệnh outbox A** còn chờ.
- Tài khoản backend **B**, cũng có một ghi chú với ID `N01` nhưng nội dung khác.
- Backend dùng HTTPS và hỗ trợ **mật khẩu, Google ID token** đã verify và **WebAuthn passkey**.
- Google OAuth có `WEB_CLIENT_ID` đúng, backend có khả năng kiểm `aud` và `nonce`.
- Một Android Activity foreground cung cấp context hợp lệ cho Credential Manager.
- SessionStore ban đầu là **SignedOut**, trừ khi từng câu nói rõ tình huống đã đăng nhập.
- Mỗi tình huống **A–L là độc lập**: không cộng dồn kết quả của câu trước.

### Câu A — trở lại bằng tài khoản Google đã cho phép

Thiết bị có một Google account đã dùng cho app trước đây. Bạn muốn thử gợi ý đăng nhập tự động khi người dùng mở màn sign-in. Chọn `GetGoogleIdOption` hay `GetSignInWithGoogleOption`? Bộ lọc nào phù hợp? Sau `getCredential()` thành công, đã có session A chưa?

### Câu B — không có credential khớp

Gọi chooser chỉ lọc Google authorized accounts nhưng nhận `NoCredentialException`. UI nên làm gì tiếp? Có nên tự mở chooser lặp không giới hạn?

### Câu C — người dùng hủy

Người dùng bấm đóng bottom sheet. Ứng dụng nên đổi state sang “Sai tài khoản” hay giữ màn sign-in với các nút dự phòng?

### Câu D — token Google sai audience

Credential Manager trả ID token; backend phát hiện `aud` không trùng Web client ID đã đăng ký. Có nên tạo AppSession chỉ vì token decode được email không?

### Câu E — passkey challenge bị dùng lại

Server phát challenge lần 1, passkey assertion đã được xử lý. Một request khác cố tái sử dụng challenge đó. Hành vi xác minh đúng là gì?

### Câu F — mật khẩu đã lưu nhưng API báo 401

PasswordCredential được chọn nhưng backend từ chối username/password. App có thể chuyển `SessionState.SignedIn("A")` không? Nên cung cấp đường gì cho người dùng?

### Câu G — thành công ở provider, lỗi mạng ở backend

Ứng dụng lấy được Google ID token nhưng `POST /auth/google` timeout. Room có N01 của A từ phiên trước. Có được tự tạo session A và báo đã đăng nhập dựa trên dữ liệu local không?

### Câu H — tạo passkey rồi chưa verify

`createCredential()` trả `registrationResponseJson`, nhưng request verify tới backend thất bại. Đã có thể báo “Passkey đã được đăng ký với dịch vụ” chưa?

### Câu I — hai tài khoản và outbox

A còn 2 lệnh đồng bộ; user đăng nhập B thành công. Worker có thể dùng token B để gửi lệnh A nhằm “làm sạch queue” không?

### Câu J — hai lượt đăng nhập trả về ngược thứ tự

Người dùng chủ động chọn login A (attempt 1), sau đó chuyển sang login B (attempt 2). Backend B trả success trước; response A đến sau. Hệ thống cần hành xử thế nào?

### Câu K — logout

Người dùng logout A khi offline, vẫn có N01 chưa sync. `clearCredentialState()` có tự revoke refresh token backend hoặc xóa mật khẩu người dùng đã lưu trong password manager không?

### Câu L — đăng nhập passkey khi không có Internet

Người dùng muốn đăng nhập bằng passkey trên thiết bị chưa có session app, nhưng endpoint lấy challenge không truy cập được. Có thể dùng JSON challenge tĩnh hardcode trong app để “giải quyết offline” không?

### Đáp án tự đối chiếu

| Câu | Kết quả đúng |
| --- | --- |
| **A** | Dùng `GetGoogleIdOption` với `setFilterByAuthorizedAccounts(true)`, auto-select nếu phù hợp. **Chưa có session** cho tới khi backend verify Google ID token/nonce và cấp AppSession. |
| **B** | Hiện fallback: Google button riêng, thử tài khoản khác sau thao tác phù hợp, passkey/password hoặc form thủ công. Không loop chooser. |
| **C** | Giữ màn sign-in với tùy chọn rõ ràng; hủy không phải lỗi mật khẩu. |
| **D** | **Không.** Backend phải từ chối token sai audience; email decode được không chứng minh danh tính hợp lệ. |
| **E** | Từ chối replay challenge đã dùng/hết hạn; cần challenge mới, không tái sử dụng. |
| **F** | **Không.** Chỉ backend thành công mới tạo session. Cho nhập lại mật khẩu/khôi phục tài khoản/phương thức khác. |
| **G** | **Không tạo session mới giả**. Dữ liệu Room chỉ được xem theo policy offline của phiên cũ; không đồng nghĩa đăng nhập mới đã được xác minh. |
| **H** | **Chưa.** Credential provider đã tạo response, nhưng backend còn phải xác minh và lưu public key/credential ID. |
| **I** | **Không.** Outbox thuộc A phải dùng auth của A hoặc park; token B không được dùng. |
| **J** | Chỉ commit **attempt 2 hiện hành** và từ chối response stale của attempt 1; không để A ghi đè session B. |
| **K** | **Không.** clearCredentialState chỉ thông báo trạng thái credential provider, không tự revoke server session hay xóa password/passkey; cần quy trình logout và chính sách bảo vệ note/outbox. |
| **L** | **Không.** Passkey yêu cầu challenge server có tính duy nhất/hết hạn. Không hardcode challenge để tự xác nhận login offline. |

### Bài tập coding

Hãy triển khai luồng đăng nhập có thể kiểm thử:

1. **Credential picker:** tạo `GetCredentialRequest` với passkey/password hoặc Google authorized accounts theo backend config.
2. **Result mapper:** tách `PublicKeyCredential`, `PasswordCredential`, Google `CustomCredential` thành `AuthProof`.
3. **Repository:** gửi proof qua HTTPS tới backend, chỉ ghi SessionStore sau response được verify.
4. **ViewModel:** phân biệt `ChoosingCredential`, `VerifyingWithServer`, `Authenticated`, `Error`.
5. **UI:** bottom sheet không mở khi recompose, có nút Google riêng và form thủ công.
6. **Logout:** vô hiệu hóa token app, clear provider state, đổi SessionState; không hiển thị note A sau logout.
7. **Account switch:** sau khi login B, Room Flow/WorkManager đúng account, token B không dùng cho queue A.
8. **Tests:** mô phỏng NoCredential, Cancelled, backend 401/503 và response login A đến sau B.

**Tiêu chí đạt:** không có đường nào chuyển tới SignedIn khi backend chưa xác minh, không gửi token/credential ra log, không lộ dữ liệu A khi người dùng chuyển B và luôn có đường đăng nhập dự phòng.

## 30. Những lỗi thường gặp

| Sai lầm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Coi `GetCredentialResponse` là đã login | Không có xác minh/backend session | Trao đổi proof với backend |
| Tự nhận email Google là accountId | Ghép sai danh tính | Backend dùng verified `sub` và policy linking |
| Dùng Android OAuth client ID thay Web client ID trong Google request | Sai audience/config | Cấu hình Web OAuth client ID |
| Nhúng client secret vào APK | Lộ bí mật | Secret chỉ ở server |
| Dùng nonce không được backend kiểm | Replay/mix-up | Attempt ID + nonce lưu ở server, một lần/hết hạn |
| Parse JWT trên Android rồi tin payload | Token giả có thể decode được | Server verify chữ ký và claims |
| Gọi Credential Manager trong Composable body | Lặp chooser khi recompose | Event handler/LaunchedEffect có kiểm soát |
| Hủy chooser thì tự gọi lại mãi | UX xấu, có thể vi phạm ý định người dùng | Hiện fallback sau cancel |
| Không xử lý `NoCredentialException` | Người dùng bị chặn | Nút khác hoặc form manual |
| Ép mọi response thành `GoogleIdTokenCredential` | Crash khi passkey/password | Phân loại sealed `AuthProof` |
| Lưu mật khẩu vào Room/DataStore plaintext | Rủi ro rò rỉ dữ liệu | Provider quản lý credential |
| Tự lưu private key passkey trong app | Phá mô hình bảo mật WebAuthn | Để provider giữ private key |
| Passkey challenge hardcode | Dễ replay, không đúng WebAuthn | Challenge server mỗi attempt |
| Sai assetlinks SHA của Play signing | Passkey không liên kết app/web | Kiểm certificate/package thực tế |
| Backend chưa verify registration đã báo thành công | Passkey có thể không dùng được | Verify rồi mới xác nhận |
| Thất bại Google POST do 503 mà báo “Sai Google account” | Sai nguyên nhân | Phân biệt mạng và auth |
| Logout chỉ chuyển route | Token/session vẫn còn | Invalidate session + clear provider state |
| Nghĩ `clearCredentialState()` xóa mọi credential | Sai tác dụng, restore key có policy khác | Phân biệt provider active state và restore credential |
| Token B dùng cho outbox A | Rò rỉ chéo tài khoản | Scope auth theo command owner |
| Response login A đến muộn ghi đè B | Session nhảy sai account | Attempt generation check |
| Mỗi 401 lại refresh vô hạn | Lặp request, khóa tài khoản | Single-flight refresh, giới hạn retry |
| Lưu token vào `WorkData` | Rò rỉ qua scheduler/storage | Chỉ truyền account/work ID |
| SignedIn đồng nghĩa NotesSynced | Người dùng hiểu lầm dữ liệu đã lên server | Session và sync state độc lập |
| Chỉ test happy path với fake | Không thấy lỗi provider thật | Unit + integration + device tests |

## 31. Checklist phát hành

- [ ] Chọn rõ phương thức hỗ trợ: passkey, password, Google hoặc kết hợp.
- [ ] Backend đã hỗ trợ challenge/token/password verification phù hợp từng loại.
- [ ] Dùng `androidx.credentials.CredentialManager` và dependency được kiểm phiên bản.
- [ ] Có Activity foreground khi mở credential UI.
- [ ] App không mở chooser trên mỗi recomposition và không tự loop sau Hủy.
- [ ] Có Google button riêng và đường fallback nếu sản phẩm hỗ trợ Google.
- [ ] Google ID token được backend verify signature, issuer, audience, expiry và nonce.
- [ ] Không gắn account bằng email chưa kiểm/không có consent.
- [ ] Passkey có RP ID, Digital Asset Links và SHA đúng bản release.
- [ ] Registration và assertion WebAuthn được backend xác minh đầy đủ.
- [ ] Không có challenge tĩnh hoặc reuse challenge đã sử dụng.
- [ ] Chỉ ghi SessionStore sau backend success.
- [ ] Access/refresh token có lưu trữ/rotation/revoke phù hợp threat model.
- [ ] Không lưu password/passkey private key/Google ID token vào Room/DataStore/log.
- [ ] Xử lý NoCredential, Cancelled, ProviderUnsupported, 401, 429 và 503 riêng.
- [ ] Có cơ chế chống hai login attempts ghi đè nhau.
- [ ] Logout vô hiệu hóa phiên app, clear credential provider state và dọn UI nhạy cảm.
- [ ] Nếu dùng Restore Credentials, có chính sách clear restore key riêng.
- [ ] Đổi tài khoản làm mới NavGraph/collector và không lộ dữ liệu cũ.
- [ ] Room query theo accountId; WorkManager token theo owner outbox.
- [ ] Không dùng token khác account để upload dữ liệu chưa đồng bộ.
- [ ] Offline state được mô tả rõ, không tạo login mới giả khi backend không liên lạc được.
- [ ] Có unit test mapping/Repository, integration test HTTP và device test provider.
- [ ] Kiểm trên bản release SHA-256/Google Play App Signing.
- [ ] Tất cả chuỗi UI qua resources, có accessibility và fallback khi provider không hoạt động.
- [ ] Telemetry không chứa raw credential, session token hoặc nội dung ghi chú riêng tư.

## 32. Ghi nhớ

- **Credential Manager chọn hoặc tạo credential**, nhưng **backend mới xác minh và cấp session ứng dụng**.
- Luồng phù hợp phụ thuộc phương thức đã hỗ trợ và tình huống của người dùng: passkey, password, Google bottom sheet hay nút Google riêng.
- **Google ID token cần được backend xác minh**. Không dùng email hoặc parse JSON trên Android làm bằng chứng đã đăng nhập.
- **Passkey cần WebAuthn server, challenge mới, RP ID và liên kết app–website hợp lệ**; không tự giữ private key trong app.
- **PasswordCredential chỉ cung cấp mật khẩu đã lưu**, app vẫn phải xác thực tại backend; form thủ công là đường dự phòng quan trọng.
- **Hủy/không có credential không phải lỗi tài khoản**: không loop chooser, cho cách đăng nhập khác.
- **Session và sync là hai trạng thái độc lập**. Đăng nhập thành công không đồng nghĩa ghi chú đã được đồng bộ.
- **Logout và đổi account phải bảo vệ Room/outbox**, không chỉ thay route. Worker không được dùng token B cho lệnh của A.
- **Kiểm thử bảo mật và UX đi cùng nhau**: xác minh session backend, chặn response stale, xử lý offline và kiểm đúng provider trên thiết bị.
- Bài này hoàn thành phần tài liệu STEP 4; kiểm định nội dung chuyên sâu và kiểm thử build/integration trong project cần được thực hiện ở các bước tương ứng.

### Tài liệu tham khảo chính thức

- [Android Developers — Credential Manager overview](https://developer.android.com/identity/sign-in/credential-manager): nền tảng Credential Manager và phương thức credential.
- [Android Developers — Implement Sign in with Google](https://developer.android.com/identity/sign-in/credential-manager-siwg-implementation): bottom sheet, nút Google, token và logout.
- [Android Developers — About Sign in with Google](https://developer.android.com/identity/sign-in/credential-manager-siwg): UX của bottom sheet và nút riêng.
- [Android Developers — Sign in with a passkey](https://developer.android.com/identity/passkeys/sign-in-with-passkeys): WebAuthn authentication request và assertion.
- [Android Developers — Create a passkey](https://developer.android.com/identity/passkeys/create-passkeys): registration options, tạo passkey và server verify.
- [Android Developers — Credential Manager prerequisites](https://developer.android.com/identity/credential-manager/prerequisites): Digital Asset Links, package, SHA-256 và relying party.
- [Android Developers — Authenticate with passwords](https://developer.android.com/identity/passwords): `GetPasswordOption` và `CreatePasswordRequest`.
- [Android Developers — CredentialManager API](https://developer.android.com/reference/kotlin/androidx/credentials/CredentialManager): get/create/clear credential state.
- [Android Developers — Troubleshoot Credential Manager](https://developer.android.com/identity/sign-in/credential-manager-troubleshooting-guide): ngoại lệ, provider configuration và hướng xử lý.
- [Android Developers — Restore Credentials](https://developer.android.com/identity/sign-in/restore-credentials-implementation): chức năng restore riêng và sign-out cleanup.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): Repository, ViewModel và UI state.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): đồng bộ nền với trạng thái auth và dữ liệu account-scoped.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): bối cảnh và nguyên lý passkey/FIDO.
- [W3C — Web Authentication](https://www.w3.org/TR/webauthn-3/): WebAuthn, challenge, origin, RP ID và assertion.
