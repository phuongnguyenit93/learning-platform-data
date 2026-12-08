# Phân tích UnknownHostException và bộ nhớ đệm phân giải tên của JVM

## Mục tiêu học tập

Trong chương **Ứng dụng Java** của mô-đun **NETWORK_TROUBLESHOOTING**, một sự cố thường được mô tả như sau: một dịch vụ Spring Boot báo `java.net.UnknownHostException: api.internal.example.test`, trong khi `dig` trên cùng máy trả địa chỉ IP hợp lệ; hoặc DNS record đã chuyển tới IP mới nhưng một vài JVM vẫn truy cập IP cũ. Nếu lập tức sửa CoreDNS, restart tất cả Pods, tăng TCP timeout hoặc mở firewall, người vận hành có thể làm mất bằng chứng mà không xử lý đúng nguyên nhân.

**UnknownHostException** là một dấu hiệu lỗi **xác định địa chỉ của tên máy** trong một luồng phân giải tên. Nó không đồng nghĩa với mọi lỗi kết nối mạng, và **không phải lúc nào cũng chứng minh authoritative DNS trả NXDOMAIN**. Trong Java, kết quả phân giải có thể được cache **trong JVM**, ngoài cache của hệ điều hành, recursive resolver, CoreDNS, client framework hoặc proxy. Các tầng này có thời gian sống, định dạng lỗi và điểm quan sát khác nhau.

Bài này hướng dẫn người học xác định **tên mà Java thực sự yêu cầu phân giải**, lớp nào trả kết quả, cách cache positive/negative/stale hoạt động, và phép thử nào có thể phân biệt lỗi DNS gốc với dữ liệu cũ trong tiến trình. Mục tiêu cuối là **thu bằng chứng có mốc thời gian để khoanh vùng**, thay vì thay cấu hình theo phỏng đoán.

Sau khi học, bạn có thể:

1. Đọc stack trace để xác định `UnknownHostException` phát sinh ở `InetAddress`, JVM resolver, thư viện DNS tùy biến hay chỉ là ngoại lệ được bọc ở HTTP client.
2. Phân biệt các sự kiện DNS **NXDOMAIN, NOERROR/NODATA, SERVFAIL, REFUSED, timeout**, cùng lỗi DNS/search suffix, proxy và địa chỉ IPv4/IPv6.
3. Trình bày **nhiều lớp cache**: ứng dụng/framework, `InetAddress` của JVM, libc/OS resolver, local DNS stub/cache, recursive/CoreDNS và authoritative DNS.
4. Giải thích ý nghĩa của `networkaddress.cache.ttl`, `networkaddress.cache.negative.ttl`, và — khi JDK hỗ trợ — `networkaddress.cache.stale.ttl`.
5. Phân biệt **Java security property** với **JVM system property**; biết vì sao `-Dnetworkaddress.cache.ttl=0` không phải cách cấu hình chuẩn.
6. Thực hiện phép thử **ngay trong tiến trình hoặc một JVM đối chứng**, dùng Java `InetAddress.getAllByName` có giới hạn và so với `getent`, `dig`, `nslookup`.
7. Kiểm tra DNS trên Linux, Windows, Kubernetes Pod: `/etc/hosts`, `nsswitch.conf`, `resolv.conf`, search suffix, `ndots`, CoreDNS, DNS policy và NetworkPolicy.
8. Phân biệt DNS lookup thành công với **TCP connect, TLS handshake và HTTP/gRPC** bằng log/timeout đúng tầng.
9. Điều tra **DNS failover**, địa chỉ hết hạn/cũ, negative cache sau lúc Service được tạo, dual-stack A/AAAA và client connection pool.
10. Lập timeline, giới hạn packet capture, bảo vệ thông tin nhạy cảm và đưa ra khuyến nghị TTL/retry có giới hạn rủi ro.

> **Nguyên tắc:** Lệnh `dig` thành công ở shell không tự chứng minh JVM đang chạy đã bỏ negative cache. Ngược lại, `UnknownHostException` từ một Java client không tự chứng minh DNS server đang hỏng tại thời điểm xem log.

## 1. Đọc đúng UnknownHostException trước khi chạm vào DNS

Theo API Java, `java.net.UnknownHostException` là một `IOException` dùng để biểu thị **không xác định được IP address của host**. Khi nhìn thấy ngoại lệ này, hỏi trước:

- Hostname trong error là gì, có khoảng trắng/ký tự thừa, port gắn sai hoặc dấu chấm cuối không?
- Nó là **hostname đã dùng trong DNS query** hay một tên được thư viện bao lại?
- Lỗi xảy ra lần đầu **lúc khởi động**, sau một deploy, sau khi DNS record đổi hay chỉ trong một số replicas?
- JVM đang chạy ở Pod/container/VM nào; DNS/search suffix có giống shell dùng để kiểm tra không?
- Có một **HTTP proxy**, sidecar hoặc resolver riêng của client framework không?
- Các request lỗi có thật sự tới giai đoạn DNS, hay ngoại lệ đang bị log trong một wrapper như `WebClientRequestException`?

### 1.1. Ví dụ stack trace rút gọn

~~~text
java.net.UnknownHostException: api.internal.example.test
    at java.base/java.net.InetAddress.getAllByName(...)
    at java.base/java.net.InetSocketAddress...
    at ...
~~~

Stack trace dạng này gợi ý đường **InetAddress/JDK resolver**; nhưng các stack frames cụ thể thay đổi theo phiên bản Java và client. Nếu có `io.netty.resolver.dns.DnsResolveContext`, `reactor.netty` hoặc một thư viện DNS riêng trong cause chain, có thể client đang dùng **resolver/cache khác**. Đừng mặc định mọi Java HTTP client gọi trực tiếp cùng một cache.

### 1.2. Một số ngoại lệ dễ nhầm

| Ngoại lệ/triệu chứng | Giai đoạn thường gặp | Không nên suy |
| --- | --- | --- |
| `UnknownHostException` | Phân giải tên không ra IP | TCP SYN đã đi đến server |
| `UnresolvedAddressException` | Một địa chỉ socket chưa được resolve bị dùng không phù hợp | Authoritative DNS chắc trả NXDOMAIN |
| `ConnectException: Connection refused` | Lỗi TCP connect/remote reset ở port | DNS đang hỏng |
| `SocketTimeoutException: connect timed out` | TCP connect chưa hoàn tất trong timeout của client | Tên miền không tồn tại |
| `SocketTimeoutException: Read timed out` | Chờ dữ liệu từ socket/ứng dụng | DNS lookup vừa thất bại |
| `SSLHandshakeException` | TLS negotiation/trust/certificate | DNS TTL có vấn đề |
| HTTP 502/503/504 | HTTP proxy/backend/app response hoặc timeout | JVM chắc đã throw UnknownHostException |
| gRPC `UNAVAILABLE` | Lỗi transport/upstream do nhiều nguyên nhân | DNS là nguyên nhân duy nhất |
| DNS `NXDOMAIN` | Resolver trả tên không tồn tại theo câu hỏi | Mọi tên/search suffix hoặc cache đều như vậy |

**Quy tắc:** dùng **stack trace đầy đủ (đã che dữ liệu nhạy cảm)** và timestamp để biết sự cố đã đến tầng nào, không kết luận bằng một dòng message cuối.

### 1.3. Hostname không phải URL

`InetAddress.getAllByName("api.internal.example.test")` nhận hostname. Gọi với `"https://api.internal.example.test:443/health"` là dùng **URL làm hostname**, không phải cách resolve hợp lệ. HTTP clients thường parse URL trước, nhưng custom code có thể gọi sai. Xem URI/host/port gốc trong cấu hình.

### 1.4. IP literal thường không cần DNS

Nếu ứng dụng dùng địa chỉ IP literal hợp lệ như `192.0.2.10` hoặc `2001:db8::10`, resolver không cần truy vấn DNS forward cho chính literal ấy. Lỗi từ HTTP client vẫn có thể phát sinh ở **proxy hostname**, service discovery hoặc cách parse IP/IPv6 bracket, nên hãy tìm hostname **thực sự** nằm trong exception.

## 2. Dòng chảy phân giải tên: biết đúng lớp nào đang trả lời

~~~text
Java application / HTTP client
        |
        +---- Framework DNS cache?  (Netty, DNS SDK, custom client)
        |
        v
JDK java.net.InetAddress (khi client dùng JDK resolver)
        |
        +---- positive / negative / stale cache trong JVM
        |
        v
JDK built-in resolver hoặc InetAddressResolverProvider
        |
        v
OS resolver configuration (hosts, NSS, search suffix, name services)
        |
        +---- local stub/cache (systemd-resolved, nscd, Windows DNS cache...)
        |
        v
Recursive DNS / CoreDNS / corporate resolver
        |
        +---- recursive cache / forwarding / split-horizon policy
        |
        v
Authoritative DNS or another naming source
        |
        v
A / AAAA records hoặc DNS error
~~~

**Đây là sơ đồ khái niệm.** Đường thực phụ thuộc hệ điều hành, JDK implementation/version, `InetAddressResolverProvider` (có ở các JDK mới), client libraries và resolver configuration. Không phải JVM nào cũng gọi trực tiếp UDP/53 cho mỗi `InetAddress.getByName`.

### 2.1. Cache trong JVM khác cache của hệ điều hành

Một JVM có thể trả IP cũ từ `InetAddress` cache **mà không cần gọi DNS của OS**, còn `getent` hoặc `dig` vẫn trả IP mới. Nếu `/etc/hosts` được sửa, lookup trong một JVM đã cache cũng không buộc lập tức thay đổi.

### 2.2. getent và dig không cùng câu hỏi

- `getent ahosts` (Linux có glibc/NSS) thường đi qua đường tra cứu tên của OS theo cấu hình NSS, có thể đọc `/etc/hosts`.
- `dig` gửi truy vấn DNS tới resolver; **thường không thực hiện toàn bộ NSS lookup** như ứng dụng dùng `getaddrinfo`.
- `nslookup` cũng là DNS client, không phải trình mô phỏng Java InetAddress.
- `curl` có thể dùng system resolver, c-ares, DoH hay proxy tùy build/config; nó cũng có thể reuse connection.
- `InetAddress.getAllByName` dùng JVM/address resolver + cache của JVM hoặc implementation đã cấu hình.

Vì vậy bốn phép thử có thể cho **bốn kết quả khác nhau mà không có phép nào “sai”**: chúng đang đo các lớp khác nhau.

### 2.3. Resolver phía ứng dụng có thể bỏ qua InetAddress cache

Ví dụ các networking stacks dùng Netty asynchronous DNS resolver, DNS SDK tùy biến, service-discovery clients hoặc HTTP proxy có thể duy trì **cache riêng** và không tuân theo `networkaddress.cache.ttl` như JDK `InetAddress`. Cần kiểm tra **client class, version, resolver implementation và effective config** chứ không chỉ sửa `java.security`.

