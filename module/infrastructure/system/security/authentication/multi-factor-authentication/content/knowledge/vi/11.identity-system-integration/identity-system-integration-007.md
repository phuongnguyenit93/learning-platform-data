# Kiểm tra claim và ánh xạ mức bảo đảm khi hệ thống liên kết trả kết quả MFA

## 1. Vấn đề: IdP nói “MFA thành công”, ứng dụng có nên tin ngay?

Một doanh nghiệp cho nhân viên đăng nhập ứng dụng tài chính qua hệ thống định danh tập trung (*Identity Provider — IdP*). IdP trả về một ID token có trường `amr` mang giá trị `mfa`. Ứng dụng lập tức cho phép người dùng phê duyệt giao dịch giá trị cao.

Quyết định này có thể sai dù token được ký hợp lệ. **`mfa` chỉ là một thông tin được khai báo**: ứng dụng còn phải biết *ai khai báo, token dành cho ai, phương thức xác thực thực tế nào đã được dùng, mức bảo đảm được định nghĩa ra sao và người dùng đã xác thực cách đây bao lâu*. Password + TOTP và passkey FIDO2 có user verification đều có thể được mô tả là MFA, nhưng khác nhau về khả năng chống phishing.

Bài học thuộc chương **Tích hợp hệ thống định danh** của lĩnh vực **xác thực đa yếu tố (MFA)**. Đây là kiến thức **bảo mật chung**, áp dụng cho OIDC/OAuth, SAML, SSO, cổng doanh nghiệp và dịch vụ có bên cung cấp định danh; không phụ thuộc ngôn ngữ lập trình.

Sau bài học, bạn có thể:

1. Kiểm tra **tính xác thực của assertion/token trước khi đọc claim**.
2. Hiểu đúng `acr`, `amr`, `auth_time` (OIDC) và `AuthnContext`, `AuthnInstant` (SAML).
3. Thiết lập **bảng ánh xạ mức bảo đảm có nguồn gốc, phạm vi và phiên bản rõ ràng** thay vì suy luận từ chuỗi `mfa`.
4. Ra quyết định **cho phép, yêu cầu step-up hoặc từ chối** khi bằng chứng không đạt mức, không đủ mới hoặc không đáng tin.
5. Kiểm thử các trường hợp token sai audience, khác IdP, thiếu claim, mapping sai và kết quả xác thực cũ.

**Luận điểm chính:** *Assertion hợp lệ về mật mã* là điều kiện cần để sử dụng thông tin IdP gửi; *assertion thể hiện đúng mức MFA ứng dụng yêu cầu* là một quyết định **khác**. Không được bỏ qua một trong hai.

## 2. Ranh giới tin cậy giữa IdP và ứng dụng

Trong một hệ thống liên kết, **Relying Party (RP)** là ứng dụng nhận và sử dụng kết quả định danh; trong SAML thường gọi là **Service Provider (SP)**. IdP xác thực người dùng, xác định hoặc ghi nhận ngữ cảnh xác thực, rồi phát hành **assertion** cho RP đã có quan hệ tin cậy.

```mermaid
flowchart LR
    U[Người dùng] -->|Mật khẩu / passkey / MFA| IDP[IdP xác thực]
    IDP -->|OIDC ID token hoặc SAML assertion| RP[RP kiểm tra nguồn và giao thức]
    RP --> M[Diễn giải claim theo hợp đồng tin cậy]
    M --> P{Đạt policy của hành động?}
    P -- Có --> A[Cấp phiên / quyền phù hợp]
    P -- Chưa đủ --> S[Reauthentication / step-up]
    P -- Không thể xác minh --> D[Từ chối, không tự hạ mức]
```

Có **ba lớp kiểm tra liên tiếp**:

| Lớp | Câu hỏi kiểm tra | Ví dụ sai lầm |
|---|---|---|
| **1. Nguồn và toàn vẹn** | Assertion đến từ IdP đã tin cậy, được bảo vệ, dành cho đúng RP và đúng yêu cầu? | Nhận JWT có chữ ký từ IdP khác hoặc token cấp cho client khác |
| **2. Ngữ nghĩa claim** | `acr`/`amr` hoặc `AuthnContext` có **nghĩa gì tại chính IdP đó**, trong cấu hình đang áp dụng? | Gọi mọi giá trị `mfa` là “khóa chống phishing” |
| **3. Chính sách tài nguyên** | Mức bảo đảm, độ mới và yêu cầu bổ sung có phù hợp với hành động đang thực hiện? | Cho duyệt chuyển tiền dựa trên MFA đã hoàn thành từ sáng |

Chữ ký số bảo vệ dữ liệu khỏi sửa đổi trái phép **trên đường truyền**, không chứng minh người phát hành đã triển khai phương thức MFA đúng như ứng dụng kỳ vọng. Vì vậy việc cấp quyền cần cả **kiểm tra kỹ thuật** lẫn **hợp đồng bảo đảm xác thực** với IdP.

### 2.1. Danh tính, yếu tố và quyền truy cập là ba kết luận khác nhau

- **Subject**: ai đang được IdP khẳng định là người đã xác thực.
- **Authentication assurance**: bằng chứng/cách thức xác thực đạt yêu cầu bảo đảm nào.
- **Authorization**: tài khoản đó được phép làm gì trên tài nguyên của RP.

Claim `email`, `email_verified`, tên phòng ban hoặc vai trò không tự tạo thêm yếu tố MFA. Ngược lại, một người đã hoàn tất MFA mạnh cũng **không tự được trao quyền quản trị**. RP phải ánh xạ định danh với tài khoản và đánh giá quyền riêng.

## 3. Đọc claim OIDC đúng ý nghĩa

OIDC thường trả về **ID token** sau một luồng xác thực hợp lệ. Token là assertion gửi tới **client cụ thể**; không nên dùng ID token thay cho access token để gọi API.

