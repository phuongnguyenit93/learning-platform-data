# Đối chiếu thư viện native và tính năng TLS

Apache Tomcat có thể kết thúc kết nối HTTPS bằng JSSE của Java hoặc bằng OpenSSL thông qua lớp tích hợp native. Hai lựa chọn cùng phục vụ TLS cho HTTP Connector, nhưng khác nhau ở thư viện mật mã, cách nạp thư viện, định dạng chứng thư, khả năng mở rộng và yêu cầu vận hành. Khi bảo trì hoặc nâng cấp Tomcat, cần hiểu rõ lựa chọn đang chạy để giữ nguyên hành vi TLS, tránh lỗi nạp thư viện và tận dụng đúng tính năng của phiên bản mới.

Trong bài này, “thư viện native” nói đến Apache Tomcat Native, thường được đóng gói dưới dạng `libtcnative-2` trên Linux hoặc `tcnative-2.dll` trên Windows. Đây là lớp JNI kết nối Tomcat với các thư viện native như APR và OpenSSL. Nó không phải thư viện Java mà ứng dụng web cần thêm vào classpath.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt JSSE, Tomcat Native và OpenSSL trong đường xử lý TLS.
- Đối chiếu các khác biệt thực tế về giao thức, cipher, chứng thư, OCSP, hiệu năng và vận hành.
- Chọn cấu hình phù hợp cho NIO/NIO2 và nhận biết thay đổi khi nâng cấp Tomcat.
- Kiểm tra TLS sau khi đổi backend, phát hiện lỗi nạp thư viện và xử lý lỗi handshake.

## 1. TLS nằm ở đâu trong kiến trúc Tomcat?

Khi Tomcat trực tiếp nhận HTTPS, Connector nhận kết nối TCP, thực hiện TLS handshake, giải mã dữ liệu rồi chuyển HTTP request vào Catalina. Phần ứng dụng Servlet xử lý request sau khi TLS đã hoàn tất. Backend TLS vì vậy tác động đến quá trình bắt tay, mã hóa, xác thực chứng thư và một số tính năng của kết nối; nó không thay đổi API Servlet hay logic nghiệp vụ của ứng dụng.

Luồng xử lý có thể hình dung như sau:

~~~mermaid
flowchart LR
    C[Trình duyệt hoặc client] --> TCP[Kết nối TCP]
    TCP --> NIO[Tomcat NIO hoặc NIO2 Connector]
    NIO --> TLS[SSL implementation]
    TLS -->|JSSE| JDK[JSSE provider trong JVM]
    TLS -->|OpenSSL| NAT[Tomcat Native JNI]
    NAT --> APR[APR và OpenSSL native]
    JDK --> HTTP[HTTP request đã giải mã]
    APR --> HTTP
    HTTP --> CAT[Tomcat Catalina và ứng dụng]
~~~

Hai điểm cần tách biệt:

1. **Connector I/O** quyết định cách Tomcat chấp nhận và xử lý socket, ví dụ NIO hoặc NIO2.
2. **SSL implementation** quyết định thư viện nào thực hiện TLS, ví dụ JSSE hoặc OpenSSL.

NIO không đồng nghĩa với JSSE. Connector NIO/NIO2 có thể dùng JSSE hoặc OpenSSL. Vì vậy, cài Tomcat Native không có nghĩa phải chuyển sang APR Connector cũ.

Nếu Tomcat đứng sau reverse proxy hoặc load balancer đã kết thúc TLS, thiết bị ở phía trước mới là nơi thương lượng TLS với client. Khi đó cần cấu hình đúng thông tin scheme, cổng và địa chỉ proxy mà Tomcat tin cậy; thay backend TLS của Tomcat có thể không ảnh hưởng đến kết nối HTTPS bên ngoài.

## 2. Ba lựa chọn thường gặp

### 2.1 JSSE của Java

JSSE (Java Secure Socket Extension) là bộ API và implementation TLS có sẵn trong Java. Tomcat dùng JSSE provider mặc định của JVM, thường là provider đi kèm JDK, hoặc provider khác nếu JVM được cấu hình như vậy.

Đặc điểm:

- Không cần cài Tomcat Native hay thư viện OpenSSL riêng.
- Dùng được với NIO và NIO2.
- Thường cấu hình khóa và chứng thư qua Java KeyStore, ví dụ PKCS12 hoặc JKS.
- Thuật toán, phiên bản TLS và cipher phụ thuộc vào phiên bản JDK, provider và security policy.
- Triển khai đơn giản hơn vì ít phụ thuộc native và ít vấn đề về kiến trúc CPU hoặc đường dẫn thư viện.