### 2.4. DNS và connection pool là hai vòng đời khác nhau

DNS record đổi từ IP A sang IP B, nhưng một HTTP/2/gRPC/keep-alive client vẫn có **TCP connection còn hoạt động tới A**. Khi đó `InetAddress` cache có thể đã hết hạn mà application vẫn đi A vì **không tạo socket mới**. Điều tra DNS cache cần song song theo dõi **DNS lookup** và **socket destination đang thực dùng**.

## 3. Positive DNS cache của JVM: tên tốt có thể thành địa chỉ cũ

JDK `InetAddress` có cơ chế cache **kết quả phân giải thành công**. Tham số bảo mật chuẩn:

~~~properties
networkaddress.cache.ttl=30
~~~

Giá trị là **số giây** mà kết quả thành công được cache trong đường triển khai áp dụng property này. Đây là **ví dụ cấu hình**, không phải khẳng định mọi JVM mặc định là 30 giây. Tài liệu JDK hiện đại mô tả default positive TTL là **implementation-specific**; một bản phân phối hoặc file security có thể định nghĩa một giá trị cụ thể. Phải xem **phiên bản/JDK runtime thực**, không suy mặc định từ blog của một đời Java khác.

### 3.1. Ý nghĩa giá trị

| Giá trị `networkaddress.cache.ttl` | Ý nghĩa trong JDK implementation tuân theo quy định |
| --- | --- |
| `0` | Không lưu positive result cho các lần tra cứu tiếp theo |
| `30` | Positive cache trong khoảng 30 giây |
| `300` | Positive cache trong khoảng 5 phút |
| `-1` | Cache positive lâu dài/không tự hết hạn theo TTL |
| Không cấu hình | Dùng default của JDK/runtime; **không tự khẳng định bằng 30 giây** |

Các phiên bản cũ từng mô tả hành vi khác khi có **SecurityManager**. Do SecurityManager và môi trường JDK thay đổi theo phiên bản, không áp quy tắc cũ cho JDK 21/25 hoặc vendor JDK tùy tiện. Kiểm tra tài liệu và cấu hình runtime của **đúng bản đang chạy**.

### 3.2. Positive TTL 30 giây không có nghĩa luôn truy vấn DNS đúng mỗi 30 giây

TTL thường quyết định **khoảng giá trị cache được dùng**; khi hết hạn, chỉ có lần lookup tiếp theo mới có thể kích hoạt refresh. Một JVM không có request trong 5 phút không cần tự refresh mỗi 30 giây. Thời điểm truy vấn DNS còn tùy concurrent lookups, thư viện, stale policy và các tầng cache ngoài JVM.

### 3.3. JVM không nhất thiết giữ đúng DNS authoritative TTL

JDK `InetAddress` cache policy được điều khiển bởi Java security properties. Không giả định nó luôn **tôn trọng nguyên vẹn TTL của A/AAAA RRset** do authoritative DNS trả, hay đặt JDK TTL 30 đồng nghĩa tổng thời gian cập nhật end-to-end đúng 30 giây. Recursive DNS, OS caching, custom resolver và HTTP connection pooling có thời gian riêng.

### 3.4. Không gọi mọi IP cũ là lỗi positive cache

Nếu client vẫn kết nối tới IP A sau DNS cutover, cần phân biệt:

- JVM positive cache còn hạn.
- Local/recursive resolver vẫn trả A do TTL của tầng khác.
- Client DNS resolver riêng còn cache A.
- HTTP/TCP connection pool vẫn dùng connection cũ tới A.
- Một Pod khác/hệ thống DNS khác (split horizon) vẫn quảng bá A.
- Load balancer/CDN vẫn chuyển traffic tới A hợp lệ.
- Request được route qua proxy, client thực chỉ resolve proxy hostname.

Chỉ kết luận JVM cache là nguyên nhân khi có bằng chứng **lookup trong đúng JVM** trả A cũ trong khi các lớp bên ngoài trả B mới, hoặc bằng chứng tương đương.

## 4. Negative DNS cache: UnknownHostException có thể lặp dù DNS đã sửa

`InetAddress` cũng có cache cho **lần phân giải không thành công**. Security property chuẩn:

~~~properties
networkaddress.cache.negative.ttl=10
~~~

Trong tài liệu Oracle/JDK hiện đại, **negative TTL mặc định thường được nêu là 10 giây**. Đây là cache policy của kết quả lookup không thành công trong JVM; không nên đồng nhất trực tiếp với **DNS SOA negative TTL** ở recursive resolver.

| Giá trị | Ý nghĩa |
| --- | --- |
| `0` | Không cache kết quả lookup thất bại ở lớp này |
| `10` | Cache negative result trong khoảng 10 giây |
| `60` | Một lỗi đầu có thể ảnh hưởng các lần lookup tiếp theo trong khoảng 60 giây |
| `-1` | Cache negative lâu dài/không tự hết hạn theo TTL |
| Không cấu hình | Dùng JDK default/config; kiểm tra bản runtime |

### 4.1. Negative-cache timeline

~~~text
12:00:00  JVM gọi InetAddress.getAllByName("api.demo.internal")
          Resolver không trả được địa chỉ => UnknownHostException
          JVM lưu negative cache (ví dụ TTL = 10 giây)

12:00:02  DNS record được tạo/khắc phục ở resolver

12:00:03  dig từ shell thấy A = 10.80.2.20

12:00:04  Cùng JVM gọi lại getAllByName("api.demo.internal")
          Có thể nhận negative cache => UnknownHostException
          Không nhất thiết phát DNS query mới

12:00:11  Lookup sau hạn negative cache có cơ hội hỏi resolver lại
          Thành công nếu các tầng DNS/route đã hoạt động
~~~

**Đây là timeline minh họa**, không bảo đảm cache entry chính xác hết hạn vào giây 10 trong mọi JDK/implementation. Quan sát cặp thời điểm **DNS được sửa** và **JVM lần đầu phục hồi** giúp đặt giả thuyết TTL, nhưng chưa chứng minh tuyệt đối nếu thiếu metrics/trace.

### 4.2. Negative cache không chỉ tương đương NXDOMAIN

Một lookup Java không thành công có thể liên quan hostname sai, không có bản ghi địa chỉ phù hợp, lỗi resolver, search-path, cấu hình NSS hoặc failure mode khác. `UnknownHostException` **không mang đầy đủ DNS RCODE** theo mặc định. Vì vậy không viết “JVM cache NXDOMAIN” nếu chưa bắt được NXDOMAIN từ resolver đúng query và đúng thời điểm; nên gọi là **cache của kết quả phân giải thất bại**.

### 4.3. Không đặt negative TTL -1 để “ổn định DNS”

Negative cache vĩnh viễn có thể biến một lỗi DNS ngắn thành tình trạng không truy cập lâu dài tới khi process/caching state thay đổi. Với workloads thay đổi endpoints thường xuyên, chính sách này có thể gây ảnh hưởng nặng. Cũng không mặc định đưa negative TTL về `0` trên toàn sản phẩm: bỏ negative cache có thể tạo **DNS query amplification** trong incident. Điều chỉnh có kiểm soát theo SLO/DNS QPS/recovery requirements.

### 4.4. Khi lỗi lặp mỗi request nhưng DNS không thấy queries

Nếu app log hàng trăm `UnknownHostException` nhưng DNS observer thấy rất ít queries, có thể có **negative cache** hoặc framework cache; cũng có thể query đi qua resolver khác, capture sai interface, hoặc app lỗi trước khi gửi DNS. Thiếu DNS packets **không đủ** để chứng minh cache nếu chưa xác định resolver path và capture health.

## 5. Stale DNS cache: giữ IP cũ khi refresh thất bại

Một số JDK hiện đại hỗ trợ:

~~~properties
networkaddress.cache.stale.ttl=3600
~~~

Thuộc tính này cho phép giữ **kết quả positive cũ** để dùng khi việc refresh sau positive TTL hết hạn **không thành công**. Tài liệu JDK 25 mô tả: một tên được xem là stale khi positive TTL đã hết và một lần lookup mới thất bại. Nếu stale TTL lớn hơn positive TTL, positive TTL có thể trở thành **khoảng thời gian thử refresh**, còn stale entry được giữ lâu hơn.

### 5.1. Dùng stale không phải “DNS đã được sửa”

~~~text
T0     api.demo.internal = 10.80.2.20 (lookup thành công)
T+30s  positive TTL hết, JVM thử refresh
       DNS tạm không phục vụ hoặc trả lỗi
       stale cache vẫn giữ 10.80.2.20 (nếu policy cho phép)
T+60s  app có thể tiếp tục dùng IP cũ
T+90s  resolver phục hồi, refresh có thể nhận IP mới
~~~

Điều đó có thể cải thiện **availability** khi DNS gặp sự cố ngắn, nhưng cũng có thể khiến ứng dụng bám vào **backend đã bị thu hồi**. Stale result là một quyết định trade-off; không coi nó là dấu hiệu app luôn kết nối được.

### 5.2. Không áp stale TTL vào JDK không hỗ trợ

`networkaddress.cache.stale.ttl` chỉ có ý nghĩa theo tài liệu và implementation **của phiên bản JDK hỗ trợ**. Nếu một bản Java cũ không nhận property, không suy từ file config rằng stale caching đang chạy. Kiểm tra runtime vendor/version và hành vi bằng phép thử; tránh gán cùng một chính sách cho JDK 8, 11, 17, 21, 25 mà không xác minh.

### 5.3. Giá trị 0 hoặc không đặt

Theo tài liệu JDK có stale support, `0` hoặc **không cấu hình property** nghĩa là không dùng stale names; negative values bị bỏ qua. Positive TTL và negative TTL tiếp tục có semantics riêng. Đừng nhầm một stale IP dùng thành công với negative cache; negative cache ghi nhớ **thất bại**, stale cache giữ **kết quả positive trước đó**.

### 5.4. Tính toán SLO cho stale cache

Nếu backend IP bị đổi/thu hồi, hệ thống dùng stale quá lâu có thể tiếp tục gọi endpoint đã chết. Nếu DNS server tạm mất trong khi IP cũ vẫn phục vụ, stale có thể tránh UnknownHostException. Quyết định stale TTL cần cân nhắc **DNS availability, backend IP reuse, failover TTL, application retry, load-balancer behavior và bảo mật**. Không bật stale một giờ chỉ để che một lỗi CoreDNS chưa được chẩn đoán.

## 6. Java security property khác -D system property

Đây là lỗi cấu hình phổ biến nhất khi “đã sửa JVM TTL nhưng vẫn không thay đổi”:

~~~bash
# SAI khi muốn đặt security property theo cách được JDK hỗ trợ:
java -Dnetworkaddress.cache.ttl=0 -jar app.jar

# Cũng không phải cách cấu hình security property chuẩn:
java -Dnetworkaddress.cache.negative.ttl=0 -jar app.jar
~~~

Các khóa `networkaddress.cache.*` là **security properties**, **không được đặt bằng `-Dnetworkaddress.cache...` hoặc `System.setProperty(...)` thông thường**. `System.getProperty("networkaddress.cache.ttl")` và `Security.getProperty("networkaddress.cache.ttl")` đọc hai kho khác nhau.

### 6.1. Cấu hình trong java.security

Ở các JDK hiện đại, file mặc định thường ở:

~~~text
$JAVA_HOME/conf/security/java.security
~~~

Đặt (ví dụ chỉ cho một cấu hình đã được duyệt):

~~~properties
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=10
# networkaddress.cache.stale.ttl=300  (chỉ khi JDK hỗ trợ, cần đánh giá trade-off)
~~~

**Đừng sửa file hệ thống/JDK image production trực tiếp chỉ để thử.** Các image container có nhiều JDK/vendor, `JAVA_HOME` có thể khác, và một mounted config file có thể không phải file JVM thực đang đọc.

### 6.2. Cách cung cấp file override cho một JVM

JDK hỗ trợ chỉ định **security properties file bổ sung** khi khởi động:

~~~text
java -Djava.security.properties=/opt/config/dns-cache.security -jar app.jar
~~~

Với nội dung ví dụ:

~~~properties
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=10
~~~

Đây là cơ chế **đọc security properties từ file bổ sung**; nó **khác** `-Dnetworkaddress.cache.ttl=30`. Việc thêm option vào JVM production là **thay đổi triển khai cần phê duyệt và rollout**, không phải lệnh quan sát. Đường dẫn cần tồn tại, được kiểm soát quyền và tương thích với image.

### 6.3. Một dấu bằng và hai dấu bằng có hậu quả khác nhau

Dạng `-Djava.security.properties=/path/file` **append/override các khóa** từ file bổ sung theo cách loader cho phép. Dạng có hai dấu bằng trong **giá trị JVM option** (`-Djava.security.properties==/path/file`) có thể **thay hoàn toàn master security properties file** — rất nguy hiểm nếu vô tình làm mất nhiều cấu hình bảo mật mặc định. **Không dùng dạng hai dấu bằng trong runbook thay DNS TTL**.

### 6.4. Security.setProperty có thể được gọi nhưng không phải hot fix chắc chắn

Java hỗ trợ:

~~~java
import java.security.Security;

class SecurityPropertyExample {
    static void display() {
        System.out.println(Security.getProperty("networkaddress.cache.ttl"));
        System.out.println(System.getProperty("networkaddress.cache.ttl"));
    }
}
~~~

Trong mã khởi tạo **ở môi trường thử nghiệm**, `Security.setProperty("networkaddress.cache.ttl", "30")` có thể đặt giá trị bảo mật, nhưng nếu resolver/cache đã đọc/cố định property, **thay đổi lúc runtime không đảm bảo tác dụng** lên cache hiện tại. Không đề xuất gọi method này sau khi ứng dụng sản xuất đã thực hiện DNS để “flush cache”.

### 6.5. Các system properties gần giống tên

| Tên | Loại | Lưu ý |
| --- | --- | --- |
| `networkaddress.cache.ttl` | Java **security** property | Positive InetAddress cache |
| `networkaddress.cache.negative.ttl` | Java **security** property | Negative InetAddress cache |
| `networkaddress.cache.stale.ttl` | Java **security** property khi hỗ trợ | Dùng kết quả cũ nếu refresh thất bại |
| `java.security.properties` | JVM **system** property | Trỏ tới file security bổ sung |
| `java.net.preferIPv4Stack` | JVM **system** property | Điều chỉnh socket IPv4 behavior, không phải TTL |
| `java.net.preferIPv6Addresses` | JVM **system** property | Ảnh hưởng address preference, không phải TTL |
| `sun.net.inetaddr.ttl` | **Internal/legacy implementation detail** | Có thể thấy trong tài liệu cũ; không coi là API portable |
| `sun.net.inetaddr.negative.ttl` | **Internal/legacy implementation detail** | Không thay security property chuẩn trong tài liệu/runbook |

### 6.6. Không dùng restart như phép chẩn đoán đầu tiên

Restart JVM làm mất cache trong process, nhưng còn đồng thời đổi connection pool, thread state, service-discovery state và có thể đưa Pod sang node/DNS resolver khác. Nếu restart “chữa khỏi”, nó **ủng hộ** giả thuyết cache/runtime state, nhưng **không tự chứng minh** positive/negative DNS cache là root cause. Lưu logs và đối chứng trước, có owner/approval/canary.

## 7. Default TTL phải được xác minh theo JDK đang chạy

Một số hướng dẫn trên mạng viết “JVM cache DNS mãi mãi”, hướng dẫn khác viết “30 giây”, thậm chí có nơi khuyên `-Dsun.net.inetaddr.ttl=0`. Các lời khẳng định này thường trộn **JDK version, vendor, SecurityManager, security file, resolver provider và client framework**.

### 7.1. Cách ghi đúng trong runbook

> “Theo API JDK hiện đại, positive cache mặc định có thời gian **phụ thuộc implementation**, negative cache thường mặc định 10 giây. Một deployment có thể cấu hình TTL qua security properties. Phải xác minh runtime đang chạy thay vì gán một giá trị mặc định cho mọi JVM.”

Không nên ghi “JDK mặc định luôn 30s” hoặc “JVM luôn cache đến restart”. Hai phát biểu đó thiếu điều kiện.

### 7.2. Kiểm tra version và vendor trước

~~~bash
# Chỉ đọc trên runtime/container đã được phép.
java -version

# Nếu có lệnh java từ đúng runtime JDK, xem đường cài đặt.
command -v java
printf '%s\n' "$JAVA_HOME"
~~~

Nếu `java -version` trong toolbox khác `java` đang chạy service, số liệu đó không đại diện production app. Trong container có thể dùng **JRE tối giản không có `javac`, `jcmd` hoặc shell**; thiếu tool không phải lỗi DNS.

### 7.3. Đọc giá trị security và system khác nhau

~~~java
import java.security.Security;

public class DnsCacheConfig {
    public static void main(String[] args) {
        System.out.println("java.version=" + System.getProperty("java.version"));
        for (String key : new String[] {
                "networkaddress.cache.ttl",
                "networkaddress.cache.negative.ttl",
                "networkaddress.cache.stale.ttl"
        }) {
            System.out.println(key + " Security=" + Security.getProperty(key)
                    + " System=" + System.getProperty(key));
        }
    }
}
~~~

Nếu `Security.getProperty("networkaddress.cache.ttl")` trả `null`, nghĩa là **không có explicit security property trong map được nhìn thấy**, **không phải positive TTL bằng 0**. JDK vẫn có default behavior. Kết quả từ **JVM thử mới** không tự là giá trị cache/state của JVM production; nếu cần đo trong process thật, dùng diagnostics đã được triển khai và cấp phép.

### 7.4. JDK SecurityManager và lịch sử thay đổi

Một số tài liệu Java 8/11/17/22 mô tả behavior khác nhau khi có SecurityManager. Trên các JDK mới, tính năng SecurityManager đã thay đổi về hỗ trợ. Khi phân tích sự cố, ghi **JDK build chính xác** và chỉ áp hành vi default/cấu hình tương ứng; không lấy giả định SecurityManager từ JDK 8 áp vào một container Java mới.

## 8. OS resolver: /etc/hosts, NSS, resolv.conf và DNS cache ngoài JVM

Nếu JDK built-in resolver thực hiện lookup qua OS, config nền tảng có thể ảnh hưởng:

~~~text
/etc/hosts (tên cố định / overrides)
       |
       +-- Linux NSS hosts: files dns resolve ...  (tùy cấu hình)
       |
/etc/resolv.conf (nameserver/search/options)
       |
local DNS stub / daemon (systemd-resolved / nscd nếu có)
       |
corporate DNS / CoreDNS / recursive resolver
       |
authoritative DNS / split-view policies
~~~

### 8.1. Linux: lệnh chỉ đọc

~~~bash
# Trên chính VM/container chứa JVM nếu có quyền.
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
cat /etc/resolv.conf
cat /etc/hosts

# Có thể không tồn tại trên image tối giản.
grep '^hosts:' /etc/nsswitch.conf

# Qua NSS/glibc; có thể khác dig.
getent ahostsv4 api.internal.example.test
getent ahostsv6 api.internal.example.test

# Nếu có dig: một query A và AAAA với timeout ngắn.
dig +time=2 +tries=1 api.internal.example.test A
dig +time=2 +tries=1 api.internal.example.test AAAA
~~~

Không cần `sudo` cho các lệnh đọc thông thường; nếu đường dẫn không tồn tại hoặc image dùng libc khác, ghi đúng hạn chế. **Không sửa `/etc/hosts` hoặc `resolv.conf` trên production để “thử ngay”**: thay đổi có thể làm lệch kết quả của nhiều ứng dụng.

### 8.2. Local DNS stub như 127.0.0.53

Nếu `resolv.conf` trỏ `127.0.0.53`, đây thường là **local stub trên host** dùng systemd-resolved, nhưng trong container network namespace, `127.0.0.53` chỉ trỏ **loopback của namespace đó**. Không mặc định local host resolver đang lắng nghe trong Pod. Cần xem effective resolver configuration được container runtime/Kubernetes đưa vào.

### 8.3. Windows: hosts và DNS Client cache

Trên Windows service host:

~~~powershell
# Quan sát DNS resolver và record, cần quyền phù hợp.
Get-DnsClientServerAddress

# DNS query ở Windows DNS client context.
Resolve-DnsName -Name api.internal.example.test -Type A
Resolve-DnsName -Name api.internal.example.test -Type AAAA

# Cache Windows DNS Client (tùy version/quyền).
Get-DnsClientCache | Where-Object { $_.Entry -like '*api.internal.example.test*' }
~~~

Windows DNS Client cache **khác** cache `InetAddress` của JVM. Lệnh làm mới/flush Windows resolver (như `ipconfig /flushdns`) **không phải cách được bảo đảm để xoá JVM cache** và cũng là thay đổi trạng thái của host; không dùng làm phép thử đầu tiên trên server chung.

### 8.4. Split-horizon và search suffix

Một hostname không có dấu chấm cuối hoặc chưa đầy đủ có thể được mở rộng bởi resolver search domains. Ví dụ `api` trên laptop có thể thành `api.corp.example.test`, nhưng trong Kubernetes Pod là `api.shop.svc.cluster.local`. DNS response khác nhau là khả dĩ; hãy ghi **tên đầy đủ mà client hỏi** và cấu hình `search`/`ndots`.

