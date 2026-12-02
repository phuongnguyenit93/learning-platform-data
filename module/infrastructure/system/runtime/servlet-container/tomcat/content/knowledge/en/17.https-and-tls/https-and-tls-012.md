# Chẩn đoán lỗi handshake, trust và tên miền

## 1. Mục tiêu bài học

Một yêu cầu HTTPS tới Apache Tomcat có thể thất bại ngay cả khi WAR, Servlet và ứng dụng đều chạy bình thường. Lỗi có thể xảy ra trước khi một HTTP request được tạo: DNS trỏ sai máy, TCP bị chặn, TLS handshake không thương lượng được, client không tin certificate chain, tên miền không nằm trong SAN hoặc một proxy trình bày nhầm certificate.

Bài học đưa ra cách chẩn đoán theo từng tầng, từ kết nối mạng, giao thức TLS và chứng chỉ X.509 đến cấu hình Connector, SSLHostConfig, SNI và các kết nối phía reverse proxy. Các ví dụ sử dụng Apache Tomcat 10.1 trên Java 17/21, tên miền giả định app.example.internal, và những lệnh chỉ dùng để kiểm tra trên hệ thống được phép.

Sau bài này, người học có thể:

- Phân biệt lỗi DNS/TCP, handshake, certificate trust, hostname verification và HTTP 4xx/5xx.
- Hiểu các bên tham gia trong TLS handshake và những lỗi xuất hiện trước Servlet.
- Phân biệt keystore chứa server identity với truststore của bên xác minh.
- Kiểm tra certificate leaf, intermediate, root CA, SAN, EKU, thời hạn và private key.
- Hiểu quan hệ giữa SNI, SSLHostConfig và HTTP Host/virtual Host.
- Dùng curl, OpenSSL s_client, OpenSSL x509, keytool và JSSE debug để tìm nguyên nhân.
- Xử lý lỗi protocol/cipher, certificate alias, TLS termination và mutual TLS.
- Thực hiện kiểm tra chứng chỉ sau gia hạn, triển khai và rollback theo quy trình an toàn.

## 2. Phân chia đường đi của một request HTTPS

~~~mermaid
flowchart TD
    A[DNS giải hostname] --> B[TCP đến IP và port]
    B --> C[ClientHello: SNI, TLS versions, ciphers, ALPN]
    C --> D[ServerHello + certificate + key exchange]
    D --> E[Client xác minh chain, trust, hostname, validity]
    E --> F[Hoàn tất TLS handshake]
    F --> G[HTTP request với Host, path, method]
    G --> H[Tomcat Host / Context / Servlet]
    H --> I[HTTP response]
~~~

| Dấu hiệu | Lớp cần xem trước | Khả năng thường gặp |
|---|---|---|
| DNS lookup failed | DNS | Bản ghi sai, DNS nội bộ không đến được |
| Connection refused | TCP | Cổng chưa listen, bind sai, service dừng |
| Connection timeout | Network | Firewall, load balancer, routing |
| Wrong version number hoặc plaintext HTTP | Protocol | Gửi HTTPS tới HTTP listener, upstream scheme sai |
| TLS alert handshake_failure | TLS negotiation hoặc certificate | Không chung thuật toán, mTLS/certificate, thiếu key |
| PKIX path building failed | Trust chain | CA chưa được tin, thiếu intermediate, sai truststore |
| No subject alternative DNS name matching | Hostname validation | Certificate không có DNS SAN cho URL |
| TLS thành công nhưng HTTP 404/403 | HTTP/Servlet | Context path, routing hoặc authorization |
| HTTP 502 từ proxy | Reverse proxy/upstream | Proxy không kết nối được backend hoặc upstream TLS thất bại |

Thông báo SSLHandshakeException trong log của một ứng dụng Tomcat cũng có thể xuất phát từ **Tomcat đóng vai client** để gọi một API HTTPS hoặc LDAPS bên ngoài, không nhất thiết từ inbound HTTPS Connector. Xác định bên nào báo lỗi trước khi chỉnh server.xml.

### 2.1. Vì sao có thể không thấy request trong access log?

Với lỗi DNS, TCP hoặc TLS handshake trước khi hoàn tất mã hóa, không có HTTP request hợp lệ để Catalina đưa vào Context. Access log của ứng dụng vì thế có thể không ghi nhận request. Khi điều tra, hãy xem thêm Connector log, proxy log và lỗi ở client.

### 2.2. TLS handshake không đồng nghĩa với HTTP

Handshake thương lượng TLS version, cipher suite, khóa phiên và danh tính. Client có thể dừng kết nối khi certificate không được chấp nhận. Chỉ sau khi handshake đủ điều kiện mới có HTTP request để Servlet xử lý.

~~~mermaid
sequenceDiagram
    participant C as TLS client
    participant S as Tomcat / TLS terminator
    C->>S: ClientHello (SNI, versions, ciphers, ALPN)
    S-->>C: ServerHello + certificate/handshake messages
    C->>C: Kiểm tra CA chain, thời gian, SAN và EKU
    alt Certificate hợp lệ
        C->>S: Key exchange / Finished
        S-->>C: Finished
        C->>S: HTTPS request
    else Bị từ chối
        C-->>S: TLS alert hoặc đóng kết nối
    end
~~~

Sơ đồ khái quát TLS 1.2/1.3; vị trí và trạng thái mã hóa của handshake message thay đổi theo giao thức. Không dùng sơ đồ này làm mô tả packet-by-packet cho TLS 1.3.

## 3. Keystore và truststore: phân biệt đúng chiều

Keystore thường giữ **danh tính của một bên** (certificate kèm private key). Truststore giữ **các CA hoặc certificate đáng tin để xác minh bên kia**. Cả hai có thể được biểu diễn bằng file PKCS12/JKS, nhưng chức năng không giống nhau.

| Thành phần | Nội dung thông thường | Bên dùng |
|---|---|---|
| Server keystore | Server private key, leaf certificate, intermediate chain | Tomcat khi chấp nhận HTTPS |
| Client truststore | Root/trust anchor mà client chấp nhận | Java client, browser, proxy, curl |
| Server truststore khi mTLS | CA được Tomcat tin để xác minh client | Tomcat TLS Connector |
| Client keystore khi mTLS | Certificate và private key của client | Java/curl client |
| JVM outbound truststore | CA của dịch vụ mà app Java gọi | Ứng dụng Tomcat khi làm TLS client |

Nếu Java client báo PKIX path building failed thì bên cần xem đầu tiên thường là **truststore của Java client** và chain server trình bày. Không thêm bừa public certificate vào server keystore Tomcat với hy vọng sửa trust của client.

### 3.1. Certificate chain

~~~text
Leaf: app.example.internal
  <- ký bởi Intermediate CA
       <- ký bởi Enterprise Root CA
            <- được client tin trong truststore
~~~

Server thường cần gửi leaf và các intermediate. Root CA được tin cậy thường đã nằm phía client. Nếu server gửi thiếu intermediate, một số browser vẫn chạy do cache/AIA fetching nhưng Java client khác có thể báo unable to find valid certification path.

