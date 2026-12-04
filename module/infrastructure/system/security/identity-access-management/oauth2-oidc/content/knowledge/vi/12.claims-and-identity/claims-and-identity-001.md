# Sub là định danh chủ thể trong phạm vi issuer

Trong OpenID Connect (OIDC), claim `sub` (subject) là định danh của chủ thể mà OpenID Provider (OP) đã xác thực. Giá trị này chỉ có ý nghĩa duy nhất trong phạm vi issuer phát hành nó. Vì vậy, ứng dụng không nên dùng riêng `sub` làm khóa định danh toàn cục; định danh bên ngoài của một người dùng cần được xác định bằng cặp **`iss` + `sub`**.

Ví dụ, hai nhà cung cấp danh tính có thể cùng phát hành `sub: "user-123"` cho hai người khác nhau. Ngay cả cùng một người dùng cũng có thể nhận các giá trị `sub` khác nhau từ hai issuer. Cặp issuer và subject cho phép ứng dụng phân biệt các danh tính đó một cách chính xác, đồng thời tránh nhầm lẫn khi tích hợp nhiều OP, nhiều tenant hoặc nhiều hệ thống đăng nhập.

OIDC bổ sung lớp xác thực cho OAuth 2.0. Trong ID token, `iss` cho biết OP nào phát hành bằng chứng xác thực, còn `sub` xác định chủ thể trong phạm vi OP đó. Cặp này là nền tảng để client ánh xạ danh tính bên ngoài sang tài khoản nội bộ. Nó không tự chứng minh người dùng có quyền truy cập một tài nguyên cụ thể; quyền vẫn phải được quyết định bằng access token, scope và chính sách ủy quyền của ứng dụng/API.

## 1. `sub` là gì và có những thuộc tính nào?

`sub` là một claim chuẩn trong ID token OIDC. Nó là định danh chủ thể do issuer cấp và quản lý. Theo OIDC Core, giá trị `sub` phải là một chuỗi không rỗng, có tính duy nhất cục bộ trong phạm vi issuer và không được tái sử dụng cho một chủ thể khác. Giá trị này có giới hạn độ dài theo đặc tả và sử dụng ký tự ASCII.

Các đặc tính quan trọng:

- **Duy nhất trong issuer:** cùng một issuer không được dùng cùng `sub` để nhận diện hai chủ thể khác nhau.
- **Không tái sử dụng:** khi một tài khoản bị xóa, issuer không được gán lại `sub` đó cho một người khác.
- **Ổn định:** `sub` được thiết kế làm định danh, không phải tên hiển thị hoặc thuộc tính hồ sơ có thể thay đổi thường xuyên.
- **Opaque:** client nên coi giá trị là chuỗi không có cấu trúc nội bộ. Không phân tích `sub` để suy ra email, tên người dùng, loại tài khoản hoặc tenant.
- **Có phạm vi:** cùng chuỗi `sub` ở hai issuer khác nhau không đại diện cho cùng một danh tính.

Ví dụ ID token rút gọn:

```json
{
  "iss": "https://id.example.com",
  "sub": "00u7x9abc123XYZ",
  "aud": "orders-web-client",
  "iat": 1796396400,
  "exp": 1796400000
}
```

Trong ví dụ, `00u7x9abc123XYZ` là subject do issuer `https://id.example.com` cấp. Client lưu và so sánh chính xác chuỗi này cùng issuer. Không chuyển chữ hoa thành chữ thường, trim, giải mã hoặc chuẩn hóa chuỗi theo quy tắc riêng vì điều đó có thể làm thay đổi định danh.

## 2. Vì sao phải dùng cặp `iss` + `sub`?

Claim `iss` xác định nguồn phát hành token; claim `sub` xác định chủ thể trong không gian định danh của nguồn đó. Hai claim bổ sung cho nhau:

| `iss` | `sub` | Cách hiểu |
|---|---|---|
| `https://id-a.example.com` | `user-123` | Một danh tính do issuer A quản lý. |
| `https://id-b.example.com` | `user-123` | Một danh tính khác do issuer B quản lý, dù chuỗi sub giống nhau. |
| `https://id-a.example.com` | `user-456` | Một chủ thể khác trong cùng issuer A. |