JSSE thường là điểm bắt đầu phù hợp khi đội vận hành muốn giảm số thành phần phải cập nhật, hoặc khi chứng thư được lưu trong Java KeyStore hay Windows Certificate Store.

### 2.2 OpenSSL thông qua Tomcat Native

Tomcat Native cung cấp lớp JNI để Tomcat gọi OpenSSL. Tùy cách đóng gói và hệ điều hành, thư viện native có thể phụ thuộc vào APR và OpenSSL được cài riêng, hoặc một gói nhị phân có thể đóng gói các thành phần này cùng nhau.

Đặc điểm:

- NIO/NIO2 có thể dùng OpenSSL làm TLS implementation.
- Có thể sử dụng định dạng PEM cho chứng thư và private key.
- Bộ giao thức và thuật toán phụ thuộc phiên bản, cách build và cấu hình OpenSSL đang được nạp.
- Có thể cung cấp những tính năng chỉ có ở một số cấu hình OpenSSL, ví dụ OCSP trong các cấu hình được Tomcat hỗ trợ.
- Thêm yêu cầu quản lý thư viện native, quyền truy cập private key, đường dẫn loader, kiến trúc 32/64 bit và bản vá bảo mật của OpenSSL.

OpenSSL không mặc nhiên nhanh hơn JSSE trong mọi tải. Tài liệu Tomcat lưu ý OpenSSL có thể được tối ưu hơn tùy bộ xử lý; quyết định hiệu năng cần dựa trên benchmark của hệ thống thực tế.

### 2.3 OpenSSL thông qua Java Foreign Function and Memory API

Ở Tomcat 11, có thêm lựa chọn tích hợp OpenSSL qua Java Foreign Function and Memory API (FFM), với Java 25 trở lên. Cách này dùng implementation:

- `org.apache.tomcat.util.net.openssl.panama.OpenSSLImplementation`
- Listener toàn cục: `org.apache.catalina.core.OpenSSLLifecycleListener`

FFM cho phép Java gọi thư viện native mà không cần lớp JNI Tomcat Native theo cách truyền thống. Đây là lựa chọn dành cho môi trường Tomcat 11 và Java tương thích; không thể sao chép cấu hình này sang Tomcat 10.1 hoặc JDK cũ. Việc dùng FFM cũng không loại bỏ nhu cầu cài và vá thư viện OpenSSL mà implementation cần liên kết.

## 3. Bảng đối chiếu JSSE và OpenSSL

| Tiêu chí | JSSE trong JVM | OpenSSL qua Tomcat Native | OpenSSL qua Java FFM |
|---|---|---|---|
| Thành phần TLS | JSSE provider của JVM | OpenSSL được gọi qua JNI | OpenSSL được gọi qua Java FFM |
| Yêu cầu chính | JDK có JSSE | Tomcat Native và các thư viện native tương thích | Tomcat 11, Java 25+ và thư viện OpenSSL phù hợp |
| Connector | NIO hoặc NIO2 | NIO hoặc NIO2 | NIO hoặc NIO2 |
| Định dạng khóa phổ biến | JKS, PKCS12, kho chứng thư của nền tảng | PEM hoặc cấu hình kiểu JSSE được hỗ trợ | Cấu hình OpenSSL hoặc JSSE theo hỗ trợ của phiên bản |
| Nguồn thuật toán | JDK và JSSE provider | Phiên bản và build OpenSSL | Phiên bản và build OpenSSL |
| OCSP trong Tomcat | Không được hỗ trợ cho implementation JSSE | Có, nếu build Native bật OCSP và dùng cấu hình OpenSSL | Có, nếu dùng cấu hình OpenSSL và đáp ứng yêu cầu FFM |
| Phụ thuộc native | Thấp | Cao hơn; cần theo dõi JNI, APR/OpenSSL và loader | Có OpenSSL native, nhưng không cần JNI wrapper Tomcat Native |
| Vận hành | Ít thành phần, quen thuộc với Java | Cần quản lý thêm thư viện hệ điều hành | Cần quản lý JDK mới và thư viện OpenSSL |
| Lựa chọn phù hợp | Ưu tiên đơn giản, tương thích và vận hành Java thuần | Cần OpenSSL hoặc tính năng cụ thể của OpenSSL | Đã dùng Tomcat 11 và muốn tích hợp OpenSSL qua FFM |

