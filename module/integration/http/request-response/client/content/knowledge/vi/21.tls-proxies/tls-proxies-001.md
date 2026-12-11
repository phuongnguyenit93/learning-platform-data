# HTTPS, chứng thư máy chủ và chuỗi tin cậy

Một ứng dụng Orders gọi `https://inventory.example/api/stocks/SKU-42` bằng HTTP client. Mã nguồn đã dùng URL `https://`, nhưng kết nối vẫn có thể thất bại với `SSLHandshakeException: PKIX path building failed`, `certificate_unknown` hoặc `No subject alternative DNS name matching ... found`. Ngược lại, việc “sửa nhanh” bằng cách tắt kiểm tra chứng thư có thể khiến ứng dụng gửi Basic credentials, Bearer token hay dữ liệu đơn hàng cho **một máy chủ giả mạo**. Vì vậy, HTTPS chỉ thực sự đáng tin khi HTTP client **xác minh chứng thư máy chủ, tên dịch vụ, chuỗi tin cậy và chính sách TLS** trước khi trao đổi dữ liệu nhạy cảm.

Bài thuộc chương **TLS và proxy** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Theo mục tiêu thiết kế HTTP client tin cậy từ URI, header, phương thức và response tới xác thực, timeout, retry, connection pooling và kiểm thử lỗi mạng, chúng ta sẽ lần lượt tìm hiểu TLS handshake, X.509 certificate chain, root/intermediate CA, trust anchor, SAN/hostname verification, truststore và keystore trong Java, TLS qua proxy, cấu hình JDK HttpClient/Spring RestClient/WebClient, kiểm soát chứng chỉ quay vòng và kiểm thử tình huống mạng bất thường.

> **Nguyên tắc quan trọng:** HTTPS không chỉ là HTTP chạy trên cổng 443. Phía client phải kiểm tra **đúng server** thông qua đường tin cậy PKIX và định danh dịch vụ, đồng thời kiểm soát mọi hop qua gateway/proxy. **Không tắt certificate validation hoặc hostname verification để vượt qua lỗi môi trường.**

Các hostname `inventory.example`, `orders.example` và certificate paths minh họa không phải máy chủ/secret thật. Ví dụ dùng Java 21 hoặc Java 17+ khi API hỗ trợ; Spring/Netty cần version tương thích. Những yêu cầu về public TLS certificate có thể thay đổi theo thời điểm; khi áp dụng sản xuất, đối chiếu baseline hiện hành.

## 1. Tình huống vận hành: GET thành công cục bộ, thất bại ở production

Ở môi trường development, Inventory trả JSON bình thường:

~~~http
GET /api/stocks/SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
~~~

Ở production, Java client ném:

~~~text
javax.net.ssl.SSLHandshakeException:
    PKIX path building failed:
    unable to find valid certification path to requested target
~~~

Đây không phải lỗi `404`, `503` hay JSON decoder: handshake TLS **chưa xác lập được một kênh đã xác thực** nên thường chưa có HTTP response từ origin. Các nguyên nhân có thể gồm:

- Server cung cấp leaf certificate nhưng không gửi intermediate CA cần thiết.
- Root CA phù hợp chưa tồn tại trong truststore của JVM/HTTP client.
- Tổ chức dùng CA nội bộ nhưng client vẫn chỉ tin các public roots.
- Proxy TLS inspection thay chứng thư server bằng chứng thư do corporate CA ký.
- Certificate chain bị sai thứ tự, key usage/basic constraints không hợp lệ hoặc đã hết hạn.
- Java runtime dùng truststore khác tưởng tượng của người vận hành.

Một lỗi khác:

~~~text
javax.net.ssl.SSLHandshakeException:
    No subject alternative DNS name matching inventory.example found
~~~

Trường hợp này có thể **tin được CA đã ký** nhưng chứng thư **không được cấp cho tên host đang gọi**. Thêm CA vào truststore không tự sửa được sai tên. Tắt hostname verification sẽ mở đường cho máy chủ có chứng thư hợp lệ của **host khác** mạo nhận Inventory.

### 1.1. Bốn câu hỏi cần trả lời

Đối với mỗi HTTPS request:

1. **Đang gọi ai?** URL có scheme/hostname/port nào, đã qua proxy/redirect hay chưa?
2. **Server đưa bằng chứng gì?** Leaf certificate và chain X.509, public key, SAN, hạn hiệu lực, EKU.
3. **Client tin theo căn cứ nào?** Root/intermediate trust anchors nào, thuật toán/CA constraints/revocation policy ra sao?
4. **Kênh sau handshake bảo vệ gì?** HTTP headers/body có được mã hóa tới đúng TLS endpoint, và hop sau gateway thì sao?

Không trả lời câu hỏi 2–3 chỉ bằng “trên máy tôi mở website được”: browser, JDK, container runtime, proxy và native Netty có thể sử dụng **trust material khác nhau**.

## 2. HTTPS trong kiến trúc HTTP client

HTTPS thường là HTTP chạy bên trong một kết nối TLS tới peer được xác thực. Với HTTP/1.1 hoặc HTTP/2 qua TLS:

~~~mermaid
flowchart LR
    A["Orders HTTP client"] --> B["DNS / routing / TCP"]
    B --> C["TLS handshake"]
    C --> D{"PKIX chain + service identity hợp lệ?"}
    D -->|Không| X["Fail closed: SSLHandshakeException / validation error"]
    D -->|Có| E["TLS record layer được thiết lập"]
    E --> F["HTTP request headers + body"]
    F --> G["Inventory HTTP response"]
~~~

Theo mô hình này, TCP connection có thể đã mở thành công nhưng TLS handshake không qua được. Do đó **TCP connect timeout** và **TLS handshake timeout** không phải một. Tương tự, một HTTP response timeout xảy ra sau khi bắt đầu exchange ứng dụng, có thể khác timeout lúc xác thực TLS.

### 2.1. HTTPS bảo vệ dữ liệu tới đâu?

| Thành phần | Trong kết nối TLS tới đúng endpoint | Điều không được hứa |
| --- | --- | --- |
| HTTP method, path, headers, body | Thường được mã hóa và kiểm tra integrity trong TLS application data | TLS terminator có thể đọc; dữ liệu có thể lộ ở application logs |
| DNS lookup | Không tự được TLS của HTTPS mã hóa | Resolver/observer có thể biết host theo topology; cần DNS policy riêng |
| TCP địa chỉ IP/port | Vẫn cần cho việc định tuyến | Không che đích IP khỏi hạ tầng mạng |
| SNI trong TLS ClientHello truyền thống | Có thể hiện rõ hostname | ECH chỉ khả dụng khi hạ tầng hỗ trợ; không mặc định |
| HTTP status/body | Được TLS bảo vệ trên hop đó | Không bảo vệ nếu proxy giải mã rồi forward plain HTTP |
| Danh tính máy chủ | Được kiểm tra bởi chain + tên dịch vụ | Không tự xác thực người dùng nếu không có app auth/mTLS |

TLS bảo vệ **đường truyền tới TLS peer**, không thay thế kiểm soát access token, xác thực request, phân quyền, chống SSRF, xử lý retry hay tính đúng đắn nghiệp vụ.

## 3. TLS 1.2, TLS 1.3 và các bước handshake cần hiểu

TLS dùng mật mã bất đối xứng/chữ ký trong quá trình xác thực và trao đổi khóa, sau đó dùng symmetric AEAD keys để bảo vệ dữ liệu. TLS 1.3 theo [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446) đơn giản hóa handshake, loại bỏ nhiều cơ chế cũ và mã hóa nhiều handshake messages hơn TLS 1.2.

Sơ đồ TLS 1.3 tiêu biểu (đã lược bớt các chi tiết record/extension):

~~~mermaid
sequenceDiagram
    participant C as HTTPS client
    participant S as Inventory TLS server
    C->>S: ClientHello (supported versions, key share, SNI, ALPN)
    S-->>C: ServerHello (chọn version/key share)
    Note over C,S: Hai phía tính handshake traffic keys
    S-->>C: EncryptedExtensions
    S-->>C: Certificate (leaf + có thể intermediate)
    S-->>C: CertificateVerify (chứng minh private key)
    S-->>C: Finished
    Note over C: Kiểm tra PKIX path + hostname + chính sách
    C->>S: Finished
    Note over C,S: HTTP application data được bảo vệ bởi TLS
    C->>S: GET /api/stocks/SKU-42
    S-->>C: 200 application/json
~~~

Chứng thư **không phải private key**. Server gửi public-key certificate (và intermediate chain phù hợp); private key **phải ở lại** server hoặc HSM/key vault, được dùng để chứng minh quyền sở hữu certificate qua chữ ký handshake.

### 3.1. Các thuật ngữ handshake

| Thuật ngữ | Vai trò | Chú ý |
| --- | --- | --- |
| `ClientHello` | Phiên bản TLS hỗ trợ, key share, SNI, ALPN... | Client lựa chọn chính sách, server lựa chọn trong tập tương thích |
| `ServerHello` | Xác định tham số trao đổi khóa | Không đồng nghĩa server identity đã được xác minh |
| `Certificate` | Trình bày chain để client đánh giá | Leaf thường đứng đầu, intermediate theo sau; root không nhất thiết gửi |
| `CertificateVerify` | Chứng minh peer sở hữu private key tương ứng | Không thay kiểm tra SAN/chain |
| `Finished` | Xác nhận tính toàn vẹn handshake | Chưa bảo đảm ứng dụng có quyền nếu chưa app authorization |
| SNI | Gợi ý hostname đích khi nhiều TLS sites dùng chung IP | Không phải bằng chứng server identity |
| ALPN | Thương lượng giao thức ứng dụng như `h2` / `http/1.1` | Không tự chọn HTTP/2 nếu peer/proxy không hỗ trợ |
| TLS session resumption | Cho phép nối lại phiên có điều kiện | Không bỏ qua chính sách certificate/security cần thiết của client |

### 3.2. Không tự bật giao thức cũ

Các hệ thống hiện đại nên ưu tiên **TLS 1.3**, và cho phép **TLS 1.2 an toàn** khi còn nhu cầu tương thích; không bật SSLv3, TLS 1.0 hoặc TLS 1.1 để “chữa handshake” trong production. Danh sách cipher, key exchange/signature algorithms, JDK security providers và baseline tổ chức cần được quản lý nhất quán.

Không nên ép mọi HTTP client chỉ dùng TLS 1.3 trước khi kiểm tra upstream/proxy/người dùng hợp lệ; nâng bảo mật phải đi kèm kiểm thử tương thích và kế hoạch rollout.

## 4. Chứng thư X.509 có những thành phần nào?

X.509 server certificate là tài liệu **có chữ ký số** ràng buộc một public key với các định danh/chính sách mà CA đã xác minh. Các trường thường gặp:

| Trường / extension | Ví dụ | Công dụng |
| --- | --- | --- |
| Subject | `CN=inventory.example` | Thông tin mô tả; **không dùng CN thay SAN để xác minh DNS hostname hiện đại** |
| Issuer | `CN=Example Intermediate CA` | CA ký phát hành certificate này |
| Subject Public Key Info | RSA/ECDSA public key | Khóa công khai để xác minh chữ ký/handshake theo protocol |
| Serial Number | Số serial của CA | Nhận dạng certificate trong phạm vi issuer, dùng khi thu hồi |
| Not Before / Not After | Khoảng ngày có hiệu lực | Cert không hợp lệ ngoài khoảng được policy cho phép |
| Subject Alternative Name (SAN) | `DNS:inventory.example`, `IP:192.0.2.10` | Định danh dịch vụ dùng để xác minh hostname/IP |
| Basic Constraints | `CA:FALSE` (leaf), `CA:TRUE` (CA) | Phân biệt certificate có quyền ký CA hay không |
| Key Usage | digitalSignature / keyCertSign | Kiểm soát mục đích dùng khóa |
| Extended Key Usage (EKU) | `serverAuth` | Cert thích hợp cho TLS server authentication |
| Authority Key Identifier | Key identifier của issuer | Hỗ trợ xây chain/nhận dạng CA ký |
| Subject Key Identifier | Key identifier | Hỗ trợ path construction |
| Authority Information Access (AIA) | Issuer URL / OCSP URL tùy cert | Hỗ trợ truy tìm issuer hoặc status; không đảm bảo runtime tự fetch |
| CRL Distribution Points | URL đến CRL | Kiểm tra revocation khi policy bật |

**Certificate có chứa `CN=inventory.example` chưa đủ để chấp nhận:** cần hợp lệ về chain, SAN, thời gian, KeyUsage/EKU, chính sách thuật toán và tên service. Hai certificate cùng hostname có thể thuộc những trust boundaries khác nhau nếu trust anchors khác.

