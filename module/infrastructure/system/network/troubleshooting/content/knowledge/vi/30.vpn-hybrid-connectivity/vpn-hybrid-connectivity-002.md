# Kiểm tra tuyến được đẩy, split tunnel và default route

Một người dùng báo: **“VPN đã Connected, truy cập trang nội bộ không được, nhưng Internet vẫn chạy.”** Người vận hành thấy tên kết nối VPN trong hệ điều hành và cho rằng route đã được cài. Tuy nhiên, chính máy khách lại chọn default route của Wi-Fi cho địa chỉ máy chủ nội bộ; hoặc có route VPN nhưng route của LAN chồng CIDR **cụ thể hơn** nên gói không đi vào tunnel. Ở chiều khác, người dùng có thể truy cập intranet thành công nhưng tất cả dịch vụ Internet chậm hoặc lỗi vì VPN đã áp dụng **full tunnel** cho cả lưu lượng ngoài công ty.

Những tình huống này không thể xử lý bằng cách khởi động lại VPN nhiều lần hoặc thay default gateway theo phỏng đoán. Phải biết **máy chủ VPN quảng bá/chỉ định tuyến gì**, **client thực sự cài các tuyến nào**, **kernel chọn tuyến nào cho IP đích cụ thể**, **gói có vào đúng tunnel không** và **đường quay về từ mạng nội bộ có hoạt động hay không**.

Bài thuộc chương **VPN và kết nối lai** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình chẩn đoán từ triệu chứng, phạm vi ảnh hưởng đến kiểm tra DNS, IP, routing, TCP, TLS, HTTP/gRPC, tunnel và log; khẳng định nguyên nhân bằng phép đo thay vì thay cấu hình theo phỏng đoán.

**Giới hạn ví dụ:** mạng văn phòng nội bộ **10.40.0.0/16**, máy chủ ứng dụng **10.40.12.20**, subnet tại nhà **192.168.1.0/24**, địa chỉ VPN client **10.250.0.6**, gateway LAN **192.168.1.1** là minh họa. Địa chỉ **198.51.100.10**, **203.0.113.80** và miền **corp.example.test** dùng cho ví dụ tài liệu, không phải máy chủ hoạt động thật. Những thay đổi tuyến, DNS, VPN security policy hay client profile trong production phải được cấp phép và có rollback.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **VPN Connected**, **tuyến được phía VPN cung cấp**, **tuyến được client chấp nhận/cài đặt** và **tuyến được kernel chọn cho gói cụ thể**.
2. Giải thích **split tunnel**, **full tunnel**, **default route** và cách chia default route thành **0.0.0.0/1 + 128.0.0.0/1** trong một số client.
3. Dùng **longest-prefix match**, **metric**, **source address**, **policy routing** và **IP family** để đọc bảng định tuyến, không chỉ nhìn dòng default.
4. Phân biệt **route-based VPN**, **policy-based IPsec**, **OpenVPN route push**, **WireGuard AllowedIPs**, và **BGP route propagation** trong mạng lai.
5. Đọc trạng thái và tuyến thực trên **Windows, Linux và macOS** bằng lệnh an toàn.
6. Tách lỗi route khỏi **split DNS, proxy/PAC, NAT, firewall, security group, IPsec traffic selectors, MTU** và đường về bất đối xứng.
7. Dựng ma trận phép thử trước/sau VPN, IPv4/IPv6 và client/server; viết kết luận có bằng chứng, biện pháp có phê duyệt và nghiệm thu.

## 2. Mô hình mẫu: VPN client không phải cả mạng lai

~~~mermaid
flowchart LR
    APP["Client laptop / ứng dụng"] --> RT["Kernel route lookup"]
    RT -->|LAN / Internet| WIFI["Wi-Fi gateway / ISP"]
    RT -->|Tunnel route| TUN["VPN interface / tunnel"]
    TUN --> GW["VPN gateway / concentrator"]
    GW --> HUB["Transit / on-prem / cloud routing"]
    HUB --> SVC["Server 10.40.12.20:443"]
    SVC -->|Response path| HUB
    HUB --> GW
    GW --> TUN
~~~

Đây là sơ đồ logic. VPN có thể dùng **IPsec/IKEv2, SSL/TLS, WireGuard, OpenVPN** hoặc SD-WAN; có thể terminate ở firewall, cloud VPN gateway, appliance hoặc endpoint agent. Một VPN client **tạo được tunnel bảo mật** không chứng minh mạng bên trong đã có **route return, firewall permit hay DNS** tới mọi subnet.

### Năm lớp cần đo riêng

| Lớp | Câu hỏi | Bằng chứng phù hợp |
| --- | --- | --- |
| **Control/session** | VPN đã xác thực, IKE/TLS session và tunnel còn hoạt động? | Client/gateway logs, handshake, SA status |
| **Route provisioning** | Những prefix/default route nào được cấu hình hoặc gửi xuống client? | VPN profile/server push, BGP advertisements/config |
| **Effective route** | Máy khách chọn interface/next hop/source IP nào cho **IP đích cụ thể**? | Route lookup, policy rules, route table |
| **Dataplane** | Packet thật có vào tunnel, tới peer/server và có phản hồi? | Counters, TCP SYN/SYN-ACK, capture hai phía |
| **Application** | DNS, TLS SNI, HTTP Host, gRPC hay proxy có đúng? | Resolver/client/proxy/application logs |

**Nếu route provisioning đúng nhưng effective route sai, chưa cần đổ lỗi server. Nếu effective route đúng nhưng packet không về, phải kiểm tra cả tunnel và return path.**

## 3. Các thuật ngữ thường bị dùng lẫn

| Thuật ngữ | Định nghĩa ngắn | Bẫy hay gặp |
| --- | --- | --- |
| **Tunnel up** | Kênh/association đã được thiết lập theo client/gateway | Không chứng minh từng subnet đi được |
| **Pushed route** | Tuyến hoặc ý định định tuyến do cơ chế VPN/profile cung cấp | Client có thể bỏ qua, không cài hoặc cài sai bảng |
| **Installed route** | Tuyến xuất hiện trong một routing table | Không chứng minh nó được chọn cho mọi gói |
| **Effective route** | Route và egress interface/kernel chọn theo lookup context | Có thể khác do policy routing, source, family |
| **Split tunnel** | Chỉ một tập lưu lượng được định tuyến qua VPN; phần còn lại ra local/đường khác | Split có thể theo prefix, domain, app, identity |
| **Full tunnel** | Phần lớn/tất cả traffic thuộc scope được chuyển qua VPN | Không nhất thiết nghĩa mọi IPv4/IPv6/app/proxy đều vào tunnel |
| **Default route** | Tuyến fallback IPv4 **0.0.0.0/0** hoặc IPv6 **::/0** | Tuyến cụ thể hơn vẫn thắng |
| **VPN gateway** | Peer/chặng nhận tunnel hoặc forward tới mạng khác | Không luôn là next hop hiển thị dạng IP trong client |
| **Return route** | Đường từ server/mạng đích về địa chỉ nguồn client | Đường đi đúng mà đường về sai vẫn timeout |

Không có quy tắc rằng **mọi VPN tự động “push route”**. Ví dụ OpenVPN có cơ chế push; WireGuard thường dựa **AllowedIPs/client orchestration**; site-to-site có thể dùng **BGP dynamic routes** hoặc **static routes**. Tên vendor có thể đặt “route injection”, “split tunneling”, “exclude routes”, “secure routes” khác nhau. Phải xem **cơ chế thật trong phiên VPN cụ thể**.

## 4. Split tunnel theo prefix: chỉ mạng nội bộ qua VPN

Ví dụ một client có:

~~~text
LAN IPv4:       192.168.1.25/24 trên Wi-Fi
LAN gateway:    192.168.1.1
VPN IPv4:       10.250.0.6 trên tun0
VPN route:      10.40.0.0/16 → tun0
Default route:  0.0.0.0/0 → 192.168.1.1 qua Wi-Fi
~~~

Kỳ vọng:

- **10.40.12.20:443** nằm trong 10.40.0.0/16 nên đi qua tunnel.
- **203.0.113.80:443** không thuộc 10.40.0.0/16 nên đi default route qua Wi-Fi nếu không có policy khác.
- **192.168.1.1** được truy cập qua LAN connected route /24; không cần tunnel.

Split tunnel có thể giảm độ trễ/chi phí và hỗ trợ Internet local, nhưng cũng tạo **chính sách bảo mật cho hai đường egress khác nhau**. Không tự bật split tunnel để tăng tốc nếu tổ chức yêu cầu inspection full tunnel.

## 5. Full tunnel: default route được thay hoặc được “chia đôi”

Ở full tunnel IPv4, có thể thấy:

~~~text
0.0.0.0/0      via 10.250.0.1 dev tun0
hoặc
0.0.0.0/1      dev tun0
128.0.0.0/1    dev tun0
0.0.0.0/0      via 192.168.1.1 dev Wi-Fi (vẫn tồn tại)
~~~

**0.0.0.0/1 và 128.0.0.0/1 bao phủ toàn bộ không gian IPv4**; mỗi tuyến **/1 cụ thể hơn /0**, nên đa số IP public sẽ đi tunnel dù dòng default /0 vẫn chỉ tới Wi-Fi. Một số client VPN dùng kiểu cấu hình này tương đương hành vi **redirect-gateway def1** trong OpenVPN. **Đừng kết luận split tunnel chỉ vì route table còn 0.0.0.0/0 qua Wi-Fi.**

Full tunnel vẫn có thể giữ **route ngoại lệ tới VPN gateway public IP**, LAN subnet, captive portal hoặc các dịch vụ được policy cho phép. Nếu không giữ đường underlay đến **VPN gateway public**, client có thể tự gửi packet outer tunnel vào tunnel và làm hỏng kết nối; cách route được duy trì phụ thuộc implementation.

## 6. Default route không bảo đảm mọi lưu lượng đều vào VPN

Full tunnel cần xét:

1. **IPv4 default** và **IPv6 default** riêng.
2. Tuyến cụ thể hơn đến LAN, DNS, VPN gateway, cloud services hoặc excluded CIDR.
3. Policy routing theo UID/app/interface/mark/namespace/VRF.
4. PAC/HTTP proxy, application-level tunnel và hệ thống chống rò rỉ (kill switch).
5. Traffic nằm trong **client host** so với container, VM, WSL hoặc mobile per-app VPN.
6. IKE/IPsec traffic selectors hoặc AllowedIPs, có thể giới hạn luồng được bảo vệ dù routing rộng.
7. Firewall/egress policy có thể chặn flow thay vì chuyển sang local network.

Từ một route print, **không thể kết luận “toàn bộ traffic”** nếu chưa kiểm tra source, family, policy và request path. Một số VPN cố ý cho phép **local LAN access**, nhưng một số “block local LAN” có thể áp dụng firewall ngoài route table.

## 7. Route lookup: longest-prefix match quan trọng hơn metric

Trong routing table và lookup context thông thường, kernel ưu tiên tuyến **có prefix cụ thể nhất**. Ví dụ:

~~~text
Destination prefix  Next hop/interface  Metric
10.0.0.0/8          VPN tun0            10
10.40.0.0/16        VPN tun0            50
10.40.12.0/24       Wi-Fi LAN           100
0.0.0.0/0           Wi-Fi LAN            5
~~~

Địa chỉ **10.40.12.20** khớp cả /8, /16, /24 và /0; trong bảng xét tới, tuyến **10.40.12.0/24** cụ thể hơn nên có thể được chọn **dù metric 100 cao hơn metric 10**. Đây là mẫu **LAN/VPN CIDR overlap**.

Trong cùng một bảng và tập tuyến đủ điều kiện, **metric thường được xét sau độ dài prefix**, để phân biệt các tuyến có mức cụ thể tương đương. Nhưng **policy routing** có thể chọn bảng khác trước và ECMP/route scope/source cũng ảnh hưởng; đừng diễn giải một công thức prefix/metric như thể nó mô tả mọi OS, VRF hoặc VPN client.

## 8. Metric thấp không sửa được tuyến cụ thể hơn

Nếu mạng tại nhà là **10.40.12.0/24**, còn VPN chỉ cấp **10.40.0.0/16**, đổi metric của /16 xuống 1 **thường không làm /16 thắng /24 trong cùng bảng**. Cần xác minh:

- Đích thực có ở LAN cùng CIDR không, hay client có route on-link sai?
- Tổ chức có phương án **đổi subnet LAN**, dùng non-overlapping addressing, NAT/tunnel mapping hoặc policy routing theo thiết kế không?
- VPN client có rule/routing table đặc biệt cho private prefixes không?
- Có host route /32 được cài đúng và policy cho phép hay không?

