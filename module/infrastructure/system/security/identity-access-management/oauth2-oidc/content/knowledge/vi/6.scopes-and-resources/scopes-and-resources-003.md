# Scope `openid`, `profile`, `email` và `offline_access`

## Mục tiêu bài học

Sau bài học, người học có thể giải thích scope là gì trong OAuth 2.0 và OIDC; phân biệt ý nghĩa của `openid`, `profile`, `email` và `offline_access`; xác định những claim có thể được yêu cầu hoặc trả về; hiểu consent và quyền tối thiểu; đồng thời biết cách xử lý an toàn khi provider không cấp đủ scope hoặc claim mà ứng dụng mong đợi.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module tập trung vào bảo mật định danh và quản lý quyền truy cập: phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, cùng các biện pháp phòng vệ cho ứng dụng web, mobile và dịch vụ. Nội dung ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc ngôn ngữ lập trình hoặc framework.

## Scope biểu diễn điều gì?

Trong OAuth 2.0, **scope** là các giá trị phân tách bằng dấu cách trong tham số `scope` của authorization request hoặc token request. Scope mô tả quyền mà client yêu cầu đối với tài nguyên hoặc hành động. Authorization server quyết định quyền nào được cấp dựa trên đăng ký client, consent, chính sách và khả năng của hệ thống.

Scope là tên quyền do giao thức hoặc provider định nghĩa; nó không tự động là một danh sách claim, cũng không phải token. Ví dụ `calendar.read` có thể là scope riêng của một API lịch, còn `openid` và `profile` là các scope được OIDC định nghĩa. Resource server phải kiểm tra access token và quyền được cấp trước khi trả dữ liệu.

Scope thường được truyền trong authorization request:

