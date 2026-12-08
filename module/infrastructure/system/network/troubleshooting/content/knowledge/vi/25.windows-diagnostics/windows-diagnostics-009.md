# Khoanh vùng adapter VPN, mạng ảo Hyper-V và môi trường WSL

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Vẽ đường đi của một kết nối giữa **ứng dụng Windows, adapter vật lý, VPN, Hyper-V virtual switch, máy ảo Hyper-V, WSL 1 và WSL 2**; xác định nơi phát sinh TCP socket, IP nguồn, NAT và DNS query.
- Phân biệt **Ethernet/Wi-Fi adapter**, **VPN virtual adapter**, **vEthernet của Hyper-V**, **Default Switch**, virtual switch External/Internal/Private, và interface mạng Linux bên trong WSL 2.
- Giải thích vì sao **Windows host truy cập được dịch vụ nhưng WSL/VM không truy cập được**, hoặc vì sao một server trong WSL nghe trên localhost nhưng thiết bị khác không kết nối được.
- Kiểm tra adapter, địa chỉ, prefix, route, interface metric, DNS, VPN profile, Windows/Hyper-V firewall và TCP listener bằng những lệnh quan sát **đúng hệ điều hành và đúng network namespace**.
- Phân biệt các cơ chế **VPN split tunnel/full tunnel, split DNS/NRPT, WSL 2 NAT và mirrored networking** theo phiên bản và cấu hình thực, tránh khẳng định mọi máy Windows đều có cùng behavior.
- Sử dụng đối chứng theo ma trận **Windows ↔ WSL ↔ Hyper-V VM ↔ VPN ↔ LAN/Internet** để khoanh vùng lỗi ở lớp DNS, route/NAT, firewall, TCP, TLS hay HTTP/gRPC.
- Thu thập log, packet capture và biên bản sự cố có đủ **nguồn–đích, giao thức, cổng, thời điểm, điểm đo, cấu hình hiện hành, quan sát và bất định** trước khi đề xuất thay đổi.

Bài thuộc chương **Chẩn đoán Windows** trong mô-đun **NETWORK_TROUBLESHOOTING**, hướng đến quy trình chẩn đoán lỗi mạng từ triệu chứng và phạm vi ảnh hưởng qua DNS, IP, routing, TCP, TLS, HTTP bằng phép đo, gói tin và log, thay vì thay đổi cấu hình theo phỏng đoán.

