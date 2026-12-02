# RemoteIpValve và ranh giới tin cậy của proxy

Khi một ứng dụng Java chạy trên Apache Tomcat đứng sau Nginx, Apache httpd, CDN hoặc load balancer, kết nối TCP mà Tomcat nhận được thường đến từ **proxy gần nhất**, không phải từ trình duyệt hoặc API client ban đầu. Nếu chỉ dựa vào kết nối này, `request.getRemoteAddr()` sẽ thấy IP của proxy, còn `request.getScheme()` và `request.isSecure()` có thể phản ánh chặng HTTP nội bộ thay vì HTTPS do người dùng thực sự truy cập.

Các proxy thường truyền thêm `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host` và `X-Forwarded-Port`. Tuy nhiên, đó vẫn chỉ là **HTTP headers**, có thể bị client bên ngoài giả mạo nếu tầng proxy không lọc và chuẩn hóa. Tomcat cung cấp `org.apache.catalina.valves.RemoteIpValve` để diễn giải thông tin đã được proxy đáng tin gửi và cập nhật những giá trị mà Servlet đọc được.

Mục tiêu của bài học là hiểu cả **cơ chế chuyển đổi địa chỉ/scheme** lẫn **ranh giới tin cậy**. Một cấu hình đúng giúp ghi log IP client, tạo redirect HTTPS và áp dụng policy chính xác; một cấu hình quá rộng có thể dẫn tới giả mạo IP, vượt qua hạn chế theo IP, tạo liên kết độc hại hoặc quyết định sai về cookie và kết nối bảo mật.

Các ví dụ phù hợp với **Apache Tomcat 11.0.x**, dựa trên tài liệu Configuration Reference 11.0.29. Chúng minh họa địa chỉ IP và domain giả định; khi triển khai thật phải thay bằng địa chỉ proxy, CIDR, DNS và chính sách mạng đã được xác minh.

## 1. Ba loại địa chỉ cần phân biệt

### 1.1. Địa chỉ của TCP peer

Tomcat trực tiếp nhận kết nối từ proxy hoặc load balancer gần nhất. Ví dụ:

```text
Client                  Reverse proxy                Tomcat
203.0.113.42 ---TLS---> 10.24.1.10 ---HTTP:8080---> 10.24.0.15
                          |
                          +--> X-Forwarded-For: 203.0.113.42
                               X-Forwarded-Proto: https
```

Nếu chưa xử lý forwarded headers, giá trị được Tomcat đọc từ socket thường giống:

```text
request.getRemoteAddr() = "10.24.1.10"
request.getScheme()     = "http"
request.isSecure()      = false
request.getServerPort() = 8080 hoặc giá trị theo Connector/Host
```

IP `10.24.1.10` là **TCP peer** của Tomcat, thường chính là reverse proxy. Đây là bằng chứng dựa trên kết nối mạng thực tế trong topology này, khác với một giá trị do client gửi trong HTTP header.

### 1.2. Địa chỉ client đã được proxy xác minh

Sau khi một proxy đáng tin cung cấp header đã chuẩn hóa và RemoteIpValve xử lý thành công:

```text
request.getRemoteAddr() = "203.0.113.42"
request.getScheme()     = "https"
request.isSecure()      = true
request.getServerPort() = 443
```

Địa chỉ `203.0.113.42` lúc này được **suy ra từ chuỗi proxy**. Nó có thể đại diện cho browser/client, hoặc cho một proxy ngoài ranh giới tin cậy nếu request đã đi qua nhiều hop và Tomcat không thể xác minh sâu hơn.

Đừng nhầm `getRemoteAddr()` sau RemoteIpValve với “IP phần cứng cuối cùng của người dùng”: NAT, mạng doanh nghiệp, VPN, CDN, carrier gateway hoặc proxy không tin cậy vẫn có thể nằm ở phía trước.

### 1.3. Host, scheme và port công khai

Một request có thể có ba nhóm thông tin khác nhau:

| Thuộc tính Servlet | Khi Tomcat nhận trực tiếp từ browser | Sau proxy TLS termination |
|---|---|---|
| `getRemoteAddr()` | IP của peer trực tiếp | IP proxy nếu chưa xử lý; client/proxy ngoài trust boundary sau RemoteIpValve |
| `getScheme()` | `http` hoặc `https` của kết nối | Có thể là `http` nội bộ nếu chưa xử lý |
| `isSecure()` | Chỉ trạng thái an toàn do container nhận biết | Cần thông tin scheme đáng tin hoặc TLS trực tiếp |
| `getServerName()` | Host được xác định từ request/Connector | Có thể cần host public đã được proxy xác minh |
| `getServerPort()` | Cổng đích theo container | Có thể cần 443 thay vì cổng nội bộ 8080 |
| `getLocalAddr()/getLocalPort()` | Giao diện lắng nghe nội bộ | Không tự trở thành địa chỉ public |
| `getRemoteHost()` | Tên/IP remote theo tùy chọn DNS lookup | Được RemoteIpValve điều chỉnh cùng địa chỉ remote phù hợp |

Các thông tin này ảnh hưởng đến URL redirect, tạo absolute link, cookie security, log, phân quyền dựa trên IP và một số thành phần phát hiện HTTPS.

## 2. RemoteIpValve có nhiệm vụ gì?

### 2.1. Là một Valve của Catalina

`RemoteIpValve` là thành phần trong request-processing pipeline của Catalina. Nó có thể đặt ở `Engine`, `Host` hoặc `Context`; Tomcat cho biết **thường đặt ở Engine** để xử lý sớm cho toàn bộ Host/Context bên dưới.

Khác với việc Servlet tự gọi `request.getHeader("X-Forwarded-For")`, Valve có thể cập nhật biểu diễn request trong container để các thành phần phía sau thấy địa chỉ, scheme và port đã được xác định.

RemoteIpValve có hai nhóm chức năng:

1. **Remote IP:** phân tích chuỗi địa chỉ qua header như `X-Forwarded-For`, đối chiếu các hop với danh sách proxy được phép tin cậy.
2. **Scheme/host/port:** lấy thông tin kết nối công khai qua những header được cấu hình như `X-Forwarded-Proto`, `X-Forwarded-Host` và `X-Forwarded-Port`.

### 2.2. Nó không làm những việc gì?

RemoteIpValve **không**:

- Tự mở TLS giữa client và proxy.
- Tự xác minh client bằng certificate hoặc JWT.
- Thay thế firewall, security group hay network ACL.
- Tự chặn Internet kết nối trực tiếp vào cổng Tomcat.
- Tự làm sạch header được client gửi ở proxy đầu tiên.
- Bảo đảm mọi địa chỉ trong chuỗi XFF đều đúng sự thật.
- Tự sửa session affinity, sticky cookie hay thuật toán cân bằng tải.
- Tự kiểm tra giá trị Host public thuộc domain được tổ chức cho phép.
- Tự cấp quyền vào endpoint admin chỉ vì IP có vẻ nội bộ.
- Tự đồng bộ access log của mọi proxy trong cụm.

Thực tế quan trọng nhất: **RemoteIpValve chỉ an toàn khi chuỗi proxy và các forwarded headers đã được thiết lập ranh giới tin cậy đúng cách**.

### 2.3. Khác biệt giữa RemoteIpValve và RemoteIpFilter

Tomcat còn có `org.apache.catalina.filters.RemoteIpFilter` cho ứng dụng Servlet. Cả hai chia sẻ ý tưởng xử lý forwarded request, nhưng phạm vi khác nhau:

| Tiêu chí | RemoteIpValve | RemoteIpFilter |
|---|---|---|
| Cấu hình | `server.xml`, Catalina Valve | `web.xml` hoặc filter config |
| Phạm vi | `Engine`/`Host`/`Context` | Một hoặc nhiều URL trong web application |
| Thời điểm | Trước Servlet/filter trong container pipeline phù hợp | Trong filter chain của ứng dụng |
| Dùng chung nhiều WAR | Thuận lợi khi đặt Engine/Host | Mỗi WAR cần cấu hình riêng |
| Khả năng ảnh hưởng các Valve theo IP | Có, nếu đặt đúng thứ tự | Không tự thay thế một Valve đã chạy sớm hơn |
| Quyền quản trị cần thiết | Thường do Tomcat operator quản lý | Có thể do ứng dụng quản lý |

Không bật cả hai lên cùng một request trừ khi có lý do cụ thể và đã kiểm thử, vì có thể xảy ra diễn giải header hai lần hoặc tạo kết quả khác mong đợi.

## 3. Forwarded headers là dữ liệu chưa được tin cậy

### 3.1. Những header thường gặp

