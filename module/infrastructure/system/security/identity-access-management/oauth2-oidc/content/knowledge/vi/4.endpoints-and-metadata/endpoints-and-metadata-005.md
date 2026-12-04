# JWKS URI và khóa xác minh

Trong OAuth 2.0 và OpenID Connect (OIDC), Authorization Server hoặc OpenID Provider (OP) có thể ký token bằng khóa mật mã. Ứng dụng nhận token cần xác minh chữ ký để biết token được phát hành bởi bên tin cậy và nội dung không bị sửa đổi. **JWKS URI** là địa chỉ mà máy chủ công bố bộ khóa ở định dạng JSON Web Key Set (JWKS); ứng dụng dùng các khóa công khai phù hợp trong bộ này để xác minh chữ ký.

JWKS là một phần của chuỗi tin cậy: ứng dụng cấu hình một issuer đáng tin cậy, lấy metadata OIDC/OAuth từ nguồn đã xác nhận, đọc `jwks_uri` trong metadata, tải các khóa công khai từ địa chỉ đó và chọn khóa phù hợp với token. Chỉ tải được một khóa hoặc giải mã được JWT chưa đủ để chấp nhận token. Ứng dụng vẫn phải xác minh chữ ký, thuật toán, issuer, audience, thời hạn và mục đích sử dụng token.

Chủ đề này thuộc phạm vi bảo mật danh tính và truy cập đa nền tảng. Các nguyên tắc áp dụng cho web server, SPA, native app, API và workload; không phụ thuộc một ngôn ngữ, framework hay nền tảng cụ thể.

## 1. JWKS và JWKS URI là gì?

**JWK (JSON Web Key)** là biểu diễn một khóa mật mã dưới dạng JSON. **JWKS (JSON Web Key Set)** là một tập hợp các JWK, thường có cấu trúc gồm thuộc tính `keys` chứa một mảng khóa. **JWKS URI** là endpoint HTTPS mà OP hoặc bên phát hành token công bố để client, RP hay Resource Server lấy bộ khóa.

Trong OIDC Discovery, OP công bố metadata tại địa chỉ well-known gắn với issuer. Metadata có trường `jwks_uri` trỏ đến bộ khóa công khai của OP. Ví dụ minh họa:

```json
{
  "issuer": "https://identity.example.com",
  "authorization_endpoint": "https://identity.example.com/authorize",
  "token_endpoint": "https://identity.example.com/token",
  "jwks_uri": "https://identity.example.com/keys"
}
```

Giá trị trên chỉ là ví dụ. Ứng dụng phải lấy `jwks_uri` từ metadata của issuer đã cấu hình và tin cậy, sau khi kiểm tra issuer trong metadata khớp chính xác với issuer dự kiến. Không tự ghép URL từ dữ liệu token hoặc chấp nhận địa chỉ JWKS tùy ý do bên không tin cậy cung cấp.

Một JWKS công khai thường chứa các khóa công khai để xác minh chữ ký, không chứa private key. Private key ở phía OP phải được giữ bí mật trong hệ thống quản lý khóa. Nếu private key bị đưa vào JWKS công khai, bất kỳ ai tải được bộ khóa đều có thể giả mạo chữ ký.

## 2. Cấu trúc JWK và các thuộc tính thường gặp

Một JWKS có thể chứa nhiều khóa cùng lúc, ví dụ khóa đang dùng để ký token và khóa mới được công bố trong giai đoạn xoay vòng. Mỗi JWK mô tả loại khóa và các tham số cần thiết để thư viện mật mã sử dụng.

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `kty` | Loại khóa, ví dụ `RSA`, `EC`, `OKP` hoặc `oct`. |
| `kid` | Key ID, định danh một khóa trong tập khóa; thường được đưa vào header JWT để bên nhận tìm khóa phù hợp. |
| `use` | Mục đích sử dụng, thường là `sig` cho ký/xác minh hoặc `enc` cho mã hóa/giải mã. |
| `key_ops` | Các thao tác được phép trên khóa, ví dụ `verify` đối với khóa công khai dùng xác minh. |
| `alg` | Thuật toán gắn với khóa, nếu được công bố, ví dụ `RS256` hoặc `ES256`. |
| `n`, `e` | Các tham số modulus và public exponent của khóa RSA. |
| `crv`, `x`, `y` | Đường cong và tọa độ công khai của khóa EC. |
| `crv`, `x` | Đường cong và tham số công khai của khóa OKP, tùy thuật toán. |
| `x5c` | Chuỗi chứng thư X.509 chứa khóa công khai, nếu nhà phát hành sử dụng. |
| `x5t`, `x5t#S256` | Thumbprint của chứng thư X.509, nếu được cung cấp. |

