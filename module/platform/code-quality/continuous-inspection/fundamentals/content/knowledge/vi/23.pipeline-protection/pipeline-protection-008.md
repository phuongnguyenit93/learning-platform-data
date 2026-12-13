# Xử lý chứng chỉ, proxy và kết nối đến máy chủ phân tích

Trong pipeline CI, scanner hoặc plugin build cần kết nối đến máy chủ phân tích chất lượng để tải cấu hình, gửi báo cáo và nhận trạng thái xử lý. Kết nối có thể đi qua proxy doanh nghiệp, firewall hoặc lớp kiểm tra TLS. Nếu chứng chỉ không được tin cậy, proxy cấu hình sai hoặc runner không truy cập được endpoint, phân tích có thể dừng trước khi tạo báo cáo.

Cần phân biệt lỗi kết nối với lỗi chất lượng mã. Lỗi DNS, timeout, proxy authentication hoặc TLS handshake không có nghĩa mã nguồn đạt hay không đạt quality gate; đó là trạng thái phân tích chưa hoàn tất. Pipeline cần thể hiện đúng trạng thái và giữ log đủ để điều tra.

Bài học này trình bày cách kiểm tra đường kết nối từ runner đến máy chủ phân tích, xác minh chứng chỉ TLS, cấu hình proxy cho Java/Gradle/Maven, xử lý xác thực hai chiều (mTLS) và bảo vệ credential trong CI.

## 1. Hiểu đường đi của kết nối

Một lần phân tích thường có các thành phần sau:

- Runner hoặc agent CI thực thi build và scanner.
- DNS phân giải hostname máy chủ phân tích thành địa chỉ IP.
- Firewall và định tuyến cho phép runner truy cập cổng cần thiết.
- Proxy HTTP/HTTPS chuyển tiếp kết nối ra ngoài hoặc đến mạng nội bộ.
- TLS bảo vệ kết nối và xác minh danh tính máy chủ.
- Máy chủ phân tích nhận báo cáo, xử lý dữ liệu và trả trạng thái.
- Token phân tích hoặc cơ chế xác thực khác xác định quyền của scanner.

~~~mermaid
flowchart LR
    A[CI runner] --> B[DNS]
    B --> C{Có proxy?}
    C -->|Có| D[HTTP/HTTPS proxy]
    C -->|Không| E[Firewall và routing]
    D --> E
    E --> F[TLS handshake]
    F --> G[Máy chủ phân tích]
    G --> H[Nhận báo cáo và trả kết quả]
~~~

Sơ đồ mô tả các lớp cần kiểm tra, không khẳng định topology của một tổ chức cụ thể. Trước khi sửa cấu hình, hãy xác định hostname và port, loại runner, scanner chạy trên host hay container, đường đi qua proxy, trust store được sử dụng và máy chủ có yêu cầu client certificate hay không.

Cấu hình proxy trên host không có nghĩa container tự động nhận cùng cấu hình. Tương tự, trust store hệ điều hành không nhất thiết là trust store mà JVM hoặc scanner sử dụng.

## 2. Phân biệt chứng chỉ máy chủ và chứng chỉ máy khách

TLS dùng chứng chỉ số để xác minh danh tính và thiết lập kết nối mã hóa. Trong CI cần phân biệt hai vai trò.

### Chứng chỉ máy chủ

Máy chủ phân tích gửi certificate chain trong TLS handshake. Runner xác minh:

- Chứng chỉ còn hiệu lực và chưa hết hạn.
- Hostname trong URL khớp Subject Alternative Name (SAN).
- Chứng chỉ được ký bởi CA mà trust store tin cậy.
- Các intermediate certificate cần thiết có trong chain hoặc được cung cấp đúng.
- Phiên bản TLS và thuật toán được client hỗ trợ.