| Header | Mục đích | Tomcat RemoteIpValve |
|---|---|---|
| `X-Forwarded-For` | Danh sách IP client và các proxy đã đi qua | `remoteIpHeader`, mặc định `x-forwarded-for` |
| `X-Forwarded-By` | Danh sách proxy đã được xử lý/tin cậy | `proxiesHeader`, mặc định `x-forwarded-by` |
| `X-Forwarded-Proto` | Scheme của kết nối ở phía client/proxy | `protocolHeader`, mặc định `X-Forwarded-Proto` |
| `X-Forwarded-Host` | Host public client sử dụng | `hostHeader`, **mặc định không dùng** |
| `X-Forwarded-Port` | Port public | `portHeader`, **mặc định không dùng** |
| `Forwarded` (RFC 7239) | Dạng chuẩn như `for=...;proto=...;host=...` | Không tự đồng nghĩa với cách parse XFF đơn thuần |

Chữ hoa/chữ thường trong tên header HTTP là không phân biệt. Nhưng **giá trị và định dạng** của chúng cần đúng như Valve mong đợi.

### 3.2. Ví dụ chuỗi X-Forwarded-For

```http
X-Forwarded-For: 203.0.113.42, 198.51.100.20, 10.24.1.11
```

Theo convention phổ biến, địa chỉ bên trái xuất hiện sớm hơn trong chuỗi các hop và địa chỉ bên phải xuất hiện muộn hơn. Nhưng một client hoặc proxy không đáng tin có thể tự gửi giá trị bất kỳ; vì vậy **không chọn ngay phần tử ngoài cùng bên trái rồi coi đó là IP thật**.

Không viết logic:

```java
// Sai: tin ngay phần tử đầu tiên mà client có thể tự chèn.
String clientIp = request.getHeader("X-Forwarded-For").split(",")[0];
```

Cách này bỏ qua mọi ranh giới tin cậy và không xử lý IPv6, header thiếu, header lặp hay giá trị giả.

### 3.3. Kịch bản giả mạo

Kẻ tấn công gửi request trực tiếp tới public proxy:

```http
GET /admin HTTP/1.1
Host: orders.example.test
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: admin.internal.example.test
X-Forwarded-Port: 443
```

Nếu proxy giữ nguyên header này và backend tin mù quáng, ứng dụng có thể tưởng request đến từ localhost hoặc domain nội bộ.

Hậu quả có thể gồm:

- Vượt qua allowlist IP áp dụng không đúng.
- Làm sai rate limit theo IP.
- Ghi sai audit log và attribution.
- Tạo redirect/password reset link tới hostname do attacker chọn.
- Nhầm request HTTP thành HTTPS.
- Làm sai logic chọn cookie, HSTS hoặc URL external.

**Chỉ tin header do proxy đáng tin tạo ra sau khi proxy đã xóa/ghi đè header từ nguồn không tin cậy.**

## 4. Ranh giới tin cậy bắt đầu từ TCP peer

### 4.1. Kiểm tra peer trước khi đọc forwarded headers

Theo tài liệu RemoteIpValve của Tomcat, Valve chỉ xử lý các header forward khi IP của kết nối tới Tomcat khớp danh sách **internal proxies** hoặc **trusted proxies**.

Nếu kết nối tới từ một địa chỉ ngoài danh sách đó, forwarded metadata không được dùng để thay đổi các giá trị request theo quy tắc RemoteIpValve.

```mermaid
flowchart TD
    R[Request đến Connector] --> P{TCP peer thuộc internalProxies hoặc trustedProxies?}
    P -->|Không| N[Không tin thông tin forwarded để sửa request]
    P -->|Có| X[Đọc remoteIpHeader]
    X --> V[Kiểm tra XFF từ phải sang trái]
    V --> H[Chọn client/proxy ngoài ranh giới tin cậy]
    H --> S[Áp dụng protocol/host/port headers đã được proxy kiểm soát]
    S --> A[Servlet và các Valve phía sau thấy request đã điều chỉnh]
    N --> A
```

Vì vậy, một header do client gửi chưa đủ để vượt qua ranh giới — **nếu** proxy danh sách được khai báo chính xác, cổng backend không bị dùng sai và các proxy đầu vào loại bỏ header không tin cậy.

### 4.2. Cổng backend phải đóng với Internet

Kiến trúc production an toàn thường áp dụng:

- Connector Tomcat chỉ bind vào địa chỉ nội bộ phù hợp hoặc loopback khi có local proxy.
- Firewall/security group chỉ cho IP/subnet của reverse proxy kết nối cổng backend.
- Không NAT/port-forward cổng HTTP backend ra Internet.
- Không để ứng dụng khác không đáng tin chạy cùng mạng có thể giả làm proxy.
- Với mạng Kubernetes/containers, kết hợp NetworkPolicy/mesh ACL và nhận diện peer thực tế.
- Nếu quy định bảo mật yêu cầu, dùng TLS/mTLS từ proxy tới Tomcat.

Firewall **bảo vệ quyền gửi header đáng tin tới Tomcat**; RemoteIpValve chỉ diễn giải metadata sau khi kết nối được cho phép.

### 4.3. Không nhầm private IP với proxy đáng tin

Không phải mọi thiết bị thuộc `10.0.0.0/8` hoặc `192.168.0.0/16` đều là load balancer của bạn. Trong hạ tầng dùng chung, container, VPN, office network hoặc cloud VPC, một client nội bộ không đáng tin có thể kết nối bằng IP private.

Đặc biệt, cấu hình mặc định `internalProxies` của Tomcat 11 bao phủ nhiều dải private và loopback. Không nên giữ mặc định rộng nếu chỉ hai IP proxy thực sự có quyền phát header.

## 5. Thuật toán X-Forwarded-For: đi từ phải sang trái

### 5.1. Quy tắc của Tomcat

Khi TCP peer được tin cậy, RemoteIpValve duyệt danh sách IP/hostname trong `remoteIpHeader` từ **phải qua trái**:

1. Nếu hop thuộc `internalProxies`: **bỏ qua** hop này trong danh sách đã xử lý; không thêm vào `proxiesHeader`.
2. Nếu hop thuộc `trustedProxies`: **coi là proxy đã được xác minh**, thêm vào `proxiesHeader`.
3. Nếu hop không thuộc hai nhóm: **dừng**, lấy hop đó làm remote client address hiện tại.
4. Các phần tử ở bên trái hop không tin cậy còn lại **không được coi là địa chỉ đã xác minh**, và có thể được giữ lại trong header XFF sau khi Valve xử lý.

Điều này không cố tìm bằng mọi giá người dùng ngoài cùng ở đầu chuỗi. Nó tìm **ranh giới cuối cùng có thể tin** khi nhìn ngược từ phía Tomcat.

### 5.2. Ví dụ có hai internal proxies và một trusted proxy

Giả sử:

```text
Client: 203.0.113.42
   |
External proxy: 198.51.100.20     (trustedProxies)
   |
Internal LB: 10.24.1.11          (internalProxies)
   |
Internal reverse proxy: 10.24.1.10  (TCP peer, internalProxies)
   |
Tomcat
```

Header được chuyển tới Tomcat sau khi các hop xử lý đúng:

```http
X-Forwarded-For: 203.0.113.42, 198.51.100.20, 10.24.1.11
```

Cấu hình giả định:

```xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10.24.1.10/32,10.24.1.11/32"
       trustedProxies="198.51.100.20/32"
       remoteIpHeader="X-Forwarded-For"
       proxiesHeader="X-Forwarded-By"
       protocolHeader="X-Forwarded-Proto" />
```

Diễn biến:

| Thứ tự duyệt | Hop | Phân loại | Kết quả |
|---|---|---|---|
| 1 | `10.24.1.11` | Internal | Bỏ qua khi dựng `X-Forwarded-By` |
| 2 | `198.51.100.20` | Trusted | Ghi nhận proxy đã tin cậy |
| 3 | `203.0.113.42` | Không nằm trong danh sách proxy | Chọn làm `getRemoteAddr()` và dừng |

Kỳ vọng:

```text
request.getRemoteAddr() = 203.0.113.42
X-Forwarded-By          = 198.51.100.20
```

Không nên dựa vào header nguyên bản sau Valve để so sánh, vì Valve có thể thay đổi hoặc loại bỏ những phần đã xử lý.

### 5.3. Ví dụ gặp proxy không tin cậy

Thêm một hop `192.0.2.77` không nằm trong allowlist:

```http
X-Forwarded-For: 203.0.113.42, 192.0.2.77, 198.51.100.20
```

Peer trực tiếp vẫn là internal proxy `10.24.1.10`. Khi duyệt từ phải sang trái:

1. `198.51.100.20` thuộc trusted proxies: ghi nhận.
2. `192.0.2.77` không thuộc nhóm internal/trusted: dừng.
3. `203.0.113.42` nằm bên trái ranh giới không tin cậy: không thể xác minh.

Kỳ vọng:

```text
request.getRemoteAddr() = 192.0.2.77
X-Forwarded-By          = 198.51.100.20
X-Forwarded-For         = 203.0.113.42  (phần chưa xác minh)
```