> **Phạm vi an toàn:** Tên `api.example.test`, `intranet.corp.example.test` và dải IPv4 `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, IPv6 `2001:db8::/32` là dữ liệu tài liệu. Những lệnh tạo traffic, listener, thay virtual switch, NAT, DNS, firewall hoặc VPN cần sự cho phép của chủ hệ thống. Các lệnh khảo sát trong bài không có mục đích thay đổi trạng thái; riêng lệnh chạy vào WSL có thể **khởi động distro đang tắt**, vì vậy cũng cần cân nhắc môi trường thực.

## 1. Bài toán: “Windows có mạng” không có nghĩa WSL hoặc VM có mạng

### 1.1. Một máy có nhiều ngăn xếp mạng

~~~text
                           Windows host
 ┌────────────────────────────────────────────────────────────┐
 │  Browser / PowerShell                                      │
 │         │                                                  │
 │  Windows TCP/IP stack + routes + DNS Client + proxy policy │
 │         │                                                  │
 │   ┌─────┴────────┬───────────────┬────────────────────┐    │
 │   │ Ethernet/WiFi│ VPN adapter   │ vEthernet (switch) │    │
 │   └─────┬────────┴─────┬─────────┴──────────┬─────────┘    │
 │         │              │                    │              │
 │   Physical uplink   VPN tunnel         Hyper-V vSwitch    │
 └─────────┼──────────────┼────────────────────┼──────────────┘
           │              │                    │
      LAN/Internet   Corporate VPN     ┌───────┴──────────┐
                                      Hyper-V VM       WSL 2 VM
                                    (own TCP/IP)      (Linux TCP/IP)
                                                        │
                                                    Linux eth0/
                                                  mirrored interfaces
~~~

Sơ đồ là mô hình khái niệm, không phải khẳng định mọi WSL installation được nối vào cùng một switch. Topology thực phụ thuộc Windows/WSL version, networking mode và VPN/Hyper-V settings.

Tại một thời điểm, có thể tồn tại ba TCP connections **khác nhau**:

1. Windows browser: `192.0.2.47:51010 → 203.0.113.20:443`.
2. WSL 2 Linux process: `172.24.80.12:43020 → 203.0.113.20:443`, qua NAT host.
3. Hyper-V VM: `192.0.2.88:49152 → 203.0.113.20:443`, qua External vSwitch.

Ba quá trình có thể chia sẻ NIC vật lý nhưng có **địa chỉ nguồn, DNS, route, firewall, bộ đếm packet và mức quyền khác nhau**. Thành công của (1) không chứng minh (2) hoặc (3) có cùng chính sách hay end-to-end path.

### 1.2. Năm câu hỏi phải trả lời theo thứ tự

| Câu hỏi | Ví dụ câu trả lời | Công cụ phù hợp |
| --- | --- | --- |
| **Tiến trình chạy ở đâu?** | Windows process, WSL 2 distro, Hyper-V VM | Task/process info, `wsl.exe -l -v`, VM inventory. |
| **Network namespace/stack nào?** | Windows host, Linux WSL 2, guest VM | `Get-NetIPConfiguration` ở Windows, `ip addr` trong guest. |
| **DNS do ai phân giải?** | Windows DNS Client/NRPT, Linux resolver, HTTP proxy | `Resolve-DnsName`, `getent`, DNS logs. |
| **Địa chỉ nguồn/route/next hop?** | Ethernet, VPN, NAT VM gateway, mirrored interface | `Find-NetRoute`, `ip route get` và sockets. |
| **Packet gặp hạn chế ở đâu?** | Firewall Windows/Hyper-V, VPN policy, NAT, vSwitch, server | TCP test, counters, capture/log ở từng điểm. |

Ghi rõ **nguồn phát lệnh** bên cạnh kết quả. Một log “DNS trả `10.40.5.20`” mà không biết đó là từ Windows host hay WSL 2 có thể dẫn đến chẩn đoán sai.

## 2. Phân biệt tên gọi adapter, virtual switch và network namespace

### 2.1. Adapter vật lý Ethernet/Wi-Fi

Adapter vật lý gắn với NIC, driver và kết nối LAN. Nó có MAC/link state, có thể mang IP/gateway hoặc đóng vai trò uplink cho Hyper-V External switch. Một NIC `Up` không đảm bảo được chọn làm route đến đích; phải đối chiếu route/source thực.

### 2.2. VPN adapter/tunnel

VPN client có thể tạo virtual NIC kiểu tunnel/PPP/TUN, route IP tới nội bộ và resolver policy riêng. Đôi khi VPN không xuất hiện với tên `VPN` rõ ràng: tên phụ thuộc vendor/driver; một số giải pháp điều khiển routing/firewall/filtering mà không thể suy toàn bộ từ adapter list.

Một VPN kết nối thành công có thể **chỉ mang các prefix nội bộ** (split tunnel), hoặc route Internet qua tunnel (full tunnel), hoặc có proxy/zero-trust gateway theo ứng dụng. Đừng coi trạng thái `Connected` là bảo đảm flow đã đi qua VPN.

### 2.3. Hyper-V vSwitch và vEthernet

**Virtual switch** là thành phần chuyển mạch ảo. **vEthernet (...)** hiển thị trong Windows host là một **virtual network adapter** được kết nối với virtual switch, không đồng nghĩa với physical NIC. Một máy ảo có **VM network adapter** của riêng nó gắn vào switch.

Trong External switch cho phép host management access, IP của Windows host có thể nằm trên **vEthernet của external switch**, trong khi adapter Ethernet vật lý trở thành uplink bound với switch và không còn trực tiếp mang IP cấu hình như trước. Đây là cấu trúc có thể hợp lệ, **không phải tự động lỗi NIC mất IP**.

### 2.4. WSL 1 và WSL 2 khác nhau về mạng

- **WSL 1** dùng cơ chế tích hợp sâu hơn với network stack Windows; không có cùng mô hình VM ảo riêng như WSL 2 NAT truyền thống. Không giả định mọi lệnh `ip route`/interface trong WSL 1 thể hiện một VM NIC giống WSL 2.
- **WSL 2** chạy Linux kernel trong utility VM với network stack riêng. Ở chế độ **NAT**, Linux thường có IP riêng và default route đến một gateway phía Windows/HNS/NAT.
- **WSL 2 mirrored networking**, có trên các bản WSL/Windows hỗ trợ, cho phép phản chiếu một số interface/network capability từ Windows vào môi trường Linux, cải thiện một số trường hợp VPN/localhost/multicast/IPv6; **behavior và giới hạn vẫn phụ thuộc phiên bản/cấu hình và firewall**.

Không được lấy mô tả “WSL 2 luôn NAT qua `172.x.x.x`” làm chân lý, vì mạng mirrored và nhiều biến thể cấu hình có thể không đúng mô hình đó.

## 3. Một sơ đồ triển khai cần vẽ trước khi sửa lỗi

### 3.1. Ví dụ giả định: máy có VPN, Hyper-V và WSL

~~~text
                                  Corporate: 10.40.0.0/16
                                            ^
                                            |
                                      VPN adapter
                                   Windows host policy
                                            |
  Public API                               Windows app
  203.0.113.20:443                           |
         ^                                   |
         |                               Windows TCP/IP
         |                                   |
  Ethernet uplink <---- Hyper-V switch / host vEthernet
                            |               |
                      Hyper-V VM          WSL 2 NAT?
                      192.0.2.88        172.24.80.12?
                            |               |
                      guest route       Linux default route
                            |               |
                      guest DNS         Linux DNS resolver
~~~

Dấu hỏi rất quan trọng: WSL có thể ở NAT hoặc mirrored mode; VM có thể gắn Internal/Private switch, không phải external uplink; VPN policy có thể chặn forwarding/NAT của guest.

### 3.2. Bốn chiều cần tách biệt

1. **Windows → Internet/nội bộ qua VPN**: Windows route, DNS Client, VPN policy.
2. **WSL → Internet/nội bộ qua VPN**: Linux route/DNS, WSL networking mode, HNS/NAT/mirrored, Windows/VPN policy.
3. **Windows → server nghe trong WSL**: Windows loopback forwarding/mirrored hoặc địa chỉ WSL + host/guest firewall.
4. **Hyper-V VM ↔ LAN/host/Internet**: VM adapter, vSwitch type, guest IP/route/DNS, NAT/router/firewall.

Một phép `ping` trên Windows chỉ kiểm tra một phần mục (1); không đại diện mục (2)–(4).

## 4. Khảo sát Windows host: adapter, địa chỉ và route

### 4.1. Ghi mốc thời gian và tình trạng interface

PowerShell (đọc-only):

~~~powershell
Get-Date -Format o
Get-NetAdapter | Sort-Object ifIndex | Select-Object Name,InterfaceDescription,ifIndex,Status,LinkSpeed,MacAddress
Get-NetAdapter -IncludeHidden | Select-Object Name,InterfaceDescription,ifIndex,Status
~~~

Ví dụ đầu ra giả định:

~~~text
Name                   ifIndex   Status    LinkSpeed
Ethernet                   7     Up        1 Gbps
Wi-Fi                     14     Up        866 Mbps
VPN A                     28     Up        Virtual
vEthernet (LabExternal)    36     Up        Virtual
vEthernet (Default Switch) 42     Up        Virtual
vEthernet (WSL)            53     Up        Virtual (nếu hiện trong mode này)
~~~

Đừng coi tên `vEthernet (WSL)` là bắt buộc: adapter có thể ẩn, đặt tên khác hoặc không hiển thị theo cách đó ở mirrored mode/bản WSL mới. Tốc độ `LinkSpeed` của virtual NIC thường chỉ là giá trị công bố của driver, không phản ánh VPN/Internet bandwidth.

### 4.2. IP, prefix, gateway và DNS theo interface

~~~powershell
Get-NetIPConfiguration -All
Get-NetIPAddress | Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,IPAddress,PrefixLength,AddressState
Get-DnsClientServerAddress | Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,ServerAddresses
~~~

Tìm rõ:

- Interface nào mang IPv4, IPv6 link-local `fe80::`, global/ULA?
- VPN adapter có IP /32 hoặc prefix nào, các DNS server nào?
- Windows host IP trên Ethernet vật lý hay trên `vEthernet (ExternalSwitch)`?
- Default gateway `0.0.0.0/0`/`::/0` và DNS xuất hiện ở adapter nào?
- Adapter ảo internal/Default Switch có IP thuộc subnet riêng; **không tự là gateway Internet được route ra ngoài**.

Một IP `172.24.x.x` hoặc `192.168.x.x` trên vEthernet **chưa chứng minh** đó là WSL subnet, vì Hyper-V/ICS/containers cũng có thể tạo các prefix tương tự. Ghép bằng interface name, switch/VM mapping, guest IP và hiện trạng route.

### 4.3. Route và interface metric

~~~powershell
Get-NetRoute -AddressFamily IPv4 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric
Get-NetRoute -AddressFamily IPv6 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric
Get-NetIPInterface -AddressFamily IPv4 | Select-Object InterfaceAlias,InterfaceIndex,AutomaticMetric,InterfaceMetric,ConnectionState
route print -4
route print -6
~~~

**Longest-prefix match** chọn route cụ thể hơn trước; khi có các route cạnh tranh cùng prefix, metric và các điều kiện hiệu lực mới giúp quyết định. Ví dụ:

~~~text
Destination       NextHop          Interface
0.0.0.0/0         192.0.2.1        Ethernet
10.40.0.0/16      on-link/tunnel   VPN A
172.24.80.0/20    on-link          vEthernet (WSL)
~~~

- Đích `10.40.5.20` thường theo VPN vì `/16` cụ thể hơn default.
- Đích `203.0.113.20` thường theo default/uplink, trừ khi VPN policy khác.
- Đích `172.24.80.12` là mạng nội bộ virtual switch, có thể chỉ đi trên host–WSL link.

Route on-link tới WSL subnet không chứng minh WSL có Internet access. Cũng không dùng default route Windows để suy default route **bên trong WSL**; đó là hai route tables.

### 4.4. Xác minh lựa chọn source/interface cho IP đích

~~~powershell
Find-NetRoute -RemoteIPAddress 203.0.113.20
Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Detailed
~~~

Nếu hỗ trợ, kết quả chứa `InterfaceAlias`, `SourceAddress`, `RemoteAddress`, `TcpTestSucceeded`. Phân biệt:

- `Find-NetRoute`: Windows dự kiến chọn route/source cho IP trong context của lệnh.
- `Test-NetConnection -Port`: thử TCP connect trong context PowerShell, chưa kiểm tra TLS/HTTP.
- `Get-NetTCPConnection`: thấy TCP local/remote addresses của **process đang có socket**, hữu ích để đối chiếu với kết quả dự kiến.

Ứng dụng đi qua HTTP proxy, VPN per-app policy, WSL/VM hoặc container có thể chọn **đường khác** so với lệnh trên host.

### 4.5. Socket Windows thực

~~~powershell
Get-NetTCPConnection -State Established | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess,State
~~~

Nếu biết PID:

~~~powershell
Get-NetTCPConnection -OwningProcess 1234 | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State
~~~

`1234` là PID minh họa. Socket rất ngắn có thể biến mất trước khi chụp; không thấy socket không có nghĩa app chưa bao giờ kết nối. Nếu remote IP là **proxy**, phải kiểm tra thêm flow proxy → origin trên proxy, không lấy remote IP của browser làm origin.

## 5. Khảo sát Hyper-V: switch nào và guest có thực sự ra được mạng?

### 5.1. Ba loại Hyper-V virtual switch

| Loại switch | Kết nối guest với gì? | Khả năng ra LAN/Internet mặc định |
| --- | --- | --- |
| **External** | Một uplink NIC vật lý hoặc cơ chế switch external phù hợp | VM có thể tiếp cận LAN nếu guest IP/DHCP/ACL/VLAN/port security đúng; Internet cần gateway/DNS. |
| **Internal** | VM↔VM và host qua host vEthernet | **Không tự có** NAT/Internet. Cần routing/NAT được quản trị cấu hình nếu muốn ra ngoài. |
| **Private** | Các VM trên cùng private switch, không có host vEthernet thông thường | **Không tự có** host/LAN/Internet. |
| **Default Switch** | Switch do Windows/Hyper-V quản lý để cấp kết nối thuận tiện qua NAT/ICS/HNS | Hành vi/dải IP có thể thay; không nên coi như static production router. |

**Default Switch** là trường hợp switch được Windows quản lý, thường có tính năng NAT/ICS. Nó không có cùng chính sách/cách quản trị như một Internal switch do bạn tự tạo. `Get-NetNat` có thể không liệt kê đầy đủ NAT/Default Switch/WSL do HNS/ICS quản lý: **không thấy record ở đó không chứng minh không có NAT**.

### 5.2. Liệt kê switch và host adapter

Nếu máy có Hyper-V PowerShell module phù hợp và quyền đọc:

~~~powershell
Get-VMSwitch | Select-Object Name,SwitchType,NetAdapterInterfaceDescription
Get-VMNetworkAdapter -ManagementOS | Select-Object Name,SwitchName,MacAddress,Status
Get-NetAdapter | Where-Object Name -Like "vEthernet*" | Select-Object Name,ifIndex,Status
~~~

Dòng `Get-VMNetworkAdapter -ManagementOS` liệt kê adapter gắn ở **host management OS**, không phải toàn bộ VM adapters. Nếu cần một VM đã được cấp quyền:

~~~powershell
Get-VMNetworkAdapter -VMName "LabVM01" | Select-Object VMName,Name,SwitchName,MacAddress,Status
~~~

Tên VM phải là tên thực được phép quản trị. Một số Windows client không bật Hyper-V hoặc không có module `Get-VMSwitch`; trong trường hợp đó thiếu cmdlet **không chứng minh** máy không có WSL networking/HNS hay không có virtual NIC.

### 5.3. External switch có thể chuyển IP host sang vEthernet

Ví dụ trước khi tạo External switch:

~~~text
Physical Ethernet: 192.0.2.47/24, GW 192.0.2.1
~~~

Sau khi tạo External vSwitch có bật management OS sharing:

~~~text
Physical Ethernet: NIC uplink gắn vSwitch, có thể không còn host IP trực tiếp.
vEthernet (LabExternal): 192.0.2.47/24, GW 192.0.2.1
Hyper-V Guest A: 192.0.2.88/24, GW 192.0.2.1
~~~

Đây có thể là **thiết kế đúng**. Khi host mất Internet sau một thay đổi Hyper-V, kiểm tra IP/gateway trên vEthernet, binding/switch configuration, uplink link state, VLAN/802.1X/port security; không tự gán lại cùng IP cho cả physical NIC và vEthernet, vì có thể tạo IP conflict hoặc đường sai.

### 5.4. VM có MAC/IP/route riêng

Một Hyper-V guest bình thường có TCP/IP stack riêng. Việc host `Test-NetConnection` tới gateway thành công **không chứng minh** VM:

- Có địa chỉ IP/DHCP lease hợp lệ.
- Đang gắn đúng vSwitch.
- Có route mặc định và DNS.
- Có quyền egress theo port security/VLAN/Windows firewall/hypervisor.
- Được phép đi qua corporate VPN của host.

Khi chẩn đoán VM, cần đọc IP/route/DNS **bên trong guest**. Guest Windows dùng PowerShell; guest Linux dùng `ip -br addr`, `ip route`, `resolvectl` hoặc `getent`. Không lấy bảng route host thay bảng route VM.

### 5.5. NAT, ICS và HNS là lớp khác routing của guest

~~~text
Guest VM / WSL 2 NAT
   IP guest 172.24.80.12
        |
        | default route qua host-side gateway
        v
Windows HNS / NAT / ICS / firewall
        |
        | source có thể được dịch sang IP Windows uplink
        v
Ethernet / Wi-Fi / VPN policy
        |
      Remote
~~~

NAT có thể biến đổi source IP/source port. Nếu packet capture phía remote chỉ thấy IP host/uplink, không nên kết luận guest không phát packet. Cần correlate TCP tuple trước và sau NAT (timestamp, port mapping/log, flow content) trong phạm vi có thể đọc.

**Giới hạn:** Không giả định mọi Default Switch hay WSL 2 mirrored có đường NAT giống hệt sơ đồ. Phải xác nhận mode trước.

## 6. VPN: route cho Windows không tự trở thành quyền đi mạng của guest

### 6.1. Split tunnel và full tunnel

Ví dụ doanh nghiệp định tuyến:

~~~text
10.40.0.0/16  -> VPN A
0.0.0.0/0     -> Ethernet
~~~

Đây thường là **split tunnel**: nội bộ dùng VPN, public Internet theo uplink thường. Full tunnel có thể có default route qua VPN, hoặc cặp route `0.0.0.0/1` và `128.0.0.0/1` (cụ thể hơn `/0`), và các thiết kế khác. Với IPv6 cũng có thể có routes cụ thể/default khác.

**Không chỉ nhìn một `0.0.0.0/0` rồi nói traffic Internet chắc chắn không qua VPN.** Xem toàn bộ routes/metrics, IP family, policy và source của socket.

### 6.2. Tìm cấu hình VPN nhưng đừng giả định mọi vendor dùng cmdlet này

VPN Windows tích hợp thường có thể xem bằng:

~~~powershell
Get-VpnConnection
Get-VpnConnection -AllUserConnection
~~~

Những cmdlets này dành cho cấu hình VPN được Windows quản lý; các client doanh nghiệp của bên thứ ba có thể không xuất hiện hoặc không lộ toàn bộ policy tại đây. Sử dụng adapter, routes, client logs và dashboard quản trị của vendor theo quyền được cấp.

Một số VPN products cố tình chặn hoặc giới hạn **traffic được forward/NAT từ VM/WSL**, dù Windows host truy cập nội bộ được. Đây có thể là chính sách bảo mật có chủ đích, không phải bug cần bypass.

### 6.3. Windows DNS thành công nhưng WSL DNS thất bại

VPN có thể cấp DNS theo namespace doanh nghiệp qua NRPT/split DNS:

~~~text
Windows:
  intranet.corp.example.test -> DNS policy VPN -> 10.40.5.20

WSL 2 NAT:
  Linux resolver -> WSL-provided gateway/DNS proxy/tunneling
         | 
         +--> phụ thuộc WSL mode/dnsTunneling/Windows VPN policy
~~~

Một Linux process trong WSL 2 **không mặc định có cùng resolver path** như Windows PowerShell. Tuy vậy ở bản WSL hỗ trợ **DNS tunneling**, truy vấn Linux có thể được xử lý qua cơ chế Windows DNS phù hợp hơn với VPN/NRPT. Không kết luận DNS tunneling luôn bật, luôn tắt hoặc luôn sửa được mọi VPN.

### 6.4. Cách khoanh vùng VPN data path

Khi Windows host đi `10.40.5.20:443` thành công nhưng WSL 2 thất bại:

1. Windows: xác minh A/AAAA đúng, route nguồn qua VPN và TCP connect.
2. WSL: xác minh tên → IP **bên trong Linux**, default/specific route Linux và local source.
3. Phân biệt DNS failure và TCP failure bằng thử đến IP đã biết **mà không sửa resolver**.
4. Kiểm tra Windows HNS/NAT/mirrored, VPN client policy cho forwarded/guest traffic.
5. Xem host/guest/firewall logs ở đúng chiều và thời gian, phân biệt drop với timeout do server.
6. Nếu VPN policy từ chối guest forwarding, escalations tới owner để chọn mô hình chính thức; **không tắt policy hoặc nối bridge để bypass**.

### 6.5. VPN IP và source address có thể khác sau NAT

Trước NAT:

~~~text
WSL Linux source: 172.24.80.12:50122
Destination:      10.40.5.20:443
~~~

Sau NAT/policy, packet có thể hiển thị với source IP khác hoặc thậm chí không đi vào tunnel. Muốn biết, đọc guest TCP socket, host routing/NAT state khi hỗ trợ, VPN logs và packet capture trên chặng host/uplink. Không lấy địa chỉ của `ip addr` trong WSL làm IP mà backend doanh nghiệp nhất định sẽ thấy.

## 7. WSL 1, WSL 2 NAT và WSL 2 mirrored networking

### 7.1. Xác nhận phiên bản distro trước

Trên Windows PowerShell/CMD:

~~~powershell
wsl.exe --list --verbose
wsl.exe --status
wsl.exe --version
~~~

`wsl.exe --version`/`--status` và thông tin hiện ra phụ thuộc cách cài WSL và bản Windows; một số bản WSL cũ có thể không hỗ trợ mọi cờ. `wsl -l -v` cho biết distro và VERSION 1 hay 2, nhưng **không nhất thiết cho biết đầy đủ mode mạng** và chính sách DNS thực. Ghi Windows build, WSL version và distro version khi cần đối chiếu.

### 7.2. WSL 1 không có cùng VM NAT như WSL 2

Với WSL 1, networking được tích hợp với Windows theo mô hình khác WSL 2 VM. Không cố tìm một `vEthernet (WSL)` và NAT gateway riêng để giải thích mọi kết nối WSL 1. Tuy vậy app chạy bên WSL 1 và Windows vẫn có thể khác về resolver/configuration/process behavior; **đừng suy hai công cụ phân giải tên giống hệt chỉ vì cùng host**.

### 7.3. WSL 2 NAT truyền thống

~~~text
Linux process in WSL 2
        |
 Linux eth0: private address (ví dụ 172.24.80.12/20)
        |
 Linux default route -> virtual gateway (ví dụ 172.24.80.1)
        |
 Windows host HNS / NAT / filtering
        |
 Windows Ethernet / Wi-Fi / VPN
        |
 Destination
~~~

Những IP ví dụ chỉ minh họa, WSL subnet/gateway **có thể thay theo phiên chạy, reboot hoặc cấu hình**. WSL IP là địa chỉ bên trong môi trường Linux, không phải Windows host public IP.

Một lỗi thường gặp là hardcode IP WSL vào config trên Windows rồi sau restart IP thay đổi, gây connect timeout. Nếu Windows ↔ WSL localhost forwarding được hỗ trợ và bật, localhost có thể là cách phù hợp hơn cho dev; với service cần truy cập từ LAN vẫn phải xét bind address và firewall.

### 7.4. WSL 2 mirrored mode

Trên Windows/WSL versions hỗ trợ, mirrored networking có thể giúp:

- Tích hợp tốt hơn với adapter và đường VPN trong một số cấu hình.
- Kết nối localhost hai chiều thuận tiện hơn trong nhiều trường hợp.
- Hỗ trợ IPv6, multicast hoặc direct LAN connectivity tùy bản/mode.
- Giảm một số giới hạn của NAT networking cũ.

**Không có nghĩa** WSL mirrored được phép nhận traffic từ mọi thiết bị LAN hay bypass firewall. Windows Firewall/Hyper-V firewall và chính sách VPN vẫn có hiệu lực; không phải mọi port, protocol, loopback pattern đều có cùng behavior. Bản Windows/WSL, cấu hình network, firewall và ứng dụng quyết định kết quả thực.

Nếu bài thực hành cần so hai mode, chỉ thực hiện tại lab được duyệt với baseline và rollback. Việc đổi WSL networking mode thường liên quan cấu hình WSL và restart/shutdown WSL, có thể ngắt running workloads; **không coi là lệnh read-only để thử ngay trên máy người dùng**.

### 7.5. Đừng suy mode chỉ từ IP thuộc 172.x

Một Linux container, WSL 2 NAT hay VM ở Hyper-V có thể dùng địa chỉ private giống nhau. Để xác minh topology:

- Xác định bản WSL/mode từ cấu hình đã được phép kiểm tra và diagnostics của hệ.
- Xem `ip -br addr` và `ip route` bên trong **đúng distro**.
- Đối chiếu host-side adapter/vSwitch/HNS và Windows routing.
- Kiểm tra thực nghiệm có kiểm soát Windows→WSL, WSL→Windows, WSL→LAN cùng IP/port.
- Ghi firewall/policy cùng kết quả; chỉ tên NIC `eth0` hoặc prefix 172. không quyết định mode.

## 8. Công cụ Linux trong đúng WSL distro

### 8.1. Xác định đúng môi trường chạy lệnh

Trên Windows:

~~~powershell
wsl.exe --list --verbose
~~~

Nếu cần vào distro đã được cho phép, chạy từ terminal tương tác hoặc câu lệnh với tên distro thực; **việc gọi WSL có thể khởi động distro đang Stop**, vì thế người vận hành cần biết tác động này trước khi làm.

Ví dụ **bên trong shell Linux của đúng distro WSL 2**:

~~~bash
date --iso-8601=seconds
ip -br addr
ip -4 route
ip -6 route
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:40::20
ip neigh show
~~~

Ghi:

- Địa chỉ Linux trên interface nào, state up/down?
- Linux có default route/route cụ thể tới internal VPN subnet không?
- `ip route get` chọn source IP và interface nào?
- Gateway Linux có phải NAT gateway trong mô hình đang dùng?
- IPv6 có global/ULA address và default route không hay chỉ link-local?

Đọc route Linux không thay cho route Windows host; trong WSL NAT có **hai tầng chọn đường**, một lần trong Linux và một lần sau khi packet đi vào Windows routing/NAT/VPN.

### 8.2. DNS từ bên trong Linux

~~~bash
getent ahosts api.example.test
getent ahosts intranet.corp.example.test
cat /etc/resolv.conf
~~~

`getent` kiểm tra đường name service của ứng dụng dùng libc/NSS ở distro đó; một app khác có thể dùng DNS-over-HTTPS, runtime cache hoặc resolver riêng. `/etc/resolv.conf` có thể được WSL tự tạo, bởi distro/systemd-resolved hoặc cấu hình riêng; đọc nội dung **không nhất thiết cho biết upstream DNS vật lý hoặc NRPT policy** khi DNS tunneling/proxy có mặt.

Nếu distro dùng systemd-resolved và có command:

~~~bash
resolvectl status
resolvectl query intranet.corp.example.test
~~~

Không giả định mọi distro đã bật systemd-resolved. `nameserver` trỏ tới một IP private/gateway có thể hoàn toàn hợp lệ trong WSL DNS tunneling/NAT. **Không sửa ngay sang DNS public**: nó có thể làm mất split DNS doanh nghiệp.

### 8.3. Test kết nối ở đúng chặng

~~~bash
# Dùng endpoint được phép, cú pháp minh họa.
curl -4 -I --connect-timeout 4 --max-time 12 https://api.example.test/health
curl -6 -I --connect-timeout 4 --max-time 12 https://api.example.test/health
~~~

`-I` gửi HEAD; không phải service nào cũng hỗ trợ HEAD và một số backend route khác GET. Nếu nhận HTTP 405 thì vẫn có thể TCP/TLS/HTTP hoạt động; cần chọn method read-only được service cho phép. Đừng dùng `-k` để bỏ TLS verification. Đọc proxy environment trong đúng process/context: `http_proxy`, `https_proxy`, `no_proxy` có thể làm route ứng dụng khác `ip route get`.

Với TCP listener ở WSL:

~~~bash
ss -ltn
ss -tn
~~~

`ss -ltn` cho port/address đang listen trong Linux namespace; `ss -tn` cho TCP sockets. Một app listen `127.0.0.1:8080` chỉ bind loopback Linux, không đồng nghĩa mọi Windows host/LAN client tới WSL IP đều kết nối được.

## 9. DNS Windows, VPN NRPT và WSL cần kiểm tra riêng

### 9.1. DNS theo interface và namespace trên Windows

~~~powershell
Get-DnsClientServerAddress | Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,ServerAddresses
Get-DnsClientGlobalSetting
Resolve-DnsName -Name intranet.corp.example.test -Type A
Resolve-DnsName -Name intranet.corp.example.test -Type AAAA
Get-DnsClientNrptPolicy
~~~

`Get-DnsClientNrptPolicy`/các options phụ thuộc Windows version/module/policy. Nếu không được hỗ trợ, ghi giới hạn và dùng công cụ của VPN/IT được phép. `Resolve-DnsName -Server <IP>` chủ động ép hỏi server, **không chứng minh** Windows hoặc WSL đang dùng server đó trong hoạt động bình thường.

### 9.2. DNS bên trong WSL

~~~bash
getent ahosts intranet.corp.example.test
cat /etc/resolv.conf
~~~

Ba trường hợp có thể xảy ra:

1. **Windows và WSL đều resolve đúng** nhưng WSL TCP timeout: ưu tiên route/NAT/VPN/firewall, không sửa DNS.
2. **Windows resolve đúng, WSL trả NXDOMAIN/timeout**: ưu tiên DNS tunneling, Linux resolver config, NRPT/split DNS và proxy; chưa đủ kết luận DNS server doanh nghiệp hỏng.
3. **Cả Windows và WSL đều resolve sai**: kiểm tra record/policy, DNS service/server và thời điểm; có thể do hostname/suffix sai hoặc incident chung.

Kết quả từ `getent ahosts` có thể gồm IPv4/IPv6 và các dòng lặp tùy NSS; không coi đây là chính xác cùng sequence mà ứng dụng HTTP dùng. Luôn xác minh remote IP thực khi có logs/socket.

### 9.3. DNS tunneling không thay routing

Ngay cả nếu WSL 2 đã resolve `intranet.corp.example.test` thành `10.40.5.20` thông qua DNS tunneling, data TCP tới `10.40.5.20` vẫn cần route/forward/NAT và chính sách VPN phù hợp. DNS tunneling **không tự biến mọi flow guest thành host VPN traffic được phép**.

Một cặp đối chứng đúng:

~~~text
Windows Resolve-DnsName:   A 10.40.5.20 -> PASS
WSL getent ahosts:        A 10.40.5.20 -> PASS

Windows TCP to 10.40.5.20:443 -> PASS
WSL TCP to 10.40.5.20:443     -> TIMEOUT

Nhánh điều tra: route Linux -> Windows NAT/mirrored -> VPN policy
               -> firewall -> destination/return route.
Không còn ưu tiên sửa record A.
~~~

### 9.4. Proxy và DNS ở đâu?

Nếu WSL dùng proxy HTTP(S), Linux process có thể connect tới **proxy IP** và proxy resolve FQDN origin. Lúc đó:

- Linux `getent origin` có thể thất bại mà HTTP qua proxy vẫn hoạt động.
- Linux `ip route get originIP` không phải route của socket app, vì socket connect tới proxy.
- Proxy credentials/NO_PROXY rules có thể khác Windows.
- HTTP 502/504 có thể sinh từ proxy upstream, không phải NAT ở WSL.

Ghi proxy endpoint theo quyền cho phép, tránh đăng nhập lại hoặc copy password/token vào ticket. Không dùng `--noproxy '*'` để bypass proxy doanh nghiệp khi policy không cho phép; nếu phép thử direct được phê duyệt, phải ghi nó là **đối chứng khác path**, không đại diện app production.

## 10. Port listening, localhost và kết nối Windows ↔ WSL

### 10.1. “localhost” luôn cần hỏi: localhost của ai?

~~~text
Windows host:
  127.0.0.1:8080 -> Windows loopback listener / forwarding nếu có

WSL Linux:
  127.0.0.1:8080 -> Linux loopback listener của WSL distro/netns

Hyper-V Guest:
  127.0.0.1:8080 -> Guest's own loopback
~~~

Trong môi trường VM/network namespace tách biệt, `127.0.0.1` và `::1` là **địa chỉ loopback của đúng network stack**. Việc Windows có một cơ chế chuyển tiếp localhost cho WSL 2 không thay đổi nguyên tắc đó; nó chỉ khiến một số kết nối cụ thể được forward/định tuyến đặc biệt khi tính năng và điều kiện cho phép.

Với WSL 2 NAT truyền thống, Windows thường hỗ trợ truy cập nhiều Linux services qua `localhost` (khi tính năng tương ứng bật/được hỗ trợ); nhưng WSL→Windows qua `localhost` **không mặc định** giống chiều ngược trong NAT cũ. Ở mirrored mode có hỗ trợ, kết nối localhost hai chiều thường được cải thiện; một số ports/trường hợp có ngoại lệ, và firewall/port collisions vẫn có thể gây lỗi.

### 10.2. Linux listener bind address quyết định ai có thể kết nối

Ví dụ output giả định trong WSL:

~~~text
State   Local Address:Port
LISTEN  127.0.0.1:8080
LISTEN  0.0.0.0:9090
LISTEN  [::]:9443
~~~

- `127.0.0.1:8080`: app bind loopback **ở Linux**. Không thể tự suy máy LAN truy cập được qua WSL IP; có thể Windows localhost forwarding hoạt động tùy mode.
- `0.0.0.0:9090`: app nghe mọi IPv4 addresses trong Linux namespace, **không có nghĩa firewall/VPN/LAN cho phép từ ngoài**.
- `[::]:9443`: app listen IPv6; việc nhận IPv4-mapped connections phụ thuộc socket option/OS, không mặc định luôn dual-stack.
- Một listener có thể chỉ bind WSL eth0 IP, bị mất hiệu lực nếu WSL NAT IP đổi sau restart.

Lệnh đọc-only **trong WSL**:

~~~bash
ss -ltn
ss -tn
~~~

Nếu được cấp quyền và hỗ trợ, `ss -ltnp` có thể hiển thị process name/PID; người dùng thường không xem đầy đủ PID/process của dịch vụ không cùng quyền.

### 10.3. Windows đang nghe port nào?

Trên Windows host:

~~~powershell
Get-NetTCPConnection -State Listen | Select-Object LocalAddress,LocalPort,OwningProcess
~~~

Nếu port 8080 đã được Windows process chiếm, một yêu cầu từ Windows đến `localhost:8080` có thể vào **Windows listener** thay vì WSL service như kỳ vọng. Kiểm tra PID, local address IPv4/IPv6, proxy và firewall. Đừng kết luận localhost forwarding hỏng trước khi biết ứng dụng nào đang chiếm port.

### 10.4. Thử theo ba cấp độ, không nhảy cóc

Giả sử một API thử nghiệm trong WSL đã được owner cho phép trên port 8080.

**Cấp 1 — Bên trong WSL:**

~~~bash
curl -v --connect-timeout 3 --max-time 8 http://127.0.0.1:8080/health
~~~

Nếu fail ngay trên Linux loopback, ưu tiên app listener, process, protocol/port và Linux firewall; chưa cần sửa route Windows.

**Cấp 2 — Windows host tới WSL localhost/guest address:**

~~~powershell
curl.exe -v --connect-timeout 3 --max-time 8 "http://127.0.0.1:8080/health"
~~~

Trước khi test, xác minh không có Windows local service khác ở port ấy, và WSL mode có hỗ trợ forwarding/localhost expected. Trong NAT có thể thử WSL guest IP trên port thực khi được phép, nhưng IP của WSL có thể thay và firewall/bind address khác.

**Cấp 3 — Máy LAN khác tới service trong WSL:**

Kết nối LAN là **đường khác**, không mặc định hoạt động chỉ vì Windows localhost hoạt động. Xem WSL networking mode, IP mà LAN sẽ gọi, Windows/Hyper-V firewall, router/VPN policy và app binding. Trong NAT mode có thể cần một cơ chế publish/port-forward được vận hành phê duyệt; trong mirrored mode vẫn có thể cần explicit firewall policy. Không mở port/portproxy công khai chỉ để “cho chạy thử”.

### 10.5. Windows host service mà WSL muốn gọi

Ở WSL 2 NAT cũ, Linux có thể cần dùng host/gateway IP thích hợp của Windows thay vì `127.0.0.1`; một Windows process chỉ bind `127.0.0.1` có thể không reachable từ WSL guest IP. Mirrored mode có thể cho localhost access thuận tiện hơn nhưng không bảo đảm mọi port.

Cách chẩn đoán:

1. Windows: `Get-NetTCPConnection -State Listen` xem listen address.
2. WSL: `ip route` và `curl` tới **đúng địa chỉ host được phép**.
3. Xác minh không nhầm NAT gateway IP với DNS proxy address.
4. Kiểm tra Windows Firewall theo network profile và nguồn guest, Hyper-V firewall khi áp dụng.
5. Nếu Windows service chỉ nghe loopback, muốn cho guest truy cập cần thay app binding/forwarding theo thiết kế, **không tự tắt firewall**.

## 11. Firewall, HNS/NAT và security policy theo tầng

### 11.1. Một kết nối đi qua nhiều điểm kiểm soát

~~~text
WSL Linux app
  -> Linux sockets / nftables hoặc iptables
  -> WSL VM virtual NIC
  -> Hyper-V / HNS / NAT / virtual switch
  -> Windows host firewall / filtering platform
  -> VPN client policy / tunnel
  -> LAN / cloud security policy / server firewall
  -> server listener
~~~

Không nhất thiết mọi thành phần trên đều tồn tại riêng hoặc xử lý theo thứ tự đơn giản cho mọi mode; đây là checklist các điểm có thể chịu trách nhiệm. **Packet không được phép** ở một tầng thì không thể sửa bằng tăng DNS timeout ở tầng khác.

### 11.2. Xem Windows Firewall profiles, không tắt

~~~powershell
Get-NetFirewallProfile | Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction
~~~

Profile Public/Private/Domain có thể khác theo adapter và network identification. Đọc inbound/outbound rules có liên quan theo chương trình/port/profile khi có quyền; tránh `Get-NetFirewallRule` rồi dump toàn hệ thống vào ticket chứa policy nội bộ không cần thiết.

Một firewall rule dành cho Windows application chưa chắc áp dụng y hệt cho mọi WSL 2/Hyper-V VM flow. Nếu Windows có **Hyper-V firewall** trong OS/build hỗ trợ, có thể cần kiểm tra policy/rules ở scope VM tương ứng; bộ cmdlets và cách dùng phụ thuộc hệ. Đừng suy “Windows Firewall đã Allow TCP/8080” = “Guest ingress từ LAN chắc chắn được Allow”.

### 11.3. Hyper-V firewall (khi được hỗ trợ)

Trên hệ có NetSecurity/Hyper-V cmdlets thích hợp, đội quản trị có thể xem chính sách Hyper-V firewall cho VM/WSL. Ví dụ tên công cụ trong một số bản Windows:

~~~powershell
Get-Command Get-NetFirewallHyperVVMSetting -ErrorAction SilentlyContinue
Get-Command Get-NetFirewallHyperVRule -ErrorAction SilentlyContinue
~~~

Hai lệnh này **chỉ kiểm tra cmdlet có tồn tại**, không thay đổi rule. Khả năng dùng và schema thực khác theo Windows build; cần lấy tài liệu/cấu hình chuẩn nội bộ và quyền của team. Không tự thêm Hyper-V firewall exception hoặc tắt profile khi chưa xác minh direction, protocol/port và owner.

### 11.4. Linux firewall và server listener

Trong distro/VM Linux, các công cụ như `nft list ruleset` hoặc `iptables -S` có thể xem rules với quyền phù hợp; nhưng **không giả định** mọi distro dùng iptables hoặc có chính sách local firewall đặc biệt. Không flush firewall vì một TCP timeout. Đọc rule theo đúng input/output chain và network namespace.

Phải xác định listener đang bind:

~~~bash
ss -ltn
~~~

Nếu server không listen `0.0.0.0:8080` hay IP đích, một firewall allow rule không tạo được server. Nếu thấy `connection refused`, có thể do host không có listener hoặc firewall chủ động reject/RST; cần packet/log, không gọi mặc định “route hỏng”.

### 11.5. VPN corporate có thể chủ động không cho guest đi tunnel

VPN security agents có thể ngăn shared Internet connection, bridged VM traffic hoặc guest-originated NAT. Đây là chính sách cần được security/network team xác nhận. Không nên:

- Tắt VPN client/EDR/firewall để bypass.
- Bridge WSL/Hyper-V với NIC corporate ngoài policy.
- Thêm default routes/NAT tạm mà không có rollback.
- Cấu hình DNS public để né NRPT/split DNS nội bộ.
- Tạo listener công khai trên Windows hoặc mở TCP port 8080 cho toàn LAN.

Phải báo rõ **policy hạn chế có chủ đích** khác **lỗi cấu hình vận hành**.

## 12. Ma trận thử nghiệm host–WSL–VM–VPN

### 12.1. Đặt tên phép thử trước khi chạy

Giả sử endpoint đã được phép:

- Public HTTPS: `api.example.test:443`.
- Nội bộ VPN: `intranet.corp.example.test:443`, IP kỳ vọng `10.40.5.20`.
- Linux service test trong WSL: `127.0.0.1:8080` bên trong Linux, không mở public.
- Hyper-V VM lab: `192.0.2.88:443` trên External switch được phê duyệt.

Không bắt buộc thực hiện tất cả: chọn nhóm tối thiểu giúp loại trừ giả thuyết.

| Nguồn → đích | Cần xác minh | Kết luận nếu FAIL |
| --- | --- | --- |
| Windows → public FQDN | Windows DNS, route, proxy, TCP/TLS | Chưa thể quy lỗi WSL. |
| Windows → internal VPN IP | VPN route/data path và policy từ host | Nếu FAIL, ưu tiên chính VPN/Windows route. |
| WSL → public FQDN | WSL DNS, mode, Linux route, NAT/mirrored | Nếu Windows PASS mà WSL FAIL, nghi khác biệt guest path. |
| WSL → internal VPN IP | WSL route, Windows forwarding, VPN policy | Nếu Windows PASS/WSL FAIL, không tự sửa public DNS. |
| WSL → Windows host service | Bind, NAT gateway/localhost mode, firewall | Không giống Windows→WSL. |
| Windows → WSL service | WSL listener, localhost forwarding/mirrored, port collision | LAN access vẫn có thể FAIL. |
| LAN peer → WSL service | Exposure/listener/firewall/virtualization/policy | Windows localhost PASS không chứng minh LAN PASS. |
| Hyper-V VM → LAN/Internet | VM guest IP/route, switch type, uplink/VLAN/policy | Host network PASS chưa đủ. |
| Hyper-V VM → VPN internal | Guest forwarding/NAT/bridging và VPN policy | Có thể bị chặn theo thiết kế. |

### 12.2. Mỗi phép thử phải giữ nguyên thông số

Ghi:

- Nguồn là host, WSL distro nào hay VM nào.
- FQDN và remote IP thực; A/AAAA nếu dual-stack.
- TCP hay UDP, port, phương thức HTTP, SNI/hostname, proxy.
- Interface/source IP, gateway/route, mode NAT/mirrored/External/Internal.
- Thời điểm ISO 8601 và clock offset giữa Windows/Linux.
- Kết quả: DNS NXDOMAIN/timeout, TCP refused/timeout, TLS alert, HTTP status/gRPC status.
- Logs/capture liên quan và giới hạn dữ liệu.

Tránh một bảng chỉ có “Windows OK / WSL Fail” mà không nói **OK là ping, DNS hay HTTPS**. Những phép thử khác nhau không thể so trực tiếp.

### 12.3. Hai cấp kiểm thử giúp cô lập DNS khỏi data path

Ví dụ trên WSL:

~~~text
A. getent ahosts intranet.corp.example.test
B. curl tới FQDN qua proxy/cấu hình thực của app
C. TCP đến 10.40.5.20:443 với path direct được duyệt
~~~

- A fail, C pass: khả năng lỗi DNS/name policy, song phải xác minh C thật cùng service/network.
- A pass, C fail: ưu tiên routing/NAT/VPN/firewall/TCP.
- A pass, C pass, B fail: có thể lỗi proxy/TLS/SNI/HTTP/authorization; đừng mặc định DNS.
- Windows A/B/C pass còn WSL A/B/C fail: khác biệt network stack/virtualization là đối tượng điều tra, **không chứng minh lỗi HNS** nếu chưa đọc hop.

### 12.4. Sự bất đối xứng hai chiều

Windows→WSL localhost PASS, WSL→Windows localhost FAIL trong WSL 2 NAT có thể là khác biệt mode/forwarding bình thường; nó không đồng nghĩa package loss. Hyper-V VM→Windows host PASS nhưng Windows→VM port bị refused có thể do **guest listener chỉ bind loopback** hoặc guest firewall; không mặc định switch sai.

## 13. Đo HTTPS, IPv4/IPv6 và lỗi tầng ứng dụng

### 13.1. Windows dùng curl.exe, không nhầm alias PowerShell

~~~powershell
curl.exe --version
curl.exe -4 --connect-timeout 4 --max-time 12 -sS -o NUL -w "remote=%{remote_ip} http=%{http_code} total=%{time_total}\n" "https://api.example.test/health"
curl.exe -6 --connect-timeout 4 --max-time 12 -sS -o NUL -w "remote=%{remote_ip} http=%{http_code} total=%{time_total}\n" "https://api.example.test/health"
~~~

Trong Windows PowerShell cũ, `curl` có thể là alias `Invoke-WebRequest`. Dùng `curl.exe` khi minh họa tham số libcurl. `-o NUL` không lưu body vào file; vẫn gửi request và sử dụng network/service. Chọn GET/health read-only được phép, không benchmark bằng POST/DELETE trên hệ thật.

`http=000` nghĩa không có HTTP response hợp lệ được nhận trong phép thử, không phải server trả mã HTTP 000. `-4`/`-6` phân biệt IP families; việc một hướng FAIL không tự nói DNS A/AAAA sai: còn route, listener, firewall, NAT/mirrored IPv6 support và TLS.

### 13.2. Linux WSL dùng curl của distro

~~~bash
curl -4 -v --connect-timeout 4 --max-time 12 https://api.example.test/health
curl -6 -v --connect-timeout 4 --max-time 12 https://api.example.test/health
~~~

`curl -v` có thể hiển thị nhiều thông tin kỹ thuật, cần cẩn trọng token, authorization headers, URLs chứa secrets khi lưu log. Không chia sẻ trace đầy đủ trong ticket công khai. Curl Linux và curl.exe Windows có thể có khác biệt SSL backend, proxy environment, DNS resolution, CA trust và cache; một kết quả khác nhau chưa chắc do route.

### 13.3. Ghim IP đích nhưng giữ hostname/TLS verification

Để đối chứng một IP backend khi được phép, Windows curl:

~~~powershell
curl.exe --noproxy "*" --resolve "api.example.test:443:203.0.113.20" --connect-timeout 4 --max-time 12 -sS -o NUL "https://api.example.test/health"
~~~

Linux curl trong WSL:

~~~bash
curl --noproxy '*' --resolve 'api.example.test:443:203.0.113.20' --connect-timeout 4 --max-time 12 -sS -o /dev/null 'https://api.example.test/health'
~~~

`--resolve` chọn IP thay DNS cho host/port **trong phép thử**, nhưng URL vẫn là FQDN, duy trì SNI/hostname verification bình thường. `--noproxy` buộc direct path; **không làm nếu policy yêu cầu proxy**. Kết quả PASS bằng cách ghim IP **không chứng minh DNS bình thường**; kết quả PASS khi bỏ proxy không chứng minh proxy production khỏe.

### 13.4. Vì sao TCP connect PASS vẫn có HTTPS FAIL?

- TCP SYN/SYN-ACK/ACK hoàn tất nhưng TLS hostname/certificate chain sai.
- Proxy hoặc gateway trả 403/407/502/503/504 do policy/upstream, không phải thiếu route.
- Hostname resolve IP đúng nhưng HTTP virtual host khác.
- Ứng dụng đòi mTLS, token hoặc identity, curl không có.
- gRPC dùng HTTP/2 và trailers `grpc-status`, không chỉ HTTP status.
- Truy cập WSL service bằng HTTP plain vào cổng HTTPS hoặc ngược lại.

Ghi **lớp thất bại chính xác** để tránh “sửa mạng” cho lỗi app/TLS.

## 14. Thu packet và log đúng điểm khi cần escalations

### 14.1. Tại sao capture Windows host thôi vẫn chưa đủ?

~~~text
WSL TCP segment (Linux stack)
  C1: Linux eth0 / mirrored interface
      |
  C2: Windows virtual NIC / HNS NAT / virtual switch
      |
  C3: Windows uplink / VPN virtual interface
      |
  C4: Enterprise VPN gateway or backend
~~~

Cùng một logical request có thể có nhiều **source IP/port khác nhau trước–sau NAT**. Trong WSL NAT, capture C1 thấy `172.24.80.12` còn C3 có thể thấy source host/tunnel IP. Với mirrored mode, mapping và điểm nhìn khác. Không tìm IP guest nguyên trạng ở remote rồi kết luận không có packet nếu NAT dự kiến đổi source.

### 14.2. Chọn capture filter và hướng

Khi đã có quyền, ở Linux guest:

~~~bash
# BPF ví dụ: đúng destination và TCP/443, chỉ khi có phép capture được duyệt.
sudo tcpdump -i eth0 -nn -s 256 -c 100 'host 203.0.113.20 and tcp port 443'
~~~

Lệnh có thể không áp dụng nếu `eth0` không phải interface của WSL mode đó; phải dùng `ip -br addr` chọn interface thực. Chạy `sudo` yêu cầu quyền và có thể thu dữ liệu nhạy cảm; đừng chạy trên máy người dùng khi policy không cho phép.

Ở Windows có thể dùng Wireshark, pktmon/ETW hoặc sensor được tổ chức hỗ trợ; công cụ/cú pháp thay đổi theo Windows build và drivers. **Không tự cài driver/cấp admin**, không giả định capture ở vEthernet thể hiện đầy đủ packets đã qua VPN/physical NIC. Ghi interface, filter, timestamp, packet drop stats và điểm đo.

### 14.3. Cách đối chiếu nếu WSL TCP timeout

Giả sử guest gửi SYN tới `10.40.5.20:443`:

| Quan sát | Có thể suy | Cần làm rõ |
| --- | --- | --- |
| Guest C1 không có SYN, app báo timeout | App chưa thực gửi TCP trên interface đang nghe, hoặc capture sai | DNS/proxy, guest route/source/interface và capture filter. |
| Guest C1 có SYN, Windows uplink/VPN C3 không thấy | HNS/NAT/VPN policy hoặc capture point bị thiếu | Capture/filter/clock/route/counters trung gian. |
| C3 có SYN, gateway/backend C4 không thấy | Packet có thể mất/chặn giữa C3–C4 | VPN/security gateway logs, return path và capture completeness. |
| Backend nhận SYN nhưng không trả SYN-ACK | Listener, firewall, backlog hoặc policy backend | Server socket/process logs, local firewall. |
| SYN-ACK có tại C4 nhưng không về guest C1 | Return route/NAT/state/firewall hoặc capture thiếu | NAT mapping, host/VPN/guest counters. |
| TCP PASS nhưng TLS/HTTP FAIL | Đã qua một phần L3/L4; chuyển L5–L7 | Certificate/SNI, proxy upstream, request ID. |

Không xem “không thấy packet tại C3” là bằng chứng đủ rằng HNS đã drop: có thể capture sai NIC, packet encapsulated, policy chuyển đường, mirror/drop hoặc flow thực qua proxy khác.

### 14.4. Timestamps và metadata

Windows và WSL guest có thể có độ lệch clock/timestamp quan sát; ghi UTC/offset và request thời gian. Hai file PCAP có packet seq khác nhau hoặc TCP sequence base relative khác do proxy/flow/WSL namespace; phải xác minh **same connection**, source/destination before/after NAT, TCP seq raw và thời điểm.

### 14.5. Logs Windows, WSL, VPN và Hyper-V

Nguồn chứng cứ tùy build/vender:

- Windows Event Viewer về network profile, DNS Client, Hyper-V, HNS/Host Networking Service khi có, Windows Firewall.
- VPN client connection/route/policy logs.
- Hyper-V VM NIC/vSwitch status và guest system logs.
- WSL distro app logs, resolver diagnostics, TCP socket state.
- Gateway/firewall/backend access/error logs theo request/trace ID.

Không coi sự thiếu một log source là bằng chứng “không có lỗi”; event channel có thể không được bật hoặc retention thấp. Không xóa/restart HNS/VPN/WSL để cố thu log khi chưa bảo toàn trạng thái.

## 15. Quy trình khoanh vùng 12 bước

### Bước 1 — Mô tả lỗi từ đúng tiến trình

Ghi “Windows PowerShell truy cập `intranet.corp.example.test` được, nhưng process Linux trong WSL 2 NAT timeout TCP/443” thay vì “VPN mất mạng”. Ghi version, distro/VM, tài khoản và network context.

### Bước 2 — Định nghĩa flow/đích và thời điểm

FQDN, A/AAAA/địa chỉ đích, TCP/UDP, port, source host, thời gian ISO 8601 có timezone và HTTP/TLS/gRPC error. Không so hai IP/CDN khác nhau như cùng flow.

### Bước 3 — Xác minh WSL version và topology Hyper-V

`wsl.exe -l -v`, `wsl.exe --status`, switch/VM inventory nếu có. Ghi NAT hay mirrored theo chứng cứ/cấu hình phù hợp; không đoán từ tên `eth0`.

### Bước 4 — Windows host baseline

`Get-NetAdapter`, `Get-NetIPConfiguration -All`, `Get-NetRoute`, `Get-DnsClientServerAddress`, `Find-NetRoute`, `Test-NetConnection`. Ghi VPN connected state/policy và proxy.

### Bước 5 — WSL guest baseline

Trong đúng distro đang chạy, `ip -br addr`, `ip route`, `ip route get`, `getent ahosts`, `ss` và resolver state. Nếu distro chưa chạy, chỉ khởi động theo phê duyệt của user/owner.

### Bước 6 — Hyper-V guest baseline khi liên quan

Xác minh switch type, VM NIC attachment, guest IP/gateway/DNS, link/VLAN/port security. Một Default/Internal/Private switch không tự cho VM Internet như External.

### Bước 7 — So DNS ở hai môi trường

Nếu Windows A đúng nhưng WSL NXDOMAIN, điều tra Windows DNS Client/NRPT, WSL DNS tunneling/resolv.conf, proxy và suffix. Nếu DNS đều đúng nhưng TCP fail, chuyển sang data path.

### Bước 8 — So route/source trước và sau virtualization

Windows `Find-NetRoute`, Linux `ip route get`, VM guest route và mapping NAT. Longest prefix + metric là route choice theo từng stack; không suy chúng tự đồng bộ.

### Bước 9 — Thử TCP/HTTPS đúng port

Windows `Test-NetConnection -Port` hoặc `curl.exe`; WSL `curl` tới service read-only. Giữ hostname/SNI và proxy policy đúng app; TCP PASS không bảo đảm HTTP 200.

### Bước 10 — Xem listener và firewall ở từng tầng

`Get-NetTCPConnection -State Listen`, `ss -ltn`, Windows/Hyper-V firewall khi được hỗ trợ, VPN policy và server ACL. Tách inbound và outbound, Windows↔WSL, guest→WAN và LAN→guest.

### Bước 11 — Đối chiếu packet/log đa điểm nếu còn bất định

Capture có giới hạn tại đúng interface, source IP trước/sau NAT, SYN/ACK/ICMP, DNS query/response và dropped-packet stats. Ghép app/VPN/firewall logs cùng timestamp; không quy một điểm drop từ một PCAP một phía.

### Bước 12 — Kết luận có điều kiện và chỉ thay đổi sau approval

Tách **observed, hypothesis, not proven**, chỉ ra stage lỗi, owner, expected result, phép kiểm chứng, rollback. Không reset network, đổi VPN/WSL networking mode, xóa NAT hay disable firewall chỉ để tìm một kết quả “có mạng” tức thời.

## 16. Tình huống thực tế: Windows host PASS, WSL 2 FAIL DNS nội bộ

**Bối cảnh giả định:** VPN A đã kết nối. Windows PowerShell resolve `intranet.corp.example.test` thành `10.40.5.20`; bên trong WSL 2 NAT, `getent ahosts` trả lỗi không phân giải. Public FQDN vẫn hoạt động trong WSL.

**Câu hỏi:** Có chứng minh DNS server doanh nghiệp hỏng không? **Không.**

**Quy trình khoanh vùng:**

1. Trên Windows, ghi `Get-DnsClientServerAddress`, `Resolve-DnsName`, `Get-DnsClientNrptPolicy` nếu hỗ trợ và timestamp.
2. Trong đúng WSL distro, xem `cat /etc/resolv.conf`, `getent ahosts`, resolver service/DoH/proxy settings nếu có.
3. Xác minh WSL 2 đang NAT hay mirrored và DNS tunneling có được hỗ trợ/đang sử dụng theo bằng chứng.
4. Phân biệt tên `intranet` ngắn với FQDN đầy đủ; xem search suffix và NRPT namespace.
5. So một DNS query vào service được phép theo hai context, không đưa mật khẩu VPN vào logs.
6. Kiểm tra chính sách tổ chức có yêu cầu DNS nội bộ phải đi qua Windows DNS Client/VPN hay không.

**Kết luận có điều kiện:** khác biệt Windows DNS policy so với Linux resolver path là ứng viên mạnh; chưa chứng minh một DNS server hỏng. **Không tự đặt `nameserver 8.8.8.8`** trong WSL để “sửa” internal DNS; thường làm tên nội bộ tệ hơn.

## 17. Tình huống: Windows và WSL đều resolve đúng, chỉ WSL TCP timeout

**Bối cảnh:** cả Windows `Resolve-DnsName` và WSL `getent` trả `10.40.5.20`. Windows TCP connect tới port 443 thành công; WSL TCP connect timeout.

~~~text
Windows:
  DNS A = 10.40.5.20        PASS
  TCP 10.40.5.20:443       PASS

WSL 2:
  DNS A = 10.40.5.20        PASS
  TCP 10.40.5.20:443       TIMEOUT
~~~

**Bước điều tra:**

- WSL `ip route get 10.40.5.20` cho interface/source/next hop nào?
- Trong NAT mode, packet đi tới Windows host NAT hay bị chặn/không được forward?
- VPN client cho phép forwarded/VM-originated traffic đi tunnel không?
- Có proxy environment của WSL/app làm đổi remote IP không?
- Windows host/Hyper-V firewall hoặc VPN gateway có log drop chính xác tuple/time?
- Nếu capture được phép, SYN có ở guest nhưng không tới virtual/uplink/VPN point nào?

**Kết luận:** ưu tiên kiểm tra **data path NAT/virtualization/VPN policy**. Không còn lý do mặc định đổi DNS vì cả hai resolve đúng. Nếu VPN cấm guest traffic theo thiết kế, cần mô hình hỗ trợ chính thức của team security, không bypass.

## 18. Tình huống: tạo External vSwitch rồi host “mất IP Ethernet”

**Bối cảnh:** kỹ sư tạo External switch `LabExternal` và cho Windows management OS chia sẻ uplink. Trước đó physical Ethernet mang `192.0.2.47/24`; sau đó IP xuất hiện trên `vEthernet (LabExternal)`.

**Điều tra:**

1. `Get-VMSwitch` xác nhận External và uplink description.
2. `Get-VMNetworkAdapter -ManagementOS` cho host adapter gắn switch.
3. `Get-NetIPConfiguration -All` cho host IP/gateway thực trên vEthernet.
4. `Get-NetRoute` và `Find-NetRoute` cho thấy interface nào được chọn tới đích.
5. Nếu host vẫn có TCP/HTTPS bình thường, việc physical Ethernet không mang host IP **không tự là lỗi**.

**Kết luận:** có thể là topology External switch chuẩn. Nếu mất mạng thật, xem uplink binding, VLAN, MAC/802.1X/port security, IP/DHCP và gateway trên vEthernet. Không gán cùng một IPv4 static vào cả physical NIC và vEthernet theo phỏng đoán.

## 19. Tình huống: Hyper-V VM gắn Private Switch nhưng không ra Internet

**Bối cảnh:** một Hyper-V VM được gắn vào `LabPrivate` và có IPv4 guest `172.20.5.10/24`. Host Windows truy cập Internet, nhưng guest không.

**Phân tích:**

- Private switch kết nối các VMs trên cùng switch, **không tự có host vEthernet hoặc uplink LAN**.
- Guest có thể giao tiếp với guest khác cùng switch (nếu L3/firewall phù hợp) nhưng không có default route ra Internet theo thiết kế.
- Việc host có Ethernet/VPN không tự cấp NAT cho Private switch.
- Cần kiểm tra guest route và switch type, rồi đối chiếu với yêu cầu mạng lab.

**Kết luận:** nếu bài lab muốn isolated network thì hành vi hiện tại **đúng thiết kế**. Nếu yêu cầu Internet, đội hạ tầng phải thiết kế uplink/NAT/routing với approval; không tự bridge Private switch vào corporate NIC.

## 20. Tình huống: Default Switch NAT có IP khác sau restart

**Bối cảnh:** VM lab gắn Hyper-V Default Switch. Script dùng cứng IP guest `172.28.30.12`; sau reboot network managed switch cấp địa chỉ khác, và script kết nối timeout.

**Bước xác minh:**

1. `Get-VMSwitch` xác nhận VM gắn `Default Switch`.
2. Đọc guest IP/route/DHCP thực **sau restart**.
3. Kiểm tra DNS/hostname/endpoint discovery được thiết kế, không đoán prefix của Default Switch từ lần trước.
4. Xem host `Get-NetIPConfiguration` tại vEthernet liên quan, HNS/ICS diagnostics nếu có; không mặc định `Get-NetNat` thể hiện mọi mapping.
5. Sửa test harness/đường kết nối ở môi trường lab dựa trên discovery hoặc endpoint được quản lý.

**Kết luận:** hardcode IP của switch/NAT được Windows quản lý có thể làm lỗi sau khi topology thay đổi. Không cố đóng băng IP Default Switch bằng thao tác xóa/tạo HNS thủ công khi chưa biết tác động.

## 21. Tình huống: API trong WSL chạy nhưng Windows localhost bị từ chối

**Bối cảnh:** trong WSL, `curl http://127.0.0.1:8080/health` PASS; trên Windows, `curl.exe http://127.0.0.1:8080/health` FAIL.

