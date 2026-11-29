# JSSE và implementation TLS native

Khi Apache Tomcat trực tiếp nhận HTTPS, Connector phải thực hiện bắt tay TLS, chọn chứng chỉ, xác minh các điều kiện bảo mật và mã hóa/giải mã dữ liệu trước khi HTTP request đi vào servlet container. Tomcat có thể thực hiện phần này bằng **JSSE của Java** hoặc bằng **OpenSSL được tích hợp thông qua một lớp tương thích JSSE**. Hai lựa chọn đều phục vụ cùng mục tiêu HTTPS nhưng khác về thư viện mã hóa, cách triển khai native, quản lý certificate và công cụ chẩn đoán.

Điểm rất dễ nhầm là **OpenSSL TLS implementation không đồng nghĩa với APR/Native HTTP Connector**. Các nhánh Tomcat hiện đại sử dụng HTTP Connector NIO/NIO2 với nhiều TLS implementation khác nhau. APR Connector kiểu cũ đã bị loại bỏ kể từ Tomcat 10.1, trong khi **OpenSSL thông qua Tomcat Native vẫn được hỗ trợ**. Với Tomcat 11 chạy trên môi trường phù hợp, còn có cách truy cập OpenSSL qua **Foreign Function & Memory (FFM) API từ Java 25**.

Bài học tập trung vào việc chọn và cấu hình đúng implementation, không coi "native luôn nhanh hơn" hay "có thư viện OpenSSL thì Tomcat chắc chắn đã dùng nó" là điều mặc định.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt giao thức TLS, Connector HTTP NIO/NIO2, JSSE, Java security provider và OpenSSL native.
- Mô tả đường đi của TLS handshake và dữ liệu HTTPS trước khi vào Coyote/Catalina.
- Xác định lớp `sslImplementationName` tương ứng với JSSE Java, Tomcat Native và Tomcat 11 FFM.
- Cấu hình TLS bằng Java keystore PKCS12 và PEM certificate/private key.
- Hiểu sự độc lập giữa **TLS implementation** và **configuration style** của `SSLHostConfig`/`Certificate`.
- Nhận diện vai trò của `AprLifecycleListener`, `OpenSSLLifecycleListener` và sự khác biệt với APR Connector đã bị loại bỏ.
- Giải thích mối liên hệ giữa SNI, ALPN, HTTP/2, mTLS, protocol/cipher policy và certificate trust.
- Kiểm chứng implementation đang chạy, chẩn đoán lỗi handshake, thư viện native, certificate và hiệu năng.
- Lập kế hoạch vận hành, xoay chứng chỉ và nâng cấp Tomcat/JDK/OpenSSL an toàn.

## 1. Tách ba tầng: HTTP Connector, TLS implementation và thư viện mã hóa

Tomcat không biến HTTPS thành một Servlet API mới. Request vẫn đi qua HTTP Connector và pipeline xử lý của Tomcat sau khi TLS đã giải mã thành bytes HTTP hợp lệ.

```text
Browser/HTTP client
     |
     | TCP + TLS records
     v
Tomcat HTTP Connector: Http11NioProtocol / Http11Nio2Protocol
     |
     +---- Socket/Endpoint điều phối I/O và TLS handshake
     |           |
     |           +---- Java JSSE implementation
     |           |          |
     |           |          +---- JDK JSSE/JCA/JCE provider
     |           |
     |           +---- OpenSSL implementation
     |                      |
     |                      +---- Tomcat Native (JNI/APR -> OpenSSL)
     |                      +---- Hoặc Tomcat 11 + Java 25 FFM -> OpenSSL
     |
     v
TLS được giải mã thành bytes của HTTP request
     |
     v
Coyote HTTP parser -> CoyoteAdapter -> Catalina
     |
     v
Engine / Host / Context / Filter / Servlet
```

| Thành phần | Vai trò chính | Không nên nhầm với |
|---|---|---|
| `Http11NioProtocol`, `Http11Nio2Protocol` | HTTP/TCP endpoint và xử lý request | Lựa chọn thư viện mã hóa TLS |
| `SSLImplementation` | Abstraction nội bộ của Tomcat để chọn backend TLS | Java `Security Provider` trong toàn JVM |
| `JSSEImplementation` | Dùng cơ chế JSSE của JDK | Một APR Connector độc lập |
| `OpenSSLImplementation` | Tích hợp OpenSSL dưới giao diện tương thích JSSE | Bắt buộc sử dụng `Http11AprProtocol` |
| `SSLHostConfig` và `Certificate` | Cấu hình TLS/certificate cho từng TLS virtual host | Quyết định tự động backend native hay Java |
| `AprLifecycleListener` | Khởi tạo/phát hiện Tomcat Native/OpenSSL | Làm APR HTTP Connector tồn tại trở lại |

Trong Tomcat, class `org.apache.tomcat.util.net.SSLImplementation` là extension point phục vụ TLS implementation. Nó không yêu cầu mọi ứng dụng phải tự cung cấp `SSLContext` hoặc tự viết code mã hóa trong servlet.

### 1.1. TLS handshake diễn ra trước servlet

Một lượt HTTPS thông thường có thể được nhìn như sau:

```text
Client                             Tomcat TLS endpoint
  |                                          |
  | ClientHello (TLS versions, SNI, ALPN)   |
  |----------------------------------------->|
  |                              Chọn SSLHostConfig/certificate
  | ServerHello, certificate, key exchange   |
  |<-----------------------------------------|
  | Kiểm tra hostname, CA, certificate       |
  | Xác lập khóa và hoàn tất TLS handshake   |
  |<========================================>|
  | HTTP/1.1 hoặc HTTP/2 bên trong TLS        |
  |----------------------------------------->|
  |                              Giải mã -> HTTP parser
  |                              -> Servlet request processing
  | HTTP response đã mã hóa                  |
  |<-----------------------------------------|
```

Sơ đồ rút gọn: số lượng message và thứ tự cụ thể phụ thuộc TLS 1.2/1.3, TLS session resumption, loại certificate và cấu hình client authentication. Servlet thông thường chỉ thấy request đã qua TLS; `request.isSecure()` hoặc thông tin TLS trong request attribute không thay thế việc xác minh kết nối thực tế ở lớp mạng.

## 2. JSSE là gì?

**Java Secure Socket Extension (JSSE)** là bộ API và implementation TLS trong nền tảng Java. Các interface và class tiêu biểu:

- `javax.net.ssl.SSLContext`: cấu hình ngữ cảnh TLS với key/trust manager và provider.
- `javax.net.ssl.SSLEngine`: TLS engine không gắn chặt với một socket blocking cụ thể, phù hợp I/O không đồng bộ.
- `javax.net.ssl.SSLSocket`: TLS socket API cho trường hợp socket-based.
- `javax.net.ssl.KeyManagerFactory`: lấy private key và certificate chain dùng cho server/client identity.
- `javax.net.ssl.TrustManagerFactory`: xác minh chain của peer mà ứng dụng quyết định phải tin cậy.
- `java.security.KeyStore`: abstraction lưu khóa/certificate; backend thường là PKCS12 hoặc keystore do provider hỗ trợ.

**Tên package `javax.net.ssl` vẫn đúng trên Tomcat 10/11.** Việc đổi `javax.servlet` thành `jakarta.servlet` là thay đổi API Servlet/Jakarta EE, không phải đổi namespace của Java Standard Edition TLS API.

### 2.1. Java security provider và TLS backend là hai khái niệm

JVM có danh sách `java.security.Provider` cung cấp thuật toán và implementation JCA/JCE/JSSE. Một JDK điển hình có provider TLS mặc định, nhưng doanh nghiệp có thể dùng provider khác để đáp ứng HSM hoặc yêu cầu tuân thủ.

Khi Tomcat chọn:

```text
org.apache.tomcat.util.net.jsse.JSSEImplementation
```

Tomcat sử dụng JSSE provider mặc định hoặc provider được cấu hình trong JVM. Tên `JSSEImplementation` **không đảm bảo luôn dùng cùng một thư viện mã hóa trên mọi JDK**. Kiểm tra JDK vendor, phiên bản, provider, cấu hình `java.security` và các chính sách disabled algorithms.

Tính năng TLS 1.3, ALPN, algorithm/provider availability và cipher suites phụ thuộc đồng thời vào Tomcat, JDK và security provider. Nâng cấp Java có thể thay đổi tập thuật toán được hỗ trợ hoặc bị vô hiệu hóa, dù `server.xml` không đổi.

### 2.2. Ưu điểm và hạn chế của JSSE JDK

| Ưu điểm | Lưu ý |
|---|---|
| Không cần Tomcat Native riêng để chạy HTTPS | Phụ thuộc mức hỗ trợ TLS của JDK/provider |
| Dễ đồng bộ với chính sách bảo mật JVM | Provider/JDK update có thể đổi cipher và disabled algorithms |
| Tích hợp Java KeyStore, TrustStore, HSM/provider phù hợp | Một số private key trong hardware/OS store chỉ truy cập qua provider cụ thể |
| Dễ chẩn đoán qua log JSSE của JDK | Debug handshake rất lớn, cần quản lý dữ liệu nhạy cảm |
| Deployment thường đơn giản hơn OpenSSL native | Không mặc nhiên nhanh hơn ở mọi workload |

JSSE là lựa chọn mặc định dễ dự đoán khi ứng dụng không có yêu cầu đặc biệt về OpenSSL, provider hay hiệu năng đã đo được.

## 3. OpenSSL qua Tomcat Native là gì?

Apache Tomcat Native là thư viện native tùy chọn. Trên các nền tảng được hỗ trợ, nó kết nối Tomcat với OpenSSL qua lớp native/JNI. Với Connector NIO hoặc NIO2, Tomcat vẫn dùng mô hình HTTP endpoint của Java, nhưng TLS records và các thao tác mật mã có thể do OpenSSL xử lý.

Implementation thường được cấu hình bằng:

```text
org.apache.tomcat.util.net.openssl.OpenSSLImplementation
```

Các lợi ích có thể bao gồm lựa chọn tính năng/thuật toán OpenSSL, tận dụng khả năng tối ưu của thư viện native hoặc sự nhất quán với hạ tầng dùng OpenSSL. Tuy nhiên, bạn phải quản lý thêm:

- Phiên bản `tomcat-native` tương thích với bản Tomcat đang chạy.
- Phiên bản OpenSSL, bản vá bảo mật, chính sách crypto và ABI tương ứng.
- Thư viện native được tìm thấy qua đường dẫn nạp thư viện của hệ điều hành/JVM.
- Kiến trúc CPU, OS, quyền đọc thư viện và phụ thuộc runtime.
- Cách deploy, rollback và kiểm thử sau khi thay Java/Tomcat/OpenSSL.

### 3.1. Không nhầm với APR/Native HTTP Connector

Các bản Tomcat cũ từng có `org.apache.coyote.http11.Http11AprProtocol` và APR-specific HTTP/AJP Connectors. Các connector này đã deprecated trên Tomcat 10.0 và **bị loại bỏ trong Tomcat 10.1**. Đây không có nghĩa OpenSSL support bị loại bỏ.

| Cách kết hợp | Tomcat 9/10.0 lịch sử | Tomcat 10.1/11 |
|---|---|---|
| NIO HTTP + JSSE JDK TLS | Có | Có |
| NIO/NIO2 HTTP + OpenSSL qua Tomcat Native | Có | Có |
| APR/Native HTTP Connector (`Http11AprProtocol`) | Legacy/deprecated | **Đã loại bỏ** |
| OpenSSL qua Java FFM thay vì JNI | Không phải lựa chọn chuẩn trong các nhánh đó | **Tomcat 11 + Java 25+** theo tài liệu phiên bản |

Khi nâng cấp một `server.xml` cũ chứa `Http11AprProtocol`, hãy chuyển `protocol` sang `Http11NioProtocol` hoặc `Http11Nio2Protocol`, sau đó cấu hình `sslImplementationName` tương ứng. Chỉ copy các thuộc tính cũ của APR sang NIO mà không đọc lại tài liệu mới có thể dẫn đến tham số bị bỏ qua hoặc lỗi khởi động.

### 3.2. Listener khởi tạo native

Khi sử dụng Tomcat Native, trong phần `Server` của `server.xml` có thể khai báo:

```xml
<Listener className="org.apache.catalina.core.AprLifecycleListener" />
```

Listener hỗ trợ việc khởi tạo/phát hiện thư viện native. Nếu native library được tải và được cấu hình phù hợp, Tomcat có thể tự chọn OpenSSL backend cho Connector. Có thể **chủ động ghim implementation** trên từng Connector để tránh thay đổi backend ngoài ý muốn.

Chỉ thêm listener không bảo đảm rằng thư viện native đã hiện diện hay hoạt động: phải kiểm tra log khởi động và xác minh backend thực tế. Môi trường có Java 25/OpenSSL FFM có cơ chế listener khác (mục 4).

