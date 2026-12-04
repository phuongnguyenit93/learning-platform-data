# Claim được trả về theo scope và chính sách provider

Trong OpenID Connect (OIDC), client có thể yêu cầu các nhóm claim bằng `scope` và yêu cầu từng claim cụ thể bằng tham số `claims`. Tuy nhiên, claim được yêu cầu không đồng nghĩa claim chắc chắn được cấp hoặc sẽ xuất hiện trong phản hồi. OpenID Provider (OP) quyết định dữ liệu nào được phát hành dựa trên đăng ký client, consent của người dùng, chính sách tổ chức, trạng thái xác minh dữ liệu, mức xác thực, tenant và khả năng cung cấp dữ liệu.

Vì vậy cần phân biệt ba bước: **requested** là dữ liệu client yêu cầu; **granted** là phạm vi quyền OP chấp thuận; **returned** là claim thực tế có trong ID token hoặc UserInfo response. Client phải xử lý trường hợp provider chỉ cấp một phần quyền hoặc không trả một số claim, đồng thời chỉ yêu cầu dữ liệu cần cho chức năng. Nguyên tắc này áp dụng cho website, SPA, mobile, desktop và dịch vụ tích hợp OIDC, không phụ thuộc ngôn ngữ hay framework.

## 1. Scope OIDC yêu cầu nhóm claim

Trong OIDC, client gửi scope trong Authentication Request. Scope `openid` là bắt buộc để yêu cầu xác thực OIDC. Một số scope chuẩn còn lại đại diện cho các nhóm claim người dùng:

| Scope | Nhóm claim thường liên quan | Ví dụ claim |
|---|---|---|
| `openid` | Xác thực OIDC và phát hành ID token. | `iss`, `sub`, `aud`, `exp`, `iat` cùng các claim xác thực khác theo luồng. |
| `profile` | Thông tin hồ sơ cơ bản. | `name`, `given_name`, `family_name`, `preferred_username`, `picture`, `locale`, `zoneinfo`, `updated_at`. |
| `email` | Địa chỉ email và trạng thái xác minh. | `email`, `email_verified`. |
| `address` | Địa chỉ bưu chính. | `address` (một claim dạng object). |
| `phone` | Số điện thoại và trạng thái xác minh. | `phone_number`, `phone_number_verified`. |

Scope là tên chuỗi phân biệt chữ hoa/chữ thường và thường được phân tách bằng dấu cách. Ý nghĩa của các scope chuẩn OIDC được định nghĩa trong OIDC Core; scope tùy chỉnh do OP và hệ thống tích hợp thỏa thuận. Không được giả định một scope tùy chỉnh như `employee` hoặc `admin` có cùng ý nghĩa ở các nhà cung cấp khác nhau.

Không phải mọi scope đều là nhóm claim hồ sơ. Ví dụ, `offline_access` liên quan đến yêu cầu quyền truy cập ngoại tuyến và việc phát hành refresh token theo chính sách, không phải nhóm claim hồ sơ người dùng. Scope dành cho API như `orders.read` hoặc `payments.write` cũng là quyền truy cập tài nguyên, không phải yêu cầu claim OIDC.

### Scope không bảo đảm claim sẽ được trả về

Khi client yêu cầu `email`, OP có thể chấp thuận scope nhưng không trả `email` nếu tài khoản không có địa chỉ email hoặc chính sách không cho phép phát hành. OP cũng có thể trả `email` nhưng `email_verified` là `false` nếu địa chỉ chưa được xác minh. Việc yêu cầu `profile` không có nghĩa mọi claim hồ sơ đều phải có mặt; người dùng có thể chưa cung cấp ảnh đại diện, ngày sinh hoặc tên hiển thị.

Client cần đọc dữ liệu thực tế từ ID token hoặc UserInfo response và kiểm tra claim nào có mặt. Không tạo giá trị mặc định giả như `email_verified=true`, không suy ra email từ username và không coi việc scope xuất hiện trong yêu cầu là bằng chứng dữ liệu đã được cấp.

## 2. Requested, granted và returned là ba trạng thái khác nhau

Ba trạng thái này xuất hiện ở các thời điểm khác nhau:

| Trạng thái | Ý nghĩa | Nguồn thông tin |
|---|---|---|
| Requested | Client đề nghị quyền hoặc dữ liệu nào. | Tham số `scope` và `claims` trong Authentication Request. |
| Granted | OP chấp thuận phạm vi nào sau khi áp dụng đăng ký, consent và chính sách. | Phản hồi authorization/token, trạng thái grant hoặc consent theo cơ chế của OP. |
| Returned | Claim nào thực sự được phát hành cho client. | ID token đã xác minh và/hoặc UserInfo response hợp lệ. |

