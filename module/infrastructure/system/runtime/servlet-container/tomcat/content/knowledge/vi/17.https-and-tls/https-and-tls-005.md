# Tên miền, SAN và kiểm tra chứng chỉ máy chủ

Khi người dùng truy cập **https://api.example.com**, trình duyệt không chỉ cần thiết lập được một kết nối mã hóa với Apache Tomcat hoặc reverse proxy phía trước. Nó còn phải xác minh rằng **chứng chỉ máy chủ được trình ra thực sự hợp lệ cho tên api.example.com**.

Tên miền trong URL, bản ghi DNS, **Server Name Indication (SNI)** trong TLS, trường **Subject Alternative Name (SAN)** của chứng chỉ và cấu hình Host/Connector trong Tomcat có liên quan chặt chẽ, nhưng chúng **không cùng một chức năng**. Hiểu sai một mắt xích có thể dẫn tới lỗi *hostname mismatch*, chứng chỉ của website khác, vòng lặp chuyển hướng HTTPS hoặc một kết nối được mã hóa nhưng chưa được xác thực đúng máy chủ.

Bài này nằm trong chương **HTTPS và TLS** của module học kiến trúc, cấu hình và vận hành Apache Tomcat. Sau khi học, người đọc cần phân biệt được DNS/SNI/SAN, hiểu cách client xác minh danh tính máy chủ, biết cấu hình chứng chỉ cho nhiều tên miền và có thể tự chẩn đoán sự cố chứng chỉ khi triển khai WAR phía sau Tomcat, load balancer hoặc reverse proxy.

## 1. Bốn khái niệm không được đánh đồng

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Tên miền trong URL | Client muốn kết nối tới danh tính dịch vụ nào? | api.example.com |
| DNS | Tên đó được phân giải tới địa chỉ mạng nào? | 192.0.2.10 |
| TLS SNI | Client báo cho TLS server biết muốn truy cập tên nào trước khi nhận chứng chỉ? | api.example.com |
| Certificate SAN | Chứng chỉ được CA xác nhận áp dụng cho các danh tính nào? | DNS:api.example.com |

Trong hầu hết kết nối HTTPS, **reference hostname** để kiểm tra chứng chỉ lấy từ hostname của URL ban đầu (hoặc tên đích HTTPS mà ứng dụng thực sự yêu cầu), **không** lấy từ IP sau khi phân giải DNS.

Ví dụ:

~~~text
URL:               https://api.example.com/orders
Reference hostname: api.example.com
DNS result:         192.0.2.10
SNI:                api.example.com
Certificate SAN:    DNS:api.example.com
HTTP Host:          api.example.com
~~~

Các giá trị này thường khớp về tên, nhưng giữ vai trò độc lập:

- DNS giúp tìm địa chỉ để mở TCP connection.
- SNI giúp server chọn cấu hình TLS và chứng chỉ phù hợp.
- SAN cung cấp danh tính mà chứng chỉ được cấp.
- Host hoặc HTTP/2 **:authority** phục vụ định tuyến request ở tầng HTTP.
- Client quyết định có **chấp nhận chứng chỉ cho hostname đang truy cập** hay không.

**DNS trả về IP đúng không chứng minh chứng chỉ đúng.** Một IP có thể phục vụ nhiều website; cùng một website có thể dùng nhiều IP.

## 2. Luồng một kết nối HTTPS từ tên miền đến Servlet

Giả sử ứng dụng Orders chạy trong Tomcat dưới Context path **/orders**, client gọi:

~~~text
https://api.example.com/orders/api/items
~~~

Luồng đơn giản hóa:

~~~mermaid
sequenceDiagram
    participant C as HTTPS client
    participant D as DNS
    participant T as TLS endpoint
    participant A as Tomcat / Webapp

    C->>D: Resolve api.example.com
    D-->>C: IP 192.0.2.10
    C->>T: TCP connection + TLS ClientHello (SNI api.example.com)
    T-->>C: Certificate chain + TLS handshake
    C->>C: Kiểm tra chain, thời hạn, mục đích, SAN
    C->>T: HTTP request với Host / :authority
    T->>A: Định tuyến đến /orders
    A-->>C: HTTPS response
~~~

Chi tiết handshake TLS 1.2/1.3 khác nhau; sơ đồ chỉ nêu thứ tự chức năng quan trọng.

Đường đi có thể thay đổi khi có reverse proxy:

~~~mermaid
flowchart LR
    Client["Browser / API client"]
    DNS["DNS"]
    Proxy["Reverse proxy / Load balancer<br/>TLS termination"]
    Tomcat["Tomcat backend<br/>Connector + Context"]

    Client --> DNS
    Client -->|"TLS, kiểm tra SAN của cert proxy"| Proxy
    Proxy -->|"HTTP hoặc HTTPS backend"| Tomcat
~~~

Trong trường hợp TLS kết thúc tại proxy, **chứng chỉ mà client phải kiểm tra là chứng chỉ của proxy**, không phải chứng chỉ của Tomcat backend. Nếu proxy thiết lập HTTPS thứ hai đến Tomcat, proxy lại đóng vai **TLS client** và phải xác thực chứng chỉ backend theo tên backend mà nó yêu cầu.

## 3. Subject Alternative Name (SAN) là gì?

**Subject Alternative Name** là extension X.509 trong chứng chỉ. Nó có thể chứa nhiều danh tính, trong đó hai loại đặc biệt quan trọng với HTTPS:

- **dNSName**: tên DNS, ví dụ api.example.com.
- **iPAddress**: địa chỉ IP, ví dụ 192.0.2.10 hoặc địa chỉ IPv6.

Ví dụ chứng chỉ:

~~~text
Subject: CN=api.example.com
X509v3 Subject Alternative Name:
    DNS:api.example.com
    DNS:orders.example.com
    DNS:admin.example.net
~~~

Một chứng chỉ có thể hợp lệ cho **nhiều tên miền khác nhau** khi các tên đó được liệt kê hợp lệ trong SAN và chứng chỉ vượt qua những kiểm tra còn lại.

### 3.1. CN và SAN không giống nhau

