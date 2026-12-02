# Diễn giải amr, acr và SAML AuthnContext theo hợp đồng tin cậy

Một cổng quản trị đăng nhập qua nhà cung cấp định danh (Identity Provider, **IdP**) và nhận thông tin “người dùng đã xác thực”. Cổng cần bảo đảm người dùng đã hoàn thành MFA đủ mạnh trước khi được thay đổi cấu hình quan trọng. Tuy nhiên, **thông báo đăng nhập thành công không tự cho biết phương thức xác thực nào đã được dùng, độ tin cậy đến đâu hoặc việc xác thực xảy ra lúc nào**.

Các giao thức liên kết định danh có những cách mô tả kết quả xác thực:

- **`amr`** trong OpenID Connect (OIDC): tham chiếu những phương pháp đã được sử dụng để xác thực.
- **`acr`** trong OIDC: tham chiếu **lớp ngữ cảnh xác thực** theo hệ thống phân loại mà các bên đã thống nhất.
- **SAML `AuthnContext`**: khai báo ngữ cảnh xác thực trong một assertion, thường thông qua `AuthnContextClassRef` hoặc dạng khai báo ngữ cảnh khác.

Những giá trị này **không phải ba tên gọi tương đương cho “MFA đã bật”**. Chúng chỉ có ý nghĩa bảo mật khi bên nhận hiểu **ai phát hành, nội dung được bảo vệ như thế nào, giá trị có ý nghĩa gì, chính sách phát hành có đáng tin không và kết quả còn đủ mới cho hành động hiện tại không**.

Bài học thuộc chương **Phiên xác thực và liên kết định danh**, trong học phần MFA và các yếu tố xác thực liên quan. Nội dung là kiến thức bảo mật tổng quát, không phụ thuộc ngôn ngữ lập trình, IdP hoặc một nền tảng sản phẩm cụ thể.

**Sau bài học, bạn có thể:**

1. Phân biệt `amr`, `acr`, `auth_time` và SAML `AuthnContext`.
2. Hiểu vì sao một chuỗi claim chỉ có giá trị theo **hợp đồng tin cậy (trust contract)** giữa IdP với ứng dụng sử dụng kết quả xác thực.
3. Đọc và đánh giá các ví dụ OIDC ID Token, SAML AuthnStatement và yêu cầu step-up.
4. Thiết kế ánh xạ ngữ cảnh giữa OIDC, SAML và chính sách nội bộ **mà không tự tạo ra bằng chứng MFA**.
5. Kiểm tra nguồn phát hành, chữ ký, audience, phiên và độ mới trước khi cho phép hành động nhạy cảm.
6. Xây dựng ma trận kiểm thử cho các trường hợp claim thiếu, hạ cấp, xác thực cũ và ánh xạ sai.

## 1. Bài toán thật: dịch vụ dựa vào xác thực của bên khác

Trong một hệ thống liên kết định danh, người dùng thường tương tác với ít nhất ba vai trò:

| Vai trò | Nhiệm vụ | Tên thường gặp |
| --- | --- | --- |
| **Người dùng** | Trình bày phương tiện xác thực và yêu cầu dịch vụ | End user/subject |
| **Nhà cung cấp định danh** | Xác minh người dùng theo quy trình của mình, phát hành kết quả cho bên tin cậy | IdP; OpenID Provider (OP) trong OIDC |
| **Dịch vụ dựa vào kết quả** | Kiểm tra kết quả từ IdP rồi quyết định tạo phiên và cấp quyền | Relying Party (RP) trong OIDC; Service Provider (SP) trong SAML |

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant R as RP / SP
    participant I as IdP / OP
    U->>R: Muốn truy cập dịch vụ nhạy cảm
    R->>I: Yêu cầu xác thực (có thể yêu cầu ngữ cảnh)
    I->>U: Thực hiện hoặc tái sử dụng phiên xác thực
    U->>I: Cung cấp bằng chứng theo chính sách IdP
    I-->>R: Kết quả giao thức có ngữ cảnh xác thực
    R->>R: Kiểm chữ ký, nguồn, ngữ cảnh và thời điểm
    R->>R: Áp dụng hợp đồng tin cậy và phân quyền
    R-->>U: Cho phép, yêu cầu step-up hoặc từ chối