**Các giả thuyết cần tách:**

- WSL 2 NAT localhost forwarding không bật/không áp dụng với phiên bản/cấu hình hiện hành.
- App Linux chỉ bind loopback và đường gọi Windows→WSL không hỗ trợ case đó như kỳ vọng.
- Windows đã có process khác chiếm port 8080 hoặc security software chặn.
- Linux service đã restart giữa hai phép thử.
- Test Windows đi proxy hoặc tới IPv6 `::1` trong khi WSL listener chỉ IPv4, hay ngược lại.

**Quy trình:**

1. WSL `ss -ltn` xem listener address/port.
2. Windows `Get-NetTCPConnection -State Listen` kiểm tra port ownership.
3. Ghi WSL mode NAT/mirrored, status và Windows build.
4. Test từ WSL loopback và Windows loopback với **cùng method/URL** và thời gian gần nhau.
5. Nếu dùng WSL IP trực tiếp trong NAT, ghi IP mới và firewall/bind scope; không hardcode.
6. Nếu thay cấu hình forwarding/bind, cần owner, quyền và rollback.

**Kết luận:** thành công từ Linux loopback chỉ chứng minh listener **trong Linux**; đường Windows→WSL là phép thử khác. Không mở mọi inbound firewall ports để giải quyết một port development cụ thể.

