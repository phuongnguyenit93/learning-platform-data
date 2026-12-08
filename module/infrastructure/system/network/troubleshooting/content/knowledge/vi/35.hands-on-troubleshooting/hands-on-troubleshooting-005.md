# Tái hiện truyền dữ liệu lớn bị treo do Path MTU

Một kết nối HTTPS qua VPN mở được TCP, TLS handshake thành công, trả `HTTP 200` với `/health` chỉ vài trăm byte; nhưng khi người dùng tải báo cáo 8 MiB, trình duyệt đứng ở trạng thái «đang nhận dữ liệu» rồi timeout. Người trực ca tăng timeout từ 10 lên 60 giây: một số request thành công, nhiều request khác vẫn treo. Một khả năng đáng kiểm là **Path MTU black hole**: segment TCP nhỏ đi qua được nhưng một IP packet lớn hơn MTU trên chặng trung gian bị loại bỏ; nguồn gửi không nhận được (hoặc không xử lý được) thông điệp ICMP cần thiết để giảm kích thước gói.

Tuy nhiên, **«gói lớn treo» không tự động đồng nghĩa Path MTU**. Backend có thể chậm xử lý body, proxy giới hạn request size, TCP receiver quảng bá **Zero Window**, một số traffic bị firewall drop theo policy, hoặc ứng dụng chờ downstream. Bài thực hành sẽ tái hiện **một cơ chế PMTUD black hole cụ thể** trong phòng lab, thu bằng chứng cả hai chiều, sau đó so với những giả thuyết cạnh tranh trước khi đề xuất remediation.

Đây là bài thuộc chương **Thực hành tổng hợp** của mô-đun **NETWORK_TROUBLESHOOTING**: rèn quy trình chẩn đoán sự cố qua triệu chứng, phạm vi, DNS, IP, routing, TCP, TLS, HTTP và gói tin/log; ưu tiên **đo và khoanh vùng** thay vì đổi cấu hình theo phỏng đoán. Bài học là tài liệu tự chứa: có lý thuyết, topology, thao tác lab an toàn, tín hiệu mong đợi, cách xử lý kết quả sai lệch, ma trận xác minh, tình huống và lời giải.

> **Giới hạn an toàn:** Các IP trong ví dụ dùng dải tài liệu `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32`; chúng chỉ tồn tại bên trong các namespace lab hoặc trên sơ đồ. Phần **thay MTU, bật forwarding, lọc ICMP và xóa namespace** chỉ được chạy trong **Linux VM/lab dùng một lần, có quyền root và được phê duyệt**, tuyệt đối không chạy nguyên khối trên host/router/cluster production. Các lệnh đọc trạng thái/capture trên hệ thống thật cũng cần đúng quyền, tránh thu dữ liệu nhạy cảm và có giới hạn số packet/dung lượng. Không chủ ý làm gián đoạn traffic của người khác để tái hiện outage.

## 1. Mục tiêu và tiêu chí hoàn thành bài thực hành

Sau bài này, người học có thể:

1. Phân biệt **interface/link MTU**, **Path MTU (PMTU)**, **TCP MSS**, **IP fragmentation**, **IPv4 DF** và **IPv6 Packet Too Big**.
2. Giải thích tại sao **TCP SYN và HTTP request nhỏ thành công** trong khi tải dữ liệu lớn timeout trên một đường có tunnel/VPN/encapsulation.
3. Tạo được một mạng **client → router MTU thấp → server** hoàn toàn biệt lập bằng Linux network namespaces và veth, không chạm đến thiết bị mạng thật.
4. Tái hiện đường có PMTU thấp khi **ICMP Fragmentation Needed bị chặn**, kiểm sự khác nhau giữa tải nhỏ và body lớn; xác minh sự cố biến mất khi thông báo PTB được cho qua.
5. Đọc `ip route get`, `ip -d link`, `tracepath`, `ping -M do -s`, `ss -tin`, `tcpdump` và Wireshark; hiểu hạn chế từng công cụ.
6. Ghép **Seq/ACK, retransmission, ICMP type/code, effective MSS, pmtu, receiver window** với HTTP timeouts và application logs.
7. Chọn đúng hướng sửa: **ICMP PMTUD, effective tunnel MTU, TCP MSS clamping** hay ứng dụng, thay vì tăng timeout vô điều kiện.
8. Thiết kế phép xác minh **chiều đi/chiều về, IPv4/IPv6, tải nhỏ/lớn, TCP/UDP, multi-path, TLS/HTTP/gRPC** và tiêu chí rollback.
9. Báo cáo rõ **evidence dương, evidence âm, điểm đặt capture, giới hạn đo và mức độ tự tin**, không gọi một phép ping thành công là «đã sửa mạng».

**Điều kiện PASS của lab:** (a) giao dịch nhỏ hoạt động; (b) một phép gửi TCP body lớn gặp triệu chứng stalled/retransmitted **khi router lab không chuyển ICMP needed về client**; (c) hai điểm capture và kernel socket state phù hợp cơ chế; (d) bỏ điều kiện chặn ICMP và dùng phiên mới/lab sạch thì body lớn hoàn tất; (e) giải thích được vì sao **MTU chỉ là một giả thuyết** khi không có các quan sát này.

## 2. Các khái niệm nền: MTU, PMTU, MSS và kích thước gói

### 2.1. MTU không phải HTTP body size

**MTU (Maximum Transmission Unit)** của một giao diện IP/Ethernet là kích thước tối đa của **IP packet** có thể chuyển qua giao diện đó trong cấu hình mạng thông thường; với Ethernet MTU 1500, con số 1500 **không bao gồm Ethernet MAC header/trailer** theo cách tính quen thuộc của hệ điều hành. VLAN tags, PPPoE, tunnel, ESP, VXLAN và các lớp khác có **overhead và semantics riêng**, vì vậy cần xác định đang nói **outer link MTU hay inner tunnel MTU**.

**Path MTU** từ source đến destination là MTU nhỏ nhất trong đường chuyển tiếp **theo hướng cụ thể** mà packet đi qua; khi nhiều tuyến/ECMP/load balancer, từng 5-tuple hoặc phiên có thể gặp PMTU khác. **Đường đi và đường trả về có thể có PMTU khác nhau**. PMTU không phải «MTU của NIC client» hay «MTU của router đầu tiên».

**TCP Maximum Segment Size (MSS)** chỉ giới hạn phần **TCP payload trong mỗi segment** mà peer sẵn sàng nhận; giá trị MSS được quảng bá trong TCP SYN option, không phải kích thước HTTP body. Một ứng dụng có thể gửi 5 MiB qua TCP: kernel chia thành nhiều TCP segments/IP packets. HTTP body 5 MiB **không** phải một IP packet 5 MiB.

### 2.2. Ví dụ tính nhanh IPv4/IPv6

Không có IP/TCP options, extension headers và encapsulation:

| Đường | IP header | TCP header | IPv4/IPv6 TCP MSS tối đa theo PMTU |
| --- | ---: | ---: | ---: |
| IPv4 PMTU 1500 | 20 B | 20 B | 1460 B |
| IPv4 PMTU 1400 | 20 B | 20 B | 1360 B |
| IPv4 PMTU 1280 | 20 B | 20 B | 1240 B |
| IPv6 PMTU 1500 | 40 B | 20 B | 1440 B |
| IPv6 PMTU 1400 | 40 B | 20 B | 1340 B |
| IPv6 PMTU 1280 | 40 B | 20 B | 1220 B |

Công thức ước lượng cơ bản:

\[
\mathrm{MSS}_{IPv4}\approx\mathrm{PMTU}-20_{\mathrm{IPv4}}-20_{\mathrm{TCP}}
\]

\[
\mathrm{MSS}_{IPv6}\approx\mathrm{PMTU}-40_{\mathrm{IPv6}}-20_{\mathrm{TCP}}
\]

Đây là **ước lượng không tính IP/TCP options, extension headers, các cơ chế offload và tunnel overhead**. TCP timestamps/SACK và độ dài header thực có thể thay đổi **bytes trên wire**; hệ điều hành phải bảo đảm packet cuối cùng không vượt effective PMTU. Giá trị `advmss` trong route, `mss` đang sử dụng và `pmtu` trong socket TCP có thể khác nhau tùy hai đầu, options và kernel.

### 2.3. IPv4 ping size cũng cần cộng header

Trên nhiều Linux với `ping -4 -M do -s N`, `-s` là **bytes ICMP Echo payload**, chưa gồm 8 byte ICMP header và 20 byte IPv4 header:

\[
\mathrm{IPv4\ Echo\ total}=N+8+20=N+28
\]

Với đường **PMTU 1400**, `-s 1372` tạo IPv4 datagram 1400 B (không IP options) và có thể qua; `-s 1373` tạo 1401 B, router có thể drop và phát IPv4 ICMP **Destination Unreachable: Fragmentation Needed** nếu DF set. Echo replies cũng phải đi về và có thể chịu PMTU chiều khác; ping thất bại **không một mình chứng minh outbound PMTU**.

Với IPv6 không extension headers, tổng IPv6 Echo datagram là \(N+8+40=N+48\), nhưng cú pháp/DF switch của `ping` khác theo OS/iputils; **IPv6 router không phân mảnh** gói đi qua. Không dùng Linux `ping -M do` như công thức portable cho mọi hệ điều hành; kiểm `ping -h`/`man ping` bản đang chạy.

## 3. PMTUD hoạt động và black hole hình thành thế nào?

### 3.1. IPv4 và cờ Don't Fragment

Trong IPv4, nếu packet lớn hơn egress MTU mà **DF=1**, router không phân mảnh packet đó; thông thường nó **loại gói và trả ICMP Destination Unreachable, Type 3 Code 4 (Fragmentation Needed and DF set)** về source, có thể kèm next-hop MTU. Source điều chỉnh kích thước gói của flow/route phù hợp và **gửi lại dữ liệu** ở packet nhỏ hơn. Nếu **DF=0**, IPv4 router có thể fragment packet theo quy tắc IPv4, nhưng fragmentation gây overhead, dễ mất fragment, bị nhiều policy/filter hạn chế và không phải phương án xử lý PMTUD black hole nên ép triển khai trong production.

**Black hole:** Router vẫn loại packet quá lớn nhưng ICMP cần thiết **không đến được source** hoặc source không xử lý được; sender tiếp tục retransmit packet lớn hoặc đợi hết timeout. Một số TCP stacks hỗ trợ **Packetization Layer PMTUD (PLPMTUD)/TCP MTU probing** và có thể tự giảm kích thước dù thiếu ICMP; vì vậy reproduction **có thể không treo vĩnh viễn** trên mọi kernel/config. Cần ghi kernel/sysctls và kết quả thật; đừng gọi lab thất bại nếu stack tự phục hồi.

### 3.2. IPv6 và Packet Too Big

IPv6 routers **không fragment forwarded packets**. Nếu packet vượt egress MTU, router bỏ packet và phát **ICMPv6 Packet Too Big, Type 2** cho nguồn; việc fragmentation nếu cần diễn ra tại source bằng IPv6 Fragment extension header. IPv6 yêu cầu đường có thể chuyển packet tối thiểu 1280 byte ở tầng IP, với các cơ chế/tunnel có thể cần xử lý đặc thù nếu link bên dưới nhỏ hơn.

Chặn vô điều kiện **ICMPv6** có thể phá PMTUD, Neighbor Discovery và các chức năng IPv6 khác. Không đưa lời khuyên «tắt ICMP cho an toàn»; bảo vệ ở đúng scope/rate, cho phép các loại ICMP thiết yếu theo chính sách.

### 3.3. Trình tự minh họa của một TCP POST qua router MTU thấp

~~~mermaid
sequenceDiagram
    participant C as Client (link MTU 1500)
    participant R as Router (egress MTU 1400)
    participant S as Server (link MTU 1500)
    C->>R: SYN (nhỏ, MSS quảng bá 1460)
    R->>S: SYN
    S-->>C: SYN-ACK (nhỏ)
    C->>R: POST header / DATA segment nhỏ
    R->>S: DATA nhỏ, server ACK
    C->>R: DATA IPv4 total ~1500, DF=1
    Note over R: Egress MTU 1400 → drop DATA
    R--xC: ICMP Frag Needed (nếu filter chặn)
    Note over C: Sender không biết PMTU mới
    C->>R: TCP retransmit segment lớn
    Note over C,S: HTTP upload treo, curl timeout
    Note over R,C: Bỏ filter ICMP (lab sạch)
    R-->>C: ICMP Frag Needed, MTU 1400
    C->>R: Retransmit chia thành IP packets <= 1400
    R->>S: DATA đi qua
    S-->>C: HTTP 200 sau khi đọc đủ body
~~~

Sơ đồ mô tả **logic**, không khẳng định kernel retransmit từng byte giống hệt trước đó; segment splitting, GSO/TSO và TCP PMTU probing có thể tạo trace thực khác. ICMP trên sơ đồ có thể do router generate khi packet egress quá lớn; khi router chỉ có một đường đi cho một loại source và bị filtering, có thể không nhìn thấy nó ở client.

### 3.4. «Gói lớn» có thể bị lọc theo vị trí, không theo ứng dụng

Nếu PMTU chiều **client→server** nhỏ: **upload/POST request body lớn** dễ bị ảnh hưởng. Nếu PMTU chiều **server→client** nhỏ: **download/response body lớn** dễ gặp lỗi. Khi VPN tunnel hoặc asymmetrical route chỉ tác động một chiều, cùng FQDN và TCP connection nhưng đọc hướng khác có thể cho kết quả trái ngược. Kiểm **source/destination của packet bị drop** chứ không chỉ kích thước tổng HTTP response.

## 4. Vì sao VPN, cloud overlay và tunnel tạo PMTU bất ngờ?

### 4.1. Inner packet phải vừa trong outer packet

~~~text
Application bytes
  └─ TCP header + IPv4/IPv6 inner header
      └─ Encapsulation (IPsec ESP + optional UDP NAT-T,
                        GRE, VXLAN, WireGuard, PPPoE, ...)
          └─ Outer IP packet trên đường underlay
              └─ Link MTU của underlay (có thể 1500)
~~~

Ví dụ **giả định đơn giản**: underlay có MTU 1500, một thiết kế tunnel thêm **80 B overhead thực trên outer IP packet** cho flow đó, thì giới hạn inner IP packet ước tính **1420 B**; với inner IPv4/TCP header tối thiểu 40 B, MSS cỡ **1380 B**. **80 B không phải con số mặc định của IPsec**: ESP mode, cipher/IV/tag/padding, outer IPv4/v6, UDP/4500, tunnel stacking và VLAN/encapsulation làm overhead thay đổi. Không cấu hình MSS bằng cách trừ một hằng số không kiểm chứng.

