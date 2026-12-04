# Quản lý khóa, JWKS và xoay credential

Confidential client trong OAuth 2.0 cần chứng minh danh tính khi gọi các endpoint như token endpoint. Tùy phương thức đăng ký, client có thể dùng client secret, khóa bất đối xứng hoặc chứng thư TLS. Các credential này có vòng đời riêng: cần được tạo, lưu, phân phối, xoay vòng và thu hồi có kiểm soát. Nếu khóa riêng hoặc secret bị lộ, kẻ tấn công có thể giả mạo client để xin token hoặc thực hiện các thao tác được cấp cho client đó.

Trong OpenID Connect (OIDC) và OAuth 2.0, JWKS (JSON Web Key Set) là định dạng công bố các khóa công khai. JWKS giúp bên xác minh tìm khóa tương ứng với chữ ký, nhưng không chứa khóa riêng cần được bảo vệ. Cần phân biệt JWKS do client công bố để authorization server xác minh client với JWKS do OpenID Provider (OP) công bố để client xác minh token của OP. Quản lý đúng hai phía này giúp ứng dụng web, mobile và dịch vụ vận hành an toàn, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Credential của client dùng để làm gì?

Credential chứng minh client đang gọi endpoint OAuth/OIDC là client đã đăng ký. Credential có thể được dùng khi đổi authorization code, làm mới token, introspection hoặc revocation, tùy endpoint và phương thức xác thực mà authorization server (AS) hỗ trợ.

Các loại credential thường gặp:

| Loại | Cơ chế | Phù hợp với | Rủi ro chính |
| --- | --- | --- | --- |
| Client secret | Giá trị bí mật dùng chung giữa client và AS. | Confidential client có môi trường máy chủ bảo vệ được secret. | Có thể bị sao chép từ cấu hình, log, image hoặc kho mã nguồn. |
| Khóa bất đối xứng | Client ký assertion bằng private key; AS xác minh bằng public key. | Confidential client cần xác thực mạnh và có khả năng quản lý khóa. | Lộ private key cho phép giả mạo chữ ký client đến khi khóa bị vô hiệu hóa. |
| Chứng thư TLS / mTLS | Client chứng minh quyền sở hữu private key tương ứng chứng thư trong bắt tay TLS. | Dịch vụ và môi trường có hạ tầng chứng thư phù hợp. | Lộ private key hoặc cấp chứng thư sai có thể cho phép giả mạo client. |

Public client như ứng dụng native hoặc SPA không thể giữ một secret tĩnh trong gói phát hành. Không biến `client_secret` nhúng trong ứng dụng mobile, desktop hay JavaScript thành credential đáng tin cậy. Public client thường nhận diện bằng `client_id` và bảo vệ authorization code bằng PKCE; PKCE không biến public client thành confidential client.

## 2. Phân biệt JWKS của client và JWKS của OP

Hai bộ khóa có thể cùng dùng định dạng JWK/JWKS nhưng phục vụ hai hướng xác minh khác nhau:

| Bộ khóa | Ai công bố? | Ai sử dụng? | Dùng để xác minh điều gì? |
| --- | --- | --- | --- |
| Client JWKS | Client hoặc tổ chức quản lý client | AS lấy từ URL JWKS đã đăng ký hoặc cấu hình tin cậy | Chữ ký client assertion, chẳng hạn `private_key_jwt`. |
| OP/AS JWKS | OpenID Provider hoặc authorization server | OIDC client/resource server lấy từ metadata issuer tin cậy | Chữ ký ID Token hoặc JWT do OP phát hành theo hợp đồng tương ứng. |

Ví dụ:

- Client `billing-service` ký một client assertion bằng private key của chính nó. AS dùng public key trong **client JWKS** đã đăng ký để xác minh assertion.
- OP ký ID Token bằng khóa riêng của OP. Client dùng public key trong **OP JWKS** được công bố qua OIDC Discovery để xác minh ID Token.

Không dùng nhầm OP JWKS để xác minh client assertion hoặc client JWKS để xác minh ID Token. Hai bộ khóa có chủ sở hữu, mục đích, quy trình rotation và phạm vi tin cậy khác nhau.

## 3. Cấu trúc JWK và JWKS

