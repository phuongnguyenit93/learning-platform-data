# Không chấp nhận token chỉ vì chữ ký hợp lệ

Chữ ký hợp lệ chỉ chứng minh rằng dữ liệu token không bị thay đổi kể từ khi được ký bằng khóa tương ứng. Nó chưa chứng minh token được phát hành bởi đúng authorization server mà API tin cậy, được phát hành cho API hiện tại, còn hiệu lực, thuộc đúng loại token hoặc chứa quyền cần thiết cho thao tác đang gọi. Resource server (RS) phải xác minh token theo đúng issuer, audience, token profile và chính sách authorization đã thống nhất với authorization server (AS).

Một JWT có thể có chữ ký hoàn toàn hợp lệ nhưng vẫn phải bị từ chối: token được phát hành cho một API khác, token là ID token dành cho client, token đã hết hạn, token bị thu hồi, token có scope không đủ hoặc token bị đánh cắp và phát lại từ thiết bị khác. Vì vậy, xác minh mật mã là một bước trong chuỗi kiểm tra. Chỉ sau khi toàn bộ điều kiện phù hợp, RS mới được sử dụng token để tạo principal và quyết định quyền truy cập.

## 1. Chữ ký chứng minh điều gì và không chứng minh điều gì?

Với JWT dạng JWS, chữ ký được tính trên phần header và payload đã mã hóa. Khi RS xác minh chữ ký bằng public key tin cậy, RS có thể kết luận nội dung được ký không bị sửa đổi và chữ ký tương ứng với private key của cặp khóa đó. Nếu trust anchor được cấu hình đúng, điều này hỗ trợ xác minh token do issuer tương ứng phát hành.

Chữ ký không tự chứng minh:

- Token được phát hành cho đúng API đang nhận request.
- Token còn trong thời hạn sử dụng hoặc chưa bị thu hồi.
- Token là access token chứ không phải ID token hay một JWT khác.
- Người gọi request hiện tại là bên được ràng buộc với token.
- Token chứa scope cần thiết hoặc người dùng có quyền trên tài nguyên cụ thể.
- Tài khoản, tenant hoặc grant vẫn đang ở trạng thái được phép theo chính sách hiện tại.

Ví dụ: một ID token được ký hợp lệ bởi OP có thể chứa `sub`, `iss`, `aud`, `exp`. Nhưng `aud` của nó thường là client ID của ứng dụng đăng nhập. Nếu một API nhận ID token đó làm bearer access token chỉ vì chữ ký đúng, API đã nhầm mục đích và audience của token.

Do đó, nguyên tắc là: **xác minh chữ ký trước, sau đó kiểm tra token có đúng issuer, đúng resource, đúng loại, đúng thời hạn và đúng quyền cho request hay không**. Không có bước nào trong số này được thay thế bởi bước khác.

## 2. Tin đúng issuer và đúng khóa xác minh

Chữ ký chỉ có ý nghĩa nếu public key dùng để xác minh đến từ nguồn tin cậy và được gắn với issuer dự kiến. Nếu RS lấy khóa từ một nguồn do token chưa xác minh chỉ định, kẻ tấn công có thể khiến RS xác minh token bằng khóa do chính họ kiểm soát.

Với JWT access token ký bất đối xứng, RS nên:

1. Lấy issuer dự kiến từ cấu hình hoặc metadata được onboarding và tin cậy trước.
2. Lấy `jwks_uri` từ metadata của đúng issuer qua HTTPS.
3. Đọc `kid` trong JOSE header như dữ liệu chưa tin cậy để chọn ứng viên trong JWKS đó.
4. Kiểm tra loại khóa, mục đích sử dụng, thuật toán và profile token phù hợp.
5. Chỉ chấp nhận thuật toán nằm trong allowlist của RS; không để header `alg` tự quyết định chính sách.
6. Xác minh chữ ký bằng thư viện JOSE/JWT đã được kiểm chứng.

