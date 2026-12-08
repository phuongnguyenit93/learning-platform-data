# Chẩn đoán lỗi đường IPv6 khiến yêu cầu chậm trước khi chuyển sang IPv4

Một ứng dụng gọi `https://api.example.test/health`. DNS trả đồng thời IPv6 (AAAA) và IPv4 (A). Máy khách có IPv6, nhưng đường IPv6 tới đích bị lỗi: kết nối TCP tới IPv6 không nhận SYN-ACK. Vài trăm mili giây hoặc vài giây sau, ứng dụng thử IPv4 và nhận HTTP `200`. Người dùng chỉ thấy trang mở chậm, còn dashboard server báo tỷ lệ HTTP thành công cao; kiểm `ping` IPv4 lại bình thường. Nếu nhìn riêng HTTP status hoặc đường IPv4, ta sẽ bỏ qua **thời gian bị tiêu tốn ở một địa chỉ IPv6 trước khi kết nối IPv4 thắng cuộc**.

Bài thuộc chương **IPv6 và dual-stack** trong mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là hiểu client chọn địa chỉ đích thế nào khi có A và AAAA, vì sao Happy Eyeballs có thể che một lỗi IPv6 nhưng không xóa hoàn toàn độ trễ, cách tách chậm do DNS khỏi chậm do route, TCP, TLS, PMTU hay ứng dụng. Ta sẽ thực hành bằng công cụ Linux, Windows, trình duyệt, packet capture và log client–gateway–server để **khoanh vùng nguyên nhân thay vì tắt IPv6 hoặc đổi cấu hình theo phỏng đoán**.

> **Dữ liệu minh họa:** `api.example.test` và `edge.example.test` là tên ví dụ; `2001:db8:100::20` thuộc dải IPv6 `2001:db8::/32` dành cho tài liệu, `192.0.2.20` thuộc dải IPv4 dành cho tài liệu. Các địa chỉ này **không phải endpoint Internet thực** và các thời gian trong bảng đều **giả định**. Chỉ gửi phép thử tới dịch vụ được cấp phép; không in token, cookie hay dữ liệu nghiệp vụ nhạy cảm vào log chia sẻ.

## 1. Triệu chứng: thành công qua IPv4 không loại trừ lỗi IPv6

Giả sử một lần truy cập có timeline sau:

~~~text
T=0 ms      Client bắt đầu request https://api.example.test/health
T=15 ms     DNS hoàn tất, nhận AAAA=2001:db8:100::20 và A=192.0.2.20
T=20 ms     Client bắt đầu thử TCP tới [2001:db8:100::20]:443
T=270 ms    Client bắt đầu thử TCP tới 192.0.2.20:443
T=300 ms    IPv4 SYN-ACK về; IPv4 TCP handshake hoàn tất
T=350 ms    TLS trên IPv4 thành công
T=380 ms    Server trả HTTP 200
T=...       Kết nối IPv6 không có phản hồi hữu ích, bị hủy/timeout
~~~

Timeline chỉ là **ví dụ mô phỏng** một client có cơ chế thử nhiều địa chỉ. Không phải mọi trình duyệt, SDK hoặc hệ điều hành đều dùng mốc 250 ms, không phải tất cả đều thử IPv6 trước và cũng không phải chúng luôn khởi chạy IPv4 theo cách này. **Hành vi lựa chọn/đua địa chỉ phụ thuộc client, thư viện, DNS, chính sách địa chỉ và trạng thái mạng**.

| Điều người vận hành thấy | Kết luận vội vàng thường sai | Dữ kiện cần thu thêm |
| --- | --- | --- |
| HTTP `200` nhưng total request time cao | «Server mất nhiều thời gian xử lý» | Các lần thử TCP/TLS trước kết nối thành công, DNS và địa chỉ được chọn |
| IPv4 ping và TCP/443 ổn | «Mạng không có vấn đề» | Kiểm AAAA, IPv6 route/ND và kết nối tới IPv6 endpoint |
| `curl -4` nhanh, `curl -6` timeout | «Phải tắt IPv6 toàn mạng» | Phạm vi lỗi: client, VPN, gateway, firewall, một AAAA hay return path |
| Browser nhanh, CLI client chậm | «Lỗi ngẫu nhiên» | Browser có Happy Eyeballs, CLI/SDK có tuần tự hay không, DNS/cache/proxy khác nhau |
| Server không có log request IPv6 lỗi | «Client không hề thử IPv6» | SYN có đến server không? Lỗi có xảy ra trước HTTP/TLS termination không? |
| Một mạng chậm, mạng khác bình thường | «Ứng dụng lỗi theo vị trí» | Source IPv6, prefix, default route, RA/ND, IPv6 firewall, DNS view, VPN path |

### Các tầng phải tách riêng

~~~mermaid
flowchart TD
    A["Ứng dụng gọi hostname"] --> B["DNS: A và AAAA\ncache / split DNS / DoH"]
    B --> C["Lựa chọn địa chỉ nguồn/đích\nthứ tự ứng viên và Happy Eyeballs"]
    C --> D["IPv6 local config\nđịa chỉ, route, RA, Neighbor Discovery"]
    D --> E["IPv6 path: firewall, VPN, WAN,\nreturn route, ICMPv6/PMTU"]
    E --> F["TCP SYN/SYN-ACK hoặc QUIC handshake"]
    F --> G["TLS SNI/CA/SAN/ALPN"]
    G --> H["HTTP/gRPC và ứng dụng"]
    C -. "Ứng viên IPv4 khác" .-> I["IPv4 route / TCP / TLS"]
    I --> H
~~~

**Chẩn đoán đúng nghĩa là xác định tầng đầu tiên không hoàn tất** trên phiên IPv6, không phải chỉ nhìn tầng HTTP cuối cùng của kết nối IPv4 thành công.

## 2. DNS A/AAAA: có IPv6 record chưa chắc client có đường IPv6 tốt

Một hostname dual-stack có thể có:

~~~text
api.example.test.    AAAA    2001:db8:100::20
api.example.test.    A       192.0.2.20
~~~

**AAAA** cung cấp địa chỉ IPv6; **A** cung cấp địa chỉ IPv4. Chúng không bảo đảm rằng endpoint IPv6 và IPv4 đang chạy cùng ứng dụng, dùng cùng CDN node hoặc có đường đi tương đương. Server có thể công bố AAAA trong khi IPv6 firewall chặn port 443; cũng có thể IPv6 tốt nhưng client chọn nguồn IPv6/route sai.

~~~bash
# Chỉ hỏi riêng từng họ địa chỉ; dig có thể dùng resolver khác app thật.
dig api.example.test AAAA
dig api.example.test A

# Trên Linux: cơ chế NSS và cấu hình hệ thống có thể khác dig.
getent ahosts api.example.test

# Kiểm response của DNS resolver cụ thể được phép, nếu cần:
dig @10.0.0.53 api.example.test AAAA
dig @10.0.0.53 api.example.test A
~~~

`10.0.0.53` chỉ là DNS server ví dụ, không phải resolver thực. `dig` thường truy vấn DNS trực tiếp theo cấu hình của công cụ, trong khi ứng dụng có thể dùng **OS DNS cache, `/etc/hosts`, browser DoH, VPN split DNS, service-discovery riêng hoặc proxy**. Phải xác định **A/AAAA mà chính client lỗi đã dùng**, tại đúng thời điểm xảy ra lỗi, không suy từ bản ghi DNS được tra ở máy quản trị khác.

### Các khả năng DNS gây chậm và cách phân biệt

| Vấn đề | Triệu chứng | Phép đo quyết định |
| --- | --- | --- |
| AAAA được trả đúng nhưng IPv6 path lỗi | DNS nhanh; SYN IPv6 không được đáp; IPv4 sau đó thành công | DNS answer timeline, TCP SYN capture và route IPv6 |
| DNS AAAA phản hồi chậm/timeout | Thời gian phân giải tăng **trước khi có connection attempt** | Resolver logs, DNS query/response timestamp, application lookup timing |
| AAAA trỏ tới endpoint sai/cũ | Một IPv6 cụ thể hỏng, IPv4 hoặc IPv6 khác tốt | Kiểm từng AAAA, TTL/cache, CDN/authoritative records và endpoint |
| Split-horizon/VPN DNS | Trong LAN có AAAA khác ngoài Internet | So DNS view của **cùng client** trước/sau VPN theo thiết kế |
| Browser DoH khác OS DNS | Browser và `dig` nhận kết quả khác | Xác định resolver/DoH, cache và URL thật của browser |
| DNS64 trong mạng IPv6-only | AAAA có thể được tổng hợp từ A của dịch vụ IPv4 | Xác định DNS64/NAT64 path; không coi mọi AAAA được tổng hợp là địa chỉ server native IPv6 |