Đây là cơ chế **không tin địa chỉ ở ngoài ranh giới**. Nếu một lớp trước đó đã nhận header giả, việc giải pháp này dừng ở proxy chưa được xác minh là hành vi đúng và an toàn hơn “lấy IP đầu tiên”.

### 5.4. Bảng tóm tắt quyết định

| TCP peer | Chuỗi XFF | Kết quả mong đợi |
|---|---|---|
| Không thuộc proxy allowlist | Dù chứa `127.0.0.1` | RemoteIpValve không coi header là metadata đáng tin |
| Trusted proxy, XFF chứa client hợp lệ | Duyệt các hop đã tin đến client | Remote IP bằng client/proxy ngoài trust boundary |
| Trusted proxy, gặp hop không tin cậy giữa chuỗi | Dừng ở hop đó | Remote IP không vượt qua điểm không tin cậy |
| Trusted proxy, toàn bộ hops internal | Không còn client khác để chọn | Kết quả phụ thuộc chuỗi đầu vào và cách Valve xử lý; cần kiểm tra |
| Header thiếu hoặc sai định dạng | Không có dữ liệu IP đáng tin để suy ra | Không giả định luôn lấy được client IP |

Đừng diễn giải `getRemoteAddr()` là danh tính đã được xác thực. Đây là địa chỉ mạng sau xử lý trust chain, không chứng minh user identity.

## 6. `internalProxies` và `trustedProxies` khác nhau thế nào?

### 6.1. Hai tập địa chỉ được chấp nhận

| Thuộc tính | Chức năng | Khi xuất hiện trong XFF |
|---|---|---|
| `internalProxies` | Nhận diện những proxy nội bộ được tin | Hop bị “nuốt” khỏi danh sách đã xử lý |
| `trustedProxies` | Nhận diện những proxy được tin nhưng muốn giữ dấu vết | Hop được chuyển vào `proxiesHeader` |

Cả hai nhóm đều ảnh hưởng tới việc chấp nhận metadata từ **TCP peer**. Vì thế không nên cho một thiết bị không đáng tin vào bất kỳ nhóm nào.

`trustedProxies` mặc định **rỗng**. `internalProxies` mặc định bao phủ nhiều mạng local/private.

### 6.2. Mặc định `internalProxies` trong Tomcat 11

Theo tài liệu 11.0.29, mặc định là các CIDR:

```text
10.0.0.0/8
172.16.0.0/12
192.168.0.0/16
169.254.0.0/16
100.64.0.0/10
127.0.0.0/8
::1/128
fe80::/10
fc00::/7
```

Những dải này gồm private IPv4, loopback, link-local, shared address space và IPv6 local/link-local.

Mặc định thuận tiện cho môi trường đơn giản, nhưng **không phân biệt proxy thật với client khác cùng dải mạng**. Nếu kẻ tấn công có quyền kết nối từ một địa chỉ nằm trong dải này tới Tomcat, Tomcat có thể coi kết nối đó đến từ proxy.

**Khuyến nghị:** đặt `internalProxies` tường minh, giới hạn ở đúng IP/subnet proxy được quản lý. Với một IP IPv4, dùng CIDR `/32`; với một IP IPv6, dùng `/128`.

### 6.3. Cú pháp CIDR và regex

Tomcat 11 hỗ trợ:

- Danh sách CIDR phân cách bởi dấu phẩy, ví dụ `10.24.1.10/32,10.24.1.11/32`.
- Một biểu thức chính quy Java để match IP/hostname.

Tài liệu Tomcat 11 đánh dấu **cú pháp regex cho internal/trusted proxies là deprecated**, dự kiến bỏ ở Tomcat 12. Vì thế hãy ưu tiên CIDR cho cấu hình mới.

**Không làm:**

```xml
<!-- Nguy hiểm: quá rộng, có thể chấp nhận cả nguồn không đáng tin. -->
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies=".*" />
```

Đừng thay bằng `0.0.0.0/0` hoặc `::/0` để “sửa” lỗi IP client sai. Điều đó làm mất ranh giới trust cần thiết.

### 6.4. IPv6 và mạng động

Khi proxy dùng IPv6, khai các subnet/host IPv6 đúng thực tế thay vì giả định mọi hop là IPv4. Các địa chỉ ví dụ trong tài liệu dùng dải dành cho documentation; production cần lấy dữ liệu IP/CIDR từ hệ thống vận hành mạng.

Nếu proxy tự động scale và IP thay đổi, quản lý danh sách CIDR bằng hạ tầng/config management. Một dải quá lớn không trở nên an toàn chỉ vì IP của proxy không cố định; cần kết hợp bảo vệ cổng và danh tính/định tuyến mạng.

### 6.5. Khi nào dùng `trustedProxies`?

Ví dụ tổ chức dùng một CDN hoặc edge proxy có địa chỉ xác định trong một chain được quản lý. Có thể đưa proxy đó vào `trustedProxies` để Tomcat tiếp tục đi qua hop này nhưng vẫn ghi nhận dấu vết trong `X-Forwarded-By`.

Chỉ thêm CDN IP khi:

- Đã xác minh IP đó thực sự thuộc hệ thống CDN/edge bạn đang sử dụng.
- Proxy phía trước và phía sau có hợp đồng chuẩn hóa forwarded headers.
- Có cơ chế cập nhật CIDR/allowlist.
- Không có origin bypass tới backend.
- Quy tắc cache/routing của CDN không làm thay đổi identity chain bất ngờ.

Không dựa vào tên DNS hoặc `Host` header để quyết định proxy đã được tin; cấu hình phải dựa trên peer/network identity phù hợp.

## 7. Ranh giới quan trọng nhất: proxy đầu tiên phải làm sạch header

### 7.1. Vì sao xử lý ở Tomcat chưa đủ?

Tomcat chỉ nhìn thấy TCP peer gần nó nhất và chuỗi header. Nó **không thể tự biết** một IP trong header có thật do một proxy đã đo/ghi lại, hay do browser tự đặt trước đó.

Tài liệu Valve Component của Tomcat 11 nêu rõ: **proxy đầu tiên được coi là trusted/internal phải loại bỏ các forwarded headers không tin cậy trước khi tạo lại metadata**.

Theo tên mặc định, những header cần được quản lý gồm:

```text
X-Forwarded-For
X-Forwarded-By
X-Forwarded-Proto
X-Forwarded-Host
X-Forwarded-Port
```

Nếu Valve dùng tên header khác, sanitize đúng những tên đã cấu hình. Header HTTP không phân biệt chữ hoa/chữ thường.

### 7.2. Phân biệt `append` và `overwrite`

Nginx thường có biểu thức:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

Biểu thức này **nối thêm** `$remote_addr` vào giá trị `X-Forwarded-For` có sẵn từ request.

Điều này hữu ích tại một proxy **phía trong** chuỗi đã được sanitization, nhưng **không phải cách an toàn mặc định ở public ingress đầu tiên** nếu client được phép tự gửi `X-Forwarded-For`.

Ở ingress đầu tiên, khi `$remote_addr` thực sự là địa chỉ peer đã quan sát:

```nginx
proxy_set_header X-Forwarded-For $remote_addr;
```

Nginx khi đó ghi đè một giá trị do client tự gửi. Nếu đã có CDN ở phía trước, `$remote_addr` có thể là IP CDN; cần cấu hình trust chain/real client identity của CDN một cách riêng biệt và không giả định `$remote_addr` luôn là IP browser.

### 7.3. Scheme và host phải được tạo từ trạng thái đáng tin

Ví dụ:

```nginx
proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-Host orders.example.test;
proxy_set_header X-Forwarded-Port 443;
```

Các giá trị literal này phù hợp nếu Nginx **đúng là TLS endpoint cho tên miền orders.example.test tại 443** trong server block đã được giới hạn.

Nếu Nginx chấp nhận cả HTTP lẫn HTTPS, phải ánh xạ scheme dựa trên trạng thái thật ở từng frontend listener, tránh gắn cứng `https` cho request thực ra đi vào HTTP.

Đừng dùng `$http_x_forwarded_proto`, `$http_x_forwarded_host` hoặc `$http_x_forwarded_for` từ Internet làm nguồn sự thật ở ranh giới đầu tiên.

### 7.4. Trường hợp CDN/LB phía trước Nginx

```text
Browser --HTTPS--> CDN --HTTPS/HTTP--> Nginx --HTTP--> Tomcat
```

Nginx chỉ trực tiếp quan sát kết nối từ CDN, nên muốn lấy scheme/IP browser thật phải có hợp đồng tin cậy với CDN:

- Chỉ tin metadata đến từ IP/CDN được xác minh.
- Chặn truy cập trực tiếp bypass CDN nếu yêu cầu.
- CDN phải xóa/ghi đè header client trước khi chuyển tiếp.
- Nginx chỉ đọc header client IP/scheme của CDN khi peer thực sự là CDN.
- Khi sang Tomcat, Nginx tạo một bộ forwarded headers chuẩn hóa, không cho client quyết định.

Cơ chế cụ thể có thể là Nginx realip module, header đặc thù CDN, proxy protocol hoặc forwarding chuẩn của LB; cần đọc đúng tài liệu nhà cung cấp và thiết lập allowed IP ranges.

## 8. Ví dụ triển khai một reverse proxy HTTPS trước Tomcat

### 8.1. Mô hình lab

```text
Public browser
     |
     | HTTPS :443
     v
Nginx :443
IP nội bộ: 10.24.1.10
     |
     | HTTP nội bộ :8080
     v
Tomcat 11
IP nội bộ: 10.24.0.15
     |
     v
Servlet /orders
```

Giả định:

- Nginx là **proxy đầu tiên** nhận trực tiếp kết nối từ browser.
- Nginx đã cấu hình TLS server certificate và hostname đúng.
- Chỉ Nginx ở `10.24.1.10` được phép truy cập cổng Tomcat `8080`.
- Không có CDN, service mesh hoặc forwarder khác ở giữa.
- Backend network đã được bảo vệ; không gửi HTTP nội bộ qua đường truyền không đáng tin.

### 8.2. Ví dụ Nginx ghi đè header

```nginx
server {
    listen 443 ssl;
    server_name orders.example.test;

    ssl_certificate     /etc/nginx/tls/orders-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/orders.key;

    location / {
        proxy_pass http://10.24.0.15:8080;

        # Gắn Host cố định đã được server block công nhận.
        proxy_set_header Host orders.example.test;

        # Overwrite; không nối thêm XFF do public client cung cấp.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host orders.example.test;
        proxy_set_header X-Forwarded-Port 443;

        # Không chuyển tiếp header chuỗi proxy do client tự gửi.
        proxy_set_header X-Forwarded-By "";
    }
}
```

Đây là **đoạn cấu hình mẫu**, chưa bao gồm default_server xử lý unknown Host, HTTP→HTTPS redirect, timeout, body size, WebSocket upgrade, headers bảo mật và logging production.

Nginx phải có thêm rule từ chối hostname không được phép và chặn truy cập HTTP không mã hóa theo chính sách. Nếu proxy có TLS termination nhiều domain/cổng, không được hardcode một hostname/scheme cho tất cả server block.

### 8.3. Tomcat Connector chỉ lắng nghe phía nội bộ

Ví dụ:

```xml
<Connector
    address="10.24.0.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
```

Giá trị `address` và `port` phải tương ứng interface thực tế trên host. Chỉ bind interface nội bộ **không thay thế firewall**: có thể còn người dùng nội bộ không đáng tin có route tới interface đó.

### 8.4. RemoteIpValve tại Engine

Bên trong `Engine` của `$CATALINA_BASE/conf/server.xml`:

```xml
<Engine name="Catalina" defaultHost="localhost">

    <Valve
        className="org.apache.catalina.valves.RemoteIpValve"
        internalProxies="10.24.1.10/32"
        remoteIpHeader="X-Forwarded-For"
        protocolHeader="X-Forwarded-Proto"
        hostHeader="X-Forwarded-Host"
        portHeader="X-Forwarded-Port"
        httpsServerPort="443"
        httpServerPort="80"
        requestAttributesEnabled="true" />

    <Host name="localhost" appBase="webapps">
        <!-- Các cấu hình Host và ứng dụng khác -->
    </Host>
</Engine>
```

Chỉ có `10.24.1.10` được xem là internal proxy của ví dụ. `trustedProxies` bỏ trống vì không có proxy trung gian khác. Khi chuyển sang mô hình nhiều hop, phải cập nhật chính xác danh sách CIDR.

**Không sao chép nguyên cả `Engine` để thay file đang chạy**; hãy đưa Valve vào đúng vị trí cấu hình và giữ các Realm, Host, logging, lifecycle settings hiện có.

### 8.5. Kết quả kỳ vọng

Với request:

```http
GET /orders HTTP/1.1
Host: orders.example.test
X-Forwarded-For: 203.0.113.42
X-Forwarded-Proto: https
X-Forwarded-Host: orders.example.test
X-Forwarded-Port: 443
```

Tomcat nhận từ TCP peer `10.24.1.10` nên có thể áp dụng RemoteIpValve:

| Servlet getter | Kỳ vọng |
|---|---|
| `getRemoteAddr()` | `203.0.113.42` |
| `getScheme()` | `https` |
| `isSecure()` | `true` |
| `getServerName()` | `orders.example.test` |
| `getServerPort()` | `443` |

Đây là kết quả mong đợi của **topology đúng**. Nếu người dùng đang đứng sau NAT/VPN thì địa chỉ có thể là IP của NAT/VPN. Nếu hop đầu tiên đã xử lý sai header, Valve không thể tự biết được sự thật lịch sử.

## 9. X-Forwarded-Proto và HTTPS termination

### 9.1. Vì sao Scheme quan trọng?

Nếu TLS dừng ở proxy, Tomcat chỉ thấy HTTP nội bộ. Nếu không có thông tin forwarded đáng tin:

```text
getScheme() = http
isSecure()  = false
getServerPort() = 8080
```

Điều này có thể dẫn tới:

- Ứng dụng tạo redirect `http://...` thay vì `https://...`.
- Login/SSO callback URL sai scheme.
- Chuyển hướng vòng lặp giữa proxy và Tomcat.
- Ứng dụng quyết định sai về cookie `Secure` hoặc chính sách HTTPS.
- Log/metric phân loại sai đường truy cập.
- Framework không bật HSTS vì nghĩ request không an toàn.

Một cấu hình `RemoteIpValve` đúng có thể khôi phục các thuộc tính Servlet này từ nguồn đáng tin. Tuy nhiên, việc nó nói `isSecure=true` chỉ chứng minh **metadata có thể tin theo hợp đồng proxy**, không phải backend Tomcat tự mã hóa toàn bộ chặng mạng.

### 9.2. Giá trị nhiều phần tử trong X-Forwarded-Proto

Theo Tomcat 11, nếu `protocolHeader` xuất hiện nhiều lần hoặc gồm nhiều giá trị phân cách theo quy tắc HTTP, **tất cả** giá trị phải khớp `protocolHeaderHttpsValue` (mặc định `https`) để request được coi là HTTPS. Nếu có giá trị khác, Valve coi là HTTP.

Ví dụ:

| Header tại Tomcat | Kết quả theo quy tắc |
|---|---|
| `X-Forwarded-Proto: https` | HTTPS |
| `X-Forwarded-Proto: https, https` | HTTPS |
| `X-Forwarded-Proto: http` | HTTP |
| `X-Forwarded-Proto: https, http` | HTTP |
| Header thiếu | Không nên giả định tự chuyển sang HTTPS |

Trong thực tế nên để **proxy đáng tin ghi ra một giá trị chuẩn hóa**, thay vì gửi chuỗi nhiều giá trị khiến việc suy luận scheme phức tạp.

### 9.3. `protocolHeaderHttpsValue` cho môi trường khác

Một số proxy legacy dùng `X-Forwarded-Ssl: on` hoặc `Front-End-Https: on`. Có thể cấu hình:

```xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10.24.1.10/32"
       protocolHeader="X-Forwarded-Ssl"
       protocolHeaderHttpsValue="on" />
```

Chỉ làm vậy nếu proxy thật sự **xóa/ghi đè** header này và giá trị phản ánh TLS của client. Không gắn `on` cứng cho request HTTP không mã hóa.

### 9.4. Mặc định port khi không có X-Forwarded-Port

Tomcat RemoteIpValve có:

- `httpsServerPort=443` mặc định khi protocol cho biết HTTPS và không có port header.
- `httpServerPort=80` mặc định khi protocol cho biết HTTP và không có port header.

Nếu frontend phục vụ HTTPS trên port khác 443, ví dụ `8443`, hãy dùng `portHeader="X-Forwarded-Port"` và để proxy ghi giá trị đã kiểm chứng, hoặc cấu hình `httpsServerPort` phù hợp với topology.

### 9.5. Không coi X-Forwarded-Proto là chứng cứ xác thực

Nếu một client bất kỳ có thể gửi `X-Forwarded-Proto: https` thẳng tới một Connector mà Tomcat tin là proxy, ứng dụng có thể tin sai HTTPS. Vì vậy:

1. Chặn kết nối trực tiếp không được phép.
2. Giới hạn internal/trusted proxy CIDRs.
3. Proxy đầu tiên phải overwrite scheme header.
4. Kiểm tra endpoint sinh absolute redirect/cookie bảo mật.
5. Nếu tính chất kết nối cần bảo đảm trong backend, dùng HTTPS/mTLS giữa các hop.