Không nên suy ra một tính năng chỉ từ tên backend. Hỗ trợ TLS 1.2, TLS 1.3, cipher, thuật toán chữ ký và nhóm khóa còn phụ thuộc JDK hoặc OpenSSL cụ thể, bản build, cấu hình bảo mật và client kết nối. Hãy xác minh bằng handshake thực tế trên đúng phiên bản triển khai.

## 4. Những khác biệt TLS cần đánh giá

### 4.1 Phiên bản TLS và cipher suite

JSSE lấy khả năng giao thức và thuật toán từ JDK cùng provider. OpenSSL lấy khả năng đó từ phiên bản và cấu hình OpenSSL được Tomcat nạp. Hai máy chủ có cùng file `server.xml` vẫn có thể thương lượng TLS khác nhau nếu JDK hoặc OpenSSL khác phiên bản.

Trong môi trường mới, thường nên cho phép TLS 1.2 và TLS 1.3 nếu toàn bộ client cần hỗ trợ hai phiên bản này. Không bật SSLv3, TLS 1.0 hoặc TLS 1.1 chỉ để giữ tương thích với client cũ mà chưa có đánh giá rủi ro. Khi cần duy trì client cũ, hãy xác định client cụ thể, giới hạn phạm vi tương thích và có kế hoạch loại bỏ.

Ví dụ giới hạn protocol trong `SSLHostConfig`:

~~~xml
<SSLHostConfig protocols="TLSv1.2,TLSv1.3">
    <!-- Khai báo Certificate tại đây -->
</SSLHostConfig>
~~~

Danh sách cipher của TLS 1.2 và TLS 1.3 có cơ chế cấu hình khác nhau. Với OpenSSL, Tomcat còn hỗ trợ `OpenSSLConf` và `OpenSSLConfCmd` để gọi OpenSSL `SSL_CONF` API. Chỉ dùng các lệnh này khi thuộc tính chuẩn của `SSLHostConfig` không đáp ứng nhu cầu; tập lệnh hợp lệ phụ thuộc phiên bản OpenSSL.

### 4.2 Chứng thư và private key

Với JSSE, cấu hình thường tham chiếu KeyStore:

~~~xml
<Certificate
    certificateKeystoreFile="${catalina.base}/conf/server.p12"
    certificateKeystoreType="PKCS12"
    certificateKeystorePassword="REPLACE_WITH_SECRET"
    type="RSA" />
~~~

Với OpenSSL, cấu hình có thể tham chiếu trực tiếp PEM:

~~~xml
<Certificate
    certificateFile="${catalina.base}/conf/server.crt"
    certificateKeyFile="${catalina.base}/conf/server.key"
    certificateChainFile="${catalina.base}/conf/chain.crt"
    type="RSA" />
~~~

Trong ví dụ, `REPLACE_WITH_SECRET` chỉ là chỗ giữ chỗ. Hãy cung cấp mật khẩu qua cơ chế quản lý secret hoặc property source đã được cấu hình và bảo vệ; không commit mật khẩu thật vào Git. Giới hạn quyền đọc private key cho tài khoản dịch vụ Tomcat. Kiểm tra SAN, thời hạn, chuỗi chứng thư và sự khớp giữa certificate với private key trước khi triển khai.

Khi dùng OpenSSL, không được giả định rằng mọi private key từ kho chứng thư của hệ điều hành đều có thể đọc được dưới dạng file. Ví dụ, private key trong Windows Certificate Store không được Java cung cấp ở dạng encoded cho OpenSSL implementation; trong trường hợp đó cần ghim JSSE bằng `sslImplementationName`.

### 4.3 SNI và nhiều virtual host

SNI cho phép client gửi hostname trong TLS ClientHello để máy chủ chọn cấu hình chứng thư tương ứng. Tomcat dùng `SSLHostConfig` để khai báo cấu hình theo host. Khi chuyển backend, hãy kiểm tra cả hostname mặc định lẫn từng hostname phụ; kiểm tra bằng client gửi đúng SNI.

Nếu client không gửi SNI hoặc gửi hostname không khớp, Tomcat có thể sử dụng cấu hình mặc định. Hiện tượng trả về chứng thư của website khác thường là lỗi chọn cấu hình host, không nhất thiết là lỗi của certificate.

### 4.4 ALPN và HTTP/2

