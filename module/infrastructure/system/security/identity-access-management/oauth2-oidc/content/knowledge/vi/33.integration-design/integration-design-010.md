# Tài liệu hóa hợp đồng token và trách nhiệm các bên

Một hệ thống OAuth 2.0 và OpenID Connect (OIDC) có thể gồm nhiều nhóm và nhiều dịch vụ: authorization server phát hành token, client khởi tạo luồng đăng nhập hoặc ủy quyền, resource server bảo vệ API, gateway chuyển tiếp request và nhóm vận hành quản lý khóa cùng phiên. Nếu mỗi bên tự diễn giải claim, scope, thời hạn hoặc cách thu hồi token, tích hợp có thể hoạt động trong trường hợp bình thường nhưng thất bại khi đổi khóa, nâng phiên bản hoặc xử lý sự cố.

Hợp đồng token mô tả chính xác token nào được phát hành, dùng ở đâu, mang thông tin gì, bên nào được tin cậy và mỗi thành phần phải thực hiện kiểm tra nào. Hợp đồng trách nhiệm xác định ai cấu hình, triển khai, giám sát và xử lý thay đổi. Hai phần này cần được tài liệu hóa cùng nhau để các bên hiểu token theo cùng một cách trong toàn bộ vòng đời.

## 1. Hợp đồng token giải quyết vấn đề gì?

Access token là credential để client truy cập resource server. ID Token của OIDC là assertion về kết quả xác thực dành cho OIDC client. Refresh token được dùng tại authorization server để lấy access token mới. Các token này có mục đích và bên tiêu thụ khác nhau; không thể chỉ dựa vào việc chúng cùng có dạng JWT để sử dụng thay thế cho nhau.

Một hợp đồng tích hợp cần trả lời tối thiểu:

- Ai phát hành token và resource server phải tin issuer nào?
- Token dành cho API hoặc client nào, được biểu diễn qua audience ra sao?
- Token là JWT hay opaque; nếu là JWT thì profile và thuật toán nào được chấp nhận?
- Claim nào bắt buộc, claim nào tùy chọn, kiểu dữ liệu và ngữ nghĩa của từng claim là gì?
- Scope hoặc permission nào cho phép thao tác nào?
- Token sống bao lâu, được làm mới và thu hồi như thế nào?
- Khóa ký được công bố, cache và luân chuyển theo quy trình nào?
- Bên nào chịu trách nhiệm xác minh token, kiểm tra quyền đối tượng, bảo vệ credential và ứng phó sự cố?
- Thay đổi nào tương thích ngược, cần phối hợp ra sao và phiên bản cũ được hỗ trợ đến khi nào?

Hợp đồng phải đủ cụ thể để hai nhóm triển khai độc lập và kiểm thử được. Những câu như “token hợp lệ thì cho phép” hoặc “dùng scope phù hợp” không mô tả được điều kiện xác minh và phân quyền.

## 2. Phân biệt các loại token trong hợp đồng

| Loại token | Mục đích | Bên tiêu thụ chính | Điều cần ghi trong hợp đồng |
|---|---|---|---|
| Access token | Truy cập API hoặc resource server | Resource server | Audience, scope, token profile, claim, thời hạn, cách xác minh và sender constraint |
| ID Token | Thông báo kết quả xác thực cho OIDC client | OIDC client | Issuer, audience là client ID, chữ ký, nonce, thời hạn và các quy tắc OIDC |
| Refresh token | Yêu cầu access token mới | Authorization server | Client được phép dùng, rotation, reuse detection, binding, thu hồi và lưu trữ |
| Authorization code | Đổi lấy token trong Authorization Code Flow | Token endpoint | Client, redirect URI, thời hạn ngắn, dùng một lần và PKCE binding |
| Token Exchange output | Token mới cho resource hoặc ngữ cảnh tiếp theo | Resource server đích | Subject, actor nếu có, requested/issued token type, audience, scope và delegation policy |

Không gửi ID Token đến API thay access token. API phải kiểm tra token theo profile dành cho resource server và audience của chính API. OIDC client phải xác minh ID Token theo OIDC, bao gồm audience dành cho client và `nonce` khi giao dịch có gửi nonce.

