# Chọn HTTP Connector theo nhu cầu triển khai

HTTP Connector là điểm tiếp nhận kết nối HTTP/HTTPS của Apache Tomcat. Việc chọn Connector ảnh hưởng tới cách Tomcat nhận socket, xử lý request, sử dụng thread, kết thúc TLS và phối hợp với reverse proxy. Chọn đúng cấu hình giúp hệ thống đáp ứng tải dự kiến, giữ bề mặt tấn công nhỏ và dễ vận hành.

Khi lựa chọn, cần tách ba quyết định: **giao thức client sử dụng** (HTTP/1.1 hay HTTP/2), **cách triển khai I/O của Connector** (NIO hay NIO2), và **vị trí kết thúc TLS** (tại Tomcat hay reverse proxy). Đây là những khía cạnh liên quan nhưng không phải một khái niệm.

## 1. HTTP Connector nằm ở đâu?

Trong Tomcat, Connector nhận kết nối từ client hoặc reverse proxy, đọc dữ liệu giao thức, tạo request/response và chuyển request vào Catalina để định tuyến tới Engine, Host, Context và Servlet.

Một Service có thể có nhiều Connector cùng gắn với một Engine. Ví dụ, một Connector nhận HTTPS trực tiếp từ người dùng và một Connector khác nhận HTTP nội bộ từ reverse proxy. Cả hai vẫn có thể phục vụ các ứng dụng trong cùng Engine.

Luồng tổng quát:

```text
Browser / API client
        |
        | HTTP hoặc HTTPS
        v
   HTTP Connector
        |
        v
      Engine
        |
        v
       Host
        |
        v
      Context
        |
        v
      Servlet
        |
        v
   HTTP response
```

Connector không phải Servlet và cũng không phải thread pool của ứng dụng. Nó quản lý giao tiếp mạng, phân tích HTTP và phối hợp với cơ chế thực thi của container.

## 2. Phân biệt giao thức HTTP và implementation I/O

Có hai câu hỏi khác nhau khi chọn Connector:

- Client trao đổi bằng giao thức HTTP nào?
- Tomcat dùng implementation nào để tiếp nhận và xử lý kết nối?

| Lựa chọn | Thuộc lớp nào? | Ý nghĩa |
|---|---|---|
| HTTP/1.1 | Giao thức ứng dụng | Request/response theo mô hình HTTP/1.1 |
| HTTP/2 | Giao thức ứng dụng | Nhiều stream có thể cùng tồn tại trên một kết nối |
| NIO | Implementation Connector | Dùng Java NIO để xử lý socket |
| NIO2 | Implementation Connector | Dùng Java NIO2 (Asynchronous I/O API) |
| APR/native trên các bản cũ | Implementation Connector | Connector dựa trên native/APR; tính khả dụng phụ thuộc phiên bản Tomcat |

NIO không phải HTTP/2. Một HTTP Connector dùng NIO vẫn có thể phục vụ HTTP/1.1 và có thể được cấu hình hỗ trợ HTTP/2 nếu phiên bản Tomcat và cấu hình đáp ứng yêu cầu. Tương tự, chọn NIO2 không tự động bật HTTP/2.

Với các bản Tomcat hiện đại, Java NIO thường là lựa chọn mặc định phù hợp cho phần lớn triển khai. NIO2 là phương án có thể đánh giá khi có lý do kỹ thuật và kết quả benchmark chứng minh lợi ích. Không nên giả định NIO2 luôn nhanh hơn NIO trong mọi workload.

Tên class và implementation được hỗ trợ thay đổi theo nhánh Tomcat. Các bản cũ từng có APR/native Connector riêng; ở các bản mới, mô hình Connector và cách tích hợp Tomcat Native/OpenSSL đã thay đổi. Tomcat Native vẫn có thể cung cấp khả năng TLS dựa trên OpenSSL cho NIO/NIO2 mà không có nghĩa ứng dụng đang chạy APR Connector. Hãy kiểm tra tài liệu đúng phiên bản thay vì sao chép class protocol từ một máy chủ cũ.

## 3. Bảng lựa chọn nhanh

| Nhu cầu triển khai | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Ứng dụng Java web thông thường, tải vừa hoặc cao | HTTP/1.1 với NIO | Phổ biến, ổn định, cấu hình và vận hành đơn giản |
| Cần HTTP/2 cho browser hoặc API client | HTTP Connector NIO/NIO2 kèm cấu hình HTTP/2 | Tận dụng multiplexing trên một kết nối |
| Tomcat nằm sau Nginx, Apache HTTP Server hoặc load balancer | HTTP/1.1 nội bộ, giới hạn interface và firewall | Proxy đảm nhiệm TLS, routing và một số chính sách biên |
| Muốn đánh giá NIO2 | Chạy benchmark so sánh trên workload thật | Chỉ chọn nếu có cải thiện đo được và không làm tăng độ phức tạp quá mức |
| Hệ thống cũ đang dùng APR Connector | Kiểm tra lộ trình nâng cấp theo phiên bản Tomcat | Tránh phụ thuộc vào implementation không còn được hỗ trợ ở bản mới |
| Proxy cũ yêu cầu AJP | Chỉ dùng AJP khi có lý do tương thích rõ ràng | AJP là giao thức riêng, không phải HTTP Connector |

Bảng này là điểm xuất phát. Quyết định cuối cùng cần xét phiên bản Tomcat, JDK, TLS, mô hình mạng, tải thực tế và khả năng vận hành của đội ngũ.

## 4. HTTP/1.1 với NIO: lựa chọn cơ bản

Với ứng dụng không có yêu cầu đặc biệt, HTTP/1.1 dùng NIO là cấu hình dễ bắt đầu. Có thể khai báo rõ implementation để cấu hình nhất quán giữa các môi trường:

```xml
<Connector
    port="8080"
    address="127.0.0.1"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    maxConnections="8000"
    maxThreads="200"
    acceptCount="100" />
```

Các con số chỉ minh họa, không phải cấu hình tối ưu cho mọi hệ thống. Cần điều chỉnh theo CPU, bộ nhớ, thời gian xử lý request, database pool, số kết nối và giới hạn của hệ điều hành.

