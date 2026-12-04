# JWT validation tại API khi dùng token tự chứa

Trong OAuth 2.0, resource server là API hoặc dịch vụ bảo vệ tài nguyên. Client gửi access token đến resource server để chứng minh request được cấp quyền. Một access token có thể là token tự chứa (self-contained token), thường được biểu diễn bằng JWT có chữ ký. Resource server có thể xác minh JWT bằng khóa công khai của authorization server mà không cần gọi authorization server ở mỗi request.

Khả năng tự xác minh giúp giảm độ trễ và giảm phụ thuộc vào mạng khi xử lý request. Đổi lại, resource server phải kiểm tra đầy đủ chữ ký, issuer, audience, thời hạn, loại token và quyền. Chỉ giải mã Base64URL rồi đọc claim không phải là xác minh. JWT hợp lệ về chữ ký cũng chưa chắc được phép gọi API: token còn phải dành cho API hiện tại và chứa quyền phù hợp với hành động, tài nguyên cụ thể.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này tập trung vào quy trình xác minh JWT access token tại API khi authorization server phát hành token tự chứa. Các nguyên tắc áp dụng cho web API, mobile backend, microservice và API gateway; không phụ thuộc Java, Spring hoặc một framework cụ thể.

## JWT tự chứa là gì?

JWT (JSON Web Token) là định dạng biểu diễn một tập claim. Một JWS compact token thường có ba phần được mã hóa Base64URL và ngăn cách bằng dấu chấm:

~~~text
header.payload.signature
~~~

- **Header** mô tả thuật toán và thông tin khóa, ví dụ alg và kid.
- **Payload** chứa các claim như iss, sub, aud, exp và scope.
- **Signature** bảo vệ tính toàn vẹn của header và payload theo thuật toán chữ ký đã chọn.

Ví dụ payload minh họa:

~~~json
{
  "iss": "https://identity.example.test/",
  "sub": "user-4821",
  "aud": ["https://api.example.test/orders"],
  "client_id": "orders-web",
  "scope": "orders.read orders.update",
  "iat": 1796400000,
  "exp": 1796400600,
  "jti": "token-id-7f3a"
}
~~~

Payload này chỉ minh họa cấu trúc, không phải token có thể dùng thật. Giá trị claim phải được xác minh theo profile và hợp đồng của issuer.

Base64URL chỉ là cách mã hóa để truyền dữ liệu, không phải mã hóa bí mật. Bất kỳ ai có JWT đều có thể đọc header và payload thông thường. Vì vậy không đưa mật khẩu, khóa bí mật hoặc dữ liệu cá nhân không cần thiết vào payload. Chữ ký bảo vệ tính toàn vẹn và nguồn phát hành; nó không che giấu nội dung.

Một access token tự chứa thường cho phép resource server xác minh cục bộ bằng khóa công khai. Nhưng OAuth 2.0 không bắt buộc mọi access token phải là JWT. Nếu authorization server phát hành opaque token, resource server phải dùng cơ chế đã thỏa thuận, thường là token introspection, thay vì tự giải mã token như JWT.

## Access token khác ID token

Một lỗi nghiêm trọng là chấp nhận ID token như access token. Hai loại token có mục đích và audience khác nhau:

| Đặc điểm | Access token | ID token |
|---|---|---|
| Mục đích | Cho phép client gọi resource server | Cung cấp kết quả xác thực cho OIDC client |
| Audience | API/resource server được phép nhận token | OIDC client có thể kiểm tra kết quả đăng nhập |
| Nơi sử dụng | Authorization header khi gọi API | Phía client để thiết lập ngữ cảnh đăng nhập |
| Quyết định quyền API | Dùng scope/claim được định nghĩa cho API cùng chính sách tài nguyên | Không dùng để cấp quyền gọi API |

Resource server phải yêu cầu access token được phát hành cho chính API của mình. Không chấp nhận ID token chỉ vì nó có chữ ký hợp lệ hoặc chứa sub. Trong triển khai theo JWT access token profile, kiểm tra loại token như typ: at+jwt giúp phân biệt token truy cập với JWT có mục đích khác. Cần áp dụng đúng profile mà issuer và resource server đã thống nhất.

