# SSLHostConfig, certificate và cấu hình Connector bảo mật

Để một ứng dụng Java web phục vụ HTTPS trực tiếp bằng Apache Tomcat, bạn cần cấu hình **Connector nhận kết nối TLS**, **SSLHostConfig xác định chính sách TLS** và **Certificate cung cấp chứng thư cùng khóa riêng**. Chỉ bật một cổng 8443 hoặc đặt `scheme="https"` không đủ để biến một HTTP Connector thành HTTPS Connector.

Trong production, cấu hình đúng không chỉ là "trình duyệt hiện ổ khóa". Bạn phải kiểm tra tính hợp lệ của chứng thư, tên miền trong SAN, certificate chain, thuật toán và giao thức TLS, quản lý secret, phân quyền private key, cơ chế chuyển traffic và lịch gia hạn chứng thư. Bài này hướng dẫn cách hiểu từng lớp, viết cấu hình Tomcat có thể kiểm tra được và xử lý lỗi phổ biến.

## 1. TLS được thực hiện ở lớp nào của Tomcat?

Với kết nối HTTPS trực tiếp, client bắt tay TLS với **Connector**, sau đó Tomcat mới xử lý HTTP request và chuyển vào Engine → Host → Context → Servlet.

~~~mermaid
sequenceDiagram
    participant B as Browser / API Client
    participant C as HTTPS Connector
    participant S as SSLHostConfig / Certificate
    participant E as Engine / Host / Context
    participant A as Servlet

    B->>C: TCP connection tới cổng HTTPS
    B->>C: TLS ClientHello, có thể kèm SNI/ALPN
    C->>S: Chọn cấu hình TLS và chứng thư phù hợp
    S-->>C: Certificate, key, TLS policy
    C-->>B: TLS handshake và chứng minh sở hữu private key
    Note over B,C: Kênh TLS được thiết lập
    B->>C: HTTP request qua TLS
    C->>E: CoyoteAdapter / Mapper định tuyến
    E->>A: Filter chain và Servlet xử lý
    A-->>C: HTTP response
    C-->>B: Response được mã hóa qua TLS
~~~

Ba thực thể dễ bị nhầm:

| Thành phần | Phạm vi | Trách nhiệm |
|---|---|---|
| `Connector` | Endpoint mạng của một Service | Bind IP/port, tiếp nhận TCP, giải mã TLS, xử lý HTTP/1.1 hoặc HTTP/2 |
| `SSLHostConfig` | Một cấu hình TLS bên trong HTTPS Connector | Chọn hostname qua SNI, protocol, cipher policy, client certificate verification |
| `Certificate` | Chứng thư/khóa của một SSLHostConfig | Cung cấp certificate chain và private key, có thể dùng keystore hoặc PEM |
| Catalina `Host` | Virtual host của Engine | Chọn ứng dụng theo HTTP `Host` hoặc `:authority` sau handshake |

**SSLHostConfig không phải Catalina Host.** Chúng phục vụ hai giai đoạn khác nhau: chọn TLS configuration trong handshake và chọn web application khi HTTP đã được đọc.

## 2. Chứng thư TLS, private key và certificate chain

Một endpoint HTTPS thường cần:

- **Server certificate:** chứng thư chứa public key và danh tính của server, chủ yếu được kiểm tra qua Subject Alternative Name (SAN).
- **Private key:** khóa bí mật tương ứng với public key, dùng để chứng minh server sở hữu cặp khóa trong handshake TLS.
- **Intermediate certificate(s):** những chứng thư trung gian giúp client xây dựng chuỗi tin cậy đến root CA đã tin tưởng.
- **Trust anchors phía client:** root CA/trust store mà browser hoặc HTTP client dùng để xác minh server.
- **Policy TLS:** phiên bản TLS, các bộ mã và thuật toán được JDK/TLS provider cho phép.

Server thường gửi chứng thư máy chủ và các intermediate cần thiết, nhưng không cần gửi root CA phổ biến mà client đã có trong trust store. Chứng thư self-signed dùng trong lab sẽ không được client mặc định tin tưởng nếu chưa thêm CA tương ứng.

**Tên miền phải nằm trong SAN** của chứng thư và phải khớp hostname mà client truy cập. Chỉ có Common Name (CN) không phải nền tảng đáng tin cậy cho kiểm tra hostname hiện đại.

Ví dụ truy cập `https://api.example.com` thì certificate cần chứa `DNS:api.example.com` hoặc một SAN wildcard phù hợp với quy tắc kiểm tra tên. Certificate cho `shop.example.com` không tự hợp lệ cho `api.example.com`.

### Private key phải được bảo vệ

- Không commit private key, keystore password hoặc PEM key vào Git.
- Hạn chế quyền đọc theo tài khoản Tomcat; tài khoản khác không cần truy cập thì không được cấp.
- Không dùng cùng một private key cho mọi môi trường nếu không có quy trình và lý do kiểm soát rủi ro rõ ràng.
- Có chiến lược xoay vòng, thu hồi và phản ứng khi nghi ngờ key bị lộ.
- Không ghi giá trị key hoặc password vào log, bản dump chẩn đoán hoặc tài liệu chia sẻ.

## 3. Một HTTPS Connector tối thiểu có những thành phần nào?

Ví dụ minh họa cho NIO Connector trên các nhánh Tomcat hỗ trợ cấu trúc `SSLHostConfig` / `Certificate`:

