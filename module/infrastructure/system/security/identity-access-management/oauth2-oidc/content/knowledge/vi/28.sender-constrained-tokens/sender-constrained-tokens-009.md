# Proxy TLS termination và ảnh hưởng tới mTLS

Mutual TLS (mTLS) xác thực client bằng chứng thư ngay trong TLS handshake. Khi client kết nối trực tiếp đến Resource Server, server có thể kiểm tra certificate mà client trình bày trên chính kết nối đó. Nhưng trong kiến trúc thực tế, TLS thường được kết thúc tại load balancer, reverse proxy, API gateway hoặc ingress trước khi request đến service. Khi đó backend chỉ nhìn thấy kết nối TLS mới từ proxy; nó không tự động nhìn thấy certificate mà client bên ngoài đã dùng.

Điểm này ảnh hưởng trực tiếp đến OAuth 2.0 Mutual-TLS Client Authentication và certificate-bound access token theo RFC 8705. Nếu proxy terminate TLS, backend không được nhầm certificate của proxy với certificate của client gốc. Kiến trúc phải xác định thành phần nào xác thực certificate bên ngoài, cách chuyển thông tin certificate qua proxy một cách đáng tin cậy, và nơi nào kiểm tra ràng buộc `cnf.x5t#S256` của access token. Một header do client tự gửi không phải bằng chứng mTLS.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module tập trung phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay Spring Security.

## 1. mTLS xác thực certificate ở đâu?

Trong mTLS, client trình bày certificate trong TLS handshake. Server kiểm tra certificate chain, trust anchor, thời hạn, mục đích sử dụng và chính sách định danh. Nếu xác thực thành công, kết nối TLS được thiết lập với danh tính client đã được chứng minh bằng private key tương ứng.

Với OAuth:

- **mTLS client authentication:** client dùng certificate để xác thực với Authorization Server tại token endpoint hoặc endpoint khác được cấu hình.
- **Certificate-bound access token:** Authorization Server phát hành access token có ràng buộc với certificate của client; Resource Server kiểm tra certificate trên kết nối API khớp với thumbprint trong token, theo RFC 8705.

Hai khả năng này liên quan nhưng không đồng nhất. Client có thể dùng mTLS để xác thực tại token endpoint mà access token vẫn là bearer token thông thường. Chỉ khi Authorization Server phát hành certificate-bound token và Resource Server thực thi kiểm tra binding thì token mới được ràng buộc với certificate ở API.

## 2. Điều gì thay đổi khi có TLS-terminating proxy?

Giả sử client kết nối HTTPS đến `api.example.test`, nhưng DNS/load balancer đưa kết nối đến API gateway. Gateway giải mã TLS, kiểm tra request rồi mở một kết nối TLS khác đến backend.

```mermaid
flowchart LR
    C[OAuth client] -->|TLS session A + client certificate| P[Load balancer / API gateway]
    P -->|TLS session B, proxy là TLS peer| RS[Resource Server]
```

Đây là hai TLS session độc lập:

- Ở session A, gateway là TLS server và có thể xác thực certificate của client bên ngoài.
- Ở session B, backend là TLS server và thường chỉ xác thực certificate của gateway/proxy.
- Backend không thể lấy certificate gốc từ TLS session A bằng cách đọc peer certificate của session B.

Nếu backend chỉ gọi API TLS library để đọc peer certificate, nó sẽ nhận certificate của proxy hoặc service mesh sidecar, không phải certificate của client gốc. Điều đó có thể làm sai client identity, sai audit attribution và sai kiểm tra certificate-bound access token.

## 3. Các mô hình triển khai phổ biến

### 3.1 TLS passthrough

Load balancer hoạt động ở tầng chuyển tiếp TCP/TLS và không giải mã TLS. TLS handshake kết thúc tại Resource Server hoặc ingress thực sự cần xác thực client.

```mermaid
flowchart LR
    C[Client + certificate] -->|TLS passthrough| LB[L4 load balancer]
    LB -->|Giữ nguyên TLS session| RS[Resource Server]
    RS -->|Xác minh peer certificate| A[Authorization decision]
```

Ưu điểm:

- Resource Server nhìn thấy certificate thật của client trên TLS connection.
- Có thể thực hiện mTLS và certificate-bound token validation trực tiếp tại cùng một điểm.
- Không cần chuyển certificate qua HTTP header giữa proxy và backend.

Hạn chế:

- Load balancer không thể đọc HTTP request để áp dụng routing/WAF theo nội dung ở lớp ứng dụng.
- Quản lý certificate, TLS policy và quan sát request có thể phức tạp hơn.
- Nếu TLS được terminate ở một ingress khác phía sau load balancer, điểm terminate thực tế vẫn cần được xác định rõ.

### 3.2 TLS termination tại trusted proxy

Gateway terminate TLS, yêu cầu client certificate, xác minh certificate và chuyển thông tin đã xác thực đến backend qua một kênh nội bộ được bảo vệ.

```mermaid
flowchart LR
    C[Client + certificate] -->|External mTLS| P[Trusted ingress / gateway]
    P -->|Verify chain, identity, policy| V[Verified client identity]
    V -->|Protected internal channel + trusted metadata| RS[Resource Server]
```

Ưu điểm:

- Gateway tập trung quản lý TLS policy, client certificate validation, routing và rate limiting.
- Backend có thể nhận identity context đã được gateway xác minh.
- Có thể dùng HTTP header được chuẩn hóa hoặc metadata nội bộ theo RFC 9440 và kiến trúc đã thống nhất.

Hạn chế:

- Gateway trở thành trust boundary quan trọng; nếu bị xâm nhập hoặc cấu hình sai, client identity có thể bị giả mạo.
- Backend phải bảo đảm chỉ nhận forwarded identity từ proxy đáng tin cậy.
- Certificate-bound token validation cần được thực hiện tại nơi có đủ bằng chứng certificate và binding; không thể mặc định backend tự nhìn thấy certificate gốc.

### 3.3 TLS termination rồi re-encrypt đến backend

Gateway terminate TLS bên ngoài, sau đó thiết lập một TLS connection mới đến backend. Có thể dùng mTLS ở hop nội bộ để xác thực gateway/service.

```mermaid
flowchart LR
    C[External client] -->|mTLS: client certificate| P[Gateway]
    P -->|mTLS: gateway certificate| RS[Backend API]
```

Ở đây có hai danh tính khác nhau:

- Certificate ngoài: xác thực client gọi gateway.
- Certificate nội bộ: xác thực gateway gọi backend.

Backend cần biết identity của client ngoài thông qua metadata được gateway xác minh và chuyển tiếp; mTLS nội bộ chỉ chứng minh kết nối đến từ gateway/service được tin cậy. Không được gán danh tính của gateway thành danh tính người dùng hoặc OAuth client gốc.

## 4. Không nhầm certificate của proxy với certificate của client

Khi TLS terminate ở gateway, có thể tồn tại ít nhất ba certificate:

| Certificate | Vai trò | Backend nhìn thấy trực tiếp? |
|---|---|---|
| Certificate server của gateway | Chứng minh gateway sở hữu hostname API với client | Không phải client identity; browser/client nhìn thấy certificate này. |
| Client certificate bên ngoài | Chứng minh client sở hữu private key khi kết nối gateway | Thường không, trừ khi gateway chuyển tiếp thông tin đã xác minh. |
| Certificate của gateway ở hop nội bộ | Chứng minh gateway với backend qua mTLS | Có, nếu backend xác thực TLS client certificate của gateway. |

Một request có thể đồng thời mang access token của OAuth client A, certificate bên ngoài của client A và kết nối nội bộ được xác thực bằng certificate của gateway G. Backend phải hiểu từng bằng chứng có ý nghĩa gì và không trộn chúng thành một danh tính duy nhất.

## 5. Chuyển tiếp client certificate qua HTTP header

Nếu proxy terminate TLS nhưng backend cần biết certificate gốc, proxy có thể chuyển tiếp certificate hoặc dữ liệu định danh đã xác minh qua kênh nội bộ. RFC 9440 định nghĩa các HTTP field như `Client-Cert` và `Client-Cert-Chain` để chuyển certificate client qua TLS-terminating reverse proxy đến origin server.

Ví dụ minh họa header sau khi proxy đã xác minh certificate:

```http
Client-Cert: :<base64url-DER-client-certificate>:
Client-Cert-Chain: :<base64url-DER-intermediate-chain>:
```