JWK mô tả một khóa; JWKS là một JSON object chứa mảng `keys`. Ví dụ public key RSA của client:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "billing-client-2026-02",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
```

Các trường thường gặp:

| Trường | Ý nghĩa |
| --- | --- |
| `kty` | Loại khóa, ví dụ `RSA` hoặc `EC`. |
| `use` | Mục đích sử dụng, thường là `sig` cho chữ ký. |
| `key_ops` | Các thao tác được phép với khóa, nếu được công bố. |
| `alg` | Thuật toán dự kiến dùng với khóa, nếu được khai báo. |
| `kid` | Key ID để bên xác minh chọn khóa phù hợp. |
| `n`, `e` | Thành phần public modulus và exponent của khóa RSA. |
| `crv`, `x`, `y` | Đường cong và tọa độ public của một số khóa EC. |

JWKS công khai chỉ nên chứa thành phần public. Không đưa `d`, `p`, `q`, `dp`, `dq`, `qi`, `k` hoặc thành phần bí mật tương đương vào endpoint công khai. Với private key RSA, `d` và các tham số CRT là dữ liệu bí mật; với khóa EC, `d` là private scalar; với khóa đối xứng, `k` chính là secret.

`kid` là nhãn lựa chọn khóa, không phải bằng chứng rằng khóa đáng tin. Bên xác minh chỉ lấy khóa từ JWKS đã được gắn với issuer/client tin cậy, sau đó kiểm tra thuật toán, loại khóa và mục đích sử dụng.

## 4. Công bố JWKS của client an toàn

Khi dùng `private_key_jwt`, client cần đăng ký public key hoặc một `jwks_uri` với AS theo quy trình onboarding. AS không nên lấy URL khóa tùy ý từ client assertion chưa xác minh. Nguồn khóa phải đến từ metadata đăng ký client hoặc cấu hình được quản trị.

Nếu client công bố JWKS qua HTTPS, cần bảo đảm:

- URL ổn định, thuộc domain do tổ chức kiểm soát và đã được đăng ký với AS.
- Endpoint chỉ trả public key cần thiết, không trả private key hoặc metadata nội bộ.
- TLS được cấu hình đúng và chứng thư được gia hạn trước hạn.
- JWKS có thể được tải trong giai đoạn rotation, gồm đồng thời khóa cũ và mới khi cần.
- Cache header hoặc quy trình cập nhật được thiết kế để AS nhận khóa mới trước khi client bắt đầu ký bằng khóa đó.
- Endpoint có khả năng sẵn sàng phù hợp và giới hạn request để tránh bị lạm dụng.

Không cho phép token hoặc assertion quyết định `jku`, `x5u` hay URL JWKS mới rồi để AS tải không kiểm soát. Cách đó có thể khiến AS xác minh bằng khóa của kẻ tấn công hoặc truy cập địa chỉ nội bộ ngoài ý muốn.

## 5. Dùng private_key_jwt để xác thực client

Với `private_key_jwt`, client tạo một JWT assertion và ký bằng private key đã đăng ký. Client gửi assertion này đến token endpoint hoặc endpoint hỗ trợ client authentication. AS lấy public key tương ứng từ client JWKS hoặc cấu hình đã đăng ký để xác minh chữ ký.

Một client assertion thường có các claim như:

| Claim | Vai trò |
| --- | --- |
| `iss` | Định danh bên phát hành assertion; trong cấu hình phổ biến là `client_id`. |
| `sub` | Subject được xác thực; thường là `client_id`. |
| `aud` | Đối tượng nhận assertion; phải khớp audience mà AS yêu cầu cho endpoint/profile đó. |
| `exp` | Thời điểm assertion hết hạn; nên rất ngắn. |
| `iat` | Thời điểm phát hành assertion. |
| `jti` | ID duy nhất giúp phát hiện assertion bị phát lại nếu AS lưu và kiểm tra replay. |

Ví dụ minh họa phần payload:

```json
{
  "iss": "billing-service",
  "sub": "billing-service",
  "aud": "https://identity.example.com/token",
  "iat": 1796382000,
  "exp": 1796382060,
  "jti": "assertion-unique-random-id"
}
```

Giá trị `aud` thực tế phải theo yêu cầu của AS và cấu hình tích hợp; không tự giả định mọi nhà cung cấp đều dùng cùng một dạng audience. Assertion cần thời hạn ngắn, `jti` khó đoán/duy nhất và chữ ký dùng thuật toán được hai bên cho phép. AS cần từ chối assertion hết hạn, sai issuer/subject/audience, sai chữ ký hoặc bị phát lại.

Quy trình tổng quát:

```mermaid
sequenceDiagram
    participant C as Confidential client
    participant K as KMS/HSM
    participant AS as Authorization server
    C->>K: Yêu cầu ký client assertion
    K-->>C: JWT assertion đã ký
    C->>AS: Token request + client_assertion
    AS->>AS: Tra client registration và JWKS tin cậy
    AS->>AS: Kiểm tra chữ ký, iss/sub, aud, exp, jti
    AS-->>C: Xác thực client thành công hoặc lỗi
