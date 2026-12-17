# Kiểm tra mở lại ứng dụng khi phiên đã hết hạn hoặc bị thu hồi

Người học mở lại ứng dụng Android vào sáng hôm sau. Hôm qua họ đã đăng nhập, xem và sửa nhiều ghi chú, nhưng hôm nay **access token đã hết hạn**. Ở một tình huống khác, người học đã chọn “Đăng xuất khỏi mọi thiết bị” trên website, khiến **refresh token bị thu hồi**. Ở tình huống thứ ba, điện thoại hoàn toàn mất mạng, nên ứng dụng **không thể hỏi máy chủ** liệu phiên còn hợp lệ hay không.

Nếu màn hình chỉ đọc một Boolean `isLoggedIn=true` từ DataStore rồi lập tức mở danh sách ghi chú, ứng dụng dễ hiển thị sai trạng thái, rò rỉ nội dung của tài khoản trước hoặc tiếp tục gửi dữ liệu bằng token không còn hợp lệ. Ngược lại, nếu cứ thấy mạng lỗi là xóa hết ghi chú cục bộ và buộc đăng nhập lại, ứng dụng phá vỡ khả năng làm việc offline.

Bài học thuộc chương **Phiên và tài khoản** của lộ trình **xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose**. Nội dung kết nối các lớp **SessionRepository**, **ViewModel/StateFlow**, **Navigation Compose**, **Room**, **WorkManager** và API xác thực, sau đó xây ma trận kiểm thử cho **cold start**, **process death**, **token expiration**, **server revocation**, **account switching** và **offline**.

> **Nguyên tắc trung tâm:** *Có thông tin đăng nhập được lưu trên thiết bị* không đồng nghĩa *máy chủ hiện đang chấp nhận phiên*. Khi không có kết nối, ứng dụng có thể **chưa biết** trạng thái phía server; không được tự kết luận phiên còn hiệu lực hoặc đã bị thu hồi nếu không có bằng chứng phù hợp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `access token`, `refresh token`, trạng thái đăng nhập cục bộ và trạng thái phiên phía máy chủ.
2. Giải thích sự khác nhau giữa **hết hạn theo thời gian**, **thu hồi trên server**, **thiếu quyền** và **không thể xác minh do mất mạng**.
3. Thiết kế trạng thái khởi động: Checking, Authenticated, OfflineLimited, ReauthenticationRequired và SignedOut.
4. Quyết định lúc nào phải xác minh/refresh trước khi hiện màn hình riêng tư.
5. Dùng `ViewModel` và `StateFlow` để điều phối Splash/Navigation mà không hiện chớp dữ liệu tài khoản cũ.
6. Dùng kho lưu credential phù hợp và tách credential khỏi UI state, log, WorkManager Data.
7. Xử lý `401`, `403`, lỗi refresh và refresh-token rotation mà không tạo vòng lặp vô hạn.
8. Điều phối các API requests đồng thời khi access token hết hạn.
9. Giới hạn mọi truy vấn Room và hàng đợi đồng bộ theo `accountId`.
10. Không gửi lệnh của A bằng token B khi đăng xuất/đổi tài khoản trong lúc Worker đang chạy.
11. Thiết kế chính sách offline rõ ràng, không tuyên bố một phiên đã được máy chủ xác minh khi chưa thể kết nối.
12. Kiểm thử cold start, warm start, Activity recreation, process death, đổi account, remote revocation, clock skew và offline queue.
13. Phát hiện các lỗi phổ biến như `isLoggedIn` được lưu độc lập với credential hoặc xóa dữ liệu khi timeout.
14. Tạo bài thực hành có kết quả kỳ vọng và điều kiện xác minh rõ ràng.

## 2. Bối cảnh ứng dụng ghi chú đa tài khoản

Giả sử ứng dụng có:

- **Tài khoản A** với ghi chú `A/N42` và `A/N43`.
- **Tài khoản B** cũng có thể có một ghi chú tên `B/N42`.
- API yêu cầu access token cho các thao tác đọc/ghi remote.
- Access token có thời hạn ngắn; refresh token được dùng để xin access token mới nếu server chấp nhận.
- Room lưu ghi chú được phép dùng ngoại tuyến, với khóa `(accountId, noteId)`.
- Outbox trong Room lưu các thay đổi chưa đồng bộ, mỗi lệnh mang `accountId`, `commandId` và phiên bản cơ sở.
- WorkManager xử lý outbox ở nền khi đủ điều kiện mạng/xác thực.
- Người học có thể đăng xuất A rồi đăng nhập B trên cùng thiết bị.

Các giả định về refresh token, thời hạn, chính sách offline và quyền truy cập là **hợp đồng ví dụ** để học. Dự án thực tế có thể sử dụng phiên dạng cookie, OAuth/OIDC hoặc mô hình khác. Phải bám theo contract thật của backend và chính sách bảo mật thay vì tự giả định mọi token đều là JWT hoặc mọi API đều có refresh endpoint.

### 2.1. Bốn ca khởi động độc lập

| Ca | Điều kiện khi mở lại | Điều phải phân biệt |
|---|---|---|
| A | Access token hết hạn, refresh token còn hợp lệ, có mạng | Có thể refresh rồi tiếp tục |
| B | Refresh token bị thu hồi, server xác nhận không thể refresh | Cần xác thực lại, không tiếp tục gọi API với phiên cũ |
| C | Không có mạng, credential lưu cục bộ nhưng trạng thái server chưa rõ | **Chưa xác minh được**, không được tự kết luận bị thu hồi |
| D | Người dùng đã đăng xuất và xóa phiên cục bộ trước đó | Không khôi phục phiên cũ từ một Boolean khác |

Các ca này là **kịch bản kiểm thử riêng**. Không diễn giải rằng trong mọi lượt mở ứng dụng phải lần lượt trải qua cả bốn ca.

## 3. Phân biệt hết hạn, thu hồi, thiếu quyền và mất kết nối

| Hiện tượng | Có thể quan sát | Điều không được suy diễn |
|---|---|---|
| **Access token hết hạn** | Thời hạn đã qua, API có thể trả 401 | Refresh token chắc chắn cũng bị thu hồi |
| **Refresh token hết hạn** | Refresh endpoint từ chối credential đã hết hạn theo contract | Mọi dữ liệu local phải bị xóa ngay |
| **Phiên bị thu hồi** | Server trả trạng thái revocation/invalid_grant phù hợp | Có thể tự suy ra khi điện thoại offline |
| **Thiếu quyền đối với note** | API có thể trả 403 hoặc 404 theo chính sách | Tài khoản phải bị đăng xuất toàn cục |
| **Mạng lỗi/timeout** | Request không hoàn thành, không nhận được phản hồi xác thực | Server đã thu hồi phiên |
| **Thiết bị có CONNECTED** | Network constraint thỏa | Refresh/API chắc chắn thành công |
| **Local credential tồn tại** | Có thể đọc một record phiên trên thiết bị | Server hiện còn chấp nhận nó |

### 3.1. Access token hết hạn không đồng nghĩa người dùng đã đăng xuất

Nếu hệ thống hỗ trợ refresh token và token đó vẫn hợp lệ, ứng dụng thường nên thử làm mới qua endpoint đúng contract, sau đó tiếp tục request cần quyền.

Ví dụ:

~~~text
08:00  Người học mở lại app.
08:00  Access token lưu từ tối qua đã hết hạn.
08:00  Refresh token vẫn hợp lệ.
08:00  App gọi refresh endpoint, được token mới.
08:00  Xác minh credential thuộc tài khoản A.
08:00  Hiển thị nội dung A theo session hợp lệ.
~~~

Thời gian trong ví dụ chỉ là trình tự logic, không phải bảo đảm request mạng luôn hoàn tất tức thời.

### 3.2. Thu hồi là quyết định phía máy chủ

Một token có trường `exp` chưa đến hạn **vẫn có thể đã bị thu hồi** nếu backend hỗ trợ revocation. Máy khách không thể nhìn vào đồng hồ để chứng minh token chưa bị thu hồi.

Đối với JWT tự chứa, kiểm tra `exp` ở client chỉ giúp tránh gửi token đã quá hạn; nó không thay thế xác minh chữ ký/quyền ở server và không cho biết trạng thái thu hồi nếu server chưa được hỏi.

### 3.3. Offline là trạng thái **chưa xác định được**

Nếu đang offline và có token cục bộ, app không thể suy ra server còn cho phép hoặc đã hủy phiên. Đây là trạng thái **Unknown/Unverified** ở góc nhìn xác thực online.

