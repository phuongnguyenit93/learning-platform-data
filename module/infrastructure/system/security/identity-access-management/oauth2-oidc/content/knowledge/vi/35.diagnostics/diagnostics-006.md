# Chữ ký, issuer, audience hoặc key ID sai

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Chẩn đoán**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Khi API hoặc OIDC Relying Party từ chối token, các lỗi thường gặp gồm chữ ký không hợp lệ, issuer (`iss`) không khớp, audience (`aud`) không dành cho bên nhận hoặc key ID (`kid`) không tìm thấy trong JSON Web Key Set (JWKS). Những lỗi này có thể có biểu hiện gần giống nhau ở giao diện người dùng, nhưng nguyên nhân và cách xử lý khác nhau.

Chẩn đoán phải bắt đầu bằng việc xác định đúng loại token và đúng bên đang xác minh token. ID Token được RP xác minh để hoàn tất OIDC authentication; access token được Resource Server xác minh để bảo vệ API. Audience của hai loại token thường khác nhau. Dùng nhầm validator hoặc JWKS của issuer khác có thể khiến token hợp lệ bị từ chối, hoặc nguy hiểm hơn, khiến token không dành cho API bị chấp nhận.

Sau bài học, người học có thể:

- Phân loại lỗi chữ ký, `iss`, `aud`, `kid` và nhận diện nguyên nhân thường gặp.
- Xác định đúng token profile, issuer, audience và JWKS trước khi kiểm tra.
- Kiểm tra thuật toán, key type, key usage và chữ ký JWS theo cấu hình tin cậy.
- Chẩn đoán lỗi JWKS cache, key rotation, `kid` thiếu hoặc `kid` không tồn tại.
- Phân biệt audience của ID Token và access token; hiểu vai trò của `azp`.
- Kiểm tra clock skew, proxy, issuer URL và cấu hình môi trường.
- Thu thập log đủ để điều tra mà không ghi raw token hoặc credential.
- Xây dựng quy trình khắc phục và test matrix sau khi sửa cấu hình.

## Xác định token và bên xác minh trước tiên

Không bắt đầu bằng việc decode JWT rồi thử nhiều issuer hoặc nhiều khóa cho đến khi có một cấu hình xác minh thành công. Trước hết cần biết token đang được dùng ở đâu và hợp đồng bảo mật của endpoint đó.

| Token | Bên nhận/xác minh | Audience thường biểu thị | Mục đích |
|---|---|---|---|
| OIDC ID Token | RP/client OIDC | Client ID của RP | Chứng minh kết quả authentication và các claim về phiên đăng nhập. |
| OAuth access token dạng JWT | Resource Server/API | Identifier của API/resource server | Cho phép truy cập resource theo scope/permission. |
| Opaque access token | Resource Server qua introspection hoặc cơ chế trạng thái | Resource server được Authorization Server cấp token cho | Credential truy cập API, không nhất thiết có payload JWT để decode. |
| JWT client assertion | Authorization Server tại client authentication/token endpoint | Authorization Server theo profile client authentication | Xác thực OAuth client, không phải token đăng nhập người dùng. |

Một JWT có ba phần compact serialization không tự động là access token. Không xác định loại token chỉ dựa trên việc payload có `sub`, `scope` hoặc `aud`. Hãy dùng endpoint, grant, token profile và hợp đồng issuer để xác định.

### Quy trình chẩn đoán tổng quát

```mermaid
flowchart TD
    A[Token bị từ chối] --> B[Xác định token type và verifier]
    B --> C[Chọn issuer từ trusted configuration]
    C --> D[Kiểm tra discovery metadata và JWKS binding]
    D --> E[Kiểm tra JOSE header: alg, kid, typ]
    E --> F{Tìm được key phù hợp?}
    F -->|Không| G[Kiểm tra kid, JWKS cache, key rotation]
    F -->|Có| H[Verify JWS signature]
    H --> I{Chữ ký hợp lệ?}
    I -->|Không| J[Kiểm tra key, algorithm, token integrity]
    I -->|Có| K[Kiểm tra iss, aud, time và token profile]
    K --> L{Claims hợp lệ?}
    L -->|Không| M[Khoanh vùng issuer/audience/clock/profile]
    L -->|Có| N[Kiểm tra scope và authorization policy]
    N --> O[Phân biệt 401 với 403; ghi audit an toàn]
```

