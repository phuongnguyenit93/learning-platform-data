# Phân biệt tài khoản, phiên máy chủ và xác thực trên thiết bị

> **Chương:** Phiên và tài khoản  
> **Ngữ cảnh:** Ứng dụng Android viết bằng Kotlin và Jetpack Compose cho phép người dùng đăng nhập, xem ghi chú qua Room khi mất mạng và đồng bộ bằng WorkManager. Cùng một người có thể dùng nhiều thiết bị; một thiết bị có thể chuyển giữa nhiều tài khoản. Mở khóa màn hình bằng vân tay không đồng nghĩa đã được máy chủ cho phép truy cập dữ liệu. Bài này tách bạch ba khái niệm dễ bị nhầm: **tài khoản**, **phiên máy chủ** và **xác thực trên thiết bị**.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Định nghĩa **account**, **server-side authentication/session** và **local device authentication**; chỉ ra ranh giới trách nhiệm của từng thành phần.
2. Giải thích quan hệ **một tài khoản – nhiều phiên** và **một thiết bị – nhiều tài khoản** bằng tình huống cụ thể.
3. Phân biệt **accountId**, **sessionId**, **access token**, **refresh token**, **khóa Android Keystore**, **biometric result** và **device identifier**.
4. Phân biệt việc đăng nhập server bằng mật khẩu, federated identity hoặc passkey với thao tác **BiometricPrompt** để mở khóa dữ liệu cục bộ.
5. Mô tả luồng đăng nhập, kiểm tra phiên, làm mới token, đăng xuất, thu hồi phiên và xử lý hết hạn khi điện thoại offline.
6. Thiết kế ViewModel và Jetpack Compose chỉ hiển thị **trạng thái phiên an toàn**, không đưa access/refresh token vào UI state hoặc log.
7. Tách dữ liệu Room, hàng đợi WorkManager, cache và phiên đồng bộ theo **tài khoản đã xác thực**, đặc biệt khi đổi tài khoản.
8. Xây dựng ma trận kiểm thử để phát hiện đăng nhập nhầm, rò rỉ dữ liệu qua tài khoản, dùng token sai và coi nhầm mở khóa thiết bị là server authorization.

**Thông điệp cốt lõi:** Ba câu hỏi **“Bạn là ai trong sản phẩm?”**, **“Máy chủ đang chấp nhận phiên nào?”** và **“Ai vừa mở khóa thiết bị?”** có câu trả lời và nguồn xác minh khác nhau. Không lấy câu trả lời của câu hỏi thứ ba thay cho hai câu đầu.

## 2. Ba khái niệm đứng cạnh nhau nhưng không đồng nghĩa

### 2.1. Tài khoản (account) là danh tính và phạm vi dữ liệu của sản phẩm

**Tài khoản** là hồ sơ hoặc danh tính do hệ thống ứng dụng quản lý, thường có **accountId** ổn định, ví dụ:

~~~text
accountId = acct-102
displayName = Minh
email = minh@example.test
notes = [...]
preferences = [...]
~~~

Thông tin trên là **dữ liệu giả**. Email và tên hiển thị có thể thay đổi; một người có thể có nhiều tài khoản hoặc một tài khoản được sử dụng trên nhiều thiết bị. **accountId** là khóa nghiệp vụ để liên kết ghi chú và quyền trong hệ thống, nhưng bản thân việc biết accountId **không chứng minh quyền truy cập**.

Trong một ứng dụng tổ chức, một người có thể thuộc nhiều workspace/tenant; quyền truy cập không chỉ phụ thuộc vào accountId mà còn role, membership, phạm vi tài nguyên và chính sách hiện hành ở máy chủ.

### 2.2. Phiên máy chủ (server session) là ngữ cảnh đăng nhập được máy chủ chấp nhận

**Phiên máy chủ** thể hiện việc máy chủ chấp nhận một quá trình đăng nhập và có cơ chế nhận diện các request tiếp theo. Một tài khoản có thể có nhiều phiên đồng thời:

~~~text
Tài khoản acct-102
    ├── Phiên session-phone-01 trên điện thoại
    ├── Phiên session-tablet-02 trên máy tính bảng
    └── Phiên session-web-03 trong trình duyệt
~~~

Phiên có thể bị hết hạn, logout hoặc thu hồi riêng lẻ. **Xóa phiên trên một thiết bị không có nghĩa tài khoản bị xóa**; đăng xuất khỏi điện thoại cũng không nhất thiết đăng xuất khỏi máy tính bảng.

Một server có thể:

- Lưu **session record** có trạng thái, hạn dùng và danh tính user, rồi tra cứu bằng session ID/cookie.
- Phát hành **access token** tự chứa thông tin (ví dụ JWT) và xác minh chữ ký, thời hạn, audience, scopes; đồng thời duy trì trạng thái phiên/refresh token hoặc danh sách thu hồi khi cần.
- Sử dụng **cookie phiên**, token truy cập và refresh token theo những cơ chế khác nhau.

Không phải hệ thống nào cũng có một hàng `sessions` duy nhất trong database. Trong bài, **phiên** là khái niệm logic về ngữ cảnh xác thực mà backend quyết định chấp nhận hoặc từ chối.

### 2.3. Xác thực trên thiết bị (local device authentication) kiểm tra người đang dùng thiết bị

**Xác thực trên thiết bị** là việc Android xác minh một người hiện tại có thể thực hiện hành động được bảo vệ bằng các yếu tố cục bộ, như:

- Sinh trắc học qua **BiometricPrompt** khi phù hợp: vân tay, khuôn mặt hoặc yếu tố do thiết bị hỗ trợ theo cấp độ được yêu cầu.
- **Device credential**: PIN, pattern hoặc mật khẩu màn hình khóa.
- Khóa trong **Android Keystore** được cấu hình cần xác thực người dùng để sử dụng, tùy chính sách và API.

Kết quả thành công có thể cho phép **hiển thị hoặc giải mã dữ liệu cục bộ** hay thực hiện một thao tác nhạy cảm trong ứng dụng. Nhưng chỉ nhận một callback `onAuthenticationSucceeded` **không tạo ra một phiên server mới**, không chứng minh chủ tài khoản `acct-102` đã đăng nhập và không cấp quyền tự động trên backend.

### 2.4. Bảng so sánh nhanh

| Câu hỏi | Tài khoản | Phiên máy chủ | Xác thực trên thiết bị |
| --- | --- | --- | --- |
| Xác định điều gì? | Danh tính/phạm vi dữ liệu trong sản phẩm. | Một ngữ cảnh đăng nhập được server chấp nhận. | Người hiện tại vượt qua yêu cầu mở khóa cục bộ. |
| Ai quyết định? | Hệ thống quản lý tài khoản và quyền. | Backend/identity provider theo contract. | Android OS/hardware và chính sách app. |
| Ví dụ | `acct-102` | `session-phone-01` | BiometricPrompt thành công lúc 09:00. |
| Có thể nhiều giá trị? | Một thiết bị dùng nhiều account. | Một account có nhiều session. | Một session có nhiều lần local unlock. |
| Hết hạn/thu hồi? | Account có thể bị vô hiệu/xóa. | Phiên/token có thể hết hạn hoặc bị revoke. | Kết quả mở khóa có phạm vi/thời điểm ngắn; enrollment hoặc lock screen có thể thay đổi. |
| Có thể dùng để gọi API? | **Không**, chỉ biết accountId là chưa đủ. | **Có**, khi cung cấp bằng chứng xác thực hợp lệ và đủ quyền. | **Không trực tiếp**; chỉ khi kết hợp một giao thức server phù hợp. |
| Có đảm bảo dữ liệu cloud đã đồng bộ? | Không. | Không. | Không. |

**Ghi nhớ:** **“đã mở khóa ứng dụng”** có thể là một trạng thái UI; **“đã đăng nhập”** chỉ chính xác khi phiên server đã được xác nhận phù hợp. **“đã đồng bộ”** còn phải chờ server xử lý nghiệp vụ ghi chú, không phụ thuộc riêng vào hai trạng thái trên.

## 3. Một tình huống có hai thiết bị và hai tài khoản

Ta dùng bộ dữ kiện giả cố định:

| Ký hiệu | Mô tả |
| --- | --- |
| **A** | Tài khoản `acct-A`, ghi chú riêng của A. |
| **B** | Tài khoản `acct-B`, ghi chú riêng của B. |
| **D1** | Điện thoại Android số 1. |
| **D2** | Máy tính bảng Android số 2. |
| **SA1** | Phiên server của A trên D1. |
| **SA2** | Phiên server của A trên D2. |
| **SB1** | Phiên server của B trên D1 sau khi B đăng nhập. |

### 3.1. A đăng nhập cùng lúc trên D1 và D2

~~~text
                    Backend
                      │
               Tài khoản acct-A
                    /     \
                   /       \
             Session SA1  Session SA2
                 │             │
          Điện thoại D1   Máy tính bảng D2
                 │             │
          Room cache A    Room cache A
~~~

Nếu D1 đăng xuất và chỉ **SA1** bị thu hồi, **SA2** vẫn có thể hợp lệ theo chính sách. Dữ liệu và quyền của A trên server không biến mất chỉ vì ứng dụng D1 chuyển về màn hình đăng nhập.

### 3.2. D1 được mở bằng vân tay nhưng SA1 hết hạn

~~~text
D1: BiometricPrompt thành công
    └── Mở khóa giao diện hoặc khóa dữ liệu local: có thể

Backend: SA1 đã hết hạn/thu hồi
    └── GET /v1/notes của A: cần phiên hợp lệ khác
~~~

Đây **không phải mâu thuẫn**: việc Android vừa chấp nhận sinh trắc học không làm server đổi quyết định về SA1. App có thể cho xem nội dung đã cache khi chính sách offline cho phép, nhưng không được tuyên bố có quyền remote mới chỉ nhờ vân tay.

### 3.3. D1 đổi sang B nhưng còn WorkManager của A

~~~text
09:00  A đăng nhập trên D1: session SA1.
09:05  A sửa ghi chú offline: Room giữ outbox thuộc acct-A.
09:10  A đăng xuất, B đăng nhập: session SB1.
09:20  WorkManager cũ của A được hệ thống đánh thức.
~~~

**Sai nghiêm trọng:** Worker lấy token “đang đăng nhập” của B rồi gửi outbox A. Điều này có thể gây lỗi quyền, trộn dữ liệu hoặc lộ nội dung ghi chú.

**Đúng:** mỗi operation có `accountId` thuộc A; Worker xác minh đúng phiên/credential cho A. Nếu A đã đăng xuất và chính sách không cho phép đồng bộ nền thay mặt A, Worker **không gửi**, giữ/xử lý dữ liệu pending theo chính sách đã công bố. Không dùng session SB1 làm bằng chứng cho A.

### 3.4. Bảng quyết định của tình huống

| Tình huống | Account đang xem | Phiên server | Local unlock | Kết luận đúng |
| --- | --- | --- | --- | --- |
| A trên D1 đã đăng nhập, app đang mở | A | SA1 hợp lệ | Có thể chưa cần hỏi lại | Có thể gọi API trong phạm vi quyền A. |
| A khóa UI bằng vân tay | A | SA1 có thể vẫn hợp lệ | Đang khóa | Không hiển thị dữ liệu nhạy cảm tới khi vượt qua local gate; backend không tự logout. |
| A mở khóa UI sau khi SA1 bị revoke | A | SA1 không hợp lệ | Thành công | Không gọi API dưới SA1; cần xác thực lại server. |
| A đăng xuất D1 | Không có/A local tùy chính sách | SA1 bị revoke hoặc logout theo server | Không liên quan | Không có quyền remote từ SA1; SA2 trên D2 chưa chắc bị ảnh hưởng. |
| B đăng nhập D1 | B | SB1 hợp lệ | Có thể thành công | Chỉ dữ liệu và công việc được phép của B. |

**Quan trọng:** Bảng này mô tả một chính sách logout theo từng session. “Đăng xuất mọi thiết bị” là hành động khác, có thể yêu cầu server thu hồi tất cả session của cùng account hoặc session family tùy thiết kế.

