# Đối chiếu Host, SNI và địa chỉ nguồn qua các tầng chuyển tiếp

## 1. Một hostname, nhiều địa chỉ và nhiều cách hiểu “client”

Người dùng truy cập `https://app.example.test/orders`. Từ trình duyệt, trang hoạt động với hầu hết nhân viên nhưng trả `404` hoặc `421 Misdirected Request` đối với một số máy VPN. Nhóm vận hành thấy DNS phân giải ra địa chỉ đúng, TCP/443 thiết lập thành công, nhưng log backend có `remote_addr=10.0.2.20` thay vì IP người dùng. Trong cùng cửa sổ, ingress báo `Host=app.example.test` nhưng TLS SNI lại là `backend.internal.example.test`.

Đây **chưa chắc là dữ liệu mâu thuẫn**. Một request có thể đi qua nhiều kết nối nối tiếp. Mỗi kết nối có địa chỉ IP nguồn/đích của riêng nó; mỗi lần TLS được thiết lập có thể có **SNI riêng**; mỗi HTTP request có thể mang **Host** (HTTP/1.1) hoặc **:authority** (HTTP/2, HTTP/3) khác với tên dùng để kết nối upstream.

Trong chương **Proxy và cân bằng tải** thuộc module **NETWORK_TROUBLESHOOTING**, nhiệm vụ không phải sửa DNS, mở firewall hay đổi certificate khi một giá trị không giống mong đợi. Nhiệm vụ là **vẽ ranh giới từng chặng, thu bằng chứng từ cả hai phía, và chỉ ra giá trị nào được dùng để định tuyến, xác thực TLS, ghi log hoặc phân quyền**.

### Mục tiêu của bài học

Sau bài học, bạn có thể:

1. Phân biệt **DNS hostname/IP đích**, **TCP/UDP source address**, **TLS SNI**, **HTTP Host/:authority** và **forwarded client identity**.
2. Mô tả sự thay đổi của các giá trị này qua L4 load balancer, reverse proxy L7, CDN, ingress, service mesh, NAT và forward proxy.
3. Dùng `dig`, `curl --resolve`, `curl --connect-to`, `openssl s_client`, DevTools, log và packet capture để đối chiếu đúng chặng.
4. Hiểu các header `X-Forwarded-For`, `Forwarded`, `X-Real-IP`, `X-Forwarded-Host`, `X-Forwarded-Proto` cùng giới hạn tin cậy của chúng; phân biệt với **PROXY protocol**.
5. Điều tra lỗi virtual host, chứng chỉ/SNI, redirect sai host/scheme, `400/404/421/502`, IP allowlist hoặc rate-limit nhận sai client.
6. Viết báo cáo gắn **timestamp, source/destination IP:port, Host, SNI, trace ID, upstream và kết quả DNS/TCP/TLS/HTTP** thay vì đoán nguyên nhân.

> **Quy ước an toàn:** `app.example.test`, `backend.internal.example.test` là tên minh họa; `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là các dải tài liệu. Các IP riêng `10.0.0.0/8` trong sơ đồ chỉ làm ví dụ nội bộ. Không mong đợi chúng phản hồi. Chỉ đo trên hạ tầng được phép, dùng request GET/health không thay đổi dữ liệu, che token/cookie và không tắt xác minh TLS để “kiểm tra cho nhanh”.

## 2. Năm trường cần tách bạch

| Trường / nhận dạng | Nó thuộc tầng nào? | Ai phát ra hoặc chọn? | Được sử dụng cho việc gì? |
| --- | --- | --- | --- |
| **Hostname / IP đích từ DNS** | DNS và chọn đích kết nối | Resolver/client, chính sách DNS và endpoint selection | Quyết định IP mà client cố kết nối; có thể có nhiều A/AAAA, CDN, VIP |
| **Source IP:port của kết nối** | IP/TCP hoặc UDP | Endpoint gửi kết nối; có thể bị SNAT/NAT | Firewall, đường về, connection tracking, log peer trực tiếp |
| **TLS SNI (server_name)** | TLS ClientHello của một kết nối TLS | TLS client tại chặng đó | Chọn certificate/TLS virtual server hoặc policy; không mặc định là HTTP Host |
| **HTTP/1.1 Host; HTTP/2, HTTP/3 :authority** | HTTP request | HTTP client tại chặng đó, hoặc proxy tạo request upstream | Chọn virtual host, route ứng dụng, xây URL, tenant resolution |
| **Địa chỉ nguồn được chuyển tiếp** | Metadata của proxy/header hoặc PROXY protocol | Một hop trung gian được cấu hình | Truy nguyên client gốc, logging, IP allowlist/rate-limit khi có trust boundary |

Câu hỏi “IP của client là gì?” **không có một đáp án duy nhất khi chưa chỉ rõ điểm nhìn**:

- Ở CDN edge, TCP peer có thể là IP công cộng của client hoặc egress NAT/VPN.
- Ở ingress nội bộ, peer TCP có thể chính là CDN/LB.
- Ở backend, peer TCP thường là IP ingress/service mesh.
- Header `X-Forwarded-For` có thể chứa chuỗi địa chỉ được proxy ghi lại, nhưng **không tự là dữ liệu đáng tin**.
- Một request ID ở edge/backend chỉ chứng minh cùng request nếu hệ thống thực sự truyền và ghi ID đó nhất quán.

### 2.1. Host không phải SNI và cũng không phải địa chỉ DNS

Giả sử:

~~~text
URL client nhập:    https://app.example.test/orders
DNS A trả:          203.0.113.10
TCP destination:    203.0.113.10:443
TLS SNI:            app.example.test
HTTP/1.1 Host:      app.example.test
~~~

Ở trường hợp đơn giản, hostname trong URL, SNI và Host **trùng nhau**. Nhưng sự trùng ấy là **hành vi thường gặp**, không phải định luật buộc mọi tầng phải trùng. Reverse proxy có thể dùng SNI `backend.internal.example.test` để xác minh certificate của upstream, đồng thời gửi HTTP Host `app.example.test` để backend định tuyến theo tenant.

### 2.2. Đừng gọi source của header là source của TCP

Một backend có thể ghi:

~~~text
tcp_peer=10.0.2.20
x_forwarded_for="198.51.100.25, 10.0.1.10"
forwarded_proto="https"
http_host="app.example.test"
~~~

`tcp_peer` là peer trực tiếp của socket backend. `X-Forwarded-For` là **nội dung do các HTTP hop khai báo**, có thể bị giả mạo nếu không có ranh giới tin cậy. Không thể từ một header bất kỳ kết luận client vật lý hay người dùng có IP chính xác như vậy.

## 3. Sơ đồ đường đi và sự thay đổi từng chặng

Giả sử request đi qua:

~~~mermaid
flowchart LR
    C["Client / VPN egress<br/>198.51.100.25:53142"] -->|"TLS SNI app.example.test<br/>HTTP Host app.example.test"| E["CDN / edge<br/>203.0.113.10:443"]
    E -->|"TLS đến ingress<br/>SNI ingress.internal.example.test"| I["Ingress L7<br/>10.0.2.20:443"]
    I -->|"TLS đến backend<br/>SNI backend.internal.example.test"| B["Backend API<br/>10.0.3.31:8443"]
    E -. "XFF đặt từ peer đã xác thực" .-> I
    I -. "Forwarded metadata + request ID" .-> B
~~~

Ví dụ chi tiết cho một flow (giả định edge và ingress **kết thúc TLS rồi tạo kết nối mới**):

| Chặng | Socket nguồn → đích | SNI tại TLS connection mới | Host/:authority nhìn thấy sau TLS | Địa chỉ client được lưu bằng metadata |
| --- | --- | --- | --- | --- |
| Client → Edge | `198.51.100.25:53142 → 203.0.113.10:443` | `app.example.test` | `app.example.test` | Chưa có header từ proxy tin cậy |
| Edge → Ingress | `10.0.1.10:46400 → 10.0.2.20:443` | `ingress.internal.example.test` | `app.example.test` nếu edge giữ Host | Edge thiết lập `X-Forwarded-For: 198.51.100.25` |
| Ingress → Backend | `10.0.2.20:51111 → 10.0.3.31:8443` | `backend.internal.example.test` | `app.example.test` nếu ingress giữ Host | Ingress có thể append `10.0.1.10` theo chính sách tin cậy |

Trong ví dụ này, backend thấy **source TCP 10.0.2.20**, hoàn toàn phù hợp vì kết nối trực tiếp từ ingress. Backend chỉ có thể quy request về người dùng qua `X-Forwarded-For` hoặc metadata tương đương **nếu chuỗi proxy đáng tin và được cấu hình đúng**.

Một biến thể hợp lệ: ingress có thể **đổi HTTP Host thành tên backend** thay vì giữ `app.example.test`, hoặc chỉ kết thúc TLS ở edge rồi dùng HTTP plain bên trong. Vì vậy **phải đọc cấu hình và log từng chặng**, không lấp chỗ trống trong sơ đồ bằng giả định.

### 3.1. Bảng “ai quan sát được gì” theo TLS termination

| Kiểu trung gian | Đọc HTTP Host/headers? | Nhìn được TLS SNI? | Source IP ở backend có thể là? |
| --- | --- | --- | --- |
| Router/NAT chỉ chuyển gói | Không đọc HTTP dưới TLS thông thường | Có thể quan sát SNI ClientHello chưa ECH nếu có inspection | IP sau NAT tương ứng; có thể vẫn là client nếu không SNAT |
| L4 LB TCP pass-through | Không có HTTP payload rõ nếu không terminate TLS | Có thể dùng TLS ClientHello inspection để định tuyến theo SNI chưa mã hóa | IP LB nếu proxy/SNAT; hoặc client nếu preserve source/DSR |
| L7 reverse proxy terminate TLS | Có, sau khi TLS kết thúc | Biết SNI của phiên client → proxy | Thường là IP proxy trên kết nối mới |
| CDN TLS termination | Có | Biết SNI tới edge theo điều kiện TLS/ECH | Thường là IP edge/CDN trên upstream connection |
| Service mesh sidecar | Tùy TLS/mTLS và protocol handling | Biết SNI của kết nối mà sidecar terminate/khởi tạo | Tùy redirection/NAT và mô hình mesh |

**Không phải mọi L4 LB đều “ẩn source IP”.** Một số triển khai giữ original source address hoặc dùng Direct Server Return; một số SNAT; một số dùng PROXY protocol. Muốn biết chính xác phải đối chiếu socket/capture ở backend.

## 4. HTTP Host và :authority dùng để định tuyến thế nào?

### 4.1. HTTP/1.1 Host

Một request HTTP/1.1 thông thường:

~~~http
GET /orders HTTP/1.1
Host: app.example.test
User-Agent: diagnostic-client
~~~

Host là một phần của request HTTP; virtual-hosting server có thể chọn website/ứng dụng theo giá trị này. Host có thể chứa **port** khi port khác mặc định, ví dụ `Host: app.example.test:8443`. Không được thêm path hoặc scheme vào Host theo kiểu `Host: https://app.example.test/orders`.

