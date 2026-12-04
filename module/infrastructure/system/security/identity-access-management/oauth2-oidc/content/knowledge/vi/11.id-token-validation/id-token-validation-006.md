# `auth_time`, `max_age` và thời điểm xác thực

## Mục tiêu bài học

Sau bài học, người học có thể giải thích claim `auth_time` trong ID token, phân biệt thời điểm xác thực với thời điểm phát hành token, yêu cầu độ mới của lần xác thực bằng `max_age`, kiểm tra kết quả theo thời gian và chính sách đồng hồ, đồng thời áp dụng các giá trị này cho phiên đăng nhập và step-up authentication.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## Vì sao cần biết người dùng xác thực lúc nào?

Một ứng dụng có thể duy trì phiên đăng nhập trong nhiều giờ hoặc nhiều ngày. OpenID Provider (OP) cũng có thể giữ phiên SSO riêng để người dùng đăng nhập một lần rồi truy cập nhiều ứng dụng mà không phải nhập lại thông tin xác thực ở mỗi lần chuyển trang.

Phiên còn hoạt động không có nghĩa người dùng vừa xác thực. Ví dụ, người dùng đăng nhập vào cổng tài chính từ buổi sáng, sau đó quay lại vào buổi chiều để thay đổi tài khoản nhận tiền. Ứng dụng có thể vẫn có cookie phiên hợp lệ và OP vẫn có phiên SSO, nhưng lần xác thực ban đầu đã cũ so với mức rủi ro của thao tác mới.

OIDC cung cấp hai thành phần liên quan:

- **`auth_time`** là claim trong ID token, cho biết thời điểm OP xác thực người dùng.
- **`max_age`** là tham số authorization request, cho biết client chấp nhận lần xác thực cũ tối đa bao lâu, tính bằng giây.

Kết hợp hai thành phần này giúp client yêu cầu xác thực gần đây và kiểm tra kết quả thay vì chỉ dựa vào việc phiên ứng dụng hoặc phiên SSO vẫn còn hiệu lực.

## `auth_time` là gì?

`auth_time` là thời điểm người dùng được xác thực tại OpenID Provider. Giá trị này là một **NumericDate**: số giây kể từ Unix Epoch (1970-01-01T00:00:00Z), theo quy ước thời gian của JWT/OIDC.