## 4. Đặt tên đúng các định danh và bằng chứng xác thực

Một ứng dụng Android có thể có nhiều mã trông giống nhau nhưng mục đích khác hẳn.

| Thuật ngữ | Ví dụ minh họa | Ai cấp hoặc sở hữu? | Dùng để làm gì? |
| --- | --- | --- | --- |
| **accountId** | `acct-A` | Backend/domain. | Liên kết ghi chú, cài đặt, quyền của một tài khoản. |
| **sessionId** | `SA1` | Backend/identity service. | Định danh một phiên đăng nhập cụ thể khi có mô hình session. |
| **access token** | Chuỗi token không hiển thị ở đây. | Authorization server/backend. | Client trình bằng chứng truy cập API trong phạm vi hiệu lực. |
| **refresh token** | Chuỗi bí mật có vòng đời dài hơn. | Authorization server/backend. | Xin access token mới theo chính sách và rotation. |
| **session cookie** | Cookie ngẫu nhiên có thuộc tính bảo vệ. | Backend. | Trỏ tới session hoặc chứa bằng chứng phiên theo contract. |
| **passkey credential ID** | Định danh credential đã đăng ký. | Hệ thống xác thực và relying party. | Tìm public key/credential tương ứng để xác minh challenge. |
| **private key của passkey** | Không xuất ra ứng dụng dưới dạng mật khẩu. | Authenticator/credential provider quản lý. | Ký thử thách theo giao thức xác thực. |
| **Android Keystore key alias** | `notes_vault_key` | Ứng dụng/Android Keystore. | Tham chiếu khóa bảo vệ dữ liệu tại thiết bị. |
| **biometric success** | Callback thành công lúc người dùng mở khóa. | Android BiometricPrompt. | Thể hiện bước xác thực cục bộ vừa hoàn tất. |
| **FCM registration token** | Token push. | Hệ thống thông báo đẩy. | Định tuyến thông báo; **không phải** bằng chứng đăng nhập tài khoản. |
| **installation ID** | ID app install do app cấp. | Ứng dụng. | Phân biệt một bản cài để telemetry hoặc đồng bộ. |

**Không bao giờ dùng accountId hay installation ID như một mật khẩu.** Biết `acct-A` hoặc tên thiết bị không đủ để vượt qua kiểm tra quyền của server.

### 4.1. Access token khác sessionId

Trong hệ thống token-based, access token có thể được truyền:

~~~http
GET /v1/me HTTP/1.1
Authorization: Bearer <access-token>
~~~

Server kiểm tra token (chữ ký/issuer/audience/expiry/scopes hoặc tra cứu token opaque) và quyền cần thiết cho endpoint. `sessionId` có thể là một claim trong token hoặc là một bản ghi liên quan, **không bắt buộc là giá trị đặt trong Authorization header**.

**Đừng tự đặt sessionId vào Bearer header** nếu contract API yêu cầu access token. Và đừng coi token hợp lệ về mặt chữ ký là đủ trong mọi trường hợp: còn phải xét audience, issuer, thời hạn, quyền, trạng thái thu hồi nếu hệ thống yêu cầu.

### 4.2. Refresh token khác access token

Một cấu hình thường gặp:

~~~text
Login thành công
    │
    ├── access token: dùng ngắn hạn để gọi API
    └── refresh token: bí mật nhạy cảm dùng xin access token mới

API trả 401 vì access token hết hạn
    │
    ▼
Client dùng refresh token đúng phiên để xin token mới
    │
    ├── Refresh hợp lệ → tiếp tục request phù hợp
    └── Refresh không hợp lệ/đã thu hồi → cần đăng nhập lại
~~~

**Thời hạn cụ thể** do hệ thống xác thực quyết định; không có một số phút/giờ chung bắt buộc. Refresh token cần lưu an toàn, có cơ chế rotation/replay detection theo chính sách và không được gửi tới các endpoint nghiệp vụ như một access token thông thường.

### 4.3. Cookie session khác local preference

Một cookie phiên có thể được backend cấp với `Secure`, `HttpOnly`, `SameSite` và chính sách domain/path phù hợp. Trong WebView/browser, cookie sẽ có các quy tắc riêng về gửi lại và nguy cơ CSRF. Android native app dùng Retrofit Bearer token thường có cách lưu/gửi khác.

**Preferences DataStore chỉ là kho key-value cục bộ**: một trường `logged_in = true` không tạo hoặc kéo dài server session. Một flag như vậy có thể giúp hiển thị trạng thái trước khi xác minh, nhưng không được coi là bằng chứng server đã xác thực.

## 5. Luồng đăng nhập: xác minh với máy chủ trước khi coi đã có phiên

Ta mô tả một luồng chung không phụ thuộc nhà cung cấp đăng nhập cụ thể:

~~~text
Người dùng chọn "Đăng nhập"
           │
           ▼
Chọn phương thức đăng nhập
    ├── Mật khẩu và MFA theo chính sách
    ├── Federated sign-in (Google/OIDC...)
    └── Passkey qua Credential Manager
           │
           ▼
Lấy bằng chứng đăng nhập theo giao thức phù hợp
           │
           ▼
Backend xác minh bằng chứng + ràng buộc account
           │
           ├── Từ chối → không tạo phiên
           │
           └── Chấp nhận
                  │
                  ▼
           Server tạo/chấp nhận ngữ cảnh phiên
                  │
                  ▼
           App lưu credential/token an toàn theo thiết kế
                  │
                  ▼
           GET /v1/me hoặc lấy profile từ phản hồi đã xác minh
                  │
                  ▼
           ViewModel phát SignedIn(account summary)
                  │
                  ▼
           Compose hiển thị dữ liệu của account đúng quyền
~~~

**Điểm chuyển trạng thái:** Chỉ sau khi backend đã chấp nhận bằng chứng và ứng dụng có ngữ cảnh phiên hợp lệ thì UI mới nên hiển thị **“Đã đăng nhập”**. Việc người dùng điền email, chọn passkey hoặc vượt qua BiometricPrompt **chưa đủ** nếu bước xác minh server còn thất bại.

### 5.1. Đăng nhập bằng mật khẩu

Ứng dụng đưa bằng chứng đăng nhập tới backend qua kết nối bảo vệ bằng HTTPS, không tự so sánh mật khẩu với một giá trị được hardcode trong APK và coi đó là đăng nhập server. Server áp dụng kiểm tra danh tính, MFA, giới hạn đăng nhập, cơ chế chống brute force và chính sách phiên phù hợp.

Nếu lưu mật khẩu thô trong Room hoặc DataStore, một sự cố dữ liệu cục bộ có thể làm lộ bí mật có thể sử dụng lại ở dịch vụ khác. **Không lưu mật khẩu thô** chỉ để tự đăng nhập lại sau mỗi lần app mở.

### 5.2. Passkey qua Credential Manager

**Credential Manager** giúp Android tích hợp các lựa chọn đăng nhập như passkey và những loại credential được hỗ trợ. Trong một luồng passkey phổ biến:

1. Backend tạo một **challenge** mới, gắn với phiên đăng nhập và relying party phù hợp.
2. App gọi API Credential Manager với yêu cầu do hệ thống xác thực/backend cung cấp.
3. Credential provider/authenticator thực hiện bước xác thực người dùng thích hợp và tạo một **assertion** được ký.
4. App chuyển response về backend; backend kiểm tra chữ ký, challenge, origin/RP ID, credential, counter/chính sách nếu áp dụng.
5. **Backend** mới cấp hoặc xác nhận server session.

**Điểm dễ nhầm:** Người dùng có thể dùng vân tay/PIN để **cho phép sử dụng private key của passkey**. Đó là một phần trong **giao thức đăng nhập với server** khi có assertion hợp lệ được backend xác minh. Không nên suy ra từ một callback **BiometricPrompt** tùy ý rằng server vừa được đăng nhập bằng passkey.

### 5.3. Federated identity khác session ứng dụng

Khi đăng nhập bằng nhà cung cấp danh tính, một ID token hoặc authorization code được trao đổi theo giao thức (ví dụ OpenID Connect/OAuth) với backend. Backend phải kiểm tra issuer, audience, nonce/state hoặc code verifier theo giao thức phù hợp. Sau đó ứng dụng có thể nhận **phiên riêng của sản phẩm** để gọi API.

Tài khoản Google có trên điện thoại **không tự động có nghĩa** người dùng đã có phiên hợp lệ với backend sổ tay của bạn. Người dùng phải cấp quyền/chọn tài khoản theo luồng đăng nhập được thiết kế.

## 6. Xác thực cục bộ bằng BiometricPrompt: một lớp bảo vệ bổ sung

Giả sử ứng dụng đang có ghi chú A trong Room. Khi app quay lại foreground, sản phẩm muốn yêu cầu người dùng xác thực bằng sinh trắc học trước khi hiện nội dung. Đó là một **local gate**:

~~~text
App quay lại foreground
        │
        ▼
Đang khóa màn hình ghi chú local
        │
        ▼
Android BiometricPrompt
        │
        ├── Thất bại/hủy → tiếp tục che nội dung
        │
        └── Thành công → được mở nội dung local
                              │
                              └── Không tự tạo session server
~~~

Để bảo vệ khóa giải mã thật sự, cần kết hợp **Android Keystore** với chính sách yêu cầu xác thực phù hợp, thay vì chỉ đặt một boolean `unlocked = true`. Boolean UI giúp che màn hình nhưng không phải cơ chế mã hóa nội dung.

### 6.1. Ví dụ BiometricPrompt trong FragmentActivity

Ví dụ tối giản dùng **AndroidX Biometric**, với giả định thiết bị hỗ trợ phương thức đã yêu cầu. Trong mã production, kiểm tra hỗ trợ bằng `BiometricManager.canAuthenticate` và có đường đi fallback phù hợp thiết bị/API.

~~~kotlin
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity

fun requestLocalUnlock(
    activity: FragmentActivity,
    onUnlocked: () -> Unit,
    onFailure: (String) -> Unit
) {
    val allowed = BiometricManager.Authenticators.BIOMETRIC_STRONG
    val manager = BiometricManager.from(activity)
    if (manager.canAuthenticate(allowed) !=
        BiometricManager.BIOMETRIC_SUCCESS
    ) {
        onFailure("Không có sinh trắc học mạnh sẵn sàng.")
        return
    }

    val prompt = BiometricPrompt(
        activity,
        ContextCompat.getMainExecutor(activity),
        object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(
                result: BiometricPrompt.AuthenticationResult
            ) {
                super.onAuthenticationSucceeded(result)
                // Chỉ mở khóa UI cục bộ.
                // Không tuyên bố backend đã xác minh session.
                onUnlocked()
            }

            override fun onAuthenticationError(
                errorCode: Int,
                errString: CharSequence
            ) {
                super.onAuthenticationError(errorCode, errString)
                onFailure("Đã hủy hoặc không thể xác thực.")
            }
        }
    )

    val info = BiometricPrompt.PromptInfo.Builder()
        .setTitle("Mở khóa ghi chú trên thiết bị")
        .setSubtitle("Xác thực để xem nội dung cục bộ")
        .setAllowedAuthenticators(allowed)
        .setNegativeButtonText("Hủy")
        .build()

    prompt.authenticate(info)
}
~~~

**Giới hạn mẫu:** Callback này chỉ cho thấy prompt đã chấp nhận yếu tố cục bộ. Nó không tạo token server, không chứng minh tài khoản backend và không tự giải mã dữ liệu bằng khóa phần cứng. Nếu muốn dùng **device credential** (PIN/pattern/password) thay thế hoặc dùng **CryptoObject** để ràng buộc thao tác giải mã, cần thiết kế PromptInfo/Keystore tương thích theo API level; không thêm `setNegativeButtonText` tùy tiện khi cấu hình những lựa chọn authenticator không cho phép nút phủ định.

### 6.2. Vì sao không dùng BiometricPrompt thay màn hình đăng nhập?

~~~text
BiometricPrompt success
    ↓
Android: bước xác thực local hoàn tất

