# Giao thức TLS, cipher suite và chính sách tương thích

## 1. TLS bảo vệ điều gì trong ứng dụng Tomcat?

Trong một ứng dụng web Java chạy trên Apache Tomcat, HTTPS là **HTTP được truyền qua kết nối được bảo vệ bằng TLS**. TLS giúp client và server thương lượng tham số bảo mật, kiểm tra danh tính máy chủ qua chứng thư số, thiết lập khóa phiên và bảo vệ dữ liệu khi truyền.

Một cấu hình TLS tốt phải trả lời được bốn câu hỏi:

1. **Cho phép phiên bản giao thức nào?** Ví dụ TLS 1.2 và TLS 1.3.
2. **Cho phép bộ thuật toán nào?** Cipher suite phải đủ mạnh và được cả hai phía hỗ trợ.
3. **Tin cậy và danh tính được xác minh ra sao?** Chứng thư, khóa riêng, chuỗi CA, SNI và hostname verification.
4. **Ai thực sự kết thúc TLS?** Connector HTTPS trực tiếp của Tomcat hay reverse proxy/load balancer phía trước.

Đây là bài về các phiên bản TLS, cipher suite và **chính sách tương thích**: làm thế nào bảo vệ kết nối mà vẫn phục vụ được những client được tổ chức hỗ trợ. Nội dung gắn với Connector của Tomcat, JSSE/OpenSSL, cấu hình và xử lý sự cố production.

Không nên đánh giá bảo mật chỉ bằng việc URL có tiền tố `https://` hoặc trình duyệt hiện biểu tượng ổ khóa. Một kênh HTTPS có thể vẫn cấu hình thuật toán lỗi thời, chứng thư không đúng host, thiếu kiểm soát proxy hoặc chấp nhận phiên bản TLS không còn phù hợp.

## 2. Phân biệt HTTP, HTTPS, TLS và TCP

Các lớp có nhiệm vụ khác nhau:

~~~text
HTTP application data
        |
        v
TLS record + handshake layer  <-- chỉ có khi dùng HTTPS/TLS
        |
        v
TCP connection
        |
        v
IP / network
~~~

Với HTTPS thông thường trên TCP:

- **TCP** tạo luồng byte tin cậy giữa hai đầu kết nối.
- **TLS** thương lượng bảo mật, xác thực server và bảo vệ byte được truyền.
- **HTTP** biểu diễn request line/header/body và response.

Nếu Tomcat chạy HTTPS trực tiếp, Connector nhận TCP rồi thực hiện TLS handshake trước khi HTTP parser đọc request. Nếu TLS kết thúc ở reverse proxy, Tomcat có thể chỉ nhận HTTP backend, nên không thể dùng thông số Connector đó để mô tả giao thức TLS mà trình duyệt thực sự thương lượng với proxy.

**TLS không thay thế xác thực người dùng hoặc phân quyền.** Chứng thư máy chủ giúp client xác thực endpoint; người dùng vẫn cần đăng nhập và có quyền phù hợp. Mutual TLS (mTLS) có thể xác thực chứng thư client, nhưng đó là một phương án xác thực riêng.

## 3. Từ TCP connect đến HTTP request

Một kết nối HTTPS cơ bản:

~~~text
Browser / HTTP client                           Tomcat HTTPS Connector
        |                                                 |
        |----------------- TCP connect ------------------->|
        |                                                 |
        |-- ClientHello: versions, cipher suites, SNI --->|
        |                                                 |
        |<-- ServerHello: selected version & cipher ------|
        |<-- TLS handshake messages + certificate --------|
        |                                                 |
        |-- Key agreement / Finished --------------------->|
        |<----------------------- Finished ----------------|
        |                                                 |
        |==== Encrypted HTTP request =====================>|
        |<=== Encrypted HTTP response =====================|
        |                                                 |
~~~

Sơ đồ chỉ là mô hình; **TLS 1.2 và TLS 1.3 có thông điệp và thứ tự handshake khác nhau**. Không suy diễn rằng TLS 1.3 luôn gửi certificate dưới dạng plaintext: sau giai đoạn thiết lập handshake keys, nhiều thông điệp handshake của TLS 1.3 được mã hóa.

ClientHello thường mang danh sách phiên bản và cipher suite client hỗ trợ, cùng các extension như:

- **SNI**: tên máy chủ client dự định truy cập, để server lựa chọn certificate/config.
- **ALPN**: danh sách giao thức ứng dụng, ví dụ `h2` và `http/1.1`.
- **supported_groups/key_share**: thông tin trao đổi khóa tương ứng phiên bản TLS.
- **signature_algorithms**: các thuật toán chữ ký client có thể xác minh.

Server chọn cấu hình giao nhau giữa chính sách server, khả năng client, chứng thư và TLS implementation. Nếu không có bộ lựa chọn tương thích, handshake thất bại **trước khi Servlet nhận request**.

## 4. Các phiên bản TLS và chính sách khuyến nghị

| Phiên bản | Trạng thái kỹ thuật | Hướng xử lý production |
|---|---|---|
| SSL 2.0 / SSL 3.0 | Các thế hệ SSL cũ, không phù hợp bảo mật hiện đại | Không bật |
| TLS 1.0 | Đã lỗi thời, không đáp ứng mức bảo mật kỳ vọng cho web hiện đại | Không hỗ trợ trong cấu hình chuẩn |
| TLS 1.1 | Đã lỗi thời | Không hỗ trợ trong cấu hình chuẩn |
| TLS 1.2 | Vẫn có thể bảo mật khi dùng cipher suite mạnh và cấu hình phù hợp | Duy trì để hỗ trợ client cần thiết |
| TLS 1.3 | Được thiết kế đơn giản hóa lựa chọn thuật toán, giảm round-trip handshake và loại bỏ nhiều cơ chế cũ | Ưu tiên trên client/server được hỗ trợ |

TLS 1.0 và TLS 1.1 đã được loại bỏ khỏi khuyến nghị bảo mật cho phần lớn trường hợp triển khai. Việc bật lại để phục vụ một client quá cũ tạo thêm bề mặt tấn công cho server, không phải chỉ “bật tính năng tương thích”.