Ví dụ, ứng dụng yêu cầu:

```text
scope=openid profile email
```

Người dùng đồng ý chia sẻ hồ sơ cơ bản, nhưng không cấp quyền email hoặc OP không cho phép phát hành email chưa xác minh. Token response có thể chỉ thể hiện một phần scope được cấp; UserInfo response có thể chỉ chứa `sub`, `name` và `preferred_username`. Ứng dụng phải tiếp tục hoạt động theo dữ liệu thực tế hoặc yêu cầu người dùng bổ sung thông tin trong quy trình phù hợp.

Theo OAuth 2.0, nếu scope được cấp khác scope yêu cầu, authorization server phải thông báo scope thực tế trong token response. Nếu scope được cấp giống hệt scope yêu cầu, trường `scope` trong token response có thể được bỏ qua theo quy tắc của RFC 6749. Do đó, client không nên hiểu việc trường `scope` vắng mặt là không có quyền; cần diễn giải theo yêu cầu ban đầu và đặc tả áp dụng. Dù scope đã được cấp, việc một claim cụ thể có xuất hiện hay không vẫn phải được xác định từ token hoặc UserInfo response.

Không nhầm scope trong access token với danh sách claim đã trả về. Scope thể hiện phạm vi quyền được cấp; claim là dữ liệu về chủ thể. Hai thông tin liên quan nhưng không đồng nhất.

## 3. Chính sách của OpenID Provider quyết định claim được phát hành

OP có trách nhiệm áp dụng chính sách phát hành dữ liệu. Cùng một yêu cầu `scope=openid profile email` có thể tạo ra phản hồi khác nhau giữa các OP hoặc giữa hai người dùng tại cùng OP.

Các yếu tố thường ảnh hưởng:

- **Client registration:** client được đăng ký loại nào, có được phép yêu cầu nhóm claim đó không, redirect URI và mục đích tích hợp đã được phê duyệt chưa.
- **Consent của người dùng:** người dùng đã đồng ý chia sẻ dữ liệu nào, có từ chối một nhóm quyền hay đã thu hồi consent trước đó không.
- **Chính sách tổ chức:** quản trị viên có thể giới hạn claim theo tenant, nhóm người dùng, ứng dụng nội bộ hoặc quy định dữ liệu.
- **Tính sẵn có của dữ liệu:** hồ sơ có giá trị tương ứng hay không; dữ liệu có còn hợp lệ và mới không.
- **Trạng thái xác minh:** email hoặc số điện thoại đã được OP xác minh theo quy trình của họ chưa.
- **Mức xác thực và rủi ro:** OP có thể yêu cầu xác thực lại hoặc mức bảo đảm cao hơn trước khi phát hành claim nhạy cảm.
- **Căn cứ và mục đích xử lý:** chính sách pháp lý, hợp đồng, khu vực địa lý hoặc mục đích sử dụng có thể giới hạn dữ liệu được chia sẻ.
- **Quyền riêng tư và loại subject:** OP có thể dùng pairwise subject hoặc giới hạn claim để giảm khả năng liên kết người dùng giữa các client.

OP có thể phát hành claim trong ID token, UserInfo response hoặc cả hai tùy đặc tả, cấu hình và mục đích. Một claim không xuất hiện trong ID token không nhất thiết có nghĩa client không thể lấy nó từ UserInfo; ngược lại, client cũng không được giả định claim chắc chắn có ở UserInfo chỉ vì scope đã yêu cầu.

## 4. Yêu cầu claim cụ thể bằng tham số `claims`

Scope yêu cầu nhóm claim. Khi cần một số claim cụ thể, OIDC định nghĩa tham số `claims` để client mô tả claim mong muốn trong ID token hoặc UserInfo. Tham số này chứa JSON được mã hóa trong Authentication Request.

Ví dụ yêu cầu claim trong UserInfo:

```json
{
  "userinfo": {
    "email": {
      "essential": true
    },
    "email_verified": {
      "essential": true
    },
    "name": null
  }
}
```

Ví dụ trên biểu thị client mong muốn nhận email, trạng thái xác minh email và tên trong UserInfo. Thuộc tính `essential: true` cho biết claim là quan trọng đối với yêu cầu; nó không buộc OP phải tạo dữ liệu không tồn tại hoặc bỏ qua chính sách bảo mật. OP có thể trả claim nếu có và được phép, hoặc không thể đáp ứng yêu cầu theo dữ liệu/chính sách của mình.

