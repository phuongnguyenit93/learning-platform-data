# Kiểm tra IP forwarding khi máy đóng vai trò router hoặc gateway

Một máy Linux hoặc Windows có hai giao diện mạng, mỗi giao diện đều có IP hợp lệ, **chưa chắc đã chuyển tiếp gói IP giữa hai mạng**. Máy có thể truy cập Internet bằng chính địa chỉ của nó nhưng máy trạm sử dụng nó làm default gateway vẫn không truy cập được. Trong mô-đun **NETWORK_TROUBLESHOOTING**, đây là tình huống cần điều tra bằng cách tách các bước: client chọn next hop, gateway nhận gói, hệ điều hành quyết định chuyển tiếp, firewall cho phép, gói rời giao diện đi, và phản hồi quay về đúng nơi.

Bài học thuộc chương **Cấu hình IP**, hướng dẫn kiểm tra *IP forwarding* bằng trạng thái kernel, bảng định tuyến, firewall, NAT và bản bắt gói tin. Mục tiêu là tìm điểm dừng của lưu lượng từ dữ kiện, không bật/tắt tính năng hay sửa route theo phỏng đoán.

**Quy ước ví dụ:** `10.24.8.0/24` là mạng riêng giả định; các dải `192.0.2.0/24`, `198.51.100.0/24` và `2001:db8::/32` dành cho tài liệu. Các IP và hostname trong bài **không mô tả dịch vụ thực đang hoạt động**. Thay bằng địa chỉ lab hoặc hệ thống mà bạn được phép kiểm tra.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích khi nào một máy thực sự đóng vai trò **router L3** và vì sao hai card mạng cùng hoạt động chưa chứng minh IP forwarding đã bật.
2. Phân biệt **forwarding**, **routing**, **firewall**, **NAT**, **bridging**, **proxy** và dịch vụ DHCP; từ đó không nhầm sự cố này với sự cố khác.
3. Kiểm tra trạng thái chuyển tiếp IPv4/IPv6 trên Linux và Windows, rồi xem route/rule áp dụng cho gói **đến từ client**, không chỉ gói phát sinh trên gateway.
4. Đối chiếu đường đi và đường về, chính sách lọc, SNAT/DNAT và trạng thái kết nối để giải thích vì sao client không nhận phản hồi.
5. Bắt gói tại hai giao diện của gateway, ghép cùng một luồng trước/sau NAT và xác định đoạn nào cần kiểm tra tiếp.
6. Ghi bằng chứng, giới hạn suy luận và đo lại đúng luồng client→dịch vụ sau khi người quản trị xử lý.

## 2. IP forwarding là gì và không phải là gì?

**IP forwarding** là khả năng nhận một gói IP có địa chỉ đích **không thuộc chính máy** qua một giao diện, quyết định next hop/egress interface theo bảng định tuyến và chính sách, rồi chuyển gói ra giao diện khác hoặc phù hợp. Router thường giảm **IPv4 TTL** hoặc **IPv6 Hop Limit** khi chuyển tiếp. Đối với IPv4, router cũng phải xử lý checksum header theo thay đổi TTL. Nó có thể phát ICMP lỗi trong một số trường hợp, tùy cấu hình chính sách.

Một máy có thể đồng thời làm gateway, firewall, NAT hoặc VPN endpoint, nhưng mỗi chức năng giải quyết bài toán khác nhau:

| Cơ chế | Thực sự làm gì? | Ngộ nhận cần tránh |
| --- | --- | --- |
| **IP forwarding (L3)** | Chuyển gói từ mạng nguồn tới mạng đích theo route/policy | Có hai IP không có nghĩa forwarding đã hoạt động |
| **Bảng route / policy routing** | Quyết định next hop, interface, bảng route theo nguồn/đánh dấu/chính sách | Có default route trên gateway không chứng minh tất cả nguồn được chuyển tiếp |
| **Firewall L3/L4** | Cho phép/chặn hoặc kiểm soát trạng thái của lưu lượng | Bật forwarding không tự mở mọi rule `FORWARD` |
| **SNAT/MASQUERADE** | Đổi địa chỉ nguồn (và có thể port) để chiều về đi tới NAT device | NAT không thay thế việc cần route và chính sách chuyển tiếp |
| **DNAT/port forwarding** | Đổi địa chỉ/cổng đích theo rule dịch vụ | “Port forwarding” không đồng nghĩa bật IP forwarding cho mọi luồng |
| **Bridge L2** | Chuyển frame qua bridge dựa trên MAC, thường không định tuyến IP | Bridge có thể chuyển frame dù IPv4 forwarding của host tắt |
| **Application proxy** | Nhận một kết nối ứng dụng rồi mở kết nối khác thay client | Proxy có thể phục vụ request với kernel IP forwarding tắt |
| **DHCP/RA** | Cung cấp địa chỉ, gateway, prefix và/hoặc tham số mạng | Cấp lease đúng không chứng minh router chuyển được gói |

Khi máy chỉ truy cập website bằng `curl`, lưu lượng thường đi qua đường **OUTPUT** do chính máy phát sinh. Gói từ client đi ngang qua router sử dụng đường **FORWARD**. Hai luồng có thể khác interface nguồn, firewall rule, route theo chính sách, NAT và quyền truy cập.

## 3. Sơ đồ tình huống xuyên suốt

Giả định máy Linux `GW` có hai giao diện:

- `lan0`: `10.24.8.1/24`, kết nối mạng người dùng.
- `wan0`: `192.0.2.2/30`, kết nối router upstream `192.0.2.1`.
- Client `C`: `10.24.8.42/24`, default gateway `10.24.8.1`.
- Server thử nghiệm `S`: `198.51.100.20`, HTTPS trên TCP/443.

```mermaid
flowchart LR
    C["Client C<br/>10.24.8.42/24<br/>GW 10.24.8.1"] --> L["GW: lan0<br/>10.24.8.1/24"]
    L --> F["GW: routing<br/>FORWARD + NAT nếu có"]
    F --> W["GW: wan0<br/>192.0.2.2/30"]
    W --> U["Upstream<br/>192.0.2.1"]
    U --> S["Server S<br/>198.51.100.20:443"]
```

Đường đi logic của gói HTTPS mới:

1. C thấy đích `198.51.100.20` không thuộc `10.24.8.0/24`, nên gửi frame tới MAC của default gateway `10.24.8.1` (thường sau khi giải ARP).
2. GW nhận gói IPv4 có **IP nguồn `10.24.8.42`, IP đích `198.51.100.20`**, rồi tra route/policy trong ngữ cảnh **gói nhận từ lan0**.
3. Nếu IP forwarding được phép, route hợp lệ và firewall cho qua, GW chuyển gói ra `wan0` đến upstream `192.0.2.1`. Nếu cấu hình SNAT, IP nguồn trên `wan0` có thể đổi thành `192.0.2.2`; nếu không có SNAT, IP nguồn vẫn là `10.24.8.42`.
4. Server hoặc thiết bị trên đường trả lời. Phản hồi phải có đường trở về GW và qua được firewall/conntrack, sau đó GW chuyển về C. Một chiều đi thành công **không bảo đảm chiều về hợp lệ**.
5. Sau TCP handshake là TLS và HTTP. Chỉ khi phép thử ứng dụng nhận đúng phản hồi mới có thể xác nhận end-to-end cho luồng đó.