Server cũng có thể có **default vhost** khi Host không khớp bất kỳ cấu hình nào. Vì vậy TCP/443 và TLS thành công mà HTTP trả 404 từ default server vẫn là kịch bản hợp lý.

### 4.2. HTTP/2 và HTTP/3 dùng :authority

HTTP/2 và HTTP/3 dùng pseudo-header `:authority` để thể hiện authority của request:

~~~text
:method: GET
:scheme: https
:authority: app.example.test
:path: /orders
~~~

Một số công cụ hiển thị thông tin này dưới tên “Host” để thuận tiện, nhưng protocol có chi tiết khác HTTP/1.1. Trong HTTP/2 có trường hợp Host header cũng hiện diện; **không nên đưa hai giá trị Host và :authority mâu thuẫn** vì dễ dẫn đến định tuyến/validation bất nhất, hoặc bị từ chối theo chính sách.

Trong điều tra gRPC chạy trên HTTP/2, `:authority` thường quan trọng cho virtual host, proxy routing và SNI/certificate; một backend có thể có health RPC thành công trong khi một phương thức gRPC khác bị route sai. Ghi cả gRPC service/method, HTTP/2 authority, TLS peer và `grpc-status`.

### 4.3. Host/:authority có thể khác TLS SNI

Các trường hợp hợp lệ hoặc cần kiểm chứng:

- Reverse proxy **re-encrypt** TLS tới upstream bằng hostname của backend certificate nhưng **giữ Host public** cho ứng dụng.
- Client đi tới một proxy hoặc CDN và HTTP origin được chọn theo `:authority` bên trong phiên TLS đã xác thực với edge.
- HTTP/2 connection coalescing có thể dùng một connection TLS cho nhiều origin trong điều kiện client/server/certificate/chính sách cho phép.
- Cấu hình lỗi gửi Host tenant A tới TLS virtual server tenant B; proxy/server có thể báo `421 Misdirected Request` hoặc trả vhost sai.

**Không lấy việc Host ≠ SNI làm lỗi tự động.** Hãy xác định tầng nào cần host public, tầng nào phải xác thực certificate upstream và policy yêu cầu chúng có khớp hay không. Ngược lại, không bỏ qua mismatch trên kết nối public khi thiết kế đòi mỗi host dùng một virtual server tương ứng.

### 4.4. Các lỗi dễ gắn với virtual host

| Triệu chứng | Giả thuyết | Cần chứng minh |
| --- | --- | --- |
| TCP/TLS OK, HTTP 404 default page | Host/:authority không match vhost/route | Đọc Host nhận được tại đúng TLS terminator và routing log |
| HTTP `421 Misdirected Request` | Connection/authority không phù hợp server origin hoặc route | So SNI, :authority, HTTP/2 reuse, cert/virtual host |
| HTTP 400 Bad Request | Host không hợp lệ, mâu thuẫn hoặc proxy policy | Xem log rule và request đầu vào, không đoán chỉ từ status |
| Redirect `Location` sang host nội bộ | Proxy không chuyển external host/proto đúng, app dựng URL từ upstream | So Host, Forwarded/XFH/XFP, config backend |
| 502 Bad Gateway | Upstream connect/TLS/route lỗi; có thể upstream Host/SNI không phù hợp | So upstream TCP/TLS, SNI, cert, Host, status/reason |

## 5. TLS SNI: chọn certificate không phải xác nhận HTTP Host

### 5.1. SNI xuất hiện ở đâu?

SNI (*Server Name Indication*) thường được TLS client gửi trong **ClientHello** để chỉ ra tên server muốn kết nối, giúp một IP:port phục vụ nhiều certificate hoặc virtual server. Server có thể dựa trên SNI để chọn certificate, policy, route hoặc backend. Sau khi TLS hoàn tất, HTTP request mới được gửi trong **kênh mã hóa**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as TLS terminator / edge
    participant A as HTTP application
    C->>E: TCP SYN, SYN-ACK, ACK
    C->>E: TLS ClientHello (SNI = app.example.test nếu có)
    E-->>C: Certificate / TLS handshake
    Note over C,E: TLS đã xác thực và mã hóa
    C->>E: HTTP request Host / :authority (mã hóa)
    E->>A: HTTP request sau khi giải mã và định tuyến
    A-->>E: HTTP response
    E-->>C: HTTP response mã hóa
~~~

SNI **không tự chứng minh** URL người dùng nhập hay hostname mà HTTP request sau đó sử dụng. Server cần xác minh certificate hostname và routing theo thiết kế; ứng dụng phải xử lý Host không tin cậy theo quy tắc bảo mật.

### 5.2. Một TLS connection có thể không có SNI rõ ràng

- Một client cũ hoặc phép thử dùng IP literal có thể không gửi SNI hostname.
- Một số trường hợp HTTP/2 coalescing dùng một phiên TLS đã xác thực rồi gửi `:authority` cho origin khác được chấp nhận.
- **Encrypted ClientHello (ECH)** có thể bảo vệ SNI bên trong, khiến thiết bị quan sát thụ động chỉ thấy thông tin bên ngoài theo cơ chế ECH. Không kết luận “client không gửi SNI đúng” chỉ vì pcap không nhìn được tên thật.
- QUIC/HTTP/3 cũng dùng TLS 1.3 trong QUIC; capture và cách decode handshake khác TLS trên TCP.

Cần xem log ở endpoint **thực sự terminate TLS**. Một middlebox không có khả năng giải mã không thể đọc HTTP Host từ bản capture TLS thông thường; SNI bên ngoài cũng có thể không còn là tên đích ứng dụng khi dùng ECH.

### 5.3. SNI ở mỗi chặng re-encrypt là độc lập

Nếu CDN kết thúc TLS của client rồi tạo TLS mới tới ingress, SNI của **CDN → ingress** là giá trị CDN/proxy cấu hình, không được tự động kế thừa từ TLS ClientHello của client. Tương tự ingress → backend dùng SNI khác theo upstream certificate.

Muốn kết luận “SNI tới backend sai”, phải đo/log **chặng ingress → backend**, không dùng pcap phía người dùng nhìn SNI client → CDN.

## 6. Source IP thay đổi bởi SNAT, proxy và đường trả về

### 6.1. Phân biệt DNAT và SNAT

- **DNAT** thay đổi IP/port **đích** của flow, ví dụ VIP `203.0.113.10:443` được chuyển đến backend `10.0.3.31:443`.
- **SNAT** thay đổi IP/port **nguồn** của flow, ví dụ proxy/VPN gateway gửi gói có source IP của nó thay vì IP client gốc.
- **Full proxy** tạo ra kết nối mới: backend thấy source IP:port của **proxy**, dù không có quy tắc SNAT đơn giản giống NAT gateway.

