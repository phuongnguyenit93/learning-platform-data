# Kiểm tra địa chỉ, prefix, subnet mask và gateway trên giao diện thực dùng

## Mục tiêu bài học

Trong chương **Cấu hình IP** của mô-đun **NETWORK_TROUBLESHOOTING**, bài học này rèn cách kiểm tra cấu hình địa chỉ ở đúng nơi lưu lượng thực sự đi qua. Người học cần xác định **IP nguồn, prefix/subnet mask, gateway, interface và route hiệu lực** trước khi chuyển sang kiểm tra DNS, ARP, TCP, TLS hay HTTP. Mục tiêu là khoanh vùng sự cố bằng quan sát và phép thử có thể lặp lại, không thay đổi cấu hình theo phỏng đoán.

Sau bài học, bạn có thể:

- Đọc và kiểm tra IPv4, subnet mask, CIDR prefix, network address và giới hạn mạng on-link.
- Phân biệt **default gateway được khai báo** với **next hop mà bảng định tuyến thực sự chọn cho một đích cụ thể**.
- Tìm đúng giao diện mạng (Ethernet, Wi-Fi, VLAN, VPN, interface ảo hoặc namespace/container) và IP nguồn được dùng trong một kết nối.
- Dùng lệnh trên Linux, Windows và macOS để thu thập chứng cứ về địa chỉ, prefix, route, gateway và trạng thái interface.
- Nhận biết cấu hình sai như IP/prefix không khớp, thiếu gateway, route ưu tiên sai, nhiều default route, DHCP cấp địa chỉ không mong muốn hoặc VPN chiếm tuyến.
- Xác minh bằng ARP/neighbor, phép thử tới đích và log trước khi kết luận lớp mạng gây lỗi.

## 1. Vì sao “máy có IP” vẫn chưa đủ để nói kết nối mạng tốt?

Thông báo “máy đã có IP nhưng không truy cập được dịch vụ” rất phổ biến. Một IP chỉ là **một thành phần** của cấu hình mạng. Để gửi gói tới một đích, hệ điều hành còn phải quyết định:

1. Gói đi từ **giao diện / network namespace / routing table nào**?
2. **IP nguồn** nào được chọn? IP này có đúng với subnet và chính sách truy cập không?
3. IP đích là **on-link** (trên mạng gắn trực tiếp theo route) hay phải đi qua một **next hop/gateway**?
4. Nếu cần next hop, có đường đến gateway và phân giải được địa chỉ liên kết (ARP trên IPv4 Ethernet, Neighbor Discovery với IPv6) không?
5. Sau khi ra khỏi máy, các chính sách VLAN, ACL, NAT, VPN, firewall và đường về có cho phép gói tới dịch vụ không?

Ví dụ, máy tính có Ethernet và VPN cùng hoạt động:

```text
                       Laptop
          +-------------------------------+
          | Ethernet: 192.0.2.10/24       |
          | Gateway: 192.0.2.1            |
          | VPN: 10.40.8.23/32            |
          | Route: 10.80.0.0/16 -> VPN    |
          | Default route -> Ethernet     |
          +-------------------------------+
                 |                 |
             Ethernet           Tunnel VPN
                 |                 |
          192.0.2.1             VPN gateway
                 |                 |
            Internet          10.80.0.0/16
```

Gói tới `198.51.100.20` có thể đi qua Ethernet; gói tới `10.80.5.20` có thể đi qua VPN. Chỉ nhìn “Ethernet đã kết nối” hoặc “VPN đã kết nối” không cho biết **kết nối đang lỗi thực sự đi qua nhánh nào**. Đây là lý do mọi ca chẩn đoán phải xác minh **đích cụ thể**, thay vì chỉ chụp một dòng default gateway.

## 2. Bốn khái niệm cần đọc cùng nhau

| Khái niệm | Ý nghĩa | Ví dụ | Câu hỏi chẩn đoán |
|---|---|---|---|
| **IP address** | Địa chỉ mạng được gán cho interface, có thể có nhiều địa chỉ | `192.0.2.130` | Ứng dụng đang dùng địa chỉ nguồn này hay địa chỉ khác? |
| **Prefix length** | Số bit đầu thuộc phần mạng trong CIDR | `/26` | IP nào thuộc prefix on-link của cấu hình? |
| **Subnet mask** | Biểu diễn IPv4 phần bit mạng bằng các bit 1 liên tiếp | `255.255.255.192` | Mask có đúng với thiết kế mạng không? |
| **Gateway / next hop** | Router kế tiếp mà route dùng để đưa gói ra khỏi liên kết trực tiếp | `192.0.2.129` | Route tới đúng đích chọn gateway nào và trên interface nào? |

Có hai điểm dễ nhầm:

- **Gateway không phải DNS server.** DNS phân giải tên thành địa chỉ; gateway là một nút chuyển tiếp IP. Có thể truy vấn DNS thành công mà không đi tới gateway dự kiến, hoặc ngược lại.
- **Default gateway không phải luôn là next hop của mọi gói.** Route tới mạng on-link, route tĩnh cụ thể, route do VPN tạo và policy routing có thể có ưu tiên cao hơn route mặc định.

### 2.1. Subnet mask và prefix là hai cách viết cùng phạm vi IPv4

Một IPv4 có 32 bit. Với prefix `/26`, 26 bit đầu là phần mạng; 6 bit sau dùng cho địa chỉ trong prefix. Subnet mask tương ứng là `255.255.255.192`:

```text
IP ví dụ:      192.0.2.130/26
Octet cuối:    130 = 10000010 (nhị phân)
Mask cuối:     192 = 11000000 (nhị phân)
AND bit:             10000000 = 128
Mạng:          192.0.2.128/26
Dải địa chỉ:   192.0.2.128 đến 192.0.2.191
Host thông thường: 192.0.2.129 đến 192.0.2.190
Broadcast:     192.0.2.191
Gateway ví dụ: 192.0.2.129 (theo thiết kế, không phải mặc định bắt buộc)
```

Nếu gateway được cấp là `192.0.2.1` nhưng host có `192.0.2.130/26`, gateway **nằm ngoài prefix on-link này**. Trong Ethernet cấu hình thông thường, sự không khớp đó là dấu hiệu cần kiểm tra. Một số mạng dùng route `onlink`, proxy ARP, kết nối point-to-point hoặc thiết kế đặc biệt cho phép gateway không nằm trong subnet của host; phải đọc route thực tế trước khi kết luận sai cấu hình.

### 2.2. Bảng quy đổi prefix IPv4 thường gặp

| Prefix | Mask | Số địa chỉ trong prefix | Ví dụ phạm vi khi chứa IP `192.0.2.130` |
|---|---|---:|---|
| `/23` | `255.255.254.0` | 512 | `192.0.2.0–192.0.3.255` |
| `/24` | `255.255.255.0` | 256 | `192.0.2.0–192.0.2.255` |
| `/25` | `255.255.255.128` | 128 | `192.0.2.128–192.0.2.255` |
| `/26` | `255.255.255.192` | 64 | `192.0.2.128–192.0.2.191` |
| `/27` | `255.255.255.224` | 32 | `192.0.2.128–192.0.2.159` |
| `/30` | `255.255.255.252` | 4 | `192.0.2.128–192.0.2.131` |

Với một subnet IPv4 Ethernet truyền thống có prefix từ `/0` đến `/30` trong các trường hợp thông dụng, network address và broadcast address không được dùng làm địa chỉ host thông thường. Nhưng **đừng máy móc trừ 2** trong mọi trường hợp: `/31` được dùng cho một số kết nối point-to-point theo RFC 3021, còn `/32` biểu thị một địa chỉ host đơn lẻ và thường xuất hiện trong loopback hoặc tunnel.

Các mạng lớp 3 có thể không dùng Ethernet broadcast truyền thống; luôn đối chiếu thiết kế thực tế trước khi xác định một cấu hình là lỗi.

## 3. Giao diện “đang up” khác giao diện “được dùng cho đích”

Một máy có thể đồng thời có:

- **Ethernet** nối switch vật lý, có VLAN hoặc trunk.
- **Wi-Fi** có SSID và gateway riêng.
- **VPN** dạng full tunnel hoặc split tunnel.
- **Giao diện ảo** của hypervisor, bridge, Docker/Kubernetes, WireGuard, Tailscale, v.v.
- **Loopback**, đường point-to-point, bonded NIC, nhiều bảng định tuyến theo VRF hoặc policy.

Nhìn danh sách interface chỉ cho biết **những đường có thể tồn tại**. Để chọn đường cho **đích X**, hệ điều hành thường tra route bằng nguyên tắc **longest prefix match**, rồi dùng các thuộc tính như metric, policy, source, routing domain và trạng thái route để quyết định. Trong môi trường phức tạp, rule/VRF/namespace có thể thay đổi hoàn toàn kết quả.

### 3.1. Longest prefix match trước, metric sau

Giả sử bảng route có:

```text
10.80.0.0/16    via 10.40.8.1    dev tun0
10.80.5.0/24    via 192.0.2.1   dev enp1s0
0.0.0.0/0       via 192.0.2.1   dev enp1s0
```

Gói tới `10.80.5.20` ưu tiên route `10.80.5.0/24`, vì `/24` cụ thể hơn `/16` và `/0`. Không thể khẳng định “đang bật VPN nên mọi mạng 10.80.x.x phải qua VPN”.

**Metric** giúp chọn giữa những tuyến phù hợp trong cùng ngữ cảnh khi mức ưu tiên khác không quyết định được. Không phải cứ interface có metric nhỏ nhất thì được dùng cho **mọi** destination. Trên Windows, ưu tiên route có thể liên quan cả route metric lẫn interface metric. Trên Linux, policy routing và nhiều bảng có thể khiến cách chọn khác một bảng main đơn giản.

### 3.2. Phân biệt route on-link và route qua gateway

Ví dụ host `192.0.2.130/26`:

```text
Đến 192.0.2.140:
  Route: 192.0.2.128/26 dev enp1s0
  Next hop lớp liên kết: 192.0.2.140 (ARP cho IP đích)

Đến 198.51.100.20:
  Route: default via 192.0.2.129 dev enp1s0
  Next hop lớp liên kết: 192.0.2.129 (ARP cho gateway)
  IP destination trên gói vẫn là 198.51.100.20
```

Đây là ý quan trọng khi troubleshoot ARP: nếu ứng dụng ngoài LAN không hoạt động, đừng vội tìm neighbor entry cho IP server Internet; thường cần kiểm tra **neighbor của gateway được route chọn**.

## 4. Quy trình chẩn đoán chuẩn trước khi thay đổi cấu hình

Thực hiện theo thứ tự để mỗi bước loại bớt một nhóm giả thuyết.