### 8.5. Không kết luận từ một DNS server duy nhất

DNS view có thể khác theo subnet, VPN, corporate resolver, cloud private zone và record propagation. Một `dig @resolver-A ...` thành công không chứng minh **resolver mà JVM thực dùng** đã có record, hoặc rằng JVM đã hết cache. Xem resolver selection, fallback, DNS forwarding và từng query/RCODE tại đúng điểm.

## 9. Kubernetes: cùng namespace không đồng nghĩa cùng DNS context

Khi Java chạy trong Kubernetes, phân giải tên có thêm search suffix, CoreDNS và chính sách egress của Pod. Hãy ghi **tên gốc, namespace nguồn, Pod UID/IP, DNS policy, address family và resolver thực** trước khi so kết quả của JVM với `dig`.

~~~text
Java app / WebClient trong Pod web-7a (namespace shop)
        |
        +--- JDK InetAddress hoặc framework DNS cache
        |
        v
/etc/hosts + /etc/resolv.conf của Pod
        |
        v
Cluster DNS / NodeLocal DNSCache (nếu có)
        |
        v
CoreDNS: Kubernetes Service records / forwarding / private zones
        |
        v
A/AAAA, NXDOMAIN, SERVFAIL hoặc timeout
~~~

### 9.1. Các lệnh chỉ đọc từ đúng Pod

~~~bash
kubectl config current-context
kubectl -n shop get pod web-7a -o wide
kubectl -n shop get pod web-7a -o yaml

# Chỉ khi image app có công cụ và có quyền exec:
kubectl -n shop exec web-7a -c app -- cat /etc/resolv.conf
kubectl -n shop exec web-7a -c app -- cat /etc/hosts

# Nếu hostname là Kubernetes Service "api" trong shop:
kubectl -n shop get svc api -o wide
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide
~~~

Image `distroless` không có `cat` hoặc shell **không chứng minh DNS lỗi**. Pod debug mới có PodIP, node, labels, service account và NetworkPolicy khác; nó chỉ là nguồn đối chứng. Nếu cần đúng network namespace, dùng ephemeral container **sau phê duyệt**, nhưng ephemeral vẫn là process/image/CA/proxy khác app.

### 9.2. ndots và search suffix thay đổi chuỗi DNS queries

Một Pod có thể có:

~~~text
nameserver 10.96.0.10
search shop.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
~~~

Đây chỉ là ví dụ. Với `ndots:5`, resolver có thể thử nhiều tên ghép suffix trước khi hỏi tên tuyệt đối; **NXDOMAIN của một candidate không phải chắc chắn kết quả cuối**. Short name `api` trong namespace `billing` khác `api` trong `shop`. Ghi FQDN thật khi debug.

### 9.3. CoreDNS trả đúng vẫn chưa chứng minh JVM đã cập nhật

Nếu Kubernetes Service vừa được tạo sau khi JVM lookup lần đầu thất bại, CoreDNS có thể đã trả IP mới trong khi **negative cache** của process vẫn trả UnknownHostException. Nếu DNS record vừa đổi, **positive/stale cache** hoặc pooled TCP connection có thể giữ IP cũ. Cần cùng hostname/cùng JVM/cùng thời gian, không thay CoreDNS trước khi xác định layer.

### 9.4. DNS timeout và DNS NXDOMAIN hướng điều tra khác nhau

| Kết quả | Điều cần xem |
| --- | --- |
| DNS query tới resolver timeout | Pod egress NetworkPolicy, CNI route, resolver health, UDP/TCP 53 |
| NXDOMAIN cho tên hoàn chỉnh | Service/namespace, search, zone và record thật |
| SERVFAIL | CoreDNS plugin/upstream resolver/authoritative service |
| A/AAAA đã được trả nhưng app UnknownHost | JVM/framework negative cache, resolver path khác, address family |
| A/AAAA đúng, TCP connect fail | Service endpoint/NetworkPolicy, route, listener, return path |

**NodeLocal DNSCache** nếu được cài đặt có thể thêm một tầng cache. Không mặc định mọi cluster dùng nó, và không suy DNS không xảy ra chỉ vì pcap trên `eth0` không thấy UDP/53.

## 10. Phép thử Java trong JVM: đo lookup chứ không chỉ nhìn dig

Để thấy hành vi cache của JDK `InetAddress`, dùng chương trình nhỏ trong **JVM thử nghiệm được phép**. Nó gọi cùng API nhiều lần, ghi UTC, latency và địa chỉ. Không chạy liên tục trên production và không coi JVM thử mới là cache state của JVM cũ.

### 10.1. Mã DnsProbe.java

~~~java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.security.Security;
import java.time.Instant;
import java.util.Arrays;
import java.util.stream.Collectors;

public class DnsProbe {
    public static void main(String[] args) throws InterruptedException {
        String host = args.length > 0
                ? args[0] : "api.internal.example.test";

        System.out.println("java.version="
                + System.getProperty("java.version"));
        for (String key : new String[] {
                "networkaddress.cache.ttl",
                "networkaddress.cache.negative.ttl",
                "networkaddress.cache.stale.ttl"
        }) {
            System.out.println(key + " security="
                    + Security.getProperty(key)
                    + " system=" + System.getProperty(key));
        }

        // Tổng 6 lần lookup, cách nhau 2 giây.
        for (int attempt = 1; attempt <= 6; attempt++) {
            Instant now = Instant.now();
            long t0 = System.nanoTime();
            try {
                InetAddress[] all = InetAddress.getAllByName(host);
                String ips = Arrays.stream(all)
                        .map(InetAddress::getHostAddress)
                        .collect(Collectors.joining(","));

                System.out.printf(
                    "utc=%s try=%d OK ips=%s elapsedMs=%.2f%n",
                    now, attempt, ips,
                    (System.nanoTime() - t0) / 1_000_000.0
                );
            } catch (UnknownHostException e) {
                System.out.printf(
                    "utc=%s try=%d UNKNOWN_HOST %s elapsedMs=%.2f%n",
                    now, attempt, e.toString(),
                    (System.nanoTime() - t0) / 1_000_000.0
                );
            }

            if (attempt < 6) Thread.sleep(2_000);
        }
    }
}
~~~

`getHostAddress()` không cần reverse DNS như `getCanonicalHostName()` có thể làm. Chương trình **không gửi TCP connect/HTTP request** nên chỉ trả lời về lookup theo Java InetAddress ở JVM thử.

### 10.2. Cách chạy

~~~bash
# Trong lab có JDK:
javac DnsProbe.java
java DnsProbe api.internal.example.test

# Với JDK 11+ có source-file mode:
java DnsProbe.java api.internal.example.test
~~~

Không tạo/biên dịch code vào filesystem production nếu chưa có phê duyệt. Nếu chạy trong debug container khác JVM image/vendor với ứng dụng, phải ghi rõ kết quả **chỉ là đối chứng**.

### 10.3. Diễn giải kết quả

| Quan sát | Giả thuyết cần kiểm tra | Không được suy |
| --- | --- | --- |
| Lần 1 UnknownHost, lần 2–5 thất bại rất nhanh | Negative cache trong JVM hoặc resolver khác | DNS hiện tại đang NXDOMAIN |
| Lần 1 IP A, sau DNS cutover vẫn A | Positive/stale cache hoặc recursive cache | JDK chắc TTL=-1 |
| Sau một khoảng kết quả đổi từ A sang B | Refresh ở một lớp đã có hiệu lực | App production cũng sẽ đổi ngay |
| Security TTL là null | Không có explicit value trong security map | TTL bằng 0 |
| System TTL=0 nhưng Security TTL null | Có thể cấu hình nhầm `-Dnetworkaddress.cache.ttl` | JVM không cache |
| Tra cứu chậm rồi UnknownHost | Resolver timeout/fallback hoặc query lần đầu | TCP timeout đã xảy ra |

Nếu muốn phân biệt TTL=30 với TTL=-1, 6 lần lookup trong khoảng 10 giây **không đủ**. Cần kiểm tra khoảng dài hơn TTL cùng resolver/test DNS được kiểm soát trong lab.

### 10.4. Bài thử negative caching có chứng cứ

Trong lab: cho một hostname thử chưa có A/AAAA; gọi `InetAddress.getAllByName` và ghi lỗi; tạo record A; xác minh resolver DNS thấy A; gọi lại **trong cùng JVM** trước/sau negative TTL. Nếu các lần trước TTL không có DNS query mới còn sau TTL thành công, dữ kiện ủng hộ negative cache. Vẫn cần loại trừ recursive/OS cache và thời gian record được cập nhật.

## 11. DNS thành công khác TCP, TLS và HTTP thành công

Tách thành bốn bước có quan sát riêng:

~~~text
1. Resolve hostname -> IP?     UnknownHostException tại đây
2. TCP connect IP:port?       ConnectException / SocketTimeoutException
3. TLS SNI/verify/ALPN?       SSLHandshakeException / TLS alert
4. HTTP/gRPC method?          HTTP 4xx/5xx, grpc-status, deadline
~~~

### 11.1. Mã Java tách DNS và TCP

~~~java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.UnknownHostException;
import java.io.IOException;
import java.util.Arrays;

public class DnsThenTcp {
    public static void main(String[] args) {
        String host = args.length > 0
                ? args[0] : "api.internal.example.test";
        int port = args.length > 1
                ? Integer.parseInt(args[1]) : 443;

        try {
            InetAddress[] ips = InetAddress.getAllByName(host);
            System.out.println("DNS_OK " + Arrays.toString(ips));

            // Một connect ở IP đầu tiên, timeout 2 giây.
            InetAddress selected = ips[0];
            try (Socket socket = new Socket()) {
                socket.connect(new InetSocketAddress(selected, port), 2000);
                System.out.println("TCP_OK " + socket.getRemoteSocketAddress());
            }
        } catch (UnknownHostException e) {
            System.out.println("DNS_FAILED " + e);
        } catch (IOException e) {
            System.out.println("TCP_OR_IO_FAILED " + e);
        }
    }
}
~~~

Chỉ một IP được thử để làm phép đo có kiểm soát. Client production có thể thử IP khác, Happy Eyeballs, IPv6, proxy hoặc pooled connections. `TCP_OK` không chứng minh TLS/HTTP thành công.

### 11.2. cURL giúp bổ sung nhưng không đồng nghĩa Java client

~~~bash
# Chỉ endpoint health được phép, giới hạn thời gian.
curl --connect-timeout 3 --max-time 8 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} connect=%{time_connect} total=%{time_total}\n' \
  https://api.internal.example.test/health

# Test một IP xác định nhưng giữ hostname URL cho SNI/Host và TLS verify:
curl --resolve api.internal.example.test:443:10.80.2.20 \
  --connect-timeout 3 --max-time 8 -sS -o /dev/null \
  https://api.internal.example.test/health