Nếu máy chủ dùng CA nội bộ, runner cần tin cậy CA đó. Nếu proxy doanh nghiệp thực hiện TLS inspection, runner có thể nhận certificate do CA của proxy ký thay vì certificate gốc của máy chủ. Khi đó, chỉ cài CA chính thức do đội network/security cung cấp và xác minh fingerprint qua kênh tin cậy.

### Chứng chỉ máy khách

Một số máy chủ yêu cầu mutual TLS (mTLS): ngoài việc runner xác minh chứng chỉ máy chủ, runner còn phải trình client certificate và chứng minh đang sở hữu private key tương ứng. Chứng chỉ máy khách thường được cấp cho workload hoặc service identity của CI.

Chứng chỉ máy khách khác với token phân tích:

- Client certificate xác thực danh tính ở tầng TLS.
- Token ứng dụng xác định quyền upload hoặc đọc dữ liệu trên dịch vụ phân tích.
- Một hệ thống có thể yêu cầu cả hai, hoặc chỉ một trong hai.

Không cấp private key cho job không cần mTLS và không commit keystore chứa private key vào repository.

## 3. Trust chain và lỗi xác minh TLS

Trust chain liên kết certificate máy chủ đến một Certificate Authority (CA) gốc mà client đã tin cậy. Một chain thường gồm server certificate, intermediate CA và root CA.

Nếu server không gửi intermediate certificate cần thiết, client có thể không xây dựng được trust path dù root CA đã có trong trust store. Certificate hết hạn, hostname không khớp hoặc CA chưa được tin cậy cũng khiến TLS handshake thất bại.

| Thông báo hoặc dấu hiệu | Nguyên nhân có thể | Hướng xác minh |
|---|---|---|
| PKIX path building failed | Java không xây dựng được chuỗi chứng chỉ tin cậy | Kiểm tra CA, intermediate chain và trust store JVM |
| unable to find valid certification path | JVM không tin cậy CA ký certificate máy chủ | Xác định trust store mà tiến trình Java thực sự dùng |
| certificate has expired | Certificate máy chủ hoặc CA đã hết hạn | Kiểm tra thời hạn và lịch thay certificate |
| hostname verification failed | Hostname URL không khớp SAN | Dùng hostname đúng với certificate |
| unable to get local issuer certificate | Thiếu CA hoặc intermediate | Kiểm tra chain server/proxy gửi |
| handshake_failure | Không thống nhất TLS, cipher hoặc yêu cầu client certificate | Xem log TLS hai phía |
| connection reset during handshake | Proxy, firewall hoặc server đóng kết nối | Kiểm tra log mạng và server |

Không xử lý lỗi bằng cách tắt certificate validation hoặc chấp nhận mọi certificate. Cách đó làm mất khả năng xác minh danh tính máy chủ và có thể khiến token phân tích bị gửi đến endpoint giả mạo.

## 4. Kiểm tra kết nối từ đúng runner

Một URL mở được trên laptop không chứng minh runner CI truy cập được. Runner có thể ở subnet khác, dùng DNS khác, thiếu proxy hoặc chạy trong container với trust store riêng. Hãy kiểm tra từ chính môi trường chạy scanner.

### DNS và TCP

~~~bash
nslookup analysis.example.internal
~~~

Trên Linux có thể dùng:

~~~bash
getent hosts analysis.example.internal
nc -vz analysis.example.internal 443
~~~

Thay hostname mẫu bằng hostname thực tế. Kết quả TCP thành công chỉ chứng minh có thể mở kết nối; chưa chứng minh TLS hoặc xác thực ứng dụng hoạt động.

### HTTP và TLS

~~~bash
curl -v https://analysis.example.internal/
~~~

Phản hồi 401 hoặc 403 vẫn có thể cho thấy DNS, TCP và TLS đã hoạt động; khi đó cần kiểm tra xác thực và quyền ứng dụng. Không đưa token vào URL hoặc bật verbose logging nếu lệnh có thể in header chứa credential.

### Kiểm tra certificate chain

