# Đối chiếu thay đổi tuyến động, trạng thái láng giềng và route flapping

Một API hoạt động bình thường phần lớn thời gian nhưng cứ vài chục giây lại timeout. Kiểm tra `ping` đúng lúc thì thấy thông, bảng route hiện tại cũng có tuyến hợp lệ. Tuy nhiên, log router cho biết đường đi tới mạng dịch vụ đã chuyển qua lại giữa hai next hop. Muốn phân tích đúng, cần đối chiếu **thời điểm route thay đổi, trạng thái láng giềng của giao thức định tuyến, khả năng phân giải next hop ở lớp 2 và gói tin của phiên ứng dụng**. Một ảnh chụp bảng route duy nhất khó phát hiện sự cố diễn ra trong vài trăm mili giây.

Bài thuộc chương **Định tuyến** của `NETWORK_TROUBLESHOOTING`. Trọng tâm là xây dựng chuỗi bằng chứng để khoanh vùng lỗi DNS, IP, routing, TCP, TLS và HTTP mà không vội thay metric, tắt giao thức, chỉnh timer hoặc xóa neighbor cache theo phỏng đoán.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt thay đổi tuyến hợp lệ khi mạng hội tụ với **route flapping** (tuyến xuất hiện, biến mất hoặc đổi next hop nhiều lần).
- Tách bạch **láng giềng định tuyến** (BGP, OSPF, IS-IS/BFD) với **láng giềng IP lớp liên kết** (ARP/IPv4, Neighbor Discovery/IPv6).
- Đối chiếu bảng tuyến của routing daemon (control plane/RIB) với tuyến đã chọn và lắp vào kernel/hardware để chuyển tiếp (data plane/FIB).
- Thu thập chuỗi sự kiện bằng `ip monitor`, `ip route`, `ip neigh`, log giao thức và bắt gói, kèm dấu thời gian nhất quán.
- Xây dựng giả thuyết nguyên nhân về link, BFD, adjacency, chính sách route, next-hop resolution, ECMP hoặc đường về, rồi đề xuất phép thử phân biệt.
- Viết biên bản sự cố tách rõ dữ kiện đã quan sát, suy luận hợp lý và điều chưa thể kết luận.

## 2. Ba loại trạng thái phải xem riêng

Một gói tin tới `10.60.20.15:443` không chỉ cần một dòng route trong bảng. Router phải **học tuyến, chọn tuyến để cài đặt và thực sự chuyển được frame tới next hop**.

~~~mermaid
flowchart LR
    RP["Routing peers<br/>BGP / OSPF / IS-IS"] --> CP["Control plane<br/>Routes nhận, policy, RIB"]
    CP --> FIB["FIB / kernel route<br/>prefix → next hop, interface"]
    FIB --> NH["ARP / IPv6 ND<br/>next hop → MAC trên link"]
    NH --> DP["NIC / switch / router tiếp<br/>chuyển gói thực tế"]
    DP --> APP["TCP → TLS → HTTP<br/>dịch vụ đích"]
~~~

| Lớp quan sát | Đối tượng | Ví dụ trạng thái | Ý nghĩa và giới hạn |
| --- | --- | --- | --- |
| **Routing neighbor** | Phiên BGP, adjacency OSPF/IS-IS, BFD (nếu cấu hình) | BGP `Established`; OSPF `Full`; BFD `Up` | Giao thức điều khiển đang có quan hệ với peer; **không tự chứng minh** mọi prefix được chấp nhận, cài vào FIB hay gói tin chạy được |
| **Routing information** | Prefix, next hop, metric, chính sách lọc/ưu tiên trong RIB | Route `10.60.20.0/24` qua R-B được chọn | Cho biết quyết định của control plane; có thể khác kernel FIB do policy, unresolved next hop hoặc lỗi cài đặt |
| **Forwarding route** | IP rule, bảng route kernel/VRF, FIB/ASIC | `10.60.20.0/24 via 10.0.12.2 dev ens3` | Cho biết quyết định chuyển tiếp dự kiến trên thiết bị đang đo; **không bảo đảm** link, thiết bị sau hoặc đường về hoạt động |
| **Link neighbor** | ARP (IPv4) hoặc Neighbor Discovery (IPv6) cho IP next hop | `10.0.12.2 lladdr ... REACHABLE` | Xác nhận địa chỉ lớp liên kết ở thời điểm quan sát; **không chứng minh** toàn tuyến tới backend |
| **Application flow** | SYN/SYN-ACK, TLS handshake, HTTP request/response | Retransmission, TLS alert, HTTP `504` | Cho biết ảnh hưởng tới giao dịch thật; cần liên kết timestamp, IP và cổng với dữ kiện route |

Từ **“láng giềng” có hai nghĩa quan trọng**:

1. **Láng giềng giao thức định tuyến:** router khác trao đổi thông tin control plane. BGP thiết lập phiên TCP/179; OSPF hình thành adjacency; BFD nếu được cấu hình có thể phát hiện mất khả năng liên lạc nhanh và thông báo cho giao thức sử dụng nó.
2. **Láng giềng lớp liên kết:** host/next hop nằm trên cùng link cần ARP (IPv4) hoặc IPv6 Neighbor Discovery để tìm địa chỉ MAC. `ip neigh` hiển thị loại này, **không phải** danh sách BGP/OSPF peers.