Nếu Tomcat nhận kết nối trực tiếp từ máy khác, không dùng `127.0.0.1`; hãy bind vào địa chỉ mạng cần thiết và giới hạn nguồn truy cập bằng firewall. Nếu reverse proxy chạy trên cùng máy, loopback có thể phù hợp. Nếu proxy ở máy riêng, dùng private interface và chỉ cho phép IP proxy kết nối.

Có thể dùng dạng rút gọn:

```xml
<Connector port="8080" protocol="HTTP/1.1" />
```

Dạng rút gọn để Tomcat chọn implementation mặc định theo bản phát hành và môi trường. Khai báo tên class đầy đủ hữu ích khi muốn chỉ định rõ implementation, nhưng phải bảo đảm class đó có trong phiên bản đang cài.

## 5. Khi nào cân nhắc NIO2?

NIO2 sử dụng API Asynchronous I/O của Java. Có thể thử NIO2 nếu hệ thống có nhiều kết nối đồng thời, workload chủ yếu chờ I/O hoặc có yêu cầu kiểm chứng một mô hình I/O khác.

Ví dụ khai báo:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11Nio2Protocol"
    connectionTimeout="20000"
    maxConnections="8000"
    maxThreads="200"
    acceptCount="100" />
```

NIO2 không tự biến servlet đồng bộ thành bất đồng bộ. Nếu servlet gọi JDBC blocking, chờ HTTP client blocking hoặc giữ khóa lâu, thread xử lý request vẫn có thể bị chiếm dụng. Hiệu quả của NIO2 phụ thuộc cách workload sử dụng I/O, JDK, hệ điều hành, phiên bản Tomcat và thư viện ứng dụng.

Trước khi chuyển từ NIO sang NIO2, hãy:

1. Giữ nguyên phiên bản ứng dụng, JDK, cấu hình tải và môi trường thử nghiệm.
2. Chạy cùng một kịch bản với NIO và NIO2.
3. Đo throughput, p50/p95/p99 latency, CPU, heap, số thread, lỗi và timeout.
4. Thử cả tải ổn định lẫn đột biến và thời gian soak đủ dài.
5. Kiểm tra TLS, keep-alive, upload lớn và các request có thời gian xử lý dài.
6. Chỉ chuyển khi có lợi ích rõ ràng và không xuất hiện lỗi vận hành mới.

Không chọn implementation chỉ vì tên gọi có chữ "asynchronous". Hãy chọn theo kết quả đo.

## 6. Bật HTTP/2 khi client cần multiplexing

HTTP/2 cho phép nhiều stream request/response cùng chia sẻ một kết nối TCP. Cơ chế này giảm nhu cầu mở nhiều kết nối song song và có thể cải thiện hiệu quả truyền tải với trang có nhiều tài nguyên hoặc API thực hiện nhiều request.

HTTP/2 là tính năng giao thức, không phải một loại Connector riêng. Trong Tomcat, có thể thêm `Http2Protocol` vào HTTP Connector:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">

    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />

    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="conf/server-keystore.p12"
            certificateKeystoreType="PKCS12"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Đây là cấu hình minh họa cho HTTPS. File keystore phải tồn tại trong đường dẫn được cấu hình và tài khoản Tomcat cần quyền đọc. Mật khẩu keystore phải được quản lý qua cơ chế secret phù hợp với môi trường; không ghi mật khẩu thật vào repository hoặc tài liệu chia sẻ.

Với trình duyệt hiện đại, HTTP/2 thường được thương lượng qua TLS ALPN. Cần kiểm tra JDK hoặc TLS provider đang dùng có hỗ trợ ALPN theo yêu cầu của phiên bản Tomcat. Nếu TLS kết thúc tại reverse proxy, client có thể dùng HTTP/2 tới proxy trong khi proxy dùng HTTP/1.1 tới Tomcat. Đây là mô hình phổ biến và không bắt buộc backend cũng phải dùng HTTP/2.

Để kiểm tra khả năng HTTP/2, dùng curl có hỗ trợ HTTP/2:

```bash
curl -V
curl --http2 -I https://app.example.com/
```

Dòng `Features` trong `curl -V` cần có HTTP2. Sau đó kiểm tra negotiated protocol bằng công cụ phù hợp hoặc quan sát handshake:

```bash
openssl s_client \
  -connect app.example.com:8443 \
  -servername app.example.com \
  -alpn h2,http/1.1
```

Kết quả ALPN `h2` cho biết hai đầu đã thương lượng HTTP/2. Nếu kết quả là `http/1.1`, kiểm tra TLS provider, ALPN, proxy và cấu hình UpgradeProtocol.

HTTP/2 không làm mọi ứng dụng nhanh hơn trong mọi tình huống. Với một API ít request, payload lớn hoặc backend đang nghẽn database, lợi ích có thể nhỏ. Cần đo ở phía client và server trước khi quyết định.

## 7. Kết thúc TLS tại Tomcat hay reverse proxy?

Đây là quyết định kiến trúc quan trọng hơn việc chọn NIO hay NIO2.

### TLS kết thúc tại Tomcat

Client kết nối HTTPS trực tiếp tới Connector. Tomcat quản lý chứng thư, private key, TLS protocol và cấu hình SNI. Mô hình này phù hợp khi Tomcat được phép tiếp nhận kết nối công khai hoặc hệ thống có ít lớp proxy.

Ưu điểm là đường đi đơn giản và Tomcat nhìn thấy kết nối TLS gốc. Đổi lại, cần quản lý chứng thư, xoay vòng khóa, cipher và cập nhật TLS trên từng instance.

### TLS kết thúc tại reverse proxy

Client kết nối HTTPS tới proxy. Proxy xác thực TLS và chuyển request tới HTTP Connector nội bộ của Tomcat.

Ví dụ:

```text
Browser -- HTTPS --> Reverse proxy -- HTTP nội bộ --> Tomcat
                         |
                         +-- TLS certificate
                         +-- Domain routing
                         +-- Rate limit / WAF
```

Connector backend có thể bind vào loopback nếu proxy cùng máy:

```xml
<Connector
    port="8080"
    address="127.0.0.1"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