**Không thêm route /32 tùy tiện** để “đè” LAN khi có nguy cơ cắt kết nối tới thiết bị tại nhà hoặc chuyển traffic nhạy cảm sai đường. Giải pháp lâu dài cho kết nối lai thường là **thiết kế IP không chồng lấn** hoặc cơ chế NAT/policy có chủ đích.

## 9. Hai hướng định tuyến phải được xác minh độc lập

~~~text
Client VPN virtual IP: 10.250.0.6
Target internal:        10.40.12.20:443

Forward: Client → tun0 → VPN gateway → core/cloud router → server
Return:  Server → core/cloud router → VPN gateway → client 10.250.0.6
~~~

Client có tuyến **10.40.0.0/16 qua VPN** chỉ xác nhận quyết định ở **đầu client**. Nếu server/mạng đích **không có route về 10.250.0.0/24**, hoặc firewall policy chặn source pool, client vẫn có thể timeout.

Với kết nối lai, route return còn có thể phụ thuộc **BGP advertisement, static route, transit gateway route table association/propagation, VNet UDR, VPC routing, SD-WAN policy**, NAT và appliance state. **Tuyến đã được “push” tới client không tự được quảng bá ngược đến mạng on-prem/cloud.**

## 10. Một client “Connected” chứng minh rất ít về ứng dụng

| Bằng chứng | Kết luận có thể | Chưa chứng minh |
| --- | --- | --- |
| VPN GUI Connected | Client đã kết thúc một số bước kết nối/kiểm tra theo client | Tất cả routes, DNS, traffic selectors, return |
| IKE SA/TLS session established | Control channel/security association tồn tại | Child SA/selector hoặc payload TCP đến đích |
| Route table chứa 10.40.0.0/16 | Có route đã cài | Route được chọn cho source/đích thực |
| Route lookup chọn VPN interface | Kernel dự định gửi packet vào VPN | Packet đã tới gateway và server |
| VPN egress counters tăng | Có traffic trên interface/tunnel | Đúng flow/đúng server có response |
| TCP SYN thấy tại server | Forward path tới server tương đối tốt | App listen; return path tới client |
| SYN-ACK thấy tại client | TCP return hoạt động tối thiểu | TLS/HTTP/gRPC thành công |
| HTTP 200 từ một nguồn | Một request được phục vụ | Mọi subnet/client/user/application đều tốt |

Đích chẩn đoán là **IP và cổng cụ thể ở thời điểm lỗi**, không phải màu xanh của biểu tượng VPN.

## 11. Phân biệt tuyến được cung cấp, được cài và được chọn

Một quy trình điều tra cần **ba ảnh chụp**:

~~~text
P: VPN config/server intent:
   advertise / push / configure 10.40.0.0/16 via tunnel

I: Client OS installed routes:
   10.40.0.0/16 dev tun0 (có/không?)
   0.0.0.0/0 via LAN hoặc VPN?

E: Effective lookup for 10.40.12.20:
   source IP=?, egress interface=?, next hop=?, selected table/rule=?
~~~

**P=đúng, I=không có:** có thể client từ chối pushed route, thiếu quyền cấu hình route, lỗi plugin network manager, route invalid/conflicting, profile split-tunnel policy hoặc chưa đồng bộ. **I=có, E=LAN:** tuyến cụ thể hơn, policy routing/metric/family có thể thắng. **E=VPN, traffic lỗi:** chuyển sang packet dataplane và return path, không tiếp tục khẳng định “route chưa được push”.

Đừng coi **route được cấu hình trong portal** là tuyến đã đến client. Nếu phía client có route trong bảng nhưng tunnel chưa hoạt động, OS có thể bỏ route/mark unreachable; ngược lại route cached hoặc route persistent có thể còn sau khi VPN rớt. Cần so trạng thái và timestamp.

## 12. So IPv4 và IPv6: hai tập route độc lập

~~~text
IPv4:
  0.0.0.0/0       → VPN
  10.40.0.0/16    → VPN
IPv6:
  ::/0            → local Wi-Fi router
  fd42:40::/48    → không có route
~~~

Đây là **IPv4 full tunnel nhưng IPv6 chưa chắc full tunnel**. Một dịch vụ SaaS có cả A/AAAA có thể được client truy cập bằng IPv6 đi thẳng qua ISP theo chính sách hoặc bị kill switch chặn. Tùy client VPN và organizational policy, đó có thể là thiết kế hoặc cấu hình thiếu.

Giống thủ thuật chia default IPv4 thành hai /1, IPv6 cũng có thể có **::/1 và 8000::/1** để ưu tiên qua tunnel thay vì ::/0. Phải xem **IPv6 route table** và effective lookup, không chỉ Windows IPv4 route print hoặc Linux **ip -4 route**.

**IPv4 và IPv6 security rules khác nhau**; đừng xóa AAAA, tắt IPv6 hoặc chặn toàn ICMPv6 như một cách “sửa route”. ICMPv6 Packet Too Big/Neighbor Discovery có vai trò thiết yếu theo topology.

## 13. Windows: xem interface, route table và route tới IP đích

Trên Windows PowerShell với quyền đọc phù hợp:

~~~powershell
Get-NetAdapter |
  Format-Table Name, InterfaceIndex, Status, InterfaceDescription

Get-NetIPInterface -AddressFamily IPv4 |
  Format-Table InterfaceAlias, InterfaceIndex, InterfaceMetric, ConnectionState

Get-NetRoute -AddressFamily IPv4 |
  Sort-Object DestinationPrefix, RouteMetric |
  Format-Table DestinationPrefix, NextHop, InterfaceIndex, RouteMetric, PolicyStore

route print -4
route print -6
~~~

**Một cột RouteMetric không luôn đủ để chọn đường**: còn interface metric, prefix length, route policy và ràng buộc client. Phần **Persistent Routes** của **route print** không nói tuyến nào đang được kernel sử dụng cho một packet cụ thể; đối chiếu **Active Routes** và effective lookup.

Thử tra tuyến cho đúng IP:

~~~powershell
Find-NetRoute -RemoteIPAddress 10.40.12.20
Test-NetConnection -ComputerName 10.40.12.20 -Port 443 -InformationLevel Detailed
~~~

**Find-NetRoute** có sẵn trong các phiên bản Windows/NetTCPIP module phù hợp, đầu ra tùy hệ điều hành; nếu không có, dùng bảng route và phép thử thực. **Test-NetConnection** vừa đo khả năng TCP tới port vừa cung cấp thông tin mạng trong một số phiên bản, nhưng **TcpTestSucceeded=False** không chỉ ra nguyên nhân duy nhất là route.

### Xem route VPN profile trên Windows

Khi dùng built-in Windows VPN profile phù hợp:

~~~powershell
Get-VpnConnection
Get-VpnConnectionRoute -ConnectionName "CorpVPN"
~~~

**CorpVPN là tên minh họa**. Một kết nối được tạo dạng all-user có thể cần biến thể tham số **-AllUserConnection**; VPN do agent bên thứ ba quản lý có thể **không xuất hiện** trong các cmdlet này. **Get-VpnConnectionRoute** mô tả route gắn với VPN profile, **không thay thế Get-NetRoute/Find-NetRoute** để biết effective route khi phiên đã kết nối.

**Không dùng Set-VpnConnection, Add-VpnConnectionRoute, route add/change/delete hoặc netsh set** khi đang ở bước chẩn đoán quan sát.

## 14. Windows: default route, metrics và split tunnel

Các thông số cần ghi:

| Quan sát | Diễn giải cần thận trọng |
| --- | --- |
| VPN profile **SplitTunneling=True** | Profile có chế độ split theo Windows API, vẫn phải đọc actual routes |
| VPN profile **SplitTunneling=False** | Có thể dự kiến full tunnel, nhưng effective route/IPv6/policy cần xác minh |
| **0.0.0.0/0** qua VPN | VPN default cho IPv4 trong lookup context tương ứng |
| **0.0.0.0/1 + 128.0.0.0/1** qua VPN | Internet IPv4 đa số bị ưu tiên vào tunnel dù LAN default còn |
| **10.40.0.0/16** qua VPN | Một prefix nội bộ được cài, nhưng route cụ thể hơn có thể thắng |
| **InterfaceMetric** của VPN thấp | Có thể ảnh hưởng lựa chọn các routes ngang mức; không thắng /24 bằng /16 |

Ví dụ bảng tuyến:

~~~text
DestinationPrefix   NextHop       Interface       Metric (minh họa)
0.0.0.0/0           192.168.1.1   Wi-Fi           25
10.40.0.0/16        0.0.0.0       CorpVPN         15
192.168.1.0/24      0.0.0.0       Wi-Fi          281
~~~

**NextHop=0.0.0.0 trên route của interface VPN** có thể biểu thị **on-link/direct interface**, không nghĩa gateway 0.0.0.0 thật tồn tại. Xem InterfaceIndex/Alias. Đừng thay metric toàn bộ Wi-Fi khi chỉ một prefix bị sai; có thể ảnh hưởng mọi traffic và rò rỉ đường.

Nếu có nhiều tunnels/virtual adapters, đọc **interface index thực** thay vì tên GUI của VPN. Một tên adapter thay đổi sau reconnect không nhất thiết là kết nối mới logic.

## 15. Windows: phân biệt split DNS với split tunnel

Split tunnel **quyết định IP route**; split DNS **quyết định resolver/namespaces** của FQDN. Hai cấu hình có thể liên quan nhưng **không tự động tương đương**.

~~~powershell
Get-DnsClientServerAddress
Get-DnsClientNrptPolicy
Resolve-DnsName app.corp.example.test
Resolve-DnsName app.corp.example.test -Type AAAA
~~~

**NRPT (Name Resolution Policy Table)** có thể định tuyến DNS query cho một suffix tới DNS đặc biệt trong Windows tùy client/policy. Một hostname **app.corp.example.test** trả **10.40.12.20** trong VPN nhưng trả NXDOMAIN ngoài VPN là tình huống bình thường nếu dùng private zone. Khi DNS trả đúng 10.40.12.20 mà TCP timeout, chuyển kiểm tra **route/return/firewall**, không tiếp tục đổi DNS server theo phỏng đoán.

Các trình duyệt/app có thể dùng **DoH, proxy hoặc resolver riêng**, nên lệnh Resolve-DnsName và kết quả ứng dụng có thể khác. Phải biết **FQDN/IP thực mà ứng dụng đang dùng** và có qua PAC/proxy hay không.

## 16. Linux: xem tất cả tables và policy rules

Trên Linux host hoặc đúng network namespace được cấp phép:

~~~bash
ip -br addr
ip -4 route show
ip -6 route show
ip -4 route show table all
ip -6 route show table all
ip rule show
ip -4 route get 10.40.12.20
ip -4 route get 203.0.113.80
~~~

**ip route get** mô phỏng/tra cứu quyết định route cho destination theo context của lệnh, thường cho biết **dev, via, src**. Nếu ứng dụng chạy trong container/namespace/VRF hoặc có **fwmark/UID-based policy**, route get từ host shell mặc định có thể **không giống lookup của ứng dụng thật**.

Ví dụ:

~~~text
$ ip -4 route get 10.40.12.20
10.40.12.20 dev tun0 src 10.250.0.6 uid 1000

$ ip -4 route get 203.0.113.80
203.0.113.80 via 192.168.1.1 dev wlan0 src 192.168.1.25
~~~

Đây là **split tunnel IPv4** theo lookup context minh họa. Dòng **uid** có thể xuất hiện tùy phiên bản iproute2; không dùng nó để suy mọi ứng dụng đều chạy cùng UID/rule.

## 17. Linux: NetworkManager, systemd-resolved và VPN DNS

Nếu máy dùng NetworkManager:

~~~bash
nmcli -f GENERAL,IP4,IP6 device show
nmcli connection show --active
~~~

Nếu dùng systemd-resolved:

~~~bash
resolvectl status
resolvectl domain
resolvectl dns
~~~

Phần tử kiểu **~corp.example.test** trong routing domains của systemd-resolved thường biểu thị một domain dùng để **định tuyến DNS query** về resolver gắn interface theo cấu hình, không tự tạo **IP route** tới mạng corp. **~.** có thể đóng vai trò catch-all DNS routing domain; đó là **quy tắc DNS**, không phải 0.0.0.0/0 của kernel.

**/etc/resolv.conf** có thể trỏ stub 127.0.0.53 hoặc được quản lý động; không sửa trực tiếp trước khi biết owner (NetworkManager, systemd-resolved, VPN agent). Một DNS private IP được cấu hình nhưng kernel không có route tới DNS server sẽ tạo lỗi resolve do **mạng tới resolver**, không nhất thiết DNS record sai.

## 18. macOS: xem route thực và resolver scoped

Trên macOS Terminal:

~~~bash
netstat -rn -f inet
netstat -rn -f inet6
route -n get 10.40.12.20
route -n get 203.0.113.80
ifconfig
scutil --dns
~~~

Các interfaces VPN thường có tên như **utunN**; số N có thể thay giữa các lần kết nối. **route -n get** hiển thị interface/gateway/flags cho đích, nhưng kết quả phụ thuộc route context và OS version. **scutil --dns** cho DNS resolvers và scoped/supplemental domains; **route table và DNS scoped** vẫn là hai nguồn độc lập.

Nếu per-app VPN hoặc **Network Extension** đang quản lý đường đi, một lệnh shell bình thường có thể không có cùng policy như ứng dụng được quản lý; cần kiểm tra VPN profile/MDM owner và behavior của đúng ứng dụng, không kết luận kernel route duy nhất đại diện mọi traffic.

**Không chạy sudo route delete/change, networksetup -setdnsservers hoặc thay VPN profile** làm bước thử ban đầu.

## 19. OpenVPN: route push và redirect-gateway không phải trạng thái hiệu lực

Với OpenVPN, máy chủ có thể cấu hình **push "route 10.40.0.0 255.255.0.0"** hoặc **push "redirect-gateway def1"** theo triển khai. Client còn có thể có **local route**, **route-nopull**, **pull-filter**, policy của management agent, quyền OS và route conflicts.

~~~text
Server intent (minh họa):
  push "route 10.40.0.0 255.255.0.0"
  push "redirect-gateway def1"

Client observed:
  pushed options accepted?
  installed routes 10.40.0.0/16, 0/1 và 128/1?
  route get 10.40.12.20 → tun0?
  route get VPN public peer → underlay?
~~~

**Đây là đoạn minh họa cấu hình để đọc, không phải yêu cầu chạy hoặc sửa server.** Việc server ghi push route **không chứng minh client đã chấp nhận**. Đọc log client sau handshake, các options received, lệnh route setup và OS table. **route-nopull** có thể làm client bỏ nhiều pushed options; đừng xóa tùy chọn đó nếu do chính sách Endpoint Security/MDM quản lý.

Nếu server push full tunnel nhưng client chỉ có /16 route và Wi-Fi default, xác định việc push fail/filtered trước khi quy gateway không NAT được Internet.

## 20. WireGuard: AllowedIPs không phải OpenVPN route push

Trong WireGuard, **AllowedIPs** có vai trò chọn peer nhận các packet theo địa chỉ đích (cryptokey routing), đồng thời có vai trò kiểm tra địa chỉ nguồn peer được chấp nhận. Công cụ quản lý như **wg-quick**, NetworkManager hoặc VPN app có thể **tạo OS routes từ AllowedIPs**, nhưng **WireGuard protocol không tự “push” tuyến theo cách OpenVPN server push**.

Ví dụ:

~~~ini
[Peer]
PublicKey = <peer-public-key-minh-hoa>
Endpoint = 198.51.100.10:51820
AllowedIPs = 10.40.0.0/16
~~~

Đây chỉ là cú pháp minh họa; **không sử dụng khóa giả trong hệ thống thật**. Với profile full tunnel, AllowedIPs có thể là **0.0.0.0/0, ::/0**; còn route OS thực phụ thuộc client manager và policy/routing table đã cài.

Lệnh đọc khi có quyền:

~~~bash
wg show
ip -4 route get 10.40.12.20
ip rule show
ip -4 route show table all
~~~

**Handshake recent không chứng minh IP route đúng hoặc peer forward được mạng nội bộ**. **wg show** có thể hiển thị allowed ips, endpoint, latest handshake và transfer bytes; đối chiếu actual OS routes, traffic counters và return route. Không dùng **wg set** hay sửa AllowedIPs trước khi xác minh profile owner.

## 21. IKEv2/IPsec: routing và traffic selectors không phải một thứ

IPsec thường có **IKE SA** quản lý bảo mật/negotiation, và **Child SAs** bảo vệ traffic theo chính sách/traffic selectors. Tùy giải pháp:

- **Policy-based IPsec** bảo vệ tập **local/remote subnets (traffic selectors)**; OS route hoặc policy có thể đẩy packet tới IPsec processing khi match.
- **Route-based IPsec** dùng virtual tunnel interface (VTI/XFRM/interface tương đương) hoặc tunnel abstraction, sau đó dùng static route/BGP/SD-WAN routing để đưa packet qua tunnel.
- Một cấu hình có thể chồng lấn cả route-based routing và selector restrictions; **route tới tunnel đúng nhưng traffic selectors không phủ đích** vẫn có thể không đi được.
- Trong một số thiết bị, tunnel/Child SA có thể chỉ hiện **Established** sau khi negotiation cho tập selector khác với mạng đang lỗi.

Ví dụ:

~~~text
Client/server route:       10.40.0.0/16 → IPsec tunnel
Negotiated remote selector: 10.50.0.0/16
Destination attempted:     10.40.12.20
~~~

Route và selector **không tương ứng**, nên không có cơ sở khẳng định packet 10.40.12.20 được bảo vệ bởi SA ấy. Cần đọc actual negotiated selectors, SA counters/drops và platform logs; **không tự thay selectors hoặc tắt encryption** để thử.

Khi lỗi xảy ra chỉ ở một subnet, kiểm tra **đúng subnet đó** trong selector/policy và route thay vì chỉ chụp trạng thái IKE tunnel tổng quan.

## 22. Site-to-site VPN và BGP route propagation

~~~mermaid
flowchart LR
    ON["On-prem router / firewall"] <-->|IPsec tunnel + BGP| CGW["Cloud VPN/Transit gateway"]
    CGW --> RT["Cloud routing table / propagation"]
    RT --> SUB["Cloud subnet VM"]
    ON --> LAN["On-prem networks"]
~~~

**BGP session Established không chứng minh mọi prefix đã được quảng bá, chấp nhận, cài FIB hoặc được sử dụng**. Cần kiểm tra ở từng thiết bị:

1. **Advertised routes:** phía on-prem và cloud thực sự thông báo prefix nào?
2. **Received routes:** phía bên kia nhận prefix nào? Có prefix-list/route-map/policy filter không?
3. **Selected routes:** BGP chọn best path nào khi có nhiều peers/tunnels/AS paths?
4. **Installed routes/FIB:** route có vào route table thực để forward không?
5. **Return prefixes:** tunnel có quảng bá pool VPN clients như **10.250.0.0/24** về mạng server không?
6. **Security policies:** dù BGP route tốt, cloud firewall/SG/NACL hoặc appliance vẫn có thể chặn.

**BGP routes của site-to-site không phải OpenVPN pushed route tới laptop**; đây là hai mặt control plane khác nhau. Một laptop nhận 10.40.0.0/16 qua VPN, nhưng mạng cloud không nhận pool 10.250.0.0/24 qua BGP có thể dẫn tới **forward OK, return fail**.

Trên một số cloud, **route propagation cần được bật vào route table phù hợp** (ví dụ transit attachment/associated route table), không chỉ thấy BGP prefix trong VPN connection status. Xem **effective route của subnet chứa server**.

## 23. Route-based split tunnel của VPN client khác site-to-site route

Hai bài toán:

| Đặc tính | Remote-access VPN client | Site-to-site/hybrid VPN |
| --- | --- | --- |
| Nguồn | Laptop/endpoint user | Subnet, VPC/VNet, router on-prem |
| Cấp route | Client profile, push, AllowedIPs, MDM | Static routes/BGP/SD-WAN/transit policies |
| Source IP | LAN IP, virtual VPN pool IP, hoặc NAT tùy thiết kế | On-prem/cloud subnet IP và NAT tương ứng |
| Default route | Full/split tunnel trên endpoint | Default/summary routes giữa routers/cloud |
| Return path | Server route về pool VPN client hoặc SNAT | Route về on-prem/cloud prefix hai chiều |
| Security identity | User/device cert/credentials/posture | Tunnel peer, network segment, workload policies |

Một kết nối hybrid có thể gồm **hai tầng VPN liên tiếp**: laptop→VPN gateway, rồi gateway→cloud qua site-to-site. Bài kiểm tra route trên laptop chỉ xử lý tầng đầu; cần vẽ **từng chặng** và xem source/destination sau NAT.

Nếu source laptop **10.250.0.6** được SNAT thành **10.10.0.5** trước cloud, return route của cloud có thể cần về 10.10.0.5 thay vì 10.250.0.6. Không suy address source ở server từ VPN pool nếu chưa có PCAP/log.

## 24. VPN tunnel và route đến public VPN peer phải tách biệt

Giả sử client kết nối tới VPN gateway **198.51.100.10:51820**, đồng thời full tunnel cho traffic Internet.

~~~text
Inner packet: client 10.250.0.6 → internal 10.40.12.20
Outer packet: client LAN/public egress → VPN peer 198.51.100.10:51820
~~~

Inner packet cần route vào tunnel; **outer packet đến peer thường phải đi qua underlay Wi-Fi/ISP**. Một client có thể cài **host route 198.51.100.10/32** qua LAN gateway hoặc dùng socket/fwmark/policy để tránh route recursion. Cơ chế tùy VPN client; **không coi vắng mặt route /32 hiển thị là lỗi tự động** nếu implementation giữ peer path bằng phương thức khác.

Nếu tunnel connect rồi tự rớt khi áp dụng full tunnel, kiểm tra **route tới peer public IP**, DNS của endpoint VPN, NAT keepalive, Wi-Fi gateway, default override, policy routing và IP family. Không sửa bằng cách buộc toàn bộ Internet đi Wi-Fi nếu yêu cầu full tunnel là bắt buộc.

## 25. Split tunnel không chỉ có danh sách CIDR

Một số endpoint agents hỗ trợ:

| Kiểu split | Quyết định dựa vào | Điều cần xác minh |
| --- | --- | --- |
| **Prefix-based split** | CIDR/network prefix | Effective route theo IP đích |
| **Include-only private networks** | Tập prefixes được định nghĩa | Có thiếu subnet mới hoặc route overlap không? |
| **Exclude route** | IP/CIDR loại trừ khỏi VPN | Exclusion có được ưu tiên bởi policy không? |
| **Domain/FQDN-based split** | Tên miền được resolve và IP đích theo policy | CDN IP thay đổi, DNS cache, IPv4/IPv6 |
| **Application-based / per-app VPN** | Process, UID, app identity hoặc VPN profile | Cùng IP từ app khác có route khác không? |
| **Proxy/PAC-based egress** | URL/scheme/domain và proxy rule | App TCP tới proxy nào thay vì origin? |
| **Device compliance policy** | MDM/posture/EDR state | Có kill switch/required tunnel không? |

**Một lệnh route get từ shell không chứng minh route của ứng dụng bị per-app policy quản lý.** Nếu chỉ một trình duyệt lỗi nhưng curl hoạt động, so proxy/DoH/PAC, IPv6, process identity và app tunnel policy trước khi đổi routes toàn máy.

### FQDN-based policies cần cập nhật theo DNS

Một domain có thể trả nhiều A/AAAA, thay đổi theo thời gian/CDN/geo. Khi thiết bị VPN quản lý split bằng FQDN, policy có thể thêm/loại IP routes theo DNS events hoặc xử lý ở dataplane khác. Phải ghi **DNS answer thực ở thời điểm lỗi** và **effective route tới từng IP**, không cho rằng tên miền mãi trỏ một địa chỉ.

## 26. Split DNS là bài toán khác và có thể làm sai cả đích

~~~text
VPN disconnected:
  app.corp.example.test → NXDOMAIN
VPN connected:
  app.corp.example.test → 10.40.12.20

VPN connected nhưng DNS policy sai:
  app.corp.example.test → 203.0.113.80 (public record khác)
~~~

Lệnh **route get 10.40.12.20** có thể chọn VPN đúng, nhưng application đang cố đến **203.0.113.80** do resolver khác; người dùng vẫn thấy thất bại. Phải ghép **FQDN → IP thật → route lookup IP đó → TCP/TLS**.

Kiểm tra:
- Resolver của client đang dùng **VPN DNS**, DNS LAN/ISP, stub cache, DoH hay corporate proxy?
- Search domains và DNS suffix có khiến tên ngắn trỏ **wrong zone** không?
- Private DNS server ở **10.x** có route qua VPN và firewall DNS/UDP/TCP 53 không?
- DNS query/response A/AAAA có đúng TTL/cache hoặc split-horizon zone không?
- FQDN có gắn **SNI/cert** khi dùng HTTPS; URL IP thử trực tiếp có làm thay TLS hostname không?

**Không thêm route tới một IP do DNS trả sai** rồi coi đã sửa name resolution. Cần sửa đúng DNS policy/zone/config nếu chứng minh lỗi DNS.

