# Kiểm tra địa chỉ, trạng thái giao diện và thống kê bằng ip

Một máy Linux báo «không truy cập được Internet» sau khi cắm lại cáp. Người vận hành nhìn thấy `UP` trong kết quả `ip link` nên cho rằng card mạng bình thường; đồng nghiệp lại thấy địa chỉ IPv4 trong `ip addr` và kết luận DNS hỏng. Cả hai đều chưa có đủ bằng chứng: **cờ quản trị UP không bảo đảm đường truyền vật lý có carrier**, và **có địa chỉ IP không bảo đảm có tuyến đi/đường về hoặc thiết bị kế tiếp hoạt động**. Ngược lại, bộ đếm `RX dropped` tăng chưa chắc là mất gói trên Internet.

Bài thuộc chương **Chẩn đoán Linux** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là đọc các dữ kiện có thể kiểm chứng từ bộ công cụ **`ip` của iproute2**: địa chỉ, trạng thái lớp liên kết, MTU, giao diện ảo, thống kê nhận/gửi và mối liên hệ tới định tuyến/địa chỉ nguồn. Người học sẽ xây dựng quy trình **quan sát → so sánh → khoanh vùng → xác minh bằng công cụ phù hợp**, không vội thay địa chỉ, route hay firewall theo phỏng đoán.

> **Phạm vi và an toàn:** Các lệnh quan sát trong bài không yêu cầu sửa cấu hình; một số thao tác đọc chi tiết có thể cần quyền tùy môi trường. Địa chỉ `10.20.30.40`, `192.0.2.20`, `198.51.100.20` và `2001:db8:100::20` đều là ví dụ minh họa, trong đó các dải `192.0.2.0/24`, `198.51.100.0/24` và `2001:db8::/32` được dành cho tài liệu. Không sao chép các giá trị đó như địa chỉ gateway thật. Chỉ đọc thông tin máy và mạng có quyền quản trị; không thực hiện `ip link set`, `ip addr add/del`, `ip route replace` hay `ip neigh flush` trong lúc đang thu thập bằng chứng.

## 1. Mục tiêu học tập và ba câu hỏi đầu tiên

Sau bài này, bạn có thể:

1. Tìm đúng giao diện được ứng dụng sử dụng, kể cả khi máy có Ethernet, Wi-Fi, VLAN, VPN, container và nhiều route.
2. Đọc **địa chỉ IPv4/IPv6, prefix, scope, lifetime và cờ trạng thái địa chỉ** bằng `ip address`.
3. Phân biệt **administrative state**, **carrier/lower-layer state** và **operational state** bằng `ip link`.
4. Hiểu cấu trúc `ip -s link`, quan sát RX/TX bytes, packets, errors, dropped và các bộ đếm mở rộng.
5. Tính **delta bộ đếm theo khoảng thời gian**, tránh nhầm counters tích lũy với tốc độ hoặc tỷ lệ mất gói đầu-cuối.
6. Ghép dữ kiện địa chỉ/giao diện với **route thực tế, địa chỉ nguồn, ARP/Neighbor Discovery** để giải thích vì sao kết nối thất bại.
7. Chọn bước đo tiếp theo như `ping`, `ss`, `tcpdump` hoặc log thiết bị **chỉ sau khi biết ip đã chứng minh điều gì**.

Ba câu hỏi khởi đầu luôn là:

- **Máy sẽ gửi qua giao diện nào và dùng địa chỉ nguồn nào?**
- **Giao diện đó đang được bật quản trị hay thật sự có kết nối tới lớp dưới?**
- **Bộ đếm thay đổi như thế nào đúng lúc xảy ra sự cố?**

~~~mermaid
flowchart TD
    A["Triệu chứng không kết nối / kết nối chậm"] --> B["ip -br link\nTìm giao diện, UP/LOWER_UP, MTU"]
    B --> C["ip -br addr / ip addr show\nĐọc IPv4/IPv6 và scope"]
    C --> D["ip route get / ip -6 route get\nXác định dev và src"]
    D --> E["ip -s link ở hai mốc thời gian\nSo RX/TX/drop/error"]
    E --> F{"Bằng chứng đang nghiêng về đâu?"}
    F --> G["Link/driver/VLAN/neighbor"]
    F --> H["Address/route/source/policy"]
    F --> I["Transport/DNS/TLS/HTTP"]
    G --> J["Xác minh bằng capture, logs và phép thử hẹp"]
    H --> J
    I --> J
~~~

**Không phải cứ kiểm theo sơ đồ từ trên xuống là mặc định nguyên nhân nằm ở lớp thấp.** Ví dụ lỗi DNS có thể xảy ra khi link và routing bình thường; mục đích của `ip` là **loại trừ hoặc củng cố từng giả thuyết một cách có chứng cứ**.

## 2. Bộ lệnh ip: xem gì trước, xem gì sau?

`ip` nằm trong bộ **iproute2** trên phần lớn hệ thống Linux. Nó thao tác với thông tin network stack của **network namespace đang chạy lệnh**, không phải tự nhìn xuyên container, VM, router hoặc VPN gateway khác.

| Nhu cầu | Lệnh đọc ưu tiên | Dữ liệu thường thấy |
| --- | --- | --- |
| Danh sách giao diện cô đọng | `ip -br link show` | Tên interface, flags, operational state, MAC |
| Địa chỉ trên tất cả giao diện | `ip -br address show` | IPv4/IPv6 kèm prefix và trạng thái |
| Chỉ IPv4 ở một interface | `ip -4 address show dev enp1s0` | `inet`, prefix, scope, lifetime |
| Chỉ IPv6 ở một interface | `ip -6 address show dev enp1s0` | `inet6`, scope, flags, lifetime |
| Cấu hình link và MTU | `ip link show dev enp1s0` | `UP`, `LOWER_UP`, `NO-CARRIER`, `mtu`, `state` |
| Chi tiết loại link | `ip -d link show dev enp1s0` | VLAN, veth, bond, bridge/tunnel info nếu phù hợp |
| Thống kê RX/TX | `ip -s link show dev enp1s0` | Bytes, packets, errors, dropped và bộ đếm cơ bản |
| Thống kê mở rộng | `ip -s -s link show dev enp1s0` | Các trường bổ sung tùy kernel/driver |
| Route kernel chọn tới IP đích | `ip route get 198.51.100.20` | `dev`, `src`, gateway và route liên quan |
| Route cho IPv6 | `ip -6 route get 2001:db8:100::20` | IPv6 dev, source, next hop |
| Neighbor của link | `ip neigh show dev enp1s0` | ARP/ND và NUD state |

Các ví dụ dùng tên interface **`enp1s0`**, chỉ là tên minh họa. Máy của bạn có thể dùng `ens160`, `eth0`, `wlan0`, `br0`, `bond0`, `veth...`, `wg0` hoặc `tun0`; **không đoán tên interface từ tài liệu**. Lệnh `ip -br` hiển thị dạng ngắn; khi cần chứng cứ chi tiết, chuyển sang dạng đầy đủ.

### Nhận biết cấu trúc lệnh

~~~bash
# Các cách xem ngắn và xem chi tiết:
ip -br link show
ip -br address show
ip address show dev enp1s0
ip link show dev enp1s0
ip -s link show dev enp1s0

# -j xuất JSON phục vụ xử lý có cấu trúc; -p dễ đọc hơn:
ip -j -p address show dev enp1s0
ip -j -p -s link show dev enp1s0

# -o in một địa chỉ trên một dòng, phù hợp đối chiếu thủ công:
ip -o address show dev enp1s0
~~~

**JSON không làm dữ kiện chính xác hơn**, chỉ giúp giảm lỗi phân tích văn bản khi công cụ phiên bản phù hợp. Kiểu field và độ đầy đủ của đầu ra có thể thay theo iproute2/kernel, nên script tự động phải kiểm phiên bản và thiếu field. Một số cấu trúc `linkinfo` chỉ xuất hiện với `-d` hoặc ở loại interface tương ứng.

## 3. Bắt đầu từ giao diện thật, không bắt đầu từ DNS

Một máy có nhiều interface dễ khiến phép thử đo nhầm đường đi:

~~~text
Ví dụ giả định của: ip -br link show

lo         UNKNOWN        00:00:00:00:00:00 <LOOPBACK,UP,LOWER_UP>
enp1s0     UP             02:11:22:33:44:55 <BROADCAST,MULTICAST,UP,LOWER_UP>
enp2s0     DOWN           02:11:22:33:44:66 <NO-CARRIER,BROADCAST,MULTICAST,UP>
wg0        UNKNOWN        <POINTOPOINT,NOARP,UP,LOWER_UP>
br-app     UP             02:aa:bb:cc:dd:ee <BROADCAST,MULTICAST,UP,LOWER_UP>
~~~

