# Keystore, truststore và chuỗi chứng chỉ

Khi ứng dụng web Java chạy trên Apache Tomcat phục vụ HTTPS, thành công của kết nối TLS không chỉ phụ thuộc vào việc bật một cổng 8443. Server phải có **private key và chứng chỉ phù hợp với hostname**, gửi một **chuỗi chứng chỉ (certificate chain)** mà client có thể kiểm tra, đồng thời sử dụng các **trust anchor** đúng khi xác minh chứng chỉ của phía đối tác. Trong Java, các khái niệm này thường đi kèm `keystore`, `truststore` và các định dạng `PKCS#12`/`JKS`.

Điểm dễ nhầm nhất là **keystore không đồng nghĩa truststore**: trong ví dụ TLS server, keystore chứa khóa riêng của Tomcat và chuỗi chứng chỉ server; truststore chứa các chứng chỉ CA được tin cậy để xác minh phía đối tác. Với HTTPS một chiều thông thường, **trình duyệt kiểm tra chứng chỉ của Tomcat bằng trust store của chính trình duyệt/hệ điều hành**, chứ không dùng truststore nằm trên Tomcat. Khi bật mutual TLS (mTLS), Tomcat mới cần kiểm tra chứng chỉ client theo một tập CA được tin cậy ở phía server.

Bài học này giải thích vai trò từng thành phần, cách dựng chuỗi tin cậy, cấu hình `SSLHostConfig` trong `server.xml`, dùng `keytool` và OpenSSL để kiểm tra/tạo artifact, xử lý gia hạn chứng chỉ và điều tra các lỗi TLS trên môi trường production.

Các ví dụ hướng tới Tomcat dùng HTTP/1.1 NIO Connector và cấu hình TLS hiện đại; cú pháp, mức hỗ trợ và mặc định cần kiểm tra theo **phiên bản Tomcat, JDK và SSL implementation** thực tế. Tên miền `example.test` chỉ dùng minh họa.

## 1. TLS cần giải quyết những vấn đề gì?

HTTPS là HTTP truyền trên một kênh TLS. TLS hiện đại bảo vệ ba thuộc tính chính:

- **Xác thực endpoint:** client có thể kiểm chứng nó đang kết nối đến server sở hữu chứng chỉ hợp lệ cho hostname dự kiến.
- **Bảo mật dữ liệu trên đường truyền:** nội dung HTTP được mã hóa giữa hai đầu của chặng TLS đó.
- **Toàn vẹn dữ liệu:** dữ liệu bị sửa trái phép trên đường truyền có thể bị phát hiện qua cơ chế bảo vệ của phiên TLS.

Sơ đồ HTTPS trực tiếp:

```mermaid
sequenceDiagram
    participant B as Browser / Java Client
    participant T as Tomcat HTTPS Connector
    participant A as Web Application
    B->>T: TLS ClientHello (SNI, phiên bản, cipher suites)
    T-->>B: Server certificate và intermediates
    B->>B: Kiểm tra hostname, thời hạn, trust chain
    B->>T: Hoàn tất TLS handshake
    B->>T: HTTP request trong kênh TLS
    T->>A: Gọi Servlet / Filter
    A-->>T: HTTP response
    T-->>B: Response qua kênh TLS
```

Private key **không được gửi cho client** trong quá trình bắt tay. Tomcat sử dụng private key để chứng minh quyền sở hữu danh tính server theo thuật toán bắt tay TLS tương ứng; sau handshake, dữ liệu ứng dụng được bảo vệ bằng các khóa phiên được thiết lập.

Không có TLS hoặc không kiểm tra chứng chỉ đúng cách, ứng dụng dễ gặp nguy cơ nghe lén hoặc bị giả mạo endpoint ở các mạng không đáng tin cậy.

## 2. Ba khái niệm cần phân biệt

| Thành phần | Chứa gì? | Mục đích chủ yếu |
|---|---|---|
| **Keystore** | Có thể chứa private key và certificate chain; cũng có thể có entry khác | Cung cấp danh tính và khóa riêng cho phía trình bày chứng chỉ |
| **Truststore** | Các CA certificate/trust anchor được tin cậy, thường không chứa private key | Xác minh chứng chỉ do phía đối tác trình bày |
| **Certificate chain** | Leaf certificate và các intermediate CA certificate theo quan hệ ký số | Giúp verifier xây dựng đường tin cậy từ leaf đến trust anchor |

Một tệp PKCS#12 hoặc JKS là **container dữ liệu mật mã**, không tự xác định mục đích của tệp. Một PKCS#12 có thể dùng làm keystore hoặc truststore tùy entry bên trong và cách ứng dụng nạp.

Ví dụ HTTPS một chiều:

```mermaid
flowchart LR
    SERVER["Tomcat server"]
    KS["Server keystore<br/>private key + leaf + intermediates"]
    CERT["TLS Certificate message"]
    BROWSER["Browser"]
    TS["Browser/OS trust store<br/>trusted root CAs"]
    SERVER --- KS
    SERVER --> CERT --> BROWSER
    BROWSER --- TS
    TS -. "Xác minh chain" .-> CERT
```

Điểm cốt lõi: truststore trên Tomcat không phải công cụ để ép browser tin một server certificate tự ký. Nếu browser cần tin private CA, trust anchor cần được phân phối đến **client** bằng quy trình quản lý trust được chấp thuận, hoặc server cần chứng chỉ từ CA mà client đã tin sẵn.

## 3. Bốn yếu tố của một danh tính TLS server

Một cấu hình danh tính TLS server thường gồm:

1. **Private key:** bí mật; được tạo, lưu và bảo vệ trên server hoặc trong hệ thống quản lý khóa.
2. **Public key:** nằm trong certificate, tương ứng với private key.
3. **Leaf/server certificate:** gắn public key với hostname/danh tính; được CA ký.
4. **Intermediate chain:** các CA certificate cần thiết để client xây dựng đường tin cậy.

Các chứng chỉ X.509 có những trường quan trọng:

| Trường | Tại sao cần kiểm tra |
|---|---|
| Subject / Issuer | Cho biết danh tính được mô tả và bên phát hành |
| Subject Alternative Name (SAN) | Danh sách DNS/IP hợp lệ để xác minh hostname |
| Not Before / Not After | Khoảng hiệu lực của chứng chỉ |
| Public Key và Signature Algorithm | Thuật toán, độ dài khóa và chữ ký |
| Basic Constraints | Phân biệt CA certificate với end-entity certificate |
| Key Usage / Extended Key Usage | Mục đích được phép sử dụng, như TLS server authentication |
| Serial Number / Authority Key Identifier | Hỗ trợ nhận diện, xây dựng và kiểm tra chain |

**SAN mới là điểm chính khi kiểm tra hostname.** Chỉ đặt `CN=app.example.test` nhưng không có SAN phù hợp là cấu hình dễ làm client hiện đại từ chối chứng chỉ.

Ví dụ, request tới `https://api.example.test` phải được certificate bao phủ bằng SAN phù hợp cho `api.example.test`. Một chứng chỉ cho `www.example.test` không tự có hiệu lực cho `api.example.test`. Wildcard cũng có giới hạn theo quy tắc khớp tên DNS, không phải ký tự đại diện mọi cấp subdomain.

## 4. Certificate chain: leaf, intermediate và root

Một chuỗi chứng chỉ thông thường:

```mermaid
flowchart TB
    ROOT["Root CA<br/>Trust anchor tại client"]
    INTER["Intermediate CA<br/>Được Root ký"]
    LEAF["Server leaf certificate<br/>SAN = app.example.test"]
    ROOT -->|"Ký"| INTER
    INTER -->|"Ký"| LEAF
    CLIENT["Client trust store"] -. "Có Root CA đáng tin cậy" .-> ROOT
    TOMCAT["Tomcat TLS endpoint"] -. "Trình bày leaf + intermediate" .-> LEAF
```

**Leaf** được dùng để xác định server cụ thể. **Intermediate** là CA trung gian ký leaf hoặc ký một intermediate khác. **Root** thường là chứng chỉ CA tự ký mà client đã cài đặt như trust anchor.

Một server thường trình bày:

- Leaf certificate trước.
- Các intermediate CA certificate cần thiết tiếp theo, theo đường chain phù hợp.
- **Không cần gửi root** trong phần lớn trường hợp, vì client cần có trust anchor của chính mình; chỉ gửi root từ server không làm nó được client tin.

Nếu thiếu intermediate, một client có thể không xây dựng được chain dù root CA đã tồn tại trong trust store. Một số browser tự tải intermediate còn Java client hoặc môi trường tách mạng thì không; vì vậy không được dùng việc “browser của tôi vẫn mở được” làm bằng chứng chain đã cấu hình đủ.

### Trust chain không chỉ là danh sách file

Client còn cần xác nhận chữ ký, mục đích chứng chỉ, thời hạn, thuật toán, hostname và các chính sách trust/revocation theo implementation và policy. Một chain có mặt đầy đủ nhưng leaf sai hostname vẫn bị từ chối.

## 5. Vai trò của keystore trên Tomcat HTTPS Connector

Khi Tomcat trực tiếp kết thúc TLS, connector cần danh tính server với private key tương ứng. Trường hợp phổ biến dùng keystore PKCS#12:

```text
tomcat-server.p12
  alias: tomcat-server
    Entry type: PrivateKeyEntry
    Private key: (bí mật)
    Certificate chain:
      [1] Leaf: app.example.test
      [2] Intermediate CA
      [3] Intermediate CA khác, nếu có
```

Trong Java KeyStore:

- **PrivateKeyEntry** là mục chính cần cho danh tính TLS server, gồm private key và certificate chain.
- **trustedCertEntry** chỉ lưu certificate tin cậy; nó **không chứa private key**.
- **Alias** là tên tra cứu entry trong keystore.
- **Keystore password** và **private key password** có thể giống hoặc khác nhau, tùy định dạng và công cụ.

Nếu `certificateKeyAlias` trỏ đến một trustedCertEntry thay vì PrivateKeyEntry, Tomcat không thể dùng entry đó để chứng minh sở hữu private key của server.

Không dùng cùng một private key trên nhiều môi trường một cách tùy tiện; tách khóa cho dev, staging, production và có chính sách thay thế/thu hồi.

## 6. Keystore PKCS#12 và JKS: khác nhau thế nào?

| Thuộc tính | PKCS#12 | JKS |
|---|---|---|
| Định dạng | Tiêu chuẩn đóng gói khóa và certificate, thường có đuôi `.p12`/`.pfx` | Định dạng keystore truyền thống của Java, thường `.jks` |
| Khả năng tương tác | Được nhiều công cụ như OpenSSL và Java hỗ trợ | Gắn với hệ sinh thái Java |
| Chứa private key + chain | Có | Có |
| Có thể dùng làm truststore | Có | Có |
| Khuyến nghị cho cấu hình mới | Thường ưu tiên để dễ tương tác | Hữu ích với hệ thống legacy hoặc ràng buộc sẵn có |

