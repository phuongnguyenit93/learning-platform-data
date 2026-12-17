# Quản lý callback đăng nhập từ trình duyệt hoặc ứng dụng ngoài

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích luồng **đăng nhập chuyển ra trình duyệt hoặc ứng dụng nhà cung cấp danh tính**, rồi quay về ứng dụng di động qua một **redirect/callback URI**.
- Phân biệt **OAuth 2.0**, **OpenID Connect (OIDC)**, **Authorization Code + PKCE**, **state**, **nonce**, **redirect URI**, **authorization code** và **access/refresh/ID token**.
- Tổ chức **callback router** nhận liên kết từ Android **verified App Links/Intent** hoặc iOS **Universal Links/ASWebAuthenticationSession** đúng vòng đời.
- Kiểm tra nghiêm ngặt **scheme/host/path, tham số, state, thời hạn, tình trạng đã tiêu thụ và tương quan với yêu cầu đăng nhập ban đầu** trước khi đổi mã lấy token.
- Xử lý callback đến hai lần, đến muộn, bị giả mạo, bị bỏ dở, hoặc đến sau khi **Activity/scene/process** được tạo lại.
- Không đánh đồng **nhận callback** với **đã xác thực**, **đã có phiên hợp lệ** hoặc **đã đăng nhập thành công vào tài khoản mong đợi**.
- Áp dụng cơ chế lưu phiên an toàn, hành vi ngoại tuyến, đăng xuất/chuyển tài khoản và kiểm thử trên Android/iOS.

## 1. Bối cảnh: ứng dụng rời màn hình đăng nhập rồi quay về

Trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**, một ứng dụng kiểm tra thiết bị (Field Inspection) có thể cho kỹ thuật viên đăng nhập bằng nhà cung cấp danh tính của tổ chức. Ứng dụng cần SDK gốc Android/iOS, quyền truy cập phù hợp, lưu bản nháp ngoại tuyến và tác vụ đồng bộ nền; nhưng **xác thực tài khoản** thường được giao cho một hệ thống chuyên trách thay vì thu mật khẩu ngay trong ứng dụng.

Luồng người dùng:

1. Kỹ thuật viên bấm **“Đăng nhập bằng tài khoản tổ chức”**.
2. Ứng dụng tạo một **yêu cầu xác thực tạm thời**, lưu định danh liên kết yêu cầu và mở **trình duyệt do hệ thống hỗ trợ** hoặc ứng dụng danh tính được phép.
3. Người dùng xác thực, có thể hoàn thành MFA, đồng ý cấp quyền.
4. Nhà cung cấp chuyển hướng tới **redirect URI** đã đăng ký.
5. Android/iOS mở lại app hoặc đưa callback về phiên trình duyệt xác thực.
6. App **xác minh callback có thuộc yêu cầu đăng nhập đang chờ hay không**, dùng authorization code và PKCE để đổi token.
7. App kiểm tra kết quả, cập nhật phiên đăng nhập, nạp dữ liệu tài khoản và định tuyến người dùng.

Nếu chỉ viết:

~~~text
onOpenURL(url):
    if url contains "code":
        isLoggedIn = true
~~~

thì app đã mở đường cho **callback giả**, **đăng nhập nhầm tài khoản**, **code bị replay** và **điều hướng khi chưa xác thực**.

**Nguyên tắc trọng tâm:** callback là **dữ liệu từ bên ngoài ứng dụng, chưa được tin cậy**. Chỉ sau khi kiểm tra mối liên hệ với lần đăng nhập đã khởi tạo, hoàn tất trao đổi mã theo giao thức và xác minh phiên mới được coi là đăng nhập thành công.

### 1.1. Phạm vi của bài

Bài tập trung vào **callback đăng nhập quay về mobile app** và an toàn phiên. Các SDK khác nhau có tên class, khả năng xác thực hệ thống và cách đăng ký redirect khác nhau; ví dụ minh họa **trách nhiệm kiến trúc**, không phải hướng dẫn cấu hình từng nhà cung cấp theo một phiên bản SDK duy nhất.

Nếu dự án dùng **OIDC/OAuth SDK uy tín có hỗ trợ PKCE, state và xử lý redirect**, nên ưu tiên tích hợp SDK đó đúng hướng dẫn; không tự triển khai một OAuth client toàn bộ chỉ vì một đoạn mã ngắn có thể chạy thử.

## 2. Phân biệt xác thực, ủy quyền và phiên đăng nhập

| Khái niệm | Mục đích | Dữ liệu/kết quả liên quan |
| --- | --- | --- |
| **Authentication** | Xác định người dùng là ai | Identity được xác minh theo OIDC/backend |
| **Authorization** | Cho phép client truy cập tài nguyên trong một phạm vi | OAuth access token và scope/permission |
| **Session** | Biểu diễn trạng thái đăng nhập mà ứng dụng duy trì | Account ID, session state, token lifecycle |
| **Callback redirect** | Chuyển kết quả bước cấp quyền về ứng dụng | URI chứa authorization code, state hoặc error |
| **Deep link** | Điều hướng tới một tài nguyên/màn hình | URI mở một destination nghiệp vụ |

**OAuth 2.0 là framework ủy quyền**, tự nó không chứng minh danh tính người dùng theo cách một ứng dụng đăng nhập cần. Khi cần thông tin danh tính có hợp đồng chuẩn, **OpenID Connect** bổ sung các quy tắc liên quan **ID token, issuer, audience, nonce** và claims.

Không dùng access token của một API như bằng chứng đầy đủ rằng “user là email X” chỉ vì client đọc được một chuỗi JWT. Danh tính cần được suy ra từ **kết quả được xác minh theo giao thức**, ví dụ ID token được kiểm tra đúng hoặc một session được backend xác thực.

### 2.1. Những thành phần chính

| Thành phần | Vai trò | Không nên làm |
| --- | --- | --- |
| **Mobile app (public client)** | Khởi tạo authorization, nhận redirect, đổi code theo contract | Nhúng client secret cố định rồi tin là bí mật |
| **Authorization Server / IdP** | Xác thực người dùng, cấp code/token, công bố metadata | Gửi token trực tiếp bằng URI không phù hợp |
| **Browser / system auth session** | Cung cấp phiên đăng nhập có bảo vệ của hệ điều hành | Dùng embedded WebView để ứng dụng thu mật khẩu |
| **Redirect handler** | Nhận URI và đối chiếu giao dịch đang chờ | Tin mọi URL có code |
| **Token endpoint / backend** | Đổi code và xác minh giao thức | Bỏ qua redirect_uri/client_id/code_verifier |
| **Session manager** | Lưu và khôi phục phiên đã xác minh | Đặt isLoggedIn=true ngay khi mở callback |

### 2.2. Authorization code không phải access token

Authorization **code** là dữ liệu ngắn hạn, thường dùng một lần, được trao đổi với token endpoint hoặc backend được thiết kế cho luồng đó. Nó không phải access token để gọi API nghiệp vụ.

Trong luồng native với **Authorization Code + PKCE**, ứng dụng tạo **code_verifier**, gửi **code_challenge** ở bước mở trang đăng nhập, rồi cung cấp verifier ở bước đổi code. Kẻ khác chỉ chặn được code mà không có verifier sẽ khó đổi code thành token nếu server kiểm tra PKCE đúng.

## 3. Một luồng chuẩn với Authorization Code + PKCE

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant APP as Android/iOS App
    participant STORE as Pending Auth Store
    participant B as System Browser / IdP App
    participant AS as Authorization Server
    participant API as API / Session Service
    U->>APP: Bấm Đăng nhập
    APP->>APP: Tạo state, verifier, nonce nếu OIDC
    APP->>STORE: Lưu pending transaction trước khi mở browser
    APP->>B: Mở authorization URL với code_challenge, state
    B->>AS: Đăng nhập, MFA, đồng ý
    AS-->>B: Redirect tới URI đã đăng ký, code + state
    B-->>APP: Callback qua App Link / session callback
    APP->>STORE: Tìm pending bằng state, kiểm tra TTL/redirect
    STORE-->>APP: Pending transaction hợp lệ, chưa tiêu thụ
    APP->>APP: Claim xử lý callback một lần
    APP->>AS: Đổi code + code_verifier + redirect_uri
    AS-->>APP: Token response hoặc lỗi giao thức
    APP->>APP: Xác minh OIDC/token/session theo contract
    APP->>STORE: Xóa/đóng pending, lưu phiên an toàn
    APP->>API: Tải quyền và hồ sơ cần thiết
    APP-->>U: Đã đăng nhập, mở màn hình phù hợp
~~~

**Thứ tự tạo pending transaction rất quan trọng:** phải lưu giá trị cần kiểm tra **trước** khi rời ứng dụng mở browser. Nếu Activity/scene được tạo lại trong lúc người dùng đăng nhập, app vẫn cần biết callback thuộc request nào.

### 3.1. Ví dụ authorization request ở mức khái niệm

~~~http
GET /authorize?
  response_type=code&
  client_id=field-inspection-mobile&
  redirect_uri=https%3A%2F%2Flogin.example.com%2Fmobile%2Fcallback&
  scope=openid%20profile&
  state=RANDOM_UNPREDICTABLE_STATE&
  nonce=RANDOM_UNPREDICTABLE_NONCE&
  code_challenge=BASE64URL_SHA256_VERIFIER&
  code_challenge_method=S256
~~~

Đây là **ví dụ trình bày đã xuống dòng cho dễ đọc**, không phải nguyên văn một HTTP request hợp lệ để copy gửi ngay. URL thực phải được tạo bằng **URL builder/URLComponents**, encode đúng tham số, dùng endpoint HTTPS đã được cấu hình, và tuân thủ hợp đồng của provider.

### 3.2. Ví dụ callback thành công

~~~text
https://login.example.com/mobile/callback
    ?code=ONE_TIME_AUTHORIZATION_CODE
    &state=SAME_RANDOM_STATE
~~~

Client chỉ xử lý nếu URL **đúng redirect URI mong đợi**, state **đúng một pending transaction hợp lệ**, callback **chưa được tiêu thụ** và request vẫn được phép hoàn thành theo policy.

### 3.3. Ví dụ callback lỗi

~~~text
com.example.inspection:/oauth/callback
    ?error=access_denied
    &state=SAME_RANDOM_STATE
~~~

Người dùng bấm Hủy/không đồng ý có thể dẫn tới **error** thay vì **code**. Đây không phải một lý do tự khởi động lại đăng nhập vô hạn. Cần kiểm tra state trước khi đóng giao dịch, trình bày trạng thái phù hợp và cho người dùng chủ động thử lại.

Không hiển thị trực tiếp nội dung **error_description** từ URI như HTML đáng tin: nó đến từ bên ngoài, có thể chứa thông tin không phù hợp hoặc gây lộ dữ liệu nếu được log.

## 4. Lựa chọn redirect URI cho ứng dụng native

Thường có ba nhóm chiến lược, tùy nền tảng và nhà cung cấp:

| Kiểu redirect | Ví dụ | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- | --- |
| **Claimed HTTPS / Universal Link / App Link** | https://login.example.com/mobile/callback | Có liên kết kiểm chứng quyền điều khiển domain ở mức OS | Phải cấu hình association đúng, xử lý khi link mở browser thay vì app |
| **Private-use URI scheme** | com.example.inspection:/oauth/callback | Tích hợp được với nhiều hệ thống, dùng được khi provider hỗ trợ | Một ứng dụng khác có thể đăng ký cùng scheme; không coi scheme là danh tính tin cậy |
| **Loopback redirect** | http://127.0.0.1:{port}/callback | Có trường hợp native desktop app phù hợp | Trên mobile không mặc định phù hợp; phụ thuộc provider/platform và thiết kế kết nối |

**Redirect URI phải được đăng ký và so khớp theo hợp đồng của authorization server**. Không cho phép callback tự chỉ định một URL tùy ý để app tin và trao đổi token.

### 4.1. Vì sao claimed HTTPS thường tốt khi có hỗ trợ?

Với Android App Links và iOS Universal Links, app có thể công bố mối liên hệ với domain thông qua **association file** do website quản lý. Khi hệ điều hành xác minh thành công, link HTTPS thuộc path được khai báo có thể mở app tương ứng.

Tuy vậy:

- OS verification không thay thế kiểm tra **state/PKCE** trong OAuth.
- Hệ điều hành, phiên bản OS, cài đặt người dùng và trình duyệt có thể khiến một link vẫn mở ở browser.
- Nhiều app có thể có quyền hợp lệ với cùng domain nếu website cấu hình như vậy.
- Website callback và app callback phải có **fallback UX** không làm lộ code hay token.
- IdP phải **cho phép loại redirect đó** cho native app hoặc SDK sử dụng.

### 4.2. Vì sao custom URI scheme không đủ làm cơ chế bảo mật?

Scheme như **com.example.inspection:** có thể được đăng ký bởi nhiều ứng dụng ở một số môi trường. Một ứng dụng độc hại có thể tìm cách nhận redirect hoặc gửi một URL tự tạo vào app.

**PKCE** bảo vệ bước trao đổi code nếu code bị chặn mà kẻ khác không có verifier; **state** liên kết callback với phiên đã khởi tạo. Không vì có scheme riêng mà bỏ qua các cơ chế này.

Nên chọn scheme có tính đặc thù, thường dùng dạng reverse-domain do tổ chức sở hữu, nhưng **tên khó đoán không phải một biện pháp chống chiếm callback đầy đủ**.

### 4.3. Không dùng redirect URI làm nơi chứa bí mật lâu dài

Không gửi access token/refresh token hoặc credential bí mật trực tiếp trong query của deep link như:

~~~text
myapp://callback?access_token=...&refresh_token=...
~~~

URL có thể đi qua history, logging, trình quản lý Intent, clipboard hoặc ứng dụng khác. Đối với native sign-in, **Authorization Code + PKCE** là lựa chọn phù hợp hơn những luồng trả token trực tiếp qua URL. Nếu provider chỉ cung cấp một cơ chế cũ có rủi ro, cần đánh giá lại giao thức/thư viện chứ không vá bằng cách “ẩn URL khỏi màn hình”.

## 5. Thiết kế một state machine cho callback đăng nhập

Một biến Boolean **isLoginInProgress** không đủ để biểu diễn các lỗi, lần đăng nhập song song và trạng thái sau process restart.

### 5.1. Những phase có ý nghĩa

~~~text
SignedOut
  |
  v
PreparingAuthorization
  -> PendingExternalAuthentication(transactionID, state, expiry)
      -> CallbackReceived
          -> ValidatingCallback
              -> ExchangingCode
                  -> ValidatingSession
                      -> SignedIn(accountID)
                  -> NeedsReauthentication / Failed
              -> RejectedCallback
      -> UserCancelled
      -> TimedOut
      -> Superseded
      -> AppRestoredPending
~~~

Một callback không hợp lệ nên bị **từ chối** và ghi log ở mức an toàn, không chuyển đến SignedIn. Một giao dịch pending có thể tồn tại trong thời gian ngắn để đợi callback sau khi browser quay về, nhưng phải có TTL và cơ chế kết thúc rõ ràng.