## 10. Host và port: chống Host header injection

### 10.1. `hostHeader`, `portHeader` mặc định không bật

Tomcat 11 để `hostHeader` và `portHeader` mặc định là `null`. Điều đó nghĩa là không tự tin bất kỳ `X-Forwarded-Host` hoặc `X-Forwarded-Port` nào nếu chưa chỉ định tên header tương ứng.

Ví dụ chỉ bật khi proxy đã chuẩn hóa:

```xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10.24.1.10/32"
       protocolHeader="X-Forwarded-Proto"
       hostHeader="X-Forwarded-Host"
       portHeader="X-Forwarded-Port" />
```

### 10.2. Host header injection có thể ảnh hưởng gì?

Nếu proxy chuyển tiếp trực tiếp một hostname tùy ý do client gửi:

```http
Host: attacker.example.test
X-Forwarded-Host: attacker.example.test
```

ứng dụng có thể tạo:

- Link đặt lại mật khẩu mang host của attacker.
- Redirect đến domain bên ngoài.
- Callback OAuth/OIDC không hợp lệ.
- URL trong email hoặc PDF sai hostname.
- Header `Location` công khai hostname nội bộ hoặc không được phép.
- Cache poisoning nếu cache key không phân biệt host chính xác.

Do đó trust network của proxy **chưa đủ**: proxy phải xác minh hostname được phục vụ là hostname được tổ chức cho phép.

### 10.3. Canonical host allowlist

Trong Nginx hoặc LB, mỗi virtual host chỉ nên chấp nhận những tên miền hợp lệ. Các request tới unknown Host cần được xử lý bằng default server/vhost không phục vụ ứng dụng nhạy cảm.

Khi chỉ có một domain, cách đơn giản là ghi cứng host public trong server block phù hợp:

```nginx
proxy_set_header Host orders.example.test;
proxy_set_header X-Forwarded-Host orders.example.test;
proxy_set_header X-Forwarded-Port 443;
```

Trong hệ thống multi-tenant hoặc nhiều hostname hợp lệ, cần mapping/allowlist động đã được kiểm chứng; không chỉ truyền raw Host của client tới backend mà thiếu policy.

### 10.4. Connector `proxyName`/`proxyPort` khác RemoteIpValve

Tomcat Connector có thể khai:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           proxyName="orders.example.test"
           proxyPort="443"
           scheme="https"
           secure="true" />
```

Đây là cấu hình **tĩnh** khi Connector luôn nằm sau một frontend cố định. Nó không dựa trên phân tích XFF trust chain như RemoteIpValve.

| Cách | Khi phù hợp | Rủi ro nếu dùng sai |
|---|---|---|
| `proxyName/proxyPort`, `scheme/secure` | Connector chuyên phục vụ một public host/scheme đáng tin | Nếu backend có direct HTTP, mọi request có thể bị mô tả như HTTPS/public host |
| RemoteIpValve | Có nhiều proxy/hostname/protocol và nguồn forwarded headers được kiểm soát | Tin sai IP/header gây spoofing |
| Kết hợp có chủ đích | Một số topology phức tạp đã được kiểm thử | Giá trị tĩnh/động mâu thuẫn, khó điều tra |

Không cố “sửa vòng lặp redirect” bằng cách bật đồng thời mọi tùy chọn tĩnh và động mà chưa xác định nguồn sự thật về scheme/host/port.

## 11. Request nào có thể ảnh hưởng tới IP allowlist?

### 11.1. Địa chỉ client và địa chỉ peer là hai tiêu chí khác nhau

Một ứng dụng có thể cần hai chính sách:

- Chỉ **proxy của tổ chức** được kết nối Connector backend.
- Chỉ **nhóm người dùng từ subnet đã cho phép** được truy cập trang quản trị.

Hai câu này dùng hai địa chỉ khác nhau:

| Câu hỏi | Địa chỉ nên kiểm tra |
|---|---|
| Ai được quyền gửi forwarded headers tới Tomcat? | TCP peer/proxy identity + network ACL |
| Client cuối cùng có thuộc client IP allowlist không? | RemoteIpValve-derived client address, sau khi trust chain đã được kiểm chứng |
| Client đã đăng nhập và có role phù hợp chưa? | Identity/authorization của ứng dụng, không dựa chỉ vào IP |

Đừng dùng RemoteIpValve làm bằng chứng rằng client đã đăng nhập.

### 11.2. Thứ tự các Valve rất quan trọng

Tài liệu Tomcat khuyên nếu dùng RemoteIpValve cùng Remote Address/Host Valve, đặt RemoteIpValve **trước** để policy theo client IP thấy địa chỉ đã được điều chỉnh.

Ví dụ ý tưởng:

```xml
<Engine name="Catalina" defaultHost="localhost">
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           internalProxies="10.24.1.10/32"
           remoteIpHeader="X-Forwarded-For"
           protocolHeader="X-Forwarded-Proto" />

    <!-- Nếu policy này muốn kiểm tra IP của client đã suy ra. -->
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="203.0.113.0/24" />

    <Host name="localhost" appBase="webapps"/>
</Engine>
```

Ví dụ chỉ nhằm minh họa thứ tự; đừng áp CIDR mẫu cho traffic thật. `RemoteCIDRValve` có khả năng kiểm tra IPv4/IPv6 CIDR và thích hợp hơn `RemoteAddrValve` đã deprecated trong Tomcat 11.

### 11.3. Kiểm tra peer thật bằng `usePeerAddress`

Tomcat 11 `RemoteCIDRValve` có thuộc tính `usePeerAddress="true"` để đánh giá IP của **connection peer** thay vì IP đã được RemoteIpValve biến đổi.

Ví dụ một policy chỉ cho proxy backend:

```xml
<Valve className="org.apache.catalina.valves.RemoteCIDRValve"
       usePeerAddress="true"
       allow="10.24.1.10/32" />
```

Tuy nhiên, chính sách này không thể thay thế firewall: những request bị từ chối vẫn có thể đến tầng HTTP và tiêu thụ tài nguyên. Nên áp dụng network ACL trước và chỉ sử dụng Valve như defense in depth.

Nếu cùng Engine phục vụ cả health-check nội bộ, public user và admin endpoint, cần thiết kế phạm vi đúng để không chặn nhầm đường hợp lệ.

### 11.4. IP allowlist không đủ bảo vệ admin

Một client qua VPN hoặc proxy có thể chia sẻ IP với nhiều người dùng. Ngược lại, mobile clients có thể đổi IP thường xuyên.

Đối với endpoint nhạy cảm, dùng authentication, authorization, MFA, audit và rate limiting. IP allowlist chỉ là một tín hiệu phụ trợ hoặc rào chắn mạng, không thay thế identity.

## 12. AccessLogValve và địa chỉ IP sau RemoteIpValve

### 12.1. Vì sao access log vẫn thấy IP proxy?

Đây là hành vi dễ gây nhầm:

- RemoteIpValve điều chỉnh request **trong khi request đang được xử lý**.
- Khi kết thúc, Valve có thể khôi phục các giá trị gốc của request.
- Access logging thường chạy sau thời điểm Valve đã khôi phục.
- Vì vậy, chỉ bật RemoteIpValve không bảo đảm access log tự in IP client đã suy ra.

Tomcat cung cấp các **request attributes** để mang thông tin địa chỉ, host, protocol và port đã được suy ra đến AccessLog implementation.

### 12.2. Hai cờ `requestAttributesEnabled` ở hai nơi

| Cấu hình | Giá trị mặc định Tomcat 11 | Ý nghĩa |
|---|---|---|
| `RemoteIpValve.requestAttributesEnabled` | `true` | Đặt attributes để access logger lấy giá trị remote đã suy ra |
| `AccessLogValve.requestAttributesEnabled` | `false` | Quyết định AccessLogValve có đọc attributes đó thay cho request gốc hay không |

Do **hai mặc định khác nhau**, rất dễ tưởng đã bật hoàn toàn nhưng log vẫn chứa proxy IP.

### 12.3. Ví dụ AccessLogValve ghi client IP đã suy ra

```xml
<Host name="localhost" appBase="webapps">
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="access_log"
           suffix=".txt"
           requestAttributesEnabled="true"
           pattern="%a %l %u %t &quot;%r&quot; %s %b" />
