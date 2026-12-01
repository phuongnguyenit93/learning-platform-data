# Ghi nhận thời điểm, phương thức và mức bảo đảm xác thực trong phiên

## 1. Bài toán: “đã đăng nhập” chưa đủ để quyết định có cho phép thao tác

Một người dùng đã đăng nhập thành công vào hệ thống quản lý bằng mật khẩu lúc 08:00. Đến 10:00, người đó muốn thay khóa bảo mật hoặc xuất dữ liệu nhạy cảm. Ứng dụng nhìn thấy **cookie phiên còn hiệu lực** và một trường `mfa_enabled = true` trong hồ sơ tài khoản. Nhưng hai thông tin này không trả lời được:

- Người dùng **đã thật sự hoàn thành MFA trong phiên này** hay chỉ từng đăng ký một phương thức MFA?
- Phương thức nào đã được kiểm chứng: mật khẩu, TOTP, khóa FIDO2 có User Verification (UV), hay một quy trình khôi phục?
- Lần xác thực đủ mạnh đó diễn ra **lúc nào**? Có còn đủ mới cho hành động hiện tại không?
- Kết quả đáp ứng **mức bảo đảm xác thực** nào? Ai đánh giá và xác nhận mức đó?
- Nếu ứng dụng nhận đăng nhập qua **Single Sign-On (SSO)**, nó có thể tin thông tin nào từ nhà cung cấp danh tính?

Muốn trả lời đúng, hệ thống phải ghi nhận **ngữ cảnh xác thực của phiên** (*session authentication context*): sự kiện xác thực đã xảy ra, thời gian, bằng chứng/phương thức đã kiểm chứng, mức bảo đảm có căn cứ và hiệu lực của trạng thái phiên. Sau đó, mỗi hành động cần quyền cao có thể đối chiếu ngữ cảnh đó với **chính sách truy cập**.

Bài thuộc chương **Phiên xác thực và liên kết định danh** trong module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, nhằm **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Phạm vi là **an ninh xác thực tổng quát**, không gắn với ngôn ngữ lập trình, nền tảng hay nhà cung cấp cụ thể.

Sau bài học, bạn có thể:

1. Phân biệt **sự kiện xác thực**, **phiên IdP**, **phiên ứng dụng**, **token** và **quyền truy cập**.
2. Ghi nhận đúng **thời điểm**, **phương thức**, **mức bảo đảm** và **nguồn tin cậy** của lần xác thực.
3. Phân biệt `auth_time`, `iat`, `exp`, thời gian hoạt động cuối và thời gian cần xác thực lại.
4. Hiểu vai trò và giới hạn của `amr`, `acr`, `auth_time` trong **OpenID Connect (OIDC)** và thông tin tương ứng trong **SAML**.
5. Thiết kế **reauthentication/step-up** khi mức bảo đảm chưa đủ hoặc xác thực đã quá cũ.
6. Ngăn **hạ mức bảo đảm**, dùng nhầm trạng thái giữa tài khoản/phiên và lạm dụng phiên sau MFA.
7. Tạo checklist xác minh, ca kiểm thử và nhật ký đủ để kiểm toán mà không làm lộ bí mật.

> **Nguyên tắc:** “Phiên đang hoạt động”, “tài khoản đã bật MFA” và “phiên đã xác thực ở mức bảo đảm phù hợp, đủ mới” là **ba nhận định khác nhau**. Chỉ nhận định thứ ba mới giải quyết trực tiếp yêu cầu bảo đảm của một hành động nhạy cảm.

## 2. Những đối tượng phải tách bạch

| Đối tượng | Chức năng | Ví dụ | Không được suy ra |
| --- | --- | --- | --- |
| **Authentication event** | Một lần verifier thực sự kiểm tra bằng chứng | Mật khẩu và FIDO2 được xác minh lúc 09:00 | Tự động có phiên không hết hạn |
| **Authenticator/credential** | Phương tiện/bí mật tạo bằng chứng | Khóa bảo mật, TOTP authenticator, passkey | Đã được sử dụng chỉ vì có trong hồ sơ |
| **Authentication context** | Thuộc tính của lần xác thực đã được chấp nhận | Thời điểm, phương thức, assurance, RP/IdP | Tự động được mọi ứng dụng khác hiểu giống nhau |
| **IdP session** | Trạng thái đăng nhập tại nhà cung cấp danh tính | Phiên SSO ở Identity Provider | Mọi ứng dụng RP có cùng tuổi phiên |
| **RP/application session** | Trạng thái ứng dụng dựa vào kết quả xác thực | Cookie phiên của ứng dụng quản lý | IdP còn hoạt động hoặc MFA vừa diễn ra |
| **ID token / SAML assertion** | Chuyển tuyên bố danh tính/xác thực tới RP theo giao thức | ID token OIDC đã được xác minh | Bản thân là session cookie của RP |
| **Access token / refresh token** | Cho phép truy cập API hoặc xin token mới theo cơ chế được cấp | OAuth access token | Đã có MFA ở một mức cụ thể nếu token không chứa bằng chứng đáng tin |
| **Authorization** | Quyết định được làm gì | Quyền xem hồ sơ, đổi MFA, cấp admin | Có quyền thì không cần kiểm tra assurance |

**Identity Provider (IdP)** xác thực người dùng và có thể truyền kết quả tới **Relying Party (RP)** — ứng dụng dựa vào kết quả đó. **Verifier** là bên thực hiện kiểm tra bằng chứng. Trong một ứng dụng đơn lẻ, verifier và RP có thể cùng một hệ thống; trong SSO, chúng thường thuộc các thành phần khác nhau.

### 2.1. “Có bao nhiêu bước?” không phải câu hỏi đủ

MFA cần bằng chứng từ **ít nhất hai loại yếu tố** theo cơ chế phù hợp:

- **Kiến thức:** mật khẩu, PIN kích hoạt được kiểm tra đúng ngữ cảnh.
- **Sở hữu/kiểm soát:** quyền dùng authenticator đã đăng ký, chẳng hạn ký challenge bằng private key.
- **Sinh trắc:** kiểm tra dấu vân tay/khuôn mặt trong kiến trúc authenticator phù hợp.

Hai lần hỏi mật khẩu/PIN tĩnh đều là kiến thức. IP hoặc dấu vân tay trình duyệt chỉ là **tín hiệu rủi ro**, không tự tạo yếu tố sở hữu. Một authenticator FIDO2 có UV cục bộ có thể cung cấp nhiều yếu tố qua một trải nghiệm đăng nhập, nhưng phải kiểm tra kết quả giao thức.

Việc ghi “phương thức xác thực” phải phản ánh **bằng chứng đã được kiểm tra**, không dựa vào số màn hình hoặc nhãn “MFA enabled”.

## 3. Ba nhóm thuộc tính bắt buộc của ngữ cảnh xác thực

Mô hình nên phân tách:

1. **Thời điểm:** xác thực xảy ra lúc nào, có còn đủ mới theo chính sách không.
2. **Phương thức và bằng chứng:** verifier đã chấp nhận những authenticator/yếu tố nào.
3. **Mức bảo đảm:** quy trình đã được đánh giá đáp ứng điều kiện assurance nào, với chính sách và nguồn xác nhận nào.

Một mô hình dữ liệu **minh họa**, không phải schema bắt buộc:

```yaml
authentication_event:
  event_id: "opaque-event-reference"
  subject_id: "stable-subject-id"
  issuer: "trusted-identity-provider"
  authenticated_at: "2026-04-10T09:00:00Z"
  verified_methods: ["pwd", "fido2-uv"]
  assurance_context: "org:aal2-phishing-resistant"
  assurance_policy_version: "policy-v4"
  phishing_resistant: true
  authenticator_binding_checked: true

application_session:
  session_id: "opaque-session-reference"
  subject_id: "stable-subject-id"
  auth_event_id: "opaque-event-reference"
  established_at: "2026-04-10T09:00:05Z"
  last_activity_at: "2026-04-10T09:12:00Z"
  expires_at: "2026-04-10T17:00:05Z"
  revoked: false
```

Tên `fido2-uv` và `org:aal2-phishing-resistant` trong ví dụ là **nhãn nội bộ do tổ chức định nghĩa**, không phải những giá trị chuẩn được mọi IdP hiểu giống nhau. Một hệ thống thật phải ánh xạ chúng tới các tuyên bố đã xác minh và chính sách có thể kiểm toán. Các mốc thời gian chỉ minh họa.

### 3.1. Trường cần giữ, vì sao và ai được cung cấp?

| Trường logic | Ý nghĩa | Nguồn tin cậy |
| --- | --- | --- |
| `subject_id` | Định danh ổn định của chủ thể | Verifier/IdP đã xác thực và ánh xạ tài khoản |
| `issuer` | Hệ thống chịu trách nhiệm cho tuyên bố xác thực | IdP/verifier được RP tin cậy |
| `auth_event_id` | Tham chiếu lần xác thực đã chấp nhận | Bản ghi sự kiện phía hệ thống tin cậy |
| `authenticated_at` | Thời điểm sự kiện xác thực tương ứng | Đồng hồ và chứng cứ của verifier/IdP |
| `verified_methods` | Những phương thức **thực sự hoàn thành** | Kết quả verifier, không do client tự khai |
| `assurance_context` | Mức/ngữ cảnh bảo đảm sau kiểm tra policy | Quy trình đánh giá assurance có thẩm quyền |
| `assurance_policy_version` | Chính sách nào đưa ra kết luận | Cấu hình và bản ghi audit có kiểm soát |
| `session_id` | Định danh phiên hiện tại | Dịch vụ quản lý phiên |
| `established_at`, `last_activity_at`, `expires_at` | Vòng đời phiên | Session store đáng tin |
| `revoked` | Trạng thái thu hồi | Hệ thống có thẩm quyền về phiên |

Không nên đưa **mật khẩu, seed OTP, PIN, private key, mã khôi phục hay mẫu sinh trắc** vào ngữ cảnh phiên hoặc log. Với mã phương thức, chỉ lưu thuộc tính đã kiểm tra, không phải secret đầu vào.

### 3.2. Sự kiện xác thực là bất biến, trạng thái phiên có thể thay đổi

Một lần đăng nhập đã diễn ra lúc 09:00 vẫn là **sự kiện lịch sử lúc 09:00**. Khi người dùng thao tác lúc 11:00, việc cập nhật `last_activity_at` không được làm `authenticated_at` tự nhảy thành 11:00. Nếu người dùng **xác thực lại** lúc 11:05, hệ thống tạo một sự kiện xác thực mới hoặc một kết quả nâng assurance được liên kết rõ ràng, thay vì sửa lịch sử cũ để giả như phương thức mạnh đã được dùng từ đầu.

## 4. Phân biệt đúng các loại thời điểm

| Thời điểm | Trả lời câu hỏi gì? | Ví dụ | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Authentication time / `auth_time`** | Người dùng được xác thực lúc nào? | 09:00 | Lấy thời điểm phát token thay thế |
| **Token issued at / `iat`** | Token này được phát hành khi nào? | 10:30 | Coi token mới = MFA mới |
| **Token expiry / `exp`** | Token hết hiệu lực khi nào? | 10:45 | Coi token còn hạn = đủ mới cho thay MFA |
| **Session established at** | Phiên RP được tạo lúc nào? | 10:30 | Coi SSO session mới = xác thực mới ở IdP |
| **Last activity** | Lần tương tác phiên gần nhất? | 10:40 | Mỗi request lại kéo dài tuổi xác thực |
| **Reauthentication/step-up time** | Lần gần nhất người dùng chứng minh lại mức cần thiết? | 10:42 | Chỉ đổi nhãn assurance mà không có bằng chứng |
| **Revocation time** | Phiên/credential bị vô hiệu từ khi nào? | 10:50 | Chỉ xóa cookie ở client là đủ |

### 4.1. Ví dụ: ID token mới không làm “trẻ hóa” MFA

1. Người dùng xác thực bằng MFA tại IdP lúc **09:00**.
2. Đến **11:00**, ứng dụng RP mở một luồng SSO và IdP tận dụng phiên SSO còn hợp lệ, không hỏi lại MFA.
3. IdP phát một **ID token mới lúc 11:00**.
4. Token mới có thể có `iat` tương ứng 11:00, nhưng **`auth_time` vẫn phản ánh lần xác thực liên quan trước đó**, theo ngữ nghĩa IdP phải cung cấp.
5. Nếu hành động tại RP đòi MFA được thực hiện **gần đây hơn**, RP không được dùng `iat` để thay `auth_time`. Nó phải yêu cầu tái xác thực phù hợp.

**Cần xác minh ngữ nghĩa của IdP cụ thể:** nếu IdP có nhiều bước xác thực hoặc step-up, hãy xác định chính xác thời điểm nào `auth_time`/bằng chứng bổ sung biểu thị; không tự suy thời điểm MFA mạnh từ thời điểm token phát hành.

### 4.2. Tính mới có hai lớp

- **Phiên còn hiệu lực:** cookie/token chưa hết hạn, chưa bị thu hồi, đạt kiểm tra tính toàn vẹn.
- **Xác thực đủ mới:** thời gian từ **sự kiện xác thực phù hợp** tới hành động hiện tại nằm trong khoảng mà chính sách cho phép.

Một phiên có thể còn hiệu lực nhưng **không đủ mới** để đổi thông tin khôi phục hoặc cấp quyền quản trị. Ngược lại, một sự kiện xác thực vừa xảy ra không cứu được phiên đã bị **thu hồi** hoặc token dành cho ứng dụng khác.

## 5. Ghi nhận phương thức: đã đăng ký, đã yêu cầu hay đã xác minh?

| Tình huống | Có thể ghi nhận | Không được ghi nhận |
| --- | --- | --- |
| Tài khoản có TOTP nhưng lần đăng nhập chỉ dùng mật khẩu | `pwd` đã xác minh | MFA hoàn thành trong phiên |
| Người dùng nhập password và TOTP hợp lệ | Hai bằng chứng đã xác minh, liên kết cùng lần đăng nhập | Tự động đạt mọi mức AAL |
| Giao diện yêu cầu WebAuthn UV nhưng assertion thiếu UV | Chỉ những thuộc tính đã thực sự kiểm tra | UV thành công chỉ vì client gửi `required` |
| Authenticator FIDO ký challenge hợp lệ, có UV theo policy | Bằng chứng kiểm soát khóa và user verification đã xác minh | Danh tính pháp lý tuyệt đối |
| Thiết bị/IP quen, không có yếu tố mới | Tín hiệu risk assessment | Yếu tố sở hữu bổ sung |
| Mã khôi phục được dùng để gắn authenticator mới | Kết quả recovery và binding cụ thể | Tự động tương đương login MFA mạnh thông thường |

