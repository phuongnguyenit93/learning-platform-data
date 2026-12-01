# Truyền và kiểm tra ngữ cảnh xác thực qua OIDC và SAML

## 1. Vấn đề: SSO thành công không có nghĩa đã đạt MFA yêu cầu

Một ứng dụng quản trị yêu cầu người dùng **xác thực đa yếu tố (MFA) chống phishing** trước khi thay đổi quyền truy cập. Ứng dụng sử dụng một hệ thống định danh tập trung để đăng nhập một lần (*Single Sign-On – SSO*).

Có hai người cùng nhận được thông báo “đăng nhập thành công” từ nhà cung cấp định danh:

- Người A xác thực bằng passkey có xác minh người dùng và ràng buộc với dịch vụ.
- Người B dùng mật khẩu và mã TOTP có thể bị phishing trong thời gian thực.

Nếu ứng dụng chỉ kiểm tra “có token hợp lệ” rồi cho cả hai thực hiện thao tác quản trị, yêu cầu **chống phishing** đã không được thực thi ở phía ứng dụng. Ngược lại, nếu ứng dụng biết **ngữ cảnh xác thực thực tế** và từ chối bằng chứng không đáp ứng chính sách, hệ thống có thể triển khai nhiều phương thức đăng nhập mà vẫn kiểm soát quyền đúng.

**OIDC (OpenID Connect)** và **SAML 2.0** có cơ chế truyền thông tin về *khi nào* và *theo ngữ cảnh nào* người dùng được xác thực. Tuy nhiên, chúng **không tự chứng nhận** mọi token/assertion là MFA mạnh. Bên nhận phải kiểm tra thông tin đó theo một **hợp đồng tin cậy** với bên phát hành.

Bài thuộc chương **Tích hợp hệ thống định danh** của kiến thức bảo mật xác thực đa yếu tố (MFA) tổng quát, không gắn với hệ điều hành, ngôn ngữ lập trình hoặc một nhà cung cấp danh tính cụ thể.

**Mục tiêu học tập:**

1. Phân biệt IdP, RP/SP, chứng cứ xác thực, token, assertion và ngữ cảnh xác thực.
2. Giải thích các trường OIDC `acr`, `amr`, `auth_time`; cách yêu cầu và kiểm tra chúng.
3. Hiểu SAML `AuthnStatement`, `AuthnContextClassRef`, `RequestedAuthnContext`, `AuthnInstant` và `ForceAuthn`.
4. Xây dựng quy tắc ánh xạ ngữ cảnh sang chính sách MFA, **AAL**, chống phishing và thời gian xác thực lại.
5. Phân biệt kiểm tra **tính hợp lệ của token/assertion** với kiểm tra **mức bảo đảm thực tế**.
6. Nhận diện nguy cơ hạ mức xác thực, tin sai claim, dùng lại phiên SSO cũ và lỗi liên kết danh tính.
7. Lập ma trận kiểm thử ngữ cảnh và xử lý lỗi an toàn.

> **Nguyên tắc cốt lõi:** một **ID Token** hay **SAML Assertion** được ký hợp lệ xác nhận rằng bên phát hành đáng tin đã đưa ra một số khẳng định. Ứng dụng phải xác minh đúng các khẳng định cần thiết cho **tài nguyên và thao tác** đang yêu cầu, không chỉ xác nhận chữ ký.

## 2. Ai phát hành, ai tin và ai quyết định quyền?

| Vai trò | OIDC | SAML 2.0 | Trách nhiệm |
| --- | --- | --- | --- |
| **Người dùng (end user)** | End user | Subject | Thực hiện xác thực theo yêu cầu. |
| **Nhà cung cấp định danh** | OpenID Provider (OP) | Identity Provider (IdP) | Xác thực người dùng và phát hành kết quả định danh/ngữ cảnh. |
| **Ứng dụng dựa vào định danh** | Relying Party (RP) / OIDC Client | Service Provider (SP) | Kiểm tra token/assertion và áp chính sách truy cập. |
| **Thành phần phục vụ tài nguyên** | API/resource server (nếu có OAuth) | SP hoặc dịch vụ phía sau | Kiểm tra quyền, token/phiên và yêu cầu bảo đảm. |
| **Authenticator** | TOTP, passkey, khóa FIDO2, thẻ PKI, v.v. | Tương tự | Cung cấp bằng chứng xác thực tại IdP/OP theo cơ chế thực tế. |

Sơ đồ nguyên lý:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant RP as Ứng dụng RP / SP
    participant IdP as OP / IdP
    U->>RP: Yêu cầu thao tác cần xác thực mạnh
    RP->>IdP: Yêu cầu ngữ cảnh / mức xác thực mong muốn
    IdP->>U: Thực hiện hoặc tái sử dụng xác thực theo chính sách
    U-->>IdP: Cung cấp bằng chứng được yêu cầu
    IdP-->>RP: Kết quả đã ký, kèm ngữ cảnh nếu có
    RP->>RP: Kiểm tra chữ ký, phiên, danh tính, thời gian và ngữ cảnh
    alt Đạt đầy đủ chính sách
        RP-->>U: Cấp quyền cho thao tác tương ứng
    else Thiếu hoặc không đạt
        RP-->>U: Từ chối / yêu cầu xác thực bổ sung
    end
```

Có hai kiểm tra không được nhập thành một:

- **Token/assertion validity:** đúng nhà phát hành, chữ ký, đối tượng nhận, thời hạn, ràng buộc yêu cầu và chống replay.
- **Authentication assurance authorization:** ngữ cảnh và mức bảo đảm thực tế có phù hợp **hành động hiện tại** không?

Một token hợp lệ nhưng biểu thị **chỉ đăng nhập bằng mật khẩu** vẫn có thể **không đủ** để thay khóa truy cập quản trị.

## 3. Ngữ cảnh xác thực là gì?

**Ngữ cảnh xác thực (*authentication context*)** diễn tả điều kiện hoặc lớp quy trình mà nhà cung cấp danh tính đã dùng để xác thực người dùng. Nó có thể liên quan phương thức, yếu tố, độ mạnh, thiết bị, thời điểm và profile chính sách đã thỏa.

Đừng nhầm các khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Authentication method** | Cơ chế nào đã được dùng? | Mật khẩu, OTP, WebAuthn, thẻ PKI. |
| **Authentication context/class** | Một **lớp bảo đảm** được IdP/OP công bố theo quy ước. | “Đã qua policy chống phishing của tổ chức”. |
| **Authentication time** | Thời điểm người dùng thực sự được xác thực. | Cách đây 2 phút, không phải lúc token mới được phát hành. |
| **Authenticator assurance** | Thuộc tính kỹ thuật của phương tiện và quy trình xác minh. | Một hay nhiều yếu tố, yêu cầu user verification, bảo vệ khóa. |
| **Session assurance** | Những bằng chứng được công nhận cho một phiên hiện tại. | Phiên mức thấp cần step-up trước hành động nhạy cảm. |
| **Authorization** | Người dùng có quyền làm hành động gì? | Được xem hồ sơ nhưng không được thay vai trò quản trị. |

**AAL** là khái niệm mức bảo đảm xác thực trong NIST SP 800-63B. Nó không đồng nghĩa một tên method như `otp` hay `mfa`. Hơn nữa, một tài nguyên có thể yêu cầu **cả mức AAL lẫn thuộc tính chống phishing, điều kiện thiết bị và tính mới của phiên**.

### 3.1. Hợp đồng giữa IdP và ứng dụng là bắt buộc

Một claim hay URN mang tên “high assurance” chỉ có ý nghĩa khi RP biết:

1. **Ai** phát hành và có được tin cậy cho loại khẳng định đó không?
2. Giá trị có **định nghĩa chính xác** hay không?
3. Nhà cung cấp thực sự kiểm tra những bằng chứng/thiết bị nào để trả về giá trị?
4. Giá trị có đúng với **sự kiện xác thực hiện tại**, không chỉ từng được đăng ký hoặc xác thực trước đó?
5. Phía ứng dụng cần ứng xử thế nào khi giá trị bị thiếu, không hiểu hoặc không đạt?

Ví dụ tổ chức có thể quy ước một giá trị `urn:example:auth:phishing-resistant` chỉ được IdP phát khi chứng minh đăng nhập bằng phương thức mật mã ràng buộc verifier và xác minh người dùng theo chính sách. Chuỗi URN này **chỉ là ví dụ tự định nghĩa**, không phải tiêu chuẩn đảm bảo được mọi IdP hiểu giống nhau.

## 4. OIDC: ba claim `acr`, `amr` và `auth_time`

Trong OIDC, OP có thể đưa thông tin xác thực vào **ID Token**. Ba claim đặc biệt quan trọng:

| Claim | Kiểu | Ý nghĩa | Sai lầm thường gặp |
| --- | --- | --- | --- |
| `acr` | Chuỗi (*string*) | Tên **authentication context class** mà OP tuyên bố đã thỏa. | Tự coi mọi giá trị `acr` là AAL chuẩn hoặc chống phishing. |
| `amr` | Mảng chuỗi (*array of strings*) | Các **authentication methods references** OP công bố đã dùng. | Thấy `"mfa"` rồi tự suy ra loại authenticator, phishing resistance hoặc AAL3. |
| `auth_time` | Số nguyên Unix time (giây) | Thời điểm xác thực người dùng cuối cùng theo ngữ nghĩa OIDC. | Dùng `iat` của token thay cho lúc người dùng xác thực thực sự. |

Ví dụ **payload ID Token minh họa**, không dùng trong production:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-84",
  "aud": "portal-client",
  "exp": 1900000300,
  "iat": 1900000000,
  "auth_time": 1899999940,
  "acr": "urn:example:auth:phishing-resistant",
  "amr": ["hwk", "pin"]
}
```