</Host>
```

Trong XML, `&quot;` dùng để đặt dấu quote trong pattern. Khi RemoteIpValve và proxy trust chain đúng, `%a` trong access log có thể phản ánh IP client đã suy ra thay vì TCP peer.

Giá trị access log không nên được coi là chứng cứ định danh người dùng; nó là dữ liệu vận hành đã được chuẩn hóa qua trust policy.

### 12.4. Request attributes liên quan

Tomcat tài liệu hóa các request attributes:

```text
org.apache.catalina.AccessLog.RemoteAddr
org.apache.catalina.AccessLog.RemoteHost
org.apache.catalina.AccessLog.Protocol
org.apache.catalina.AccessLog.ServerPort
org.apache.tomcat.remoteAddr
```

Các thuộc tính này phục vụ integration với access logging và Manager. Không tự đặt/chỉnh chúng từ Servlet của ứng dụng để thay đổi log an ninh.

### 12.5. Logging XFF thô có rủi ro

Nếu ghi:

```text
client=203.0.113.42
xff=127.0.0.1, 203.0.113.42
```

thì chuỗi XFF gốc có thể chứa phần do attacker gửi, đôi khi rất dài hoặc chứa giá trị vô nghĩa. Nếu cần log raw header để chẩn đoán:

- Giới hạn độ dài và format.
- Phân biệt raw/untrusted với normalized/trusted.
- Tránh đưa raw header vào metric label.
- Không dùng raw XFF làm nguồn sự thật cho security analytics.
- Giữ log ở hệ thống bảo vệ quyền và thời hạn phù hợp.

## 13. Kiểm tra bằng Servlet trong môi trường staging

### 13.1. Endpoint chỉ đọc dữ liệu sau xử lý

Ví dụ Servlet trên Tomcat 10/11 (Jakarta Servlet API):

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet("/_lab/request-origin")
public final class RequestOriginServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {

        response.setContentType("text/plain; charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");

        response.getWriter().println(
                "remoteAddr=" + request.getRemoteAddr());
        response.getWriter().println(
                "scheme=" + request.getScheme());
        response.getWriter().println(
                "secure=" + request.isSecure());
        response.getWriter().println(
                "serverName=" + request.getServerName());
        response.getWriter().println(
                "serverPort=" + request.getServerPort());
        response.getWriter().println(
                "localPort=" + request.getLocalPort());
    }
}
```

**Chỉ dùng trong staging hoặc đường chẩn đoán có giới hạn truy cập.** Địa chỉ IP có thể là dữ liệu cá nhân. Không công khai endpoint tiết lộ topology, cấu hình nội bộ, cookie, token hoặc raw forwarded headers.

Trên Tomcat 9 cần đổi import `jakarta.servlet.*` thành `javax.servlet.*` tương ứng; các API Java SE như `java.io.IOException` không đổi package.

### 13.2. Test request bình thường

Gửi request HTTPS qua Nginx đến `https://orders.example.test/_lab/request-origin` bằng browser/curl từ client đã biết IP quan sát.

Kỳ vọng:

```text
remoteAddr=203.0.113.42
scheme=https
secure=true
serverName=orders.example.test
serverPort=443
localPort=8080
```

`getLocalPort()` vẫn là thông tin cổng nhận kết nối trong một số topology; mặc định RemoteIpValve không thay local port trừ khi cấu hình liên quan yêu cầu. Điều cần kiểm tra là `getScheme/isSecure/getServerPort` phản ánh giao thức public đúng.

### 13.3. Test spoofing ở public ingress

Chạy từ môi trường staging do tổ chức kiểm soát:

```bash
curl --silent --show-error \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example.test' \
  -H 'X-Forwarded-Port: 1234' \
  https://orders.example.test/_lab/request-origin
```

Nếu Nginx đúng như mục 8, những header do client cung cấp bị ghi đè trước khi tới Tomcat. Kết quả phải phản ánh client IP thực do Nginx quan sát, scheme HTTPS, hostname hợp lệ và port 443 — **không** phải localhost, HTTP hay domain do test client nhập.

Đây là phép kiểm thử phòng vệ trên hệ thống được phép; không chạy với endpoint thật chứa dữ liệu nhạy cảm hoặc IP của người khác.

### 13.4. Test kết nối trực tiếp backend

Trong staging, thử kết nối từ **một nguồn không được allowlist** vào backend:

```bash
# Đường kiểm thử nội bộ, nếu được phép bởi chính sách mạng.
curl --silent --show-error \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Forwarded-Proto: https' \
  http://10.24.0.15:8080/_lab/request-origin
```

Kết quả **ưu tiên** là kết nối bị firewall/NetworkPolicy chặn. Nếu trong lab cố ý cho kết nối để kiểm thử Valve, RemoteIpValve không được tin header do peer ngoài allowlist gửi.

Không thay đổi firewall production chỉ để chạy test này.

### 13.5. Test chuỗi nhiều hop

Dùng môi trường staging có CDN/LB giả lập hoặc một proxy chain thực:

```http
X-Forwarded-For: 203.0.113.42, 198.51.100.20, 10.24.1.11
X-Forwarded-Proto: https
```

Xác minh:

- Từng hop do đúng proxy tạo ra.
- Peer gần Tomcat thuộc CIDR được phép.
- `internalProxies` và `trustedProxies` chọn đúng client/proxy boundary.
- Nếu chèn một hop không tin cậy, Valve dừng đúng tại hop đó.
- Scheme có kết quả đúng khi `X-Forwarded-Proto` là `https` và khi có giá trị không khớp.

Không chỉ quan sát giá trị `getRemoteAddr()` mà bỏ qua cách các hop đã xây header.

## 14. Lỗi vận hành thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Servlet luôn thấy IP proxy | RemoteIpValve chưa gắn đúng; peer không match; proxy thiếu XFF | Kiểm tra Engine/Host/Context, peer CIDR và header |
| Servlet thấy `127.0.0.1` khi client ngoài Internet | XFF do client tự gửi lọt vào trust chain hoặc allowlist quá rộng | Kiểm tra sanitize tại ingress và private network access |
| Access log vẫn hiện IP proxy nhưng Servlet đúng | `AccessLogValve.requestAttributesEnabled` vẫn false | Bật trên AccessLogValve và kiểm tra log |
| `isSecure()=false` dù browser dùng HTTPS | Proxy không set XFP đúng; multi-value; peer không match | Kiểm tra `X-Forwarded-Proto`, proxy TLS hop |
| Redirect sang `http://...:8080` | Scheme/host/port chưa khôi phục đúng | Kiểm tra protocolHeader, hostHeader/portHeader hoặc Connector proxy settings |
| Vòng lặp HTTPS redirect | Proxy/Tomcat không thống nhất scheme | Kiểm tra kết nối ngoài và backend, header đã sanitize |
| Password reset link có host lạ | Tin `X-Forwarded-Host` hoặc Host client không kiểm soát | Host allowlist tại ingress và app |
| IP allowlist bị bypass | Policy dùng raw XFF hoặc peer được tin rộng quá mức | Kiểm tra CIDR, RemoteCIDRValve, firewall |
| CDN IP xuất hiện thay client IP | Nginx thấy CDN là peer, chưa cấu hình trust cho CDN | Kiểm tra upstream headers và CDN real client logic |
| Một node đúng IP, node khác sai | Backend config hoặc proxy chain khác nhau | So sánh effective config/ACL từng node |
| IP client IPv6 bị sai | Format/parser/range IPv6 chưa phù hợp | CIDR IPv6, access log và test client IPv6 |
| Header `Forwarded: for=...` không có hiệu lực | Dùng RFC 7239 với parser XFF mặc định | Cấu hình proxy chuyển thành header dạng Tomcat hỗ trợ |
| Tomcat Manager ghi sai IP | Chưa bật attributes hoặc logging phù hợp | Kiểm tra RemoteIpValve/AccessLog request attrs |
| Truy cập proxy đúng, direct backend cũng được | Backend port lộ trên mạng | Chặn bằng firewall/NetworkPolicy, bind nội bộ |
| Rate limit áp dụng sai | Phân biệt TCP peer/client IP chưa rõ | Xác định nơi nào áp dụng limit và trust chain |

## 15. Tấn công và rủi ro không thể bỏ qua

### 15.1. IP spoofing qua forwarded header

Kẻ tấn công cố gửi `X-Forwarded-For: 10.0.0.1` để vượt qua IP allowlist. Rủi ro tăng nếu proxy đầu tiên nối thêm header thay vì ghi đè, hoặc Tomcat coi cả private subnet không đáng tin là `internalProxies`.

Biện pháp: sanitize tại ingress, pin CIDR proxy, chặn origin bypass và dùng authorization thực sự cho endpoint nhạy cảm.

### 15.2. Host header injection

Kẻ tấn công gửi `X-Forwarded-Host` tự chọn. Nếu app tạo link từ giá trị đó, URL được gửi qua email hoặc redirect có thể trỏ về domain của attacker.

Biện pháp: kiểm soát allowed Host tại edge, chỉ dùng forwarded host được proxy xác minh và không tự xây password reset URL từ input không đáng tin.

### 15.3. Scheme spoofing

Kẻ tấn công khiến ứng dụng nghĩ HTTP là HTTPS. Điều đó có thể ảnh hưởng logic cookie và redirect nếu không có TLS thực ở public edge.