## 22. Tình huống: Windows gọi WSL localhost PASS, máy LAN khác FAIL

**Bối cảnh:** developer mở API trong WSL và Windows truy cập `http://localhost:8080` tốt. Một điện thoại trong cùng Wi-Fi không thể gọi `http://<Windows-LAN-IP>:8080`.

**Phân tích:**

- Localhost forwarding có thể chỉ dành cho **Windows host loopback**, không publish service ra LAN.
- Linux app có thể chỉ bind loopback.
- Với NAT, có thể không có port forwarding từ Windows LAN tới guest.
- Với mirrored, cần kiểm tra inbound route/exposure và Windows/Hyper-V firewall; mirrored không tự công khai mọi port.
- Wi-Fi client isolation, profile Public/Private và host firewall cũng có thể chặn LAN inbound.

**Kết luận:** host-local success không chứng minh LAN reachability. Nếu mục tiêu chỉ phát triển local, không nên mở LAN access. Nếu nhu cầu phục vụ LAN được phê duyệt, thiết kế inbound rules, binding và exposure theo nguyên tắc tối thiểu.

## 23. Tình huống: WSL gọi Windows localhost thất bại trong NAT mode

**Bối cảnh:** Windows có HTTP server development chạy tại `127.0.0.1:9000`. Windows curl PASS, WSL 2 NAT `curl http://127.0.0.1:9000` FAIL.