```

**Ranh giới tin cậy** nằm giữa IdP và RP/SP. RP không trực tiếp nhìn thấy mọi bước xác thực tại IdP; nó nhận một **khẳng định được phát hành theo giao thức**. Vì thế:

- RP cần kiểm chứng khẳng định đến từ **IdP đã được tin cậy cho tài khoản/ngữ cảnh đó**.
- RP cần biết **IdP cam kết gì về giá trị `amr`, `acr` hoặc `AuthnContext`**.
- RP vẫn phải tự kiểm soát **phiên ứng dụng và quyền nghiệp vụ**; việc xác thực ở IdP không tự cấp quyền sửa mọi dữ liệu.

## 2. Hợp đồng tin cậy không chỉ là cấu hình SSO

**Hợp đồng tin cậy** ở đây là tập hợp **quy tắc kỹ thuật và vận hành được hai bên thống nhất** để diễn giải một kết quả xác thực. Nó có thể được ghi trong chính sách, hợp đồng dịch vụ, cấu hình federation profile và tài liệu giao thức.

Tối thiểu, hai bên cần thống nhất:

1. **IdP nào được tin:** issuer, metadata, khóa/chứng thư, cách xoay khóa và phạm vi tenant.
2. **Dịch vụ nào được nhận kết quả:** audience, client ID, SP entity ID và các ràng buộc giao thức.
3. **Các giá trị context có nghĩa gì:** mỗi `acr` hoặc `AuthnContextClassRef` chứng nhận tiêu chí nào.
4. **`amr` được phát ra thế nào:** phương thức nào được ghi, thuật ngữ nào được hỗ trợ, có thể thiếu trong trường hợp nào.
5. **Yêu cầu yếu tố và mức chống tấn công:** có thực sự yêu cầu yếu tố độc lập, xác minh người dùng, chống phishing hoặc phần cứng bảo vệ khóa không.
6. **Độ mới xác thực:** mốc thời gian nào được phát hành và giới hạn bao lâu với hành động nhạy cảm.
7. **Đường dự phòng và khôi phục:** reset MFA, dùng SMS, mã recovery, helpdesk và các trường hợp ngoại lệ có còn đáp ứng cùng context không.
8. **Các thay đổi vận hành:** ai có quyền thay định nghĩa context, phiên bản chính sách, thử nghiệm và thông báo thay đổi.
9. **Bằng chứng kiểm toán:** RP có thể kiểm tra gì nếu nghi IdP phát hành ngữ cảnh sai.

Nếu IdP tự phát hành chuỗi `"high"` nhưng không có mô tả chính sách, RP **không thể suy ra “high = hai yếu tố chống phishing”** chỉ từ tên chuỗi.

## 3. `amr`: phương pháp xác thực được IdP báo cáo

Trong OpenID Connect, `amr` (*Authentication Methods References*) là một claim **tùy chọn** của ID Token, có dạng **mảng các chuỗi**. Nó mô tả những phương pháp xác thực mà OP báo cáo đã được sử dụng trong lần xác thực.

Ví dụ nội dung payload ID Token **chỉ để minh họa**:

```json
{
  "iss": "https://idp.example.test",
  "sub": "subject-42",
  "aud": "client-admin-portal",
  "iat": 1767262500,
  "exp": 1767262800,
  "auth_time": 1767262200,
  "amr": ["pwd", "otp", "mfa"]
}
```

Đây là **nội dung JSON minh họa**, không phải một JWT có chữ ký thực tế. Miền `example.test` và các giá trị thời gian chỉ dùng để học.

Các thuật ngữ thường gặp trong danh mục phương pháp có thể bao gồm:

| Giá trị `amr` ví dụ | Ý nghĩa ở mức tham chiếu | Không được suy diễn |
| --- | --- | --- |
| `pwd` | Có sử dụng xác thực bằng mật khẩu | Mật khẩu là yếu tố duy nhất |
| `otp` | Có sử dụng phương thức OTP | OTP tới từ SMS, TOTP hay ứng dụng nào nếu contract không nói rõ |
| `mfa` | OP báo cáo đã áp dụng xác thực đa yếu tố | Chắc chắn chống phishing hoặc đạt mức bảo đảm cao nhất |
| `hwk` | Có liên quan khóa được bảo vệ bằng phần cứng theo định nghĩa tương ứng | Mọi thiết bị đều được chứng nhận như nhau |
| `swk` | Có liên quan khóa phần mềm theo định nghĩa tương ứng | Chắc chắn chỉ ở một thiết bị vật lý |
| `pin` | Có sử dụng PIN như phương thức xác thực trong ngữ cảnh được mô tả | PIN độc lập với mọi yếu tố khác |
| `face` hoặc `fpt` | Báo cáo phương thức sinh trắc học tương ứng | Dịch vụ nhận dữ liệu khuôn mặt/vân tay hoặc biết người thật ngoài đời |

Một số giá trị được đăng ký theo **RFC 8176 và danh mục IANA Authentication Method Reference Values**. Tuy nhiên, **không phải mọi IdP phát hành cùng bộ giá trị hoặc cùng mức chi tiết**. Có thể có giá trị tùy biến mà chỉ hợp đồng hoặc tài liệu của nhà cung cấp định nghĩa.

### Ba giới hạn quan trọng của `amr`

**Thứ nhất, `amr` không phải phép đếm yếu tố.** Mảng `["pwd", "otp", "mfa"]` không có nghĩa “ba yếu tố”; `mfa` là mô tả tổng hợp về MFA theo OP, không phải một yếu tố thứ ba.

**Thứ hai, danh sách phương pháp chưa chứng minh tính độc lập.** Mật khẩu và OTP cùng được lấy từ một thiết bị bị chiếm có thể tồn tại điểm lỗi chung. Muốn đánh giá mức bảo đảm phải xem thiết kế authenticator và quy trình vận hành.

**Thứ ba, `amr` không tự mô tả khả năng chống phishing.** `otp` không phân biệt được việc người dùng có thể bị lừa nhập mã trên trang giả. Kể cả phương thức khóa mật mã được báo cáo, RP vẫn phải hiểu ngữ cảnh và tiêu chí từ IdP.

**Kết luận:** `amr` hữu ích để **giải thích cách xác thực được báo cáo**, phục vụ audit và đôi khi hỗ trợ chính sách nếu IdP/RP đã thỏa thuận; không nên dùng một mình làm nhãn mức bảo đảm.

## 4. `acr`: lớp ngữ cảnh xác thực, không phải danh sách phương pháp

`acr` (*Authentication Context Class Reference*) là một claim OIDC **tùy chọn**, giá trị là **một chuỗi** tham chiếu lớp ngữ cảnh xác thực mà OP gán cho lần xác thực.

Ví dụ minh họa:

```json
{
  "iss": "https://idp.example.test",
  "sub": "subject-42",
  "aud": "client-admin-portal",
  "iat": 1767262500,
  "exp": 1767262800,
  "auth_time": 1767262200,
  "acr": "urn:example:acr:phishing-resistant"
}
```

Giá trị `urn:example:acr:phishing-resistant` **do bài học tự đặt để minh họa**. Nó **không phải một ACR chuẩn được tất cả IdP công nhận**.

Một hợp đồng nội bộ có thể định nghĩa:

| Giá trị minh họa | Điều kiện mà IdP phải chứng minh theo contract | Ứng dụng có thể dùng vào việc gì? |
| --- | --- | --- |
| `urn:example:acr:base` | Đã xác thực theo quy trình cơ bản được thỏa thuận | Cho phép truy cập rủi ro thấp |
| `urn:example:acr:mfa` | Đã đáp ứng tiêu chí MFA cụ thể của tổ chức | Cho phép nhóm thao tác yêu cầu MFA |
| `urn:example:acr:phishing-resistant` | Đã đáp ứng profile chống phishing được mô tả rõ và bảo vệ vòng đời tương ứng | Có thể dùng cho hành động rủi ro cao theo chính sách |

Những nhãn này chỉ có giá trị khi **định nghĩa và cách IdP thực thi** đã được kiểm tra. Ví dụ profile “phishing-resistant” cần quy định loại xác thực, cách liên kết với RP/origin hoặc cơ chế tương đương, xác minh người dùng khi bắt buộc, đường recovery và trường hợp fallback.

### Phân biệt nhanh

| Khía cạnh | `amr` | `acr` |
| --- | --- | --- |
| Kiểu dữ liệu OIDC | Mảng chuỗi | Một chuỗi |
| Câu hỏi trả lời | “OP báo cáo đã dùng phương pháp nào?” | “OP báo cáo lần xác thực thuộc lớp ngữ cảnh nào?” |
| Ý nghĩa bảo mật | Phụ thuộc định nghĩa phương pháp, cách thu thập | Phụ thuộc profile và trust contract |
| Có thể thiếu? | Có | Có |
| Có tự chứng minh phishing resistance không? | Không | Chỉ khi **profile được định nghĩa và IdP được tin cậy thực thi đúng** |
| Có thay thế phân quyền không? | Không | Không |

Có trường hợp RP **nhận `acr` mà không có `amr`**, vì hợp đồng chỉ yêu cầu IdP phát hành ngữ cảnh tổng hợp. Điều đó không tự là lỗi. Ngược lại, có `amr` nhưng không có `acr` không đủ để tự tạo ra một ACR nếu chính sách yêu cầu profile đã thỏa thuận.

## 5. “Yêu cầu ACR” khác “đã nhận ACR đạt yêu cầu”

Trong OIDC, RP có thể **yêu cầu** một lớp ngữ cảnh qua tham số như `acr_values` hoặc cơ chế `claims` được giao thức hỗ trợ.

Ví dụ một yêu cầu ủy quyền có thể chứa giá trị minh họa:

```text
scope=openid
response_type=code
client_id=client-admin-portal
acr_values=urn:example:acr:phishing-resistant
```

**Đây chỉ là minh họa các tham số liên quan**, không phải một Authorization Request hoàn chỉnh. Yêu cầu thật còn cần xử lý redirect URI, state, nonce khi áp dụng, PKCE và các điều kiện của luồng được chọn.

Trong OIDC, `acr_values` thể hiện giá trị ngữ cảnh mà RP muốn OP sử dụng; **không được mặc định OP luôn thực hiện hoặc luôn trả đúng giá trị mong muốn**. Cơ chế `claims` cho phép mô tả yêu cầu claim chi tiết hơn, bao gồm tính essential, nhưng mức hỗ trợ và hành vi lỗi cần được xác định theo giao thức, cấu hình và hợp đồng với OP.

Đối với hành động nhạy cảm, RP phải:

1. Thực hiện yêu cầu đúng giao thức.
2. **Kiểm tra kết quả thực tế** trong ID Token đã được xác minh.
3. Đối chiếu `acr` với **tập profile được phép** theo hợp đồng.
4. Kiểm tra độ mới của lần xác thực và các điều kiện chính sách khác.
5. Từ chối hoặc yêu cầu step-up khi kết quả **thiếu, không được công nhận hoặc không đủ mạnh**.

Một nút “Yêu cầu MFA” trong RP không làm OP tự tuân theo chính sách nếu **không có cơ chế kỹ thuật và hợp đồng tin cậy tương ứng**.

## 6. `auth_time` và độ mới: token mới chưa chắc là xác thực mới

Bên cạnh “đã xác thực theo phương thức nào?”, RP thường cần biết **người dùng được xác thực khi nào**.

Trong OIDC:

- `auth_time`: thời điểm OP thực hiện xác thực người dùng, biểu diễn dưới dạng thời gian Unix, khi claim được phát hành.
- `iat`: thời điểm token được phát hành.
- `exp`: hạn cuối token được chấp nhận.

Ba mốc này **không đồng nghĩa**.

Ví dụ OP đã xác thực người dùng lúc 09:00 rồi giữ phiên SSO. Tới 15:00, ứng dụng RP yêu cầu một ID Token mới và OP phát hành:

```text
auth_time = 09:00   (thời điểm xác thực tại OP)
iat       = 15:00   (thời điểm phát hành ID Token)
exp       = 15:05   (hạn của ID Token)
```

RP **không được dùng `iat=15:00` để suy rằng người dùng vừa nhập lại MFA lúc 15:00**.

### Step-up cần cả phương thức và thời điểm

Giả sử chính sách yêu cầu:

- Ngữ cảnh thuộc profile chống phishing đã thỏa thuận; và
- Xác thực đủ mới, ví dụ trong **5 phút** trước khi thao tác quản trị.

Ví dụ về năm phút là **quy tắc minh họa**, không phải thời hạn bắt buộc cho mọi ứng dụng.

RP phải xét cả:

```text
ACR được công nhận?
VÀ ngữ cảnh đạt profile yêu cầu?
VÀ auth_time tồn tại, có ý nghĩa theo hợp đồng?
VÀ thời điểm xác thực đủ mới?
VÀ token và phiên còn hợp lệ?
```

OIDC có thể dùng `max_age` để yêu cầu giới hạn tuổi xác thực, và `prompt=login` để yêu cầu OP xác thực lại theo ngữ cảnh giao thức. **Sau cùng RP vẫn phải kiểm tra `auth_time` và `acr` thực nhận**; đừng chỉ tin rằng tham số đã gửi là đủ.

Nếu cần phân biệt **MFA đã thực hiện mới** với **tái sử dụng một phiên IdP từng có MFA**, hợp đồng cần mô tả rất rõ ý nghĩa của `auth_time`, ACR và cách OP thực hiện step-up.

## 7. SAML `AuthnContext`: mô tả ngữ cảnh bên trong assertion

Trong SAML 2.0, assertion có thể chứa **`AuthnStatement`** (thông tin về sự kiện xác thực). Bên trong đó, `AuthnContext` mô tả ngữ cảnh mà IdP báo cáo.

Một đoạn XML minh họa:

```xml
<saml:AuthnStatement
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    AuthnInstant="2026-01-01T09:00:00Z"
    SessionIndex="_session-example">
  <saml:AuthnContext>
    <saml:AuthnContextClassRef>urn:oasis:names:tc:SAML:2.0:ac:classes:PasswordProtectedTransport</saml:AuthnContextClassRef>
  </saml:AuthnContext>
