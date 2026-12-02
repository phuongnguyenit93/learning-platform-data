# JKS, PKCS12 và vật liệu chứng chỉ theo cấu hình được hỗ trợ

Một Tomcat Connector phục vụ HTTPS phải có **danh tính của server**: private key và chứng chỉ TLS tương ứng, thường kèm chuỗi chứng chỉ của các CA trung gian. Khi bật xác thực bằng chứng chỉ client (mutual TLS — mTLS), Tomcat còn cần **danh sách CA tin cậy** hoặc một cơ chế xác minh khác để kiểm tra chứng chỉ do client xuất trình. Vật liệu TLS đó có thể được lưu trong Java KeyStore (JKS), PKCS#12, PEM hoặc một kho khóa do provider/hệ điều hành quản lý.

Vấn đề thực tế không chỉ là chọn file `.jks` hay `.p12`. Người vận hành còn phải xác định loại keystore thực, alias của private key, mật khẩu kho khóa, mật khẩu khóa riêng, chain, SAN/Extended Key Usage, tên SNI và bộ TLS implementation mà Tomcat dùng. Một cấu hình nhìn hợp lệ nhưng thiếu private key hoặc sai alias có thể khiến Connector không khởi động; một chứng chỉ còn hạn nhưng thiếu SAN hoặc intermediate vẫn làm client từ chối kết nối.

Bài học tập trung vào **JKS, PKCS12 và vật liệu chứng chỉ theo những cấu hình Tomcat hỗ trợ**. Các ví dụ tương ứng Apache Tomcat 11.0.x với NIO Connector, sử dụng những giá trị minh họa không chứa secret thật. Khi sử dụng Tomcat 9/10, bản vá/JDK/provider khác hoặc cấu hình ở reverse proxy, cần đối chiếu tài liệu đúng môi trường.

## 1. Những thành phần thật sự tham gia TLS

### 1.1. Server certificate và private key

Chứng chỉ X.509 của server cung cấp thông tin về:

- **Subject / SAN (Subject Alternative Name):** những DNS name hoặc IP mà client có thể dùng để kiểm tra tên máy chủ.
- **Public key:** khóa công khai gắn với certificate.
- **Issuer:** CA đã cấp certificate.
- **Validity:** thời điểm `Not Before` và `Not After`.
- **Key Usage / Extended Key Usage (EKU):** mục đích sử dụng, thường có `serverAuth` cho TLS server.
- **Digital signature:** chữ ký của issuer để client kiểm tra chuỗi tin cậy.

Private key tương ứng phải được server giữ bí mật. Chứng chỉ và private key là một **cặp khóa**: chứng chỉ công khai có thể phân phối cho client, nhưng private key **không bao giờ** được gửi cho client.

Ví dụ cấu trúc:

```text
TLS server identity
├── Private key                     BÍ MẬT
└── Leaf/server certificate         Có thể công khai
    ├── SAN = orders.example.test
    ├── EKU = serverAuth
    └── Issuer = Intermediate CA
```

Không thể lấy một file certificate-only rồi đặt làm server keystore để thay thế private key. Khi TLS handshake yêu cầu server chứng minh quyền sở hữu key, cấu hình phải cung cấp được private key tương ứng.

### 1.2. Certificate chain và trust anchor

Một PKI phổ biến có ba mức:

```mermaid
flowchart TB
    R[Root CA certificate<br/>Client tin cậy từ trust store]
    I[Intermediate CA certificate]
    L[Server leaf certificate<br/>orders.example.test]
    R -->|Ký chứng chỉ trung gian| I
    I -->|Ký chứng chỉ máy chủ| L
    L -->|Server gửi khi handshake| C[TLS client xác minh chain + tên + thời hạn]
    I -->|Server thường gửi intermediate| C
    R -.->|Client có sẵn trust anchor| C
```

Server thường gửi **leaf và các intermediate cần thiết**, nhưng không nhất thiết gửi root CA. Client dùng trust anchor từ OS/browser/JVM truststore của **chính client** để đánh giá chuỗi tin cậy.

Phân biệt:

- **Leaf certificate:** chứng chỉ của tên miền HTTPS.
- **Intermediate chain:** các chứng chỉ CA trung gian giúp xây dựng đường tin cậy.
- **Root CA:** trust anchor do bên xác minh quản lý.
- **Private key:** bằng chứng server sở hữu khóa tương ứng; không nằm trong chain công khai.

Thiếu intermediate có thể khiến một số client báo `unable to get local issuer certificate` dù trình duyệt khác vẫn hoạt động vì đã cache intermediate.

### 1.3. Keystore và truststore

| Thành phần | Chứa gì? | Tomcat dùng để làm gì? |
|---|---|---|
| **Server keystore** | PrivateKeyEntry gồm private key + certificate chain; có thể có entry khác | Chứng minh danh tính của **Tomcat server** |
| **Server truststore** | Trusted CA certificates và policy tin cậy | Kiểm tra **client certificate** nếu bật mTLS |
| **Client truststore** | CA mà client tin | Kiểm tra **server certificate** do Tomcat gửi |
| **Client keystore** | Private key + certificate của client | Client tự chứng minh danh tính khi Tomcat yêu cầu mTLS |

Một kho có thể chứa nhiều loại entry, nhưng khi thiết kế sản phẩm nên tách trách nhiệm rõ ràng. **Keystore không mặc nhiên là truststore.** Nếu người vận hành chỉ thêm root CA vào server keystore mà không có PrivateKeyEntry của server, Connector vẫn không có khóa riêng để làm HTTPS.

### 1.4. Ai thực sự kết thúc TLS?

```text
Mô hình A — TLS trực tiếp tại Tomcat:
Browser -- HTTPS --> Tomcat :8443 -- Servlet

Mô hình B — TLS kết thúc ở proxy:
Browser -- HTTPS --> Nginx/LB -- HTTP --> Tomcat :8080

Mô hình C — Re-encryption:
Browser -- HTTPS --> Nginx/LB -- HTTPS --> Tomcat :8443
```

Trong mô hình B, certificate public phía browser thuộc **proxy**, không thuộc Tomcat. Không cần cấu hình server keystore HTTPS cho Connector HTTP thuần chỉ vì người dùng bên ngoài truy cập URL có `https://`. Trong mô hình C, proxy là TLS client ở hop phía sau và phải xác minh chứng chỉ backend theo chính sách; nếu dùng mTLS ở backend thì cả hai phía đều cần vật liệu TLS tương ứng.

Cấu hình `scheme`, `secure`, `proxyName`, `proxyPort` và header forwarded ảnh hưởng cách Servlet nhận biết URL bên ngoài; chúng **không thay thế** việc thực hiện TLS handshake hoặc kiểm chứng chứng chỉ.

## 2. So sánh JKS, PKCS12, PEM và kho khóa khác

### 2.1. JKS

**JKS (Java KeyStore)** là định dạng keystore truyền thống của Java. Nó được thao tác chủ yếu bằng `keytool` và các API `java.security.KeyStore`.

Ưu điểm:

- Tương thích với nhiều ứng dụng Java legacy.
- Hỗ trợ entry chứng chỉ tin cậy và private key.
- Dễ xem alias và certificate chain bằng `keytool`.

Hạn chế:

- Mang tính Java-specific, khó trao đổi trực tiếp với nhiều phần mềm TLS ngoài Java.
- Không nên nhầm bảo vệ bằng mật khẩu của file JKS với một secret manager/HSM.
- Có thể trở thành vấn đề bảo trì khi quy trình cấp chứng chỉ chỉ xuất file PEM/PFX.

JKS vẫn được Tomcat hỗ trợ; không cần chuyển mọi hệ thống legacy ngay nếu đã có chính sách quản lý khóa và kiểm thử tương thích. Với quy trình cấp phát mới đa nền tảng, PKCS12 thường thuận lợi hơn.

### 2.2. PKCS12

**PKCS#12** là định dạng trao đổi khóa/chứng chỉ tiêu chuẩn, thường mang phần mở rộng `.p12` hoặc `.pfx`. Một file có thể chứa private key, certificate chain và metadata như alias/friendly name.

Ưu điểm:

- Tương tác với Java `keytool`, OpenSSL, hệ sinh thái Windows và nhiều công cụ quản lý certificate.
- Có thể đóng gói một server identity thành một file dễ kiểm soát/version.
- Phù hợp cho CI/CD khi CA phát certificate và key ở dạng PEM.

Lưu ý:

- File `.p12` vẫn chứa **private key nhạy cảm**; cần bảo vệ mật khẩu và ACL.
- Một số tool/provider yêu cầu password bảo vệ private key và store giống nhau.
- Một file PKCS12 có thể có nhiều key entry; phải xác định alias được chọn.
- Mức tương thích thuật toán mã hóa bên trong PKCS12 phụ thuộc JDK/provider/OpenSSL version.

### 2.3. PEM

**PEM** là cách mã hóa Base64 với marker phân biệt nội dung certificate và private key. Trong tài liệu này không hiển thị khối private key, kể cả key giả, để tránh nhầm với secret có thể sử dụng.