KHÔNG tự suy ra:
    ✓ user-A đã nhập đúng mật khẩu backend
    ✓ server đang có session SA1 hợp lệ
    ✓ access token còn quyền GET /v1/notes
    ✓ server đã xác minh passkey assertion
~~~

Nếu sản phẩm hỗ trợ **đăng nhập lại** bằng passkey, hãy chạy đúng **Credential Manager + challenge từ backend + server verification**. Nếu chỉ mở lại vùng dữ liệu cache đã khóa, BiometricPrompt/Keystore có thể phù hợp hơn. Hai flow có thể đều hiển thị vân tay nhưng **bằng chứng và bên xác minh khác nhau**.

## 7. Vòng đời phiên máy chủ và token

Một phiên không phải một cờ “đã đăng nhập” sống mãi. Ngay cả khi màn hình app không bị đóng, backend có thể thu hồi phiên hoặc access token có thể hết hạn.

~~~text
CHƯA ĐĂNG NHẬP
       │
       ├── Backend chấp nhận login
       ▼
ĐÃ XÁC THỰC / phiên còn hiệu lực
       │
       ├── Access token hết hạn
       │       ├── Refresh hợp lệ → tiếp tục với token mới
       │       └── Refresh thất bại/thu hồi → cần login lại
       │
       ├── Logout phiên hiện tại
       │       └── Backend revoke theo contract + clear local credential
       │
       ├── Logout mọi phiên / khóa account
       │       └── Server từ chối các phiên bị ảnh hưởng
       │
       └── Mất mạng
               └── Trạng thái remote không thể khẳng định
                   chỉ dựa trên cờ local
~~~

### 7.1. Trạng thái phiên: đã xác nhận và chưa thể xác minh

Khi điện thoại offline, nếu app có một credential đã lưu và dữ liệu Room của `acct-A`, app có thể cung cấp **trải nghiệm ngoại tuyến** theo chính sách. Nhưng nó **không thể hỏi server** liệu session có bị revoke từ một thiết bị khác hay không.

Nên phân biệt rõ:

| Trạng thái | Ý nghĩa chính xác |
| --- | --- |
| **SignedOut** | App không có phiên đang được sử dụng hoặc người dùng đã đăng xuất theo chính sách. |
| **Restoring** | Đang đọc credential an toàn và thử xác minh/refresh; chưa nên khẳng định đã đăng nhập. |
| **Authenticated** | Có phiên/access token được backend chấp nhận trong điều kiện xác minh hiện tại. |
| **OfflineUnverified** | Có dữ liệu/phiên từng được xác minh nhưng trạng thái server hiện tại chưa được kiểm tra vì mất mạng. |
| **ReauthenticationRequired** | Backend từ chối credential hoặc phiên không còn có thể khôi phục; cần đăng nhập lại. |
| **LocallyLocked** | UI đang che nội dung/chờ xác thực cục bộ, độc lập với trạng thái server. |

**LocallyLocked có thể cùng tồn tại với Authenticated hoặc OfflineUnverified**. Vì vậy một biến enum đơn độc đôi khi chưa biểu diễn hết trạng thái; có thể giữ hai trục **remote session** và **local gate** tách biệt.

### 7.2. Access token hết hạn: không tự giả định account đã bị xóa

Một response **401 Unauthorized** có thể có nghĩa token hết hạn, token không đúng audience hoặc bị thu hồi, chứ không nhất thiết tài khoản không còn tồn tại.

Luồng xử lý thường hợp lý:

1. Nhận 401 từ endpoint yêu cầu access token.
2. Nếu contract cho phép, thử refresh **một cách điều phối**, không cho mọi request đồng thời tự refresh.
3. Nếu refresh thành công, lưu credential mới phù hợp và retry request gốc **có giới hạn**, đúng account.
4. Nếu refresh bị từ chối vì credential không hợp lệ, chuyển sang cần đăng nhập lại.
5. Với 403, kiểm tra quyền/role; **không** mặc định refresh token sẽ giải quyết một lệnh thiếu quyền.

**Tránh vòng lặp:** Nếu endpoint refresh cũng trả 401, không được tự động gọi refresh thêm lần nữa vô hạn.

### 7.3. Vì sao refresh token rotation cần lưu nguyên tử

Giả sử backend dùng refresh token rotation:

~~~text
Phiên SA1 có refresh token F1
Client gửi F1 tới server
Server trả access token T2 và refresh token F2
Server vô hiệu hóa hoặc đánh dấu F1 đã sử dụng
Client phải cập nhật kho credential: F1 → F2
~~~

Nếu app chỉ lưu `T2` mà không cập nhật `F2` an toàn, sau lần mở tiếp theo nó có thể vẫn dùng `F1` và bị từ chối. Một số hệ thống còn phát hiện dùng lại F1 là dấu hiệu token bị đánh cắp và thu hồi cả token family.

**Không lưu access/refresh token bằng SharedPreferences hoặc Preferences DataStore ở dạng rõ chỉ vì API đơn giản.** Chọn một cơ chế lưu bí mật được bảo vệ phù hợp mô hình đe dọa, thường dựa trên khóa Android Keystore và phần lưu dữ liệu được mã hóa, với chiến lược backup/restore rõ ràng. Android Keystore quản lý khóa, **không tự biến mọi file ứng dụng thành dữ liệu mã hóa**.

### 7.4. Nhiều request cùng refresh: phối hợp, không tạo bão

~~~text
GET notes → 401 ──┐
GET profile → 401 ┤
GET folders → 401┘
                  │
                  ▼
         Session/token coordinator
                  │
                  ▼
        Một refresh F1 → F2/T2
                  │
                  ▼
         Những request phù hợp retry với T2
~~~

Nếu 3 request đều dùng F1 để refresh, server rotation có thể từ chối các request sau. Để tránh, dùng **Mutex/single-flight** hoặc một coordinator có scope thích hợp cho phiên; phải đọc lại **token version** trong vùng khóa để biết một request khác đã refresh xong.

### 7.5. Chống response cũ sau khi người dùng đổi tài khoản

Một race nguy hiểm:

~~~text
09:00  API request của A bắt đầu.
09:01  Người dùng logout A, login B.
09:02  API response của A tới sau.
09:03  App ghi response A vào màn hình/cache của B. ← SAI
~~~

**Chỉ đóng UI hoặc gọi cancel không đủ** vì server có thể đã xử lý request. Khi áp dụng response, repository/VM phải xác minh **account/phiên dữ liệu** mà response thuộc về; có thể dùng một **generation/epoch** tăng mỗi lần chuyển tài khoản để loại kết quả quá cũ. Đồng thời, các query Room và cache cần gắn accountId.

## 8. Lưu credential trên Android: phân biệt tính bền vững và tính bí mật

Tài khoản và token không nên có cùng cách lưu với dữ liệu UI.

### 8.1. Loại dữ liệu nào thuộc nơi nào?

| Dữ liệu | Nơi lưu thường phù hợp | Chú ý |
| --- | --- | --- |
| Account ID được chọn, theme, lựa chọn không nhạy cảm | **DataStore** | Là thông tin cấu hình, không phải bằng chứng xác thực. |
| Ghi chú offline, outbox pending theo account | **Room** | Có giao dịch, migration, phân tách account và chính sách bảo vệ dữ liệu. |
| Access/refresh token | **Kho credential an toàn**, khóa được bảo vệ qua Keystore theo thiết kế | Không log, không expose trong UI state; cân nhắc backup/restore và sự cố thiết bị bị xâm nhập. |
| Private key passkey | **Credential provider/authenticator** | Không sao chép khóa thành string trong Room. |
| Khóa mã hóa ứng dụng | **Android Keystore** khi phù hợp | Key alias khác token; cần lifecycle/rotation/biometric policy. |
| Boolean che UI local | ViewModel/UI state với policy rõ | Không chứng minh data-at-rest được mã hóa. |
| Session thật của người dùng | **Server** hoặc token được server chấp nhận | Không thể dựng từ `isLoggedIn=true` trên điện thoại. |

### 8.2. Sao lưu ứng dụng có thể khôi phục file nhưng không khôi phục khóa

Một bản backup có thể chứa thông tin lựa chọn account hoặc ciphertext; khóa Android Keystore có thể **không** được chuyển sang thiết bị mới. Vì vậy, một token được mã hóa bằng khóa chỉ có trên thiết bị cũ có thể không giải mã được sau restore.

**Thiết kế đúng:** Cho phép ứng dụng phát hiện không giải mã được credential, xóa bản mã không còn sử dụng được và yêu cầu đăng nhập lại; không xóa bừa dữ liệu Room có thể chứa ghi chú ngoại tuyến chưa đồng bộ. Cân nhắc rõ file nào bị loại khỏi backup tùy chính sách sản phẩm và dữ liệu nhạy cảm.

### 8.3. Khóa UI bằng sinh trắc học không thay thế phân quyền

Một màn hình ghi chú được che bằng BiometricPrompt có thể giảm nguy cơ người cầm thiết bị đã mở khóa nhìn nội dung. Nhưng:

- BiometricPrompt không biết server role/membership của A trong workspace.
- Nếu app lưu ghi chú dạng rõ trong Room, việc che composable không làm database tự mã hóa.
- Nếu dùng thiết bị chia sẻ, người được Android cho phép mở khóa thiết bị có thể **không** phải chủ tài khoản ứng dụng theo chính sách sản phẩm.
- Khi Android hủy enrollment hoặc thay đổi cấu hình bảo mật, khóa Keystore yêu cầu xác thực có thể bị vô hiệu tùy cấu hình; ứng dụng cần đường phục hồi.

Không được dùng một biến **`biometricPassed = true`** để bỏ qua check quyền trên API server.

## 9. Đăng xuất: có ít nhất ba phạm vi khác nhau

Câu “đăng xuất” cần có nghĩa rõ trong sản phẩm. Ba hành động thường khác nhau:

| Hành động | Điều bị ảnh hưởng | Điều không được tự suy ra |
| --- | --- | --- |
| **Khóa ứng dụng local** | Che UI, yêu cầu local auth để xem tiếp. | Không nhất thiết revoke server session. |
| **Đăng xuất phiên hiện tại** | Hủy sử dụng credential local, gửi revoke cho phiên SA1 theo contract nếu có thể. | Không có nghĩa xóa account hoặc thu hồi SA2 trên thiết bị khác. |
| **Đăng xuất mọi thiết bị** | Backend revoke các session/refresh token thuộc phạm vi đã chọn. | Không nhất thiết xóa tất cả ghi chú đã đồng bộ trên backend. |

### 9.1. Logout online

~~~text
Người dùng nhấn Đăng xuất
       │
       ▼
App ngăn request mới trong phạm vi SA1
       │
       ▼
Gửi yêu cầu revoke/logout tới backend (nếu API có)
       │
       ▼
Clear credential và state nhạy cảm cục bộ
       │
       ▼
Ngăn WorkManager của A dùng token phiên mới B
       │
       ▼
Đi tới màn hình SignedOut
~~~

Tùy chính sách, app có thể clear credential **ngay lập tức** để chặn dùng phiên từ client, đồng thời cố gửi yêu cầu revoke. Nếu mạng lỗi, **việc xóa token local không chứng minh server session đã được revoke**; cần thể hiện rõ hạn chế này cho những tính năng “đăng xuất mọi thiết bị” hoặc ứng dụng có yêu cầu bảo mật cao.

### 9.2. Logout offline

Khi offline, app không thể chắc chắn gửi được yêu cầu revoke. Bạn cần một chính sách có thể giải thích:

- **Local signed-out:** xóa credential local, khóa/ẩn dữ liệu liên quan và ngăn tác vụ gửi dữ liệu bằng phiên cũ.
- **Server revocation pending:** nếu có một ý định revoke cần đảm bảo cuối cùng được gửi, phải có cơ chế bền vững và được bảo vệ **không phụ thuộc vào credential đã bị xóa** theo cách khiến việc revoke trở nên bất khả thi.
- **Quản lý phiên từ thiết bị khác:** nếu sản phẩm hỗ trợ, người dùng có thể revoke phiên SA1 từ thiết bị khác hoặc trang quản lý tài khoản.