HTTP/2 trên TLS cần thương lượng giao thức ứng dụng qua ALPN. Khả năng ALPN chịu ảnh hưởng từ phiên bản JDK hoặc OpenSSL, Connector và cấu hình HTTP/2 của Tomcat. Sau khi thay backend, hãy kiểm tra client thực sự thương lượng `h2`; chỉ thấy trang web mở được qua HTTPS chưa chứng minh HTTP/2 đang hoạt động.

### 4.5 Mutual TLS và trust store

Với mutual TLS (mTLS), client cũng gửi chứng thư để Tomcat xác thực. Cần kiểm tra:

- CA dùng để xác thực client được cấu hình đúng trong trust store hoặc cấu hình OpenSSL tương ứng.
- Chế độ `certificateVerification` phù hợp với yêu cầu ứng dụng.
- Chuỗi chứng thư client có thể được xác minh và chính sách thu hồi chứng thư phù hợp.
- Ứng dụng chỉ tin các thông tin chứng thư do Connector đã xác minh cung cấp.

Không nhầm chứng thư server với trust store xác thực client. Hai phần có mục đích và vòng đời khác nhau.

### 4.6 OCSP và kiểm tra trạng thái chứng thư

OCSP giúp kiểm tra trạng thái chứng thư client thông qua responder. Theo tài liệu Tomcat, hỗ trợ OCSP giới hạn ở NIO/NIO2 với OpenSSL implementation, build Tomcat Native có bật OCSP hoặc OpenSSL qua FFM trên Java 25 trở lên, đồng thời phải dùng cấu hình kiểu OpenSSL. OCSP không được hỗ trợ khi dùng JSSE implementation hoặc kiểu cấu hình JSSE.

Do đó, nếu hệ thống đang dùng OCSP cho mTLS, đổi từ OpenSSL sang JSSE có thể làm mất tính năng này. Phải kiểm tra lại kiến trúc xác thực và phương án thay thế trước khi chuyển đổi.

### 4.7 FIPS và yêu cầu tuân thủ

Không thể kết luận hệ thống đạt FIPS chỉ vì dùng OpenSSL hoặc JSSE. Trạng thái tuân thủ phụ thuộc module mật mã đã được chứng nhận, phiên bản, chế độ vận hành, cách triển khai, cấu hình và phạm vi kiểm toán. Nếu có yêu cầu FIPS, hãy xác minh chính xác provider/module được phê duyệt và cách Tomcat sử dụng nó; lưu bằng chứng cấu hình và phiên bản trong hồ sơ vận hành.

### 4.8 Hiệu năng

Hiệu năng TLS gồm chi phí handshake, mã hóa dữ liệu, cấp phát bộ nhớ và tương tác với Connector. Kết quả thay đổi theo CPU, JDK, OpenSSL, bộ cipher, kích thước chứng thư, tần suất tạo kết nối mới, session resumption và tỷ lệ request keep-alive.

Không nên đổi sang OpenSSL chỉ dựa trên benchmark tổng quát. Hãy đo ít nhất:

- Throughput và độ trễ khi tải ổn định.
- Số handshake mới mỗi giây và tỷ lệ tái sử dụng session.
- CPU, heap, native memory và số kết nối đồng thời.
- Hành vi khi tải tăng đột biến và khi client dùng nhiều phiên bản TLS.

Giữ nguyên máy, JDK, bộ cipher, chứng thư và dữ liệu tải giữa hai lần đo để kết quả có thể so sánh.

## 5. Khác biệt theo phiên bản Tomcat

Khi nâng cấp, cần phân biệt APR Connector cũ với OpenSSL integration của NIO/NIO2:

| Dòng Tomcat | Điều cần lưu ý |
|---|---|
| Các bản cũ có APR Connector | Có thể gặp cấu hình `Http11AprProtocol` hoặc `AjpAprProtocol`; cần kiểm tra trạng thái hỗ trợ của đúng nhánh trước khi nâng cấp. |
| Tomcat 10.0 | APR/Native HTTP và AJP Connector đã bị đánh dấu deprecated. |
| Tomcat 10.1 | APR/Native HTTP và AJP Connector đã bị loại bỏ. Tomcat Native vẫn có thể cung cấp OpenSSL cho NIO/NIO2. |
| Tomcat 11 | Tiếp tục hỗ trợ OpenSSL qua Tomcat Native; bổ sung lựa chọn OpenSSL qua Java FFM khi dùng Java 25 trở lên. |