Một ví dụ **minh họa**, chưa phải token JWT thực có chữ ký:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-4826",
  "aud": "finance-client",
  "exp": 1790003600,
  "iat": 1790000000,
  "auth_time": 1789999700,
  "amr": ["pwd", "otp"],
  "acr": "urn:example:assurance:password-totp",
  "nonce": "nonce-of-original-request"
}
```

`example.test` và giá trị `urn:example:assurance:password-totp` là **giả định**, không phải mã ACR chuẩn được mọi IdP hiểu hoặc một token được phép sử dụng thực tế. Các mốc thời gian chỉ minh họa định dạng Unix timestamp; không phải cấu hình tuổi token được khuyến nghị.

| Claim | Thông tin chính | Cách dùng đúng |
|---|---|---|
| `iss` | **Issuer** phát hành token | So khớp chính xác IdP/tenant đã đăng ký và metadata tin cậy |
| `sub` | Định danh chủ thể trong phạm vi issuer | Liên kết tài khoản bằng danh tính bền vững, thường theo cặp `(iss, sub)` |
| `aud` | **Audience** được phép nhận token | Phải chứa client ID phù hợp; không nhận token dành cho RP khác |
| `azp` (khi áp dụng) | Bên được ủy quyền trong ngữ cảnh nhiều audience | Kiểm tra theo quy tắc OIDC và thiết kế client |
| `exp`, `iat` | Hết hạn và thời điểm **phát hành token** | Kiểm tra thời hạn, độ lệch đồng hồ hợp lý; `iat` **không phải** lúc MFA diễn ra |
| `nonce` (khi sử dụng) | Ràng buộc token với yêu cầu xác thực của client | So khớp nonce đã khởi tạo và bảo vệ khỏi phát lại/tráo luồng |
| `auth_time` | Thời điểm người dùng **đã xác thực** theo IdP | Tính độ mới của xác thực cho hành động nhạy cảm |
| `amr` | Danh sách phương thức xác thực được IdP khai báo | Cần hiểu từ vựng và cách IdP áp dụng; không suy quá mức |
| `acr` | Lớp/ngữ cảnh bảo đảm mà IdP khai báo | Chỉ ánh xạ khi RP có **định nghĩa đã thống nhất và kiểm chứng** |

**Hai cảnh báo thực tế:**

1. `amr`, `acr` và `auth_time` **không phải lúc nào cũng được gửi**. Một số claim được yêu cầu theo luồng; RP phải kiểm tra chúng có mặt khi policy bắt buộc.
2. `amr` thường là **tập phương thức**, không chứng minh thứ tự hoặc thời điểm sử dụng từng phương thức. Sự xuất hiện của một nhãn không tự bảo đảm mọi điều kiện đối với một authenticator đa yếu tố.

### 3.1. Phân biệt `acr` với `amr`

- **`amr` trả lời gần đúng:** *IdP khai báo đã dùng những phương thức nào?* Ví dụ các mã như `pwd`, `otp` hoặc một giá trị do nhà cung cấp hỗ trợ.
- **`acr` trả lời:** *IdP tuyên bố sự kiện xác thực thuộc lớp/ngữ cảnh bảo đảm nào?* Giá trị này có thể là URI hoặc mã riêng trong chính sách.

Một IdP có thể định nghĩa `acr` tương ứng yêu cầu **MFA chống phishing** và kiểm tra điều kiện đó khi phát assertion. Một IdP khác có thể dùng giá trị giống hoặc gần giống nhưng áp dụng policy khác. Vì vậy RP **không được suy từ tên chuỗi** mà phải xác minh định nghĩa, cấu hình, chính sách thực thi và quan hệ tin cậy.

### 3.2. `auth_time` không thể thay bằng `iat`

Ví dụ một ID token phát lúc 15:00 có `iat` tương ứng 15:00, nhưng `auth_time` là 08:00 do IdP dùng lại phiên SSO đã xác thực. Nếu tác vụ yêu cầu reauthentication trong **5 phút gần nhất**, token **mới** vẫn có thể **không đạt độ mới**.

Refresh token hoặc cookie SSO có thể giúp phát hành token mới mà **không tạo sự kiện MFA mới**. RP phải áp dụng chính sách freshness dựa vào `auth_time`/bằng chứng tương đương, không dùng thời điểm refresh token.

## 4. Kiểm tra token OIDC trước khi dùng claim

Một RP không nên đọc `acr`/`amr` rồi cấp quyền chỉ vì JSON trông hợp lý. Trước tiên phải hoàn tất **kiểm tra giao thức**.

### 4.1. Các bước thiết yếu

1. **Gắn đúng IdP với yêu cầu khởi tạo:** xác định issuer được phép, không tùy chọn issuer từ một claim do người dùng tự cung cấp. Với đa IdP, cần ngăn mix-up trong callback.
2. **Bảo vệ luồng authorization:** kiểm tra `state`, redirect URI và các ràng buộc của Authorization Code Flow; dùng **PKCE** theo thiết kế và yêu cầu bảo mật hiện hành.
3. **Xác minh ID token:** chữ ký/thuật toán cho phép bằng khóa tin cậy của issuer, `iss`, `aud`, `azp` khi áp dụng, `exp`, `iat`, `nonce` khi được dùng, subject và các quy tắc đặc tả liên quan.
4. **Liên kết đúng tài khoản:** dùng định danh bền vững, thường cặp `iss` + `sub`, cùng chính sách tenant/account linking. Không tự gộp tài khoản chỉ theo `email`.
5. **Chỉ sau đó diễn giải assurance:** `acr`, `amr`, `auth_time` theo hợp đồng IdP/RP và yêu cầu của từng tài nguyên.
6. **Ra quyết định cấp phiên/quyền:** nếu đủ điều kiện thì cấp session phù hợp; nếu thiếu thì step-up hoặc từ chối, không tự điền claim tối ưu.

Nếu RP nhận **access token** để gọi API, resource server phải xác minh token theo định dạng và hợp đồng của chính nó (ví dụ chữ ký JWT hoặc introspection cho token opaque), cùng issuer, audience, expiry, scope và quyền. **Không dùng bộ quy tắc của ID token để chấp nhận mọi access token**, cũng không dùng ID token làm credential API.

### 4.2. Kết quả không thể kiểm tra phải thất bại an toàn

Chữ ký không hợp lệ, issuer lạ, audience sai, nonce không khớp, token hết hạn hoặc callback sai giao dịch đều là **lỗi xác thực assertion**. Không cần xét `acr` cao hay thấp nữa: **không cấp phiên/quyền dựa vào token đó**.

Khi chỉ **mức assurance** còn thiếu nhưng assertion hợp lệ, RP có thể cho phép **tác vụ ít nhạy cảm** theo chính sách và chặn tác vụ cần MFA mạnh. Không đánh đồng “thiếu ACR” với “token bị giả”; nhưng cũng **không mặc định thiếu ACR nghĩa là đã đạt AAL cao**.

## 5. Ánh xạ mức bảo đảm: hợp đồng thay vì so sánh chuỗi

Một ứng dụng có thể muốn ba mức truy cập:

- **Đọc thông tin cơ bản:** chấp nhận phiên xác thực hợp lệ theo chính sách.
- **Xem dữ liệu nhạy cảm:** yêu cầu MFA được công nhận, còn đủ mới.
- **Quản trị hoặc phê duyệt quan trọng:** yêu cầu phương thức **chống phishing** và độ mới chặt hơn.

Để quyết định, RP cần **bảng ánh xạ được kiểm soát** giữa kết quả IdP phát hành và các thuộc tính assurance nội bộ. Ví dụ sau chỉ minh họa cách thiết kế; mọi URI đều **giả định**.

| Issuer/điều kiện đã xác minh | ACR của IdP (giả định) | Nghĩa được thỏa thuận | Mức nội bộ được phép dùng |
|---|---|---|---|
| `https://id.example.test` + policy v3 | `urn:example:acr:pwd` | Chỉ password | `BASE_AUTH` |
| Cùng IdP + policy v3 | `urn:example:acr:pwd-totp` | Password + TOTP, không chống phishing | `MFA_NON_PR` |
| Cùng IdP + policy v3 | `urn:example:acr:fido2-uv` | WebAuthn/FIDO2, có UV được kiểm tra, policy chống phishing | `MFA_PR` |
| Cùng IdP nhưng ACR không có/không nhận diện | Bất kỳ giá trị lạ | Chưa có nghĩa được thống nhất | `UNVERIFIED_ASSURANCE` |
| IdP khác, chưa có hợp đồng | `urn:example:acr:fido2-uv` | Không thể mượn mapping của issuer đầu | `UNVERIFIED_ASSURANCE` |