## 27. PAC, HTTP_PROXY và egress gateway có thể đảo kết luận

Giả sử app gọi **https://partner.example.test** nhưng PAC yêu cầu đi proxy **10.40.5.10:3128**.

~~~text
Logical origin: partner.example.test:443 (Internet)
Actual TCP destination from app: 10.40.5.10:3128 (internal proxy)
Route to proxy: 10.40.0.0/16 via VPN
Proxy then mở kết nối riêng tới Internet origin
~~~

Khi đó route lookup cho IP public của partner **trên laptop** không mô tả TCP socket mà app thực mở. Nếu proxy bị sai hoặc không reachable, browser báo lỗi Internet dù một HTTP client không qua proxy có thể đi thẳng được (nếu chính sách cho phép thử).

**Không tắt proxy/PAC hoặc đổi NO_PROXY tùy tiện trên production**; có thể bypass security inspection. Đọc effective proxy settings và **destination socket thực** của app, so proxy logs/HTTP CONNECT và route tới proxy. Với HTTPS, hostname có thể được resolve tại proxy thay vì client; phải xác nhận.

## 28. Route đã đúng nhưng network policy chặn packet

Client route lookup:

~~~text
10.40.12.20 dev tun0 src 10.250.0.6
~~~

Đây chỉ là **quyết định định tuyến**. Packet có thể bị:
- Endpoint firewall/EDR VPN kill switch chặn trước tun.
- VPN client/agent policy loại đích hoặc ứng dụng.
- IPsec traffic selector/AllowedIPs không match.
- VPN gateway firewall chặn client pool hoặc nhóm quyền.
- On-prem/cloud firewall/SG/NACL/NetworkPolicy chặn ở đường tới server.
- Guest firewall chặn inbound hoặc server không listen IP:port.
- Return firewall/route/SNAT state thiếu.

**Không dùng tcpdump ở tun0 một mình để chứng minh packet đã ra Internet hoặc tới server.** Tùy loại VPN, packet có thể có inner/outer headers, encrypted traffic và chuyển qua network namespace hoặc user-space daemon. Cần đo ở những điểm tiếp nhận phù hợp và **không phá security policy để thử**.

## 29. Route collision và private IP overlap trong hybrid

Một ví dụ:

~~~text
Home LAN:      10.40.12.0/24 trên Wi-Fi
Corporate:     10.40.0.0/16 qua VPN
Target app:    10.40.12.20
~~~

Kernel có thể chọn Wi-Fi /24 cho 10.40.12.20, dẫn đến ARP tới thiết bị LAN thay vì gửi vào VPN. Triệu chứng có thể:
- **Ping** tới địa chỉ tình cờ tồn tại trong LAN thành công nhưng là **máy sai**.
- TCP tới ứng dụng corporate timeout hoặc từ chối từ thiết bị ở nhà.
- Đổi mạng Wi-Fi/mobile hotspot thì VPN hoạt động, vì hết CIDR overlap.
- Bảng route chứa corporate /16 nên người vận hành nghĩ VPN đúng, nhưng **route lookup tới IP đích chọn /24 LAN**.

**Hành động không phải giảm metric** của corporate /16. Phân tích phương án non-overlapping subnet, NAT mapping, controlled host route hoặc network virtualization theo kiến trúc/approval. Không phát tán route tới LAN gia đình hoặc cố truy cập thiết bị trái phép.

## 30. Firewall và NAT trong cloud/on-prem ảnh hưởng đường về

~~~text
Laptop VPN pool 10.250.0.0/24
   → VPN concentrator
   → firewall/transit router
   → cloud subnet 10.40.12.0/24
   → server 10.40.12.20:443
~~~

Cần đọc **cả hai chiều** ở mọi boundary. Nếu source được giữ nguyên:

~~~text
Forward: src 10.250.0.6:53120 → dst 10.40.12.20:443
Return:  src 10.40.12.20:443 → dst 10.250.0.6:53120
~~~

Với **SNAT tại VPN gateway**, server có thể thấy source khác, ví dụ **10.10.0.5:translatedPort**. Một SG/ACL cho phép pool 10.250.0.0/24 có thể **không match** traffic server nhìn thấy sau SNAT; ngược lại, thiếu route về VPN pool có thể được SNAT che đi theo thiết kế. Phải đo source tuple tại server hoặc gateway, không đoán.

AWS SG thường stateful còn subnet NACL stateless; Azure NSG stateful nhưng có thể chịu UDR/Firewall; Google Cloud VPC firewall có policies nhiều cấp. Các ví dụ này **không thay cho xác minh nền tảng và rule thực**. Một tunnel route đúng không miễn trừ security controls.

## 31. Các dấu hiệu tunnel established nhưng payload không thông

| Quan sát | Có thể chỉ ra | Chưa chứng minh |
| --- | --- | --- |
| IKE SA Established, Child SA chưa có | Chưa có SA cho data traffic/selector | Lỗi route nhất định |
| Child SA up, byte counters không tăng khi test | Packet không match selector, không vào tunnel, counter scope khác | Gateway không forward |
| Tx counters tăng, Rx không tăng | Có traffic outbound theo scope, return không thấy | Server chắc đã nhận SYN |
| Tcpdump tại VPN gateway thấy inner SYN | Forward đã tới gateway | Route on-prem/cloud tới server và return |
| Server thấy SYN, không trả SYN-ACK | Guest firewall/listener/app hoặc kernel policy | NACL return là nguyên nhân |
| Server gửi SYN-ACK, VPN gateway không thấy | Return route/firewall/tunnel hop | Route client đã sai |
| VPN gateway thấy return, client không thấy | Tunnel transport, endpoint firewall, IPsec policy hoặc capture gap | DNS hỏng |

**Counters phải được gắn với peer/Child SA/interface và time window đúng**. Một tunnel carry nhiều workloads có thể tăng counters dù request thử không hề đi trong đó. Packet absence ở một capture chỉ là **bằng chứng giới hạn bởi vị trí/filter/capture drops**, không phải chứng minh tất cả packet đều bị mất.

## 32. Traceroute có ích nhưng không xác nhận mọi hop

Trên Linux, nếu công cụ được cài và đích cho phép:

~~~bash
traceroute -n 10.40.12.20
tracepath 10.40.12.20
~~~

Trên Windows:

~~~powershell
tracert -d 10.40.12.20
Test-NetConnection 10.40.12.20 -Port 443
~~~

Trong IPsec/VPN, router có thể không trả ICMP TTL Exceeded, inner TTL có thể qua encapsulation, và cloud virtual routing thường ẩn hop. **Dấu sao ở hop giữa không tự chứng minh packet loss tại hop ấy**; nếu đích trả TCP thành công thì traceroute ICMP timeouts không loại trừ reachability.

Nếu traceroute thấy hop LAN ngay sau client, xem route lookup/policy; nếu không thấy hop nào sau tunnel, vẫn phải đọc captures/route/firewall. Một số probes UDP/ICMP/TCP có kết quả khác vì security policy; luôn ghi probe protocol.

## 33. MTU và PMTUD: route đúng, handshake tốt, tải lớn vẫn treo

Một tunnel thêm overhead cho IPsec/ESP/UDP, WireGuard, TLS hoặc encapsulation khác. **Effective Path MTU** có thể nhỏ hơn MTU của Ethernet/Wi-Fi. Triệu chứng điển hình:
- VPN **Connected**, DNS thành công và TCP three-way handshake hoàn tất.
- **GET /health nhỏ** trả HTTP 200, nhưng tải file lớn, TLS record lớn hoặc gRPC stream bị treo.
- Sender liên tục retransmit cùng byte range.
- ICMP **Fragmentation Needed** (IPv4) hoặc **Packet Too Big** (IPv6) bị chặn trên path.

Phân biệt **application body size** với kích thước **IP packet**: TCP segmentation, MSS, TSO/GSO/GRO và tunnel overhead làm hai giá trị không đồng nhất. Nếu công cụ có sẵn:

~~~bash
ip link show
tracepath 10.40.12.20
sudo tcpdump -i tun0 -nn -s 160 -c 200 'host 10.40.12.20 and tcp port 443'
~~~

Lệnh chỉ mang tính minh họa; **tun0** có thể không phải interface VPN, **tracepath** không có trên mọi máy, **tcpdump** cần quyền và có thể lộ dữ liệu. Không tự chỉnh interface MTU/MSS clamp hoặc lọc toàn ICMP để thử; cần capture và counters hai phía, đổi cấu hình có phê duyệt.

**MTU black hole có thể bị hiểu nhầm là route hoặc VPN rớt ngẫu nhiên** dù tuyến và các gói nhỏ vẫn đúng. Một phép đo route get tốt không chứng minh không có lỗi PMTUD.

## 34. Kill switch, captive portal và local LAN exemptions

Nhiều VPN client dùng **kill switch** để ngăn lưu lượng ra ngoài khi tunnel rớt hoặc policy không cho split. Vì thế:

~~~text
VPN up, tunnel route đúng:   internal service hoạt động
VPN down hoặc reconnect:    Internet bị chặn, không fallback Wi-Fi
route print vẫn còn Wi-Fi default
~~~

Điều này **có thể đúng thiết kế bảo mật**, không nhất thiết do kernel route sai. Một số clients có ngoại lệ có kiểm soát cho **VPN gateway public IP, DHCP, DNS bootstrap, captive portal hoặc local printer**; phạm vi tùy profile/MDM. Route tồn tại không có nghĩa firewall/EDR cho phép traffic đó.

Để điều tra, đọc policy effective, trạng thái tunnel, application/control plane logs, packet/flow counters và DNS path. **Không tắt kill switch/EDR, không bật local LAN access hay loại VPN ra khỏi default route** chỉ vì người dùng mất Internet; có thể tạo rò rỉ lưu lượng khi cơ chế bảo vệ đang làm đúng việc.

## 35. Container, WSL, VM và network namespace có thể có route khác host

Lệnh **ip route get** trong Linux host hoặc PowerShell **Find-NetRoute** trên Windows chỉ phản ánh lookup context đang xét. Một ứng dụng có thể chạy ở:
- Docker container trong namespace với route mặc định về **bridge/container gateway**.
- WSL2 hoặc virtual machine dùng NAT/virtual switch riêng.
- Kubernetes Pod có CNI overlay, service routing và network policies.
- VRF/multi-homed Linux host, per-app VPN hoặc dedicated network namespace.
- Enterprise proxy, remote desktop environment hoặc browser sandbox.

Khi đó:

~~~text
Host route get 10.40.12.20 → VPN adapter
Container route get 10.40.12.20 → eth0/container gateway
Container gateway/host NAT → VPN hoặc LAN (cần đo tiếp)
~~~

**Hai output không nhất thiết mâu thuẫn**: container có thể route tới host bridge, rồi host lại route vào VPN. Nhưng VPN client có thể chặn traffic được forward/SNAT từ guest thay vì traffic phát sinh trực tiếp trên host.

Chỉ quan sát trong đúng workload được cấp quyền. **Không chạy privileged container, sửa Docker/WSL NAT hoặc thêm route vào host** để “thử” nếu không có change approval. Nếu app lỗi nhưng host curl tốt, định danh network namespace, source NAT và egress policy của app trước.

## 36. Packet capture: phân biệt inner route và outer tunnel transport

Khi được cấp quyền thu gói tối thiểu:

~~~text
A: App source TCP socket → inner src 10.250.0.6, dst 10.40.12.20:443
B: VPN virtual interface → inner packet sau route lookup
C: Client physical NIC → outer VPN packet đến gateway public endpoint
D: VPN gateway decrypted interface → inner packet tới mạng corporate
E: Server NIC → SYN/ACK hoặc application response
F: Return packet qua server/gateway/client
~~~

Ví dụ Linux với **tên interface giả định**:

~~~bash
sudo tcpdump -i tun0 -nn -s 160 -c 150 'tcp and host 10.40.12.20 and port 443'
sudo tcpdump -i wlan0 -nn -s 160 -c 150 'udp and host 198.51.100.10 and port 51820'
~~~

Dòng thứ hai chỉ phù hợp nếu **VPN outer transport thực là UDP/51820 tới peer ấy**, không đại diện cho mọi IPsec/SSL VPN. Trên WireGuard, outer UDP packet mã hóa payload, không thể đọc TCP inner stream từ PCAP ngoài interface. Các VPN dùng TCP/TLS/ESP/UDP 4500 có bộ lọc khác.

**So 5-tuple đúng hop**: inner TCP seq/ACK không thể đối chiếu trực tiếp với outer VPN UDP sequence; NAT có thể đổi source IP:port; proxy có thể mở TCP session mới. Ghi timestamp đồng bộ, interface, direction, filter, capture dropped count và hạn chế quyền riêng tư. Nếu PCAP một chỗ không có SYN, chưa đủ chứng minh packet bị drop ở chỗ nào.