### 4.1. Public certificate và private key không phải một tệp

~~~text
server.crt / fullchain.pem   -> public leaf cert + intermediate certs
server.key                  -> private key (phải giữ bí mật)
ca.crt                     -> root/intermediate CA public certificate
server-keystore.p12         -> có thể chứa private key + certificate chain
client-truststore.p12       -> thường chứa trusted certificates, không cần server private key
~~~

Tên/đuôi tệp chỉ mang tính quy ước: PEM là encoding/container dạng text có thể mang certificate hoặc private key; PKCS#12 (`.p12`/`.pfx`) là container thường có password bảo vệ và nhiều entries. Không gửi `server.key` cho HTTP client để “nó tin server”.

## 5. Chuỗi tin cậy: leaf → intermediate → root

Mô hình PKI phổ biến:

~~~mermaid
flowchart TD
    R["Root CA / trust anchor\nđược cấu hình trong client truststore"]
    R -->|"ký chứng thư"| I["Intermediate CA\nCA:TRUE, keyCertSign"]
    I -->|"ký chứng thư"| L["Leaf server certificate\nSAN: DNS:inventory.example\nEKU: serverAuth"]
    L --> S["Inventory TLS server\nsở hữu private key của leaf"]
~~~

**Hướng ký là Root → Intermediate → Leaf**; khi client xây đường tin cậy, nó thường bắt đầu từ leaf server đã nhận rồi xác minh từng issuer ngược về một **trust anchor đã được chấp nhận**. Root có thể tự ký và thường **không cần được server gửi**; client phải sở hữu trust anchor đáng tin theo chính sách của mình.

### 5.1. Server phải gửi gì?

Server thường gửi **leaf** cùng các **intermediates** cần thiết trong certificate chain. Một số clients có thể tìm intermediate qua AIA/cache, nhưng không được mặc định tất cả JVM/container/proxy sẽ tự tải CA certificate còn thiếu. Cấu hình `fullchain.pem` đúng tại server/gateway giúp giảm lỗi `PKIX path building failed`.

Lưu ý:

- Đừng lẫn certificate chain được peer **đưa ra** với certificate path **client đã xây và xác minh**; path validation có thể chọn một trust anchor khác nếu cross-signing.
- Cross-signed intermediates/roots có thể cho phép nhiều paths; khác nhau theo truststore và JDK security policy.
- Một server gửi certificate tự ký **không** khiến client tự động tin nó; self-signature không tạo trust anchor.
- Không import mọi leaf tự ký vào JVM global truststore chỉ để “cho qua” mà không đánh giá ownership, rotation và scope.

### 5.2. Thế nào là một chuỗi hợp lệ?

Theo PKIX path validation ([RFC 5280](https://www.rfc-editor.org/rfc/rfc5280)), client cần xác minh nhiều điều kiện, không chỉ “hash chữ ký khớp”:

1. Có đường từ leaf tới một trust anchor đã được tin cậy.
2. Chữ ký certificate trên mỗi liên kết hợp lệ.
3. Basic Constraints và path length của CA trung gian hợp lệ.
4. Key Usage/EKU, thuật toán/khóa đáp ứng chính sách của client.
5. Các cert liên quan còn hiệu lực tại thời điểm được kiểm tra.
6. Name constraints, policy constraints và các extension critical được xử lý đúng.
7. Revocation/policy validation khi được cấu hình và áp dụng.
8. **Service identity** (hostname/IP) của leaf khớp URI đang kết nối theo quy tắc phù hợp.

Một certificate chain **tin được CA** nhưng **không khớp tên** vẫn phải bị từ chối. Một cert khớp tên nhưng ký bởi CA không được trust cũng phải bị từ chối.

## 6. Trust anchor, truststore và keystore trong Java

### 6.1. Truststore là tập các căn cứ tin cậy của client

Trong JSSE, `TrustManager` đánh giá certificate do peer đưa ra. `TrustManagerFactory` có thể được khởi tạo từ `KeyStore` chứa trust material. Các trust anchors có thể là root CA của hệ điều hành/JDK, truststore riêng của tổ chức hoặc PKIX parameters tùy runtime.

~~~text
JDK HttpClient
    -> JSSE SSLContext
       -> TrustManagerFactory / X509TrustManager
          -> truststore entries / trust anchors
             -> PKIX chain validation
                -> hostname/service identity check
~~~

Trong Java, tên API `KeyStore` hơi gây nhầm: nó là **container API**, có thể chứa trusted cert entries **hoặc** private-key entries. Theo mục đích vận hành:

- **Truststore của client**: chứa những CA/certificate mà client tin khi xác minh TLS server.
- **Keystore của server**: chứa private key và cert chain server sử dụng khi bắt tay.
- **Keystore của mTLS client**: chứa client private key và cert chain cho client certificate authentication.

Không có quy tắc “truststore chỉ dùng .jks, keystore chỉ dùng .p12”. JKS và PKCS#12 là format; chức năng phụ thuộc entries và cách cấu hình.

### 6.2. Truststore mặc định và custom truststore

Java thường dùng các hệ thống trust material như `javax.net.ssl.trustStore` hoặc file `cacerts` của runtime theo JSSE defaults. Container images, runtime distributions, JDK vendor và cấu hình `SSLContext` riêng có thể thay đổi nguồn trust. **Không giả định** browser tin một site thì đúng JVM đang chạy cũng tin.

Nếu tạo một `SSLContext` với **custom truststore chỉ chứa corporate root**, bạn có thể vô tình **thay thế** default public CA roots. Khi đó HTTPS tới các dịch vụ công khai có thể fail dù trước đây hoạt động. Hãy chủ động quyết định:

| Chính sách | Khi dùng | Rủi ro |
| --- | --- | --- |
| Default JDK trust anchors | Public HTTPS endpoints phù hợp baseline | JDK cũ có thể thiếu CA mới |
| Custom truststore chỉ cho Inventory | Service nội bộ do private CA ký | Phải tự quản lý roots/rotation và tách client |
| Kết hợp public + private roots | Một client thật sự cần cả hai | Mở rộng tập CA có thể tin; phải review blast radius |
| Trust leaf certificate cụ thể | Môi trường hạn chế/quy trình kiểm soát riêng | Rotation cert có thể làm outage; không đồng nghĩa hostname pinning |
| Trust-all/disable validation | **Không được dùng cho production** | Mất xác thực server, dễ MITM |

Khi thay đổi trust roots, không dùng global JVM `-Djavax.net.ssl.trustStore=...` một cách tùy tiện nếu application có nhiều dependencies yêu cầu trust khác nhau. Client-specific `SSLContext` hoặc connector giúp kiểm soát phạm vi.

### 6.3. Server public CA và private CA

Một endpoint Internet thường trình bày certificate được ký theo chain tới **publicly trusted CA** trong trust stores tương ứng. Dịch vụ nội bộ có thể dùng **private CA** không nằm trong public roots; khi đó client phải được cấp private root (hoặc CA phù hợp) qua cơ chế phân phối đã xác thực.

“Tự ký certificate leaf rồi import vào client” có thể dùng cho test được kiểm soát, nhưng production thường nên dùng CA nội bộ với quy trình phát hành, rotate, revoke và audit rõ. Đừng sao chép PEM tự ký từ một email/chat không đáng tin rồi import vào toàn JVM.

## 7. SAN và hostname verification: tin CA chưa đủ

HTTPS gọi tới `https://inventory.example` phải xác minh chứng thư **được cấp cho đúng tên `inventory.example`**. Nguyên tắc dịch vụ hiện đại được mô tả trong [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): sử dụng các định danh thích hợp trong extension `subjectAltName`, không dựa vào `Common Name` trong Subject làm DNS identity fallback.

Ví dụ một chứng thư:

~~~text
Subject: CN=inventory.example
X509v3 Subject Alternative Name:
    DNS:inventory.example
    DNS:inventory.internal.example
Extended Key Usage:
    TLS Web Server Authentication
~~~

Khi gọi `https://inventory.example/...`, client so reference identity từ URI với `DNS:inventory.example`. Nếu chỉ có `CN=inventory.example` nhưng thiếu SAN DNS tương ứng, thiết kế theo RFC 9525 không coi CN là bằng chứng thay thế.

### 7.1. Bảng khớp hostname

| Reference identity trong URL | SAN của leaf | Kỳ vọng |
| --- | --- | --- |
| `inventory.example` | `DNS:inventory.example` | Khớp |
| `inventory.example` | `DNS:pricing.example` | **Từ chối** |
| `api.example` | `DNS:*.example` | Có thể khớp wildcard phù hợp |
| `api.dev.example` | `DNS:*.example` | **Không** khớp nhiều cấp |
| `example` | `DNS:*.example` | **Không** khớp base domain |
| `inventory.example` | Chỉ `CN=inventory.example`, không SAN | Không dựa CN fallback theo RFC 9525 |
| `192.0.2.10` | `IP:192.0.2.10` | Có thể khớp khi được cấp cert IP đúng |
| `192.0.2.10` | Chỉ `DNS:inventory.example` | **Không** khớp IP literal |

Các thuật toán matching chi tiết theo client policy/RFC, nhất là internationalized domain names và canonicalization. Không tự viết hostname verification bằng `String.endsWith(".example")` hoặc so substring; dùng validation của TLS stack và test chứng chỉ thật.

### 7.2. Wildcard certificate và phạm vi

Wildcard dạng `*.example` chỉ khớp **một nhãn ở vị trí trái nhất**, chẳng hạn `api.example`, không tự khớp `a.b.example` hoặc base `example`. Wildcard rộng tăng blast radius nếu private key bị lộ; tránh chia sẻ một wildcard private key cho mọi service khi không cần.

Nên cấp chứng thư sát ranh giới ứng dụng, tách keystore và quyền đọc private key theo workload. Một gateway có thể dùng cert wildcard ở phía trước, nhưng điều đó **không** khiến chứng thư của backend tự được xác minh hoặc backend tự có mTLS.

### 7.3. Kết nối bằng IP nhưng Host header là domain

Một lỗi vận hành thường gặp:

~~~http
GET /api/stocks/SKU-42 HTTP/1.1
Host: inventory.example
~~~

Nếu URI của Java client thực sự là `https://192.0.2.10`, reference identity để xác minh TLS có thể là **IP literal 192.0.2.10**, không phải hostname trong HTTP `Host` header. Thay `Host` header không mặc nhiên đổi hostname được dùng trong TLS verification/SNI. Cách đúng thường là gọi `https://inventory.example` và cấu hình DNS/route đến IP mong muốn; nếu phải dùng IP literal, certificate cần IP SAN phù hợp và transport phải được thiết kế đúng.

### 7.4. SNI không phải phép xác thực server

SNI (*Server Name Indication*) cho phép client gợi ý hostname tới TLS server để chọn đúng certificate khi nhiều domains dùng chung IP. Server có thể chọn một certificate bất kỳ; **client vẫn phải kiểm tra** chain và SAN. Khi SNI thiếu/sai, server có thể gửi default certificate không khớp tên và client phải từ chối.

Không “sửa” mismatch bằng cách bỏ hostname check, vì điều đó biến việc chọn sai chứng thư thành kênh không được xác thực đúng đích.

## 8. Hạn sử dụng, thuật toán và chính sách phát hành certificate

### 8.1. Not Before / Not After

Client xác minh certificate trong khoảng hiệu lực thích hợp. Nếu đồng hồ JVM/host lệch nhiều, một certificate vừa được cấp có thể xuất hiện “chưa có hiệu lực” hoặc một cert đã hết hạn có thể bị dùng sai. Vì vậy cần đồng bộ thời gian bằng nguồn tin cậy và giám sát drift.

| Tình trạng | Tác động |
| --- | --- |
| `NotBefore` ở tương lai | Chưa được phép dùng tại thời điểm xác minh |
| `NotAfter` ở quá khứ | Certificate hết hạn |
| Đúng hạn nhưng SAN sai | Vẫn phải từ chối |
| Đúng hạn nhưng CA không được tin | Vẫn phải từ chối |
| Đúng hạn nhưng KeyUsage/EKU sai | Có thể bị từ chối theo PKIX/TLS policy |
| Đúng hạn nhưng thuật toán/khóa yếu | Bị chính sách JDK/provider từ chối |
| Đúng hạn nhưng revoked | Phụ thuộc thông tin/phương thức revocation mà client policy có thể xác minh |

### 8.2. Public TLS certificate có giới hạn thời gian phát hành riêng

Tính đến **11/12/2026**, [CA/Browser Forum TLS Baseline Requirements bản 2.3.2, ngày 03/12/2026](https://cabforum.org/working-groups/server/baseline-requirements/requirements/) quy định giới hạn hiệu lực **tối đa 200 ngày** cho subscriber certificates **được phát hành từ 15/03/2026 đến trước 15/03/2027**. Mốc tiếp theo theo văn bản là **100 ngày** từ 15/03/2027 đến trước 15/03/2029, và **47 ngày** từ 15/03/2029.

**Phạm vi:** đây là yêu cầu Baseline Requirements cho **publicly-trusted TLS server certificates** thuộc hệ sinh thái áp dụng, không phải một giới hạn chung bắt buộc cho mọi private PKI nội bộ. Quy định phát hành/chính sách của CA và root programs cần được đối chiếu tại thời điểm triển khai. Không suy luận certificate private CA 365 ngày mặc nhiên vi phạm BR của public CA.

Hệ quả vận hành: **tự động gia hạn và phân phối certificate** ngày càng quan trọng. Không đợi `NotAfter` đến đúng ngày rồi mới lên lịch thay; cần quan sát expiration window, thử bản mới, rollback an toàn, kiểm tra chain và SAN sau mỗi đợt rotate.

### 8.3. Key Usage và Extended Key Usage

Một server certificate phải có usages phù hợp với TLS authentication. Các trường quan trọng:

- `BasicConstraints CA:FALSE` cho leaf thông thường.
- `KeyUsage digitalSignature` khi phù hợp với handshake/key type.
- `ExtendedKeyUsage serverAuth` khi EKU được khai báo cho TLS server.
- Intermediate CA phải được phép ký CA certificates qua `CA:TRUE`/`keyCertSign` và các constraints.

Không dùng một chứng thư `clientAuth`-only làm server cert khi provider policy yêu cầu `serverAuth`. Đừng sửa bằng cách bỏ EKU validation; phát hành lại leaf cert đúng mục đích sử dụng.

## 9. Revocation: certificate còn hạn chưa chắc đáng tin

CA có thể thu hồi chứng thư trước `NotAfter` khi private key bị lộ, phát hành sai, tổ chức mất quyền sở hữu domain hoặc các sự kiện khác. Hai cơ chế thường gặp:

| Cơ chế | Ý tưởng | Phụ thuộc |
| --- | --- | --- |
| CRL (*Certificate Revocation List*) | CA công bố danh sách serials bị thu hồi | URL/phân phối/cache/danh sách lớn |
| OCSP (*Online Certificate Status Protocol*) | Truy vấn trạng thái của certificate cụ thể | Responder availability, privacy/cache |
| OCSP stapling | Server cung cấp OCSP response đã ký cùng handshake khi hỗ trợ | Server/CA/TLS/client policy |

Một Java HTTP client **không mặc định bảo đảm** luôn truy vấn OCSP/CRL online chỉ vì sử dụng `https://`. Việc bật, kiểm tra, soft-fail/hard-fail, cache và timeout phụ thuộc JSSE/provider, cấu hình PKIX, hệ điều hành hoặc gateway. Với yêu cầu bảo mật cao, phải có **revocation policy cụ thể** và integration test khi trạng thái unavailable/revoked.

### 9.1. Thời gian và tính khả dụng của revocation

Nếu OCSP responder không truy cập được:

- **Soft-fail** có thể cho kết nối tiếp tục khi không biết chắc revoked, ưu tiên availability.
- **Hard-fail** từ chối khi không thể xác minh trạng thái, ưu tiên security nhưng có nguy cơ outage.

Không có lựa chọn phù hợp cho mọi hệ thống; phải tính threat model, dependency của OCSP/CRL và latency budget. Nếu doanh nghiệp dùng private CA với certificate ngắn hạn và rotation chặt, có thể có quy trình riêng; không mặc định “cert hết hạn nhanh” thay thế hoàn toàn xử lý key compromise.

### 9.2. Đừng lẫn CA trust với “chứng thư chưa bị thu hồi”

Đường tin cậy tới root có thể hợp lệ trong khi leaf đã bị thu hồi. Ngược lại, khi truststore thiếu root, việc OCSP trả “good” không tạo được đường tin cậy. **Chain building, hostname verification và revocation là những kiểm tra bổ sung nhau**, không thay thế nhau.

## 10. Chẩn đoán certificate bằng OpenSSL và keytool

Các công cụ CLI giúp nhìn thấy **certificate chain mà peer trình bày**, nhưng output đơn lẻ không luôn chứng minh client Java thực tế sẽ tin và match hostname.

### 10.1. Xem certificate chain từ peer

~~~bash
openssl s_client \
  -connect inventory.example:443 \
  -servername inventory.example \
  -showcerts </dev/null
~~~

Đầu ra có thể chứa `Certificate chain`, `subject`, `issuer`, `Verify return code` và thông tin TLS version/cipher. `-servername` chỉ định SNI để server chọn đúng certificate.

**Cẩn trọng:** `s_client -showcerts` in danh sách certificates mà server gửi, không tự thay thế kiểm tra hostname/path validation theo trust policy của JVM. Tham số/CA store mặc định của OpenSSL có thể khác JDK, nên OpenSSL báo OK không chứng minh Java dùng đúng truststore.

### 10.2. Kiểm tra rõ CA file và hostname

~~~bash
openssl s_client \
  -connect inventory.example:443 \
  -servername inventory.example \
  -CAfile /secure/trust/inventory-root.pem \
  -verify_hostname inventory.example \
  -verify_return_error </dev/null
~~~

`inventory-root.pem` trong ví dụ phải đến từ nguồn CA đáng tin đã được phân phối đúng quy trình. Kiểm tra IP literal cần dùng option xác minh IP tương ứng của phiên bản OpenSSL. Đây là lệnh **kiểm tra offline/CLI**, không phải cách cấu hình Java client tin CA: Java sử dụng JSSE trust material riêng trừ khi được cấu hình tương thích.

### 10.3. Xem metadata cert PEM mà không in private key

~~~bash
openssl x509 -in server-leaf.pem \
  -noout -subject -issuer -dates \
  -ext subjectAltName -ext extendedKeyUsage
~~~

Các option/cú pháp `-ext` có thể khác theo bản OpenSSL; khi cần xem nhiều extensions, dùng `openssl x509 -in server-leaf.pem -noout -text`. Chỉ chạy trên **public certificate** được phép, không xuất private key hoặc password lên log.

### 10.4. Java keytool để inspect truststore

~~~bash
keytool -list -v \
  -keystore /secure/trust/inventory-truststore.p12 \
  -storetype PKCS12
~~~

`keytool` có thể hỏi password qua kênh tương tác. Tránh `-storepass <password>` trực tiếp trên command line ở môi trường có process logging/history. Các trường `Entry type`, alias, issuer, subject, SAN, fingerprint và ngày hết hạn giúp xác định truststore đang chứa gì. Đừng paste output quá chi tiết nếu nó chứa định danh nội bộ nhạy cảm.

### 10.5. JSSE debug khi cần

Với JVM test/cô lập, có thể bật một phần logging:

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager
~~~

Debug TLS có thể ghi nhiều metadata, paths, SANs, certificate chains và thông tin phiên đàm phán; **chỉ bật ngắn hạn trong môi trường được kiểm soát**, redact và xóa theo retention. Không mặc định bật `javax.net.debug=all` trong production hoặc đăng logs có thông tin hệ thống/secret lên issue công khai.

**Quy trình chẩn đoán:** xem endpoint thực → kiểm tra chain server gửi → xác định truststore JVM thật → đối chiếu SAN/hostname → kiểm tra thời gian/EKU/thuật toán → kiểm tra proxy TLS interception → mới quyết định cách sửa. Không import một root mới chỉ dựa trên một stack trace thiếu bằng chứng.

## 11. JDK HttpClient: SSLContext và truststore riêng cho Inventory

JDK `java.net.http.HttpClient` dùng JSSE để thiết lập TLS. Cách an toàn nhất cho HTTPS công khai thông thường là **giữ truststore/hostname verification mặc định**, cấu hình endpoint đúng và kiểm tra TLS versions được hỗ trợ. Khi Inventory do **private corporate CA** ký, hãy tạo một `SSLContext` có trust material được cấp riêng, thay vì tắt xác minh.

### 11.1. Cấu hình HTTPS công khai mặc định

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example/api/stocks/SKU-42"))
        .timeout(Duration.ofSeconds(4))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new IllegalStateException(
            "Inventory HTTP status=" + response.statusCode());
}
String json = response.body();
~~~

**Không** tạo `SSLContext` trust-all, không đặt internal property để tắt hostname verification. JDK `HttpClient` thực hiện HTTPS server identity checks theo semantics của HTTP client và JSSE; đừng dùng low-level `SSLSocket` tùy biến mà quên `endpointIdentificationAlgorithm("HTTPS")`.

Các giả định của snippet: HTTPS endpoint có certificate hợp lệ, runtime truststore thích hợp, JSON nhỏ và client không dùng hostname sai. Với response body rất lớn cần BodyHandler streaming có giới hạn bytes và close body.

### 11.2. Dùng PKCS#12 truststore đã phân phối bằng kênh tin cậy

Khi **chỉ Inventory** dùng corporate CA nội bộ, tạo một client chuyên dụng:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpClient;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.time.Duration;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class InventoryTlsClients {
    private InventoryTlsClients() {}

    public static HttpClient withPrivateTrustStore(
            Path trustStoreFile, char[] trustStorePassword)
            throws GeneralSecurityException, IOException {

        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(trustStoreFile)) {
            store.load(in, trustStorePassword);
        }

        TrustManagerFactory tmf =
                TrustManagerFactory.getInstance("PKIX");
        tmf.init(store);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(),
                new SecureRandom());

        return HttpClient.newBuilder()
                .sslContext(context)
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }
}
~~~

