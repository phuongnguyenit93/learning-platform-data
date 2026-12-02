# Bảo đảm MFA trên web, ứng dụng di động, API và luồng cũ

Một tổ chức đã bật xác thực đa yếu tố (MFA) tại cổng đăng nhập tập trung. Nhân viên truy cập web phải dùng passkey hoặc mật khẩu kèm mã xác thực. Tuy nhiên, ứng dụng di động vẫn giữ phiên cũ, một API chấp nhận khóa truy cập dài hạn và một hệ thống thư điện tử cũ còn cho đăng nhập bằng mật khẩu ứng dụng. **MFA có mặt ở một cửa đăng nhập không có nghĩa mọi đường truy cập cùng được bảo vệ.**

Vấn đề của **tích hợp hệ thống định danh** là duy trì yêu cầu xác thực nhất quán qua những môi trường có giao thức, phiên và loại chủ thể khác nhau: trình duyệt web, ứng dụng di động, API do người dùng gọi, dịch vụ tự động và hệ thống kế thừa (*legacy*). Mỗi nơi cần phân biệt **ai đã được xác thực, bằng phương thức nào, vào lúc nào, cho tài nguyên và hành động nào**, sau đó quyết định có chấp nhận bằng chứng đó hay phải yêu cầu xác thực bổ sung.

Bài học thuộc module xác thực đa yếu tố, với mục tiêu hiểu bản chất MFA và các yếu tố liên quan. Nội dung là **an toàn thông tin tổng quát**, không phụ thuộc ngôn ngữ lập trình hoặc sản phẩm cụ thể.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Vẽ đường đi của danh tính và bằng chứng xác thực giữa **Identity Provider (IdP)**, ứng dụng web, ứng dụng di động, API và hệ thống cũ.
2. Phân biệt **đã đăng nhập**, **đã dùng MFA**, **đạt mức bảo đảm cần thiết**, **được phép thực hiện hành động** và **đang giữ token/phiên hợp lệ**.
3. Hiểu vai trò của **OIDC/OAuth 2.0, SAML, session cookie, ID token, access token, refresh token** và giới hạn của từng loại bằng chứng.
4. Thiết kế luồng web và mobile an toàn, kể cả **authorization code + PKCE**, bảo vệ callback và lưu trữ phiên.
5. Xác định nơi API phải kiểm tra quyền và mức xác thực; phân biệt **API đại diện người dùng** với **dịch vụ–dịch vụ** không có người dùng hiện diện.
6. Phát hiện **đường đi vòng MFA** qua Basic Authentication, mật khẩu ứng dụng, giao thức cũ, khóa API và quyền truy cập trực tiếp bỏ qua gateway.
7. Thiết kế **step-up**, thời hạn xác thực, chính sách fallback/recovery, xử lý refresh và thu hồi phiên nhất quán.
8. Tạo ma trận kiểm thử cho nhiều kênh, xác định bằng chứng kiểm tra và điều kiện triển khai an toàn.

## 2. Bắt đầu từ ranh giới tin cậy, không bắt đầu từ màn hình đăng nhập

Một triển khai phổ biến gồm những thành phần:

| Thành phần | Vai trò | Trách nhiệm bảo mật |
| --- | --- | --- |
| **Người dùng / authenticator** | Cung cấp mật khẩu, mã OTP, passkey, khóa bảo mật hoặc bằng chứng khác | Kiểm soát authenticator và phản hồi đúng yêu cầu |
| **IdP / Authorization Server (AS)** | Xác thực danh tính, áp dụng chính sách và phát hành assertion/token | Kiểm tra yếu tố, quản lý phiên xác thực và biểu diễn kết quả đáng tin |
| **Ứng dụng web / Relying Party (RP)** | Cung cấp giao diện, sử dụng kết quả xác thực từ IdP | Xác minh kết quả đăng nhập, duy trì phiên và yêu cầu step-up khi cần |
| **Ứng dụng di động** | Ứng dụng gốc (*native app*) chạy trên thiết bị của người dùng | Sử dụng luồng ủy quyền phù hợp, bảo vệ token, không tự khai đã qua MFA |
| **API / Resource Server** | Cung cấp dữ liệu và thao tác nghiệp vụ | Xác minh access token, quyền, ngữ cảnh xác thực và chính sách từng endpoint |
| **Gateway / reverse proxy / broker** | Trung gian kiểm soát một hoặc nhiều đường truy cập | Không để đường trực tiếp hoặc giao thức khác bỏ qua chính sách |
| **Hệ thống cũ** | Ứng dụng/giao thức chưa hỗ trợ hiện đại | Cần được nâng cấp, bao bọc an toàn hoặc kiểm soát ngoại lệ rõ ràng |

~~~text
                 Người dùng và authenticator
                              |
                +-------------+-------------+
                |                           |
           Trình duyệt                 Ứng dụng mobile
                |                           |
                +--------> IdP / AS <-------+
                              |
                   Xác thực + MFA + policy
                              |
          +-------------------+-------------------+
          |                   |                   |
     Web RP / BFF         Access token        SAML / broker
          |                   |                   |
          v                   v                   v
      Web session         API / service       Hệ thống cũ
                              |
                     Kiểm tra quyền và
                     mức xác thực phù hợp
~~~

**Mỗi mũi tên đi qua một ranh giới tin cậy.** Ứng dụng hoặc API không nên tự tin vào nhãn “MFA enabled” do client gửi, cũng không được coi mọi token do IdP phát hành đều mặc nhiên phản ánh một lần MFA vừa diễn ra.

## 3. Năm câu hỏi bắt buộc tại mọi điểm thực thi chính sách

Trước khi cho truy cập tài nguyên, hệ thống cần có câu trả lời phù hợp cho:

1. **Chủ thể là ai?** Người dùng, tài khoản dịch vụ hay tiến trình tự động? Định danh có thuộc đúng tenant/phạm vi không?
2. **Bằng chứng đến từ đâu?** IdP/AS nào phát hành, ứng dụng nào nhận, khóa/signature nào bảo vệ và kết quả nào thực sự được xác minh?
3. **Mức xác thực là gì?** Có bằng chứng về MFA, khả năng chống phishing, user verification hoặc yêu cầu thiết bị theo chính sách không?
4. **Xác thực xảy ra khi nào?** Có đủ mới (*fresh*) cho thao tác nhạy cảm hay chỉ là phiên hoặc refresh token từ trước?
5. **Chủ thể được phép làm gì?** Token có đúng audience, scope/quyền, mục đích và điều kiện nghiệp vụ không?

**Xác thực (*authentication*) khác ủy quyền (*authorization*).** Một người dùng có thể đạt MFA nhưng không có quyền xóa tài khoản của người khác. Một API có thể nhận token hợp lệ nhưng **không đủ bảo đảm xác thực cho thao tác thay khóa bảo mật**.

### 3.1. Thuật ngữ “đã có MFA” phải được định nghĩa chính xác

| Tuyên bố | Có thể đúng trong tình huống nào? | Điều không tự suy ra |
| --- | --- | --- |
| “Tài khoản bật MFA” | Tài khoản có policy hoặc authenticator đã đăng ký | Phiên hiện tại đã dùng MFA |
| “IdP đã xác thực người dùng” | Có sự kiện đăng nhập hợp lệ | Sự kiện đạt mức mạnh mà API cần |
| “Ứng dụng có session” | RP đã cấp trạng thái phiên | Session chưa bị chiếm hoặc đủ mới |
| “Có access token hợp lệ” | Token phù hợp điều kiện xác minh | Có người dùng hiện diện hoặc vừa qua MFA |
| “Thiết bị mở khóa bằng sinh trắc” | Thiết bị đã kiểm tra cục bộ theo cơ chế nào đó | IdP/RP đã nhận được bằng chứng MFA đáng tin |
| “Có passkey được đăng ký” | RP biết credential có thể được dùng | Request hiện tại đã sử dụng passkey với UV theo policy |