```http
GET /authorize?response_type=code
    &client_id=calendar-web
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
    &scope=openid%20profile%20email%20calendar.read
    &state=RANDOM_STATE
    &nonce=RANDOM_NONCE
    &code_challenge=PKCE_CHALLENGE
    &code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

Ví dụ này yêu cầu OIDC bằng `openid`, thông tin hồ sơ bằng `profile`, địa chỉ email bằng `email`, và quyền đọc lịch do API định nghĩa bằng `calendar.read`. Tên miền và giá trị trong ví dụ chỉ mang tính minh họa. Client không nên yêu cầu tất cả scope chỉ vì provider hỗ trợ chúng.

Scope thường được phân biệt chữ hoa/chữ thường và được phân tách bằng một hoặc nhiều dấu cách theo cú pháp của giao thức. Client nên dùng chính xác tên scope mà provider hoặc API công bố. Một scope được yêu cầu không đồng nghĩa chắc chắn được cấp; server có thể từ chối yêu cầu, yêu cầu consent, hoặc cấp một tập quyền nhỏ hơn theo chính sách.

## Scope `openid`: yêu cầu xác thực OIDC

`openid` là scope đặc biệt và bắt buộc trong một yêu cầu xác thực OIDC. Khi authorization request chứa scope này, client đang yêu cầu thực hiện một luồng OpenID Connect, trong đó authorization server hoạt động như OpenID Provider (OP) và có thể phát hành ID token sau khi xác thực người dùng.

Nếu không có `openid`, một authorization request thông thường vẫn có thể là OAuth 2.0 để xin quyền truy cập API, nhưng không phải là yêu cầu xác thực OIDC. Vì vậy, `openid` là dấu hiệu phân biệt mục đích xác thực OIDC với việc chỉ xin quyền ủy quyền.

ID token chứa các claim xác thực theo OIDC, trong đó `iss` xác định issuer, `sub` định danh chủ thể tại issuer, `aud` cho biết client nhận token, và các claim thời gian như `exp` và `iat`. Client phải xác minh chữ ký và các claim bắt buộc theo OIDC trước khi sử dụng ID token. Chỉ thấy scope `openid` trong request hoặc response không thay thế việc xác minh ID token.

`sub` là định danh người dùng trong phạm vi issuer. Ứng dụng nên dùng cặp issuer và subject để xác định tài khoản bên ngoài, thay vì dựa vào địa chỉ email hoặc tên hiển thị có thể thay đổi. Với một số cấu hình provider, subject có thể là pairwise subject, tức giá trị khác nhau giữa các client nhằm hạn chế việc liên kết hoạt động của cùng người dùng giữa nhiều ứng dụng.

## Scope `profile`: yêu cầu các claim hồ sơ

Scope `profile` trong OIDC yêu cầu quyền truy cập các claim hồ sơ tiêu chuẩn của người dùng. Những claim thường gặp gồm:

| Claim | Ý nghĩa |
|---|---|
| `name` | Tên đầy đủ hiển thị của người dùng. |
| `given_name` | Tên gọi. |
| `family_name` | Họ. |
| `middle_name` | Tên đệm. |
| `nickname` | Tên thân mật hoặc biệt danh. |
| `preferred_username` | Tên người dùng ưu tiên để hiển thị. |
| `profile` | URL trang hồ sơ. |
| `picture` | URL ảnh đại diện. |
| `website` | URL trang web của người dùng. |
| `gender` | Giới tính nếu provider có và người dùng cho phép chia sẻ. |
| `birthdate` | Ngày sinh hoặc một phần ngày sinh theo định dạng OIDC. |
| `zoneinfo` | Múi giờ. |
| `locale` | Ngôn ngữ và vùng ưu tiên. |
| `updated_at` | Thời điểm thông tin hồ sơ được cập nhật. |

`profile` không có nghĩa client chắc chắn nhận mọi claim trong bảng. Provider có thể không có dữ liệu, người dùng có thể chưa cung cấp hoặc không đồng ý chia sẻ, và chính sách của provider có thể giới hạn một số trường. Client phải xử lý trường hợp claim vắng mặt mà không coi đó là lỗi xác thực nếu claim không bắt buộc.

Các claim hồ sơ thường ít nhạy cảm hơn mật khẩu nhưng vẫn là dữ liệu cá nhân. Ứng dụng nên chỉ yêu cầu và lưu những trường cần cho chức năng cụ thể, giải thích mục đích sử dụng và tuân thủ chính sách lưu giữ dữ liệu.

## Scope `email`: yêu cầu địa chỉ email và trạng thái xác minh

Scope `email` trong OIDC yêu cầu quyền truy cập các claim email:

| Claim | Ý nghĩa |
|---|---|
| `email` | Địa chỉ email của người dùng. |
| `email_verified` | Boolean cho biết provider đã xác minh quyền kiểm soát địa chỉ email theo quy trình của họ hay chưa. |

Không được suy luận `email_verified=true` chỉ từ việc claim `email` tồn tại. Ứng dụng cần đọc giá trị boolean và áp dụng chính sách phù hợp. Ngay cả khi `email_verified` là `true`, ứng dụng vẫn cần cân nhắc độ tin cậy của issuer, cách provider xác minh email và yêu cầu của nghiệp vụ. Địa chỉ email có thể thay đổi hoặc được tái sử dụng; không nên dùng email làm định danh tài khoản bền vững thay cho cặp `iss` và `sub`.

Ví dụ phản hồi UserInfo có thể chứa:

```json
{
  "sub": "user-83f1",
  "email": "linh@example.net",
  "email_verified": true
}
```

Đây chỉ là dữ liệu minh họa. Client cần gọi UserInfo bằng access token có quyền phù hợp và xác nhận `sub` trong phản hồi khớp với `sub` của ID token đã xác minh. Không được dùng một phản hồi UserInfo không liên kết với phiên OIDC hiện tại để ghi đè danh tính người dùng.

## Scope `offline_access`: yêu cầu khả năng truy cập khi người dùng vắng mặt

`offline_access` là scope OIDC dùng để yêu cầu quyền truy cập ngoại tuyến, thường gắn với việc authorization server cấp refresh token để client có thể nhận access token mới khi người dùng không tương tác trực tiếp.

Scope này không phải quyền truy cập một loại dữ liệu cụ thể. Nó liên quan đến khả năng tiếp tục truy cập tài nguyên sau khi phiên tương tác ban đầu kết thúc hoặc người dùng không có mặt. Vì refresh token có thể cho phép lấy access token mới trong thời gian dài, việc cấp `offline_access` làm tăng trách nhiệm bảo vệ token và quản lý vòng đời grant.

Một số điểm cần hiểu rõ:

- Client yêu cầu `offline_access` trong authorization request OIDC khi cần truy cập kéo dài.
- OpenID Provider có thể yêu cầu consent rõ ràng hoặc áp dụng điều kiện khác theo OIDC và chính sách của họ. Trong một số trường hợp, provider yêu cầu `prompt=consent` để đảm bảo người dùng được hỏi về quyền này.
- Yêu cầu scope không đảm bảo provider sẽ cấp refresh token. Quyết định còn phụ thuộc loại client, grant, consent, chính sách và cấu hình provider.
- Refresh token chỉ tiếp tục grant đã được cấp. Nó không cho phép client tự mở rộng scope hoặc tự động xác thực người dùng mới.
- Provider có thể giới hạn thời hạn tuyệt đối, thời hạn không hoạt động, rotation, sender constraint hoặc thu hồi refresh token.

Ví dụ yêu cầu OIDC truy cập ngoại tuyến:

```text
scope=openid profile email offline_access
```

Nếu ứng dụng chỉ cần hiển thị thông tin người dùng ngay trong phiên đăng nhập, có thể không cần `offline_access`. Chỉ yêu cầu scope này khi có một tính năng rõ ràng cần tiếp tục truy cập sau khi người dùng rời khỏi ứng dụng, chẳng hạn đồng bộ lịch theo lịch trình mà người dùng đã chấp thuận.

## Scope và claim không phải một khái niệm

Scope là quyền hoặc nhóm quyền mà client yêu cầu; claim là một thuộc tính dữ liệu về chủ thể hoặc phiên xác thực. Quan hệ giữa scope và claim được OIDC định nghĩa cho các scope chuẩn, nhưng scope không phải một cam kết rằng mọi claim tương ứng sẽ luôn có trong ID token hoặc UserInfo.

| Scope được yêu cầu | Claim liên quan theo OIDC | Điều cần nhớ |
|---|---|---|
| `openid` | `iss`, `sub`, `aud`, `exp`, `iat` và các claim xác thực khác theo ngữ cảnh | Xác lập yêu cầu OIDC; client phải xác minh ID token. |
| `profile` | `name`, `given_name`, `family_name`, `picture`, `locale` và các claim hồ sơ chuẩn khác | Claim có thể thiếu nếu provider không có hoặc không chia sẻ dữ liệu. |
| `email` | `email`, `email_verified` | Đọc trạng thái xác minh riêng; không dùng email thay định danh `iss` + `sub`. |
| `offline_access` | Không đại diện cho một claim hồ sơ cụ thể | Yêu cầu khả năng truy cập ngoại tuyến, thường liên quan refresh token; không đảm bảo token sẽ được cấp. |

Các scope tùy chỉnh như `calendar.read`, `files.write` hoặc `orders.view` thường được resource server hoặc provider định nghĩa. Chúng biểu diễn quyền truy cập API, không phải các claim OIDC chuẩn. Tên và cách thể hiện quyền cụ thể phụ thuộc API.

## Claim được trả ở đâu?

Trong OIDC, claim có thể xuất hiện trong ID token hoặc được lấy từ UserInfo endpoint. Vị trí phụ thuộc provider và yêu cầu của client. Không nên giả định mọi claim được yêu cầu sẽ luôn nằm trong ID token.

- **ID token:** dành cho client để xác minh kết quả xác thực và nhận các claim được phát hành trong token. Client phải xác minh chữ ký, issuer, audience, thời hạn, nonce và các kiểm tra liên quan trước khi dùng claim.
- **UserInfo endpoint:** resource của OIDC trả thông tin người dùng khi client gọi bằng access token có quyền phù hợp. Client cần kiểm tra phản hồi và so khớp `sub` với ID token đã xác minh.
- **Access token:** dùng để gọi resource server. Nó không phải tài liệu hồ sơ người dùng và có thể là opaque token. Không giải mã access token rồi mặc định các claim trong đó là nguồn xác thực danh tính cho client.

Ví dụ ID token đã giải mã để minh họa cấu trúc claim:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-83f1",
  "aud": "calendar-web",
  "exp": 1893456000,
  "iat": 1893452400,
  "nonce": "NONCE_FROM_LOGIN_REQUEST",
  "name": "Nguyễn Minh Linh",
  "email": "linh@example.net",
  "email_verified": true
}
```

