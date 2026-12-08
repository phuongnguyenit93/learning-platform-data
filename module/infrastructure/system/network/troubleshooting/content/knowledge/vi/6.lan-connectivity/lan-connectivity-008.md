# Kiểm tra cấu hình bridge và chuyển tiếp giữa các giao diện

Trong một máy chủ ảo hóa, hai máy ảo có thể cùng kết nối vào một bridge nhưng không liên lạc được với nhau. Ở một trường hợp khác, máy ảo ping được gateway nhưng không truy cập được API qua TCP/443. Cả hai tình huống đều thường bị gọi chung là “lỗi mạng”, trong khi điểm cần kiểm tra rất khác nhau. Nếu người vận hành lập tức bật IP forwarding, đổi route, tắt firewall hay xóa VLAN thì có thể không giải quyết được nguyên nhân, thậm chí làm gián đoạn các máy khác.

Bài này thuộc chương **Mạng cục bộ** trong `NETWORK_TROUBLESHOOTING`. Trọng tâm là hiểu cơ chế **bridge lớp 2** và thu thập bằng chứng ở từng giao diện: port nào thuộc bridge, port có đang chuyển tiếp hay không, VLAN nào được phép đi qua, địa chỉ MAC được học ở đâu, và gói tin thực sự dừng tại chặng nào. Phương pháp được dùng xuyên suốt là **xác định triệu chứng → kiểm tra cấu hình thực tế → quan sát frame/gói tin → đối chiếu log và trạng thái → xác nhận giả thuyết**, thay vì chỉnh cấu hình theo phỏng đoán.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

- Phân biệt bridge lớp 2 với router lớp 3, NAT và switch ảo; xác định lúc nào `ip_forward` liên quan và lúc nào không.
- Kiểm tra bridge và các port bằng `ip`, `bridge`, `ethtool`, `tcpdump`, cùng các bộ đếm interface.
- Đọc Forwarding Database (FDB), trạng thái Spanning Tree Protocol (STP), cấu hình VLAN filtering, PVID và tùy chọn ingress/egress.
- Theo dấu ARP, ICMP và TCP giữa hai giao diện để định vị nơi frame biến mất.
- Dựng một lab network namespace/veth/bridge độc lập, tạo sự cố có kiểm soát, xác minh và thu dọn tài nguyên.
- Viết biên bản chẩn đoán chứa bằng chứng, phạm vi ảnh hưởng, nguyên nhân khả dĩ và phép thử phân biệt.

## 2. Bridge chuyển tiếp frame như thế nào?

Một **Ethernet bridge** kết nối các port ở **lớp 2**. Bridge học địa chỉ **MAC nguồn** của các frame đi vào để xây dựng bảng FDB ánh xạ **MAC → port/VLAN**, rồi dùng MAC đích để quyết định port đầu ra.

Ví dụ hai máy cùng subnet `10.30.0.0/24` nối qua bridge `br0`:

~~~mermaid
flowchart LR
    A["VM-A<br/>10.30.0.11<br/>MAC AA:..:11"] --> P1["tap-a<br/>port bridge"]
    P1 --> B["Linux bridge br0<br/>FDB, VLAN, STP"]
    B --> P2["tap-b<br/>port bridge"]
    P2 --> C["VM-B<br/>10.30.0.12<br/>MAC BB:..:12"]
    B --> P3["enp2s0<br/>uplink"]
    P3 --> S["Switch vật lý / mạng ngoài"]
~~~

Khi VM-A cần gửi IP đến VM-B trong cùng subnet, thông thường máy A phát **ARP broadcast** hỏi MAC của `10.30.0.12`. Nếu cả hai nằm trong cùng miền VLAN hợp lệ, bridge có thể flood frame broadcast qua các port phù hợp. VM-B trả ARP reply; sau khi có MAC, A gửi frame unicast. Bridge học địa chỉ MAC nguồn từ traffic được phép học và chuyển frame đến port phù hợp theo FDB.

| Loại frame | Hành vi bridge thường gặp | Điểm cần xác minh |
| --- | --- | --- |
| Unicast có MAC đích đã học | Chuyển đến port tương ứng với MAC/VLAN | FDB có entry đúng port và VLAN không? |
| Unicast chưa biết MAC đích | Thông thường flood đến các port đủ điều kiện trong VLAN, trừ port đầu vào | Có cấu hình tắt flooding, port isolation, filter không? |
| Broadcast, ví dụ ARP request | Flood trong miền broadcast/VLAN thích hợp | Các port cùng VLAN, không bị STP/filter ngăn? |
| Multicast | Có thể flood hoặc được điều khiển bởi multicast snooping | Nhóm multicast, snooping, router port và membership có đúng? |

Bridge **không cần địa chỉ IP riêng để chuyển frame giữa các port**. Nếu chính host cần tham gia IP vào mạng đó, địa chỉ IP quản trị/tham gia giao tiếp thường được gắn lên **interface bridge `br0`**, không đặt đồng thời một IP cùng mạng trên từng cổng đã enslave vào bridge. Cách cấu hình khác thường có thể khiến việc phân tích ARP và route phức tạp hơn.