## 4. Đặt chính sách bảo đảm theo tài nguyên và hành động

Không phải mọi điểm vào phải yêu cầu cùng một tương tác MFA ở mỗi request. Nhưng phải có **hợp đồng bảo đảm (*assurance contract*)** giữa nơi xác thực và nơi sử dụng kết quả.

Ví dụ phân tầng chính sách **minh họa**, không phải quy định bắt buộc:

| Hành động | Yêu cầu chính sách có thể áp dụng | Điểm thực thi |
| --- | --- | --- |
| Xem thông tin công khai | Không cần đăng nhập | Ứng dụng/API |
| Xem hồ sơ riêng | Phiên xác thực hợp lệ, mức bảo đảm đã được chấp thuận | Web RP và API |
| Xem dữ liệu nhạy cảm | Xác thực mạnh hơn và kiểm tra điều kiện thiết bị khi cần | IdP + RP/API |
| Đổi mật khẩu, email khôi phục, thêm MFA | Xác thực lại đủ mạnh/gần đây, gắn đúng tài khoản và thao tác | Dịch vụ quản lý danh tính |
| Giao dịch giá trị cao | Step-up và có thể xác nhận **nội dung giao dịch cụ thể** | API nghiệp vụ, hệ thống phê duyệt |
| Cấp quyền quản trị | Authenticator mạnh theo policy, kiểm tra quyền và kiểm toán | IdP, cổng quản trị, API |
| Job tự động không có người dùng | Danh tính workload/service được cấp quyền tối thiểu | AS và resource server |

Phân tầng giúp tránh hai sai lầm: **chỉ đặt MFA ở trang login nhưng bỏ qua API nhạy cảm**, hoặc **ép người dùng nhập OTP ở mọi request API**, gây lỗi vận hành mà không cải thiện ràng buộc phiên theo cách có thể kiểm chứng.

### 4.1. Những thuộc tính cần chuẩn hóa thành quyết định chính sách

Một hệ thống tích hợp thường cần biết:

- **Issuer / tenant / subject:** nguồn định danh, phạm vi và tài khoản.
- **Authentication context:** phương thức/mức bảo đảm đã đạt, mức độ chống phishing nếu chính sách yêu cầu.
- **Authentication time:** lần xác thực liên quan đã xảy ra khi nào.
- **Client, audience và scope:** token dành cho ứng dụng/API nào, cho phép quyền gì.
- **Session state:** phiên còn được phép, có bị thu hồi hoặc cần xác thực lại không.
- **Resource/action:** thao tác thực tế đang xin thực hiện và yêu cầu riêng của nó.

Không xem tất cả các thuộc tính này đều có sẵn trong mọi giao thức hay token. **Bên phát hành và bên tiêu thụ phải thống nhất ý nghĩa, cách truyền và điều kiện kiểm tra**.

## 5. OIDC, OAuth 2.0 và SAML: dữ liệu nào nói về MFA?

### 5.1. OIDC: đăng nhập và ngữ cảnh xác thực

OpenID Connect (OIDC) bổ sung lớp định danh trên OAuth 2.0. Trong bối cảnh phù hợp, **ID token** có thể chứa:

| Claim | Ý nghĩa thông thường | Điều phải lưu ý |
| --- | --- | --- |
| `iss` | Issuer phát hành | Chỉ tin issuer được cấu hình |
| `sub` | Định danh chủ thể trong phạm vi issuer | Kết hợp issuer/tenant, tránh gắn nhầm người dùng |
| `aud` | Đối tượng nhận ID token | ID token chủ yếu dành cho OIDC client, không phải access token của API |
| `exp`, `iat` | Hết hạn và thời điểm phát hành token | Không đồng nghĩa thời điểm người dùng xác thực MFA |
| `auth_time` | Thời điểm xác thực người dùng theo thông tin IdP | Có thể không hiện diện; ý nghĩa và freshness phải được kiểm tra |
| `acr` | Lớp/ngữ cảnh xác thực đã đạt | **Giá trị và ánh xạ phụ thuộc IdP/chính sách** |
| `amr` | Các tham chiếu phương thức xác thực | Không tự chuẩn hóa thành một AAL hay mức kháng phishing |

Ví dụ dữ liệu minh họa:

~~~json
{
  "iss": "https://id.example.invalid",
  "sub": "subject-example-581",
  "aud": "web-client-example",
  "auth_time": 1760000000,
  "acr": "urn:example:auth-context:strong",
  "amr": ["pwd", "otp"],
  "exp": 1760003600
}
~~~

Các giá trị chỉ minh họa, **không phải token thật hoặc tên ACR chuẩn áp dụng chung**. Tổ hợp `["pwd", "otp"]` cũng không tự chứng minh phương thức kháng phishing. Bên sử dụng phải dựa vào **hợp đồng với IdP và bằng chứng đã được xác minh**, không tự suy từ tên claim.

### 5.2. Yêu cầu mạnh hơn không chứng minh IdP đã đáp ứng

OIDC có thể hỗ trợ các tham số/yêu cầu như `acr_values`, `max_age` hoặc `prompt=login` trong những tình huống áp dụng. Nhưng:

- **Gửi yêu cầu** mức xác thực cao **không đồng nghĩa** IdP đã đáp ứng và báo đúng mức đó.
- Một IdP có thể có cách hiểu hoặc mức hỗ trợ khác nhau đối với từng tham số.
- Khi policy yêu cầu mức cụ thể, RP phải **kiểm tra kết quả đáng tin** theo hợp đồng; nếu chưa đạt, phải từ chối thao tác hoặc dùng luồng xử lý phù hợp.
- `max_age`/`auth_time` giúp xét **độ mới** của xác thực khi được hỗ trợ đúng; không chứng minh phương thức mạnh nếu không kiểm tra thêm.

### 5.3. SAML: assertion và AuthnContext

Với SAML, Service Provider (SP) cần xác minh assertion, chữ ký và những ràng buộc cần thiết như **issuer, audience, recipient, thời hạn, liên kết yêu cầu/phản hồi và chống phát lại** theo kiểu luồng triển khai.

Thông tin **AuthnContext** có thể mô tả ngữ cảnh xác thực đã thực hiện, nhưng:

- Không phải mọi triển khai đều ánh xạ AuthnContext tới cùng định nghĩa MFA.
- Không nên tin một chuỗi “MFA” trong header hoặc thuộc tính do bên không đáng tin cung cấp.
- Nếu SP cần step-up, phải có cơ chế yêu cầu và **xác nhận kết quả** mà IdP hỗ trợ; không tự xem việc redirect qua SSO là xác thực lại.

**Hệ quả:** cả OIDC và SAML có thể mang thông tin ngữ cảnh xác thực, nhưng **không có phép chuyển đổi tự động, phổ quát từ một claim bất kỳ sang “MFA đạt chuẩn cho mọi thao tác”**.

## 6. Web: bảo đảm MFA xuyên suốt luồng trình duyệt và phiên

### 6.1. Luồng đăng nhập web tham khảo

~~~text
Browser                 Web RP / BFF               IdP
   |                         |                      |
   |--- Mở trang riêng ----->|                      |
   |<--- Chuyển hướng login -|                      |
   |---------------------------------------------->|
   |                                  Xác thực + MFA theo policy
   |<------------------- Authorization response ---|
   |--- Callback có state/code -->|                 |
   |                         |--- Đổi code an toàn->|
   |                         |<-- Token/claims -----|
   |                         | Kiểm tra issuer, aud,
   |                         | nonce/state, thời hạn,
   |                         | ngữ cảnh xác thực
   |<-- Tạo phiên web -------|
   |                         |
   |--- Tác vụ nhạy cảm ---->| Kiểm tra quyền + freshness
   |                         |--- Step-up nếu cần ---> IdP