Biện pháp: TLS termination đúng, không cho raw XFP đi qua, cấm direct backend và xác định rõ chặng nội bộ có cần mTLS.

### 15.4. IP reputation và attribution sai

Nếu log ghi địa chỉ do client tự khai là IP thực, đội vận hành có thể chặn nhầm người dùng, làm sai rate limit hoặc đưa ra kết luận điều tra không đáng tin.

Biện pháp: log proxy hop, normalized client IP, correlation ID và nguồn tạo dữ liệu; lưu audit có integrity bảo vệ.

### 15.5. Header chain bất thường

Header có thể quá dài, có giá trị không phải IP, có nhiều bản sao khác nhau hoặc chứa địa chỉ ở dải mạng không phù hợp. Không tự parse với `split(",")[0]` trong code ứng dụng.

Biện pháp: proxy giới hạn kích thước header, overwrite header đầu vào, Tomcat dùng RemoteIpValve và quan sát các bất thường bằng monitoring đã sanitize.

### 15.6. Mạng nội bộ không mặc định đáng tin

Zero-trust networking nhấn mạnh mỗi workload cần quyền riêng, ngay cả trong cùng VPC. Container trong cùng cluster không mặc nhiên được quyền giả danh edge proxy. Không cho tất cả `10.0.0.0/8` quyền quyết định remote IP, scheme và host nếu không cần thiết.

## 16. RemoteIpValve trong cụm load balancer

### 16.1. Những gì thay đổi khi có nhiều Tomcat node?

```text
            Public clients
                  |
             CDN / Edge LB
                  |
        +---------+---------+
        |                   |
     Nginx A             Nginx B
        |                   |
   +----+----+         +----+----+
   |         |         |         |
 Tomcat 1  Tomcat 2  Tomcat 3  Tomcat 4
```

Trong cụm:

- Mỗi Tomcat node phải có allowlist của **proxy có thể kết nối tới node đó**.
- Không lấy IP của chính Tomcat node làm proxy IP vì node không phải TCP peer của một request.
- Khi topology đổi, cập nhật CIDR/NetworkPolicy cùng release config.
- Các reverse proxy phải thực thi cùng một hợp đồng header.
- Session affinity hay route cookie của LB là chuyện riêng với RemoteIpValve.

### 16.2. Sticky session không phải client IP trust

Sticky session cố đưa một client về cùng backend để giữ local HttpSession. Nó thường dùng cookie hoặc session route. RemoteIpValve chỉ phục vụ việc xác định địa chỉ/scheme/host/port của request.

Không dùng IP client đã suy ra làm sticky key duy nhất trong mạng mobile/CDN có NAT lớn nếu hệ thống yêu cầu session ổn định. Nếu dùng cookie route, bảo vệ session và tránh gửi cookie qua HTTP không bảo mật.

### 16.3. PROXY protocol khác X-Forwarded-For

Một số LB L4 có thể dùng **PROXY protocol** để chuyển thông tin source IP ở tầng kết nối, không phải HTTP header.

- RemoteIpValve xử lý HTTP forwarded headers, không phải parser trực tiếp cho mọi dạng PROXY protocol.
- Dùng PROXY protocol đòi Connector/proxy hỗ trợ đúng định dạng và cấu hình.
- Không gửi raw PROXY protocol vào Connector HTTP không hỗ trợ rồi kỳ vọng RemoteIpValve đọc được.

Cần kiểm tra thành phần L4/L7 nào đang sở hữu việc xác định client IP, không kết hợp các cơ chế bừa bãi.

### 16.4. RFC 7239 `Forwarded` không tự đồng nghĩa XFF

Dạng chuẩn:

```http
Forwarded: for=203.0.113.42;proto=https;host=orders.example.test
```

RemoteIpValve theo cấu hình `remoteIpHeader` mong đợi chuỗi địa chỉ theo kiểu XFF, không tự phân tích toàn bộ cú pháp tham số RFC 7239 nếu chỉ đổi tên header thành `Forwarded`.

Nếu proxy cung cấp `Forwarded`, hãy dùng cơ chế chuyển đổi/chuẩn hóa sang các header mà Tomcat hỗ trợ, hoặc một tích hợp đã được kiểm thử rõ ràng.

## 17. Quan sát và audit ranh giới tin cậy

### 17.1. Metric nên thu thập

- Tỷ lệ request không tìm được IP client do peer/header không khớp.
- Tỷ lệ request có `isSecure=false` khi đi qua HTTPS public.
- HTTP redirect loop, lỗi auth callback hoặc sai public host.
- Lưu lượng từ direct backend ngoài proxy allowlist (nên bị chặn).
- Header forwarded bất thường ở ingress.
- Chênh lệch IP giữa access log edge và Tomcat sau normalization.
- Số 403 của IP restriction, rate limit và login failures.
- Sai khác cấu hình giữa các Tomcat node.

Metric labels không nên chứa IP client/raw XFF cho mọi request vì cardinality cực lớn và có thể chứa dữ liệu cá nhân.

### 17.2. Audit trail cần phân biệt nguồn dữ liệu

Một bản ghi nội bộ hữu ích có thể gồm:

```text
timestamp=2026-11-28T12:00:00Z
requestId=<opaque-id>
service=orders
edgePeer=<observed-edge-peer>
tomcatPeer=<observed-tomcat-peer>
normalizedClientIp=<validated-client-ip>
publicScheme=https
publicHost=orders.example.test
status=200
trustPolicyRevision=proxy-chain-v3
```

Đây là schema minh họa, không phải format của Tomcat mặc định. Các trường IP cần được lưu theo chính sách privacy, quyền truy cập và retention của tổ chức.

### 17.3. Không dùng forwarded headers làm nguồn dữ liệu bảo mật duy nhất

Trong điều tra sự cố, đối chiếu:

1. Access log của reverse proxy/CDN.
2. Access log Tomcat đã dùng request attributes.
3. Network connection logs và firewall/security group events.
4. Trace/correlation ID.
5. Các bản ghi xác thực danh tính/authorization.

Nếu một header không đáng tin xung đột với log kết nối mạng, không mặc nhiên ưu tiên header.

## 18. Thực hành chẩn đoán một lỗi thực tế

### 18.1. Triệu chứng

Hệ thống `orders` chạy qua HTTPS, nhưng:

- URL redirect trả `http://orders.example.test:8080/login`.
- Servlet báo `isSecure=false`.
- Access log Tomcat chỉ có `10.24.1.10`.
- Một số thử nghiệm gửi XFF giả làm đổi IP client.

### 18.2. Khoanh vùng

**Bước 1 — Vẽ topology.** Xác định có CDN/LB/Nginx trước Tomcat không; nơi terminate TLS; TCP peer thực tế của Tomcat.

**Bước 2 — Kiểm tra proxy ingress.** Header XFF/XFP/XFH/XFP port có được ghi đè hay nối thêm; client có thể bypass CDN không.

**Bước 3 — Kiểm tra Tomcat RemoteIpValve.** Có được đặt đúng Engine/Host/Context không? Peer `10.24.1.10` có nằm đúng `internalProxies`? Danh sách có quá rộng?

**Bước 4 — Kiểm tra protocol.** Header từ proxy có `https` hay `http`? Nếu có nhiều giá trị, chúng có đều bằng `https` không?

**Bước 5 — Kiểm tra host/port.** Có bật `hostHeader`/`portHeader` không? Host ở proxy có được allowlist không?

**Bước 6 — Kiểm tra access log.** `RemoteIpValve.requestAttributesEnabled=true` đã có; `AccessLogValve.requestAttributesEnabled=true` chưa? Nếu chưa, log có thể vẫn ghi peer gốc.

**Bước 7 — Test spoofing.** Gửi header giả tới public ingress trên staging; giá trị của Servlet có bị đổi theo header do client cung cấp không?

**Bước 8 — Test direct backend.** Thử từ một nguồn ngoài allowed proxy; kết nối phải bị chặn hoặc Valve không tin metadata nếu lab cho phép kết nối.

**Bước 9 — Chỉ sửa một lớp tại một thời điểm.** Cập nhật cấu hình, restart đúng Tomcat instance nếu cần, kiểm tra lại endpoint và access log.

### 18.3. Kết quả mong đợi sau khắc phục

- `getRemoteAddr()` phản ánh client/proxy ngoài trust boundary phù hợp.
- `getScheme()=https`, `isSecure()=true` và `getServerPort()=443` qua HTTPS public.
- Header do client giả mạo không thay đổi những giá trị này.
- Redirect/login callback đúng domain và scheme.
- Access log có client IP đã xác minh và correlation ID.
- Backend Connector không thể bị truy cập từ Internet.
- Các Tomcat node có cùng trust policy đúng hạ tầng.