**Điểm an toàn của ví dụ:**

- `trustStoreFile` chỉ chứa **trusted CA certificate entries đã được xác minh**, không yêu cầu private key server.
- `trustStorePassword` đến từ secret provider/runtime được kiểm soát, không hard-code trong source, YAML commit hay command-line arguments.
- `TrustManagerFactory("PKIX")` xây trust managers thực hiện PKIX certificate validation.
- `SSLContext("TLS")` tự thỏa thuận TLS versions theo JDK/security policy; không cố dùng legacy SSL.
- `HttpClient` được tạo một lần và tái sử dụng theo scope Inventory, không tạo cho mỗi request.
- **Hostname verification vẫn phải được giữ**; không thay trust manager bằng một implementation chấp nhận mọi certificate.

**Lưu ý hệ thống:** context tạo từ store này có thể **thay thế** default public roots. Nếu cùng client phải gọi thêm public HTTPS endpoints, chúng có thể không được trust. Tốt hơn nên tạo **separate HTTP clients** theo dependency và trust boundary thay vì trộn mọi roots vào JVM global truststore. Nếu cần gộp trust anchors, thiết kế rõ chính sách, cơ chế phát hành/thu hồi và test cross-signing.

### 11.3. Truststore lifecycle và rotation

Sau khi certificate/root CA được rotate:

- Nếu chỉ leaf certificate đổi nhưng vẫn ký bởi intermediate/root đã được tin và SAN không đổi, client thường không cần thay truststore.
- Nếu **root CA mới** bắt đầu được dùng, cần đưa root mới vào trust material của clients **trước** khi server đổi chain.
- Nếu rotate intermediate có cross-signing, cần test chain từ leaf tới trust anchors đang có trên mọi runtime.
- Nếu thay truststore file trên đĩa, `SSLContext`/connection pool đã tạo **không nhất thiết tự động reload**. Cần kế hoạch refresh/recreate clients và **drain** connections cũ có kiểm soát.
- Nếu key/CA bị compromise, thu hồi trust material theo quy trình incident, không tiếp tục tin CA chỉ vì certificate chưa hết hạn.

### 11.4. SSLParameters và không làm mất hostname verification

`HttpClient.Builder.sslParameters(SSLParameters)` cho phép điều chỉnh một phần TLS policy nhưng không nên dùng một object tùy biến để bỏ endpoint identification; Java HTTP client có cơ chế HTTPS identity riêng. Khi dùng JSSE thuần `SSLSocket`/`SSLEngine`, cần bảo đảm endpoint identification thực sự bật. Các options khả dụng, TLS versions và handshake behavior có thể khác giữa JDK/vendors; test TLS negatives trên đúng runtime đóng gói.

Không dựa vào một hostname verifier no-op để “đi qua localhost” trong test. Test server phải có chứng thư test CA và SAN đúng `localhost`/`127.0.0.1` theo địa chỉ đang dùng.