Nếu cấu hình cũ dùng `Http11AprProtocol`, không thể chỉ nâng phiên bản JAR hoặc DLL rồi giữ nguyên Connector. Hãy chuyển sang `Http11NioProtocol` hoặc `Http11Nio2Protocol`, sau đó chọn JSSE hay OpenSSL implementation. Nếu muốn tiếp tục dùng OpenSSL trên Tomcat 10.1, hãy kiểm tra và cấu hình Tomcat Native cho NIO/NIO2.

Tên `AprLifecycleListener` vẫn xuất hiện trong cấu hình tích hợp Tomcat Native ở các phiên bản hiện hành. Điều đó không có nghĩa APR HTTP Connector cũ vẫn còn. Listener hỗ trợ khởi tạo native integration; Connector xử lý HTTP vẫn có thể là NIO hoặc NIO2.

## 6. Cấu hình mẫu

Các ví dụ dưới đây minh họa cấu trúc chính cho một Connector HTTPS thử nghiệm. Hãy điều chỉnh port, đường dẫn, loại chứng thư và secret theo môi trường. Không sao chép mật khẩu mẫu vào production.

### 6.1 NIO với JSSE

~~~xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    scheme="https"
    secure="true">

    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="${catalina.base}/conf/server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Cấu hình này dùng JSSE mặc định nếu không có chỉ định khác và Tomcat không tự chọn OpenSSL. Để cố định JSSE ngay cả khi Tomcat Native đã được cài, khai báo:

~~~xml
sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation"
~~~

Thuộc tính trên đặt ở phần tử `Connector`.

### 6.2 NIO với OpenSSL qua Tomcat Native

Trước tiên cài Tomcat Native cùng các thư viện phụ thuộc tương thích với hệ điều hành, kiến trúc CPU và JDK. Sau đó cấu hình Connector:

~~~xml
<Listener className="org.apache.catalina.core.AprLifecycleListener" />

<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    sslImplementationName="org.apache.tomcat.util.net.openssl.OpenSSLImplementation">

    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateFile="${catalina.base}/conf/server.crt"
            certificateKeyFile="${catalina.base}/conf/server.key"
            certificateChainFile="${catalina.base}/conf/chain.crt"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Listener giúp khởi tạo Tomcat Native. Thuộc tính `sslImplementationName` chỉ định rõ OpenSSL implementation để cấu hình không phụ thuộc vào lựa chọn tự động. Nếu triển khai nhiều Connector, có thể cân nhắc cấu hình listener và cách chọn implementation theo tài liệu của đúng phiên bản.

### 6.3 NIO với OpenSSL qua FFM trên Tomcat 11

Chỉ dùng ví dụ này khi Tomcat 11 chạy trên Java 25 trở lên và môi trường có OpenSSL đáp ứng yêu cầu:

~~~xml
<Listener className="org.apache.catalina.core.OpenSSLLifecycleListener" />

<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    sslImplementationName="org.apache.tomcat.util.net.openssl.panama.OpenSSLImplementation">

    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateFile="${catalina.base}/conf/server.crt"
            certificateKeyFile="${catalina.base}/conf/server.key"
            certificateChainFile="${catalina.base}/conf/chain.crt"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Không khai báo đồng thời `AprLifecycleListener` và `OpenSSLLifecycleListener` theo kiểu sao chép máy móc. Chọn listener tương ứng với cách tích hợp OpenSSL đang sử dụng.

### 6.4 Không trộn hai kiểu thuộc tính chứng thư

Tomcat hỗ trợ kiểu cấu hình JSSE và kiểu cấu hình OpenSSL. Ví dụ, `certificateKeystoreFile` thuộc kiểu JSSE, còn `certificateFile` và `certificateKeyFile` thuộc kiểu OpenSSL. Không ghép các thuộc tính hai kiểu vào cùng một nhóm cấu hình `SSLHostConfig` hoặc `Certificate`. Nếu cấu hình trust và certificate có yêu cầu khác nhau, kiểm tra quy tắc nhất quán của đúng phiên bản Connector trước khi triển khai.

## 7. Quy trình nâng cấp hoặc chuyển backend

Một lần nâng cấp TLS nên có bản ghi cấu hình hiện tại và kế hoạch quay lui.