1. **Xác định phiên lỗi**: ứng dụng nguồn, IP/hostname đích, TCP/UDP port, thời điểm, VPN bật/tắt, người dùng/nhóm bị ảnh hưởng.
2. **Xác định nơi chạy ứng dụng**: host OS, VM, container, namespace, pod, service network hoặc proxy. Kết quả trên laptop quản trị có thể khác với trong container gặp lỗi.
3. **Kiểm tra interface**: link có up không, Wi-Fi đã kết nối đúng mạng chưa, có địa chỉ IPv4/IPv6 hợp lệ không?
4. **Đối chiếu IP/prefix với thiết kế**: subnet, mask và gateway có hợp lý không; có DHCP lease, IP tĩnh cũ hoặc IPv4 link-local bất thường không?
5. **Tra route tới đúng IP đích**: record **next hop, interface và source IP** được chọn; kiểm tra route cụ thể, VPN, metric và policy nếu cần.
6. **Kiểm tra nút kế tiếp**: nếu Ethernet IPv4, xem ARP/neighbor của next hop; nếu IPv6, dùng Neighbor Discovery. Kiểm tra L2/VLAN trước khi quy kết lỗi mạng xa.
7. **Thử giao thức thực tế**: DNS, TCP port, TLS và HTTP. `ping` hoặc `traceroute` chỉ là phép đo bổ sung; chúng không chứng minh dịch vụ HTTPS hoạt động.
8. **Đối chiếu với đầu còn lại và log**: máy đối chứng, firewall, VPN, load balancer, DHCP, hệ thống mạng và application log.
9. **Chỉ sửa khi có bằng chứng**: ghi trạng thái trước/sau, một thay đổi có kiểm soát tại một thời điểm và phép thử xác minh cùng điều kiện.

### Một ví dụ mô tả triệu chứng đủ tốt

> Tại máy A dùng Wi-Fi văn phòng và VPN split tunnel, gọi `https://api.example.com:443` từ container ứng dụng báo timeout. Host tra tên ra `10.80.5.20`. Cần kiểm tra route tới `10.80.5.20` **từ network namespace của container** và so với route trên host, đồng thời ghi IP nguồn thực tế trước khi thay đổi DNS hay firewall.

Ví dụ này đặt đúng câu hỏi: **“luồng của ứng dụng thực đi từ đâu và theo tuyến nào?”** thay vì giả định toàn bộ host có một route duy nhất.

## 5. Linux: đọc interface, IP, prefix và route một cách có hệ thống

Ví dụ dưới đây chạy trên Linux có gói lệnh `ip` (iproute2). Thay tên interface và IP tài liệu bằng đích thật mà bạn được phép kiểm tra.

### 5.1. Kiểm tra link và địa chỉ hiệu lực

```bash
# Tổng quan trạng thái link: UP, DOWN, LOWER_UP...
ip -br link

# Địa chỉ IPv4 và prefix trên mọi interface.
ip -br -4 address

# Xem chi tiết IPv4 của interface đang nghi ngờ.
ip -4 address show dev enp1s0

# Nếu ứng dụng dùng IPv6, xem cả IPv6 và phạm vi địa chỉ.
ip -6 address show dev enp1s0

# Đọc các route IPv4 ở bảng main.
ip -4 route show
```

Ví dụ (giả định):

```text
$ ip -br link
lo               UNKNOWN
enp1s0           UP
wlp2s0           DOWN
tun0             UNKNOWN

$ ip -br -4 address
lo               UNKNOWN 127.0.0.1/8
enp1s0           UP      192.0.2.130/26
tun0             UNKNOWN 10.40.8.23/32

$ ip -4 route show
default via 192.0.2.129 dev enp1s0 metric 100
192.0.2.128/26 dev enp1s0 proto kernel scope link src 192.0.2.130
10.80.0.0/16 via 10.40.8.1 dev tun0
```

Đọc từ trên xuống:

- `enp1s0` có `192.0.2.130/26`, nằm trong `192.0.2.128/26`.
- Route default dùng `192.0.2.129` qua `enp1s0`.
- Đích `10.80.5.20` phù hợp route `10.80.0.0/16`, dự kiến qua VPN `tun0`.
- `tun0` có `/32` là điều có thể hợp lý với tunnel; không tự đánh dấu là lỗi subnet mask.
- Cột `UP` không chứng minh đường ngoài mạng hoạt động; nó chỉ phản ánh trạng thái interface mà hệ điều hành quan sát được.

**Lưu ý:** Một interface có thể có nhiều IP (secondary address, IPv4 + IPv6). Giá trị `src` xuất hiện trong route là một gợi ý nguồn khi route được dùng; để biết địa chỉ nguồn cho đích cụ thể, hãy dùng lệnh tra route bên dưới.

### 5.2. Tra route, IP nguồn và next hop tới đúng đích

```bash
# Tới một IP ngoài subnet.
ip -4 route get 198.51.100.20

# Tới một IP dự kiến đi VPN.
ip -4 route get 10.80.5.20

# Tới một máy thuộc subnet on-link.
ip -4 route get 192.0.2.140
```

Ví dụ đầu ra (giả định):

```text
$ ip -4 route get 198.51.100.20
198.51.100.20 via 192.0.2.129 dev enp1s0 src 192.0.2.130

$ ip -4 route get 10.80.5.20
10.80.5.20 via 10.40.8.1 dev tun0 src 10.40.8.23

$ ip -4 route get 192.0.2.140
192.0.2.140 dev enp1s0 src 192.0.2.130
```

Trong dòng kết quả:

- **`via`** là next hop nếu route cần gateway.
- **`dev`** là interface kernel chọn.
- **`src`** là địa chỉ nguồn kernel dự kiến dùng cho trường hợp tra cứu.
- Nếu không có `via` và route on-link, host thường cần phân giải MAC cho **đích trực tiếp** khi gửi qua Ethernet.

