# Nhận diện xung đột subnet với VPN hoặc mạng bên ngoài

Một lập trình viên bật VPN công ty và chạy API trong Docker. Trên **host**, `curl https://orders.corp.example` thành công, nhưng **bên trong container** request timeout. DNS của container trả đúng `172.20.31.45`; container cũng có default gateway và Internet vẫn hoạt động. Người vận hành nghi firewall chặn TCP/443 hoặc Docker DNS bị hỏng. Khi kiểm tra mới thấy Docker bridge đang dùng **`172.20.0.0/16`**, trùng dải mạng có server công ty ở cuối đường VPN. Vì `172.20.31.45` nằm trong mạng kết nối trực tiếp của container, kernel container có thể **ARP tìm host này trên Docker bridge** thay vì gửi qua gateway/VPN. Sửa DNS, tăng timeout hoặc mở firewall chưa giải quyết được xung đột định tuyến.

Bài thuộc chương **Docker và container** của module `NETWORK_TROUBLESHOOTING`. Mục tiêu là tìm bằng chứng về **trùng hoặc chồng lấn CIDR (subnet overlap)** giữa Docker, mạng LAN/VPN, cloud VPC hoặc site từ xa; phân biệt lỗi DNS, routing, NAT, firewall, TCP, TLS và HTTP; kiểm tra bằng lệnh chỉ đọc trước khi đề xuất thiết kế lại địa chỉ có phê duyệt. Bài chủ yếu trình bày Docker Engine trên Linux; Docker Desktop/Windows/WSL2 và network drivers khác có các lớp ảo hóa bổ sung, phải xác định đúng nơi thực hiện route lookup.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích vì sao **CIDR chồng lấn** làm một IP từ xa bị coi là **on-link**, hoặc làm host chọn route qua Docker bridge thay cho VPN.
- Tính được khi nào hai IPv4 subnets giao nhau; dùng **longest-prefix match**, metric và policy routing để phân biệt đường được chọn, không mặc định “route thêm sau sẽ thắng”.
- Tách **route trong container namespace** với **route trên Docker host, Docker Desktop VM/WSL2, VPN client và gateway ngoài**.
- Đọc `docker network inspect`, `docker inspect`, `docker info`, `ip address`, `ip route get`, `ip rule`, `Get-NetRoute` và `tcpdump` đúng phạm vi, không tạo/xóa network.
- Phân biệt **Docker default bridge**, **user-defined bridge**, **overlay**, Docker Compose networks và nhiều network attachments; hiểu subnet từ IPAM khác published port.
- Chẩn đoán theo chiều packet từ app → container interface → veth/bridge → host routing/NAT → VPN → remote server và chiều trả lời.
- Tách xung đột subnet khỏi **split DNS, IPv4/IPv6, proxy, PMTU/VPN encapsulation, conntrack/NAT và policy egress**.
- Đề xuất phương án **IPAM không trùng, route/VPN điều chỉnh theo thiết kế**, ghi blast radius, backup/rollback và xác nhận sau thay đổi.

## 2. Xung đột subnet là gì?

**Subnet overlap** xảy ra khi hai miền mạng IP dùng **cùng một dải hoặc hai CIDR có các địa chỉ giao nhau**, trong khi các địa chỉ đó thực tế phải đại diện **hai miền mạng tách biệt**.

~~~text
Đường Docker bridge:
  172.20.0.0/16    → container 172.20.0.7

Đường VPN công ty:
  172.20.0.0/16    → orders.corp.example = 172.20.31.45

Một destination 172.20.31.45 thuộc cả hai dải.
Kernel cần quyết định route nào dùng, không thể suy từ hostname.
~~~

**Không phải mọi hai subnet bằng nhau đều lập tức gây lỗi:** trong hai namespace hoàn toàn cô lập, địa chỉ trùng có thể là chủ đích. Sự cố xuất hiện khi **một luồng cần định tuyến giữa hai miền có địa chỉ chồng lấn**, hoặc routing/NAT/neighbor/ACL không thể phân biệt chúng theo policy hiện hữu.

### 2.1. Các dạng trùng/chồng lấn cần phát hiện

| Dạng | Ví dụ | Dấu hiệu |
| --- | --- | --- |
| **Trùng hệt** | Docker `172.20.0.0/16`; VPN `172.20.0.0/16` | Hai miền cùng dải; route cùng prefix hoặc container coi remote IP on-link |
| **Docker subnet rộng hơn VPN** | Docker `172.20.0.0/16`; VPN `172.20.31.0/24` | Host có thể ưu tiên VPN /24; container vẫn có connected /16 |
| **Docker subnet hẹp hơn remote route** | Docker `10.30.8.0/24`; VPN `10.30.0.0/16` | IP `10.30.8.42` dễ chọn Docker /24, các địa chỉ VPN ngoài /24 có thể vẫn hoạt động |
| **Hai Docker networks overlap** | Bridge A `10.44.0.0/16`; Bridge B `10.44.5.0/24` | Docker IPAM có thể từ chối tùy driver/address space; cần xem networks thực |
| **Container network và LAN vật lý overlap** | Bridge `192.168.1.0/24`; mạng Wi-Fi `192.168.1.0/24` | Host/namespace route, ARP, port publishing và VPN có thể nhiễu |
| **Overlay/VPN/remote VPC overlap** | Swarm overlay `10.80.0.0/16`; VPC remote `10.80.0.0/16` | Route/encapsulation bị mơ hồ; không chỉ vấn đề bridge |

Sự cố còn có thể xảy ra với **IPv6 ULA**, chẳng hạn Docker IPv6 subnet `fd12:3456:789a::/64` trùng subnet của đường VPN. Cần đọc cấu hình IPv6 thực; nhiều cài đặt Docker **không bật IPv6 cho mọi bridge** theo cùng cách.

## 3. Mô hình luồng: container → Docker host → VPN → mạng công ty

~~~mermaid
flowchart LR
    A["Container netns<br/>eth0: 172.20.0.7/16"] -->|"veth pair"| B["Docker bridge trên host<br/>172.20.0.1/16"]
    B --> H["Host routing, forwarding, NAT<br/>policy và conntrack"]
    H --> V["VPN tun0 / wg0 / secure client"]
    V --> S["Mạng công ty<br/>172.20.31.45:443"]
    H --> I["Internet/LAN khác"]
~~~

Sơ đồ là **một kiểu triển khai Linux phổ biến**, không phải topology mặc định mọi hệ thống. Trên Docker Desktop Windows/macOS, Linux engine chạy trong VM hoặc môi trường ảo và luồng có thể qua **virtual networking, WSL2, host proxy/VPN integration**; các route Docker bridge thường không hiển thị trên Windows host như một `docker0` Linux gốc.

### 3.1. Packet đi qua những quyết định nào?

1. Ứng dụng có URL/hostname; DNS trả địa chỉ đích. Nếu DNS sai, chưa có lý do gọi subnet overlap.
2. **Container kernel** tra route tới IP đích trong **network namespace** của container.
3. Nếu IP thuộc connected subnet của `eth0`, container xử lý next hop **trực tiếp trên link** (ARP/neighbor đối với IPv4 hoặc ND với IPv6); nó **không gửi theo default route qua bridge gateway** như một đích ngoài subnet.
4. Nếu destination **không on-link**, container gửi packet đến gateway Docker qua veth/bridge.
5. **Host kernel** tiếp tục route lookup, forward, netfilter/conntrack/SNAT nếu phù hợp; lựa chọn VPN hay LAN tùy route/policy.
6. VPN gateway/corporate firewall định tuyến đến remote service, và chiều trả lời phải có route/NAT state hợp lệ.
7. TCP handshake, TLS certificate/SNI và HTTP status quyết định dịch vụ hoàn thành hay không.

**Hai route lookup là hai câu hỏi riêng**: container quyết định có gửi tới gateway không; host mới quyết định forward ra VPN hay LAN cho những packet đã tới host đúng đường.

## 4. CIDR và nguyên tắc longest-prefix match

### 4.1. Đọc subnet /16, /24

Với IPv4:

| CIDR | Netmask | Dải địa chỉ đại diện | Ví dụ thuộc dải? |
| --- | --- | --- | --- |
| `172.20.0.0/16` | `255.255.0.0` | `172.20.0.0–172.20.255.255` | `172.20.31.45`: có |
| `172.20.31.0/24` | `255.255.255.0` | `172.20.31.0–172.20.31.255` | `172.20.31.45`: có |
| `10.30.8.0/24` | `255.255.255.0` | `10.30.8.0–10.30.8.255` | `10.30.8.42`: có |
| `10.30.0.0/16` | `255.255.0.0` | `10.30.0.0–10.30.255.255` | `10.30.8.42`: có |

Một IPv4 CIDR `a/b` gồm các địa chỉ có **b bit đầu giống prefix**. Hai dải IPv4 chồng lấn nếu **ít nhất một địa chỉ IP** thuộc cả hai. Để kiểm tra nhanh khi đã được chuẩn hóa về network address, so khoảng [start,end] của hai subnet:

\[
\mathrm{overlap}\iff
\max(\mathrm{start}_A,\mathrm{start}_B)
\leq
\min(\mathrm{end}_A,\mathrm{end}_B).
\]

Một subnet /24 nằm trong subnet /16 **vẫn là overlap**, không cần hai network address giống hệt.

### 4.2. Route được chọn ra sao?

Trong bảng FIB IPv4/IPv6 thông thường, trước hết xét policy/routing table thích hợp, sau đó ưu tiên **prefix khớp dài nhất**:

~~~text
10.30.8.0/24  dev br-abc    (Docker)
10.30.0.0/16  dev tun0      (VPN)
0.0.0.0/0     via 192.168.1.1

Đích 10.30.8.42:
  /24 thắng /16, nên route dev br-abc nếu cùng ngữ cảnh lookup.

Đích 10.30.9.42:
  không nằm /24, khớp /16 qua tun0.
~~~

**Metric không cứu được một route /16 khi có route /24 đang hợp lệ** trong cùng policy lookup: longest-prefix match xét trước metric của routes khác độ dài. Nhưng nếu hai routes **cùng prefix** (ví dụ Docker /16 và VPN /16), metric, table preference, route type và policy có thể quyết định, hoặc cấu hình route có thể xung đột/bị từ chối. Không mặc định “Docker luôn thắng VPN” hoặc “VPN được bật sau sẽ thắng”.

### 4.3. Source address, routing policy và VRF

Linux có thể có `ip rule`, multiple routing tables, `fwmark`, source-based policy routing và VRF. Vì vậy chỉ nhìn `ip route show` bảng main có thể thiếu tuyến thực. Khi điều tra phải hỏi:

- Lệnh chạy trong **namespace nào**?
- Route lookup có đúng **source IP, mark, ingress interface/VRF** của packet không?
- Docker/overlay/VPN đã thêm route vào bảng nào?
- Route thực thay đổi khi bật/tắt VPN hoặc khi endpoint đổi IP family không?
- Destination là IP **đã resolve thực** hay chỉ một hostname?

## 5. Ba kiểu xung đột thường gây lỗi khác nhau

### 5.1. Container coi IP VPN là on-link

~~~text
Container:
  eth0        172.20.0.7/16
  default     via 172.20.0.1 dev eth0
  connected   172.20.0.0/16 dev eth0

Corporate target:
  orders.corp.example -> 172.20.31.45

ip route get 172.20.31.45:
  172.20.31.45 dev eth0 src 172.20.0.7

Kết quả có thể:
  ARP "Who has 172.20.31.45?" trên Docker bridge;
  không có reply vì server thật nằm ở VPN;
  TCP SYN tới remote service không ra đúng VPN.
~~~

Ngay cả khi **host** có route `172.20.31.0/24 dev tun0` và trực tiếp gọi service tốt, container có thể tiếp tục nghĩ `172.20.31.45` cùng subnet `/16`. Host **không tham gia route decision** nếu packet chưa được container gửi tới gateway.

### 5.2. Host chọn Docker bridge thay cho VPN

~~~text
Linux host:
  172.20.0.0/16 dev br-abc      src 172.20.0.1
  172.20.0.0/16 dev tun0        metric 200

Nếu route cho destination 172.20.31.45 chọn br-abc:
  host phát ARP trên bridge thay vì ra tun0.
~~~

**Phải xem kết quả `ip route get 172.20.31.45`**, không suy từ thứ tự dòng trong route table. Sự cạnh tranh có thể đổi theo VPN connect/disconnect, interface link state, metric và policy.

### 5.3. Địa chỉ Docker subnet rộng che một phần mạng công ty

~~~text
Docker connected network:   10.30.8.0/24
VPN company route:          10.30.0.0/16
Remote service A:           10.30.8.42   → có thể sai route Docker
Remote service B:           10.30.9.42   → có thể đi VPN tốt
~~~

Đây là lý do **“một server công ty lỗi, server khác vẫn hoạt động”** phù hợp với overlap. Xung đột chỉ ảnh hưởng IP nằm trong phần **giao nhau**, không bắt buộc làm toàn bộ VPN hay Internet mất kết nối.

## 6. Đừng nhầm overlap với các nguyên nhân cạnh tranh

| Triệu chứng | Có thể là overlap? | Cần loại trừ |
| --- | --- | --- |
| Container DNS resolve đúng private IP nhưng TCP timeout | Có, nhất là IP nằm trong bridge subnet | VPN route, firewall, conntrack, server listener, proxy |
| Host gọi được, container không | Rất đáng nghi **route trong namespace** | Container DNS/env, user permission, NAT egress, MTU |
| Chỉ một dải remote /24 bị lỗi | Có nếu nằm trong Docker /16 hoặc /24 | Remote ACL, route specificity, split tunnel |
| Container không resolve hostname nội bộ | Chưa chứng minh overlap | Docker DNS, VPN split DNS, resolver cache/search domain |
| TCP SYN/SYN-ACK đi được nhưng TLS verify fail | Overlap không phải giả thuyết chính | SNI/SAN/CA/chain, clock, proxy inspection |
| HTTP 502/504 từ reverse proxy | Có thể proxy upstream route tới subnet trùng | Backend health, DNS proxy, proxy conntrack, policy |
| HTTP/QUIC chỉ fail sau idle | Có thể NAT/UDP state hơn là overlap | conntrack UDP timeout, NAT rebinding, keepalive |
| Chỉ gói lớn treo, gói nhỏ PASS | Không đặc trưng overlap | PMTUD/tunnel overhead, ICMP Packet Too Big |
| Docker containers mới không tạo được | Có thể Docker IPAM phát hiện overlapping pool | Network allocation conflict, exhaustion, driver constraint |
| Một server public TCP/443 lỗi | Không mặc định overlap | DNS/CDN, firewall, egress proxy, TLS/HTTP |

**Một địa chỉ nằm trong hai CIDR là bằng chứng overlap về mặt cấu hình, không tự chứng minh mọi packet liên quan đều bị drop.** Phải đọc **route thực ở namespace và host**, packet/neighbor trace cùng thời điểm.

## 7. Bước đầu: xác nhận đúng Docker context và nền tảng

Docker CLI có thể đang nói chuyện với **một Docker Engine remote** hoặc Docker Desktop VM, không nhất thiết là daemon của Linux host nơi bạn gõ lệnh.

~~~bash
# Lệnh chỉ đọc, chạy trên host/terminal được cấp quyền
docker context show
docker context ls
docker version
docker info

# Chỉ liệt kê mạng và containers trong engine đang chọn
docker network ls
docker ps --no-trunc
~~~

Đọc `docker info` trong phạm vi quyền hạn: output có thể chứa thông tin hệ thống, registry/proxy và hạ tầng; không đưa toàn bộ vào ticket công khai. Ghi rõ **Engine host/context, Linux vs Docker Desktop, rootless mode, version, network driver** và môi trường VPN.

### 7.1. Vì sao context quan trọng?

- `docker context show` là **context mà CLI dùng**, không phải bằng chứng lệnh `ip route` sau đó chạy trên đúng engine host.
- Với Docker Desktop Windows/macOS, Docker Engine dùng VM/môi trường ảo, Linux bridge routes thường tồn tại **bên trong môi trường Engine**.
- Với `docker context` remote, `docker network inspect` phản ánh networks **trên remote Engine**, không phải VPN/subnet của laptop local.
- Với rootless Docker, network stack có thể dùng **userspace networking** như RootlessKit/slirp4netns/pasta tùy cấu hình; không giả định có `docker0` và NAT iptables giống rootful bridge.

**Chỉ so route “host” với Docker network nếu host đó thực sự là nơi container packets được xử lý.**

## 8. Đọc Docker networks và IPAM mà không sửa trạng thái

~~~bash
# Danh sách Docker networks (read-only)
docker network ls

# Đọc network mặc định; thường tên bridge, subnet thực phải xem
docker network inspect bridge

# Nếu đã biết tên network của ứng dụng:
docker network inspect app_net

# Liệt kê container và xem network attachment (thay tên hợp lệ)
docker inspect app-api
~~~

Trong output `docker network inspect`, chú ý:

| JSON field/nhóm | Ý nghĩa | Điều cần đối chiếu |
| --- | --- | --- |
| `Name`, `Id` | Network identity | Đúng network của service lỗi, tránh nhầm tên Compose |
| `Driver` | `bridge`, `overlay`, `macvlan`, v.v. | Topology/routing khác từng driver |
| `Scope` | Network local hay swarm | Node/Engine nào thực quản lý |
| `IPAM.Config[].Subnet` | CIDR Docker network | So với VPN, LAN, VPC, remote services |
| `IPAM.Config[].Gateway` | Gateway của subnet Docker | Phân biệt bridge gateway và VPN gateway |
| `Options` | Các options network cụ thể | Bridge name, forwarding, mode nếu có |
| `Containers` | Các endpoints được network attach | IP/MAC của container, đúng app? |
| `IPv6` / IPv6 config | IPv6 network có được bật/cấp prefix | So với VPN IPv6 ULA nếu áp dụng |

