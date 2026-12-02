# Thiết lập HTTPS và xác minh chuỗi chứng chỉ

HTTPS bảo vệ dữ liệu trao đổi giữa client và Apache Tomcat bằng TLS. Để kết nối được tin cậy, Tomcat phải trình bày chứng chỉ máy chủ phù hợp với tên miền client truy cập, giữ private key an toàn và cung cấp đủ chứng chỉ trung gian để client xây dựng chuỗi tin cậy tới một CA mà client tin cậy.

Bài thực hành này hướng dẫn tạo keystore PKCS#12, sinh CSR, nhận chứng chỉ từ CA, nhập chứng chỉ và intermediate CA, cấu hình HTTPS Connector bằng `SSLHostConfig`, sau đó xác minh bằng `keytool`, `openssl` và `curl`. Bài cũng phân biệt TLS kết thúc tại Tomcat với TLS kết thúc tại reverse proxy, giải thích truststore cho kết nối mTLS và trình bày cách xử lý lỗi, gia hạn chứng chỉ trong production.

Mục tiêu là có thể đưa một endpoint Tomcat từ HTTP sang HTTPS có kiểm chứng, giải thích được vì sao client tin hoặc từ chối chứng chỉ và tìm đúng nguyên nhân khi chuỗi chứng chỉ bị thiếu hoặc không hợp lệ.

## 1. TLS xác minh điều gì?

Khi client mở kết nối HTTPS, hai bên thực hiện TLS handshake trước khi trao đổi HTTP. Trong quá trình này, server gửi chứng chỉ máy chủ và các thông tin cần thiết để thiết lập khóa phiên. Client xác minh chứng chỉ trước khi chấp nhận server.

Client thường kiểm tra các điều kiện sau:

- Chứng chỉ còn hiệu lực tại thời điểm hiện tại, dựa trên `Not Before` và `Not After`.
- Tên host client truy cập khớp với một mục Subject Alternative Name (SAN) trong chứng chỉ.
- Chứng chỉ được ký trực tiếp hoặc gián tiếp bởi CA mà client tin cậy.
- Chữ ký và chuỗi chứng chỉ hợp lệ, không có chứng chỉ trung gian bị thiếu hoặc sai thứ tự.
- Chứng chỉ được phép dùng cho mục đích xác thực máy chủ TLS, thường thể hiện qua Extended Key Usage `serverAuth`.
- Thuật toán, khóa và phiên bản TLS đáp ứng chính sách bảo mật của client.

Tên Common Name (CN) trong Subject từng được dùng để xác định hostname, nhưng client hiện đại dựa vào SAN. Vì vậy, chỉ đặt `CN=app.example.com` không đảm bảo chứng chỉ hợp lệ cho hostname đó; SAN phải chứa `DNS:app.example.com`. Nếu người dùng truy cập bằng nhiều tên, mỗi tên phải xuất hiện trong SAN tương ứng hoặc được bao phủ bởi wildcard phù hợp.

TLS cung cấp mã hóa, toàn vẹn dữ liệu và xác thực endpoint. HTTPS không tự xác nhận nội dung ứng dụng là an toàn, cũng không thay thế xác thực người dùng, phân quyền hoặc kiểm soát đầu vào.

## 2. Hiểu chuỗi chứng chỉ (certificate chain)

Một PKI phổ biến có cấu trúc phân cấp:

```mermaid
flowchart TD
    R[Root CA - trust anchor] --> I[Intermediate / Issuing CA]
    I --> L[Server certificate - app.example.com]
    C[Browser / Java client truststore] -. tin cậy .-> R
    L --> H[HTTPS endpoint trên Tomcat]
```

Chứng chỉ máy chủ (leaf certificate) được CA trung gian ký. CA trung gian được CA gốc ký. Client đã cài hoặc tin cậy CA gốc sẽ kiểm tra chữ ký theo chuỗi từ leaf lên intermediate rồi tới root.

Khi handshake, server thường gửi chứng chỉ leaf và các intermediate cần thiết. Client đã có root CA làm trust anchor trong truststore hoặc kho tin cậy của hệ điều hành. Server thường không cần gửi root CA vì client phải tự có trust anchor; việc gửi root không làm cho một CA lạ trở nên đáng tin.

Thứ tự chuỗi thường là:

1. Chứng chỉ máy chủ của `app.example.com`.
2. Intermediate CA trực tiếp ký chứng chỉ máy chủ.
3. Các intermediate cấp cao hơn nếu có.