~~~xml
<Service name="Catalina">
    <Connector
        address="0.0.0.0"
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true"
        scheme="https"
        secure="true"
        connectionTimeout="20000">

        <SSLHostConfig
            hostName="_default_"
            protocols="TLSv1.2,TLSv1.3">

            <Certificate
                certificateKeystoreFile="conf/tls/server.p12"
                certificateKeystoreType="PKCS12"
                certificateKeystorePassword="REPLACE_WITH_SECURE_VALUE"
                certificateKeyAlias="tomcat"
                type="RSA" />

        </SSLHostConfig>
    </Connector>

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
~~~

Đây là ví dụ **giải thích cấu trúc**, không phải đoạn `server.xml` để copy nguyên vào production. `REPLACE_WITH_SECURE_VALUE` là placeholder cố ý: nếu chưa cung cấp mật khẩu thật qua cơ chế quản lý secret đáng tin cậy, Connector sẽ không thể mở keystore. Ví dụ dùng RSA certificate nên khai báo `type="RSA"`; nếu certificate là EC/ECDSA cần chọn kiểu phù hợp.

Những thuộc tính quan trọng:

| Thuộc tính | Nơi cấu hình | Ý nghĩa |
|---|---|---|
| `port` | Connector | Cổng chờ kết nối, ví dụ 8443 hoặc 443 |
| `address` | Connector | Interface mà Connector lắng nghe; dùng IP cụ thể nếu không muốn mở trên mọi interface |
| `protocol` | Connector | Implementation HTTP endpoint, ví dụ `Http11NioProtocol` |
| `SSLEnabled` | Connector | Cho phép sử dụng SSL/TLS trên Connector |
| `scheme` | Connector | Scheme mà ứng dụng nhìn thấy cho request |
| `secure` | Connector | Trạng thái security của request theo Servlet API |
| `defaultSSLHostConfigName` | Connector | Tên SSLHostConfig dùng mặc định khi không có cấu hình SNI khớp |
| `hostName` | SSLHostConfig | Tên cấu hình TLS dùng để chọn qua SNI |
| `protocols` | SSLHostConfig | Danh sách TLS protocol cho phép theo phiên bản và provider |
| `certificateKeystoreFile` | Certificate | Đường dẫn keystore chứa private key và certificate chain |
| `certificateKeystorePassword` | Certificate | Mật khẩu mở keystore, cần đưa vào theo cách bảo mật |
| `certificateKeyAlias` | Certificate | Alias của mục private key/certificate cần sử dụng |
| `type` | Certificate | Kiểu certificate như RSA hoặc EC, liên quan thuật toán khóa |

Trong `server.xml` thực tế đã có Service và Engine. Không thêm Service/Engine thứ hai chỉ để chép ví dụ. Hãy đặt Connector đúng trong Service được dùng. Trước khi triển khai, kiểm tra thuộc tính hợp lệ của đúng phiên bản Tomcat và TLS provider đang chạy.

## 4. SSLHostConfig và Certificate không thể thay thế nhau

Một `SSLHostConfig` có thể quản lý nhiều Certificate dành cho các loại khóa được hỗ trợ; hệ thống TLS sẽ chọn certificate phù hợp với khả năng của client và chính sách đang áp dụng.

Ví dụ ý tưởng:

~~~xml
<SSLHostConfig
    hostName="_default_"
    protocols="TLSv1.2,TLSv1.3">

    <Certificate
        certificateKeystoreFile="conf/tls/server-rsa.p12"
        certificateKeystoreType="PKCS12"
        certificateKeystorePassword="RSA_KEYSTORE_SECRET"
        type="RSA" />

    <Certificate
        certificateKeystoreFile="conf/tls/server-ec.p12"
        certificateKeystoreType="PKCS12"
        certificateKeystorePassword="EC_KEYSTORE_SECRET"
        type="EC" />
</SSLHostConfig>
~~~

Ví dụ minh họa khả năng phục vụ RSA và EC; các keystore phải chứa certificate/key phù hợp. Hỗ trợ cách chọn certificate và thuộc tính password/alias cần được kiểm tra với Tomcat, TLS implementation và key store cụ thể. Không tạo nhiều Certificate cùng kiểu trong một SSLHostConfig rồi mong Tomcat tự chọn đúng tùy ý.

Không nên nhầm **certificate type** với **TLS protocol**. RSA/EC mô tả loại khóa/chứng thư, còn TLSv1.2/TLSv1.3 mô tả giao thức bắt tay và bảo vệ kênh.

## 5. PKCS12 keystore: cách đóng gói khóa và chứng thư

`PKCS12` (`.p12`, `.pfx`) là định dạng phổ biến chứa private key, certificate và chain trong một file có mật khẩu.

Một chuỗi công việc thường là:

1. Tạo cặp khóa và CSR có SAN phù hợp.
2. Gửi CSR tới CA theo quy trình chứng thực.
3. Nhận certificate và intermediate chain.
4. Kết hợp key + certificate + chain thành file PKCS12 nếu cần.
5. Đặt file ở vị trí Tomcat có quyền đọc.
6. Cấu hình `Certificate` trỏ tới file và alias chính xác.
7. Chạy configtest, khởi động, kiểm tra handshake và certificate chain từ client.

### Ví dụ tạo keystore tự ký cho lab

Đoạn dưới chỉ phù hợp cho môi trường học tập hoặc thử nghiệm, **không dùng chứng thư tự ký này làm chứng thư công khai cho production**:

~~~bash
keytool -genkeypair \
  -alias tomcat \
  -keyalg RSA \
  -keysize 3072 \
  -validity 30 \
  -storetype PKCS12 \
  -keystore dev-local.p12 \
  -dname "CN=dev.local" \
  -ext "SAN=dns:dev.local"
~~~

`keytool` yêu cầu nhập password theo tương tác. Không đưa password trực tiếp vào script hoặc command line dùng chung vì có thể bị lưu trong shell history hoặc hệ thống giám sát process.

Kiểm tra nội dung:

~~~bash
keytool -list -v \
  -storetype PKCS12 \
  -keystore dev-local.p12
~~~

Xác nhận trong output: alias, loại entry là private key entry, ngày hết hạn, SAN và certificate chain. Nếu tên alias trong cấu hình không tồn tại trong keystore, Connector có thể không khởi tạo.

### Đưa certificate CA cấp vào PKCS12

Giả sử đã có `server.key`, `server.crt` và `intermediates.pem`:

~~~bash
openssl pkcs12 -export \
  -inkey server.key \
  -in server.crt \
  -certfile intermediates.pem \
  -name tomcat \
  -out server.p12
~~~

OpenSSL sẽ yêu cầu password cho PKCS12 và có thể yêu cầu passphrase của private key đầu vào. Hãy kiểm tra số certificate được đóng gói và chain sau khi export; không nhầm intermediate chain với root certificate hoặc với chứng thư của một hostname khác.

## 6. Cấu hình PEM: file certificate và private key riêng

Thay vì PKCS12, các phiên bản Tomcat hiện đại có thể cấu hình certificate và key ở dạng PEM qua các thuộc tính Certificate.

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true">

    <SSLHostConfig
        hostName="_default_"
        protocols="TLSv1.2,TLSv1.3">

        <Certificate
            certificateFile="conf/tls/server.crt"
            certificateKeyFile="conf/tls/server.key"
            certificateChainFile="conf/tls/intermediates.pem"
            type="RSA" />

    </SSLHostConfig>
</Connector>
~~~

Ở đây:

- `certificateFile`: server certificate.
- `certificateKeyFile`: private key tương ứng.
- `certificateChainFile`: intermediate certificate chain phù hợp.
- `type`: thuật toán khóa của certificate, ví dụ RSA.

Một private key PEM không mã hóa phải được bảo vệ đặc biệt nghiêm ngặt ở filesystem. Nếu sử dụng encrypted private key, cần thiết lập passphrase theo các thuộc tính được hỗ trợ và cơ chế secret phù hợp với TLS provider/Tomcat đang chạy.

**Không cấu hình đồng thời các thuộc tính keystore và PEM trong cùng một Certificate** khi không hiểu quy tắc hỗ trợ của phiên bản. Chọn một định dạng chính và kiểm tra việc server thực sự xuất trình đúng chain.

## 7. SNI: nhiều tên miền chia sẻ cùng IP và cổng HTTPS

SNI (*Server Name Indication*) là phần mở rộng TLS mà client có thể gửi trong ClientHello để cho server biết hostname cần kết nối **trước khi gửi HTTP request**. Tomcat dùng SNI để lựa chọn `SSLHostConfig` thích hợp.

Giả sử cùng một HTTPS Connector phục vụ `shop.example.com` và `api.example.com`:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    defaultSSLHostConfigName="shop.example.com">

    <SSLHostConfig
        hostName="shop.example.com"
        protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/shop.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="SHOP_KEYSTORE_SECRET"
            type="RSA" />
    </SSLHostConfig>

    <SSLHostConfig
        hostName="api.example.com"
        protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/api.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="API_KEYSTORE_SECRET"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Các password ở trên là placeholder, không được dùng như giá trị production. Mỗi keystore cần chứng thư có SAN phù hợp với hostname tương ứng.

**Vì sao phải cấu hình defaultSSLHostConfigName?** Nếu client không gửi SNI hoặc gửi tên chưa khớp SSLHostConfig nào, Tomcat cần một TLS configuration mặc định để xử lý handshake theo thiết kế. Không nên coi fallback này là cơ chế cho phép mọi hostname không biết trước truy cập ứng dụng nhạy cảm.

### SNI và HTTP Host khác nhau thế nào?

| Thời điểm | Tín hiệu | Dùng để |
|---|---|---|
| TLS handshake | SNI trong ClientHello | Chọn SSLHostConfig/certificate |
| Sau khi TLS được thiết lập | HTTP/1.1 `Host` hoặc HTTP/2 `:authority` | Chọn Catalina Host, Context và Servlet |
| Trên reverse proxy | Host/SNI proxy nhận và Host backend chuyển tới | Quyết định certificate ở biên và virtual host trong Tomcat |

Nếu SNI là `shop.example.com` nhưng HTTP Host là `api.example.com`, certificate ở handshake không bảo đảm route HTTP sẽ vào Host shop. Proxy và ứng dụng cần giới hạn hostname, kiểm tra chính sách domain và không tin Host header tùy ý để tạo link tuyệt đối nhạy cảm.

## 8. TLS protocol, cipher và provider

Các phiên bản TLS không có mức bảo mật ngang nhau. Với triển khai mới trên JDK/Tomcat hỗ trợ, nên ưu tiên **TLS 1.3** và giữ **TLS 1.2** khi cần tương thích client hợp lệ. TLS 1.0/1.1 đã lỗi thời và thường cần bị vô hiệu hóa theo chính sách bảo mật hiện hành.

