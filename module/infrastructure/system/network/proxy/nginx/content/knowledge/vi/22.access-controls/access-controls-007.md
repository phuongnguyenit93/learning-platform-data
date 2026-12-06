# Xác thực JWT: ranh giới hỗ trợ của phiên bản và mô-đun

Trong module **NETWORK_PROXY_NGINX**, Nginx thường đứng trước API và ứng dụng để tiếp nhận HTTPS, định tuyến request và áp dụng chính sách truy cập. Khi client gửi JSON Web Token (JWT), lớp proxy cần xác định token có hợp lệ hay không trước khi chuyển request tới backend.

Khả năng xác thực JWT phụ thuộc edition, phiên bản và module có trong binary Nginx đang chạy. **NGINX Plus** cung cấp mô-đun JWT tích hợp với các directive như **auth_jwt** và **auth_jwt_key_file**. **NGINX Open Source không có directive auth_jwt tích hợp mặc định**. Với bản OSS, một cách triển khai phổ biến là dùng mô-đun **auth_request** để gửi subrequest tới dịch vụ xác thực bên ngoài; dịch vụ đó chịu trách nhiệm kiểm tra chữ ký, claims, issuer, audience, thời hạn và quyền.

Cần phân biệt ba việc:

1. **Authentication:** token có được phát hành bởi issuer tin cậy, còn hiệu lực và đại diện cho principal nào?
2. **Authorization:** principal đó có quyền gọi endpoint hoặc thực hiện hành động cụ thể không?
3. **Proxying:** sau khi được cho phép, Nginx chuyển request tới backend nào và gửi identity headers nào?

JWT là định dạng token, không phải cơ chế mã hóa hay chính sách phân quyền tự động. Một token có chữ ký hợp lệ vẫn có thể hết hạn, sai audience, sai issuer hoặc không có scope cần thiết. Việc giải mã phần payload Base64URL cũng không chứng minh chữ ký hợp lệ.

Bài học tập trung vào **ranh giới hỗ trợ JWT của NGINX Plus và NGINX Open Source, lựa chọn module, cách ủy quyền xác thực qua auth_request và các kiểm soát cần có khi đưa JWT vào reverse proxy**. Nội dung gắn với virtual host, location, upstream, TLS/HTTPS, kiểm soát truy cập, logging và chẩn đoán backend.

Sau bài này, bạn có thể:

- Phân biệt NGINX Plus JWT module với khả năng mặc định của NGINX Open Source.
- Kiểm tra module và directive thực sự có trong binary đang chạy.
- Giải thích cấu trúc JWT/JWS, chữ ký, claims và giới hạn của việc decode token.
- Xác định các claim quan trọng như **iss**, **aud**, **exp**, **nbf**, **iat**, **sub**, **jti** và **scope**.
- Hiểu vai trò của thuật toán ký, key ID, JWKS và key rotation.
- Cấu hình JWT authentication bằng **auth_jwt** khi NGINX Plus hỗ trợ.
- Dùng **auth_request** để chuyển việc xác minh JWT tới auth service trong NGINX OSS.
- Phân biệt HTTP 401 và 403, đồng thời áp dụng nguyên tắc fail-closed.
- Chuyển identity đã xác minh tới backend mà không làm lộ bearer token.
- Bảo vệ token trong TLS, cookie, cache, access log và monitoring.
- Dựng lab HS256 với Nginx, auth service và backend giả lập để kiểm thử token hợp lệ, hết hạn và thiếu scope.

## 1. JWT là gì và không phải là gì?

JWT (JSON Web Token) là định dạng biểu diễn claims giữa các bên. JWT thường được dùng để truyền thông tin xác thực/ủy quyền sau khi người dùng đăng nhập hoặc một service cấp token.

JWT compact dạng JWS thường có ba phần, ngăn cách bằng dấu chấm:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Ví dụ minh họa:

```text
eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCIsImtpZCI6ImtleS0yMDI2LTAxIn0
.
eyJpc3MiOiJodHRwczovL2lkLmV4YW1wbGUudGVzdCIsImF1ZCI6Im9yZGVyLWFwaSIsInN1YiI6InVzZXItNDIiLCJleHAiOjE3OTY1NjAwMDB9
.
<signature>
```

Các chuỗi trên chỉ minh họa hình thức, không dùng làm token thật.

### 1.1. Header

Header thường mô tả thuật toán ký và key ID:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "key-2026-01"
}
```

- **alg:** thuật toán ký, ví dụ RS256 hoặc ES256.
- **typ:** loại token, thường là JWT.
- **kid:** định danh key để verifier chọn khóa phù hợp trong tập khóa tin cậy.

Không tin thuật toán chỉ vì token tự khai báo. Verifier phải có allowlist thuật toán được chấp nhận và key tương ứng đã được cấu hình tin cậy.

### 1.2. Payload và claims

Payload chứa claims:

```json
{
  "iss": "https://id.example.test",
  "aud": "orders-api",
  "sub": "user-42",
  "iat": 1796559000,
  "nbf": 1796559000,
  "exp": 1796560000,
  "jti": "token-unique-id",
  "scope": "orders:read orders:create"
}
```

Một số claim tiêu chuẩn:

| Claim | Ý nghĩa | Cần kiểm tra |
|---|---|---|
| **iss** | Issuer phát hành token | Có đúng issuer tin cậy không? |
| **aud** | Audience mà token hướng tới | Có chứa API/service hiện tại không? |
| **sub** | Subject/principal | Định danh có hợp lệ và nhất quán không? |
| **exp** | Thời điểm hết hạn | Token còn hiệu lực không? |
| **nbf** | Chưa có hiệu lực trước thời điểm này | Thời gian hiện tại đã qua nbf chưa? |
| **iat** | Thời điểm phát hành | Có nằm trong khoảng hợp lý không? |
| **jti** | ID duy nhất của token | Có cần chống replay hoặc thu hồi không? |
| **scope** | Quyền được cấp | Có đủ quyền cho route/action không? |

Không phải mọi issuer đều dùng cùng tên claim cho role/scope. Hãy thống nhất contract giữa issuer, auth service và API.

### 1.3. Signature không phải encryption

JWS phổ biến chỉ ký nội dung. Header và payload được Base64URL encode, nên bất kỳ ai có token đều có thể decode và đọc claims. Chữ ký giúp verifier phát hiện token bị sửa và xác minh token được ký bằng key tương ứng.

JWT có thể được mã hóa theo JWE, nhưng không được mặc định rằng mọi JWT đều bí mật. Không đưa password, private key, dữ liệu thanh toán hoặc secret không cần thiết vào payload.

### 1.4. Decode không đồng nghĩa verify

Một công cụ decode JWT có thể hiển thị payload ngay cả khi:

- Chữ ký không hợp lệ.
- Token đã hết hạn.
- Issuer không được tin cậy.
- Audience không đúng API.
- Thuật toán bị từ chối.
- Token thiếu scope.
- Token bị thu hồi theo chính sách hệ thống.

Không dùng claims chưa được xác minh để định tuyến, ghi nhận user identity hoặc cho phép truy cập.

## 2. Ranh giới hỗ trợ JWT của NGINX Plus và Open Source

Trước khi viết cấu hình, xác định edition, binary và module thực tế. Tên sản phẩm Nginx không đủ để kết luận directive JWT có sẵn.

### 2.1. NGINX Plus

NGINX Plus cung cấp mô-đun JWT tích hợp, thường dùng các directive:

- **auth_jwt:** bật xác thực JWT trong context được hỗ trợ.
- **auth_jwt_key_file:** chỉ định file khóa/JWK dùng để xác minh.
- Các directive liên quan claim/key có thể có tùy release và tài liệu module.

Ví dụ tối giản:

```nginx
location /api/ {
    auth_jwt "Orders API";
    auth_jwt_key_file /etc/nginx/jwt/jwks.json;

    proxy_pass http://orders_backend;
}
```

Ví dụ giả định NGINX Plus release đang chạy hỗ trợ các directive trên và file key có định dạng module yêu cầu. Cấu hình production cần xác minh issuer, audience, thời gian, claim bắt buộc và quyền endpoint theo tài liệu đúng release.

### 2.2. NGINX Open Source

Bản NGINX Open Source không có directive **auth_jwt** tích hợp mặc định. Nếu thêm directive này vào binary OSS không có module tương ứng, **nginx -t** sẽ báo unknown directive.

Điều đó không có nghĩa NGINX OSS không thể đứng trước API dùng JWT. Nó có thể dùng **auth_request** để chuyển subrequest tới dịch vụ xác thực riêng:

```nginx
location /api/ {
    auth_request /_jwt_check;
    proxy_pass http://api_backend;
}