Một số CA cung cấp `fullchain.pem` chứa leaf và intermediate theo thứ tự này. Cần đọc hướng dẫn của CA và kiểm tra kết quả thực tế từ endpoint. Không nhầm file chứng chỉ leaf với bundle chain, cũng không nhầm truststore của client với keystore chứa private key của server.

## 3. Keystore và truststore khác nhau thế nào?

| Thành phần | Nội dung chính | Dùng ở đâu |
|---|---|---|
| Server keystore | Private key của Tomcat và certificate chain tương ứng | Tomcat trình bày danh tính máy chủ trong TLS handshake |
| Truststore | Các CA hoặc chứng chỉ được tin cậy | JVM xác minh chứng chỉ peer; trong mTLS, Tomcat dùng để xác minh client certificate |
| Client keystore | Private key và certificate của client | Client trình bày danh tính khi server yêu cầu mutual TLS |

Đối với HTTPS server thông thường, Tomcat cần server keystore. Client cần tin cậy CA phát hành chứng chỉ server. Nếu CA là public CA phổ biến, browser và nhiều JVM đã có root CA tương ứng. Nếu dùng CA nội bộ, cần phân phối root CA nội bộ tới các client theo quy trình quản lý trust.

Truststore của Tomcat không phải nơi thay thế server keystore. Nếu bật mutual TLS (mTLS), Tomcat còn cần truststore chứa CA được phép cấp client certificate. Khi đó hai hướng xác minh diễn ra độc lập: client xác minh server bằng truststore của client; server xác minh client bằng truststore được cấu hình cho SSLHostConfig.

## 4. Chuẩn bị tên miền, CA và thư mục lưu chứng chỉ

Giả sử endpoint cần bảo vệ là `app.example.com`, Tomcat chạy trên Linux và nhận HTTPS tại cổng `8443`. Thay hostname, đường dẫn, CA và cổng bằng thông tin môi trường thật.

Trước khi tạo CSR, xác định:

- Tên DNS mà client thực sự sử dụng, bao gồm alias và tên nội bộ nếu có.
- CA sẽ phát hành chứng chỉ: public CA hay CA nội bộ của tổ chức.
- Chứng chỉ cần SAN nào, thời hạn bao lâu, thuật toán và kích thước khóa được chính sách cho phép.
- TLS kết thúc tại Tomcat hay tại reverse proxy/load balancer.
- Cách phân phối root CA tới browser, JVM, container và các hệ thống tích hợp.

Tạo thư mục riêng để lưu tài liệu TLS. Ví dụ:

```bash
sudo install -d -o root -g tomcat -m 0750 /etc/tomcat/tls
```

Tài khoản Tomcat cần quyền đọc keystore nhưng không cần quyền ghi. Private key và keystore phải được bảo vệ bằng quyền hệ thống tệp, backup được kiểm soát và quy trình quản lý secret. Không commit keystore, private key hoặc mật khẩu vào Git, image container hay log.

Trong lab có thể dùng CA thử nghiệm. Trong production, sử dụng CA được client tin cậy theo chính sách tổ chức; không đưa self-signed certificate vào production chỉ để bỏ qua cảnh báo browser.

## 5. Tạo PKCS#12 keystore và CSR bằng keytool

`keytool` đi kèm JDK. Kiểm tra phiên bản và lệnh có sẵn:

```bash
keytool -help
```

Tạo cặp khóa và keystore PKCS#12. Lệnh dưới đây tạo RSA 3072 bit, dùng alias `tomcat` và khai báo SAN cho hostname ví dụ:

```bash
keytool -genkeypair \
  -alias tomcat \
  -keyalg RSA \
  -keysize 3072 \
  -sigalg SHA256withRSA \
  -validity 90 \
  -dname "CN=app.example.com, OU=Platform, O=Example, C=VN" \
  -ext "SAN=dns:app.example.com,dns:app.internal.example.com" \
  -storetype PKCS12 \
  -keystore /etc/tomcat/tls/tomcat.p12
```

`keytool` sẽ yêu cầu mật khẩu keystore. Dùng mật khẩu mạnh theo chính sách secret của tổ chức. Không thêm mật khẩu trực tiếp vào command line hoặc commit vào script. `-validity` ở lệnh này áp dụng cho chứng chỉ tự ký tạm thời được tạo cùng key pair; thời hạn chứng chỉ CA phát hành sẽ do CA quyết định.

Sinh Certificate Signing Request (CSR) từ chính alias vừa tạo:

```bash
keytool -certreq \
  -alias tomcat \
  -file /etc/tomcat/tls/tomcat.csr \
  -keystore /etc/tomcat/tls/tomcat.p12 \
  -storetype PKCS12 \
  -ext "SAN=dns:app.example.com,dns:app.internal.example.com"
```

Gửi CSR cho CA theo quy trình được phê duyệt. Private key vẫn nằm trong keystore; chỉ gửi CSR và thông tin cần thiết cho CA. Không gửi file `tomcat.p12` hoặc private key cho CA.

CA có thể yêu cầu SAN được cấu hình trong mẫu phát hành hoặc xác minh quyền kiểm soát DNS. Sau khi nhận chứng chỉ, kiểm tra chứng chỉ được cấp thực sự chứa đầy đủ SAN, đúng public key tương ứng CSR, đúng thời hạn và đúng mục đích `serverAuth`. Một số CA không tự động giữ lại SAN trong CSR nếu profile phát hành không cho phép; đừng giả định SAN đã được cấp chỉ vì CSR có khai báo.

## 6. Nhập CA và chứng chỉ máy chủ vào keystore

CA thường cung cấp một hoặc nhiều file:

| File ví dụ | Ý nghĩa |
|---|---|
| `server.crt` | Chứng chỉ leaf của hostname |
| `intermediate-ca.pem` | Chứng chỉ CA trung gian ký leaf |
| `root-ca.pem` | Chứng chỉ CA gốc (trust anchor) |
| `fullchain.pem` | Thường gồm leaf và intermediate theo thứ tự, cần xác nhận với CA |

Trước tiên, kiểm tra chứng chỉ CA và chứng chỉ máy chủ:

```bash
keytool -printcert -file /etc/tomcat/tls/root-ca.pem
keytool -printcert -file /etc/tomcat/tls/intermediate-ca.pem
keytool -printcert -file /etc/tomcat/tls/server.crt
```

Đối chiếu Subject, Issuer, serial, thời hạn và fingerprint với thông tin CA cung cấp qua kênh tin cậy. Sau đó nhập CA gốc và intermediate vào keystore dưới các alias riêng để keytool có thể xây dựng đường dẫn chứng chỉ khi nhập certificate reply:

```bash
keytool -importcert \
  -alias org-root-ca \
  -file /etc/tomcat/tls/root-ca.pem \
  -keystore /etc/tomcat/tls/tomcat.p12 \
  -storetype PKCS12

keytool -importcert \
  -alias org-intermediate-ca \
  -file /etc/tomcat/tls/intermediate-ca.pem \
  -keystore /etc/tomcat/tls/tomcat.p12 \
  -storetype PKCS12
```

Xác minh fingerprint của CA trước khi chấp nhận trust entry. Việc nhập chứng chỉ vào keystore là thao tác thiết lập tin cậy; không xác nhận fingerprint từ một nguồn độc lập có thể khiến bạn tin nhầm CA.

Tiếp theo, nhập certificate reply cho đúng alias `tomcat` đã tạo private key:

```bash
keytool -importcert \
  -alias tomcat \
  -file /etc/tomcat/tls/server.crt \
  -keystore /etc/tomcat/tls/tomcat.p12 \
  -storetype PKCS12
```

Nếu CA phát hành nhiều intermediate, nhập đủ các intermediate liên quan trước khi nhập certificate reply. Một số CA cung cấp certificate reply ở dạng PKCS#7 hoặc bundle riêng; làm theo định dạng và hướng dẫn của CA. Khi keytool báo không xây dựng được chain, kiểm tra intermediate bị thiếu, sai CA, sai alias hoặc chứng chỉ leaf không tương ứng private key trong keystore. Không xóa alias private key rồi nhập leaf như một trusted certificate mới; cách đó không tạo được server identity có private key.

Kiểm tra alias sau khi nhập:

```bash
keytool -list -v \
  -alias tomcat \
  -keystore /etc/tomcat/tls/tomcat.p12 \
  -storetype PKCS12
```

Kết quả phải cho thấy `Entry type: PrivateKeyEntry`, certificate chain có độ dài phù hợp và leaf certificate có SAN đúng. Nếu alias chỉ là `trustedCertEntry`, keystore không có private key để Tomcat chứng minh danh tính server.

## 7. Cấu hình HTTPS Connector trong Tomcat

Với các phiên bản Tomcat hiện đại, cấu hình TLS nằm trong `SSLHostConfig` và phần tử `Certificate` bên trong HTTPS Connector. Ví dụ dưới đây dùng PKCS#12:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="150"
    SSLEnabled="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="/etc/tomcat/tls/tomcat.p12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="tomcat" />
    </SSLHostConfig>