**Đừng gộp «AAAA query chậm» với «IPv6 TCP SYN chậm».** Tầng thứ nhất nằm ở phân giải tên; tầng thứ hai nằm ở đường vận chuyển sau khi đã có địa chỉ. Một lời giải đúng cần có timestamp hoặc telemetry để phân biệt.

## 3. Address selection và Happy Eyeballs thực sự làm gì?

Khi một hostname có nhiều địa chỉ, client phải quyết định:

1. Sử dụng địa chỉ nguồn và đích nào phù hợp với giao diện, scope và chính sách OS?
2. Ưu tiên hoặc sắp xếp ứng viên IPv6/IPv4 theo cơ chế địa chỉ, ví dụ chính sách tương tự **RFC 6724** khi stack có áp dụng?
3. Thử một kết nối rồi chờ lỗi, hay **đua các ứng viên** theo cơ chế Happy Eyeballs?
4. Chọn kết nối nào để gửi TLS/HTTP, hủy những attempt nào, và cache thông tin thành công/thất bại bao lâu?

**Happy Eyeballs** (ví dụ nguyên tắc mô tả trong RFC 8305) giúp ứng dụng dual-stack giảm tác động của một họ địa chỉ lỗi bằng cách thử thêm các ứng viên, thường **không đợi toàn bộ TCP timeout IPv6** mới thử IPv4. Nhưng:

- Không có quy tắc rằng mọi client phải dùng **chính xác 250 ms** trước IPv4.
- Không thể mặc định **IPv6 luôn được thử trước**; trạng thái mạng, chính sách, thứ tự địa chỉ và lịch sử kết nối có thể ảnh hưởng.
- Một số client/SDK **không triển khai Happy Eyeballs**, hoặc triển khai khác giữa các phiên bản. Chúng có thể thử tuần tự, gây chậm hàng giây.
- Với **connection pooling**, client có thể dùng kết nối đã thiết lập mà không tra DNS/đua địa chỉ ở mỗi request. Lỗi xuất hiện chủ yếu khi tạo kết nối mới hoặc pool stale.
- Với **HTTP proxy**, DNS và kết nối tới origin có thể do **proxy** quyết định; việc client chạy `curl -6` tới hostname gốc có thể không tái hiện cùng đường proxy.
- HTTP/3 qua QUIC/UDP có các ứng viên giao thức/địa chỉ và policy fallback riêng; hãy cô lập thử nghiệm HTTPS qua TCP trước khi quy tất cả cho IPv6.

~~~mermaid
sequenceDiagram
    participant C as Dual-stack client
    participant DNS as DNS
    participant V6 as IPv6 2001:db8:100::20
    participant V4 as IPv4 192.0.2.20
    C->>DNS: Tra A + AAAA
    DNS-->>C: Hai ứng viên IPv4/IPv6
    C->>V6: TCP SYN IPv6
    Note over V6: SYN không có SYN-ACK hữu ích
    Note over C: Client dùng lịch thử địa chỉ riêng
    C->>V4: TCP SYN IPv4
    V4-->>C: SYN-ACK IPv4
    C->>V4: TLS + HTTP
    V4-->>C: HTTP response
    Note over C: Kết nối IPv4 thắng;\nIPv6 attempt bị hủy hoặc hết hạn
~~~

### Đọc đúng kết quả từ client

Khi `curl -v` hoặc browser log ghi `Trying [2001:db8:100::20]:443` và sau đó `Trying 192.0.2.20:443`, đó là **bằng chứng client có thử nhiều địa chỉ**. Nhưng một dòng `Trying` chưa chứng minh SYN đã ra NIC; phải kết hợp capture, socket events hoặc log network stack. Tương tự, `Connected to api.example.test (192.0.2.20)` chỉ cho biết **địa chỉ thắng cuộc**, không nói tất cả attempt trước đó và thời gian đã mất.

Một lần truy cập nhanh cũng không bác bỏ lỗi IPv6: Happy Eyeballs có thể **che** lỗi bằng việc dùng IPv4 sớm. Vì thế cần đo **tỷ lệ fail của từng địa chỉ IPv6**, không chỉ quan sát p95 latency cuối cùng của các request thành công.

## 4. IPv6 có địa chỉ chưa chắc đã có tuyến hoạt động

Một host có thể sở hữu nhiều loại địa chỉ IPv6:

| Loại địa chỉ | Ví dụ | Ý nghĩa khi chẩn đoán |
| --- | --- | --- |
| **Link-local** | `fe80::1%eth0` | Chỉ dùng trong link/interface liên quan; default gateway IPv6 thường có địa chỉ link-local |
| **Global Unicast Address (GUA)** | `2001:db8:100::100` (ví dụ tài liệu) | Địa chỉ thuộc phạm vi định tuyến IPv6 toàn cục về mặt loại; không bảo đảm mạng thực cho phép đi đến đích |
| **Unique Local Address (ULA)** | `fd00:10:20::100` | Dùng nội bộ; không mặc nhiên được định tuyến trên Internet công cộng |
| **Temporary/privacy address** | Địa chỉ IPv6 nguồn thay đổi định kỳ theo chính sách | Có thể ảnh hưởng source selection, firewall rules và log correlation |
| **Loopback** | `::1` | Chỉ host cục bộ; không đại diện kết nối đến dịch vụ bên ngoài |

**Không dùng một IPv6 GUA tồn tại trên interface làm bằng chứng có Internet IPv6.** Máy có thể mất default route, nhận Router Advertisement (RA) sai, lỗi Neighbor Discovery, thiếu route trở về hoặc firewall drop.

### SLAAC, RA và DHCPv6 có vai trò nào?

- **Router Advertisement (RA)** là cơ chế quan trọng để host biết các router, prefix và tham số mạng IPv6 trên link theo **Neighbor Discovery**. Nó có thể giúp cấu hình địa chỉ qua **SLAAC** và thiết lập default router theo chính sách OS.
- **DHCPv6** có thể cấp địa chỉ và các thông số khác theo thiết kế mạng, nhưng **không thay thế cách host học default router qua RA** trong mô hình IPv6 tiêu chuẩn thông thường.
- **Neighbor Solicitation (NS) / Neighbor Advertisement (NA)** giúp giải quyết IPv6 next hop thành địa chỉ lớp liên kết và phát hiện khả năng reachability của neighbor.
- Nếu RA/default route hoặc NS/NA bị chặn bởi policy, một host có thể thấy IPv6 address nhưng không gửi được packet tới gateway.

~~~mermaid
flowchart TD
    A["Ứng dụng chọn IPv6 destination"] --> B["OS tìm route và source IPv6"]
    B --> C{"Có route/default gateway hợp lệ?"}
    C -- "Không" --> D["Lỗi local: Network unreachable\nhoặc chọn route khác"]
    C -- "Có" --> E["Neighbor Discovery cho next hop\nNS/NA và neighbor cache"]
    E --> F{"Có thể chuyển packet lên link?"}
    F -- "Không" --> G["Nghi RA/ND, L2/VLAN, ACL ICMPv6"]
    F -- "Có" --> H["IPv6 firewall, VPN, WAN và return path"]
    H --> I["TCP SYN/SYN-ACK hoặc ICMPv6 error"]
~~~

### Route và Neighbor Discovery không giống nhau

Route bảo host **gửi gói tới next hop nào**; Neighbor Discovery giúp host biết **địa chỉ link-layer của next hop và trạng thái neighbor**. Khi `ip -6 route get` trả một tuyến hợp lý nhưng `ip -6 neigh` có entry `FAILED` hoặc `INCOMPLETE`, cần kiểm ICMPv6 NS/NA, VLAN/bridge, RA Guard, ND inspection và link-layer, không chỉ tiếp tục chạy tracepath bên ngoài.

Ngược lại, neighbor của default router `REACHABLE` chỉ chứng minh **next hop gần** hoạt động vào thời điểm đó, chưa chứng minh Internet IPv6 hoặc tuyến trả từ server.

## 5. Đường IPv6 lỗi có thể tạo những kết quả rất khác