### 3.2. Các thuộc tính X.509 quan trọng

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Subject và Issuer | Chứng chỉ cấp cho ai, do CA nào ký? |
| Subject Alternative Name (SAN) | DNS/IP của URL có xuất hiện đúng loại SAN không? |
| Not Before / Not After | Chứng chỉ đã có hiệu lực và chưa hết hạn? Clock hai bên đúng? |
| Key Usage / Extended Key Usage | Có được dùng cho TLS serverAuth/clientAuth theo vai trò không? |
| Basic Constraints | CA certificate có được quyền ký certificate khác? |
| Signature algorithm / key strength | Có bị JDK, OpenSSL hoặc chính sách security cấm không? |
| SHA-256 fingerprint | Chứng chỉ được phục vụ có đúng bản dự định phát hành? |

Public certificate không chứa private key. Máy chủ cần sử dụng private key khớp với public key trên certificate; không thể tạo kết nối TLS server chỉ bằng một trustedCertEntry trong truststore.

### 3.3. Chuỗi được tin chưa chắc hostname đúng

Đây là hai kiểm tra độc lập:

1. Path validation: chain dẫn về trust anchor hợp lệ, chữ ký, thời hạn và policy được chấp nhận.
2. Endpoint identity: SAN của leaf phải phù hợp hostname hoặc IP đang được client yêu cầu.

Một server có chứng chỉ do CA công khai ký vẫn có thể bị từ chối vì SAN không chứa tên host. Ngược lại, certificate có SAN chính xác vẫn thất bại nếu root CA chưa được client tin cậy.

## 4. Chẩn đoán lỗi trust: PKIX path building failed

Ví dụ từ Java client:

~~~text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed:
  sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
~~~

Các nguyên nhân thường gặp:

- Certificate do CA nội bộ ký nhưng truststore của JVM chưa chứa CA đó.
- TLS endpoint không cung cấp intermediate chain đầy đủ.
- Reverse proxy TLS inspection thay certificate bằng certificate do CA khác ký.
- JVM đang dùng custom truststore khác với JDK mà người vận hành vừa sửa.
- System property javax.net.ssl.trustStore trỏ tới file không tồn tại hoặc không có quyền đọc.
- Certificate chain bị từ chối do thời hạn, thuật toán, key usage hoặc chính sách PKIX.

### 4.1. Java chọn truststore nào?

Với SunJSSE mặc định, nếu hệ thống khai báo javax.net.ssl.trustStore, đó thường là đường dẫn trust material được sử dụng. Nếu không, JSSE có thể tìm jssecacerts rồi cacerts trong java.home/lib/security. Ứng dụng có thể tự tạo SSLContext/TrustManager, trong trường hợp đó các mặc định này không còn là câu trả lời đầy đủ.

Đáng chú ý: chỉ định javax.net.ssl.trustStore tới file không tồn tại có thể dẫn đến trust manager với tập trust rỗng thay vì tự fallback về cacerts. Vì vậy cần kiểm tra system properties trong **JVM đang chạy**, không chỉ môi trường dòng lệnh của người vận hành.

~~~text
-Djavax.net.ssl.trustStore=/opt/app/security/outbound-trust.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

Nếu truststore yêu cầu mật khẩu, dùng cơ chế cấp secret được quản lý. Không đưa mật khẩu thật vào Git, history shell hoặc ticket hỗ trợ.

### 4.2. Cách xử lý mà không hạ bảo mật

1. Thu thập chain thật từ hostname/SNI đang lỗi.
2. Xác định CA gốc và intermediate đã ký leaf certificate.
3. Bổ sung intermediate chain ở phía server nếu đang thiếu.
4. Nếu dùng CA nội bộ, phân phối CA certificate đã được xác minh vào truststore của đúng client/JVM.
5. Kiểm chứng lại với việc xác minh chain **và hostname được bật**.

Không tạo TrustManager luôn trả true, không đặt verifier chấp nhận mọi hostname và không coi curl --insecure là bản sửa production. Những cách đó loại bỏ xác thực danh tính máy chủ, tạo nguy cơ man-in-the-middle.

## 5. Chẩn đoán hostname mismatch và SNI

Giả sử người dùng gọi:

~~~text
https://portal.example.internal/
~~~

Nhưng server trả certificate chỉ có:

~~~text
DNS:api.example.internal
DNS:admin.example.internal
~~~

Client phải từ chối certificate nếu URL yêu cầu portal.example.internal mà tên đó không được bao phủ.

### 5.1. SAN, CN, wildcard và IP

- Với HTTPS hiện đại, tên DNS cần xuất hiện trong SAN thuộc loại DNSName; không dựa vào Common Name để bù SAN bị thiếu.
- DNS:*.example.internal thường khớp một nhãn con như api.example.internal; không khớp example.internal hoặc a.b.example.internal.
- Kết nối bằng địa chỉ IP cần SAN thuộc loại iPAddress cho IP đó; không mặc định dùng một DNS SAN nhìn giống IP.
- Tên miền quốc tế hóa (IDN) cần xử lý theo các quy tắc IDNA tương ứng.

Không khắc phục mismatch bằng cách bắt người dùng bỏ qua cảnh báo chứng chỉ. Cần cấp certificate có SAN đúng, dùng URL đúng hoặc thay đổi cấu hình chọn certificate cho SNI tương ứng.

### 5.2. SNI khác HTTP Host

SNI nằm trong TLS ClientHello và giúp TLS server chọn SSLHostConfig/certificate **trước khi HTTP được giải mã**. Header Host hoặc HTTP/2 :authority được dùng khi Tomcat chọn HTTP virtual Host/Context **sau handshake**.

~~~text
ClientHello: SNI=portal.example.internal
  -> Chọn certificate theo SSLHostConfig

HTTP request: Host: portal.example.internal
  -> Chọn Catalina Host, Context và Servlet
~~~

Đổi header Host của một HTTP request không làm thay đổi certificate đã được chọn trong TLS handshake. Trường hợp client không gửi SNI, gửi SNI sai hoặc cấu hình SSLHostConfig thiếu host tương ứng, server có thể trả certificate mặc định không khớp URL.

Tomcat 10.1 có hỗ trợ SNI và nhiều SSLHostConfig trên một Connector. Thuộc tính strictSni có thể kiểm tra sự phù hợp giữa SSLHostConfig được chọn theo SNI và HTTP virtual host; không nên coi một request có HTTP Host đúng nhưng SNI sai là cấu hình vận hành hợp lệ.

### 5.3. Kiểm tra backend IP nhưng giữ hostname

Nếu dùng:

~~~sh
curl -v https://10.10.20.30:8443/
~~~

certificate chỉ hợp lệ cho app.example.internal có thể bị báo hostname mismatch; client cũng có thể không gửi SNI của tên đó. Để kiểm tra một IP cụ thể mà vẫn dùng hostname thật trong URL/SNI/verification:

~~~sh
curl -v \
  --resolve app.example.internal:8443:10.10.20.30 \
  https://app.example.internal:8443/
~~~

Cách này phân biệt sự cố DNS/routing với certificate identity mà không vô hiệu hóa TLS verification.

## 6. Cấu hình HTTPS Connector trên Tomcat