Ở đây `PR` viết tắt **phishing-resistant**; bảng **không phải** quy định rằng các ACR trên tự động đạt NIST AAL2/AAL3 hoặc tương đương. Muốn gắn với một mức tiêu chuẩn cần chứng minh **yêu cầu đầy đủ của mức đó**, không chỉ dựa vào tên phương thức.

### 5.1. Bảng mapping phải có những thông tin nào?

Mỗi dòng mapping cần tối thiểu:

- **Issuer và tenant/trust domain** được phép; không áp mapping chung cho mọi IdP.
- **Giá trị claim và phiên bản policy** (hoặc hợp đồng tương đương) dùng để phát hành nó.
- **Định nghĩa phương thức** và các kiểm soát bắt buộc: số yếu tố, đặc tính authenticator, phishing resistance, user verification, rủi ro fallback.
- **Mức nội bộ và yêu cầu freshness** mà RP cho phép dựa vào claim đó.
- **Người chịu trách nhiệm**, ngày rà soát, điều kiện thay đổi và hành vi khi IdP đổi cấu hình.

Đặc biệt khi IdP cho phép **fallback** từ phương thức mạnh sang SMS hoặc email, không được phát cùng một ACR “phishing-resistant” chỉ vì cả hai luồng đều hiện màn hình “MFA completed”. IdP phải bảo đảm **ACR phản ánh phương thức thực tế được sử dụng** hoặc RP phải giảm mức kết luận.

### 5.2. Đừng “tăng hạng” chỉ nhờ hai claim

Ví dụ `amr: ["pwd", "otp"]` cộng với một `acr` không rõ nghĩa **không được nâng lên** `MFA_PR`. OTP có thể chuyển tiếp qua phishing. Ngược lại, thiếu `amr` **không tự phủ nhận** một ACR đã được định nghĩa, thực thi và kiểm chứng rõ trong hợp đồng — nhưng nếu chính sách RP **bắt buộc cả hai** thì phải kiểm tra cả hai.

**Quy tắc:** Chỉ kết luận những thuộc tính mà **nguồn tin cậy đã cam kết và phía nhận có thể xác minh đủ**. Mọi suy luận từ tên nhãn hoặc “dịch vụ này thường dùng passkey” đều là giả định không phù hợp để mở quyền nhạy cảm.

## 6. Phân biệt AAL, IAL, FAL và yêu cầu chống phishing

Khi tổ chức áp dụng **NIST Digital Identity Guidelines**, cần phân biệt các khía cạnh bảo đảm thay vì nén hết vào một chuỗi “level 2”:

| Khía cạnh | Vấn đề được đánh giá | Ví dụ câu hỏi |
|---|---|---|
| **IAL — Identity Assurance Level** | Mức bảo đảm của quá trình **xác minh danh tính ban đầu** | Tài khoản được gắn với một danh tính thực đến mức nào? |
| **AAL — Authentication Assurance Level** | Mức bảo đảm của **cơ chế xác thực** người sử dụng | Authenticator và quy trình xác thực có đáp ứng yêu cầu AAL tương ứng không? |
| **FAL — Federation Assurance Level** | Mức bảo đảm khi **truyền và sử dụng assertion** giữa các bên | IdP và RP bảo vệ, ràng buộc assertion và quan hệ liên kết ra sao? |

Một token có `acr` ghi “AAL2” **không tự chứng minh** quá trình identity proofing đạt IAL2, hay federation đạt FAL2. Tương tự, một phiên MFA mạnh tại IdP không bù được lỗi RP chấp nhận token sai audience. Các mức phải được đánh giá theo **đúng phiên bản tiêu chuẩn áp dụng**, đặc tính kỹ thuật và hợp đồng tin cậy.

### 6.1. MFA và phishing resistance là những thuộc tính cần kiểm tra riêng

**Password + TOTP** có thể là MFA hợp lệ theo một chính sách, nhưng mã TOTP có thể bị lừa nhập và chuyển tiếp ngay tới website thật. **WebAuthn/FIDO2** được triển khai đúng có thể cung cấp khả năng chống phishing nhờ bằng chứng gắn với RP ID/origin; việc đáp ứng mức bảo đảm cụ thể còn phụ thuộc yêu cầu user verification, đặc tính authenticator và các kiểm soát khác.

Do đó, thay vì chỉ lưu `mfa=true`, một policy nội bộ có thể tách:

```text
authenticated_subject = đã xác minh
assurance_class      = BASE_AUTH | MFA_NON_PR | MFA_PR | UNKNOWN
auth_time            = thời điểm IdP xác thực thực sự
issuer_context       = IdP / tenant / mapping policy version
session_risk         = các tín hiệu dùng riêng cho quyết định truy cập
```

Các tên trên là **mô hình chính sách minh họa**, không phải claim chuẩn của OIDC/SAML. Đặc biệt `MFA_PR` ở đây **không phải phép chứng nhận AAL3**. Nếu cần một AAL cụ thể, bảng mapping phải liên kết đến yêu cầu đầy đủ của tiêu chuẩn, bằng chứng đáp ứng và phạm vi tuân thủ.