Hợp đồng cũng cần nói rõ token format. OAuth không bắt buộc access token là JWT. Với JWT, resource server có thể xác minh chữ ký và claim cục bộ theo profile đã thống nhất. Với opaque token, resource server thường dùng introspection hoặc cơ chế tra cứu trạng thái tin cậy. Không được giả định mọi access token đều có thể decode hoặc mọi token JWT đều là access token.

## 3. Các bên và ranh giới trách nhiệm

Một tích hợp điển hình có các bên sau:

| Bên | Trách nhiệm chính | Không được giả định |
|---|---|---|
| Authorization server / OpenID Provider | Xác thực người dùng khi cần, quản lý consent, xác thực client, phát hành token, công bố metadata/JWKS, refresh và revocation | Không thể tự kiểm tra mọi quy tắc quyền trên từng bản ghi nghiệp vụ của API |
| OAuth/OIDC client | Khởi tạo đúng flow, bảo vệ state/nonce/verifier, giữ token an toàn, gửi đúng token đến đúng API và xử lý lỗi | Không được tự cấp quyền bằng claim do frontend gửi hoặc dùng client secret nhúng trong public client |
| Resource server / API | Xác minh token, issuer, audience, thời hạn, scope, sender binding và quyền trên tài nguyên | Không được chỉ dựa vào việc token được ký hoặc `active=true` để cho phép mọi thao tác |
| API gateway / reverse proxy | Bảo vệ kênh, định tuyến, giới hạn request và chuyển tiếp danh tính đã xác minh theo hợp đồng | Không được làm mất hoặc giả mạo ngữ cảnh chứng thư, issuer, tenant hay client |
| Chủ sở hữu nghiệp vụ/dữ liệu | Định nghĩa quyền, quy tắc sở hữu tài nguyên, tenant boundary và yêu cầu audit | Không nên giao toàn bộ ngữ nghĩa role/scope cho nhóm hạ tầng tự suy đoán |
| Nhóm nền tảng/vận hành | Quản lý chứng thư, khóa, secret, endpoint, cache, giám sát, backup và runbook | Không được lưu token hoặc private key vào log và hệ thống telemetry thông thường |
| Nhóm bảo mật/quản trị | Phê duyệt profile, thuật toán, trust policy, thay đổi rủi ro và quy trình sự cố | Không thay đổi hợp đồng đang dùng mà không thông báo các bên phụ thuộc |

Một tổ chức có thể gộp nhiều vai trò vào cùng một nhóm. Dù vậy, tài liệu vẫn nên nêu rõ vai trò nào đang được thực hiện và ai là người chịu trách nhiệm cuối cùng khi có lỗi hoặc thay đổi.

## 4. Xác định issuer, client và resource server

Issuer là định danh của authorization server đã phát hành token. Resource server phải cấu hình issuer tin cậy và so khớp `iss` theo quy tắc chính xác đã thống nhất. Không tự động tin một issuer mới chỉ vì token chứa URL của issuer đó.

Client ID định danh ứng dụng đã đăng ký. Hợp đồng cần ghi client nào được phép dùng grant type nào, redirect URI nào, phương thức client authentication nào và resource/audience nào được yêu cầu. Public client như SPA hoặc ứng dụng native không thể giữ client secret dùng chung; Authorization Code với PKCE là lựa chọn thông thường. Confidential client cần xác thực tại token endpoint theo phương thức được đăng ký.

Audience xác định resource server hoặc nhóm resource mà token được cấp cho. Hợp đồng nên ghi giá trị `aud` cụ thể cho từng API. Token có audience của Order API không tự động được Shipping API chấp nhận. Nếu token có nhiều audience, phải định nghĩa cách kiểm tra và giới hạn phạm vi chấp nhận.

Ví dụ bảng cấu hình tích hợp:

| Thành phần | Giá trị minh họa | Quy tắc |
|---|---|---|
| Issuer | `https://identity.example.com/` | Chỉ tin issuer đã đăng ký |
| Client ID | `orders-web` | Dùng cho web client đã đăng ký |
| Resource/Audience | `https://api.example.com/orders` | Chỉ Order API chấp nhận access token này |
| Token endpoint | `https://identity.example.com/oauth2/token` | Chỉ gọi qua HTTPS |
| JWKS URI | Lấy từ metadata tin cậy của issuer | Cache và refresh theo chính sách khóa |
| Scope | `orders:read`, `orders:create` | Mỗi endpoint khai báo scope cần thiết |

Các URL và ID trên chỉ là ví dụ. Môi trường development, staging và production cần cấu hình riêng, không dùng lẫn issuer, client ID, redirect URI hoặc khóa giữa các môi trường.

## 5. Tài liệu hóa token profile và claim

Với JWT access token, hợp đồng cần xác định profile. Nếu sử dụng JWT Profile for OAuth 2.0 Access Tokens theo RFC 9068, cần tuân thủ các yêu cầu của profile, bao gồm `typ` phù hợp như `at+jwt` hoặc `application/at+jwt`, các claim bắt buộc và quy tắc xác minh. Nếu dùng profile riêng, phải mô tả rõ khác biệt và tránh khiến resource server nhầm token với ID Token hoặc loại JWT khác.

Một bảng claim có thể có dạng:

| Claim | Bắt buộc? | Kiểu dữ liệu | Ngữ nghĩa và kiểm tra |
|---|---|---|---|
| `iss` | Có theo profile đã chọn | String | Issuer phát hành; phải khớp cấu hình tin cậy |
| `sub` | Theo profile | String | Subject trong phạm vi issuer; không mặc định là email |
| `aud` | Có theo profile | String hoặc array of strings | Phải bao gồm resource server hiện tại |
| `exp` | Có theo profile | NumericDate | Thời điểm hết hạn, Unix time theo giây |
| `iat` | Theo profile | NumericDate | Thời điểm phát hành, Unix time theo giây |
| `jti` | Theo profile/chính sách | String | Định danh token, hữu ích cho audit hoặc denylist nếu có trạng thái |
| `client_id` | Theo profile | String | Client đã yêu cầu token |
| `scope` | Theo profile và chính sách | String | Các scope được cấp, thường phân tách bằng dấu cách |
| `nbf` | Tùy chọn | NumericDate | Token không được sử dụng trước thời điểm này |
| `tenant_id` | Claim mở rộng nếu dùng | String | Tenant context; chỉ tin sau khi xác minh token và membership |
| `act` | Khi dùng delegation | Object | Actor đang hành động thay mặt subject theo chính sách |
| `cnf` | Khi dùng sender constraint | Object | Thông tin ràng buộc bằng chứng người gửi, ví dụ chứng thư hoặc DPoP key |

Không phải mọi hệ thống đều dùng mọi claim trên. Hợp đồng phải đánh dấu rõ claim bắt buộc, tùy chọn, không được phép xuất hiện và hành vi khi thiếu hoặc sai kiểu. Không chỉ ghi “claim tenant” mà cần chỉ rõ tên, namespace, kiểu, issuer được phép phát hành và cách API kiểm tra membership.