Một BGP peer vẫn `Established` nhưng prefix có thể bị rút hoặc thay đổi thuộc tính. Ngược lại, một BGP peer mất phiên nhưng traffic vẫn thông nhờ tuyến dự phòng. ARP của gateway `REACHABLE` cũng không đảm bảo backend ở nhiều hop phía sau khỏe.

### RIB và FIB vì sao có thể khác nhau?

Routing daemon có thể biết nhiều đường tới một prefix (đường ứng viên), áp dụng policy rồi chọn đường tốt nhất. Hệ điều hành hoặc phần cứng forwarding có thể có quy tắc và giới hạn cài đặt riêng. Linux còn có **policy routing** (`ip rule`), nhiều bảng route, VRF và namespace. Vì vậy:

- Một route được BGP nhận **không đồng nghĩa** đã thành đường tốt nhất.
- Route được chọn trong routing daemon **không đồng nghĩa** đã được cài vào FIB; cần kiểm tra trạng thái installed/forwarding.
- Một route có trong FIB **không đồng nghĩa** next hop đã phân giải ARP/ND hoặc gói có đường về.
- Một route thay đổi trong bảng của daemon nhưng **không làm thay đổi tuyến đang chuyển tiếp** thì chưa thể quy ngay timeout của ứng dụng cho sự thay đổi đó.

## 3. Phân biệt route change, convergence và route flapping

Khi một link chính bị ngắt, giao thức định tuyến rút tuyến không còn hợp lệ và chuyển sang tuyến dự phòng. Đó có thể là **quá trình hội tụ bình thường**. Vấn đề xuất hiện khi cùng một prefix/đường được rút và học lại, hoặc next hop liên tục đổi qua lại trong khoảng thời gian ngắn.

| Quan sát | Cách gọi hợp lý | Cần làm rõ thêm |
| --- | --- | --- |
| Link chính mất, tuyến chuyển sang backup một lần và ổn định | **Failover / convergence** | Có gián đoạn nằm trong mức kỳ vọng? |
| Cùng prefix liên tục withdraw/reannounce, next hop đảo qua lại | **Route flapping** có khả năng cao | Peer/next hop nào, chu kỳ, nguyên nhân và ảnh hưởng FIB? |
| Peer OSPF chuyển `Full → Down → Full` nhiều lần | **Adjacency/neighbor flapping** | Có thực sự gây rút/cài route đến dịch vụ không? |
| BGP peer luôn `Established` nhưng một prefix thay best path nhiều lần | **Route churn / best-path oscillation** | Policy, path attributes, thay đổi từ upstream, ECMP? |
| Route ổn định nhưng ARP/ND tới next hop `FAILED` rồi phục hồi | **Neighbor resolution instability** ở lớp liên kết | L2, VLAN, ARP/ND, MAC, gateway có vấn đề? |
| Đổi đường do load balancing ECMP hợp lệ theo từng flow | Có thể là **phân phối tải bình thường** | Có hash/flow khác nhau hay đường thật sự bị rút? |

Không có một ngưỡng “ba lần trong một phút” đúng cho mọi hệ thống. Hãy báo số lần thay đổi trong cửa sổ quan sát, các prefix liên quan và tác động đo được. Một route đổi 2 lần có thể vô hại khi bảo trì; một đường chập chờn mỗi vài giây có thể gây timeout, nhưng chỉ kết luận từ **chuỗi dữ kiện**.

### Một sự kiện route không nhất thiết cắt toàn bộ kết nối

Đường mới có thể chuyển tiếp cùng luồng TCP bình thường nếu stateful firewall/NAT còn trạng thái phù hợp, đường về ổn định và các gói không bị mất quá mức. Tuy nhiên, failover có thể làm đổi địa chỉ IP nguồn nhìn thấy sau NAT, thay tuyến chiều về, gây bất đối xứng qua firewall stateful, dẫn tới drop/retransmission. Ảnh hưởng tới TLS/HTTP là hệ quả cần đo, không phải hệ quả bắt buộc của mọi thay đổi next hop.

## 4. Tình huống thực tế: API thỉnh thoảng timeout

Một máy ứng dụng `10.50.1.22` gọi `https://api.internal.example.test/orders`, ứng với VIP nội bộ `10.60.20.15:443`. Từ máy ứng dụng, đường mặc định là gateway `10.50.1.1`. Sau gateway, router `R-Core` có hai đường học động đến mạng `10.60.20.0/24`:

| Thành phần | Địa chỉ ví dụ | Vai trò |
| --- | --- | --- |
| App source | `10.50.1.22` | Khởi tạo kết nối tới API |
| Gateway của app | `10.50.1.1` | Hop đầu tiên từ subnet ứng dụng |
| R-Core | Có hai uplink | Quyết định tuyến tới mạng dịch vụ |
| Peer R-B qua `ens3` | Next hop `10.0.12.2` | Đường ưu tiên theo policy ví dụ |
| Peer R-C qua `ens4` | Next hop `10.0.13.2` | Đường dự phòng |
| Destination VIP | `10.60.20.15:443` | Điểm kết thúc kết nối HTTPS |