Trong các hệ thống cũ, trường **Common Name (CN)** trong Subject từng được dùng làm tên máy chủ. Tuy nhiên, xác minh hostname HTTPS hiện đại phải dựa vào danh tính thích hợp trong **SAN**; không nên dựa vào fallback từ CN.

Ví dụ cấu hình có vấn đề:

~~~text
Subject: CN=api.example.com
Subject Alternative Name: không có
~~~

Một số client legacy có thể chấp nhận CN trong điều kiện hạn chế, nhưng nhiều client hiện đại, chính sách PKI công cộng và công cụ kiểm tra yêu cầu SAN.

**Quy tắc triển khai:** đưa mọi tên DNS cần phục vụ vào SAN của chứng chỉ được phát hành, kể cả khi CN đã chứa một tên giống vậy.

### 3.2. SAN có thể chứa nhiều kiểu tên khác

X.509 cũng hỗ trợ các dạng tên khác như URI, email hoặc otherName. Với HTTPS thông thường, việc kiểm tra hostname sử dụng **dNSName** cho tên miền và **iPAddress** cho IP literal.

Không mặc định xem một giá trị URI hoặc email trong SAN là sự thay thế cho dNSName. Quy tắc so khớp phụ thuộc vào loại reference identity và giao thức ứng dụng.

### 3.3. SAN thuộc về chứng chỉ được phát hành

Khi tạo Certificate Signing Request (CSR), người quản trị có thể yêu cầu SAN. Nhưng **CA là bên quyết định nội dung của chứng chỉ cuối cùng** theo chính sách và quy trình xác minh tên miền.

Do đó:

1. Kiểm tra SAN trong CSR trước khi gửi.
2. Kiểm tra SAN trong chứng chỉ thực tế CA trả về.
3. Kiểm tra chứng chỉ thực tế TLS endpoint đang phục vụ.

CSR đúng **không đảm bảo** server đang chạy đúng chứng chỉ mới.

## 4. Quy tắc so khớp hostname với SAN

Ví dụ client truy cập **https://api.example.com**. Client cần tìm một danh tính DNS phù hợp trong SAN của leaf certificate.

### 4.1. Tên miền thông thường

~~~text
URL:        https://api.example.com/
SAN:        DNS:api.example.com
Kết quả:    Phù hợp
~~~

Tên DNS được so khớp theo quy tắc hostname tương ứng, thông thường không phân biệt chữ hoa/chữ thường của nhãn DNS.

Ví dụ không phù hợp:

~~~text
URL:        https://api.example.com/
SAN:        DNS:www.example.com
Kết quả:    Không phù hợp
~~~

Chứng chỉ hợp lệ với **www.example.com** không tự động hợp lệ với **api.example.com** chỉ vì hai tên cùng thuộc example.com.

### 4.2. Đổi tên miền phụ không tự động được chấp nhận

Các tên sau là những danh tính khác nhau:

~~~text
example.com
www.example.com
api.example.com
internal.api.example.com
example.net
~~~

Nếu ứng dụng công khai đồng thời nhiều hostname, cần liệt kê từng tên trong SAN hoặc dùng wildcard phù hợp với chính sách chứng chỉ.

Nếu server redirect từ **example.com** sang **www.example.com**, client cần xác thực kết nối HTTPS tới tên đầu tiên trước khi nhận được redirect. Không thể sử dụng redirect để "bỏ qua" lỗi chứng chỉ của tên gốc.

### 4.3. Port, path và query không nằm trong SAN DNS matching

Với URL:

~~~text
https://api.example.com:8443/orders?status=open
~~~

Reference hostname vẫn là **api.example.com**. Port 8443, Context path /orders và query string không phải thành phần để so khớp DNS SAN.

Một chứng chỉ hợp lệ cho api.example.com có thể dùng ở cổng 443 hoặc 8443 nếu server được cấu hình đúng và chứng chỉ được client tin cậy.

### 4.4. Tên miền quốc tế (IDN)

Tên Unicode có thể cần chuyển sang dạng DNS ASCII tương thích **IDNA (A-label/punycode)** trước khi kiểm tra danh tính. Client và CA cần thực hiện canonicalization theo quy tắc áp dụng.

Không so sánh một chuỗi Unicode hiển thị tùy ý với byte của chứng chỉ. Hãy dùng thư viện TLS/hostname verification tiêu chuẩn và kiểm tra tên A-label được cấp trong SAN khi điều tra lỗi IDN.

## 5. Wildcard SAN: phạm vi và giới hạn

Một chứng chỉ có thể có:

~~~text
Subject Alternative Name:
    DNS:*.example.com
~~~

Theo quy tắc so khớp wildcard HTTPS thường được hỗ trợ, dấu * ở nhãn bên trái đại diện cho **một nhãn DNS**.

| Hostname client truy cập | SAN là DNS:*.example.com | Kết quả thường gặp |
|---|---|---|
| api.example.com | Khớp | Phù hợp |
| www.example.com | Khớp | Phù hợp |
| example.com | Không khớp | Thiếu tên gốc |
| v1.api.example.com | Không khớp | Có hai nhãn bên trái |
| api.example.net | Không khớp | Khác miền gốc |

Nếu muốn hỗ trợ cả apex domain và các subdomain một cấp, chứng chỉ có thể yêu cầu:

~~~text
DNS:example.com
DNS:*.example.com
~~~

### 5.1. Không coi wildcard là quyền truy cập mọi miền

Wildcard chỉ áp dụng cho phạm vi danh tính được phép và theo chính sách phát hành của CA. Các CA công cộng không cho phép tự do cấp wildcard ở public suffix, chẳng hạn toàn bộ một TLD.

Hơn nữa, wildcard không thay thế DNS, SNI, HTTP routing hoặc kiểm soát quyền truy cập. Một chứng chỉ wildcard không tạo ra các virtual host hay endpoint tương ứng.

### 5.2. Rủi ro khi chia sẻ private key của wildcard

Dùng cùng một wildcard certificate/private key cho nhiều dịch vụ giúp đơn giản hóa vận hành nhưng làm tăng **blast radius** khi private key bị lộ: nhiều hostname có thể bị ảnh hưởng.

Nên cân nhắc:

- Chỉ dùng wildcard nếu thực sự cần.
- Giới hạn quyền truy cập private key.
- Không sao chép private key đến quá nhiều máy không cần thiết.
- Có chính sách rotate/revoke khi bị lộ.
- Dùng chứng chỉ riêng cho những miền hoặc service có yêu cầu cô lập cao.

## 6. Truy cập HTTPS bằng địa chỉ IP

Khi URL chứa IP literal, client cần một danh tính IP phù hợp trong SAN loại **iPAddress**.

Ví dụ:

~~~text
URL: https://192.0.2.10:8443/
SAN: IP Address:192.0.2.10
Kết quả: phù hợp về danh tính IP
~~~

Khác với:

~~~text
URL: https://192.0.2.10:8443/
SAN: DNS:api.example.com
Kết quả: không phù hợp với IP literal
~~~

Và:

~~~text
URL: https://192.0.2.10:8443/
SAN: DNS:192.0.2.10
Kết quả: không phải IP SAN chuẩn cho IP literal
~~~

Địa chỉ IP trong URL không được chuyển thành một tên miền qua reverse DNS để so khớp với DNS SAN theo cách tùy tiện. Nếu chứng chỉ dành cho api.example.com, hãy truy cập bằng **https://api.example.com** và điều chỉnh DNS/hosts/test routing thay vì bỏ kiểm tra hostname.

### 6.1. Test tới IP cụ thể nhưng vẫn kiểm tra domain

Khi cần kiểm thử một máy backend trước khi cập nhật DNS public, có thể dùng curl **--resolve**:

~~~bash
curl --verbose \
  --resolve api.example.com:8443:192.0.2.10 \
  https://api.example.com:8443/health
~~~

Cách này buộc kết nối đi đến IP được chỉ định nhưng **giữ hostname trong URL** cho TLS SNI, hostname verification và HTTP Host. Vì vậy có thể kiểm tra một TLS endpoint tại IP staging mà không cần tắt xác minh chứng chỉ.

Địa chỉ 192.0.2.10 thuộc dải dành cho tài liệu minh họa; phải thay bằng IP thử nghiệm thật trong môi trường của bạn.

Đừng dùng tùy chọn bỏ xác minh chứng chỉ để coi bài kiểm tra là thành công.

### 6.2. IPv6

Với địa chỉ IPv6 literal trong URL, cú pháp URL có dấu ngoặc vuông quanh IP:

~~~text
https://[2001:db8::10]:8443/
~~~

Chứng chỉ phải có mục iPAddress tương ứng nếu client xác minh theo IP literal. Kiểm tra cả IPv4 và IPv6 khi cùng hostname có bản ghi A và AAAA; có trường hợp một tuyến hoặc một node phục vụ nhầm chứng chỉ.

## 7. SNI giúp server chọn chứng chỉ, không thay thế kiểm tra SAN

**SNI (Server Name Indication)** là extension của TLS ClientHello. Nó cho phép client chỉ rõ tên host mong muốn trước khi server gửi chứng chỉ.

Điều này rất quan trọng khi nhiều tên miền chia sẻ một IP và cổng 443.

~~~mermaid
flowchart TD
    OneIP["192.0.2.10:443"]
    CH1["ClientHello: SNI api.example.com"]
    CH2["ClientHello: SNI admin.example.net"]
    C1["TLS certificate cho api.example.com"]
    C2["TLS certificate cho admin.example.net"]

    CH1 --> OneIP
    CH2 --> OneIP
    OneIP -->|"Chọn cấu hình theo SNI"| C1
    OneIP -->|"Chọn cấu hình theo SNI"| C2
~~~

Các nhánh trong sơ đồ biểu diễn hai handshake độc lập, không phải một connection dùng hai chứng chỉ.

### 7.1. SNI và SAN có vai trò khác nhau

- **SNI** là gợi ý tên máy chủ do client gửi đến TLS endpoint để chọn cấu hình.
- **SAN** là danh tính được chứng chỉ khai báo.
- **Hostname verification** là thao tác của client so khớp reference hostname với chứng chỉ được trình ra.

Server có thể chọn chứng chỉ dựa trên SNI, nhưng client vẫn phải từ chối chứng chỉ nếu không phù hợp với tên trong URL.

### 7.2. Client không gửi SNI

Một số client hoặc thư viện cũ có thể không gửi SNI. TLS endpoint khi ấy thường dùng **default certificate/default SSL host configuration**.

Nếu default certificate không có SAN cho hostname mà client thực sự dùng, kết nối sẽ thất bại khi xác minh hostname.

Trong sản xuất:

- Có default certificate phù hợp với chính sách triển khai.
- Không phụ thuộc vào client cũ không hỗ trợ SNI nếu hạ tầng nhiều tên miền bắt buộc SNI.
- Kiểm tra tình huống có và không có SNI khi điều tra lỗi.
- Không xem việc server vẫn hoàn tất TLS handshake là bằng chứng certificate validation đã pass.

## 8. Host của HTTP và SSLHostConfig của Tomcat khác nhau

Tomcat có hai khái niệm dễ nhầm:

1. **SSLHostConfig** liên quan cấu hình TLS và việc chọn chứng chỉ theo SNI tại Connector.
2. **Host** trong Engine/VirtualHost liên quan việc định tuyến request HTTP theo hostname.

Ví dụ khái niệm:

~~~text
TLS ClientHello SNI
       |
       v
Connector / SSLHostConfig -> chọn certificate
       |
       v
Client xác minh certificate SAN
       |
       v
HTTP request Host hoặc HTTP/2 :authority
       |
       v
Tomcat Engine / Host -> chọn web application Context
~~~

Không nên đặt tên host ở HTTP Host rồi kỳ vọng Tomcat tự tạo chứng chỉ với SAN tương ứng. Cũng không nên cho rằng cấu hình SSLHostConfig sẽ tự động khai báo web application hay Context path.

### 8.1. Ví dụ Connector có nhiều chứng chỉ