Thứ tự trên là cách khoanh vùng thực tế. Trong implementation, thư viện xác minh có thể kiểm tra một số claim trước hoặc sau chữ ký, nhưng không được sử dụng claim chưa xác minh để quyết định tin issuer hoặc tải khóa từ nguồn tùy ý.

## Đọc lỗi một cách an toàn

JWT là dữ liệu do bên phát hành tạo ra. Có thể decode header/payload để hỗ trợ chẩn đoán trong môi trường kiểm soát, nhưng decode không xác minh chữ ký và không chứng minh nội dung đáng tin.

Không dán token production vào website decode công khai, ticket, chat hoặc log. Nếu cần phân tích, dùng token thử nghiệm đã loại bỏ dữ liệu nhạy cảm hoặc công cụ nội bộ được phê duyệt. Không ghi nguyên `Authorization` header, refresh token, client assertion hoặc DPoP proof vào log.

### Thông tin nên thu thập

- Correlation ID/request ID và thời điểm xảy ra lỗi.
- Tên service, môi trường, phiên bản cấu hình và endpoint nhận token.
- Token profile dự kiến: ID Token, JWT access token, opaque token hay client assertion.
- Issuer cấu hình nội bộ và audience mong đợi; không nhất thiết ghi toàn bộ token claim.
- Mã lỗi nội bộ: `signature_invalid`, `issuer_mismatch`, `audience_mismatch`, `kid_not_found`, `jwks_unavailable`, `token_expired`.
- `kid`, `alg`, `typ` sau khi đã xử lý an toàn; đây là metadata hỗ trợ chẩn đoán, không phải căn cứ để tin token.
- JWKS cache age, thời điểm refresh gần nhất, số lượng key và issuer config version.
- Kết quả DNS/TLS đến discovery/JWKS endpoint và trạng thái health của issuer.
- Clock offset của node và thời điểm `exp`/`nbf` liên quan nếu được phép ghi an toàn.

Không ghi raw JWT, private key, client secret, authorization code, PKCE verifier hoặc cookie phiên. Nếu cần liên kết sự kiện, dùng hash/fingerprint một chiều hoặc internal token reference được thiết kế riêng.

## Chẩn đoán lỗi chữ ký

JWS compact serialization có ba phần:

```text
BASE64URL(protected-header).
BASE64URL(payload).
BASE64URL(signature)
```

Signing input là hai phần đầu nối bằng dấu chấm:

```text
BASE64URL(protected-header) + "." + BASE64URL(payload)
```

Verifier dùng thuật toán và khóa được phép để xác minh chữ ký trên đúng signing input. Chỉ cần thay đổi một byte trong header hoặc payload, chữ ký thông thường sẽ không còn hợp lệ.

### Nguyên nhân phổ biến

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Mọi token của một issuer đều lỗi chữ ký sau deploy | JWKS URI sai, cache key sai, cấu hình issuer đổi hoặc thuật toán bị thay đổi | So sánh issuer config version, JWKS endpoint và key set trước/sau deploy. |
| Chỉ token mới lỗi | Issuer vừa rotation key nhưng verifier chưa refresh JWKS | Kiểm tra `kid` mới, thời điểm rotation, cache age và lần refresh. |
| Chỉ một loại token lỗi | Dùng nhầm key set/profile hoặc thuật toán không được allowlist | Kiểm tra token type, issuer và signing algorithm của đúng profile. |
| Chữ ký lỗi ở một số node | Các replica dùng JWKS/cache/config khác nhau | So sánh issuer, JWKS version, key fingerprint và config hash giữa node. |
| Token bị lỗi sau khi đi qua gateway | Token bị cắt, sửa, decode/re-encode hoặc header bị thay đổi | So sánh token fingerprint ở client, gateway và verifier; kiểm tra proxy/header handling. |
| Lỗi chỉ xuất hiện với một thuật toán | Key type không tương thích hoặc verifier allowlist không hỗ trợ thuật toán | Kiểm tra `alg`, `kty`, curve/key size và algorithm policy. |

### Các bước kiểm tra

