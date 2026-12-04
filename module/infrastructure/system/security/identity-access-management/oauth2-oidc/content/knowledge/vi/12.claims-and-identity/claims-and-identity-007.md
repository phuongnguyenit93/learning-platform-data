# Thông tin xác thực mạnh khác thông tin hồ sơ

Trong OpenID Connect (OIDC), client thường nhận được nhiều claim về người dùng như `sub`, `name`, `email`, `email_verified`, `phone_number`, `phone_number_verified`, `auth_time`, `acr` và `amr`. Những claim này không cùng biểu thị một loại bằng chứng. Một số mô tả hồ sơ hoặc thuộc tính liên hệ; một số cho biết provider đã xác thực người dùng bằng phương thức nào, vào thời điểm nào hoặc theo mức bảo đảm nào. Vì vậy, **thông tin xác thực mạnh khác thông tin hồ sơ**.

Tên, ảnh đại diện, email hay số điện thoại có thể giúp hiển thị và liên hệ với người dùng, nhưng tự chúng không chứng minh người dùng vừa kiểm soát một authenticator mạnh. Ngược lại, việc người dùng vừa hoàn tất xác thực đa yếu tố hoặc xác thực chống phishing không tự động chứng minh tên pháp lý, địa chỉ hay chức danh của họ là chính xác. Hai nhóm thông tin trả lời hai câu hỏi khác nhau và cần được xử lý theo mục đích riêng.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, cần phân biệt rõ kết quả xác thực, thuộc tính hồ sơ, xác minh thuộc tính và mức bảo đảm danh tính. Điều này giúp client không biến một claim hồ sơ thành bằng chứng đăng nhập, không suy diễn quyền từ email hoặc số điện thoại, và chỉ yêu cầu bước xác thực tăng cường khi hành động thực sự cần. Các nguyên tắc áp dụng chung cho web, SPA, mobile và dịch vụ, không phụ thuộc Java, Spring hay framework cụ thể.

## Phân biệt bốn khái niệm nền tảng

Các khái niệm dưới đây thường bị gộp thành một khi thiết kế đăng nhập:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Xác thực (authentication)** | Người đang tương tác có chứng minh được quyền kiểm soát authenticator gắn với tài khoản hay không? | Nhập mật khẩu, dùng passkey, xác nhận bằng khóa bảo mật, hoàn tất MFA. |
| **Thông tin hồ sơ (profile information)** | Người dùng được mô tả bằng những thuộc tính nào? | Tên hiển thị, ảnh đại diện, ngôn ngữ, múi giờ, email liên hệ. |
| **Xác minh thuộc tính (attribute verification)** | Provider đã kiểm tra thuộc tính cụ thể theo quy trình nào chưa? | `email_verified=true` hoặc `phone_number_verified=true` theo quy tắc của provider. |
| **Đảm bảo danh tính (identity assurance / proofing)** | Tổ chức đã xác minh một người ngoài đời hoặc danh tính pháp lý đến mức nào? | Đối chiếu giấy tờ, xác minh từ xa, kiểm tra dữ liệu có thẩm quyền theo quy trình được xác định. |

Xác thực thường xảy ra mỗi lần người dùng đăng nhập hoặc thực hiện bước xác thực lại. Xác minh thuộc tính có thể xảy ra một lần hoặc được lặp lại khi thông tin thay đổi. Identity proofing có thể diễn ra khi mở tài khoản hoặc nâng cấp mức tin cậy. Các quy trình này có thể liên quan nhưng không thay thế lẫn nhau.

Ví dụ, một người dùng đăng nhập thành công bằng passkey. Điều đó cung cấp bằng chứng mạnh rằng họ kiểm soát authenticator đã đăng ký cho tài khoản. Nó không tự chứng minh người đó có tên pháp lý giống `name` trong hồ sơ, sở hữu doanh nghiệp được ghi trong `organization` hoặc đang giữ chức vụ được khai báo. Những thuộc tính đó cần nguồn xác minh và chính sách riêng.