location = /_jwt_check {
    internal;
    proxy_pass http://jwt_auth/verify;
}
```

Trong mô hình này, Nginx đưa ra quyết định dựa trên HTTP status từ auth service. Auth service chịu trách nhiệm xác minh JWT thực sự.

### 2.3. So sánh hai hướng

| Tiêu chí | NGINX Plus JWT module | NGINX OSS + auth_request |
|---|---|---|
| Xác minh JWT | Module tích hợp | Dịch vụ xác thực bên ngoài |
| Directive chính | **auth_jwt** | **auth_request** |
| Khóa/JWKS | Cấu hình theo module Plus | Auth service quản lý JWKS/key |
| Logic issuer/audience/scope | Theo tính năng module và cấu hình release | Do auth service thực hiện |
| Phụ thuộc module | JWT module của Plus | Auth request module và auth service |
| Vận hành | Ít thành phần xác thực riêng hơn | Thêm service, network hop và health monitoring |
| Tùy biến nghiệp vụ | Theo khả năng module | Linh hoạt trong auth service |

### 2.4. Third-party modules

Có các module bên thứ ba hoặc giải pháp scripting để xử lý JWT/OIDC. Chúng không tự động có mặt trong mọi binary Nginx và có thể tạo phụ thuộc vào phiên bản, ABI, thư viện crypto và chu kỳ bảo trì riêng.

Trước khi dùng, kiểm tra:

- Nguồn phát hành và lịch sử bảo trì.
- Khả năng tương thích với Nginx binary/package.
- Cách cập nhật bảo mật.
- Hỗ trợ JWKS/key rotation.
- Kiểm tra issuer, audience, expiry và algorithm.
- Cách xử lý lỗi, timeout và fail-closed.
- Khả năng kiểm thử bằng security test suite.

Không cài một module không rõ nguồn chỉ để có thêm directive JWT.

## 3. Kiểm tra phiên bản và module đang chạy

### 3.1. Xác định binary

```bash
nginx -v
nginx -V 2>&1
```

**nginx -v** hiển thị phiên bản. **nginx -V** hiển thị configure arguments và thông tin build hữu ích để xác định module được build tĩnh.

### 3.2. Xem cấu hình hiệu lực

```bash
nginx -T
```

Tìm các dòng **load_module**, cấu hình auth và include files. **nginx -T** giúp phát hiện service đang nạp cấu hình từ file khác với file bạn đang chỉnh.

Output có thể chứa hostname nội bộ, đường dẫn, credentials hoặc secret. Chỉ chia sẻ trong phạm vi tin cậy và che dữ liệu nhạy cảm.

### 3.3. Kiểm tra auth_request module

Một số binary OSS cần được build với:

```text
--with-http_auth_request_module
```

Một số package có thể cung cấp module dynamic riêng. Nếu dynamic, kiểm tra package và **load_module** trong cấu hình.

### 3.4. Kiểm tra JWT directive

Với NGINX Plus, kiểm tra tài liệu release và cấu hình key/module. Với OSS, đừng dùng **auth_jwt** trừ khi một module tương ứng thực sự được cài và tài liệu module xác nhận syntax.

Cách xác nhận cuối cùng:

```bash
nginx -t
```

Nếu báo **unknown directive**, dừng triển khai và xác định module/binary. Không reload cấu hình lỗi.

### 3.5. Service có thể dùng binary khác

Trên máy có nhiều package hoặc nhiều instance, lệnh nginx trong PATH có thể không phải binary mà service manager đang chạy. Kiểm tra process/service unit, đường dẫn executable và tham số **-c**/**-p** trước khi kết luận module thiếu hoặc đã có.

## 4. Authentication và authorization

Xác minh chữ ký JWT mới chỉ là một phần của kiểm soát truy cập.

### 4.1. Authentication: ai đang gọi?

Authentication xác định token có hợp lệ và đại diện cho principal nào. Các câu hỏi:

- Token có được ký bằng key tin cậy không?
- Issuer có đúng không?
- Audience có đúng API không?
- Token đã hết hạn hoặc chưa tới thời điểm hiệu lực chưa?
- Subject có hợp lệ không?
- Token có bị thu hồi theo cơ chế của hệ thống không?

### 4.2. Authorization: được phép làm gì?

Authorization xác định principal có đủ quyền cho resource/action cụ thể không.

Ví dụ token:

```json
{
  "sub": "user-42",
  "scope": "orders:read"
}
```

Có thể cho phép GET danh sách đơn hàng nhưng không cho phép POST tạo đơn nếu endpoint yêu cầu **orders:create**.

Một token hợp lệ nhưng thiếu scope vẫn phải bị từ chối ở tầng authorization.

### 4.3. 401 và 403

| Status | Ý nghĩa | Trường hợp |
|---|---|---|
| 401 Unauthorized | Chưa xác thực hợp lệ | Thiếu token, token sai chữ ký, hết hạn, issuer/audience không đúng |
| 403 Forbidden | Đã xác thực nhưng không có quyền | Token hợp lệ nhưng thiếu scope/role hoặc policy từ chối |

Không dùng 401/403 tùy tiện. Client cần phân biệt khi nào phải đăng nhập/lấy token mới và khi nào principal hiện tại không được phép thực hiện hành động.

### 4.4. Route cần scope khác nhau

| Route | Quyền yêu cầu |
|---|---|
| **GET /api/orders** | **orders:read** |
| **POST /api/orders** | **orders:create** |
| **DELETE /api/orders/42** | **orders:delete** |
| **GET /api/admin/users** | **admin:users:read** |

Nginx Plus JWT module có thể kiểm tra claim theo khả năng của release; với OSS auth_request, auth service có thể nhận URI/method và quyết định scope. Đừng chỉ kiểm tra token hợp lệ ở mọi location rồi coi đó là phân quyền đầy đủ.

## 5. Các claim cần xác minh

### 5.1. Issuer (iss)

Issuer xác định bên phát hành token. So sánh với danh sách issuer được tin cậy, dùng giá trị chính xác và tránh chấp nhận issuer tùy ý từ payload.

Một token có chữ ký hợp lệ từ issuer khác vẫn có thể không được phép truy cập API hiện tại.

### 5.2. Audience (aud)

Audience cho biết token được phát hành cho service/API nào. API orders phải kiểm tra audience đúng, ví dụ **orders-api**.

Nếu chỉ xác minh chữ ký mà không kiểm tra audience, token được phát cho service khác có thể bị dùng nhầm tại API hiện tại.

Audience có thể là string hoặc array theo JWT claims. Auth service phải xử lý đúng kiểu dữ liệu theo contract.

### 5.3. Expiration (exp)

**exp** là thời điểm hết hạn dạng NumericDate. Token không còn hiệu lực khi thời gian hiện tại đạt/vượt thời điểm hết hạn theo semantics JWT.

Không chấp nhận token thiếu exp nếu hệ thống yêu cầu thời hạn. Dùng TTL ngắn phù hợp với rủi ro và trải nghiệm refresh.

### 5.4. Not Before (nbf)

**nbf** xác định token chưa có hiệu lực trước thời điểm nào. Nếu request đến quá sớm, verifier phải từ chối cho đến khi token hợp lệ.

### 5.5. Issued At (iat)

**iat** ghi thời điểm phát hành. Có thể dùng để phát hiện token có thời gian bất thường hoặc áp dụng chính sách tuổi token. iat không tự thay thế exp.

### 5.6. Subject (sub)

**sub** là principal. Cần bảo đảm giá trị ổn định và không nhập nhằng giữa issuer/tenant. Trong hệ thống đa tenant, subject đơn lẻ có thể chưa đủ để định danh; cần tenant claim đã được xác minh.

### 5.7. JWT ID (jti)

**jti** là ID token. Nó có thể hỗ trợ denylist/revocation hoặc chống replay khi kết hợp với stateful storage. Chỉ có jti không tự tạo cơ chế thu hồi.

### 5.8. Scope và role

Scope thường biểu diễn quyền dạng chuỗi, role biểu diễn nhóm quyền. Cần xác định quy tắc kết hợp:

- Scope có phải là danh sách phân tách bằng dấu cách không?
- Role có phân cấp hay không?
- Một route cần một scope hay nhiều scope?
- Quyền được cấp theo tenant hay toàn hệ thống?
- Backend có cần kiểm tra quyền object-level thêm không?

Không biến một role tổng quát như **user** thành quyền truy cập mọi resource.

## 6. Thuật toán ký và quản lý khóa

### 6.1. Allowlist thuật toán

Verifier phải chấp nhận một tập thuật toán được cấu hình rõ. Không tin cậy **alg** chỉ vì token khai báo nó.

Từ chối **alg: none** trong API thông thường. Không để xảy ra algorithm confusion, ví dụ dùng cùng một key theo cách không tương thích giữa thuật toán HMAC và RSA/ECDSA.

### 6.2. HMAC và asymmetric signatures

| Nhóm | Ví dụ | Đặc điểm |
|---|---|---|
| HMAC | HS256 | Cùng một secret dùng ký và xác minh |
| RSA | RS256 | Private key ký, public key xác minh |
| ECDSA | ES256 | Private key ký, public key xác minh |
| EdDSA | EdDSA | Hỗ trợ phụ thuộc verifier/module/library |

HMAC đơn giản nhưng mọi verifier có secret đều có khả năng tạo token mới. Với nhiều service xác minh, asymmetric signature thường giúp chỉ issuer giữ private key còn proxy/auth service chỉ giữ public key.

Thuật toán thực tế phải được hỗ trợ bởi issuer và verifier. Không đổi thuật toán ở một phía mà chưa phối hợp key và token contract.

### 6.3. JWKS và kid

JWKS là JSON Web Key Set chứa tập khóa công khai. **kid** trong JWT header giúp verifier chọn key phù hợp.

Không tải key từ URL do token tự cung cấp. JWKS URL phải được cấu hình tin cậy, dùng HTTPS và có kiểm soát truy cập/network.

### 6.4. Key rotation

Một quy trình rotation an toàn thường gồm:

1. Tạo key mới và publish public key mới vào JWKS.
2. Đảm bảo verifier đã nhận key mới.
3. Issuer bắt đầu ký token mới bằng key mới, với kid mới.
4. Giữ public key cũ đủ lâu để xác minh token cũ còn hiệu lực.
5. Chờ hết TTL/token lifetime và khoảng clock skew.
6. Loại key cũ sau khi chắc chắn không còn token hợp lệ cần nó.

Nếu xóa key cũ quá sớm, token đang còn hiệu lực có thể bị từ chối hàng loạt. Nếu giữ key cũ vô thời hạn, rủi ro khi key bị lộ tăng lên.

### 6.5. Secret storage

Không đặt private key, HMAC secret hoặc file chứa khóa trong web root, repository public, container image dùng chung hoặc access log. Dùng secret manager, file permission tối thiểu, rotation và audit access.

## 7. NGINX Plus: cấu hình JWT tích hợp

Khi NGINX Plus release đang chạy có JWT module, có thể bật JWT validation ngay trong location.

### 7.1. Ví dụ tối giản

```nginx
upstream orders_backend {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate /etc/nginx/tls/api/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api/privkey.pem;

    location /api/orders/ {
        auth_jwt "Orders API";
        auth_jwt_key_file /etc/nginx/jwt/orders-jwks.json;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_pass http://orders_backend;
    }
}
```

Đây là khung minh họa cho NGINX Plus. Định dạng key file, cách đọc token và các directive claim/key bổ sung phải theo tài liệu của release đang dùng.

### 7.2. Không chỉ kiểm tra signature

Sau khi xác minh chữ ký, cần đảm bảo policy còn kiểm tra:

- Issuer đúng.
- Audience đúng API.
- Expiration và not-before.
- Claim bắt buộc.
- Scope/role phù hợp location/method.
- Tenant/object-level authorization nếu nghiệp vụ yêu cầu.

Khả năng directive và cách biểu diễn claim phụ thuộc release/module. Nếu module không cung cấp đúng policy cần thiết, kết hợp với auth service hoặc backend authorization thay vì giả định signature validation đã đủ.

### 7.3. Phân quyền theo location

Có thể tách route public và private:

```nginx
location /health {
    access_log off;
    return 200 "ok\n";
}