Các dải `192.0.2.0/24` và `198.51.100.0/24` không được sử dụng để thử Internet thực. Mô hình này dành cho **lab định tuyến giả lập**, nơi người học tạo đường đến server thử nghiệm.

### Forwarding không bao gồm “tự tìm ra route chiều về”

Nếu upstream hoặc các router tiếp theo **không có route trở về `10.24.8.0/24`** và GW không SNAT, gói đi có thể được forward nhưng phản hồi không quay về. Trong mạng doanh nghiệp có route đối xứng đầy đủ, NAT thường **không bắt buộc**. Với mạng đi ra Internet công cộng từ dải IP riêng, SNAT thường được dùng ở biên, nhưng việc đặt NAT tại GW hay một thiết bị khác tùy kiến trúc.

## 4. Khởi đầu bằng triệu chứng và phạm vi, chưa sửa cấu hình

Một yêu cầu điều tra tốt nêu rõ: **client nào**, **gateway nào**, **đích IP/port nào**, **thời điểm nào**, **đường đi nào** và **lỗi nào**. Tránh chỉ ghi “gateway không ra mạng”.

Ví dụ báo lỗi giả định:

> “09:15 ICT, C (`10.24.8.42`) không kết nối được TCP/443 tới S (`198.51.100.20`) qua `10.24.8.1`; GW kết nối TCP/443 tới S bằng chính địa chỉ WAN của GW thì thành công. Máy C vẫn truy cập được `10.24.8.1`; chưa có bằng chứng về route chiều về và FORWARD rule.”

Kết quả `GW → S` thành công chỉ chứng minh một luồng **phát từ GW**; nó không xác nhận đường **C → GW → S**. Câu hỏi tiếp theo không phải “Có nên bật NAT không?” mà là “Gói từ C đã đi tới đâu, và phản hồi có thể quay lại không?”.

Ghi các đối chứng có ý nghĩa:

| Điểm kiểm tra | Phép thử | Điều được xác nhận nếu thành công |
| --- | --- | --- |
| Client C | Kiểm tra IP/prefix/default route, ARP tới GW | Client có cấu hình và next hop phù hợp |
| Client C | TCP/443 hoặc HTTPS tới S | Kết quả cuối cùng của luồng cần phục hồi |
| GW, giao diện LAN | Quan sát request từ C đi vào | Gói đã tới kernel/điểm capture ở phía LAN |
| GW, giao diện WAN | Quan sát request ra ngoài | Gói đã qua một phần đường forward tới phía WAN theo điểm capture |
| Upstream/server | Xác nhận request và phản hồi | Tách lỗi đường đi khỏi lỗi chiều về và dịch vụ |
| GW tự gọi S | Kết nối từ chính GW (đối chứng phụ) | Chỉ chứng minh đường OUTPUT của GW cho nguồn/route được dùng |

**Lưu ý:** ICMP ping có thể bị chặn. Cùng một URL có thể giải DNS thành các IP khác nhau; hãy ghi **IP peer thực tế** trước khi so sánh. Nếu có proxy, gateway có thể nối tới proxy thay vì S.

## 5. Quy trình khoanh vùng từ client tới gateway

### 5.1. Xác nhận client thực sự gửi gói đến GW

Trên Linux client:

```bash
# Thay interface theo máy, ví dụ eth0
ip -4 addr
ip -4 route
ip -4 route get 198.51.100.20
ip neigh

# Tùy mạng cho phép ICMP; ping thất bại không đủ kết luận GW hỏng
ping -c 3 10.24.8.1
```

Trên Windows PowerShell client:

```powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4 | Sort-Object RouteMetric
Test-NetConnection 10.24.8.1 -InformationLevel Detailed
Test-NetConnection 198.51.100.20 -Port 443
```

Nhìn vào **prefix/mask, default route, interface được chọn và IP nguồn**. Nếu client chọn một VPN interface hoặc default gateway khác, gói có thể **không đến GW đang điều tra**. Nếu ARP tới gateway chưa hoàn thành, vấn đề nằm trước IP forwarding: VLAN, lớp vật lý, địa chỉ gateway, ARP/neighbor hoặc chính sách L2.

Địa chỉ IP tĩnh sai subnet có thể khiến client cố ARP cho đích thay vì gửi gateway, hoặc gửi qua route bất ngờ. Khi đó đổi `ip_forward` trên GW sẽ không giúp gì.

### 5.2. Kiểm tra tính kết nối tới GW bằng đường ứng dụng phù hợp

Một phép ping gateway thành công cho biết ICMP Echo đi và được trả lời (nếu gateway cho phép), **không xác nhận GW chuyển tiếp gói**. Ngược lại, ping không thành công có thể do firewall chặn ICMP nhưng ARP và TCP vẫn hoạt động.

Hãy giữ bản ghi chính xác về interface, next hop, IP đích, port và thông báo lỗi của phép thử dịch vụ thực. Không đánh đồng `Connection refused` với timeout: từ chối có thể là phản hồi TCP RST từ host hoặc thiết bị trung gian, còn timeout không chỉ rõ gói rơi ở chiều nào.

## 6. Kiểm tra Linux: IP forwarding có bật ở kernel không?

Đầu tiên đọc trạng thái, không tự đổi:

```bash
# IPv4: công tắc chuyển tiếp toàn cục
sysctl net.ipv4.ip_forward

# Cách đọc khác, trong hệ thống Linux có procfs
cat /proc/sys/net/ipv4/ip_forward

# IPv6: trạng thái forwarding toàn cục và trên từng interface
sysctl net.ipv6.conf.all.forwarding
sysctl net.ipv6.conf.lan0.forwarding
sysctl net.ipv6.conf.wan0.forwarding
```

**IPv4:** với Linux thông thường, `net.ipv4.ip_forward = 0` nghĩa là IPv4 forwarding trong network namespace đang kiểm tra bị tắt; `1` nghĩa là được bật ở mức kernel. Nếu kernel đang dùng network namespace/container, phải đọc **đúng namespace thực sự nhận gói**, vì namespace có bảng route, interface, firewall và trạng thái mạng riêng. Có thể có bridge/proxy chuyển traffic theo cơ chế khác dù IPv4 forwarding của namespace đó bằng 0.