~~~

`--resolve` chỉ override DNS mapping của cURL cho hostname/port; nó không xóa Java cache hoặc bảo đảm proxy/service mesh dùng cùng đường. Không dùng `curl -k` làm bằng chứng HTTPS bình thường.

### 11.3. Tại sao UnknownHostException có thể xuất hiện mà không có SYN?

Nếu app dừng sau failure của name lookup, nó chưa gửi TCP SYN đến **IP của hostname đích** trong attempt đó. Nhưng tiến trình có thể gửi DNS queries, TCP tới proxy, hoặc tiếp tục dùng socket cũ của requests khác. Vì vậy **không thấy SYN tới backend không tự chứng minh network firewall chặn** khi lỗi gốc là resolve.

## 12. IPv4/IPv6, A/AAAA và thứ tự địa chỉ

Một hostname có thể trả:

~~~text
api.internal.example.test:
  A      10.80.2.20
  AAAA   2001:db8:80::20
~~~

JDK `InetAddress.getAllByName` có thể trả nhiều addresses. Resolver và client khác nhau ở cách chọn/thử IPv4/IPv6. Nếu AAAA được chọn nhưng không có IPv6 route, lỗi thường ở **TCP connect**, không mặc định là UnknownHostException. Nếu resolver chỉ được phép một family và không có address phù hợp, lookup có thể thất bại theo implementation.

### 12.1. Hai system properties thường bị nhầm với DNS TTL

- `java.net.preferIPv4Stack`: ảnh hưởng socket stack/family preference theo JDK.
- `java.net.preferIPv6Addresses`: ảnh hưởng thứ tự ưu tiên IPv6 address theo implementation.

Chúng **không điều khiển cache TTL**. Không bật/tắt trên production trước khi ghi actual A/AAAA, client-selected remote IP, source route và NetworkPolicy.

### 12.2. Happy Eyeballs không đồng nhất ở mọi Java library

Browser/cURL, JDK HTTP clients, Netty và gRPC có thể khác nhau về ordering/racing/fallback. Đừng dùng browser truy cập thành công qua IPv4 để tuyên bố một Java client ưu tiên AAAA cũng phải chạy được. Mỗi phép thử ghi **client, version, selected address family**.

## 13. Frameworks và caches nằm ngoài InetAddress

| Java stack | Điểm cần xác minh | Hạn chế của thay networkaddress.cache.ttl |
| --- | --- | --- |
| Direct `InetAddress` | Security properties của JDK, runtime | Còn các OS/recursive caches |
| JDK `HttpClient` | JDK resolver behavior, HTTP pool | Pooled socket có thể sống lâu hơn TTL |
| Spring `RestTemplate` | ClientHttpRequestFactory và HTTP client bên dưới | Không biết resolver nếu chưa xem factory |
| Spring `WebClient` | ClientHttpConnector (thường Reactor Netty) | Netty resolver có thể có cache riêng |
| Reactor Netty | Async DNS resolver, TTL, retries, address order | Không mặc định đi qua JDK InetAddress |
| Apache HttpClient | DNS resolver strategy, routes, connection pool | Pool có thể giữ remote endpoint cũ |
| OkHttp | `Dns` custom/default và pool | Custom resolver có logic riêng |
| gRPC Java | Name resolver, channel LB/backoff và pooled transports | gRPC UNAVAILABLE có nhiều nguyên nhân |
| HTTP proxy/sidecar | Đầu nào resolve hostname, proxy DNS | Java có thể chỉ resolve proxy hostname |

### 13.1. WebClientRequestException không đủ xác định cache

Trong Spring WebClient, `WebClientRequestException` có thể wrap `UnknownHostException` từ Netty resolver. Phải xem **nested cause/stack trace** và Reactor Netty version/config mới biết cache nào. Một property JDK được đặt đúng vẫn có thể **không thay đổi Netty DNS cache**.

### 13.2. Pooled TCP connection kéo dài sau DNS cutover

DNS API trả IP B mới nhưng app vẫn gửi request trên HTTP/2 socket cũ tới IP A. Đây có thể là **pool lifecycle**, không phải DNS cache lỗi. Quan sát remote socket IP, connection age và DNS lookup time. Không tự flush toàn pool/restart app trước khi phân biệt hai nguyên nhân.

### 13.3. Một JVM có hai đường resolve khác nhau

Một module dùng `InetAddress`, module khác dùng asynchronous DNS provider. Hai nơi cùng JVM có thể trả khác nhau ở thời điểm đổi record. Không gọi mọi resolver/cache của thư viện là “cache JVM chung” khi chưa xác minh caller.

### 13.4. Nếu lỗi hostname của proxy

Một số Java clients dùng `http.proxyHost` hoặc proxy URL/env; hostname gây UnknownHostException có thể thuộc proxy. Ghi actual exception hostname, target API và proxy config, không chỉ kiểm tra DNS của API.

## 14. Quan sát JVM production: giới hạn và quyền

Nếu cần xác định process thật đang dùng Java nào, ghi Pod/VM, PID, start time, image/JDK vendor/version. `java -version` ở debug shell có thể khác binary của process. Khi JDK tools và quyền cho phép:

~~~bash
# Ví dụ: thay 1234 bằng PID thực trong đúng process namespace.
jcmd 1234 VM.command_line

# SYSTEM properties của JVM, không phải tất cả SECURITY properties:
jcmd 1234 VM.system_properties
~~~

**Cảnh báo:** output có thể lộ secrets, proxy URLs và credentials. Không dump toàn bộ lên ticket công khai. Lệnh attach có thể không được phép trong container hoặc yêu cầu quyền đặc biệt; không bypass policy.

### 14.1. Không có API public portable xóa toàn bộ InetAddress cache

Không khuyến nghị reflection vào private fields, gọi `sun.net.*` internals hoặc tự deploy agent để clear cache. Những cách này phụ thuộc JVM version, có thể làm hệ thống không ổn định. Restart process có thể xóa cache nhưng cũng làm thay connection pools và runtime state; **không đủ chứng minh cache là root cause** và là thay đổi cần phê duyệt.

### 14.2. JFR/tracing chỉ khi thực sự có

Nếu JVM/runtime/tracing agent cung cấp metrics lookup, DNS resolver events hoặc socket telemetry, có thể sử dụng theo phạm vi được phép. Không khẳng định một event JFR cụ thể luôn tồn tại và bật sẵn trong mọi JDK. Bật profiling/logging mới có overhead/riêng tư.

### 14.3. Quy tắc đối chứng mạnh

Để quy trách nhiệm cho negative cache, tìm cặp bằng chứng **lookup thất bại trước → DNS record đã hợp lệ → cùng JVM còn thất bại trong cửa sổ cache**. Với positive cache, tìm **same-process resolved IP cũ** khi resolver bên ngoài trả mới, và loại trừ framework cache hoặc pooled connection.

## 15. DNS packet capture: nhìn được gì và không nhìn được gì?

Khi đã được cấp quyền:

~~~bash
# Capture có giới hạn: 10 giây hoặc 100 packets; header-only.
sudo timeout -s INT 10 tcpdump -ni eth0 \
  -c 100 -s 128 \
  '(udp port 53 or tcp port 53)'
~~~

Nhìn DNS question (tên, A/AAAA), RCODE, query/response timestamp, resolver IP và retransmissions. **Đừng đọc một NXDOMAIN của search candidate là kết quả cuối**. Nếu timeout, kiểm tra egress policy, route/reply và resolver-side logs.

### 15.1. Không thấy DNS packet không chứng minh JVM cache

Có thể là JVM/framework cache hit, OS cache, `/etc/hosts`, DNS qua loopback/NodeLocal DNSCache, DoT/DoH/proxy, request dùng pooled socket, wrong interface hoặc capture drop. Ghi capture interface/filter/timestamp/drop stats trước khi kết luận. Không chạy privileged debug Pod hoặc full-payload capture vô hạn chỉ để “nhìn DNS”.

### 15.2. Capture có DNS request mà JVM vẫn lỗi

Kiểm tra **hostname và type** có đúng không, có response ở đúng thời gian không, status NXDOMAIN/SERVFAIL/REFUSED, retries, UDP/TCP fallback và client deadline. Một answer đến sau deadline có thể không cứu request gốc.

## 16. Quy trình phân tích theo mười bước

### Bước 1 — Xác định triệu chứng thật

Thu exception/cause chain, hostname, URI, timestamp UTC, caller framework, Java version/vendor, Pod/VM/PID và rollout history. Ghi tỉ lệ lỗi/replicas ảnh hưởng.

### Bước 2 — Xác định resolver đang dùng

Phân biệt `InetAddress`, Netty/gRPC/custom DNS hoặc HTTP proxy. Không đổi JDK TTL cho resolver khác khi thiếu bằng chứng.

### Bước 3 — Xác minh DNS context tại source

Đọc hosts/resolv.conf/search/ndots, DNS policy/CoreDNS, A/AAAA, Windows/Linux caches và NetworkPolicy. So exact FQDN/query.

### Bước 4 — Thu ba kết quả cùng cửa sổ

So lookup trong đúng Java client/JVM, OS `getent`/`Resolve-DnsName`, DNS `dig`; ghi từng kết quả thuộc lớp nào.

### Bước 5 — Kiểm tra security properties

Ghi positive/negative/stale TTL, `Security.getProperty`, security file override và liệu `-Dnetworkaddress.cache.ttl` có bị đặt nhầm. Ghi JDK build.

### Bước 6 — Dựng timeline cache

Nếu DNS record xuất hiện sau lỗi, ưu tiên giả thuyết negative caching. Nếu IP cutover nhưng app vẫn đi IP cũ, xét positive/stale caching và connection pooling.

### Bước 7 — Tách DNS khỏi TCP/TLS/HTTP

Nếu DNS OK, kiểm tra TCP remote IP/port, TLS/SNI/cert và application status riêng; không sửa DNS cho TCP timeout.

### Bước 8 — Kiểm chứng bằng telemetry ít tác động

Ứng dụng lookup metrics, DNS logs/counters, packet capture ngắn đúng interface, flow logs khi có; ghi clock skew, sampling, capture loss.

### Bước 9 — Tạo phép thử đối chứng an toàn

Một JVM mới với cùng image/config có cache trống; dùng nó trong lab/canary, ghi khác biệt với JVM production. Không đổi DNS records hoặc restart mọi replicas để “test nhanh”.

### Bước 10 — Kết luận và thay đổi có kiểm soát

Báo cáo **Observed / Configured / Hypothesis** với khả năng bác bỏ; mọi thay đổi TTL, resolver, CoreDNS, negative cache, HTTP connection pool hoặc rollout đều cần owner/approval/baseline/canary/rollback.