Giải thích:

- `iss`, `sub`, `aud`, `exp`, `iat` là các claim quan trọng phục vụ kiểm tra ID Token và chủ thể.
- `auth_time` sớm hơn `iat` 60 giây trong ví dụ: token mới được cấp **không đồng nghĩa** người dùng vừa thực hiện xác thực.
- `acr` là **khẳng định của OP theo quy ước**; RP phải hiểu ý nghĩa và tin cậy chính sách phát hành.
- `amr` giúp mô tả phương thức; các giá trị như `hwk`, `pin` có ý nghĩa qua hồ sơ/registry áp dụng, nhưng **không được tự cộng chuỗi để kết luận đạt AAL**.

**Lưu ý:** `acr` và `amr` là claim tùy chọn trong OIDC Core theo ngữ cảnh hỗ trợ; `auth_time` được yêu cầu trong một số tình huống, chẳng hạn khi yêu cầu `max_age`. Khi thiếu claim cần thiết cho chính sách, ứng dụng phải **yêu cầu xác thực bổ sung hoặc từ chối**; không tự điền “MFA thành công”.

### 4.1. `acr` – lớp ngữ cảnh, không phải giấy chứng nhận tự động

Ví dụ một OP công bố:

- `urn:example:auth:password`: chỉ mật khẩu.
- `urn:example:auth:mfa-otp`: mật khẩu + OTP theo policy nội bộ.
- `urn:example:auth:phishing-resistant`: phương thức mật mã chống phishing theo policy nội bộ.

Đây là **các giá trị mô phỏng**. RP không thể suy luận tính bảo đảm từ chuỗi ký tự “phishing-resistant” nếu IdP không có chính sách kiểm tra nguồn và kiểm toán tương ứng.

Hai OP có thể định nghĩa giá trị khác nhau. Nếu dùng nhiều IdP, ứng dụng phải **ánh xạ chính xác theo từng issuer và thỏa thuận federation**, không gộp mọi `acr` trông giống nhau thành một mức.

### 4.2. `amr` – phương thức đã dùng, không phải bảo đảm hoàn chỉnh

OIDC có thể đưa mảng `amr` như `["pwd", "otp"]` hoặc `["hwk", "pin"]` khi OP hỗ trợ. Những giá trị này chỉ là **chỉ dấu phương thức** do OP phát hành.

- `pwd` biểu diễn xác thực bằng mật khẩu, không xác nhận chất lượng mật khẩu hay khả năng chống phishing.
- `otp` cho biết dạng OTP, không khẳng định nó là TOTP, SMS hay có cơ chế ràng buộc website.
- `mfa` nói về tính đa yếu tố theo cách OP biểu diễn, nhưng không tự là bằng chứng **phishing resistance**.
- `hwk` hoặc `pin` không đủ tự chứng minh **khóa được bảo vệ phần cứng đến cấp độ nào**, PIN được áp dụng khi nào và verifier đã nhận tín hiệu xác minh người dùng phù hợp chưa.

Registry và ví dụ trong **RFC 8176** giúp chuẩn hóa tên `amr`, song **hợp đồng ngữ nghĩa và cấu hình OP** vẫn cần được kiểm tra cho từng triển khai.

### 4.3. `auth_time` – tránh nhầm token mới với đăng nhập mới

Một phiên SSO có thể kéo dài vài giờ. OP có thể cấp ID Token mới mà **không yêu cầu người dùng nhập lại yếu tố xác thực**. Khi đó `iat` của token thay đổi, nhưng `auth_time` có thể vẫn biểu thị lần xác thực trước đó.

Nếu thao tác yêu cầu xác thực trong vòng 5 phút:

\[
t_{\mathrm{now}}-\mathrm{auth\_time}\leq 300\ \mathrm{giây}
\]

RP nên đối chiếu `auth_time` với thời gian tin cậy, có chính sách clock skew hợp lý, và không dùng `iat` thay thế. Nếu claim thiếu/không hợp lệ cho thao tác này, phải yêu cầu xác thực lại hoặc từ chối.

Con số 300 giây là **ví dụ chính sách**, không phải thời hạn mặc định do OIDC hoặc NIST áp dụng cho tất cả tài nguyên.

## 5. OIDC: yêu cầu ngữ cảnh như thế nào?

OIDC định nghĩa các tham số để RP **đề nghị** OP thực hiện ngữ cảnh và độ mới thích hợp:

| Cơ chế | RP yêu cầu gì? | Cần kiểm tra sau phản hồi |
| --- | --- | --- |
| `acr_values` | Danh sách giá trị `acr` mong muốn, theo thứ tự ưu tiên. | `acr` thực tế có đạt chính sách không. |
| `claims` | Yêu cầu claim cụ thể (có thể đánh dấu `essential`, giới hạn `values`). | OP có thực sự trả đủ claim và đúng giá trị không. |
| `max_age` | Giới hạn độ cũ của xác thực người dùng tính bằng giây. | `auth_time` có mặt và đủ mới không. |
| `prompt=login` | Đề nghị OP xác thực lại người dùng. | Ngữ cảnh và `auth_time` thực tế, không chỉ việc có màn hình login. |
| `nonce` | Giá trị ràng buộc kết quả OIDC với yêu cầu khi dùng theo flow/nhu cầu bảo mật. | Claim `nonce` khớp với giá trị của giao dịch tương ứng khi được yêu cầu. |
| `state` | Liên kết callback với giao dịch RP để chống CSRF/nhầm luồng. | `state` trả về khớp phiên giao dịch đã khởi tạo. |

Ví dụ minh họa một yêu cầu qua **Authorization Code Flow** với PKCE:

```text
GET https://id.example.test/authorize?
    response_type=code
    &client_id=portal-client
    &redirect_uri=https%3A%2F%2Fportal.example.test%2Fcallback
    &scope=openid
    &state=<gia-tri-ngau-nhien-gan-voi-giao-dich>
    &nonce=<gia-tri-ngau-nhien-gan-voi-giao-dich>
    &code_challenge=<gia-tri-PKCE>
    &code_challenge_method=S256
    &max_age=300
    &acr_values=urn%3Aexample%3Aauth%3Aphishing-resistant
```

Đây chỉ là **biểu diễn dễ đọc**: các ký tự trong URL thật phải được mã hóa đúng; các placeholder không phải giá trị có thể dùng. `state`, `nonce` và PKCE phải được tạo, lưu, liên kết và kiểm tra theo flow được triển khai.

**Quan trọng:** `acr_values` không tự biến một yêu cầu thành bảo đảm rằng OP sẽ trả đúng giá trị. Trong OIDC Core nó là **yêu cầu/giá trị mong muốn**; RP phải kiểm tra `acr` của ID Token trả về theo chính sách. Nếu OP không đáp ứng lớp yêu cầu, **không được cấp quyền cao chỉ vì tham số từng xuất hiện trong request**.