Đây là **bản minh họa cô đọng**, không cam kết đúng thứ tự các cột/cờ trên mọi phiên bản iproute2. Các điểm cần đọc:

- **`lo`** là loopback. `state UNKNOWN` trên loopback **không có nghĩa loopback hỏng**.
- **`enp1s0`** có `UP` và `LOWER_UP`: được bật quản trị và lớp dưới báo carrier/hoạt động theo ý nghĩa của interface đó.
- **`enp2s0`** có `UP` nhưng lại `NO-CARRIER` và `state DOWN`: card được bật nhưng **không có carrier được báo**.
- **`wg0`** là giao diện tunnel WireGuard minh họa: `state UNKNOWN` có thể là bình thường; trạng thái link không chứng minh tunnel handshake/peer reachability.
- **`br-app`** là bridge; `UP` trên bridge không nói mọi port/thành viên đều chuyển tiếp và không bị VLAN/STP chặn.

### Lọc theo interface không phải route của một ứng dụng

Nếu chỉ xem `enp1s0` vì nó có IP, bạn có thể bỏ qua việc **route đến dịch vụ đi qua VPN `wg0`**. Hãy xác định giao diện được kernel chọn:

~~~bash
# Thay địa chỉ đích bằng endpoint thực tế trong phiên được phép:
ip route get 198.51.100.20
ip -6 route get 2001:db8:100::20
~~~

Một route chỉ có giá trị tại **thời điểm và namespace đang truy vấn**. Policy routing, VRF, mark, source, port, tunnel hoặc container có thể khiến process chọn đường khác so với phép `ip route get` mặc định; những trường hợp này cần thêm điều kiện và bằng chứng socket/packet.

## 4. Đọc đầy đủ ip address: địa chỉ, prefix, scope và lifetime

Lệnh:

~~~bash
ip address show dev enp1s0
ip -4 address show dev enp1s0
ip -6 address show dev enp1s0
~~~

Một ví dụ IPv4 giả định:

~~~text
2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP group default qlen 1000
    link/ether 02:11:22:33:44:55 brd ff:ff:ff:ff:ff:ff
    inet 10.20.30.40/24 brd 10.20.30.255 scope global dynamic enp1s0
       valid_lft 3200sec preferred_lft 3200sec
~~~

Giải thích:

| Thành phần | Ý nghĩa đúng | Câu hỏi chẩn đoán |
| --- | --- | --- |
| `inet 10.20.30.40/24` | IPv4 được gán, prefix dài 24 bit | Có đúng subnet/gateway thiết kế không? |
| `brd 10.20.30.255` | Broadcast IPv4 theo cấu hình trên link | Có cấu hình prefix/broadcast bất thường không? |
| `scope global` | Scope địa chỉ theo kernel, **không khẳng định IP này công khai trên Internet** | Địa chỉ dùng được ở phạm vi nào? |
| `dynamic` | Dấu hiệu địa chỉ được quản lý/không tĩnh theo cơ chế tương ứng | Lease/DHCP/network manager có sự kiện thay đổi không? |
| `valid_lft 3200sec` | Lifetime còn hợp lệ theo hệ thống | Địa chỉ có sắp hết hạn không? |
| `preferred_lft 3200sec` | Khoảng địa chỉ còn được ưu tiên khi chọn làm nguồn | Có đổi source address do địa chỉ deprecated không? |

Địa chỉ `10.20.30.40` là **private IPv4** nhưng kernel vẫn hiển thị `scope global` vì scope của Linux **không đồng nghĩa địa chỉ Internet-public**. Một interface có thể có **nhiều IPv4 addresses**; không được suy rằng ứng dụng chắc dùng địa chỉ đầu tiên trong `ip addr`.

### Prefix không đồng nghĩa default route

Với `10.20.30.40/24`, mạng cùng subnet trong ví dụ là `10.20.30.0/24`. Nhưng **default gateway không nằm trong dòng `inet`**; đọc bằng:

~~~bash
ip -4 route show
ip -4 route get 198.51.100.20
~~~

Địa chỉ đúng chưa chứng minh gateway đúng, ARP hoạt động, firewall cho phép hoặc Internet reachable. Tương tự, **không có IPv4 trên interface vật lý** chưa chắc sai: IP có thể được đặt trên **bridge, VLAN subinterface, bond, PPP/VPN** hoặc trong namespace/container khác.

### Các scope thường gặp

| Scope | Ví dụ | Điểm cần hiểu |
| --- | --- | --- |
| `host` | `127.0.0.1/8` hoặc loopback | Chỉ host cục bộ |
| `link` | IPv4 link-local `169.254.0.0/16`, IPv6 `fe80::/10` | Phạm vi link; cần đúng interface với IPv6 link-local |
| `global` | `10.20.30.40/24` hoặc một IPv6 GUA/ULA tùy thông tin | Scope của kernel, không tự bảo đảm định tuyến WAN |

Trên IPv4, `169.254.x.x` có thể xuất hiện khi cơ chế tự cấu hình link-local được dùng; **không tự coi là DHCP lỗi** nếu hệ thống được thiết kế để dùng link-local. Cần biết yêu cầu mạng và trạng thái dịch vụ.

## 5. IPv6: nhiều địa chỉ trên cùng một interface là chuyện bình thường

Một giao diện Linux có thể đồng thời có IPv6 **link-local**, **Global Unicast Address (GUA)**, **Unique Local Address (ULA)** và **temporary/privacy address**. Mỗi địa chỉ có scope, trạng thái và lifetime riêng; việc thấy một `inet6` không đủ khẳng định IPv6 Internet hoạt động.

~~~bash
ip -6 address show dev enp1s0
ip -br -6 address show dev enp1s0
ip -6 route get 2001:db8:100::20
~~~

Ví dụ giả định:

~~~text
inet6 2001:db8:100::40/64 scope global dynamic mngtmpaddr
   valid_lft 7200sec preferred_lft 3600sec
inet6 2001:db8:100::f00d/64 scope global temporary dynamic
   valid_lft 5000sec preferred_lft 1800sec
inet6 fe80::211:22ff:fe33:4455/64 scope link
   valid_lft forever preferred_lft forever
~~~

Các ý nghĩa quan trọng:

- **`scope link`** ở IPv6 `fe80::/10`: địa chỉ link-local, thường dùng Neighbor Discovery và default router trên cùng link. Muốn liên hệ cụ thể, thường cần chọn đúng interface/zone.
- **`scope global`** có thể gắn GUA hoặc ULA tùy loại/nguồn; đừng coi riêng chữ «global» là bằng chứng Internet định tuyến được.
- **`temporary`**: địa chỉ tạm dùng cho privacy theo chính sách hệ điều hành; không nhất thiết được ứng dụng chọn. Source selection còn phụ thuộc route, policy và socket.
- **`mngtmpaddr`**: cờ quản lý địa chỉ tạm trên một số cấu hình/kernel; **không** tự nói traffic đang dùng địa chỉ nào.
- **`valid_lft`**: sau khi hết hạn phù hợp, địa chỉ không còn hợp lệ theo quản lý địa chỉ.
- **`preferred_lft`**: khi bằng 0, địa chỉ có thể trở thành **deprecated** và ít được ưu tiên cho kết nối mới; kết nối hiện hữu có thể còn dùng theo semantics stack.

### Tentative, dadfailed, deprecated

| Trạng thái/cờ | Ý nghĩa thực hành | Phép đo tiếp theo |
| --- | --- | --- |
| `tentative` | Địa chỉ đang qua giai đoạn **Duplicate Address Detection (DAD)**; chưa chắc sử dụng bình thường | Xem IPv6 Neighbor Solicitation, sự kiện quản lý mạng và trạng thái sau một khoảng |
| `dadfailed` | DAD báo trùng/xung đột hoặc không hoàn tất theo cách kernel phản ánh | Kiểm log IPv6/ND, địa chỉ và thiết bị trên cùng link |
| `deprecated` | Địa chỉ không còn preferred, nhưng có thể vẫn valid | Kiểm nguồn được chọn bằng `ip -6 route get` và log socket |
| `temporary` | Địa chỉ privacy được tạo theo chính sách | Kiểm xem service/ACL có phụ thuộc source IPv6 ổn định không |
| `dynamic` | Địa chỉ do cơ chế cấp/phân phối động theo ngữ cảnh | Đối chiếu RA/SLAAC/DHCPv6 và network manager |

Nếu `ip -6 addr` có GUA nhưng `ip -6 route get` báo unreachable, hướng điều tra là **route/default router, RA, policy route**, không phải lỗi TLS của đích. Nếu có route nhưng next-hop `fe80::1` không resolve được, xem **Neighbor Discovery (NS/NA), VLAN/L2 và ICMPv6 policy**.

**Đừng xóa IPv6 vì máy «có quá nhiều địa chỉ».** Nhiều địa chỉ là hành vi bình thường của IPv6; vấn đề là địa chỉ nào đang được dùng làm nguồn, có route phù hợp và có phản hồi hay không.