Một hạ tầng có thể dùng nhiều cơ chế. Vì vậy `remote_addr` trên backend có thể là IP proxy, IP NAT egress hoặc IP client tùy triển khai.

### 6.2. Source IP:port là một bộ định danh flow, không chỉ IP

Để đối chiếu firewall NAT và logs, ghi đủ **protocol, source IP:port, destination IP:port, timestamp, direction, zone/VRF**. Một IP egress NAT có thể đại diện cho hàng nghìn người dùng; chỉ từ IP đó không thể chọn chính xác một request.

~~~text
Client trước NAT:
  10.24.8.15:52341 -> 203.0.113.10:443

Internet sau egress NAT:
  198.51.100.25:61003 -> 203.0.113.10:443

Edge thấy peer:
  198.51.100.25:61003
~~~

Muốn nối flow về client thật, cần **NAT mapping log tại cùng thời điểm** hoặc metadata đáng tin từ hạ tầng VPN; không chỉ nhìn IP Internet của edge.

### 6.3. IPv4/IPv6 và Anycast cũng có thể làm đối chứng sai

Một hostname có A và AAAA; Happy Eyeballs hoặc policy resolver có thể chọn IPv4 trong phép thử A và IPv6 trong phép thử B. CDN anycast còn có thể đưa **cùng IP** đến POP khác theo vị trí nguồn/BGP.

Khi so lỗi theo nguồn, ghi `remote_ip`, address family, VPN và edge/POP/route ID nếu có. Việc “curl cùng hostname” không bảo đảm hai client đi cùng IP, cùng POP hay cùng backend.

## 7. Chuyển địa chỉ client gốc: X-Forwarded-For và Forwarded

### 7.1. Các header thường gặp

| Header | Ý nghĩa dự kiến | Cảnh báo |
| --- | --- | --- |
| `X-Forwarded-For` | Danh sách địa chỉ client và proxy đã đi qua | Không có chuẩn thống nhất cho mọi hạ tầng; client có thể tự đặt nếu edge không lọc |
| `Forwarded` | Header chuẩn hóa các tham số như `for`, `by`, `host`, `proto` | Phải parse cú pháp/giá trị, chuỗi proxy và trust; không “tin tất cả” |
| `X-Real-IP` | Thường dùng để mang một địa chỉ client theo quy ước proxy | Không có ý nghĩa an toàn nếu gửi trực tiếp từ Internet |
| `X-Forwarded-Host` | Host mà proxy khai báo client đã yêu cầu | Có thể ảnh hưởng redirect/absolute URL; rủi ro Host spoofing |
| `X-Forwarded-Proto` | Scheme client sử dụng theo quan sát của proxy, thường `https` | Nếu tin header giả, app có thể sinh redirect/cookie sai |
| Header nhà cung cấp CDN | Ví dụ metadata client IP riêng được edge phát | Chỉ tin khi request thật đi qua **dải IP/proxy tin cậy**, theo hợp đồng nhà cung cấp |

Ví dụ:

~~~http
GET /orders HTTP/1.1
Host: app.example.test
X-Forwarded-For: 198.51.100.25, 10.0.1.10
X-Forwarded-Host: app.example.test
X-Forwarded-Proto: https
X-Request-ID: 7b91d4d0-example
~~~

Giả sử edge nhận trực tiếp peer `198.51.100.25`, **xóa mọi XFF do client gửi**, rồi đặt `X-Forwarded-For: 198.51.100.25`. Ingress nhận connection từ edge `10.0.1.10` và append địa chỉ peer đáng tin ấy. Backend nhận chuỗi trên. Chỉ khi biết hai hop và cách chúng xử lý header mới có thể diễn giải từng phần.

### 7.2. Giá trị bên trái không tự đáng tin

Một client độc hại có thể tự gửi:

~~~http
X-Forwarded-For: 127.0.0.1
~~~

Nếu edge chỉ **append** mà không xóa header đầu vào không tin cậy, backend có thể nhận:

~~~text
X-Forwarded-For: 127.0.0.1, 198.51.100.25, 10.0.1.10
~~~

Chọn **IP trái nhất** làm “client gốc” một cách mù quáng có thể dẫn đến bypass allowlist, rate-limit hoặc log sai. Cần có **trusted proxy chain**: xác định socket peer trực tiếp là proxy được tin, xử lý từ phía các hop tin cậy theo quy tắc của platform, và **loại bỏ thông tin do nguồn không tin cậy tự khai báo**.

**Định danh mạng không đồng nghĩa danh tính người dùng.** Ngay cả IP client hợp lệ có thể là NAT của văn phòng, VPN, nhà mạng hoặc proxy; phân quyền người dùng vẫn phải dựa vào xác thực/ủy quyền phù hợp.

### 7.3. Header Forwarded có cú pháp riêng

Ví dụ minh họa:

~~~http
Forwarded: for=198.51.100.25;proto=https;host=app.example.test
~~~

Các phần `for`, `proto`, `host` mang thông tin đã được một hop khai báo. Với IPv6, quoting và cú pháp có quy tắc riêng; danh sách hop có thể có nhiều phần tử phân tách bởi dấu phẩy. Không tự viết bộ parse bằng cách tách chuỗi theo một dấu phẩy rồi lấy phần tử bất kỳ để đưa vào auth/allowlist. Nên dùng parser đã kiểm thử và nguồn header từ trusted proxy.

### 7.4. Proxy protocol khác HTTP forwarded header

**PROXY protocol** (phiên bản v1 dạng văn bản hoặc v2 nhị phân) cho phép một proxy/LB truyền thông tin địa chỉ kết nối gốc tới upstream **ở đầu luồng kết nối**. Ví dụ minh họa v1:

~~~text
PROXY TCP4 198.51.100.25 10.0.3.31 61003 443
~~~

Đây **không phải header HTTP**. Dòng PROXY v1 phải được gửi **trước dữ liệu giao thức ở kết nối upstream tương ứng** khi backend được cấu hình nhận. Với PROXY v2 là cấu trúc nhị phân, không thể đọc như HTTP text. Ở mô hình TCP+TLS, PROXY header thường đứng **trước TLS ClientHello** trên chặng backend được cấu hình hỗ trợ PROXY protocol.

Nếu upstream **không hỗ trợ hoặc không bật PROXY protocol** nhưng LB lại gửi prefix `PROXY ...`, listener TLS/HTTP có thể báo “invalid TLS record”, handshake failure hoặc HTTP 400. Ngược lại, nếu upstream đòi PROXY protocol mà LB không gửi, việc parse đầu luồng cũng thất bại.

PROXY protocol giúp bảo toàn metadata kết nối trong kiến trúc hỗ trợ nó; **không tự xác thực client thực**, và không được chấp nhận từ mọi nguồn Internet. Chỉ cho kết nối từ LB/proxy tin cậy, kiểm tra listener và protocol mode hai bên khớp nhau.

## 8. Kiểm tra từ client: DNS, Host và SNI bằng phép đo có kiểm soát

### 8.1. Xác minh DNS và IP thực đã kết nối

~~~bash
# Linux/macOS với dig
dig app.example.test. A
dig app.example.test. AAAA

# Linux, đường NSS của hệ điều hành khi phù hợp
getent ahosts app.example.test

# Curl ghi IP đích, HTTP version, mã phản hồi và timing
curl --noproxy '*' --connect-timeout 5 --max-time 15 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} http=%{http_version} status=%{response_code} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s first=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.test/health
~~~

`dig` không nhất thiết cùng đường resolver với browser/ứng dụng; curl có thể chọn A hoặc AAAA khác và cũng có thể dùng proxy. `--noproxy '*'` cố ý thử **đường trực tiếp**: nếu người dùng thực sự qua corporate proxy, đo thêm đúng đường proxy trước khi kết luận.

### 8.2. Giữ URL hostname nhưng buộc một IP: curl --resolve

~~~bash
# Chỉ dùng IP dịch vụ được phép
curl --noproxy '*' --resolve app.example.test:443:203.0.113.10 \
  -v https://app.example.test/health
~~~

Phép thử này thường:

- Kết nối tới **IP 203.0.113.10** cho host/port đã chỉ định;
- Giữ URL hostname `app.example.test` để sinh SNI, HTTP Host/:authority và kiểm tra certificate theo hostname ấy;
- Bỏ qua việc dùng DNS bình thường để chọn IP **cho phép thử này**, hữu ích khi so hai edge;
- Không thay DNS cấu hình hệ điều hành hoặc ứng dụng khác.