### 5.1. `claims` và yêu cầu `acr` thiết yếu

Một RP hỗ trợ cơ chế `claims` có thể yêu cầu:

```json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": ["urn:example:auth:phishing-resistant"]
    },
    "auth_time": {
      "essential": true
    }
  }
}
```

Vẫn cần kiểm tra OP có hỗ trợ parameter này và có thực thi đúng; **lời đề nghị không thay thế xác minh kết quả**. Không phải mọi OP hỗ trợ giống nhau `acr_values`, `claims`, `max_age` hoặc hồ sơ tùy biến.

### 5.2. Step-up trong OIDC

Khi người dùng chuyển từ xem báo cáo sang sửa quyền quản trị:

1. RP xác định thao tác mới cần **phishing-resistant MFA** và xác thực mới trong khoảng thời gian yêu cầu.
2. RP gửi yêu cầu xác thực mới tới OP với `acr_values`/`claims` và `max_age` hoặc điều kiện tương đương được hỗ trợ.
3. OP xác thực lại hoặc nâng mức theo policy.
4. RP xác minh **ID Token mới** và các claim `acr`, `auth_time`.
5. Chỉ khi đạt chính sách, RP cấp quyền cho thao tác. Nếu không, **từ chối hoặc tiếp tục ở mức quyền thấp**, không tự hạ yêu cầu.

**`prompt=login` không đồng nghĩa “bắt buộc MFA chống phishing”.** Nó yêu cầu giao diện/hoạt động xác thực lại, còn **loại bằng chứng được dùng** cần được thể hiện và kiểm tra qua policy/ngữ cảnh.

## 6. SAML 2.0: ngữ cảnh nằm ở đâu?

Trong SAML 2.0 Web Browser SSO, IdP có thể trả về **SAML Response** chứa một **Assertion**. Bên trong assertion, `AuthnStatement` mô tả một sự kiện xác thực của chủ thể, bao gồm thời điểm và ngữ cảnh:

| Thành phần SAML | Vai trò |
| --- | --- |
| `AuthnStatement` | Tuyên bố rằng chủ thể đã được xác thực và mô tả sự kiện đó. |
| `AuthnInstant` | Thời điểm sự kiện xác thực diễn ra. |
| `AuthnContext` | Mô tả lớp hoặc khai báo ngữ cảnh xác thực. |
| `AuthnContextClassRef` | URI định danh lớp ngữ cảnh được IdP khẳng định. |
| `AuthnContextDeclRef` | Tham chiếu tới một khai báo ngữ cảnh chi tiết theo profile/hợp đồng. |
| `SessionIndex` | Định danh phiên của IdP phục vụ quản lý phiên/logout khi triển khai. |
| `SessionNotOnOrAfter` | Thời điểm giới hạn phiên theo khai báo; không tự là bảo đảm phiên RP đã kết thúc. |

Ví dụ **đoạn con minh họa trong assertion**:

```xml
<saml:AuthnStatement
  AuthnInstant="2026-12-01T02:02:00Z"
  SessionIndex="session-84">
  <saml:AuthnContext>
    <saml:AuthnContextClassRef>
      urn:example:auth:phishing-resistant
    </saml:AuthnContextClassRef>
  </saml:AuthnContext>
</saml:AuthnStatement>
```

Đây **không phải SAML Assertion hoàn chỉnh hoặc đã ký**; chỉ minh họa vị trí của ngữ cảnh. Giá trị URI `urn:example:auth:phishing-resistant` là ví dụ tự định nghĩa, không được coi là chuẩn có bảo đảm mặc định.

Giống `acr` trong OIDC, `AuthnContextClassRef` không được chứng minh mạnh chỉ bởi tên gọi. SP phải có **hợp đồng với IdP** về ý nghĩa URI, cách thực thi MFA và điều kiện nào dẫn đến khẳng định đó.

### 6.1. SAML có tương đương `amr` của OIDC không?

SAML `AuthnContext` có thể truyền **lớp hoặc khai báo ngữ cảnh**. Nhưng nó không có một trường chuẩn phổ quát hoàn toàn tương đương mảng `amr` của OIDC để mọi IdP tự liệt kê các phương thức theo cùng registry.

Một IdP có thể đưa thêm thuộc tính SAML hoặc profile federation đặc thù để mô tả phương thức. SP chỉ được dựa vào những thuộc tính đó khi:

- Giá trị và cấu trúc đã được định nghĩa/thoả thuận.
- Giá trị nằm trong assertion đã được kiểm tra đầy đủ.
- Bên phát hành được tin cậy để đưa ra khẳng định.
- Quy trình IdP thực sự áp đặt điều kiện tương ứng.

Không tự dựng bảng “SAML AuthnContext = OIDC amr” theo tên chuỗi.

### 6.2. Ví dụ lớp được tiêu chuẩn hóa không có nghĩa đã đạt MFA

SAML định nghĩa nhiều lớp ngữ cảnh như `PasswordProtectedTransport`. Một lớp cho biết **cơ chế hoặc điều kiện xác thực trong phạm vi định nghĩa**, không mặc nhiên khẳng định có hai yếu tố hay chống phishing. Nếu SP yêu cầu MFA mà chỉ nhìn thấy `PasswordProtectedTransport`, SP phải đối chiếu với chính sách rõ ràng; không tự cộng “mật khẩu + TLS = MFA”.

Trong một số liên kết học thuật/federation, profile như **REFEDS MFA Profile** định nghĩa giá trị `https://refeds.org/profile/mfa`. Ý nghĩa và điều kiện dùng thuộc về **profile áp dụng**, không đồng nghĩa mọi lần có giá trị đó đều chống phishing hoặc đạt một AAL nhất định.

## 7. SAML: SP yêu cầu mức/ngữ cảnh như thế nào?

Trong SAML, SP có thể gửi `AuthnRequest` với `RequestedAuthnContext` để đề nghị lớp ngữ cảnh mong muốn. Một ví dụ khái niệm:

```xml
<samlp:AuthnRequest
  ID="_req84"
  Version="2.0"
  IssueInstant="2026-12-01T02:01:58Z"
  ForceAuthn="true">
  <samlp:RequestedAuthnContext Comparison="exact">
    <saml:AuthnContextClassRef>
      urn:example:auth:phishing-resistant
    </saml:AuthnContextClassRef>
  </samlp:RequestedAuthnContext>
</samlp:AuthnRequest>
```

Đoạn XML này **không phải yêu cầu SAML hoàn chỉnh**: thiếu các thông tin cần thiết như issuer, destination, binding/signature theo profile triển khai. Nó chỉ thể hiện **cách diễn đạt mong muốn**:

- `RequestedAuthnContext`: lớp ngữ cảnh SP yêu cầu.
- `Comparison="exact"`: đề nghị lớp theo cách so sánh chính xác.
- `ForceAuthn="true"`: yêu cầu IdP xác thực người dùng trực tiếp, thay vì chỉ dựa vào một ngữ cảnh phiên xác thực trước đó, theo ngữ nghĩa SAML.

### 7.1. `Comparison` không tạo thứ bậc bảo đảm toàn cầu

SAML hỗ trợ các kiểu so sánh như `exact`, `minimum`, `maximum`, `better` trong `RequestedAuthnContext`. Nhưng **“mạnh hơn” không phải thứ tự được xác định toàn cầu** cho mọi lớp và mọi IdP. Nếu dùng so sánh khác `exact`, hai bên phải thống nhất cách đánh giá và quan hệ giữa các lớp.

Với thao tác buộc dùng phương thức chống phishing cụ thể, **so khớp chính sách một cách tường minh** thường dễ kiểm toán hơn so với giả định rằng mọi URI dài hơn hoặc chứa từ “strong” đều cao hơn.

### 7.2. `ForceAuthn` không tự yêu cầu loại yếu tố nào

`ForceAuthn="true"` nhằm tác động việc xác thực lại; nó **không tự định nghĩa** yêu cầu phải dùng FIDO2, TOTP hay đạt AAL3. Nếu IdP xác thực lại chỉ bằng mật khẩu, SP vẫn phải từ chối thao tác vốn yêu cầu MFA chống phishing.