## 6. ip link: UP, LOWER_UP, NO-CARRIER và state khác nhau thế nào?

Một dòng điển hình:

~~~text
2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP mode DEFAULT group default qlen 1000
    link/ether 02:11:22:33:44:55 brd ff:ff:ff:ff:ff:ff
~~~

| Phần hiển thị | Cách đọc | Cạm bẫy |
| --- | --- | --- |
| **Flag `UP`** | Interface được bật ở tầng quản trị (`IFF_UP`) | Không bảo đảm cáp, Wi-Fi association hoặc next hop thực sự tốt |
| **Flag `LOWER_UP`** | Lớp liên kết bên dưới báo đang hoạt động (`IFF_LOWER_UP`) | Không bảo đảm DHCP, IP, gateway, VLAN, DNS hoặc Internet |
| **`NO-CARRIER`** | Kernel/driver báo không có carrier theo semantics interface | Cần kiểm dây, switch port, transceiver, Wi-Fi association hoặc loại interface |
| **`state UP/DOWN/DORMANT/UNKNOWN`** | Operational state theo netdevice/kernel | `UNKNOWN` bình thường trên vài interface ảo/loopback |
| **`mtu 1500`** | IP MTU cấu hình của interface trong ngữ cảnh thường gặp | Không tự bằng **path MTU** qua VPN/PPPoE/tunnel |
| **`qdisc fq_codel`** | Queueing discipline gắn với interface | Không phải giá trị packet loss hay tốc độ hiện tại |
| **`qlen 1000`** | Độ dài tx queue cấu hình trong một số trường hợp | Không phải số packet hiện đang queue |
| **`link/ether`** | Địa chỉ lớp 2 ở điểm quan sát | Không phải IP source hoặc MAC của server Internet |
| **`BROADCAST, MULTICAST`** | Các khả năng/tính chất của link | Không xác nhận broadcast/multicast thực sự qua mọi VLAN |

### Bốn trạng thái thường bị nhầm

~~~text
Trường hợp A — Đã bật và có carrier:
  <UP,LOWER_UP> state UP

Trường hợp B — Đã bật nhưng không có carrier:
  <NO-CARRIER,UP> state DOWN

Trường hợp C — Bị tắt ở mức quản trị:
  <BROADCAST,MULTICAST> state DOWN
  (không có flag UP)

Trường hợp D — Interface ảo/loopback:
  <LOOPBACK,UP,LOWER_UP> state UNKNOWN
  (UNKNOWN có thể là bình thường)
~~~

Không áp dụng mô hình Ethernet vật lý nguyên xi cho **VPN tunnel, loopback, veth, bridge, bond và VLAN interface**. Ví dụ một tunnel có `LOWER_UP` không chứng minh peer VPN đã handshake, còn một interface bond có `state UP` không bảo đảm mọi slave đều khỏe.

### Link UP vẫn có thể không tới được gateway

Các khả năng:

1. NIC có carrier nhưng **switch port đang ở VLAN không phù hợp**.
2. Host có địa chỉ nhưng subnet/prefix hoặc gateway bị cấu hình nhầm.
3. Link-layer neighbour **ARP/ND không resolve**, hoặc security policy chặn.
4. Firewall hoặc route/policy routing làm packet không đi đường mà bạn nghĩ.
5. Đường return path khác hoặc NAT/firewall stateful chặn phản hồi.

Do đó hãy đọc tiếp `ip route get`, `ip neigh` và counters đúng lúc lỗi, thay vì đưa ra quyết định chỉ từ `state UP`.

### Phân biệt link status với tốc độ, duplex và lỗi vật lý

`ip link` cung cấp trạng thái netdevice, địa chỉ và MTU, **không** phải mọi thông số PHY. Để xác minh speed/duplex/FEC hoặc driver-specific NIC counters trên thiết bị thật, thường cần **`ethtool`, log kernel, switch port telemetry** hoặc công cụ phần cứng; đó là **bước kiểm tiếp theo**, không phải thông tin mà `ip link` đã tự chứng minh.

Một `NO-CARRIER` trên NIC Ethernet gợi ý kiểm L1/L2, nhưng trước khi thay cáp hãy xem có đúng port/namespace, interface có bị admin down và switch có liên kết không. Tránh tắt/bật interface mạng dùng SSH từ xa khi chưa có đường quản trị dự phòng.

## 7. ip -s link: cách đọc thống kê RX và TX

`ip -s link show dev enp1s0` hiển thị các **bộ đếm tích lũy do network stack/driver báo** cho interface đang xem. Chúng thường được lấy từ cấu trúc thống kê giao diện của Linux (ví dụ `rtnl_link_stats64`), nhưng nội dung/ý nghĩa chi tiết của một số counter tùy loại device và driver.

~~~bash
ip -s link show dev enp1s0
ip -s -s link show dev enp1s0
~~~

Đầu ra dạng minh họa:

~~~text
2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP
    link/ether 02:11:22:33:44:55 brd ff:ff:ff:ff:ff:ff
    RX: bytes       packets  errors  dropped  missed  mcast
        1250000000  850000   3       122      0       1200
    TX: bytes       packets  errors  dropped  carrier collsns
        625000000   570000   0       4        0       0
~~~

**RX** là phía nhận của interface; **TX** là phía gửi. Các số ở đây **không phải một lần đo trong 1 giây**, mà là các counter tích lũy trong vòng đời thống kê hiện tại. Đừng hiểu `RX bytes 1.250.000.000` là tốc độ `1,25 GB/s` hoặc `dropped 122` nghĩa là mạng vừa mất 122 packet của request đang điều tra.

| Counter | Ý nghĩa tổng quát | Điều cần tránh suy diễn |
| --- | --- | --- |
| **RX bytes** | Tổng byte nhận được ghi nhận ở tầng/cách đếm của netdevice | Không phải tổng ứng dụng nhận hay tốc độ hiện tại |
| **RX packets** | Tổng số packet RX mà interface/driver thống kê | Không tự là số UDP messages, HTTP requests hay gói WAN |
| **RX errors** | Một nhóm lỗi nhận đã được báo theo định nghĩa kernel/driver | Không mặc định tất cả do CRC hoặc dây cáp |
| **RX dropped** | Packet bị bỏ ở các bước nhận theo semantics của device/stack | Không tự là packet loss đầu-cuối; có loại drop không phải lỗi vật lý |
| **RX missed** | Các packet không được thiết bị/driver nhận theo loại counter hỗ trợ | Có thể bằng 0/không báo dù tồn tại bottleneck khác |
| **RX multicast** | Packet multicast RX được ghi nhận | Multicast tăng không tự là attack |
| **TX bytes/packets** | Byte/packet gửi được ghi nhận | Không chứng minh packet tới đích hay đã ACK ở TCP |
| **TX errors** | Lỗi phát được netdevice báo | Một số drop ở queue/policy được đếm khác |
| **TX dropped** | Packet bị bỏ trong quá trình truyền theo semantics counter | Không xác định chính xác nơi hoặc lý do chỉ từ số tổng |
| **TX carrier/collisions** | Bộ đếm liên quan trạng thái carrier/va chạm ở một số loại thiết bị | Có thể vô nghĩa/luôn 0 trên full-duplex hoặc interface ảo |

### Một interface có RX packets tăng là chắc đã nhận từ Internet?

Không. RX có thể gồm **broadcast, multicast, ARP/ND, quản trị mạng, traffic từ mạng nội bộ** hoặc nhiều luồng không liên quan. Với `veth`, `br0`, `tun0`, `lo`, RX/TX có semantics của thiết bị ảo. Để nói một dịch vụ cụ thể có data, cần **lọc packet theo 5-tuple và phân tích transport**, không chỉ nhìn counter tổng.

### RX dropped và RX errors khác nhau

- **Errors** thường bao gồm các lỗi xử lý khung/packet mà netdevice báo theo tiêu chí kỹ thuật, có thể kéo theo counters con như CRC, frame, length hoặc FIFO tùy driver.
- **Dropped** có thể bao gồm việc packet được nhận nhưng bị bỏ trước khi lên stack/các nhánh thích hợp, hoặc các hiện tượng đặc thù thiết bị; **không luôn đại diện lỗi đường truyền**.
- Một thiết bị có thể báo counters từ software path và **không phản ánh đầy đủ hardware offload** hoặc drop trong switch/router trước host.

Khi thấy tăng, bước tiếp không nhất thiết là thay dây. Cần xác định **counter nào tăng, ở interface nào, cùng lúc với traffic nào**, rồi kết hợp driver-specific counters (`ethtool -S` khi có quyền), `ip -s -s link`, kernel logs và capture tại đúng chặng.

## 8. Đo delta theo thời gian: từ counter tích lũy đến bằng chứng