1. **Ghi nhận baseline.** Lưu phiên bản Tomcat, JDK, Connector, SSL implementation, phiên bản OpenSSL, protocol, cipher, loại chứng thư, trust store, mTLS, OCSP và hostname SNI.
2. **Đọc cấu hình thực tế.** Kiểm tra `server.xml`, file include, system properties và cơ chế secret. Tìm `Http11AprProtocol`, `sslImplementationName`, `SSLHostConfig` và các thuộc tính chứng thư.
3. **Kiểm tra tương thích.** Đối chiếu phiên bản Tomcat Native với nhánh Tomcat và JDK; kiểm tra kiến trúc CPU, ABI, thư viện APR/OpenSSL, đường dẫn loader và quyền đọc file.
4. **Chọn backend mục tiêu.** Chọn JSSE nếu cần giảm phụ thuộc native; chọn OpenSSL nếu có yêu cầu kỹ thuật đã xác minh; chỉ chọn FFM khi phiên bản Tomcat và Java đáp ứng điều kiện.
5. **Chuyển cấu hình.** Nếu bỏ APR Connector cũ, chuyển sang NIO/NIO2. Chọn một kiểu cấu hình chứng thư nhất quán, bảo toàn SNI, trust store, mTLS, protocol và cipher đã được phê duyệt.
6. **Kiểm tra ở staging.** Khởi động Tomcat, đọc log nạp thư viện và handshake; kiểm tra hostname, chain, protocol, cipher, ALPN, OCSP và client cũ cần hỗ trợ.
7. **Đo tải và triển khai có kiểm soát.** So sánh CPU, latency, throughput và lỗi handshake. Triển khai theo từng instance hoặc nhóm nhỏ, theo dõi trước khi mở rộng.
8. **Giữ phương án quay lui.** Lưu cấu hình cũ, bộ thư viện tương ứng và phiên bản artifact. Chỉ quay lui khi có thể khôi phục cả cấu hình lẫn tập thư viện tương thích; không ghép thư viện native mới với Tomcat cũ nếu chưa xác minh tương thích.

## 8. Kiểm tra sau khi cấu hình

### 8.1 Xác minh KeyStore

Với cấu hình JSSE, dùng `keytool` để kiểm tra alias, loại chứng thư, thời hạn và chuỗi chứng thư:

~~~bash
"$JAVA_HOME/bin/keytool" -list -v   -keystore "$CATALINA_BASE/conf/server.p12"   -storetype PKCS12
~~~

Không đưa mật khẩu thật vào lịch sử shell hoặc log dùng chung. Nếu cần nhập mật khẩu, ưu tiên cơ chế nhập tương tác hoặc secret manager của môi trường.

### 8.2 Xác minh thư viện OpenSSL

Kiểm tra phiên bản OpenSSL của hệ điều hành là bước tham khảo:

~~~bash
openssl version -a
~~~

Kết quả lệnh này chưa chứng minh Tomcat đã nạp đúng thư viện đó. Tomcat có thể nạp một bản OpenSSL khác qua thư viện native hoặc loader path. Hãy đối chiếu log khởi động của Tomcat để xác định native library, phiên bản OpenSSL và SSL implementation thực tế.

Trên Linux, có thể kiểm tra dependency của thư viện native bằng công cụ hệ điều hành, ví dụ:

~~~bash
ldd /path/to/libtcnative-2.so
~~~

Nếu có dependency hiển thị `not found`, cần cài đúng thư viện hoặc sửa cấu hình loader trước khi khởi động lại. Trên Windows, dùng công cụ kiểm tra dependency DLL và xác nhận kiến trúc DLL khớp với tiến trình JVM.

### 8.3 Kiểm tra handshake từ client

Kiểm tra SNI, chuỗi chứng thư và kết quả xác minh:

~~~bash
openssl s_client   -connect app.example.com:8443   -servername app.example.com   -showcerts   -verify_return_error   -CAfile ca-bundle.pem
~~~

Kiểm tra riêng TLS 1.2 và TLS 1.3:

~~~bash
openssl s_client -connect app.example.com:8443   -servername app.example.com -tls1_2

openssl s_client -connect app.example.com:8443   -servername app.example.com -tls1_3
~~~

Kiểm tra ALPN:

~~~bash
openssl s_client -connect app.example.com:8443   -servername app.example.com   -alpn h2,http/1.1
~~~

Đọc phần kết quả để xác nhận protocol, cipher, chứng thư server, trạng thái xác minh và ALPN được chọn. Nếu OpenSSL CLI quá cũ để hỗ trợ TLS 1.3 hoặc ALPN, dùng một client hiện hành khác; lỗi của công cụ kiểm thử không tự chứng minh server thiếu tính năng.

Có thể kiểm tra HTTP từ client:

~~~bash
curl -v https://app.example.com/
~~~