Tương tự, thuộc tính `IsPassive` liên quan khả năng xác thực **không tương tác với người dùng**; không dùng nó để thay thế kiểm tra bảo đảm. Một yêu cầu vừa cần tương tác nâng mức vừa ép chế độ thụ động có thể không thực hiện được trong một số tình huống.

### 7.3. SP luôn kiểm tra **ngữ cảnh được trả**, không chỉ request

Quy trình đúng:

1. SP phát `AuthnRequest` có `ID` duy nhất, destination, issuer và ngữ cảnh được yêu cầu.
2. IdP xác thực theo chính sách và phát SAML Response/Assertion.
3. SP xác minh chữ ký, cấu trúc, đối tượng nhận, ràng buộc request và thời hạn.
4. SP lấy **`AuthnContextClassRef`/`AuthnInstant` từ assertion đã xác minh**.
5. SP so ngữ cảnh thực tế với chính sách thao tác.
6. Nếu không đạt, SP từ chối hoặc yêu cầu luồng xác thực phù hợp; không cấp quyền cao.

Không được chỉ đọc `RequestedAuthnContext` từ **request của chính SP** rồi ghi nhận người dùng đã đạt lớp đó.

## 8. Đối chiếu OIDC với SAML theo cùng một yêu cầu

| Mục đích | OIDC | SAML 2.0 | Cần kiểm tra |
| --- | --- | --- | --- |
| **Xin ngữ cảnh** | `acr_values` hoặc claim `acr` trong `claims`. | `RequestedAuthnContext` trong `AuthnRequest`. | IdP/OP thực sự hỗ trợ và tuân theo profile. |
| **Ngữ cảnh đạt được** | Claim `acr` trong ID Token. | `AuthnContextClassRef` hoặc cơ chế tương đương đã thống nhất trong `AuthnStatement`. | Giá trị trả có được IdP/OP tin cậy khẳng định và thỏa policy không. |
| **Phương thức đã dùng** | Claim `amr` khi có, có thể dựa vào RFC 8176. | Thông tin trong `AuthnContext`/profile/thuộc tính bổ sung, nếu triển khai. | Không suy luận thuộc tính MFA hoặc chống phishing chỉ từ nhãn chung. |
| **Thời điểm xác thực** | `auth_time`. | `AuthnInstant`. | Còn đủ mới đối với thao tác không. |
| **Đề nghị xác thực lại** | `max_age`, `prompt=login`. | `ForceAuthn` và chính sách liên quan. | Có xác thực thực tế mới và đúng phương thức không. |
| **Ràng buộc request-response** | `state`, `nonce` khi yêu cầu và Authorization Code Flow/PKCE. | `InResponseTo`, request ID, recipient/destination và binding profile. | Không bị nhầm luồng/CSRF/replay. |
| **Kiểm tra bên phát hành** | `iss`, chữ ký ID Token, khóa tin cậy OP. | Issuer, chữ ký SAML và metadata/key tin cậy IdP. | Không tin issuer tùy ý từ request. |
| **Kiểm tra bên nhận** | `aud`, `azp` khi áp dụng, client ID. | `AudienceRestriction`, `Recipient`, `Destination` và SP entity ID. | Khẳng định/token có dành cho RP/SP này không. |
| **Tuổi phiên** | `auth_time`, policy phiên tại RP. | `AuthnInstant`, `SessionIndex`/`SessionNotOnOrAfter` và policy SP. | Token mới không nhất thiết là xác thực mới; phiên SP có vòng đời riêng. |

**Kết luận từ bảng:** hai giao thức có cách thể hiện khác nhau nhưng cùng yêu cầu **tin đúng issuer, kiểm tra kết quả thực tế và không tự hạ mức bảo đảm**. Dữ liệu ngữ cảnh chỉ đáng tin sau khi toàn bộ token/assertion đi qua quy trình xác minh an toàn.

## 9. Xác minh ID Token OIDC trước khi đọc ngữ cảnh

Một RP dùng OIDC cần kiểm tra nhiều thuộc tính trước khi dựa vào `acr`, `amr` hoặc `auth_time`.

### 9.1. Tính toàn vẹn và ràng buộc chủ thể

- Xác minh **chữ ký** bằng thuật toán được chấp nhận và khóa được lấy từ cấu hình/metadata tin cậy của **issuer chính xác**; không tin URL khóa hoặc thuật toán do token tự quảng cáo mà không kiểm soát.
- Kiểm tra `iss` đúng OP đã cấu hình; không chấp nhận một token của OP khác chỉ vì chữ ký hợp lệ.
- Kiểm tra `aud` bao gồm **client ID của RP**; xử lý `azp` và các yêu cầu liên quan khi áp dụng.
- Kiểm tra `exp`, `iat` và các thời điểm khác theo profile/clock skew hợp lý.
- Kiểm tra `nonce` nếu flow/yêu cầu dùng nó, đồng thời đối chiếu `state` trên callback với giao dịch đã tạo.
- Dùng Authorization Code Flow với **PKCE**, xác minh `redirect_uri` và các ràng buộc chống nhầm luồng; không cấp phiên chỉ từ dữ liệu front-channel chưa được xác minh.
- Liên kết định danh người dùng bằng **cặp (`iss`, `sub`)** hoặc mô hình ánh xạ được phê duyệt; không coi email hiển thị là định danh bất biến toàn cục.

Sau khi kiểm tra token hợp lệ, **mới** đọc và ánh xạ ngữ cảnh xác thực. Đọc `acr` từ một JWT chưa được xác minh chữ ký hoặc issuer có thể cho phép đối tượng tự đặt giá trị “MFA cao”.

### 9.2. Một ID Token không phải access token

- **ID Token** của OIDC cung cấp khẳng định danh tính cho RP.
- **Access token** dùng để truy cập tài nguyên/API theo cơ chế OAuth và quy tắc riêng.
- **Refresh token** giúp xin token mới khi được cho phép.

API không nên mặc định dùng **ID Token như access token**. Resource server phải kiểm tra access token theo issuer, audience, scope, chính sách và profile áp dụng. Nếu API đòi bằng chứng MFA mạnh, cần **mô hình truyền ngữ cảnh và thực thi policy được thiết kế cho API đó**; không suy ra từ việc người dùng từng đăng nhập ở UI.

### 9.3. Nếu IdP không trả `acr` hoặc `auth_time`?

Không tự điền giá trị mặc định “đã MFA”. Ví dụ một ứng dụng quản trị cần:

- `acr` thuộc tập đã được định nghĩa là **chống phishing** và đáng tin cho issuer này.
- `auth_time` tồn tại, không quá cũ so với yêu cầu.
- Bằng chứng đã được xác minh ở một ID Token dành cho RP hiện tại.

Nếu OP chỉ trả `amr=["mfa"]` mà không có `acr` hoặc bằng chứng được quy ước cụ thể, RP có thể **không đủ dữ liệu** để xác nhận phishing resistance. Đường xử lý là **yêu cầu tăng mức**, chọn OP hỗ trợ hoặc từ chối thao tác; không lén hạ yêu cầu.

## 10. Xác minh SAML Assertion trước khi tin `AuthnContext`

Với SAML, các bước kiểm tra phụ thuộc binding/profile, nhưng một SP cần đặc biệt chú ý:

1. **Chữ ký và cấu trúc:** kiểm tra chữ ký XML theo khóa IdP tin cậy, thuật toán được cho phép, đảm bảo **đúng assertion/response đang được xử lý** là đối tượng thực sự đã được ký; chống XML signature wrapping.
2. **Issuer và metadata:** chỉ tin IdP được cấu hình cho kết nối này; quản lý khóa ký/rotation an toàn.
3. **Audience:** `AudienceRestriction` phải phù hợp SP entity ID được phép.
4. **Đích và người nhận:** `Destination`, `Recipient` và ACS endpoint phải khớp binding/URL được cấu hình.
5. **Đối chiếu yêu cầu:** kiểm tra `InResponseTo` với `AuthnRequest` đang chờ khi flow cần, cùng điều kiện `SubjectConfirmationData`.
6. **Thời gian:** `NotBefore`, `NotOnOrAfter`, `AuthnInstant` và điều kiện phiên theo chính sách, với clock skew được quản lý.
7. **Chống replay:** không chấp nhận lại assertion/request ID đã dùng; lưu trạng thái đủ thời gian theo quy tắc giao thức.
8. **Chủ thể và quyền:** kiểm tra `NameID`/định danh theo profile đã thống nhất, ánh xạ tài khoản an toàn rồi phân quyền riêng.
9. **Ngữ cảnh:** chỉ lấy `AuthnContext` thuộc **assertion đã xác minh**, so với yêu cầu tài nguyên và độ mới.

