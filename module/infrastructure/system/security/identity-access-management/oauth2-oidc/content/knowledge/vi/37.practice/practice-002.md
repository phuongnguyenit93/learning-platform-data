# Đăng ký client và cấu hình redirect URI chính xác

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi áp dụng authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi cho ứng dụng web, mobile và dịch vụ. Bài thực hành này hướng dẫn đăng ký một OAuth/OIDC client và cấu hình redirect URI sao cho authorization response chỉ được gửi đến callback đã được kiểm soát.

Các bước áp dụng cho mọi ngôn ngữ, framework và nhà cung cấp. Tên trường trong giao diện quản trị có thể khác nhau, nhưng mục đích của client registration, redirect URI, grant type, scope và phương thức xác thực client vẫn tương tự. Không dùng ví dụ chứa placeholder làm credential thật.

## Mục tiêu thực hành

Sau bài này, người học có thể:

- Phân loại ứng dụng thành public client hoặc confidential client dựa trên khả năng bảo vệ credential.
- Chọn grant type và phương thức xác thực client phù hợp.
- Đăng ký redirect URI cụ thể và giải thích vì sao cần exact matching.
- Cấu hình Authorization Code với PKCE `S256`, `state` và OIDC `nonce`.
- Kiểm tra callback và token request có cùng redirect URI theo yêu cầu giao thức.
- Kiểm thử các URI sai, open redirect và cấu hình wildcard không an toàn.
- Ghi lại bằng chứng cấu hình và kết quả kiểm thử mà không làm lộ secret hoặc token.

## Bối cảnh bài tập

Một tổ chức có ứng dụng web tại `https://app.example.test`. Ứng dụng cho phép người dùng đăng nhập qua một OpenID Provider và gọi Orders API. Ta cần đăng ký một client có quyền đọc đơn hàng.

Thông tin giả lập:

| Thuộc tính | Giá trị bài tập |
|---|---|
| Application | Web application / SPA |
| Client type | Public client nếu JavaScript trong browser trực tiếp thực hiện OAuth; confidential client nếu backend thực hiện token exchange và giữ credential. |
| Client ID | `orders-web` |
| Redirect URI | `https://app.example.test/oidc/callback` |
| Grant | Authorization Code |
| PKCE | Bắt buộc, phương pháp `S256` |
| Scope | `openid profile orders.read` |
| Resource/Audience | Orders API đã được cấu hình trong authorization server |
| Client authentication | `none` cho SPA public; phương thức confidential đã đăng ký cho backend client. |

Các domain dùng `.test` và client ID ở đây chỉ phục vụ minh họa. Khi thực hành trong môi trường thật, dùng domain, issuer, client ID và API do tổ chức quản lý.

## Bước 1: xác định loại client

Trước khi tạo registration, xác định nơi mã client chạy và nơi credential được giữ.

| Kiểu ứng dụng | Phân loại thường gặp | Cách xử lý credential |
|---|---|---|
| SPA chạy hoàn toàn trong browser | Public client | Không có client secret; dùng Authorization Code với PKCE. |
| Ứng dụng mobile/native | Public client | Không nhúng secret vào gói ứng dụng; dùng browser bên ngoài và PKCE. |
| Backend web application | Confidential client nếu backend bảo vệ được credential | Dùng secret manager, private key hoặc chứng thư theo phương thức được hỗ trợ. |
| Backend for Frontend (BFF) | OAuth client nằm ở backend | Backend giữ token; browser dùng cookie phiên được bảo vệ. |
| Service-to-service | Confidential workload/client | Dùng Client Credentials hoặc cơ chế ủy quyền phù hợp; không giả lập người dùng. |

Một client secret được nhúng trong JavaScript bundle hoặc mobile package có thể bị trích xuất. Việc đặt tên biến là `client_secret` không biến public client thành confidential client.

Với bài tập này, giả sử SPA trực tiếp chuyển browser đến authorization endpoint và gọi token endpoint. Vì vậy đăng ký `orders-web` là public client, không cấp secret, và yêu cầu PKCE.

## Bước 2: xác định redirect URI hợp lệ

Redirect URI là địa chỉ authorization server dùng để gửi browser trở lại client sau khi người dùng xác thực và xử lý consent. Trong Authorization Code Flow, response thường chứa `code` và `state`.

Đăng ký chính xác URI:

```text
https://app.example.test/oidc/callback
```

Các thành phần cần thống nhất:

- Scheme: `https` trong môi trường web production.
- Host: `app.example.test`.
- Port: port mặc định của HTTPS hoặc port cụ thể đã đăng ký.
- Path: `/oidc/callback`.
- Query: chỉ khai báo nếu ứng dụng thực sự cần và authorization server hỗ trợ đúng URI đó.