### Bridge khác gì router, NAT và switch?

| Cơ chế | Quyết định chuyển tiếp chính | Dữ kiện định tuyến/chuyển tiếp | Ví dụ |
| --- | --- | --- | --- |
| Bridge Ethernet (L2) | MAC đích, VLAN, trạng thái port | FDB, bridge VLAN/STP | `tap-a` ↔ `tap-b` cùng mạng |
| Router (L3) | IP đích, route/policy, TTL/Hop Limit | Bảng route, interface/next hop | `10.30.0.0/24` ↔ `10.40.0.0/24` |
| NAT | Ánh xạ địa chỉ/cổng trên luồng IP | Trạng thái NAT/conntrack và policy | Máy ảo dùng IP private ra Internet |
| Switch ảo / vSwitch | Triển khai switching trong hypervisor/OS | Port group, VLAN, policy, MAC learning | Linux bridge, OVS hoặc Hyper-V vSwitch |

**Một lầm tưởng phổ biến:** `net.ipv4.ip_forward=0` **không đồng nghĩa Linux bridge không chuyển frame lớp 2**. `ip_forward` điều khiển **chuyển tiếp IP lớp 3** của Linux; bridge chuyển frame theo logic L2 của nó. Một hệ thống có thể vừa bridge nội bộ, vừa route/NAT ở biên, vì vậy phải xác định chính xác gói đi theo con đường nào trước khi sửa sysctl.

## 3. Tình huống thực hành và giả thuyết ban đầu

Máy chủ Linux dùng `br0` để nối hai máy ảo và có một uplink ra switch vật lý:

| Đối tượng | Địa chỉ/cấu hình ví dụ | Chức năng |
| --- | --- | --- |
| VM-A trên `tap-a` | `10.30.0.11/24`, MAC `02:00:00:00:00:11` | Nguồn phát |
| VM-B trên `tap-b` | `10.30.0.12/24`, MAC `02:00:00:00:00:12` | Đích cần kiểm tra |
| Bridge `br0` | Bridge VLAN-aware, host có thể có IP trên `br0` | Chuyển frame giữa các port |
| `enp2s0` | Uplink đến switch vật lý | Kết nối LAN bên ngoài host |
| VLAN dịch vụ | VLAN `30` | Miền broadcast dự kiến của hai VM |

**Triệu chứng:** VM-A không ping được VM-B, nhưng cả hai interface trong máy ảo đều báo “UP”. Đây mới là dấu hiệu khởi đầu. Các giả thuyết cần phân biệt là:

1. Port ảo không thuộc đúng bridge, hoặc cổng vật lý/ảo mất carrier.
2. STP đang chặn một port hoặc port chưa được phép forwarding.
3. VLAN `30`/PVID/untagged không khớp giữa các port hoặc uplink.
4. Frame bị lọc bởi bridge firewall, chính sách switch, port isolation hoặc cơ chế hypervisor.
5. FDB học MAC sai port, không học do không có traffic, hoặc có vòng lặp/di chuyển MAC liên tục.
6. Bridge chuyển frame bình thường nhưng VM đích chặn ARP/ICMP, cấu hình IP/subnet sai hoặc lỗi nằm ở tầng cao hơn.

Các tên interface, địa chỉ IP và VLAN ở đây là **giả định**, không phải cấu hình có sẵn trên máy bạn. Mọi phép đo cần chạy tại đúng host, namespace, VM hoặc switch đang có triệu chứng.

## 4. Kiểm tra cấu hình bridge trước khi tạo traffic

### 4.1. Liệt kê bridge, port và trạng thái liên kết

Trên Linux có bộ công cụ `iproute2`:

~~~bash
# Bridge nào tồn tại? Xem thông tin chi tiết, bao gồm vlan_filtering/stp_state
ip -d link show type bridge

# Xem từng port thuộc bridge nào và trạng thái STP/bridge-port
bridge link show
bridge link show master br0

# Xem trạng thái administratively UP, LOWER_UP/carrier, MTU và master
ip -d link show dev br0
ip -d link show dev tap-a
ip -d link show dev tap-b
ip -d link show dev enp2s0

# Xem interface và IP (nếu host có IP trên bridge)
ip address show
~~~

Tìm các dấu hiệu:

- `master br0` trên `tap-a`, `tap-b` và uplink tương ứng: port đã được gắn vào đúng bridge hay chưa?
- `UP` là trạng thái quản trị cho phép interface hoạt động; `LOWER_UP` cho biết tầng dưới có tín hiệu/carrier ở giao diện áp dụng được. Không nên xem `UP` đơn độc là chứng cứ thông mạng.
- `state forwarding` trên bridge port: port đang được phép chuyển frame theo logic bridge/STP; `blocking`/`listening`/`learning` có thể cho thấy chưa forwarding. Trạng thái phụ thuộc việc bật STP và kiểu bridge.
- `vlan_filtering 1` trên bridge: bridge thực thi lọc VLAN bằng bảng VLAN bridge. Khi bằng `0`, không suy diễn membership VLAN thành chính sách đang được áp dụng.
- MTU ở các interface: cần xem nếu traffic nhỏ được còn traffic lớn thất bại, đặc biệt với VLAN tag, tunnel hoặc overlay.

Nên kiểm tra link/carrier vật lý nếu có uplink:

~~~bash
ip -s link show dev enp2s0
ethtool enp2s0
~~~

`ethtool` có thể không hỗ trợ đầy đủ mọi interface ảo và thường cần quyền thích hợp. Với NIC vật lý, xem link detected, tốc độ/duplex và counter lỗi/dropped; với veth/tap, hãy xem cả phía đầu kia và trạng thái tiến trình sở hữu tap. Một port có carrier tốt vẫn có thể bị switch chặn VLAN hoặc ACL.

### 4.2. Đọc VLAN membership, PVID và egress tagging

~~~bash
# Xem toàn bộ bảng VLAN theo từng bridge port
bridge vlan show

# Xem một port cụ thể
bridge vlan show dev tap-a
bridge vlan show dev tap-b
bridge vlan show dev enp2s0

# Tùy phiên bản iproute2, chế độ -d hiển thị thêm thông tin
bridge -d vlan show
~~~

Trên bridge có `vlan_filtering 1`, cần phân biệt:

- **VID (VLAN ID):** VLAN mà một port được phép tham gia.
- **PVID:** VLAN được gán cho frame **đi vào không mang tag** ở port tương ứng (khi phù hợp với cấu hình ingress).
- **Egress Untagged:** frame thuộc VLAN đó có thể được gửi **ra ngoài không mang tag** trên port.
- **Tagged egress:** frame gửi ra có VLAN tag, thường dùng trên trunk; thiết bị đầu bên kia phải hiểu cùng VLAN.

Ví dụ cấu hình kỳ vọng:

| Port | Kiểu sử dụng dự kiến | VLAN 30 | Diễn giải |
| --- | --- | --- | --- |
| `tap-a` | VM không tự tag VLAN | `30 PVID Egress Untagged` | Frame VM-A không tag được phân vào VLAN 30 |
| `tap-b` | VM không tự tag VLAN | `30 PVID Egress Untagged` | VM-B ở cùng miền L2 |
| `enp2s0` | Uplink trunk | `30` tagged | Switch phía bên kia phải cho VLAN 30 qua |

Nếu `tap-a` được gán PVID 30 còn `tap-b` PVID 40, hai VM không ở cùng miền broadcast dù cùng IP subnet. Nếu uplink trunk thiếu VLAN 30, hai VM trong host vẫn có thể liên lạc với nhau nhưng thiết bị ngoài host ở VLAN 30 không nhận được frame.

**Không chỉ nhìn sự tồn tại của VLAN 30 trong output:** phải xem VLAN filtering có bật, PVID cho ingress không tag, egress có tag/untag đúng, và switch/hypervisor phía bên kia cấu hình tương thích không. Không tự thêm/xóa VLAN trên bridge production khi chưa xác định tác động đến các VM đang dùng.

### 4.3. Kiểm tra MAC learning và bảng FDB

~~~bash
# FDB của riêng bridge; hiển thị cả entry động và entry hệ thống tùy driver
bridge fdb show br br0

# Xem chi tiết một port khi cần
bridge fdb show dev tap-a
bridge fdb show dev tap-b
~~~

Giả sử sau khi tạo lưu lượng, FDB có các bản ghi động như sau (chỉ minh họa):

~~~text
02:00:00:00:00:11 dev tap-a vlan 30 master br0
02:00:00:00:00:12 dev tap-b vlan 30 master br0
~~~

Bridge thường **học MAC nguồn từ frame đi vào**, không chủ động hỏi địa chỉ MAC của toàn mạng. Vì vậy **chưa có MAC trong FDB khi chưa tạo traffic không đủ để kết luận bridge hỏng**. Các entry `self`, `permanent`, `local`, `static` hoặc nhóm multicast có chức năng khác so với entry động học từ VM.

Nếu thấy cùng MAC liên tục chuyển giữa các port (*MAC flapping*), hãy nghĩ đến vòng lặp L2, cấu hình kết nối sai, bonding/teaming, hoặc MAC trùng; cần log switch/bridge và capture xác minh. Nếu không có entry của VM-A sau khi VM-A phát ARP, hãy kiểm tra frame có thật sự vào `tap-a`, port có cho phép học và VLAN được phân loại ra sao.

### 4.4. Xác minh STP và các thuộc tính port đặc biệt