Chính sách sản phẩm có thể cho người học **xem và sửa dữ liệu đã được lưu cục bộ** trong một phạm vi có kiểm soát, nhưng UI phải phân biệt quyền offline đó với quyền đã được server xác nhận.

Nếu dữ liệu đặc biệt nhạy cảm hoặc thiết bị dùng chung, sản phẩm có thể yêu cầu mở khóa cục bộ hoặc bắt buộc xác minh online trước khi hiển thị. Không có một chính sách offline đúng cho mọi ứng dụng.

## 4. Không mô hình hóa phiên bằng một Boolean duy nhất

Một cách dễ sai:

~~~kotlin
val isLoggedIn: Boolean =
    dataStore.data.first()[IS_LOGGED_IN] ?: false
~~~

Nếu sau đăng xuất backend credential đã bị thu hồi nhưng key `IS_LOGGED_IN=true` còn sót, app mở thẳng vào màn note. Nếu network refresh thất bại, Boolean cũng không thể diễn tả trạng thái “chưa xác minh được”.

Thay bằng state machine phân biệt các kết quả:

~~~kotlin
sealed interface SessionUiState {
    data object Checking : SessionUiState

    data class Authenticated(
        val accountId: String
    ) : SessionUiState

    data class OfflineLimited(
        val accountId: String
    ) : SessionUiState

    data class ReauthenticationRequired(
        val accountId: String?,
        val reason: AuthReason
    ) : SessionUiState

    data object SignedOut : SessionUiState
}

enum class AuthReason {
    EXPIRED_REFRESH,
    REVOKED,
    LOCAL_CREDENTIAL_UNAVAILABLE,
    ACCOUNT_POLICY
}
~~~

Đây là state dành cho **UI điều hướng**, không chứa raw access token, refresh token hoặc dữ liệu bí mật.

### 4.1. Ý nghĩa của từng state

| State | Diễn giải | Có được gửi API đã xác thực? |
|---|---|---|
| Checking | Đang đọc credential/đánh giá phiên | Chưa |
| Authenticated(A) | Có kết quả xác thực hợp lệ theo chính sách hiện hành | Có, khi token/permission phù hợp |
| OfflineLimited(A) | Có quyền offline theo policy nhưng chưa xác minh online | Không tự gửi cho tới khi có quyền/credential được xác nhận |
| ReauthenticationRequired | Đã xác định cần đăng nhập/xác thực lại | Không |
| SignedOut | Không có phiên cục bộ được phép sử dụng | Không |

**Authenticated không có nghĩa “server sẽ không bao giờ thu hồi phiên sau giây này”.** Server vẫn là nguồn quyết định quyền truy cập ở từng request; UI state có thể thay đổi khi backend từ chối phiên.

### 4.2. Không chuyển lỗi mạng thành ReauthenticationRequired tùy tiện

Nếu refresh request bị `IOException`, `UnknownHostException` hoặc timeout, app chưa có bằng chứng credential bị thu hồi. Có thể chuyển sang OfflineLimited hoặc màn “Chưa thể xác minh” theo policy; giữ nguyên dữ liệu cục bộ và command đang chờ.

Chỉ chuyển sang trạng thái phiên không còn hợp lệ khi có bằng chứng phù hợp từ kho credential hoặc **phản hồi xác thực đáng tin của server** theo hợp đồng.

## 5. Sơ đồ trạng thái khi mở lại ứng dụng

~~~mermaid
flowchart TD
    Start["Cold start / process recreation"] --> Read["Đọc session metadata và credential an toàn"]
    Read --> Have{"Có phiên cục bộ hợp lệ để thử xác minh?"}
    Have -->|Không| SignedOut["SignedOut"]
    Have -->|Có| Network{"Có thể xác minh online?"}
    Network -->|Không hoặc lỗi tạm| Offline{"Policy cho offline access?"}
    Offline -->|Có, đủ điều kiện| Local["OfflineLimited"]
    Offline -->|Không| VerifyPending["Chưa thể xác minh; giới hạn UI"]
    Network -->|Có| Token{"Access token dùng được?"}
    Token -->|Có| Validate["Request được server chấp nhận theo contract"]
    Token -->|Đã hết hạn| Refresh["Thử refresh an toàn"]
    Refresh -->|Thành công| Validate
    Refresh -->|Invalid/revoked theo contract| Reauth["ReauthenticationRequired"]
    Refresh -->|Lỗi network tạm| Offline
    Validate -->|Hợp lệ| Auth["Authenticated"]
    Validate -->|401, có thể refresh| Refresh
    Validate -->|Phiên bị từ chối dứt khoát| Reauth
    Validate -->|Lỗi tạm| Offline
~~~

Sơ đồ là luồng khái niệm, không yêu cầu mọi backend phải có một endpoint `/session/validate` riêng. Một API đã xác thực, introspection hoặc lời gọi refresh có thể là điểm xác minh theo contract. Cần có **giới hạn số lần refresh** trong một chuỗi request để tránh vòng lặp Validate → Refresh → Validate không dứt.

### 5.1. Luồng đầu tiên luôn bắt đầu từ Checking

Khi app vừa được tạo, ViewModel chưa biết chính xác session nào được phép dùng. Đừng mặc định dựng `HomeScreen(accountId="A")` trước khi đọc credential chỉ vì A từng xuất hiện trong bộ nhớ.

Một màn hình checking/splash ngắn có thể che nội dung riêng tư cho đến khi scope tài khoản được xác định.

### 5.2. Thời gian checking không nên treo vô hạn

Nếu app chờ xác minh server mà mạng bị chặn, UI cần chuyển sang kết quả có thể hiểu: offline-limited, yêu cầu mạng để xác minh hoặc thử lại theo policy. Không hiển thị spinner toàn màn không có lối thoát.

Timeout mạng không đồng nghĩa user bị logout. Nhưng cũng không nên tự hiện nội dung nhạy cảm nếu policy yêu cầu xác minh online.

## 6. Tầng lưu session: metadata không phải credential

Phân biệt hai nhóm dữ liệu:

- **Session metadata:** ID tài khoản đang chọn, một session generation/epoch, lựa chọn cho phép offline, thời điểm đánh giá cuối, trạng thái không nhạy cảm.
- **Credential:** access token, refresh token hoặc key material xác thực.

Không đưa raw credential vào `SavedStateHandle`, navigation route, Composable state, WorkManager Data, log, crash report hoặc analytics.

### 6.1. DataStore phù hợp cho điều gì?

DataStore có thể lưu một `activeAccountId`, lựa chọn UI hoặc metadata nhỏ. Nhưng **ghi token trực tiếp vào DataStore không tự làm token được mã hóa an toàn**. DataStore mặc định không là hệ thống quản lý bí mật.

Ứng dụng cần thiết kế lưu credential theo threat model với giải pháp mã hóa phù hợp, khóa bảo vệ bởi Android Keystore khi thích hợp và kiểm soát backup/copy dữ liệu. Nên ưu tiên thư viện xác thực/crypto được duy trì và kiểm thử; tránh tự viết thuật toán mã hóa.

### 6.2. Tại sao không lưu “đã đăng nhập=true” riêng với token?

Boolean có thể trở thành stale khi token bị xóa, rotate hoặc người dùng đăng xuất. State UI nên được **suy từ credential và policy hiện tại**, không phải từ một cờ luôn được tin tưởng ngay cả khi không có thông tin xác thực thực tế.

### 6.3. Credential Manager có phải kho token tự động?

Android Credential Manager hỗ trợ các luồng đăng nhập như passkeys/password/federated credentials theo tích hợp cụ thể. Không mặc định nó thay thế toàn bộ kho quản lý access/refresh token OAuth của ứng dụng. Chọn giải pháp phù hợp giao thức xác thực thực tế; dùng các SDK uy tín và không tự đặt refresh token trong một UI preference không bảo vệ.

### 6.4. Backup và khôi phục sang thiết bị mới

Nếu mã hóa token gắn với khóa Android Keystore trên thiết bị cũ, dữ liệu backup có thể không giải mã được ở thiết bị mới. Đừng coi sự cố này là “server thu hồi phiên”; đó có thể là **local credential unavailable**.

Ứng dụng cần chính sách backup/exclude phù hợp: có thể yêu cầu đăng nhập lại nhưng bảo vệ dữ liệu local, không crash hoặc liên tục thử giải mã credential đã mất khóa.

## 7. Khởi động session trong một repository có kiểm soát

Một contract giúp tách IO/crypto/network khỏi UI:

~~~kotlin
interface SessionRepository {
    val session: StateFlow<SessionUiState>

    suspend fun bootstrap()

    suspend fun refreshIfNeeded(
        accountId: String
    ): RefreshOutcome