### 5.1. Phương thức là danh sách bằng chứng có nguồn và ngữ cảnh

Một bản ghi tốt cần biết:

- **Cái gì** đã được kiểm chứng: mật khẩu, OTP authenticator đã đăng ký, chữ ký khóa mật mã, UV cục bộ, v.v.
- **Bởi ai**: verifier nào và public key/secret binding thuộc tài khoản nào.
- **Khi nào**: các yếu tố được xác minh trong **cùng một quy trình xác thực** hoặc trong phạm vi kết hợp được policy chấp nhận.
- **Ở đâu**: service/RP nào, challenge hoặc mục đích nào, phiên/chủ thể nào.
- **Với mức bảo vệ nào**: có phishing resistance, replay resistance, yêu cầu UV, điều kiện lưu giữ khóa và chính sách nào.

Đừng ghép một lần xác thực bằng mật khẩu của **tài khoản A** với một assertion của **tài khoản B**, hoặc ghép các yếu tố có từ những sự kiện quá xa nhau thành MFA “mới hoàn thành” khi policy không cho phép.

### 5.2. “Biết phương thức” không thay thế bằng chứng có thể xác minh

Các chuỗi như `password`, `otp`, `mfa` hoặc `webauthn` nếu do **trình duyệt tự gửi** thì không phải kết luận đáng tin. Chúng phải được lấy từ **kết quả xác minh phía verifier** hoặc từ **tuyên bố IdP đã được kiểm tra chữ ký, issuer, audience và policy**.

## 6. Đánh giá mức bảo đảm: AAL là kết luận có điều kiện

**Authentication Assurance Level (AAL)** trong NIST SP 800-63B-4 đánh giá mức tin cậy của **quy trình xác thực**, không phải nhãn trang trí trên token.

| Mức | Tóm tắt ý nghĩa | Câu hỏi còn phải kiểm tra |
| --- | --- | --- |
| **AAL1** | Mức cơ bản; có thể dùng một yếu tố theo điều kiện tương ứng | Authenticator/verifier và phiên có đạt yêu cầu áp dụng không? |
| **AAL2** | Cần bằng chứng từ hai loại yếu tố khác nhau với các yêu cầu bảo vệ phù hợp | Thực sự có hai loại yếu tố? Chống replay, bảo vệ secret, quản lý phiên đúng không? |
| **AAL3** | Mức cao hơn, đòi yêu cầu mật mã, chống phishing và bảo vệ khóa chặt chẽ | Authenticator có thuộc tính khóa không thể xuất và các điều kiện khác không? |

**Phương thức không đồng nghĩa mức AAL.** Mật khẩu + OTP có thể cung cấp hai loại yếu tố trong một thiết kế phù hợp, nhưng vẫn phải xét toàn bộ yêu cầu AAL áp dụng. Passkey có UV có thể cung cấp bằng chứng đa yếu tố; song passkey đồng bộ không tự thỏa các yêu cầu khóa không thể xuất của AAL3.

### 6.1. Assurance của phiên phải dựa trên bằng chứng thực tế

Một quy trình đánh giá rõ ràng:

```text
Verifier xác minh phương thức / authenticator
    -> ghi kết quả, thời điểm, binding và policy
    -> đánh giá các loại yếu tố độc lập + bảo vệ giao thức
    -> xác định assurance đạt được
    -> ràng buộc kết quả với đúng chủ thể, phiên và lần xác thực
    -> RP kiểm tra mức này trước hành động yêu cầu bảo đảm cao
```

Không tự đánh dấu `AAL2` chỉ vì:

- Tài khoản có trường `mfa_enabled=true`.
- Có hai thao tác UI.
- Địa chỉ IP và thiết bị trông quen.
- IdP vừa cấp một token mới.
- Một session trước đây, không rõ thời điểm, từng dùng MFA.

### 6.2. Mức AAL và độ nhạy cảm của thao tác là hai đầu vào khác nhau

Chính sách tài nguyên xác định **mức cần đạt**; sự kiện xác thực xác định **mức thực tế đã đạt**. Mức đã đạt phải được đối chiếu với yêu cầu đó **và tính mới**, cùng trạng thái phiên/quyền.

Ví dụ, xem thông tin công khai có thể không yêu cầu step-up. Đổi phương thức MFA hoặc xuất dữ liệu nhạy cảm có thể cần mức bảo đảm cao hơn, **xác thực lại mới hơn**, hoặc cả hai. Các ngưỡng phải dựa trên đánh giá rủi ro và tiêu chuẩn áp dụng, không lấy từ một ví dụ chung.

## 7. Truyền ngữ cảnh qua OpenID Connect: `auth_time`, `amr` và `acr`

Trong **OpenID Connect (OIDC)**, một IdP/`OpenID Provider` có thể phát **ID token** chứa những tuyên bố giúp RP hiểu một lần xác thực. Các trường đặc biệt liên quan:

| Claim | Ý nghĩa khái quát | Giới hạn |
| --- | --- | --- |
| `auth_time` | Thời điểm End-User authentication đã xảy ra, dạng **Unix time** | Không phải thời điểm token phát hành; cần biết ngữ nghĩa trong luồng đa bước |
| `amr` | Danh sách **Authentication Method References** — các phương thức dùng trong xác thực | Không có phép suy AAL phổ quát chỉ từ một chuỗi `amr` |
| `acr` | **Authentication Context Class Reference** — định danh lớp/ngữ cảnh xác thực | Giá trị phải được **IdP và RP thỏa thuận ý nghĩa và mức bảo đảm** |
| `iat` | Thời điểm ID token được phát hành | Không tự chứng minh người dùng vừa nhập lại MFA |
| `exp` | Thời điểm ID token hết hạn | Không tự xác định thời hạn hợp lệ của phiên RP hoặc tuổi xác thực |
| `iss`, `aud`, `sub` | Issuer, audience và định danh chủ thể | Phải xác minh và ánh xạ đúng RP/tài khoản |

Ví dụ **ID token payload đã giải mã** mang tính minh họa:

```json
{
  "iss": "https://idp.example.org",
  "sub": "user-stable-id",
  "aud": "rp-client-id",
  "auth_time": 1775808000,
  "iat": 1775811600,
  "exp": 1775815200,
  "amr": ["pwd", "otp"],
  "acr": "urn:example:assurance:strong"
}
```

Đây chỉ là **payload minh họa**, không phải token thật, không có chữ ký và không chứng nhận mức AAL. Các giá trị `amr` và `acr` phải được diễn giải theo đặc tả, hồ sơ triển khai và **thỏa thuận tin cậy** giữa các bên. Đừng dùng một bảng ánh xạ tự nghĩ rồi coi mọi IdP đều áp dụng.

### 7.1. `amr` cho biết phương thức, không tự cho kết luận assurance

`amr` có thể có các giá trị chuẩn hóa theo registry hoặc các giá trị được nhà cung cấp định nghĩa. Ví dụ `pwd` thể hiện xác thực bằng mật khẩu trong ngữ cảnh phù hợp; `otp` liên quan mã dùng một lần; `mfa` có thể xuất hiện khi nhà cung cấp tuyên bố đa yếu tố.

Nhưng:

- Không biết chắc **OTP lấy từ authenticator nào** chỉ qua một chuỗi chung.
- Không mặc định hai giá trị `amr` tương ứng **hai loại yếu tố độc lập**, nếu IdP không chứng minh điều đó.
- Không suy `acr=AAL2` chỉ từ `amr=["pwd","otp"]` mà chưa có **quy tắc ánh xạ được kiểm chứng**.
- Không tin `amr` nếu token/nguồn gửi chưa được xác minh.

`amr` hữu ích để **kiểm toán, giải thích và hỗ trợ policy**, nhưng assurance cuối cùng cần nguồn xác thực và ngữ nghĩa đã thống nhất.

### 7.2. `acr` là nhãn ngữ cảnh, không phải con số tự so sánh

`acr` là định danh của một **lớp ngữ cảnh xác thực**. Nhà cung cấp có thể hỗ trợ các lớp như yêu cầu MFA thông thường, xác thực chống phishing hoặc hồ sơ doanh nghiệp cụ thể. RP phải biết rõ:

1. Lớp đó yêu cầu những **authenticators và yếu tố** nào.
2. Có yêu cầu độ mới, UV, bảo vệ khóa và giao thức gì.
3. IdP nào được quyền phát tuyên bố đó.
4. Có ánh xạ sang mức AAL mục tiêu nào được phê duyệt hay không.
5. Chính sách có khác giữa ứng dụng, tenant, vùng hoặc phiên bản không.

Không so sánh chuỗi `acr` theo thứ tự chữ cái hoặc số trong tên, rồi suy “lớn hơn = mạnh hơn”. Quan hệ giữa các lớp phải được **định nghĩa tường minh**.

### 7.3. RP phải xác minh ID token trước khi đọc claims

Tùy luồng OIDC và cấu hình, RP cần kiểm tra ít nhất:

- **Chữ ký/nguồn phát hành**, thuật toán được phép và khóa xác minh đáng tin; từ chối token giả hoặc thuật toán không phù hợp.
- `iss` đúng IdP dự kiến; `aud` đúng client RP; `azp` khi đặc tả/hoàn cảnh yêu cầu.
- `exp`, `iat` và các giới hạn thời gian hợp lệ.
- `nonce` khi dùng trong luồng cần ràng buộc ID token với yêu cầu đăng nhập.
- **Liên kết login request** bằng state và biện pháp thích hợp ở luồng ủy quyền; bảo vệ callback khỏi login CSRF/misbinding.
- Đối với **authorization code flow**, xác minh luồng mã, redirect URI và bảo vệ như PKCE theo cấu hình áp dụng.
- `sub` được ánh xạ đúng người dùng/tài khoản RP; **issuer + subject** thường là cơ sở định danh ổn định trong liên kết danh tính.

Chỉ sau khi token và ngữ cảnh đăng nhập đã được xác minh, RP mới nên dùng `auth_time`, `amr` và `acr` để xác định **mức bảo đảm đáng tin**.

## 8. Yêu cầu xác thực mới hoặc mức cao hơn qua OIDC

RP có thể đưa ra yêu cầu để IdP thực hiện xác thực phù hợp, thay vì tự gán lại nhãn assurance.

| Tham số/cơ chế | Mục đích | Điều RP cần kiểm tra sau khi trả về |
| --- | --- | --- |
| `max_age` | Yêu cầu giới hạn khoảng thời gian kể từ lần xác thực của người dùng | `auth_time` được trả và **đủ mới** theo policy |
| `prompt=login` | Yêu cầu IdP chủ động thực hiện lại đăng nhập | Bằng chứng trả về chứng minh **lần xác thực phù hợp**; không chỉ dựa vào việc chuyển hướng |
| `acr_values` | Nêu các lớp ngữ cảnh xác thực RP muốn IdP sử dụng | `acr` thực tế trong ID token có đáp ứng lớp bắt buộc không |
| `claims` yêu cầu `acr` cụ thể | Diễn đạt yêu cầu claim và các giá trị chấp nhận được | IdP đáp ứng theo giao thức, RP vẫn kiểm tra kết quả thực tế |
| **Step-up / reauthentication** | Yêu cầu bằng chứng mạnh hơn hoặc mới hơn | Thời gian, phương thức, assurance và liên kết chủ thể/phiên |

**Gửi yêu cầu không đồng nghĩa kết quả đã đạt.** `acr_values` là một **yêu cầu lựa chọn context**; RP phải kiểm tra `acr` cuối cùng, và xử lý trường hợp IdP không đáp ứng. Tương tự, chuyển hướng sang màn hình đăng nhập không có nghĩa người dùng đã vượt qua yếu tố bắt buộc.

### 8.1. Ví dụ luồng step-up

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant RP as Ứng dụng RP
    participant IDP as IdP / Verifier
    U->>RP: Yêu cầu thay phương thức MFA
    RP->>RP: Đọc phiên: xác thực đã cũ hoặc assurance thấp
    RP-->>U: Chuyển đến IdP yêu cầu xác thực mới/mạnh hơn
    U->>IDP: Dùng authenticator phù hợp
    IDP->>IDP: Xác minh bằng chứng; ghi auth event mới
    IDP-->>RP: Kết quả OIDC với auth_time, acr, amr phù hợp
    RP->>RP: Xác minh token, issuer, audience, subject, state
    RP->>RP: Kiểm tra mức assurance và thời gian thực tế
    RP->>RP: Nâng context của đúng phiên, áp giới hạn quyền
    RP-->>U: Cho phép thay MFA nếu các điều kiện khác đạt
```

### 8.2. Nguyên tắc cập nhật sau step-up

- **Không nâng assurance chỉ vì người dùng bấm nút “Xác nhận”.**
- **Không dùng `iat` làm bằng chứng reauthentication** khi IdP đã tái sử dụng phiên cũ.
- **Không áp assurance mới cho nhầm tài khoản hoặc phiên khác**; kiểm tra `iss`, `sub` và transaction state.
- Ghi lại **sự kiện mới** và bằng chứng đáng tin; cập nhật ngữ cảnh của đúng phiên.
- Cân nhắc **session identifier rotation** khi xác thực lại/nâng quyền; không để phiên chưa xác thực kế thừa định danh có thể bị cố định.
- Nếu thao tác chỉ được cho phép một lần sau step-up, cần quản lý **scope, mục đích và thời hạn** của quyền đó.

## 9. SAML: có thông tin tương tự nhưng không đồng nhất OIDC

Trong **SAML 2.0**, nhà cung cấp danh tính có thể chuyển một **Assertion** tới Service Provider (SP). Một `AuthnStatement` có các thuộc tính liên quan:

| Thuộc tính SAML | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `AuthnInstant` | Thời điểm sự kiện xác thực được nêu trong assertion | Không phải thời điểm SP tạo cookie mới |
| `AuthnContext` / `AuthnContextClassRef` | Thông tin lớp/ngữ cảnh phương thức xác thực | Không có ánh xạ tự động sang OIDC `acr` hoặc NIST AAL |
| `SessionIndex` | Tham chiếu phiên phục vụ quản lý/logout theo triển khai | Không phải bằng chứng hai yếu tố |
| `SessionNotOnOrAfter` | Giới hạn thời gian phiên theo ngữ nghĩa SAML nếu được cung cấp | Không thay thế quản trị phiên nội bộ SP |
| `Conditions`, `AudienceRestriction` | Điều kiện hiệu lực và ứng dụng đích | Cần kiểm tra đầy đủ cùng chữ ký, liên kết request |

**SP phải xác minh assertion đúng chuẩn**: chữ ký từ IdP tin cậy, issuer, audience/recipient, thời hạn, `InResponseTo` hoặc các ràng buộc cần có, chống replay và ánh xạ chủ thể phù hợp. Một giá trị `AuthnContextClassRef` chỉ hữu ích khi SP biết **chính xác ý nghĩa đã thỏa thuận** với IdP.

**Không chuyển thẳng `AuthnContextClassRef` thành `acr` hoặc AAL chỉ vì tên giống nhau.** Với một hệ thống có cả OIDC và SAML, hãy duy trì **bảng ánh xạ assurance chính thức có kiểm thử**, không phụ thuộc vào chuỗi do client gửi.

## 10. Phiên IdP và phiên ứng dụng có vòng đời khác nhau

```mermaid
flowchart LR
    A["Người dùng xác thực ở IdP"] --> B["IdP authentication event"]
    B --> C["IdP session"]
    B --> D["OIDC ID token / SAML assertion"]
    D --> E["RP kiểm tra và ánh xạ context"]
    E --> F["RP session"]
    F --> G["Truy cập ứng dụng/API"]
    C -. "Logout hoặc thu hồi theo cơ chế hỗ trợ" .-> H["Tín hiệu tới các ứng dụng"]
    H -. "Không mặc định đồng bộ tức thời" .-> F