```

Private key nên được giữ trong KMS, HSM hoặc kho bí mật có kiểm soát truy cập. Ứng dụng chỉ yêu cầu thao tác ký khi cần, thay vì xuất private key ra file cấu hình hoặc bộ nhớ có thể truy cập rộng.

## 6. Lưu trữ và kiểm soát credential

Credential cần có chủ sở hữu, mục đích, phạm vi sử dụng, ngày tạo, ngày hết hạn và trạng thái. Không dùng một secret hoặc private key chung cho nhiều client, môi trường hay tổ chức nếu có thể tách biệt.

Các nguyên tắc thực hành:

- **Kho lưu trữ chuyên dụng:** dùng secret manager, KMS hoặc HSM; giới hạn quyền đọc/ký theo workload identity và nguyên tắc tối thiểu.
- **Không lưu trong mã nguồn:** không commit secret, private key, certificate private material hoặc file cấu hình chứa bí mật vào Git.
- **Tách môi trường:** development, staging và production dùng credential riêng; credential thử nghiệm không được chấp nhận ở production.
- **Tách quyền:** người triển khai không mặc nhiên có quyền xuất private key; quyền tạo, ký, xoay và thu hồi nên được kiểm soát.
- **Giám sát:** ghi nhận ai tạo, thay đổi hoặc sử dụng credential; log không được chứa secret, private key hay assertion đầy đủ.
- **Sao lưu có kiểm soát:** bảo đảm khả năng phục hồi khóa cần thiết nhưng không tạo thêm bản sao không được bảo vệ.
- **Kiểm kê:** biết credential nào đang được client nào sử dụng và endpoint nào chấp nhận nó.

Client secret cũng là bí mật. Nếu dùng secret, lưu trong secret manager, giới hạn quyền truy cập, không truyền qua URL và tránh đưa vào log. Ưu tiên phương thức xác thực có khả năng rotation và quản lý vòng đời rõ ràng.

## 7. Quy trình xoay private key và JWKS

Xoay khóa (key rotation) thay thế khóa đang sử dụng bằng khóa mới để giảm thời gian phơi nhiễm và đáp ứng yêu cầu vận hành. Với khóa bất đối xứng, quy trình an toàn thường có giai đoạn chồng lấp: public key mới được công bố trước khi client bắt đầu ký bằng private key mới; public key cũ được giữ đủ lâu để xác minh assertion còn hợp lệ hoặc đang nằm trong cache.

### Các bước rotation có kế hoạch

1. **Kiểm kê khóa hiện tại:** xác định client, `kid`, thuật toán, nơi lưu private key, JWKS URL, cache TTL và các endpoint dùng credential.
2. **Tạo khóa mới:** sinh khóa bằng KMS/HSM hoặc công cụ mật mã tin cậy; đặt `kid` mới, duy nhất trong phạm vi JWKS của client.
3. **Công bố public key mới:** cập nhật client JWKS hoặc registration để chứa khóa mới, đồng thời giữ khóa cũ.
4. **Chờ phân phối:** bảo đảm AS có thời gian tải JWKS mới hoặc hoàn tất cập nhật registration. Nếu AS cache JWKS, cần tính đến TTL và cơ chế refresh.
5. **Chuyển sang ký bằng khóa mới:** client dùng private key mới và `kid` tương ứng trong JOSE header.
6. **Theo dõi:** kiểm tra tỷ lệ xác thực thành công, lỗi `invalid_client`, lỗi chữ ký và dấu hiệu AS vẫn chưa nhận khóa mới.
7. **Loại khóa cũ:** chỉ gỡ public key cũ sau khi assertion được ký bằng khóa cũ đã hết hạn và cửa sổ cache/độ trễ đã qua theo chính sách.
8. **Lưu vết:** ghi nhận thời điểm chuyển đổi, người phê duyệt, `kid` cũ/mới và kết quả.

### Trình tự khóa trước và sau rotation

```mermaid
flowchart TD
    A[Chỉ có public key K1 trong JWKS] --> B[Tạo cặp khóa K2]
    B --> C[Công bố K1 và K2]
    C --> D[AS tải JWKS mới]
    D --> E[Client bắt đầu ký bằng K2]
    E --> F[Theo dõi xác thực và chờ assertion/cache cũ hết hạn]
    F --> G[Gỡ K1 khỏi JWKS]
    G --> H[Chỉ còn K2]