</Connector>
```

Đặt Connector vào bên trong `<Service>` trong `conf/server.xml` của đúng `CATALINA_BASE`. Đường dẫn keystore tuyệt đối giúp tránh nhầm thư mục làm việc. Thay mật khẩu mẫu bằng secret được quản lý an toàn. Nếu dùng placeholder/property replacement, phải cấu hình nguồn property được Tomcat hỗ trợ và kiểm tra giá trị được nạp trong môi trường thật; không giả định mọi biến môi trường tự động được thay thế trong `server.xml`.

Giới hạn quyền đọc keystore cho tài khoản chạy Tomcat. File cấu hình chứa thông tin truy cập keystore cũng phải được bảo vệ. Không bật quyền ghi keystore cho user chạy ứng dụng nếu không có yêu cầu vận hành cụ thể.

Các thuộc tính chính:

- `port`: cổng HTTPS mà Connector lắng nghe.
- `SSLEnabled`: bật TLS cho Connector.
- `protocols`: danh sách phiên bản TLS được cho phép, cần phù hợp JDK và chính sách bảo mật.
- `certificateKeystoreFile`: đường dẫn tới keystore có private key và chứng chỉ server.
- `certificateKeystoreType`: loại keystore, ví dụ `PKCS12`.
- `certificateKeyAlias`: alias private key cần dùng khi keystore có nhiều entry.

Không sao chép nguyên xi cấu hình này vào mọi phiên bản Tomcat mà không đối chiếu tài liệu phiên bản. Các thuộc tính SSL và cú pháp cấu hình có thể khác giữa các thế hệ Tomcat. Cấu hình `SSLHostConfig`/`Certificate` là kiểu cấu hình được dùng ở các phiên bản Tomcat hiện đại; nếu hệ thống đang dùng bản cũ, nâng cấp hoặc làm theo đúng tài liệu của bản đó.

### 7.1. Xử lý cổng HTTP và chuyển hướng HTTPS

Có thể giữ HTTP Connector ở cổng `8080` và HTTPS Connector ở `8443`. Thuộc tính `redirectPort="8443"` trên HTTP Connector chỉ cung cấp cổng đích khi một security constraint yêu cầu transport guarantee `CONFIDENTIAL`; nó không tự động chuyển mọi request HTTP sang HTTPS.

Nếu muốn chuyển hướng toàn bộ HTTP, cấu hình redirect tại reverse proxy/load balancer hoặc tạo chính sách redirect rõ ràng ở tầng ứng dụng/container. Kiểm thử redirect, method, path, query string và cookie sau khi triển khai. Tránh redirect loop khi proxy kết thúc TLS bên ngoài nhưng backend Tomcat nhận HTTP.

## 8. Chọn mô hình TLS khi có reverse proxy

Trước khi kiểm thử, xác định nơi TLS kết thúc. Hai mô hình thường gặp:

| Mô hình | Đường đi | Nơi giữ chứng chỉ public |
|---|---|---|
| TLS termination tại Tomcat | Client HTTPS → Tomcat HTTPS Connector | Tomcat keystore |
| TLS termination tại proxy | Client HTTPS → Proxy; proxy chuyển HTTP hoặc HTTPS tới Tomcat | Proxy giữ chứng chỉ public; nếu upstream HTTPS thì Tomcat còn có chứng chỉ backend |

Với TLS termination tại Tomcat, chứng chỉ phải khớp hostname mà client sử dụng. Nếu có reverse proxy TCP passthrough, Tomcat vẫn trực tiếp thực hiện TLS handshake và cần chứng chỉ public tương ứng.

Với TLS termination tại reverse proxy, browser xác minh chứng chỉ của proxy. Tomcat có thể nhận HTTP trên mạng nội bộ. Trong trường hợp này, Tomcat cần nhận biết request gốc là HTTPS để tạo redirect, URL tuyệt đối và cookie Secure đúng cách. Có thể dùng `RemoteIpValve` với `protocolHeader="X-Forwarded-Proto"` và danh sách proxy tin cậy phù hợp. Chỉ tin header forwarded từ proxy được kiểm soát; client Internet không được tự gửi header để giả mạo scheme hoặc địa chỉ nguồn.

Nếu proxy kết nối tới Tomcat bằng HTTPS, proxy phải xác minh chứng chỉ backend theo hostname/SAN của upstream và truststore của proxy. Không tắt xác minh chứng chỉ upstream để chữa lỗi tạm thời; hãy cài đúng CA và dùng hostname khớp SAN.

## 9. Kiểm tra keystore và chứng chỉ trước khi khởi động

Kiểm tra nội dung keystore:

```bash
keytool -list -v \
  -keystore /etc/tomcat/tls/tomcat.p12 \
  -storetype PKCS12