### Ví dụ JWT access token

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-17",
  "aud": ["https://api.example.com/orders"],
  "client_id": "orders-web",
  "iat": 1796383000,
  "exp": 1796386600,
  "jti": "token-7f31a2c9",
  "scope": "orders:read orders:create",
  "https://api.example.com/claims/tenant_id": "northwind"
}
```

Ví dụ này minh họa các trường có thể xuất hiện trong một access token. Hệ thống thực tế phải dùng thời điểm, issuer, audience, tên claim và giá trị được định nghĩa trong hợp đồng của mình. Không đưa dữ liệu cá nhân không cần thiết vào payload; chữ ký JWT không mã hóa nội dung.

## 6. Định nghĩa scope và quyền API

Scope cần được mô tả bằng ngôn ngữ nghiệp vụ và ánh xạ đến endpoint hoặc hành động cụ thể. Một danh sách scope chỉ có tên mà không có semantics sẽ khiến client yêu cầu quá rộng hoặc resource server diễn giải khác nhau.

Ví dụ bảng scope:

| Scope | Cho phép | Không mặc nhiên cho phép |
|---|---|---|
| `orders:read` | Đọc đơn hàng mà principal được phép truy cập | Đọc mọi đơn hàng hoặc dữ liệu tenant khác |
| `orders:create` | Tạo đơn hàng trong tenant context hợp lệ | Tạo đơn cho tenant bất kỳ |
| `orders:update` | Cập nhật trường được policy cho phép | Thay đổi quyền sở hữu hoặc tenant của đơn |
| `orders:cancel` | Yêu cầu hủy đơn theo quy tắc nghiệp vụ | Bỏ qua trạng thái đơn hoặc kiểm tra người sở hữu |

Scope thường biểu diễn quyền mà client được cấp ở mức API; membership, role và quyền trên đối tượng có thể cần kiểm tra riêng. Nếu API dùng cả scope và role, tài liệu cần mô tả cách kết hợp, ví dụ scope là điều kiện cần, còn policy theo tenant và object là điều kiện bổ sung.

Không tự động ánh xạ một role rộng như `admin` thành mọi scope. Hãy mô tả ai có thể cấp scope, consent có cần thiết không, scope có được giới hạn theo resource hay tenant không và hành vi khi client yêu cầu scope không được phép.

## 7. Mô tả quy trình cấp, sử dụng và làm mới token

Hợp đồng nên ghi flow được phép cho từng loại client:

| Loại client | Flow thường dùng | Kiểm soát cần tài liệu hóa |
|---|---|---|
| SPA/public browser client | Authorization Code + PKCE | Redirect URI, state, PKCE S256, CORS nếu cần, nơi giữ token và XSS controls |
| Native mobile app | Authorization Code + PKCE qua external user-agent | Claimed HTTPS/custom redirect URI, state, nonce, verifier và secure storage |
| Web app có backend | Authorization Code | Client authentication, redirect URI, session cookie, CSRF và token storage phía server |
| Service-to-service | Client Credentials hoặc Token Exchange | Workload identity, client authentication, audience, scope, TTL và sender constraint |

Không dùng Implicit Grant cho client mới. Public client không được dựa vào client secret nhúng trong JavaScript hoặc gói cài đặt. Hợp đồng phải nói rõ token endpoint, phương thức xác thực client và cách xử lý callback.

### Refresh token

Nếu cấp refresh token, tài liệu cần nêu:

- Client và grant nào được phép nhận refresh token.
- Refresh token có rotation hay không; token cũ được xử lý thế nào sau khi đổi.
- Reuse detection hoạt động ra sao và hệ thống phản ứng thế nào khi phát hiện reuse.
- Refresh token có bị ràng buộc với sender bằng mTLS hoặc DPoP không.
- TTL, idle timeout, absolute lifetime và điều kiện thu hồi.
- Cách xử lý khi người dùng logout, client bị disable hoặc consent bị rút.

Client phải lưu refresh token như credential có giá trị cao, không ghi vào log và không chia sẻ giữa ứng dụng hoặc thiết bị ngoài chính sách. Nếu dùng rotation, client cần xử lý request đồng thời để tránh hai lần refresh cùng sử dụng một token cũ.

### Revocation và introspection

Hợp đồng cần xác định endpoint revocation, client được phép gọi, loại token có thể thu hồi và thời gian hiệu lực của thay đổi. Với JWT tự chứa, resource server xác minh cục bộ có thể tiếp tục chấp nhận token đến khi hết hạn nếu không có cơ chế trạng thái bổ sung. Nếu yêu cầu thu hồi nhanh, có thể cần introspection, denylist, kiểm tra phiên hoặc TTL ngắn.

Với introspection, ghi rõ resource server nào được phép gọi, cách xác thực resource server, ngữ nghĩa `active`, metadata được trả về, cache TTL và hành vi khi endpoint lỗi. `active: true` không thay thế audience, scope hoặc authorization policy của API.

## 8. Hợp đồng xác minh chữ ký và quản lý JWKS

Nếu access token là JWT có chữ ký, tài liệu cần mô tả:

- Thuật toán ký được phép và danh sách bị từ chối.
- Cách lấy issuer metadata và JWKS từ nguồn tin cậy.
- Cách chọn khóa theo `kid`, kiểm tra loại khóa và mục đích sử dụng.
- Thời gian cache JWKS, điều kiện refresh khi gặp `kid` chưa biết và giới hạn retry.
- Quy trình công bố khóa mới, giai đoạn có cả khóa cũ và mới, thời điểm gỡ khóa cũ.
- Quy trình ứng phó khi khóa riêng bị lộ hoặc cần thu hồi khẩn cấp.
- Hành vi khi JWKS endpoint tạm thời không truy cập được.

Không tải khóa từ URL tùy ý do JWT header chỉ định. `kid` chỉ là gợi ý chọn khóa trong JWKS của issuer đã tin cậy; nó không xác nhận token. Resource server phải xác minh chữ ký trước khi tin claim.

Ví dụ quy trình rotation:

1. Authorization server tạo cặp khóa mới và công bố public key trong JWKS.
2. Resource server cập nhật JWKS theo cache policy và có thể nhận diện `kid` mới.
3. Authorization server bắt đầu ký token bằng private key mới.
4. Resource server xác minh token mới bằng public key mới; trong thời gian chuyển tiếp vẫn giữ public key cũ để kiểm tra token còn hạn.
5. Sau khi token cũ hết hạn và thời gian lệch đồng hồ hợp lý đã qua, authorization server gỡ public key cũ.
6. Nếu có sự cố lộ khóa, thực hiện quy trình khẩn cấp riêng thay vì chờ rotation bình thường.

Các mốc thời gian, cache TTL và thời gian giữ khóa cũ phải được ghi cụ thể trong thỏa thuận vận hành, dựa trên TTL token và khả năng cập nhật của resource server.

## 9. Sender constraint và yêu cầu đặc biệt

Nếu hệ thống dùng sender-constrained token, hợp đồng phải chỉ rõ cơ chế và trách nhiệm xác minh:

- **mTLS certificate-bound token:** authorization server ràng buộc token với thumbprint chứng thư, thường qua `cnf.x5t#S256`; resource server phải xác minh client certificate trên TLS connection hoặc nhận metadata đã xác thực từ gateway tin cậy rồi so khớp thumbprint.
- **DPoP-bound token:** client gửi DPoP proof được ký bằng private key tương ứng; resource server xác minh proof, method, URI, thời điểm, `jti`, nonce nếu dùng và thumbprint key liên kết trong `cnf.jkt`.

