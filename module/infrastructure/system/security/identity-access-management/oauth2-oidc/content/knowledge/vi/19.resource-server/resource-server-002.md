# Kiểm tra token theo hợp đồng của authorization server

Resource server (RS) là API hoặc dịch vụ bảo vệ tài nguyên bằng access token do authorization server (AS) phát hành. RS phải kiểm tra token theo hợp đồng mà AS và RS đã thống nhất: loại token, issuer, audience/resource, thời hạn, scope, cách xác minh chữ ký hoặc introspection, cùng các ràng buộc bổ sung như sender constraint. Không có một quy tắc “giải mã JWT là đủ” áp dụng cho mọi hệ thống; access token có thể là JWT hoặc opaque token, và mỗi định dạng cần cách kiểm tra phù hợp.

Hợp đồng token mô tả AS phát hành token cho resource nào, claim nào có ý nghĩa, thuật toán/khoá nào được phép, scope biểu diễn quyền gì và cách RS xác định token còn hoạt động. RS chỉ chấp nhận token đáp ứng hợp đồng đó, sau đó tiếp tục kiểm tra quyền nghiệp vụ như quyền sở hữu tài nguyên, tenant, trạng thái tài khoản và điều kiện của thao tác. Token hợp lệ không đồng nghĩa người gọi được phép thực hiện mọi hành động.

## 1. Hợp đồng giữa authorization server và resource server

Trước khi triển khai xác minh, đội vận hành cần xác định rõ hợp đồng token từ cấu hình tin cậy, metadata, tài liệu API và thỏa thuận giữa AS với RS. Hợp đồng tối thiểu cần trả lời:

- **Issuer:** AS nào phát hành token? Giá trị `iss` chính xác là gì?
- **Audience/resource:** token được phát hành cho API hoặc resource nào? RS phải kiểm tra audience nào?
- **Token format/profile:** access token là JWT theo profile nào hay opaque token cần introspection?
- **Signing/verification:** nếu là JWT, thuật toán nào được phép, lấy public key từ JWKS nào và xử lý key rotation ra sao?
- **Thời hạn:** claim thời gian nào bắt buộc, clock skew cho phép bao nhiêu và token có thời hạn tối đa nào?
- **Scope/permission:** mỗi scope có ý nghĩa gì, gắn với endpoint và HTTP method nào?
- **Principal:** token đại diện cho người dùng, workload hay client? Claim nào xác định subject/client?
- **Sender constraint:** token là bearer token hay bị ràng buộc với DPoP key hoặc mTLS certificate?
- **Revocation/status:** RS kiểm tra trạng thái token bằng introspection, denylist, sự kiện thu hồi hay thời hạn ngắn?
- **Failure behavior:** token thiếu claim, sai audience, hết hạn hoặc không thể kiểm tra thì RS phản hồi như thế nào?

Không suy đoán hợp đồng từ tên claim hoặc từ một JWT mẫu. AS có thể phát hành token cho nhiều resource server với audience, scope và claim khác nhau. Một token được chấp nhận ở API A không mặc nhiên hợp lệ ở API B.

## 2. Phân biệt JWT access token và opaque access token

OAuth 2.0 không bắt buộc access token phải là JWT. RS cần biết định dạng theo hợp đồng của AS.

| Đặc điểm | JWT access token | Opaque access token |
|---|---|---|
| Hình dạng | Thường là chuỗi có các phần JOSE/JWT, ví dụ ba phần JWS. | Chuỗi không mang cấu trúc claim có thể đọc trực tiếp. |
| Cách kiểm tra | Xác minh chữ ký bằng khóa tin cậy, sau đó kiểm tra claim. | Gọi introspection endpoint hoặc cơ chế trạng thái do AS cung cấp. |
| Phụ thuộc mạng khi kiểm tra mỗi request | Có thể kiểm tra cục bộ nếu khóa và chính sách đã được cache an toàn. | Thường cần truy vấn AS hoặc cache kết quả introspection. |
| Thu hồi | Khó phản ánh tức thì nếu chỉ xác minh cục bộ; cần chiến lược bổ sung. | AS có thể phản ánh trạng thái `active` qua introspection, tùy cache và triển khai. |
| Khả năng quan sát | Claim có thể đọc được nhưng không được tin trước khi xác minh. | Không thể suy ra nội dung token từ chuỗi. |