STP giúp giảm vòng lặp L2 bằng cách không cho tất cả đường dự phòng cùng forwarding trong một topology có vòng. Trên hệ thống triển khai STP, một port bị `blocking` có thể là kết quả **bảo vệ chủ động**, không phải lỗi. Nếu có nhiều switch/vSwitch, cần xem trạng thái ở cả hai đầu.

~~~bash
# Bridge: stp_state, vlan_filtering và nhiều tùy chọn khác
ip -d link show dev br0

# Port: state, learning, flood, hairpin, guard, root_block... tùy phiên bản
bridge -d link show
~~~

Những thuộc tính dễ bị bỏ qua:

| Thuộc tính | Có thể tác động ra sao? | Khi nào kiểm tra? |
| --- | --- | --- |
| STP state | Port đang blocking/learning không forwarding traffic thường | Có đường dự phòng, vòng lặp hoặc link mới lên |
| `learning` | Bật/tắt học MAC nguồn | FDB không có entry dù có traffic |
| `flood` / `bcast_flood` / `mcast_flood` | Hạn chế flood unicast chưa biết, broadcast hoặc multicast | ARP/broadcast hoặc unknown-unicast không tới port |
| `isolated` | Cách ly một số luồng giữa các port đã đánh dấu | Hai VM cùng bridge nhưng không liên lạc |
| `hairpin` | Cho phép frame quay ra đúng port mà nó đi vào | Nhiều endpoint nằm sau một port, vài mô hình NAT/ảo hóa |
| `guard`, `root_block` | Chính sách bảo vệ STP | Port bị khóa khi xuất hiện BPDU/topology không mong muốn |

Không tắt STP, flood filter hay port isolation chỉ để một lệnh ping thành công. Thay đổi sai có thể tạo broadcast storm hoặc phá ranh giới mạng. Phải biết mục đích thiết kế, miền lỗi và cửa sổ thay đổi trước khi can thiệp.

## 5. Theo dấu frame để chỉ ra chặng đầu tiên thất bại

**Bằng chứng mạnh nhất** khi nghi lỗi bridge là quan sát cùng một traffic ở **port ingress** và **port egress**. Bắt gói song song tại các vị trí liên quan bằng `tcpdump` hoặc công cụ tương đương được phép sử dụng.

Từ VM-A, phát yêu cầu có thể nhận diện được:

~~~bash
# Chạy trong VM-A nếu bạn được phép thực hiện phép thử
ping -c 3 10.30.0.12

# Kiểm tra ARP/neighbor trong VM-A
ip neigh show
~~~

Trên host Linux, mở hai terminal:

~~~bash
# Terminal 1: ingress từ VM-A vào bridge
sudo tcpdump -eni tap-a 'arp or icmp'

# Terminal 2: egress từ bridge tới VM-B
sudo tcpdump -eni tap-b 'arp or icmp'
~~~

`-e` cho thấy MAC lớp Ethernet; `-n` giữ địa chỉ dạng số; `-i` chọn interface. Nếu cần quan sát uplink VLAN tagged, có thể dùng:

~~~bash
sudo tcpdump -eni enp2s0 'vlan or arp or icmp'
~~~

**Giới hạn của capture:** offload phần cứng, VLAN stripping, vị trí bắt gói trong kernel và capture trên interface `any` có thể làm cách hiển thị VLAN tag, checksum hoặc bản sao gói khác với frame thật trên dây. Nếu kết quả mâu thuẫn, đối chiếu ở nhiều điểm (VM, tap/veth, uplink, switch), cân nhắc offload và dùng counter/log thiết bị; không mặc định “không thấy tag trong tcpdump” nghĩa là VLAN tag không tồn tại trên dây.

### 5.1. Đọc chuỗi ARP → ICMP thay vì nhìn ping đơn lẻ

Trong cùng subnet, chuỗi thường thấy:

~~~text
VM-A   → ARP who-has 10.30.0.12 tell 10.30.0.11
VM-B   → ARP reply 10.30.0.12 is-at 02:00:00:00:00:12
VM-A   → ICMP echo request 10.30.0.11 -> 10.30.0.12
VM-B   → ICMP echo reply   10.30.0.12 -> 10.30.0.11
~~~

Quan sát phân biệt các nguyên nhân:

| Bằng chứng | Điều có thể kết luận | Kiểm tra tiếp |
| --- | --- | --- |
| Không thấy ARP từ A ở `tap-a` | Traffic chưa tới ingress đang quan sát | VM route/subnet, NIC VM, tap mapping, capture đúng vị trí |
| Thấy ARP tại `tap-a` nhưng không có tại `tap-b` | Mất/chặn giữa hai điểm quan sát | VLAN, STP, flooding, bridge rules, port isolation |
| Thấy ARP request ở `tap-b` nhưng không có reply | Request tới phía B; chưa thấy B phản hồi | Cấu hình IP/NIC B, guest firewall, ARP filtering, capture trong B |
| ARP reply xuất hiện phía B nhưng không tới A | Phản hồi bị chặn/mất ở chiều ngược | FDB, VLAN chiều về, port state, filter, uplink |
| ARP hoàn tất, ICMP request tới B nhưng không reply | L2 đã truyền request tới B, lỗi có thể ở B hoặc ICMP policy | Guest firewall, ICMP, stack IP, capture trong B |
| ICMP hai chiều được, TCP ứng dụng vẫn fail | L2 đã hoạt động cho traffic đo được; tiếp tục kiểm tra trên lớp 3/4/7 | TCP port, route khác, DNS, TLS, HTTP, backend log |