location /api/private/ {
    auth_jwt "Private API";
    auth_jwt_key_file /etc/nginx/jwt/private-jwks.json;
    proxy_pass http://private_backend;
}
```

Không đặt auth_jwt ở server context nếu có route public cần loại trừ mà chưa hiểu rõ inheritance và phạm vi. Kiểm tra cấu hình hiệu lực để chắc chắn endpoint nhạy cảm không vô tình nằm ngoài location được bảo vệ.

### 7.4. Claim extraction và policy

Một số release có directive để đưa claim vào biến và đặt điều kiện bổ sung. Dùng tài liệu đúng release để kiểm tra syntax, cách xử lý claim dạng array và cách so sánh giá trị. Tránh tự parse payload bằng regex hoặc chỉ Base64URL decode rồi tin kết quả.

### 7.5. Error handling

Thiết kế response cho token invalid/expired và thiếu quyền nhất quán. Nếu cần tùy biến response, không làm mất semantics 401/403 hoặc header challenge cần thiết cho client.

## 8. NGINX Open Source: ủy quyền xác minh qua auth_request

**auth_request** là cơ chế subrequest của Nginx. Nginx gửi request nội bộ tới auth service trước khi xử lý request chính.

Auth service trả:

- 2xx: cho phép request tiếp tục.
- 401: chưa xác thực hợp lệ.
- 403: đã xác thực nhưng không đủ quyền.
- Status khác: auth subrequest gặp lỗi; Nginx coi đây là lỗi xử lý authorization.

### 8.1. Luồng xử lý

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Auth service
    participant B as API backend
    C->>N: Request + Authorization Bearer JWT
    N->>A: Internal auth subrequest
    A->>A: Verify signature and claims
    alt Token invalid or expired
        A-->>N: 401
        N-->>C: 401 Unauthorized
    else Token valid but scope insufficient
        A-->>N: 403
        N-->>C: 403 Forbidden
    else Token valid and authorized
        A-->>N: 204 + verified identity headers
        N->>B: Proxy request + trusted identity
        B-->>N: API response
        N-->>C: API response
    end
```