Tên miền `.test` và địa chỉ trong sơ đồ chỉ dành cho lab/tài liệu; hãy thay bằng địa chỉ thực tế được phép kiểm tra. Ví dụ giả sử routing daemon trên R-Core học hai đường BGP và policy ưu tiên R-B, còn cơ chế BFD có thể tham gia phát hiện lỗi khi đã được cấu hình. Không phải mọi mạng đều sử dụng BGP/BFD hay Linux.

~~~mermaid
flowchart LR
    A["App 10.50.1.22"] --> GW["Gateway 10.50.1.1"]
    GW --> CORE["R-Core<br/>RIB / FIB"]
    CORE -->|"Ưu tiên<br/>10.0.12.2"| B["R-B / ens3"]
    CORE -->|"Dự phòng<br/>10.0.13.2"| C["R-C / ens4"]
    B --> VIP["VIP 10.60.20.15:443"]
    C --> VIP
~~~

**Lưu ý nơi quan sát:** `ip route get 10.60.20.15` chạy trên máy ứng dụng có thể luôn trả `via 10.50.1.1`. Điều đó **không phủ định** việc R-Core đổi đường giữa R-B và R-C. Phải đo tại **router thực hiện quyết định route** và liên kết với flow của máy ứng dụng.

### Một dòng thời gian minh họa

| Thời điểm (giờ địa phương +07:00) | Trạng thái control/forwarding trên R-Core | Phép đo của ứng dụng |
| --- | --- | --- |
| 09:12:00.000 | Best path `10.60.20.0/24 → 10.0.12.2/ens3` | TCP/TLS/HTTP hoàn tất |
| 09:12:14.120 | BFD peer R-B chuyển `Down` (nếu đang tích hợp với BGP) | Chưa rõ flow đang bị ảnh hưởng |
| 09:12:14.180 | Tuyến qua R-B bị withdraw khỏi best path | Một số SYN/ACK có thể bị mất trong cửa sổ đổi tuyến |
| 09:12:14.340 | FIB chọn `10.0.13.2/ens4` | Retry có thể thành công qua R-C |
| 09:12:32.400 | Peer R-B khôi phục, control plane nhận lại đường | Ứng dụng có thể không thấy lỗi |
| 09:12:33.010 | Policy đưa best path trở lại R-B | Gói có thể đổi đường một lần nữa |
| 09:13:01.000 | Chu kỳ Down/Up lặp lại | Timeout của một số request trùng cửa sổ biến động |

Các mốc và hiện tượng đều **giả định**. Đừng gọi route flapping chỉ từ một lần failover: cần xác minh việc thay đổi lặp lại, trạng thái route thực sự cài ở FIB và thời gian lỗi ứng dụng. Cũng không quy ngay BFD là nguyên nhân: BFD báo mất liveness có thể chỉ là **triệu chứng** của link/CPU/control-plane congestion hoặc thiết lập timer không phù hợp.

## 5. Đo ở đúng vị trí và lưu bằng chứng thời gian

Trước khi chạy lệnh, ghi:

- Khoảng bắt đầu/kết thúc lỗi, múi giờ, mức lệch đồng hồ giữa máy ứng dụng, router, firewall, load balancer và hệ thống log.
- IP nguồn thực, hostname, IP đích được DNS chọn, TCP/UDP port, protocol, request/trace ID của phiên gặp lỗi.
- Router/VRF/routing table/namespace đang điều khiển prefix tới dịch vụ; interface uplink và next hop dự kiến.
- Giao thức routing nào đang cấp route, phiên peer nào được mong đợi, có BFD/ECMP/NAT/firewall stateful không.
- Phạm vi ảnh hưởng: một prefix, nhiều prefix, một site, một nguồn hay tất cả client; có lỗi ở chiều đi, chiều về hay cả hai?

**Giữ dấu thời gian có cùng cơ sở.** Đối chiếu NTP/time sync hoặc ghi chênh lệch đã biết. Ví dụ log app là `2026-12-08T09:12:14.250+07:00` trong khi log router dùng UTC phải đổi đúng múi giờ. Sai lệch 2 giây giữa đồng hồ có thể làm ta gán nhầm quan hệ nhân quả cho một outage chỉ kéo dài 300 ms.

### 5.1. Ảnh chụp RIB/FIB và source/next hop trên Linux

Trên R-Core Linux hoặc router dựa trên Linux:

~~~bash
# Bảng tuyến IPv4, policy rule, nhiều bảng/VRF nếu tồn tại
ip -4 route show table main
ip -4 route show table all
ip -4 rule show

# Kernel dự kiến chuyển tới IP dịch vụ bằng next hop/interface nào?
ip -4 route get 10.60.20.15

# Cấu hình link và thống kê cơ bản của uplink
ip -d link show dev ens3
ip -d link show dev ens4
ip -s link show dev ens3
ip -s link show dev ens4
~~~

Một kết quả minh họa trên **R-Core**, không phải trên app client:

~~~text
$ ip -4 route get 10.60.20.15
10.60.20.15 via 10.0.12.2 dev ens3 src 10.0.12.1
~~~

Điều này chỉ cho thấy **đường được kernel chọn tại thời điểm hỏi**. Một ảnh chụp như vậy không chứng minh route ổn định trong 10 phút trước. `ip route get` cũng không ép các thiết bị phía sau chuyển tiếp thành công. Nếu hệ thống dùng VRF hoặc network namespace, thực hiện kiểm tra trong đúng ngữ cảnh; default table có thể hoàn toàn khác bảng dùng bởi lưu lượng ứng dụng.