Không lấy `jku`, `x5u` hoặc khóa nhúng trong header token làm trust anchor nếu chúng không được quy định trong một profile tin cậy. Không biến `kid` thành URL, tên file hoặc câu truy vấn không kiểm soát. Khi gặp `kid` chưa biết, RS có thể refresh JWKS một lần có giới hạn từ `jwks_uri` tin cậy để xử lý key rotation; nếu vẫn không có khóa phù hợp thì từ chối token.

### Allowlist thuật toán và loại khóa

RS cần cấu hình thuật toán ký được phép theo issuer và token profile. Ví dụ, nếu hợp đồng chỉ cho phép `RS256` và `ES256`, token khai `HS256`, `none` hoặc thuật toán khác phải bị từ chối. Thuật toán phải tương thích với loại khóa; không sử dụng RSA public key như HMAC secret hoặc ngược lại.

Không tự động hạ cấp sang thuật toán khác khi xác minh thất bại. Không dùng một thư viện tổng quát với chế độ “chấp nhận mọi thuật toán” cho access token. Chọn thư viện có API cho phép chỉ định rõ issuer, audience, key set và allowlist.

## 3. `iss` và `aud` phải phù hợp với resource server

Sau khi chữ ký hợp lệ, RS phải kiểm tra `iss` và `aud` theo hợp đồng token.

- `iss` (issuer) phải khớp chính xác issuer đã cấu hình. Không chỉ so khớp hostname gần giống, không bỏ qua scheme/path và không tự chuẩn hóa giá trị theo cách làm thay đổi định danh issuer.
- `aud` (audience) phải xác định đúng API/resource mà RS đang bảo vệ. Một token dành cho `billing-api` không được chấp nhận tại `orders-api` nếu audience không cho phép.

