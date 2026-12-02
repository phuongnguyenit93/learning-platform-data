# JWKS và bộ nhớ đệm khóa ở ứng dụng

Một API nhận access token do Keycloak phát hành cần trả lời hai câu hỏi riêng: token có thực sự được ký bởi realm mà API tin cậy hay không, và token đó có được phép dùng cho thao tác đang yêu cầu hay không. JWKS giúp ứng dụng lấy khóa công khai để giải quyết phần xác minh chữ ký. Bộ nhớ đệm khóa giúp việc xác minh không phụ thuộc vào một lần gọi Keycloak cho mỗi request.

Trong chương **Khóa và bí mật** của nền tảng quản lý danh tính tập trung Keycloak, bài này tập trung vào phía ứng dụng sử dụng khóa: khám phá endpoint, lựa chọn khóa, thiết kế cache và duy trì xác minh đúng khi khóa được xoay hoặc endpoint gặp sự cố. Các nguyên tắc áp dụng cho API gateway, dịch vụ backend và ứng dụng ở nhiều ngôn ngữ; không phụ thuộc vào một framework cụ thể.

## 1. Mục tiêu và phạm vi

Sau bài học, người học có thể:

- Phân biệt JWK, JWKS, khóa ký của realm, chứng chỉ TLS và client secret.
- Liên kết một bộ khóa với đúng issuer, thay vì chỉ tìm theo `kid`.
- Thiết kế việc tải, làm mới và hết hạn cache có giới hạn rõ ràng.
- Xử lý khóa mới mà không tạo quá nhiều request đến Keycloak.
- Giải thích tại sao xóa khóa khỏi Keycloak chưa bảo đảm mọi API lập tức từ chối token cũ.
- Chẩn đoán lỗi xác minh sau khi xoay khóa hoặc thay đổi cấu hình realm.

Phạm vi chính là JWT được ký bất đối xứng, thường gặp khi API xác minh access token từ Keycloak. Quy trình xác minh ID token thuộc bên thực hiện đăng nhập và còn có những kiểm tra theo luồng OIDC. Với SAML, cần xử lý metadata và chứng chỉ ký theo giao thức SAML; không lấy quy trình JWKS trong bài này để thay trực tiếp cho xác minh SAML assertion.

## 2. JWK và JWKS mang thông tin gì?

**JWK — JSON Web Key** là cách biểu diễn khóa dưới dạng JSON. **JWKS — JSON Web Key Set** là một đối tượng chứa mảng `keys`. Với endpoint công khai dùng để xác minh chữ ký, ứng dụng nhận phần công khai của khóa bất đối xứng. Các trường như `kty`, `kid`, `use`, `key_ops` và `alg` mô tả loại khóa, định danh và mục đích sử dụng; nhiều trường là tùy chọn theo định dạng JWK. [RFC 7517 — JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517.html).

Ví dụ cấu trúc của một JWKS chứa khóa RSA:

```json
{
  "keys": [
    {
      "kid": "realm-signing-rsa-2026-b",
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "n": "<modulus-duoc-ma-hoa-base64url>",
      "e": "AQAB"
    }
  ]
}
```

`n` trong ví dụ là chỗ giữ chỗ, không phải khóa hợp lệ để chạy thử. `n` và `e` là các thành phần công khai của RSA; ví dụ không chứa phần khóa riêng.

| Thành phần | Vai trò khi xác minh |
|---|---|
| `keys` | Danh sách các JWK trong cùng một tài liệu |
| `kid` | Gợi ý định danh để tìm khóa phù hợp với header token |
| `kty` | Loại khóa, chẳng hạn RSA hoặc EC |
| `use` | Mục đích tổng quát, chẳng hạn `sig` cho chữ ký |
| `key_ops` | Các phép toán được phép nếu nhà phát hành cung cấp trường này |
| `alg` | Thuật toán dự kiến dùng với khóa nếu trường này hiện diện |
| `n`, `e` | Vật liệu khóa công khai RSA |
| `x5c` | Chuỗi chứng chỉ X.509 nếu được cung cấp |

Ứng dụng cần phân biệt bốn loại dữ liệu vận hành:

| Dữ liệu | Ai thường giữ? | Công dụng |
|---|---|---|
| Khóa riêng ký token của realm | Keycloak hoặc hệ thống quản lý khóa được tích hợp | Tạo chữ ký |
| Khóa công khai qua JWKS | Keycloak công bố; ứng dụng tải và cache | Xác minh chữ ký |
| Client secret | Keycloak và confidential client tương ứng | Xác thực client trong các luồng có sử dụng secret |
| Chứng chỉ TLS của hostname | Endpoint HTTPS và hệ thống quản lý chứng chỉ | Bảo vệ kết nối mạng |

