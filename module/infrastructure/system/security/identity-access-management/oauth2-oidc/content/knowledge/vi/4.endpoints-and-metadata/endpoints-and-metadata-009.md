# Cache metadata, thay đổi cấu hình và lỗi provider

Trong OAuth 2.0 và OpenID Connect (OIDC), ứng dụng cần biết Authorization Server (AS) cung cấp những endpoint nào, dùng issuer nào và công bố khóa ký ở đâu. Thông tin này thường được lấy qua tài liệu metadata và được lưu cache để giảm số lần truy vấn, tăng tốc xử lý và hạn chế phụ thuộc vào provider trong mỗi request.

Cache giúp hệ thống hoạt động hiệu quả nhưng tạo ra một bài toán vận hành: metadata hoặc khóa có thể thay đổi trong khi client và resource server vẫn đang giữ bản cũ. Provider cũng có thể gặp sự cố mạng, DNS, TLS, quá tải hoặc thay đổi cấu hình ngoài dự kiến. Hệ thống cần xác định dữ liệu nào được cache, thời gian cache bao lâu, khi nào làm mới, cách chuyển đổi cấu hình và hành vi an toàn khi provider không sẵn sàng.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, các vấn đề này gắn trực tiếp với xác minh token, Authorization Code + PKCE, access token, ID token, refresh token, quản lý phiên và truy cập API. Kiến thức áp dụng cho ứng dụng web, SPA, mobile và dịch vụ nói chung; các quyết định triển khai cần dựa trên tiêu chuẩn OAuth/OIDC và khả năng thực tế của provider.

## 1. Metadata trong OAuth 2.0 và OpenID Connect

Metadata là tài liệu mô tả cách client hoặc resource server tương tác với một authorization server/identity provider. Thay vì tự đoán URL endpoint, thuật toán hoặc định dạng phản hồi, thành phần tích hợp đọc metadata từ issuer đã được cấu hình tin cậy.

### OIDC Discovery

OIDC Discovery công bố tài liệu cấu hình OpenID Provider (OP), thường được truy cập tại đường dẫn well-known tương ứng với issuer. Tài liệu thường có các trường:

- `issuer`: định danh chính xác của OP; giá trị này phải khớp issuer mà client tin cậy và claim `iss` trong ID token.
- `authorization_endpoint`: nơi client chuyển trình duyệt đến để bắt đầu đăng nhập hoặc cấp quyền.
- `token_endpoint`: nơi client gửi yêu cầu đổi authorization code hoặc refresh token để nhận token.
- `jwks_uri`: nơi công bố JSON Web Key Set (JWKS) chứa các khóa công khai dùng để xác minh chữ ký token.
- `response_types_supported`, `grant_types_supported`: các loại response và grant mà provider hỗ trợ.
- `subject_types_supported`, `id_token_signing_alg_values_supported`: cách định danh subject và thuật toán ký ID token được công bố.
- `scopes_supported`, `claims_supported`: scope và claim provider công bố hỗ trợ; đây thường là thông tin hỗ trợ khám phá, không phải cam kết mọi client đều được cấp.
- `token_endpoint_auth_methods_supported`: các phương thức xác thực client được hỗ trợ tại token endpoint.
- `userinfo_endpoint`, `end_session_endpoint`, `revocation_endpoint` hoặc các trường khác có thể xuất hiện tùy khả năng provider và tiêu chuẩn liên quan.

Ví dụ rút gọn về cấu trúc tài liệu Discovery:

```json
{
  "issuer": "https://id.example.org",
  "authorization_endpoint": "https://id.example.org/authorize",
  "token_endpoint": "https://id.example.org/token",
  "jwks_uri": "https://id.example.org/keys",
  "userinfo_endpoint": "https://id.example.org/userinfo",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256"],
  "token_endpoint_auth_methods_supported": ["client_secret_basic", "private_key_jwt"]
}
```

Đây chỉ là ví dụ minh họa. Ứng dụng phải dùng giá trị metadata thực tế của issuer đã được phê duyệt, kiểm tra schema và giới hạn những tính năng được phép sử dụng.

### OAuth 2.0 Authorization Server Metadata