| Nơi gặp lỗi | Dấu hiệu từ client | Điểm đo cần làm rõ |
| --- | --- | --- |
| **Không có route IPv6** | `Network is unreachable`, `No route to host` hoặc thất bại nhanh theo OS | Local IPv6 route/source selection, RA |
| **Neighbor Discovery thất bại** | SYN chưa ra khỏi link hoặc chậm đợi NS/NA | Neighbor cache, ICMPv6 type 135/136, gateway ingress |
| **Firewall im lặng drop SYN IPv6** | SYN lặp lại, không SYN-ACK; fallback tới IPv4 | Capture client/firewall/server theo TCP tuple và thời điểm |
| **Firewall trả ICMPv6 unreachable** | Kết nối IPv6 có thể fail nhanh với lỗi rõ | ICMPv6 Type 1 code phù hợp và quoted packet |
| **SYN tới server, SYN-ACK mất chiều về** | Client retransmit SYN; server có thể đã phản hồi | Capture hai chiều, IPv6 return route, ACL/NAT64 policy |
| **IPv6 TCP hoàn tất, TLS lỗi** | TCP connected; TLS alert, hostname/cert mismatch, handshake timeout | SNI, chứng chỉ, TLS log và PMTU |
| **IPv6 TLS thành công, HTTP chậm** | Phản hồi HTTP/TTFB chậm, server logs có request | HTTP proxy/backend, app, downstream; không mặc định path lỗi |
| **PMTU/ICMPv6 Packet Too Big bị chặn** | Gói nhỏ thành công, TCP/TLS/HTTP lớn treo | IPv6 MTU, ICMPv6 Type 2, packet sizes, tunnel |
| **Chỉ một AAAA/CDN node lỗi** | Một số request/ISP/region chậm, các AAAA khác tốt | Đo từng AAAA cùng hostname/SNI và client path |

**TCP timeout không phải bằng chứng rằng router không có route.** Có thể route tồn tại nhưng gói bị firewall drop hoặc chiều về đi khác. Cũng không được dùng **TLS hostname mismatch** làm bằng chứng lỗi IPv6: đó có thể là chứng chỉ sai trên một listener IPv6, trong khi IPv6 transport vẫn tốt.

## 6. Linux: đo IPv6 local trước khi chạm vào server

Mục tiêu ban đầu là xác minh host thực sự có địa chỉ IPv6 dùng được, lựa chọn đúng **source IPv6 và next hop**, Neighbor Discovery tới gateway hoạt động, và IP đích có phản hồi. Ví dụ dưới đây giả định người học có quyền trên **client Linux**; không cần chỉnh network configuration để kiểm.

~~~bash
# Đọc tất cả địa chỉ IPv6 và interface; chú ý scope và tentative/deprecated:
ip -6 address show
ip -br -6 address

# Route IPv6, default route và rule theo policy nếu có:
ip -6 route show
ip -6 rule show

# Route và địa chỉ nguồn kernel sẽ chọn cho IPv6 đích (ví dụ tài liệu):
ip -6 route get 2001:db8:100::20

# Neighbor cache của IPv6; tìm next-hop thật trên interface liên quan:
ip -6 neigh show

# Thử ICMPv6 với một địa chỉ đích được cấp phép:
ping -6 -c 3 2001:db8:100::20

# Nếu cài tracepath và endpoint cho phép ICMPv6:
tracepath -6 2001:db8:100::20
~~~

Đọc các lệnh theo thứ tự:

1. **`ip -6 address show`:** có địa chỉ `scope global`/ULA thích hợp, địa chỉ có ở trạng thái `tentative`, `dadfailed` hoặc `deprecated` không? Một GUA có mặt nhưng `tentative` chưa chắc dùng được cho mọi kết nối. Privacy/temporary IPv6 có thể đổi theo thời gian.
2. **`ip -6 route show`:** có `default via fe80::... dev ...` theo link thích hợp không? Một **default gateway link-local** là bình thường; cần đúng **interface/zone**. VPN/VRF/policy routing có thể khiến route khác dự kiến.
3. **`ip -6 route get`:** kernel chọn source IPv6 nào và dev nào? Nếu source ULA được dùng để gọi Internet mà không có route phù hợp, cần xem chính sách chọn nguồn, prefix và định tuyến. Không giả định source IPv6 là địa chỉ đầu tiên in ra từ `ip addr`.
4. **`ip -6 neigh`:** gateway neighbor có trạng thái `REACHABLE`, `STALE`, `DELAY`, `PROBE` hay `FAILED`? `STALE` tự nó **không phải lỗi**; nó có thể chỉ trạng thái cache cần kiểm reachability lần sau. `FAILED`/`INCOMPLETE` cùng packet loss gợi ý cần kiểm NS/NA.
5. **`ping -6` / `tracepath -6`:** là probe ICMPv6/UDP theo khả năng công cụ. Kết quả phụ thuộc policy/rate-limit và có thể khác TCP/443. Không chỉ dựa vào ping để tuyên bố HTTPS IPv6 hoạt động.

### Trường hợp route chọn sai source

Giả định host có:

~~~text
Interface eth0:
    2001:db8:100::100/64  (địa chỉ minh họa)
    fd00:10:20::100/64    (ULA)

Default route:
    default via fe80::1 dev eth0

ip -6 route get 2001:db8:100::20:
    2001:db8:100::20 via fe80::1 dev eth0 src fd00:10:20::100
~~~

Đây là đầu ra **giả định** để minh họa sai chọn nguồn, không phải ví dụ nói Linux luôn chọn ULA trong tình huống đó. Nếu actual source là ULA khi path chỉ chấp nhận GUA, SYN có thể bị drop ở egress. Cần kiểm **policy source selection, route, prefix, ứng dụng bind source, VPN và firewall rules**, thay vì sửa AAAA của dịch vụ ngay lập tức.

### Link-local address cần interface

Nếu dùng `fe80::1` để ping gateway:

~~~bash
# Link-local phải gắn interface thích hợp; cú pháp hỗ trợ có thể khác OS:
ping -6 -I eth0 -c 3 fe80::1
~~~

Gateway link-local hoạt động chỉ chứng minh **láng giềng gần nhất trả lời**, chưa chứng minh TCP path tới server toàn cầu. Nếu IPv6 RA bị thay đổi, host có thể giữ một default router cũ hoặc địa chỉ không phù hợp. Cần đọc thời hạn route/neighbor và sự kiện mạng trong log hệ điều hành khi sự cố xảy ra.

## 7. curl: đối chiếu IPv6, IPv4 và chế độ tự lựa chọn

Thực hiện ba phép đo riêng trên **cùng máy và cùng đường mạng**:

~~~bash
# IPv6 bắt buộc; lệnh sẽ thất bại nếu không thể thiết lập theo IPv6.
curl -6 -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health

# IPv4 bắt buộc; đây là phép đối chứng, không phải "sửa" lỗi IPv6.
curl -4 -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health

# Cho curl tự lựa chọn theo hành vi/thư viện hiện tại:
curl -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

`-6` và `-4` buộc lựa chọn họ địa chỉ tương ứng **cho kết nối mà curl tự tạo**, nhưng nếu có **HTTP proxy**, nguồn địa chỉ và DNS tới origin có thể do proxy xử lý. Kiểm `-v` xem curl đang kết nối thẳng tới server hay tới proxy. `--connect-timeout` giới hạn giai đoạn kết nối theo ngữ nghĩa của công cụ; `--max-time` giới hạn tổng phép gọi. Chúng **không phải** timeout được cấu hình trong SDK ứng dụng thật.

### Thu các mốc thời gian, không chỉ đọc HTTP status

~~~bash
curl -sS -o /dev/null \
  --connect-timeout 5 --max-time 15 \
  -w 'ip=%{remote_ip} local=%{local_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s http=%{http_code}\n' \
  https://api.example.test/health
~~~

Lưu ý cách đọc: `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` của curl là **các mốc thời gian tính từ đầu request theo định nghĩa của công cụ**, **không** phải các khoảng độc lập có thể cộng thẳng. Ví dụ `time_connect=0.300s` không có nghĩa thời gian TCP handshake **riêng** là 300 ms; nó có thể bao gồm phân giải DNS và các attempt kết nối trước đó. `time_appconnect` thường là lúc TLS handshake xong, chứ không phải latency ứng dụng.

Ví dụ đo giả định:

~~~text
Trên cùng máy, cùng thời điểm, cùng hostname:

curl -6: no TCP connection after 5 s (timeout)
curl -4: tcp=0.040s tls=0.090s total=0.140s http=200
curl auto: ip=192.0.2.20 tcp=0.310s tls=0.350s total=0.400s http=200
~~~

Kết quả này **gợi ý** client tự chọn đã mất thêm thời gian thử IPv6 trước khi dùng IPv4. Tuy vậy, chỉ nhìn mốc connect 0.310 s **không chứng minh chính xác** delay của từng attempt. Đọc thêm verbose trace có timestamp, log network stack hoặc packet capture:

~~~bash
# -v với --trace-time để hiện timestamp cho các thao tác curl.
# Không dùng --trace-ascii trong môi trường có token/payload nhạy cảm
# nếu chưa có quy trình bảo vệ dữ liệu.
curl --trace-time -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health -o /dev/null
~~~