</saml:AuthnStatement>
```

**Chú ý:** đây là một **đoạn assertion minh họa**, không phải SAML Response hoàn chỉnh đã ký. Trong triển khai thật, chữ ký, ràng buộc, điều kiện và các kiểm tra giao thức khác là bắt buộc theo profile.

Các khái niệm:

| Thành phần | Ý nghĩa | Không được hiểu nhầm |
| --- | --- | --- |
| `AuthnStatement` | Tường thuật việc xác thực của chủ thể theo IdP | Không phải quyết định phân quyền của SP |
| `AuthnInstant` | Thời điểm xác thực được IdP báo cáo | Không phải thời điểm SAML Response vừa tới |
| `SessionIndex` | Tham chiếu phiên liên quan tại IdP nếu có | Không chứng minh xác thực vừa diễn ra |
| `AuthnContext` | Khai báo ngữ cảnh xác thực | Không tự có một thang “điểm mạnh” chung |
| `AuthnContextClassRef` | URI tham chiếu một lớp ngữ cảnh | Không tự đồng nghĩa MFA |
| `AuthnContextDecl`/`AuthnContextDeclRef` | Dạng khai báo ngữ cảnh hoặc tham chiếu khai báo | Cần xử lý theo cấu trúc và profile thực tế |

Ví dụ chuẩn `PasswordProtectedTransport` mô tả **một lớp ngữ cảnh xác thực theo SAML**, không thể mặc nhiên đọc thành “MFA chống phishing”.

SAML có các lớp AuthnContext tiêu chuẩn khác nhau, nhưng **không nên suy ra một thứ tự đảm bảo phổ quát** chỉ bằng cách nhìn tên lớp. Nếu tổ chức cần mức độ cao/thấp, phải có định nghĩa và quy tắc so sánh được IdP/SP thống nhất.

## 8. `RequestedAuthnContext` và `ForceAuthn`: ý định của SP

Khi SP khởi tạo đăng nhập qua SAML, nó có thể dùng `AuthnRequest` để bày tỏ ngữ cảnh muốn IdP đáp ứng.

Ví dụ minh họa phần yêu cầu:

```xml
<samlp:RequestedAuthnContext
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    Comparison="exact">
  <saml:AuthnContextClassRef>urn:example:saml:context:mfa</saml:AuthnContextClassRef>
