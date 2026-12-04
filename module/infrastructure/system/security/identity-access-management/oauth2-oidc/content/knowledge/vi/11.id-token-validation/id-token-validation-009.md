# Khóa ký, key ID và luân chuyển JWKS

ID token trong OpenID Connect (OIDC) thường là JSON Web Token (JWT) được ký bằng khóa riêng của OpenID Provider (OP). Client xác minh chữ ký bằng khóa công khai tương ứng. Provider công bố các khóa công khai này trong **JSON Web Key Set (JWKS)**, thường tại địa chỉ `jwks_uri` lấy từ metadata Discovery đã được xác minh.

Mỗi khóa trong JWKS có thể mang một **key ID (`kid`)** để client chọn khóa phù hợp với JWT đang kiểm tra. `kid` chỉ là dấu hiệu chọn khóa; nó không chứng minh token đáng tin cậy và không thay thế việc kiểm tra chữ ký, issuer, audience, thời hạn hoặc các claim OIDC. Khi provider thay khóa ký, client và resource server cần cập nhật JWKS theo cách có kiểm soát để vừa chấp nhận token hợp lệ trong giai đoạn chuyển tiếp, vừa ngừng tin khóa đã bị loại bỏ hoặc xâm phạm.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, quản lý khóa ký gắn trực tiếp với xác minh ID token, access token dạng JWT, metadata provider, cache và khả năng thu hồi. Các nguyên tắc dưới đây áp dụng cho ứng dụng web, SPA, mobile và dịch vụ nói chung; không phụ thuộc Java, Spring hay một framework cụ thể.

## 1. Vì sao ID token cần chữ ký?

ID token mang thông tin về issuer, chủ thể, client nhận token và ngữ cảnh xác thực. Client phải có cách phát hiện token bị sửa đổi hoặc được tạo bởi một bên không được tin cậy. Với ID token dạng JWS, OP ký phần header và payload bằng khóa riêng; client dùng khóa công khai tương ứng để xác minh chữ ký.

Mô hình khóa bất đối xứng thường có hai phần:

- **Khóa riêng (private signing key):** chỉ OP hoặc hệ thống ký được ủy quyền giữ. Khóa này tạo chữ ký cho ID token.
- **Khóa công khai (public verification key):** được công bố để client xác minh chữ ký. Người dùng khóa công khai không thể suy ra khóa riêng trong điều kiện thuật toán và kích thước khóa phù hợp.

Khóa riêng cần được bảo vệ nghiêm ngặt vì ai có thể sử dụng nó đều có khả năng tạo token mang chữ ký được client tin cậy. Khóa công khai có thể phân phối rộng rãi, nhưng client chỉ được lấy từ nguồn gắn với issuer đã được cấu hình tin cậy.

### Phân biệt khóa ký và khóa mã hóa

Một provider có thể công bố nhiều loại khóa trong JWKS. Khóa ký dùng để tạo/xác minh chữ ký; khóa mã hóa dùng để mã hóa/giải mã nội dung. Không được dùng một khóa chỉ vì nó xuất hiện trong cùng JWKS. Client phải kiểm tra mục đích và thuộc tính khóa theo profile đã thỏa thuận.

Với ID token ký bằng JWS, client cần khóa xác minh chữ ký. Nếu provider dùng ID token mã hóa (JWE), client có thể cần khóa riêng để giải mã, sau đó tiếp tục xác minh chữ ký nếu token được ký rồi mới mã hóa. Quy trình giải mã không thay thế xác minh nguồn phát hành.

## 2. JWK và JWKS là gì?

**JSON Web Key (JWK)** là cấu trúc JSON biểu diễn một khóa mật mã. **JSON Web Key Set (JWKS)** là một đối tượng JSON có trường `keys`, chứa một hoặc nhiều JWK. Provider thường công bố JWKS tại `jwks_uri` trong OIDC Discovery metadata.