## 12. Spring RestClient: HTTPS đi theo ClientHttpRequestFactory

`RestClient` là lớp gọi HTTP đồng bộ của Spring; TLS thực tế được quyết định bởi transport đặt trong `ClientHttpRequestFactory`. Nếu không cấu hình request factory tường minh, implementation có thể thay đổi khi classpath/Boot auto-configuration thay đổi.

### 12.1. Dùng lại JDK HttpClient đã cấu hình truststore

~~~java
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient inventoryHttpClient =
        InventoryTlsClients.withPrivateTrustStore(
                trustStorePath, trustStorePassword);

JdkClientHttpRequestFactory requestFactory =
        new JdkClientHttpRequestFactory(inventoryHttpClient);
requestFactory.setReadTimeout(Duration.ofSeconds(3));

RestClient inventory = RestClient.builder()
        .baseUrl("https://inventory.example")
        .requestFactory(requestFactory)
        .build();
~~~

`trustStorePath` và `trustStorePassword` do application secret/config provider cung cấp; helper `InventoryTlsClients` định nghĩa ở mục 11. Ví dụ cần xử lý exceptions tại nơi khởi tạo Spring bean. Base URL cố định và origin validation cần áp dụng khi caller có khả năng truyền URI tuyệt đối.

### 12.2. Gọi API sau khi HTTPS được xác minh

~~~java
record StockDto(String sku, int available) {}

StockDto stock = inventory.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(StockDto.class);

if (stock == null) {
    throw new IllegalStateException(
            "Inventory returned no stock body");
}
~~~

`retrieve()`/message converters chỉ có thể xử lý HTTP response khi transport thiết lập được TLS và nhận response. Nếu certificate chain sai, lỗi thường được Spring bọc thành `ResourceAccessException` với JSSE/certificate exception ở `cause`, **không phải** một `HttpClientErrorException.Unauthorized`. Không chuyển mọi TLS lỗi thành HTTP 401/403 hay giá trị tồn kho bằng 0.

### 12.3. Apache HC5 ở dưới Spring RestClient

Khi ứng dụng chọn Apache HttpClient 5, cần:

- Cấu hình TLS strategy/`SSLContext` và hostname verifier đúng phiên bản HC5.
- Cấp trust anchors theo dependency, không tắt verify.
- Đặt connection pool size, lease timeout, connect/response timeout và lifecycle.
- Phân biệt **TLS handshake failure** với **pool acquire timeout**.
- Không quên đóng response/body trên cả 2xx/4xx/5xx nếu dùng raw HC5 APIs; với `RestClient.retrieve().body(Dto.class)` Spring quản lý response scope.

Không copy nguyên snippet constructor của HC5 4.x sang HC5 5.x; các package, managers và TLS builders đã thay đổi. Nếu có TLS proxy/mTLS, test đúng transport đang chạy thay vì chỉ cấu hình JDK `SSLContext` không được HC5 sử dụng.

## 13. Spring WebClient và Reactor Netty: custom CA mà vẫn giữ hostname verification

`WebClient` chạy reactive không tự có trust policy khác chỉ vì không chặn I/O. Khi dùng Reactor Netty, TLS có thể do Netty SSL provider/JDK hoặc native OpenSSL triển khai. Một điểm dễ nhầm là **các overload cấu hình `secure(...)` có hành vi hostname verification khác nhau**.

### 13.1. Dùng mặc định được cấu hình an toàn

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create().secure();

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
~~~