1. Xác định token được ký bởi issuer nào theo cấu hình đã tin cậy.
2. Lấy JWKS từ `jwks_uri` gắn với issuer đó qua HTTPS.
3. Chọn key phù hợp với `kid` nếu có, `kty`, `use`, `key_ops` và `alg` theo metadata/profile.
4. Kiểm tra thuật toán trong header có nằm trong allowlist cấu hình cho token profile không.
5. Xác minh chữ ký bằng thư viện JOSE đáng tin cậy trên nguyên compact token.
6. Nếu chữ ký thất bại, xác minh token không bị cắt hoặc biến đổi trong quá trình truyền; kiểm tra key rotation và cấu hình cache.
7. Không tự động thử mọi thuật toán hoặc mọi key của mọi issuer để tìm một cách xác minh thành công.

### Algorithm confusion và thuật toán không an toàn

Không để header `alg` do token cung cấp tự quyết định chính sách xác minh. Verifier phải có allowlist thuật toán theo issuer và token profile, đồng thời ràng buộc thuật toán với đúng loại khóa. Không chấp nhận `alg: none` cho token cần chữ ký; tránh nhầm lẫn giữa MAC secret và public key trong các thuật toán khác nhau.

Nếu issuer dùng thuật toán không được hệ thống cho phép, xử lý qua thay đổi cấu hình/chuẩn hóa được phê duyệt. Không hạ cấp kiểm tra chữ ký để làm token “chạy lại”.

## Chẩn đoán issuer (`iss`) không khớp

Claim `iss` xác định issuer của token. Verifier phải so sánh với issuer được cấu hình tin cậy cho transaction hoặc resource server đó. Issuer identifier có thể chứa path; không chỉ so sánh hostname.

Ví dụ hai issuer khác nhau:

```text
https://identity.example/tenant-a
https://identity.example/tenant-b
```

Chúng có cùng hostname nhưng là hai issuer identifier khác nhau. So sánh theo suffix, hostname hoặc một phép chuẩn hóa tùy tiện có thể khiến token từ issuer khác được chấp nhận.

### Nguyên nhân phổ biến

- Ứng dụng dùng issuer của staging trong khi token đến từ production, hoặc ngược lại.
- Discovery metadata trả `issuer` khác với issuer URL được cấu hình.
- Cấu hình loại bỏ path, dấu slash hoặc thay scheme/host không đúng quy tắc.
- Client khởi tạo authorization request với OP A nhưng gửi code đến Token Endpoint của OP B.
- Multi-tenant application lấy issuer từ request/token chưa xác minh.
- Một issuer đổi identifier hoặc di chuyển endpoint mà ứng dụng chưa cập nhật theo quy trình.
- Reverse proxy làm sai external URL khi tạo metadata hoặc callback configuration.

### Cách kiểm tra

1. Lấy issuer dự kiến từ allowlist/configuration đã được quản trị, không từ token chưa xác minh.
2. Kiểm tra `issuer` trong discovery metadata có khớp chính xác issuer dự kiến không.
3. Kiểm tra claim `iss` sau khi token đã được xác minh chữ ký; so sánh chính xác theo issuer identifier.
4. Kiểm tra transaction đã được khởi tạo với issuer nào và callback/token exchange có tiếp tục dùng đúng issuer đó không.
5. Kiểm tra môi trường, tenant, host/path và proxy headers có làm đổi issuer ngoài dự kiến không.
6. Nếu issuer chưa nằm trong allowlist, thực hiện onboarding/approval; không tự thêm issuer chỉ để bỏ lỗi.

Không dùng `iss` trong token chưa xác minh để tải discovery document hoặc JWKS. Việc đó có thể tạo SSRF và cho attacker kiểm soát nguồn khóa.

## Chẩn đoán audience (`aud`) không khớp

Audience xác định bên nhận mà token được phát hành cho. Chữ ký hợp lệ và issuer đúng vẫn chưa đủ: token dành cho client/API khác phải bị từ chối.

### ID Token và access token có audience khác nhau

| Token | Audience mong đợi | Ví dụ |
|---|---|---|
| OIDC ID Token | `client_id` của RP | `aud: "web-client-123"` |
| JWT access token | Identifier của Resource Server/API | `aud: "https://api.example/orders"` |
| JWT client assertion | Authorization Server theo profile client authentication | `aud` trỏ đến issuer/AS nhận assertion theo cấu hình chuẩn. |

Không dùng ID Token để gọi API. Nếu API nhận ID Token và chỉ kiểm tra chữ ký, token có thể được phát hành cho client chứ không phải API. Tương tự, RP không nên chấp nhận access token làm bằng chứng đăng nhập OIDC.