Ví dụ ID token đã giải mã có thể chứa:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-4821",
  "aud": "finance-portal",
  "iat": 1893452400,
  "exp": 1893456000,
  "auth_time": 1893448800
}
```

Các giá trị thời gian trong ví dụ chỉ minh họa cấu trúc. `auth_time` phải được diễn giải theo issuer đã xác minh; không tin claim này trước khi kiểm tra chữ ký, issuer, audience và các điều kiện xác thực ID token.

`auth_time` trả lời câu hỏi “OP đã xác thực người dùng vào lúc nào?”. Nó không nhất thiết cho biết thời điểm người dùng vừa mở ứng dụng, thời điểm client nhận token hoặc thời điểm cookie phiên được tạo.

## Phân biệt `auth_time`, `iat` và `exp`

Ba claim này biểu diễn ba mốc thời gian khác nhau:

| Claim | Ý nghĩa | Dùng để trả lời |
|---|---|---|
| `auth_time` | Thời điểm OP xác thực người dùng. | Người dùng đã được xác thực lần gần nhất vào lúc nào? |
| `iat` | Thời điểm ID token được phát hành. | Token này được tạo ra lúc nào? |
| `exp` | Thời điểm ID token hết hạn. | Token còn được chấp nhận đến lúc nào? |

Ví dụ: OP xác thực người dùng lúc 08:00, giữ phiên SSO, rồi phát hành ID token mới lúc 14:00 mà không yêu cầu người dùng xác thực lại. Khi đó `iat` có thể là 14:00 trong khi `auth_time` vẫn là 08:00. ID token mới không chứng minh người dùng vừa nhập mật khẩu hoặc hoàn thành một yếu tố xác thực mới.

Vì vậy, không dùng `iat` thay cho `auth_time` để kiểm tra độ mới của xác thực. `exp` cũng không nói gì về thời điểm xác thực; token chưa hết hạn vẫn có thể chứa một lần xác thực quá cũ đối với thao tác nhạy cảm.

## `max_age` yêu cầu điều gì?

`max_age` là tham số tùy chọn trong authorization request OIDC. Giá trị là số giây tối đa kể từ lần xác thực gần nhất mà client chấp nhận.

Ví dụ:

```text
scope=openid profile
max_age=300
```

Yêu cầu này nói với OP rằng client cần lần xác thực không cũ hơn 300 giây (5 phút). Nếu phiên SSO hiện tại đã được xác thực trong khoảng thời gian cho phép, OP có thể tiếp tục mà không yêu cầu người dùng nhập lại. Nếu lần xác thực đã cũ hơn giới hạn, OP phải thực hiện xác thực lại theo yêu cầu OIDC.

Khi authorization request có `max_age`, OP phải đưa claim `auth_time` vào ID token để client có thể kiểm tra thời điểm xác thực. Client cần tự kiểm tra giá trị thực tế trong token đã xác minh; việc gửi `max_age` không thay thế bước kiểm tra này.

### Giá trị thường dùng

| Giá trị | Ý nghĩa thực tế | Ví dụ sử dụng |
|---|---|---|
| `max_age=0` | Yêu cầu xác thực ngay; theo OIDC, tương đương yêu cầu `prompt=login`. | Xác thực lại trước thao tác đặc biệt nhạy cảm. |
| `max_age=300` | Lần xác thực không cũ hơn 5 phút. | Thay đổi thông tin thanh toán hoặc dữ liệu tài chính quan trọng. |
| `max_age=900` | Lần xác thực không cũ hơn 15 phút. | Thao tác quản trị có mức rủi ro trung bình đến cao. |
| `max_age=3600` | Lần xác thực không cũ hơn 1 giờ. | Một số thao tác cần xác thực gần đây nhưng không đòi hỏi tức thời. |

Đây là ví dụ về khoảng thời gian, không phải các ngưỡng bắt buộc hay chuẩn chung cho mọi hệ thống. Tổ chức cần chọn giới hạn theo rủi ro nghiệp vụ, chính sách xác thực và khả năng của provider.

## Luồng yêu cầu và kiểm tra thời điểm xác thực

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client
    participant OP as OpenID Provider
    U->>C: Bắt đầu đăng nhập hoặc thao tác nhạy cảm
    C->>C: Tạo state, nonce và PKCE nếu dùng Authorization Code
    C->>OP: Authorization request có scope=openid và max_age
    OP->>OP: Kiểm tra thời điểm xác thực của phiên SSO
    alt Lần xác thực vẫn trong giới hạn
        OP-->>C: Trả authorization response theo luồng
    else Lần xác thực đã cũ
        OP->>U: Yêu cầu xác thực lại
        U->>OP: Hoàn thành xác thực
        OP-->>C: Trả authorization response theo luồng
    end
    C->>OP: Đổi authorization code tại token endpoint
    OP-->>C: Trả ID token có auth_time
    C->>C: Xác minh ID token và kiểm tra auth_time
    C->>C: Chỉ tiếp tục nếu lần xác thực đáp ứng max_age
```

Các bước phía client:

1. Xác định thao tác cần một lần xác thực gần đây và chọn giới hạn `max_age` theo chính sách.
2. Tạo authorization request OIDC mới, có `scope=openid` và `max_age` phù hợp. Với Authorization Code Flow, tiếp tục dùng `state`, PKCE và `nonce` theo yêu cầu bảo mật.
3. Chuyển user agent đến OP. OP đánh giá phiên SSO và thời điểm xác thực trước đó; nếu quá cũ, OP thực hiện xác thực lại.
4. Nhận authorization response, kiểm tra state và issuer theo giao dịch đang chờ, rồi đổi code lấy token.
5. Xác minh ID token: chữ ký, `iss`, `aud`, `exp`, `iat`, nonce và các điều kiện bắt buộc khác.
6. Đọc `auth_time` từ ID token đã xác minh và kiểm tra tuổi của lần xác thực so với `max_age`.
7. Chỉ cho phép thao tác nếu kết quả đáp ứng chính sách. Nếu thiếu claim, thời gian quá cũ hoặc token không hợp lệ, từ chối thao tác và yêu cầu quy trình xác thực phù hợp.

## Kiểm tra tuổi của lần xác thực

Sau khi xác minh ID token, client có thể tính tuổi của lần xác thực:

```text
authentication_age = current_time - auth_time
```

Trong đó:

- `current_time` là thời gian hiện tại từ đồng hồ hệ thống đã đồng bộ.
- `auth_time` là NumericDate trong ID token đã xác minh.
- `max_age` là giới hạn tính bằng giây được gửi trong authorization request.

Về nguyên tắc, client chấp nhận khi lần xác thực không cũ hơn `max_age`. Trong hệ thống thực tế cần quy định độ lệch đồng hồ cho phép (clock skew) nhỏ và nhất quán:

```text
authentication_age <= max_age + allowed_clock_skew
auth_time <= current_time + allowed_clock_skew
```