`ip route get` là phép tra quyết định của hệ điều hành tại thời điểm kiểm tra; **không khẳng định gói đã rời interface hoặc đã tới máy đích**. Policy routing, marks, VRF, source routing, container namespace và cấu hình ứng dụng có thể làm kết quả thực tế khác. Trong trường hợp có nhiều điều kiện, cần lặp phép tra với ngữ cảnh phù hợp.

### 5.3. Khi có nhiều bảng route, nhiều nguồn hoặc VPN

```bash
# Xem quy tắc chọn bảng định tuyến IPv4.
ip -4 rule show

# Xem route từ tất cả các bảng có thể đọc được.
ip -4 route show table all

# Tra route với địa chỉ nguồn cụ thể nếu cần so sánh.
ip -4 route get 10.80.5.20 from 192.0.2.130

# Xem neighbor của interface Ethernet hoặc next hop.
ip -4 neigh show dev enp1s0
```

Một `ip route get ... from ...` có thể thất bại hoặc chọn đường khác nếu nguồn không phù hợp; đó là dữ liệu để điều tra. Với ứng dụng chạy trong **network namespace**, chạy `ip` trong namespace ứng dụng (với quyền phù hợp) thay vì chỉ đọc bảng route trên host. Tương tự, trong VM hoặc pod Kubernetes, IP nguồn ứng dụng thấy có thể khác IP được NAT sau khi đi qua host/node.

Nếu cần biết cấu hình đến từ DHCP hay thiết lập tĩnh, tra thành phần quản lý mạng đang dùng (NetworkManager, systemd-networkd, DHCP client hoặc hệ thống quản lý cloud) và lease/log tương ứng. Cờ `dynamic` trong địa chỉ hoặc `proto dhcp` trên route là dấu hiệu hữu ích, nhưng không đủ để suy ra toàn bộ quá trình cấp phát.

### 5.4. IPv6 và default route dùng link-local

```bash
ip -6 address show dev enp1s0
ip -6 route show
ip -6 route get 2001:db8:20::10
ip -6 neigh show dev enp1s0
```

Ví dụ IPv6 có thể có:

```text
2001:db8:10:1::42/64 dev enp1s0
default via fe80::1 dev enp1s0
```

Gateway IPv6 **link-local** `fe80::1` là một trường hợp bình thường; phải gắn với đúng interface/zone vì địa chỉ link-local không duy nhất trên mọi liên kết. IPv6 thường dùng prefix `/64` trên mạng LAN; nó dùng **Neighbor Discovery (ICMPv6)**, không dùng ARP. Nếu ứng dụng ưu tiên AAAA/IPv6, việc chỉ kiểm tra IPv4 có thể bỏ qua đúng nhánh đang gây lỗi.

## 6. Windows: kiểm tra adapter, prefix và tuyến được chọn

Windows có thể kết nối đồng thời Ethernet, Wi-Fi, VPN, Hyper-V và các adapter ảo. Nên dùng PowerShell để đọc cả **InterfaceAlias** và **InterfaceIndex**, vì cùng một hostname đích có thể được chọn đi qua nhiều interface khác nhau theo route.

### 6.1. Thu thập cấu hình IP

```powershell
# Liệt kê adapter và trạng thái, bao gồm cả adapter ảo.
Get-NetAdapter

# Tổng hợp IP, gateway và DNS theo từng interface.
Get-NetIPConfiguration

# Địa chỉ IPv4, prefix, nguồn cấp phát, trạng thái địa chỉ.
Get-NetIPAddress -AddressFamily IPv4 |
  Format-Table InterfaceAlias, InterfaceIndex, IPAddress, PrefixLength, PrefixOrigin, AddressState -AutoSize

# Xem cấu hình dài theo cách truyền thống.
ipconfig /all
```

Ví dụ (giả định):

```text
InterfaceAlias : Ethernet
IPv4Address    : 192.0.2.130
PrefixLength   : 26
DefaultGateway : 192.0.2.129

InterfaceAlias : VPN
IPv4Address    : 10.40.8.23
PrefixLength   : 32
```

Một địa chỉ xuất hiện trên adapter **không có nghĩa** mọi kết nối sẽ sử dụng adapter đó. Cần tra route tới IP đích.

### 6.2. Đọc bảng route, metric và IP nguồn

```powershell
# Tất cả route IPv4.
Get-NetRoute -AddressFamily IPv4 |
  Format-Table InterfaceAlias, DestinationPrefix, NextHop, RouteMetric -AutoSize

# Route mặc định IPv4, có thể có nhiều dòng.
Get-NetRoute -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0'

# Metric của từng IP interface.
Get-NetIPInterface -AddressFamily IPv4 |
  Format-Table InterfaceAlias, InterfaceIndex, ConnectionState, InterfaceMetric -AutoSize

# Trình bày route bằng công cụ truyền thống.
route print -4

# Windows hỗ trợ cmdlet này để tìm route tốt nhất đến một đích.
Find-NetRoute -RemoteIPAddress 198.51.100.20
```

Khi hai interface có default route, **đừng chỉ chọn dòng đầu** của bảng in ra. Cần so sánh prefix, route metric, interface metric và trạng thái interface; `Find-NetRoute` giúp quan sát route/source được chọn trong ngữ cảnh phù hợp. Dù vậy, VPN/proxy và một ứng dụng bind địa chỉ nguồn cụ thể vẫn có thể ảnh hưởng đường thật.

### 6.3. Kiểm tra tầng sau khi xác định tuyến