**Chính sách cơ sở thường là TLS 1.2 + TLS 1.3**, rồi kiểm tra support matrix thực tế của browser, SDK, Java client và đối tác tích hợp. Tổ chức có chính sách nghiêm ngặt hơn có thể đặt TLS 1.3-only cho một endpoint chuyên dụng, nhưng cần xác minh rằng tất cả client bắt buộc đều hỗ trợ.

Mức bảo mật không chỉ phụ thuộc vào phiên bản: TLS 1.2 với ECDHE và AEAD có thể phù hợp, trong khi việc để TLS 1.2 thương lượng RSA key exchange hoặc cipher CBC/3DES yếu có thể không đáp ứng chính sách. TLS 1.3 giúp loại bỏ một số tổ hợp cũ ngay từ thiết kế.

## 5. Cipher suite thực sự chứa những gì?

**Cipher suite** định nghĩa bộ thuật toán được dùng để bảo vệ phiên TLS, nhưng cách đặt tên khác giữa TLS 1.2 và TLS 1.3.

Ví dụ TLS 1.2:

~~~text
TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
|   |     |         |        |
|   |     |         |        +-- hash/PRF liên quan phiên
|   |     |         +----------- mã hóa AEAD AES-128-GCM
|   |     +--------------------- xác thực/chữ ký phía server dựa trên RSA
|   +--------------------------- trao đổi khóa ECDHE
+------------------------------- tiền tố TLS cipher suite
~~~

Điểm cần hiểu:

- **ECDHE**: trao đổi khóa Diffie–Hellman trên elliptic curve dạng ephemeral.
- **RSA** trong tên TLS 1.2 ở ví dụ: cơ chế xác thực server bằng chứng thư/khóa RSA, không đồng nghĩa khóa phiên được truyền trực tiếp bằng RSA.
- **AES-128-GCM**: thuật toán mã hóa có xác thực (AEAD), giúp bảo vệ bí mật và toàn vẹn.
- **SHA256**: thành phần hash/PRF trong tên suite; không nên hiểu đây là thuật toán mã hóa dữ liệu.

Một ví dụ khác:

~~~text
TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384
~~~

Suite này kết hợp ECDHE với xác thực ECDSA và AEAD AES-256-GCM. Để handshake thành công, chứng thư, thuật toán chữ ký và khả năng client/server cũng phải tương thích.

Đừng chọn cipher chỉ dựa vào từ “AES-256” mà bỏ qua key exchange, mode mã hóa và thuật toán xác thực. Một suite có AES-256 nhưng sử dụng cấu trúc lỗi thời không tự động an toàn hơn một suite hiện đại dùng AES-128-GCM.

## 6. Cipher suite của TLS 1.3 khác TLS 1.2

Trong TLS 1.3, tên cipher suite chỉ thể hiện các thuật toán mã hóa có xác thực và hash liên quan, **không gói sẵn key exchange hoặc certificate authentication** như kiểu tên TLS 1.2.

Những tên TLS 1.3 quen thuộc:

~~~text
TLS_AES_128_GCM_SHA256
TLS_AES_256_GCM_SHA384
TLS_CHACHA20_POLY1305_SHA256
~~~

Trao đổi khóa và chữ ký được thương lượng bằng các extension/nhóm tham số TLS riêng. Do đó, **không thể đọc tên `TLS_AES_128_GCM_SHA256` để suy ra server đang dùng chứng thư RSA hay ECDSA**.

Chính sách lựa chọn:

- Ưu tiên AEAD như AES-GCM hoặc ChaCha20-Poly1305 khi cả hai phía hỗ trợ.
- Không tự suy ra AES-256 luôn nhanh hơn hoặc cần thiết hơn AES-128; hiệu năng có thể phụ thuộc CPU, thiết bị client và provider.
- Nếu cần tương thích thiết bị không có tăng tốc phần cứng AES, ChaCha20-Poly1305 có thể là một lựa chọn tốt trong tập client được hỗ trợ.
- Các giới hạn FIPS, compliance, thư viện mật mã hoặc quy định tổ chức có thể ảnh hưởng tập suite được cho phép.

Một cấu hình có tên cipher TLS 1.2 trông rất hợp lý nhưng không cấu hình đúng TLS 1.3 cipher suites có thể dẫn tới kết quả khác mong đợi. Luôn kiểm tra khả năng thương lượng thực tế trên endpoint và provider đang chạy.

## 7. Forward secrecy và trao đổi khóa

**Forward secrecy** giúp bảo vệ các phiên đã ghi lại trước đó trước rủi ro khóa riêng lâu dài của server bị lộ về sau, khi thiết kế và triển khai giao thức đáp ứng các điều kiện thích hợp.

Trong TLS 1.2, các suite dùng **ECDHE** thường cung cấp forward secrecy. Những suite dùng cơ chế **static RSA key exchange** không đáp ứng cùng thuộc tính này và nên bị loại khỏi policy hiện đại.

TLS 1.3 sử dụng cơ chế trao đổi khóa hiện đại, giảm sự phụ thuộc vào các lựa chọn cũ. Tuy nhiên, không nên diễn giải điều đó thành “không thể giải mã dưới bất kỳ tình huống nào”: endpoint vẫn có thể bị xâm nhập trong khi chạy, khóa phiên có thể bị lộ, hoặc ứng dụng/logging có thể làm lộ plaintext.

Hãy phân biệt:

- **Khóa riêng chứng thư server**: chứng minh server sở hữu danh tính liên quan certificate.
- **Khóa phiên**: dùng để bảo vệ lưu lượng ứng dụng cụ thể.
- **Khóa tạm thời khi handshake**: tham gia thiết lập bí mật phiên theo key exchange.

Một bài đánh giá cipher suite chỉ nhìn tên mã hóa dữ liệu mà bỏ qua key exchange sẽ không mô tả đầy đủ rủi ro.

## 8. Cipher suite yếu và các lựa chọn cần tránh

Trong chính sách HTTPS hiện đại, thường cần loại bỏ:

| Nhóm | Vì sao không nên dùng |
|---|---|
| NULL encryption | Không bảo vệ bí mật payload |
| Anonymous cipher suites | Không xác thực server theo mô hình thông thường |
| Export-grade cipher suites | Bảo mật yếu theo thiết kế lịch sử |
| RC4 | Có các điểm yếu đã biết và không còn phù hợp |
| DES/3DES | Thuật toán/khối dữ liệu lỗi thời, có rủi ro và hiệu năng không phù hợp |
| Static RSA key exchange | Không có forward secrecy theo cơ chế nêu trên |
| CBC suite cũ | Bề mặt rủi ro và tương thích phức tạp hơn AEAD hiện đại |
| MD5/SHA-1 trong ngữ cảnh chữ ký/cấu hình lỗi thời | Không đáp ứng nhiều policy bảo mật hiện đại |