Một yêu cầu có thể đặt claim trong `id_token`:

```json
{
  "id_token": {
    "auth_time": {
      "essential": true
    },
    "acr": {
      "values": ["urn:example:loa:2"]
    }
  }
}
```

Ví dụ này yêu cầu thông tin thời điểm xác thực và một ngữ cảnh xác thực cụ thể. Đây là claim về sự kiện/mức xác thực, không phải dữ liệu hồ sơ. Client vẫn phải xác minh ID token và đánh giá claim theo thỏa thuận với OP.

`claims` không thay thế `scope`, consent hay kiểm tra token. Một yêu cầu claim cụ thể không tự cấp quyền truy cập API và không bảo đảm OP sẽ trả dữ liệu. Client chỉ nên yêu cầu claim thực sự cần thiết và phải xử lý trường hợp claim không được phát hành.

## 5. Consent là quyết định chia sẻ quyền và dữ liệu

Consent là cơ chế để người dùng hoặc chủ thể có thẩm quyền chấp thuận việc client truy cập một số quyền hoặc dữ liệu. Trong OIDC, OP có thể hiển thị màn hình consent sau khi người dùng xác thực, nêu tên ứng dụng, nhóm dữ liệu hoặc quyền được yêu cầu và mục đích chia sẻ.

Ví dụ, màn hình consent có thể thông báo:

- Ứng dụng “Lịch công việc” muốn xem tên và ảnh hồ sơ (`profile`).
- Ứng dụng muốn đọc địa chỉ email (`email`).
- Ứng dụng yêu cầu quyền truy cập ngoại tuyến (`offline_access`) để đồng bộ khi người dùng không mở ứng dụng.

Người dùng cần hiểu ứng dụng nhận dữ liệu gì và vì sao cần dữ liệu đó. Mô tả consent nên dùng ngôn ngữ rõ ràng, không gom nhiều mục đích khác nhau thành một quyền khó hiểu và không gây áp lực để người dùng chấp thuận quyền không cần thiết.

Không phải mọi lần authorization đều bắt buộc hiển thị màn hình consent. OP có thể không hiển thị lại khi người dùng đã chấp thuận trước đó, client là ứng dụng first-party, tổ chức áp dụng admin consent hoặc chính sách OP cho phép. Ngược lại, OP có thể yêu cầu consent mới khi scope tăng, chính sách thay đổi hoặc grant cũ không còn phù hợp.

Consent cũng không đồng nghĩa với xác thực người dùng. Xác thực trả lời “ai đang đăng nhập”; consent trả lời “có chấp thuận chia sẻ quyền/dữ liệu được yêu cầu hay không”. Consent không thay thế authorization policy của resource server và không có nghĩa client được quyền truy cập mọi dữ liệu của người dùng.

### Consent có thể bị giới hạn hoặc thay đổi

OP có thể chỉ chấp thuận một phần scope, từ chối yêu cầu hoặc yêu cầu quản trị viên phê duyệt. Người dùng có thể thu hồi grant trong trang quản lý tài khoản. Khi consent bị thu hồi, OP có thể ngừng phát hành token mới cho grant đó hoặc yêu cầu consent lại; token đã phát hành cần được xử lý theo chính sách thu hồi và thời hạn của hệ thống.

Client nên có luồng xử lý rõ khi người dùng từ chối hoặc chỉ chấp thuận một phần: thông báo chức năng nào không thể sử dụng, cho phép tiếp tục với tính năng không cần quyền đó và chỉ yêu cầu lại khi có nhu cầu hợp lý. Không tự động lặp authorization request để ép người dùng chấp thuận.

## 6. UserInfo endpoint trả claim thực tế được phép phát hành

UserInfo endpoint là protected resource của OIDC. Client gửi access token đến endpoint này để lấy claim về chủ thể. Yêu cầu thường dùng HTTP GET với bearer token trong header:

```http
GET /userinfo HTTP/1.1
Host: id.example.com
Authorization: Bearer ACCESS_TOKEN
Accept: application/json
```

Ví dụ phản hồi:

```json
{
  "sub": "user-2481",
  "name": "Nguyen An",
  "email": "an@example.com",
  "email_verified": false
}
```