### 5.2. State nào bền vững, state nào chỉ dùng cho UI?

| State | Nơi sở hữu có thể phù hợp | Vì sao |
| --- | --- | --- |
| Nút spinner, hộp thoại lỗi hiện tại | ViewModel/scene state | Có thể dựng lại |
| **Pending transaction ID + state + verifier + redirect URI + thời hạn** | Pending auth store bảo vệ thích hợp trong app | Đối chiếu callback sau Activity/scene recreation; xử lý process death theo policy |
| Authorization code vừa nhận | Vùng xử lý ngắn hạn, không log | Code thường dùng một lần và nhạy cảm |
| Access/refresh token nếu app sở hữu token | Kho bí mật theo nền tảng | Không nằm trong UI saved state hay plain log |
| Account ID, session expiry, quyền | Session repository đã xác minh | Phân biệt phiên thực với UI sign-in |
| Pending navigation destination | Coordinator UI phù hợp | Chỉ điều hướng sau khi session được xác minh |

Không nhất thiết mọi ứng dụng đều giữ **code_verifier** qua process death. Nếu policy an toàn không cho phép khôi phục giao dịch sau process death, có thể **hủy pending và yêu cầu đăng nhập lại**. Nhưng không được thử đổi code khi thiếu verifier hoặc bỏ qua kiểm tra state.

### 5.3. Event và transition nên có điều kiện

| Event | Điều kiện | Chuyển trạng thái |
| --- | --- | --- |
| StartLogin | Không có giao dịch khác, hoặc có policy thay thế rõ | Tạo pending mới, mở browser |
| ReceiveCallback | URI đúng định dạng, state liên kết giao dịch | Validate rồi claim transaction |
| ReceiveInvalidCallback | State sai/thiếu, URI sai | Reject, không SignedIn |
| UserCancel | Đang chờ, chưa commit session | Đóng/đánh dấu canceled, giữ nguyên phiên cũ nếu phù hợp |
| ExchangeSucceeded | Receipt khớp transaction và session được xác minh | Commit session, điều hướng |
| ExchangeFailed | Lỗi được phân loại | NeedsAuth/Failed; không tạo session giả |
| Timeout | Pending quá TTL | Dọn giao dịch, cho phép thử mới |
| ProcessRestored | Có pending hợp lệ theo policy | Tiếp tục chờ hoặc yêu cầu đăng nhập lại |
| Logout | Có session | Xóa local session theo chính sách và thu hồi server khi được hỗ trợ |

### 5.4. Những bất biến phải được kiểm thử

1. **Không SignedIn nếu chưa hoàn tất trao đổi code và xác minh phiên.**
2. **Một callback chỉ được liên kết với một giao dịch pending hợp lệ.**
3. **Một giao dịch chỉ được claim để xử lý một lần**, kể cả callback bị gửi lặp.
4. **Không dùng code_verifier của lần đăng nhập A để đổi code của lần B.**
5. **Không điều hướng sang tài khoản không mong đợi** khi một callback cũ đến muộn.
6. **Một lỗi callback không được xóa phiên đang hoạt động** nếu sản phẩm không có chính sách như vậy.
7. **Không log hoặc hiển thị raw code, verifier, token, nonce/state nhạy cảm** ở môi trường production.

## 6. Tạo state, PKCE verifier và nonce đúng mục đích

### 6.1. state liên kết callback với authorization request

**state** là giá trị khó đoán do client tạo riêng cho một lần authorization, gửi trong request và kiểm tra khi callback trở về. Nó liên kết phản hồi với **transaction mà app thực sự đã khởi tạo**, giúp ngăn callback giả hoặc phản hồi không cùng phiên.

Yêu cầu thiết kế:

- Sinh bằng **nguồn ngẫu nhiên bảo mật**, đủ entropy.
- Mỗi lần authorization dùng state mới.
- Không dùng timestamp thuần, account ID hoặc địa chỉ email làm state.
- Giữ state trong pending store đúng tài khoản/issuer/redirect.
- So sánh toàn bộ giá trị theo hợp đồng, không chỉ kiểm tra nó “có tồn tại”.
- Đóng/gắn consumed khi giao dịch được xử lý; từ chối callback cũ.

**state không thay thế xác thực người dùng** và không tự bảo vệ authorization code bị chặn. Nó có vai trò riêng song song PKCE.

### 6.2. PKCE với S256

Ở Authorization Code + PKCE:

1. Sinh **code_verifier** ngẫu nhiên, đáp ứng định dạng/độ dài yêu cầu.
2. Tạo **code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))**, không kèm ký tự padding bằng dấu **=**.
3. Gửi **code_challenge** và **code_challenge_method=S256** trong authorization request.
4. Khi đổi code, gửi **code_verifier nguyên bản** cùng những trường token request bắt buộc.
5. Authorization server kiểm tra challenge có khớp verifier và code đã cấp hay không.

Trong PKCE RFC 7636, verifier có độ dài **43–128 ký tự** thuộc tập ký tự cho phép. **S256** là phương thức nên sử dụng khi provider hỗ trợ; không tự fallback sang cơ chế yếu nếu không có yêu cầu/đánh giá bảo mật rõ.

Không đưa verifier vào authorization URL; nếu gửi verifier từ đầu thì PKCE mất ý nghĩa bảo vệ code ở bước redirect.

### 6.3. Ví dụ tạo PKCE trên Android/Kotlin

~~~kotlin
import java.security.MessageDigest
import java.security.SecureRandom
import android.util.Base64

data class PkcePair(
    val verifier: String,
    val challenge: String
)

fun createPkcePair(): PkcePair {
    val randomBytes = ByteArray(32)
    SecureRandom().nextBytes(randomBytes)

    val verifier = Base64.encodeToString(
        randomBytes,
        Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING
    )
    val digest = MessageDigest.getInstance("SHA-256")
        .digest(verifier.toByteArray(Charsets.US_ASCII))
    val challenge = Base64.encodeToString(
        digest,
        Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING
    )
    return PkcePair(verifier, challenge)
}
~~~

Với 32 byte ngẫu nhiên, base64url không padding cho chuỗi verifier dài **43 ký tự**, thuộc phạm vi PKCE. Đây là **helper giáo dục**, không phải toàn bộ auth flow; ứng dụng thật cần nguồn random được đánh giá, pending store bảo vệ, exact redirect/issuer và token exchange có validation. **Không log verifier hoặc challenge tương ứng với phiên thật** nếu hệ thống logging không bảo đảm.

### 6.4. Ví dụ tạo PKCE trên Swift

~~~swift
import Foundation
import CryptoKit
import Security

enum PKCEGenerationError: Error {
    case randomFailed(OSStatus)
}

struct PKCEPair {
    let verifier: String
    let challenge: String
}

func base64URL(_ data: Data) -> String {
    data.base64EncodedString()
        .replacingOccurrences(of: "+", with: "-")
        .replacingOccurrences(of: "/", with: "_")
        .replacingOccurrences(of: "=", with: "")
}

func createPKCEPair() throws -> PKCEPair {
    var randomBytes = [UInt8](repeating: 0, count: 32)
    let status = SecRandomCopyBytes(
        kSecRandomDefault,
        randomBytes.count,
        &randomBytes
    )
    guard status == errSecSuccess else {
        throw PKCEGenerationError.randomFailed(status)
    }

    let verifier = base64URL(Data(randomBytes))
    let hash = SHA256.hash(
        data: Data(verifier.utf8)
    )
    let challenge = base64URL(Data(hash))
    return PKCEPair(verifier: verifier, challenge: challenge)
}
~~~

Code dùng **CryptoKit/Security** để minh họa toán học và entropy; cần kiểm tra deployment target cùng SDK, không tự đưa mã này vào thư viện token exchange khi framework OAuth đã cung cấp PKCE chuẩn.

### 6.5. nonce trong OpenID Connect

Khi dùng OIDC, **nonce** có thể được đưa vào authorization request để liên kết ID token với yêu cầu xác thực ban đầu và giảm rủi ro replay/token substitution. Nếu đã gửi nonce, client phải **xác minh claim nonce** trong ID token theo hợp đồng OIDC.

**state và nonce không nên bị đánh đồng**:

| Giá trị | Gửi ở đâu? | Kiểm tra khi nào? |
| --- | --- | --- |
| **state** | Authorization request và callback | Khi nhận callback, trước khi xử lý code |
| **code_verifier** | Giữ ở client, gửi token endpoint khi đổi code | Token endpoint so với challenge |
| **code_challenge** | Authorization request | Server lưu/ràng buộc với code |
| **nonce** | OIDC authorization request; phản ánh trong ID token | Khi xác minh ID token theo OIDC |

Không đọc **email/subject** từ callback query rồi coi đó là định danh user. Danh tính phải đến từ một **ID token được xác minh** hoặc một kết quả backend đã xác thực theo thiết kế.

### 6.6. Multi-provider và issuer mix-up

Nếu ứng dụng hỗ trợ nhiều IdP, một callback chỉ có state khớp chưa đủ khi code bị gửi tới **sai token endpoint/issuer**. Pending transaction phải lưu **provider/issuer dự kiến**, các endpoint và client_id được cấu hình; không lấy issuer/token endpoint tùy ý từ tham số callback.

Đối với profile OIDC/OAuth có **issuer identification** trong authorization response hoặc token, hãy kiểm tra theo hợp đồng chống mix-up. ID token cần có validation phù hợp của issuer, audience, signature, expiry và nonce khi dùng; không “decode JWT” rồi tự tin rằng chữ ký hợp lệ.

## 7. Cổng kiểm tra callback: input không đáng tin từ bên ngoài

### 7.1. Xác minh URL trước khi đọc mã

Một callback handler nên kiểm tra:

1. **Scheme** đúng loại redirect dự kiến.
2. **Host, port, path** đúng với redirect đã đăng ký, không so bằng prefix mơ hồ.
3. **User info/fragment/query** theo chính sách được phép, không chấp nhận cấu trúc bất thường.
4. **Tham số bắt buộc** có đúng một giá trị hợp lệ, không rỗng.
5. **state** khớp pending transaction còn hạn, chưa bị hủy/tiêu thụ.
6. **issuer/provider và redirect URI** của giao dịch vẫn đúng.
7. **code hoặc error** xuất hiện đúng cấu trúc mong đợi, không vừa code vừa error theo chính sách.

Ví dụ kiểm tra nguy hiểm:

~~~text
if url.contains("login.example.com"):
    accept()
~~~

URL **https://login.example.com.evil.test/mobile/callback** vẫn chứa chuỗi đó. Cần parse URI và so khớp từng thành phần chính xác theo hợp đồng, không dùng contains/startsWith trên toàn URL.

### 7.2. Query parameters cần xử lý trùng lặp

Một URL có thể chứa:

~~~text
.../callback?code=GOOD&state=A&state=B
~~~

Nếu code ở chỗ đọc lấy state đầu nhưng ở chỗ khác lấy state cuối, có thể xảy ra **parameter pollution** hoặc lựa chọn giao dịch sai. Nên từ chối các trường **code, state, error** bị lặp khi hợp đồng không cho phép.

**Không tự URL-decode nhiều lần**. Các API URI parsing thường đã giải mã query thành phần; decode thêm có thể đổi dữ liệu hoặc gây khác biệt giữa lúc kiểm tra và lúc sử dụng. Kiểm thử Unicode, percent-encoding, dấu cộng trong query và dấu thăng trong fragment.

### 7.3. Cách xử lý callback error

Nếu nhận:

~~~text
error=access_denied&state=...
~~~

trước tiên phải đối chiếu state, rồi mới áp dụng transition **UserCancelled / AuthorizationDenied** theo chính sách. Một URL lỗi có state sai **không có quyền hủy** giao dịch hợp lệ đang chờ.

Không tự retry vòng authorization khi người dùng đã bấm Cancel hoặc provider yêu cầu MFA mà người dùng chưa hoàn tất.

### 7.4. Đừng nhận token bằng URL không có ràng buộc

Một custom deep link do bất cứ app nào gửi được không phải kênh tin cậy chỉ vì nó trông giống callback. Handler chỉ nên nhận một **authorization code một lần** và thực hiện những kiểm tra ở trên; token exchange và session validation là bước riêng.

### 7.5. Hàm phân tích URL ở dạng pseudocode

~~~text
inspectCallback(rawURI):
    parsed = parseURI(rawURI)
    reject nếu parsed lỗi hoặc fragment không được phép

    transaction = pendingAuth.findByState(parsed.query["state"])
    reject nếu state thiếu / lặp / không khớp / quá hạn

    reject nếu parsed.scheme/host/port/path != transaction.redirectURI
    reject nếu issuer/provider khác transaction.expectedProvider
    reject nếu (code và error cùng xuất hiện)
    reject nếu code hoặc error có nhiều giá trị

    nếu error:
        transition transaction -> terminal(error)
        return

    reject nếu code rỗng
    claimAtomically(transaction.id)
    exchangeCode(code, transaction.codeVerifier,
                 transaction.redirectURI, transaction.clientID)
    verifyAndCommitSession()
~~~

**Thứ tự kiểm tra state và redirect có thể thay đổi khi implementation cần chọn pending transaction**, nhưng mọi kiểm tra đều phải hoàn tất **trước side effect**. Nếu nhận callback không hợp lệ, không tự phá pending transaction hợp lệ để tránh bị người khác gây từ chối dịch vụ.

## 8. Android: đăng ký verified App Links cho callback

Android thường nhận redirect HTTPS thông qua **Intent ACTION_VIEW** được định tuyến bằng App Links. Ví dụ tối giản trong AndroidManifest.xml:

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">
    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="login.example.com"
            android:path="/mobile/callback" />
    </intent-filter>
</activity>
~~~

**android:exported="true"** cho phép các Intent từ bên ngoài; do đó Activity trở thành **bề mặt nhận dữ liệu không tin cậy**. Intent filter hẹp theo **scheme, host, path** tốt hơn nhận mọi URL, nhưng vẫn phải kiểm tra URI ở mức code.

### 8.1. Xác minh domain bằng Digital Asset Links

Với App Links, website cần công bố association theo cấu hình Android, thường tại:

~~~text
https://login.example.com/.well-known/assetlinks.json
~~~

Ví dụ cấu trúc:

~~~json
[
  {
    "relation": ["delegate_permission/common.handle_all_urls"],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.fieldinspection",
      "sha256_cert_fingerprints": [
        "REPLACE_WITH_REAL_SIGNING_CERTIFICATE_SHA256_FINGERPRINT"
      ]
    }
  }
]
~~~

Fingerprint trên chỉ là placeholder; production phải dùng **dấu vân tay chứng chỉ ký đúng bản phát hành**. App được ký qua store có thể dùng chứng chỉ ký phân phối khác chứng chỉ upload; cần kiểm tra đúng chữ ký thực trên thiết bị.