### 10.1. XML signature wrapping và sai vùng dữ liệu tin cậy

Một lỗi nghiêm trọng là thư viện xác minh chữ ký của **một phần XML hợp lệ**, nhưng logic ứng dụng lại đọc subject/ngữ cảnh từ **một phần XML khác không được ký**.

Do đó:

- Dùng thư viện SAML được duy trì, kiểm tra cấu hình xác minh signature, schema và reference URI.
- Không tự viết parser lấy `AuthnContextClassRef` qua một XPath tùy ý trên toàn document trước khi xác minh.
- Đảm bảo phần dữ liệu dùng để cấp phiên/chính sách chính là phần đã được xác thực và ràng buộc.
- Không chấp nhận “assertion hợp lệ” nhưng mục tiêu audience/recipient không khớp SP.

### 10.2. Assertion hợp lệ nhưng quyền truy cập không hợp lệ

Ví dụ một assertion được ký bởi IdP đúng và có `AuthnContextClassRef` biểu thị MFA, nhưng:

- SP này không phải audience đích;
- Assertion đã hết thời hạn;
- `InResponseTo` không khớp lần login;
- Chủ thể được ánh xạ nhầm sang tài khoản quản trị;
- Ngữ cảnh chỉ là MFA OTP trong khi thao tác cần chống phishing.

**Bất kỳ điều kiện không đạt nào cũng có thể buộc SP từ chối.** Chữ ký đúng là **điều kiện cần**, không phải điều kiện đủ.

## 11. Ánh xạ ngữ cảnh OIDC/SAML sang chính sách nội bộ

Một ứng dụng có thể nhận đăng nhập qua nhiều IdP, trong đó có cả OIDC lẫn SAML. Cách an toàn là **chuẩn hóa ngữ cảnh đã xác minh** thành một số thuộc tính nội bộ có ý nghĩa rõ, thay vì để mỗi màn hình quản trị so sánh tùy tiện những chuỗi claim.

Ví dụ một mô hình nội bộ:

| Thuộc tính nội bộ | Nguồn có thể sử dụng | Định nghĩa phải rõ |
| --- | --- | --- |
| `issuer_id` | OIDC `iss`; SAML issuer đã tin cậy. | Nhà cung cấp nào phát hành khẳng định. |
| `subject_id` | OIDC `sub` cùng `iss`; SAML NameID/thuộc tính đã ánh xạ. | Danh tính ổn định và duy nhất trong phạm vi đã thiết kế. |
| `assurance_class` | OIDC `acr` hoặc SAML `AuthnContextClassRef`. | Lớp chính sách đã được xác minh của issuer này. |
| `method_evidence` | OIDC `amr` hoặc dữ liệu SAML được quy ước. | Chỉ cung cấp thông tin mà issuer thực sự có thể khẳng định. |
| `authn_instant` | OIDC `auth_time`; SAML `AuthnInstant`. | Thời điểm sự kiện xác thực được chấp nhận. |
| `phishing_resistant` | Kết quả ánh xạ từ **profile ngữ cảnh được tin**, không từ chuỗi bất kỳ. | Có hay không thuộc tính chống phishing theo chính sách đã kiểm chứng. |
| `device_assurance` | Claim/attribute đã ký thuộc profile cụ thể, nếu có. | Loại thiết bị, quản lý endpoint, bảo vệ khóa, khi chính sách yêu cầu. |

Ví dụ **ma trận ánh xạ do tổ chức định nghĩa**, chỉ minh họa:

| Nguồn đáng tin | Giá trị ngữ cảnh đã thỏa thuận | Cách hiểu sau khi kiểm chứng | Được dùng cho |
| --- | --- | --- | --- |
| IdP-A (OIDC) | `urn:example:a:mfa-otp` | MFA theo policy A; **không khẳng định chống phishing**. | Đọc thông tin nội bộ đủ điều kiện. |
| IdP-A (OIDC) | `urn:example:a:prf-uv` | MFA mật mã chống phishing, đã xác minh người dùng theo policy A. | Thao tác quản trị khi còn đủ mới. |
| IdP-B (SAML) | `urn:example:b:prf-managed` | Chống phishing và thiết bị quản lý theo profile B đã kiểm toán. | Thao tác quản trị theo policy tương ứng. |
| IdP-B (SAML) | `urn:oasis:names:tc:SAML:2.0:ac:classes:PasswordProtectedTransport` | Một lớp ngữ cảnh SAML cụ thể; **không tự đánh dấu MFA**. | Chỉ các thao tác được policy chấp nhận. |
| IdP lạ hoặc claim không được ánh xạ | `anything` | Không có đủ bằng chứng về assurance. | **Không cấp quyền cao**. |

Các URI `urn:example:a:*` và `urn:example:b:*` là **giá trị tự tạo để minh họa**, không phải profile sẵn có của một nhà cung cấp. Ma trận production phải có phiên bản cấu hình, chủ sở hữu, tài liệu quy tắc OP/IdP và bằng chứng vận hành.

### 11.1. Không suy từ `amr` thành `acr` bằng một phép cộng cơ học

Ví dụ `["pwd","otp"]` có thể cho biết xác thực đa yếu tố theo diễn giải của issuer. Nhưng nó không tự cho biết OTP đi qua SMS hay authenticator độc lập, có thể bị relay hay không, và bên phát hành kiểm tra thiết bị thế nào.

Vì vậy không thiết kế:

```text
nếu amr chứa "mfa" → phishing_resistant = true
nếu AuthnContext URI chứa "strong" → AAL3
nếu iat vừa được tạo → người dùng vừa xác thực lại
```

Đây là **những suy luận sai**. Thuộc tính mạnh phải đến từ **ngữ nghĩa profile có kiểm chứng**, không từ substring hoặc từ token có thời gian phát hành mới.

### 11.2. Mỗi issuer có một miền tin cậy riêng

Cùng một giá trị `acr` có thể được dùng với ngữ nghĩa khác giữa hai hệ thống. Không được để token của issuer B đi qua quy tắc “issuer A phát `mfa-high`” chỉ vì claim giống nhau.

Mỗi kết nối federation cần biết rõ:

- Issuer/entity ID và khóa tin cậy.
- Loại claim/attribute được phép dùng để quyết định assurance.
- Nghĩa chính xác của từng giá trị và chính sách IdP cam kết thực thi.
- Cơ chế phát hiện thiếu claim, thay đổi cấu hình, thu hồi phiên hoặc drift của policy.
- Nhóm ứng dụng/tài nguyên nào có thể chấp nhận khẳng định từ issuer đó.

## 12. Ví dụ thực tế: ứng dụng quản trị có hai mức truy cập

Giả sử ứng dụng `portal.example.test` có:

1. **Trang báo cáo:** cho phép đăng nhập MFA theo chính sách nội bộ.
2. **Trang đổi quyền quản trị:** bắt buộc **MFA chống phishing** và xác thực trong vòng **5 phút**.

Một người đăng nhập qua OIDC bằng mật khẩu + TOTP rồi mở trang báo cáo. OP trả `acr=urn:example:a:mfa-otp`, `auth_time` cách đây 20 phút.

**Đối với trang báo cáo:** nếu lớp ngữ cảnh này được phép và mọi kiểm tra token/phiên khác đều đạt, RP có thể cấp quyền xem.

**Đối với trang đổi quyền:** RP phải từ chối hoặc thực hiện **step-up**. Nó gửi yêu cầu OIDC mới để xin lớp `urn:example:a:prf-uv` và xác thực đủ mới. Chỉ khi token trả về thực sự có `acr` tương ứng và `auth_time` không quá 5 phút mới được tiếp tục.

Nếu một khách hàng khác dùng SAML, SP có thể gửi `AuthnRequest` với `RequestedAuthnContext` yêu cầu profile tương đương và `ForceAuthn` khi cần xác thực lại. Sau đó SP **phải kiểm tra** `AuthnContextClassRef` và `AuthnInstant` trong assertion đã xác minh.

### 12.1. Quy tắc quyết định chung