Các giá trị chỉ là dữ liệu giả định. Claim `sub` phải có trong UserInfo response và xác định chủ thể. Nếu client đã nhận ID token, `sub` trong UserInfo phải khớp chính xác với `sub` trong ID token; nếu không khớp, client phải từ chối phản hồi. Client không được ghép dữ liệu hồ sơ vào phiên hiện tại chỉ vì email hoặc tên hiển thị trùng nhau.

OP chỉ trả các claim được phép theo scope, yêu cầu `claims`, consent và chính sách. Có thể một số claim không xuất hiện dù client đã yêu cầu. Một số claim có thể thay đổi theo thời gian; UserInfo được gọi sau có thể phản ánh hồ sơ mới hơn so với claim trong ID token phát hành trước đó.

Client phải gửi access token qua TLS, không đặt token trong query string và không ghi token vào log. Không gửi ID token đến UserInfo thay access token. Nếu UserInfo trả lỗi do token hết hạn hoặc không đủ quyền, client xử lý theo vòng đời access token và chính sách cấp quyền; không tự bỏ qua kiểm tra `sub`.

## 7. Cách hiểu các claim phổ biến và trạng thái xác minh

Một số claim có ý nghĩa đặc biệt khi ứng dụng sử dụng dữ liệu hồ sơ:

| Claim | Ý nghĩa | Cách xử lý an toàn |
|---|---|---|
| `sub` | Định danh chủ thể trong phạm vi issuer. | Dùng cặp `iss` + `sub` làm định danh ngoài; so khớp `sub` giữa ID token và UserInfo. |
| `email` | Địa chỉ email do OP cung cấp. | Chỉ dùng cho mục đích được phép; không mặc định là định danh tài khoản bất biến. |
| `email_verified` | OP tuyên bố email đã được xác minh theo quy trình của OP. | Chỉ tin sau khi xác minh token/response; hiểu theo chính sách xác minh của OP. |
| `phone_number` | Số điện thoại do OP cung cấp. | Không mặc định đã xác minh nếu thiếu `phone_number_verified` hoặc giá trị là false. |
| `phone_number_verified` | Trạng thái xác minh số điện thoại theo OP. | Không tự suy ra từ việc claim `phone_number` xuất hiện. |
| `address` | Địa chỉ dạng object, có thể gồm các trường thành phần. | Chỉ yêu cầu trường cần thiết; xử lý trường thiếu và định dạng theo đặc tả. |
| `updated_at` | Thời điểm thông tin hồ sơ được cập nhật theo OP. | Dùng để hiểu độ mới dữ liệu, không coi là thời điểm xác thực. |
| `locale`, `zoneinfo` | Ngôn ngữ hoặc múi giờ người dùng khai báo/OP cung cấp. | Dùng cho hiển thị; không dùng làm căn cứ quyền truy cập. |

`email_verified: true` là tuyên bố của OP dựa trên quy trình xác minh của họ; nó không tự chứng minh email là định danh duy nhất, không thể thay đổi hoặc đủ điều kiện để tự động hợp nhất tài khoản. Ứng dụng có yêu cầu bảo đảm cao cần đánh giá nguồn issuer, chính sách xác minh và quy trình liên kết tài khoản thay vì chỉ dựa vào một claim.

Các claim có thể vắng mặt vì người dùng chưa cung cấp, OP không hỗ trợ, consent chưa có, chính sách không cho phép hoặc dữ liệu không đạt điều kiện. Ứng dụng cần phân biệt “không có claim”, “claim có giá trị false” và “claim có giá trị rỗng” theo schema; không tự chuyển các trường hợp này thành cùng một giá trị.

## 8. Thiết kế client khi provider trả thiếu claim hoặc scope

Client cần xác định claim nào là bắt buộc cho từng chức năng và claim nào chỉ cải thiện trải nghiệm. Ví dụ:

| Chức năng | Dữ liệu cần | Khi provider không trả |
|---|---|---|
| Hiển thị tên chào mừng | `name` hoặc `given_name` | Dùng tên do người dùng tự nhập hoặc lời chào chung; không chặn đăng nhập. |
| Gửi thông báo email | `email` và chính sách xác minh phù hợp | Yêu cầu người dùng nhập/xác minh email qua quy trình riêng nếu cần. |
| Giao dịch cần xác nhận liên hệ | `phone_number` và `phone_number_verified=true` theo chính sách | Yêu cầu xác minh số điện thoại trước khi thực hiện. |
| Hiển thị ảnh đại diện | `picture` | Dùng ảnh mặc định hoặc bỏ qua. |
| Xử lý địa chỉ giao hàng | Các thành phần cần thiết của `address` | Yêu cầu người dùng nhập địa chỉ trong ứng dụng; không giả định địa chỉ OP luôn đầy đủ. |