Authorization server phải so khớp redirect URI với giá trị đã đăng ký theo quy tắc exact string matching. Không dùng kiểm tra tiền tố, hậu tố, hostname chứa chuỗi con hoặc wildcard rộng. Ví dụ URI dưới đây không được xem là tương đương với URI đã đăng ký:

| URI được gửi trong request | Kết quả mong đợi | Lý do |
|---|---|---|
| `https://app.example.test/oidc/callback` | Chấp nhận | Khớp URI đã đăng ký. |
| `http://app.example.test/oidc/callback` | Từ chối | Scheme khác. |
| `https://app.example.test/oidc/other` | Từ chối | Path khác. |
| `https://app.example.test.attacker.test/oidc/callback` | Từ chối | Host khác. |
| `https://app.example.test@attacker.test/oidc/callback` | Từ chối | Host thực tế là `attacker.test`; phần trước `@` là userinfo. |
| `https://app.example.test/oidc/callback/` | Từ chối | Path có dấu `/` cuối khác. |
| `https://app.example.test/oidc/callback?next=https://outside.test` | Từ chối nếu URI có query này chưa được đăng ký chính xác | Không cho request tự mở rộng callback. |

Không tự chuẩn hóa URI theo cách khiến hai chuỗi khác nhau trở thành cùng một URI được phép. Parser URI chuẩn giúp phân tích scheme/host/path, nhưng quyết định chấp nhận phải theo chính sách registration và exact matching.

### Ngoại lệ loopback cho native app

Với native app dùng loopback redirect, RFC 8252 cho phép port động trong phạm vi ngoại lệ loopback. Ứng dụng có thể mở listener tại `http://127.0.0.1:<port>/callback` hoặc `http://[::1]:<port>/callback`. Ngoại lệ này không cho phép wildcard host/path và không áp dụng cho web client production. Các thành phần còn lại của URI vẫn phải được kiểm tra theo quy tắc loopback của authorization server.

## Bước 3: tạo client registration

Trong giao diện quản trị hoặc API đăng ký client được bảo vệ của authorization server, tạo client mới với các thuộc tính tương đương sau:

| Trường cấu hình | Giá trị đề xuất cho bài tập |
|---|---|
| Client name | `Orders Web` |
| Client ID | `orders-web` hoặc giá trị do server cấp |
| Client type | Public |
| Application type | Web / SPA tùy cách nhà cung cấp phân loại |
| Grant type | Authorization Code |
| Response type | `code` |
| PKCE | Required; `S256` |
| Token endpoint authentication method | `none` cho public client |
| Redirect URI | `https://app.example.test/oidc/callback` |
| Allowed scopes | `openid`, `profile`, `orders.read` |
| Allowed resource | Orders API đã cấu hình |
| Client secret | Không tạo cho SPA public client |

Tên trường có thể khác nhau giữa các authorization server. Đối chiếu ý nghĩa thay vì sao chép tên trường một cách máy móc. Nếu nhà cung cấp tự sinh client ID, lưu chính xác ID được trả về và không tự đặt giá trị trùng registration khác.

Nếu dùng Dynamic Client Registration theo RFC 7591, endpoint registration phải được bảo vệ theo chính sách của authorization server. Không mở endpoint công khai để người lạ tự tạo client, redirect URI và quyền truy cập tùy ý.

### Cấu hình cho backend confidential client

Nếu kiến trúc thực tế dùng backend thực hiện token exchange, đăng ký một confidential client riêng hoặc registration được thiết kế rõ cho backend. Chọn phương thức xác thực mà authorization server hỗ trợ, ví dụ `client_secret_basic`, `private_key_jwt` hoặc mTLS. Lưu secret/private key trong secret manager, KMS hoặc HSM; không đưa credential vào frontend.

Không dùng chung một registration cho SPA và backend nếu hai thành phần có grant, credential hoặc redirect policy khác nhau mà không có lý do kiến trúc và kiểm soát rõ ràng.

## Bước 4: kiểm tra cấu hình trước khi đăng nhập

Trước khi chạy luồng, rà soát các điều kiện:

- Client ID thuộc đúng registration.
- Client được bật Authorization Code grant và response type `code`.
- PKCE được yêu cầu; phương pháp `S256` được hỗ trợ.
- Redirect URI trong ứng dụng khớp chính xác registration.
- Scope chỉ gồm quyền cần thiết.
- Resource/audience trỏ đến Orders API đã cấu hình.
- Client public không có secret nhúng.
- Callback không phải endpoint chuyển hướng mở và không chuyển tiếp query OAuth sang domain khác.
- CORS của token endpoint, nếu SPA gọi trực tiếp, chỉ cho phép origin cần thiết.