## 4. OpenSSL qua Java FFM trên Tomcat 11

Tài liệu Tomcat 11 mô tả một con đường khác để sử dụng OpenSSL: **Foreign Function & Memory API** của Java 25+. Cơ chế này cho phép gọi native functions của OpenSSL mà không dùng đúng lớp JNI/Tomcat Native như cách truyền thống.

Tên implementation theo tài liệu Tomcat 11:

```text
org.apache.tomcat.util.net.openssl.panama.OpenSSLImplementation
```

Listener tương ứng trong `server.xml`:

```xml
<Listener className="org.apache.catalina.core.OpenSSLLifecycleListener" />
```

Đây là **tính năng phụ thuộc nhánh Tomcat/JDK**, không phải tên implementation dùng được cho mọi Tomcat 10.1 hoặc mọi JDK 17/21. Cần kiểm tra Java version, thư viện OpenSSL có sẵn, chính sách native access và yêu cầu của bản Tomcat đang chạy. Nếu một triển khai trên Java 17/21 không có môi trường native thích hợp, sử dụng JSSE JDK là phương án bình thường, không phải lỗi.

### 4.1. So sánh hai đường OpenSSL

| Tiêu chí | Tomcat Native/JNI | Tomcat 11 Java FFM |
|---|---|---|
| TLS engine | OpenSSL | OpenSSL |
| Cầu nối Java → native | `tomcat-native` / JNI, tích hợp APR | Java FFM API |
| Implementation class | `org.apache.tomcat.util.net.openssl.OpenSSLImplementation` | `org.apache.tomcat.util.net.openssl.panama.OpenSSLImplementation` |
| Listener | `AprLifecycleListener` | `OpenSSLLifecycleListener` |
| Yêu cầu | Tomcat Native/OpenSSL tương thích | Tomcat 11 và Java 25+, OpenSSL phù hợp |
| Lợi ích cần chứng minh | Tính năng, tương thích và hiệu năng | Tính năng, tương thích và hiệu năng |

FFM **không** đồng nghĩa TLS được thực hiện hoàn toàn trong Java. Nó vẫn gọi OpenSSL native. Hãy theo dõi thay đổi của nhánh Tomcat và JDK cụ thể trước khi thiết kế production mới dựa trên FFM.

## 5. Tomcat chọn TLS implementation như thế nào?

`sslImplementationName` là thuộc tính của Connector NIO/NIO2. Ba lớp thường gặp:

| `sslImplementationName` | Backend | Điều kiện |
|---|---|---|
| `org.apache.tomcat.util.net.jsse.JSSEImplementation` | JSSE của JDK | Có JSSE provider phù hợp |
| `org.apache.tomcat.util.net.openssl.OpenSSLImplementation` | OpenSSL qua Tomcat Native | Native library/OpenSSL load được |
| `org.apache.tomcat.util.net.openssl.panama.OpenSSLImplementation` | OpenSSL qua FFM | Tomcat 11 + Java 25+ và OpenSSL đáp ứng yêu cầu |

Nếu **không** chỉ định `sslImplementationName`, Tomcat có thể tự chọn implementation dựa vào TLS backend khả dụng và listener/native initialization. Khi không có native hoặc FFM, JSSE JDK là lựa chọn thông thường. Khi OpenSSL native đã được phát hiện, default có thể chuyển sang OpenSSL.

Điều này làm hai máy có cùng `server.xml` nhưng khác môi trường native **chạy hai TLS backend khác nhau**. Nếu cần tái lập cấu hình để so sánh hiệu năng, đáp ứng kiểm toán hoặc sử dụng HSM/Windows certificate store, nên ghim backend và ghi lại kết quả xác minh.

### 5.1. Không trộn tên protocol và TLS implementation

```xml
<!-- HTTP protocol/endpoint = NIO, TLS implementation = Java JSSE -->
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation"
           SSLEnabled="true">
    ...
</Connector>
```

Trong snippet, `protocol` chọn cách xử lý HTTP socket; `sslImplementationName` chọn TLS backend. NIO cũng có thể dùng OpenSSL, và NIO2 cũng có thể dùng JSSE JDK. Không suy đoán TLS implementation chỉ bằng giá trị `protocol="HTTP/1.1"`.

## 6. Cấu hình JSSE JDK bằng PKCS12 keystore

Đây là ví dụ tối giản cho Tomcat 10.1/11 sử dụng HTTPS trực tiếp. Trong `$CATALINA_BASE/conf/server.xml`, bên trong Service, đặt một Connector NIO:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true"
           sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate type="RSA"
                     certificateKeystoreType="PKCS12"
                     certificateKeystoreFile="conf/tls/site.p12"
                     certificateKeystorePassword="REPLACE_WITH_MANAGED_SECRET"
                     certificateKeyAlias="site" />
    </SSLHostConfig>
</Connector>
```

**Đây là cấu hình minh họa.** File `conf/tls/site.p12` và alias `site` phải tồn tại, chứa private key cùng certificate chain đúng host; password phải được cung cấp bằng quy trình quản lý secret được kiểm soát, không commit literal secret vào Git. `type="RSA"` cần khớp loại certificate mà bạn triển khai; có thể dùng EC certificate với cấu hình tương ứng.

| Thành phần | Vai trò |
|---|---|
| `SSLEnabled="true"` | Bật TLS cho Connector |
| `scheme="https"` / `secure="true"` | Cho ứng dụng nhìn đúng thông tin request HTTPS; không tự tạo mã hóa nếu `SSLEnabled` không bật |
| `sslImplementationName` | Ghim JSSE JDK thay vì để Tomcat tự chọn |
| `SSLHostConfig` | Tập cấu hình TLS cho một TLS virtual host |
| `protocols` | Hạn chế phiên bản TLS có thể đàm phán |
| `Certificate` | Xác định certificate/private key của server |
| `certificateKeystoreFile` | Java keystore chứa identity |
| `certificateKeyAlias` | Chọn đúng entry khi keystore có nhiều khóa |

Đặt `protocols="TLSv1.2,TLSv1.3"` là chính sách cơ sở cho lab hiện đại; tương thích TLS 1.3 còn phụ thuộc JDK/provider. Trong production phải kiểm tra danh sách client thật và chính sách tổ chức. Không bật lại SSLv3/TLS 1.0/TLS 1.1 chỉ để khắc phục một client lỗi thời mà chưa đánh giá rủi ro.

### 6.1. Tạo certificate cho môi trường lab bằng keytool

Ví dụ command dành riêng cho lab trên JDK có `keytool`:

```bash
keytool -genkeypair \
  -alias site \
  -keyalg RSA -keysize 3072 \
  -validity 30 \
  -storetype PKCS12 \
  -keystore site.p12 \
  -dname "CN=localhost, OU=Lab, O=Example, C=VN" \
  -ext "SAN=dns:localhost,ip:127.0.0.1"