    suspend fun signOut(
        accountId: String
    )
}

sealed interface RefreshOutcome {
    data class Refreshed(
        val accountId: String
    ) : RefreshOutcome

    data object StillValid : RefreshOutcome
    data object NetworkUnavailable : RefreshOutcome
    data object ReauthenticationRequired : RefreshOutcome
}
~~~

Giao diện này **chỉ là ví dụ thiết kế**. Cần tách hàm bootstrap, token repository và request authorization theo kiến trúc thật. Không cho UI tự gọi endpoint refresh mỗi lần Composable recomposition.

### 7.1. UI chỉ nhận kết quả, không nhận token

ViewModel:

~~~kotlin
class AppSessionViewModel(
    private val repository: SessionRepository
) : ViewModel() {

    val state: StateFlow<SessionUiState> =
        repository.session

    init {
        viewModelScope.launch {
            repository.bootstrap()
        }
    }
}
~~~

Ví dụ giả định SessionRepository khởi tạo `StateFlow` bằng `Checking`. Trong thực tế cần đảm bảo bootstrap chỉ chạy đúng số lần theo lifecycle/DI, tránh hai nguồn cùng phát trạng thái trái ngược.

### 7.2. Không bắt đầu bootstrap ở mọi lần recomposition

Không nên:

~~~kotlin
@Composable
fun WrongAppRoot(repository: SessionRepository) {
    repository.bootstrap() // suspend, side effect; không hợp lệ
}
~~~

Nếu cần kích hoạt từ Compose, dùng effect với key ổn định, nhưng thông thường ViewModel/application-scoped coordinator phù hợp hơn để tránh refresh lặp khi UI vẽ lại.

## 8. Route Compose không làm lộ nội dung khi đang Checking

Một màn root đơn giản:

~~~kotlin
@Composable
fun AppRoot(
    state: SessionUiState,
    onSignInRequested: () -> Unit
) {
    when (state) {
        SessionUiState.Checking -> {
            CheckingSessionScreen()
        }

        is SessionUiState.Authenticated -> {
            key(state.accountId) {
                AccountHomeRoute(
                    accountId = state.accountId,
                    offlineLimited = false
                )
            }
        }

        is SessionUiState.OfflineLimited -> {
            key(state.accountId) {
                AccountHomeRoute(
                    accountId = state.accountId,
                    offlineLimited = true
                )
            }
        }

        is SessionUiState.ReauthenticationRequired -> {
            SignInRequiredScreen(
                reason = state.reason,
                onSignIn = onSignInRequested
            )
        }

        SessionUiState.SignedOut -> {
            SignedOutScreen(
                onSignIn = onSignInRequested
            )
        }
    }
}
~~~

Các Composable `CheckingSessionScreen`, `AccountHomeRoute`, `SignInRequiredScreen` và `SignedOutScreen` cần được triển khai; đoạn code minh họa việc **không dựng account content khi Checking**.

### 8.1. Vì sao dùng key theo accountId?

Compose có thể tái sử dụng state của cùng vị trí composition khi tham số đổi. `key(state.accountId)` giúp tạo identity UI khác giữa A và B, nhưng **không thay thế** việc scope lại ViewModel, NavHost, Room queries và các Flow theo tài khoản.

Một app có nhiều nested destinations nên dùng auth graph/account graph rõ ràng, hủy back stack phiên cũ khi đổi account và kiểm tra deep link sau khi đã xác định session.

### 8.2. Navigation Compose và back stack cũ

Nếu người học ở màn chi tiết `A/N42`, bị yêu cầu đăng nhập lại rồi đăng nhập B, không được để bấm Back quay lại `A/N42`.

Khi session bị từ chối dứt khoát hoặc chủ động sign out:

- Rời protected graph của A.
- Xóa các destination không còn được phép truy cập.
- Chuyển sang auth graph hoặc màn chọn account.
- Sau đăng nhập B, tạo scope navigation mới của B.
- Kiểm tra quyền đối với mọi deep link trước khi hiển thị.

Không chỉ đặt một dialog trên `A/N42` rồi giữ nội dung nhạy cảm vẫn visible phía sau.

### 8.3. SplashScreen không phải nguồn bảo mật

Android SplashScreen có thể che việc chuyển trạng thái ngắn, nhưng không xác thực credential. Khi splash kết thúc, root Composable vẫn phải biết đang Checking hay Authenticated và không render dữ liệu cũ theo một biến cached khác.

Đừng giữ splash vô hạn trong khi thiết bị offline; hiển thị màn có trạng thái lỗi/giới hạn và hành động phù hợp.

## 9. Đánh giá access token và refresh token

Một trình tự thường thấy khi mở lại:

1. Đọc active account metadata và credential từ kho an toàn.
2. Nếu không có credential dùng được: chuyển SignedOut hoặc ReauthenticationRequired theo tình huống.
3. Nếu access token còn hợp lệ theo local expiry hint: có thể thử request đã xác thực/validation theo policy, bởi token vẫn có thể bị server thu hồi.
4. Nếu access token hết hạn hoặc server trả 401 có thể refresh: dùng refresh token qua **một cơ chế phối hợp tập trung**.
5. Refresh thành công: lưu token mới an toàn và nguyên tử; xác minh token vẫn thuộc account mong đợi.
6. Refresh bị backend từ chối dứt khoát theo contract: cần xác thực lại, không tiếp tục request bằng credential cũ.
7. Refresh lỗi mạng: state chưa xác minh; áp dụng chính sách offline, không tự xóa toàn bộ dữ liệu người dùng.
8. Nếu các bước bị hủy do đổi account: không commit kết quả cũ vào phiên mới.

### 9.1. Thời điểm hết hạn lấy từ đâu?

Một số API trả `expires_in` hoặc `expires_at`; access token có thể là opaque hoặc JWT. Nếu có JWT, `exp` là một hint về hạn sử dụng, nhưng không dùng việc decode JWT ở client làm bằng chứng server chấp nhận credential.

Cần tính đến **clock skew** giữa thiết bị và server. Có thể refresh sớm trước thời hạn một khoảng an toàn tùy contract, nhưng **không giả định đồng hồ máy người dùng đáng tin**.

### 9.2. Không dựa vào `expiresAt` để suy bị thu hồi

Server có thể thu hồi một token chưa đến hạn. Vì vậy hiển thị “phiên chắc chắn còn hợp lệ” chỉ dựa trên expiresAt là không chính xác. Chỉ server có thể xác nhận quyền trong một request; nếu app offline, kết quả vẫn có thể chưa biết.

### 9.3. 401 và 403 không đồng nghĩa

- `401 Unauthorized` thường báo request thiếu credential hợp lệ cho tài nguyên; có thể dẫn tới refresh hoặc yêu cầu đăng nhập.
- `403 Forbidden` thường nói principal đã được hiểu nhưng không được phép thao tác; không nên logout toàn cục chỉ vì thiếu quyền trên một note.
- `404 Not Found` đôi khi được backend dùng để không tiết lộ tài nguyên không có quyền.

**Phản hồi chính xác phụ thuộc hợp đồng API.** Không xây quy tắc “mọi HTTP không phải 200 → xóa token và Room”.

## 10. Refresh token rotation và lưu credential nguyên tử

Một số hệ thống thay refresh token sau mỗi lần sử dụng:

~~~text
Trước refresh:
  accessToken = A1
  refreshToken = R1
  tokenVersion = 5

Server chấp nhận R1 và trả:
  accessToken = A2
  refreshToken = R2
  tokenVersion = 6

Client phải lưu A2 + R2 atomically.
R1 có thể bị server vô hiệu hóa.
~~~

Nếu app chỉ lưu A2 rồi chết trước khi lưu R2, hoặc hai request đồng thời sử dụng R1, ứng dụng có thể mắc lỗi không nhất quán. Cần kho credential có phương pháp **thay thế cặp token atomically** (theo một record/version) và xử lý thất bại khi lưu.

### 10.1. Không gửi hai refresh requests bằng cùng R1 song song

Tình huống lỗi:

~~~text
Request X và Y đều nhận 401.
X dùng R1 để refresh -> thành công, server cấp R2.
Y cũng dùng R1 -> server từ chối R1 đã được rotate.
Y kết luận "bị thu hồi" và xóa phiên, mặc dù X mới refresh thành công.
~~~

Đây là **race**, không nhất thiết là sự cố người dùng bị thu hồi phiên.

Giải pháp trong một process thường là **Mutex + kiểm tra lại credential bên trong lock**, không chỉ mutex khóa riêng lẻ mỗi API request.

### 10.2. Một giao diện kho credential theo phiên bản