Nếu một điều kiện không đúng, dừng kiểm thử và sửa registration hoặc cấu hình ứng dụng qua quy trình quản trị. Không nới lỏng redirect URI để làm request vượt qua lỗi cấu hình.

## Bước 5: chạy Authorization Code với PKCE

Client tạo một giao dịch mới cho mỗi lần đăng nhập:

1. Sinh `code_verifier` bằng bộ sinh số ngẫu nhiên mật mã.
2. Tính `code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))`.
3. Tạo `state` ngẫu nhiên và lưu gắn với transaction đang chờ.
4. Nếu dùng OIDC, tạo thêm `nonce` mới và lưu để kiểm tra ID token.
5. Chuyển browser đến authorization endpoint với `response_type=code`, `client_id`, redirect URI, scope, challenge, `code_challenge_method=S256`, state và nonce nếu áp dụng.

Ví dụ authorization request đã rút gọn:

```http
GET /authorize?
  response_type=code&
  client_id=orders-web&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Foidc%2Fcallback&
  scope=openid%20profile%20orders.read&
  resource=https%3A%2F%2Fapi.example.test%2Forders&
  state=<random-state>&
  nonce=<random-nonce>&
  code_challenge=<base64url-sha256-challenge>&
  code_challenge_method=S256
```

Tham số `resource` chỉ dùng khi authorization server hỗ trợ Resource Indicators và resource đã được cấu hình. Ví dụ có `openid` và `nonce` vì minh họa OIDC. Với OAuth thuần, không gửi tham số OIDC nếu không cần.

Sau khi xác thực và consent, authorization server chuyển browser về redirect URI đã đăng ký với `code` và `state`. Client phải so khớp state với transaction đang chờ trước khi đổi code. Nếu state sai, thiếu hoặc transaction đã hết hạn/đã dùng, dừng quy trình.

Token request gửi authorization code và verifier gốc:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=orders-web&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fapp.example.test%2Foidc%2Fcallback&
code_verifier=<original-random-verifier>
```

Public client không gửi client secret. `redirect_uri` trong token request phải phù hợp với URI đã dùng trong authorization request và ràng buộc của authorization server. Không gửi challenge thay cho verifier.

Authorization server kiểm tra code, client, redirect URI, thời hạn, trạng thái sử dụng một lần và PKCE verifier. Khi thành công, server phát access token và có thể phát ID token nếu đây là OIDC flow.

## Bước 6: kiểm tra token sau khi đổi code

Với OIDC, client xác minh ID token theo issuer, chữ ký/thuật toán được phép, audience chứa client ID, thời hạn và nonce đã gửi. Khi có nhiều audience, áp dụng quy tắc `azp` phù hợp. Không chỉ decode payload rồi tin claim.

Resource server xác minh access token theo hợp đồng của API: issuer, chữ ký hoặc introspection, audience/resource, thời hạn, scope và các ràng buộc bổ sung. Access token dành cho Orders API không được tự động chấp nhận tại Billing API chỉ vì cùng issuer.

Không gửi ID token đến resource server như access token. ID token là assertion xác thực dành cho OIDC client; access token là credential ủy quyền dành cho resource server.

## Bước 7: kiểm thử redirect URI và callback

Thực hiện các ca kiểm thử dương và âm dưới đây ở môi trường development/staging với tài khoản thử nghiệm.

| Mã | Thao tác | Kết quả mong đợi |
|---|---|---|
| R01 | Gửi authorization request với redirect URI đã đăng ký chính xác. | Authorization server tiếp tục luồng. |
| R02 | Thay `https` thành `http`. | Authorization server từ chối redirect URI. |
| R03 | Thay path callback. | Authorization server từ chối. |
| R04 | Thêm dấu `/` cuối hoặc query chưa đăng ký. | Bị từ chối nếu không khớp chính xác registration. |
| R05 | Dùng host gần giống hoặc userinfo để đánh lừa parser. | Bị từ chối; không redirect đến host khác. |
| R06 | Dùng URI của client khác. | Bị từ chối cho client hiện tại. |
| R07 | Gửi request thiếu PKCE khi registration yêu cầu PKCE. | Bị từ chối. |
| R08 | Đổi code với verifier sai. | Token endpoint từ chối. |
| R09 | Đổi lại authorization code đã sử dụng. | Token endpoint từ chối replay. |
| R10 | Callback nhận state sai hoặc không có transaction tương ứng. | Client từ chối và không đổi code. |
| R11 | Callback có tham số `next=https://outside.test`. | Client không chuyển hướng đến domain ngoài. |
| R12 | Token endpoint nhận request từ origin không được CORS cho phép. | Browser không được phép đọc response; CORS không thay thế xác thực client. |
| R13 | Token có audience dành cho API khác. | Resource server từ chối. |
| R14 | Dùng ID token để gọi Orders API. | API từ chối vì sai loại credential/audience. |