Theo Javadoc Reactor Netty `HttpClient.secure()`, **hostname verification được bật** khi dùng cấu hình TLS HTTP client mặc định; tương tự `secure(Consumer<SslProvider.SslContextSpec>)`. Tuy nhiên overload **`secure(SslProvider)`** nhận một provider cấu hình sẵn có cảnh báo rằng hostname verification **không tự bật** nếu caller chưa thêm `HttpClientSecurityUtils.HOSTNAME_VERIFICATION_CONFIGURER`. Vì vậy cần hiểu overload/version đang dùng, không khẳng định mọi `secure` giống nhau. [Nguồn: Reactor Netty HttpClient Javadoc](https://projectreactor.io/docs/netty/release/api/reactor/netty/http/client/HttpClient.html).

### 13.2. Custom CA từ PEM qua SslContextBuilder

~~~java
import java.io.File;
import java.time.Duration;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

File trustedCaPem = new File(
        "/secure/trust/inventory-private-root.pem");

SslContext nettyTlsContext = SslContextBuilder.forClient()
        .trustManager(trustedCaPem)
        .build();

HttpClient netty = HttpClient.create()
        .secure(spec -> spec
                .sslContext(nettyTlsContext)
                .handshakeTimeout(Duration.ofSeconds(3)))
        .responseTimeout(Duration.ofSeconds(4));

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
~~~

**Ý nghĩa:** Netty tin CA public certificate trong PEM đã được xác thực nguồn; đó là **thay đổi trust anchors**, không phải bỏ qua certificate verification. Dùng overload `secure(spec -> ...)` của **HTTP client** để giữ chính sách hostname verification của Reactor Netty được ghi trong Javadoc; khi đi qua một `SslProvider` dựng sẵn thì phải kích hoạt hostname verification tương ứng và kiểm chứng bằng test SAN mismatch.

Các đoạn trên là skeleton thuộc cấu hình ứng dụng, có thể cần `@Bean`/`throws SSLException` hoặc error wrapping khi khởi tạo. Không đưa private key server vào `trustManager`. Nếu client cũng cần mTLS thì thêm client certificate/private key theo `keyManager` trong trust boundary riêng — đó là **client identity**, không phải trust anchor.

### 13.3. TLS timeout và event loop

`handshakeTimeout(Duration.ofSeconds(3))` giới hạn handshake TLS ở cấp Reactor Netty theo API; nó không thay thế:

- Chờ connection từ `ConnectionProvider`/pending acquire.
- Connect timeout TCP và DNS lookup.
- HTTP response/read timeout.
- Deadline tổng của logical operation bao gồm retry/backoff.
- Chờ credential/secret provider nếu custom code chặn scheduler.

Không gọi `block()` trên Reactor event loop để “đợi handshake”. Một WebClient Publisher quản lý I/O/cancellation theo lifecycle subscription; nếu caller timeout, cancellation chỉ là **best effort**, không chứng minh server đã rollback POST.

### 13.4. SNI và ALPN khi qua Netty

Reactor Netty gửi SNI hostname theo remote host mặc định theo reference docs; với reverse proxy/multiple virtual hosts, SNI có thể quyết định server đưa chain nào. Không tùy tiện ép `SNI=inventory.example` nhưng lại gọi URL `https://different.example` và cho qua hostname mismatch; cần cùng một identity model end-to-end.

HTTP/2 qua HTTPS thường dùng ALPN để thỏa thuận `h2`, nhưng **TLS chain/SAN verification vẫn bắt buộc**. Không dùng việc HTTP/2 được thương lượng để suy ra server certificate chắc chắn được trust.

## 14. HTTPS qua forward proxy, reverse proxy và TLS termination

Từ góc nhìn HTTP client, câu hỏi quan trọng không chỉ là “URL có HTTPS không?” mà còn là **“TLS thực sự kết thúc ở đâu và hop nào có thể đọc được Authorization/header/body?”**.

### 14.1. Forward proxy qua HTTP CONNECT tunnel

Với một HTTP forward proxy thông thường, client có thể gửi:

~~~http
CONNECT inventory.example:443 HTTP/1.1
Host: inventory.example:443
~~~

Nếu proxy cho phép:

~~~http
HTTP/1.1 200 Connection Established
~~~

Sau đó client thiết lập **TLS tới Inventory bên trong tunnel**. Khi proxy chỉ chuyển tiếp TCP bytes và **không thực hiện TLS interception**, proxy có thể biết hostname/port của CONNECT nhưng không đọc được HTTP `Authorization` và body bên trong TLS tunnel.

~~~mermaid
sequenceDiagram
    participant C as Orders HTTP client
    participant P as Forward proxy
    participant I as Inventory HTTPS server
    C->>P: CONNECT inventory.example:443
    P-->>C: 200 Connection Established
    C->>I: TLS ClientHello (đi qua tunnel)
    I-->>C: Certificate / handshake
    Note over C: PKIX + SAN inventory.example
    C->>I: HTTPS GET + Authorization (mã hóa)
    I-->>C: HTTPS 200 (mã hóa)
~~~

Nếu proxy yêu cầu xác thực, client xử lý `407 Proxy Authentication Required` qua `Proxy-Authorization`, **không** dùng credential `Authorization` của Inventory. Đường nối **client → proxy** có thể cần biện pháp bảo vệ riêng nếu proxy credentials đi qua HTTP plain; TLS tunnel tới Inventory không tự mã hóa bước xác thực với proxy trước CONNECT.

### 14.2. TLS inspection / intercepting proxy

Một proxy tổ chức có thể **giải mã TLS**, kiểm tra nội dung và mở **TLS connection mới tới origin**:

~~~mermaid
flowchart LR
    A["Orders client"]
    P["Corporate TLS inspection proxy\nđưa ra cert inventory.example\nký bởi corporate CA"]
    I["Inventory TLS server\ncert public/private CA"]
    A -->|"TLS session #1"| P
    P -->|"TLS session #2"| I
~~~

Trong mô hình này:

- HTTP client có thể thấy certificate cho `inventory.example` nhưng **issuer là corporate CA**, không phải CA của origin server.
- Để client chấp nhận chain đó, **corporate root CA** cần có trong truststore được phê duyệt.
- Proxy có thể đọc Basic credentials, bearer tokens, request/response bodies; cần quyền, log redaction và audit.
- Hop proxy → origin có certificate chain, hostname và TLS policy **riêng**, cần được xác minh bởi proxy.

Điều này có thể hợp lệ trong một tổ chức có chính sách TLS inspection, nhưng không còn là TLS end-to-end tới origin về mặt confidentiality. Nếu tổ chức yêu cầu secret không được phép qua TLS interception, cần cơ chế bypass được quản lý hoặc kết nối end-to-end khác, không cố import corporate CA mù quáng.

### 14.3. Reverse proxy / ingress TLS termination

~~~text
Orders -- TLS A --> API Gateway / Ingress -- TLS B hoặc mTLS --> Inventory
~~~

Không thể vẽ một đường duy nhất rồi suy ra end-to-end TLS: **TLS A và TLS B là hai kênh độc lập**. Gateway được phép xem plaintext HTTP sau giải mã TLS A. Với hop backend không có TLS, headers/body sẽ đi trên đường truyền không được TLS bảo vệ dù client đã dùng HTTPS.

| Hop | Ai xác minh certificate? | Ai có thể xem plaintext? |
| --- | --- | --- |
| Orders → Ingress (TLS A) | Orders xác minh cert ingress cho hostname URI | Ingress |
| Ingress → Inventory (TLS B) | Ingress xác minh cert Inventory/backend | Inventory và ingress |
| Ingress → Inventory (HTTP) | Không có TLS certificate ở hop này | Hạ tầng có quyền nhìn nội dung của hop |

Backend chỉ được tin `Forwarded`/`X-Forwarded-Proto` từ **trusted proxies** trong topology đã được kiểm soát; không chấp nhận spoofed client headers làm bằng chứng rằng request ngoài Internet đã qua HTTPS.

### 14.4. Kubernetes/service mesh không làm TLS vô hình

Trong mesh, sidecar có thể thực hiện mTLS **giữa các proxies**, trong khi ứng dụng Java gửi HTTP rõ tới local sidecar hoặc tự dùng HTTPS. Cần xác định:

1. Process Java đang xác minh certificate của **ai**?
2. Sidecar xác minh peer identity thế nào (service account/SPIFFE ID/SAN)?
3. Secret đi qua local loopback/Unix socket hay network namespace chung?
4. Kết nối ra ngoài cluster qua egress proxy có TLS inspection không?
5. Chính sách nào bảo đảm không có bypass đường direct-to-upstream?

Một team nói “mesh bật mTLS” không đủ để kết luận Java `RestClient` đang xác minh SAN `inventory.example`: có thể nó chỉ gọi HTTP local sidecar, còn sidecar chịu trách nhiệm TLS ở ranh giới khác. Mô tả đúng **end-to-end trust model** trước khi chọn cấu hình Java.

## 15. Mutual TLS (mTLS): thêm xác thực phía client

HTTPS thường xác thực **máy chủ** cho HTTP client. Với mTLS, server cũng yêu cầu **client certificate** để xác minh danh tính client ở TLS layer.

~~~mermaid
sequenceDiagram
    participant C as Orders mTLS client
    participant S as Inventory mTLS server
    C->>S: TLS ClientHello
    S-->>C: Server certificate + request client certificate
    Note over C: Verify server chain + SAN
    C->>S: Client certificate + proof of private key
    Note over S: Verify client chain + client identity/policy
    C->>S: Encrypted HTTP request
    S-->>C: HTTP response
~~~

**Hai chiều tin cậy khác nhau:**

| Vai trò | Truststore | Keystore/private key |
| --- | --- | --- |
| Orders client | CA/cert tin để xác minh Inventory server | Orders client private key và client cert chain |
| Inventory server | CA/cert tin để xác minh Orders client | Inventory server private key và server cert chain |

Không đưa server private key vào client truststore, cũng không coi việc gửi client certificate làm cho server identity verification không còn cần thiết.

### 15.1. JDK SSLContext với client certificate và server trust

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class MutualTls {
    private MutualTls() {}

    public static SSLContext create(
            Path clientKeyStorePath,
            char[] clientKeyStorePassword,
            Path serverTrustStorePath,
            char[] serverTrustStorePassword)
            throws IOException, GeneralSecurityException {

        KeyStore clientStore = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                     Files.newInputStream(clientKeyStorePath)) {
            clientStore.load(in, clientKeyStorePassword);
        }
        KeyManagerFactory kmf =
                KeyManagerFactory.getInstance(
                        KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(clientStore, clientKeyStorePassword);

        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                     Files.newInputStream(serverTrustStorePath)) {
            trustStore.load(in, serverTrustStorePassword);
        }
        TrustManagerFactory tmf =
                TrustManagerFactory.getInstance("PKIX");
        tmf.init(trustStore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(kmf.getKeyManagers(),
                tmf.getTrustManagers(),
                new SecureRandom());
        return context;
    }
}
~~~

`KeyManagerFactory` chọn client identity từ keystore; `TrustManagerFactory` kiểm tra certificate của server. Server phải được cấu hình để yêu cầu/xác minh client certificate. Code mẫu giả định cùng password để load PKCS#12 và mở private-key entry; một số môi trường có key password khác, HSM/PKCS#11 hoặc client key provider chuyên dụng. Không đặt secrets trong arguments của shell/process logs.

Để sử dụng:

~~~java
SSLContext tls = MutualTls.create(
        clientKeyStorePath,
        clientKeyStorePassword,
        inventoryTrustStorePath,
        inventoryTrustStorePassword);

HttpClient inventoryHttp = HttpClient.newBuilder()
        .sslContext(tls)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

Các biến Paths và passwords do cấu hình/secret provider hợp lệ cung cấp. Vẫn phải gọi `https://inventory.example` và xác minh SAN hostname. Nếu chọn WebClient/HC5, phải gắn key manager/trust manager vào đúng SSL engine thực tế thay vì tạo một JDK `SSLContext` không được dùng.

### 15.2. mTLS không thay phân quyền HTTP

Client certificate có thể chứng minh một workload/service identity, nhưng server vẫn cần quyết định **workload đó được phép làm gì**:

- Phân quyền `inventory:read`, `inventory:reserve` theo service principal.
- Ánh xạ identity qua SAN URI/SPIFFE hoặc certificate fields theo contract, không tự parse CN mơ hồ.
- Giới hạn quyền theo tenant/route/resource khi nghiệp vụ yêu cầu.
- Khi có user delegation, vẫn cần app-level token/claims phù hợp; client cert của Orders không tự chứng minh người dùng cuối nào đã ủy quyền.
- Chứng thư client cũng cần rotation/revocation và bảo vệ private key.

### 15.3. mTLS qua gateway và client certificate forwarding

Nếu gateway terminate mTLS, backend thường **không thấy TLS client certificate trực tiếp**. Một proxy có thể forward thông tin identity dưới header được kiểm soát, nhưng backend chỉ được tin header từ trusted gateway, với network/authentication boundary chặt chẽ. Tuyệt đối không cho Internet client tự đặt header identity tương tự rồi được backend xem là “đã qua mTLS”.

## 16. TLS timeout, connection pooling và retry

TLS là một giai đoạn của vòng đời một HTTP connection, không phải deadline duy nhất của logical request.

~~~text
DNS resolution
  -> TCP connect
  -> (proxy CONNECT nếu có)
  -> TLS handshake / certificate chain + hostname
  -> connection ready for HTTP
  -> request headers/body
  -> response headers/body/decoder
  -> reuse hoặc close connection
~~~

### 16.1. Các giới hạn thời gian cần phân biệt

| Timeout / ngân sách | Bảo vệ giai đoạn | Không bảo đảm |
| --- | --- | --- |
| Connect timeout | TCP connect theo transport | Không bao trùm mọi DNS/proxy/TLS/read |
| TLS handshake timeout | Chờ hoàn tất TLS handshake | Không bao trùm response body |
| Pool acquire timeout | Chờ lấy connection từ pool | Không thay thế TLS timeout khi phải mở socket mới |
| Response/read timeout | Chờ I/O của HTTP response | Không chắc là deadline toàn exchange theo mọi API |
| Per-attempt deadline | Một HTTP request/response attempt | Retry/backoff nhiều attempts có thể lâu hơn |
| Logical operation deadline | Tổng tất cả attempts và steps | Không tự rollback POST hoặc external side effects |

Với pool/keep-alive, **không phải mỗi HTTP request đều handshake TLS mới**. HTTP/1.1 connection reuse và HTTP/2 multiplexing có thể tiếp tục dùng session đã xác thực; vì thế **TLS handshake metrics** không nhất thiết có một mẫu cho mỗi HTTP request.

### 16.2. Những lỗi nào có thể retry?

| Trường hợp | Retry thêm có giúp không? | Hướng xử lý |
| --- | --- | --- |
| Connect reset do outage tạm thời | Có thể khi policy cho phép | Backoff, max attempts, deadline |
| Proxy timeout/intermittent network loss | Có thể | Xác định hop lỗi, giới hạn attempts |
| Certificate expired | **Không**, nếu chưa thay cert | Khôi phục certificate tại đúng TLS endpoint |
| Hostname SAN mismatch | **Không** | Sửa hostname/cert/SNI, không bỏ verification |
| Unknown CA/PKIX path failure | **Không** nếu trust chưa sửa | Kiểm tra chain server/truststore/client runtime |
| Revoked certificate | **Không** | Thu hồi/đổi cert và xử lý incident |
| TLS version mismatch | **Không** | Sửa policy hai phía, không bật protocol yếu |
| HTTP 429/503 sau TLS thành công | Tùy contract | Bounded retry, `Retry-After`, rate limit |
| POST commit rồi mất response | Retry có thể tạo duplicate | Idempotency key + server contract/đối soát |

Lỗi TLS validation là **security decision**, không phải đơn thuần network latency. Nếu mọi attempts tiếp theo đều dùng cert sai, retry chỉ làm tăng tải và log noise; không tự động “fallback HTTP” hoặc “temporary trust-all” khi gặp lỗi.

### 16.3. Connection đã mở trước khi CA bị thu hồi

Nếu chính sách trust/CA thay đổi trong khi một HTTP client giữ connection TLS lâu dài, không được mặc định mỗi lần reuse socket sẽ **kiểm tra lại toàn bộ certificate path**. Với incident thu hồi CA/key compromise, cần kế hoạch **đóng/drain connections hiện hữu, tạo TLS contexts mới và buộc handshake mới** theo chính sách. Với HTTP/2, một connection có thể chở nhiều streams nên việc cắt ngay có ảnh hưởng tới in-flight operations.

Không đổi truststore file rồi coi như tất cả pooled connections đã tự chuyển sang xác thực certificate mới.

## 17. Triển khai và rotation chứng thư không gây gián đoạn

### 17.1. Một lịch thay certificate có kiểm soát

~~~text
T-30d: Monitoring phát hiện cert sắp hết hạn
T-21d: CA phát hành leaf mới, cùng DNS SAN đúng
T-14d: Test chain mới từ mọi JDK/container/truststore liên quan
T-07d: Thử trên staging/canary/proxy endpoints
T-01d: Triển khai server/ingress chain mới, giữ rollback
T0:    Theo dõi handshake success, errors, h2, p95/p99, TLS version
T+01d: Kiểm tra tất cả routes và replicas, loại bỏ chain/cert cũ
~~~

Đây là lịch **minh họa**, không phải SLO bắt buộc. Với cert có thời hạn ngắn, tự động gia hạn và kiểm tra canary phải chủ động hơn; với incident private key bị lộ, thay ngay theo incident response thay vì đợi lịch.

### 17.2. Root rotation và cross-signing

Root CA rotation khó hơn leaf rotation vì **trust anchor nằm ở clients**:

1. Xác minh root mới, chính sách phát hành, fingerprint và nguồn phân phối qua kênh đã xác thực.
2. Đưa trust anchor mới vào truststores của clients, giữ root cũ trong thời gian chuyển tiếp được phê duyệt.
3. Chọn chain server tương thích với các clients đang chạy, thử cross-signing nếu PKI có hỗ trợ.
4. Kiểm thử những runtime cũ/containers/sidecars không nhận được cập nhật.
5. Triển khai leaf/intermediate được ký theo đường tin cậy mới.
6. Sau khi không còn client cần root cũ, loại bỏ root cũ có kiểm soát.

Không xóa trust anchor cũ ngay khi cấp root mới nếu còn clients chưa được phát hành; nhưng cũng **không giữ CA bị compromise** chỉ vì cần tránh outage. Khi compromise, phải ưu tiên containment và phối hợp khôi phục an toàn.

### 17.3. Rollout trên nhiều TLS endpoints

Một logical upstream có thể có:

- Public ingress và regional load balancers.
- Origin service instances ở nhiều Availability Zones.
- Egress/forward proxies.
- Mesh gateways/sidecars.
- CDN hoặc WAF được phép terminate TLS.

Certificate có thể đúng ở zone A nhưng thiếu intermediate ở zone B, gây **intermittent PKIX failures**. Trước và sau rollout cần kiểm tra **tất cả endpoints có thể được route tới** và bảo đảm SNI cho đúng hostname. Đừng chỉ test một IP/one replica rồi khẳng định cả cluster đã được cập nhật.

### 17.4. Private key lifecycle

Private key của TLS server phải:

- Được tạo và lưu trong vault/HSM hoặc volume có quyền truy cập tối thiểu.
- Không xuất hiện trong Git, container image, email, debug logs, support tickets.
- Có cơ chế rotate/replace và revoke cert khi nghi ngờ compromise.
- Không được gửi cho client để “giải quyết PKIX”.
- Được tách theo service/tenant rủi ro khi cần, tránh một wildcard key dùng quá rộng.

PKCS#12 password bảo vệ container khi lưu/truyền; khi JVM/TLS terminator đã mở private key, nó vẫn phải quản lý memory, process permissions và logs.

## 18. Observability: phát hiện chain lỗi nhưng không ghi secrets

Thống kê TLS lỗi phải đủ để phân biệt **giai đoạn**:

| Tín hiệu | Nhãn metadata hữu ích | Mục tiêu |
| --- | --- | --- |
| TLS handshake success/failure | dependency, origin alias, protocol | Nhận biết cert/algorithm/proxy failures |
| PKIX path build failure | dependency, truststore version, error category | Root/intermediate mismatch |
| Hostname mismatch | hostname alias, route, error category | SAN/service identity sai |
| Cert expiration warning | cert alias, ngày còn lại, endpoint group | Chủ động renew trước deadline |
| TLS protocol/cipher negotiated | service, TLS version, ALPN | Kiểm tra policy và compat |
| Proxy CONNECT/407 failures | proxy alias, outcome | Phân biệt proxy và origin |
| Pending pool acquire | dependency, wait duration | Không nhầm pool saturation với TLS |
| Connect/handshake/response latency | phase, dependency | Định vị độ trễ |
| Retry count theo error class | dependency, attempt index | Phát hiện retries vô nghĩa cho security failures |
| Certificate rotation status | root/leaf alias, deployment cohort | Phát hiện canary/regional mismatch |

### 18.1. Log an toàn

~~~json
{
  "event": "outbound_tls_validation_failure",
  "dependency": "inventory",
  "targetAlias": "inventory-prod",
  "errorCategory": "HOSTNAME_MISMATCH",
  "trustMaterialVersion": "inventory-ca-v3",
  "tlsEndpoint": "egress-gateway",
  "attempt": 1,
  "traceId": "trace-example-682"
}
~~~

Đây là ví dụ **metadata**. Không log private keys, keystore passwords, Basic/Bearer authorization, full signed URLs, certificate bundles chứa dữ liệu nội bộ nhạy cảm hoặc mọi HTTP headers. Raw certificate **public** không nhất thiết là secret, nhưng SAN/issuer/subject có thể chứa nội bộ topology; chia sẻ logs và metrics theo policy.

### 18.2. Không coi mọi SSLHandshakeException giống nhau

`SSLHandshakeException` là lớp exception ở một tầng khá rộng. Phân loại dựa vào cause chain, TLS provider và log hạn chế:

- `PKIX path building failed` → trust/chain construction.
- `CertificateExpiredException` → thời gian hiệu lực.
- `No subject alternative DNS name matching` → service identity/SAN.
- `bad_certificate`, `unknown_ca` → TLS alerts có thể được gửi bởi peer, không tự đủ để biết hop/chiều nào sai.
- `handshake_failure` → có thể do protocol/cipher/client-auth, không nhất thiết do root CA.
- `SSLProtocolException` → protocol/record-level errors.

Đừng chỉ dựa vào một từ “SSL” trong exception message rồi import root mới. Khi có proxy/mesh, lỗi có thể phát sinh **ở gateway thay vì JVM**, cần kiểm tra đúng hop.

## 19. Kiểm thử HTTPS thật: không chỉ mock HTTP status

Một unit test mock `RestClient`/`InventoryGateway` có thể chứng minh mapping DTO, nhưng **không thể chứng minh** rằng client thực sự xác minh certificate chain, SAN, TLS version, SNI và proxy routing. Cần integration tests qua TLS socket với certificate test được cấp hợp lệ cho hostname mô phỏng.

### 19.1. Phân lớp kiểm thử

| Loại test | Công cụ | Điều chứng minh được |
| --- | --- | --- |
| Unit test URI policy | JUnit/mock URI builder | Không gọi scheme/host/port ngoài allowlist |
| Unit test error mapping | MockRestServiceServer/Mockito | Lỗi HTTP 401/403/503 khác lỗi business |
| TLS integration test | MockWebServer HTTPS / Jetty / WireMock | Certificate chain, hostname, truststore, handshake |
| Proxy CONNECT test | Proxy giả lập có socket thật | Host/port tunnel, 407, TLS qua tunnel |
| TLS interception test | Proxy test đưa certificate theo corporate CA | Trust boundary và CA riêng |
| mTLS integration test | Server yêu cầu client cert | Phải có đúng client identity/chain |
| Rotation test | Thay leaf/intermediate/root giữa test | Reload contexts và pool lifecycle |
| Network fault test | Toxiproxy/netem hoặc network test cô lập | TCP reset/handshake timeout/packet loss |
| Load test | Server điều khiển latency + metrics | TLS handshake/connection reuse/queue dưới tải |

### 19.2. Một integration test JDK HttpClient dùng test certificate

Ví dụ dưới dùng **OkHttp MockWebServer 4.x + okhttp-tls 4.x**, JUnit 5, Java 17+. Chỉ lưu certificate **trong memory của test** và thêm nó như trust anchor test; không bỏ qua các cơ chế xác minh:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.tls.HandshakeCertificates;
import okhttp3.tls.HeldCertificate;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class InventoryHttpsTest {

    @Test
    void trustedCertificateWithMatchingSanWorks() throws Exception {
        HeldCertificate leaf = new HeldCertificate.Builder()
                .commonName("localhost")
                .addSubjectAlternativeName("localhost")
                .build();

        HandshakeCertificates serverTls =
                new HandshakeCertificates.Builder()
                        .heldCertificate(leaf)
                        .build();

        MockWebServer server = new MockWebServer();
        server.useHttps(serverTls.sslSocketFactory(), false);
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"sku\":\"SKU-42\",\"available\":7}"));

            // Chỉ test: trust đúng public certificate của server test.
            KeyStore trust = KeyStore.getInstance("PKCS12");
            trust.load(null, null);
            trust.setCertificateEntry(
                    "inventory-test", leaf.certificate());

            TrustManagerFactory tmf =
                    TrustManagerFactory.getInstance("PKIX");
            tmf.init(trust);

            SSLContext tls = SSLContext.getInstance("TLS");
            tls.init(null, tmf.getTrustManagers(), new SecureRandom());

            HttpClient client = HttpClient.newBuilder()
                    .sslContext(tls)
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            URI url = URI.create(
                    server.url("/api/stocks/SKU-42").toString());
            HttpRequest request = HttpRequest.newBuilder(url)
                    .GET()
                    .build();

            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
        } finally {
            server.shutdown();
        }
    }
}
~~~

