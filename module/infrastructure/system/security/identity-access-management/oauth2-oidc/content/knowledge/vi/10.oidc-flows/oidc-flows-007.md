# Yêu cầu claims và thuộc tính xác thực

## Mục tiêu bài học

Sau bài học, người học có thể phân biệt scope với claim trong OpenID Connect (OIDC), yêu cầu các claim cụ thể bằng tham số `claims`, xác định claim nên được trả trong ID token hay UserInfo, và yêu cầu mức độ hoặc độ mới của lần xác thực bằng `acr_values`, `max_age` cùng các tham số liên quan. Người học cũng biết cách kiểm tra `auth_time`, `acr`, `amr` và xử lý an toàn khi OpenID Provider không đáp ứng yêu cầu.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## Scope, claim và thuộc tính xác thực

Trong OIDC, **claim** là một thông tin được phát biểu về người dùng hoặc sự kiện xác thực. Ví dụ: `name` là tên hiển thị, `email` là địa chỉ email, `email_verified` cho biết trạng thái xác minh email, `auth_time` cho biết thời điểm người dùng được xác thực, còn `acr` mô tả ngữ cảnh xác thực.

**Scope** là nhóm quyền hoặc nhóm claim mà client yêu cầu. Các scope chuẩn như `profile` và `email` giúp yêu cầu nhóm claim phổ biến. Khi cần chỉ định chính xác claim nào cần xuất hiện và claim đó quan trọng đến mức nào, OIDC cung cấp tham số `claims` trong authorization request.

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Scope | Client muốn yêu cầu nhóm quyền hoặc nhóm claim nào? | `openid profile email` |
| Claim | Thông tin cụ thể nào được phát biểu? | `name`, `email_verified`, `auth_time`, `acr` |
| Claims request | Client muốn những claim cụ thể nào, ở đâu và có mức độ cần thiết ra sao? | Yêu cầu `email_verified` trong UserInfo và `auth_time` trong ID token. |
| Authentication context | Người dùng đã được xác thực trong điều kiện hoặc mức bảo đảm nào? | `acr` nhận diện lớp/ngữ cảnh xác thực do provider định nghĩa. |

Scope `openid` kích hoạt một yêu cầu xác thực OIDC. Nó không có nghĩa client tự động nhận mọi thông tin hồ sơ. Scope `profile` và `email` yêu cầu các nhóm claim chuẩn, nhưng provider chỉ trả các claim có sẵn và được phép chia sẻ. Claims request cho phép client diễn đạt nhu cầu chi tiết hơn; nó vẫn không cấp quyền vượt quá chính sách, consent hoặc khả năng của provider.

## Tham số `claims` trong authorization request

OIDC định nghĩa tham số `claims` để client yêu cầu các claim cụ thể. Giá trị của tham số này là một đối tượng JSON, thường có hai phần:

- `userinfo`: các claim client muốn lấy từ UserInfo endpoint.
- `id_token`: các claim client muốn nhận trực tiếp trong ID token.

Ví dụ JSON sau được trình bày ở dạng đã giải mã để dễ đọc:

```json
{
  "userinfo": {
    "given_name": { "essential": true },
    "email": { "essential": true },
    "email_verified": { "essential": true, "value": true },
    "picture": null
  },
  "id_token": {
    "auth_time": { "essential": true },
    "acr": {
      "essential": true,
      "values": ["urn:example:assurance:strong"]
    },
    "amr": null
  }
}
```

Ý nghĩa trong ví dụ:

- Client yêu cầu `given_name` và `email` trong UserInfo, đồng thời đánh dấu chúng là thiết yếu cho chức năng.
- Client yêu cầu `email_verified` có giá trị `true`; đây là ràng buộc giá trị, không chỉ là yêu cầu có claim.
- `picture: null` yêu cầu claim ảnh đại diện mà không đặt thêm ràng buộc.
- Client yêu cầu `auth_time` trong ID token để biết thời điểm xác thực.
- Client đề nghị một giá trị `acr` cụ thể và đánh dấu nó là thiết yếu.
- Client cũng yêu cầu claim `amr` nếu provider có thể cung cấp.