Ví dụ token đã ký hợp lệ:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "aud": ["billing-api"],
  "exp": 1796400000,
  "scope": "billing.read"
}
```

Nếu request đến `orders-api`, token phải bị từ chối vì audience không chứa `orders-api`, dù chữ ký hợp lệ và issuer đúng. Nếu request đến `billing-api`, RS vẫn phải kiểm tra thời hạn, scope, principal và quyền trên tài nguyên trước khi cho phép.

Một AS có thể phát hành token cho nhiều resource server. RS chỉ chấp nhận audience được dành riêng cho mình hoặc theo quy tắc audience được hợp đồng xác định. Không chấp nhận token chỉ vì nó đến từ cùng issuer.

## 4. Xác định đúng loại token và profile

Một issuer có thể ký nhiều loại JWT: ID token, access token, logout token, token trao đổi nội bộ hoặc assertion cho mục đích khác. Nếu RS chỉ xác minh chữ ký mà không kiểm tra loại token, có thể xảy ra lỗi *cross-JWT confusion*: token hợp lệ cho một mục đích bị sử dụng trong ngữ cảnh khác.

### Không dùng ID token làm access token

ID token chứng minh kết quả xác thực cho OIDC client. Access token đại diện cho quyền truy cập resource server. Chúng có audience, mục đích và quy tắc xử lý khác nhau. RS không được chấp nhận ID token làm bearer access token chỉ vì token có chữ ký hợp lệ, chứa `sub` hoặc có claim `scope` giống mong đợi.

### Kiểm tra token type theo profile

Nếu AS và RS thống nhất dùng JWT Access Token Profile theo RFC 9068, RS phải áp dụng đúng profile đó, bao gồm kiểm tra JOSE header `typ` là `at+jwt` cùng các claim bắt buộc của profile. Không áp đặt `typ=at+jwt` cho mọi JWT access token nếu hệ thống không dùng profile RFC 9068; thay vào đó, phải có hợp đồng token rõ ràng và quy tắc phân biệt loại token tương ứng.

Với token có `typ` hoặc header profile khác, RS phải kiểm tra đúng giá trị đã thỏa thuận. Nếu thiếu hoặc sai token type trong một profile yêu cầu trường đó, từ chối token. Không suy luận token type chỉ từ hình dạng chuỗi hoặc việc payload có `sub`.

| Loại token | Mục đích | Bên tiêu thụ chính | RS có chấp nhận làm access token? |
|---|---|---|---|
| OIDC ID token | Bằng chứng xác thực cho client. | OIDC client. | Không. |
| OAuth access token | Truy cập resource theo audience và quyền. | Resource server. | Có, nếu tất cả kiểm tra hợp đồng đạt. |
| Client assertion JWT | Xác thực client với token endpoint. | Authorization server. | Không. |
| Logout token OIDC | Thông báo sự kiện logout theo back-channel logout. | OIDC relying party. | Không. |

## 5. Kiểm tra thời hạn và trạng thái token

Chữ ký hợp lệ không làm token sống mãi. RS phải kiểm tra các claim thời gian theo profile:

- `exp`: thời điểm hết hạn. Từ chối token khi thời điểm hiện tại đã vượt quá `exp`, có thể áp dụng clock skew nhỏ và cấu hình rõ.
- `nbf`: nếu có, token chưa được sử dụng trước thời điểm này.
- `iat`: thời điểm phát hành. Kiểm tra giá trị hợp lý, không nằm trong tương lai vượt quá clock skew và phù hợp giới hạn tuổi token của hệ thống.

Không dùng thời hạn do client tự gửi hoặc thời gian ở trình duyệt làm căn cứ. Đồng hồ của máy chủ cần được đồng bộ. Clock skew chỉ để xử lý chênh lệch nhỏ giữa các hệ thống; không đặt giá trị lớn để chấp nhận token đã hết hạn trong thời gian dài.

### Hết hạn và thu hồi là hai trạng thái khác nhau

JWT được xác minh cục bộ có thể vẫn qua kiểm tra chữ ký cho đến `exp`, kể cả khi AS đã thu hồi grant, trừ khi RS có cơ chế kiểm tra trạng thái bổ sung. Nếu hợp đồng yêu cầu phát hiện thu hồi sớm, RS có thể dùng introspection, denylist theo token identifier, sự kiện thu hồi hoặc policy state tập trung.

Với opaque token, RS thường dùng introspection theo RFC 7662 và yêu cầu `active=true`. Khi introspection endpoint lỗi hoặc timeout, RS không được tự suy luận token còn active. Hành vi fail-closed hay dùng cache ngắn phải được xác định theo rủi ro; với thao tác nhạy cảm, không xác minh được thì không cấp quyền.

Cache trạng thái token cần TTL không vượt quá thời hạn token và phải cân bằng với yêu cầu thu hồi. Cache `active=true` quá lâu làm tăng khoảng thời gian RS tiếp tục chấp nhận token sau khi grant đã bị thu hồi.

## 6. Kiểm tra scope, principal và quyền nghiệp vụ

Sau khi token đúng issuer, audience, loại và thời hạn, RS mới đánh giá quyền. Các bước này vẫn độc lập:

1. Xác định token đại diện cho người dùng hay workload/client theo grant và hợp đồng.
2. Đọc scope/permission từ token đã xác minh hoặc introspection response đáng tin.
3. So khớp scope chính xác với yêu cầu endpoint và method.
4. Kiểm tra quyền trên tài nguyên cụ thể: tenant, ownership, trạng thái bản ghi, quan hệ người dùng và điều kiện nghiệp vụ.

Ví dụ access token:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "aud": ["orders-api"],
  "exp": 1796400000,
  "scope": "orders.read"
}
```

Token có thể cho phép gọi API đọc đơn hàng trong audience `orders-api`, nhưng không cho phép sửa hoặc hủy đơn nếu thao tác đó cần scope khác. Ngay cả khi có `orders.read`, người dùng chỉ được đọc đơn hàng thuộc tenant hoặc phạm vi dữ liệu được phép.

Parse scope thành các phần tử riêng theo quy ước OAuth; không dùng kiểm tra chuỗi con như `scope.contains("read")`. Cách kiểm tra chuỗi con có thể nhận nhầm `orders.read.all` thành `orders.read` hoặc một scope có tên gần giống. Scope là chuỗi phân biệt chữ hoa/chữ thường; so khớp chính xác theo hợp đồng.