## 37. Ma trận phép thử trước, trong và sau VPN

| Test | VPN down | VPN up | Cần ghi |
| --- | --- | --- | --- |
| Truy cập VPN public gateway | Có thể có | Phải còn cho underlay | Public DNS/IP, local egress, UDP/TCP outer |
| Truy cập LAN gateway | Theo LAN policy | Tùy local-LAN exception | Route, firewall, source address |
| Resolve FQDN nội bộ | Có thể NXDOMAIN | Phải đúng theo DNS policy | A/AAAA, resolver, suffix, time |
| Route tới IP nội bộ | Có thể default LAN | Qua tunnel nếu designed split | Effective interface, table, source |
| TCP tới IP nội bộ:443 | Không mong đợi nếu private | Kết quả live | SYN, RST/timeout, TCP test |
| HTTPS tới FQDN nội bộ | Không có đường hoặc DNS | HTTP/TLS theo contract | SNI/cert/Host, status |
| Route tới IP public | LAN default | LAN hoặc VPN theo split/full | 0/0, /1, source, policy |
| HTTPS tới dịch vụ public | Theo ISP | Theo split/full policy | Proxy, external egress IP, response |
| IPv6 route/public HTTPS | Theo local IPv6 | Có thể vẫn local hoặc VPN | IPv6 ::/0, /1, firewall |
| DNS server private trong VPN | Không thể hoặc qua khác | Phải có đường DNS phù hợp | DNS query timeout vs NXDOMAIN |

Không phát sinh traffic trái chính sách khi VPN down chỉ để đi vòng kiểm soát. **So trên cùng client/app, cùng thời gian, cùng FQDN hoặc IP, method/path và family**; nếu không giữ được điều kiện, ghi rõ chênh lệch.

## 38. Bộ lệnh tối thiểu theo tầng

### Linux, nếu image/host có công cụ

~~~bash
ip -4 route get 10.40.12.20
ip -4 route get 203.0.113.80
ip -6 route show
ip rule show
resolvectl status
curl -v --connect-timeout 5 --max-time 10 https://app.corp.example.test/health
~~~

### Windows PowerShell

~~~powershell
Get-NetRoute -AddressFamily IPv4
Get-NetIPInterface -AddressFamily IPv4
Find-NetRoute -RemoteIPAddress 10.40.12.20
Get-DnsClientServerAddress
Resolve-DnsName app.corp.example.test
Test-NetConnection 10.40.12.20 -Port 443 -InformationLevel Detailed
~~~

### macOS

~~~bash
route -n get 10.40.12.20
netstat -rn -f inet6
scutil --dns
curl -v --connect-timeout 5 --max-time 10 https://app.corp.example.test/health
~~~

Các lệnh chỉ đọc hoặc thử request nhỏ; **phải thay target bằng tài nguyên thực được cấp quyền**. Nếu HTTPS dùng certificate hợp lệ cho hostname, có thể kiểm tra IP đích cụ thể **mà vẫn giữ URL hostname/SNI** bằng tính năng resolve override của curl trên phiên bản hỗ trợ, ví dụ minh họa:

~~~bash
curl -v --resolve 'app.corp.example.test:443:10.40.12.20' --connect-timeout 5 --max-time 10 https://app.corp.example.test/health
~~~

**Không dùng --insecure/-k để làm giải pháp.** Nếu curl thực dùng HTTP_PROXY/HTTPS_PROXY, override địa chỉ trong client có thể **không mang ý nghĩa mạng trực tiếp tới origin**; đọc output proxy/CONNECT và remote socket trước khi kết luận.

## 39. Tình huống A — VPN Connected nhưng client không cài pushed route

**Bối cảnh:** OpenVPN gateway có cấu hình push **10.40.0.0/16**. GUI báo Connected, client đã nhận VPN IP 10.250.0.6 nhưng **route print/ip route** không có 10.40.0.0/16. Lookup 10.40.12.20 chọn Wi-Fi default.

**Giả thuyết cần kiểm tra:** pushed option không được nhận/được lọc, profile có route-nopull, client thiếu quyền thêm route, agent xóa route hoặc lỗi khi áp dụng route sau handshake. **Không quy ngay cho VPN gateway firewall** vì packet có thể chưa đi vào tunnel.

**Đối chứng:** client route log đúng thời điểm, cấu hình server intent, installed table, effective route và kiểm tra từ một client thành công cùng profile. Chỉ sau khi tìm ra policy owner mới sửa provisioning/permission hoặc client profile; không tự thêm tuyến persistent mà không hiểu lifecycle.

## 40. Tình huống B — Vẫn còn default Wi-Fi nhưng thực tế là full tunnel

**Bối cảnh:** Windows route print có:

~~~text
0.0.0.0/0      → Wi-Fi
0.0.0.0/1      → VPN
128.0.0.0/1    → VPN
~~~

Người vận hành kết luận Internet phải đi Wi-Fi vì dòng **default 0.0.0.0/0** còn hiện diện. Người dùng báo Internet chậm sau khi bật VPN.

**Cơ chế:** hai tuyến /1 thắng /0 về độ cụ thể; public IPv4 traffic đa số được đưa vào VPN. Nếu VPN hub thiếu Internet egress/SNAT hoặc policy chặn một số đích, lỗi Internet vẫn xảy ra dù tunnel nội bộ hoạt động.

**Đối chứng:** route lookup tới vài IP public thực; kiểm tra egress proxy/NAT của VPN hub theo chính sách. Không xóa /1 nếu full tunnel là yêu cầu bảo mật.

## 41. Tình huống C — Mạng Wi-Fi tại nhà trùng dải với corporate

**Bối cảnh:** Laptop ở LAN 10.40.12.0/24, VPN route 10.40.0.0/16, app nội bộ 10.40.12.20:443. Route lookup chọn **Wi-Fi /24**, không phải tunnel /16. VPN session vẫn Connected.

**Cơ chế trực tiếp:** longest-prefix match đưa request tới LAN chồng lấn. Một local host tình cờ ở .20 có thể trả RST hoặc HTTP không mong muốn; đây là rủi ro nhầm thiết bị, không nhất thiết là lỗi certificate corporate.

**Đối chứng:** kiểm tra route get tới IP, interface, ARP/neighbor trên LAN theo phạm vi hợp pháp và đổi mạng thử được phê duyệt. **Không giảm VPN metric để ép /16 thắng /24**; thiết kế non-overlapping IP/NAT/host route có kiểm soát mới là giải pháp.

## 42. Tình huống D — Hai VPN cùng quảng bá một prefix

**Bối cảnh:** Laptop có VPN doanh nghiệp và một VPN môi trường thử nghiệm, cả hai cài **10.40.0.0/16**; công cụ route cho thấy hai routes cùng prefix qua hai interfaces. Kết quả thay đổi sau reconnect.

**Ứng viên:** metric/interface metric, policy routing, route scope, auto-metric hoặc VPN agent thay route theo kết nối mới. **Không mặc định route được add sau sẽ thắng**; kernel/OS lookup chọn theo quy tắc cụ thể.

**Đối chứng:** capture table, metric, interface index, effective route trước/sau reconnect; xác nhận chủ quyền prefix và profile precedence. Nếu một profile không được phép route mạng production, xử lý cấu hình theo MDM/VPN owner, không sửa toàn hệ thống để đạt một phép ping.

## 43. Tình huống E — Full tunnel nội bộ tốt nhưng Internet lỗi

**Bối cảnh:** Client vào được app.corp.example.test qua 10.40.12.20; Internet public HTTPS timeout sau khi bật VPN. Route lookup cho 203.0.113.80 đi tun0 do hai /1 routes.

**Giả thuyết:** VPN gateway hoặc egress proxy chưa SNAT/forward Internet, upstream firewall không cho phép nguồn VPN pool, DNS public bị policy chặn hoặc VPN full-tunnel design không có egress cho loại user này.

**Phép thử:** client DNS, route tới IP public, tunnel counters, gateway egress NAT/route/firewall, TCP SYN và response. **Không coi đây là split-DNS lỗi** nếu public DNS đã trả IP và TCP timeout. Không chuyển default Wi-Fi để né inspection nếu full tunnel bắt buộc.

## 44. Tình huống F — Mất đường underlay đến VPN public peer

**Bối cảnh:** Tunnel kết nối được, nhưng khi áp full-tunnel policy thì phiên VPN liên tục rớt. Route lookup tới peer public **198.51.100.10** cũng trả tunnel interface, hoặc client mất cơ chế policy bảo vệ peer path.

**Cơ chế ứng viên:** outer VPN packets bị định tuyến lặp vào inner tunnel; hoặc host route/policy exemption tới peer bị xóa. Không phải mọi VPN đều hiển thị static /32; một số dùng fwmark/socket binding.

**Đối chứng:** route lookup peer cùng ngữ cảnh, VPN client logs, physical NIC capture outer UDP/TCP, handshake counters và thời điểm thay route. Thay đổi exemption/route chỉ sau khi xác minh client mechanism để tránh bypass hoặc mở đường rộng ngoài policy.

## 45. Tình huống G — Tuyến đúng nhưng DNS nội bộ trả sai IP

**Bối cảnh:** VPN route 10.40.0.0/16 qua tunnel được xác minh; nhưng app.corp.example.test từ trình duyệt lại resolve thành **203.0.113.80** do DoH hoặc DNS suffix/zone configuration. Lệnh thử trực tiếp đúng 10.40.12.20 thành công.

**Cơ chế ứng viên:** split DNS/DoH/proxy DNS khác resolver corporate. **Route tới 10.40.12.20 không giải thích request mà app đang gửi tới 203.0.113.80**.

**Đối chứng:** DNS answer thật trong application, OS resolver/NRPT/scutil/resolvectl, local cache và proxy context. Nếu kiểm chứng HTTPS bằng IP, giữ hostname/SNI/cert thay vì vô hiệu xác minh TLS.

## 46. Tình huống H — Browser dùng PAC proxy còn curl đi trực tiếp

**Bối cảnh:** Browser truy cập Internet HTTPS qua corporate proxy **10.40.5.10:3128** và báo timeout; curl từ cùng laptop đến public origin thành công theo split local route. Người vận hành nghi VPN route sai đối với IP origin.

**Cơ chế ứng viên:** Browser thực kết nối tới **proxy internal IP**, không tới public origin; route lookup cho origin không đại diện cho browser socket. Proxy server có thể down, policy chặn hoặc PAC trả địa chỉ không đi được.

**Đối chứng:** effective PAC/proxy choice, browser/network logs, TCP destination, route get 10.40.5.10 và proxy logs. Đừng tắt PAC/HTTP_PROXY để chữa production nếu đây là đường bắt buộc kiểm soát Internet.

## 47. Tình huống I — IPv4 full tunnel, IPv6 ra đường khác

**Bối cảnh:** IPv4 route có **0.0.0.0/1 và 128.0.0.0/1** qua VPN; IPv6 **::/0** vẫn qua LAN. Một dịch vụ có AAAA được trình duyệt truy cập bằng IPv6, khiến public egress IP khác kỳ vọng hoặc request bị kill switch chặn.

**Cơ chế:** IPv4 và IPv6 routing/security chính sách độc lập; “IPv4 full tunnel” không chứng minh IPv6 đi tunnel. Đây có thể là thiết kế dual-stack split, một thiếu sót policy hoặc ứng dụng ưu tiên AAAA.

**Đối chứng:** DNS A/AAAA, route -4/-6 tới từng IP, app address family, IPv6 VPN profile, endpoint firewall và policy DLP. Không tự tắt IPv6 hoặc xóa DNS AAAA để che vấn đề; chuyển cho owner xác định yêu cầu bảo mật.

## 48. Tình huống J — IPsec tunnel up, traffic selector không phủ subnet đích

**Bối cảnh:** Site-to-site IKE SA Established, nhưng máy on-prem không tới được cloud subnet 10.40.12.0/24. On-prem route table chứa 10.40.0.0/16 qua tunnel. Negotiated Child SA chỉ bảo vệ **10.50.0.0/16** của phía cloud.

**Ứng viên mạnh:** packet tới 10.40.12.20 không match selector/policy, dù route trỏ đúng tunnel. Trên route-based deployments, cần xem cả interface/VTI/XFRM, Child SA selectors và các host policies.

**Đối chứng:** negotiated selectors của đúng Child SA, encrypt/decrypt counters, packet logs/drops, IPsec gateway ACL và route. Không tự mở selectors **0.0.0.0/0** trên production để thử, vì có thể kéo traffic không thuộc scope vào tunnel.

## 49. Tình huống K — Client forward đúng, server thiếu route về VPN pool