```

Không xóa public key cũ ngay khi client chuyển sang ký bằng khóa mới. AS có thể còn cache JWKS cũ, hoặc assertion đã ký bằng khóa cũ vẫn đang trong thời hạn hợp lệ. Cần phối hợp cửa sổ overlap với thời hạn assertion, cache TTL và quy trình cập nhật của AS.

## 8. Xoay client secret và chứng thư mTLS

### Client secret

Client secret thường không có JWKS công khai tương ứng. Rotation phụ thuộc khả năng AS hỗ trợ nhiều secret đồng thời hoặc secret cũ/mới trong giai đoạn chuyển tiếp.

Quy trình gợi ý:

1. Tạo secret mới qua kênh quản trị tin cậy.
2. Cập nhật secret mới vào kho bí mật của client.
3. Nếu AS hỗ trợ hai secret hoạt động, cấu hình secret mới trước và xác minh client có thể xác thực bằng secret mới.
4. Chuyển toàn bộ instance/job sang secret mới, theo dõi lỗi xác thực.
5. Thu hồi secret cũ sau khi xác nhận không còn workload sử dụng.
6. Nếu AS chỉ hỗ trợ một secret, phối hợp thời điểm thay đổi để tránh gián đoạn; chuẩn bị khả năng rollback theo quy trình an toàn.

Không gửi secret mới qua ticket, chat, email không bảo vệ hoặc log. Không để secret cũ tiếp tục được chấp nhận vô thời hạn chỉ để tránh xử lý các instance chưa cập nhật.

### Chứng thư mTLS

Với mutual TLS, client chứng minh quyền sở hữu private key trong TLS handshake bằng chứng thư đã đăng ký hoặc được AS tin cậy. Rotation cần cấp chứng thư mới, cài đặt private key tương ứng trong kho bảo vệ, đăng ký hoặc tin cậy chứng thư mới, chuyển traffic và thu hồi chứng thư cũ sau giai đoạn chuyển tiếp.

Theo dõi `notBefore`, `notAfter`, chuỗi CA, mục đích sử dụng và trạng thái thu hồi. Gia hạn chứng thư trước khi hết hạn đủ lâu để thử nghiệm trên mọi instance. Nếu access token được ràng buộc với chứng thư (certificate-bound token), thay chứng thư có thể ảnh hưởng cách resource server xác minh token; cần kiểm tra hợp đồng binding và triển khai chuyển đổi đồng bộ.

## 9. Xử lý lộ hoặc nghi ngờ compromise credential

Nếu private key, secret hoặc private key của chứng thư bị lộ, rotation theo lịch là chưa đủ. Cần xử lý như sự cố bảo mật:

1. Xác định client, credential, `kid` và endpoint bị ảnh hưởng.
2. Chặn hoặc thu hồi credential bị lộ tại AS, KMS/HSM, secret manager hoặc hệ thống CA theo phương thức tương ứng.
3. Tạo credential mới trên môi trường tin cậy và cập nhật registration/JWKS.
4. Kiểm tra log xác thực client, token issuance, introspection và hành vi bất thường trong khoảng thời gian có thể bị ảnh hưởng.
5. Đánh giá token đã phát hành bằng credential bị lộ. Xoay client key/secret **không tự động đảm bảo** access token hoặc refresh token đã cấp trước đó bị thu hồi; cần dùng revocation, session invalidation hoặc chính sách token riêng khi phù hợp.
6. Thu hồi các token hoặc grant liên quan theo chính sách và khả năng của AS/resource server.
7. Thông báo các nhóm vận hành liên quan, lưu bằng chứng và ghi nhận nguyên nhân gốc.

Nếu chỉ xóa public key khỏi JWKS nhưng AS vẫn cache khóa cũ, assertion ký bằng private key bị lộ có thể còn được chấp nhận trong một khoảng thời gian. Khi khẩn cấp, cần dùng cơ chế thu hồi/disable client credential tại AS và làm mới cache theo quy trình của nhà cung cấp; không chỉ trông chờ JWKS TTL tự hết.

## 10. Cache JWKS, `kid` và khả năng phục hồi

AS có thể cache client JWKS để giảm số lần tải. Cache làm tăng hiệu năng nhưng tạo độ trễ khi công bố hoặc thu hồi khóa.

Client và AS cần thống nhất:

- Cache TTL và cách làm mới khi gặp `kid` mới.
- Hành vi khi JWKS endpoint tạm thời không truy cập được.
- Cách giới hạn refresh để tránh nhiều request đồng thời gây quá tải.
- Cửa sổ overlap giữa khóa cũ và mới.
- Cách xử lý khi một `kid` biến mất hoặc bị đánh dấu compromise.

`kid` nên duy nhất trong JWKS của client và không được tái sử dụng ngay cho một khóa khác. Nếu client ký assertion bằng `kid` mới trước khi AS nhận JWKS mới, AS có thể không tìm thấy khóa và từ chối client. Ngược lại, giữ khóa cũ quá lâu sau sự cố có thể kéo dài thời gian credential bị lạm dụng.

Khi JWKS không tải được, AS nên tuân theo chính sách cache và fail closed đối với khóa chưa biết. Không được chuyển sang tin một khóa không xác định hoặc bỏ qua kiểm tra chữ ký để duy trì tính sẵn sàng.

## 11. Ví dụ: dịch vụ backend xoay khóa xác thực client

Một dịch vụ thanh toán `billing-service` dùng `private_key_jwt` để xác thực với token endpoint của OP.

1. Khóa `K1` đang nằm trong HSM; public key `billing-2026-01` được công bố trong client JWKS đã đăng ký.
2. Nhóm vận hành tạo `K2` trong HSM với `kid=billing-2026-02`.
3. Client JWKS được cập nhật để công bố đồng thời public key K1 và K2.
4. Sau khi AS đã nhận JWKS mới, dịch vụ chuyển assertion sang ký bằng K2 và đặt `kid` tương ứng trong JOSE header.
5. Hệ thống giám sát xác thực client trong các instance. Nếu một instance vẫn dùng K1, nó được cập nhật trước khi cửa sổ overlap kết thúc.
6. Khi assertion cũ hết hạn và cache của AS đã được cập nhật, public key K1 được gỡ khỏi JWKS; private key K1 được hủy hoặc lưu theo chính sách lưu trữ mật mã.
7. Nhật ký rotation ghi lại người phê duyệt, thời điểm và kết quả mà không lưu private key hay assertion bí mật.

Nếu K1 bị lộ trước khi rotation hoàn tất, nhóm vận hành phải disable credential K1 tại AS và đánh giá token đã phát hành. Không chờ hết chu kỳ rotation bình thường nếu có dấu hiệu compromise.

## 12. Checklist quản lý khóa và credential

- [ ] Xác định rõ credential nào dùng để xác thực client và credential nào dùng để xác minh token của OP.
- [ ] Không nhầm client JWKS với OP/AS JWKS.
- [ ] JWKS công khai chỉ chứa public key; không chứa private parameter hoặc secret.
- [ ] `jwks_uri` của client được đăng ký và kiểm soát; không lấy URL từ assertion chưa xác minh.
- [ ] Private key nằm trong KMS/HSM hoặc kho bảo vệ tương đương; secret được lưu trong secret manager.
- [ ] Mỗi client và môi trường có credential riêng; có chủ sở hữu và ngày hết hạn.
- [ ] Client assertion có `iss`, `sub`, `aud`, `exp`, `iat`, `jti` đúng hợp đồng và chữ ký được kiểm tra.
- [ ] Thuật toán ký được allowlist; `kid` duy nhất và gắn với đúng khóa.
- [ ] Rotation công bố public key mới trước khi dùng private key mới và giữ overlap đủ thời gian.
- [ ] Cache JWKS, TTL, refresh khi `kid` lạ và cửa sổ overlap được tính đến.
- [ ] Client secret và chứng thư mTLS có quy trình gia hạn/rotation riêng.
- [ ] Có quy trình khẩn cấp disable credential bị lộ, đánh giá token đã phát hành và lưu audit trail.
- [ ] Không ghi secret, private key, client assertion hoặc token vào log và ticket.

Quản lý khóa, JWKS và xoay credential là một vòng đời liên tục, không phải thao tác chỉ làm khi có sự cố. Khi client và OP tách biệt rõ bộ khóa, private material được bảo vệ, public key được công bố trước khi sử dụng và rotation có giai đoạn overlap được kiểm soát, client authentication có thể duy trì độ tin cậy mà không gây gián đoạn không cần thiết.