Một ví dụ dùng JSSE-style configuration, server certificate/private key ở PKCS12:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true">
    <SSLHostConfig hostName="_default_"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/app-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="app-server"
            certificateKeystorePassword="REPLACE_WITH_DEPLOY_SECRET" />
    </SSLHostConfig>
</Connector>
~~~

Ví dụ trên chưa thể sử dụng nguyên văn: cần cung cấp keystore chứa certificate/private key phù hợp và password thực từ cơ chế quản lý secret. Không commit private key, keystore password hoặc secret cấp phát vào source repository. Tomcat 10.1 có thuộc tính certificateKeystorePasswordFile trong các nhánh hỗ trợ, có thể giúp tách password khỏi XML; quyền đọc file vẫn phải bị hạn chế.

| Thuộc tính | Nhiệm vụ |
|---|---|
| SSLEnabled=true | Bật TLS trên Connector |
| scheme=https / secure=true | Thể hiện scheme và trạng thái secure qua Servlet API |
| SSLHostConfig.hostName | Tên TLS host được chọn qua SNI |
| SSLHostConfig.protocols | Các phiên bản TLS server cho phép |
| Certificate.certificateKeystoreFile | File server identity gồm private key/certificate |
| Certificate.certificateKeystoreType | Loại keystore, ví dụ PKCS12 |
| Certificate.certificateKeyAlias | Alias của certificate/private key sử dụng |
| Certificate.certificateKeystorePassword | Password truy cập keystore, cần bảo vệ |

Một TLS Connector cần có SSLHostConfig mặc định khớp defaultSSLHostConfigName (mặc định _default_). Mỗi SSLHostConfig phải có certificate hoặc dạng credential thích hợp mà TLS implementation hỗ trợ. Nếu không có cấu hình mặc định hợp lệ, Connector có thể không khởi động.

### 6.1. SNI với nhiều hostname

Ví dụ một Connector phục vụ cả app.example.internal và api.example.internal. Bên cạnh SSLHostConfig mặc định, thêm SSLHostConfig cho API trong **cùng Connector**:

~~~xml
<SSLHostConfig hostName="api.example.internal"
               protocols="TLSv1.2,TLSv1.3">
    <Certificate
        certificateKeystoreFile="conf/tls/api-server.p12"
        certificateKeystoreType="PKCS12"
        certificateKeyAlias="api-server"
        certificateKeystorePassword="REPLACE_WITH_DEPLOY_SECRET" />
</SSLHostConfig>
~~~

Đoạn XML là thành phần con của Connector, không phải file cấu hình server.xml hoàn chỉnh. Client gửi SNI api.example.internal sẽ được ánh xạ đến SSLHostConfig phù hợp nếu tồn tại; client thiếu SNI hoặc gửi host không cấu hình thường đi tới SSLHostConfig mặc định.

Không phải cứ thêm một Catalina Host là tự có certificate SNI tương ứng. Cần thiết lập riêng SSLHostConfig và HTTP Host phù hợp, kiểm thử cả trường hợp không có SNI.

### 6.2. Dùng PEM thay vì PKCS12

Tomcat có thể sử dụng cách khai báo PEM theo kiểu cấu hình OpenSSL:

~~~xml
<SSLHostConfig>
    <Certificate
        certificateFile="conf/tls/server.crt"
        certificateKeyFile="conf/tls/server.key"
        certificateChainFile="conf/tls/intermediates.pem" />
</SSLHostConfig>
~~~

Trong trường hợp này:

- certificateFile chứa server leaf certificate.
- certificateKeyFile chứa private key tương ứng.
- certificateChainFile chứa intermediate chain, không nên lặp server leaf ở đầu theo quy ước của Tomcat.

Không trộn tùy tiện thuộc tính JSSE keystore và OpenSSL PEM trong cùng nhóm cấu hình certificate. Nếu dùng certificate/key PEM, phải kiểm tra certificate chain và khả năng đọc private key của service account Tomcat.

### 6.3. JSSE hay OpenSSL implementation?

NIO/NIO2 Connector của Tomcat có thể sử dụng JSSE implementation của JVM hoặc OpenSSL implementation nếu có native library. Cấu hình style và implementation TLS có liên quan nhưng không đồng nhất hoàn toàn.

- JSSE của Java: có thể dùng javax.net.debug và Java TrustManager/KeyManager trace.
- OpenSSL implementation: log TLS handshake có thể xuất hiện trong Tomcat/native/OpenSSL, và javax.net.debug không nhất thiết thấy đầy đủ inbound TLS.
- Một số cấu hình OpenSSLConf có thể ghi đè các lựa chọn khác; cần xem log khởi động và tài liệu phiên bản.

Đừng bật Java TLS debug rồi kết luận “không có handshake” nếu Connector thực tế đang dùng OpenSSL implementation. Trước tiên xác định sslImplementationName và các thông tin startup.

## 7. Lỗi keystore, alias và certificate sau gia hạn

Những thông báo có thể xuất hiện khi Tomcat khởi động:

~~~text
java.security.UnrecoverableKeyException: Cannot recover key
java.io.IOException: keystore password was incorrect
java.lang.IllegalArgumentException: Alias name ... does not identify a key entry
javax.net.ssl.SSLException: No available certificate or key
~~~

Một số nguyên nhân:

- Đường dẫn keystore sai hoặc service account không có quyền đọc.
- Password của keystore hoặc private key không khớp.
- Config khai báo sai certificateKeystoreType (JKS so với PKCS12).
- Alias không tồn tại, trỏ vào trustedCertEntry thay vì PrivateKeyEntry.
- Keystore có nhiều key và Tomcat chọn nhầm certificate khi không đặt alias.
- Certificate bị gia hạn nhưng private key/alias không được thay tương ứng.
- Chứng chỉ không phù hợp với thuật toán/signature policy hoặc không có serverAuth nếu EKU được khai báo.

### 7.1. Xem PKCS12/JKS bằng keytool

~~~sh
keytool -list -v \
  -keystore /opt/tomcat/conf/tls/app-server.p12 \
  -storetype PKCS12
~~~

Lệnh yêu cầu mật khẩu nếu cần; nên nhập tương tác. Đọc các mục:

| Trường | Kết quả cần tìm |
|---|---|
| Alias name | Khớp certificateKeyAlias trong XML |
| Entry type | PrivateKeyEntry cho TLS server identity |
| Certificate chain length | Chain chứa leaf và intermediate cần thiết |
| Owner / Issuer | Leaf và CA đúng |
| Valid from/until | Chưa hết hạn, đồng hồ hệ thống đúng |
| SubjectAlternativeName | Tên miền/IP đúng |
| SHA-256 fingerprint | Bản certificate đang định triển khai |

Một trustedCertEntry chỉ chứa certificate tin cậy, không chứa server private key. Không thể triển khai HTTPS server từ public certificate đơn thuần.

### 7.2. Xem certificate PEM bằng OpenSSL

~~~sh
openssl x509 -in server.crt -noout \
  -subject -issuer -dates -fingerprint -sha256 \
  -ext subjectAltName
~~~

Để đọc Key Usage, Extended Key Usage, Basic Constraints và signature algorithm:

~~~sh
openssl x509 -in server.crt -noout -text
~~~

Không đưa nội dung private key lên ticket, chat hay log hỗ trợ. Nếu cần xác minh key pair khớp nhau, so sánh public key đã trích xuất ở một máy quản trị được phép; không gửi private key qua đường truyền không được kiểm soát.

### 7.3. Sau khi renew: certificate cũ vẫn được phục vụ

Certificate mới đã được copy vào server nhưng client vẫn thấy certificate cũ có thể do:

1. Tomcat chưa reload/restart TLS configuration và vẫn giữ certificate cũ trong bộ nhớ.
2. Keystore file đã thay nhưng alias certificateKeyAlias trỏ entry cũ.
3. Reverse proxy/CDN đang kết thúc TLS và phục vụ certificate riêng.
4. Traffic đang đi tới node khác trong một cụm nhiều node.
5. SNI host được kiểm thử không khớp, dẫn tới certificate mặc định.
6. Backend vẫn đang dùng một đường dẫn file keystore khác.

Phải lấy fingerprint từ endpoint thật, đối chiếu với fingerprint của file và kiểm tra từng lớp. Không kết luận renewal thành công chỉ dựa vào ngày sửa file trên đĩa.

## 8. Protocol version, cipher suite và algorithm constraints

Client và server phải có phiên bản TLS và cipher suite tương thích. Một số thông báo:

~~~text
javax.net.ssl.SSLHandshakeException: Received fatal alert: protocol_version
javax.net.ssl.SSLHandshakeException: Received fatal alert: handshake_failure
javax.net.ssl.SSLHandshakeException: No appropriate protocol
javax.net.ssl.SSLHandshakeException: No appropriate cipher suite
~~~

Thông báo handshake_failure khá chung: không được mặc định quy hết về cipher. Cũng cần xem certificate algorithm, chữ ký, client authentication và các handshake extension.

### 8.1. Kiểm tra bằng OpenSSL

~~~sh
openssl s_client \
  -connect app.example.internal:8443 \
  -servername app.example.internal \
  -tls1_2
~~~

Với TLS 1.3:

~~~sh
openssl s_client \
  -connect app.example.internal:8443 \
  -servername app.example.internal \
  -tls1_3
~~~

Đây là công cụ thử handshake, không tự có nghĩa certificate/hostname đã được xác minh toàn diện trong mọi phiên bản OpenSSL. Khi đánh giá tin cậy, cần cung cấp CA file (nếu là CA nội bộ), bật hostname verification và xem verification result.

Nếu chỉ TLS 1.3 thất bại, hãy kiểm tra phiên bản OpenSSL client, JDK, TLS implementation và các cipher/signature constraints. Nếu cả TLS 1.2 lẫn TLS 1.3 đều thất bại, kiểm tra trước đúng endpoint/port và SSLHostConfig.

### 8.2. Không bật giao thức yếu chỉ để hết lỗi

TLS 1.0/1.1 và các cipher yếu đã bị vô hiệu hóa hoặc hạn chế trong các nền tảng hiện đại. Khi một client legacy không kết nối được:

1. Xác nhận client hỗ trợ phiên bản TLS nào.
2. Kiểm tra chính sách bảo mật của tổ chức.
3. Ưu tiên nâng cấp JDK/client/proxy.
4. Nếu cần tương thích tạm thời, tách thành endpoint có kiểm soát và thời hạn loại bỏ rõ ràng.

Không vô hiệu hóa jdk.tls.disabledAlgorithms hoặc hạ yêu cầu xác thực certificate trên production chỉ để ứng dụng cũ kết nối được.

### 8.3. ALPN và HTTP/2 không phải lỗi TLS giống nhau

ALPN là phần thương lượng giao thức ứng dụng bên trên TLS (ví dụ h2 hoặc http/1.1). Một handshake TLS có thể thành công nhưng hai bên chọn http/1.1 thay vì h2 do không có protocol hỗ trợ chung hoặc Tomcat chưa bật HTTP/2 UpgradeProtocol.

Không gán mọi lỗi HTTP/2 cho certificate chain. Kiểm tra kết quả TLS trước, rồi ALPN được chọn, cấu hình UpgradeProtocol và khả năng tương thích HTTP/2 của reverse proxy.

## 9. Lỗi client certificate khi bật mutual TLS

Trong HTTPS thông thường, client kiểm tra certificate của server. Với mutual TLS (mTLS), **server cũng kiểm tra certificate của client**.

~~~mermaid
sequenceDiagram
    participant C as Client có certificate
    participant T as Tomcat mTLS Connector
    C->>T: ClientHello
    T-->>C: Server certificate + yêu cầu client certificate
    C->>C: Xác minh server chain và SAN
    C->>T: Client certificate + bằng chứng sở hữu private key
    T->>T: Xác minh client chain qua server truststore
    alt Hai chiều hợp lệ
        T-->>C: TLS handshake hoàn tất
    else Client certificate thiếu hoặc không tin
        T-->>C: TLS alert / handshake dừng
    end
~~~

Ví dụ trong Tomcat:

~~~xml
<SSLHostConfig certificateVerification="required"
               truststoreFile="conf/tls/trusted-clients.p12"
               truststoreType="PKCS12">
    <Certificate
        certificateKeystoreFile="conf/tls/server.p12"
        certificateKeystoreType="PKCS12"
        certificateKeystorePassword="REPLACE_WITH_DEPLOY_SECRET" />
</SSLHostConfig>
~~~

Ví dụ minh họa thành phần SSLHostConfig bên trong HTTPS Connector. Server keystore chứa danh tính Tomcat; truststoreFile dùng để xác minh certificate mà client trình bày. Việc này khác với truststore của Java khi chính Tomcat/ứng dụng chủ động kết nối đến server HTTPS khác.

Các mức certificateVerification thường gặp:

| Giá trị | Hành vi |
|---|---|
| none | Không yêu cầu client certificate theo cấu hình TLS mặc định |
| optional | Yêu cầu nhưng cho phép client không trình bày certificate |
| required | Client phải trình bày certificate chain hợp lệ |

Một số lựa chọn mở rộng như optionalNoCA có hành vi tùy SSL implementation, không được dùng để bỏ qua xác minh trong một hệ thống định danh nhạy cảm. Khi client không gửi certificate nhưng server yêu cầu required, handshake có thể dừng trước khi Servlet xử lý.

### 9.1. Test mTLS bằng curl

Nếu client có PEM certificate/key và đã được cấp phép:

~~~sh
curl -v \
  --cert client.crt \
  --key client.key \
  --cacert trusted-server-ca.pem \
  https://mtls.example.internal/
~~~

Mỗi file có nhiệm vụ khác nhau:

- client.crt và client.key chứng minh danh tính client.
- trusted-server-ca.pem dùng xác minh server certificate.
- Server truststore quyết định có tin client certificate đã cung cấp hay không.

Nếu test thiếu client.crt/client.key, lỗi phát sinh có thể khác hẳn khi chain server không được tin. Quan sát thông báo và TLS alert ở **cả hai phía**.

### 9.2. Phân biệt mTLS và Servlet CLIENT-CERT auth