Ví dụ JWKS chứa một khóa RSA công khai (các giá trị tham số đã được rút gọn để minh họa):

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-key-2026-02",
      "use": "sig",
      "key_ops": ["verify"],
      "alg": "RS256",
      "n": "0vx7agoebGcQSuu...",
      "e": "AQAB"
    }
  ]
}
```

Ví dụ này không phải khóa sử dụng được trong hệ thống thật. Một số lưu ý khi đọc JWK:

- Chọn khóa đúng loại, mục đích và thuật toán. Khóa có `use=enc` không phải khóa xác minh chữ ký.
- Nếu có `key_ops`, thao tác `verify` phải phù hợp với mục đích đang thực hiện.
- `kid` giúp định vị khóa nhưng không chứng minh khóa đáng tin cậy. Độ tin cậy đến từ việc lấy khóa qua JWKS URI thuộc issuer đã được xác nhận.
- `alg` trong JWK có thể giúp giới hạn cách dùng khóa; ứng dụng vẫn cần danh sách thuật toán được phép do chính sách cấu hình quyết định.
- Không đưa JWK đối xứng chứa bí mật (`kty=oct` với tham số khóa bí mật `k`) vào JWKS công khai. Khóa đối xứng dùng chung không thể công bố cho mọi bên mà vẫn giữ được tính bí mật.

## 3. JWKS được sử dụng ở đâu trong OAuth/OIDC?

Trường hợp thường gặp là RP xác minh chữ ký ID token do OP phát hành. Khi Resource Server nhận access token dạng JWT, nó cũng có thể cần khóa công khai của Authorization Server để xác minh token, theo hợp đồng và metadata mà hệ thống đó công bố.

Hai trường hợp này có điểm chung là xác minh chữ ký, nhưng chính sách chấp nhận token khác nhau:

| Token | Bên xác minh thường gặp | Mục đích và kiểm tra bổ sung |
| --- | --- | --- |
| ID token | RP/client OIDC | Xác nhận kết quả xác thực người dùng; kiểm tra `iss`, `aud`, thời hạn, nonce và các quy tắc OIDC. |
| JWT access token | Resource Server/API | Kiểm tra quyền truy cập API; xác minh issuer, audience của API, thời hạn, scope/permission và các ràng buộc của profile access token được sử dụng. |

Không được dùng ID token thay cho access token khi gọi API. Resource Server cũng không nên chấp nhận ID token chỉ vì chữ ký hợp lệ. Ngược lại, RP không nên coi access token là bằng chứng đăng nhập người dùng nếu hợp đồng giao thức không quy định mục đích đó.

Access token có thể là JWT hoặc opaque token. Với opaque token, Resource Server thường dùng introspection hoặc cơ chế kiểm tra được Authorization Server quy định, chứ không tìm cách giải mã hoặc tự xác minh bằng JWKS. Việc có JWKS URI không có nghĩa mọi token của hệ thống đều là JWT.

## 4. Quan hệ giữa issuer, discovery, JWKS và JWT

Chuỗi tin cậy có thể biểu diễn như sau:

```mermaid
flowchart TD
    A[Issuer đã được cấu hình và tin cậy] --> B[Lấy OIDC/OAuth metadata qua HTTPS]
    B --> C[Kiểm tra issuer trong metadata]
    C --> D[Đọc jwks_uri]
    D --> E[Tải JWKS và cache theo chính sách]
    E --> F[Nhận JWT từ endpoint / client]
    F --> G[Đọc kid và alg như dữ liệu chưa tin cậy]
    G --> H[Chọn khóa phù hợp từ JWKS của issuer]
    H --> I[Xác minh chữ ký bằng thuật toán được cho phép]
    I --> J[Kiểm tra iss, aud, exp và claim theo loại token]
    J --> K[Chấp nhận token nếu toàn bộ điều kiện đạt]