Không phải mọi tên chứa chữ `SHA` đều yếu: chẳng hạn `TLS_AES_128_GCM_SHA256` là tên suite TLS 1.3 hiện đại; `SHA256` ở đây không tương đương việc dùng SHA-1 hoặc MD5 trong chứng thư chữ ký.

Không dùng “ALL” trong cấu hình cipher với suy nghĩ rằng server sẽ tự chọn suite an toàn nhất. Danh sách được phép cần được kiểm soát, cùng với TLS version và chính sách Java/OpenSSL.

## 9. TLS trên Tomcat: JSSE và OpenSSL

Tomcat hỗ trợ triển khai TLS qua cơ chế kết nối và thư viện mật mã có sẵn tùy môi trường. Hai hướng thường gặp:

- **JSSE (Java Secure Socket Extension):** API TLS do Java runtime/provider cung cấp; giới hạn protocol, cipher, nhóm thuật toán và chính sách bảo mật chịu tác động từ JDK.
- **OpenSSL-backed implementation:** Tomcat có thể dùng thư viện native/OpenSSL theo khả năng và cấu hình của bản Tomcat, phụ thuộc version và cách cài đặt.

| Khía cạnh | JSSE / JDK | OpenSSL-backed |
|---|---|---|
| Nguồn TLS implementation | Java provider/JDK | Thư viện native và integration của Tomcat |
| Chính sách bổ sung | `java.security`, disabled algorithms, provider | OpenSSL version/config và chính sách hệ điều hành tương ứng |
| Tên cipher | Thường gặp tên theo chuẩn Java/IANA | Cũng có tên/cú pháp kiểu OpenSSL tùy cấu hình |
| TLS 1.3 | Phụ thuộc khả năng Java runtime/provider | Phụ thuộc OpenSSL native version |
| Vận hành | Cần kiểm soát JDK và JVM flags | Cần kiểm soát native library, OpenSSL và dependency |

Không giả định rằng mọi Tomcat có tên Connector `Http11NioProtocol` đều dùng chung TLS provider. NIO mô tả mô hình I/O của Connector, còn TLS implementation có thể được lựa chọn và kiểm soát riêng.

Khi chạy production, ghi lại ít nhất **Tomcat version, Java vendor/version, TLS implementation đang dùng và phiên bản OpenSSL (nếu có)**. Hai instance dùng server.xml giống nhau vẫn có thể thương lượng khác nhau do runtime/provider khác.

## 10. Java runtime có thể giới hạn giao thức và cipher

Trong môi trường JSSE, tập protocol và cipher có thể phụ thuộc:

- Phiên bản JDK và bản cập nhật bảo mật.
- Provider được cấu hình cho JSSE.
- Các thuộc tính trong `java.security`, ví dụ `jdk.tls.disabledAlgorithms`.
- Các quy tắc kiểm tra chứng thư, ví dụ `jdk.certpath.disabledAlgorithms`.
- Quy định FIPS hoặc các security provider đặc thù.
- Những giới hạn hoặc cấu hình trong Connector/SSLHostConfig.

Ví dụ: chỉ vì server.xml liệt kê TLS 1.3 không chứng minh runtime có thể sử dụng TLS 1.3; JDK/provider phải hỗ trợ và cho phép nó. Ngược lại, một phiên bản JDK mới có thể vô hiệu hóa suite yếu dù trong cấu hình Tomcat cũ vẫn ghi tên suite đó.

Không khắc phục lỗi handshake bằng cách xóa các mục trong `jdk.tls.disabledAlgorithms` hoặc hạ toàn bộ policy Java xuống mức yếu. Nếu một client bắt buộc không hỗ trợ thuật toán an toàn, nên đánh giá nâng cấp client hoặc cách cô lập endpoint tương thích có kiểm soát.

**TLS 1.3 khả dụng trong JDK hiện đại**, nhưng chi tiết hỗ trợ theo bản Java 8 update/vendor và OpenSSL native khác nhau. Cần xác minh đúng runtime thực tế, không suy ra chỉ từ major version.

## 11. Cấu hình HTTPS Connector với SSLHostConfig

Ví dụ minh họa dùng một keystore PKCS#12 do người vận hành quản lý. Trong `conf/server.xml`:

~~~xml
<Service name="Catalina">
    <Connector port="8443"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               SSLEnabled="true"
               scheme="https"
               secure="true">

        <SSLHostConfig hostName="_default_"
                       protocols="TLSv1.2,TLSv1.3"
                       honorCipherOrder="true">

            <Certificate
                certificateKeystoreFile="conf/tomcat.p12"
                certificateKeystoreType="PKCS12"
                certificateKeystorePassword="REPLACE_WITH_SECRET"
                type="RSA" />
        </SSLHostConfig>
    </Connector>

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
~~~

Đây chỉ là **fragment minh họa**, không phải file server.xml hoàn chỉnh. Tên Service/Engine và Host phải phù hợp với instance hiện có. Đừng sao chép thêm một Service hoặc Engine trùng tên vào cấu hình đang chạy mà không kiểm tra.

Giải thích:

- `SSLEnabled="true"`: bật TLS ở Connector.
- `scheme="https"` và `secure="true"`: mô tả request HTTPS cho các API Servlet khi Connector kết thúc TLS.
- `SSLHostConfig`: chứa chính sách cho một SSL virtual host.
- `protocols`: chọn các protocol TLS được phép theo syntax/khả năng của nhánh Tomcat.
- `honorCipherOrder`: kiểm soát việc ưu tiên thứ tự cipher phía server trong những tình huống và provider hỗ trợ.
- `Certificate`: trỏ đến keystore chứa khóa riêng và certificate chain phù hợp.

`REPLACE_WITH_SECRET` là placeholder, **không được dùng làm mật khẩu production**. Hãy dùng secret management hoặc property replacement an toàn theo cơ chế được tổ chức thiết lập, bảo vệ quyền file và tránh đẩy credential vào Git.