JDK hiện đại thường có mặc định keystore type là PKCS12, nhưng đừng dựa vào mặc định khi chuyển hệ thống giữa JDK/Tomcat. Khai báo **`certificateKeystoreType="PKCS12"`** hoặc loại thực tế khác một cách tường minh.

Đuôi file `.jks` không bảo đảm nội dung thật là JKS, tương tự `.p12` chỉ là tên quy ước. Dùng `keytool -list -storetype ...` để kiểm tra.

Không lưu keystore hoặc private key trong Git, WAR hoặc thư mục tài nguyên public của ứng dụng.

## 7. Xem nội dung keystore bằng keytool

Java cung cấp công cụ `keytool` để kiểm tra keystore và các entry.

Ví dụ liệt kê tổng quan:

```bash
keytool -list \
  -keystore conf/tomcat-server.p12 \
  -storetype PKCS12
```

Xem chi tiết alias và chain:

```bash
keytool -list -v \
  -keystore conf/tomcat-server.p12 \
  -storetype PKCS12 \
  -alias tomcat-server
```

Công cụ sẽ yêu cầu nhập password phù hợp nếu cần. Không thêm password thật trực tiếp vào command line hoặc lưu trong shell history.

Khi đọc output, kiểm tra:

1. Entry type là **PrivateKeyEntry**.
2. Alias khớp cấu hình Tomcat.
3. Certificate chain length và issuer/subject tạo thành đường phù hợp.
4. SAN bao gồm hostname thực sự sử dụng.
5. Not After chưa hết hạn và phù hợp lịch rotation.
6. Certificate và key có thuật toán được Tomcat/JDK hỗ trợ.

Nếu keystore có nhiều entry, cần chọn alias phù hợp. Nếu không xác định rõ alias, container có thể chọn theo chính sách của KeyManager, dễ gây nhầm khi nhiều certificate tương ứng RSA/ECDSA hoặc hostname.

## 8. Sinh khóa và CSR để xin chứng chỉ CA

Đây là quy trình khái niệm cho môi trường thử nghiệm hoặc quá trình phát hành có kiểm soát.

### Bước 1: tạo private key và certificate tạm trong PKCS#12

```bash
keytool -genkeypair \
  -alias tomcat-server \
  -keyalg RSA \
  -keysize 3072 \
  -sigalg SHA256withRSA \
  -validity 30 \
  -storetype PKCS12 \
  -keystore tomcat-server.p12 \
  -dname "CN=app.example.test,O=Example Test" \
  -ext "SAN=dns:app.example.test"
```

Lệnh tương tác yêu cầu tạo keystore password. Entry mới thường có certificate tự ký ban đầu, **chỉ phù hợp thử nghiệm** cho đến khi được CA ký và cài đặt certificate reply.

### Bước 2: tạo Certificate Signing Request (CSR)

```bash
keytool -certreq \
  -alias tomcat-server \
  -keystore tomcat-server.p12 \
  -storetype PKCS12 \
  -file tomcat-server.csr \
  -ext "SAN=dns:app.example.test"
```

Gửi CSR đến CA theo quy trình tổ chức. Không gửi private key cho CA. Kiểm tra CA đã cấp leaf certificate có SAN, Key Usage, Extended Key Usage và thời hạn đúng yêu cầu.

### Bước 3: cài certificate chain được CA cấp

Có thể nhập CA certificate và certificate reply theo quy trình của `keytool`, hoặc xuất lại một PKCS#12 chứa private key, leaf và intermediate bằng OpenSSL như phần sau.

**Quan trọng:** nếu tạo key ở keystore rồi yêu cầu CA ký, phải cài certificate reply cho đúng alias/khóa. Tạo một keystore mới chỉ chứa public certificate không mang theo private key sẽ không dùng làm TLS server identity.

Quy trình sản xuất phải xét nơi sinh khóa, backup, HSM/secret manager, quyền truy cập file và rotation. Không tự phát hành certificate tự ký cho public production website.

## 9. Đóng gói certificate và private key thành PKCS#12 bằng OpenSSL

Nếu đã nhận được từ đội PKI:

- `server.key`: private key được bảo vệ.
- `server.crt`: leaf certificate do CA cấp.
- `intermediates.pem`: intermediate CA certificate cần gửi kèm.

Có thể tạo PKCS#12:

```bash
openssl pkcs12 -export \
  -inkey server.key \
  -in server.crt \
  -certfile intermediates.pem \
  -name tomcat-server \
  -out tomcat-server.p12
```

OpenSSL sẽ yêu cầu passphrase cần thiết; không hardcode bí mật trong lệnh. Không chia sẻ `server.key` qua email/chat không an toàn.

Tiếp tục kiểm tra bằng keytool:

```bash
keytool -list -v \
  -keystore tomcat-server.p12 \
  -storetype PKCS12 \
  -alias tomcat-server
```

PKCS#12 kết quả phải có PrivateKeyEntry và chain chính xác. Nếu CA cung cấp một bundle chứa nhiều certificate, cần phân biệt leaf, intermediate, root trước khi đóng gói; không giả định thứ tự bundle do bên thứ ba gửi luôn đúng.

### Private key có thực sự khớp certificate?

Bộ public/private key phải tương ứng. Có thể so sánh dấu vân tay của phần public key trích từ certificate và private key, nhưng thực hiện thao tác nhạy cảm trong môi trường được phép và không đưa private key ra output.

Ví dụ so sánh public key digest:

```bash
openssl x509 -in server.crt -pubkey -noout |
  openssl pkey -pubin -outform DER |
  openssl dgst -sha256

openssl pkey -in server.key -pubout -outform DER |
  openssl dgst -sha256
```

Hai digest phải trùng nếu key tương ứng. Đây là phép kiểm tra public key identity, **không** thay cho xác minh CA chain hoặc hostname.

## 10. Cấu hình HTTPS Connector của Tomcat với PKCS#12

Ví dụ `server.xml` dùng HTTP/1.1 NIO Connector, cổng 8443 và keystore PKCS#12:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true">

    <SSLHostConfig protocols="TLSv1.3,TLSv1.2">
        <Certificate
            certificateKeystoreFile="conf/tomcat-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="${tls.keystore.password}"
            certificateKeyAlias="tomcat-server"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Các điểm cần hiểu:

- `SSLEnabled="true"` bật TLS trên Connector.
- `scheme="https"` và `secure="true"` giúp mô tả request trên Connector TLS.
- `SSLHostConfig` chứa cấu hình giao thức/chứng chỉ.
- `Certificate` chọn key material từ keystore.
- `certificateKeystoreFile` thường được tính tương đối với `CATALINA_BASE` nếu đường dẫn không tuyệt đối.
- `certificateKeyAlias` phải chỉ đúng PrivateKeyEntry.
- `type="RSA"` phải phù hợp loại certificate/private key thực tế; cấu hình cho EC có thể khác.

`${tls.keystore.password}` là **placeholder cấu hình**, không phải password thật. Tomcat chỉ resolve placeholder nếu có property tương ứng qua cấu hình property replacement của instance (system property hoặc property source được thiết lập). Không tự giả định biến môi trường bất kỳ sẽ được thay thế mà không cấu hình. Trong production, cấp bí mật qua cơ chế secret/property source được quản trị, hạn chế quyền đọc và tránh đặt password thật trong repository hoặc danh sách tham số tiến trình.

Ví dụ chỉ minh họa cấu trúc. Trước khi áp dụng hãy xác nhận Tomcat/JDK hỗ trợ phiên bản TLS và các thuộc tính đã chọn; kiểm tra HTTP/2/ALPN nếu hệ thống dùng h2.

## 11. Dùng PEM thay vì keystore kiểu Java

Tomcat hiện đại có thể hỗ trợ cấu hình danh tính TLS từ các file PEM theo SSL implementation/phiên bản. Ví dụ tách leaf, key và intermediate:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig protocols="TLSv1.3,TLSv1.2">
        <Certificate
            certificateFile="conf/server.crt"
            certificateKeyFile="conf/server.key"
            certificateChainFile="conf/intermediates.pem"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

**Không trộn hai kiểu cấu hình danh tính trong cùng một Certificate** (các thuộc tính keystore và PEM) khi chúng thể hiện cùng một key material; chọn một mô hình rõ ràng.

Tệp PEM private key cần được quản lý quyền filesystem chặt chẽ. Nếu key có passphrase, cấu hình và cách nạp cần đáp ứng đúng hỗ trợ của Tomcat/SSL implementation. Đối với hệ thống sử dụng JSSE và muốn cấu hình dễ kiểm chứng, PKCS#12 thường là lựa chọn phù hợp.

Cấu hình PEM có thể thay đổi theo phiên bản Tomcat. Hãy kiểm tra tài liệu Certificate của nhánh đang vận hành trước khi triển khai.

## 12. Truststore là gì và chứa loại entry nào?

Truststore là kho các **chứng chỉ/CA mà một bên chấp nhận làm trust anchor** để xác minh peer certificate. Thông thường nó không chứa private key.

Ví dụ truststore dùng cho mTLS phía Tomcat:

```text
client-ca-truststore.p12
  alias: corporate-client-root
    Entry type: trustedCertEntry
    Subject: Example Internal Client Root CA
  alias: partner-client-ca
    Entry type: trustedCertEntry
    Subject: Approved Partner Client CA
```

Khi một client trình bày certificate, Tomcat xác minh certificate đó theo trust material đã cấu hình cùng các chính sách của TLS implementation.

**Truststore không phải danh sách user/role:** nó giúp đánh giá độ tin cậy của certificate. Sau khi chứng chỉ hợp lệ, ánh xạ danh tính TLS thành Principal và role trong ứng dụng có thể cần cấu hình xác thực `CLIENT-CERT`, Realm hoặc cơ chế bảo mật tương ứng.

Không nhập mọi certificate từ Internet vào truststore chỉ để hết lỗi. Mỗi trust anchor làm mở rộng tập chứng chỉ mà hệ thống có thể tin; phải có chủ đích, xác minh fingerprint và phê duyệt của bên quản lý PKI.

## 13. Tạo truststore tin cậy CA bằng keytool

Giả sử tổ chức đã cung cấp một root CA dùng cấp chứng chỉ cho client mTLS. Trước khi nhập, cần xác thực CA certificate và fingerprint bằng kênh tin cậy ngoài file được gửi.

Kiểm tra certificate:

```bash
keytool -printcert -file trusted-client-root.pem
```

Tạo/nhập trusted certificate vào PKCS#12:

```bash
keytool -importcert \
  -alias approved-client-root \
  -file trusted-client-root.pem \
  -keystore client-ca-truststore.p12 \
  -storetype PKCS12
```

`keytool` có thể yêu cầu xác nhận trust và nhập password. Không tắt bước xác minh fingerprint chỉ để script chạy được.

Xác nhận entry:

```bash
keytool -list -v \
  -keystore client-ca-truststore.p12 \
  -storetype PKCS12 \
  -alias approved-client-root
```