Một snapshot `ip -s link` **không có đơn vị «mỗi giây»**. Bạn cần ít nhất hai mẫu tại cùng interface và trong một khoảng đo rõ ràng.

~~~text
Mốc T0 = 12:00:00
  RX bytes   = 10,000,000
  RX packets = 200,000
  RX errors  = 2
  RX dropped = 100
  TX packets = 150,000

Mốc T1 = 12:00:10 (10 giây sau)
  RX bytes   = 11,250,000
  RX packets = 200,500
  RX errors  = 5
  RX dropped = 104
  TX packets = 150,450
~~~

Các phép tính minh họa:

\[
\Delta RX_{\text{bytes}} = 11\,250\,000-10\,000\,000=1\,250\,000\ \text{B}
\]

\[
\text{RX throughput xấp xỉ} =
\frac{1\,250\,000\times 8}{10}
=1\,000\,000\ \text{bit/s}=1\ \text{Mb/s}
\]

\[
\Delta RX_{\text{packets}}=500,\quad
\Delta RX_{\text{errors}}=3,\quad
\Delta RX_{\text{dropped}}=4,\quad
\Delta TX_{\text{packets}}=450
\]

**Diễn giải đúng:** trong 10 giây, interface đã ghi tăng 1.250.000 byte RX, 500 packets RX, 3 RX errors và 4 RX drops. Thời điểm này có dấu hiệu cần kiểm ở RX; **không được nói «ứng dụng mất 4/500 packet»**. Denominator của counter received và dropped tùy semantics device, các counter có thể tính theo các điểm khác nhau và mẫu chứa traffic của nhiều dịch vụ.

### Phép lấy mẫu read-only đơn giản

~~~bash
# Ghi timestamp và counters hai lần, không reset bộ đếm.
date -Is
ip -s link show dev enp1s0

# Đợi một khoảng có ghi chú rõ, ví dụ 10 giây, rồi đọc lại:
sleep 10
date -Is
ip -s link show dev enp1s0
~~~

`sleep` ở đây chỉ tạo khoảng quan sát, không thay đổi mạng. Nếu cần dữ liệu máy đọc, dùng `ip -j -s link show dev enp1s0` và công cụ xử lý **đã được kiểm về schema** để tính delta; không cần viết script quét cả mạng sản xuất.

### Các trường hợp delta âm hoặc vô lý

Nếu counter ở T1 **nhỏ hơn T0**, không mặc định thiết bị vừa «nhận số packet âm». Có thể interface được tạo lại, driver reset counters, host reboot, counter wrap (ít gặp hơn với 64-bit), tên interface trùng với một thiết bị mới, hoặc có lỗi parsing/đồng hồ. Kiểm **boot time, link event logs, ifindex, net namespace, tên interface** và tình trạng counters. Nếu interface biến mất rồi tạo lại, phép trừ đơn giản không còn có ý nghĩa.

### So counter cùng chặng chứ không trừ tùy tiện các interface khác nhau

Một packet IPv4 gửi từ `enp1s0` có thể đi qua `br0`, `veth0`, `wg0` hoặc router; một gói có thể bị **encapsulate**, clone, offload hoặc đếm theo nghĩa khác tại từng netdevice. Vì vậy không lấy `RX_packets(enp1s0) − TX_packets(wg0)` để suy ra chắc chắn «packet loss ở VPN» khi chưa biết packet path và counter semantics. Dùng **capture theo flow** và logs để ghép.

## 9. Giao diện VLAN, bridge, bond, veth, VPN và network namespace

`ip link` không chỉ liệt kê card Ethernet vật lý. Trong máy chạy Docker/Kubernetes, máy ảo hoặc VPN, đường mạng của một process có thể đi qua **nhiều netdevices lồng nhau**. Nếu nhìn sai interface, counter vẫn tăng nhưng không liên quan flow đang điều tra.

~~~bash
# Danh sách link và chi tiết loại giao diện:
ip -d link show
ip -d link show dev enp1s0

# Xem địa chỉ từng interface, kể cả bridge/bond/tunnel:
ip -br address show

# Xem interface được gắn vào master nào trong output:
ip link show

# Liệt kê tên network namespace do ip netns quản lý (nếu có):
ip netns list
~~~

Không phải mọi namespace/container được phát hiện từ `ip netns list`: công cụ chỉ liệt kê các namespace đã được đặt tên/quản lý theo cơ chế của iproute2; namespace do container runtime nắm giữ có thể không xuất hiện ở đó. Bản thân `ip addr` **chỉ đọc namespace hiện tại**. Không kết luận «container không có IP» khi mới xem host namespace.

### Các dạng interface và dấu hiệu trong ip

| Loại interface | Dấu hiệu thường gặp | Điều cần kiểm riêng |
| --- | --- | --- |
| **VLAN subinterface** | `enp1s0.120@enp1s0`, `vlan id 120` trong `ip -d link` | Interface cha, VLAN tag, VLAN trunk allowed, địa chỉ có nằm trên subinterface đúng không |
| **Bridge** | `br-app`, các port có `master br-app` | IP thường đặt trên bridge, thành viên port, forwarding/VLAN/STP |
| **Bond/team** | `bond0`, slave interfaces có `master bond0` | Link state của từng slave, active slave/mode, switch LACP/port-channel |
| **veth pair** | `veth...@ifN`, peer phía namespace khác | Đúng netns, veth peer, bridge master, pod/container interface |
| **VPN/tunnel** | `wg0`, `tun0`, `gre1`, `vxlan...` | Route, peer/handshake, encapsulation MTU, tunnel return path |
| **Loopback** | `lo`, `127.0.0.1`, `::1` | Chỉ giao tiếp nội bộ host/namespace |
| **VRF** | `vrf-blue` hoặc master VRF/route table riêng | Route lookup và socket có gắn VRF/policy phù hợp không |

### Ví dụ đọc VLAN

~~~text
Ví dụ rút gọn: ip -d link show dev enp1s0.120

5: enp1s0.120@enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP>
    mtu 1500 state UP
    link/ether 02:11:22:33:44:55
    vlan protocol 802.1Q id 120
~~~

Nếu ứng dụng đi qua VLAN 120, thống kê của `enp1s0` là counters của interface cha ở một lớp, còn `enp1s0.120` phản ánh đường VLAN 120 theo semantics device. Không phải lúc nào hiệu giữa hai counters là số packet thuộc các VLAN khác do hardware filtering, offload và cách driver đếm. Để chứng minh VLAN mismatch, cần switch/router VLAN table, packet captures và log theo cổng ở đúng chặng.

### Ví dụ đọc bridge

~~~text
ip -br address show
  enp1s0   UP              (không có IPv4 ở interface vật lý)
  br-app   UP              10.20.30.40/24

ip link show dev enp1s0
  ... master br-app ...
~~~

Đây có thể là cấu hình **hoàn toàn đúng**: IP nằm trên bridge và physical NIC là thành viên. Không tự thêm IPv4 lên `enp1s0` chỉ vì nó không có `inet`. Thao tác thay địa chỉ sai có thể tạo duplicate IP/ARP flux hoặc gián đoạn networking của host.

### Đọc network namespace được cấp quyền

Trong một máy lab đã cấp quyền, nếu namespace có tên `app-ns`:

~~~bash
# Đây là lệnh chỉ đọc trong namespace đã tồn tại:
ip -n app-ns -br address show
ip -n app-ns -br link show
ip -n app-ns route get 198.51.100.20
~~~

`-n app-ns` chuyển **ngữ cảnh đọc** sang namespace có tên; nó không có tác dụng xem mọi container một cách tự động. Trên môi trường Kubernetes hoặc máy có nhiều tenant, truy cập namespace có thể yêu cầu đặc quyền và quy trình riêng; **không quét namespaces của tenant khác** khi không được phép.

## 10. Liên kết address, link, route và địa chỉ nguồn

Muốn hiểu vì sao một request kết nối sai, hãy phân biệt bốn dữ kiện:

1. **Address:** IP nào được gán trên interface/namespace?
2. **Link:** interface đó được bật và lớp dưới có dấu hiệu hoạt động không?
3. **Route:** kernel sẽ đưa packet tới next hop/giao diện nào?
4. **Source selection:** source IP nào được chọn cho packet và ứng dụng có bind địa chỉ khác không?

~~~bash
# Đọc đầy đủ các địa chỉ:
ip -br address show

# Default routes và các tuyến cụ thể:
ip -4 route show
ip -6 route show

# Kết quả tra route kernel cho một destination:
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:100::20

# Rules policy routing, nếu hệ thống không dùng main table đơn thuần:
ip rule show
ip -6 rule show

# Neighbor state ở interface liên quan:
ip neigh show dev enp1s0
~~~

Ví dụ route lookup giả định:

~~~text
198.51.100.20 via 10.20.30.1 dev enp1s0 src 10.20.30.40
    cache