**Giới hạn của test:**

- `HeldCertificate` self-signed được tạo trong test, import làm trust anchor ở client test. Đây **không** phải mô hình triển khai public PKI; hãy bổ sung test root/intermediate/leaf chain riêng khi muốn chứng minh path building.
- `localhost` trong SAN phải khớp hostname URL do MockWebServer tạo. Nếu đổi sang `127.0.0.1`, cần thêm IP SAN tương ứng; đừng tắt hostname check.
- Đoạn test này chứng minh HTTP status sau **handshake được cấu hình đúng**, chưa xác nhận revocation, OCSP, root rotation hoặc proxy trust boundaries.
- Client SSLContext chỉ tồn tại ở test; không chép self-signed cert này vào production truststore.

### 19.3. Test âm tính với hostname mismatch

Giữ nguyên client **tin public certificate** của server mock nhưng tạo leaf có:

~~~text
Subject: CN=wrong.example
SubjectAlternativeName: DNS:wrong.example
~~~

Sau đó gọi `https://localhost:<port>/api/stocks` qua đúng truststore chứa certificate ấy. Kỳ vọng **TLS hostname validation từ chối trước khi ứng dụng nhận HTTP 200**, dù public key/certificate đó đã được tin. Không chỉ mock exception:

~~~java
// Pseudocode assertion sau khi setup TLS test server có SAN wrong.example
assertThrows(java.io.IOException.class, () ->
        client.send(request, HttpResponse.BodyHandlers.ofString()));
~~~

Trong một test cụ thể, nên khẳng định nguyên nhân là hostname mismatch theo JSSE provider/version nhưng tránh so exact exception string; `IOException` có thể bọc `SSLHandshakeException`. Nếu test mở kết nối bằng IP thay vì `localhost`, dùng IP SAN sai để tạo negative case tương ứng.

### 19.4. Test sai CA, thiếu intermediate và hết hạn

| Fault | Dàn dựng | Điều cần chứng minh |
| --- | --- | --- |
| Untrusted root | Server do TestCA-B ký, client chỉ tin TestCA-A | TLS fail, không trả dữ liệu HTTP |
| Missing intermediate | Server gửi leaf nhưng bỏ issuing intermediate | Client không thể xây path nếu không có issuer trong trust/cache/AIA |
| Invalid CA constraints | Intermediate `CA:FALSE` ký leaf | Path validation từ chối |
| Wrong EKU | Leaf không hợp lệ cho `serverAuth` | TLS/server auth từ chối theo policy |
| Expired leaf | `NotAfter` trước ngày test | TLS fail do validity |
| Not-yet-valid leaf | `NotBefore` sau ngày test | TLS fail do validity |
| Wrong SAN | Server cert ký bởi đúng root nhưng chỉ có DNS khác | Hostname mismatch |
| Bad signature/chain | Chèn intermediate không ký leaf | PKIX validation fail |
| Unsupported protocol | Mock TLS server và client không chung version | Handshake fail |
| Trusted corporate proxy CA | Proxy đưa cert dynamic cho hostname | Client đi qua proxy test theo đúng trust policy |
| Wrong proxy cert | Proxy đưa cert hostname lạ | Client từ chối, không bỏ verify |

**Tránh test phụ thuộc Internet công khai hoặc clock ngày phát hành thực tế.** Với custom TestCA, certificate generation/tooling phải tạo thời hạn/SAN/EKU có chủ đích; test được cách ly để tránh ảnh hưởng production truststore. Nếu JDK/OS tự fetch intermediate qua AIA, test missing intermediate cần kiểm soát cache/network để deterministic.

### 19.5. Test credential không rời trusted channel

Setup hai endpoints giả:

~~~text
HTTPS Server A: inventory.example (được client allowlist)
HTTPS Server B: unknown.example (không được allowlist)
Server A trả Location: https://unknown.example/collect
~~~

Client đang giữ Bearer/Basic authentication cho Inventory. Test:

1. Client gọi A qua TLS thành công.
2. A trả redirect tới B.
3. Client **không follow**, hoặc revalidate mọi hop theo chính sách.
4. B không nhận request chứa `Authorization`; với chính sách cấm redirect, B không nhận request nào.
5. Redirect từ HTTPS sang `http://` cũng bị từ chối, không gửi header.

Chỉ `assertThrows(...)` chưa đủ nếu credential đã bị gửi tới B **trước khi exception được ném**. Đo chính xác request capture ở B, chọn network fixture tránh DNS/URL injection.

### 19.6. mTLS negative tests

Nếu Inventory yêu cầu client certificate:

- Client không có certificate ⇒ handshake/authorization theo TLS server policy phải fail.
- Client có certificate do CA khác ký ⇒ fail.
- Client có certificate đúng CA nhưng không đủ service identity/authority ⇒ bị từ chối theo server auth policy.
- Client có certificate đã hết hạn/revoked ⇒ fail theo policy.
- Client đúng certificate ⇒ TLS thành công, nhưng API vẫn phải thực thi HTTP authorization.

Phân biệt **TLS client certificate failure** (có thể chưa có HTTP response) với **HTTP 403** do ứng dụng từ chối quyền sau khi mTLS đã thành công.

## 20. Bài thực hành: InventoryGateway xác minh chain và SAN

**Bài toán:** triển khai Orders HTTP client gọi `GET /api/stocks/{sku}` trên Inventory có HTTPS. Inventory dùng một root CA nội bộ phát hành intermediate CA, rồi intermediate ký leaf cho `inventory.example`. Client chỉ được phép dùng đúng truststore của Inventory; mọi chứng thư sai phải bị từ chối và không làm lộ credentials.

### 20.1. Kiến trúc thực hành

~~~mermaid
flowchart TD
    O["Orders application / InventoryGateway"]
    TS["Inventory-scoped truststore\nprivate root CA"]
    P["Optional forward proxy"]
    G["Inventory ingress TLS endpoint\nSAN:inventory.example"]
    BE["Inventory backend"]
    OBS["Metrics + structured logs"]
    TS --> O
    O -->|"HTTPS GET"| P
    P -->|"CONNECT hoặc TLS theo lab"| G
    G -->|"TLS/mTLS theo thiết kế"| BE
    O --> OBS
~~~

Nếu bài lab không có forward proxy, Orders kết nối trực tiếp tới Inventory ingress. Nếu có proxy, phải vẽ chính xác nơi TLS kết thúc, CA nào được trust ở mỗi hop và ai có thể xem `Authorization`.

### 20.2. Chặng A — Phát hành certificate test

Trong **môi trường test cô lập**, tạo:

- `TestRootCA`: root CA có `CA:TRUE` và quyền ký CA.
- `TestIntermediateCA`: được root ký, `CA:TRUE` và key usage cho cert signing.
- `inventory-leaf`: được intermediate ký, `CA:FALSE`, `EKU=serverAuth`, `SAN=DNS:inventory.example`.
- Leaf private key chỉ mount tại TLS terminator test; **không** sao chép sang client.
- Client truststore PKCS#12 chỉ có **public TestRootCA certificate** và đúng password policy của lab.

Chạy `openssl x509 -noout -text` hoặc `keytool -list -v` để xác minh extensions/expiry, không đưa private key lên terminal logs. Chú ý CA certificates dùng đúng key usages/basic constraints; một chuỗi có chữ ký khớp nhưng intermediate `CA:FALSE` vẫn là chuỗi sai.

### 20.3. Chặng B — Cấu hình client

Chọn một trong hai hướng:

1. JDK `HttpClient` + `SSLContext`/`TrustManagerFactory("PKIX")` + `Redirect.NEVER` (mục 11).
2. Spring `WebClient` + Reactor Netty `SslContextBuilder.forClient().trustManager(...)` + `secure(spec -> ...)` (mục 13).

Thiết lập:

- URI base URL `https://inventory.example` với DNS/host mapping trong test **được kiểm soát**.
- Không cho caller nhập host/port tùy ý; chỉ biến SKU trên path.
- TLS chain validation **và** hostname SAN verification.
- Connect, TLS handshake, response và end-to-end timeouts tách biệt theo transport.
- Có reusable HTTP client/pool theo vòng đời ứng dụng.
- Không log `Authorization`, truststore password, keystore private key hoặc raw user data.

