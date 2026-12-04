# ID token và bằng chứng xác thực dành cho client

Trong OpenID Connect (OIDC), **ID token** là token do OpenID Provider (OP) phát hành để truyền cho client bằng chứng về một sự kiện xác thực người dùng. Client dùng ID token để biết issuer nào đã xác thực, chủ thể được xác thực là ai và các thông tin liên quan đến lần xác thực đó. ID token thường là JWT có chữ ký, nhưng client chỉ được tin sau khi xác minh đầy đủ chữ ký, issuer, audience, thời hạn và các ràng buộc của yêu cầu đăng nhập.

ID token không phải access token. Nó được phát hành cho OIDC client và mang audience là client đó; access token được dùng để truy cập API hoặc tài nguyên được bảo vệ. Việc phân biệt mục đích hai token là điều kiện quan trọng để tránh nhầm bằng chứng đăng nhập với quyền gọi API. OAuth 2.0 tập trung vào ủy quyền, còn OIDC bổ sung lớp xác thực và định dạng ID token để client nhận kết quả xác thực theo một giao thức thống nhất.

## 1. ID token chứng minh điều gì?

Khi người dùng đăng nhập qua OIDC, client chuyển người dùng đến OP bằng một yêu cầu xác thực. OP thực hiện quy trình xác thực theo chính sách của mình, có thể bao gồm mật khẩu, passkey, xác thực đa yếu tố hoặc đăng nhập liên kết. Sau khi hoàn tất, OP phát hành ID token cho client. Token này là một tuyên bố có chữ ký của OP về chủ thể và sự kiện xác thực, trong phạm vi audience được chỉ định.

ID token thường giúp client xác định:

- **Ai đã xác thực:** claim `sub` xác định chủ thể trong phạm vi issuer.
- **Ai phát hành bằng chứng:** claim `iss` xác định OP phát hành token.
- **Bằng chứng dành cho client nào:** claim `aud` xác định audience, thường chứa `client_id` của ứng dụng.
- **Token có hiệu lực trong khoảng thời gian nào:** các claim thời gian như `iat`, `exp` và khi có yêu cầu, `auth_time`.
- **Token có thuộc đúng yêu cầu đăng nhập đang chờ không:** claim `nonce` khớp với nonce mà client đã gửi trong Authentication Request.
- **Thông tin bổ sung về phiên hoặc mức xác thực:** có thể gồm `acr`, `amr`, `sid` hoặc các claim khác tùy OP và chính sách.

ID token là bằng chứng xác thực được OP gửi đến client; nó không phải bản ghi đầy đủ về quá trình người dùng nhập mật khẩu hay thao tác xác thực. Client không nên suy luận rằng một phương thức xác thực cụ thể đã được sử dụng nếu token không có claim được định nghĩa rõ và OP không cam kết ý nghĩa của claim đó.

Định danh người dùng nên được tạo từ cặp **`iss` + `sub`**. `sub` là định danh chủ thể ổn định trong phạm vi issuer, không nhất thiết duy nhất trên mọi OP. Không dùng email, tên hiển thị hoặc số điện thoại làm khóa tài khoản toàn cục vì các thuộc tính đó có thể thay đổi, trùng lặp hoặc chưa được xác minh.

## 2. Cấu trúc và các claim quan trọng

ID token thường được biểu diễn dưới dạng JWT ký số theo JWS Compact Serialization. JWT ký số có ba phần được phân tách bằng dấu chấm: header, payload và chữ ký. Trong một số cấu hình, ID token còn được mã hóa theo JWE sau khi ký; JWE Compact Serialization có năm phần. Header thường chỉ định thuật toán ký (`alg`) và mã khóa (`kid`); payload chứa các claim; chữ ký giúp bên nhận kiểm tra token có được ký bởi khóa tương ứng hay không. Với JWS không mã hóa, nội dung header và payload có thể đọc được sau khi Base64URL decode, vì vậy chữ ký không đồng nghĩa với mã hóa hay bảo mật bí mật của dữ liệu.