Không suy ra loại token chỉ từ tên claim hoặc việc token có ba phần. Một ID token và access token đều có thể là JWT. Resource server cần xác minh audience, issuer, loại token và các quy tắc của access-token profile.

## Quy trình xác minh theo thứ tự

Một resource server nên dùng thư viện JOSE/OAuth đã được kiểm chứng và cấu hình issuer/key/algorithm theo nguồn tin cậy. Không tự viết thuật toán kiểm tra chữ ký. Quy trình tổng quát:

1. Nhận access token từ đúng cơ chế truyền token, thường là Authorization: Bearer.
2. Kiểm tra cú pháp, kích thước và định dạng token; từ chối token rỗng hoặc vượt giới hạn.
3. Đọc header ở chế độ chưa tin cậy để lấy kid làm gợi ý chọn khóa. Không dùng claim/header chưa xác minh để quyết định quyền.
4. Chọn khóa từ JWKS của issuer đã cấu hình tin cậy; chỉ chấp nhận thuật toán trong allowlist của hệ thống.
5. Xác minh chữ ký mật mã trên toàn bộ header và payload.
6. Kiểm tra iss khớp chính xác issuer được tin cậy.
7. Kiểm tra aud chứa định danh resource server/API hiện tại.
8. Kiểm tra thời gian: exp, nbf nếu có và các ràng buộc hợp lệ của iat; áp dụng clock skew nhỏ.
9. Kiểm tra token type/profile, client và các claim bắt buộc theo chính sách.
10. Kiểm tra scope/permission cho endpoint và hành động được yêu cầu.
11. Kiểm tra quyền trên đối tượng cụ thể, tenant và trạng thái nghiệp vụ.
12. Chỉ thực hiện thao tác khi tất cả kiểm tra cần thiết đều đạt.

~~~mermaid
flowchart TD
    A[Request kèm access token] --> B[Kiểm tra cú pháp và kích thước]
    B --> C[Chọn khóa tin cậy từ JWKS]
    C --> D{Chữ ký hợp lệ?}
    D -- Không --> X[Từ chối 401]
    D -- Có --> E[Kiểm tra iss và aud]
    E --> F[Kiểm tra exp, nbf và iat]
    F --> G[Kiểm tra loại token/profile]
    G --> H[Kiểm tra scope và quyền]
    H --> I[Kiểm tra tenant và đối tượng]
    I --> J{Được phép?}
    J -- Có --> K[Thực hiện API]
    J -- Không --> Y[Từ chối 403]
~~~

Không được bỏ qua một bước chỉ vì gateway phía trước đã xác minh token. Nếu resource server có thể được truy cập trực tiếp, nó phải tự thực thi chính sách xác minh hoặc chỉ nhận request qua một kênh nội bộ được bảo vệ và có hợp đồng tin cậy rõ ràng.

## Xác minh chữ ký và thuật toán

Chữ ký xác nhận payload không bị sửa đổi kể từ khi được ký và cho biết token được tạo bởi bên sở hữu khóa ký tương ứng. Resource server phải:

- Cấu hình allowlist thuật toán được phép, dựa trên profile và cấu hình issuer.
- Từ chối thuật toán none.
- Không tin giá trị alg do token tự khai báo để tự động chọn thuật toán bất kỳ.
- Không cho phép nhầm lẫn giữa thuật toán đối xứng và bất đối xứng hoặc dùng sai loại khóa.
- Kiểm tra loại khóa, use, key_ops và alg trong JWK nếu các trường này được công bố.
- Dùng thư viện JOSE đã được duy trì, hỗ trợ kiểm tra chữ ký và các quy tắc JOSE cần thiết.

Header JWT là dữ liệu không đáng tin cậy cho đến khi chữ ký hợp lệ. kid chỉ là mã gợi ý chọn một khóa trong tập khóa đã tin cậy; không được dùng jku, x5u hoặc URL do token cung cấp để tải khóa tùy ý. Cách làm đó có thể tạo SSRF hoặc khiến API tin khóa do kẻ tấn công kiểm soát.