**Bối cảnh:** Laptop route 10.40.0.0/16 qua VPN, gateway log thấy inner SYN từ 10.250.0.6 tới server 10.40.12.20:443. Server capture thấy SYN và phát SYN-ACK tới **10.250.0.6:53120**, nhưng VPN gateway không nhận return.

**Cơ chế ứng viên:** server subnet/cloud router thiếu route về **10.250.0.0/24**, firewall/NVA chặn hoặc chọn wrong next hop. **Pushed route ở laptop không thể tự tạo return route ở server**.

**Bằng chứng bổ sung:** server effective route tới 10.250.0.6, cloud route table/peering/TGW association, ACL/SG, NAT state và captures hai phía. Không chốt “VPN lỗi” khi server đã gửi SYN-ACK sai đường. Sửa return route hoặc SNAT theo kiến trúc được duyệt.

## 50. Tình huống L — BGP đã nhận prefix nhưng subnet cloud chưa dùng route đó

**Bối cảnh:** Cloud VPN BGP session Established và control plane báo nhận **10.250.0.0/24** từ on-prem. Máy chủ cloud không reply được đến remote-access VPN pool.

**Giải thích:** Prefix đã nhận ở một BGP peer/chặng chưa có nghĩa **subnet route table được liên kết** hoặc route đã được propagate/selected vào FIB của server. Có thể còn route summary cạnh tranh, route table association sai, blackhole state, route filters hoặc cloud service constraints.

**Đối chứng:** advertised/received/selected routes ở từng peer, effective route của chính subnet/ENI server, route table association/propagation, next hop và packet captures. **Không sửa BGP neighbor session** khi chứng cứ cho thấy nó đã lên và vấn đề ở propagation/association.

## 51. Tình huống M — Gateway SNAT làm source CIDR khác điều firewall kỳ vọng

**Bối cảnh:** VPN gateway SNAT client pool 10.250.0.0/24 thành **10.10.0.5**, rồi gửi tới cloud app 10.40.12.20:443. Cloud firewall chỉ cho phép inbound từ 10.250.0.0/24, nên app không nhận SYN.

**Cơ chế:** server/cloud firewall đang đánh giá **source 10.10.0.5** sau SNAT, không phải virtual client IP 10.250.0.6. Một rule trông “đúng pool VPN” có thể không match actual flow.

**Đối chứng:** source IP/port trên cloud firewall/guest logs, NAT policy/state tại VPN gateway, cloud security rule scopes. Không bỏ SNAT hoặc mở mọi nguồn để thử, vì thay source identity có thể ảnh hưởng audit, return routing và ứng dụng.

## 52. Tình huống N — TLS và dữ liệu nhỏ tốt, tải lớn treo qua VPN

**Bối cảnh:** DNS nội bộ OK, lookup 10.40.12.20 chọn tunnel, TCP SYN/SYN-ACK và HTTP /health nhỏ thành công. Download 20 MiB thường timeout; packet capture cho thấy retransmission kéo dài cùng dải TCP SEQ.

**Giả thuyết:** PMTU black hole, tunnel overhead/MSS mismatch, ICMPv4 Fragmentation Needed hoặc ICMPv6 Packet Too Big bị chặn. Tuy nhiên **application rate limit, server overload, proxy timeout và loss thường** cũng có thể tạo hiện tượng lớn/nhỏ khác nhau.

**Đối chứng:** test cùng endpoint với payload nhỏ/lớn theo phê duyệt, TCP MSS, route MTU, ICMP PTB, tunnel ingress/egress captures và app/proxy latency. Chỉ điều chỉnh MTU/MSS hoặc ICMP filtering sau khi chứng minh cơ chế và đánh giá blast radius.

## 53. Tình huống O — Reconnect làm route tạm thời biến mất

**Bối cảnh:** Người dùng đi từ Wi-Fi sang hotspot, VPN reconnect thành công nhưng có khoảng **10–30 giây** không truy cập được app nội bộ. Sau đó tự hồi phục, không restart ứng dụng.

**Khả năng:** VPN client cài routes/DNS sau session establishment, route provisioning chậm, interface index thay, DNS cache chưa cập nhật, BGP/rekey/route convergence hoặc endpoint posture check đang hạn chế traffic. **Không phải mọi trạng thái Connected đều bảo đảm route đã converged ngay**.

**Đối chứng:** timestamp liên tục cho session, interface up, route table/route get, DNS answer, counters và request errors; đọc log/Events theo cửa sổ reconnect. Nếu hệ thống cần seamless roaming, đánh giá convergence và retry behavior theo SLO thay vì tăng timeout vô hạn.

## 54. Tình huống P — Site-to-site failover tunnel lên nhưng route return đi peer cũ

**Bối cảnh:** Hai IPsec tunnels HA nối on-prem và cloud. Tunnel chính rớt; tunnel dự phòng IKE/Child SA Up. Cloud route ưu tiên peer dự phòng nhưng on-prem route return vẫn trỏ peer chính hoặc firewall state chưa chuyển đúng.

**Cơ chế ứng viên:** **asymmetric routing và failover convergence**: forward/return không đi theo đường có state/SA tương thích. Một tunnel HA có trạng thái Up không đủ chứng minh prefix đang được sử dụng đồng bộ hai chiều.

**Đối chứng:** BGP best path/RIB/FIB mỗi phía, route advertisements/withdraw, failover timers, SA counters cả hai tunnels, firewall/NAT state và packet captures có timestamp. Không ép failover hoặc reset SAs diện rộng nếu chưa có maintenance approval.

## 55. Tình huống Q — VPN client dùng DNS private nhưng không có route tới DNS server

**Bối cảnh:** VPN profile đặt DNS resolver **10.50.0.53**, route chỉ cấp **10.40.0.0/16**. Client cố resolve app.corp.example.test qua 10.50.0.53 nhưng DNS query timeout. Gọi một IP nội bộ 10.40.12.20 trực tiếp có thể thành công.

**Cơ chế ứng viên:** route hoặc firewall tới **DNS server ở 10.50.0.53** thiếu; không nhất thiết DNS server down hay private record sai. Một VPN có thể đẩy DNS server nhưng **không đẩy prefix cần thiết để tới server đó**.

**Đối chứng:** route lookup tới 10.50.0.53, DNS UDP/TCP 53 packet trace, effective NRPT/systemd-resolved/scutil DNS routing và DNS server logs. Cần sửa cả route/security policy của DNS path theo owner, không đổi toàn máy sang resolver public làm mất private-zone behavior.

## 56. Tình huống R — VPN kill switch chặn Internet khi tunnel mất

**Bối cảnh:** Thiết bị doanh nghiệp đặt chính sách **require VPN**. Sau khi tunnel rớt, route table vẫn có default qua Wi-Fi nhưng browser/curl không thể truy cập Internet; ngay khi VPN lên lại thì thành công.

**Cơ chế có thể đúng thiết kế:** host firewall/EDR/kill switch **chặn cleartext egress** khi VPN không đạt posture; không phải máy “không có default gateway”. Route hiện diện không đồng nghĩa flow được security control cho phép.

**Đối chứng:** trạng thái agent, effective security policy/logs, VPN reconnection/identity failure và packet counters; báo owner nếu tunnel không lên. **Không tắt kill switch, tạo ngoại lệ firewall hay sửa default route để circumvent policy**; khôi phục đúng tunnel và đo lại theo yêu cầu bảo mật.

## 57. Những ngộ nhận gây sửa sai tầng

| Nhận định vội | Điều cần kiểm chứng |
| --- | --- |
| “VPN Connected nghĩa route đã được push thành công.” | Client có nhận/cài effective route chưa? |
| “Server push 10.40/16 nghĩa kernel sẽ dùng route đó.” | OS route table, policy và prefix cụ thể hơn |
| “Có tuyến VPN trong bảng thì packet chắc đi tunnel.” | Effective route lookup và capture đúng source |
| “Metric của /16 thấp sẽ thắng Wi-Fi /24.” | Longest-prefix match trong bảng/policy liên quan |
| “Default Wi-Fi còn nên VPN là split tunnel.” | Có 0/1 và 128/1 qua tunnel không? |
| “IPv4 full tunnel kéo theo IPv6 full tunnel.” | ::/0, ::/1 + 8000::/1 và policy IPv6 |
| “Full tunnel nghĩa không có route nào dùng LAN.” | Peer public exception, LAN, DNS/captive policy |
| “Có route nội bộ là DNS nội bộ chắc hoạt động.” | Resolver, DNS route, NRPT/split zones và UDP/TCP 53 |
| “DNS NXDOMAIN và TCP timeout đều là route lỗi.” | DNS response khác với TCP sau DNS |
| “Route tới FQDN có thể đọc như route tới một IP.” | Phân giải actual A/AAAA và route từng địa chỉ |
| “WireGuard peer push AllowedIPs từ server y như OpenVPN.” | AllowedIPs cấu hình ở peer/manager; OS route riêng |
| “WireGuard recent handshake chứng minh mạng nội bộ thông.” | Inner IP route, peer forwarding, return route |
| “IPsec IKE up nghĩa mọi subnet đã có Child SA.” | Negotiated traffic selectors/SA counters |
| “BGP Established nghĩa prefix đã cài ở cloud subnet.” | Advertised/received/selected/FIB và propagation |
| “Laptop có pushed route nên server có return route.” | Reverse route tới VPN pool hoặc SNAT address |
| “Tunnel gateway Up đồng nghĩa mọi firewall cho phép.” | ACL/SG/NSG, host firewall, app listener |
| “Default route qua VPN chắc Internet ra được.” | VPN hub NAT/proxy/Internet egress policy |
| “Một proxy request lỗi chứng minh route tới origin sai.” | Route tới **proxy socket destination** thực |
| “Trình duyệt dùng cùng DNS với nslookup/curl.” | DoH, per-app DNS, proxy/PAC và caches |
| “TCP ping đến VPN gateway chứng minh app ở cloud tốt.” | Inner data path, route, TCP app và return |
| “Traceroute hop không trả nghĩa packet mất ở hop đó.” | ICMP filtering/encapsulation; thử TCP đích |
| “SYN tới server nghĩa route return chắc đúng.” | SYN-ACK đi về đâu, NAT/firewall state |
| “SYN không thấy ở một capture chứng minh VPN drop.” | Filter/namespace/offload/capture point và drops |
| “Ping nhỏ tốt nghĩa HTTP body lớn chắc tốt.” | MTU/PMTUD, MSS, TCP retrans, L7 timeout |
| “VPN không vào được LAN nhà là route hỏng.” | Kill switch/local LAN block có thể là policy |
| “Sửa route trên host chắc sửa được container.” | WSL/VM/containers có routing namespace/NAT riêng |
| “Đổi Wi-Fi metric luôn giải quyết overlap.” | CIDR dài hơn và route policy; ưu tiên IP plan |
| “Truy cập Internet khi VPN down là phép thử vô hại.” | Có thể bypass policy; không được thực hiện trái quy định |
| “Disconnect/reconnect luôn chữa được lỗi.” | Có thể làm mất bằng chứng, restart tunnel và thay state |
| “Một HTTP 200 chứng minh tất cả luồng VPN khỏe.” | Source, path, port, IP family, tải, retries và SLO |
| “Nới route 0.0.0.0/0 chắc khắc phục VPN.” | Exposure, traffic selectors và firewall cần approval |
| “UDP/TCP behavior tương đương.” | VPN outer transport, application UDP/QUIC và state khác |

## 58. Cây quyết định chẩn đoán

~~~mermaid
flowchart TD
    A["User không truy cập được khi bật VPN"] --> B["Ghi nguồn, FQDN/IP đích, TCP/UDP, thời gian"]
    B --> C{"VPN session/control plane up?"}
    C -->|Không| D["Auth/IKE/SSL, peer underlay, endpoint policy, logs"]
    C -->|Có| E["Đọc pushed/configured routes và OS installed routes"]
    E --> F{"Route dự kiến có được cài?"}
    F -->|Không| G["Push/filter/manager/permissions/client profile"]
    F -->|Có| H["Lookup IP đích thực: source, table, interface, IPv4/v6"]
    H --> I{"Selected route đúng VPN/path?"}
    I -->|Không| J["Longest prefix, overlap, /1, metric, policy routing"]
    I -->|Có| K["Capture source/tunnel/gateway và TCP SYN"]
    K --> L{"SYN tới server hoặc peer mong muốn?"}
    L -->|Không| M["Selectors, AllowedIPs, CNI, VPN gateway, firewall, NAT"]
    L -->|Có| N{"Response quay về client?"}
    N -->|Không| O["Server listener, return route, BGP, SNAT, NVA"]
    N -->|Có| P["Kiểm tra TLS/HTTP/gRPC, proxy, PMTU, retry"]
    D --> Q["Tổng hợp bằng chứng và cơ chế"]
    G --> Q
    J --> Q
    M --> Q
    O --> Q
    P --> Q
    Q --> R["Change approval / rollback / nghiệm thu cohort từng lỗi"]