### 5.2. Giám sát thay đổi theo dòng sự kiện

Trong thời gian tái hiện sự cố, dùng lệnh chỉ đọc để xem notification từ kernel:

~~~bash
# In dấu thời gian và thông báo thay đổi route, link và ARP/ND
ip -t monitor route link neigh

# Khi chỉ cần tập trung vào route
ip -t monitor route
~~~

Ví dụ mô phỏng (cách in chính xác phụ thuộc phiên bản iproute2/kernel):

~~~text
[09:12:14.18] Deleted 10.60.20.0/24 via 10.0.12.2 dev ens3
[09:12:14.34] 10.60.20.0/24 via 10.0.13.2 dev ens4
[09:12:33.01] 10.60.20.0/24 via 10.0.12.2 dev ens3
~~~

`ip monitor` hiển thị các thông báo thay đổi được phát khi nó **đang chạy**; nó không khôi phục lịch sử trước khi bạn mở terminal. Một số biến động control plane không xuất hiện nếu route được nhận/rút nhưng không đổi FIB kernel. Vì vậy cần kết hợp với log routing daemon hoặc telemetry lưu theo thời gian.

Để tránh trôi bằng chứng, có thể ghi output vào **hệ thống thu log được phê duyệt** với mốc thời gian phù hợp. Nếu một sự kiện được ghi ở cùng giây với timeout, đó là **tương quan thời gian**, chưa đủ chứng minh nguyên nhân nếu chưa đối chiếu đường đi và flow.

### 5.3. Kiểm tra routing daemon và routing neighbors

Nếu thiết bị chạy **FRRouting (FRR)**, các lệnh dưới đây là ví dụ **đọc trạng thái**, không thay cấu hình:

~~~bash
# Tổng quan trạng thái BGP peer của IPv4 unicast
sudo vtysh -c 'show bgp ipv4 unicast summary'

# Xem những đường BGP biết cho prefix dịch vụ
sudo vtysh -c 'show bgp ipv4 unicast 10.60.20.0/24'

# Xem route daemon chọn, so với route kernel
sudo vtysh -c 'show ip route 10.60.20.0/24'

# Nếu triển khai OSPF, đọc neighbor
sudo vtysh -c 'show ip ospf neighbor'

# Nếu triển khai BFD, đọc peer
sudo vtysh -c 'show bfd peers'
~~~

Tên lệnh/field có thể khác tùy phiên bản FRR, address family và VRF. Chỉ chạy lệnh giao thức thực tế được triển khai. Nếu dùng BIRD, thiết bị mạng thương mại hoặc controller SDN, lấy thông tin tương đương từ lệnh/telemetry của nền tảng đó.

Đọc các kết quả theo thứ tự:

1. **Trạng thái peer:** BGP `Established` hay `Idle/Active/Connect`? OSPF có adjacency `Full` ở loại mạng yêu cầu Full không? BFD báo Up/Down và thời điểm gần nhất?
2. **Prefix từ peer:** Route `10.60.20.0/24` có được nhận, có bị policy lọc, bị withdraw hay thay next hop/thuộc tính? Peer Up không đảm bảo prefix tồn tại.
3. **Đường được chọn:** BGP có nhiều path, nhưng path nào được best? Routing daemon có cài route vào FIB không? Có next-hop recursive cần được resolve bằng IGP/static không?
4. **Dữ kiện thời gian:** Uptime phiên hiện tại không thay thế lịch sử; cần log các lần Down/Up, route update và sự thay đổi policy.

Ví dụ truy log liên quan tới cửa sổ sự cố trên máy Linux dùng FRR:

~~~bash
# Cần hiểu cấu hình logging hiện hành; không phải hệ thống nào cũng log vào systemd unit
sudo journalctl -u frr \
  --since '2026-12-08 09:11:00' \
  --until '2026-12-08 09:14:00' --no-pager
~~~

Nếu FRR ghi log ra syslog hoặc file khác, tìm đúng sink đã cấu hình. **Không mặc định “không có dòng trong journalctl” tức là peer không flap.** Trong môi trường có logs tập trung, đối chiếu event từ tất cả router liên quan và định danh prefix/peer.

## 6. Phân biệt neighbor định tuyến với ARP/Neighbor Discovery

Giả sử route kernel tới `10.60.20.15` qua `10.0.12.2 dev ens3`. Đích ARP thường cần phân giải trên link này là **`10.0.12.2`**, không phải IP của backend `10.60.20.15` nằm nhiều hop phía sau.

~~~bash
# Neighbor cache IPv4 và chi tiết thống kê
ip -4 neigh show
ip -s neigh show dev ens3

# Xem entry cho next hop cụ thể
ip neigh show to 10.0.12.2 dev ens3

# Nếu đường IPv6, quan sát Neighbor Discovery ở đúng interface
ip -6 neigh show dev ens3
~~~

Các trạng thái NUD (Neighbor Unreachability Detection) thường gặp:

| Trạng thái | Ý nghĩa ngắn | Cách diễn giải khi chẩn đoán |
| --- | --- | --- |
| `REACHABLE` | Neighbor được xác nhận reachable gần đây theo cơ chế hệ thống | Có bằng chứng tới next hop tại thời điểm gần; **không chứng minh** toàn mạng đích hoạt động |
| `STALE` | Có ánh xạ địa chỉ nhưng chưa xác nhận gần đây | Không có nghĩa đã hỏng; kernel có thể vẫn dùng và kiểm tra sau |
| `DELAY` / `PROBE` | Đang trì hoãn hoặc chủ động kiểm tra khả năng tới neighbor | Cần xem có phục hồi hay chuyển `FAILED`, tỷ lệ mất gói |
| `INCOMPLETE` | Chưa phân giải xong địa chỉ lớp liên kết | Có thể chưa nhận ARP reply/NA; cần quan sát trên dây |
| `FAILED` | Quá trình xác minh/phân giải neighbor thất bại | Nghi link, VLAN, ARP/ND, đối tác hoặc filter; vẫn cần capture hai phía |
| `PERMANENT` / `NOARP` | Entry tĩnh hoặc không dùng cơ chế ARP thông thường | Không được diễn giải như neighbor động đã xác minh |

Tìm các bằng chứng liên quan thời gian:

~~~bash
# Bắt frame ARP và lưu lượng TCP dịch vụ ở interface có next hop
sudo tcpdump -eni ens3 'arp or (host 10.60.20.15 and tcp port 443)'

# Nếu nghi neighbor IPv6, dùng ICMPv6 ND và traffic IPv6 phù hợp
sudo tcpdump -eni ens3 'icmp6'
~~~

`tcpdump` đọc những gói đi qua **điểm bắt**; NIC offload, VLAN stripping, policy và vị trí capture có thể làm gói hiện khác trên dây. Khi chỉ thấy ARP request từ R-Core mà không thấy reply, cần bắt tại port đối tác, xem switch VLAN/ACL và nguồn phát, chưa thể quy ngay cho routing daemon. Ngược lại, neighbor `REACHABLE` trong cache mà TCP timeout có thể do link sâu hơn, firewall, route về hoặc ứng dụng.

### Phân biệt các chuỗi sự kiện

| Quan sát đồng thời | Giả thuyết ưu tiên | Kiểm chứng phân biệt |
| --- | --- | --- |
| BGP peer Down/Up; route prefix bị withdraw và được cài lại | Có liên hệ giữa neighbor routing và route churn | Log BGP/BFD, timer, control plane, link counters và cập nhật FIB |
| Peer BGP luôn Established; cùng prefix withdraw/reannounce | Upstream thay prefix hoặc policy/path attributes | Log update per-prefix, policy, next-hop tracking và trạng thái path khác |
| OSPF neighbor Full ổn định; BGP next hop không resolve | IGP/recursive route hoặc policy không ổn định dù adjacency OSPF vẫn Up | IGP route tới BGP next hop, RIB/FIB, log next-hop tracking |
| Route FIB không đổi; ARP next hop qua `INCOMPLETE/FAILED` | Vấn đề L2 hoặc next-hop reachability | Capture ARP/ND hai đầu, link/VLAN/port security |
| Route và ARP ổn định; chỉ HTTP `504` | Có thể backend/upstream timeout, proxy/app hoặc luồng khác | TCP capture, log proxy/backend, request ID và timeouts |
| FIB đổi qua backup, client vẫn thành công | Đường dự phòng thực sự hoạt động trong các phép đo | Theo dõi độ trễ/error rate, không coi mọi route change là sự cố |

## 7. Tại sao một route có thể đổi liên tục?

Nguyên nhân có thể xuất hiện ở nhiều lớp. Đừng dùng một nhãn “network unstable” để bỏ qua bước chứng minh:

| Nhóm nguyên nhân | Chỉ dấu thường gặp | Để xác nhận cần |
| --- | --- | --- |
| Link vật lý, SFP, NIC, LACP/bond | `link down/up`, CRC errors, flap port hoặc member bond | Counter interface, `ethtool`, log switch hai đầu, trạng thái bond/LACP |
| BFD/keepalive quá nhạy hoặc loss/CPU | BFD Up/Down nhiều lần trong khi link có thể vẫn UP | BFD event, latency/loss, CPU scheduler, đường UDP kiểm tra, timer thực |
| OSPF/IS-IS adjacency | Neighbor đổi state, LSA/LSP hoặc SPF lặp | Hello/dead timer, MTU/auth, router ID, log giao thức và topology |
| BGP peer reset hoặc session instability | BGP `Established ↔ Idle/Active`, TCP/179 reset, hold timer | Log notification/reset reason, TCP capture, policy, BFD nếu tích hợp |
| Upstream withdraw/reannounce prefix | Peer Up nhưng prefix hoặc path attributes đổi | BGP update logs, route collector/telemetry, source ASN/peer |
| Route policy, preference, metric oscillation | Best path đổi dù peers và link đều ổn định | Policy/RIB history, metric, local-pref, MED, IGP cost, recursion |
| Next-hop tracking hoặc ARP/ND | Route phụ thuộc next hop, neighbor `FAILED` hoặc reachability đổi | Recursive route, `ip neigh`, VLAN, MAC, capture |
| ECMP hoặc đường về bất đối xứng | Một số flow lỗi, một số flow thành công; hash đổi theo luồng | Per-flow source/destination/port, traceroute có giới hạn, firewall/NAT session |
| Thay đổi tự động từ controller/config | Route thay đúng nhịp deploy hoặc automation | Audit log, change record, controller events, config diff được phê duyệt |