Ví dụ JWKS rút gọn cho hai khóa RSA dùng xác minh chữ ký:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-2026-a",
      "alg": "RS256",
      "n": "BASE64URL_MODULUS",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-2026-b",
      "alg": "RS256",
      "n": "BASE64URL_MODULUS_NEW",
      "e": "AQAB"
    }
  ]
}
```

Các giá trị modulus trong ví dụ đã được thay bằng chuỗi minh họa, không phải khóa sử dụng được. Trong giai đoạn xoay khóa, JWKS có thể chứa đồng thời khóa cũ và khóa mới để client xác minh được token được ký bằng một trong hai khóa.

### Các thuộc tính JWK thường gặp

| Thuộc tính | Ý nghĩa | Lưu ý khi xác minh |
|---|---|---|
| `kty` | Loại khóa, ví dụ `RSA`, `EC`, `OKP` | Phải phù hợp với thuật toán đã cấu hình |
| `kid` | Định danh khóa | Dùng chọn khóa trong JWKS của đúng issuer; không phải bằng chứng tin cậy |
| `use` | Mục đích sử dụng, thường `sig` hoặc `enc` | Với xác minh chữ ký, chỉ chọn khóa được phép dùng cho chữ ký nếu thuộc tính này được cung cấp |
| `key_ops` | Các thao tác khóa được phép | Phải tương thích với thao tác verify |
| `alg` | Thuật toán gắn với khóa nếu được chỉ định | Phải phù hợp với allowlist và thuật toán token được phép |
| `n`, `e` | Thành phần modulus và exponent của khóa RSA | Dùng dựng khóa công khai RSA |
| `crv`, `x`, `y` | Curve và tọa độ của khóa EC | Curve phải phù hợp thuật toán đã cấu hình |
| `x` | Thành phần khóa công khai của một số loại OKP | Phải kiểm tra đúng `kty` và `crv` |
| `x5c` | Chuỗi chứng thư X.509 liên quan đến khóa | Chỉ tin khi chuỗi và chính sách chứng thư được xác minh theo hợp đồng |

Không phải mọi JWK đều có mọi thuộc tính. Client cần tuân theo JWK/JWS/OIDC profile đang sử dụng, đồng thời từ chối khóa sai loại, sai mục đích hoặc không tương thích với thuật toán đã cấu hình.

## 3. `kid` là gì và được dùng như thế nào?

`kid` (Key ID) là một định danh trong JOSE header của JWT/JWS để giúp bên xác minh tìm khóa phù hợp trong tập khóa tin cậy. Ví dụ header có thể như sau:

```json
{
  "alg": "RS256",
  "kid": "signing-2026-b",
  "typ": "JWT"
}
```

Khi nhận ID token, client có thể dùng `kid` để chọn JWK tương ứng từ JWKS đã lấy qua `jwks_uri`. `kid` không nhất thiết có ý nghĩa toàn cục; nó chỉ có ý nghĩa trong ngữ cảnh tập khóa/issuer tương ứng. Hai provider khác nhau có thể dùng cùng chuỗi `kid` cho hai khóa khác nhau.

### Những điều `kid` không chứng minh

- `kid` không chứng minh token do issuer tin cậy phát hành.
- `kid` không chứng minh chữ ký hợp lệ.
- `kid` không cho phép client tự tìm khóa từ một URL tùy ý trong token.
- `kid` không cho biết khóa còn hiệu lực hay đã bị thu hồi nếu không có thông tin trust/cấu hình tương ứng.
- `kid` không thay thế kiểm tra `iss`, `aud`, `exp`, `nonce` và các claim OIDC khác.

Header JWT do bên gửi cung cấp và phải được coi là dữ liệu chưa tin cậy cho đến khi chữ ký được xác minh. Client chỉ dùng `kid` như một chỉ mục để tìm khóa trong JWKS của issuer đã xác định từ cấu hình/giao dịch tin cậy. Không tự động tải `jku` hoặc `x5u` từ header JWT; điều đó có thể cho phép token độc hại khiến client truy cập endpoint không được tin cậy hoặc tạo SSRF.

Nếu JWKS có nhiều khóa trùng `kid` hoặc không thể chọn duy nhất một khóa phù hợp, client không nên đoán. Cần từ chối token và ghi nhận lỗi cấu hình/metadata. Provider nên đảm bảo `kid` phân biệt được các khóa đồng thời trong cùng tập khóa.

## 4. Nguồn tin cậy để lấy JWKS

Client không nên tự ghép URL khóa từ `iss` trong token chưa xác minh. Quy trình tin cậy thường bắt đầu từ issuer đã được cấu hình hoặc được chọn qua một quy trình đăng nhập an toàn:

1. Client xác định issuer được phép sử dụng cho ứng dụng/tenant.
2. Client tải OIDC Discovery metadata từ nguồn tin cậy qua HTTPS.
3. Client xác minh trường `issuer` trong metadata khớp chính xác issuer đã cấu hình.
4. Client đọc `jwks_uri` từ metadata đã xác minh.
5. Client tải JWKS qua HTTPS, xác minh kết nối TLS và kiểm tra cấu trúc dữ liệu.
6. Client cache JWKS theo issuer, không chia sẻ khóa giữa các issuer khác nhau.

Với hệ thống nhiều provider, mỗi issuer cần có metadata, JWKS cache, client registration và chính sách thuật toán riêng. Không lấy `iss` từ token chưa xác minh rồi dùng giá trị đó để tải metadata/JWKS; đây là vòng tin cậy sai và có thể mở đường cho SSRF hoặc token substitution.

### Không tải khóa từ header JWT

JWT header có thể chứa `jku` (URL JWKS) hoặc `x5u` (URL chứng thư). Client không nên tự động truy cập các URL này trừ khi có một profile tin cậy, allowlist và quy trình xác minh rõ ràng. Với OIDC thông thường, client nên dùng `jwks_uri` lấy từ metadata của issuer đã được xác minh.

Việc tải URL do token tự khai báo có thể khiến client truy cập địa chỉ nội bộ, metadata cloud hoặc máy chủ ngoài dự kiến. Nếu một hệ thống đặc thù buộc phải hỗ trợ URL khóa trong token, cần giới hạn domain, scheme, port, DNS, redirect và mạng đích; đồng thời ràng buộc URL với cấu hình issuer đã phê duyệt.

## 5. Trình tự chọn khóa và xác minh chữ ký ID token

Client OIDC thường xác minh ID token sau khi đổi authorization code tại token endpoint. Các bước liên quan đến khóa ký như sau:

1. Liên kết token response với giao dịch đã kiểm tra `state` và PKCE.
2. Xác định issuer từ cấu hình/giao dịch đã tin cậy, không từ payload chưa xác minh.
3. Lấy JWKS cache tương ứng với issuer đó.
4. Đọc JOSE header như dữ liệu chưa tin cậy; kiểm tra `alg`, `kid`, `typ` và các tham số liên quan theo profile.
5. Kiểm tra thuật toán có nằm trong allowlist đã cấu hình cho issuer không.
6. Chọn JWK có `kid` phù hợp, đúng `kty`, `use`, `key_ops` và `alg` nếu các thuộc tính này có mặt.
7. Xác minh chữ ký JWS bằng khóa công khai đã chọn.
8. Nếu `kid` không tìm thấy, refresh JWKS có kiểm soát rồi thử chọn lại; nếu vẫn không có khóa phù hợp, từ chối token.
9. Sau khi chữ ký hợp lệ, tiếp tục kiểm tra `iss`, `aud`, `azp`, `exp`, `iat`, `nonce` và các claim OIDC bắt buộc.
10. Chỉ khi mọi kiểm tra đều thành công mới liên kết danh tính và tạo phiên ứng dụng.

```mermaid
flowchart TD
    A[Nhận ID token] --> B[Xác định issuer từ giao dịch tin cậy]
    B --> C[Lấy JWKS cache của issuer]
    C --> D[Đọc header alg và kid như dữ liệu chưa tin cậy]
    D --> E{alg nằm trong allowlist?}
    E -- Không --> X[Từ chối token]
    E -- Có --> F[Tìm JWK theo kid và thuộc tính khóa]
    F --> G{Tìm thấy khóa phù hợp?}
    G -- Không --> H[Refresh JWKS có giới hạn]
    H --> F
    G -- Có --> I[Xác minh chữ ký]
    I --> J{Chữ ký hợp lệ?}
    J -- Không --> X
    J -- Có --> K[Kiểm tra iss, aud, exp, nonce và claim]
    K --> L{Tất cả kiểm tra đạt?}
    L -- Không --> X
    L -- Có --> M[Chấp nhận ID token và tạo phiên]