Trước khi áp dụng fragment, xác minh các tên thuộc tính được nhánh Tomcat và TLS implementation sử dụng hỗ trợ. Các release cũ có cấu hình SSL kiểu Connector attributes khác với `SSLHostConfig` hiện đại.

## 12. Tùy chỉnh TLS 1.2 ciphers và TLS 1.3 cipher suites

Nếu có yêu cầu policy tường minh, nên phân biệt phần dành cho TLS 1.2 và phần dành cho TLS 1.3. Một cấu trúc minh họa:

~~~xml
<SSLHostConfig hostName="_default_"
               protocols="TLSv1.2,TLSv1.3"
               ciphers="TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256,TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384"
               cipherSuites="TLS_AES_128_GCM_SHA256,TLS_AES_256_GCM_SHA384">

    <Certificate
        certificateKeystoreFile="conf/tomcat.p12"
        certificateKeystoreType="PKCS12"
        certificateKeystorePassword="REPLACE_WITH_SECRET"
        type="RSA" />
</SSLHostConfig>
~~~

**Cảnh báo về tính tương thích:** Đây là ví dụ **khái niệm về hai tập cipher**, không phải fragment được bảo đảm áp dụng giống nhau trên mọi nhánh Tomcat, JSSE provider và OpenSSL integration. Thuộc tính `cipherSuites`, cách áp dụng cho TLS 1.3 và cú pháp tên cipher có thể khác theo phiên bản/implementation. Hãy đối chiếu tài liệu của bản Tomcat đang chạy; nếu một thuộc tính không hỗ trợ, không giữ cấu hình chỉ vì Tomcat khởi động mà không kiểm tra kết quả thương lượng.

Trong ví dụ:

- Các suite `TLS_ECDHE_RSA...` có ý nghĩa trong TLS 1.2 với chứng thư RSA phù hợp.
- `TLS_AES_128_GCM_SHA256` và `TLS_AES_256_GCM_SHA384` là tên suite TLS 1.3; chúng không chứa phần ECDHE_RSA như tên TLS 1.2.
- Nếu thực tế sử dụng chứng thư ECDSA, tập TLS 1.2 phải gồm suite tương ứng và client phù hợp.
- Client, TLS version, chứng thư và runtime phải có tập lựa chọn giao nhau.

Đừng copy một whitelist TLS 1.2 quá hẹp rồi ngạc nhiên khi client ECDSA hoặc client hỗ trợ ChaCha20 không thể kết nối. Chính sách phải được kiểm thử với đúng nhóm client cần phục vụ.

## 13. RSA và ECDSA certificate ảnh hưởng cipher như thế nào?

Một server HTTPS cần chứng thư chứa public key và khóa riêng tương ứng. Những thuật toán khóa phổ biến là RSA và ECDSA.

Với TLS 1.2, tên cipher suite thường thể hiện cơ chế xác thực server như `ECDHE_RSA` hoặc `ECDHE_ECDSA`. Nếu chỉ có certificate RSA nhưng policy chỉ cho suite ECDSA, handshake có thể thất bại dù protocol TLS 1.2 vẫn được bật.

Với TLS 1.3, tên cipher suite không chỉ rõ kiểu chứng thư. Tuy nhiên, client và server vẫn cần tương thích ở **signature algorithms** và loại certificate/key được sử dụng.

Một số điểm thực tế:

- RSA 2048-bit hoặc cao hơn và ECDSA với đường cong chuẩn phù hợp là các lựa chọn thường gặp, tùy chính sách.
- ECDSA có thể giúp giảm kích thước một số dữ liệu handshake, nhưng client legacy có thể thiếu hỗ trợ.
- Việc có cả certificate RSA và ECDSA cho cùng hostname là chiến lược tương thích tùy TLS implementation hỗ trợ.
- Certificate phải còn hiệu lực, đúng hostname (SAN), có chuỗi tin cậy và đáp ứng mục đích server authentication.

**Chứng thư mạnh không bù cho cipher yếu.** Đồng thời, lựa chọn TLS 1.3 không làm chứng thư sai hostname trở thành hợp lệ.

## 14. SNI: nhiều tên miền trên cùng IP/cổng

Server Name Indication (**SNI**) là extension cho phép client thông báo hostname cần kết nối trong handshake. Tomcat có thể có nhiều `SSLHostConfig` cho các hostname khác nhau.

Ví dụ khái quát:

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <SSLHostConfig hostName="shop.example.com"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate certificateKeystoreFile="conf/shop.p12"
                     certificateKeystoreType="PKCS12"
                     certificateKeystorePassword="REPLACE_WITH_SECRET"
                     type="RSA" />
    </SSLHostConfig>

    <SSLHostConfig hostName="api.example.com"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate certificateKeystoreFile="conf/api.p12"
                     certificateKeystoreType="PKCS12"
                     certificateKeystorePassword="REPLACE_WITH_SECRET"
                     type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Tùy cấu hình, server cũng cần một `defaultSSLHostConfigName` phù hợp để xử lý client không gửi SNI hoặc hostname không khớp. Nếu chạy nhiều hostname, hãy kiểm tra **Host trong HTTP và SNI trong TLS riêng biệt**: đó là hai thông tin xuất hiện ở hai thời điểm khác nhau.

Chứng thư cho `shop.example.com` có thể được server chọn bằng SNI trước khi HTTP parser nhìn thấy `Host: shop.example.com`. Không dùng HTTP Host header để kỳ vọng nó sửa được lỗi certificate selection đã xảy ra trước đó.

Các client hoặc thư viện quá cũ có thể không hỗ trợ SNI. Nếu bắt buộc hỗ trợ, cần xây dựng chính sách fallback hoặc endpoint riêng; không giảm yêu cầu chứng thư/hostname verification để che lỗi.

## 15. ALPN, HTTP/2 và mối quan hệ với TLS

Application-Layer Protocol Negotiation (**ALPN**) là extension TLS để client và server thống nhất giao thức ứng dụng được chạy trên kết nối TLS, chẳng hạn `h2` (HTTP/2) hoặc `http/1.1`.

TLS protocol và HTTP version không phải một:

| Khả năng | Ví dụ |
|---|---|
| TLS 1.3 + HTTP/1.1 | Có thể hợp lệ |
| TLS 1.2 + HTTP/2 | Có thể hợp lệ nếu đáp ứng các điều kiện giao thức và cipher |
| TLS 1.3 + HTTP/2 | Có thể hợp lệ |
| TLS 1.2 + HTTP/1.1 | Rất phổ biến |
| HTTP/3 | Thường dùng QUIC với TLS 1.3, không phải HTTP/2 qua TCP Connector truyền thống |

