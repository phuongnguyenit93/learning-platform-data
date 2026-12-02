# Lỗi chứng chỉ, TLS handshake và giao thức không tương thích

Khi một ứng dụng Java chạy trên Apache Tomcat cung cấp HTTPS, kết nối chỉ có thể đi vào tầng HTTP sau khi hai đầu hoàn tất TLS handshake. Vì vậy, một lỗi chứng chỉ hoặc thương lượng giao thức thường khiến trình duyệt, API client hay load balancer không gửi được request HTTP đến ứng dụng. Access log có thể không ghi nhận request đó; dấu vết quan trọng thường nằm ở log của connector, log TLS của JVM hoặc công cụ kiểm tra kết nối từ phía client.

Bài học này hướng dẫn chẩn đoán các lỗi như chứng chỉ hết hạn, sai hostname, thiếu certificate chain, SNI chọn nhầm chứng chỉ, không có phiên bản TLS hoặc cipher suite chung, xác thực client certificate thất bại và cấu hình HTTPS sai cổng. Các ví dụ dùng connector HTTP/1.1 NIO và cấu hình SSLHostConfig phổ biến trên những phiên bản Tomcat hiện đại. Tên thuộc tính và khả năng TLS thực tế còn phụ thuộc phiên bản Tomcat, JDK, JSSE provider hoặc thư viện OpenSSL Native đang được sử dụng; hãy đối chiếu cấu hình với tài liệu đúng phiên bản triển khai.

## 1. Nhận diện lỗi ở đúng tầng

Một kết nối HTTPS thường đi qua các bước: thiết lập TCP, gửi TLS ClientHello, thương lượng phiên bản và thuật toán mật mã, máy chủ gửi chứng chỉ, client xác minh danh tính máy chủ, hai bên hoàn tất trao đổi khóa và xác nhận handshake. Nếu hệ thống bật xác thực hai chiều (mutual TLS, viết tắt mTLS), máy chủ còn yêu cầu client gửi chứng chỉ và kiểm tra chứng chỉ đó theo truststore được cấu hình.

Chỉ sau các bước này client mới gửi HTTP request. Do đó cần phân biệt ba nhóm lỗi:

- **Lỗi TCP hoặc định tuyến:** timeout, connection refused, reset. Kiểm tra DNS, firewall, listener, port và đường đi qua proxy trước khi điều tra chứng chỉ.
- **Lỗi TLS:** certificate verify failed, hostname mismatch, `unknown_ca`, `protocol_version`, `handshake_failure`, `bad_certificate` hoặc `no_application_protocol`. Kết nối TCP đã tới được đầu cuối TLS nhưng handshake không hoàn tất.
- **Lỗi HTTP hoặc ứng dụng:** nhận được HTTP status như 400, 401, 404, 500 sau khi TLS thành công. Khi đó cần điều tra connector, reverse proxy hoặc ứng dụng; thay chứng chỉ thường không giải quyết được lỗi HTTP.