TLS client authentication ở Connector là một lớp. Servlet login-config có auth-method CLIENT-CERT là cách ứng dụng khai thác danh tính từ client certificate theo quy tắc container. Bật yêu cầu mTLS không tự biến mọi certificate thành một người dùng có role APP_ADMIN.

Nếu ứng dụng cần authorization theo certificate subject/SAN, còn phải thiết kế Realm, Principal mapping và security constraints. Không gán quyền cao cho mọi client certificate chỉ vì CA cấp certificate được tin.

## 10. Reverse proxy và những đoạn kết nối riêng biệt

Trong production, browser thường không giao tiếp TLS trực tiếp với Tomcat:

~~~mermaid
flowchart LR
    C[Browser] -->|A: HTTPS public| P[Ingress / Nginx / LB]
    P -->|B: HTTP private hoặc HTTPS| T[Tomcat]
    T -->|C: HTTPS outbound| D[External API]
~~~

Với sơ đồ này:

- Đoạn A dùng certificate do proxy/CDN trình bày cho browser.
- Đoạn B có thể là HTTP nội bộ hoặc TLS riêng giữa proxy và Tomcat.
- Đoạn C dùng Java truststore/SSLContext của ứng dụng khi gọi dịch vụ downstream.

Ba đoạn có thể sử dụng các certificate, CA và hostname khác nhau. Không thay certificate trong Tomcat khi browser chỉ nhìn thấy certificate của ingress và ingress mới là TLS endpoint của client.

### 10.1. Chẩn đoán theo đường đi

Giả sử browser báo ERR_CERT_AUTHORITY_INVALID khi vào https://shop.example.com:

1. Kiểm tra certificate từ bên ngoài qua shop.example.com:443, xem hostname/SAN/issuer.
2. Xác định DNS trỏ tới proxy nào và proxy/CDN đang phục vụ certificate gì.
3. Nếu proxy chấm dứt TLS, xử lý certificate của proxy trước.
4. Chỉ kiểm tra certificate Tomcat khi proxy sử dụng HTTPS upstream và có lỗi proxy–Tomcat.

Nếu browser vào được website nhưng proxy trả 502:

1. Browser-to-proxy TLS có thể đã ổn.
2. Kiểm tra proxy upstream host, port và scheme HTTP hay HTTPS.
3. Với HTTPS upstream, kiểm tra proxy CA trust và SNI mà proxy gửi đến Tomcat.
4. Kiểm tra log Connector để biết Tomcat có nhận và từ chối TLS handshake hay không.

### 10.2. Sai scheme giữa proxy và Tomcat

Một lỗi thường gặp:

~~~text
Proxy upstream: https://127.0.0.1:8080
Tomcat port 8080: HTTP plaintext
~~~

Khi proxy gửi TLS ClientHello vào HTTP listener, client/proxy có thể báo wrong version number hoặc handshake error. Ngược lại, proxy gửi HTTP plaintext tới Tomcat HTTPS port 8443 cũng thất bại.

Kiểm tra protocol thật của listener; số port 8080 và 8443 chỉ là quy ước, không đảm bảo cổng đang bật HTTP hay HTTPS.

### 10.3. SNI khi proxy gọi upstream

Khi proxy kết nối tới Tomcat bằng IP nhưng phải xác minh certificate của một hostname nội bộ, cần cấu hình proxy gửi đúng SNI và kiểm tra tên đó.

Ví dụ định hướng với Nginx:

~~~nginx
location / {
    proxy_pass https://tomcat-upstream.example.internal:8443;
    proxy_ssl_server_name on;
    proxy_ssl_name tomcat-upstream.example.internal;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/trusted-tomcat-ca.pem;
}
~~~

Ví dụ sử dụng CA file đã được xác minh và chưa phải cấu hình Nginx đầy đủ. Nếu upstream certificate không đúng tên, sửa certificate/upstream naming thay vì tắt proxy_ssl_verify.

### 10.4. Forwarded headers không sửa TLS handshake

X-Forwarded-Proto và Forwarded chỉ xuất hiện ở HTTP layer, sau TLS của đoạn đường truyền tương ứng. Chúng giúp ứng dụng biết scheme gốc cho redirect/cookie/URL; chúng không sửa được certificate chain, SNI hoặc handshake đã thất bại.

Nếu sử dụng RemoteIpValve, chỉ tin các proxy đáng tin cậy; reverse proxy phải xóa/ghi đè forwarded headers do Internet client tự đặt. Không cho Connector public tin mọi X-Forwarded-Proto.

## 11. Bộ công cụ kiểm tra TLS

Các lệnh dưới đây dành cho endpoint thuộc quyền vận hành hoặc môi trường kiểm thử được phép. Không đưa private key, mật khẩu keystore hoặc session ID vào công cụ công khai hay log không được bảo vệ.

### 11.1. Quan sát một HTTPS request bằng curl

~~~sh
curl --verbose --head https://app.example.internal/
~~~

Đọc kỹ IP đang kết nối, TLS version, cipher, trạng thái certificate verification, response status và headers. curl có thể được build với OpenSSL, Schannel hoặc TLS backend khác; chúng có thể dùng CA store và cách hiển thị lỗi khác nhau.

Với CA nội bộ đã được tin cậy theo quy trình tổ chức:

~~~sh
curl -v \
  --cacert trusted-internal-ca.pem \
  https://app.example.internal/
~~~

Không dùng --insecure làm bản sửa production: nó bỏ kiểm tra certificate chain/hostname và có thể che giấu man-in-the-middle.

### 11.2. Xem handshake và chain bằng OpenSSL

~~~sh
openssl s_client \
  -connect app.example.internal:443 \
  -servername app.example.internal \
  -showcerts
~~~

Kiểm tra subject/issuer của leaf, các certificate mà peer gửi, TLS version/cipher và Verify return code. -showcerts chỉ hiển thị chain được gửi, không tự chứng minh chain đáng tin trong mọi môi trường OpenSSL.

Muốn bật xác minh hostname và dừng khi verify thất bại:

~~~sh
openssl s_client \
  -connect app.example.internal:443 \
  -servername app.example.internal \
  -verify_hostname app.example.internal \
  -verify_return_error \
  -CAfile trusted-internal-ca.pem
~~~

CA file cần chứa CA đã được xác minh. Với public CA, một số bản OpenSSL có thể dùng CA store mặc định; cần biết công cụ thực tế sử dụng store nào.

Lưu ý: -servername gửi SNI. -verify_hostname kiểm tra tên trong certificate. Không thay thế hai tham số cho nhau: một giúp server chọn certificate, tham số kia giúp client xác minh endpoint identity.

### 11.3. Kiểm tra certificate PEM

~~~sh
openssl x509 -in leaf.crt -noout \
  -subject -issuer -dates -fingerprint -sha256 \
  -ext subjectAltName
~~~

Để xem EKU, Key Usage và certificate policy chi tiết:

~~~sh
openssl x509 -in leaf.crt -noout -text
~~~

### 11.4. Kiểm tra keystore hoặc certificate từ Java

~~~sh
keytool -list -v \
  -keystore /opt/app/security/outbound-trust.p12 \
  -storetype PKCS12
~~~