**Không dùng** `curl https://203.0.113.10 -H 'Host: app.example.test'` làm phép tương đương mặc định: khi URL dùng IP literal, TLS SNI và kiểm tra certificate có thể không còn mang hostname `app.example.test`. Nếu handshake fail, có thể bạn chỉ đang đo **sự khác biệt của SNI/verification do phép thử tạo ra**.

### 8.3. Giữ SNI của URL, thử Host khác trong lab

~~~bash
# Phép thử có chủ đích gây Host/SNI khác nhau trên endpoint kiểm thử được phép
curl --noproxy '*' --http1.1 \
  --resolve app.example.test:443:203.0.113.10 \
  -H 'Host: tenant-b.example.test' \
  -v https://app.example.test/health
~~~

Ở request HTTP/1.1 qua HTTPS mới, URL vẫn là `app.example.test` nên TLS SNI/certificate verification thông thường theo hostname URL, còn HTTP Host được yêu cầu thành `tenant-b.example.test`. Phản hồi có thể là default site, 400, 404, 421 hoặc policy-specific; **không có một status bắt buộc**.

Đây là **phép thử bất nhất cố ý** để xác định lớp dùng Host và lớp dùng SNI. Chỉ thực hiện trên virtual host/tenant do bạn quản lý, tránh phát request sai Host tới website không thuộc phạm vi kiểm thử. Không giữ kết quả này làm chứng cứ về hành vi browser thông thường nếu browser không tạo request tương tự.

Với HTTP/2, `Host` từ tùy chọn curl có thể được chuyển thành `:authority` theo bản build/cơ chế client. Cần xem `--http2`, protocol thực và log :authority ở HTTP terminator, không dựa vào cú pháp HTTP/1.1 ở trên.

### 8.4. Thử kết nối tới một endpoint khác mà giữ URL gốc

~~~bash
# Kết nối qua host edge chỉ định, nhưng URL/certificate identity vẫn là app.example.test
curl --noproxy '*' \
  --connect-to app.example.test:443:edge-test.example.test:443 \
  -v https://app.example.test/health
~~~

`--connect-to` thay **đích kết nối** (host/port) mà không tự thay hostname trong URL dùng cho TLS SNI, certificate verification và HTTP authority. `--resolve` thay ánh xạ tên→IP, còn `--connect-to` thay endpoint kết nối; cả hai chỉ hữu ích khi hiểu chính xác địa chỉ/route trong phép thử.

Nếu `edge-test.example.test` không phân giải đúng hoặc không cho phục vụ URL gốc, phép thử có thể thất bại vì cấu hình test, không phải mạng chung. Ghi rõ endpoint/cert/Host cùng thời điểm và đường proxy.

### 8.5. Windows: lệnh đối chứng tối thiểu

~~~powershell
Resolve-DnsName app.example.test -Type A
Resolve-DnsName app.example.test -Type AAAA

# TCP connect, không kiểm tra Host hay SNI
Test-NetConnection -ComputerName app.example.test -Port 443

# curl.exe để tránh alias khác trên PowerShell cũ
curl.exe --noproxy "*" --resolve app.example.test:443:203.0.113.10 -v https://app.example.test/health
~~~

`Test-NetConnection` thành công chỉ chứng minh **một TCP connect tới host/port được chọn**, không chứng minh certificate, Host/:authority routing, backend response hoặc địa chỉ client gốc đã được forward đúng.

## 9. Kiểm tra TLS SNI độc lập bằng OpenSSL

Trên hệ có `openssl s_client`:

~~~bash
# Thử TLS tới IP cụ thể, yêu cầu SNI và kiểm tra hostname của certificate
openssl s_client -connect 203.0.113.10:443 \
  -servername app.example.test \
  -verify_hostname app.example.test -brief </dev/null
~~~

Mục tiêu là tách **TCP đã kết nối? TLS handshake có hoàn tất? Certificate có hợp lệ cho hostname?** khỏi HTTP Host routing.

**Hai tùy chọn khác vai trò**:

- `-servername app.example.test` yêu cầu gửi SNI tên đó (nếu công cụ hỗ trợ).
- `-verify_hostname app.example.test` yêu cầu xác minh danh tính certificate cho tên đó trong cơ chế OpenSSL hỗ trợ.

Chúng không tự đồng nghĩa nhau. Trên các bản OpenSSL, cách báo lỗi/exit code và tùy chọn `-brief` có thể khác; cần đọc output/verify return code và kiểm tra phiên bản. Nếu dùng CA nội bộ, phải cung cấp trust store hợp lệ theo chính sách; **không bỏ xác minh certificate để coi TLS “đúng”**.

Nếu mở `openssl s_client` rồi gửi HTTP bằng tay, request phải đúng cú pháp giao thức đã thương lượng. Một kết nối chỉ TLS mặc định **không tự tạo HTTP/2 frames**; muốn thử Host/route HTTP chính xác, dùng curl và xem `http_version`.

### 9.1. Đối chứng SNI có và không có trên lab

Một số phiên bản OpenSSL có tùy chọn `-noservername` để thử không gửi SNI. Khi thiết bị trả default certificate hoặc không phục vụ site, đây có thể là hành vi thiết kế. Không khẳng định “server hỏng” chỉ vì test **không SNI** thất bại trong khi browser gửi SNI hợp lệ.

### 9.2. Khi chứng chỉ hợp lệ nhưng HTTP vẫn sai

Nếu `openssl s_client` với SNI `app.example.test` trả chain và hostname hợp lệ, nhưng curl với URL đó trả `404`, điều này giúp tách:

1. TLS virtual server/certificate **có vẻ đúng** trong phép thử.
2. HTTP route, Host/:authority, path, auth hoặc backend **vẫn có thể sai**.
3. Cần lấy log L7, vhost match, upstream status và request ID.

Ngược lại, nếu TLS không kết nối hoặc cert mismatch, không ưu tiên chỉnh HTTP Host trước khi xác minh certificate/SNI/endpoint.

## 10. Kiểm tra từng ranh giới bằng log và capture

### 10.1. Những trường tối thiểu cần log

Ví dụ bảng quan sát cần có ở **mỗi hop có TLS/HTTP termination**:

| Trường | Câu hỏi trả lời |
| --- | --- |
| Timestamp có timezone | Request thuộc cùng cửa sổ nào? |
| Connection peer source IP:port | Ai kết nối trực tiếp tới hop? |
| Local destination IP:port / listener | Gói tới VIP, interface và port nào? |
| TLS SNI nhận được | Client của **chặng đó** yêu cầu TLS name nào? |
| HTTP Host và/hoặc :authority | Client của chặng đó gửi HTTP origin nào? |
| XFF/Forwarded raw + kết quả trusted client IP | Header thực và cách proxy tính client identity |
| Request ID/trace ID | Nối request giữa edge/ingress/backend |
| HTTP status và upstream status | Lỗi phát sinh ở proxy hay upstream? |
| Upstream address, TLS SNI outbound | Proxy kết nối/chứng thực backend nào? |
| TCP/TLS/response timings | Chậm ở connect, handshake hay chờ upstream? |

Không nhất thiết mọi nền tảng đều có đủ các trường. Đánh dấu “unknown/not logged” khi không biết; **không tự gán SNI outbound bằng Host inbound**.

### 10.2. NGINX: ví dụ read-only logging quan sát Host, SNI, peer

Đây là **ví dụ cấu hình để hiểu trường**, không phải chỉ thị chỉnh production:

~~~nginx
log_format routing_trace
  '$time_iso8601 id=$request_id '
  'peer=$remote_addr host=$host raw_host="$http_host" '
  'tls_sni="$ssl_server_name" '
  'xff="$http_x_forwarded_for" '
  'xfh="$http_x_forwarded_host" xfp="$http_x_forwarded_proto" '
  'status=$status upstream=$upstream_addr upstream_status=$upstream_status '
  'request_time=$request_time upstream_time=$upstream_response_time';

access_log /var/log/nginx/routing-trace.log routing_trace;
~~~

Diễn giải:

- `$remote_addr` là địa chỉ client của NGINX **theo cách module realip đang cấu hình**; có thể là proxy IP hoặc đã được rewrite từ trusted header.
- `$http_host` là giá trị header Host mà NGINX nhận theo ngữ cảnh request HTTP; `$host` có cơ chế chọn/chuẩn hóa/fallback và có thể khác `$http_host`, đặc biệt khi port hay Host thiếu.
- `$ssl_server_name` là TLS SNI của **connection vào NGINX** khi NGINX terminate TLS, không phải SNI mà NGINX tự gửi tới upstream.
- `$http_x_forwarded_for` là nội dung header XFF nhận được; **không tự là client IP đã xác minh**.
- `$upstream_addr` cho biết upstream endpoint mà proxy đã sử dụng, hỗ trợ xác định đúng backend/route.

Nếu NGINX làm TLS pass-through ở tầng stream mà **không terminate TLS**, log HTTP location như trên không áp dụng cho payload HTTP đang mã hóa. Cần chọn log đúng listener/module.