Thông báo TLS alert không phải lúc nào cũng chỉ ra duy nhất nguyên nhân. Cùng một `handshake_failure` có thể xuất hiện khi không có cipher suite chung, chứng chỉ không phù hợp, client certificate bị từ chối hoặc chính sách bảo mật của JDK loại bỏ thuật toán. Hãy ghép thông báo từ hai phía với cấu hình và kết quả kiểm tra độc lập.

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra đầu tiên |
|---|---|---|
| Trình duyệt báo chứng chỉ không đáng tin cậy | Thiếu intermediate CA, CA không được tin cậy, chứng chỉ tự ký hoặc chuỗi không hợp lệ | Xem toàn bộ certificate chain mà endpoint gửi |
| `ERR_CERT_COMMON_NAME_INVALID` hoặc hostname mismatch | SAN không chứa hostname đang truy cập; SNI khiến máy chủ trả chứng chỉ của virtual host khác | Kiểm tra SAN và thử lại với SNI chính xác |
| `certificate has expired` hoặc `not yet valid` | Chứng chỉ hết hạn, chưa tới ngày hiệu lực hoặc đồng hồ máy sai | Kiểm tra `notBefore`, `notAfter` và thời gian hệ thống |
| `protocol_version` | Client và server không có phiên bản TLS chung | Thử riêng TLS 1.2 và TLS 1.3; kiểm tra JDK và cấu hình `protocols` |
| `handshake_failure` hoặc `no cipher suites in common` | Không có cipher suite, thuật toán chữ ký hoặc nhóm khóa phù hợp | Đối chiếu cipher và thuật toán mà hai đầu hỗ trợ |
| `unknown_ca`, `certificate_required`, `bad_certificate` | Client không tin CA của server hoặc server không chấp nhận chứng chỉ client khi dùng mTLS | Xác định bên nào gửi alert và kiểm tra truststore tương ứng |
| `wrong version number`, dữ liệu TLS xuất hiện trong log HTTP | Client dùng HTTPS tới cổng HTTP, dùng HTTP tới cổng HTTPS hoặc proxy cấu hình sai giao thức upstream | Xác minh protocol của từng hop và port đang lắng nghe |
| `no_application_protocol` | Hai bên không thương lượng được ALPN, thường liên quan HTTP/2 | Kiểm tra ALPN, phiên bản JDK, connector và proxy |

## 2. Xác định nơi kết thúc TLS

Trước khi sửa Tomcat, hãy vẽ lại đường đi của kết nối. Trong một hệ thống đơn giản, client kết nối trực tiếp tới HTTPS connector của Tomcat. Trong hệ thống production, TLS có thể kết thúc ở load balancer, ingress controller, API gateway hoặc reverse proxy; kết nối từ proxy tới Tomcat có thể dùng HTTP nội bộ hoặc một phiên TLS thứ hai.

Ví dụ, đường đi `Client --HTTPS--> Load Balancer --HTTP--> Tomcat` có hai giao thức khác nhau ở hai chặng. Chứng chỉ công khai được trình bày bởi load balancer; thay keystore của Tomcat sẽ không sửa được cảnh báo chứng chỉ từ client. Nếu đường đi là `Client --HTTPS--> Load Balancer --HTTPS--> Tomcat`, cần kiểm tra riêng chứng chỉ và trust policy ở cả hai chặng. Proxy có thể xác minh chứng chỉ backend bằng truststore riêng và có thể cần gửi SNI đúng khi kết nối tới Tomcat.

Thực hiện các bước sau:

1. Ghi lại hostname, port, thời điểm lỗi, client bị ảnh hưởng và thông báo lỗi nguyên văn. Không đưa mật khẩu, private key hoặc token vào ticket/log chia sẻ.
2. Xác định endpoint mà client thực sự kết nối. Kiểm tra DNS, địa chỉ IP, listener và port của load balancer, proxy hoặc Tomcat.
3. Xác định thiết bị nào thực hiện TLS handshake đầu tiên. Nếu có TLS ở nhiều chặng, kiểm tra từng chặng từ đúng mạng nguồn.
4. Ghi lại phiên bản Tomcat, JDK, TLS provider và cấu hình connector đang hoạt động. Không suy luận khả năng TLS chỉ từ phiên bản Tomcat.
5. So sánh một client đang hoạt động với client gặp lỗi. Khác biệt về JDK, hệ điều hành, truststore, proxy, phiên bản TLS và cipher thường giúp thu hẹp nguyên nhân.

## 3. Kiểm tra chứng chỉ máy chủ và certificate chain

### 3.1. Hostname, SAN và SNI

Client xác minh tên máy chủ dựa trên Subject Alternative Name (SAN) trong chứng chỉ. Với client hiện đại, không nên dựa vào Common Name (CN) thay cho SAN. Nếu người dùng truy cập `https://api.example.com`, chứng chỉ phải có SAN phù hợp với `api.example.com`. Chứng chỉ wildcard như `*.example.com` chỉ khớp một nhãn con, ví dụ `api.example.com`, và không khớp `v1.api.example.com` hay `example.com`.