Đây là biểu diễn khái niệm; giá trị thực phải theo cú pháp Structured Fields và encoding quy định trong RFC 9440. Không tự xây dựng parser bằng cách tách chuỗi tùy ý hoặc giả định header luôn chứa PEM text.

Một số proxy/service mesh dùng header riêng, ví dụ `X-Forwarded-Client-Cert` (XFCC) trong Envoy. Đây là cơ chế phụ thuộc sản phẩm/cấu hình, không phải tên header chuẩn hóa chung của OAuth. Cần xác minh format, chế độ forwarding, sanitize và trust model theo tài liệu của proxy.

### Quy tắc bắt buộc khi dùng forwarded certificate

1. Proxy phải xác thực client certificate trong TLS handshake bên ngoài.
2. Proxy phải xóa mọi header certificate-forwarding do client gửi vào trước khi tạo header của chính nó.
3. Proxy chỉ thêm header sau khi certificate được xác minh theo trust policy.
4. Backend chỉ nhận request từ proxy/ingress được xác thực, tốt nhất qua mTLS nội bộ và network policy hạn chế.
5. Backend chỉ tin header certificate từ proxy đó; request đi đường khác phải bị từ chối hoặc xử lý theo policy khác.
6. Backend phải parse certificate, xác minh lại các điều kiện cần thiết và áp dụng mapping danh tính đã thống nhất; không tin một chuỗi subject/SAN do proxy gửi mà không có trust boundary.
7. Proxy và backend phải bảo vệ integrity/confidentiality của hop nội bộ, ngăn client truy cập trực tiếp backend để tự đặt header.
8. Log phải ghi nguồn proxy và kết quả xác minh, nhưng không làm lộ private key hoặc dữ liệu certificate không cần thiết.

### Vì sao phải xóa header từ client?

Nếu client có thể tự gửi:

```http
X-Forwarded-Client-Cert: By=attacker;Subject="CN=trusted-client"
```

và proxy/backend giữ nguyên header đó, kẻ tấn công có thể giả mạo danh tính certificate mà không sở hữu private key tương ứng. Proxy phải strip header từ request bên ngoài và ghi đè bằng metadata do chính proxy tạo sau khi handshake thành công. Không được chỉ append hoặc tin giá trị đầu tiên/cuối cùng theo thứ tự header.

## 6. Trust boundary giữa proxy và backend

Forwarded certificate chỉ đáng tin nếu backend có bằng chứng request đến từ proxy đã xác thực. Chỉ dùng một header như `X-Forwarded-Client-Cert` mà không kiểm soát network path là không đủ.

Các kiểm soát nên có:

- Backend không public trực tiếp ra Internet nếu chỉ chấp nhận forwarded identity.
- Firewall, security group hoặc network policy chỉ cho ingress/gateway được gọi backend.
- Dùng mTLS nội bộ để backend xác thực gateway; kiểm tra SAN/identity của gateway theo policy.
- Gateway xóa các header forwarding do client cung cấp và tự ghi metadata mới.
- Nếu có nhiều proxy hop, quy định rõ hop nào được phép thêm, xóa hoặc xác minh certificate header.
- Không tin header từ CDN, load balancer hoặc proxy không nằm trong trust chain đã phê duyệt.
- Nếu cần chuyển identity qua nhiều domain quản trị, cân nhắc assertion có chữ ký và audience/expiry ngắn thay vì chuỗi header không được bảo vệ.
- Backend kiểm tra nguồn kết nối và identity của proxy trước khi đọc forwarded certificate.

Không nên dùng IP allowlist đơn lẻ làm bằng chứng danh tính lâu dài. Địa chỉ mạng có thể thay đổi, NAT có thể dùng chung và đường đi có thể bị mở rộng. mTLS nội bộ cùng network policy cung cấp trust rõ hơn.

## 7. Ảnh hưởng đến certificate-bound access token theo RFC 8705

Certificate-bound access token chứa confirmation claim gắn token với thumbprint của certificate, thường là `cnf.x5t#S256`. Resource Server cần xác minh access token và certificate tương ứng trong TLS connection theo RFC 8705.

Ví dụ claim minh họa:

```json
{
  "iss": "https://as.example.test",
  "aud": "https://api.example.test",
  "exp": 1796386800,
  "scope": "payments.read",
  "cnf": {
    "x5t#S256": "<base64url-sha256-thumbprint>"
  }
}
```

Khi TLS terminate ở proxy, backend không thể đơn giản lấy peer certificate của hop nội bộ rồi so sánh với `cnf.x5t#S256`, vì peer certificate đó có thể là certificate của gateway. Nếu làm vậy, phép so sánh sẽ thất bại hoặc tệ hơn là hệ thống vô tình kiểm tra binding với sai danh tính.

Có ba cách bố trí chính:

### Cách A: Resource Server trực tiếp terminate mTLS

Client kết nối TLS trực tiếp đến Resource Server (hoặc TLS passthrough đến đúng điểm này). Resource Server nhìn thấy client certificate trên handshake và tự xác minh thumbprint với `cnf.x5t#S256`. Đây là mô hình trực tiếp và dễ diễn giải nhất.

### Cách B: Trusted edge proxy kiểm tra certificate binding

Gateway là điểm terminate TLS, xác minh client certificate và kiểm tra certificate-bound access token ngay tại edge, nơi có cả access token lẫn certificate bên ngoài. Gateway chỉ chuyển request đã xác minh đến backend qua kênh nội bộ được bảo vệ. Backend tin kết quả xác minh của gateway theo trust contract và không tự giả vờ đã nhìn thấy certificate gốc.

### Cách C: Proxy chuyển certificate đã xác minh cho backend

Gateway xác minh mTLS, strip header không tin cậy và chuyển certificate theo RFC 9440 hoặc cơ chế đã thống nhất. Backend chỉ tin metadata này khi request đến từ gateway đã xác thực qua hop nội bộ. Backend parse certificate và kiểm tra thumbprint với `cnf.x5t#S256` theo đúng token profile. Cần kiểm thử kỹ rằng forwarded certificate chính là certificate được dùng ở kết nối ngoài và không thể bị thay thế giữa các hop.

```mermaid
flowchart TD
    C[Client: access token + client certificate] --> P[Gateway terminate TLS]
    P --> V[Xác minh certificate và chain]
    V --> T{Certificate-bound token?}
    T -- Có --> B[So sánh SHA-256 thumbprint với cnf.x5t#S256]
    T -- Không --> A[Áp dụng token profile tương ứng]
    B -->|Đạt| F[Forward qua mTLS nội bộ + verified certificate metadata]
    A --> F
    F --> RS[Backend Resource Server]
```

Nếu backend dựa vào gateway để kiểm tra binding, contract cần quy định rõ gateway đã xác minh issuer/audience/expiry/token type và certificate binding nào; nếu backend cũng xác minh, nó cần nhận đủ bằng chứng đáng tin cậy để lặp lại phép kiểm tra. Không được bỏ qua binding chỉ vì TLS đã terminate ở proxy.

## 8. mTLS ở token endpoint khác mTLS ở API endpoint

Một kiến trúc có thể dùng mTLS ở hai nơi với hai mục tiêu khác nhau:

| Kết nối | Mục tiêu | Certificate được xác minh bởi |
|---|---|---|
| Client → Authorization Server token endpoint | Xác thực OAuth client khi lấy/refresh token | Authorization Server hoặc TLS-terminating proxy được AS tin cậy. |
| Client → Resource Server | Xác minh client khi gọi API và có thể kiểm tra certificate-bound token | Resource Server hoặc trusted edge proxy. |
| Gateway → Backend | Xác thực gateway/service ở hop nội bộ | Backend. |

Không suy ra rằng client đã mTLS tại token endpoint thì mọi request API sau đó tự động có mTLS. Nếu access token là certificate-bound, certificate được dùng ở API phải phù hợp với binding trong token. Nếu token là bearer, mTLS client authentication ở token endpoint không tự biến nó thành certificate-bound token.

## 9. Kiểm tra certificate và identity mapping tại proxy

Proxy là nơi đầu tiên thấy client certificate khi TLS terminate ở edge. Nó phải áp dụng policy tương đương điểm xác thực mTLS:

- Xác minh certificate chain đến trust anchor được cấu hình.
- Kiểm tra `notBefore`/`notAfter` và clock skew phù hợp.
- Kiểm tra Extended Key Usage có mục đích client authentication theo policy.
- Kiểm tra Key Usage, thuật toán, key size và chữ ký theo baseline được chấp nhận.
- Kiểm tra revocation theo cơ chế PKI/CA được sử dụng (CRL, OCSP hoặc policy tương đương).
- Kiểm tra SAN/Subject mapping với client registration hoặc workload identity; không chỉ dựa vào Common Name nếu policy không cho phép.
- Áp dụng policy issuer/CA, tenant, environment và certificate profile.
- Ghi nhận certificate serial, issuer và thumbprint cần thiết để audit; tránh log toàn bộ dữ liệu không cần.

Việc certificate hợp lệ về PKI không đồng nghĩa client được phép gọi mọi API. Sau mTLS vẫn phải xác minh access token, audience, scope/permission và quyền trên tài nguyên.

## 10. Nhiều proxy hop và service mesh

Một request có thể đi qua CDN, external load balancer, ingress gateway, service mesh sidecar và backend. Mỗi hop có thể terminate rồi thiết lập TLS mới. Cần xác định rõ certificate gốc được xác minh ở đâu và metadata đi qua từng hop thế nào.

Ví dụ:

```mermaid
flowchart LR
    C[External client + cert] --> CDN[CDN / Edge]
    CDN --> LB[Load balancer]
    LB --> IG[Ingress gateway]
    IG --> S1[Service mesh sidecar]
    S1 --> API[Application API]
```

Ở mỗi hop:

- Xác định TLS có bị terminate hay passthrough.
- Xác định peer certificate thực tế là ai.
- Xác định header certificate forwarding có bị strip, ghi đè hoặc append.
- Chỉ tin metadata được tạo bởi proxy có identity đã xác minh.
- Không cho một hop không tin cậy ghi đè metadata do hop trước đã xác thực.
- Bảo đảm backend không thể truy cập trực tiếp từ mạng ngoài nếu cần forwarded identity.

Trong service mesh, mTLS giữa workload thường xác thực workload/service ở từng hop. Nó không tự động chứng minh certificate mTLS của người dùng/client bên ngoài. Cần giữ hai identity context riêng: external client identity và internal workload identity.

## 11. Các header forwarding: RFC 9440 và header riêng của proxy

RFC 9440 chuẩn hóa `Client-Cert` và `Client-Cert-Chain` để proxy chuyển certificate của client tới origin. Nếu dùng header riêng của sản phẩm như XFCC, phải xem đó là contract phụ thuộc implementation.

Quy tắc triển khai:

1. Cấu hình proxy xóa các field `Client-Cert`, `Client-Cert-Chain`, XFCC và các header tương tự từ request bên ngoài.
2. Chỉ sau khi xác thực TLS client certificate, proxy mới tạo field forwarding.
3. Chọn một format duy nhất và cấu hình parser tương ứng ở backend.
4. Giới hạn nguồn request tới backend bằng mTLS nội bộ và network policy.
5. Nếu có nhiều proxy, quy định rõ proxy nào là authority cuối cùng; không parse tùy tiện chuỗi nhiều certificate do nhiều hop append.
6. Kiểm tra kích thước header và số certificate để tránh header injection hoặc resource exhaustion.
7. Parse DER/chain theo RFC 9440 hoặc format proxy đã công bố; kiểm tra lỗi encoding và certificate chain.
8. Không dùng header forwarding để bỏ qua kiểm tra certificate validity, trust, EKU hoặc revocation.

Header certificate không phải chữ ký số tự thân. Tính tin cậy đến từ proxy đã xác minh certificate, xóa input giả mạo và truyền metadata qua kênh mà backend tin cậy. Nếu threat model yêu cầu backend xác minh độc lập qua nhiều miền tin cậy, dùng một assertion có chữ ký, audience và thời hạn ngắn hoặc giữ việc kiểm tra tại edge.

## 12. TLS termination và các rủi ro cấu hình