**BFD chỉ là cơ chế phát hiện liveness**, không chứng minh router phía bên kia tắt. BFD có thể phát hiện việc không nhận được gói do nghẽn CPU, QoS, mất gói, policy hoặc link. Giảm timer một cách tùy tiện còn có thể làm tăng flapping; tăng timer để che lỗi cũng có thể kéo dài thời gian phát hiện mất kết nối. Tương tự, **route flap damping** (nếu nền tảng triển khai) có thể làm một prefix bị kìm hãm lâu sau khi mạng hồi phục. Chỉ cân nhắc cấu hình sau khi hiểu topology, mục tiêu phục hồi và tác động tới mọi site sử dụng prefix.

## 8. Liên hệ với dữ liệu gói và trải nghiệm ứng dụng

Để chứng minh route flapping là **nguyên nhân** của API timeout, phải nối ba lớp dữ kiện:

1. **Đường đi:** tại thời điểm request lỗi, FIB thực sự chọn next hop/interface nào, có thay đổi hoặc mất tuyến không?
2. **Gói tin:** SYN, SYN-ACK, RST, retransmission, ICMP unreachable có xuất hiện ở phía trước/sau điểm đổi tuyến không? Đường về có đi qua firewall/NAT khác không?
3. **Ứng dụng:** request ID/timestamp cho thấy lỗi TCP connect, TLS handshake, HTTP timeout hay ứng dụng nhận HTTP lỗi từ proxy?

Ví dụ trên **máy ứng dụng** (Linux):

~~~bash
# Kiểm tra DNS và IP được chọn
getent ahosts api.internal.example.test

# Đo thời gian tích lũy DNS, TCP, TLS, byte đầu và toàn bộ HTTPS
curl -sS -v -o /dev/null \
  -w 'remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s code=%{http_code}\n' \
  https://api.internal.example.test/orders

# Đối chiếu socket đang mở, retransmission và trạng thái TCP trên nguồn
ss -tnpi
~~~

Các mốc `time_*` của curl **tích lũy từ đầu yêu cầu**; route thay đổi giữa lần đo có thể làm tăng một khoảng, nhưng giá trị cao chưa tự chứng minh router gây lỗi. HTTP `504` có thể do proxy không nhận phản hồi upstream đúng hạn, còn TCP `connect timeout` là triệu chứng khác. Nếu ứng dụng dùng proxy, service mesh, pool kết nối hoặc IPv6, cần quan sát **đúng flow**; curl chạy từ laptop khác không tương đương tiến trình thật.

Trên router ở đường đi, bắt gói có giới hạn với IP/port của phép thử:

~~~bash
# Interface hiện tại theo FIB; thay bằng interface thật và IP đích được phép đo
sudo tcpdump -nni ens3 'host 10.60.20.15 and tcp port 443'

# Nếu nghi chuyển qua backup, bắt đồng thời tại ens4
sudo tcpdump -nni ens4 'host 10.60.20.15 and tcp port 443'
~~~

Ở môi trường có traffic lớn, nên bổ sung lọc IP nguồn/đích hoặc thu ngắn cửa sổ, không bắt toàn bộ payload nhạy cảm. Khi có NAT, địa chỉ nguồn nhìn ở hai phía sẽ khác; phải đối chiếu bảng phiên hoặc log NAT đúng thời điểm. Khi có load balancer, VIP là đích từ client, nhưng backend có thể là một kết nối khác.

### Cách đọc các triệu chứng

| Triệu chứng | Phép đo cần thêm | Chưa được kết luận |
| --- | --- | --- |
| Client SYN lặp, không thấy SYN-ACK | Capture ở hai phía router/firewall trong lúc FIB đổi, route chiều về | Chưa chứng minh route flap là thủ phạm, có thể do listener/firewall/return path |
| Gói tới đích, đích trả SYN-ACK, client không nhận | Capture chiều về, stateful firewall/NAT, ECMP và asymmetric routing | Không thể chỉ nhìn route chiều đi |
| TCP kết nối được, TLS bị ngắt sau đổi đường | Lưu lượng TLS, reset/source, firewall session, MTU, cert/SNI | Route change chưa tự giải thích được TLS alert |
| HTTP `502/504` trong lúc peer Down | Request ID, proxy log/upstream timing, backend health | Không suy luận chỉ từ HTTP status rằng BGP gây lỗi |
| Chỉ flow dài bị gián đoạn, thử TCP mới thành công | State/connection tracking, NAT rebinding, ECMP hash, failover behavior | Không đồng nhất khả năng mở TCP mới với tính liên tục của phiên cũ |

`ping` và `traceroute` có thể bổ sung dữ kiện nhưng không thay thế bằng chứng TCP/HTTPS; router trung gian có thể không trả ICMP TTL exceeded hoặc rate-limit phản hồi. Traceroute các lần khác nhau có thể theo ECMP hash khác; số lượng hop thay đổi chưa đủ chứng minh route flapping ở control plane.

## 9. Quy trình điều tra theo dòng thời gian