Một output ví dụ **rút gọn**:

~~~json
{
  "Name": "app_net",
  "Driver": "bridge",
  "IPAM": {
    "Config": [
      {
        "Subnet": "172.20.0.0/16",
        "Gateway": "172.20.0.1"
      }
    ]
  },
  "Containers": {
    "...": {
      "Name": "app-api",
      "IPv4Address": "172.20.0.7/16"
    }
  }
}
~~~

Đây là **dữ liệu mẫu**, không phải cấu hình thực của user. Network name `app_net` có thể được Compose đặt thành tên dạng `<project>_<network>`; dùng tên từ `docker network ls`, không tự suy.

### 8.1. Docker network mặc định và user-defined bridge

- Linux rootful Docker Engine thường có **default bridge** tên `bridge`, thường gắn với `docker0`, nhưng **subnet không được đoán từ kinh nghiệm**.
- **User-defined bridge** được Docker/IPAM gán dải mạng nếu không chỉ định; các mạng Compose thường thuộc nhóm này.
- Docker có thể từ chối tạo một network vì **overlap với network trong address space nó quản lý**, nhưng **không được tin rằng allocator đã kiểm và tránh toàn bộ VPN/LAN/remote VPC trong mọi môi trường**.
- Network được tạo **trước khi VPN bật** có thể hợp lệ tại thời điểm tạo nhưng xung đột sau khi VPN client thêm route.
- Hai Docker networks có thể ở **daemon/host khác nhau** và dùng cùng subnet theo chủ đích; vấn đề bùng lên khi chúng cần định tuyến qua nhau.

### 8.2. Một container có nhiều network attachments

Container có thể được attach vào nhiều networks, mỗi interface có connected route. Khi đó:

~~~text
eth0: 172.20.0.7/16   (app_net)
eth1: 10.30.8.7/24    (backend_net)
default: via 172.20.0.1 (ví dụ)

Đích 10.30.8.42 → trực tiếp qua eth1
Đích 172.20.31.45 → trực tiếp qua eth0
Đích 10.60.2.30 → qua default gateway (nếu không có route cụ thể)
~~~

Một default route đúng **không sửa các connected routes** đang chồng lấn. Docker có các tùy chọn liên quan ưu tiên gateway theo network/phiên bản; khi chẩn đoán chỉ tin **route trong container thực tế**, không giả định thứ tự attach network luôn quyết định default route.

## 9. Đọc địa chỉ, route và neighbor bên trong container

Nếu container đang chạy và bạn có quyền quan sát, không nhất thiết phải cài thêm package:

~~~bash
# Đọc IP/route/container DNS; các công cụ có thể không có trong image tối giản
docker exec app-api sh -c 'ip -br addr; ip -4 route; ip -6 route'
docker exec app-api sh -c 'cat /etc/resolv.conf'

# Route lookup tới IP đích lỗi, đúng namespace của container
docker exec app-api sh -c 'ip -4 route get 172.20.31.45'

# Đọc neighbor table nếu có iproute2
docker exec app-api sh -c 'ip -4 neigh show'
~~~

`docker exec` chạy một **process mới** bên trong container (không thay network config trong các ví dụ này), nhưng vẫn có tác động nhỏ đến hệ thống và có thể bị hạn chế bởi read-only runtime/security policies. Với image distroless/scratch không có `sh` hoặc `ip`, **không tự cài apt/apk, không rebuild image production** chỉ để có công cụ. Admin có thể đọc namespace bằng các công cụ quan sát bên ngoài theo quy trình được cấp phép, và phải ghi rõ nó có khớp network namespace của app hay không.

### 9.1. Cách diễn giải `ip route get` trong container

**Mẫu nghi overlap:**

~~~text
$ ip -4 route get 172.20.31.45
172.20.31.45 dev eth0 src 172.20.0.7
~~~

Không có `via 172.20.0.1`; đích được coi là **on-link** qua interface container. Nếu không có container/peer nào thực sự nắm `172.20.31.45` trên bridge, ARP không được giải, ứng dụng có thể timeout. **Bằng chứng mạnh hơn**: neighbor entry unresolved/failed và không thấy TCP SYN rời egress VPN ở đúng cửa sổ.

**Mẫu có route tới gateway:**

~~~text
$ ip -4 route get 10.60.2.30
10.60.2.30 via 172.20.0.1 dev eth0 src 172.20.0.7
~~~

Gói này sẽ được container gửi đến bridge gateway. **Không được kết luận VPN tốt**: host còn cần route tới `10.60.2.30`, forwarding/NAT/return path, firewall và remote listener.

### 9.2. ARP/neighbor chưa đủ để kết luận

Một neighbor entry `FAILED` cho remote IP đang bị coi on-link **phù hợp** lỗi subnet overlap. Nhưng neighbor thất bại cũng có thể do L2 bridge/cable/virtual switch vấn đề, host không phản hồi ARP hoặc policy ARP proxy. Nếu remote IP hợp lệ trên chính link Docker (ví dụ container khác), đó là tình huống khác. Luôn ghép **IPAM topology, route, capture ARP và packet đi/không đi qua gateway**.

## 10. Đọc route của Linux host và đường VPN

Trên **Linux host thực sự chạy Docker Engine**:

~~~bash
# Interface và địa chỉ đang tồn tại
ip -br link
ip -br address

# IPv4/IPv6 routes và policy rules (chỉ đọc)
ip -4 route show table main
ip -6 route show table main
ip -4 rule show
ip -6 rule show

# Quan sát route được chọn tới remote service IP
ip -4 route get 172.20.31.45

# Nếu có mark/VRF/policy theo source, cần tái hiện context phù hợp,
# không coi một lệnh route get từ shell là toàn bộ thực tế.
~~~

**Tập trung hai thời điểm:** VPN **đã kết nối** và lúc **chưa kết nối** nếu bạn có sẵn số liệu hoặc được phép quan sát sau khi người dùng thay đổi kết nối. Bật/tắt VPN của người đang làm việc là một **thao tác ảnh hưởng network**; không tự ngắt VPN production để “thử”.

### 10.1. So route thực với Docker IPAM

~~~text
Docker network inspect app_net:
  Subnet = 172.20.0.0/16

Host ip -4 route:
  172.20.0.0/16 dev br-abc proto kernel src 172.20.0.1
  172.20.31.0/24 dev tun0  ... (VPN)

Host ip route get 172.20.31.45:
  ... dev tun0 ...           (VPN /24 thắng host Docker /16)

Container ip route get 172.20.31.45:
  ... dev eth0 ...           (container vẫn coi on-link /16)
~~~

Đây là minh họa **“host OK, container FAIL”**. Host có route /24 của VPN mạnh hơn /16 Docker, nhưng container không gửi packet tới host gateway để host sử dụng /24. Không sửa route host /24 để chữa lỗi container on-link nếu chưa biết tác động.

### 10.2. Reverse path và return traffic

Một container dùng IP private Docker khi gửi qua host có thể được **masquerade/SNAT** để remote thấy source host/VPN IP. Nếu không SNAT hoặc firewall/VPN policy từ chối traffic NAT này, remote có thể không biết đường quay về subnet Docker. Do đó:

- **Host route đúng** + container route qua gateway **vẫn chưa đủ**.
- Phải kiểm tra NAT/conntrack, route chiều về, VPN policy, reply TCP SYN/ACK và counters.
- Nếu remote thấy packet source `172.20.0.7` nhưng không có route tới subnet này, reply có thể không quay về được.
- Nếu remote subnet **trùng với Docker subnet**, ngay cả một phương án NAT đơn giản cũng không tự giải quyết **destination overlap trong container namespace**.

## 11. Docker Desktop trên Windows và WSL2: đừng tìm docker0 ở sai nơi

Docker Desktop Windows thường chạy Linux containers qua **WSL2 backend hoặc môi trường VM**; macOS cũng có VM. Đường từ container tới VPN có thể đi qua VM virtual NIC, Windows host network stack, VPN/security agent, NAT và DNS/proxy integrations.

### 11.1. Công cụ chỉ đọc ở Windows host

~~~powershell
# Đúng Docker context trước
docker context show
docker network ls
docker network inspect bridge

# Địa chỉ và route của Windows host, không nhất thiết giống Docker VM
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4 |
    Select-Object DestinationPrefix,NextHop,InterfaceAlias,RouteMetric
Get-NetRoute -AddressFamily IPv6

# Host Windows có thể dùng VPN/split tunnel khác container/WSL2
Get-DnsClientServerAddress
Test-NetConnection -ComputerName vpn-service.corp.example -Port 443 -InformationLevel Detailed
~~~

Trong PowerShell, `Get-NetRoute` phản ánh Windows host. Nó **không thay** việc xem `docker network inspect` và container `ip route` trong Linux network namespace. Với Linux Docker Engine remote hoặc WSL2, Windows host có thể **không có route `172.20.0.0/16` giống Linux host rootful**.

### 11.2. Nếu WSL2 liên quan

~~~powershell
# Liệt kê distributions/mode, không chỉnh WSL networking
wsl.exe --list --verbose
~~~