## Thông tin xác thực mạnh là gì?

Authenticator là phương tiện hoặc bí mật mà người dùng kiểm soát để chứng minh danh tính tài khoản trong một giao dịch xác thực. Mức độ mạnh phụ thuộc vào cách authenticator được tạo, đăng ký, bảo vệ, sử dụng và phục hồi; không chỉ phụ thuộc vào tên gọi của phương thức.

Các nhóm yếu tố xác thực phổ biến:

- **Yếu tố biết (something you know):** mật khẩu, PIN hoặc bí mật ghi nhớ.
- **Yếu tố có (something you have):** thiết bị, khóa bảo mật, smart card hoặc authenticator tạo mã.
- **Yếu tố là (something you are):** đặc điểm sinh trắc học như vân tay hoặc khuôn mặt, thường được thiết bị dùng để mở khóa authenticator cục bộ.

MFA yêu cầu bằng chứng từ ít nhất hai yếu tố độc lập theo chính sách. Hai bước cùng dựa vào mật khẩu, chẳng hạn mật khẩu và câu hỏi bảo mật, không tạo thành hai yếu tố độc lập. Tương tự, việc nhập PIN để mở khóa passkey trên cùng thiết bị không nhất thiết có nghĩa ứng dụng đã nhận hai yếu tố riêng biệt; cách provider phân loại phương thức cần được xác định theo profile xác thực.

Một số phương thức thường có mức bảo vệ cao hơn khi được triển khai đúng:

| Phương thức | Đặc điểm và giới hạn |
| --- | --- |
| Mật khẩu đơn | Dễ triển khai nhưng có nguy cơ phishing, credential stuffing, tái sử dụng và lộ qua breach. |
| Mật khẩu + TOTP | Thêm yếu tố sở hữu authenticator tạo mã theo thời gian; vẫn có thể bị phishing hoặc relay mã trong thời gian hiệu lực. |
| Push approval | Thuận tiện nhưng có nguy cơ push fatigue, nhầm lẫn yêu cầu hoặc chấp thuận ngoài ý muốn; cần number matching và thông tin ngữ cảnh nếu hỗ trợ. |
| Khóa bảo mật FIDO2/WebAuthn | Có thể cung cấp xác thực chống phishing nhờ ràng buộc thông tin xác thực với origin/RP ID; mức bảo đảm còn phụ thuộc cách đăng ký, xác thực và phục hồi. |
| Passkey | Dựa trên mật mã khóa công khai, có thể đồng bộ giữa thiết bị hoặc gắn với thiết bị tùy loại; cần hiểu chính sách đồng bộ, khôi phục và bảo vệ tài khoản nền tảng. |
| Smart card hoặc chứng thư | Có thể cung cấp xác thực mật mã mạnh; cần quản lý vòng đời khóa, thiết bị, PIN, chứng thư và thu hồi. |

Không nên gắn nhãn “mạnh” chỉ dựa trên tên phương thức. Ví dụ, TOTP tốt hơn mật khẩu đơn trong nhiều bối cảnh nhưng vẫn có thể bị phishing; passkey có khả năng chống phishing nhưng quy trình phục hồi tài khoản yếu có thể làm giảm mức bảo đảm tổng thể. Chính sách cần xem xét cả enrollment, authenticator binding, recovery, thiết bị và session.

## Thông tin hồ sơ không phải bằng chứng xác thực

Thông tin hồ sơ được dùng để cá nhân hóa trải nghiệm, liên hệ hoặc hiển thị danh tính. Các trường như `name`, `preferred_username`, `picture`, `locale`, `zoneinfo`, `profile`, `website` và `updated_at` mô tả thuộc tính của tài khoản. Chúng không cho biết người dùng vừa đăng nhập bằng mật khẩu, passkey hay MFA.