OAuth 2.0 Authorization Server Metadata được mô tả trong RFC 8414. Nó công bố thông tin endpoint và khả năng của AS, ví dụ `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, các grant type, response type và phương thức xác thực client được hỗ trợ. OIDC Discovery bổ sung những thông tin phục vụ xác thực danh tính như subject, claim và thuật toán ký ID token.

Không phải mọi authorization server chỉ hỗ trợ OAuth đều là OpenID Provider. Nếu client cần xác thực người dùng và ID token, nó cần một provider hỗ trợ OIDC cùng các quy tắc xác minh tương ứng. Metadata OAuth không tự biến một access token thành bằng chứng đăng nhập.

### Metadata khác với cấu hình client

Metadata mô tả khả năng và endpoint của provider. Client registration lại mô tả một ứng dụng cụ thể: `client_id`, redirect URI, loại client, phương thức xác thực, grant/response type, scope được phép và chính sách liên quan. Hai nhóm dữ liệu có vòng đời khác nhau.

Ví dụ, provider có thể hỗ trợ nhiều phương thức xác thực client, nhưng một client chỉ được đăng ký dùng `private_key_jwt`. Client không được suy luận rằng mọi phương thức được công bố đều được phép cho registration của mình.

## 2. Vì sao phải cache metadata và JWKS?

Client có thể cần metadata khi khởi tạo hoặc khi cấu hình provider thay đổi. Resource server cần khóa công khai để xác minh JWT. Tải metadata và JWKS cho mọi request sẽ làm tăng độ trễ, tải lên provider và tạo thêm điểm phụ thuộc mạng.

Cache mang lại một số lợi ích:

- Giảm số lần gọi Discovery endpoint và JWKS URI.
- Giảm độ trễ khi xác minh ID token hoặc access token dạng JWT.
- Giảm tải cho provider, đặc biệt khi hệ thống có nhiều instance và lượng request lớn.
- Cho phép các instance tiếp tục dùng dữ liệu tin cậy đã tải trước trong một khoảng thời gian khi provider tạm thời không truy cập được.

Tuy nhiên, cache cũng có rủi ro:

- Metadata cũ có thể trỏ đến endpoint không còn hoạt động hoặc thuật toán không còn được chấp nhận.
- JWKS cũ có thể không chứa khóa mới sau khi provider xoay khóa.
- Cache quá lâu làm chậm việc nhận biết khóa bị thu hồi hoặc cấu hình thay đổi.
- Cache không đồng nhất giữa các instance khiến một phần hệ thống chấp nhận token trong khi phần khác từ chối.
- Cơ chế refresh không kiểm soát có thể bị lạm dụng để tạo nhiều request đến provider, gây quá tải hoặc khuếch đại sự cố.

Do đó, cache cần có thời hạn, quy tắc làm mới, cách xử lý lỗi và cơ chế quan sát rõ ràng.

## 3. Những dữ liệu thường được cache

| Dữ liệu | Mục đích | Rủi ro nếu cũ |
|---|---|---|
| OIDC Discovery / AS metadata | Endpoint, issuer, thuật toán và khả năng provider | Endpoint hoặc chính sách đã đổi; client dùng cấu hình lỗi thời |
| JWKS | Khóa công khai xác minh chữ ký JWT | Không xác minh được token ký bằng khóa mới hoặc vẫn tin khóa đã bị loại bỏ |
| Cấu hình client | Client ID, redirect URI, phương thức xác thực, scope và grant | Giao dịch dùng cấu hình cũ hoặc quyền không còn phù hợp |
| Kết quả introspection | Trạng thái và thuộc tính của opaque token | Token đã bị thu hồi vẫn được coi là active trong thời gian cache |
| Discovery theo tenant/issuer | Cấu hình riêng cho từng tổ chức hoặc miền danh tính | Nhầm issuer, dùng endpoint hoặc khóa của tenant khác |

Không nên gộp mọi dữ liệu vào một cache với cùng thời hạn. Metadata và JWKS có thể được cập nhật theo nhịp khác nhau; trạng thái introspection lại phụ thuộc yêu cầu thu hồi nhanh của hệ thống. Mỗi loại cần chính sách riêng.

## 4. Thiết kế cache metadata

### Thời hạn cache và HTTP cache headers

Provider có thể trả các header HTTP như `Cache-Control`, `max-age`, `ETag` và `Last-Modified`. Client nên tôn trọng chính sách cache của endpoint và các giới hạn vận hành đã cấu hình. `max-age` gợi ý thời gian phản hồi có thể được dùng; `ETag` cho phép client gửi `If-None-Match` để hỏi xem tài liệu có thay đổi hay không. Nếu tài liệu chưa thay đổi, provider có thể trả `304 Not Modified` để giảm dữ liệu truyền.

Nếu provider không công bố thời hạn rõ ràng, tổ chức cần đặt thời hạn mặc định có giới hạn dựa trên mức độ thay đổi và yêu cầu bảo mật. Không nên cache vô thời hạn. Cũng không nên đặt TTL quá ngắn khiến mỗi instance liên tục truy vấn provider.

Ví dụ logic cache:

```text
if cached_metadata is fresh:
    use cached_metadata
else:
    fetch metadata from trusted discovery URL
    validate issuer, schema and allowed endpoints
    if response is valid:
        replace cached metadata atomically
    else if bounded stale use is permitted:
        use last-known-good metadata and emit alert
    else:
        fail the operation safely