### 10.3. Packet capture có thể và không thể nói gì?

~~~bash
# Trên Linux tại interface được phép, tối đa 150 gói
sudo tcpdump -ni eth0 -tttt -c 150 \
  'host 203.0.113.10 and tcp port 443'
~~~

Capture thường có thể cho biết:

- IP/port **nguồn và đích** tại điểm đo, SYN/SYN-ACK/ACK, FIN/RST;
- TCP retransmission, timing và chiều gói;
- Thông tin TLS handshake quan sát được nếu capture/decoder hỗ trợ (ví dụ SNI ClientHello chưa ECH);
- Sự thay đổi 5-tuple qua NAT nếu có capture hai phía.

Capture TLS **không tự đọc được HTTP Host/:authority** trong dữ liệu đã mã hóa. Nếu muốn xác minh Host, dùng log tại TLS terminator hoặc DevTools/HTTP client logs; không coi “pcap không thấy Host” là header không được gửi.

Nếu dùng HTTP/3/QUIC trên UDP/443, các chi tiết SNI, HTTP authority và capture khác TCP/TLS. Cần QUIC endpoint log/qlog, protocol/version, TLS/ECH behavior và access log ở edge; đừng áp bộ lọc `tcp port 443` rồi nói HTTP/3 không có lưu lượng.

### 10.4. Đối chiếu qua NAT bằng cả source và destination

~~~text
Client:     10.24.8.15:52341 -> 203.0.113.10:443
VPN/NAT:    198.51.100.25:61003 -> 203.0.113.10:443
Edge TCP:   peer=198.51.100.25:61003
Edge HTTP:  Host=app.example.test, SNI=app.example.test
Backend TCP: peer=10.0.2.20:51111
Backend HTTP: XFF=198.51.100.25,10.0.1.10
~~~

Để kết nối chính xác một người dùng với backend request, cần map `10.24.8.15:52341 ↔ 198.51.100.25:61003` trong NAT log, map edge request ID, rồi theo hop. Địa chỉ egress chung không đủ để tìm một cá nhân cụ thể; phải tôn trọng quy trình xử lý dữ liệu và quyền truy cập log.

## 11. Chẩn đoán reverse proxy re-encrypt: TLS SNI outbound và HTTP Host

Giả sử ingress nhận `https://app.example.test`, rồi truy cập upstream TLS có certificate `backend.internal.example.test`. Hai quyết định độc lập:

1. **HTTP Host forwarded** nên là gì để backend chọn đúng ứng dụng?
2. **TLS SNI và verify hostname outbound** nên là gì để xác thực upstream hợp lệ?

Một ví dụ NGINX minh họa:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    # Chứng chỉ frontend được quản lý ở đây (đường dẫn minh họa)
    ssl_certificate     /etc/nginx/tls/public.crt;
    ssl_certificate_key /etc/nginx/tls/public.key;

    location / {
        # Giữ HTTP virtual host gốc nếu backend mong đợi host này
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;

        # Ở Internet trust boundary, thiết lập nguồn bằng peer đã kiểm chứng.
        # Với chuỗi trusted proxy khác, quy tắc append/sanitize phải được thiết kế riêng.
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_pass https://backend.internal.example.test:8443;

        # TLS outbound dùng tên certificate upstream, có thể KHÁC Host HTTP
        proxy_ssl_server_name on;
        proxy_ssl_name backend.internal.example.test;
        proxy_ssl_verify on;

        # Cần cấu hình CA trust phù hợp cho backend certificate trên hệ thống thật.
    }
}
~~~

**Đây là minh họa ngữ nghĩa, không phải cấu hình production có thể copy nguyên.** Các certificate/trust, allowlist, forwarded headers, upstream load balancing và request ID phải thiết kế theo hệ thống. Đặc biệt, nếu `$remote_addr` đã bị module realip rewrite dựa trên trusted chain, nó có thể không còn là TCP peer ban đầu; đừng dùng nó như dữ liệu không thể giả mạo mà không biết realip settings.

### 11.1. Trường hợp upstream cần Host khác

Có backend chỉ phục vụ virtual host `backend.internal.example.test`. Khi đó việc giữ `Host: app.example.test` có thể trả 404; phải xác định contract route backend và có thể gửi Host upstream tương ứng. Nhưng khi ứng dụng dựng redirect/cookie từ Host, đổi sang hostname nội bộ có thể khiến response lộ URL nội bộ hoặc redirect sai.

Vì vậy thay Host không phải “cách chữa 404 chung”. Hãy chọn:

- Backend route theo public host hay internal host?
- TLS certificate upstream hợp lệ với tên nào?
- Header `X-Forwarded-Host`/`Forwarded host` có được app tin từ proxy đáng tin không?
- App dùng scheme thật của người dùng là HTTPS hay đang nhận HTTP plain nội bộ?
- Có nhiều tenant chia cùng backend không và làm sao tránh Host injection?

### 11.2. Quên SNI outbound hoặc bỏ verify certificate

Nếu ingress dùng HTTPS upstream nhưng không gửi SNI, upstream shared VIP có thể trả **default certificate** hoặc route khác. Nếu ingress bỏ xác minh hostname, handshake có thể vẫn hoàn tất nhưng mất thuộc tính xác thực upstream. Khi sự cố 502 do mismatch certificate, không nên chữa bằng tắt verification; cần sửa **SNI, name verification, CA trust, upstream DNS/endpoint** cho đúng thiết kế.

### 11.3. Host sai khi http → https redirect

Một request qua CDN nhận HTTPS, nhưng upstream app nhìn scheme HTTP do CDN/ingress terminate TLS và gửi HTTP clear bên trong. Nếu app không được cấu hình tin `X-Forwarded-Proto` của proxy, nó có thể redirect lặp:

~~~text
Browser HTTPS -> Edge TLS -> App sees HTTP -> returns 301 HTTPS
Browser HTTPS -> Edge TLS -> App sees HTTP -> returns 301 HTTPS
...
~~~

Ngược lại, nếu app tin `X-Forwarded-Proto: https` từ **bất kỳ client Internet** thì có thể bị spoof. Cần cấu hình **trusted proxy addresses/number of hops**, rồi ghi `scheme` thực theo từng chặng.

## 12. L4 pass-through, SNI routing và PROXY protocol

### 12.1. TLS pass-through: LB không biết HTTP Host

Trong mô hình TCP pass-through, L4 LB chuyển byte TLS mà không terminate. Nó có thể chọn backend dựa trên VIP/port và đôi khi phân tích ClientHello để lấy SNI chưa mã hóa. Nhưng HTTP Host/:authority được mã hóa **bên trong TLS**, chỉ backend terminate TLS mới đọc được.

~~~mermaid
flowchart LR
    C["Client TLS SNI app.example.test"] --> L["L4 LB<br/>TCP pass-through"]
    L --> B1["Backend A terminate TLS<br/>đọc Host sau handshake"]
    L --> B2["Backend B terminate TLS<br/>đọc Host sau handshake"]
~~~

Khi có **ECH**, một thiết bị trung gian chỉ nhìn được thông tin ClientHello bên ngoài theo thiết kế, không nhất thiết thấy origin SNI thật để route. Cần xác minh khả năng ECH của client/edge và kiến trúc định tuyến, không dựa vào một bản capture lỗi để suy “SNI rỗng”.

### 12.2. Preserve client IP, SNAT hoặc PROXY protocol

Ba lựa chọn không đồng nghĩa:

- **Preserve source IP/DSR/routed mode:** backend có thể nhìn địa chỉ client thật ở TCP peer theo thiết kế topology/return path.
- **SNAT/full proxy:** backend nhìn IP LB/proxy, phải dùng metadata tin cậy nếu cần original address.
- **PROXY protocol:** gửi metadata IP gốc ngay đầu luồng kết nối upstream; backend cần được cấu hình parser tương ứng và chỉ cho LB tin cậy kết nối.

Nếu LB gửi PROXY v2 nhị phân tới listener TLS không hiểu PROXY, server có thể ghi `wrong version number` hoặc handshake failure dù DNS và TCP đúng. Để điều tra, xem một vài byte đầu kết nối ở backend **trong lab/điểm được phép** cùng cấu hình listener; tránh đổi LB backend protocol ngẫu nhiên trên sản xuất.

### 12.3. Khi nào cần log proxy protocol?

Ở listener hỗ trợ PROXY protocol, thường có trường phân biệt:

- **Real peer/source of TCP connection:** IP LB;
- **Proxied client address:** địa chỉ mà LB khai báo trong PROXY header;
- **Listener TLS SNI:** tên từ TLS ClientHello sau khi parser bỏ PROXY prefix;
- **HTTP Host:** chỉ xuất hiện sau TLS termination.