### 6.2. Không làm mất assurance khi đi qua nhiều tầng

Một kiến trúc có thể là **IdP gốc → broker định danh → RP**. RP chỉ thấy assertion của broker, không trực tiếp thấy sự kiện MFA ở IdP gốc. Broker có thể chuẩn hóa một ACR nội bộ, nhưng chỉ được khai báo mức mà nó **có thể bảo đảm từ kết quả đã xác minh và quan hệ tin cậy tới upstream**.

Nếu broker không nhận được phương thức hoặc thời điểm xác thực từ upstream, nó không nên tự thêm `acr=strong-mfa` chỉ vì khách hàng đang dùng gói doanh nghiệp. Cần quy tắc truyền mức bảo đảm hoặc hạ xuống mức chưa xác minh, đồng thời xác định ai chịu trách nhiệm giám sát thay đổi cấu hình upstream.

## 7. SAML: kiểm tra AuthnContext và AuthnInstant

Hệ thống liên kết không chỉ dùng OIDC. Với **SAML 2.0**, IdP có thể phát assertion chứa **AuthnStatement**, **AuthnContext**, thời điểm xác thực và thông tin tham chiếu phiên.

Ví dụ **trích đoạn mô tả**, không phải SAML response hoàn chỉnh hoặc một assertion có chữ ký hợp lệ:

```xml
<saml:AuthnStatement
    AuthnInstant="2026-12-01T03:00:00Z"
    SessionIndex="session-reference-123">
  <saml:AuthnContext>
    <saml:AuthnContextClassRef>
      urn:example:authn:password-totp
    </saml:AuthnContextClassRef>
  </saml:AuthnContext>
</saml:AuthnStatement>
```

Giá trị `urn:example:authn:password-totp` là **chuỗi minh họa**, chỉ có nghĩa khi IdP và SP thỏa thuận và thực thi. Nó **không** tự tương đương một AAL chuẩn. `SessionIndex` là tham chiếu liên quan phiên SAML, có thể phục vụ Single Logout; không phải bearer token hay bằng chứng MFA thứ hai.

### 7.1. Kiểm tra toàn bộ assertion trước khi dùng AuthnContext

SP phải xác minh những điều kiện của SAML response/assertion được áp dụng cho luồng của mình, ví dụ:

1. **Nguồn phát hành và tin cậy chữ ký:** IdP đúng cấu hình; kiểm tra chữ ký với khóa/chứng chỉ đã tin cậy, vị trí chữ ký và đối tượng được ký đúng theo profile/triển khai.
2. **Đối tượng nhận và ràng buộc request:** `AudienceRestriction`, `Recipient`, `Destination`, `InResponseTo` khi áp dụng, SP/entity ID và endpoint phù hợp.
3. **Thời hạn và phát lại:** `NotBefore`, `NotOnOrAfter`, `SubjectConfirmationData` và cơ chế phát hiện assertion đã sử dụng.
4. **Danh tính người dùng:** subject/NameID được liên kết với đúng tài khoản và tenant; không dùng email hoặc NameID thiếu chính sách liên kết làm khóa duy nhất xuyên IdP.
5. **Ngữ cảnh xác thực:** chỉ sau đó đọc `AuthnInstant`, `AuthnContextClassRef` và mapping bảo đảm theo thỏa thuận.

**Một SP không được cấp quyền nhạy cảm chỉ vì trong XML có `AuthnContextClassRef` đẹp mắt.** Nếu chữ ký bao phủ phần khác, assertion không được kiểm chứng, hoặc giá trị đến từ IdP chưa được phép, kết luận assurance không đáng tin cậy.

### 7.2. Yêu cầu xác thực mạnh hơn bằng SAML

Một SP có thể gửi `AuthnRequest` với **`RequestedAuthnContext`** để bày tỏ lớp xác thực mong muốn, hoặc sử dụng **`ForceAuthn`** cho yêu cầu xác thực lại khi IdP hỗ trợ. Nhưng **yêu cầu** không phải **bằng chứng kết quả**.

SP vẫn phải kiểm tra assertion trả về: nguồn, thời điểm `AuthnInstant`, `AuthnContext` thực tế và policy của hành động. Khi IdP không thể đáp ứng mức yêu cầu, SP nên từ chối thao tác tương ứng hoặc chuyển sang đường xác thực khác **được phê duyệt**, không tự giả định step-up đã diễn ra.

### 7.3. Đừng áp ngữ nghĩa OIDC vào SAML một cách máy móc

| OIDC | SAML gần tương ứng | Khác biệt cần nhớ |
|---|---|---|
| `iss` | `Issuer` | Cùng vai trò nguồn phát hành, nhưng hình thức assertion/quy tắc kiểm tra khác |
| `sub` | Subject/`NameID` | Không bảo đảm cùng tính bền vững hoặc phạm vi nếu không có hợp đồng |
| `auth_time` | `AuthnInstant` | Đều liên quan thời điểm xác thực, cần hiểu theo ngữ cảnh/protocol |
| `acr` | `AuthnContextClassRef` | Làm việc qua **mapping đã thỏa thuận**, không so sánh chuỗi trực tiếp |
| Một số `amr` | Thông tin bổ sung tùy profile/attributes | Không có mapping một-một bắt buộc cho mọi bộ phương thức |
| `sid` trong một số luồng logout | `SessionIndex` | Là tham chiếu phiên, không phải chỉ báo assurance |

## 8. Thiết kế policy engine cho RP: xác minh rồi mới ánh xạ

Giả sử một ứng dụng có quy tắc:

- Đọc trang thông tin chung: chấp nhận `BASE_AUTH` trở lên.
- Xem dữ liệu nhân sự nhạy cảm: yêu cầu `MFA_NON_PR` hoặc mức bảo đảm cao hơn **được chính policy công nhận**, trong 30 phút gần nhất.
- Phê duyệt thanh toán: yêu cầu `MFA_PR`, xác thực trong 5 phút gần nhất và có quyền phê duyệt giao dịch.

Các khoảng 30 phút và 5 phút **chỉ là giá trị minh họa**, không phải yêu cầu cố định của NIST hoặc OIDC.

### 8.1. Mã giả độc lập nền tảng