```

Nếu proxy ở máy khác, bind vào private IP và dùng firewall chỉ cho phép proxy truy cập. Không để backend HTTP connector mở công khai khi kiến trúc yêu cầu chỉ nhận traffic từ proxy.

Khi TLS kết thúc ở proxy, Tomcat cần nhận thông tin scheme và client IP gốc theo cách đáng tin cậy nếu ứng dụng dùng redirect, cookie Secure, audit hoặc log IP. Có thể cấu hình `RemoteIpValve` và proxy header phù hợp. Chỉ tin các header do proxy đáng tin cậy đặt lại; không tin giá trị client tự gửi trực tiếp.

Không cấu hình `scheme="https"` hoặc `secure="true"` một cách máy móc nếu có nhiều đường truy cập khác nhau. Cần đồng bộ cấu hình Connector, RemoteIpValve, proxy và chính sách cookie của ứng dụng.

## 8. Các tham số quan trọng khi sizing Connector

Những thuộc tính thường gặp giải quyết các giới hạn khác nhau:

| Thuộc tính | Tác dụng | Khi điều chỉnh cần xem |
|---|---|---|
| `maxConnections` | Giới hạn số kết nối đồng thời mà endpoint quản lý | Số socket, file descriptor, bộ nhớ và giới hạn hệ điều hành |
| `maxThreads` | Giới hạn thread xử lý request khi Connector dùng pool nội bộ | Thời gian xử lý, blocking I/O, CPU và database pool |
| `acceptCount` | Hàng đợi kết nối đến khi endpoint không thể nhận thêm ngay | Burst traffic, timeout ở proxy/client và backlog hệ điều hành |
| `connectionTimeout` | Thời gian chờ dữ liệu request sau khi kết nối được chấp nhận | Client chậm, mạng và chiến lược timeout |
| `keepAliveTimeout` | Thời gian chờ request tiếp theo trên kết nối keep-alive | Tỷ lệ tái sử dụng kết nối và số socket nhàn rỗi |
| `maxKeepAliveRequests` | Số request tối đa trên một kết nối keep-alive | Hành vi client và cân bằng tải |
| `maxHttpHeaderSize` | Giới hạn kích thước dữ liệu header HTTP | Cookie, proxy headers và nguy cơ request bất thường |

Một số điểm cần nhớ:

- `maxConnections` không phải số request mỗi giây. Một kết nối keep-alive có thể mang nhiều request.
- `maxThreads` không phải số kết nối được phép mở. Với NIO, nhiều socket có thể chờ dữ liệu mà không cần mỗi socket chiếm một thread.
- Nếu Connector dùng Executor chung, cần sizing thread pool ở Executor đó; `maxThreads` của Connector có thể không quyết định giới hạn thread thực tế.
- `acceptCount` không làm tăng năng lực xử lý. Hàng đợi dài chỉ giúp hấp thụ burst ngắn; nếu tải đến liên tục vượt khả năng xử lý, latency và timeout sẽ tăng.
- Tăng `maxThreads` có thể làm database pool bị tranh chấp mạnh hơn. Giới hạn của downstream cần được tính cùng Connector.

Hãy sizing theo tổng số Tomcat instance. Nếu mỗi instance có pool database tối đa 40 kết nối và có 5 instance, mức trần lý thuyết có thể lên tới 200 kết nối từ ứng dụng này, chưa kể các client khác. Tương tự, tổng thread và socket của nhiều instance phải nằm trong giới hạn CPU, RAM và file descriptor của máy chủ.

## 9. Cân nhắc AJP và các giao thức proxy

AJP (*Apache JServ Protocol*) là giao thức nhị phân thường dùng giữa Apache HTTP Server và Tomcat. AJP không phải HTTP Connector và không nên được bật chỉ vì máy chủ đang dùng Apache HTTP Server.

Nếu reverse proxy hỗ trợ HTTP backend, HTTP Connector thường là lựa chọn đơn giản và dễ kiểm tra hơn. Chỉ cân nhắc AJP khi hệ thống có yêu cầu tương thích rõ ràng, ví dụ đang sử dụng module hoặc kiến trúc phụ thuộc AJP.

Nếu phải dùng AJP:

- Giới hạn địa chỉ bind ở loopback hoặc private interface.
- Dùng secret bắt buộc theo phiên bản Tomcat.
- Firewall chỉ cho phép proxy được phép kết nối.
- Không mở AJP trực tiếp ra Internet.
- Theo dõi log và nâng cấp Tomcat theo các khuyến cáo bảo mật.
- Kiểm tra cấu hình secret và thuộc tính được hỗ trợ trong phiên bản hiện tại.

Không nhầm lẫn `mod_proxy_http` với `mod_jk` hoặc `mod_proxy_ajp`; mỗi cách tích hợp có giao thức backend và cách truyền thông tin proxy riêng.

## 10. Bảo mật và giới hạn bề mặt truy cập

Trước khi đưa Connector vào production, rà soát:

- Chỉ bind vào interface cần thiết; không để cổng nội bộ lắng nghe trên mọi interface nếu không có yêu cầu.
- Dùng firewall hoặc security group để giới hạn nguồn truy cập.
- Bật TLS tại đúng lớp và xác minh chứng thư, SNI, trust chain.
- Tắt Connector không sử dụng, đặc biệt AJP.
- Không để lộ cổng quản trị, JMX hoặc shutdown port ra mạng không tin cậy.
- Giới hạn kích thước header, body và tham số theo nhu cầu ứng dụng để giảm nguy cơ tiêu thụ tài nguyên.
- Đồng bộ timeout giữa client, proxy, Connector và dịch vụ phụ thuộc.
- Không ghi thông tin bí mật trong access log hoặc header log.
- Đảm bảo proxy xóa hoặc ghi đè các header chuyển tiếp do client tự gửi.

Khi có reverse proxy, firewall ở lớp mạng và cấu hình bind vẫn cần thiết. Chỉ dựa vào việc "ứng dụng không công bố URL" không tạo ra ranh giới bảo mật.

## 11. Kiểm thử và chọn Connector bằng số liệu

Không có một giá trị `maxThreads` hoặc `maxConnections` tối ưu cho mọi ứng dụng. Trước khi thay đổi Connector, hãy xác định workload:

- Request ngắn hay dài?
- Tỷ lệ đọc/ghi database là bao nhiêu?
- Request có upload/download file lớn không?
- Có nhiều kết nối keep-alive nhàn rỗi không?
- TLS handshake chiếm tỷ lệ đáng kể không?
- Có reverse proxy và bao nhiêu hop mạng?
- Mức tải bình thường, peak và burst dự kiến là bao nhiêu?

Khi benchmark NIO và NIO2 hoặc so sánh HTTP/1.1 với HTTP/2, giữ nguyên các yếu tố khác và đo:

| Chỉ số | Điều cần quan sát |
|---|---|
| Throughput | Số request hoàn tất mỗi giây |
| Latency p50/p95/p99 | Độ trễ điển hình và phần đuôi |
| Error rate | HTTP 4xx/5xx, reset, timeout và lỗi TLS |
| Active threads | Thread đang xử lý request |
| Connection count | Kết nối đang mở và số kết nối mới |
| Queue | Độ dài hàng đợi và tác vụ bị từ chối |
| CPU/heap/GC | Mức sử dụng tài nguyên và pause |
| Database pool | Active/idle connection và thời gian chờ |
| Network | Băng thông, retransmission và lỗi socket |

Chạy thử tải ổn định, tăng tải theo bậc, burst và soak test. Chỉ so sánh khi request mix, dữ liệu, số client, TLS, cache và giới hạn downstream tương đương. Nếu database đã bão hòa, benchmark Connector có thể chỉ đo thời gian chờ database chứ không phản ánh hiệu năng I/O của Connector.

## 12. Kiểm tra nhanh sau khi cấu hình

Sau khi thay đổi Connector, kiểm tra cấu hình và trạng thái thực tế.

Xác nhận cổng lắng nghe:

Linux:

```bash
ss -ltnp
```

Windows PowerShell:

```powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