~~~

Sơ đồ là **luồng khái niệm**, không thay thế bộ kiểm tra OIDC/OAuth 2.0 hoàn chỉnh.

### 6.2. Kiểm soát ở RP

1. Sử dụng giao thức đăng nhập hiện đại được IdP hỗ trợ; quản lý **redirect URI, state, nonce và PKCE** ở nơi thích hợp.
2. Xác minh **ID token** cho mục đích đăng nhập client; không chỉ giải mã và đọc claim mà bỏ kiểm tra chữ ký, issuer, audience, thời hạn và các điều kiện giao thức.
3. Gắn kết quả đăng nhập với **phiên RP**, thực thi chính sách về độ mới và mức xác thực khi tạo hoặc nâng mức phiên.
4. Bảo vệ session cookie theo bối cảnh web, ví dụ thuộc tính `Secure`, `HttpOnly`, `SameSite`, chống CSRF và bảo vệ trước XSS.
5. Không suy “đã dùng MFA” chỉ vì IdP có chính sách MFA trên trang quản trị; cần bằng chứng **phiên này** đạt mức yêu cầu.
6. Xác thực lại/step-up khi người dùng đổi authenticator, cấp quyền hoặc thực hiện tác vụ nhạy cảm.

### 6.3. Cookie, SPA và BFF là các lựa chọn kiến trúc

- **Ứng dụng phía server/BFF:** thường có thể giữ token nhạy cảm ở phía server và trình duyệt chỉ nhận cookie phiên; vẫn phải bảo vệ cookie và CSRF.
- **Single-Page Application (SPA):** có thể nhận token trong trình duyệt tùy thiết kế; cần chú ý XSS, phạm vi token và cơ chế lưu trữ, tránh dùng token dài hạn theo cách khó bảo vệ.
- **Session RP:** có vòng đời riêng so với phiên tại IdP. IdP hết phiên hoặc thay policy **không nhất thiết tự xóa mọi cookie và token của RP**.

**Bảo vệ MFA không dừng ở redirect thành công**; chính RP phải quyết định những tác vụ nào cần mức bảo đảm cao hơn và xử lý phiên khi danh tính hoặc trạng thái tài khoản thay đổi.

## 7. Ứng dụng di động: không biến mở khóa thiết bị thành “MFA đã đạt”

Ứng dụng di động có hai lớp bảo vệ khác nhau:

1. **Xác thực với dịch vụ/IdP:** máy chủ cần bằng chứng đăng nhập, ngữ cảnh MFA và token hợp lệ.
2. **Bảo vệ truy cập cục bộ vào ứng dụng:** khóa màn hình, PIN hoặc sinh trắc có thể giúp giảm việc người cầm thiết bị sử dụng phiên đã lưu.

**Sinh trắc dùng để mở ứng dụng hoặc giải mã token cục bộ không tự chứng minh IdP vừa xác minh MFA.** Nếu thiết kế yêu cầu authenticator mật mã thực hiện user verification và máy chủ kiểm tra assertion tương ứng, đó là một trường hợp khác.

### 7.1. Luồng khuyến nghị ở mức nguyên lý

~~~text
Native mobile app
      |
      | Khởi tạo OAuth/OIDC authorization code + PKCE
      v
Trình duyệt hệ thống / bề mặt ủy quyền được bảo vệ
      |
      v
IdP: xác thực người dùng + MFA khi policy yêu cầu
      |
      v
Redirect về callback đã đăng ký và kiểm tra an toàn
      |
      v
Ứng dụng dùng code + code verifier đổi token
      |
      v
Gọi API với access token đúng audience/scope
      |
      v
API xác minh token và chính sách tài nguyên
~~~

Đối với **public client** như nhiều ứng dụng di động, **PKCE** giúp bảo vệ trao đổi authorization code; ứng dụng không thể xem một client secret nhúng sẵn trong binary như bí mật đáng tin cậy.

### 7.2. Những điểm cần chú ý

- Ưu tiên **trình duyệt hệ thống hoặc cơ chế ủy quyền ngoài ứng dụng phù hợp**, tránh giao diện web nhúng thu thập mật khẩu theo cách làm mất ranh giới IdP.
- Dùng **authorization code với PKCE**, quản lý `state`, redirect URI/callback, xác nhận đúng request trước khi nhận token.
- Kiểm soát rủi ro **deep link/custom scheme bị ứng dụng khác chiếm**; dùng app/universal links được xác minh khi nền tảng hỗ trợ và áp dụng các biện pháp liên quan.
- Lưu token bằng cơ chế bảo vệ thích hợp của nền tảng; hạn chế phạm vi, vòng đời và quyền truy cập; có khả năng thu hồi.
- Khi app được mở bằng sinh trắc, phải phân biệt **“đã mở app”** với **“đã xác thực lại tại IdP”**.
- Đánh giá thiết bị bị mất, đã root/jailbreak hoặc bị mã độc theo **mô hình rủi ro**; tín hiệu thiết bị không tự là yếu tố MFA.

### 7.3. Mobile refresh token và đăng nhập im lặng

Ứng dụng có thể giữ refresh token để lấy access token mới **mà người dùng không nhập lại MFA**. Điều này có thể là hành vi được phép của chính sách phiên, nhưng phải hiểu:

- **Thời điểm phát hành token mới không phải thời điểm MFA mới được thực hiện.**
- Một token mới sinh từ refresh **không tự làm mới `auth_time`** của phiên xác thực gốc.
- Nếu API yêu cầu xác thực rất gần đây, app phải có luồng **reauthentication/step-up** theo policy, không tự tin vào token vừa được refresh.
- Khi đổi MFA, khóa tài khoản hoặc báo mất máy, phải có kế hoạch **thu hồi refresh token và session liên quan**.

### 7.4. Passkey trên mobile

Passkey/WebAuthn có thể cung cấp bằng chứng mật mã gắn với **challenge, RP/origin và thuộc tính UV theo policy**. Nhưng tính chất **device-bound hay syncable**, cách kích hoạt cục bộ và đường recovery phải được xem riêng. “Có Face ID/vân tay” trên màn hình không thay thế kiểm tra assertion ở phía hệ thống.

## 8. API: xác minh token không đồng nghĩa đã thực thi MFA

Một API có thể không thấy trang đăng nhập hoặc tương tác với authenticator. Nó thường nhận **access token** do AS phát hành.

**Resource server phải xác minh token và quyền truy cập cho chính API đó**, thay vì giả định “web/moblie trước đó chắc chắn đã kiểm tra MFA”.

### 8.1. Những điều API cần kiểm tra

| Nhóm kiểm tra | Nội dung |
| --- | --- |
| **Nguồn và tính toàn vẹn** | Issuer đáng tin; chữ ký hoặc introspection hợp lệ theo loại token |
| **Đúng đối tượng** | `aud` hoặc ràng buộc tài nguyên phù hợp API |
| **Đúng thời hạn** | `exp`, `nbf` và điều kiện sử dụng liên quan |
| **Đúng chủ thể** | Người dùng/tenant hoặc client/workload phù hợp |
| **Quyền hạn** | Scope, role, policy nghiệp vụ, quyền trên tài nguyên cụ thể |
| **Mức xác thực** | Bằng chứng đáng tin hoặc kết quả policy rằng phiên người dùng đạt assurance cần thiết |
| **Độ mới** | Thời điểm xác thực liên quan còn đáp ứng hành động không |
| **Trạng thái** | Token/session/credential có bị thu hồi hoặc thay đổi quyền theo policy không |

**Không dùng ID token thay access token** để gọi API chỉ vì ID token có `amr` hoặc `acr`. ID token dành cho OIDC client; API cần access token đúng audience và mô hình xác minh của AS.

### 8.2. Access token không bắt buộc chứa bằng chứng MFA