Ví dụ thuộc tính SSLHostConfig:

~~~xml
<SSLHostConfig
    hostName="_default_"
    protocols="TLSv1.2,TLSv1.3">
    <!-- Certificate được khai báo tại đây -->
</SSLHostConfig>
~~~

Hiệu lực thực tế còn phụ thuộc:

- Phiên bản Tomcat.
- Phiên bản JDK và chính sách security của Java.
- TLS provider được sử dụng, ví dụ JSSE hoặc tích hợp OpenSSL khi có thành phần phù hợp.
- Cipher suites và thuật toán key/certificate được hỗ trợ.
- Hệ điều hành và thư viện native nếu runtime sử dụng.

Không chỉ nhìn cấu hình XML rồi kết luận TLS 1.3 chắc chắn đang hoạt động. Phải thử handshake thực tế, kiểm tra negotiated protocol và log khởi động.

### Cẩn trọng với danh sách cipher

Thuộc tính cấu hình cipher suites có thể sử dụng cú pháp/tên khác nhau giữa JSSE và OpenSSL. Một cấu hình cipher copy từ blog cũ có thể bị bỏ qua, không tương thích hoặc làm nhiều client không kết nối được.

Trước khi tự đặt cipher allowlist, kiểm tra mặc định của JDK/Tomcat đang dùng và yêu cầu chính sách tổ chức. Nếu cần giới hạn, kiểm thử với cả client hiện đại và client còn được hỗ trợ; xác nhận TLS 1.2, TLS 1.3 và certificate key type phù hợp. Không bật lại thuật toán yếu chỉ để một client lỗi thời hoạt động mà không đánh giá rủi ro.

## 9. TLS provider: JSSE và khả năng dùng OpenSSL

Tomcat có thể thực hiện TLS qua **JSSE** của Java hoặc qua implementation hỗ trợ **OpenSSL** khi các điều kiện thư viện và phiên bản đáp ứng. Điều này liên quan đến backend mật mã, phiên bản protocol, cipher, chứng thư và các tính năng như ALPN.

Đừng nhầm khái niệm **Tomcat Native/OpenSSL TLS support** với **APR/native Connector cũ**. Việc dùng OpenSSL cho TLS không có nghĩa ứng dụng đang chạy một Connector APR độc lập.

Quy trình lựa chọn:

1. Xác nhận Tomcat và JDK được hỗ trợ.
2. Bắt đầu với cấu hình TLS đơn giản trên Connector NIO.
3. Kiểm tra TLS implementation thực tế từ startup log và cấu hình.
4. Chỉ chuyển provider khi có yêu cầu tính năng, tương thích hoặc benchmark rõ ràng.
5. Test certificate loading, ALPN, cipher, client cert và khả năng xoay chứng thư sau thay đổi.

Không dựa vào giả định rằng OpenSSL luôn nhanh hơn JSSE trong mọi workload.

## 10. HTTP/2 trên HTTPS: ALPN và UpgradeProtocol

HTTP/2 là giao thức ứng dụng; bật `SSLEnabled=true` **không tự động bật HTTP/2**. Với HTTPS, HTTP/2 thường được client và server thương lượng qua **ALPN** trong TLS handshake.

Ví dụ:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true">

    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />

    <SSLHostConfig
        hostName="_default_"
        protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Cần kiểm tra JDK/TLS provider có hỗ trợ ALPN theo yêu cầu của phiên bản Tomcat. Nếu client thương lượng `h2`, HTTP/2 được sử dụng; nếu chỉ thương lượng `http/1.1`, client vẫn có thể kết nối nhưng không dùng HTTP/2.

Nếu TLS kết thúc tại reverse proxy, client có thể dùng HTTP/2 tới proxy, còn proxy chuyển request bằng HTTP/1.1 tới Tomcat. Đây là mô hình bình thường, không bắt buộc backend Tomcat phải hỗ trợ HTTP/2.

## 11. Mutual TLS (mTLS): yêu cầu client certificate

HTTPS thông thường giúp client xác minh server certificate. **mTLS** bổ sung bước server yêu cầu và xác minh **client certificate**.

Một cấu hình mTLS minh họa:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true">

    <SSLHostConfig
        hostName="_default_"
        protocols="TLSv1.2,TLSv1.3"
        certificateVerification="required"
        truststoreFile="conf/tls/client-truststore.p12"
        truststoreType="PKCS12"
        truststorePassword="CLIENT_TRUSTSTORE_SECRET">

        <Certificate
            certificateKeystoreFile="conf/tls/server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="SERVER_KEYSTORE_SECRET"
            type="RSA" />

    </SSLHostConfig>
</Connector>
~~~

Đây là mẫu mô tả cách kết hợp server certificate với truststore dùng để xác minh client certificate; mọi giá trị secret đều cần được cung cấp an toàn. Trên các bản Tomcat khác nhau, tên thuộc tính và cơ chế certificate verification có thể thay đổi, cần kiểm tra tài liệu đúng phiên bản.

Phân biệt:

- **Server keystore/private key:** Tomcat dùng để chứng minh danh tính server.
- **Server truststore trong mTLS:** Tomcat dùng để quyết định CA nào được tin tưởng khi xác minh client certificate.
- **Client truststore:** browser/client dùng để xác minh certificate của Tomcat.