```

Chữ ký hợp lệ chỉ xác nhận token không bị sửa đổi và được ký bằng khóa tương ứng với khóa công khai đã chọn. Nó không tự chứng minh token dành cho client hiện tại hoặc người dùng có quyền truy cập tài nguyên. Các claim và chính sách ủy quyền vẫn phải được kiểm tra riêng.

## 6. Thuật toán ký và chống algorithm confusion

OIDC Discovery metadata công bố các thuật toán ký ID token được provider hỗ trợ, chẳng hạn `RS256` hoặc thuật toán khác theo cấu hình. Client cần có allowlist thuật toán được chấp nhận cho issuer và client registration. Không chấp nhận thuật toán chỉ vì JWT header tự khai báo.

Các nguyên tắc quan trọng:

- Từ chối `alg: none` trong ID token thông thường.
- Không tự động chấp nhận thuật toán mới chỉ vì provider bắt đầu công bố hoặc JWT header nêu tên.
- Đảm bảo loại khóa khớp thuật toán: khóa RSA cho thuật toán RSA, khóa EC đúng curve cho thuật toán EC, khóa OKP đúng curve cho thuật toán tương ứng.
- Không nhầm chữ ký bất đối xứng với MAC đối xứng; không dùng public key như shared secret.
- Kiểm tra `use`, `key_ops`, `alg` của JWK nếu được cung cấp.
- Theo dõi thay đổi thuật toán như một thay đổi cấu hình bảo mật, có phê duyệt và kiểm thử.

Algorithm confusion xảy ra khi thư viện hoặc ứng dụng cho phép kẻ tấn công điều khiển thuật toán và làm hệ thống diễn giải cùng một dữ liệu khóa theo cách khác. Allowlist rõ ràng, khóa đúng loại và thư viện JOSE được kiểm chứng giúp ngăn nhóm lỗi này.

## 7. Cache JWKS và thời điểm làm mới

JWKS không nên được tải lại ở mọi request. Client/resource server thường cache JWKS để giảm độ trễ và tải cho provider. Tuy nhiên, cache cần có TTL và cơ chế refresh để nhận khóa mới hoặc loại bỏ khóa cũ.

### Cache theo issuer và theo chính sách HTTP

- Cache riêng theo issuer và môi trường; không trộn JWKS của staging với production hoặc tenant khác.
- Tôn trọng `Cache-Control`, `max-age`, `ETag` và `Last-Modified` nếu provider công bố.
- Đặt TTL mặc định có giới hạn nếu provider không cung cấp chính sách cache rõ ràng.
- Dùng conditional request (`If-None-Match`/`If-Modified-Since`) khi phù hợp để giảm dữ liệu truyền.
- Ghi nhận thời điểm tải, tuổi cache, kết quả refresh và phiên bản tập khóa.
- Cập nhật cache nguyên tử sau khi JWKS mới được kiểm tra hợp lệ; không để instance đọc trạng thái dở dang.

### Khi gặp `kid` chưa biết

Provider có thể bắt đầu ký token bằng khóa mới trước khi cache hiện tại hết hạn. Khi client nhận token có `kid` chưa xuất hiện trong cache, client có thể tải JWKS mới một lần theo chính sách. Sau refresh:

- Nếu có khóa mới phù hợp, tiếp tục xác minh chữ ký và claim.
- Nếu `kid` vẫn không có, khóa sai loại hoặc thuật toán không được phép, từ chối token.
- Nếu JWKS endpoint lỗi và không có khóa phù hợp trong cache, không thể xác minh chữ ký; phải từ chối token.

Không để mỗi token có `kid` lạ kích hoạt một lượt tải JWKS. Kẻ tấn công có thể gửi hàng loạt JWT giả với `kid` ngẫu nhiên để tạo tải lên provider và client. Cần single-flight, rate limit, backoff, timeout và cache âm ngắn hạn cho `kid` không tồn tại.

### Cache âm và chống DoS

Cache âm ghi nhận rằng một `kid` không được tìm thấy trong lần refresh gần nhất. TTL cần ngắn và có giới hạn, vì provider có thể công bố khóa mới ngay sau đó. Không dùng cache âm vô thời hạn. Đồng thời giới hạn số lần refresh theo issuer và tránh để request đồng thời tạo nhiều truy vấn giống nhau.

## 8. Luân chuyển khóa định kỳ (planned key rotation)

Provider cần thay khóa ký theo chính sách quản lý khóa, thời hạn sử dụng, thay đổi thuật toán hoặc yêu cầu vận hành. Luân chuyển có kế hoạch thường dùng giai đoạn chồng lấn để client có thể xác minh token ký bằng cả khóa cũ và khóa mới.

### Trình tự luân chuyển thông thường

1. **Tạo khóa mới:** OP tạo cặp khóa mới trong kho khóa tin cậy; khóa riêng không được xuất ra nếu hệ thống hỗ trợ ký trong HSM/KMS.
2. **Công bố khóa công khai:** thêm JWK mới vào JWKS, với `kid` mới và thuộc tính phù hợp.
3. **Cho client cập nhật:** client tải JWKS mới qua refresh định kỳ hoặc khi gặp `kid` mới; cache có cả khóa cũ và mới.
4. **Chuyển ký:** OP bắt đầu ký ID token bằng khóa riêng mới; header JWT chứa `kid` mới.
5. **Duy trì chồng lấn:** OP vẫn công bố khóa công khai cũ trong thời gian token cũ còn hiệu lực và client có thể cần xác minh chúng.
6. **Ngừng dùng khóa cũ:** sau khi không còn token hợp lệ cần khóa cũ, OP ngừng ký bằng khóa đó.
7. **Gỡ khóa cũ:** OP loại khóa cũ khỏi JWKS theo kế hoạch; client refresh cache và ngừng tin khóa cũ.
8. **Lưu hồ sơ:** ghi nhận thời điểm, người phê duyệt, `kid`, thuật toán, phiên bản cấu hình và kết quả xác minh.

```mermaid
sequenceDiagram
    participant OP as OpenID Provider
    participant C as Client / Resource Server
    OP->>OP: Tạo cặp khóa mới (kid-new)
    OP-->>C: JWKS gồm kid-old và kid-new
    C->>C: Tải và cache JWKS đã xác minh
    OP->>OP: Chuyển ký ID token bằng khóa mới
    OP-->>C: ID token có kid-new
    C->>C: Chọn khóa mới và xác minh chữ ký
    Note over OP,C: Giai đoạn chồng lấn; token cũ vẫn có thể còn hạn
    OP->>OP: Ngừng ký bằng khóa cũ
    OP-->>C: JWKS loại kid-old sau thời gian chuyển tiếp
    C->>C: Refresh cache và ngừng tin khóa cũ
