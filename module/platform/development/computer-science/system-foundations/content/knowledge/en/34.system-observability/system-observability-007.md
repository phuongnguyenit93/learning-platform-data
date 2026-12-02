# Kiểm tra giao diện mạng, bảng định tuyến, kết nối và gói tin

Khi một ứng dụng không truy cập được dịch vụ, nguyên nhân có thể nằm ở nhiều lớp: card mạng chưa có link, interface chưa được gán địa chỉ, route chọn sai đường đi, neighbor resolution thất bại, firewall chặn gói, TCP không thiết lập được kết nối hoặc ứng dụng không lắng nghe trên cổng mong đợi. Một phép thử đơn lẻ như `ping` không thể xác nhận toàn bộ đường truyền.

Quan sát mạng có hiệu quả khi đi từ trạng thái cục bộ tới đường đi và cuối cùng là gói tin thực tế: kiểm tra interface và địa chỉ, xem route mà kernel sẽ chọn, kiểm tra ARP/NDP, kiểm tra socket, thử kết nối ở đúng giao thức và dùng packet capture khi cần bằng chứng ở mức gói. Bài học này tập trung vào công cụ Linux thường gặp trong vận hành và chẩn đoán hệ thống; một số nguyên tắc cũng áp dụng cho máy chủ, container, máy ảo và mạng cloud.

## 1. Mô hình quan sát mạng theo lớp

Một luồng giao tiếp thường đi qua các bước:

```mermaid
flowchart TD
    A[Ứng dụng tạo request] --> B[Socket TCP/UDP]
    B --> C[Route lookup và policy]
    C --> D[Neighbor resolution ARP/NDP]
    D --> E[Network interface / link]
    E --> F[Switch, router, firewall, network]
    F --> G[Interface phía đích]
    G --> H[Socket và ứng dụng đích]
    H --> I[Response quay về]
```

Mỗi bước có loại bằng chứng riêng:

| Lớp | Câu hỏi | Công cụ thường dùng |
| --- | --- | --- |
| Link/interface | Interface có tồn tại và link có up không? | `ip link`, `ip -s link`, `ethtool` |
| Addressing | Có IPv4/IPv6 và prefix đúng không? | `ip addr`, `ip -6 addr` |
| Routing | Kernel chọn interface, gateway và source IP nào? | `ip route`, `ip rule`, `ip route get` |
| Neighbor | MAC của next hop đã được phân giải chưa? | `ip neigh` |
| Socket | Có tiến trình lắng nghe hoặc kết nối không? | `ss` |
| Reachability | Host/port/service có phản hồi không? | `ping`, `tracepath`, `nc`, `curl` |
| Packet | Gói có rời host, tới host và nhận phản hồi không? | `tcpdump`, Wireshark, `tshark` |

Không nên nhảy ngay tới packet capture khi chưa xác định interface, địa chỉ và route. Ngược lại, khi trạng thái cấu hình trông đúng nhưng kết nối vẫn thất bại, capture ở hai đầu có thể phân biệt lỗi trên host với lỗi ở mạng trung gian.

## 2. Giao diện mạng và trạng thái link

Network interface là điểm mà hệ điều hành gửi/nhận frame hoặc packet. Nó có thể đại diện cho card vật lý, interface ảo hoặc tunnel.

Một số loại interface phổ biến:

- **Ethernet vật lý:** card mạng kết nối cáp hoặc module quang.
- **Loopback (`lo`):** giao tiếp nội bộ host, thường dùng địa chỉ `127.0.0.1` và `::1`.
- **VLAN:** interface logic gắn với VLAN ID trên một interface cha.
- **Bond/team:** nhóm nhiều interface vật lý để dự phòng hoặc phân phối tải.
- **Bridge:** kết nối các interface ở lớp 2, thường dùng cho VM/container.
- **Veth pair:** cặp Ethernet ảo thường nối network namespace với bridge hoặc interface khác.
- **TUN/TAP:** interface ảo cho tunnel lớp 3 hoặc lớp 2.

### Liệt kê interface

```bash
ip link show
ip -br link
```

`ip -br link` hiển thị dạng ngắn, dễ quan sát tên interface và trạng thái. Ví dụ:

```text
lo               UNKNOWN        00:00:00:00:00:00
enp3s0           UP             3c:fd:fe:12:34:56
ens5             DOWN           3c:fd:fe:65:43:21
docker0          UP             02:42:aa:bb:cc:dd
```

`UP` thường phản ánh administrative state; trạng thái hoạt động thực tế còn phụ thuộc carrier/link. Interface có thể được bật ở mức cấu hình nhưng không có tín hiệu vật lý.

### Administrative state và carrier

Hai khái niệm cần phân biệt:

- **Administrative UP/DOWN:** trạng thái do quản trị viên hoặc network manager cấu hình.
- **Operational state/carrier:** trạng thái vận hành được kernel/driver báo dựa trên link hoặc loại interface.

Xem chi tiết:

```bash
ip -details link show dev enp3s0
cat /sys/class/net/enp3s0/operstate
cat /sys/class/net/enp3s0/carrier
```

`carrier` thường là `1` khi link có tín hiệu và `0` khi không có; một số loại interface ảo không cung cấp semantics carrier giống card vật lý.

### Thống kê lỗi và packet drop

```bash
ip -s link show dev enp3s0
```

