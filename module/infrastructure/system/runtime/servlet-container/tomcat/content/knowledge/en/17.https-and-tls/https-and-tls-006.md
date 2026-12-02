# SNI và nhiều chứng chỉ trên một điểm lắng nghe

Một máy chủ Apache Tomcat có thể phục vụ nhiều tên miền qua **cùng một địa chỉ IP và một cổng HTTPS**, ví dụ www.example.test, api.example.test và admin.example.test cùng kết nối tới 203.0.113.10:443. Mỗi tên miền có thể cần một chứng chỉ TLS riêng, chính sách protocol/cipher riêng hoặc một web application khác nhau. Công nghệ **Server Name Indication (SNI)** cho phép client gửi tên máy chủ mong muốn ngay trong giai đoạn bắt tay TLS để server lựa chọn cấu hình TLS và chứng chỉ phù hợp **trước khi nhận HTTP request**.

Trong Tomcat, một HTTPS Connector có thể chứa **nhiều SSLHostConfig**, mỗi cấu hình đại diện cho một TLS virtual host. Mỗi SSLHostConfig có một hay nhiều phần tử Certificate để cung cấp chứng chỉ và private key cho các loại thuật toán được hỗ trợ. Đây là cơ chế thiết yếu khi vận hành nhiều website/API dùng chung một điểm lắng nghe.

Tuy nhiên, SNI **không phải** cơ chế chọn web application và **không phải** cơ chế xác thực người dùng. SNI được dùng trong TLS handshake để chọn chứng chỉ; sau khi thiết lập TLS, Tomcat còn có quá trình chọn Host và Context từ tên host trong HTTP request. Hai quá trình phải được cấu hình nhất quán nhưng về bản chất là **độc lập**.

Bài học thuộc chương **HTTPS và TLS** của module RUNTIME_SERVLET_CONTAINER_TOMCAT. Trong bối cảnh học kiến trúc và vận hành Tomcat như servlet container cho ứng dụng Java, từ Connector, vòng đời Servlet, classloader, triển khai WAR, session và JNDI đến logging, giám sát, hiệu năng và xử lý sự cố production, chúng ta sẽ tập trung vào cách SNI hoạt động, cấu hình nhiều chứng chỉ, kiểm chứng kết quả và quản lý an toàn trong production.

## 1. Vì sao một Connector cần nhiều chứng chỉ?

Giả sử một tổ chức có ba dịch vụ:

| Tên miền | Ứng dụng | Yêu cầu chứng chỉ |
|---|---|---|
| www.example.test | Website khách hàng | Chứng chỉ có SAN cho www.example.test |
| api.example.test | REST API | Chứng chỉ có SAN cho api.example.test |
| admin.example.test | Trang quản trị | Chứng chỉ riêng cho admin.example.test |

Các tên miền có thể cùng trỏ DNS đến một reverse proxy hoặc trực tiếp đến một Tomcat instance. Nếu Tomcat nhận HTTPS trực tiếp, nó phải biết chứng chỉ nào cần gửi cho từng kết nối. Trước khi có SNI, trên một IP:port thường phải chọn một chứng chỉ chung, dùng chứng chỉ có nhiều tên SAN/wildcard hoặc dành riêng IP/cổng cho từng chứng chỉ.

SNI giúp Tomcat chọn cấu hình TLS theo tên miền ngay trong ClientHello. Nhờ đó:

- Dùng một Connector HTTPS để phục vụ nhiều hostname.
- Quản lý chứng chỉ và private key theo tên miền.
- Tách một phần cấu hình TLS theo hostname khi có yêu cầu.
- Gia hạn hoặc thay đổi chứng chỉ cho từng hostname với phạm vi rõ ràng.
- Giảm nhu cầu mở một cổng HTTPS riêng cho từng ứng dụng.

SNI **không thay thế DNS**. Client vẫn phải tìm được IP/port đích để mở TCP connection. DNS quyết định client kết nối đến đâu; SNI giúp server trên connection đó biết tên miền TLS mà client muốn.

## 2. TLS handshake: SNI xuất hiện ở bước nào?

Một quy trình truy cập HTTPS đơn giản:

~~~mermaid
sequenceDiagram
    participant C as Browser / HTTP client
    participant T as Tomcat TLS Connector
    participant A as Tomcat Host / Context
    C->>C: Resolve DNS cho api.example.test
    C->>T: TCP connect tới IP:443
    C->>T: TLS ClientHello (SNI=api.example.test)
    T->>T: Tìm SSLHostConfig theo SNI
    T-->>C: TLS handshake, certificate chain thích hợp
    C->>C: Kiểm tra CA, SAN, thời hạn và trust policy
    C-->>T: Hoàn tất TLS handshake
    C->>T: HTTPS GET /orders; Host=api.example.test
    T->>A: Chọn HTTP virtual Host, Context và Servlet
    A-->>C: HTTP response bên trong TLS
~~~

SNI được gửi trong extension của TLS ClientHello (RFC 6066). Với TLS 1.3, phần lớn handshake tiếp theo được bảo vệ bằng mã hóa, nhưng tên SNI thông thường vẫn có thể nhìn thấy trong ClientHello. Những kỹ thuật mới như Encrypted ClientHello (ECH) là chủ đề khác và không nên mặc định rằng một Connector Tomcat đã hỗ trợ ECH chỉ vì nó hỗ trợ SNI.

### 2.1. Điều gì được biết trước và sau handshake?

| Thời điểm | Dữ liệu liên quan | Thành phần sử dụng |
|---|---|---|
| Sau DNS lookup | IP đích và cổng | Client/network |
| TLS ClientHello | SNI, phiên bản TLS, cipher/signature capabilities, ALPN | TLS implementation của Tomcat |
| Trong TLS handshake | Chứng chỉ và bằng chứng sở hữu private key | TLS server và client |
| Sau khi TLS đã thiết lập | HTTP Host hoặc HTTP/2 :authority, URL path, header, cookie | Engine, Host, Context, Servlet |

Tomcat không thể chờ đọc HTTP Host rồi mới chọn chứng chỉ trong một handshake TLS thông thường: client phải xác thực chứng chỉ **trước khi** tin cậy và gửi HTTP request. Đó chính là vấn đề SNI giải quyết.

### 2.2. SNI, HTTP Host và SAN không phải một khái niệm

- **SNI** là hostname mà client gửi trong TLS ClientHello nhằm chọn TLS virtual host.
- **HTTP Host** (hoặc :authority của HTTP/2) là authority của request HTTP sau khi thiết lập TLS, được dùng trong định tuyến HTTP.
- **SAN** (Subject Alternative Name) là danh sách định danh mà chứng chỉ được cấp để xác nhận, do client đối chiếu với tên miền đích.

Ba giá trị thường giống nhau trong một request bình thường nhưng không bắt buộc phải đồng nhất về mặt giao thức. Không được dùng giá trị SNI hoặc Host header tự khai làm bằng chứng người dùng có quyền truy cập một ứng dụng.

## 3. Tomcat phân chia trách nhiệm: Connector, SSLHostConfig, Host

Trong server.xml, những thành phần liên quan:

~~~text
Server
└── Service
    ├── Connector HTTPS :8443
    │   ├── SSLHostConfig hostName="www.example.test"
    │   │   └── Certificate (www)
    │   ├── SSLHostConfig hostName="api.example.test"
    │   │   └── Certificate (api)
    │   └── SSLHostConfig hostName="admin.example.test"
    │       └── Certificate (admin)
    └── Engine
        ├── Host name="www.example.test"
        │   └── Context /
        ├── Host name="api.example.test"
        │   └── Context /api
        └── Host name="admin.example.test"
            └── Context /