**IPv6:** `net.ipv6.conf.all.forwarding` và forwarding theo interface liên quan chế độ router/host IPv6. Kiểm tra đúng giao diện nhận/chuyển tiếp và cấu hình RA/ND; không suy ra “toàn bộ IPv6 vận hành đúng” từ một giá trị `1`. Bật forwarding trên một hệ thống trước đó là host có thể thay đổi hành vi nhận **Router Advertisement (RA)**; một giao diện router muốn nhận RA từ upstream đôi khi cần cấu hình `accept_ra = 2` theo thiết kế. Không bật forwarding trước khi xem cả nguồn default route IPv6.

**Giới hạn:** giá trị kernel `1` là **điều kiện cần** cho định tuyến thông thường qua Linux, chưa đủ để đảm bảo:

- Client có route tới GW.
- GW có route egress đúng với **gói đi vào từ client**.
- Firewall `FORWARD`/chính sách L3 cho phép luồng.
- NAT có sẵn nếu kiến trúc yêu cầu.
- Phía đích có đường trả lời và gói về không bị chặn.
- NIC/VLAN/tunnel thực sự mang lưu lượng.

Nếu forwarding bị tắt, hãy ghi nhận như một **điểm chặn có cơ sở** đối với định tuyến L3 trong namespace được kiểm tra. Việc bật tạm hoặc cấu hình bền vững (ví dụ thông qua cấu hình `sysctl.d` do đội quản trị kiểm soát) là **thay đổi mạng** cần cân nhắc thiết kế firewall, RA/IPv6 và phạm vi bảo mật, không nên thực hiện như thao tác thử ngẫu nhiên.

### 6.1. Interface và bảng định tuyến của GW

```bash
# Xem các interface có đúng địa chỉ chưa
ip -br addr
ip -4 addr show dev lan0
ip -4 addr show dev wan0

# Bảng route chính và những bảng có rule đặc biệt
ip -4 route show
ip -4 route show table all
ip -4 rule show

# Tuyến khi GW tự gửi gói: chỉ mang tính đối chứng
ip -4 route get 198.51.100.20

# Tra quyết định đường đi mô phỏng gói đến từ client qua lan0
ip -4 route get 198.51.100.20 from 10.24.8.42 iif lan0
```

Đối với mô hình bài học, bảng route thường cần có:

```text
10.24.8.0/24 dev lan0
192.0.2.0/30 dev wan0
default via 192.0.2.1 dev wan0
```

Đây là **minh họa cấu hình mong đợi**, không phải output thực được đo từ máy. `ip route get ... iif lan0` có thể giúp xem lựa chọn route trong bối cảnh một gói nhận từ `lan0`; tuy vậy nó **không đẩy gói thật qua firewall hay NAT** và không chứng minh kết nối thành công. Nếu `ip rule` chứa rule theo `fwmark`, source, ingress interface, VRF hoặc bảng tùy chọn, kết quả phụ thuộc đúng thông tin đầu vào; thông tin thiếu có thể làm mô phỏng khác traffic thật.

### 6.2. Đừng nhầm default route với route cho mạng LAN

GW phải biết đường **đi tới đích** và **quay về `10.24.8.42`**. Trong mô hình, LAN được nối trực tiếp nên có route `10.24.8.0/24 dev lan0`. Nếu prefix LAN cấu hình sai hoặc LAN tồn tại trong namespace/VRF khác, gói trả về có thể bị gửi đi `wan0`.

Ở upstream, nếu không NAT, cần route đến mạng `10.24.8.0/24` qua `192.0.2.2` (tùy thực tế của lab), và các router xa hơn cũng phải biết đường thích hợp. Khi NAT, upstream thường nhìn thấy nguồn `192.0.2.2`, nhưng vẫn cần đường đến IP này và conntrack trạng thái phù hợp.

### 6.3. Route theo nguồn, RP filtering và mạng bất đối xứng

Trên Linux, **reverse path filtering** (`rp_filter`) có thể bỏ các gói IPv4 trong tình huống đường về được kernel dự tính không phù hợp với interface nhận. Kiểm tra **đọc trạng thái**:

```bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.lan0.rp_filter
sysctl net.ipv4.conf.wan0.rp_filter
```

Giá trị thường gặp: `0` tắt, `1` strict và `2` loose. Việc áp dụng trong Linux có tương tác giữa giá trị `all` và từng interface, và còn phụ thuộc routing/policy rules. Đừng chỉ thấy `rp_filter=1` rồi khẳng định đó là nguyên nhân. Cần đối chiếu đường nguồn, route chiều về, điểm bắt trước/sau và log drop nếu có. Trong môi trường multi-homed hoặc routing bất đối xứng, strict RPF có thể liên quan nhưng việc thay đổi phải xét chính sách chống giả mạo nguồn.

## 7. Kiểm tra Windows khi máy đóng vai trò router hoặc gateway

Máy Windows có nhiều card mạng không tự trở thành một router đầy đủ. Trên các phiên bản có mô-đun NetTCPIP, có thể xem IP interface, trạng thái forwarding và route bằng PowerShell:

```powershell
Get-NetIPConfiguration
Get-NetIPInterface -AddressFamily IPv4 |
    Format-Table InterfaceAlias, InterfaceIndex, ConnectionState, Forwarding, InterfaceMetric
Get-NetIPInterface -AddressFamily IPv6 |
    Format-Table InterfaceAlias, InterfaceIndex, ConnectionState, Forwarding, InterfaceMetric
Get-NetRoute -AddressFamily IPv4 |
    Sort-Object DestinationPrefix, RouteMetric
Get-NetRoute -AddressFamily IPv6 |
    Sort-Object DestinationPrefix, RouteMetric
```

Trường `Forwarding` biểu thị trạng thái ở cấp interface theo hệ điều hành. Trên Windows Server, vai trò **Routing and Remote Access (RRAS)**, cấu hình NAT/routing, firewall và các dịch vụ liên quan còn cần được xem nếu máy thực sự được thiết kế làm gateway. Không suy từ một giao diện `Forwarding: Enabled` rằng mọi VLAN, mọi profile firewall và mọi luồng đã đi qua được.

Một cấu hình Windows có Internet Connection Sharing, VPN, NAT hoặc proxy có thể xử lý lưu lượng qua các cơ chế riêng; hãy xác nhận **máy đang được triển khai làm gì** trước khi so kết quả với router Linux. Đừng sửa registry, bật RRAS hoặc chỉnh interface forwarding trên máy người dùng chỉ để kiểm tra, vì có thể thay đổi đường mạng và chính sách bảo mật.

## 8. Firewall FORWARD: kernel cho chuyển tiếp nhưng rule có cho qua không?