Nginx không tự giải mã/verify JWT trong mô hình này. Auth service là ranh giới tin cậy thực hiện xác minh.

### 8.2. Cấu hình auth subrequest

```nginx
upstream jwt_auth {
    server 127.0.0.1:9001;
}

upstream api_backend {
    server 127.0.0.1:9002;
}

server {
    listen 443 ssl;
    server_name api.example.test;

    location = /_jwt_check {
        internal;

        proxy_pass http://jwt_auth/verify;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";

        proxy_set_header Authorization $http_authorization;
        proxy_set_header X-Original-URI $request_uri;
        proxy_set_header X-Original-Method $request_method;
    }

    location /api/private/ {
        auth_request /_jwt_check;
        proxy_pass http://api_backend;
    }
}
```

**internal** ngăn client gọi trực tiếp auth subrequest location. Body request chính không cần gửi tới auth service, vì vậy tắt body forwarding và xóa Content-Length.

### 8.3. Chuyển identity đã xác minh

Auth service có thể trả header nội bộ:

```http
HTTP/1.1 204 No Content
X-Auth-User: user-42
X-Auth-Scope: orders:read
```

Nginx lấy các header đó từ subrequest bằng **auth_request_set**:

```nginx
location /api/private/ {
    auth_request /_jwt_check;

    auth_request_set $auth_user $upstream_http_x_auth_user;
    auth_request_set $auth_scope $upstream_http_x_auth_scope;

    proxy_set_header X-Authenticated-User $auth_user;
    proxy_set_header X-Authenticated-Scope $auth_scope;
    proxy_set_header Authorization "";

    proxy_pass http://api_backend;
}
```

Nginx ghi đè identity headers từ client bằng giá trị do auth service trả. Header Authorization được xóa trước khi proxy tới backend nếu backend không cần token gốc.

### 8.4. Backend phải chỉ tin proxy

Backend chỉ nên tin **X-Authenticated-User** và **X-Authenticated-Scope** khi request đến từ Nginx/gateway tin cậy. Chặn đường truy cập trực tiếp từ client tới backend hoặc dùng network policy/firewall phù hợp.

Nếu client có thể gọi backend trực tiếp và tự đặt header identity, cơ chế auth_request ở Nginx không còn bảo vệ được backend.

### 8.5. Fail closed

Nếu auth service timeout, DNS lỗi hoặc trả 5xx, Nginx không được coi request là đã xác thực. Chỉ response 2xx từ auth service mới là allow.

Theo dõi health, latency, connection pool và timeout của auth service. Tránh cấu hình fallback allow khi auth service không khả dụng.

## 9. HTTP 401, 403 và WWW-Authenticate

### 9.1. 401 cho token không hợp lệ

Các trường hợp:

- Không gửi bearer token.
- Header sai định dạng.
- JWT bị sửa hoặc signature không khớp.
- Token hết hạn.
- Issuer/audience không đúng.
- Token chưa tới thời điểm nbf.
- Key ID không được nhận diện.

Response có thể chứa:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
```

Không đưa token nhận được hoặc lý do nội bộ chi tiết vào response công khai.

### 9.2. 403 cho thiếu quyền

Token có thể hợp lệ nhưng không có scope cần thiết:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"error":"insufficient_scope"}
```

Không trả claims nhạy cảm hoặc nội dung policy nội bộ.

### 9.3. Auth service trả status không mong đợi

Trong **auth_request**, 2xx cho phép, 401/403 từ chối theo semantics tương ứng. Các status khác được xem là lỗi xử lý auth subrequest. Điều này giúp hệ thống fail closed khi auth service không hoạt động đúng.

Không biến 5xx thành 200 trong error_page chỉ để duy trì availability.

## 10. Truyền JWT an toàn từ client

### 10.1. Authorization Bearer

Cách phổ biến:

```http
Authorization: Bearer eyJ...
```

Bearer token là credential: ai sở hữu token có thể sử dụng nó trong thời hạn/quyền được cấp. Bảo vệ bằng HTTPS, TTL hợp lý, scope tối thiểu và lưu trữ client an toàn.

### 10.2. Không đặt token trong query string

Tránh:

```text
https://api.example.test/orders?access_token=eyJ...
```

Query string có thể xuất hiện trong access log, browser history, analytics, referrer và monitoring. Dùng Authorization header hoặc cơ chế cookie được thiết kế an toàn.

### 10.3. Cookie-based JWT

Nếu browser lưu JWT trong cookie:

- Dùng Secure để chỉ gửi qua HTTPS.
- Dùng HttpOnly để JavaScript không đọc cookie.
- Chọn SameSite phù hợp.
- Có CSRF protection cho request thay đổi trạng thái.
- Giới hạn Path/Domain.
- Có logout/rotation policy.

HttpOnly giảm nguy cơ đọc token qua JavaScript nhưng không tự ngăn CSRF. Cookie được browser tự gửi theo request nên phải đánh giá CSRF.

### 10.4. Không log bearer token

Không đưa Authorization, cookie session hoặc JWT đầy đủ vào access/error log. Không in token trong exception, tracing span, metrics label hoặc ticket.

Log request ID, route, status, auth decision, issuer/key ID đã làm sạch nếu cần, và lý do phân loại không chứa secret.

### 10.5. Không forward token nếu backend không cần

Auth service có thể xác minh token rồi trả identity đã chuẩn hóa. Nginx nên xóa Authorization trước khi gửi tới backend nếu backend chỉ cần principal/scope đã xác minh.

Nếu backend cần token gốc cho delegated authorization, thiết kế riêng trust boundary, audience và token forwarding. Không chuyển token tới mọi upstream theo mặc định.

## 11. JWT, cache và nhiều lớp proxy

### 11.1. Không shared-cache response cá nhân

Response phụ thuộc principal, scope hoặc tenant không nên dùng chung cache entry giữa người dùng. Tắt shared cache hoặc bypass cả cache lookup và storage cho request có Authorization/cookie theo policy.

### 11.2. Cache auth decision có rủi ro

Nếu cache kết quả xác thực/ủy quyền quá lâu, token có thể bị thu hồi hoặc quyền thay đổi nhưng cache vẫn cho phép. Nếu có cache auth decision, TTL phải ngắn và được ràng buộc với token/key/policy version phù hợp.

### 11.3. CDN và reverse proxy

Nếu có CDN phía trước Nginx, không để CDN cache response private. Kiểm tra Authorization, Cache-Control, Vary và cache key ở mọi tầng. Một policy đúng tại Nginx không bảo đảm CDN phía trước cũng đúng.

### 11.4. JWKS cache và key rotation

Auth service có thể cache JWKS để giảm gọi issuer. Nhưng cần thời gian refresh, xử lý unknown kid, overlap key rotation và timeout. Không chấp nhận bất kỳ key nào chỉ vì JWKS endpoint lỗi.

Khi unknown kid xuất hiện, có thể thực hiện một lần refresh JWKS theo policy rồi từ chối nếu vẫn không tìm thấy key. Tránh để attacker tạo request với kid ngẫu nhiên gây JWKS fetch liên tục.

## 12. Token revocation, replay và TTL