Kiểm thử cả bản debug và release theo chính sách association, tránh khai báo linh tinh một loạt fingerprint không được quản lý. **Một association file đúng về cú pháp chưa bảo đảm hệ điều hành đã xác minh thành công**, vì còn phụ thuộc HTTPS, cấu hình, trạng thái user và OS.

### 8.2. Đường dẫn callback nên đủ hẹp

Không khai báo một Intent filter quá rộng như nhận toàn bộ **https://login.example.com/** nếu domain còn chứa link nghiệp vụ, tài liệu hoặc đường dẫn người dùng khác. Nếu mọi link đều đi vào màn hình đăng nhập, người dùng có thể bị đưa sai luồng.

Android có thể thay đổi hành vi xác minh và định tuyến App Links giữa các phiên bản. Trên những phiên bản áp dụng verification, link chưa được xác minh có thể mở trong browser hoặc qua một lựa chọn ứng dụng; cần có **fallback rõ ràng** và kiểm thử phiên bản OS mà app hỗ trợ.

### 8.3. Custom scheme khi provider yêu cầu

Nếu dùng private-use URI scheme, cấu hình Intent filter riêng theo scheme/host/path đã đăng ký; vẫn cần **BROWSABLE** và **exported** khi tiếp nhận ngoài app. Cần hạn chế phạm vi và **state/PKCE validation** vì scheme có thể bị ứng dụng khác giả mạo/đăng ký trùng.

**Không dựa vào việc “intent được giao tới package của tôi” như bằng chứng người gửi là IdP.** Android Intent sender có thể không được ràng buộc với danh tính authorization server theo cách app cần.

## 9. Android: nhận callback ở onCreate và onNewIntent

Một callback có thể:

- Khởi tạo **Activity mới**, được thấy trong **onCreate**.
- Đi vào Activity hiện có và được thấy trong **onNewIntent**, tùy launch mode/task/topology.
- Đến khi app đang background và được đưa foreground.
- Đến khi một màn hình navigation đang mở, không phải màn hình login.

Không chỉ viết handler trong một callback lifecycle duy nhất rồi giả định mọi thiết bị đều đi đúng đường đó.

### 9.1. Bridge Intent sang một coordinator

~~~kotlin
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import android.net.Uri

class MainActivity : ComponentActivity() {
    private val authLinks: AuthCallbackReceiver by lazy {
        // Được cung cấp qua dependency injection trong app thật.
        obtainAuthCallbackReceiver()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        consumeLink(intent)
        // Sau đó dựng Compose/NavHost như cấu hình của dự án.
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        consumeLink(intent)
    }

    private fun consumeLink(incoming: Intent?) {
        if (incoming?.action != Intent.ACTION_VIEW) return
        val uri = incoming.data ?: return
        authLinks.receive(uri.toString())
    }

    private fun obtainAuthCallbackReceiver(): AuthCallbackReceiver {
        error("Cần inject receiver từ ứng dụng thực")
    }
}

interface AuthCallbackReceiver {
    fun receive(rawUri: String)
}
~~~

Đây là **khung tích hợp**, cố ý không chứa repository/SDK thật và không phải một MainActivity hoàn chỉnh có thể chạy ngay. Trong dự án thực cần bảo đảm **receiver sẵn sàng trước khi xử lý**, DI đúng vòng đời, không xóa Intent ngoài ý muốn và không gửi một callback trùng nhiều lần do UI quan sát lại.

**Điểm quan trọng:** cả onCreate và onNewIntent gọi **cùng một callback coordinator**. Coordinator xử lý idempotent theo state/transaction; không tin rằng lifecycle chỉ gọi một lần.

### 9.2. Thứ tự khôi phục pending transaction

Khi Activity khởi động từ redirect sau process death:

~~~text
MainActivity nhận Intent
  -> AuthCallbackReceiver
  -> đọc pending auth store (có thể bất đồng bộ)
  -> xác minh state/redirect/issuer
  -> claim transaction, đổi code và xác minh
  -> cập nhật SessionRepository
  -> router mở đích sau login
~~~

Không yêu cầu màn hình LoginFragment còn sống để nhận callback. Coordinator cần hoạt động được khi app được mở trực tiếp từ Intent.

Nếu pending store không còn hoặc verifier đã hết hạn, **từ chối callback và yêu cầu đăng nhập lại**; không tạo verifier mới để thử đổi một code cũ.

### 9.3. Activity launch mode và back stack

Một số dự án dùng **singleTop** hoặc navigation architecture cụ thể để giảm tạo nhiều Activity, nhưng không có launch mode nào thay thế việc xử lý cả **onCreate** và **onNewIntent**. Cần kiểm thử:

- App bị kill rồi nhận callback.
- App còn ở foreground với một Activity khác.
- App mở bằng notification/deep link trước đó.
- Back sau khi đăng nhập thành công có quay về màn hình Login không phù hợp không.

Không dùng **clearTask/finishAffinity** tùy tiện mỗi lần nhận callback, vì có thể phá dữ liệu đang nhập hoặc lịch sử điều hướng. Session manager xác minh trước, router mới quyết định back stack theo chính sách sản phẩm.

## 10. Android: mở browser an toàn và xử lý ứng dụng ngoài

Trên Android, một lựa chọn phổ biến là dùng **Chrome Custom Tabs hoặc cơ chế external user-agent tương thích** để mở authorization URL, thay vì nhúng form mật khẩu của IdP trong WebView thuộc app.

### 10.1. Khởi chạy Custom Tabs

~~~kotlin
import android.content.Context
import android.net.Uri
import androidx.browser.customtabs.CustomTabsIntent

fun openAuthorizationPage(context: Context, authUrl: Uri) {
    require(authUrl.scheme == "https") {
        "Authorization endpoint phải dùng HTTPS"
    }
    val tabs = CustomTabsIntent.Builder().build()
    tabs.launchUrl(context, authUrl)
}
~~~

Đây là ví dụ tích hợp UI; **androidx.browser** là dependency cần khai báo theo dự án. Phải cấu hình đúng provider/endpoint, tạo state và lưu pending transaction **trước** khi gọi hàm. **Không chèn access token hay password vào authorization URL**.

### 10.2. Không giả định mở browser là bắt đầu một request mà app sở hữu

Người dùng có thể:

- Bấm nút X rồi quay về app.
- Đăng nhập qua MFA trong một ứng dụng khác.
- Bấm Back trong browser.
- Đăng nhập xong nhưng redirect không được hệ điều hành chuyển vào app.
- Mở link redirect bằng một browser hoặc thiết bị khác.

Vì vậy, app cần state **PendingExternalAuthentication** và **timeout/cancel UX**, không hứa callback chắc chắn sẽ xảy ra. Khi user quay về app mà chưa có callback, không tự suy ra đó là login failure hay success; hiển thị trạng thái rõ và cung cấp **Thử lại/Hủy** khi hợp lý.

### 10.3. App-to-app SSO và ứng dụng nhà cung cấp

Một IdP có thể đưa người dùng sang **ứng dụng nhà cung cấp đã cài đặt** thay vì chỉ browser. Cơ chế redirect có thể do SDK của provider quản lý:

- Ưu tiên **SDK tích hợp chính thức** khi có, vì nó xử lý scheme, callback, package/signature policy và fallback theo hợp đồng cụ thể.
- Nếu tự mở một Intent implicit, không tự coi app được chọn là IdP đáng tin chỉ vì có thể xử lý một scheme.
- Không hardcode package/intent action không được provider công bố.
- Nếu app IdP không có sẵn, fallback sang external browser khi provider cho phép.
- Khi callback trả về, vẫn đối chiếu **state, redirect, PKCE** theo giao thức.

Android 11+ có những quy tắc package visibility ảnh hưởng cách query ứng dụng được cài; nhưng **không nhất thiết cần query trước khi mở mọi Intent**. Đừng yêu cầu quyền hoặc khai báo visibility vượt nhu cầu.

## 11. iOS: ASWebAuthenticationSession và callback từ browser

Trên iOS/iPadOS, **ASWebAuthenticationSession** trong AuthenticationServices là lựa chọn quan trọng khi ứng dụng native muốn khởi tạo một phiên đăng nhập qua external user-agent được hệ điều hành hỗ trợ. Framework giúp phối hợp với bối cảnh xác thực, callback và trải nghiệm hệ thống; không bắt người dùng nhập mật khẩu IdP trong một WebView do app tự kiểm soát.

### 11.1. Cấu trúc tích hợp

~~~text
SwiftUI Login screen
   -> LoginCoordinator (@MainActor)
       -> PendingAuthStore: lưu state/verifier trước khi mở
       -> ASWebAuthenticationSession: mở authorization URL
           -> completion callback với URL hoặc Error
       -> CallbackValidator: URI + state + issuer + TTL
       -> OAuth/OIDC client: code exchange + verify
       -> SessionRepository: commit phiên
       -> NavigationCoordinator: điều hướng sau thành công
~~~

**ASWebAuthenticationSession có callback completion riêng**. Nếu session đang sở hữu luồng xác thực, nên để **một coordinator** là nơi duy nhất tiêu thụ callback; không đồng thời đổi code từ completion và từ SwiftUI onOpenURL chỉ vì cả hai đường cùng nhận được dữ liệu.

### 11.2. Ví dụ trình bày phiên xác thực qua scheme

~~~swift
import AuthenticationServices
import UIKit

final class AuthenticationBrowserPresenter:
    NSObject, ASWebAuthenticationPresentationContextProviding {

    private let anchor: ASPresentationAnchor
    private var session: ASWebAuthenticationSession?

    init(anchor: ASPresentationAnchor) {
        self.anchor = anchor
        super.init()
    }

    func start(
        authorizationURL: URL,
        callbackScheme: String,
        onResult: @escaping (URL?, Error?) -> Void
    ) {
        let candidate = ASWebAuthenticationSession(
            url: authorizationURL,
            callbackURLScheme: callbackScheme
        ) { [weak self] callbackURL, error in
            onResult(callbackURL, error)
            self?.session = nil
        }

        candidate.presentationContextProvider = self
        session = candidate
        if !candidate.start() {
            session = nil
            onResult(nil, LoginBrowserError.couldNotStart)
        }
    }

    func presentationAnchor(
        for session: ASWebAuthenticationSession
    ) -> ASPresentationAnchor {
        anchor
    }
}

enum LoginBrowserError: Error {
    case couldNotStart
}
~~~

Đây là **bridge hướng dẫn về cấu trúc**, không phải một client OAuth/OIDC hoàn chỉnh. App thực phải:

- Cung cấp **anchor thuộc scene/window hiện hành**, không đoán tùy ý window đầu tiên của toàn ứng dụng.
- Giữ **presenter/session** sống trong lúc browser xác thực; tránh bị giải phóng khi view re-render.
- Xử lý lỗi khởi động, lỗi callback và hủy đăng nhập theo enum/error API được framework trả về.
- Chuyển kết quả completion về **actor/coordinator** thích hợp để cập nhật SwiftUI.
- Đăng ký và sử dụng redirect scheme/HTTPS callback theo khả năng **API và phiên bản iOS thực sự hỗ trợ**.
- Chỉ chuyển SignedIn khi token exchange và session validation thành công.

**callbackScheme** trong ví dụ là scheme cho trường hợp **private-use URI callback**. Những API ASWebAuthenticationSession mới hơn có thể hỗ trợ những cách mô tả callback HTTPS khác nhau theo phiên bản hệ điều hành; không dùng snippet này để khẳng định mọi kiểu Universal Link đều tương thích với tham số callbackURLScheme trên mọi bản iOS.

### 11.3. Người dùng hủy browser không phải lỗi hệ thống

Nếu người dùng đóng phiên xác thực, coordinator cần:

1. Nhận kết quả cancellation từ framework.
2. Đánh dấu pending transaction hủy hoặc hết hiệu lực theo chính sách.
3. Giữ phiên cũ nếu ứng dụng đang **reauthenticate/link account** và policy không yêu cầu xóa phiên.
4. Trả UI về trạng thái cho phép thử lại mà **không tự loop authorization**.

Nếu browser session chỉ được khởi tạo khi có tương tác của người dùng theo yêu cầu hệ thống, không cố mở lại nó tự động sau cancellation trong vòng lặp.

### 11.4. Ephemeral browser session và SSO

Một số API cho phép ứng dụng **yêu cầu phiên browser ngắn hạn/ephemeral**, ảnh hưởng cách dùng cookie/shared authentication state tùy hệ điều hành và người dùng. Đây là quyết định UX và bảo mật:

- Ephemeral có thể giảm việc dùng lại cookie/SSO.
- Một tổ chức có SSO có thể muốn dùng phiên đăng nhập hệ thống phù hợp.
- Không coi ephemeral là cách “xóa tất cả phiên IdP” hoặc bảo đảm không có state trên toàn thiết bị.
- Quyết định theo chính sách sản phẩm/IdP và kiểm thử với cơ chế MFA, managed device, trình duyệt/OS mục tiêu.

## 12. iOS: Universal Links, URL schemes và vòng đời scene

Nếu ứng dụng trực tiếp nhận HTTPS Universal Link hoặc custom URL scheme, cần khai báo route và nối với callback coordinator.

### 12.1. Associated Domains cho Universal Links

Ứng dụng khai báo entitlement **Associated Domains** với domain cho phép, ví dụ:

~~~text
applinks:login.example.com
~~~

Website công bố **apple-app-site-association** (AASA) qua HTTPS tại vị trí và định dạng được Apple hỗ trợ, thường dưới:

~~~text
https://login.example.com/.well-known/apple-app-site-association
~~~

Ví dụ cấu trúc khái niệm:

~~~json
{
  "applinks": {
    "details": [
      {
        "appIDs": ["ABCDE12345.com.example.fieldinspection"],
        "components": [
          { "/": "/mobile/callback" }
        ]
      }
    ]
  }
}
~~~

**ABCDE12345** là placeholder cho App ID prefix/team identifier theo cấu hình thật. Association file phải được phục vụ đúng MIME/HTTPS và các yêu cầu của hệ điều hành; không tự coi JSON có cú pháp đúng là chắc chắn link đã được hệ điều hành xác minh.

Nên giới hạn path callback hợp lý thay vì gán mọi URL trong domain cho app. Nếu có login trên web, không để redirect fallback vô tình hiển thị authorization code hoặc token ở trang công khai.

### 12.2. SwiftUI onOpenURL và onContinueUserActivity

Ví dụ ở tầng SwiftUI:

~~~swift
import SwiftUI

struct RootView: View {
    let callbackRouter: AuthCallbackRouting

    var body: some View {
        AppHomeView()
            .onOpenURL { url in
                callbackRouter.receive(url)
            }
            .onContinueUserActivity(
                NSUserActivityTypeBrowsingWeb
            ) { activity in
                guard let url = activity.webpageURL else { return }
                callbackRouter.receive(url)
            }
    }
}

protocol AuthCallbackRouting {
    func receive(_ url: URL)
}
~~~