keytool -list -v -storetype PKCS12 -keystore site.p12
```

`keytool` yêu cầu mật khẩu qua prompt; không gõ mật khẩu production vào command line/shell history. Self-signed certificate **không đủ tin cậy cho production**. Browser hoặc `curl` có thể không chấp nhận trừ khi certificate/CA được thêm vào trust store kiểm thử. Với public endpoint, dùng certificate được cấp bởi CA tin cậy, đúng Subject Alternative Name, đủ intermediate chain và có kế hoạch gia hạn.

### 6.2. Keystore khác PKCS12

JSSE/JCA cũng có thể sử dụng JKS, DKS, keystore của hệ điều hành hoặc HSM tùy provider/JDK. Ví dụ Windows `Windows-MY-LOCALMACHINE` không bắt buộc có file PKCS12. Khi private key nằm trong Windows certificate store và không xuất được thành bytes, các OpenSSL implementation có thể **không sử dụng được khóa đó**. Khi ấy hãy ghim `JSSEImplementation` và kiểm tra quyền truy cập private key của tài khoản chạy Tomcat.

Không copy một `certificateKeystoreFile` có chứa private key giữa nhiều máy mà không có quản lý truy cập, audit, bảo vệ backup và rotation.

## 7. Cấu hình OpenSSL qua Tomcat Native bằng PEM

Nếu đã cài Tomcat Native/OpenSSL đúng phiên bản và đã xác minh thư viện được nạp, Connector NIO có thể dùng backend OpenSSL:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true"
           sslImplementationName="org.apache.tomcat.util.net.openssl.OpenSSLImplementation">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate type="RSA"
                     certificateFile="conf/tls/site-cert.pem"
                     certificateKeyFile="conf/tls/site-key.pem"
                     certificateChainFile="conf/tls/site-chain.pem" />
    </SSLHostConfig>
</Connector>
```

Các file tương đối tính theo `CATALINA_BASE`. Certificate file chứa server certificate; key file chứa private key tương ứng; chain file chứa các intermediate certificate **không lặp server certificate**. Nếu chọn cách dùng full chain trong certificate file, hãy kiểm tra quy tắc parser của version Tomcat cụ thể và tránh cấp trùng chain ở hai nơi.

Đặt quyền OS sao cho chỉ tài khoản dịch vụ Tomcat có quyền đọc private key và người vận hành có quyền quản lý/rotate. Không để certificate private key trong WAR hoặc trên thư mục static content của webapp. Cũng không truyền trực tiếp secret cho shell qua command line nếu có cách an toàn hơn.

### 7.1. Native hỗ trợ Java keystore không?

**Có thể.** Điểm quan trọng là Tomcat phân biệt:

1. **TLS implementation:** JSSE Java hay OpenSSL.
2. **Configuration style:** thuộc tính kiểu JSSE (keystore/truststore) hay kiểu OpenSSL (PEM file/key/CA).

Tomcat cố gắng hỗ trợ cả hai kiểu cấu hình với các TLS Connector hiện đại. Sử dụng `OpenSSLImplementation` không đồng nghĩa bạn bắt buộc phải đặt PEM; sử dụng JSSE JDK cũng không có nghĩa mọi cấu hình PEM bị cấm. Nhưng **không trộn một thuộc tính keystore JSSE và private-key PEM thuộc cùng nhóm cấu hình**, ví dụ vừa đặt `certificateKeystoreFile` vừa thêm `certificateKeyFile` trong cùng `Certificate`. Hành vi chuyển đổi giữa hai style còn phụ thuộc provider và key type; hãy xác minh sau khi triển khai.

Các thuộc tính trust có nhóm riêng so với nhóm certificate/key. Tài liệu Connector nêu rõ quy tắc nhất quán theo nhóm, không phải quy tắc "toàn bộ Connector phải chỉ chứa JSSE hoặc chỉ chứa OpenSSL".

### 7.2. OpenSSLConf: chỉ dùng khi thật sự cần

Tomcat hỗ trợ khai báo `OpenSSLConf` và `OpenSSLConfCmd` bên trong `SSLHostConfig` khi OpenSSL backend được chọn. Những lệnh này dùng OpenSSL `SSL_CONF` API và có thể **override** một số cấu hình đã đặt ở `SSLHostConfig`/`Certificate`.

Chỉ sử dụng khi tính năng chưa thể cấu hình qua thuộc tính chuẩn của Tomcat, và phải đối chiếu tài liệu OpenSSL đang được nạp. Nếu chọn JSSE JDK, `OpenSSLConf` không có tác dụng như bạn mong đợi. Tránh copy lệnh native từ blog cũ sang production mà không kiểm tra sự khác biệt OpenSSL 1.1.1/3.x và chính sách bảo mật hiện tại.

## 8. Cài đặt và nhận diện thư viện Tomcat Native

Trên Linux, Tomcat Native sử dụng native library có liên hệ với APR/OpenSSL; trên Windows có các binary Tomcat Native tương ứng. Quy trình thực tế khác nhau theo bản phân phối OS, package Tomcat và CPU architecture.

Kiểm tra theo thứ tự:

1. Xác định **version chính xác** của Tomcat và Java đang chạy, không chỉ tên package dự kiến.
2. Chọn Tomcat Native version tương thích với nhánh Tomcat hiện hành; lấy từ nguồn đáng tin cậy.
3. Đảm bảo OpenSSL version được hỗ trợ, đã vá CVE và phù hợp chính sách mã hóa.
4. Cài native library và dependencies theo tài liệu của platform, không tự chép `.dll`/`.so` không rõ nguồn.
5. Cấu hình `AprLifecycleListener` hoặc cách bật OpenSSL được bản Tomcat đó hỗ trợ.
6. Restart **đúng instance**, đọc startup log để biết native có được load và OpenSSL được khởi tạo không.
7. Nếu ghim `OpenSSLImplementation`, xác minh Connector thực sự start và nhận handshake.

`openssl version -a` cho biết version của **OpenSSL command-line binary**, không chứng minh JVM Tomcat đã nạp đúng thư viện OpenSSL đó. Cần đối chiếu log của Tomcat, đường dẫn native library thực sự được load và kết quả kiểm thử Connector.

### 8.1. Khi native không load được