JWT thường được thiết kế để verifier có thể xác minh cục bộ mà không cần hỏi issuer mỗi request. Đổi lại, token đã phát hành có thể còn hiệu lực đến exp nếu không có cơ chế thu hồi bổ sung.

### 12.1. Short-lived access token

Access token TTL ngắn giúp giới hạn khoảng thời gian token bị lộ có thể bị sử dụng. Refresh token nên được quản lý ở hệ thống identity và không đưa vào mọi API request.

### 12.2. Denylist và jti

Có thể lưu jti đã bị thu hồi trong denylist có thời hạn tới exp. Điều này cần stateful lookup, đồng bộ và cleanup.

### 12.3. Introspection

Với opaque token hoặc yêu cầu thu hồi tức thời, auth service có thể gọi introspection endpoint hoặc session store. Đây là mô hình khác với verify JWT cục bộ; nó thêm dependency và latency nhưng cho phép policy cập nhật nhanh hơn.

### 12.4. Replay

Bearer token có thể bị replay nếu bị đánh cắp. Giảm rủi ro bằng TLS, TTL ngắn, audience giới hạn, scope tối thiểu, bảo vệ thiết bị/client và cơ chế sender-constrained token nếu hệ thống hỗ trợ.

### 12.5. Clock skew

Các node issuer, auth service và Nginx cần đồng bộ thời gian. Một khoảng leeway nhỏ có thể xử lý sai lệch đồng hồ, nhưng leeway quá lớn kéo dài thời gian token được chấp nhận ngoài dự kiến.

## 13. CORS, OPTIONS và rate limiting

### 13.1. CORS preflight

Browser có thể gửi OPTIONS preflight trước request có Authorization header. Nếu mọi OPTIONS đều yêu cầu JWT, browser có thể không gửi được request thực tế vì preflight thường không mang bearer token như request chính.

Thiết kế CORS rõ ràng:

- Allowlist origin cụ thể.
- Allowlist methods và request headers cần thiết.
- Trả preflight response phù hợp.
- Không cho phép origin tùy ý với credentials.
- Vẫn xác thực request thực tế.
- Không coi CORS là cơ chế authentication.

### 13.2. Rate limit

Auth service có thể trở thành điểm nóng nếu mọi API request đều tạo subrequest. Áp dụng rate limiting phù hợp, connection limits, timeout và monitoring. Tránh giới hạn quá thấp làm khóa người dùng hợp lệ hoặc quá cao để endpoint auth bị abuse.

### 13.3. Kích thước header

JWT có thể lớn do nhiều claims. Token quá lớn có thể vượt giới hạn header buffer và dẫn tới 400/431 hoặc lỗi request parsing tùy cấu hình/protocol. Giữ claims tối thiểu, tránh nhúng profile/permission list lớn và đo kích thước thực tế.

### 13.4. Không dùng CORS để che endpoint auth

**internal** bảo vệ location subrequest khỏi truy cập trực tiếp qua HTTP client. CORS không thay thế internal location, firewall hay authentication.

## 14. Logging và chẩn đoán JWT

Một log hữu ích nên cho biết request được cho phép/từ chối và auth service có hoạt động không, nhưng không ghi token.

```nginx
http {
    log_format auth_trace
        'time="$time_iso8601" '
        'request_id="$request_id" '
        'request="$request" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'upstream_time="$upstream_response_time"';

    access_log /var/log/nginx/auth-access.log auth_trace;
}
```

### 14.1. Dấu hiệu thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| unknown directive auth_jwt | OSS binary không có JWT module hoặc module chưa nạp | Edition, package, module, nginx -V/-T |
| unknown directive auth_request | Auth request module thiếu/chưa nạp | Build option/package dynamic module |
| Mọi request đều 401 | Auth service không nhận Authorization hoặc issuer/key sai | Subrequest headers, auth service logs |
| Token hợp lệ nhưng sai audience | Token phát cho service khác | aud và API identifier |
| Token mới bị từ chối | JWKS chưa có key mới hoặc kid không khớp | Key rotation, JWKS refresh |
| Token hết hạn vẫn được nhận | Verifier bỏ qua exp hoặc clock sai | Auth policy và NTP |
| Token đúng chữ ký nhưng 403 | Thiếu scope/role hoặc policy route | Claim scope, method, endpoint |
| Nginx trả 500 khi auth service lỗi | Subrequest status khác 2xx/401/403 | Auth service health, timeout, DNS |
| Backend nhận Authorization ngoài ý muốn | Chưa xóa header trước proxy_pass | proxy_set_header Authorization |
| Backend nhận user giả | Client identity header chưa bị ghi đè hoặc backend truy cập trực tiếp | auth_request_set, network policy |
| Token lộ trong log | Log Authorization/cookie/query token | Log format và monitoring pipeline |
| CORS preflight bị 401 | OPTIONS bị auth bắt buộc | CORS policy và location |
| Request lớn bị 400/431 | JWT/header quá dài | Token claims, header buffers |

### 14.2. Phân loại lỗi theo tầng

1. **Nginx binary/module:** directive có được hỗ trợ không?
2. **HTTP transport:** client có gửi Authorization qua HTTPS không?
3. **Auth subrequest:** Nginx có chuyển header tới auth service không?
4. **JWT cryptography:** thuật toán, signature và key có khớp không?
5. **JWT claims:** issuer, audience, expiry, not-before và subject có hợp lệ không?
6. **Authorization:** scope/role có đủ cho route/method không?
7. **Proxy boundary:** identity headers có được ghi đè và token có bị loại khỏi backend không?
8. **Backend:** ứng dụng có tin đúng proxy và thực thi object-level authorization không?

### 14.3. Kiểm tra cấu hình hiệu lực

```bash
nginx -T
nginx -t
```

Xác nhận location được bảo vệ, auth subrequest là internal, header Authorization được chuyển tới đúng auth service và backend chỉ nhận identity headers đã xác minh.

## 15. Lab: NGINX Open Source + auth_request + JWT HS256

Lab dùng Nginx OSS với auth_request, một auth service Python và một backend giả lập. Auth service phát token thử nghiệm và xác minh HS256, issuer, audience, exp, nbf và scope.

**Mục tiêu:**

- Request không có token nhận 401.
- Token hợp lệ có scope reports:read nhận 200.
- Token hết hạn nhận 401.
- Token hợp lệ nhưng thiếu scope nhận 403.
- Nginx chỉ chuyển identity đã xác minh tới backend.
- Backend không nhận bearer token gốc.
- Client không thể gọi trực tiếp internal auth location.

**Yêu cầu:** Linux lab có Nginx với auth_request module, Python 3 và curl. Dùng loopback: Nginx 18080, auth service 19001, API backend 19002. Tất cả file nằm trong /tmp/nginx-jwt-lab. Secret trong ví dụ chỉ dùng cho lab; không dùng code issuer hoặc secret này trong production.

### 15.1. Tạo thư mục

```bash
mkdir -p /tmp/nginx-jwt-lab/logs
```

### 15.2. Tạo auth service và backend giả lập

Lưu file /tmp/nginx-jwt-lab/services.py:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from datetime import timezone
import base64
import hashlib
import hmac
import json
import time
import threading

SECRET = b"lab-only-secret-change-before-use"
ISSUER = "https://issuer.lab.test"
AUDIENCE = "reports-api"
REQUIRED_SCOPE = "reports:read"

def b64url_encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

def b64url_decode(value):
    padding = "=" * ((4 - len(value) % 4) % 4)
    return base64.urlsafe_b64decode(value + padding)