Nếu header có trường crit, thư viện phải hiểu và xử lý mọi extension được đánh dấu bắt buộc; nếu không hỗ trợ, phải từ chối token. Không tự bỏ qua trường header chưa hiểu.

## Lấy khóa công khai từ JWKS

Authorization server thường công bố tập khóa công khai trong JWKS (JSON Web Key Set). OIDC Discovery hoặc metadata OAuth được cấu hình tin cậy có thể cung cấp jwks_uri. Resource server lấy khóa từ issuer đã được cấu hình hoặc đăng ký ngoài băng; không lấy issuer hoặc JWKS URI từ một token chưa xác minh.

Ví dụ JWKS rút gọn:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-key-2026-02",
      "alg": "RS256",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

kid trong JWT header giúp tìm JWK tương ứng. Sau khi chọn khóa, resource server phải kiểm tra khóa phù hợp với thuật toán và mục đích ký. Không chọn khóa chỉ vì kid trùng nếu loại khóa hoặc thuộc tính của khóa không phù hợp.

Chiến lược cache JWKS:

1. Tải JWKS từ jwks_uri đã tin cậy qua TLS.
2. Cache theo issuer và áp dụng HTTP cache headers/TTL phù hợp.
3. Khi kid chưa có trong cache, có thể làm mới JWKS một lần có giới hạn.
4. Nếu sau khi làm mới vẫn không có khóa phù hợp, từ chối token.
5. Giới hạn tần suất refresh để kẻ tấn công không thể gửi nhiều token với kid ngẫu nhiên và buộc API gọi JWKS liên tục.
6. Có cơ chế xử lý khi JWKS endpoint tạm thời không khả dụng; không chuyển sang chấp nhận chữ ký không xác minh.

### Key rotation

Authorization server có thể xoay khóa ký định kỳ hoặc khi có sự cố. Quá trình an toàn thường công bố khóa mới trong JWKS trước khi bắt đầu ký token bằng khóa đó, giữ khóa cũ đủ lâu để xác minh token đã phát hành, rồi loại bỏ khóa cũ sau khi token tương ứng hết hạn và khoảng đệm cần thiết đã qua.

Resource server cần làm mới JWKS khi gặp kid mới và giữ nhiều khóa hợp lệ trong giai đoạn chuyển tiếp. Nếu khóa cũ bị xâm phạm, issuer có thể phải thu hồi hoặc loại bỏ khóa khẩn cấp; resource server cần cập nhật JWKS nhanh theo chính sách. Không pin cứng một kid duy nhất nếu issuer có quy trình xoay khóa.

## Kiểm tra issuer và audience

iss xác định authorization server phát hành token. Resource server phải so sánh chính xác với issuer đã cấu hình, bao gồm scheme, host, path và quy tắc dấu gạch chéo. Không chấp nhận issuer bất kỳ chỉ vì token được ký bởi một khóa có vẻ hợp lệ.

aud xác định resource hoặc các bên mà token được phát hành cho. API chỉ chấp nhận token nếu audience chứa đúng định danh API đã cấu hình. Không chấp nhận token chỉ vì audience có tên gần giống hoặc thuộc một API khác trong cùng hệ thống.

Ví dụ:

~~~json
{
  "iss": "https://identity.example.test/",
  "aud": ["https://api.example.test/orders"]
}
~~~

Token này chỉ phù hợp với resource server có audience được cấu hình là https://api.example.test/orders. Một token dành cho inventory API không được dùng để gọi orders API, kể cả khi cùng issuer phát hành và chữ ký đều hợp lệ.

Với hệ thống đa tenant, phải xác định rõ issuer và tenant được phép. Không tin tenant ID lấy từ query parameter hoặc header do caller tự đặt nếu nó không được ràng buộc với token và chính sách. Nếu claim tenant là một phần của token profile, xác minh chữ ký trước rồi kiểm tra tenant thuộc danh sách được API cho phép.

## Kiểm tra thời hạn và các claim thời gian

Các claim thời gian thường gặp:

| Claim | Ý nghĩa | Cách xử lý tại resource server |
|---|---|---|
| exp | Thời điểm hết hạn | Từ chối khi thời gian hiện tại đã đến/vượt thời điểm hết hạn, có thể dùng leeway nhỏ theo chính sách |
| nbf | Thời điểm bắt đầu có hiệu lực | Nếu có, không chấp nhận token trước thời điểm này ngoài dung sai |
| iat | Thời điểm phát hành | Kiểm tra giá trị hợp lệ và không nằm quá xa trong tương lai; giới hạn tuổi token nếu profile/chính sách yêu cầu |
| jti | Mã định danh token | Có thể dùng cho audit, denylist hoặc phát hiện phát lại theo thiết kế |

NumericDate trong JWT được tính bằng giây từ Unix epoch UTC. Không so sánh nhầm giây với mili giây. Resource server nên đồng bộ đồng hồ và dùng clock skew leeway nhỏ. Leeway quá lớn khiến token hết hạn vẫn được chấp nhận trong khoảng thời gian dài.

iat không tự quy định tuổi tối đa của mọi access token. Nếu hệ thống yêu cầu token phải mới trong một khoảng cụ thể, cần định nghĩa chính sách rõ ràng. exp vẫn là ranh giới hết hạn bắt buộc theo token profile.

## Kiểm tra loại token và profile access token

JWT có thể được dùng cho nhiều mục đích. Resource server phải biết chính xác profile access token mà authorization server phát hành. Với JWT access token theo RFC 9068, header thường dùng typ: at+jwt và payload có các claim theo profile, bao gồm issuer, subject, audience, thời hạn và client ID.

Các nguyên tắc:

- Chỉ chấp nhận loại token và profile mà API được cấu hình hỗ trợ.
- Nếu profile yêu cầu typ: at+jwt, phải kiểm tra đúng giá trị theo quy tắc của profile.
- Không chấp nhận ID token làm access token.
- Không dùng JWT tùy ý do một dịch vụ khác ký nếu issuer/audience/profile không khớp.
- Nếu token được mã hóa bằng JWE, chỉ xử lý theo cấu hình giải mã và profile đã thỏa thuận; không coi phần mã hóa là thay thế cho kiểm tra issuer, audience, thời hạn và quyền.

Một access token có thể không chứa mọi claim mà ứng dụng mong đợi. Resource server phải dựa trên hợp đồng phát hành token và xử lý trường hợp claim tùy chọn vắng mặt. Không tự suy ra quyền từ sub, email hoặc tên hiển thị.

## Kiểm tra scope và quyền tại API

Sau khi token hợp lệ về mật mã và ngữ cảnh, resource server mới xét quyền. Scope thường biểu diễn quyền client được cấp ở mức API. Ví dụ:

| Endpoint/hành động | Scope tối thiểu minh họa |
|---|---|
| GET /orders | orders.read |
| GET /orders/{id} | orders.read |
| POST /orders | orders.create |
| PATCH /orders/{id} | orders.update |
| DELETE /orders/{id} | orders.delete |

Nếu access token có scope: orders.read orders.update, nó có thể đáp ứng yêu cầu scope của một số endpoint. Tuy nhiên, scope không tự cho phép đọc mọi đơn hàng. API vẫn phải kiểm tra quyền trên đối tượng: người dùng có sở hữu đơn hàng, thuộc tenant được phép, hoặc có vai trò quản trị theo chính sách hay không.

Không nhầm scope với consent hoặc role. Scope là quyền được cấp cho client/resource trong grant; role có thể là dữ liệu phân quyền nội bộ; consent là quyết định/chính sách cho phép chia sẻ dữ liệu hoặc quyền. Mỗi lớp cần được kiểm tra theo mô hình ứng dụng.

Nếu token thiếu scope cần thiết, trả lỗi 403 theo quy ước API và không thực hiện thao tác. Nếu token sai chữ ký, hết hạn, sai issuer/audience hoặc không phải access token hợp lệ, trả lỗi xác thực 401. Không tiết lộ chi tiết nội bộ như khóa nào thất bại hoặc claim nào của người dùng không hợp lệ.

## Pseudocode xác minh JWT access token

Pseudocode dưới đây mô tả thứ tự kiểm tra, không phải một thư viện mật mã tự triển khai:

~~~text
function authorize_api_request(request):
    token = extract_bearer_token(request)
    if token is missing or exceeds configured size:
        return 401

    header = parse_untrusted_jwt_header(token)
    key = trusted_jwks_cache.find(header.kid)
    if key is missing:
        refresh_trusted_jwks_with_rate_limit()
        key = trusted_jwks_cache.find(header.kid)
    if key is missing:
        return 401

    claims = JOSE_LIBRARY.verify_signature(
        token,
        key,
        allowed_algorithms_for_issuer
    )
    if verification_failed:
        return 401

    require_exact_issuer(claims.iss)
    require_expected_audience(claims.aud, this_api)
    require_access_token_profile(header, claims)
    require_not_expired(claims.exp, small_clock_leeway)
    require_not_before_if_present(claims.nbf, small_clock_leeway)
    validate_iat_and_required_claims(claims)

    if not has_required_scope(claims.scope, endpoint_policy):
        return 403
    if not allowed_for_tenant_and_resource(claims, request.resource):
        return 403

    return execute_request()
~~~

Trong triển khai thực tế, thư viện xác minh phải xử lý an toàn các chi tiết JOSE/JWT, bao gồm thuật toán, encoding, key type, claim type và lỗi parse. Pseudocode không thay thế việc cấu hình đúng thư viện.

## JWT tự chứa và bài toán thu hồi

Ưu điểm của JWT tự chứa là resource server có thể xác minh cục bộ trong thời gian token còn hiệu lực. Nhưng vì không hỏi authorization server ở mỗi request, việc thu hồi tức thời có thể khó hơn opaque token được introspect.

Các lựa chọn giảm rủi ro:

- Access token có thời hạn ngắn phù hợp với độ nhạy của API.
- Resource server dùng introspection nếu cần kiểm tra trạng thái token gần thời gian thực.
- Dùng denylist theo jti hoặc cơ chế thu hồi có giới hạn thời gian khi có yêu cầu chặn token cụ thể.
- Dùng sự kiện thu hồi hoặc cơ chế cập nhật trạng thái đáng tin cậy giữa authorization server và resource server.
- Với sự cố khóa ký bị lộ, cập nhật JWKS và chính sách trust khẩn cấp; đánh giá token đã ký bằng khóa bị ảnh hưởng.

Thu hồi refresh token chỉ ngăn client xin access token mới bằng refresh token đó; nó không nhất thiết làm access token JWT đã phát hành mất hiệu lực ngay. Nếu API chỉ kiểm tra chữ ký và exp, token vẫn có thể được chấp nhận đến khi hết hạn. Thiết kế cần chọn trade-off giữa khả năng tự xác minh, độ trễ và nhu cầu thu hồi nhanh.

## Lỗi thường gặp và cách xử lý

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ Base64URL-decode payload rồi tin claim | Kẻ tấn công có thể sửa claim và tự tạo payload giả | Luôn xác minh chữ ký bằng thư viện JOSE |
| Chấp nhận alg: none hoặc thuật toán không mong đợi | Bỏ qua hoặc làm yếu kiểm tra chữ ký | Cấu hình allowlist thuật toán theo issuer |
| Lấy khóa từ URL trong header token | SSRF hoặc tin khóa do kẻ tấn công kiểm soát | Chỉ dùng JWKS URI từ metadata/registration tin cậy |
| Không kiểm tra iss | Chấp nhận token từ issuer không được phép | So khớp issuer chính xác |
| Không kiểm tra aud | Token dành cho API khác được dùng nhầm | Yêu cầu audience của chính resource server |
| Chấp nhận ID token ở API | Nhầm bằng chứng đăng nhập với quyền truy cập API | Kiểm tra access-token profile và audience |
| Không kiểm tra exp/nbf | Token quá hạn hoặc chưa có hiệu lực vẫn được chấp nhận | Kiểm tra claim thời gian và clock skew nhỏ |
| Không cập nhật JWKS khi xoay khóa | Token mới hợp lệ bị từ chối hoặc dùng khóa cũ sai cách | Cache có TTL, refresh có giới hạn và hỗ trợ overlap |
| Chỉ kiểm tra scope mà bỏ qua tenant/object | Người gọi truy cập dữ liệu của tenant hoặc người dùng khác | Kiểm tra quyền trên từng tài nguyên |
| Tin token hợp lệ là đủ cho mọi thao tác | Token có thể thiếu quyền nghiệp vụ | Tách authentication, token validation và authorization |
| Log toàn bộ JWT | Rò rỉ thông tin và bearer credential | Che token, giới hạn log claim và kiểm soát truy cập |