Các bộ đếm thường gặp gồm RX/TX bytes, packets, errors và dropped. So sánh hai lần lấy mẫu theo thời gian để biết bộ đếm có tăng hay không. Một giá trị `dropped` khác 0 tích lũy từ lâu chưa đủ kết luận đang có sự cố hiện tại.

### Tốc độ và duplex với ethtool

```bash
sudo ethtool enp3s0
sudo ethtool -i enp3s0
```

`ethtool` có thể hiển thị link detected, speed, duplex, auto-negotiation và thông tin driver/firmware. Speed hoặc duplex không mong đợi có thể gây throughput thấp, lỗi frame hoặc retransmission. Một số thiết bị ảo và driver không hỗ trợ mọi trường.

Không tự ý thay đổi speed/duplex trong lúc chẩn đoán nếu chưa phối hợp với cấu hình switch và quy trình mạng; mismatch có thể làm link mất kết nối.

## 3. Địa chỉ IP và prefix

Interface cần địa chỉ IP phù hợp để giao tiếp ở lớp mạng. Địa chỉ IP đi cùng prefix length, xác định phần network và phần host theo subnet.

```bash
ip addr show
ip -br addr
ip -4 addr show dev enp3s0
ip -6 addr show dev enp3s0
```

Ví dụ:

```text
inet 192.0.2.25/24 brd 192.0.2.255 scope global enp3s0
inet6 2001:db8:10::25/64 scope global
inet6 fe80::3efd:feff:fe12:3456/64 scope link
```

- `192.0.2.25/24` là IPv4 với prefix `/24`.
- `2001:db8:10::25/64` là IPv6 global-unicast trong dải tài liệu.
- `fe80::.../64` là IPv6 link-local, chỉ có ý nghĩa trên link và thường cần zone/interface khi tham chiếu từ ứng dụng.

### Kiểm tra địa chỉ bất thường

Các dấu hiệu cần chú ý:

- Interface không có địa chỉ mong đợi.
- Địa chỉ nằm ngoài subnet theo thiết kế.
- Có nhiều địa chỉ cùng loại nhưng source selection chọn địa chỉ không phù hợp.
- Địa chỉ IPv4 `169.254.0.0/16` xuất hiện khi host dùng IPv4 link-local, thường gặp khi DHCP không cấp được địa chỉ.
- IPv6 chỉ có link-local nhưng không có global/ULA như mong đợi.
- Địa chỉ có trạng thái `tentative` hoặc `dadfailed` trong IPv6, gợi ý Duplicate Address Detection chưa hoàn tất hoặc phát hiện trùng địa chỉ.

Địa chỉ IP trên interface không đảm bảo có route tới đích hoặc firewall cho phép traffic.

## 4. Route table và cách kernel chọn đường đi

Routing table quyết định packet IP được gửi qua interface nào, next-hop gateway nào và có thể dùng source address nào. Linux có thể có nhiều bảng định tuyến và policy rule.

Xem các route:

```bash
ip route show
ip -4 route show
ip -6 route show
```

Ví dụ:

```text
default via 192.0.2.1 dev enp3s0 proto dhcp metric 100
192.0.2.0/24 dev enp3s0 proto kernel scope link src 192.0.2.25
10.20.0.0/16 via 192.0.2.254 dev enp3s0 metric 200
```

Ý nghĩa:

- `default` là route được dùng khi không có route cụ thể hơn phù hợp.
- `via 192.0.2.1` chỉ định gateway/next hop.
- `dev enp3s0` chỉ định interface egress.
- `src 192.0.2.25` gợi ý source address khi route được chọn.
- `metric` là chi phí ưu tiên giữa các route có mức prefix tương đương trong cùng ngữ cảnh lựa chọn.

### Longest prefix match

Khi nhiều route cùng khớp địa chỉ đích, route có prefix cụ thể hơn thường được ưu tiên (longest prefix match). Ví dụ:

```text
10.0.0.0/8       via 192.0.2.1
10.20.0.0/16     via 192.0.2.2
10.20.30.0/24    via 192.0.2.3
```

Đích `10.20.30.45` khớp cả ba route nhưng route `/24` cụ thể nhất sẽ được chọn, nếu không có policy rule hoặc điều kiện đặc biệt làm thay đổi kết quả.

### Route lookup cho một đích cụ thể

Lệnh rất hữu ích:

```bash
ip route get 203.0.113.80
ip route get 10.20.30.45 from 192.0.2.25
```

Nó hỏi kernel sẽ định tuyến packet tới đích theo điều kiện hiện tại như thế nào. Kết quả có thể cho biết `via`, `dev`, `src`, mark hoặc thông tin khác. Đây thường là bằng chứng tốt hơn việc chỉ đọc route table bằng mắt.

Route lookup có thể phụ thuộc source address, fwmark, TOS, UID, VRF hoặc network namespace. Khi traffic thực tế có các thuộc tính đó, cần tái tạo điều kiện tương ứng khi dùng `ip route get`.

## 5. Default gateway và route sai

Default route thường được dùng cho địa chỉ không thuộc các mạng đã khai báo cụ thể. Nếu default gateway sai hoặc không thể reach, host có thể truy cập subnet cục bộ nhưng không ra được mạng ngoài.

Các dấu hiệu:

- Ping địa chỉ cùng subnet thành công nhưng địa chỉ ngoài subnet thất bại.
- `ip route get` cho thấy interface hoặc gateway không mong đợi.
- Neighbor entry của gateway ở trạng thái `INCOMPLETE` hoặc `FAILED`.
- Nhiều default route cùng tồn tại và route được chọn không đúng metric/policy.