| Lỗi cấu hình | Tác động | Kiểm soát |
|---|---|---|
| Proxy không yêu cầu client certificate nhưng backend tin header | Kẻ tấn công tự gửi header giả | Bắt buộc mTLS tại edge trước khi tạo metadata. |
| Proxy giữ header do client gửi | Client giả mạo subject/certificate | Strip rồi overwrite mọi header forwarding từ bên ngoài. |
| Backend public trực tiếp | Bỏ qua proxy và gửi metadata giả | Private network, firewall, mTLS và allowlist gateway identity. |
| Backend dùng peer certificate của hop nội bộ làm client gốc | Nhầm gateway identity thành external client | Phân biệt external certificate và internal proxy certificate. |
| Proxy append nhiều giá trị certificate | Parser chọn nhầm identity | Chuẩn hóa một authority/header format và reject ambiguity. |
| Chỉ kiểm tra subject string | Certificate giả cùng CN hoặc mapping sai tenant | Xác minh chain, issuer, SAN, EKU, serial/thumbprint và registration. |
| Không kiểm tra revocation/rotation | Certificate đã thu hồi vẫn được chấp nhận | PKI lifecycle policy, CRL/OCSP và cache expiry rõ ràng. |
| TLS nội bộ dùng plaintext | Header certificate/token bị nghe lén hoặc sửa | Re-encrypt và mTLS giữa proxy/backend. |
| Token binding được kiểm tra ở sai hop | Certificate-bound token bị chấp nhận sai hoặc từ chối sai | Kiểm tra tại nơi có external certificate hoặc chuyển bằng chứng tin cậy. |
| Proxy log toàn bộ certificate/header | Rò dữ liệu định danh và metadata certificate | Redaction, allowlist log và retention tối thiểu. |

## 13. Health check, readiness và request không có certificate

Một số endpoint như health check hoặc static resource có thể không cần client certificate. Không nên vì vậy tắt mTLS trên toàn bộ listener hoặc cho phép mọi route không có certificate.

Thiết kế cần xác định:

- Route nào bắt buộc mTLS và route nào công khai.
- Listener/virtual host riêng nếu policy khác nhau.
- Health check nội bộ được xác thực bằng workload identity riêng.
- Request thiếu certificate đến route bắt buộc phải bị từ chối trước khi vào business handler.
- Không cho health-check header hoặc source IP tùy ý trở thành bypass cho API nghiệp vụ.

Nếu gateway cho phép optional client certificate trên cùng listener, backend phải phân biệt rõ request không có certificate và request có certificate đã xác minh; không coi absence là anonymous trusted identity.

## 14. Vận hành và quan sát

Theo dõi các sự kiện cần thiết:

- Kết quả TLS client authentication ở edge: success/failure và mã lý do an toàn.
- Issuer, serial, thumbprint hoặc client identity mapping theo chính sách log.
- Certificate hết hạn, sắp hết hạn, bị thu hồi và rotation.
- Header forwarding bị thiếu, sai format hoặc xuất hiện từ nguồn không tin cậy.
- Backend nhận request từ proxy identity không được phép.
- Certificate-bound token thumbprint mismatch.
- Chênh lệch giữa external client identity và internal gateway identity.
- Thay đổi trust store, CA, proxy config và routing.

Không log private key, access token, refresh token hoặc toàn bộ certificate chain nếu không cần. Khi log thumbprint/serial, kiểm soát quyền truy cập và retention vì các giá trị này có thể liên kết request với một client cụ thể.