```

### Xác định thời gian chồng lấn

Thời gian chồng lấn cần đủ để:

- Client có cơ hội tải JWKS mới trước khi provider bắt đầu dùng khóa mới.
- Token đã ký bằng khóa cũ còn hạn có thể được xác minh đến khi hết hiệu lực theo chính sách.
- Cache JWKS cũ tại các instance được refresh hoặc hết TTL.
- Sai lệch đồng hồ nhỏ và độ trễ truyền cấu hình được tính đến.
- Các vùng, tenant và hệ thống resource server có thời gian cập nhật phù hợp.

Không có một khoảng chồng lấn cố định cho mọi hệ thống. Nó phải dựa trên thời hạn token tối đa, TTL cache, thời gian phát hành/tiêu thụ token, số lượng instance và yêu cầu thu hồi. Gỡ khóa cũ quá sớm có thể làm token hợp lệ bị từ chối; giữ khóa cũ quá lâu làm tăng thời gian một khóa không còn cần thiết vẫn được tin cậy.

## 9. Thu hồi khẩn cấp khi khóa riêng bị xâm phạm

Luân chuyển định kỳ khác với xử lý sự cố. Nếu có bằng chứng hoặc nghi ngờ hợp lý rằng private signing key bị lộ, kẻ tấn công có thể tạo token giả với chữ ký hợp lệ theo khóa công khai đang được client tin cậy. Chỉ tạo khóa mới và chờ hết TTL cache có thể không đủ.

Các bước ứng phó thường gồm:

1. Xác nhận `kid`, issuer, thuật toán và phạm vi hệ thống sử dụng khóa bị nghi ngờ.
2. Dừng sử dụng khóa riêng bị xâm phạm để ký token mới.
3. Gỡ hoặc đánh dấu khóa công khai tương ứng không còn được tin cậy theo cơ chế khẩn cấp của provider.
4. Buộc client/resource server cập nhật JWKS/trust cache sớm, không chờ TTL thông thường.
5. Tạo khóa mới trong môi trường tin cậy, công bố khóa công khai và chuyển ký sau khi client có thể xác minh.
6. Đánh giá token đã được ký trong khoảng thời gian phơi nhiễm, bao gồm ID token và access token nếu dùng chung khóa.
7. Xác định phiên và token có thể đã bị tạo từ token giả; thu hồi phiên/refresh token và yêu cầu xác thực lại khi cần.
8. Điều tra hệ thống quản lý khóa, quyền truy cập, audit log và nguyên nhân lộ khóa.

Khi khóa bị xâm phạm, hệ thống có thể phải từ chối cả token hợp lệ trước đó được ký bằng khóa đó. Đây là đánh đổi có chủ đích để chặn token giả. Không nên giữ khóa bị lộ chỉ để tránh người dùng đăng nhập lại.

### Giới hạn thu hồi JWT tự chứa

Nếu client/resource server chỉ xác minh chữ ký JWT bằng JWKS cache và không kiểm tra trạng thái trực tuyến, token đã phát hành có thể được chấp nhận cho đến khi khóa bị loại khỏi trust cache hoặc token hết hạn. Việc gỡ khóa khỏi JWKS ở provider không tự động xóa khóa khỏi cache của mọi client ngay lập tức.

Để xử lý khẩn cấp, cần cơ chế cập nhật cache nhanh, denylist/kiểm tra trạng thái theo `jti` hoặc issuer-specific key status khi hệ thống hỗ trợ, introspection với opaque token, access token thời hạn ngắn và quy trình vô hiệu hóa phiên. Cần hiểu rõ giới hạn của từng cơ chế; không khẳng định token đã bị thu hồi nếu API vẫn có thể xác minh bằng khóa cache cũ.

## 10. Quản lý vòng đời khóa ký

Khóa ký cần có vòng đời và trạng thái được quản lý, không chỉ là một file private key được thay khi có sự cố.

| Giai đoạn | Công việc chính | Kiểm soát |
|---|---|---|
| Tạo | Sinh khóa bằng nguồn ngẫu nhiên mật mã và thuật toán được phê duyệt | Dùng KMS/HSM khi phù hợp; ghi nhận chủ sở hữu và mục đích |
| Đăng ký | Gắn `kid`, công bố khóa công khai trong JWKS | Đảm bảo `kid` phân biệt, thuộc tính JWK chính xác và issuer đúng |
| Hoạt động | Dùng khóa riêng ký token | Giới hạn quyền ký; audit thao tác và theo dõi bất thường |
| Chuyển tiếp | Công bố khóa mới và duy trì khóa cũ trong thời gian cần thiết | Theo dõi cache, token lifetime và instance cập nhật |
| Ngừng sử dụng | Dừng ký bằng khóa cũ | Xác nhận không còn workload dùng khóa cũ |
| Thu hồi | Loại khóa khỏi trust theo kế hoạch hoặc khẩn cấp | Cập nhật cache và kiểm tra token bị ảnh hưởng |
| Hủy/lưu trữ | Hủy khóa riêng hoặc lưu hồ sơ theo chính sách | Không giữ bản sao ngoài kiểm soát; bảo toàn audit cần thiết |

### Bảo vệ private key

- Giữ khóa riêng trong KMS, HSM hoặc kho khóa được bảo vệ phù hợp với mức độ rủi ro.
- Hạn chế quyền ký theo workload và vai trò; tách quyền quản trị khóa khỏi quyền sử dụng khóa nếu có thể.
- Không commit private key vào repository, không đưa vào container image hoặc artifact phân phối.
- Mã hóa backup và giới hạn người có thể khôi phục; kiểm soát quy trình export/import.
- Ghi audit cho tạo, ký, xoay, thay đổi quyền và thu hồi; không ghi nội dung private key.
- Định kỳ kiểm tra khả năng khôi phục, xoay và thu hồi trong môi trường thử nghiệm.
- Có quy trình khẩn cấp nếu KMS/HSM, tài khoản quản trị hoặc pipeline ký bị xâm phạm.

Nếu khóa không thể export khỏi HSM, quyền gọi thao tác ký vẫn cần được kiểm soát. Kẻ tấn công không cần đọc được private key nếu họ có thể lạm dụng dịch vụ ký để tạo token giả.

## 11. Khi JWKS endpoint hoặc provider không sẵn sàng

Xử lý lỗi phụ thuộc vào việc client đã có khóa phù hợp trong cache hay chưa.

| Tình huống | Hành vi an toàn |
|---|---|
| JWKS endpoint lỗi nhưng cache có khóa phù hợp và còn được tin cậy | Có thể tiếp tục xác minh token trong giới hạn tuổi cache/grace đã cấu hình |
| Token có `kid` mới, cache không có khóa và JWKS không truy cập được | Không thể xác minh chữ ký; từ chối token |
| `kid` không có sau khi refresh thành công | Từ chối token; không chọn khóa gần giống hoặc khóa của issuer khác |
| JWKS trả JSON sai cấu trúc hoặc khóa không hợp lệ | Không thay cache last-known-good; phát cảnh báo và xử lý theo chính sách |
| Metadata đổi `jwks_uri` | Xác minh metadata và issuer trước khi chuyển nguồn khóa |
| Provider thu hồi khóa khẩn cấp | Làm mới trust cache sớm và ngừng chấp nhận khóa bị thu hồi |

Không được bỏ qua xác minh chữ ký chỉ vì provider đang lỗi. Nếu cache có khóa đã xác minh, có thể tiếp tục trong giới hạn chính sách; nếu không có khóa phù hợp, phải từ chối token. Last-known-good không có nghĩa là tin khóa cũ vô thời hạn hoặc bỏ qua tín hiệu khóa đã bị xâm phạm.

## 12. Nhiều issuer, tenant và cache khóa

Một ứng dụng có thể hỗ trợ nhiều OP, ví dụ tài khoản tổ chức từ nhiều tenant. Mỗi issuer có thể có `kid` trùng nhau nhưng khóa khác nhau. Vì vậy, cache phải được khóa theo issuer (và tenant/client context nếu kiến trúc yêu cầu), không chỉ theo `kid`.

Ví dụ:

```text
Issuer A:
  kid = key-01 -> public key A