```text
TÀI NGUYÊN: /admin/change-roles
POLICY:
  required_phishing_resistant = true
  max_auth_age_seconds = 300
  allowed_issuers = [IdP-A, IdP-B]
  require_active_account = true

KHI NHẬN KẾT QUẢ OIDC/SAML:
  xác minh chữ ký, issuer, audience, request-binding, thời gian, replay
  ánh xạ subject sang đúng tài khoản và kiểm tra quyền
  lấy ngữ cảnh và authn_instant từ kết quả đã xác minh

  nếu thiếu giá trị bắt buộc hoặc issuer không có mapping tin cậy:
      không cho vào /admin/change-roles

  nếu ngữ cảnh không chứng minh phishing resistance theo mapping:
      yêu cầu step-up hoặc từ chối

  nếu authn_instant quá cũ theo chính sách:
      yêu cầu xác thực lại hoặc từ chối

  nếu tất cả điều kiện đạt:
      cấp quyền thao tác và ghi lại bằng chứng/nguồn quyết định an toàn
```

Không ghi nguyên ID Token, SAML Assertion hoặc session cookie vào log; chỉ lưu tham chiếu giao dịch, issuer, lớp ngữ cảnh đã quyết định, thời gian và kết quả với quyền truy cập thích hợp.

### 12.2. Nếu IdP nói “không hỗ trợ ngữ cảnh yêu cầu” thì sao?

Ứng dụng không nên tự đổi yêu cầu thành “bất kỳ MFA nào cũng được”. Có thể:

- Chặn thao tác và giải thích cần phương thức phù hợp.
- Hướng dẫn người dùng chọn IdP/credential được tổ chức phê duyệt.
- Cho truy cập chức năng ít nhạy cảm hơn nếu phiên hiện tại đủ mức.
- Chuyển tới bộ phận hỗ trợ để xử lý enrollment hoặc chính sách, không tự thêm đường bỏ MFA.

**Không khẳng định thành công** dựa vào việc hệ thống từng gửi `acr_values` hoặc `RequestedAuthnContext`: chính **giá trị phản hồi đã xác minh** mới quyết định.

## 13. Các tình huống hạ mức bảo đảm và nhầm ngữ cảnh

| Tình huống | Sai lầm | Hậu quả | Kiểm soát |
| --- | --- | --- | --- |
| **Yêu cầu mạnh, chấp nhận yếu** | RP gửi `acr_values` rồi không đọc `acr` trả về. | Cho vào chức năng đặc quyền bằng phương thức yếu. | Kiểm tra ngữ cảnh thực tế trước khi cấp quyền. |
| **Tin `amr="mfa"` quá mức** | Suy rằng MFA bất kỳ đều chống phishing. | OTP có thể relay vẫn mở tác vụ chống phishing bắt buộc. | Chỉ chấp nhận profile có ngữ nghĩa được thỏa thuận. |
| **Nhầm `iat` với `auth_time`** | Token mới được xem là xác thực mới. | SSO cũ vượt yêu cầu xác thực lại. | Kiểm tra sự kiện xác thực thực tế và freshness. |
| **SAML `ForceAuthn` nhưng không check response** | Cho rằng có cờ ForceAuthn là chắc đã đạt MFA. | IdP có thể xác thực lại bằng phương thức không phù hợp. | So `AuthnContextClassRef` và `AuthnInstant`. |
| **Ngữ cảnh bị thiếu** | Giá trị rỗng được mặc định thành `high`. | Tăng quyền ngoài chính sách. | Thiếu/ngữ nghĩa chưa biết → không cấp quyền cao. |
| **Trust nhiều issuer sai** | Tin `acr` giống nhau giữa IdP khác chính sách. | Đường federation yếu được coi mạnh. | Mapping theo từng issuer và hợp đồng kỹ thuật. |
| **Token/assertion dành cho RP khác** | Không kiểm tra audience/recipient. | Token substitution / confused deputy. | Kiểm tra đối tượng nhận và request binding. |
| **SAML XML signature wrapping** | Kiểm tra chữ ký một node, đọc ngữ cảnh ở node khác. | Claim chưa ký có thể quyết định quyền. | Parser và thư viện SAML an toàn; dùng đúng node đã ký. |
| **Phiên SP còn sống sau thay đổi IdP** | Cho rằng logout/thu hồi ở IdP tự hủy mọi cookie RP. | Phiên cũ còn truy cập. | Chính sách session/reauthentication, logout đồng bộ khi hỗ trợ. |
| **Email dùng làm identity key duy nhất** | Gộp tài khoản khi email trùng/thay đổi giữa issuer. | Nhầm danh tính và quyền. | Ánh xạ `iss+sub` hoặc định danh được quản trị chặt. |
| **Phương thức dự phòng yếu** | OP cho đổi sang SMS nhưng vẫn trả cùng lớp ngữ cảnh mạnh. | Downgrade kín đáo. | IdP phải phát đúng ngữ cảnh thực tế; RP test từng nhánh. |

### 13.1. IdP được tin cậy nhưng vẫn có thể phát sai ngữ cảnh

Chữ ký hợp lệ chỉ chứng minh **đúng IdP đã phát hành**. Nếu cấu hình IdP sai—ví dụ bất kỳ lần đăng nhập TOTP nào cũng gắn `acr=phishing-resistant`—RP có thể bị lừa theo **lỗi vận hành ở phía liên kết**.

Để giảm rủi ro, cần:

- Tài liệu profile rõ ràng và người chịu trách nhiệm.
- Kiểm thử từ đầu đến cuối với từng phương thức thực tế.
- Giám sát thay đổi policy IdP.
- Cơ chế báo lỗi liên kết và phương án từ chối khi claim không đáng tin.
- Đánh giá sự cố liên quan những phiên/token đã cấp với ngữ cảnh sai.

Một RP không tự quan sát toàn bộ thao tác của authenticator bên IdP; nó **phụ thuộc vào khẳng định có bảo đảm và kiểm toán của IdP** trong quan hệ federation.

## 14. Đồng hồ, tuổi phiên, logout và thu hồi

Ngữ cảnh xác thực thường gắn với **thời điểm**. Cần phân biệt:

- **Lúc xác thực người dùng:** OIDC `auth_time` hoặc SAML `AuthnInstant`.
- **Lúc token/assertion được phát hành:** OIDC `iat`, SAML `IssueInstant`.
- **Lúc token/assertion hết hạn:** `exp` hoặc `NotOnOrAfter` phù hợp.
- **Lúc phiên RP/SP kết thúc:** do ứng dụng quản lý, không mặc định trùng thời điểm token hết hạn.
- **Lúc phương tiện hoặc phiên bị thu hồi:** sự kiện bảo mật riêng, có thể sau lần xác thực hợp lệ.

### 14.1. Vì sao xác thực mạnh trước đây không đủ mãi?

Một người đăng nhập bằng passkey chống phishing lúc 08:00, làm việc đến 16:00 và mở trang đổi quyền quản trị. Ứng dụng yêu cầu xác thực lại trong vòng 5 phút. Nếu OP mới cấp ID Token lúc 15:59 nhưng `auth_time` vẫn là 08:00, yêu cầu **chưa đạt freshness**, dù `acr` vẫn biểu thị phương thức từng dùng.

Ứng dụng cần yêu cầu **sự kiện xác thực mới** với ngữ cảnh phù hợp, kiểm tra `auth_time` hoặc `AuthnInstant` sau phản hồi, và không tự tăng quyền chỉ vì token được refresh.

### 14.2. Logout không thay thế thu hồi credential

Thu hồi passkey, khóa FIDO2 hoặc thẻ thông minh ở IdP thường ngăn **lần đăng nhập mới bằng credential đó**. Nó không tự đảm bảo **mọi RP đã hủy phiên cũ**. Ngược lại, logout một phiên RP không nhất thiết làm các phiên SSO/ứng dụng khác chấm dứt.

Cần có chính sách phân biệt:

- **Revoke authenticator:** không nhận credential cho xác thực mới.
- **Revoke IdP session:** vô hiệu khả năng tiếp tục SSO của phiên đó.
- **Revoke RP/SP session:** từ chối cookie hoặc phiên ứng dụng đã cấp.
- **Revoke token/grant:** ngăn tiếp tục sử dụng hoặc lấy token mới trong phạm vi kiến trúc hỗ trợ.
- **Reauthentication:** yêu cầu bằng chứng mới khi cần nâng mức hoặc làm mới assurance.