Server Name Indication (SNI) là phần mở rộng trong ClientHello cho phép client gửi hostname dự định truy cập trước khi server chọn chứng chỉ. Tomcat có thể cấu hình nhiều `SSLHostConfig` trên cùng connector; nếu SNI thiếu hoặc không khớp, server có thể trả chứng chỉ mặc định. Trường hợp truy cập bằng IP cũng dễ làm lộ lỗi vì client có thể không gửi SNI như khi truy cập bằng DNS.

Kiểm tra chứng chỉ mà endpoint thực sự trả về:

```bash
openssl s_client -connect api.example.com:8443 \
  -servername api.example.com -showcerts
```

Tham số `-servername` rất quan trọng khi kiểm tra SNI. Nếu bỏ tham số này, kết quả có thể phản ánh chứng chỉ mặc định thay vì chứng chỉ dành cho hostname ứng dụng. Hãy so sánh kết quả khi gửi SNI đúng, gửi SNI khác và không gửi SNI nếu cần xác minh cấu hình virtual host.

Lưu chứng chỉ leaf ra file PEM để xem thông tin:

```bash
openssl x509 -in server-leaf.pem -noout \
  -subject -issuer -dates -ext subjectAltName
```

Đối chiếu SAN với hostname client dùng, issuer với CA dự kiến, `notBefore` và `notAfter` với thời gian hiện tại. Nếu chứng chỉ chưa có hiệu lực hoặc đã hết hạn, kiểm tra cả đồng hồ hệ thống và đồng hồ của thiết bị client. Sai lệch thời gian có thể làm một chứng chỉ hợp lệ bị đánh giá là chưa có hiệu lực hoặc đã hết hạn.

### 3.2. Chuỗi chứng chỉ và truststore

Một chuỗi chứng chỉ máy chủ thường gồm chứng chỉ leaf và một hoặc nhiều intermediate CA dẫn tới root CA. Server thường cần gửi leaf cùng các intermediate cần thiết; client đã có root CA đáng tin cậy trong trust store của nó. Thiếu intermediate là nguyên nhân phổ biến khiến một số client báo lỗi chuỗi chứng chỉ trong khi client khác vẫn kết nối được do đã cache hoặc có sẵn intermediate.

Phân biệt hai loại kho khóa:

- **Keystore của server:** chứa private key và chứng chỉ máy chủ tương ứng, thường dưới dạng một `PrivateKeyEntry` có certificate chain. Tomcat dùng nó để chứng minh danh tính của server trong handshake.
- **Truststore:** chứa CA hoặc chứng chỉ mà một bên tin cậy. Với connector Tomcat bật mTLS, truststore được dùng để xác minh chứng chỉ client. Ở chiều kết nối đi ra, ứng dụng Java hoặc proxy có thể dùng truststore riêng để xác minh server bên ngoài.

Không nhầm truststore của JVM với keystore của connector. Việc thêm CA vào truststore không tạo ra private key cho Tomcat; ngược lại, cài chứng chỉ server vào keystore không khiến client tự động tin CA phát hành chứng chỉ đó.

Kiểm tra nội dung keystore PKCS12:

```bash
keytool -list -v -keystore conf/app-server.p12 -storetype PKCS12
```

Nhập mật khẩu khi được hỏi. Entry dùng cho HTTPS cần là `PrivateKeyEntry`, có private key và chain phù hợp; một `trustedCertEntry` đơn lẻ không thể thay thế server key pair. Kiểm tra alias đang được chọn, số lượng chứng chỉ trong chain, subject, issuer và thời hạn. Không ghi mật khẩu keystore vào lịch sử shell hoặc chia sẻ output chứa thông tin bí mật.

Để xác minh chain từ phía client với CA bundle đã được phê duyệt, dùng:

```bash
openssl s_client -connect api.example.com:8443 \
  -servername api.example.com -showcerts \
  -verify 5 -verify_return_error -CAfile ca-bundle.pem
```

Đọc phần `Verify return code` và thông tin chứng chỉ. `ca-bundle.pem` phải là tập CA tin cậy của môi trường kiểm tra. Đừng đưa root CA bất kỳ vào bundle chỉ để làm cho lệnh kiểm tra thành công; hãy xác nhận fingerprint và nguồn phát hành trước khi tin cậy CA.