### Claim `aud` có thể là chuỗi hoặc mảng

JWT `aud` có thể biểu diễn một audience hoặc nhiều audience theo định dạng chuẩn. Verifier phải kiểm tra audience dự kiến có nằm trong tập audience được token nêu hay không và áp dụng các quy tắc bổ sung của token profile. Không so sánh chuỗi bằng substring hoặc prefix.

Với OIDC ID Token có nhiều audience, RP cần xử lý `azp` (authorized party) theo OIDC Core. Khi `azp` xuất hiện, giá trị phải khớp client ID của RP; trong trường hợp nhiều audience, RP phải áp dụng quy tắc `azp` của profile và không bỏ qua kiểm tra này.

### Nguyên nhân phổ biến

- API nhận token dành cho API khác.
- RP dùng nhầm client ID khi xác minh ID Token.
- Authorization Server cấp access token với audience/resource indicator chưa đúng.
- Client gửi ID Token đến Resource Server thay vì access token.
- Môi trường dev/staging/prod dùng chung token hoặc cấu hình audience sai.
- Verifier kiểm tra `aud` theo prefix hoặc bỏ qua claim này.
- Gateway đổi route đến API khác nhưng token vẫn dành cho resource server cũ.

### Cách kiểm tra

1. Xác định endpoint đang xác minh ID Token hay access token.
2. Xác định audience mong đợi từ cấu hình RP hoặc Resource Server.
3. Kiểm tra `aud` sau khi chữ ký và issuer đã được xác minh.
4. Với ID Token, kiểm tra `aud` chứa client ID và áp dụng `azp` theo OIDC Core.
5. Với access token, kiểm tra audience/resource server hiện tại; không chấp nhận token chỉ vì scope có vẻ phù hợp.
6. Kiểm tra authorization request, resource indicator và cấu hình issuer nếu Authorization Server cấp sai audience.
7. Nếu token sai audience, yêu cầu cấp token mới đúng resource; không nới verifier để nhận token dành cho API khác.

## Chẩn đoán `kid` không tìm thấy

`kid` (Key ID) trong JOSE protected header là định danh giúp verifier chọn khóa trong tập khóa tin cậy. `kid` không phải khóa, không phải issuer và không phải URL tải khóa. Nó chỉ có ý nghĩa trong phạm vi JWKS/issuer tương ứng.

Ví dụ header:

```json
{
  "typ": "JWT",
  "alg": "RS256",
  "kid": "signing-key-2026-02"
}
```

Verifier tìm `kid` trong JWKS của issuer đã chọn. Không tìm thấy có thể do issuer vừa rotation key, cache cũ, lấy nhầm JWKS, cấu hình môi trường sai hoặc token đến từ issuer khác.

### Nguyên nhân phổ biến

- Issuer đã thêm key mới nhưng verifier đang dùng JWKS cache cũ.
- Token được ký bằng key đã bị loại khỏi JWKS quá sớm.
- Verifier dùng JWKS URI của issuer khác hoặc cache không phân biệt issuer.
- `kid` trong token bị sai do token bị sửa hoặc do issuer cấu hình lỗi.
- Token không có `kid` trong khi verifier/issuer profile yêu cầu phân biệt nhiều key.
- Nhiều key trong JWKS có `kid` trùng hoặc metadata key không phù hợp.
- JWKS endpoint không truy cập được, TLS/DNS lỗi hoặc response không hợp lệ.

Không phải mọi JWT đều bắt buộc phải có `kid` trong mọi trường hợp. Nếu issuer/profile cho phép không có `kid`, verifier cần có quy tắc chọn key an toàn, không thử tùy tiện mọi khóa của mọi issuer.

### Cách kiểm tra và khắc phục

1. Xác định issuer đã được chọn từ trusted configuration.
2. Kiểm tra `jwks_uri` trong discovery metadata đã xác minh của issuer đó.
3. Kiểm tra JWKS endpoint có hoạt động, response đúng JSON/JWK Set và TLS hợp lệ không.
4. Kiểm tra `kid` có xuất hiện trong JWKS; so sánh metadata `kty`, `use`, `key_ops`, `alg` và curve/key size.
5. Nếu `kid` mới chưa có trong cache, refresh JWKS một cách có giới hạn từ URI tin cậy rồi thử lại.
6. Nếu vẫn không tìm thấy key, từ chối token và báo lỗi có correlation ID; không tải key từ `jku`/`x5u` tùy ý trong header.
7. So sánh thời điểm key rotation, JWKS publication và cache TTL giữa các replica.