Ví dụ payload minh họa:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "aud": "orders-web-client",
  "exp": 1796400000,
  "iat": 1796396400,
  "auth_time": 1796396100,
  "nonce": "n-0S6_WzA2Mj",
  "acr": "urn:example:loa:2",
  "amr": ["pwd", "otp"]
}
```

Các giá trị trên chỉ là dữ liệu giả định. Những claim cốt lõi và claim tùy chọn có ý nghĩa khác nhau:

| Claim | Ý nghĩa | Cách client sử dụng |
|---|---|---|
| `iss` | Issuer đã phát hành ID token. | So khớp chính xác với issuer đáng tin cậy đã cấu hình hoặc discovery. |
| `sub` | Định danh chủ thể trong phạm vi issuer. | Kết hợp với `iss` để xác định tài khoản; không coi là định danh toàn cục. |
| `aud` | Audience được phép nhận và sử dụng token. | Phải chứa `client_id` của client đang xác minh. |
| `exp` | Thời điểm hết hạn. | Từ chối token đã hết hạn, có xét sai lệch đồng hồ nhỏ theo chính sách. |
| `iat` | Thời điểm phát hành token. | Kiểm tra hợp lý, chẳng hạn không nằm quá xa trong tương lai. |
| `auth_time` | Thời điểm OP xác thực người dùng. | Kiểm tra độ mới khi yêu cầu `max_age` hoặc chính sách yêu cầu. |
| `nonce` | Giá trị liên kết ID token với Authentication Request. | Nếu client đã gửi nonce, phải kiểm tra giá trị khớp chính xác. |
| `azp` | Authorized party, thường là client được token phát hành cho. | Kiểm tra khi có mặt; đặc biệt quan trọng khi `aud` có nhiều giá trị. |
| `acr` | Mức hoặc ngữ cảnh xác thực theo quy ước của OP. | Chỉ dùng khi client hiểu và tin ý nghĩa của giá trị theo thỏa thuận với OP. |
| `amr` | Phương thức xác thực được thực hiện, theo quy ước của OP. | Không tự suy diễn nếu OP không định nghĩa ý nghĩa và độ tin cậy của giá trị. |
| `sid` | Định danh phiên tại OP trong một số triển khai. | Có thể dùng để liên kết các sự kiện đăng xuất hoặc quản lý phiên nếu được hỗ trợ. |
| `at_hash`, `c_hash` | Giá trị băm liên kết access token hoặc authorization code với ID token trong một số luồng. | Kiểm tra theo yêu cầu của OIDC flow đang sử dụng khi claim được áp dụng. |

OIDC Core yêu cầu các claim cốt lõi như `iss`, `sub`, `aud`, `exp` và `iat` trong ID token. Các claim khác có thể tùy chọn hoặc chỉ bắt buộc trong điều kiện cụ thể. Client cần áp dụng quy tắc của luồng OIDC đang dùng, không yêu cầu mọi claim tùy chọn phải xuất hiện trong mọi ID token.

## 3. ID token được phát hành trong Authorization Code Flow

Với ứng dụng web, SPA hoặc mobile, Authorization Code Flow là luồng tương tác phổ biến. Client chuyển hướng người dùng đến OP, nhận authorization code tại redirect URI, rồi đổi code tại token endpoint. Khi yêu cầu có scope `openid`, phản hồi token thường bao gồm ID token. Public client dùng PKCE; confidential client xác thực tại token endpoint bằng phương thức đã đăng ký và cũng nên dùng PKCE để tăng bảo vệ cho authorization code.

Yêu cầu xác thực có thể chứa các tham số như:

```http
GET /authorize?
  response_type=code&
  client_id=orders-web-client&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_VERIFIER&
  code_challenge_method=S256
```

Client lưu `state`, `nonce` và `code_verifier` gắn với giao dịch đang chờ. Sau khi nhận callback, client kiểm tra `state`, xử lý lỗi nếu người dùng từ chối và đổi code bằng verifier. Ví dụ phản hồi token rút gọn:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 3600,
  "id_token": "eyJ...SIGNED_ID_TOKEN..."
}
```