### 3.3. Chứng chỉ và private key phải là một cặp

Tomcat phải có private key tương ứng với public key trong chứng chỉ leaf. Nếu thay file chứng chỉ mà giữ private key cũ, server có thể không khởi động được SSL host hoặc handshake thất bại. Với PEM, có thể so sánh fingerprint của public key trích xuất từ chứng chỉ và private key:

```bash
openssl x509 -in server-cert.pem -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in server-key.pem -pubout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256
```

Hai fingerprint phải giống nhau. Bảo vệ file private key trong toàn bộ quá trình kiểm tra; không gửi file này qua chat, ticket hoặc log. Ngoài việc khớp cặp khóa, kiểm tra thuật toán, độ dài khóa, Key Usage và Extended Key Usage có phù hợp với chính sách TLS của client hay không.

## 4. Kiểm tra phiên bản TLS, cipher suite và thuật toán

Trong handshake, client và server phải tìm được tập tham số bảo mật tương thích. Những tham số này bao gồm phiên bản TLS, cipher suite, thuật toán chữ ký, nhóm trao đổi khóa và các chính sách mật mã của JDK/provider. Nếu client chỉ hỗ trợ một tập đã bị server vô hiệu hóa, handshake có thể kết thúc bằng `protocol_version` hoặc `handshake_failure`.

Kiểm tra từng phiên bản TLS độc lập:

```bash
openssl s_client -connect api.example.com:8443 \
  -servername api.example.com -tls1_2 -brief

openssl s_client -connect api.example.com:8443 \
  -servername api.example.com -tls1_3 -brief
```

Nếu TLS 1.2 thành công nhưng TLS 1.3 thất bại, hãy kiểm tra khả năng TLS 1.3 của JDK/provider, cấu hình connector và chính sách cipher TLS 1.3. Nếu cả hai đều thất bại, kiểm tra lại endpoint, SNI, chứng chỉ và log hai phía. Kết quả từ OpenSSL trên máy quản trị không chứng minh rằng mọi client Java hoặc thiết bị trong production có cùng bộ thuật toán.

Các nguyên nhân thường gặp gồm:

- JDK quá cũ hoặc provider không hỗ trợ phiên bản TLS mà client yêu cầu.
- Cấu hình `protocols` giới hạn server vào phiên bản không được client hỗ trợ.
- `jdk.tls.disabledAlgorithms` hoặc chính sách bảo mật của provider loại bỏ thuật toán, độ dài khóa hoặc chữ ký của chứng chỉ.
- Server chỉ có chứng chỉ RSA trong khi cấu hình hoặc client yêu cầu một kiểu xác thực không tương thích, hoặc ngược lại với chứng chỉ ECDSA.
- Cipher suite bị giới hạn quá chặt hoặc được cấu hình bằng tên không phù hợp với TLS provider đang chạy.
- Client cũ chỉ hỗ trợ TLS 1.0/1.1 hoặc thuật toán yếu đã bị chính sách bảo mật hiện đại vô hiệu hóa.

Ưu tiên dùng TLS 1.2 và TLS 1.3 khi toàn bộ client, JDK và hạ tầng hỗ trợ. Không bật lại SSLv3, TLS 1.0, TLS 1.1, cipher yếu hoặc thuật toán lỗi thời chỉ để làm một client cũ kết nối được. Nếu bắt buộc duy trì client cũ, hãy xác định rõ phạm vi, đánh giá rủi ro và lập kế hoạch nâng cấp client hoặc cô lập endpoint tương thích trong thời gian chuyển đổi.

Cipher suite của TLS 1.3 có quy tắc đặt tên và thương lượng khác TLS 1.2. Không sao chép danh sách cipher của TLS 1.2 vào cấu hình TLS 1.3 một cách máy móc. Hãy dùng danh sách được JDK/provider hiện tại hỗ trợ và kiểm tra bằng kết nối thực tế.

## 5. Kiểm tra cấu hình HTTPS connector của Tomcat