Trong WSL distro có quyền, có thể đọc `ip route`/`ip addr` từ Linux, nhưng **không được giả định** một distro WSL user chia sẻ đúng namespace/network stack với Docker Desktop Engine. WSL2 có NAT/mirrored networking và VPN integrations tùy phiên bản/config; phải biết **Docker Engine thực chạy ở đâu**.

**Không khắc phục bằng việc chỉnh Windows route metric bừa bãi** khi container lại có on-link route riêng. Đồng thời lưu ý Docker Desktop networking/proxy settings có thể làm traffic khác rootful Linux Docker; kiểm cả DNS/proxy và VPN agent policy.

## 12. Docker bridge, published ports và NAT không phải cùng thứ

| Thành phần | Chức năng | Không giải quyết được gì tự động |
| --- | --- | --- |
| **Docker bridge subnet** | Cấp IP và connected route cho container/bridge | Không biết chắc toàn bộ VPN/VPC subnets bên ngoài |
| **Container default gateway** | Đưa packet tới host khi destination không on-link | Không được dùng cho IP bị coi nằm trong connected subnet |
| **SNAT/masquerade** | Thay source cho traffic egress, hỗ trợ return path | Không sửa destination route sai ngay trong container |
| **DNAT/published port** | Ánh xạ host:port vào container:port cho **inbound** | Không sửa container outbound route tới remote VPN |
| **DNS Docker/resolver** | Chuyển hostname thành IP, service discovery | Không sửa xung đột hai đường dùng cùng IP |
| **Firewall/conntrack** | Cho/chặn traffic, giữ state NAT | Không thể đảm bảo route tới hai miền IP trùng nhau |
| **VPN tunnel** | Kết nối remote private networks | Không có khả năng tự đổi địa chỉ Docker networks đã gán |

**Ví dụ:** `docker run -p 8080:80` có thể làm browser trên host vào container tốt, **không chứng minh** container có route đúng tới `172.20.31.45` qua VPN. Inbound port publishing và outbound client routing là hai vấn đề khác.

### 12.1. Dùng firewall counter để bổ trợ, không kết luận vội

Trong Linux host rootful Docker, các chính sách có thể liên quan `nftables`, `iptables`, Docker-managed chains, bridge networking và conntrack. Chỉ đọc khi có quyền:

~~~bash
# Quan sát để biết backend/rules, không sửa hoặc flush
sudo nft -a list ruleset
sudo iptables -t nat -S
sudo iptables -nvL FORWARD

# Nếu công cụ được cài và scope được cấp phép
sudo conntrack -S
~~~

Tùy bản Docker/kernel, firewall backend, rootless mode, Desktop VM và offload, rules/counters sẽ khác. **Không** chạy `iptables -F`, `nft flush ruleset` hay `systemctl restart docker` để chứng minh subnet overlap; chúng có thể làm mất lưu lượng/container của nhiều dịch vụ.

## 13. DNS split-horizon: phân biệt tên sai và đường tới IP sai

VPN doanh nghiệp có thể cấp **split DNS**: hostname `orders.corp.example` chỉ phân giải đúng khi DNS query đi qua resolver công ty. Docker container có thể dùng:

- DNS settings của Docker daemon/host.
- `/etc/resolv.conf` riêng của container.
- Docker embedded DNS, thường thấy là `127.0.0.11` trên các user-defined networks, phục vụ service discovery và chuyển tiếp external DNS theo cấu hình.
- Resolver riêng của app, DoH hoặc proxy DNS.

### 13.1. Chẩn đoán theo thứ tự

1. Từ host và container, ghi **hostname → A/AAAA được trả**, TTL/cache/response code trong cùng time window.
2. Nếu host trả `172.20.31.45` nhưng container trả NXDOMAIN hoặc IP public, điều tra **DNS/resolver/split DNS** trước.
3. Nếu cả hai trả **cùng `172.20.31.45`**, so route trong container và host/VPN — lúc đó overlap trở thành giả thuyết mạnh.
4. Nếu container có proxy, xác minh **proxy hay container** mới là bên phân giải origin.
5. Nếu có IPv6 AAAA, kiểm riêng IPv4/IPv6 và route; không suy một kết quả IPv4 áp được cho IPv6.

~~~bash
# Chỉ chạy nếu image có công cụ cần thiết
docker exec app-api sh -c 'cat /etc/resolv.conf; getent ahostsv4 orders.corp.example'

# Linux host: xem resolver nếu công cụ đã có
getent ahostsv4 orders.corp.example
resolvectl status
~~~

Nếu `getent`/`resolvectl` thiếu, không tự cài package lên production container. Có thể sử dụng telemetry/app logs hoặc công cụ quản trị phù hợp đã có. Đừng sửa `/etc/resolv.conf` để “khắc phục” trong lúc chưa biết route.

### 13.2. Vì sao ép IP chỉ là một phép tách lớp?

Một HTTPS test lab được cho phép:

~~~bash
# Chỉ endpoint nội bộ do bạn được phép truy cập.
# --resolve ép IP của hostname để tách DNS; giữ Host/SNI và TLS verify.
curl --noproxy '*' --connect-timeout 5 --max-time 15 \
  --resolve orders.corp.example:443:172.20.31.45 \
  https://orders.corp.example/health
~~~

Nếu chạy từ đúng namespace và bị route on-link sai, `--resolve` **không sửa được** lỗi; nó chỉ loại DNS khỏi các biến. `--noproxy '*'` yêu cầu cURL đi direct; chỉ dùng nếu policy cho phép và so với app đang chạy **direct**, không dùng để vượt proxy bắt buộc.

### 13.3. Không nhầm DNS được giải bởi proxy

Qua HTTP proxy với CONNECT tới hostname, ứng dụng có thể chỉ cần resolve IP **proxy**, còn proxy resolve **origin**. Host `curl` direct và container app qua proxy có thể cùng hostname nhưng khác DNS/path; do đó phải ghi **DIRECT hay PROXY** trước khi gán nguyên nhân overlap.

## 14. Bắt gói có mục tiêu: ARP trên bridge hay TCP SYN đi VPN?

Đây là bước quan trọng để chuyển giả thuyết “subnet overlap” thành bằng chứng đường đi. Sau khi xem `ip route get` từ container, chọn **ít nhất hai điểm capture**:

1. **Docker bridge/veth** trên Engine host: có ARP tìm **remote IP vốn thuộc VPN** không?
2. **VPN/tunnel egress** trên Engine host: có SYN tới remote server đúng thời điểm không?
3. **Remote server ingress** (nếu được phép): SYN có thực sự tới nơi?
4. **Return path**: server gửi SYN/ACK? Nó có qua VPN/host/bridge về container không?

### 14.1. Ví dụ Linux rootful host có bridge br-abc và VPN tun0

~~~bash
# Chỉ khi được phép capture; thay interface và endpoint thật.
# Giới hạn 120 records, độ dài snap nhỏ, không chạy vô hạn.
sudo tcpdump -i br-abc -nn -tttt -vvv -s 160 -c 120 \
  'arp or (tcp and host 172.20.31.45 and port 443)'

# Trong terminal khác, kiểm packet IP đi VPN; tun có thể không có ARP.
sudo tcpdump -i tun0 -nn -tttt -vvv -s 160 -c 120 \
  'host 172.20.31.45 and tcp port 443'
~~~

**Nếu route on-link sai:** có thể thấy:

~~~text
Docker bridge:
  ARP, Request who-has 172.20.31.45 tell 172.20.0.7
  ARP Request lặp lại / neighbor entry FAILED

VPN tun0:
  Không thấy SYN của cùng test trong cửa sổ đã xác nhận filter đúng

Container route:
  172.20.31.45 dev eth0 src 172.20.0.7
~~~

Bằng chứng kết hợp này **rất phù hợp** với container gửi ARP trên bridge vì IP đích bị coi là on-link. Chỉ một câu “tun0 không có packet” **chưa đủ**: tunnel có thể dùng interface khác, có network offload, route policy/forwarding khác, filter sai hoặc capture bị mất packet.

### 14.2. Nếu host route sai

~~~text
Host route get 172.20.31.45:
  ... dev br-abc src 172.20.0.1

Host gửi request tới 172.20.31.45:
  ARP trên br-abc, không có data tới tun0
~~~

Trong trường hợp này, host và container **đều có thể lỗi**. Nhưng nếu host sử dụng PAC/HTTP proxy, host application có thể vẫn PASS vì **proxy giải quyết DNS/route**, trong khi lệnh direct mới thất bại. Ghi **cấu hình proxy của phép thử** trước khi kết luận host route đúng.

### 14.3. Một packet “biến mất” có thể do capture

- `tcpdump` không capture được mọi packet khi ring buffer quá tải; xem thống kê packets captured/received/dropped.
- Trên TX host, **TSO/GSO/checksum offload** có thể tạo “giant packet” và `bad checksum` giả trước NIC; không gọi đó là MTU hay wire corruption.
- `-i any` có thể thu cùng một packet nhiều lần ở nhiều interface/điểm, không phải bằng chứng packet bị duplicate trên dây.
- NAT có thể đổi **source IP/port**; ở host bridge capture trước NAT thấy `172.20.0.7`, ở VPN thấy host VPN IP sau SNAT nếu triển khai vậy.
- VPN có thể mã hóa gói và chuyển thành **outer UDP/TCP/ESP**; capture physical NIC không nhất thiết còn thấy IP private destination.