**Không hứa “đã đăng xuất khỏi server trên mọi thiết bị” khi chỉ xóa token khỏi máy đang offline.**

### 9.3. Chuyển tài khoản là thay đổi phạm vi dữ liệu

Khi chuyển A → B:

1. Xác nhận người dùng thực sự muốn đổi account.
2. Dừng hiển thị note A và ngăn các request cũ của A cập nhật màn hình B.
3. Cập nhật trạng thái phiên và account scope theo một transaction/coordinator được thiết kế.
4. Dùng **Room query có WHERE accountId = B** hoặc DB tách riêng nếu phù hợp; không tái sử dụng `notes` cache A như dữ liệu B.
5. Worker đang có outbox A phải được xử lý theo chính sách A, không dùng token B.
6. Khi B đăng nhập thành công qua backend, hiển thị dữ liệu B; nếu chưa xác thực được, giữ trạng thái đang kiểm tra.

**Không dùng “account đang chọn” trong Preferences DataStore làm bằng chứng rằng server cho phép truy cập account đó.** Nó chỉ có ý nghĩa điều hướng hoặc lựa chọn UI tới khi backend xác thực quyền.

## 10. Mô hình trạng thái cho ViewModel và Jetpack Compose

Trong UI, thay vì một boolean `isLoggedIn`, nên biểu diễn **phiên remote** và **cửa khóa local** trên hai trục.

~~~text
Session API + Secret Store
           │
           ▼
      AuthRepository
           │
           ├── RemoteSessionState
           │      - Checking
           │      - SignedOut
           │      - Authenticated
           │      - OfflineUnverified
           │      - ReauthenticationRequired
           │
           └── LocalGateState
                  - Locked
                  - Unlocked
           │
           ▼
SessionViewModel StateFlow
           │
           ▼
Compose collectAsStateWithLifecycle()
           │
           ├── Màn hình đăng nhập
           ├── Màn hình chờ xác minh
           ├── Màn hình mở khóa local
           └── Danh sách ghi chú đúng account
~~~

### 10.1. Kiểu dữ liệu cho trạng thái UI: tuyệt đối không chứa token

~~~kotlin
package com.example.sessiondemo

data class AccountSummary(
    val accountId: String,
    val displayName: String
)

data class SessionSummary(
    val sessionLabel: String,
    val lastValidatedAtMillis: Long
)

sealed interface RemoteSessionState {
    data object Checking : RemoteSessionState
    data object SignedOut : RemoteSessionState
    data class Authenticated(
        val account: AccountSummary,
        val session: SessionSummary
    ) : RemoteSessionState
    data class OfflineUnverified(
        val account: AccountSummary,
        val lastValidatedAtMillis: Long
    ) : RemoteSessionState
    data object ReauthenticationRequired : RemoteSessionState
}

enum class LocalGateState {
    LOCKED,
    UNLOCKED
}

data class SessionScreenState(
    val remote: RemoteSessionState =
        RemoteSessionState.Checking,
    val localGate: LocalGateState = LocalGateState.LOCKED,
    val busy: Boolean = false,
    val message: String = ""
)
~~~

**Không đặt `accessToken`, `refreshToken`, mật khẩu, passkey assertion hoặc secret Keystore vào SessionScreenState**. StateFlow có thể bị log, hiển thị qua debugger, snapshot/test hoặc ghi vào crash report. Compose chỉ cần summary đã được cho phép xem.

**SessionSummary.sessionLabel** là một chuỗi trình bày an toàn do ứng dụng quyết định, không nhất thiết là session token hay ID nhạy cảm. Nếu backend sử dụng một session ID bí mật như bearer credential, **không đưa raw value lên UI**.

### 10.2. Interface repository định nghĩa ranh giới server

~~~kotlin
package com.example.sessiondemo

data class SignOutOutcome(
    val localCredentialsCleared: Boolean,
    val serverRevocationConfirmed: Boolean
)

interface SessionActions {
    /**
     * Đọc credential an toàn, xác minh/refresh với server.
     * Khi offline chỉ được trả OfflineUnverified nếu policy cho phép.
     * Không trả Authenticated chỉ nhờ một flag trong DataStore.
     */
    suspend fun restoreOrVerify(): RemoteSessionState

    /**
     * Tắt việc dùng credential ở client và cố revoke server.
     * Phải phân biệt clear local với revoke remote.
     */
    suspend fun signOutCurrent(): SignOutOutcome
}
~~~

**SessionActions là contract để inject**, không tự hiện thực login server. Trong dự án thật cần có backend xác minh credential, kho token an toàn, policy offline và coordinator chuyển account. Không dùng một implementation giả luôn trả `Authenticated` để chứng minh đăng nhập production.

### 10.3. ViewModel không tự tạo phiên từ BiometricPrompt

~~~kotlin
package com.example.sessiondemo

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class SessionViewModel(
    private val actions: SessionActions
) : ViewModel() {

    private val _state = MutableStateFlow(SessionScreenState())
    val state: StateFlow<SessionScreenState> =
        _state.asStateFlow()

    // Generation loại kết quả restore cũ khi người dùng chủ động đổi phiên.
    private var generation = 0L

    init {
        refreshSession()
    }

    fun refreshSession() {
        val requestGeneration = ++generation
        _state.update {
            it.copy(
                remote = RemoteSessionState.Checking,
                busy = true,
                message = "Đang kiểm tra phiên với máy chủ..."
            )
        }
        viewModelScope.launch {
            try {
                val result = actions.restoreOrVerify()
                if (requestGeneration == generation) {
                    _state.update {
                        it.copy(
                            remote = result,
                            busy = false,
                            message = when (result) {
                                is RemoteSessionState.Authenticated ->
                                    "Máy chủ đã xác nhận phiên."
                                is RemoteSessionState.OfflineUnverified ->
                                    "Đang offline: chưa xác minh phiên hiện tại."
                                RemoteSessionState.SignedOut ->
                                    "Chưa đăng nhập."
                                RemoteSessionState.ReauthenticationRequired ->
                                    "Cần đăng nhập lại."
                                RemoteSessionState.Checking ->
                                    "Đang kiểm tra..."
                            }
                        )
                    }
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                if (requestGeneration == generation) {
                    _state.update {
                        it.copy(
                            remote = RemoteSessionState.ReauthenticationRequired,
                            busy = false,
                            message = "Không xác minh được phiên. " +
                                "Cần xử lý lỗi mạng và phiên riêng biệt."
                        )
                    }
                }
            }
        }
    }

    fun onLocalAuthenticationSucceeded() {
        // Hàm này chỉ đổi local gate.
        // KHÔNG tự gán remote = Authenticated.
        _state.update {
            it.copy(
                localGate = LocalGateState.UNLOCKED,
                message = "Đã mở khóa nội dung cục bộ."
            )
        }
    }

    fun lockLocally() {
        _state.update {
            it.copy(localGate = LocalGateState.LOCKED)
        }
    }

    fun signOutCurrent() {
        val requestGeneration = ++generation
        _state.update {
            it.copy(
                busy = true,
                localGate = LocalGateState.LOCKED,
                message = "Đang kết thúc phiên cục bộ..."
            )
        }
        viewModelScope.launch {
            try {
                val result = actions.signOutCurrent()
                if (requestGeneration == generation) {
                    _state.update {
                        it.copy(
                            remote = if (result.localCredentialsCleared) {
                                RemoteSessionState.SignedOut
                            } else {
                                RemoteSessionState.ReauthenticationRequired
                            },
                            busy = false,
                            message = if (
                                result.localCredentialsCleared &&
                                result.serverRevocationConfirmed
                            ) {
                                "Đã đăng xuất local và server xác nhận revoke."
                            } else if (result.localCredentialsCleared) {
                                "Đã đăng xuất trên thiết bị; " +
                                    "chưa xác nhận revoke ở server."
                            } else {
                                "Chưa thể hoàn tất xóa credential local."
                            }
                        )
                    }
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                if (requestGeneration == generation) {
                    _state.update {
                        it.copy(
                            busy = false,
                            message = "Đăng xuất chưa hoàn tất; " +
                                "cần xử lý credential an toàn."
                        )
                    }
                }
            }
        }
    }
}
~~~

**Giới hạn về lỗi mạng trong demo:** Nhánh catch chung của ViewModel đang báo cần đăng nhập lại để giữ code đơn giản, nhưng trong sản phẩm thật **IOException khi offline không đồng nghĩa credential bị revoke**. Repository phải phân loại rõ lỗi mạng và trả `OfflineUnverified` (khi chính sách cho phép) hoặc một trạng thái `TemporarilyUnavailable` riêng. Chỉ chuyển `ReauthenticationRequired` khi có bằng chứng phù hợp từ backend hoặc chính sách xác thực.

**Lưu ý về hủy và generation:** `generation` ở đây minh họa cách chặn một response restore cũ ghi đè trạng thái mới trong cùng ViewModel. Đó không phải cơ chế bảo mật của repository. Khi logout/đổi tài khoản, các request network và các công việc Room/WorkManager vẫn phải kiểm tra **account và phiên sở hữu** trước khi áp dụng kết quả.

### 10.4. Compose hiển thị đúng ý nghĩa các trạng thái

~~~kotlin
package com.example.sessiondemo

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun SessionOverviewScreen(
    viewModel: SessionViewModel,
    onRequestLocalAuthentication: () -> Unit
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            "Phiên và tài khoản",
            style = MaterialTheme.typography.headlineSmall
        )

        when (val remote = state.remote) {
            RemoteSessionState.Checking ->
                Text("Đang xác minh trạng thái phiên...")

            RemoteSessionState.SignedOut ->
                Text("Chưa đăng nhập vào máy chủ.")

            RemoteSessionState.ReauthenticationRequired ->
                Text("Cần đăng nhập lại với máy chủ.")

            is RemoteSessionState.Authenticated -> {
                Text("Tài khoản: " + remote.account.displayName)
                Text("Phiên remote đã được xác minh.")
            }

            is RemoteSessionState.OfflineUnverified -> {
                Text("Tài khoản đã chọn: " + remote.account.displayName)
                Text("Đang offline: chưa xác minh được phiên máy chủ.")
            }
        }

        Text(
            if (state.localGate == LocalGateState.LOCKED) {
                "Nội dung cục bộ đang khóa."
            } else {
                "Nội dung cục bộ đã được mở khóa."
            }
        )

        if (state.localGate == LocalGateState.LOCKED) {
            Button(onClick = onRequestLocalAuthentication) {
                Text("Xác thực trên thiết bị")
            }
        } else {
            Button(onClick = viewModel::lockLocally) {
                Text("Khóa nội dung cục bộ")
            }
        }

        Button(
            onClick = viewModel::refreshSession,
            enabled = !state.busy
        ) {
            Text("Kiểm tra phiên máy chủ")
        }
        Button(
            onClick = viewModel::signOutCurrent,
            enabled = !state.busy
        ) {
            Text("Đăng xuất phiên hiện tại")
        }

        Text(state.message)
    }
}
~~~

**Đây là màn hình minh họa trạng thái**, không phải một trang đăng nhập hoàn chỉnh: `SessionActions` phải được implement bằng backend và secret store thật; callback `onRequestLocalAuthentication` do Activity/host kích hoạt BiometricPrompt, chỉ gọi `onLocalAuthenticationSucceeded()` **khi Android thực sự trả thành công**.

**Đừng tự gọi callback thành công từ một nút để “demo đăng nhập” rồi đưa vào production.** Mẫu tách hai trục cố ý để lập trình viên nhìn thấy một UI được mở khóa cục bộ vẫn có thể có phiên remote hết hạn.

### 10.5. Khi nào được hiển thị ghi chú Room?

Hãy định nghĩa rõ **policy** theo yêu cầu bảo mật sản phẩm:

~~~kotlin
fun mayDisplayCachedNotes(
    state: SessionScreenState,
    requestedAccountId: String,
    offlineAccessAllowed: Boolean
): Boolean {
    if (state.localGate != LocalGateState.UNLOCKED) return false

    return when (val remote = state.remote) {
        is RemoteSessionState.Authenticated ->
            remote.account.accountId == requestedAccountId

        is RemoteSessionState.OfflineUnverified ->
            offlineAccessAllowed &&
                remote.account.accountId == requestedAccountId

        else -> false
    }
}
~~~

