# Kiểm tra TLS và chứng thư trong phạm vi ứng dụng được giao

## 1. Mục tiêu và vị trí trong DevSecOps

**TLS (Transport Layer Security)** bảo vệ dữ liệu trên đường truyền giữa hai đầu kết nối bằng các cơ chế xác thực đầu cuối, trao đổi khóa và mã hóa phù hợp. Với ứng dụng web, người dùng thường nhìn thấy TLS qua **HTTPS**, nhưng một hệ thống có thể có nhiều kết nối TLS khác nhau: trình duyệt đến CDN, CDN đến gateway, gateway đến ứng dụng, ứng dụng đến database hoặc API đối tác. Một biểu tượng ổ khóa trên trình duyệt **không chứng minh tất cả các chặng đều dùng cấu hình an toàn**.

Một **chứng thư số X.509** được máy chủ trình bày giúp client xác minh danh tính của đầu cuối theo tên miền, chuỗi tin cậy, thời hạn và chính sách ứng dụng. Việc chứng thư “có thể đọc được” hoặc một kết nối “mã hóa được” không đồng nghĩa chứng thư đã được xác minh đúng. Ngược lại, chứng thư hợp lệ **không tự sửa các lỗi phân quyền, XSS, SQL injection hoặc cấu hình ứng dụng khác**.

Bài thuộc chương **Cấu hình ứng dụng** của module **DEVSECOPS_SAST_DAST**. Module này giúp phân biệt **SAST** với **DAST**, lựa chọn công cụ phù hợp và đưa kiểm tra bảo mật vào **CI/CD**. Với TLS:

- **DAST/kiểm thử cấu hình runtime** quan sát phiên bản giao thức, chứng thư được trình bày, redirect HTTPS và hành vi máy khách khi kết nối.
- **SAST** bằng **Semgrep/CodeQL** hỗ trợ tìm mã bỏ kiểm tra chứng thư, tắt hostname verification, cấu hình trust manager hoặc HTTP client không an toàn.
- **OWASP ZAP** hữu ích để kiểm tra lưu lượng web và một số cấu hình HTTP, nhưng **không thay thế phép đo TLS/chứng thư trực tiếp** của từng đầu cuối.

Sau bài học, người đọc có thể:

1. Xác định đúng **hostname, port, giao thức, môi trường, điểm kết thúc TLS và chủ sở hữu** được cấp quyền kiểm thử.
2. Phân biệt **TLS handshake, chứng thư máy chủ, SNI, ALPN, mTLS, HTTP redirect, HSTS và mixed content**.
3. Đọc chứng thư theo **SAN/hostname, issuer, chuỗi trung gian, thời hạn, mục đích sử dụng, trust store và chính sách thu hồi**.
4. Kiểm tra phiên bản TLS/cipher được **thương lượng** và giải thích giới hạn của một kết nối đơn lẻ.
5. Thực hiện các phép kiểm thử mức thấp bằng **OpenSSL** và **curl** trên host lab được cấp phép, không giả định ZAP proxy phản ánh chứng thư gốc.
6. Xác minh HTTP → HTTPS, HSTS, cookie **Secure**, liên kết HTTP ngoài ý muốn và TLS ở chặng sau reverse proxy.
7. Đọc kết quả **SAST/DAST** theo bằng chứng, tránh nhầm cảnh báo sai, đánh giá phạm vi và thiết lập **regression/CI gate**.

**Quy tắc phạm vi:** chỉ thử **những đầu cuối ứng dụng do chủ hệ thống giao chính xác**. Quyền kiểm thử một website không tự cho phép quét mọi subdomain, IP chung của CDN, IdP bên thứ ba, dịch vụ thanh toán, database hoặc mọi cổng của cùng máy chủ.

## 2. Bắt đầu từ phạm vi và thỏa thuận kiểm thử

Trước khi kết nối, nhóm cần tạo **target inventory**:

| Trường | Ví dụ giả định | Vì sao cần? |
| --- | --- | --- |
| Môi trường | isolated-staging | Phân biệt với production |
| Hostname | app.staging.example.test | Cơ sở xác minh SAN/hostname |
| Port/protocol | TCP 443 / HTTPS | Tránh quét cổng khác ngoài quyền |
| Entry point | CDN/ingress được chỉ định | Biết thực thể nào trình bày chứng thư |
| IP/IPv6 | Theo DNS trong phạm vi | Kết quả có thể khác giữa các cạnh hoặc address family |
| SNI | app.staging.example.test | Chọn virtual host/certificate tại TLS server |
| ALPN mong đợi | h2 hoặc http/1.1 | Biết giao thức ứng dụng được thương lượng |
| Chủ sở hữu | App team, Platform/Ingress, PKI team | Giao remediation đúng nơi |
| Test trust store | OS/container/client riêng | Xác minh theo nguồn tin cậy phù hợp |
| Điểm kết thúc bên trong | Chỉ liệt kê nếu được giao quyền | Không tự mở rộng sang database hoặc mạng nội bộ |
| Ràng buộc tác động | Tần suất thấp, không tải nặng | Tránh gây quá tải TLS handshake |
| Điều kiện dừng | Sai host, chứng thư khác lạ, chặn truy cập | Dừng và xác minh phạm vi |

### 2.1. Ví dụ phạm vi đúng và sai

~~~text
Được giao:
  https://app.staging.example.test:443/
  Chủ sở hữu đã phê duyệt các phép handshake nhẹ và GET /health/ready.

Chưa được giao:
  https://idp.example.test/
  https://payments.partner.example/
  Mọi IP trong dải của CDN
  Các port 8443, 9443 hoặc database nội bộ
  Origin backend truy cập trực tiếp ngoài gateway
~~~

Tên miền **example.test** chỉ là tên minh họa dành cho môi trường thử nghiệm; để thực hành phải dùng endpoint lab thực sự do nhóm sở hữu. Nếu kết quả **DNS, redirect hoặc handshake** dẫn tới hostname/IP ngoài phạm vi, không tự tiếp tục bằng công cụ tự động.

### 2.2. TLS handshake có thể gửi nhiều request dù không làm nghiệp vụ

Một phép kiểm tra nhẹ có thể mở nhiều kết nối TLS, thử phiên bản giao thức hoặc lấy chuỗi chứng thư. Dù không cập nhật database, nó vẫn dùng **CPU, kết nối, rate limit và WAF quota**. Do đó cần giới hạn **số lần thử, đồng thời và khung thời gian**, đặc biệt ở các thiết bị dùng chung hoặc môi trường nhạy cảm.

Không dùng kiểm tra TLS làm lý do để chạy **port scan diện rộng, TLS renegotiation stress, chứng thư giả trên production hoặc fuzzing handshake không giới hạn**.

## 3. TLS bảo vệ những gì, và không bảo vệ những gì?

Ở mức khái niệm, một kết nối HTTPS:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client / browser
    participant S as TLS server được giao
    C->>S: ClientHello: TLS versions, cipher suites, SNI, ALPN
    S-->>C: ServerHello: thông số được chọn
    S-->>C: Chứng thư / bằng chứng xác thực server
    C->>C: Kiểm tra hostname, trust, thời hạn, policies
    C-->>S: Hoàn tất trao đổi khóa và handshake
    C->>S: HTTP request được bảo vệ bằng TLS
    S-->>C: HTTP response được bảo vệ bằng TLS
~~~

Sơ đồ lược bỏ chi tiết giữa TLS 1.2 và TLS 1.3; trong TLS 1.3, một số thông điệp handshake sau ServerHello được bảo vệ bằng khóa handshake. Trình tự thực tế phụ thuộc **TLS version, resumption, mTLS và cách client cấu hình**.

| Thuộc tính | TLS có thể cung cấp | TLS không tự cung cấp |
| --- | --- | --- |
| **Bảo mật đường truyền** | Bảo vệ nội dung request/response trên kết nối được mã hóa | Không mã hóa dữ liệu đã được giải mã ở proxy/ứng dụng hoặc log |
| **Toàn vẹn** | Phát hiện sửa đổi dữ liệu truyền trên kênh | Không xác minh logic dữ liệu hay tính đúng của API |
| **Xác thực server** | Chứng thư/khóa được client xác minh theo chính sách | Không chứng minh endpoint không có XSS, BOLA hoặc SQLi |
| **Forward secrecy** | Có thể đạt với key exchange phù hợp, đặc biệt ở TLS hiện đại | Không ngăn token bị lộ qua JS, log hoặc thiết bị nhiễm mã |
| **Client authentication** | Có thể dùng mTLS với client certificate | Không thay kiểm tra authorization trên user, tenant và đối tượng |

### 3.1. HTTPS end-to-end phải được định nghĩa theo từng chặng

Một deployment phổ biến:

~~~mermaid
flowchart LR
    A["Browser"] -->|"TLS #1"| B["CDN / edge"]
    B -->|"TLS #2 hoặc HTTP theo cấu hình"| C["Ingress / gateway"]
    C -->|"TLS #3 hoặc HTTP theo cấu hình"| D["Ứng dụng"]
    D -->|"TLS #4 nếu cấu hình"| E["DB / internal API"]
~~~

Không được kết luận “đã mã hóa end-to-end” chỉ vì browser → CDN có HTTPS. Tại mỗi điểm **TLS termination**, dữ liệu được giải mã để proxy xử lý rồi có thể được mã hóa lại ở chặng tiếp theo. Chặng sau phải được xác định bằng **kiến trúc và quyền kiểm thử riêng**.

**Không quét tự ý backend, IdP hoặc database** chỉ để chứng minh sự khác biệt; nếu chặng nội bộ không được giao quyền, ghi rõ là **out of scope** và yêu cầu người sở hữu cung cấp bằng chứng cấu hình/kiểm thử phù hợp.