**Ghi** interface, network namespace, filter, snaplen, thời gian UTC/offset, offload state và capture dropped packets; hai bản capture chỉ có giá trị so packet identity nếu bạn đã tính NAT/encapsulation.

## 15. Theo dõi TCP, UDP và ứng dụng qua các lớp

### 15.1. Khi TCP timeout

~~~mermaid
flowchart TD
    A["Container gọi 172.20.31.45:443"] --> B["DNS đúng A/AAAA?"]
    B -->|"Sai"| C["Điều tra resolver/split DNS"]
    B -->|"Đúng"| D["Container ip route get destination"]
    D -->|"dev eth0 trực tiếp, IP thuộc Docker subnet"| E["Kiểm ARP, IPAM overlap, bridge vs VPN"]
    D -->|"via Docker gateway"| F["Host route get, policy/VPN/forwarding/NAT"]
    E --> G["Capture bridge và VPN egress"]
    F --> G
    G --> H{"SYN đến remote server?"}
    H -->|"Không"| I["Định vị ranh giới route/ACL/NAT/tunnel"]
    H -->|"Có"| J["Server listener/SYN-ACK return path"]
    J --> K["TLS verify/SNI, proxy, HTTP/backend"]
    C --> L["Đề xuất bước kiểm tiếp có bằng chứng"]
    I --> L
    K --> L
~~~

**TCP SYN không ra VPN** trong khi container ARP remote IP trên bridge là khác hẳn **TCP SYN đã tới server nhưng server trả RST**. Trường hợp sau ưu tiên listener/ACL/server hoặc ứng dụng, không quy cho overlap chỉ vì có CIDR trùng.

### 15.2. Khi chỉ UDP/QUIC lỗi

UDP không có TCP SYN/SYN-ACK, nhưng route lookup và connected subnet vẫn áp dụng. Với QUIC hoặc dịch vụ UDP:

- Đọc UDP source/destination IP:port và **route trong đúng container namespace**.
- Nếu destination bị coi on-link, container có thể gửi ARP/ND trước khi phát UDP.
- Nếu data đi được, xem **conntrack UDP state/idle timeout, NAT rebinding, firewall return path**, không mặc định mọi timeout do overlap.
- MTU/VPN overhead/ICMP Packet Too Big đặc biệt quan trọng với UDP/QUIC datagrams lớn; route overlap không giải thích mọi packet size anomaly.

### 15.3. Khi TCP thành công nhưng TLS/HTTP lỗi

Nếu container kết nối TCP tới **đúng IP remote** qua VPN và nhận SYN/ACK đầy đủ, không nên tự đổi Docker subnet chỉ vì HTTP 503 hoặc TLS certificate verify thất bại. Chẩn đoán tiếp:

- **TLS:** SNI, SAN, certificate chain, CA trust, hostname/clock, TLS inspection và proxy.
- **HTTP:** status, Host header, request ID, upstream/backend latency, load balancer/CDN.
- **TCP performance:** RTT, retransmissions, receive window, idle timeout, tunnel PMTUD.

Một subnet overlap vẫn có thể tồn tại trong cấu hình, nhưng **không nhất thiết là nguyên nhân của flow đang thất bại** khi route thực và packet capture đã chứng minh data đi đúng đường.

## 16. Nhận diện subnet overlap bằng phép kiểm ngoại tuyến

Nếu có nhiều Docker networks và VPN routes, mắt thường dễ bỏ sót CIDR chồng lấn một phần. Bạn có thể tính giao nhau **ngoại tuyến trên các CIDR được cung cấp**; không cần kết nối mạng hoặc đổi cấu hình.

### 16.1. Thu dữ liệu từ nguồn thật

| Nguồn | Dữ liệu cần trích | Hệ điều hành |
| --- | --- | --- |
| `docker network inspect` | `IPAM.Config[].Subnet` cho từng network được dùng | Docker Engine (local/remote) |
| `ip -4 route show` | Prefix connected Docker và prefix VPN | Linux host/Engine VM |
| `ip -4 route` trong container | Connected prefix, gateway, policy nếu có | Linux netns của app |
| `Get-NetRoute` | Route và metric Windows VPN/physical adapters | Windows host |
| VPN/SD-WAN admin | Allowed/private prefixes, split-tunnel, CIDR các site | Thiết bị/quản trị mạng |
| DNS logs | IP thực của remote service và IPv4/IPv6 family | Client/container/proxy |

**Chỉ so IPAM với dải được phép truy cập.** Không xuất full danh sách mạng nội bộ hoặc các IP nhạy cảm lên dịch vụ công cộng.

### 16.2. Ví dụ Python chỉ tính toán CIDR

Code sau là **ví dụ học thuật chạy trên máy lab được phép**, không phải lệnh worker đang thực thi và không truy cập network:

~~~python
from ipaddress import ip_network, ip_address

docker_nets = [
    ip_network("172.20.0.0/16"),
    ip_network("10.30.8.0/24"),
]
external_nets = [
    ip_network("172.20.31.0/24"),
    ip_network("10.30.0.0/16"),
    ip_network("10.70.0.0/16"),
]

for dn in docker_nets:
    for en in external_nets:
        if dn.version == en.version and dn.overlaps(en):
            print(f"OVERLAP Docker={dn} External={en}")

target = ip_address("172.20.31.45")
print("Docker subnet contains target:", target in docker_nets[0])
~~~

Kết quả mong đợi:

~~~text
OVERLAP Docker=172.20.0.0/16 External=172.20.31.0/24
OVERLAP Docker=10.30.8.0/24 External=10.30.0.0/16
Docker subnet contains target: True
~~~

`ip_network` còn hỗ trợ IPv6. Nhưng **việc một tool báo overlap chưa xác định route nào kernel chọn**: phải xem namespace, FIB lookup, gateway, NAT và packet flow. Đây chỉ là bước lọc **các cặp có nguy cơ**.

### 16.3. Không lẫn “cùng dải” với “cùng broadcast domain”

Hai mạng `172.20.0.0/16` ở Docker bridge và VPN **không trở thành cùng Ethernet LAN** chỉ vì trùng IP. Không có một ARP broadcast tự động chạy xuyên tunnel routed đến site công ty. Chính việc container coi đích remote là on-link tạo **ARP sai chỗ**, chứ không phải Docker bridge sẽ broadcast một cách thần kỳ tới máy chủ bên kia VPN.

## 17. Năm tình huống chẩn đoán cần phân biệt

### Tình huống A — Host chạy được, container timeout sau khi bật VPN

**Bối cảnh:** App container nằm trong `172.20.0.0/16`; server VPN có IP `172.20.31.45`. Host có VPN route `172.20.31.0/24`; container default gateway `172.20.0.1`.

**Quan sát:** Host direct test tới IP server qua tun0 PASS. Container `ip route get 172.20.31.45` ra `dev eth0`, không có `via`; bridge có ARP tìm `172.20.31.45`, VPN capture không thấy request từ container.

**Kết luận:** **Container on-link subnet overlap** là nguyên nhân mạnh. Tăng DNS timeout, mở FORWARD hoặc đặt `--add-host` không làm container đổi route. Phương án bền vững: thiết kế lại Docker subnet không trùng prefix cần truy cập, có quản lý IPAM và bảo đảm rollout an toàn.

### Tình huống B — Một /24 công ty lỗi, các dải còn lại qua VPN tốt

**Bối cảnh:** Docker network `10.30.8.0/24`; VPN route công ty `10.30.0.0/16`; server lỗi ở `10.30.8.42`, server khỏe ở `10.30.9.42`.

**Quan sát:** `ip route get 10.30.8.42` trên host hoặc container chọn Docker connected /24; `10.30.9.42` chọn route VPN /16.

**Kết luận:** **Longest-prefix match** giải thích vì sao chỉ một nhóm đích lỗi. Không nên thay default route vì lỗi xảy ra ở **route cụ thể hơn**.

### Tình huống C — DNS split-tunnel sai nhưng Docker subnet không overlap

**Bối cảnh:** Host VPN resolve `billing.corp.example` thành `10.70.4.20`; container resolve ra IP public không có service tương ứng. Docker subnets chỉ dùng `172.24.0.0/16`, không giao các remote private prefixes.

**Quan sát:** Route trong container tới `10.70.4.20` đi qua default gateway hợp lý; nhưng app thực gọi IP public do resolver khác.

**Kết luận:** Ưu tiên **split DNS/config resolver**, không đổi Docker IPAM. Sau khi DNS đúng còn phải kiểm host VPN route/NAT/ACL.

### Tình huống D — Đường container qua gateway đúng, VPN policy từ chối forwarded traffic

**Bối cảnh:** Container dùng `172.24.0.0/16`; server `10.70.4.20`; Docker subnet không giao VPN. Container route tới server `via 172.24.0.1`, host route chọn tun0.