**Đây là một quyết định cấp UI về quyền hiển thị cache**, không phải chính sách cho phép gọi server. Backend phải kiểm tra từng request. Nếu môi trường dùng chung thiết bị hoặc dữ liệu quá nhạy cảm, có thể không cho phép xem cache khi phiên remote chưa xác minh, ngay cả khi local gate đã mở.

**Kiểm tra accountId ở UI là cần nhưng chưa đủ**: Room DAO và repository phải có WHERE accountId đúng, dữ liệu lưu cục bộ phải được bảo vệ phù hợp, và các tác vụ nền không được dựa trên quyền hiển thị của màn hình để quyết định gửi API.

## 11. Tầng repository và làm mới token: chỉ dùng credential đúng phiên

Một Coordinator ở application/repository scope có thể chịu trách nhiệm:

- Lấy credential tương ứng với **account đã xác thực**, không dùng chuỗi tài khoản do UI tự gõ.
- Kiểm tra/cập nhật token theo **version** để tránh hai request làm mới cùng lúc.
- Kiểm tra account/session hiện hành trước và sau lời gọi I/O.
- Chuyển trạng thái sai quyền, không có mạng và hết hạn sang những loại lỗi riêng biệt.
- Không đưa bí mật vào Compose state, log, WorkManager inputData hoặc các ID dùng để hiển thị.

### 11.1. Interface secret store và API làm mới

Trong ví dụ sau, `SessionTokens` là kiểu dữ liệu **nội bộ tầng auth**. Không in toàn bộ object vào log, không expose bằng StateFlow công khai.

~~~kotlin
package com.example.sessiondemo

class SessionTokens(
    val accessToken: String,
    val refreshToken: String,
    val generation: Long
) {
    override fun toString(): String =
        "SessionTokens(REDACTED)"
}

interface SecureTokenStore {
    suspend fun load(accountId: String): SessionTokens?

    /**
     * Chỉ ghi token mới nếu bản cũ vẫn có cùng generation.
     * Return false nếu logout/switch/refresh khác đã đổi trạng thái.
     */
    suspend fun replaceIfGeneration(
        accountId: String,
        expectedGeneration: Long,
        next: SessionTokens
    ): Boolean
}

interface TokenRefreshApi {
    suspend fun refresh(
        accountId: String,
        refreshToken: String
    ): SessionTokens
}
~~~

**Điều không được quên:** `SecureTokenStore` phải được triển khai với bảo vệ bí mật thực sự, không phải một `MutableMap` lưu token thô và gọi đó là “bảo mật” trong production. Với đa process, thao tác compare-and-swap cần có tính nguyên tử theo nơi lưu được chọn.

### 11.2. Một coordinator chống refresh trùng

~~~kotlin
package com.example.sessiondemo

import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class RefreshCoordinator(
    private val accountId: String,
    private val store: SecureTokenStore,
    private val api: TokenRefreshApi
) {
    private val mutex = Mutex()

    suspend fun refreshAfter401(
        accessTokenUsedInFailedRequest: String
    ): String? = mutex.withLock {
        val current = store.load(accountId)
            ?: return@withLock null

        // Request khác đã refresh xong trong lúc caller chờ Mutex.
        if (current.accessToken != accessTokenUsedInFailedRequest) {
            return@withLock current.accessToken
        }

        // Chỉ refresh phiên/tài khoản cụ thể; không dùng token của B cho A.
        val rotated = api.refresh(
            accountId = accountId,
            refreshToken = current.refreshToken
        )

        val saved = store.replaceIfGeneration(
            accountId = accountId,
            expectedGeneration = current.generation,
            next = rotated
        )

        // Nếu logout xảy ra trong lúc API refresh, không tái sử dụng
        // token vừa nhận để phục hồi một phiên đã bị đóng local.
        if (saved) rotated.accessToken else null
    }
}
~~~

**Giả định:** ví dụ dùng một coordinator cho **một account/session scope**, API refresh theo contract và phản hồi có generation tăng phù hợp. Trong ứng dụng thực tế phải kiểm tra `rotated.generation`/session identity, hỗ trợ refresh token rotation, giới hạn retry, phân loại lỗi và bảo đảm mọi đường logout/switch cũng tham gia cơ chế phối hợp hoặc vô hiệu hóa phiên bản token. Mutex giữ qua I/O ở đây để đơn giản hóa single-flight; khi nhiều network call hoặc nhiều account, cần thiết kế scope, thời hạn và cancellation phù hợp.

**Quan trọng:** Access token được trả ở đây chỉ cho tầng HTTP nội bộ. **Không** đưa giá trị đó vào navigation argument, snackbar, logs hoặc Compose. Nếu backend trả lỗi 401/403 không thể phục hồi, gọi cơ chế xác thực lại theo contract thay vì tự thử refresh mãi.

### 11.3. Phân biệt lỗi mạng, lỗi quyền và lỗi danh tính

| Tín hiệu | Có thể kết luận | Không được tự kết luận |
| --- | --- | --- |
| Socket timeout / IOException | Lượt truy cập hiện tại chưa nhận được kết quả mạng hợp lệ. | Tài khoản đã bị xóa hoặc session chắc chắn bị revoke. |
| Access token 401 | Token hiện tại không được endpoint chấp nhận. | Mọi phiên của tài khoản bị thu hồi hoặc cần xóa ngay mọi ghi chú local. |
| Refresh token bị từ chối | Không thể tiếp tục phiên bằng cơ chế refresh đó. | Không còn dữ liệu server hoặc user phải đổi account. |
| 403 Forbidden | Request thiếu quyền theo chính sách endpoint. | Thử refresh lần nào cũng sẽ khôi phục quyền. |
| App local gate chưa mở | UI chưa được phép hiển thị vùng đã khóa theo policy local. | Server session không hợp lệ. |
| `/v1/me` trả accountId B | Backend xác nhận ngữ cảnh B cho request đó. | DataStore hoặc cache A mặc nhiên được dùng dưới B. |

## 12. Room và hàng đợi WorkManager phải gắn với account

**Ghi chú ngoại tuyến của A không được hiển thị trong phiên B** ngay cả khi hai tài khoản đều sử dụng cùng một file SQLite trên điện thoại.

### 12.1. Schema Room có khóa tài khoản

~~~kotlin
package com.example.sessiondemo

import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val syncStatus: String
)

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes WHERE accountId = :accountId " +
            "ORDER BY noteId ASC"
    )
    fun observeNotes(accountId: String): Flow<List<NoteEntity>>

    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :accountId AND noteId = :noteId LIMIT 1"
    )
    suspend fun findNote(
        accountId: String,
        noteId: String
    ): NoteEntity?
}
~~~

Khóa chính kết hợp `accountId + noteId` cho phép hai tài khoản có cùng một `noteId` từ namespace riêng mà không ghi đè dữ liệu của nhau. Query **bắt buộc WHERE accountId = :accountId** khi liệt kê/chọn note thuộc phiên cụ thể.

**Giới hạn:** Filter SQL không tự bảo vệ file database nếu thiết bị bị xâm nhập; cần bảo vệ dữ liệu-at-rest và khả năng backup theo yêu cầu sản phẩm. Với những ứng dụng có ranh giới bảo mật cao, có thể cân nhắc database tách biệt và khóa mã hóa theo tài khoản, nhưng không có một thiết kế chung cho mọi mô hình đe dọa.

### 12.2. Transactional outbox mang account scope

Trong ứng dụng offline-first:

~~~text
acct-A đang dùng D1
    └── Room transaction
         ├── notes(accountId=acct-A, noteId=N1)
         └── outbox(accountId=acct-A, operationId=OP-A, PENDING)
                │
                ▼
        WorkManager nhận accountId=acct-A
                │
                ▼
        Worker kiểm tra credential/session thuộc A
                │
                ├── A có phiên hợp lệ → gửi OP-A
                └── Đã logout A → không gửi bằng token B
~~~

**Đừng đặt access token trong WorkManager inputData**: dữ liệu work có thể được persist và không nên chứa bí mật. Đặt một **accountId hoặc ID công việc phi bí mật**; Worker sẽ truy xuất credential an toàn từ tầng auth tại thời điểm chạy, rồi kiểm tra phạm vi.

### 12.3. Pseudocode Worker kiểm tra tài khoản

~~~kotlin
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import android.content.Context

interface AccountSessionGate {
    suspend fun canSync(accountId: String): Boolean
}

class NotesSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val gate: AccountSessionGate,
    private val repository: NotesSyncRepository
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val workAccount = inputData.getString("accountId")
            ?: return Result.failure()

        if (!gate.canSync(workAccount)) {
            // Không có phiên hợp lệ cho account này.
            // Outbox vẫn tồn tại ở Room để reconcile sau login.
            return Result.failure()
        }

        return try {
            repository.syncPendingFor(workAccount)
            Result.success()
        } catch (error: java.io.IOException) {
            Result.retry()
        }
    }
}

interface NotesSyncRepository {
    suspend fun syncPendingFor(accountId: String)
}
~~~

**Đây là khung Worker cần dependency injection** (WorkerFactory/Hilt hoặc cơ chế tương đương); constructor có tham số bổ sung nên không được khởi tạo tự động bằng WorkerFactory mặc định. `syncPendingFor` cũng phải kiểm tra account/session **ngay trước request và khi áp dụng kết quả**, không chỉ tin kiểm tra ở đầu Worker.

**Vì sao `Result.failure()` khi không còn phiên?** Để tránh retry vô hạn trong trạng thái yêu cầu đăng nhập lại; hàng đợi Room **không được xóa**, và sau khi tài khoản có phiên hợp lệ, cơ chế reconcile sẽ enqueue work mới. Nếu policy yêu cầu tự retry khi offline chưa kiểm tra được phiên, cần phân biệt **mất mạng** với **credential bị thu hồi**, không mặc định cả hai là permanent failure.

### 12.4. Mỗi request HTTP phải được gắn với account đúng

Giả sử Worker đọc operation của `acct-A`, thì không được lấy `currentAccessToken()` từ một singleton chỉ chứa token “mới nhất”. Cách tốt hơn là một tầng quản lý session:

~~~text
authStore.findCredentialFor(accountId = acct-A)
                │
                ├── Không có → không gửi request
                └── Có và được phép theo policy
                        │
                        ▼
              HttpClient / AuthInterceptor gắn credential A
                        │
                        ▼
                 Backend xác thực tài khoản A
~~~

Khi người dùng chuyển sang B, worker cũ không tự đổi thành B chỉ vì giá trị `selectedAccountId` toàn cục thay đổi. Backend cũng phải ràng buộc `operationId`, `noteId` và quyền với tài khoản đã xác thực.

### 12.5. Khi logout phải làm gì với outbox chưa gửi?

Không có một chính sách đúng cho mọi sản phẩm:

| Lựa chọn sản phẩm | Lợi ích | Rủi ro / điều cần nói rõ |
| --- | --- | --- |
| **Giữ outbox mã hóa của A**, ngừng sync tới khi A login lại | Không mất thao tác offline. | Phải bảo vệ dữ liệu cục bộ và không để B xem/sửa dữ liệu A. |
| **Đồng bộ hết trước khi logout** nếu online và user đồng ý | Giảm lệnh tồn đọng. | Không được chặn người dùng vô hạn khi offline; tránh hứa server đã nhận nếu timeout. |
| **Cho xóa dữ liệu local chưa đồng bộ** sau cảnh báo rõ ràng | Thiết bị dùng chung sạch dữ liệu. | Có thể mất thay đổi **chưa bao giờ được gửi lên server**. |
| **Giữ credential của nhiều account để sync nền** | Có thể tiếp tục sync khi đổi giao diện. | Yêu cầu consent và quản lý credential đa tài khoản rõ ràng, tuyệt đối không trộn quyền. |