`allowed_clock_skew` không có một giá trị cố định phù hợp cho mọi hệ thống. Nên dùng đồng hồ được đồng bộ bằng nguồn thời gian tin cậy, đặt biên sai lệch nhỏ theo môi trường và ghi rõ trong chính sách. Không đặt biên quá rộng vì nó làm giảm ý nghĩa của `max_age`.

Client cũng cần từ chối các giá trị thời gian sai định dạng, không phải số hoặc nằm trong tương lai vượt quá độ lệch cho phép. Nếu `max_age` đã được yêu cầu nhưng ID token không có `auth_time`, client không thể chứng minh điều kiện độ mới; cần từ chối thao tác phụ thuộc điều kiện đó thay vì suy ra từ `iat`.

Ví dụ minh họa:

```text
max_age = 300 giây
allowed_clock_skew = 30 giây
current_time = 14:10:00
auth_time = 14:05:20

authentication_age = 280 giây
giới hạn kiểm tra = 330 giây
kết quả = đạt điều kiện độ mới
```

Nếu `auth_time` là 14:04:00 thì tuổi xác thực là 360 giây, vượt giới hạn ví dụ và thao tác phải bị từ chối hoặc yêu cầu xác thực lại.

## `max_age` khác `prompt` như thế nào?

`max_age` và tham số `prompt` đều ảnh hưởng đến tương tác xác thực nhưng diễn đạt các yêu cầu khác nhau.

| Tham số | Yêu cầu với OP | Khi nào dùng |
|---|---|---|
| `max_age=300` | Chấp nhận phiên đã xác thực trong 5 phút gần nhất; nếu cũ hơn thì phải xác thực lại. | Muốn giới hạn độ cũ của lần xác thực nhưng vẫn cho phép dùng phiên SSO còn đủ mới. |
| `max_age=0` | Yêu cầu xác thực ngay; tương đương `prompt=login`. | Cần một lần xác thực mới cho thao tác nhạy cảm. |
| `prompt=login` | Yêu cầu OP thực hiện tương tác đăng nhập mới. | Chính sách yêu cầu đăng nhập lại, không chỉ kiểm tra tuổi phiên. |
| `prompt=none` | Yêu cầu xử lý không hiển thị giao diện tương tác. | Kiểm tra khả năng hoàn tất bằng phiên hiện có; có thể nhận lỗi nếu cần đăng nhập lại. |

`prompt=login` không cung cấp cho client một con số về tuổi xác thực. Nếu nghiệp vụ cần kiểm tra giới hạn thời gian cụ thể, `max_age` cùng `auth_time` là cách diễn đạt phù hợp hơn. Ngược lại, nếu cần bảo đảm người dùng được đưa qua tương tác đăng nhập mới theo chính sách, `prompt=login` hoặc `max_age=0` có thể được sử dụng.

Không nhầm yêu cầu tương tác mới với mức bảo đảm xác thực. `max_age=0` yêu cầu xác thực ngay, nhưng không tự nói rằng provider phải dùng MFA, passkey hay một phương thức cụ thể.

## `auth_time` không chứng minh phương thức xác thực

`auth_time` chỉ cho biết thời điểm xác thực. Nó không cho biết người dùng đã dùng mật khẩu, passkey, OTP, sinh trắc học hay nhiều yếu tố. Một lần xác thực vừa xảy ra vẫn có thể không đáp ứng chính sách về mức bảo đảm.

Nếu ứng dụng cần yêu cầu phương thức hoặc mức xác thực cụ thể, cần kết hợp với các cơ chế OIDC phù hợp:

- `acr_values` để yêu cầu một Authentication Context Class Reference đã được thống nhất với provider.
- Claim `acr` trong ID token để kiểm tra ngữ cảnh xác thực thực tế.
- Claim `amr` nếu provider cung cấp thông tin về các phương thức xác thực đã dùng.
- Claims request để yêu cầu `auth_time`, `acr` hoặc `amr` trong ID token khi cần.

Các giá trị `acr` và `amr` cần được diễn giải theo tài liệu hoặc hợp đồng với từng provider. Không giả định một chuỗi như `mfa` hay `otp` có cùng ý nghĩa ở mọi hệ thống.

Ví dụ chính sách cho thao tác thay đổi người thụ hưởng có thể yêu cầu đồng thời:

1. `auth_time` không cũ hơn 5 phút.
2. `acr` thuộc một mức bảo đảm đã được tổ chức chấp nhận.
3. Nếu cần, `amr` cho biết phương thức xác thực phù hợp theo quy ước provider.

Khi đó, client phải kiểm tra từng điều kiện trên ID token đã xác minh. Chỉ kiểm tra `auth_time` là chưa đủ để kết luận đã có MFA hoặc step-up thành công.