**Quan sát:** SYN tới host gateway, nhưng VPN client policy hoặc firewall chặn **forwarded/SNAT traffic**, hoặc remote không có return route. Host-originated traffic vẫn chạy.

**Kết luận:** Đây là **forwarding/NAT/host VPN security integration**, không phải CIDR overlap. Điều tra đúng chặng bằng gateway counters/proxy/log, không nới VPN policy bừa bãi.

### Tình huống E — Docker Desktop Windows không có docker0 trong Get-NetRoute

**Bối cảnh:** Docker Desktop/WSL2 Engine dùng bridge `172.20.0.0/16`; host Windows VPN có remote subnet `172.20.31.0/24`. Một lệnh `Get-NetRoute` trên Windows không thấy `172.20.0.0/16`.

**Quan sát:** `docker network inspect` có IPAM overlap; container `ip route get` chọn `eth0` on-link; Windows browser vẫn dùng proxy/VPN được.

**Kết luận:** Thiếu Docker route trong Windows host table **không bác bỏ overlap trong Linux container namespace**. Cần xem Engine/VM/WSL2 network context thay vì sửa Windows route table theo phỏng đoán.

### Tình huống F — Server VIP phản hồi HTTP 502 khi Docker network thay đổi

**Bối cảnh:** Reverse proxy trong container có network `10.44.0.0/16`, upstream dịch vụ ở site khác `10.44.8.20`. TCP client→proxy tốt nhưng proxy→upstream timeout và trả HTTP 502/504.

**Quan sát:** DNS upstream đúng, proxy container `ip route get 10.44.8.20` ra local `eth0`, bridge có ARP thay vì SYN đi VPN. Proxy access log ghi upstream connect timeout.

**Kết luận:** **Overlapping subnet tại container của reverse proxy** có thể gây 502/504, không phải client↔proxy mất mạng. Khoanh đúng **hai TCP connections** và request ID; không chỉnh firewall của client.

## 18. Lab hai phần: chứng minh địa chỉ bị coi on-link

### 18.1. Điều kiện lab

Sử dụng **bản chụp cấu hình và trace giả định**, hoặc môi trường Docker test **được tổ chức cấp quyền**. Bài không yêu cầu tạo/xóa network hay bật/tắt VPN trên production. Nếu dùng test host thực, chỉ gửi lưu lượng tới endpoints mà bạn quản lý; tránh scan cả subnet.

~~~text
Docker network app_net:
  CIDR = 172.20.0.0/16
  Gateway = 172.20.0.1

App container:
  IPv4 = 172.20.0.7/16
  Default = via 172.20.0.1 dev eth0

Corporate VPN:
  Route trên Linux host = 172.20.31.0/24 dev tun0
  Remote API IP = 172.20.31.45:443

Observations:
  Linux host route get 172.20.31.45 → tun0
  Container route get 172.20.31.45 → dev eth0
  Docker bridge ARP who-has 172.20.31.45, không có reply
  VPN capture không có SYN từ container thuộc test window
  Host curl DIRECT tới remote API → TCP/TLS/HTTP PASS
  Container curl DIRECT tới remote API → TCP timeout
~~~

### 18.2. Phân tích

**Câu hỏi:** DNS là nguyên nhân không? **Không theo bằng chứng này**, vì hostname đã resolve đúng `172.20.31.45` và ép IP vẫn timeout.

**Câu hỏi:** Route host có sai không? **Trong ví dụ, host chọn tun0 đúng**; nhưng container không dùng route host nếu tự coi remote IP on-link.

**Câu hỏi:** Packet được gửi đâu? Container cố ARP trên bridge tới địa chỉ remote; vì remote host không ở bridge và không có ARP proxy phù hợp, neighbor không được giải.

**Câu hỏi:** Có thể gọi TCP/443 trên server là closed không? **Không**; client container thậm chí chưa phát SYN tới server. Host đã hoàn tất TCP/TLS/HTTP qua VPN.

**Câu hỏi:** Cần sửa gì? Thiết kế lại **Docker IPAM** sao cho không chồng lấn với remote private networks đang sử dụng; triển khai theo change plan, không đổi firewall để cho ARP “đi VPN”.

### 18.3. Đồ thị ranh giới trước/sau

~~~mermaid
sequenceDiagram
    participant C as Container 172.20.0.7/16
    participant B as Docker bridge 172.20.0.1
    participant V as VPN tun0
    participant S as Server 172.20.31.45
    Note over C: Destination nằm trong connected /16
    C->>B: ARP who-has 172.20.31.45?
    Note over B: Không có container/host mang IP đó trên bridge
    B--xC: Không có ARP reply hữu ích
    Note over V,S: Không có TCP SYN tới server trong test này
~~~

Sau một **thiết kế IPAM không overlap** và rollout đúng quy trình, route trong container tới `172.20.31.45` sẽ nên đi **qua gateway của Docker network mới**, để host/VPN xử lý. Tuy nhiên còn phải xác minh **forward/NAT/return path**, vì subnet đổi không tự sửa mọi policy.

## 19. Kịch bản thay đổi: điều chỉnh subnet Docker như thế nào cho an toàn?

**Không áp dụng lệnh thay đổi trực tiếp trong bài này.** Các lựa chọn sau mô tả thiết kế và phạm vi ảnh hưởng, không phải runbook cho phép sửa production.

| Biện pháp có thể cân nhắc | Khi nào phù hợp? | Rủi ro/caveat |
| --- | --- | --- |
| **Chọn CIDR riêng cho Docker user-defined network** | Có thể kiểm soát network Compose/ứng dụng và IPAM | Network đang dùng thường phải được recreate/migrate; thay IP của containers, downtime |
| **Cấu hình Docker daemon default-address-pools** | Nhiều user-defined bridges được tự gán IPAM | Chủ yếu ảnh hưởng mạng **mới**; không tự đổi IPAM đã tồn tại |
| **Cấu hình default bridge subnet** | Xung đột trên network `bridge`/`docker0` | Khác xử lý user-defined networks, có thể ảnh hưởng nhiều containers |
| **Thay route/VPN prefix** | Có quyền quản lý VPN/SD-WAN và topology cho phép | Có thể ảnh hưởng toàn site/users, không chữa container on-link nếu giữ connected overlap |
| **Thay địa chỉ remote service/VPC hoặc dùng translation** | Hai hệ thống bắt buộc dùng địa chỉ trùng | Phức tạp: NAT hai chiều, mapping, DNS, audit, MTU, trạng thái và bảo mật |
| **Cô lập context/Engine hoặc chuyển workloads** | Các môi trường cần duplicate address nhưng không giao tiếp | Phải xác định điểm kết nối nào cần route giữa hai miền |
| **Route cụ thể hơn trên đúng namespace** | Có thiết kế route/next-hop rõ và được phép, phù hợp lab | Dễ gãy khi VPN route thay đổi, có thể trái với subnet/L2 model; không phải phương án chung |

### 19.1. Ví dụ thiết kế IPAM cho Docker Engine (chỉ tham khảo)

Một dạng cấu hình daemon của Docker Engine cho dải địa chỉ cấp phát **network mới**:

~~~json
{
  "default-address-pools": [
    {
      "base": "10.240.0.0/16",
      "size": 24
    }
  ]
}
~~~

`base=10.240.0.0/16` và `size=24` có nghĩa là allocator có thể cấp các subnet **/24** nằm trong dải base này cho các networks phù hợp. **Dải 10.240.0.0/16 chỉ là ví dụ, KHÔNG được coi tự động an toàn**: trước khi dùng phải so với **mọi VPN/site/VPC/overlay/cluster CIDRs đã được cấp phát**. File daemon config thực tế khác theo Engine/Desktop platform; không chỉnh trực tiếp hoặc restart daemon khi chưa có phê duyệt và kế hoạch.

**Lưu ý:** Thay `default-address-pools` không tự chuyển các network `app_net` đang tồn tại sang subnet mới. Docker default bridge có cơ chế địa chỉ riêng (ví dụ tham số `bip` của Engine ở một số deployment), cũng **không tự tương đương** user-defined networks IPAM. Một số driver/Swarm/Compose có nguồn cấu hình subnet khác.

### 19.2. Ví dụ Compose network IPAM (chỉ tham khảo)

~~~yaml
services:
  api:
    image: example/api:dev
    networks:
      - app_net

networks:
  app_net:
    driver: bridge
    ipam:
      config:
        - subnet: 10.240.10.0/24
~~~

Đây là ví dụ cú pháp, **không phải yêu cầu tạo file Compose hay chạy `docker compose up`**. Nếu một project thực có static container IP, reverse proxy upstream IP, firewall allowlists, monitoring labels, service discovery assumptions hoặc network peerings, đổi subnet có thể ảnh hưởng rộng. Phải xét **CIDR governance** và đổi theo release plan/rollback.

### 19.3. Những điều bắt buộc trước khi đổi subnet