Triệu chứng có thể là native library không tìm thấy, sai bitness/architecture, dependency thiếu, ABI không tương thích, quyền file bị chặn hoặc OpenSSL library không đáp ứng version cần thiết. Khi không chỉ định `sslImplementationName`, Tomcat có thể dùng JSSE fallback tùy cấu hình; khi **ghim** native implementation không tồn tại, Connector có thể không khởi tạo.

Không khắc phục bằng cách gỡ cấu hình TLS, tắt xác minh certificate hoặc giảm phiên bản protocol. Nếu cần tiếp tục dịch vụ trong khi điều tra, có thể chuyển có chủ đích sang `JSSEImplementation` bằng cấu hình đã kiểm thử rồi restart phù hợp. Ghi lại lý do và thay đổi backend trong runbook.

## 9. SSLHostConfig, SNI và certificate selection

Một HTTPS Connector có thể phục vụ nhiều hostname. Trong TLS handshake, client thường gửi **SNI (Server Name Indication)** để server chọn certificate/`SSLHostConfig` tương ứng trước khi HTTP request được giải mã.

Ví dụ hai virtual host TLS dùng cùng Connector:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           defaultSSLHostConfigName="api.example.test"
           sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation">
    <SSLHostConfig hostName="api.example.test"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate certificateKeystoreFile="conf/tls/api.p12"
                     certificateKeystoreType="PKCS12"
                     certificateKeystorePassword="REPLACE_API_SECRET"
                     type="RSA" />
    </SSLHostConfig>
    <SSLHostConfig hostName="admin.example.test"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate certificateKeystoreFile="conf/tls/admin.p12"
                     certificateKeystoreType="PKCS12"
                     certificateKeystorePassword="REPLACE_ADMIN_SECRET"
                     type="RSA" />
    </SSLHostConfig>
</Connector>
```

`defaultSSLHostConfigName` phải khớp một `hostName` đã khai báo. Nếu client không gửi SNI hoặc gửi hostname không khớp, default SSL host sẽ được dùng; certificate default có thể không phù hợp hostname khách gọi, dẫn tới lỗi hostname verification phía client. SNI **không thay thế Host header routing** của Tomcat sau khi HTTP đã giải mã.

Một `SSLHostConfig` có thể cung cấp nhiều certificate khác loại (ví dụ RSA và EC) khi phiên bản/implementation cho phép. Không đặt hai Certificate có cùng type dưới một host một cách tùy tiện; việc chọn certificate tùy handshake, supported signature algorithms và cấu hình.

### 9.1. ALPN và HTTP/2

**ALPN (Application-Layer Protocol Negotiation)** là extension TLS để client/server chọn protocol ứng dụng, ví dụ `h2` hoặc `http/1.1`. TLS implementation cung cấp cơ chế đàm phán, còn HTTP/2 phải được bật và xử lý bởi HTTP Connector.

Ví dụ:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <SSLHostConfig>
        <Certificate certificateKeystoreFile="conf/tls/site.p12"
                     certificateKeystorePassword="REPLACE_WITH_SECRET"
                     type="RSA" />
    </SSLHostConfig>
    <UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
```

Việc có `UpgradeProtocol` không tự bảo đảm HTTP/2 hoạt động trên mọi JDK/provider. Kiểm tra ALPN và cipher/TLS version mà client/server hỗ trợ. NIO/NIO2 với JSSE Java trên JDK hiện đại có thể chạy HTTP/2; không còn đúng khi nói **bắt buộc** cài native chỉ để có HTTP/2.

## 10. mTLS: khác biệt giữa server certificate và client trust

TLS server bình thường xuất trình certificate để client xác thực danh tính máy chủ. Với **mutual TLS (mTLS)**, server còn yêu cầu client xuất trình certificate và xác minh chain của client. Khái niệm quan trọng:

- **Key material của server:** private key và certificate chain được cấu hình qua `Certificate`.
- **Trust material của server:** tập CA/certificate tin cậy để kiểm tra **client** khi dùng mTLS.
- **Trust material của client:** CA được client tin tưởng để xác minh **server**; cấu hình này nằm ở client, không phải `truststoreFile` của Tomcat.

Ví dụ mô tả một SSLHostConfig dùng JSSE-style truststore:

```xml
<SSLHostConfig protocols="TLSv1.2,TLSv1.3"
               certificateVerification="required"
               truststoreType="PKCS12"
               truststoreFile="conf/tls/client-ca-trust.p12"
               truststorePassword="REPLACE_TRUSTSTORE_SECRET">
    <Certificate certificateKeystoreType="PKCS12"
                 certificateKeystoreFile="conf/tls/server.p12"
                 certificateKeystorePassword="REPLACE_SERVER_SECRET"
                 type="RSA" />
</SSLHostConfig>
```

`certificateVerification="required"` sẽ yêu cầu certificate hợp lệ từ client theo chính sách trust đã thiết lập. `optional` chỉ yêu cầu nếu client muốn cung cấp; `none` là mặc định cho phần lớn HTTPS công khai. Tomcat còn có `optionalNoCA` ở những backend có hỗ trợ nhưng nó làm thay đổi kiểm tra CA, không phù hợp để dùng tùy tiện cho production.

Với OpenSSL configuration style, trust source có thể là `caCertificateFile` hoặc `caCertificatePath`. **Không** giả định cấu hình JSSE `truststoreFile` và OpenSSL `caCertificateFile` là hai biến có thể dùng song song vô điều kiện; chọn style tương thích, kiểm tra nhóm thuộc tính trust và kết quả handshake.

Lưu ý mTLS ở cấp Connector có thể ảnh hưởng toàn bộ virtual host/port, không chỉ một servlet. Với một số use case, `CLIENT-CERT` security constraint có thể tương tác với việc yêu cầu client cert. Phải thử nghiệm với client có chứng chỉ đúng, không có chứng chỉ và chứng chỉ từ CA không được tin cậy.

## 11. Cipher suites và protocol policy

Tomcat 10.1/11 cho phép cấu hình protocol ở `SSLHostConfig.protocols` và cipher settings tương ứng. Một số tên thuộc tính cần phân biệt:

| Thuộc tính | Ý nghĩa |
|---|---|
| `protocols` | Các phiên bản TLS được bật, ví dụ `TLSv1.2,TLSv1.3` |
| `ciphers` | Chọn cipher suites của TLS 1.2 trở xuống theo quy tắc Tomcat/OpenSSL notation |
| `cipherSuites` | Chọn cipher suites dành cho TLS 1.3 |
| `honorCipherOrder` | Ảnh hưởng thứ tự ưu tiên theo hỗ trợ của backend |
| `certificateVerification` | Chính sách yêu cầu client certificate |
| `OpenSSLConf` | Cấu hình native OpenSSL đặc biệt, có thể override thuộc tính khác |