Đọc certificate từ endpoint:

~~~sh
keytool -printcert -sslserver app.example.internal:443
~~~

Lệnh printcert có ích để xem certificate, nhưng việc in certificate không tự chứng minh mọi Java HTTPS client đều xác minh chain và hostname thành công. Vẫn phải kiểm tra trên runtime/SSLContext thực tế của ứng dụng.

### 11.5. So sánh backend với public endpoint

~~~sh
curl -v \
  --resolve app.example.internal:8443:10.10.20.30 \
  --cacert trusted-internal-ca.pem \
  https://app.example.internal:8443/
~~~

Lệnh này giữ hostname trong URL và xác thực TLS nhưng kết nối tới IP chỉ định; có ích khi muốn kiểm tra từng node sau khi gia hạn certificate. Nếu có nhiều node, so sánh fingerprint và thời hạn của từng node.

### 11.6. Giới hạn tác động

- Ưu tiên kiểm tra handshake ngắn, có timeout, không phát sinh hàng nghìn kết nối đồng thời.
- Không truyền HTTP credentials/cookies nếu chỉ cần thông tin certificate.
- Bảo vệ các file .p12, .key và output debug.
- Dùng tài khoản kiểm thử, tránh ghi password vào history shell.
- Không xem việc có thể kết nối với option bỏ verification là một bài test bảo mật đạt.

## 12. Bật JSSE debug khi log thường không đủ

Với Java TLS implementation, có thể bật system property:

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager,keymanager
~~~

| Tùy chọn | Nội dung hỗ trợ điều tra |
|---|---|
| ssl | Các sự kiện TLS chung |
| handshake | Thông điệp thương lượng TLS |
| trustmanager | CA/trust material và quyết định kiểm tra peer |
| keymanager | Certificate/private key entry được lựa chọn |
| record | TLS records, thường nhiều log |
| all | Bật lượng lớn thông tin; không nên dùng kéo dài |

Với Tomcat chạy bằng script, đưa tùy chọn JVM qua CATALINA_OPTS hoặc cơ chế cấu hình JVM tương đương. Với Windows service, systemd hoặc container, đặt ở cấu hình thực sự được service manager đọc. Không phải mọi Tomcat startup đều dùng cùng script.

### 12.1. Đọc log từ lúc bắt đầu đến lỗi đầu tiên

1. Tìm timestamp/thread của TLS connection đang lỗi.
2. Xác định đây là inbound Tomcat Connector hay outbound connection của ứng dụng.
3. Xem ClientHello, TLS versions/ciphers và sự lựa chọn của peer.
4. Xem certificate chain và KeyManager/TrustManager.
5. Tìm exception có nguyên nhân rõ nhất trước dòng Received fatal alert.
6. Đối chiếu log của cả hai đầu; bên nhận alert có thể chỉ biết peer đã từ chối.

Nếu Connector dùng OpenSSL implementation, javax.net.debug không nhất thiết cung cấp thông tin đầy đủ cho inbound TLS. Cần xem Tomcat/native/OpenSSL logs và SSL implementation thực tế.

### 12.2. Bảo mật log debug

Không bật javax.net.debug=all dài hạn trên production. Log có thể lớn, lộ topology/certificate và làm tăng overhead. Các tùy chọn packet, plaintext và data tạo thông tin chi tiết hơn, cần được phê duyệt riêng khi sử dụng. Giới hạn quyền đọc log, xóa dữ liệu nhạy cảm và tắt debug sau điều tra.

## 13. Ma trận lỗi handshake, trust và tên miền

Một lỗi TLS alert có thể do bên còn lại phát ra, vì vậy chữ Received chỉ biểu thị bên ghi log nhận được alert. Cần xem log của bên đã quyết định từ chối, không quy toàn bộ lỗi về máy đang ghi thông báo.

| Triệu chứng / thông báo | Nguyên nhân có thể | Bằng chứng cần thu |
|---|---|---|
| PKIX path building failed | Java không tìm được chain tới CA tin cậy | Peer chain và đúng JVM truststore |
| unable to get local issuer certificate | Thiếu intermediate hoặc client thiếu CA | OpenSSL showcerts và kiểm tra issuer |
| certificate has expired | Leaf/intermediate hết hạn hoặc clock sai | Not After của cả chain, đồng hồ |
| certificate not yet valid | Not Before chưa tới hoặc clock lệch | Not Before và NTP |
| No subject alternative DNS name matching | SAN thiếu hostname | SAN và hostname thực trong URL |
| No subject alternative names matching IP address | Kết nối bằng IP không có IP SAN | URL, IP SAN và SNI |
| Received fatal alert: handshake_failure | Lỗi chung, có thể do protocol/cipher/certificate/mTLS | Log handshake hai phía |
| Received fatal alert: protocol_version | Hai bên không hỗ trợ chung TLS version | Thử TLS 1.2/1.3, so policy |
| no cipher suites in common | Không có cipher/key algorithm phù hợp | Cipher/protocol JDK & server |
| certificate_required hoặc bad_certificate | Server yêu cầu client cert hoặc từ chối cert | mTLS policy, client keystore và CA |
| unknown_ca | Peer không tin CA của certificate đã nhận | Truststore của bên phát alert |
| UnrecoverableKeyException | Key/password/keystore không đọc được | keytool -list, alias, store/key password |
| No available certificate or key | Không có key entry phù hợp thuật toán | PrivateKeyEntry, EKU, alias và logs |
| wrong version number | HTTPS gửi vào HTTP port hoặc ngược lại | Scheme/port phía proxy, listener |
| HTTPS bằng IP lỗi nhưng URL tên miền chạy | IP SAN/SNI khác hostname | curl --resolve với hostname |
| Browser chạy, Java client PKIX | Browser/JVM dùng CA store hoặc chain handling khác | JVM truststore và endpoint chain |
| Sau gia hạn chỉ một node lỗi | Keystore/alias chưa cập nhật ở tất cả node | Fingerprint và node backend |
| TLS thành công, proxy trả 502 | Proxy upstream không hoạt động hoặc sai TLS policy | Proxy logs, upstream TLS test |
| TLS thành công, HTTP 404 | Context/route không tồn tại | HTTP Host, Context path, access logs |

Đừng kết luận rằng một alert tên handshake_failure chắc chắn là do mật mã. Nó có thể xuất hiện khi certificate/key không phù hợp, không hoàn tất mTLS hoặc peer áp dụng một chính sách không được hỗ trợ. Cần tìm lỗi nguyên nhân trong handshake trace và cấu hình SSLHostConfig.

## 14. Các tình huống chẩn đoán theo từng bước

### 14.1. Tình huống A: Java client thất bại nhưng browser hoạt động

Biểu hiện:

~~~text
Browser: https://api.example.internal -> tải được
Java service: SSLHandshakeException: PKIX path building failed
~~~

Quy trình:

1. Xác định Java service đang chạy JDK nào và javax.net.ssl.trustStore nào.
2. Thu chain từ api.example.internal bằng OpenSSL với đúng SNI.
3. So Root/Intermediate CA trong chain với truststore của Java service.
4. Kiểm tra Java service có đi qua một proxy TLS inspection khác đường của browser không.
5. Nếu intermediate thiếu, sửa cấu hình server gửi đầy đủ chain.
6. Nếu dùng CA nội bộ hợp lệ, phân phối CA vào đúng truststore rồi restart/reload client theo quy trình.
7. Kiểm tra lại Java HTTPS request với hostname verification bật.

Không nhập một leaf certificate bất kỳ vào truststore chỉ vì browser đã chấp nhận nó. Hãy xác minh identity/CA và giải quyết đúng đường trust.

### 14.2. Tình huống B: lỗi hostname sau khi đổi DNS

Biểu hiện:

~~~text
URL mới: https://portal.example.internal
Certificate SAN: DNS:old.example.internal
~~~

Quy trình:

1. Xác nhận DNS và IP đích thực của portal.example.internal.
2. Thu certificate đang được phục vụ với SNI portal.example.internal.
3. Đọc SAN, fingerprint và hạn certificate.
4. Kiểm tra proxy/CDN hay Tomcat mới là endpoint TLS công khai.
5. Cấp/triển khai certificate bao phủ portal.example.internal, cập nhật SNI mapping tương ứng.
6. Test với curl --resolve đến từng node và kiểm tra không xuất hiện mismatch.

Không khắc phục bằng cách ép client dùng một hostname cũ nếu API chính thức phải chạy theo tên mới, trừ khi đó là bước chuyển tiếp có kế hoạch và cả hai hostname được chứng chỉ bao phủ.

### 14.3. Tình huống C: Tomcat không khởi động sau khi renew PKCS12

Biểu hiện: Connector báo password/alias/private key error và port 8443 không listen.

Quy trình:

1. Xem lỗi đầu tiên trong Catalina startup log.
2. Kiểm tra đúng path certificateKeystoreFile, file còn tồn tại và service account đọc được.
3. Chạy keytool -list -v trên keystore theo storetype khai báo.
4. Xác nhận alias chứa PrivateKeyEntry và leaf/chain đúng bản mới.
5. Xác định mật khẩu truy cập keystore và key, kiểm tra certificateKeyAlias.
6. Kiểm tra cặp key/certificate và EKU serverAuth.
7. Khởi động trên staging hoặc rollback về keystore/version cũ đã được xác minh.
8. Sau khi thay, kiểm tra fingerprint qua endpoint chứ không chỉ đọc file trên đĩa.

Nếu private key mới được tạo ở hệ thống khác và không được nhập vào PKCS12 mới, việc copy public certificate mới sẽ không làm keystore sẵn sàng cho TLS server.

### 14.4. Tình huống D: public HTTPS chạy nhưng proxy trả 502 khi upstream TLS

Ví dụ:

~~~text
Browser ---HTTPS---> Nginx
Nginx   ---HTTPS---> Tomcat :8443
~~~

Quy trình:

1. Kiểm tra browser-to-Nginx TLS và HTTP response của proxy.
2. Từ chính máy proxy, kiểm tra Tomcat HTTPS port với đúng SNI và CA.
3. Kiểm tra upstream scheme https đúng với Tomcat listener.
4. Kiểm tra tên host mà proxy xác minh có nằm trong Tomcat certificate SAN không.
5. Kiểm tra proxy_ssl_server_name, proxy_ssl_name và CA trust tương ứng.
6. Chỉ sau đó kiểm tra HTTP Host, Context và application response.

Không coi việc browser chứng thực Nginx thành công là bằng chứng proxy đã chứng thực Tomcat thành công. Chúng là hai phiên TLS tách biệt.

### 14.5. Tình huống E: mTLS chỉ lỗi ở một nhóm client

Triệu chứng: một số client đi qua cùng URL thành công, số khác nhận certificate_required hoặc bad_certificate.

Quy trình:

1. Kiểm tra CertificateRequest của server và certificateVerification đang bật.
2. Xem client có thực sự trình bày certificate và private key phù hợp không.
3. Đọc EKU clientAuth và hạn sử dụng của client certificate.
4. Kiểm tra issuer có nằm trong truststore Tomcat dùng để xác minh client không.
5. Kiểm tra revocation/CRL/OCSP policy nếu môi trường có dùng.
6. Xác minh role/Principal mapping của CLIENT-CERT riêng với handshake.

Nếu handshake qua được nhưng bị HTTP 403, nguyên nhân có thể ở role/authorization, không còn là trust của TLS client certificate.

### 14.6. Tình huống F: SNI hợp lệ nhưng HTTP virtual host sai

Triệu chứng: certificate đúng và curl báo TLS verify success, nhưng website trả nội dung của virtual host khác hoặc bị từ chối do SNI/Host không thống nhất.

Kiểm tra:

- SNI của ClientHello (do URL hoặc proxy cấu hình).
- Host hoặc :authority trong HTTP request.
- SSLHostConfig.hostName và defaultSSLHostConfigName.
- Catalina Host name/aliases và các Context được triển khai.
- strictSni nếu có bật và log liên quan.

Đừng cố sửa certificate chỉ vì trang trả sai ứng dụng, trong khi TLS certificate đã được xác minh. Sau handshake, phần routing HTTP vẫn cần đúng.

## 15. Runbook chẩn đoán nhanh trong production

**Bước 1 – Xác định bên phát hiện lỗi.** Là browser, Java app làm HTTPS client, ingress proxy, Tomcat Connector hay outbound HTTP client trong một Servlet?

**Bước 2 – Ghi nhận endpoint chính xác.** URL, hostname, port, scheme, SNI, IP thực, proxy và node đích. Không đưa session ID hoặc credential vào log.

**Bước 3 – Kiểm tra DNS/TCP.** Xác nhận phân giải hostname, trạng thái service/listener, firewall và loại protocol trên cổng.

**Bước 4 – Tách TLS khỏi HTTP.** Xem client có nhận được certificate và hoàn tất handshake không. Nếu chưa, chưa cần điều tra Servlet mapping.

**Bước 5 – Thu chain và SAN.** Dùng OpenSSL s_client với -servername và -verify_hostname; xem Not Before/After, issuer, SAN và verification result.

**Bước 6 – Chỉ rõ truststore của bên xác minh.** Browser, JVM, reverse proxy và Tomcat mTLS có thể dùng bốn trust store khác nhau.

**Bước 7 – Kiểm tra keystore/private key.** Chỉ thực hiện ở bên đóng vai TLS server hoặc client mTLS có private key; xem alias, chain, password, EKU và quyền đọc.

**Bước 8 – Kiểm tra protocol/cipher.** Chẩn đoán TLS 1.2/TLS 1.3 tương thích với chính sách bảo mật; không mở giao thức yếu.

**Bước 9 – Kiểm tra SNI và HTTP Host.** Đừng coi chúng là một giá trị tự đồng bộ nếu có proxy.

**Bước 10 – Kiểm tra log implementation phù hợp.** JSSE dùng javax.net.debug, OpenSSL dùng log native/Tomcat/proxy.

**Bước 11 – Thay đúng một biến một lần.** Ví dụ sửa intermediate chain rồi test; tránh đồng thời sửa TLS versions, alias, truststore và reverse proxy.