Client phải xác minh ID token trước khi tạo phiên đăng nhập hoặc sử dụng claim để ra quyết định. Không tạo phiên chỉ vì token endpoint trả về HTTP thành công hoặc vì payload JWT có vẻ hợp lý. Việc đổi code thành công xác nhận một bước trong giao thức; kiểm tra ID token xác nhận issuer, audience, thời hạn và ràng buộc xác thực đối với client.

`state`, PKCE và `nonce` có vai trò riêng:

- `state` liên kết phản hồi redirect với yêu cầu do client khởi tạo và giúp chống giả mạo yêu cầu trong luồng chuyển hướng.
- PKCE ràng buộc authorization code với `code_verifier` mà client giữ, giảm nguy cơ code bị đánh cắp rồi đổi ở nơi khác.
- `nonce` ràng buộc ID token với yêu cầu xác thực cụ thể, giúp phát hiện token bị phát lại hoặc phản hồi bị tráo.

Không dùng một giá trị thay thế cho tất cả cơ chế. Mỗi giá trị phải được tạo ngẫu nhiên, lưu gắn với đúng giao dịch và kiểm tra ở bước tương ứng.

## 4. Quy trình xác minh ID token

Client chỉ được tin ID token sau khi xác minh cả chữ ký lẫn các claim theo OIDC. Có thể dùng thư viện OIDC/JWT đã được kiểm chứng, nhưng phải cấu hình nguồn issuer, audience và thuật toán tin cậy rõ ràng. Một quy trình tổng quát gồm các bước sau:

1. **Chọn issuer tin cậy:** issuer phải được cấu hình trước hoặc được lấy từ discovery theo một nguồn đã tin cậy. Không chọn issuer chỉ dựa trên giá trị không kiểm soát từ token.
2. **Lấy metadata và khóa công khai:** đọc `jwks_uri` từ metadata của issuer. Dùng khóa công khai phù hợp với `kid` và thuật toán được phép. Cache JWKS có kiểm soát để hỗ trợ luân chuyển khóa.
3. **Kiểm tra thuật toán và chữ ký:** chỉ chấp nhận thuật toán nằm trong allowlist theo chính sách và metadata. Từ chối `alg: none`, thuật toán không mong đợi, chữ ký sai hoặc khóa không thuộc issuer tin cậy.
4. **Kiểm tra issuer:** claim `iss` phải khớp chính xác với issuer đã cấu hình, bao gồm scheme, host, path và các quy tắc so sánh theo đặc tả.
5. **Kiểm tra audience:** `aud` phải chứa `client_id` của ứng dụng. Nếu có nhiều audience, client SHOULD kiểm tra `azp` có hiện diện; nếu `azp` xuất hiện, client SHOULD xác minh giá trị khớp với `client_id` đang xác minh theo OIDC Core. Kiểm tra này giúp tránh token bị dùng nhầm giữa các client.
6. **Kiểm tra thời hạn:** `exp` phải còn hiệu lực. Kiểm tra `iat` hợp lý và áp dụng clock skew nhỏ, có giới hạn; không kéo dài hiệu lực token tùy tiện.
7. **Kiểm tra nonce:** nếu Authentication Request đã gửi `nonce`, giá trị trong ID token phải khớp chính xác với giá trị được lưu cho giao dịch đó. Sau khi dùng, xóa trạng thái giao dịch để không chấp nhận lại phản hồi cũ.
8. **Kiểm tra điều kiện xác thực bổ sung:** nếu yêu cầu `max_age`, kiểm tra `auth_time` và bảo đảm lần xác thực đủ mới. Nếu chính sách yêu cầu mức xác thực cụ thể, kiểm tra `acr` theo quy ước đã thống nhất với OP.
9. **Kiểm tra hash liên kết khi áp dụng:** trong các luồng trả code hoặc access token cùng ID token tại authorization endpoint, kiểm tra `c_hash` hoặc `at_hash` theo đặc tả luồng tương ứng.
10. **Chỉ sau khi mọi kiểm tra thành công mới sử dụng claim:** định danh tài khoản bằng `iss` và `sub`; tạo phiên cục bộ theo chính sách ứng dụng.