Khi attacker gửi nhiều token với `kid` ngẫu nhiên, verifier không nên fetch JWKS cho mỗi request. Cần single-flight refresh, rate limit, negative cache ngắn hoặc cơ chế tương đương để tránh bị gây tải.

## JWKS cache và key rotation

Issuer có thể công bố nhiều khóa trong JWKS trong thời gian rotation. Một giai đoạn overlap giúp verifier nhận token ký bằng key cũ và key mới trong khoảng chuyển đổi. Nếu issuer xóa key cũ trước khi token ký bằng key đó hết thời hạn hoặc trước khi verifier refresh, token hợp lệ có thể bị từ chối.

### Quy trình rotation điển hình

1. Issuer tạo khóa ký mới và công bố public key mới trong JWKS.
2. Verifier refresh JWKS và có thể cache cả key cũ lẫn mới.
3. Issuer bắt đầu ký token mới bằng key mới (`kid` mới).
4. Trong thời gian overlap, verifier xác minh token mới và token cũ theo policy.
5. Sau khi token cũ hết thời hạn/không còn được chấp nhận, issuer loại bỏ key cũ.
6. Verifier refresh JWKS và ngừng sử dụng key cũ.

Chi tiết thời gian phụ thuộc issuer, token lifetime, cache headers và khả năng vận hành. Không hard-code một khoảng overlap chung cho mọi hệ thống.

### Lỗi cache thường gặp

| Lỗi | Triệu chứng | Cách khắc phục |
|---|---|---|
| Cache quá lâu | Token ký bằng key mới bị `kid_not_found` | Tôn trọng cache policy nhưng có refresh có kiểm soát khi `kid` lạ. |
| Cache dùng chung cho mọi issuer | Key của issuer A bị dùng để thử token issuer B | Namespace cache theo issuer/JWKS URI đã xác minh. |
| Không refresh khi key mới xuất hiện | Một số node từ chối token mới | Thêm refresh có giới hạn và theo dõi JWKS version/age. |
| Refresh mỗi request khi `kid` lạ | Tăng tải, có thể bị DoS | Single-flight, rate limit, negative cache và circuit breaker. |
| Xóa key cũ quá sớm | Token còn hạn ký bằng key cũ bị từ chối | Phối hợp overlap theo token lifetime và cache TTL. |
| Giữ key cũ vô thời hạn | Kéo dài khả năng tin token ký bằng key đã bị compromise | Có quy trình loại bỏ key và phản ứng khi compromise. |

Nếu key bị compromise, không chờ hết overlap định kỳ. Issuer cần thu hồi/đình chỉ key theo incident response, phát hành key mới và xử lý token đã ký bằng key bị lộ. Verifier phải nhận cập nhật theo thời gian mục tiêu.

## Thuật toán và metadata của JWK

Một JWKS có thể chứa nhiều loại khóa. Chọn khóa không chỉ dựa vào `kid`; cần kiểm tra các thuộc tính liên quan:

| Thuộc tính | Ý nghĩa | Kiểm tra |
|---|---|---|
| `kty` | Loại khóa, ví dụ RSA hoặc EC | Phù hợp thuật toán chữ ký và token profile. |
| `use` | Mục đích sử dụng, ví dụ `sig` | Nếu có, phải phù hợp với xác minh chữ ký. |
| `key_ops` | Các thao tác khóa được phép | Không dùng key chỉ được phép encrypt/decrypt để verify signature. |
| `alg` | Thuật toán gắn với key nếu có | Không mâu thuẫn với allowlist và JOSE header. |
| `kid` | Key identifier | Dùng chọn key trong JWKS đúng issuer. |
| `crv` | Curve với EC/OKP key | Phải thuộc curve được profile/implementation cho phép. |

Verifier phải có algorithm allowlist cấu hình trước. Không dùng `alg` trong token để tự bật thuật toán chưa được phê duyệt. Không dùng public key như HMAC secret hoặc ngược lại. Không chấp nhận khóa yếu, key type không phù hợp hoặc key metadata mâu thuẫn.

## Clock skew và lỗi thời gian