mTLS chỉ là xác thực ở tầng TLS. Ứng dụng vẫn cần gắn danh tính certificate với quyền nghiệp vụ, tenant hoặc service account; không coi "có certificate CA tin cậy" là quyền truy cập mọi API.

Nếu cần đọc certificate của client trong Servlet, Jakarta Servlet có request attribute theo đặc tả như `jakarta.servlet.request.X509Certificate`. Việc attribute có sẵn còn tùy TLS termination, Connector và cách cấu hình; với proxy mTLS, cần phương án chuyển danh tính đã xác thực được kiểm soát và tuyệt đối không tin header client tự đặt.

## 12. TLS kết thúc tại Tomcat hay reverse proxy?

Không phải mọi triển khai cần Tomcat trực tiếp quản lý public certificate.

### Phương án A — TLS termination tại Tomcat

~~~text
Browser -- HTTPS --> Tomcat HTTPS Connector --> Servlet
                  SSLHostConfig / Certificate
~~~

Ưu điểm: Tomcat trực tiếp nắm thông tin TLS connection và client cert nếu cấu hình; ít hop hơn. Đổi lại, mọi instance HTTPS phải quản lý chứng thư, private key, ciphers và gia hạn phù hợp.

### Phương án B — TLS termination tại reverse proxy

~~~text
Browser -- HTTPS --> Load balancer / Nginx / Apache HTTP Server
                            |
                            | HTTP nội bộ hoặc HTTPS re-encryption
                            v
                        Tomcat Connector
                            |
                            v
                          Servlet
~~~

Ưu điểm: thống nhất certificate, TLS policy, routing và quan sát ở lớp biên. Client có thể dùng HTTP/2 tới proxy nhưng HTTP/1.1 tới Tomcat. Nhược điểm: Tomcat không tự biết client dùng HTTPS nếu proxy không truyền thông tin đáng tin cậy.

Khi proxy và Tomcat truyền HTTP nội bộ:

- Giới hạn Connector backend vào loopback/private interface.
- Firewall chỉ cho phép reverse proxy kết nối.
- Proxy phải ghi đè hoặc kiểm soát các header chuyển tiếp như `X-Forwarded-For`, `X-Forwarded-Proto`.
- Cấu hình `RemoteIpValve` với danh sách proxy tin cậy nếu ứng dụng cần client IP/scheme thực.
- Kiểm tra `request.isSecure()`, redirect URL và cookie Secure.
- Nếu mạng backend không được tin cậy hoặc có yêu cầu tuân thủ, dùng HTTPS re-encryption/mTLS tới Tomcat.

### Ví dụ Connector backend chỉ dùng loopback

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
~~~

Đoạn này **không** phải HTTPS Connector; nó chỉ nên tiếp nhận HTTP từ proxy đáng tin cậy cùng host. Nếu proxy ở máy riêng, sử dụng private IP và ACL/firewall phù hợp.

Không khai báo `scheme="https"` hay `secure="true"` cho mọi request nội bộ một cách máy móc nếu Connector còn được truy cập qua các đường không mã hóa không đáng tin cậy. Cần một mô hình nguồn traffic rõ ràng.

## 13. Redirect HTTP sang HTTPS và HSTS

Một site có thể mở HTTP port 80 hoặc 8080 chỉ để chuyển hướng sang HTTPS. Trong Tomcat, thuộc tính `redirectPort` của HTTP Connector giúp các tình huống *security constraint* yêu cầu vận chuyển bảo mật chuyển sang cổng HTTPS, **không có nghĩa Tomcat tự redirect toàn bộ URL HTTP**.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    redirectPort="8443" />
~~~

Nếu muốn redirect mọi request HTTP, thường cấu hình chính sách tại reverse proxy hoặc ứng dụng/security framework và kiểm thử cả host, query string, status code và các phương thức HTTP. Tránh open redirect dựa vào Host header không được kiểm tra.

**HSTS (HTTP Strict Transport Security)** là header từ HTTPS response yêu cầu browser ưu tiên HTTPS cho hostname trong thời gian được chỉ định.

Ví dụ:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

Chỉ dùng `includeSubDomains` khi tất cả subdomain liên quan thực sự hỗ trợ HTTPS với certificate hợp lệ. Không bật `preload` nếu chưa đáp ứng điều kiện vận hành dài hạn. HSTS không sửa được TLS certificate sai hoặc backend HTTP bị mở công khai.

Tomcat có thể thêm các header bảo mật qua Filter hoặc ứng dụng, nhưng cấu hình HSTS cũng có thể nằm ở reverse proxy. Hãy đặt tại đúng lớp đang tạo response HTTPS và tránh chính sách mâu thuẫn.

## 14. Secret management và file permission

Các ví dụ cấu hình ở trên sử dụng placeholder thay vì mật khẩu thật. Với môi trường production, phải chọn cơ chế cung cấp secret được hỗ trợ và kiểm soát:

- Secret manager hoặc nguồn cấu hình bảo mật, kết hợp phân quyền theo instance.
- Property substitution của Tomcat nếu đã cấu hình PropertySource đáng tin cậy.
- Cơ chế JDK/provider hoặc platform service chuyên quản lý chứng thư khi được hỗ trợ.
- Chính sách rotation và audit rõ ràng.