Với ứng dụng ghi chú cá nhân, một chính sách hợp lý có thể là **đóng phiên A, khóa hoặc cô lập dữ liệu A và giữ các lệnh chưa gửi theo lựa chọn của người dùng**, rồi chỉ đồng bộ khi A xác thực lại. Điều quan trọng là **người dùng biết điều gì đã lưu trên thiết bị và điều gì chưa lên server**.

## 13. Mô hình an toàn trước request hoàn tất sai phiên

Một hệ thống có thể đúng ở thời điểm **bắt đầu request** nhưng sai khi **áp dụng response**:

~~~text
Request A bắt đầu với SA1
       │
       ├── User switch A → B
       │
       └── Response từ A tới muộn
                   │
                   ▼
        Nếu UI/repository hiện đang ở B:
           phải bỏ kết quả A khỏi màn hình B
~~~

### 13.1. Generation/epoch là một cơ chế bổ trợ

~~~kotlin
data class AccountEpoch(
    val accountId: String,
    val generation: Long
)

fun isResponseStillForCurrentAccount(
    responseScope: AccountEpoch,
    currentScope: AccountEpoch
): Boolean =
    responseScope.accountId == currentScope.accountId &&
        responseScope.generation == currentScope.generation
~~~

Khi switch, coordinator tăng generation. Request lưu lại `AccountEpoch` ban đầu; khi response tới, chỉ cập nhật UI khi epoch vẫn phù hợp. **Điều này giúp tránh UI race nhưng không thay thế quyền server, transaction trong Room hay hủy công việc đã gửi.**

Đặc biệt, **server có thể đã xử lý một lệnh ghi của A ngay cả khi client đã cancel**; app cần idempotency và quy trình xác nhận/đối soát riêng cho thao tác ghi quan trọng, không chỉ bỏ response cũ.

## 14. Kiểm thử sự khác nhau giữa tài khoản, phiên và local unlock

Một ứng dụng có thể hiển thị đúng màn hình đăng nhập nhưng vẫn bị lỗi khi token hết hạn, user đổi tài khoản hoặc WorkManager thức dậy sau nhiều giờ. Cần kiểm thử **ba lớp riêng**:

1. **Identity và authorization trên backend:** backend thực sự chấp nhận phiên nào, account nào, quyền nào?
2. **Lifecycle client:** credential được lưu/refresh/clear ra sao, những response cũ có được bỏ đúng không?
3. **Local gate và dữ liệu:** BiometricPrompt có che/mở cache đúng không, Room và Worker có cô lập từng account không?

### 14.1. Unit test chính sách hiển thị cache

Với hàm `mayDisplayCachedNotes()` ở mục 10, có thể viết local JUnit test không cần server:

~~~kotlin
package com.example.sessiondemo

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SessionUiPolicyTest {
    private val accountA = AccountSummary("acct-A", "A")
    private val accountB = AccountSummary("acct-B", "B")
    private val sessionA = SessionSummary(
        sessionLabel = "Điện thoại",
        lastValidatedAtMillis = 1000L
    )

    @Test
    fun localUnlockAloneDoesNotAuthenticateServer() {
        val screen = SessionScreenState(
            remote = RemoteSessionState.SignedOut,
            localGate = LocalGateState.UNLOCKED
        )
        assertFalse(
            mayDisplayCachedNotes(
                state = screen,
                requestedAccountId = "acct-A",
                offlineAccessAllowed = true
            )
        )
    }

    @Test
    fun activeServerSessionStillNeedsLocalGateForProtectedUi() {
        val screen = SessionScreenState(
            remote = RemoteSessionState.Authenticated(
                accountA, sessionA
            ),
            localGate = LocalGateState.LOCKED
        )
        assertFalse(
            mayDisplayCachedNotes(screen, "acct-A", true)
        )
    }

    @Test
    fun accountACannotUseAccountBCache() {
        val screen = SessionScreenState(
            remote = RemoteSessionState.Authenticated(
                accountB,
                SessionSummary("Điện thoại", 2000L)
            ),
            localGate = LocalGateState.UNLOCKED
        )
        assertFalse(
            mayDisplayCachedNotes(screen, "acct-A", true)
        )
        assertTrue(
            mayDisplayCachedNotes(screen, "acct-B", true)
        )
    }

    @Test
    fun offlineCacheIsAllowedOnlyWhenPolicyExplicitlyPermitsIt() {
        val screen = SessionScreenState(
            remote = RemoteSessionState.OfflineUnverified(
                account = accountA,
                lastValidatedAtMillis = 1000L
            ),
            localGate = LocalGateState.UNLOCKED
        )
        assertFalse(
            mayDisplayCachedNotes(screen, "acct-A", false)
        )
        assertTrue(
            mayDisplayCachedNotes(screen, "acct-A", true)
        )
    }

    @Test
    fun oldResponseIsDiscardedAfterSwitchGeneration() {
        val requestA = AccountEpoch("acct-A", 4L)
        val currentB = AccountEpoch("acct-B", 5L)
        val currentAAnotherSession = AccountEpoch("acct-A", 6L)

        assertFalse(
            isResponseStillForCurrentAccount(requestA, currentB)
        )
        assertFalse(
            isResponseStillForCurrentAccount(
                requestA, currentAAnotherSession
            )
        )
        assertTrue(
            isResponseStillForCurrentAccount(
                requestA, AccountEpoch("acct-A", 4L)
            )
        )
    }
}
~~~

**Điều test này xác minh:** chính sách hiển thị cache và kiểm tra epoch ở tầng client. **Điều nó không xác minh:** BiometricPrompt thật, Keystore thật, backend authorization, việc lưu token an toàn hoặc token đã bị server thu hồi. Những việc đó cần integration/instrumented test phù hợp.

### 14.2. Ma trận kiểm thử đề xuất

| Ca | Điều kiện | Kết quả cần xác nhận |
| --- | --- | --- |
| 01 | A đăng nhập hợp lệ qua backend. | Backend xác nhận account A; app hiển thị SignedIn đúng account. |
| 02 | Chỉ nhập email A, chưa xác thực thành công. | App **không** tạo Authenticated. |
| 03 | BiometricPrompt thành công khi SignedOut. | Chỉ đổi local gate; không tạo phiên server. |
| 04 | D1 có SA1, D2 có SA2. | Hai phiên của cùng account được nhận diện độc lập. |
| 05 | Thu hồi SA1 nhưng giữ SA2. | D1 không tiếp tục dùng SA1; D2 xử lý theo trạng thái SA2. |
| 06 | D1 chọn “logout mọi thiết bị”. | Backend thu hồi phạm vi theo contract; không chỉ clear local token. |
| 07 | Access token hết hạn, refresh hợp lệ. | Nhận token mới, request phù hợp được thử lại có giới hạn. |
| 08 | Refresh token bị revoke. | Không retry vô hạn; yêu cầu đăng nhập lại. |
| 09 | Ba API cùng nhận 401. | Một refresh được điều phối cho đúng session, tránh dùng lại refresh token đã rotate. |
| 10 | App offline nhưng có cache A. | Hiển thị OfflineUnverified; chỉ xem cache nếu local policy cho phép. |
| 11 | Offline, vân tay thành công. | Mở local gate được phép nhưng **không** tự coi server hợp lệ. |
| 12 | D1 đổi A → B khi request A còn chạy. | Response A không ghi vào state/Room của B. |
| 13 | A có outbox PENDING, B đăng nhập. | Worker A không dùng credential B. |
| 14 | A logout khi có outbox chưa sync. | Dữ liệu được giữ/xóa theo chính sách có thông báo, không mất âm thầm. |
| 15 | Backend trả 403 cho một workspace. | App không cố refresh token vô hạn để vượt quyền. |
| 16 | User biết accountId của người khác. | Backend vẫn từ chối khi thiếu quyền. |
| 17 | App restarts, token store còn ciphertext nhưng khóa Keystore không khôi phục. | Yêu cầu xác thực lại an toàn, không crash/mất dữ liệu Room không liên quan. |
| 18 | Người dùng đổi mã khóa hoặc sinh trắc học trên thiết bị. | Local gate/Keystore xử lý trường hợp key cần tái tạo theo cấu hình. |
| 19 | Server trả profile khác account đang được hiển thị. | App không âm thầm dùng profile A trong phiên B; xác minh/đăng nhập lại. |
| 20 | WorkRequest chạy sau logout. | Không dùng token đã clear hoặc token tài khoản khác; outbox xử lý theo chính sách. |
| 21 | Token xuất hiện trong Logcat/analytics hoặc savedInstanceState. | Phát hiện lỗi bảo mật, loại bỏ dữ liệu bí mật khỏi logging/state. |
| 22 | Hai tài khoản có cùng noteId cục bộ. | Room phân biệt bằng accountId; query không trộn kết quả. |
| 23 | Mạng timeout khi gọi revoke session. | UI phân biệt local signed-out và remote revoke chưa xác nhận. |
| 24 | Login bằng passkey, backend từ chối assertion. | Không tạo Authenticated chỉ vì thiết bị đã dùng sinh trắc học. |
| 25 | Device có nhiều account Android/Google. | App không tự chọn một account backend mà không qua login hợp lệ. |
| 26 | Người dùng mở lại app sau process death. | Không dựa vào flag isLoggedIn cũ; khôi phục và xác minh credential theo policy. |

### 14.3. Quan sát bằng công cụ

- **Logcat và debugger:** quan sát chuyển trạng thái `Checking → Authenticated/OfflineUnverified/ReauthenticationRequired`, nhưng không log raw token hay nội dung ghi chú.
- **Database Inspector:** với bản debug được hỗ trợ, kiểm tra bảng notes/outbox theo accountId; không xuất toàn bộ dữ liệu cá nhân.
- **MockWebServer:** giả lập 401, 403, 429, timeout, token rotation và xác nhận server session; xác minh client gửi đúng token phạm vi account.
- **Fake auth repository:** tạo trạng thái server bị revoke, offline hoặc token hết hạn để kiểm thử ViewModel và UI.
- **Thiết bị/emulator:** kiểm thử BiometricPrompt, back/foreground, process death, xoay màn hình và chuyển account.
- **Backend staging:** kiểm tra revocation giữa hai thiết bị, quyền thực tế và response cũ sau switch.

**Đừng gộp mọi ca thử vào một phiên không reset.** Những kịch bản dùng user-A và user-B nên tách dữ liệu đầu vào hoặc thiết lập chính xác trạng thái trước mỗi test; test SA1 revoke riêng không mặc định đồng thời revoke SA2.

## 15. Các hiểu nhầm và lỗi thực tế thường gặp

### Lỗi 1 — Dùng `isLoggedIn = true` trong DataStore làm bằng chứng đăng nhập

DataStore chỉ giữ cờ local, có thể cũ sau logout từ thiết bị khác. **Sửa:** khôi phục credential an toàn và xác minh/refresh phiên với backend, biểu diễn OfflineUnverified khi không thể kiểm tra.

### Lỗi 2 — BiometricPrompt thành công thì tự tạo SignedIn

BiometricPrompt xác minh local gate, không đưa ra session token hợp lệ. **Sửa:** tách local gate và remote state; nếu đăng nhập bằng passkey phải dùng challenge/assertion được backend xác minh.

### Lỗi 3 — Đồng nhất accountId với sessionId

Một account có thể có nhiều session; revoke một session không có nghĩa xóa account. **Sửa:** mô hình hóa account và phiên riêng, ghi nhận phạm vi logout.

### Lỗi 4 — Đưa token thô vào Compose, navigation argument hoặc WorkManager inputData

Token có thể bị persist/trace/log hoặc lộ trong báo cáo. **Sửa:** đặt credential trong auth/secret layer, chỉ expose account summary và trạng thái không nhạy cảm.

### Lỗi 5 — Lưu refresh token dạng rõ trong Preferences DataStore

Đây là dữ liệu nhạy cảm có thể bị đánh cắp. **Sửa:** dùng một cơ chế secret storage phù hợp với Android Keystore, key lifecycle và mô hình đe dọa; không nhầm DataStore thường với kho bí mật.

### Lỗi 6 — Mọi request 401 tự refresh cùng một token