**Giải thích:** loopback Linux khác loopback Windows. WSL 2 NAT truyền thống thường không tự chuyển Linux localhost đến Windows listener cùng port. Có thể cần địa chỉ host-side gateway/host address thích hợp **nếu Windows server bind interface đó**, hoặc một cơ chế forwarding được quản lý.

**Cần phân biệt:**

- Windows process chỉ bind `127.0.0.1` hay cả host virtual NIC?
- Linux route tới host-side IP và Windows Firewall có cho phép nguồn đó không?
- WSL đang NAT hay mirrored? Mirrored có thể hỗ trợ localhost hai chiều ở những bản tương thích nhưng có ngoại lệ.
- Có port collision, proxy hoặc security agent can thiệp không?

**Kết luận:** đây có thể là khác biệt loopback semantics bình thường. Nếu cần chia sẻ service, chọn phương án được developer/security team phê duyệt; không đổi binding sang `0.0.0.0` ngoài ý muốn vì sẽ mở thêm bề mặt tấn công.

## 24. Tình huống: Mirrored WSL có IPv6 nhưng inbound bị chặn

**Bối cảnh:** WSL 2 mirrored báo IPv6 GUA/ULA và `ip -6 route` có default, truy cập outbound HTTPS/IPv6 hoạt động. Một máy LAN muốn connect vào WSL service TCP/9443 nhưng timeout.