Trước khi yêu cầu scope hoặc claim mới, hãy kiểm tra tính năng có thực sự cần dữ liệu đó hay có thể lấy trực tiếp từ người dùng với consent riêng. Nếu cần quyền bổ sung, giải thích mục đích, khởi tạo yêu cầu authorization phù hợp và xử lý trường hợp người dùng từ chối.

Đối với ứng dụng web có backend/BFF, backend thường giữ access token và gọi UserInfo, sau đó chỉ chuyển các trường cần thiết đến giao diện. SPA và ứng dụng mobile cần hạn chế lưu token, tránh log claim nhạy cảm và không gửi toàn bộ hồ sơ đến analytics. Dịch vụ nền chỉ nên dùng claim cần cho mục đích xử lý đã được phê duyệt; không sao chép toàn bộ profile vào kho dữ liệu chỉ vì OP trả về.

## 9. Rủi ro, quyền riêng tư và checklist

Các lỗi thường gặp:

- **Coi scope yêu cầu là claim chắc chắn được trả:** dẫn đến lỗi khi provider chỉ cấp một phần hoặc thiếu dữ liệu. Luôn kiểm tra token và UserInfo thực tế.
- **Coi consent là cấp quyền vô hạn:** consent chỉ áp dụng cho phạm vi được chấp thuận và chính sách liên quan. API vẫn phải kiểm tra access token, audience, scope và quyền nghiệp vụ.
- **Yêu cầu quá nhiều scope:** làm người dùng khó hiểu và tăng dữ liệu bị lộ khi token hoặc ứng dụng bị xâm phạm. Áp dụng least privilege.
- **Dùng `claims` như cách vượt chính sách provider:** yêu cầu claim cụ thể không ép OP phải phát hành. Xử lý trường hợp claim không có mặt.
- **Coi `email_verified` là định danh bất biến:** đây là tuyên bố xác minh theo OP, không thay thế `iss` + `sub`.
- **Không so sánh `sub` giữa ID token và UserInfo:** có thể gắn dữ liệu của chủ thể khác vào phiên hiện tại. Từ chối khi không khớp.
- **Ghi toàn bộ UserInfo vào log hoặc analytics:** làm lộ dữ liệu cá nhân. Chỉ lưu trường cần thiết và che dữ liệu nhạy cảm.
- **Không xử lý consent bị từ chối/thu hồi:** ứng dụng có thể tiếp tục dựa vào giả định quyền cũ còn hiệu lực. Cập nhật trạng thái grant và xử lý lỗi cấp quyền.

Trước khi triển khai, hãy xác nhận:

1. Client chỉ yêu cầu scope OIDC và scope API cần thiết cho chức năng thực tế.
2. Phân biệt rõ scope chuẩn OIDC, scope API tùy chỉnh và `offline_access`.
3. Nếu yêu cầu claim cụ thể, tham số `claims` được định dạng đúng và không được coi là bảo đảm provider phải trả.
4. Giao diện consent giải thích rõ ứng dụng nhận dữ liệu/quyền nào và vì sao cần.
5. Client xử lý được trường hợp OP từ chối hoặc chỉ cấp một phần scope.
6. Ứng dụng kiểm tra claim thực tế trong ID token/UserInfo; không tự tạo giá trị xác minh hoặc giả định trường luôn có.
7. `sub` trong UserInfo khớp với `sub` trong ID token đã xác minh.
8. `email_verified` và `phone_number_verified` được hiểu theo chính sách OP, không dùng làm khóa định danh toàn cục.
9. Access token được gửi qua TLS trong header Authorization; không xuất hiện trong URL hoặc log.
10. Dữ liệu hồ sơ được tối thiểu hóa, có kiểm soát lưu trữ/chia sẻ và có quy trình xử lý khi consent thay đổi hoặc bị thu hồi.

Scope cho biết nhóm quyền hoặc claim mà client yêu cầu; tham số `claims` cho biết claim cụ thể mong muốn; consent và chính sách OP quyết định dữ liệu nào được chấp thuận; ID token và UserInfo cho biết claim nào thực sự được phát hành. Khi client phân biệt rõ các bước này, ứng dụng có thể xử lý dữ liệu thiếu một cách an toàn, tôn trọng lựa chọn của người dùng và giảm việc thu thập thông tin cá nhân không cần thiết.