~~~

Đây là **sơ đồ trách nhiệm**, không phải bản cấu hình XML hoàn chỉnh. Connector thuộc Service cùng với Engine; mỗi Host/Context có cấu hình triển khai riêng.

### 3.1. Connector: một điểm lắng nghe TCP/TLS

Một Connector HTTPS thường có:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    defaultSSLHostConfigName="www.example.test">
    <!-- SSLHostConfig nằm tại đây -->
</Connector>
~~~

port xác định cổng lắng nghe; SSLEnabled yêu cầu dùng TLS. Thuộc tính scheme="https" và secure="true" giúp cung cấp thông tin scheme/secure phù hợp cho các Servlet khi Connector này thực sự phục vụ HTTPS.

defaultSSLHostConfigName chỉ định cấu hình TLS được sử dụng **khi ClientHello không có SNI hoặc tên SNI không khớp cấu hình nào**. Nếu không khai báo, giá trị mặc định là _default_. Tomcat yêu cầu trong mỗi TLS Connector phải có SSLHostConfig tương ứng với tên default này.

### 3.2. SSLHostConfig: TLS virtual host

Một phần tử SSLHostConfig quy định TLS configuration theo hostname. Ví dụ:

~~~xml
<SSLHostConfig
    hostName="api.example.test"
    protocols="TLSv1.2,TLSv1.3">
    <!-- Certificate nằm ở đây -->
</SSLHostConfig>
~~~

hostName có thể là FQDN, hoặc wildcard domain như *.example.test theo cú pháp được Tomcat hỗ trợ. Giá trị được chuẩn hóa chữ thường. Các tên SSLHostConfig trong cùng Connector phải duy nhất.

Nếu không đặt hostName, cấu hình này mang tên _default_. Nó chỉ là tên cấu hình mặc định của Tomcat, **không** phải một tên DNS có thể đưa vào chứng chỉ TLS.

### 3.3. Certificate: chứng chỉ và private key

Mỗi SSLHostConfig phải có ít nhất một credential TLS thích hợp, thông thường là phần tử Certificate chứa:

- Chứng chỉ máy chủ.
- Private key tương ứng.
- Intermediate certificate chain cần thiết.
- Loại thuật toán chứng chỉ (ví dụ RSA hoặc EC), đặc biệt khi dùng nhiều Certificate cùng hostname.

Các nguồn thường dùng là file PEM (certificateFile, certificateKeyFile, certificateChainFile) hoặc keystore (certificateKeystoreFile, certificateKeystoreType, v.v.). Cấu hình phải nhất quán với kiểu dữ liệu được dùng và TLS implementation.

### 3.4. Engine/Host: định tuyến HTTP sau TLS

Phần tử Host trong Engine phục vụ **HTTP virtual hosting**. Host name="api.example.test" không tự cấp chứng chỉ TLS cho tên miền đó. Ngược lại, thêm SSLHostConfig hostName="api.example.test" không tự triển khai ứng dụng vào Host cùng tên.

| Ánh xạ | Đầu vào | Đầu ra |
|---|---|---|
| TLS SNI routing | ClientHello SNI | SSLHostConfig và certificate |
| HTTP Host routing | HTTP Host / :authority | Tomcat Host, Context và Servlet |

Trong production, nên giữ tập hostname ở hai bảng này nhất quán theo thiết kế, đồng thời kiểm soát trường hợp hostname không nhận diện được.

## 4. Cấu hình nhiều tên miền, nhiều chứng chỉ trong một Connector

Giả sử các file chứng chỉ đã được CA cấp và đưa tới máy chạy Tomcat, với quyền truy cập phù hợp:

~~~text
$CATALINA_BASE/
└── conf/
    └── tls/
        ├── www.crt
        ├── www.key
        ├── www-chain.pem
        ├── api.crt
        ├── api.key
        ├── api-chain.pem
        ├── admin.crt
        ├── admin.key
        └── admin-chain.pem
~~~

Các file .crt chứa certificate PEM; .key chứa private key tương ứng; *-chain.pem chứa các intermediate certificates cần thiết, **không lặp lại leaf certificate** ở đầu chain. Tên file chỉ là ví dụ. Không tạo hay lưu private key trong repository của bài học.

### 4.1. Ví dụ server.xml dùng PEM

~~~xml
<Service name="Catalina">
    <Connector
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true"
        scheme="https"
        secure="true"
        defaultSSLHostConfigName="www.example.test">

        <SSLHostConfig
            hostName="www.example.test"
            protocols="TLSv1.2,TLSv1.3">
            <Certificate
                certificateFile="conf/tls/www.crt"
                certificateKeyFile="conf/tls/www.key"
                certificateChainFile="conf/tls/www-chain.pem"
                type="RSA" />
        </SSLHostConfig>

        <SSLHostConfig
            hostName="api.example.test"
            protocols="TLSv1.2,TLSv1.3">
            <Certificate
                certificateFile="conf/tls/api.crt"
                certificateKeyFile="conf/tls/api.key"
                certificateChainFile="conf/tls/api-chain.pem"
                type="RSA" />
        </SSLHostConfig>

        <SSLHostConfig
            hostName="admin.example.test"
            protocols="TLSv1.2,TLSv1.3">
            <Certificate
                certificateFile="conf/tls/admin.crt"
                certificateKeyFile="conf/tls/admin.key"
                certificateChainFile="conf/tls/admin-chain.pem"
                type="RSA" />
        </SSLHostConfig>
    </Connector>

    <Engine name="Catalina" defaultHost="www.example.test">
        <Host name="www.example.test" appBase="webapps/www" />
        <Host name="api.example.test" appBase="webapps/api" />
        <Host name="admin.example.test" appBase="webapps/admin" />
    </Engine>
</Service>
~~~

Ví dụ tập trung vào TLS/SNI và ánh xạ Host, chưa có các thành phần khác của server.xml như Server, Listener hoặc GlobalNamingResources. Không chép đè toàn bộ server.xml thực tế bằng đoạn trích này.

Các điều kiện:

1. Ba SSLHostConfig có hostName khác nhau, cùng nằm trong **một** Connector.
2. defaultSSLHostConfigName trùng chính xác với một SSLHostConfig, ở đây là www.example.test.
3. Mỗi SSLHostConfig có chứng chỉ và key phù hợp với hostname.
4. Các đường dẫn PEM tương đối được giải quyết từ CATALINA_BASE.
5. Host HTTP có cấu hình triển khai ứng dụng tương ứng, nhưng không được suy ra từ SSLHostConfig.
6. Trong production, DNS, listener thực tế, proxy, firewall, role/authorization và certificate chain phải được cấu hình riêng.

Khi dùng ví dụ trên, kết nối tới api.example.test:8443 với SNI phù hợp sẽ chọn certificate của API; kết nối tới admin.example.test:8443 chọn certificate của Admin. **Không phải mở ba cổng HTTPS**.

### 4.2. Kiểm tra cert và key trước khi khởi động

Mỗi certificate cần có SAN phù hợp tên miền, chưa hết hạn, được CA client tin cậy và khớp private key. Có thể xem các thông tin không bí mật:

~~~bash
openssl x509 -in conf/tls/api.crt -noout \
  -subject -issuer -dates -ext subjectAltName
~~~

Không dùng subject CN làm cơ sở duy nhất để kiểm tra tên miền. Client hiện đại xác minh danh tính dịch vụ chủ yếu qua SAN (dNSName); CN fallback có thể không được chấp nhận.