Kiểm tra gateway:

```bash
ip route get 1.1.1.1
ip neigh show
```

Địa chỉ `1.1.1.1` chỉ là ví dụ một đích IPv4 công khai; trong môi trường doanh nghiệp, hãy chọn endpoint được phép và có thể truy cập theo chính sách mạng.

Không nên thêm một default route mới chỉ để thử nếu chưa hiểu route hiện tại. Route thay đổi có thể cắt phiên SSH hoặc làm mất đường quản trị từ xa.

## 6. Policy routing, nhiều bảng và VRF

Linux hỗ trợ **policy routing**: route được chọn dựa trên rule ngoài địa chỉ đích, chẳng hạn source IP, fwmark hoặc interface vào.

Xem rule và các bảng:

```bash
ip rule show
ip route show table main
ip route show table local
ip route show table 100
```

Một rule có thể yêu cầu traffic từ source subnet cụ thể tra cứu bảng khác. Điều này thường dùng khi host có nhiều uplink, VPN hoặc mạng tách biệt.

Ví dụ khái niệm:

```text
from 198.51.100.0/24 lookup 100
```

Rule này yêu cầu packet có source thuộc subnet đó tra cứu bảng 100 theo thứ tự rule. Bảng 100 phải có route phù hợp; nếu không, lookup có thể tiếp tục theo rule sau hoặc thất bại tùy cấu hình.

**VRF (Virtual Routing and Forwarding)** cho phép tách các miền định tuyến trên cùng host. Interface được gắn vào VRF sẽ sử dụng routing table tương ứng. Khi chẩn đoán, cần xác định process hoặc socket nằm trong VRF nào; chỉ xem `main` có thể không giải thích được route thực tế.

## 7. Network namespace và mạng container

Network namespace tạo một ngữ cảnh mạng riêng, có interface, route table, neighbor table, socket và firewall state riêng. Container thường được kết nối vào host qua veth pair và bridge hoặc qua cơ chế CNI.

Các lệnh quan sát namespace:

```bash
ip netns list
ip netns exec app-ns ip -br addr
ip netns exec app-ns ip route
```

Container runtime có thể không đặt tên namespace trong `ip netns list`; khi đó có thể xác định namespace qua PID và dùng:

```bash
nsenter -t 1234 -n ip addr
nsenter -t 1234 -n ip route
```

`1234` là PID ví dụ của tiến trình trong namespace. Cần quyền phù hợp và xác minh PID trước khi thao tác.

Khi ứng dụng trong container không kết nối được, chạy `ip route` trên host chưa chắc đủ. Cần kiểm tra route và địa chỉ bên trong network namespace của ứng dụng, rồi theo dõi veth/bridge/host route tới mạng bên ngoài.

## 8. Neighbor table: ARP và NDP

Để gửi frame Ethernet tới một IPv4 next hop trong cùng link, host cần biết MAC address tương ứng. **ARP** ánh xạ IPv4 sang MAC. Với IPv6, **Neighbor Discovery Protocol (NDP)** dùng ICMPv6 Neighbor Solicitation/Advertisement cùng Router Solicitation/Advertisement.

Xem neighbor table:

```bash
ip neigh show
ip -4 neigh show dev enp3s0
ip -6 neigh show dev enp3s0
```

Một số trạng thái Linux thường gặp:

| Trạng thái | Ý nghĩa khái quát |
| --- | --- |
| `REACHABLE` | Neighbor gần đây được xác nhận có thể reach. |
| `STALE` | Entry tồn tại nhưng chưa được xác nhận gần đây; có thể được kiểm tra lại khi dùng. |
| `DELAY` | Kernel đang chờ trước khi gửi probe xác minh. |
| `PROBE` | Đang gửi probe để xác minh neighbor. |
| `INCOMPLETE` | Chưa phân giải xong địa chỉ lớp liên kết. |
| `FAILED` | Phân giải neighbor thất bại. |
| `PERMANENT` | Entry tĩnh, không tự hết hạn theo cách entry động thường làm. |

Nếu gateway ở cùng subnet nhưng neighbor entry `INCOMPLETE` kéo dài rồi thành `FAILED`, hãy kiểm tra VLAN, switch port, cáp, bridge, ARP/NDP filtering hoặc gateway. Nếu đích nằm ngoài subnet, host thường chỉ cần phân giải MAC của gateway chứ không phải MAC của host đích.

Không xóa neighbor entry như bước đầu tiên. Entry có thể tự được làm mới; việc xóa có thể làm gián đoạn traffic và che dấu triệu chứng.

## 9. Socket và cổng đang lắng nghe

Một host có IP đúng và route đúng vẫn có thể không cung cấp dịch vụ nếu không có tiến trình lắng nghe trên cổng cần thiết.

`ss` là công cụ quan sát socket hiện đại:

```bash
ss -tulpen
ss -ltnp
ss -lunp
ss -tan state established
```

- `-t`: TCP.
- `-u`: UDP.
- `-l`: listening sockets.
- `-n`: hiển thị số, không phân giải tên.
- `-p`: hiển thị tiến trình nếu đủ quyền.
- `-e`: thông tin socket mở rộng.

Ví dụ:

```text
LISTEN 0 4096 0.0.0.0:8080 0.0.0.0:* users:(('api-server',pid=2100,fd=7))
LISTEN 0 4096 127.0.0.1:9000 0.0.0.0:* users:(('worker',pid=2200,fd=9))
```

Service lắng nghe trên `127.0.0.1:9000` chỉ nhận kết nối loopback; client ở máy khác không thể kết nối tới địa chỉ LAN của host qua socket đó. Nếu service cần nhận traffic từ mạng, kiểm tra bind address, firewall và kiến trúc triển khai.

Với UDP, `LISTEN` không có cùng semantics như TCP; UDP socket có thể bind cổng mà không thực hiện handshake.

## 10. Kiểm tra reachability bằng ping

`ping` gửi ICMP Echo Request và chờ Echo Reply:

```bash
ping -c 4 192.0.2.1
ping -6 -c 4 2001:db8:10::1
```

Ping hữu ích để kiểm tra một dạng reachability IP và đo round-trip time (RTT), packet loss. Tuy nhiên:

- Firewall có thể chặn ICMP dù TCP service vẫn hoạt động.
- Một số router giới hạn hoặc ưu tiên thấp ICMP.
- Echo Reply thành công không chứng minh port TCP/UDP của ứng dụng mở.
- Ping thất bại không chứng minh host đích đã tắt.
- RTT gồm cả xử lý ở endpoint và đường truyền, không chỉ latency của link.

Khi kiểm tra source/interface cụ thể:

```bash
ping -I enp3s0 -c 4 192.0.2.1
ping -I 192.0.2.25 -c 4 203.0.113.80
```

Chọn interface hoặc source address giúp tái tạo một đường đi cụ thể. Nếu host có nhiều interface, ping mặc định có thể dùng source/route khác với ứng dụng thật.

## 11. Kiểm tra TCP và UDP ở mức ứng dụng

Muốn xác minh một cổng TCP có thể kết nối, hãy thử TCP thay vì chỉ ping:

```bash
nc -vz 203.0.113.80 443
nc -vz -w 3 192.0.2.40 5432
```

`nc -vz` thử thiết lập TCP connection mà không gửi payload ứng dụng. Kết quả thành công cho biết handshake TCP tới endpoint đó hoàn tất tại thời điểm thử; nó chưa chứng minh HTTP, TLS, xác thực hay logic ứng dụng hoạt động.

Với UDP, không có handshake tương đương TCP. `nc -u` có thể gửi datagram nhưng việc lệnh không báo lỗi không chứng minh ứng dụng đích đã nhận hoặc xử lý datagram. Cần kiểm tra response giao thức, log hoặc packet capture ở phía nhận.

### Kiểm tra HTTP/HTTPS bằng curl

```bash
curl -v --connect-timeout 3 https://example.test/health
curl -I --connect-timeout 3 http://192.0.2.40:8080/
```

`curl -v` hiển thị các bước phân giải, kết nối TCP, TLS và trao đổi HTTP ở mức client. `-I` gửi HEAD request nếu server hỗ trợ. HTTP status code cho biết server đã phản hồi ở tầng HTTP; status 401/403 vẫn chứng minh đã tới một HTTP server nhưng quyền truy cập bị từ chối.

Không đưa token, cookie hoặc dữ liệu nhạy cảm vào command line/log khi chia sẻ output.

## 12. Trace route và xác định hop gây gián đoạn

`traceroute` hoặc `tracepath` tìm các hop trên đường đi bằng cách tăng TTL (IPv4) hoặc Hop Limit (IPv6). Router giảm TTL/Hop Limit; khi về 0, nó có thể gửi ICMP Time Exceeded.

```bash
tracepath 203.0.113.80
traceroute -n 203.0.113.80
traceroute -6 -n 2001:db8:20::80
```

Kết quả có thể hiển thị các hop trung gian và RTT. Nhưng một hop hiện `*` không nhất thiết là điểm mất packet: router có thể không gửi ICMP, rate-limit control traffic hoặc có policy không phản hồi traceroute trong khi vẫn forward traffic bình thường.

Traceroute có thể dùng UDP, ICMP hoặc TCP tùy công cụ/tùy chọn. Nếu firewall chỉ cho phép một loại traffic, kết quả giữa các mode có thể khác nhau. Khi cần kiểm tra đường đi của ứng dụng HTTPS, TCP traceroute tới port 443 đôi khi gần với traffic thật hơn, nhưng vẫn không thay thế kết nối ứng dụng.

## 13. MTU và Path MTU Discovery

**MTU (Maximum Transmission Unit)** là kích thước payload lớp liên kết tối đa mà interface có thể truyền trong một frame/packet theo cấu hình. Ethernet thông thường có MTU IP 1500 byte; tunnel/VPN có thể làm giảm MTU hữu dụng do overhead.

Nếu packet lớn hơn MTU của một link:

- IPv4 có thể phân mảnh nếu không đặt DF và chính sách cho phép.
- IPv6 router không phân mảnh packet; nguồn cần điều chỉnh kích thước theo ICMPv6 Packet Too Big.
- Nếu ICMP cần thiết bị chặn, Path MTU Discovery có thể hỏng, tạo hiện tượng kết nối thiết lập được nhưng truyền dữ liệu lớn bị treo.

Kiểm tra MTU interface:

```bash
ip link show dev enp3s0
```

Thử path MTU với `tracepath`:

```bash
tracepath 203.0.113.80
```