Với cấu hình SSLHostConfig, connector phải bật SSL và có ít nhất một cấu hình chứng chỉ hợp lệ. Ví dụ sau minh họa keystore PKCS12 cho một HTTPS connector:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="${catalina.base}/conf/app-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="${keystore.password}"
            certificateKeyAlias="tomcat" />
    </SSLHostConfig>
</Connector>
```

Đây là ví dụ cấu trúc, không phải cấu hình hoàn chỉnh cho mọi môi trường. `${keystore.password}` chỉ hoạt động khi Tomcat được cấu hình nguồn property phù hợp; không giả định mọi biến môi trường đều tự động được thay thế trong `server.xml`. Cấp bí mật qua cơ chế quản lý secret/property được môi trường hỗ trợ, giới hạn quyền đọc file và tránh lưu mật khẩu thật trong repository. Nếu dùng đường dẫn tương đối, xác nhận nó được phân giải theo `catalina.base` như dự kiến.

Khi kiểm tra connector, xác minh lần lượt:

1. `port` là cổng client hoặc proxy thực sự kết nối tới.
2. `SSLEnabled="true"` được đặt trên connector HTTPS.
3. `protocol` là implementation connector hợp lệ trong phiên bản Tomcat đang chạy.
4. File keystore tồn tại, Tomcat có quyền đọc, store type và mật khẩu đúng.
5. Alias trỏ tới `PrivateKeyEntry` có private key và chain phù hợp.
6. `SSLHostConfig` phù hợp với SNI mà client gửi. Nếu có nhiều virtual host TLS, kiểm tra host mặc định và từng `hostName`.
7. `protocols` không loại bỏ toàn bộ phiên bản mà client hợp lệ cần dùng.
8. Log khởi động không có lỗi nạp keystore, phân tích cấu hình hoặc khởi tạo SSL host.

Nếu dùng chứng chỉ PEM thay vì keystore, Tomcat hỗ trợ cấu hình certificate file, private key file và chain file trong phần tử `Certificate` trên các phiên bản phù hợp. Đảm bảo chain file có đúng các intermediate cần thiết và private key khớp với chứng chỉ. Kiểm tra tài liệu phiên bản Tomcat đang triển khai trước khi chuyển đổi giữa cú pháp PEM, JSSE và OpenSSL.

Không trộn thuộc tính cũ của connector với cấu trúc SSLHostConfig theo cách không được phiên bản Tomcat hỗ trợ. Khi nâng cấp Tomcat, rà soát cảnh báo deprecated và cấu hình SSL được tài liệu phiên bản đích khuyến nghị.

## 6. Chẩn đoán xác thực client certificate (mTLS)

Với mTLS, server yêu cầu client chứng minh danh tính bằng chứng chỉ. Server cần tin CA phát hành chứng chỉ client; client cũng phải tin chứng chỉ server như một kết nối TLS thông thường. Hai hướng xác minh dùng truststore khác nhau và cần được điều tra riêng.

Ví dụ cấu hình mTLS bắt buộc trên Tomcat:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig
        protocols="TLSv1.2,TLSv1.3"
        certificateVerification="required"
        truststoreFile="${catalina.base}/conf/client-ca.p12"
        truststoreType="PKCS12"
        truststorePassword="${client.truststore.password}">
        <Certificate
            certificateKeystoreFile="${catalina.base}/conf/app-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="${keystore.password}" />
    </SSLHostConfig>
</Connector>
```

Chỉ bật `certificateVerification="required"` khi tất cả client được yêu cầu thực sự có chứng chỉ phù hợp. Nếu client không gửi chứng chỉ, chứng chỉ hết hạn, thiếu intermediate, không được CA trong truststore ký hoặc không đáp ứng chính sách thuật toán, handshake sẽ thất bại. Giá trị `optional` có thể phù hợp với một số thiết kế chuyển tiếp, nhưng cần xác định rõ ứng dụng xử lý client không có chứng chỉ như thế nào. Không dùng chế độ xác minh lỏng hơn để che giấu lỗi trust chain.