Issuer B:
  kid = key-01 -> public key B
```

Hai `kid` giống nhau không có nghĩa là cùng một khóa. Client phải chọn JWKS theo issuer đã gắn với giao dịch và xác minh claim `iss` trong ID token. Không được lấy khóa từ issuer A để xác minh token của issuer B hoặc ngược lại.

Khi issuer thay đổi, cần quy trình chuyển đổi trust riêng. Không tự động thêm issuer mới hoặc chấp nhận khóa mới chỉ vì endpoint phản hồi thành công. Discovery metadata, `issuer`, `jwks_uri`, TLS và chính sách thuật toán phải được xác minh.

## 13. Giám sát và kiểm toán hoạt động khóa

Vận hành an toàn cần theo dõi cả thay đổi khóa lẫn hành vi xác minh token:

- Danh sách `kid` đang hoạt động, sắp ngừng, đã ngừng và bị thu hồi theo từng issuer.
- Thời điểm tạo, công bố, bắt đầu ký, dừng ký và loại khỏi JWKS.
- Tuổi JWKS cache, thời điểm refresh gần nhất, tỷ lệ refresh thành công/thất bại.
- Số lượng token có `kid` chưa biết, số lần refresh do unknown `kid` và số lần không tìm thấy khóa.
- Tỷ lệ lỗi chữ ký, thuật toán không được phép, khóa sai loại hoặc thuộc tính JWK không phù hợp.
- Thay đổi `jwks_uri`, issuer, thuật toán và metadata Discovery.
- Lượt sử dụng KMS/HSM, principal gọi thao tác ký và các lỗi quyền bất thường.
- Sự kiện token issuance và API access trong thời gian xoay/thu hồi khóa.

Log có thể chứa issuer đã cấu hình, `kid`, thuật toán, client ID, thời điểm, kết quả và correlation ID. Không ghi private key, access token, ID token đầy đủ hoặc refresh token. Nếu cần lưu token phục vụ điều tra, phải có quy trình bảo vệ đặc biệt, quyền truy cập và thời hạn lưu rõ ràng; mặc định nên log metadata đã làm sạch.

## 14. Ví dụ thực tế: provider xoay khóa ký ID token

Một tổ chức có OP phát hành ID token bằng khóa RSA. Client lấy JWKS khi khởi tạo và cache trong thời hạn được provider công bố.

1. OP tạo khóa mới và công bố JWK với `kid=signing-2026-b`, vẫn giữ `signing-2026-a` trong JWKS.
2. Client tải JWKS mới theo lịch hoặc khi gặp `kid` mới, xác minh issuer và cập nhật cache nguyên tử.
3. OP bắt đầu ký ID token mới bằng khóa riêng tương ứng với `signing-2026-b`.
4. Client nhận ID token có header `kid=signing-2026-b`, chọn khóa công khai mới và xác minh chữ ký.
5. Token cũ có `kid=signing-2026-a` vẫn được xác minh trong giai đoạn chuyển tiếp nếu chữ ký và các claim còn hợp lệ.
6. Sau khi token cũ không còn cần xác minh, OP ngừng công bố khóa cũ; client refresh JWKS và loại khóa cũ khỏi cache.

Nếu client gặp token `kid=signing-2026-c` nhưng JWKS refresh không có khóa đó, client từ chối token. Nếu JWKS endpoint tạm thời lỗi và cache vẫn có khóa `signing-2026-a`, client chỉ có thể xác minh token ký bằng khóa đó trong giới hạn trust/cache đã đặt. Client không thể suy ra hoặc tự tạo khóa `signing-2026-c`.

Nếu private key `signing-2026-a` bị lộ, OP phải dừng ký bằng khóa đó và triển khai thu hồi khẩn cấp. Client/resource server cần cập nhật trust cache sớm, từ chối token ký bằng khóa bị xâm phạm và đánh giá các phiên/token đã được cấp trong thời gian phơi nhiễm.

## 15. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Tin `kid` mà không xác minh chữ ký | Chấp nhận token giả chỉ vì header nêu một ID khóa | Dùng `kid` để chọn khóa, sau đó bắt buộc xác minh chữ ký |
| Lấy JWKS từ `jku`/`x5u` tùy ý trong token | SSRF hoặc dùng khóa do kẻ tấn công kiểm soát | Dùng `jwks_uri` từ metadata của issuer tin cậy |
| Chỉ cache theo `kid` | Nhầm khóa giữa các issuer có cùng key ID | Cache theo issuer và ngữ cảnh tenant |
| Chấp nhận mọi `alg` trong JWT header | Algorithm confusion hoặc thuật toán yếu | Allowlist thuật toán theo issuer/client |
| Không kiểm tra `kty`, `use`, `key_ops` | Dùng khóa sai loại hoặc sai mục đích | Kiểm tra thuộc tính JWK trước khi xác minh |
| Không refresh khi gặp khóa mới | Từ chối token hợp lệ sau khi provider xoay khóa | Refresh JWKS có kiểm soát khi unknown `kid` |
| Mỗi unknown `kid` đều gọi JWKS | Bị DoS hoặc khuếch đại sự cố provider | Single-flight, rate limit, backoff và cache âm ngắn hạn |
| Xóa khóa cũ quá sớm | Token hợp lệ đã phát hành bị từ chối | Giai đoạn chồng lấn dựa trên token lifetime và cache TTL |
| Giữ khóa cũ vô thời hạn | Tăng thời gian tin cậy khóa không còn cần thiết | Có lịch dừng ký, gỡ JWKS và xác nhận cache đã cập nhật |
| Không có quy trình thu hồi khẩn cấp | Token giả có thể được chấp nhận sau khi private key lộ | Emergency rollover, cập nhật cache và đánh giá token/phiên |
| Private key nằm trong source hoặc image | Dễ bị sao chép và giả mạo token | KMS/HSM, secret management, quyền tối thiểu và audit |

## 16. Danh sách kiểm tra khi triển khai xác minh JWKS

- Issuer có được cấu hình/đăng ký từ nguồn tin cậy và kiểm tra chính xác không?
- `jwks_uri` có lấy từ Discovery metadata đã xác minh không?
- Kết nối tải metadata/JWKS có dùng HTTPS và xác minh TLS không?
- JWKS cache có tách theo issuer/tenant và có TTL rõ ràng không?
- Client có chọn khóa bằng `kid` trong đúng JWKS và kiểm tra `kty`, `use`, `key_ops`, `alg` không?
- Thuật toán ký có nằm trong allowlist; có từ chối `none` và algorithm confusion không?
- Client có xác minh chữ ký trước khi tin claim ID token không?
- Khi unknown `kid`, refresh có giới hạn, single-flight, timeout và rate limit không?
- Cache âm có TTL ngắn để không bỏ lỡ khóa mới không?
- Provider có kế hoạch công bố khóa mới, giai đoạn chồng lấn và gỡ khóa cũ không?
- Thời gian chồng lấn có tính token lifetime, cache TTL, clock skew và độ trễ triển khai không?
- Có quy trình emergency rollover khi private key bị lộ không?
- Có thể cập nhật trust cache nhanh trên mọi instance khi thu hồi khẩn cấp không?
- Private key có được bảo vệ trong KMS/HSM hoặc kho khóa phù hợp và có audit quyền ký không?
- Log có ghi đủ `kid`, issuer, thuật toán và lỗi nhưng không chứa token/secret không?
- Các tình huống JWKS lỗi, khóa mới, khóa cũ, unknown `kid`, khóa bị thu hồi và nhiều issuer đã được kiểm thử chưa?

## 17. Tài liệu chuẩn nên tham khảo

- **JSON Web Key (JWK) – RFC 7517:** cấu trúc JWK và JWKS.
- **JSON Web Signature (JWS) – RFC 7515:** định dạng chữ ký và quy trình xác minh.
- **JSON Web Algorithms (JWA) – RFC 7518:** thuật toán chữ ký, MAC và mã hóa JSON Web.
- **OpenID Connect Core 1.0:** ID token, thuật toán ký, xác minh chữ ký và claim.
- **OpenID Connect Discovery 1.0:** metadata và `jwks_uri` của OpenID Provider.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo vệ token và cấu hình OAuth hiện đại.

Khóa ký và JWKS là một phần của chuỗi tin cậy OIDC. Client chỉ nên lấy khóa từ issuer đã xác minh, dùng `kid` để chọn khóa phù hợp, kiểm tra thuật toán và thuộc tính JWK, rồi xác minh chữ ký trước khi kiểm tra claim. Xoay khóa cần có giai đoạn chuyển tiếp được tính toán; khi khóa bị xâm phạm, cần thu hồi khẩn cấp và cập nhật trust cache để ngăn token giả tiếp tục được chấp nhận.