~~~

Diễn giải:

- **Destination `198.51.100.20`**: địa chỉ mà ta hỏi kernel sẽ gửi tới.
- **`via 10.20.30.1`**: next-hop/gateway IPv4 theo tuyến được chọn.
- **`dev enp1s0`**: interface egress được chọn.
- **`src 10.20.30.40`**: source được kernel đề xuất cho lookup này.
- **`cache`** hoặc các trường phụ: tùy phiên bản/cách hiển thị; không phải bảo đảm DNS/Internet hoạt động.

Điều này **không chứng minh** router `10.20.30.1` reachable, ARP thành công, firewall chấp nhận flow hoặc server có route trả về. Route lookup là **quyết định cục bộ về hướng gửi**, cần đối chiếu với packet thực và lỗi của ứng dụng.

### Máy nhiều IPv4/IPv6 source

Nếu host có nhiều địa chỉ trên một interface hoặc nhiều NIC, source IP thực có thể khác kỳ vọng vì:

- Destination route và địa chỉ nguồn được kernel chọn theo policy.
- Ứng dụng **bind source IP/interface** trước khi kết nối.
- Policy routing, VRF, mark, cgroup/net namespace, VPN hoặc container NAT.
- IPv6 temporary address, preferred/deprecated lifetime và source-selection policy.

Khi có quyền, có thể kiểm route cho một source rõ ràng:

~~~bash
# So route khi đưa ra source cụ thể trong phép lookup:
ip route get 198.51.100.20 from 10.20.30.40

# IPv6 tương tự (địa chỉ source ở đây chỉ minh họa):
ip -6 route get 2001:db8:100::20 from 2001:db8:100::40
~~~

Không bắt buộc kết quả có ích nếu source không thuộc host hoặc policy phức tạp. Trường `src` trong route lookup **không tự bảo đảm** một process đã dùng source đó; để xác minh phải xem socket endpoints (ví dụ `ss`) hoặc packet capture.

### ip neigh: link có carrier nhưng next hop không tới

~~~bash
ip neigh show dev enp1s0
ip -6 neigh show dev enp1s0
~~~

Ví dụ:

~~~text
10.20.30.1 dev enp1s0 lladdr 02:aa:bb:cc:dd:ee REACHABLE
10.20.30.99 dev enp1s0 INCOMPLETE
~~~

Các trạng thái Neighbor Unreachability Detection (NUD) có thể bao gồm `REACHABLE`, `STALE`, `DELAY`, `PROBE`, `INCOMPLETE`, `FAILED` hoặc `PERMANENT`. **`STALE` không tự là lỗi**: entry có thể cần tái kiểm reachability lần sử dụng tiếp theo. `INCOMPLETE/FAILED` đi kèm gói không tới next hop gợi ý vấn đề ARP/ND, VLAN/L2, ACL hoặc gateway; cần capture ARP/ICMPv6 và switch logs.

**Không flush neighbor cache** để «thử» trong mạng sản xuất khi chưa có phê duyệt; điều đó có thể làm các flow khác phải resolve lại và gây gián đoạn.

## 11. Theo dõi giao diện thay đổi trong lúc xảy ra sự cố

Ảnh chụp `ip link` sau sự cố có thể cho thấy `state UP` dù link đã flap nhiều lần trước đó. Khi sự cố tái hiện được và có quyền, có thể quan sát **sự kiện mới** bằng `ip monitor`:

~~~bash
# Quan sát sự kiện link/address/route mới trong cửa sổ tối đa 20 giây:
# Đây là lệnh read-only; không tự thay đổi link hoặc route.
timeout 20s ip monitor link address route
~~~

Nếu hệ thống không có GNU `timeout`, chạy `ip monitor link address route` trong terminal giám sát và dừng thủ công sau cửa sổ đã thống nhất. `ip monitor` thường dùng netlink để nhận **sự kiện từ lúc bắt đầu theo dõi**, **không phải nhật ký lịch sử**. Một lần không thấy event trong 20 giây không loại trừ việc link flap ngoài thời gian đó.

Các sự kiện cần ghép theo giờ:

| Sự kiện quan sát | Giả thuyết cần kiểm | Đối chứng |
| --- | --- | --- |
| Interface chuyển `LOWER_UP → NO-CARRIER` | Carrier mất, cáp/Wi-Fi/switch/driver hoặc loại link liên quan | Switch port logs, journal/kernel messages, physical path |
| IPv4 address mất/được gán mới | DHCP/NetworkManager/systemd-networkd/config change | Lease events, service logs, route lookup sau sự kiện |
| IPv6 address trở thành deprecated/dadfailed | IPv6 RA/DAD/lifetime/source-selection issue | ICMPv6 NS/NA, router events, `ip -6 route get` |
| Route đổi sang VPN/alternative NIC | Policy route, VPN reconnect, metric changes | `ip route get` tại lúc sự cố, socket/source, packet capture |
| Interface veth/tunnel biến mất/tạo lại | Container restart, VPN lifecycle hoặc netns movement | Orchestrator/service logs, ifindex và connection timestamps |
| RX/TX counters reset | Interface/driver lifecycle, reboot hoặc thống kê bị reset | Boot time, ifindex, logs, đồng hồ mẫu |

Mối liên hệ thời gian không tự chứng minh quan hệ nhân quả. Ví dụ interface bounce đúng lúc service timeout **gợi ý** cần kiểm link, nhưng cũng có thể container restart là hệ quả của app crash. Dùng **log control plane và packet events** để kiểm chuỗi nguyên nhân.

## 12. Từ thống kê ip sang công cụ đo tiếp theo

`ip` rất hữu ích cho **cấu hình quan sát được và counters của host**, nhưng không đọc trực tiếp:

- TCP retransmission sequence, congestion window, TLS handshake hoặc HTTP status của một request.
- Mọi switch/router firewall drop dọc Internet.
- Tốc độ/duplex/CRC chi tiết của mọi NIC nếu driver không đưa vào thông tin chung.
- Tên DNS server thực ứng dụng dùng, HTTP proxy, gRPC deadline hay log handler.

Lựa chọn bổ trợ theo bằng chứng:

| Dữ kiện từ `ip` | Câu hỏi kế | Công cụ/nguồn bổ trợ có thể dùng |
| --- | --- | --- |
| `NO-CARRIER`/link flap | Cáp/switch/PHY/driver hay Wi-Fi association? | `ethtool`, kernel `journalctl`, switch counters, wireless telemetry |
| `UP, LOWER_UP`; có IP nhưng gateway `FAILED` | ARP/ND đến gateway có qua link không? | `tcpdump` ARP/ICMPv6, switch VLAN/port logs |
| Đúng link/IP nhưng `route get` chọn đường bất ngờ | Policy route, VPN/VRF/source nào quyết định? | `ip rule`, routing tables/VRF, application socket metadata |
| RX errors tăng | Lỗi receive nằm ở PHY/driver, queue hay offload? | `ethtool -S`, switch physical error counters, kernel logs |
| RX dropped tăng | Drop có cùng thời điểm/lưu lượng với lỗi app? | Driver/queue counters, interface capture, kernel drops, application metrics |
| Link thống kê ổn nhưng DNS lookup timeout | DNS query/resolver có thực đi/đáp không? | `resolvectl`/resolver logs, `dig`, pcap DNS |
| Link/counters ổn, TCP chậm | SYN/SYN-ACK, retransmit, recv window? | `ss -ti`, `tcpdump`/Wireshark, server/network logs |
| TCP/TLS thiết lập tốt, API chậm | Server/proxy/backend xử lý bao lâu? | TLS/HTTP trace, app/proxy logs, request ID |

**Không suy rằng counters «không có lỗi» chứng minh đường truyền tốt toàn tuyến.** Host có thể gửi packet ra NIC (`TX packets` tăng) nhưng gateway drop, route bị lệch, remote firewall chặn hoặc server không phản hồi. Ngược lại, RX drops ở một NIC có thể tồn tại song song với dịch vụ vẫn hoạt động bình thường; cần quan sát **đúng thời điểm và đúng flow**.

## 13. Tám tình huống chẩn đoán với lệnh ip

### Ca A — Interface có cờ UP nhưng cáp/switch port chưa có carrier

**Triệu chứng giả định:** sau khi chuyển server sang switch mới, truy cập SSH qua `enp2s0` mất, các process vẫn chạy. Người trực ca thấy chữ `UP` và nói card mạng không có lỗi.

~~~text
ip link show dev enp2s0:
    <NO-CARRIER,BROADCAST,MULTICAST,UP> mtu 1500 state DOWN

ip -4 address show dev enp2s0:
    inet 10.20.40.20/24 scope global enp2s0
~~~