~~~mermaid
flowchart TD
    A["API timeout theo đợt"] --> B["Chốt IP/port nguồn-đích, timestamp, affected prefixes"]
    B --> C["So route FIB và ip monitor ở router quyết định tuyến"]
    C --> D{"Có thay đổi FIB cùng cửa sổ lỗi?"}
    D -->|"Không"| E["Kiểm tra ARP/ND, firewall, TCP/TLS/HTTP và log"]
    D -->|"Có"| F["Đối chiếu RIB, BGP/OSPF/BFD neighbor và link"]
    F --> G{"Thay đổi lặp lại và gói bị ảnh hưởng?"}
    G -->|"Chưa rõ"| H["Đo đồng thời hai phía, so route về và flow"]
    G -->|"Có"| I["Điều tra trigger: link, timer, policy, upstream, recursion"]
    E --> H
    H --> J["Viết kết luận có chứng cứ và phép thử xác nhận"]
    I --> J
~~~

### Các bước thao tác

1. **Xác định phạm vi:** request nào thất bại, IP nguồn/đích nào, prefix nào, địa điểm nào? Phân biệt lỗi DNS đổi IP với route đổi trên cùng IP.
2. **Đo trên router đúng chặng:** client thường chỉ nhìn thấy default gateway. Tìm router thực hiện chọn đường giữa các peer, xác định VRF/bảng route và source interface.
3. **Lấy baseline:** snapshot route/FIB, policy rule, trạng thái link, neighbor ARP/ND và routing peers; lưu uptime, metric, next hop và điều kiện tải.
4. **Thu sự kiện liên tục:** dùng route monitor/telemetry, routing daemon logs, link/BFD event logs có dấu thời gian, cùng error rate/latency của ứng dụng.
5. **Đối chiếu từng thay đổi:** route bị rút vì peer Down hay vì prefix update? Kernel có thực sự thay FIB? Next hop có phân giải MAC? Gói trước/sau sự kiện đi đến đâu?
6. **Kiểm tra chiều ngược:** backend trả lời bằng tuyến nào, NAT/firewall có giữ trạng thái phiên qua failover không? Đừng bỏ qua bất đối xứng.
7. **Kết luận có mức độ chắc chắn:** viết dữ kiện quan sát được, nguyên nhân khả dĩ, giả thuyết cạnh tranh và phép thử xác nhận. Đề xuất chỉnh policy/timer chỉ khi hiểu nguyên nhân và có kế hoạch kiểm thử tác động.

### Mẫu biên bản dùng cho incident

~~~text
Thời gian (ISO 8601, timezone) và độ lệch đồng hồ:
Triệu chứng ứng dụng: timeout TCP / TLS / HTTP / sai dữ liệu:
Nguồn (host/pod/namespace, IP:port), đích (hostname, IP:port):
Prefix ảnh hưởng, VRF/table, router chọn tuyến:
Baseline route: protocol, prefix, next hop, interface, metric:
Timeline route add/delete/replace và FIB thực tế:
Routing peer state (BGP/OSPF/IS-IS) và BFD nếu có:
L2 neighbor ARP/ND của từng next hop:
Link state, errors/drops, MTU, CPU và các change log:
Capture hai phía (SYN/SYN-ACK/RST/retransmission), đường về:
Proxy/backend log và request ID:
Chặng cuối cùng đã được chứng minh thông:
Chặng đầu tiên bị lỗi hoặc thiếu bằng chứng:
Giả thuyết, phản ví dụ và phép thử xác nhận:
Ảnh hưởng, xử lý đề xuất, tiêu chí theo dõi sau xử lý:
~~~

## 10. Thực hành phân tích sự kiện mô phỏng

Đây là bài tập **chỉ đọc dữ liệu**, có thể luyện mà không thay route trên mạng production. Giả sử nhận được các bản ghi sau từ R-Core và ứng dụng; giờ đều đã được đồng bộ. Dấu thời gian trên dòng ứng dụng là **lúc ghi nhận kết quả/lỗi**, không nhất thiết là lúc bắt đầu yêu cầu TCP:

~~~text
09:20:00.000  R-Core  BGP R-B Established, R-C Established
09:20:00.050  R-Core  FIB 10.60.20.0/24 via 10.0.12.2 ens3
09:20:05.100  R-Core  BFD R-B Down
09:20:05.120  R-Core  RIB withdraw path via R-B
09:20:05.180  APP     TCP connect to 10.60.20.15:443 timeout (request r-101)
09:20:05.250  R-Core  FIB replace via 10.0.13.2 ens4
09:20:08.200  APP     HTTPS 200 from same VIP (request r-102)
09:20:22.300  R-Core  BFD R-B Up
09:20:22.900  R-Core  FIB replace via 10.0.12.2 ens3
09:20:30.100  R-Core  BFD R-B Down
09:20:30.190  APP     TCP connect timeout (request r-103)
09:20:30.240  R-Core  FIB replace via 10.0.13.2 ens4
~~~

**Câu hỏi 1.** Đây là route flapping hay một failover đơn lẻ? **Gợi ý:** Trong 30 giây, đường qua R-B nhiều lần bị bỏ/chọn trở lại. Có bằng chứng về thay đổi tuyến lặp lại; cần đo thêm nguyên nhân BFD Down và liệu backup path có khỏe.