## Quan hệ giữa `auth_time`, phiên ứng dụng và refresh token

Ứng dụng web thường có phiên cục bộ riêng, còn OP có phiên SSO riêng. Access token và refresh token cũng có vòng đời riêng. Các mốc này không tự động đồng bộ:

| Thành phần | Thể hiện điều gì? | Có tự làm mới `auth_time` không? |
|---|---|---|
| Phiên ứng dụng | Người dùng đang có phiên với client. | Không. Gia hạn cookie hoặc phiên cục bộ không chứng minh người dùng đã xác thực lại tại OP. |
| Phiên SSO tại OP | Trạng thái đăng nhập của người dùng tại provider. | Không nhất thiết. Phiên còn hiệu lực không có nghĩa lần xác thực mới xảy ra. |
| Access token | Quyền gọi resource API trong phạm vi và thời hạn được cấp. | Không. Đổi access token không tự chứng minh có tương tác xác thực mới. |
| Refresh token | Quyền xin access token mới theo grant đã cấp. | Không. Refresh grant không phải một lần xác thực người dùng mới. |
| ID token | Bằng chứng xác thực OIDC và các claim liên quan tại thời điểm phát hành. | Claim `auth_time` vẫn mô tả thời điểm xác thực được OP báo cáo, không phải `iat`. |

Nếu ứng dụng chỉ refresh access token khi token hết hạn, nó không nên cập nhật `auth_time` trong phiên cục bộ thành thời điểm refresh. Khi cần xác thực gần đây cho thao tác mới, ứng dụng phải thực hiện authorization request phù hợp và kiểm tra ID token nhận được.

## Lưu `auth_time` trong phiên ứng dụng

Sau khi xác minh ID token thành công, ứng dụng có thể lưu `auth_time` cùng issuer và subject trong trạng thái phiên cục bộ để áp dụng chính sách cho các yêu cầu tiếp theo. Dữ liệu này chỉ đáng tin khi lấy từ ID token đã xác minh và được gắn với đúng phiên, người dùng và issuer.

Ví dụ trạng thái phiên ở mức khái niệm:

```json
{
  "issuer": "https://identity.example.com",
  "subject": "user-4821",
  "authenticated_at": 1893448800,
  "id_token_issued_at": 1893452400,
  "session_created_at": 1893452405
}
```

Các trường có ý nghĩa khác nhau:

- `authenticated_at` được lấy từ `auth_time` đã xác minh.
- `id_token_issued_at` được lấy từ `iat`.
- `session_created_at` là thời điểm ứng dụng tạo phiên cục bộ.

Không gộp các mốc này thành một trường `last_login` mơ hồ nếu các chính sách bảo mật cần phân biệt chúng. Khi người dùng xác thực lại thành công, cập nhật `authenticated_at` từ ID token mới đã xác minh. Khi chỉ gia hạn phiên hoặc refresh token, không tự cập nhật trường này.

Với hệ thống nhiều thiết bị hoặc nhiều phiên, mỗi phiên có thể có `auth_time` riêng. Đăng xuất một thiết bị hoặc thu hồi phiên không nhất thiết làm thay đổi thời điểm xác thực của phiên khác; cần quản lý trạng thái theo đúng phạm vi session và grant.

## Ví dụ: yêu cầu xác thực lại trước thao tác nhạy cảm

Một cổng tài chính cho phép người dùng xem số dư trong phiên thông thường. Khi người dùng muốn thêm tài khoản nhận tiền mới, chính sách yêu cầu lần xác thực không cũ hơn 5 phút.

1. Người dùng đang có cookie phiên hợp lệ, nhưng phiên được tạo từ buổi sáng.
2. Backend kiểm tra `authenticated_at` của phiên và thấy đã quá 5 phút.
3. Backend bắt đầu Authorization Code Flow OIDC mới với `max_age=300`, đồng thời tạo `state`, PKCE verifier/challenge và `nonce`.
4. OP kiểm tra phiên SSO. Nếu lần xác thực trước quá cũ, OP yêu cầu người dùng xác thực lại.
5. Backend nhận code, kiểm tra callback, đổi code và xác minh ID token.
6. Backend đọc `auth_time`, tính tuổi xác thực và kiểm tra giới hạn 5 phút với clock skew được quy định.
7. Nếu điều kiện đạt, backend cập nhật thời điểm xác thực trong phiên và cho phép người dùng tiếp tục. Nếu không đạt, backend từ chối thao tác và thông báo cần xác thực lại.