Các cơ chế logout/thu hồi thay đổi theo sản phẩm và giao thức; không nên suy luận rằng việc có `SessionIndex` hay access token ngắn hạn tự giải quyết mọi đường truy cập.

## 15. Lỗi tích hợp thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| OIDC token hợp lệ nhưng admin bị từ chối | `acr` thiếu/sai profile, `auth_time` quá cũ, issuer không được phép. | Đối chiếu chính sách RP, mapping và cách OP phát claim; không tắt validation. |
| `acr_values` đã gửi nhưng `acr` khác | OP không hỗ trợ hoặc không thực thi lớp yêu cầu. | Kiểm tra cấu hình OP, `claims`/policy, từ chối quyền cao nếu không đạt. |
| `amr` chỉ có `mfa` | Không đủ thông tin xác nhận chống phishing. | Yêu cầu profile assurance đáng tin; không phỏng đoán từ tên phương thức. |
| OIDC step-up vẫn dùng phiên cũ | Chỉ cấp token mới, không xác thực lại. | Yêu cầu `max_age`/reauthentication và kiểm tra `auth_time`. |
| SAML `ForceAuthn` nhưng RP vẫn từ chối | Assertion có `AuthnContext` không đáp ứng hoặc `AuthnInstant` không đủ mới. | Kiểm tra IdP áp chính sách thực tế, xử lý mismatch rõ. |
| SAML `AuthnContextClassRef` thiếu | IdP/profile không phát ngữ cảnh cần thiết. | Cấu hình federation đúng profile; không gán giá trị ngầm. |
| Assertion hợp lệ ở môi trường A nhưng không ở B | Sai audience, recipient, ACS URL, metadata hoặc thời gian. | Sửa cấu hình tin cậy/destination; không bỏ các kiểm tra. |
| Token của IdP khác được chấp nhận nhầm | Mapping theo email hoặc không kiểm tra issuer. | Ràng buộc danh tính/assurance theo issuer + subject. |
| Bị logout IdP nhưng SP vẫn truy cập được | Phiên SP riêng chưa bị thu hồi. | Xác định cơ chế logout/session revocation ở ứng dụng. |
| Một RP cấp quyền cao dù IdP chỉ dùng mật khẩu | RP không kiểm tra ngữ cảnh hoặc OP phát giá trị sai. | Rà soát cả cấu hình phát hành IdP và quyết định RP. |

**Không chữa lỗi bằng cách tắt kiểm tra chữ ký, audience, `auth_time` hoặc `AuthnContext`**. Điều đó có thể biến lỗi tích hợp thành đường vượt bảo mật. Nếu IdP/OP hiện không cung cấp thuộc tính cần thiết, hành động đúng là **không cho truy cập mức yêu cầu đó** và triển khai profile tương thích.

## 16. Ma trận kiểm thử OIDC và SAML

Kiểm thử bằng **tài khoản và IdP giả lập hoặc môi trường được phép**. Với mỗi yêu cầu, ghi rõ **ngữ cảnh RP/SP mong muốn**, **ngữ cảnh IdP/OP thực tế trả về** và **quyết định cấp quyền**. Không dùng token của người thật hoặc tắt kiểm tra chữ ký để “cho bài test qua”.

| Kịch bản | Dữ liệu/thao tác thử | Kết quả bắt buộc |
| --- | --- | --- |
| **OIDC đúng lớp và đủ mới** | ID Token được xác minh, `acr` thuộc policy cho phép, `auth_time` đủ mới. | Cấp quyền tương ứng nếu các điều kiện khác đều đạt. |
| **OIDC thiếu `acr`** | OP không trả claim ngữ cảnh. | Không cấp thao tác buộc có lớp xác thực xác định. |
| **OIDC `acr` không đạt** | Đã gửi `acr_values` mạnh nhưng token chỉ báo ngữ cảnh mật khẩu/OTP. | Từ chối hoặc step-up, không mặc định OP đã làm theo request. |
| **OIDC chỉ có `amr=["mfa"]`** | Không có profile chống phishing được xác minh. | Không tự công nhận thuộc tính chống phishing. |
| **OIDC token mới, xác thực cũ** | `iat` mới, `auth_time` vượt ngưỡng. | Từ chối thao tác cần xác thực mới; yêu cầu reauthentication. |
| **OIDC issuer giả** | Token của OP không được cấu hình hoặc không khớp `iss`. | Từ chối bất kể claim `acr` đẹp thế nào. |
| **OIDC sai audience** | ID Token phát cho client khác. | Từ chối token. |
| **OIDC sai state/nonce** | Callback không khớp giao dịch hoặc nonce không khớp khi áp dụng. | Từ chối và ghi nhận sự kiện bảo mật. |
| **OIDC sai chữ ký/thuật toán** | Token bị sửa hoặc thuật toán không nằm trong allowlist. | Từ chối; không chấp nhận “alg none” tùy tiện. |
| **OIDC đổi IdP** | Hai issuer trả cùng chuỗi `acr` nhưng profile khác nhau. | Dùng mapping theo từng issuer; không chia sẻ bảo đảm mặc định. |
| **SAML đúng ngữ cảnh** | Assertion từ IdP tin cậy, đúng audience và `AuthnContextClassRef`. | Cấp quyền khi ngữ cảnh/thời gian/quyền đều đạt. |
| **SAML request mạnh, assertion yếu** | `RequestedAuthnContext` mạnh nhưng `AuthnContext` trả về không phù hợp. | Không cấp quyền cao. |
| **SAML ForceAuthn không nâng phương thức** | Đã yêu cầu xác thực lại nhưng nhận ngữ cảnh không đủ mạnh. | Từ chối/step-up; không coi ForceAuthn là bằng chứng MFA. |
| **SAML sai `InResponseTo`** | Assertion không khớp yêu cầu đang chờ. | Từ chối theo profile đã chọn và chống replay. |
| **SAML audience/recipient sai** | Assertion dành cho SP khác hoặc endpoint khác. | Từ chối. |
| **SAML hết hạn/phát lại** | `NotOnOrAfter` đã qua hoặc cùng assertion ID được sử dụng lại. | Từ chối; không dùng lại assertion. |
| **SAML XML signature wrapping** | Một đoạn hợp lệ được ký nhưng ứng dụng đọc ngữ cảnh từ đoạn khác. | Chỉ nhận nội dung của assertion được xác minh đúng; từ chối cấu trúc bất thường. |
| **Phiên SSO cũ** | IdP tạo token mới không có sự kiện xác thực mới. | Không dùng thời gian phát hành token để vượt yêu cầu freshness. |
| **MFA fallback yếu** | Người dùng chọn SMS/TOTP ở cổng vốn cần phishing-resistant MFA. | Phiên không được đánh dấu đạt lớp mạnh nếu bằng chứng không thỏa. |
| **Lỗi IdP/thiếu mapping** | OP/IdP không gửi claim hoặc đưa giá trị không hiểu. | Không fail-open; chỉ cho quyền thấp nếu chính sách đó thực sự được đáp ứng. |

### 16.1. Kiểm thử cả bên phát hành và bên nhận

**Bên IdP/OP:** với từng phương thức đăng nhập thực tế, xác nhận **đúng ngữ cảnh** được đưa vào token/assertion và đúng thời điểm. Kiểm tra tình huống sử dụng phiên cũ, fallback, recovery và tài khoản có nhiều authenticator.

**Bên RP/SP:** xác nhận chỉ những giá trị **đã được kiểm chứng và ánh xạ rõ** mới cấp quyền. Kiểm thử thiếu claim, sai issuer, sai audience, sai thời gian và assertion/token bị sửa.

**Trong luồng end-to-end:** đảm bảo khi người dùng muốn mở tài nguyên mạnh, RP/SP thực sự **yêu cầu và kiểm tra** phương thức phù hợp; không chỉ thử đăng nhập bình thường.

## 17. Ba tình huống ra quyết định và bài tập

### Tình huống A – Có `amr` nhưng không có `acr` đáng tin

Một ứng dụng nhận ID Token có:

```json
{
  "iss": "https://id.example.test",
  "amr": ["pwd", "otp", "mfa"],
  "auth_time": 1899999999
}
```