```text
server.crt     PEM-encoded X.509 certificate (public)
server.key     PEM-encoded private key (secret)
chain.pem      PEM-encoded issuer/intermediate certificates (public)
```

Một file PEM có thể chứa một hoặc nhiều certificate; một file key PEM chứa private key có thể được mã hóa hoặc không được mã hóa bằng passphrase.

Tomcat 11 hỗ trợ cấu hình kiểu PEM **trực tiếp** bằng `certificateFile`, `certificateKeyFile` và `certificateChainFile`. Đây là **kiểu thuộc tính OpenSSL**, nhưng tài liệu Tomcat xác nhận các Connector TLS hiện đại hỗ trợ cả kiểu cấu hình JSSE và OpenSSL bất kể TLS implementation, miễn không trộn hai kiểu trong cùng nhóm.

### 2.4. PKCS11, Windows certificate store và provider

Ngoài JKS/PKCS12, Java provider có thể cung cấp:

- **PKCS11:** khóa đặt trong HSM/token qua provider, thường không xuất private key ra file.
- **Windows-MY / Windows-MY-LOCALMACHINE:** chứng chỉ và private key từ Windows Certificate Store.
- **DKS hoặc provider-specific store:** cần URI/provider/configuration tương ứng.

Không giả định mọi provider hỗ trợ cùng chức năng hoặc cú pháp. Với Windows-MY, Tomcat 11 khuyến nghị ép dùng JSSE Java TLS implementation vì private key trong Windows store không được trả ở dạng encoded cho OpenSSL implementation.

### 2.5. Bảng lựa chọn nhanh

| Tiêu chí | JKS | PKCS12 | PEM trực tiếp |
|---|---|---|---|
| Lưu server private key + chain | Có | Có | Có, thường tách file |
| Công cụ thao tác | `keytool` | `keytool`, `openssl` | `openssl`, CA tool |
| Tính di động | Chủ yếu Java | Rộng | Rộng |
| Chỉ định trong Tomcat | `certificateKeystoreType="JKS"` | `certificateKeystoreType="PKCS12"` | `certificateFile` + `certificateKeyFile` |
| Chọn key qua alias | Có | Có | Không dùng key alias kiểu Java keystore |
| Rủi ro phổ biến | Legacy store/password | Alias, mật khẩu, PKCS12 encryption compatibility | Key lộ do ACL, ghép sai chain/key, parse PEM |
| Nên dùng khi | Duy trì hệ thống Java cũ | Môi trường Java mới, artifact đa nền tảng | Pipeline CA phát PEM và TLS endpoint hỗ trợ trực tiếp |

**Một bẫy quan trọng:** JDK hiện đại mặc định `keytool` tạo PKCS12; riêng Tomcat 11, nếu không khai `certificateKeystoreType` và không có system property `javax.net.ssl.keyStoreType`, giá trị mặc định được tài liệu Tomcat công bố vẫn là **JKS**. Để tránh sai lệch, luôn khai tường minh cả type khi dùng PKCS12.

## 3. Kiểm tra chứng chỉ trước khi cấu hình Tomcat

### 3.1. SAN quan trọng hơn Common Name

Client HTTPS hiện đại kiểm tra hostname chủ yếu qua **Subject Alternative Name**. Certificate chỉ có `CN=orders.example.test` mà không có DNS SAN phù hợp có thể bị từ chối.

Ví dụ:

```text
Subject: CN=orders.example.test
X509v3 Subject Alternative Name:
    DNS:orders.example.test
    DNS:api.orders.example.test
```

Nếu client dùng IP trực tiếp, SAN phải chứa IP address tương ứng; một entry DNS chứa chuỗi IP không nhất thiết được coi là IP SAN hợp lệ.

Wildcard như `*.example.test` chỉ khớp phạm vi theo quy tắc hostname verification; không nên kỳ vọng khớp `a.b.example.test` hoặc domain gốc `example.test`.

### 3.2. Certificate phải phù hợp TLS server authentication

Với certificate server cần kiểm tra:

- Key pair thực sự khớp.
- Certificate chưa hết hạn và đã đến thời điểm có hiệu lực.
- SAN bao gồm hostname mà client gọi.
- EKU cho phép `serverAuth`, nếu EKU được khai báo.
- Key Usage và thuật toán phù hợp với handshake/TLS stack.
- Issuer chain có thể xây tới một CA được client tin.
- Thuật toán/độ dài khóa đáp ứng chính sách bảo mật hiện hành.

Tomcat 11 khi tự chọn alias có xét EKU `serverAuth`/`anyExtendedKeyUsage` hoặc certificate không có EKU. Nhưng nếu **cấu hình alias tường minh**, Tomcat thông thường dùng alias đó dù certificate có thể không phù hợp; cần kiểm tra trước trong pipeline.

### 3.3. Xem certificate PEM bằng OpenSSL

```bash
# Xem subject, issuer, hạn và thông tin SAN/EKU.
openssl x509 -in server.crt -noout -text

# Chỉ in ngày hiệu lực.
openssl x509 -in server.crt -noout -dates

# Kiểm tra certificate còn hiệu lực ít nhất 30 ngày nữa.
openssl x509 -in server.crt -noout -checkend 2592000

# Xem fingerprint SHA-256 công khai.
openssl x509 -in server.crt -noout -fingerprint -sha256
```

`openssl x509` đọc public certificate; không cần/không nên gửi private key sang hệ thống phân tích bên ngoài.

### 3.4. Kiểm tra private key khớp certificate

Có thể so sánh public key được xuất từ certificate với public key của private key:

```bash
# In hash của public key trích từ certificate.
openssl x509 -in server.crt -pubkey -noout |
  openssl pkey -pubin -outform DER |
  openssl dgst -sha256

# In hash của public key tính từ private key.
openssl pkey -in server.key -pubout -outform DER |
  openssl dgst -sha256
```

Hai hash cần giống nhau. Lệnh thứ hai có thể yêu cầu passphrase để đọc private key. Không in key ra terminal/log và không dùng `-nodes` khi export nội dung nhạy cảm trong môi trường không kiểm soát.

Với key nằm trong HSM/Windows store không xuất được, dùng phương pháp do provider hỗ trợ thay vì cố export key.

### 3.5. Chain đầy đủ không có nghĩa trust vô điều kiện

Một chain có thể đúng thứ tự nhưng client vẫn từ chối nếu:

- Root CA không nằm trong truststore client.
- Certificate bị thu hồi hoặc chưa hợp lệ.
- Hostname/SAN không khớp.
- Thuật toán không đáp ứng security policy.
- Chain thiếu intermediate, đảo thứ tự hoặc chứa issuer sai.

Thực hiện kiểm chứng bằng công cụ **của client thực tế** và chính hostname production, không chỉ bằng `openssl x509 -text`.

## 4. Kiến trúc cấu hình TLS của Tomcat Connector

### 4.1. `Connector` → `SSLHostConfig` → `Certificate`

Trong Tomcat 11, cấu hình HTTPS đặt trong `server.xml`, theo cấu trúc:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate ... />
    </SSLHostConfig>
</Connector>
```

Đây chỉ là khung mô tả; cần thêm vật liệu certificate ở vị trí `...`. Các phần tử có nhiệm vụ:

- `Connector`: port/protocol, bật TLS, thiết lập thuộc tính request HTTPS.
- `SSLHostConfig`: cấu hình TLS virtual host (SNI), protocol versions, mTLS, truststore và cipher policy.
- `Certificate`: server key/certificate và cách nạp vật liệu bằng JKS/PKCS12/PEM/provider.

Mỗi TLS Connector cần có ít nhất một `SSLHostConfig`; mỗi SSLHostConfig thường cần ít nhất một Certificate (ngoại lệ cấu hình PreSharedKey dùng OpenSSL).

### 4.2. JSSE implementation khác JSSE configuration style

Đây là hai khái niệm không trùng nhau:

- **TLS implementation:** JSSE Java, OpenSSL thông qua Tomcat Native hoặc OpenSSL FFM khi runtime hỗ trợ.
- **Configuration style:** nhóm thuộc tính Java keystore (JSSE style) hoặc file PEM (OpenSSL style).

Tài liệu Tomcat 11 cho phép cả hai kiểu thuộc tính cấu hình trên NIO/NIO2 TLS Connector độc lập với TLS implementation, với điều kiện sử dụng **nhất quán mỗi nhóm thuộc tính**; không trộn `certificateKeystoreFile` và `certificateKeyFile` để tạo một identity.

Nếu buộc dùng một implementation cụ thể, có thể pin:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true"
           sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation">
    <SSLHostConfig>
        <Certificate ... />
    </SSLHostConfig>
</Connector>
```

Không nhất thiết phải pin implementation cho mọi ứng dụng. Tuy nhiên, nếu dựa trên Windows certificate store hoặc một provider key không xuất được, pin JSSE Java có thể cần thiết.