Không phải mọi ID token đều có `nonce`, `auth_time`, `acr`, `at_hash` hoặc `c_hash`. Client phải kiểm tra các claim bắt buộc trong điều kiện luồng và yêu cầu đã gửi. Nếu token không đáp ứng điều kiện đã yêu cầu, phải từ chối đăng nhập hoặc yêu cầu xác thực lại thay vì tự bỏ qua lỗi.

### Xử lý khóa và thuật toán

Metadata thường công bố `jwks_uri`, nơi OP cung cấp bộ khóa công khai JSON Web Key Set (JWKS). Header JWT có thể chứa `kid` để chọn khóa phù hợp. Khi OP luân chuyển khóa, client cần làm mới JWKS theo chính sách cache. Nếu không tìm thấy `kid`, client có thể tải lại JWKS một lần từ issuer đã tin cậy rồi xác minh lại; không được theo một URL khóa tùy ý do JWT cung cấp.

Không lấy `alg` từ token làm chính sách tin cậy duy nhất. Client phải có allowlist thuật toán và ràng buộc thuật toán với loại khóa phù hợp. Từ chối thuật toán không được hỗ trợ, chữ ký không hợp lệ, khóa hết hiệu lực hoặc token có cấu trúc không phù hợp. Thư viện xác minh phải xử lý đúng chuẩn JWT, Base64URL, thời gian và lỗi chữ ký; tự viết thuật toán xác minh thường tạo thêm rủi ro.

## 5. ID token khác access token và client authentication

Ba khái niệm này thường xuất hiện trong cùng một luồng nhưng chứng minh những điều khác nhau:

| Thành phần | Câu hỏi được trả lời | Bên nhận / nơi sử dụng | Mục đích |
|---|---|---|---|
| ID token | OP đã xác thực chủ thể nào cho client này và theo các thông tin xác thực nào? | OIDC client có audience phù hợp. | Bằng chứng xác thực người dùng và thông tin phiên xác thực. |
| Access token | Client được phép truy cập tài nguyên nào và với phạm vi quyền gì? | Resource server/API được token nhắm đến. | Ủy quyền truy cập API. |
| Client authentication | Ứng dụng nào đang gọi token endpoint và nó có chứng minh được credential của client không? | Authorization server/token endpoint. | Xác thực confidential client bằng phương thức đã đăng ký. |

ID token không xác thực confidential client tại token endpoint. Client secret, `private_key_jwt` hoặc mutual TLS là các phương thức xác thực client riêng. Public client không thể dùng một secret nhúng trong ứng dụng để chứng minh bí mật; nó dùng PKCE trong Authorization Code Flow và được nhận diện bằng `client_id` cùng các kiểm tra giao thức.

ID token cũng không được gửi đến API thay cho access token. Resource server cần kiểm tra access token theo cơ chế được thiết kế cho API, bao gồm chữ ký hoặc introspection, issuer, audience, thời hạn và scope. ID token có thể chứa claim về người dùng nhưng audience của nó là client; API không nên chấp nhận token sai mục đích chỉ vì token có chữ ký hợp lệ.

Một ID token có chữ ký hợp lệ cũng không đồng nghĩa mọi thông tin trong payload là bí mật. Bất kỳ bên nào có token đều có thể đọc claim nếu token chỉ được ký mà không mã hóa. Không đưa dữ liệu nhạy cảm không cần thiết vào claim; không dùng ID token làm nơi lưu thông tin cá nhân vượt quá mục đích xác thực.

## 6. Từ ID token đến phiên đăng nhập của ứng dụng