Không copy chuỗi cipher cũ như `HIGH:!aNULL:...` từ một blog và kết luận mọi TLS1.3 cipher đã được áp dụng. TLS 1.3 sử dụng tập cipher riêng, và provider JDK có cơ chế disabled algorithms của JVM. Khi chọn cipher không được backend hỗ trợ, Tomcat có thể bỏ qua giá trị và ghi warning lúc khởi động.

Quy trình khuyến nghị:

1. Bắt đầu từ mặc định an toàn của Tomcat/JDK đã cập nhật.
2. Chỉ custom cipher khi có yêu cầu tương thích, compliance hoặc lý do đo được.
3. Test TLS 1.2/1.3, danh sách cipher thực đàm phán, certificate algorithm và ALPN.
4. Đảm bảo không vô tình bật suite yếu hoặc bỏ hết cipher chung với client.
5. Test lại sau khi cập nhật OpenSSL/JDK: default/provider behavior có thể đổi.

## 12. Kiểm chứng TLS thực tế bằng OpenSSL và curl

**Không coi startup thành công là đủ.** Phải kiểm tra backend được chọn trong log và thử handshake từ một client thật.

### 12.1. Lệnh kiểm tra TLS và certificate

Trong môi trường lab (thay hostname/port theo thực tế):

```bash
# Kiểm tra TLS 1.3, certificate và SNI
openssl s_client -connect localhost:8443 \
  -servername localhost -tls1_3 -showcerts

# Kiểm tra TLS 1.2 và ALPN
openssl s_client -connect localhost:8443 \
  -servername localhost -tls1_2 -alpn h2,http/1.1

# Nếu đã có CA tin cậy để xác minh server:
openssl s_client -connect api.example.test:8443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -CAfile ca-for-test.pem

# Xem ngày hết hạn/issuer của certificate PEM
openssl x509 -in site-cert.pem -noout -dates -subject -issuer
```

`s_client` có thể hiển thị certificate chain hoặc thông tin verification ngay cả khi kết nối cuối cùng không hợp lệ; hãy đọc **verify return code**, negotiated protocol/cipher và ALPN. Cờ `-servername` quan trọng để kiểm tra đúng SNI virtual host. Đừng coi một handshake thành công với `-verify_hostname` không đặt là chứng minh hostname hợp lệ.

### 12.2. Kiểm tra HTTP bên trong TLS

```bash
# Certificate do CA lab cấp; curl sẽ kiểm tra hostname và trust.
curl --verbose --cacert ca-for-test.pem \
  https://localhost:8443/

# Khi đã bật HTTP/2 ở Connector và client hỗ trợ:
curl --verbose --http2 --cacert ca-for-test.pem \
  https://localhost:8443/
```

Nếu lab dùng self-signed certificate, `ca-for-test.pem` cần chứa đúng certificate/CA phù hợp. **Không dùng `curl -k` hoặc `--insecure` để xác nhận cấu hình production an toàn**; các cờ đó bỏ qua kiểm tra certificate của client và che giấu lỗi trust/hostname.

### 12.3. Xác định Tomcat dùng backend nào

Kết hợp ba nguồn bằng chứng:

1. `server.xml`: giá trị `sslImplementationName` tường minh hay tự chọn.
2. Startup logs: Tomcat Native/OpenSSL loaded/init hoặc JSSE được chọn, lỗi khi nạp native.
3. Kết quả TLS handshake thực tế: protocol, cipher, certificate chain, ALPN và mTLS.

Một client nhìn thấy TLS 1.3 hoặc ECDHE **không thể tự xác định** server dùng JSSE JDK hay OpenSSL native: hai backend có thể hỗ trợ cùng protocol/cipher. Vì vậy dùng config/log/JVM instrumentation khi cần chứng minh implementation, không suy từ `openssl s_client` đơn lẻ.

## 13. Chẩn đoán lỗi handshake và khởi động Connector

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Connector không bind/listen 8443 | Port xung đột, lỗi config hoặc không đọc được private key | Đọc log startup; kiểm tra process đang giữ port |
| `ClassNotFoundException` với OpenSSL implementation | Chọn class không có trong version, native/FFM setup sai | Kiểm tra nhánh Tomcat và Java, ghim backend hợp lệ |
| Native library not found | Sai library path, thiếu DLL/.so, sai architecture | Kiểm tra paths, quyền và dependencies |
| UnsatisfiedLinkError / symbol lookup | Tomcat Native/OpenSSL không tương thích ABI hoặc version | Dùng native binary đúng bản và cập nhật theo vendor |
| `Keystore was tampered with` / wrong password | Sai mật khẩu, file keystore hoặc store type | Kiểm tra file, alias, type và secret injection |
| `No available certificate` | Alias không tồn tại, key không dùng được, chain/key mismatch | Kiểm tra keystore/PEM, EKU và private key |
| `handshake_failure` | Không có protocol/cipher/signature algorithm chung | So sánh TLS versions, cipher lists, certificate algorithms |
| `protocol_version` | Client/server không có TLS version chung | Nâng client/JDK; không bật TLS cũ tùy tiện |
| `unknown_ca` | Client không tin CA server hoặc server không tin CA client trong mTLS | Kiểm tra riêng chain/trust hai phía |
| `bad_certificate` / `certificate_required` | Certificate client sai hoặc mTLS required | Kiểm tra truststore, EKU, validity và client cert |
| Hostname mismatch | SAN không khớp host, sai SNI hoặc default certificate | Kiểm tra SNI, `SSLHostConfig.hostName` và SAN |
| HTTP/2 không được chọn | Chưa có HTTP/2 UpgradeProtocol/ALPN hoặc provider hạn chế | Kiểm tra NIO, JDK/provider và client ALPN |
| Native chậm hơn JSSE | Overhead/cipher/CPU khác, workload chưa tương đồng | Benchmark công bằng cùng TLS policy, cert và tải |

### 13.1. Bật log JSSE có kiểm soát

Để chẩn đoán JSSE Java trên staging, JVM có thể nhận:

```text
-Djavax.net.debug=ssl,handshake
```

Đây là cờ **JDK JSSE diagnostics**, không phải công tắc log đầy đủ tương đương cho mọi OpenSSL native handshake. Log có thể rất lớn và chứa thông tin nhạy cảm trong transcript/certificate; chỉ bật có thời hạn, giới hạn quyền truy cập rồi tắt sau khi xử lý.