Không mặc định `sub` luôn là người dùng cuối. Với client credentials, token có thể đại diện cho client/workload. `client_id`, `sub`, `act` hoặc claim tùy chỉnh chỉ có ý nghĩa khi profile và AS quy định rõ. Không suy ra quyền quản trị từ email, username hoặc tên nhóm không được xác thực theo hợp đồng.

## 7. Ràng buộc người gửi và chống replay

Bearer token có thể được bên sở hữu token sử dụng. Nếu token bị lấy cắp, kẻ tấn công có thể phát lại nó từ thiết bị khác cho đến khi token hết hạn hoặc bị thu hồi. Với hệ thống có rủi ro cao, cần xem xét sender-constrained token.

### DPoP

DPoP ràng buộc token với một public key của client. Request gửi kèm proof JWT được ký bằng private key tương ứng. RS cần kiểm tra chữ ký proof, method, URI đích, thời điểm, `jti`, nonce nếu profile yêu cầu và mối liên hệ giữa proof key với token (ví dụ claim `cnf.jkt`). Chỉ thấy header `DPoP` không đủ; proof phải hợp lệ và được chống replay.

### Mutual TLS

Với certificate-bound access token, token có thể chứa thumbprint chứng thư client trong `cnf.x5t#S256`. RS kiểm tra chứng thư của kết nối TLS phù hợp với thumbprint trong token. Nếu TLS kết thúc tại reverse proxy, cần bảo đảm proxy xác minh chứng thư và backend chỉ tin thông tin chuyển tiếp từ proxy tin cậy; client Internet không được tự gửi header giả danh chứng thư.

Sender constraint không thay thế issuer, audience, thời hạn, scope hoặc authorization nghiệp vụ. Nếu kẻ tấn công chiếm được cả token và private key/chứng thư tương ứng, cơ chế ràng buộc không còn bảo vệ như dự kiến.

## 8. Các tình huống chữ ký hợp lệ nhưng token vẫn phải bị từ chối

| Tình huống | Vì sao chữ ký vẫn hợp lệ? | Điều kiện khiến RS từ chối |
|---|---|---|
| Token do issuer khác phát hành | Khóa của issuer đó có thể xác minh chữ ký. | `iss` không khớp issuer được tin cậy. |
| Token dành cho API khác | AS đã ký token hợp lệ cho resource khác. | `aud` không chứa API hiện tại. |
| ID token được gửi đến API | ID token được OP ký đúng. | Token type/profile và audience không phải access token cho RS. |
| Token đã hết hạn | Chữ ký không mất hiệu lực khi thời gian trôi qua. | `exp` đã qua. |
| Token chưa có hiệu lực | Chữ ký đúng nhưng `nbf` ở tương lai. | Thời điểm hiện tại chưa đạt `nbf`. |
| Token thiếu scope | AS ký đúng một token có ít quyền. | Scope không đáp ứng endpoint/action. |
| Grant đã bị thu hồi | JWT vẫn có thể xác minh cục bộ đến `exp`. | Introspection/denylist/policy state báo không còn active. |
| Token bị phát lại từ bên gửi khác | Chữ ký vẫn đúng vì token chưa bị sửa. | DPoP/mTLS binding không khớp hoặc proof bị replay. |
| Người dùng không có quyền trên bản ghi | Token có thể hợp lệ và có scope đọc. | Tenant/ownership/resource policy không cho phép. |

Các tình huống này cho thấy RS phải đánh giá ngữ cảnh sử dụng, không chỉ tính toàn vẹn mật mã của token.

## 9. Luồng kiểm tra token có thứ tự

Một quy trình tổng quát có thể biểu diễn như sau:

```text
handle_api_request(request):
    token = extract_expected_credential(request)
    if token is missing:
        reject_401()

    profile = configured_token_profile_for_this_api()
    header = parse_header_as_untrusted_data(token)

    require header.alg in profile.allowed_algorithms
    key = select_key_from_trusted_issuer_jwks(header.kid, profile.issuer)
    claims = verify_signature_with_trusted_library(token, key, profile)

    require claims.iss == profile.expected_issuer
    require profile.resource_audience in claims.aud
    require token_type_matches_profile(header, claims, profile)
    require claims.exp is valid
    require claims.nbf is valid when present
    require claims.iat is plausible

    if profile.requires_online_status:
        require token_is_active_or_not_revoked(token, claims)

    verify_sender_constraint_if_required(request, token, claims)
    principal = build_principal_from_verified_claims(claims, profile)
    require requested_scope_is_present_exactly(principal, request)
    require business_policy_allows(principal, request.resource, request.action)

    allow_request()
```

Đây là giả mã khái niệm; thư viện và profile cụ thể quyết định cách triển khai chi tiết. Không tự viết parser hoặc thuật toán chữ ký. Trong thực tế, có thể dùng middleware/gateway để xác minh token chung, nhưng service vẫn phải kiểm tra quyền trên tài nguyên và không được tin header principal do client bên ngoài tự gửi.

### Phản hồi lỗi

| Lý do từ chối | HTTP thường dùng | Ý nghĩa |
|---|---|---|
| Không có token, token sai chữ ký, issuer/audience/type không đúng, hết hạn hoặc inactive | `401 Unauthorized` | Credential không được chấp nhận cho request. |
| Token hợp lệ nhưng thiếu scope hoặc quyền nghiệp vụ | `403 Forbidden` | Request đã được xác thực nhưng không được phép thực hiện. |
| Không thể kiểm tra trạng thái token theo chính sách fail-closed | Có thể `503 Service Unavailable` | Dịch vụ xác minh không sẵn sàng; không giả định token hợp lệ. |

Không trả token, secret, claim nhạy cảm hoặc chi tiết nội bộ trong error body. Log chỉ ghi mã lý do an toàn và request ID; không ghi giá trị bearer token hoặc proof JWT.

## 10. Checklist triển khai

Trước khi đưa resource server vào môi trường thật, hãy xác nhận:

1. Chữ ký chỉ là một bước; RS còn kiểm tra issuer, audience, token type/profile, thời hạn, scope và policy.
2. Issuer và JWKS được cấu hình từ nguồn tin cậy; không tải khóa từ URL do token header chưa xác minh cung cấp.
3. Thuật toán được allowlist; loại khóa tương thích; từ chối `none`, thuật toán không được phép và token có key không phù hợp.
4. `iss` khớp chính xác và `aud` dành cho resource server hiện tại.
5. ID token, client assertion, logout token và JWT khác không bị chấp nhận thay access token.
6. Nếu dùng RFC 9068, RS áp dụng đầy đủ profile, gồm `typ=at+jwt` và các claim bắt buộc; nếu không, dùng profile đã thỏa thuận.
7. Kiểm tra `exp`, `nbf`, `iat` với clock skew nhỏ và đồng hồ server đồng bộ.
8. Scope được parse và so khớp chính xác; quyền nghiệp vụ kiểm tra tenant, ownership và tài nguyên cụ thể.
9. Có chiến lược thu hồi phù hợp: introspection, denylist, sự kiện hoặc access token lifetime ngắn; cache có TTL phù hợp.
10. Nếu token bị ràng buộc DPoP/mTLS, xác minh proof/chứng thư và không hạ cấp thành bearer token.
11. Khi không thể xác minh token theo chính sách, RS không fail open; phản hồi 401/403/503 phù hợp.
12. Có kiểm thử token ký hợp lệ nhưng sai issuer, sai audience, sai loại, hết hạn, thiếu scope, bị thu hồi, bị replay và không có quyền trên tài nguyên.

Resource server không được chấp nhận token chỉ vì chữ ký hợp lệ. Chữ ký xác nhận tính toàn vẹn dưới một khóa; hợp đồng token mới xác định issuer, resource, loại token, thời hạn và quyền được phép. Sau khi kiểm tra các điều kiện đó, RS vẫn phải áp dụng authorization policy cho từng hành động. Đây là cách ngăn một token hợp lệ bị sử dụng sai ngữ cảnh hoặc vượt quá quyền đã được cấp.