## 19. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Lấy phần tử đầu tiên của XFF trong Servlet | Dễ tin địa chỉ client giả mạo | Dùng RemoteIpValve và trust chain |
| Để `internalProxies=".*"` | Tin mọi peer | Pin CIDR proxy thực tế |
| Giữ default private ranges trong mạng nhiều tenant | Có thể tin workload không phải proxy | Giới hạn internal/trusted proxy |
| Cho mọi người truy cập cổng 8080 | Có thể bypass ingress security | Firewall/NetworkPolicy và bind nội bộ |
| Nginx đầu tiên dùng `$proxy_add_x_forwarded_for` vô điều kiện | Có thể giữ XFF giả từ public client | Overwrite XFF ở trust boundary |
| Tin `$http_x_forwarded_proto` do client gửi | HTTPS spoofing | Ghi lại từ TLS endpoint thực |
| Tin `$http_x_forwarded_host` | Host header injection | Host allowlist và chuẩn hóa tại proxy |
| Cho rằng IP CDN là IP browser | Sai attribution/rate limit | Chuẩn hóa tại edge/CDN trust boundary |
| Không khai `hostHeader` nhưng kỳ vọng forwarded host được dùng | Redirect sai hostname | Bật có kiểm soát hoặc dùng Connector proxyName |
| Không khai `portHeader` khi public port khác chuẩn | Link chứa cổng sai | Port header đáng tin hoặc port cấu hình |
| Scheme multi-value lẫn http/https | Tomcat coi như HTTP | Proxy phát một giá trị chuẩn |
| RemoteIpValve đúng nhưng AccessLogValve vẫn sai | Access log ghi proxy IP | Bật `requestAttributesEnabled=true` ở AccessLogValve |
| Đặt RemoteCIDRValve trước RemoteIpValve để lọc client IP | So sánh nhầm proxy | Thứ tự đúng và xác định mục tiêu |
| Nhầm `usePeerAddress` và client IP | Chặn sai hoặc bypass policy | Phân biệt peer/proxy với client |
| Dùng RemoteIpFilter cùng Valve không kiểm thử | Header bị xử lý hai lần | Chọn một cơ chế chính |
| Đổi `remoteIpHeader="Forwarded"` đơn thuần | Parser không đọc tham số RFC 7239 như mong muốn | Normalize header ở proxy |
| Coi RemoteIpValve là SSO hoặc mTLS | Không có xác thực danh tính | Authentication/authorization riêng |
| Ghi raw XFF vào metric label | PII và high cardinality | Log có giới hạn, dùng normalized field |
| Dùng config mẫu CIDR documentation trên production | Sai proxy identity | Lấy CIDR thật từ hạ tầng |

## 20. Checklist triển khai production

### Hạ tầng và trust boundary

- [ ] Có sơ đồ chính xác các hop browser → CDN → LB → proxy → Tomcat.
- [ ] Biết TCP peer thực tế của mỗi Tomcat Connector.
- [ ] Backend port chỉ mở cho những proxy được ủy quyền.
- [ ] Không có origin bypass ngoài ý muốn.
- [ ] Có kế hoạch cập nhật CIDR khi proxy scale hoặc đổi mạng.
- [ ] TLS termination và backend encryption đáp ứng chính sách.
- [ ] Proxy đầu tiên sanitize toàn bộ forwarded headers liên quan.

### RemoteIpValve

- [ ] Valve được đặt đúng cấp Engine/Host/Context.
- [ ] `internalProxies` chỉ gồm proxy nội bộ thực tế.
- [ ] `trustedProxies` chỉ gồm proxy đáng tin thật sự và cần ghi dấu.
- [ ] Ưu tiên CIDR thay regex legacy.
- [ ] `remoteIpHeader` đúng loại header mà proxy tạo.
- [ ] `protocolHeader` và `protocolHeaderHttpsValue` khớp frontend.
- [ ] `hostHeader`/`portHeader` chỉ bật khi proxy xác minh hostname/port.
- [ ] Không dùng allow-all CIDR/regex.
- [ ] Không bật Filter và Valve cùng chức năng nếu không có thiết kế rõ.
- [ ] Scheme/host/port do Servlet nhận đúng theo HTTPS public.

### Access logging và IP policy

- [ ] `RemoteIpValve.requestAttributesEnabled` có giá trị dự kiến.
- [ ] `AccessLogValve.requestAttributesEnabled=true` khi cần IP đã suy ra.
- [ ] Có log ở proxy và backend để đối chiếu điều tra.
- [ ] Phân biệt network peer allowlist và client IP allowlist.
- [ ] Các Valve lọc IP theo client được đặt sau RemoteIpValve.
- [ ] Nếu kiểm tra peer thật, dùng ACL mạng và `usePeerAddress` phù hợp.
- [ ] Hệ thống rate limit không dùng raw XFF do client gửi.
- [ ] Log/metric không vô tình lộ token, cookie hoặc PII.

### Kiểm thử và vận hành

- [ ] Request HTTPS qua proxy được báo `secure=true`, `scheme=https`.
- [ ] Request mới qua HTTP nếu cho phép được báo scheme đúng.
- [ ] Client giả XFF/Proto/Host/Port không thay được kết quả.
- [ ] Direct backend từ peer không tin cậy bị chặn hoặc không được tin.
- [ ] Hai-hop/multi-hop chain dừng ở hop ngoài trust boundary.
- [ ] Redirect/login callback dùng domain/port hợp lệ.
- [ ] Access log Tomcat và proxy nhất quán với topology.
- [ ] Test IPv4, IPv6, CDN, nhiều node và failover.
- [ ] Mọi config change có review, rollback và ghi nhận trust policy revision.
- [ ] Đã đối chiếu tài liệu đúng phiên bản Tomcat.

## 21. Những điểm cần nhớ

- `RemoteIpValve` giúp Tomcat hiểu **remote IP, scheme, secure flag, server host/port** của client phía trước proxy khi có forwarded headers đáng tin.
- Tất cả `X-Forwarded-*` ban đầu đều là HTTP input có thể bị client giả mạo.
- **TCP peer phải thuộc internal/trusted proxies** thì Valve mới sử dụng metadata forward theo quy tắc.
- Thuật toán XFF duyệt **từ phải sang trái**, đi qua proxy đã tin và dừng ở hop không tin cậy đầu tiên.
- `internalProxies` bỏ qua hop nội bộ; `trustedProxies` ghi lại hop đã tin vào `proxiesHeader`.
- Default `internalProxies` của Tomcat 11 bao phủ nhiều dải private/loopback; trong production nên pin CIDR proxy thực tế.
- **Proxy đầu tiên** phải xóa/ghi đè các forwarded headers do client gửi, kể cả IP, proto, host và port mà Valve sẽ đọc.
- `X-Forwarded-Proto` chỉ được xem là HTTPS khi các giá trị đáp ứng quy tắc `protocolHeaderHttpsValue`.
- `hostHeader` và `portHeader` mặc định không bật; không tin host từ client nếu không có allowlist.
- `proxyName/proxyPort` là cách cấu hình Connector tĩnh, khác với RemoteIpValve dựa trên trusted headers.
- `RemoteIpValve.requestAttributesEnabled` mặc định true; **AccessLogValve** mặc định false và cần bật nếu muốn access log dùng IP đã suy ra.
- Phân biệt **IP proxy peer**, **IP client đã suy ra** và **danh tính người dùng đã xác thực**.
- RemoteIpValve không thay thế network ACL, authn/authz, mTLS hay session-aware load balancing.
- Kiểm thử cả đường public, backend, chuỗi multi-hop, request giả mạo và sau failover trước khi coi cấu hình an toàn.

## Tài liệu tham chiếu chính thức

Bài học sử dụng các mặc định và quy tắc từ **Apache Tomcat 11.0.29** (09/11/2026), đối chiếu ngày **28/11/2026**. Với Tomcat 9, 10.1 hoặc bản patch khác, phải đọc đúng Configuration Reference vì các thuộc tính, defaults và cú pháp allowlist có thể thay đổi.

- [Apache Tomcat 11 — Valve Component: Remote IP Valve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html#Remote_IP_Valve)
- [Apache Tomcat 11 — RemoteIpValve API Documentation](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/valves/RemoteIpValve.html)
- [Apache Tomcat 11 — Proxy Support How-To](https://tomcat.apache.org/tomcat-11.0-doc/proxy-howto.html)
- [Apache Tomcat 11 — HTTP Connector Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Remote CIDR Valve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html#Remote_CIDR_Valve)
- [Apache Tomcat 11 — Access Log Valve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html#Access_Log_Valve)
- [Apache Tomcat 11 — RemoteIpFilter](https://tomcat.apache.org/tomcat-11.0-doc/config/filter.html#Remote_IP_Filter)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Load Balancer How-To](https://tomcat.apache.org/tomcat-11.0-doc/balancer-howto.html)
- [NGINX — proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [NGINX — realip module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html)