~~~bash
openssl s_client -connect analysis.example.internal:443 -servername analysis.example.internal -showcerts
~~~

Tham số SNI -servername quan trọng khi máy chủ dùng virtual hosting hoặc nhiều certificate trên cùng IP. Kiểm tra subject/SAN, issuer, thời hạn và chain được trả về.

Nếu scanner chạy trong container, hãy thực hiện kiểm tra bên trong container hoặc một container chẩn đoán có cùng network, DNS, proxy và trust configuration. Kết quả từ host không đủ để kết luận container đã được cấu hình đúng.

## 5. Cấu hình proxy cho runner và scanner

Proxy có thể được cấu hình ở cấp runner, container, JVM, build tool hoặc scanner. Các lớp này không tự động kế thừa cấu hình của nhau.

### Biến môi trường proxy

Nhiều công cụ dòng lệnh nhận các biến môi trường phổ biến:

~~~bash
HTTPS_PROXY=http://proxy.example.internal:8080
HTTP_PROXY=http://proxy.example.internal:8080
NO_PROXY=localhost,127.0.0.1,.example.internal
~~~

Tên biến và cách viết hoa phụ thuộc công cụ hoặc runtime. Kiểm tra tài liệu của runner, container image và scanner. NO_PROXY liệt kê hostname hoặc domain nội bộ phải truy cập trực tiếp; cú pháp hỗ trợ có thể khác giữa các thư viện HTTP.

Không đặt username/password trực tiếp trong giá trị proxy nếu có nguy cơ bị ghi vào log hoặc metadata process. Dùng cơ chế xác thực proxy được tổ chức và công cụ hỗ trợ, cấp credential qua secret store.

### HTTP CONNECT

Khi truy cập HTTPS qua HTTP proxy, client thường gửi yêu cầu CONNECT để tạo đường hầm TCP đến hostname và port đích. Sau khi proxy chấp thuận, TLS handshake diễn ra qua đường hầm đó.

- Không kết nối được proxy: kiểm tra DNS, routing hoặc firewall đến proxy.
- Proxy trả 407: kiểm tra proxy authentication.
- CONNECT bị từ chối: kiểm tra proxy policy và allowlist hostname/port.
- CONNECT thành công nhưng TLS thất bại: kiểm tra trust chain, TLS inspection, hostname và certificate.
- TLS thành công nhưng trả 401/403: kiểm tra xác thực hoặc phân quyền ở máy chủ phân tích.

Phân biệt các giai đoạn giúp tránh thay trust store khi vấn đề thực tế là proxy từ chối CONNECT.

## 6. Cấu hình proxy cho Java, Gradle và Maven

Java build tool thường chạy trong JVM. Vì vậy, cấu hình proxy ở shell có thể chưa đủ nếu JVM hoặc thư viện HTTP không đọc biến môi trường.

### JVM system properties

Java hỗ trợ các thuộc tính proxy như:

~~~text
-Dhttp.proxyHost=proxy.example.internal
-Dhttp.proxyPort=8080
-Dhttps.proxyHost=proxy.example.internal
-Dhttps.proxyPort=8080
-Dhttp.nonProxyHosts=localhost|127.*|*.example.internal
~~~

Có thể truyền thuộc tính qua JAVA_TOOL_OPTIONS hoặc JVM options của runner, nhưng cần xác minh tiến trình thực tế nhận chúng. http.nonProxyHosts dùng dấu | làm dấu phân cách theo quy ước Java; nó không nhất thiết giống cú pháp NO_PROXY.

Không ghi mật khẩu proxy vào file cấu hình đã commit. Nếu proxy yêu cầu xác thực, dùng credential được quản lý riêng và kiểm tra thư viện HTTP mà scanner sử dụng.

### Gradle

Gradle có thể nhận JVM system properties trong gradle.properties hoặc qua JVM options. Ví dụ cấu hình không chứa secret:

~~~properties
systemProp.http.proxyHost=proxy.example.internal
systemProp.http.proxyPort=8080
systemProp.https.proxyHost=proxy.example.internal
systemProp.https.proxyPort=8080
systemProp.http.nonProxyHosts=localhost|127.*|*.example.internal
~~~

Nếu đặt trong repository, chỉ lưu hostname, port và giá trị không nhạy cảm đã được duyệt. Có thể đặt cấu hình riêng ở user home của runner hoặc inject qua CI environment để không buộc mọi máy phát triển dùng cùng proxy.

Gradle daemon có thể giữ JVM và cấu hình qua nhiều build. Khi thay đổi JVM options hoặc proxy settings, có thể cần khởi động lại daemon:

~~~bash
./gradlew --stop
./gradlew help
~~~

Chỉ dừng daemon thuộc workspace/job phù hợp; không dừng tiến trình dùng chung của runner nếu ảnh hưởng job khác.

### Maven

Maven thường cấu hình proxy trong settings.xml, không phải project POM:

~~~xml
<settings>
  <proxies>
    <proxy>
      <id>corp-proxy</id>
      <active>true</active>
      <protocol>http</protocol>
      <host>proxy.example.internal</host>
      <port>8080</port>
      <nonProxyHosts>localhost|127.*|*.example.internal</nonProxyHosts>
    </proxy>
  </proxies>
</settings>
~~~

Nếu proxy cần username/password, không đặt credential trong file settings được commit. Dùng settings riêng được tạo trong workspace bảo vệ hoặc cơ chế secret injection được tổ chức chấp thuận; giới hạn quyền đọc file và xóa sau khi job kết thúc.

Ví dụ trên minh họa HTTP proxy dùng để tạo đường hầm HTTPS. Một số môi trường cần cấu hình thêm protocol, mirror repository hoặc xác thực riêng. Hãy kiểm tra settings hiệu lực và log đã loại bỏ secret.

## 7. Cấu hình trust store cho JVM

JVM xác minh certificate dựa trên trust store mà runtime sử dụng. Trust store mặc định có thể khác giữa JDK distribution, container image hoặc phiên bản Java. Nếu CA nội bộ không nằm trong trust store đó, scanner có thể báo lỗi PKIX.

Lấy CA certificate từ nguồn chính thức do đội hạ tầng/security cung cấp. Xác minh fingerprint qua kênh tin cậy độc lập. Không tải certificate bất kỳ từ endpoint lỗi rồi tự động tin cậy nó.

### Tạo trust store riêng

Có thể tạo trust store dành riêng cho scanner hoặc job thay vì sửa trust store hệ thống dùng chung:

~~~bash
keytool -importcert \
  -alias corp-analysis-ca \
  -file corp-root-ca.pem \
  -keystore ci-truststore.p12 \
  -storetype PKCS12
~~~

Lệnh sẽ yêu cầu mật khẩu nếu không truyền mật khẩu qua tham số. Trong CI, lấy mật khẩu từ secret store và tránh để lộ trong command line hoặc log. Trust store chứa CA certificate công khai nhưng vẫn cần kiểm soát tính toàn vẹn và quyền sửa file.

Liệt kê entry:

~~~bash
keytool -list -keystore ci-truststore.p12 -storetype PKCS12
~~~

### Cho JVM sử dụng trust store riêng

~~~text
-Djavax.net.ssl.trustStore=/secure/path/ci-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

Mật khẩu trust store phải được truyền qua cơ chế bảo mật phù hợp với runner/JVM; không ghi vào repository. Một số scanner hoặc thư viện HTTP có trust configuration riêng và không dùng default JSSE trust store. Hãy xác minh tài liệu sản phẩm và log khởi tạo.

### Cài CA vào trust store hệ điều hành

Nếu container hoặc runner dùng trust store hệ điều hành, cài CA nội bộ vào đúng vị trí và cập nhật trust database theo hướng dẫn của base image. Cách làm khác nhau giữa Debian/Ubuntu, Alpine, RHEL và image tối giản. Nên xây dựng image được quản lý hoặc cài CA ở bước chuẩn bị có kiểm soát.