**AppHomeView** là placeholder cho root view thực; callbackRouter phải được cung cấp theo ownership phù hợp. Một app có thể dùng **AppDelegate/SceneDelegate** thay cho một phần các modifier này, tùy cấu trúc UIKit/SwiftUI.

**Không giả định onOpenURL hoặc onContinueUserActivity luôn được gọi giống nhau ở mọi iOS version và mọi route.** Custom scheme, Universal Link, open từ Safari, app-to-app và callback do ASWebAuthenticationSession sở hữu có thể đi qua các đường khác nhau. Điều quan trọng là **nối tất cả đường được chọn vào cùng một validator/coordinator** và chống tiêu thụ hai lần.

### 12.3. Với UIKit/SceneDelegate

Các đường vào thường gặp tùy cấu trúc app:

- **application(_:open:options:)** ở cấu hình AppDelegate phù hợp.
- **scene(_:openURLContexts:)** cho URL context ở scene.
- **scene(_:continue:)** cho user activity như Universal Link.
- **scene(_:willConnectTo:options:)** để xử lý URL/user activity đi kèm lúc tạo scene mới.

Đừng chỉ xử lý **scene(_:openURLContexts:)** khi app đang chạy mà bỏ qua trường hợp **cold launch**. Ngược lại, cũng không tự xử lý lại cùng URI khi scene vừa connect rồi callback tiếp tục tới.

### 12.4. User chọn mở link ở browser thay vì app

Universal Links chịu tác động từ hành vi người dùng, tình trạng association/OS và ngữ cảnh mở link. Ví dụ, cùng một domain có thể được browser giữ lại trong một số tình huống. Với callback xác thực:

- Provider/SDK phải có **redirect strategy và fallback** được hỗ trợ.
- Nếu link không quay về app, có thể hiển thị hướng dẫn “Quay lại ứng dụng để thử lại” hoặc quy trình restart an toàn; không yêu cầu người dùng copy code.
- Khi callback chưa tới, session vẫn Pending cho đến khi hết hạn/hủy.
- Không tự coi người dùng bấm Back trong Safari là đã đăng nhập.

### 12.5. Multiple scenes trên iPad

Nếu hai scene của cùng app cùng tồn tại:

~~~text
Scene A: đăng nhập cho workspace tổ chức A
Scene B: đang xem bản nháp của workspace tổ chức B
~~~

Callback có thể được chuyển tới scene theo hành vi hệ điều hành, không phải scene mà lập trình viên dự đoán. Auth coordinator cần tra **transaction ID/state** và xác định **destination/scene context** theo policy.

Đừng dùng singleton Boolean **showLoginSuccess** khiến callback của scene A tự đăng nhập/điều hướng sai scene B. Nhưng cũng không để hai scene duy trì **hai bản token/session chung không có điều phối**, gây refresh race hoặc rò dữ liệu giữa tài khoản.

### 12.6. App-to-app với ứng dụng bên ngoài

Nếu iOS IdP SDK chuyển sang ứng dụng xác thực khác:

- Dùng SDK/hợp đồng của provider về custom scheme, callback và entitlement cần thiết.
- Không tự tin vào một URL ngoài app chỉ vì có cùng scheme.
- Với openURL/canOpenURL, chỉ khai báo schemes cần thiết theo API/chính sách, tránh probe ứng dụng đã cài không liên quan.
- Người dùng có thể không cài app IdP; cung cấp fallback được provider hỗ trợ.
- Nếu IdP yêu cầu **device compliance/MFA**, callback chưa chắc đồng nghĩa điều kiện truy cập tất cả API đã được thỏa.

## 13. Phân tách auth callback với deep link nghiệp vụ

Ứng dụng Field Inspection còn có deep link mở phiếu, thông báo và ảnh. Nếu dùng chung một dispatcher nhưng thiếu phân vùng, một link giả dạng login có thể làm thay đổi navigation hoặc session.

### 13.1. Router hai tầng

~~~mermaid
flowchart TD
    OS["Android Intent / iOS URL-UserActivity / Browser completion"] --> URI["URI parser"]
    URI --> ROUTE{"Chính xác route nào?"}
    ROUTE -->|/mobile/callback| AUTH["AuthCallbackCoordinator"]
    ROUTE -->|/inspection/{id}| BUSINESS["BusinessDeepLinkRouter"]
    ROUTE -->|Không nhận biết| REJECT["Reject/ignore"]
    AUTH --> VERIFY["Verify pending state + redirect + issuer"]
    VERIFY --> EXCHANGE["Exchange code + verify session"]
    EXCHANGE --> SESSION["Session repository"]
    BUSINESS --> ACCESS{"SignedIn và có quyền với phiếu?"}
    ACCESS -->|Có| OPEN["Open business destination"]
    ACCESS -->|Không| HOLD["Chờ login hoặc từ chối truy cập"]
    SESSION --> ACCESS
~~~

**Routing đến màn hình phiếu không tự cấp quyền**. Ngay cả khi deep link đến từ Verified App Link, ứng dụng vẫn cần kiểm tra session và quyền truy cập dữ liệu trên backend.

### 13.2. Lưu pending deep link qua đăng nhập

Ví dụ người dùng chạm thông báo mở **EQ-204** khi chưa có phiên:

1. Business router nhận URI và xác định **pending destination = inspection/EQ-204**.
2. App yêu cầu đăng nhập và tạo auth transaction riêng.
3. Callback hợp lệ dẫn tới session đã xác minh.
4. App xác định user có quyền xem EQ-204 không.
5. Chỉ lúc đó mới mở chi tiết.

Không lấy đích điều hướng tùy ý từ query của callback đăng nhập mà không có validation. Nếu có tham số **returnTo**, lưu dưới dạng **destination nội bộ được allowlist**, không tạo open redirect đưa token/code sang domain khác.

### 13.3. Deep link trong lúc đang chỉnh bản nháp

Nếu kỹ thuật viên đang nhập dở và nhận callback/login renewal/deep link, router cần giữ hoặc bảo vệ **dirty state** của editor. Nhận callback không được tự gọi **finishAffinity/replaceRoot** rồi xóa bản nháp chưa lưu. Mốc lưu local, back/exit guard và thay đổi tài khoản phải phối hợp.

## 14. Lớp xử lý callback có thể kiểm thử độc lập

Không nên nhét toàn bộ parse URL, state lookup, token exchange, UI navigation vào một callback trong MainActivity hoặc SwiftUI View. Một kiến trúc rõ hơn:

~~~text
Platform Entry Point
    |
    v
AuthCallbackRouter (chỉ phân vùng route)
    |
    v
CallbackValidator (URI + state + issuer + TTL)
    |
    v
PendingAuthStore (transaction/claim/consume)
    |
    v
OAuth/OIDC client hoặc SDK (code exchange)
    |
    v
SessionRepository (token/session validation + commit)
    |
    v
UI Session State + Navigation effect một lần
~~~

### 14.1. Các kiểu dữ liệu cho callback

~~~kotlin
data class PendingAuth(
    val transactionId: String,
    val expectedState: String,
    val expectedRedirectUri: String,
    val expectedIssuer: String,
    val clientId: String,
    val createdAtMs: Long,
    val expiresAtMs: Long,
    val status: PendingStatus
)

enum class PendingStatus {
    WAITING, PROCESSING, CONSUMED, CANCELLED, EXPIRED
}

sealed interface CallbackCheck {
    data class Accepted(
        val transactionId: String,
        val authorizationCode: String
    ) : CallbackCheck

    data class ProviderRejected(
        val transactionId: String,
        val errorCode: String
    ) : CallbackCheck

    data class Invalid(val category: String) : CallbackCheck
}
~~~

**PendingAuth ở ví dụ không chứa code_verifier** để tránh vô tình dùng một data class lưu vào UI state. Repository cần lưu verifier riêng trong cơ chế bảo vệ và liên kết bằng transactionId. Tên field/enum phục vụ dạy kiến trúc, không được xem là schema bắt buộc cho SDK.

### 14.2. Kotlin: parse tham số nghiêm ngặt ở tầng URI

~~~kotlin
import android.net.Uri

data class RawOAuthResponse(
    val state: String,
    val code: String?,
    val error: String?
)

fun parseOAuthQuery(url: Uri): RawOAuthResponse? {
    if (!url.isHierarchical || url.fragment != null) return null

    val states = url.getQueryParameters("state")
    val codes = url.getQueryParameters("code")
    val errors = url.getQueryParameters("error")

    if (states.size != 1 || states.single().isBlank()) return null
    if (codes.size > 1 || errors.size > 1) return null
    if (codes.isNotEmpty() == errors.isNotEmpty()) return null

    val code = codes.singleOrNull()
    val error = errors.singleOrNull()
    if (code?.isBlank() == true || error?.isBlank() == true) return null

    return RawOAuthResponse(
        state = states.single(),
        code = code,
        error = error
    )
}
~~~

Hàm này **chỉ parse query**, chưa là xác thực callback. Caller vẫn phải kiểm tra exact redirect scheme/host/path/port, state pending, transaction TTL/claim, issuer, method/response mode và các tham số bổ sung của provider.

Nếu hợp đồng yêu cầu **iss** hoặc response parameter khác, phải parse và xác minh theo hợp đồng, không coi việc code/state có đủ là đã xong.

### 14.3. Swift: parse URLComponents và từ chối tham số lặp

~~~swift
import Foundation

struct OAuthQueryResponse {
    let state: String
    let code: String?
    let error: String?
}

func parseOAuthQuery(_ url: URL) -> OAuthQueryResponse? {
    guard let parts = URLComponents(
        url: url,
        resolvingAgainstBaseURL: false
    ),
    parts.fragment == nil,
    let items = parts.queryItems else { return nil }

    let stateItems = items.filter { $0.name == "state" }
    let codeItems = items.filter { $0.name == "code" }
    let errorItems = items.filter { $0.name == "error" }

    guard stateItems.count == 1,
          let state = stateItems[0].value,
          !state.isEmpty,
          codeItems.count <= 1,
          errorItems.count <= 1,
          (codeItems.count == 1) != (errorItems.count == 1) else {
        return nil
    }

    let code = codeItems.first?.value
    let error = errorItems.first?.value
    if codeItems.count == 1 && (code == nil || code!.isEmpty) {
        return nil
    }
    if errorItems.count == 1 && (error == nil || error!.isEmpty) {
        return nil
    }
    return OAuthQueryResponse(
        state: state,
        code: code,
        error: error
    )
}
~~~

Hàm **đếm tất cả occurrence trước khi đọc value**, nên không bỏ sót tham số trùng có value rỗng. Đây vẫn chỉ là **query parser**; cần kiểm thử URL encoding/malformed components, URL shape và hợp đồng response mode. Parser chưa xác minh redirect, pending state, issuer hay token.

### 14.4. Validator không được tiết lộ bí mật qua lỗi

Không trả thẳng raw callback URL vào UI hoặc logger khi validate thất bại. Một error taxonomy phù hợp có thể là:

~~~text
MALFORMED_REDIRECT
UNEXPECTED_REDIRECT
MISSING_OR_DUPLICATE_STATE
UNKNOWN_OR_EXPIRED_TRANSACTION
DUPLICATE_CALLBACK
PROVIDER_DENIED
TOKEN_EXCHANGE_FAILED
INVALID_SESSION
ISSUER_MISMATCH
~~~

Mỗi error code giúp thống kê và hiển thị thông báo phù hợp mà không lộ authorization code/verifier.

## 15. Callback trùng, callback đến muộn và những lần đăng nhập chồng lấn

Callback có thể xuất hiện hai lần do **onCreate + onNewIntent**, hai observer cùng nhận link, ASWebAuthenticationSession và app URL delegate đều xử lý hoặc người dùng cố mở lại URL. Không nên dựa vào việc browser hay OS “chỉ gửi đúng một lần”.

### 15.1. Claim transaction một lần

Một coordinator có thể dùng cơ chế trạng thái:

~~~text
WAITING
  -> atomically claim -> PROCESSING
  -> exchange/verify -> CONSUMED + session commit

WAITING -> CANCELLED / EXPIRED / SUPERSEDED

PROCESSING + callback duplicate:
  -> không exchange lần nữa

CONSUMED + callback duplicate:
  -> reject hoặc ignore có kiểm soát
~~~

**Claim phải nguyên tử trong phạm vi có thể có nhiều entry point cùng lúc.** Nếu hệ thống có multi-process/extension hoặc store trên database, một mutex trong ViewModel chưa đủ; cần transaction/unique constraint hoặc cơ chế bảo vệ cùng phạm vi.

### 15.2. Những dữ liệu tối thiểu của pending transaction

| Field | Ý nghĩa |
| --- | --- |
| **transactionID** | Định danh nội bộ của một lần khởi tạo login |
| **state** | Giá trị chống callback không tương quan |
| **issuer/providerID** | Ngăn nhầm token endpoint giữa các IdP |
| **clientID** | Client đã đăng ký với IdP |
| **redirectURI** | URI chính xác đã gửi trong authorization request |
| **codeVerifier** | Dùng cho PKCE token exchange |
| **nonce** | Dùng cho kiểm tra ID token OIDC khi yêu cầu |
| **startedAt/expiresAt** | Giới hạn vòng đời login |
| **phase/consumed** | Tránh xử lý callback hai lần |
| **intendedAccount/tenant** | Chống chuyển nhầm tài khoản/tenant khi policy cần |
| **pendingNavigation** | Chỉ mở destination được phép sau khi session hợp lệ |

Không lưu toàn bộ transaction trong một **deep link query hoặc route argument công khai**. Các trường nhạy cảm cần cơ chế bảo vệ storage và lifetime thích hợp.

### 15.3. A, B và callback A đến sau

~~~text
t0: StartLogin A, state=A1, verifier=V1
t1: Người dùng hủy hoặc chuyển provider
t2: StartLogin B, state=B2, verifier=V2
t3: Callback A1 đến sau
t4: Callback B2 đến
~~~

Nếu chính sách là **chỉ một lần login active**, A phải được đánh dấu **Superseded** khi B bắt đầu. Callback A1 bị từ chối, **không** hủy/đăng nhập thay B và không lấy verifier V2 để đổi code A1.

Nếu cho phép nhiều transaction song song, cần map bằng **state → transaction** và context riêng từng lần; UI/scene nào được phép áp kết quả phải được định nghĩa. Không chọn “callback mới nhất” chỉ bằng timestamp hoặc thứ tự thread.

### 15.4. Callback lặp không phải lý do đổi authorization code hai lần

Authorization code thông thường **one-time use**. Nếu exchange đã diễn ra, lần gọi thứ hai có thể trả **invalid_grant** và gây rối state dù lần đầu đang thành công. Vì vậy:

1. Claim một lần.
2. Thực hiện code exchange đúng một luồng.
3. Ghi nhận receipt/phase.
4. Không để observer UI tạo một exchange khác khi state được render lại.
5. Nếu exchange timeout hoặc process chết, **không mặc định phát lại cùng code**; áp chính sách đối soát/khởi động authorization mới.

### 15.5. Ràng buộc callback với phiên hiện hành