Một số ví dụ về suy luận sai:

- `email` có giá trị không chứng minh người dùng hiện đang kiểm soát hộp thư đó.
- `email_verified=true` cho biết provider đánh dấu email đã được xác minh theo quy trình của provider; nó không chứng minh người dùng đã dùng MFA trong lần đăng nhập hiện tại.
- `phone_number_verified=true` không chứng minh số điện thoại là định danh pháp lý hoặc không thể bị chuyển SIM, chiếm quyền hay tái cấp cho người khác.
- `name` hoặc `preferred_username` không chứng minh tên pháp lý, danh tính dân sự hoặc quyền đại diện một tổ chức.
- `picture` và `website` không phải bằng chứng sở hữu tài khoản, thương hiệu hoặc website nếu chưa có quy trình kiểm chứng riêng.
- Một claim `role` do provider tùy biến phát hành không nên được tin như quyền nghiệp vụ nếu không có hợp đồng, nguồn dữ liệu và policy rõ ràng.

Chữ ký hợp lệ trên ID token chứng minh rằng token được ký bởi khóa tương ứng và nội dung không bị thay đổi kể từ khi ký. Nó không biến mọi thuộc tính hồ sơ thành sự thật độc lập đã được kiểm chứng bởi bên thứ ba. Client cần hiểu issuer đang khẳng định điều gì, dựa trên quy trình nào và claim đó có phù hợp với mục đích sử dụng không.

## Các claim OIDC cần đọc đúng ngữ nghĩa

OIDC Core định nghĩa các claim chuẩn, nhưng không phải mọi claim đều xuất hiện trong mọi ID token. Một số claim được trả khi client yêu cầu scope tương ứng, một số xuất hiện theo điều kiện hoặc chính sách provider.

| Claim | Nhóm thông tin | Ý nghĩa và giới hạn |
| --- | --- | --- |
| `iss` | Nguồn phát hành | Issuer phát hành ID token. Client xác minh giá trị này với issuer tin cậy. |
| `sub` | Định danh subject | Định danh ổn định trong phạm vi issuer theo quy tắc OIDC; không tự mang ý nghĩa tên pháp lý. |
| `aud` | Đối tượng nhận | Client ID được phép nhận ID token; không phải thuộc tính hồ sơ hoặc quyền API. |
| `auth_time` | Sự kiện xác thực | Thời điểm người dùng được xác thực; dùng để đánh giá độ mới khi policy yêu cầu. |
| `acr` | Ngữ cảnh/mức xác thực | Mức hoặc lớp xác thực theo quy ước/profile của provider và bên tích hợp. Cần thống nhất ý nghĩa trước khi dùng cho quyết định nhạy cảm. |
| `amr` | Phương thức xác thực | Danh sách phương thức được provider ghi nhận cho giao dịch, theo ngữ nghĩa và profile được áp dụng. |
| `name` | Hồ sơ | Tên hiển thị được provider cung cấp; không mặc nhiên là tên pháp lý đã xác minh. |
| `preferred_username` | Hồ sơ | Tên người dùng thân thiện; có thể thay đổi và không nên dùng làm khóa định danh duy nhất. |
| `email` | Liên hệ | Địa chỉ email được provider cung cấp; có thể thay đổi hoặc chưa xác minh. |
| `email_verified` | Xác minh thuộc tính | Boolean cho biết provider đã xác minh email theo quy trình của mình; không biểu thị MFA hay identity proofing. |
| `phone_number` | Liên hệ | Số điện thoại được provider cung cấp theo định dạng quy định; có thể thay đổi. |
| `phone_number_verified` | Xác minh thuộc tính | Cho biết provider đã xác minh quyền kiểm soát số điện thoại theo quy trình của mình; không bảo đảm quyền sở hữu lâu dài. |
| `updated_at` | Hồ sơ | Thời điểm thông tin hồ sơ được cập nhật; không phải thời điểm xác thực. |
| `birthdate`, `address`, `gender` | Hồ sơ | Thuộc tính cá nhân; nguồn và mức xác minh phụ thuộc provider. |