Với IPv4 Linux, có thể thử packet không phân mảnh bằng ping:

```bash
ping -M do -s 1472 -c 3 192.0.2.1
```

Với IPv4, ICMP header 8 byte cộng payload 1472 byte tạo IP packet 1500 byte (không tính Ethernet header). Cần điều chỉnh kích thước theo MTU dự kiến và đường truyền; tùy hệ điều hành, cú pháp khác nhau. Ping lớn thất bại có thể do ICMP bị chặn chứ không nhất thiết MTU thấp.

## 14. Packet capture với tcpdump

`tcpdump` thu packet tại một interface và lọc bằng Berkeley Packet Filter (BPF). Đây là công cụ quan trọng để xác minh packet có xuất hiện ở một điểm quan sát hay không.

Liệt kê interface có thể capture:

```bash
sudo tcpdump -D
```

Capture cơ bản:

```bash
sudo tcpdump -ni enp3s0
sudo tcpdump -ni any host 203.0.113.80
sudo tcpdump -ni enp3s0 'tcp port 443'
```

- `-n`: không phân giải địa chỉ/port thành tên.
- `-i`: chọn interface; `any` trên Linux thu từ nhiều interface theo cơ chế cooked capture.
- `host`: lọc địa chỉ nguồn hoặc đích.
- `tcp port`: lọc TCP theo cổng.

Lưu capture để phân tích sau:

```bash
sudo tcpdump -ni enp3s0 -s 0 -w /tmp/https-test.pcap 'host 203.0.113.80 and tcp port 443'
```

Đọc file:

```bash
tcpdump -nn -r /tmp/https-test.pcap
```

`-s 0` yêu cầu snap length đủ lớn theo cách triển khai tcpdump hiện đại để capture packet đầy đủ. File pcap có thể chứa payload, cookie hoặc dữ liệu nhạy cảm; giới hạn quyền, thời gian capture và retention.

### Capture ở đúng interface

Nếu host có nhiều interface, bridge, VLAN hoặc namespace, capture ở `any` giúp khảo sát nhanh nhưng có thể khó phân biệt packet đi qua đường nào và đôi khi cùng traffic xuất hiện ở nhiều điểm. Khi đã biết đường đi, capture ở interface ingress/egress cụ thể sẽ rõ hơn.

Với container, cần capture trong namespace của container hoặc trên veth/bridge/host interface tương ứng. Capture trên host vật lý không nhất thiết hiển thị mọi packet theo cùng định dạng hoặc ở đúng điểm trước/sau NAT.

## 15. Đọc TCP handshake và dấu hiệu lỗi

TCP thiết lập kết nối bằng three-way handshake:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S-->>C: SYN, ACK
    C->>S: ACK
    Note over C,S: TCP connection established
```

Trong `tcpdump`, có thể thấy cờ `S`, `S.`, `.` hoặc `R` tương ứng SYN, SYN-ACK, ACK và RST tùy cách hiển thị.

Các mẫu thường gặp:

| Dấu hiệu capture | Khả năng cần kiểm tra |
| --- | --- |
| SYN lặp lại, không có SYN-ACK | Packet không tới server, server không phản hồi, firewall/drop hoặc đường về lỗi. |
| SYN tới server, server gửi RST | Không có socket lắng nghe hoặc host/network policy chủ động reset. |
| SYN và SYN-ACK thấy ở server nhưng client không nhận | Lỗi đường về, firewall/NAT hoặc packet bị mất sau server. |
| Handshake thành công rồi RST | Ứng dụng, proxy hoặc policy đóng kết nối sau khi thiết lập. |
| Retransmission nhiều | Packet loss, congestion, lỗi link, buffer hoặc thiết bị trung gian. |
| Zero window | Receiver thông báo không còn receive buffer để nhận thêm dữ liệu tại thời điểm đó. |

Một packet capture ở một đầu chỉ cho biết điều đầu đó nhìn thấy. Để xác định packet bị mất ở đâu, capture đồng thời ở client, server và/hoặc điểm trung gian nếu có quyền.

## 16. Phân tích DNS, ICMP và UDP

### DNS

DNS thường dùng UDP port 53, đôi khi TCP port 53; DNS over TLS/HTTPS dùng transport khác. Capture truy vấn DNS truyền thống:

```bash
sudo tcpdump -ni any 'udp port 53 or tcp port 53'
```

Nếu truy vấn DNS không có response, cần kiểm tra resolver, route tới DNS server, firewall, split DNS hoặc policy mạng. Nếu DNS trả đúng IP nhưng ứng dụng không kết nối được, lỗi có thể ở tầng sau DNS.

### ICMP

ICMP cung cấp thông báo điều khiển như Echo, Destination Unreachable, Time Exceeded và Fragmentation Needed (IPv4). IPv6 dùng ICMPv6 cho nhiều chức năng thiết yếu, bao gồm NDP và Packet Too Big.

Không nên chặn toàn bộ ICMPv6 một cách máy móc vì điều đó có thể phá Neighbor Discovery và Path MTU Discovery. Chính sách firewall cần cho phép các loại ICMPv6 cần thiết theo thiết kế mạng.

### UDP

UDP không thiết lập kết nối trước khi gửi dữ liệu. Không có handshake nghĩa là sender không nhận được xác nhận vận chuyển mặc định. Nếu ứng dụng cần độ tin cậy, nó phải cung cấp timeout, retry, sequence hoặc acknowledgement ở tầng ứng dụng.

## 17. Bắt gói theo chiều và theo điểm quan sát

Khi điều tra kết nối client tới server, có thể capture đồng thời:

```bash
# Trên client
sudo tcpdump -ni enp3s0 'host 203.0.113.80 and tcp port 443'