**Đọc đúng:** `UP` chỉ là trạng thái quản trị; `NO-CARRIER` và `state DOWN` cho thấy lớp dưới **không báo carrier** vào thời điểm đọc. Địa chỉ vẫn còn là chuyện bình thường, không nói có dây/link thành công.

**Bước tiếp:** xác định NIC vật lý/port switch tương ứng, kiểm cáp/transceiver, switch port state, log kernel và driver/PHY theo quyền. Không đổi DNS, không xóa IP, không tắt/bật interface qua SSH nếu đó là đường quản trị duy nhất.

**Điều chưa khẳng định:** nguyên nhân là cáp hỏng; `NO-CARRIER` có thể liên quan switch port disabled, interface ảo, driver hoặc thiết bị kế cận.

### Ca B — Link hoạt động, địa chỉ IPv4 còn nhưng gateway không thể ARP

**Triệu chứng:** ứng dụng kết nối ra subnet khác timeout. `ip -br link` hiện `enp1s0 UP`, `ip -4 addr` có `10.20.30.40/24`.

~~~text
ip -4 route get 198.51.100.20:
    198.51.100.20 via 10.20.30.1 dev enp1s0 src 10.20.30.40

ip neigh show dev enp1s0:
    10.20.30.1 dev enp1s0 FAILED
~~~

**Nhận định:** link-level carrier đang báo tốt nhưng next hop IPv4 **không được giải quyết reachability** theo neighbor cache. Cần kiểm ARP request/reply, VLAN tag/bridge, gateway IP, switch port ACL và tình trạng gateway. Cũng có thể cache cũ hiện FAILED trong khi route vừa đổi; xem gói ARP thực tế và timestamp.

**Không nên làm:** thêm static ARP entry hoặc đổi default route chỉ để «thử», khi chưa biết VLAN/gateway nào đúng. Đó là thay đổi có tác động tới toàn bộ lưu lượng.

### Ca C — DHCP renew khiến địa chỉ hoặc route biến mất trong vài giây

**Triệu chứng:** mỗi vài giờ dịch vụ TCP có một khoảng `No route to host` ngắn, sau đó tự hồi phục. Một snapshot sau sự cố cho thấy `UP, LOWER_UP`, IP hợp lệ.

**Phép đo có ích:** `ip monitor link address route` chạy trong cửa sổ xảy ra lỗi, ghi event address deleted/added và default route change. Ghép mốc với NetworkManager/systemd-networkd/DHCP lease logs và socket errors.

**Nhận định:** cần điều tra **address/route lifecycle** thay vì kết luận dây chập chờn từ một client timeout. Nếu monitor không ghi link flap nhưng ghi địa chỉ mất rồi gán lại, dữ kiện phù hợp một sự kiện quản lý IP. Tuy nhiên, event không tự chứng minh server DHCP là nguồn lỗi; cần log quá trình renew và kiểm mạng.

### Ca D — Nhiều NIC, source IP bị chọn không như firewall mong đợi

**Triệu chứng:** từ cùng máy, API nội bộ chạy tốt khi bind nguồn `10.20.30.40` nhưng thất bại khi ứng dụng dùng source tự động. Máy có `enp1s0` và `wg0`.

~~~text
ip -br addr show:
    enp1s0   UP       10.20.30.40/24
    wg0      UNKNOWN  10.60.0.20/32

ip route get 198.51.100.20:
    198.51.100.20 dev wg0 src 10.60.0.20
~~~

**Nhận định:** route lookup gợi ý traffic đi VPN và dùng source `10.60.0.20`, khác với điều người trực ca đoán từ `enp1s0`. Kiểm policy routing, yêu cầu đi VPN, firewall allowlist theo source, proxy và socket thực. Với reverse path qua firewall stateful, chiều về cũng cần đúng route.

**Không kết luận:** `wg0 state UNKNOWN` là lỗi. Tunnel có thể báo UNKNOWN bình thường; phải kiểm peer/session/routing bằng công cụ VPN và capture được phê duyệt.

### Ca E — Host không có IPv4 trên physical NIC vì IP nằm trên bridge

**Triệu chứng:** sau khi bật môi trường máy ảo, công cụ health check tùy biến gắn cố định kiểm `enp1s0` báo «IP missing». Nhưng ứng dụng trên host vẫn ra mạng.

~~~text
ip -br address show:
    enp1s0    UP
    br-app    UP       10.20.30.40/24

ip link show dev enp1s0:
    ... master br-app ...
~~~

**Nhận định:** đây có thể là **kiến trúc bridge hợp lệ**, không phải mất IP. Đọc route lookup, master relationship, bridge VLAN/port state và đúng namespace của ứng dụng. Sửa health check để phản ánh **logical egress interface** thay vì bắt mọi physical NIC phải có IP.

**Rủi ro khi sửa bừa:** gắn thêm cùng IPv4 lên `enp1s0` có thể gây duplicate address và hành vi ARP khó đoán.

### Ca F — RX dropped tăng, nhưng chỉ một ứng dụng báo chậm

**Triệu chứng:** trong 60 giây, `RX dropped` tăng 200, `RX packets` tăng 300.000; `RX errors` không tăng. API báo một số timeout.

**Nhận định:** interface có một chỉ báo drop ở RX cần kiểm, nhưng **chưa đủ chứng minh 200 packet của API bị mất**. Bộ đếm có thể tính traffic khác, hoặc drop ở bước phần mềm/driver. Cần so delta lúc API lỗi và lúc bình thường, interface/queue counters, NIC load, CPU softirq và TCP retransmissions của **đúng flow**.

**Bằng chứng mạnh hơn:** capture gần sender chứng minh packet đã phát, capture ở receiver tương ứng không thấy, counter/drop log ở hop trung gian khớp flow và thời điểm. Không gọi `200 / 300.000` là tỷ lệ mất gói ứng dụng thật.

### Ca G — TX errors và carrier counters tăng cùng link flap

**Triệu chứng:** ứng dụng bị gián đoạn hàng chục giây, `ip -s link` cho thấy TX errors và carrier-related counters tăng quanh thời điểm đó; `ip monitor` ghi `NO-CARRIER` rồi `LOWER_UP`.

**Nhận định:** có bằng chứng để ưu tiên **NIC/driver/physical link/switch port**. Đọc `ip -s -s link`, driver counters và switch errors để tách TX queue failure, carrier transition, module quang/cáp và negotiation. Một số trường `carrier/collsns` có thể không hữu ích trên full-duplex hoặc interface ảo; không đọc con số 0 là xác nhận PHY tốt tuyệt đối.

**Khắc phục có kiểm chứng:** khi xử lý phần cứng theo quy trình, quan sát lại link event frequency, TX error deltas và transport error rate. Không vội tăng TCP timeout trước khi kiểm link.

### Ca H — IPv6 có GUA nhưng địa chỉ chưa usable hoặc đã deprecated

**Triệu chứng:** hostname trả AAAA và A; IPv4 truy cập nhanh, IPv6 kết nối thất bại hoặc thay source IP bất ngờ. `ip -6 address` cho thấy IPv6 GUA `tentative`, `dadfailed` hoặc `preferred_lft 0sec`.

**Nhận định:** cần đọc chính xác trạng thái từng địa chỉ; một GUA **chưa qua DAD** hoặc **không còn preferred** không nên được hiểu là IPv6 hoàn toàn sẵn sàng. Kiểm `ip -6 route get` và source address được chọn, Neighbor Discovery, RA và network manager logs. Có thể còn một GUA khác hoạt động, nên **không kết luận toàn bộ IPv6 hỏng** chỉ vì một địa chỉ deprecated.

**Bước tiếp:** kiểm TCP SYN IPv6 thật được phát từ source nào và có SYN-ACK quay lại không; phân biệt lỗi address/route với server IPv6 firewall, ICMPv6 PMTU và TLS.

## 14. Cây quyết định từ kết quả ip đến khoanh vùng

~~~mermaid
flowchart TD
    A["Có lỗi mạng trên Linux"] --> B["ip -br link + ip -br addr"]
    B --> C{"Link được bật quản trị?"}
    C -- "Không" --> D["Kiểm chủ đích cấu hình, service/network manager\nKhông tự ip link set"]
    C -- "Có" --> E{"LOWER_UP/carrier phù hợp loại link?"}
    E -- "Không" --> F["Kiểm L1/L2/VLAN/tunnel/driver và logs"]
    E -- "Có" --> G{"Có địa chỉ phù hợp ở đúng interface/namespace?"}
    G -- "Không" --> H["Kiểm DHCP/SLAAC/RA/bridge/VLAN/netns"]
    G -- "Có" --> I["ip route get đích + src + ip neigh"]
    I --> J{"Route/source/next hop phù hợp?"}
    J -- "Không" --> K["Policy route, VPN, VRF, ARP/ND"]
    J -- "Có" --> L["Lấy ip -s link ở T0/T1"]
    L --> M{"Error/drop/link event tăng khi lỗi?"}
    M -- "Có" --> N["Kiểm driver/queue/link/capture theo flow"]
    M -- "Không" --> O["Kiểm TCP/DNS/TLS/HTTP/return path"]
    D --> P["Đối chiếu packet/log và thay đổi có phê duyệt"]
    F --> P
    H --> P
    K --> P
    N --> P
    O --> P