```

Các bước này phải gắn với cùng một issuer. Không dùng khóa lấy từ JWKS của một OP để xác minh token của OP khác chỉ vì hai bên tình cờ dùng cùng `kid` hoặc cùng loại thuật toán. Nếu ứng dụng hỗ trợ nhiều issuer, cần lưu cấu hình và cache khóa tách biệt theo issuer, đồng thời kiểm tra chính xác claim `iss`.

Thông tin trong header JWT, bao gồm `kid`, `alg`, `jku` hoặc `x5u`, là dữ liệu do người gửi token cung cấp và chưa đáng tin cậy trước khi xác minh. Ứng dụng nên lấy khóa từ JWKS URI đã tin cậy trong metadata. Không tự động tải khóa từ URL `jku` hoặc `x5u` bất kỳ trong token; hành vi này có thể dẫn đến SSRF, lấy khóa của kẻ tấn công hoặc nhầm nguồn tin cậy. Nếu một triển khai có yêu cầu đặc biệt phải sử dụng các trường URL đó, cần ràng buộc chặt bằng allowlist và chính sách nguồn khóa đã được xác nhận.

## 5. Chọn khóa xác minh từ JWKS

Một JWT ký bất đối xứng thường có header chứa `alg` và `kid`, ví dụ:

```json
{
  "alg": "RS256",
  "kid": "signing-key-2026-02",
  "typ": "JWT"
}
```

RP hoặc Resource Server dùng `kid` để tìm JWK tương ứng trong bộ khóa của issuer đã tin cậy. Sau đó, bên nhận kiểm tra khóa có đúng loại, đúng mục đích và phù hợp với thuật toán đã cấu hình hay không, rồi dùng thư viện JWT/mật mã đáng tin cậy để xác minh chữ ký.

Quy trình lựa chọn nên tuân theo các nguyên tắc:

1. Chỉ dùng JWKS được lấy từ `jwks_uri` gắn với issuer đã cấu hình và đã xác nhận.
2. Tìm khóa theo `kid` trong bộ khóa đó. Không tìm thấy khóa thì xử lý theo quy trình làm mới JWKS; không chọn đại một khóa khác.
3. Kiểm tra `kty`, `use`, `key_ops` và `alg` nếu các thuộc tính đó có mặt; loại bỏ khóa không phù hợp.
4. Áp dụng allowlist thuật toán do ứng dụng cấu hình. Không cho token tự quyết định thuật toán mà thư viện phải chấp nhận.
5. Xác minh chữ ký bằng thư viện đã được kiểm chứng; không tự viết thuật toán mật mã hoặc chỉ giải mã payload rồi tin nội dung.
6. Sau khi chữ ký hợp lệ, kiểm tra claim và ngữ cảnh theo đúng loại token.

`kid` có thể vắng mặt trong một số cấu hình hoặc token. Khi đó, chỉ được chọn khóa nếu chính sách và thư viện có thể xác định duy nhất một khóa phù hợp; nếu có nhiều khả năng hoặc không thể xác định an toàn, phải từ chối token. Không dùng fallback tùy tiện để tránh lỗi xác minh.

### 5.1. Khóa công khai và khóa bí mật

Với chữ ký bất đối xứng, OP giữ private key để ký; bên nhận dùng public key để xác minh. Nhiều RP và Resource Server có thể xác minh mà không cần được trao private key. Đây là lý do JWKS công khai thường cung cấp khóa công khai.

Với chữ ký đối xứng như HMAC, bên ký và bên xác minh cùng giữ một bí mật. Công bố bí mật đó qua JWKS công khai sẽ làm mất tính bảo mật. Vì vậy, không thể xử lý khóa HMAC như một khóa công khai có thể chia sẻ. Việc lựa chọn thuật toán và mô hình khóa phải phù hợp với kiến trúc, số lượng bên xác minh và khả năng bảo vệ secret.

## 6. Xác minh ID token bằng khóa JWKS

Đối với OIDC, RP thường xác minh ID token nhận từ token endpoint. Trước khi tạo phiên đăng nhập, RP cần kiểm tra tối thiểu:

| Kiểm tra | Cách thực hiện |
| --- | --- |
| Chữ ký | Xác minh bằng khóa công khai phù hợp lấy từ JWKS của OP đã tin cậy. |
| Thuật toán | Chỉ chấp nhận thuật toán trong allowlist của RP; từ chối `none` khi chính sách yêu cầu chữ ký. |
| `iss` | Khớp chính xác issuer đã cấu hình và metadata đã xác nhận. |
| `aud` | Phải bao gồm `client_id` của RP. |
| `azp` | Kiểm tra theo quy tắc OIDC, đặc biệt khi ID token có nhiều audience hoặc claim này xuất hiện. |
| `exp` | Token chưa hết hạn; có thể cho phép clock skew nhỏ theo chính sách. |
| `iat` | Thời điểm phát hành hợp lý theo chính sách thời gian của hệ thống. |
| `nonce` | Khớp nonce RP đã lưu cho yêu cầu xác thực đang chờ. |
| `auth_time`, `acr`, `amr` | Kiểm tra khi ứng dụng yêu cầu thời điểm hoặc mức/phương thức xác thực cụ thể. |

Nếu RP yêu cầu UserInfo bằng access token, RP phải kiểm tra `sub` trong phản hồi UserInfo trùng với `sub` trong ID token. Chữ ký ID token hợp lệ không tự chứng minh mọi claim đều phù hợp với chính sách nghiệp vụ.

### 6.1. Ví dụ luồng xác minh

```mermaid
sequenceDiagram
    participant RP as Relying Party
    participant OP as OpenID Provider
    participant JWKS as JWKS endpoint

    RP->>OP: Lấy metadata từ issuer đã cấu hình
    OP-->>RP: Metadata chứa issuer và jwks_uri
    RP->>RP: Xác nhận issuer khớp cấu hình
    RP->>JWKS: GET jwks_uri qua HTTPS
    JWKS-->>RP: JWKS chứa các public JWK
    RP->>OP: Hoàn tất Authorization Code Flow
    OP-->>RP: ID token đã ký
    RP->>RP: Đọc kid/alg và chọn khóa trong JWKS
    RP->>RP: Xác minh chữ ký và kiểm tra claim OIDC
    RP-->>RP: Chấp nhận đăng nhập nếu mọi kiểm tra đạt