Kiểm tra HTTP/1.1:

```bash
curl --http1.1 -i http://127.0.0.1:8080/health
```

Kiểm tra HTTPS:

```bash
curl --fail --show-error https://app.example.com/health
```

Kiểm tra HTTP/2 nếu client hỗ trợ:

```bash
curl --http2 -I https://app.example.com/
```

Sau đó đối chiếu log Tomcat, access log, thread pool và số kết nối. Một lệnh curl trả status thành công chỉ xác nhận một request cơ bản; cần kiểm tra thêm request có xác thực, upload, redirect, cookie, session và dependency quan trọng của ứng dụng.

## 13. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Tomcat không khởi động Connector | Cổng đã được dùng, protocol class không tồn tại, XML sai | Startup log, port listener, phiên bản và class protocol |
| Client không kết nối được | Bind sai interface, firewall hoặc proxy trỏ sai port | `address`, `port`, route và firewall |
| HTTPS báo sai chứng thư | SNI/SSLHostConfig không khớp, keystore sai hoặc hết hạn | TLS config, SAN, chain và OpenSSL |
| HTTP/2 không được thương lượng | ALPN không sẵn sàng, proxy chỉ dùng HTTP/1.1 hoặc client không hỗ trợ | JDK/TLS provider, `UpgradeProtocol`, proxy và curl features |
| Nhiều request bị timeout | Thread pool bão hòa, downstream chậm hoặc queue quá dài | Active threads, queue, database pool và latency |
| Số kết nối cao nhưng CPU thấp | Nhiều keep-alive socket nhàn rỗi hoặc client giữ kết nối lâu | Connection count, keepAliveTimeout và proxy behavior |
| Tăng maxThreads nhưng latency xấu hơn | Database hoặc dịch vụ phụ thuộc bị quá tải | Pool database, wait time và số request đồng thời |
| Ứng dụng nhận sai scheme hoặc client IP | Proxy headers và RemoteIpValve cấu hình không đồng bộ | Proxy trusted list, forwarded headers và Connector |

Khi gặp lỗi, hãy xác định lỗi nằm ở kết nối mạng, TLS handshake, giao thức HTTP, hàng đợi thực thi hay xử lý ứng dụng. Không tăng thread hoặc connection limit trước khi biết giới hạn đang bị chạm ở đâu.

## 14. Quy trình ra quyết định

Có thể chọn HTTP Connector theo trình tự:

1. Xác định Tomcat nhận traffic trực tiếp hay qua reverse proxy.
2. Chọn nơi kết thúc TLS và xác định cách truyền scheme/client IP.
3. Xác định client cần HTTP/1.1 hay có lợi ích rõ ràng từ HTTP/2.
4. Bắt đầu với NIO cho phần lớn triển khai; chỉ thử NIO2 khi có giả thuyết kỹ thuật và benchmark.
5. Chọn port, bind address và firewall theo topology mạng.
6. Sizing `maxConnections`, thread pool, `acceptCount` và timeout theo tải cùng giới hạn downstream.
7. Tắt các connector/giao thức không sử dụng; chỉ dùng AJP khi có yêu cầu tương thích cụ thể.
8. Chạy configtest, staging, benchmark và smoke test.
9. Theo dõi latency, error rate, thread, connection, database pool sau khi triển khai.
10. Ghi lại cấu hình đã nghiệm thu và giữ phương án rollback.

Với hầu hết ứng dụng Java web, HTTP/1.1 trên NIO là điểm bắt đầu hợp lý. HTTP/2 nên được bật khi client và workload có thể hưởng lợi từ multiplexing; NIO2 nên được chọn dựa trên số liệu thực nghiệm. Connector tốt là Connector phù hợp với kiến trúc mạng, giới hạn tài nguyên và cách vận hành thực tế của hệ thống.

# Chọn HTTP Connector theo nhu cầu triển khai

HTTP Connector là điểm tiếp nhận kết nối HTTP/HTTPS của Apache Tomcat. Khi chọn Connector, cần xác định giao thức và protocol handler, vị trí kết thúc TLS, cách Tomcat nhận traffic từ reverse proxy, số lượng kết nối đồng thời và ngân sách thread xử lý request. Một cấu hình phù hợp phải đáp ứng yêu cầu mạng và tải thực tế của ứng dụng, đồng thời có thể quan sát và điều chỉnh khi vận hành production.

Một Tomcat `Service` có thể có nhiều Connector cùng đưa request vào một `Engine`. Ví dụ, một Connector HTTP nội bộ có thể phục vụ traffic từ reverse proxy trong khi Connector HTTPS khác phục vụ một endpoint trực tiếp. Connector không đại diện cho một ứng dụng riêng: các Host và Context được lựa chọn ở các tầng phía sau dựa trên hostname và URL.