Một số token có chữ ký hợp lệ và issuer/audience đúng nhưng vẫn bị từ chối do `exp`, `nbf` hoặc `iat`. Đồng hồ giữa issuer và verifier có thể lệch.

Kiểm tra:

- `exp`: token đã hết hạn theo clock của verifier chưa?
- `nbf`: token có hiệu lực từ thời điểm nào?
- `iat`: token được phát hành lúc nào; có nằm trong giới hạn tuổi tối đa nếu profile yêu cầu không?
- Clock synchronization/NTP trên issuer, gateway và mọi replica.
- Clock skew tolerance được cấu hình thống nhất và giới hạn hợp lý.

Không tăng clock skew quá rộng để chữa lỗi đồng hồ. Điều đó kéo dài thời gian token được chấp nhận và có thể làm giảm hiệu quả expiry. Sửa đồng bộ thời gian ở hệ thống và dùng tolerance nhỏ theo policy.

## Proxy, external URL và môi trường

Reverse proxy hoặc API gateway có thể làm thay đổi host, scheme, path hoặc header trước khi request đến ứng dụng. Điều này thường ảnh hưởng callback URL, discovery metadata và cách hệ thống xây dựng issuer/redirect URI.

Các kiểm tra:

- External issuer/redirect URI phải khớp cấu hình public được quản trị, không tự xây dựng từ `Host` hoặc `X-Forwarded-*` không đáng tin.
- Proxy phải xóa header forwarding do caller tự gửi và ghi lại giá trị chuẩn.
- Backend chỉ tin proxy đã xác thực; không cho phép truy cập trực tiếp để giả mạo forwarded header.
- Dev/staging/prod phải có issuer, client ID, audience và JWKS config riêng phù hợp.
- Không dùng token từ môi trường này cho API ở môi trường khác chỉ vì cùng signing key hoặc domain.

Khi lỗi chỉ xảy ra sau gateway, so sánh request/issuer context ở gateway và backend bằng correlation ID. Không log token nguyên văn để đối chiếu.

## Phân biệt lỗi xác thực token và lỗi phân quyền

Một số hệ thống trả cùng HTTP status cho nhiều lỗi nội bộ, nhưng khi chẩn đoán cần phân biệt:

| Lỗi | Ý nghĩa | Kết quả API thường gặp |
|---|---|---|
| Signature/issuer/audience/time invalid | Credential không được chấp nhận cho API/RP này | `401 Unauthorized` |
| Token revoked/inactive | Credential không còn active | `401 Unauthorized` |
| Token hợp lệ nhưng thiếu scope/role | Principal đã được xác minh nhưng không đủ quyền | `403 Forbidden` |
| Token hợp lệ nhưng không có quyền trên object/tenant | Không được truy cập resource cụ thể | `403` hoặc `404` theo policy chống lộ resource |
| JWKS/introspection dependency unavailable | Không thể xác định token state một cách an toàn | Có thể `503 Service Unavailable` theo fail-closed policy |

Không biến lỗi chữ ký, issuer hoặc audience thành `403` chỉ để che lỗi cấu hình; cũng không trả `401` cho mọi lỗi PDP nếu token đã hợp lệ. Log nội bộ nên có reason code rõ nhưng response bên ngoài không tiết lộ chi tiết giúp attacker dò cấu hình.

## Playbook khoanh vùng sự cố

Khi nhận báo cáo “token không hợp lệ”, thực hiện theo trình tự:

1. **Xác định phạm vi**: một user, một client, một issuer, một API, một tenant hay toàn hệ thống? Lỗi bắt đầu từ thời điểm deploy/rotation nào?
2. **Xác định token profile**: ID Token, JWT access token, opaque access token hay client assertion? Endpoint nào đang xác minh?
3. **Xác định trust config**: issuer allowlist, discovery metadata, JWKS URI và audience dự kiến có đúng môi trường không?
4. **Kiểm tra header an toàn**: `alg`, `kid`, `typ` có hợp với profile không? Không dùng các giá trị này để thay đổi trust source.
5. **Kiểm tra key**: `kid` có trong JWKS đúng issuer không? Key type/usage/algorithm có tương thích không? Cache có cũ hoặc replica có lệch không?
6. **Kiểm tra chữ ký**: token có bị cắt hoặc biến đổi không? Thuật toán có nằm trong allowlist không? Thư viện có xác minh trên nguyên compact token không?
7. **Kiểm tra claims**: `iss`, `aud`, `azp`, `exp`, `nbf`, `iat`, `nonce` và profile-specific claims.
8. **Kiểm tra hạ tầng**: clock, DNS, TLS, proxy headers, discovery/JWKS health và cấu hình deployment.
9. **Khắc phục nguyên nhân gốc**: sửa issuer/audience config, refresh JWKS có kiểm soát, phối hợp key rotation hoặc sửa clock/proxy.
10. **Xác minh sau sửa**: token đúng issuer/audience được chấp nhận; token sai issuer/audience/chữ ký vẫn bị từ chối.
11. **Theo dõi và audit**: so sánh lỗi theo node/issuer/client, xác nhận không có fallback làm yếu validation.