**Câu hỏi 2.** Có thể kết luận BFD timer cấu hình sai gây timeout không? **Gợi ý:** Chưa. BFD Down đi trước route withdraw và timeout gần cùng thời điểm, nhưng chưa biết nguyên nhân BFD Down. Cần số liệu loss/CPU, interface logs, BFD packet và policy.

**Câu hỏi 3.** Có thể chứng minh tuyến là nguyên nhân trực tiếp của r-101/r-103 chỉ từ log này không? **Gợi ý:** Chưa hoàn toàn. Các timestamp có tương quan mạnh; cần capture hoặc telemetry xác định SYN/SYN-ACK có mất tại đường đổi và route chiều về, loại trừ endpoint/firewall.

**Câu hỏi 4.** Nếu `ip neigh show to 10.0.12.2` báo `STALE` khi tuyến quay về R-B, có thể xem đó là chứng cứ next hop bị hỏng không? **Gợi ý:** Không. `STALE` chỉ là ánh xạ chưa được xác nhận gần đây; phải theo dõi quá trình dùng lại, trạng thái `PROBE/FAILED` và capture ARP/ND.

**Câu hỏi 5.** Nếu route RIB của BGP đổi nhưng `ip monitor route` không in gì và kết nối vẫn tốt, nên báo thế nào? **Gợi ý:** Có route churn ở control plane, nhưng chưa có bằng chứng thay đổi FIB hay ảnh hưởng đến traffic. Cần xem path được chọn/cài vào kernel và lịch sử ứng dụng trước khi gọi đó là sự cố chuyển tiếp.

### Một báo cáo ngắn có thể bảo vệ bằng chứng cứ

> **Quan sát:** Từ 09:20:05 đến 09:20:30, đường `10.60.20.0/24` trên R-Core đổi giữa `10.0.12.2` và `10.0.13.2` nhiều lần. Các lần BFD R-B Down đi trước việc withdraw path và thay FIB. Hai request r-101/r-103 ghi timeout gần các cửa sổ hội tụ; r-102 thành công sau khi đường dự phòng được chọn.
>
> **Kết luận tạm thời:** Có **route flapping có tương quan thời gian với TCP connect timeout**. Chưa đủ chứng cứ xác nhận BFD, link hay firewall là nguyên nhân gốc.
>
> **Phép thử tiếp:** Đồng bộ log/capture hai đầu uplink, kiểm tra link error/CPU/BFD loss và stateful firewall/route về trong một chu kỳ tái hiện. Duy trì theo dõi số lần thay FIB và tỷ lệ lỗi request sau khi xác định/khắc phục trigger.

## 11. Những sai lầm cần tránh

| Sai lầm | Cách hiểu và đo đúng |
| --- | --- |
| “BGP peer Established nên route tới API chắc chắn ổn” | Peer state, prefix RIB, best path và FIB là các lớp khác nhau; kiểm tra từng lớp |
| “`ip neigh FAILED` là BGP neighbor Down” | `ip neigh` là ARP/ND; muốn xem BGP/OSPF neighbor phải dùng công cụ routing protocol |
| “Một lần route đổi = route flapping” | Một lần hội tụ có thể bình thường; flapping có đặc trưng thay đổi lặp lại và cần đo tác động |
| “Không thấy route đổi trong `ip route show`” | Snapshot có thể bỏ sót sự kiện ngắn; dùng route monitor và lịch sử control plane |
| “Route đã cài thì gói luôn đi được” | Còn ARP/ND, link, ACL/NAT/firewall, hop sau và route về |
| “HTTP 504 chứng minh lỗi BGP” | Cần log proxy/backend và packet/timeline để xác nhận quan hệ nhân quả |
| “BFD Down tức cáp mạng đứt” | Có thể do mất gói, CPU, QoS, policy hoặc timer; đối chiếu link và capture |
| “Bật damping hoặc tăng timer sẽ sửa tận gốc” | Chỉnh timer/policy có tác dụng phụ; chỉ làm sau khi xác định trigger, đánh giá hồi phục và kiểm thử |
| “Traceroute một lần hiển thị hai đường nghĩa là route flap” | ECMP/load balancing và ICMP policy có thể gây khác biệt; cần route/flow evidence |

## 12. Ghi nhớ

Muốn đối chiếu tuyến động và route flapping, luôn đo **ba dòng trạng thái đồng thời**: **(1) routing peer và RIB**, **(2) FIB + link + ARP/ND next hop**, **(3) gói TCP/TLS/HTTP và log request**. Chốt IP nguồn/đích, prefix, router chọn tuyến, VRF và timestamps trước. Chỉ kết luận route flapping gây lỗi ứng dụng khi chứng minh được route/next hop thay đổi **tại ranh giới có traffic bị ảnh hưởng**, đồng thời loại trừ các nguyên nhân cạnh tranh như DNS đổi đích, NAT/firewall mất state, route chiều về hoặc backend timeout.

Quy trình ngắn: **xác định phiên bị lỗi → ghi timeline → so neighbor giao thức với prefix RIB → kiểm tra FIB và ARP/ND → bắt gói hai chiều → ghép log ứng dụng → xác nhận giả thuyết bằng phép đo có thể lặp lại**. Đó là tư duy chẩn đoán mạng dựa trên chứng cứ mà một bài kiểm tra ping đơn lẻ không thể thay thế.