Không dùng việc chuỗi token trông giống JWT làm căn cứ lựa chọn phương pháp. Không cố parse opaque token thành JWT. Ngược lại, không gọi introspection chỉ vì token là JWT nếu hợp đồng quy định xác minh cục bộ và không yêu cầu kiểm tra trạng thái trực tuyến. Một số hệ thống kết hợp cả hai cách cho các loại token hoặc mức rủi ro khác nhau.

### Access token không phải ID token

ID token OIDC là bằng chứng xác thực dành cho client, có audience thường là client ID. Access token dành cho resource server và audience phải phù hợp API/resource đang được gọi. RS không được chấp nhận ID token làm access token chỉ vì ID token là JWT có chữ ký hợp lệ. Cần kiểm tra loại token/profile và audience theo hợp đồng; với JWT access token theo RFC 9068, header `typ` được dùng là `at+jwt`.

## 3. Xác minh JWT access token

Nếu AS phát hành JWT access token, RS cần dùng thư viện JOSE/JWT đáng tin cậy để xác minh chữ ký và claim. Không tự viết thuật toán mật mã, không chỉ Base64URL decode payload rồi tin nội dung.

Quy trình tổng quát:

1. Nhận bearer token từ header `Authorization` hoặc cơ chế sender-constrained đã thống nhất.
2. Xác định issuer và profile token được phép từ cấu hình tin cậy, không lấy trust anchor từ token chưa xác minh.
3. Đọc JOSE header như dữ liệu chưa tin cậy để chọn ứng viên `alg`/`kid` trong allowlist và JWKS tin cậy.
4. Từ chối thuật toán ngoài allowlist, `alg: none`, loại khóa không tương thích hoặc header yêu cầu tải khóa từ URL tùy ý.
5. Xác minh chữ ký trên signing input nguyên gốc bằng khóa công khai phù hợp.
6. Kiểm tra `iss`, `aud`, thời hạn và các claim bắt buộc theo profile token.
7. Kiểm tra scope/permission, principal và các ràng buộc token khác.
8. Nếu hợp đồng yêu cầu, kiểm tra trạng thái thu hồi hoặc sender constraint.
9. Chỉ sau các bước trên mới tạo security context/principal cho request và thực hiện authorization nghiệp vụ.

### Các trường cần kiểm tra

| Claim/header | Kiểm tra | Lý do |
|---|---|---|
| `iss` | Khớp chính xác issuer tin cậy đã cấu hình. | Ngăn chấp nhận token từ issuer khác hoặc issuer giả. |
| `aud` | Chứa định danh resource server/API hiện tại theo hợp đồng. | Ngăn token phát hành cho API khác bị dùng lại. |
| `exp` | Token chưa hết hạn; áp dụng clock skew nhỏ, có giới hạn. | Giới hạn thời gian sử dụng token. |
| `nbf` | Nếu có, thời điểm hiện tại đã đạt thời điểm token có hiệu lực. | Không chấp nhận token chưa có hiệu lực. |
| `iat` | Hợp lý theo đồng hồ và chính sách; không ở tương lai ngoài clock skew cho phép. | Hỗ trợ kiểm tra token mới phát hành và phát hiện bất thường. |
| `client_id` | Nếu profile yêu cầu, xác định client đã xin token. | Hỗ trợ policy theo client/workload. |
| `sub` | Diễn giải theo loại grant và hợp đồng. | Có thể xác định người dùng hoặc chủ thể; không phải lúc nào cũng có cùng ngữ nghĩa. |
| `scope` | Parse theo định dạng quy định và kiểm tra quyền cần cho endpoint. | Xác định phạm vi ủy quyền. |
| `jti` | Nếu được dùng, áp dụng kiểm tra denylist/replay theo chính sách. | Định danh token để giám sát hoặc thu hồi có chọn lọc. |
| JOSE `alg`, `kid`, `typ` | Thuộc allowlist/profile; `kid` chọn khóa tin cậy; `typ` đúng loại token. | Ngăn algorithm confusion và nhầm ID token/access token. |

Các claim bắt buộc phụ thuộc profile. Nếu AS áp dụng JWT Access Token Profile theo RFC 9068, token có các claim bắt buộc của profile như `iss`, `exp`, `aud`, `sub`, `client_id`, `iat` và `jti`, cùng header `typ=at+jwt`. Không được áp đặt profile RFC 9068 lên một loại token khác nếu AS không tuyên bố tuân thủ profile đó; hãy kiểm tra đúng hợp đồng thực tế.

### Chọn khóa và JWKS

Với JWT ký bất đối xứng, RS lấy khóa công khai từ `jwks_uri` thuộc metadata của issuer đã tin cậy. `kid` trong header chỉ là gợi ý chọn khóa trong tập JWKS đó, không phải bằng chứng tin cậy và không được dùng để tạo URL hoặc đường dẫn. RS cần:

- Chỉ lấy JWKS từ URI tin cậy qua HTTPS.
- Kiểm tra loại khóa, mục đích sử dụng và thuật toán tương thích.
- Chỉ cho phép thuật toán đã cấu hình; không để token tự quyết định thuật toán.
- Cache JWKS theo chính sách; khi gặp `kid` mới, có thể refresh một lần có giới hạn để xử lý key rotation.
- Từ chối token nếu sau refresh không tìm được khóa phù hợp hoặc chữ ký không hợp lệ.

Không dùng public key của một issuer để xác minh token tự khai issuer khác. Không tin `jku`, `x5u` hoặc khóa nhúng do header chưa xác minh cung cấp làm nguồn trust.

## 4. Kiểm tra opaque token bằng introspection

Với opaque access token, RS thường gọi introspection endpoint theo RFC 7662. RS xác thực với AS bằng phương thức đã đăng ký rồi gửi token cần kiểm tra. AS trả metadata về trạng thái và thông tin token mà RS được phép biết.

Ví dụ request:

```http
POST /introspect HTTP/1.1
Host: id.example.com
Authorization: Basic RESOURCE_SERVER_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

token=OPAQUE_ACCESS_TOKEN&token_type_hint=access_token
```

Ví dụ phản hồi đang hoạt động:

```json
{
  "active": true,
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "exp": 1796400000
}
```

Ví dụ chỉ mang tính minh họa; AS quyết định trường nào được trả và cách bảo vệ endpoint. RS phải yêu cầu `active` là `true` và kiểm tra thêm audience, scope, thời hạn, issuer và các claim cần thiết theo hợp đồng. `active: true` chỉ nói token đang hoạt động theo AS; nó không tự chứng minh token có quyền thực hiện mọi thao tác.

Nếu introspection trả `active: false`, thiếu phản hồi hợp lệ hoặc không thể xác minh trạng thái theo yêu cầu bảo mật, RS phải từ chối request. Không coi lỗi mạng hoặc timeout là `active: true`. Endpoint introspection cần được bảo vệ vì người gọi có thể thử kiểm tra trạng thái token; chỉ RS được phép mới nên truy cập.

### Cache kết quả introspection

Gọi introspection cho mọi request có thể tăng độ trễ và tải lên AS. RS có thể cache kết quả trong thời gian ngắn, nhưng TTL cache tạo ra khoảng trễ giữa thời điểm token bị thu hồi và thời điểm RS ngừng chấp nhận token. TTL cần dựa trên rủi ro, thời hạn token và yêu cầu thu hồi. Với thao tác nhạy cảm, có thể cần kiểm tra trực tuyến hoặc cache ngắn hơn.

Không cache `active: true` lâu hơn thời hạn token. Không để cache tồn tại sau `exp`. Khi có sự kiện thu hồi hoặc grant bị vô hiệu hóa, xóa cache liên quan nếu kiến trúc hỗ trợ.

## 5. Audience, resource và scope phải khớp API

Audience xác định token được phát hành cho resource nào; scope biểu diễn phạm vi quyền. Hai kiểm tra này bổ sung nhau:

- **Audience:** token có được phát hành cho API hiện tại không?
- **Scope:** token có quyền cần thiết cho endpoint/action không?
- **Resource policy:** principal có được phép thực hiện thao tác trên tài nguyên cụ thể không?

Ví dụ, access token có:

```json
{
  "aud": ["orders-api"],
  "scope": "orders.read",
  "sub": "user-2481"
}
```

Token này có thể được chấp nhận tại `orders-api` cho thao tác đọc đơn hàng nếu issuer và các điều kiện khác hợp lệ. Nó không được dùng tại `payments-api` nếu audience không chứa resource đó. Nó cũng không cho phép tạo hoặc hủy đơn hàng nếu các thao tác đó yêu cầu scope khác như `orders.write` hoặc `orders.cancel`.

Scope thường là các chuỗi phân tách bằng dấu cách; việc so khớp phải tuân thủ định dạng và phân biệt chữ hoa/chữ thường theo hợp đồng. Không kiểm tra kiểu chuỗi con như `scope.contains("read")`, vì có thể nhầm `orders.read.all` với `orders.read` hoặc nhận scope có tên tương tự. Hãy parse thành tập scope và so khớp chính xác.