```powershell
# Kiểm tra neighbor IPv4 trên interface.
Get-NetNeighbor -AddressFamily IPv4

# Thử cổng TCP trên đích đã được phép kiểm tra.
Test-NetConnection -ComputerName 198.51.100.20 -Port 443 -InformationLevel Detailed

# Xem các hop trả lời phép đo đường đi; thiếu hop không tự khẳng định hop hỏng.
tracert -d 198.51.100.20
```

`Test-NetConnection` trả thông tin kết nối TCP; nó **không** kiểm tra được TLS certificate hoặc HTTP status. Nếu route đúng và TCP bị timeout, kiểm tra firewall, next hop, đường về và phía server, thay vì đổi subnet mask một cách tùy ý.

## 7. macOS: giao diện thực và gateway theo đích

macOS thường dùng giao diện như `en0`, `en1`, `utunX`; interface VPN có thể được tạo/hủy theo phiên. Dùng Terminal:

```bash
# Liệt kê cổng phần cứng tương ứng tên interface.
networksetup -listallhardwareports

# Xem địa chỉ và trạng thái interface.
ifconfig en0

# Xem bảng route IPv4.
netstat -rn -f inet

# Route được chọn cho đúng IPv4 đích.
route -n get 198.51.100.20

# Bảng ARP để đối chiếu next hop IPv4 khi dùng Ethernet/Wi-Fi.
arp -an
```

Kết quả `route -n get` thường cho thấy gateway và interface tương ứng; tên trường và định dạng phụ thuộc bản macOS. Hãy kiểm tra thêm service order và VPN nếu route thay đổi sau khi kết nối. Lệnh `ifconfig` cho biết IP/netmask tại interface nhưng **không chứng minh ứng dụng sẽ gửi từ interface đó**.

## 8. Địa chỉ IP hoặc prefix nào là bất thường?

### 8.1. Không có địa chỉ IPv4 mong đợi

Nếu interface đã kết nối nhưng không có IPv4 thuộc subnet tổ chức cấp, có thể DHCP lease chưa thành công, client đang ở sai VLAN/SSID, DHCP relay gặp lỗi hoặc cấu hình tĩnh không đúng.

Một máy nhận IPv4 thuộc `169.254.0.0/16` (IPv4 link-local) có thể đang tự gán địa chỉ khi không nhận được địa chỉ DHCP phù hợp, nhưng địa chỉ link-local cũng có các ứng dụng hợp lệ. Cần xem lease, DHCP Discover/Offer/Request/Ack (nếu có), network profile và đường đến DHCP server thay vì kết luận router bị hỏng.

Đối với IPv6, địa chỉ link-local `fe80::/10` thường có sẵn khi interface hoạt động. Chỉ có link-local mà chưa có địa chỉ global/ULA hoặc route phù hợp có thể không đủ để đi tới mạng khác.

### 8.2. Prefix rộng hoặc hẹp hơn thiết kế

Giả sử thiết kế VLAN A dùng `192.0.2.128/26`, gateway `192.0.2.129`. Máy có IP `192.0.2.130`:

- Với **`/26` đúng thiết kế**, chỉ `192.0.2.128–191` là on-link theo prefix này.
- Nếu người quản trị nhập **`/24`**, máy coi cả `192.0.2.0–255` là on-link. Nó có thể ARP trực tiếp cho `192.0.2.20` vốn nằm ở mạng khác, thay vì gửi qua router theo thiết kế. Kết nối tới một số IP sẽ lỗi dù gateway vẫn hoạt động.
- Nếu nhập **`/27`**, IP `192.0.2.130` vẫn trong `192.0.2.128–159`, nhưng host có thể gửi lưu lượng tới `192.0.2.170` qua gateway thay vì trực tiếp. Một số môi trường chấp nhận chuyển tiếp như vậy, một số gây lỗi hoặc bất đối xứng.

Một lỗi prefix có thể chỉ làm hỏng **một nhóm đích**, vì thế câu “mạng có lúc được lúc không” không loại trừ lỗi subnet mask.

### 8.3. Gateway không khớp hoặc không được chọn

Dấu hiệu cần điều tra:

- Địa chỉ gateway được cấp khác thiết kế VLAN.
- Máy dùng default route qua adapter ảo hoặc Wi-Fi không mong muốn.
- Có nhiều default route với metric/policy khiến gói chọn đường khác nhau.
- Gateway tồn tại nhưng **không có neighbor/ARP reachability** trên đúng interface.
- Gateway phản hồi ARP, song kết nối ngoài LAN vẫn lỗi vì route phía sau, NAT, ACL hoặc đường về.

Đừng sửa gateway chỉ vì **ping gateway không phản hồi**. Router có thể chặn hoặc giới hạn ICMP Echo; cần kết hợp ARP/neighbor, trace tới đích, TCP port và log.

### 8.4. Trùng địa chỉ, overlap subnet và IP nguồn sai

Một IP bị hai máy cùng dùng có thể tạo ARP không ổn định, kết nối rơi ngẫu nhiên hoặc cảnh báo duplicate address. Nhưng MAC thay đổi cũng có thể liên quan HA/VRRP hoặc di chuyển VM. Đối chiếu DHCP/IPAM, ARP, bảng MAC của switch và log HA trước khi kết luận trùng IP.

Máy có hai interface thuộc subnet chồng lấn có thể chọn route/source khác mong đợi. Nếu firewall phía server chỉ cho phép một dải nguồn, **IP nguồn sai** đủ khiến TCP bị chặn dù gói có route ra ngoài.

## 9. Các tình huống thực hành: từ hiện tượng đến bằng chứng