Một client hiện đại có thể dùng các kết nối đã mở sẵn, DNS cache hoặc Fast Open/HTTP connection reuse, nên thời gian của request thứ hai có thể khác request đầu. Khi đo lần đầu, ghi **cold connection/warm connection**, DNS cache và phiên bản curl/TLS backend. Tránh chạy hàng nghìn request tới production chỉ để lấy độ lệch trung bình.

### Cố định từng AAAA nhưng giữ hostname TLS

Nếu DNS trả nhiều AAAA và chỉ một node hỏng, dùng phép thử phù hợp trên IP đã được cho phép:

~~~bash
# Đường IPv6 cụ thể, nhưng hostname URL/SNI/TLS verification vẫn là api.example.test:
curl -6 -v \
  --resolve 'api.example.test:443:[2001:db8:100::20]' \
  --connect-timeout 5 --max-time 15 \
  https://api.example.test/health

# IPv4 endpoint đối chứng, giữ cùng hostname:
curl -4 -v \
  --resolve 'api.example.test:443:192.0.2.20' \
  --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

`--resolve` gán địa chỉ tạm cho hostname:port của phép thử, **không thay** SNI và tên cần xác minh TLS khi URL vẫn là hostname. Khác với gọi `https://[2001:db8:100::20]/` trực tiếp: URL IP literal có yêu cầu SAN khác, dễ phát sinh lỗi chứng chỉ không liên quan đường IPv6. Với proxy, kiểm kết quả `-v` trước khi kết luận đã ép được origin IP.

**Không sử dụng `curl -k` hoặc `--insecure` để «chứng minh IPv6 kết nối tốt»**: bỏ xác minh TLS làm mất khả năng phân biệt endpoint sai/chứng chỉ giả. Nếu IPv6 TCP connected nhưng TLS hostname mismatch, đó là một **nhóm lỗi khác** cần điều tra cert/SNI/ingress.

## 8. Windows: DNS, IPv6 route, neighbor và kiểm HTTP có kiểm soát

Trong PowerShell trên Windows:

~~~powershell
# Đọc riêng AAAA và A; kết quả có thể khác browser DoH:
Resolve-DnsName -Name api.example.test -Type AAAA
Resolve-DnsName -Name api.example.test -Type A

# IPv6 address và giao diện; kiểm trạng thái, prefix/scope:
Get-NetIPAddress -AddressFamily IPv6 |
  Select-Object InterfaceAlias,IPAddress,PrefixLength,AddressState,PrefixOrigin

# Các IPv6 route, chú ý default ::/0 và NextHop:
Get-NetRoute -AddressFamily IPv6 |
  Select-Object DestinationPrefix,InterfaceAlias,NextHop,RouteMetric

# Neighbor cache IPv6; nếu hỏng, xem NS/NA và interface:
Get-NetNeighbor -AddressFamily IPv6 |
  Select-Object InterfaceAlias,IPAddress,LinkLayerAddress,State

# Probe ICMPv6, không đại diện đầy đủ cho TCP/443:
ping -6 2001:db8:100::20
tracert -6 2001:db8:100::20

# Phân biệt hai họ địa chỉ trên cùng FQDN nếu curl.exe có sẵn:
curl.exe -6 -v --connect-timeout 5 --max-time 15 https://api.example.test/health
curl.exe -4 -v --connect-timeout 5 --max-time 15 https://api.example.test/health
~~~

Trong Windows PowerShell 5.1, `curl` có thể là alias cho `Invoke-WebRequest`; dùng `curl.exe` để gọi đúng binary và option như curl. `Get-NetRoute` chỉ liệt kê route, không nói chắc route nào **application đã chọn** nếu có VPN, interface metric, policy hoặc route thay đổi. Đối chiếu cụ thể bằng network event/capture và lệnh route phù hợp Windows version nếu cần.

`Test-NetConnection -ComputerName api.example.test -Port 443` là phép thử TCP, có thể chọn một địa chỉ từ DNS. Nếu nó báo thành công thì **không chứng minh cả IPv4 và IPv6 đều tốt**. Cần ghi `RemoteAddress`, địa chỉ nguồn nếu được công cụ hiện và kết quả `curl.exe -6/-4`. Đừng suy từ **một** phép TCP test rằng đường IPv6 chậm là do TLS hay HTTP.

### Browser DevTools có thể che attempt thất bại

DevTools Network thường hiển thị request thành công cùng **remote address thắng cuộc**, timing, connection reuse và protocol. Trình duyệt có thể thử IPv6/IPv4 bên trong mà không hiển thị đầy đủ từng SYN thất bại ở request waterfall. Nếu cần, thu **browser netlog/network diagnostics** được cho phép hoặc capture tại client/edge trong thời gian ngắn. Không kết luận «browser chưa bao giờ thử IPv6» chỉ vì request hiện remote IPv4.

Tắt/mở VPN, DoH, HTTP/3 hoặc browser proxy chỉ nên là **đối chứng có kiểm soát và được phép**, mỗi lần thay một biến. Không chỉnh permanent IPv6 preference hoặc tắt IPv6 toàn máy để «chữa» delay khi chưa xác định đúng lỗi.

## 9. Packet capture: xác định attempt IPv6 bị rơi ở chặng nào

Nếu kiểm HTTPS trên TCP/443, chỉ capture gói cần thiết tại client, gateway và server. BPF filter IPv6 trên Linux:

~~~bash
# Capture giới hạn số gói; thay eth0 và IP theo môi trường thật.
sudo tcpdump -ni eth0 -s 160 -c 150 \
  '(ip6 and host 2001:db8:100::20) or icmp6'

# Quan sát IPv6 TCP SYN/SYN-ACK và ICMPv6 trong khoảng ngắn:
sudo tcpdump -ni eth0 -vv -s 160 -c 150 \
  '((ip6 and tcp port 443) or icmp6)'
~~~

Trong Wireshark:

~~~text
ipv6
ipv6.addr == 2001:db8:100::20
tcp.flags.syn == 1
tcp.analysis.retransmission
icmpv6
icmpv6.type == 1
icmpv6.type == 2
icmpv6.type == 133 || icmpv6.type == 134
icmpv6.type == 135 || icmpv6.type == 136
~~~

Đây là **nhiều display filters độc lập**, không chạy tất cả cùng lúc. Đọc:

- **ICMPv6 Type 1:** Destination Unreachable; code cần kiểm cụ thể, không phải mọi Type 1 đều cùng nguyên nhân.
- **ICMPv6 Type 2:** Packet Too Big (PTB), quan trọng cho IPv6 PMTUD.
- **Type 133/134:** Router Solicitation/Router Advertisement.
- **Type 135/136:** Neighbor Solicitation/Neighbor Advertisement.

Trên một số Wireshark versions, tên trường filter có thể khác chút; kiểm field list của bản dùng. Bắt TCP/443 **không** cho biết QUIC/HTTP3 trên UDP/443; nếu ứng dụng thực dùng HTTP/3, phải quan sát thêm UDP/443 và protocol logs, không áp thông số TCP SYN cho QUIC.

### Ghép client–gateway–server bằng packet

| Điểm quan sát | Nếu thấy | Kết luận bước đầu |
| --- | --- | --- |
| Client có SYN IPv6, gateway LAN ingress không thấy | Lỗi giữa client và gateway hoặc capture/filter/interface | Kiểm ND, VLAN/L2, host firewall, source route |
| Gateway LAN ingress có SYN, WAN egress không thấy | Gói bị xử lý/loại tại gateway hoặc egress path khác | Kiểm IPv6 firewall, route, VPN tunnel, counters, offload |
| Server ingress có SYN, server egress có SYN-ACK | Server đã trả lời TCP | Theo phản hồi qua return path; không nói client đã nhận |
| Client nhận SYN-ACK, ACK hoàn tất | TCP IPv6 thiết lập thành công | Tiếp tục TLS/SNI/PMTU/HTTP nếu yêu cầu vẫn chậm |
| ICMPv6 Type 2 có quoted packet khớp nhưng bị chặn ở chiều về | Nghi PMTU black hole | Xem MTU tunnel, firewall ICMPv6, source packet sizing |
| Không thấy SYN ở capture client | Chưa chứng minh network chặn IPv6 | Kiểm ứng dụng có chọn AAAA/đã thử socket, source route, proxy, capture point |

Với dual-stack, capture nên ghi **cả SYN IPv6 và SYN IPv4 trong cùng khoảng thời gian** để chứng minh fallback. Nếu thấy SYN IPv6 lúc T=0 và IPv4 SYN lúc T=250 ms, nhưng SYN-ACK IPv6 về **sau** IPv4 đã thắng, client có thể hủy/không dùng IPv6 vì timeout hoặc chiến lược đua; cần đánh giá **RTT/response delay** chứ không chỉ firewall drop.