## 4. Chứng thư số máy chủ: những trường cần đọc

### 4.1. Chứng thư không đơn giản là một tệp có đuôi .crt

Một chứng thư X.509 thường cung cấp:

- **Subject**: thông tin chủ thể; không nên chỉ dựa vào **Common Name (CN)** để đối chiếu hostname.
- **Subject Alternative Name (SAN)**: tập tên DNS/IP được chứng thư xác nhận; client hiện đại thường dùng SAN cho hostname validation.
- **Issuer**: đơn vị ký chứng thư.
- **Validity**: **notBefore**, **notAfter**.
- **Public key** và thuật toán chữ ký; yêu cầu chất lượng theo chính sách PKI áp dụng.
- **Key Usage / Extended Key Usage (EKU)**: mục đích sử dụng khóa/chứng thư, có thể gồm **TLS Web Server Authentication**.
- **Basic Constraints**: phân biệt CA và end-entity trong chuỗi.
- **Authority Information Access, CRL Distribution Points** nếu có: thông tin hỗ trợ lấy CA/chứng trạng thái, không bảo đảm client đã kiểm tra thu hồi.

**Private key không nằm trong chứng thư công khai.** Tuy nhiên, tệp bundle/keystore có thể chứa cả private key và secret: không tải hoặc sao chép chúng ra artifact quét. Phần lớn bài kiểm tra từ xa chỉ cần **chứng thư công khai máy chủ trình bày**.

### 4.2. Hostname verification theo SAN

Giả sử client truy cập:

~~~text
https://api.staging.example.test/
~~~

Certificate giả định có:

~~~text
Subject: CN=app.staging.example.test
SAN: DNS:app.staging.example.test, DNS:api.staging.example.test
~~~

Hostname **api.staging.example.test** phù hợp SAN theo chính sách DNS name matching. Nếu SAN chỉ có **app.staging.example.test**, việc CN tình cờ chứa chuỗi “api” không làm hostname tự động hợp lệ.

Với wildcard:

~~~text
DNS:*.staging.example.test
~~~

Wildcard ở nhãn trái nhất thường phù hợp **một nhãn con** như **app.staging.example.test**, không tự bao phủ **a.b.staging.example.test**. Hostname matching phải theo tiêu chuẩn và thư viện client áp dụng; tránh tự viết logic substring/endsWith mà không xác minh ranh giới nhãn.

Khi truy cập bằng **IP address**, chứng thư thường phải có **SAN kiểu IP Address** phù hợp; không mặc định một SAN DNS chứa chuỗi IP sẽ được xem như IP SAN hợp lệ.

### 4.3. Trust chain

Sơ đồ đơn giản:

~~~mermaid
flowchart TD
    R["Root CA trong trust store của client"] --> I["Intermediate CA"]
    I --> L["Leaf/server certificate"]
    L --> H["Tên server cần xác minh"]
~~~

Client xây dựng và xác minh một **đường chứng thực** tới trust anchor được chấp nhận, kiểm tra các thuộc tính CA, chữ ký, thời hạn, name/purpose/policy tùy thư viện. Server thường gửi **leaf và các intermediate cần thiết**; root CA có thể đã nằm trong trust store và không cần server gửi.

| Tình huống | Điều cần xác minh | Ngộ nhận thường gặp |
| --- | --- | --- |
| Thiếu intermediate | Client không xây được chain trong một số môi trường | Browser A thành công nên mọi client đều thành công |
| Root CA nội bộ | Client được cấu hình tin root theo chính sách tổ chức | Cài CA riêng vào browser test rồi khẳng định public trust |
| Self-signed leaf | Có được chủ sở hữu quản lý và client tin một cách rõ ràng không? | Self-signed luôn bị xem là sai ở mọi môi trường |
| Leaf hết hạn | notAfter đã qua theo đồng hồ kiểm thử hợp lệ | Ứng dụng vẫn phục vụ HTTP nghĩa HTTPS hợp lệ |
| Chứng thư chưa có hiệu lực | notBefore trong tương lai | Sửa đồng hồ client để che lỗi thay vì sửa chứng thư |
| Wrong SAN | Hostname kết nối không khớp SAN | Đổi tên host hoặc tắt hostname verification |
| EKU không phù hợp | Cert có phù hợp làm TLS server cert không? | Chỉ nhìn chữ ký CA và bỏ mục đích sử dụng |

**Không có một trust store duy nhất cho tất cả client.** Browser/OS, Java runtime, container image, thiết bị cũ và client tùy chỉnh có thể dùng tập CA hoặc thuật toán khác nhau. Bằng chứng phải nêu **client và trust store** đã sử dụng.

### 4.4. Thời hạn và giám sát

Chứng thư có thể tự động cấp mới qua ACME hoặc hệ thống PKI nội bộ. Nguy cơ không chỉ là **notAfter**:

1. Renewal job có thực sự chạy không?
2. Chứng thư mới có được **deploy đến đúng SNI/vhost và mọi edge** không?
3. Private key đã được giữ an toàn và quyền truy cập có phù hợp không?
4. Chain mới có tương thích tập client được hỗ trợ không?
5. Có cảnh báo khi còn quá ít thời gian trước expiry không?
6. Có rollback/renewal retry mà không đưa tệp key vào log không?

Ngưỡng cảnh báo, thời hạn phát hành tối đa, thuật toán và trust policy nên lấy từ **chính sách hiện hành** của tổ chức/CA, không hardcode một giá trị được cho là áp dụng cho mọi PKI.

## 5. TLS version và cipher suite: thương lượng, không chỉ cấu hình

### 5.1. Phiên bản TLS

**TLS 1.3** và **TLS 1.2** là các phiên bản hiện đại thường gặp khi kiểm thử các ứng dụng web. **SSLv2/SSLv3, TLS 1.0 và TLS 1.1** đã lỗi thời và nhìn chung không nên bật cho các endpoint web hiện đại. Tuy nhiên, tiêu chuẩn chấp nhận chính xác cho một hệ thống phải lấy từ **chính sách bảo mật/tuân thủ và danh sách client được hỗ trợ**.

| Phiên bản | Hướng đánh giá | Ghi chú |
| --- | --- | --- |
| SSLv2 / SSLv3 | Không dùng | Giao thức cũ không phù hợp bảo mật hiện đại |
| TLS 1.0 / 1.1 | Phải xem là cấu hình legacy cần loại bỏ theo policy hiện đại | Có thể bị tắt ở library/client trước khi request tới server |
| TLS 1.2 | Được đánh giá khi có cipher/key exchange mạnh và cấu hình phù hợp | Có nhiều lựa chọn cipher, không phải mọi lựa chọn đều tương đương |
| TLS 1.3 | Ưu tiên nếu platform và client hỗ trợ | Cơ chế cipher suite và key exchange khác TLS 1.2 |

Không được kết luận server **không hỗ trợ TLS 1.0** chỉ vì một client hiện đại từ chối khởi tạo TLS 1.0. Để chứng minh negative version, công cụ phải **thực sự có khả năng đề nghị phiên bản đó**; nếu thư viện đã loại bỏ, ghi **cannot test/unsupported client**.

### 5.2. Cipher suite và key exchange

Một kết nối TLS 1.2 có thể chọn suite dựa trên:

- Thuật toán trao đổi khóa và khả năng đạt **forward secrecy** (ví dụ ECDHE).
- Thuật toán xác thực/chữ ký phù hợp với chứng thư.
- Mã hóa và bảo vệ toàn vẹn, ưu tiên lựa chọn hiện đại như **AEAD**.
- Chính sách server/client, cấu hình nhóm và các hạn chế tương thích.

Trong **TLS 1.3**, cipher suite chủ yếu chỉ định thuật toán bảo vệ bản ghi (ví dụ AEAD và hash liên quan); **key exchange groups và signature algorithms** được thương lượng qua các extension riêng. Vì vậy không thể dùng nguyên logic đọc tên cipher suite của TLS 1.2 để kết luận mọi thuộc tính của TLS 1.3.

Các suite cũ có **RC4, 3DES, NULL/EXPORT** hoặc key exchange không đáp ứng chính sách hiện đại không nên được chấp nhận trên endpoint mới; cần xác minh cụ thể khả năng thương lượng, không chỉ xuất hiện trong tệp cấu hình chưa được deploy.

### 5.3. Kiểm tra handshake và kết luận

~~~text
Observed:
  Client lab thương lượng thành công TLS 1.3 với server SNI app.staging.example.test.

Supported inference:
  End point này hỗ trợ TLS 1.3 trong điều kiện client, IP, port và thời điểm đo.

Not proven:
  Mọi phiên bản cũ đã bị từ chối.
  Mọi edge/CDN node đều giống nhau.
  Mọi backend hop đều dùng TLS.
  Chứng thư hợp lệ với mọi trust store.
~~~

Một phép đo TLS là **ảnh chụp của một đường kết nối cụ thể**, không phải chứng nhận toàn bộ hệ thống.

## 6. SNI, DNS, ALPN và nhiều đầu cuối

### 6.1. Server Name Indication (SNI)

**SNI** cho phép client thông báo tên máy chủ mong muốn trong handshake để server dùng đúng virtual host và chứng thư tương ứng. Khi hai hostname chia sẻ một IP, kết nối **không gửi SNI** có thể nhận **default certificate** khác.

Ví dụ:

~~~text
app.staging.example.test  -> 198.51.100.15
api.staging.example.test  -> 198.51.100.15