### `auth_time`: lần xác thực diễn ra khi nào?

`auth_time` biểu thị thời điểm người dùng được xác thực. Nó giúp client phân biệt một phiên SSO được tái sử dụng với một lần xác thực mới. Ví dụ, người dùng đăng nhập vào provider vào buổi sáng; nhiều giờ sau họ mở một ứng dụng khác và provider dùng phiên SSO còn hiệu lực để hoàn tất authorization request. Token mới có thể được cấp mà người dùng không nhập lại authenticator.

Nếu client cần xác thực gần thời điểm thực hiện hành động, nó có thể yêu cầu `max_age` trong authorization request. Khi provider hỗ trợ và yêu cầu được đáp ứng, client kiểm tra `auth_time` trong ID token để xác nhận lần xác thực đủ mới. Không nên suy ra rằng token vừa được phát hành đồng nghĩa người dùng vừa xác thực; thời điểm phát hành token (`iat`) và thời điểm xác thực (`auth_time`) là hai khái niệm khác nhau.

### `acr`: mức/ngữ cảnh xác thực

`acr` là Authentication Context Class Reference. Giá trị của nó chỉ có ý nghĩa khi client và provider hiểu cùng một profile hoặc quy ước. Một chuỗi như `urn:example:loa:2` không tự mang một mức bảo đảm phổ quát nếu không có tài liệu định nghĩa các yêu cầu enrollment, yếu tố, chống phishing, phục hồi và thời hạn phiên.

Client có thể gửi `acr_values` để yêu cầu một hoặc nhiều ngữ cảnh xác thực. Đây là yêu cầu, không phải bằng chứng rằng provider đã đáp ứng. Sau token exchange, client cần kiểm tra `acr` thực tế theo policy. Nếu provider trả giá trị thấp hơn hoặc không trả claim cần thiết, ứng dụng phải từ chối hành động nhạy cảm hoặc yêu cầu bước xác thực khác.

### `amr`: phương thức nào đã được sử dụng?

`amr` là Authentication Methods References. Provider có thể phát hành các giá trị như `pwd`, `otp`, `mfa` hoặc giá trị riêng theo profile. Tuy nhiên, không nên giả định mọi provider dùng cùng bộ giá trị hoặc cùng cách phân loại. Ví dụ, một provider có thể dùng `otp` cho TOTP, trong khi provider khác dùng nó cho một loại mã khác.

Nếu ứng dụng cần quyết định dựa trên `amr`, hai bên phải thống nhất ý nghĩa, độ tin cậy, thời điểm và điều kiện phát hành. Không nên chỉ kiểm tra xem mảng `amr` có chứa chuỗi `mfa` rồi kết luận chắc chắn đã đạt mức xác thực chống phishing hoặc một mức bảo đảm cụ thể.

## `email_verified` không đồng nghĩa với xác thực mạnh

Scope OIDC `email` có thể yêu cầu claim email và `email_verified`. Khi `email_verified` là `true`, provider khẳng định email đã được xác minh theo quy trình của họ. Cách xác minh có thể bao gồm gửi liên kết hoặc mã đến hộp thư và yêu cầu người dùng xác nhận.

Điều đó thường hữu ích để:

- Biết địa chỉ email đã vượt qua quy trình xác minh của provider tại một thời điểm.
- Gửi thông báo hoặc liên kết khôi phục theo policy phù hợp.
- Hỗ trợ quy trình liên kết tài khoản nếu có kiểm tra bổ sung và quy tắc chống chiếm đoạt.

Nhưng không thể suy ra rằng:

- Người dùng đã sử dụng MFA trong lần đăng nhập hiện tại.
- Email thuộc một cá nhân pháp lý cụ thể hoặc đại diện cho một tổ chức.
- Hộp thư vẫn nằm dưới quyền kiểm soát của cùng người dùng mãi mãi.
- Email là khóa định danh bất biến hoặc có thể dùng tự động để hợp nhất tài khoản.
- Người dùng có quyền truy cập một API, tenant hoặc hồ sơ chỉ vì email thuộc domain công ty.

Email có thể bị thay đổi, bị tái cấp, bị chiếm quyền hoặc được dùng chung. Nếu email được dùng làm yếu tố khôi phục tài khoản, quy trình recovery cần đánh giá rủi ro và không được hạ thấp mức xác thực cho hành động nhạy cảm.

## Xác minh thuộc tính và identity proofing

Xác minh thuộc tính trả lời một câu hỏi cụ thể về một dữ liệu: email đã được xác nhận chưa, số điện thoại có được kiểm soát theo quy trình không, địa chỉ có được kiểm tra hay không. Identity proofing rộng hơn: tổ chức kiểm tra một người có phải người mà họ tuyên bố hay không, có thể dựa vào giấy tờ, nguồn dữ liệu có thẩm quyền, đối chiếu sinh trắc học hoặc xác minh trực tiếp/từ xa.

Không có một claim OIDC chuẩn duy nhất chứng minh toàn bộ quy trình identity proofing cho mọi nhà cung cấp. Một số hệ thống phát hành claim tùy biến hoặc dùng `acr` để biểu thị profile proofing. Khi tích hợp, cần biết:

1. Thuộc tính nào đã được xác minh: email, số điện thoại, địa chỉ, ngày sinh hay danh tính pháp lý.
2. Ai thực hiện xác minh: OpenID Provider, tổ chức chủ quản, bên thứ ba hay nguồn dữ liệu có thẩm quyền.
3. Phương pháp và thời điểm xác minh: xác nhận email, kiểm tra giấy tờ, đối chiếu trực tiếp hay kiểm tra dữ liệu.
4. Mức bảo đảm và giới hạn: có thể bị giả mạo, thay đổi, hết hạn hoặc cần xác minh lại trong trường hợp nào.
5. Claim nào biểu diễn kết quả và cách client xác minh nguồn, issuer, audience, thời hạn và ngữ nghĩa.

Nếu nghiệp vụ cần xác minh danh tính pháp lý hoặc tư cách đại diện, không nên dựa vào `name`, `email_verified` hay `phone_number_verified` đơn lẻ. Hãy dùng quy trình proofing và bằng chứng được phê duyệt cho mục đích đó.

## Tách biệt độ mạnh xác thực với độ tin cậy hồ sơ

Có thể hình dung hệ thống duy trì hai trục đánh giá độc lập:

<table>
  <thead>
    <tr><th></th><th>Hồ sơ chưa xác minh</th><th>Hồ sơ đã xác minh theo quy trình</th></tr>
  </thead>
  <tbody>
    <tr><th>Xác thực cơ bản</th><td>Đăng nhập bằng mật khẩu, hồ sơ tự khai</td><td>Đăng nhập cơ bản, email hoặc thuộc tính đã xác minh trước đó</td></tr>
    <tr><th>Xác thực mạnh</th><td>Passkey/MFA nhưng thông tin hồ sơ chưa được proofing</td><td>Passkey/MFA và thuộc tính/danh tính đã được xác minh riêng</td></tr>
  </tbody>
</table>

Ví dụ, một tài khoản có thể có xác thực mạnh nhưng hồ sơ chưa được proofing; phù hợp để truy cập dịch vụ cá nhân thông thường nhưng chưa đủ cho giao dịch yêu cầu danh tính pháp lý. Ngược lại, một người có hồ sơ đã được xác minh tại thời điểm mở tài khoản nhưng đang dùng phiên SSO cũ không có nghĩa hành động chuyển tiền lớn đã được xác thực gần đây.