Đây không phải token hợp lệ để sử dụng. Việc đọc payload JSON không xác minh chữ ký. Client phải dùng thư viện hoặc quy trình xác minh JOSE/OIDC đáng tin cậy, khóa của issuer tin cậy và các quy tắc kiểm tra claim trước khi chấp nhận.

## Consent: người dùng quyết định chia sẻ dữ liệu nào

Consent là quyết định của người dùng cho phép client nhận quyền truy cập. Khi yêu cầu `profile`, `email` hoặc `offline_access`, ứng dụng cần giải thích rõ vì sao cần dữ liệu hoặc khả năng đó. Giao diện consent của provider có thể hiển thị tên ứng dụng, quyền được yêu cầu và cách người dùng chấp thuận hoặc từ chối.

Consent không phải là sự cho phép vô hạn. Ứng dụng phải tuân thủ các scope được cấp thực tế và không tự suy ra rằng người dùng đã đồng ý với những quyền không xuất hiện trong grant. Provider cũng có thể có consent đã lưu từ trước hoặc chính sách không hiển thị màn hình ở mọi lần đăng nhập; điều này không làm thay đổi trách nhiệm của client trong việc yêu cầu quyền tối thiểu.

Nếu ứng dụng cần một scope mới, client thường phải khởi tạo authorization request mới để người dùng xem và cấp quyền theo chính sách. Không dùng refresh token để thêm quyền mới. Khi người dùng thu hồi consent hoặc ngắt kết nối ứng dụng, client cần dừng sử dụng token liên quan, xóa token đã lưu và gọi revocation endpoint nếu provider hỗ trợ.