Ví dụ minh họa cấu trúc trong **server.xml** cho Tomcat sử dụng JSSE/NIO:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    defaultSSLHostConfigName="_default_">

    <SSLHostConfig hostName="_default_">
        <Certificate
            certificateKeystoreFile="conf/default.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            type="RSA" />
    </SSLHostConfig>

    <SSLHostConfig hostName="api.example.com">
        <Certificate
            certificateKeystoreFile="conf/api.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            type="RSA" />
    </SSLHostConfig>

    <SSLHostConfig hostName="admin.example.net">
        <Certificate
            certificateKeystoreFile="conf/admin.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Đây là **ví dụ cấu trúc**, không phải cấu hình production để copy nguyên văn. Phải thay các file keystore, alias/password nếu cần, TLS protocols/ciphers và chính sách secrets theo phiên bản Tomcat; tuyệt đối không để mật khẩu thực trong artifact công khai hoặc source control.

Ba chứng chỉ tương ứng phải chứa SAN hợp lệ cho những hostname mà chúng phục vụ. Tên **hostName** của SSLHostConfig chỉ giúp Tomcat chọn cấu hình; nó **không thêm SAN vào chứng chỉ**.

### 8.2. Kiểm tra cấu hình mặc định

Nếu client gửi SNI không phù hợp bất kỳ SSLHostConfig nào, Tomcat có thể sử dụng cấu hình mặc định theo quy tắc của Connector. Cần đảm bảo **defaultSSLHostConfigName** trỏ đúng cấu hình hiện có.

Việc sai default config thường chỉ lộ ra với client cũ, host chưa khai báo, một đường truy cập qua IP hoặc một tên alias mới.

### 8.3. Không bỏ qua quyền truy cập keystore

Keystore và private key cần:

- Có thể đọc được bởi user chạy Tomcat.
- Không được ghi/sửa tùy ý bởi tài khoản ứng dụng không liên quan.
- Có backup/rotation an toàn.
- Không lưu trong thư mục web có thể tải trực tiếp qua HTTP.
- Được kiểm tra đúng alias, entry type và certificate chain.

Nếu muốn thay đổi chứng chỉ đang dùng, cần xác định cơ chế reload/restart hoặc API quản trị chứng chỉ phù hợp với phiên bản Tomcat; không giả định sửa file p12 trên đĩa sẽ khiến kết nối mới lập tức sử dụng chứng chỉ mới.

## 9. Chuỗi chứng chỉ (certificate chain) và CA trust

**Hostname matching chỉ là một phần của server certificate validation.**

Thông thường client cần xác minh:

1. Chứng chỉ leaf có danh tính SAN phù hợp hostname.
2. Chứng chỉ còn hiệu lực theo Not Before/Not After.
3. Chuỗi chữ ký kết nối tới một trust anchor được client tin cậy.
4. Các ràng buộc CA/basic constraints và key usage phù hợp.
5. Mục đích sử dụng chứng chỉ phù hợp với TLS server authentication.
6. Các chính sách thuật toán, revocation, Certificate Transparency hoặc điều kiện khác tùy client/môi trường.

Một mô hình chain:

~~~mermaid
flowchart TD
    Root["Root CA<br/>Trust anchor trong trust store"]
    Intermediate["Intermediate CA"]
    Leaf["Leaf server certificate<br/>SAN: api.example.com"]
    Server["TLS endpoint Tomcat hoặc proxy"]

    Root -->|"Ký và cấp quyền cấp tiếp"| Intermediate
    Intermediate -->|"Ký"| Leaf
    Leaf -->|"Được server trình trong TLS"| Server
~~~

Trong nhiều trường hợp server trình leaf và intermediate cần thiết; root CA có thể đã nằm sẵn trong trust store của client. Root thường không cần được gửi kèm từ server.

### 9.1. SAN đúng nhưng vẫn lỗi PKIX

Ví dụ chứng chỉ có SAN đúng nhưng CA gốc không có trong trust store của JVM, client Java có thể báo:

~~~text
javax.net.ssl.SSLHandshakeException:
    PKIX path building failed
~~~

Đây là **lỗi trust path**, không phải lỗi so khớp hostname. Cần kiểm tra chain, CA tin cậy và truststore thực tế của client.

### 9.2. CA trust khác DNS ownership

CA cấp chứng chỉ sau quá trình xác minh quyền kiểm soát tên miền hoặc theo chính sách phát hành tương ứng. Client kiểm tra chứng chỉ và chuỗi tin cậy; bản ghi DNS hiện tại chỉ giúp tìm endpoint.

Việc một người thay đổi được DNS hoặc chỉ kiểm soát một IP không tự làm chứng chỉ đang trình ra hợp lệ cho một hostname khác.

### 9.3. Certificate Transparency và revocation

Các trình duyệt và hệ thống PKI có thể áp dụng những cơ chế bổ sung như Certificate Transparency, OCSP hoặc CRL theo chính sách riêng.

Khi chẩn đoán, cần phân biệt lỗi danh tính SAN, lỗi chain, lỗi thời hạn, lỗi chứng chỉ bị thu hồi và lỗi chính sách của client. Không thể kết luận tất cả lỗi chứng chỉ đều do SAN.

## 10. Tạo CSR có yêu cầu SAN

Trong quy trình chứng chỉ công cộng, một hướng phổ biến là tạo private key, tạo **CSR** chứa SAN dự định và gửi CA phát hành.

Ví dụ file **san.cnf**:

~~~ini
[ req ]
prompt = no
distinguished_name = subject
req_extensions = req_ext

[ subject ]
CN = api.example.com

[ req_ext ]
subjectAltName = @san_list

[ san_list ]
DNS.1 = api.example.com
DNS.2 = orders.example.com
DNS.3 = www.example.com
~~~

Giả sử đã có private key được tạo và bảo vệ phù hợp:

~~~bash
openssl req -new \
  -key api.example.com.key \
  -out api.example.com.csr \
  -config san.cnf
~~~

Kiểm tra CSR:

~~~bash
openssl req -in api.example.com.csr -noout -text
~~~

Xem phần **Requested Extensions / Subject Alternative Name**.

**Lưu ý quan trọng:** CSR chỉ là yêu cầu. CA có thể yêu cầu xác minh DNS/HTTP, thay đổi hoặc từ chối tên theo chính sách phát hành. Phải kiểm tra file chứng chỉ CA phát hành:

~~~bash
openssl x509 -in api.example.com.crt \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

Không bao giờ gửi private key cho CA hoặc đưa vào ticket/email. Chỉ chia sẻ CSR và các tài liệu xác minh theo quy trình.

### 10.1. Chứng chỉ cho nhiều tên miền

Nếu dịch vụ có:

~~~text
api.example.com
orders.example.com
orders.example.net
~~~

có thể yêu cầu một SAN certificate bao gồm các tên này, nếu CA chấp nhận và nhóm vận hành thực sự quản lý các tên đó.

Các tên miền khác nhau có thể nằm trong một chứng chỉ; chúng không bắt buộc dùng chung hậu tố miền. Đổi lại, việc luân chuyển hoặc thu hồi chứng chỉ có thể ảnh hưởng toàn bộ dịch vụ dùng chung private key.

### 10.2. Wildcard và xác minh quyền kiểm soát DNS

Nhiều CA/ACME workflow sử dụng DNS-based validation cho wildcard. Cần xác định cách gia hạn tự động và quyền cập nhật DNS phù hợp.

Không mở quyền quản trị DNS toàn vùng cho mọi máy Tomcat chỉ để tiện gia hạn chứng chỉ. Ưu tiên quyền tối thiểu và cơ chế phát hành có kiểm soát.

## 11. Kiểm tra SAN trong keystore PKCS#12 hoặc JKS

Tomcat thường dùng keystore như **PKCS#12** chứa private key và certificate chain.

Ví dụ liệt kê:

~~~bash
keytool -list -v \
  -keystore conf/tomcat.p12 \
  -storetype PKCS12
~~~

Lệnh có thể yêu cầu mật khẩu keystore. Khi đọc output, tìm:

- Entry type có phải PrivateKeyEntry không.
- Alias mà cấu hình Connector thực sự tham chiếu.
- Owner/Subject và Issuer.
- Valid from/To.
- SubjectAlternativeName extension.
- Certificate chain length.
- ExtendedKeyUsage / KeyUsage khi cần.

Một alias chứa chứng chỉ hợp lệ chưa đủ nếu Connector đang trỏ sang alias khác hoặc keystore file khác.

### 11.1. Ví dụ self-signed certificate trong môi trường thử nghiệm

Có thể dùng keytool tạo một chứng chỉ tự ký tạm với SAN để hiểu luồng:

~~~bash
keytool -genkeypair \
  -alias tomcat-test \
  -keyalg RSA \
  -keysize 3072 \
  -validity 30 \
  -storetype PKCS12 \
  -keystore tomcat-test.p12 \
  -dname "CN=api.example.test" \
  -ext "SAN=dns:api.example.test,dns:orders.example.test"
~~~

Lệnh sẽ hỏi thông tin/mật khẩu theo môi trường. Đây là **chứng chỉ thử nghiệm**, không được CA công cộng tin cậy. Để client xác minh nó trong test, cần cấu hình trust anchor một cách có kiểm soát hoặc sử dụng CA thử nghiệm, chứ không tắt certificate verification.

Dùng chứng chỉ công cộng hợp lệ và quản lý private key đúng chính sách cho production.

## 12. Kiểm tra chứng chỉ thực sự được server trình ra

File chứng chỉ trên máy chủ không nhất thiết là chứng chỉ mà client nhìn thấy. Cần kiểm tra trực tiếp TLS endpoint đang phục vụ request.

### 12.1. OpenSSL s_client với SNI và hostname verification

Ví dụ:

~~~bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error \
  -showcerts
~~~

Ý nghĩa:

| Tham số | Mục đích |
|---|---|
| -connect | Địa chỉ IP hoặc tên và cổng cần mở kết nối |
| -servername | Gửi SNI để server chọn chứng chỉ đúng |
| -verify_hostname | Yêu cầu so khớp hostname |
| -verify_return_error | Dừng/ghi nhận khi certificate verification lỗi |
| -showcerts | Hiển thị các chứng chỉ server gửi |

Kết quả cần được đánh giá theo phiên bản OpenSSL và trust store được dùng. Một ví dụ output có thể có:

~~~text
Verification: OK
Verify return code: 0 (ok)
~~~

Đây là dấu hiệu kiểm tra qua OpenSSL đạt yêu cầu trong bối cảnh thử nghiệm đó. Vẫn cần xem chứng chỉ thực tế, hostname, chain, chính sách trust và cấu hình của client sẽ sử dụng dịch vụ.

**Không dùng chỉ mỗi lệnh s_client thiếu -verify_hostname để kết luận SAN phù hợp.** Một số cách gọi s_client tập trung kiểm tra handshake nhưng không thực hiện đầy đủ hostname verification nếu không yêu cầu.

### 12.2. Xem SAN của leaf certificate qua OpenSSL

Nếu đã có file leaf certificate:

~~~bash
openssl x509 -in leaf.pem \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

Cần đọc đúng mục **X509v3 Subject Alternative Name**, không chỉ nhìn Subject CN.

### 12.3. Kiểm tra không có SNI

Để xác minh default certificate:

~~~bash
openssl s_client \
  -connect 192.0.2.10:443 \
  -noservername \
  -showcerts
~~~

Tùy phiên bản OpenSSL, cách tắt SNI có thể khác; ví dụ sử dụng tùy chọn **-noservername** khi được hỗ trợ.

Không có SNI mà server trình chứng chỉ khác không nhất thiết là lỗi; đó có thể là default certificate được cấu hình. Vấn đề xuất hiện khi client cần một tên cụ thể nhưng lại nhận cert không hợp lệ cho tên đó.

### 12.4. Gọi curl để kiểm tra cả TLS và HTTP

~~~bash
curl --verbose https://api.example.com/health
~~~

curl có thể dùng CA bundle hoặc trust store khác trình duyệt/JVM. Hãy ghi lại curl version, TLS backend, chain và hostname khi so sánh kết quả giữa các môi trường.

Nếu cần test IP cụ thể mà vẫn kiểm tra tên miền:

~~~bash
curl --verbose \
  --resolve api.example.com:443:192.0.2.10 \
  https://api.example.com/health
~~~