Nếu nền tảng map proxied client sang `remote_addr`, hãy log thêm địa chỉ peer ban đầu nếu có thể. Không dùng một trường “remote” không rõ định nghĩa để chứng minh IP gốc.

## 13. Health check và routing: vì sao probe xanh nhưng request người dùng sai?

Load balancer có thể kiểm tra backend bằng:

- TCP connect tới IP:port, **không có Host hay SNI**;
- TLS handshake với hostname/sni mặc định;
- HTTP GET `/health` với Host do LB đặt;
- HTTPS health check có SNI và Host khác request người dùng;
- gRPC Health Checking với :authority hoặc service name cụ thể.

Một kết quả “healthy” chỉ xác minh **đúng phép kiểm tra được cấu hình**.

### Ví dụ mâu thuẫn có thể lý giải

~~~text
LB health:
  TCP to 10.0.3.31:8443 -> success
  Host: backend.internal.example.test
  SNI: backend.internal.example.test
  GET /health -> 200

User request:
  Host: app.example.test
  SNI at frontend: app.example.test
  Ingress to backend SNI: backend.internal.example.test
  GET /orders -> 404
~~~

Điều này **không mâu thuẫn**: health check vào một route/host/path khác. Cần kiểm tra Host mà proxy forward với contract của backend; health 200 không chứng minh vhost cho `/orders` đã đúng.

### 13.1. Source IP của health checker có thể khác client

Firewall phía backend có thể allow IP của LB health checker nhưng deny IP của một proxy dataplane khác, hoặc health check chạy qua management plane/zone khác. Khi health xanh nhưng request 502, đối chiếu **source IP:port, destination, SNI, Host, route và thời điểm** của health check với real traffic, không chỉ dựa trên “backend ping được”.

## 14. Quy trình cô lập sự cố theo ranh giới

~~~mermaid
flowchart TD
    A["Ghi URL, nguồn, thời gian, HTTP/gRPC triệu chứng"] --> B["DNS A/AAAA và IP/POP thực client kết nối"]
    B --> C["Client -> edge: TCP/QUIC, TLS SNI, certificate"]
    C --> D{"TLS/transport tới edge thành công?"}
    D -->|Không| E["DNS/IP/route/ACL, TLS SNI, cert và edge listener"]
    D -->|Có| F["Edge HTTP Host/:authority, route, status, request ID"]
    F --> G{"Edge gửi request tới upstream?"}
    G -->|Không| H["Rule/vhost/host validation, cache, auth, WAF, redirect"]
    G -->|Có| I["Upstream source/dest IP, TLS SNI outbound, Host forwarded"]
    I --> J{"Backend có nhận và trả đúng route?"}
    J -->|Không| K["PROXY protocol, upstream TLS, backend vhost, source allowlist"]
    J -->|Có| L["App logic, HTTP/gRPC status, dependency, timeout"]
    E --> M["Đối chứng một biến, xác minh tại ranh giới"]
    H --> M
    K --> M
    L --> M
    M --> N["Kết luận theo bằng chứng, thay đổi có phê duyệt, đo lại"]
~~~

### Bước 1 — Ghi đầy đủ điều người dùng thấy

Một ticket tốt:

> Từ 09:00–09:15 (UTC+7), người dùng VPN mở `https://app.example.test/orders` nhận 421 trong 4/20 request. Client dùng IPv6, Host/:authority `app.example.test`, edge POP B; người dùng LAN dùng IPv4 edge POP A không lỗi. Cần đối chiếu SNI, routing và connection reuse ở POP B.

Một ticket kém: “Proxy lỗi host.” Nó chưa chỉ ra origin, source, endpoint, status, path hoặc thời điểm.

### Bước 2 — Xác định endpoint thật của client

- Thu DNS A/AAAA và địa chỉ `remote_ip` mà HTTP client sử dụng.
- Ghi source network, VPN, corporate proxy và IPv4/IPv6.
- Kiểm tra TCP/QUIC connect, TLS SNI/certificate rồi HTTP Host/:authority.
- Ghi CDN POP/edge ID từ log hợp lệ; **không suy từ IP nếu không có mapping**.

Nếu DNS trỏ nhiều IP, dùng `curl --resolve` có quyền để kiểm tra từng IP **cùng hostname/SNI/Host**. Không đổi DNS hệ thống chỉ để đối chứng.

### Bước 3 — Theo request ID từ edge tới backend

- Ở edge: request ID, inbound peer IP, SNI, Host/:authority, status và upstream.
- Ở ingress: peer IP (edge), upstream TLS SNI, Host nhận/forward, XFF raw và địa chỉ client **đã tính qua trusted chain**.
- Ở backend: peer IP (ingress), Host, route match, HTTP/gRPC status, request ID.
- Ở firewall/NAT: source/dest IP:port, direction và mapping thời gian.

Không thấy log backend chưa chứng minh backend bị down: request có thể bị trả ở edge cache/WAF/vhost hoặc lỗi upstream connect trước khi ứng dụng ghi access log.

### Bước 4 — Chọn một phép thử phân biệt

| Hai giả thuyết cạnh tranh | Phép thử có khả năng phân biệt |
| --- | --- |
| DNS/CDN chọn sai edge vs Host route sai | Giữ URL/Host/SNI bằng `--resolve`, đổi chỉ IP edge, so routing log |
| TLS SNI outbound sai vs HTTP Host upstream sai | Đo upstream TLS handshake/cert/SNI riêng, rồi log Host đã đến backend |
| Client bị deny theo IP vs XFF spoof/trust sai | So TCP peer, NAT log, trusted-proxy chain và rule match |
| Cấu hình PROXY protocol mismatch vs lỗi certificate | Xem listener mode và byte đầu upstream flow; log TLS có parse đúng không |
| Redirect loop do scheme vs backend thực sự trả 404 | So `Location`, XFP/Forwarded proto, vhost route và path |
| Health check dùng route khác vs backend hỏng | Tái hiện health và user request cùng Host/SNI/path/source có quyền |

### Bước 5 — Kiểm tra lại sau thay đổi

Một thay đổi đáng tin cần chứng minh **trước/sau** trên cùng endpoint/source/condition:

1. DNS/IP/edge có còn đúng không?
2. Inbound TLS SNI chọn đúng certificate và vhost?
3. HTTP Host/:authority được route đúng?
4. Upstream TLS SNI/verify hostname hợp lệ?
5. Backend nhận client identity theo trusted chain, không tin dữ liệu spoof?
6. Status, request ID, redirect URL, gRPC status và body đúng?
7. Request từ **origin/host/IP không được phép** vẫn bị từ chối theo chính sách?

Tránh “sửa thành công” bằng cách tắt TLS verification, chấp nhận mọi Host, tin mọi XFF hoặc mở firewall toàn mạng.

## 15. Tám tình huống thực tế

### Tình huống A — Đổi DNS chưa chắc sửa 404 default vhost

**Triệu chứng:** `curl` dùng URL `https://app.example.test` tới VIP thành công TLS nhưng trả 404 default page.

**Bằng chứng giả định:** `remote_ip=203.0.113.10`, SNI `app.example.test`, certificate hợp lệ. Edge log ghi Host `app.example.test` nhưng route table chỉ có `apps.example.test`.

**Suy luận:** TCP và TLS đến edge đã hoạt động; cần điều tra **vhost/route mismatch**. Chỉnh DNS không giải quyết một route đang cấu hình sai trên edge. Sau sửa có kiểm soát, xác minh request ID vào đúng backend và HTTP 200, đồng thời không làm host lạ route vào service nhạy cảm.

### Tình huống B — TLS SNI outbound sai khi ingress gọi backend

**Triệu chứng:** frontend cert hợp lệ, edge trả `502`, backend HTTPS vhost chung một IP.

**Bằng chứng:** ingress gửi TLS tới `10.0.3.31:8443` nhưng không gửi SNI hoặc dùng `app.example.test`; backend certificate chỉ hợp lệ cho `backend.internal.example.test`. Log ingress ghi lỗi verify upstream hostname.

**Suy luận:** **chặng ingress → backend** có lỗi TLS name/config; Host HTTP có thể chưa hề tới backend. Cần thiết lập SNI outbound và verify name theo certificate hợp lệ, CA trust đúng; không tắt verify để chữa 502.

### Tình huống C — Backend log toàn IP proxy, rate-limit khóa nhầm khách

**Triệu chứng:** nhiều người dùng độc lập cùng bị HTTP 429, backend log `remote_addr=10.0.2.20`.

**Bằng chứng:** ingress tạo TCP mới đến backend; backend rate-limit theo peer IP thay vì trusted client IP. Edge có XFF được sanitize, nhưng app chưa bật/trust proxy mapping.

**Suy luận:** rate-limit đang gom mọi client vào **một proxy peer IP**. Cần cấu hình trusted proxy chain và rate-limit key phù hợp, không coi “mọi user cùng IP” là sự thật. Kiểm thử IP spoof và NAT users trước khi triển khai.