### Tình huống A — IP có nhưng không đến được gateway

**Triệu chứng:** Máy Linux có `192.0.2.130` và gateway cấu hình `192.0.2.1`; các kết nối ngoài LAN timeout.

**Phép kiểm tra:**

```bash
ip -br -4 address
ip -4 route
ip -4 route get 198.51.100.20
ip -4 neigh show
```

Giả sử kết quả cho biết `192.0.2.130/26`, default `via 192.0.2.1` và neighbor gateway không phân giải được.

**Phân tích:** Theo prefix `/26`, `192.0.2.1` không thuộc subnet `192.0.2.128/26`. Đây là dấu hiệu cấu hình có thể mâu thuẫn; cần đối chiếu thiết kế VLAN, DHCP lease, static route/`onlink` và proxy ARP. Nếu không có cơ chế đặc biệt, cấu hình gateway có khả năng sai hoặc prefix cần được kiểm tra.

**Không kết luận:** “Gateway đã chết” chỉ từ việc không nhận ICMP hoặc ARP ở một điểm đo.

**Đối chứng hữu ích:** Một máy cùng VLAN hoạt động bình thường có IP/prefix/gateway nào? Switch port của máy lỗi đang thuộc VLAN nào? Nếu hai máy cùng một VLAN nhưng cấu hình khác, xác suất lỗi cấp phát/cấu hình trên máy tăng.

### Tình huống B — Thiết bị truy cập Internet được, nhưng một dải nội bộ lỗi

**Triệu chứng:** Truy cập các IP Internet bình thường; truy cập `10.80.5.20` thất bại sau khi bật VPN.

**Quan sát giả định:**

```text
10.80.0.0/16  via 10.40.8.1 dev tun0
10.80.5.0/24  via 192.0.2.129 dev enp1s0
default       via 192.0.2.129 dev enp1s0
```

**Phân tích:** Route `10.80.5.0/24` cụ thể hơn `10.80.0.0/16`, nên gói tới `10.80.5.20` có thể đi Ethernet. Vấn đề nằm ở **lựa chọn route**, chưa cần nghi DNS hay server. Đối chiếu VPN split tunnel, route do phần mềm/nhóm IT đưa vào, policy routing và thay đổi sau khi VPN kết nối. Đo lại từ đúng ứng dụng/namespace, không chỉ từ host.

**Không tự làm:** Xóa route hoặc đổi metric ngay trên hệ thống sản xuất. Trước tiên xác định tuyến được thiết kế và ghi lại route hiện tại để có thể khôi phục.

### Tình huống C — Hai default gateway và IP nguồn thay đổi

**Triệu chứng:** Laptop Windows vừa nối Ethernet vừa kết nối Wi-Fi. API nội bộ chỉ cho phép IP từ dải Ethernet, nhưng lúc kết nối được lúc timeout.

**Hướng kiểm tra:**

```powershell
Get-NetIPConfiguration
Get-NetIPInterface -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0'
Find-NetRoute -RemoteIPAddress 198.51.100.20
```

Ghi lại **InterfaceAlias, InterfaceMetric, RouteMetric, NextHop, IP nguồn được chọn** và đối chứng khi một adapter tạm thời không tham gia đường đi, trong phạm vi thử nghiệm được phép. Nếu route/source khác theo trạng thái kết nối, phối hợp với thiết kế mạng để sửa chính sách lựa chọn đường hoặc cấp phát địa chỉ; không quy hết cho ứng dụng.

Có thể máy đi qua proxy hoặc NAT nên server thấy địa chỉ nguồn **khác** địa chỉ local của host. Khi chính sách server phụ thuộc IP nguồn, cần đối chiếu firewall/NAT log hoặc thông tin phía server.

### Tình huống D — Ứng dụng chạy trong container lỗi, nhưng host curl thành công

**Triệu chứng:** `curl` từ host Linux đến `api.example.com` thành công; cùng lệnh trong container timeout.

**Điều cần thu thập:**

1. IP/prefix, default gateway, route tới IP đích **trong container**.
2. IP/prefix, bridge/network, route và NAT/policy **trên host hoặc node**.
3. DNS resolver và IP mà hai môi trường thực tế phân giải được.
4. TCP thử tới IP/cổng trên cả hai môi trường, timestamp và log egress/firewall nếu cần.

**Phân tích:** Container thường có network namespace/route khác; gateway container có thể là bridge hoặc overlay. Host đi được **không chứng minh** network của container đúng. Một container có thể không có default route, bị policy chặn hoặc dùng source IP/NAT khác dù host vẫn hoạt động. Không áp dụng trực tiếp cấu hình mạng host lên container khi chưa hiểu mô hình mạng.

### Tình huống E — IPv4 được, IPv6 thất bại

**Triệu chứng:** Trình duyệt đôi khi chậm truy cập hostname có cả A/AAAA; `curl -4` thành công trong khi `curl -6` thất bại từ cùng máy.

**Điều tra:**

```bash
ip -6 address
ip -6 route
ip -6 route get 2001:db8:20::10
ip -6 neigh show
```

So sánh default IPv6 route, địa chỉ nguồn, Neighbor Discovery, chính sách ICMPv6 và đường đi tới đích. IPv4 và IPv6 có thể sử dụng các tuyến/thiết bị riêng. Nếu IPv6 không có default route hợp lệ hoặc chỉ có link-local, cần điều tra cấu hình IPv6/Router Advertisement/DHCPv6 theo thiết kế, thay vì thay DNS cho cả hệ thống.

## 10. Gói công cụ xác minh sau khi biết địa chỉ và tuyến