Mô hình hai trục tránh hai sai lầm: dùng thông tin hồ sơ để nâng mức xác thực, hoặc dùng việc xác thực mạnh để khẳng định mọi dữ liệu hồ sơ đều chính xác.

## Yêu cầu xác thực tăng cường theo rủi ro

Ứng dụng không nhất thiết yêu cầu mức xác thực cao nhất cho mọi thao tác. Có thể phân loại hành động theo tác động và yêu cầu bằng chứng tương ứng:

| Hành động | Bằng chứng có thể cần | Lý do |
| --- | --- | --- |
| Xem tên và ảnh đại diện | Phiên đăng nhập hợp lệ theo policy thông thường | Rủi ro thấp, không thay đổi dữ liệu quan trọng. |
| Đổi email liên hệ | Xác thực lại hoặc xác minh email mới qua kênh liên hệ | Thay đổi thông tin có thể ảnh hưởng recovery và thông báo. |
| Thay đổi số điện thoại khôi phục | Xác thực mạnh, xác minh số mới và có thể có thời gian chờ | Giảm nguy cơ chiếm tài khoản qua thay đổi recovery channel. |
| Xem dữ liệu tài chính nhạy cảm | Phiên đủ mới, mức xác thực phù hợp và policy quyền truy cập | Giảm rủi ro phiên cũ bị lạm dụng. |
| Chuyển tiền hoặc thay đổi người thụ hưởng | Xác thực tăng cường, kiểm tra giao dịch và policy chống gian lận | Hành động có tác động tài chính lớn. |
| Cấp quyền quản trị | Xác thực mạnh, proofing/approval theo vai trò và quy trình kiểm soát | Quyền có phạm vi ảnh hưởng rộng. |

OIDC cung cấp một số tham số để yêu cầu xác thực theo ngữ cảnh, ví dụ `max_age`, `prompt` và `acr_values`. Client phải kiểm tra kết quả trong ID token, đặc biệt `auth_time` và `acr` nếu policy yêu cầu. Việc gửi yêu cầu không chứng minh provider đã đáp ứng.

Ví dụ authorization request rút gọn:

```http
GET /authorize?
  response_type=code&
  client_id=payments-portal&
  scope=openid%20profile&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  state=OPAQUE_RANDOM_STATE&
  nonce=OPAQUE_RANDOM_NONCE&
  max_age=300&
  acr_values=urn%3Aexample%3Aloa%3Astrong
```

`max_age=300` yêu cầu provider xác thực người dùng trong khoảng thời gian được chỉ định theo quy tắc OIDC. `acr_values` yêu cầu ngữ cảnh xác thực theo định nghĩa riêng của profile minh họa. Client phải xác minh `auth_time` và `acr` thực tế, không chỉ dựa vào việc request được gửi thành công.

## Không suy ra quyền truy cập từ claim hồ sơ

OIDC xác thực người dùng và cung cấp claim. OAuth 2.0 cấp quyền truy cập tài nguyên theo grant, scope, audience và policy. Claim hồ sơ không phải authorization policy.