Cùng IP, nhưng có thể:
  SNI=app.staging.example.test -> cert SAN cho app
  SNI=api.staging.example.test -> cert SAN cho api
  Không SNI -> default cert khác
~~~

IP **198.51.100.15** thuộc dải tài liệu minh họa; không là một chỉ định quét. Dữ liệu DNS, SNI, host HTTP và endpoint thực tế có thể khác nhau. Khi test một hostname được giao, hãy **gửi SNI đúng** và kiểm tra **hostname đúng**; không tự quét các vhost còn lại vì chúng cùng IP.

### 6.2. ALPN và HTTP/2

**ALPN (Application-Layer Protocol Negotiation)** cho phép client và server chọn giao thức ứng dụng như **h2** hoặc **http/1.1** trên TLS. Một endpoint có thể dùng TLS 1.3 + HTTP/1.1, hoặc TLS 1.2 + HTTP/2 tùy cấu hình và chính sách.

Không nhầm “HTTP/2 đã bật” với “TLS hoàn toàn an toàn”, cũng không suy “TLS 1.3” đồng nghĩa h2. Với **HTTP/3/QUIC**, mô hình transport khác TCP/TLS thông thường và cần công cụ/authorization phù hợp; **OpenSSL s_client cho TCP 443 không tự kiểm tra đầy đủ endpoint QUIC/HTTP/3**.

### 6.3. Nhiều edge hoặc nhiều địa chỉ

DNS có thể trả nhiều **IPv4/IPv6**, load balancer/CDN có nhiều edge và chứng thư được triển khai theo đợt. Nếu chính sách cho phép kiểm tra nhiều địa chỉ của **cùng hostname**, cần giữ SNI/HTTP hostname đúng, đo nhẹ và ghi:

- **Hostname và cổng đã cấp phép**, timestamp.
- **IP/address family** được dùng; không tự suy địa chỉ nào thuộc owner.
- **Certificate fingerprint/serial**, SAN, notAfter, issuer/chain.
- **TLS version/cipher/ALPN** được thương lượng.
- **Client/tool/trust store**, proxy có/không.
- **Kết quả nhất quán hay chênh lệch giữa các edge**.

Không tự tạo một vòng quét toàn bộ CIDR hoặc “vhost brute force” để tìm chứng thư khác.

## 7. HTTPS redirect, HSTS, cookie và mixed content

### 7.1. Redirect HTTP sang HTTPS

Một ứng dụng có thể phục vụ:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://app.staging.example.test/account
~~~

Đây là ví dụ chuyển hướng từ HTTP sang HTTPS ở một URL lab có chính sách như vậy. Đánh giá cần xem:

1. Request ban đầu đi qua HTTP có được **redirect đúng scheme/host/path** không?
2. Ứng dụng có **trả dữ liệu nhạy cảm, thiết lập cookie phiên hoặc xử lý tác vụ** trước redirect không?
3. Các endpoint API/callback/bản sao host có hành vi nhất quán không?
4. Gateway tạo absolute URL từ **Host/Forwarded/X-Forwarded-Proto** có kiểm soát trusted proxy không?
5. Có tạo redirect loop hoặc đưa tới host ngoài scope do cấu hình sai không?

**Không mặc định mọi HTTP endpoint phải trả cùng một status**. Có hệ thống chỉ đóng cổng HTTP, có hệ thống redirect, có hệ thống dùng host chỉ HTTPS; tiêu chí phải theo chính sách công bố. Đối với request ghi, không tự phát POST thật chỉ để kiểm tra 307/308 vì những status đó có semantics giữ method/body khi client follow.

### 7.2. HSTS không thay thế TLS hợp lệ

**HTTP Strict Transport Security (HSTS)** được báo bằng response header trên kết nối HTTPS đáng tin cậy, ví dụ:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

Các thành phần cần hiểu:

- **max-age**: thời gian trình duyệt nhớ chính sách.
- **includeSubDomains**: mở rộng phạm vi áp dụng cho subdomain theo semantics HSTS.
- **preload**: một yêu cầu/chỉ thị liên quan cơ chế preload của trình duyệt, **không có nghĩa host tự động được đưa vào preload list**.

Chọn HSTS duration và phạm vi phải do **owner tên miền** phê duyệt. Bật **includeSubDomains** không kiểm tra có thể khiến những subdomain còn dùng HTTP hoặc chưa có chứng thư phù hợp trở nên khó truy cập. HSTS **không chữa chứng thư hết hạn/sai SAN**, và một scanner không nên thay đổi policy toàn domain trong bài test.

**Lưu ý:** HSTS gửi qua HTTP không tạo ra bảo đảm tin cậy tương đương header trên HTTPS; trình duyệt có quy tắc xử lý và preload riêng. Kiểm tra trong browser/profile lab nếu cần xác minh behavior.

### 7.3. Cookie Secure và dữ liệu phiên

Ví dụ:

~~~http
Set-Cookie: session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- **Secure** yêu cầu user agent gửi cookie qua kênh bảo mật theo quy tắc tương ứng; nó không mã hóa nội dung cookie ở nơi lưu trữ.
- **HttpOnly** hạn chế truy cập bằng JavaScript trong các browser phù hợp; không ngăn mọi kiểu XSS hoặc server-side leak.
- **SameSite** điều khiển một số tình huống cookie được gửi trong ngữ cảnh cross-site; không thay thế toàn bộ CSRF protection.
- **Domain/Path/Expires/Max-Age** cần xem cùng với scope, session rotation và logout.

Không kết luận “session đã bảo mật” chỉ từ cookie flags: còn phải xem TLS, session validation, CSRF, authn/authz và rủi ro token bị ghi vào URL/log.

### 7.4. Mixed content

Một trang HTTPS có thể tải dữ liệu, script, CSS, ảnh, iframe hoặc kết nối API từ một URL HTTP. Browser hiện đại có quy tắc **block hoặc upgrade** một số loại mixed content, nhưng hành vi khác nhau theo resource/client. Để kiểm tra:

1. Quan sát **Network/Console** trong browser lab.
2. Xác định URL tải tài nguyên, loại tài nguyên và nguồn tạo URL.
3. Phân biệt **một link HTTP chỉ hiển thị** với **resource thật sự được tải**.
4. Kiểm tra **không để tài nguyên chủ chốt đi qua kênh không bảo mật**, theo policy.
5. Không gửi credential hay theo redirect sang host ngoài quyền.

**CSP upgrade-insecure-requests** có thể giúp browser nâng cấp một số URL nhưng **không sửa cấu hình backend** hoặc đảm bảo URL đích có chứng thư hợp lệ. Tránh dùng nó để che lỗi HTTP asset mà không có kế hoạch khắc phục.

## 8. mTLS: xác thực hai chiều khác HTTPS thông thường

Với **mutual TLS (mTLS)**, server không chỉ trình bày chứng thư của mình; nó cũng yêu cầu/kiểm tra **chứng thư client** theo trust/purpose/policy. mTLS thường dùng trong **service-to-service, quản trị hoặc những API đòi xác thực client mạnh**.

~~~mermaid
sequenceDiagram
    participant C as Service client lab
    participant S as mTLS API lab
    C->>S: ClientHello/SNI
    S-->>C: Server certificate + CertificateRequest
    C->>C: Verify server cert/hostname
    C->>S: Client certificate + proof possession
    S->>S: Verify client cert, chain, identity mapping
    S-->>C: TLS established
    C->>S: API request
    S->>S: Authorization theo action/object
    S-->>C: Response theo policy
~~~

### 8.1. Ma trận kiểm tra mTLS trong lab

| Ca | Chứng thư client | Kỳ vọng |
| --- | --- | --- |
| M1 | Chứng thư test hợp lệ, đúng client identity | Handshake thành công; API vẫn kiểm tra quyền |
| M2 | Không có cert khi server yêu cầu mTLS | TLS handshake hoặc request bị từ chối theo kiến trúc |
| M3 | Cert thuộc test CA không tin cậy | Bị từ chối khi xác thực chứng thư client |
| M4 | Cert hết hạn | Bị từ chối theo policy |
| M5 | Cert hợp lệ nhưng client không có quyền operation | Không được thực hiện hành động |
| M6 | Cert đã bị thu hồi theo cơ chế được triển khai | Hành vi phù hợp chính sách thu hồi và thời gian hội tụ |

**Chứng thư mTLS không tự tương đương quyền quản trị.** Server có thể dùng identity từ certificate để map workload, nhưng vẫn cần **authorization** tại API; không tin **X-Client-Cert** do caller tự gắn nếu proxy không bảo đảm nguồn và integrity của header đó.

Không chia sẻ **client private key** qua report, chat, code repository hoặc artifact. Nếu cần thử mTLS, dùng **test client certificate/key trong vault**, do owner phê duyệt, không dùng cert production.

## 9. Thu hồi chứng thư, OCSP/CRL và giới hạn đo từ xa

Một chứng thư có thể chưa hết hạn nhưng đã bị **thu hồi**. Các cơ chế và mô hình kiểm tra bao gồm **CRL**, **OCSP**, hoặc **OCSP stapling** tùy hệ sinh thái và chính sách. Tuy nhiên:

- Không phải mọi client đều có cùng **revocation checking policy**, online/offline behavior hoặc fail-open/fail-closed.
- Việc server **có hay không gửi stapled OCSP response** trong một lần handshake không tự chứng minh tất cả client sẽ chấp nhận/từ chối cert như nhau.
- **Certificate Transparency (CT)** và SCT có vai trò riêng trong một số môi trường chứng thư web công khai; chúng không thay thế signature/hostname/chain validation.
- Chứng thư private PKI có thể dùng cơ chế quản trị khác với public CA.