Địa chỉ/prefix/gateway là **điểm bắt đầu**, không phải kết quả cuối cùng của Network Troubleshooting. Sau khi xác định route đúng, chuyển sang đo tầng tiếp theo:

| Tầng / câu hỏi | Linux | Windows | Cách đọc |
|---|---|---|---|
| Interface có địa chỉ mong đợi? | `ip -br addr` | `Get-NetIPConfiguration` | Đối chiếu IP/prefix với thiết kế |
| Next hop cho đích là gì? | `ip route get <IP>` | `Find-NetRoute -RemoteIPAddress <IP>` | Nhìn `via`, interface và source; đây là route dự kiến |
| Có phân giải neighbor của next hop? | `ip neigh` | `Get-NetNeighbor` | `FAILED` hoặc `INCOMPLETE` cần điều tra ARP/NDP và L2 |
| DNS trả IP nào? | `dig <hostname>` | `Resolve-DnsName <hostname>` | DNS đúng chưa bảo đảm kết nối IP |
| TCP cổng dịch vụ kết nối được? | `nc -vz -w 3 <IP> 443` hoặc `curl -v` | `Test-NetConnection <IP> -Port 443` | Timeout và refused khác nhau; chưa kết luận TLS/HTTP |
| TLS và HTTP đáp ứng thế nào? | `curl -v https://<host>/` | `curl.exe -v https://<host>/` | Kiểm tra lỗi chứng chỉ, handshake và HTTP status |
| Trên dây có gói ở điểm đo không? | `tcpdump` / Wireshark / tshark | Wireshark hoặc capture phù hợp | Nhìn ARP, SYN/SYN-ACK, ICMP, gói trả về; điểm đo có giới hạn |

Một phép thử đơn lẻ không chứng minh toàn bộ đường đi. `ping` tới gateway có thể timeout vì ICMP bị chặn, trong khi TCP vẫn thành công. `traceroute` hoặc `tracert` có thể hiện hop không trả lời probe; đó không tự động là vị trí xảy ra lỗi. Nếu kết nối tới IP thành công nhưng hostname thất bại, chuyển sang điều tra DNS; nếu TCP tốt nhưng HTTPS lỗi, kiểm tra TLS/HTTP và log ứng dụng.

### 10.1. Bắt gói khi nghi ARP hoặc gateway

Trên Linux có quyền capture:

```bash
# Chạy trên interface thực sự được route chọn.
# Thu trong khoảng ngắn và kết hợp quan sát neighbor.
sudo tcpdump -ni enp1s0 -e 'arp'
```

Nếu kết nối qua IPv6, ARP không xuất hiện: hãy quan sát ICMPv6 Neighbor Solicitation/Advertisement ở interface phù hợp. Khi thấy ARP Request lặp lại mà không nhận Reply tại client, có bằng chứng rằng **client chưa quan sát được đáp ứng tại điểm đó**; cần kiểm tra gateway/switch/VLAN hoặc điểm bên kia trước khi khẳng định thiết bị nào đã làm rơi gói.

Capture có thể chứa địa chỉ nội bộ, dữ liệu nhận dạng hoặc nội dung gói; chỉ thu lưu lượng được phép và chia sẻ ở phạm vi phù hợp. Lưu log/PCAP tại nơi quản lý có kiểm soát.

## 11. Những sai lầm dễ khiến quá trình chẩn đoán đi sai hướng

- **Chỉ xem địa chỉ IP, bỏ qua prefix:** Một máy `192.0.2.130/26` khác đáng kể với cùng IP `/24`; những đích bị coi là on-link cũng khác.
- **Xem default gateway mà không tra route tới đích:** Static route, VPN, policy routing và metric có thể thay đổi đường được chọn.
- **Lấy kết quả từ host để kết luận cho container:** Network namespace, bridge, NAT, VRF và route của ứng dụng có thể khác.
- **Nhầm IP nguồn local với IP mà server thấy:** NAT, reverse proxy, egress gateway có thể thay đổi địa chỉ; cần đối chiếu log ở điểm nhận.
- **Đánh đồng interface UP với Internet có thể truy cập:** Link hoạt động không đồng nghĩa ARP, routing, DNS, TCP và ứng dụng đều tốt.
- **Coi mọi gateway ngoài prefix là sai:** Thiết kế point-to-point, route on-link hoặc proxy ARP có thể hợp lệ; cần dựa vào tài liệu thiết kế và route hiệu lực.
- **Xóa route, đổi mask hoặc restart network trước khi ghi chứng cứ:** Việc này làm mất trạng thái lỗi và có thể gây gián đoạn thêm. Ghi lại cấu hình, phạm vi ảnh hưởng và phép thử có thể lặp trước khi thay đổi.
- **Bỏ qua IPv6:** Một hostname có AAAA có thể làm ứng dụng chọn đường IPv6 dù người vận hành chỉ xem bảng route IPv4.

## 12. Mẫu ghi nhận sự cố cấu hình IP

Một bản ghi ngắn cần tách được **sự thật quan sát** và **giả thuyết**. Ví dụ giả định:

```text
Triệu chứng      : Không gọi được HTTPS tới 10.80.5.20:443 sau khi bật VPN
Mốc thời gian    : 2026-12-08 09:30–09:35 ICT (UTC+07:00), ví dụ minh họa
Nguồn thử        : Máy Linux A, ứng dụng chạy trên host (không phải container)
IP/interface     : enp1s0 192.0.2.130/26; tun0 10.40.8.23/32
Gateway khai báo : Ethernet 192.0.2.129; VPN next hop 10.40.8.1
Route tới đích   : 10.80.5.20 qua 192.0.2.129, dev enp1s0
IP nguồn dự kiến : 192.0.2.130 (từ ip route get)
Đối chứng        : Các IP Internet ngoài VPN vẫn truy cập được
Bằng chứng thêm  : TCP 443 timeout qua đường hiện chọn; ghi timestamp/log
Giả thuyết       : Route cụ thể hơn đang đẩy đích VPN sang Ethernet
Chưa xác nhận    : Lỗi thực tại firewall, server hay đường về sau next hop
Bước tiếp        : Đối chiếu thiết kế split tunnel và log route/VPN;
                   so sánh kết quả từ máy có kết nối thành công
Sau thay đổi     : Tra route lại, thử TCP/TLS/HTTP nhiều lần từ cùng nguồn
```

Địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `2001:db8::/32` trong bài được dùng làm địa chỉ tài liệu; địa chỉ `10.80.5.20` ở đây cũng là ví dụ giả định. Khi ghi nhận một sự cố thật, cần dùng **địa chỉ đích thực**, xác định múi giờ, mô tả nguồn chạy lệnh, tránh đưa token và thông tin truy cập nhạy cảm vào báo cáo chung.

## 13. Bài tập tự kiểm tra

### Bài tập 1 — Tính mạng và nhận diện gateway

Máy A được gán `10.20.8.77/27`. Thiết kế ghi gateway `10.20.8.65`.

1. Subnet mask dạng thập phân là gì?
2. Network address, broadcast address và dải host thông thường là gì?
3. `10.20.8.100` có cùng prefix on-link với máy A không?
4. Gateway `10.20.8.65` có phù hợp trong mạng IPv4 Ethernet thông thường không?

**Đáp án có giải thích:** `/27` là `255.255.255.224`, block size 32 ở octet cuối. `10.20.8.77` thuộc `10.20.8.64/27`, broadcast `10.20.8.95`, host thông thường `10.20.8.65–10.20.8.94`. IP `10.20.8.100` nằm ngoài prefix này. Gateway `10.20.8.65` nằm trong dải host; phù hợp về mặt subnet, nhưng còn phải xác minh thiết bị có thực sự dùng IP đó và route có chọn nó không.

### Bài tập 2 — Vì sao một đích đi sai interface?

Route tại một máy có hai interface:

```text
10.10.0.0/16 via 10.40.8.1 dev tun0 metric 50
10.10.4.0/24 via 192.0.2.129 dev enp1s0 metric 100
default via 192.0.2.129 dev enp1s0 metric 100
```

Đích `10.10.4.18` dùng route nào? Vì sao route có metric 100 vẫn được ưu tiên?

**Đáp án:** Nếu không có policy/VRF đặc biệt can thiệp, route `10.10.4.0/24` cụ thể hơn `10.10.0.0/16`, nên gói đi `enp1s0` qua `192.0.2.129`. So sánh metric không thay thế nguyên tắc longest prefix match.

### Bài tập 3 — Không có default route

Một máy có `192.0.2.130/26` và route on-link `192.0.2.128/26` nhưng **không có default route**, cũng không có route cụ thể tới `198.51.100.20`.

- Máy có thể giao tiếp với `192.0.2.140` không?
- Máy có thể gửi tới `198.51.100.20` theo bảng route đã nêu không?
- Cần lệnh nào để xác nhận trước khi thiết lập gateway?

**Đáp án:** Có thể có đường IP on-link tới `192.0.2.140`, còn phải xác minh ARP/L2 và trạng thái máy đích. Không có route phù hợp tới `198.51.100.20` nên máy thiếu đường gửi IP theo bảng route đã cho. Dùng `ip -4 route get 198.51.100.20` hoặc `Find-NetRoute` tương ứng và đối chiếu thiết kế cấp phát gateway.

### Bài tập 4 — So sánh host và container

Host Linux gọi HTTPS thành công; container cùng máy timeout. Nêu **ít nhất năm thông tin** cần thu từ đúng nơi ứng dụng chạy trước khi sửa firewall.

**Gợi ý:** IP/prefix container; default gateway/route tới IP đích; nguồn IP thực và đường NAT; interface/namespace/bridge; resolver DNS/địa chỉ sau phân giải; kết quả TCP 443, timestamp và firewall/egress log.

### Bài tập 5 — Hai họ địa chỉ khác nhau

Máy có IPv4 hợp lệ và `ping` IPv4 tới gateway thành công; kết nối một hostname có cả A và AAAA vẫn chập chờn. Nêu phép đo giúp phân biệt lỗi IPv6 với lỗi DNS hoặc lỗi server.

**Gợi ý:** Kiểm tra `dig A`/`dig AAAA`, route/source IPv6, default gateway link-local và Neighbor Discovery; so sánh `curl -4` với `curl -6` tới cùng hostname, ghi cổng, timestamp và HTTP/TLS outcome. Cần bảo đảm hai phép thử thực sự tới những địa chỉ/đường dự kiến trước khi kết luận.

---

**Ghi nhớ:** Chẩn đoán IP hiệu quả luôn phải trả lời đồng thời: **“Địa chỉ và prefix của giao diện là gì? Route cho đúng đích chọn next hop và interface nào? IP nguồn nào sẽ được dùng? Kết quả đo gói tin và dịch vụ có xác nhận đường đi ấy không?”**. Khi bốn câu hỏi này được trả lời bằng dữ liệu, bạn có thể khoanh vùng lỗi cấu hình IP/gateway mà không làm mất dấu vết do thay đổi mạng theo suy đoán.