Nếu ứng dụng chỉ lưu `sub`, hai danh tính từ các issuer khác nhau có thể va chạm. Kẻ tấn công hoặc lỗi tích hợp có thể lợi dụng việc ánh xạ nhầm này để ứng dụng truy cập sai tài khoản nội bộ. Dùng cặp `(iss, sub)` làm khóa danh tính ngoài giúp tránh sự nhập nhằng đó.

Trước khi sử dụng cặp này, client vẫn phải xác minh ID token: chữ ký phải hợp lệ bằng khóa của issuer tin cậy; `iss` phải khớp chính xác issuer đã cấu hình; `aud` phải chứa client ID; `exp` phải còn hiệu lực; `nonce` phải khớp nếu yêu cầu đã gửi nonce. Không lấy `iss` từ một token chưa xác minh rồi tự động tin issuer đó hoặc tải khóa từ một địa chỉ do token cung cấp.

### Ví dụ ánh xạ danh tính

Một ứng dụng có thể lưu thông tin liên kết giữa tài khoản nội bộ và danh tính OIDC như sau:

```text
external_identity
-----------------
internal_user_id
issuer
subject
created_at
last_authenticated_at

UNIQUE(issuer, subject)
```

Khi người dùng đăng nhập:

1. Client xác minh ID token theo issuer đã tin cậy.
2. Đọc `iss` và `sub` từ token đã xác minh.
3. Tìm bản ghi có cả `issuer` và `subject` khớp chính xác.
4. Nếu tìm thấy, ánh xạ đến tài khoản nội bộ tương ứng theo chính sách.
5. Nếu chưa có, áp dụng quy trình đăng ký hoặc liên kết tài khoản đã được thiết kế; không tự ghép với tài khoản chỉ vì email trùng nhau.

Ràng buộc duy nhất ở cơ sở dữ liệu cần phản ánh cặp `(issuer, subject)`, không phải chỉ `subject`. Cách đặt tên cột hoặc kiểu lưu trữ có thể khác nhau, nhưng so sánh phải giữ nguyên ngữ nghĩa và giá trị gốc.

## 3. Public và pairwise subject identifiers

OIDC hỗ trợ hai loại subject identifier phổ biến: **public** và **pairwise**. Khác biệt chính là mức độ có thể liên kết hoạt động của cùng một người dùng giữa nhiều client.

### Public subject identifier

Với public subject identifier, cùng một người dùng thường nhận cùng giá trị `sub` ở các client của cùng issuer. Cách này thuận tiện khi nhiều ứng dụng cần nhận biết cùng một tài khoản, nhưng cũng cho phép các client so sánh `sub` để nhận ra người dùng xuất hiện ở nhiều ứng dụng.

Ví dụ:

| Client | Issuer | Subject |
|---|---|---|
| `mail-web` | `https://id.example.com` | `user-2481` |
| `calendar-web` | `https://id.example.com` | `user-2481` |

Hai client có thể nhận ra hai phiên thuộc cùng một subject. Điều này có thể hữu ích cho trải nghiệm tích hợp, nhưng tạo khả năng tương quan người dùng giữa các dịch vụ.

### Pairwise subject identifier

Với pairwise subject identifier, OP phát hành giá trị `sub` khác nhau cho cùng một người dùng ở các sector/client khác nhau. Các client không thể chỉ dựa vào `sub` để liên kết người dùng giữa các sector.

Ví dụ:

| Sector/client | Issuer | Subject |
|---|---|---|
| `mail.example.com` | `https://id.example.com` | `p-8f2a...` |
| `calendar.example.net` | `https://id.example.com` | `p-19bd...` |

Các giá trị minh họa khác nhau nhưng vẫn có thể đại diện cho cùng một tài khoản phía OP. Client không nên cố suy ra mối quan hệ giữa hai giá trị.

Sector identifier được xác định theo quy tắc OIDC. OP có thể dùng `sector_identifier_uri` được đăng ký; nếu không, sector thường được xác định từ hostname trong redirect URI của client. Các client trong cùng sector có thể nhận cùng pairwise subject cho một người dùng, còn client ở sector khác nhận giá trị khác. Cách tính và quản lý cụ thể do OP thực hiện theo đặc tả; client chỉ sử dụng giá trị `sub` nhận được.