Một app đang đăng nhập tài khoản **Team A** có thể mở login để bổ sung MFA, rồi callback đến từ **Team B**. Phải kiểm tra identity/tenant/scopes sau xác thực. Không coi bất kỳ ID token hợp lệ nào từ cùng issuer đều được quyền thay thế session hiện tại mà không có quy tắc chuyển tài khoản và xử lý dữ liệu cục bộ.

## 16. Đổi authorization code, xác minh token và tạo phiên

Callback chứa code/state mới là **đầu vào của bước xác thực tiếp theo**, không phải kết quả cuối.

### 16.1. Những trường thường có trong token request

~~~http
POST /oauth/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=ONE_TIME_CODE&
redirect_uri=REGISTERED_REDIRECT_URI&
client_id=PUBLIC_CLIENT_ID&
code_verifier=ORIGINAL_CODE_VERIFIER
~~~

Ví dụ này đã xuống dòng cho dễ đọc. Token endpoint/contract xác định chính xác những trường bắt buộc; app phải gửi qua **HTTPS**, không cố đưa verifier vào redirect hoặc query của link ngoài app.

Với public native client, **client secret nhúng trong binary không thể coi là bí mật**, vì có thể bị trích xuất. Nếu nhà cung cấp đòi một secret thực sự, cần đánh giá mô hình **backend-for-frontend (BFF)** hoặc thành phần server bảo vệ secret thay vì lưu trong app.

### 16.2. Ai sở hữu token: app hay backend?

Hai mô hình thường gặp:

| Mô hình | Mobile client giữ gì? | Lưu ý |
| --- | --- | --- |
| **Native OAuth/OIDC client** | Token được cấp cho native client theo policy | Cần lưu token an toàn, refresh/rotation và ràng buộc session |
| **Backend/BFF-mediated login** | App giữ session credential do backend thiết kế; backend làm phần exchange/token custody thích hợp | Cần session binding, bảo vệ CSRF/redirect và xác thực backend; không tự gửi code/verifier vào endpoint bất kỳ |

Không có mô hình nào loại bỏ việc kiểm tra **state/PKCE/redirect**. Nếu backend làm code exchange, phải giữ đúng mối liên hệ transaction và bảo vệ đường chuyển code/verifier theo thiết kế; không biến backend thành một endpoint đổi code không yêu cầu chứng minh giao dịch.

### 16.3. OIDC ID token cần validation

Khi app dựa vào ID token để xác định người dùng, cần xác minh các yêu cầu phù hợp với giao thức, bao gồm:

- **Chữ ký** và thuật toán được chấp nhận theo issuer; không tin header alg tùy ý.
- **Issuer (iss)** khớp issuer mong đợi.
- **Audience (aud)** có chứa client_id được phép; xử lý những claim liên quan authorized party theo profile.
- **Expiration (exp)** và các ràng buộc thời gian phù hợp.
- **Nonce** nếu đã gửi và giao thức yêu cầu.
- **Subject (sub)** cùng context provider; không mặc định email là định danh bất biến.
- Các ràng buộc bổ sung theo provider, ví dụ acr/amr/auth_time khi sản phẩm cần xác thực mạnh.

**Giải mã base64 một JWT không phải kiểm tra chữ ký.** Nên sử dụng SDK OIDC uy tín hoặc backend đã có cơ chế validation hoàn chỉnh, cùng chính sách lấy/cập nhật khóa tin cậy qua metadata/JWKS.

### 16.4. Access token dành cho resource server

Access token có scope/audience dành cho tài nguyên cụ thể. App không nên dùng access token của **API A** để gọi **API B** ngoài hợp đồng. Backend resource server mới là nơi kiểm tra token, quyền, audience, expiration và entitlement thực tế.

**Authentication thành công không tự cấp mọi quyền nghiệp vụ**. Một kỹ thuật viên có phiên hợp lệ nhưng vẫn có thể bị từ chối xem phiếu của tổ chức khác.

### 16.5. Sau exchange: ghi phiên trước, điều hướng sau

~~~mermaid
flowchart TD
    CALLBACK["Callback code + state đã qua validate"] --> EX["Exchange code với PKCE"]
    EX --> OK{"Kết quả token/session hợp lệ?"}
    OK -->|Không| ERROR["Giữ SignedOut/NeedsAuth, báo lỗi"]
    OK -->|Có| ID["Verify account + issuer + tenant + claims"]
    ID --> INTENDED{"Đúng account/policy?"}
    INTENDED -->|Không| REJECT["Không tự thay session; xác nhận/chặn theo policy"]
    INTENDED -->|Có| STORE["Commit session qua secure storage"]
    STORE --> COMMIT{"Ghi phiên thành công?"}
    COMMIT -->|Không| ERROR
    COMMIT -->|Có| NAV["Cập nhật UI SignedIn + navigate một lần"]
~~~

Nếu secure storage thất bại hoặc token validation thất bại, không công bố “Đã đăng nhập” chỉ vì token endpoint trả 200. Với mô hình chỉ giữ token trong RAM, hợp đồng phiên khác; app vẫn phải thể hiện đúng trạng thái có thể duy trì.

## 17. Lưu phiên trên Android và iOS

### 17.1. Lưu gì, ở đâu?

| Loại dữ liệu | Nguy cơ | Hướng bảo vệ |
| --- | --- | --- |
| **Access token** | Bị dùng gọi API trong thời hạn hiệu lực | Giới hạn scope/lifetime; lưu nơi được bảo vệ theo threat model |
| **Refresh token** | Có thể duy trì phiên dài | Bảo vệ nghiêm ngặt; hỗ trợ rotation/revocation |
| **PKCE verifier** | Có thể dùng đổi code còn hiệu lực | Pending store ngắn hạn, xóa khi hoàn tất/hết hạn |
| **state/nonce** | Cho phép liên kết/đối chiếu giao dịch | Không log, TTL ngắn, chống replay |
| **Account metadata** | Có thể tiết lộ danh tính/tenant | App sandbox, giới hạn logging/backup |
| **UI isLoggedIn** | Chỉ là biểu diễn | Dẫn xuất từ session repository đã xác minh |

### 17.2. Android: Keystore và storage có kiểm soát

Trên Android, **Android Keystore** có thể quản lý khóa mật mã với khả năng bảo vệ tùy thiết bị/OS. App cần thiết kế cơ chế lưu bí mật phù hợp (mã hóa at rest, quản lý khóa, bảo vệ backup/restore, user authentication khi cần). **Keystore không phải một kho tự động nhận và lưu mọi chuỗi token**; thường nó bảo vệ key được dùng bởi lớp lưu trữ.

Không:

- Lưu refresh token dạng plain text trong SharedPreferences chỉ để dễ triển khai.
- Đưa token vào **Intent extras, SavedStateHandle/Bundle, navigation route** hoặc clipboard.
- Log **Authorization: Bearer ...** trong OkHttp/Retrofit interceptor ở production.
- Giữ token cố định trong source code hoặc resource app.
- Giả định key có thể giải mã bình thường sau khi dữ liệu được restore sang thiết bị khác; cần xử lý key không còn tương ứng.

Tính khả dụng của các thư viện mã hóa Android có thể thay đổi theo phiên bản SDK/dependency; hãy chọn API được duy trì và kiểm tra threat model thay vì dựa vào một package tên quen thuộc mà không xác minh trạng thái hỗ trợ.

### 17.3. iOS: Keychain và quyền truy cập

Trên iOS/iPadOS, **Keychain Services** là nơi thường được cân nhắc để lưu credential bí mật; lựa chọn accessibility class, access group và policy chia sẻ phải phù hợp với việc app chạy nền và yêu cầu bảo mật.

Không:

- Lưu refresh token trong **UserDefaults** dạng plain text.
- Đưa token vào **SwiftUI @AppStorage** như một preference bình thường.
- In token vào console hoặc crash report.
- Coi việc bật Face ID/Touch ID là tự động bảo vệ mọi token nếu Keychain item chưa có cấu hình thích hợp.
- Chia sẻ Keychain access group giữa extension/app không cần thiết.

Khi user xóa app/cài lại, hành vi Keychain có thể khác user defaults/database theo cấu hình/OS; không dựa vào giả định “reinstall chắc chắn xóa mọi credential” làm cơ chế logout hoặc chống account mismatch. Phải kiểm tra trạng thái phiên với server và chính sách ứng dụng.

### 17.4. Refresh token rotation và single-flight

Nhiều API requests có thể cùng nhận 401. Nếu mỗi request tự làm refresh, một IdP sử dụng **refresh token rotation** có thể vô hiệu hóa các token đang cạnh tranh:

~~~text
API A -> 401
API B -> 401
API C -> 401

Auth owner:
  -> chỉ một refresh đang chạy
  -> các request khác đợi kết quả
  -> ghi token mới vào secure store
  -> replay những request được phép, đúng budget
~~~

Nên dùng **single-flight auth refresh** với một owner phù hợp (actor/Mutex/serialized repository), giới hạn attempts và handling khi token bị thu hồi. Refresh thành công **không cấp quyền tự replay một POST không idempotent** khi outcome của request cũ chưa rõ.

### 17.5. Session không đồng nghĩa trạng thái token chưa hết hạn

Một phiên hợp lệ có thể:

- Có access token còn hiệu lực nhưng account bị khóa server-side.
- Cần MFA/step-up cho một hành động nhạy cảm.
- Có refresh token không còn dùng được.
- Bị thay đổi role/tenant sau khi đã đăng nhập.

App cần phân biệt **SignedIn**, **Refreshing**, **NeedsAuth**, **AccessDenied**, **SessionExpired** và kiểm tra quyền trên backend. UI badge “Đã đăng nhập” không được coi là authorization decision.

## 18. Vòng đời ứng dụng: browser quay lại, background và process death

### 18.1. Không đặt toàn bộ logic ở một callback cuối vòng đời

Android có thể tạo lại Activity khi cấu hình thay đổi, chuyển task, hoặc process bị hệ điều hành kết thúc. iOS có thể suspend/terminate scene và application, đặc biệt khi người dùng đang ở browser hoặc ứng dụng IdP.

**Không có callback onDestroy/applicationWillTerminate nào được bảo đảm trước mọi lần process death** để app kịp lưu state tạm. Vì vậy:

- Lưu pending transaction theo policy **trước khi mở browser**.
- Chỉ dựa vào callback URI và pending store sau khi app mở lại.
- Nếu không thể khôi phục verifier/transaction, **hủy an toàn và đăng nhập lại**.
- Không tự tạo isLoggedIn=true để tránh người dùng đăng nhập lại.

### 18.2. Những trạng thái khôi phục

| Khi quay lại | Hành động phù hợp |
| --- | --- |
| App còn sống, session browser hoàn tất | Nhận URL qua owner đã cấu hình, validate, exchange |
| Activity recreation nhưng store còn | Đọc pending và xử lý cùng transaction |
| Process bị kill, pending store bền vững còn hợp lệ | Tiếp tục theo policy, kiểm tra TTL/consumed trước exchange |
| Process bị kill, pending không còn | Từ chối callback, yêu cầu bắt đầu login mới |
| Browser bị đóng, không callback | Cho user cancel/retry; không tự giả SignedIn |
| Callback tới sau TTL | Reject, có thể báo session đăng nhập đã hết hạn |
| Callback tới khi app đã đăng xuất hoặc đổi account | Kiểm tra transaction có còn được phép áp vào session hiện tại |
| Callback tới hai lần | Claim/deduplicate, không đổi code lặp |

### 18.3. TTL không chỉ để dọn dữ liệu

Một pending transaction không nên chờ vô thời hạn. TTL phải phù hợp với:

- Thời gian thường cần cho MFA/SSO.
- Hợp đồng validity của authorization code và provider.
- UX khi người dùng chuyển ứng dụng.
- Rủi ro của state/verifier còn tồn tại lâu.

**Không mặc định một TTL cố định cho mọi provider**. Ví dụ 5 phút có thể quá ngắn cho MFA trong một tổ chức; 24 giờ có thể quá dài cho transaction chứa verifier. Hãy định nghĩa theo chính sách và kiểm thử.

### 18.4. Đăng nhập lại sau một lỗi không rõ

Nếu token exchange bị timeout, có thể code đã được sử dụng ở server nhưng client không nhận response. Không tự replay vô hạn cùng code vì authorization codes có hợp đồng một lần. Khi không có cơ chế phục hồi phiên an toàn, nên kết thúc transaction và cho người dùng bắt đầu authorization mới.

Nếu hệ thống dùng backend-mediated session có endpoint đối soát, app chỉ sử dụng endpoint **đã được thiết kế cho việc này**, không tự gửi authorization code tới một URL ngoài allowlist.

### 18.5. Pending route không được lưu secrets

Sau app restart, có thể cần nhớ người dùng định mở **EQ-204** trước khi login. Lưu destination nội bộ ở dạng ID/route được allowlist, không gắn authorization code, access token, code_verifier hay URL đầy đủ vào navigation back stack.

## 19. Đăng xuất, chuyển tài khoản và dữ liệu ngoại tuyến

### 19.1. Đăng xuất có ít nhất ba phạm vi

| Hành động | Mục đích | Không bảo đảm |
| --- | --- | --- |
| **Local sign-out** | Xóa/bất hoạt session của app, khóa giao diện riêng tư | IdP browser session đã đăng xuất |
| **Revoke credentials** | Yêu cầu issuer vô hiệu hóa token theo API/policy | Mọi thiết bị đã bị đăng xuất ngay lập tức |
| **Federated logout** | Kết thúc phiên tại IdP và/hoặc những relying parties theo protocol | Có thể thực hiện chỉ bằng cách xóa token local |

Một nút “Đăng xuất” cần được thiết kế theo yêu cầu sản phẩm. Nếu chỉ xóa token local, người dùng có thể bấm đăng nhập lại và được SSO không cần nhập mật khẩu do browser/IdP vẫn có session. Điều này không nhất thiết là lỗi; phải giải thích đúng và dùng luồng logout của provider nếu tổ chức yêu cầu.

### 19.2. Logout trong lúc callback đang về

~~~text
t0: Login attempt A bắt đầu
t1: Browser đang chờ MFA
t2: User mở app và chọn Đăng xuất / Đổi tài khoản
t3: Callback của A đến muộn
~~~

Nếu app chấp nhận callback A ở t3, người dùng vừa đăng xuất lại bị đăng nhập vào A. Cần:

- Khi logout/chuyển account, **hủy hoặc vô hiệu hóa pending transactions** liên quan.
- Gắn callback với auth generation/session context đã khởi tạo.
- Không commit session khi generation/context không còn hợp lệ.
- Đảm bảo cancellation và token exchange callback đến muộn không tự viết lại session.

### 19.3. Bản nháp ngoại tuyến không thuộc session một cách tùy tiện

Phiếu kiểm tra đã lưu local có thể chứa dữ liệu khách hàng. Khi logout hoặc chuyển tài khoản:

- Chặn UI của tài khoản cũ khỏi đọc nhầm bản nháp của tài khoản mới.
- Quyết định **giữ bản nháp có mã hóa**, xóa theo retention policy hoặc yêu cầu đồng bộ trước, tùy hợp đồng dữ liệu.
- Không xóa outbox đang chờ chỉ vì spinner login biến mất, trừ khi có chính sách được xác định rõ.
- Nếu token bị thu hồi, outbox có thể chuyển **NeedsAuth** thay vì thử lại mãi bằng credential cũ.
- Sau khi đăng nhập tài khoản khác, không tự gửi dữ liệu cũ bằng token tài khoản mới.

Với thiết bị dùng chung, **dữ liệu đã lưu phải được ràng buộc account/tenant**, không chỉ gắn một Boolean isLoggedIn cho toàn bộ database.

### 19.4. Trạng thái offline và hạn dùng quyền

Khi thiết bị mất mạng, ứng dụng có thể vẫn cho xem/nhập bản nháp local theo **offline access policy**. Nhưng không thể từ đó suy ra token còn hợp lệ ở server hoặc role chưa bị thay đổi.

Ví dụ các trạng thái:

~~~text
SignedInOnline        -> Có phiên và server kiểm tra được
OfflineLimitedAccess  -> Sử dụng local theo policy, chưa xác minh server mới
NeedsReauthentication -> Không được tiếp tục API có bảo vệ
SignedOut             -> Không có phiên local được chấp nhận
~~~

Một callback OAuth bị mất khi đang offline không thể được “xác thực cục bộ” chỉ nhờ state và PKCE: app vẫn cần hoàn tất exchange/verification qua endpoint được thiết kế. Nếu login chưa hoàn tất, cho người dùng **thử lại khi có mạng**; không bật quyền truy cập nhạy cảm như thể đã xác thực.

### 19.5. Thiết kế hủy pending trước khi thay account

Giả sử app dùng account A, người dùng chọn “Chuyển sang account B”:

1. Xác định tác vụ và bản nháp chưa lưu của A.
2. Dừng/đóng các request token refresh của A theo policy.
3. Tạo auth transaction mới cho B với state/verifier riêng.
4. Khi callback B hợp lệ, xác minh account/tenant B.
5. Quyết định commit session B một cách có kiểm soát; cập nhật cache/outbox theo đúng account.
6. Không để callback/refresh result A đến muộn ghi đè token B.

**Đăng nhập thành công bằng IdP không tự có nghĩa được quyền gửi những phiếu đang PendingSync của một tài khoản khác.**

## 20. Mô hình đe dọa khi nhận callback từ bên ngoài

Một callback đi qua **browser, Android intent resolver, iOS URL dispatch, provider app và hệ thống mạng**, nên cần đánh giá nhiều đường dữ liệu không tin cậy. Bảng dưới đây tập trung vào rủi ro thực tiễn thay vì chỉ xem xét một lỗi parse URL.

| Rủi ro | Cách lỗi có thể xuất hiện | Biện pháp thiết kế |
| --- | --- | --- |
| **Login CSRF / unsolicited callback** | App nhận code/state chưa từng khởi tạo | State ngẫu nhiên, pending transaction và TTL |
| **Authorization code interception** | App khác giành custom scheme | Claimed HTTPS khi phù hợp; PKCE S256; không bỏ state |
| **Authorization code replay** | Cùng callback bị xử lý nhiều lần | Atomic claim/consume và code exchange một luồng |
| **Duplicate URL parameter** | Hai tham số state, parser lấy giá trị khác nhau | Reject trùng/thiếu theo schema |
| **Open redirect / URL confusion** | Host trông giống domain thật | Parse exact URI, allowlist redirect và issuer |
| **Issuer mix-up** | Code của IdP A gửi tới token endpoint B | Ràng buộc issuer/provider với transaction, xác minh issuer |
| **Session fixation / account substitution** | Callback tài khoản khác thay phiên không chủ ý | Kiểm tra intended account/tenant và auth generation |
| **Stale callback after logout** | Kết quả login cũ đến sau khi user đổi tài khoản | Invalidate pending/context, từ chối commit session |
| **Lost PKCE verifier** | Process chết, app tạo verifier khác cho code cũ | Không exchange; khôi phục đúng pending hoặc login lại |
| **Expired callback** | Người dùng quay về sau một thời gian dài | TTL, không dùng authorization code hết hạn |
| **Token leakage in URL/log** | Truyền token qua deep link hoặc log toàn URI | Code flow, redaction, secure storage |
| **Fake deep link invokes privileged action** | URL ngoài app mở phiếu không kiểm tra quyền | Tách callback router và business router; backend authorization |
| **Unverified App Link/Universal Link** | OS/browser không route vào app | Domain association, fallback UX, kiểm thử release |
| **Wrong signing identity** | assetlinks dùng fingerprint khác bản phát hành | Kiểm tra chứng chỉ phân phối thật |
| **AASA/assetlinks scope too broad** | Mọi đường dẫn domain bị app chiếm | Chỉ khai báo các path cần thiết |
| **Refresh token race** | Nhiều request 401 refresh song song | Single-flight, token rotation policy |
| **Wrong tenant offline sync** | Token tài khoản B gửi outbox của A | Ràng buộc outbox với account/tenant và phiên xác thực |
| **Malicious error_description** | UI hiển thị HTML/message từ URL ngoài | Error code allowlist, encode UI, không render HTML |
| **Silent login after cancellation** | Callback đến muộn vẫn tạo phiên | Transaction phase/generation check |
| **SDK callback from wrong scene** | Scene B nhận kết quả của A | Transaction-scoped coordinator và scene-aware routing |

### 20.1. HTTPS callback không tự đủ để chống giả mạo

Ngay cả khi domain association được hệ điều hành xác minh, **một app khác vẫn có thể yêu cầu hệ điều hành mở URL HTTPS hợp lệ có tham số tự tạo**. OS chỉ giúp định tuyến link tới app phù hợp, không chứng minh URL đó được IdP tạo.

Vì vậy, **state, PKCE, issuer binding và token verification vẫn phải có**. Domain association là một lớp trong hệ thống, không phải toàn bộ xác thực.

### 20.2. Private scheme bị tranh nhận

Một ứng dụng khác có thể cố đăng ký scheme giống app Field Inspection. Nếu authorization code bị chặn, PKCE S256 giảm khả năng đổi code khi kẻ khác không biết verifier. Tuy vậy, user vẫn có thể bị gián đoạn đăng nhập hoặc bị dẫn đến app giả.

**Không mô tả PKCE như cơ chế giải quyết mọi dạng chiếm callback**. Nó không kiểm tra user identity, không bảo vệ token đã bị lộ và không sửa được IdP độc hại hoặc redirect URI cấu hình sai.

### 20.3. Deep link phải được xem như dữ liệu nhập

Các trường:

~~~text
scheme
host
port
path
query parameters
fragment
issuer hint
tenant hint
returnTo
~~~

cần có policy cụ thể. Không gán **returnTo** từ query vào một lệnh openURL tùy ý, bởi một URL do kẻ khác cung cấp có thể tạo **open redirect/phishing**. Chỉ cho phép destination nội bộ hoặc URL trong allowlist hợp đồng, và tuyệt đối không đính credential vào URL chuyển tiếp.

### 20.4. Test không phải tấn công hệ thống thật

Những tình huống giả mạo callback nên được thử trong **môi trường dev/staging, fake IdP, test application và test account** theo quyền hợp lệ. Không dùng token/callback thật của người dùng trong log hoặc trong bộ test được commit vào repository.

## 21. Tình huống xuyên suốt: đăng nhập để đồng bộ phiếu EQ-204

Giả sử kỹ thuật viên có bản nháp **EQ-204** đã lưu cục bộ, đang **PendingSync**. Do access token cũ hết hạn, app yêu cầu đăng nhập tổ chức qua browser.

### 21.1. Trạng thái ban đầu

~~~text
Local draft:
  draftId = EQ-204
  localRevision = 7
  tenant = ORG-A
  localSave = Saved

Outbox:
  operationID = X
  payloadRevision = 7
  status = NeedsAuth

Session:
  state = NeedsReauthentication
  intendedTenant = ORG-A
~~~

Không xóa bản nháp EQ-204 chỉ vì token hết hạn. Nhưng cũng không cho worker dùng token của một tài khoản mới thuộc ORG-B để gửi phiếu ORG-A.

### 21.2. Luồng đăng nhập hợp lệ

~~~mermaid
sequenceDiagram
    actor U as Kỹ thuật viên
    participant UI as Mobile UI
    participant P as PendingAuthStore
    participant B as Browser/IdP App
    participant AS as OIDC Provider
    participant S as SessionRepository
    participant O as Outbox
    U->>UI: Đăng nhập để tiếp tục đồng bộ
    UI->>P: Lưu state A, verifier V, tenant ORG-A
    UI->>B: Mở authorization với PKCE
    B->>AS: Xác thực/MFA
    AS-->>UI: Callback code C, state A
    UI->>P: Validate + claim transaction A
    P-->>UI: Issuer/redirect/verifier V hợp lệ
    UI->>AS: Exchange C + V
    AS-->>UI: Token/ID token
    UI->>S: Verify issuer, audience, nonce, tenant ORG-A
    S-->>UI: Session đã xác minh
    UI-->>U: Đăng nhập thành công
    O->>O: Re-evaluate NeedsAuth(X) theo policy
    Note over O,S: Worker chạy theo lịch nền, không do UI giả định
    O-->>UI: Chỉ hiển thị Synced khi backend xác nhận X
~~~

**Không có bước nào trong đó nhận callback tự đặt outbox thành Synced.** Callback thành công chỉ mở lại khả năng xác thực; đồng bộ phiếu vẫn là công việc riêng với operation ID và trạng thái server.

### 21.3. Kịch bản callback ORG-B đến nhầm

Người dùng bất ngờ đăng nhập tài khoản thuộc **ORG-B** trong browser. Dù ID token hợp lệ và state A khớp, app phải kiểm tra **intendedTenant=ORG-A** cùng chính sách chuyển tài khoản.

Các hành vi có thể chọn:

- Từ chối tiếp tục đồng bộ phiếu ORG-A, yêu cầu login đúng tổ chức.
- Cho người dùng chủ động chuyển sang ORG-B, **giữ dữ liệu ORG-A tách biệt và khóa truy cập**.
- Nếu app hỗ trợ nhiều tài khoản, giữ từng session/outbox theo account và chọn đúng credential cho từng tác vụ.

Không tự thay tenant trên bản nháp EQ-204 chỉ vì user đã đăng nhập ORG-B.

### 21.4. Kịch bản code callback đến hai lần

Giả sử callback được MainActivity nhận ở onCreate, sau đó cũng được UI router quan sát lại. Trong transaction store:

~~~text
Callback #1: WAITING -> PROCESSING, exchange code C
Callback #2: thấy PROCESSING -> ignore/duplicate result
~~~

Không mở hai token request song song. Khi code exchange hoàn tất và session được commit, một navigation effect **duy nhất** đưa người dùng tới màn hình đích.

### 21.5. Kịch bản thiết bị mất mạng sau redirect

Callback code/state được nhận nhưng trước lúc gọi token endpoint, thiết bị mất mạng. App không thể công bố SignedIn chỉ dựa trên state khớp và verifier còn lưu.

Hướng xử lý:

1. Ghi nhận **TokenExchangePending/Unknown** nếu policy có thể phục hồi, không log code.
2. Xét hạn của authorization code và tính chất dùng một lần.
3. Không retry vô hạn một code có kết quả không rõ.
4. Nếu không thể khôi phục an toàn, yêu cầu người dùng **khởi tạo một authorization flow mới** khi có mạng.
5. Dữ liệu phiếu đã **LocalSaved** vẫn thuộc repository, outbox tiếp tục **NeedsAuth**.

Đây là tình huống kết hợp **đăng nhập, mạng yếu và offline durability**; guard đúng không phải kéo dài spinner vô hạn.

## 22. Kiểm thử callback đăng nhập theo lớp trách nhiệm

### 22.1. Unit test cho router và validator

Unit test nên chạy **không cần trình duyệt thật**. Inject:

- **Fake pending auth store**: trả transaction theo state, điều khiển WAITING/PROCESSING/CONSUMED.
- **Clock giả**: kiểm tra TTL và callback hết hạn.
- **Secure random/provider giả cho test**: xác nhận mỗi lần tạo state/challenge có yêu cầu về độ dài/format; không dùng seed test trong production.
- **Fake token endpoint**: trả success, invalid_grant, timeout, invalid issuer/ID token.
- **Fake session repository**: kiểm tra chính xác lúc nào session được commit.
- **Fake navigation coordinator**: đếm số lần điều hướng và destination.

Một test quan trọng:

~~~text
Given:
  pending state = "S1"
  code verifier = V1
  redirect = exact expected URL
  phase = WAITING

When:
  callback hợp lệ (code=C1, state=S1)
  callback y hệt được gửi thêm lần nữa

Expect:
  chỉ một transaction được claim
  chỉ một token exchange chứa C1 + V1
  chỉ một session commit sau validation hợp lệ
  chỉ một navigation event
~~~

Test callback không hợp lệ phải xác minh **session không được tạo** và **pending hợp lệ không bị phá** bởi một URL có state sai.

### 22.2. Integration test cho OS routing

Android:

- Kiểm tra **Intent filter đúng scheme/host/path** và BROWSABLE/external entry.
- Kiểm tra bản app ký bằng chứng chỉ debug/release phù hợp với assetlinks.
- Thử App Link khi app **cold start**, **warm start**, đang background hoặc Activity hiện có.
- Test onCreate/onNewIntent và policy chống callback lặp.
- Test khi link chưa được OS xác minh hoặc người dùng đổi tùy chọn “Open supported links”.
- Test Custom Tabs được đóng bằng nút Back và callback không quay về.

iOS:

- Kiểm tra **Associated Domains entitlement/AASA** cho build được phát hành.
- Test Universal Link trong điều kiện hệ điều hành thực sự chuyển vào app.
- Test custom scheme và ASWebAuthenticationSession completion theo cấu hình đã chọn.
- Test SceneDelegate/SwiftUI route khi tạo scene mới và khi app đang chạy.
- Trên iPad, test **hai scene** cùng tồn tại.
- Test người dùng cancel session, trình duyệt không chuyển link về app và fallback an toàn.

**Kết quả unit test pass không chứng minh domain association đã hoạt động trên thiết bị thật.** OS routing cần kiểm thử instrumented/end-to-end trên những phiên bản nền tảng mà sản phẩm hỗ trợ.

### 22.3. Backend/provider contract test

Với môi trường test của IdP/backend:

1. Authorization request chứa **response_type=code, code_challenge_method=S256, state** và những trường bắt buộc.
2. Token request gửi **đúng code_verifier, client_id, redirect_uri**.
3. Code đã dùng không được đổi token vô hạn.
4. Code với verifier sai hoặc redirect không khớp phải bị từ chối.
5. ID token issuer, audience, expiration và nonce được xác minh.
6. Resource API từ chối token không đúng audience/role.
7. Logout/refresh token rotation theo contract.
8. Callback error/cancel không tạo session.