Trong authorization request thực tế, JSON được mã hóa để truyền thành giá trị của tham số `claims`. Nếu request dài hoặc có dữ liệu nhạy cảm, có thể dùng Request Object hoặc Pushed Authorization Requests (PAR) khi provider hỗ trợ, thay vì đặt một JSON dài trong URL. Dù dùng cách truyền nào, client vẫn cần kiểm tra issuer, state, PKCE và các điều kiện giao thức khác.

### Các thuộc tính trong một claim request

| Thuộc tính | Ý nghĩa |
|---|---|
| `essential` | Boolean cho biết claim được xem là thiết yếu đối với yêu cầu. `true` báo cho provider rằng client cần claim này để hoàn tất chức năng; đây không phải quyền ép provider tiết lộ dữ liệu. |
| `value` | Yêu cầu claim có một giá trị cụ thể. |
| `values` | Yêu cầu claim có một trong các giá trị nằm trong danh sách. |
| `null` | Yêu cầu claim mà không đặt thêm thuộc tính ràng buộc. |

Ví dụ, `email_verified: { "value": true }` diễn đạt rằng client chỉ muốn nhận claim email đã xác minh. `acr: { "values": ["level-a", "level-b"] }` diễn đạt các ngữ cảnh xác thực được chấp nhận theo thứ tự hoặc quy tắc lựa chọn của provider. Các giá trị `acr` phải được thống nhất theo hợp đồng với provider; không tự giả định tên hoặc cấp độ có ý nghĩa chung giữa mọi hệ thống.

Thuộc tính `essential` là một tín hiệu về mức độ cần thiết của claim. Provider vẫn quyết định theo khả năng, chính sách và quy tắc OIDC. Nếu claim thiết yếu không thể cung cấp, provider có thể không hoàn tất yêu cầu hoặc xử lý theo chính sách được công bố. Client phải kiểm tra kết quả thực tế; không được giả định rằng đặt `essential: true` sẽ làm claim xuất hiện.

## Claim được trả trong ID token hay UserInfo?

Client có thể yêu cầu claim trong `id_token` hoặc `userinfo` tùy mục đích và nhu cầu sử dụng.

| Nơi trả claim | Mục đích | Cách client sử dụng |
|---|---|---|
| ID token | Mang thông tin xác thực và các claim được provider phát hành trực tiếp trong token. | Xác minh chữ ký, issuer, audience, thời hạn, nonce và các claim bắt buộc trước khi dùng. |
| UserInfo endpoint | Cung cấp claim về người dùng qua một endpoint được bảo vệ bằng access token. | Gọi bằng access token phù hợp; xác nhận `sub` trong phản hồi khớp với `sub` trong ID token đã xác minh. |

Không nên yêu cầu tất cả claim trong ID token chỉ vì tiện đọc. ID token được thiết kế cho client để xác minh kết quả xác thực; UserInfo phù hợp với các thuộc tính hồ sơ có thể cần truy xuất riêng. Ngược lại, nếu ứng dụng cần `auth_time` để đánh giá độ mới của lần xác thực, client cần bảo đảm claim đó có mặt trong ID token theo yêu cầu OIDC.

Ví dụ UserInfo response:

```json
{
  "sub": "user-7d29",
  "given_name": "Minh",
  "email": "minh@example.net",
  "email_verified": true
}
```

`sub` là định danh chủ thể tại issuer. Client phải so khớp `sub` của UserInfo với `sub` trong ID token đã xác minh. Nếu hai giá trị không khớp, không gộp dữ liệu UserInfo vào tài khoản đang đăng nhập.

Claim vắng mặt không nhất thiết có nghĩa xác thực thất bại. Provider có thể không có dữ liệu, không hỗ trợ claim, hoặc không được phép chia sẻ claim đó. Client phải phân biệt claim bắt buộc cho nghiệp vụ với claim chỉ dùng để làm phong phú giao diện.

## Các thuộc tính xác thực quan trọng

OIDC có một số claim giúp client đánh giá bối cảnh của lần xác thực. Các claim này bổ sung thông tin cho danh tính người dùng, nhưng cần được hiểu theo định nghĩa và hợp đồng của provider.

### `auth_time`: thời điểm người dùng được xác thực