</samlp:RequestedAuthnContext>
```

URI `urn:example:saml:context:mfa` trong ví dụ là **giá trị minh họa do bài học tự đặt**, chỉ có ý nghĩa nếu IdP và SP đã thống nhất profile đó.

`Comparison="exact"` yêu cầu khớp lớp được nêu theo ngữ nghĩa yêu cầu SAML. Những giá trị `minimum`, `maximum` hoặc `better` chỉ có thể được dùng an toàn khi có **ngữ nghĩa thứ bậc/so sánh** mà các bên thực sự hiểu giống nhau; không tự xếp hạng các URI AuthnContext theo tên.

SAML `AuthnRequest` cũng có thuộc tính `ForceAuthn` để yêu cầu IdP **xác thực lại người dùng thay vì chỉ dựa vào phiên hiện có** theo ngữ nghĩa giao thức. Tuy nhiên:

- SP cần biết IdP có hỗ trợ, hiểu và thực thi yêu cầu không.
- SP phải kiểm tra **AuthnContext và `AuthnInstant` thực tế** trong assertion nhận được.
- Một yêu cầu `ForceAuthn` không tự bảo đảm rằng phương thức xác thực đạt profile mạnh mong muốn.
- Với unsolicited/IdP-initiated SSO, quan hệ giữa yêu cầu và phản hồi khác so với luồng SP-initiated; chính sách phải quy định rõ có chấp nhận và kiểm tra những gì.

**Yêu cầu không thay cho kiểm chứng.** Quy tắc này đúng với cả OIDC `acr_values` và SAML `RequestedAuthnContext`.

## 9. So sánh OIDC và SAML mà không ép chúng thành một

| Câu hỏi | OIDC | SAML 2.0 |
| --- | --- | --- |
| Những phương pháp xác thực nào được báo cáo? | `amr` nếu OP phát hành | Không có claim `amr` tương đương trực tiếp trong SAML core |
| Lớp ngữ cảnh xác thực nào được tuyên bố? | `acr` | `AuthnContext`, thường `AuthnContextClassRef` |
| Xác thực diễn ra lúc nào? | `auth_time` nếu có | `AuthnInstant` |
| Muốn ngữ cảnh cụ thể? | `acr_values` hoặc yêu cầu claim theo OIDC | `RequestedAuthnContext` |
| Muốn xác thực mới? | `max_age`, `prompt=login` và kiểm chứng kết quả | `ForceAuthn` và kiểm chứng `AuthnInstant` |
| Kết quả cần được bảo vệ và xác minh? | ID Token, chữ ký/issuer/audience/nonce/thời hạn theo luồng | Assertion/Response, chữ ký, issuer, audience, recipient, thời hạn... |
| Đã biết người dùng có quyền nghiệp vụ chưa? | **Chưa** | **Chưa** |

**Không tồn tại ánh xạ một-một tự động** giữa `amr`, `acr` và `AuthnContextClassRef`. Chúng biểu đạt các tầng ý nghĩa khác nhau. Cũng không nên mặc định một giá trị `AuthnContextClassRef` tiêu chuẩn tương đương với một tập `amr` cụ thể.

Nếu cần chuyển đổi qua một identity broker (cổng chuyển đổi SAML↔OIDC), broker chỉ được **phát hành ngữ cảnh đích đã được chứng minh phù hợp theo hợp đồng**. Nó không được “nâng cấp” mức bảo đảm chỉ vì dịch được một tên chuỗi.

## 10. Ánh xạ theo hợp đồng: lấy tiêu chí trước, URI sau

Một cách thiết kế an toàn là định nghĩa **profile kiểm soát nội bộ**, rồi gắn từng nguồn phát hành vào profile đó khi có bằng chứng.

Ví dụ hợp đồng minh họa:

| Profile nội bộ | Tiêu chí cần kiểm chứng trong hợp đồng | OIDC `acr` được công nhận (minh họa) | SAML context được công nhận (minh họa) |
| --- | --- | --- | --- |
| **BASE** | Đã có xác thực tài khoản ở mức cơ bản | `urn:example:acr:base` | `urn:example:saml:context:base` |
| **MFA** | Ít nhất hai nhóm yếu tố theo tiêu chí độc lập, kiểm soát fallback và recovery phù hợp | `urn:example:acr:mfa` | `urn:example:saml:context:mfa` |
| **PR-MFA** | Phương thức chống phishing được đánh giá, yêu cầu UV nếu chính sách đòi, vòng đời và recovery đạt tiêu chí | `urn:example:acr:phishing-resistant` | `urn:example:saml:context:phishing-resistant` |

**Tất cả URI `urn:example:*` trong bảng đều là giả định**, không phải URN chuẩn hoặc chứng nhận mà IdP bất kỳ phải công nhận. Một IdP có thể dùng tên profile hoàn toàn khác.

Cách vận hành đúng:

1. Liệt kê những **hành động/tài nguyên cần bảo vệ**.
2. Xác định yêu cầu về yếu tố, phishing resistance, phiên và khôi phục.
3. Thỏa thuận profile và bằng chứng kiểm chứng với từng IdP.
4. Cấu hình danh sách **issuer + giá trị context + phiên bản hợp đồng** được chấp nhận.
5. Khi nhận kết quả, kiểm tra token/assertion rồi ánh xạ **đúng theo nguồn phát hành**.
6. Nếu không có quy tắc ánh xạ đáng tin, coi ngữ cảnh **chưa được chứng minh**, không suy từ tên “MFA”, “strong” hoặc “high”.
7. Kiểm thử fallback, phục hồi tài khoản và khi IdP thay đổi chính sách.

### Đừng tự ánh xạ từ `amr` sang profile PR-MFA

Ví dụ payload:

```json
{
  "amr": ["pwd", "otp", "mfa"]
}
```

Mảng trên có thể giúp kết luận rằng **IdP báo cáo** đã dùng mật khẩu và OTP với một cơ chế MFA. Nhưng **không đủ** để ánh xạ thành “phishing-resistant”: OTP có thể bị lừa nhập vào trang giả hoặc chuyển tiếp trong thời gian thực.

Một mapping như `if amr includes "mfa" then high_assurance=true` là **quy tắc nguy hiểm** trừ khi “high_assurance” thực tế chỉ có ý nghĩa hẹp, đã được định nghĩa và được bảo đảm bởi IdP. Đối với yêu cầu chống phishing, phải dùng bằng chứng/profile đáp ứng đúng yêu cầu đó.

## 11. Kiểm chứng ID Token trước khi diễn giải claim

Dù `acr` đẹp đến đâu, RP **không được tin nội dung JSON do client tự gửi**. Với OIDC, thông tin phải đến từ một ID Token được xác minh theo luồng và cấu hình OP.

Các kiểm tra trọng yếu:

- **Chữ ký và khóa:** xác minh chữ ký, thuật toán được chấp nhận và khóa tương ứng với OP tin cậy.
- **Issuer (`iss`):** đúng OP đã cấu hình cho ngữ cảnh/tài khoản đó.
- **Audience (`aud`):** ID Token thực sự dành cho RP/client; kiểm tra các yêu cầu liên quan `azp` khi áp dụng.
- **Thời hạn (`exp`, `iat`):** kiểm theo quy tắc giao thức và chính sách cho phép sai lệch đồng hồ phù hợp.
- **Nonce và liên kết yêu cầu:** nếu dùng `nonce` trong luồng, phải kiểm theo quy tắc; đồng thời ràng buộc login transaction với `state`/PKCE khi áp dụng.
- **Chủ thể (`sub`):** gắn danh tính với đúng issuer/tenant, không tự dùng email hiển thị làm ID duy nhất.
- **Ngữ cảnh (`acr`/`amr`):** chỉ sau khi token đáng tin mới diễn giải theo hợp đồng.
- **Độ mới (`auth_time`):** dùng mốc xác thực thật khi chính sách yêu cầu, không dùng `iat` thay thế.

Với hệ thống có nhiều OP hoặc identity broker, một ACR giống nhau từ hai issuer **không tự có cùng ý nghĩa**. RP phải tra theo đúng **nguồn phát hành và hợp đồng**.

**Lưu ý:** Access Token và ID Token có mục đích khác nhau. RP không được nhận một Access Token tùy ý làm ID Token để suy ra ngữ cảnh người dùng. Tương tự, không suy rằng một scope OAuth mang tên “mfa” là bằng chứng OP đã thực hiện MFA.

## 12. Kiểm chứng SAML assertion trước khi diễn giải `AuthnContext`

SP cần kiểm đầy đủ SAML theo binding/profile triển khai. Những nội dung thường quan trọng:

- **Chữ ký:** xác minh chữ ký hợp lệ với chứng thư/metadata IdP tin cậy; phòng các lỗi chọn nhầm phần tử đã ký và XML Signature Wrapping.
- **Issuer:** đúng IdP được cấu hình cho SP/tenant.
- **AudienceRestriction:** assertion dành cho đúng SP.
- **Destination/Recipient:** kết quả được gửi đúng endpoint và điều kiện bearer confirmation.
- **`InResponseTo`:** ràng buộc với yêu cầu SP-initiated khi applicable, tránh chấp nhận phản hồi không thuộc giao dịch.
- **NotBefore/NotOnOrAfter:** kiểm các khoảng thời gian, bao gồm SubjectConfirmationData theo profile.
- **Subject/NameID:** liên kết đúng tài khoản, không chỉ dựa trên email hoặc tên hiển thị.
- **`AuthnStatement`/`AuthnContext`:** đọc ngữ cảnh của sự kiện xác thực thực sự được IdP khẳng định.
- **Replay protection:** nhận diện assertion hoặc Response đã xử lý để không tạo phiên lặp.

Không được coi SAML `SessionNotOnOrAfter` (nếu có) hoặc `NotOnOrAfter` là thời điểm xác thực mới. **`AuthnInstant` mới là mốc IdP báo cáo về sự kiện xác thực**, còn thời hạn assertion chủ yếu giới hạn khi nào thông điệp được chấp nhận.

Khi SP nhận một assertion có ngữ cảnh không đủ, quyết định đúng là **yêu cầu step-up được hỗ trợ hoặc từ chối thao tác**. Không tự đổi `PasswordProtectedTransport` thành “MFA” chỉ vì người dùng vào được hệ thống doanh nghiệp.

## 13. Phiên RP/SP và phiên IdP là hai vòng đời khác nhau

Một người dùng có thể có đồng thời:

- Phiên SSO tại IdP.
- Phiên ứng dụng A.
- Phiên ứng dụng B.
- Một sự kiện xác thực MFA đã diễn ra trước đó.

Những phiên này không nhất thiết bắt đầu, hết hạn hoặc được thu hồi cùng lúc.

```mermaid
flowchart LR
    U["Người dùng"] --> I["IdP: phiên SSO"]
    I --> A["RP A: phiên ứng dụng"]
    I --> B["SP B: phiên ứng dụng"]
    I --> C["RP C: phiên ứng dụng"]
    A --> D["Hành động nhạy cảm: kiểm ACR và độ mới"]
    B --> E["Hành động thông thường: chính sách khác"]