Trên Linux router dùng netfilter, lưu lượng tới một địa chỉ **không thuộc chính GW** thường đi qua xử lý `FORWARD`; lưu lượng **đến chính GW** đi qua `INPUT`, còn lưu lượng **GW tự phát ra** đi qua `OUTPUT`. Đây là điểm khác biệt giải thích rất nhiều sự cố “gateway vẫn vào mạng được nhưng client không vào”.

```mermaid
flowchart LR
    I[Frame tới lan0] --> P[PREROUTING: DNAT nếu có]
    P --> R{Quyết định route}
    R -->|Đích là GW| IN[INPUT: dịch vụ tại GW]
    R -->|Đích ở ngoài| FW[FORWARD: firewall/conntrack]
    FW --> N[POSTROUTING: SNAT nếu có]
    N --> O[Gói ra wan0]
    LOCAL[Tiến trình trên GW] --> OUT[OUTPUT: lưu lượng cục bộ]
    OUT --> O
```

Sơ đồ mô tả đường xử lý khái niệm của IPv4 qua netfilter. Trên thực tế còn các hook/priority, bridge, overlay, policy routing, container, eBPF/XDP hoặc offload phần cứng; không lấy sơ đồ thay cho kiểm tra luồng thật.

### 8.1. Xem rule/counter hiện hành mà không sửa

```bash
# Nếu hệ thống sử dụng nftables
sudo nft list ruleset

# Nếu dùng iptables hoặc lớp iptables tương thích
sudo iptables -L FORWARD -n -v
sudo iptables -t nat -S

# Xem giao diện và counters tổng (không có nghĩa là riêng luồng này)
ip -s link show dev lan0
ip -s link show dev wan0
```

Một hệ thống có thể dùng nftables, iptables-nft, iptables-legacy hoặc công cụ quản lý cao hơn như firewalld, Docker/Kubernetes. Đừng giả định hai bảng hiển thị là **hai bộ rule độc lập** hay một bảng rỗng là “không có firewall”; cần xác định backend thực của môi trường. `nft list ruleset` có thể chứa địa chỉ nội bộ, chính sách nhạy cảm: chỉ chia sẻ bản đã ẩn thông tin.

Kiểm tra **hook forward**, policy mặc định và allow/drop theo IP nguồn/đích, giao diện, state và port:

- Policy `drop` không đồng nghĩa mọi gói bị chặn nếu có rule `accept` khớp.
- Có rule `accept` không có nghĩa luồng được cho qua nếu rule khác hoặc hook/chain ở nơi khác vẫn lọc.
- Counter gói tăng chứng minh đã có lưu lượng khớp rule trong khoảng theo dõi; nếu rule phục vụ nhiều luồng, chưa chắc đó là gói đang điều tra.
- Rule `ct state established,related accept` thường cần cho đường trả về trong firewall trạng thái; nó không tự cho phép **gói SYN mới** nếu thiếu rule `NEW` theo thiết kế.
- Chặn gói có thể do security policy ở upstream, hypervisor, cloud network hoặc thiết bị vật lý chứ không nằm trên host.

**Phân biệt lỗi tầng TCP:** nếu C gửi SYN tới S mà GW vẫn nhận nhưng không phát ra WAN, cần kiểm tra trạng thái forwarding, route và FORWARD policy. Nếu SYN đã rời WAN, nhưng không có SYN-ACK về, bước tiếp theo là upstream, route chiều về hoặc firewall trên đường, chưa đủ căn cứ gọi lỗi Linux FORWARD.

### 8.2. Firewall cho DNS nhưng không cho HTTPS

Client có thể phân giải DNS (UDP/TCP 53 tới resolver nội bộ) nhưng không thể TCP/443 tới dịch vụ ngoài. Điều đó chứng minh DNS cho phép thử cụ thể, **không** chứng minh forwarding cho mọi giao thức/đích. Với IPv6, cần cho phép các bản tin ICMPv6 cần thiết cho Neighbor Discovery/Path MTU Discovery theo kiến trúc; chặn bừa mọi ICMPv6 có thể làm IPv6 hỏng khó chẩn đoán.

## 9. NAT: khi nào liên quan và khi nào không?

Khi gói từ `10.24.8.42` được chuyển tiếp ra `wan0` mà upstream không biết route về `10.24.8.0/24`, có hai hướng kiến trúc thường gặp:

1. **Routed end-to-end, không NAT:** khai báo đường trả về mạng LAN trên các router cần thiết, cho phép chính sách phù hợp và bảo đảm không bị chặn do chống giả mạo nguồn.
2. **SNAT tại gateway phù hợp thiết kế:** chuyển IP nguồn từ LAN thành địa chỉ egress như `192.0.2.2`, giữ bảng trạng thái để phản hồi tới `192.0.2.2` được dịch ngược về `10.24.8.42`. Kỹ thuật `MASQUERADE` thường được sử dụng khi địa chỉ egress có thể thay đổi.

### 9.1. Trước và sau SNAT

| Điểm quan sát | Source IP:port ví dụ | Destination IP:port ví dụ |
| --- | --- | --- |
| `lan0` trước NAT | `10.24.8.42:51000` | `198.51.100.20:443` |
| `wan0` sau SNAT (giả định) | `192.0.2.2:61000` | `198.51.100.20:443` |
| Phản hồi tại `wan0` | `198.51.100.20:443` | `192.0.2.2:61000` |
| Phản hồi về `lan0` sau dịch ngược | `198.51.100.20:443` | `10.24.8.42:51000` |

Port `61000` chỉ là ví dụ; NAT có thể giữ port gốc hoặc thay đổi tùy trường hợp. Luồng trong log/capture cần được đối chiếu bằng **tuple trước/sau NAT, thời điểm, TCP sequence và trạng thái kết nối**, không đòi hỏi source IP hai phía giống nhau.

Trên Linux có `conntrack` được cài và cấp quyền phù hợp, có thể **đọc** trạng thái:

```bash
# Có thể có nhiều luồng; kết quả và khả năng hiển thị tùy kernel/công cụ
sudo conntrack -L -p tcp
```

`conntrack -L` có thể chứa nhiều IP nội bộ; chỉ trích phần liên quan và ẩn dữ liệu nhạy cảm khi chia sẻ. **Không có entry** chưa chứng minh chưa có kết nối: traffic có thể không đến hook đang xem, dùng flow offload, hết hạn, chạy namespace khác hoặc công cụ không đọc được state phù hợp. Không tùy tiện flush conntrack trên router sản xuất vì có thể làm gián đoạn nhiều phiên đang hoạt động.

### 9.2. Những trường hợp bật NAT không giải quyết được

- Client không gửi gói tới GW do default route sai.
- GW không nhận được frame vì vấn đề ARP/VLAN/link.
- `ip_forward` tắt nên định tuyến L3 thông thường không diễn ra.
- Route trên GW trỏ sai egress, gateway hoặc VRF.
- Firewall `FORWARD` chặn lưu lượng.
- Upstream chặn source/destination theo chính sách hoặc server không lắng nghe cổng.
- Phản hồi đi về một NAT gateway khác và không có state tương ứng.