~~~kotlin
data class StoredCredential(
    val accountId: String,
    val accessToken: String,
    val refreshToken: String,
    val expiresAtMillis: Long,
    val version: Long
)

interface CredentialStore {
    suspend fun read(
        accountId: String
    ): StoredCredential?

    suspend fun replaceIfVersion(
        accountId: String,
        expectedVersion: Long,
        replacement: StoredCredential
    ): Boolean

    suspend fun clearIfVersion(
        accountId: String,
        expectedVersion: Long
    ): Boolean
}
~~~

Đây là interface kiến trúc, không phải API có sẵn. Các thao tác `replaceIfVersion` và `clearIfVersion` cần bảo đảm tính nguyên tử qua tầng lưu trữ, giúp kết quả cũ không ghi đè token phiên mới. Có thể dùng session generation khác với token version để bảo vệ cả trường hợp logout/relogin.

### 10.3. Mutex không tự bảo vệ nhiều process

Một `Mutex` Kotlin chỉ điều phối những coroutine chia sẻ cùng instance trong phạm vi process. Nếu app có nhiều Android processes, hoặc các bộ phận quản lý credential độc lập, cần bảo đảm single owner hoặc giải pháp phối hợp bền vững thích hợp; không mặc định mutex một process giải quyết mọi trường hợp.

## 11. Ví dụ hàm refresh có phối hợp

Định nghĩa client refresh và một coordinator với lock:

~~~kotlin
interface AuthApi {
    suspend fun refresh(
        refreshToken: String
    ): TokenResponse
}

data class TokenResponse(
    val accountId: String,
    val accessToken: String,
    val refreshToken: String,
    val expiresAtMillis: Long
)

class RefreshCoordinator(
    private val store: CredentialStore,
    private val api: AuthApi
) {
    private val mutex = Mutex()

    suspend fun refreshFrom(
        accountId: String,
        observedVersion: Long
    ): RefreshOutcome = mutex.withLock {
        val current = store.read(accountId)
            ?: return@withLock
                RefreshOutcome.ReauthenticationRequired

        if (current.version != observedVersion) {
            return@withLock RefreshOutcome.StillValid
        }

        val tokens = try {
            api.refresh(current.refreshToken)
        } catch (network: IOException) {
            return@withLock RefreshOutcome.NetworkUnavailable
        }

        if (tokens.accountId != accountId) {
            return@withLock
                RefreshOutcome.ReauthenticationRequired
        }

        val replacement = StoredCredential(
            accountId = accountId,
            accessToken = tokens.accessToken,
            refreshToken = tokens.refreshToken,
            expiresAtMillis = tokens.expiresAtMillis,
            version = current.version + 1
        )

        val applied = store.replaceIfVersion(
            accountId,
            current.version,
            replacement
        )

        if (applied) {
            RefreshOutcome.Refreshed(accountId)
        } else {
            RefreshOutcome.StillValid
        }
    }
}
~~~

Đoạn trên là **khung minh họa**, cần import Kotlin Mutex/withLock và IOException, định nghĩa CredentialStore thực tế, phân loại HTTP errors, cancellation, storage errors và session epoch. `api.refresh()` được gọi dưới lock để một coordinator không gửi song song R1 trong cùng process; tùy ứng dụng cần xử lý lock granularity theo account.

### 11.1. HTTP invalid_grant cần được phân loại riêng

Ví dụ không bắt `HttpException` để ngắn gọn. Trong ứng dụng thực, lỗi OAuth `invalid_grant` hoặc mã “refresh token revoked” theo contract có thể yêu cầu reauthentication. Nhưng `IOException`/timeout phải được xử lý là **không xác định**, không phải invalid token.

### 11.2. Tránh xóa credential mới do kết quả cũ

Nếu Request X dùng token version 5, còn người dùng đã sign out rồi sign in thành session generation mới, kết quả X **không được** ghi vào credential mới hoặc chuyển UI sang Authenticated(A) theo session cũ.

Dùng session epoch/generation, so sánh owner và expected token version khi commit. `Mutex` có thể ngăn hai refresh đồng thời nhưng không tự bảo vệ **mọi sự kiện login/logout** nếu chúng không dùng cùng cơ chế phối hợp.

### 11.3. Refresh endpoint không nên bị interceptor tự refresh đệ quy

Nếu API refresh tự dùng cùng interceptor có logic “gặp 401 thì gọi refresh”, một refresh response 401 có thể kích hoạt refresh vô hạn. Dùng client hoặc logic ngoại lệ rõ cho auth endpoint; đặt giới hạn số lần tự refresh và số lần replay request.

## 12. Xử lý 401 ở tầng HTTP không gây vòng lặp

Một thuật toán hợp lý cho request đã xác thực:

~~~text
1. Request lấy access token snapshot cho account A.
2. Gửi request một lần.
3. Nếu server trả thành công -> xử lý dữ liệu.
4. Nếu trả 401:
   a. Kiểm tra đã thử refresh cho request này chưa.
   b. Nếu chưa, coordinator refresh với token version đã quan sát.
   c. Nếu refresh thành công hoặc token đã được làm mới bởi coroutine khác:
      -> replay request tối đa một lần với token mới.
   d. Nếu server xác nhận refresh credential không hợp lệ:
      -> đưa account A vào ReauthenticationRequired.
   e. Nếu refresh lỗi network:
      -> giữ trạng thái chưa xác định/offline.
5. Nếu replay vẫn 401 -> dừng và xử lý theo contract;
   không lặp vòng refresh vô hạn.
~~~

### 12.1. Không tự replay request không an toàn khi chưa có idempotency

Với một GET, retry sau refresh thường đơn giản hơn. Với POST/PUT đồng bộ ghi chú, request có thể đã được server áp dụng rồi response mất. Nếu replay, phải giữ **commandId/idempotency key** và payload/base snapshot.

Đừng sinh command mới khi replay sau 401/timeout chỉ vì HTTP client tự tạo một Request object mới.

### 12.2. 401 không phải luôn là “refresh token bị thu hồi”

Một 401 từ resource endpoint có thể do access token hết hạn, sai audience, credential không được gửi hoặc policy khác. Chỉ endpoint refresh hoặc contract xác thực có thể giúp phân biệt chính xác. Không xóa credential ngay sau **401 đầu tiên** nếu hệ thống hỗ trợ refresh đúng cách.

### 12.3. Không logout vì 403 của một note cụ thể

Nếu A có quyền đăng nhập nhưng không có quyền đọc N99, request có thể nhận 403. Màn hình nên báo quyền truy cập tài nguyên bị từ chối. Điều đó không đủ để kết luận cả session A không hợp lệ.

## 13. OfflineLimited: chính sách rõ thay vì suy đoán

Khi mở lại ở chế độ offline, app có thể vẫn có cached notes A/N42 trong Room. Nhưng khả năng dùng chúng tùy chính sách:

| Điều kiện | Cách xử lý có thể phù hợp |
|---|---|
| Có phiên cục bộ đã thiết lập trước, cache đã được bảo vệ và offline được phép | OfflineLimited(A): đọc/sửa dữ liệu Room của A, không gọi API |
| Dữ liệu nhạy cảm yêu cầu xác thực mới | Màn xác thực/giới hạn, có thể cần mở khóa cục bộ |
| Không có credential hoặc account metadata nhất quán | Không tự đoán account; chuyển SignedOut/NeedAuth |
| Token đã biết hết hạn, server không truy cập được | Chưa thể biết refresh còn hợp lệ; không tự coi revoked |
| Server từng xác nhận revoked trước khi offline | Không khôi phục quyền dựa trên cache token cũ |
| Máy chưa từng đăng nhập hoặc chưa có cache | Không có bằng chứng để mở dữ liệu private |

Không có một lựa chọn offline duy nhất cho mọi sản phẩm. Với ứng dụng học tập nhiều thiết bị, việc cho phép **sửa note đã lưu cục bộ** có thể hữu ích, nhưng phải có bảo vệ dữ liệu và quy tắc đồng bộ khi online trở lại.

### 13.1. Trạng thái “không biết” không được gọi là “đã xác thực”

Ví dụ thông điệp:

> “Bạn đang xem ghi chú đã lưu trên thiết bị. Chưa thể kiểm tra phiên với máy chủ. Những thay đổi mới sẽ chờ đồng bộ.”

Không nói “Phiên vẫn còn hiệu lực” hoặc “Phiên đã bị thu hồi” nếu không có phản hồi đáng tin từ server.

### 13.2. Khi mạng trở lại