Kết quả hợp lý cho CA được nhập là `trustedCertEntry`. Nó không có private key của server hoặc client. Nếu cần dùng intermediate CA như trust anchor, phải hiểu tác động chính sách của việc tin trực tiếp intermediate đó.

## 14. HTTPS một chiều và mutual TLS (mTLS)

Trong HTTPS một chiều phổ biến, **client xác minh server**:

```mermaid
flowchart LR
    T["Tomcat server"]
    K["Server keystore"]
    C["Browser/HTTP client"]
    ROOT["Client trust store"]
    T --- K
    T -->|"Server certificate chain"| C
    C --- ROOT
```

Trong **mTLS**, ngoài bước trên còn có **server xác minh client certificate**:

```mermaid
sequenceDiagram
    participant C as mTLS client
    participant T as Tomcat TLS Connector
    participant CT as Client truststore ở Tomcat
    C->>T: ClientHello
    T-->>C: Server certificate chain
    C->>C: Verify server qua client trust store
    T-->>C: Yêu cầu client certificate
    C->>T: Client certificate chain + chứng minh sở hữu key
    T->>CT: Verify client chain theo trusted CAs
    CT-->>T: Hợp lệ / bị từ chối
    T-->>C: Tiếp tục hoặc kết thúc handshake
```

Bảng phân biệt:

| Chức năng | HTTPS một chiều | mTLS |
|---|---|---|
| Tomcat trình bày server cert + private key | Cần | Cần |
| Client có CA trust để xác minh Tomcat | Cần | Cần |
| Client trình bày client certificate + private key | Không bắt buộc | Cần khi server yêu cầu |
| Tomcat có trust CA để xác minh client | Không cần cho inbound server auth một chiều | Cần hoặc theo trust configuration của mTLS |
| Ánh xạ client certificate thành user/role | Không áp dụng | Cần thiết nếu dùng certificate identity cho authorization |

Một TLS handshake xác nhận client certificate **không tự cấp mọi role** cho ứng dụng. Quyền vẫn phải được kiểm tra bằng chính sách.

## 15. Cấu hình client certificate verification trong Tomcat

Ví dụ minh họa mTLS ở cổng 8443:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig
        protocols="TLSv1.3,TLSv1.2"
        certificateVerification="required"
        truststoreFile="conf/client-ca-truststore.p12"
        truststoreType="PKCS12"
        truststorePassword="${tls.client.truststore.password}">
        <Certificate
            certificateKeystoreFile="conf/tomcat-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="${tls.keystore.password}"
            certificateKeyAlias="tomcat-server"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Ý nghĩa:

- `certificateVerification="required"` yêu cầu client cung cấp certificate hợp lệ cho phiên TLS theo cấu hình Tomcat.
- `truststoreFile` trỏ đến các CA trust anchor dùng kiểm tra certificate client.
- `Certificate` vẫn cấu hình certificate/private key **của server**, không phải certificate client.
- Hai password là placeholder; phải có property source được cấu hình để resolve.

Có thể gặp chế độ verification tùy chọn ở một số cấu hình, nhưng việc “có client cert hoặc không” phải được gắn với yêu cầu bảo mật của endpoint. Không bật chế độ optional rồi mặc định mọi request đều đã được xác thực certificate.

Nếu ứng dụng muốn dùng Principal của client certificate, cần cấu hình cơ chế xác thực phù hợp (ví dụ CLIENT-CERT trong web.xml và Realm tương thích) hoặc xử lý danh tính theo mô hình đã được kiểm chứng. Đừng dùng một HTTP header tùy ý để thay kết quả xác thực TLS.

## 16. Keystore/truststore của Java client khác với Tomcat inbound

Nhiều ứng dụng Tomcat còn **gọi HTTPS outbound** tới database proxy, payment API hoặc dịch vụ nội bộ. Khi Tomcat đóng vai **HTTP client**, hướng trust ngược với inbound server TLS.

Ví dụ:

```mermaid
flowchart LR
    APP["Servlet / Java HTTP client"]
    OUT["Outbound TLS connection"]
    PEER["Internal HTTPS API"]
    TRUST["Java client truststore"]
    APP --> OUT --> PEER
    APP --- TRUST
    TRUST -. "Verify peer API certificate" .-> PEER
```

Trong Java, các system property thường gặp:

```text
javax.net.ssl.trustStore
javax.net.ssl.trustStoreType
javax.net.ssl.trustStorePassword
javax.net.ssl.keyStore
javax.net.ssl.keyStoreType
javax.net.ssl.keyStorePassword
```

Các property này có thể tác động đến JSSE mặc định trong JVM, tùy thư viện và SSLContext được ứng dụng sử dụng. Nếu cấu hình ở mức tiến trình Tomcat, **nhiều web application có thể bị ảnh hưởng cùng lúc**. Một số HTTP client library tự thiết lập trust manager/SSLContext riêng và không dùng tất cả default system property.

Do đó:

- Keystore trong `SSLHostConfig/Certificate` phục vụ danh tính **server inbound** của Connector đó.
- Truststore trong `SSLHostConfig` thường liên quan kiểm tra **client certificate inbound**.
- Java truststore cho **outbound HTTPS** phục vụ ứng dụng Java khi xác minh server bên ngoài.

Đây là ba luồng cần quản lý riêng. Không thêm CA vào truststore mTLS của Tomcat rồi mặc định mọi Java HTTP client trong WAR sẽ tin CA đó.

## 17. TLS termination ở reverse proxy và chặng proxy → Tomcat