NAT không phải một nút “sửa Internet” chung. Nếu có route private end-to-end đúng, việc thêm NAT còn có thể làm mất địa chỉ nguồn cần thiết cho log/ACL.

## 10. Kiểm tra đồng thời cả chiều đi và chiều về

Nhiều người chỉ nhìn request từ C rồi kết luận “forwarding được” khi thấy SYN ở WAN. Để xác nhận luồng hai chiều, hãy vẽ đầy đủ:

```mermaid
sequenceDiagram
    participant C as Client 10.24.8.42
    participant L as GW lan0
    participant W as GW wan0
    participant S as Server 198.51.100.20
    C->>L: TCP SYN tới S:443
    L->>W: Route + FORWARD + SNAT nếu có
    W->>S: TCP SYN
    S-->>W: TCP SYN, ACK
    W-->>L: Conntrack/NAT ngược + route/FORWARD
    L-->>C: TCP SYN, ACK
    C->>S: ACK qua GW, sau đó TLS/HTTP
```

Đây là sơ đồ khái niệm; trong mô hình thực tế có upstream và nhiều router trung gian. NAT, proxy hoặc load balancer có thể làm gói trên các đoạn mang địa chỉ khác nhau.

| Quan sát tại GW | Điều đã biết | Bước tiếp theo |
| --- | --- | --- |
| Không thấy SYN từ C ở `lan0` | GW chưa quan sát thấy request ở điểm bắt | Kiểm tra route của C, ARP, VLAN, cổng, điểm capture và VPN |
| Có SYN ở `lan0`, không thấy ở `wan0` | Gói không được quan sát ra WAN theo bộ lọc | Xem `ip_forward`, route, policy routing, firewall, NAT, alternate egress và capture filter |
| Có SYN trên WAN, không thấy SYN-ACK về | GW đã quan sát request rời giao diện WAN | Kiểm tra upstream, policy theo nguồn, NAT/return route và server |
| Có SYN-ACK vào WAN, không về LAN | Phản hồi đến GW nhưng chưa tới client ở điểm đo LAN | Kiểm tra conntrack, DNAT ngược, route về LAN, FORWARD, RPF và capture |
| Có SYN-ACK rời LAN nhưng client không thấy | GW đã gửi phản hồi ra LAN | Kiểm tra switch/VLAN, neighbor, Wi-Fi, NIC và client firewall |
| TCP hoàn tất nhưng HTTPS lỗi | Forwarding cho TCP hiện hoạt động với luồng thử | Kiểm tra TLS/SNI/cert, HTTP, proxy, ứng dụng và log |

**Nhớ rằng:** một kết quả `tcpdump` không thấy gói có thể do bắt sai interface, sai filter, NAT thay tuple, packet offload hoặc tải làm rơi gói tại điểm capture. Trước khi kết luận gói không tồn tại, phải xác nhận **điểm bắt và filter đúng**.

## 11. Bắt gói tin ở hai giao diện để định vị điểm dừng

Trên **Linux GW**, sau khi xác định đúng `lan0` và `wan0`, có thể tiến hành hai bản bắt ngắn trong cửa sổ tái hiện được cho phép. Cần quyền root hoặc quyền bắt gói thích hợp:

```bash
# Terminal 1: phía LAN, trước khi SNAT
sudo tcpdump -i lan0 -nn -s 0 -w forward-lan.pcap \
  'host 10.24.8.42 and (host 198.51.100.20 or arp)'

# Terminal 2: phía WAN; sau SNAT có thể không còn 10.24.8.42
sudo tcpdump -i wan0 -nn -s 0 -w forward-wan.pcap \
  'host 198.51.100.20 and (tcp port 443 or icmp)'
```

Hai lệnh được chạy **đồng thời trên hai terminal** trong một lần tái hiện để so cùng luồng; dừng bằng Ctrl+C khi đã đủ dữ liệu. Bộ lọc LAN ở trên có mục tiêu chính là IP endpoint; nếu cần bắt **ARP dành cho gateway** mà chưa có request đến S, hãy mở bản bắt riêng:

```bash
sudo tcpdump -i lan0 -nn -s 0 -w forward-arp.pcap 'arp'
```

Lý do: biểu thức `host 10.24.8.42 and (host 198.51.100.20 or arp)` có thể không giữ được mọi gói ARP bạn cần nếu BPF diễn giải địa chỉ ARP theo packet và ngữ cảnh khác. Vì vậy bắt riêng ARP giúp giảm khả năng lọc mất dấu hiệu cần điều tra.

Nếu gateway có interface PPP, WireGuard, IPsec, container veth, VRF hoặc cloud ENI, hãy xác định **interface dữ liệu thật**. `-i any` đôi khi giúp tìm luồng nhưng có thể cho bản sao của cùng gói trên nhiều interface; không dùng số lượng gói trên `any` làm bằng chứng mất gói/nhân bản nếu chưa phân biệt điểm thu.

### 11.1. Bộ lọc Wireshark để đọc pcap

```text
ip.addr == 10.24.8.42 && ip.addr == 198.51.100.20
ip.addr == 192.0.2.2 && ip.addr == 198.51.100.20
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
icmp
arp
```

Các dòng trên là **display filter của Wireshark**, khác capture filter BPF của `tcpdump`. Sau SNAT, dùng IP `192.0.2.2` để xem WAN; đừng lọc theo `10.24.8.42` ở cả hai nơi rồi nhận định gói biến mất. Với IPv6, dùng `ipv6.addr`, `icmpv6` và bộ lọc phù hợp.

### 11.2. Cặp dấu vết điển hình

Giả sử client gửi SYN từ `10.24.8.42:51000` đến `198.51.100.20:443`:

**Ví dụ 1:** `lan0` thấy SYN lặp lại nhưng `wan0` không thấy. Điều tra kernel forwarding, route/policy, firewall ở GW, alternate egress và giới hạn capture.

**Ví dụ 2:** `wan0` thấy SYN đã SNAT từ `192.0.2.2`, không thấy SYN-ACK. Xem route upstream, ACL, đích/port, và điểm bắt gần server; không khẳng định GW mất phản hồi khi chưa thấy phản hồi được gửi.

**Ví dụ 3:** `wan0` nhận SYN-ACK về `192.0.2.2`, `lan0` không thấy SYN-ACK về `10.24.8.42`. Tập trung kiểm tra conntrack/NAT trạng thái, FORWARD return rule, route LAN, RPF hoặc kernel/network namespace.

**Ví dụ 4:** `lan0` thấy cả SYN và SYN-ACK sau NAT ngược, nhưng client không nhận. Khi đó cần kiểm tra tầng liên kết giữa GW và client (switch, VLAN, Wi-Fi, ARP/ND), NIC hoặc firewall client.