`auth_time` là thời điểm người dùng được xác thực, biểu diễn bằng số giây kể từ Unix Epoch. Nó mô tả thời điểm xác thực tại OpenID Provider, không phải thời điểm ID token được phát hành.

Phân biệt:

- `auth_time`: thời điểm thực hiện xác thực người dùng.
- `iat`: thời điểm token được phát hành.
- `exp`: thời điểm token hết hạn.

Một ID token có thể vừa được phát hành nhưng dựa trên phiên đăng nhập đã được xác thực từ nhiều giờ trước. Vì vậy, không dùng `iat` thay cho `auth_time` khi cần kiểm tra người dùng vừa xác thực gần đây.

Nếu client gửi `max_age` trong authorization request, OpenID Provider phải đưa `auth_time` vào ID token theo OIDC Core. Client có thể so sánh thời gian hiện tại với `auth_time` để xác định lần xác thực có còn đủ mới cho nghiệp vụ hay không, có xét độ lệch đồng hồ hợp lý.

### `acr`: Authentication Context Class Reference

`acr` mô tả lớp hoặc ngữ cảnh xác thực mà provider áp dụng. Giá trị thường là một chuỗi định danh theo quy ước của provider hoặc một khuôn khổ bảo đảm đã thống nhất.

Ví dụ minh họa:

```json
{
  "acr": "urn:example:assurance:strong"
}
```

Không có một bộ giá trị `acr` phổ quát mà mọi provider đều hiểu giống nhau. Một provider có thể dùng URI hoặc chuỗi riêng để biểu thị xác thực bằng nhiều yếu tố, passkey, xác minh danh tính hoặc mức bảo đảm khác. Ứng dụng phải biết chính xác ý nghĩa của giá trị thông qua tài liệu hoặc thỏa thuận với provider.

Khi một chức năng nhạy cảm yêu cầu mức bảo đảm cụ thể, client nên yêu cầu `acr_values` hoặc claim `acr` theo cấu hình đã thống nhất, sau đó kiểm tra `acr` thực tế trong ID token. Nếu provider không trả giá trị đáp ứng chính sách, ứng dụng không được tự suy diễn rằng lần xác thực đã đủ mạnh.

### `amr`: Authentication Methods References

`amr` là mảng các chuỗi tham chiếu đến phương thức xác thực đã được sử dụng. Ví dụ minh họa:

```json
{
  "amr": ["pwd", "otp"]
}
```

Ví dụ này có thể biểu thị mật khẩu và mã dùng một lần, nhưng cách diễn giải chính xác phụ thuộc giá trị mà provider sử dụng. Không giả định các nhãn như `otp`, `mfa`, `hwk` hoặc `fpt` luôn được mọi provider triển khai giống nhau. `amr` cho biết phương thức được báo cáo; nó không tự chứng minh mức bảo đảm hoặc chất lượng của quy trình xác thực.

Nếu ứng dụng cần bảo đảm nhiều yếu tố hoặc một phương thức cụ thể, hãy xác định tiêu chí dựa trên tài liệu provider và kiểm tra `acr`/`amr` tương ứng. Không chỉ tìm một chuỗi có vẻ giống “mfa” rồi chấp nhận mà không xác minh ý nghĩa.

## Yêu cầu mức độ xác thực bằng `acr_values`

`acr_values` là tham số authorization request dùng để yêu cầu một hoặc nhiều Authentication Context Class Reference. Các giá trị thường được phân tách bằng dấu cách. Client có thể đưa các giá trị theo thứ tự ưu tiên; OpenID Provider xử lý theo khả năng và chính sách của mình.

Ví dụ:

```text
acr_values=urn:example:assurance:strong urn:example:assurance:standard
```

Yêu cầu này đề nghị provider dùng một trong các ngữ cảnh xác thực được liệt kê. Nó không phải scope và không cấp quyền truy cập API. Nó mô tả điều kiện xác thực mà client mong muốn cho phiên OIDC.

Sau khi nhận ID token, client cần kiểm tra claim `acr` thực tế. Chỉ gửi `acr_values` mà không kiểm tra kết quả là chưa đủ. Nếu yêu cầu mức xác thực là điều kiện bảo mật bắt buộc, client phải từ chối thao tác nhạy cảm khi `acr` không có, không hợp lệ hoặc không đáp ứng chính sách đã thống nhất.