Trên Tomcat, HTTP/2 thường cần cấu hình hỗ trợ protocol tương ứng cho Connector; chỉ bật TLS 1.3 không tự kích hoạt HTTP/2.

Ví dụ khái quát:

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate certificateKeystoreFile="conf/tomcat.p12"
                     certificateKeystoreType="PKCS12"
                     certificateKeystorePassword="REPLACE_WITH_SECRET"
                     type="RSA" />
    </SSLHostConfig>
    <UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
~~~

Cần kiểm tra yêu cầu ALPN/TLS implementation và policy cipher của HTTP/2 theo phiên bản Tomcat/Java. Các suite cũ hoặc không phù hợp HTTP/2 có thể bị từ chối dù TLS handshake thành công.

Nếu reverse proxy kết thúc TLS và nói HTTP/2 với browser rồi gửi HTTP/1.1 vào backend Tomcat, đó là một kiến trúc bình thường. Lúc này ALPN phía browser do proxy sở hữu, không phải Tomcat.

## 16. Reverse proxy kết thúc TLS: chính sách ở hai chặng

Kiến trúc production phổ biến:

~~~text
Browser
  |
  | HTTPS: client <-> reverse proxy
  | TLS versions/ciphers configured on proxy
  v
Nginx / HAProxy / Apache / load balancer
  |
  | HTTP hoặc HTTPS: proxy <-> Tomcat
  | Có thể là chính sách TLS thứ hai
  v
Tomcat Connector
  |
  v
Servlet
~~~

Nếu TLS kết thúc tại reverse proxy, chính sách TLS công khai phải được cấu hình và kiểm tra ở **proxy**, không chỉ ở Tomcat. Backend có thể:

- Dùng HTTP trên một mạng nội bộ đã được bảo vệ theo mô hình đe dọa của tổ chức.
- Dùng HTTPS/TLS riêng để bảo vệ chặng proxy–Tomcat, nếu yêu cầu bảo mật truyền tải hoặc môi trường không tin cậy.
- Dùng mTLS giữa proxy và backend nếu cần xác thực hai chiều theo chính sách hệ thống.

Không suy ra rằng `request.isSecure()` tự có giá trị đúng khi proxy kết thúc TLS. Tomcat cần được cấu hình nhất quán về scheme/secure/host bằng cơ chế phù hợp, ví dụ `RemoteIpValve` hoặc cấu hình proxy-aware Connector, chỉ tin forwarded headers từ proxy tin cậy.

Nếu client có thể kết nối trực tiếp vào backend mà bỏ qua proxy, các chính sách cipher và bảo vệ tại proxy có thể bị bypass. Giới hạn mạng backend, tường lửa và quyền truy cập Connector nội bộ.

## 17. Tương thích client: xác định người cần phục vụ

Mục tiêu không phải hỗ trợ mọi client tồn tại trên internet. Trước khi thay đổi policy, phải lập danh sách client thực sự được hỗ trợ:

- Trình duyệt hiện đại trên desktop và mobile.
- Java HTTP client từ các JDK/vendor khác nhau.
- SDK hoặc đối tác tích hợp B2B.
- Thiết bị IoT/embedded hoặc ứng dụng mobile cũ.
- Monitoring agent, health checker và webhook client.
- Reverse proxy/load balancer làm TLS client khi nối backend.

Bảng kiểm thử ví dụ:

| Nhóm client | TLS 1.2 | TLS 1.3 | SNI/ALPN | Hướng kiểm tra |
|---|---|---|---|---|
| Browser hiện đại | Thường có | Thường có | Thường có | Browser network/security info |
| Java client trên JDK hỗ trợ TLS 1.3 | Có theo provider | Có theo provider | Phụ thuộc client/API | Java TLS debug/handshake |
| Java client legacy | Có thể giới hạn | Có thể không | Không chắc | Test đúng JDK và truststore |
| SDK đối tác | Theo phiên bản thư viện | Theo phiên bản | Theo implementation | Contract test trước rollout |
| Thiết bị cũ | Có thể không | Thường thiếu | Có thể thiếu | Quyết định có tiếp tục hỗ trợ không |

Không lấy user agent string làm bằng chứng cryptographic về TLS support. Cần kiểm tra kết nối thực sự từ runtime của client hoặc qua môi trường tương đương.

Một client thất bại TLS handshake có thể do **không có cipher giao nhau, không hỗ trợ TLS version, chứng thư không tin cậy, hostname sai, SNI sai hoặc proxy TLS policy**, không phải chỉ thiếu TLS 1.3.

## 18. Chính sách baseline, compatibility và legacy exception

Một hệ thống có thể định nghĩa ba mức chính sách theo rủi ro:

| Cấp | Protocol | Cipher/key exchange | Cách sử dụng |
|---|---|---|---|
| Baseline | TLS 1.2 và TLS 1.3 | AEAD mạnh, ECDHE cho TLS 1.2 | Website/API production thông thường |
| Strict | TLS 1.3 hoặc tập rất hẹp theo yêu cầu | Chỉ suite được phê duyệt, provider phù hợp | API nội bộ/đối tác kiểm soát client hoàn toàn |
| Legacy exception | Ngoại lệ theo thời hạn nếu có yêu cầu đặc biệt | Giới hạn tối đa mức yếu được chấp thuận | Endpoint cô lập có monitoring và kế hoạch ngừng hỗ trợ |

Legacy exception phải được phê duyệt dựa trên nhu cầu cụ thể, không phải bật TLS 1.0 trên toàn bộ Host để “chữa lỗi” một thiết bị cũ. Nếu ngoại lệ không đáp ứng mức bảo mật tối thiểu của tổ chức hoặc quy định áp dụng, cần nâng cấp client hoặc bỏ tích hợp.

Các cách giảm rủi ro cho client legacy:

1. Nâng runtime/SDK lên phiên bản có TLS 1.2/1.3 và chứng thư tin cậy.
2. Nếu buộc có endpoint tương thích riêng, cô lập theo hostname/cổng/proxy và mạng truy cập.
3. Dùng allowlist, rate limiting, authentication bổ sung và logging có kiểm soát.
4. Đặt ngày hết hạn và kế hoạch loại bỏ ngoại lệ.
5. Kiểm tra hiệu quả policy bằng kết nối thực tế, không chỉ review cấu hình.