## 1. HTTP Connector đứng ở đâu trong Tomcat?

Connector là thành phần thuộc `Service`, chịu trách nhiệm lắng nghe địa chỉ và cổng, xử lý giao thức truyền tải, tiếp nhận request rồi chuyển request vào Engine của Service. Trong `server.xml`, Connector thường nằm bên trong phần tử `<Service>` và ở cùng cấp với `<Engine>`.

```mermaid
flowchart LR
    CLIENT[Client / Reverse Proxy] --> CONNECTOR[HTTP Connector]
    CONNECTOR --> SERVICE[Service]
    SERVICE --> ENGINE[Engine]
    ENGINE --> HOST[Host]
    HOST --> CONTEXT[Context]
    CONTEXT --> SERVLET[Servlet]
```

Các quyết định cấu hình chính của Connector gồm:

- Protocol handler: cách xử lý I/O và HTTP, ví dụ Java NIO hoặc NIO2.
- `address` và `port`: địa chỉ mạng và cổng lắng nghe.
- TLS: Connector nhận HTTPS trực tiếp hay chỉ nhận HTTP từ proxy đáng tin cậy.
- Connection management: giới hạn kết nối, keep-alive và thời gian chờ.
- Request processing: thread pool hoặc Executor, hàng đợi accept và các giới hạn liên quan.

## 2. Chọn protocol handler: NIO, NIO2 và các lựa chọn theo phiên bản

Thuộc tính `protocol` xác định protocol handler mà Connector sử dụng. Có thể dùng bí danh `HTTP/1.1` hoặc chỉ định class cụ thể. Với các triển khai Java hiện đại, hai lựa chọn thường được cân nhắc là NIO và NIO2.

| Protocol handler | Cách hoạt động khái quát | Khi nào cân nhắc |
|---|---|---|
| `Http11NioProtocol` | Dùng Java NIO và cơ chế selector để quản lý nhiều kết nối | Lựa chọn tổng quát, phổ biến cho phần lớn triển khai Tomcat |
| `Http11Nio2Protocol` | Dùng Java NIO.2 với asynchronous channel API | Khi môi trường và workload phù hợp, có thể benchmark so sánh với NIO |
| `Http11AprProtocol` | Connector native dựa trên APR/Tomcat Native trong các phiên bản hỗ trợ | Chỉ cân nhắc khi phiên bản Tomcat cụ thể còn hỗ trợ, thư viện native tương thích và có kết quả đo chứng minh lợi ích |

Ví dụ khai báo NIO tường minh:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           connectionTimeout="20000" />
```

Ví dụ NIO2:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11Nio2Protocol"
           connectionTimeout="20000" />
```

Khi đặt `protocol="HTTP/1.1"`, Tomcat chọn implementation mặc định theo phiên bản, cấu hình và các thành phần native sẵn có. Nếu cần hành vi nhất quán giữa môi trường, có thể chỉ định class protocol handler rõ ràng sau khi kiểm tra tài liệu đúng phiên bản.

NIO2 không mặc nhiên nhanh hơn NIO. Hiệu năng còn phụ thuộc hệ điều hành, JDK, số kết nối, tỷ lệ keep-alive, TLS, kích thước payload, ứng dụng và dependency. Nên giữ NIO làm baseline, sau đó benchmark NIO2 trong môi trường giống production nếu có lý do tối ưu.

APR/native là chủ đề phụ thuộc phiên bản. Các phiên bản Tomcat cũ có thể hỗ trợ APR Connector; trạng thái hỗ trợ và lộ trình loại bỏ thay đổi theo major release. Không chọn APR chỉ vì một bài hướng dẫn cũ khuyến nghị nó. Hãy kiểm tra tài liệu Connector của phiên bản đang triển khai và đánh giá Tomcat Native/OpenSSL có thực sự cần thiết cho workload hay không.

## 3. HTTP/1.1, HTTPS và HTTP/2 là các quyết định khác nhau

Protocol handler NIO/NIO2 mô tả cách Connector xử lý I/O. HTTP/1.1 và HTTP/2 mô tả giao thức ứng dụng. TLS mô tả lớp bảo mật truyền tải. Ba khía cạnh này liên quan nhưng không đồng nhất.

- Một Connector `HTTP/1.1` có thể dùng NIO hoặc NIO2.
- HTTPS là HTTP chạy trên TLS; Connector phải được cấu hình SSL/TLS nếu Tomcat trực tiếp kết thúc TLS.
- HTTP/2 cần cấu hình hỗ trợ HTTP/2 tương ứng, thường thông qua `Http2Protocol` và ALPN khi chạy HTTP/2 qua TLS.

Không nên suy luận rằng chỉ cần đổi protocol handler sang NIO2 là bật HTTP/2. Cũng không nên coi `redirectPort` là một HTTPS Connector: `redirectPort` chỉ cung cấp cổng đích cho một số cơ chế chuyển hướng bảo mật; nó không mở cổng TLS.

## 4. Chọn nơi kết thúc TLS

Có hai mô hình triển khai phổ biến.

### 4.1. Tomcat trực tiếp nhận HTTPS

Client kết nối TLS trực tiếp tới Connector. Tomcat chịu trách nhiệm nạp certificate, thực hiện TLS handshake và chuyển request đã giải mã vào Engine.

Ví dụ cấu hình rút gọn:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <SSLHostConfig>
        <Certificate certificateKeystoreFile="/etc/tomcat/tls/server.p12"
                     certificateKeystoreType="PKCS12"
                     type="RSA" />
    </SSLHostConfig>