Nếu IdP là dịch vụ của bên thứ ba, không cố sửa nó bằng test automation không được phép; dùng test tenant/sandbox và SDK/hợp đồng được hỗ trợ.

### 22.4. Ma trận 48 trường hợp kiểm thử

| ID | Điều kiện / hành động | Kỳ vọng |
| --- | --- | --- |
| AUTH-01 | Bấm đăng nhập một lần | Sinh state/verifier riêng, lưu pending trước khi mở browser |
| AUTH-02 | Bấm đăng nhập nhiều lần thật nhanh | Một pending theo policy hoặc các transaction phân biệt rõ |
| AUTH-03 | Callback đúng code + state | Validate rồi exchange, không SignedIn trước token validation |
| AUTH-04 | Callback không có state | Reject, không đổi code |
| AUTH-05 | State lạ | Reject, không phá pending hợp lệ |
| AUTH-06 | State đã hết TTL | Reject và cho bắt đầu flow mới |
| AUTH-07 | Callback bị gửi hai lần | Một claim, một exchange, một navigation |
| AUTH-08 | Callback của attempt A đến sau khi A bị supersede | Không áp vào attempt B |
| AUTH-09 | Hai callback cùng state nhưng code khác | Không exchange lần hai |
| AUTH-10 | URL host giả chứa tên domain thật | Reject bằng exact URI matching |
| AUTH-11 | URL scheme sai | Reject |
| AUTH-12 | Host đúng nhưng path sai | Reject |
| AUTH-13 | Redirect thêm port không được phép | Reject |
| AUTH-14 | Redirect có fragment ngoài hợp đồng | Reject |
| AUTH-15 | Có hai tham số state | Reject kể cả một value rỗng |
| AUTH-16 | Có hai tham số code | Reject |
| AUTH-17 | Có cả code và error | Reject theo response schema |
| AUTH-18 | Có error=access_denied với state hợp lệ | Terminal/Cancelled đúng, không SignedIn |
| AUTH-19 | Error với state sai | Không hủy pending hợp lệ |
| AUTH-20 | URL percent-encoding bất thường | Parse/validate nhất quán, không decode hai lần |
| AUTH-21 | IdP khác issuer dự kiến | Reject issuer mix-up |
| AUTH-22 | Code exchange với verifier sai | Token endpoint từ chối; app không SignedIn |
| AUTH-23 | Code exchange trả lỗi invalid_grant | Không tạo session, không loop code |
| AUTH-24 | Token endpoint trả 200 nhưng ID token invalid | Không commit session |
| AUTH-25 | ID token audience không phải client hiện hành | Reject |
| AUTH-26 | ID token nonce không khớp | Reject |
| AUTH-27 | ID token hết hạn | Reject hoặc theo policy xác thực lại |
| AUTH-28 | Token issuer đúng, tenant khác intended tenant | Không tự chuyển account/outbox |
| AUTH-29 | Secure storage lưu token thất bại | Không báo phiên bền vững thành công |
| AUTH-30 | Session đã được commit nhưng app phải load quyền | Không mở dữ liệu chưa được authorize |
| AUTH-31 | Android cold launch từ App Link | onCreate chuyển URI vào coordinator đúng |
| AUTH-32 | Android warm launch với onNewIntent | Không mất/nhân đôi callback |
| AUTH-33 | Android App Link không được verify | Fallback UX; không bỏ state/PKCE |
| AUTH-34 | Fingerprint release sai trong assetlinks | Test phát hiện domain verification lỗi |
| AUTH-35 | Android Custom Tabs bị user đóng | UI không tự SignedIn hoặc spin vô hạn |
| AUTH-36 | iOS ASWebAuthenticationSession user cancel | Phân loại cancellation, giữ session cũ theo policy |
| AUTH-37 | iOS custom scheme callback | Session callback hoặc app router xử lý đúng một lần |
| AUTH-38 | iOS Universal Link không vào app | Fallback an toàn, không yêu cầu copy token |
| AUTH-39 | iOS app mở trực tiếp bằng callback ở cold launch | Đúng scene/lifecycle entry, không mất pending |
| AUTH-40 | iPad hai scene nhận cùng callback | Claim once; navigation đúng context |
| AUTH-41 | Process kill khi đang ở browser, pending còn | Khôi phục hoặc hủy theo policy, không bỏ validation |
| AUTH-42 | Process kill làm mất verifier | Reject callback, login mới; không tạo verifier thay thế |
| AUTH-43 | Callback đến sau logout | Không tự đăng nhập lại |
| AUTH-44 | Refresh token rotation với nhiều request 401 | Single-flight, không refresh trùng không cần thiết |
| AUTH-45 | App offline sau khi nhận code | Không SignedIn khi chưa exchange/verify |
| AUTH-46 | Outbox ORG-A và session ORG-B | Không tự gửi dữ liệu của A bằng token B |
| AUTH-47 | Callback URI bị log/copy vào navigation | Telemetry và state không chứa code/token |
| AUTH-48 | Người dùng vào app bằng deep link mở phiếu khi SignedOut | Giữ destination hợp lệ, đăng nhập rồi kiểm tra quyền trước khi mở |

### 22.5. Test ngược thứ tự sự kiện

Một test điều khiển callback:

~~~text
Given:
  start A (state=A)
  fake exchange A đang chờ

When:
  user chọn Logout hoặc chuyển sang account B
  fake exchange A trả token hợp lệ sau đó

Expect:
  session không bị ghi đè bởi A
  auth generation/context A đã bị vô hiệu hóa
  outbox B không dùng token A
  router không tự mở destination của A
~~~

Tương tự, kiểm tra hai entry point Android/iOS cùng gửi **một URI** vào coordinator trong cùng thời điểm: chỉ một transaction được claim.

### 22.6. Kiểm thử quyền và usability

Ngoài bảo mật cần kiểm tra:

- Nút “Đăng nhập” đủ nhãn, focus/accessibility và không yêu cầu gesture duy nhất.
- Khi user cancel, thông báo không khiến họ tưởng tài khoản bị khóa.
- Khi MFA kéo dài, spinner/timeout hợp lý và có lối thoát.
- Khi trình duyệt mở ngoài app, người dùng có thể quay lại ứng dụng và hiểu trạng thái chờ.
- Trên tablet/iPad nhiều cửa sổ, không mở dialog login sai scene.
- Với font lớn, màn hình đăng nhập và báo lỗi không bị cắt.
- Nếu người dùng có pending draft offline, quá trình login không tự xóa nội dung họ đang nhập.

## 23. Khi dùng Flutter, React Native hoặc Kotlin Multiplatform

Logic nghiệp vụ **state/PKCE/nonce, validation, token exchange và session ownership** có thể được chia sẻ một phần trong các giải pháp đa nền tảng. Nhưng **đường nhận callback do hệ điều hành quyết định** và vẫn cần mã/tích hợp native.

| Hạng mục | Android | iOS/iPadOS | Nguyên tắc chia sẻ |
| --- | --- | --- | --- |
| Nhận app redirect | ACTION_VIEW/App Links/onCreate/onNewIntent | ASWebAuthenticationSession, URL/scene/Universal Links | Native adapter chuyển dữ liệu tới một coordinator |
| Đăng ký quyền domain | assetlinks.json + signing cert | AASA + Associated Domains entitlement | Không cố dùng một cấu hình chung nguyên xi |
| Giữ token | Keystore-backed storage theo kiến trúc | Keychain theo policy | Giao diện secure credential store, implementation riêng |
| Kiểm tra state/PKCE | SDK/logic hỗ trợ Kotlin | SDK/logic hỗ trợ Swift | Hợp đồng protocol và test dùng chung |
| App lifecycle | Activity/task/process death | App/scene/suspend/terminate | Pending store và khôi phục có policy |
| Background sync | WorkManager | BackgroundTasks/URLSession | Outbox dùng schema chung, scheduler nền tảng riêng |

Không nên **đưa raw authorization code hoặc refresh token qua một JS bridge không kiểm soát** chỉ vì UI dùng framework đa nền tảng. Cần xác định boundary nào giữ credential, mức log/debug và quyền truy cập từ các package/plugin.

Chọn thư viện cross-platform có lịch sử bảo trì, hỗ trợ **system browser + PKCE**, xử lý callback và version OS mục tiêu. Một thư viện chỉ mở WebView rồi đọc URL từ đó có thể không đáp ứng yêu cầu bảo mật hay chính sách IdP.

## 24. Những sai lầm thường gặp

**“Callback có code tức là đăng nhập thành công.”** Sai. Code cần được liên kết với pending state, trao đổi với PKCE và kiểm tra phiên.

**“OAuth là tiêu chuẩn tự xác định danh tính người dùng.”** Chưa đủ. Khi cần đăng nhập theo chuẩn, phải xét OIDC/backend authentication.

**“Có HTTPS App Link thì không cần state.”** Sai. OS định tuyến link không chứng minh link do IdP khởi tạo.

**“Custom scheme dài và khó đoán là không thể bị chiếm.”** Sai. Scheme không phải chứng chỉ danh tính của app gửi/nhận.

**“PKCE có thể thay thế nonce và state.”** Sai. Mỗi giá trị bảo vệ một ranh giới khác nhau.

**“Có code_challenge trong URL thì không cần giữ code_verifier.”** Sai. Token endpoint cần verifier gốc khi exchange.

**“Lưu verifier trong deep link để khôi phục tiện hơn.”** Sai. Làm lộ bí mật vốn cần nằm ngoài redirect.

**“Đổi code có thể được gọi lại vô hạn khi timeout.”** Sai. Code thường dùng một lần; trạng thái timeout có thể không rõ.

**“Một ID token có thể tin ngay sau khi base64 decode.”** Sai. Cần signature/issuer/audience/time/nonce và điều kiện giao thức khác.

**“Tên email từ callback query là account đang đăng nhập.”** Sai. Identity đến từ kết quả xác thực được kiểm chứng.

**“Client secret nằm trong Android/iOS binary thì người dùng không lấy được.”** Sai. Native app là public client; secret nhúng không đủ an toàn.

**“Chỉ cần so URL bắt đầu bằng domain của tôi.”** Sai. URL có thể dùng host giả, port/path khác hoặc encoding bất thường.

**“Dùng getQueryParameter lấy state đầu tiên là đủ.”** Không an toàn khi URI có tham số trùng mà parser ở tầng khác chọn giá trị khác.

**“Nhận được error=access_denied thì xóa hết phiên hiện tại.”** Sai. Error cũng cần state hợp lệ và policy về reauth/session cũ.

**“Android onCreate luôn nhận mọi redirect.”** Sai. App có thể nhận ở onNewIntent hoặc đường lifecycle khác theo launch mode.

**“Khi onNewIntent được gọi thì không thể có callback trùng.”** Sai. Callback có thể đến nhiều lần ở các entry point.

**“iOS onOpenURL luôn được gọi khi ASWebAuthenticationSession hoàn tất.”** Không được giả định. Session có completion riêng; scene/Universal Link có đường vào khác.

**“AASA hoặc assetlinks JSON đúng cú pháp chắc chắn link mở app.”** Sai. Còn signing identity, entitlement, HTTPS, OS verification và lựa chọn người dùng.

**“Tự bật trình duyệt trong WebView là tương đương system authentication browser.”** Sai. Embedded WebView có rủi ro credential/cookie và có thể không phù hợp chính sách IdP.

**“Đã có một Bool loginPending thì phân biệt được mọi attempt.”** Sai. Cần transaction state, TTL, issuer, verifier, consumed status.

**“Callback attempt A đến sau có thể dùng verifier của attempt B.”** Sai. Giao dịch phải được ràng buộc từ lúc bắt đầu.

**“Token refresh thành công thì replay mọi request trước đó.”** Sai. Một POST đã commit có thể bị nhân đôi nếu không có idempotency.

**“Đăng xuất bằng xóa token local là đã đăng xuất khỏi mọi hệ thống SSO.”** Sai. Có thể còn phiên tại IdP/browser.

**“App xóa/cài lại là chắc chắn không còn Keychain credential.”** Không bảo đảm trong mọi hoàn cảnh; phải xử lý session/account đúng chính sách.

**“App không có mạng thì cứ dùng state/verifier coi như đã xác thực.”** Sai. Phải hoàn tất token/session verification hoặc dùng một offline policy đã xác định từ phiên trước.

**“Có account B mới thì dùng token B đồng bộ tất cả outbox.”** Sai. Dữ liệu offline và quyền phải gắn account/tenant.

**“Một callback hợp lệ thì quyền xem mọi phiếu đều hợp lệ.”** Sai. Resource authorization vẫn cần kiểm tra trên backend.

**“Có warning Sendable/callback threading thì bọc mọi thứ vào DispatchQueue.main và bỏ qua.”** Không đủ. Cần xác định ownership, actor/thread affinity và trạng thái race.

**“Khi login thành công cứ xóa toàn bộ navigation stack.”** Sai nếu gây mất bản nháp đang nhập; cần phối hợp state/guard và pending destination.

## 25. Quy trình triển khai và checklist trước phát hành

### 25.1. Quy trình 14 bước

1. **Xác định nhu cầu:** login, link account, reauthentication, MFA step-up hay đổi tenant. Mỗi luồng có chính sách session khác nhau.
2. **Chọn IdP/OIDC SDK và mô hình token custody:** native public client hay BFF; không lưu client secret trong app như bí mật.
3. **Chọn redirect type được IdP và OS hỗ trợ:** claimed HTTPS khi phù hợp hoặc private-use scheme có đánh giá rủi ro.
4. **Đăng ký redirect URI chính xác** tại IdP và cấu hình App Links/Universal Links/URL scheme với path hẹp.
5. **Tạo authorization transaction bảo mật:** state ngẫu nhiên, PKCE verifier/challenge, nonce nếu OIDC, issuer/client_id/redirect.
6. **Lưu pending theo policy trước khi mở browser**; có TTL và cách hủy/supersede.
7. **Mở system browser/auth session**; chuẩn bị UX khi người dùng đóng, trì hoãn MFA hoặc callback không trở về.
8. **Hợp nhất platform entry points** vào một callback coordinator; không đổi code ở hai observer.
9. **Validate URI và pending transaction** trước mọi side effect: exact redirect, unique parameters, state, issuer, TTL và phase.
10. **Claim một lần**, gọi token endpoint/SDK với đúng PKCE verifier và xử lý kết quả không rõ.
11. **Verify identity và session**, xét account/tenant/claims, ghi credential qua secure storage và auth owner.
12. **Điều hướng một lần sau commit**, kiểm tra quyền đích, bảo vệ bản nháp và pending deep link.
13. **Xử lý vòng đời dài hạn:** refresh single-flight, logout/revoke, process death, multi-scene và offline outbox.
14. **Kiểm thử đa tầng + phát hành:** app link association trên bản ký thật, fake IdP security cases, UI accessibility và device tests.