Chỉ dùng `-k` trong bước chẩn đoán có chủ đích vì tùy chọn đó bỏ qua xác minh chứng thư. Một bài kiểm tra đạt yêu cầu phải xác minh được chuỗi chứng thư và hostname.

### 8.4 Kiểm tra trong Tomcat

Sau khi khởi động:

- Xem log để xác nhận Connector đã bind đúng port và SSL implementation mong muốn đã được khởi tạo.
- Kiểm tra cảnh báo về native library, dependency, certificate, private key và cipher.
- Gọi từng hostname SNI và endpoint mTLS nếu có.
- Kiểm tra HTTP/2 nếu hệ thống bật HTTP/2.
- Theo dõi lỗi handshake, số kết nối, CPU, heap và native memory trong thời gian tải đại diện.

Không chỉ dựa vào việc Tomcat khởi động thành công. Một Connector có thể khởi động nhưng vẫn không phục vụ đúng protocol, certificate hoặc hostname mà client cần.

## 9. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Tomcat không nạp được Tomcat Native | Sai đường dẫn loader, thiếu dependency, sai kiến trúc hoặc quyền file | Đọc log khởi động, kiểm tra dependency của DLL/SO, xác nhận 32/64 bit và quyền đọc |
| Không tìm thấy OpenSSL implementation | Phiên bản Tomcat không hỗ trợ class được cấu hình hoặc thư viện chưa được nạp | Đối chiếu class với tài liệu đúng nhánh Tomcat; kiểm tra native initialization |
| TLS handshake thất bại | Không có protocol/cipher chung, certificate sai hoặc client gửi SNI không đúng | Dùng `openssl s_client`, đọc alert và kiểm tra protocol, cipher, hostname |
| Private key không đọc được | Sai đường dẫn, quyền truy cập hoặc định dạng key không phù hợp | Kiểm tra user chạy Tomcat, quyền file, định dạng PEM/KeyStore và cặp key-certificate |
| Trả về sai certificate | SNI không khớp hoặc cấu hình mặc định đang được chọn | Kiểm tra `server_name` client gửi, tên `SSLHostConfig` và cấu hình mặc định |
| Chuyển sang JSSE làm OCSP ngừng hoạt động | OCSP trong Tomcat không hỗ trợ JSSE implementation hoặc kiểu cấu hình JSSE | Xác minh backend, cấu hình OpenSSL và thiết kế lại kiểm tra trạng thái chứng thư |
| TLS 1.3 không thương lượng được | JDK/OpenSSL hoặc client không hỗ trợ, hoặc protocol bị giới hạn | Kiểm tra phiên bản thực tế được nạp và thử handshake bằng client tương thích |
| HTTP/2 chuyển về HTTP/1.1 | ALPN không thương lượng được hoặc cấu hình HTTP/2 chưa đầy đủ | Kiểm tra kết quả ALPN, phiên bản TLS provider và cấu hình HTTP/2 |
| Lỗi sau nâng cấp Tomcat 10.1 | Cấu hình vẫn dùng APR HTTP/AJP Connector đã bị loại bỏ | Chuyển sang NIO/NIO2 và cấu hình lại SSL implementation |

Khi điều tra, phân loại lỗi theo ba lớp: Connector không khởi tạo, TLS provider không khởi tạo, hoặc handshake với client thất bại. Phân loại đúng giúp tránh thay certificate khi nguyên nhân thực tế là thư viện native không được nạp.

## 10. Nguyên tắc bảo trì an toàn

- Theo dõi bản vá của Tomcat, JDK, Tomcat Native, APR và OpenSSL. Một hệ thống dùng OpenSSL cần quy trình cập nhật thư viện native riêng, kể cả khi Tomcat không đổi phiên bản.
- Không dùng thư viện native lấy từ máy khác nếu chưa xác minh hệ điều hành, kiến trúc, ABI, JDK và phiên bản Tomcat tương thích.
- Không để private key có quyền đọc rộng. Hạn chế quyền thư mục chứa key và kiểm soát người có thể thay đổi cấu hình Connector.
- Gia hạn certificate trước thời điểm hết hạn; kiểm tra lại quyền đọc private key mới, alias và chuỗi intermediate sau khi gia hạn.
- Giữ cấu hình TLS theo baseline đã được kiểm duyệt. Mọi thay đổi protocol hoặc cipher cần được kiểm tra với tập client thực tế.
- Ghi nhận backend TLS và phiên bản provider trong inventory vận hành để nhóm xử lý sự cố biết Tomcat đang dùng JSSE hay OpenSSL.
- Nếu TLS được kết thúc ở load balancer, quản lý TLS policy tại điểm kết thúc đó và bảo vệ đường truyền từ proxy đến Tomcat theo mô hình mạng của hệ thống.