Kiểm tra key và certificate là một cặp có thể thực hiện bằng cách trích xuất public key tương ứng và đối chiếu fingerprint trong môi trường bảo mật, không công bố private key. Chỉ cần key đọc được bởi account chạy Tomcat; người dùng khác không nên có quyền đọc.

## 5. Không có SNI hoặc hostname không khớp: default hoạt động thế nào?

Một số client cũ hoặc công cụ kiểm thử có thể không gửi SNI. Một số client gửi SNI khác mọi SSLHostConfig được cấu hình. Tomcat khi đó sử dụng SSLHostConfig được xác định bởi defaultSSLHostConfigName.

~~~text
Connector :8443
  defaultSSLHostConfigName="www.example.test"

SNI="api.example.test"       -> api.example.test certificate
SNI="admin.example.test"     -> admin.example.test certificate
SNI="www.example.test"       -> www.example.test certificate
Không có SNI                -> www.example.test certificate
SNI="unknown.example.test"   -> www.example.test certificate
~~~

**Fallback không biến chứng chỉ default thành chứng chỉ hợp lệ cho mọi tên miền.** Client truy cập unknown.example.test bình thường sẽ kiểm tra hostname và có thể từ chối TLS vì certificate SAN không chứa tên đó.

### 5.1. Mặc định _default_

Nếu Connector không đặt defaultSSLHostConfigName, Tomcat dùng _default_. Khi đó phải tồn tại cấu hình:

~~~xml
<SSLHostConfig hostName="_default_">
    <Certificate
        certificateFile="conf/tls/default.crt"
        certificateKeyFile="conf/tls/default.key"
        type="RSA" />
</SSLHostConfig>
~~~

Đây là cấu hình fallback; _default_ **không phải** hostname public và không phải SAN mong muốn. Một certificate ở đó vẫn cần có tên miền thực tế để client có thể xác minh khi truy cập tên mà chứng chỉ bao phủ.

### 5.2. Default TLS host khác HTTP defaultHost

Một bẫy phổ biến là nhầm hai thuộc tính:

~~~xml
<Connector defaultSSLHostConfigName="www.example.test" ... />
<Engine defaultHost="www.example.test" ... />
~~~

Hai thuộc tính này nằm ở hai tầng khác nhau. defaultSSLHostConfigName chọn cấu hình TLS khi không khớp SNI; defaultHost trên Engine chọn HTTP Host khi không khớp định tuyến hostname HTTP. Chúng có thể đặt bằng cùng tên để dễ vận hành nhưng **không phụ thuộc cơ học vào nhau**.

Không được dùng việc server chọn default certificate làm bằng chứng request đã được định tuyến đến ứng dụng cùng tên. Cần kiểm tra cả kết quả TLS và HTTP response.

### 5.3. Client cũ không hỗ trợ SNI

Một client không gửi SNI vẫn có thể hoàn tất TLS nếu chứng chỉ fallback hợp lệ đối với tên miền mà client truy cập. Nếu chứng chỉ không bao phủ tên đó, client xác minh certificate đúng chuẩn sẽ từ chối kết nối.

Đối với ứng dụng bắt buộc hỗ trợ client cũ, có những lựa chọn thiết kế:

- Dùng một chứng chỉ nhiều SAN bao phủ các hostname cần hỗ trợ.
- Dùng wildcard certificate nếu phù hợp phạm vi domain và chính sách PKI.
- Dành IP/port riêng cho hostname cần tương thích client không có SNI.
- Đưa HTTPS termination ra một thành phần cân bằng tải có khả năng giải quyết yêu cầu tương thích cụ thể.

Không tắt xác minh chứng chỉ ở client để “hỗ trợ” SNI thiếu. Điều đó loại bỏ một phần thiết yếu của TLS.

## 6. Wildcard hostname trong SNI và wildcard certificate

Tomcat cho phép cấu hình SSLHostConfig với tên dạng wildcard:

~~~xml
<SSLHostConfig hostName="*.example.test">
    <Certificate
        certificateFile="conf/tls/wildcard.crt"
        certificateKeyFile="conf/tls/wildcard.key"
        type="RSA" />
</SSLHostConfig>
~~~

Wildcard SSLHostConfig là **quy tắc chọn TLS configuration**. Wildcard trong SAN của certificate là **quy tắc xác minh tên miền của client**. Hai điều này cần tương thích nhưng không thay thế nhau.

Thông thường, một certificate có dNSName là *.example.test bao phủ một nhãn như api.example.test hoặc www.example.test, nhưng không tự bao phủ example.test hay tên hai tầng như v2.api.example.test. Quy tắc xác minh cuối cùng tuân theo client, PKI profile và chuẩn định danh dịch vụ.

### 6.1. Khi có cả exact hostname và wildcard

Ví dụ Connector có:

~~~text
SSLHostConfig hostName="api.example.test"
SSLHostConfig hostName="*.example.test"
SSLHostConfig hostName="_default_"
~~~

Mục tiêu là hostname chính xác api.example.test dùng certificate riêng, các subdomain phù hợp wildcard dùng wildcard configuration, còn hostname không khớp rơi về default. Phải xác minh lựa chọn thực tế với đúng Tomcat version khi có tập wildcard chồng lấn hoặc tên nhiều tầng, không tự suy wildcard có thể khớp mọi độ sâu.

Một cấu hình TLS wildcard không có nghĩa Tomcat Engine tự tạo mọi HTTP Host tương ứng. Nếu chưa có Host/Context phù hợp, HTTP request vẫn có thể về Engine defaultHost hoặc một kết quả khác theo cấu hình HTTP.

### 6.2. Wildcard và an toàn khóa riêng

Chứng chỉ wildcard tiện khi có nhiều subdomain nhưng một private key bị lộ có thể ảnh hưởng toàn bộ tập hostname được chứng chỉ bao phủ. Cần cân bằng sự tiện lợi với phạm vi blast radius, quy trình cấp phát và khả năng thu hồi chứng chỉ. Với hệ thống quản trị hoặc API nhạy cảm, sử dụng certificate riêng theo hostname thường dễ cô lập quyền truy cập khóa hơn.

## 7. Một hostname có cả chứng chỉ RSA và EC

Có hai mô hình khác nhau thường bị gọi chung là “nhiều chứng chỉ”:

1. **Nhiều hostname, mỗi hostname một chứng chỉ:** nhiều SSLHostConfig nằm trong một Connector.
2. **Một hostname, nhiều thuật toán chứng chỉ:** nhiều Certificate nằm trong **một** SSLHostConfig.

Ở mô hình thứ hai, server có thể cung cấp lựa chọn RSA hoặc EC tùy khả năng TLS/client và TLS implementation. Tomcat yêu cầu thuộc tính type rõ ràng khi một SSLHostConfig chứa nhiều Certificate; **mỗi loại phải duy nhất**.

Ví dụ:

~~~xml
<SSLHostConfig hostName="api.example.test">
    <Certificate
        certificateFile="conf/tls/api-rsa.crt"
        certificateKeyFile="conf/tls/api-rsa.key"
        type="RSA" />
    <Certificate
        certificateFile="conf/tls/api-ec.crt"
        certificateKeyFile="conf/tls/api-ec.key"
        type="EC" />
</SSLHostConfig>
~~~

Đây là ví dụ khi hai certificate/key thực sự được cấp và cấu hình đúng. Client và server phải tìm được giao điểm về TLS version, signature algorithm và ciphers thích hợp để kết nối thành công.

Lưu ý vận hành:

- Không cấu hình hai Certificate cùng type="RSA" trong một SSLHostConfig để biểu diễn hai domain: **tách thành hai SSLHostConfig theo hostname**.
- Một Certificate duy nhất có thể bỏ thuộc tính type; khi có nhiều Certificate phải khai báo type khác nhau.
- Nếu dùng certificateChainFile trong một SSLHostConfig có nhiều certificate type, tài liệu Tomcat yêu cầu các chứng chỉ đó sử dụng chung một certificate chain; hãy kiểm tra sự tương thích về CA/chain.
- RSA và EC ở đây chỉ loại khóa/chữ ký của chứng chỉ, **không** đồng nghĩa với việc client đã thương lượng một cipher suite cụ thể hay ALPN.
- Hãy kiểm thử lựa chọn chứng chỉ từ client thực tế; không đoán server sẽ luôn chọn EC.

Nếu muốn dùng hai certificate cho hai hostname, không đưa cả hai vào một SSLHostConfig với type khác nhau để chọn theo SNI. Việc chọn certificate theo SNI nằm ở cấp SSLHostConfig; việc chọn certificate theo thuật toán nằm ở cấp Certificate bên trong một SSLHostConfig.

## 8. Cấu hình nhiều SSLHostConfig bằng PKCS12 keystore

Không phải hệ thống nào cũng lưu certificate và private key dưới dạng PEM. Với JSSE-style configuration, Tomcat cũng hỗ trợ keystore JKS hoặc PKCS12, cùng certificate alias khi cần chọn một key entry cụ thể.

Ví dụ cho một Connector có hai SSLHostConfig, mỗi hostname dùng một PKCS12 file:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    defaultSSLHostConfigName="www.example.test">

    <SSLHostConfig hostName="www.example.test">
        <Certificate
            certificateKeystoreFile="conf/tls/www.p12"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="www-server"
            certificateKeystorePasswordFile="conf/secrets/www.p12.pass"
            type="RSA" />
    </SSLHostConfig>

    <SSLHostConfig hostName="api.example.test">
        <Certificate
            certificateKeystoreFile="conf/tls/api.p12"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="api-server"
            certificateKeystorePasswordFile="conf/secrets/api.p12.pass"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Đường dẫn, alias và keystore file ở ví dụ đều giả định. Hai file password phải tồn tại, đúng định dạng và chỉ được đọc bởi tài khoản phù hợp. Không đưa secret thực vào server.xml, output console hoặc version control.

### 8.1. Tại sao certificateKeyAlias quan trọng?

Một keystore có thể chứa nhiều private key entry. Nếu không cấu hình alias, lựa chọn key entry có thể phụ thuộc thứ tự hoặc hành vi của provider và không phù hợp certificate dự kiến. Dùng certificateKeyAlias để xác định đúng key/certificate mong muốn, sau đó kiểm chứng từ client.

Có thể xem metadata keystore mà không in private key:

~~~bash
keytool -list -v \
  -keystore conf/tls/api.p12 \
  -storetype PKCS12
~~~

Khi lệnh hỏi password, nhập theo cơ chế quản trị secret phù hợp; tránh đưa password thẳng vào shell history hoặc command arguments. Thông tin certificate, subject/SAN và alias phải khớp cấu hình đã triển khai.

### 8.2. Không trộn style TLS một cách tùy tiện

Tomcat NIO/NIO2 có thể sử dụng JSSE hoặc OpenSSL implementation tùy cấu hình/runtime. Cả hai implementation hỗ trợ các nhóm attribute tương ứng theo tài liệu, nhưng trong một Connector phải giữ cách sử dụng thuộc tính nhất quán trong từng nhóm cấu hình TLS; không tự ý gộp một keystore JSSE với PEM private key kiểu OpenSSL cho cùng certificate.

Khả năng hỗ trợ các thuộc tính phụ thuộc Tomcat/JDK/OpenSSL phiên bản đang dùng. Trước khi đưa lên production, đọc log TLS implementation thực sự được chọn và kiểm chứng certificate/chain qua handshake.

## 9. SNI và ALPN, HTTP/1.1, HTTP/2: ba lớp độc lập

SNI và ALPN đều có thể xuất hiện trong TLS ClientHello, nhưng phục vụ mục đích khác nhau:

| Cơ chế | Câu hỏi được giải quyết |
|---|---|
| SNI | Client muốn kết nối đến tên máy chủ nào để server chọn TLS virtual host và certificate? |
| ALPN | Client và server thống nhất application protocol nào trên TLS connection, ví dụ h2 hay http/1.1? |
| HTTP Host / :authority | HTTP request đã nhận cần được định tuyến đến Host/Context nào? |

Một Connector có thể chọn certificate api.example.test từ SNI, thương lượng h2 qua ALPN rồi phục vụ request HTTP/2 có :authority=api.example.test. Cũng có thể cùng certificate ấy được dùng cho HTTP/1.1.

### 9.1. Bật HTTP/2 trên HTTPS Connector

Với Tomcat phù hợp, có thể thêm UpgradeProtocol vào Connector đã cấu hình TLS:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    defaultSSLHostConfigName="api.example.test">

    <SSLHostConfig hostName="api.example.test">
        <Certificate
            certificateFile="conf/tls/api.crt"
            certificateKeyFile="conf/tls/api.key"
            type="RSA" />
    </SSLHostConfig>

    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
~~~

Ví dụ này không có ý nghĩa chọn certificate dựa vào HTTP version. Certificate vẫn được chọn từ TLS/SNI và khả năng signature/cipher. ALPN là bước thương lượng h2 hoặc HTTP/1.1 trên connection đó.

### 9.2. Kiểm tra SNI độc lập với ALPN

~~~bash
openssl s_client \
  -connect api.example.test:8443 \
  -servername api.example.test \
  -alpn h2,http/1.1
~~~

Kết quả có thể cho biết ALPN protocol được chọn, ví dụ h2, cùng chain certificate. Nếu server không hỗ trợ HTTP/2 hoặc TLS settings không phù hợp, kết nối vẫn có thể chọn http/1.1. Không dùng kết quả ALPN để suy ra SNI đã chọn đúng certificate: phải kiểm tra certificate và hostname riêng.

### 9.3. HTTP/2 connection reuse và nhiều authority

Client HTTP/2 có thể tái sử dụng một TLS connection cho những request thỏa điều kiện coalescing theo giao thức, chứng chỉ, DNS và chính sách client. Vì vậy, không nên thiết kế authorization dựa trên việc “một connection chỉ xử lý một hostname duy nhất”. Định tuyến và phân quyền phải được thực hiện theo từng HTTP request.

Với các request có :authority không phù hợp connection, một triển khai có thể từ chối bằng HTTP 421 Misdirected Request trong những tình huống tương ứng. Không giả định mọi phiên bản Tomcat hoặc reverse proxy tự động thực thi chính sách chống domain fronting mong muốn: phải xác minh hành vi thực tế trên đúng topology.

## 10. Kiểm chứng certificate thực sự được gửi bằng OpenSSL

Tập lệnh sau nên được chạy trong staging trước khi đưa cấu hình vào production. Thay hostname, IP và port bằng thông tin của môi trường thử nghiệm.

### 10.1. SNI cho từng tên miền

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername www.example.test \
  -showcerts

openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -showcerts

openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername admin.example.test \
  -showcerts
~~~

Lựa chọn -connect dùng địa chỉ backend trực tiếp, còn -servername đặt SNI. Như vậy, có thể kiểm chứng certificate selection ngay cả khi DNS public chưa được đổi sang máy mới.

Quan sát:

- Leaf certificate có subject/SAN phù hợp với hostname đang kiểm thử.
- Chain có intermediate hợp lệ; không bị thiếu.
- Certificate chưa hết hạn và được client trust.
- TLS handshake thành công với version/cipher mong muốn.
- Các request thực sự đến đúng Connector được cấu hình.