Khi mTLS lỗi, hãy kiểm tra:

- Client có thực sự gửi certificate khi server yêu cầu không.
- Client chọn đúng certificate và private key, đặc biệt khi có nhiều certificate trong kho khóa.
- Certificate client còn hiệu lực, có chain đầy đủ và được CA mà Tomcat tin cậy phát hành không.
- Truststore được cấu hình ở đúng `SSLHostConfig`, đúng đường dẫn, đúng định dạng và đúng mật khẩu không.
- Chính sách `certificateVerification`, độ sâu chain và thuật toán có phù hợp với CA/client không.
- Nếu có proxy ở giữa, proxy có kết thúc mTLS hay chuyển tiếp kết nối TLS nguyên trạng. Nhiều proxy kết thúc TLS sẽ tạo một handshake mới tới backend; chứng chỉ client ban đầu không tự động xuất hiện trong handshake backend.

Không nhầm xác thực chứng chỉ ở tầng TLS với xác thực người dùng trong ứng dụng. HTTP Basic, session, JWT hoặc role authorization chỉ được xử lý sau khi TLS handshake thành công.

## 7. Phân biệt lỗi giao thức, port và ALPN

Một số lỗi tưởng là vấn đề chứng chỉ nhưng thực tế là client và server đang nói hai giao thức khác nhau.

- Client gửi HTTP thuần tới cổng HTTPS: Tomcat nhận byte HTTP trong khi chờ TLS ClientHello và có thể ghi lỗi phân tích request hoặc dữ liệu không hợp lệ.
- Client gửi HTTPS tới cổng HTTP: connector HTTP không thực hiện TLS handshake; log có thể chứa byte nhị phân bắt đầu bằng `0x16` hoặc báo ký tự không hợp lệ trong method.
- Load balancer dùng HTTPS tới backend chỉ phục vụ HTTP, hoặc dùng HTTP tới backend yêu cầu HTTPS: lỗi xuất hiện giữa proxy và Tomcat dù kết nối từ client tới proxy vẫn hoạt động.
- Health check dùng sai scheme/port có thể đánh dấu instance unhealthy, khiến lỗi chỉ xuất hiện ngắt quãng khi load balancer phân phối request.

Kiểm tra đúng giao thức bằng các lệnh riêng biệt:

```bash
# Kiểm tra HTTPS/TLS
curl -v https://api.example.com:8443/health

# Kiểm tra HTTP thuần khi backend được thiết kế để nhận HTTP
curl -v http://127.0.0.1:8080/health
```

Chỉ dùng URL HTTP cho connector HTTP và URL HTTPS cho connector TLS. `curl -k` hoặc `--insecure` có thể giúp cô lập tạm thời lỗi xác minh chứng chỉ trong một lần chẩn đoán, nhưng nó bỏ qua kiểm tra danh tính server. Không dùng tùy chọn này như giải pháp production hoặc trong script kiểm thử bảo mật.

Application-Layer Protocol Negotiation (ALPN) cho phép hai đầu thương lượng giao thức ứng dụng như `h2` hoặc `http/1.1` trong TLS handshake. Nếu xuất hiện `no_application_protocol`, kiểm tra khả năng ALPN của JDK/provider, cấu hình HTTP/2 của connector, client và proxy. Có thể xem ALPN mà endpoint quảng bá bằng:

```bash
openssl s_client -connect api.example.com:8443 \
  -servername api.example.com -alpn h2,http/1.1
```

ALPN thất bại không đồng nghĩa chứng chỉ sai. Trước tiên xác nhận TLS cơ bản hoạt động; sau đó kiểm tra giao thức ứng dụng được hai bên hỗ trợ và cấu hình ở từng chặng proxy.

## 8. Đọc log Tomcat và bật chẩn đoán có kiểm soát

Vì request HTTP chưa được tạo khi handshake thất bại, access log thường không có bản ghi tương ứng. Hãy kiểm tra log khởi động và log Catalina tại thời điểm client thử kết nối. Các thông báo như không nạp được keystore, sai mật khẩu, không tìm thấy alias, không có chứng chỉ phù hợp, không có protocol/cipher chung hoặc lỗi xác minh certificate chain là manh mối quan trọng.