### Tình huống D — Client giả mạo X-Forwarded-For để vượt IP allowlist

**Triệu chứng:** log cho thấy client IP `127.0.0.1` hoặc dải tin cậy trên request Internet.

**Bằng chứng:** nguồn public gửi `X-Forwarded-For: 127.0.0.1`, edge append thay vì xóa header không tin, backend lấy phần tử trái nhất làm client ID.

**Suy luận:** **trust boundary sai**. Cần edge loại bỏ/thiết lập lại metadata đầu vào theo peer quan sát, backend chỉ tin các proxy đã xác minh. Kiểm thử an toàn với test source thuộc quyền quản lý; không dùng một IP header làm cơ chế xác thực độc lập.

### Tình huống E — PROXY protocol bật một phía, TLS không bắt tay

**Triệu chứng:** health check TCP/443 thành công nhưng client bị TLS handshake failure khi qua L4 LB.

**Bằng chứng:** LB gửi PROXY v2 trước TLS ClientHello, backend TLS listener không bật parse PROXY. Capture/backend log cho thấy luồng bắt đầu bằng PROXY prefix thay vì TLS record.

**Suy luận:** protocol framing giữa LB/backend không khớp, không phải DNS hoặc certificate của public site. Cấu hình lại **cả hai phía** theo kiến trúc và chỉ cho LB tin cậy kết nối. Không bỏ PROXY trên một listener đang cần client metadata mà không đánh giá tác động.

### Tình huống F — Redirect HTTPS vòng lặp do X-Forwarded-Proto

**Triệu chứng:** browser nhận nhiều `301 Location: https://app.example.test/login` đến cùng URL.

**Bằng chứng:** CDN terminate HTTPS nhưng upstream app nhận HTTP; ingress không đặt XFP/Forwarded proto hoặc app không tin proxy đúng cách, nên app luôn thấy scheme HTTP và redirect sang HTTPS.

**Suy luận:** lỗi **phục hồi scheme public** qua tầng TLS termination, không phải IP routing. Kiểm tra proxy trust, redirect generation, scheme và hostname; không chấp nhận XFP từ mọi client.

### Tình huống G — HTTP/2 trả 421 theo một số connection

**Triệu chứng:** HTTP/1.1 request qua edge tốt, một nhóm HTTP/2 request trả `421 Misdirected Request`.

**Bằng chứng:** HTTP/2 client tái sử dụng connection cho một origin khác trong điều kiện coalescing; edge/backend virtual host policy không chấp nhận `:authority` của request trên connection/SNI hiện tại.

**Suy luận:** điều tra **HTTP/2 :authority, SNI, connection coalescing, cert SAN và vhost mapping**. Không mặc định TCP mất gói. Dùng HTTP/1.1 vs HTTP/2 làm đối chứng và log đúng :authority; không tắt HTTP/2 toàn hệ thống nếu có thể sửa routing.

### Tình huống H — gRPC health tốt nhưng RPC nghiệp vụ sai authority

**Triệu chứng:** LB báo gRPC backend healthy, nhưng client nhận `UNAVAILABLE` hoặc `404/421` ở proxy cho một method.

**Bằng chứng:** health RPC dùng `:authority=backend.internal.example.test`, trong khi client dùng `:authority=grpc.example.test`. Proxy chỉ route service theo một authority; backend log không thấy method bị lỗi.

**Suy luận:** cần so **gRPC authority, upstream SNI, service/method, log proxy và grpc-status**. Health check đi route khác không phủ nhận lỗi HTTP/2 virtual host. Không đổi TCP keepalive chỉ vì channel báo disconnected/retry.

## 16. Những bẫy suy luận cần tránh

| Kết luận vội | Vì sao chưa đủ | Kiểm tra đúng |
| --- | --- | --- |
| “DNS trả đúng IP nên Host/SNI chắc chắn đúng.” | DNS/IP, TLS SNI và HTTP Host được chọn ở lớp khác nhau | Ghi IP remote, inbound SNI, Host/:authority riêng |
| “Host và SNI khác nhau nghĩa là cấu hình lỗi.” | Reverse proxy re-encrypt có thể dùng SNI nội bộ, Host public | Xem contract từng chặng và certificate |
| “TLS thành công thì vhost HTTP chắc chắn đúng.” | HTTP route kiểm Host/:authority sau handshake | So HTTP status và vhost logs |
| “HTTP 404 nghĩa backend down.” | Default vhost/route có thể trả 404 | Xem request ID và upstream/backend log |
| “Backend remote_addr là IP khách hàng.” | Backend có thể chỉ thấy IP proxy/LB | Xem NAT/full-proxy và trusted metadata |
| “XFF trái nhất luôn là client IP thật.” | Client có thể spoof header ở trust boundary | Xóa nguồn không tin, xử lý trusted chain |
| “Header Forwarded do client gửi đáng tin.” | Header HTTP có thể tự đặt | Chỉ tin proxy đã xác minh |
| “PROXY protocol là header HTTP.” | Nó là prefix của luồng transport upstream | Kiểm tra listener mode, parser và trust |
| “Bật PROXY v2 ở LB là backend sẽ tự hiểu.” | Backend phải hỗ trợ/bật parser đúng | So cấu hình hai đầu và byte đầu stream |
| “LB healthy chứng minh mọi Host/SNI đều tốt.” | Health check dùng host/path/source khác | So chính xác health và user flow |
| “curl -H Host với URL IP mô phỏng browser như nhau.” | SNI/cert hostname có thể khác khi URL dùng IP | Dùng URL hostname với `--resolve` |
| “SNI luôn đọc được từ pcap.” | ECH và QUIC làm giới hạn quan sát | Đọc TLS endpoint log, ghi ECH |
| “Một TCP connection luôn một HTTP origin.” | HTTP/2 coalescing có điều kiện | Xem :authority, SNI, cert và 421 |
| “XFP=https từ Internet chứng minh client dùng HTTPS.” | Header có thể spoof | Dùng giá trị từ trusted TLS terminator |
| “Tắt xác minh TLS sẽ chữa được mọi 502.” | Che lỗi cert/SNI và giảm an toàn | Sửa hostname, CA trust, upstream TLS |
| “Chỉ cần IP để nối log NAT tới người dùng.” | NAT nhiều flow; source port/time thay đổi | Dùng mapping 5-tuple, timestamp và request ID |

## 17. Bài thực hành có đáp án định hướng

### Bài tập 1 — Phân loại Host, SNI và IP của một request

Dữ liệu:

~~~text
URL: https://app.example.test/orders
DNS: 203.0.113.10
Client TCP: 198.51.100.25:61003 -> 203.0.113.10:443
TLS SNI inbound: app.example.test
HTTP Host: app.example.test
Edge -> ingress TCP: 10.0.1.10:46400 -> 10.0.2.20:443
TLS SNI upstream: ingress.internal.example.test
Ingress HTTP Host: app.example.test
~~~

**Câu hỏi:** Host và SNI đã “mâu thuẫn” chưa? Ingress peer IP là gì?

**Hướng giải:** không nhất thiết, vì TLS được terminate rồi tạo kết nối outbound với certificate identity riêng. Ingress thấy peer TCP `10.0.1.10`, không phải `198.51.100.25`; cần metadata được edge thiết lập đáng tin để biết client nhìn từ edge.

### Bài tập 2 — curl -H Host và --resolve khác nhau thế nào?

Hai lệnh trong lab:

~~~bash
curl -v -H 'Host: app.example.test' https://203.0.113.10/health
curl -v --resolve app.example.test:443:203.0.113.10 https://app.example.test/health
~~~

**Câu hỏi:** lệnh nào thường gần với browser mở URL hostname? Vì sao?

**Hướng giải:** lệnh thứ hai vì URL hostname dùng cho TLS SNI/certificate verification và HTTP Host, nhưng IP đã được cố định. Lệnh thứ nhất dùng URL IP literal, có thể không gửi SNI hostname hoặc verify certificate theo IP, dẫn tới khác biệt không liên quan vhost HTTP.

### Bài tập 3 — Backend nhận IP nào nếu full proxy?

Sơ đồ: client `198.51.100.25` → CDN `10.0.1.10` → ingress `10.0.2.20` → backend. CDN và ingress đều terminate và tạo kết nối mới.

**Hỏi:** backend thường thấy IP TCP peer nào? XFF nào hợp lý nếu edge đã sanitize?

**Gợi ý:** peer TCP backend là `10.0.2.20`. Edge có thể đặt XFF `198.51.100.25` và ingress append `10.0.1.10` nếu thiết kế; backend phải dùng trust chain, không tự tin XFF từ nguồn bất kỳ.

### Bài tập 4 — Phân biệt upstream SNI và HTTP Host