**Vấn đề capture:** pcap chứa IP nội bộ, port, và có thể cả payload chưa mã hóa. Chỉ bắt trên hệ thống có quyền, giới hạn filter và thời gian, quản lý tệp theo chính sách, ẩn thông tin nhạy cảm khi chia sẻ.

## 12. IPv6 forwarding: kiểm tra thêm RA, ND, default route

Đối với IPv6, dùng cùng tư duy: địa chỉ/prefix client, default router, route của GW, trạng thái forwarding, firewall và **đường về**. Tuy nhiên **không giả định cần NAT66**. Nhiều mạng IPv6 dùng định tuyến end-to-end với các prefix được cấp phát/delegate đúng.

Mô hình giả định:

- LAN: `2001:db8:24:8::/64`; GW LAN `2001:db8:24:8::1`; client `2001:db8:24:8::42`.
- Uplink: `2001:db8:ff::/64`; GW WAN `2001:db8:ff::2`, upstream `2001:db8:ff::1`.
- Server: `2001:db8:100::20`, đường được định tuyến trong lab.

Trên Linux GW:

```bash
ip -6 addr show
ip -6 route show
ip -6 rule show
ip -6 route get 2001:db8:100::20 from 2001:db8:24:8::42 iif lan0

sysctl net.ipv6.conf.all.forwarding
sysctl net.ipv6.conf.lan0.forwarding
sysctl net.ipv6.conf.wan0.forwarding

# Xem GW có đang nhận RA từ upstream theo thiết kế không
sysctl net.ipv6.conf.wan0.accept_ra

# Kiểm tra ND cache
ip -6 neigh show
```

**Điểm đặc biệt cần nhớ:**

1. Client cần một default route IPv6 phù hợp; route mặc định IPv6 thường được học qua **Router Advertisement (RA)**, không phải default gateway option của DHCPv6.
2. GW phải có default route IPv6 hoặc route tới mạng đích và phải công bố/được định tuyến prefix LAN theo thiết kế.
3. Trên Linux, khi forwarding được bật, mặc định hành vi nhận RA có thể thay đổi. Nếu WAN router cần nhận RA upstream, `accept_ra=2` trong một số cấu hình cho phép nhận RA dù forwarding bật. Không tự đặt giá trị này khi chưa hiểu thiết kế mạng và cơ chế triển khai.
4. IPv6 phụ thuộc **Neighbor Discovery**, và ICMPv6 như Packet Too Big cho **Path MTU Discovery**; chặn thiếu suy xét có thể làm phiên TCP/TLS bị treo dù địa chỉ và route nhìn hợp lệ.
5. Nguồn/đích thuộc `2001:db8::/32` chỉ dùng cho tài liệu, không gửi các phép đo tới Internet thực.

Khi gateway là router IPv6 nhưng client chỉ có `fe80::` (link-local), cần kiểm tra RA/SLAAC, prefix, chính sách DHCPv6 hoặc cấu hình tĩnh. `fe80::` không đủ cho truy cập IPv6 ngoài liên kết. Nếu IPv4 hoạt động mà IPv6 không, kiểm tra từng họ địa chỉ riêng thay vì nói “IP forwarding đã ổn” cho cả hai.

## 13. Routing qua VPN, VLAN và môi trường ảo

Máy gateway hiện đại thường có nhiều hơn hai card:

- Một `lan0` nối VLAN người dùng và `wan0` ra upstream.
- Một tunnel WireGuard/IPsec (`wg0`, `tun0`, XFRM) có thể có route riêng.
- Một bridge/container network (`br0`, `docker0`, `veth*`) có thể xử lý frame và dùng NAT/routing riêng.
- VM/instance trong môi trường ảo có thể còn chịu chính sách chống giả mạo nguồn/đích, security rules hoặc tính năng offload ở lớp hypervisor.
- VRF hoặc policy routing có thể chọn next hop khác theo source/mark/ingress.

### Ví dụ: VPN là egress nhưng route vẫn chọn WAN

Giả sử yêu cầu: traffic từ `10.24.8.0/24` phải qua `wg0` tới mạng dịch vụ `10.50.0.0/16`. GW có thể bật `ip_forward=1`, nhưng `ip rule`/`ip route` không đưa gói từ LAN tới `wg0`. Khi client mất kết nối:

1. Kiểm tra route và policy trong đúng network namespace/VRF của `lan0`.
2. Xác nhận peer VPN, allowed prefixes, trạng thái tunnel và firewall `FORWARD`.
3. Bắt tại `lan0` và `wg0`, không chỉ `wan0`.
4. Kiểm tra đường về từ mạng `10.50.0.0/16`, NAT nếu có, và chính sách phía VPN.

**Nguyên tắc:** nếu pcap không xuất hiện trên interface “dự kiến”, trước tiên xác định **gói có được định tuyến sang một interface khác hay không**, thay vì kết luận kernel đã drop.

## 14. Tình huống chẩn đoán có lời giải

### Tình huống A — Gateway vào Internet được, client không vào được

**Triệu chứng giả định:** GW chạy `curl` tới dịch vụ S thành công; C gửi HTTPS tới S bị timeout. `ip route` trên GW có default route đúng.

**Bằng chứng bổ sung:**

- C có `10.24.8.42/24` và next hop `10.24.8.1` đúng.
- `tcpdump -i lan0` của GW có SYN từ C đến S.
- `sysctl net.ipv4.ip_forward` trả `0`.
- `tcpdump -i wan0` không có SYN của luồng này, trong khi phép thử GW tự phát có SYN.

**Kết luận có cơ sở:** tại thời điểm kiểm tra, **kernel IPv4 forwarding đang tắt** trên đúng network namespace GW; đây là chướng ngại phù hợp với việc GW tự ra mạng nhưng không định tuyến request của C. Không cần đoán DNS hỏng. Sau khi người quản trị xem thiết kế/cho phép forwarding và firewall phù hợp, chạy lại **từ C**, xác minh SYN đi ra WAN, SYN-ACK về và HTTPS thành công. Việc bật forwarding không thay thế kiểm tra đường về.

### Tình huống B — `ip_forward = 1`, gói vào LAN nhưng không ra WAN

**Triệu chứng:** C timeout, `lan0` thấy SYN, `wan0` không thấy; route get mô phỏng cho ra `wan0`.

**Bằng chứng bổ sung:** rule `FORWARD` của firewall có counter drop tăng đúng thời điểm với tuple C→S; không có rule accept phù hợp.

**Kết luận:** nghi mạnh **filtering tại GW**. Kiểm tra rule/hook thật, chain priority, state và policy trước khi người quản trị sửa. Đừng chỉ thay `ip_forward` từ 1 thành 1 hoặc bật SNAT; vấn đề đang nằm ở chính sách chuyển tiếp.