Không chỉ bật mTLS ở token endpoint rồi giả định mọi access token đều bị ràng buộc. Hợp đồng phải phân biệt client authentication với certificate-bound access token. Tương tự, resource server không được chấp nhận token DPoP-bound như bearer token thông thường khi thiếu proof.

## 10. Hợp đồng lỗi và phản hồi API

Các bên cần thống nhất lỗi ở token endpoint và resource server để client xử lý nhất quán mà không làm lộ chi tiết nội bộ.

| Tình huống | Phản hồi thường dùng | Trách nhiệm xử lý |
|---|---|---|
| Access token thiếu, sai hoặc hết hạn | HTTP 401; có thể kèm `invalid_token` theo Bearer challenge | Client lấy credential mới hoặc yêu cầu đăng nhập lại theo flow |
| Token hợp lệ nhưng thiếu scope | HTTP 403; có thể kèm `insufficient_scope` | Client không retry vô hạn; yêu cầu quyền phù hợp nếu nghiệp vụ cho phép |
| Audience không dành cho API | Từ chối như token không hợp lệ | Client yêu cầu token đúng resource/audience; API không chấp nhận token dành cho API khác |
| Introspection endpoint timeout | Lỗi tạm thời theo chính sách API | Resource server áp dụng fail-closed/fallback đã thống nhất |
| Authorization code đã dùng hoặc PKCE sai | Token endpoint trả lỗi OAuth tương ứng, thường là `invalid_grant` | Client khởi tạo giao dịch mới; không thử lại code cũ vô hạn |
| Client authentication thất bại | Lỗi xác thực client tại token endpoint | Chủ sở hữu client kiểm tra credential/certificate và cấu hình |
| Scope hoặc grant không được phép | Lỗi OAuth phù hợp như `invalid_scope` hoặc `unauthorized_client` | Client điều chỉnh request theo hợp đồng; không tự mở rộng quyền |