Nhiều production deployment kết thúc HTTPS tại Nginx, Apache HTTP Server, ingress hoặc load balancer:

```mermaid
flowchart LR
    BROWSER["Browser"]
    EDGE["Reverse proxy / TLS edge"]
    TOMCAT["Tomcat backend"]
    EDGEKEY["Edge certificate + private key"]
    BROWSER -->|"HTTPS :443"| EDGE
    EDGE --- EDGEKEY
    EDGE -->|"HTTP hoặc HTTPS tùy kiến trúc"| TOMCAT
```

Nếu TLS kết thúc tại proxy:

- Chứng chỉ mà browser nhìn thấy thường thuộc **proxy**, không phải Tomcat.
- Browser chỉ xác minh chain và hostname của proxy trên chặng HTTPS đầu tiên.
- Chặng proxy → Tomcat có thể là HTTP trong mạng được kiểm soát hoặc HTTPS với chính sách trust riêng.
- Nếu proxy kết nối tới Tomcat qua HTTPS, proxy đóng vai TLS client và phải xác minh backend certificate theo cấu hình của nó.
- Nếu dùng mTLS ở proxy, Tomcat chỉ nên tin metadata client identity được proxy chuyển tiếp khi đã bảo vệ chống giả mạo và xác thực đường truyền.

Khi kiểm tra chain bằng `openssl s_client -connect ...:443`, hãy xác định bạn đang nhìn **proxy** hay **Tomcat**. Một kết quả đúng ở edge không chứng minh backend Connector TLS đã được cấu hình đúng.

Nếu proxy gửi `X-Forwarded-Proto` hoặc header tương tự để Tomcat biết scheme gốc, phải thiết lập trusted proxies/RemoteIpValve đúng cách. Header proxy không thay thế xác minh chứng chỉ hoặc TLS giữa các chặng.

## 18. Kiểm tra chuỗi chứng chỉ bằng OpenSSL

### Kiểm tra nội dung certificate

```bash
openssl x509 -in server.crt -noout \
  -subject -issuer -dates \
  -ext subjectAltName
```

Dùng output để xác nhận hostname, issuer và khoảng hiệu lực. Đọc thêm Key Usage, Extended Key Usage và Basic Constraints khi cần:

```bash
openssl x509 -in server.crt -noout -text
```

### Kiểm tra chain offline

Nếu có root và intermediate certificate đã được xác minh:

```bash
openssl verify \
  -CAfile trusted-root.pem \
  -untrusted intermediates.pem \
  server.crt
```

Kết quả `OK` chứng minh chain phù hợp với trust anchor trong phép kiểm tra được chạy, nhưng **không tự chứng minh hostname đã đúng** hay tất cả chính sách của client production đều sẽ chấp nhận.

### Kiểm tra endpoint TLS thực tế

```bash
openssl s_client \
  -connect app.example.test:8443 \
  -servername app.example.test \
  -showcerts \
  -verify_return_error
```

`-servername` gửi **SNI**, giúp server chọn certificate cho đúng hostname khi có nhiều virtual host. `-showcerts` giúp xem các certificate server gửi. Kết quả verify còn phụ thuộc trust store của OpenSSL và thông số CA được cung cấp trên máy kiểm tra.

Nếu dùng private CA, thêm CA file đáng tin cậy:

```bash
openssl s_client \
  -connect app.example.test:8443 \
  -servername app.example.test \
  -CAfile trusted-root.pem \
  -verify_hostname app.example.test \
  -verify_return_error
```

Không tắt kiểm tra hostname/chứng chỉ để coi kết nối đã an toàn. Test bằng hostname và trust anchor giống đường chạy production càng sát càng tốt.

## 19. Kiểm tra từ Java client

Một chứng chỉ có thể được OpenSSL chấp nhận nhưng Java client từ chối nếu hai bên dùng truststore, thuật toán, chính sách JDK hoặc khả năng xây dựng chain khác nhau.

Có thể xem certificate endpoint từ `keytool`:

```bash
keytool -printcert \
  -sslserver app.example.test:8443 \
  -rfc
```

Để thử handshake Java với cấu hình trust cụ thể, dùng một chương trình/HTTP client Java đại diện cho ứng dụng thật. Trong môi trường staging, JSSE có tùy chọn debug:

```text
-Djavax.net.debug=ssl,handshake,trustmanager
```

**Cẩn trọng:** debug TLS có thể tạo rất nhiều log và có khả năng lộ thông tin nhạy cảm về kết nối/metadata trong môi trường thực. Không bật rộng trên production nếu chưa có giới hạn thời gian, bảo vệ log và kế hoạch tắt.

Các thông điệp hữu ích khi chẩn đoán gồm `PKIX path building failed`, `unable to find valid certification path`, `No subject alternative DNS name matching` hoặc `handshake_failure`; mỗi loại có hướng xử lý khác nhau.