```

Đây là mô tả logic, không phải một chính sách fail-open chung. Có cho phép dùng metadata cũ khi provider lỗi hay không phải dựa trên loại thao tác, tuổi dữ liệu, mức độ tin cậy và chính sách của hệ thống.

### Làm mới theo yêu cầu và làm mới nền

Có hai cách thường dùng:

- **Làm mới theo yêu cầu:** request đầu tiên sau khi cache hết hạn thực hiện truy vấn provider. Cách này đơn giản nhưng có thể làm request người dùng chậm hoặc đồng loạt gọi provider khi nhiều instance cùng hết hạn.
- **Làm mới nền:** một tiến trình cập nhật metadata trước khi cache hết hạn hoặc theo lịch. Request bình thường dùng bản cache hiện tại; lỗi refresh được ghi nhận và xử lý theo chính sách. Cách này giảm ảnh hưởng đến độ trễ nhưng cần cơ chế quản lý bản mới/cũ.

Trong hệ thống nhiều instance, cần tránh hiện tượng *thundering herd*: nhiều instance cùng tải metadata hoặc JWKS sau một thời điểm hết hạn. Có thể dùng single-flight ở từng instance, khóa phân tán khi phù hợp, jitter thời điểm refresh và giới hạn tốc độ truy vấn.

### Xác minh metadata trước khi thay cache

Không ghi đè cache chỉ vì nhận được HTTP 200. Client cần xác minh:

1. Tài liệu là JSON hợp lệ và có các trường bắt buộc theo profile đang dùng.
2. `issuer` khớp chính xác issuer đã cấu hình tin cậy, bao gồm quy tắc so sánh URL theo tiêu chuẩn; không tự chuẩn hóa tùy tiện để bỏ qua khác biệt.
3. Endpoint sử dụng nằm trong phạm vi được tin cậy và dùng HTTPS theo yêu cầu triển khai.
4. Thuật toán và phương thức xác thực được công bố nằm trong allowlist của ứng dụng.
5. Tài liệu thuộc đúng tenant/provider đã được chọn, không bị trộn với cache của issuer khác.
6. Thay đổi phù hợp với quy trình quản lý cấu hình nếu endpoint, issuer hoặc khả năng bảo mật thay đổi đáng kể.

Không lấy issuer hoặc Discovery URL tùy ý từ tham số do người dùng kiểm soát rồi truy cập tự động. Việc này có thể tạo lỗ hổng SSRF, cho phép ứng dụng truy vấn dịch vụ nội bộ hoặc endpoint độc hại. Với hệ thống đa tenant, cần có quy trình đăng ký/allowlist issuer và giới hạn mạng, DNS, scheme, port cùng redirect khi tải metadata.

## 5. Cache và xoay vòng JWKS

JWKS là tập khóa công khai do provider công bố. JWT thường chứa header `kid` để chỉ ra khóa dùng ký. Resource server lấy JWKS từ `jwks_uri`, chọn khóa phù hợp và xác minh chữ ký theo thuật toán được cấu hình tin cậy.

### Quy trình xác minh với JWKS cache

1. Nhận JWT từ request.
2. Kiểm tra cấu trúc và header ở mức cần thiết; không tin thuật toán chỉ vì token tự khai báo.
3. Tìm khóa có `kid` tương ứng trong JWKS cache của đúng issuer.
4. Nếu tìm thấy, kiểm tra loại khóa, thuật toán, mục đích sử dụng và xác minh chữ ký.
5. Kiểm tra tiếp issuer, audience, thời hạn, loại token và quyền theo hợp đồng.
6. Nếu không tìm thấy `kid`, thực hiện một lần refresh JWKS có kiểm soát rồi thử lại.
7. Nếu khóa vẫn không tồn tại hoặc không hợp lệ, từ chối token và ghi nhận sự kiện an toàn.

### Vì sao cần refresh khi gặp `kid` chưa biết?

Provider có thể xoay khóa ký và bắt đầu phát hành token bằng khóa mới. Resource server còn giữ JWKS cũ sẽ không tìm thấy `kid`. Nếu chỉ chờ TTL hết hạn, token hợp lệ mới có thể bị từ chối trong một khoảng thời gian dài.

Khi gặp `kid` chưa biết, resource server có thể làm mới JWKS sớm một lần. Tuy nhiên, không nên để mỗi request có `kid` lạ đều tạo một lượt tải JWKS. Kẻ tấn công có thể gửi hàng loạt JWT giả với `kid` ngẫu nhiên để ép resource server gọi provider liên tục. Cần:

- Gom các yêu cầu refresh đồng thời thành một lần tải (single-flight).
- Áp dụng thời gian chờ tối thiểu hoặc rate limit giữa các lần refresh.
- Có timeout và giới hạn kích thước phản hồi JWKS.
- Có thể cache ngắn kết quả `kid` không tồn tại để tránh lặp lại truy vấn cho cùng một khóa lạ.
- Sau refresh, nếu `kid` vẫn không có hoặc khóa không phù hợp thì từ chối token.

Cache âm cho `kid` chưa biết phải ngắn và có giới hạn; nếu cache quá lâu, hệ thống có thể bỏ lỡ khóa mới vừa được provider công bố. Cần cân bằng giữa chống lạm dụng và khả năng nhận khóa mới.

### Xoay khóa an toàn

Một quy trình xoay khóa thông thường có giai đoạn chồng lấn:

1. Provider tạo khóa ký mới và công bố khóa công khai mới trong JWKS.
2. Resource server tải JWKS mới và cache cả khóa cũ lẫn khóa mới trong thời gian chuyển tiếp.
3. Provider bắt đầu ký token bằng khóa mới, thường thể hiện bằng `kid` mới.
4. Resource server xác minh token mới bằng khóa mới; token đã phát hành trước đó vẫn có thể cần khóa cũ trong thời hạn còn hiệu lực.
5. Sau khi token ký bằng khóa cũ hết hạn hoặc không còn được chấp nhận theo chính sách, provider loại khóa cũ khỏi JWKS.
6. Resource server cập nhật cache và ngừng tin khóa cũ theo chính sách.

```mermaid
sequenceDiagram
    participant OP as OpenID Provider
    participant RS as Resource Server
    OP->>OP: Tạo khóa ký mới (kid-new)
    OP-->>RS: JWKS gồm khóa cũ và khóa mới
    RS->>RS: Tải và cache JWKS mới
    OP->>OP: Bắt đầu ký token bằng kid-new
    OP-->>RS: JWT có kid-new
    RS->>RS: Chọn khóa mới và xác minh chữ ký
    Note over OP,RS: Giai đoạn chồng lấn để token cũ còn hợp lệ
    OP->>OP: Loại khóa cũ sau thời gian chuyển tiếp
    OP-->>RS: JWKS mới không còn khóa cũ
    RS->>RS: Cập nhật cache theo chính sách