```text
EVALUATE_FEDERATED_LOGIN(assertion, requested_action, auth_request):
    verified = VALIDATE_PROTOCOL_AND_ASSERTION(assertion, auth_request)
    if verified.failed:
        return DENY("assertion không hợp lệ")

    principal = RESOLVE_SUBJECT(verified.issuer, verified.subject, tenant)
    if principal.not_allowed:
        return DENY("tài khoản/tenant không được cấp quyền")

    policy = RESOURCE_POLICY(requested_action)
    mapping = TRUSTED_MAPPING(
        issuer=verified.issuer,
        tenant=verified.tenant,
        assurance_claim=verified.acr_or_authn_context,
        contract_version=ACTIVE_TRUST_CONTRACT
    )

    if mapping.unknown:
        if policy.requires_strong_assurance:
            return STEP_UP_OR_DENY("không chứng minh được mức bảo đảm")
        return ALLOW_ONLY_IF_BASE_AUTH_POLICY_IS_SATISFIED()

    if policy.requires_method_evidence:
        CHECK_METHOD_CLAIMS_WHEN_PRESENT_AND_REQUIRED(verified, mapping)

    if mapping.assurance < policy.required_assurance:
        return STEP_UP_OR_DENY("mức bảo đảm chưa đủ")

    if policy.requires_fresh_authentication:
        if verified.auth_time_missing_or_untrusted:
            return STEP_UP_OR_DENY("thiếu thời điểm xác thực tin cậy")
        if VERIFIED_AUTH_AGE(verified.auth_time) > policy.max_auth_age:
            return STEP_UP_OR_DENY("xác thực đã quá cũ")

    if principal.lacks_permission_for(requested_action):
        return DENY("không đủ quyền dù đã MFA")

    return ALLOW_WITH_SCOPED_SESSION_AND_AUDIT()
```

Trong mã giả, `<` so sánh assurance chỉ là **quan hệ do chính sách nội bộ định nghĩa**. Trên thực tế các lớp bảo đảm có thể có **nhiều thuộc tính không sắp được thành một thang đơn giản**. Ví dụ một phương thức chống phishing nhưng chưa đáp ứng yêu cầu quản trị thiết bị của tổ chức không tự tương đương mọi policy mạnh khác.

### 8.2. Bốn trạng thái kết quả nên tách biệt

| Kết quả | Khi nào dùng | Hành vi |
|---|---|---|
| **INVALID_ASSERTION** | Chữ ký, issuer, audience, request binding hoặc hạn không hợp lệ | **Từ chối**, không tin bất kỳ claim nào |
| **VALID_BUT_INSUFFICIENT** | Assertion hợp lệ nhưng assurance/freshness thấp hơn yêu cầu | Cho phép chỉ phạm vi thấp nếu policy cho phép; yêu cầu step-up với tác vụ nhạy cảm |
| **UNKNOWN_ASSURANCE** | `acr`/`AuthnContext` thiếu, lạ hoặc chưa có mapping | Không tự nâng hạng; hỏi IdP/reauth hoặc từ chối quyền cần assurance |
| **VALID_AND_SUFFICIENT** | Nguồn, ngữ nghĩa, độ mới và quyền đều đạt | Cấp session/quyền **đúng phạm vi** của hành động |

**Không dựa vào claim từ client không được bảo vệ:** một request JSON ghi `"mfa": true`, `"level": 3` hoặc `"auth_time": "now"` không thay cho assertion đã xác minh ở server.

## 9. Step-up qua IdP: yêu cầu, kết quả và giới hạn

Khi RP cần mức mạnh hơn, nó có thể yêu cầu **reauthentication** (xác thực lại) hoặc **step-up** (nâng mức bảo đảm). Đây không chỉ là việc mở lại trang IdP.

### 9.1. Ví dụ OIDC

Giả sử phiên RP có assurance `MFA_NON_PR` từ password + TOTP. Người dùng muốn thêm một khóa quản trị, đòi `MFA_PR` còn đủ mới.

1. RP khởi tạo **một giao dịch xác thực mới** và lưu trạng thái correlation an toàn.
2. RP gửi yêu cầu tới IdP với các tham số phù hợp như `max_age` và **`acr_values`** theo hợp đồng; `prompt=login` hoặc yêu cầu khác có thể được dùng khi cần và được IdP hỗ trợ.
3. IdP chọn phương thức và thực hiện xác thực theo chính sách, không chỉ tái sử dụng cookie SSO nếu yêu cầu đòi bước mới.
4. RP xác minh **toàn bộ kết quả OIDC**, gồm `state`, code/PKCE, ID token, và `nonce` khi áp dụng; sau đó kiểm tra **ACR thực nhận** và `auth_time`.
5. Chỉ khi assurance, freshness và quyền đạt policy, RP mới cho phép hành động; nếu IdP trả về mức thấp, không có bằng chứng hoặc lỗi thì **không mở quyền**.

Ví dụ `max_age=0` yêu cầu IdP thực hiện xác thực lại theo OIDC; tuy nhiên nó **không tự đảm bảo phishing-resistant MFA**. Cần đánh giá **ACR đã đạt** và cam kết của IdP. `acr_values` là giá trị yêu cầu/ưu tiên theo thỏa thuận; không phải giấy chứng nhận cho kết quả sau cùng.

### 9.2. Yêu cầu step-up không làm mới mọi mức bảo đảm

Một IdP có thể khai báo thời điểm xác thực lại mà không chứng minh **phương thức mới đúng chính sách RP**. Ngược lại, IdP có thể ghi sự kiện step-up có mức mạnh nhưng `auth_time`/claims không đủ để RP biết **khi nào mức mạnh ấy thực sự đạt được**. Nếu chính sách đòi mức bảo đảm **và** độ mới của chính mức đó, RP cần một **hợp đồng claim rõ ràng** hoặc cơ chế xác thực bổ sung được kiểm chứng, không suy ra từ riêng hai timestamp.

Nếu IdP không thể diễn đạt thuộc tính được yêu cầu, RP cần chọn **tích hợp được chuẩn hóa hơn, phương thức được hỗ trợ trực tiếp, hoặc từ chối thao tác**; không cho phép người dùng “xác nhận đã MFA” bằng một checkbox.

### 9.3. Không tạo vòng lặp đăng nhập vô hạn

Nếu RP yêu cầu `MFA_PR` nhưng IdP liên tục trả `MFA_NON_PR`, ứng dụng không nên redirect mãi. Hãy giới hạn số lần thử, hiển thị lý do chung an toàn, cung cấp hướng dẫn đăng ký authenticator mạnh hoặc liên hệ hỗ trợ, và ghi **mismatch policy** để đội vận hành xử lý.