Đừng để một ngoại lệ “tạm thời” trở thành mặc định vĩnh viễn.

## 19. Kiểm thử với OpenSSL s_client

`openssl s_client` giúp kiểm tra TLS handshake ở mức tương đối thấp. Ví dụ một endpoint kiểm thử hợp lệ:

~~~bash
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -tls1_2 \
  -brief
~~~

Thử TLS 1.3:

~~~bash
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -tls1_3 \
  -brief
~~~

Kết quả cần quan sát:

- Protocol được thương lượng là TLS 1.2 hay TLS 1.3.
- Cipher được chọn là gì.
- Chứng thư có đúng hostname, còn hạn và được CA chain tin cậy không.
- Có lỗi verify hay handshake alert không.
- SNI đã đặt đúng hostname cần kiểm thử chưa.

Với ALPN:

~~~bash
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -alpn h2,http/1.1 \
  -brief
~~~

Lưu ý tùy phiên bản OpenSSL, tham số `-brief` và định dạng output có thể khác. `s_client` thành công khi bắt tay TLS **không luôn đồng nghĩa hostname đã được kiểm tra đầy đủ theo cách trình duyệt thực hiện**. Khi cần xác thực hostname tường minh, dùng tham số kiểm tra hostname được OpenSSL version hỗ trợ và quan sát kết quả verification.

Không coi danh sách từ `openssl ciphers` là danh sách đang bật trên server. Lệnh đó mô tả cipher hỗ trợ hoặc biểu thức lựa chọn của OpenSSL cục bộ; cấu hình phía server chỉ được xác nhận bằng kiểm thử handshake hoặc nguồn cấu hình/monitoring có thẩm quyền.

## 20. Kiểm tra bằng curl

Để xem TLS và HTTP response:

~~~bash
curl -vI https://shop.example.com/health
~~~

Để ép kiểm thử TLS 1.2:

~~~bash
curl -vI --tlsv1.2 --tls-max 1.2 \
  https://shop.example.com/health
~~~

Để ép kiểm thử TLS 1.3, với curl và TLS backend hỗ trợ:

~~~bash
curl -vI --tlsv1.3 --tls-max 1.3 \
  https://shop.example.com/health
~~~

`curl --tlsv1.2` trong một số phiên bản chỉ xác định mức TLS tối thiểu, nên kết hợp `--tls-max 1.2` khi mục tiêu là thử chính xác TLS 1.2. Mặc định curl có thể dùng TLS backend khác nhau tùy bản build; xem `curl -V` khi chẩn đoán.

Đừng dùng `-k`/`--insecure` trong checklist production để biến lỗi certificate thành kết quả xanh. Tùy chọn đó bỏ kiểm tra certificate và có thể che tình huống MITM hoặc cấu hình tên miền sai. Chỉ sử dụng trong lab có chủ đích để cô lập nguyên nhân, không đưa vào script giám sát chính thức.

Một HTTP response thành công chỉ cho biết tổ hợp protocol/cipher mà **client đang dùng** có thể kết nối. Nó không chứng minh server đã vô hiệu hóa tất cả suite yếu. Để kiểm tra policy, cần thử cả trường hợp được cho phép và trường hợp phải bị từ chối.

## 21. Negative tests: thử chính sách từ chối

Một chính sách không chỉ phải cho client hợp lệ kết nối, mà còn phải từ chối phiên bản/cipher không được phép.

Ví dụ kiểm tra TLS 1.1 **chỉ trên endpoint được phép kiểm thử**, nhằm xác nhận kết nối bị từ chối:

~~~bash
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -tls1_1
~~~

Lệnh có thể thất bại ngay ở **client OpenSSL** vì bản OpenSSL mới không cho phép TLS 1.1 theo policy local. Trong trường hợp đó, kết quả không chứng minh server từ chối TLS 1.1. Cần dùng công cụ kiểm thử được ủy quyền có thể tạo ClientHello phù hợp, hoặc xác minh cấu hình provider/server và dữ liệu scan đáng tin cậy.

Một bộ kiểm thử đầy đủ cần:

- Positive: TLS 1.2 với suite mạnh; TLS 1.3 với suite hỗ trợ.
- Negative: phiên bản bị cấm hoặc suite cũ bị loại.
- Certificate: hostname đúng/sai, chain thiếu, certificate hết hạn.
- SNI: hostname chính và hostname phụ.
- ALPN: `http/1.1` và `h2` nếu HTTP/2 được bật.
- Proxy: kiểm tra cả client–edge và edge–Tomcat nếu có TLS ở hai chặng.
- Regression: chạy lại sau cập nhật Tomcat, JDK, OpenSSL hoặc certificate.

Không quét cường độ cao hoặc gửi payload bất thường đến server không thuộc quyền quản trị. Trong production, ưu tiên công cụ có mức tải được kiểm soát và lịch kiểm tra đã được phê duyệt.

## 22. Lỗi handshake thường gặp

| Triệu chứng | Khả năng gây lỗi | Điều cần kiểm tra |
|---|---|---|
| `protocol_version` alert | Client/server không có TLS version tương thích | `protocols`, JDK/OpenSSL, proxy policy |
| `handshake_failure` | Không có cipher/signature/group giao nhau hoặc lỗi cấu hình | TLS version, cipher suite, certificate type |
| `no shared cipher` | Không có cipher được cả hai phía hỗ trợ | Whitelist, certificate RSA/ECDSA, provider |
| `unknown_ca` | Chain hoặc CA trust không hợp lệ | Keystore, truststore, intermediate CA |
| Hostname mismatch | Certificate SAN không có hostname yêu cầu | SNI, SAN, endpoint được gọi |
| Certificate expired | Certificate quá hạn hoặc đồng hồ sai | Validity, NTP, lịch gia hạn |
| Client không gửi SNI | Server chọn default certificate khác | Default SSL host và client support |
| HTTP/2 không được chọn | ALPN hoặc HTTP/2 UpgradeProtocol không phù hợp | TLS/provider, connector, ALPN, HTTP/2 policy |
| Tomcat chạy nhưng SSL không bắt tay | Keystore path/password/key type/permission sai | Catalina startup logs, Cert config |
| Proxy HTTPS hoạt động, backend HTTPS lỗi | TLS policy hoặc trust giữa proxy–Tomcat sai | Chứng thư backend, SNI phía proxy, cipher và trust |
| Sau nâng JDK chỉ một nhóm client lỗi | JDK vô hiệu hóa protocol/cipher/algorithm cũ | Java security policy và khả năng client |
| Redirect HTTPS lặp hoặc về HTTP | Proxy forwarded scheme/host chưa được xử lý đúng | Proxy trust, RemoteIpValve, `request.isSecure()` |