Một phép đo đúng phải ghi **revocation policy của client** và giới hạn quan sát. Không tự gắn mức “revocation bypass” chỉ vì lệnh thử không hiện OCSP stapling, hoặc “revocation tốt” vì leaf chưa hết hạn.

## 10. Đo TLS trực tiếp bằng OpenSSL

### 10.1. Điều kiện và an toàn

Các lệnh dưới đây là **ví dụ dùng cho hostname staging do nhóm sở hữu**. Chỉ chạy khi đã thay hostname bằng **đích được cấp quyền**, chứng minh DNS/port thuộc scope và công cụ OpenSSL hỗ trợ tùy chọn tương ứng. Các phiên bản OpenSSL có thể khác cách hiển thị lỗi, cấu hình TLS được hỗ trợ và trust store.

Không dùng lệnh như một vòng scan trên host lạ. Tránh bỏ bước xác minh server chỉ vì muốn lấy được phản hồi.

### 10.2. Xem handshake và kiểm tra hostname

~~~bash
openssl s_client \
  -connect app.staging.example.test:443 \
  -servername app.staging.example.test \
  -verify_hostname app.staging.example.test \
  -verify_return_error \
  -showcerts
~~~

**Điểm cần xem trong kết quả** (tên trường có thể khác theo bản OpenSSL):

| Kết quả | Ý nghĩa | Cần ghi thêm |
| --- | --- | --- |
| Protocol = TLSv1.3 | Kết nối này đã thương lượng TLS 1.3 | Client build, IP, SNI, thời điểm |
| Cipher = ... | Cipher suite của handshake này | Không suy toàn bộ danh sách được hỗ trợ |
| Peer certificate | Leaf server gửi | Subject/SAN, issuer, validity |
| Certificate chain | Server trình bày leaf/intermediates | Không mặc định root phải được gửi |
| Verify return code: 0 (ok) | Xác minh chain/hostname theo tùy chọn và trust store của OpenSSL đã đạt | Không đồng nghĩa mọi client/trust store đều đạt |
| Verify error | Có vấn đề trong điều kiện kiểm thử | Phân biệt CA thiếu, hostname, thời gian, trust store |

**Quan trọng:** lệnh phải có cả **-servername** (SNI) và **-verify_hostname** khi kiểm tra tên miền. Một kết nối thành công bằng lệnh chỉ có **-connect** có thể không kiểm tra hostname theo mong đợi. Với CA nội bộ được phê duyệt, có thể cần cấu hình trust store/CA file riêng **chỉ cho test client**; không dùng tùy chọn bỏ kiểm tra để tuyên bố PASS.

Lệnh ở trên tương thích với shell dạng POSIX khi dùng dấu nối dòng **\**. Trên Windows PowerShell, gõ cùng lệnh trên **một dòng** hoặc dùng cú pháp nối dòng phù hợp của PowerShell; kết thúc tương tác khi OpenSSL chờ nhập dữ liệu. Không chạy công cụ nếu máy không có OpenSSL đã được tổ chức cho phép.

### 10.3. Kiểm tra TLS version cụ thể

~~~bash
openssl s_client \
  -connect app.staging.example.test:443 \
  -servername app.staging.example.test \
  -verify_hostname app.staging.example.test \
  -verify_return_error \
  -tls1_3
~~~

~~~bash
openssl s_client \
  -connect app.staging.example.test:443 \
  -servername app.staging.example.test \
  -verify_hostname app.staging.example.test \
  -verify_return_error \
  -tls1_2
~~~

Nếu test TLS 1.3 thành công, ghi “endpoint hỗ trợ TLS 1.3” trong **điều kiện đã thử**. Nếu thử phiên bản cũ mà thất bại, phải phân biệt:

- Client library không còn hỗ trợ phiên bản ấy.
- Cipher/security level của client chặn handshake.
- Server thật sự từ chối phiên bản.
- SNI/IP/host hoặc network thiết lập sai.

Một phép thử âm **không có đối chứng client capability** không đủ chứng minh server đã tắt protocol cũ. Không thay thế bằng cách hạ policy bảo mật trên máy dùng chung/production để chạy test.

### 10.4. Kiểm tra một chứng thư PEM từ môi trường test

Nếu chủ hệ thống cung cấp **bản sao chứng thư leaf công khai** (không chứa private key):

~~~bash
openssl x509 -in lab-server-cert.pem -noout -subject -issuer -dates
openssl x509 -in lab-server-cert.pem -noout -ext subjectAltName
openssl x509 -in lab-server-cert.pem -noout -checkend 2592000
~~~

Lệnh **-checkend 2592000** kiểm tra chứng thư có hết hiệu lực trong khoảng **30 ngày** từ thời điểm máy chạy hay không. **Nó chỉ xét chứng thư trong tệp và thời hạn**, không xác minh hostname, chain, revocation hoặc liệu máy chủ hiện đã deploy đúng chứng thư ấy. Không tự suy đây là ngưỡng bắt buộc của tổ chức; thay bằng policy thực.

Với file PEM nhiều chứng thư, cần biết lệnh đang đọc **chứng thư nào**, tránh kiểm tra nhầm intermediate thay vì leaf.

## 11. Quan sát HTTPS bằng curl và trình duyệt

### 11.1. Kiểm tra HTTP response với curl

Một phép thử đọc trên endpoint **được chủ hệ thống xác nhận là không gây side effect**:

~~~bash
curl --verbose \
  --max-time 10 \
  --url "https://app.staging.example.test/health/ready"
~~~

**Không thêm -k/--insecure** để “cho test xanh”: tùy chọn đó có thể bỏ qua xác minh chứng thư TLS và khiến lỗi cần phát hiện bị che khuất. Cũng không tự dùng **--location/-L** khi chưa kiểm tra host redirect cuối và phạm vi. Dù URL có tên “health”, vẫn cần owner xác nhận nó phù hợp để gọi.

Những thứ nên quan sát:

- Kết nối TLS thành công theo **trust store của curl build** hay không.
- Hostname và chứng thư có được kiểm tra không.
- TLS version, cipher và ALPN nếu build/backend cung cấp thông tin ở chế độ verbose.
- HTTP status và header **Strict-Transport-Security**, **Location**, **Set-Cookie** nếu nằm trong scope.
- Có redirect sang host ngoài danh sách được giao hay không.
- Kết quả ứng dụng theo role/phiên, để không nhầm response lỗi 401 với lỗi handshake TLS.

### 11.2. Ghi rõ client TLS backend

Trên Windows, **curl** có thể dùng **Schannel** hoặc backend khác tùy build; trên Linux có thể dùng OpenSSL hoặc thư viện khác. Hai client có thể dùng **trust store khác nhau** và cho kết quả khác nhau với chứng thư nội bộ. Khi thấy “certificate verify failed”, cần kiểm tra:

1. Server đã trình bày đúng certificate và intermediate chưa?
2. Client có trust anchor tương ứng không?
3. Hostname/SNI có khớp không?
4. Client clock và policy thuật toán có phù hợp không?
5. Có proxy doanh nghiệp đang chặn và thay chứng thư không?

**Không tự kết luận lỗi của server** nếu chỉ một máy test thiếu CA nội bộ đã được phê duyệt. Ngược lại, việc một máy đã cài CA riêng chấp nhận chứng thư không chứng minh chứng thư được mọi browser công khai tin.

### 11.3. Ép phiên bản TLS trong test lab

Một số bản curl hỗ trợ:

~~~bash
curl --verbose \
  --tlsv1.2 --tls-max 1.2 \
  --max-time 10 \
  "https://app.staging.example.test/health/ready"
~~~

~~~bash
curl --verbose \
  --tlsv1.3 --tls-max 1.3 \
  --max-time 10 \
  "https://app.staging.example.test/health/ready"
~~~

**--tlsv1.2** biểu thị mức TLS tối thiểu trong nhiều bản curl, nên thêm **--tls-max 1.2** khi cần chỉ thử TLS 1.2. Cách hỗ trợ các option phụ thuộc **phiên bản curl và TLS backend**. Nếu client từ chối vì không hỗ trợ option, không ghi server FAIL; phân loại **test setup/unsupported client**.

### 11.4. Browser là công cụ bổ sung

Trong browser lab có profile tách biệt:

- Xem **Security panel** và chứng thư của **hostname hiện tại**.
- Kiểm tra request/response thực tế, **HSTS**, mixed content và redirect chain.
- Thử hành vi khi một resource HTTP bị block/upgrade, chỉ trên tài nguyên lab đã cấp quyền.
- Ghi browser version, trust store, proxy configuration và việc có CA thử được cài riêng không.
- Không import **private key** hay root CA lạ từ bên thứ ba để “chữa” lỗi chứng thư.

Browser được định cấu hình đi qua proxy bảo mật có thể thấy **chứng thư của proxy**, không phải trực tiếp chứng thư origin. Phải phân biệt trước khi chốt finding.

## 12. Điểm rất dễ nhầm: HTTPS qua OWASP ZAP

ZAP thường vận hành như **HTTP(S) intercepting proxy** trong kịch bản DAST. Để xem nội dung HTTPS, một browser test có thể được cấu hình **tin CA thử do ZAP quản lý**; lúc đó browser kết nối TLS đến proxy và proxy kết nối TLS đến website theo cơ chế riêng.

~~~mermaid
flowchart LR
    B["Browser lab"] -->|"TLS đến ZAP: chứng thư do ZAP tạo"| Z["OWASP ZAP"]
    Z -->|"TLS đến app origin"| O["Application / edge"]
    O --> A["HTTP app"]
~~~

**Hệ quả quan trọng:**