Ví dụ, người dùng có:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-82a1",
  "aud": "staff-portal",
  "email": "admin@example.com",
  "email_verified": true,
  "name": "Lan Nguyen"
}
```

Không thể kết luận người dùng là quản trị viên chỉ vì email có tiền tố `admin` hoặc thuộc domain `example.com`. API phải xác minh access token dành cho API và kiểm tra role/entitlement từ nguồn phân quyền đáng tin cậy. Nếu role được đưa vào claim tùy biến, cần xác định issuer có thẩm quyền phát hành, thời hạn, cách cập nhật và audience nào được phép sử dụng.

Tương tự, `phone_number_verified=true` không tự cấp quyền đổi số dư hoặc xác nhận giao dịch. Một thuộc tính liên hệ đã xác minh không thay thế scope, quyền trên tài nguyên hoặc bước phê duyệt nghiệp vụ.

## Bảo vệ danh tính và dữ liệu hồ sơ

Thông tin hồ sơ có thể chứa dữ liệu cá nhân. Client chỉ nên yêu cầu và lưu những claim cần thiết cho mục đích đã xác định.

- Yêu cầu scope tối thiểu; không yêu cầu `profile`, `email`, `address` hoặc `phone` nếu tính năng không cần.
- Phân biệt claim trong ID token với dữ liệu lấy từ UserInfo endpoint; UserInfo response phải có `sub` khớp ID token đã xác minh.
- Xác minh chữ ký, issuer, audience, thời hạn và nonce của ID token trước khi tin claim.
- Không coi claim hồ sơ là dữ liệu bất biến; có thể cần cập nhật lại từ nguồn có thẩm quyền và xử lý thay đổi thuộc tính.
- Không ghi email, số điện thoại, địa chỉ hoặc toàn bộ token vào log nếu không có nhu cầu và cơ chế bảo vệ phù hợp.
- Không dùng `email` làm khóa liên kết tài khoản duy nhất; ưu tiên cặp `(iss, sub)` theo OIDC.
- Giới hạn người và dịch vụ có thể đọc thuộc tính nhạy cảm; áp dụng thời hạn lưu trữ và quy trình xóa phù hợp.
- Khi provider thay đổi claim hoặc ngữ nghĩa, cập nhật mapping theo phiên bản và kiểm thử trước khi dùng cho quyết định bảo mật.

## Ví dụ thực tế: đổi thông tin hồ sơ và chuyển tiền

Một ứng dụng ngân hàng số dùng OIDC để đăng nhập. Người dùng có ID token chứa `email_verified=true`, `phone_number_verified=true` và `auth_time` từ vài giờ trước. Người dùng muốn đổi số điện thoại nhận thông báo và chuyển một khoản tiền lớn.

**Đổi số điện thoại:** ứng dụng không coi số cũ đã xác minh là bằng chứng rằng người dùng hiện vẫn kiểm soát số đó. Nó yêu cầu xác thực lại theo policy, xác minh số mới bằng quy trình riêng, áp dụng thời gian chờ hoặc thông báo cho kênh cũ nếu rủi ro cao. Sau khi hoàn tất, hệ thống cập nhật hồ sơ và trạng thái xác minh số mới.

**Chuyển tiền:** ứng dụng đánh giá độ mới của lần xác thực bằng `auth_time` và mức xác thực thực tế theo `acr`/`amr` đã thống nhất với provider. Nếu phiên quá cũ hoặc không đạt policy, ứng dụng yêu cầu step-up authentication. Sau đó API vẫn kiểm tra access token, audience, scope, giới hạn giao dịch, quyền tài khoản và cơ chế chống gian lận. Việc email/số điện thoại đã xác minh không thay thế những kiểm tra này.

```mermaid
flowchart TD
    A[Người dùng gửi yêu cầu nhạy cảm] --> B[Kiểm tra phiên và ID token đã xác minh]
    B --> C[Đánh giá auth_time và acr/amr theo profile]
    C --> D{Đạt mức và độ mới?}
    D -- Không --> E[Yêu cầu step-up authentication]
    E --> F[Kiểm tra kết quả xác thực mới]
    D -- Có --> F
    F --> G[API xác minh access token, audience và scope]
    G --> H[Kiểm tra quyền tài nguyên và policy nghiệp vụ]
    H --> I{Được phép?}
    I -- Có --> J[Thực hiện hành động]
    I -- Không --> K[Từ chối và ghi nhận sự kiện an toàn]