## 17. Mười tám tình huống chẩn đoán có lời giải

### Tình huống A — Lỗi chính tả hostname được hiểu thành DNS outage

**Dữ kiện:** Java log `UnknownHostException: api.interal.example.test`. Ops chạy `dig api.internal.example.test` và thấy A record hợp lệ.

**Phân tích:** Hai hostname **khác nhau**: `interal` và `internal`. So exact exception hostname, URI config và record tại đúng resolver. Không đổi CoreDNS/cache TTL để chữa lỗi nhập tên.

### Tình huống B — Short name từ namespace Kubernetes khác

**Dữ kiện:** Pod `shop/web` resolve `api` được, Pod `billing/worker` lại UnknownHostException. Service `api` ở namespace `shop`.

**Phân tích:** Search suffix khác theo namespace. Từ billing dùng đúng FQDN `api.shop.svc.cluster.local` và so resolv.conf; không coi CoreDNS global hỏng khi chỉ short name sai scope.

### Tình huống C — Negative cache sau khi Service vừa được tạo

**Dữ kiện:** Service chưa tồn tại lúc 02:10:00, JVM startup lookup và báo UnknownHostException. Service được tạo 02:10:02; `dig` trả ClusterIP 02:10:03, JVM tiếp tục lỗi một khoảng ngắn.

**Phân tích:** Phù hợp **negative cache** của JVM (hoặc client resolver), nhưng cần biết effective TTL/stack. Đo cùng JVM trước/sau TTL, ghi query count và timestamp. Không tự restart Deployment nếu chưa thử cách quan sát ít tác động.

### Tình huống D — Restart app làm hết UnknownHostException

**Dữ kiện:** Sau khi restart một replica, DNS lại hoạt động trong replica đó. Các replicas khác vẫn lỗi.

**Phân tích:** Restart làm mới cache/runtime state **và** có thể đổi Pod node, resolver, HTTP pool, client instance, JDK args. Nó ủng hộ vấn đề process-local state nhưng không chứng minh riêng negative cache. So effective resolver, JVM version, security file, Pod DNS config và thời điểm lỗi ban đầu.

### Tình huống E — IP cũ sau DNS cutover

**Dữ kiện:** Authoritative DNS đổi IP A=`10.80.2.20` thành B=`10.80.2.30`. Shell `dig` hiện B, Java process còn nhận kết quả A từ `InetAddress` lookup.

**Phân tích:** Positive JVM cache, stale policy hoặc resolver/OS cache là giả thuyết chính. Xác minh `Security.getProperty` và thời gian cache theo JDK đang chạy; đo lookup cùng JVM. Nếu chỉ socket còn dùng A thì kiểm tra pool trước.

### Tình huống F — Stale cache che một đợt DNS SERVFAIL

**Dữ kiện:** Positive TTL=30s, stale TTL được bật ở JDK hỗ trợ; DNS refresh tạm SERVFAIL nhưng app vẫn dùng IP cũ một lúc.

**Phân tích:** Có thể là stale cache giữ positive entry theo chính sách, giúp availability nếu IP cũ vẫn phục vụ. Không tuyên bố DNS không lỗi chỉ vì app chạy được, và không cho rằng stale dùng được vô hạn; so JDK/version/TTL và refresh logs.

### Tình huống G — Đặt JDK TTL nhưng Reactor Netty vẫn giữ DNS khác

**Dữ kiện:** Spring WebClient sử dụng Reactor Netty; operator thêm security property `networkaddress.cache.ttl=0`, nhưng một số tên vẫn bị cache theo behavior Netty.

**Phân tích:** Client có thể dùng asynchronous resolver/cache riêng. Đọc cause chain, Reactor Netty DNS configuration/metrics và client connector. Đừng kết luận security property đã được Java “bỏ qua” khi caller không dùng InetAddress cache.

### Tình huống H — OS resolver thấy IP mới, JVM nhận lỗi cũ

**Dữ kiện:** `getent hosts api.internal.example.test` và `dig` thành công, JVM production lặp UnknownHostException ngay lập tức.

**Phân tích:** Nghi negative cache hoặc resolver path riêng trong JVM/framework. Cần xác định exact hostname, version và query origin; `getent`/dig success **chưa loại trừ** cache trong process.

### Tình huống I — CoreDNS trả SERVFAIL nhưng log chỉ có UnknownHostException

**Dữ kiện:** Lỗi JVM UnknownHostException; resolver logs có SERVFAIL với đúng hostname/time, không có NXDOMAIN.

**Phân tích:** Lỗi tên không phân giải được không đồng nghĩa name “không tồn tại”. Điều tra CoreDNS upstream/forwarding, private zone và DNS transport. Không sửa Service name hay authoritative record khi sự kiện thật là SERVFAIL.

### Tình huống J — DNS egress policy chặn UDP/TCP 53

**Dữ kiện:** Pod web bị NetworkPolicy egress isolation; không cho traffic tới cluster resolver; DNS query timeout. Pod debug khác labels resolve được.

**Phân tích:** Một Pod khác hoạt động không chứng minh web được phép. Đối chiếu policy labels, resolver IP và DNS flows từ đúng Pod. Cần rule tối thiểu qua owner, không xóa policy để thử.

### Tình huống K — /etc/hosts ghi đè DNS

**Dữ kiện:** `dig` trả `10.80.2.30`, `getent` và Java trả `10.80.2.20`. Trong container có entry `/etc/hosts` cho hostname.

**Phân tích:** OS hosts/NSS và Java resolver path có thể dùng hosts override; `dig` chỉ hỏi DNS. Kiểm tra Pod spec `hostAliases` và hosts file; không kết luận InetAddress TTL=-1 nếu chưa xác minh hosts precedence.

### Tình huống L — AAAA có nhưng đường IPv6 không chạy

**Dữ kiện:** DNS A/AAAA hợp lệ, app Java ưu tiên IPv6 destination `2001:db8:80::20` nhưng IPv6 route không có. Browser tự fallback IPv4.

**Phân tích:** Có thể là IPv6 TCP/connect issue chứ không phải UnknownHostException. Đọc actual selected IP, IPv6 source route, client fallback behavior và family preference flags; không tự đặt JDK IPv4-only toàn hệ thống.

### Tình huống M — HTTP/2 connection pool vẫn dùng backend IP cũ

**Dữ kiện:** Mỗi lần DnsProbe chạy trong JVM test đều trả IP mới B, nhưng production HTTP/2 requests vẫn tới IP A.

**Phân tích:** Pooled TCP connection tới A có thể vẫn đang được reuse. Cần quan sát remote socket IP/connection lifetime và HTTP client pool; không suy JDK cache đang sai từ destination của một connection đã tạo trước.

### Tình huống N — UnknownHostException thuộc proxy hostname

**Dữ kiện:** API target DNS tốt. Stack trace nêu `proxy.corp.example.test` chứ không phải `api.internal.example.test`.

**Phân tích:** App có HTTP proxy outbound; lookup fail ở **proxy**. Xem effective proxy config/NO_PROXY và DNS của proxy, không thay API Service record. Proxy hostname cũng có thể do môi trường/SDK cấu hình.

### Tình huống O — Đặt nhầm -Dnetworkaddress.cache.ttl=0

**Dữ kiện:** JVM command line có `-Dnetworkaddress.cache.ttl=0`. `System.getProperty` in `0`, `Security.getProperty` null; người vận hành nghĩ đã tắt cache.

**Phân tích:** Đó là **system property** đặt sai kho; Java InetAddress cache TTL là **security property**. Dùng security file override/cơ chế chuẩn cho deployment có phê duyệt, đo runtime effective behavior. Không dùng internal `sun.net.*` như cách portable.

### Tình huống P — TLS certificate fail bị ghi nhầm là DNS

**Dữ kiện:** App đã resolve IP, TCP connect thành công; sau đó `SSLHandshakeException: No subject alternative DNS name matching ...`.

**Phân tích:** Lỗi xảy ra **sau DNS**, ở TLS hostname verification. Không giảm DNS TTL hoặc restart CoreDNS. Xem SNI, certificate SAN, trust store, gateway TLS routing và proxy config.

### Tình huống Q — Chỉ một replica gặp lỗi

**Dữ kiện:** Ba replicas cùng image/Service; replica `web-7a` UnknownHostException, `web-7b` và `web-7c` resolve được.

**Phân tích:** So start time, DNS lookup đầu, node/Pod resolv.conf, NetworkPolicy labels, resolver instance, JDK args và client framework. Negative cache process-local là khả năng nhưng node-specific DNS issue cũng hợp lý; không thay global resolver khi chưa loại trừ.

### Tình huống R — PCAP không thấy DNS query, người điều tra kết luận JVM cache

**Dữ kiện:** tcpdump trên Pod eth0 không thấy UDP/53, app có UnknownHostException; trong Pod, resolver được cài qua local stub hoặc Netty custom DoH.

**Phân tích:** Capture sai interface/protocol hoặc cache ở tầng khác đều có thể giải thích. Kiểm tra actual resolver path, DoT/DoH/proxy, local loopback, capture drops và exception time. **Không thấy packet ở một điểm không chứng minh cache trong JVM**.

## 18. Hai mươi bài tập tự đánh giá có đáp án

### Bài 1 — UnknownHostException có nghĩa NXDOMAIN không?

JVM ném `UnknownHostException`. Có chắc DNS authoritative trả NXDOMAIN?

**Đáp án:** không. Có thể do tên sai, DNS timeout/SERVFAIL, resolver failure, search path, negative cache hoặc custom resolver. Cần DNS question/RCODE và cause chain.

### Bài 2 — Positive TTL 0

`networkaddress.cache.ttl=0` trong security config có ý nghĩa gì?

**Đáp án:** không lưu positive result cho các lần lookup tiếp theo trong cơ chế InetAddress cache áp dụng policy ấy. Không vô hiệu hóa OS/recursive/framework DNS caches hoặc HTTP connection pooling.

### Bài 3 — Positive TTL -1

`networkaddress.cache.ttl=-1` có ý nghĩa gì?

**Đáp án:** cache kết quả thành công lâu dài/không tự hết hạn theo TTL; có rủi ro bám IP cũ nếu records đổi. Không mặc định mọi JDK có setting này.

### Bài 4 — Negative TTL mặc định

Tài liệu JDK hiện đại thường nêu negative TTL mặc định bao lâu?

**Đáp án:** khoảng 10 giây trong tài liệu Oracle/JDK; phải kiểm tra runtime/security config chính xác nếu đang quy nguyên nhân sản xuất.

### Bài 5 — Negative TTL 0

Nếu đặt `networkaddress.cache.negative.ttl=0`, có chắc giảm lỗi DNS không?