## 20. Những lỗi thường gặp với keystore và certificate

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| Tomcat không khởi động HTTPS Connector | Sai đường dẫn, password, type hoặc alias của keystore | Catalina logs; keytool list; quyền đọc file |
| `UnrecoverableKeyException` | Password key/keystore không phù hợp hoặc không giải mã được key | Key entry và key password riêng nếu có |
| `Keystore was tampered with, or password was incorrect` | Password sai hoặc file/type không đúng | Mở bằng keytool với đúng storetype |
| Alias tồn tại nhưng không có private key | Entry là trustedCertEntry thay vì PrivateKeyEntry | `keytool -list -v -alias ...` |
| Browser báo certificate expired | Leaf/intermediate đã hết hạn hoặc máy sai giờ | `Not After`, chain và đồng bộ NTP |
| Browser báo hostname mismatch | SAN không bao phủ hostname trong URL | SAN, SNI, DNS, host thực tế |
| Java client báo `PKIX path building failed` | Thiếu trust anchor/intermediate hoặc sai chain | Truststore client, chain server gửi, CA policy |
| Một browser hoạt động nhưng client khác thất bại | Intermediate thiếu, trust store/policy khác nhau | Kiểm tra endpoint và nhiều client |
| Server gửi certificate không mong muốn | SNI/SSLHostConfig/alias sai | `openssl s_client -servername ...`, mapping hostname |
| mTLS báo `bad_certificate` / `unknown_ca` | Truststore server không tin CA của client hoặc certificate không phù hợp | CA chain client, truststore, EKU, policy |
| TLS handshake thành công nhưng ứng dụng trả 403 | Client cert được tin nhưng chưa có Principal/role phù hợp | CLIENT-CERT auth, Realm và authorization |
| TLS báo `protocol_version` | Phiên bản TLS giữa client/server không giao nhau | Protocols, JDK/SSL implementation và policy |
| Sửa certificate nhưng client vẫn thấy bản cũ | Chưa reload/restart đúng TLS endpoint hoặc đang kiểm tra proxy | Process, Connector, edge certificate và deployment |
| `permission denied` khi đọc key | Tài khoản chạy Tomcat không có quyền đọc | Owner, ACL và quyền filesystem |

Không giải quyết lỗi trust bằng cách cấu hình `TrustManager` luôn chấp nhận mọi certificate, bật hostname verifier bỏ kiểm tra hoặc dùng tùy chọn bỏ verify cho production. Những cách đó vô hiệu hóa lợi ích xác thực của TLS.

## 21. Quy trình chẩn đoán theo lớp

Khi HTTPS thất bại, hãy làm theo thứ tự:

1. **Xác định TLS endpoint:** browser → proxy hay proxy → Tomcat, cổng và hostname cụ thể.
2. **Kiểm tra network:** port có listen, route/firewall có thông suốt, timeout xảy ra ở đâu.
3. **Kiểm tra protocol:** TLS versions và SNI được gửi, cipher groups/algorithms tương thích.
4. **Kiểm tra danh tính server:** keystore có PrivateKeyEntry, alias đúng, key khớp certificate.
5. **Kiểm tra certificate:** SAN, thời hạn, EKU, chain từ leaf đến intermediate.
6. **Kiểm tra trust anchor:** client thực sự dùng truststore nào; root CA có được tin không.
7. **Nếu mTLS:** client có private key và certificate phù hợp; Tomcat dùng truststore nào để xác minh client.
8. **Kiểm tra application auth:** nếu handshake thành công nhưng trả 401/403, chuyển sang Realm/Principal/role thay vì tiếp tục sửa TLS.
9. **Đối chiếu log:** Tomcat connector logs, reverse proxy logs, client TLS diagnostics với timestamp/correlation ID.
10. **Tái hiện bằng cấu hình giống production:** hostname thật, cùng SNI, cùng CA và không tắt verify.

Một lỗi HTTP 502 ở reverse proxy có thể do backend connection/TLS thất bại, nhưng 502 không chỉ ra chính xác certificate hay key nào sai. Cần kiểm tra log tại **proxy và Tomcat**.

## 22. Rotation, gia hạn và thu hồi chứng chỉ

Certificate có thời hạn, private key có thể phải thay theo chính sách và CA có thể thay chain. Quản lý TLS là một quy trình vận hành liên tục, không phải cấu hình một lần.

Một quy trình an toàn:

1. Ghi nhận inventory: hostname, cổng, SNI, TLS termination point, CA, certificate serial, expiry, alias, keystore path và owner.
2. Cấp hoặc tạo key/certificate mới theo chính sách; bảo vệ private key ngay từ lúc sinh.
3. Xác minh leaf, intermediate, SAN, EKU và key matching bằng công cụ offline.
4. Đóng gói keystore mới hoặc cập nhật PEM ở **đường dẫn được quản lý**; không ghi đè trực tiếp khi chưa có kế hoạch rollback.
5. Phân phối secret và file qua kênh an toàn; đặt owner/quyền đọc chỉ cho service account cần thiết.
6. Thử trên staging cùng JDK/Tomcat/SSL implementation thực tế.
7. Triển khai rolling theo node nếu có cluster; cập nhật proxy/ingress nếu là nơi kết thúc TLS.
8. Reload/restart Connector hoặc instance bằng quy trình **được hỗ trợ và kiểm chứng**; không giả định mọi bản Tomcat tự tải lại key.
9. Kiểm tra endpoint thật bằng SNI từ ngoài và từ chặng proxy → backend nếu có.
10. Giữ artifact cũ phục vụ rollback theo chính sách bảo mật, sau đó thu hồi/xóa khóa cũ đúng quy trình.

Tự động cảnh báo certificate sắp hết hạn trước nhiều mốc thời gian giúp tránh outage. Cần theo dõi **cả leaf lẫn intermediate** và xác định đúng endpoint, tránh chỉ quan sát file trên disk mà bỏ qua certificate đang được tiến trình thực tế trình bày.

### Revocation cần thiết nhưng không thay hạn dùng

CRL/OCSP và các cơ chế thu hồi có mức hỗ trợ, chính sách và thực thi khác nhau ở từng client/SSL stack. Không giả định mọi client luôn kiểm tra revocation online. Nếu private key có nguy cơ lộ, cần kích hoạt quy trình sự cố PKI, thu hồi, thay key và certificate, không chỉ đợi expiry.