Không nhập server leaf certificate làm CA tin cậy lâu dài nếu chính sách yêu cầu tin cậy CA. Pin leaf certificate chỉ phù hợp trong một số thiết kế và cần quy trình rotation rõ ràng.

## 8. Proxy có TLS inspection

Một số proxy doanh nghiệp giải mã và kiểm tra lưu lượng HTTPS bằng cách tạo certificate mới cho hostname đích, được ký bởi CA nội bộ của proxy. Đây là TLS inspection.

Dấu hiệu thường gặp:

- Certificate issuer trong runner khác với issuer khi truy cập trực tiếp.
- Trình duyệt trên máy công ty kết nối được nhưng container CI báo PKIX.
- curl trên host hoạt động nhưng JVM trong container thất bại.
- Scanner báo lỗi certificate path dù server certificate hợp lệ ở ngoài mạng proxy.

Cách xử lý:

1. Xác nhận tổ chức có triển khai TLS inspection cho endpoint đó.
2. Lấy CA root/intermediate chính thức từ đội network/security.
3. Xác minh fingerprint và phạm vi tin cậy.
4. Cài CA vào trust store thực sự được scanner sử dụng.
5. Kiểm tra lại TLS từ đúng runner/container.
6. Xác nhận proxy không sửa hoặc chặn request cần thiết của scanner.

Không thêm CA proxy vào mọi môi trường nếu chỉ một runner cần kết nối. Không tắt TLS inspection hoặc bypass proxy nếu chưa được đội phụ trách mạng và bảo mật chấp thuận. Nếu endpoint nội bộ cần bypass, ghi rõ hostname, lý do và phạm vi theo chính sách.

## 9. Kết nối yêu cầu mutual TLS (mTLS)

Một số dịch vụ phân tích nội bộ yêu cầu client certificate để xác thực runner. Runner cần keystore chứa certificate máy khách và private key tương ứng; trust store vẫn cần CA để xác minh certificate máy chủ.

| Thành phần | Nội dung | Dùng để |
|---|---|---|
| Trust store | CA root/intermediate tin cậy | Xác minh máy chủ |
| Key store | Client certificate và private key | Chứng minh danh tính runner |
| Token phân tích | Credential tầng ứng dụng nếu dịch vụ yêu cầu | Cấp quyền upload hoặc đọc dữ liệu |

Certificate và private key nên được cấp bởi PKI của tổ chức và lưu trong secret manager hoặc kho credential an toàn. Nếu cần tạo file PKCS12 trong job, giải mã từ secret store vào thư mục tạm với quyền truy cập hạn chế, không ghi vào workspace được upload artifact.

JVM có thể nhận đường dẫn keystore qua các thuộc tính:

~~~text
-Djavax.net.ssl.keyStore=/secure/path/ci-client.p12
-Djavax.net.ssl.keyStoreType=PKCS12
~~~

Password keystore phải được truyền qua cơ chế bảo mật được JVM và runner hỗ trợ. Không ghi password trong file build đã commit hoặc log. Xóa file tạm sau khi scanner kết thúc và bảo đảm runner được dọn sạch.

Chỉ bật mTLS khi endpoint yêu cầu. Nếu mTLS được bật, xác minh certificate có đúng client-auth usage, còn hiệu lực, chain được server tin cậy và hostname/SNI vẫn hợp lệ. Lỗi client certificate có thể xuất hiện dưới dạng handshake failure hoặc server đóng kết nối; cần đối chiếu log client và server.

## 10. Kiểm tra endpoint và phản hồi HTTP

Scanner có thể cần base URL, project key và endpoint API cụ thể. URL sai path hoặc dùng nhầm môi trường có thể dẫn đến 404, redirect hoặc xác thực vào server khác.

Trước khi chạy phân tích, xác nhận:

- Scheme đúng, thường là HTTPS trong môi trường có source code hoặc credential.
- Hostname khớp certificate SAN và DNS.
- Port đúng với listener được công bố.
- Base path đúng nếu máy chủ được triển khai dưới context path.
- Runner được phép truy cập endpoint qua firewall/proxy.
- Scanner dùng đúng URL cho môi trường development, staging hoặc production.
- Redirect không chuyển token sang host khác ngoài dự kiến.

Không đặt token trong URL. Query string có thể được ghi vào proxy log, access log hoặc lịch sử chẩn đoán. Dùng header hoặc cơ chế xác thực được scanner hỗ trợ.

| Mã hoặc trạng thái | Ý nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| 200/204 | Endpoint phản hồi thành công | Xác minh đây là endpoint phù hợp với scanner |
| 301/302 | Redirect | Kiểm tra URL đích, HTTPS và chính sách chuyển tiếp credential |
| 400 | Request không hợp lệ | Kiểm tra endpoint, tham số và phiên bản API |
| 401 | Chưa xác thực hoặc credential không hợp lệ | Kiểm tra token/certificate và cách scanner truyền credential |
| 403 | Đã nhận diện nhưng không đủ quyền hoặc bị policy chặn | Kiểm tra scope, project permission và proxy policy |
| 404 | Sai path, project hoặc endpoint không tồn tại | Kiểm tra base URL, context path và project key |
| 407 | Proxy yêu cầu xác thực | Kiểm tra proxy credential theo secret store |
| 429 | Bị giới hạn tốc độ hoặc quota | Xem quota, retry policy và concurrency |
| 5xx | Máy chủ hoặc proxy gặp lỗi | Kiểm tra health, log server và proxy |
| Timeout | Không có phản hồi trong thời hạn | Kiểm tra DNS, routing, firewall, proxy và tải hệ thống |

Mã HTTP chỉ là tín hiệu ban đầu; sản phẩm có thể dùng mã hoặc response body riêng. Không in response body có thể chứa dữ liệu nhạy cảm vào log công khai.

## 11. Quy trình chẩn đoán theo từng lớp

Khi scanner không kết nối được máy chủ, điều tra từ lớp thấp đến lớp cao. Không thay đổi đồng thời proxy, trust store và token vì sẽ khó xác định nguyên nhân.

1. **Xác minh cấu hình đích:** hostname, port, scheme, base path và môi trường có đúng không?
2. **Kiểm tra DNS:** runner có phân giải hostname thành địa chỉ dự kiến không?
3. **Kiểm tra TCP:** runner có mở được kết nối đến proxy hoặc server không?
4. **Kiểm tra proxy:** JVM properties có được tiến trình scanner nhận không? Proxy có cho phép CONNECT đến host/port không?
5. **Kiểm tra TLS:** certificate chain, SAN, expiry, SNI và trust store có hợp lệ không?
6. **Kiểm tra mTLS:** nếu được yêu cầu, client certificate và private key có đúng không?
7. **Kiểm tra xác thực ứng dụng:** token có được truyền đúng và còn hiệu lực không?
8. **Kiểm tra phân quyền:** danh tính scanner có quyền trên project cần phân tích không?
9. **Kiểm tra dịch vụ:** server có sẵn sàng, đủ quota và nhận request không?
10. **Chạy lại scanner:** chỉ sau khi khắc phục nguyên nhân, chạy lại trên cùng commit và cấu hình đã ghi nhận.

~~~mermaid
flowchart TD
    A[Scanner không kết nối được] --> B{DNS phân giải được?}
    B -->|Không| C[Kiểm tra DNS và hostname]
    B -->|Có| D{TCP đến proxy/server được?}
    D -->|Không| E[Kiểm tra routing, firewall và port]
    D -->|Có| F{Proxy CONNECT thành công?}
    F -->|Không| G[Kiểm tra proxy auth và allowlist]
    F -->|Có| H{TLS handshake thành công?}
    H -->|Không| I[Kiểm tra chain, trust store, SAN và mTLS]
    H -->|Có| J{HTTP xác thực thành công?}
    J -->|Không| K[Kiểm tra token, scope và project permission]
    J -->|Có| L{Server xử lý báo cáo?}
    L -->|Không| M[Kiểm tra API, quota và server health]
    L -->|Có| N[Đọc kết quả phân tích và quality gate]