### Tình huống C — SYN đã rời WAN nhưng phản hồi không quay về

**Triệu chứng:** `lan0` thấy SYN từ `10.24.8.42`; `wan0` thấy SYN cùng source private, **không** có SNAT. Upstream không có route đến `10.24.8.0/24`.

**Kết luận:** đường đi chiều đầu có bằng chứng, nhưng đường về của địa chỉ nguồn riêng **không được định tuyến trong mô hình này**. Người quản trị cần chọn kiến trúc: thêm route chiều về đầy đủ hoặc SNAT tại điểm biên được thiết kế; sau đó xác minh hai chiều. Không kết luận cần NAT trong mọi trường hợp vì mạng được định tuyến riêng có thể hoạt động tốt không NAT.

### Tình huống D — SYN-ACK vào WAN nhưng không thấy ra LAN

**Triệu chứng:** GW đã SNAT, WAN nhận SYN-ACK về `192.0.2.2`, LAN không thấy trả về C. Log conntrack không có state tương ứng.

**Giả thuyết:** state hết hạn/khác namespace, asymmetric return path, policy drop, mất đồng bộ HA NAT, interface/route LAN sai hoặc bản bắt không đúng. Không kết luận “conntrack hỏng” chỉ vì một lần `conntrack -L` không hiển thị entry.

**Bước kế:** đối chiếu 5-tuple trước/sau NAT và log firewall, xem tình trạng flow offload, route về LAN và cặp thiết bị HA. Bắt đồng thời ở WAN/LAN với filter đã xét NAT để phân biệt.

### Tình huống E — IPv4 thành công, IPv6 thất bại sau khi bật router mode

**Triệu chứng:** trước thay đổi, GW nhận default route IPv6 qua RA trên WAN. Sau khi bật IPv6 forwarding, `ip -6 route` không còn default route; client LAN vẫn có địa chỉ IPv6 nhưng mất kết nối ngoài.

**Giả thuyết phù hợp:** chế độ router làm thay đổi cách nhận RA trên WAN, trong khi kiến trúc upstream dựa vào RA để cấp default route. Đọc `accept_ra` và log RA, xác minh thiết kế có cần chấp nhận RA khi forwarding. Sau khi cấu hình được người quản trị điều chỉnh đúng, xác minh prefix/route hai phía, ND, ICMPv6 và kết nối thực từ client.

## 15. Những sai lầm cần tránh

| Thói quen sai | Vì sao sai | Cách làm có căn cứ |
| --- | --- | --- |
| “Gateway ping Internet được nên forwarding tốt” | Ping/`curl` do GW phát dùng luồng local OUTPUT | Thử từ client và bắt cả LAN/WAN |
| “Có hai NIC là router rồi” | Host có thể không bật forwarding hoặc không có route/policy | Kiểm tra forwarding, route, FORWARD và đường về |
| “Bật `ip_forward=1` là đủ” | Firewall, NAT/return route, neighbor và link vẫn có thể lỗi | Đi theo chuỗi dữ kiện từng chặng |
| “Phải NAT mới thông mạng” | Mạng có route chiều về đúng có thể chạy không NAT | So route upstream trước khi thêm NAT |
| “Không thấy IP nguồn C trên WAN nghĩa là gói mất” | SNAT có thể đổi IP/cổng nguồn | Bắt cả hai phía và đối chiếu tuple/NAT state |
| “Đã thấy SYN trên WAN là end-to-end OK” | Không biết SYN tới server hay phản hồi về được | Bắt SYN-ACK và kiểm tra đường về |
| “Ping thất bại chứng minh route sai” | ICMP có thể bị lọc/rate-limit | Kiểm tra next hop, ARP/ND và đúng TCP/UDP port |
| “Xóa conntrack để sửa lỗi” | Có thể ngắt nhiều kết nối đang hoạt động và phá bằng chứng | Đọc state/log và thay đổi có kiểm soát |
| “Mọi Linux container dùng chung forwarding và firewall” | Namespace, CNI, bridge, overlay, NAT có thể khác | Xác định namespace/VRF/interface thực |
| “IPv6 cần NAT giống IPv4 private” | IPv6 thường dùng prefix và định tuyến end-to-end | Kiểm tra RA, forwarding, route, ICMPv6 và return path |
| “`tcpdump` không thấy gói tức không hề có gói” | Có thể sai interface, sai filter, NAT hoặc offload | Kiểm tra điểm bắt, tuple và bản bắt đối chứng |

## 16. Bảng kiểm chứng theo thứ tự: IP forwarding có thật sự hoạt động?

| Bước | Điều phải xác nhận | Dữ liệu bằng chứng |
| --- | --- | --- |
| 1 | Client chọn gateway phù hợp cho IP đích | `ip route get` / `Get-NetRoute` và IP/prefix client |
| 2 | Frame tới gateway, ARP/ND hoạt động | Neighbor table, pcap trên LAN |
| 3 | Đúng namespace/router có forwarding bật | `sysctl`/`Get-NetIPInterface` tại đúng hệ |
| 4 | Router có route/policy tới đích cho nguồn client | `ip route get ... iif ...`, `ip rule`, bảng route |
| 5 | Firewall cho phép gói mới đi qua | nftables/iptables/Windows policy và counters/log |
| 6 | Request rời đúng interface, NAT đúng nếu có | pcap WAN, conntrack và IP nguồn trước/sau NAT |
| 7 | Upstream/server thấy gói và gửi phản hồi | pcap/log phía đối diện, route chiều về |
| 8 | GW nhận và forward phản hồi về client | pcap WAN/LAN, policy/state, route LAN |
| 9 | Client hoàn tất TCP/TLS/HTTP của dịch vụ | `curl -v`, mã lỗi, request ID/log server |
| 10 | Sau xử lý, thử lại cùng điều kiện và ghi bằng chứng | Timestamp, điểm đo, lệnh, output, counters và log |

### Mẫu ghi nhận sự cố

```text
Incident ID / timestamp ISO 8601 và múi giờ:
Client / IP nguồn / subnet / interface / default gateway:
Đích IP/port/protocol, hostname và cách phân giải DNS:
Gateway ID / namespace hoặc VRF / LAN và WAN interface:
Trạng thái IPv4 ip_forward hoặc IPv6 forwarding:
Route/rule áp dụng cho gói từ client:
Firewall hook/policy và counter/log phù hợp:
Có NAT? IP/cổng trước và sau, state liên quan:
Pcap LAN ingress: SYN/request đã thấy? timestamp/tuple:
Pcap WAN egress: SYN/request đã thấy? timestamp/tuple:
Pcap WAN ingress: SYN-ACK/response đã thấy? timestamp/tuple:
Pcap LAN egress: response về client đã thấy? timestamp/tuple:
Route chiều về và điểm chứng minh:
Phản hồi DNS/TCP/TLS/HTTP; lỗi nguyên văn:
Giả thuyết đã bác bỏ / còn có cơ sở:
Điều chưa có bằng chứng và người có quyền xác minh:
Hành động được ủy quyền / thời điểm / rollback:
Kết quả đo lại từ chính client bị lỗi:
```