## 23. Bí mật và quyền truy cập file

Keystore có private key là tài sản nhạy cảm. Nếu kẻ tấn công lấy được private key, họ có thể giả mạo endpoint trong những điều kiện phù hợp. Vì vậy:

- Không commit PKCS#12 chứa private key, PEM private key hoặc password vào source repository.
- Không đóng gói private key vào WAR, Docker image công khai hoặc file được web server phục vụ.
- Dùng file permissions/ACL chỉ cho tài khoản dịch vụ và nhóm vận hành được phê duyệt.
- Tách secret giữa dev, staging, production.
- Không dùng password mẫu như `changeit` cho khóa production.
- Ưu tiên secret manager/managed identity/HSM khi yêu cầu bảo mật đòi hỏi.
- Tránh ghi password ở command-line argument và debug log.
- Backup có mã hóa, kiểm soát truy cập và quy trình phục hồi/rotation.
- Khi chia sẻ file certificate công khai, nhớ rằng **certificate không phải private key**; vẫn cần xác nhận file không vô tình chứa private key.

Trong container/Kubernetes, việc mount secret vào filesystem phải đi cùng quy tắc phân quyền, quan sát rotation và cơ chế reload. Việc platform cập nhật secret file không bảo đảm Tomcat đã nạp key material mới.

## 24. Bài thực hành kiểm chứng đầu cuối

Thực hành trên một Tomcat staging:

1. Chuẩn bị hostname thử nghiệm `app.example.test` và DNS/hosts mapping hợp lệ.
2. Tạo keystore PKCS#12 và CSR, yêu cầu CA nội bộ ký một leaf có SAN đúng hostname.
3. Nhập/đóng gói đầy đủ leaf và intermediate, giữ private key trong keystore.
4. Kiểm tra `PrivateKeyEntry`, alias, chain length, expiry bằng keytool.
5. Cấu hình `SSLHostConfig` trong Tomcat với keystore, password được cấp an toàn và TLS versions phù hợp.
6. Khởi động Tomcat, dùng OpenSSL với SNI để kiểm tra certificate mà server gửi.
7. Cài trust anchor vào **client kiểm thử** theo quy trình được cho phép; xác minh request HTTPS thành công **không bỏ verify**.
8. Cố tình kiểm tra bằng hostname khác (trong staging) để thấy lỗi SAN mismatch.
9. Thử bỏ một intermediate khỏi chain trên môi trường thử nghiệm để xem hành vi client; khôi phục ngay sau kiểm thử.
10. Tạo truststore CA cấp client certificate, bật mTLS trên Connector staging và kiểm tra client có/không có certificate.
11. Nếu kết nối qua reverse proxy, kiểm tra hai chặng TLS riêng; so sánh certificate của edge và backend.
12. Diễn tập rotation keystore mới và rollback, xác minh endpoint thực tế sau deploy.

Kết quả cần ghi: hostname/SNI, certificate serial và expiry, issuer, danh sách intermediate, trust anchor, alias và entry type, TLS version, vị trí TLS termination, status handshake và thời gian phản hồi. Không ghi password hoặc private key vào báo cáo thực hành.

## 25. Checklist HTTPS/TLS trước production

- [ ] Xác định chính xác TLS termination point: proxy/ingress hay Tomcat Connector.
- [ ] Server có private key tương ứng với leaf certificate và được bảo vệ quyền truy cập.
- [ ] Keystore chứa PrivateKeyEntry đúng alias, đúng store type và chain hợp lệ.
- [ ] SAN của leaf khớp tất cả hostname được phép dùng.
- [ ] Certificate còn hạn, đúng mục đích serverAuth và có thuật toán phù hợp policy.
- [ ] Server trình bày đầy đủ intermediate chain cần thiết, không dựa vào browser tự tải.
- [ ] Client xác minh certificate bằng trust anchor hợp lệ và không tắt hostname verification.
- [ ] Phân biệt server keystore với Tomcat truststore dùng cho client mTLS.
- [ ] Nếu dùng mTLS, cấu hình CA trust phía server và ánh xạ Principal/role rõ ràng.
- [ ] Nếu dùng outbound HTTPS, xác định truststore của Java HTTP client riêng với inbound Connector.
- [ ] Nếu dùng SNI/nhiều hostname, kiểm tra đúng certificate của từng SSLHostConfig.
- [ ] Giới hạn TLS versions và ciphers theo policy với JDK/SSL implementation hỗ trợ.
- [ ] Cấu hình property/secret source thật sự resolve password placeholder.
- [ ] Kiểm tra quyền filesystem trên private key/keystore và không commit secret.
- [ ] Kiểm thử kết nối qua proxy và backend như topology production.
- [ ] Có lịch rotation, cảnh báo expiry, quy trình thu hồi và phương án rollback.
- [ ] Đọc log từ cả client, proxy và Tomcat khi có lỗi handshake/PKIX.
- [ ] Không sử dụng trust-all TrustManager hoặc bỏ hostname verification trên production.

**Keystore cung cấp khóa và chứng chỉ để Tomcat chứng minh danh tính của mình; truststore xác định những CA mà một bên chấp nhận tin cậy; certificate chain nối leaf đến trust anchor đã có tại bên kiểm tra.** Khi quản lý đúng cả ba thành phần, cấu hình HTTPS sẽ đáng tin cậy hơn, dễ gia hạn và dễ chẩn đoán sự cố, kể cả trong mô hình reverse proxy, TLS trực tiếp hoặc mutual TLS.