Không trả thông tin nhạy cảm trong error description như token có tồn tại hay không, chi tiết chữ ký, khóa nội bộ hoặc dữ liệu tài khoản. Có thể trả correlation ID để nhóm vận hành tra cứu log an toàn.

## 11. Mẫu cấu trúc tài liệu hợp đồng

Một tài liệu tích hợp có thể dùng cấu trúc sau. Các giá trị bên dưới chỉ là ví dụ để minh họa nội dung cần điền.

```yaml
contract:
  name: orders-api-oauth-contract
  version: 1
  environment: production

issuer:
  identifier: https://identity.example.com/
  metadata_source: trusted-issuer-configuration
  jwks_source: issuer-metadata

client:
  client_id: orders-web
  client_type: confidential-web
  grant_types:
    - authorization_code
  pkce: S256
  redirect_uris:
    - https://orders.example.com/oidc/callback

resource:
  audience: https://api.example.com/orders
  token_format: jwt
  token_profile: rfc9068
  accepted_algorithms:
    - RS256

claims:
  required:
    iss: string
    sub: string
    aud: string_or_array
    exp: numeric_date_seconds
    iat: numeric_date_seconds
    client_id: string
    scope: space_delimited_string
  custom:
    tenant_id:
      type: string
      required: true
      meaning: tenant_context_for_this_token

scopes:
  orders:read:
    operations:
      - GET /orders
  orders:create:
    operations:
      - POST /orders

lifecycle:
  access_token_ttl_seconds: 600
  refresh_token_policy: rotation_with_reuse_detection
  revocation_endpoint: configured_by_issuer
  introspection: disabled_for_this_resource

operations:
  jwks_cache_policy: documented_separately
  incident_contact: owning_security_team
  compatibility_window: documented_release_policy
```

Đây là mẫu minh họa cấu trúc, không phải schema chuẩn OAuth có thể dùng nguyên trạng. Các nhóm cần thay giá trị ví dụ bằng cấu hình đã được phê duyệt, định nghĩa rõ thuật ngữ và liên kết đến tài liệu vận hành có thẩm quyền. Không ghi client secret, private key hoặc token thật vào hợp đồng.

## 12. Versioning và quản lý thay đổi hợp đồng

Token contract là giao diện giữa các hệ thống. Thay đổi claim hoặc scope có thể làm hỏng resource server dù endpoint và định dạng JWT không đổi. Hãy phân loại thay đổi trước khi phát hành:

| Loại thay đổi | Ví dụ | Cách phối hợp |
|---|---|---|
| Thêm claim tùy chọn | Bổ sung `department` không bắt buộc | Resource server cũ phải bỏ qua claim không biết; thông báo mục đích và thời điểm |
| Thêm claim bắt buộc | API bắt đầu yêu cầu `tenant_id` | Cần nâng cấp issuer và resource server theo giai đoạn; không phát hành trước khi bên nhận sẵn sàng |
| Đổi kiểu claim | `roles` từ string thành array | Thay đổi không tương thích; cần version hoặc giai đoạn dual-read/dual-write có thời hạn |
| Đổi scope semantics | `orders:read` thay đổi phạm vi dữ liệu | Phải đánh giá quyền hiện có, consent, API và audit; không chỉ đổi mô tả |
| Đổi issuer/audience | Di chuyển authorization server hoặc API | Cần trust migration, token mới, thời gian chuyển tiếp và tắt cấu hình cũ |
| Đổi thuật toán/khóa | Rotation hoặc loại bỏ thuật toán cũ | Theo quy trình key rotation, kiểm tra client và resource server trước khi cutover |
| Giảm TTL hoặc thay refresh policy | Access token ngắn hơn, refresh rotation bắt buộc | Đánh giá tác động client, retry, concurrency và khả năng phục hồi |