**Không giả định Tomcat tự hiểu biến môi trường trực tiếp chỉ vì XML có một placeholder.** Cơ chế thay thế property cần được cấu hình và xác minh; đường truyền, file config và process arguments cũng có thể làm lộ secret nếu triển khai thiếu cẩn trọng.

Quyền file tham khảo:

| Tài nguyên | Ai nên được đọc? | Ai nên được ghi? |
|---|---|---|
| Private key / PKCS12 | Tài khoản Tomcat và nhóm quản trị cần thiết | Chỉ quy trình cấp/rotate certificate được ủy quyền |
| Public certificate/chain | Có thể công khai theo bản chất certificate | Chỉ quy trình phát hành |
| `server.xml` và secret source | Tài khoản quản trị, Tomcat nếu cần | Nhóm vận hành có phân quyền |
| Truststore mTLS | Tài khoản Tomcat và người quản lý CA được phép | Quy trình cập nhật truststore |
| Log TLS/startup | Hệ thống observability được cấp quyền | Tomcat và agent liên quan |

Không dùng quyền `777` hoặc cho toàn bộ người dùng trên server đọc private key. Cần bảo vệ backup của key/keystore tương đương bản gốc. Nếu nghi ngờ private key đã lộ, đổi file password không đủ; cần xoay cặp khóa và certificate tương ứng.

## 15. Kiểm tra chứng thư và thời hạn trước khi triển khai

Với certificate PEM:

~~~bash
openssl x509 \
  -in server.crt \
  -noout \
  -subject \
  -issuer \
  -dates \
  -ext subjectAltName
~~~

Kiểm tra:

- SAN có hostname thật mà client truy cập hay không.
- `notBefore` và `notAfter` đã hợp lệ theo thời gian máy chủ/client chưa.
- Issuer và intermediate chain có đúng không.
- Key type và thuật toán chữ ký phù hợp chính sách.
- Certificate mới có khớp với private key được cài đặt không.

Với PKCS12:

~~~bash
keytool -list -v \
  -storetype PKCS12 \
  -keystore server.p12
~~~

Nếu file có nhiều alias, kiểm tra alias mà `certificateKeyAlias` sẽ chọn và chain của đúng alias. Không đọc một alias khác rồi kết luận cấu hình TLS hợp lệ.

Chứng thư có thể chưa hết hạn nhưng vẫn bị client từ chối do sai SAN, thiếu intermediate, CA chưa tin cậy, certificate bị thu hồi hoặc chính sách client. Đừng chỉ nhìn `notAfter`.

## 16. Kiểm tra Connector bằng configtest, OpenSSL và curl

### Bước 1 — Kiểm tra cấu hình Tomcat

Linux:

~~~bash
$CATALINA_HOME/bin/catalina.sh configtest
~~~

Windows:

~~~powershell
& "$env:CATALINA_HOME\bin\catalina.bat" configtest
~~~

`configtest` phát hiện được một số lỗi parse/cấu hình, nhưng không thay thế việc khởi động Connector và thử handshake thực tế. Ví dụ quyền file keystore, private key sai hoặc port bị chiếm có thể chỉ bộc lộ rõ khi Connector được khởi tạo.

### Bước 2 — Kiểm tra cổng nghe

Linux:

~~~bash
ss -ltnp
~~~

Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Kiểm tra process đúng instance Tomcat đang bind đúng IP và port dự kiến. Nếu cổng 8443 không mở, đọc startup logs trước khi sửa client.

### Bước 3 — Thử handshake TLS và SNI

~~~bash
openssl s_client \
  -connect shop.example.com:8443 \
  -servername shop.example.com \
  -showcerts \
  -alpn h2,http/1.1
~~~

Quan sát chain được server gửi, kết quả xác minh chứng thư, negotiated TLS protocol, cipher và ALPN. Nếu client không tin CA nội bộ, cung cấp CA chain đúng qua cơ chế trust phù hợp; không mặc định bỏ kiểm tra certificate.

Thử riêng TLS 1.2 hoặc 1.3 nếu client/OpenSSL hỗ trợ:

~~~bash
openssl s_client \
  -connect shop.example.com:8443 \
  -servername shop.example.com \
  -tls1_2
~~~

~~~bash
openssl s_client \
  -connect shop.example.com:8443 \
  -servername shop.example.com \
  -tls1_3
~~~

Nếu TLS 1.3 không thành công, kiểm tra cả JDK/TLS provider, chính sách protocol, cipher và khả năng của client thay vì cho rằng certificate bị lỗi.

### Bước 4 — Kiểm tra HTTP và hostname

~~~bash
curl -v https://shop.example.com:8443/health
~~~

Kiểm tra trước DNS hoặc thử endpoint staging qua IP cụ thể mà vẫn giữ SNI và HTTP Host:

~~~bash
curl -v \
  --resolve shop.example.com:8443:192.0.2.10 \
  https://shop.example.com:8443/health
~~~

`192.0.2.10` là địa chỉ tài liệu mẫu, phải thay bằng IP lab thực tế. `--resolve` hữu ích để kiểm tra node mới chưa đổi DNS mà vẫn dùng đúng hostname cho xác minh certificate.

Nếu dùng CA nội bộ có thể cung cấp CA chứng thực bằng `--cacert`. **Không sử dụng `-k`/`--insecure` làm bằng chứng HTTPS production đã cấu hình đúng**, vì tùy chọn đó bỏ qua các kiểm tra chứng thư quan trọng.

## 17. Cách kiểm chứng SNI đa domain