## 17. Thực hành và tự đánh giá

Các bài tập dùng **môi trường lab cô lập**, không yêu cầu sửa router sản xuất. Nếu cần thay IP forwarding, firewall hoặc route để tạo lỗi, chỉ người có quyền thực hiện trên topology học tập và lưu baseline trước khi đổi.

### Bài 1 — Lỗi nằm ở đâu khi GW tự vào mạng được?

Cho C (`10.24.8.42`) gửi TCP SYN tới S (`198.51.100.20:443`). GW dùng `curl` tới S được. `lan0` của GW thấy SYN từ C; `wan0` không thấy. `sysctl net.ipv4.ip_forward` bằng `0`.

**Câu hỏi:** có thể kết luận gì, không thể kết luận gì và phải thử lại như thế nào?

**Đáp án định hướng:** forwarding IPv4 của namespace được kiểm tra đang tắt và phù hợp với việc gói không được L3 forward. Chưa biết firewall và route chiều về có đúng sau khi bật hay không. Người quản trị xử lý theo thiết kế, rồi đo từ C, pcap hai đầu, TCP/TLS/HTTP và đường về.

### Bài 2 — Tìm chặng mất gói giữa hai phía NAT

Giả sử pcap `lan0` ghi `10.24.8.42:51000 → 198.51.100.20:443 SYN`. `wan0` ghi `192.0.2.2:61000 → 198.51.100.20:443 SYN`. Phía S nhận SYN và gửi SYN-ACK tới `192.0.2.2:61000`; pcap WAN của GW **có** SYN-ACK; LAN không có phản hồi về client.

**Câu hỏi:** WAN IP đổi có nghĩa là lỗi không? Điểm kiểm tra tiếp là gì?

**Đáp án:** IP và port thay đổi phù hợp với SNAT nên chưa phải lỗi. Vì phản hồi vào WAN nhưng không ra LAN, kiểm tra conntrack/NAT ngược, FORWARD chiều về, route LAN, RPF, namespace và capture. Không quy lỗi cho server vì đã quan sát nó gửi phản hồi.

### Bài 3 — Phân biệt route lỗi với firewall drop

Trên GW, `ip_forward=1`, `ip route get ... iif lan0` chọn `wan0`, nhưng gói SYN không xuất hiện tại WAN. Khi kiểm tra firewall, counter của một rule drop trong hook forward tăng cùng thời điểm và khớp nguồn/đích/cổng.

**Câu hỏi:** điều gì đã có bằng chứng mạnh? Bằng chứng bổ sung nào làm kết luận chắc hơn?

**Đáp án:** khả năng cao luồng bị lọc tại GW theo rule tương ứng. Cần xem thứ tự rule/hook, log hoặc trace có tuple đúng và xác minh không có egress khác; sau khi chỉnh policy có kiểm soát, thử lại luồng client.

### Bài 4 — Có route đi nhưng thiếu route về

GW không SNAT, gửi gói nguồn `10.24.8.42` ra WAN. Upstream `192.0.2.1` không biết route tới `10.24.8.0/24`. Máy C timeout.

**Câu hỏi:** nêu hai phương án kiến trúc và điều kiện kiểm chứng?

**Đáp án:** (1) Thêm route private LAN về GW trên các router liên quan, kèm policy hai chiều; hoặc (2) SNAT tại điểm biên theo thiết kế để phản hồi tới địa chỉ egress được định tuyến. Trong cả hai, pcap hai phía, firewall/conntrack, return path và phép thử từ C phải xác nhận thành công.

### Bài 5 — IPv6 forwarding bật làm mất default route WAN

GW từng học default route từ RA. Sau khi chuyển sang router mode IPv6, default route biến mất; LAN client vẫn có địa chỉ global nhưng không truy cập mạng khác.

**Câu hỏi:** vì sao liên quan IP forwarding, và cần kiểm tra những gì ngoài `all.forwarding`?

**Đáp án:** router mode Linux có thể thay đổi hành vi nhận RA; xem `wan0.accept_ra`, thông báo RA upstream, `ip -6 route`, forwarding theo interface, ND, firewall ICMPv6 và route/prefix chiều về. Không tự dùng NAT66 để che lỗi thiếu route.

### Bài 6 — Đánh giá một kết luận chưa đủ dữ liệu

Một đồng nghiệp nói: “Tôi thấy `net.ipv4.ip_forward=1` và `curl` chạy được trên GW nên forwarding đã hoàn toàn bình thường”.

**Đáp án:** chưa đủ. Cần kiểm tra traffic thật từ client với đúng source/destination, route/policy cho gói đến từ LAN, FORWARD firewall, WAN egress, NAT nếu có, phản hồi chiều về và kết quả TCP/TLS/HTTP từ client.

## 18. Tiêu chí hoàn thành và kết luận

Một lần kiểm tra IP forwarding được coi là có thể bàn giao khi ghi rõ:

- **Luồng nào cần chuyển tiếp:** IP nguồn/đích, cổng, giao thức, giao diện đi vào, giao diện dự kiến ra, thời điểm và phạm vi ảnh hưởng.
- **Lớp nào đã qua:** client chọn gateway đúng, GW thấy gói ingress, trạng thái kernel forwarding, route/policy, firewall FORWARD, gói egress, gói về, hoàn tất ứng dụng.
- **Có NAT hay không và vì sao:** thấy tuple trước/sau NAT; nêu rõ return route hoặc policy cần thiết, không mặc định “thiếu NAT là sai”.
- **Bằng chứng tại ranh giới cuối cùng được quan sát:** bản bắt hai đầu và log/counter được ghép đúng timestamp; giới hạn capture, offload, namespace hoặc dữ liệu còn thiếu.
- **Kết quả sau xử lý:** người có quyền thay đổi được ghi nhận; cùng phép thử từ **client từng bị lỗi** thành công ở mức TCP/TLS/HTTP và đường về, không chỉ chạy `curl` từ GW.

Ghi “IPv4 forwarding đang tắt trên gateway nhận gói; đã quan sát SYN vào LAN nhưng không thấy rời WAN; cần kiểm tra firewall/route chiều về sau khi cấu hình” chính xác hơn khẳng định “bật forwarding là hết mọi lỗi”. Tư duy của **NETWORK_TROUBLESHOOTING** là biến từng chặng của gói tin thành một giả thuyết có thể đo và bác bỏ, qua đó tìm nguyên nhân dựa trên DNS, IP, routing, TCP, TLS, HTTP, packet capture và log thay vì sửa cấu hình theo cảm tính.