Quy tắc tương thích nên được ghi rõ: resource server bỏ qua claim mở rộng chưa biết trừ khi claim đó là điều kiện bắt buộc; không thay đổi kiểu hoặc ngữ nghĩa claim hiện hữu trong cùng phiên bản; scope mới không tự động được cấp cho client cũ; claim bắt buộc mới cần quy trình nâng phiên bản và thời hạn chuyển tiếp.

Mỗi thay đổi nên có chủ sở hữu, lý do, đánh giá rủi ro, danh sách consumer, ngày thông báo, ngày bắt đầu, thời gian hỗ trợ song song, ngày tắt phiên bản cũ và cách rollback. Một thay đổi khẩn cấp vì lộ khóa hoặc credential có thể dùng quy trình riêng, nhưng vẫn cần ghi lại quyết định và phạm vi tác động.

## 13. Kiểm thử hợp đồng giữa các bên

Tài liệu chỉ có giá trị khi có thể chuyển thành kiểm thử. Authorization server và resource server nên chia sẻ bộ test vector hoặc contract tests bao gồm:

- Token hợp lệ với issuer, audience, thời hạn và scope đúng.
- Token sai chữ ký, thuật toán không được phép, `iss` sai hoặc `aud` không dành cho API.
- Token hết hạn, chưa đến `nbf`, claim sai kiểu hoặc thiếu claim bắt buộc.
- ID Token được gửi đến API thay access token.
- Scope thiếu, scope không được cấp hoặc scope mới chưa được consumer hỗ trợ.
- Tenant claim không khớp tenant được yêu cầu và membership đã bị thu hồi.
- JWT có `kid` mới trong giai đoạn rotation, `kid` không biết và JWKS endpoint tạm thời lỗi.
- Token opaque với introspection active/inactive, timeout và response thiếu metadata.
- Token sender-constrained được gửi bằng chứng đúng và sai.
- Refresh rotation, refresh token reuse, revocation và logout.
- Error response không chứa credential hoặc thông tin nội bộ.

Mỗi test vector nên ghi input đã làm sạch, kết quả mong đợi, bên chịu trách nhiệm và phiên bản hợp đồng. Không dùng token production thật trong test, ticket hoặc tài liệu chia sẻ.

## 14. Runbook và vận hành chung

Hợp đồng cần liên kết đến runbook cho các tình huống có thể ảnh hưởng đồng thời nhiều bên:

- **JWKS không truy cập được:** cache còn hiệu lực được dùng trong phạm vi nào, khi gặp `kid` chưa biết xử lý ra sao và khi nào fail closed.
- **Khóa ký bị lộ:** ai có quyền dừng ký, công bố khóa mới, vô hiệu hóa token, cập nhật cache và thông báo resource server.
- **Client secret hoặc private key bị lộ:** ai rotate credential, cập nhật workload, revoke token liên quan và xác minh client cũ đã ngừng hoạt động.
- **Refresh token reuse:** cách khóa token family, kết thúc phiên, ghi audit và yêu cầu người dùng xác thực lại.
- **Sai scope/audience:** nhóm nào cập nhật authorization policy, client registration và resource server contract.
- **Issuer migration:** thời gian tin cậy song song, cách phát hành token mới, xử lý token cũ và thời điểm gỡ trust cũ.
- **Token leakage:** cách khoanh vùng log/trace, revoke credential, làm sạch bản sao và đánh giá dữ liệu cá nhân bị ảnh hưởng.

Định nghĩa mục tiêu vận hành có thể đo được: thời gian tối đa cập nhật JWKS, thời gian phản ánh revocation, thời gian xử lý sự cố khóa, thời gian thông báo thay đổi hợp đồng và thời hạn lưu audit. Không ghi một SLA mà các bên không có khả năng quan sát hoặc thực hiện.

## 15. Những lỗi tài liệu hóa thường gặp