Nếu nghiệp vụ còn yêu cầu MFA hoặc một mức assurance cụ thể, backend đồng thời kiểm tra `acr`/`amr` theo hợp đồng provider. `max_age` chỉ đảm bảo độ mới của lần xác thực, không đảm bảo phương thức đã sử dụng.

## Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng `iat` thay cho `auth_time` | Một ID token mới phát hành từ phiên SSO cũ bị hiểu nhầm là người dùng vừa xác thực. | Dùng `auth_time` để kiểm tra độ mới của lần xác thực. |
| Gửi `max_age` nhưng không kiểm tra `auth_time` | Client không xác nhận được OP đã đáp ứng yêu cầu độ mới. | Yêu cầu claim theo OIDC và từ chối nếu thiếu hoặc không hợp lệ. |
| Tin `auth_time` trước khi xác minh chữ ký | Kẻ tấn công có thể tự tạo claim thời gian giả. | Xác minh chữ ký, issuer, audience và thời hạn trước khi dùng claim. |
| Đồng hồ client lệch nhiều | Tính sai tuổi xác thực, có thể chấp nhận phiên cũ hoặc từ chối phiên hợp lệ. | Đồng bộ thời gian, đặt clock skew nhỏ và có quy tắc rõ ràng. |
| Tự cập nhật `auth_time` khi refresh access token | Phiên được coi là mới dù người dùng không xác thực lại. | Chỉ cập nhật từ ID token mới đã xác minh và phản ánh lần xác thực do OP báo cáo. |
| Coi `max_age=0` là yêu cầu MFA | Ứng dụng nhầm độ mới với mức bảo đảm. | Dùng `acr_values`/`acr` và chính sách phương thức phù hợp khi cần assurance. |
| Chấp nhận token thiếu `auth_time` dù đã yêu cầu `max_age` | Không thể chứng minh điều kiện độ mới. | Từ chối thao tác phụ thuộc `max_age` và xử lý theo chính sách. |
| Đặt `max_age` quá rộng cho mọi thao tác | Yêu cầu xác thực mới không phù hợp với mức rủi ro. | Xây dựng ngưỡng theo từng nhóm hành động và mô hình đe dọa. |

## Checklist xác minh thời điểm xác thực

- Authorization request có `scope=openid` và `max_age` đúng theo chính sách không?
- Giao dịch có `state`, PKCE và `nonce` phù hợp với Authorization Code Flow không?
- Callback có được kiểm tra state và issuer trước khi đổi code không?
- ID token có được xác minh chữ ký, `iss`, `aud`, `exp`, `iat` và nonce không?
- Khi dùng `max_age`, ID token có `auth_time` hợp lệ không?
- `auth_time` có phải NumericDate hợp lệ và không nằm trong tương lai vượt quá clock skew không?
- Tuổi xác thực có nằm trong giới hạn `max_age` cộng sai lệch đồng hồ được phép không?
- Ứng dụng có phân biệt `auth_time`, `iat` và thời điểm tạo phiên cục bộ không?
- Refresh token hoặc gia hạn cookie có bị hiểu nhầm là xác thực mới không?
- Nếu cần MFA/mức bảo đảm, ứng dụng có kiểm tra `acr`/`amr` theo hợp đồng provider không?
- Khi điều kiện không đạt, thao tác nhạy cảm có bị từ chối hoặc yêu cầu xác thực lại không?

## Tự kiểm tra

1. `auth_time` khác `iat` và `exp` như thế nào?
2. `max_age=300` yêu cầu điều gì từ OpenID Provider?
3. Vì sao OP phải đưa `auth_time` vào ID token khi authorization request có `max_age`?
4. Client cần kiểm tra `auth_time` như thế nào và vì sao phải xét clock skew?
5. `max_age=0` liên hệ thế nào với `prompt=login`?
6. Vì sao refresh access token hoặc gia hạn cookie phiên không làm mới `auth_time`?
7. `auth_time` có chứng minh người dùng đã dùng MFA hay không? Cần kiểm tra thêm những claim nào?
8. Hãy thiết kế một chính sách xác thực gần đây cho thao tác thay đổi thông tin thanh toán.

Khi dùng OIDC cho các thao tác có rủi ro khác nhau, hãy đặt giới hạn độ mới phù hợp bằng `max_age`, xác minh `auth_time` từ ID token đã xác minh và giữ riêng thời điểm xác thực với thời điểm phát hành token hoặc tạo phiên ứng dụng. Nếu chính sách còn yêu cầu một phương thức hay mức bảo đảm cụ thể, kiểm tra thêm `acr`/`amr`; không suy diễn mức xác thực chỉ từ việc lần đăng nhập vừa diễn ra.