Kiểm tra cả phản hồi HTTP, `Location` header, callback thực tế và kết quả token endpoint. Không chỉ dựa vào việc browser cuối cùng hiển thị đúng trang.

## Bước 8: kiểm tra open redirect và rò rỉ dữ liệu

Rà soát callback và các endpoint điều hướng sau đăng nhập. Một endpoint như `/continue?next=...` không được chuyển hướng đến URL tùy ý. Nếu ứng dụng cần đưa người dùng về trang trước đó, dùng mã đích nội bộ được ánh xạ phía server hoặc allowlist cùng origin.

Kiểm thử các giá trị:

```text
next=https://outside.test/
next=//outside.test/
next=https://app.example.test.attacker.test/
next=%2F%2Foutside.test%2F
```

Kết quả mong đợi là request bị từ chối hoặc chuyển về trang mặc định nội bộ. Callback không được chuyển tiếp `code`, `state`, token hoặc query nhạy cảm sang đích khác.

Không ghi authorization code, access token, refresh token, ID token, `code_verifier`, client secret hoặc cookie phiên vào log. Trang callback nên tối giản, tránh tải analytics/script bên thứ ba trước khi xử lý code và áp dụng `Referrer-Policy` phù hợp.

## Bước 9: lưu bằng chứng thực hành

Tạo biên bản thực hành không chứa bí mật với các mục sau:

| Bằng chứng | Nội dung được phép lưu |
|---|---|
| Client registration | Client ID, loại client, grant, phương thức xác thực, môi trường và owner. |
| Redirect URI | URI đã đăng ký và kết quả kiểm tra exact matching. |
| PKCE | Xác nhận `S256` được bật; không lưu verifier hoặc code challenge của phiên thật. |
| Scope/resource | Danh sách scope/resource đã phê duyệt và lý do. |
| Test results | Mã ca kiểm thử, pass/fail, HTTP status và lỗi đã che dữ liệu nhạy cảm. |
| Review | Người thực hiện, người phê duyệt, thời điểm và phiên bản cấu hình. |

Không chụp màn hình hoặc đính kèm log có client secret, private key, authorization code hay token. Nếu giao diện chỉ hiển thị secret một lần, không đưa giá trị đó vào biên bản; ghi nhận rằng secret đã được lưu trong secret manager theo quy trình.

## Bài tập mở rộng

1. Tạo registration riêng cho backend confidential client. So sánh grant, redirect URI và phương thức xác thực với SPA public client.
2. Cấu hình một native client dùng app-claimed HTTPS redirect hoặc custom URI scheme theo nền tảng; giải thích cách PKCE giảm rủi ro code interception.
3. Mô phỏng một open redirect trong môi trường thử nghiệm, sau đó sửa bằng mã đích nội bộ/allowlist và chạy lại R11.
4. Thử cấp token cho Orders API và kiểm tra Billing API từ chối token sai audience.
5. Viết runbook rotation credential và quy trình thu hồi registration khi ứng dụng ngừng hoạt động.

## Checklist hoàn tất

- [ ] Đã xác định đúng public/confidential client.
- [ ] Đã đăng ký client với grant và response type cần thiết.
- [ ] Redirect URI đã đăng ký chính xác, không dùng wildcard rộng.
- [ ] Public client yêu cầu PKCE `S256`; không nhúng client secret.
- [ ] `state` được kiểm tra; OIDC `nonce` được xác minh.
- [ ] Token request dùng đúng redirect URI và verifier gốc.
- [ ] ID token và access token được xác minh/được dùng đúng mục đích.
- [ ] Callback không có open redirect và không chuyển tiếp code/token.
- [ ] Đã chạy các ca kiểm thử âm R02–R14 phù hợp với cấu hình.
- [ ] Log, screenshot và biên bản không chứa credential hoặc token.
- [ ] Registration có owner, scope/resource tối thiểu và quy trình rotation/offboarding.

Đăng ký client và cấu hình redirect URI là bước thiết lập ranh giới tin cậy đầu tiên của OAuth/OIDC. Một registration đúng loại, callback khớp chính xác, Authorization Code với PKCE, state/nonce được xác minh và bộ kiểm thử âm đầy đủ sẽ giúp giảm nguy cơ authorization response bị gửi đến nơi ngoài dự kiến.