### 4.3. Thuộc tính quan trọng cho keystore style

| Thuộc tính trong `<Certificate>` | Ý nghĩa |
|---|---|
| `certificateKeystoreFile` | File JKS/PKCS12 hoặc URI/provider store |
| `certificateKeystoreType` | Type, ví dụ `JKS` hoặc `PKCS12` |
| `certificateKeystorePassword` | Mật khẩu truy cập keystore (tránh ghi rõ trong XML) |
| `certificateKeystorePasswordFile` | File chứa mật khẩu keystore, được ưu tiên hơn password inline |
| `certificateKeyAlias` | Alias PrivateKeyEntry dùng cho TLS server |
| `certificateKeyPassword` | Password riêng của private key nếu khác store password |
| `certificateKeyPasswordFile` | File password riêng của private key |
| `certificateKeystoreProvider` | Provider Java nếu không dùng mặc định |
| `type` | Loại certificate: `RSA`, `EC`, `DSA`, `MLDSA` hoặc `UNDEFINED` |

Các file tương đối thông thường được giải quyết từ `$CATALINA_BASE`. Sử dụng đường dẫn tuyệt đối hoặc đường dẫn tương đối có chủ đích; không dựa vào thư mục hiện tại của terminal hay thư mục home của admin đang đăng nhập.

### 4.4. Thuộc tính quan trọng cho PEM style

| Thuộc tính | Ý nghĩa |
|---|---|
| `certificateFile` | File PEM chứa server leaf certificate |
| `certificateKeyFile` | File PEM chứa private key phù hợp |
| `certificateChainFile` | File PEM chứa chain của issuing CA, **không đặt leaf làm phần tử đầu** |
| `certificateKeyPassword` | Passphrase của private key PEM nếu có |
| `certificateKeyPasswordFile` | File chứa passphrase PEM key |
| `type` | Loại certificate khi cần phân biệt nhiều key type |

Dùng `certificateFile="conf/tls/server.crt"` cùng `certificateKeyFile="conf/tls/server.key"`. Đừng dồn private key vào cùng file certificate chỉ để giảm số file; tài liệu Tomcat ghi nhận mặc định fallback đó nhưng **không khuyến nghị**.

## 5. Cấu hình HTTPS bằng PKCS12

### 5.1. Cấu trúc file

Ví dụ đặt vật liệu tại:

```text
$CATALINA_BASE/
├── conf/
│   ├── server.xml
│   └── tls/
│       ├── orders-server.p12
│       └── orders-server.p12.pass
├── logs/
├── temp/
└── webapps/
    └── orders.war
```

File `.p12` chứa server PrivateKeyEntry cùng certificate chain. File `.pass` là secret, **không** đóng gói vào WAR, không commit Git và không để HTTP endpoint đọc được. Cần thiết lập ACL để chỉ service account Tomcat và hệ thống cấp secret được phép đọc.

### 5.2. Ví dụ SSLHostConfig dùng PKCS12

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">

    <SSLHostConfig hostName="_default_"
                   protocols="TLSv1.2,TLSv1.3">

        <Certificate
            certificateKeystoreFile="conf/tls/orders-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePasswordFile="conf/tls/orders-server.p12.pass"
            certificateKeyAlias="orders-server"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Giải thích:

1. `port="8443"`: cổng HTTPS nội bộ hoặc môi trường thử nghiệm. Muốn nghe 443 có thể cần cấp quyền/cấu hình hệ điều hành riêng.
2. `SSLEnabled="true"`: bật TLS cho Connector.
3. `scheme="https" secure="true"`: Servlet thấy request là secure.
4. `protocols="TLSv1.2,TLSv1.3"`: chỉ bật TLS 1.2/1.3 nếu JDK/TLS implementation và client hỗ trợ.
5. `certificateKeystoreFile`: đường dẫn tới PKCS12 tính từ `CATALINA_BASE`.
6. `certificateKeystoreType="PKCS12"`: **khai báo tường minh** để tránh nhầm default JKS.
7. `certificateKeystorePasswordFile`: Tomcat lấy password từ file bảo vệ quyền đọc.
8. `certificateKeyAlias="orders-server"`: chọn đúng PrivateKeyEntry.
9. `type="RSA"`: vì certificate trong ví dụ dùng RSA.

Nếu private key entry có password riêng khác store password, cấu hình thêm `certificateKeyPasswordFile` hoặc thuộc tính tương ứng phù hợp. Với PKCS12 tạo bởi nhiều công cụ, thường sử dụng cùng password cho store/key để tương thích; phải kiểm tra thực tế.

### 5.3. Kiểm tra alias trong PKCS12

```bash
keytool -list -v \
  -keystore /srv/tomcat-orders/conf/tls/orders-server.p12 \
  -storetype PKCS12
```

Khi nhập đúng password, đầu ra cần có:

```text
Alias name: orders-server
Entry type: PrivateKeyEntry
Certificate chain length: 2
```

Đây là đầu ra **minh họa**. Chain length phụ thuộc CA và file import. Quan trọng là entry type phải là `PrivateKeyEntry`, không phải chỉ `trustedCertEntry`.

Nếu có nhiều PrivateKeyEntry, hãy cấu hình `certificateKeyAlias` để chọn chính xác bản có SAN/EKU đúng. Không dựa vào thứ tự liệt kê alias trong keystore.

### 5.4. JDK và Tomcat có thể mặc định khác nhau

Tài liệu Oracle `keytool` cho JDK hiện đại nêu default `keystore.type=pkcs12`. Tài liệu Tomcat 11 cho biết khi `certificateKeystoreType` không cấu hình, Tomcat mặc định dùng `JKS` nếu không có system property override.

Một file tên `server.jks` không bảo đảm format JKS; một file `server.p12` cũng không chứng minh type nếu ai đó đổi tên thủ công. **Kiểm tra format thực và khai type rõ trong cấu hình**.

Một số JDK provider có compatibility mode để đọc định dạng khác type được yêu cầu; đừng dựa vào khả năng tự nhận dạng này như một hợp đồng production.

## 6. Cấu hình HTTPS bằng JKS

### 6.1. Ví dụ dùng JKS có chủ đích

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/orders-server.jks"
            certificateKeystoreType="JKS"
            certificateKeystorePasswordFile="conf/tls/orders-server.jks.pass"
            certificateKeyAlias="orders-server"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Khi dùng JKS, đảm bảo alias `orders-server` có PrivateKeyEntry và certificate chain phù hợp. Không đặt một CA-only truststore dưới `certificateKeystoreFile` rồi mong Tomcat tự tạo server identity.

### 6.2. Vì sao nên giữ type tường minh?

Ngay cả khi Tomcat 11 mặc định JKS, việc khai `certificateKeystoreType="JKS"` giúp:

- Tránh hiểu sai khi chuyển file giữa môi trường dùng JDK khác.
- Giúp người vận hành biết format đúng thay vì suy luận từ đuôi file.
- Tạo release manifest rõ ràng.
- Giảm lỗi khi di chuyển sang PKCS12 hoặc provider khác.

Đừng dùng keystore type như một công cụ bảo mật thay cho bảo vệ secret và private key.

### 6.3. Di chuyển JKS → PKCS12

Nếu một ứng dụng cũ dùng JKS, có thể chuyển bằng `keytool -importkeystore`:

```bash
keytool -importkeystore \
  -srckeystore orders-server.jks \
  -srcstoretype JKS \
  -destkeystore orders-server.p12 \
  -deststoretype PKCS12
```

Tool sẽ yêu cầu password phù hợp. Đảm bảo:

- File đích chưa có entry/alias xung đột ngoài ý muốn.
- Có đủ chain và private key sau import.
- Có bản sao artifact gốc được bảo vệ để rollback.
- Password policy của file đích được áp dụng.
- `server.xml` chuyển sang `certificateKeystoreType="PKCS12"` và file đúng.
- Đã test handshake, hostname, chain và ứng dụng trước production.

Không xóa ngay JKS cũ sau khi vừa chạy lệnh; kiểm tra keystore mới và rollout trên staging.

## 7. Tạo PKCS12 self-signed cho môi trường lab

### 7.1. Vì sao self-signed chỉ nên dùng cho lab?

Self-signed certificate giúp học cấu trúc keystore và TLS handshake mà không cần một CA production. Tuy nhiên browser/client thông thường sẽ không tin certificate đó nếu chưa đưa vào truststore. **Không sử dụng tự ký rồi vô hiệu hóa xác minh TLS trên production**.

### 7.2. Tạo bằng `keytool -genkeypair`

Ví dụ trên JDK hỗ trợ RSA và SAN:

```bash
keytool -genkeypair \
  -alias orders-server \
  -keyalg RSA \
  -keysize 3072 \
  -validity 30 \
  -dname "CN=localhost, OU=Lab, O=Example, C=VN" \
  -ext "SAN=dns:localhost,ip:127.0.0.1" \
  -storetype PKCS12 \
  -keystore orders-lab.p12
```