```

Kiểm tra alias `tomcat` là `PrivateKeyEntry`, chain length, Subject, Issuer, SAN, thời hạn và thuật toán. Kiểm tra chứng chỉ leaf bằng OpenSSL:

```bash
openssl x509 \
  -in /etc/tomcat/tls/server.crt \
  -noout -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage
```

Nếu CA cung cấp certificate bundle, kiểm tra từng certificate trong bundle để đảm bảo đúng thứ tự và Issuer/Subject liên kết. Fingerprint của chứng chỉ CA phải khớp giá trị được xác nhận qua kênh độc lập.

Kiểm tra XML `server.xml` bằng cách khởi động Tomcat trong staging hoặc môi trường kiểm thử và đọc log startup. Không có lệnh `keytool` nào thay thế được phép thử TLS handshake thật trên Connector.

## 10. Khởi động và xác minh HTTPS

Khởi động Tomcat theo process manager hoặc script đang dùng. Theo dõi log `catalina` của đúng `CATALINA_BASE` để xác nhận Connector khởi tạo thành công và không có lỗi đọc keystore, mật khẩu, alias hoặc bind port.

### 10.1. Kiểm tra bằng curl

Với CA public đã được hệ điều hành tin cậy:

```bash
curl -v https://app.example.com:8443/health
```

Với CA nội bộ chưa có trong trust store mặc định của máy kiểm thử, chỉ định root CA đã xác minh:

```bash
curl -v \
  --cacert /etc/tomcat/tls/root-ca.pem \
  https://app.example.com:8443/health
```

Không dùng `curl -k` hoặc `--insecure` làm tiêu chí thành công. Tùy chọn đó bỏ qua việc xác minh chứng chỉ, vì vậy chỉ có thể dùng trong phép thử cô lập để chẩn đoán một handshake; nó không chứng minh HTTPS được cấu hình đúng.

### 10.2. Kiểm tra chuỗi bằng OpenSSL

```bash
openssl s_client \
  -connect app.example.com:8443 \
  -servername app.example.com \
  -showcerts \
  -verify_return_error \
  -verify_hostname app.example.com \
  -CAfile /etc/tomcat/tls/root-ca.pem
```

Ý nghĩa các tùy chọn:

- `-connect`: địa chỉ và cổng TCP cần kết nối.
- `-servername`: gửi SNI để server chọn đúng virtual host/chứng chỉ.
- `-showcerts`: hiển thị các chứng chỉ server đã gửi trong handshake.
- `-verify_return_error`: dừng với lỗi khi xác minh chuỗi thất bại.
- `-verify_hostname`: xác minh SAN khớp hostname dự kiến.
- `-CAfile`: chỉ định CA tin cậy cho phép thử, đặc biệt hữu ích với CA nội bộ.

Kết quả hợp lệ cần xác minh hostname đúng, chain xây dựng được và `Verify return code: 0 (ok)`. Quan sát danh sách chứng chỉ server gửi để xác nhận leaf và intermediate cần thiết đã có mặt. Nếu không dùng CA nội bộ, có thể bỏ `-CAfile` và dùng trust store mặc định của OpenSSL trên máy kiểm thử.

### 10.3. Kiểm tra từ browser và Java client

Mở đúng URL với hostname trong SAN. Kiểm tra thông tin chứng chỉ trên browser: Subject/SAN, Issuer, thời hạn và đường dẫn Certification Path. Thử cả hostname chính và alias mà ứng dụng hỗ trợ.

Java client dùng truststore riêng có thể không chia sẻ trust store của browser hoặc hệ điều hành. Nếu dùng CA nội bộ, import root CA đã xác minh vào truststore của client hoặc cấu hình truststore riêng cho JVM:

```bash
keytool -importcert \
  -alias org-root-ca \
  -file root-ca.pem \
  -keystore client-truststore.p12 \
  -storetype PKCS12
```

Ví dụ khởi chạy Java client với truststore riêng:

```bash
java \
  -Djavax.net.ssl.trustStore=/etc/myapp/tls/client-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar client.jar