1. Thu inventory networks thực từ đúng Docker Engine/context/node, container attachments, Compose/Swarm configuration.
2. Thu dải IP công ty: LAN, VPN split tunnels, cloud VPC/VNet, site-to-site, overlay, peering, remote services, IPv4 và IPv6.
3. Chọn **CIDR trống được đội network/IPAM xác nhận**, không tự chọn ngẫu nhiên dải RFC1918 có vẻ ít người dùng.
4. So prefix overlaps bằng công cụ, sau đó kiểm route/policy/neighbor trong host và container.
5. Xác định **blast radius**: containers phải recreate, IPs thay, session connections mất, firewall rules/proxy/upstream static IP liên quan.
6. Snapshot config/backup theo quy định; có **change window, người phê duyệt, thông báo và rollback**.
7. Thử trong **lab hoặc môi trường tương đương** trước; xác minh service discovery, published ports, forward/NAT/VPN và app monitoring.
8. Sau rollout, kiểm route từ đúng namespace và **positive/negative access tests**. Không đo bằng một ping thành công rồi coi hệ thống ổn.

## 20. Phân biệt subnet overlap với xung đột IP trong cùng một Docker network

Hai lỗi khác nhau:

| Lỗi | Mô tả | Bằng chứng đặc trưng |
| --- | --- | --- |
| **Subnet overlap với VPN/remote** | Docker và remote private range có chung IP space | `IPAM subnet` giao VPN route, `ip route get` chọn sai interface/on-link |
| **Duplicate IP trong cùng L2** | Hai endpoints thật nhận cùng một IP trên một bridge/VLAN | ARP/MAC mapping đổi, gratuitous ARP, neighbor flapping, connectivity intermittent |

Một Docker network có IPAM quản lý thường tránh cấp duplicate IP cho containers trên chính network đó, nhưng các thiết bị `macvlan`, static IP bên ngoài, manual route/host changes và multi-Engine topology có thể tạo tình huống khác. **Không gọi mọi `ARP FAILED` là duplicate IP**, và **không gọi mọi route overlap là conflict MAC**.

### 20.1. Docker network drivers thay đổi phương pháp kiểm

- **Bridge:** có veth/Linux bridge, connected route, host forwarding/NAT thông dụng.
- **Host network mode:** container dùng chung network namespace của host ở nhiều Linux deployments; không có container bridge CIDR riêng cho flow theo cách bridge.
- **None network mode:** không có network connectivity ngoài loopback trừ khi được cấu hình bổ sung; không suy VPN overlap.
- **Macvlan/ipvlan:** container có L2/L3 integration khác, route/neighbor/policy với physical LAN phức tạp hơn bridge.
- **Overlay/Swarm:** network địa chỉ trải nhiều nodes và tunnel; cần so overlap với underlay/overlay/VPN ở đúng node và network scope.

**Câu hỏi ưu tiên là network driver nào đang được container sử dụng?** Đọc `docker network inspect` và mode thực của container trước khi áp mô hình `docker0`.

## 21. Xác minh IPv6 và đường VPN hai họ địa chỉ

Một hostname có `A` và `AAAA` có thể làm app thử **IPv6 trước hoặc sau IPv4** theo Happy Eyeballs và resolver policy. Một xung đột IPv4 không tự khiến IPv6 lỗi, và ngược lại.

~~~bash
# Đọc container và host IPv6 khi có quyền/công cụ
docker exec app-api sh -c 'ip -6 addr; ip -6 route'
ip -6 route show table main
ip -6 rule show

# Nếu remote có IPv6 được tổ chức cấp quyền
ip -6 route get fd12:3456:789a::45
~~~

**ULA** `fc00::/7` dành cho local-use IPv6, có thể dùng `fd...` trong các mạng riêng; nếu Docker IPv6 subnet trùng remote ULA, cần đối chiếu prefix như IPv4. IPv6 sử dụng **Neighbor Discovery (ND)** thay ARP; một neighbor solicitation trên bridge với remote IPv6 on-link sai có thể gây hiện tượng tương tự. **ICMPv6 Packet Too Big/ND** cần được cho phép đúng chính sách để mạng IPv6 hoạt động; không tắt ICMPv6 hàng loạt.

### 21.1. Phân biệt PMTU với subnet overlap

Nếu TCP SYN và SYN/ACK đã đi qua VPN, nhưng TLS handshake hoặc HTTP body lớn treo, kiểm:

- MTU của inner IP packet và outer VPN encapsulation, DF/Fragmentation Needed hoặc ICMPv6 PTB.
- TCP MSS option và MSS clamping theo chính sách.
- TCP retransmission/ACK/SACK trong capture hai đầu.
- Firewall ICMP/PTB, tunnel MTU và server/backend processing.

Một pcap host có TCP payload `32 KiB` có thể là **GSO/TSO before segmentation**, không chứng minh wire frame vượt MTU. Đổi Docker IPAM không tự xử lý PMTUD nếu route đã đúng.

## 22. Bài tập với đáp án

### Dữ liệu bài tập 1

~~~text
Container A:
  eth0 = 172.18.0.5/16
  connected = 172.18.0.0/16 dev eth0
  default via 172.18.0.1

Host VPN:
  172.18.34.0/24 dev tun0

Service 1:
  IP = 172.18.34.25
Service 2:
  IP = 10.60.2.30
~~~

**Câu 1.** Service 1 thuộc connected network nào của container?

*Đáp án:* `172.18.34.25` nằm trong `172.18.0.0/16`, nên container có thể coi destination **on-link** trên `eth0` và ARP thay vì đi qua default gateway.

**Câu 2.** Host có VPN /24 cụ thể hơn Docker /16 có đủ giúp container tới Service 1 không?

*Đáp án:* Chưa. Container phải gửi packet **đến host gateway** mới dùng được route host; nếu container route on-link thì nó có thể không tới gateway.

**Câu 3.** Service 2 `10.60.2.30` có cùng lỗi về connected /16 không?

*Đáp án:* Không, vì IP không nằm trong `172.18.0.0/16`. Nó thường đi via default gateway, nhưng còn phụ thuộc host routing/NAT/VPN/policy.

**Câu 4.** Capture nào giúp củng cố giả thuyết cho Service 1?

*Đáp án:* Bridge thấy ARP `who-has 172.18.34.25`; VPN egress không thấy SYN đúng flow trong cùng window; route/neighbor khớp. Kiểm dropped-by-capture/filter trước khi kết luận cuối.

### Dữ liệu bài tập 2

~~~text
Host FIB (cùng routing table/context):
  10.40.0.0/16 dev tun0 metric 50
  10.40.8.0/24 dev br-app metric 900
  default via 192.168.1.1
Destination = 10.40.8.99
~~~

**Câu 5.** Route nào thắng và vì sao?

*Đáp án:* `10.40.8.0/24 dev br-app` vì **/24 cụ thể hơn /16**, dù metric 900 lớn hơn 50. Còn phải xét policy routing table trước khi áp quy tắc.

**Câu 6.** Nếu đích đổi thành `10.40.9.99`, route nào khớp?

*Đáp án:* Không thuộc `10.40.8.0/24`; khớp `10.40.0.0/16 dev tun0`.

**Câu 7.** Nếu Docker network là `10.40.0.0/16` và VPN cũng /16, có chắc Docker route thắng không?

*Đáp án:* Không. Hai routes cùng prefix phụ thuộc metric, routing table/policy, route type và state; kiểm `ip route get` trong đúng context.

**Câu 8.** Nếu một app dùng proxy HTTP, có thể áp kết quả `ip route get <origin IP>` của container để kết luận app fail không?

*Đáp án:* Không mặc định. App có thể chỉ route tới **proxy IP**; proxy mới resolve/connect origin. Phải xác định direct/proxy thực của request.

### Dữ liệu bài tập 3

~~~text
Docker network: 10.88.4.0/24
VPN route:      10.88.0.0/16
DNS container:  reports.corp.example = 10.88.4.77
DNS host:       reports.corp.example = 10.88.4.77
Container app:  TCP timeout
Host app:       HTTP 200 via corporate proxy
~~~

**Câu 9.** DNS khác nhau có phải nguyên nhân?

*Đáp án:* Hai resolver trả cùng IP. Cần ưu tiên route/overlap nhưng vẫn ghi proxy behavior và caches.

**Câu 10.** HTTP 200 trên host chứng minh host direct route tới `10.88.4.77` tốt?

*Đáp án:* **Không**, vì host app dùng corporate proxy. Muốn kết luận route direct cần phép thử direct được policy cho phép hoặc log/path tương ứng.

**Câu 11.** Có nên chỉ thêm `extra_hosts` để ép IP?

*Đáp án:* Không. DNS đã trả đúng IP; ép hostname/IP không thay connected route tới đích bị overlap.

**Câu 12.** Có nên đổi Compose subnet sang `10.240.10.0/24` ngay?

*Đáp án:* Chưa. Phải kiểm dải này **không thuộc LAN/VPN/VPC/overlay khác**, inventory networks, static IP dependencies, kế hoạch recreate và rollback. Dải trong ví dụ không phải mặc định an toàn.

### Câu hỏi nâng cao