Lệnh hỏi password tương tác. Không đưa password trong tham số `-storepass` ở command dùng chung hoặc CI log.

Nội dung lab:

- Alias `orders-server`.
- RSA key 3072 bit.
- Certificate tự ký có thời hạn 30 ngày.
- SAN cho `localhost` và `127.0.0.1`.
- PKCS12 thay vì phụ thuộc default `keytool`.

Nếu client kết nối qua `orders.example.test` thay vì `localhost`, SAN phải chứa tên đó. Việc đổi host header hoặc `curl --resolve` không thay certificate SAN.

### 7.3. Xem nội dung file vừa tạo

```bash
keytool -list -v -keystore orders-lab.p12 -storetype PKCS12

# Chỉ xuất certificate công khai (không xuất private key).
keytool -exportcert -rfc \
  -alias orders-server \
  -keystore orders-lab.p12 \
  -storetype PKCS12 \
  -file orders-lab.crt
```

Sau đó có thể xem certificate:

```bash
openssl x509 -in orders-lab.crt -noout -subject -issuer -dates
```

Không đưa `orders-lab.p12` cùng password vào tài liệu hoặc repository. Lab certificate tự ký không thay cho CA production.

### 7.4. Cấu hình Connector cho lab

Chuyển file `orders-lab.p12` vào thư mục TLS được cấp quyền, tạo file password bằng secret provisioning của lab, và cấu hình như mục 5 với `certificateKeyAlias="orders-server"`.

Kiểm tra qua:

```bash
curl --cacert orders-lab.crt \
  https://localhost:8443/
```

Lệnh này yêu cầu client tin certificate lab đã được cung cấp làm CA/trust anchor cho lần kiểm tra. Không dùng `curl -k` như cách “sửa” lỗi chain/hostname; `-k` bỏ qua kiểm tra certificate và làm mất một trong các lợi ích chính của HTTPS.

## 8. Từ CSR đến chứng chỉ CA cấp

### 8.1. Tạo cặp khóa và CSR trong keystore

Khi dùng `keytool` với server identity trong PKCS12, có thể tạo CSR bằng key tương ứng:

```bash
keytool -certreq \
  -alias orders-server \
  -keystore orders-server.p12 \
  -storetype PKCS12 \
  -file orders-server.csr \
  -ext "SAN=dns:orders.example.test"
```

Đây là bước **sau khi đã tạo PrivateKeyEntry** trong keystore bằng `-genkeypair` phù hợp; nó không tự tạo private key mới ở bước CSR.

Gửi CSR tới CA theo quy trình đã phê duyệt. CA phải xác minh quyền sử dụng hostname và cấp certificate chứa SAN/EKU cần thiết. Không giả định mọi CA chấp nhận nguyên mọi extension mà CSR yêu cầu.

### 8.2. Import CA reply vào cùng alias

Sau khi CA cấp certificate hoặc chain, import vào **alias đã giữ private key**:

```bash
keytool -importcert \
  -alias orders-server \
  -file orders-ca-reply.pem \
  -keystore orders-server.p12 \
  -storetype PKCS12
```

`orders-ca-reply.pem` phải có nội dung/format được keytool hỗ trợ và đủ chain hoặc root/intermediate đã được trust theo phương thức import. Khi alias là PrivateKeyEntry, thao tác import certificate reply phải thay certificate chain của entry đó, không tạo một trustedCertEntry đứng riêng.

Nếu nhập leaf vào một alias hoàn toàn mới (ví dụ `-alias new-leaf`) thay vì alias có private key, bạn có thể chỉ tạo entry chứng chỉ tin cậy và Tomcat vẫn không có cặp key/cert mong muốn.

### 8.3. Xác minh sau import

```bash
keytool -list -v \
  -alias orders-server \
  -keystore orders-server.p12 \
  -storetype PKCS12
```

Kiểm tra:

- `Entry type: PrivateKeyEntry`.
- Certificate chain có intermediate cần thiết.
- SAN đúng hostname.
- Issuer, validity, EKU và signature algorithm.
- Không có file cũ hoặc alias cũ đang được Tomcat dùng.

Không copy certificate mới lên production trước khi CA reply đã được kiểm thử với private key trong keystore.

## 9. Tạo PKCS12 từ PEM bằng OpenSSL

### 9.1. Bộ file CA cấp thường gặp

Một bộ certificate do CA hoặc ACME client tạo có thể gồm:

```text
server.crt              # Leaf certificate cho orders.example.test
server.key              # Private key tương ứng
intermediates.pem       # Một hoặc nhiều issuing CA intermediate
fullchain.pem           # Thường gồm leaf + intermediate(s)
```

Đây là tên minh họa; nhiều CA dùng tên khác. Cần xác minh thứ tự và nội dung, không suy luận hoàn toàn từ filename.

### 9.2. Import bằng OpenSSL

Nếu đã có `server.key`, `server.crt` và `intermediates.pem`:

```bash
openssl pkcs12 -export \
  -inkey server.key \
  -in server.crt \
  -certfile intermediates.pem \
  -name orders-server \
  -out orders-server.p12
```

OpenSSL sẽ yêu cầu passphrase của private key nếu có và password để bảo vệ PKCS12 output. Không đặt password trực tiếp trong option như `-passout pass:...` trên shell dùng chung.

Lệnh trên giữ private key và chain trong một artifact. Sau khi tạo, kiểm tra bằng `keytool -list -v -storetype PKCS12`. Nếu keystore dùng thuật toán bảo vệ không được JDK đích hỗ trợ, Tomcat có thể báo lỗi đọc store; tạo PKCS12 bằng công cụ/thuật toán tương thích với Java runtime thực tế.

### 9.3. Tránh nhập trùng leaf vào chain

Khi dùng `-in server.crt`, file `intermediates.pem` chỉ nên chứa các issuing CA intermediate. Không thêm leaf vào đầu chain một lần nữa.

Trong cấu hình **PEM trực tiếp của Tomcat**, `certificateChainFile` cũng không được có leaf làm phần tử đầu. Nếu CA đưa `fullchain.pem` có leaf + intermediate, có thể cần tách leaf và intermediate để phù hợp cách khai báo `certificateFile` / `certificateChainFile`.

### 9.4. Kiểm tra chain theo client

Sau khi Tomcat sử dụng file PKCS12 mới, kiểm thử từ một client không có intermediate cache:

```bash
openssl s_client \
  -connect orders.example.test:443 \
  -servername orders.example.test \
  -verify_hostname orders.example.test \
  -verify_return_error \
  -showcerts < /dev/null
```

Nếu TLS terminate ở proxy thì lệnh trên kiểm tra certificate của **proxy**, không nhất thiết của Tomcat backend. Với Tomcat trực tiếp, thay địa chỉ/cổng cho phù hợp hoặc dùng kết nối tới node private bằng DNS/SNI có thể kiểm soát.

## 10. Cấu hình PEM trực tiếp thay vì keystore

### 10.1. Ví dụ dùng ba file PEM

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">

    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateFile="conf/tls/server.crt"
            certificateKeyFile="conf/tls/server.key"
            certificateChainFile="conf/tls/intermediates.pem"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Ưu điểm:

- Không phải chuyển PEM sang PKCS12 nếu pipeline đã cấp đúng PEM.
- Dễ thay chain/leaf theo cơ chế cấp certificate.
- Phù hợp khi quản lý certificate qua volume/secret mount.

Yêu cầu:

- Key/cert phải khớp.
- Server process đọc được private key.
- File chain đúng định dạng/thứ tự.
- Nếu key được mã hóa, phải cấu hình passphrase bằng cơ chế được Tomcat hỗ trợ.
- Không cho runtime user hoặc web application truy cập các file TLS nếu không cần.

### 10.2. Tránh trộn PEM và keystore style

**Sai:**

```xml
<Certificate
    certificateKeystoreFile="conf/tls/orders.p12"
    certificateKeystoreType="PKCS12"
    certificateKeyFile="conf/tls/server.key"
    type="RSA" />
```

Đây là trộn thuộc tính định danh từ hai kiểu cấu hình khác nhau. Tomcat 11 yêu cầu dùng một kiểu nhất quán cho nhóm vật liệu certificate/key tương ứng.

**Đúng:** hoặc dùng `certificateKeystoreFile` + type + alias + password, **hoặc** dùng `certificateFile` + `certificateKeyFile` + `certificateChainFile`.

### 10.3. JSSE provider không đồng nghĩa “chỉ đọc JKS”

Tomcat 11 có thể dùng JSSE Java TLS implementation nhưng cấu hình certificate theo PEM style; ngược lại có thể dùng OpenSSL TLS implementation với Java keystore style. Không kết luận từ tên thư viện TLS rằng phải đổi toàn bộ artifact từ PEM sang PKCS12.

Khi TLS provider phụ thuộc private key exportability (như Windows store, PKCS11), phải xem hỗ trợ cụ thể. Chỉ dựa vào khẳng định chung về khả năng tương thích không đủ để thay đổi provider production.