Với connector dùng JSSE, có thể tăng mức log phù hợp cho `org.apache.tomcat.util.net` trong cấu hình JULI của Tomcat để thu thập chi tiết hơn. Trong một khoảng chẩn đoán ngắn, JVM có thể bật:

```text
-Djavax.net.debug=ssl,handshake
```

Tùy chọn này tạo lượng log lớn và có thể tiết lộ metadata kết nối; chỉ bật khi cần, giới hạn thời gian và quyền truy cập log, rồi tắt sau khi thu đủ bằng chứng. Cờ debug JSSE chỉ hữu ích cho đường TLS thực sự dùng JSSE; nếu Tomcat đang dùng OpenSSL Native, hãy dựa vào log của connector và TLS implementation tương ứng. Không bật TRACE hoặc debug TLS lâu dài trên production nếu chưa đánh giá tác động hiệu năng và dung lượng.

Khi đọc log, ghép ba mốc thời gian: log client, log proxy/load balancer và log Tomcat. Dùng đồng bộ thời gian hệ thống để tránh ghép nhầm các kết nối. Nếu Tomcat hoàn toàn không ghi nhận lần thử, kiểm tra xem kết nối có tới đúng máy và đúng port hay đã bị chặn/kết thúc ở thiết bị phía trước.

## 9. Quy trình xử lý sự cố theo thứ tự

Quy trình sau giúp thu hẹp nguyên nhân mà không thay đổi nhiều biến cùng lúc:

1. **Tái hiện và ghi nhận:** lưu hostname, port, thời điểm, client, thông báo lỗi đầy đủ và thao tác gây lỗi. Xác định một client tốt để đối chiếu.
2. **Xác định điểm kết thúc TLS:** kiểm tra client kết nối trực tiếp tới Tomcat hay tới proxy/load balancer. Nếu có nhiều chặng TLS, lập danh sách từng endpoint.
3. **Xác minh TCP và protocol:** xác nhận DNS, listener, port, firewall và scheme HTTP/HTTPS. Loại trừ lỗi kết nối mạng trước khi thay chứng chỉ.
4. **Kiểm tra SNI và chứng chỉ thực tế:** dùng `openssl s_client` với `-servername` đúng; kiểm tra SAN, thời hạn, issuer, chain và certificate mà endpoint đang gửi.
5. **Kiểm tra trust:** xác minh CA bundle của client; nếu mTLS, kiểm tra thêm certificate client và truststore phía Tomcat. Phân biệt truststore của từng bên.
6. **Kiểm tra thương lượng TLS:** thử TLS 1.2 và TLS 1.3 riêng; kiểm tra cipher, chữ ký, key algorithm, JDK/provider và chính sách `disabledAlgorithms`.
7. **Đối chiếu cấu hình Tomcat:** kiểm tra connector, SSLHostConfig, alias, file, quyền đọc, property source và log khởi động. Xác nhận cấu hình đang chạy là cấu hình được sửa.
8. **Áp dụng một thay đổi có mục tiêu:** ví dụ bổ sung intermediate còn thiếu, sửa SAN/SNI, cập nhật keystore hoặc điều chỉnh protocol trong phạm vi chính sách cho phép. Tránh thay nhiều tham số cùng lúc vì sẽ làm mất khả năng xác định nguyên nhân.
9. **Kiểm thử lại từ đúng mạng và client:** xác minh handshake, hostname, chain, phiên bản TLS, ALPN nếu dùng HTTP/2, mTLS nếu bật và request HTTP sau handshake.
10. **Theo dõi sau khắc phục:** kiểm tra log, tỷ lệ lỗi, health check, kết nối từ các nhóm client khác nhau và thời hạn chứng chỉ. Ghi lại nguyên nhân gốc, thay đổi và cách tái hiện.