### Chọn loại subject nào?

| Nhu cầu | Public subject | Pairwise subject |
|---|---|---|
| Nhiều client cần nhận diện cùng subject trực tiếp | Thuận tiện | Cần cơ chế liên kết riêng được OP hỗ trợ hoặc do người dùng đồng ý. |
| Giảm khả năng các client tương quan cùng một người dùng | Hạn chế hơn | Tốt hơn giữa các sector. |
| Tích hợp đăng nhập liên ứng dụng | Đơn giản hơn nếu chính sách cho phép | Cần thiết kế chia sẻ danh tính có kiểm soát. |
| Quyền riêng tư giữa các bên nhận | Có thể làm tăng khả năng theo dõi chéo | Giảm khả năng liên kết bằng subject. |

Không có lựa chọn phù hợp cho mọi hệ thống. OP và chủ hệ thống cần cân bằng nhu cầu liên kết tài khoản, quyền riêng tư và mô hình chia sẻ dữ liệu. Client không được giả định `sub` sẽ giống nhau giữa hai client nếu chưa biết OP đang dùng loại subject nào và hai client có thuộc cùng sector hay không.

## 4. `sub` trong ID token và UserInfo

OIDC yêu cầu ID token có claim `sub`. UserInfo endpoint cũng trả `sub` để xác định chủ thể mà các claim hồ sơ trong phản hồi nói đến. Nếu client đã nhận ID token rồi gọi UserInfo, client phải kiểm tra `sub` trong phản hồi UserInfo khớp với `sub` trong ID token.

Ví dụ:

```json
// ID token đã được xác minh
{
  "iss": "https://id.example.com",
  "sub": "00u7x9abc123XYZ",
  "aud": "orders-web-client"
}
```

```json
// UserInfo response
{
  "sub": "00u7x9abc123XYZ",
  "name": "Nguyen An",
  "email": "an@example.com"
}
```

Nếu `sub` trong UserInfo không khớp, client phải từ chối sử dụng phản hồi như dữ liệu của phiên hiện tại. Không ghép claim hồ sơ vào tài khoản chỉ vì email hoặc tên hiển thị trùng nhau.

UserInfo được gọi bằng access token; ID token không phải bearer credential để gọi endpoint này. Access token có thể là opaque token hoặc JWT và có quy tắc riêng. Nếu access token chứa `sub`, ý nghĩa và phạm vi của claim đó phụ thuộc profile token và authorization server. Không mặc định rằng `sub` trong một access token bất kỳ có thể thay thế `sub` của ID token để đăng nhập người dùng.

## 5. `sub` không phải email, username hay quyền truy cập

Các thuộc tính hồ sơ thường thay đổi hoặc có thể trùng lặp. `email` có thể đổi, `preferred_username` có thể được người dùng chọn lại, tên hiển thị có thể giống nhau và số điện thoại có thể được tái cấp cho người khác. Chúng hữu ích để hiển thị hoặc liên hệ, nhưng không nên làm khóa định danh ổn định của tài khoản.

| Claim/thuộc tính | Mục đích thường gặp | Có nên dùng làm khóa định danh ngoài? |
|---|---|---|
| `sub` | Định danh chủ thể trong issuer. | Có, kết hợp với `iss`. |
| `iss` | Định danh issuer phát hành token. | Cần kết hợp với `sub`. |
| `email` | Địa chỉ email của người dùng. | Không. Có thể thay đổi hoặc trùng lặp. |
| `email_verified` | Cho biết OP đã xác minh email theo chính sách của mình. | Không. Đây là trạng thái xác minh email, không phải ID ổn định. |
| `preferred_username` | Tên đăng nhập/hiển thị được ưu tiên. | Không. Có thể thay đổi và không nhất thiết duy nhất toàn cục. |
| `name` | Tên hiển thị. | Không. Không bảo đảm duy nhất hoặc ổn định. |
| `groups`, `roles` | Thông tin nhóm/vai trò nếu OP phát hành. | Không. Đây là dữ liệu phân quyền hoặc tổ chức, có thể thay đổi. |