~~~

Cây này phân loại điểm điều tra, **không phải thuật toán tự động xác định root cause**. Một timeout có thể do nhiều cơ chế đồng thời. Với site-to-site, “route được push” có thể được thay bằng **BGP/static-route propagation**; với policy-based IPsec, xem thêm selectors/SA bên cạnh bảng route.

## 59. Runbook 20 bước dùng được trong incident

1. **Định nghĩa lỗi**: application nào, từ nguồn nào, FQDN/IP nào, cổng/giao thức, thời điểm, timeout hay RST/TLS/HTTP?
2. **Ghi bối cảnh client**: Windows/Linux/macOS/agent version, VPN profile, địa chỉ LAN, VPN virtual IP, IPv4/IPv6.
3. **Xác minh VPN session**: auth, peer gateway, IKE/TLS handshake, Child SA/traffic selector và tunnel counters nếu liên quan.
4. **Xác định route được cung cấp**: push options, VPN client include/exclude, WireGuard AllowedIPs, static/BGP prefixes.
5. **Đọc bảng tuyến đã cài**: IPv4, IPv6, route tables, interface indexes, gateway, metric, route flags.
6. **Tra effective route cho IP đích**: source IP, interface/next hop, policy table/mark nếu có; không chỉ xem 0/0.
7. **Tra route tới public VPN peer**: đường outer underlay phải hoạt động và không bị tunnel recursion.
8. **Kiểm tra split/full**: 0/0, 0/1 + 128/1, IPv6 ::/0 hoặc hai /1, allow/exclude prefixes và kill switch.
9. **Kiểm tra overlapping CIDRs**: LAN, VPN, containers, cloud VPC/VNet và duplicate prefixes.
10. **Kiểm tra split DNS**: A/AAAA thực, resolver, search domain/NRPT/scutil/resolvectl, DNS server route.
11. **Kiểm tra proxy/per-app behavior**: PAC, HTTP_PROXY, CONNECT, DoH, app identity/WSL/VM/container namespace.
12. **Thử TCP nhỏ đúng IP/port**: từ client từng lỗi; phân biệt DNS NXDOMAIN, refused, timeout và TLS error.
13. **Thu chứng cứ source**: route lookup và packet/counters trên logical VPN interface, tránh capture payload ngoài scope.
14. **Thu chứng cứ VPN gateway**: inner packets trước/sau decryption, policy/selector match, NAT/forwarding.
15. **Thu chứng cứ mạng trung gian**: BGP advertised/received/selected, site-to-site route propagation, firewall/NVA.
16. **Thu chứng cứ server**: effective route về source, guest firewall, app listener và SYN/SYN-ACK.
17. **Kiểm tra return path**: source IP sau SNAT, cloud subnet route, VPN client pool prefix, stateful NAT và ACL.
18. **Tách MTU và L7**: payload nhỏ/lớn, ICMP PTB, TCP retrans, TLS SNI/cert, HTTP Host/gRPC deadline.
19. **Chỉ kết luận với chứng cứ**: phân biệt “route không cài”, “route không được chọn”, “packet bị chặn” và “server không trả”.
20. **Khắc phục/kiểm chứng**: owner, least privilege, change approval, rollback, source cohort, IPv4/IPv6 và SLO sau sửa.

**Một bước kiểm chứng có thể dừng sớm** nếu đã có cơ chế rõ, ví dụ route lookup chọn LAN /24 thay vì VPN /16. Không cần capture toàn bộ đường cloud khi packet chắc chắn không rời LAN. Ngược lại, khi route lookup đúng nhưng request vẫn timeout, không tiếp tục “chỉnh metric cho đẹp”; chuyển sang dataplane và return path.

## 60. Mẫu biên bản route/VPN/hybrid có thể tái sử dụng

~~~text
Incident ID / timestamp UTC / timezone / người chịu trách nhiệm:
User-visible symptom, tỷ lệ lỗi, thời gian bắt đầu, request ID:
Client host, OS/version, VPN vendor/profile, auth mode:
VPN tunnel session, peer endpoint/IP/port, IKE/Child SA status:
Local LAN IP/CIDR/gateway, VPN virtual IP/interface:
Application source process/namespace, proxy/PAC/DoH:
FQDN và actual DNS A/AAAA, resolver/split DNS policy:
Intended VPN route prefixes/include/exclude/default:
Server pushed/configured routes and client accept/deny logs:
Client installed IPv4 and IPv6 routes, metrics, interface indexes:
Policy routing table/rules/marks/VRF nếu có:
Effective lookup tới mỗi IP đích và VPN public peer:
Split/full tunnel classification, /1 overrides, IPv6 treatment:
Overlapping LAN/cloud/container CIDRs:
DNS resolver reachability and DNS query results:
Source connection 5-tuple, protocol/port, TLS SNI/HTTP Host:
Client local/tun/outer capture locations, counters/drops:
VPN gateway decrypted ingress and egress, selector/NAT state:
BGP advertised, received, selected, installed routes at each side:
Cloud/on-prem forward route, reverse route toward VPN pool:
Firewall/SG/NACL/NVA policies match actual post-NAT source:
Server socket/app state, SYN/SYN-ACK/RST/HTTP/TLS response:
MTU/MSS, ICMP PTB, small-vs-large body comparison:
Clock synchronization, capture completeness and limitations:
Working cohort vs failing cohort; app vs shell; IPv4 vs IPv6:
Evidence that falsifies each leading hypothesis:
Direct mechanism proven vs root cause unconfirmed:
Owner, proposed minimum change, approval and rollback:
Verification of VPN security/kill switch and no policy bypass:
Post-fix request status, latency/SLO, recurrence monitoring:
~~~

### Ví dụ kết luận chưa đủ bằng chứng

> “Client VPN nhận IP 10.250.0.6 và route lookup tới 10.40.12.20 chọn tunnel. TCP SYN đã được quan sát tại interface VPN nhưng chưa có capture tại gateway hay server. Chưa đủ cơ sở quy lỗi BGP, SG hoặc VPN concentrator. Cần đối chiếu selector/counters tại gateway, routes/ACL ở mạng đích và return path trước khi sửa định tuyến.”

### Ví dụ route không được chọn

> “Trong cửa sổ lỗi, client có 10.40.0.0/16 qua VPN và 10.40.12.0/24 on-link Wi-Fi. Route lookup cho app 10.40.12.20 chọn Wi-Fi /24; capture tại LAN cho thấy client phát ARP thay vì inner SYN qua VPN. Cơ chế trực tiếp là CIDR overlap/longest-prefix match, không phải server đích từ chối kết nối. Cần phương án địa chỉ hoặc policy route theo thiết kế, không đổi metric /16 tùy tiện.”

### Ví dụ route đúng nhưng return path thiếu

> “Client 10.250.0.6 được route qua VPN; VPN gateway và server đều thấy SYN tới 10.40.12.20:443. Server trả SYN-ACK về 10.250.0.6, nhưng effective route tại subnet server trỏ default egress không qua VPN gateway; không thấy SYN-ACK ở gateway. Cơ chế đã khoanh ở return routing của cloud subnet. Cần xác minh BGP/route table association và firewall trước khi phê duyệt sửa reverse route.”

## 61. Biện pháp sửa đúng tầng và nghiệm thu an toàn

| Cơ chế đã xác minh | Hướng xử lý theo owner | Rủi ro nếu sửa sai |
| --- | --- | --- |
| VPN server cung cấp thiếu prefix | Sửa đúng include route/push profile, client policy | Quảng bá thừa subnet nhạy cảm |
| Client từ chối pushed route | Sửa agent/profile/permissions theo MDM | Phá posture/kill switch |
| Longest-prefix overlap với LAN | Thiết kế non-overlapping CIDR, mapping NAT hoặc route policy có kiểm soát | Mất truy cập thiết bị LAN hoặc định tuyến nhầm |
| Hai VPN cùng prefix | Thiết lập route/policy precedence theo owner | Traffic đi tunnel thuộc tenant khác |
| Full-tunnel default nhưng VPN hub thiếu egress | Sửa egress NAT/proxy/route/firewall tại hub | Tạo Internet breakout trái compliance |
| Outer VPN peer bị route recursion | Phục hồi underlay peer exemption theo client design | Rò rỉ traffic khác khỏi VPN |
| Split DNS trả sai IP | Sửa resolver/zone/NRPT/suffix/DoH policy | Lộ private DNS, ứng dụng gọi nhầm endpoint |
| PAC proxy path không reachable | Sửa proxy/route tới proxy và auth policy | Bypass web inspection |
| IPv6 route/policy không đồng bộ | Đồng bộ IPv6 tunnel routes/firewall hoặc policy chặn có chủ đích | IPv6 leak hay mất connectivity |
| IPsec selector không phủ subnet | Đồng bộ traffic selectors và routes trong SA đúng | Mở rộng crypto domain vượt quyền |
| Cloud BGP received nhưng không installed | Sửa filter/propagation/route association | Ảnh hưởng nhiều VPC/VNet/prefixes |
| Return route tới VPN pool thiếu | Cài route chính xác hoặc SNAT được phê duyệt | Blackhole routing/asymmetric state |
| SNAT làm source không match firewall | Sửa scope theo actual source và design NAT | Mất source identity hoặc mở quyền |
| PMTU black hole | Cho phép ICMP PTB phù hợp, chỉnh MTU/MSS theo test | Giảm throughput/ảnh hưởng nhiều workloads |
| CNI/host firewall chặn app forwarded traffic | Sửa policy tối thiểu đúng namespace/identity | Lateral access, bỏ qua enforcement |
| Kill switch chặn Internet khi VPN rớt | Sửa nguyên nhân session; giữ policy bảo vệ | VPN bypass/data leak |

### Các thao tác không phải phép thử chẩn đoán mặc định

**Không** thực hiện **route add/delete/change**, **Set-VpnConnection**, sửa AllowedIPs/PeerAuthentication, hạ IPsec encryption, tắt firewall/EDR/kill switch, flush IPsec SAs/NAT state, khởi động lại VPN gateway hoặc toàn bộ cloud router khi chưa được phê duyệt. Các thay đổi này **có thể ngắt nhiều users, mở luồng ngoài VPN, làm mất chứng cứ incident và thay topology**.

Nếu cấu hình VPN được quản lý qua **MDM, IaC, GitOps, central firewall policy hoặc SD-WAN controller**, bản sửa cần đi vào **nguồn sự thật** và được triển khai theo quy trình; sửa trực tiếp một endpoint có thể bị ghi đè sau reconnect.

### Bộ tiêu chí nghiệm thu

1. **Route provisioning:** prefix/default route đúng policy, được cài và vẫn tồn tại sau reconnect.
2. **Effective route:** các IP nội bộ thực chọn VPN interface; public IP theo split/full policy; peer public đi underlay đúng cách.
3. **IPv4 và IPv6:** mỗi IP family có route/policy hợp lệ; không còn DNS/IPv6 leak trái chính sách.
4. **DNS:** tên nội bộ resolve đúng private IP bằng resolver theo split DNS; DNS server có route tới được.
5. **Forward và return:** SYN/SYN-ACK được quan sát tại các điểm cần thiết, NAT/ACL/BGP return path nhất quán.
6. **Application:** TLS certificate/SNI, HTTP Host/gRPC status, tải nhỏ/lớn và latency đạt SLO.
7. **Security:** kill switch, full tunnel egress inspection, policy segmentation và least privilege vẫn còn hiệu lực.
8. **Độ bền:** roaming, tunnel rekey/failover, reconnect và Pod/VM rollout không tái tạo lỗi.
9. **User acceptance:** nguồn từng gặp lỗi thử lại đúng FQDN/port, method, network và trạng thái thực.
10. **Rollback:** người quản lý có cách quay lại cấu hình trước nếu tỷ lệ lỗi hoặc tác dụng phụ tăng.

## 62. Bài tự luyện và gợi ý đáp án

### Bài 1 — VPN Connected có bảo đảm route không?

GUI VPN báo Connected nhưng Windows route print không có 10.40.0.0/16, và lookup 10.40.12.20 chọn Wi-Fi. Có đủ cơ sở kết luận server ứng dụng chết không?

**Gợi ý:** không. Trước hết kiểm tra **route provisioning/client accept/install**; packet có thể chưa vào VPN. Đọc log pushed options/profile, effective route và client error.

### Bài 2 — Longest prefix hay metric?