```

Ví dụ mô tả bằng giả mã, không gắn với một thư viện hoặc ngôn ngữ cụ thể:

```text
trustedIssuer = configuredIssuer
metadata = fetchMetadataFor(trustedIssuer)
require metadata.issuer == trustedIssuer
jwks = loadTrustedJwks(metadata.jwks_uri)

header = parseUntrustedJwtHeader(idToken)
require header.alg in configuredAllowedAlgorithms
key = selectCompatibleKey(jwks, header.kid, header.alg)
require key exists

claims = verifyJwtSignatureAndReturnClaims(idToken, key, header.alg)
require claims.iss == trustedIssuer
require clientId in claims.aud
require claims.exp is valid
require claims.nonce == nonceStoredForThisLogin
require otherOidcConditions(claims)

createApplicationSession(claims.iss, claims.sub)
```

Đây là trình tự khái niệm. Trong triển khai thực tế, hãy dùng thư viện OIDC/JWT đã được kiểm chứng để xử lý các trường hợp như audience dạng mảng, clock skew, kiểm tra `azp`, định dạng khóa và các quy tắc bắt buộc của phiên bản giao thức. Không sao chép giả mã thành bộ xác minh tự xây dựng nếu thư viện đã có chức năng tương ứng.

## 7. Cache JWKS và xử lý thay đổi khóa

Tải JWKS ở mọi lần xác minh sẽ làm tăng độ trễ và phụ thuộc vào khả năng sẵn sàng của OP. Vì vậy, bên nhận thường cache bộ khóa trong một khoảng thời gian. Máy chủ có thể cung cấp header HTTP như `Cache-Control`, `ETag` và `Last-Modified` để hỗ trợ cache và cập nhật có điều kiện.

Chính sách cache cần cân bằng hiệu năng và khả năng nhận biết thay đổi khóa:

- Tôn trọng `Cache-Control` và thời gian cache do nhà phát hành công bố, trong giới hạn chính sách vận hành của ứng dụng.
- Dùng `ETag`/`If-None-Match` hoặc `Last-Modified`/`If-Modified-Since` nếu endpoint hỗ trợ để tránh tải lại toàn bộ dữ liệu không cần thiết.
- Cache khóa theo issuer và endpoint đã xác nhận; không trộn cache giữa các issuer hoặc môi trường.
- Dùng giới hạn thời gian và kích thước cache; tránh tải JWKS không giới hạn từ nguồn bên ngoài.
- Khi endpoint tạm thời không truy cập được, chỉ dùng khóa đã cache theo chính sách còn hiệu lực. Không chấp nhận một token mới bằng khóa chưa xác minh hoặc tự chuyển sang bỏ qua chữ ký.

### 7.1. Khi gặp `kid` chưa biết

Tình huống thường gặp là OP vừa xoay vòng khóa, token mới được ký bằng khóa mới nhưng RP vẫn đang giữ JWKS cũ trong cache. Khi nhận `kid` chưa biết, bên nhận có thể thực hiện một lần làm mới JWKS sớm, sau đó thử tìm khóa lại. Nếu vẫn không tìm thấy, phải từ chối token và ghi nhận lỗi phù hợp.

Không tải lại JWKS vô hạn mỗi khi nhận một `kid` bất kỳ. Kẻ tấn công có thể gửi nhiều JWT giả với `kid` ngẫu nhiên để buộc ứng dụng liên tục gọi endpoint, tạo tải hoặc gây cạn tài nguyên. Có thể dùng giới hạn tần suất, single-flight refresh (gộp các lần tải đồng thời), backoff và thời gian tối thiểu giữa các lần refresh.

Không nên coi việc không tìm thấy `kid` là lý do để bỏ qua kiểm tra chữ ký. Nếu không thể tìm được khóa đáng tin cậy, token không thể được xác minh và phải bị từ chối.

## 8. Xoay vòng khóa (key rotation)

OP cần thay khóa định kỳ, khi khóa sắp hết hạn, khi thay đổi thuật toán hoặc khi có dấu hiệu khóa bị lộ. Xoay vòng đúng cách giúp các token mới dùng khóa mới trong khi các token đã phát hành bằng khóa cũ vẫn có thể được xác minh trong thời gian cần thiết.

Một quy trình xoay vòng thông thường gồm các giai đoạn:

1. **Tạo khóa mới:** tạo key pair trong hệ thống quản lý khóa; private key được bảo vệ và public key có `kid` riêng.
2. **Công bố trước:** đưa public key mới vào JWKS trước khi dùng nó ký token, để bên nhận có thời gian tải và cache khóa.
3. **Chuyển sang ký bằng khóa mới:** OP bắt đầu phát hành token với `kid` mới. Trong giai đoạn chuyển tiếp, JWKS có thể chứa cả khóa cũ và mới.
4. **Duy trì khóa cũ:** giữ public key cũ đủ lâu để xác minh token còn hạn được ký trước thời điểm chuyển đổi, tính cả thời gian cache và clock skew theo chính sách.
5. **Gỡ khóa cũ:** khi không còn token hợp lệ cần khóa cũ, loại khóa khỏi JWKS và kết thúc vòng đời khóa cũ theo quy trình quản lý khóa.

```mermaid
flowchart LR
    A[Tạo key pair mới] --> B[Đưa public key mới vào JWKS]
    B --> C[Bên nhận tải/cập nhật cache]
    C --> D[OP bắt đầu ký bằng kid mới]
    D --> E[Giữ public key cũ trong giai đoạn chuyển tiếp]
    E --> F[Token cũ hết hạn và cache được cập nhật]
    F --> G[Gỡ public key cũ khỏi JWKS]