Theo dõi log Tomcat cho TLS Connector/Endpoint và native lifecycle theo logging configuration của hệ thống. Khi gặp exception, tìm **nguyên nhân đầu tiên** tại thời điểm Connector khởi động hoặc handshake thất bại, không chỉ dòng `handshake_failure` ở cuối chuỗi lỗi.

### 13.2. Lỗi Windows Certificate Store

Trong một số Windows certificate store, private key không được Java provider xuất ra dạng encoded. JSSE Java có thể dùng khóa thông qua SunMSCAPI/keystore provider, nhưng OpenSSL không thể luôn truy cập cùng khóa. Triệu chứng thường xuất hiện khi server thay implementation sang OpenSSL tự động sau khi cài native library.

Giải pháp là ghim:

```xml
sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation"
```

và kiểm tra tài khoản chạy Tomcat có quyền với certificate private key. Không cố export key từ HSM/Windows Store nếu chính sách cấm hoặc làm giảm mức bảo vệ.

## 14. TLS termination ở reverse proxy: Tomcat có cần native không?

Nhiều hệ thống sử dụng Nginx, Apache HTTP Server, Envoy hoặc load balancer để kết thúc TLS ở phía trước Tomcat:

```text
Client ====== HTTPS ======> Reverse proxy
                                |
                                | HTTP nội bộ hoặc HTTPS/mTLS nội bộ
                                v
                            Tomcat Connector
                                |
                                v
                            Servlet
```

Nếu proxy **đã giải mã TLS** và chỉ gửi HTTP thường tới Tomcat, việc chọn JSSE/OpenSSL ở Tomcat **không ảnh hưởng trực tiếp tới TLS giữa browser và proxy**. Vì vậy không cần cài Tomcat Native chỉ để "tăng tốc HTTPS client" nếu handshake xảy ra hoàn toàn ở proxy.

Tuy nhiên, kết nối proxy → Tomcat có thể vẫn cần HTTPS hoặc mTLS nếu đi qua mạng không tin cậy/khác vùng an ninh. Trong trường hợp đó Tomcat lại cần TLS Connector ở đoạn nội bộ. Cần xác định rõ nơi terminate TLS và ai chịu trách nhiệm certificate, client authentication, cipher policy và rotation.

Các header `Forwarded`/`X-Forwarded-Proto`, `RemoteIpValve`, `proxyName`, `proxyPort` hay `scheme/secure` chỉ giúp Tomcat nhận biết external request scheme khi được cấu hình đúng. **Chúng không mã hóa đường truyền nội bộ.** Chỉ tin proxy headers từ proxy đáng tin cậy; không để client Internet tự gửi header mà ứng dụng sử dụng như bằng chứng HTTPS hoặc địa chỉ IP thật.

## 15. Hiệu năng: đo trước khi chọn native

Không có quy tắc tổng quát "OpenSSL luôn nhanh hơn JSSE" hoặc "JSSE luôn nhẹ hơn native". Kết quả phụ thuộc:

- JDK/OpenSSL version, cờ biên dịch, CPU instruction acceleration (AES-NI, crypto extensions).
- TLS 1.2/1.3, cipher suite, RSA/ECDSA, key size, certificate chain.
- Tỷ lệ full handshake và session resumption, HTTP/2 connection reuse.
- Số kết nối mở mới, số request/connection, payload size và mức độ concurrency.
- Chi phí native boundary, memory buffers, GC và scheduling của NIO/NIO2.
- Nơi terminate TLS (Tomcat hay proxy), JDK security provider và các extension TLS.

### 15.1. Thiết kế benchmark công bằng

1. Cố định phần cứng/VM, Tomcat/JDK, app, keystore/certificate và TLS policy.
2. Chạy baseline JSSE JDK trên NIO.
3. Thay **duy nhất TLS implementation** sang OpenSSL Native; xác minh đã load thành công.
4. Nếu Tomcat 11/Java 25 hỗ trợ, thêm nhánh FFM trên staging có cấu hình tương đương.
5. Test workload handshake-heavy và workload nhiều request trên connection tái sử dụng.
6. Theo dõi throughput, p50/p95/p99, CPU, native memory, heap, GC, handshake errors và disconnect rate.
7. Kiểm tra protocol/cipher/certificate thực đàm phán giống nhau; không so hai cấu hình bảo mật khác mức.
8. Lặp lại với dữ liệu đủ lớn và chọn backend có lợi ích đo được cùng chi phí vận hành chấp nhận được.

`maxThreads`, `maxConnections` và `acceptCount` là các giới hạn điều phối kết nối/request của Connector, không phải nút “tăng tốc mã hóa” trực tiếp. Tăng những giá trị này có thể làm quá tải CPU/heap hoặc upstream khi TLS handshake đang nghẽn.

## 16. Nâng cấp và rotation certificate

TLS implementation và certificate đều có vòng đời vận hành. Khi cập nhật:

- Nâng OpenSSL: xác minh ABI, cipher/provider behavior, security policy và Tomcat Native compatibility; lên kế hoạch restart.
- Nâng JDK: kiểm tra JSSE disabled algorithms, TLS 1.3/ALPN, keystore provider và HSM/OS integration.
- Nâng Tomcat: đọc migration notes về Connector, SSLHostConfig, certificate attributes và backend native/FFM.
- Xoay certificate: kiểm tra private key khớp, SAN, certificate chain, hạn dùng, alias và quyền đọc.
- Theo dõi notBefore/notAfter của certificate **đang được server phục vụ**, không chỉ certificate file dự kiến.

Tomcat 11 có `org.apache.catalina.security.TLSCertificateReloadListener` để kiểm tra certificate gần hết hạn và **reload cấu hình certificate đã được cập nhật bởi quy trình bên ngoài** theo thuộc tính listener. Listener không tự xin/gia hạn certificate, không tự đọc lại toàn bộ `server.xml` và không thay thế kiểm tra cert thực tế sau rotate. Trên phiên bản khác, xác minh cơ chế reload được hỗ trợ hoặc dùng rolling restart.

Khi thay backend từ JSSE sang OpenSSL, certificate có thể ở keystore/provider mà backend mới không đọc được, nhất là HSM/Windows OS store. Kiểm thử bằng TLS handshake trước khi đưa node mới vào load balancer.

## 17. Lưu ý phiên bản Tomcat