Lưu ý NIC offload, VPN/tunnel, IPv6 flow label, ECMP và capture thiếu packet có thể khiến một giao diện không đại diện toàn tuyến. Chỉ một capture không thấy gói **không đủ** để quy trách nhiệm cho một router. Gắn timestamp, interface, IPv6 source/destination, TCP source port/sequence, chiều đi/về và node gateway.

## 10. ICMPv6 không chỉ dùng để ping

IPv6 phụ thuộc ICMPv6 cho **Neighbor Discovery, Router Discovery, lỗi định tuyến và Path MTU Discovery**. Vì vậy việc «chặn toàn bộ ICMP để an toàn» là một cách cấu hình có thể **làm IPv6 hoạt động chập chờn hoặc mất kết nối**.

| Nhóm ICMPv6 | Type | Vai trò chẩn đoán |
| --- | ---: | --- |
| Destination Unreachable | **1** | Cho biết một số lỗi đến đích, mã chi tiết quan trọng |
| Packet Too Big | **2** | Thông báo path MTU không chở được gói hiện tại |
| Time Exceeded | **3** | TTL/Hop Limit hết, thường gặp trong traceroute |
| Parameter Problem | **4** | Vấn đề header/next header/option IPv6 |
| Echo Request / Echo Reply | **128 / 129** | Probe khả năng đáp ứng, có thể bị policy hạn chế |
| Router Solicitation / Advertisement | **133 / 134** | Tìm/nhận router, prefix và các tham số link |
| Neighbor Solicitation / Advertisement | **135 / 136** | Phân giải next hop và neighbor reachability |

**Các type khác nhau cần policy khác nhau**. Chặn Echo Request có thể khiến `ping -6` thất bại dù TCP vẫn tốt; chặn **NS/NA hoặc PTB** có thể gây vấn đề giao thức nghiêm trọng. Chính sách firewall phải theo thiết kế bảo mật và nguyên tắc của IPv6, **không cho phép vô điều kiện mọi ICMPv6**, nhưng cũng không block mọi type một cách máy móc.

### IPv6 Packet Too Big và ứng dụng lớn

IPv6 router **không phân mảnh packet đang chuyển tiếp**. Nếu một IPv6 packet quá lớn so với MTU chặng tiếp theo, router loại packet và thường gửi **ICMPv6 Packet Too Big Type 2**. Nếu thông báo mất hoặc không được xử lý, TCP/TLS/HTTP có thể hoạt động với gói nhỏ nhưng treo khi cần chở nhiều dữ liệu/packet lớn.

~~~text
Client IPv6 -> Tunnel gateway:
  IPv6 packet dài 1500 B
Tunnel outer path chỉ cho phép 1400 B, không thể forward theo policy
Gateway -> Client:
  ICMPv6 Packet Too Big, MTU=1400 (giả định)

Nếu PTB tới được và được xử lý:
  Source giảm kích thước packet theo PMTU phù hợp

Nếu PTB bị chặn:
  Source có thể tiếp tục gửi packet lớn, retransmit/timeout
~~~

Một client có `curl -6` TCP connected nhưng tải HTTP body lớn bị treo **không phải điển hình của lỗi SYN ban đầu**. Nó gợi ý cần điều tra **IPv6 PMTU, TLS stream sizing, TCP retransmission, server stalls** sau khi TCP đã established. Đừng gộp trường hợp này với mô hình «IPv6 SYN blackhole rồi fallback IPv4»; hai lỗi ở **hai giai đoạn khác nhau**.

## 11. Bảy tình huống chẩn đoán từ thực tế

### Ca A — IPv6 SYN bị chặn, HTTP cuối cùng vẫn trả 200 qua IPv4

**Triệu chứng giả định:** Ứng dụng Java cũ gọi `https://api.example.test` chậm 3–5 giây khi mở kết nối mới; browser hiện đại tại cùng máy chỉ chậm vài trăm mili giây hoặc nhanh. `curl -4` phản hồi HTTP 200 trong 100 ms, `curl -6` timeout khi kết nối.

**Chuỗi bằng chứng:** DNS trả A và AAAA trong 20 ms. Tại client, IPv6 SYN được gửi nhiều lần tới `2001:db8:100::20:443` nhưng gateway firewall ghi drop policy; không có SYN-ACK. SDK thử IPv4 sau khi timeout tuần tự, còn browser bắt đầu IPv4 sớm hơn nhờ chính sách Happy Eyeballs. Server chỉ thấy yêu cầu HTTP từ IPv4.

**Khoanh vùng:** đây là **lỗi IPv6 path ở trước TCP established**, thời gian trễ phụ thuộc cơ chế fallback của client. Kiểm IPv6 listener, firewall 443, route return, RA/ND và IP đích. Sửa IPv6 endpoint hoặc policy ở đúng chặng theo phê duyệt. **Không coi việc xóa AAAA hoặc tắt IPv6 là lựa chọn mặc định** khi chưa kiểm ảnh hưởng tới các client IPv6-only và đường mạng khác.

### Ca B — AAAA stale trên một node CDN

**Triệu chứng giả định:** Một hostname có ba AAAA. Ở một ISP, khoảng 1/3 cold connections bị chậm trước khi chuyển IPv4, còn từ LAN doanh nghiệp thì bình thường.

**Chuỗi bằng chứng:** DNS trả các AAAA khác nhau theo resolver/vị trí. Khi dùng `curl -6 --resolve` với cùng hostname/SNI, hai IPv6 endpoint phản hồi nhanh nhưng một endpoint không có TCP SYN-ACK. Phía nhà cung cấp ghi node cũ chưa được xóa khỏi publish hoặc BGP/path lỗi.

**Khoanh vùng:** **một AAAA/IPv6 endpoint cụ thể** mới là nghi phạm, không phải toàn bộ IPv6. Lưu record/TTL, IPv6 đích, source ISP, thời điểm và ID node. Hướng sửa là kiểm tình trạng publish, routing/health checks và rollout ở CDN/DNS cùng chủ sở hữu, không đổi cấu hình laptop của tất cả người dùng.

### Ca C — Có GUA nhưng default router đã sai hoặc hết hiệu lực

**Triệu chứng giả định:** Laptop nhận một IPv6 global address nhưng `curl -6` báo `Network is unreachable` hoặc thời gian kết nối kéo dài. IPv4 qua DHCP vẫn tốt.

**Chuỗi bằng chứng:** `ip -6 address` có GUA, nhưng `ip -6 route` không có default route hợp lệ; hoặc default route trỏ tới `fe80::1` trên một interface VPN cũ. Neighbor Discovery không phản hồi theo interface đó. Sau khi VPN ngắt, route/RA được cập nhật lại và IPv6 hoạt động.

**Khoanh vùng:** **local IPv6 route/RA/neighbor state**, không phải lỗi TLS của origin. Xem router advertisements, RA Guard, thời hạn default route, interface metric và VPN split tunnel. Đừng sửa AAAA của dịch vụ khi client thậm chí chưa có đường hợp lệ để gửi SYN.

### Ca D — IPv6 SYN đến server nhưng SYN-ACK bị chặn chiều về

**Triệu chứng giả định:** `curl -6` ở client retransmit SYN rồi timeout. Firewall phía client cho phép egress tới IPv6 server; server log TCP stack/capture xác nhận nhận SYN.

**Chuỗi bằng chứng:** Pcap tại server có SYN từ địa chỉ nguồn IPv6 của client và SYN-ACK phát ra, nhưng tại firewall return path SYN-ACK bị drop vì rule, prefix hoặc route bất đối xứng. Client chưa bao giờ thấy SYN-ACK.

**Khoanh vùng:** lỗi ở **IPv6 return path**, không được kết luận server thiếu listener hay client không phát gói. So BGP/route/ACL ở chiều về, địa chỉ IPv6 nguồn privacy/ULA, trạng thái firewall stateful và hai bên NAT64/proxy nếu có. Nếu sửa một chiều ingress mà bỏ chiều egress, triệu chứng vẫn sẽ tồn tại.

### Ca E — IPv6 TCP connected nhưng TLS certificate sai trên IPv6 virtual host

**Triệu chứng giả định:** `curl -4` kết nối và xác minh TLS thành công. `curl -6` báo `SSL certificate problem: certificate subject name does not match` gần như ngay sau khi TCP đã hoàn tất.

**Chuỗi bằng chứng:** SYN/SYN-ACK/ACK trên IPv6 đầy đủ, server có gửi TLS handshake và leaf certificate chỉ chứa `DNS:edge.example.test`, trong khi URL dùng `api.example.test`. IPv4 ingress gửi cert bao phủ đúng hostname.

**Khoanh vùng:** **SNI/certificate binding của endpoint IPv6**, không phải đường IPv6 blackhole hoặc thiếu IPv6 route. Đối chiếu hostname URL với SAN, CA chain và TLS termination tại đúng IP. Không bỏ verify, cũng không kết luận rằng mọi kết nối IPv6 chậm phải dùng Happy Eyeballs: một lỗi TLS sau TCP có thể có hành vi fallback khác tùy ứng dụng.