1. Chứng thư mà **browser nhìn thấy khi đi qua ZAP** có thể là chứng thư động của ZAP, **không phải leaf certificate do origin trình bày**.
2. Nếu client đã tin CA của ZAP, việc browser hiển thị HTTPS “ổn” không chứng minh origin certificate hợp lệ theo trust store bình thường.
3. ZAP có thể ghi các **header HTTPS, HSTS, cookie, redirect, mixed content và API behavior**, nhưng không nên dùng riêng browser-through-ZAP để kết luận **SAN/issuer/chain/cipher gốc**.
4. Kết quả từ **OpenSSL/curl chạy trực tiếp, không qua proxy đánh chặn**, cần được so với kết quả DAST theo build, hostname và thời điểm.
5. Khi môi trường cố ý dùng TLS interception, phải ghi **mô hình tin cậy của proxy**; không đem ZAP root CA vào máy dùng chung hoặc production.

### 12.1. Phân chia việc kiểm tra cho đúng công cụ

| Việc cần làm | Công cụ phù hợp | Bằng chứng |
| --- | --- | --- |
| Xem chứng thư origin, chain, hostname | OpenSSL/curl trực tiếp, client trust phù hợp | Cert/SAN/verify result/SNI |
| Kiểm tra HTTPS redirect/HSTS | curl trực tiếp, browser lab, ZAP HTTP history | Location/HSTS header và route |
| Xem cookie Secure, SameSite | ZAP/proxy hoặc browser DevTools | Set-Cookie đã che giá trị |
| Tìm mixed content | Browser Network/Console, source review | URL resource và behavior |
| Tìm client bỏ hostname verification | Semgrep/CodeQL/source review | Code path và config |
| Đánh giá nhiều edge | Các kết nối trực tiếp có quyền, inventory IP/SNI | So config theo edge |
| Chứng minh TLS ở ingress → backend | Cấu hình/telemetry do platform owner cung cấp, test riêng nếu có quyền | TLS mode và identity theo hop |
| Đánh giá HSTS ở browser | Browser test profile có kiểm soát | Policy thực và giới hạn |

**Passive scan của ZAP không xác minh toàn bộ chứng thư origin** chỉ vì nó đã xem response HTTPS. **Active scan** tập trung nhiều vào hành vi ứng dụng và có thể tạo request biến thể; không bật active scan để “test TLS” nếu không có kế hoạch và scope.

## 13. Kiểm tra TLS bên trong hệ thống: ranh giới giao trách nhiệm

### 13.1. CDN/ingress và origin

Một website có thể có chứng thư HTTPS đúng tại **CDN** nhưng lại kết nối **CDN → origin** bằng HTTP, bằng TLS mà không verify hostname, hoặc với chứng thư private PKI không được cấu hình đúng. Các trạng thái có thể xảy ra:

| Chặng | Câu hỏi | Owner thường gặp |
| --- | --- | --- |
| Browser → CDN | Chứng thư public, SAN, chain, TLS versions? | CDN/platform |
| CDN → origin | Có TLS? CDN có verify origin identity? | Platform/infra |
| Gateway → app | Có mã hóa nội bộ theo chính sách không? | Platform/app |
| App → DB | Client JDBC/driver có TLS và verify CA/host? | App/data |
| App → outbound API | HTTP client có verify chứng thư và giới hạn destination? | App/integration |

Quyền kiểm thử browser-facing endpoint **không đồng nghĩa quyền truy cập từng origin hop**. Với chặng chưa được giao, xin **config attestation/test report** từ owner và ghi **not directly tested**, không tự dò IP origin hoặc bypass CDN.

### 13.2. Những biểu hiện thường gặp

- **TLS termination ở ingress, app thấy HTTP:** nếu tin trực tiếp X-Forwarded-Proto do user gửi thay vì trusted proxy, ứng dụng có thể dựng link hoặc cookie sai.
- **Backend HTTP dù frontend HTTPS:** tính phù hợp phụ thuộc threat model và ranh giới mạng; không tự gắn severity mà chưa biết policy.
- **Upstream TLS nhưng verify bị tắt:** bảo vệ chống nghe lén có thể vẫn tồn tại ở mức mã hóa, nhưng **xác thực server bị suy yếu**.
- **Proxy re-encryption:** mỗi chặng có handshake/chứng thư riêng; kiểm tra ở frontend không đo được chứng thư upstream.
- **SNI khác origin hostname:** proxy dùng IP/alias khiến certificate verification thất bại hoặc bị vô hiệu hóa.
- **Private CA nội bộ:** hợp lệ khi được quản trị đúng, nhưng cần trust store dành riêng client hợp lệ thay vì tắt xác minh.

### 13.3. Ví dụ mô tả cấu hình, không phải lệnh triển khai

~~~yaml
# Inventory khái niệm; KHÔNG phải cấu hình Kubernetes/CDN thực thi.
edge:
  public_hostname: app.staging.example.test
  tls_termination: enabled
  hsts_policy_owner: web-platform-team
upstream:
  scheme: https
  expected_server_name: app-origin.staging.example.test
  certificate_trust: approved-private-ca
  verify_hostname: true
database:
  tls_policy: required-by-application-owner
  trust_bundle: approved-internal-trust
network:
  allow_test_access_only_to_assigned_endpoints: true
~~~

Một file mô tả chính sách không tự bật verify. Cần kiểm tra **config đã deploy, behavior thực tế và provenance của secret/cert**.

## 14. Mã ứng dụng: không tắt TLS verification cho tiện

### 14.1. Python HTTP client

Ví dụ cấu hình đáng review:

~~~python
import requests

# Mã minh họa KHÔNG an toàn: bỏ kiểm tra chứng thư.
response = requests.get(
    "https://api.staging.example.test/health/ready",
    verify=False,
    timeout=5,
)
~~~

Trong requests, **verify=False** tắt xác minh chứng thư máy chủ; đây không phải cách đúng để xử lý private CA hoặc chứng thư lỗi. Cách dùng phù hợp hơn trong test lab với CA được phê duyệt:

~~~python
import requests

response = requests.get(
    "https://api.staging.example.test/health/ready",
    verify="/path/to/approved-lab-ca-bundle.pem",
    timeout=5,
    allow_redirects=False,
)
response.raise_for_status()
~~~

**Lưu ý:** đường dẫn trust bundle chỉ là ví dụ; hệ thống phải bảo đảm file CA nằm trong nguồn đáng tin, có quyền truy cập phù hợp. Không tải tệp CA từ một URL chưa xác minh để giải quyết lỗi ngay trong pipeline. Mẫu code chỉ chạy khi host/endpoint được cấp phép và tồn tại.

### 14.2. Java/Spring và thư viện HTTP

Những cấu hình cần review:

- **TrustManager** chấp nhận mọi certificate hoặc không kiểm tra chain.
- **HostnameVerifier** luôn trả true.
- HTTP client cấu hình **NoopHostnameVerifier** hoặc SSL context tin tất cả nguồn.
- Keystore/truststore được load từ đường dẫn hoặc secret không kiểm soát.
- Config profile test có **insecure TLS option** vô tình đi vào production.
- Tham số **server.ssl.enabled**, key store và forwarded headers trong Spring/ingress; verify cần xem chặng thật.
- JDBC, Kafka, gRPC hoặc WebClient/RestTemplate HTTP client có trust policy khác nhau.

Một **certificate pinning** hoặc trust store tùy chỉnh phải có chiến lược **key rotation**; pinning sai/không cập nhật có thể gây outage. Không tự thêm pinning vào mọi ứng dụng như một quy tắc chung nếu không có thiết kế và owner.

### 14.3. CORS/CSP và HSTS không phải cùng lớp

Không nhầm:

- **TLS certificate validation** xác nhận đầu cuối truyền thông theo chính sách tin cậy.
- **CORS** điều khiển browser có được đọc response cross-origin theo chính sách không.
- **CSP** hạn chế các nguồn/script/resource mà browser có thể sử dụng.
- **HSTS** yêu cầu browser ưu tiên HTTPS cho host thuộc chính sách.
- **Authorization** xác định user/client có được truy cập API/data không.

Không một thành phần nào trong danh sách thay thế toàn bộ các thành phần còn lại.

## 15. Semgrep và CodeQL để tìm chống mẫu TLS

### 15.1. Rule Semgrep minh họa cho Python requests

~~~yaml
rules:
  - id: training.python.requests-verify-disabled
    languages: [python]
    severity: WARNING
    message: "Review requests with disabled TLS certificate verification"
    pattern-either:
      - pattern: requests.get(..., verify=False, ...)
      - pattern: requests.post(..., verify=False, ...)
      - pattern: requests.request(..., verify=False, ...)
~~~

Đây là **rule review giản lược**; có thể bỏ qua các alias, session object, wrappers, request methods khác hoặc tham số verify được truyền gián tiếp, và có thể tạo finding ở mã test mock được cô lập. Trước khi dùng làm gate, kiểm tra **Semgrep version, cú pháp pattern, positive/negative fixtures, file skipped và scope**.

Một rule chỉ tìm literal **verify=False** không phát hiện được **custom TrustManager** ở Java hoặc **client wrapper** tắt xác minh theo biến config. Khi cần, bổ sung rule/code review phù hợp stack và các đường thực thi production.

### 15.2. CodeQL và security configuration

CodeQL có thể phát hiện một số kiểu **disabled certificate validation, permissive hostname verification hoặc insecure TLS usage** tùy ngôn ngữ, query pack và phiên bản. Với mỗi finding:

1. Mở chính xác **source line/call path** đã được cảnh báo.
2. Kiểm tra code có chạy trong **production/staging build** hay chỉ trong test mock.
3. Xác định client dùng cho **HTTPS, JDBC, gRPC, Kafka, outbound API** nào.
4. Xem **condition/feature flag** có thể bật insecure path trong runtime không.
5. Xem nguồn tin cậy: CA bundle, truststore, issuer/certificate policy.
6. Kiểm tra behavior bằng integration test tới **test server hợp lệ** và **test server có certificate không phù hợp**, chỉ trong lab.
7. Phân loại **confirmed/needs verification/false positive** dựa trên ngữ cảnh, không chỉ severity mặc định.

**Một phát hiện SAST không tự chứng minh server TLS đang lộ trên mạng.** Ngược lại, kết nối từ browser thành công không tự loại trừ lỗi **outbound client đã tắt verify** trong mã.

### 15.3. Chiến lược kiểm thử rule

| Fixture | Kỳ vọng |
| --- | --- |
| Python requests gọi HTTPS với verify mặc định | Không báo disabled verification theo rule trực tiếp |
| Python requests với verify=False | Rule review cảnh báo |
| Custom wrapper nhận một tham số insecure | Cần kiểm thử rule/custom model riêng |
| Java NoopHostnameVerifier | Cần rule/query Java tương ứng |
| Test-only mock trust manager không deploy | Triaging theo môi trường, không bỏ qua mà thiếu bằng chứng |

Không dùng việc “tắt rule khiến report sạch” như phương pháp khắc phục. Một **false positive** phải có lý do kiểm chứng, owner và quy trình suppression phù hợp.

## 16. Ma trận DAST/TLS: test nào chứng minh điều gì?

| Mã | Mục tiêu | Positive control | Negative/test case | Kết luận hợp lệ |
| --- | --- | --- | --- | --- |
| C1 | Hostname | Đúng SNI/hostname được giao | Hostname lab không nằm SAN, nếu có endpoint test | Client từ chối sai tên theo trust policy |
| C2 | Chain trust | Cert hợp lệ với CA test được tin | Cert test chain không tin cậy | Client verify chain đúng |
| C3 | Thời hạn | Cert hiện tại còn hiệu lực | Cert lab hết hạn hoặc chưa có hiệu lực | Client từ chối theo policy |
| T1 | TLS 1.3 | Handshake TLS 1.3 thành công | Không cần gửi exploit | Endpoint hỗ trợ TLS 1.3 trong điều kiện thử |
| T2 | TLS 1.2 | Handshake với cấu hình mạnh được chấp nhận | Suite legacy bị từ chối nếu client đủ khả năng thử | Hỗ trợ/giới hạn theo evidence |
| T3 | Protocol legacy | Client test **có hỗ trợ** đề nghị TLS cũ | Endpoint từ chối | Giao thức cũ không được thương lượng trong phép thử |
| S1 | SNI vhost | Đúng SNI nhận đúng cert | Không SNI khi owner cho phép thử | Phân biệt default vhost với hostname thực |
| H1 | HTTPS redirect | Route HTTP thử được chuyển theo policy | Không trả nhạy cảm trước redirect | HTTPS enforcement được quan sát |
| H2 | HSTS | Header đúng trên HTTPS | Thiếu hoặc includeSubDomains sai chính sách | Header phù hợp/cần sửa theo policy |
| H3 | Cookie Secure | Set-Cookie đúng trên route có phiên | Cookie session thiếu Secure khi cần | Cookie flags được kiểm chứng |
| M1 | Mixed content | Trang chỉ tải tài nguyên an toàn | Resource HTTP được tải ngoài policy | Browser behavior và nguồn cần sửa |
| MT1 | mTLS | Cert client lab hợp lệ | Thiếu/sai cert test | Server kiểm tra mTLS theo chính sách |
| U1 | Backend TLS | Config chặng sau có verify CA/host | Test sai cert trên mock upstream | Upstream verification không bị bỏ qua |

**Cẩn trọng:** một số negative tests (expired cert, wrong SAN, mTLS unknown CA) đòi **test server riêng do nhóm sở hữu**, không thể hoặc không nên áp dụng lên endpoint production. Nếu không có hạ tầng, dùng **integration fixture** và ghi **chưa kiểm thử thực tế**.

### 16.1. Phân loại kết quả

| Kết quả | Ý nghĩa |
| --- | --- |
| **PASS** | Điều kiện và bằng chứng của ca đã kiểm tra phù hợp chính sách |
| **FAIL** | Chứng minh cấu hình/hành vi vi phạm một yêu cầu đã xác định |
| **NEEDS_TRIAGE** | Có dấu hiệu nhưng chưa cô lập nguyên nhân hoặc thiếu đối chứng |
| **BLOCKED** | Không có quyền/trust store/test CA/host để kiểm tra |
| **TEST_SETUP_FAIL** | Lỗi máy client, DNS, proxy, đồng hồ, công cụ |
| **PARTIAL_COVERAGE** | Chỉ một số host/edge/protocol/hop được kiểm tra |
| **OUT_OF_SCOPE** | Không được phép kết nối hoặc không thuộc mục tiêu |

Không biến **BLOCKED/TEST_SETUP_FAIL/PARTIAL** thành **PASS** chỉ vì công cụ không in ra lỗi bảo mật.

## 17. Triage các finding TLS: phân biệt server, client và proxy

### 17.1. Tình huống certificate verify failed

Giả sử:

~~~text
curl tới https://app.staging.example.test/ lỗi verify.
Browser trên máy A lại vào được.
OpenSSL từ runner B báo thiếu intermediate.
~~~

Đừng kết luận ngay một phía đúng/sai. Kiểm tra:

1. **Cùng hostname, SNI, port, IP, thời điểm** hay không?
2. Browser có đang dùng **proxy TLS interception** hoặc trust store riêng?
3. Server có gửi **intermediate đủ** không?
4. Có khác biệt giữa **IPv4 và IPv6**, edge CDN hoặc deployment?
5. Client B có CA phù hợp và thời gian chính xác không?
6. Có chính sách thuật toán/CA khác giữa các client?
7. Lỗi có tái hiện với **client trust store chuẩn đã định nghĩa** không?

Nếu mọi đường hợp lệ chỉ sai ở một runner thiếu CA nội bộ được phê duyệt, đó có thể là **test setup**. Nếu đúng hostname nhưng server gửi sai leaf hoặc thiếu intermediate cần thiết cho client được hỗ trợ, đó có thể là **configuration finding**.

### 17.2. Tình huống browser qua ZAP không lỗi

Nếu browser đã cài CA của ZAP, nó có thể chấp nhận kết nối TLS đến **ZAP**, kể cả khi bạn chưa kiểm chứng trực tiếp origin. Cần tách:

~~~text
Browser → ZAP:
  Chứng thư của proxy, dùng trust của browser test.

ZAP → Origin:
  Một kết nối TLS riêng theo cấu hình ZAP.

Direct client → Origin:
  Đường kiểm tra SAN/chain/hostname và cipher của origin.
~~~

Không đưa screenshot ổ khóa của browser qua ZAP làm bằng chứng duy nhất “certificate origin hợp lệ”.

### 17.3. Tình huống một host có TLS 1.0

Nếu scanner báo endpoint cho phép TLS 1.0:

- Xác minh đúng **IP/SNI/host/port**.
- Kiểm tra scanner **đã thương lượng được** phiên bản đó hay chỉ suy từ banner.
- Đối chiếu config thực tế của **CDN/ingress/load balancer**, phân biệt bản build hoặc edge khác nhau.
- Kiểm tra bằng công cụ thử có capability tương ứng và được cho phép.
- Ghi tác động client và chính sách loại bỏ legacy TLS.
- Sau sửa, đo lại đúng endpoint; tránh tuyên bố pass chỉ vì scanner bị lỗi.

Không dùng kết nối legacy TLS đến host ngoài phạm vi hoặc test gây quá tải.

## 18. Các biện pháp khắc phục theo đúng chủ sở hữu

| Phát hiện | Giải pháp thường phù hợp | Owner |
| --- | --- | --- |
| Leaf sai SAN | Cấp/deploy cert cho đúng hostname, cập nhật ingress mapping | PKI/platform |
| Chứng thư hết hạn | Sửa automation gia hạn, monitor và rollout | PKI/platform |
| Thiếu intermediate | Sửa chain bundle được server gửi | Platform |
| TLS 1.0/1.1 còn bật | Cập nhật chính sách TLS/cipher, thử compatibility | Platform |
| TLS 1.2 có suite yếu | Dùng cấu hình cipher/key exchange phù hợp policy | Platform |
| CDN HTTPS nhưng origin HTTP ngoài policy | Thiết lập HTTPS và xác minh origin certificate | CDN/platform |
| Client verify=False hoặc trust-all | Khôi phục chain/hostname verification và CA trust phù hợp | App team |
| HSTS thiếu/sai phạm vi | Sửa header theo quyết định owner domain | Web/platform |
| Cookie session thiếu Secure | Sửa framework/cookie policy và kiểm tra forwarded scheme | App/platform |
| Mixed content | Thay URL asset/API sang HTTPS hợp lệ, sửa template | Frontend/app |
| mTLS không kiểm client cert | Sửa trust/identity mapping và backend authorization | Platform/app |

**Đừng sửa bằng cách tắt xác minh chứng thư.** Trường hợp một CA private hợp lệ chưa được tin, giải pháp là **quản lý trust store được duyệt** và luồng cấp chứng thư đúng, không thêm “trust all” để tránh lỗi. Một số cấu hình cần thay đổi tại CDN hoặc gateway thay vì controller ứng dụng.