### 4.2. Bẫy MTU mặc định trên từng chặng

| Chặng | Ví dụ cần xác minh | Độ nguy hiểm của kết luận nhanh |
| --- | --- | --- |
| Laptop/VM NIC | `ip link` báo 1500 | Không chứng minh PMTU từ VM tới dịch vụ là 1500 |
| VPC/CNI overlay | VXLAN/Geneve/WireGuard overhead | Pod MTU có thể được CNI điều chỉnh; host/Pod pcap khác |
| VPN IPsec | ESP, NAT-T UDP/4500, fragmentation policy | IKE UP không chứng minh inner large data pass |
| Cloud load balancer | Frontend→backend là TCP connection khác | TCP MSS trên frontend không đại diện backend leg |
| Hybrid transit/TGW | Route/MTU/PMTUD support tùy attachment | Router trung gian có thể giảm PMTU hoặc chặn ICMP |
| Client IPv6 | ICMPv6 PTB/RA/ND | IPv4 pass không suy IPv6 pass |
| HTTP/2/gRPC | Một TCP connection mang nhiều streams | Stream timeout có thể do flow-control, không phải IP PMTU |

PMTU thường **phụ thuộc flow/path tại thời điểm thử**. Sau failover/ECMP hash, hai TCP connections tới cùng server có thể đi qua underlay/tunnel khác nhau; một phép `curl` từ gateway-local source không thay thế phép từ client LAN/VPN bị lỗi.

## 5. Thiết kế lab: ba network namespaces, hai links và một chặng MTU 1400

Để tạo được **PMTUD black hole thật sự**, không nên chỉ hạ MTU trên **chính client**: nếu client biết từ đầu egress MTU=1400, TCP có thể quảng bá/đặt MSS nhỏ và upload sẽ chạy tốt. Ta cần **hai endpoints tưởng link của mình là 1500**, nhưng router ở giữa có một **egress MTU 1400** và thông điệp báo giảm MTU bị chặn trên đường quay lại.

### 5.1. Topology

~~~mermaid
flowchart LR
    C["Namespace pmtu-c\ncv0: 192.0.2.10/30\nMTU 1500\ncurl HTTP client"] -->|"veth, MTU 1500"| R["Namespace pmtu-r\nrv0: 192.0.2.9/30, 1500\nIPv4 forward on\nrv1: 198.51.100.9/30, MTU 1400"]
    R -->|"veth, router egress MTU 1400"| S["Namespace pmtu-s\nsv0: 198.51.100.10/30\nMTU 1500\nPython HTTP server :8080"]
    R -. "ICMP Type 3 Code 4\nallowed = works\nblocked = black hole" .-> C
~~~

| Thành phần | IPv4 | Lớp/MTU | Vai trò |
| --- | --- | --- | --- |
| Client `pmtu-c` / `cv0` | `192.0.2.10/30` | veth 1500 | Phát HTTP GET/POST, SYN và DATA |
| Router `pmtu-r` / `rv0` | `192.0.2.9/30` | veth 1500 | Nhận packet từ client |
| Router `pmtu-r` / `rv1` | `198.51.100.9/30` | veth **1400** | Chặng giảm PMTU, nguồn phát ICMP Frag Needed |
| Server `pmtu-s` / `sv0` | `198.51.100.10/30` | veth 1500 | Nhận POST và ghi số byte đã đọc |

Router trong namespace có route connected tới cả hai /30; client đi `198.51.100.8/30` qua `192.0.2.9`, server trả về `192.0.2.8/30` qua `198.51.100.9`. **Không sử dụng default route ra Internet** trong lab. MTU của `sv0` có thể là 1500 trong khi đầu router `rv1` chỉ 1400; đây là một **mô hình lab có chủ ý**, không phải kiến trúc production nên triển khai.

### 5.2. Điều kiện trước khi chạy

- **Linux VM disposable**, ví dụ máy ảo lab độc lập được cấp phép; không chạy trên node Kubernetes, router/hypervisor production hoặc laptop đang dùng các network namespaces tên giống nhau.
- Quyền `sudo/root` và các binary `iproute2` (lệnh `ip`), `iptables` (có module/filter hỗ trợ), `python3` (stdlib HTTP server), `curl`, `tcpdump`; `ping`/`tracepath` hữu ích nếu có.
- Kernel hỗ trợ network namespace, veth, IPv4 forwarding và TCP; máy không có chính sách bảo mật chặn tạo namespace/veth riêng.
- Biết cách **dừng Python HTTP server**, xóa ba namespaces lab và rollback filter; không xóa resources khác. Dữ liệu đưa vào upload là **zero bytes** mô phỏng, không phải PII.
- Nên ghi `uname -r`, phiên bản `ip`, `iptables` (nft/legacy backend), `curl` và `sysctl net.ipv4.tcp_mtu_probing` để giải thích khác biệt kết quả; không tự sửa các sysctls toàn máy.

**Điều kiện dừng ngay:** Tên `pmtu-c`/`pmtu-r`/`pmtu-s` đã tồn tại, đang có dịch vụ/lưu lượng của người khác; không có quyền; hoặc phải áp rule vào namespace default/host. **Không chạy tiếp**, không xóa các namespace có trước. Chỉ các namespace **được tạo riêng cho phiên lab này** mới là đối tượng cleanup.

### 5.3. Bước lập biên bản trước khi thay đổi

~~~text
Run ID và Linux VM hostname:
Thời gian UTC/local timezone, kernel/iproute2/curl versions:
Namespace names sẽ tạo:
Expected topology/client→router→server và routes:
MTU expected của cv0, rv0, rv1, sv0:
ICMP Frag Needed policy sẽ chỉ áp trong pmtu-r:
Test transactions: GET nhỏ, POST 256 KiB, timeout 12s:
Kiểm capture drops / sysctl tcp_mtu_probing:
Owner và lệnh rollback/cleanup:
~~~

## 6. Tạo mạng lab biệt lập, kiểm tra hai chiều trước khi tái hiện

**Chỉ thực thi trên Linux VM lab vừa mô tả.** Lệnh dưới đây tạo interfaces, route và netns **mới**. Nó có chủ đích thay đổi trạng thái của **ba namespaces lab**, không được copy chạy trên host production. Chạy theo thứ tự trong shell của lab.

### 6.1. Tạo namespaces và hai cặp veth

~~~bash
# Chỉ trên VM lab sạch: xem trước để tránh đụng tên đã tồn tại.
ip netns list

sudo ip netns add pmtu-c
sudo ip netns add pmtu-r
sudo ip netns add pmtu-s

# Link client ↔ router
sudo ip link add cv0 type veth peer name rv0
sudo ip link set cv0 netns pmtu-c
sudo ip link set rv0 netns pmtu-r

# Link router ↔ server
sudo ip link add rv1 type veth peer name sv0
sudo ip link set rv1 netns pmtu-r
sudo ip link set sv0 netns pmtu-s
~~~

Sau mỗi nhóm lệnh, nếu có lỗi hãy **dừng** và xác minh state của chính các namespace do bạn vừa tạo; đừng chạy tiếp lệnh `ip netns del` trên những tên chưa chắc thuộc phiên lab. Mặc định interfaces vừa tạo có thể chưa UP.

### 6.2. Đặt địa chỉ, MTU và bật interfaces

~~~bash
# Client
sudo ip netns exec pmtu-c ip link set lo up
sudo ip netns exec pmtu-c ip addr add 192.0.2.10/30 dev cv0
sudo ip netns exec pmtu-c ip link set cv0 mtu 1500 up

# Router
sudo ip netns exec pmtu-r ip link set lo up
sudo ip netns exec pmtu-r ip addr add 192.0.2.9/30 dev rv0
sudo ip netns exec pmtu-r ip addr add 198.51.100.9/30 dev rv1
sudo ip netns exec pmtu-r ip link set rv0 mtu 1500 up
sudo ip netns exec pmtu-r ip link set rv1 mtu 1400 up

# Server
sudo ip netns exec pmtu-s ip link set lo up
sudo ip netns exec pmtu-s ip addr add 198.51.100.10/30 dev sv0
sudo ip netns exec pmtu-s ip link set sv0 mtu 1500 up
~~~

MTU `rv1=1400` là **chặng router egress cho chiều client→server**. Đây không phải mô phỏng overhead IPsec cụ thể, mà là mô phỏng *hậu quả* một chặng effective PMTU thấp hơn endpoints; ta sẽ dùng lại cách đọc evidence cho VPN thật.

### 6.3. Route hai chiều và chỉ bật forwarding trong router namespace

~~~bash
# Client đến subnet server qua next hop router.
sudo ip netns exec pmtu-c ip route add 198.51.100.8/30 via 192.0.2.9

# Server về subnet client qua next hop router.
sudo ip netns exec pmtu-s ip route add 192.0.2.8/30 via 198.51.100.9

# Chỉ bật IPv4 forwarding ở namespace lab pmtu-r.
sudo ip netns exec pmtu-r sysctl -w net.ipv4.ip_forward=1
~~~

Không chạy `sysctl -w net.ipv4.ip_forward=1` bên ngoài namespace router. Trong một số container/VM bị policy hạn chế, thao tác forwarding dù trong namespace cũng có thể bị từ chối; khi đó lab này không thực hiện được, không dùng host-global sysctl để «chữa».

### 6.4. Readback mạng lab trước phép test

~~~bash
sudo ip netns exec pmtu-c ip -br addr
sudo ip netns exec pmtu-r ip -br addr
sudo ip netns exec pmtu-s ip -br addr

sudo ip netns exec pmtu-r ip -d link show rv1
sudo ip netns exec pmtu-c ip -4 route get 198.51.100.10
sudo ip netns exec pmtu-s ip -4 route get 192.0.2.10

# Kiểm khả năng tự dò PMTU của client stack, chỉ đọc:
sudo ip netns exec pmtu-c sysctl net.ipv4.tcp_mtu_probing
~~~

Kỳ vọng router egress `rv1 mtu 1400`, client source `192.0.2.10`, server destination `198.51.100.10`, forwarding route có next hop đúng. Nếu route lookup đi qua interface sai, không tiếp tục test MTU: đó là **routing setup error**, không phải bằng chứng PMTU black hole.

### 6.5. Test ping nhỏ và biết giới hạn

~~~bash
# Hai gói ping nhỏ, không flood; trong namespace client:
sudo ip netns exec pmtu-c ping -4 -c 2 -W 2 198.51.100.10

# Server ping ngược về client:
sudo ip netns exec pmtu-s ping -4 -c 2 -W 2 192.0.2.10
~~~

Ping nhỏ thành công chỉ chứng minh **IPv4 forwarding + ICMP Echo** hoạt động từ source trong lab. Nó không xác nhận POST body lớn, TCP/8080, TLS hay PMTUD. Cũng không nên chạy **DF ping vượt MTU trong giai đoạn blackhole test trước khi thu baseline**, vì thông điệp ICMP PTB được phép trước đó có thể cập nhật PMTU cache ở client và khiến lần tái hiện sau không còn cùng trạng thái.

## 7. Chạy HTTP server lab và xác minh tải nhỏ

### 7.1. Server Python chuẩn, không ghi body ra file

Trên **một terminal riêng của VM lab**, chạy HTTP server trong namespace `pmtu-s`. Mẫu server dùng Python stdlib, chỉ nhận tối đa **1 MiB** dữ liệu giả lập và chỉ gửi lại số bytes đã đọc; không lưu payload, không dùng TLS và **không dành cho production/public Internet**.