## 10. Ánh xạ khi có nhiều IdP, broker hoặc nhiều tenant

Mọi hệ thống liên kết đều có nguy cơ **nhầm phạm vi tin cậy** khi nhận một chuỗi claim giống nhau từ những nhà cung cấp khác nhau.

### 10.1. Issuer và tenant là thành phần của chính sách

Giả sử:

- IdP A quy định `acr=corp-strong` chỉ được phát sau WebAuthn có UV.
- IdP B cũng dùng `acr=corp-strong` nhưng có thể phát sau password + SMS.

RP **không được dùng chung một dòng mapping** chỉ vì tên chuỗi giống nhau. Cần gắn mapping với **issuer, tenant/trust domain, policy version và hợp đồng**. Nếu RP cho phép nhiều IdP, danh tính người dùng cũng phải được liên kết cẩn thận: hai ID token có cùng email không có nghĩa có cùng subject.

### 10.2. Broker không được “sáng tác” ACR mạnh hơn upstream

Khi broker nhận kết quả từ IdP gốc rồi phát assertion cho RP, hãy kiểm tra:

- Broker xác minh token/assertion upstream với **đúng issuer và audience** chưa?
- Broker biết nghĩa của ACR/AuthnContext upstream, hay chỉ thấy `mfa=true`?
- Có áp dụng bước **step-up thực tế** hay chỉ đổi tên claim?
- Mapping có hạn chế fallback yếu và thay đổi cấu hình upstream không?
- RP tin cậy issuer của **broker** và mapping của broker, thay vì giả định RP đang nhận trực tiếp token IdP gốc không?

Đường liên kết có nhiều tầng chỉ mạnh bằng **những cam kết thực sự được kiểm tra qua toàn chuỗi**. Một ACR có tên rất mạnh ở tầng cuối không cứu được việc broker đã tin vào assertion upstream sai issuer hoặc bị hạ phương thức mà không cập nhật mức.

### 10.3. Thay đổi cấu hình IdP phải kích hoạt đánh giá lại mapping

Những thay đổi như thêm SMS fallback, cho phép recovery bằng email, thay yêu cầu UV, bật đồng bộ credential, thay cấp xác thực mặc định hoặc đổi IdP chính có thể làm **nghĩa thực tế của ACR thay đổi**. Tổ chức nên:

1. Có người chịu trách nhiệm cho từng mapping.
2. Kiểm thử lại khi cập nhật cấu hình/authenticator/IdP.
3. Lưu phiên bản mapping và mốc hiệu lực; xác định cách xử lý session cũ.
4. Giám sát assertion thực tế để phát hiện claim lạ, thiếu hoặc không khớp kỳ vọng.

Không lấy việc “issuer vẫn như cũ” làm bằng chứng rằng policy MFA của IdP chưa thay đổi.

## 11. Bốn tình huống thực tế

### Tình huống A — MFA thành công nhưng không chống phishing

**Bối cảnh:** Nhân viên mở trang báo cáo qua SSO. IdP trả `amr=["pwd","otp"]`, `acr=urn:example:acr:pwd-totp`; RP cần MFA để xem báo cáo nhưng **cần MFA chống phishing** khi cấp quyền quản trị.

**Quyết định:** Nếu mapping đáng tin, cho xem báo cáo khi các điều kiện khác đạt. **Không** cho cấp quyền quản trị vì TOTP có thể chuyển tiếp qua phishing. Yêu cầu step-up bằng phương thức đáp ứng lớp `MFA_PR`.

### Tình huống B — IdP hợp lệ, audience sai

**Bối cảnh:** Ứng dụng HR nhận ID token có chữ ký hợp lệ từ IdP công ty, nhưng `aud` là client ID của ứng dụng Finance.

**Quyết định:** **Từ chối token**; chưa cần đọc `acr`. Một assertion chỉ được dùng bởi đối tượng nhận đã được IdP cấp phép. Không cho phép người dùng sửa client ID ở giao diện để “hợp thức hóa” token.

### Tình huống C — Token mới nhưng xác thực đã cũ

**Bối cảnh:** Người dùng xác thực bằng passkey lúc 08:00. Đến 16:00, IdP cấp ID token mới từ SSO session, có `iat` mới nhưng `auth_time` là 08:00. Hành động chuyển tiền đòi xác thực lại trong 5 phút gần nhất.

**Quyết định:** Mức phương thức có thể đủ, nhưng **freshness không đủ**. RP yêu cầu reauthentication/step-up và kiểm tra kết quả thật trước khi cho duyệt, không lấy `iat` làm `auth_time`.

### Tình huống D — SAML có AuthnContext lạ

**Bối cảnh:** SP nhận SAML assertion có chữ ký hợp lệ, `AuthnContextClassRef=urn:partner:login:v4`, nhưng chưa có hợp đồng giải thích giá trị đó.

**Quyết định:** **Không tự ánh xạ** thành AAL2 hoặc `MFA_PR`. SP có thể cho truy cập chức năng ít nhạy cảm nếu chính sách chấp nhận assertion xác thực cơ bản; chức năng đòi MFA mạnh phải bị chặn đến khi có mapping được xác minh hoặc một đường step-up được duyệt.

## 12. Bảng kiểm thử âm và kỳ vọng

Kiểm thử nên dùng **IdP/tài khoản giả lập hoặc môi trường được phép**, không tìm cách giả mạo token thật của người khác. Đặt mock/assertion thử theo cấu hình an toàn và kiểm tra policy engine ở RP.

| Ca thử | Dữ liệu đầu vào mô phỏng | Kết quả mong đợi |
|---|---|---|
| 1. Issuer không tin cậy | Token ký hợp lệ nhưng từ IdP chưa đăng ký | **INVALID_ASSERTION**, từ chối |
| 2. Sai audience | ID token cấp cho RP khác | Từ chối, không xét assurance |
| 3. Token hết hạn | `exp` trong quá khứ | Từ chối |
| 4. Nonce/state không khớp | Callback của một giao dịch khác | Từ chối; không gắn vào phiên hiện tại |
| 5. ACR lạ | `acr` chưa có mapping từ issuer đã tin | **UNKNOWN_ASSURANCE**, không cấp quyền cần MFA mạnh |
| 6. Thiếu `auth_time` | Policy yêu cầu freshness nhưng token không có thông tin | Reauth/step-up hoặc từ chối hành động |
| 7. Token mới, auth cũ | `iat` mới, `auth_time` quá cũ | Không mở hành động cần xác thực gần đây |
| 8. MFA yếu | `acr` đã map tới password + TOTP | Chỉ cho phép policy tương ứng, không nâng lên chống phishing |
| 9. Cùng ACR, issuer khác | IdP B dùng nhãn của IdP A | Không áp mapping IdP A |
| 10. AuthnContext SAML chưa biết | Assertion SAML hợp lệ nhưng class lạ | Không giả định mức cao |
| 11. Claim mâu thuẫn với policy IdP | ACR mạnh nhưng tín hiệu phương thức/recovery bất thường | Chặn hành động nhạy cảm, điều tra ngữ nghĩa/mapping |
| 12. IdP từ chối step-up | Kết quả vẫn ở lớp thấp | Không cấp quyền nhạy cảm, không redirect vô hạn |
| 13. Thay ACR cấu hình | Fallback yếu được bật nhưng ACR giữ nguyên | Báo sai lệch, vô hiệu mapping mạnh cho đến khi làm rõ |
| 14. Subject từ tenant khác | Email giống nhau, `iss/sub` khác | Không gộp danh tính hoặc quyền |