# Trên server
sudo tcpdump -ni ens5 'host 198.51.100.25 and tcp port 443'
```

Giả sử client gửi SYN:

- Nếu client capture thấy SYN rời interface nhưng server không thấy SYN đến, nghi ngờ mạng giữa hai host, route, ACL hoặc thiết bị trung gian.
- Nếu server thấy SYN nhưng không gửi SYN-ACK, kiểm tra socket, firewall local và kernel/network stack.
- Nếu server gửi SYN-ACK nhưng client không thấy, kiểm tra route/firewall/NAT trên đường về.
- Nếu cả hai thấy handshake nhưng ứng dụng lỗi, chuyển sang kiểm tra TLS, HTTP, authentication và application log.

Đây là suy luận theo điểm capture, không phải kết luận tuyệt đối: offload, mirroring, asymmetric routing, NAT và capture trên `any` có thể làm gói xuất hiện khác dự kiến.

## 18. Offload và khác biệt giữa capture với wire

NIC và kernel có thể dùng checksum offload, segmentation offload (TSO/GSO) và receive coalescing (GRO/LRO) để tăng hiệu năng. Vì vậy, packet capture trên host có thể cho thấy:

- Checksum chưa được NIC tính tại thời điểm tcpdump quan sát, nên Wireshark báo checksum incorrect dù packet trên dây có thể đúng.
- Một packet lớn hơn MTU xuất hiện trước khi TSO/GSO chia thành frame phù hợp.
- Nhiều packet nhận được được gộp trước khi capture ở một hook nhất định.

Không nên kết luận NIC hoặc mạng làm hỏng checksum chỉ từ cảnh báo checksum trong capture trên host. Khi cần xác minh wire-level, dùng network tap hoặc SPAN/mirror port phù hợp; việc tắt offload để thử có thể ảnh hưởng hiệu năng và nên thực hiện có kiểm soát.

## 19. NAT, firewall và asymmetric routing

Một packet có thể đi qua nhiều lớp xử lý trước khi ra khỏi host:

- Firewall cục bộ như nftables/iptables.
- Connection tracking.
- NAT hoặc port forwarding.
- Bridge, container network hoặc virtual switch.
- Firewall/router bên ngoài.

Một số lệnh chỉ đọc trạng thái:

```bash
sudo nft list ruleset
sudo iptables -S
sudo iptables -t nat -S
```

Không phải hệ thống nào cũng dùng cả nftables và iptables theo cách độc lập; `iptables` có thể là frontend tương thích nft. Kiểm tra backend và công cụ quản trị thực tế trước khi diễn giải.

**Asymmetric routing** xảy ra khi đường đi request và response khác nhau. Stateful firewall có thể chỉ thấy một chiều và drop chiều còn lại. Khi capture ở một đầu chỉ thấy packet một chiều, cần xem route và policy ở cả hai phía, cũng như NAT/conntrack.

## 20. IPv6 cần quan sát riêng

IPv6 không chỉ là địa chỉ dài hơn IPv4. Cách tìm router, neighbor và xử lý MTU có khác biệt:

- Router Advertisement (RA) có thể cung cấp default router và prefix.
- Neighbor Discovery dùng ICMPv6 thay ARP.
- Link-local address thường cần zone/interface để xác định scope.
- Router IPv6 không phân mảnh packet; Path MTU Discovery phụ thuộc ICMPv6 Packet Too Big.
- Dual-stack host có thể ưu tiên IPv6 nhưng đường IPv6 lỗi, khiến ứng dụng chậm trước khi fallback IPv4.

Lệnh hữu ích:

```bash
ip -6 addr show
ip -6 route show
ip -6 neigh show
ping -6 -c 4 2001:db8:20::1
```

Nếu ứng dụng hỗ trợ, so sánh kết quả IPv4 và IPv6 riêng để xác định lỗi thuộc một address family hay toàn bộ kết nối.

## 21. Quan sát kết nối bằng ss và socket diagnostics

`ss` giúp xác định socket đang ở trạng thái nào và tiến trình nào sở hữu socket:

```bash
ss -s
ss -tan
ss -tan state syn-sent
ss -tan state time-wait
ss -tanp '( sport = :443 or dport = :443 )'
```

Một số TCP state:

| State | Ý nghĩa khái quát |
| --- | --- |
| `LISTEN` | Socket đang chờ kết nối đến. |
| `SYN-SENT` | Client đã gửi SYN và đang chờ phản hồi. |
| `SYN-RECV` | Server đã nhận SYN và đang chờ ACK hoàn tất handshake. |
| `ESTAB` | Kết nối đã thiết lập. |
| `FIN-WAIT-*` | Một phía đang đóng kết nối theo quy trình FIN. |
| `CLOSE-WAIT` | Đã nhận FIN từ peer; ứng dụng local chưa đóng socket. |
| `TIME-WAIT` | Giữ trạng thái chờ để xử lý packet trễ và bảo vệ kết nối mới cùng tuple. |

Nhiều socket `CLOSE-WAIT` kéo dài có thể gợi ý ứng dụng không đóng socket sau khi peer đóng. Nhiều `TIME-WAIT` không tự động là lỗi; đó là trạng thái bình thường trong TCP và cần được đánh giá theo tải/port usage.

## 22. Công cụ bổ sung trên Windows

Nếu endpoint là Windows, có thể dùng công cụ tích hợp:

```powershell
Get-NetAdapter
Get-NetIPConfiguration
Get-NetRoute
Get-NetNeighbor
Test-NetConnection example.test -Port 443
netstat -ano
```

- `Get-NetAdapter`: trạng thái adapter, link speed và thông tin cơ bản.
- `Get-NetIPConfiguration`: địa chỉ và gateway.
- `Get-NetRoute`: bảng route.
- `Get-NetNeighbor`: neighbor cache.
- `Test-NetConnection`: kiểm tra reachability và TCP port.
- `netstat -ano`: socket và PID sở hữu.

Packet capture trên Windows có thể dùng Wireshark/Npcap hoặc công cụ hệ thống như `pktmon` tùy phiên bản. Lệnh và quyền capture phụ thuộc cấu hình endpoint.

## 23. Quy trình chẩn đoán có hệ thống

Khi một ứng dụng không kết nối được tới `service.example.test:443`, hãy đi theo trình tự:

1. **Xác định đích:** DNS trả về IP nào? Có nhiều A/AAAA record không? Lỗi có xảy ra với mọi địa chỉ không?
2. **Kiểm tra interface:** interface đang dùng có UP, carrier và error/drop bất thường không?
3. **Kiểm tra địa chỉ:** source IP, prefix và address state có đúng không?
4. **Kiểm tra route:** `ip route get <destination>` chọn gateway/interface/source nào?
5. **Kiểm tra neighbor:** host có phân giải được MAC của next hop không?
6. **Kiểm tra socket đích:** server có bind đúng địa chỉ và port không?
7. **Kiểm tra reachability:** ping, tracepath và TCP connect có kết quả gì? Không dùng một phép thử làm bằng chứng duy nhất.
8. **Kiểm tra firewall/NAT:** packet có bị drop, reject hoặc dịch địa chỉ không?
9. **Capture hai đầu:** SYN có rời client, tới server và có SYN-ACK quay lại không?
10. **Chuyển lên tầng ứng dụng:** nếu TCP đã established, kiểm tra TLS, HTTP status, authentication và log service.

Ghi lại thời điểm, source/destination IP và port, interface, namespace, command cùng output. Khi nhiều người cùng điều tra, một timestamp và tuple kết nối thống nhất giúp đối chiếu capture hai đầu.

## 24. Ví dụ thực tế: ping được gateway nhưng không truy cập API

Giả sử máy có địa chỉ `192.0.2.25/24`, gateway `192.0.2.1`, API `203.0.113.80:443`.

```bash
ip -br link
ip -br addr
ip route get 203.0.113.80
ip neigh show dev enp3s0
ping -c 3 192.0.2.1
nc -vz -w 3 203.0.113.80 443
curl -v --connect-timeout 3 https://api.example.test/health
```

Diễn giải theo bằng chứng:

- Nếu interface không có carrier: kiểm tra cáp, switch port, VLAN hoặc virtual switch.
- Nếu không có IP hoặc prefix sai: kiểm tra DHCP/static config và network manager.
- Nếu route lookup chọn gateway sai: kiểm tra default route, metric và policy rule.
- Nếu neighbor gateway `FAILED`: kiểm tra ARP, VLAN và link layer.
- Nếu ping gateway thành công nhưng TCP timeout: kiểm tra route tới đích, firewall, NAT và server.
- Nếu TCP connect thành công nhưng curl báo TLS error: mạng IP/TCP đã đi được; kiểm tra certificate, SNI, TLS version và proxy.
- Nếu HTTP trả 401/403: server đã phản hồi; kiểm tra credentials và authorization.

## 25. Các hiểu nhầm thường gặp

- **“Interface UP nghĩa là có mạng.”** Administrative UP không đảm bảo carrier, IP, route hoặc kết nối tới đích.
- **“Có IP là truy cập được Internet.”** Cần route, next-hop resolution, firewall và đường đi hai chiều.
- **“Ping thành công chứng minh service hoạt động.”** Ping chỉ kiểm tra ICMP Echo; TCP port và ứng dụng là các lớp khác.
- **“Ping thất bại nghĩa host đã tắt.”** ICMP có thể bị chặn hoặc rate-limit.
- **“Default route luôn được dùng.”** Route cụ thể hơn, policy rule, VRF hoặc namespace có thể chọn đường khác.
- **“Không thấy một hop trong traceroute nghĩa packet mất tại hop đó.”** Router có thể không phản hồi TTL-expired nhưng vẫn forward packet.
- **“UDP connect thành công giống TCP.”** UDP không có handshake; cần kiểm tra response giao thức hoặc capture phía nhận.
- **“Một capture ở client đủ xác định packet mất ở đâu.”** Cần so sánh điểm quan sát, tốt nhất capture cả hai đầu khi có thể.
- **“Checksum incorrect trong tcpdump chắc chắn là lỗi mạng.”** Offload có thể khiến checksum chưa được NIC tính tại điểm capture.
- **“IPv6 có thể chặn toàn bộ ICMPv6.”** Làm vậy có thể phá NDP và Path MTU Discovery.
- **“Nhiều TIME-WAIT luôn là leak.”** TIME-WAIT là trạng thái TCP bình thường; cần đánh giá cùng tải và giới hạn tài nguyên.
- **“Sửa route từ xa là thao tác vô hại.”** Route sai có thể cắt phiên quản trị và làm host mất kết nối.

## 26. Bảo mật và quyền riêng tư khi capture

Packet capture có thể chứa nội dung ứng dụng, địa chỉ nội bộ, DNS query, cookie, token hoặc dữ liệu cá nhân. Trước khi capture:

- Chọn interface và filter hẹp nhất đáp ứng mục tiêu.
- Chỉ capture trong khoảng thời gian cần thiết.
- Lưu file ở vị trí có quyền truy cập hạn chế.
- Không chia sẻ pcap công khai; kiểm tra và loại bỏ dữ liệu nhạy cảm trước khi gửi.
- Tuân thủ quyền quản trị và chính sách giám sát mạng của tổ chức.
- Xóa capture theo retention policy sau khi điều tra hoàn tất.

Capture trên interface có thể cần quyền root hoặc capability phù hợp như `CAP_NET_RAW`/`CAP_NET_ADMIN`, tùy công cụ và cấu hình. Không cấp quyền rộng cho người dùng hoặc container chỉ để tiện chạy tcpdump.

## 27. Bài tập tự kiểm tra

### Bài 1: Interface UP nhưng không truy cập được gateway

`ip link` báo interface UP nhưng `ip neigh` cho gateway ở trạng thái `FAILED`. Nên kiểm tra lớp nào trước?

**Lời giải:** Kiểm tra link/carrier, VLAN, switch port, bridge và ARP/NDP trên cùng link. Interface UP ở mức administrative không chứng minh neighbor có thể được phân giải.

### Bài 2: Chọn route

Route table có `10.0.0.0/8`, `10.20.0.0/16` và `10.20.30.0/24`. Đích `10.20.30.45` thường khớp route nào?

**Lời giải:** Route `/24` vì longest prefix match chọn route cụ thể nhất, nếu policy routing hoặc điều kiện khác không thay đổi kết quả.

### Bài 3: Ping được nhưng TCP timeout

Host đích trả lời ICMP Echo nhưng `nc -vz host 443` timeout. Kết luận nào phù hợp?

**Lời giải:** IP reachability theo ICMP có hoạt động, nhưng chưa chứng minh TCP port 443 có thể kết nối. Kiểm tra listener, firewall, NAT và đường TCP hai chiều.

### Bài 4: SYN lặp lại

Capture phía client cho thấy SYN được retransmit nhiều lần nhưng không có SYN-ACK. Nên capture thêm ở đâu?

**Lời giải:** Capture trên server và các điểm mạng có thể quan sát. Nếu server không thấy SYN, nghi ngờ đường đi hoặc firewall trung gian; nếu server thấy SYN nhưng không trả SYN-ACK, kiểm tra socket và firewall local.

### Bài 5: Service chỉ bind localhost

`ss -ltnp` cho thấy service bind `127.0.0.1:9000`. Máy khác trong LAN có thể truy cập IP LAN của host ở port 9000 không?

**Lời giải:** Thông thường không, vì socket chỉ bind loopback. Cần cấu hình bind address phù hợp và kiểm tra firewall/chính sách bảo mật.

### Bài 6: Packet lớn bị treo

TCP handshake thành công nhưng truyền file lớn bị treo qua VPN. Một nguyên nhân cần kiểm tra là gì?

**Lời giải:** Path MTU Discovery hoặc MTU tunnel. Dùng `tracepath`, capture ICMP Packet Too Big/Fragmentation Needed và kiểm tra MTU trên đường đi; cũng cần loại trừ lỗi ứng dụng khác.

## Ghi nhớ

- Chẩn đoán mạng theo lớp: interface/link → IP/prefix → route/policy → ARP/NDP → socket → reachability → packet → ứng dụng.
- `ip link`, `ip addr`, `ip route`, `ip rule`, `ip route get` và `ip neigh` là nhóm công cụ cơ bản để hiểu trạng thái mạng của kernel.
- Longest prefix match chọn route cụ thể nhất; policy routing, VRF và network namespace có thể làm kết quả khác với route table `main`.
- Neighbor table cho biết ARP/NDP đã phân giải next hop hay chưa; đích ngoài subnet thường cần MAC của gateway.
- `ss` cho biết socket đang lắng nghe, kết nối và ở TCP state nào; socket bind loopback không nhận traffic từ LAN.
- Ping chỉ kiểm tra ICMP; `nc` kiểm tra TCP connect; `curl` kiểm tra thêm TLS/HTTP; UDP cần kiểm tra response ở tầng ứng dụng.
- Traceroute/tracepath giúp suy luận đường đi nhưng hop không phản hồi không nhất thiết làm rơi traffic.
- MTU và Path MTU Discovery ảnh hưởng packet lớn; ICMP cần thiết, đặc biệt ICMPv6, không nên bị chặn tùy tiện.
- `tcpdump` cung cấp bằng chứng packet tại điểm capture; capture hai đầu giúp xác định packet mất trước hay sau server.
- Offload, NAT, firewall, asymmetric routing và namespace có thể làm capture khác với hình dung đơn giản về đường đi.
- Giới hạn thời gian capture, filter hẹp và bảo vệ pcap vì packet có thể chứa dữ liệu nhạy cảm.