### Ca F — IPv6 PMTU/ICMPv6 PTB bị chặn trong tunnel

**Triệu chứng giả định:** IPv6 TCP/443 bắt tay nhanh; GET nhỏ trả HTTP 200, nhưng tải response lớn bị treo. `curl -4` hoạt động. Đường IPv6 từ client qua tunnel có overhead làm MTU thực thấp hơn.

**Chuỗi bằng chứng:** Server gửi packet lớn; tunnel gateway ghi MTU exceed và phát ICMPv6 PTB, nhưng policy firewall không chuyển PTB về nguồn. TCP retransmission tăng, client không giảm packet size theo path. Một HTTP request khác chỉ vài byte vẫn thành công.

**Khoanh vùng:** **IPv6 PMTU black hole sau khi TCP đã thiết lập**, không phải lỗi chọn IPv6 trước IPv4. Kiểm ICMPv6 Type 2, MTU inner/outer, TCP sizing, tunnel policy và capture hai chiều. Không chặn toàn bộ ICMPv6; thay đổi phải theo policy an toàn, không đơn giản tăng HTTP timeout.

### Ca G — Browser nhanh nhưng SDK dùng IPv6 tuần tự dẫn tới deadline

**Triệu chứng giả định:** Browser gọi cùng URL trả nhanh qua IPv4. Dịch vụ backend dùng một client SDK khác; request đi qua IPv6 timeout trước khi thử IPv4 và hết deadline 2 giây, trả lỗi `DEADLINE_EXCEEDED` hoặc kết nối timeout.

**Chuỗi bằng chứng:** Browser netlog/capture cho thấy IPv4 SYN được khởi động sớm trong khi IPv6 attempt chưa xong. SDK log lại cho thấy chỉ sau khi IPv6 attempt thất bại mới mở IPv4; deadline hết trước lúc IPv4 kịp bắt tay. DNS, hostname và cùng IP đích đã được đối chiếu.

**Khoanh vùng:** có **hai yếu tố riêng**: IPv6 path hỏng là lỗi hạ tầng; **chính sách address selection/fallback/deadline** của SDK quyết định mức độ ảnh hưởng ứng dụng. Cần khắc phục path, đồng thời đánh giá cập nhật TLS/HTTP client library hoặc cấu hình Happy Eyeballs/connection timeout được hỗ trợ. Không tăng deadline vô hạn hay bỏ IPv6 trên cả server khi chưa xem kết quả của các client khác.

## 12. Phân tích chậm bằng một timeline có căn cứ

Khi người dùng nói «lần đầu mở trang chậm 2 giây, lần hai nhanh», phải thu một **timeline đủ giai đoạn**. Ví dụ:

~~~text
T=00 ms    Client bắt đầu URL request
T=12 ms    DNS A/AAAA sẵn sàng
T=18 ms    Client kernel phát SYN IPv6 (source 2001:db8:200::100)
T=19 ms    Gateway nhận SYN IPv6, không forward do IPv6 ACL
T=268 ms   Client phát SYN IPv4 (source 192.0.2.100)
T=289 ms   Nhận SYN-ACK IPv4, gửi ACK
T=335 ms   TLS IPv4 hoàn tất; cert hợp lệ
T=353 ms   HTTP GET được origin nhận
T=371 ms   HTTP 200 đến client
~~~

Để biến bảng ví dụ thành kết luận có căn cứ:

- **DNS timestamp:** lấy từ resolver/client instrument, xác định có DNS cache hoặc bản ghi được trả trước đó.
- **TCP attempts:** packet capture hoặc socket/network event tại client và gateway, gồm source IP/port, destination IP/port, SYN và SYN-ACK.
- **Tầng TLS:** thời điểm client bắt đầu/xong TLS và tên endpoint thực; cert/ALPN có hợp lệ không.
- **HTTP/application:** request ID, thời điểm server nhận request, TTFB và handler duration.
- **Fallback:** nhận biết client nào quyết định mở IPv4 và khi nào; không trừ hai mốc từ máy khác đồng hồ mà không kiểm NTP/sai lệch.

### Phép tính hữu ích

~~~text
Thời gian từ bắt đầu IPv6 SYN tới IPv4 SYN:
    268 - 18 = 250 ms   (giả định)

Thời gian từ IPv4 SYN tới HTTP 200:
    371 - 268 = 103 ms  (giả định)

Tổng từ bắt đầu request tới HTTP 200:
    371 ms
~~~

Với **đúng phép đo này**, ít nhất có một khoảng trễ trước khi IPv4 attempt được khởi chạy; nhưng **không thể lấy toàn bộ 250 ms rồi khẳng định nó được tạo bởi cấu hình một router cụ thể**. Tốc độ DNS, lịch fallback của client, CPU scheduling và chính sách đo đều có thể góp phần. Để quy lỗi IPv6 firewall, ta còn cần **gói bị drop tại đúng gateway và kết quả đối chứng**.

### So sánh cold/warm connection và theo vùng

| Biến | Vì sao phải ghi |
| --- | --- |
| **Cold connection** | Có thể cần DNS + nhiều address attempts + TCP + TLS |
| **Warm/pooled connection** | Có thể reuse IPv4 connection cũ, không còn bước chọn IPv6 mỗi request |
| **IPv6 source prefix/ISP/VPN** | Khác return route/ACL, RA/ND và NAT64 |
| **IPv6 destination AAAA/CDN node** | Một node hỏng có thể bị che khi client dùng node khác |
| **HTTP protocol h1/h2/h3** | H3 dùng QUIC/UDP, không dùng TCP SYN; fallback protocol có thể khác fallback address |
| **Client library/version** | Happy Eyeballs, address selection, retry/deadline có thể khác |
| **Proxy/split DNS/DoH** | Có thể đổi người thực hiện DNS, đường route và địa chỉ endpoint |

Không đọc một HTTP `200` từ server rồi kết luận tổng latency do handler: các lần thử IPv6 **không tới HTTP server** sẽ không có trong access log ở origin. Để phân bổ thời gian chuẩn, cần **client-side observability**.

## 13. Phân biệt các mô hình mạng không phải dual-stack thuần túy

### IPv6-only + DNS64/NAT64

Một client IPv6-only có thể truy cập một dịch vụ IPv4-only nhờ **DNS64** tổng hợp AAAA và **NAT64** dịch traffic IPv6 sang IPv4. Khi đó:

- AAAA tổng hợp **không đại diện** IPv6 native listener của origin; gói đi qua NAT64 gateway.
- `curl -4` ở client IPv6-only có thể thất bại vì **không có đường IPv4**, trong khi URL vẫn dùng được qua IPv6/NAT64. Đừng gọi đó là mạng lỗi chỉ vì không ép được IPv4.
- Nếu AAAA tổng hợp tồn tại nhưng NAT64 translator/route/firewall lỗi, cần kiểm prefix NAT64, DNS64 view, trạng thái dịch và đường IPv4 sau translator.
- Các hệ thống có **464XLAT** có thể giúp ứng dụng IPv4-only hoạt động trên mạng truy cập IPv6-only, nhưng đó là một chặng dịch khác; không nên áp mô hình Happy Eyeballs IPv6-vs-native-IPv4 đơn giản.

### Dual-stack qua VPN có split tunnel

VPN có thể tunnel IPv4 nhưng để IPv6 đi Internet trực tiếp, hoặc tunnel cả hai họ theo route riêng. Khi DNS trả AAAA, ứng dụng có thể chọn **IPv6 không đi qua VPN** trong khi IPv4 đi qua VPN, dẫn đến policy sai hoặc địa chỉ nguồn không được phép. Ngược lại, VPN có thể đưa IPv6 tới một gateway nội bộ không có IPv6 egress. Ghi **route thực với source IPv6**; không suy từ IPv4 route về đường IPv6.

### Proxy và service mesh

Một HTTP proxy có thể xử lý DNS/Happy Eyeballs **tại proxy**. Client chỉ thiết lập TCP tới proxy, nên `curl -6` ở client có thể đo **IPv6 tới proxy**, không phải tới origin. Với service mesh, sidecar có thể tạo một **TCP/TLS connection riêng** tới upstream và thực hiện address selection riêng. Khi log origin chỉ thấy IPv4 nhưng client thấy delay, cần phân biệt nơi đang đua địa chỉ: browser, system proxy, ingress hay service-mesh sidecar.

### HTTP/3 và fallback giao thức