### 25.2. Checklist security

- [ ] App là public client đúng mô hình, không nhúng secret máy chủ cần bảo vệ.
- [ ] Authorization Code + PKCE S256 được sử dụng khi phù hợp.
- [ ] state bảo mật, riêng từng attempt, có kiểm tra bắt buộc.
- [ ] nonce OIDC được kiểm tra nếu đã gửi và theo contract.
- [ ] Redirect scheme/host/path/port được allowlist và so khớp theo giao dịch.
- [ ] Không dùng contains/startsWith trên raw URL làm bằng chứng tính hợp lệ.
- [ ] Tham số code/state/error bị lặp hoặc thiếu được từ chối.
- [ ] Issuer/client_id/token endpoint ràng buộc với provider đã chọn.
- [ ] Auth code không bị chuyển vào URL/log/clipboard ngoài nhu cầu protocol.
- [ ] Một transaction chỉ exchange một lần, callback replay bị chặn.
- [ ] Không SignedIn trước token/session validation và secure commit.
- [ ] Token/credential được lưu ở kho bảo vệ theo nền tảng và threat model.
- [ ] Auth refresh có owner duy nhất, không refresh race vô hạn.
- [ ] Logout và account switch vô hiệu hóa pending callback không còn hợp lệ.
- [ ] Outbox và dữ liệu offline được phân quyền theo account/tenant.
- [ ] Backend kiểm tra resource authorization riêng sau login.

### 25.3. Checklist Android

- [ ] Intent filter nhận **đúng callback** và có BROWSABLE/DEFAULT theo thiết kế.
- [ ] Exported Activity được coi là attack surface, không tin raw Intent.
- [ ] assetlinks.json có package và certificate fingerprint của build cần phát hành.
- [ ] Verified App Links hoạt động trên những Android OS target được hỗ trợ.
- [ ] Có xử lý **cả onCreate và onNewIntent** đúng kiến trúc.
- [ ] Không tạo login exchange từ Composable body/recomposition.
- [ ] Có trải nghiệm fallback khi link không mở app.
- [ ] Custom Tabs/external user-agent được tích hợp theo provider.
- [ ] Sau process recreation vẫn có thể khôi phục hoặc từ chối pending an toàn.

### 25.4. Checklist iOS

- [ ] ASWebAuthenticationSession có presentation context đúng scene.
- [ ] Presenter/session được giữ sống khi user xác thực.
- [ ] Callback completion và URL/scene handlers không tiêu thụ cùng code hai lần.
- [ ] Associated Domains và AASA đúng App ID/path nếu dùng Universal Links.
- [ ] URL scheme được khai báo đúng nếu dùng custom scheme.
- [ ] Cold launch, app active và multiple scenes đều được test.
- [ ] Keychain accessibility/sharing policy phù hợp credential.
- [ ] Logout/SSO/ephemeral session có hành vi được sản phẩm giải thích rõ.

### 25.5. Checklist vận hành

- [ ] Có error taxonomy cho callback invalid, provider canceled, token exchange, session expired.
- [ ] Telemetry dùng correlation ID và redaction; không log URL chứa code.
- [ ] Có test giả mạo redirect, state, duplicate callback, issuer mismatch, token invalid.
- [ ] Có test network loss, process death, callback đến muộn và logout race.
- [ ] Có manual test trên release-signed Android và provisioning iOS đúng cấu hình.
- [ ] Có đường xử lý khi domain association/IdP bị lỗi triển khai.
- [ ] Có cơ chế theo dõi tỷ lệ callback không trở về mà không thu thập bí mật.

## 26. Bài tập thực hành

### Bài tập 1 — Phân biệt OAuth và OIDC

Một app nhận **access_token** từ một API tùy ý và lấy claim email từ chuỗi JWT bằng cách base64 decode. Lập trình viên gọi đây là đăng nhập hoàn chỉnh. Hãy phân tích:

1. OAuth và OIDC phục vụ những mục tiêu gì?
2. Vì sao decode JWT chưa phải xác minh ID token?
3. Những trường/signature/issuer/audience/nonce nào cần kiểm tra theo contract?

### Bài tập 2 — PKCE và state

Cho luồng:

~~~text
authorization request: state=S1, code_challenge=SHA256(V1)
callback: code=C1, state=S1
token request: code=C1, code_verifier=V2
~~~

Giả sử V2 khác V1. Token endpoint tuân thủ PKCE S256 nên xử lý thế nào? State S1 khớp có bù được lỗi verifier không? Nếu callback dùng state=S2 thì client phải làm gì?

### Bài tập 3 — Host giả mạo

Ứng dụng mong chờ:

~~~text
https://login.example.com/mobile/callback
~~~

Nhưng nhận:

~~~text
https://login.example.com.evil.test/mobile/callback?code=C&state=S
~~~

Hãy chỉ ra lỗi của điều kiện URL contains và xây các bước kiểm tra scheme, host, port, path, query và pending state đúng cách.

### Bài tập 4 — Callback gửi hai lần trên Android

Một Activity nhận login callback trong **onCreate**, sau đó một ViewModel đọc Intent và cũng đổi code. Provider trả invalid_grant cho lần thứ hai. Hãy đề xuất cách đưa cả onCreate/onNewIntent về một coordinator và sử dụng transaction phase/atomic claim để chỉ exchange một lần.

### Bài tập 5 — iOS Universal Link và ASWebAuthenticationSession

Một SwiftUI app chỉ viết onOpenURL để bắt callback, nhưng lúc dùng ASWebAuthenticationSession lại không nhận sự kiện mong đợi. Hãy giải thích:

- Session completion có vai trò gì?
- Khi nào Universal Link/user activity và custom scheme có thể dùng đường khác?
- Làm sao tránh completion và onOpenURL xử lý cùng callback trùng nhau?
- Cần kiểm tra những entitlement, association và scene lifecycle nào?

### Bài tập 6 — Hai lần đăng nhập chồng lấn

~~~text
t0: login attempt A, state=A, verifier=VA
t1: user bắt đầu login B, state=B, verifier=VB
t2: callback A đến
t3: callback B đến
~~~

Thiết kế chính sách **latest attempt wins**. Callback nào được chấp nhận, cái nào bị từ chối và vì sao không thể lấy verifier VB để đổi code A?

### Bài tập 7 — Process death khi user đang MFA

Android app khởi tạo login rồi hệ điều hành kết thúc process khi người dùng xác thực ở browser. Sau đó redirect mở lại MainActivity.

Hãy mô tả:

1. Những dữ liệu nào phải được lưu trước khi mở browser nếu app muốn resume?
2. Đọc pending ở thời điểm nào?
3. Nếu pending/verifier không còn thì xử lý gì?
4. Vì sao onDestroy không phải chỗ đáng tin để lưu transaction?

### Bài tập 8 — Callback error với state sai

App có pending login **state=REAL**. Một URL từ ngoài chứa:

~~~text
com.example.inspection:/oauth/callback
    ?error=access_denied
    &state=FAKE
~~~

App có được coi người dùng đã hủy và xóa pending REAL không? Hãy nêu luồng xử lý đúng, thông báo UI và loại log an toàn.

### Bài tập 9 — Token và client secret

Một lập trình viên nhúng client_secret, refresh_token mẫu và ID token vào strings.xml/Info.plist để thuận tiện cho bản demo, sau đó đưa lên bản release. Hãy chỉ ra rủi ro và đề xuất thay thế cho public client, secure storage và môi trường test.

### Bài tập 10 — Chuyển tenant trong lúc offline

Phiếu EQ-204 đã lưu local và đang PendingSync thuộc **ORG-A**. Kỹ thuật viên đăng nhập thành công bằng ORG-B qua browser.

Hỏi:

- Có thể dùng token B để gửi outbox của A không?
- UI cần biểu diễn trạng thái của phiếu A thế nào?
- Khi nào có thể chuyển workspace?
- Callback có state đúng nhưng tenant không đúng có được tự ghi session B không?

### Bài tập 11 — Deep link mở phiếu sau login

Người dùng nhấn notification mở **inspection/EQ-204** trong lúc SignedOut. Hãy thiết kế luồng pending destination, auth transaction, callback, kiểm tra quyền và navigation. Điều gì xảy ra nếu người dùng đang chỉnh một bản nháp khác chưa lưu khi session thay đổi?

### Bài tập 12 — Refresh token race

Một app nhận 50 response **401** cùng lúc do access token hết hạn. Mỗi request hiện tự refresh bằng cùng refresh token cũ. Nhà cung cấp sử dụng refresh token rotation.

Hãy thiết kế single-flight refresh trên actor/Mutex hoặc auth coordinator và quy tắc retry request sau đó. Vì sao một POST không có idempotency không được tự phát lại chỉ vì refresh thành công?

### Bài tập 13 — Kiểm thử an toàn

Hãy chọn tối thiểu 10 ca kiểm thử từ các nhóm:

- URI host/path/duplicate query.
- State/nonce/issuer/PKCE.
- Android cold/warm start.
- iOS ASWebAuthenticationSession/Universal Link.
- Callback cũ/duplicate/logged out.
- Process death và dữ liệu offline theo tenant.

Với mỗi ca, nêu cách tạo dữ liệu kiểm thử, điều kiện PASS và tầng kiểm thử thích hợp (unit, integration, OS/device).

### Bài tập 14 — Chọn native hay đa nền tảng

Một ứng dụng Flutter hoặc React Native muốn dùng trình duyệt hệ thống để đăng nhập một IdP và hỗ trợ App Links/Universal Links. Hãy vẽ ranh giới giữa **shared auth state machine**, **native platform adapter**, **secure credential store** và **background sync scheduler**. Những dữ liệu nào không nên đi qua một JavaScript bridge hoặc URL route công khai?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** OAuth quản lý quyền truy cập tài nguyên; OIDC bổ sung authentication/ID token. Decode JWT không kiểm chứng signature. Cần issuer, audience, expiration, nonce khi áp dụng, thuật toán/key và những ràng buộc account theo protocol.

**Bài 2:** Token endpoint phải từ chối vì V2 không khớp challenge của V1. State S1 khớp không sửa được lỗi PKCE. State S2 không khớp thì client phải reject callback trước exchange.

**Bài 3:** URL contains có thể bị qua mặt bằng hostname chứa tên miền thật. Parse URI và so khớp **host chính xác** cùng scheme/port/path; sau đó kiểm tra code/state và pending transaction hợp lệ.

**Bài 4:** Dùng một AuthCallbackReceiver được cả onCreate/onNewIntent gọi, state claim WAITING → PROCESSING theo thao tác nguyên tử. ViewModel không tự đọc lại Intent để đổi code thêm lần nữa.

**Bài 5:** ASWebAuthenticationSession có completion handler; onOpenURL, onContinueUserActivity và SceneDelegate phục vụ những đường link khác nhau theo cấu hình OS. Chỉ một coordinator claim transaction; xác minh Associated Domains/AASA hoặc URL schemes và test trên thiết bị.

**Bài 6:** Khi B bắt đầu, A bị đánh dấu Superseded. Callback A bị từ chối, callback B được xử lý nếu hợp lệ. Verifier gắn với challenge của đúng transaction, không tráo giữa A và B.

**Bài 7:** Nếu muốn resume, lưu state/verifier/issuer/redirect/TTL/phase trong pending store bảo vệ trước khi mở browser. Cold launch nhận URI rồi đọc pending; nếu mất verifier thì reject và yêu cầu login lại. onDestroy không được OS bảo đảm trước process kill.

**Bài 8:** State FAKE không có quyền hủy REAL. Reject với mã lỗi tương ứng, không SignedIn, không xóa pending hợp lệ, không log raw URL/code. UI có thể thông báo liên kết đăng nhập không hợp lệ mà không suy ra người dùng đã hủy.

**Bài 9:** Client secret và token trong binary không bí mật; phải thu hồi/rotate token mẫu đã lộ. Dùng Authorization Code + PKCE cho native public client, BFF nếu server secret cần được giữ, Keychain/Keystore-backed storage theo threat model và test accounts sandbox.

**Bài 10:** Không được gửi dữ liệu ORG-A bằng token ORG-B. Giữ draft/outbox A cách ly, NeedsAuth/Paused theo policy; B chỉ được commit nếu luồng chuyển account có chủ đích và người dùng đã xử lý dữ liệu A phù hợp.

**Bài 11:** Giữ destination nội bộ được allowlist, tạo pending auth riêng, validate callback rồi commit session, kiểm tra quyền EQ-204 và điều hướng một lần. Bản nháp đang Dirty cần lưu/guard, không bị xóa vì login.

**Bài 12:** Một auth owner thực hiện refresh, các request khác đợi và chỉ replay request được phép. Với một write có thể đã commit, cần idempotency/đối soát và deadline; không tự phát lại POST khi outcome chưa rõ.

**Bài 13:** PASS quan trọng là callback sai không tạo session/exchange, callback trùng chỉ claim một lần, đúng callback mới mở destination sau validation, process restart không bỏ state/PKCE và tenant không bị trộn. Tách unit security validation khỏi OS integration.

**Bài 14:** State/PKCE/protocol và error taxonomy có thể chia sẻ, nhưng native adapter phải xử lý Android Intent/App Links và iOS ASWebAuthenticationSession/Universal Links theo OS. Secure credential store và scheduler có implementation riêng. Không đưa verifier/token/authorization code vào URL route, logs hay JS bridge không bảo vệ.

</details>

## Tổng kết

**Quản lý callback đăng nhập từ trình duyệt hoặc ứng dụng ngoài là bài toán liên kết một phản hồi không tin cậy với một giao dịch xác thực đã khởi tạo**, chứ không chỉ là mở một deep link. Luồng native nên sử dụng **Authorization Code + PKCE** theo hợp đồng provider, giữ **state, code_verifier và nonce** đúng vai trò, kiểm tra **redirect URI, issuer, TTL và tình trạng đã tiêu thụ**, rồi chỉ tạo phiên sau khi **token/session được xác minh**. Trên Android, App Links, Intent và onCreate/onNewIntent cần được gom về một coordinator; trên iOS, ASWebAuthenticationSession, Universal Links và scene callbacks có đường vào khác nhau nhưng cùng phải chống xử lý lặp. **Actor/Mutex, pending auth store và secure storage** bảo vệ trạng thái trong app; IdP/backend bảo vệ token, quyền và transaction; repository/outbox bảo vệ dữ liệu ngoại tuyến qua process death và chuyển tài khoản. Khi có **callback muộn, MFA bị hủy, kết nối yếu hoặc đăng xuất trong lúc browser đang mở**, ứng dụng phải từ chối an toàn, không báo đăng nhập giả và không trộn phiên/dữ liệu giữa các tenant. Thiết kế tốt kết hợp **đúng giao thức, đúng vòng đời, đúng quyền và kiểm thử trên thiết bị thực**, để người dùng có trải nghiệm đăng nhập liền mạch mà không đánh đổi bảo mật hoặc bản nháp công việc.