Giả sử những claim cần thiết khác của ID Token đầy đủ và hợp lệ, ứng dụng đang yêu cầu **phishing-resistant MFA**.

**Câu hỏi:** có được cấp quyền chỉ vì có `"mfa"` không? Cần thêm dữ liệu gì? Nếu OP không phát `acr` đáng tin, ứng dụng nên làm gì?

**Gợi ý:** `amr` mô tả phương thức nhưng không tự chứng nhận chống phishing. Cần một profile ngữ cảnh có ngữ nghĩa thỏa thuận hoặc cách kiểm chứng tương đương, và từ chối/step-up khi thiếu bằng chứng.

### Tình huống B – `ForceAuthn` không đủ

Một SP gửi `AuthnRequest ForceAuthn="true"` và yêu cầu ngữ cảnh tổ chức định nghĩa là `urn:example:auth:prf`. IdP cho người dùng nhập lại mật khẩu rồi trả `AuthnContextClassRef` chỉ thể hiện mật khẩu.

**Câu hỏi:** người dùng vừa xác thực lại có đủ chưa? SP phải kiểm tra trường nào? Có nên coi `ForceAuthn` là đảm bảo luôn đạt ngữ cảnh yêu cầu?

**Gợi ý:** freshness và mức bảo đảm là hai điều kiện **độc lập**. Cần kiểm tra `AuthnInstant` và `AuthnContext` thực tế; không cấp quyền nếu thiếu một trong các điều kiện bắt buộc.

### Tình huống C – Hai IdP dùng cùng tên context

IdP-A chỉ phát giá trị `urn:example:high` khi người dùng dùng authenticator mật mã chống phishing. IdP-B phát cùng giá trị khi người dùng dùng mật khẩu + SMS OTP.

**Câu hỏi:** RP có thể lưu một mapping chung cho cả hai không? Nên thiết kế key ánh xạ thế nào? Khi phát hiện IdP-B có ngữ nghĩa yếu hơn, cần kiểm tra các phiên cũ ra sao?

**Gợi ý:** mapping theo **(issuer, context value)** và hợp đồng chính sách; nếu có sự cố phát hành sai, cần đánh giá các phiên và quyền đã cấp.

### Bài tập thiết kế: một policy, hai giao thức

Thiết kế một ứng dụng quản trị giả định có yêu cầu:

- Chỉ nhận đăng nhập từ hai issuer đã được phê duyệt.
- Trước khi đổi quyền, người dùng phải xác thực **chống phishing** trong vòng **5 phút**.
- Một phiên ở mức thấp được phép đọc tin tức nội bộ, **không** được đổi quyền.
- Thiếu ngữ cảnh hoặc ngữ cảnh không hiểu phải được từ chối cho thao tác cao.

Hãy viết:

1. Bảng ánh xạ tối thiểu cho OIDC `acr` và SAML `AuthnContextClassRef`.
2. Yêu cầu OIDC `acr_values`/`max_age` và SAML `RequestedAuthnContext`/`ForceAuthn`.
3. Kiểm tra kết quả bắt buộc sau khi nhận ID Token/Assertion.
4. Các bước xử lý khi IdP không thể đáp ứng.
5. Năm tình huống test âm tính: thiếu claim, sai issuer, quá cũ, lớp không đủ, assertion/token bị phát lại.

**Không dùng token, chứng thư ký riêng, cookie phiên hoặc credential tài khoản thật** trong bài tập.

## 18. Checklist thiết kế và nghiệm thu tích hợp định danh

- [ ] Có **hợp đồng tin cậy theo từng issuer/IdP** cho ý nghĩa của `acr`, `amr`, `AuthnContext` và các claim/attribute phụ trợ.
- [ ] Quy định rõ tài nguyên/tác vụ nào cần **AAL, phishing resistance và freshness**; không đánh đồng các thuộc tính.
- [ ] RP xác minh OIDC ID Token đầy đủ: chữ ký/thuật toán, `iss`, `aud`, thời gian, `state`/`nonce` và flow phù hợp.
- [ ] SP xác minh SAML: chữ ký đúng phần dữ liệu, issuer, audience, destination, recipient, `InResponseTo`, thời hạn và replay.
- [ ] Ngữ cảnh được đọc từ **kết quả đã xác minh**, không phải từ tham số request hoặc dữ liệu client tự gửi.
- [ ] OIDC RP kiểm tra `acr` thực tế sau `acr_values`/`claims`; không xem yêu cầu là bằng chứng.
- [ ] SAML SP kiểm tra `AuthnContextClassRef` thực tế sau `RequestedAuthnContext`.
- [ ] `auth_time` và `AuthnInstant` được dùng cho thời gian xác thực; không lấy `iat`/`IssueInstant` thay thế.
- [ ] `prompt=login` hoặc `ForceAuthn` không tự được coi là bằng chứng dùng đúng phương thức MFA.
- [ ] Giá trị thiếu/không hiểu/sai issuer **không mặc định là bảo đảm cao**.
- [ ] Không suy ra phishing resistance từ `amr=["mfa"]` hoặc chuỗi context có tên “strong”.
- [ ] Ánh xạ định danh ổn định theo issuer/subject, không chỉ email dễ thay đổi.
- [ ] Bên phát hành được kiểm thử với **mọi phương thức thực tế**, gồm fallback và recovery.
- [ ] Phiên RP/SP, refresh token và logout/thu hồi được quản lý theo chính sách riêng.
- [ ] Có kiểm thử step-up trên hành động nhạy cảm; không cấp quyền mạnh từ phiên mức thấp.
- [ ] Có giám sát lỗi claim/mapping và thay đổi policy IdP, nhưng **không ghi token/assertion nguyên văn vào log**.
- [ ] Có tài liệu phương án từ chối/hỗ trợ người dùng khi IdP không đáp ứng yêu cầu.

## 19. Tài liệu tham khảo và kết luận

Tài liệu tiêu chuẩn để đối chiếu khi triển khai:

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID Token, `acr`, `amr`, `auth_time`, `acr_values`, `claims`, `max_age`, `prompt` và quy trình xác minh.
- [IETF RFC 8176 – Authentication Method Reference Values](https://datatracker.ietf.org/doc/html/rfc8176): registry và ý nghĩa của các giá trị `amr` thường dùng.
- [OASIS – SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf): `AuthnStatement`, `AuthnContext`, `RequestedAuthnContext`, `ForceAuthn`, `AuthnInstant` và assertion conditions.
- [OASIS – SAML 2.0 Profiles](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf): quy trình Web Browser SSO, yêu cầu SP/IdP và xử lý khẳng định.
- [OASIS – SAML 2.0 Bindings](https://docs.oasis-open.org/security/saml/v2.0/saml-bindings-2.0-os.pdf): cách vận chuyển SAML request/response và các ràng buộc giao thức.
- [REFEDS MFA Profile](https://refeds.org/profile/mfa): ví dụ profile federation quy ước lớp MFA theo ngữ nghĩa có kiểm soát.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): mức AAL, thuộc tính phương thức, tính chống phishing và thời gian xác thực lại.
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): nguyên tắc liên kết định danh, khẳng định và bảo vệ kết quả xác thực trong federation.
- [IETF RFC 9700 – OAuth 2.0 Security Best Current Practice](https://datatracker.ietf.org/doc/html/rfc9700): nguyên tắc an toàn OAuth liên quan code flow, token và ranh giới tin cậy.

**Kết luận:** OIDC và SAML đều có phương tiện để **truyền ngữ cảnh xác thực** từ IdP/OP đến RP/SP, nhưng chúng không tự quyết định một phiên đã đạt MFA mạnh. Ứng dụng phải **xác minh kết quả được ký**, hiểu chính xác ý nghĩa từng giá trị theo issuer, kiểm tra **lớp xác thực và độ mới**, rồi mới cấp quyền theo yêu cầu của tài nguyên.

Điểm quyết định là **ngữ cảnh đã thực sự được xác minh**, không phải mức mạnh mà ứng dụng từng yêu cầu hoặc tên phương thức xuất hiện trong token. Khi thiếu bằng chứng hoặc IdP không đáp ứng yêu cầu, cách an toàn là **từ chối quyền cao hoặc yêu cầu step-up**, chứ không hạ chính sách một cách âm thầm.