```

Điểm cần phân biệt:

- **Token/assertion hợp lệ** để bắt đầu phiên chưa chắc còn đủ mới cho hành động thực hiện nhiều giờ sau.
- **RP session mới** không đồng nghĩa IdP vừa xác thực lại.
- **ID Token mới được phát hành** không đồng nghĩa MFA mới diễn ra.
- **Đăng xuất khỏi RP** không tự bảo đảm phiên IdP hoặc phiên của RP khác bị chấm dứt.
- **Đổi/mất authenticator ở IdP** có thể đòi hỏi RP đánh giá lại phiên đang tồn tại theo chính sách, không chỉ đợi lần đăng nhập sau.

Với hành động nhạy cảm, RP nên lưu **ngữ cảnh đáng tin của lần xác thực** cùng mốc thời gian, kiểm tính hợp lệ và giới hạn tái sử dụng; không chỉ lưu một cờ `is_mfa=true` không có nguồn gốc hoặc thời điểm.

## 14. Step-up: từ yêu cầu rủi ro cao đến quyết định tin cậy

Giả sử người dùng đã đăng nhập vào cổng doanh nghiệp bằng một profile cơ bản, nhưng chuẩn bị **thêm quản trị viên mới**. Ứng dụng yêu cầu profile MFA chống phishing được thỏa thuận và xác thực đủ mới.

Luồng logic:

1. RP xác định hành động có mức rủi ro cao.
2. RP kiểm xem phiên hiện có đã có **context hợp lệ và đủ mới** chưa.
3. Nếu chưa, RP khởi tạo yêu cầu xác thực/step-up với IdP bằng tham số giao thức thích hợp.
4. IdP thực hiện phương thức theo chính sách và phát hành kết quả.
5. RP **xác minh kết quả thực tế** (chữ ký, issuer, audience, subject, context, thời điểm).
6. RP chỉ tiếp tục hành động nếu tiêu chí hợp đồng được đáp ứng.
7. RP kiểm tra **quyền thực hiện hành động** riêng với xác thực.

```mermaid
flowchart TD
    A["Yêu cầu hành động nhạy cảm"] --> B{"Phiên RP có context đủ mức và đủ mới?"}
    B -- "Có" --> F["Kiểm tra phân quyền và điều kiện nghiệp vụ"]
    B -- "Không" --> C["Yêu cầu IdP step-up"]
    C --> D["Nhận và xác minh ID Token / SAML assertion"]
    D --> E{"Context, thời điểm và hợp đồng đạt?"}
    E -- "Không" --> X["Từ chối / hướng dẫn phương thức phù hợp"]
    E -- "Có" --> F
    F --> G{"Được phép thao tác?"}
    G -- "Có" --> H["Thực hiện hành động"]
    G -- "Không" --> X
```

### Trường hợp IdP không hỗ trợ profile yêu cầu

Ứng dụng có thể:

- Từ chối thao tác nhạy cảm.
- Hướng dẫn người dùng đăng ký phương tiện đủ mạnh.
- Sử dụng một IdP/luồng được ủy quyền khác nếu chính sách cho phép.
- Chuyển sang quy trình ngoại lệ được bảo vệ phù hợp rủi ro.

**Không nên âm thầm hạ yêu cầu** từ `PR-MFA` xuống `SMS OTP` chỉ để người dùng “đỡ bị chặn”, nhất là khi yêu cầu chống phishing là bắt buộc.

## 15. Pseudocode quyết định theo hợp đồng tin cậy

Đây là mô hình logic, **không phải API hay cú pháp của một sản phẩm**:

```text
AUTHORIZE_HIGH_RISK_ACTION(federated_result, local_session, action):
    ASSERT VALIDATED_PROTOCOL_RESULT(federated_result)

    issuer  = federated_result.verified_issuer
    subject = federated_result.verified_subject
    context = federated_result.authn_context
    time    = federated_result.authn_time

    contract = TRUST_CONTRACT_FOR(issuer, local_application)
    REQUIRE contract EXISTS AND is_current

    REQUIRE SUBJECT_MATCHES_LOCAL_ACCOUNT(issuer, subject, local_session)
    REQUIRE CONTEXT_VALUE_RECOGNIZED_BY(contract, context)
    REQUIRE PROFILE_FOR(context, contract) SATISFIES action.required_profile

    IF action.requires_recent_authentication:
        REQUIRE time IS PRESENT AND TRUSTED_FOR_FRESHNESS(contract)
        REQUIRE SERVER_NOW - time <= action.max_auth_age
        REQUIRE time IS NOT IMPLAUSIBLY_IN_FUTURE

    # amr có thể dùng làm tín hiệu bổ sung nếu contract yêu cầu,
    # nhưng không được tự nâng profile từ các chuỗi amr chưa chứng minh.
    REQUIRE ADDITIONAL_METHOD_EVIDENCE_IF_CONTRACT_REQUIRES_IT()

    REQUIRE LOCAL_SESSION_IS_VALID(local_session)
    REQUIRE LOCAL_AUTHORIZATION_ALLOW(subject, action)

    RETURN ALLOW