- **Chỉ ghi ví dụ JWT mà không ghi quy tắc xác minh:** consumer có thể hiểu nhầm claim là tùy chọn hoặc tin token từ issuer khác. Ghi rõ profile và các bước kiểm tra.
- **Không chỉ rõ audience:** token có thể bị chấp nhận ở API không phải đích. Mỗi resource server phải có audience được xác định.
- **Gộp ID Token và access token:** dẫn đến API dùng nhầm assertion xác thực làm credential truy cập. Ghi rõ bên tiêu thụ và mục đích của từng token.
- **Scope không gắn với hành động:** client yêu cầu quyền rộng hoặc API diễn giải khác nhau. Lập bảng scope-to-operation và chính sách đối tượng.
- **Không có chủ sở hữu claim tùy chỉnh:** issuer và consumer có thể thay đổi kiểu hoặc nghĩa mà không phối hợp. Mỗi claim cần owner và quy tắc versioning.
- **Bỏ qua refresh/revocation:** client không biết cách logout, rotation hoặc xử lý reuse. Tài liệu hóa vòng đời đầy đủ.
- **Không mô tả JWKS rotation:** resource server có thể từ chối token mới hoặc giữ khóa cũ quá lâu. Ghi cache, overlap và emergency procedure.
- **Không xác định ai kiểm tra quyền tenant/object:** token hợp lệ bị hiểu thành quyền truy cập mọi dữ liệu. Phân định trách nhiệm authorization giữa issuer và API.
- **Không kiểm thử tương thích:** thay đổi claim làm hỏng consumer đang chạy. Dùng contract tests và giai đoạn chuyển tiếp.
- **Đưa secret vào tài liệu:** hợp đồng bị chia sẻ trở thành nguồn rò rỉ credential. Chỉ ghi tên tham chiếu đến secret manager, không ghi giá trị bí mật.

## 16. Checklist hoàn thiện hợp đồng tích hợp

Trước khi kết nối client, authorization server và resource server vào môi trường production, hãy xác nhận:

- [ ] Đã xác định rõ issuer, client ID, resource server và audience của từng API.
- [ ] Đã phân biệt access token, ID Token, refresh token và authorization code theo mục đích và bên tiêu thụ.
- [ ] Đã chọn token format/profile và thuật toán được phép; quy tắc xác minh được mô tả cụ thể.
- [ ] Claim bắt buộc/tùy chọn có kiểu dữ liệu, ngữ nghĩa, owner và hành vi khi thiếu/sai.
- [ ] Claim tùy chỉnh như tenant, actor hoặc sender constraint có namespace và quy tắc kiểm tra rõ ràng.
- [ ] Scope được ánh xạ đến thao tác API, resource và policy đối tượng.
- [ ] Flow được phép cho từng loại client, gồm PKCE, redirect URI, client authentication, state và nonce.
- [ ] TTL, refresh rotation, reuse detection, revocation, introspection và logout được tài liệu hóa.
- [ ] JWKS source, cache, key rotation, unknown `kid` và emergency key compromise có runbook.
- [ ] mTLS/DPoP sender constraint được xác minh ở đúng tầng và không bị proxy làm mất.
- [ ] API kiểm tra tenant membership và object-level authorization ngoài việc xác minh token.
- [ ] Error model, HTTP status, retry policy và correlation ID đã được thống nhất.
- [ ] Versioning, tương thích ngược, thời gian chuyển tiếp, rollback và ngày tắt hợp đồng cũ được ghi rõ.
- [ ] Ma trận trách nhiệm và liên hệ vận hành của từng bên đã được xác nhận.
- [ ] Contract tests bao phủ token hợp lệ, token sai, rotation, revocation, scope và sender constraint.
- [ ] Không có token, client secret, private key hoặc dữ liệu cá nhân không cần thiết trong tài liệu, log hay test fixture.

Hợp đồng token tốt biến những giả định ngầm giữa các nhóm thành quy tắc có thể đọc, kiểm thử và vận hành. Khi issuer, client và resource server thống nhất về loại token, claim, audience, scope, vòng đời, khóa và trách nhiệm, tích hợp OAuth/OIDC sẽ dễ thay đổi hơn mà vẫn giữ được ranh giới bảo mật và khả năng truy vết.