</Connector>
```

Đây là ví dụ cấu trúc. Cần cấp mật khẩu keystore bằng cơ chế secret phù hợp với phiên bản Tomcat, giới hạn quyền đọc private key, cấu hình certificate chain, protocol/cipher policy và kiểm tra gia hạn chứng thư. Không commit keystore hoặc mật khẩu thật vào source control.

Mô hình này phù hợp khi Tomcat được phép kết thúc TLS trực tiếp, ví dụ trong mạng nội bộ được kiểm soát hoặc hệ thống không có reverse proxy kết thúc TLS. Cần bảo đảm firewall, certificate lifecycle và chính sách TLS được quản lý nhất quán.

### 4.2. TLS kết thúc ở reverse proxy hoặc ingress

Client kết nối HTTPS đến proxy; proxy giải mã TLS rồi chuyển HTTP hoặc HTTPS tới Tomcat. Trong mô hình này, Connector phía sau proxy có thể chỉ lắng nghe trên địa chỉ nội bộ hoặc loopback.

```text
Browser --HTTPS--> Reverse Proxy / Ingress --HTTP nội bộ--> Tomcat Connector
```

Ví dụ Connector chỉ bind loopback:

```xml
<Connector address="127.0.0.1"
           port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           connectionTimeout="20000" />
```

Nếu proxy và Tomcat chạy ở hai container hoặc hai máy khác nhau, `127.0.0.1` có thể không phải địa chỉ phù hợp; hãy bind vào interface hoặc network address riêng có firewall giới hạn nguồn truy cập.

Tomcat cần biết request gốc sử dụng HTTPS và địa chỉ client thật khi ứng dụng tạo redirect, URL tuyệt đối hoặc ghi log. Có thể dùng `RemoteIpValve` để xử lý forwarded headers từ proxy đáng tin cậy, hoặc cấu hình `proxyName`, `proxyPort`, `scheme` và `secure` cho mô hình đơn giản có proxy cố định.

Ví dụ minh họa `RemoteIpValve`:

```xml
<Engine name="Catalina" defaultHost="localhost">
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           internalProxies="10\.20\.0\.10|10\.20\.0\.11"
           remoteIpHeader="X-Forwarded-For"
           protocolHeader="X-Forwarded-Proto" />

    <Host name="localhost" appBase="webapps" />
</Engine>
```

Địa chỉ trong `internalProxies` chỉ là ví dụ. Cần giới hạn đúng proxy được tin cậy; nếu Tomcat chấp nhận `X-Forwarded-For` hoặc `X-Forwarded-Proto` từ client bất kỳ, client có thể giả mạo IP hoặc giao thức gốc. Không để cổng Connector nội bộ có thể truy cập trực tiếp từ mạng không đáng tin cậy.

## 5. Cấu hình nền tảng cho HTTP Connector

Một Connector HTTP/1.1 NIO cơ bản có thể bắt đầu như sau:

```xml
<Connector address="0.0.0.0"
           port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           connectionTimeout="20000"
           keepAliveTimeout="15000"
           maxKeepAliveRequests="100"
           maxThreads="200"
           maxConnections="8192"
           acceptCount="100" />
```

Các con số trên chỉ là giá trị minh họa để giải thích tham số, không phải baseline production. Cần hiệu chỉnh theo phiên bản Tomcat, giới hạn hệ điều hành, CPU, RAM, số kết nối, thời gian xử lý và đặc điểm traffic.

### 5.1. `address` và `port`

`port` là cổng Connector lắng nghe. `address` giới hạn địa chỉ interface mà Connector bind. Nếu không khai báo, hành vi bind phụ thuộc mặc định của Connector và hệ điều hành; hãy xác minh thực tế bằng công cụ mạng.

Khi Tomcat đứng sau reverse proxy cùng máy, bind loopback có thể giảm bề mặt truy cập. Khi proxy ở máy khác hoặc trong network riêng, cần bind đúng interface và giới hạn truy cập bằng firewall/security group.

### 5.2. `connectionTimeout`

`connectionTimeout` quy định khoảng thời gian Connector chờ sau khi nhận kết nối để client gửi dữ liệu request theo cách Tomcat xử lý. Giá trị quá dài có thể giữ tài nguyên cho client gửi dữ liệu chậm; quá ngắn có thể gây lỗi cho client hoặc mạng có độ trễ cao.

Đây không phải timeout tổng cho toàn bộ xử lý nghiệp vụ. Thời gian truy vấn database, gọi HTTP client hoặc chạy servlet cần timeout riêng ở application/dependency layer.

### 5.3. `keepAliveTimeout` và `maxKeepAliveRequests`

HTTP keep-alive cho phép một kết nối TCP phục vụ nhiều request liên tiếp. `keepAliveTimeout` giới hạn thời gian Tomcat chờ request tiếp theo trên kết nối persistent; `maxKeepAliveRequests` giới hạn số request được phục vụ trên một kết nối trước khi đóng.

Giữ kết nối lâu có thể giảm chi phí TCP/TLS handshake, nhưng cũng chiếm socket và connection slot. Giảm timeout quá mức có thể làm tăng số lần kết nối mới. Hãy xem xét hành vi của browser, reverse proxy và client API trước khi điều chỉnh.

## 6. Phân biệt `maxThreads`, `maxConnections` và `acceptCount`

Ba tham số này điều khiển ba loại giới hạn khác nhau và không thể thay thế cho nhau.

| Tham số | Giới hạn điều gì? | Khi đạt giới hạn |
|---|---|---|
| `maxThreads` | Số thread xử lý request đồng thời khi Connector dùng executor nội bộ | Request mới có thể phải chờ thread rảnh; độ trễ tăng |
| `maxConnections` | Số kết nối đồng thời mà Connector có thể quản lý | Kết nối mới bị giới hạn; một số kết nối có thể chờ ở backlog hoặc bị từ chối tùy nền tảng |
| `acceptCount` | Độ dài hàng đợi kết nối chờ khi đạt giới hạn kết nối | Kết nối mới được xếp vào backlog của socket theo khả năng hệ điều hành; đầy backlog thì có thể bị từ chối |

`acceptCount` không phải hàng đợi request trong ứng dụng và cũng không phải số thread xử lý. Tăng `acceptCount` không làm ứng dụng xử lý nhanh hơn; nó có thể chỉ giữ thêm kết nối đang chờ và làm tăng latency.

`maxConnections` và `maxThreads` cũng không có quan hệ một-một. Một kết nối keep-alive có thể tồn tại khi không có request đang chạy. Với Servlet async, request có thể đang chờ kết quả nhưng thread xử lý ban đầu đã được trả lại pool; kết nối vẫn có thể được tính trong giới hạn connection.

Nếu cấu hình một Executor dùng chung, ví dụ:

```xml
<Executor name="tomcatThreadPool"
          namePrefix="catalina-exec-"
          maxThreads="200"
          minSpareThreads="25" />