```

Khoảng thời gian công bố trước cần đủ để các bên nhận cập nhật cache trước khi token mới xuất hiện. Thời gian giữ khóa cũ phụ thuộc thời hạn token tối đa, clock skew, thời gian cache và độ trễ phân phối. Nếu xóa khóa cũ quá sớm, các token cũ còn hợp lệ có thể bị từ chối; nếu giữ quá lâu, hệ thống tiếp tục tin cậy khóa không còn cần thiết.

### 8.1. Khi khóa bị lộ hoặc nghi bị xâm nhập

Nếu private key ký token bị lộ, kẻ tấn công có thể tạo token giả mang chữ ký hợp lệ đối với public key tương ứng. Đây là sự cố nghiêm trọng hơn một lần thay khóa định kỳ. Đội vận hành cần có quy trình ứng phó gồm:

- Ngừng sử dụng khóa bị ảnh hưởng để ký token và tạo khóa mới trong môi trường an toàn.
- Cập nhật JWKS và chính sách cache để các bên nhận loại bỏ khóa bị xâm nhập nhanh nhất có thể.
- Đánh giá token đã phát hành trong khoảng thời gian khóa có thể bị lộ; thu hồi phiên hoặc token theo khả năng của hệ thống.
- Kiểm tra log, quyền truy cập kho khóa, pipeline phát hành và các thành phần có thể đã đọc private key.
- Thông báo cho các RP/Resource Server tích hợp và xác nhận họ đã tải bộ khóa mới hoặc áp dụng biện pháp khẩn cấp.

Xóa public key khỏi JWKS không đảm bảo mọi bên nhận lập tức ngừng tin khóa đó vì họ có thể đang giữ bản cache cũ. Cần có cơ chế phân phối thay đổi khẩn cấp, thời gian cache phù hợp, giám sát và quy trình phối hợp với các bên tích hợp. Không thể mặc định rằng xóa khóa ở một endpoint sẽ tự động vô hiệu hóa mọi token đã phát hành.

## 9. Bảo vệ nguồn JWKS và endpoint metadata

JWKS chỉ có ích khi nguồn khóa được tin cậy. Các kiểm soát sau giúp tránh việc thay thế nguồn khóa hoặc làm lộ dữ liệu:

- Chỉ truy cập metadata và JWKS qua HTTPS; xác minh chứng thư TLS và hostname theo cơ chế chuẩn của nền tảng.
- Cấu hình issuer từ nguồn quản trị đáng tin cậy; không lấy issuer hoặc JWKS URI tùy ý từ tham số do người dùng điều khiển.
- Kiểm tra `issuer` trong metadata khớp chính xác với issuer dự kiến trước khi dùng `jwks_uri`.
- Không tin URL khóa nằm trong header JWT (`jku`, `x5u`) nếu không có chính sách allowlist được kiểm soát độc lập.
- Giới hạn redirect HTTP, kích thước phản hồi, thời gian chờ và số lần thử khi tải metadata/JWKS để giảm rủi ro SSRF và DoS.
- Theo dõi thay đổi bất thường về số lượng khóa, loại khóa, thuật toán, `kid` và nội dung JWKS; cảnh báo nếu khóa đối xứng hoặc private material xuất hiện ở endpoint công khai.
- Tách issuer và JWKS giữa môi trường phát triển, kiểm thử và production; tránh dùng chung khóa ký giữa các môi trường.
- Bảo vệ private key bằng KMS/HSM hoặc kho khóa phù hợp; phân quyền tối thiểu và ghi nhận hoạt động sử dụng khóa.

JWKS công khai không cần bí mật về khả năng đọc, nhưng tính toàn vẹn và nguồn gốc của nó rất quan trọng. Nếu kẻ tấn công kiểm soát được JWKS mà RP tin cậy, họ có thể đưa public key của mình vào và ký token giả tương ứng. Do đó, bảo vệ issuer, DNS, TLS, cấu hình metadata và hạ tầng OP đều nằm trong chuỗi bảo mật của việc xác minh token.

## 10. Những lỗi thường gặp khi dùng JWKS

| Lỗi | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Chỉ giải mã JWT rồi tin claim | Payload có thể bị sửa hoặc token giả có thể được tạo. | Xác minh chữ ký bằng khóa tin cậy trước khi dùng claim. |
| Tin `kid` như bằng chứng xác thực | Kẻ tấn công có thể tự đặt `kid` trong token. | Dùng `kid` để tìm khóa trong JWKS đã tin cậy; sau đó vẫn xác minh chữ ký. |
| Chấp nhận thuật toán do token tự chọn | Có thể dẫn đến algorithm confusion hoặc chấp nhận thuật toán yếu/không mong muốn. | Cấu hình allowlist thuật toán và kiểm tra loại khóa tương ứng. |
| Tải khóa từ `jku`/`x5u` tùy ý | SSRF hoặc dùng khóa do kẻ tấn công kiểm soát. | Dùng JWKS URI từ metadata issuer tin cậy; áp dụng allowlist nếu có ngoại lệ. |
| Dùng khóa của issuer khác | Token từ nguồn khác có thể bị chấp nhận nhầm. | Gắn cache và bộ khóa với issuer; kiểm tra `iss` chính xác. |
| Chọn khóa `enc` để xác minh chữ ký | Dùng sai mục đích khóa. | Kiểm tra `use`, `key_ops`, `kty` và thuật toán. |
| Xóa khóa cũ ngay khi bắt đầu xoay vòng | Token hợp lệ đã ký bằng khóa cũ có thể bị từ chối. | Duy trì public key cũ đến khi hết thời hạn xác minh cần thiết. |
| Không cập nhật cache khi có `kid` mới | Token mới hợp lệ bị từ chối. | Làm mới JWKS có giới hạn khi gặp khóa chưa biết. |
| Refresh JWKS với mọi `kid` lạ, không giới hạn | Có thể bị lợi dụng gây DoS vào ứng dụng hoặc OP. | Gộp yêu cầu, rate limit, backoff và giới hạn refresh. |
| Công bố private key trong JWKS | Bên ngoài có thể giả mạo token. | Chỉ công bố public key; giữ private key trong kho bảo vệ. |

## 11. Checklist triển khai

**Nguồn khóa và cấu hình**

- [ ] Issuer được cấu hình từ nguồn đáng tin cậy và so khớp chính xác với metadata.
- [ ] `jwks_uri` được lấy từ metadata của issuer, truy cập qua HTTPS.
- [ ] JWKS được cache theo issuer và theo chính sách cache; có giới hạn kích thước và thời gian.
- [ ] Public JWKS không chứa private key hoặc bí mật đối xứng.

**Xác minh token**

- [ ] `kid` chỉ được dùng để tìm khóa trong JWKS tin cậy.
- [ ] Kiểm tra `kty`, `use`, `key_ops` và thuật toán phù hợp.
- [ ] Chỉ chấp nhận thuật toán trong allowlist; dùng thư viện JWT/mật mã đã được kiểm chứng.
- [ ] Xác minh chữ ký trước khi tin claim; kiểm tra `iss`, `aud`, `exp` và các claim theo loại token.
- [ ] Với ID token, kiểm tra `nonce` và các điều kiện OIDC cần thiết.
- [ ] Không dùng ID token thay access token; Resource Server kiểm tra audience và quyền của API.

**Vòng đời khóa và vận hành**

- [ ] Có quy trình công bố khóa mới trước khi dùng để ký.
- [ ] Giữ khóa cũ trong thời gian chuyển tiếp đủ để xác minh token còn hạn.
- [ ] Có xử lý giới hạn khi gặp `kid` chưa biết và không bỏ qua xác minh chữ ký.
- [ ] Có quy trình khẩn cấp khi private key bị lộ, bao gồm cập nhật JWKS, cache và phiên/token liên quan.
- [ ] Theo dõi thay đổi JWKS, quyền truy cập kho khóa và hoạt động ký token.

Khi vận hành xác minh token, hãy nhớ rằng JWKS trả lời câu hỏi **khóa công khai nào có thể dùng để kiểm tra chữ ký của issuer này?** Nó không tự trả lời token có dành cho ứng dụng hiện tại, còn hạn hay có quyền truy cập API hay không. Những điều kiện đó phải được kiểm tra riêng sau khi chữ ký đã hợp lệ.