Nếu dùng mock HTTPS server trên `localhost`, **phải cấp SAN phù hợp với localhost** thay vì gửi URL `https://inventory.example` tới một endpoint thật không kiểm soát. Không đổi `Host` header rồi kỳ vọng TLS hostname verification tự thay đổi.

### 20.4. Chặng C — Kiểm thử positive và negative

| # | Tình huống | Mong đợi |
| --- | --- | --- |
| 1 | Đúng CA chain, SAN, ngày hiệu lực | HTTPS GET 200 và DTO hợp lệ |
| 2 | Leaf ký bởi root khác | TLS fail, không HTTP 200 |
| 3 | Leaf đúng CA nhưng SAN cho host khác | Hostname mismatch, không HTTP request tới host giả |
| 4 | Leaf hết hạn | TLS fail |
| 5 | Root truststore rỗng | PKIX path validation fail |
| 6 | Intermediate thiếu ở server | Client không tìm được issuer theo lab policy |
| 7 | Intermediate `CA:FALSE` | Path validation fail |
| 8 | URI `http://inventory.example` | Application policy từ chối trước khi gửi credential |
| 9 | HTTPS redirect sang host lạ | Chặn hoặc theo allowlist; không forward Authorization |
| 10 | HTTPS redirect xuống HTTP | Chặn |
| 11 | Proxy CONNECT hợp lệ | TLS tới origin vẫn xác minh SAN/CA |
| 12 | Proxy TLS inspection với approved corporate CA | Đúng trust boundary, explicit policy, logs không lộ secret |
| 13 | Proxy TLS interception với untrusted CA | TLS fail |
| 14 | Server đòi mTLS, client thiếu cert | Bị từ chối |
| 15 | Server đòi mTLS, client cert hợp lệ | TLS thành công, sau đó API authorization áp dụng |
| 16 | Đổi leaf cùng root | Clients còn hoạt động khi chain/SAN đúng |
| 17 | Đổi root khi client chưa cập nhật truststore | Lỗi được phát hiện rõ; không fail-open |
| 18 | Rotate truststore và recreate pool/client | Handshake mới theo đúng trust policy |
| 19 | 100 HTTPS GET với keep-alive | Pool hoạt động; không yêu cầu handshake mỗi request |
| 20 | TLS handshake bị treo | TLS timeout + cleanup tài nguyên theo engine |

Ở mỗi test âm tính, xác minh **không có HTTP request hợp lệ đã được server xử lý khi handshake thất bại** trong topology đang test. Với proxy TLS interception, phải quan sát đúng mỗi hop; HTTP app log trên gateway không đồng nghĩa backend đã nhận request.

### 20.5. Chặng D — Vận hành certificate rotation

Thực hiện một canary rollout:

1. Giữ `TestRootCA-A` và leaf A đang phục vụ.
2. Cấp leaf B vẫn do CA A ký, SAN đúng; triển khai 1/3 server instances.
3. Dùng nhiều requests qua load balancer và xác minh không lỗi theo instance.
4. Thử case leaf B thiếu intermediate, phát hiện lỗi đúng node.
5. Thêm `TestRootCA-B` vào **client truststores trước**, restart/reload SSL contexts có kiểm soát.
6. Chuyển server chain sang CA B, test cả clients mới/cũ theo giai đoạn.
7. Sau khi xác minh mọi clients, rút CA A theo quy trình.

Không xóa CA A hoặc rút certificate cũ tùy tiện nếu còn tải chưa được drain. Khi thử nghiệm root mới, không import CA B vào JDK `cacerts` toàn bộ máy phát triển nếu có thể tạo truststore riêng cho bài lab.

### 20.6. Mẫu báo cáo và số đo

| Mục báo cáo | Nội dung cần ghi |
| --- | --- |
| Java/JDK vendor và version | *(điền)* |
| HTTP engine | JDK / Apache HC5 / Reactor Netty (version) |
| Chứng thư leaf SAN và EKU | *(ghi metadata)* |
| Chain issuer/root | *(ghi alias, không private key)* |
| Client truststore version | *(điền)* |
| TLS negotiated version/ALPN | *(đo)* |
| SNI và origin được kiểm tra | *(điền)* |
| Proxy/ingress TLS boundaries | *(vẽ sơ đồ)* |
| Thời gian handshake p50/p95/p99 | *(đo)* |
| Connect/pool acquire/response timeout | *(điền)* |
| Tỉ lệ handshake fail theo nguyên nhân | *(đo)* |
| SAN mismatch test | PASS/FAIL |
| Untrusted CA test | PASS/FAIL |
| Expired cert test | PASS/FAIL |
| mTLS client-auth test | PASS/FAIL/không áp dụng |
| Redirect không lộ credential | PASS/FAIL |
| Rotation root/leaf canary | PASS/FAIL |
| Lỗ hổng còn lại / kế hoạch khắc phục | *(ghi rõ)* |

### 20.7. Tiêu chí nghiệm thu

Một nghiệm thu đạt yêu cầu khi:

- Có chứng cứ HTTPS client thực sự kiểm tra **PKIX chain + SAN identity** trong đúng engine/version.
- Root/intermediate/leaf được phân biệt và cài vào **đúng vị trí** (client truststore vs server keystore).
- Không có bất kỳ nhánh code “trust-all” hoặc “disable hostname verification” làm bypass security.
- Các lỗi TLS không bị ngụy trang thành HTTP 401, “hết hàng” hoặc retry vô hạn.
- Private key và truststore passwords được bảo vệ, không vào log/repo.
- Proxy/gateway/mTLS boundaries được vẽ rõ và test cả redirect/TLS inspection.
- Connection pooling, timeout, cancellation và certificate rotation có test âm tính.
- Báo cáo chứa metric/tình huống lỗi thực tế, không chỉ kết luận “GET 200 đã chạy”.

## 21. Những anti-pattern phổ biến và cách sửa

| Anti-pattern | Hậu quả | Sửa đúng |
| --- | --- | --- |
| Dùng `https://` nhưng tắt certificate validation | Máy chủ giả có thể nhận headers/token/data | Bật PKIX chain validation với trust anchors được kiểm soát |
| Dùng hostname verifier luôn trả true | Cert của host khác được chấp nhận | SAN/hostname verification đúng RFC |
| Trust toàn bộ certificate tự ký nhận từ mạng | Mở rộng trust cho attacker | Xác minh CA qua kênh tin cậy, tách truststore theo service |
| Gửi private key server cho HTTP client | Lộ khóa có thể mạo nhận server | Chỉ cấp CA/public certificate cho client truststore |
| Đưa intermediate vào keystore nhưng không gửi khi bắt tay | Client thiếu issuer không xây path | Cấu hình fullchain đúng trên TLS terminator |
| Import leaf vào JVM global `cacerts` để chữa lỗi | Mất kiểm soát scope, dễ outage khi leaf rotate | Sửa chain server hoặc trust root CA theo policy |
| Chỉ kiểm `CN`, bỏ `subjectAltName` | Sai service identity hiện đại | Xác minh SAN DNS/IP theo RFC 9525 |
| URL dùng IP còn cert chỉ có DNS SAN | Hostname/IP mismatch | Gọi DNS hostname đúng hoặc cấp IP SAN |
| Ép SNI để chọn cert rồi tắt hostname check | Kênh không xác minh đúng URI identity | SNI và URI identity nhất quán |
| Dùng browser success làm bằng chứng JVM trust | Browser và JVM có thể dùng CA stores khác | Test đúng runtime/truststore HTTP engine |
| `openssl -showcerts` OK nên bỏ test Java | OpenSSL CA store/policy khác | Test trên JDK/client thật với CA + hostname |
| Một custom truststore chỉ private CA được dùng cho mọi public API | Mất default public roots và gây outage | Separate clients/truststores hoặc merge policy rõ |
| Đồng ý `javax.net.ssl.trustStore` global mà không đánh giá dependency khác | Thay trust scope của cả JVM | Dùng client-specific SSLContext |
| Dùng `secure(SslProvider)` Netty tự dựng mà quên hostname config | Có overload không bật verification mặc định | Bật configurer và test SAN mismatch |
| TLS terminate ở ingress rồi gửi Basic qua HTTP không đánh giá | Hop backend có thể lộ secret | Bảo vệ hop backend theo trust model |
| Tin `X-Forwarded-Proto: https` từ bất kỳ client | Header spoofing | Chỉ trust proxy đã xác thực |
| Dùng mTLS client cert thay authorization | Service identity được phép thao tác quá rộng | RBAC/ABAC theo principal/tenant/resource |
| Proxy TLS inspection với CA không được review | Proxy có thể xem token/data | Chính sách rõ, trust root phân phối an toàn, audit |
| Đưa `Proxy-Authorization` vào origin auth hoặc ngược lại | Lộ credentials sai host | Tách proxy authentication và origin authentication |
| Tắt TLS1.3/1.2 chỉ để bật TLS1.0 | Hạ mức bảo mật | Điều chỉnh server/proxy theo baseline hiện hành |
| Retry mọi `SSLHandshakeException` vô hạn | Tốn tài nguyên mà không sửa chain | Phân loại và fail closed với security errors |
| Đổi truststore file và kỳ vọng pooled TLS sockets tự reverify | Trust policy mới chưa áp dụng lên connection cũ | Recreate/drain HTTP clients/connections |
| Đợi cert hết hạn mới rotate | Outage khi NotAfter đến | Monitoring, automatic issuance, canary rotation |
| Lưu truststore password trong Git hoặc logs | Lộ secret và rủi ro vận hành | Secret manager / permissions / rotation |
| Ghi TLS debug mọi requests trong production | Lộ metadata, log explosion và tốn CPU | Logging giới hạn thời gian, redact, có quyền |

### 21.1. Checklist code review

- [ ] Base URI luôn dùng HTTPS với host/port được allowlist, không userinfo?
- [ ] JDK/Spring/HC5/Netty transport thực tế đã được xác định?
- [ ] Chain leaf/intermediate/root được thiết lập đúng tại server?
- [ ] Trust anchors đến từ nguồn được xác thực, scope riêng theo dependency?
- [ ] SAN DNS/IP khớp URI; không dựa CN và không bỏ hostname verification?
- [ ] Thuật toán, EKU/KeyUsage, thời hạn, revocation policy được kiểm tra?
- [ ] Redirect HTTPS → HTTP và redirect sang host lạ bị chặn/phân tích lại?
- [ ] Các TLS endpoints trước/sau proxy/ingress được mô tả chính xác?
- [ ] mTLS có client keystore và server truststore đúng chiều, server vẫn phân quyền?
- [ ] TLS handshake/pool/connect/read/deadline có timeout và metrics tách biệt?
- [ ] Cert/root rotation có kế hoạch phân phối trust trước, canary và drain connections?
- [ ] Có test âm tính untrusted CA, wrong SAN, expired certificate, proxy/mTLS?
- [ ] Không có raw private key, password hay Authorization trong logs?

## 22. Nâng cao: certificate pinning, transparency và TLS 1.3 early data

Ba chủ đề này thường xuất hiện khi team muốn “tăng bảo mật HTTPS” hoặc “giảm latency TLS”, nhưng cần phân biệt với **xây dựng chuỗi tin cậy cơ bản**.

### 22.1. Certificate/public-key pinning là một chính sách bổ sung

Pinning nghĩa là client chấp nhận một tập các public keys/certificates được định danh cụ thể ngoài (hoặc kết hợp với) trust policy của CA. Ví dụ ứng dụng có thể pin **SubjectPublicKeyInfo hash** của service key, không chỉ tên root CA.

**Lợi ích:** giới hạn rủi ro khi một CA được tin cậy rộng phát hành sai cert cho hostname. **Nhược điểm:** khi service rotate public key hoặc proxy interception hợp lệ xảy ra, pin không được cập nhật sẽ gây outage.

| Phương án | Khi cân nhắc | Rủi ro |
| --- | --- | --- |
| Chỉ dùng PKIX + SAN + CA trust policy | Phần lớn public HTTPS và private PKI được quản lý | Phụ thuộc tập trust anchors và CA issuance practices |
| Service-scoped private CA | Nội bộ cần giới hạn issuers | CA/key rotation phải đồng bộ clients |
| Public key pinning có backup pins | Threat model đặc biệt, ứng dụng/client kiểm soát chặt | Rotation/emergency rollback phức tạp |
| Pin chỉ đúng leaf certificate bytes | Rất dễ gãy khi renew cert | Outage mỗi lần cert reissue |
| Tắt PKIX rồi chỉ so một hash tự xây | **Không nên** | Dễ bỏ qua SAN, expiry, EKU, revocation/algorithm policy |