Để xem leaf certificate trong output một cách ngắn hơn:

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test </dev/null 2>/dev/null \
  | openssl x509 -noout \
      -subject -issuer -dates -ext subjectAltName
~~~

Lệnh dạng pipe phù hợp với môi trường shell Unix và không tự thực hiện mọi kiểm tra trust/hostname. Để xác minh toàn diện, cần dùng các tùy chọn verification thích hợp cùng trust store/CA đã biết.

### 10.2. Kiểm tra xác minh tên miền và CA

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error
~~~

Nếu dùng CA nội bộ chưa được OpenSSL trust, cung cấp CA file tương ứng, ví dụ:

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -CAfile /secure/trust/inventory-root-ca.pem
~~~

Tránh chỉ đọc câu Verify return code: 0 của một lệnh kiểm thử đã bị thay đổi verification options mà không hiểu chain và store đang dùng. Với chứng chỉ public, OpenSSL dùng CA store theo hệ điều hành/cấu hình, có thể khác browser hoặc Java trust store.

### 10.3. Kiểm tra trường hợp không có SNI

Trên bản OpenSSL hỗ trợ -noservername:

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -noservername \
  -showcerts
~~~

So sánh certificate này với SSLHostConfig được đặt bởi defaultSSLHostConfigName. Trong cấu hình ví dụ, default phải là chứng chỉ www.example.test.

### 10.4. Kiểm tra hostname SNI không tồn tại

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername unexpected.example.test \
  -showcerts
~~~

Kỳ vọng cấu hình fallback được chọn nếu không có SSLHostConfig phù hợp. Nếu test đồng thời xác minh hostname unexpected.example.test, xác minh thường phải thất bại nếu default certificate không bao phủ tên đó. Đây là hành vi an toàn mong đợi, không phải lý do tắt hostname verification.

### 10.5. Kiểm tra certificate RSA và EC của cùng hostname

Khi cấu hình đồng thời RSA/EC, client cần báo các signature algorithms và TLS capabilities phù hợp. Có thể thử các phiên bản TLS được môi trường cho phép:

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -tls1_2

openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -tls1_3
~~~

Sau mỗi lần, kiểm tra leaf certificate và thuật toán public key, ví dụ qua openssl x509 -text. Không giả định -tls1_3 buộc chọn EC hoặc -tls1_2 buộc chọn RSA; lựa chọn phụ thuộc client capabilities, chứng chỉ và implementation TLS.

## 11. Kiểm chứng HTTPS request bằng curl

SNI là dữ liệu ở tầng TLS. Vì vậy, nếu chỉ thay HTTP Host header trên một HTTPS request tới IP, bạn chưa chứng minh được server chọn đúng certificate theo SNI.

Ví dụ **không đủ** để kiểm chứng SNI:

~~~bash
curl -H "Host: api.example.test" \
  https://127.0.0.1:8443/
~~~

URL ở đây là IP nên client có thể không gửi SNI cho api.example.test; việc đặt Host header chỉ ảnh hưởng HTTP layer sau TLS. Chứng chỉ cũng có thể không được xác minh với api.example.test.

### 11.1. Dùng --resolve để giữ nguyên URL hostname

Cách phù hợp hơn là:

~~~bash
curl --resolve api.example.test:8443:127.0.0.1 \
  -i https://api.example.test:8443/health
~~~

Tùy chọn --resolve buộc tên miền được giải thành IP thử nghiệm nhưng vẫn giữ api.example.test trong URL, từ đó client dùng hostname đó cho SNI, xác minh certificate và HTTP Host một cách nhất quán.

Nếu certificate được cấp bởi CA nội bộ, dùng:

~~~bash
curl --resolve api.example.test:8443:127.0.0.1 \
  --cacert /secure/trust/inventory-root-ca.pem \
  -i https://api.example.test:8443/health
~~~

Đối với production, không sử dụng -k/--insecure để “sửa” lỗi certificate mismatch. Tùy chọn này bỏ qua kiểm tra an toàn của TLS và có thể che lỗi SNI, chain hoặc SAN.

### 11.2. Kiểm tra đúng web application

Một TLS handshake thành công chứng minh các bên đã thống nhất một kênh TLS, **không** chứng minh Context đã deploy thành công. Sau kiểm chứng certificate, gọi endpoint health hoặc endpoint nghiệp vụ phù hợp từng Host:

~~~text
https://www.example.test:8443/
https://api.example.test:8443/api/health
https://admin.example.test:8443/
~~~

Nếu Host HTTP khác hostname SNI hoặc application không tồn tại tại path, kết quả có thể là 404/403/421 hoặc response từ defaultHost tùy cấu hình. Phải tách rõ lỗi TLS và lỗi HTTP mapping để chẩn đoán chính xác.

### 11.3. Kết nối qua proxy

Nếu có load balancer, kiểm thử cả:

- Kết nối trực tiếp đến backend Tomcat trong mạng quản trị.
- Kết nối đến frontend proxy/LB với tên miền public.
- Kết nối giữa proxy và backend khi upstream là HTTPS.

Nếu trực tiếp Tomcat gửi đúng certificate nhưng qua proxy gửi sai certificate, cần kiểm tra SNI/cert ở proxy hoặc upstream của proxy, không vội thay đổi Tomcat server.xml.

## 12. Reverse proxy: SNI có thể được xử lý ở tầng khác

Có ít nhất ba mô hình kết nối phổ biến:

### 12.1. TLS termination tại Tomcat

~~~text
Client -- HTTPS/TLS (SNI) --> Tomcat :8443 --> Servlet
~~~

Tomcat là TLS endpoint mà client xác thực. SSLHostConfig của Tomcat quyết định certificate được gửi đến client. Đây là mô hình trọng tâm của bài.

### 12.2. TLS termination ở proxy, HTTP vào Tomcat

~~~text
Client -- HTTPS/TLS (SNI) --> Proxy -- HTTP --> Tomcat :8080
~~~

Trong mô hình này, **proxy** chọn certificate theo SNI của client. Tomcat không thấy ClientHello của kết nối frontend, nên các SSLHostConfig ở Tomcat **không điều khiển chứng chỉ public**. Nếu backend chỉ dùng HTTP, Tomcat không cần HTTPS Connector riêng cho chặng đó.

Đừng suy ra SNI public chỉ bằng cách nhìn file server.xml của Tomcat khi TLS được terminate phía trước. Phải kiểm tra cấu hình và certificate trên proxy/LB.

### 12.3. TLS termination ở proxy, tái mã hóa TLS tới Tomcat

~~~text
Client -- HTTPS/TLS A --> Proxy -- HTTPS/TLS B --> Tomcat :8443
~~~

Có **hai handshake TLS riêng**. SNI của client tới proxy là một giá trị; SNI mà proxy gửi tới Tomcat có thể là giá trị khác, hoặc không được gửi tùy cấu hình upstream. Tomcat chỉ có thể chọn SSLHostConfig dựa trên handshake TLS B.

Để vận hành đúng:

- Proxy phải gửi SNI upstream đúng hostname mà Tomcat kỳ vọng nếu muốn chọn certificate riêng ở backend.
- Proxy phải xác minh certificate backend theo tên dịch vụ đúng, không mặc định tin certificate bất kỳ.
- HTTP Host được chuyển tiếp phải phù hợp với Host/Context muốn phục vụ.
- Backend Connector phải được giới hạn trong mạng đáng tin cậy; bảo vệ thêm TLS/mTLS nếu yêu cầu threat model.

### 12.4. TCP/TLS passthrough