### 18.1. Mô hình regression sau sửa

Ví dụ thay chứng thư sai SAN:

1. Chủ hệ thống xác nhận hostname và danh sách SAN cần thiết.
2. Cấp chứng thư từ CA phù hợp với trust policy của client.
3. Triển khai lên đúng vhost/SNI; bảo vệ private key và quy trình rollout.
4. Dùng **OpenSSL/curl trực tiếp** với hostname verification.
5. Xác minh TLS version/cipher/ALPN nếu deployment ảnh hưởng chúng.
6. Kiểm tra HTTPS redirect, HSTS và cookie nếu có thay đổi proxy.
7. Kiểm tra một số client/trust stores chính thức được hỗ trợ.
8. Theo dõi multiple edges và alert expiry, không chỉ một thời điểm.
9. Ghi build/config revision, evidence và chủ sở hữu remediation.

## 19. Tích hợp TLS và chứng thư vào CI/CD

### 19.1. Ba lớp kiểm tra bổ trợ

| Lớp | Kiểm tra | Khi nào |
| --- | --- | --- |
| **SAST/config lint** | Phát hiện TLS verification disabled, insecure trust managers, config legacy | Pull request |
| **Integration TLS fixtures** | Client từ chối wrong CA/hostname/expired cert; mTLS nếu có | Pull request hoặc nightly |
| **Runtime staging/edge verification** | Chứng thư thực tế, hostname/SNI, TLS versions, HSTS, cookie và mixed content | Sau deploy, lịch kiểm tra hoặc trước release |

### 19.2. Quy trình gate

~~~mermaid
flowchart TD
    A["Commit / deploy / lịch kiểm tra"] --> B["Preflight scope và owner"]
    B --> C["SAST Semgrep/CodeQL + config review"]
    C --> D["Integration: trusted/untrusted cert fixtures"]
    D --> E{"Staging target được phép và sẵn sàng?"}
    E -->|Không| F["BLOCKED / TEST_SETUP_FAIL"]
    E -->|Có| G["Direct TLS/cert checks theo hostname và SNI"]
    G --> H["HTTPS/HSTS/cookie/mixed-content checks"]
    H --> I["So với policy và inventory edges"]
    I --> J["Triage false positives, coverage"]
    J --> K["Redact artifacts, report, release gate"]
~~~

### 19.3. Cấu hình policy minh họa

~~~yaml
# Kế hoạch trách nhiệm, KHÔNG phải file CI/ZAP thực thi trực tiếp.
tls_validation:
  target:
    hostname: app.staging.example.test
    port: 443
    environment: isolated-staging
    owner: web-platform-team
  client:
    use_approved_trust_store: true
    verify_hostname: true
    use_sni: true
    intercepting_proxy_for_certificate_validation: false
  checks:
    - certificate_chain_and_name
    - not_before_and_not_after
    - approved_protocol_versions
    - strong_negotiated_cipher
    - hsts_and_https_redirect
    - secure_session_cookies
    - review_mixed_content
  exclusions:
    - external_idp_without_permission
    - partner_payment_system
    - unassigned_backend_ports
  gate:
    fail_on_confirmed_certificate_policy_violation: true
    fail_on_required_check_not_run: true
    record_partial_edge_coverage: true
    protect_tls_client_secrets: true
~~~

**Cấu hình mô tả không tự áp chính sách.** Job thực phải sử dụng **tool hỗ trợ, trust store chính thức, danh sách host allowlist, runner network policy, secret manager, quyền người phụ trách và parser kết quả**. Mỗi phiên bản OpenSSL/curl/client có khả năng khác nhau; lưu **tool version** và lỗi setup.

### 19.4. Hạn chế việc check chứng thư chỉ bằng ngày hết hạn

Một pipeline chỉ đọc **notAfter** có thể bỏ sót:

- Cert hợp lệ về thời gian nhưng **sai SAN**.
- Cert đúng hostname nhưng **chain không tin cậy**.
- Cert chỉ deploy trên một edge, edge khác dùng cert cũ.
- Cert đúng nhưng **TLS 1.0/cipher legacy** vẫn được chấp nhận.
- Cert hợp lệ trên CDN nhưng **upstream không verify origin**.
- HTTPS đúng nhưng **cookie không Secure/mixed content** ở trình duyệt.

Ngược lại, một cảnh báo “30 ngày nữa hết hạn” chưa phải sự cố mất hiệu lực tại thời điểm đo. Nó là **rủi ro vận hành cần theo dõi**, phân loại theo ngưỡng và kế hoạch gia hạn của tổ chức.

## 20. Báo cáo finding TLS và kiểm soát dữ liệu nhạy cảm

### 20.1. Mẫu bằng chứng

| Trường | Nội dung cần lưu |
| --- | --- |
| **Test ID** | TLS-CERT-001, TLS-VERSION-002… |
| **Phạm vi** | Hostname/SNI/port/IP, môi trường đã được giao |
| **Client** | OpenSSL/curl/browser phiên bản, TLS backend, trust store |
| **Kết nối** | Direct hay proxy, IPv4/IPv6, thời gian đo |
| **Chứng thư** | Subject, SAN, issuer, serial/fingerprint công khai, validity |
| **Chuỗi tin cậy** | Intermediates và kết quả verify của client |
| **Giao thức** | TLS version, negotiated cipher và ALPN |
| **HTTP** | Redirect/HSTS/Secure cookies/mixed content trong scope |
| **Expected policy** | Tiêu chí của tổ chức/client và nguồn owner |
| **Observed** | Kết quả thực và lỗi có thể tái hiện |
| **Limitations** | Chưa kiểm các edge, hop, trust store hoặc giao thức khác |
| **Triage** | Confirmed, FP, needs verification, setup failure |
| **Remediation** | Owner, thay đổi, regression và lịch kiểm tra lại |

### 20.2. Redaction

Thông tin chứng thư public thường không phải bí mật, nhưng **private key, PKCS#12 password, CA signing key, mTLS client private key, Authorization header, cookie và nội dung request người dùng** phải được bảo vệ.

Khi gửi báo cáo:

- Không đính kèm **key/keystore chứa secret**.
- Không gửi log dạng verbose chứa **Authorization** hoặc session token chưa che.
- Chỉ chia sẻ **cert chain công khai/fingerprint** khi có lý do và quyền.
- Không hiển thị cấu trúc IP nội bộ hoặc network path ngoài phạm vi tiếp nhận báo cáo.
- Ghi **đường truyền direct/proxy** và **client trust policy** để người xử lý hiểu kết quả.

### 20.3. Ví dụ báo cáo có kết luận đúng mức

~~~text
Observed:
  Host app.staging.example.test:443, SNI cùng tên.
  Client OpenSSL lab xác minh leaf SAN khớp và chain hợp lệ.
  Handshake TLS 1.3 thành công, ALPN h2.

Verified:
  Đầu cuối được đo hỗ trợ TLS 1.3 và trình bày cert
  hợp lệ cho hostname theo trust store client đã dùng.

Not verified:
  Chưa đo mọi IPv4/IPv6 edge, legacy TLS rejection,
  revocation behavior của mọi client hoặc upstream TLS.

Conclusion:
  PASS cho phép đo đã thực hiện; PARTIAL_COVERAGE
  đối với toàn bộ hệ thống.
~~~

Phát biểu này chính xác hơn “toàn bộ ứng dụng đạt TLS an toàn” chỉ vì một phép handshake thành công.

## 21. Bài thực hành trên ứng dụng lab

### 21.1. Bối cảnh

Nhóm sở hữu một hệ thống giả định:

~~~text
app.staging.example.test:443
  -> ingress staging
  -> web app /health/ready

api.staging.example.test:443
  -> API gateway staging
  -> orders API lab

origin backend:
  do platform owner quản lý; không thuộc scope trong bài lab.
~~~

Cả hai hostname chỉ là **tên minh họa**. Nếu lab chỉ cấp một hostname, **không kiểm tra host còn lại**. Chứng thư giả định được cung cấp bởi CA test, và runner có trust store đã được owner cài đặt theo đúng chính sách.

### 21.2. Các bước

**Bước 1 — Ghi phạm vi.** Xác định host, port, SNI, environment, owner, IP/address family được phép, điều kiện dừng và số handshake tối đa.

**Bước 2 — Kiểm tra cert trực tiếp.** Dùng OpenSSL **-servername**, **-verify_hostname**, **-verify_return_error** để đọc leaf/chain/verify. Ghi SAN, validity, issuer, trust policy; không lưu private key.

**Bước 3 — Kiểm tra phiên bản.** Thử TLS 1.3 và TLS 1.2 (nếu được yêu cầu); giải thích vì sao một handshake không chứng minh toàn bộ danh sách cipher. Nếu muốn thử legacy rejection, chỉ làm khi tool và scope cho phép.

**Bước 4 — Kiểm tra redirect.** Với route HTTP giả được chủ hệ thống duyệt, đọc status/Location mà không tự follow ra host khác. Ghi có redirect đúng HTTPS và không trả dữ liệu nhạy cảm trước redirect.

**Bước 5 — Đọc header.** Quan sát HSTS, Set-Cookie và các thành phần Secure/HttpOnly/SameSite; không chụp hay phát tán cookie thật.

**Bước 6 — Quan sát bằng browser.** Kiểm tra mixed content trong Network/Console; nếu dùng ZAP, phân biệt chứng thư do ZAP tạo với chứng thư origin.

**Bước 7 — Kiểm tra source.** Dùng Semgrep/CodeQL phù hợp stack tìm **verify=False, trust-all, no-op hostname verifier, insecure TLS configuration**. Lần theo deployment profile để phân biệt mã test và mã thực.