## 11. SNI: nhiều certificate trên một cổng

### 11.1. Vai trò của SNI

Server Name Indication (SNI) là extension trong TLS ClientHello cho phép client thông báo hostname mong muốn trước khi hoàn tất handshake. Tomcat dùng SNI để chọn `SSLHostConfig` và certificate tương ứng.

SNI chọn **TLS certificate**; HTTP `Host` header hoặc HTTP/2 `:authority` được dùng sau đó trong cơ chế chọn virtual host HTTP. Đây là hai quyết định khác nhau, nên cần bảo đảm cấu hình hostname/certificate và Host của ứng dụng đồng bộ.

### 11.2. Ví dụ hai hostname

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true"
           defaultSSLHostConfigName="orders.example.test">

    <SSLHostConfig hostName="orders.example.test"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/orders.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePasswordFile="conf/tls/orders.pass"
            certificateKeyAlias="orders-server"
            type="RSA" />
    </SSLHostConfig>

    <SSLHostConfig hostName="admin.example.test"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/admin.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePasswordFile="conf/tls/admin.pass"
            certificateKeyAlias="admin-server"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Trong cấu hình trên:

- SNI `orders.example.test` chọn certificate của orders.
- SNI `admin.example.test` chọn certificate của admin.
- Client không gửi SNI hoặc gửi hostname không match sẽ dùng `defaultSSLHostConfigName` nếu được cấu hình phù hợp.
- Cần đảm bảo ứng dụng thực sự muốn phục vụ domain tương ứng và Host mapping không tạo nhầm quyền truy cập.

### 11.3. Kiểm thử từng hostname

```bash
openssl s_client -connect 127.0.0.1:8443 \
  -servername orders.example.test \
  -verify_hostname orders.example.test \
  -showcerts < /dev/null

openssl s_client -connect 127.0.0.1:8443 \
  -servername admin.example.test \
  -verify_hostname admin.example.test \
  -showcerts < /dev/null
```

Nếu certificate do private CA cấp, cần thêm CA trust phù hợp (ví dụ `-CAfile internal-root.pem`) để xác minh chain; nếu không, lỗi trust không tự chứng minh SNI chọn sai certificate.

Đừng chỉ chạy `openssl s_client -connect 127.0.0.1:8443` **không có `-servername`**, vì lệnh đó có thể nhận default certificate thay vì certificate của virtual host cần kiểm tra.

### 11.4. Nhiều key type cho cùng SNI hostname

Tomcat cho phép nhiều phần tử `Certificate` trong cùng `SSLHostConfig`, ví dụ một RSA và một EC certificate. Khi nhiều Certificate được khai báo, `type` là bắt buộc và không được trùng nhau:

```xml
<SSLHostConfig hostName="orders.example.test">
    <Certificate certificateKeystoreFile="conf/tls/orders-rsa.p12"
                 certificateKeystoreType="PKCS12"
                 certificateKeystorePasswordFile="conf/tls/orders-rsa.pass"
                 certificateKeyAlias="orders-rsa" type="RSA" />

    <Certificate certificateKeystoreFile="conf/tls/orders-ec.p12"
                 certificateKeystoreType="PKCS12"
                 certificateKeystorePasswordFile="conf/tls/orders-ec.pass"
                 certificateKeyAlias="orders-ec" type="EC" />
</SSLHostConfig>
```

Certificate type phải tương ứng loại public key, và các certificate cùng hostname cần cùng bảo vệ tên miền đúng SAN. Không bật đa certificate khi chưa có nhu cầu và test đủ client compatibility.

## 12. Mutual TLS: truststore để xác minh certificate của client

### 12.1. mTLS là gì?

TLS thông thường: **client xác minh server**.

mTLS: **server cũng xác minh certificate của client**. Tomcat phải có trust material cho CA cấp certificate client, và client phải có private key + certificate của chính nó.

```mermaid
sequenceDiagram
    participant C as mTLS client
    participant T as Tomcat HTTPS Connector
    participant TS as Server truststore
    C->>T: ClientHello + SNI
    T-->>C: Server certificate chain
    C->>C: Kiểm tra chain và SAN server
    T-->>C: Yêu cầu client certificate
    C->>T: Client certificate và bằng chứng sở hữu private key
    T->>TS: Kiểm tra chain client với CA tin cậy
    TS-->>T: Chấp nhận / từ chối
    T-->>C: TLS handshake hoàn tất hoặc thất bại
```

Đây là sơ đồ khái quát cho cả TLS 1.2/1.3, không mô tả từng record message.

### 12.2. Tạo truststore chỉ có CA client

Ví dụ dùng CA nội bộ đã kiểm chứng fingerprint:

```bash
keytool -importcert \
  -alias trusted-client-issuing-ca \
  -file client-ca.pem \
  -keystore client-truststore.p12 \
  -storetype PKCS12
```

`client-ca.pem` phải là CA được phép cấp client certificate cho use case này. Đừng nhập mọi public CA vào truststore chỉ để “mTLS hoạt động”; scope tin cậy quá rộng có thể cho phép client certificate không thuộc tổ chức.

Kiểm tra:

```bash
keytool -list -v \
  -keystore client-truststore.p12 \
  -storetype PKCS12
```

Entry thường là `trustedCertEntry`; đây là trạng thái đúng đối với truststore chứa CA. Ngược lại, server keystore cần `PrivateKeyEntry`.

### 12.3. Ví dụ cấu hình mTLS JSSE style

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">

    <SSLHostConfig
        protocols="TLSv1.2,TLSv1.3"
        certificateVerification="required"
        truststoreFile="conf/tls/client-truststore.p12"
        truststoreType="PKCS12"
        truststorePassword="${MTLS_TRUSTSTORE_PASSWORD}">

        <Certificate
            certificateKeystoreFile="conf/tls/orders-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePasswordFile="conf/tls/orders-server.p12.pass"
            certificateKeyAlias="orders-server"
            type="RSA" />

    </SSLHostConfig>
</Connector>
```

Đây là **template**. Tomcat cần một property source thay thế `${MTLS_TRUSTSTORE_PASSWORD}`; Tomcat không tự thay mọi environment variable mặc định. Nếu password truststore phải lưu trong cấu hình, dùng cơ chế secret injection phù hợp, file permission chặt và kiểm toán secret; không commit giá trị thật.

Các thuộc tính ở `SSLHostConfig`: `certificateVerification` và `truststoreFile`. Các thuộc tính ở `Certificate`: `certificateKeystoreFile`, `certificateKeystoreType`, `certificateKeyAlias` và password keystore.

### 12.4. `certificateVerification` có những chế độ nào?

| Chế độ | Ý nghĩa |
|---|---|
| `none` | Mặc định không yêu cầu client cert, trừ tình huống request bị bảo vệ bằng CLIENT-CERT security constraint theo container |
| `optional` | Yêu cầu gửi certificate nếu client có; không thất bại chỉ vì client không gửi |
| `required` | Phải cung cấp certificate có chain được chấp nhận |
| `optionalNoCA` | Trạng thái đặc biệt không xác minh CA như thông thường; OpenSSL hỗ trợ riêng, JSSE coi như optional |

Không dùng `optionalNoCA` cho xác thực production chỉ để bỏ qua lỗi chain. Nếu muốn mTLS thực sự xác thực client, dùng `required` và truststore xác định đúng CA.

### 12.5. mTLS không thay thế quyền nghiệp vụ

Một client có certificate hợp lệ vẫn chưa chắc được phép:

- Đọc đơn hàng của tenant khác.
- Gọi endpoint admin.
- Thực hiện giao dịch có rủi ro cao.
- Thay mặt người dùng khác.

Cần kết hợp TLS identity với ứng dụng/container Authenticator hoặc policy mapping thích hợp, rồi kiểm tra authorization ở API/service. `certificateVerification="required"` kiểm tra điều kiện kết nối, không phải một hệ thống IAM đầy đủ.

### 12.6. Không nhầm server truststore với Java HTTP client truststore

`SSLHostConfig truststoreFile` ở Connector dùng để xác minh certificate **client gửi vào Tomcat**. Nó không tự quyết định truststore của `java.net.http.HttpClient` hoặc JDBC client do ứng dụng sử dụng khi **Tomcat gọi ra ngoài**.

Outbound TLS của Java HTTP client/JDBC driver dùng trust manager và cấu hình riêng của client/JVM, thường liên quan `javax.net.ssl.trustStore`. Khi cần dùng CA riêng cho outbound, cấu hình đúng client/truststore, không giả định chỉ cấu hình Connector mTLS là đủ.

## 13. Windows Certificate Store và HSM

### 13.1. Windows-MY trên Tomcat

Tomcat 11 có thể sử dụng Windows certificate store qua SunMSCAPI provider, ví dụ:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https" secure="true"
           sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreType="Windows-MY-LOCALMACHINE"
            certificateKeystoreFile=""
            certificateKeystorePassword=""
            certificateKeyAlias="tomcat"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Chú ý:

- Không có keystore file vật lý: `certificateKeystoreFile=""`.
- Không có file password: `certificateKeystorePassword=""` nếu provider không yêu cầu.
- Phải chỉ rõ alias mà Java nhìn thấy.
- Tomcat service account phải được cấp quyền đọc **private key** tương ứng.
- Vì key của Windows store không được Java xuất ra dạng encoded, cần pin JSSE Java implementation thay vì OpenSSL.
- Khả năng đọc local machine store từ process không elevated phụ thuộc JDK patch; Tomcat 11 ghi nhận Java 17.0.17, 21.0.9, Java 24 hoặc mới hơn.

Không lấy tên friendly name trong Windows GUI làm bằng chứng alias mà Java thật sự dùng. Khi Windows tự gia hạn certificate, cần kiểm tra alias và ACL của key mới.

### 13.2. PKCS11/HSM

Với HSM có provider PKCS11, mô hình tổng quát:

```text
Tomcat JSSE
  └── Java KeyStore provider (PKCS11)
       └── HSM/token
            ├── Private key không xuất ra file
            └── Certificate identity