## Nguyên tắc quyền tối thiểu và bảo vệ quyền riêng tư

Mỗi scope được yêu cầu nên gắn với một chức năng cụ thể. Ví dụ:

| Chức năng | Scope có thể cần | Scope nên tránh nếu không có nhu cầu |
|---|---|---|
| Hiển thị tên người dùng sau đăng nhập | `openid profile` | `email` nếu ứng dụng không cần email. |
| Hiển thị email liên hệ | `openid email` | `offline_access` nếu không cần truy cập dài hạn. |
| Đồng bộ lịch khi người dùng không mở ứng dụng | `openid` cùng scope API lịch cần thiết; `offline_access` nếu provider yêu cầu và người dùng chấp thuận | Scope ghi/sửa lịch nếu chỉ cần đọc. |
| Gọi API dữ liệu theo lịch chạy nền | Scope API hẹp và cơ chế grant phù hợp; `offline_access` khi là quyền được ủy quyền từ người dùng | Các scope hồ sơ không liên quan như `profile` hoặc `email`. |

Một số thực hành tốt:

- Yêu cầu ít scope nhất đủ để hoàn thành chức năng hiện tại.
- Chỉ yêu cầu `profile` hoặc `email` khi ứng dụng thật sự cần các claim tương ứng.
- Chỉ yêu cầu `offline_access` khi có tác vụ ngoại tuyến rõ ràng và người dùng hiểu ứng dụng sẽ tiếp tục truy cập khi họ không tương tác.
- Giải thích mục đích thu thập dữ liệu, thời gian lưu và cách ngắt kết nối.
- Không yêu cầu lại scope đã được cấp nếu không cần thiết; tránh làm người dùng quen với việc chấp thuận các quyền quá rộng.
- Xử lý claim thiếu hoặc `email_verified=false` theo nghiệp vụ; không tự điền giá trị giả hoặc coi thiếu dữ liệu là xác thực thành công.
- Không lưu claim cá nhân lâu hơn thời gian cần thiết và giới hạn quyền truy cập nội bộ vào dữ liệu đó.

## Ví dụ: ứng dụng quản lý lịch

Một ứng dụng quản lý lịch muốn hỗ trợ ba chức năng: đăng nhập người dùng, hiển thị tên và email, và đồng bộ lịch khi ứng dụng đóng.

Ở bước đầu, ứng dụng có thể yêu cầu:

```text
scope=openid profile email calendar.read offline_access
```