Nếu business yêu cầu pinning, hãy có **backup keys/pins**, kế hoạch rollout trước rotate, test expiry/emergency và ownership rõ. Pinning không thay hostname matching, TLS protocol validation và bảo mật private key. [RFC 9525 `6.6](https://www.rfc-editor.org/rfc/rfc9525#section-6.6) thảo luận sự khác biệt giữa reference identity matching và pinning.

### 22.2. Certificate Transparency (CT)

Trong hệ sinh thái public CA, **Certificate Transparency logs** giúp các bên giám sát certificate đã được phát hành, phát hiện issuance bất thường và hỗ trợ chính sách root programs. Nhưng CT không có nghĩa:

- Một certificate được log tự động là đáng tin cho Inventory.
- JVM `HttpClient` luôn tự kiểm tra đủ CT policy trên mọi runtime.
- Root/internal private PKI bắt buộc dùng cùng CT policy như public web.
- CT thay thế PKIX path validation hoặc SAN hostname matching.

Với public-facing services, vận hành nên giám sát issuance/CT theo domain của tổ chức và phản ứng nếu xuất hiện cert ngoài ý muốn. Với Java clients, cần xác định CT enforcement có nằm ở browser/gateway/managed security policy hay không, không tự giả định nó có sẵn.

### 22.3. TLS 1.3 session resumption và 0-RTT

TLS 1.3 hỗ trợ resumption và có thể hỗ trợ **0-RTT early data** trong cấu hình thích hợp. 0-RTT giúp gửi một số application data sớm hơn nhưng có **rủi ro replay**. [RFC 8446 `8](https://www.rfc-editor.org/rfc/rfc8446#section-8) mô tả các vấn đề replay của 0-RTT.

Đối với HTTP client:

- Không mặc định Java/Spring WebClient sử dụng 0-RTT chỉ vì TLS 1.3 được thương lượng.
- Đặc biệt thận trọng với `POST`/`PATCH` gây tác dụng phụ; không cho phép unsafe operations qua early data mà không có policy server/replay protection thích hợp.
- Với API có side effects, áp dụng idempotency key + server contract, nhưng **đừng cho rằng key đơn lẻ thay mọi giới hạn replay của TLS/HTTP stack**.
- Không cố bật 0-RTT để chữa latency trước khi đo connection reuse, handshake cost, pool capacity và HTTP/2 streams.

### 22.4. HSTS không phải bảo đảm của mọi Java HTTP client

`Strict-Transport-Security` có thể hướng dẫn **browser hỗ trợ HSTS** ưu tiên HTTPS theo policy, nhưng JDK `HttpClient`/Apache HC5/Netty không bắt buộc thực thi HSTS như browser. Trong ứng dụng tích hợp dịch vụ, chính application phải **yêu cầu HTTPS** và từ chối downgrade/redirect không an toàn; không chờ server HSTS “sửa” một URL `http://` trong config.

### 22.5. Một số lỗi tưởng là HTTPS nhưng nằm ngoài PKI

| Hiện tượng | Có thể là gì? | Đường chẩn đoán |
| --- | --- | --- |
| Host đúng, certificate đúng nhưng HTTP 404 | Route/path/service response | Xác minh URI, path, API contract |
| TLS thành công, trả 401 | Thiếu/sai Basic/Bearer credentials | Xử lý authentication, không sửa truststore |
| TLS thành công, trả 403 | Principal thiếu quyền | Phân quyền/tenant, không sửa cert server |
| HTTP 503 sau TLS | Upstream/gateway quá tải | Timeout, retry, bulkhead, health |
| TLS handshake nhanh nhưng request chờ lâu | Connection pool, server processing, body stream | Phân tích pending acquire và response latency |
| SSLHandshakeException chỉ ở một zone | Chain/cert/SNI khác nhau theo instance | Test từng TLS endpoint/route |
| SSLHandshakeException khi đi qua proxy | Corporate CA/proxy TLS interception hoặc SNI | Xác minh chính sách proxy và cert peer thực |
| HTTP/2 negotiation fail nhưng TLS hợp lệ | ALPN/HTTP protocol mismatch | Kiểm tra HTTP versions/transport |

Mục tiêu là **không chữa sai tầng**: CA trust không giải quyết HTTP 403, tăng read timeout không giải quyết SAN mismatch, tăng pool connections không giải quyết expired certificate.

## 23. Câu hỏi tự kiểm tra

1. Một URL `https://` có đủ để bảo đảm client đang kết nối tới đúng server không? Vì sao?
2. TLS handshake xảy ra trước hay sau khi ứng dụng nhận HTTP 200/401/503 từ origin?
3. Ba chức năng confidentiality, integrity và server authentication của TLS khác HTTP Basic/Bearer Authentication thế nào?
4. SNI dùng làm gì và vì sao SNI không thay thế hostname verification?
5. ALPN liên quan gì tới HTTP/2?
6. TLS 1.3 handshake dùng certificate và `CertificateVerify` để chứng minh điều gì?
7. Server có cần gửi private key cho HTTP client để client kiểm tra chain không?
8. Chứng thư X.509 leaf chứa những trường nào giúp client xác minh đúng server?
9. Root CA, intermediate CA và leaf certificate khác nhau như thế nào?
10. Root CA có bắt buộc xuất hiện trong certificate chain do server gửi không?
11. Cross-signed intermediate có thể khiến hai runtimes xây chain khác nhau ra sao?
12. Vì sao một certificate tự ký không tự trở thành trust anchor?
13. `BasicConstraints CA:TRUE` và `KeyUsage keyCertSign` có vai trò gì trên intermediate CA?
14. `EKU serverAuth` có ý nghĩa gì khi xác minh server certificate?
15. Vì sao certificate có `CN=inventory.example` nhưng không có DNS SAN không đáp ứng quy tắc hostname matching hiện đại của RFC 9525?
16. Wildcard `*.example` có khớp `a.b.example` hoặc `example` không?
17. Nếu URL dùng địa chỉ IP nhưng certificate chỉ có DNS SAN, kết quả nên là gì?
18. Vì sao đổi HTTP Host header không tự sửa được TLS identity mismatch?
19. Truststore khác keystore ở công dụng vận hành ra sao dù Java đều dùng API `KeyStore`?
20. Import một server private key vào client truststore có hợp lý không?
21. Tạo custom `SSLContext` chỉ trust corporate root có thể ảnh hưởng HTTPS public sites như thế nào?
22. Tại sao browser kiểm tra OK nhưng Java `HttpClient` vẫn nhận PKIX error?
23. AIA có thể giúp lấy intermediate certificate không, và có được mặc định mọi JDK đều tự fetch không?
24. Revocation qua CRL/OCSP có tự bật đầy đủ trong mọi Java client khi dùng HTTPS không?
25. Certificate còn hạn nhưng SAN sai có được chấp nhận không?
26. Theo CA/Browser Forum BR có hiệu lực tháng 12/2026, subscriber certificate public TLS phát hành từ 15/03/2026 có giới hạn tối đa bao nhiêu ngày? Điều đó có áp dụng trực tiếp cho mọi private PKI không?
27. `openssl s_client -showcerts` cho biết gì, và vì sao chưa chứng minh JVM sẽ trust?
28. Tham số `-servername` và `-verify_hostname` của OpenSSL phục vụ các mục tiêu khác nhau thế nào?
29. `javax.net.debug=ssl,handshake,trustmanager` có những rủi ro log nào?
30. `HttpClient.Builder.sslContext(...)` ảnh hưởng trust policy như thế nào, và hostname check còn phải ra sao?
31. Trong Reactor Netty, overload `secure(SslProvider)` có lưu ý hostname verification gì so với `secure()`?
32. Vì sao Netty custom CA qua `SslContextBuilder.trustManager(...)` khác việc disable TLS verification?
33. Forward proxy CONNECT tunnel có thể xem những metadata gì khi không TLS intercept?
34. Khi TLS inspection proxy được phép hoạt động, client sẽ thấy issuer certificate của ai?
35. TLS terminate ở ingress có tự bảo vệ hop ingress → backend không?
36. Trong service mesh, ai có thể là TLS peer thực sự của Java process?
37. mTLS bổ sung xác thực chiều nào so với TLS server-auth thông thường?
38. Client mTLS cần cả truststore và keystore/private key không? Mỗi cái dùng để làm gì?
39. Nếu mTLS thành công, server có cần authorization theo service/tenant/resource nữa không?
40. Nếu proxy forward client identity header, backend cần ràng buộc tin cậy nào?
41. Vì sao TCP connect timeout, TLS handshake timeout và HTTP read timeout không đồng nghĩa?
42. Connection pool reuse có gây TLS handshake mới ở mỗi request không?
43. Khi root CA bị thu hồi, vì sao chỉ thay truststore trên đĩa có thể chưa đủ với pooled connections?
44. Phân biệt rotate leaf cùng root với rotate root CA ảnh hưởng clients như thế nào?
45. Tại sao nên thử negative cases với SAN mismatch, untrusted CA và expired certificate thay vì chỉ test GET 200?
46. Một test nhận exception có đủ chứng minh credential chưa được forward sang host lạ không? Cần đo gì?
47. Certificate pinning có những rủi ro gì khi renew/rotate key?
48. Certificate Transparency có thay thế PKIX + SAN hostname verification không?
49. TLS 1.3 0-RTT có rủi ro gì với POST gây tác dụng phụ?
50. Vì sao không thể dựa vào HSTS của server để bắt mọi Java HTTP clients tự chuyển HTTP sang HTTPS?

## 24. Tài liệu tham khảo chính thức

- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS 1.3 handshake, CertificateVerify, key schedule và 0-RTT replay.
- [RFC 5246 — TLS 1.2](https://www.rfc-editor.org/rfc/rfc5246): nền tảng TLS 1.2 cho hệ thống còn hỗ trợ tương thích.
- [RFC 5280 — Internet X.509 PKI Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): X.509 certificate, CA constraints, PKIX path validation và CRL.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): dùng SAN DNS/IP/URI phù hợp, wildcard và loại bỏ CN-ID fallback.
- [CA/Browser Forum — TLS Baseline Requirements](https://cabforum.org/working-groups/server/baseline-requirements/requirements/): quy định public TLS server certificates, tính đến bản 2.3.2 ngày 03/12/2026.
- [Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): TLS/SSLContext, redirect, timeout và HTTP client lifecycle.
- [Java 21 — TrustManagerFactory](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): khởi tạo trust managers từ trust material/PKIX.
- [Java 21 — SSLContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLContext.html): JSSE TLS context, key managers và trust managers.
- [Java 21 — KeyStore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/KeyStore.html): trusted certificate/private key entries và PKCS#12/JKS.
- [Java 21 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html): TLS trust, keystores, debug, algorithms và endpoint identification.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient và HTTP request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive HTTP client, connectors và response handling.
- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): SSL/TLS, handshake timeout, SNI, ALPN, proxy và connection pooling.
- [Reactor Netty — HttpClient Javadoc](https://projectreactor.io/docs/netty/release/api/reactor/netty/http/client/HttpClient.html): `secure()` và các overloads với chính sách hostname verification.
- [OpenSSL — s_client manual](https://docs.openssl.org/master/man1/openssl-s_client/): xem chain/handshake, hostname verify và CA options.
- [OpenSSL — x509 manual](https://docs.openssl.org/master/man1/openssl-x509/): inspect certificate subject/issuer/SAN/validity.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS versions, certificates, secure channel và server-side configuration.
- [OWASP — TLS Cipher String Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/TLS_Cipher_String_Cheat_Sheet.html): chính sách TLS cipher phù hợp triển khai.

**Kết luận:** Một HTTP client tin cậy không chỉ kết nối tới URL có `https://` mà phải xác minh **chuỗi X.509 từ leaf qua intermediates tới trust anchor phù hợp, kiểm tra SAN đúng hostname/IP, validity, key usages và TLS policy**. Root CA đặt trong client truststore; server private key ở keystore/server, không trao đổi nhầm. Với proxy, ingress và mTLS, luôn xác định rõ **TLS peer** và các hop có thể đọc headers/credentials. Cấu hình JDK HttpClient, Spring RestClient hoặc WebClient phải giữ certificate và hostname verification; mọi thay đổi CA/certificate cần rollout, test âm tính và giám sát. **Khi TLS validation thất bại, xử lý đúng certificate/chain/trust boundary — không sửa bằng cách tắt bảo mật.**