```

Đặt mật khẩu truststore qua cơ chế secret của runtime và cấu hình đúng cho ứng dụng. Các system property trên có thể ảnh hưởng toàn bộ kết nối TLS do JVM thực hiện; nếu ứng dụng có nhiều endpoint với chính sách trust khác nhau, cân nhắc cấu hình SSLContext riêng thay vì thay truststore toàn JVM.

## 11. Cấu hình mutual TLS khi cần xác thực client

HTTPS server thông thường chỉ yêu cầu client xác minh server. Với mTLS, server còn yêu cầu client trình bày certificate. Đây là yêu cầu riêng của hệ thống cần xác thực bằng chứng chỉ máy khách, ví dụ service-to-service hoặc API nội bộ.

Tomcat cần truststore chứa CA được phép cấp client certificate. Ví dụ cấu hình minh họa:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig
        protocols="TLSv1.2,TLSv1.3"
        certificateVerification="required"
        truststoreFile="/etc/tomcat/tls/client-ca-truststore.p12"
        truststorePassword="REPLACE_WITH_SECRET"
        truststoreType="PKCS12">
        <Certificate
            certificateKeystoreFile="/etc/tomcat/tls/tomcat.p12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="tomcat" />
    </SSLHostConfig>
</Connector>
```

`certificateVerification="required"` yêu cầu client gửi certificate hợp lệ theo truststore đã cấu hình. Chỉ bật sau khi đã chuẩn bị client certificate, phân phối CA tin cậy và xác định cách ánh xạ danh tính certificate vào principal/role của ứng dụng. mTLS ở tầng TLS không tự động thay thế authorization ở tầng ứng dụng.

Nếu không cần mTLS, không đặt `certificateVerification="required"`; cấu hình sai có thể khiến browser và client thông thường không kết nối được. Bảo vệ truststore client CA và định kỳ loại bỏ CA hoặc chứng chỉ không còn được phép.

## 12. Củng cố cấu hình TLS

Chỉ bật các phiên bản TLS được JDK, Tomcat và client hỗ trợ theo chính sách hiện hành. Trong hệ thống mới, ưu tiên TLS 1.2 và TLS 1.3; loại bỏ SSL và TLS cũ đã lỗi thời. Không tự đặt danh sách cipher suite dài theo một bài viết cũ. Chính sách cipher phải dựa trên JDK đang dùng, yêu cầu tương thích client và tiêu chuẩn bảo mật của tổ chức.

Các việc cần làm:

- Dùng certificate có SAN đúng, key size và signature algorithm đáp ứng chính sách.
- Bảo vệ private key và keystore bằng quyền hệ thống tệp, secret management và backup có kiểm soát.
- Chỉ mở HTTPS Connector tới các mạng cần thiết; giới hạn cổng quản trị và shutdown.
- Theo dõi ngày hết hạn và có cảnh báo trước thời điểm gia hạn.
- Cấu hình HSTS ở edge hoặc tầng phù hợp sau khi xác nhận toàn bộ hostname/subdomain đã hỗ trợ HTTPS. Không bật `includeSubDomains` hoặc preload khi chưa đánh giá tác động.
- Không ghi private key, keystore password, token hoặc dữ liệu nhạy cảm vào access log.
- Kiểm thử TLS từ các client thật của hệ thống, gồm browser, Java runtime, mobile client và service tích hợp.

Nếu TLS kết thúc tại reverse proxy, chính sách TLS public thường được cấu hình tại proxy. Vẫn phải mã hóa và xác minh kết nối upstream nếu dữ liệu đi qua mạng không tin cậy hoặc chính sách yêu cầu end-to-end encryption.