**Hãy xác định tầng xảy ra lỗi trước.** Nếu TLS handshake thất bại, Servlet chưa nhìn thấy HTTP request; sửa code Controller thường không giải quyết được. Nếu handshake thành công nhưng HTTP trả 404 hoặc 500, cần điều tra mapping, application và backend thay vì cipher.

## 23. Quan sát TLS trong production

Theo dõi các tín hiệu từ đúng thành phần kết thúc TLS:

- Số handshake thành công/thất bại và xu hướng theo thời gian.
- Phiên bản TLS và cipher được thương lượng, dưới dạng tổng hợp phù hợp.
- Tỷ lệ client thất bại theo SDK, nền tảng hoặc đối tác.
- Handshake latency p50/p95/p99 và CPU cryptography.
- Certificate expiry, chain verification và SNI hostname mismatch.
- Các sự kiện client certificate nếu dùng mTLS.
- Thay đổi phân phối HTTP/1.1 so với HTTP/2 qua ALPN.
- Lỗi TLS ở chặng proxy–backend nếu kiến trúc có hai TLS connections.

Tomcat/JSSE, OpenSSL và reverse proxy không cung cấp cùng một bộ metric theo mặc định. Có thể cần thêm telemetry tại gateway, log TLS từ Connector, JMX hoặc hệ thống giám sát khác. Không bật debug TLS cấp JVM toàn thời gian nếu tạo lượng log lớn hoặc có nguy cơ lộ dữ liệu nhạy cảm.

Với JSSE có thể bật log handshake có kiểm soát trong môi trường thử nghiệm:

~~~text
-Djavax.net.debug=ssl:handshake
~~~

Tùy JVM, cách đặt debug và nội dung log khác nhau. Không thu thập/đăng tải log đầy đủ từ môi trường có certificate private key, token hoặc dữ liệu người dùng nếu chưa rà soát thông tin nhạy cảm và yêu cầu quyền truy cập.

## 24. Rollout thay đổi TLS policy không gián đoạn

Một lần tắt TLS cũ hoặc đổi cipher suite cần được xem như thay đổi giao diện kết nối với client.

Quy trình đề xuất:

1. **Kiểm kê:** ghi nhận endpoint, owner, client bắt buộc, TLS termination point, Java/OpenSSL version.
2. **Baseline:** thu thập protocol/cipher thực tế, handshake errors, latency và danh sách ngoại lệ.
3. **Thiết kế policy:** quyết định TLS 1.2/1.3, AEAD, certificate type, SNI và HTTP/2.
4. **Staging:** triển khai cấu hình trên môi trường giống production về Tomcat/JDK/proxy.
5. **Client matrix:** thử browser, Java SDK, đối tác và health checker bằng đúng runtime.
6. **Negative tests:** xác minh protocol/cipher bị cấm thật sự bị từ chối.
7. **Canary hoặc rolling rollout:** áp dụng từng endpoint/node, theo dõi lỗi trước khi mở rộng.
8. **Quan sát:** xác nhận tỉ lệ handshake failure không tăng vượt ngưỡng cho phép.
9. **Rollback:** nếu cần, quay về cấu hình đã phê duyệt và phân tích nguyên nhân client không tương thích.
10. **Dọn ngoại lệ:** đặt thời hạn xóa cấu hình legacy và cập nhật tài liệu hỗ trợ client.

Đừng làm đồng thời ba thay đổi lớn (gia hạn certificate, bật TLS 1.3-only, chuyển proxy) nếu không có thử nghiệm đủ để phân biệt nguyên nhân khi lỗi. Tách thay đổi giúp rollback rõ ràng.

Với client đối tác ít kết nối, hãy chủ động gửi thông báo và có khoảng kiểm thử trước khi deprecate TLS version. Thống kê 7 ngày không nhất thiết phát hiện một hệ thống chạy batch mỗi tháng.

## 25. Giới hạn của chính sách cipher khi có mTLS

Mutual TLS yêu cầu client gửi chứng thư và server kiểm tra client certificate theo trust policy. Đây là **một lớp xác thực thêm**, không chỉ là một cipher suite.

Những điều cần xác định riêng:

- Server có yêu cầu client certificate bắt buộc hay tùy chọn.
- Truststore chứa CA được phép cấp chứng thư client.
- Mapping danh tính client certificate sang principal/role.
- Revocation, certificate expiry và quy trình rotation.
- Chứng thư client/algorithm và TLS version có tương thích không.

Một server hỗ trợ `TLS_AES_128_GCM_SHA256` không chứng minh rằng client certificate sẽ được chấp nhận. Nếu dùng mTLS ở reverse proxy, Tomcat có thể không thấy certificate thực tế trừ khi có cơ chế truyền danh tính được bảo vệ và tin cậy. Không tin một header `X-Client-Cert` do browser tự gửi.

Ngoài ra, việc bật `Secure` trên cookie hoặc HTTPS redirect không thay cho mTLS. Mỗi cơ chế giải quyết một nhiệm vụ riêng trong hệ thống.

## 26. HSTS và redirect HTTPS không phải TLS handshake

HTTP Strict Transport Security (**HSTS**) là response header giúp browser nhớ chính sách ưu tiên HTTPS cho hostname theo các quy tắc của trình duyệt:

~~~http
Strict-Transport-Security: max-age=31536000
~~~

HSTS không được dùng để thương lượng TLS version/cipher. Nó chỉ có hiệu lực khi browser đã nhận và chấp nhận policy trên kết nối HTTPS hợp lệ; không sửa được handshake TLS thất bại hoặc certificate không tin cậy.

Đừng bật `includeSubDomains` hoặc `preload` ngay trên domain lớn khi chưa xác minh mọi subdomain đều có HTTPS đúng và đáp ứng điều kiện. Các lựa chọn đó có thể gây gián đoạn lâu dài cho hệ thống cũ.