~~~

**Các nhánh không nhất thiết loại trừ nhau.** Host có thể vừa chọn sai default route vừa có RX drops; sự cố ứng dụng có thể đồng thời với link flap. Dùng timeline chung và phép thử **một biến mỗi lần** để xác định cơ chế nào thật sự tạo triệu chứng.

### Quy trình điều tra 10 bước

1. **Định nghĩa lỗi:** FQDN/IP, giao thức, port, thời điểm, phạm vi máy/ứng dụng; ghi thông báo lỗi nguyên bản thay vì gọi chung «mất mạng».
2. **Xác định bối cảnh:** host/container namespace, interface logic/physical, VLAN/bridge/bond/VPN, quyền đọc và loại đường đi.
3. **Chụp link:** `ip -br link`, `ip link show dev ...`; phân biệt `UP`, `LOWER_UP`, `NO-CARRIER`, `state`.
4. **Chụp address:** `ip -br address`, `ip -4/-6 address show dev ...`; prefix/scope, valid/preferred lifetimes, tentative/deprecated.
5. **Chốt route/source:** `ip route get` và `ip -6 route get` tới đích thực; nếu cần kiểm `ip rule`, VRF/namespace, source bind.
6. **Kiểm next hop:** `ip neigh` theo interface, ARP/ND và route chiều về nếu hệ thống stateful.
7. **Lấy hai snapshot counters:** `ip -s link show dev ...` tại hai mốc trong khoảng triệu chứng; tính delta/rate, đánh dấu reset/interface recreation.
8. **Quan sát sự kiện:** `ip monitor` theo cửa sổ tái hiện, ghép DHCP/RA, link flap, VPN/NetworkManager và application logs.
9. **Bổ trợ bằng chứng:** khi cần, capture đúng flow ở client/gateway/server và xem TCP, DNS, TLS, HTTP; không dựa riêng counter tổng.
10. **Báo cáo và xác minh:** chỉ thay cấu hình theo nguyên nhân đã khoanh, có rollback và kiểm lại link/address/route/counters **cùng điều kiện** sau sửa.

## 15. Bài thực hành chỉ đọc: xây một snapshot kỹ thuật

Bài thực hành dành cho **host lab hoặc máy được cấp quyền**. Không cần root để xem phần lớn thông tin link/route; tùy distro, network namespace hay thông số cần quyền. Thay `enp1s0` bằng interface thật xác định từ bước đầu.

~~~bash
# Pha 1 — xác định bối cảnh và giao diện
date -Is
ip -br link show
ip -br address show

# Pha 2 — xem một interface có liên quan
ip link show dev enp1s0
ip -d link show dev enp1s0
ip -4 address show dev enp1s0
ip -6 address show dev enp1s0

# Pha 3 — route, địa chỉ nguồn và neighbor
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:100::20
ip neigh show dev enp1s0

# Pha 4 — ghi hai lần số liệu để tính delta
date -Is
ip -s link show dev enp1s0
sleep 10
date -Is
ip -s link show dev enp1s0
~~~

Lệnh `route get` dùng địa chỉ tài liệu sẽ cho biết **quyết định route của host đối với địa chỉ đó**, không thực sự chứng minh endpoint tồn tại. Nếu hệ thống không có route đến dải ví dụ, hãy thay bằng **destination được phép** liên quan sự cố, không tự tạo route mới cho dải tài liệu.

### Ghi kết quả không lẫn giả thuyết

| Dữ kiện đọc được | Câu mô tả đúng | Câu suy diễn chưa đủ |
| --- | --- | --- |
| `<UP,LOWER_UP> state UP` | Kernel báo interface được bật và lớp dưới up vào lúc chụp | «Internet bình thường» |
| `inet 10.20.30.40/24` | Host có IPv4 với prefix /24 | «DHCP/gateway/DNS đều đúng» |
| `ip route get` có `dev enp1s0 src 10.20.30.40` | Kernel dự kiến tuyến/source đó cho lookup | «Packet thật đã tới server và được trả lời» |
| `ip neigh ... STALE` | Neighbor cache không mới nhưng có entry | «Gateway bị lỗi chắc chắn» |
| Δ RX dropped = 4 trong 10 s | Counter RX dropped tăng 4 trong khoảng đo | «Ứng dụng bị mất đúng 4 packet» |
| `state UNKNOWN` trên tunnel | Kernel không cung cấp operstate hữu ích theo kiểu Ethernet | «VPN hỏng» |

### Cách xác minh phép đo không gây nhiễu sự cố

Nếu mạng rất bận, chỉ lấy snapshot định kỳ ở interface quan trọng thay vì chạy `ip -s` liên tục với tần suất cao; lưu **thời điểm và ifindex** nếu có thể. Không dùng một tool đo đọc-only làm cớ thay MTU, địa chỉ hoặc reset driver. Với sự cố chỉ xuất hiện một lần, kết quả after-the-fact phải nêu rõ **có thể không tái hiện trạng thái lỗi**; tránh khẳng định từ snapshot bình thường sau khi mạng đã tự phục hồi.

## 16. Bài tập tự đánh giá và đáp án

| Tình huống/câu hỏi | Đáp án và lập luận |
| --- | --- |
| `ip link` có `UP` nhưng `NO-CARRIER`, `state DOWN` | Interface **được bật quản trị nhưng lớp dưới không báo carrier**; kiểm đúng loại link và L1/L2 |
| `ip -br link` hiện `lo UNKNOWN` | **Không tự là lỗi**; loopback/virtual interface có thể có operstate UNKNOWN bình thường |
| `ip addr` có `10.20.30.40/24 scope global` | `global` là **scope của Linux**, không chứng minh IPv4 này public trên Internet |
| IP chỉ nằm trên `br-app`, physical `enp1s0` không có `inet` | Có thể **đúng thiết kế bridge**; kiểm `master` và route, không tự gắn thêm IP |
| Có `inet 10.20.30.40/24`, mặc định không có route `default` | Có IP nhưng **chưa chắc tới mạng khác**; kiểm route policy/VPN/source |
| `ip route get` chọn `dev wg0 src 10.60.0.20` | Kernel lookup dự kiến **VPN và source 10.60.0.20**, không phải mặc nhiên `enp1s0` |
| `ip neigh` trả `STALE` cho gateway | `STALE` có thể là bình thường; entry có thể được xác nhận khi sử dụng lại |
| `ip neigh` trả `FAILED` đúng lúc gửi không đi | Nghi **ARP/ND/next hop/L2**, nhưng cần capture/route để xác minh |
| IPv6 `fe80::... scope link` | Link-local IPv6; không tự là địa chỉ dùng gọi Internet; thường cần đúng interface |
| IPv6 GUA có `tentative` | Địa chỉ đang qua **DAD**, chưa nên coi như đã sẵn sàng hoàn toàn |
| IPv6 có `preferred_lft 0sec` | Có thể đã **deprecated**, nên kiểm source selection; chưa chắc đã invalid |
| `LOWER_UP` nhưng DNS query timeout | Link được báo hoạt động, **DNS vẫn có thể lỗi** ở resolver/route/firewall |
| `mtu 1500` trên Ethernet | MTU interface **không tự bằng Path MTU** qua PPPoE/VPN/Internet |
| `RX bytes` = 1.000.000.000 | Counter byte **tích lũy**, không phải thông lượng 1 GB/s |
| Δ RX bytes = 1.250.000 trong 10 giây | Thông lượng RX xấp xỉ **1 Mb/s** theo counter đó và khoảng đo |
| `RX errors` tăng 3, `RX dropped` tăng 4 | Hai **loại thống kê khác nhau**; không cộng và gọi «7 HTTP packets mất» |
| `TX packets` tăng khi API timeout | Host báo ghi nhận packet TX, **không chứng minh server nhận/ACK** |
| RX dropped = 0 khi mạng mất gói ngoài WAN | Hoàn toàn có thể; drop **xảy ra sau host**, không nhất thiết vào host counter |
| Counter T1 nhỏ hơn T0 | Kiểm reset/reboot/recreate/netns/ifindex/wrap trước khi tính delta |
| `ip monitor` không thấy event sau khi bật 20 giây | Chỉ nói **không thấy event trong cửa sổ quan sát**, không phủ nhận sự kiện trước đó |
| `ip netns list` rỗng trên host chạy container | Không chứng minh host không có container network namespaces |
| `state UP` trên bridge hoặc bond | Chưa bảo đảm mọi member port/slave hoạt động đúng |
| `RX multicast` tăng nhanh | Chưa chắc có tấn công hay lỗi; cần biết traffic nền và multicast policy |
| `ip -d link` thấy `vlan id 120` | Đang quan sát một VLAN subinterface; kiểm interface cha, switch trunk và routing |
| `ip route get` cho một IP đích thành công | Chỉ chứng minh có **kết quả tra route cục bộ**, không kiểm TCP/TLS/HTTP |