```

**Một điểm quan trọng:** `CONTEXT_VALUE_RECOGNIZED_BY` phải xét **issuer và phiên bản hợp đồng**, không chỉ so khớp chuỗi. Một giá trị giống tên nhưng do IdP chưa được tin phát hành thì không được nâng quyền.

Nếu contract không có nghĩa rõ cho giá trị nhận được, RP nên kết luận **“chưa có đủ bằng chứng”**, không phải “chắc chắn yếu” hay “chắc chắn mạnh”. Đối với thao tác yêu cầu profile bắt buộc, kết quả phải **không được phép** cho đến khi có xác thực phù hợp.

## 16. Identity broker: điểm dễ mất hoặc nâng sai ngữ cảnh

Một tổ chức có thể chuyển đổi giao thức:

```text
SAML IdP bên ngoài → Identity broker → OIDC RP nội bộ
```

Broker nhận `AuthnContext` rồi phát hành ID Token chứa `acr` hoặc `amr`. Đây là nơi cần cẩn trọng.

### Ánh xạ đúng

Broker có thể phát hành `acr` đích khi:

1. Nó **đã xác minh SAML assertion** theo giao thức.
2. Nhận đúng issuer, tenant, subject và context.
3. Hợp đồng với IdP nguồn định nghĩa **những điều kiện mà context nguồn bảo đảm**.
4. Hợp đồng với RP đích định nghĩa **những điều kiện của ACR đích**.
5. Các tiêu chí đích được thỏa mãn, kể cả độ mới, fallback và kiểm soát vòng đời nếu áp dụng.
6. Broker lưu đủ bằng chứng tham chiếu và phiên bản quy tắc ánh xạ để audit.

### Ánh xạ sai

Ví dụ không an toàn:

```text
IF any SAML AuthnContextClassRef exists:
    issue acr = "urn:example:acr:phishing-resistant"
    issue amr = ["mfa"]