<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           executor="tomcatThreadPool"
           maxConnections="8192"
           acceptCount="100" />
```

Connector sử dụng Executor đã khai báo; các thiết lập thread của Executor là nơi điều khiển pool. Không nên đồng thời chỉnh `maxThreads` trên Connector rồi cho rằng giá trị đó sẽ giới hạn một Executor dùng chung. Hãy kiểm tra tài liệu của phiên bản Tomcat để biết thuộc tính nào được áp dụng hoặc bị bỏ qua trong cấu hình cụ thể.

## 7. Chọn Connector cho các kiểu triển khai phổ biến

| Nhu cầu triển khai | Cấu hình thường phù hợp | Lý do và điểm cần kiểm tra |
|---|---|---|
| Ứng dụng Java web thông thường | HTTP/1.1 với NIO | Lựa chọn tổng quát, dễ vận hành và có nhiều công cụ quan sát |
| Nhiều kết nối keep-alive và tải I/O cao | NIO, sau đó benchmark NIO2 nếu cần | So sánh connection capacity, CPU, latency và memory trên workload thật |
| Tomcat chỉ nhận traffic từ reverse proxy nội bộ | HTTP Connector bind interface riêng, giới hạn firewall | Proxy xử lý TLS và policy biên; cấu hình forwarded headers đáng tin cậy |
| Tomcat trực tiếp cung cấp HTTPS | HTTPS Connector với SSLHostConfig | Tomcat quản lý certificate, TLS policy và renewal |
| Cần HTTP/2 | HTTP Connector có cấu hình HTTP/2/ALPN tương thích | Protocol handler NIO/NIO2 riêng lẻ không tự bật HTTP/2 |
| Hệ thống đang dùng APR connector cũ | Đánh giá nâng cấp và hỗ trợ theo đúng Tomcat release | Không giữ connector legacy nếu không có lý do tương thích rõ ràng |

Không nên chọn NIO2 chỉ vì tên gọi “asynchronous” hoặc APR chỉ vì một benchmark không cùng môi trường. Với workload bị giới hạn bởi database hoặc ứng dụng CPU-bound, thay protocol handler có thể không cải thiện throughput.

## 8. Một Connector hay nhiều Connector?

Một Service có thể có nhiều Connector để phục vụ nhiều endpoint. Ví dụ:

```xml
<Service name="Catalina">
    <Connector address="127.0.0.1"
               port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol" />

    <Connector port="8443"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               SSLEnabled="true">
        <SSLHostConfig>
            <Certificate certificateKeystoreFile="/etc/tomcat/tls/server.p12"
                         certificateKeystoreType="PKCS12" />
        </SSLHostConfig>
    </Connector>

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

Đoạn trên minh họa một HTTP endpoint nội bộ và một HTTPS endpoint; khi áp dụng cần xác định rõ có thực sự cần cả hai hay không, và cấu hình địa chỉ bind/firewall phù hợp. Hai Connector thuộc cùng Service nên dùng chung Engine và các Host/Context bên dưới.

Các trường hợp nên cân nhắc nhiều Connector:

- HTTP nội bộ và HTTPS trực tiếp cần policy mạng khác nhau.
- Hai endpoint cần bind vào interface hoặc cổng khác nhau.
- Cần tách connector phục vụ traffic đặc biệt, ví dụ một nhóm client hoặc một chính sách TLS riêng.

Không nên tạo một Connector cho từng ứng dụng chỉ để phân biệt URL. Host và Context đã đảm nhiệm định tuyến theo hostname và context path. Quá nhiều Connector làm tăng số endpoint, cấu hình và giới hạn tài nguyên cần quản lý.

## 9. Giới hạn tài nguyên và bảo vệ Connector

Connector là một điểm biên quan trọng. Cần cấu hình giới hạn hợp lý để tránh một client hoặc một đợt traffic bất thường chiếm hết tài nguyên.

Các khía cạnh nên xem xét:

- **Connection limit:** đặt `maxConnections` phù hợp với file descriptor, socket, heap và giới hạn của hệ điều hành.
- **Thread pool:** đặt `maxThreads` dựa trên CPU, thời gian chờ I/O và pool của các dependency; quá nhiều thread làm tăng context switching và stack memory.
- **Accept backlog:** đặt `acceptCount` theo khả năng chịu burst và latency mục tiêu; backlog lớn không giải quyết tình trạng quá tải kéo dài.
- **Request size:** kiểm tra giới hạn header, parameter, POST và multipart theo loại ứng dụng để tránh request bất thường tiêu thụ bộ nhớ hoặc CPU.
- **Timeout:** giới hạn thời gian đọc request, keep-alive và timeout ở dependency; tránh client slowloris giữ tài nguyên quá lâu.
- **Network exposure:** chỉ bind vào interface cần thiết và dùng firewall/security group để giới hạn nguồn truy cập.
- **TLS policy:** chỉ bật protocol/cipher phù hợp với chính sách bảo mật và client cần hỗ trợ.

Tên và giá trị mặc định của các thuộc tính có thể thay đổi theo phiên bản. Đặc biệt, một số thuộc tính giới hạn request hoặc header có tác động riêng tới quá trình parse HTTP và multipart; cần đọc tài liệu đúng release trước khi tăng giới hạn lớn.

## 10. Đo lường và tuning theo workload

Không có bộ thông số Connector tối ưu cho mọi hệ thống. Hãy bắt đầu từ baseline ổn định, đo và thay đổi từng nhóm tham số.

Các metric hữu ích:

| Metric | Câu hỏi cần trả lời |
|---|---|
| Current connections | Có bao nhiêu kết nối đang mở và xu hướng tăng/giảm ra sao? |
| Busy threads / current thread count | Thread pool có thường xuyên chạm giới hạn không? |
| Request count và processing time | Throughput và latency thay đổi thế nào theo tải? |
| Error count / 4xx / 5xx | Tăng giới hạn có làm tăng lỗi hoặc timeout không? |
| Keep-alive connections | Có nhiều socket idle giữ tài nguyên không? |
| CPU, heap, GC, native memory | Connector hay JVM đang chạm giới hạn nào? |
| Database/HTTP connection pool | Thread có đang chờ dependency thay vì xử lý request không? |