Không dùng lựa chọn **--insecure/-k** làm tiêu chí thành công. Nó có thể che đúng lỗi mà bài kiểm tra cần phát hiện.

## 13. Cách Java client xác minh hostname

Java có các API HTTPS tiêu chuẩn như **HttpsURLConnection** hoặc **java.net.http.HttpClient**. Khi dùng mặc định đúng cách, chúng thực hiện TLS server authentication và kiểm tra hostname theo quy tắc HTTPS.

Ví dụ Java 11+:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CheckHttps {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/health"))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );

        System.out.println(response.statusCode());
    }
}
~~~

Nếu chứng chỉ không hợp lệ cho hostname, client nên thất bại thay vì chấp nhận response thông thường.

### 13.1. Java truststore khác browser

JVM có thể sử dụng truststore riêng, mặc định thường liên quan **cacerts** của Java runtime hoặc cấu hình trust store mà ứng dụng chỉ định.

Do đó có thể xảy ra:

- Trình duyệt tin CA nhưng Java báo PKIX path building failed.
- Java đã import CA nội bộ nhưng curl không tin.
- Một JVM dùng truststore cũ còn JVM khác đã cập nhật.
- Server thiếu intermediate certificate nhưng một client vẫn xây chain được nhờ cache hoặc cơ chế tải bổ sung.

**Đừng suy ra chứng chỉ sai SAN chỉ vì Java báo PKIX.** Phải đọc cause thực tế.

### 13.2. Tránh custom TrustManager hoặc HostnameVerifier chấp nhận tất cả

Một giải pháp tạm thường được đề xuất là:

- TrustManager luôn trả kết quả "tin cậy".
- HostnameVerifier luôn trả true.
- Tắt certificate checking bằng flag riêng của thư viện.

Đây là cách **bỏ kiểm tra danh tính và trust**, làm HTTPS dễ bị tấn công trung gian. Không dùng trong production hoặc biến thành tiêu chí smoke test.

Hướng sửa đúng là cấp SAN phù hợp, phục vụ đúng certificate chain và cấu hình truststore của client theo chính sách.

### 13.3. Thư viện raw TLS khác HTTPS API

Nếu ứng dụng dùng **SSLSocket** trực tiếp, cơ chế hostname verification có thể cần bật hoặc cấu hình theo API đang dùng, chẳng hạn endpoint identification algorithm kiểu **HTTPS**.

Không giả định chỉ vì TLS handshake thành công là đã kiểm tra hostname. Khi dùng thư viện HTTP chuẩn, ưu tiên để thư viện thực hiện validation thay vì tự viết so khớp tên bằng chuỗi.

## 14. Reverse proxy, CDN và load balancer

Nhiều hệ thống Tomcat production dùng Nginx, Apache httpd, HAProxy, CDN hoặc load balancer để kết thúc TLS.

Khi đó cần xác định **từng chặng**:

~~~text
Client
  HTTPS: api.example.com
     |
     v
TLS terminator / reverse proxy
  certificate SAN: api.example.com
     |
     | HTTP hoặc HTTPS
     v
Tomcat backend
  HTTP Host: api.example.com hoặc giá trị được proxy cấu hình
  Context: /orders
~~~

### 14.1. Chứng chỉ frontend và backend khác nhau

Ở chặng client → proxy, client kiểm tra chứng chỉ của proxy cho api.example.com.

Nếu proxy → Tomcat dùng HTTPS, proxy là TLS client mới. Nó có thể kết nối đến:

~~~text
https://tomcat-01.internal.example:8443
~~~

Khi ấy chứng chỉ backend cần hợp lệ cho tên backend theo chính sách xác minh proxy. Không nhất thiết phải cùng SAN api.example.com, **trừ khi proxy chủ ý sử dụng api.example.com làm reference hostname ở chặng backend**.

### 14.2. SNI backend có thể khác SNI frontend

Một proxy có thể dùng frontend SNI là api.example.com nhưng backend SNI là tomcat-01.internal.example. Điều này hợp lệ nếu cấu hình certificate, trust và hostname verification ở từng chặng nhất quán.

Sai sót thường gặp:

- Proxy kết nối theo IP và không gửi backend SNI.
- Tomcat chọn default certificate khác với tên backend mà proxy mong đợi.
- Proxy tắt backend certificate verification để kết nối cho được.
- Backend certificate chứa DNS SAN của public domain nhưng proxy xác minh theo internal DNS name.
- Certificate rotation chỉ cập nhật proxy, bỏ quên backend TLS.

Giải pháp là xác định rõ reference name và SNI cho **từng** TLS connection, không tắt xác minh.

### 14.3. HTTP Host và forwarded headers

HTTP Host hoặc HTTP/2 :authority phục vụ định tuyến và được sử dụng bởi một số framework để xây URL absolute, redirect hoặc cookie domain. Reverse proxy có thể truyền Host và các X-Forwarded-* headers đến Tomcat.

Không tin header forwarded tùy ý từ client Internet. Tomcat cần cấu hình trusted proxy, RemoteIpValve hoặc các thuộc tính Connector phù hợp để phản ánh đúng scheme/host mà không mở đường cho host-header injection.

### 14.4. CNAME không làm thay đổi tên cần kiểm tra

Nếu:

~~~text
api.example.com CNAME frontend.vendor.example
~~~

thì HTTPS client vẫn đang truy cập **api.example.com**. Thông thường nó kiểm tra certificate cho api.example.com, không thay reference hostname thành frontend.vendor.example chỉ vì kết quả DNS đi qua CNAME.

Đây là nguyên nhân phổ biến khi một tên alias mới trỏ đúng dịch vụ nhưng HTTPS vẫn báo hostname mismatch.