Với Connector có hai SSLHostConfig `shop.example.com` và `api.example.com`, hãy thực hiện **hai** kết nối có SNI khác nhau:

~~~bash
openssl s_client \
  -connect 192.0.2.10:8443 \
  -servername shop.example.com \
  -showcerts
~~~

~~~bash
openssl s_client \
  -connect 192.0.2.10:8443 \
  -servername api.example.com \
  -showcerts
~~~

So sánh certificate SAN và issuer được trả về. Kết quả mong muốn là mỗi hostname nhận đúng certificate theo cấu hình. Sau đó thử cả HTTP Host/virtual host mapping bằng curl `--resolve` cho từng domain.

Nếu cả hai kết nối trả cùng certificate, kiểm tra:

1. Client có thực sự gửi SNI không?
2. `hostName` của từng SSLHostConfig có đúng không?
3. `defaultSSLHostConfigName` có trỏ tới cấu hình tồn tại không?
4. Các file keystore của hai Host có đang chứa nhầm cùng certificate không?
5. Có reverse proxy ở trước đang terminate TLS thay Tomcat không?

Đừng chỉ dùng request theo IP để kiểm tra SNI, vì request theo IP có thể không chọn đúng SSLHostConfig của hostname.

## 18. Gia hạn và xoay chứng thư trong production

Certificate có thời hạn và phải được thay trước ngày hết hạn. Rotation cần là quy trình lặp lại được:

1. Theo dõi ngày `notAfter` của certificate thực tế được client nhìn thấy; cảnh báo trước hạn theo chính sách tổ chức.
2. Xin cấp/renew certificate có SAN đúng; cân nhắc tạo private key mới theo chính sách bảo mật.
3. Kiểm tra certificate, intermediate chain, keystore alias và quyền file.
4. Chuẩn bị file mới ở staging hoặc secret store; không ghi đè key đang dùng dở dang bằng một quá trình copy chưa hoàn tất.
5. Cập nhật cấu hình/keystore theo cơ chế mà phiên bản Tomcat hỗ trợ.
6. Áp dụng thay đổi bằng restart/reload TLS configuration **chỉ nếu** cách đó được xác nhận hỗ trợ và đã được thử nghiệm; nếu không, dùng rolling restart có drain.
7. Thử handshake/SNI/ALPN trên node được cập nhật và xác nhận certificate fingerprint/ngày hết hạn mới.
8. Chuyển traffic dần, giám sát TLS errors/HTTP errors và cập nhật các node còn lại.
9. Thu hồi/xóa key cũ theo chính sách sau khi không còn cần rollback và đã có bước bàn giao an toàn.

Một số phiên bản Tomcat hỗ trợ reload certificate/TLS config qua công cụ/JMX ở mức nhất định. **Không giả định việc thay file `.p12` trên đĩa tự được JVM nhận ngay**; hãy kiểm tra chức năng reload thực tế của đúng bản Tomcat và phương thức vận hành. Rolling restart vẫn là lựa chọn dễ kiểm soát khi cơ chế reload không rõ.

## 19. Hiệu năng TLS và tải của Connector

TLS tiêu thụ CPU cho handshake và mã hóa/giải mã. Tuy nhiên, độ trễ request còn phụ thuộc application code, thread pool, database và mạng.

Những yếu tố cần đo:

- Số lượng TLS handshake mới mỗi giây và tỷ lệ kết nối được tái sử dụng.
- Tỷ lệ TLS 1.2/1.3, negotiated cipher và ALPN.
- CPU, memory, GC, số thread bận và số socket.
- Connection timeout, keep-alive và request latency p95/p99.
- Lỗi handshake, client abort và upstream proxy resets.
- Tải certificate verification nếu bật mTLS.
- Thời điểm nhiều client reconnect sau restart/load balancer event.

Thay `maxThreads`, `maxConnections` hoặc `acceptCount` không trực tiếp sửa certificate lỗi hoặc TLS handshake không tương thích. Trước khi tinh chỉnh cấu hình Connector, tách chi phí handshake khỏi thời gian thực thi Servlet và thời gian chờ database.

Nếu dùng HTTP/2, số stream đồng thời không tương đương số TCP connection; chỉ xem số socket có thể dẫn đến đánh giá sai tải ứng dụng.

## 20. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Tomcat không mở cổng HTTPS | Lỗi XML, port đã dùng, permission hoặc Connector không khởi tạo | Startup logs, `configtest`, cổng lắng nghe |
| `Keystore was tampered with` / sai password | Password, keystore type hoặc file không đúng | PKCS12 type, alias, secret source, quyền file |
| `Cannot recover key` | Private key password/alias không phù hợp | Key entry, alias và cơ chế cung cấp passphrase |
| TLS handshake thất bại | Không có protocol/cipher chung, cert/key không hợp lệ | Protocol/cipher trên client và server, TLS provider |
| Browser báo tên miền không khớp | SAN thiếu hostname hoặc SNI chọn sai certificate | SAN, `SSLHostConfig hostName`, SNI từ client |
| Browser báo thiếu chain | Intermediate certificate chưa cấu hình đúng | Server chain `openssl s_client -showcerts`, CA chain |
| Browser báo certificate expired | Chứng thư đã hết hạn hoặc thời gian hệ thống sai | `notAfter`, cert trên node thật, đồng hồ hệ thống |
| Client không dùng được TLS 1.3 | JDK, TLS provider, client hoặc policy không hỗ trợ | Handshake với `-tls1_3`, version/runtime |
| HTTP/2 không được thương lượng | Thiếu UpgradeProtocol, ALPN hoặc proxy chỉ nói HTTP/1.1 | `curl --http2`, `openssl -alpn`, proxy config |
| mTLS từ chối client hợp lệ | Truststore không chứa CA cần thiết hoặc client không gửi chain | Truststore, client cert, issuer, TLS log |
| `isSecure()` false sau proxy | Tomcat không nhận scheme đúng từ trusted proxy | RemoteIpValve, X-Forwarded-Proto và proxy trust |
| HTTPS redirect loop | Proxy/backend xử lý scheme, Host, redirect khác nhau | Forwarded headers, redirect policy, cookie flags |
| Chỉ một vài node có certificate mới | Rotation chưa đồng bộ hoặc traffic tới node cũ | `--resolve` từng node, serial/fingerprint, rollout |
| TLS hoạt động nhưng Servlet trả 404 | SNI/certificate đúng nhưng Catalina Host/Context mapping sai | HTTP Host, Engine/Host/Alias, app context path |