## 11. Tình huống thực hành

Một hệ thống đang chạy Tomcat cũ với cấu hình APR HTTP Connector và OpenSSL. Kế hoạch nâng cấp chuyển ứng dụng sang Tomcat 10.1. Nhóm vận hành muốn giữ TLS bằng OpenSSL vì đang dùng chứng thư PEM và cần kiểm tra OCSP cho client certificate.

Cách xử lý:

1. Ghi lại protocol, cipher, SNI, mTLS, OCSP, certificate chain và kết quả handshake hiện tại.
2. Xác nhận Tomcat Native tương thích với Tomcat 10.1, JDK và OpenSSL của môi trường mới.
3. Thay APR HTTP Connector bằng NIO hoặc NIO2 Connector.
4. Cấu hình OpenSSL implementation cho Connector và chuyển các thuộc tính chứng thư sang kiểu OpenSSL nhất quán.
5. Xác nhận build Tomcat Native có bật OCSP và cấu hình responder, chứng thư client đáp ứng yêu cầu.
6. Kiểm tra TLS 1.2, TLS 1.3, SNI, ALPN, mTLS và OCSP trong staging.
7. Đo tải và triển khai từng instance; theo dõi lỗi handshake và khả năng xác minh chứng thư.

Nếu không có yêu cầu đặc thù của OpenSSL, nhóm có thể đánh giá JSSE như phương án giảm phụ thuộc native. Tuy nhiên, vì tình huống này phụ thuộc OCSP trong Tomcat, việc chuyển sang JSSE cần được xem là thay đổi chức năng và phải có thiết kế thay thế được kiểm chứng.

## 12. Bài tập tự kiểm tra

1. Tomcat Native có vai trò gì trong quá trình xử lý TLS? Thành phần nào thực hiện mã hóa và giải mã?
2. Vì sao NIO Connector vẫn có thể sử dụng OpenSSL?
3. Nêu ba khác biệt vận hành giữa JSSE và OpenSSL qua Tomcat Native.
4. Khi nâng cấp lên Tomcat 10.1, cần xử lý thế nào nếu `server.xml` vẫn dùng `Http11AprProtocol`?
5. Tại sao lệnh `openssl version -a` trên máy chủ chưa đủ để xác nhận phiên bản OpenSSL mà Tomcat đang sử dụng?
6. Vì sao đổi từ OpenSSL sang JSSE có thể làm mất khả năng OCSP trong một cấu hình Tomcat?
7. Những phép đo nào cần giữ giống nhau khi benchmark hai backend TLS?
8. Nếu handshake thành công nhưng HTTP/2 không được thương lượng, cần kiểm tra thông tin nào?

## 13. Checklist trước khi đưa vào production

- [ ] Đã xác định chính xác Tomcat, JDK, Connector và SSL implementation.
- [ ] Đã xác minh thư viện native cùng các dependency và kiến trúc tương thích.
- [ ] Đã kiểm tra protocol, cipher, SNI, certificate chain và hostname.
- [ ] Đã kiểm tra mTLS, trust store và OCSP nếu hệ thống sử dụng.
- [ ] Đã kiểm tra ALPN và HTTP/2 nếu hệ thống bật HTTP/2.
- [ ] Private key được bảo vệ và Tomcat có đúng quyền truy cập.
- [ ] Đã thử tải đại diện và so sánh với baseline.
- [ ] Có cấu hình, thư viện và quy trình quay lui đã được xác minh.

## Tài liệu tham khảo

- [Apache Tomcat 10.1 – SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html)
- [Apache Tomcat 10.1 – HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)
- [Apache Tomcat 10.1 – APR/Native Library](https://tomcat.apache.org/tomcat-10.1-doc/apr.html)
- [Apache Tomcat – Migration Guide for 10.1.x](https://tomcat.apache.org/migration-10.1.html)
- [Apache Tomcat 11 – SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html)

Khi áp dụng vào hệ thống thật, luôn dùng tài liệu của đúng nhánh Tomcat đang triển khai. Các thuộc tính Connector, implementation class và khả năng TLS có thể thay đổi giữa các nhánh và giữa các bản cập nhật.