Browser có thể thử HTTP/3/QUIC qua UDP/443 rồi dùng HTTP/2/TCP theo chính sách; trong HTTP/3 còn có IPv6/IPv4 address selection. **Một lần fallback HTTP/3→HTTP/2** và **một lần fallback IPv6→IPv4** là **hai quyết định khác nhau**. Dùng phép thử ép `curl --http1.1 -4/-6` hoặc `--http2` khi client hỗ trợ để cô lập TCP/IPv6 path, sau đó kiểm QUIC riêng nếu cần. Không kết luận SYN IPv6 bị drop trong một giao dịch thật sự đang dùng HTTP/3/UDP.

## 14. Cây quyết định khoanh vùng độ trễ trước IPv4

~~~mermaid
flowchart TD
    A["Yêu cầu FQDN dual-stack chậm hoặc lỗi"] --> B["Đo DNS answer và lookup time"]
    B --> C{"Có A và AAAA? Client có nhìn thấy cả hai?"}
    C -- "Không" --> D["Kiểm resolver, cache, split DNS, DNS64/DoH"]
    C -- "Có" --> E["Đối chứng curl -6, curl -4, curl auto\ncùng endpoint và path"]
    E --> F{"IPv6 TCP SYN có ra client?"}
    F -- "Không" --> G["Kiểm lựa chọn địa chỉ, local route, source, RA/ND, proxy"]
    F -- "Có" --> H{"IPv6 SYN-ACK có về client?"}
    H -- "Không" --> I["Capture client/gateway/server, firewall, IPv6 return route"]
    H -- "Có" --> J{"TLS và HTTP IPv6 hoàn tất?"}
    J -- "Không" --> K["Kiểm cert/SNI/ALPN, ICMPv6 PTB, TCP retransmission"]
    J -- "Có" --> L["So IPv6 TTFB và app/server logs, resource/CDN node"]
    G --> M["Đọc timeline fallback IPv4 và policy của client"]
    I --> M
    K --> M
    L --> M
    D --> M
    M --> N["Khắc phục theo bằng chứng, kiểm lại từng họ địa chỉ"]
~~~

Quy trình thao tác:

1. **Định nghĩa thành công:** hostname nào, giao thức HTTPS/h2/h3, URL/method, thời lượng chậm và phạm vi client/mạng.
2. **Ghi A/AAAA thực client dùng:** resolver, cache, TTL, DoH/VPN/split DNS; nếu DNS chậm, xử lý DNS thay vì quy lỗi IPv6 transport.
3. **Đo các chế độ cùng thời điểm:** ép IPv6, ép IPv4 và tự lựa chọn; ghi tool/version, proxy, remote IP, thời gian và thông báo lỗi nguyên bản.
4. **Kiểm IPv6 local:** address, route, source, RA/default router và neighbor cache; không chỉ chạy ping.
5. **Theo TCP SYN xuyên các chặng:** có từ client, qua gateway, tới server và SYN-ACK về không? Nếu không, tìm hop đầu tiên thiếu.
6. **Nếu TCP IPv6 thành công:** tiếp tục TLS/SNI/cert, IPv6 PMTU/PTB và HTTP/ứng dụng thay vì gộp mọi lỗi thành «IPv6 không kết nối».
7. **Đo fallback trên client thật:** thử IPv4 bắt đầu lúc nào, là Happy Eyeballs hay timeout tuần tự, deadline/retry/pool có tác động gì?
8. **Khoanh vùng theo nguồn/đích:** một AAAA, một CDN POP, một ISP/VPN/prefix, một client SDK hay cả đường IPv6.
9. **Thay đổi có phê duyệt:** sửa route/ACL/RA/ND, listener, CDN record, ICMPv6, MTU hoặc client address-selection policy đúng nguyên nhân; có rollback.
10. **Kiểm lại:** từng IPv6 endpoint thực hoạt động, IPv4 không bị ảnh hưởng, cold/warm request latency, TLS/HTTP status đúng và người dùng không còn trễ do fallback.

**Quy tắc phân tích:** «`curl -4` nhanh, `curl -6` chậm» là **bằng chứng có khác biệt theo họ địa chỉ**, không phải giấy phép tắt IPv6. Cần xác định đúng chặng IPv6 hỏng rồi sửa hoặc có biện pháp giảm tác động tạm thời đã được đánh giá.


## 15. Kiểm phía server, ingress và hệ thống giám sát

Khi xác định SYN IPv6 đã tới máy chủ, phải kiểm listener thực sự nhận IPv6 và log của **đúng điểm TLS termination**. Trên một server Linux được phép quan sát:

~~~bash
# Xem TCP listeners, địa chỉ bind và process nếu đủ quyền:
ss -ltnp

# Tập trung sockets IPv6 đang lắng nghe TCP:
ss -ltn -6

# Địa chỉ IPv6 và route trả về source client giả định:
ip -br -6 address
ip -6 route get 2001:db8:200::100

# Đọc neighbor cache nếu source nằm trên cùng link:
ip -6 neigh show

# Giá trị hệ thống ảnh hưởng một phần tới dual-stack socket binds:
sysctl net.ipv6.bindv6only
~~~

`2001:db8:200::100` là **địa chỉ nguồn client minh họa**. Một listener `:::443` hay `[::]:443` có thể đang lắng nghe IPv6, nhưng **không chứng minh** virtual host/TLS certificate/HTTP routing đúng trên IPv6. Tùy hệ điều hành, ứng dụng, `IPV6_V6ONLY` và socket options, wildcard IPv6 socket có thể chấp nhận hoặc không chấp nhận IPv4-mapped addresses. `net.ipv6.bindv6only` chỉ là một yếu tố; phải xem **socket thực**, không tuyên bố «:::443 luôn phục vụ cả IPv4 và IPv6».

| Quan sát phía server | Có thể suy ra | Việc cần kiểm tiếp |
| --- | --- | --- |
| Không có IPv6 listener trên endpoint thật | Kết nối TCP IPv6 có thể RST/timeout tùy firewall | Bind address, LB, node/port đang publish |
| Server ingress thấy SYN, server gửi SYN-ACK | TCP stack đã phản hồi IPv6 | Return route, firewall và gói tới client |
| TCP IPv6 established nhưng TLS handshake lỗi | Không còn là lỗi SYN blackhole thuần túy | TLS log, SNI, cert/SAN, queue, PMTU |
| Chứng chỉ ở IPv6 listener thiếu hostname trong SAN | Lỗi identity của endpoint TLS IPv6 | TLS termination/SNI/cert binding từng node |
| Server HTTP log thấy request và handler chậm | HTTP trên IPv6 đã tới server | Backend, upstream, DB, tài nguyên, TTFB |
| IPv4 và IPv6 đi vào backend khác | FQDN giống nhưng đường xử lý khác | Readiness, config, rollout và health check từng node |

**Health check IPv4 pass không bảo đảm IPv6 readiness.** Một ingress dual-stack cần xác nhận từng AAAA công bố có listener/TLS/HTTP đúng theo yêu cầu. Kiểm IPv6 loopback `::1` thành công không thay thế phép thử từ mạng ngoài có quyền.

### Thu metric theo từng họ địa chỉ

- **DNS:** thời gian tra A/AAAA, cache, resolver/DoH, TTL và tỷ lệ lỗi.
- **IPv6 attempts:** số TCP/QUIC attempts, success/timeout/unreachable, source prefix/ISP và destination AAAA.
- **IPv4 attempts:** kết quả và thời điểm bắt đầu khi request có nhiều ứng viên.
- **Fallback:** thời gian đến candidate thắng, tỷ lệ client cần dùng IPv4 sau IPv6 và phiên bản SDK.
- **TLS/HTTP:** thời gian TLS, SNI/certificate errors, HTTP status, TTFB, total latency, connection reuse.
- **Network:** ICMPv6 1/2, Router/Neighbor Discovery failures, IPv6 ACL drops, return path và PMTU issues.

Một dashboard chỉ có `http_success_rate=99.99%` có thể **che một IPv6 path lỗi** vì các request cuối cùng vẫn được phục vụ qua IPv4. Chỉ số **IPv6 connect success rate**, tỷ lệ **fallback sang IPv4** và cold connection latency giúp tìm đúng nguyên nhân. Giới hạn lưu IP client và xử lý dữ liệu theo chính sách bảo mật/riêng tư.

## 16. Bài tập tự đánh giá có đáp án