```

## Các tình huống dễ nhầm lẫn

| Tình huống | Kết luận đúng |
| --- | --- |
| Người dùng có `email_verified=true` | Provider xác nhận email theo quy trình của họ; không chứng minh MFA hoặc danh tính pháp lý. |
| Người dùng có `phone_number_verified=true` | Số điện thoại đã được provider xác minh theo quy trình; không bảo đảm quyền kiểm soát lâu dài hoặc mức xác thực mạnh. |
| ID token có `amr` chứa `pwd` | Provider ghi nhận phương thức mật khẩu theo ngữ nghĩa đã định nghĩa; không phải MFA. |
| ID token có `amr` chứa `mfa` | Chỉ có thể diễn giải theo profile/provider đã thống nhất; không tự động chứng minh xác thực chống phishing. |
| ID token có `acr` | Đọc giá trị theo profile; không suy ra mức bảo đảm từ tên hoặc số thứ tự không có tài liệu. |
| `iat` mới nhưng `auth_time` cũ | Token vừa được phát hành nhưng lần xác thực người dùng có thể đã diễn ra trước đó. |
| Tên và email khớp hồ sơ nội bộ | Đây là tín hiệu đối chiếu, không tự nó chứng minh quyền kiểm soát tài khoản hoặc danh tính pháp lý. |
| Người dùng vừa dùng passkey | Có bằng chứng xác thực dựa trên authenticator; không chứng minh mọi thuộc tính hồ sơ đã được xác minh. |
| Người dùng đã được proofing trước đây | Hồ sơ có thể có mức bảo đảm proofing, nhưng hành động hiện tại vẫn cần phiên và xác thực đủ mới theo policy. |

## Những lỗi thiết kế thường gặp

- **Coi email đã xác minh là xác thực mạnh.** `email_verified` nói về thuộc tính email, không nói về MFA hoặc phương thức đăng nhập hiện tại.
- **Coi số điện thoại đã xác minh là định danh pháp lý.** Quyền kiểm soát số điện thoại có thể thay đổi và không chứng minh danh tính ngoài đời.
- **Dùng tên hoặc username làm khóa tài khoản.** Những thuộc tính này có thể thay đổi hoặc trùng; dùng `(iss, sub)` để liên kết danh tính OIDC.
- **Coi `iat` là thời điểm người dùng xác thực.** `iat` là thời điểm token phát hành; dùng `auth_time` khi cần độ mới của xác thực.
- **Tin `acr`/`amr` mà không có profile chung.** Giá trị phụ thuộc provider; cần thống nhất ý nghĩa và mức bảo đảm trước khi dùng cho policy.
- **Coi gửi `acr_values` là đã đạt step-up.** Đây chỉ là yêu cầu; phải kiểm tra kết quả trong token và từ chối hành động nếu không đạt.
- **Suy ra role từ email hoặc domain.** Phân quyền phải dựa trên nguồn role/entitlement đáng tin cậy và policy API.
- **Dùng xác thực mạnh thay cho identity proofing.** Passkey/MFA chứng minh quyền kiểm soát authenticator, không tự xác minh tên pháp lý hoặc tư cách đại diện.
- **Dùng identity proofing cũ thay cho xác thực mới.** Hồ sơ đã proofing không chứng minh người đang thao tác hiện tại là chủ tài khoản nếu phiên bị chiếm quyền.
- **Yêu cầu và lưu quá nhiều claim.** Chỉ thu thập thuộc tính cần thiết, có mục đích và thời hạn lưu phù hợp.

Khi thiết kế OIDC, hãy xác định rõ claim nào mô tả hồ sơ, claim nào xác nhận thuộc tính đã được kiểm tra, claim nào phản ánh sự kiện và ngữ cảnh xác thực, và quy trình nào chứng minh danh tính ngoài đời. Dùng `auth_time`, `acr` và `amr` theo profile đã thống nhất để đánh giá xác thực; dùng claim hồ sơ đúng mục đích; và để API quyết định quyền dựa trên access token cùng policy tài nguyên. Sự tách biệt này giúp hệ thống tránh suy diễn quá mức từ dữ liệu hồ sơ và áp dụng đúng mức bảo đảm cho từng hành động.