```

Ví dụ:

1. Người dùng xác thực tại IdP lúc 09:00.
2. Đến 10:00, ứng dụng A nhận kết quả SSO rồi tạo **phiên A**.
3. Đến 11:00, ứng dụng B cũng nhận kết quả SSO và tạo **phiên B**.
4. Ba mốc **09:00, 10:00, 11:00 không thay thế nhau**; A và B cần biết lần xác thực IdP khi đánh giá độ mới.
5. Khi IdP thu hồi phiên ở 11:30, các phiên A/B có thể **không tự hết hiệu lực ngay** nếu thiếu cơ chế liên kết/logout/revocation.

### 10.1. Các chính sách bắt buộc ở RP

- Phiên RP có **idle timeout**, **overall lifetime** và cơ chế thu hồi riêng theo yêu cầu.
- RP lưu hoặc tham chiếu **authentication context đã kiểm chứng**, không dùng thời điểm tạo cookie làm giả thời gian MFA.
- Nếu IdP có **back-channel/front-channel logout**, RP cần tích hợp đúng mức và hiểu giới hạn tin cậy, khả năng giao nhận.
- Thay mật khẩu, mất authenticator hoặc phát hiện chiếm phiên có thể cần **thu hồi cả phiên RP, token và phiên IdP liên quan** theo chính sách.
- API phải kiểm tra authorization/scope cho **mỗi yêu cầu**, không dựa vào việc “đã đăng nhập bằng MFA trước đây” để bỏ kiểm tra quyền.

### 10.2. Token API không tự mang đầy đủ ngữ cảnh MFA

Một **OAuth access token** biểu diễn quyền được cấp cho một API; nó không tự là một **ID token**. Nếu API yêu cầu assurance theo người dùng, nguồn tin cậy phải truyền thông tin đã được bảo vệ (chẳng hạn claims trong token có ngữ nghĩa được thỏa thuận hoặc tra cứu một session có thẩm quyền). API phải kiểm tra issuer, audience, expiry, scope và bảo đảm liên quan; **không lấy `amr/acr` từ request body hoặc header tùy ý do client tự thêm**.

**Refresh token** có thể cấp access token mới mà không yêu cầu người dùng tương tác. Vì vậy, phát access token mới **không đồng nghĩa vừa xác thực lại bằng MFA**. Cần phân biệt tuổi token và tuổi sự kiện xác thực, thực thi chính sách reauthentication ở đúng điểm.

## 11. Thời hạn, tính mới và chính sách cho thao tác nhạy cảm

Một ứng dụng có thể định nghĩa **chính sách minh họa**:

| Hành động | Assurance cần đạt | Yêu cầu tính mới | Hành động khi không đạt |
| --- | --- | --- | --- |
| Xem trang thông tin thông thường | Mức tối thiểu theo sản phẩm | Phiên còn hạn, không bị thu hồi | Yêu cầu đăng nhập lại khi hết phiên |
| Xem dữ liệu nhạy cảm | AAL2 theo policy nội bộ | Lần xác thực phù hợp nằm trong ngưỡng tổ chức quy định | Step-up hoặc reauthentication |
| Thay khóa bảo mật/recovery | AAL2 hoặc mức cao hơn theo policy | **Xác thực gần đây** phù hợp rủi ro | Yêu cầu xác thực lại trước thay đổi |
| Cấp đặc quyền quản trị | Mức cao theo đánh giá tổ chức, có thể yêu cầu chống phishing | Gần thời điểm cấp quyền, có thể giới hạn mục đích | Step-up, phê duyệt bổ sung hoặc từ chối |
| Tài khoản bị thu hồi/đang bị điều tra | Không xét vì trạng thái không cho phép | Không áp dụng | Từ chối, thu hồi phiên |

Bảng là **ví dụ minh họa**, không phải bảng ngưỡng thời gian của NIST. Các giới hạn cụ thể về reauthentication/session tại AAL cần đối chiếu phiên bản tiêu chuẩn đang áp dụng, yêu cầu ngành và đánh giá rủi ro của tổ chức.

### 11.1. Kiểm tra tính mới

Ở mức khái niệm:

\[
\text{fresh} = 0 \leq (\text{server\_now} - \text{auth\_time}) \leq \text{max\_auth\_age}
\]

Trong đó `auth_time` phải là **thời điểm đáng tin** của sự kiện **đáp ứng mức assurance cần thiết**; `max_auth_age` do policy của hành động quy định. Dùng **đồng hồ phía server**, sai số thời gian được kiểm soát, và kiểm tra token/session còn hiệu lực độc lập.

**Không dùng `last_activity_at` để “làm mới” `auth_time`**: nếu làm vậy, kẻ chiếm một phiên hoạt động liên tục có thể giữ trạng thái “MFA vừa mới xác thực” vô hạn.

### 11.2. Kiểm tra assurance và time cùng lúc

```text
require session còn hiệu lực và chưa bị thu hồi
require session thuộc đúng subject và ứng dụng
require authentication_context đến từ nguồn đã xác minh
require achieved_assurance đáp ứng required_assurance
require relevant_auth_time không quá cũ theo policy
require authenticator/session không bị vô hiệu bởi sự cố mới
require subject có quyền đối với action/resource

nếu thiếu assurance hoặc quá cũ:
    yêu cầu step-up / reauthentication phù hợp
nếu bị thu hồi hoặc policy không cho phép:
    từ chối