**Lưu ý ở ca 11:** Mâu thuẫn chỉ có ý nghĩa sau khi hiểu chính xác ngữ nghĩa và phạm vi claim; một `amr` không liệt kê đủ mọi bước không luôn là dấu hiệu gian lận. Với chức năng nhạy cảm, **tạm không cấp mức cao khi có bằng chứng không nhất quán**, rồi làm rõ với IdP thay vì tự “sửa” claim.

## 13. Vận hành và giám sát: claim hợp lệ hôm nay có còn đáng tin ngày mai?

Một tích hợp federated MFA không chỉ là kiểm tra chữ ký JWT một lần rồi kết thúc dự án. IdP có thể đổi chính sách, ứng dụng có thể thêm tài nguyên nhạy cảm, hoặc hệ thống liên kết có thêm broker/tenant. Tất cả có thể ảnh hưởng **nghĩa của assurance**.

### 13.1. Những thay đổi cần đánh giá lại

- IdP đổi yêu cầu MFA, đặc biệt thêm **phương thức fallback** hoặc cho phép bypass với thiết bị “đáng tin”.
- Thay danh sách IdP, tên tenant, client ID, RP ID, chính sách quản trị và phạm vi tài khoản được liên kết.
- Thay cách phát hành `amr`, `acr`, `auth_time`, `AuthnContextClassRef` hoặc lớp mặc định khi thiếu phương thức.
- Thay chứng chỉ/khóa ký, metadata discovery, endpoint SAML/OIDC và chính sách chống replay.
- Thêm một broker định danh hoặc thay quan hệ tin cậy với upstream IdP.
- Nâng policy RP từ “MFA bất kỳ” lên “MFA chống phishing trong cửa sổ độ mới ngắn”.

Khi phát hiện thay đổi chưa được phê duyệt, ưu tiên **ngừng cấp quyền cần mức bảo đảm chưa chứng minh**; vẫn có thể giữ chức năng ít nhạy cảm nếu xác thực nền còn hợp lệ và chính sách cho phép.

### 13.2. Audit vừa đủ, không ghi lại bearer token

Một quyết định cấp quyền nên có dấu vết:

| Nên ghi | Không nên ghi |
|---|---|
| ID sự kiện, request correlation ID không nhạy cảm, thời điểm | ID token, access token, refresh token nguyên vẹn |
| Issuer/trust domain đã nhận diện, client ID/audience | Cookie phiên, authorization code, private key |
| Subject dưới dạng định danh nội bộ hoặc đã được bảo vệ | Password, seed OTP, mã OTP vừa nhập |
| ACR nội bộ đã ánh xạ và phiên bản mapping | Assertion SAML/XML đầy đủ chứa dữ liệu riêng tư |
| Trạng thái kiểm tra: `INVALID_ASSERTION`, `UNKNOWN_ASSURANCE`, `STEP_UP_REQUIRED`, `ALLOW` | Các claim nhạy cảm không cần thiết như hồ sơ cá nhân toàn bộ |
| Auth time đã kiểm chứng theo nhu cầu, policy của hành động, lý do ra quyết định | Nội dung token đủ để bất kỳ ai có thể phát lại xác thực |

Log nên hỗ trợ **đối chiếu** giữa sự kiện xác thực tại IdP, assertion được RP chấp nhận và quyết định cấp quyền ở RP. Không làm lộ nguyên bearer credential chỉ để “dễ debug”.

### 13.3. Khi claim đột nhiên thay đổi

Nếu ứng dụng thấy ACR lạ tăng đột ngột hoặc tất cả phiên SSO đều xuất hiện `acr=strong` dù IdP vừa bật SMS fallback, cần:

1. Xác minh kết quả bằng **mẫu đăng nhập được phép** và policy hiện hành của IdP.
2. So sánh hợp đồng tin cậy/mapping version, không sửa tùy tiện giá trị đã ký.
3. Tạm không cấp quyền nhạy cảm theo mapping có nghi vấn.
4. Phối hợp IdP làm rõ phương thức thực tế, thời gian xác thực và cách phát claim.
5. Kiểm thử lại trước khi khôi phục quyền dựa trên mức bảo đảm đó.

Đây là lỗi **ngữ nghĩa và quản trị tích hợp** chứ không nhất thiết là dấu hiệu kẻ tấn công giả mạo chữ ký.

## 14. Bài tập có đáp án

### Bài 1 — Claim `mfa` và giao dịch nhạy cảm

**Đề:** OIDC token hợp lệ có `amr=["pwd","otp"]`. RP yêu cầu MFA chống phishing để duyệt một lệnh thanh toán.

**Đáp án:** Không đủ. Password + OTP có thể đáp ứng một lớp MFA nhưng **không mặc định chống phishing**. Phải kiểm tra mapping tin cậy và yêu cầu step-up đến phương thức phù hợp nếu chưa đạt.

### Bài 2 — Cùng giá trị ACR ở hai IdP

**Đề:** IdP A và B đều trả `acr=urn:example:acr:strong`, nhưng A yêu cầu WebAuthn với UV, B cho phép SMS.

**Đáp án:** Không dùng cùng một mapping chỉ theo tên. Ánh xạ theo **issuer, tenant, policy version và cam kết thực thi**; cho mức cao chỉ khi nguồn và nội dung thực sự đáp ứng.

### Bài 3 — ID token mới, sự kiện MFA cũ

**Đề:** `iat` tương ứng 14:00, `auth_time` tương ứng 08:00. RP yêu cầu xác thực trong 5 phút gần nhất.