`sub` cũng không tự chứng minh người dùng đang hoạt động, đã được cấp consent cho mọi quyền hoặc có quyền truy cập một API. Nó chỉ xác định chủ thể trong ngữ cảnh issuer và token đã được xác minh. Ứng dụng vẫn cần kiểm tra trạng thái tài khoản nội bộ, scope, audience và quyền nghiệp vụ.

## 6. Liên kết nhiều danh tính vào một tài khoản nội bộ

Một người có thể đăng nhập bằng nhiều OP, chẳng hạn tài khoản doanh nghiệp và tài khoản cá nhân. Khi đó, ứng dụng có thể liên kết nhiều cặp `(iss, sub)` với một tài khoản nội bộ. Việc liên kết phải là hành động có kiểm soát, không phải suy luận tự động từ email trùng nhau.

Quy trình liên kết an toàn có thể gồm:

1. Người dùng đang đăng nhập vào tài khoản nội bộ hiện tại bằng một phiên đã xác minh và đủ độ tin cậy.
2. Người dùng chủ động chọn thêm một nhà cung cấp danh tính.
3. Ứng dụng thực hiện OIDC Authorization Code Flow mới, dùng `state`, `nonce` và PKCE phù hợp.
4. Ứng dụng xác minh ID token từ issuer mới, bao gồm chữ ký, issuer, audience, thời hạn và nonce.
5. Ứng dụng kiểm tra cặp `(iss, sub)` chưa liên kết với tài khoản nội bộ khác.
6. Yêu cầu xác nhận bổ sung hoặc tái xác thực nếu chính sách yêu cầu, rồi ghi liên kết vào tài khoản hiện tại.
7. Ghi audit event để người dùng và quản trị viên có thể xem, gỡ hoặc điều tra liên kết.

Không tự động hợp nhất tài khoản chỉ vì hai ID token có cùng `email`. Email có thể chưa được xác minh, có thể thay đổi, có thể được cấp lại hoặc được nhiều issuer quản lý với chính sách khác nhau. Ngay cả khi `email_verified: true`, việc hợp nhất vẫn cần chính sách rõ ràng và bằng chứng kiểm soát cả hai tài khoản.

Khi gỡ một liên kết, ứng dụng cần bảo đảm người dùng còn phương thức đăng nhập hợp lệ khác hoặc quy trình khôi phục tài khoản. Gỡ liên kết danh tính nội bộ không nhất thiết thu hồi phiên hoặc token tại OP; đó là các thao tác vòng đời riêng.

## 7. Thay đổi issuer, di chuyển danh tính và vòng đời tài khoản

Vì `sub` chỉ ổn định trong phạm vi issuer, thay đổi issuer có thể làm thay đổi định danh ngoài ngay cả khi dữ liệu người dùng bên dưới được di chuyển. Ví dụ, tổ chức đổi domain OP, chuyển từ môi trường cũ sang hệ thống danh tính mới hoặc hợp nhất hai tenant. Khi đó, ứng dụng không nên giả định `sub` cũ và `sub` mới có thể so sánh trực tiếp.

Một kế hoạch di chuyển nên xác định:

- Issuer cũ và issuer mới có phải hai trust domain khác nhau không.
- Có cơ chế ánh xạ người dùng được OP hoặc tổ chức quản trị xác nhận không.
- Người dùng có cần xác thực cả hai tài khoản hoặc quản trị viên có cần phê duyệt không.
- Cặp `(iss, sub)` cũ được giữ làm lịch sử hay bị vô hiệu hóa sau migration.
- Phiên, token và liên kết tài khoản cũ được xử lý như thế nào.

Không tái sử dụng cặp `(iss, sub)` cho một chủ thể khác trong hệ thống ứng dụng. Nếu một tài khoản nội bộ bị xóa rồi tạo lại, không nên tự gắn lại danh tính cũ chỉ dựa trên email hoặc username. Lịch sử liên kết và audit cần đủ rõ để tránh việc tài khoản mới kế thừa quyền hoặc dữ liệu của người dùng trước.

## 8. Quyền riêng tư và bảo vệ dữ liệu danh tính