```

Cấu hình có thể cần `certificateKeystoreType="PKCS11"`, `certificateKeystoreFile=""` hoặc `NONE`, provider name, PIN và thiết lập provider ngoài Tomcat. Không nên sao chép một template chung rồi triển khai trực tiếp vì cách khởi tạo PKCS11 phụ thuộc token/driver/JDK.

Nếu private key không exportable, dùng implementation hỗ trợ provider đó thay vì chuyển key sang PEM/PKCS12 bằng cách phá chính sách HSM.

### 13.3. Những giới hạn nên kiểm thử

- Provider có trả certificate chain và alias đúng không?
- Có dùng được thuật toán ký trong TLS 1.2/1.3 không?
- PIN/secret được cấp theo cách nào, có prompt treo service khi startup không?
- Có hỗ trợ certificate reload khi provider đổi key không?
- Tomcat có cần cấu hình explicit `sslImplementationName` không?
- Mỗi Tomcat node có quyền truy cập token hoặc Windows store tương đương không?

## 14. Bảo vệ private key, password và filesystem

### 14.1. Certificate public nhưng private key là secret

Không đưa những dữ liệu sau vào:

- Git repository, issue tracker hoặc bài học công khai.
- WAR, container image layer có thể đọc rộng hoặc thư mục `webapps`.
- Access log, catalina log hoặc CI stdout.
- Directory public của Nginx/CDN.
- Artifact backup không mã hóa và không có ACL.

Vật liệu có thể bị lộ ngay cả khi keystore được bảo vệ bằng password nếu kẻ tấn công lấy được cả file store và file password ở cùng một nơi với quyền truy cập rộng. Password file giảm việc nhúng secret trong `server.xml`, nhưng **không thay thế** bảo vệ file/hệ thống cấp secret.

### 14.2. Phân quyền ví dụ trên Linux

```bash
# Ví dụ: thư mục TLS chỉ service group phù hợp được đi qua.
sudo install -d -o root -g tomcat -m 0750 \
  /srv/tomcat-orders/conf/tls

# Key material: chỉ root và group tomcat đọc, nếu cần.
sudo chown root:tomcat \
  /srv/tomcat-orders/conf/tls/orders-server.p12
sudo chmod 0640 \
  /srv/tomcat-orders/conf/tls/orders-server.p12
```

Lệnh chỉ là ví dụ cho một service user/group `tomcat` đã tồn tại. Password file cần mức quyền **tương đương hoặc chặt hơn**. Không dùng `chmod 777`, không chạy Tomcat bằng root chỉ để đọc private key.

Trong môi trường container, secret volume có thể được mount read-only và chỉ gắn vào container runtime, không copy trực tiếp trong Dockerfile bằng `COPY`.

### 14.3. Không để passphrase xuất hiện trong command history

Không làm:

```bash
# KHÔNG dùng mật khẩu thật dưới dạng tham số literal.
keytool -list -keystore server.p12 -storepass super-secret
```

Dùng prompt tương tác hoặc secret source do hệ thống quản lý. Nếu automation cần mật khẩu, đọc secret từ file/FD/provider hoặc integration được bảo vệ; không echo password vào log.

### 14.4. Tách lifecycle cert khỏi WAR

TLS certificate của Connector thường dùng chung cho nhiều Context trên cùng Host/Connector. Không đóng nó vào một WAR rồi bắt ứng dụng tự thay certificate khi deploy.

Nên quản lý certificate ở tầng hạ tầng Tomcat, reverse proxy hoặc secret manager tương ứng. WAR được triển khai bất biến; TLS material được gia hạn theo một quy trình riêng và phải có cơ chế reload/restart kiểm soát.

## 15. Gia hạn và thay certificate an toàn

### 15.1. Gia hạn gồm những bước nào?

Một quy trình production:

1. Theo dõi hạn `Not After` và cảnh báo trước các mốc theo chính sách.
2. Cấp mới certificate/chain, có thể xoay private key theo chính sách.
3. Kiểm tra SAN, EKU, issuer, keypair và trust chain.
4. Tạo PKCS12/JKS hoặc bộ PEM mới ở thư mục staging.
5. Kiểm tra alias/password, đọc bằng Java runtime target và quyền file.
6. Đưa artifact hoàn chỉnh vào vị trí sử dụng theo quy trình atomic/controlled.
7. Reload TLS config hoặc rolling restart nếu phù hợp.
8. Kiểm tra certificate **được phục vụ thực tế** qua SNI trên từng node.
9. Theo dõi handshake failures, latency và business endpoint.
10. Lưu metadata release/certificate, xóa key cũ theo retention và incident policy.

Không thay private key/key store trong khi đang ghi dở vào file mà Tomcat có thể đọc. Có thể dùng tên file versioned và cập nhật pointer/đường dẫn theo một thao tác quản lý rõ ràng.

### 15.2. `TLSCertificateReloadListener` của Tomcat 11

Tomcat 11 có Listener:

```xml
<Server port="-1">
    <Listener
        className="org.apache.catalina.security.TLSCertificateReloadListener"
        checkPeriod="86400"
        daysBefore="14" />
    <!-- Service/Engine/Connector được cấu hình bên dưới -->
</Server>
```

Đây là đoạn XML minh họa vị trí Listener; bản `server.xml` đầy đủ còn cần các phần tử bắt buộc khác.

Cơ chế:

- Listener định kỳ kiểm tra thời hạn certificate đang được Tomcat kỳ vọng sử dụng.
- Khi certificate ở trong khoảng thời gian `daysBefore`, Listener có thể reload SSLHostConfig để nhận certificate **đã được tiến trình khác gia hạn và thay file**.
- Mặc định `checkPeriod=86400` giây (24 giờ), `daysBefore=14` ngày.
- Listener **không tự gọi ACME/CA để gia hạn**, **không tự đọc lại server.xml**.
- Nếu chỉ đổi XML thuộc tính, cần restart Tomcat để nạp thay đổi cấu hình theo tài liệu.
- Nếu provider/alias thay đổi, kiểm tra Listener có chọn đúng certificate đang được phục vụ hay không.

Đây không phải cơ chế “auto-renew mọi certificate mọi lúc”. Phải có hệ thống gia hạn riêng và theo dõi reload kết quả.

### 15.3. Rolling restart và TLS termination ở load balancer

Trong cluster nhiều Tomcat node, có thể gia hạn từng node:

1. Drain node khỏi load balancer.
2. Cài certificate/keystore mới và quyền file.
3. Restart/reload TLS theo kế hoạch.
4. Verify handshake và readiness.
5. Đưa node trở lại traffic.
6. Lặp lại cho node kế tiếp.

Nếu browser chỉ thấy certificate của reverse proxy, đừng kiểm tra hostname public rồi kết luận cert trong Tomcat backend đã thay. Hãy kiểm tra **từng TLS hop** riêng.

### 15.4. Rollback certificate

Trước khi đổi certificate, lưu artifact trước và metadata alias/chain/password reference. Khi rollback, kiểm tra:

- Certificate cũ còn hợp lệ và chưa bị thu hồi.
- Private key cũ được quản lý an toàn.
- Client vẫn tin issuer/chain đó.
- Đường dẫn và alias của release cũ được khôi phục đúng.
- Không vô tình trả lại certificate đã bị revoke trong một incident.

Không giữ private key cũ vô thời hạn trong thư mục dễ đọc chỉ vì muốn rollback nhanh.

## 16. Kiểm chứng HTTPS từ góc nhìn client

### 16.1. Kiểm tra đúng endpoint và SNI

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername orders.example.test \
  -verify_hostname orders.example.test \
  -verify_return_error \
  -showcerts < /dev/null
```

Ở môi trường dùng CA riêng, thêm `-CAfile internal-root-ca.pem` với CA đã được xác minh.

Lệnh này cho biết certificate server đã gửi và kết quả xác minh khi client có trust phù hợp. Chú ý giá trị `-servername` không nhất thiết trùng IP trong `-connect`: nó mô phỏng client kết nối tới domain qua backend cụ thể.