`ip neigh show` báo `INCOMPLETE` hoặc `FAILED` có thể cho thấy phân giải neighbor không thành công, nhưng **không đủ để quy lỗi cho bridge**. ARP có thể không được VM-B trả vì IP sai, policy ở guest hoặc frame không tới guest. Phải dựa vào capture hai đầu.

Nếu traffic đi qua uplink, cần so `tap-a` → `enp2s0` → switch port phía ngoài → thiết bị đích. Không quan sát tại phía bên kia switch mà kết luận bridge Linux làm mất gói.

### 5.2. Dùng counter để hỗ trợ capture

~~~bash
ip -s link show dev tap-a
ip -s link show dev tap-b
ip -s link show dev enp2s0
ip -s link show dev br0
~~~

Ghi giá trị trước và sau một phép thử ngắn. Counter RX/TX hoặc dropped/error tăng có thể cho biết chỗ phát sinh traffic hay lỗi, nhưng cách đếm trên bridge, veth/tap, NIC và offload khác nhau. **Counter không thay thế được capture** và tăng RX/TX chưa chứng minh frame ứng dụng đã được guest nhận thành công.

## 6. Khi cấu hình trông đúng mà frame vẫn mất

### 6.1. Firewall lớp 2, bridge netfilter và chính sách hệ thống

Ngoài VLAN/STP, frame có thể bị chặn bởi chính sách lọc tại bridge hoặc host. Trên Linux hiện đại, `nftables` có họ `bridge` để xử lý lưu lượng L2. Nếu module `br_netfilter` được nạp và được cấu hình tương ứng, một số traffic IP bridged còn có thể chịu xử lý qua các hook firewall IP truyền thống. Ứng dụng ảo hóa/container cũng có thể tạo rule hoặc policy riêng.

Chỉ **kiểm tra, không xóa rule**:

~~~bash
# Xem các rule hiện hành (có thể cần quyền root)
sudo nft list ruleset

# Xem module bridge netfilter nếu đã được nạp
lsmod | grep br_netfilter

# Giá trị sysctl này có thể không tồn tại nếu module không được nạp
sysctl net.bridge.bridge-nf-call-iptables
~~~

Khi `sysctl` báo không có khóa, điều đó có thể chỉ là module `br_netfilter` chưa được nạp; không suy rằng bridge bị hỏng. Với hệ thống dùng iptables/ebtables cũ hoặc rule do hypervisor tạo, phải kiểm tra đúng framework và hook đang hoạt động. Việc nhìn thấy một rule `drop` trong ruleset **không đủ**: cần chứng minh rule khớp traffic/port/VLAN đang lỗi bằng counter, trace hoặc log phù hợp.

### 6.2. Switch vật lý, VLAN trunk và bảo vệ port

Nếu traffic đi qua `enp2s0`, cấu hình Linux có thể đúng nhưng switch ngoài lại đặt port thành access VLAN khác, không cho VLAN 30 trên trunk, bật port security, MAC limit hoặc BPDU guard. Khi thấy ARP rời `enp2s0` mà không thấy ở đầu bên kia, cần kiểm tra switchport, trạng thái VLAN, MAC address table, error/discard counters và log của switch. Không tự gán trách nhiệm cho thiết bị chỉ vì ping fail.

### 6.3. Wi-Fi và môi trường ảo hóa

Một bridge kết nối guest qua **Wi-Fi client (station)** đôi khi không hoạt động như bridge Ethernet có dây thông thường: nhiều điểm truy cập/chế độ STA ba địa chỉ không cho phép trong suốt nhiều MAC phía sau một station. Cần kiểm tra hỗ trợ chế độ bốn địa chỉ (4-address/WDS) hoặc mô hình mạng mà hypervisor cung cấp. Đừng suy luận “cùng bridge nên MAC guest chắc chắn đi qua Wi-Fi”.

Một số switch ảo (Open vSwitch, Hyper-V, vSwitch của hypervisor khác) có bảng flow, port group, VLAN hoặc security policy **khác công cụ Linux bridge**. Nếu interface thực thuộc OVS/vSwitch chứ không thuộc kernel Linux bridge, `bridge fdb show` của Linux có thể không đại diện cho đường đi đó. Phải xác nhận datapath thực rồi dùng công cụ đúng hệ thống.

### 6.4. Dấu hiệu của vòng lặp và MAC flapping