## 13. Chẩn đoán lỗi HTTPS và certificate chain

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Browser báo chứng chỉ không khớp hostname | SAN thiếu hostname, wildcard không phù hợp hoặc client truy cập alias khác | Kiểm tra URL thực tế và SAN bằng `openssl x509`; yêu cầu CA cấp lại certificate đúng SAN |
| `PKIX path building failed` ở Java client | Client không tin root CA, server thiếu intermediate hoặc truststore cấu hình sai | Kiểm tra chain server gửi, root CA trong truststore, `javax.net.ssl.trustStore` và fingerprint CA |
| `unable to find valid certification path` | Đường dẫn tin cậy không xây dựng được | Bổ sung intermediate ở server, phân phối root CA đúng vào truststore client, kiểm tra Issuer/Subject |
| Tomcat không khởi động HTTPS Connector | Sai đường dẫn, quyền đọc, password, store type hoặc alias | Kiểm tra log startup, `keytool -list -v`, quyền file và cấu hình `server.xml` |
| `Alias name does not identify a key entry` | Alias là trusted certificate thay vì PrivateKeyEntry | Nhập certificate reply vào đúng alias đã tạo key pair; xác nhận `Entry type: PrivateKeyEntry` |
| `Keystore was tampered with, or password was incorrect` | Password sai hoặc file keystore hỏng/không đúng định dạng | Xác nhận password từ secret store, loại keystore PKCS12/JKS và tính toàn vẹn file |
| `No subject alternative DNS name matching` | SAN không chứa hostname client gọi | Cấp lại certificate có SAN chính xác; không dựa vào CN để sửa |
| `handshake_failure` hoặc `protocol_version` | TLS protocol/cipher không giao nhau, client certificate bắt buộc nhưng không được gửi hoặc chính sách mTLS sai | Kiểm tra TLS version, cipher, client auth và log handshake ở hai phía |
| Client nhận chứng chỉ của hostname khác | SNI không được gửi hoặc SSLHostConfig mặc định chọn certificate khác | Kiểm tra SNI, `-servername`, hostName của SSLHostConfig và cấu hình virtual host |
| Chứng chỉ đã hết hạn | Không có cảnh báo/gia hạn hoặc node vẫn dùng file cũ | Kiểm tra ngày hết hạn, triển khai chain mới lên mọi node và restart/reload theo quy trình |

### 13.1. Quy trình khoanh vùng

1. Ghi lại URL, hostname, cổng, client, thời điểm và lỗi đầy đủ. Không chỉ ghi câu “HTTPS lỗi”.
2. Xác nhận TLS kết thúc ở Tomcat hay reverse proxy; xác định đúng endpoint đang được kiểm tra.
3. Kiểm tra chứng chỉ server đang trình bày bằng `openssl s_client -showcerts` và SNI đúng hostname.
4. Kiểm tra SAN, thời hạn, Issuer, chain và fingerprint của từng chứng chỉ.
5. Kiểm tra truststore của client hoặc CA bundle hệ điều hành; với Java, xác minh JVM thực tế đang dùng truststore nào.
6. Đối chiếu log Tomcat và log proxy theo thời điểm để phân biệt lỗi bind, lỗi nạp keystore và handshake failure.
7. Thay đổi một yếu tố, thử lại bằng client có xác minh certificate, rồi kiểm tra lại mọi hostname và tuyến mạng liên quan.

Khi cần chẩn đoán Java TLS, có thể bật `-Djavax.net.debug=ssl,handshake,trustmanager` trong môi trường kiểm thử. Log này có thể rất dài và chứa thông tin nhạy cảm về kết nối; chỉ bật trong thời gian ngắn, bảo vệ file log và tắt sau khi thu thập đủ dữ liệu.

## 14. Gia hạn và luân chuyển chứng chỉ

Không đợi đến ngày hết hạn mới xử lý. Theo dõi `Not After`, đặt cảnh báo theo thời hạn phù hợp với chính sách CA và thời gian cần để xác minh quyền sở hữu tên miền, phát hành, triển khai và kiểm thử.

Quy trình gia hạn an toàn:

1. Kiểm tra hostname/SAN, thuật toán, thời hạn và CA của certificate sắp hết hạn.
2. Quyết định có tạo key pair mới hay tái sử dụng key cũ. Luân chuyển key mới thường được ưu tiên theo chính sách an toàn; tạo keystore/alias mới để có đường rollback rõ ràng.
3. Tạo CSR từ private key mới và gửi CA. Không chuyển private key khỏi máy chủ hoặc secret manager.
4. Nhận leaf và intermediate mới, xác minh fingerprint, SAN, thời hạn và chain.
5. Nhập certificate reply vào keystore mới hoặc alias đã tạo key pair tương ứng. Kiểm tra `PrivateKeyEntry` và chain length.
6. Triển khai keystore mới tới mọi Tomcat node hoặc proxy node. Đảm bảo đúng owner, quyền đọc và secret.
7. Reload TLS configuration hoặc restart theo khả năng của phiên bản Tomcat và quy trình vận hành. Nếu không có quy trình reload đã được kiểm chứng, dùng rolling restart để duy trì dịch vụ.
8. Chạy lại `openssl s_client`, `curl`, browser và Java client; kiểm tra certificate serial, fingerprint, SAN và ngày hết hạn mà endpoint thực sự trình bày.
9. Giữ bản keystore cũ trong kho backup bảo vệ trong thời gian rollback được phê duyệt; xóa key cũ theo quy trình quản lý khóa sau khi hết thời gian lưu giữ.