### 16.2. Kiểm tra bằng curl

```bash
# DNS và SNI/hostname như người dùng thực.
curl -v https://orders.example.test/

# Nhắm một node cụ thể nhưng vẫn kiểm tra hostname/SNI.
curl --resolve orders.example.test:8443:127.0.0.1 \
  -v https://orders.example.test:8443/
```

`--resolve` hữu ích khi muốn kiểm tra node trước khi đưa vào load balancer. Với CA riêng, thêm `--cacert` và file CA phù hợp. Không dùng `--insecure`/`-k` để đánh giá một cấu hình đã “thành công” trên production.

### 16.3. Kiểm thử TLS protocol versions

```bash
openssl s_client -tls1_2 \
  -connect 127.0.0.1:8443 \
  -servername orders.example.test < /dev/null

openssl s_client -tls1_3 \
  -connect 127.0.0.1:8443 \
  -servername orders.example.test < /dev/null
```

Nếu một protocol không được hỗ trợ, handshake sẽ thất bại. Kiểm tra policy tương thích thực tế thay vì bật lại TLS 1.0/1.1 chỉ để phục vụ một client legacy.

### 16.4. Kiểm tra certificate được trả ra thay vì chỉ file trên disk

Có thể keystore trên disk đúng nhưng TLS Connector vẫn phục vụ certificate cũ vì chưa reload/restart, hoặc SNI chọn SSLHostConfig khác. Hãy luôn so sánh:

- Fingerprint của certificate trong keystore/file mới.
- Fingerprint của leaf certificate được trình bày trên kết nối TLS thật.
- SAN/issuer/expiry và hostname.
- Phiên bản cấu hình/node thực sự tiếp nhận request.

Chỉ kiểm tra `keytool -list` không chứng minh certificate đang được serve.

## 17. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Tomcat startup báo không tìm thấy keystore | `certificateKeystoreFile` sai, CATALINA_BASE khác, ACL không đủ | Kiểm tra path tuyệt đối/thư mục, service account |
| `Keystore was tampered with, or password incorrect` | Store password sai, type/provider không tương thích | Kiểm tra keystore type, mật khẩu qua secret source |
| `UnrecoverableKeyException` | Key password sai hoặc provider không truy cập key | Kiểm tra private key password/alias |
| Connector không có certificate phù hợp | Keystore chỉ có trustedCertEntry hoặc thiếu key | Xác minh `PrivateKeyEntry` và certificate chain |
| Server gửi certificate sai | Alias không đặt, keystore có nhiều key, SNI default | Đặt `certificateKeyAlias`, kiểm tra SNI |
| Browser báo hostname mismatch | SAN thiếu/sai, client dùng IP khác DNS | Cấp lại cert có SAN đúng, verify hostname |
| Client báo chain không đáng tin | Thiếu intermediate hoặc CA không được tin | Kiểm tra chain, truststore phía client |
| Cert đã thay trên disk nhưng client thấy cert cũ | Chưa reload/restart hoặc node khác đang serve | Kiểm tra effective TLS config từng node |
| mTLS handshake fail khi client không có cert | `certificateVerification=required` | Cấp client cert hợp lệ hoặc điều chỉnh policy đúng yêu cầu |
| mTLS client có cert nhưng vẫn fail | CA truststore sai, client cert expired, EKU/policy lỗi | Kiểm tra chain client và truststore server |
| Windows store không khởi tạo OpenSSL | Private key không exportable | Pin JSSE Java implementation |
| Startup block ở password prompt | Encrypted PEM/HSM cần PIN không được cấp tự động | Cấu hình secret/provider đúng, không nhập tay trên service |
| `Cannot find valid certification path` khi Tomcat gọi API | **Outbound** Java client truststore thiếu CA | Cấu hình truststore của HTTP/JDBC client, không chỉ Connector |
| TLS 1.3 không hoạt động | JDK/provider không hỗ trợ hoặc protocol disabled | Kiểm tra Java version/TLS implementation/cipher policy |
| Client cert hợp lệ nhưng Servlet 403 | TLS xác minh thành công, role/user authorization thất bại | Kiểm tra Realm/Authenticator và business permission |
| Cert của backend khác cert public | TLS terminate ở proxy hoặc LB | Kiểm tra đúng TLS hop |

### 17.1. Bật log handshake khi cần

Tomcat 11 có logger cho handshake tại NIO endpoint. Trong môi trường chẩn đoán có thể đặt mức FINE trong cấu hình logging tương ứng:

```properties
org.apache.tomcat.util.net.NioEndpoint.handshake.level=FINE
```

Với NIO2 dùng logger tương ứng `Nio2Endpoint.handshake`. Chỉ bật trong khoảng thời gian cần thiết, theo chính sách logging, tránh ghi thông tin nhạy cảm vào log lâu dài.

### 17.2. JVM TLS debugging

JSSE Java hỗ trợ system property để debug handshake/certificate path, ví dụ `javax.net.debug=ssl,handshake`. Không bật bừa trong production vì log có thể rất lớn và tiết lộ thông tin cấu hình hoặc metadata nhạy cảm.

Khi dùng OpenSSL implementation, cách debug có thể khác JSSE; kiểm tra TLS implementation thực tế trước khi áp dụng hướng dẫn debug của JVM.

### 17.3. Cách phân biệt lỗi ở bước nào

1. **Không mở TCP port:** kiểm tra Connector start, binding và firewall.
2. **Port mở nhưng TLS fail:** kiểm tra cert/key, protocol/cipher, mTLS và SNI.
3. **TLS thành công nhưng HTTP lỗi:** kiểm tra Host/Context, Servlet mapping, authentication/authorization.
4. **Public TLS thành công, backend TLS fail:** kiểm tra kết nối proxy → Tomcat và truststore của proxy.
5. **Một node fail, các node khác OK:** kiểm tra file/alias/password/provider và rollout không đồng nhất.

Không vội hạ security setting hoặc bỏ certificate verification chỉ để cho một test pass.

## 18. Thực hành end-to-end: PKCS12 cho Tomcat staging

### Bước 1 — Kiểm kê runtime

Xác định:

- Tomcat version/Java vendor/JDK patch.
- `CATALINA_HOME` và `CATALINA_BASE` thực tế.
- NIO/NIO2 Connector và `sslImplementationName` nếu có.
- TLS termination tại Tomcat hay proxy.
- Hostname/SNI cần phục vụ và CA được client tin.
- User/group của service, secret store và quyền file.

### Bước 2 — Chuẩn bị key/cert

Dùng CA staging, hoặc self-signed chỉ cho lab. Khi có PEM key, leaf và intermediate, tạo PKCS12:

```bash
openssl pkcs12 -export \
  -inkey server.key \
  -in server.crt \
  -certfile intermediates.pem \
  -name orders-server \
  -out orders-server.p12
```

Không đưa private key vào repo. Khi cần phát file cho nhiều node, dùng secret distribution có ACL và audit phù hợp.

### Bước 3 — Kiểm tra artifact

```bash
keytool -list -v \
  -keystore orders-server.p12 \
  -storetype PKCS12
```

Xác nhận PrivateKeyEntry, alias, SAN, EKU, chain và expiry. Lưu SHA-256/fingerprint public certificate trong release metadata; không công bố private key.

### Bước 4 — Cấp file cho Tomcat

Đặt `orders-server.p12` và file password tại `$CATALINA_BASE/conf/tls/` (hoặc secret mount) với quyền đọc tối thiểu. Không chép chúng vào WAR, thư mục `webapps` hay static asset path.

### Bước 5 — Cấu hình Connector

Dùng ví dụ ở mục 5, khai rõ:

```text
SSLEnabled=true
scheme=https, secure=true
certificateKeystoreFile=conf/tls/orders-server.p12
certificateKeystoreType=PKCS12
certificateKeystorePasswordFile=conf/tls/orders-server.p12.pass
certificateKeyAlias=orders-server
protocols=TLSv1.2,TLSv1.3
```

Đảm bảo chỉ một TLS server identity được chọn phù hợp với SNI/hostname của bài lab.

### Bước 6 — Khởi động và quan sát

Restart Tomcat qua service manager. Kiểm tra startup log để đảm bảo Connector khởi tạo thành công và không có lỗi đọc store, key hoặc certificate chain.

Không chỉ dựa vào log “Server startup complete”; kiểm tra chính TLS port đang dùng và response của ứng dụng.

### Bước 7 — Kiểm thử từ client

```bash
openssl s_client -connect 127.0.0.1:8443 \
  -servername orders.example.test \
  -verify_hostname orders.example.test \
  -showcerts < /dev/null

curl --resolve orders.example.test:8443:127.0.0.1 \
  --cacert staging-ca.pem \
  -v https://orders.example.test:8443/
```

Nếu dùng CA nội bộ, file `staging-ca.pem` phải đến từ nguồn tin cậy. Ghi nhận fingerprint certificate được serve, phiên bản TLS và lỗi nếu có.