## 15. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| TLS passthrough đến Resource Server | Resource Server thấy client certificate gốc và tự xác minh. |
| TLS terminate tại gateway, client cert hợp lệ | Gateway xác minh certificate và tạo trusted metadata cho backend. |
| Client không có certificate trên route bắt buộc mTLS | TLS handshake/request bị từ chối theo policy. |
| Client gửi giả `Client-Cert` hoặc XFCC | Proxy strip header bên ngoài và không dùng giá trị giả. |
| Backend được gọi trực tiếp từ mạng ngoài | Kết nối bị chặn; không thể tự đặt forwarded identity. |
| Backend nhận request qua gateway đã xác thực mTLS | Backend xác minh đúng gateway identity trước khi tin metadata. |
| Backend dùng peer certificate nội bộ để đại diện client ngoài | Test phải phát hiện mismatch; không chấp nhận nhầm gateway certificate. |
| Certificate chain không tin cậy hoặc hết hạn | Proxy/Resource Server từ chối. |
| Certificate thiếu clientAuth EKU hoặc SAN mapping sai | Từ chối theo certificate profile. |
| Certificate bị thu hồi | Từ chối theo revocation policy đã cấu hình. |
| Certificate-bound token có thumbprint khớp external certificate | Chấp nhận nếu token và mọi policy khác hợp lệ. |
| Certificate-bound token có thumbprint khác | Từ chối; không fallback thành bearer. |
| Token có `cnf.x5t#S256` nhưng backend chỉ thấy proxy certificate | Không so sánh nhầm; binding được xác minh tại edge hoặc qua trusted forwarded certificate. |
| Header certificate bị sửa giữa proxy và backend | Hop bảo vệ phát hiện/chặn; backend không tin dữ liệu đã bị sửa. |
| Nhiều proxy hop append header khác nhau | Reject ambiguity hoặc áp dụng đúng authority đã cấu hình. |
| mTLS tại token endpoint nhưng bearer token gọi API | API xử lý theo token profile bearer; không giả định certificate-bound. |
| mTLS ở cả external và internal hop | Phân biệt đúng client identity và gateway/workload identity. |
| Certificate rotation | Certificate mới được chấp nhận theo overlap policy; certificate cũ bị loại đúng thời điểm. |

## 16. Checklist triển khai

- [ ] Xác định chính xác TLS terminate ở load balancer, gateway, ingress, sidecar hay Resource Server.
- [ ] Phân biệt certificate của client ngoài, certificate server của gateway và certificate của gateway ở hop nội bộ.
- [ ] Chọn TLS passthrough hoặc trusted proxy termination theo threat model.
- [ ] Nếu proxy terminate TLS, xác thực client certificate tại proxy trước khi forward identity.
- [ ] Strip mọi client-supplied certificate-forwarding header rồi ghi đè bằng metadata đã xác minh.
- [ ] Backend chỉ tin forwarded certificate từ proxy đã xác thực qua mạng/kênh nội bộ được bảo vệ.
- [ ] Dùng RFC 9440 hoặc format proxy đã tài liệu hóa; parser phải xử lý encoding/chain đúng.
- [ ] Xác minh chain, trust anchor, validity, EKU, SAN, algorithm và revocation.
- [ ] Xác định nơi kiểm tra `cnf.x5t#S256` cho certificate-bound access token.
- [ ] Không dùng peer certificate của hop proxy-backend làm certificate client gốc.
- [ ] Phân biệt mTLS client authentication tại token endpoint với certificate-bound token tại API.
- [ ] Re-encrypt/mTLS giữa proxy và backend nếu trust model yêu cầu.
- [ ] Kiểm soát nhiều proxy hop, header overwrite và backend direct access.
- [ ] Có rotation/revocation, monitoring, log redaction và negative tests.

## 17. Ghi nhớ

mTLS xác thực client certificate trên TLS connection cụ thể. Khi TLS terminate tại proxy, backend chỉ thấy TLS peer của hop proxy-backend; nó không tự động thấy certificate client bên ngoài. Có thể dùng TLS passthrough để Resource Server trực tiếp xác minh certificate, hoặc để trusted proxy xác minh rồi chuyển certificate/identity qua kênh nội bộ được bảo vệ. Nếu dùng forwarded header, proxy phải strip mọi header do client gửi, ghi metadata sau khi xác minh, và backend chỉ tin từ proxy đã xác thực. Với certificate-bound access token theo RFC 8705, phép kiểm tra `cnf.x5t#S256` phải gắn với đúng external client certificate; không so sánh nhầm với certificate của gateway. mTLS tại token endpoint không tự biến bearer token thành certificate-bound token. Luôn phân biệt external client identity và internal workload identity, bảo vệ từng hop, kiểm tra PKI lifecycle và kiểm thử các đường truy cập bypass.

## Tài liệu chuẩn tham khảo

- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
- RFC 9440 — *Client Certificate Authentication in HTTP*.
- RFC 8446 — *The Transport Layer Security (TLS) Protocol Version 1.3*.
- RFC 5280 — *Internet X.509 Public Key Infrastructure Certificate and CRL Profile*.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- Envoy documentation — *X-Forwarded-Client-Cert (XFCC)*, nếu kiến trúc sử dụng Envoy; đây là header theo implementation, cần cấu hình trust/forwarding riêng.