Scope không thay thế kiểm tra quyền nghiệp vụ. Ví dụ người dùng có `orders.read` vẫn chỉ được xem đơn hàng thuộc tenant hoặc tài khoản mà họ có quyền truy cập. RS cần kiểm tra quyền sở hữu, tenant, trạng thái đơn hàng, quan hệ người dùng và quy tắc nghiệp vụ sau khi token hợp lệ.

## 6. Principal và ngữ cảnh authorization

Token có thể đại diện cho người dùng, ứng dụng hoặc workload. Cách diễn giải `sub` phụ thuộc grant và profile token:

- Với luồng thay mặt người dùng, `sub` thường nhận diện người dùng hoặc chủ thể mà token đại diện.
- Với client credentials, token đại diện cho client/workload; không nên giả định có người dùng cuối.
- `client_id` xác định client đã xin token, có thể dùng cho policy theo ứng dụng.
- `act` hoặc các claim delegation/actor khác chỉ có ý nghĩa khi profile và AS định nghĩa rõ.
- `tenant`, `groups`, `roles` hoặc claim tùy chỉnh chỉ được tin khi nằm trong hợp đồng và đã được xác minh.

RS nên tạo principal có cấu trúc rõ ràng: issuer, subject/client, audience, scope, tenant hoặc delegation context nếu có. Không lấy email, username hoặc tên hiển thị làm căn cứ duy nhất để nhận diện principal. Không suy ra quyền quản trị chỉ từ tên nhóm hoặc claim tùy chỉnh chưa được thống nhất.

Sau khi xác minh token, RS vẫn cần authorization policy ở cấp endpoint và tài nguyên. Một principal hợp lệ có thể được xác thực nhưng không được phép truy cập một bản ghi cụ thể.

## 7. Sender-constrained token: DPoP và mTLS

Bearer token có thể được bất kỳ bên nào sở hữu token sử dụng. Nếu token bị lộ, kẻ tấn công có thể phát lại token trước khi hết hạn hoặc bị thu hồi. Sender-constrained token bổ sung bằng chứng rằng bên gửi request sở hữu khóa hoặc chứng thư gắn với token.

### DPoP

Với Demonstrating Proof of Possession (DPoP), client tạo proof JWT được ký bằng private key của mình cho request. Access token có thể chứa claim `cnf` với thumbprint của public key, ví dụ `jkt`. RS cần xác minh proof theo DPoP profile, bao gồm chữ ký, method/URI, thời gian, `jti`, nonce nếu áp dụng và sự ràng buộc giữa proof key với token.

Không chỉ kiểm tra rằng header `DPoP` có mặt. Proof cần được xác minh đầy đủ và chống replay theo chính sách. Khi token được cấp dưới dạng DPoP-bound, không chấp nhận nó như bearer token thông thường.

### Mutual TLS

Với certificate-bound access token, token có thể chứa `cnf` với thumbprint chứng thư client như `x5t#S256`. RS xác minh chứng thư của kết nối TLS phù hợp với thumbprint trong token. Nếu TLS kết thúc ở proxy, cần bảo đảm backend nhận được danh tính chứng thư qua một kênh tin cậy và client bên ngoài không thể giả mạo header chuyển tiếp.

Sender constraint giảm rủi ro token bị đánh cắp và phát lại, nhưng không thay thế kiểm tra issuer, audience, thời hạn, scope hoặc quyền nghiệp vụ. Nếu kẻ tấn công chiếm được cả token và private key/chứng thư, cơ chế này không còn bảo vệ được như mong đợi.

## 8. Thu hồi, hết hạn và tính nhất quán

JWT access token được xác minh cục bộ có thể tiếp tục vượt qua kiểm tra chữ ký đến `exp`, kể cả khi AS đã thu hồi grant, trừ khi RS có cơ chế nhận biết trạng thái thu hồi. Opaque token qua introspection có thể phản ánh trạng thái nhanh hơn, nhưng cache có thể làm chậm việc nhận biết. Vì vậy, chiến lược revocation phải là một phần của hợp đồng token.

Các lựa chọn thường gặp:

- **Access token lifetime ngắn:** giảm cửa sổ sử dụng token sau khi quyền bị thu hồi.
- **Introspection:** RS hỏi AS token còn active không; cân nhắc cache TTL và tính sẵn sàng.
- **Denylist theo `jti` hoặc token identifier:** hữu ích cho JWT khi cần chặn có chọn lọc, nhưng cần đồng bộ giữa các instance và thời hạn lưu phù hợp.
- **Sự kiện thu hồi/back-channel:** AS phát sự kiện đến RS hoặc hệ thống policy để vô hiệu cache/phiên liên quan nếu kiến trúc hỗ trợ.
- **Policy version hoặc session/grant state:** RS kiểm tra trạng thái tập trung cho thao tác rủi ro cao.