**Đáp án:** không. Nó tắt negative cache ở lớp JVM áp dụng, có thể làm tăng DNS queries trong outage và không sửa resolver/NXDOMAIN gốc.

### Bài 6 — Stale TTL dùng khi nào?

JDK hỗ trợ stale: positive TTL hết, refresh thất bại, stale entry còn hạn. JVM có thể dùng gì?

**Đáp án:** có thể dùng IP positive cũ theo stale policy, không phải dùng một kết quả negative làm IP. Stale có trade-off giữa khả dụng và IP lỗi thời.

### Bài 7 — -Dnetworkaddress.cache.ttl=30 đúng không?

Lệnh `java -Dnetworkaddress.cache.ttl=30 -jar app.jar` có phải cách chuẩn đặt Java security TTL?

**Đáp án:** không. Cache TTL là security property; dùng security config/override hoặc cơ chế `Security.setProperty` đúng giai đoạn và đã xác minh, không nhầm với system property.

### Bài 8 — java.security.properties

`-Djava.security.properties=/opt/dns.security` có vai trò gì?

**Đáp án:** chỉ định file security properties bổ sung khi khởi động, khác với `-Dnetworkaddress.cache.ttl`. File cần được quản lý và có quyền phù hợp; rollout production là change.

### Bài 9 — Hai dấu bằng

Vì sao không tự dùng `-Djava.security.properties==/opt/dns.security`?

**Đáp án:** dạng double-equals có thể thay thế **toàn bộ master security properties**, ảnh hưởng cài đặt bảo mật khác; không cần thiết để chỉnh riêng DNS TTL.

### Bài 10 — Security.getProperty null

`Security.getProperty("networkaddress.cache.ttl")` trả null. JVM có TTL=0 không?

**Đáp án:** không. Null có thể chỉ là không có explicit property; JDK vẫn có default implementation-dependent.

### Bài 11 — dig OK, JVM vẫn lỗi

`dig api.internal.example.test` trả A, JVM production UnknownHostException. Có kết luận DNS của JVM tốt không?

**Đáp án:** chưa. `dig` không đi qua cùng JVM cache, có thể dùng resolver/view khác. Cần đo trong JVM hoặc cùng client resolver.

### Bài 12 — JVM mới và cũ khác nhau

JVM mới resolve được nhưng JVM cũ lỗi. Chắc chắn negative cache?

**Đáp án:** chưa. Có thể khác DNS/OS config, JDK args, framework resolver, connection pool, node, proxy. Negative cache là giả thuyết cần timeline đối chứng.

### Bài 13 — Connection pool và TTL

DNS đã trả IP B; HTTP client còn dùng TCP connection tới IP A. Có nhất thiết JVM positive TTL chưa hết?

**Đáp án:** không. Pooled socket được tạo trước vẫn có thể dùng A mà không resolve lại.

### Bài 14 — Netty và JDK cache

Spring WebClient dùng Netty DNS resolver riêng. Đổi JDK `networkaddress.cache.ttl` có đảm bảo đổi Netty cache?

**Đáp án:** không. Cần xem Reactor Netty resolver config/version, TTL và client connector thực.

### Bài 15 — Không thấy DNS packets

App có UnknownHostException, eth0 pcap không thấy UDP/53. Có chứng minh negative JVM cache?

**Đáp án:** không. Có thể OS cache, /etc/hosts, loopback, DoH/DoT, custom resolver, DNS TCP/53, wrong interface hoặc capture drops.

### Bài 16 — Kubernetes short name

Pod ở `billing` gọi `api`, Service ở `shop`. Tên nào nên thử?

**Đáp án:** `api.shop.svc.cluster.local` theo cluster domain thực; xem resolv.conf và search/ndots của đúng source Pod.

### Bài 17 — NXDOMAIN của search suffix

PCAP có NXDOMAIN cho `api.shop.svc.cluster.local`, nhưng một query khác cho tên tuyệt đối trả IP. Có thể kết luận lookup chung thất bại?

**Đáp án:** không. Resolver có thể thử nhiều candidates; cần ghép sequence, final answer và caller behavior.

### Bài 18 — IPv6 connection fail

DNS A/AAAA thành công, client Java chọn AAAA không có IPv6 route. Đây là DNS UnknownHostException chắc chắn không?

**Đáp án:** không. Lookup đã thành công; lỗi có thể ở connect/routing/timeout. Kiểm tra selected remote IP và client fallback.

### Bài 19 — SSLHandshakeException

Hostname đã được resolve và TCP established, nhưng TLS certificate SAN không khớp. Có cần sửa DNS TTL?

**Đáp án:** chưa. Đây là lỗi TLS identity/hostname/SNI trong handshake; so server certificate và endpoint routing.

### Bài 20 — Chọn bước tiếp theo

Một replica báo UnknownHostException liên tục, các replicas khác khỏe. Operator đề nghị restart mọi Pods và tắt CoreDNS cache. Cách tiếp cận phù hợp?

**Đáp án:** thu stack trace/timestamp, xác định JVM/framework resolver, so security properties, Pod DNS config/node, JVM lookup với DNS/OS cùng cửa sổ, negative/positive cache timeline. Chỉ thay cấu hình hoặc restart canary có owner, approval, baseline và rollback.

## 19. Thực hành tổng hợp: tên miền vừa có record nhưng một JVM vẫn UnknownHostException

Giả sử hệ thống có ba replicas chạy Java trong namespace `shop`. Dịch vụ `payments.shop.svc.cluster.local` được tạo lúc 02:10:05 UTC, nhưng replica `web-7a` vẫn báo UnknownHostException trong vài giây. Các bản ghi minh họa:

~~~text
02:10:00.050Z  web-7a first lookup payments.shop.svc.cluster.local
                 -> UnknownHostException

02:10:05.000Z  Kubernetes Service payments created
                 ClusterIP 10.96.40.25

02:10:06.010Z  query từ một toolbox Pod -> A 10.96.40.25

02:10:07.150Z  web-7a request -> UnknownHostException

02:10:11.200Z  web-7a request -> resolves 10.96.40.25; TCP connect OK

02:10:12.000Z  web-7b first lookup -> 10.96.40.25; HTTP 200
~~~

### 19.1. Đọc timeline mà không đoán ngay cache TTL

| Bằng chứng | Quan sát | Điều chứng minh | Điều chưa chứng minh |
| --- | --- | --- | --- |
| O1 | web-7a UHE trước Service creation | Java không xác định được địa chỉ trong request đó | DNS RCODE nào đã trả |
| C1 | Service ClusterIP được tạo | Kubernetes control-plane object tồn tại lúc 02:10:05 | CoreDNS mọi node đã đồng bộ |
| O2 | Toolbox Pod DNS trả A lúc 02:10:06 | Resolver path của toolbox có địa chỉ | JVM web-7a đã làm lookup mới |
| O3 | web-7a UHE lúc 02:10:07 | Cùng instance còn phân giải không ra | Positive/negative cache chắc là nguyên nhân |
| O4 | web-7a thành công lúc 02:10:11 | JVM/client đã phục hồi trong cửa sổ này | TTL chính xác hay số DNS queries |
| O5 | web-7b thành công từ đầu | Replica khác có path tốt | web-7a cùng resolver/cache/pod context |

Giả thuyết **H1:** JDK negative cache (ví dụ TTL khoảng 10 giây) lưu failure đầu tiên.

Giả thuyết **H2:** Reactor Netty/custom client cache failure theo TTL/backoff riêng.

Giả thuyết **H3:** Pod/node resolver của web-7a được cập nhật muộn hơn toolbox, hoặc query theo search suffix khác.

Cả ba có thể phù hợp với một phần timeline. Cần thêm dữ liệu phân biệt.

### 19.2. Phép kiểm ít tác động theo thứ tự

1. Lấy **full cause chain** từ `web-7a` trong cửa sổ lỗi, xác định `InetAddress` hay `io.netty.resolver.dns` và hostname chính xác.
2. Ghi **Pod UID/node, container image/JDK vendor/version, DNS policy và resolv.conf** của web-7a.
3. Thu **security TTL effective** hoặc thông số resolver riêng từ config/metrics đang có, phân biệt `System.getProperty` và `Security.getProperty`.
4. So query/RCODE trong CoreDNS/NodeLocal logs nếu có và được phép; xem logs ở **đúng resolver path**, không chỉ một toolbox Pod.
5. Nếu cần đo behavior, dùng **một JVM test trong lab/canary** có cùng JDK/config; thử hostname dành riêng test để không làm thay production DNS.
6. So recovery time với TTL/negative cache window và event propagation; ghi các nguồn có thể khác clock.
7. Chỉ khi có bằng chứng, đề xuất rollout security/Netty DNS TTL/retry policy ở **một canary**, theo dõi DNS QPS, UHE rate, connection failures và load.

### 19.3. Một kết luận có thể kiểm chứng

> Trong cửa sổ 02:10–02:11 UTC, `web-7a` có UnknownHostException đầu tiên trước khi Service `payments` tồn tại; sau khi Service được tạo, một DNS query từ toolbox trả IP, nhưng web-7a tiếp tục lỗi trong vài giây và sau đó phục hồi. Điều này **phù hợp với negative caching hoặc resolver propagation khác giữa các nguồn**, nhưng hiện chưa xác định cache nào do thiếu log câu hỏi DNS/cause chain của đúng client. Bước tiếp theo là xác định resolver của web-7a và đối chiếu negative TTL/runtime logs; chưa restart mọi Pods hoặc tắt CoreDNS caching.

### 19.4. Nếu bằng chứng cho thấy ngược lại?

Nếu `web-7a` hỏi DNS sau Service creation và CoreDNS trả **SERVFAIL** mỗi lần, cache âm trong JVM có thể là **hậu quả** nhưng root cause gần nhất là upstream DNS/CoreDNS. Nếu Java đã resolve IP đúng rồi TCP connect timeout, chuyển sang **network path/backend** thay vì tiếp tục chỉnh TTL. Nếu một Netty resolver riêng trả failure dù InetAddress probe thành công, điều tra **Netty config/cache**, không quy JDK TTL.

## 20. Mẫu biên bản điều tra UnknownHostException