~~~

## 12. Giữ secret và certificate an toàn trong CI

Certificate công khai của CA không phải secret, nhưng private key và password keystore là thông tin xác thực cần bảo vệ. Proxy credential và token phân tích cũng cần được quản lý như secret.

- Lưu token, proxy password, private key và keystore password trong secret store.
- Chỉ cấp secret cho job thực sự cần kết nối.
- Không commit keystore chứa private key hoặc file cấu hình có password.
- Không upload secret, keystore tạm hoặc file credential vào artifact/cache.
- Không bật shell tracing hoặc debug log khi secret được truyền.
- Tạo file tạm với quyền đọc hạn chế và xóa sau khi dùng.
- Dùng runner cô lập hoặc workspace sạch cho job xử lý credential nhạy cảm.
- Không cấp secret cho job chạy mã PR từ fork hoặc nguồn chưa tin cậy.
- Theo dõi thời hạn certificate, token và credential proxy.
- Ghi audit metadata như credential ID, chủ sở hữu và expiry; không ghi giá trị bí mật.

Nếu private key của certificate máy khách bị lộ, cần thu hồi certificate và cấp mới theo quy trình PKI. Nếu token phân tích bị lộ, thu hồi/rotate token; xóa file khỏi working tree không đủ nếu credential đã xuất hiện trong Git history hoặc log.

## 13. Theo dõi expiry và thay đổi certificate

Certificate có thời hạn. Nếu không theo dõi, pipeline có thể đột ngột ngừng hoạt động khi certificate hết hạn hoặc CA được thay thế.

Nên quản lý inventory gồm:

| Trường | Nội dung |
|---|---|
| Certificate ID | Định danh certificate hoặc alias |
| Chủ sở hữu | Nhóm quản lý PKI hoặc endpoint |
| Hostname/identity | Server hostname hoặc client identity |
| Issuer | CA phát hành |
| Not Before / Not After | Thời điểm bắt đầu và hết hiệu lực |
| Fingerprint | Dấu vân tay dùng để đối chiếu |
| Vị trí trust/key store | Nơi certificate được cấu hình |
| Môi trường | Runner, container hoặc dịch vụ sử dụng |
| Rotation plan | Người thực hiện, thời điểm và cách kiểm thử |
| Trạng thái | Active, renewal pending, revoked hoặc expired |

### Quy trình thay certificate máy chủ

1. Đội quản lý endpoint thông báo certificate mới và chain cần thiết.
2. Xác minh issuer, SAN, fingerprint và thời hạn từ kênh tin cậy.
3. Nếu CA thay đổi, cập nhật trust store của runner/container theo quy trình.
4. Kiểm tra kết nối từ môi trường CI đại diện.
5. Chạy một phân tích thử nghiệm và xác minh upload thành công.
6. Theo dõi các runner còn dùng trust store cũ trước khi loại bỏ CA không còn cần.

Không xóa CA cũ quá sớm nếu còn endpoint hoặc runner hợp lệ phụ thuộc vào nó. Ngược lại, không giữ CA đã bị thu hồi hoặc không còn được tổ chức tin cậy chỉ để tránh gián đoạn pipeline.

### Quy trình thay client certificate

Cấp certificate mới, cập nhật secret store, thử mTLS trên một job an toàn, sau đó thu hồi certificate cũ khi đã chuyển đổi. Nếu certificate cũ bị lộ, thu hồi ngay và khôi phục kết nối bằng credential mới theo quy trình ứng phó.