Khi AS hoặc introspection endpoint không sẵn sàng, hành vi phải được quyết định theo rủi ro. Với thao tác nhạy cảm, fail closed thường phù hợp: không xác minh được token thì không cho truy cập. Nếu hệ thống cho phép dùng cache gần nhất để duy trì khả năng phục vụ, cần đặt TTL ngắn, giới hạn phạm vi và đánh giá rủi ro rõ ràng; không mặc định mọi lỗi mạng đều cho phép tiếp tục.

## 9. Lỗi thường gặp và phản hồi HTTP

RS cần phân biệt lỗi xác thực token với lỗi quyền truy cập:

| Tình huống | Phản hồi thường dùng | Ghi chú |
|---|---|---|
| Không có credential hoặc token | `401 Unauthorized` | Có thể trả `WWW-Authenticate` phù hợp. |
| Token sai chữ ký, sai issuer/audience, hết hạn hoặc inactive | `401 Unauthorized` | Token không được chấp nhận cho request. |
| Token hợp lệ nhưng thiếu scope/quyền | `403 Forbidden` | Danh tính/token được chấp nhận nhưng không đủ quyền. |
| Không thể kiểm tra token theo chính sách fail-closed | Thường `503 Service Unavailable` hoặc phản hồi phù hợp với kiến trúc | Tránh trả 200 hoặc giả định token hợp lệ; không tiết lộ chi tiết nội bộ. |
| Resource không tồn tại hoặc không thuộc phạm vi người gọi | `404 Not Found` hoặc `403 Forbidden` theo chính sách | Cân nhắc không tiết lộ sự tồn tại của tài nguyên. |

Không đưa token, secret, chữ ký hoặc toàn bộ claim nhạy cảm vào response lỗi. Log nên ghi lý do ở mức an toàn như `invalid_audience`, `expired_token`, `insufficient_scope` cùng request ID, nhưng không ghi giá trị token.

## 10. Checklist triển khai resource server

Trước khi đưa API vào môi trường thật, hãy xác nhận:

1. Có hợp đồng token rõ ràng với issuer: format/profile, issuer, audience/resource, scope, principal và revocation.
2. Phân biệt JWT access token, opaque access token và OIDC ID token; không dùng ID token để gọi API.
3. JWT được xác minh bằng thư viện JOSE tin cậy, thuật toán allowlist và JWKS từ issuer tin cậy.
4. Kiểm tra chính xác `iss`, `aud`, `exp`, `nbf`, `iat` và claim bắt buộc theo profile; clock skew nhỏ và được cấu hình rõ.
5. `kid`, loại khóa, `use`, `key_ops`, `alg` và `typ` được kiểm tra theo profile; không tải khóa từ URL tùy ý trong token header.
6. Opaque token được kiểm tra qua introspection endpoint được bảo vệ; yêu cầu `active=true` và kiểm tra các trường còn lại.
7. Cache JWKS/introspection có TTL và chính sách refresh phù hợp với rotation, expiration và revocation.
8. Audience khớp đúng resource; scope được parse và so khớp chính xác, không dùng substring.
9. Authorization nghiệp vụ kiểm tra tenant, ownership, trạng thái và quyền trên tài nguyên cụ thể.
10. Nếu dùng DPoP hoặc mTLS, xác minh proof/chứng thư và ràng buộc với token; không hạ cấp sender-constrained token thành bearer.
11. Có chiến lược thu hồi rõ: lifetime ngắn, introspection, denylist, event hoặc trạng thái tập trung theo rủi ro.
12. Lỗi token trả 401, thiếu quyền trả 403; không log token và không fail open khi không xác minh được theo chính sách.
13. Kiểm thử token sai issuer/audience, chữ ký, thuật toán, thời gian, scope, token bị thu hồi, replay proof và token của API khác.

Resource server chỉ nên chấp nhận access token phù hợp hợp đồng đã thống nhất với authorization server. Với JWT, điều đó có nghĩa xác minh chữ ký bằng khóa tin cậy và kiểm tra đầy đủ claim; với opaque token, kiểm tra trạng thái qua introspection. Sau bước xác minh, RS vẫn phải áp dụng scope và quyền nghiệp vụ cho từng thao tác. Cách làm này ngăn token hợp lệ bị dùng sai resource, sai thời hạn hoặc vượt quá quyền mà người dùng/client đã được cấp.