```

Không ghép những tuyên bố từ nhiều sự kiện thiếu liên kết để tự dựng assurance cao hơn. Nếu một thao tác cần cả mức **AAL2** và **phishing resistance**, hai điều kiện phải được đánh giá tường minh từ thông tin có thẩm quyền.

## 12. Lưu ngữ cảnh ở đâu và làm sao giữ nhất quán?

| Phương án | Lợi ích | Rủi ro/cần kiểm soát |
| --- | --- | --- |
| **Session store phía server** | Dễ cập nhật, thu hồi, kiểm tra trạng thái theo request | Cần nhất quán đa máy chủ và bảo vệ truy cập |
| **Cookie chứa session ID opaque** | Client không thấy chi tiết auth context | Session ID vẫn là bearer credential; cần `Secure`, `HttpOnly`, `SameSite` phù hợp |
| **Token tự chứa có chữ ký** | API có thể kiểm tra không cần gọi store mỗi request | Claim có thể **cũ** tới khi token hết hạn; cần chiến lược revocation/TTL |
| **Tra cứu context IdP/RP đáng tin** | Giúp đồng bộ trạng thái hiện tại khi cần | Độ trễ, độ sẵn sàng, phân quyền và sự nhất quán |

### 12.1. Khi step-up, thay đổi gì?

Một quy trình tốt:

1. Xác minh sự kiện step-up và ràng buộc với **đúng người dùng, phiên và yêu cầu**.
2. Lưu **auth_event_id, thời điểm, assurance và phương thức thực tế**.
3. Cập nhật context của **đúng phiên**, theo một thao tác nhất quán và có kiểm tra trạng thái hiện hành.
4. Khi cần, **rotate session ID** hoặc tái cấp token với thuộc tính đã xác minh.
5. Không tự nâng những phiên khác trên thiết bị khác nếu policy không quy định.
6. Không tái sử dụng context mạnh sau **thu hồi, logout, đổi chủ thể** hoặc khi sự kiện bảo mật làm nó không còn đáng tin.

### 12.2. Đồng thời và nhiều instance

Hai yêu cầu có thể chạy đồng thời:

- Request A hoàn tất step-up và cập nhật ngữ cảnh.
- Request B đang dùng context cũ để cố thay MFA.
- Request C thu hồi phiên vì phát hiện nghi chiếm tài khoản.

Quyết định cho phép phải dựa vào **trạng thái có thẩm quyền tại thời điểm thực thi**, không chỉ một bản sao cache trước đó. Có thể dùng versioning, cập nhật có điều kiện, transaction hoặc chính sách nhất quán phù hợp. **Thu hồi** không được bị một request step-up đến trễ ghi đè thành “đang hoạt động” trở lại.

### 12.3. Sai lệch đồng hồ và thời hạn

- Dùng timestamps có múi giờ rõ (UTC) và đồng hồ server được đồng bộ.
- Kiểm tra claims có thời điểm tương lai hoặc nằm ngoài sai số cho phép; không âm thầm chấp nhận thời gian tùy ý.
- Phân biệt **leeway nhỏ cho sai lệch đồng hồ** với **cho phép kéo dài tuổi xác thực**.
- Nếu không xác định được sự kiện phù hợp hoặc dữ liệu bị thiếu, **không mặc định assurance cao**; yêu cầu xác thực bổ sung hoặc từ chối theo policy.

## 13. Mô hình đe dọa đối với ngữ cảnh xác thực

| Mối đe dọa | Cách thất bại | Kiểm soát phòng thủ |
| --- | --- | --- |
| **Đổi `auth_time` bằng `iat`** | Token mới làm MFA cũ trông như vừa xảy ra | Tách rõ ngữ nghĩa thời điểm, kiểm tra độ mới từ auth event |
| **Tin `amr/acr` do client tự khai** | Client tự đặt `acr=high` | Chỉ dùng dữ liệu từ token/nguồn đã xác minh và mapping tin cậy |
| **Account/session mix-up** | Step-up của tài khoản A áp vào phiên B | Binding issuer/subject/session/request và state |
| **OIDC/SAML token giả hoặc replay** | RP chấp nhận tuyên bố không đáng tin | Chữ ký, issuer, audience, nonce/state/InResponseTo, hạn dùng |
| **Downgrade khi SSO** | RP cho truy cập AAL2 bằng ngữ cảnh AAL1 | Ánh xạ assurance bắt buộc, yêu cầu step-up hoặc từ chối |
| **Phiên quá cũ** | Session còn hạn nhưng MFA từ nhiều giờ trước | Kiểm tra age của sự kiện phù hợp cho từng hành động |
| **Session hijacking** | Cookie/token bị lấy sau MFA | Bảo vệ cookie, timeout, thu hồi, step-up và endpoint security |
| **Session fixation** | ID phiên trước xác thực được nâng quyền | Rotate ID khi login/step-up, tách quyền cũ |
| **IdP logout nhưng RP session còn** | Trạng thái SSO và ứng dụng không đồng bộ | Logout/revocation phù hợp, thời hạn phiên RP, giám sát |
| **Recovery bypass** | Thay authenticator qua kênh yếu rồi nhận context “MFA” | Bảo vệ enrollment/recovery, không tự nâng assurance |
| **Stale token / cache** | API vẫn chấp nhận quyền cũ sau thu hồi | TTL, revocation, policy check và đồng bộ trạng thái |
| **Lạm dụng logs** | Token, IDs hoặc dữ liệu hành vi bị lộ | Giảm dữ liệu, phân quyền, ẩn secrets, hạn lưu |

**MFA thành công không chứng minh mọi request sau đó đều do chính chủ tài khoản thực hiện.** Token phiên có thể bị đánh cắp sau đăng nhập. Ghi nhận assurance đúng giúp ra quyết định, nhưng còn phải bảo vệ **quyền truy cập sau khi xác thực**.

## 14. Kiểm toán, quyền riêng tư và trách nhiệm giải trình

### 14.1. Những sự kiện nên ghi log

- **Authentication succeeded/failed** kèm thời điểm, IdP/verifier và loại phương thức (không kèm secret).
- **MFA step-up/reauthentication**: mức được yêu cầu, mức được xác minh, chính sách/phiên bản và kết quả.
- **Session established/rotated/revoked**: phiên tham chiếu, lý do và thời gian.
- **OIDC/SAML federation**: issuer, audience/client, claim context đã kiểm tra, kết quả mapping assurance.
- **Sensitive action allowed/denied**: yêu cầu tối thiểu, tuổi xác thực được dùng trong quyết định, quy tắc đã áp dụng.
- **Enrollment/recovery/credential revoked**: sự kiện có thể làm thay đổi độ tin cậy của ngữ cảnh cũ.

### 14.2. Trường nào không nên lưu?

Không ghi **mật khẩu, OTP còn hiệu lực, seed TOTP, recovery code, private key, PIN, mẫu sinh trắc, cookie phiên hoặc raw access/refresh token**. Định danh người dùng, thiết bị và vị trí cần giới hạn theo nhu cầu kiểm toán và chính sách bảo vệ dữ liệu. Có thể dùng **request ID/session reference đã bảo vệ** để liên kết sự kiện mà không lộ bearer credential.

Một bản ghi audit đủ tốt phải trả lời:

> “Ai, ở phiên nào, đã xác thực bằng phương thức nào và khi nào; IdP/verifier nào xác nhận; policy nào kết luận mức bảo đảm; quyết định cho phép thao tác nhạy cảm dựa trên bằng chứng nào?”

Không cần ghi toàn bộ dữ liệu cá nhân hay dấu vết hành vi để trả lời các câu hỏi trên.

## 15. Ma trận kiểm thử ngữ cảnh phiên và liên kết danh tính

Chỉ kiểm thử với **tài khoản lab/staging được ủy quyền**. Tạo bằng chứng thử nghiệm, không dùng token hay secrets của người khác.

| Mã | Ca kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| **T1** | Login mật khẩu, tài khoản có MFA đã đăng ký | Phiên không bị gắn nhãn MFA/AAL2 chỉ vì đã đăng ký |
| **T2** | MFA hợp lệ, có auth event đúng tài khoản | Lưu phương thức, thời gian, nguồn và assurance đã kiểm chứng |
| **T3** | Tạo token mới mà không reauthenticate tại IdP | `iat` mới không làm `auth_time` tự cập nhật |
| **T4** | RP session còn hạn nhưng auth event quá cũ cho thao tác nhạy cảm | Yêu cầu reauthentication/step-up |
| **T5** | RP yêu cầu `acr_values` mạnh, IdP trả `acr` yếu hơn | RP không cấp quyền yêu cầu mức mạnh |
| **T6** | ID token thiếu `auth_time` khi policy đòi chứng cứ về độ mới | Không tự coi `iat` là thời điểm xác thực; step-up/từ chối |
| **T7** | `amr` chứa `mfa` nhưng không có mapping assurance đáng tin | Không tự coi đạt AAL2/AAL3 |
| **T8** | ID token chữ ký/issuer/audience sai | Từ chối hoàn toàn các claims xác thực |
| **T9** | OIDC callback sai state/nonce hoặc token bị phát lại | Từ chối, không tạo/đổi phiên |
| **T10** | Step-up cho chủ thể A nhưng session đang thuộc B | Không nâng quyền/assurance cho B |
| **T11** | Step-up thành công, cùng tài khoản và phiên | Tạo auth event mới, cập nhật đúng context và tuổi |
| **T12** | Reauthentication thành công nhưng mục tiêu vẫn yêu cầu phishing resistance không đạt | Từ chối hoặc yêu cầu phương thức phù hợp |
| **F1** | SAML `AuthnInstant` cũ nhưng assertion vừa được phát | Không coi thời điểm phát assertion là thời điểm MFA |
| **F2** | SAML `AuthnContextClassRef` lạ/chưa ánh xạ | Không tự quy đổi sang AAL cao |
| **S1** | IdP logout nhưng RP session vẫn còn theo cấu hình | Áp đúng cơ chế logout/revocation, TTL và chính sách RP |
| **S2** | Phiên bị thu hồi nhưng context cache còn mạnh | Thu hồi thắng; không cho tiếp tục chỉ vì cache cũ |
| **S3** | Session ID không đổi sau nâng quyền | Kiểm thử rủi ro fixation; triển khai rotation phù hợp |
| **S4** | Refresh token cấp access token mới mà không MFA mới | Không tự làm mới tuổi xác thực |
| **S5** | Thao tác quản trị gọi qua API/mobile thay vì UI web | Policy assurance/freshness được thực thi thống nhất |
| **S6** | Hai requests step-up và revoke cạnh tranh | Không cho request đến trễ khôi phục phiên đã thu hồi |
| **L1** | Kiểm tra log của phiên đã xác thực | Không có token, OTP, secret hoặc dữ liệu nhạy cảm thừa |
| **L2** | IdP thiếu claim cần thiết hoặc không sẵn sàng | Có fallback/deny theo policy, không mặc định AAL cao |

### 15.1. Điều kiện để kết luận PASS

Kiểm tra **cả**:

1. **Response và hành động thực tế:** phiên/token nào được cấp, hành động nào bị chặn.
2. **Dữ liệu có thẩm quyền:** auth event, policy version, assurance thực tế, thời gian và session state.
3. **Luồng federation:** token/assertion đã kiểm tra chữ ký, issuer, audience, thời hạn, request binding chưa.
4. **Tính nhất quán:** step-up, logout và revocation có hiệu lực trên nhiều instances/API không.
5. **Audit:** đủ nguyên nhân quyết định mà không lộ secrets.

Chỉ thấy giao diện hiện “MFA verified” **không đủ** chứng minh backend đã ghi nhận và thực thi context chính xác.

## 16. Các sai lầm thường gặp và cách sửa

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “`mfa_enabled=true` tức phiên hiện tại có MFA.” | Đó là thuộc tính cấu hình tài khoản, không phải lịch sử bằng chứng của phiên. |
| “ID token mới nghĩa là vừa đăng nhập lại.” | `iat` và `auth_time` khác nhau. |
| “Token chưa hết hạn nên được đổi MFA.” | Cần kiểm tra **assurance và độ mới** riêng theo hành động. |
| “`amr=["pwd","otp"]` luôn bằng NIST AAL2.” | Phải có mapping và bảo đảm phương thức, giao thức, policy đáng tin. |
| “`acr` là số có thể so sánh.” | `acr` là định danh context, ý nghĩa do hồ sơ tin cậy quy định. |
| “Đã gửi `acr_values` mạnh nên IdP chắc chắn thực hiện.” | RP phải kiểm tra kết quả trả về và hành động khi không đạt. |
| “SSO login success có nghĩa mọi SP/RP đều đạt cùng AAL.” | Mỗi RP cần đánh giá nguồn, mapping và yêu cầu riêng. |
| “`last_activity_at` làm auth time mới hơn.” | Hoạt động phiên không phải xác thực lại. |
| “Risk thấp hoặc IP quen là một yếu tố.” | Tín hiệu rủi ro không thay authenticator. |
| “IdP logout nghĩa mọi app session bị hủy ngay.” | Cần cơ chế logout/revocation và quản trị phiên RP. |
| “Có AAL2 thì không cần kiểm tra quyền.” | Assurance là **xác thực**; quyền là **ủy quyền**. |
| “Mỗi request API có token thì tự biết MFA.” | API cần nguồn context có thẩm quyền và kiểm tra token/phiên theo chính sách. |

## 17. Bài tập tình huống

### Bài tập 1 — Token mới, xác thực cũ

Người dùng xác thực MFA lúc 08:00. IdP phát ID token mới lúc 11:00 vì người dùng mở thêm ứng dụng SSO, không có bước xác thực lại. RP yêu cầu xác thực mạnh trong khoảng thời gian gần nhất do chính sách nội bộ quy định. Hãy chỉ ra mốc nào phải dùng và vì sao không thể thay bằng `iat`.

### Bài tập 2 — Tài khoản có MFA nhưng phiên chưa đạt MFA

Một nhân viên có ba authenticator đã đăng ký, nhưng lần đăng nhập vào ứng dụng chỉ dùng mật khẩu. API nhìn thấy `mfa_enabled=true` và cho phép cấp khóa API đặc quyền. Hãy nêu lỗi và mô hình context thay thế.

### Bài tập 3 — OIDC `amr`, `acr` không cùng ý nghĩa

IdP trả `amr=["pwd","otp"]` và `acr="urn:example:basic"`. RP cần một context mạnh được hai bên thỏa thuận. Hãy nêu câu hỏi phải đặt ra trước khi cấp quyền, và kết quả khi claim thực tế không đáp ứng.

### Bài tập 4 — Step-up sai chủ thể

Người dùng có hai tài khoản đăng nhập trên cùng trình duyệt. Luồng step-up hoàn thành cho tài khoản A nhưng callback bị gắn vào session của tài khoản B. Thiết kế các điều kiện binding cần kiểm tra.

### Bài tập 5 — Phiên ứng dụng sống lâu hơn phiên IdP

IdP đã thu hồi phiên do mất khóa bảo mật, nhưng ứng dụng RP còn session 12 giờ. Giải thích vì sao điều này có thể xảy ra và đề xuất quản trị logout/revocation, tuổi phiên và step-up hợp lý.

### Bài tập 6 — SAML và AAL

Một SAML assertion có `AuthnInstant` và `AuthnContextClassRef` nhưng SP tự quy đổi một chuỗi lạ thành AAL3. Hãy chỉ ra sai lầm và cách xây bảng ánh xạ có trách nhiệm.

### Bài tập 7 — Thao tác thay MFA

Một tài khoản đã có phiên AAL2 được tạo từ sáng sớm, nhưng giờ yêu cầu thay recovery email. Hãy thiết kế quy trình đánh giá **độ mới**, **mức assurance**, **phương thức chống phishing** (nếu policy yêu cầu), **quyền và trạng thái phiên**.

### Bài tập 8 — Nhật ký và bảo vệ bí mật

Tạo mẫu audit event cho bước step-up: thời gian, subject reference, issuer, achieved context, policy, quyết định và session reference. Liệt kê dữ liệu **không được ghi**, và cách đối chiếu sự kiện khi điều tra.

### Câu hỏi tự đánh giá

1. Sự kiện xác thực khác phiên đang hoạt động thế nào?
2. `auth_time`, `iat`, `exp` và `last_activity_at` khác nhau ra sao?
3. Vì sao thông tin “đã đăng ký MFA” không chứng minh phiên đã đạt MFA?
4. `amr` có vai trò gì, và vì sao không tự xác định AAL?
5. `acr` được RP hiểu đúng bằng cách nào?
6. RP cần kiểm tra những thành phần nào của ID token trước khi dùng claims?
7. `max_age` và `acr_values` giúp yêu cầu gì; RP phải kiểm tra lại điều gì?
8. SAML `AuthnInstant` và `AuthnContextClassRef` tương ứng chức năng nào?
9. Vì sao token access mới do refresh không đồng nghĩa MFA mới?
10. Khi nào cần step-up dù session cookie vẫn còn hạn?
11. Vì sao step-up phải gắn đúng tài khoản, phiên và request?
12. Thu hồi credential hoặc phiên IdP có tự thu hồi mọi phiên RP không?

## 18. Gợi ý đáp án và tiêu chí đánh giá

**Bài 1:** Dùng thời điểm **xác thực thực tế và phù hợp mức bảo đảm** (`auth_time` hoặc ngữ cảnh đã được IdP xác nhận); `iat` chỉ là lúc token mới được phát hành. Nếu không đủ mới, phải reauthenticate/step-up.

**Bài 2:** “MFA enabled” là thuộc tính tài khoản. API cần ngữ cảnh xác thực **của phiên cụ thể**, gồm phương thức được verifier chấp nhận, assurance và auth time; chỉ cấp quyền sau khi đạt policy.

**Bài 3:** `amr` mô tả phương thức, `acr` xác định lớp context theo thỏa thuận. RP phải có mapping đáng tin từ IdP và kiểm tra context thực tế; nếu chỉ có `urn:example:basic` không đủ, yêu cầu step-up hoặc từ chối.

**Bài 4:** Kiểm tra `issuer + subject`, client/redirect URI, `state`/`nonce`, login attempt, session và action đang chờ. Không được cập nhật context của B bằng bằng chứng dành cho A.

**Bài 5:** IdP session và RP session được quản lý riêng. Thu hồi IdP không tự vô hiệu RP session nếu không có giao thức logout/revocation hoặc cơ chế đánh giá lại. Cần quản trị phiên, TTL, ràng buộc quyền và step-up cho tác vụ nhạy cảm.

**Bài 6:** `AuthnContextClassRef` không tự tương đương AAL3. SP cần thỏa thuận ngữ nghĩa với IdP, kiểm tra assertion và xác minh lớp đó thực sự đáp ứng các yêu cầu của mức bảo đảm.

**Bài 7:** Kiểm tra session chưa thu hồi, chủ thể đúng, auth event đã xác minh, mức assurance đạt, tính mới và các yêu cầu như phishing resistance. Nếu không đạt, yêu cầu reauthentication, tạo sự kiện mới rồi mới cho đổi recovery.

**Bài 8:** Ghi ID sự kiện, thời điểm, tham chiếu chủ thể/phiên an toàn, issuer, policy version, phương thức/assurance và kết quả. Không ghi OTP, private key, cookie, token hay mẫu sinh trắc. Audit link dùng request ID/event ID được bảo vệ.

**Bài làm đạt yêu cầu** phải chỉ ra được **nguồn xác thực đáng tin**, **thời điểm đúng**, **phương thức đã kiểm chứng**, **mức bảo đảm được ánh xạ có căn cứ**, **ràng buộc chủ thể/phiên** và **cách thực thi chính sách tại RP/API**. Chỉ nói “token vẫn hợp lệ” hoặc “có MFA” chưa đủ.

## 19. Tổng kết

Để ra quyết định truy cập đúng sau MFA, một dịch vụ phải biết **người dùng đã xác thực khi nào, bằng phương thức nào và với mức bảo đảm nào**. Thời điểm **phát token** không thay thế **thời điểm xác thực**; mức assurance không suy ra từ việc tài khoản đã đăng ký MFA; còn phiên đang hoạt động không tự chứng minh lần xác thực mạnh vẫn **đủ mới** cho mọi hành động.

Trong hệ thống liên kết danh tính, OIDC có thể truyền `auth_time`, `amr`, `acr`; SAML có `AuthnInstant` và `AuthnContext`. Tuy nhiên RP chỉ nên dùng những tuyên bố **đã xác minh nguồn, chữ ký, chủ thể và ngữ nghĩa assurance được thỏa thuận**. Với thao tác nhạy cảm, RP phải kiểm tra **đồng thời** trạng thái phiên, mức assurance, độ mới, yêu cầu chống phishing nếu có và quyền người dùng; nếu chưa đủ thì yêu cầu **step-up hoặc từ chối**.

Thiết kế bền vững phải nối liền **authentication event → session context → authorization decision → revocation và audit**. Chính chuỗi bằng chứng này mới khiến tuyên bố “phiên đã xác thực bằng MFA” có ý nghĩa kiểm chứng được.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): AAL, reauthentication, xác thực, authenticator và phiên.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): định nghĩa mức bảo đảm và điều kiện theo mức.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): phiên, timeout và đánh giá lại xác thực.
- [NIST SP 800-63C-4 — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): liên kết danh tính, assertions và ranh giới IdP/RP.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `auth_time`, `amr`, `acr`, `max_age`, `prompt`, ID token và các phép kiểm tra.
- [RFC 8176 — Authentication Method Reference Values](https://www.rfc-editor.org/rfc/rfc8176): registry và ngữ nghĩa phương thức xác thực cho `amr`.
- [OASIS SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf): `AuthnStatement`, `AuthnInstant`, `AuthnContext` và điều kiện assertion.
- [RFC 9470 — OAuth 2.0 Step Up Authentication Challenge Protocol](https://www.rfc-editor.org/rfc/rfc9470): cơ chế API báo cần tăng mức xác thực.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại và kiểm soát đăng nhập.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): vòng đời phiên, rotation, timeout và thu hồi.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA, step-up, yếu tố và recovery.