### Bước 8 — Thử lỗi có kiểm soát

Trong staging:

- Cấu hình alias không tồn tại: Connector cần báo lỗi hoặc không serve cert mong muốn.
- Đổi sang sai password: startup/reload phải thất bại có thể quan sát.
- Dùng hostname không có SAN: client phải báo lỗi hostname verification.
- Bỏ intermediate: client sạch cache có thể báo chain failure.
- Bật mTLS với truststore không tin CA client: handshake phải bị từ chối.
- Gia hạn certificate và reload: client phải thấy fingerprint mới sau khi reload đúng.

Không thực hiện những test phá cấu hình này trực tiếp trên production.

### Bước 9 — Chuẩn bị vận hành

Thiết lập cảnh báo hạn certificate, lịch rotate, rollback và runbook. Test lại với browser, Java HttpClient và reverse proxy thực tế, không chỉ một bản OpenSSL trên máy quản trị.

## 19. Những lỗi thiết kế cần tránh

| Sai lầm | Vì sao nguy hiểm? | Thiết kế đúng |
|---|---|---|
| Chỉ cấp file `.crt` cho server keystore | Không có private key để handshake | Tạo PrivateKeyEntry hoặc dùng PEM key + cert |
| Tin `.jks`/`.p12` extension phản ánh format thật | Dễ sai type hoặc format | Kiểm tra bằng tool và khai type tường minh |
| Dùng `keytool` default rồi không khai type trong Tomcat | JDK default PKCS12, Tomcat default JKS có thể khác | Luôn khai `certificateKeystoreType` |
| Không cấu hình key alias khi có nhiều key | Serve certificate ngoài ý muốn | Đặt `certificateKeyAlias` và kiểm thử |
| Để private key dưới webroot hoặc trong WAR | Lộ key qua backup, deploy hoặc misconfiguration | Secret/volume ngoài WAR, ACL |
| Nhúng password store trong `server.xml`/Git | Secret bị chia sẻ rộng | Password file được bảo vệ hoặc secret injection |
| Dùng root CA thay leaf server cert | Không khớp SAN/role của server identity | Dùng leaf có serverAuth và private key |
| Gửi thiếu intermediate | Client sạch trust cache có thể fail | Build/serve chain đầy đủ |
| Đưa leaf vào `certificateChainFile` đầu tiên | Sai định dạng chain theo yêu cầu Tomcat | Chain file chỉ chứa issuer intermediate phù hợp |
| Trộn PEM key với Java keystore settings | Không nhất quán configuration style | Chọn đúng một style |
| Dùng `curl -k` để kết luận TLS đúng | Bỏ qua hostname/trust verification | Dùng CA trust hợp lệ, `--resolve` và SNI |
| Dùng truststore Connector để sửa outbound TLS | Sai hướng chứng chỉ | Cấu hình outbound Java HTTP/JDBC client |
| Bật `optionalNoCA` để chữa lỗi mTLS | Có thể chấp nhận client cert không được xác minh CA | Trust đúng CA và `required` |
| Gia hạn file nhưng không reload | Tomcat có thể còn phục vụ certificate cũ | Reload/rolling restart và verify fingerprint |
| Kiểm tra domain public cho cert backend | Proxy đang terminate TLS | Kiểm tra mỗi hop riêng |
| Bật TLS legacy vì client cũ | Giảm mức bảo vệ | Nâng client, duy trì TLS 1.2/1.3 theo chính sách |
| Tưởng mTLS tự cấp quyền ứng dụng | Có cert không đồng nghĩa có role/tenant permission | Kiểm tra authz ở container/service |

## 20. Checklist production

### Vật liệu chứng chỉ

- [ ] Leaf certificate đúng DNS/IP SAN.
- [ ] Certificate còn hạn; có cảnh báo trước khi hết hạn.
- [ ] EKU cho phép serverAuth và Key Usage phù hợp.
- [ ] Private key khớp public key của certificate.
- [ ] Chain có đủ intermediate; client tin CA.
- [ ] Không chứa root/leaf trùng gây lỗi chain.
- [ ] File keystore có đúng `PrivateKeyEntry`.
- [ ] Alias tường minh khi có nhiều key/certificate.
- [ ] PKCS12/JKS/PEM được kiểm tra bằng JDK/provider thực tế.

### Cấu hình Tomcat

- [ ] `SSLEnabled=true`, `scheme=https` và `secure=true` khi Tomcat terminate TLS.
- [ ] `SSLHostConfig` và `Certificate` đặt đúng cấp Connector.
- [ ] `certificateKeystoreType` được khai rõ là JKS hoặc PKCS12.
- [ ] Không trộn PEM style và keystore style cho cùng identity.
- [ ] `certificateKeyAlias` chọn đúng key.
- [ ] `certificateKeystorePasswordFile`/secret được bảo vệ.
- [ ] SNI `hostName` và `defaultSSLHostConfigName` đúng hostname.
- [ ] TLS 1.2/1.3 và cipher policy được kiểm tra.
- [ ] Với mTLS, `certificateVerification` và truststore được cấu hình đúng.
- [ ] Với Windows/HSM, provider và JSSE implementation được kiểm chứng.

### Vận hành và kiểm chứng

- [ ] Key/store/secret không nằm trong WAR, Git, CI log hoặc webroot.
- [ ] Service account có quyền tối thiểu để đọc private key.
- [ ] Có quy trình gia hạn tự động hoặc có kiểm soát.
- [ ] Nếu dùng ReloadListener, có cơ chế CA renew **riêng**.
- [ ] Không nhầm thay file certificate với áp dụng thay đổi `server.xml`.
- [ ] Có kiểm tra handshake và certificate thật sau reload.
- [ ] Kiểm tra SNI trên mỗi hostname và từng backend node.
- [ ] Kiểm tra cả proxy public và TLS hop backend.
- [ ] Không dùng `curl -k`/bỏ verify trong production test.
- [ ] Có rollback plan và bản ghi fingerprint/cert metadata.
- [ ] Có cảnh báo handshake failures, expiry, mismatch và client auth errors.

## 21. Những điểm cần nhớ

- JKS và PKCS12 là **keystore formats**, còn PEM là cách mã hóa certificate/key; tất cả đều có đường cấu hình TLS hợp lệ trong Tomcat khi dùng đúng thuộc tính.
- Keystore cho **server identity** phải có private key và leaf/chain; truststore cho **mTLS** chứa CA tin cậy để xác minh client.
- JDK hiện đại thường mặc định PKCS12, nhưng Tomcat 11 default `certificateKeystoreType` vẫn là JKS nếu không cấu hình hay override; khai rõ type.
- `certificateKeystoreFile`, `certificateKeystoreType`, `certificateKeystorePasswordFile` và `certificateKeyAlias` là các thuộc tính cốt lõi khi dùng Java keystore style.
- `certificateFile` + `certificateKeyFile` + `certificateChainFile` là cấu hình PEM style; không trộn với keystore style cho một identity.
- JSSE Java, OpenSSL và configuration style là những khái niệm khác nhau; Tomcat 11 hỗ trợ cả hai style trên các TLS Connector theo ràng buộc tương ứng.
- Private key là **secret**; certificate chain công khai không thay thế private key.
- Certificate hợp lệ phải đúng SAN/EKU/validity và được client tin qua chain, không chỉ có file đúng đuôi.
- Nếu nhiều certificate, chỉ định đúng alias, SNI hostname và kiểm thử certificate thực tế được phục vụ.
- mTLS cần truststore cho client CA và authorization riêng; không dùng `optionalNoCA` để bypass xác minh.
- Windows Certificate Store/PKCS11/HSM cần xem provider, quyền đọc key và TLS implementation.
- Certificate renewal không tự động nạp `server.xml`: cần reload/rolling restart phù hợp và kiểm chứng fingerprint qua TLS.
- Luôn kiểm tra đúng điểm terminate TLS, đúng hostname, đúng node và đúng JDK/provider.

## Tài liệu tham chiếu chính thức

Đối chiếu Apache Tomcat **11.0.29 (09/11/2026)** và Oracle JDK documentation tại ngày **28/11/2026**. Khi vận hành Tomcat 9/10, nhánh JDK khác hoặc Tomcat patch mới hơn, kiểm tra lại Reference đúng phiên bản.

- [Apache Tomcat 11 — SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html)
- [Apache Tomcat 11 — HTTP Connector: SSLHostConfig và Certificate](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Lifecycle Listener: TLSCertificateReloadListener](https://tomcat.apache.org/tomcat-11.0-doc/config/listeners.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Proxy Support How-To](https://tomcat.apache.org/tomcat-11.0-doc/proxy-howto.html)
- [Oracle JDK 21 — keytool Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html)
- [Oracle JDK 21 — KeyStore API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/KeyStore.html)
- [OpenSSL — pkcs12](https://docs.openssl.org/3.0/man1/openssl-pkcs12/)
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/)
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html)