Refresh rotation có thể làm các request sau dùng token đã bị thu hồi. **Sửa:** điều phối refresh theo session/account, kiểm tra token version sau khi chờ.

### Lỗi 7 — Retry tất cả 403 bằng refresh

403 thường là vấn đề quyền, không đơn thuần hết hạn access token. **Sửa:** phân loại lỗi và phản hồi UI phù hợp; backend luôn kiểm tra quyền.

### Lỗi 8 — Dùng token “current” khi Worker đọc outbox của account khác

Sau khi chuyển sang B, Worker của A có thể gửi ghi chú A dưới B. **Sửa:** gắn account scope với operation/Worker và lấy credential đúng tài khoản ngay lúc gửi.

### Lỗi 9 — Response của A cập nhật UI B

Request cũ trả về sau switch làm lộ dữ liệu. **Sửa:** hủy công việc không còn cần và kiểm tra account/epoch trước khi áp dụng response, đồng thời dùng DAO query account-aware.

### Lỗi 10 — Coi mất mạng là bị revoke

Timeout không chứng minh phiên server vô hiệu. **Sửa:** lưu trạng thái remote **chưa thể xác minh**, không tự xóa dữ liệu hay kết luận tài khoản biến mất.

### Lỗi 11 — Xóa token local rồi tuyên bố đã revoke server

Khi offline, backend chưa nhận yêu cầu logout. **Sửa:** phân biệt local logout với remote revocation đã được xác nhận, cung cấp cách quản lý phiên khi cần.

### Lỗi 12 — Nghĩ rằng signed JWT không thể bị thu hồi

Một JWT có thể được kiểm tra offline dựa trên chữ ký/thời hạn, nhưng hệ thống vẫn có thể triển khai revoke/denylist, token version, thời hạn ngắn và kiểm tra phiên. **Sửa:** thiết kế chính sách revocation thực tế thay vì suy luận từ hình thức token.

### Lỗi 13 — Dùng FCM token hoặc ID thiết bị làm bằng chứng người dùng

Push token/installation ID phục vụ định tuyến thiết bị, không phải credential truy cập backend. **Sửa:** dùng đúng hệ thống đăng nhập và phân quyền, không định danh người dùng chỉ qua thiết bị.

### Lỗi 14 — Xóa Room toàn bộ khi logout để “dọn token”

Room có thể chứa ghi chú offline chưa đồng bộ của A. **Sửa:** tách credential và dữ liệu nghiệp vụ; xóa/giữ outbox theo chính sách và có cảnh báo khi có nguy cơ mất dữ liệu.

### Lỗi 15 — Cho mọi account trên máy xem cùng bảng cache

Nếu query thiếu WHERE accountId, màn hình B có thể hiển thị note A. **Sửa:** ràng buộc account tại DAO, repository, cache key và UI, không chỉ trong navigation route.

### Lỗi 16 — Khôi phục ciphertext token nhưng không còn key Keystore

App crash hoặc bị kẹt màn hình loading mãi. **Sửa:** phát hiện lỗi giải mã sau backup/restore, bỏ credential không dùng được và yêu cầu login lại; không gộp với việc xóa dữ liệu ghi chú.

## 16. Bài tập thực hành

### Bài 1 — Phân loại ba khái niệm

Hãy phân loại mỗi câu theo **tài khoản**, **phiên máy chủ**, **xác thực trên thiết bị** hoặc **không phải bằng chứng xác thực**:

1. `acct-A` là chủ sở hữu của 20 ghi chú.
2. Backend vừa vô hiệu hóa phiên SA1 của A trên điện thoại.
3. Android vừa trả `BiometricPrompt.onAuthenticationSucceeded`.
4. D1 nhận FCM registration token mới.
5. Người dùng đã mở một Activity bằng vân tay.
6. D2 còn access token hợp lệ của phiên SA2.
7. Một cờ `selectedAccountId = acct-B` được lưu trong Preferences DataStore.

### Bài 2 — Hai thiết bị, một tài khoản

A đăng nhập trên điện thoại D1 và máy tính bảng D2. Backend tạo SA1 cho D1, SA2 cho D2.

1. Khi A logout **phiên hiện tại** trên D1, có bắt buộc xóa account A không?
2. Có thể mặc định SA2 trên D2 bị vô hiệu không?
3. Nếu A chọn “Đăng xuất mọi thiết bị”, backend cần làm gì khác?
4. Nếu D1 offline khi A nhấn logout, điều gì được xác nhận chắc chắn và điều gì chưa được xác nhận?

### Bài 3 — Vân tay thành công, server từ chối

Trong D1, người dùng mở ứng dụng bằng BiometricPrompt. Ngay sau đó, Retrofit gọi `GET /v1/me` và nhận **401**.

1. BiometricPrompt có bị coi là xác thực thất bại không?
2. Ứng dụng có được tự đặt remote state thành Authenticated không?
3. Tầng auth nên thử điều gì trước khi yêu cầu login lại?
4. Nếu đang offline và chỉ có dữ liệu Room, UI nên biểu diễn trạng thái như thế nào?

### Bài 4 — Passkey và local unlock

Một người dùng chọn passkey trong Credential Manager; Android yêu cầu vân tay để sử dụng credential.

1. Vân tay đã trực tiếp tạo server session chưa?
2. Assertion/challenge được bên nào xác minh?
3. Khi nào UI được coi là đã đăng nhập?
4. Nếu backend từ chối assertion, có được dùng callback vân tay để bỏ qua lỗi không?

### Bài 5 — Token hết hạn nhưng tài khoản còn tồn tại

Access token T1 hết hạn. Refresh token F1 còn hiệu lực. Ba request GET cùng nhận 401, rồi server áp dụng refresh token rotation và cấp T2/F2.

1. Nếu cả ba request dùng F1 để refresh cùng lúc, rủi ro gì?
2. Cách sử dụng Mutex/token version như thế nào?
3. F2 nên được lưu ở đâu và cập nhật thế nào?
4. Nếu server trả 403 thiếu quyền cho một endpoint, liệu refresh sẽ tự tạo quyền không?

### Bài 6 — Dữ liệu offline khi phiên không thể xác minh

Người dùng từng đăng nhập tài khoản A và có 12 ghi chú đã được lưu trong Room. Sau đó họ bật chế độ máy bay, mở app và dùng PIN thiết bị thành công.

1. Có thể tuyên bố server session đang hợp lệ không?
2. Nếu sản phẩm cho phép xem cache khi offline, cần ít nhất những điều kiện nào?
3. Nếu sản phẩm có dữ liệu nhạy cảm không cho phép xem khi chưa liên hệ được backend, UI phải làm gì?
4. Room Flow phát dữ liệu có phải bằng chứng backend đã xác thực không?

### Bài 7 — Hai tài khoản cùng dùng một ghi chú ID

Room đang có:

~~~text
accountId=acct-A, noteId=N1, title="Ghi chú A"
accountId=acct-B, noteId=N1, title="Ghi chú B"
~~~

Viết một DAO query chỉ trả ghi chú thuộc B, và giải thích vì sao **WHERE noteId = N1** mà không có accountId là nguy hiểm.

### Bài 8 — Worker chạy sai tài khoản

09:00 A sửa ghi chú offline, outbox ghi `accountId=acct-A`. 09:10 A logout, B login. 09:15 WorkManager chạy lại.

1. Vì sao không được lấy “currentAccessToken” của B cho operation A?
2. Worker nên kiểm tra thông tin nào?
3. Nếu không có credential hợp lệ của A, giữ/xóa outbox thế nào?
4. Khi A login lại sau này, điều gì giúp khôi phục hoạt động đồng bộ?

### Bài 9 — Response cũ đến sau chuyển tài khoản

API GET của A bắt đầu khi generation=5. Người dùng đổi sang B, generation=6. Response A tới sau và mang một danh sách ghi chú riêng tư.

Hãy viết điều kiện trước khi áp dụng response vào UI và giải thích vì sao việc cancel request lúc logout **chưa đủ** để bảo vệ toàn bộ side effect.

### Bài 10 — Logout offline

App đang offline và người dùng bấm **Đăng xuất mọi thiết bị**. Ứng dụng xóa local credential thành công, nhưng request revoke server không gửi được.

1. Có thể nói “đã đăng xuất trên thiết bị này” không?
2. Có thể nói “mọi phiên đã được server thu hồi” không?
3. Nêu một cách thiết kế UX rõ ràng về trạng thái chưa xác nhận.
4. Nếu còn outbox ghi chú chưa sync, cần cảnh báo điều gì?

### Bài 11 — Chọn nơi lưu dữ liệu

Đề xuất vị trí lưu cho:

~~~text
Theme tối/sáng
Tên hiển thị account
Access token
Refresh token
Ghi chú chưa đồng bộ
Một khóa giải mã cần local user authentication
Passkey private key
FCM registration token
~~~

Giải thích những giá trị nào là **bí mật**, giá trị nào là **định danh**, giá trị nào chỉ phục vụ UI/notification.

### Bài 12 — Viết một màn hình trạng thái đúng nghĩa

Với giao diện Compose đang hiển thị:

~~~text
Tài khoản: A
Phiên: Chưa xác minh vì offline
Khóa cục bộ: Đã mở
Đồng bộ ghi chú: 3 thao tác PENDING
~~~

Hãy viết ba dòng thông báo UX chính xác, tránh những câu khẳng định sai như **“Đã đăng nhập server và tất cả ghi chú đã đồng bộ”**.

### Bài 13 — Thiết kế kiểm thử tích hợp

Thiết kế ma trận ít nhất **10 ca** cho ứng dụng Android hỗ trợ mật khẩu/passkey, local lock, Room và WorkManager. Bắt buộc gồm: login thành công/thất bại, local unlock khi signed-out, refresh rotation, logout một thiết bị, revoke mọi thiết bị, mất mạng, account switching, request cũ về muộn và WorkManager của tài khoản cũ.

Với mỗi ca, ghi **trạng thái server mong đợi**, **trạng thái thiết bị**, **nội dung Room được phép xem** và **tác vụ mạng được phép chạy**.

### Bài 14 — Đánh giá một thiết kế chưa an toàn

Một nhóm triển khai:

~~~text
isLoggedIn = preferences["last_login"] != null
currentToken = preferences["access_token"]
currentAccountId = preferences["account_id"]

onBiometricSuccess() {
    isLoggedIn = true
}

syncWorker.run() {
    sendAllPendingOperationsWith(currentToken)
}
~~~

Tìm tối thiểu **năm lỗi**. Đề xuất kiến trúc tách biệt session repository, secret storage, account-aware Room/WorkManager và local gate.

### Gợi ý tự đối chiếu