```

Một assertion có `PasswordProtectedTransport` vẫn có `AuthnContextClassRef`, nhưng nó **không chứng minh profile chống phishing**. Broker không được phát hành khẳng định mạnh hơn bằng chứng thật.

Tương tự, nếu IdP nguồn chỉ báo `AuthnContext` tổng hợp, broker **không thể tự điền `amr=["pwd","otp"]`** trừ khi có nguồn tin cậy về những phương pháp đã được sử dụng.

## 17. Đường fallback và recovery quyết định tính trung thực của context

Giả sử profile ACR `PR-MFA` được quảng bá là “bắt buộc phương thức chống phishing”. Nhưng tài khoản có thể được phục hồi bằng một cuộc gọi helpdesk chỉ kiểm tra ngày sinh, rồi ngay lập tức đăng nhập với claim `PR-MFA`.

Khi đó cần hỏi:

- IdP phát hành ACR theo **phương thức xác thực thực sự của lần đăng nhập** hay theo **cấu hình MFA đã bật trong tài khoản**?
- Đường fallback có thể làm giảm mức bảo đảm nhưng **vẫn giữ nguyên tên ACR** không?
- Quy trình recovery có kiểm tra danh tính và cấp lại authenticator tương xứng không?
- Mã dự phòng hoặc SMS có được dùng ở nơi profile chống phishing bắt buộc không?
- Khi thiết bị bị mất/thu hồi, các phiên hiện có được xử lý ra sao?

**Một policy đúng phải định nghĩa điều kiện phát hành context trên từng sự kiện xác thực**, không chỉ theo việc tài khoản “đã đăng ký một khóa bảo mật” từ trước.

Nếu OP cho người dùng đăng nhập bằng mật khẩu + SMS khi lựa chọn profile mạnh, RP phải nhận ra ngữ cảnh đó **không đáp ứng profile chống phishing**, trừ khi có phương thức/tiêu chí khác được chứng minh tương đương theo chính sách.

## 18. Những lỗi suy diễn và hạ cấp thường gặp

| Sai lầm | Hậu quả | Cách phòng |
| --- | --- | --- |
| Tin `amr=["mfa"]` là chắc chắn chống phishing | Chấp nhận cơ chế OTP có thể bị chuyển tiếp | Cần profile chống phishing có định nghĩa và hợp đồng |
| Coi `acr="high"` là chuẩn chung | Giá trị có thể khác nghĩa giữa các issuer | Ánh xạ theo issuer + contract |
| Dùng `iat` thay `auth_time` | Token mới che giấu xác thực cũ | Kiểm mốc xác thực thật |
| Gửi `acr_values` rồi không kiểm kết quả | IdP có thể dùng context khác | Kiểm `acr` thực nhận |
| Gửi `ForceAuthn` rồi tin phiên vừa có MFA mạnh | Có thể chỉ xác thực lại bằng phương thức thấp | Kiểm `AuthnInstant` và `AuthnContext` |
| Đọc `PasswordProtectedTransport` thành MFA | Nâng mức bảo đảm không có bằng chứng | Diễn giải theo SAML profile được thỏa thuận |
| Broker chuyển mọi context SAML thành ACR mạnh | Hạ cấp kiểm soát sau chuyển giao | Ánh xạ có điều kiện, audit, fail closed |
| Chỉ kiểm claim mà không xác minh chữ ký/audience | Token/assertion bị giả mạo hoặc dùng sai đích | Kiểm giao thức trước claim |
| Dùng email làm chủ thể duy nhất | Có thể gắn nhầm tài khoản khác tenant | Liên kết `iss` + `sub` / NameID theo hợp đồng |
| Cho fallback qua SMS cho vai trò bắt buộc PR-MFA | Đường yếu phá chính sách mạnh | Quản trị fallback/recovery tương xứng |
| Chỉ lưu `is_mfa=true` trong RP nhiều giờ | Không đánh giá được độ mới và nguồn | Lưu context có nguồn gốc, thời gian và giới hạn |
| Coi xác thực đủ mạnh là đã có quyền | Lỗ hổng phân quyền | Kiểm quyền nghiệp vụ riêng |

## 19. Ma trận kiểm thử trust contract và step-up

Chỉ thực hiện với **IdP, SP/RP và tài khoản thử nghiệm được cho phép**. Không tìm cách phát hành token giả để đăng nhập dịch vụ của người khác.

| Ca | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| T01 | ID Token đúng chữ ký, issuer, audience và ACR hợp đồng | Được xét tiếp điều kiện phiên/độ mới/phân quyền |
| T02 | ID Token có `acr` mạnh nhưng chữ ký sai | Từ chối |
| T03 | Token hợp lệ nhưng `iss` không được tin | Từ chối |
| T04 | Token dành cho client khác | Từ chối theo audience/luồng |
| T05 | `acr` thiếu, hành động yêu cầu profile cụ thể | Không tự suy; step-up hoặc từ chối |
| T06 | `amr` có `mfa` nhưng `acr` không đạt yêu cầu | Không nâng lên profile yêu cầu chỉ từ `amr` |
| T07 | `acr` đúng nhưng `auth_time` quá cũ | Không cho hành động đòi xác thực mới |
| T08 | `iat` mới nhưng `auth_time` cũ | Không coi là MFA mới |
| T09 | RP gửi `acr_values` yêu cầu mạnh, OP trả ACR thấp | Không cho phép, cần xử lý thiếu mức bảo đảm |
| T10 | IdP phát `amr` khác bộ giá trị RP biết | Không tự gán nghĩa; theo contract |
| T11 | Hai issuer dùng cùng chuỗi `acr` nhưng khác hợp đồng | Chỉ issuer/profile được phê duyệt được chấp nhận |
| T12 | SAML assertion hợp lệ và context được chấp nhận | Được xét tiếp điều kiện thời gian/phân quyền |
| T13 | SAML assertion có `PasswordProtectedTransport` nhưng SP yêu cầu MFA | Không tự chấp nhận là MFA |
| T14 | SAML `AuthnInstant` cũ, `IssueInstant` mới | Không coi là tái xác thực mới |
| T15 | SP yêu cầu `RequestedAuthnContext` nhưng nhận lớp khác | Không suy rằng IdP đã đáp ứng |
| T16 | SAML `ForceAuthn` nhưng IdP không báo context phù hợp | Không cấp quyền hành động nhạy cảm |
| T17 | SAML response sai Audience/Recipient | Từ chối dù AuthnContext trông đúng |
| T18 | SAML assertion bị gửi lại | Từ chối replay theo profile |
| T19 | Federation broker nhận SAML mức thấp nhưng phát OIDC mức cao | Chính sách chuyển đổi phải chặn |
| T20 | Broker không có ánh xạ context nguồn | Không tự tạo ACR hoặc AMR mạnh |
| T21 | Người dùng đăng nhập bằng fallback SMS khi profile PR-MFA bắt buộc | Không phát/không chấp nhận PR-MFA nếu không đạt tiêu chí |
| T22 | Tài khoản bị reset MFA rồi tạo phiên từ recovery yếu | Không tự cho là đã đạt ACR cao |
| T23 | RP phiên vẫn hoạt động sau khi context hết độ mới cho thao tác nhạy cảm | Yêu cầu step-up trước hành động đó |
| T24 | Người dùng đã đạt ACR yêu cầu nhưng không có quyền nghiệp vụ | Từ chối theo phân quyền |
| T25 | Cấu hình hợp đồng đổi phiên bản, token cũ mang context từng được chấp nhận | Xử lý theo chính sách chuyển đổi phiên bản và độ mới |
| T26 | Token có `amr` nhưng không có `acr` | Giải quyết theo yêu cầu contract, không tự nội suy ACR |
| T27 | ID Token đúng nhưng ứng dụng đã đổi sang tài khoản/tenant khác | Không gắn nhầm subject/phiên |
| T28 | IdP trả lỗi không đáp ứng mức yêu cầu | Không âm thầm hạ cấp; có đường hướng dẫn an toàn |

Khi kiểm thử, cần quan sát **yêu cầu gửi đi, token/assertion được xác minh, quyết định mapping, thời điểm xác thực và kết quả phân quyền**. Một thông báo “SSO thành công” chưa chứng minh ứng dụng đã áp dụng trust contract.

## 20. Nhật ký và kiểm toán: ghi bằng chứng, không ghi bí mật

Để điều tra tại sao RP cho phép một hành động, cần lưu được **quyết định chính sách** cùng ngữ cảnh đã được xác minh, nhưng hạn chế dữ liệu cá nhân.

Metadata hữu ích:

- Mã tham chiếu phiên/giao dịch của RP, không cần ghi token nguyên vẹn.
- Issuer/tenant đã xác minh và ID tài khoản nội bộ dạng tham chiếu phù hợp.
- Giá trị context đã nhận **sau khi kiểm tra token/assertion**.
- Profile hợp đồng và phiên bản quy tắc ánh xạ đã sử dụng.
- Mốc xác thực và tuổi xác thực tại lúc ra quyết định.
- Kết quả step-up, yêu cầu profile và lý do chấp nhận/từ chối.
- Mã tham chiếu sự kiện quản trị khi có thay đổi chính sách hoặc ngoại lệ.

Ví dụ audit logic:

```yaml
event: "federated_auth_context_evaluated"
relying_party: "admin-portal"
issuer_ref: "trusted-idp-1"
account_ref: "local-user-042"
requested_profile: "PR-MFA"
received_context: "urn:example:acr:phishing-resistant"
contract_version: "policy-v3"
auth_age_seconds: 95
result: "allowed_after_authorization"
```

Đây là **dữ liệu minh họa**, không phải schema bắt buộc hoặc bằng chứng một IdP thực đã đạt PR-MFA.

**Không lưu** ID Token nguyên vẹn, assertion có thông tin cá nhân không cần thiết, access token, session cookie, OTP, khóa riêng, recovery code hoặc dữ liệu sinh trắc học vào nhật ký rộng quyền. Audit phải có kiểm soát truy cập, thời hạn giữ và phương án xử lý sự cố thích hợp.

## 21. Ba tình huống phân tích

### Tình huống A — MFA có trong `amr`, nhưng không có ACR được hợp đồng công nhận

Ứng dụng quản trị đọc các claim liên quan từ ID Token đã được xác minh:

```json
{
  "amr": ["pwd", "otp", "mfa"],
  "auth_time": 1767262200
}
```

Ứng dụng cần profile chống phishing.

**Phân tích:** `amr` cho biết phương pháp được IdP báo cáo, nhưng không thể suy chắc OTP chống phishing. Nếu hợp đồng yêu cầu `acr` thể hiện profile chống phishing mà token không có, RP **không đủ bằng chứng để cho phép**. Cần yêu cầu step-up phù hợp hoặc từ chối.

### Tình huống B — SAML context có vẻ mạnh nhưng phiên xác thực đã cũ

SP nhận assertion mới phát hành với ngữ cảnh đã được tin cho MFA. Tuy nhiên `AuthnInstant` cho biết xác thực diễn ra nhiều giờ trước, trong khi thao tác yêu cầu một lần xác thực mới.

**Phân tích:** chỉ dựa vào `IssueInstant` hoặc thời gian Response được gửi sẽ gây đánh giá sai. SP phải kiểm `AuthnInstant`, áp dụng giới hạn tuổi và yêu cầu ForceAuthn/RequestedAuthnContext hoặc luồng xác minh mới theo hợp đồng nếu cần.

### Tình huống C — Broker chuyển đổi SAML sang OIDC

IdP đối tác phát SAML với `PasswordProtectedTransport`. Broker dùng luật “có AuthnContext thì phát `acr=phishing-resistant`”.

**Phân tích:** đây là lỗi **nâng mức bảo đảm không có căn cứ**. Broker phải dừng mapping đó và chỉ phát context đích khi hiểu rõ ngữ nghĩa nguồn và đã kiểm đủ điều kiện. RP cũng không được chỉ tin một URI mà không biết issuer và hợp đồng chuyển đổi áp dụng.

## 22. Checklist thiết kế và vận hành

- [ ] RP/SP xác định rõ IdP nào được tin cho từng nhóm tài khoản/tenant.
- [ ] Có **hợp đồng tin cậy** quy định ý nghĩa của từng ACR/AuthnContext và yêu cầu bảo mật tương ứng.
- [ ] `amr` được hiểu là mô tả phương thức; **không đếm số phần tử để xác nhận số yếu tố**.
- [ ] `acr` được ánh xạ theo issuer và profile, không xếp hạng tùy ý dựa trên tên chuỗi.
- [ ] SAML `AuthnContextClassRef` được diễn giải theo đặc tả/hợp đồng, không tự coi là MFA.
- [ ] Yêu cầu `acr_values`/`RequestedAuthnContext` được theo sau bằng **kiểm tra kết quả thực nhận**.
- [ ] Nếu cần xác thực mới, RP/SP kiểm `auth_time`/`AuthnInstant` thay vì `iat`/`IssueInstant`.
- [ ] OIDC ID Token được xác minh đầy đủ: chữ ký, issuer, audience, thời hạn, liên kết giao dịch và subject.
- [ ] SAML assertion/Response được xác minh theo profile: chữ ký, issuer, audience, recipient, thời hạn, InResponseTo và replay.
- [ ] Identity broker không phát ACR hoặc AMR mạnh hơn bằng chứng nguồn đã được xác minh.
- [ ] Fallback, recovery, reset MFA và đường ngoại lệ không làm sai ý nghĩa context đã cam kết.
- [ ] Chính sách thay đổi phiên bản có kiểm thử tương thích và quy tắc xử lý phiên cũ.
- [ ] Hành động rủi ro cao dùng step-up và yêu cầu ngữ cảnh đủ mới.
- [ ] **Phân quyền nghiệp vụ** luôn kiểm tra riêng sau xác thực.
- [ ] Audit ghi được issuer, context, phiên bản contract, thời điểm và kết quả nhưng không chứa token/secret nguyên vẹn.
- [ ] Có kiểm thử claim thiếu, issuer lạ, context thấp, xác thực cũ, ánh xạ broker sai và hạ cấp phương thức.

## 23. Bài tập thực hành và thảo luận

**Bài 1 — Phân loại claim.** Cho một ID Token có `amr=["pwd","otp","mfa"]` và `acr="urn:example:acr:mfa"`. Viết rõ mỗi trường nói điều gì và điều **không thể suy ra** về phishing resistance.

**Bài 2 — Hợp đồng tin cậy.** Xây dựng một bảng gồm ba profile BASE, MFA và PR-MFA cho một RP giả định. Mỗi profile phải có tiêu chí yếu tố, độ mới, fallback/recovery, các IdP được chấp nhận và cách kiểm thử.

**Bài 3 — Phân biệt thời điểm.** Một ID Token được phát hành lúc 15:00 nhưng `auth_time` ghi 09:00. Ứng dụng yêu cầu xác thực trong 10 phút. Kết luận gì và cần yêu cầu OP làm gì?

**Bài 4 — Từ `acr_values` đến kết quả.** RP yêu cầu profile mạnh nhưng OP trả `acr` thấp. Hãy thiết kế cách xử lý để không cho phép thao tác quản trị và không tạo vòng lặp step-up vô hạn.

**Bài 5 — SAML AuthnContext.** Đọc ví dụ `AuthnStatement` ở mục 7. Chỉ ra `AuthnInstant`, `SessionIndex` và `AuthnContextClassRef`. Vì sao không thể gọi `PasswordProtectedTransport` là MFA?

**Bài 6 — RequestedAuthnContext.** Một SP chọn `Comparison="minimum"` nhưng IdP/SP chưa thỏa thuận thứ tự các lớp. Phân tích rủi ro và cách chuyển sang quy tắc có thể kiểm chứng.

**Bài 7 — Broker.** Thiết kế ánh xạ SAML→OIDC bảo đảm một context nguồn không được nâng lên PR-MFA nếu thiếu bằng chứng. Nêu xử lý với context không biết và quy tắc ghi audit.

**Bài 8 — Phân tách phiên.** Người dùng còn phiên ứng dụng A và SSO tại IdP nhưng IdP vừa thu hồi authenticator. Đề xuất nguyên tắc đánh giá lại rủi ro trước khi thực hiện hành động nhạy cảm tại A.

**Bài 9 — Kiểm thử.** Chọn tám ca từ mục 19, nêu input giả định, kết quả validation, quyết định mapping, điều kiện freshness và phản hồi RP/SP mong đợi.

**Bài 10 — Đánh giá recovery.** Một IdP cam kết PR-MFA nhưng cho phép khôi phục qua SMS và luôn trả `acr=PR-MFA`. Hãy nêu các câu hỏi cần hỏi IdP trước khi công nhận hợp đồng.

### Câu hỏi tự đánh giá

1. `amr` và `acr` khác nhau ở câu hỏi mà chúng trả lời như thế nào?
2. Vì sao `amr=["pwd","otp","mfa"]` không chứng minh có ba yếu tố?
3. Vì sao `acr="high"` không có ý nghĩa mức bảo đảm phổ quát?
4. Một RP có thể coi việc gửi `acr_values` là đã thực hiện step-up thành công không?
5. `auth_time` khác `iat` như thế nào?
6. Vai trò của `max_age` khi RP yêu cầu độ mới xác thực là gì?
7. `AuthnContextClassRef` nằm trong cấu trúc nào của SAML?
8. `AuthnInstant` khác `IssueInstant` của SAML như thế nào?
9. `RequestedAuthnContext` và `ForceAuthn` có tự bảo đảm phương thức chống phishing không?
10. Tại sao OIDC `amr` không có ánh xạ tương đương trực tiếp trong SAML core?
11. Khi broker chuyển SAML→OIDC, những bằng chứng nào cần có trước khi phát hành ACR mạnh?
12. Vì sao phải kiểm issuer và audience trước khi đọc `acr` hay `AuthnContext`?
13. Recovery yếu có thể làm sai hợp đồng tin cậy như thế nào?
14. Vì sao phiên ứng dụng RP còn hợp lệ không có nghĩa ngữ cảnh MFA vẫn đủ mới?
15. Một lần xác thực đạt PR-MFA có tự cấp quyền xóa tài nguyên cho người dùng không?

## 24. Ghi nhớ

- **`amr` mô tả phương pháp, `acr` mô tả lớp ngữ cảnh; SAML `AuthnContext` khai báo ngữ cảnh theo cấu trúc SAML.** Không thể đổi tên chúng tùy ý.
- **Giá trị context có nghĩa theo issuer và hợp đồng tin cậy**, không theo cảm giác “mfa”, “high” hoặc “strong” trong một chuỗi.
- **Yêu cầu ACR/AuthnContext chỉ là yêu cầu**; RP/SP phải xác minh context thực nhận và áp dụng chính sách của mình.
- **Độ mới là một thuộc tính riêng.** `auth_time` và SAML `AuthnInstant` không giống thời điểm phát hành token/assertion.
- **Kiểm chứng giao thức đi trước diễn giải ngữ cảnh:** chữ ký, nguồn, đối tượng nhận, hạn, chủ thể và chống phát lại là điều kiện nền tảng.
- **Identity broker không được tạo mức bảo đảm cao hơn bằng chứng nguồn.** Fallback và recovery phải nằm trong định nghĩa profile đáng tin.
- **MFA mạnh không thay thế phân quyền và quản lý phiên.** Đối với hành động nhạy cảm, cần context đủ mạnh, đủ mới và quyền nghiệp vụ hợp lệ.