SessionRepository cần kích hoạt một cơ hội xác minh/refresh phù hợp, không nhất thiết dựa vào mỗi lần Compose recomposition. Nếu phiên được chấp nhận, chuyển sang Authenticated(A), cho WorkManager xử lý outbox. Nếu bị server từ chối dứt khoát, chuyển ReauthenticationRequired và **không tự gửi những lệnh chờ cũ** cho tới khi có quyền phù hợp.

### 13.3. NetworkType.CONNECTED không phải bằng chứng xác thực

WorkManager có thể được đánh thức khi Android báo có mạng, nhưng request vẫn có thể lỗi. Không dùng network callback hoặc `isConnected=true` để chuyển session sang Authenticated nếu backend chưa được xác minh theo policy.

## 14. Room và dữ liệu theo account khi mở lại

Một mô hình entity:

~~~kotlin
@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val content: String,
    val remoteRevision: Long?,
    val localRevision: Long,
    val pendingSync: Boolean
)
~~~

DAO phải scope theo account:

~~~kotlin
@Dao
interface NotesDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId " +
        "ORDER BY noteId"
    )
    fun observeNotes(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?
}
~~~

Chỉ dùng `noteId` trong query là nguy hiểm khi A và B có cùng N42. `accountId` trong database vừa là phạm vi nghiệp vụ vừa giúp cách ly UI; backend vẫn cần xác minh quyền độc lập.

### 14.1. Không hiển thị dữ liệu A khi session đã chuyển sang B

Nếu một ViewModel cũ vẫn còn `StateFlow<List<NoteEntity>>` từ A, Compose có thể hiển thị snapshot A trong thời gian B đang bootstrap, dù query mới sắp chạy.

Giải pháp phải phối hợp:

- Root auth state chuyển sang Checking trong lúc đổi session.
- Protected navigation graph của A bị loại bỏ.
- ViewModel/repository scope theo account đúng.
- Query Room có điều kiện account rõ ràng.
- UI không tái sử dụng snapshot A làm placeholder cho B.
- Các callback đang chạy của A không ghi dữ liệu vào state của B.

### 14.2. Cache offline và quyền truy cập là hai tầng

Dù một row của A còn trong Room, điều đó không có nghĩa B được đọc row đó. Tầng session quyết định account nào được mở ở UI; tầng repository chỉ trả dữ liệu scope theo account; backend kiểm tra quyền khi truy cập online. Từng tầng có vai trò khác nhau.

### 14.3. Chính sách xóa dữ liệu sau thu hồi

Tùy sản phẩm, revocation có thể yêu cầu khóa truy cập ngay, xóa credential, vô hiệu hóa dữ liệu local hoặc giữ bản nháp chưa sync để người dùng khôi phục sau xác thực.

Không **mặc định xóa sạch Room ngay khi refresh timeout**. Nếu server xác nhận revocation, thực thi chính sách retention/xóa an toàn đã được định nghĩa; với dữ liệu đặc biệt nhạy cảm, có thể cần xóa hoặc khóa local cache, nhưng phải tách khỏi những lỗi mạng không xác định.

## 15. Outbox/WorkManager khi phiên hết hạn hoặc bị thu hồi

Một command đồng bộ offline có thể trông như:

~~~kotlin
@Entity(
    tableName = "sync_commands",
    indices = [
        Index(
            value = ["accountId", "commandId"],
            unique = true
        )
    ]
)
data class SyncCommandEntity(
    @PrimaryKey(autoGenerate = true)
    val queueId: Long = 0L,
    val accountId: String,
    val commandId: String,
    val noteId: String,
    val baseRevision: Long?,
    val localRevision: Long,
    val payloadJson: String,
    val state: String
)
~~~

Giả sử A/N42 được sửa offline, outbox có C101. Người học đóng app rồi mở lại khi refresh token của A đã bị thu hồi.

**Đúng:** Worker không gửi C101 bằng token B hoặc token A đã bị server từ chối; command được giữ/khóa theo chính sách, UI báo cần đăng nhập/xử lý.

**Sai:** Worker lấy “token hiện tại” của bất kỳ session nào, chỉ nhìn `commandId`, rồi cố đồng bộ A/N42 bằng quyền B.

### 15.1. Scope Worker theo account

Một WorkRequest có thể mang account ID trong Data:

~~~kotlin
val request =
    OneTimeWorkRequestBuilder<SyncNotesWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .setInputData(
            workDataOf("account_id" to accountId)
        )
        .build()
~~~

Đây chỉ là dữ liệu scope, **không phải token quyền**. Worker phải đọc command trong Room theo account, lấy credential phù hợp với account và xác minh credential còn được sử dụng trước khi gửi.

### 15.2. Lỗi 401 không phải lỗi kết nối để retry vô hạn

Khi server trả “refresh token revoked” theo contract, Worker không nên trả `Result.retry()` mãi với cùng credential. Nó có thể đánh dấu `WAITING_AUTH` và kết thúc lần chạy, sau đó được đánh thức khi account A đã có quyền hợp lệ.

Nếu request timeout hoặc DNS lỗi, trạng thái có thể vẫn pending/retry theo backoff; không đánh dấu revoked nếu server chưa xác nhận.

### 15.3. WorkManager có thể chạy sau khi session UI đã đổi

WorkManager không sống theo lifecycle một màn Compose. Một tác vụ enqueue từ A có thể chạy sau khi UI mở B. Vì vậy **không** để Worker đọc `currentToken` global mà bỏ qua `command.accountId`.

### 15.4. Token không nên nằm trong WorkManager Data

WorkManager Data không phải kho bí mật. Không đặt access token/refresh token hoặc toàn bộ nội dung ghi chú vào tên unique work, tags hoặc Data. Worker đọc payload qua Room và credential qua kho bảo mật phù hợp tại lúc chạy.

## 16. Khi phiên thay đổi, outbox cần giữ trạng thái nghiệp vụ

Khi mở lại ứng dụng sau khi phiên hết hạn hoặc bị thu hồi, không chỉ màn hình phải thay đổi; **những lệnh WorkManager đang chờ** cũng phải được kiểm soát.

| Command state trong Room | Ý nghĩa | Hành động khi kiểm tra lại phiên |
|---|---|---|
| `PENDING` | Đang chờ đồng bộ | Chỉ gửi nếu credential của đúng account được cho phép |
| `IN_FLIGHT` | Đã được claim, có thể đã tới server | Recovery và đối chiếu kết quả idempotent |
| `WAITING_AUTH` | Thiếu phiên hợp lệ | Không retry với credential của account khác |
| `CONFLICT` | Base revision không khớp | Giải quyết nội dung, không retry mù |
| `ACKED` | Server đã xác nhận command | Không coi là chưa gửi để tạo lệnh mới |
| `FAILED_PERMANENT` | Lỗi không tự phục hồi | Giữ lý do và dữ liệu theo policy |

Nếu refresh token của A bị server thu hồi, command C101 của A có thể chuyển sang `WAITING_AUTH`. Không tự xóa payload cục bộ chỉ vì một command không thể gửi ngay; chính sách bảo vệ dữ liệu và logout cần quyết định rõ khi nào dữ liệu phải bị xóa hoặc khóa.

### 16.1. Response cũ tới sau khi người dùng đổi tài khoản

~~~text
T0  Worker gửi command C101 của A.
T1  Người học logout A, đăng nhập B.
T2  Root navigation chuyển sang B.
T3  Server trả ACK của C101.
~~~

Worker **không được** vì ACK ở T3 mà:

- Đặt active account về A.
- Đưa access token A vào phiên B.
- Ghi ACK của A sang command có ID tương tự của B.
- Xóa pending của bản nháp B.
- Tự mở lại màn A/N42.

ACK có thể vẫn được ghi cho chính command A nếu policy cho phép và điều kiện owner/lease đúng. Nhưng không được dùng kết quả xử lý lệnh cũ để phục hồi session đã đóng.

### 16.2. WorkInfo không phải trạng thái đồng bộ của từng ghi chú

Một Worker có thể trả `Result.success()` vì không còn command **đủ điều kiện chạy ngay**, dù Room vẫn còn WAITING_AUTH/CONFLICT. `WorkInfo.State.SUCCEEDED` không chứng minh tất cả ghi chú đã được server đồng bộ.

Để hiển thị “Đã đồng bộ”, cần kiểm tra ACK theo account, commandId và local revision phù hợp.

## 17. Thu hồi trên server không nhất thiết được phát hiện tức thời

Người dùng nhấn “Đăng xuất khỏi mọi thiết bị” trên trang web. Server có thể thu hồi refresh token, access token hoặc session, nhưng thời điểm các thiết bị khác biết điều này phụ thuộc thiết kế backend.