Broadcast/unknown-unicast tăng đột biến, MAC liên tục nhảy port, CPU cao trên switch/host hoặc nhiều bản sao frame có thể là dấu hiệu của loop L2. Khi nghi có loop, **ưu tiên khoanh vùng và xử lý theo quy trình vận hành được phê duyệt**, kiểm tra STP/root topology, các kết nối vật lý/ảo và log. Không tùy tiện tắt STP hay bật mọi port forwarding vì có thể làm sự cố nặng hơn.

## 7. Lab cô lập: tạo bridge giữa hai network namespace

Phần này giúp phân biệt **cấu hình bridge hoạt động**, **cổng bị down** và **lỗi từ tầng ứng dụng** bằng chứng cứ trực tiếp. Lab cần Linux với `iproute2`, quyền `CAP_NET_ADMIN`/sudo và môi trường thử nghiệm riêng. Các lệnh **tạo/xóa interface và namespace**, do đó **không chạy trên production hoặc host đang có interface trùng tên**. Lab không chạm tới NIC vật lý.

### 7.1. Tạo hai VM giả lập bằng namespace và veth

Chạy tuần tự trên host lab:

~~~bash
# Hai namespace đóng vai trò máy A và B
sudo ip netns add ns-lan-a
sudo ip netns add ns-lan-b

# Hai cặp veth: đầu một bên ở namespace, đầu còn lại ở host
sudo ip link add veth-a type veth peer name veth-a-br
sudo ip link add veth-b type veth peer name veth-b-br

# Tạo bridge trong host
sudo ip link add name br-lab type bridge

# Đưa một đầu veth vào từng namespace
sudo ip link set veth-a netns ns-lan-a
sudo ip link set veth-b netns ns-lan-b

# Kết nối hai đầu còn lại vào bridge
sudo ip link set veth-a-br master br-lab
sudo ip link set veth-b-br master br-lab

# Bật bridge và các port
sudo ip link set br-lab up
sudo ip link set veth-a-br up
sudo ip link set veth-b-br up

# Thiết lập IP trên hai endpoint cùng subnet
sudo ip netns exec ns-lan-a ip link set lo up
sudo ip netns exec ns-lan-a ip address add 10.99.0.11/24 dev veth-a
sudo ip netns exec ns-lan-a ip link set veth-a up

sudo ip netns exec ns-lan-b ip link set lo up
sudo ip netns exec ns-lan-b ip address add 10.99.0.12/24 dev veth-b
sudo ip netns exec ns-lan-b ip link set veth-b up
~~~

Trong lab này **không gán IP cho `br-lab`**, không cấu hình gateway, không bật `ip_forward` và không tạo NAT. Hai namespace vẫn có thể liên lạc bằng bridge L2 vì cùng subnet.

### 7.2. Xác nhận bảng port, FDB và gói tin

~~~bash
bridge link show master br-lab
ip -d link show dev br-lab

# Từ endpoint A gọi endpoint B
sudo ip netns exec ns-lan-a ping -c 3 10.99.0.12

# Sau khi tạo traffic, xem MAC được học trên bridge
bridge fdb show br br-lab

# Xem ARP neighbor của endpoint A
sudo ip netns exec ns-lan-a ip neigh show
~~~

Nếu ping thành công, kết quả cho thấy **chuyển tiếp L2 giữa hai veth đang hoạt động** trong lab. Điều đó không xác nhận mạng production, uplink vật lý hay TCP/TLS/HTTP bên ngoài cũng tốt.

Để quan sát chính xác frame ARP/ICMP, mở hai terminal **trước khi ping**, mỗi terminal bắt ở một port:

~~~bash
# Terminal 1
sudo tcpdump -eni veth-a-br 'arp or icmp'

# Terminal 2
sudo tcpdump -eni veth-b-br 'arp or icmp'
~~~

Nếu neighbor cache còn, lần ping tiếp theo có thể không phát ARP mới. Có thể quan sát ICMP hoặc tạo traffic tới endpoint mới; khi muốn ép ARP lại trong lab, thực hiện có kiểm soát trong namespace, không xóa neighbor table của host production.

### 7.3. Tạo lỗi có kiểm soát, đo và khôi phục

Trong lab **đã tạo riêng**, hạ port nối với B, thử lại rồi bật lên:

~~~bash
sudo ip link set veth-b-br down

# Quan sát port state và thử traffic từ A
bridge link show master br-lab
sudo ip netns exec ns-lan-a ping -c 2 -W 1 10.99.0.12

# Khôi phục port, thử lại
sudo ip link set veth-b-br up
sudo ip netns exec ns-lan-a ping -c 3 10.99.0.12
~~~

Khi port `veth-b-br` bị down, traffic từ A không còn đường bridge để tới endpoint B. Capture tại `veth-a-br` vẫn có thể thấy ARP/ICMP do A gửi; tại port B có thể không có frame được chuyển. Đây là cách xác minh giả thuyết **port không forwarding** bằng một thay đổi đã biết. Sau khi bật lại và traffic ổn định, phép thử cần thành công nếu không còn lỗi khác.