~~~text
Client -- HTTPS/TLS --> TCP load balancer (passthrough) --> Tomcat
~~~

Nếu load balancer chỉ chuyển tiếp bytes TCP, Tomcat tiếp tục nhận ClientHello gốc và xử lý SNI của client. Một số load balancer có khả năng đọc SNI để chọn backend mà không terminate TLS; phải phân biệt chức năng này với termination thực sự.

### 12.5. Bảng xác định nơi chọn certificate

| Mô hình | Ai chọn chứng chỉ public? | Tomcat có xử lý SNI public? |
|---|---|---|
| Client kết nối TLS trực tiếp Tomcat | Tomcat | Có |
| TLS termination tại proxy, backend HTTP | Proxy | Không |
| Proxy terminate và re-encrypt | Proxy cho frontend; Tomcat cho backend | Tomcat chỉ xử lý SNI trên backend |
| TCP passthrough | Tomcat | Có |

Việc nhận biết đúng topology ngăn sự cố rất thường gặp: đổi chứng chỉ trong Tomcat nhưng browser vẫn thấy chứng chỉ cũ vì certificate thực tế được phục vụ bởi một proxy khác.

## 13. Những giới hạn và rủi ro bảo mật cần quản lý

### 13.1. SNI không phải cơ chế authorization

SNI là một hint tên miền được client gửi khi khởi tạo TLS connection. Nó không xác thực người dùng, không xác nhận quyền truy cập Host và không phải dữ liệu đáng tin cậy để quyết định người dùng được đọc thông tin gì.

Những yêu cầu bảo mật phải có chính sách riêng:

- Authorization cấp URL/method qua Servlet security constraint, framework filter hoặc middleware phù hợp.
- Authorization cấp đối tượng/tenant ở tầng nghiệp vụ.
- Authentication người dùng qua cơ chế được thiết kế như session, client certificate, identity provider hoặc API token.
- Giới hạn Host/authority được phục vụ và xử lý mismatch ở reverse proxy/container theo threat model.

Nếu SNI=www.example.test nhưng HTTP Host=admin.example.test, **không** suy ra request được phép truy cập trang quản trị chỉ vì TLS handshake thành công. Việc chống domain fronting, kiểm tra Host mismatch và cô lập hostname phải được thiết kế riêng và kiểm thử trên phiên bản Tomcat/proxy thực tế.

### 13.2. Certificate chain, SAN và Extended Key Usage

Chứng chỉ cần được kiểm tra nhiều thuộc tính chứ không chỉ xem Subject:

- SAN chứa tên DNS mà client sử dụng, hoặc wildcard bao phủ đúng tên đó.
- Certificate còn trong thời hạn hiệu lực.
- Chain dẫn tới CA mà client tin cậy.
- Chứng chỉ có thuật toán/chữ ký, độ dài khóa và Extended Key Usage phù hợp với TLS server authentication.
- Intermediate certificates được cung cấp theo yêu cầu của hệ thống PKI.
- Private key khớp public key trong certificate.

Thiếu intermediate có thể làm trình duyệt này hoạt động nhưng Java client khác thất bại vì khác trust store hoặc khả năng xây dựng chain. Không coi thành công trên một browser là đủ. Hãy kiểm tra bằng client Java và automation thực sự sẽ dùng dịch vụ.

### 13.3. Quyền truy cập private key

Private key tương ứng với certificate có quyền đại diện cho máy chủ trong TLS. Cần:

- Chỉ cho user/service account của Tomcat hoặc cơ chế TLS endpoint được quyền đọc key.
- Không đưa key, keystore password hoặc file secrets vào version control.
- Không log private key, password, keystore content hoặc dữ liệu TLS nhạy cảm.
- Dùng secret manager, ACL, filesystem permissions hoặc HSM phù hợp môi trường.
- Kiểm tra quyền file sau mỗi lần gia hạn; automation có thể tạo key mới với owner/group khác.
- Phân tách khóa của các hostname nhạy cảm khi cần giảm blast radius.

Giả sử server.xml tham chiếu đường dẫn tương đối conf/tls/api.key, đường dẫn được giải quyết theo CATALINA_BASE. Khi chuyển Tomcat instance hoặc container image, cần bảo đảm file thực sự được mount đúng nơi, đủ quyền đọc và có vòng đời bí mật an toàn.

### 13.4. TLS versions và cipher policy

Nên giới hạn TLS versions theo tiêu chuẩn bảo mật hiện hành và client support. Trong ví dụ của bài, SSLHostConfig dùng TLSv1.2,TLSv1.3. Dù là một cấu hình khởi đầu thường gặp, bộ protocol/cipher cuối cùng phải phù hợp phiên bản JDK, OpenSSL provider, chính sách tổ chức và hệ sinh thái client.

Không kích hoạt SSLv3/TLSv1.0/TLSv1.1 chỉ để chữa lỗi handshake với client cũ mà chưa đánh giá rủi ro. Nếu một client phụ thuộc protocol đã lỗi thời, cần kế hoạch migration hoặc endpoint legacy được cô lập có thời hạn.

Khi nhiều SSLHostConfig có cấu hình TLS khác nhau trên cùng Connector, phải kiểm tra từng hostname. Một cấu hình mặc định an toàn không bảo đảm tất cả hostname có cùng bộ protocol/cipher.

### 13.5. Client certificate authentication (mTLS) khác SNI

Mutual TLS (mTLS) yêu cầu client xuất trình certificate và server xác minh certificate chain. SNI là lựa chọn server-side TLS virtual host. Hai tính năng có thể kết hợp nhưng không đồng nhất:

| Tính năng | Ai gửi certificate? | Mục tiêu |
|---|---|---|
| HTTPS server certificate | Server | Client xác minh danh tính TLS endpoint |
| SNI | Client gửi hostname trong ClientHello | Server chọn TLS configuration/certificate |
| mTLS client certificate | Client | Server xác minh identity của client theo PKI |

Tomcat SSLHostConfig có certificateVerification và các thuộc tính truststore/CA phục vụ xác minh client certificate. Không bật mTLS một cách tùy tiện trong bài cấu hình SNI vì có thể khiến client browser/API không có chứng chỉ bị từ chối ngay ở handshake.

### 13.6. Giới hạn kích thước ClientHello và sniParseLimit

Tomcat NIO/NIO2 phải đệm và phân tích ClientHello để lấy SNI. Thuộc tính sniParseLimit của Connector đặt giới hạn kích thước message đầu tiên mà Tomcat xem xét; tài liệu Tomcat 10.1 ghi mặc định 65.536 bytes. Nếu message vượt giới hạn, Tomcat có thể xử lý kết nối **như thể không có SNI**, dẫn đến default SSLHostConfig.

Không nên tự ý tăng giới hạn thật lớn để “sửa” việc chọn certificate mà chưa xác minh kích thước ClientHello, client extensions, TLS implementation và nguy cơ tiêu tốn bộ nhớ. Với handshake bất thường, theo dõi log và lưu thông tin đủ để tái hiện có kiểm soát.

## 14. Gia hạn và nạp lại nhiều chứng chỉ

Quản lý nhiều certificate đồng nghĩa quản lý nhiều ngày hết hạn, khóa riêng, intermediate chains và các quy trình gia hạn. Một certificate hết hạn trong một SSLHostConfig có thể chỉ ảnh hưởng một hostname, nhưng nếu nó được chọn làm fallback thì cả các kết nối không có hoặc không khớp SNI cũng sẽ thấy certificate lỗi.

### 14.1. Tách gia hạn chứng chỉ khỏi cập nhật cấu hình

Cần phân biệt hai loại thay đổi:

1. **Thay certificate/key/chain tại đường dẫn đang được cấu hình:** có thể dùng cơ chế reload TLS configuration được Tomcat hỗ trợ.
2. **Thêm, xóa hoặc sửa SSLHostConfig, hostname, đường dẫn trong server.xml:** cần áp dụng cấu hình Connector/Tomcat mới; không giả định thao tác reload certificate cũng đọc lại server.xml.

Theo tài liệu Tomcat 10.1, Manager text interface có thao tác SSL reload ở môi trường đã cài và được bảo vệ phù hợp, ví dụ ở mức khái niệm:

~~~text
/manager/text/sslReload?tlsHostName=api.example.test
~~~

Thao tác này làm Tomcat đọc lại các file certificate/key cho TLS host được nêu (hoặc các host nếu bỏ tên tùy API), **không đọc lại cấu hình server.xml**. Không đưa endpoint Manager ra Internet hoặc dùng tài khoản Manager quyền cao từ một hệ thống không được kiểm soát.

### 14.2. TLSCertificateReloadListener

Tomcat 10.1 hiện hành có TLSCertificateReloadListener để hỗ trợ reload certificate đã được một quá trình khác gia hạn:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <Listener
        className="org.apache.catalina.security.TLSCertificateReloadListener"
        checkPeriod="86400"
        daysBefore="14" />

    <!-- Các Service/Connector cấu hình riêng -->
</Server>
~~~

Đây là **đoạn minh họa vị trí Listener** bên trong Server, không phải server.xml đầy đủ và không phải hướng dẫn mở shutdown port public. Thuộc tính checkPeriod tính theo giây (mặc định 86.400), daysBefore là số ngày trước khi certificate hết hạn để trigger kiểm tra/reload (mặc định 14).

Listener **không tự cấp mới hoặc gia hạn chứng chỉ**. Nó giả định một công cụ khác đã thay thế certificate/key phù hợp và chỉ thực hiện reload TLS configuration trong điều kiện được hỗ trợ. Listener **không đọc lại server.xml**. Nếu cấu trúc Host hoặc Connector thay đổi, áp dụng kế hoạch restart/rollout phù hợp.

### 14.3. Quy trình gia hạn an toàn

1. Theo dõi hạn của certificate trên tất cả hostname, bao gồm fallback.
2. Tạo hoặc nhận certificate và chain mới từ hệ thống PKI đã phê duyệt.
3. Kiểm tra SAN, EKU, chain, thời hạn và private key tương ứng.
4. Đưa file mới vào nơi staging bí mật; xác minh định dạng và permissions.
5. Thay thế file theo quy trình tránh trạng thái “certificate mới nhưng private key cũ”.
6. Dùng cơ chế reload TLS phù hợp hoặc rolling restart nếu cần.
7. **Mở kết nối TLS mới** đến từng hostname để kiểm tra certificate được gửi thực tế; kết nối cũ có thể vẫn dùng trạng thái TLS đã thiết lập.
8. Theo dõi handshake errors, error rate, latency và client compatibility.
9. Giữ phương án rollback đến certificate/key cũ còn hợp lệ, nếu policy bảo mật cho phép.

Nếu key cũ đã bị lộ hoặc certificate đã bị thu hồi, **không rollback** về thông tin đó; cần cấp lại an toàn và xử lý incident theo chính sách PKI.

## 15. Troubleshooting: SNI gửi sai chứng chỉ

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Mọi hostname đều nhận default certificate | Client không gửi SNI, SSLHostConfig hostName không khớp hoặc proxy không chuyển SNI upstream | Dùng openssl s_client -servername, kiểm tra topology, tên config |
| Tomcat không start HTTPS Connector | Không có SSLHostConfig trùng defaultSSLHostConfigName, hostname trùng, certificate/key không đọc được hoặc cấu hình XML sai | Đọc Catalina startup log và server.xml |
| Handshake thành công nhưng browser báo hostname mismatch | Certificate SAN không bao phủ tên truy cập | Xem SAN của leaf certificate và SNI/URL |
| Unknown SNI nhận chứng chỉ của www | Fallback được chọn theo defaultSSLHostConfigName | Kiểm tra default và chính sách cho unknown hostname |
| Chỉ api.example.test sai certificate | API SSLHostConfig sai hostName/path/alias hoặc certificate cũ | Kiểm tra CodeSource của config, keystore alias và s_client |
| Certificate mới đã copy nhưng client vẫn thấy cũ | TLS config chưa reload, proxy terminate TLS hoặc kết nối cũ được reuse | Kiểm tra frontend/backend, reload, mở connection mới |
| Handshake fail với một số client | TLS protocol, signature/cipher compatibility hoặc chain khác nhau | Đo với TLS 1.2/1.3, client capabilities, chứng chỉ RSA/EC |
| PKCS12 chứa nhiều entry chọn nhầm certificate | Thiếu certificateKeyAlias hoặc alias sai | keytool -list và SSLHostConfig Certificate |
| Cert/key mismatch | Certificate và private key không cùng cặp | Kiểm tra public key tương ứng |
| Java client báo PKIX path building failed | CA không được trust hoặc thiếu intermediate | Kiểm tra chain/trust store Java và CA file |
| HTTPS hoạt động nhưng sai ứng dụng | HTTP Host/Context không khớp, Engine defaultHost hoặc proxy rewrite | curl --resolve và Host/Context mapping |
| HTTPS qua proxy sai, backend trực tiếp đúng | Certificate public nằm tại proxy hoặc upstream SNI không đúng | Kiểm tra TLS termination, proxy SNI và trust |
| HTTP/2 fail nhưng HTTP/1.1 dùng được | ALPN/HTTP2 config hoặc TLS/cipher incompatibility | Test độc lập SNI, ALPN, h2 protocol và client |
| Một số ClientHello dài nhận default certificate | sniParseLimit bị vượt hoặc ClientHello không phân tích được | TLS debug, kích thước ClientHello, sniParseLimit |
| Certificate sau gia hạn không đọc được | Permission, symlink/secret mount, PEM format hoặc password sai | Kiểm tra ownership, file integrity và log khi reload |

### 15.1. Phân biệt lỗi ở tầng nào

Một quy trình chẩn đoán hiệu quả:

1. Xác định IP, cổng và thành phần **thực sự terminate TLS** cho URL đang lỗi.
2. Dùng openssl s_client với -servername để kiểm tra leaf certificate được gửi.
3. Kiểm tra SAN/CA/chain và khả năng xác minh client.
4. Nếu certificate đúng, dùng curl --resolve gọi HTTP endpoint theo hostname.
5. Kiểm tra Engine/Host/Context/Servlet mapping nếu HTTP trả 404 hoặc sai ứng dụng.
6. Nếu proxy là tầng TLS đầu tiên, kiểm tra certificate và SNI ở proxy trước khi sửa Tomcat.
7. Nếu lỗi chỉ xảy ra với một TLS version/client, kiểm tra ALPN, signature algorithm, cipher policy và mTLS requirements.
8. Xác minh cấu hình đã được restart/reload và kết nối thử là kết nối TLS mới.

Không kết luận “SNI không hoạt động” chỉ vì HTTP 404, hoặc “ứng dụng lỗi” khi TLS handshake đã thất bại trước khi HTTP được gửi.

### 15.2. Phân tích log đúng nơi

Các thông tin nên thu thập:

- Tomcat/JDK version, TLS implementation JSSE/OpenSSL thực tế.
- Tên Connector, port, defaultSSLHostConfigName.
- Danh sách SSLHostConfig hostname và certificate expiry/alias (không lộ private key).
- Timestamp của lần reload certificate và rollout config.
- Handshake failure, certificate warning và protocol/cipher không tương thích.
- SNI requested hostname, nếu hệ thống observability thu thập được an toàn.
- HTTP Host, Context và request ID khi đã qua TLS.