- Nếu resource server kiểm tra session trên từng request, một request mới có thể bị từ chối ngay.
- Nếu access token tự chứa vẫn được chấp nhận tới hết TTL mà không kiểm tra revocation, máy khách có thể chưa phát hiện cho tới khi token hết hạn.
- Nếu có endpoint validate/introspect, app có thể kiểm tra sớm khi online.
- Push notification có thể làm tín hiệu đánh thức kiểm tra, nhưng không thay thế bằng chứng xác thực từ server.
- Khi thiết bị offline, app **không thể biết** server đã thu hồi phiên tại thời điểm nào.

### 17.1. Không hứa thu hồi tức thời nếu backend không hỗ trợ

Một JWT có `exp` trong tương lai vẫn có thể được resource server chấp nhận hoặc từ chối theo chính sách revocation. Client chỉ có thể phản ứng với contract; không thể dùng một hàm kiểm tra local timestamp để bắt backend ngừng chấp nhận token.

Kiến trúc cần thống nhất thời hạn token, quy tắc revocation, introspection/session version và cách thông báo sự kiện thay đổi phiên.

### 17.2. Force stop không đảm bảo Worker đang chạy

Khi app bị force-stop, không được mặc định WorkManager sẽ kịp refresh hoặc revoke token trong nền. Khi người dùng mở app trở lại, bootstrap đọc session từ persistence và xác minh theo chính sách từ đầu.

## 18. Logout cục bộ, remote logout và account switch

Ba hành động khác nhau:

| Thao tác | Kết quả cần bảo đảm ở UI |
|---|---|
| Người học chủ động logout A | Màn riêng tư A được đóng ngay trên thiết bị |
| Server báo phiên A bị revoke | Không tiếp tục truy cập API A bằng credential cũ |
| Người học chuyển A → B | Scope Room/Navigation/ViewModel của A không được hiện trong B |

### 18.1. Logout offline vẫn có hiệu lực trên thiết bị

Không nên giữ `AccountHomeRoute(A)` hiển thị vì endpoint remote logout đang timeout. Local logout cần thu hồi quyền UI ngay, vô hiệu hóa credential ở tầng yêu cầu HTTP và thực thi chính sách cache/outbox.

Nếu sản phẩm cho phép giữ bản nháp chưa đồng bộ, cần cách bảo vệ và khôi phục có kiểm soát; nếu dữ liệu phải xóa theo chính sách, nên cảnh báo rõ tác động khi có thể.

### 18.2. Remote revoke có thể thất bại

Nếu app không gọi được endpoint revoke, backend có thể vẫn chấp nhận token cũ trong một khoảng thời gian. Đây là vấn đề phải giải quyết cùng backend/token TTL và chính sách thu hồi, không phải lý do để giữ UI đã logout mở hoặc tiếp tục sử dụng credential cũ.

### 18.3. Không coi “đã logout local” là server đã xác nhận

Khi không có mạng, UI có thể xác nhận “Đã đăng xuất khỏi thiết bị này” nhưng không khẳng định “Tất cả phiên trên server đã bị thu hồi” nếu request chưa được server xác nhận.

## 19. Race bootstrap, refresh và đổi tài khoản: session epoch

Một race rất dễ bỏ sót:

~~~text
T0  App bắt đầu bootstrap A, session epoch=10.
T1  Refresh A/R1 gửi đi.
T2  Người dùng logout A, epoch=11.
T3  Người dùng login B, epoch=12.
T4  Response A/R2 của yêu cầu epoch=10 đến muộn.
~~~

Nếu tại T4 callback cũ cập nhật activeAccount thành A, app vừa làm **sống lại một phiên đã đóng**, có thể khiến dữ liệu A hiển thị trong UI B.

### 19.1. Session epoch tách khỏi accountId

~~~kotlin
data class SessionSnapshot(
    val accountId: String?,
    val epoch: Long
)

interface SessionEpochRepository {
    suspend fun snapshot(): SessionSnapshot

    suspend fun updateIfEpoch(
        expectedEpoch: Long,
        newAccount: String?
    ): Boolean
}
~~~

Đây là interface kiến trúc. Mỗi lần login, logout hoặc switch account có ý nghĩa cần tăng epoch. Khi response cũ đến, chỉ commit nếu epoch còn đúng **và** account/token version phù hợp.

### 19.2. Logout rồi login lại cùng account vẫn là phiên khác

Nếu A logout rồi login lại A, accountId vẫn bằng A nhưng session mới có epoch khác. Một response refresh của phiên A cũ không được ghi đè token phiên A mới chỉ vì owner giống nhau.

### 19.3. Mutex refresh không đủ nếu logout không phối hợp

Mutex giải quyết hai coroutine cùng refresh R1 trong một process, nhưng login/logout cũng phải tham gia hệ thống kiểm tra epoch/atomic credential updates. Không chỉ dựa vào cancellation, bởi request cũ có thể đã được gửi và trả response sau khi root UI đã đổi.

## 20. Deep link và Navigation sau khi khôi phục tiến trình

Giả sử Android khởi động app bằng:

~~~text
notesapp://notes/N42?account=A
~~~

Màn detail không được hiển thị A/N42 chỉ vì deep link có account A. Quy trình:

1. Nhận/parse deep link, giữ đích đến dự kiến dưới dạng dữ liệu nhỏ đã validate.
2. Root UI bắt đầu Checking.
3. SessionRepository xác định account và quyền theo policy.
4. Nếu Authenticated(A), kiểm tra quyền dữ liệu rồi điều hướng A/N42.
5. Nếu OfflineLimited(A), chỉ mở dữ liệu A cục bộ theo chính sách.
6. Nếu session B, không tự dùng tài khoản B để đọc A/N42; yêu cầu switch/login hợp lệ nếu cần.
7. Khi bị revoke, loại protected back stack cũ; Back không được hiện A/N42.
8. Nếu không có quyền trên note, hiển thị lỗi tài nguyên, không mặc định logout toàn account.

### 20.1. SavedStateHandle lưu gì?

Có thể lưu noteId, filter hoặc pending destination nhỏ. Không lưu access token, refresh token, toàn bộ Room rows hay trạng thái “được xác thực vĩnh viễn” trong SavedStateHandle.

### 20.2. Khôi phục navigation không chứng minh còn quyền

Android có thể khôi phục NavController ở một protected destination sau process death. Vì vậy auth root phải **đánh giá lại session** trước khi render note. Chỉ việc route từng được mở hôm qua không chứng minh quyền hôm nay vẫn còn.

### 20.3. Tránh lưu token trong deep link

URI có thể xuất hiện trong intent, lịch sử, logs và những bề mặt không được coi là kho bí mật. Deep link nên mang định danh tài nguyên cần kiểm tra quyền, không mang refresh token.

## 21. Thông điệp UI và trải nghiệm người dùng

| Kết quả đánh giá | Thông báo phù hợp |
|---|---|
| Checking | “Đang kiểm tra phiên đăng nhập…” |
| Refresh access token | “Đang xác thực lại…” |
| Refresh thành công | Tiếp tục vào account, không cần cảnh báo |
| Server xác nhận session không hợp lệ | “Phiên đăng nhập đã kết thúc. Vui lòng đăng nhập lại.” |
| Refresh token bị thu hồi | “Phiên không còn được chấp nhận. Cần đăng nhập lại.” |
| Offline, được xem cache | “Đang xem dữ liệu trên thiết bị. Chưa thể kiểm tra phiên với máy chủ.” |
| Offline, yêu cầu online verify | “Cần kết nối để xác minh trước khi tiếp tục.” |
| Chỉ thiếu quyền một note | “Bạn không có quyền xem ghi chú này.” |
| Có outbox chưa đồng bộ | “Một số thay đổi đang chờ đồng bộ.” |

### 21.1. Không nói “phiên bị thu hồi” chỉ vì timeout

Đây là thông điệp sai và có thể khiến người học mất niềm tin. Nếu chưa có phản hồi xác thực đáng tin, nói đúng là **chưa thể xác minh**.

### 21.2. Không tự điều hướng liên tục khi recomposition

Đặt xử lý trạng thái vào SessionRepository/ViewModel; Compose chỉ render từ StateFlow. Một loạt hiệu ứng điều hướng do state chập chờn Checking/SignIn/Checking có thể phá back stack và gây vấn đề accessibility.

### 21.3. Tránh lộ note cũ dưới overlay

Khi phát hiện session không hợp lệ, đừng chỉ đặt dialog đăng nhập trên màn A/N42 và để nội dung phía sau hiển thị. Protected graph của A phải được chặn/loại bỏ theo policy. Với ứng dụng nhạy cảm, đánh giá riêng việc bảo vệ screenshot/recents preview.