Route VPN 10.40.0.0/16 metric 5; LAN connected 10.40.12.0/24 metric 100. Đích 10.40.12.20 chọn route nào trong cùng bảng nếu cả hai hợp lệ?

**Gợi ý:** thường **LAN /24**, vì prefix dài hơn /16. Không sửa bằng cách giảm metric /16 mà không giải quyết overlap.

### Bài 3 — Hai tuyến /1 có tác dụng gì?

Route table còn default 0.0.0.0/0 qua Wi-Fi, nhưng có 0.0.0.0/1 và 128.0.0.0/1 qua VPN. Có thể khẳng định IPv4 Internet đi Wi-Fi không?

**Gợi ý:** không. Hai /1 cùng bao phủ IPv4 và **cụ thể hơn /0**, nên đa số public IPv4 đi VPN nếu không có route/policy khác.

### Bài 4 — IPv4 full tunnel và IPv6

Client có hai /1 IPv4 qua VPN, còn IPv6 ::/0 qua Wi-Fi. Có thể nói tất cả Internet đều được mã hóa bởi tunnel không?

**Gợi ý:** không. IPv6 route độc lập; cần đo actual AAAA route, kill switch và IPv6 security policy.

### Bài 5 — Windows route profile khác effective route

Get-VpnConnectionRoute hiển thị tuyến corporate, nhưng Find-NetRoute tới IP corporate chọn interface khác. Nên tin output nào khi đánh giá luồng hiện tại?

**Gợi ý:** **effective route lookup** cho IP/source/context thực là bằng chứng chính về quyết định chuyển tiếp. Route profile chỉ là cấu hình/intent; giải thích lý do chúng lệch.

### Bài 6 — Windows NextHop 0.0.0.0

Windows Get-NetRoute hiện corporate prefix có NextHop=0.0.0.0 và interface là VPN. Có nghĩa client cố gửi packet tới gateway IP 0.0.0.0 không?

**Gợi ý:** không. Trong route, next hop 0.0.0.0 có thể biểu thị **on-link/direct interface**, cần xem interface index/route context.

### Bài 7 — Linux policy routing

ip route show main có VPN /16, nhưng ứng dụng chạy với fwmark được ip rule chuyển qua table riêng và ra Wi-Fi. Có thể khẳng định route main đủ chứng minh app đi VPN không?

**Gợi ý:** không. Cần **ip rule show, route tables all và lookup theo source/mark/context**; đồng thời kiểm tra actual app socket/flow.

### Bài 8 — macOS utun đổi số

Sau reconnect, interface VPN đổi từ utun3 sang utun5, route get tới app vẫn chọn utun5 và TCP tốt. Có cần kết luận VPN cấu hình sai vì tên interface đổi?

**Gợi ý:** không. Số utun có thể đổi theo lifecycle; quan trọng effective route/identity và TCP outcome.

### Bài 9 — OpenVPN push không hiệu lực

OpenVPN server push 10.40.0.0/16, nhưng client cấu hình route-nopull và không cài route ấy. Có phải lỗi CNI cloud không?

**Gợi ý:** chưa. Cần xem **client routing policy/push acceptance** và owner; không đổi cloud CNI trước khi gói được route vào tunnel.

### Bài 10 — WireGuard AllowedIPs

WireGuard peer AllowedIPs=10.40.0.0/16 và latest handshake gần đây. Đủ kết luận máy khách tới 10.40.12.20 thành công chưa?

**Gợi ý:** không. Kiểm tra **OS effective route**, peer cryptokey selection, gateway forwarding, return path và firewall, không coi handshake là app-level health.

### Bài 11 — Policy-based IPsec selector

IPsec route tới 10.40.12.20 qua tunnel nhưng negotiated remote selector chỉ 10.50.0.0/16. Cần kiểm tra gì?

**Gợi ý:** actual **Child SA traffic selectors/policy matching**; route đúng không chứng minh packet được IPsec bảo vệ.

### Bài 12 — BGP Established

BGP session cloud/on-prem Established, received 10.250.0.0/24, nhưng cloud subnet server không có route về pool ấy. Đây có mâu thuẫn không?

**Gợi ý:** không. Received BGP prefix chưa bảo đảm **selected/installed/propagated** vào route table phù hợp; kiểm tra FIB và association.

### Bài 13 — Pushed route không tạo return route

Client có route VPN tới 10.40.12.20 và server thấy SYN nhưng SYN-ACK quay ra Internet default khác gateway. Lỗi nằm ở chiều nào?

**Gợi ý:** **return route/routing asymmetry** ở server/cloud/on-prem, không thể giải bằng chỉ thêm route trên client.

### Bài 14 — Server thấy source khác VPN pool

Client 10.250.0.6 tới server, nhưng server log thấy source 10.10.0.5. Có phải packet bị giả mạo không?

**Gợi ý:** chưa. Có thể là **SNAT tại VPN gateway/proxy**. Kiểm tra mapping source trước/sau NAT rồi so firewall policy với actual tuple.

### Bài 15 — VPN public peer route bị loop

Sau khi cài full tunnel, route tới public peer IP cũng bị chọn vào tunnel và phiên bị ngắt. Giả thuyết nào cần kiểm tra?

**Gợi ý:** thiếu hoặc lỗi **underlay peer route / socket fwmark exception**. Cần xem VPN client mechanism và route lookup/capture outer packet trước khi sửa.

### Bài 16 — DNS server nằm ngoài prefix VPN

VPN split có route 10.40.0.0/16, DNS resolver VPN là 10.50.0.53. App FQDN nội bộ không resolve, nhưng direct TCP tới 10.40.12.20 được. Bạn nghi chặng nào?

**Gợi ý:** đường tới **DNS resolver 10.50.0.53**, gồm route, VPN policy, UDP/TCP 53 và server health. Không đổi DNS public để che lỗi private zone.

### Bài 17 — PAC proxy thay destination

Browser gọi https://partner.example.test nhưng PAC dùng proxy 10.40.5.10:3128. Khi phân tích TCP socket của browser, phải route lookup địa chỉ nào trước?

**Gợi ý:** **10.40.5.10**, vì đó là actual TCP destination mà browser kết nối; origin public có thể được proxy truy cập thay.

### Bài 18 — DoH trả IP khác VPN DNS

Windows Resolve-DnsName từ OS trả app corporate 10.40.12.20, nhưng browser bật DoH trả IP public và TLS hostname mismatch. Có thể gọi VPN route hỏng không?

**Gợi ý:** chưa. Phải so **app DNS/proxy behavior, FQDN→IP** và Host/SNI. Route VPN tới 10.40.12.20 đúng không chứng minh browser dùng IP đó.

### Bài 19 — Split tunnel policy vs kill switch

VPN rớt, Wi-Fi default route còn, nhưng Internet không thể mở. Đây có chắc là lỗi OS route?

**Gợi ý:** không. **Kill switch/EDR/device posture policy** có thể chặn egress đúng thiết kế; không bypass policy để thử.

### Bài 20 — Traceroute dấu sao

Traceroute tới 10.40.12.20 có hai hop giữa hiển thị dấu sao, nhưng HTTPS endpoint hoàn tất. Dấu sao có chứng minh hai hop làm mất tất cả traffic?

**Gợi ý:** không. ICMP TTL/Time Exceeded có thể bị lọc hoặc ẩn bởi VPN/cloud. Dùng TCP/app outcome và path-specific logs.

### Bài 21 — PMTU black hole

VPN route lookup đúng, TCP handshake OK, GET nhỏ 200 nhưng response lớn bị treo và TCP retrans cùng byte range. Nên nghi điều gì?

**Gợi ý:** **PMTU/MSS/ICMP PTB hoặc tunnel overhead** là ứng viên mạnh; cũng cần loại trừ proxy timeout/app bottleneck. Không sửa route DNS khi chúng đã được chứng minh.

### Bài 22 — Source và destination trước/sau NAT

Server thấy source sau VPN gateway SNAT là 10.10.0.5 nhưng firewall chỉ Allow 10.250.0.0/24. Có thể thiếu rule gì?

**Gợi ý:** firewall đang đánh giá **10.10.0.5** chứ không phải pool gốc; cần đúng policy/NAT ownership, không mở mọi nguồn để thử.

### Bài 23 — Dual tunnel failover

Primary VPN tunnel Down, secondary Up, nhưng cloud forward chọn secondary còn on-prem return route trỏ primary. Một số TCP sessions timeout. Nghi cơ chế nào?

**Gợi ý:** **asymmetric routing / BGP convergence / stateful inspection** không đồng bộ hai chiều. Xem FIB/SA counters/captures của cả hai tunnels, không chỉ GUI Up.

### Bài 24 — Metric so với source policy

Hai routes /16 cùng prefix qua VPN A và VPN B; app có policy dựa trên UID/mark. Có thể dùng cột route metric trong main table để khẳng định app chọn VPN A không?

**Gợi ý:** không. **Policy routing/source marks** có thể chọn bảng khác trước. Ghi context app và route lookup phù hợp.

### Bài 25 — Container/WSL không giống host

Windows host Test-NetConnection tới app nội bộ thành công qua VPN, nhưng WSL2 curl timeout; WSL có default route qua virtual gateway. Có đủ cơ sở nói VPN server chưa push route không?

**Gợi ý:** chưa. Host đã đi được; điều tra **WSL virtual networking, forwarded traffic/SNAT, VPN client policy và route từ namespace của WSL**, không tự thay Windows global default route.

### Bài 26 — Bằng chứng một chiều

Tại laptop, tcpdump tunnel thấy TCP SYN tới 10.40.12.20:443, nhưng không thấy SYN-ACK. Có thể kết luận gateway đã drop SYN không?

**Gợi ý:** chưa. SYN có thể đi tới server; đường về có thể lỗi, hoặc capture filter/point không đầy đủ. Cần gateway/server packet evidence và reverse route.

### Bài 27 — Nghiệm thu full tunnel

Sau chỉnh VPN gateway egress, ứng dụng nội bộ và public HTTPS đều thành công. Hai kiểm tra bảo mật nào vẫn phải làm?

**Gợi ý:** xác nhận **IPv4/IPv6 egress theo chính sách** và **kill switch/exceptions không tạo bypass trái phép**; kiểm tra return path, DNS private và nguồn trước đó lỗi, không chỉ trang test công khai.

### Bài 28 — Viết kết luận có giới hạn chứng cứ

Client nhận 10.40.0.0/16 qua VPN, route lookup đúng tunnel và VPN Tx byte counter tăng khi curl 10.40.12.20:443 timeout. Chưa có gateway/server capture, return route hoặc firewall logs. Hãy viết kết luận.

**Gợi ý:** “Route đã được cài và effective lookup chọn tunnel trong context thử; có traffic Tx trên interface nhưng **chưa chứng minh SYN tới server hoặc response trở về**. Không đủ cơ sở quy lỗi server, BGP, SG hay IPsec. Cần đối chiếu gateway decrypted flow, selectors/counters theo peer, server SYN/SYN-ACK, reverse routing và security policies trước khi can thiệp.”

## 63. Ghi nhớ

**VPN Connected không đồng nghĩa mọi subnet có thể truy cập.** Hãy phân biệt ba trạng thái: **route được cấu hình/push**, **route đã cài** và **effective route được kernel chọn cho IP/source/app thực**. Trong split tunnel, chỉ prefixes được định nghĩa đi VPN; trong full tunnel, IPv4 default có thể được **0.0.0.0/1 + 128.0.0.0/1** che phủ dù Wi-Fi default /0 vẫn còn. **Longest-prefix match thường thắng metric trong cùng routing table**, còn policy routing, per-app rules, IP family và proxy có thể làm kết quả khác lệnh shell.

**Đường đi và đường về phải được kiểm tra riêng**: client route, VPN gateway, IPsec traffic selectors, BGP/static route propagation, subnet/cloud routing, SNAT, firewall và server route về VPN client pool. Một **tunnel Established/BGP Established/route print có prefix** không thay thế TCP SYN/SYN-ACK và packet evidence. Nếu DNS trả sai IP hoặc browser đi qua proxy, phải sửa đúng **DNS/PAC/actual destination**, không thêm route theo phỏng đoán. Nếu TCP đã kết nối nhưng TLS/HTTP/gRPC hoặc payload lớn thất bại, chuyển sang **SNI, cert, Host, application logs, PMTU/MSS** và timeout tương ứng.

**Không vô hiệu kill switch, security inspection, IPv6 policy, IPsec selectors hoặc tự chỉnh default route để thử.** Chỉ đề xuất thay đổi tối thiểu khi đã xác minh cơ chế, đúng người sở hữu, có phê duyệt, rollback và nghiệm thu từ **chính nguồn từng gặp lỗi** trên đúng FQDN/IP, IPv4/IPv6, transport, tải và SLO.