### Ma trận dấu hiệu và hướng điều tra

| Dấu hiệu | Ưu tiên kiểm tra |
|---|---|
| Tất cả token của một issuer lỗi sau rotation | JWKS publication, `kid`, cache TTL, key overlap. |
| Chỉ một API lỗi | Audience/resource config, JWKS cache và token profile của API đó. |
| Chỉ login OIDC lỗi, API vẫn hoạt động | ID Token audience/client ID, nonce, issuer/redirect transaction. |
| Chỉ một tenant/issuer lỗi | Allowlist, discovery issuer exact match, tenant-to-issuer mapping. |
| Chỉ một replica lỗi | Config drift, JWKS cache, clock, proxy/network. |
| Lỗi tăng khi có token với `kid` lạ | Refresh storm/DoS hoặc issuer rotation chưa đồng bộ. |
| Token hợp lệ bị từ chối sau gateway | Forwarded headers, host/scheme/path, token mutation hoặc routing sai. |
| Token được xác minh nhưng API trả 403 | Scope, role, tenant membership, resource ownership và policy. |

## Ví dụ tổng hợp

Một API `orders-api` bắt đầu trả 401 sau khi OP xoay signing key. Một số node chấp nhận token mới, một số node báo `kid_not_found`.

1. Nhóm vận hành xác định lỗi chỉ xảy ra với JWT access token mới, không xảy ra với token cũ hoặc ID Token.
2. Correlation log cho thấy node lỗi đang dùng JWKS cache có thời điểm refresh cũ hơn thời điểm OP công bố key mới.
3. Nhóm kiểm tra discovery metadata đã xác minh và xác nhận `jwks_uri` vẫn đúng issuer; key mới có trong JWKS với `kid` mới và metadata phù hợp.
4. Các node lỗi được cho phép refresh JWKS một lần có kiểm soát qua endpoint tin cậy; không fetch URL từ header token.
5. Sau refresh, node tìm thấy key, xác minh chữ ký và tiếp tục kiểm tra `iss`, `aud`, `exp` và scope.
6. Nhóm xác nhận API vẫn từ chối token có audience khác và token ký bằng key không tin cậy.
7. Họ đo JWKS cache age và propagation time, điều chỉnh quy trình rotation/refresh để giảm lỗi lần sau.

Nếu token mới có `kid` nhưng JWKS không công bố key tương ứng, không được bỏ qua kiểm tra chữ ký. Cần phối hợp issuer để xác minh sự cố phát hành/rotation hoặc nghi ngờ token giả mạo.