## 22. Unit test trạng thái phiên

Dùng fake credential store và fake auth gateway có thể điều khiển từng response:

~~~kotlin
sealed interface VerifyResult {
    data object Accepted : VerifyResult
    data object AccessExpired : VerifyResult
    data object Revoked : VerifyResult
    data object NetworkUnavailable : VerifyResult
}

interface AuthGateway {
    suspend fun verify(
        accessToken: String
    ): VerifyResult
}
~~~

Production gateway phải kiểm tra protocol thật, không dựa vào những enum tự dựng này như bằng chứng server phản hồi. Fake chỉ phục vụ test logic.

### 22.1. Access token hết hạn, refresh vẫn hợp lệ

~~~kotlin
@Test
fun expiredAccessButRefreshValidRestoresAccount() = runTest {
    // Given: credential A có access token hết hạn.
    // Fake refresh trả token mới thuộc A.
    // When: SessionRepository.bootstrap().
    // Then: cuối cùng là Authenticated(A).
    // And: token mới được lưu atomically.
    // And: không render note của B.
}
~~~

Đây là khung test, cần fixture thực, assertion và import phù hợp.

### 22.2. Server thu hồi refresh token

~~~kotlin
@Test
fun revokedRefreshRequiresSignIn() = runTest {
    // Given: credential A tồn tại cục bộ.
    // Fake refresh endpoint trả invalid_grant/revoked.
    // When: bootstrap.
    // Then: ReauthenticationRequired(A).
    // And: request có quyền A không được tiếp tục.
    // And: bản nháp local không bị xóa ngoài policy.
}
~~~

### 22.3. Mạng offline không chứng minh revocation

~~~kotlin
@Test
fun networkErrorIsNotProofOfRevocation() = runTest {
    // Given: A có cached notes và local credential.
    // Fake auth ném IOException.
    // When: bootstrap.
    // Then: OfflineLimited(A) nếu policy cho phép,
    // hoặc màn chưa thể xác minh nếu policy yêu cầu mạng.
    // Never: kết luận server đã revoke session.
}
~~~

### 22.4. Hai request cùng nhận 401

~~~text
Given:
  X và Y đều dùng access token version 5.
  Cả hai nhận 401 vì token hết hạn.

When:
  X và Y gọi RefreshCoordinator.

Then:
  Không gửi hai refresh requests bằng R1 trong cùng phiên process.
  Token version 6 được commit đúng một lần.
  Request còn lại thấy token mới, không logout nhầm do rotation.
~~~

Dùng test dispatcher hoặc CompletableDeferred để điều khiển race, không dùng Thread.sleep và hy vọng timing may mắn.

### 22.5. Kết quả A tới sau khi B login

~~~text
Given: A/epoch=10 đang refresh.
When: logout A -> epoch=11; login B -> epoch=12.
And: response của A/epoch=10 đến muộn.
Then: activeAccount vẫn là B/epoch=12.
And: token A cũ không ghi vào credential B.
And: navigation không mở A/N42.
~~~

## 23. Integration test với Room, HTTP và Compose

Có thể kết hợp:

- MockWebServer hoặc fake HTTP transport cho kết quả 200, 401, 403, invalid_grant, timeout.
- Room database test có thể kiểm tra scoping theo account.
- Coroutines test với runTest/TestDispatcher.
- Compose UI testing cho auth graph, root checking và deep link.
- WorkManager testing để kiểm soát Worker theo account và lỗi phiên.
- Device test để kiểm tra process recreation, background, offline và privacy.

### 23.1. Kiểm tra refresh đúng một lần

~~~text
GET /notes -> 401 ACCESS_EXPIRED
POST /auth/refresh -> 200 tokens mới
GET /notes (replay) -> 200

Expected:
  Chỉ một refresh cho request.
  Replay dùng token mới.
  Không có vòng lặp 401 -> refresh vô hạn.
~~~

Nếu refresh endpoint trả invalid_grant theo contract, không replay GET bằng access token cũ.

### 23.2. 403 của một note không logout cả tài khoản

~~~text
GET /accounts/A/notes/N99 -> 403
GET /accounts/A/notes/N42 -> 200

Expected:
  UI báo thiếu quyền N99.
  Session A không bị xóa chỉ do N99.
~~~

### 23.3. Test A/N42 và B/N42

Fixture:

~~~text
Room A/N42 = "Kotlin Flow"
Room B/N42 = "Room DAO"

A mở A/N42.
A logout, B login.
B mở B/N42.

Expected:
  Không có frame nào hiển thị nội dung A trong UI B.
  DAO luôn lọc theo account.
  Back/deep link không hồi sinh route A.
  Worker B không đọc outbox A.
~~~

### 23.4. Process death khác Activity recreation

Xoay thiết bị thường kiểm tra Activity recreation, không nhất thiết làm mất toàn bộ RAM. Để kiểm tra process death, cần môi trường test khởi tạo lại dependency từ persistence và không dựa vào singleton còn sống.

## 24. Ma trận kiểm thử khi mở lại app

| Ca | Điều kiện | Kỳ vọng |
|---|---|---|
| 1 | Không có local credential | SignedOut |
| 2 | Access hết hạn, refresh hợp lệ | Authenticated(A) sau refresh |
| 3 | Access chưa hết hạn nhưng server revoke | Reauth theo hợp đồng xác thực |
| 4 | Refresh token bị server thu hồi | Không gọi API với credential cũ |
| 5 | Refresh timeout | Không tự kết luận revoked |
| 6 | Offline, policy cho xem cache | OfflineLimited(A), dữ liệu scope A |
| 7 | Offline, policy yêu cầu online | Không hiện private notes |
| 8 | CONNECTED nhưng API 503 | Không báo sai phiên bị thu hồi |
| 9 | 403 chỉ đối với N99 | Không logout toàn bộ A |
| 10 | Cùng noteId ở A và B | Không hiển thị lẫn dữ liệu |
| 11 | Process death khi đang refresh | Bootstrap lại từ persistence |
| 12 | Refresh rotation với hai request 401 | Không gửi hai refresh dùng R1 |
| 13 | Logout A khi refresh A chạy | Response cũ không hồi sinh phiên |
| 14 | Logout rồi login lại A | Kiểm tra epoch mới |
| 15 | A → B, Worker A được đánh thức | Không gửi A bằng token B |
| 16 | Worker A timeout sau server commit | Retry cùng commandId, idempotent |
| 17 | ACK revision cũ | Không xóa pending revision mới |
| 18 | Deep link tới A khi session B | Cần xác minh quyền/đổi account hợp lệ |
| 19 | Xoay màn hình | Không gây refresh hoặc đổi graph dư thừa |
| 20 | Force stop rồi mở lại | Không giả định Worker đã chạy |
| 21 | Mất key mã hóa sau restore | Yêu cầu login lại, không coi revoke |
| 22 | Clock skew | Không tin tuyệt đối vào thời hạn local |
| 23 | Replay request vẫn 401 | Dừng refresh loop |
| 24 | Logout khi offline | UI chặn phiên cũ ngay theo policy |
| 25 | Có bản nháp chưa ACK | Không xóa do lỗi mạng |

### 24.1. Test không chỉ assert trạng thái cuối

Nếu state cuối là Authenticated(B) nhưng trong vài frame UI từng hiển thị A/N42, app vẫn có lỗi privacy. Dùng Compose semantics hoặc screenshot/visibility assertion ở các điểm chuyển tiếp để phát hiện lộ dữ liệu.

### 24.2. Kiểm thử sự kiện độc lập

Các ca “refresh thành công”, “refresh revoked” và “refresh timeout” nên có fixture riêng. Không cộng dồn phản hồi của các ca độc lập vào cùng lần bootstrap trừ khi có yêu cầu kiểm thử một chuỗi phức tạp có chủ đích.

## 25. Kiểm tra thủ công trên thiết bị thật

Quy trình thử nghiệm:

1. Đăng nhập A và tạo ghi chú A/N42.
2. Đưa app vào nền, cấu hình backend test để access token hết hạn.
3. Mở lại app từ launcher; xác nhận UI Checking trước khi vào Home.
4. Cho refresh hợp lệ; kiểm tra chỉ một chuỗi refresh hợp lý và nội dung A đúng.
5. Thu hồi refresh token A từ môi trường test; đóng/mở app, xác nhận cần login lại.
6. Tắt mạng, mở app với credential local nhưng server chưa thể xác minh; kiểm tra OfflineLimited theo policy, không báo giả “revoked”.
7. Login B, kiểm tra Back và deep link không mở lại note A.
8. Kích hoạt WorkManager khi còn outbox A; đảm bảo không dùng token B.
9. Xoay màn hình và thử khởi động sau process death.
10. Kiểm tra TalkBack, nút đăng nhập lại, thông báo lỗi và không lộ nội dung note dưới overlay.