Sau khi xác minh ID token thành công, client thường tạo phiên đăng nhập cục bộ. Phiên ứng dụng là trạng thái do ứng dụng quản lý; nó không đồng nhất với ID token, access token hoặc phiên SSO tại OP.

Với website có backend, backend có thể tạo session identifier ngẫu nhiên và gửi cho trình duyệt qua cookie có `Secure`, `HttpOnly` và `SameSite` phù hợp. Token được giữ phía máy chủ nếu cần gọi API. Với SPA hoặc ứng dụng mobile, cách lưu trữ phải xét đến nguy cơ XSS, mã độc trên thiết bị, backup, log và khả năng truy cập bộ nhớ. Không lưu token dài hạn trong nơi có thể bị mã không tin cậy đọc; cân nhắc BFF để giữ token phía máy chủ khi kiến trúc cho phép.

Ứng dụng nên tạo định danh tài khoản từ `iss` và `sub`, sau đó ánh xạ sang tài khoản nội bộ theo chính sách. Các claim như `name`, `email` hoặc `picture` phù hợp để hiển thị hoặc đồng bộ hồ sơ khi được cho phép, nhưng không nên dùng làm định danh duy nhất. Nếu `email_verified` không có hoặc là `false`, ứng dụng không được mặc định email đã được OP xác minh.

Đăng xuất cần xử lý phiên ứng dụng và phiên OP theo nhu cầu. Xóa cookie cục bộ kết thúc phiên RP nhưng không nhất thiết kết thúc SSO session tại OP hoặc thu hồi token đã cấp. Nếu cần, ứng dụng thực hiện RP-Initiated Logout và revocation riêng theo chính sách. Tương tự, ID token hết hạn không tự động xóa phiên ứng dụng nếu ứng dụng chưa định nghĩa chính sách vòng đời phiên; ứng dụng cần đặt thời hạn phiên, kiểm tra tái xác thực và xử lý sự kiện đăng xuất phù hợp.

## 7. Claim về mức xác thực và giới hạn suy luận

Một số hệ thống dùng ID token để truyền thêm thông tin về cách OP xác thực người dùng. Các claim này hữu ích khi client cần quyết định có yêu cầu xác thực lại hoặc kiểm tra mức đảm bảo hay không, nhưng chỉ có ý nghĩa khi OP định nghĩa rõ.

- `auth_time` cho biết thời điểm OP xác thực người dùng. Nếu client gửi `max_age`, client phải kiểm tra lần xác thực có đủ mới theo khoảng thời gian yêu cầu.
- `acr` biểu thị Authentication Context Class Reference, thường mô tả mức hoặc ngữ cảnh xác thực. Chuỗi giá trị và ý nghĩa phụ thuộc OP hoặc thỏa thuận giữa các bên.
- `amr` liệt kê phương thức xác thực được dùng theo quy ước của OP, chẳng hạn mật khẩu hoặc OTP. Không nên suy luận mức bảo đảm chỉ từ tên một giá trị nếu không biết cách OP áp dụng.
- `sid` có thể định danh phiên tại OP và hỗ trợ phối hợp logout nếu OP triển khai các cơ chế tương ứng.

Ví dụ, một ứng dụng thanh toán có thể yêu cầu OP xác thực lại trong một khoảng thời gian nhất định trước hành động nhạy cảm. Client gửi `max_age`, sau đó kiểm tra `auth_time`. Nếu lần xác thực đã quá cũ, ứng dụng yêu cầu người dùng xác thực lại. Nếu cần mức xác thực cụ thể, hai bên phải thống nhất giá trị `acr` và ý nghĩa của nó; không tự giả định `acr` cao hơn luôn đồng nghĩa với một phương thức MFA cụ thể.

ID token là ảnh chụp các claim tại thời điểm phát hành. Nó không nhất thiết phản ánh tức thời thay đổi hồ sơ, trạng thái tài khoản, quyền hoặc việc người dùng đã bị quản trị viên khóa sau đó. Những quyết định cần dữ liệu hiện tại phải dùng API hoặc cơ chế kiểm tra trạng thái thích hợp.