def issue_token(scope, ttl):
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT", "kid": "lab-key-1"}
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "alice",
        "scope": scope,
        "iat": now,
        "nbf": now - 2,
        "exp": now + ttl
    }
    encoded_header = b64url_encode(
        json.dumps(header, separators=(",", ":")).encode()
    )
    encoded_claims = b64url_encode(
        json.dumps(claims, separators=(",", ":")).encode()
    )
    signing_input = (encoded_header + "." + encoded_claims).encode("ascii")
    signature = hmac.new(SECRET, signing_input, hashlib.sha256).digest()
    return encoded_header + "." + encoded_claims + "." + b64url_encode(signature)

def validate_token(token):
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None, "malformed"

        header = json.loads(b64url_decode(parts[0]))
        claims = json.loads(b64url_decode(parts[1]))

        if header.get("alg") != "HS256":
            return None, "algorithm"
        if header.get("kid") != "lab-key-1":
            return None, "key"

        signing_input = (parts[0] + "." + parts[1]).encode("ascii")
        expected = hmac.new(SECRET, signing_input, hashlib.sha256).digest()
        supplied = b64url_decode(parts[2])

        if not hmac.compare_digest(expected, supplied):
            return None, "signature"

        if claims.get("iss") != ISSUER:
            return None, "issuer"

        aud = claims.get("aud")
        if not (aud == AUDIENCE or
                isinstance(aud, list) and AUDIENCE in aud):
            return None, "audience"

        now = time.time()
        exp = claims.get("exp")
        if not isinstance(exp, (int, float)) or now >= exp:
            return None, "expired"

        nbf = claims.get("nbf")
        if nbf is not None:
            if not isinstance(nbf, (int, float)) or now < nbf - 2:
                return None, "not-yet-valid"

        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject:
            return None, "subject"

        return claims, None
    except Exception:
        return None, "malformed"