**Điều tra:**

1. WSL `ss -ltn` xác minh service thực listen IPv6 address/port; `[::]` không bảo đảm IPv4.
2. Xác định IPv6 address của guest có khả năng được LAN route đến không, không dùng link-local mà thiếu scope.
3. Windows/Hyper-V firewall policy hỗ trợ mirrored ingress ở bản build đó thế nào?
4. Firewall Linux, ACL mạng và server authentication.
5. Capture được phép tại guest/host để biết SYN có tới không.
6. Nếu test bằng FQDN, AAAA và TLS SNI/SAN có khớp service không?

**Kết luận:** outbound IPv6 PASS không đồng nghĩa inbound từ LAN được Allow. Không tắt Hyper-V firewall toàn diện để chứng minh một cổng; dùng rule tối thiểu sau khi có owner/approval.

## 25. Tình huống: VPN đang kiểm soát traffic của VM/WSL có chủ đích

**Bối cảnh:** Windows host dùng VPN A truy cập nội bộ PASS, WSL 2 và Hyper-V VM đều timeout đến cùng subnet nội bộ; Internet public trong VM vẫn hoạt động.

**Đối chứng cần có:**

- Windows host route qua VPN và internal TCP PASS.
- Guest DNS A trả đúng, route guest tới NAT/uplink tồn tại, nhưng không thấy SYN vào corporate tunnel ở điểm đo cho phép.
- VPN client/endpoint security logs ghi policy từ chối traffic forwarded/virtual NIC hoặc không hỗ trợ split guest.
- Guest Linux/VM local firewall và adapter functioning được kiểm tra.