## Ví dụ tổng hợp: Orders API

Một orders-api nhận request từ orders-web:

1. API nhận Authorization: Bearer <access-token> qua TLS.
2. API xác định issuer tin cậy từ cấu hình và lấy JWKS từ metadata đã đăng ký.
3. API dùng kid để chọn khóa phù hợp, kiểm tra thuật toán trong allowlist và xác minh chữ ký.
4. API kiểm tra iss đúng authorization server, aud chứa định danh orders-api, token type là access token theo profile được hỗ trợ.
5. API kiểm tra exp, nbf nếu có, iat và các claim bắt buộc.
6. API kiểm tra scope orders.read cho endpoint đọc đơn hàng.
7. API kiểm tra đơn hàng thuộc tenant mà subject được phép truy cập.
8. Nếu tất cả điều kiện đạt, API trả dữ liệu đã lọc theo quyền; nếu token hợp lệ nhưng thiếu scope hoặc quyền đối tượng, API từ chối 403.

Nếu token được phát hành cho inventory-api, bước audience thất bại và orders-api trả 401. Nếu token đúng audience nhưng thiếu orders.read, API trả 403. Nếu chữ ký không hợp lệ hoặc token đã hết hạn, API không được tiếp tục xử lý chỉ vì request đến từ gateway nội bộ.

## Checklist triển khai

- [ ] Chỉ nhận access token qua kênh và header được quy định; yêu cầu TLS.
- [ ] Giới hạn kích thước token và từ chối định dạng không hợp lệ.
- [ ] Xác minh chữ ký bằng thư viện JOSE được duy trì.
- [ ] Dùng allowlist thuật toán và từ chối none hoặc thuật toán không được cấu hình.
- [ ] Lấy JWKS URI từ issuer metadata/registration tin cậy, không từ token header.
- [ ] Hỗ trợ kid, cache JWKS, key rotation và refresh có rate limit.
- [ ] Kiểm tra chính xác iss và aud của API.
- [ ] Kiểm tra access-token type/profile; từ chối ID token.
- [ ] Kiểm tra exp, nbf nếu có, iat và clock skew.
- [ ] Kiểm tra scope/permission, tenant và quyền trên đối tượng.
- [ ] Phân biệt 401 invalid token với 403 insufficient permission.
- [ ] Có chiến lược thu hồi phù hợp: token lifetime ngắn, introspection, denylist hoặc sự kiện thu hồi.
- [ ] Không ghi token hoặc dữ liệu claim nhạy cảm vào log.
- [ ] Xác minh độc lập tại từng resource server có thể được truy cập trực tiếp.

## Tự kiểm tra

1. Vì sao Base64URL decode JWT không đồng nghĩa với xác minh token?
2. iss, aud, exp, nbf và iat giúp resource server kiểm tra điều gì?
3. Vì sao API không được chấp nhận ID token thay cho access token?
4. kid và JWKS phối hợp như thế nào khi authorization server xoay khóa?
5. Vì sao không được tải jku hoặc x5u tùy ý từ header JWT chưa xác minh?
6. Token có scope orders.read có tự động cho phép đọc mọi đơn hàng không? Vì sao?
7. Thu hồi refresh token có lập tức làm JWT access token đã phát hành mất hiệu lực không?
8. Khi nào resource server nên dùng introspection thay vì chỉ xác minh JWT cục bộ?

Người học nắm vững bài này khi có thể mô tả quy trình xác minh JWT access token từ chữ ký đến quyền trên tài nguyên, xử lý JWKS và key rotation, phân biệt access token với ID token, đồng thời giải thích giới hạn thu hồi của token tự chứa.