Không có bảo đảm chung rằng một access token JWT luôn có `acr`, `amr` hoặc `auth_time`. Token cũng có thể là **opaque token** và API phải dùng introspection hoặc cơ chế tin cậy khác.

Cần một **hợp đồng giữa AS/IdP và resource server**:

1. Với token đại diện người dùng, **mức bảo đảm nào** đã được xác minh?
2. Thông tin đó được chuyển tới API bằng **claim, introspection, token exchange** hay quyết định policy đáng tin nào?
3. API kiểm tra **issuer, audience và mức assurance** như thế nào?
4. Nếu thông tin thiếu, không hiểu được hoặc cũ, có **từ chối/step-up** theo policy thay vì tự gắn nhãn MFA không?

### 8.3. Gateway không miễn trách nhiệm cho API

Gateway có thể xác minh token và truyền **ngữ cảnh đã được xác thực** tới dịch vụ phía sau, nhưng phải có ranh giới an toàn:

- Dịch vụ nội bộ chỉ tin header định danh/assurance từ **gateway được xác thực**; không chấp nhận client Internet tự gửi header `X-User-MFA: true`.
- Đường truy cập **trực tiếp tới origin/backend** phải được chặn hoặc kiểm soát tương đương.
- Có chính sách nhất quán khi một API được truy cập từ web, mobile, job tự động hoặc các dịch vụ khác.
- Những API thực hiện hành động nhạy cảm vẫn phải xác minh **ủy quyền nghiệp vụ và yêu cầu step-up** tương ứng.

## 9. API người dùng và API máy–máy không cùng mô hình MFA

Một API có thể được gọi theo hai mô hình rất khác nhau:

| Mô hình | Chủ thể | Cách bảo đảm phù hợp |
| --- | --- | --- |
| **Delegated user access** | Ứng dụng thực hiện thay mặt người dùng | Access token, scope và mức xác thực người dùng/step-up khi cần |
| **Machine-to-machine (M2M)** | Tiến trình/ứng dụng tự động là chủ thể | Danh tính workload, xác thực client mạnh, khóa/chứng chỉ, quyền tối thiểu, token ngắn hạn |
| **On-behalf-of/token exchange** | Dịch vụ trung gian gọi API khác thay người dùng | Giữ ràng buộc chủ thể, audience, delegation và assurance theo hợp đồng |
| **API key tĩnh** | Thường đại diện ứng dụng hoặc tích hợp | Không tự chứng minh có người dùng vừa qua MFA; cần quản lý khóa và scope |

**Không nên ép một tiến trình tự động “nhập OTP của nhân viên” mỗi lần chạy.** MFA mô tả kiểm soát dành cho **xác thực chủ thể là con người** trong những luồng thích hợp; đối với workload không có người dùng hiện diện, cần **workload identity** và bảo vệ máy–máy tương xứng.

### 9.1. Các lựa chọn bảo vệ M2M

- Danh tính ứng dụng rõ ràng, **không dùng chung tài khoản người dùng**.
- Xác thực client bằng phương thức mạnh phù hợp, như **chứng chỉ mTLS** hoặc cơ chế chữ ký khóa riêng theo kiến trúc.
- Token **phạm vi hẹp, đúng audience, thời hạn hợp lý**, có khả năng thu hồi/xoay vòng.
- Phân tách môi trường, quyền và chủ thể vận hành; theo dõi bất thường.
- Chính sách **phê duyệt của người quản trị** khi tạo hoặc thay thông tin xác thực workload, có reauth của người quản trị ở khâu quản lý.

Một API gọi bởi service account không dùng MFA ở mỗi request **không tự là lỗi MFA**; sai lầm là dùng **tài khoản người thật hoặc API key dài hạn** như một đường đi vòng không được quản trị.

### 9.2. Sender-constrained token không tự là MFA

Các cơ chế như **mTLS-bound access token** hoặc **DPoP** có thể ràng buộc quyền sử dụng token với một khóa của client phù hợp, giúp giảm một số kiểu phát lại bearer token. Nhưng chúng **không tự chứng minh người dùng đã qua MFA**; vẫn cần kiểm tra ngữ cảnh người dùng ở nơi policy yêu cầu.

## 10. Step-up: từ một phiên hợp lệ tới quyền thực hiện thao tác nhạy cảm

**Step-up** nâng mức xác thực khi người dùng muốn thực hiện thao tác có rủi ro cao hơn mức đã đạt.

~~~text
Người dùng có phiên thường
            |
            v
Gọi API: "Thêm khóa bảo mật mới"
            |
            v
API kiểm tra quyền và assurance hiện tại
            |
        Đạt policy?
          /      \
        Có       Không
        |          |
        v          v
   Xử lý theo     Trả trạng thái cần
   policy         xác thực tăng cường
                     |
                     v
                Client điều hướng
                về luồng IdP phù hợp
                     |
                     v
              IdP xác thực lại
                     |
                     v
          Client/API kiểm tra kết quả
          mức mới, độ mới, action binding
                     |
                     v
           Thử lại hành động được phép
~~~

### 10.1. Những điều cần bảo vệ

1. **Hành động mục tiêu** phải do server xác định; không tin client khai “đây chỉ là xem hồ sơ” khi API thực tế xóa authenticator.
2. Bằng chứng tăng mức phải gắn với **đúng account, tenant, request và action** trong phạm vi cần thiết.
3. IdP phải cung cấp và RP/API phải xác minh **mức xác thực đã đạt**, không chỉ kết quả “SSO successful”.
4. **Thời gian xác thực** phải đáp ứng yêu cầu freshness; token mới sau refresh không thay thế reauth thật.
5. Phải xử lý người dùng **hủy, thất bại hoặc IdP không hỗ trợ** bằng cách từ chối hành động có kiểm soát.
6. Step-up cho hành động A **không tự cấp quyền** cho hành động B nếu B có yêu cầu khác.

### 10.2. Authentication khác phê duyệt giao dịch

Đối với chuyển tiền, thay chủ tài khoản hoặc cấp quyền quản trị, một lần reauth mạnh có thể **không đủ chứng minh người dùng đã đồng ý với đúng dữ liệu giao dịch**. Nếu threat model yêu cầu **transaction binding**, bằng chứng/phê duyệt phải liên kết được với thông tin quan trọng mà hệ thống sẽ thực thi.

Một thông báo “Approve login” không tự chứng minh người dùng đã chấp thuận **đúng số tiền, người nhận hoặc quyền được cấp**.

## 11. Token, session và độ mới của MFA trên nhiều kênh

Một người dùng có thể có đồng thời:

- Phiên IdP tại trình duyệt.
- Cookie phiên web RP.
- Access token của mobile.
- Refresh token của mobile.
- Access token của ứng dụng BFF gọi API.
- Phiên của hệ thống cũ sau khi qua SSO.

**Những phiên/token này không có cùng thời hạn, cùng trạng thái hoặc cùng mức bảo đảm**.

| Sự kiện | Điều cần xem |
| --- | --- |
| IdP yêu cầu MFA tại login | RP/API có nhận và kiểm tra ngữ cảnh đã đạt không? |
| Web session còn hiệu lực sau nhiều giờ | Tác vụ nhạy cảm có cần reauth không? |
| Mobile tự refresh access token | `auth_time` gốc còn phù hợp không? |
| Người dùng xóa khóa MFA | Các session/token đã cấp có cần bị thu hồi hoặc hạ mức không? |
| Tài khoản bị khóa hoặc quyền bị thu hồi | Có phương thức cập nhật/revocation giữa IdP, RP và API không? |
| Người dùng đăng xuất ở một ứng dụng | Các ứng dụng/phiên khác có cần chấm dứt không? |

### 11.1. Không nhầm phát hành token với xác thực mới