### 7.4. Thu dọn đúng tài nguyên lab

Chỉ chạy nếu đã dùng đúng tên lab ở trên:

~~~bash
# Xóa namespace; các đầu veth trong namespace và peer tương ứng bị hủy
sudo ip netns del ns-lan-a
sudo ip netns del ns-lan-b

# Xóa bridge lab trống
sudo ip link del br-lab
~~~

Nếu lab có lỗi giữa chừng, kiểm tra đối tượng nào thực sự đã được tạo trước khi xóa. Không dùng lệnh xóa theo wildcard hoặc đổi tên sang bridge đang phục vụ VM thật.

## 8. Quy trình chẩn đoán vận hành

Khi một VM/container không liên lạc qua bridge, làm theo thứ tự:

1. **Giới hạn triệu chứng:** xác định nguồn/đích, subnet, VLAN, port, giao thức, thời điểm; có bao nhiêu endpoint bị ảnh hưởng? Lỗi chỉ trong cùng host hay cả thiết bị qua uplink?
2. **Xác minh topology:** xác định chính xác bridge/vSwitch nào đang dùng; map VM NIC → tap/veth → bridge port → uplink và switch port. Kiểm tra `master`, carrier, port state, MTU.
3. **Kiểm tra L2 policy:** với bridge VLAN-aware, đối chiếu `vlan_filtering`, VID, PVID, tagged/untagged; đọc STP, isolation, hairpin và flood/learning phù hợp tình huống.
4. **Tạo phép thử nhỏ, có nhận diện:** ARP hoặc ping giữa hai IP đã xác minh cùng subnet; nếu kiểm tra TCP, ghi IP và port đích thực. Bắt gói hai đầu ranh giới nghi ngờ.
5. **Đối chiếu FDB/neighbor/counter/log:** MAC nguồn được học ở port nào, ARP reply có quay về không, counter drop nào tăng, firewall/switch có log khớp gói không?
6. **Viết kết luận và phép thử phân biệt:** chặng cuối cùng có frame/gói hợp lệ và chặng đầu tiên chưa thấy; liệt kê bằng chứng và giả thuyết, sau đó mới đề nghị thay đổi được kiểm soát.

~~~mermaid
flowchart TD
    A["Có lỗi kết nối giữa hai endpoint"] --> B["Xác nhận subnet, VLAN và đường qua bridge"]
    B --> C{"Đúng bridge, port UP và forwarding?"}
    C -->|"Không"| D["Kiểm tra master, link, STP và mapping port"]
    C -->|"Có"| E{"VID/PVID/tagging hai đầu tương thích?"}
    E -->|"Không"| F["Kiểm tra thiết kế VLAN, trunk/access"]
    E -->|"Có"| G["Bắt ARP/traffic ở ingress và egress"]
    G --> H{"Frame có qua ranh giới bridge?"}
    H -->|"Không"| I["Điều tra FDB, flood, isolation, ACL và bridge firewall"]
    H -->|"Có"| J["Kiểm tra endpoint, phản hồi ngược; sau đó IP/TCP/TLS/HTTP"]
    D --> K["Thu thêm chứng cứ, chỉ thay đổi khi xác định nguyên nhân"]
    F --> K
    I --> K
    J --> K
~~~

### Bảng nhận diện nhanh triệu chứng

| Triệu chứng | Điểm nghi vấn có căn cứ | Bằng chứng cần thêm |
| --- | --- | --- |
| Bridge tồn tại nhưng không có port VM | Mapping tap/veth, cấu hình hypervisor | `bridge link`, `ip -d link`, mapping VM NIC |
| Port đúng bridge nhưng không có carrier | Veth peer, tap owner, dây/NIC/switch uplink | `ip link`, `ethtool`, log link up/down |
| Ingress có ARP, egress không có | VLAN, STP, flooding/filter, port isolation | `bridge vlan`, `bridge link`, capture hai port, rule counter |
| Egress có ARP, endpoint không trả lời | IP/guest NIC, firewall hoặc ARP policy của endpoint | Capture trong guest, IP/subnet, neighbor state |
| MAC xuất hiện ở port không mong đợi | VM mapping sai, loop, MAC trùng, uplink bất thường | FDB theo thời gian, switch MAC table, topo cabling |
| Hai VM cùng host thông, endpoint ngoài host không thông | Uplink, switchport, trunk VLAN, security policy | Capture trên uplink và switch, VLAN/ACL/counters |
| ARP và ping thông nhưng TCP thất bại | Listener, route chiều về, firewall IP/TCP hoặc dịch vụ | SYN/SYN-ACK/RST, log firewall, `ss`/`curl` |
| TCP/TLS thông nhưng HTTP lỗi | Reverse proxy, backend, app, auth | HTTP status, request ID, access/error log |