**Kết luận:** nếu policy chủ động cấm guest forwarding, đây là ràng buộc bảo mật chứ không phải cấu hình DNS sai. Escalate để dùng phương thức VPN/proxy chính thức cho developer/VM, không nối bridge hay tạo route vượt policy.

## 26. Bảng quyết định khoanh vùng

| Bằng chứng | Nguyên nhân nên ưu tiên | Không nên kết luận |
| --- | --- | --- |
| Windows public TCP PASS, WSL public DNS FAIL | WSL resolver/DNS tunneling/proxy | Physical NIC chắc chắn lỗi. |
| Windows corporate DNS PASS, WSL corporate NXDOMAIN | Split DNS/NRPT, WSL resolver path | Corporate DNS server đang down. |
| Cả hai resolve đúng IP, chỉ WSL TCP timeout | Guest route, HNS/NAT/mirrored, VPN/firewall | Record DNS bị sai. |
| Windows route `/16` qua VPN, guest chỉ có default virtual gateway | Hai tầng routing và forwarded traffic policy | WSL tự dùng mọi route Windows. |
| Host IP chuyển sang `vEthernet (External)` | External vSwitch host management path | Physical NIC mất IP là sự cố chắc chắn. |
| VM dùng Private Switch, không ra LAN | Switch isolation theo thiết kế | Windows Internet lỗi. |
| Default Switch IP guest đổi sau restart | Dynamic managed NAT/DHCP | Mọi VM phải giữ nguyên `172.x`. |
| WSL loopback PASS, Windows loopback FAIL | Localhost forwarding/port collision/bind | Linux server chưa chạy. |
| Windows localhost tới WSL PASS, LAN→WSL FAIL | Inbound exposure/firewall/publish policy | WSL NAT không thể chạy HTTP. |
| WSL→Windows 127.0.0.1 FAIL ở NAT | Loopback khác network stack | VPN đã mất kết nối. |
| Mirrored outbound PASS, inbound LAN FAIL | Guest listener, Windows/Hyper-V firewall, ACL | Mirrored networking hỏng toàn bộ. |
| Hyper-V VM → Internet PASS, VPN internal FAIL | VPN guest forwarding policy hoặc internal route | VM DNS sai chắc chắn. |
| `Get-NetNat` không liệt kê WSL NAT | NAT do HNS/ICS quản lý hoặc mode khác | Không có NAT. |
| TcpTestSucceeded=True, curl HTTPS FAIL | TLS/SNI/certificate/proxy/HTTP | Default gateway không hoạt động. |
| WSL service dùng IP cố định cũ | Guest IP sau restart đã đổi | Physical uplink speed giảm. |
| Wireshark báo TCP retransmission | Network loss, capture gaps, offload, app/queue | Một virtual switch cụ thể đã drop. |

## 27. Mẫu biên bản sự cố và chuyển giao

Dữ liệu dưới đây là **tình huống giả định**, không phải trạng thái thật của máy người đọc.

~~~yaml
incident_id: NET-WIN-VIRT-20261208-009
lesson: "Khoanh vùng adapter VPN, mạng ảo Hyper-V và môi trường WSL"
status: investigating
incident:
  symptom: "Windows host truy cập nội bộ qua VPN, WSL 2 timeout"
  affected_scope: "một máy Windows và một distro WSL 2"
  observed_at: "2026-12-08T10:25:00+07:00"
  timezone: "Asia/Ho_Chi_Minh"
  clock_offset_host_guest: "chưa xác minh"
environment:
  windows_build: "cần đọc từ host thật"
  wsl_version: "cần ghi wsl.exe --status hoặc --version nếu hỗ trợ"
  distro_name: "distro thực, chưa xác minh"
  distro_type: "WSL 2"
  wsl_networking_mode: "NAT hoặc mirrored; phải xác minh"
  hyperv_installed: "chưa xác minh"
  virtual_switch_name: "nếu có, lấy từ inventory"
  vpn_client: "VPN A (giả định)"
  vpn_policy: "split tunnel; cần xác minh guest forwarding"
host:
  physical_uplink: "Ethernet (tên giả định)"
  physical_ipv4: "192.0.2.47/24"
  vpn_adapter: "VPN A"
  vpn_ipv4: "10.80.7.12"
  vpn_route: "10.40.0.0/16"
  host_dns_policy: "NRPT/adapter DNS; chưa đọc log thực"
  host_internal_dns: "A 10.40.5.20; giả định"
  host_internal_tcp_443: "PASS trong tình huống minh họa"
guest:
  linux_iface: "eth0; phải xác minh với mode thật"
  linux_ipv4: "172.24.80.12/20; ví dụ NAT"
  default_next_hop: "172.24.80.1; ví dụ NAT"
  guest_dns_A: "10.40.5.20; giả định"
  guest_tcp_443: "TIMEOUT trong tình huống minh họa"
  guest_listener: "không liên quan phép thử outbound"
  cpu_or_storage_load: "không liên quan khi chưa có bằng chứng"
flow:
  origin_fqdn: "intranet.corp.example.test"
  origin_ip: "10.40.5.20"
  destination_port: 443
  transport: "TCP over IPv4"
  host_source_ip_selected: "cần lấy từ Test-NetConnection/socket"
  guest_source_ip_selected: "cần lấy từ ip route get/socket"
  nat_translated_source: "chưa xác minh"
  proxy_in_use: "chưa xác minh trên cả Windows và Linux"
measurements:
  windows_adapter_ip_route: "Get-NetAdapter/Get-NetIPConfiguration/Get-NetRoute"
  windows_dns_and_tcp: "Resolve-DnsName/Test-NetConnection"
  guest_ip_route_dns: "ip addr/ip route/getent"
  host_guest_tcp_path: "curl/ss/packet capture khi được phép"
  vpn_or_firewall_drops: "chưa có log đủ"
  capture_interface_and_drops: "chưa đo"
observed:
  - "Windows host PASS vào nội bộ trong ví dụ"
  - "Guest đã resolve đúng tên nhưng TCP timeout trong ví dụ"
hypotheses:
  - "Guest traffic không đi qua VPN host như yêu cầu"
  - "HNS/NAT/mirrored hoặc VPN policy chặn forwarded traffic"
  - "Firewall/return route upstream chặn"
not_proven:
  - "Chưa xác minh SYN rời guest và đi qua uplink hay tunnel"
  - "Chưa chứng minh một firewall rule cụ thể drop"
  - "Chưa chứng minh DNS tunneling có tác động đến data path"
next_actions:
  - "Xác minh mode WSL, interface và route trên hai network stacks"
  - "Đối chiếu source IP/NAT trước và sau host"
  - "Lấy VPN policy và flow-level logs từ đội quản trị"
  - "Chỉ capture đa điểm khi có quyền và câu hỏi chẩn đoán rõ"
changes_made: "Không reset HNS/WSL/VPN, không chỉnh NAT, DNS hoặc firewall"
evidence_policy: "Giới hạn quyền, retention và tránh token/credentials"
owner: "Windows endpoint/virtualization + VPN/network/security"
~~~

Một báo cáo tốt phải ghi **đúng mode, version, tên interface và cấu hình thực**, không dùng các giá trị minh họa làm bằng chứng. Với proxy/VPN, không công bố private keys, auth tokens, VPN username/password hoặc capture có payload nhạy cảm.

## 28. Bài tập thực hành và đáp án định hướng

### Bài A — Windows và WSL là hai network stacks?

**Đề:** Windows `Test-NetConnection 10.40.5.20 -Port 443` PASS nhưng Linux WSL 2 NAT `curl` timeout. Có thể nói VPN chắc chắn hỏng?

**Đáp án:** Không. Host VPN path đã hoạt động trong phép Windows, WSL guest path là một chuỗi route/NAT/firewall/policy khác. Kiểm tra WSL DNS, `ip route get`, NAT/mode và VPN forwarded-traffic policy.

### Bài B — Cùng máy, localhost khác nhau