Khi kiểm tra lỗi TLS, hãy đi từ **TCP → TLS handshake → certificate trust → HTTP routing → Servlet**. Một lỗi xảy ra trước khi handshake hoàn tất không thể sửa bằng servlet mapping hay Filter.

## 21. Kịch bản thực hành kiểm chứng cấu hình bảo mật

Giả sử ứng dụng `/shop` chạy trên Tomcat 10.1 dùng Java 17, thử nghiệm HTTPS trực tiếp ở cổng 8443. Các bước:

1. Tạo certificate lab có SAN `shop.local.test`, private key và keystore PKCS12, bảo đảm alias đúng.
2. Cấu hình NIO Connector với `SSLEnabled=true` và SSLHostConfig trỏ tới keystore.
3. Giới hạn TLS 1.2/1.3 theo khả năng JDK/provider và chính sách lab.
4. Chạy `catalina.sh configtest`, sau đó khởi động và kiểm tra startup log.
5. Kiểm tra socket 8443 đã listen đúng interface.
6. Dùng `openssl s_client -servername shop.local.test` để quan sát certificate, protocol và chain.
7. Cấu hình client tin chứng thư CA lab một cách kiểm soát, dùng curl `--resolve` truy cập `/shop/health`.
8. Thử SNI không khớp và ghi nhận certificate mặc định; không coi đây là yêu cầu phải cấp quyền vào ứng dụng.
9. Thử TLS 1.2 và 1.3 với client hỗ trợ; ghi lại protocol thực tế được negotiated.
10. Thay certificate bằng bản có SAN mới trong staging, áp dụng restart/reload theo cơ chế đã xác minh rồi kiểm tra kết quả.
11. Nếu dùng proxy, chuyển TLS termination tới proxy và kiểm tra scheme, client IP, redirects và Secure cookie.
12. Thử rollback certificate/config cũ đã kiểm thử nếu handshake production không đạt.

Không dùng IP/hostname và key của production trong bài lab; không đưa file private key hoặc keystore password lên kho mã nguồn.

## 22. Checklist cho HTTPS Connector production

- [ ] Đã xác nhận Tomcat/JDK/TLS provider tương thích với phiên bản TLS cần dùng.
- [ ] Connector bật `SSLEnabled` và bind đúng IP/port; firewall chỉ cho phép nguồn cần thiết.
- [ ] Mỗi SSLHostConfig có `hostName` phù hợp; defaultSSLHostConfigName có chủ đích.
- [ ] Certificate/private key khớp nhau; SAN bao phủ hostname thật.
- [ ] Certificate chain có intermediate cần thiết; client xác minh được trust chain.
- [ ] Keystore/PEM file và password được quản lý an toàn; không commit secret.
- [ ] Quyền file private key/keystore tuân thủ nguyên tắc tối thiểu.
- [ ] TLS protocol/cipher được kiểm tra bằng handshake thực tế, không chỉ đọc XML.
- [ ] Nếu cần HTTP/2, đã cấu hình UpgradeProtocol và xác minh ALPN.
- [ ] Nếu cần mTLS, truststore CA và mapping client identity tới quyền được kiểm thử.
- [ ] Nếu dùng reverse proxy, scheme/client IP/Host header chỉ lấy từ proxy tin cậy.
- [ ] HTTP redirect và HSTS được triển khai theo chính sách domain.
- [ ] Certificate expiry có cảnh báo trước hạn; có runbook rotation và rollback.
- [ ] Đã kiểm tra SNI cho mọi tên miền và từng node với curl `--resolve`.
- [ ] Startup logs, TLS errors, CPU và HTTP latency có theo dõi.
- [ ] Chạy configtest, staging handshake test và smoke test trước khi đưa traffic thật.

**Kết luận:** Connector tạo endpoint HTTPS, `SSLHostConfig` xác định chính sách TLS và tên miền trong handshake, còn `Certificate` cung cấp chứng thư/khóa cho endpoint. SNI giúp chọn certificate, nhưng HTTP Host mới dùng để định tuyến ứng dụng ở Catalina. Cấu hình HTTPS an toàn cần đồng thời quản lý khóa, SAN/chain, giao thức, reverse proxy, kiểm thử và gia hạn theo quy trình production; chỉ nhìn thấy URL `https://` chưa đủ để chứng minh cấu hình đúng.