## 9. Mẫu biên bản sự cố và cách kết luận

~~~text
Mốc thời gian, múi giờ:
Nguồn/đích (VM, container, host), interface và MAC:
Subnet, VLAN và hành vi mong đợi:
Bridge/vSwitch thực tế, port ingress/egress, uplink:
Trạng thái UP/carrier/forwarding, STP:
vlan_filtering, VID/PVID, tagged/untagged:
FDB MAC nguồn/đích và neighbor ARP:
Capture ingress (frame, thời điểm):
Capture egress (frame, thời điểm):
Counter/log firewall, switch, hypervisor:
Chặng cuối cùng đã xác nhận hoạt động:
Chặng đầu tiên chưa quan sát được:
Giả thuyết và phép thử phân biệt:
Kết luận, tác động và phương án thay đổi nếu cần:
~~~

**Ví dụ kết luận có bằng chứng:**

> **Triệu chứng:** VM-A `10.30.0.11` không ping được VM-B `10.30.0.12`; cả hai NIC trong guest đều báo UP.
>
> **Quan sát:** `tap-a` và `tap-b` đều là port của `br0`, trạng thái forwarding. Bridge có `vlan_filtering 1`; `tap-a` nhận untagged vào VLAN 30, `tap-b` nhận untagged vào VLAN 40. Capture tại `tap-a` thấy ARP request từ A; capture đồng thời tại `tap-b` không thấy request tương ứng.
>
> **Kết luận tạm thời:** Hai port đang ở miền VLAN khác nhau nên không có bằng chứng ARP được chuyển từ A sang B. **Phép thử xác nhận:** đối chiếu thiết kế VLAN của hai VM và trạng thái VLAN trên hai port; chỉ sau khi xác nhận hai máy phải chung VLAN mới đề xuất thay đổi cấu hình trong cửa sổ được phê duyệt.

Ví dụ cho thấy cách dùng **port state + VLAN + capture** để định vị vấn đề. Không có lý do gì ở đây phải bật `ip_forward` hay sửa route của guest trước.

## 10. Bài tập tự kiểm tra

**Câu 1.** Hai namespace cùng subnet nối vào một Linux bridge không có địa chỉ IP trên bridge. `net.ipv4.ip_forward=0`. Liệu chúng có thể ping nhau không?

**Gợi ý:** Có, nếu bridge/port/VLAN/ARP và endpoint hoạt động; forwarding lớp 2 không phụ thuộc việc bật IP forwarding lớp 3.

**Câu 2.** `bridge fdb show br br0` chưa có MAC của VM-B ngay sau khi VM-B khởi động. Có kết luận VM-B không kết nối được không?

**Gợi ý:** Chưa. FDB động được học từ MAC nguồn của traffic. Cần phát một gói có kiểm soát và bắt ingress; phân biệt entry hệ thống/permanent với entry động.

**Câu 3.** `tap-a` và `tap-b` cùng `master br0`, đều `UP`. Bridge bật `vlan_filtering 1`; `tap-a` là VLAN 30 PVID untagged, `tap-b` là VLAN 40 PVID untagged. Tại sao ARP broadcast từ A không xuất hiện ở B?

**Gợi ý:** Frame vào A được phân loại VLAN 30, port B không nằm trong cùng VLAN 30. Trước khi sửa, xác minh thiết kế mạng có yêu cầu hai endpoint ở cùng VLAN hay không.

**Câu 4.** Capture ở `tap-a` có ARP request, `tap-b` cũng có request nhưng không có reply. Chặng nào đã được chứng minh hoạt động và chặng nào cần đo tiếp?

**Gợi ý:** Frame từ A đã qua bridge đến phía port B. Tiếp theo đo trong guest B và xem IP, interface, ARP/guest firewall; chưa đủ chứng cứ đổ lỗi cho bridge.

**Câu 5.** Một port switch bị STP blocking vì topology có vòng. Có nên ép forwarding để khôi phục kết nối nhanh?

**Gợi ý:** Không sửa theo suy đoán. Blocking có thể là cơ chế chống loop; kiểm tra STP root/topology, đường dự phòng và log. Ép forwarding không kiểm soát có thể gây broadcast storm.

## Ghi nhớ

**Bridge chuyển tiếp theo MAC/VLAN và trạng thái port; router chuyển tiếp theo IP/route.** Muốn chẩn đoán lỗi giữa các giao diện, cần quan sát từ ingress đến egress: port có thuộc đúng bridge không, có forwarding không, VLAN/PVID có khớp không, FDB có học MAC đúng không, và ARP/traffic có đi qua điểm ranh giới hay không. Chỉ sau khi có dấu vết cụ thể mới mở rộng sang firewall, routing, TCP, TLS và HTTP hoặc đề xuất thay đổi cấu hình. Đây là cách khoanh vùng lỗi mạng cục bộ có thể kiểm chứng và lặp lại.