**Bước 12 – Xác minh end-to-end.** Test ngoài Internet/nội bộ đúng endpoint, mỗi node, browser hoặc Java client thực, và ghi nhận kết quả cùng fingerprint trước/sau.

Không dùng HTTP status 200 đơn lẻ làm bằng chứng: proxy có thể trả 200 từ cache hoặc endpoint khác. Cần xác minh đúng hostname, đúng certificate, đúng backend và đúng ứng dụng.

## 16. Quy trình thay và gia hạn certificate

1. Kiểm kê nơi TLS được kết thúc: CDN, load balancer, reverse proxy, Tomcat hay dịch vụ outbound.
2. Chuẩn bị certificate mới có SAN đủ tên cần phục vụ, EKU phù hợp và chain đầy đủ.
3. Xác thực certificate/private key match, keystore type, alias, quyền đọc file và chính sách secret.
4. Đảm bảo leaf và chain đáp ứng các client đang dùng; kiểm tra JDK/TLS algorithms.
5. Thử trên staging với hostname/SNI, chain validation và CA store giống production.
6. Sao lưu an toàn artifact/cấu hình cũ và lập rollback plan.
7. Triển khai lần lượt qua các node, dùng drain/health checks nếu có load balancer.
8. Reload/restart Connector/Tomcat theo cơ chế được hỗ trợ của bản triển khai; không giả định copy file là đủ.
9. Lấy fingerprint trực tiếp qua từng endpoint/node, kiểm tra Not After và SAN.
10. Test một browser và một Java client đại diện, cùng mTLS client nếu có.
11. Theo dõi handshake failure rate, 4xx/5xx, backend failures và certificate expiry.
12. Thu hồi và xóa file/secret cũ đúng quy trình khi đã xác minh rollout.

Đặt cảnh báo certificate expiry có thời gian đệm đủ để cấp lại, thử nghiệm và rollback. Theo dõi cả intermediate chain và certificate ở proxy, không chỉ leaf trên Tomcat.

## 17. Quy tắc an toàn khi xử lý lỗi TLS

- **Không tắt certificate verification** bằng trust-all manager, curl --insecure hoặc proxy_ssl_verify off như cấu hình production.
- **Không bỏ hostname verification** vì chứng chỉ thiếu SAN; cấp chứng chỉ cho đúng hostname.
- **Không nhập CA lạ vào truststore** chỉ vì lỗi PKIX; kiểm tra issuer và fingerprint theo quy trình đáng tin cậy.
- **Không phát tán private key** trong ticket, log hoặc kho chứa tài liệu; hạn chế quyền file hệ thống.
- **Không bật lại TLS 1.0/1.1 hoặc cipher yếu** chỉ để chạy client cũ nếu chưa có quyết định an toàn và kế hoạch loại bỏ.
- **Không in secret** vào stack trace, debug TLS hay lệnh line chứa password.
- **Không đoán server certificate qua tên file.** Kiểm tra certificate thật được phát qua SNI và từng node.
- **Không tin forwarded headers không qua proxy tin cậy**, vì chúng có thể làm ứng dụng nhận diện sai HTTPS.
- **Không trộn nhiều thay đổi đồng thời** trong quá trình chữa sự cố handshake, sẽ khó xác định root cause.
- **Không xem truststore là nơi chứa identity private key**; phân biệt vai trò của từng phía.

## 18. Bài thực hành tự kiểm tra

### 18.1. Phân biệt chain trust và SAN

Tình huống: CA nội bộ đã được JVM tin; leaf có SAN api.example.internal; người dùng kết nối https://shop.example.internal.

Kết luận mong đợi: chain có thể hợp lệ nhưng hostname verification vẫn thất bại. Cách sửa là dùng URL đúng hoặc cấp certificate bao phủ shop.example.internal, không cần hạ TLS.

### 18.2. Phân biệt SNI và Host

Tình huống: client kết nối đến IP của một Connector có hai SSLHostConfig nhưng không gửi SNI; HTTP Host header sau handshake là app.example.internal.

Kết luận: certificate có thể được chọn từ SSLHostConfig mặc định trước khi nhận HTTP Host. Muốn kiểm tra backend, dùng hostname trong URL và curl --resolve hoặc gửi SNI phù hợp trong OpenSSL s_client.

### 18.3. Phân biệt proxy và Tomcat

Tình huống: browser thấy certificate của Nginx hợp lệ và nhận HTTP 502; Tomcat dùng HTTPS upstream có certificate CA nội bộ.

Kết luận: kiểm tra TLS giữa Nginx và Tomcat, proxy CA trust và SNI upstream. Không thể suy ra Tomcat certificate hợp lệ chỉ vì certificate của Nginx được browser tin.

### 18.4. Phân biệt mTLS trust với server trust

Tình huống: client tin server, nhưng Tomcat bật certificateVerification=required và không tin CA cấp client certificate.

Kết luận: client có thể xác thực server thành công nhưng server vẫn từ chối client certificate. Cần sửa truststore phía Tomcat dùng cho mTLS hoặc cấp lại client certificate đúng chính sách, không tắt server hostname verification.

## 19. Kết luận

Chẩn đoán TLS hiệu quả bắt đầu bằng việc xác định chính xác **bên đang xác minh ai, trên đoạn kết nối nào và lỗi xảy ra trước hay sau HTTP**. TCP timeout, TLS alert, PKIX path building failure, hostname mismatch và HTTP 502 thuộc các nhóm nguyên nhân khác nhau, dù tất cả đều có thể làm người dùng thấy “không vào được website”.

Đối với Tomcat, phải đọc SSLHostConfig, certificate/keystore alias và TLS implementation cùng với SNI. Đối với Java client, phải đọc đúng truststore và SSLContext mà tiến trình thực sự dùng. Đối với proxy, phải phân biệt TLS public và TLS upstream. Với mTLS, cả hai chiều đều có identity, keystore và trust policy riêng.

Điểm quan trọng nhất trong khắc phục sự cố là **giữ nguyên xác thực TLS**, thu bằng chứng bằng OpenSSL/curl/keytool/JSSE debug, thay đúng thành phần lỗi, rồi xác minh lại bằng hostname, CA và client thật.

## 20. Tài liệu tham khảo

- Apache Tomcat 10.1 - SSL/TLS Configuration How-To: https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html
- Apache Tomcat 10.1 - HTTP Connector Configuration, SSL Support: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 - The Host Container: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 - Remote IP Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Oracle Java 21 - Java Secure Socket Extension (JSSE) Reference Guide: https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html
- Oracle Java 21 - keytool command: https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html
- OpenSSL - s_client manual: https://docs.openssl.org/master/man1/openssl-s_client/
- OpenSSL - x509 manual: https://docs.openssl.org/master/man1/openssl-x509/
- curl manual: https://curl.se/docs/manpage.html
- RFC 8446 - The Transport Layer Security (TLS) Protocol Version 1.3: https://www.rfc-editor.org/rfc/rfc8446
- RFC 6066 - TLS Extensions, Server Name Indication: https://www.rfc-editor.org/rfc/rfc6066
- RFC 9525 - Service Identity in TLS: https://www.rfc-editor.org/rfc/rfc9525