```

Không nên xóa khóa công khai cũ ngay khi provider bắt đầu ký bằng khóa mới, vì access token hoặc ID token cũ có thể vẫn còn hạn. Ngược lại, khi khóa riêng bị lộ, provider có thể cần thu hồi khẩn cấp và hệ thống phải chấp nhận việc token hợp lệ trước đó bị từ chối để giảm nguy cơ giả mạo. Quy trình bình thường và quy trình ứng phó khóa bị xâm phạm có mục tiêu khác nhau.

## 6. Thay đổi cấu hình provider

Provider có thể thay đổi endpoint, chứng thư TLS, khóa ký, thuật toán, chính sách xác thực client, scope hoặc hành vi token. Một thay đổi có thể ảnh hưởng đồng thời đến đăng nhập, đổi code, refresh token, introspection và xác minh API.

### Những thay đổi cần theo dõi

| Thành phần thay đổi | Tác động có thể xảy ra | Việc cần xác minh |
|---|---|---|
| `issuer` | Token mới có `iss` khác; quan hệ tin cậy cũ không còn khớp | Có phải issuer mới được phê duyệt? Cách chuyển tài khoản và trust ra sao? |
| `authorization_endpoint` | Người dùng không thể bắt đầu đăng nhập nếu client vẫn gọi endpoint cũ | Redirect, TLS, client registration và luồng đăng nhập thử nghiệm |
| `token_endpoint` | Đổi code hoặc refresh token thất bại | DNS/TLS, xác thực client, tham số request và phản hồi |
| `jwks_uri` hoặc khóa JWKS | Không xác minh được token mới hoặc chọn sai khóa | Metadata mới, `kid`, thuật toán, giai đoạn chồng lấn và cache |
| Phương thức xác thực client | Token request bị `invalid_client` | Client registration, credential, thuật toán ký hoặc chứng thư |
| Thuật toán ký | Resource server/client có thể từ chối token hoặc chấp nhận thuật toán không mong muốn | Allowlist, khả năng thư viện và kế hoạch chuyển đổi |
| Scope/claim | Ứng dụng thiếu quyền hoặc nhận dữ liệu khác trước | Hợp đồng API, consent, mapping claim và quyền tối thiểu |
| Endpoint introspection/revocation/logout | Quản lý token hoặc phiên thay đổi | Hành vi thu hồi, timeout, xác thực endpoint và khả năng dự phòng |

Không tự suy ra endpoint mới bằng cách nối chuỗi vào domain cũ. Hãy lấy metadata từ nguồn tin cậy hoặc cấu hình đã được provider công bố, xác minh issuer và kiểm tra thay đổi trước khi triển khai.

### Quản lý cấu hình theo phiên bản

Lưu cấu hình provider theo phiên bản hoặc revision để có thể biết instance nào đang dùng cấu hình nào. Một bản cấu hình nên ghi rõ:

- Issuer và nguồn Discovery được phê duyệt.
- Các endpoint được sử dụng và mục đích từng endpoint.
- Thuật toán ký được chấp nhận và cách lấy JWKS.
- Phương thức xác thực client cùng định danh credential, không lưu giá trị secret trong bản cấu hình thông thường.
- Scope, audience, grant và redirect URI được phép.
- TTL cache, thời điểm tải gần nhất và chính sách khi provider không sẵn sàng.
- Chủ sở hữu cấu hình, thời điểm thay đổi và kế hoạch rollback.

Khi triển khai cấu hình mới, có thể kiểm tra ở môi trường thử nghiệm, triển khai canary cho một phần lưu lượng, theo dõi tỷ lệ lỗi rồi mở rộng. Không thay issuer hoặc endpoint trên toàn hệ thống mà chưa xác nhận token, khóa, client registration và dữ liệu tài khoản tương thích.

### Chuyển đổi issuer

Issuer là một định danh bảo mật, không chỉ là tên miền hiển thị. Nếu provider thay issuer, ID token/access token có thể mang `iss` mới và resource server phải xác minh theo trust mới. Không nên tự động chấp nhận cả hai issuer chỉ để khắc phục nhanh mà không có kế hoạch chuyển đổi.

Quy trình có thể cần:

1. Xác minh issuer mới qua kênh quản trị/provider đã tin cậy.
2. Cấu hình riêng metadata và JWKS cho issuer mới.
3. Xác định ứng dụng nào được phép dùng issuer mới và cách liên kết tài khoản.
4. Triển khai kiểm tra token theo từng issuer, không trộn cache hoặc khóa giữa chúng.
5. Chuyển client và resource server theo giai đoạn; theo dõi token còn được phát hành bởi issuer cũ.
6. Ngừng tin issuer cũ sau khi hoàn tất chuyển đổi và xử lý token/phiên còn tồn tại.

Trong hệ thống đa tenant, issuer phải được gắn với tenant hoặc miền danh tính đã đăng ký. Không lấy issuer từ claim của một token chưa xác minh rồi dùng chính issuer đó để tải metadata và xác minh token; điều đó có thể tạo vòng tin cậy sai.

## 7. Provider lỗi: nhận diện và phân loại

Provider có thể lỗi ở nhiều lớp. Phân loại đúng giúp chọn hành động phù hợp thay vì coi mọi lỗi là “không đăng nhập được”.

| Nhóm lỗi | Ví dụ | Ảnh hưởng thường gặp |
|---|---|---|
| DNS/kết nối | Không phân giải tên miền, connection refused, route lỗi | Không truy cập được Discovery, JWKS hoặc endpoint token |
| TLS/chứng thư | Chứng thư hết hạn, hostname không khớp, chuỗi CA không tin cậy | Client phải từ chối kết nối an toàn |
| Timeout/quá tải | Request timeout, HTTP 429, 5xx | Đăng nhập, đổi code, refresh hoặc introspection chậm/thất bại |
| Metadata không hợp lệ | JSON sai, thiếu trường bắt buộc, issuer không khớp | Không thể cập nhật cấu hình tin cậy |
| JWKS không hợp lệ | Không có khóa phù hợp, `kid` chưa biết, khóa sai loại | Không xác minh được chữ ký token |
| Lỗi giao thức/ủy quyền | `invalid_client`, `invalid_grant`, `invalid_scope`, `access_denied` | Yêu cầu bị từ chối do credential, code, quyền hoặc quyết định người dùng |
| Sai cấu hình cục bộ | Redirect URI sai, client ID sai, đồng hồ lệch | Lỗi có thể xuất hiện dù provider vẫn hoạt động |

HTTP 4xx và OAuth error thường không giống lỗi hạ tầng. Ví dụ `invalid_client` có thể do secret sai hoặc phương thức xác thực không khớp; `invalid_grant` có thể do code hết hạn/đã dùng, redirect URI không khớp hoặc refresh token không còn hợp lệ. Cần đọc mã lỗi và ngữ cảnh mà không ghi dữ liệu nhạy cảm.

## 8. Hành vi an toàn khi provider tạm thời không sẵn sàng

Không có một cách xử lý duy nhất cho mọi endpoint. Quyết định phụ thuộc dữ liệu đã cache, độ mới của dữ liệu, loại token và thao tác đang thực hiện.

### Khi Discovery endpoint lỗi

Nếu metadata cache còn trong thời hạn, client có thể tiếp tục dùng bản cache đã xác minh. Nếu cache hết hạn nhưng provider tạm thời không truy cập được, hệ thống có thể cho phép dùng bản **last-known-good** trong một khoảng grace được giới hạn, với điều kiện bản đó đã được xác minh, tuổi dữ liệu nằm trong ngưỡng cho phép và không có tín hiệu cấu hình bị xâm phạm.

Nếu metadata quá cũ, issuer thay đổi không được xác minh hoặc endpoint không còn tin cậy, không nên tự động tiếp tục dùng vô thời hạn. Các thao tác phụ thuộc cấu hình mới phải dừng an toàn và báo lỗi vận hành.

### Khi JWKS endpoint lỗi

Nếu cache có khóa đã được xác minh và token dùng `kid` đang có trong cache, resource server có thể tiếp tục xác minh token theo chính sách độ mới. Nếu token có `kid` mới mà JWKS endpoint không truy cập được, hệ thống không thể xác minh chữ ký bằng khóa chưa biết và phải từ chối token đó.

Không được bỏ qua xác minh chữ ký hoặc chấp nhận token chỉ vì provider đang lỗi. Có thể dùng khóa cũ trong cache cho token đã ký bằng khóa đó nếu khóa vẫn được tin cậy và chưa bị thu hồi; việc tiếp tục tin khóa cũ cần giới hạn theo TTL/grace và quy trình xử lý sự cố.

### Khi token endpoint lỗi

Nếu token endpoint không sẵn sàng, client có thể không đổi được authorization code hoặc refresh token. Không nên tự tạo access token, kéo dài thời hạn token cũ hoặc bỏ qua xác thực client. Người dùng có thể cần thử lại sau khi provider khôi phục; hệ thống nên hiển thị lỗi có thể xử lý và lưu correlation ID để hỗ trợ.

Đặc biệt, không retry mù quáng yêu cầu đổi authorization code. Code thường chỉ dùng một lần. Nếu AS đã xử lý code nhưng phản hồi bị mất trên đường truyền, lần retry có thể nhận `invalid_grant` vì code đã được dùng. Client cần xử lý trạng thái giao dịch không chắc chắn theo thiết kế: kiểm tra xem token response có được lưu an toàn chưa, không log code/token, và nếu không thể khôi phục thì bắt đầu giao dịch đăng nhập mới sau khi xác định giao dịch cũ đã kết thúc.

### Khi introspection endpoint lỗi

Với opaque token, resource server có thể cần introspection để biết token còn active hay không. Nếu endpoint introspection không sẵn sàng và không có kết quả cache còn đủ mới, API không thể chắc chắn token còn hiệu lực. Với tài nguyên nhạy cảm, nên từ chối hoặc trả lỗi phụ thuộc dịch vụ thay vì mặc định token active.

Nếu có cache introspection, TTL phải phản ánh yêu cầu thu hồi. TTL dài làm giảm tải nhưng kéo dài thời gian một token đã bị thu hồi vẫn được chấp nhận. TTL ngắn tăng độ mới nhưng làm hệ thống phụ thuộc provider nhiều hơn.

### Khi revocation hoặc logout endpoint lỗi

Yêu cầu thu hồi thất bại không có nghĩa token đã bị thu hồi. Client cần ghi nhận kết quả, thử lại có kiểm soát theo chính sách và thông báo trạng thái chính xác cho hệ thống quản lý phiên. Nếu credential hoặc token bị lộ, cần có biện pháp cô lập khác trong khi chờ endpoint phục hồi, ví dụ vô hiệu hóa client hoặc chặn quyền tại API khi khả thi.

## 9. Retry, timeout, circuit breaker và dự phòng

### Timeout và retry có giới hạn

Đặt timeout kết nối và timeout đọc phản hồi phù hợp cho từng endpoint. Retry chỉ nên áp dụng với lỗi tạm thời có thể phục hồi, như một số lỗi kết nối hoặc 5xx; dùng exponential backoff và jitter để tránh nhiều client retry cùng lúc. Tôn trọng `Retry-After` khi provider trả về, đồng thời giới hạn tổng thời gian và số lần thử.

Không retry vô hạn hoặc retry mọi lỗi 4xx. Các lỗi `invalid_client`, `invalid_grant`, `invalid_scope` thường cần sửa cấu hình hoặc bắt đầu lại giao dịch, không được giải quyết bằng cách gửi lại cùng yêu cầu liên tục. Với thao tác có tính một lần như đổi authorization code, cần đặc biệt thận trọng khi không biết provider đã xử lý request trước đó hay chưa.

### Circuit breaker

Circuit breaker tạm ngừng gửi request đến endpoint đang lỗi liên tục để tránh làm cạn tài nguyên và khuếch đại sự cố. Sau một khoảng nghỉ, hệ thống cho phép một số request thăm dò; nếu thành công thì mở lại lưu lượng, nếu thất bại thì tiếp tục trạng thái ngắt.

Circuit breaker không phải cơ chế bỏ qua bảo mật. Khi token endpoint hoặc introspection bị ngắt, hệ thống phải thực hiện hành vi đã định nghĩa cho thao tác phụ thuộc endpoint đó. Không chuyển sang chấp nhận token không xác minh hoặc dùng credential dự phòng không được quản lý.

### Dự phòng và nhiều provider

Nếu hệ thống cần nhiều provider hoặc vùng triển khai, mỗi provider cần có issuer, metadata, JWKS, client registration và cache riêng. Chỉ chuyển sang provider dự phòng khi có quan hệ tin cậy và quy trình chuyển đổi đã được cấu hình, kiểm thử. Không dùng token của provider A với khóa hoặc issuer của provider B.

Provider dự phòng không tự động chia sẻ phiên SSO, subject hoặc consent. Chuyển provider có thể yêu cầu người dùng xác thực lại và ứng dụng xử lý liên kết danh tính theo chính sách. Không tự động ghép hai tài khoản chỉ vì chúng có cùng email.

## 10. Ảnh hưởng của sự cố provider đến phiên và token

Một provider lỗi không nhất thiết làm mọi chức năng của hệ thống dừng cùng lúc. Cần tách các hoạt động:

| Hoạt động | Phụ thuộc provider nào? | Có thể tiếp tục khi provider lỗi? |
|---|---|---|
| Mở trang đăng nhập | Authorization endpoint và phiên IdP | Thường không thể bắt đầu đăng nhập mới nếu endpoint không sẵn sàng |
| Callback và đổi code | Token endpoint | Không thể hoàn tất đăng nhập nếu chưa đổi được code |
| Xác minh ID token đã nhận | Khóa công khai trong JWKS cache và cấu hình tin cậy | Có thể tiếp tục nếu cache có khóa phù hợp, còn được tin cậy và token còn hợp lệ |
| Xác minh JWT access token tại API | JWKS cache và chính sách xác minh cục bộ | Có thể tiếp tục trong giới hạn độ mới của khóa và token |
| Xác minh opaque access token | Introspection endpoint hoặc kết quả cache | Chỉ khi có trạng thái cache đủ mới theo chính sách |
| Refresh token | Token endpoint | Không thể xin access token mới khi endpoint không sẵn sàng |
| Thu hồi token | Revocation endpoint hoặc biện pháp quản trị khác | Chưa thể khẳng định đã thu hồi nếu provider không xác nhận |
| Phiên ứng dụng hiện có | Cookie/session store và chính sách ứng dụng | Có thể tiếp tục cho đến timeout nếu chính sách cho phép và quyền vẫn được kiểm soát |

Ví dụ: một người dùng đã đăng nhập và đang có phiên ứng dụng. Nếu IdP tạm thời không truy cập được, ứng dụng có thể tiếp tục phục vụ một số thao tác dựa trên phiên cục bộ còn hợp lệ. Tuy nhiên, nếu thao tác yêu cầu xác thực lại, refresh token hoặc xác minh token trực tuyến, thao tác đó có thể thất bại. Ứng dụng phải áp dụng thời hạn phiên, quyền tối thiểu và kiểm soát cho thao tác nhạy cảm; không kéo dài phiên vô hạn chỉ để che giấu sự cố provider.

## 11. Giám sát và vận hành

Để phát hiện sớm lỗi provider và cache lệch, cần theo dõi các chỉ số và sự kiện sau:

- Tỷ lệ thành công/thất bại và độ trễ theo từng endpoint: Discovery, JWKS, authorization, token, introspection, revocation.
- Tuổi metadata/JWKS cache, thời điểm refresh gần nhất, số lần refresh thất bại và số lần dùng last-known-good.
- Số lượng `kid` không tìm thấy, số lần refresh JWKS do unknown `kid` và số lần xác minh chữ ký thất bại.
- Các lỗi OAuth như `invalid_client`, `invalid_grant`, `invalid_scope`, `access_denied` theo client và provider.
- HTTP 429, 5xx, timeout, lỗi DNS và lỗi TLS.
- Thay đổi issuer, endpoint, thuật toán, `kid`, phương thức xác thực client và client registration.
- Tỷ lệ refresh token thất bại, đăng nhập lại, phiên hết hạn và yêu cầu xác thực lại.

Log nên chứa provider/issuer đã định danh, client ID, endpoint logic, correlation ID, thời điểm, trạng thái HTTP/OAuth và phiên bản cấu hình. Không ghi authorization code, access token, ID token, refresh token, client secret, private key hoặc toàn bộ callback URL có chứa code.

Thiết lập cảnh báo theo ngưỡng và xu hướng. Ví dụ, một lần refresh JWKS thất bại có thể chỉ là sự cố ngắn; nhưng cache đã quá tuổi grace, unknown `kid` tăng mạnh hoặc nhiều client cùng gặp `invalid_client` có thể báo hiệu thay đổi provider hoặc cấu hình sai trên diện rộng.

## 12. Ví dụ thực tế: provider xoay khóa trong lúc hệ thống đang chạy

Một tổ chức dùng OIDC để đăng nhập và phát hành JWT access token. Resource server cache JWKS trong một khoảng thời gian. Provider chuẩn bị thay khóa ký:

1. Provider công bố khóa công khai mới với `kid` mới trong JWKS, đồng thời vẫn giữ khóa cũ.
2. Resource server tải JWKS mới khi cache hết hạn hoặc khi cần xử lý một `kid` chưa biết; xác minh tài liệu và cập nhật cache nguyên tử.
3. Provider bắt đầu ký ID token/access token bằng khóa mới.
4. Resource server nhận JWT có `kid` mới, tìm thấy khóa trong cache và xác minh chữ ký cùng các claim.
5. Token ký bằng khóa cũ vẫn được xác minh trong thời gian chuyển tiếp nếu token còn hạn và khóa cũ vẫn được tin cậy.
6. Sau khi token cũ hết hạn hoặc theo kế hoạch thu hồi, provider loại khóa cũ khỏi JWKS.
7. Resource server refresh JWKS, loại khóa cũ khỏi cache và tiếp tục xác minh bằng khóa mới.

Nếu provider lỗi ở bước 2, resource server không thể xác minh token có `kid` mới. Hệ thống phải từ chối token đó và phát cảnh báo; vẫn có thể xác minh token cũ bằng khóa cache còn tin cậy theo giới hạn đã đặt. Không được bỏ qua chữ ký để duy trì tính sẵn sàng.

Nếu khóa cũ bị lộ thay vì chỉ xoay định kỳ, provider có thể phải thu hồi ngay. Resource server cần cập nhật trust khẩn cấp và chấp nhận từ chối token đã ký bằng khóa đó, kể cả một số phiên đang hoạt động có thể bị yêu cầu đăng nhập lại.

## 13. Danh sách kiểm tra khi thiết kế tích hợp provider

- Xác định issuer và Discovery URL từ nguồn quản trị tin cậy.
- Kiểm tra `issuer` trong metadata khớp chính xác cấu hình tin cậy.
- Lấy endpoint từ metadata đã xác minh; không tự ghép URL.
- Dùng HTTPS, xác minh TLS và giới hạn redirect/DNS/network khi tải metadata.
- Tách cache theo issuer/tenant và theo loại dữ liệu; đặt TTL, refresh và giới hạn stale rõ ràng.
- Hỗ trợ ETag/conditional request nếu provider cung cấp.
- Có single-flight, jitter, timeout và rate limit cho refresh metadata/JWKS.
- Có quy trình unknown `kid` an toàn và chống ép tải JWKS liên tục.
- Hỗ trợ giai đoạn chồng lấn khi provider xoay khóa; xử lý riêng trường hợp khóa bị xâm phạm.
- Quản lý phiên bản cấu hình và thử nghiệm/canary trước khi triển khai rộng.
- Xác định hành vi khi Discovery, JWKS, token, introspection hoặc revocation endpoint lỗi.
- Không bỏ qua chữ ký, issuer, audience, thời hạn hoặc quyền khi provider không sẵn sàng.
- Theo dõi tuổi cache, lỗi endpoint, token issuance và thay đổi cấu hình.
- Không ghi token, code hoặc credential vào log.

## 14. Tài liệu chuẩn nên tham khảo

- **OpenID Connect Discovery 1.0:** quy tắc tìm kiếm và đọc metadata của OpenID Provider.
- **OAuth 2.0 Authorization Server Metadata – RFC 8414:** định nghĩa tài liệu metadata cho authorization server.
- **JSON Web Key (JWK) – RFC 7517:** định dạng biểu diễn khóa và JWK Set.
- **JSON Web Signature (JWS) – RFC 7515:** định dạng chữ ký được dùng trong JWT và các thông điệp liên quan.
- **OAuth 2.0 Token Introspection – RFC 7662:** endpoint kiểm tra trạng thái và thuộc tính token.
- **OAuth 2.0 Token Revocation – RFC 7009:** cơ chế yêu cầu thu hồi token.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo mật cho triển khai OAuth hiện đại.

Hành vi cache, TTL, grace period, khóa ký và endpoint dự phòng có thể khác nhau giữa provider. Cần xác minh tài liệu và hợp đồng thực tế của provider, thử tình huống xoay khóa và mất kết nối trong môi trường kiểm thử, đồng thời ghi rõ giới hạn dữ liệu cũ được phép sử dụng trước khi đưa tích hợp vào vận hành.