## Lỗi thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Decode JWT rồi coi payload là đáng tin | Chấp nhận claim giả hoặc token bị sửa | Xác minh chữ ký và token profile trước khi dùng claim. |
| Tin `iss` chưa xác minh để fetch JWKS | SSRF hoặc attacker kiểm soát nguồn khóa | Dùng issuer allowlist và JWKS URI đã xác minh. |
| Chỉ kiểm tra hostname của issuer | Chấp nhận nhầm issuer có path khác | So sánh issuer identifier chính xác. |
| Bỏ kiểm tra audience | Token dành cho API/client khác được chấp nhận | Kiểm tra `aud` và `azp` theo loại token. |
| Dùng ID Token gọi API | Nhầm authentication assertion với API authorization credential | API chỉ nhận access token theo profile. |
| Dùng access token để tạo RP session OIDC | Không xác minh đúng ID Token/nonce/audience | Dùng OIDC Authorization Code Flow và ID Token validation. |
| Dùng `kid` từ token để tải URL bất kỳ | Key substitution/SSRF | Chỉ chọn key từ JWKS gắn với issuer tin cậy. |
| Thử mọi thuật toán đến khi chữ ký hợp lệ | Algorithm confusion và hạ cấp bảo mật | Algorithm allowlist theo issuer/token profile. |
| JWKS cache không phân biệt issuer | Key của issuer khác có thể bị dùng nhầm | Namespace cache theo issuer và JWKS URI. |
| Refresh JWKS mỗi lần `kid` lạ | Có thể gây DoS | Single-flight, rate limit, negative cache và circuit breaker. |
| Tăng clock skew quá lớn | Token hết hạn vẫn được chấp nhận lâu hơn | Đồng bộ NTP và dùng tolerance nhỏ theo policy. |
| Tắt validation khi gateway lỗi | Token sai issuer/audience có thể lọt qua | Fail closed; sửa proxy/config và kiểm thử lại. |
| Log raw JWT để debug | Lộ bearer token hoặc dữ liệu danh tính | Log reason code, key ID, issuer config version và correlation ID. |

## Kiểm thử sau khắc phục

Mỗi lần sửa issuer, JWKS, audience hoặc thuật toán cần kiểm thử cả trường hợp đúng và sai:

- Token đúng chữ ký, issuer, audience và thời hạn: được xác minh.
- Token có payload bị sửa một byte: chữ ký không hợp lệ.
- Token từ issuer khác nhưng dùng key có cùng định dạng: bị từ chối do issuer mismatch.
- Token đúng issuer nhưng sai audience: bị từ chối.
- ID Token có `aud` không chứa client ID: RP từ chối.
- ID Token nhiều audience có `azp` không khớp: RP từ chối theo OIDC Core.
- Token có `kid` mới sau rotation: verifier refresh JWKS có giới hạn và xử lý đúng.
- Token có `kid` không tồn tại trong JWKS: bị từ chối; không tải key từ URL do token cung cấp.
- JWKS endpoint timeout/TLS lỗi: verifier không tự bỏ qua signature validation.
- Token `exp` đã qua hoặc `nbf` ở tương lai ngoài tolerance: bị từ chối.
- Các replica có cùng issuer/JWKS/audience config và clock policy.
- Token sai scope nhưng signature/claims hợp lệ: token validation qua, authorization bị từ chối.
- Log/trace không chứa raw token, secret, code hoặc private key.

Không chỉ xác nhận “token hợp lệ chạy được”. Cần xác nhận token không hợp lệ vẫn bị từ chối sau thay đổi; tránh một bản sửa chữa vô tình làm rộng trust boundary.

## Nguyên tắc ghi nhớ

- Trước khi debug, xác định token type, verifier và trust configuration; ID Token và access token có audience khác nhau.
- Chữ ký hợp lệ không thay thế kiểm tra `iss`, `aud`, thời hạn, token type và authorization policy.
- Issuer phải được chọn từ cấu hình tin cậy; so sánh issuer identifier chính xác, không chỉ hostname.
- `kid` chỉ giúp chọn key trong JWKS của issuer đã tin cậy; không phải URL và không phải bằng chứng issuer.
- Kiểm tra `alg`, `kty`, `use`, `key_ops` và algorithm allowlist; không để token tự quyết định thuật toán được chấp nhận.
- Khi `kid` lạ, refresh JWKS có kiểm soát từ endpoint tin cậy; chống refresh storm và không fetch `jku`/`x5u` tùy ý.
- Với ID Token, `aud` phải chứa client ID và xử lý `azp` theo OIDC Core; với access token, `aud` phải dành cho Resource Server.
- Key rotation cần phối hợp công bố JWKS, cache refresh và overlap; key compromise cần xử lý khẩn cấp.
- Clock, reverse proxy, môi trường và config drift có thể gây lỗi issuer/audience/time; không hạ cấp validation để che lỗi.
- Log reason code, correlation ID, `kid` và config version; không log raw token hoặc credential.
- Phân biệt lỗi token validation (`401`), authorization (`403`/`404`) và dependency unavailable (`503`) theo policy.
- Sau khắc phục, kiểm thử cả token hợp lệ và token sai để chứng minh trust boundary vẫn được giữ.

## Tài liệu tham khảo

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517.html)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html)
- [OpenID Connect Core 1.0 — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html)
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html)