~~~text
Ingress → backend TCP connect: success
Ingress → backend TLS handshake: verify hostname mismatch
Ingress sent SNI: app.example.test
Backend certificate: backend.internal.example.test
HTTP request not forwarded
~~~

**Hỏi:** nên sửa Host header hay TLS SNI/verification trước?

**Hướng giải:** HTTP chưa đến backend; ưu tiên sửa TLS SNI upstream/verify name, CA và endpoint cho đúng certificate. Sau đó mới xem Host route của HTTP khi handshake hợp lệ. Không dùng `proxy_ssl_verify off` như cách chữa lâu dài.

### Bài tập 5 — Phát hiện spoofed XFF

~~~text
External TCP peer to edge: 198.51.100.25
Client-supplied XFF: 127.0.0.1
Edge appended peer without sanitizing:
  X-Forwarded-For: 127.0.0.1, 198.51.100.25
Backend chose leftmost -> trusted admin subnet bypass
~~~

**Hỏi:** trust boundary nào sai và khắc phục theo nguyên tắc nào?

**Gợi ý:** edge đã tin/giữ header do client Internet đặt, backend lại lấy trái nhất làm client thật. Xóa và tái thiết lập metadata tại ingress đầu tiên tin cậy; backend chỉ tin proxy sources xác định, parse chuỗi đúng. Bổ sung auth/authorization thực; đừng chỉ dùng IP trong header.

### Bài tập 6 — PROXY protocol mismatch

~~~text
TCP connect to backend: success
LB configured PROXY v2: enabled
Backend TLS listener PROXY parser: disabled
TLS error: unexpected first bytes / wrong version
~~~

**Hỏi:** đó có phải lỗi certificate không?

**Gợi ý:** chưa. Prefix PROXY v2 được gửi trước TLS ClientHello nên TLS listener không hiểu luồng; cần cấu hình khớp mode protocol hai phía, có quyền và test ở listener/port thích hợp. Sau khi parse đúng, vẫn cần kiểm tra certificate/SNI/HTTP độc lập.

### Bài tập 7 — HTTP/2 421 nhưng HTTP/1.1 200

**Dữ liệu:** edge shared certificate phục vụ nhiều origin, HTTP/2 connection được reuse; request thất bại có `:authority=tenant-b.example.test` nhưng SNI ban đầu là `tenant-a.example.test`. HTTP/1.1 tạo kết nối riêng tới B thì 200.

**Hỏi:** có đủ để kết luận SNI phải luôn giống authority không? Phép thử tiếp?

**Gợi ý:** không. HTTP/2 connection coalescing có điều kiện và server có thể trả 421 khi không chấp nhận origin trên connection đó. Cần so cert SAN/authority route, SNI/certificate, connection reuse, vhost policy và log 421. Xác định tại sao edge coi connection không phù hợp trước khi thay route.

### Bài tập 8 — Đề xuất quy trình cho một sự cố qua VPN

Ticket: “Người dùng VPN vào `app.example.test` đôi lúc 502. DNS trả đúng IP, LB healthy, backend log chỉ có IP ingress”.

**Yêu cầu:** thiết kế ít nhất sáu bước **không thay cấu hình** và hai giả thuyết cạnh tranh.

**Hướng giải:**

1. Ghi thời điểm, nguồn VPN, URL, method, HTTP version, status và request ID.
2. Thu DNS A/AAAA, IP/cổng kết nối thực, edge/POP, IPv4/IPv6 và proxy.
3. Đo TLS inbound SNI/certificate và HTTP Host/:authority trên chính request lỗi.
4. Theo ID tới edge/ingress, xem upstream IP, outbound TLS SNI, Host forwarded và 502 reason.
5. So backend log/health check có **cùng Host/SNI/path/source** không.
6. So NAT/ACL/flow counters với timeout và packet capture ở ranh giới nếu cần.
7. Giả thuyết H1: upstream TLS/SNI/verification chỉ lỗi ở một ingress; H2: route/backend pool hoặc source allowlist sai từ VPN edge. Chọn phép thử từng ingress/edge với IP cố định và log request ID để phân biệt.
8. Không tự mở XFF trust hoặc tắt TLS verify khi chưa chứng minh root cause.

## 18. Mẫu báo cáo bàn giao

~~~text
Mã sự cố / ảnh hưởng người dùng:
Nguồn client / VPN / egress IP / timestamp / timezone:
URL, hostname, method/path, HTTP version, gRPC method nếu có:
DNS A/AAAA/HTTPS, resolver, IPv4/IPv6, IP remote:
Client source IP:port -> edge destination IP:port:
TLS SNI inbound, certificate identity, verify result:
HTTP Host hoặc :authority, path, request ID:
Edge/POP, listener, route/vhost được chọn:
Edge peer IP và header XFF/Forwarded raw:
Nguồn mà edge tin cậy, chính sách sanitize forwarded headers:
Edge -> ingress source/dest IP:port, TLS SNI outbound, Host:
Ingress trusted client IP và cách tính, XFF chain:
Ingress -> backend source/dest IP:port, TLS SNI, cert/CA verify:
PROXY protocol on/off/v1/v2 ở từng đầu tương ứng:
Backend TCP peer IP, HTTP Host/:authority, vhost/tenant match:
X-Forwarded-Host/Proto hoặc Forwarded host/proto:
Status HTTP/gRPC, upstream status, timing và error message:
Connection reuse, HTTP/2 coalescing, redirect Location:
Health check: source, Host, SNI, URL/method, backend:
Log/capture point, NAT mapping, firewall policy, thời điểm:
So sánh đối chứng cùng hostname/IP/source/time:
Quan sát xác minh:
Giả thuyết ưu tiên và chứng cứ:
Giả thuyết cạnh tranh, điều chưa chứng minh:
Phép thử phân biệt tiếp theo / quyền thực hiện:
Thay đổi được phê duyệt, rollback, kết quả đo lại:
Kiểm tra host/origin/source không được phép còn bị từ chối:
~~~

Mẫu chỉ có giá trị khi **mỗi giá trị gắn với đúng chặng và nguồn**. Một dòng “IP client 10.0.2.20” thiếu ngữ cảnh không nói đó là TCP peer backend, địa chỉ proxy đã rewrite hay IP do header cung cấp.

## 19. Ghi nhớ

- **DNS hostname/IP đích**, **IP nguồn của kết nối**, **TLS SNI** và **HTTP Host/:authority** thuộc những lớp/điểm thời gian khác nhau. Chúng thường trùng ở client đơn giản nhưng có thể khác **đúng thiết kế** khi qua proxy/LB.
- TLS termination và re-encryption tạo **kết nối mới với SNI mới**; Host HTTP có thể được giữ hoặc đổi theo hợp đồng routing backend. Không suy outbound SNI từ inbound SNI.
- **Backend TCP peer** thường là proxy/LB, không nhất thiết là client cuối. Muốn client IP gốc phải hiểu **NAT mapping**, trusted forwarded headers hoặc PROXY protocol.
- **X-Forwarded-For, Forwarded, X-Real-IP** là metadata có thể bị giả mạo. Chỉ tin sau khi xác định proxy/nguồn đáng tin và quy tắc sanitize/parse đúng; không dùng header tự khai báo làm quyền truy cập.
- **PROXY protocol** là prefix transport trước TLS/HTTP của connection upstream, không phải HTTP header. Cả LB và listener phải cấu hình cùng chế độ.
- `curl --resolve` giúp cố định IP mà giữ hostname/SNI/Host, còn `curl -H 'Host: ...'` cố ý thay Host; `openssl s_client -servername ... -verify_hostname ...` giúp tách TLS SNI/verify. Chúng kiểm tra **những lớp khác nhau**.
- TCP/TLS thành công không chứng minh HTTP virtual host đúng; `404/421/502` cần được liên hệ với **route, Host/:authority, upstream TLS SNI, source identity và log**.
- Health check xanh chỉ nói phép thử health đó thành công; request thật có thể dùng **source, Host, SNI, route hoặc backend khác**.
- Kết luận tốt nhất phải dựa trên **DNS/IP/capture/client result + edge/ingress/backend logs cùng request ID**. Không sửa DNS, tắt xác minh TLS, chấp nhận Host tùy ý hoặc tin XFF từ Internet theo phỏng đoán.

**Nguyên tắc cuối:** trước khi nói “proxy chuyển sai request”, hãy xác định **request nào, đi qua những kết nối nào, từng chặng thấy IP nguồn/đích gì, TLS SNI là gì, HTTP Host/:authority là gì, và thông tin client gốc được chuyển tiếp qua ranh giới tin cậy ra sao**. Một sơ đồ đúng cùng số liệu từng chặng thường giúp khoanh vùng lỗi nhanh và an toàn hơn nhiều so với thử đổi cấu hình ngẫu nhiên.