- **Bài 1:** (1) account; (2) phiên server; (3), (5) xác thực trên thiết bị; (6) bằng chứng của phiên server được backend chấp nhận nếu token hợp lệ; (4) token định tuyến push, không phải auth; (7) lựa chọn UI, không chứng minh phiên.
- **Bài 2:** logout SA1 không xóa account và không tự thu hồi SA2. Logout mọi thiết bị cần backend revoke đúng phạm vi. Khi D1 offline, clear local credential có thể xác nhận, remote revoke chưa chắc đã xảy ra.
- **Bài 3:** local auth có thể thành công trong khi server session hết hiệu lực. Không tự đặt Authenticated. Nếu contract cho phép, thử refresh đúng phiên một cách có giới hạn; offline hiển thị OfflineUnverified/chưa thể kiểm tra theo policy.
- **Bài 4:** vân tay có thể cho phép authenticator dùng passkey, nhưng backend phải kiểm tra assertion/challenge, origin/RP ID và credential. Chỉ khi server chấp nhận và cấp phiên hợp lệ mới hiển thị đã đăng nhập.
- **Bài 5:** nhiều refresh F1 song song có thể bị rotation/replay detection từ chối. Phối hợp refresh bằng Mutex và token version; lưu F2 an toàn/nhất quán, không ở UI state. 403 thiếu quyền không tự chữa bằng token mới.
- **Bài 6:** offline không thể kiểm tra revoke mới. Để xem cache có thể cần đúng account, local gate mở, dữ liệu-at-rest được bảo vệ và policy cho phép offline; nếu không cho phép thì giữ UI khóa. Room Flow không phải backend login.
- **Bài 7:** `SELECT * FROM notes WHERE accountId = :accountId AND noteId = :noteId LIMIT 1`. Query không phân vùng account có thể lộ hoặc ghi đè dữ liệu giữa A và B.
- **Bài 8:** outbox A phải gắn đúng phiên/credential của A. Khi không còn quyền, không gửi bằng B và không xóa outbox âm thầm; reconcile sau khi A có phiên hợp lệ theo chính sách.
- **Bài 9:** chỉ áp dụng nếu `response.accountId == current.accountId` và `response.generation == current.generation`. Cancel client không nhất thiết ngăn server xử lý request đã nhận; lệnh ghi phải có chính sách idempotency.
- **Bài 10:** local signed-out có thể được xác nhận, logout all remote chưa. UI cần nói rõ server revoke chưa xác nhận; người dùng phải hiểu tác động lên thao tác offline chưa đồng bộ.
- **Bài 11:** theme/account display name thường là dữ liệu cấu hình không bí mật nhưng vẫn có thể là PII; token là credential nhạy cảm trong kho bảo vệ; ghi chú/outbox ở Room với bảo vệ dữ liệu; khóa ở Android Keystore; passkey private key do authenticator/credential provider quản lý; FCM token không phải auth credential.
- **Bài 12:** ví dụ: **“Bạn đang xem dữ liệu đã lưu trên thiết bị của A”**, **“Chưa thể xác minh phiên máy chủ vì mất mạng”**, **“Có 3 thao tác chờ đồng bộ”**. Không dùng câu `đã đồng bộ` khi outbox còn PENDING.
- **Bài 13:** test phải có trạng thái xác thực backend, local gate, dữ liệu Room theo account, network retry, refresh/revoke và response muộn. Không cộng dồn các ca độc lập nếu trạng thái server khác nhau.
- **Bài 14:** ít nhất: suy login từ preference; lưu token thô ở preference; BiometricPrompt tự đặt logged-in; không xác minh server; singleton token theo account “hiện tại” cho mọi Worker; không scope outbox theo account; không xử lý expiry/revoke; không bảo vệ UI khỏi response cũ. Cần auth repository/secret store, local gate riêng, DAO có accountId và Worker có đúng phiên.

## 17. Checklist kiến trúc và bảo mật

### Danh tính và xác thực server

- [ ] Có định nghĩa accountId ổn định, không dùng email/tên hiển thị như bằng chứng quyền truy cập.
- [ ] Backend xác minh credential đăng nhập trước khi cấp/duy trì session.
- [ ] Auth server và resource server kiểm tra token theo issuer, audience, expiry, signature hoặc lookup và scopes/roles thích hợp.
- [ ] Phân biệt account, session, access token và refresh token trong API contract.
- [ ] Định nghĩa login, refresh, logout một phiên và logout mọi phiên với kết quả rõ ràng.
- [ ] Có chính sách session expiry, revocation, refresh rotation và lỗi login/permission.
- [ ] Passkey đăng nhập dùng challenge/assertion được backend xác minh; không lấy callback BiometricPrompt làm server login.
- [ ] Backend kiểm tra quyền từng tài nguyên dù client biết accountId, noteId hoặc session label.

### Bảo vệ trên Android

- [ ] Không lưu password thô, token thô trong Room/DataStore thường hoặc log.
- [ ] Sử dụng secret storage và Keystore theo mô hình đe dọa, có đường khôi phục khi khóa không còn sau restore.
- [ ] ViewModel/Compose state chỉ chứa summary và trạng thái không nhạy cảm.
- [ ] BiometricPrompt/local gate chỉ mở khóa UI hoặc key operation trong phạm vi được thiết kế.
- [ ] Với dữ liệu nhạy cảm trong Room, đã đánh giá bảo vệ at rest, backup, session switching và thiết bị dùng chung.
- [ ] Có chính sách khi app chuyển background/foreground, local gate timeout và user cancel prompt.
- [ ] FCM token, device ID hoặc selectedAccountId không được dùng thay credential server.

### Mạng, phiên và đa tài khoản

- [ ] Request HTTP có account/session scope; không dùng credential “mới nhất” cho request cũ.
- [ ] Refresh token được điều phối khi nhiều request cùng nhận 401.
- [ ] Không tự retry vô hạn khi token bị từ chối hoặc response 403.
- [ ] Phân biệt offline/timeout với server-confirmed revoke.
- [ ] Trước khi áp dụng response, kiểm tra account và generation/phiên phù hợp.
- [ ] Khi logout, phân biệt local clear và remote revoke confirmed; xử lý trường hợp không có mạng.
- [ ] Khi switch A → B, query/cache Room dùng accountId của B, không để hiển thị A.
- [ ] Backend và client đồng thuận chính sách account switching khi có nhiều session được lưu.

### Room, outbox và WorkManager

- [ ] Mọi note/outbox operation chứa accountId hoặc dùng kho được phân vùng tương đương.
- [ ] Ghi chú và ý định đồng bộ được lưu trong Room transaction trước khi lên lịch WorkManager.
- [ ] WorkManager không nhận token/secret qua inputData.
- [ ] Worker lấy credential đúng tài khoản tại thời điểm chạy và kiểm tra lại trước khi gửi.
- [ ] Logout không âm thầm xóa outbox là bản duy nhất của ghi chú chưa gửi.
- [ ] Khi không có phiên A, Worker A không lấy token B, không tự gửi và không báo đã sync.
- [ ] Có cơ chế reconcile các operation đang PENDING sau khi A xác thực lại.
- [ ] ACK của server, local save và local unlock là ba trạng thái riêng.

### Kiểm thử trước phát hành

- [ ] Đã kiểm thử hai thiết bị cùng một account và revoke chỉ một phiên.
- [ ] Đã kiểm thử passkey/password login thành công và backend từ chối.
- [ ] Đã kiểm thử BiometricPrompt thành công nhưng session remote hết hạn.
- [ ] Đã kiểm thử refresh rotation với nhiều request 401 đồng thời.
- [ ] Đã kiểm thử offline, process death, backup/restore và Keystore key không còn.
- [ ] Đã kiểm thử chuyển account trong khi API/Worker còn đang chạy.
- [ ] Đã kiểm tra dữ liệu giữa hai account không lẫn trong Room, UI hoặc API logs.
- [ ] Đã đo lỗi 401/403, refresh attempts và số operation chờ đồng bộ mà không log secret.

## 18. Quy trình ra quyết định khi ứng dụng khởi động

Khi người dùng mở ứng dụng sổ tay sau một khoảng thời gian, nên làm theo logic rõ ràng:

~~~text
App start
    │
    ▼
Đọc account được chọn (nếu có) từ cấu hình cục bộ
    │
    ▼
Tìm credential hợp lệ có thể giải mã trong secret store
    │
    ├── Không có / không giải mã được
    │       └── SignedOut / cần đăng nhập
    │
    └── Có credential
            │
            ▼
       Liên hệ backend xác minh/refresh phiên
            │
            ├── Backend chấp nhận
            │      └── Authenticated(account đã xác minh)
            │
            ├── Backend từ chối rõ ràng
            │      └── ReauthenticationRequired
            │
            └── Mất mạng/không có response tin cậy
                   └── OfflineUnverified hoặc temporarily unavailable
                       theo policy, KHÔNG tuyên bố đã xác thực lại
            │
            ▼
     Nếu dữ liệu nhạy cảm bị khóa local:
         yêu cầu BiometricPrompt/Keystore theo policy
            │
            ▼
     Đọc Room đúng account đã được xác định
            │
            ▼
     Nếu remote session hợp lệ, có thể reconcile WorkManager
     cho operation thuộc đúng account
~~~

**Trường hợp cần đặc biệt lưu ý:** Nếu accountId trong DataStore và accountId được backend trả về **khác nhau**, không được mặc nhiên ghép dữ liệu. Cần dừng, làm rõ phiên/credential đang dùng và điều hướng theo account đã được xác minh hoặc yêu cầu chọn lại.

### 18.1. Ba thông báo UX cần phân biệt

| Sự kiện | Thông báo chính xác hơn | Thông báo dễ gây hiểu sai |
| --- | --- | --- |
| BiometricPrompt thành công | “Đã mở khóa nội dung trên thiết bị.” | “Đã đăng nhập máy chủ.” |
| Room lưu ghi chú khi offline | “Đã lưu trên thiết bị, chờ đồng bộ.” | “Đã tải lên máy chủ.” |
| Backend xác nhận phiên, outbox còn pending | “Đã đăng nhập; có thay đổi chưa đồng bộ.” | “Mọi dữ liệu đã cập nhật.” |
| Clear local token khi offline | “Đã đăng xuất trên thiết bị; chưa xác nhận thu hồi phiên phía máy chủ.” | “Đã đăng xuất khỏi tất cả thiết bị.” |

Phản hồi UI rõ ràng giúp người dùng hiểu **rủi ro khi chưa có mạng**, thay vì làm họ tin rằng thao tác nhạy cảm đã được hoàn tất ở một hệ thống chưa thể liên lạc.

## 19. Tài liệu tham khảo

- **Android Developers — Credential Manager:** https://developer.android.com/identity/sign-in/credential-manager
- **Android Developers — Biometric authentication:** https://developer.android.com/identity/sign-in/biometric-auth
- **Android Developers — Android Keystore system:** https://developer.android.com/privacy-and-security/keystore
- **Android Developers — Room:** https://developer.android.com/training/data-storage/room
- **Android Developers — DataStore:** https://developer.android.com/topic/libraries/architecture/datastore
- **Android Developers — WorkManager:** https://developer.android.com/topic/libraries/architecture/workmanager
- **IETF RFC 8252 — OAuth 2.0 for Native Apps:** https://www.rfc-editor.org/rfc/rfc8252
- **IETF RFC 9700 — Best Current Practice for OAuth 2.0 Security:** https://www.rfc-editor.org/rfc/rfc9700

Các ví dụ mã trong bài tập trung vào **ranh giới khái niệm và kiến trúc ứng dụng**; trước khi tích hợp, cần chọn các phiên bản AndroidX/Compose/Kotlin tương thích với dự án, cấu hình backend và xác minh chính sách xác thực đang áp dụng. Một unit test của UI state không thay cho kiểm thử xác thực server hoặc kiểm toán bảo mật.

## 20. Ghi nhớ

**Tài khoản** trả lời **“Dữ liệu và quyền trong sản phẩm thuộc ai?”**; **phiên máy chủ** trả lời **“Backend đang chấp nhận ngữ cảnh đăng nhập nào?”**; **xác thực trên thiết bị** trả lời **“Android vừa xác minh một thao tác mở khóa cục bộ hay chưa?”**. Một account có thể có nhiều phiên trên nhiều thiết bị, và một phiên có thể được mở khóa local nhiều lần. Ba thứ có liên hệ nhưng không thể thay thế nhau.

Trong ứng dụng **Kotlin và Jetpack Compose**, hãy để **ViewModel/StateFlow** phản ánh rõ remote session và local gate, còn token và khóa bí mật nằm trong tầng bảo vệ phù hợp. Backend xác minh login, token, quyền và revocation; Android Credential Manager có thể hỗ trợ passkey, còn BiometricPrompt bảo vệ thao tác cục bộ theo chính sách. Đừng đặt `isLoggedIn=true` chỉ vì người dùng vừa mở khóa bằng vân tay.

Với sổ tay ngoại tuyến, **Room chứa dữ liệu và outbox gắn đúng account**, **WorkManager chỉ gửi khi có credential đúng phiên và quyền phù hợp**, đồng thời response cũ phải bị chặn khi người dùng chuyển account. Khi mất mạng, ứng dụng có thể cho xem cache theo chính sách nhưng phải thừa nhận chưa xác minh trạng thái server mới nhất. Thiết kế ranh giới này từ đầu giúp tránh lộ dữ liệu giữa người dùng, xử lý logout/refresh đúng, kiểm thử trên thiết bị đáng tin cậy và phát hành ứng dụng an toàn hơn qua Google Play.