| Môi trường | Lưu ý về TLS implementation |
|---|---|
| Tomcat 9 | Có JSSE JDK và OpenSSL qua Tomcat Native; trong môi trường cũ có thể gặp APR Connector legacy |
| Tomcat 10.0 | JSSE/NIO/NIO2 và OpenSSL; APR/Native HTTP Connector deprecated |
| Tomcat 10.1 | APR HTTP/AJP Connector đã removed; NIO/NIO2 vẫn có JSSE Java hoặc OpenSSL qua Tomcat Native |
| Tomcat 11 | Tiếp tục NIO/NIO2 và JSSE/OpenSSL; tài liệu hỗ trợ thêm OpenSSL FFM với Java 25+ |
| JDK cũ/khác provider | TLS 1.3, ALPN và bộ thuật toán hỗ trợ có thể khác; không suy từ cấu hình Tomcat đơn lẻ |

Ở Tomcat 10/11, API Servlet đã đổi `javax.servlet` → `jakarta.servlet` nhưng JSSE API của Java SE vẫn là `javax.net.ssl`. Đừng dùng thay đổi namespace Servlet làm lý do sửa các class JSSE/JCA chuẩn của JDK.

## 18. Bài thực hành: so sánh JSSE và OpenSSL

Thực hiện hoàn toàn trên **lab/staging**, không đổi trực tiếp Connector production:

1. Tạo PKCS12 keystore `site.p12` có SAN phù hợp cho `localhost`; cấu hình HTTPS 8443 dùng `JSSEImplementation` như mục 6.
2. Chạy `configtest` của Tomcat và khởi động instance lab; quan sát log Connector.
3. Dùng `openssl s_client` và `curl --cacert` kiểm tra TLS 1.2, TLS 1.3, certificate validity và SNI.
4. Nếu JDK/client hỗ trợ HTTP/2, thêm `Http2Protocol` và kiểm tra ALPN chọn `h2`.
5. Chuẩn bị Tomcat Native/OpenSSL **đúng bản**; chuyển sang `OpenSSLImplementation` và dùng certificate PEM hoặc keystore đã kiểm thử.
6. Xác minh native library thực sự load, Connector start và mọi test certificate/protocol vẫn đạt.
7. Nếu có Tomcat 11 + Java 25 và native access phù hợp, thử implementation FFM độc lập.
8. Dùng workload cố định so sánh p95 latency, CPU, TLS handshake rate, native memory và số lỗi.
9. Thử lỗi có kiểm soát: sai alias, certificate hết hạn trong lab, thiếu intermediate hoặc sai SNI; ghi lại lỗi và cách chẩn đoán.
10. Khôi phục cấu hình an toàn, xóa key/certificate lab theo quy trình và ghi lại backend được khuyến nghị dựa trên đo đạc.

Kết quả mong đợi không phải kết luận một backend “tốt nhất cho mọi nơi”, mà là một bảng evidence về version, backend, certificate style, protocol/cipher/ALPN thực tế, khả năng vận hành và hiệu năng.

## 19. Checklist production

- [ ] Xác định rõ TLS terminate tại Tomcat hay ở reverse proxy; nếu Tomcat, biết Connector nào xử lý HTTPS.
- [ ] Ghim `sslImplementationName` nếu cần tái lập/kiểm soát provider.
- [ ] Không dùng `Http11AprProtocol` trên Tomcat 10.1/11; phân biệt native TLS với APR Connector cũ.
- [ ] Đã xác minh Tomcat Native/OpenSSL hoặc Tomcat 11 FFM thực sự nạp thành công khi lựa chọn.
- [ ] Không trộn cấu hình JSSE keystore và OpenSSL PEM sai nhóm thuộc tính.
- [ ] Certificate chứa SAN đúng, private key phù hợp, chain đầy đủ và chưa hết hạn.
- [ ] Private key, keystore password và HSM access được bảo vệ bằng OS permissions/secret management.
- [ ] TLS protocol/cipher policy đạt yêu cầu; TLS 1.2/1.3 được kiểm thử từ client thật.
- [ ] SNI virtual host và default certificate hoạt động cả khi có/không có SNI.
- [ ] Nếu dùng HTTP/2, ALPN `h2` được kiểm tra thực tế.
- [ ] Nếu dùng mTLS, CA/truststore và các trường hợp client certificate được kiểm thử.
- [ ] Startup log không có lỗi TLS init, cipher unsupported, certificate alias hoặc native library.
- [ ] Giám sát chứng chỉ gần hết hạn và có quy trình rotate/rollback.
- [ ] Không bật debug TLS lâu dài hoặc để lộ key, cookie, cert/private info trong log.
- [ ] Benchmark không so sánh hai cấu hình có protocol/cipher/security khác nhau.
- [ ] Theo dõi bản vá JDK, Tomcat, Tomcat Native và OpenSSL theo chính sách tổ chức.

## 20. Những điểm cần nhớ

- **TLS implementation** không phải **HTTP Connector**. NIO/NIO2 có thể dùng JSSE JDK hoặc OpenSSL.
- `JSSEImplementation` dùng JSSE provider của Java; `OpenSSLImplementation` dùng OpenSSL qua Tomcat Native; Tomcat 11 còn có OpenSSL qua Java 25 FFM.
- APR/Native HTTP Connector bị removed từ Tomcat 10.1, nhưng OpenSSL TLS integration vẫn hoạt động với NIO/NIO2.
- `SSLHostConfig`/`Certificate` là cách quản lý TLS host/certificate; keystore style và PEM style không đồng nghĩa backend cụ thể.
- `sslImplementationName` giúp tránh tự chọn backend khác nhau giữa hai môi trường.
- TLS policy, SNI, ALPN, mTLS, truststore và certificate chain phải được kiểm tra bằng handshake thật.
- Lựa chọn native hay Java nên dựa trên compatibility, bảo mật, khả năng vận hành và benchmark, không dựa vào tên công nghệ.

## Tài liệu tham khảo

- [Apache Tomcat 11 — SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html)
- [Apache Tomcat 11 — HTTP Connector: SSL Support](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 10.1 — SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html)
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)
- [Apache Tomcat — Migration Guide to 10.1](https://tomcat.apache.org/migration-10.1.html)
- [Apache Tomcat — APR/Native Library Documentation](https://tomcat.apache.org/native-doc/)
- [Java SE — Java Secure Socket Extension Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html)

Hiểu rõ JSSE, OpenSSL Native và FFM giúp bạn biết **nơi HTTPS thật sự được xử lý**, cấu hình đúng certificate/trust, giải thích sự khác biệt giữa các bản triển khai và nâng cấp Tomcat mà không vô tình làm giảm mức bảo vệ TLS.