Người dùng đăng nhập tại OpenID Provider và xem consent. Nếu đồng ý, provider có thể phát hành ID token, access token và refresh token theo chính sách. Ứng dụng xác minh ID token để xác nhận phiên OIDC; đọc claim `name`, `email` nếu được phát hành; dùng access token có scope API lịch để gọi resource server; giữ refresh token an toàn để xin access token mới khi cần đồng bộ nền.

Nếu provider không trả `email`, ứng dụng không được tự suy ra email từ tên đăng nhập hoặc một nguồn không xác minh. Nếu `email_verified` là `false`, ứng dụng cần hiển thị trạng thái phù hợp hoặc yêu cầu quy trình xác minh riêng trước khi dùng email cho nghiệp vụ nhạy cảm. Nếu provider không cấp refresh token, ứng dụng không được giả định có thể tiếp tục đồng bộ nền; cần yêu cầu người dùng đăng nhập lại khi cần hoặc thông báo rõ tính năng bị giới hạn.

Nếu sau này ứng dụng chỉ còn cần hiển thị tên, nó nên dừng yêu cầu `email` và `offline_access` trong các lần cấp quyền mới khi không còn cần thiết. Khi người dùng ngắt kết nối, ứng dụng thu hồi token nếu hỗ trợ và xóa dữ liệu/token theo chính sách đã công bố.

## Những hiểu lầm thường gặp

**“Có `openid` nghĩa là đã nhận được mọi thông tin người dùng.”** Không đúng. `openid` xác lập yêu cầu OIDC và kết quả xác thực. Các claim hồ sơ có thể cần scope riêng và vẫn có thể vắng mặt.

**“Yêu cầu `profile` bảo đảm có tên, ảnh và ngày sinh.”** Không đúng. Provider chỉ trả những claim có sẵn và được phép chia sẻ theo chính sách. Client cần xử lý dữ liệu thiếu.

**“Có `email` thì địa chỉ email chắc chắn đã xác minh.”** Không đúng. Phải kiểm tra `email_verified` và chính sách xác minh của provider. Email cũng không phải định danh bền vững thay cho `iss` và `sub`.

**“`offline_access` là scope để truy cập API mà không cần access token.”** Không đúng. Scope này yêu cầu khả năng truy cập ngoại tuyến, thường liên quan refresh token. Client vẫn cần access token hợp lệ khi gọi resource API.

**“Người dùng đã đồng ý một lần thì ứng dụng có thể yêu cầu thêm quyền sau này.”** Không đúng. Quyền mới cần được cấp theo luồng authorization và consent phù hợp; refresh token không mở rộng grant.

**“Scope yêu cầu luôn bằng scope được cấp.”** Không đúng. Authorization server có thể từ chối hoặc cấp ít quyền hơn. Client phải kiểm tra phạm vi thực tế và không gọi chức năng vượt quá quyền đã cấp.

## Tự kiểm tra

1. Vì sao `openid` là scope bắt buộc khi client muốn thực hiện xác thực OIDC?
2. `profile` và `email` yêu cầu những nhóm claim nào? Vì sao client không thể giả định mọi claim đều có mặt?
3. `email` và `email_verified` khác nhau như thế nào? Vì sao email không nên thay `iss` và `sub` làm định danh tài khoản?
4. `offline_access` có ý nghĩa gì và vì sao yêu cầu scope này không đảm bảo refresh token sẽ được cấp?
5. Scope khác claim ở điểm nào? Access token, ID token và UserInfo được dùng ra sao?
6. Nếu provider cấp ít scope hơn yêu cầu, client nên điều chỉnh trải nghiệm và quyền truy cập như thế nào?
7. Hãy chọn scope tối thiểu cho ứng dụng chỉ đăng nhập và hiển thị tên người dùng, không cần email hay đồng bộ nền.

Khi xây dựng authorization request, hãy liên kết từng scope với một nhu cầu cụ thể, giải thích nhu cầu đó cho người dùng và chỉ sử dụng dữ liệu được provider thực sự cấp. Xác minh ID token và UserInfo theo đúng quy tắc OIDC, kiểm tra quyền thực tế trước khi gọi API, và xem `offline_access` như một cam kết bảo vệ refresh token cùng khả năng thu hồi quyền trong suốt vòng đời ứng dụng.