**Đáp án:** Không đạt freshness dù token mới phát hành. Yêu cầu reauthentication, kiểm tra **`auth_time` kết quả mới** cùng assurance thực tế trước khi mở quyền.

### Bài 4 — Assertion SAML có chữ ký nhưng không đúng SP

**Đề:** SP của hệ thống HR nhận assertion từ IdP đã tin cậy, có `AuthnContextClassRef` mức mạnh, nhưng AudienceRestriction dành cho hệ thống Finance.

**Đáp án:** Từ chối vì **sai đối tượng nhận**. Không được dựa vào AuthnContext khi assertion không hợp lệ cho chính SP đó.

### Bài 5 — Một IdP không trả `acr`

**Đề:** Token OIDC hợp lệ về chữ ký, subject và audience; `acr` bị thiếu. RP có chức năng xem tin nội bộ và chức năng cấp quyền quản trị.

**Đáp án:** Có thể cho xem tin nếu **policy xác thực nền** cho phép; không tự cấp quyền quản trị. Cần step-up, đổi tích hợp hoặc nhận bằng chứng assurance được tin cậy.

### Bài 6 — Step-up chỉ là redirect

**Đề:** RP yêu cầu mức cao rồi chuyển người dùng sang IdP. IdP dùng lại SSO cookie, trả ACR cũ; RP cho phép thao tác vì “đã quay lại từ IdP”.

**Đáp án:** Sai. **Yêu cầu step-up không phải kết quả step-up**. RP phải kiểm tra claim/assurance và độ mới thực tế, từ chối nếu mức thấp hơn chính sách.

### Bài 7 — Broker đổi tên assurance

**Đề:** Broker nhận `mfa=true` từ IdP gốc rồi phát `acr=phishing-resistant` cho RP, không biết phương thức upstream.

**Đáp án:** Không có cơ sở nâng hạng. Broker cần hợp đồng và bằng chứng từ upstream, hoặc thực hiện xác thực mạnh ở tầng mình theo chính sách; nếu không phải phát mức **chưa xác minh**.

### Bài 8 — Email trùng ở hai tenant

**Đề:** Một người có cùng địa chỉ email tại hai tenant. RP tự gán cả hai assertion vào một tài khoản admin.

**Đáp án:** Không an toàn. Phải liên kết theo **issuer, subject, tenant và chính sách quản trị tài khoản**, không dựa duy nhất vào email.

## 15. Checklist cho thiết kế và rà soát tích hợp

- [ ] RP có danh sách **issuer/trust domain/tenant** được phê duyệt và metadata đáng tin.
- [ ] Xác minh **chữ ký, thuật toán, audience, issuer, hạn và request binding** đúng giao thức trước khi xử lý claim.
- [ ] OIDC client kiểm tra `state`, redirect URI, PKCE, `nonce` và `azp` khi áp dụng.
- [ ] SAML SP kiểm tra chữ ký, AudienceRestriction, Recipient/Destination, `InResponseTo` và chống replay theo profile.
- [ ] Không dùng **ID token thay access token**, không tin JWT chỉ vì token có hình thức chuẩn.
- [ ] Subject được ánh xạ có xét **issuer và tenant**; không tự gộp theo `email`.
- [ ] `acr`, `amr`, `AuthnContext` có **hợp đồng ngữ nghĩa và người sở hữu mapping**.
- [ ] Đã tách **mức MFA**, **khả năng chống phishing**, **độ mới** và **quyền hành động**.
- [ ] Không gán nhãn AAL/IAL/FAL chỉ từ một claim chưa được kiểm chứng.
- [ ] Khi policy yêu cầu, **`auth_time`/`AuthnInstant`** đáng tin được kiểm tra; `iat` không thay thế.
- [ ] Claim thiếu/lạ/mâu thuẫn không tự được nâng mức; có quy trình step-up hoặc từ chối an toàn.
- [ ] RP kiểm tra **kết quả** step-up, không chỉ việc đã yêu cầu hoặc redirect sang IdP.
- [ ] Các giá trị mapping được **phân tách theo issuer/tenant/policy version**, không áp cho mọi IdP.
- [ ] Có kiểm thử fallback yếu, thay đổi cấu hình IdP, issuer mới, broker nhiều tầng và nhiều tenant.
- [ ] Chính sách cấp quyền khác nhau giữa thao tác thông thường và thao tác đặc quyền; có audit tương ứng.
- [ ] Có giám sát sai lệch assurance mà không lưu token/assertion nhạy cảm nguyên vẹn.

## 16. Tài liệu tham khảo và kết luận

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): xác minh ID token, `acr`, `amr`, `auth_time`, `max_age` và yêu cầu xác thực.
- [RFC 8176 — Authentication Method Reference Values](https://www.rfc-editor.org/rfc/rfc8176): các giá trị tham khảo của claim `amr`; cần phân biệt mã từ vựng với mức bảo đảm.
- [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): bảo mật authorization flow, token, client và kiểm tra ranh giới.
- [OASIS — SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf): assertion, conditions, AuthnStatement và AuthnContext.
- [OASIS — SAML 2.0 Technical Overview](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html): định danh liên kết, SP/IdP và thông điệp xác thực.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator, mức bảo đảm xác thực và reauthentication.
- [NIST SP 800-63C — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): quan hệ liên kết, bảo đảm federation và kiểm soát assertion.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực, step-up và các kiểm soát bảo mật liên quan.
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): các biện pháp bảo vệ luồng OAuth/OIDC.

Các tiêu chuẩn, từ vựng claim và chính sách từng IdP có thể thay đổi theo phiên bản. Khi triển khai thực tế, phải đối chiếu **tài liệu của phiên bản đang sử dụng** và hợp đồng IdP/RP đã phê duyệt; các URI ACR trong ví dụ trên chỉ là dữ liệu minh họa.

**Kết luận:** Khi nhận kết quả MFA từ hệ thống liên kết, RP phải **xác minh assertion đúng nguồn và đúng đối tượng**, sau đó **diễn giải claim theo hợp đồng tin cậy**, rồi **đối chiếu mức bảo đảm, tính chống phishing, độ mới và quyền truy cập** của hành động. Một token có chữ ký hợp lệ hoặc một claim mang nhãn “mfa” chưa đủ cho phép thao tác nhạy cảm. Thiết kế ánh xạ theo issuer/policy, kiểm tra kết quả step-up và từ chối an toàn khi thiếu bằng chứng mới làm cho MFA liên kết thực sự đáng tin.