Việc gia hạn chứng chỉ HTTPS không tự đồng nghĩa với xoay khóa ký JWT. Tương tự, đổi client secret không tự làm khóa công khai trong JWKS thay đổi. Nhầm các vòng đời này thường dẫn đến sửa sai thành phần khi xác minh token gặp lỗi.

## 3. Lấy đúng JWKS từ đúng realm

Giả sử ứng dụng được cấu hình tin cậy issuer:

```text
https://sso.example.net/realms/learning
```

Keycloak cung cấp tài liệu discovery tại:

```text
https://sso.example.net/realms/learning/.well-known/openid-configuration
```

Tài liệu này có `issuer` và `jwks_uri`. Endpoint khóa thường có dạng:

```text
https://sso.example.net/realms/learning/protocol/openid-connect/certs
```

Endpoint `certs` công bố những khóa công khai được bật trong realm. Một realm có thể công bố nhiều khóa để phục vụ xác minh token. Hãy ưu tiên đọc `jwks_uri` từ discovery đã được kiểm tra, vì base path công khai có thể thay đổi theo cấu hình triển khai. [Keycloak — Securing applications and services with OpenID Connect](https://www.keycloak.org/securing-apps/oidc-layers).

Một chuỗi tin cậy phù hợp là:

```text
Cấu hình issuer được quản trị
    → discovery của issuer đó qua HTTPS
    → kiểm tra issuer trong discovery khớp chính xác
    → chấp nhận jwks_uri theo chính sách endpoint
    → tải JWKS qua HTTPS
    → chọn khóa và xác minh token
```

Discovery yêu cầu kiểm tra sự nhất quán của issuer; HTTPS bảo vệ quá trình lấy metadata. `jwks_uri` có thể nằm trên một hostname khác issuer theo mô hình của nhà cung cấp, vì vậy chính sách cho phép endpoint cần được cấu hình có chủ đích. Không tự coi mọi URL do một chuỗi nhập vào cung cấp là đáng tin. [OpenID Connect Discovery 1.0 — Provider Configuration Validation](https://openid.net/specs/openid-connect-discovery-1_0.html#ProviderConfigurationValidation).

### Kiểm tra thủ công mà không cần gửi token

Các lệnh sau dành cho shell có `curl` và `jq`; hostname chỉ là ví dụ:

```bash
curl --fail --silent --show-error \
  'https://sso.example.net/realms/learning/.well-known/openid-configuration' \
  | jq '{issuer, jwks_uri}'

curl --fail --silent --show-error --include \
  'https://sso.example.net/realms/learning/protocol/openid-connect/certs'

curl --fail --silent --show-error \
  'https://sso.example.net/realms/learning/protocol/openid-connect/certs' \
  | jq '.keys[] | {kid, kty, use, alg}'
```

Khi điều tra, xem cả HTTP status, header cache và danh sách khóa. Một proxy có thể trả `200` nhưng body là trang HTML đăng nhập hoặc trang lỗi. Chỉ thấy kết nối HTTPS thành công chưa chứng minh đã lấy được JWKS hợp lệ.

Không cần gửi bearer token hay client secret chỉ để đọc endpoint khóa công khai. Cũng không đưa token production vào công cụ giải mã JWT trực tuyến để tìm `kid`; có thể đọc header bằng công cụ cục bộ, đồng thời nhớ rằng giải mã chỉ giúp quan sát dữ liệu.

## 4. `kid` là chỉ mục, không phải bằng chứng tin cậy

Header của một JWS có thể như sau:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "realm-signing-rsa-2026-b"
}
```

Trước khi xác minh chữ ký, các trường này vẫn do bên gửi token cung cấp. `kid` giúp tìm ứng viên trong bộ khóa đã được gắn với issuer tin cậy. Việc tìm thấy một khóa cùng `kid` không chứng minh token hợp lệ.

Ứng dụng nên lưu khóa theo miền tin cậy đầy đủ, ví dụ:

```text
issuer đã cấu hình + jwks_uri đã duyệt + chính sách xác minh
    → snapshot JWKS
        → tập khóa ứng viên theo kid, loại khóa và thuật toán
```

Không dùng một bản đồ toàn cục chỉ có `kid → public key` cho mọi realm. Hai realm khác nhau có thể có `kid` trùng nhau. Đặc biệt trong hệ thống nhiều tenant, một token từ tenant A không được phép chọn khóa của tenant B chỉ vì định danh trùng.

Quy trình lựa chọn cần xử lý cả trường hợp dữ liệu bất thường:

- Nếu có `use`, khóa phải phù hợp với mục đích chữ ký.
- Nếu có `key_ops`, thao tác xác minh phải được phép.
- Nếu có `alg`, giá trị phải tương thích với chính sách thuật toán đã cấu hình.
- Loại khóa và các tham số công khai phải dùng được với thuật toán đã chọn.
- Nếu nhiều ứng viên gây mơ hồ trong cùng chính sách, dừng và báo lỗi thay vì chọn phần tử đầu tiên.

Với luồng Keycloak mà ứng dụng yêu cầu `kid`, thiếu `kid` là lỗi cần từ chối theo hợp đồng tích hợp. Không tự suy ra “JWKS chỉ có một phần tử nên dùng luôn” nếu thư viện và chính sách chưa quy định hành vi đó. Khi thay khóa, dùng định danh mới giúp các bộ xác minh nhận biết rõ khóa mới; tái sử dụng cùng `kid` cho vật liệu khóa khác khiến cache khó xử lý an toàn.

Ứng dụng phải khóa tập thuật toán được chấp nhận, gắn khóa với issuer, kiểm tra audience và bảo vệ các đường dẫn tra cứu từ dữ liệu token. Đặc biệt, không tự tải URL trong header `jku` hoặc `x5u` của token chưa tin cậy; điều đó có thể tạo đường tấn công SSRF. [RFC 8725 — JWT Best Current Practices, các mục 3.1, 3.8–3.10](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

## 5. Xác minh chữ ký chỉ là một bước

Sau khi chọn khóa, thư viện phải thực sự kiểm tra chữ ký trên nội dung JWS gốc. Đọc payload bằng Base64url rồi tin các trường trong đó không thay thế bước này.

Với access token cho một API, chính sách ứng dụng cần quy định ít nhất:

| Kiểm tra | Ví dụ mong đợi |
|---|---|
| Issuer | Đúng realm `https://sso.example.net/realms/learning` |
| Audience | Có API đích, chẳng hạn `learning-api` |
| Thời gian | Chưa quá hạn `exp`; thỏa `nbf` nếu có |
| Loại token | Token đúng mục đích mà API chấp nhận |
| Thuật toán | Nằm trong danh sách cấu hình trước |
| Phân quyền | Scope, role hoặc điều kiện nghiệp vụ cần thiết |

Ý nghĩa của `iss`, `aud`, `exp` và `nbf` được định nghĩa trong JWT. Cho phép độ lệch đồng hồ nhỏ có thể cần thiết cho kiểm tra thời gian, nhưng độ lệch đó phải được cấu hình và theo dõi; nó không phải cách kéo dài hạn token tùy ý. [RFC 7519 — Registered Claim Names](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1).

Không dùng `azp` như cách thay thế mặc định cho audience của API. Nếu token chưa có audience cần thiết, cần kiểm tra cấu hình phát hành token và ánh xạ audience trong Keycloak, sau đó kiểm tra token mới. Cũng không dùng ID token làm bearer token cho API chỉ vì hai loại token được cùng realm ký.

Cache JWKS chỉ lưu thông tin khóa, không lưu quyết định “người dùng này luôn được phép”. Một token dùng khóa đã cache vẫn phải được kiểm tra thời hạn, audience và quyền ở mỗi lần sử dụng phù hợp với kiến trúc ứng dụng.

## 6. Vì sao phải có cache và vì sao cache cần giới hạn?

Giả sử một API nhận 8.000 request mỗi giây. Nếu mỗi request đều tải JWKS thì riêng API đó có thể tạo hàng nghìn kết nối đọc khóa mỗi giây, dù trong nhiều giờ bộ khóa không thay đổi. Chi phí mạng này không giúp chữ ký được xác minh tốt hơn.

Ngược lại, tải một lần rồi giữ mãi tạo hai vấn đề:

1. Token dùng khóa mới có thể bị từ chối sau một lần xoay khóa hợp lệ.
2. Khóa đã bị loại khỏi nguồn tin cậy có thể tiếp tục được ứng dụng chấp nhận quá lâu.

Vì vậy cache phải đạt đồng thời ba mục tiêu: xác minh cục bộ nhanh, nhận biết thay đổi khóa và giới hạn thời gian tin một snapshot không còn được xác nhận.

### Snapshot cache nên chứa gì?

Một mô hình dữ liệu do ứng dụng thiết kế có thể gồm:

```text
trustedIssuer
approvedJwksUri
parsedVerificationKeys
fetchedAt
lastSuccessfulRevalidationAt
refreshAt
hardDeadline
etag / lastModified, nếu server cung cấp
generation
refreshInFlight
nextRefreshAllowedAt
```

`refreshAt` là lúc nên tái kiểm tra để nhận thay đổi. `hardDeadline` là giới hạn cuối cùng mà chính sách ứng dụng còn cho phép sử dụng snapshot nếu không tái xác nhận được. Đây là thuật ngữ thiết kế của bài học, không phải tên tham số chuẩn của Keycloak hay của mọi thư viện JWT.

Không lấy thời điểm request gần nhất làm thời điểm “cache còn mới”. Nếu mỗi cache hit đều gia hạn tuổi khóa thì một khóa được dùng thường xuyên có thể tồn tại vô hạn mà chưa hề được tái kiểm tra với nguồn.

### HTTP cache và cache đối tượng khóa

Các header như `Cache-Control`, `Age`, `ETag` và `Last-Modified` cung cấp thông tin cho cache HTTP. `no-cache` yêu cầu tái xác nhận trước khi tái sử dụng; nó khác `no-store`, vốn cấm lưu theo ngữ nghĩa HTTP. Nếu dùng validator được server cung cấp, một phản hồi `304 Not Modified` có thể tái xác nhận representation đang giữ. [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html).

Trong triển khai thực tế, cache HTTP và cache khóa đã parse của thư viện có thể là hai lớp khác nhau. Cần biết thư viện có đọc header hay dùng TTL riêng, proxy có giữ phản hồi hay không và giới hạn bảo mật áp dụng ở đâu. Không giả định Keycloak luôn trả một giá trị `max-age` cố định, hoặc mọi thư viện đều xử lý `304` giống nhau.

Nếu có yêu cầu tái xác nhận hoặc không được lưu, thiết kế phải tuân thủ yêu cầu đó; không dùng một “TTL tối thiểu” để âm thầm kéo dài thời gian tái sử dụng. Nếu endpoint không cung cấp chỉ dẫn cache hữu ích, cấu hình chính sách cục bộ có chủ đích và ghi nhận rõ trong vận hành.

## 7. Ba thời điểm phải xem xét tải lại khóa

### 7.1. Khởi động mà chưa có snapshot

Ứng dụng cần tải discovery và JWKS từ nguồn đã cấu hình, kiểm tra tài liệu, rồi mới sẵn sàng cho đường xử lý bắt buộc xác minh token. Có thể chủ động làm nóng cache trước khi nhận lưu lượng.

Nếu không tải được khóa và không có snapshot được phép dùng, ứng dụng chưa thể chứng minh chữ ký hợp lệ. Không được bỏ qua xác minh để đạt trạng thái sẵn sàng. Có thể thiết kế readiness phản ánh việc chưa sẵn sàng xác thực, đồng thời tách liveness để tránh vòng lặp khởi động lại làm sự cố mạng nặng hơn.

### 7.2. Đến hạn tái kiểm tra

Một lịch làm mới có độ lệch ngẫu nhiên nhỏ giữa các instance giúp tránh toàn bộ cụm tải JWKS đúng cùng giây. Lịch này phải nằm trong giới hạn freshness được phép.

Một cache được làm nóng nhưng không có lịch làm mới vẫn dễ gặp lỗi khi token đầu tiên dùng khóa mới đến. Vì vậy nên xem lại khả năng tự làm mới của thư viện, thay vì chỉ kiểm tra rằng thư viện “có cache”.

### 7.3. Token mang `kid` chưa biết

Một `kid` mới có thể là dấu hiệu xoay khóa bình thường. OIDC mô tả việc bên xác minh lấy lại JWKS khi gặp định danh khóa chưa biết và việc duy trì khóa cũ trong giai đoạn chuyển tiếp. [OpenID Connect Core — Rotation of Asymmetric Signing Keys](https://openid.net/specs/openid-connect-core-1_0.html#RotateSigKeys).

Tuy nhiên bên tấn công cũng có thể tạo token với hàng triệu `kid` khác nhau. Quy tắc “mỗi `kid` lạ thì tải JWKS ngay” biến endpoint công khai thành mục tiêu khuếch đại tải qua API.

Thiết kế ứng dụng nên có:

- **Một lần refresh đang chạy cho mỗi issuer:** các request cùng chờ một tác vụ; thường gọi là single-flight.
- **Giới hạn tần suất theo issuer:** thay đổi `kid` không giúp vượt qua giới hạn.
- **Thời gian chờ ngắn và số lần thử hữu hạn:** request xác thực không chờ vô hạn.
- **Ghi nhớ ngắn hạn kết quả không tìm thấy:** nếu có negative cache thì giới hạn cả thời gian lẫn dung lượng.
- **Làm mới chủ động:** giảm nguy cơ một cuộc tấn công `kid` lạ chiếm cơ hội refresh đúng lúc xoay khóa thật.

Chỉ negative-cache theo từng `kid` chưa đủ chống tấn công vì kẻ gửi có thể luôn tạo giá trị mới. Cũng không đặt nhãn metric theo nguyên văn `kid` tùy ý: số lượng chuỗi khác nhau có thể làm hệ thống giám sát quá tải.

## 8. Luồng lựa chọn khóa và cập nhật cache

Luồng dưới đây là mã giả thể hiện chính sách, không phải API của thư viện cụ thể:

```text
verify_request(token, trusted_route):
    policy = configured_policy_for(trusted_route)
    enforce_token_size_limit(token)
    header = parse_untrusted_header_with_limits(token)

    require header.alg in policy.allowed_algorithms
    require acceptable_kid(header.kid)

    snapshot = cache.snapshot(policy.trust_domain)
    refreshed_this_request = false

    if snapshot is absent or snapshot.requires_revalidation(now):
        result = refresh_single_flight_with_timeout(policy)
        refreshed_this_request = true
        snapshot = select_usable_snapshot(result, policy, now)
        require snapshot is usable

    key = select_unambiguous_key(snapshot, header, policy)

    if key is absent and not refreshed_this_request:
        if issuer_refresh_budget_allows(policy):
            result = refresh_single_flight_with_timeout(policy)
            snapshot = select_usable_snapshot(result, policy, now)
            key = select_unambiguous_key(snapshot, header, policy)

    require key exists
    verify_signature(token, key, policy.allowed_algorithms)
    validate_claims_for_access_token(token, policy)
    authorize_operation(token, trusted_route)
```

`trusted_route` đại diện cho ngữ cảnh đã cấu hình của API hoặc tenant. Nếu kiến trúc đọc `iss` chưa xác minh để chọn một cấu hình, chỉ được dùng nó để tra trong registry issuer đã được quản trị; sau khi xác minh vẫn phải kiểm tra issuer khớp. Không dùng chuỗi `iss` tùy ý để xây URL và gọi mạng.

Một request đã refresh thành công mà vẫn thiếu khóa không cần tải lại ngay lần thứ hai. Nếu tìm thấy khóa nhưng chữ ký sai, từ chối token; không mặc định tải đi tải lại JWKS cho mọi chữ ký sai. Mô hình thay khóa sử dụng `kid` mới giúp tách rõ cập nhật hợp lệ khỏi dữ liệu giả mạo.

### Công bố snapshot mới một cách nguyên tử

Tác vụ refresh nên thực hiện tuần tự:

1. Tải vào vùng dữ liệu tạm, với giới hạn thời gian, kích thước body và số lượng khóa.
2. Kiểm tra HTTP status, JSON và cấu trúc JWKS.
3. Parse các khóa xác minh tương thích, xử lý trường hợp mơ hồ theo chính sách.
4. Tính lại thời điểm tái kiểm tra và giới hạn sử dụng.
5. Thay snapshot hiện hành bằng snapshot mới trong một lần công bố nguyên tử.

Không xóa cache ngay khi bắt đầu gọi mạng rồi mới parse response. Một lỗi JSON hoặc timeout không nên khiến snapshot vốn vẫn được phép dùng bị mất tức thì.

Cũng không gộp mọi khóa từng thấy vào một danh sách không bao giờ giảm. Sau một lần tải thành công, những khóa không còn được nguồn công bố phải được xử lý theo snapshot mới và chính sách đã định; nếu cứ giữ khóa đã loại vĩnh viễn, thao tác thu hồi phía nguồn sẽ mất tác dụng với ứng dụng đó.

Tài liệu không có khóa phù hợp phải được xử lý rõ. Với đường xác minh RSA được cấu hình, một JWKS hợp lệ chỉ có khóa EC không cung cấp khóa cho đường đó. Không tự chuyển thuật toán để “có cái dùng”, và không âm thầm kéo dài cache cũ sau một phản hồi đã xác nhận nguồn không còn khóa phù hợp.

## 9. Chọn chính sách TTL và xử lý khi Keycloak lỗi

Không có một TTL duy nhất phù hợp cho mọi API. Thời gian cache phụ thuộc vào lịch xoay khóa, khả năng refresh khi gặp `kid` mới, số instance, độ sẵn sàng của endpoint và thời gian tối đa hệ thống chấp nhận tin một khóa chưa được tái xác nhận.

Ví dụ sau là **chính sách minh họa của một hệ thống**, không phải cấu hình mặc định Keycloak:

| Tham số thiết kế | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Khoảng làm mới chủ động | Khoảng 5 phút, có jitter | Nhận thay đổi khi chưa có token dùng khóa mới |
| Timeout tải JWKS | 2 giây | Giới hạn thời gian chờ mạng |
| Giãn cách refresh do cache miss | 10 giây cho mỗi issuer | Hạn chế `kid` ngẫu nhiên tạo tải |
| Giới hạn cuối của snapshot | 15 phút từ lần tái xác nhận thành công | Giới hạn chính sách khi không liên lạc được nguồn |
| Negative cache | 10 giây, dung lượng cố định | Tránh lặp lại miss giống nhau |

Các con số chỉ có thể áp dụng nếu tương thích với chỉ dẫn cache của endpoint và thư viện được chọn. Với hệ thống yêu cầu thu hồi khóa nhanh, giới hạn 15 phút có thể quá dài. Với endpoint rất khó tiếp cận, cần cải thiện khả năng phục vụ khóa hoặc thay kiến trúc xác minh, thay vì ngầm cho phép cache tồn tại vô hạn.

### Chính sách dùng snapshot cũ phải tường minh

Có thể cân nhắc hai cách xử lý cho khóa đã biết khi tái kiểm tra thất bại:

| Chính sách | Khi không lấy được JWKS mới | Đánh đổi |
|---|---|---|
| Phải tái xác nhận đúng hạn | Ngừng dùng snapshot khi đến hạn bắt buộc | Phát hiện thay đổi nhanh hơn, phụ thuộc nguồn nhiều hơn |
| Cho phép snapshot cũ có giới hạn | Tiếp tục xác minh với khóa đã biết trong khoảng được duyệt | Duy trì dịch vụ tốt hơn, kéo dài thời gian có thể tin khóa đã bị loại |

Phương án thứ hai chỉ phù hợp khi các yêu cầu giao thức, chỉ dẫn cache và chính sách bảo mật cho phép. Dù chọn cách nào, token vẫn phải có chữ ký hợp lệ, đúng issuer, audience và còn thời hạn. Nếu `kid` chưa từng được lấy thành công thì cache cũ không cung cấp bằng chứng để chấp nhận token đó.

Sau khi hết giới hạn cuối, không tự động gia hạn vì endpoint vẫn lỗi. Nếu trả lỗi phụ thuộc hạ tầng cho client, lựa chọn mã HTTP và chiến lược retry cần được quy định ở API. Không phản hồi chung chung rằng mọi người dùng đều gửi token sai khi nguyên nhân là hệ thống không tải được khóa.

### TTL khóa và hạn token khác nhau

Token sống 5 phút không có nghĩa cache khóa cũng phải sống 5 phút. Một khóa có thể ký rất nhiều token mới trong nhiều ngày. Ngược lại, cache có thể cần tái kiểm tra sau vài phút dù token đang xét còn hiệu lực lâu hơn.

Không bỏ kiểm tra `exp` vì chữ ký đã đúng. Cũng không giả định token hợp lệ đến `exp` trong mọi tình huống khi chính sách nguồn khóa đã thay đổi hoặc có cơ chế thu hồi bổ sung.

## 10. Cache tương tác với xoay khóa như thế nào?

Xét hai khóa ký `K1` và `K2` với hai `kid` khác nhau:

```text
T0: JWKS công bố K1; token hiện tại dùng K1.
T1: JWKS có K1 và K2; K2 được chuẩn bị cho giai đoạn chuyển tiếp.
T2: Keycloak bắt đầu ký token mới bằng K2; K1 còn để xác minh token cũ.
T3: Sau cửa sổ chuyển tiếp phù hợp, K1 được loại khỏi bộ khóa công bố.
```

Việc tách T1 khỏi T2 là cách tổ chức triển khai mong muốn nếu quy trình cấu hình cho phép công bố trước khóa sắp dùng. Nó cho ứng dụng thời gian tải K2 chủ động. Trong thực tế, cần quan sát JWKS và hành vi phát hành token để xác nhận từng mốc, không suy đoán từ tên khóa.

Keycloak hỗ trợ khóa đang dùng để ký và các khóa còn được giữ để xác minh chữ ký trước đó. Provider, mức ưu tiên, trạng thái bật và trạng thái hoạt động ảnh hưởng đến việc chọn khóa. Khi xoay, cần duy trì khóa cũ đủ lâu cho các đối tượng còn phụ thuộc vào nó. [Keycloak Server Administration Guide — Configuring realm keys](https://www.keycloak.org/docs/latest/server_admin/#_realm_keys).

Từ phía API:

- Ở T2, request đầu tiên dùng K2 có thể kích hoạt refresh nếu instance chưa biết khóa này.
- Token dùng K1 vẫn xác minh được trong thời gian K1 còn được tin cậy và token còn hợp lệ.
- Sau T3, mỗi instance nhận biết việc loại K1 khi cập nhật hoặc bị buộc xóa snapshot của mình.
- Một proxy hay CDN giữ JWKS cũ có thể làm việc nhận biết chậm hơn dù ứng dụng vừa gọi mạng.

Với tập API chỉ xử lý access token, một mốc tham khảo cho việc giữ khóa cũ là:

```text
thời điểm ngừng ký bằng K1
  + tuổi thọ tối đa của access token K1 mà các API đó chấp nhận
  + độ lệch đồng hồ được duyệt
  + biên vận hành
```

Đây chỉ là tính toán cho tập token đã xác định. Khi quyết định loại khóa realm, quản trị viên còn phải kiểm kê ID token, refresh/offline token, cookie hoặc tích hợp khác có liên quan. Không lấy access token TTL của một API làm thời gian an toàn để xóa khóa cho toàn bộ nền tảng.

### Xoay định kỳ và sự cố lộ khóa cần chính sách khác nhau

Trong xoay định kỳ, duy trì giai đoạn chồng lấn giúp giảm gián đoạn. Khi khóa riêng bị lộ, kéo dài việc tin khóa cũ lại có thể cho phép bên tấn công tạo token giả.

Ứng dụng xác minh cục bộ không tự biết khóa đã bị lộ chỉ vì quản trị viên xóa khóa ở Keycloak. Thời gian phản ứng còn phụ thuộc cache trên từng API, proxy, sidecar và cơ chế cập nhật. Do đó kế hoạch ứng phó cần có cách ép tái tải hoặc chặn khóa/issuer bị ảnh hưởng, giới hạn thời gian truyền thay đổi và xác minh lại bằng token thử nghiệm có kiểm soát.

Không giả định thao tác logout người dùng hay thay chính sách not-before trong Keycloak được mọi thư viện JWT độc lập biết ngay. Nếu yêu cầu kiểm tra trạng thái token trực tuyến, cần thiết kế cơ chế đó riêng; JWKS tự thân không phải danh sách thu hồi token theo người dùng.

## 11. Nhiều instance và nhiều tenant

### Cache cục bộ theo instance

Ưu điểm là xác minh không phụ thuộc vào một kho cache ngoài ở mỗi request. Đổi lại, mỗi instance cần có lịch refresh, số liệu tuổi cache và hành vi xóa cache nhất quán. Một lần triển khai thêm hàng trăm instance có thể tạo đợt tải đồng thời, nên cần làm nóng có kiểm soát và jitter.

### Cache dùng chung

Một kho chung có thể giảm số lần tải JWKS từ Keycloak, nhưng trở thành thành phần ảnh hưởng đến toàn bộ đường xác thực. Public key không phải bí mật, song **tính toàn vẹn của dữ liệu khóa là trọng yếu**: ai thay được bộ khóa tin cậy có thể làm thay đổi khóa mà API dùng để xác minh.

Nếu dùng cache chung, giới hạn quyền ghi, gắn dữ liệu với issuer và phiên bản chính sách, bảo vệ kênh truyền và xác định cách hoạt động khi kho chung lỗi. Không coi giá trị bất kỳ trong một cache dùng chung với dữ liệu ứng dụng là cấu hình tin cậy mặc định.

### Tenant động

Nếu mỗi tenant có một realm, chỉ thêm issuer vào registry qua quy trình quản trị đã được xác thực. Đặt giới hạn số issuer, kích thước JWKS và số khóa lưu. Một token với issuer chưa đăng ký phải bị từ chối mà không kích hoạt discovery tùy ý.

Nếu nhiều tenant cùng một realm, JWKS có thể dùng chung theo miền tin cậy của realm, nhưng quyết định tenant và quyền truy cập tài nguyên vẫn cần kiểm tra độc lập. Dùng chung khóa ký không tự cấp quyền đọc dữ liệu tenant khác.

## 12. Quan sát và chẩn đoán sự cố

Các chỉ số hữu ích gồm:

| Chỉ số | Điều cần quan sát |
|---|---|
| Tỷ lệ cache hit | Request có tìm được khóa cục bộ không |
| Tuổi từ lần tái xác nhận thành công | Snapshot nào đang tiến gần giới hạn cuối |
| Số lần refresh thành công/thất bại | Nguồn khóa có ổn định không |
| Độ trễ tải JWKS | Timeout đặt có phù hợp với mạng không |
| Số request gặp unknown `kid` | Xoay khóa, sai realm hoặc lưu lượng bất thường |
| Lỗi chữ ký, issuer, audience, thời gian | Tránh gộp mọi lỗi thành một nguyên nhân |
| Refresh bị giới hạn tần suất | Có tấn công miss hoặc cấu hình quá chặt không |

Log nên ghi mã lỗi nội bộ, issuer được cấu hình, phiên bản snapshot và thông tin refresh cần thiết. Không ghi toàn bộ bearer token, client secret hay dữ liệu cá nhân không cần thiết. Với `kid` do client gửi, giới hạn độ dài và chuẩn hóa cách ghi để tránh log injection hoặc tăng kích thước log không kiểm soát.

| Hiện tượng | Giả thuyết cần kiểm tra | Cách kiểm tra đầu tiên |
|---|---|---|
| Lỗi xuất hiện ngay sau xoay khóa | Cache chưa có khóa mới; miss refresh bị chặn | So `kid` token với JWKS thực tế và lịch refresh |
| Chỉ một vài instance lỗi | Snapshot hoặc kết nối mạng khác nhau | So tuổi cache, generation và kết quả gọi endpoint từng instance |
| Đã xóa khóa nhưng token cũ vẫn qua API | API/proxy còn giữ khóa; ứng dụng gộp khóa vô hạn | Xem snapshot đang dùng, header và thời điểm tái xác nhận |
| `kid` tồn tại nhưng chữ ký sai | Sai issuer, token bị đổi hoặc chọn nhầm vật liệu khóa | Kiểm tra miền tin cậy, thuật toán và thư viện xác minh |
| Chữ ký đúng nhưng API từ chối | Audience, thời gian hoặc quyền không đạt | Xem mã lỗi kiểm tra claim và cấu hình phát hành token |
| Tải JWKS tăng đột biến | Cache bị tạo lại mỗi request; không có single-flight; `kid` ngẫu nhiên | So miss rate, số tác vụ đang tải và giới hạn theo issuer |
| Body endpoint là HTML | Reverse proxy hoặc định tuyến sai | Kiểm tra HTTP headers và URL discovery được quảng bá |

Trong sự cố, dùng token thử nghiệm có vòng đời ngắn từ realm thử nghiệm. Việc giải mã header và payload chỉ hỗ trợ điều tra; kết luận token hợp lệ phải dựa vào toàn bộ chuỗi xác minh.

## 13. Thực hành kiểm chứng trước khi áp dụng vào production

Dùng một realm thử nghiệm và một API thử nghiệm được cấu hình audience riêng. Ghi lại chính sách cache của thư viện đang dùng, không suy luận từ tên tham số.

Thực hiện các tình huống sau:

1. **Làm nóng:** gửi nhiều request với token hợp lệ và xác nhận JWKS không bị tải ở mọi request.
2. **Khóa mới:** thêm khóa ký mới theo quy trình realm, lấy token mới và kiểm tra API nhận khóa mới mà không cần khởi động lại toàn bộ cụm.
3. **Chồng lấn:** xác nhận token cũ và mới đều qua xác minh trong giai đoạn khóa tương ứng còn được tin cậy và token còn hạn.
4. **Loại khóa:** trong điều kiện thử nghiệm có chủ đích, loại khóa cũ và đo thời gian từng instance ngừng sử dụng nó.
5. **Endpoint lỗi:** chặn kết nối JWKS có kiểm soát; xác nhận token dùng khóa đã biết chỉ được xử lý trong chính sách cho phép và token dùng khóa chưa biết không được bỏ qua xác minh.
6. **Hết giới hạn snapshot:** duy trì sự cố đủ lâu trong môi trường thử nghiệm và xác nhận hệ thống không tự gia hạn cache vô hạn.
7. **Miss đồng thời:** gửi nhiều token có `kid` không tồn tại, kiểm tra số lần tải bị giới hạn và không làm đầy bộ nhớ.
8. **Sai ngữ cảnh:** dùng token còn hạn nhưng sai audience hoặc sai realm, xác nhận chữ ký hợp lệ ở nơi phát hành không làm API chấp nhận sai ngữ cảnh.

Kết quả cần có bằng chứng bằng số liệu: số lần gọi JWKS, thời gian nhận khóa mới, tuổi cache tối đa, số request lỗi trong giai đoạn chuyển tiếp và nguyên nhân từ chối. Một bài kiểm tra chỉ cho thấy “token hiện tại truy cập được” chưa chứng minh hệ thống xử lý đúng vòng đời khóa.

## 14. Các quyết định cần ghi rõ trong thiết kế

Trước khi chốt tích hợp, đội phát triển và vận hành nên thống nhất:

- Issuer nào được tin cậy và ai có quyền thêm issuer mới.
- Cách kiểm tra discovery, endpoint JWKS và thuật toán được phép.
- Audience, loại token và các claim bắt buộc cho từng API.
- Cách chọn khóa khi thiếu, trùng hoặc không tương thích `kid`.
- Thời điểm làm mới, giới hạn refresh khi miss và thời hạn cuối của snapshot.
- Điều kiện được dùng snapshot cũ và hành vi khi không còn khóa dùng được.
- Cách làm nóng, cập nhật và xóa cache trên mọi instance.
- Cách giảm thời gian tin khóa cũ khi xảy ra sự cố lộ khóa.

Một thiết kế JWKS tốt giúp ứng dụng xác minh cục bộ nhanh, tiếp nhận khóa mới có kiểm soát và biết lúc nào không còn đủ bằng chứng để chấp nhận token. Cache là một phần của ranh giới tin cậy: dữ liệu công khai vẫn phải có nguồn gốc đúng, vòng đời hữu hạn và cơ chế cập nhật quan sát được.