## 15. Các lỗi chứng chỉ thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xác minh |
|---|---|---|
| No subject alternative DNS name matching ... | Leaf SAN không có hostname đích | Xem SAN của certificate được server trình ra |
| Certificate is not valid for requested host | Sai SAN, sai cert theo SNI | So URL host, SNI và leaf SAN |
| PKIX path building failed | CA/trust chain không được chấp nhận | Kiểm tra server chain và client truststore |
| Certificate expired / not yet valid | Hết hạn hoặc đồng hồ lệch | Kiểm tra NotBefore/NotAfter và thời gian hệ thống |
| Wrong certificate only on one node | Node/LB target dùng keystore cũ | Test từng IP với --resolve |
| Wrong cert only without SNI | Default SSLHostConfig khác cert mong muốn | Test với và không có SNI |
| Works in browser, fails in Java | Truststore/chính sách CA khác nhau | Kiểm tra JVM version và truststore |
| Works on IPv4, fails on IPv6 | AAAA record trỏ node khác | Test từng endpoint IPv4/IPv6 |
| HTTPS redirect loop | Proxy/Tomcat không thống nhất scheme | Kiểm tra proxy forwarding và Connector config |
| Cert đúng nhưng HTTP 404 | HTTP virtual Host/Context mapping sai | Kiểm tra Host header, Engine/Host và Context |
| Handshake TLS thất bại trước certificate validation | Protocol/cipher/mTLS/ALPN không tương thích | Xem handshake trace và Connector settings |
| Gia hạn cert nhưng vẫn thấy cert cũ | Proxy hoặc Tomcat chưa reload hoặc trỏ sai keystore | Xác minh leaf serial/fingerprint từ endpoint |
| IP literal không được chấp nhận | Không có SAN loại iPAddress | Dùng DNS hostname hoặc cấp cert có IP SAN hợp lệ |
| Wildcard không khớp nhiều cấp | *.example.com không bao phủ a.b.example.com | Cấp SAN cụ thể hoặc điều chỉnh naming |

### 15.1. Phân biệt lỗi hostname với lỗi handshake

Hostname mismatch xảy ra khi client đã nhận được chứng chỉ để đánh giá nhưng danh tính không phù hợp. Handshake error có thể phát sinh sớm hơn do không có phiên bản TLS/cipher chung, cấu hình client certificate hoặc lỗi khác.

Không giải quyết một lỗi TLS protocol bằng cách thêm DNS SAN; tương tự, tăng ciphers không sửa certificate SAN sai.

### 15.2. Kiểm tra certificate đang phục vụ ở từng node

Khi load balancer có nhiều node, một số client có thể thất bại ngẫu nhiên nếu chỉ một node chưa được cập nhật.

Quy trình:

1. Liệt kê các node/TLS endpoint dự kiến.
2. Gọi từng IP bằng curl --resolve với hostname cần xác minh.
3. Đọc leaf certificate subject, SAN, validity và serial/fingerprint.
4. So với certificate release dự kiến.
5. Kiểm tra cả IPv4 và IPv6 nếu có.
6. Chỉ trả node vào load balancer khi cùng đáp ứng policy.

## 16. Quy trình chuẩn khi thêm một hostname mới

Giả sử hệ thống đang phục vụ **orders.example.com** và muốn thêm **api.example.com**.

Không chỉ tạo bản ghi DNS rồi kết luận đã hoàn tất. Các bước:

1. **Xác định TLS endpoint:** Tomcat trực tiếp hay reverse proxy/CDN?
2. **Xác định danh tính:** api.example.com là hostname thực trong URL của client.
3. **Kiểm tra chứng chỉ hiện có:** SAN đã chứa DNS:api.example.com chưa?
4. **Nếu thiếu, yêu cầu/cấp lại chứng chỉ:** kiểm tra SAN trong CSR và chứng chỉ mới.
5. **Cấu hình SNI/cert selection:** endpoint phải chọn chứng chỉ phù hợp cho api.example.com.
6. **Cấu hình HTTP Host/virtual host/route:** request phải đến đúng Context.
7. **Kiểm tra DNS:** A/AAAA/CNAME trỏ tới TLS endpoint dự định.
8. **Kiểm tra trên từng node trước public cutover:** dùng curl --resolve.
9. **Kiểm tra cả certificate chain và hostname:** curl/OpenSSL/Java client tương ứng.
10. **Triển khai thay đổi DNS với quy trình rollback:** xem TTL/caching và trạng thái client.
11. **Theo dõi sau deploy:** lỗi TLS, HTTP 404/502, redirect loop và certificate expiry.
12. **Cập nhật giám sát gia hạn:** hostname mới nằm trong danh sách certificate monitoring.

### 16.1. Vì sao cần test trước DNS cutover?

DNS TTL và caching khiến client có thể gặp cả node cũ lẫn node mới trong một khoảng thời gian. Một số client hoặc resolver còn có hành vi cache riêng.

Nếu chỉ cập nhật certificate trên node mới, client vẫn trỏ đến node cũ có thể gặp lỗi SAN. Nên để các endpoint liên quan chấp nhận tên mới trước khi chuyển traffic, trừ khi kiến trúc dùng cơ chế phát hành riêng có kiểm soát.

### 16.2. Các biến thể cần kiểm tra

Với cùng domain:

- api.example.com trên cổng public 443.
- api.example.com trên cổng staging nếu dùng certificate riêng.
- www.example.com nếu ứng dụng có redirect.
- IPv4 và IPv6.
- Browser, curl và Java client nếu hệ thống hỗ trợ cả ba.
- SNI đúng và default behavior khi không có SNI.
- Cert ở CDN, proxy và Tomcat backend nếu có TLS nhiều chặng.

## 17. Vận hành và gia hạn chứng chỉ production

Chứng chỉ có thời hạn. SAN đúng hôm nay không bảo đảm cấu hình vẫn đúng sau một lần gia hạn hoặc đổi hostname.

Các nguyên tắc:

- Có danh sách hostname và nơi kết thúc TLS cho từng dịch vụ.
- Giám sát thời hạn **chứng chỉ đang được endpoint phục vụ**, không chỉ file trên đĩa.
- Giám sát tính hợp lệ của chain và hostname, không chỉ ngày hết hạn.
- Tự động gia hạn khi có cơ chế ACME/PKI được tổ chức cho phép.
- Kiểm tra chứng chỉ mới trước khi thay đổi traffic.
- Có cơ chế deploy/reload keystore an toàn và kiểm thử sau reload.
- Giữ private key an toàn, giới hạn quyền đọc/ghi và có kế hoạch rotation.
- Khi thu hồi/rotate private key, xem xét toàn bộ các hostname chia sẻ cùng key.
- Ghi nhận những thay đổi certificate serial/fingerprint theo release.
- Không tắt validation để né lỗi trong thời gian chuyển đổi.