Tomcat có thể công bố thông tin Connector và ThreadPool qua JMX. Tên MBean phụ thuộc tên Connector, protocol handler và phiên bản; hãy kiểm tra MBean thực tế thay vì hard-code một tên chung. Có thể kết hợp JMX với metric của reverse proxy, JVM và ứng dụng.

Một quy trình tuning có kiểm soát:

1. Ghi nhận baseline: throughput, p50/p95/p99 latency, error rate, CPU, heap, thread và connection count.
2. Tạo tải đại diện: request ngắn, request chờ database, payload lớn, keep-alive và kết nối đồng thời.
3. Xác định bottleneck trước khi đổi tham số.
4. Thay một nhóm tham số, ví dụ thread pool hoặc connection limit.
5. Chạy lại cùng workload, so sánh latency và error rate, không chỉ throughput.
6. Giữ cấu hình chỉ khi kết quả ổn định dưới cả tải bình thường và burst.

Nếu tăng `maxThreads` nhưng database pool vẫn nhỏ, nhiều thread có thể chỉ chờ connection database và làm latency cao hơn. Nếu tăng `maxConnections` mà heap/native memory không đủ, số socket lớn có thể gây áp lực lên hệ thống. Tuning phải xét toàn bộ chuỗi request.

## 11. Những lỗi thường gặp khi chọn hoặc cấu hình Connector

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không bind được cổng | Port đã được tiến trình khác sử dụng hoặc bind sai address | Kiểm tra socket, PID, address và log Connector |
| HTTPS handshake thất bại | Keystore/certificate sai, TLS policy không tương thích hoặc cấu hình SSLHostConfig thiếu | Kiểm tra certificate chain, key, protocol, cipher và log TLS |
| Ứng dụng tạo redirect về HTTP dù client dùng HTTPS | Tomcat không nhận biết scheme gốc sau reverse proxy | Kiểm tra RemoteIpValve, forwarded headers và proxy trust |
| Request bị timeout khi tải tăng | Thread pool, dependency pool hoặc timeout không phù hợp | Đối chiếu busy threads, database pool, processing time và error log |
| Nhiều kết nối chờ nhưng throughput không tăng | `acceptCount` lớn che giấu quá tải; worker hoặc dependency đã bão hòa | Kiểm tra queue time, thread, CPU và pool phụ thuộc |
| NIO2 không cải thiện hiệu năng | Workload bị giới hạn ở ứng dụng/database hoặc chi phí khác | Benchmark cùng tải và đo bottleneck end-to-end |
| Request mới bị từ chối khi nhiều keep-alive idle | `maxConnections` bị chiếm bởi kết nối đang mở | Kiểm tra keepAliveTimeout, connection reuse và proxy pool |
| Một Connector nhận traffic trực tiếp ngoài ý muốn | Bind address hoặc firewall quá rộng | Giới hạn interface, security group và network policy |

Khi điều tra, đọc log startup để xác nhận protocol handler thực tế được tạo. Sau đó kiểm tra port đang listen, trạng thái TLS, metric Connector và log access. Đừng chỉ dựa vào cấu hình XML; giá trị runtime có thể bị ảnh hưởng bởi property substitution, Executor dùng chung hoặc cấu hình được sinh bởi automation.

## 12. Checklist chọn HTTP Connector cho production

- Xác định phiên bản Tomcat và Java, sau đó kiểm tra protocol handler được hỗ trợ.
- Chọn NIO làm baseline tổng quát; chỉ chuyển NIO2/native khi benchmark và tài liệu release hỗ trợ.
- Xác định TLS kết thúc ở Tomcat hay reverse proxy.
- Giới hạn `address` và network access đúng với kiến trúc.
- Chọn `maxConnections`, `maxThreads` và `acceptCount` dựa trên tải và ngân sách tài nguyên.
- Đặt `connectionTimeout`, `keepAliveTimeout` và các giới hạn request phù hợp với client/proxy.
- Nếu dùng Executor, cấu hình thread pool tại Executor và xác nhận Connector đang tham chiếu đúng tên.
- Nếu cần HTTP/2, cấu hình UpgradeProtocol/ALPN đúng phiên bản; không nhầm với lựa chọn NIO/NIO2.
- Bật JMX/metric an toàn để theo dõi connections, threads, request time và errors.
- Kiểm thử TLS, proxy headers, keep-alive, tải burst và request dài trước khi triển khai.
- Ghi lại baseline và thay đổi cấu hình để có thể rollback khi latency hoặc error rate xấu đi.

## 13. Tự kiểm tra kiến thức

1. Một Service có thể có bao nhiêu Connector và các Connector đó liên kết với Engine như thế nào?
2. Khác biệt cốt lõi giữa `Http11NioProtocol` và `Http11Nio2Protocol` là gì? Vì sao không thể kết luận NIO2 luôn nhanh hơn?
3. Vì sao `protocol="HTTP/1.1"` không đồng nghĩa Connector đã bật HTTP/2?
4. Khi TLS kết thúc ở reverse proxy, Tomcat cần thông tin gì để nhận biết scheme và IP client gốc?
5. Phân biệt `maxThreads`, `maxConnections` và `acceptCount` bằng một tình huống quá tải.
6. Khi Connector sử dụng một Executor dùng chung, cần cấu hình thread pool ở đâu?
7. Vì sao tăng `acceptCount` không giải quyết được bottleneck ở database?
8. Một request HTTPS trả redirect về HTTP. Hãy liệt kê các thành phần proxy/Connector cần kiểm tra.

## 14. Kết luận

Chọn HTTP Connector cần bắt đầu từ phiên bản Tomcat, protocol handler, vị trí kết thúc TLS và cách traffic đi vào instance. NIO là baseline tổng quát; NIO2 hoặc native chỉ nên chọn sau khi xác minh hỗ trợ và benchmark trên workload thật. Khi tuning, phải phân biệt giới hạn kết nối, thread xử lý và backlog, đồng thời xem xét reverse proxy, keep-alive, timeout, TLS và dependency pool. Một Connector tốt là Connector phù hợp với kiến trúc mạng, giới hạn tài nguyên và mục tiêu latency của ứng dụng, có metric để theo dõi và quy trình kiểm thử để điều chỉnh an toàn.