Subject identifier là dữ liệu định danh. Public subject có thể giúp các client liên kết hoạt động của một người dùng; pairwise subject giúp giảm khả năng tương quan giữa các sector. Tuy nhiên, pairwise không bảo đảm ẩn danh tuyệt đối: dữ liệu hồ sơ, địa chỉ mạng, cookie hoặc các thuộc tính khác vẫn có thể cho phép liên kết người dùng.

Ứng dụng nên:

- Chỉ lưu cặp `(iss, sub)` và các claim thực sự cần cho chức năng.
- Không ghi ID token đầy đủ hoặc claim nhạy cảm vào log, telemetry, URL hoặc báo cáo lỗi.
- Hạn chế quyền đọc bảng ánh xạ danh tính và bảo vệ dữ liệu theo chính sách lưu trữ.
- Không chia sẻ subject identifier với bên thứ ba nếu không có mục đích và căn cứ phù hợp.
- Hạn chế scope và claim yêu cầu từ OP theo nguyên tắc tối thiểu.
- Cung cấp cách xem và quản lý các danh tính đã liên kết khi sản phẩm hỗ trợ.
- Lưu audit cho việc thêm, thay đổi hoặc gỡ liên kết danh tính.

Pairwise subject là một biện pháp giảm tương quan ở tầng định danh, không thay thế consent, tối thiểu hóa dữ liệu, kiểm soát truy cập hoặc chính sách quyền riêng tư tổng thể.

## 9. Lỗi thường gặp và checklist

Các lỗi cần tránh:

- Dùng riêng `sub` làm khóa toàn cục, dẫn đến va chạm giữa các issuer.
- Dùng email hoặc username thay `sub`, khiến thay đổi hồ sơ làm sai liên kết tài khoản.
- Giả định `sub` giống nhau giữa mọi client hoặc mọi tenant của một OP.
- Tự chuẩn hóa chữ hoa/thường hoặc phân tích cấu trúc nội bộ của `sub`.
- Dùng `sub` từ ID token chưa xác minh hoặc issuer không nằm trong danh sách tin cậy.
- Ghép UserInfo vào phiên mà không so sánh `sub` với ID token.
- Tự động hợp nhất tài khoản chỉ vì email trùng, kể cả khi email được đánh dấu verified.
- Coi `sub` là quyền truy cập hoặc bằng chứng tài khoản còn hoạt động.
- Chia sẻ public subject giữa các client mà không đánh giá rủi ro tương quan quyền riêng tư.

Trước khi đưa tích hợp OIDC vào môi trường thật, hãy xác nhận:

1. ID token được xác minh đầy đủ trước khi sử dụng `iss` và `sub`.
2. Ứng dụng dùng cặp `(iss, sub)` làm định danh ngoài và có ràng buộc duy nhất trên cặp này.
3. Giá trị `sub` được lưu và so sánh nguyên vẹn, không chuẩn hóa hoặc suy diễn cấu trúc.
4. UserInfo response có `sub` khớp với ID token trước khi sử dụng claim hồ sơ.
5. Public hay pairwise subject được hiểu đúng và phù hợp với yêu cầu tích hợp/quyền riêng tư.
6. Quy trình liên kết danh tính yêu cầu bằng chứng kiểm soát tài khoản và ngăn một danh tính bị gắn vào nhiều tài khoản trái phép.
7. Thay đổi issuer hoặc di chuyển hệ thống có quy trình ánh xạ được phê duyệt, không dựa vào email đơn thuần.
8. `sub`, ID token và dữ liệu hồ sơ được bảo vệ trong lưu trữ, log và hệ thống phân tích.
9. Quyền truy cập API được kiểm tra riêng bằng access token và chính sách resource server, không suy ra từ `sub`.

`sub` nhận diện một chủ thể trong không gian của issuer. Khi ứng dụng xác minh token và dùng cặp `(iss, sub)` để ánh xạ danh tính, nó có thể tích hợp nhiều nhà cung cấp OIDC mà không nhầm tài khoản. Public và pairwise subject cho phép cân bằng giữa liên kết liên ứng dụng và quyền riêng tư; mọi quyết định liên kết tài khoản, cấp quyền và quản lý phiên vẫn cần quy trình riêng.