## 8. Lỗi bảo mật thường gặp và cách phòng vệ

- **Chỉ decode JWT mà không xác minh chữ ký:** kẻ tấn công có thể sửa payload. Dùng thư viện xác minh chữ ký và khóa lấy từ issuer tin cậy.
- **Không kiểm tra `iss`:** token từ OP khác có thể bị chấp nhận. So khớp issuer chính xác với cấu hình đáng tin cậy.
- **Bỏ qua `aud`:** ID token phát hành cho client khác có thể bị dùng nhầm. Luôn kiểm tra audience chứa đúng client ID và xử lý `azp` khi cần.
- **Chấp nhận `alg: none` hoặc thuật toán tùy ý:** có thể vô hiệu hóa xác minh hoặc tạo nhầm lẫn thuật toán. Dùng allowlist thuật toán và từ chối cấu hình không mong đợi.
- **Không kiểm tra `nonce`:** ID token cũ hoặc token từ giao dịch khác có thể bị phát lại. Lưu nonce theo giao dịch và so khớp khi xác minh.
- **Dùng email làm định danh tài khoản:** email có thể thay đổi hoặc chưa xác minh. Dùng cặp `iss` và `sub` làm định danh liên kết.
- **Gửi ID token đến API:** token có audience và mục đích dành cho client. API phải yêu cầu access token đúng audience.
- **Tin claim `acr`/`amr` không rõ nghĩa:** client có thể đánh giá sai mức xác thực. Chỉ dùng giá trị có định nghĩa và thỏa thuận rõ với OP.
- **Để lộ token trong log, URL hoặc telemetry:** token có thể bị sử dụng lại. Che dữ liệu nhạy cảm, truyền qua TLS và hạn chế nơi lưu token.
- **Dùng ID token như phiên dài hạn:** token có thời hạn và mục đích xác thực cụ thể. Tạo phiên ứng dụng với thời hạn, cơ chế thu hồi và tái xác thực riêng.

## 9. Checklist xác minh ID token

Trước khi tạo phiên đăng nhập, client nên xác nhận:

1. ID token được nhận trong một luồng OIDC hợp lệ có scope `openid` và gắn với giao dịch do client khởi tạo.
2. Issuer đến từ cấu hình hoặc discovery tin cậy; `iss` trong token khớp chính xác.
3. Chữ ký hợp lệ bằng khóa công khai thuộc `jwks_uri` của issuer; thuật toán nằm trong allowlist và khóa phù hợp với `kid`.
4. `aud` chứa đúng client ID; kiểm tra `azp` theo quy tắc OIDC khi có nhiều audience hoặc claim này xuất hiện.
5. `exp` chưa qua, `iat` hợp lý và thời gian máy chủ được đồng bộ với sai lệch cho phép nhỏ.
6. `nonce` khớp với yêu cầu đang chờ nếu client đã gửi nonce; giao dịch không được sử dụng lại.
7. `auth_time`, `acr`, `amr`, `at_hash` hoặc `c_hash` được kiểm tra khi yêu cầu hoặc luồng đang dùng đòi hỏi.
8. Định danh tài khoản dùng `iss` + `sub`; các claim hồ sơ được xử lý theo scope, consent và chính sách riêng tư.
9. Phiên ứng dụng được tạo với cookie hoặc cơ chế lưu trữ an toàn; ID token không được dùng thay access token khi gọi API.
10. Đăng xuất, hết hạn phiên, tái xác thực và thu hồi token có quy trình riêng phù hợp với kiến trúc.

Khi xác minh đúng ID token, client có thể tin cậy rằng OP đã phát hành một tuyên bố xác thực dành cho chính client trong các điều kiện được kiểm tra. Từ bằng chứng đó, ứng dụng mới thiết lập phiên và ánh xạ người dùng; việc truy cập API vẫn dựa trên access token và quyết định ủy quyền của resource server.