## Yêu cầu lần xác thực mới bằng `max_age`

`max_age` là tham số authorization request quy định khoảng thời gian tối đa tính bằng giây kể từ lần xác thực gần nhất mà client chấp nhận. Nếu thời gian kể từ `auth_time` vượt quá giới hạn, OpenID Provider phải thực hiện xác thực lại theo OIDC.

Ví dụ:

```text
max_age=300
```

Client yêu cầu lần xác thực không cũ hơn 300 giây. Khi nhận ID token, client kiểm tra `auth_time` và tính tuổi của lần xác thực:

```text
authentication_age = current_time - auth_time
```

Nếu tuổi xác thực vượt quá giới hạn cho phép, client không nên coi phiên đáp ứng yêu cầu nhạy cảm. Cần xét độ lệch đồng hồ hợp lý, xác minh token trước khi dùng claim và dùng thời gian từ nguồn đồng hồ đáng tin cậy.

`max_age` khác `prompt=login`:

- `max_age` đặt giới hạn độ cũ của lần xác thực. Provider có thể không yêu cầu người dùng nhập lại nếu lần xác thực hiện tại vẫn nằm trong giới hạn.
- `prompt=login` yêu cầu provider thực hiện tương tác đăng nhập mới, bất kể có phiên SSO đang tồn tại.

Nếu yêu cầu có `max_age`, ID token phải chứa `auth_time` để client kiểm tra điều kiện đó.

## Các tham số liên quan đến trải nghiệm xác thực

Một số tham số authorization request có thể ảnh hưởng đến cách provider tương tác với người dùng:

| Tham số | Mục đích | Giới hạn cần nhớ |
|---|---|---|
| `prompt=login` | Yêu cầu provider thực hiện đăng nhập lại. | Không thay thế việc kiểm tra `auth_time`, `acr` hoặc xác minh ID token. |
| `prompt=none` | Yêu cầu hoàn tất mà không hiển thị giao diện tương tác. | Nếu cần đăng nhập, consent hoặc chọn tài khoản, provider có thể trả lỗi như `login_required`, `consent_required` hoặc `interaction_required`. |
| `prompt=consent` | Yêu cầu hiển thị giao diện consent theo chính sách provider. | Không bảo đảm người dùng sẽ chấp thuận. |
| `prompt=select_account` | Yêu cầu người dùng chọn tài khoản khi provider hỗ trợ. | Không phải bằng chứng xác thực bổ sung. |
| `ui_locales` | Gợi ý ngôn ngữ cho giao diện provider. | Chỉ ảnh hưởng trình bày; không quyết định ngôn ngữ claim được trả. |
| `claims_locales` | Gợi ý ngôn ngữ cho các claim được trả. | Provider có thể không hỗ trợ ngôn ngữ được yêu cầu. |
| `login_hint` | Gợi ý định danh đăng nhập để provider điền hoặc chọn tài khoản. | Chỉ là gợi ý, không phải bằng chứng người dùng sở hữu tài khoản. |

Không nhầm `ui_locales` với `claims_locales`: một tham số gợi ý ngôn ngữ giao diện đăng nhập, tham số kia gợi ý ngôn ngữ của các claim. Cả hai đều không nâng mức xác thực và không thay thế kiểm tra claim.

## Kết hợp claims request và yêu cầu xác thực

Một authorization request OIDC có thể kết hợp scope, `claims`, `acr_values` và `max_age`. Ví dụ, một ứng dụng quản lý tài chính muốn xác thực người dùng gần đây, yêu cầu email đã xác minh và ngữ cảnh xác thực mạnh:

```text
response_type=code
scope=openid profile email
max_age=300
acr_values=urn:example:assurance:strong
```

Claims request JSON minh họa:

```json
{
  "userinfo": {
    "email": { "essential": true },
    "email_verified": { "essential": true, "value": true }
  },
  "id_token": {
    "auth_time": { "essential": true },
    "acr": { "essential": true }
  }
}
```

Sau khi người dùng xác thực, client cần:

1. Xác minh chữ ký ID token bằng khóa của issuer tin cậy.
2. Kiểm tra `iss`, `aud`, `exp`, `iat`, `nonce` và các claim bắt buộc khác.
3. Kiểm tra `auth_time` để xác nhận lần xác thực nằm trong giới hạn `max_age`.
4. Kiểm tra `acr` có thuộc tập giá trị được chấp nhận theo hợp đồng với provider không.
5. Nếu gọi UserInfo, dùng access token phù hợp và xác nhận `sub` khớp với ID token.
6. Kiểm tra `email_verified` thực sự là boolean `true` trước khi dùng email cho nghiệp vụ cần email đã xác minh.
7. Chỉ tiếp tục thao tác nhạy cảm nếu mọi điều kiện bắt buộc đều đáp ứng.

Việc yêu cầu claim không thay thế việc xác minh token. Một claim có thể được gửi trong phản hồi nhưng vẫn không đáng tin nếu chữ ký, issuer hoặc audience không hợp lệ.

## Step-up authentication cho thao tác nhạy cảm

Step-up authentication là việc yêu cầu người dùng chứng minh lại danh tính hoặc đáp ứng mức bảo đảm cao hơn trước khi thực hiện một hành động nhạy cảm. Ví dụ: thay đổi phương thức thanh toán, xem dữ liệu tài chính, thêm người thụ hưởng hoặc thay đổi thông tin bảo mật tài khoản.

Một quy trình step-up có thể:

1. Ứng dụng phát hiện hành động cần xác thực mới hoặc mức bảo đảm cao hơn.
2. Client bắt đầu một authorization request OIDC mới, yêu cầu `max_age=0` hoặc `prompt=login` nếu cần xác thực lại, và yêu cầu `acr_values` phù hợp với chính sách.
3. Provider thực hiện tương tác xác thực hoặc step-up theo khả năng.
4. Client nhận ID token mới và xác minh toàn bộ chữ ký, issuer, audience, thời hạn, nonce và các claim liên quan.
5. Client kiểm tra `auth_time`, `acr` và/hoặc `amr` theo tiêu chí đã thống nhất.
6. Chỉ cho phép hành động nếu mức xác thực đáp ứng yêu cầu; nếu không, từ chối hoặc yêu cầu phương thức xác thực khác.

Không phải mọi provider đều hỗ trợ mọi `acr_values` hoặc step-up. Ứng dụng cần kiểm tra khả năng thực tế, định nghĩa mức bảo đảm và phương án khi provider không đáp ứng. Không tự hạ yêu cầu xuống một mức thấp hơn chỉ để thao tác thành công.

## Những lỗi diễn giải claim thường gặp

| Nhầm lẫn | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| `iat` là thời điểm người dùng nhập mật khẩu. | `iat` là thời điểm token được phát hành. | Dùng `auth_time` để đánh giá thời điểm xác thực. |
| `acr` có cùng ý nghĩa trên mọi provider. | Giá trị ACR do provider hoặc khuôn khổ được thống nhất định nghĩa. | Xác lập mapping và chính sách với từng issuer. |
| `amr` có chuỗi `otp` nghĩa là mức bảo đảm luôn đủ cao. | Tên phương thức không tự chứng minh cách triển khai, độ mạnh hoặc tính độc lập của yếu tố. | Đánh giá theo hợp đồng provider và chính sách assurance. |
| `essential: true` buộc provider phải trả claim. | Đây là yêu cầu về mức độ cần thiết, không phải quyền cưỡng chế tiết lộ dữ liệu. | Kiểm tra claim thực tế và xử lý khi provider không đáp ứng. |
| Có `email` nghĩa là email đã xác minh. | Claim `email` và `email_verified` khác nhau. | Kiểm tra `email_verified` và chính sách xác minh. |
| Có `acr_values` nghĩa là provider đã dùng đúng mức xác thực. | Đây chỉ là yêu cầu trong authorization request. | Kiểm tra claim `acr` trong ID token đã xác minh. |
| UserInfo trả claim nên không cần kiểm tra danh tính. | Phản hồi cần gắn với cùng subject và issuer của phiên OIDC. | So khớp `sub` UserInfo với ID token đã xác minh. |