Không chỉ thay file keystore trên đĩa rồi cho rằng tiến trình Tomcat đã dùng certificate mới. JVM có thể vẫn giữ SSLContext/certificate đã nạp trước đó. Phải xác minh trực tiếp endpoint sau reload/restart và xác nhận mọi node đều trình bày cùng certificate version dự kiến.

## 15. Bài lab: cấp chứng chỉ CA nội bộ và bật HTTPS

Thực hiện trong máy local hoặc staging, sử dụng CA thử nghiệm mà bạn kiểm soát.

**Bước 1: Xác định hostname.** Chọn `app.example.test` và thêm tên đó vào SAN. Dùng DNS nội bộ hoặc mapping hosts cho môi trường lab; hostname trong URL phải khớp SAN.

**Bước 2: Tạo keystore và CSR.** Chạy `keytool -genkeypair` và `keytool -certreq` như phần 5. Giữ file PKCS#12 và private key trong thư mục có quyền hạn chế.

**Bước 3: Ký CSR.** Dùng CA lab phát hành leaf certificate và intermediate chain. Xác nhận CA đưa SAN `DNS:app.example.test` vào certificate.

**Bước 4: Nhập chain.** Xác minh fingerprint root/intermediate, nhập CA certificates vào keystore, sau đó import certificate reply vào alias `tomcat`. Kiểm tra alias là `PrivateKeyEntry`.

**Bước 5: Cấu hình Connector.** Thêm HTTPS Connector cổng `8443` và `SSLHostConfig` trỏ tới keystore. Bảo vệ mật khẩu và file keystore.

**Bước 6: Khởi động và kiểm tra.** Đọc log startup, chạy `openssl s_client` với SNI và CA lab, sau đó gọi endpoint bằng `curl --cacert`.

**Bước 7: Tạo lỗi có chủ đích.** Thử hostname không nằm trong SAN hoặc bỏ root CA khỏi trust bundle của client thử nghiệm. Quan sát lỗi hostname/path validation, sau đó khôi phục cấu hình đúng.

**Bước 8: Kiểm tra HTTP redirect.** Nếu cần redirect toàn bộ HTTP, cấu hình tại proxy hoặc chính sách redirect được chọn. Xác nhận `redirectPort` không bị hiểu nhầm là tự động chuyển mọi request.

**Bước 9: Kiểm tra gia hạn.** Tạo một certificate mới trong môi trường lab, triển khai, reload/restart theo quy trình và xác nhận endpoint trả certificate mới.

## 16. Checklist trước khi đưa HTTPS vào production

- [ ] Hostname client truy cập có trong SAN của certificate.
- [ ] Certificate còn hiệu lực, có mục đích `serverAuth` và thuật toán đáp ứng chính sách.
- [ ] Keystore có `PrivateKeyEntry` và private key khớp certificate leaf.
- [ ] Certificate chain có đủ intermediate theo thứ tự đúng.
- [ ] Root CA được client tin cậy qua truststore/kho tin cậy phù hợp.
- [ ] HTTPS Connector nạp đúng keystore, alias, store type và secret.
- [ ] TLS protocol/cipher tương thích client và đáp ứng chính sách bảo mật.
- [ ] Private key, keystore, truststore và password được bảo vệ; không nằm trong source control hoặc log.
- [ ] `openssl s_client` xác minh được chain và hostname; `curl` chạy không cần bỏ qua xác minh.
- [ ] Browser và Java client thực tế đều tin cậy endpoint.
- [ ] Đã xác định TLS termination tại Tomcat hay proxy và cấu hình forwarded headers từ proxy tin cậy.
- [ ] Nếu dùng mTLS, truststore client CA và quy trình ánh xạ danh tính/authorization đã được kiểm thử.
- [ ] Có giám sát ngày hết hạn, kế hoạch gia hạn, rolling restart và rollback.
- [ ] Mọi node sau load balancer đều trình bày certificate version đúng.

Khi hoàn tất, Tomcat có thể phục vụ HTTPS với danh tính server được client xác minh bằng SAN và certificate chain. Việc kiểm tra từ keystore, TLS handshake và truststore của client giúp phân biệt rõ lỗi cấu hình server với lỗi tin cậy ở phía client, đồng thời tạo quy trình gia hạn có thể kiểm chứng trước khi chứng chỉ hết hạn.