Sau khi thay keystore hoặc cấu hình connector, thực hiện quy trình reload/restart được hỗ trợ bởi phiên bản và cách triển khai Tomcat đang dùng. Với thay đổi `server.xml` hoặc SSL host, restart Tomcat theo quy trình vận hành thường là cách xác nhận rõ ràng cấu hình mới đã được nạp. Theo dõi log startup để chắc chắn server không tiếp tục dùng chứng chỉ cũ hoặc bỏ qua cấu hình do lỗi cú pháp.

## 10. Các lệnh kiểm tra nhanh

| Mục tiêu | Lệnh hoặc thao tác | Kết quả cần xác nhận |
|---|---|---|
| Xem chứng chỉ server và SNI | `openssl s_client -connect host:8443 -servername host -showcerts` | Đúng leaf certificate và chain được endpoint gửi |
| Xem SAN và thời hạn | `openssl x509 -in server-leaf.pem -noout -subject -issuer -dates -ext subjectAltName` | SAN khớp hostname, chứng chỉ đang trong thời hạn |
| Xác minh chain theo CA đã duyệt | `openssl s_client -connect host:8443 -servername host -verify 5 -verify_return_error -CAfile ca-bundle.pem` | Xác minh thành công với trust anchor đúng |
| Thử TLS 1.2 | `openssl s_client -connect host:8443 -servername host -tls1_2 -brief` | Có phiên bản và cipher được thương lượng |
| Thử TLS 1.3 | `openssl s_client -connect host:8443 -servername host -tls1_3 -brief` | JDK/provider và endpoint hỗ trợ TLS 1.3 |
| Kiểm tra keystore | `keytool -list -v -keystore app-server.p12 -storetype PKCS12` | Có `PrivateKeyEntry`, alias và chain mong muốn |
| Kiểm tra HTTPS theo xác minh mặc định | `curl -v https://host:8443/health` | Xác minh chứng chỉ thành công và nhận được HTTP response |

Các lệnh OpenSSL và keytool có thể khác đôi chút theo phiên bản. Chạy chúng từ máy có cùng đường mạng với client gặp lỗi khi cần kiểm tra proxy, firewall hoặc DNS. Khi dùng `curl -k`, hãy ghi rõ đó chỉ là phép thử cô lập xác minh certificate; kết quả thành công với `-k` không chứng minh cấu hình TLS an toàn.

## 11. Phòng ngừa tái diễn

- Theo dõi ngày hết hạn của leaf và intermediate certificate; cảnh báo đủ sớm để có thời gian gia hạn, triển khai và xác minh.
- Quản lý private key và mật khẩu keystore bằng secret manager hoặc cơ chế bảo vệ phù hợp. Giới hạn quyền đọc, kiểm soát sao lưu và không commit bí mật vào Git.
- Chuẩn hóa TLS policy giữa Tomcat, JDK, proxy và client. Duy trì TLS 1.2/1.3 theo ma trận tương thích đã kiểm thử; loại bỏ giao thức và cipher lỗi thời.
- Kiểm thử certificate chain, hostname/SAN, SNI, ALPN và mTLS trong pipeline triển khai hoặc kiểm tra trước production.
- Khi xoay vòng chứng chỉ, xác minh cặp private key, alias, chain, quyền file và đường dẫn cấu hình trước khi restart/reload. Theo dõi endpoint sau khi triển khai để phát hiện instance còn dùng chứng chỉ cũ.
- Ghi rõ TLS kết thúc ở đâu, ai sở hữu chứng chỉ từng chặng, truststore nào được dùng và quy trình gia hạn thuộc trách nhiệm của nhóm nào.
- Không tắt xác minh hostname, không dùng trust-all manager, không bỏ qua chain validation và không hạ cấp TLS để che lỗi. Những cách này biến lỗi dễ quan sát thành lỗ hổng xác thực máy chủ.

Một sự cố TLS được xử lý đúng khi xác định được handshake thất bại ở chặng nào, bên nào từ chối và điều kiện cụ thể gây từ chối. Khi đã có bằng chứng đó, thay đổi cấu hình hoặc chứng chỉ sẽ nhỏ hơn, dễ kiểm chứng hơn và ít ảnh hưởng tới các client đang hoạt động.