### 17.1. Kiểm tra sau gia hạn

~~~bash
openssl x509 -in renewed-leaf.pem \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

Sau khi triển khai:

~~~bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error
~~~

Kết quả cần được kiểm tra trên đúng endpoint public và các node liên quan. Một chứng chỉ mới trên file system không có giá trị nếu Connector hoặc proxy vẫn phục vụ phiên bản cũ.

## 18. Bài thực hành: phát hiện lỗi SAN và chọn sai SNI

Giả sử trong môi trường test có:

~~~text
api.example.test
admin.example.test
Cả hai trỏ tới cùng một IP / TLS endpoint
~~~

Endpoint có hai chứng chỉ:

~~~text
Certificate A SAN: DNS:api.example.test
Certificate B SAN: DNS:admin.example.test
~~~

### 18.1. Kiểm tra trường hợp đúng

1. Cấu hình SNI api.example.test chọn Certificate A.
2. Cấu hình SNI admin.example.test chọn Certificate B.
3. Thiết lập trust test CA phù hợp ở client.
4. Dùng OpenSSL hoặc curl kiểm tra cả hai hostname.
5. Xác nhận certificate SAN và hostname verification pass.

### 18.2. Cố tình tạo lỗi

Trong môi trường cô lập, cấu hình SNI của api.example.test trỏ nhầm Certificate B.

Điều dự kiến:

- TLS endpoint có thể vẫn bắt tay TLS và trình Certificate B.
- Client kiểm tra api.example.test so với DNS:admin.example.test.
- Hostname verification **thất bại**.
- Đổi lại cấu hình đúng, restart/reload phù hợp, kiểm tra lại và xác nhận pass.

**Không** sửa bằng cách tắt xác minh hostname trên client.

### 18.3. Test DNS và IP

Dùng curl --resolve để buộc client tới IP test trong khi vẫn giữ hostname api.example.test. Sau đó thử URL theo IP literal; nếu certificate chỉ có DNS SAN, xác minh theo IP sẽ thất bại theo dự kiến.

### 18.4. Câu hỏi sau thực hành

1. Vì sao hai domain chung IP vẫn dùng hai chứng chỉ?
2. SNI xuất hiện trước hay sau khi server gửi certificate?
3. DNS CNAME có thay thế reference hostname của URL không?
4. Vì sao CN đúng nhưng thiếu SAN vẫn có thể thất bại?
5. Wildcard *.example.com có bao phủ api.v1.example.com không?
6. Vì sao browser tin cert nhưng JVM báo PKIX?
7. Khi TLS kết thúc ở proxy, cert của Tomcat có được browser trực tiếp nhìn thấy không?
8. Khi đổi keystore trên đĩa, làm sao xác nhận endpoint thực sự phục vụ cert mới?

## 19. Checklist trước khi phát hành HTTPS

- [ ] Mọi hostname public có trong SAN của chứng chỉ sẽ được trình cho client.
- [ ] Wildcard được dùng đúng phạm vi và không bỏ quên apex domain.
- [ ] Truy cập theo IP literal có IP SAN hợp lệ, hoặc client dùng FQDN.
- [ ] DNS A/AAAA/CNAME dẫn đến đúng TLS endpoint.
- [ ] SNI lựa chọn đúng SSLHostConfig và certificate.
- [ ] Default certificate được thiết kế và kiểm tra cho client không có SNI.
- [ ] HTTP Host/:authority và Context mapping định tuyến đúng webapp.
- [ ] Certificate leaf còn hạn, có mục đích TLS server và thuật toán được phép.
- [ ] Chain/intermediate được cấu hình để client xây đường tin cậy.
- [ ] Private key/keystore được bảo vệ bằng quyền filesystem và secret management.
- [ ] Kiểm tra không chỉ file certificate mà cả certificate thực sự đang phục vụ.
- [ ] OpenSSL hostname verification hoặc HTTPS client chuẩn pass.
- [ ] Curl test theo từng node/IP vẫn giữ hostname và SNI.
- [ ] Java client sử dụng đúng truststore và không tắt HostnameVerifier.
- [ ] TLS frontend/backend được kiểm tra tách biệt khi có reverse proxy.
- [ ] Forwarded headers được kiểm soát và tránh redirect loop.
- [ ] IPv4 và IPv6 đều được kiểm tra nếu cùng phục vụ domain.
- [ ] Có kế hoạch gia hạn, giám sát expiry và rollback.
- [ ] Không dùng --insecure hoặc trust-all như bằng chứng kiểm thử thành công.

## 20. Tổng kết

**Tên miền, SAN và kiểm tra chứng chỉ máy chủ** là ba phần của một quá trình xác thực danh tính HTTPS. Tên miền trong URL quyết định client muốn gặp máy chủ nào; DNS tìm địa chỉ; SNI giúp endpoint chọn chứng chỉ; SAN cho biết danh tính được chứng chỉ bao phủ; và client thực hiện hostname verification cùng các kiểm tra về chuỗi tin cậy, thời hạn, chính sách TLS.

Bốn điều cần nhớ nhất:

1. **DNS đúng không đồng nghĩa certificate đúng.** CNAME hay IP không thay tên mà client cần xác thực.
2. **SAN mới là nơi khai báo hostname cần được client chấp nhận;** không dựa vào CN hoặc hy vọng wildcard bao phủ mọi cấp.
3. **SNI chọn certificate, không xác minh nó.** Nếu server trình nhầm cert, client vẫn phải từ chối.
4. **Kiểm tra chứng chỉ theo từng chặng TLS và từng client thực tế.** Trình duyệt, curl, JVM, proxy và Tomcat backend có thể dùng trust store và reference hostname khác nhau.

Với Tomcat production, cấu hình đúng SSLHostConfig/keystore, lựa chọn chứng chỉ theo SNI và kiểm thử từ bên ngoài bằng hostname verification là điều kiện cần để HTTPS **không chỉ mã hóa dữ liệu, mà còn kết nối tới đúng máy chủ được dự định**.