| Dữ kiện | Câu hỏi | Đáp án |
| --- | --- | --- |
| DNS có A và AAAA, HTTP cuối trả 200 qua IPv4 | IPv6 đã tốt? | **Không**; có thể thử IPv6 trước rồi fallback |
| `curl -6` timeout, `curl -4` nhanh | Nên tắt IPv6 toàn hệ thống? | **Không**; tìm chặng lỗi và đánh giá client IPv6-only |
| Browser nhanh, SDK cũ chậm 5 giây | Có mâu thuẫn? | Không; Happy Eyeballs, retry và pool khác nhau |
| DNS AAAA phản hồi nhanh, sau đó SYN IPv6 timeout | Chậm ở DNS? | Chưa có bằng chứng; cần kiểm route/ND/TCP path |
| DNS lookup mất 2 giây nhưng chưa có SYN IPv6 | Nên kiểm gì? | Resolver, query A/AAAA, cache, DoH/split DNS |
| Host có IPv6 GUA nhưng thiếu default `::/0` | Có Internet IPv6 chắc chắn? | **Không**; cần route hợp lệ |
| Default IPv6 gateway là `fe80::1` | Có sai không? | **Không**; link-local next hop rất phổ biến |
| Neighbor IPv6 state `STALE` | Chắc là lỗi? | **Không**; trạng thái cache này có thể bình thường |
| Neighbor `FAILED` và không có SYN ra link | Kiểm gì? | NS/NA, L2, RA, route và ICMPv6 filter |
| Server có SYN IPv6 và SYN-ACK, client không nhận | Lỗi chỉ ở listener server? | Không; kiểm **đường phản hồi** |
| IPv6 TCP connected, cert SAN sai | Đây là SYN blackhole? | Không; lỗi TLS hostname verification |
| IPv6 TCP ổn, tải HTTP lớn treo | Có phải SYN lỗi? | Không; kiểm PMTU/PTB, loss, TCP/app |
| ICMPv6 Type 2 | Ý nghĩa? | Packet Too Big, hỗ trợ IPv6 PMTUD |
| ICMPv6 Type 135/136 | Là gì? | Neighbor Solicitation/Advertisement |
| `curl --resolve` ép IPv6 nhưng URL giữ FQDN | TLS kiểm tên gì? | Thường dùng **hostname trong URL** |
| Client dùng HTTP proxy | `curl -6` chắc đo origin IPv6? | Chưa; phải xem proxy/DNS/đích TCP thực |
| Chỉ một AAAA trong ba AAAA lỗi | Nên khoanh vùng ra sao? | Theo **IPv6 node/route/publication** cụ thể |
| Client mạng IPv6-only qua DNS64/NAT64 | Vì sao `curl -4` có thể không chạy? | Không có native IPv4 path; AAAA tổng hợp và NAT64 là đường hợp lệ |
| Request đầu chậm, lần tiếp nhanh | Chắc chắn IPv6 lỗi? | Chưa; có thể cache, DNS, TLS, connection reuse |
| HTTP/3 hoạt động khác HTTP/2 | Chắc do IPv6 không? | Không; QUIC/UDP và fallback protocol khác TCP |

### Bài tập A — Tính độ trễ giữa hai attempt

**Đề:** DNS A/AAAA sẵn sàng ở T=10 ms. Client phát IPv6 SYN ở T=20 ms, không nhận SYN-ACK; bắt đầu IPv4 SYN ở T=320 ms. IPv4 established ở T=345 ms, TLS xong ở T=390 ms và HTTP 200 đến ở T=430 ms. Khoảng cách giữa hai attempt là bao nhiêu và có thể kết luận gì?

**Đáp án:** `320 − 20 = 300 ms`. Client có khoảng trễ trước khi khởi chạy ứng viên IPv4; phù hợp một chính sách fallback. Để quy lỗi cho gateway, còn phải có **IPv6 SYN/drop/route evidence tại đúng chặng**. Không nói một router chắc chắn cấu hình timer 300 ms.

### Bài tập B — DNS chậm khác IPv6 SYN lỗi

**Đề:** SDK ghi `DNS lookup = 1.8 s`, `IPv4 connect = 20 ms`, capture không có SYN IPv6. Có thể kết luận Happy Eyeballs đã chờ IPv6 1.8 giây không?

**Đáp án:** **Chưa**. Dữ kiện chỉ rõ giai đoạn name resolution chiếm nhiều thời gian. Kiểm A/AAAA query/response, DNS retry/cache/DoH, thread scheduling và socket events. Không quy lỗi IPv6 SYN khi chưa thấy attempt hoặc log tương ứng.

### Bài tập C — SYN-ACK không quay về

**Đề:** Client gửi SYN IPv6; edge forward tới server; server gửi SYN-ACK nhưng client chỉ thấy retransmit SYN. Hướng đo gì trước?

**Đáp án:** Capture theo **return path** server egress → firewall/LB → client ingress; kiểm địa chỉ nguồn IPv6, ACL, stateful policy, route/ECMP, VPN và RA/neighbor nếu ở link liên quan. Không đổi AAAA khi server đã nhận đúng địa chỉ đích.

### Bài tập D — Deadline che lỗi hạ tầng

**Đề:** Client SDK đặt connect timeout 2 giây và deadline toàn RPC 1 giây. IPv6 SYN bị drop, client chưa kịp mở IPv4 trước deadline. Kéo deadline thành 60 giây có sửa gốc?

**Đáp án:** **Không**. Nó chỉ có thể thay đổi biểu hiện, trong khi IPv6 path lỗi vẫn tồn tại. Phải điều tra SYN/ACL/route và chính sách Happy Eyeballs, retry/timeout theo khả năng thư viện. Với RPC có side effect, kiểm idempotency trước khi retry.

### Bài tập E — PMTU đứt sau TCP established

**Đề:** TCP IPv6 handshake thành công, HTTP nhỏ tốt, response lớn retransmit. Gateway có ICMPv6 PTB MTU=1400 nhưng firewall chặn PTB về server nguồn. Vì sao thêm A IPv4 không thay vấn đề thật?

**Đáp án:** Đường IPv6 vẫn có **PMTU black hole**; một số dual-stack client có thể sử dụng IPv4 nhưng client IPv6-only vẫn có thể thất bại. Cần kiểm đường ICMPv6 PTB, tunnel MTU và packetization đúng chặng, rồi đo lại TCP/HTTP qua IPv6.

## 17. Mẫu biên bản điều tra độ trễ dual-stack

~~~text
Thời gian, múi giờ, client/OS/SDK/phiên bản:
URL, FQDN, port, HTTP h1/h2/h3, proxy/VPN:
DNS resolver/DoH/cache, A và AAAA client nhận, TTL:
Source IPv4/IPv6, destination IPv4/IPv6 thực, interface:
IPv6 GUA/ULA/link-local, default route, RA và neighbor state:
Happy Eyeballs/address-selection policy nếu quan sát được:
Cold hay warm connection, retry attempt và deadline:
DNS start/end; IPv6 attempt start, SYN/SYN-ACK/ACK:
IPv4 attempt start, SYN/SYN-ACK/ACK:
TLS SNI/cert/ALPN; HTTP request/TTFB/response:
Pcap/log client, gateway, server; nơi packet đầu tiên mất:
ICMPv6 Type 1/2/135/136, return route và PMTU:
Remote IP thắng cuộc, HTTP status, total elapsed:
Một hay nhiều AAAA/CDN node/ISP/prefix bị ảnh hưởng:
Bằng chứng đã xác minh và giả thuyết còn mở:
Thay đổi có phê duyệt, rollback, xác nhận sau sửa:
~~~

## 18. Điều cần ghi nhớ

**Dual-stack đúng không chỉ là DNS có A và AAAA.** Máy khách cần source IPv6 hợp lệ, route/default router, Neighbor Discovery, đường forward/return, firewall, transport và TLS/HTTP hoạt động tại IPv6 endpoint. Happy Eyeballs có thể **giảm độ trễ khi IPv6 lỗi** bằng cách thử IPv4, nhưng mức trễ còn lại phụ thuộc lịch thử ứng viên, client SDK, DNS, cache, proxy và connection pooling.

**`curl -4` nhanh, `curl -6` chậm là dấu hiệu cần điều tra, chưa phải giấy phép vô hiệu hóa IPv6.** Hãy ghi chuỗi **DNS answer → IPv6 source/route → SYN và SYN-ACK qua từng hop → thời điểm IPv4 attempt → TLS → HTTP**, rồi phân biệt DNS delay, SYN blackhole, TLS certificate mismatch, IPv6 PMTU/ICMPv6 failure và application latency. Đừng quên DNS64/NAT64 và đường VPN/proxy khi chúng có trong kiến trúc.

Khi có bằng chứng đủ rõ, sửa **đúng phần hỏng**: AAAA/node readiness, listener/cert IPv6, route/RA/ND, IPv6 ACL, ICMPv6/PTB, tunnel MTU hoặc client fallback theo chính sách. Không tắt IPv6 toàn hệ thống hoặc kéo dài timeout vô hạn để che lỗi; kiểm lại **tỷ lệ kết nối IPv6/IPv4, cold/warm latency và kết quả nghiệp vụ** trên các đường mạng được phép.