### Bài tập A — Phân loại UP, LOWER_UP và UNKNOWN

**Đề:** Host có ba interfaces:

~~~text
enp1s0  <UP,LOWER_UP>    state UP
enp2s0  <UP,NO-CARRIER>  state DOWN
lo      <UP,LOWER_UP>    state UNKNOWN
~~~

Người học phải xác định interface nào có dấu hiệu lớp dưới chưa hoạt động và liệu có được kết luận `lo` hỏng không.

**Đáp án:** `enp2s0` được bật quản trị nhưng **không có carrier theo báo cáo của kernel** nên cần xem link/driver/switch. `enp1s0` báo có carrier, nhưng chưa xác minh gateway. `lo` với `state UNKNOWN` có thể hoàn toàn bình thường. Không được suy từ ba dòng trên rằng mọi route hoặc dịch vụ đều tốt/xấu.

### Bài tập B — Tính delta nhưng không tính «packet loss rate» bừa

**Đề:** Hai mẫu đúng cùng ifindex, cách nhau **20 giây**:

~~~text
                   T0             T1
RX bytes           50,000,000     55,000,000
RX packets         40,000         44,000
RX errors          0              1
RX dropped         9              15
TX bytes           20,000,000     22,500,000
~~~

Tính delta và RX/TX byte throughput xấp xỉ. Có được kết luận ứng dụng mất 6 packet?

**Lời giải:**

\[
\Delta RX_\text{bytes}=5\,000\,000\ \text{B}
\quad\Rightarrow\quad
\frac{5\,000\,000\times8}{20}=2\,000\,000\ \text{bit/s}\approx2\ \text{Mb/s}
\]

\[
\Delta TX_\text{bytes}=2\,500\,000\ \text{B}
\quad\Rightarrow\quad
\frac{2\,500\,000\times8}{20}=1\,000\,000\ \text{bit/s}\approx1\ \text{Mb/s}
\]

Δ RX packets = **4.000**; Δ RX errors = **1**; Δ RX dropped = **6**. **Không** được kết luận ứng dụng mất đúng 6 packet: đó là counter của interface, không định danh flow và semantics drop còn tùy driver/điểm đếm. Bước tiếp là kiểm bộ đếm chi tiết, capture và log khi sự cố tái hiện.

### Bài tập C — Chọn đúng địa chỉ nguồn

**Đề:** Host có:

~~~text
enp1s0: 10.20.30.40/24
wg0:    10.60.0.20/32

ip route get 198.51.100.20:
  198.51.100.20 dev wg0 src 10.60.0.20
~~~

Ứng dụng outbound thất bại do firewall đích chỉ cho phép nguồn `10.20.30.40`. Việc `ip -br addr` hiện `enp1s0 UP` có chứng minh ứng dụng dùng nguồn đó không?

**Lời giải:** **Không**. Route lookup gợi ý egress `wg0` và source `10.60.0.20`; ứng dụng còn có thể bind source khác. Phải xác nhận socket/packet thực, policy route/VPN và thiết kế allowlist. Không tự xóa route VPN chỉ để qua firewall nếu đó là đường bảo mật được yêu cầu.

### Bài tập D — IPv6 ở trạng thái tentative

**Đề:** `ip -6 addr show` có `2001:db8:100::40/64 scope global tentative`, cùng một IPv6 temporary khác `preferred_lft 1800sec`. Client gọi IPv6 destination thất bại. Có đủ bằng chứng nói mạng IPv6 hỏng hoàn toàn không?

**Lời giải:** **Chưa**. Địa chỉ đầu đang qua DAD, nhưng còn địa chỉ thứ hai có thể usable. Cần đọc `ip -6 route get` để xem source được chọn, các trạng thái DAD/neighbor, default route/RA và packet TCP/ICMPv6 thật. Không dùng sự tồn tại của một GUA tentative để phủ định mọi đường IPv6.

### Bài tập E — Đọc đúng bộ đếm của bridge và veth

**Đề:** Một pod/container truy cập API qua `eth0` bên trong namespace → veth peer → `br-app` → `enp1s0`. `RX packets(br-app)` tăng 10.000 trong 30 giây, `TX packets(enp1s0)` tăng 8.000. Kỹ sư báo «2.000 packet mất trên bridge». Đúng không?

**Lời giải:** **Không**. Hai counters thuộc **netdevices và giai đoạn xử lý khác nhau**, có thể chứa traffic của các host/port khác, offload, packet clone/broadcast hoặc nhiều luồng. Phải xác định path/flow/địa chỉ/port và cùng một cửa sổ, so capture ở các điểm phù hợp, đọc bridge/driver counters rồi mới đặt giả thuyết loss.

### Bài tập F — Một snapshot bình thường sau sự cố

**Đề:** Dịch vụ timeout lúc 09:00:10. Đến 09:00:30 mới chạy `ip link` và thấy `UP,LOWER_UP`, `RX errors=0`. Có thể loại trừ link flap ở 09:00:10 không?

**Lời giải:** **Không**. Snapshot sau lỗi không ghi lịch sử. Cần journal/NetworkManager/switch logs, `ip monitor` trong lần tái hiện, NIC counters/lifecycle và request timing. Kết quả bình thường sau 20 giây có thể phản ánh **mạng đã phục hồi**.

## 17. Mẫu biên bản chẩn đoán giao diện bằng ip

~~~text
Thời gian, timezone, người thực hiện và quyền truy cập:
Triệu chứng người dùng, hostname/IP, protocol, port:
Máy, OS/kernel/iproute2 version nếu cần đối chiếu trường:
Network namespace/container/VRF, VPN, interface logic/physical:
Giao diện mục tiêu, ifindex, master, link kind, MTU:
ip -br link: administrative UP? LOWER_UP? NO-CARRIER? operstate:
ip -br addr: IPv4/IPv6, prefix, scope và source candidate:
IPv4/IPv6 valid_lft/preferred_lft, dynamic/tentative/deprecated:
ip route get tới destination thật, dev, src, next hop:
Policy rule/VRF/source bind liên quan nếu có:
ip neigh trên interface/next hop (ARP/ND state):
Snapshot T0: RX/TX bytes, packets, errors, dropped:
Snapshot T1: cùng interface/ifindex, timestamp, counter:
Delta counters và tốc độ ước lượng; counter reset không:
ip monitor link/address/route có event gì trong khoảng lỗi:
Topology VLAN/bridge/bond/veth/tunnel và hướng traffic:
Logs driver/kernel/network-manager/switch/tunnel:
Packet capture/ss/resolver/TLS/HTTP evidence nếu cần:
Điều đã chứng minh từ ip (không suy diễn quá mức):
Các giả thuyết và phản chứng:
Lựa chọn phép đo tiếp theo, tác động và phạm vi quyền:
Thay đổi đã được phê duyệt (nếu có), rollback:
Kiểm chứng sau sửa với đúng app, flow, latency và counters:
~~~

## 18. Điều cần ghi nhớ

**`ip address` trả lời máy đang có địa chỉ nào, prefix/scope và trạng thái địa chỉ; `ip link` trả lời giao diện được bật thế nào và lớp dưới báo gì; `ip -s link` trả lời các bộ đếm RX/TX đã tích lũy bao nhiêu.** Không một lệnh riêng lẻ tự xác nhận DNS, TCP, TLS, HTTP hay Internet đầu-cuối hoạt động.

Phân biệt **`UP` quản trị** với **`LOWER_UP` carrier** và **`state UP/DOWN/UNKNOWN`** theo loại interface; `UNKNOWN` trên loopback/VPN không tự là lỗi. Có IPv4/IPv6 không bảo đảm route/source đúng; kiểm `ip route get`, `ip -6 route get` và neighbor ARP/ND, nhất là máy nhiều NIC, VLAN/bridge, container hay VPN.

Với thống kê, hãy ghi **hai mốc thời gian trên cùng interface**, tính **delta** và xem error/drop có tăng **đúng lúc sự cố** không. Counter tích lũy không phải tốc độ, RX dropped không phải tỷ lệ mất gói ứng dụng, và TX packets tăng không chứng minh server đã nhận. Khi dữ kiện `ip` chưa đủ, bổ sung capture, driver/switch logs và application tracing ở đúng chặng. Quy trình cần giữ là **quan sát → xác minh → khoanh vùng → thay đổi có phê duyệt → đo lại**, tuyệt đối tránh sửa địa chỉ, route hay trạng thái interface theo phỏng đoán.