Phát hành access token mới từ refresh token có thể phản ánh **quyền dùng phiên đã tồn tại**, không phải một lần người dùng vừa dùng yếu tố MFA. Nếu API cần “xác thực trong vòng thời gian ngắn gần đây”, phải dựa vào **thời điểm xác thực được tin cậy** và chính sách, không dùng `iat` như bản thay thế tùy tiện cho `auth_time`.

### 11.2. Logout không phải lúc nào cũng lan truyền toàn hệ thống

Một ứng dụng xóa cookie của chính nó không nhất thiết thu hồi refresh token tại AS hay session của ứng dụng khác. Ngược lại, IdP đóng phiên không nhất thiết mọi API lập tức từ chối access token đã phát hành nếu token vẫn hợp lệ và không có kiểm tra trạng thái bổ sung.

Vì vậy, cần chiến lược **thời hạn token, thu hồi, kiểm tra rủi ro, logout và back-channel/event notification** theo những chức năng hệ thống thực sự hỗ trợ. Không hứa “logout everywhere” nếu chưa kiểm thử tất cả đường truy cập.

## 12. Luồng cũ: nơi MFA dễ bị đi vòng nhất

Hệ thống cũ có thể không hỗ trợ chuyển hướng trình duyệt, passkey hoặc SSO hiện đại. Những đường truy cập này cần kiểm kê riêng.

| Đường cũ/tích hợp | Vấn đề MFA thường gặp | Hướng xử lý |
| --- | --- | --- |
| **HTTP Basic Authentication** | Gửi lại user/password, không có bước MFA tương tác phù hợp | Thay bằng cơ chế hiện đại hoặc chặn với người dùng nhạy cảm |
| **POP/IMAP/SMTP AUTH kiểu mật khẩu** | Client cũ đăng nhập trực tiếp không qua luồng MFA web | Chuyển sang cơ chế xác thực hiện đại nếu hệ thống hỗ trợ, hạn chế/tắt đường cũ |
| **Application password** | Bí mật dài hạn có thể dùng thay MFA tương tác | Loại bỏ hoặc kiểm soát ngoại lệ có thời hạn, phạm vi hẹp và giám sát |
| **OAuth password grant / luồng thu thập mật khẩu trực tiếp** | Không phù hợp nhiều chính sách MFA hiện đại và làm lộ mật khẩu cho client | Chuyển sang authorization code/luồng phù hợp nền tảng |
| **Legacy SSO/reverse-proxy portal** | MFA chỉ ở cửa trước, backend vẫn chấp nhận truy cập trực tiếp | Chặn direct origin; bảo vệ đường tin cậy và giao thức |
| **Khóa API tĩnh của người dùng** | Có thể gọi API lâu dài sau khi web login bật MFA | Chuyển sang token scoped/short-lived và chính sách workload hoặc delegated access |
| **Ứng dụng batch/agent dùng mật khẩu người dùng** | Không có người dùng hiện diện để đáp ứng MFA | Tạo danh tính dịch vụ riêng, thay cơ chế xác thực và quyền |
| **Đường admin/khôi phục cũ** | Có thể reset tài khoản hoặc xóa MFA qua API cũ | Áp dụng reauth/recovery policy và quyền kiểm soát tương đương |

**Quan trọng:** đặt MFA trước một cổng web không tự bảo vệ những giao thức **kết nối thẳng tới dịch vụ phía sau**. Nơi thực thi thực tế là **tất cả đường có thể cấp quyền hoặc thay đổi tài khoản**.

### 12.1. App password không phải “MFA đã thành công ở mọi request”

Một hệ thống có thể cấp *app password* sau khi người dùng vượt MFA một lần. Sau đó client cũ dùng app password nhiều lần mà không có sự hiện diện của người dùng hoặc bằng chứng MFA mới. Đây là **một bí mật truy cập lâu dài**, cần quản lý theo phạm vi, thời gian, quyền và rủi ro; không được dùng nó như chứng cứ “MFA luôn được áp dụng”.

### 12.2. Gateway chỉ hữu ích khi không có cửa sau

Giả sử hệ thống cũ đặt sau reverse proxy yêu cầu MFA. Nếu người dùng hoặc ứng dụng bên ngoài vẫn truy cập được **địa chỉ origin trực tiếp, một port quản trị, hoặc một API không đi qua proxy**, chính sách có thể bị đi vòng.

Phải kiểm tra **đường mạng, DNS/endpoint, giao thức phụ, internal/external access, header tin cậy và quyền thao tác**, không chỉ thử một URL đăng nhập.

## 13. Lộ trình xử lý legacy: kiểm kê, chặn, chuyển đổi, ngoại lệ

Một chương trình tích hợp MFA đa kênh nên làm theo trình tự:

1. **Lập danh mục đường vào:** web, mobile, API, CLI, email protocol, admin endpoint, VPN, job tự động và recovery.
2. **Xác định chủ thể:** người thật, tài khoản dùng chung, service account hay workload.
3. **Xác định cách xác thực:** mật khẩu, app password, API key, token OAuth, SAML, cookie hoặc chứng chỉ.
4. **Gắn nhãn rủi ro:** tài nguyên có thể đọc/ghi, quyền thay MFA, tác động và khả năng phishing.
5. **Tắt đường đi vòng không cần thiết** và chuyển client sang phương thức hỗ trợ chính sách tương ứng.
6. **Thay thông tin xác thực dài hạn** bằng credential/token quản lý được với scope, hạn dùng và xoay vòng.
7. **Kiểm thử direct access** và mọi giao thức phụ trước khi tuyên bố MFA được thực thi.
8. **Quản trị ngoại lệ:** có chủ sở hữu, lý do, phạm vi, biện pháp bù trừ, ngày hết hạn và kế hoạch loại bỏ.

### 13.1. Ngoại lệ cần minh bạch

Không phải mọi hệ thống cũ đều có thể thay ngay. Trong giai đoạn chuyển đổi, có thể cần biện pháp như:

- Chỉ cho phép nguồn mạng/thiết bị được quản lý phù hợp; không xem IP allowlist là MFA.
- Tách tài khoản tích hợp có quyền tối thiểu, không dùng tài khoản quản trị cá nhân.
- Giới hạn endpoint, chức năng và thời gian sử dụng.
- Giám sát bất thường, xoay vòng thông tin xác thực và ghi audit.
- Đặt **ngày phải đánh giá lại/loại bỏ ngoại lệ**.

**Biện pháp bù trừ giảm rủi ro chứ không tự biến giao thức cũ thành MFA.** Báo cáo bảo đảm cần tách rõ phạm vi đã đáp ứng và phạm vi còn ngoại lệ.

## 14. Kiến trúc kiểm soát thống nhất nhưng có thực thi tại từng nơi

Đối với tổ chức nhiều ứng dụng, một mô hình khả thi là **IdP làm nơi xác thực tập trung**, RP/API dùng chung **policy mapping** và mỗi bên thực thi quyết định phù hợp.

~~~text
                  Chính sách bảo đảm danh tính
                  account + resource + action
                              |
                              v
                 IdP / AS / Policy service
                   |       |        |
                   v       v        v
                  Web    Mobile    Broker/SSO
                   |       |        |
                   +---+---+        |
                       |            |
                       v            v
                   API Gateway   Legacy adapter
                       |            |
                       v            v
                 Resource servers   Backend cũ
                       |
                Quyền + assurance +
                freshness + trạng thái
~~~

**Tập trung định danh không đồng nghĩa tập trung mọi quyết định ủy quyền vào một chỗ.** Mỗi resource server vẫn phải bảo vệ thao tác nghiệp vụ, xác định tài nguyên đích và không chấp nhận bằng chứng không phù hợp.

### 14.1. “Hợp đồng” giữa các bên

Tối thiểu phải thống nhất:

| Chủ đề | Câu hỏi cần chốt |
| --- | --- |
| **Issuer đáng tin** | IdP/AS nào được phép phát hành kết quả cho ứng dụng này? |
| **Định danh** | `sub` được ánh xạ với tài khoản/tenant nội bộ thế nào? |
| **Mức assurance** | Giá trị `acr`/`amr` hoặc policy outcome nào có ý nghĩa gì? |
| **Freshness** | Điểm nào tạo/kiểm tra thời điểm xác thực và hạn chấp nhận? |
| **Token use** | ID token cho client; access token cho API nào và scope nào? |
| **Step-up** | Ai yêu cầu, ai xác nhận đã đạt và cách trở lại hành động ban đầu? |
| **Revocation** | Khi đổi MFA/khóa tài khoản, token và phiên nào bị ảnh hưởng? |
| **Legacy** | Những đường nào được phép, ai quản lý ngoại lệ và khi nào dừng? |

Nếu không có hợp đồng này, hai ứng dụng có thể cùng hiển thị **“MFA successful”** nhưng một bên tin một mã SMS cũ, bên kia yêu cầu passkey có UV và ràng buộc origin — mức bảo vệ thực tế không tương đương.

## 15. Ví dụ kiểm tra chính sách cho API nhạy cảm

Giả sử một API cho phép đọc hồ sơ hoặc thay authenticator. Dưới đây là **giả mã để diễn giải policy**, không phải một thư viện bảo mật hoặc mã triển khai:

~~~text
function authorize_api_call(request):
    token = validate_access_token_or_introspect(request)
    if not token.valid:
        deny("invalid token")

    if not trusted_issuer(token.issuer):
        deny("untrusted issuer")
    if not intended_for_this_api(token.audience):
        deny("wrong audience")
    if not authorized_for_resource(token.subject, request.resource, request.action):
        deny("insufficient permission")

    if request.action == "read_profile":
        allow_if_baseline_policy_satisfied(token)

    if request.action == "replace_authenticator":
        context = resolve_trusted_authentication_context(token)
        if context.missing_or_ambiguous:
            require_step_up_or_deny()
        if not context.meets_required_strength:
            require_step_up_or_deny()
        if not context.authentication_recent_enough:
            require_reauthentication()
        if not change_request_bound_to_account_and_action(request, context):
            deny("wrong binding")
        allow_only_after_change_policy_and_new_factor_proof()

    deny("unrecognized action")
~~~

Những hàm như `resolve_trusted_authentication_context` tượng trưng cho **hợp đồng đáng tin với AS/IdP**; không phải đọc một header từ trình duyệt hoặc mặc nhiên mong access token chứa `amr`.

**Đối với token của workload**, API cần một nhánh policy riêng dựa trên **danh tính và quyền của service**, thay vì ép mọi client credentials token phải có `auth_time` của người dùng.

### 15.1. Đầu ra khi cần step-up

Khi client thiếu assurance, API cần phản hồi có cấu trúc theo **hợp đồng triển khai** để client biết phải thực hiện bước tăng xác thực. Không nên:

- Tự gửi mật khẩu hoặc OTP đến API nghiệp vụ để “chữa” access token thiếu MFA.
- Cho client tự ghi `mfa=true` rồi thử lại.
- Lặng lẽ bỏ yêu cầu assurance khi IdP không sẵn sàng.
- Mặc định request ban đầu đã được người dùng phê duyệt nếu sau đó có một lượt login chung không gắn với đúng hành động.

## 16. Bảo vệ toàn bộ chuỗi: ví dụ web → API, mobile → API

### 16.1. Web có MFA nhưng API bỏ kiểm tra

Người dùng vào trang quản trị qua SSO, phải dùng MFA. Trang web gọi API để xóa khóa đăng nhập. API chỉ kiểm tra **token còn hạn** và **scope chung**, không kiểm tra quyền trên tài khoản đích hoặc mức xác thực gần đây.

**Điểm yếu:** chính sách được áp dụng ở **màn hình web**, nhưng endpoint có ảnh hưởng trực tiếp chưa kiểm tra mức bảo đảm cho thao tác. Một client khác có token đủ scope có thể gọi API mà không qua cùng UI.

**Khắc phục:** bảo vệ **ngay tại API/gateway đáng tin**, kiểm tra quyền, assurance và freshness, rồi yêu cầu step-up phù hợp trước khi thay credential.

### 16.2. Mobile có sinh trắc mở ứng dụng nhưng API không thấy MFA

Ứng dụng yêu cầu Face ID/vân tay để mở giao diện, nhưng API nhận access token được cấp sau một lần đăng nhập bằng mật khẩu trước đó. Đội phát triển ghi “đã có sinh trắc nên API đã có MFA”.

**Điểm yếu:** kiểm tra sinh trắc cục bộ chưa được chứng minh ở **ranh giới xác thực của AS/API**.

**Khắc phục:** nếu hành động cần assurance cao, phải dùng cơ chế đăng nhập hoặc step-up có **bằng chứng được IdP/RP/API tin cậy**; khóa ứng dụng bằng sinh trắc vẫn là lớp bảo vệ cục bộ hữu ích, nhưng không được gán sai vai trò.

### 16.3. Web hiện đại nhưng giao thức cũ còn chạy

Ứng dụng web dùng passkey với UV, trong khi một client đồng bộ cũ dùng mật khẩu ứng dụng để lấy cùng dữ liệu.

**Điểm yếu:** chính sách ở cửa web không kiểm soát được **đường xác thực cũ**.

**Khắc phục:** kiểm kê đường truy cập dữ liệu, vô hiệu hóa hoặc thay client cũ bằng xác thực hiện đại; nếu chưa thể, quản lý ngoại lệ hạn chế phạm vi và có kế hoạch loại bỏ.

## 17. Recovery, fallback và tính nhất quán của MFA

Một hệ thống có thể yêu cầu passkey cho web nhưng lại cho **khôi phục toàn bộ tài khoản chỉ bằng email**. Khi đó kẻ tấn công có thể bỏ qua luồng mạnh bằng cách yêu cầu reset.

Những đối tượng cần kiểm soát trên mọi kênh:

- **Đăng ký yếu tố đầu tiên:** xác minh đúng người có quyền gắn authenticator.
- **Thêm/thay/xóa yếu tố:** reauth/step-up đủ mạnh, ràng buộc đúng thao tác.
- **Khôi phục khi mất thiết bị:** quy trình độc lập, xác minh phù hợp rủi ro và có audit.
- **Phương thức dự phòng:** không làm mất yêu cầu bảo đảm của tài khoản nhạy cảm ngoài chính sách.
- **Thông báo thay đổi:** người dùng biết credential/kênh nào vừa được thêm hoặc bị thay.
- **Thu hồi phiên/token:** không nhầm xóa authenticator với chấm dứt mọi quyền truy cập đang hoạt động.

**Phương thức yếu nhất còn được phép dùng để đạt cùng quyền** thường là một phần quan trọng trong rủi ro tổng thể. Nhưng không phải mọi lựa chọn dự phòng đều phải giống nhau: có thể có một **luồng recovery đặc biệt, kiểm soát chặt hơn về bằng chứng và phê duyệt**, thay cho yêu cầu tương tác MFA thông thường.

## 18. Quan sát và kiểm toán xuyên kênh

Muốn tuyên bố MFA được áp dụng nhất quán, tổ chức cần đối chiếu **sự kiện xác thực, phát hành token, truy cập tài nguyên và thay đổi yếu tố**.