### 25.1. Không đánh đồng các kiểu “đóng ứng dụng”

Activity recreation, process death, swipe recent tasks và force stop có semantics khác nhau tùy phiên bản Android/hãng sản xuất. Mô tả rõ thao tác QA đã thực hiện thay vì chỉ ghi “kill app”.

### 25.2. Log đủ để chẩn đoán nhưng không lộ bí mật

Có thể log state chuyển từ Checking → NeedReauth, mã lỗi đã phân loại và session epoch đã ẩn danh. Không log raw access/refresh token, payload ghi chú hoặc thông tin định danh nhạy cảm.

## 26. Bài thực hành: bốn ca mở lại ứng dụng

**Bối cảnh giả định:** ứng dụng Android dùng Kotlin, Jetpack Compose, ViewModel/StateFlow, Room và WorkManager. Có hai tài khoản A/B, backend cấp access token và refresh token với rotation. Dữ liệu Room được scope theo account.

| Thuộc tính | Giá trị |
|---|---|
| Ghi chú A/N42 | “Kotlin Flow” |
| Ghi chú B/N42 | “Room DAO” |
| Lệnh chờ A | C101 cập nhật A/N42, chưa ACK |
| Offline policy | Cho phép xem/sửa cache A đã được bảo vệ sau khi xác định local identity, không cho gửi API khi chưa xác minh |
| Credential | Lưu an toàn với token version và session epoch |

**Ca A:** access token của A hết hạn, refresh token hợp lệ; server trả token mới.

**Ca B:** server xác nhận refresh token của A bị thu hồi.

**Ca C:** thiết bị hoàn toàn offline; chưa thể xác minh server còn chấp nhận A hay không.

**Ca D:** refresh A đang thực hiện thì người dùng logout A rồi login B; response A tới sau.

Đây là **bốn ca độc lập**, mỗi ca bắt đầu bằng fixture riêng.

### Yêu cầu 1 — Session state và khởi động

1. Viết sealed type Checking, Authenticated, OfflineLimited, ReauthenticationRequired và SignedOut.
2. Xây SessionRepository.bootstrap và StateFlow trong ViewModel.
3. Giải thích vì sao isLoggedIn Boolean không đủ và không thể tin JWT exp là bằng chứng không revoke.
4. Tạo root UI không hiển thị ProtectedGraph trước khi biết session hợp lệ.
5. Lưu credential ở tầng bảo mật, không phải Navigation arguments.

### Yêu cầu 2 — Refresh và phân loại lỗi

1. Ca A cần refresh thế nào và khi nào mở Home(A)?
2. Ca B thay đổi state gì, Worker C101 có được gửi ngay không?
3. Ca C có được nói “server đã xác thực phiên A” không?
4. Phân biệt resource 401 với 403 chỉ của một note.
5. Nêu cách tránh hai refresh requests đồng thời cùng dùng R1.

### Yêu cầu 3 — Tài khoản và đồng bộ nền

1. Xây Room DAO lọc `(accountId,noteId)`.
2. Scope WorkManager/outbox theo account, không dùng token B cho A.
3. Ca D dùng session epoch để chặn response cũ như thế nào?
4. Logout offline xử lý local UI và remote revoke khác nhau ra sao?
5. Nếu request C101 timeout sau commit, có được đổi commandId khi retry không?

### Yêu cầu 4 — Kiểm thử

1. Unit test refresh hợp lệ -> Authenticated(A).
2. Unit test revoked -> NeedReauth(A).
3. Unit test offline -> OfflineLimited(A) theo policy đã cho.
4. Integration test A/N42 và B/N42 không trộn.
5. Test logout A / login B khi response A đến muộn.
6. Test process death, deep link, Back và Worker WAITING_AUTH.

### Gợi ý tự đối chiếu

| Ca | Session state | UI/Data | WorkManager |
|---|---|---|---|
| A | Authenticated(A) sau refresh | Mở A/N42 đúng quyền | Có thể sync C101 |
| B | ReauthenticationRequired(A) | Không dùng credential cũ | C101 chờ xác thực lại |
| C | OfflineLimited(A) theo policy | Chỉ cache A; báo chưa xác minh server | Chưa gửi nếu không đủ quyền online |
| D | Authenticated(B) | Không được hiển thị A/N42 | Kết quả cũ A không làm đổi phiên B |

Mốc race:

~~~text
Bootstrap A với epoch=10.
Logout A -> epoch=11.
Login B -> epoch=12.
Response refresh A/epoch=10 tới muộn.
Active session cuối vẫn là B/epoch=12.
~~~

**Tiêu chí đạt:** phân biệt hết hạn, bị thu hồi và không thể xác minh; giữ dữ liệu offline đúng policy; không rò rỉ A/B; không refresh vô hạn và không làm sống lại session đã đóng.

## 27. Checklist và nguồn tham khảo

### Checklist

- [ ] Root UI bắt đầu từ Checking, không mở Home dựa riêng isLoggedIn.
- [ ] State phân biệt Authenticated, OfflineLimited, NeedReauth và SignedOut.
- [ ] Timeout/IOException không tự được coi là phiên revoked.
- [ ] JWT exp/local expiry không được coi là bằng chứng server chưa thu hồi.
- [ ] Kho credential an toàn, có chính sách backup và xử lý mất Keystore key.
- [ ] Token không xuất hiện trong route, SavedStateHandle, WorkManager Data hoặc logs.
- [ ] Refresh token rotation được phối hợp bằng Mutex/version; không dùng R1 đồng thời.
- [ ] Không có vòng 401 → refresh → 401 vô hạn.
- [ ] Có session epoch ngăn response cũ sau logout/login và account switch.
- [ ] Auth graph và protected graph được tách, Back/deep link không hiện nội dung sai quyền.
- [ ] DAO Room dùng account scope; A/N42 khác B/N42.
- [ ] Worker dùng credential đúng account và xử lý WAITING_AUTH khi cần.
- [ ] WorkInfo không thay thế ACK/outbox state.
- [ ] Offline policy được diễn đạt trung thực: chưa xác minh không phải đã revoke.
- [ ] Logout cục bộ có hiệu lực ngay, bất kể remote revoke có thành công hay không.
- [ ] Test cold start, Activity recreation, process death, force stop và account switch.
- [ ] Test token hết hạn, revoked, network unavailable và object-level 403 riêng.
- [ ] Test concurrent 401, token rotation và response đến sai thứ tự.
- [ ] Có chính sách bảo vệ/xóa cache và bản nháp chưa đồng bộ.
- [ ] Không log credential/nội dung nhạy cảm; UI hỗ trợ TalkBack/khả năng truy cập.

### Tài liệu tham khảo

- [Android Developers — App architecture](https://developer.android.com/topic/architecture): các tầng UI/data và ViewModel.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): UI state và state holders.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): quan sát session state.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): protected graph, route và back stack.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): metadata nhỏ, không mặc định mã hóa token.
- [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore): quản lý khóa mật mã.
- [Android Developers — Credential Manager](https://developer.android.com/identity/sign-in/credential-manager): các luồng đăng nhập hỗ trợ.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu dữ liệu cục bộ theo account.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): offline data và đồng bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững.
- [OAuth 2.0 RFC 6749](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens và invalid_grant.
- [OAuth Security Best Current Practice RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): token security và rotation.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): định danh và session trong hệ thống OIDC.
- [HTTP Semantics RFC 9110](https://www.rfc-editor.org/rfc/rfc9110): 401, 403, 404 và response semantics.
- [OWASP MAS](https://mas.owasp.org/): ứng dụng di động và lưu trữ credential.
- [OWASP API BOLA](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): phân quyền theo đối tượng.

**Ghi nhớ:** khi mở lại ứng dụng, **access token hết hạn** có thể được refresh; **phiên/refresh token đã bị server thu hồi** cần đăng nhập lại; còn **mạng lỗi** chỉ khiến app chưa thể biết phiên phía server có còn hợp lệ hay không. Dùng SessionRepository/StateFlow để bắt đầu từ Checking, phối hợp refresh và session epoch, cách ly Room/Navigation/WorkManager theo tài khoản. Không tin một Boolean isLoggedIn đã lưu từ hôm qua, không dùng token B để gửi lệnh A và không xóa bản nháp offline chỉ vì refresh timeout.