## 14. Phân biệt lỗi kết nối và kết quả quality gate

Pipeline cần trạng thái đủ rõ để không nhầm sự cố hạ tầng với kết quả chất lượng mã.

| Trạng thái | Ý nghĩa | Cách công bố |
|---|---|---|
| Connection failed | Không tới được endpoint hoặc TLS thất bại | Analysis failed/incomplete; không có kết luận gate |
| Authentication/authorization failed | Server có thể truy cập nhưng credential không hợp lệ hoặc thiếu quyền | Dừng bước upload/analysis và yêu cầu xử lý quyền |
| Analysis incomplete | Scanner không hoàn tất hoặc không gửi đủ dữ liệu | Không coi là passed |
| Analysis completed, gate failed | Server xử lý xong nhưng điều kiện chất lượng không đạt | Hiển thị điều kiện gate và finding |
| Analysis completed, gate passed | Phân tích hoàn tất và các điều kiện gate đã cấu hình đều đạt | Tiếp tục theo quy trình review/merge |
| Report upload uncertain | Client timeout sau khi gửi, chưa biết server đã nhận hay chưa | Kiểm tra run/project trên server trước khi gửi lại |

Nếu scanner timeout sau khi gửi request, server có thể đã nhận báo cáo dù client không nhận được phản hồi. Trước khi retry, kiểm tra CI run hoặc task ID trên dịch vụ nếu có để tránh gửi trùng.

Với required check, lỗi kết nối hoặc phân tích chưa hoàn tất không nên bị diễn giải thành quality gate passed. Chính sách fail-open/fail-closed cần được tổ chức xác định dựa trên mức độ rủi ro và yêu cầu sẵn sàng.

## 15. Checklist xử lý chứng chỉ, proxy và kết nối

- [ ] Đã xác định hostname, port, base path và môi trường của máy chủ phân tích.
- [ ] Đã xác định scanner chạy trên host hay trong container.
- [ ] DNS và TCP được kiểm tra từ đúng runner.
- [ ] Đã xác minh runner có đi qua proxy hay không.
- [ ] Proxy CONNECT, allowlist và proxy authentication được kiểm tra riêng.
- [ ] Certificate server còn hiệu lực và SAN khớp hostname.
- [ ] Certificate chain có đủ intermediate và root CA được tin cậy.
- [ ] Đã xác định trust store thực tế của JVM/scanner/container.
- [ ] CA nội bộ hoặc CA TLS inspection chỉ được cài từ nguồn chính thức và đã xác minh fingerprint.
- [ ] Không tắt certificate validation hoặc hostname verification để né lỗi.
- [ ] Nếu dùng mTLS, client certificate và private key được lưu an toàn, còn hiệu lực và đúng mục đích.
- [ ] Proxy, token và keystore password không nằm trong source, log, artifact hoặc cache.
- [ ] Cấu hình proxy của JVM, Gradle hoặc Maven được xác minh ở tiến trình thực tế.
- [ ] Token phân tích có quyền đúng project và không dùng quyền quản trị dư thừa.
- [ ] Certificate, token và proxy credential có chủ sở hữu, expiry và kế hoạch rotation.
- [ ] Pipeline phân biệt connection failure, analysis incomplete và quality gate failed.
- [ ] Kết quả sau khi sửa kết nối được xác nhận trên đúng commit và CI run.

Xử lý chứng chỉ, proxy và kết nối đến máy chủ phân tích cần được thực hiện theo từng lớp: DNS và mạng, proxy, TLS trust, xác thực client, quyền ứng dụng và trạng thái dịch vụ. Khi trust store được cấu hình đúng, proxy được khai báo cho đúng tiến trình và credential được bảo vệ, scanner có thể gửi báo cáo ổn định. Quan trọng hơn, pipeline sẽ phân biệt được lỗi hạ tầng với kết quả chất lượng, giúp nhóm đưa ra quyết định dựa trên bằng chứng hợp lệ.