Đừng bật JSSE SSL debug verbose trong production liên tục: log có thể rất lớn và chứa thông tin kết nối nhạy cảm. Với vấn đề khó tái hiện, bật chẩn đoán có thời hạn, chỉ ở instance cần thiết, rồi tắt và xóa log theo chính sách.

## 16. Kiểm thử toàn bộ cấu hình và kế hoạch rollout

### 16.1. Ma trận test tối thiểu

| Trường hợp | SNI | Kỳ vọng |
|---|---|---|
| Website chính | www.example.test | Certificate www đúng SAN, chain hợp lệ |
| API | api.example.test | Certificate API, HTTP Host vào API Context |
| Admin | admin.example.test | Certificate Admin, vào Admin Context với auth phù hợp |
| Không gửi SNI | Không có | Certificate mặc định được gửi |
| SNI không tồn tại | unknown.example.test | Fallback certificate; verify hostname fail nếu SAN không bao phủ |
| Uppercase hostname | API.EXAMPLE.TEST | Tên hostname được chuẩn hóa; kiểm chứng certificate |
| Wildcard subdomain | v2.example.test | Wildcard SSLHostConfig nếu đã cấu hình, SAN tương thích |
| Tên nhiều cấp | x.y.example.test | Không giả định wildcard một cấp bao phủ |
| TLS 1.2 | api.example.test | Handshake thành công với client còn hỗ trợ |
| TLS 1.3 | api.example.test | Handshake thành công nếu hai phía hỗ trợ |
| ALPN h2 | api.example.test | HTTP/2 khi đã cấu hình và client/server thương lượng |
| Certificate renewed | api.example.test | Connection mới thấy certificate mới sau reload |

### 16.2. Rollout theo từng bước

1. Lưu baseline server.xml, keystore/PEM location và certificate fingerprints của từng hostname.
2. Kiểm tra chứng chỉ mới và key/chain ở môi trường staging.
3. Tạo SSLHostConfig của từng hostname và chọn defaultSSLHostConfigName có chủ đích.
4. Chạy cấu hình thử với đúng Tomcat/JDK/provider và route backend.
5. Dùng OpenSSL, curl --resolve, browser và Java client thật để kiểm thử ma trận.
6. Deploy lên một node canary hoặc một instance không nhận production traffic.
7. Theo dõi handshake errors, 4xx/5xx, các cảnh báo certificate và latency.
8. Chuyển traffic dần sau khi DNS/LB/proxy đã sẵn sàng.
9. Duy trì giám sát expiry và lịch gia hạn cho mọi hostname.
10. Chuẩn bị cấu hình và artifact rollback; chỉ rollback về khóa/certificate vẫn an toàn.

Thay đổi server.xml như thêm SSLHostConfig không nên được coi là hot reload chỉ vì Tomcat có chức năng reload certificate files. Lập kế hoạch rolling restart có kiểm soát khi cấu trúc Connector thay đổi. Với cụm nhiều node, kiểm tra mọi node cùng có certificate/chain và cấu hình hostname phù hợp trước khi tăng traffic.

## 17. Checklist production

- [ ] Đã xác nhận IP/port và thành phần thực tế terminate TLS.
- [ ] Đã kiểm tra các hostname public và DNS/LB/backend topology.
- [ ] Một TLS Connector có tối thiểu một SSLHostConfig phù hợp.
- [ ] Các SSLHostConfig hostName trong Connector là duy nhất.
- [ ] defaultSSLHostConfigName khớp một cấu hình có certificate hợp lệ.
- [ ] Đã biết rõ kết quả khi client không gửi SNI hoặc gửi SNI không tồn tại.
- [ ] Mỗi hostname có certificate SAN và CA chain phù hợp.
- [ ] Leaf certificate khớp private key và chưa hết hạn.
- [ ] Private key được bảo vệ bằng filesystem ACL/secret management.
- [ ] Không trộn PEM/keystore/TLS style trái quy tắc của phiên bản Tomcat.
- [ ] Nếu một SSLHostConfig có nhiều Certificate, mỗi type là duy nhất.
- [ ] Đã kiểm thử RSA/EC khi cần hỗ trợ hai thuật toán.
- [ ] Wildcard SSLHostConfig và wildcard SAN được kiểm chứng riêng.
- [ ] Cấu hình Host/Context HTTP đồng nhất với hostname TLS theo thiết kế.
- [ ] Không dùng SNI hoặc HTTP Host header như bằng chứng authorization.
- [ ] Đã kiểm chứng openssl s_client với đúng -servername và -noservername.
- [ ] Đã kiểm chứng curl --resolve, không bỏ xác minh certificate.
- [ ] Đã test HTTPS frontend, backend và từng chặng proxy/re-encryption.
- [ ] TLS versions/ALPN/HTTP2 được kiểm tra theo client thực tế.
- [ ] Đã kiểm tra hạn chứng chỉ và cơ chế thay cert/reload.
- [ ] Đã phân biệt reload certificate files với thay đổi server.xml.
- [ ] Có test matrix, canary, log/metrics và rollback an toàn.

## 18. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 - HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): SNI, defaultSSLHostConfigName, SSLHostConfig/Certificate, sniParseLimit và JSSE/OpenSSL attributes.
- [Apache Tomcat 10.1 - SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): cấu hình certificate/keystore, TLS Connector, certificate renewal.
- [Apache Tomcat 10.1 - Lifecycle Listeners](https://tomcat.apache.org/tomcat-10.1-doc/config/listeners.html): TLSCertificateReloadListener, checkPeriod và daysBefore.
- [Apache Tomcat 10.1 - Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): SSL reload endpoint cho TLS host đã cấu hình.
- [Apache Tomcat 10.1 - Virtual Hosting How-To](https://tomcat.apache.org/tomcat-10.1-doc/virtual-hosting-howto.html): Host/Context và hostname định tuyến HTTP.
- [RFC 6066 - TLS Extensions](https://www.rfc-editor.org/rfc/rfc6066): Server Name Indication trong ClientHello.
- [RFC 8446 - TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): cấu trúc và bảo mật TLS 1.3 handshake.
- [RFC 7301 - Application-Layer Protocol Negotiation](https://www.rfc-editor.org/rfc/rfc7301): ALPN trong TLS.
- [RFC 9525 - Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): đối chiếu identity DNS của dịch vụ với certificate.
- [OpenSSL - s_client Manual](https://docs.openssl.org/3.0/man1/openssl-s_client/): thử nghiệm SNI, certificate validation và ALPN.

Các cấu hình tham khảo dùng Apache Tomcat 10.1 và Connector NIO làm mốc; giá trị mặc định, thuộc tính TLS, provider và chức năng reload có thể thay đổi theo phiên bản. Khi triển khai, cần đối chiếu tài liệu đúng nhánh Tomcat/JDK/OpenSSL đang sử dụng và file cấu hình có hiệu lực.

**Kết luận:** SNI cho phép một HTTPS Connector của Tomcat dùng nhiều certificate theo hostname, bằng cách chọn SSLHostConfig ngay trong TLS handshake. Việc chọn TLS configuration theo SNI, xác minh SAN của certificate và chọn web application theo HTTP Host là **ba bước riêng biệt**. Một cấu hình production tốt phải có default rõ ràng, certificate/key/chain an toàn, kiểm chứng bằng công cụ gửi SNI thật, nhận diện đúng điểm TLS termination và quy trình gia hạn/rollback có thể quan sát được.