| Sự kiện | Dữ liệu nên có | Mục đích |
| --- | --- | --- |
| Xác thực tại IdP | Chủ thể, phương thức/mức đạt, thời điểm, policy | Căn cứ cho assurance |
| RP tạo session | Ứng dụng, account/tenant, liên kết với auth event | Truy vết phiên web |
| Mobile token issuance/refresh | Client, grant type, issuer, quyền, thời gian | Phân biệt login với refresh |
| API request nhạy cảm | API/action, account, client, policy outcome | Kiểm tra assurance thực tế tại điểm thực thi |
| Step-up | Lý do, request/action, kết quả và thời gian xác thực | Chứng minh nâng mức trước thao tác |
| Legacy protocol access | Giao thức, tài khoản/service, exception ID | Nhận diện đường chưa có MFA |
| Enrollment/recovery | Authenticator được thêm/xóa, nguồn xác minh | Điều tra thay đổi quyền đăng nhập |
| Revocation/logout | Token/phiên thuộc phạm vi nào đã được xử lý | Tránh tuyên bố thu hồi vượt quá hiệu lực |

Không ghi password, OTP đang hiệu lực, seed TOTP, private key, recovery code hoặc raw access/refresh token vào log. Cần quản lý **định danh liên kết, quyền xem log, thời hạn lưu và quyền riêng tư** theo chính sách.

### 18.1. Đo khoảng trống chính sách

Thay vì chỉ đo “tỷ lệ tài khoản bật MFA”, nên theo dõi:

- Tỷ lệ **đường truy cập có enforcement MFA/assurance** cho người dùng nhạy cảm.
- Số **API endpoint nhạy cảm** có kiểm tra đúng quyền và freshness.
- Số **legacy clients/giao thức** vẫn dùng mật khẩu hoặc app password.
- Tỷ lệ **mobile session** có thể tiếp tục truy cập sau thay đổi credential rủi ro cao.
- Số **ngoại lệ đang hoạt động** và thời gian còn lại trước khi hết hạn.
- Tần suất **step-up không đạt** hoặc fallback về đường yếu.

## 19. Ma trận kiểm thử tích hợp nhiều kênh

Thực hiện với **tài khoản, ứng dụng, API và môi trường thử nghiệm được cấp quyền**. Mục tiêu là xác nhận **policy có hiệu lực tại mọi đường truy cập**, không phải tìm cách truy cập hệ thống người khác.

| ID | Phép thử | Kỳ vọng |
| --- | --- | --- |
| **T1** | Đăng nhập web bằng phương thức đạt mức policy | RP tạo session hợp lệ, lưu đúng ngữ cảnh đã xác minh |
| **T2** | IdP trả `acr` thiếu/không đúng mức yêu cầu | RP không tự coi MFA đã đạt |
| **T3** | Token OIDC sai issuer, audience hoặc hết hạn | Bị từ chối |
| **T4** | SAML assertion sai signature/audience hoặc bị phát lại | Bị từ chối |
| **T5** | Web session cũ gọi thao tác đổi MFA | Phải step-up/reauth theo policy |
| **T6** | Người dùng hủy step-up | Thao tác nhạy cảm không được thực thi |
| **T7** | SPA/mobile gửi cờ client `mfa=true` | Không ảnh hưởng quyết định server |
| **T8** | Mobile dùng authorization code + PKCE | Code/callback/state được kiểm tra; token đúng client và quyền |
| **T9** | Mobile chỉ mở khóa cục bộ bằng sinh trắc | Không được tự nâng assurance server |
| **T10** | Mobile refresh token khi auth_time quá cũ | Endpoint yêu cầu freshness vẫn đòi reauth |
| **T11** | Gọi API với ID token thay access token | API từ chối token không đúng đối tượng |
| **T12** | Gọi API bằng access token đúng signature nhưng sai audience | Bị từ chối |
| **T13** | API có token hợp lệ nhưng thiếu assurance cho thay credential | Từ chối hoặc yêu cầu step-up |
| **T14** | Token client credentials gọi API chỉ dành cho người dùng | Bị từ chối nếu policy không cho phép workload |
| **T15** | Workload hợp lệ gọi API máy–máy | Được kiểm tra theo chính sách service identity, không yêu cầu OTP người dùng |
| **T16** | Client tự gửi header `X-User-MFA: true` tới backend | Không được tin nếu không có nguồn xác thực phù hợp |
| **T17** | Truy cập trực tiếp backend bỏ qua reverse proxy | Bị chặn hoặc áp dụng kiểm soát tương đương |
| **T18** | Basic auth/app password/giao thức cũ tới tài nguyên nhạy cảm | Bị vô hiệu hoặc đúng ngoại lệ được quản lý |
| **T19** | Đổi passkey, thu hồi phiên liên quan | Kiểm tra phạm vi token/session thực sự bị thu hồi |
| **T20** | Cùng người dùng ở hai tenant | Không ánh xạ sai `sub`, quyền hoặc assurance giữa tenant |
| **T21** | Recovery bằng đường yếu hơn policy | Không tự cấp quyền thay MFA |
| **T22** | Request thao tác A sau step-up cho thao tác B | Không mặc định tái sử dụng phê duyệt sai ngữ cảnh |
| **T23** | IdP/AS hoặc kho trạng thái assurance không khả dụng | API nhạy cảm không mặc định cho phép khi thiếu bằng chứng |
| **T24** | Mobile/web và legacy cùng truy cập một tài nguyên | Chính sách tối thiểu được thực thi nhất quán tại resource |

### 19.1. Bằng chứng cần lưu khi kiểm thử

- Bản đồ đường truy cập **web/mobile/API/legacy** và endpoint đã kiểm tra.
- Policy version, **issuer/tenant**, loại token hoặc assertion.
- Kết quả **đạt/chưa đạt assurance**, freshness, quyền và hành động.
- Trạng thái **session/token** trước và sau thu hồi hoặc step-up.
- Những đường bị từ chối do legacy, header giả hoặc truy cập trực tiếp.
- Các ngoại lệ được phê duyệt và điều kiện kết thúc.

Không lưu token có thể sử dụng lại vào báo cáo kiểm thử. Dùng **tham chiếu đã che, log sự kiện và kết quả xác minh**.

## 20. Những lỗi thiết kế thường gặp

1. **“Web đã bật MFA nên API cũng có MFA.”** API phải xác minh token, quyền, assurance/freshness theo hành động; web UI không bảo vệ endpoint trực tiếp.
2. **“Access token hợp lệ nghĩa là vừa qua MFA.”** Token có thể được cấp từ phiên cũ hoặc grant không liên quan người dùng.
3. **“ID token có `amr` thì đưa thẳng cho API.”** ID token không thay access token đúng audience.
4. **“`acr_values` được gửi tức là đã đạt ACR yêu cầu.”** Phải kiểm tra kết quả được IdP bảo đảm.
5. **“`iat` mới nghĩa là `auth_time` mới.”** Refresh có thể phát hành token mới mà không xác thực lại.
6. **“Mở ứng dụng di động bằng vân tay là MFA ở server.”** Đây có thể chỉ là kiểm soát cục bộ.
7. **“Client secret nhúng trong mobile app là bí mật không ai lấy được.”** Public client không thể dựa vào bí mật nhúng như bảo đảm tương đương confidential client.
8. **“Gateway đã kiểm tra MFA nên backend được tin mọi header.”** Chỉ tin ngữ cảnh từ đường kết nối được bảo vệ; chặn direct origin.
9. **“Service account phải nhập OTP để job tự động chạy.”** Dùng danh tính workload và quản trị quyền phù hợp.
10. **“Mật khẩu ứng dụng là cách MFA cho client cũ.”** Thường là bí mật truy cập dài hạn, không chứng minh MFA ở từng request.
11. **“MFA mạnh tại login đủ cho thay yếu tố.”** Thay authenticator thường cần reauth/step-up và quyền riêng.
12. **“Đăng xuất web là đã thu hồi mọi access token.”** Phải kiểm tra vòng đời và cơ chế revoke của từng nơi.
13. **“SAML/SSO thành công đồng nghĩa đã dùng MFA.”** AuthnContext và chính sách cần được ánh xạ và kiểm tra.
14. **“Ngoại lệ legacy không có vấn đề vì đặt trong mạng nội bộ.”** Đường nội bộ vẫn cần xác thực, quyền, giám sát và ràng buộc phạm vi.