**Bước 8 — Xem kiến trúc.** Vẽ Browser → CDN/Ingress → App → Backend. Ghi hop được kiểm tra trực tiếp, hop cần platform owner xác nhận, không vượt ranh giới truy cập.

**Bước 9 — Triage.** Chọn một lỗi giả định: runner thiếu CA lab nên báo cert untrusted. Dựng đối chứng với trust store đúng và giải thích khi nào là **test setup fail**, khi nào là lỗi server.

**Bước 10 — Regression và CI.** Viết check danh sách hostname được cấp quyền, cảnh báo expiry, TLS version/hostname và HSTS. Không pass khi bắt buộc phải verify nhưng lệnh lỗi hoặc tool không chạy.

### 21.3. Mẫu bảng nghiệm thu

| Mục | Bằng chứng cần nộp |
| --- | --- |
| Scope | Host/SNI/port, owner, environment |
| Trạng thái kết nối | Direct hoặc proxy, client/version |
| Certificate identity | SAN, issuer, chain, validity |
| TLS protocol | Version/cipher/ALPN từ handshake cụ thể |
| HTTP security | Redirect, HSTS, cookie Secure, mixed content |
| Proxy awareness | Giải thích chứng thư do ZAP tạo không phải origin |
| Backend hops | Đã kiểm hoặc out-of-scope theo quyền |
| SAST | Rule/finding, source và runtime config |
| Triage | Đối chứng CA/hostname, TP/FP/setup failure |
| CI gate | PASS/FAIL/PARTIAL rõ, không bỏ qua kiểm tra |
| An toàn | Không scan host ngoài quyền, không lộ credential/key |

## 22. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Có HTTPS và ổ khóa là toàn hệ thống mã hóa an toàn.” | Nó chỉ phản ánh một kết nối theo trust policy của client; còn nhiều hop. |
| “Chứng thư chưa hết hạn nên hợp lệ.” | Cần SAN/chain/trust/EKU/policy và trạng thái khác khi áp dụng. |
| “CN có tên website là đủ.” | Client hiện đại đối chiếu hostname chủ yếu qua SAN. |
| “Kết nối bằng IP là giống kết nối bằng hostname.” | SNI và IP SAN/name matching khác nhau. |
| “Browser qua ZAP thấy ổ khóa nghĩa origin cert đúng.” | Browser có thể đang tin CA của ZAP, không đo origin trực tiếp. |
| “s_client kết nối thành công là đã verify hostname.” | Cần tùy chọn xác minh hostname/trust và đọc verify result. |
| “Một TLS 1.3 handshake chứng minh TLS 1.0 đã tắt.” | Cần negative test có client capability phù hợp. |
| “Cứ dùng curl -k là đã xử lý lỗi cert.” | -k bỏ qua verify, che lỗi cấu hình. |
| “Cài root CA bất kỳ giúp test pass là ổn.” | Chỉ tin CA do owner/quy trình tin cậy cho phép. |
| “HSTS là chứng thư TLS.” | HSTS là chính sách browser, không cấp hoặc xác minh certificate. |
| “Secure cookie xử lý mọi CSRF/XSS.” | Cookie flag chỉ là một lớp bảo vệ riêng. |
| “TLS 1.3 đồng nghĩa HTTP/2.” | TLS version và ALPN/HTTP protocol là khái niệm khác. |
| “Mã hóa từ browser tới CDN là mã hóa tới database.” | TLS termination/re-encryption theo từng chặng. |
| “mTLS chứng minh mọi request đã có quyền.” | Client identity không thay authorization đối tượng/hành động. |
| “Một ZAP scan không alert nghĩa TLS/cert đã kiểm đủ.” | ZAP không thay direct cert validation và multi-hop inventory. |
| “SAST không báo verify=False thì mọi client đều an toàn.” | Custom wrapper/config/runtime scope có thể bị bỏ sót. |

## 23. Câu hỏi tự đánh giá

**Câu 1.** Vì sao quyền quét **app.staging.example.test** không tự cho phép quét mọi host trong cùng CDN hoặc cùng domain?

**Câu 2.** SAN và Common Name (CN) có vai trò gì khi client xác minh hostname?

**Câu 3.** Vì sao khi dùng **openssl s_client** nên có cả **-servername** và **-verify_hostname**?

**Câu 4.** Một chứng thư còn hạn nhưng chain thiếu intermediate. Có thể nói mọi client đều trust nó không?

**Câu 5.** Nếu một kết nối thương lượng TLS 1.3 thành công, đã chứng minh TLS 1.0/1.1 bị tắt chưa?

**Câu 6.** Trên browser đã cấu hình proxy qua ZAP, chứng thư browser nhìn thấy thường là của ai? Có thể dùng nó làm bằng chứng duy nhất về origin không?

**Câu 7.** HTTPS redirect và HSTS khác nhau như thế nào?

**Câu 8.** Cookie có Secure, HttpOnly và SameSite. Có thể bỏ kiểm tra session/authorization/CSRF không?

**Câu 9.** Vì sao **verify=False** trong HTTP client là vấn đề dù kết nối có thể vẫn được mã hóa?

**Câu 10.** Khi CDN có TLS hợp lệ, điều gì cần xác minh về CDN → origin?

**Câu 11.** mTLS có thay thế quyền trên API object/tenant không?

**Câu 12.** Một runner báo certificate untrusted, browser khác thành công. Những nguyên nhân nào phải loại trừ trước khi gọi server lỗi?

**Câu 13.** Vì sao không nên tự hạ chính sách OpenSSL trên máy dùng chung chỉ để thử phiên bản TLS cũ?

**Câu 14.** Một scanner không hỗ trợ TLS 1.0 báo kết nối thất bại khi thử TLS 1.0. Đã đủ kết luận server tắt TLS 1.0 chưa?

**Câu 15.** Kết quả **OCSP stapling không xuất hiện** trong một handshake có tự chứng minh mọi client bỏ qua revocation không?

**Câu 16.** Sau khi gia hạn certificate, vì sao phải kiểm tra cả **SNI/edge rollout** thay vì chỉ xem file cert được phát hành?

**Câu 17.** SAST tìm thấy một **NoopHostnameVerifier** trong code test. Đó chắc chắn là lỗi production không?

**Câu 18.** Một CI job không chạy được check TLS do thiếu CA test nhưng vẫn báo “zero findings”. Status đúng là gì?

### Gợi ý trả lời

1. Phạm vi được cấp quyền theo hostname/port/chủ sở hữu, không theo sự trùng IP hoặc nhà cung cấp hạ tầng.
2. SAN chứa các danh tính DNS/IP được xác minh; CN không nên được dùng thay SAN trong chính sách client hiện đại.
3. **-servername** gửi SNI để server chọn vhost/cert; **-verify_hostname** yêu cầu xác minh tên mà client định truy cập.
4. Không. Các client/trust stores có thể xây chain khác nhau; cần thử theo danh sách client được hỗ trợ.
5. Chưa. Cần phép thử từ chối protocol cũ bằng công cụ có khả năng đề nghị phiên bản đó.
6. Có thể là chứng thư do ZAP tạo cho TLS đến proxy; phải đo origin trực tiếp.
7. Redirect là hành vi HTTP chuyển request, còn HSTS là chính sách để browser ghi nhớ sử dụng HTTPS cho host.
8. Không. Chúng có phạm vi bảo vệ riêng, không thay server-side authentication/authorization hay các kiểm soát CSRF khi cần.
9. Nó bỏ xác minh danh tính server, làm client dễ chấp nhận endpoint không được tin dù dữ liệu vẫn được mã hóa với endpoint ấy.
10. Có TLS không, origin cert được xác minh không, SNI/hostname và trust store có đúng không; kiểm tra theo quyền/hop.
11. Không. mTLS xác thực client/workload, API vẫn phải enforce quyền theo action/object/tenant.
12. SNI/IP khác, proxy TLS interception, trust store/CA, chain thiếu, đồng hồ và policy thuật toán/client backend.
13. Hạ chính sách có thể ảnh hưởng các kết nối khác và tạo cấu hình không an toàn; dùng test harness cô lập được phê duyệt.
14. Chưa. Lỗi có thể ở client; cần xác minh client thực sự hỗ trợ phiên bản cũ và gửi handshake.
15. Không. Revocation behavior tùy client/policy, OCSP/CRL và cơ chế liên quan.
16. Chứng thư mới cần được deploy đúng nơi, đúng vhost/SNI, mọi node/edge và chain; file mới có mặt chưa chứng minh live endpoint đã đổi.
17. Không tự động. Cần kiểm tra code path, build/profile và liệu nó có thể được dùng khi chạy production không.
18. **TEST_SETUP_FAIL/BLOCKED** hoặc **PARTIAL_COVERAGE**, không phải PASS.

**Ghi nhớ:** kiểm tra TLS và chứng thư cần bám **đúng phạm vi ứng dụng được giao** và đi từ **hostname/SNI/port → kết nối TLS thực tế → chứng thư SAN/chain/trust/expiry → phiên bản/cipher/ALPN → HTTPS/HSTS/cookie/mixed content → từng chặng reverse proxy/backend trong quyền**. **ZAP** giúp quan sát hành vi web nhưng TLS interception có thể làm browser thấy chứng thư của proxy; dùng **OpenSSL/curl trực tiếp** khi cần xác minh origin. **Semgrep/CodeQL** hỗ trợ tìm mã bỏ certificate/hostname verification; **CI/CD** phải ghi đúng phạm vi, khả năng công cụ, lỗi setup, findings đã xác minh và các hop chưa được kiểm tra.