class AuthHandler(BaseHTTPRequestHandler):
    def send_json(self, status, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlsplit(self.path)

        if parsed.path == "/issue":
            # Chỉ dùng để tạo token thử nghiệm trên loopback.
            query = parse_qs(parsed.query)
            scope = query.get("scope", ["reports:read"])[0]
            try:
                ttl = int(query.get("ttl", ["120"])[0])
            except ValueError:
                self.send_json(400, {"error": "invalid_ttl"})
                return

            token = issue_token(scope, ttl)
            self.send_json(200, {"access_token": token, "token_type": "Bearer"})
            return

        if parsed.path != "/check":
            self.send_error(404)
            return

        authorization = self.headers.get("Authorization", "")
        if not authorization.startswith("Bearer "):
            self.deny(401, "missing_token")
            return

        token = authorization[len("Bearer "):].strip()
        claims, error = validate_token(token)
        if error:
            self.deny(401, "invalid_token")
            return

        scopes = set(str(claims.get("scope", "")).split())
        if REQUIRED_SCOPE not in scopes:
            self.deny(403, "insufficient_scope")
            return

        self.send_response(204)
        self.send_header("X-Auth-User", claims["sub"])
        self.send_header("X-Auth-Scope", " ".join(sorted(scopes)))
        self.end_headers()

    def deny(self, status, error):
        self.send_response(status)
        if status == 401:
            self.send_header(
                "WWW-Authenticate",
                'Bearer realm="reports-api", error="invalid_token"'
            )
        self.send_header("Content-Type", "application/json")
        body = json.dumps({"error": error}).encode("utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Không ghi Authorization hoặc token vào log.
        print("auth-service:", self.command, urlsplit(self.path).path,
              flush=True)

class ApiHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        user = self.headers.get("X-Authenticated-User", "")
        scope = self.headers.get("X-Authenticated-Scope", "")
        has_authorization = "yes" if self.headers.get("Authorization") else "no"

        body = (
            "REPORTS API BACKEND\n"
            f"path={self.path}\n"
            f"authenticated_user={user}\n"
            f"authenticated_scope={scope}\n"
            f"authorization_header_forwarded={has_authorization}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("api-backend:", self.command, self.path, flush=True)

def serve(server):
    server.serve_forever()

auth_server = ThreadingHTTPServer(("127.0.0.1", 19001), AuthHandler)
api_server = ThreadingHTTPServer(("127.0.0.1", 19002), ApiHandler)

threading.Thread(target=serve, args=(auth_server,), daemon=True).start()
print("Auth service: 127.0.0.1:19001", flush=True)
print("API backend: 127.0.0.1:19002", flush=True)
api_server.serve_forever()
```

Auth service này chỉ là fixture học tập: nó dùng một HMAC secret cố định, một issuer/audience và một scope. Nó không triển khai JWKS, asymmetric keys, key rotation, denylist, refresh token, đầy đủ quy tắc JWT/JWS hoặc production hardening. Không dùng làm identity provider hay auth service thật.

### 15.3. Chạy hai service

Mở terminal riêng:

```bash
python3 /tmp/nginx-jwt-lab/services.py
```

Hai listener chỉ bind loopback. Giữ terminal mở để quan sát log; auth service không in token hoặc Authorization header.

### 15.4. Cấu hình Nginx

Lưu file /tmp/nginx-jwt-lab/nginx.conf:

```nginx
worker_processes 1;
pid /tmp/nginx-jwt-lab/nginx.pid;
error_log /tmp/nginx-jwt-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    upstream jwt_auth {
        server 127.0.0.1:19001;
    }

    upstream reports_backend {
        server 127.0.0.1:19002;
    }

    log_format jwt_lab
        'request="$request" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time';

    access_log /tmp/nginx-jwt-lab/logs/access.log jwt_lab;

    server {
        listen 127.0.0.1:18080;
        server_name jwt-lab.local;

        location = /_jwt_check {
            internal;

            proxy_pass http://jwt_auth/check;
            proxy_pass_request_body off;
            proxy_set_header Content-Length "";

            proxy_set_header Authorization $http_authorization;
            proxy_set_header X-Original-URI $request_uri;
            proxy_set_header X-Original-Method $request_method;
        }

        location /api/reports/ {
            auth_request /_jwt_check;

            auth_request_set $auth_user $upstream_http_x_auth_user;
            auth_request_set $auth_scope $upstream_http_x_auth_scope;

            proxy_set_header Host $host;
            proxy_set_header X-Authenticated-User $auth_user;
            proxy_set_header X-Authenticated-Scope $auth_scope;
            proxy_set_header Authorization "";

            proxy_pass http://reports_backend;
        }
    }
}
```

Auth subrequest nhận Authorization header để xác minh. API backend chỉ nhận identity headers do Nginx lấy từ response của auth service. Client không thể tự ghi đè identity bằng header cùng tên vì Nginx đặt lại các header này.

### 15.5. Kiểm tra module và cấu hình

```bash
nginx -V 2>&1
nginx -t \
  -c /tmp/nginx-jwt-lab/nginx.conf \
  -p /tmp/nginx-jwt-lab/
```

Nếu auth_request là dynamic module, thêm load_module với đường dẫn package thực tế ở đầu file. Không thêm auth_jwt vào cấu hình OSS lab này.

Nếu Nginx báo unknown directive auth_request, binary/package chưa có module tương ứng. Cài đúng package hoặc dùng binary được build với --with-http_auth_request_module, sau đó chạy lại nginx -t.

### 15.6. Khởi động Nginx lab

```bash
nginx \
  -c /tmp/nginx-jwt-lab/nginx.conf \
  -p /tmp/nginx-jwt-lab/
```

Dùng đúng -c và -p cho start/reload/stop. Không tác động Nginx production.

### 15.7. Request không có token: 401

```bash
curl -i http://127.0.0.1:18080/api/reports/summary
```

Kết quả mong đợi:

- HTTP 401 Unauthorized.
- Có WWW-Authenticate Bearer.
- API backend không nhận request.
- Auth service log một lần gọi /check.

### 15.8. Tạo token có scope hợp lệ

Trong terminal client:

```bash
TOKEN=$(curl -fsS \
  'http://127.0.0.1:19001/issue?scope=reports%3Aread&ttl=120' |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
```

Token này chỉ dùng trong lab, có subject alice, audience reports-api và scope reports:read.

### 15.9. Request hợp lệ: 200

```bash
curl -i \
  -H "Authorization: Bearer $TOKEN" \
  http://127.0.0.1:18080/api/reports/summary
```

Kết quả mong đợi:

- HTTP 200.
- Body backend hiển thị authenticated_user=alice.
- Scope hiển thị reports:read.
- authorization_header_forwarded=no.
- Backend chỉ nhận request sau khi auth service trả 204.

### 15.10. Token thiếu scope: 403

```bash
LIMITED_TOKEN=$(curl -fsS \
  'http://127.0.0.1:19001/issue?scope=profile%3Aread&ttl=120' |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

curl -i \
  -H "Authorization: Bearer $LIMITED_TOKEN" \
  http://127.0.0.1:18080/api/reports/summary
```

Token có chữ ký hợp lệ, issuer/audience đúng và chưa hết hạn, nhưng thiếu reports:read. Kết quả mong đợi là 403; API backend không được gọi.

### 15.11. Token hết hạn: 401

```bash
EXPIRED_TOKEN=$(curl -fsS \
  'http://127.0.0.1:19001/issue?scope=reports%3Aread&ttl=-60' |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

curl -i \
  -H "Authorization: Bearer $EXPIRED_TOKEN" \
  http://127.0.0.1:18080/api/reports/summary
```

Token đã hết hạn nên auth service trả 401. Không có request nào được chuyển tới API backend.

### 15.12. Client giả mạo identity header

```bash
curl -i \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Authenticated-User: mallory" \
  http://127.0.0.1:18080/api/reports/summary
```

Backend vẫn phải nhận authenticated_user=alice. Nginx ghi đè header client gửi bằng identity đã xác minh từ auth service.

### 15.13. Không thể gọi internal auth location trực tiếp

```bash
curl -i http://127.0.0.1:18080/_jwt_check
```

Kết quả mong đợi là 404 hoặc response từ chối tương ứng của Nginx vì location được đánh dấu internal. Client không được phép dùng endpoint này như API công khai.

### 15.14. Đọc log

```bash
tail -n 30 /tmp/nginx-jwt-lab/logs/access.log
```

Đối chiếu status và upstream status. Không ghi token vào log. Terminal service cho biết auth service nhận /check và backend chỉ nhận request được phép.

### 15.15. Dừng lab

Dừng đúng Nginx instance:

```bash
nginx -s quit \
  -c /tmp/nginx-jwt-lab/nginx.conf \
  -p /tmp/nginx-jwt-lab/
```

Dừng Python service trong terminal lab. Xác nhận cả hai đã dừng trước khi dọn thư mục. Không dùng lệnh stop mặc định để dừng Nginx production.

## 16. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| unknown directive auth_jwt | OSS binary không có JWT module hoặc module chưa nạp | Edition, package, module, nginx -V/-T |
| unknown directive auth_request | Auth request module thiếu/chưa nạp | Build option/package dynamic module |
| Mọi request đều 401 | Auth service không nhận Authorization hoặc issuer/key sai | Subrequest headers, auth service logs |
| Token hợp lệ nhưng sai audience | Token phát cho service khác | aud và API identifier |
| Token mới bị từ chối | JWKS chưa có key mới hoặc kid không khớp | Key rotation, JWKS refresh |
| Token hết hạn vẫn được nhận | Verifier bỏ qua exp hoặc clock sai | Auth policy và NTP |
| Token đúng chữ ký nhưng 403 | Thiếu scope/role hoặc policy route | Claim scope, method, endpoint |
| Nginx trả 500 khi auth service lỗi | Subrequest status khác 2xx/401/403 | Auth service health, timeout, DNS |
| Backend nhận Authorization ngoài ý muốn | Chưa xóa header trước proxy_pass | proxy_set_header Authorization |
| Backend nhận user giả | Client identity header chưa bị ghi đè hoặc backend truy cập trực tiếp | auth_request_set, network policy |
| Token lộ trong log | Log Authorization/cookie/query token | Log format và monitoring pipeline |
| CORS preflight bị 401 | OPTIONS bị auth bắt buộc | CORS policy và location |
| Request lớn bị 400/431 | JWT/header quá dài | Token claims, header buffers |

### 16.1. Phân loại lỗi theo tầng

1. **Nginx binary/module:** directive có được hỗ trợ không?
2. **HTTP transport:** client có gửi Authorization qua HTTPS không?
3. **Auth subrequest:** Nginx có chuyển header tới auth service không?
4. **JWT cryptography:** thuật toán, signature và key có khớp không?
5. **JWT claims:** issuer, audience, expiry, not-before và subject có hợp lệ không?
6. **Authorization:** scope/role có đủ cho route/method không?
7. **Proxy boundary:** identity headers có được ghi đè và token có bị loại khỏi backend không?
8. **Backend:** ứng dụng có tin đúng proxy và thực thi object-level authorization không?

### 16.2. Kiểm tra cấu hình hiệu lực

```bash
nginx -T
nginx -t
```

Xác nhận location được bảo vệ, auth subrequest là internal, header Authorization được chuyển tới đúng auth service và backend chỉ nhận identity headers đã xác minh.

## 17. Bài tập vận dụng có đáp án

### Bài 1. NGINX OSS có auth_jwt không?

Có thể thêm auth_jwt vào mọi binary NGINX OSS không?

**Đáp án:** Không. JWT module tích hợp là tính năng NGINX Plus; OSS thường dùng auth_request tới auth service hoặc module bên thứ ba đã được kiểm chứng.

### Bài 2. Decode token

Payload JWT decode thành JSON hợp lệ. Điều đó chứng minh điều gì?

**Đáp án:** Chỉ chứng minh chuỗi có thể decode thành dữ liệu. Chưa chứng minh signature, issuer, audience hay thời hạn hợp lệ.

### Bài 3. Signature hợp lệ, audience sai

Token ký đúng nhưng aud dành cho billing API, trong khi request tới orders API. Có cho phép không?

**Đáp án:** Không. Audience phải khớp service/API đang xác minh.

### Bài 4. 401 hay 403?

Client không gửi token. Status nào phù hợp?

**Đáp án:** 401 Unauthorized vì chưa có thông tin xác thực hợp lệ.

### Bài 5. Token hợp lệ nhưng thiếu scope

Token hợp lệ nhưng không có reports:read. Status nào phù hợp?

**Đáp án:** 403 Forbidden vì principal đã xác thực nhưng không đủ quyền.

### Bài 6. auth_request status

Auth service trả 204. Nginx làm gì?

**Đáp án:** Cho request chính tiếp tục. 2xx là kết quả allow.

### Bài 7. Auth service trả 500

Có nên cho request tiếp tục để giữ availability?

**Đáp án:** Không theo nguyên tắc fail-closed. Status khác 2xx/401/403 biểu thị lỗi auth subrequest; không được coi là xác thực thành công.

### Bài 8. Token gốc tới backend

Auth service đã xác minh token. Backend chỉ cần user ID. Nên chuyển gì?

**Đáp án:** Chuyển identity header đã được Nginx ghi đè từ kết quả auth service và xóa Authorization nếu backend không cần token.

### Bài 9. Identity header spoofing

Client gửi X-Authenticated-User: admin. Nginx cần làm gì?

**Đáp án:** Ghi đè bằng giá trị auth service trả; backend chỉ tin header từ proxy tin cậy và không cho client truy cập trực tiếp.

### Bài 10. JWT payload có bí mật không?

JWT JWS thông thường có mã hóa payload không?

**Đáp án:** Không. Payload chỉ Base64URL encode và có thể đọc được. Chữ ký bảo vệ integrity/authenticity, không cung cấp confidentiality.

### Bài 11. Key rotation

Vì sao cần giữ public key cũ một khoảng thời gian sau khi issuer chuyển sang key mới?

**Đáp án:** Để verifier còn xác minh được token cũ chưa hết hạn. Xóa key quá sớm làm token hợp lệ bị từ chối.

### Bài 12. kid

Có thể tải key từ URL bất kỳ mà token đưa trong header không?

**Đáp án:** Không. kid chỉ là selector trong tập key tin cậy. JWKS endpoint phải được cấu hình tin cậy, không lấy từ token.

### Bài 13. exp và clock skew

Các node lệch giờ có thể gây lỗi gì?

**Đáp án:** Token có thể bị coi là chưa có hiệu lực hoặc đã hết hạn sai thời điểm. Đồng bộ NTP và dùng leeway nhỏ theo policy.

### Bài 14. JWT revocation

Xóa session trong browser có làm mọi access token đã phát hành mất hiệu lực ngay không?

**Đáp án:** Không nhất thiết. JWT stateless có thể còn hợp lệ tới exp nếu không có denylist/introspection hoặc cơ chế thu hồi khác.

### Bài 15. Cookie JWT

HttpOnly có ngăn CSRF không?

**Đáp án:** Không. HttpOnly hạn chế JavaScript đọc cookie; cần SameSite và CSRF protection phù hợp vì browser tự gửi cookie.

### Bài 16. Cache response JWT

Có nên shared-cache response /api/profile theo URI dù token hợp lệ?

**Đáp án:** Không mặc định. Response phụ thuộc user/permission; tắt hoặc bypass shared cache và dùng Cache-Control private/no-store.

### Bài 17. CORS

CORS có thể thay thế JWT authentication không?

**Đáp án:** Không. CORS là chính sách browser cross-origin, không xác minh danh tính và không bảo vệ API khỏi mọi client khác.

### Bài 18. Auth service timeout

Auth service không phản hồi. Nginx nên fail-open hay fail-closed?

**Đáp án:** Fail-closed. Request không được xác thực thì không chuyển tới backend.

## 18. Checklist triển khai JWT

### Edition, phiên bản và module

- [ ] Đã xác định binary Nginx và edition thực sự đang chạy.
- [ ] Đã kiểm tra phiên bản bằng nginx -v và nginx -V.
- [ ] Đã kiểm tra cấu hình nạp module bằng nginx -T.
- [ ] Chỉ dùng auth_jwt khi JWT module của NGINX Plus hoặc module tương thích thực sự có mặt.
- [ ] Nếu dùng OSS auth_request, module auth request đã được build/nạp.
- [ ] Đã xác minh syntax theo release/module đang chạy.

### JWT verification

- [ ] Chỉ chấp nhận thuật toán nằm trong allowlist.
- [ ] Từ chối unsigned token và algorithm confusion.
- [ ] Signature được xác minh bằng key tin cậy.
- [ ] kid chỉ chọn key trong JWKS tin cậy.
- [ ] Issuer và audience được kiểm tra chính xác.
- [ ] exp và nbf được kiểm tra; clock được đồng bộ.
- [ ] Subject và claims cần thiết có schema hợp lệ.
- [ ] Key rotation có overlap và kế hoạch loại key cũ.
- [ ] Có chiến lược revocation/TTL phù hợp.

### Authorization và proxy boundary

- [ ] Scope/role được kiểm tra theo route và method.
- [ ] Phân biệt 401 với 403.
- [ ] Auth service chỉ allow bằng 2xx và fail-closed khi lỗi.
- [ ] Auth subrequest location được đánh dấu internal.
- [ ] Request body không được gửi tới auth service nếu không cần.
- [ ] Identity headers được lấy từ auth service và ghi đè header client.
- [ ] Backend chỉ nhận request từ proxy tin cậy.
- [ ] Authorization được xóa khỏi request tới backend nếu không cần.
- [ ] Backend vẫn kiểm tra object-level authorization khi cần.

### Token transport và dữ liệu

- [ ] Client gửi bearer token qua HTTPS.
- [ ] Không đặt token trong query string.
- [ ] Cookie JWT có Secure, HttpOnly, SameSite và CSRF policy.
- [ ] Token không xuất hiện trong access/error logs, tracing hoặc metrics.
- [ ] Response cá nhân không dùng shared cache.
- [ ] CDN và proxy layers tôn trọng private/no-store.
- [ ] Claims không chứa dữ liệu bí mật không cần thiết.

### Kiểm thử và vận hành

- [ ] Đã thử missing, malformed, bad signature, expired và not-yet-valid token.
- [ ] Đã thử wrong issuer và wrong audience.
- [ ] Đã thử token hợp lệ nhưng thiếu scope.
- [ ] Đã thử key rotation và unknown kid.
- [ ] Đã thử auth service timeout/5xx và xác nhận fail-closed.
- [ ] Đã thử client giả mạo identity headers.
- [ ] Đã xác nhận bearer token không bị forward ngoài ý muốn.
- [ ] CORS preflight được xử lý rõ ràng.
- [ ] Auth service có health monitoring, timeout và rate limit.
- [ ] Đã chạy nginx -t và xác minh response thực tế.

## 19. Tổng kết

Khả năng xác thực JWT trong Nginx phụ thuộc edition, phiên bản và module. NGINX Plus cung cấp JWT module tích hợp với các directive như auth_jwt và auth_jwt_key_file. NGINX Open Source không có directive auth_jwt mặc định; mô hình phổ biến là dùng auth_request để ủy quyền việc xác minh cho một auth service đáng tin cậy.

Một quyết định truy cập an toàn cần xác minh chữ ký bằng thuật toán/key được cho phép, issuer, audience, expiration, not-before và claims bắt buộc. Sau authentication còn phải authorization theo scope/role, route, method và dữ liệu cụ thể. Token hợp lệ nhưng thiếu quyền phải bị từ chối bằng 403; token thiếu/sai/hết hạn thường nhận 401.

Trong mô hình auth_request, chỉ response 2xx từ auth service mới cho phép request tiếp tục. Nginx nên chuyển identity đã xác minh tới backend, ghi đè các header client có thể giả mạo và xóa bearer token gốc nếu backend không cần. Backend phải chỉ tin proxy/gateway được bảo vệ.

JWT không tự mã hóa payload, không tự giải quyết thu hồi token và không thay thế TLS, CSRF, cache policy hay object-level authorization. Hãy xác minh module thực tế, kiểm thử các trường hợp lỗi và theo dõi auth service như một thành phần quan trọng của đường đi request.

## Tài liệu tham khảo

- [NGINX — ngx_http_auth_jwt_module](https://nginx.org/en/docs/http/ngx_http_auth_jwt_module.html)
- [NGINX — ngx_http_auth_request_module](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html)
- [NGINX Plus — JWT Authentication](https://docs.nginx.com/nginx/admin-guide/security-controls/configuring-jwt-authentication/)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