## 21. Bài tập vận dụng

### Bài 1 — Vẽ ma trận đường truy cập

Một tổ chức có cổng web nhân sự, ứng dụng di động, API quản lý hồ sơ và client thư điện tử cũ. Hãy lập bảng:

| Đường | Chủ thể | Giao thức/token | Nơi thực thi MFA/assurance | Đường đi vòng tiềm năng |
| --- | --- | --- | --- | --- |
| Web | ? | ? | ? | ? |
| Mobile | ? | ? | ? | ? |
| API người dùng | ? | ? | ? | ? |
| API máy–máy | ? | ? | ? | ? |
| Legacy | ? | ? | ? | ? |

Đề xuất phương án **loại bỏ hoặc kiểm soát** mỗi đường đi vòng.

### Bài 2 — Đánh giá ngữ cảnh xác thực

IdP trả một ID token có `acr` cho phiên đăng nhập web; access token gọi API **không chứa `acr` hoặc `auth_time`**. API cần bảo đảm xác thực gần đây trước khi cho đổi MFA.

Hãy mô tả **hợp đồng tin cậy** cần xây giữa AS, RP và API, phương thức API nhận assurance và điều kiện từ chối khi dữ liệu thiếu.

### Bài 3 — Mobile và refresh token

Ứng dụng di động đã đăng nhập bằng MFA hai ngày trước. Hôm nay app dùng refresh token lấy access token mới, rồi yêu cầu chuyển quyền quản trị.

Giải thích vì sao **token mới không thay thế bước xác thực lại**, và vẽ luồng step-up phù hợp.

### Bài 4 — Gateway với backend cũ

Một portal dùng MFA nhưng backend cũ còn cho Basic Authentication từ mạng nội bộ. Hãy lập danh sách **đường mạng, giao thức, quyền và endpoint** phải kiểm tra trước khi tuyên bố portal bảo vệ toàn bộ backend.

### Bài 5 — Service account

Một batch job dùng tài khoản người thật và mật khẩu ứng dụng để truy cập API. Hãy đề xuất chuyển sang **service identity**, token scoped, cơ chế xác thực workload, quyền tối thiểu, giám sát và quy trình xử lý khóa bị lộ.

### Bài 6 — Thiết kế kiểm thử

Chọn tám ca từ mục 19, ghi **tiền điều kiện, request/tình huống, kết quả IdP, kiểm tra API, trạng thái session và evidence**. Bao gồm ít nhất một ca sai audience, một ca thiếu step-up và một ca legacy bypass.

## 22. Câu hỏi tự kiểm tra

**Hỏi:** Nếu mọi người phải dùng MFA khi mở web, API có thể chỉ kiểm tra access token còn hạn không?

**Đáp:** Không phải trong mọi trường hợp. API còn cần đúng issuer, audience, quyền và **mức xác thực/freshness** theo từng thao tác; token có thể xuất phát từ nguồn hoặc phiên khác.

**Hỏi:** Vì sao `acr` hoặc `amr` không được diễn giải giống nhau ở mọi IdP?

**Đáp:** Các giá trị và chính sách ánh xạ có thể khác nhau. Bên tiêu thụ phải thống nhất **hợp đồng ngữ nghĩa với IdP**, kiểm tra tính tin cậy và đáp ứng policy thay vì suy từ một chuỗi.

**Hỏi:** Có thể gửi ID token đến API vì nó có thông tin MFA không?

**Đáp:** Không nên. API sử dụng **access token dành đúng resource server**, rồi lấy hoặc xác minh assurance qua cơ chế đáng tin đã thống nhất.

**Hỏi:** Người dùng mở khóa mobile app bằng sinh trắc có nghĩa API vừa xác minh MFA không?

**Đáp:** Không. Đó có thể chỉ là xác minh cục bộ. Cần bằng chứng xác thực mà AS/RP/API thực sự tin và kiểm tra.

**Hỏi:** OAuth authorization code + PKCE thay thế MFA không?

**Đáp:** Không. Đây là luồng ủy quyền và biện pháp bảo vệ trao đổi code; **MFA là chính sách xác thực người dùng** được IdP thực hiện khi cần.

**Hỏi:** Tại sao refresh token mới không chứng minh MFA vừa diễn ra?

**Đáp:** Refresh có thể cấp access token mới dựa trên phiên/ủy quyền cũ mà không có tương tác người dùng. Phải xét **thời điểm xác thực thực** và yêu cầu step-up khi cần.

**Hỏi:** Một job không có người dùng hiện diện nên dùng MFA thế nào?

**Đáp:** Không ép OTP thủ công vào từng lần chạy. Dùng **danh tính workload/service**, xác thực client mạnh, token scope hẹp, vòng đời credential được quản lý và kiểm soát quản trị viên khi cấp quyền.

**Hỏi:** Vì sao app password của client cũ có thể là đường đi vòng?

**Đáp:** Nó có thể cấp quyền lâu dài bằng một bí mật mà không thực hiện MFA tương tác ở từng phiên, dù web bắt buộc MFA. Cần loại bỏ/chuyển đổi hoặc quản trị ngoại lệ rõ ràng.

**Hỏi:** MFA ở reverse proxy đã đủ để bảo vệ backend chưa?

**Đáp:** Chỉ khi các đường truy cập liên quan thực sự bị buộc qua kiểm soát hoặc được bảo vệ tương đương. Direct origin, port khác, API và header giả có thể làm lộ khoảng trống.

**Hỏi:** Xóa passkey tại IdP có tự thu hồi toàn bộ session API đang có không?

**Đáp:** Không chắc. Credential, phiên IdP, cookie RP, access/refresh token và session legacy có vòng đời riêng; cần quy trình thu hồi theo phạm vi đã kiểm chứng.

## 23. Tổng kết

Để **bảo đảm MFA trên web, di động, API và luồng cũ**, phải bảo vệ toàn bộ **đường xác thực đến tài nguyên**, không chỉ màn hình đăng nhập:

1. **Xác lập hợp đồng IdP–ứng dụng–API:** nguồn danh tính, phương thức/mức xác thực, thời điểm và phạm vi tin cậy.
2. **Web:** kiểm tra OIDC/SAML đúng giao thức, bảo vệ session và reauth cho thao tác nhạy cảm.
3. **Mobile:** dùng luồng ủy quyền phù hợp và PKCE, bảo vệ callback/token, tách sinh trắc mở ứng dụng khỏi MFA được server xác minh.
4. **API:** xác minh access token đúng audience, quyền và assurance/freshness; không tin client header hay sự tồn tại của web UI.
5. **M2M:** dùng service/workload identity và quyền tối thiểu, không mô phỏng MFA người dùng bằng OTP thủ công.
6. **Legacy:** kiểm kê và đóng các đường Basic Auth, app password, API key hoặc direct backend có thể bỏ qua policy; quản lý ngoại lệ có thời hạn.
7. **Vòng đời:** step-up, recovery, thu hồi token/session, audit và kiểm thử xuyên kênh phải thống nhất với rủi ro.

**Ghi nhớ:** **MFA là thuộc tính của bằng chứng xác thực và chính sách đã thực sự được kiểm tra cho một đường truy cập, không phải nhãn gắn vào tài khoản hoặc màn hình đăng nhập.** Một cổng web có MFA không bảo vệ API thiếu kiểm soát, một token mới không chứng minh xác thực mới, và một ứng dụng di động mở bằng vân tay không tự tạo MFA tại server. Chỉ khi **mọi đường tới tài nguyên nhạy cảm** được kiểm kê, ràng buộc đúng danh tính, kiểm tra đúng mức bảo đảm và có chính sách khôi phục/thu hồi nhất quán, hệ thống mới có thể tuyên bố bảo vệ MFA một cách có cơ sở.