~~~text
Incident ID / người thu thập / UTC:
Triệu chứng và lỗi nguyên văn (full exception cause chain đã che):
Hostname/URI/port thật sự từ app, HTTP proxy nếu có:
Source service/instance/Pod UID/node/namespace:
JDK vendor, java.version, runtime image digest, process start time:
Client library và phiên bản (JDK HttpClient/Netty/OkHttp/gRPC...):
Resolver implementation đang được client dùng:
JVM Security.getProperty TTL positive/negative/stale:
JVM System.getProperty và các -D flags liên quan:
java.security file và java.security.properties override:
Khả năng stale cache theo JDK/version:
Lần lookup success/failure đầu tiên trong cùng JVM:
Khoảng thời gian các failures/refresh/recovery:
DNS hostname chính xác, A/AAAA/query type, search/ndots:
Pod/host /etc/resolv.conf, /etc/hosts, NSS/Windows DNS cache:
Resolver IP thực, CoreDNS/NodeLocal/recursive upstream:
DNS RCODE (NXDOMAIN/NODATA/SERVFAIL/REFUSED/timeout):
Query timestamps, DNS TTL tại resolver nếu đã biết:
Kết quả getent / dig / Java probe (ghi đúng mỗi lớp):
Các khác biệt giữa Pod nguồn và Pod debug đối chứng:
Actual selected IPv4/IPv6 remote IP và TCP socket state:
HTTP/TLS/gRPC client, proxy/sidecar, connection pool lifetime:
DNS logs/metrics, packet capture point/filter/drops nếu có:
Application and backend logs, retry/backoff/deadline:
Observed O1/O2/O3 có nguồn và timestamp:
Configured C1/C2 có nguồn và timestamp:
Hypothesis H1/H2, bằng chứng ủng hộ và bác bỏ:
Giới hạn: chưa có in-process lookup, cache state, DNS logs?:
Phép đo tiếp theo ít tác động nhất:
Nếu đổi TTL/retry/resolver: owner, approval, canary, rollback:
Kết luận đúng phạm vi, mức độ tin cậy và điều chưa biết:
~~~

### 20.1. Đánh dấu mức độ tin cậy

- **O — Observed:** bản ghi thực đã thu ở đúng nguồn/thời điểm, ví dụ JVM log UnknownHostException hoặc DNS response SERVFAIL có query name.
- **C — Configured:** file security property, DNSPolicy, CoreDNS config, Service DNS name, connection pool settings đang được khai báo. Cấu hình có thể chưa được JVM đọc/áp dụng.
- **H — Hypothesis:** negative cache, stale cache, framework cache, DNS propagation delay hoặc proxy hostname failure đang nghi vấn.

**Không nâng H thành O** chỉ vì một phép restart làm triệu chứng hết. Đừng gọi “JVM cache DNS 30 giây” nếu chưa xác định JDK version/default/explicit config.

### 20.2. Mốc thời gian cần lưu rõ ràng

Phân biệt **request start**, **lần lookup thực**, **DNS query/response**, **TTL lúc record được quan sát**, **thời điểm DNS update**, **JVM recovery** và **HTTP/TCP connection reuse**. Log ingestion có thể chậm; timestamp giữa nodes có clock skew. Ghi khoảng sai số thay vì đòi millisecond accuracy giả tạo.

## 21. Thiết kế cache TTL và vận hành an toàn

### 21.1. Trade-off giữa thời gian phục hồi và truy vấn DNS

| Cấu hình/cache behavior | Lợi ích có thể có | Rủi ro cần cân nhắc |
| --- | --- | --- |
| Positive TTL ngắn | Nhận IP backend mới nhanh hơn khi có lookup mới | Tăng DNS query load/cache misses |
| Positive TTL dài | Giảm lookup overhead khi endpoints ổn định | Bám IP đã đổi lâu; phụ thuộc pool lifetime |
| Negative TTL ngắn | Phục hồi nhanh hơn sau khi tên/record vừa được sửa | Có thể tăng query storms trong DNS incident |
| Negative TTL dài | Giảm lặp lookup thất bại khi DNS thực sự lỗi | Kéo dài UnknownHostException sau khi DNS phục hồi |
| Stale caching bật | Có thể duy trì địa chỉ hoạt động khi resolver tạm lỗi | Gửi tới IP cũ/đã thu hồi nếu backend đổi |
| HTTP pool lifetime dài | Tiết kiệm TCP/TLS handshakes | Tiếp tục dùng endpoint IP cũ sau DNS cutover |
| Aggressive retries | Có thể cứu lỗi ngắn ngẫu nhiên | Khuếch đại DNS/load, latency và backend pressure |

Không có một bộ TTL phù hợp mọi service. Cần xét **DNS authoritative TTL, expected failover, recursive cache behavior, frontend/LB design, traffic rate, client retry budget và sự an toàn của IP reuse**.

### 21.2. Cấu hình theo môi trường thay vì chỉnh global JDK bừa bãi

Nếu tổ chức có nhiều Java services với nhu cầu DNS khác nhau, thay `$JAVA_HOME/conf/security/java.security` toàn host/image có thể ảnh hưởng hàng loạt workloads. Hãy cân nhắc **cấu hình scoped cho từng JVM qua file security bổ sung** hoặc framework resolver config được hỗ trợ, có quản lý phiên bản. Không tự sửa master security file trên production hoặc dùng Java internal flags không portable.

### 21.3. Thử nghiệm canary có câu hỏi đo được

Ví dụ điều chỉnh **negative TTL** từ một giá trị cao xuống một giá trị thấp hơn: phải ghi baseline UHE rate, DNS query rate, resolver CPU/latency, startup success và time-to-recovery. Rollout một canary, không thay đồng thời positive TTL, stale TTL và retry policy khiến không biết yếu tố nào có tác dụng.

### 21.4. Lưu ý về security

DNS cache không phải firewall; giảm TTL không chữa lỗi peer certificate, hostname verification, policy hoặc DNS poisoning. Đừng bypass TLS verification chỉ vì record DNS đổi. DNS query names, proxy URLs, JVM command-line flags và certificate details có thể chứa thông tin nội bộ; giới hạn người xem logs/pcaps, che tokens, passwords và private endpoints trong báo cáo.

### 21.5. Không tạo DNS query storm để “ép cache refresh”

Dùng vòng lặp truy vấn hàng nghìn lần/giây không bắt buộc làm cache JVM hết hạn, và có thể gây thêm DNS outage. Thử với **ít request, timeout rõ, mốc thời gian biết trước**, có thể chọn một hostname lab riêng để quan sát TTL.

## 22. Checklist trước khi kết luận lỗi DNS của Java

- [ ] Tôi ghi nguyên văn UnknownHostException và nested cause chain.
- [ ] Tôi xác định đúng hostname/URI và không nhầm URL với hostname.
- [ ] Tôi biết exception xảy ra ở InetAddress, Netty/custom DNS hay HTTP proxy.
- [ ] Tôi ghi JDK vendor, version, image, Pod/VM/PID và start time.
- [ ] Tôi kiểm tra service có A/AAAA và tên/namespace/search suffix đúng.
- [ ] Tôi không gọi mọi UnknownHostException là authoritative NXDOMAIN.
- [ ] Tôi phân biệt NXDOMAIN, NOERROR/NODATA, SERVFAIL, REFUSED và timeout.
- [ ] Tôi đọc /etc/hosts, NSS/resolv.conf hoặc Windows DNS Client context ở đúng nguồn.
- [ ] Tôi không xem dig thành công là JVM cache đã được refresh.
- [ ] Tôi phân biệt JVM positive/negative/stale cache với OS/recursive caches.
- [ ] Tôi biết `networkaddress.cache.ttl` là Java security property.
- [ ] Tôi biết `networkaddress.cache.negative.ttl` điều khiển cache lookup fail ở InetAddress.
- [ ] Tôi không đặt TTL bằng `-Dnetworkaddress.cache.ttl` rồi tin đã có tác dụng.
- [ ] Tôi phân biệt `System.getProperty` và `Security.getProperty`.
- [ ] Tôi không suy Security.getProperty=null là TTL=0.
- [ ] Tôi kiểm tra stale.ttl chỉ khi JDK/runtime hỗ trợ.
- [ ] Tôi không dùng double-equals `java.security.properties==` để chỉnh riêng DNS.
- [ ] Tôi không dùng `sun.net.inetaddr.ttl` như API chuẩn portable.
- [ ] Tôi kiểm tra framework resolver và HTTP connection pool riêng.
- [ ] Tôi ghi DNS query/response timestamp và đúng resolver path.
- [ ] Tôi phân biệt Pod debug khác labels/NetworkPolicy với Pod nguồn.
- [ ] Tôi không coi không có DNS packets trên một NIC là bằng chứng cache trong JVM.
- [ ] Tôi kiểm tra capture filter/interface/collector drops nếu dùng pcap.
- [ ] Tôi xác định IPv4/IPv6 address family và remote socket IP thật.
- [ ] Tôi không nhầm DNS lookup thành công với TCP/TLS/HTTP success.
- [ ] Tôi không restart mọi replicas hoặc flush OS caches khi chưa có bằng chứng.
- [ ] Tôi không sửa authoritative DNS/CoreDNS chỉ để thử một giả thuyết.
- [ ] Tôi dùng probe giới hạn trong lab/canary, tránh DNS query storms.
- [ ] Tôi không in JVM command lines có credentials ra ticket công khai.
- [ ] Tôi phân biệt observed/configured/hypothesis và nêu điều chưa biết.
- [ ] Mọi thay đổi TTL/resolver/pool/retry đều có owner, approval, baseline và rollback.

## 23. Kết luận và tài liệu tham khảo

**Kết luận bài học:** `UnknownHostException` cho biết **Java client không lấy được địa chỉ IP hợp lệ cho hostname tại thời điểm và theo resolver path của chính client đó**, không tự xác định authoritative DNS đã NXDOMAIN. Kết quả **từ `InetAddress`** có thể bị positive cache, negative cache hoặc — ở JDK hỗ trợ — stale cache chi phối. Các cache trong OS/recursive DNS/Netty và HTTP connection pool có thể làm dữ liệu quan sát khác nhau giữa shell, JVM mới và tiến trình sản xuất. Việc phân biệt `Security.getProperty` với `System.getProperty`, ghi đúng **JDK version, hostname, resolver, timestamp và selected IP**, rồi đối chiếu DNS lookup với TCP/TLS/HTTP theo từng tầng sẽ giúp khoanh vùng nguyên nhân **mà không thay đổi cấu hình theo phỏng đoán**.

### 23.1. Nguồn tra cứu chính thức

Các tài liệu sau hữu ích khi xác minh **phiên bản Java** và chính sách cache áp dụng, vì cấu hình và hỗ trợ stale/resolver providers thay đổi theo JDK:

1. **Java SE 25 — InetAddress API, caching:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html
2. **Java SE 25 — Networking Properties, Address Cache:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/doc-files/net-properties.html
3. **Java SE 25 — Security Properties File:** https://docs.oracle.com/en/java/javase/25/security/security-properties-file.html
4. **Java SE 25 — UnknownHostException API:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/UnknownHostException.html
5. **Java SE 25 — InetAddressResolverProvider SPI:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html

Các liên kết phản ánh một **phiên bản tham chiếu**. Khi làm việc với JDK 8/11/17/21 hoặc các bản phân phối khác, hãy mở đúng phiên bản tài liệu và kiểm tra effective runtime trước khi thay TTL.