~~~bash
sudo ip netns exec pmtu-s python3 -u - <<'PY'
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"ok\n"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 <= length <= 1024 * 1024:
            self.send_error(413, "Lab body limit")
            return
        self.connection.settimeout(15)
        remaining = length
        while remaining:
            chunk = self.rfile.read(min(65536, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
        received = length - remaining
        body = f"received={received}\n".encode()
        self.send_response(200 if remaining == 0 else 400)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

ThreadingHTTPServer(("198.51.100.10", 8080), Handler).serve_forever()
PY
~~~

**Điều kiện tool:** Python `ThreadingHTTPServer` có từ các Python 3 hiện đại; nếu không có, cần dùng môi trường lab tương thích, **không cài/đổi Python production**. Server dùng thread-per-connection để một POST bị kẹt không khóa toàn bộ các phép thử GET; các POST quá hạn có thể còn chạy thêm tối đa timeout đọc và log lỗi benign sau khi client đóng. Dừng server bằng **Ctrl+C ở chính terminal này** trước khi xóa namespaces.

### 7.2. GET nhỏ là đối chứng, không phải kết luận PMTU

Ở **terminal thứ hai**:

~~~bash
sudo ip netns exec pmtu-c curl --http1.1 -sS -v \
  --connect-timeout 3 --max-time 5 \
  http://198.51.100.10:8080/health
~~~

Kỳ vọng TCP kết nối và HTTP/200 trả `ok`. Nếu thất bại, kiểm server đang LISTEN và route:

~~~bash
sudo ip netns exec pmtu-s ss -lnt
sudo ip netns exec pmtu-r ip -4 route show
sudo ip netns exec pmtu-c ip -4 route get 198.51.100.10
~~~

Đừng gán cho PMTU nếu **GET nhỏ còn không chạy**; trước hết phải phân biệt lỗi setup server/route/firewall. `-v` chỉ dùng trên traffic lab không có token/PII, trong production cần che thông tin nhạy cảm.

### 7.3. POST nhỏ để kiểm riêng chiều upload

~~~bash
printf 'hello' | sudo ip netns exec pmtu-c \
  curl --http1.1 -sS --connect-timeout 3 --max-time 5 \
  -H 'Expect:' --data-binary @- \
  http://198.51.100.10:8080/upload
~~~

Kỳ vọng `received=5`. Khi này HTTP request đi **client→router→server**, server đọc body nhỏ và phản hồi nhỏ, tạo đối chứng **cùng method/port/handler** với POST lớn. Vẫn chưa chứng minh đường truyền các TCP segments kích thước tối đa.

## 8. Tái hiện black hole: chỉ chặn ICMP báo PMTU trong router lab

**Điểm an toàn đặc biệt:** Phần này **thay firewall trong namespace `pmtu-r`**; chỉ làm trong **VM lab được phép** sau khi đã tạo namespace mới, xác nhận không có resource/người dùng khác trong đó. Không áp một rule `iptables` tương tự vào `OUTPUT` của **host**, firewall production, container nền tảng hoặc VPN gateway thật. Không chặn mọi ICMP; chỉ type cần cho cơ chế thử.

### 8.1. Tại sao không chặn TCP trực tiếp?

Nếu chủ động drop TCP/8080, cả SYN hoặc GET nhỏ cũng có thể lỗi và ta chỉ chứng minh firewall chặn dịch vụ. Thử nghiệm PMTU cần **SYN/GET/POST nhỏ vẫn qua**, packet lớn DF=1 bị router drop **do vượt egress MTU**, còn thông báo giúp source sửa kích thước bị chặn. Vì vậy filter được đặt lên **ICMP IPv4 Type 3 Code 4 do router lab phát ra**.

### 8.2. Chèn filter có kiểm soát

~~~bash
# CHỈ trong namespace router của VM lab.
# Chặn ICMP Fragmentation Needed do router phát cho sender:
sudo ip netns exec pmtu-r iptables -I OUTPUT 1 \
  -p icmp --icmp-type fragmentation-needed -j DROP

# Chỉ đọc counters của rule vừa thêm:
sudo ip netns exec pmtu-r iptables -vnL OUTPUT
~~~

Với iptables phiên bản/nft compatibility thông thường, `fragmentation-needed` tương ứng ICMP IPv4 **Destination Unreachable Type 3 Code 4**. Trên một số image tối giản có thể **không có iptables** hoặc backend/policy không cho rule hoạt động: **dừng, ghi BLOCKER lab-tool**, không thay bằng host firewall. Nếu counter không tăng trong thử nghiệm lớn, kiểm packet path/DF/outgoing MTU và rule match trước khi gọi black hole thành công.

Để giữ kết quả có thể giải thích, **không chạy DF ping lớn hoặc tracepath trước POST đầu tiên trong trạng thái chặn ICMP**. Chúng có thể thay đổi PMTU cache hoặc tạo thông điệp/diagnostics gây nhiễu; xem bước 10 sau.

### 8.3. Chạy đối chứng GET/POST nhỏ khi rule đã có

~~~bash
# Client namespace, sau khi chặn chỉ ICMP Frag Needed:
sudo ip netns exec pmtu-c curl --http1.1 -sS \
  --connect-timeout 3 --max-time 5 \
  http://198.51.100.10:8080/health

printf 'hello' | sudo ip netns exec pmtu-c \
  curl --http1.1 -sS --connect-timeout 3 --max-time 5 \
  -H 'Expect:' --data-binary @- \
  http://198.51.100.10:8080/upload
~~~

Kỳ vọng các giao dịch nhỏ **vẫn thành công**. Nếu chỉ vì chèn rule mà GET nhỏ cũng lỗi, đây không còn là mô hình PMTU black hole thuần túy; kiểm rule, listener, route, namespace và firewall chứ đừng tiếp tục suy luận. Không được «sửa» lab bằng cách mở firewall host rộng hơn.

### 8.4. Thực hiện upload lớn có giới hạn

Thử POST **256 KiB dữ liệu zero** trong **cùng namespace client**; không gửi ra Internet và không dùng dữ liệu thật:

~~~bash
# /dev/zero chỉ tạo payload giả định; server giới hạn <= 1 MiB.
head -c 262144 /dev/zero | sudo ip netns exec pmtu-c \
  curl --http1.1 -sS -v \
    --connect-timeout 3 --max-time 12 \
    -H 'Expect:' --data-binary @- \
    -w '\nHTTP=%{http_code} uploaded=%{size_upload} total=%{time_total}s\n' \
    http://198.51.100.10:8080/upload
~~~

**Kỳ vọng trên kernel phổ biến với TCP PMTU probing không cứu được phiên:** SYN và dữ liệu ban đầu đi qua, nhưng khi TCP gửi IP datagram lớn hơn **1400 B** với DF=1, router drop và không trả được ICMP Frag Needed; client retransmit hoặc backoff, không nhận HTTP/200 hoàn chỉnh trong **12 giây**. `curl` có thể báo timeout (HTTP code `000`); con số `size_upload` do curl báo **không chứng minh server đã nhận đủ bytes** vì userspace write có thể queue tới kernel.

**Đây không phải kết quả được bảo đảm trên mọi Linux.** Nếu `tcp_mtu_probing`/PLPMTUD bật hoặc transport tự giảm segment, upload có thể phục hồi dù ICMP bị chặn. Nếu `curl` không sinh segment đủ lớn, có thể không kích hoạt MTU thấp. Ghi `ss -tin`/pcap và kernel config; không ép thay đổi global `net.ipv4.tcp_mtu_probing` trên host để làm «lab phải thất bại». Thử trên **namespace/lab sạch**, đúng traffic size và kiểm evidence.

### 8.5. Những bằng chứng cần thấy cùng lúc

| Nơi quan sát | Khi black hole thực sự xảy ra | Phân biệt với giả thuyết khác |
| --- | --- | --- |
| Client `cv0` | TCP SYN/SYN-ACK OK; phát DATA IPv4 total ~1500 với DF; retransmission/ACK không tiến triển | Không phải DNS/TCP connect timeout |
| Router `rv0` (incoming) | DATA quá egress MTU **đến được router** | Loại trừ mất packet từ client tới router |
| Router `rv1` (outgoing) | Không thấy DATA oversize đi tiếp; GET nhỏ vẫn qua | Xác định điểm gói không tiến triển |
| Router filter | ICMP Frag Needed drop counter **tăng** nếu rule match | Cơ chế thông điệp PMTUD bị chặn được quan sát |
| Server `sv0` | Không thấy đủ DATA cần để hoàn thành POST lớn | Server chưa thể xử lý body hoàn chỉnh |
| HTTP result | GET/POST nhỏ pass; POST lớn timeout | Size-dependent, chưa đủ một mình xác nhận PMTU |

Nếu tất cả TCP data bị mất ngay từ đầu, xem **route/firewall/veth state**. Nếu server đã nhận đủ 256 KiB mà vẫn không trả 200, đó có thể là **HTTP server/application issue** chứ không phải mạng drop large DATA.

## 9. Thu bằng chứng hai đầu và router trong các terminal riêng

### 9.1. Điểm capture, chuỗi thời gian và chuẩn chứng cứ

Vì client, router và server ở ba namespaces **cùng một VM**, timestamp packet captures dùng cùng kernel clock source nhưng vẫn có overhead và vị trí hook khác nhau. Khi áp vào hệ thống nhiều host, phải kiểm **NTP/clock skew, capture hardware/software timestamps và timezone** trước khi trừ thời gian giữa máy.

**Tạo tối đa hai capture đồng thời nếu tài nguyên lab hạn chế**; lặp lại trên một **flow mới, cùng điều kiện** khi chuyển interface để quan sát. Lưu `capture start/stop`, **BPF, interface, drop counters**, và nếu muốn ghép kết nối, dùng **original 5-tuple/TCP ISN/Seq/Ack/timestamps**; không ghép chỉ theo `tcp.stream` index giữa hai file pcap.

### 9.2. Terminal A: client-side TCP và ICMP

~~~bash
# Khi được phép trong VM lab, dừng bằng Ctrl+C sau phép thử:
sudo ip netns exec pmtu-c tcpdump -ni cv0 -vv \
  -s 160 -c 160 \
  'tcp port 8080 or icmp'
~~~

Quan sát **SYN, SYN-ACK, ACK, DATA length, IPv4 DF, ICMP type/code, retransmitted sequence**. Không phải mọi capture tool hiển thị `tcp.analysis.retransmission` giống Wireshark: tcpdump thường in Seq/Ack/time, bạn phải phân tích từ các packets. `-s 160` không lấy toàn bộ payload, giảm khối lượng nhưng vẫn có IP/port metadata; không công khai pcap chứa traffic thật.

### 9.3. Terminal B: router ingress và egress

~~~bash
# Router nhận trên rv0 từ client:
sudo ip netns exec pmtu-r tcpdump -ni rv0 -vv \
  -s 160 -c 160 \
  'tcp port 8080 or icmp'

# Ở phép thử khác hoặc terminal khác, xem outgoing egress rv1:
sudo ip netns exec pmtu-r tcpdump -ni rv1 -vv \
  -s 160 -c 160 \
  'tcp port 8080 or icmp'
~~~

Trên `rv0` có thể thấy DATA lớn **đi vào**, trên `rv1` không thấy packet đó chuyển tiếp vì MTU 1400. ICMP bị chặn ở OUTPUT nên có thể **không xuất hiện ở capture interface** mặc dù router đã cố sinh ICMP; vì thế **filter hit/drop counters** là bằng chứng bổ sung. Không tự đọc «không thấy trên rv1» là chứng minh bị drop nếu capture BPF/time window không trùng hoặc không biết route.

### 9.4. Terminal C: server và socket queue

~~~bash
# Một terminal riêng trong VM lab, khi chạy POST:
sudo ip netns exec pmtu-s tcpdump -ni sv0 -vv \
  -s 160 -c 120 \
  'tcp port 8080 or icmp'

# Đọc socket internals trên client/server:
sudo ip netns exec pmtu-c ss -tin
sudo ip netns exec pmtu-s ss -tin
~~~

Khi client đang retransmit segments chưa ACK, `ss -tin` có thể cho thấy `retrans`, `rto`, `mss`, `pmtu`, `unacked` tùy iproute2/kernel. **Không tìm một trường bắt buộc** có ở mọi phiên bản. Nếu server có `Recv-Q` cao và quảng bá **TCP Zero Window**, cần xem application reader/CPU/HTTP parser, đó là cơ chế khác so với router drop vì DF+PMTU.

### 9.5. Đọc counters của rule sau phép thử

~~~bash
sudo ip netns exec pmtu-r iptables -vnL OUTPUT
sudo ip netns exec pmtu-r ip -d link show rv1
sudo ip netns exec pmtu-r ip -4 route get 198.51.100.10
~~~

Kỳ vọng rule `icmp ... fragmentation-needed DROP` có **packet counter > 0** nếu router thực sự tạo thông điệp ICMP bị filter trong phép thử. Không dùng một counter tích lũy từ nhiều runs để gắn từng packet một mà không có time window/counter delta. Nếu không thấy counter tăng, xem MTU/route/DF/iptables backend trước khi kết luận.

### 9.6. Ví dụ timeline suy luận

~~~text
00.000  Client → Server: SYN, MSS 1460
00.003  Server → Client: SYN-ACK, MSS 1460
00.010  Client → Server: POST headers, small payload
00.014  Server ACKs small payload
00.020  Client cv0 → router rv0: IPv4 DATA length ~1500, DF
00.020  Router rv1 MTU=1400: drops oversized DF packet
00.021  Router OUTPUT ICMP Frag Needed: dropped by lab filter
01.020  Client retransmits unACKed DATA (illustrative RTO)
03.020  Client retransmits again / backs off
12.000  curl total-time timeout; no HTTP 200 body
~~~

Các thời gian là **minh họa**, không phải RTO chuẩn hoặc sequence bắt buộc của Linux; TCP delayed ACK, segmentation/offload, cwnd, curl buffering, OS scheduling và PLPMTUD có thể làm trace khác. Hãy dùng **pcap thực trong lab** để viết timeline của chính bạn; không chép ví dụ thành output đo thật.

## 10. Phục hồi lab: bỏ ICMP filter và chứng minh PMTUD điều chỉnh thành công

### 10.1. Chỉ xóa đúng filter đã thêm

~~~bash
# CHỈ trong namespace pmtu-r đã tạo, xóa đúng điều kiện rule:
sudo ip netns exec pmtu-r iptables -D OUTPUT \
  -p icmp --icmp-type fragmentation-needed -j DROP

# Readback rule list:
sudo ip netns exec pmtu-r iptables -vnL OUTPUT
~~~

**Không chạy `iptables -F`, xóa chains hoặc thay policy mặc định** để thử. Nếu rule chưa từng được chèn hoặc namespace không phải của lab, dừng và kiểm trạng thái. Trên VM lab clean đây là bước loại bỏ nguyên nhân blackhole được cố ý tạo; trên production, việc **cho phép các thông điệp PMTUD cần thiết** chỉ được thực hiện theo thiết kế firewall, source/destination/rate phù hợp và change approval.

### 10.2. Tái thử upload lớn bằng TCP connection mới

~~~bash
head -c 262144 /dev/zero | sudo ip netns exec pmtu-c \
  curl --http1.1 -sS -v \
    --connect-timeout 3 --max-time 15 \
    -H 'Expect:' --data-binary @- \
    -w '\nHTTP=%{http_code} uploaded=%{size_upload} total=%{time_total}s\n' \
    http://198.51.100.10:8080/upload
~~~

**Kỳ vọng:** Router thấy oversized DF packet, **phát ICMP Type3/Code4** về client (không bị filter), TCP source cập nhật PMTU/MSS theo stack và retransmit với IP packets phù hợp. Server nhận đủ **262144 bytes**, trả `HTTP 200` và response body `received=262144`. Với vài TCP stacks, sender đã lưu PMTU route cache hoặc MTU probing tự giảm trước đó; để so đúng **bad vs good**, thử bằng **namespace lab mới/tái tạo có kiểm soát** nếu cần, hoặc ghi sự khác biệt cache/probing thay vì giả định các runs hoàn toàn độc lập.

### 10.3. Đọc ICMP và sự thay đổi TCP segment size

~~~bash
# Router side/client side, capture trong lúc upload mới:
sudo ip netns exec pmtu-c tcpdump -ni cv0 -vv \
  -s 160 -c 200 \
  'icmp or tcp port 8080'

# Khi phiên POST đang chạy, có thể xem:
sudo ip netns exec pmtu-c ss -tin
~~~

Khi ICMP đi tới client và được stack chấp nhận, trong pcap có thể thấy thông báo **Frag Needed + next-hop MTU 1400**, sau đó TCP data packets **nhỏ hơn**. `ss` có thể ghi `pmtu:1400` và MSS giảm; tên trường/giá trị phụ thuộc stack. Một vài retransmissions vẫn có thể xảy ra **trước khi nguồn thích nghi**; số lần retransmission không nhất thiết bằng 0 khi PMTUD hoạt động đúng.

### 10.4. Kiểm không bị «phục hồi giả»

Không dừng tại `HTTP=200` một lần. Xem:

1. Server thật sự báo **`received=262144`**, không chỉ client đã gửi lên kernel.
2. Một giao dịch nhỏ vẫn thành công; response/correctness không hỏng khi thay packet size.
3. ICMP được phép qua **đúng path**, không phải client chuyển route khác hoặc tăng MSS ngẫu nhiên.
4. TCP connection mới cùng flow/source và một phiên mới khác vẫn hoạt động, ghi retry/timeout.
5. Không có filter lab ngoài ý muốn; packet loss/CPU/conntrack ở VM lab không phải nguyên nhân gây kết quả.

Nếu PUT/POST lớn vẫn lỗi **sau khi bỏ filter**, không kết luận «PMTU vô tội» ngay: kiểm ICMP có thực tới client, router có generate, hệ điều hành có xử lý MTU, route cache, HTTP server read timeout, `tcp_mtu_probing`, policy khác và **đúng chiều packet bị drop**.

## 11. Đo PMTU và TCP MSS bằng ping, tracepath, route và Wireshark

**Thứ tự quan trọng:** Sau khi đã hoàn thành reproduction bad/good, mới thử **DF ping lớn** và `tracepath`; các công cụ này có thể làm **PMTU route cache** thay đổi, khiến lần POST kế tiếp không còn cùng điều kiện ban đầu. Nếu cần phép so sánh sạch, xóa và tạo lại **chỉ ba namespaces lab** sau khi dừng process và theo đúng checklist cleanup ở cuối bài.

### 11.1. IPv4 ping với DF và hai kích thước liền nhau

~~~bash
# Trong client namespace của VM lab, chỉ một vài probes:
sudo ip netns exec pmtu-c ping -4 -M do -c 2 -W 2 \
  -s 1372 198.51.100.10

sudo ip netns exec pmtu-c ping -4 -M do -c 2 -W 2 \
  -s 1373 198.51.100.10
~~~

Đường client→server có **router egress MTU 1400**. Khi không IP options:

\[
1372_{\mathrm{ICMP\ payload}}+8_{\mathrm{ICMP}}+20_{\mathrm{IPv4}}=1400
\]

\[
1373+8+20=1401>1400
\]

**Kết quả hợp lý:** `-s 1372` có thể nhận Echo reply; `-s 1373` có thể tạo phản hồi ICMP Frag Needed nếu PTB được phép, hoặc kernel trả lỗi local kiểu `message too long, mtu=1400` khi PMTU đã được cache. Nếu PTB bị chặn và source không biết PMTU, probe lớn có thể timeout. **Không đủ để kết luận toàn bộ lỗi là PMTU** khi ICMP Echo/Reply bị ACL chặn, route reverse lỗi, source thay đổi, IPv4 options hoặc ping implementation khác nhau.

### 11.2. Vì sao `ping -s 1400` không có nghĩa «IP packet 1400»?

Trên Linux iputils thông dụng, tham số `-s` là **ICMP data size**, không gồm IP/ICMP headers; nếu `-s 1400`, IPv4 packet khoảng **1428 B**. Một số phép thử truyền miệng «ping 1400 chạy» đã **không rõ 1400 là data, datagram hay Ethernet frame**. Luôn ghi **packet total length từ capture**, IP family và headers trong biên bản; không đổi MTU dựa vào một con số chưa định nghĩa.

### 11.3. Tracepath: hữu ích nhưng không chứng minh mọi TCP payload

~~~bash
# Nếu package tracepath có trong VM lab:
sudo ip netns exec pmtu-c tracepath -n 198.51.100.10

# Route cache/route selection từ đúng client:
sudo ip netns exec pmtu-c ip -4 route get 198.51.100.10
~~~

`tracepath` dùng cơ chế probe/ICMP để ước lượng path MTU, có thể báo **pmtu 1400** tại một hop; nhưng output/flags thay theo bản iputils và firewall. Nó có thể thiếu kết quả vì ICMP không được trả về hoặc probe đi qua path khác so với TCP/8080. Hãy xem đây là **bằng chứng bổ sung** chứ không phải phép đo duy nhất; kết hợp packet capture và flow/path identity.

### 11.4. Đọc MSS ở SYN và MSS thực sau khi có ICMP

~~~text
TCP SYN from client:
  MSS option = 1460  (endpoint interface ~1500 IPv4)

Router path:
  egress MTU = 1400

After ICMP Frag Needed reaches client:
  effective path MTU may be 1400
  TCP segment payload should become small enough
  to fit emitted IP packets within that PMTU
~~~

MSS option trong SYN là **giá trị peer quảng bá cho phía gửi tới nó**; sự thích nghi PMTU giữa đường không nhất thiết làm **MSS option đã gửi trong SYN thay đổi**. Đừng chỉ nhìn SYN MSS=1460 rồi kết luận dữ liệu thực vẫn luôn 1460. Xem **IP total length của DATA segments sau PTB**, TCP `ss -tin` metrics và retransmission/ACK progression.

### 11.5. Wireshark và TShark: filters theo chứng cứ

Ví dụ Wireshark **display filters**:

~~~text
ip.addr == 192.0.2.10 && tcp.port == 8080
ip.addr == 198.51.100.10 && tcp.port == 8080
tcp.flags.syn == 1
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.zero_window
icmp.type == 3 && icmp.code == 4
ip.flags.df == 1
ip.len > 1400
~~~

Filter `ip.len > 1400` trong pcap phía **client host** có thể thấy packet trước TSO/GSO; ở router ingress cũng có thể khác wire framing tùy offload. Không kết luận chỉ từ một packet to trên host; cần **router egress MTU + dropped DF behavior/ICMP + Seq/ACK**. `tcp.analysis.retransmission` là phân loại của Wireshark, có thể false positive khi pcap thiếu segment hoặc out-of-order. IPv6 dùng `icmpv6.type == 2` trong Wireshark cho Packet Too Big; syntax thực có thể khác version/dissector.

### 11.6. Kiểm PMTU cache và flow-specific behavior

Trên Linux, `ip route get` đôi khi hiển thị route cache/PMTU-related metrics, nhưng cách route cache được quản lý thay đổi theo kernel; **không mặc định** luôn xuất hiện `mtu 1400` sau PTB. `ss -tin` khi đang có flow TCP cung cấp góc nhìn gần connection hơn. PLPMTUD/TCP MTU probing có thể tự giảm segment nếu nhận thấy retransmits; việc này có thể làm **một upload lớn chậm nhưng cuối cùng hoàn tất** trong khi ICMP vẫn bị chặn. Theo dõi **latency, retransmission count, mss/pmtu và MTU probing state**, không giới hạn «pass/fail sau 12 giây».

## 12. Khác biệt IPv4/IPv6: ICMPv6 không phải loại packet tùy chọn

### 12.1. Bảng đối chiếu

| Thuộc tính | IPv4 | IPv6 |
| --- | --- | --- |
| Router fragmentation | Có thể với DF=0 | **Router không fragment forwarded packets** |
| Packet lớn hơn egress MTU | DF=1: drop, thông thường trả ICMP Type 3 Code 4 | Drop, thông thường trả ICMPv6 **Packet Too Big Type 2** |
| Source xử lý | Giảm PMTU/packet size; có thể PLPMTUD | Giảm PMTU/packet size; source fragmentation nếu cần |
| Minimum IPv6 link MTU | Không áp như IPv6 | IPv6 link MTU ít nhất **1280** ở tầng IPv6 theo cơ chế chuẩn |
| Dễ bị chặn sai | Chặn toàn ICMPv4 cần cho PMTUD | Chặn toàn ICMPv6 còn phá ND/RA và PMTUD |
| Ping sizing không options | `N + 28` (20 IPv4 + 8 ICMPv4) | `N + 48` (40 IPv6 + 8 ICMPv6) |
| Sửa phòng thủ | Policy cho ICMP cần thiết, PMTU/PLPMTUD/tunnel | Policy cho ICMPv6 PTB/ND cần thiết, PMTU/PLPMTUD/tunnel |

IPv6 có thể sử dụng **Extension Headers** và outer IPv6 tunnel; vì thế phép trừ `N+48` chỉ là trường hợp Echo không extension headers, không phải hằng số cho mọi IPv6 packet. IPv6 Fragment header do **source** sinh khi cần, và một số middleboxes hạn chế fragments; không lấy fragmentation làm mặc định chữa mọi blackhole.

### 12.2. Một tình huống chỉ IPv6 lỗi

~~~text
Client DNS A:    api.example.test → 203.0.113.20
Client DNS AAAA: api.example.test → 2001:db8:100::20

curl -4 ... → HTTP/200 with large response
curl -6 ... → TCP/TLS small success, large response stalled
Underlay v6 path egress MTU 1280, ICMPv6 PTB filtered
~~~

Đây là tình huống **giả định**. Nếu app sử dụng Happy Eyeballs, client có thể fallback IPv4 và chỉ biểu hiện **latency trước fallback**, làm dashboard backend gần như không thấy lỗi. Cần ghi địa chỉ **actual selected IP family**, request sizes, client→LB/ backend paths và ICMPv6 status. Không «sửa» bằng cách xóa toàn bộ AAAA record nếu không đánh giá IPv6 clients/policy/availability và chưa có approval.

### 12.3. Lệnh quan sát IPv6 trên hệ thống được phép

~~~bash
# Đọc-only, thay FQDN/IP theo môi trường đã được cấp quyền:
ip -6 route get 2001:db8:100::20
ping -6 -c 2 2001:db8:100::20

# Trong capture đúng interface, chỉ lấy traffic cần thiết:
sudo tcpdump -ni eth0 -s 160 -c 120 \
  'icmp6 or tcp port 443'
~~~

Không dùng `ping -M do` như cờ DF portable cho IPv6: **IPv6 forwarded routers vốn không fragment**, options ping và kernel behavior tùy OS. Nếu muốn phát một IPv6 Echo packet với payload cụ thể, kiểm lại `ping` version/`-s` và packet total length, tránh suy PMTU từ việc timeout duy nhất.

## 13. Phân biệt PMTU black hole với TCP Zero Window, firewall và ứng dụng

**Ba hiện tượng gây treo data khác nhau:**

1. **PMTU black hole:** Sender phát packet quá lớn, router trung gian drop, feedback PTB không tới source; **cùng TCP sequence chưa được ACK**, retransmission hoặc sender fallback.
2. **TCP receiver zero window:** Receiver **quảng bá window=0**, sender bị flow-control nên ngừng gửi thêm theo protocol; có thể gửi window probes. Vấn đề thường là receiver buffer không còn dung lượng/ứng dụng chậm đọc, **không nhất thiết có packet bị mất trên đường**.
3. **Application/backend stall:** TCP data đã được ACK và application có thể đã đọc vào userspace, nhưng HTTP handler/DB/GC/event loop bị chặn; TCP cửa sổ/Recv-Q có thể bình thường.

### 13.1. Bảng phân biệt bằng chứng

| Triệu chứng | PMTU black hole | TCP Zero Window | App/backend chậm |
| --- | --- | --- | --- |
| TCP handshake | Thường pass | Thường pass | Thường pass |
| DATA packet lớn | Drop ở bottleneck MTU | Có thể chưa được sender phát vì window 0 | Có thể được nhận đầy đủ |
| ICMP Frag Needed/PTB | Có thể được tạo, nhưng mất/bị chặn | Không phải tín hiệu đặc trưng | Không nhất thiết liên quan |
| TCP Seq/ACK | Một số DATA seq không được ACK | Receiver chủ động quảng bá window nhỏ/0 | Có thể ACK bình thường |
| `Recv-Q` server | Không nhất thiết tăng; server không nhận lost DATA | Có thể tăng, nhưng cần đúng socket và thời điểm | Có thể 0 nếu bytes đã vào userspace |
| TCP retransmissions | Thường tăng với segment oversize | Sender có thể gửi probes chứ không là loss thường | Có thể ít/không có |
| Small vs large request | Phụ thuộc size/route | Phụ thuộc backlog/time/rate | Phụ thuộc handler/body processing |
| Thử giảm segment size | Có thể cải thiện | Không giải quyết reader không đọc | Không tự sửa DB/GC |

**ACK không đồng nghĩa handler đã xử lý request.** TCP ACK phản ánh **kernel TCP nhận bytes** theo semantics giao thức. Nếu server đã ACK toàn bộ DATA nhưng response chưa có, ưu tiên TLS/HTTP/parser/DB/queue trước khi quy gói bị mất vì MTU.

### 13.2. Firewall/NACL khác nhau ở pattern

- Rule **drop TCP service port**: có thể làm SYN không hoàn thành ngay, kể cả request nhỏ.
- Rule **drop ICMP Type3/Code4 hoặc ICMPv6 PTB**: TCP SYN và small payload có thể pass, large data gặp blackhole.
- Rule **stateless NACL chiều về**: server có thể gửi SYN-ACK tới client ephemeral port nhưng ACL chặn; **TCP handshake chưa hoàn tất** ở client, khác lab khi handshake pass.
- IDS/WAF/HTTP body limit: có thể trả **HTTP 413/403/RST** trên large uploads; pcap/app logs khác retransmission của oversize IPv4 DF packet.
- Per-interface MTU mismatch vật lý/virtual: một chặng có thể drop frame ngay trước IP forwarding mà **không tạo Frag Needed**, tạo triệu chứng tương tự nhưng root mechanics khác. Cần biết L2 vs L3 point of loss.

### 13.3. TLS, HTTP/2, gRPC và proxy có thể thay kích thước/đường

TLS record size không đồng nhất với IP packet size. HTTP/2 DATA frames có flow-control riêng, nhiều gRPC streams dùng chung TCP connection. Proxy có thể terminate TLS ở frontend rồi mở **TCP connection mới** tới Java backend, khác MSS/PMTU. Nếu client POST body qua TLS nhỏ thành công nhưng lớn lỗi, cần đo:

- Đúng **chặng TCP client→LB hay LB→backend**, source/dest tuple sau NAT/proxy.
- `ClientHello`/TLS handshake có thực hoàn tất không, hay failure trước data.
- HTTP/2 WINDOW_UPDATE và gRPC consumer demand nếu TCP receive window không zero.
- Backend `ss -tin`/Recv-Q, app thread dump/GC logs nếu packet **đã đến kernel**.
- IPv4/IPv6 và path ECMP cho flow đang lỗi.

Không giải mã TLS production chỉ để xem payload nếu không có quyền/chính sách; có thể dùng request IDs, packet lengths/Seq/Ack và app logs.

### 13.4. Mẫu logic khoanh vùng theo chặng

~~~text
Client gửi DATA seq X:Y?
  No  → client app/proxy/body/read flow-control, chưa quy MTU
  Yes → Router trước bottleneck thấy DATA?
          No  → source→router routing/firewall/capture gap
          Yes → Router sau bottleneck thấy DATA?
                   Yes → check server ACK/application
                   No  → check DF + MTU + ICMP PTB route/filter
                           PTB tới source?
                            No → PMTUD black hole hypothesis strong
                            Yes → sender ignores PTB? route cache?
                                   offload/stack policy? PLPMTUD?
~~~

Nếu chỉ có **một capture** ở một điểm, có thể chưa phân biệt được drop thật với **capture BPF sai, NAT đổi IP, offload, mirror drops hoặc lệch thời gian**. Một kết luận root cause cần gắn **điểm đo và giới hạn**.

## 14. Cây quyết định điều tra sự cố «gói nhỏ chạy, dữ liệu lớn treo»

~~~mermaid
flowchart TD
    A["Small request pass,\nlarge transfer stalled"] --> B["Xác nhận source, đích, DNS A/AAAA,\nprotocol và cả hướng DATA"]
    B --> C{"TCP handshake / TLS\nđã hoàn tất?"}
    C -- "Không" --> D["Điều tra DNS, route,\nSYN, firewall, TLS trước"]
    C -- "Có" --> E{"DATA lớn đã được sender\nphát vào kernel/network?"}
    E -- "Không" --> F["Client/app/proxy buffering,\nHTTP2 flow control"]
    E -- "Có" --> G{"TCP receiver ACK\nđược DATA lớn?"}
    G -- "Có" --> H["Xem Recv-Q, handler,\nDB/GC, response write"]
    G -- "Không" --> I["Kiểm DF, IP total length,\nMTU chặng và retransmits"]
    I --> J{"Trước bottleneck có DATA,\nsau bottleneck không?"}
    J -- "Không xác định" --> K["Kiểm capture scope,\nNAT/route/offload/drops"]
    J -- "Có" --> L{"Router phát ICMP Frag Needed\nhoặc ICMPv6 PTB?"}
    L -- "Có, source nhận" --> M["Kiểm PMTU adaptation,\nMSS/PLPMTUD, route cache"]
    L -- "Phát nhưng source không nhận" --> N["Nghi ICMP policy/return path:\nPMTUD black hole"]
    L -- "Không thấy" --> O["Kiểm L2 MTU, policy, DF,\ninterface counters"]
    N --> P["Chọn corrective change có rollback\nvà test đúng traffic"]
    M --> P
    H --> P
    K --> P
    O --> P
~~~

### 14.1. Bốn mức kết luận

| Mức | Câu diễn giải được phép |
| --- | --- |
| **CONFIRMED (trong lab)** | «Router rv1 egress MTU 1400 drop IPv4 DF datagram dài ~1500, ICMP Type3/Code4 bị filter do ta đã tạo; sau bỏ filter client nhận PTB, TCP giảm packet size và server đọc đủ 256 KiB». |
| **SUPPORTED HYPOTHESIS** | «POST lớn retransmit trên VPN; egress MTU thấp và không thấy PTB ở client. Chưa có capture/counter tại gateway middlebox nên nghi PMTUD black hole». |
| **NOT OBSERVED** | «Pcap backend không ghi DATA seq X:Y trong interval này; chưa xác minh filter, drops và backend target selection». |
| **UNKNOWN / PERMISSION GAP** | «Không đọc được managed VPN ICMP counters, chưa xác định gateway có generate PTB; cần network owner truy xuất». |

**Một lỗi chỉ xuất hiện khi body lớn là dấu hiệu size-dependent**, không phải bằng chứng chốt PMTU. Có thể thiếu client→LB or LB→server capture, có HTTP 413/body cap, app thread pool wait hay cloud middlebox drop theo policy.

### 14.2. Tại sao thay đổi nhiều biến làm mất khả năng kết luận?

Nếu kỹ sư cùng lúc **giảm MSS, tăng proxy timeout, đổi VPN route và restart Java**, rồi POST lớn chạy được, chưa biết phép nào loại bỏ cơ chế. Trong sự cố khẩn cấp có thể phải thực hiện mitigation, nhưng cần ghi rõ **causal attribution chưa xác nhận**, lưu diff và lên kế hoạch test/lab. Bài lab cố định **cùng client, router, server, traffic size** và chủ yếu thay đúng **ICMP filter** để minh họa phản chứng nhân quả; ngay cả thế, PMTU cache/PLPMTUD là biến cần ghi.

## 15. Các hướng sửa PMTU đúng nguyên nhân, có rủi ro và rollback

Trên hệ thống thật, **không copy lệnh `iptables -D` của lab** vào router production. Khi đã chứng minh cơ chế, network owner cần sửa **đúng policy/interface/tunnel** có phê duyệt, với phạm vi và thời gian rollback rõ.

### 15.1. Ưu tiên xử lý PMTUD feedback đúng thiết kế

Nếu bằng chứng cho thấy router **sinh ICMP Frag Needed/PTB** nhưng firewall giữa nó và sender chặn, một hướng sửa gốc là cho phép **các loại ICMP cần thiết** trong đúng zone/source/destination/path và có giới hạn chống abuse phù hợp. Ví dụ:

- IPv4: ICMP **Destination Unreachable Type 3 Code 4**.
- IPv6: ICMPv6 **Packet Too Big Type 2**; đồng thời giữ các loại ICMPv6 khác cần thiết cho ND/RA theo topology.
- Đối chiếu **return routing** cho thông điệp ICMP; một SG allow data TCP/443 chưa tự bảo đảm PTB được chuyển qua mọi stateful/stateless layers.
- Tôn trọng anti-spoofing/security: ICMP quá tin cậy hoặc PTB giả có thể bị lạm dụng; policy phải kiểm nguồn và context phù hợp.

**Rủi ro:** Mở ICMP quá rộng hoặc tắt filter mà không xem security policy có thể làm tăng attack surface và telemetry noise. **Rollback:** revert đúng rule/change ID nếu policy effect bất thường, không flush firewall state toàn thiết bị. **Acceptance:** sender nhận PTB hợp lệ, dữ liệu tiếp tục với packet size nhỏ hơn, unauthorized traffic vẫn deny.

### 15.2. Sửa effective tunnel MTU khi overhead đã được đo

Với VPN/GRE/VXLAN, nếu inner MTU được công bố quá lớn cho underlay PMTU, chỉnh **tunnel interface MTU** (hoặc equivalent managed service config) phù hợp overhead và path thật có thể giúp endpoints/forwarding stack packetize đúng từ đầu. Nhưng:

- Cần phân biệt **inner interface MTU, outer link MTU, encapsulation header/trailer, route-specific PMTU**.
- IPv4 và IPv6 có header size khác nhau; stack dual-stack có thể chọn MSS khác.
- Tunnel stacking (IPsec over GRE over underlay, Kubernetes overlay over VPN) có **nhiều overhead cộng dồn**, nhưng encryption padding/ICV không nhất thiết cố định.
- MTU thay đổi có thể làm tăng số packets, CPU/packet per second, giảm hiệu suất hoặc ảnh hưởng PMTU cache/sessions đã mở.

**Không lấy `1500 - 80 = 1420` của ví dụ làm cấu hình mặc định**. Dùng thông số vendor/protocol và packet captures hai phía, đo actual path. Rollback cần biết ai quản lý tunnel config và ảnh hưởng HA/ECMP.

### 15.3. TCP MSS clamping: khi nào hữu ích và giới hạn

MSS clamping có thể chỉnh **MSS advertised trong SYN** khi traffic TCP đi qua gateway, làm peers gửi TCP segments nhỏ hơn và tránh vượt PMTU trên path. Đây đôi khi là **mitigation hiệu quả** khi ICMP PMTUD feedback không thể truyền đáng tin, đặc biệt tunnel có outer overhead ổn định.

Tuy nhiên:

1. **Chỉ áp với TCP**, không tự xử lý UDP/QUIC/DNS lớn và ICMP.
2. Thường ảnh hưởng **new TCP connections** khi SYN đi qua rule; sessions cũ có thể còn MSS cũ và route/cache state.
3. Cần xét **hai chiều** và nơi gateway thấy SYN; LB/proxy tạo connection khác có MSS riêng.
4. Cố đặt MSS thấp có thể tăng packet rate/CPU và giảm throughput; không đảm bảo mọi IPv4 options/IPv6 extensions/tunnel path đều phù hợp.
5. Một số kernels hỗ trợ TCP PLPMTUD; MSS clamp không thay thế việc xử lý ICMP thiết yếu khi chính sách/giao thức yêu cầu.

**Không đưa lệnh `iptables TCPMSS --clamp-mss-to-pmtu` làm thao tác production mặc định.** Nếu local gateway chưa có route PMTU chính xác, clamp «to PMTU» cũng có thể không phù hợp; phải kiểm actual MSS values/counters và end-to-end payload test trước/sau. Nếu ứng dụng dùng gRPC trên HTTP/2/TCP, clamping có thể tác động underlying TCP, **không** thay HTTP/2 stream flow control.

### 15.4. PLPMTUD/TCP MTU probing

Một số hệ thống tự phát hiện giới hạn kích thước dựa trên **transport delivery feedback** (ví dụ TCP MTU probing trong Linux). Cơ chế này có thể **giúp dữ liệu tiến triển khi ICMP bị lọc**, nhưng tốc độ phục hồi phụ thuộc retransmission timers và implementation; không thể lấy việc «client cuối cùng upload được sau 30 giây» làm chứng minh PMTU path khỏe nếu SLO chỉ 3 giây.

**Đổi sysctl probing** có thể ảnh hưởng toàn bộ TCP trong network namespace, nên trên production cần vendor/kernel validation, load test, change approval và rollback. Trong lab, chỉ ghi trạng thái probing và giải thích sai khác kết quả; không ép host-global flags để thỏa mãn ví dụ.

### 15.5. Những «fix» không chạm đúng cơ chế

| Thay đổi | Vì sao có thể làm triệu chứng bớt đi | Vì sao chưa là root fix PMTU |
| --- | --- | --- |
| Tăng `curl`/proxy timeout | Cho kernel thêm thời gian retransmit/probe | Router vẫn drop oversize DF; p99 có thể xấu |
| Retry/reconnect | Flow mới có MSS/path/cache khác | Source vẫn không nhận PTB ở path lỗi |
| Chuyển sang backend/VPN phụ | Đi qua path có PMTU khác | Path cũ còn black hole |
| Giảm HTTP chunk/body size | Có thể làm ứng dụng/kernel phát segments nhỏ hơn | Lớp ứng dụng không bảo đảm IP packet size; một số HTTP frames vẫn aggregate |
| Giảm server TCP send buffer | Có thể đổi write pacing | Không xác nhận PMTU; có thể chỉ giảm throughput |
| Tắt TCP segmentation offload | Có thể thay host pcap/packetization | Ảnh hưởng CPU/throughput; không mặc định chữa underlay |
| Tắt IPv6 | Tránh path v6 lỗi bằng IPv4 | IPv6 clients/functionality chưa được sửa |
| Chặn mọi ICMP để «an toàn» | Có thể giảm ICMP log noise | **Có thể chính là nguyên nhân PMTUD black hole** |

### 15.6. Change card và rollback

~~~text
Incident + affected source networks and FQDN:
Observed forward path, return path, NAT/LB translations:
Failure: size threshold, IP family, protocol, TCP Seq/ACK:
Root evidence: hop egress MTU, DF/PTB capture, ICMP policy counters:
Candidate fix: ICMP allow, tunnel MTU, TCP MSS, or other:
Exact resource/rule/interface/version, owner, approvals:
Security invariants, allowed vs denied sources:
Expected change in pmtu/mss, retransmits and end-to-end latency:
Canary cohort and traffic sizes, zones and session age:
Rollback command/procedure + trigger, state/cache caveats:
Start/end timestamps, packet/log references, monitoring window:
Decision: keep/rollback/pending further evidence:
~~~

## 16. Ma trận xác minh sau sửa: không chỉ một POST trả HTTP 200

Một phép thử chỉ hợp lệ nếu **giống điều kiện từng lỗi** về source, route, protocol, packet direction và kích thước. Thay đổi MTU có thể ảnh hưởng **new connections** khác old connections, IPv6 khác IPv4, upload khác download.

### 16.1. Positive tests theo hướng dữ liệu và kích thước

| Nhóm phép thử | Đo gì? | Kỳ vọng sau correction |
| --- | --- | --- |
| **TCP connect nhỏ** | SYN/SYN-ACK/ACK, chosen IP/route | Handshake trong budget |
| **HTTP GET nhỏ** | TLS identity/HTTP status/body từ source lỗi | Correct business response, không chỉ TCP UP |
| **HTTP POST/upload lớn** | Client DATA qua bottleneck, server bytes-read | Đủ byte, ACK progress, response hoàn tất |
| **HTTP download lớn** | Server→client path MTU, ACK/ICMP | Dữ liệu về đầy đủ, checksum/content length đúng |
| **Payload size sweep** | Một loạt size gần ngưỡng 1400 inner IP | Không có cliff/timeout bất thường |
| **IPv4 và IPv6** | A/AAAA, route, TCP, ICMPv4/ICMPv6 | Mỗi family được hỗ trợ hoạt động |
| **TCP vs UDP/QUIC** | Transport path/PLPMTUD/UDP datagrams | Không nhầm MSS clamp TCP là sửa UDP |
| **VPN active/backup** | Tunnel selectors/encapsulation/PMTU | Cùng data pattern trên path được phục vụ |
| **Kubernetes cross-node** | Pod/node/AZ/overlay MTU | Same-node và cross-node path phù hợp |
| **Long-lived TLS/gRPC** | Idle, streaming, message sizes, reconnect | Không đứt khi vượt trigger window |

### 16.2. Negative tests để không làm lỏng bảo mật

Nếu fix là allow ICMP PTB, kiểm bằng **nguồn/test được ủy quyền**:

- Message PTB cần thiết tới đúng source được xử lý; **không mở inbound TCP/UDP service rộng hơn**.
- Stateless firewall policy cả forward/return vẫn đúng, explicit-deny sources vẫn bị từ chối.
- TCP/TLS application endpoint vẫn verify **SNI/SAN/CA/mTLS**; không test bằng `curl -k` như tiêu chí pass.
- Rate-limiting/anti-spoofing cho ICMP vẫn theo policy và không tạo traffic reflection/routing exposure.
- Chứng cứ pcap/log không chứa credential/tokens hoặc payload người dùng ngoài phạm vi được phép.

Negative test không được dùng để scan Internet hoặc thử unauthorized targets. Một unauthorized probe «timeout» không tự chứng minh firewall đang chặn đúng rule, vì endpoint có thể đang down; kết hợp rule decision counters và positive control.

### 16.3. Khi nào kéo dài observation window?

Nếu black hole xuất hiện **chỉ sau VPN failover**, phải quan sát qua ít nhất một failover **có phê duyệt** hoặc tái hiện trong lab/preprod. Nếu path bị thay theo **ECMP 5-tuple**, cần nhiều flows/sources có kiểm soát; chỉ một TCP source port khỏe không đại diện mọi paths. Nếu incident xuất hiện lúc **TLS records/download 10 MiB**, phải test payload/tải tương ứng, không chỉ 256 KiB. Nếu ICMP logging/flow logs có ingestion delay, đợi dữ liệu đủ sẵn để phân tích trước khi khẳng định «0 drops».

### 16.4. Báo cáo không suy lỗi nếu thiếu dữ liệu

~~~text
HTTP small GET: PASS (client A, IPv4, path tunnel-1)
HTTP 256 KiB POST: PASS (client A, IPv4, path tunnel-1)
TCP/ICMP evidence: PTB Type3 Code4 observed; MSS adjusted
HTTP large download: UNKNOWN (no server→client egress capture)
IPv6: UNKNOWN (no authorized IPv6 vantage in this lab)
QUIC UDP/443: NOT APPLICABLE to this HTTP/1.1 lab
Other partner sites: NOT TESTED
Security negative tests: PENDING OWNER APPROVAL
Corrective status: VALIDATED ONLY FOR CONTROLLED IPv4 LAB
~~~

**Không báo «đã sửa toàn VPN/cụm»** từ lab này: nó chứng minh cơ chế PMTUD và một cách xử lý trong topology mô phỏng. Dịch vụ thật vẫn cần kiểm tunnel overhead, vendor policy, multiple flows, source/destination và change control riêng.

## 17. Mười hai ca thực tế: cùng triệu chứng «dữ liệu lớn treo», khác nguyên nhân

### Ca A — VPN IPsec + NAT-T: healthcheck tốt, báo cáo lớn timeout

**Triệu chứng:** Site A gọi backend cloud qua IPsec. GET `/health`, TCP connect, TLS đều pass; tải response 4 MiB timeout. IKE và Child SA `established`, không có HTTP 5xx ở backend.

**Dữ kiện:** Backend `10.20.2.80` đã gửi TLS/TCP DATA lớn, `Send-Q` và retransmissions tăng; gateway trước tunnel thấy inner packets có DF và kích thước cao hơn effective tunnel MTU. WAN dưới tunnel có overhead ESP/UDP4500, return ICMP needed bị ACL chặn.

**Giả thuyết:** PMTUD black hole trên **server→client download direction**. Cần phân biệt tunnel egress MTU với original server IP packet size, outer ESP packet length, return ICMP policy và NAT mapping; IKE UP không chứng minh data path.

**Kiểm chứng:** Capture hai phía VPN theo **translated 5-tuples**, đọc DF/ICMP/SYN MSS/Seq/Ack, thử **large response** từ đúng client và so active/backup tunnel. Chỉ sau khi policy/MTU được sửa có phê duyệt và response hoàn tất, có thể xác nhận phạm vi này; MSS clamp có thể không áp cho QUIC.

### Ca B — IPv6 only: Packet Too Big bị chặn tại edge

**Triệu chứng:** `curl -4` tải 3 MiB thành công; `curl -6` TCP/TLS pass nhưng một response lớn bị treo. Public AAAA trả đúng IPv6 frontend, IPv6 route exist.

**Dữ kiện:** Router IPv6 có egress MTU thấp, ghi drop oversize và phát **ICMPv6 Type 2 Packet Too Big**; security policy ở một chặng chặn PTB về source. Một HTTP/200 nhỏ không đi qua threshold.

**Giả thuyết:** IPv6 PMTUD black hole. **Không** chữa bằng việc bỏ tất cả ICMPv6; điều đó còn phá Neighbor Discovery/Router Advertisement. Cần nguồn IPv6 và endpoint đúng, PTB route/ACL, IPv6 Extension Headers và effective path.

**Kiểm chứng:** Probe v6 được phép với payload size tăng dần, capture PTB/Seq/ACK đúng chiều, thử IPv4 làm đối chứng, test IPv6 lớn sau corrective policy. Không tự xóa AAAA toàn dịch vụ như permanent fix.

### Ca C — Firewall cho TCP/443 nhưng drop ICMP Frag Needed

**Triệu chứng:** TCP SYN/ACK và 1 KiB JSON OK; POST body lớn liên tục retransmit. Firewall log báo TCP/443 ACCEPT, kỹ sư cho rằng firewall không liên quan.

**Dữ kiện:** Router bottleneck phát ICMPv4 **Type 3 Code 4**, nhưng policy «block all ICMP» làm thông điệp không tới client. Firewall allow TCP port **không tự tạo lối về cho PMTUD feedback**.

**Giả thuyết:** Rule ICMP policy là nguyên nhân black hole, không phải TCP/443 deny. **Phản chứng:** Nếu PTB đi tới client và MSS đã giảm mà vẫn lỗi, kiểm data path/stack/app thay vì sửa cùng rule mãi.

**Kiểm chứng:** Evidence firewall drop counters và pcap trước/sau filter, test request thật từ source đã lỗi, security negative tests; rule thay đổi theo least privilege/rate policy, không tắt firewall.

### Ca D — Upload OK nhưng download lớn lỗi: hướng PMTU ngược lại

**Triệu chứng:** Client POST file 2 MiB thành công, nhưng server trả PDF lớn không về hết. Backend logs ghi HTTP 200 và output bytes đã được app write.

**Dữ kiện:** Server→client DATA segments mất ACK, server `Send-Q` và retransmits tăng; client→server request packets được ACK đủ. Bottleneck chỉ ở **return path** hoặc proxy→client frontend leg.

**Khoanh vùng:** Nghi PMTU, receiver window hoặc network loss ở chiều **server→client**, không chỉ nhìn `POST upload success` để loại trừ vấn đề MTU. Cần capture cả chiều, kiểm TCP advertised window và ICMP PTB source nhận.

**Validation:** Large download hoàn tất đúng content length/checksum qua đường từng lỗi, ngoài kiểm POST và TLS identity. Không dùng log `write() success` làm bằng chứng remote peer đã nhận đủ.

### Ca E — HTTP 413/Proxy body limit, không phải Path MTU

**Triệu chứng:** Small POST success, POST trên 10 MiB lập tức trả **HTTP 413 Payload Too Large**. Server/proxy access logs có limit 10 MiB; TCP Seq/Ack và TLS trao đổi bình thường, không có size-dependent retransmits.

**Khoanh vùng:** Đây là **application/proxy request size policy**, không phải PMTUD black hole. Nếu proxy cố ý giới hạn body để bảo vệ hệ thống, việc upload >10 MiB lỗi có thể là đúng thiết kế.

**Hướng xử lý:** So business upload contract với proxy/server limits, điều chỉnh theo phê duyệt nếu sản phẩm cần và có đủ capacity. Tăng PMTU/MSS/ICMP policy **không** tự sửa HTTP 413. Validation gồm body sizes trên/dưới limit và unauthorized payload policy.

### Ca F — TCP Zero Window vì Java/Netty không tiêu thụ dữ liệu

**Triệu chứng:** TCP established và POST lớn treo; pcap thấy server ACK dữ liệu đã nhận, sau đó quảng bá **window=0**; client zero-window probes. Server `Recv-Q` tăng; thread dumps cho thấy event loop chờ một blocking DB call.

**Khoanh vùng:** Đây là **receiver backpressure/application scheduling**. Sender không thể gửi thêm vì peer TCP receive window đóng, không nhất thiết có oversize DF packet bị router drop; ICMP PTB không phải bằng chứng chính.

**Hướng xử lý:** JFR/thread dumps nhiều mốc, event-loop lag, DB pool pending, userspace queue và TCP window updates. Thực hiện offload blocking work/sửa dependency theo kế hoạch, kiểm backpressure/latency khi payload lớn. **Giảm MSS hay tăng `SO_RCVBUF`** chỉ có thể che triệu chứng hoặc tăng memory.

### Ca G — ECMP: cùng đích nhưng chỉ một số TCP connections lỗi

**Triệu chứng:** Từ cùng client, cứ khoảng một vài TCP uploads lớn thì có một phiên timeout. Probe nhỏ luôn pass; một lần `tracepath` nói PMTU 1500.

**Dữ kiện:** Hạ tầng sử dụng ECMP theo 5-tuple; một next hop có underlay MTU 1400, các next hops khác 1500. `tracepath` với UDP source port khác có thể hash vào path khỏe, không phải path của TCP/443 đang lỗi.

**Khoanh vùng:** PMTU **flow/path-specific**. Cần ghép 5-tuple, ECMP next-hop selection, route/FIB, packet captures và MTU/drop counters theo từng hop. Tránh kết luận toàn cluster khỏe từ một probe chỉ đi qua next hop tốt.

**Validation:** Dùng cohort nhiều **TCP source ports/flows** trong phạm vi an toàn hoặc policy/hash test trong lab để bao phủ next hops liên quan, sửa MTU/ICMP route ở thành phần lỗi và giữ regression cho các đường khỏe.

### Ca H — Cloud flow log ACCEPT nhưng HTTP upload timeout

**Triệu chứng:** Cloud flow logs ở backend NIC ghi `ACCEPT` cho TCP/443; client upload 1 MiB timeout. Người trực ca muốn tăng Java thread pool vì «firewall đã cho qua».

**Dữ kiện:** Flow log được **aggregate** theo cửa sổ, ghi metadata tại đúng một interface; không mô tả Seq/ACK hay payload. Một managed VPN ở giữa có effective MTU thấp nhưng return ICMP bị lọc.

**Khoanh vùng:** `ACCEPT` không chứng minh delivery end-to-end. Cần client/server TCP Seq/ACK, ICMP PTB counters, backend app read progress, đúng NAT/LB 5-tuple và flow log window/ingest delay. Không gọi HTTP timeout là ứng dụng lỗi chỉ vì flow ACCEPT.

**Validation:** Sau corrective change, kiểm **số bytes ứng dụng thật nhận**, ACK progression, cloud path security, size sweep và SLO của affected client source.

### Ca I — QUIC/HTTP3 UDP lớn lỗi dù TCP MSS clamp thành công

**Triệu chứng:** Sau khi áp TCP MSS clamping trên VPN, HTTP/2 over TCP upload lớn khỏe nhưng client dùng **HTTP/3/QUIC** vẫn thấy timeout/connection fallback chậm.

**Dữ kiện:** QUIC đi **UDP**, không có TCP SYN MSS option. UDP datagram/QUIC packet sizing có cơ chế quản lý PMTU khác; một firewall rule cho TCPMSS không ảnh hưởng gói UDP/443.

**Khoanh vùng:** Cần packet captures UDP/443, QUIC PMTUD/packetization behavior, ICMP feedback được phép, tunnel overhead, fallback HTTP/2 và selected protocol. Không dùng `ss -tin` của một TCP connection để khẳng định QUIC path khỏe.

**Validation:** Kiểm HTTP/3/QUIC với payload lớn và cả TCP/HTTP2, path v4/v6, response correctness, security policy. Nếu ứng dụng chỉ hỗ trợ TCP, ghi QUIC **NOT APPLICABLE** thay vì báo PASS.

### Ca J — TCP PLPMTUD tự cứu nhưng latency vẫn vượt SLO

**Triệu chứng:** Khi chặn ICMP Frag Needed, upload 256 KiB không timeout 12 giây mà hoàn tất **sau 9 giây** với nhiều retransmissions; trong trạng thái cho phép ICMP, upload chỉ 100ms.

**Dữ kiện:** Client kernel bật TCP MTU probing và tự điều chỉnh kích thước gửi sau RTO. Đây là **transport fallback**, không chứng minh feedback PTB/ICMP policy hoạt động.

**Khoanh vùng:** Sự kiện PMTUD black hole vẫn có thể tồn tại dù HTTP cuối cùng pass; so **time-to-first-progress, pmtu/mss, TCP probes/retransmits, RTO** và error/latency budget. Không viết «PMTU không liên quan vì curl 200».

**Validation:** Sau sửa ICMP/policy, latency p95/p99 và retransmission/MTU probing delay phải giảm trong test size/path tương ứng; nếu PLPMTUD không còn phải cứu các connections mới thì evidence mạnh hơn.

### Ca K — Kubernetes same-node pass, cross-node upload thất bại

**Triệu chứng:** Pod A→Pod B cùng node POST 2 MiB pass; qua Service VIP tới endpoint ở node khác treo. Pod MTU 1500 trong khi CNI overlay hoặc VPN underlay có smaller effective PMTU.

**Dữ kiện:** Cross-node traffic thêm encapsulation (VXLAN/Geneve/IPIP/WireGuard tùy CNI), có thể bị egress MTU bottleneck. Host capture có GRO/GSO, Pod capture thuộc netns/tuple khác, sidecar tạo TCP leg riêng.

**Khoanh vùng:** Phải xác định CNI mode, Pod/veth MTU, node underlay MTU, ingress/egress hooks, ICMP feedback route, NetworkPolicy và chosen endpoint. Không quy PMTU nếu cross-node TCP SYN cũng fail do CNI route/firewall.

**Validation:** Test controlled same-node/cross-node, multiple node pools/AZs, small vs large HTTP payload, MTU feedback, proper route and security. **Rescheduling Pod sang node khác** là workaround nếu CNI MTU config sai vẫn còn.

### Ca L — Return path/NAT bất đối xứng, không phải packet size

**Triệu chứng:** Client upload lớn timeout; test GET nhỏ qua gateway A thành công. Khi bật tải, ECMP failover khiến reply SYN-ACK hoặc DATA về firewall B không có state; một số sessions fail.

**Dữ kiện:** Server pcap cho thấy **request body đã nhận đủ** hoặc SYN-ACK được gửi, nhưng chiều về đi firewall khác; NAT mapping/conntrack state không được chia sẻ. Không có tương quan rõ với **IP datagram > PMTU** hay Type3/Code4/PTB.

**Khoanh vùng:** Triệu chứng có thể tương quan kích thước/thời gian tải nhưng cơ chế là **return route/stateful firewall** hoặc HA, không phải PMTU. Phải đọc **original/translated 5-tuple, effective return FIB, firewall drop state**, cả new/long-lived sessions.

**Validation:** Sửa route/state synchronization theo change control, test gửi/nhận cùng flow trước/sau failover và ACK progression; không hạ MTU hay MSS để che asymmetric path.

### Bảng phân loại nhanh 12 ca

| Ca | Điều dễ bị nhầm | Bằng chứng quyết định |
| --- | --- | --- |
| A | IPsec UP = dữ liệu lớn pass | Outer overhead, DF, PTB và retransmission ở chiều download |
| B | IPv4 pass = dual-stack khỏe | IPv6 Type2 PTB, IPv6 route và actual selected family |
| C | Firewall cho TCP = PMTUD không bị chặn | ICMP Type3 Code4 rule counters và packet delivery |
| D | Upload pass = download pass | Server Send-Q, client ACK, PMTU **chiều trả** |
| E | «Payload size» luôn do MTU | HTTP 413/body limit, đầy đủ TCP ACK |
| F | Không nhận data là network loss | Server advertised zero window, Recv-Q/event loop |
| G | Một traceroute/path đại diện mọi ECMP flows | Chosen next-hop theo 5-tuple và path MTU |
| H | Cloud `ACCEPT` = HTTP body delivered | Flow aggregation vs TCP Seq/ACK/handler |
| I | TCP MSS clamp chữa mọi protocol | QUIC UDP/443 không mang TCP MSS |
| J | HTTP 200 cuối cùng = PMTUD khỏe | PLPMTUD fallback cost, RTO/p99 |
| K | Same-node test đủ cho cluster | Overlay cross-node MTU/ICMP feedback |
| L | Upload timeout do PMTU | Return route/NAT state và ACK sau backend |

## 18. Mười bốn bài tập có lời giải và cách phản biện evidence

### Bài A — Tính ngưỡng DF ping IPv4

**Đề:** Link A có MTU 1500, router egress B có MTU 1400, server link C có MTU 1500. IPv4 Echo không có IP options. Linux `ping -4 -M do -s 1372` và `-s 1373` tạo IP datagrams dài bao nhiêu? Gói nào vượt router egress B?

**Lời giải:**

\[
L_{1372}=1372+8_{\mathrm{ICMP}}+20_{\mathrm{IPv4}}=1400.
\]

\[
L_{1373}=1373+8+20=1401.
\]

Datagram **1400 B vừa MTU**; **1401 B vượt MTU**. Với DF=1, router không được IPv4-fragment gói 1401 B và thông thường phải gửi ICMPv4 **Type 3 Code 4** về source. Nếu không nhận ICMP hoặc Echo reply, ping có thể timeout; **ping fail một mình** không chứng minh router đã gửi PTB mà bị chặn.

### Bài B — TCP MSS theo PMTU

**Đề:** PMTU tối đa là **1420 B** của inner IP packet. Tính MSS IPv4/TCP và IPv6/TCP ước lượng khi không có IP/TCP options/extensions. Tại sao không thể coi kết quả là giá trị MSS áp lên mọi flow VPN?

**Lời giải:**

~~~text
IPv4/TCP: MSS ≈ 1420 - 20 - 20 = 1380 B
IPv6/TCP: MSS ≈ 1420 - 40 - 20 = 1360 B
~~~

Hai kết quả là **ước lượng tối đa trong mô hình headers tối thiểu**, không tính extension headers, TCP options, ESP padding, NAT-T, outer IPv6, CNI overlay, route/family và MSS policies. Cần đo **outer actual PMTU** và effective tunnel overhead rồi xem IP total length/capabilities thật, không áp `1380` cho mọi user.

### Bài C — Tunnel overhead và phép trừ có điều kiện

**Đề:** Một underlay path có PMTU 1500 B, cấu trúc encapsulation A thêm đúng 72 B vào outer IP datagram so với inner IP datagram **theo một phép đo đáng tin**. Tính inner MTU theo mô hình lý tưởng; nếu sau đó thêm encapsulation layer B với 28 B overhead, giới hạn mới là bao nhiêu (giả định hai overhead cộng độc lập và không padding thay đổi)?

**Lời giải:**

~~~text
One layer: 1500 - 72      = 1428 B inner packet
Two layers: 1500 - 72 - 28 = 1400 B inner packet
IPv4 TCP min-header MSS for 1400 = 1360 B
~~~

Không gán **72/28 B** như hằng số cho ESP/GRE/VXLAN mọi lúc. Nếu padding/outer IP family hoặc fragmentation khác, phép trừ lý tưởng có thể sai. Trong thực tế cần **packet capture/encapsulation specification của đúng flow**.

### Bài D — Body 256 KiB không phải 256 KiB IP packet

**Đề:** HTTP client gửi body 262144 B qua TCP với MSS 1360 B. Bỏ qua HTTP/TLS framing và ACK/retransmissions, cần ít nhất bao nhiêu TCP data segments để chứa body đó?

**Lời giải:**

\[
\left\lceil\frac{262144}{1360}\right\rceil=193\text{ segments}.
\]

Kiểm nhanh: \(192\times1360=261120\), còn \(1024\) B nên cần segment thứ 193. **Đây không phải số IP packets thực trên pcap**: còn HTTP headers, TLS records, TCP options, retransmissions, offload/GSO, coalescing và app pacing. Con số giúp hiểu vì sao request body lớn được chia nhỏ, và vì sao **kích thước HTTP body không phải điều kiện lọc IP MTU trực tiếp**.

### Bài E — Từ hai capture tìm chặng đầu tiên bị mất

**Đề:** Client pcap ghi TCP DATA seq 5001:6461, IP total length 1500, DF=1. Router ingress `rv0` thấy đúng seq, router egress `rv1` MTU 1400 không thấy seq tương ứng. Router rule counter chặn ICMP Type3/Code4 tăng 1, server không ACK seq 5001:6461. Root hypothesis nào mạnh nhất?

**Lời giải:** **PMTUD black hole ở router egress MTU 1400** là giả thuyết rất mạnh, vì DATA đã tới router, không đi tiếp, DF=1 và ICMP needed bị filter. Cần xác minh capture không drop/misfilter, route thực chọn `rv1`, MSS/PMTU tại sender và thử **bỏ rule chỉ trong lab** để xem PTB tới source, DATA packet size giảm và server ACK/progress. Không mặc định không thấy trên egress đã là drop nếu sensor có packet drops.

### Bài F — IPv6 PMTUD và mã ICMP

**Đề:** Một IPv6 source gửi datagram 1500 B qua router egress MTU 1280. Router có tự phân mảnh không? Loại phản hồi cần gửi về nguồn là gì? Một IPv6 Echo payload 1232 B có total length bao nhiêu trong mô hình không extension headers?

**Lời giải:** IPv6 router **không fragment forwarded packet**; nếu packet vượt MTU nó drop và gửi **ICMPv6 Packet Too Big Type 2**, thông báo MTU phù hợp. Echo total length \(1232+40_{\mathrm{IPv6}}+8_{\mathrm{ICMPv6}}=1280\) B; đây là bài toán datagram size, không phải lệnh ping portable hay guarantee Echo reply qua về. Sender phải giảm packet size hoặc xử lý source fragmentation theo cơ chế IPv6; chặn PTB có thể gây black hole.

### Bài G — Linux và Windows ping không dùng cùng tham số

**Đề:** Một kỹ sư dùng Linux `ping -4 -M do -s 1472` và một kỹ sư Windows dùng `ping -f -l 1472 203.0.113.20`. Hai phép thử có cùng ý nghĩa lý tưởng về IPv4 datagram size không? Có nên dùng các cờ đó nguyên xi trên IPv6?

**Lời giải:** Trong các bản iputils Linux và Windows ping phổ biến, cả hai cách thường biểu thị **1472 bytes ICMP Echo payload** với IPv4 DF, tạo tổng datagram **1500 B** khi không có IP options (1472+8+20). Nhưng **flags/outputs/version khác nhau**; Windows `-f` áp cho IPv4 DF, **không port nguyên sang IPv6**. Hai phép thử có thể cho kết quả khác vì source network, firewall ICMP, route và PMTU cache. Khi kết luận cần ghi **OS/tool version, IP family, actual packet length**, không chỉ «1472 ping chạy».

### Bài H — Zero Window khác packet mất vì MTU

**Đề:** Một POST 3 MiB đứng 8 giây. Server pcap ghi tất cả DATA đang gửi đã được ACK, sau đó TCP receiver window=0, sender gửi window probes; `ss` trên server ghi Recv-Q 200 KiB, Java event loop đang chờ DB pool. Có đủ căn cứ để giảm MSS do PMTU?

**Lời giải:** **Không.** Receiver **chủ động đóng TCP receive window** vì data chưa được application đọc/tiêu thụ; sender không phát thêm dữ liệu do **flow control**, khác router drop oversized DF packet. Kiểm app/JVM thread dumps, event-loop lag, DB pool, kernel Recv-Q/window updates và request deadlines. TCP MTU/MSS không chữa DB pool hết connections hoặc Java reader blocked. Nếu có đồng thời retransmissions, cần phân loại chúng theo sequence/window context thay vì gọi tất cả là PMTU.

### Bài I — Cloud Flow Log ACCEPT có chứng minh HTTP upload hoàn tất?

**Đề:** Một VPC flow log ghi `action=ACCEPT` cho TCP/443, 120 packets trong một aggregation interval 1 phút. Client báo POST lớn timeout, server không có HTTP access log. Được kết luận request body đã vào ứng dụng không?

**Lời giải:** **Không.** Flow `ACCEPT` là metadata/action ở **đúng resource/điểm logging đó**, không phải record TCP Seq/ACK, body bytes hay HTTP transaction. Server log trống có thể vì POST chưa tới handler, TLS chưa xong, log sampling hoặc collector mất. Cần client/proxy/backend actual 5-tuples (NAT/LB), pcap TCP DATA/ACK/ICMP và app listener/request logs; kiểm flow log time window/ingest delay. Không tăng Java threads chỉ vì cloud flow record ACCEPT.

### Bài J — MSS clamping sửa TCP, vì sao QUIC vẫn lỗi?

**Đề:** VPN đã được áp TCP MSS clamping, HTTP/2 download 5 MiB khỏe. QUIC/HTTP3 trên UDP/443 vẫn treo khi gói lớn đi qua overlay. Root fix đã xác minh toàn dịch vụ chưa?

**Lời giải:** **Chưa.** TCPMSS hoạt động trên **TCP SYN options**, không làm thay đổi UDP/QUIC packet sizes hoặc PMTUD. Kiểm QUIC connection migration/PMTU mechanism, UDP datagram size/path, PTB feedback và firewall policy. Nếu sản phẩm hỗ trợ HTTP/3, cần **QUIC test riêng**; nếu không hỗ trợ, đánh dấu NOT APPLICABLE. Một TCP positive test không bao phủ UDP.

### Bài K — TCP MTU probing làm request thành công nhưng chậm

**Đề:** Trong lab khi Frag Needed bị chặn, large POST hoàn tất sau 9 giây với nhiều RTO/retransmits và TCP MSS giảm dần. Khi ICMP không bị chặn, hoàn tất trong 0,2 giây. Có thể kết luận ICMP policy không liên quan vì cả hai đều HTTP 200?

**Lời giải:** **Sai.** TCP PLPMTUD/MTU probing có thể **tự tìm đường vượt black hole** sau nhiều lần mất gói, nhưng thêm 8,8 giây latency có thể vi phạm SLO/deadline. Cần so PMTU feedback, retransmission timeline, sender MSS adjustments và response time. «Cuối cùng thành công» không bằng «đường vận hành khỏe»; corrective change nên được đánh giá bằng **p95/p99, drops/retransmits và deadline**, không chỉ status.

### Bài L — Cùng server nhưng ECMP path khác nhau

**Đề:** Ping/tracepath tới `198.51.100.10` báo PMTU 1500, nhưng TCP upload với source port `53000` treo. Một firewall/router hiện ECMP theo 5-tuple và một next hop có MTU 1400. Phép đo nào mạnh hơn để giải thích upload?

**Lời giải:** Capture và forward-path routing **của đúng TCP flow 5-tuple** có giá trị cao hơn một probe có thể hash vào next hop khác. Cần xác định chosen ECMP path, interface egress MTU, DF/PTB counters ở hop đang xử lý flow và TCP Seq/ACK; có thể sử dụng controlled test flows với source ports khác nhau khi được phép. **Không** tạo scan rộng hoặc thay ECMP production để chứng minh.

### Bài M — Từ một lần HTTP 200 tới quy trình xác minh có căn cứ

**Đề:** Sau khi owner điều chỉnh firewall để không chặn ICMP Frag Needed, một client IPv4 trong VPC POST 256 KiB thành công. Hệ thống có client Internet dual-stack, VPN tunnels A/B và gRPC streaming. Những phần nào chưa được xác minh?

**Lời giải:** Chưa chứng minh **client Internet→LB frontend**, IPv6 PTB/AAAA, cả **hai tunnel** có overhead/return policies giống nhau, **server→client large download**, UDP/QUIC nếu dùng, gRPC streaming idle/deadline và các AZ/ECMP paths. Còn cần **negative security tests** để bảo đảm không mở policy không mong muốn, đủ request/traffic volume để quan sát error rate/latency và capture/counter không bị sampling/drops. Báo «valid for IPv4 VPC client POST path» thay vì «fix all networking».

### Bài N — Viết RCA và phản chứng dựa trên timeline

**Đề:** Trong lab, client phát IPv4 DATA total length 1500 DF=1; router `rv0` thấy packet, `rv1` MTU 1400 không thấy packet. Sau thêm rule chặn Type3/Code4, router rule counter tăng 6, client retransmit, POST timeout. Khi bỏ đúng rule, client nhận Type3/Code4, gửi packets <=1400, server đọc đủ 262144 bytes và trả HTTP 200. Hãy viết kết luận 3 phần: fact, causal mechanism, giới hạn.

**Lời giải mẫu:**

> **Fact:** Trong topology namespace đã ghi, router egress `rv1` có MTU 1400. IPv4 DF DATA datagrams dài khoảng 1500 đến `rv0` nhưng không xuất hiện ở `rv1` trong capture cùng flow; ICMP Type3/Code4 drop counter tăng khi rule lab bật. Client không nhận đủ ACK, nhiều retransmissions và POST lớn timeout; POST nhỏ vẫn thành công.
>
> **Mechanism và kiểm phản chứng:** Router không thể forward oversized DF packets; rule lab làm ICMP Frag Needed không tới nguồn. Sau khi bỏ rule và dùng connection mới, client nhận MTU feedback, phát packet nhỏ hơn và server xác nhận toàn bộ body. Điều này hỗ trợ mạnh nguyên nhân **PMTUD black hole do filter được cố ý tạo trong lab**.
>
> **Giới hạn:** Đây là IPv4/TCP/HTTP traffic trong ba Linux namespaces, không chứng minh trực tiếp tình trạng VPN/cloud/IPv6/QUIC ngoài lab. Capture offload/drops, route cache/TCP MTU probing, request count và server/application state vẫn cần ghi. Đề xuất production phải căn cứ evidence và phê duyệt riêng.

### 18.1. Hai câu hỏi kiểm tra hiểu bản chất

**Câu hỏi 1:** Có phải mọi IPv4 datagram lớn hơn MTU sẽ bị drop, kể cả khi DF=0? **Đáp án:** Không. IPv4 router có thể fragment khi DF=0 và policy/implementation cho phép; tuy nhiên không nên chủ động dựa vào fragmentation để «chữa» PMTU. Khi DF=1 và datagram quá lớn, router không được fragment mà thông thường cần phản hồi Frag Needed.

**Câu hỏi 2:** «Dữ liệu lớn treo» có đồng nghĩa chỉ những TCP DATA packets lớn bị lỗi? **Đáp án:** Không. Một packet TLS handshake hoặc ICMP/UDP datagram kích thước khác có thể cũng chạm PMTU, và việc large request lỗi có thể do HTTP body cap, gRPC backpressure, Java/DB pool, NAT state hoặc return routing. Phải theo **IP packet size, direction, TCP/UDP, vị trí drop và feedback**.

## 19. Biên bản thực hành, bảng chứng cứ và cách báo cáo sự cố thật

### 19.1. Mẫu báo cáo cho một lần tái hiện

Không ghi kết luận «MTU lỗi» chỉ từ câu «large POST timeout». Điền **trước, trong và sau** phép thử; các trường chưa có quyền đọc hoặc không tồn tại trong lab thì ghi **UNKNOWN/NOT APPLICABLE** chứ không tự điền PASS.

~~~text
LAB / INCIDENT ID; người thực hiện; Linux VM / timezone:
Time start/end, kernel, iproute2, iptables backend, curl versions:
An toàn: lab disposable, phạm vi sudo, namespaces tự tạo:
Topology, diagram, source→router→server IP:port/protocol:
Link MTUs: cv0, rv0, rv1, sv0; underlay/tunnel (if real):
IPv4/IPv6, selected route/FIB and return route:
Application GET/POST size and expected response:
Baseline small GET/POST evidence + HTTP status:
Blackhole rule ID/description/namespace + before counter:
TCP SYN MSS, DF and IP total lengths, relevant options:
Client cv0 capture time/BPF/packet drops:
Router rv0 ingress capture time/BPF/packet drops:
Router rv1 egress capture time/BPF/packet drops:
Server sv0 capture time/BPF/packet drops:
ICMPv4 Type3 Code4 / ICMPv6 Type2 observed or filtered:
TCP Seq/ACK progression, retransmission/zero window:
Socket metrics: ss -tin pmtu/mss/rto/retrans/Recv-Q/Send-Q:
tcp_mtu_probing/PLPMTUD state, route PMTU/cache caveats:
POST big result: HTTP code, elapsed, server bytes received:
Remediation in lab: remove exact ICMP filter, timestamp:
Repeat POST with new connection, expected packet sizes:
Do packets pass? Does application read all body bytes?:
Counterfactual/competing hypotheses and what rejects them:
Capture sampling/offload/clock uncertainty/permission gaps:
Security invariants / zero external traffic:
Cleanup: server stopped; filter absent; namespaces deleted:
Result: PASS / PARTIAL / INCONCLUSIVE and reason:
~~~

### 19.2. Mẫu bảng cùng một giao dịch trước/sau

| Bước | Blackhole mode | PTB-allowed mode | Điều chứng minh |
| --- | --- | --- | --- |
| Client SYN/ACK | PASS | PASS | Transport connect không phải điểm lỗi |
| HTTP GET nhỏ | HTTP/200 | HTTP/200 | Small payload path hoạt động |
| HTTP POST 256 KiB | Timeout hoặc chậm rõ rệt | Server `received=262144`, HTTP/200 | Size-sensitive behavior |
| Router incoming DF large packet | Có | Có trước khi source thích nghi | Oversized data tới bottleneck |
| Router egress 1400 | Không forward oversized | Chỉ forward packets đúng MTU | Chặng giới hạn kích thước |
| ICMP Frag Needed | Bị chặn, counter tăng | Tới source (nếu capture đủ) | Feedback path thay đổi |
| TCP payload/Seq/ACK | UnACKed + retransmit | ACK progress và packet sizes giảm | Sender biết/có thể thích nghi PMTU |
| Bảo mật/cleanup | Không dùng host firewall | Rule lab được gỡ đúng | Chỉ lab namespace thay đổi |

Nếu client **tự PLPMTUD phục hồi** trong blackhole mode, hãy ghi kết quả **PARTIAL/DIFFERENT-BEHAVIOR**, thêm latency và TCP probing evidence; không sửa bảng thành timeout để khớp đáp án. Nếu ICMP counter không tăng, không viết «ICMP bị chặn» khi tool chưa chứng minh.

### 19.3. Mẫu phát biểu root cause có phạm vi

> **Quan sát:** POST 256 KiB từ namespace client `192.0.2.10` tới server `198.51.100.10:8080` timeout trong khi GET/POST nhỏ pass. Router ingress `rv0` nhận các IPv4 DF datagrams kích thước ~1500 nhưng egress `rv1` có MTU 1400 không forward các datagrams tương ứng; ICMP Type 3 Code 4 drop counter tăng ở chính router lab.
>
> **Cơ chế đã kiểm trong lab:** Router loại các IPv4 DF packets quá egress MTU; ICMP feedback bị filter nên client không sớm điều chỉnh packet size. Khi bỏ đúng rule ICMP, source nhận MTU feedback, TCP DATA nhỏ hơn qua router và server đọc đủ body. Đây là **PMTUD black hole có bằng chứng trong topology giả lập**.
>
> **Giới hạn và next step:** Phép thử chỉ chứng minh IPv4/TCP qua ba namespaces, không đủ kết luận VPN production hay IPv6/UDP có cùng nguyên nhân. Với một incident thật, cần packet/counter evidence tại source, affected VPN/underlay gateway và backend; validate security policy và ứng dụng trước khi đổi MTU/MSS/ICMP rules.

### 19.4. Kiểm soát dữ liệu khi điều tra hệ thống thật

- **Pcap** có thể chứa client IP, hostname, TLS handshake metadata và đôi khi plaintext; hạn chế snaplen, filter theo đúng service và giữ theo chính sách.
- **Access logs** có thể chứa query parameters/authorization tokens; redact, không đưa vào tài liệu công khai.
- **Flow logs** có thể có aggregation/sampling/ingest delay, không phải packet truth.
- **VPN/cipher config** và IPsec SA state có thể nhạy cảm; chỉ thu các counters/selectors cần, không trích xuất key material.
- **BPF filter sau NAT** phải dùng source/destination được nhìn thấy tại chính điểm capture, không đưa public client IP vào backend filter khi proxy SNAT.
- **Clock skew** giữa client, gateway, server làm khó chứng minh one-way latency; ưu tiên Seq/ACK, packet identity và cùng time base.

### 19.5. Điều kiện để báo «đã sửa» trong production

Chỉ báo remediation đã xác minh **trong phạm vi xác định** khi: (1) bằng chứng liên kết DF oversize/PMTU/ICMP feedback với lỗi; (2) change nhắm đúng cơ chế có owner và rollback; (3) upload/download/trình tự TCP/TLS/HTTP/gRPC thực của khách hàng pass; (4) TCP/UDP và IPv4/v6 **được hỗ trợ** được test riêng; (5) security positive/negative invariants giữ nguyên; (6) SLI error/latency, retransmissions và resource/capacity ổn qua window phù hợp; (7) các đường/clients chưa đo được ghi **UNKNOWN**.

Nếu chỉ chuyển traffic sang backup tunnel hoặc giảm request size, báo **SERVICE_RESTORED_BY_WORKAROUND**, không gọi **PMTU ROOT FIX VALIDATED** cho path cũ. Nếu incident biến mất sau restart proxy, còn thiếu causal evidence: route convergence, DNS changes, connection recreation và backend health có thể cùng xảy ra.

## 20. Cleanup lab, đánh giá đầu ra và tổng kết

### 20.1. Gỡ các thay đổi chỉ trong mạng lab

Trước hết **dừng HTTP Python server bằng Ctrl+C tại terminal riêng**. Dừng các `tcpdump` đang chạy bằng Ctrl+C và ghi lại capture dropped counters. Kiểm namespace processes nếu server/commands còn chạy; **không kill PID tùy tiện** trên VM có các workload khác.

~~~bash
# Chỉ đọc: xem tiến trình còn giữ ba namespaces:
sudo ip netns pids pmtu-c
sudo ip netns pids pmtu-r
sudo ip netns pids pmtu-s

# Chỉ đọc: nếu namespace pmtu-r còn tồn tại, xem rules:
sudo ip netns exec pmtu-r iptables -S OUTPUT
~~~

Nếu **rule ICMP lab vẫn còn**, bỏ đúng rule như bước 10.1; không flush toàn bộ firewall và **không chạy lệnh xóa nếu namespace không do phiên lab của bạn tạo**. Chỉ khi đã xác nhận đúng ba namespaces là resources disposable được tạo ở bước 6 và không còn process quan trọng:

~~~bash
# Chỉ trên VM lab disposable, sau khi đã dừng HTTP/capture:
sudo ip netns del pmtu-c
sudo ip netns del pmtu-r
sudo ip netns del pmtu-s

# Readback: các tên lab không còn trong danh sách:
ip netns list
~~~

Xóa namespace tạo riêng có thể tự xóa các veth interfaces được chuyển vào đó, routes, filter rules và netns-specific state. Nếu còn process giữ namespace, việc `ip netns del` xóa tên có thể **chưa giải phóng ngay toàn bộ tài nguyên**; dừng process được xác minh của lab trước rồi kiểm. Không thay root namespace routing, host-level sysctl hay security policy trong quy trình này.

### 20.2. Kết quả lab cần nộp

Một báo cáo thực hành hoàn chỉnh có:

1. **Topology** client/router/server và bảng IP/MTU/route, ảnh chụp hoặc output `ip -d link` + `ip route get`.
2. **Small control**: GET/POST nhỏ thành công trong cả bad mode và good mode.
3. **Large transfer**: POST 256 KiB bị ảnh hưởng khi ICMP feedback bị chặn, với TCP Seq/ACK/retransmission và packet size observations; nếu stack tự phục hồi, ghi rõ latency và PLPMTUD evidence.
4. **Router evidence**: oversized DF packet đến ingress, egress MTU 1400, ICMP needed generated/filtered trong giới hạn capture/counter.
5. **Recovery evidence**: sau bỏ đúng rule, source điều chỉnh packetization và server đọc đủ **262144 bytes**; không chỉ client báo `size_upload`.
6. **Phản chứng**: tại sao đây không phải DNS, firewall chặn TCP, Zero Window hoặc HTTP body limit trong lab.
7. **Giới hạn và bảo mật**: scope chỉ IPv4/TCP/HTTP lab, không đại diện IPv6/UDP/VPN production, thông tin capture drops/cache/probing và cleanup đã hoàn thành.

### 20.3. Những lỗi setup lab dễ gây nhầm

| Lỗi trong lúc làm bài | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| GET nhỏ cũng timeout | Route/forwarding/HTTP server/bind/interface sai | Kiểm `ss -lnt`, routes, link UP, forwarding; chưa kết luận PMTU |
| POST lớn vẫn pass khi ICMP bị chặn | TCP MTU probing, MSS vốn nhỏ, cache, packetization nhỏ | Xem `ss -tin`, packet size/DF và counters; thử lab sạch |
| Không thấy ICMP drop counter | Chưa có oversized DF, rule sai namespace/backend, route khác | Kiểm egress MTU/route/DF/filter match |
| Server chưa trả HTTP 200 sau bỏ filter | Server còn thread POST cũ, timeout, PTB không tới source | Kiểm server log, reader state, new connection và pcap |
| Ping `-s 1373` báo local error ngay | Kernel đã cache PMTU 1400 | Ghi kết quả; không suy router packet mới vừa bị drop |
| Wireshark ghi frame lớn hơn MTU | Host offload/coalescing/snap point | Kiểm GSO/TSO/GRO và router egress reality |
| `iptables` không cài hoặc rule không match | Lab image/backend không hỗ trợ | Dừng; không thay bằng host-wide rule |
| Namespace không xóa được | Server/capture process còn giữ netns | Dừng process **thuộc lab**, kiểm `ip netns pids` rồi cleanup |

### 20.4. Điều cần ghi nhớ

**Path MTU không phải MTU của máy đầu cuối.** Một packet phải vừa trong MTU nhỏ nhất trên **đường đi thực**; TCP MSS phù hợp giúp packetization, còn PMTUD truyền thông tin giới hạn từ bottleneck về source. Với IPv4 DF=1, router không thể fragment packet quá lớn và thông thường phát **ICMP Type3/Code4 Fragmentation Needed**. Với IPv6, router không fragment và phát **ICMPv6 Type2 Packet Too Big**. Chặn các thông điệp feedback này có thể khiến **kết nối TCP/TLS ban đầu bình thường nhưng dữ liệu lớn retransmit/chờ timeout**.

**Tái hiện đúng là phép thử nhân quả, không phải chỉ gây timeout.** Trong bài, ta giữ nguyên source, route, server, MTU chặng và payload; thay điều kiện **ICMP feedback bị chặn hay được phép** trong namespace router để thấy sự khác biệt, rồi ghép packet Seq/ACK, DF/size, counters và server bytes-read. Nếu kernel dùng PLPMTUD và tự thoát black hole, kết quả vẫn có giá trị khi ghi **thời gian phục hồi, retransmissions và sự thích nghi MSS** thay vì ép thông số.

Trong **NETWORK_TROUBLESHOOTING**, quy trình áp dụng ngoài lab là **chốt triệu chứng và hướng dữ liệu → kiểm DNS/route/TCP connect/TLS → thu packet hai phía và nơi bottleneck → đối chiếu IP total length/DF, MSS/PMTU, ICMPv4/v6 PTB, Seq/ACK và application receive → phân biệt Zero Window/HTTP body policy/DB backlog → chỉ sửa đúng policy/tunnel MTU/TCP MSS khi có chứng cứ và phê duyệt → xác minh từ client bị ảnh hưởng với small/large, upload/download, TCP/UDP, IPv4/IPv6 và security → ghi rõ giới hạn**. Khi chưa chứng minh được điểm drop và phản hồi PMTU, **không tăng timeout, tắt ICMP, flush firewall hay đổi MTU toàn hệ thống theo phỏng đoán**.