Redirect HTTP sang HTTPS cũng là HTTP response, không phải cơ chế mã hóa bản thân kết nối đầu tiên. Nếu TLS kết thúc ở proxy, đặt redirect/HSTS ở đúng tầng và kiểm tra `X-Forwarded-Proto`/`Forwarded` từ proxy tin cậy để tránh redirect loop.

## 27. Bài thực hành: xây dựng chính sách hỗ trợ TLS 1.2 và 1.3

Giả sử một ứng dụng `/shop` được triển khai trực tiếp trên Tomcat HTTPS port 8443.

### Chuẩn bị

1. Tạo hoặc cung cấp certificate hợp lệ cho hostname thử nghiệm.
2. Lưu private key/chain trong PKCS#12 keystore với quyền hạn chế.
3. Ghi nhận phiên bản Java và Tomcat, xác định TLS implementation.
4. Bật HTTPS Connector với SSLHostConfig chỉ cho TLS 1.2 và TLS 1.3 theo cấu hình được phiên bản hỗ trợ.
5. Không sử dụng password keystore literal của bài trong production.
6. Khởi động Tomcat, kiểm tra log Connector và endpoint được bảo vệ.

### Kiểm tra kết nối

~~~bash
openssl s_client -connect localhost:8443 \
  -servername shop.example.com -tls1_2 -brief

openssl s_client -connect localhost:8443 \
  -servername shop.example.com -tls1_3 -brief

curl -vI --tlsv1.2 --tls-max 1.2 \
  https://shop.example.com:8443/shop/health

curl -vI --tlsv1.3 --tls-max 1.3 \
  https://shop.example.com:8443/shop/health
~~~

Nếu hostname `shop.example.com` không trỏ tới localhost trong lab, cần cấu hình DNS hoặc cơ chế resolve có kiểm soát để kiểm tra đúng endpoint. Với certificate self-signed, hãy cấp trust anchor phù hợp cho công cụ thử nghiệm thay vì vô hiệu hóa certificate verification trong kiểm tra chính thức.

### Ghi nhận kết quả

| Test | Kỳ vọng |
|---|---|
| TLS 1.2 + cipher mạnh tương thích | Handshake thành công |
| TLS 1.3 + cipher hợp lệ | Handshake thành công nếu runtime hỗ trợ |
| TLS 1.0/1.1 | Bị từ chối bởi server theo policy, xác minh không chỉ client tự chặn |
| SNI đúng | Server chọn certificate tương ứng |
| SNI sai hoặc không có | Server dùng fallback theo cấu hình; hostname verification không tự thành công |
| HTTP/1.1 | Ứng dụng trả response đúng qua TLS |
| HTTP/2 nếu bật | ALPN thương lượng phù hợp |
| Chứng thư sai hostname | Client kiểm tra hostname từ chối |
| Backend có reverse proxy | Kiểm tra riêng từng TLS chặng và forwarded scheme/host |

### Thử rollback

Lưu cấu hình cũ và mới với version rõ ràng. Trong lab, giả lập một Java client legacy không hỗ trợ TLS 1.3; xác nhận policy TLS 1.2 vẫn cho phép nếu đó là nhóm client bắt buộc. Sau đó kiểm tra trường hợp client không có suite TLS 1.2 an toàn giao nhau: cần quyết định nâng cấp client hoặc xử lý ngoại lệ theo quy trình, **không tự bật cipher cũ cho toàn bộ dịch vụ**.

## 28. Checklist kiểm tra cấu hình TLS trên Tomcat

**Giao thức và mật mã**

- Xác nhận đúng TLS termination point: Tomcat hay proxy.
- Chỉ hỗ trợ TLS 1.2/1.3 cho endpoint chuẩn, trừ trường hợp ngoại lệ được phê duyệt.
- Dùng AEAD suites hiện đại; với TLS 1.2 ưu tiên ECDHE và forward secrecy.
- Loại các suite NULL, anonymous, export, RC4, DES/3DES, static RSA và cơ chế yếu.
- Kiểm tra riêng TLS 1.3 cipher suite behavior với provider đang chạy.
- Đối chiếu chính sách Tomcat SSLHostConfig với JDK/OpenSSL thực tế.

**Chứng thư và danh tính**

- Chứng thư còn hạn, SAN đúng hostname, chuỗi CA đầy đủ.
- Keystore và private key có quyền đọc tối thiểu; secret không nằm trong Git.
- SNI/default SSL host được cấu hình đúng với các hostname phục vụ.
- Nếu dùng mTLS, cấu hình trust client certificate và revocation rõ ràng.
- Theo dõi certificate expiry và thử quá trình rotation.

**Tương thích và vận hành**

- Kiểm thử browser, Java client, SDK đối tác và monitoring agent bắt buộc.
- Dùng `openssl s_client` và `curl` để xác minh protocol/cipher trên endpoint thật.
- Thử các kết nối phải bị từ chối, không chỉ kết nối thành công.
- Đảm bảo TLS proxy–Tomcat không bị bỏ qua trong mô hình đe dọa.
- Theo dõi handshake failure, cipher distribution, ALPN và latency.
- Canary/rolling rollout và lưu cấu hình rollback đã phê duyệt.
- Tránh hạ bảo mật Java/OpenSSL toàn cục để chữa lỗi một client.

## 29. Kết luận

TLS và cipher suite là chính sách có tính **hai chiều**: server chỉ có thể dùng các lựa chọn mà client, chứng thư và TLS implementation cùng hỗ trợ. TLS 1.2 với ECDHE và AEAD vẫn có vai trò tương thích quan trọng, còn TLS 1.3 đơn giản hóa lựa chọn mật mã và là mục tiêu ưu tiên cho client hiện đại.

Trên Apache Tomcat, quản trị viên cần biết Connector nào thực sự kết thúc TLS, `SSLHostConfig` đang áp dụng ra sao, provider JSSE/OpenSSL cho phép những protocol/cipher nào, và reverse proxy có chính sách riêng hay không. Một chính sách tốt không chỉ có danh sách thuật toán mạnh mà còn có kiểm thử client thực tế, xác minh certificate/SNI/ALPN, giám sát lỗi handshake và kế hoạch loại bỏ hỗ trợ cũ có kiểm soát.