## Bảo vệ quyền riêng tư khi yêu cầu claim

Claim có thể chứa dữ liệu cá nhân hoặc thông tin nhạy cảm về xác thực. Client nên yêu cầu đúng dữ liệu cần thiết và giải thích mục đích sử dụng cho người dùng. Một số thực hành quan trọng:

- Không yêu cầu toàn bộ `profile` nếu chỉ cần tên hiển thị.
- Chỉ yêu cầu email khi có chức năng thực sự cần email; kiểm tra `email_verified` riêng.
- Chỉ yêu cầu claim xác thực như `auth_time`, `acr`, `amr` khi chính sách bảo mật cần chúng.
- Không ghi ID token hoặc UserInfo đầy đủ vào log, analytics hay hệ thống hỗ trợ.
- Không lưu claim lâu hơn thời gian cần thiết; giới hạn quyền truy cập nội bộ.
- Tránh đưa thông tin cá nhân hoặc claim có giá trị cụ thể vào URL nếu có phương án Request Object/PAR được provider hỗ trợ.
- Khi claim thiết yếu không được trả, dừng chức năng phụ thuộc claim đó hoặc yêu cầu luồng phù hợp; không tự tạo giá trị giả.

## Ví dụ thực tế: xác nhận lại trước khi thay đổi tài khoản ngân hàng

Một ứng dụng tài chính cho phép người dùng xem số dư bình thường, nhưng yêu cầu xác thực mới trước khi thay đổi tài khoản nhận tiền. Ứng dụng cần bảo đảm lần xác thực gần đây và một ngữ cảnh xác thực mạnh đã được thống nhất với provider.

Khi người dùng chọn thay đổi tài khoản nhận tiền, client khởi tạo authorization request OIDC mới với `max_age=300`, `acr_values` phù hợp và claims request yêu cầu `auth_time` cùng `acr` trong ID token. Provider có thể yêu cầu người dùng xác thực lại bằng phương thức được chính sách hỗ trợ.

Sau khi nhận phản hồi, client xác minh ID token. Nếu `auth_time` cho thấy lần xác thực nằm trong 5 phút gần nhất và `acr` thuộc tập giá trị mạnh được ứng dụng chấp nhận, ứng dụng tiếp tục thao tác. Nếu token thiếu `auth_time`, `acr` không đáp ứng hoặc chữ ký/issuer/audience không hợp lệ, ứng dụng từ chối thay đổi và thông báo cần xác thực lại.

Ứng dụng không dựa vào `iat` để kết luận người dùng vừa xác thực, không tự suy diễn từ chuỗi `amr` chưa được định nghĩa và không coi việc gửi `acr_values` là bằng chứng provider đã đáp ứng yêu cầu.

## Tự kiểm tra

1. Scope và claim khác nhau như thế nào? Khi nào nên dùng tham số `claims` thay vì chỉ yêu cầu `profile` hoặc `email`?
2. Hai phần `userinfo` và `id_token` trong claims request có mục đích gì?
3. `essential`, `value` và `values` giúp diễn đạt yêu cầu claim ra sao? Vì sao `essential: true` không bảo đảm provider sẽ trả claim?
4. `auth_time` khác `iat` như thế nào? Khi nào client cần kiểm tra `auth_time`?
5. `acr` và `amr` mô tả điều gì? Vì sao phải hiểu giá trị theo từng provider?
6. `acr_values` khác `max_age` ở điểm nào?
7. `prompt=login` khác `max_age` như thế nào?
8. Vì sao client cần xác minh ID token và so khớp `sub` khi gọi UserInfo?
9. Hãy mô tả cách yêu cầu step-up authentication trước một thao tác nhạy cảm.

Khi tích hợp OIDC, hãy xác định claim nào thật sự cần, nơi nào nên trả claim, và yêu cầu xác thực mới hoặc mức bảo đảm nào phù hợp với rủi ro của thao tác. Sau khi provider phản hồi, xác minh token và kiểm tra các claim thực tế theo chính sách đã thống nhất; yêu cầu trong authorization request chỉ mô tả điều client mong muốn, còn quyết định bảo mật phải dựa trên kết quả đã được xác minh.