**Câu 13.** Docker Desktop Windows không có route Docker trong `Get-NetRoute`, vậy overlap không thể xảy ra?

*Đáp án:* Sai. Linux Engine trong VM/WSL2 và container netns vẫn có connected routes; kiểm Docker network IPAM và container route.

**Câu 14.** Remote service IP không nằm trong Docker CIDR, nhưng TCP vẫn timeout. Có đủ kết luận IPAM lỗi?

*Đáp án:* Không. Kiểm host forwarding/SNAT, firewall/VPN client policy, split DNS, remote listener và return path; overlap có thể không liên quan flow này.

**Câu 15.** Khi chỉ IPv6 lỗi, đọc Docker IPv4 bridge subnet đã đủ chưa?

*Đáp án:* Chưa. Kiểm IPv6 ULA/prefix overlap, route/ND/ICMPv6 PTB, AAAA và VPN IPv6 policy.

**Câu 16.** Sau khi di chuyển Docker network, container curl trả HTTP 200. Có thể coi nghiệm thu xong chưa?

*Đáp án:* Chưa. Kiểm DNS, TLS verify/HTTP nghiệp vụ, return NAT, outbound policy, service discovery, inbound published ports, các containers khác và **negative tests** bảo đảm các đường bị cấm vẫn không truy cập được.

## 23. Quy trình điều tra thực tế 12 bước

1. **Chốt sự cố:** hostname/IP/port, error DNS/TCP/TLS/HTTP, thời gian UTC, app container/host, VPN trạng thái, site đích.
2. **Chọn đúng Docker Engine/context:** `docker context show`, Docker Engine Linux/rootless/Desktop/remote; driver bridge/overlay/host/macvlan.
3. **Inventory Docker IPAM:** `docker network ls` và `inspect` trên **network chứa container lỗi**; lấy IPv4/IPv6 subnets, gateways, attachments.
4. **Định vị container thực:** tên/ID, PID nếu được phép, network namespace, nhiều network interfaces, route/default gateway.
5. **Xác minh DNS remote:** host vs container vs proxy, A/AAAA thực, IP sử dụng, split DNS/cache.
6. **So CIDR:** Docker nets với VPN LAN/VPC/site remote; kiểm **trùng hệt và overlap một phần** bằng phép toán CIDR.
7. **Kiểm FIB từng nơi:** `ip route get destination` trong container, Engine host, Windows/WSL2 nếu cần; đọc policy/VRF/marks và route specificity.
8. **Kiểm neighbor/capture:** ARP/ND tại container bridge, packet tại host egress và VPN/tunnel, đúng filter/NAT/time window.
9. **Kiểm các lớp còn lại:** forwarding/SNAT/conntrack/firewall/VPN client restrictions, remote ingress/reply, TCP/TLS/HTTP/QUIC logs.
10. **Lập giả thuyết có bằng chứng:** có on-link route sai? Host route sai? DNS/proxy/NAT/PMTU giả? Chỉ đề xuất sửa sau khi xác định ranh giới.
11. **Chọn thiết kế IPAM/change plan:** phối hợp network/VPN teams, không trùng dải ngoài, xác định downtime, backup/rollback và bảo mật egress.
12. **Nghiệm thu:** test lại cùng container/URL/time/route, positive + negative security tests, nhiều vùng/IPv4-IPv6, inbound/outbound và quan sát tái phát.

## 24. Checklist xác nhận trước khi ghi nguyên nhân

| Câu hỏi | Đã có bằng chứng? |
| --- | --- |
| Docker CLI đang trỏ tới đúng Engine chạy container lỗi? | |
| Container network driver là bridge/overlay/host/macvlan nào? | |
| `IPAM.Config[].Subnet` và `Gateway` thực của container được ghi? | |
| Các Docker subnet có giao VPN/site/VPC ranges nào, theo CIDR? | |
| IP remote được DNS resolve đúng trong app namespace không? | |
| App đang DIRECT hay qua HTTP proxy? Remote TCP peer là ai? | |
| `ip route get` trong **container** tới remote IP chọn dev/via gì? | |
| `ip route get` trên **Engine host** chọn Docker/VPN/LAN route nào? | |
| Có policy route/VRF/fwmark/WSL2/Desktop ảo hóa nào ảnh hưởng? | |
| Có ARP/ND tìm remote IP trên Docker bridge không? | |
| Packet tương ứng có ra VPN và tới server không? | |
| NAT/conntrack/firewall/return path đã được loại trừ chưa? | |
| Đã phân biệt TCP timeout với TLS/HTTP/PMTUD error chưa? | |
| Có xác nhận capture filters, timestamps và packet drops không? | |
| CIDR mới đã được IPAM/network team xác nhận không overlap? | |
| Có change approval, migration/rollback và security negative tests? | |

## 25. Mẫu báo cáo sự cố subnet overlap

~~~text
Incident ID, ngày UTC, clock offset giữa nguồn log/capture:
Triệu chứng app: hostname, protocol, port, timeout/status:
Source: Docker host/context/node, Engine version, Desktop/rootless:
Container name/ID, image, Compose/Swarm network, driver:
Container network attachments, IPv4/IPv6, mask, gateway:
Docker IPAM CIDRs, subnet source và network creation time:
VPN/LAN/VPC/site remote CIDRs, split tunnel/route policies:
Destination resolved A/AAAA, actual IP và account/proxy path:
Subnet overlap pairs / địa chỉ giao nhau:
Container route get destination; output source dev/via:
Engine host route get destination; metric/prefix/table:
Windows host/WSL2 route nếu có; VRF, policy/fwmark:
Ingress Docker veth/bridge ARP/ND, failed neighbors:
Host egress VPN capture, server ingress, TCP seq/ack:
NAT/SNAT source IP, return path, firewall/conntrack counters:
TLS/HTTP/QUIC app logs và upstream request IDs:
Capture time/filter/snaplen/drops/offload notes:
Nguyên nhân ủng hộ bằng packet + route và giả thuyết cạnh tranh:
Subnet/IPAM kế hoạch mới đã được network team cấp phát:
Blast radius (static IP, endpoints, published ports, DNS, ACL):
Change window, phê duyệt, backup/rollback:
Validation source container, host, peer, IPv4/IPv6:
Positive/negative egress tests, SLO và monitoring sau đổi:
Kết luận có giới hạn, người chịu trách nhiệm:
~~~

### 25.1. Ví dụ kết luận không phỏng đoán

> **Quan sát:** Docker network `app_net` đang sử dụng `172.20.0.0/16`; container API có `172.20.0.7/16`. DNS trả `orders.corp.example=172.20.31.45`, thuộc cả Docker /16 và remote VPN /24. Host route tới `172.20.31.45` qua `tun0`, nhưng container `ip route get` chọn `dev eth0` on-link.
>
> **Bằng chứng packet:** Trong cùng cửa sổ test, capture trên Docker bridge thấy ARP `who-has 172.20.31.45` từ container; không thấy SYN tương ứng trên VPN egress, trong khi phép gọi direct từ host qua VPN hoàn tất TCP/TLS và trả HTTP 200. Giới hạn: kiểm tra chỉ áp dụng cho flow/namespace/time window được đo, capture phải được xác minh không drop.
>
> **Kết luận:** Mismatch route **trong namespace container do Docker subnet overlap remote VPN prefix** là nguyên nhân mạnh nhất của TCP timeout; chưa có bằng chứng DNS sai, server down hoặc TLS lỗi cho request container vì SYN chưa tới server.
>
> **Biện pháp:** Phối hợp nhóm IPAM/VPN chọn subnet Docker không overlap, có change/recreate plan, kiểm static IP/NAT/firewall/Compose dependencies; sau rollout xác minh container route tới IP remote qua Docker gateway và host qua VPN, TCP/TLS/HTTP PASS, các dịch vụ container khác không bị ảnh hưởng và egress restrictions vẫn hiệu lực.

## 26. Ghi nhớ

**Xung đột subnet là bài toán địa chỉ và quyết định định tuyến, không đơn giản là lỗi DNS hay firewall.** Một IP từ xa có thể rơi vào **connected subnet của container**, khiến container gửi ARP/ND trên Docker bridge thay vì packet qua host gateway/VPN. Hoặc **host** có Docker route cụ thể hơn VPN route, khiến traffic đi sai interface theo **longest-prefix match**. Docker Desktop/WSL2, proxy và rootless/overlay networking làm đường đi có thêm lớp, nên luôn xác định **đúng Engine, network driver và namespace** trước khi diễn giải.

Trình tự chẩn đoán: **xác nhận IP thực và direct/proxy → xem Docker IPAM subnets → so VPN/LAN/VPC CIDRs → route get trong container rồi trên host → kiểm ARP/ND trên bridge và TCP/UDP ở VPN egress → loại trừ NAT, firewall, return path, TLS/HTTP, MTU → đề xuất IPAM không overlap có phê duyệt → nghiệm thu cùng đường đo và negative security tests**. Không chọn bừa subnet RFC1918 hoặc thay đổi cấu hình production để “thử”; chỉ sửa sau khi packet, route và log cùng chỉ vào nguyên nhân.