**Đề:** Linux WSL 2 đang có server bind `127.0.0.1:8080`. Vì sao Windows `localhost:8080` đôi khi FAIL?

**Đáp án:** Windows và Linux có network stack riêng. NAT localhost forwarding/mirrored có các điều kiện, port collision và firewall; Linux listener loopback không mặc định mở qua LAN/Windows ở mọi mode. Kiểm tra `ss -ltn`, Windows `Get-NetTCPConnection -State Listen` và mode.

### Bài C — Host IP dời sang vEthernet

**Đề:** Sau tạo Hyper-V External switch, physical NIC không còn IP nhưng `vEthernet (External)` giữ `192.0.2.47/24`. Có chắc host lỗi mạng không?

**Đáp án:** Không. External switch có thể chuyển host TCP/IP lên management OS vEthernet. Xác minh route, gateway, uplink link, VLAN và TCP thực, không tự gán IP trùng lên physical NIC.

### Bài D — Internal switch không có Internet

**Đề:** Hyper-V VM gắn Internal switch, có IP `172.20.10.3/24` và ping host vEthernet thành công nhưng không ra Internet. Có bất thường không?

**Đáp án:** Chưa. Internal switch mặc định chỉ nối host và VMs; không tự có NAT/default route ra uplink. Muốn Internet phải có thiết kế routing/NAT được quản trị phê duyệt.

### Bài E — Private Switch

**Đề:** Hyper-V VM A trên Private switch không ping được Windows host, nhưng liên lạc với VM B cùng private switch. Có thể do Windows host firewall chặn ICMP không?

**Đáp án:** Không cần giả định vậy. Private switch **không thông thường nối host management OS**, nên VM↔host thiếu path là phù hợp thiết kế. Kiểm tra switch type, không đổi firewall vô căn cứ.

### Bài F — Default Switch IP đổi

**Đề:** Một script dùng IP guest `172.28.30.12` từ lần chạy trước; reboot xong connect timeout. Bước xác minh đầu tiên?

**Đáp án:** Đọc guest IP/route thực và Default Switch inventory sau restart; cơ chế managed NAT/DHCP có thể đổi dải. Không tự xóa switch hoặc HNS service chỉ để lấy lại IP cũ.

### Bài G — DNS tunneling có sửa VPN data path không?

**Đề:** WSL 2 sau khi DNS tunneling hoạt động resolve nội bộ đúng `10.40.5.20`, nhưng TCP vẫn timeout. Có nên tiếp tục đổi DNS?

**Đáp án:** Không. DNS đã tạo IP; tiếp theo kiểm tra Linux route, Windows NAT/mirrored, VPN forwarding policy, firewall, server listener và return path. DNS tunneling không tự cấp quyền cho TCP đi tunnel.

### Bài H — Một route Windows không xuất hiện ở Linux

**Đề:** Windows có `10.40.0.0/16` qua VPN. WSL 2 NAT chỉ có default route qua gateway virtual. Có chứng minh WSL không thể truy cập nội bộ không?

**Đáp án:** Không. NAT mode thường để Linux gửi về host gateway rồi Windows quyết định route/policy tiếp; route Windows không nhất thiết copy vào Linux. Phải thử TCP và kiểm tra forwarded traffic thực.

### Bài I — VPN có thể cấm VM sharing

**Đề:** Host đi mạng nội bộ tốt, cả Hyper-V guest và WSL 2 NAT bị VPN policy chặn. Có nên bridge VM vào Ethernet để né tunnel?

**Đáp án:** Không. Đây có thể là security policy cố ý. Chuyển cho owner VPN/security để chọn giải pháp được hỗ trợ, không tự bypass bằng bridging, NAT hoặc disable endpoint agent.

### Bài J — WinNAT không hiển thị

**Đề:** `Get-NetNat` trả trống, nhưng WSL 2 NAT truy cập Internet được. Có mâu thuẫn không?

**Đáp án:** Không nhất thiết. HNS/ICS/WSL networking có thể quản lý NAT theo cơ chế không xuất hiện trong `Get-NetNat`. Đọc topology/guest route và data path; không coi output trống là bằng chứng không có NAT.

### Bài K — Mirrored outbound tốt, LAN inbound timeout

**Đề:** Linux WSL 2 mirrored truy cập IPv6 Internet được, nhưng laptop khác không tới TCP/9443 trong WSL. Có phải IPv6 mirrored mode hỏng?

**Đáp án:** Chưa. Kiểm tra listener IPv6/bind, địa chỉ/scope, Windows/Hyper-V firewall, Linux firewall, LAN ACL/route và bản build. Outbound PASS không bảo đảm inbound được phép.

### Bài L — Windows service bind loopback

**Đề:** Windows HTTP server chỉ listen `127.0.0.1:9000`. WSL 2 NAT thử tới Windows gateway IP/port 9000 bị refused. Phải sửa route VPN?

**Đáp án:** Không. Listener chỉ bind loopback Windows; guest tới gateway IP là địa chỉ khác. Kiểm tra chính sách chia sẻ service, bind/forwarding được phép, WSL mode và firewall trước khi cân nhắc thay đổi.

### Bài M — Test direct không đại diện proxy

**Đề:** Windows curl `--noproxy "*"` đến origin thành công, app enterprise qua HTTP proxy trả 502. Có thể nói app không có lỗi mạng?

**Đáp án:** Không. Direct path và proxy upstream path khác nhau. Cần proxy logs, upstream DNS/TCP/TLS, policy và request ID. Không dùng direct test để phủ định lỗi proxy.

### Bài N — WSL FQDN khác Windows

**Đề:** Windows `Resolve-DnsName` dùng NRPT trả IP nội bộ, WSL Linux `getent` trả NXDOMAIN. Có nên thay hosts file toàn máy?

**Đáp án:** Chưa. Xác minh DNS mode, generated resolver config, NRPT/split DNS, suffix, application proxy và WSL support. Sửa hosts có thể che chính sách tên miền và gây lỗi lâu dài.

### Bài O — Một SYN chỉ thấy ở Linux guest

**Đề:** WSL capture có SYN tới `10.40.5.20:443` nhưng host VPN capture không thấy. Có thể xác định HNS drop không?

**Đáp án:** Chưa. Packet có thể qua interface khác, bị NAT đổi IP/port, tunnel encapsulated, bị VPN policy chặn hoặc capture host bị thiếu/filter sai. Cần xác định route/mode và đối chiếu capture completeness/log ở đúng điểm.

### Bài P — TCP PASS, HTTPS FAIL

**Đề:** `Test-NetConnection -Port 443` từ Windows PASS, nhưng `curl.exe` báo certificate name mismatch. Có nên thay gateway?

**Đáp án:** Không. TCP connect qua L3/L4 đã được; phải kiểm tra TLS SNI/hostname/SAN/trust và virtual host. Thử IP literal có thể gây name mismatch; dùng FQDN đúng.

### Bài Q — Public PASS, corporate FAIL trong VM

**Đề:** Hyper-V VM trên External switch có DHCP, Internet HTTPS PASS nhưng nội bộ VPN FAIL. Có nghĩa VM vSwitch không hoạt động?

**Đáp án:** Không. VM đã đi được LAN/public trong điều kiện đó; VPN forwarding/tunnel route, corporate ACL, guest DNS hoặc source identity còn khác. Phải xem đích IP, route và security policy theo từng chặng.

### Bài R — Bật nhiều lệnh sửa chữa ngay

**Đề:** Người trực đề xuất tắt Windows Firewall, reset WSL, xóa HNS NAT và đổi DNS trong một lần để xác nhận “mạng hết lỗi”. Vì sao không nên?

**Đáp án:** Nhiều thay đổi cùng lúc có thể phá policy/VM khác, làm mất trạng thái và không biết bước nào tạo hiệu quả. Phải ưu tiên read-only baseline, một giả thuyết/một phép thử, approval, rollback và kiểm chứng theo endpoint thật.

## Checklist cuối buổi chẩn đoán

1. Có ghi **Windows build/WSL version, distro, WSL 1 hay WSL 2**, NAT/mirrored theo bằng chứng chưa?
2. Có phân biệt **Windows app**, **WSL Linux process** và **Hyper-V VM process** với network stack riêng chưa?
3. Có liệt kê **Ethernet/Wi-Fi/VPN/vEthernet và ifIndex**, không coi mọi adapter `Up` là đang dùng không?
4. Với Hyper-V, đã xác minh **External/Internal/Private/Default Switch**, host management vEthernet và VM attachment chưa?
5. Có kiểm tra **Windows IP, gateway, route/metrics** và **guest IP/route** riêng, không copy route giữa hai stack chưa?
6. Có xác định DNS của **Windows/NRPT**, resolver **WSL**, suffix và app/proxy DNS chưa?
7. Với VPN, có phân biệt **split tunnel/full tunnel** và **split DNS** không?
8. Có ghi route tới **đúng IP đích**, source IP và 5-tuple thực trước/sau NAT chưa?
9. Có biết **NAT/ICS/HNS** do hệ thống quản lý có thể không hiện hoàn toàn ở `Get-NetNat` không?
10. Với WSL NAT, đã kiểm tra gateway/guest IP thay đổi sau restart và không hardcode IP cũ chưa?
11. Có phân biệt **127.0.0.1 của Windows**, **127.0.0.1 của Linux/VM** và WSL localhost forwarding chưa?
12. Có đọc **listener address/port** ở đúng OS, kiểm tra port collision và IPv4/IPv6 binding chưa?
13. Có kiểm tra **Windows Firewall, Hyper-V firewall, Linux firewall, VPN policy và remote ACL** theo chiều outbound/inbound chưa?
14. Nếu Windows TCP PASS mà WSL FAIL, đã đối chiếu **WSL route, NAT/mode, VPN forwarding và DNS** trước khi sửa host gateway chưa?
15. Có dùng `curl.exe`/`curl` với đúng hostname/SNI và proxy, không dùng `-k` để che lỗi TLS chưa?
16. Có ghi rằng `Test-NetConnection TCP PASS` không đồng nghĩa HTTP/gRPC thành công chưa?
17. Nếu có capture, đã chọn **đúng guest/virtual/uplink/VPN interface**, đối chiếu NAT tuple/timestamp và drop counters chưa?
18. Có phân biệt **thiếu packet trong capture** với **packet thực bị firewall/network drop** chưa?
19. Có bảo vệ **VPN credentials, token, internal DNS data, PCAP** khỏi ticket công khai chưa?
20. Trước mọi thay đổi, đã có **owner, approval, baseline, rollback và phép kiểm chứng đúng flow** chưa?

## Ghi nhớ

**Mạng của Windows host, WSL và Hyper-V VM không tự động là cùng một mạng dù chạy trên một máy vật lý.** VPN có thể cung cấp route/DNS chỉ cho Windows host; WSL 2 NAT cần qua gateway/HNS/NAT và policy Windows, trong khi mirrored mode có những khả năng và giới hạn khác tùy phiên bản. Hyper-V External switch có thể đưa IP host lên `vEthernet`, còn Internal/Private/Default Switch có phạm vi kết nối khác nhau. Hãy luôn xác định **tiến trình ở đâu, DNS do ai xử lý, địa chỉ nguồn/route nào được chọn, NAT có đổi 5-tuple hay không, cổng nào đang listen và firewall/VPN policy ở tầng nào**. So Windows–guest trên cùng đích, cùng thời điểm và cùng giao thức; kết luận theo số liệu/log thay vì reset HNS, đổi DNS, chỉnh metric hay mở firewall theo phỏng đoán.
