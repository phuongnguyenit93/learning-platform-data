# Kiểm tra địa chỉ, gateway, DNS và adapter thực dùng

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

- Xác định **adapter đang phục vụ một kết nối cụ thể** trên Windows khi đồng thời có Ethernet, Wi-Fi, VPN, Hyper-V, WSL và các adapter ảo.
- Đọc IPv4/IPv6 address, prefix/subnet mask, nguồn cấp DHCP/SLAAC/static, default gateway, DNS servers, interface index và trạng thái địa chỉ.
- Giải thích cách Windows chọn route theo **longest-prefix match**, metric và interface, sau đó xác minh địa chỉ nguồn và next hop thay vì đoán từ adapter đang Up.
- Phân biệt DNS cấu hình trên adapter với **DNS resolver thực sự** được Windows, VPN, NRPT, proxy hoặc ứng dụng sử dụng.
- Dùng PowerShell, Command Prompt, packet capture và log để phân biệt lỗi DNS, thiếu route, gateway, TCP, TLS và HTTP.
- Lập chứng cứ nguồn–đích–giao thức–cổng–thời điểm và đề xuất phép thử tiếp theo **mà không reset mạng hay chỉnh DNS/route theo phỏng đoán**.

Bài thuộc chương **Chẩn đoán Windows** của mô-đun **NETWORK_TROUBLESHOOTING**. Phạm vi mô-đun: rèn quy trình tìm nguyên nhân mạng từ triệu chứng/phạm vi ảnh hưởng qua DNS, IP, routing, TCP, TLS và HTTP, bằng số liệu, packet capture và log.

> **Ví dụ có kiểm soát:** `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là các khối địa chỉ dùng cho tài liệu. `api.example.test`, `intranet.corp.example.test` là FQDN giả định. Khi thực hành, chỉ dùng đích thực được cho phép, không thử tới địa chỉ tài liệu như dịch vụ đang tồn tại.

## 1. Tại sao không thể chỉ hỏi “máy đang dùng Wi-Fi hay Ethernet?”

Một laptop Windows có thể đồng thời hiển thị:

~~~text
Windows laptop
├── Ethernet              192.0.2.47/24     GW 192.0.2.1
├── Wi-Fi                 198.51.100.27/24  GW 198.51.100.1
├── VPN A                 10.80.7.12/32     Route 10.40.0.0/16
├── vEthernet (Hyper-V)   172.20.16.1/20    Mạng ảo
└── IPv6                  fe80::... + GUA/ULA trên một số NIC
~~~

Cả Ethernet và Wi-Fi có thể đang `Up`, nhưng kết nối đến `203.0.113.20` có thể đi Ethernet, còn kết nối đến `10.40.5.20` đi qua VPN. Một browser dùng proxy có thể chỉ kết nối đến proxy, còn proxy mới gửi TCP tới origin. Do đó **trạng thái connected hoặc một địa chỉ IP được cấu hình chưa cho biết đường thực mà ứng dụng đã đi**.

Cần trả lời bốn câu hỏi độc lập:

1. **Adapter nào hiện có và còn link?** `Get-NetAdapter`.
2. **Địa chỉ, gateway và DNS nào gắn với từng adapter?** `Get-NetIPConfiguration`, `Get-NetIPAddress`, `Get-DnsClientServerAddress`.
3. **Đối với IP đích cụ thể, route dự kiến chọn adapter/source/next hop nào?** `Get-NetRoute`, `Find-NetRoute`, `Test-NetConnection`.
4. **Socket/ứng dụng thực chọn local IP và remote IP nào?** `Get-NetTCPConnection`, application/proxy log và capture khi được phép.

~~~text
FQDN -> DNS policy/cache -> A/AAAA -> IP đích ứng dụng chọn
                                           |
                                           v
                           Route + source IP + adapter
                                           |
                                           v
                          ARP/ND + gateway + TCP/UDP
                                           |
                                           v
                                    TLS / HTTP / gRPC
~~~

Nếu DNS phân giải đúng mà TCP không route được, việc sửa DNS chưa giải quyết vấn đề. Nếu TCP kết nối được nhưng HTTP 403, lớp IP/TCP đã qua ít nhất một số bước; cần chuyển sang xác thực, WAF và ứng dụng.

## 2. Chuẩn hóa triệu chứng và phạm vi trước khi đo

Thay vì ghi “VPN hỏng” hoặc “máy không có mạng”, hãy nêu rõ:

> “Lúc 10:23–10:26 từ laptop Windows có Ethernet và VPN A bật, `https://intranet.corp.example.test:443/health` bị connect timeout. Cần xác định DNS A/AAAA, route/source/interface và TCP SYN của đích thực. Máy khác cùng VPN có hoạt động hay không chưa xác minh.”

| Thông tin | Giá trị ví dụ | Mục đích |
| --- | --- | --- |
| Máy và user context | `win-client-07` | Biết phiên làm việc/VPN profile thực. |
| Nguồn dự kiến | `10.80.7.12` hoặc chưa xác minh | Không suy source từ việc VPN đang Up. |
| Tên đích | `intranet.corp.example.test` | Kiểm tra resolver/suffix/NRPT. |
| IP đích | `10.40.5.20` | Kiểm tra route tới IP cụ thể. |
| Giao thức và cổng | TCP/443 | Không nhầm HTTP với ping ICMP. |
| Thời gian | `2026-12-08T10:23:00+07:00` | So VPN/Windows/server logs. |
| Lỗi | Timeout, refused, DNS NXDOMAIN, TLS, HTTP 502... | Chỉ ra lớp cần phân tích. |
| Phạm vi | Một máy/một SSID/một VPN pool? | Khoanh vùng sự cố cá nhân hay mạng chung. |

Lấy cả **một phép thử cùng thời điểm đến đích đang tốt** khi được phép làm đối chứng. Đừng dùng ảnh chụp cấu hình sau reconnect làm bằng chứng chắc chắn cho trạng thái trước reconnect.

**Các lệnh trong bài chủ yếu chỉ đọc.** Không tự chạy `ipconfig /release`, `ipconfig /renew`, `ipconfig /flushdns`, `netsh winsock reset`, `route add`, `Set-NetIPInterface` hoặc `Set-DnsClientServerAddress` như “bước chuẩn”: chúng thay đổi trạng thái, có thể làm mất bằng chứng hoặc ngắt kết nối VPN/session. Nếu cần thay đổi phải có owner, approval, baseline, phương án rollback.

## 3. Liệt kê adapter, index và trạng thái kết nối

### 3.1. PowerShell: adapter nhìn thấy và adapter ẩn

~~~powershell
Get-Date -Format o
Get-NetAdapter | Sort-Object ifIndex | Select-Object Name,InterfaceDescription,ifIndex,Status,LinkSpeed,MacAddress
~~~

Ví dụ giả định:

~~~text
Name                  ifIndex    Status    LinkSpeed
Ethernet                 7       Up        1 Gbps
Wi-Fi                   14       Up        866 Mbps
VPN A                   28       Up        1 Gbps (virtual)
vEthernet (Default)      36       Up        10 Gbps (virtual)
~~~

LinkSpeed của adapter VPN hoặc ảo có thể là giá trị driver công bố, **không phải thông lượng end-to-end của VPN**. `Status=Up` nghĩa driver/interface đang Up, không bảo đảm có DNS/route/gateway phù hợp.

Khi cần tìm interface không hiển thị ở danh sách mặc định:

~~~powershell
Get-NetAdapter -IncludeHidden | Select-Object Name,InterfaceDescription,ifIndex,Status
~~~

Tên `Ethernet` hoặc `Wi-Fi` là alias ở host; có thể khác giữa các máy. `ifIndex` giúp nối dữ liệu route và IP theo interface, nhưng là **định danh cục bộ** có thể thay khi adapter cài lại. Không copy index từ host khác.

### 3.2. Network connection profile

~~~powershell
Get-NetConnectionProfile | Select-Object InterfaceAlias,InterfaceIndex,NetworkCategory,IPv4Connectivity,IPv6Connectivity
~~~

`NetworkCategory` (Public/Private/DomainAuthenticated...) có thể ảnh hưởng firewall profile. `IPv4Connectivity`/`IPv6Connectivity` là đánh giá của Windows, không chứng minh TLS/HTTP đến một endpoint cụ thể hoạt động. Endpoint kiểm tra kết nối của Windows có thể bị firewall chặn trong khi dịch vụ nội bộ vẫn truy cập được.

### 3.3. Command Prompt: ipconfig /all

~~~cmd
ipconfig /all
~~~

Trong **từng adapter**, tìm: Description, Physical Address, Media State, DHCP Enabled, IPv4/IPv6 Address, Subnet Mask, Prefix, Default Gateway, DNS Servers, Connection-specific DNS Suffix, DHCP Server và thời điểm Lease Obtained/Expires nếu có.

**Cạm bẫy:** Output có thể chứa adapter ảo, VPN, Bluetooth hoặc adapter disconnected. DNS server xuất hiện đầu tiên trong toàn bộ kết quả **không chắc** là DNS server Windows đang dùng cho hostname lỗi. Phải ghi cùng interface name và xét policy.

## 4. Kiểm tra địa chỉ IPv4/IPv6 và prefix

### 4.1. Get-NetIPConfiguration

~~~powershell
Get-NetIPConfiguration -All
Get-NetIPConfiguration -InterfaceAlias "Ethernet"
Get-NetIPConfiguration -InterfaceAlias "VPN A"
~~~

Chú ý `IPv4Address`, `IPv6Address`, `IPv4DefaultGateway`, `IPv6DefaultGateway`, `DNSServer` và InterfaceAlias/InterfaceIndex. Một adapter VPN dạng point-to-point có thể có IP /32, không nhất thiết có gateway hiển thị giống Ethernet; route do VPN client tạo vẫn có thể hợp lệ.

### 4.2. Chi tiết nguồn cấp và trạng thái địa chỉ

~~~powershell
Get-NetIPAddress | Sort-Object InterfaceIndex,AddressFamily,IPAddress | Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,IPAddress,PrefixLength,PrefixOrigin,SuffixOrigin,AddressState,ValidLifetime,PreferredLifetime
~~~

| Trường | Cách diễn giải |
| --- | --- |
| `IPAddress`, `PrefixLength` | IPv4/IPv6 và prefix được gán trên interface. |
| `InterfaceAlias`, `InterfaceIndex` | Địa chỉ nằm trên adapter nào. |
| `PrefixOrigin`, `SuffixOrigin` | Nguồn thông tin prefix/identifier: static, DHCP, RA... theo OS. |
| `AddressState` | Có thể preferred/tentative/deprecated/duplicate theo trạng thái. |
| `ValidLifetime` / `PreferredLifetime` | Thời hạn địa chỉ còn hợp lệ/ưu tiên, đặc biệt IPv6. |

Máy có thể có nhiều IP trên một adapter; một địa chỉ Preferred **không bảo đảm** ứng dụng chọn nó. Lựa chọn IP nguồn còn tùy destination, route, source address policy, socket binding, proxy và compartment.

### 4.3. Prefix quyết định on-link hay routed

~~~text
Client:          192.0.2.47/24
Default GW:      192.0.2.1
Peer cùng /24:   192.0.2.80
Server ngoài /24:198.51.100.20
~~~

Với địa chỉ `192.0.2.80` trên cùng prefix, host có thể ARP để gửi trực tiếp; với `198.51.100.20` phải có route ngoài prefix (default hoặc route cụ thể). Prefix sai có thể khiến Windows coi một server ngoài link là on-link và ARP sai hướng. **Không tự đổi mask** khi chưa đối chiếu thiết kế subnet/DHCP.

### 4.4. IPv4 169.254 và DHCP

Ví dụ:

~~~text
Autoconfiguration IPv4 Address : 169.254.72.19
Subnet Mask                  : 255.255.0.0
Default Gateway              : (trống)
~~~

`169.254.0.0/16` là IPv4 link-local/APIPA. Trong nhiều mạng doanh nghiệp nó gợi ý host không nhận lease DHCP khi đang cần DHCP; nhưng cũng có thể được dùng **có chủ đích trên một link**. Phải kiểm tra `DHCP Enabled`, lease history, DHCP server/relay, VLAN/SSID/link-state, log và đối chứng host cùng phân đoạn. Không mặc định “DHCP server hỏng” chỉ từ một APIPA.

Chưa vội chạy `ipconfig /release` và `/renew`: chúng có thể làm mất IP hiện tại, ngắt phiên và che trạng thái lỗi cũ.

### 4.5. IPv6 link-local, ULA, GUA và loopback

| Tiền tố | Ý nghĩa | Khi chẩn đoán |
| --- | --- | --- |
| `127.0.0.1` / `::1` | Loopback | Chỉ nói về chính máy. |
| `169.254.0.0/16` | IPv4 link-local | Không phải IPv4 routed qua gateway thông thường. |
| `fe80::/10` | IPv6 link-local | Chỉ phạm vi link; nhiều NIC cần zone/interface. |
| `fc00::/7` (thường `fd...`) | IPv6 ULA | Có thể route nội bộ, không phải public Internet address. |
| GUA IPv6 | Ví dụ tài liệu `2001:db8:10:20::47` | Có địa chỉ chưa đủ chứng minh có default route/return path. |

IPv6 link-local có thể tự tạo trên adapter, nhưng không có nghĩa IPv6 routed ra ngoài đã hoạt động. Một số môi trường dùng IPv6 temporary/privacy addresses; IP nguồn của các kết nối mới có thể thay khi lifetime/policy thay.

## 5. Kiểm tra gateway, route và metric

### 5.1. Liệt kê route IPv4/IPv6

~~~powershell
Get-NetRoute -AddressFamily IPv4 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric
Get-NetRoute -AddressFamily IPv6 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric
~~~

Command Prompt:

~~~cmd
route print -4
route print -6
~~~

Ý nghĩa:

- `DestinationPrefix=0.0.0.0/0` hoặc `::/0` là default route theo IP family.
- Route cụ thể tới một prefix có thể đi qua VPN dù default route dùng Ethernet.
- `NextHop` là router/gateway hoặc biểu diễn on-link theo OS.
- `InterfaceIndex`/`InterfaceAlias` chỉ ra adapter liên quan.
- `RouteMetric` là một phần trong lựa chọn tuyến, không phải con số duy nhất.

### 5.2. Longest-prefix match trước default metric

Giả sử:

~~~text
DestinationPrefix    NextHop         Adapter     RouteMetric
0.0.0.0/0            192.0.2.1       Ethernet       20
0.0.0.0/0            198.51.100.1    Wi-Fi          40
10.40.0.0/16         10.80.7.1       VPN A           5
10.40.5.20/32        10.80.7.2       VPN A          12
~~~

- Đến `203.0.113.20`: route cụ thể không khớp, xét default routes.
- Đến `10.40.8.10`: route `/16` cụ thể hơn default.
- Đến `10.40.5.20`: route `/32` cụ thể hơn `/16`.
- Khi các route cùng prefix cạnh tranh, Windows cân nhắc metric và policy/availability tương ứng.

**Không kết luận** Ethernet luôn thắng chỉ vì default route metric nhìn thấp; nếu destination nằm trong prefix VPN, route VPN cụ thể hơn.

### 5.3. Interface metric và automatic metric

~~~powershell
Get-NetIPInterface -AddressFamily IPv4 | Select-Object InterfaceAlias,InterfaceIndex,ConnectionState,AutomaticMetric,InterfaceMetric
Get-NetIPInterface -AddressFamily IPv6 | Select-Object InterfaceAlias,InterfaceIndex,ConnectionState,AutomaticMetric,InterfaceMetric
~~~

Windows có thể tính interface metric tự động dựa trên khả năng/tốc độ. Khi so các route cùng prefix, phải xét route metric, interface metric và route policy. Không dựa vào `RouteMetric` của một dòng rồi tự chỉnh `InterfaceMetric`; sai metric có thể làm hỏng split tunnel, truy cập mạng quản trị và DNS reachability.

### 5.4. Hỏi Windows sẽ chọn route tới đúng IP nào

~~~powershell
Find-NetRoute -RemoteIPAddress 203.0.113.20
~~~

Kết quả trên các Windows hỗ trợ NetTCPIP module giúp xem route/source/interface dự kiến. Một biến thể chẩn đoán định tuyến trên hệ có hỗ trợ:

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed
~~~

**Giới hạn:** route lookup trong shell không chứng minh app thật dùng cùng route: app có thể bind IP, đi proxy, ở compartment/container khác hoặc đích thực là IP khác. Nếu cmdlet/tham số không có, ghi phiên bản Windows/công cụ và dùng `route print` kết hợp kiểm tra socket.

### 5.5. Gateway ping không bắt buộc thành công

~~~powershell
ping -4 192.0.2.1
~~~

Ping Echo có thể bị gateway rate-limit/chặn, trong khi router vẫn forward TCP bình thường. Nếu ping thất bại, kiểm tra on-link route, ARP/neighbor và test tới dịch vụ được phép; không suy “gateway hỏng” chỉ từ Echo timeout.

~~~powershell
Get-NetNeighbor -AddressFamily IPv4 | Select-Object InterfaceIndex,IPAddress,LinkLayerAddress,State
Get-NetNeighbor -AddressFamily IPv6 | Select-Object InterfaceIndex,IPAddress,LinkLayerAddress,State
~~~

`Stale` không tự là lỗi; các trạng thái khác nhau chỉ phản ánh tình trạng neighbor cache lúc lấy mẫu. Có ARP/ND thành công tới gateway cũng **không bảo đảm** gateway forward được mọi prefix hoặc có return route.

## 6. Gateway IPv6 là link-local: trạng thái bình thường

Windows có thể có:

~~~text
Ethernet interface index 7
IPv6 source:  2001:db8:10:20::47/64
Default:      ::/0 via fe80::1 on interface 7
~~~

Next hop `fe80::1` ở cùng link được Neighbor Discovery giải địa chỉ MAC, còn destination IP trong packet gửi tới server vẫn là `2001:db8:40::20`. **Không thay gateway fe80 bằng GUA bất kỳ** chỉ vì thấy link-local.

Kiểm tra interface index:

~~~powershell
Get-NetAdapter | Select-Object Name,ifIndex,Status
~~~

Thử router cùng link (giả sử interface index 7):

~~~powershell
ping -6 fe80::1%7
~~~

`%7` là zone/interface index **của máy chạy lệnh**, không thuộc IPv6 address trên dây. Hai adapter khác nhau có thể cùng nhìn router `fe80::1` tại hai link khác nhau. Một ping link-local thành công không chứng minh có default route `::/0`, GUA phù hợp hoặc TCP/TLS IPv6 ra ngoài.

IPv6 address từ SLAAC/DHCPv6/static và default route từ RA cần kiểm tra **riêng**. DHCPv6 có thể cấp địa chỉ, nhưng default router thông thường học từ Router Advertisement. Nếu host có GUA nhưng không có `::/0`, truy cập peer on-link vẫn có thể tốt trong khi IPv6 ngoài subnet không đi được.

## 7. DNS: nhìn từng interface, không chỉ một server đầu tiên

### 7.1. Liệt kê DNS servers và suffix

~~~powershell
Get-DnsClientServerAddress | Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,ServerAddresses
Get-DnsClient
Get-DnsClientGlobalSetting
~~~

Nếu cần một adapter:

~~~powershell
Get-DnsClientServerAddress -InterfaceAlias "VPN A"
~~~

Một máy Ethernet, Wi-Fi và VPN có thể có nhiều danh sách DNS, IPv4/IPv6. Windows có thể dùng interface-specific policy, NRPT, cache và cơ chế lựa chọn resolver tùy phiên bản/cấu hình. **Không mặc định** DNS server in đầu tiên trong `ipconfig /all` là server trả lời mọi hostname.

### 7.2. Truy vấn record A và AAAA

~~~powershell
Resolve-DnsName -Name api.example.test -Type A
Resolve-DnsName -Name api.example.test -Type AAAA
~~~

Ghi địa chỉ IP trả về, CNAME chain nếu có, TTL và thời điểm. Một FQDN có thể có cả A/AAAA; ứng dụng dual-stack có thể thử IPv6 rồi fallback IPv4. **DNS có record không chứng minh TCP đến IP ấy hoạt động**.

### 7.3. Cố định DNS server là phép thử khác với resolver mặc định

~~~powershell
Resolve-DnsName -Name api.example.test -Type A -Server 192.0.2.53
~~~

`-Server` giúp kiểm tra phản hồi của một resolver cụ thể. Nó **không chứng minh** Windows/ứng dụng đang dùng đúng server đó, vì đường chọn resolver thông thường có thể chịu NRPT, VPN, cache, hosts, DoH và policy. So kết quả với truy vấn **không** dùng `-Server`, đừng sửa DNS toàn máy theo một lần hỏi server cụ thể.

### 7.4. nslookup không tái tạo đầy đủ đường name resolution ứng dụng

~~~cmd
nslookup api.example.test
ipconfig /displaydns
~~~

`nslookup` chủ yếu giúp kiểm tra DNS server/record theo cách công cụ thực hiện. Kết quả ứng dụng có thể khác vì:

- DNS Client cache/negative cache.
- Hosts file và suffix search list.
- VPN split DNS hoặc Name Resolution Policy Table (NRPT).
- Browser/application DoH, DNS cache riêng của JVM/.NET/runtime.
- Proxy làm DNS thay client.
- Sự lựa chọn A/AAAA và kết nối tới IP khác nhau.

Nếu `nslookup` trả IP mà browser vẫn báo lỗi, cần kiểm tra browser/app/proxy context, không lập tức thay DNS.

### 7.5. Split tunnel khác split DNS

~~~text
FQDN nội bộ: intranet.corp.example.test

Split DNS/NRPT:
    Chọn DNS nội bộ để phân giải tên -> 10.40.5.20

Split tunnel:
    Chọn route 10.40.0.0/16 qua VPN A -> 10.40.5.20

Hai cấu hình độc lập:
    DNS đúng nhưng route sai -> DNS pass, TCP timeout.
    Route đúng nhưng DNS public NXDOMAIN -> IP literal có thể đi, tên không phân giải.
~~~

Khi Windows hỗ trợ và chính sách cho phép đọc:

~~~powershell
Get-DnsClientNrptPolicy
~~~

Kết quả NRPT có thể cho namespace và resolver policy được áp dụng; cấu hình thực tế phụ thuộc VPN/MDM/GPO và OS. Với tên ngắn `intranet`, Windows hoặc ứng dụng có thể thêm DNS suffix theo policy; thử FQDN đầy đủ để phân biệt lỗi suffix với lỗi record thật.

### 7.6. Không xóa DNS cache trước khi lấy bằng chứng

DNS cache có thể giải thích vì sao `Resolve-DnsName` hiện tại và app đang kết nối tới IP khác. Ghi timestamp, TTL, negative records và cache của app/proxy nếu có. `ipconfig /flushdns` làm thay đổi cache, nên chỉ sử dụng sau khi đã lưu bằng chứng và được phép, không dùng như lệnh đọc trạng thái ban đầu.

## 8. Xác định route, source IP và adapter cho đúng đích

### 8.1. Hỏi hệ điều hành về destination cụ thể

~~~powershell
Find-NetRoute -RemoteIPAddress 203.0.113.20
~~~

Lệnh hỗ trợ trên những hệ Windows có module NetTCPIP tương ứng, giúp xem các lựa chọn route/source/interface theo IP. Nếu trả adapter không như mong đợi, đọc:

~~~powershell
Get-NetRoute -AddressFamily IPv4
Get-NetIPInterface -AddressFamily IPv4
~~~

Đối chiếu longest-prefix, route metric, interface metric, tình trạng route và route do VPN client tạo.

Một biến thể chẩn đoán route được hỗ trợ trên nhiều Windows phiên bản hiện đại:

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed
~~~

**Giới hạn:** Route lookup của PowerShell diễn ra trong network context của lệnh. Browser, JVM, container, WSL hoặc service chạy qua proxy/network compartment có thể dùng IP nguồn, đích hay đường đi khác. Không báo “app chắc chắn đi Ethernet” chỉ vì một lệnh route lookup từ user shell.

### 8.2. Kiểm tra TCP connect và thông số source

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Detailed
~~~

Một output điển hình tùy OS có thể gồm `ComputerName`, `RemoteAddress`, `RemotePort`, `InterfaceAlias`, `SourceAddress`, `PingSucceeded`, `TcpTestSucceeded`. Đọc đúng:

- **`TcpTestSucceeded=True`:** TCP connect đã thành công trong phép thử tới IP/port này; **chưa xác minh** TLS certificate/SNI, HTTP route, proxy hoặc quyền.
- **`TcpTestSucceeded=False`:** TCP chưa được xác nhận thành công; có thể timeout, refused, local policy, route, listener và nhiều nguyên nhân khác. Cần error/timestamp/packet/log để phân biệt.
- **`PingSucceeded=False`:** ICMP Echo không có reply trong phép thử; có thể TCP/443 vẫn hoạt động.
- **`InterfaceAlias/SourceAddress`:** thông tin lựa chọn của phép thử này; không mặc định app khác dùng y hệt.

Nếu test bằng hostname:

~~~powershell
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed
~~~

Phải kiểm tra `RemoteAddress` đã được chọn. A/AAAA hoặc CDN pool có thể khiến nó khác IP đang phân tích; không so hai test tới hai remote IP rồi kết luận cùng path.

### 8.3. Test-NetConnection không phải HTTPS client

~~~text
Find-NetRoute:       chọn route/source dự kiến cho IP
Test-NetConnection:  kiểm tra IP/port bằng TCP connect (hoặc diagnostics)
curl.exe:            tạo HTTP(S) request, theo DNS/proxy/SNI của curl
Ứng dụng thật:        có thể dùng SDK, proxy, source binding và cache riêng
~~~

Nếu IP literal TCP kết nối được nhưng FQDN không, ưu tiên kiểm tra DNS/AAAA/selection trước. Nếu TCP connect thành công nhưng TLS lỗi, xem SAN, SNI, trust và policy. Nếu HTTPS trả HTTP 403/404, kết nối đã đạt tầng ứng dụng, không gọi đó là lỗi “default gateway không ping được”.

### 8.4. Route traceroute không phải chân lý tuyệt đối

~~~cmd
tracert -4 203.0.113.20
tracert -6 2001:db8:40::20
~~~

Các hop có thể hiển thị `*` vì router lọc/rate-limit ICMP Time Exceeded hoặc Echo; **một dấu `*` không tự chứng minh điểm drop**. ECMP, proxy, tunnel, asymmetric routing và TCP port cụ thể có thể đi đường khác probe traceroute. Ghi điều kiện test, không thay gateway hay kết luận firewall nào chặn chỉ dựa vào traceroute.

## 9. Đối chiếu với socket của ứng dụng thật

### 9.1. Get-NetTCPConnection giúp xem local/remote IP

~~~powershell
Get-NetTCPConnection -State Established | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess,State
~~~

Nếu biết PID ứng dụng thật:

~~~powershell
Get-NetTCPConnection -OwningProcess 1234 | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State
Get-Process -Id 1234 | Select-Object Id,ProcessName,Path
~~~

`1234` là PID giả định. So sánh:

| Trường socket | Cách dùng |
| --- | --- |
| `LocalAddress` | IP nguồn thực của TCP connection nhìn từ host; khớp adapter nào? |
| `LocalPort` | Phân biệt nhiều phiên TCP tới cùng đích. |
| `RemoteAddress` | Có phải server gốc, proxy, LB hoặc IP AAAA khác? |
| `RemotePort` | TCP/443 hay port riêng của proxy/ứng dụng? |
| `OwningProcess` | Quá trình tạo socket tại thời điểm đo. |
| `State` | Có established hay đang listen/closing? Tùy filter của cmdlet. |

**Hạn chế:** socket connect timeout rất nhanh hoặc kết nối đã đóng có thể không còn tại lúc lấy mẫu. PID có thể được tái sử dụng; browser có thể chạy nhiều processes; local sidecar/proxy có thể là owner socket. `Get-NetTCPConnection` không tự liên hệ socket với HTTP URL/request ID.

### 9.2. Proxy thay đổi đường thực

~~~text
Browser/App -- TCP 1 --> Proxy -- TCP 2 --> Origin service
          IP remote = proxy     IP nguồn/đích mới
~~~

DNS resolution của origin có thể do proxy làm, chứ không phải client. Vì thế:

- `Resolve-DnsName origin` trên client có thể đúng nhưng không liên quan đường mà proxy dùng.
- `Test-NetConnection origin:443` từ client đo trực tiếp origin, không đo proxy flow.
- HTTPS từ app qua proxy có thể nhận 502/504 vì upstream connect/resolve ở proxy.
- Nếu một lệnh `curl.exe --noproxy "*"` chạy thành công, nó chứng minh **đường trực tiếp** trong phép thử, không chứng minh đường proxy khỏe.

Khi nghi proxy, ghi proxy config hợp lệ của user/process, access/upstream logs, remote IP socket và error reason; tránh ghi token, mật khẩu proxy hoặc cookie vào ticket.

### 9.3. VPN split tunnel và chính sách ứng dụng

VPN profile có thể cấp route tới `10.40.0.0/16` nhưng không làm default route. Khi ứng dụng truy cập `10.40.5.20`, tunnel đúng; khi truy cập public `203.0.113.20`, Ethernet/Wi-Fi đúng. Một số client dùng full tunnel hoặc route theo per-app policy, và Windows có thể có nhiều routing compartments.

Nếu route dự kiến và socket thực không khớp, xem:

- Địa chỉ remote sau DNS và SNI/HTTP hostname.
- Source address binding của process.
- Interface index và các bảng route trong context phù hợp.
- VPN process, app per-tunnel rules, proxy/PAC/WPAD hoặc cloud security agent.
- Khả năng process chạy trong VM/WSL/container.

Không tự tắt VPN hay chỉnh adapter metric để “ép mạng nhanh hơn” khi chưa biết policy bảo mật và phụ thuộc nội bộ.

## 10. Kiểm tra HTTPS thật mà không làm sai SNI/hostname

### 10.1. Phép thử curl.exe read-only

Dùng `curl.exe` để tránh alias `curl` của `Invoke-WebRequest` trên một số phiên bản Windows PowerShell 5.1:

~~~powershell
curl.exe --version
curl.exe --connect-timeout 4 --max-time 12 -sS -o NUL "https://api.example.test/health"
~~~

Chú ý `-o NUL` trên Windows hướng response body tới thiết bị null, không lưu file. Nếu endpoint có side effects hoặc quá lớn, không dùng làm benchmark bừa bãi; chọn health/read-only endpoint được owner cho phép.

Nên kiểm tra exit code, HTTP status và remote IP nếu công cụ hỗ trợ, ví dụ:

~~~powershell
curl.exe --connect-timeout 4 --max-time 12 -sS -o NUL -w "remote=%{remote_ip} local=%{local_ip} http=%{http_code} connect_s=%{time_connect} total_s=%{time_total}\n" "https://api.example.test/health"
$LASTEXITCODE
~~~

`http=000` nghĩa không có HTTP response hợp lệ được đọc trong phép thử, **không phải status 000 do server trả**. Nếu build curl đi qua proxy, `remote_ip` có thể là peer/proxy chứ không phải origin. TCP connect thành công chưa chắc HTTP 200.

### 10.2. Ghim IP nhưng giữ FQDN, SNI và TLS validation

Thử trực tiếp đến một IPv4 có thể dùng `--resolve` khi bản curl hỗ trợ:

~~~powershell
curl.exe --noproxy "*" --resolve "api.example.test:443:203.0.113.20" --connect-timeout 4 --max-time 12 -sS -o NUL "https://api.example.test/health"
~~~

Lệnh này **bỏ qua DNS chọn IP** cho host/port đó để thử đúng server, nhưng vẫn dùng FQDN trong URL cho SNI và kiểm tra chứng thư. `--noproxy "*"` ép test trực tiếp; đây **khác đường** nếu ứng dụng đi HTTP proxy.

Nếu truy cập `https://203.0.113.20/` và chứng thư không có SAN chứa IP literal, hostname verification có thể thất bại dù service trên FQDN hoạt động. Không dùng `-k`/`--insecure` để “sửa” lỗi; ghi rõ TLS trust/name issue và đưa về owner chứng thư.

### 10.3. Kiểm tra riêng IPv4 và IPv6 dual-stack

~~~powershell
curl.exe -4 --connect-timeout 4 --max-time 12 -sS -o NUL "https://api.example.test/health"
curl.exe -6 --connect-timeout 4 --max-time 12 -sS -o NUL "https://api.example.test/health"
~~~

Nếu IPv4 hoạt động mà IPv6 timeout:

1. Đọc AAAA và remote IPv6 thực.
2. Kiểm tra IPv6 `Get-NetIPAddress`, `Get-NetRoute` và source/interface.
3. Xác nhận default `::/0`, next-hop link-local/ND và policy.
4. Xem TCP listener IPv6, firewall IPv6, return path.
5. Nếu TCP được nhưng TLS/HTTP lỗi, chuyển sang SAN/SNI/virtual host hoặc L7 route.

**Không kết luận** DNS AAAA sai chỉ vì IPv6 fail; AAAA có thể đúng nhưng route/ACL/listener IPv6 sai. Nếu DNS trả A và AAAA, cơ chế Happy Eyeballs/fallback của client có thể che lỗi IPv6, làm response thành công nhưng tăng tail latency.

## 11. Quy trình 10 bước chẩn đoán Windows từ ít xâm lấn đến sâu

**Bước 1 — Định nghĩa flow và phạm vi.** Ghi nguồn/máy, user/VPN, FQDN và IP đích, giao thức/cổng, timestamp, loại lỗi và một đối chứng tốt.

**Bước 2 — Đọc adapter/link.** Dùng `Get-NetAdapter` và `Get-NetConnectionProfile`. Không chọn adapter theo tên ngẫu nhiên hoặc “Connected” icon.

**Bước 3 — Đọc IP/prefix/lifetimes.** Dùng `Get-NetIPConfiguration -All`, `Get-NetIPAddress`, `ipconfig /all`. Kiểm tra APIPA/IPv6 link-local/ULA/GUA và DHCP/RA/static.

**Bước 4 — Đọc gateway/routes và metric.** Dùng `Get-NetRoute`, `Get-NetIPInterface` và `route print`. Với IP đích, ưu tiên longest-prefix, xác định default route và next hop đúng adapter.

**Bước 5 — Tìm source/interface dự kiến.** `Find-NetRoute -RemoteIPAddress` hoặc route diagnostics tương ứng. Ghi nếu VPN route cụ thể hơn default.

**Bước 6 — Đọc DNS theo adapter và namespace.** `Get-DnsClientServerAddress`, `Get-DnsClientGlobalSetting`, NRPT nếu áp dụng, `Resolve-DnsName` A/AAAA. Đừng dùng `nslookup` duy nhất để phủ định DNS client policy.

**Bước 7 — Test TCP/port.** `Test-NetConnection -Port` tới IP thực. Ghi SourceAddress/InterfaceAlias và liệu TCP connect được không. Ping failure không tự chứng minh TCP fail.

**Bước 8 — Test URL/ứng dụng.** `curl.exe` hoặc log ứng dụng thật, ghi hostname/SNI, proxy, local/remote IP, HTTP status và exit code. Không bỏ TLS validation.

**Bước 9 — Đối chiếu socket và đa điểm.** `Get-NetTCPConnection`, proxy/VPN/router/firewall logs, và capture khi cần. Nếu data qua NAT, ghi mapping; nếu TCP SYN không tới server, kiểm tra capture completeness ở hai điểm trước khi quy lỗi.

**Bước 10 — Kết luận có điều kiện.** Tách observed, hypothesis, not proven; ghi tác động, owner, phép đo tiếp và rollback. Chỉ đổi cấu hình khi nguyên nhân đã có cơ sở và được duyệt.

### Bảng đối chiếu tầng lỗi

| Tầng | Phép đo | Kết quả hỗ trợ điều gì? | Chưa chứng minh |
| --- | --- | --- | --- |
| Adapter | `Get-NetAdapter` | Interface tồn tại và Up/Down | Nó đang truyền flow ứng dụng. |
| IP | `Get-NetIPAddress` | Địa chỉ/prefix gắn trên interface | Source thực, gateway reachable. |
| Route | `Find-NetRoute` | Route/source dự kiến cho một IP | Process khác dùng cùng đường. |
| DNS | `Resolve-DnsName` | Có response A/AAAA trong phép thử | Ứng dụng thực dùng IP đó. |
| TCP | `Test-NetConnection -Port` | TCP connect được tới IP/port thử | TLS và HTTP đúng. |
| HTTP/TLS | `curl.exe` | Kết quả HTTP(S) theo cấu hình curl | Ứng dụng qua proxy/SDK khác giống hệt. |
| Socket | `Get-NetTCPConnection` | Local/remote IP của TCP socket tồn tại | Socket quá khứ hoặc UDP flow. |
| PCAP | Capture hai điểm | Packet nào xuất hiện ở mỗi điểm | Thiết bị drop cụ thể nếu thiếu logs/path. |

## 12. Tại sao ping và traceroute thường bị hiểu quá mức?

### 12.1. Ping gateway thất bại mà TCP vẫn được

Router có thể không trả ICMP Echo Reply do policy hoặc rate limiting; không vì thế mà không forward TCP/443. Nếu TCP tới server hoạt động, ARP/ND/gateway đã thực hiện được những bước cần thiết cho flow ấy trong lần thử. Một ping thành công tới gateway cũng không chứng minh DNS hay route đến một prefix xa đúng.

### 12.2. Traceroute có dấu sao

~~~cmd
tracert -4 203.0.113.20
~~~

Một hop hiển thị `* * *` có thể vì không phát ICMP TTL Exceeded hoặc phản hồi bị chặn, kể cả khi hop sau vẫn hiển thị. Nên ghép với source/interface thật, route, TCP connect và router policy logs khi có quyền. Không vẽ một firewall drop point chỉ từ dấu sao.

### 12.3. Có IP nhưng không có listener

Một IP của backend có route đúng và ping được, nhưng TCP/443 trả refused vì dịch vụ chưa listen hoặc host firewall từ chối. Đây không phải “DNS sai”. Ngược lại, TCP connect timeout có thể do ACL/path/return route hoặc SYN backlog; cần phân biệt theo packet/log. Một kết nối TCP thành công không tự bảo đảm endpoint trả HTTP 200, đúng chứng thư hay đúng gRPC status.

## 13. Khi cần packet capture hoặc nhật ký Windows

### 13.1. Lý do escalations cần capture

Nếu các lệnh read-only cho thấy DNS đúng, route có next hop, nhưng TCP/443 timeout:

~~~text
Client capture:
  SYN đi ra đúng interface/source
  Không thấy SYN-ACK quay lại

Có thể:
  Server không nhận SYN
  Server nhận nhưng không reply
  Reply mất trên đường
  Firewall/NAT chặn
  Client capture sai interface/filter hoặc drop records
~~~

Đây **không phải** bằng chứng rằng một firewall nhất định chặn packet. Nếu được phép, so capture ở client, VPN/gateway và server với cùng 5-tuple sau NAT, timestamps/clock offset và drop stats. Dùng capture ngắn, filter theo dịch vụ, bảo vệ dữ liệu nhạy cảm.

### 13.2. DNS/adapter/VPN Event Viewer

Windows có các logs liên quan tới DNS Client, network profile, DHCP, WLAN và VPN/RasClient tùy phiên bản/chính sách. Cần chọn **provider log và thời gian** liên quan, không kết luận chỉ từ một event ID ngoài context. Có thể dùng giao diện Event Viewer hoặc lệnh read-only được kiểm soát; log policy có thể không bật hoặc bị giới hạn retention.

Nếu thay đổi DHCP lease/adapter state, lấy thời gian `Lease Obtained`/`Lease Expires`, VPN reconnect và network profile transitions, đối chiếu với app failure. Không reset adapter để “làm sạch” trước khi giữ log.

### 13.3. Giới hạn công cụ bắt gói

Wireshark, pktmon, ETW hoặc capture khác có thể cần quyền admin/driver, tùy Windows version. Thay đổi cấu hình capture hoặc cài driver không thuộc bước read-only; chỉ theo quy trình được duyệt. Host capture có thể bị offload (TSO/GSO/GRO/checksum) và sai điểm đo, nên đừng dùng checksum warning hay packet size bất thường trên host làm bằng chứng wire-level loss mà không đối chiếu.

## 14. Tình huống A — Ethernet và Wi-Fi đều Up, ứng dụng dùng adapter khác dự kiến

**Bối cảnh giả định:** Windows laptop cắm Ethernet doanh nghiệp, Wi-Fi nhà vẫn Up. User cho rằng ứng dụng luôn đi Ethernet; khi bật Wi-Fi, truy cập service chậm.

**Dữ kiện:**

~~~text
Ethernet  ifIndex 7:    192.0.2.47/24, gateway 192.0.2.1
Wi-Fi     ifIndex 14:   198.51.100.27/24, gateway 198.51.100.1
Destination:           203.0.113.20:443
~~~

**Quy trình:**

1. `Get-NetAdapter` xác nhận hai interface Up.
2. `Get-NetRoute` cho biết hai default routes; `Get-NetIPInterface` thể hiện route/interface metrics.
3. `Find-NetRoute -RemoteIPAddress 203.0.113.20` dự kiến đi Wi-Fi do metric/policy ở thời điểm đo.
4. `Test-NetConnection` ghi `SourceAddress`/`InterfaceAlias` của phép thử.
5. `Get-NetTCPConnection` và ứng dụng log cho biết kết nối thật có dùng Wi-Fi không.
6. Nếu cần, đối chiếu QoS/RTT và endpoint thật theo cùng thời điểm.

**Kết luận:** hai adapter đều Up là bình thường; máy có thể chọn một trong hai theo route/metric/policy, không phải theo “cáp nào cắm trước”. Chỉ chỉnh metric theo thiết kế và approval sau khi chứng minh đường đó gây sự cố.

## 15. Tình huống B — Có 169.254.x.x, không có gateway

**Bối cảnh:** máy chỉ có `169.254.72.19/16` trên Ethernet, không có default gateway IPv4. Thiết kế VLAN này yêu cầu DHCP cấp IP nội bộ.

**Các khả năng:**

- DHCP Discover không tới server hoặc relay.
- VLAN/switch port/SSID sai.
- Link lên nhưng L2/port security/802.1X chưa cho DHCP.
- DHCP scope hết địa chỉ hoặc server không đáp.
- Driver/adapter tạm lỗi hoặc chính sách IP tĩnh không như thiết kế.

**Thực hành chẩn đoán:** lưu `ipconfig /all`, lease state, adapter/link, DHCP logs và so một máy cùng VLAN. Nếu được phép, capture DHCP Discover/Offer trên đúng interface. Không quy toàn bộ cho DHCP server chỉ vì APIPA; đừng chạy release/renew trước khi lưu baseline và xin phép.

**Kết luận:** ưu tiên lỗi **cấp địa chỉ hoặc truy cập segment DHCP** trong thiết kế yêu cầu DHCP; khi chưa có IP/gateway phù hợp, không điều tra TLS/HTTP từ host đó như thể mạng routed đã sẵn sàng.

## 16. Tình huống C — Split DNS trả đúng nhưng route nội bộ sai

**Bối cảnh:** khi VPN A bật:

~~~text
Resolve-DnsName intranet.corp.example.test A -> 10.40.5.20
VPN IP: 10.80.7.12
Expected route: 10.40.0.0/16 via VPN A
Actual: route 10.40.0.0/16 bị thiếu hoặc không có hiệu lực
~~~

**Triệu chứng:** DNS thành công nhưng `Test-NetConnection 10.40.5.20:443` timeout; app nhận “network unreachable” hoặc connect timeout. Người trực muốn đổi DNS sang 8.8.8.8.

**Phân tích:**

1. Kết quả A của FQDN nội bộ đã đúng theo thiết kế được kiểm chứng.
2. `Get-NetRoute`/`Find-NetRoute` cho thấy route đến `10.40.5.20` đi sai interface hoặc thiếu.
3. Kiểm tra VPN profile, route injection, tunnel state, VPN policy, return route và firewall qua logs.
4. Không thay DNS public để sửa routing.

**Kết luận:** split DNS và split tunnel là hai cấu hình khác nhau. DNS đúng không đảm bảo flow IP đến đúng VPN. Việc sửa phải dựa vào thiết kế route và owner VPN.

## 17. Tình huống D — Default route qua fe80::1 bị hiểu nhầm

**Bối cảnh:** Windows có GUA `2001:db8:10:20::47/64`, route `::/0` qua `fe80::1` trên Ethernet ifIndex 7. Đồng nghiệp yêu cầu đổi gateway sang IPv6 global vì cho rằng link-local không hợp lệ.

**Phân tích:**

1. IPv6 default gateway dùng link-local router là **bình thường**.
2. `Get-NetRoute -AddressFamily IPv6` xem route và interface.
3. `ping -6 fe80::1%7`, nếu được phép và router có địa chỉ đó, kiểm tra reachability trên link.
4. Xem `Get-NetNeighbor -AddressFamily IPv6` và RA/ND nếu cần.
5. Kiểm tra source GUA, route đến server và TCP/443 thực, không chỉ ping gateway.

**Kết luận:** `fe80::1` không phải lỗi tự thân; phải kiểm tra **đúng zone, neighbor, router forwarding, ACL và return path** trước khi đề xuất thay route.

## 18. Tình huống E — IPv4 tốt, IPv6 lỗi làm ứng dụng phản hồi chậm

**Bối cảnh:** `api.example.test` có A và AAAA. `curl.exe -4` hoàn thành nhanh; `curl.exe -6` timeout. Browser vẫn thành công sau một khoảng chờ vì fallback.

**Những việc cần làm:**

1. Ghi A/AAAA thực và remote IP được dùng ở từng phép thử.
2. Kiểm tra IPv6 address state, default route, source/zone, neighbor, TCP listener và policy.
3. Đo thời gian từng attempt/fallback nếu client/SDK có log.
4. Xác định AAAA có trỏ đúng LB/backend và chứng thư/SNI đúng không.
5. Nếu có proxy, xem proxy có tự resolve và connect origin qua IPv6 hay không.

**Kết luận:** final HTTP 200 không chứng minh IPv6 khỏe; có thể giảm tail latency bằng sửa IPv6 path, AAAA, listener hoặc policy **đúng nguyên nhân**. Không xóa AAAA toàn domain theo phản xạ.

## 19. Tình huống F — nslookup thành công nhưng ứng dụng không phân giải

**Bối cảnh:** `nslookup intranet.corp.example.test` thấy A từ một DNS được chỉ định. Ứng dụng theo user VPN thật vẫn báo name resolution failure.

**Giả thuyết:**

- Ứng dụng dùng DNS/DoH hoặc cache riêng.
- NRPT/split DNS chỉ áp dụng một namespace hoặc user/adapter.
- Suffix search gây truy vấn tên khác FQDN dự kiến.
- DNS Client negative cache còn giữ lỗi; đã đổi record gần đây.
- Proxy thực hiện DNS thay client và gặp lỗi upstream.
- IPv6 AAAA/record khác hoặc resolver timeouts theo interface.

**Phép kiểm chứng:** so `Resolve-DnsName` có/không `-Server`, `Get-DnsClientNrptPolicy`, suffix list, cache, ứng dụng logs và IP thực trong socket. Không thay resolver toàn hệ thống trước khi biết **ai** đang phân giải và **tên nào** được hỏi.

## 20. Tình huống G — TCP/443 thông nhưng TLS hoặc HTTP lỗi

**Bối cảnh:** `Test-NetConnection -Port 443` cho `TcpTestSucceeded=True`. Truy cập `https://203.0.113.20/` báo certificate name mismatch, còn `https://api.example.test/` trả HTTP 403.

**Phân tích:**

- TCP connect thành công trong phép thử, không chứng minh hostname/SNI.
- HTTPS bằng IP literal có thể không khớp chứng thư SAN hoặc virtual host.
- HTTPS bằng FQDN trả 403 là **HTTP response**; cần xem authentication/authorization/WAF và request ID, không gọi đó là “lỗi DNS” chỉ vì status không phải 200.
- Nếu cần thử đúng một IP và giữ hostname/SNI, dùng `curl.exe --resolve` với HTTPS FQDN, giữ certificate validation.
- Nếu production dùng proxy, phép direct curl khác path cần được ghi rõ.

**Kết luận:** chẩn đoán cần dừng ở đúng lớp: DNS → route → TCP → TLS → HTTP. Không tiếp tục chỉnh gateway khi TCP đã kết nối được và lỗi hiện tại là chứng thư hoặc L7 policy.

## 21. Tình huống H — VPN reconnect làm nguồn và route đổi

**Bối cảnh:** sau VPN reconnect, ifIndex, VPN IP hoặc route metric thay đổi; một ứng dụng đang giữ connection/socket cũ và tiếp tục lỗi cho đến khi kết nối mới.

**Các dữ kiện:**

- Timestamp VPN disconnect/reconnect và adapter state.
- `Get-NetIPConfiguration`, `Get-NetRoute`, `Get-NetIPInterface` trước/sau nếu có historical metrics.
- Local IP của connection cũ/mới qua `Get-NetTCPConnection` hoặc ứng dụng log.
- IP đích A/AAAA, TTL, DNS cache và socket reconnect behavior.
- Policy VPN/EDR/MDM và split tunnel expected routes.

**Kết luận:** đổi tuyến/địa chỉ sau reconnect có thể làm flow cũ invalid; không nhất thiết cần “reset toàn bộ TCP/IP”. Phải xác minh app có tái tạo connection và DNS lookup như mong đợi, rồi mới điều chỉnh policy hoặc app retry nếu được phê duyệt.

## 22. Ma trận quyết định nhanh

| Bằng chứng | Ưu tiên điều tra | Chưa nên kết luận |
| --- | --- | --- |
| Adapter Up, nhưng không có IPv4 hợp lệ/gateway theo thiết kế | DHCP, static config, VLAN/link/policy | DNS server public hỏng. |
| IPv4 `169.254.x.x` và DHCP Enabled | DHCP path/relay/scope, APIPA | DHCP server chắc chắn down. |
| Địa chỉ IP đúng, route tới đích không tồn tại | Route, VPN route injection, interface policy | TLS certificate là nguyên nhân. |
| Route cụ thể `10.40.0.0/16` qua VPN, default Ethernet | Split tunnel hợp lệ | VPN không được dùng. |
| DNS A nội bộ đúng, TCP timeout | Route/source/ACL/listener/return path | DNS A sai. |
| Resolve-DnsName từ `-Server` được, app thất bại | DNS client policy, cache, NRPT, proxy/DoH | App đang dùng server chỉ định. |
| IPv6 `::/0` qua `fe80::1` | Bình thường nếu đúng interface/link | Gateway IPv6 sai. |
| `ping` gateway thất bại, TCP tới đích thành công | Echo policy hoặc rate limit | Router không forward. |
| `TcpTestSucceeded=True`, TLS name mismatch | SAN/SNI/hostname/trust | TCP/route bị chặn. |
| HTTP 403 sau TLS | Application auth/WAF/policy | Cần reset adapter. |
| `curl.exe -4` tốt, `-6` lỗi | AAAA/IPv6 route/source/ACL/listener | Phải tắt toàn bộ IPv6. |
| Client socket remote là proxy | Proxy hop, upstream DNS/route | Client kết nối trực tiếp origin. |
| VPN reconnect xong mới lỗi | Route/IP/adapter/source/socket stale | DNS cache là nguyên nhân duy nhất. |
| Tracert có dấu sao nhưng hop sau trả lời | ICMP behavior | Chính hop có dấu sao làm rơi TCP. |

## 23. Mẫu biên bản điều tra địa chỉ, gateway, DNS và adapter

Mẫu dưới đây là **dữ liệu giả định** để người học ghi bằng chứng, không phải kết quả một máy Windows thật:

~~~yaml
incident_id: NET-WIN-20261208-001
lesson: "Kiểm tra địa chỉ, gateway, DNS và adapter thực dùng"
status: investigating
incident:
  symptom: "HTTPS intranet timeout khi VPN A bật"
  first_reported_at: "2026-12-08T10:23:00+07:00"
  current_window: "2026-12-08T10:23:00+07:00/10:26:00+07:00"
  user_scope: "win-client-07; máy khác đang xác minh"
  clock_sync: "chưa đối chiếu client với VPN gateway"
source:
  host: "win-client-07"
  os_version: "đọc từ hệ thống thực"
  process_and_user_context: "chưa xác minh"
  adapters:
    - name: "Ethernet"
      if_index: 7
      link_state: "Up (giả định)"
      ipv4: "192.0.2.47/24"
      gateway_v4: "192.0.2.1"
      dns_v4: ["192.0.2.53"]
    - name: "VPN A"
      if_index: 28
      link_state: "Up (giả định)"
      ipv4: "10.80.7.12/32"
      expected_route: "10.40.0.0/16"
      nrpt_or_dns_policy: "chưa xác minh"
destination:
  fqdn: "intranet.corp.example.test"
  dns_a_result: "10.40.5.20"
  dns_aaaa_result: "chưa xác minh"
  protocol: "TCP"
  port: 443
network_path:
  route_lookup: "cần ghi Find-NetRoute đến 10.40.5.20"
  source_address_selected: "chưa xác minh"
  interface_selected: "chưa xác minh"
  next_hop: "chưa xác minh"
  effective_route_metric: "chưa xác minh"
  vpn_proxy_mode: "split tunnel; cần xác minh chính sách"
tests:
  resolve_name: "A record theo giả định; chưa đủ chứng minh app dùng IP này"
  tcp_connect: "timeout theo báo lỗi; cần test/log"
  http_tls: "chưa tới tầng HTTP có bằng chứng"
  ping_gateway: "không coi là tiêu chí bắt buộc"
socket:
  local_ip: "chưa đọc từ app connection"
  remote_ip: "chưa đọc từ app connection"
  owning_process: "chưa xác minh"
evidence:
  - "Get-NetAdapter, Get-NetIPConfiguration -All"
  - "Get-NetIPAddress, Get-NetRoute, Get-NetIPInterface"
  - "Get-DnsClientServerAddress, Resolve-DnsName, NRPT nếu có"
  - "Find-NetRoute, Test-NetConnection và ứng dụng/VPN logs"
observed:
  - "Có triệu chứng timeout trên một client khi bật VPN"
hypotheses:
  - "Route đến 10.40.5.20 không được bơm vào máy"
  - "Firewall/return path trên VPN có thể chặn TCP"
not_proven:
  - "Chưa xác định adapter/source IP của flow thất bại"
  - "Chưa kết luận DNS, router hay firewall nào gây lỗi"
  - "Chưa có capture đối chiếu hai đầu"
next_actions:
  - "Đo nguồn/route của IP 10.40.5.20 khi lỗi tái hiện"
  - "Đọc VPN policy và proxy behavior theo đúng user/process"
  - "Phân loại TCP timeout/refused rồi kiểm tra gateway/backend logs"
changes_made: "Không release/renew, flush DNS, reset network hoặc sửa metric"
security: "Không đưa token, cookie, VPN credentials vào ticket"
owner: "network/VPN phối hợp Windows endpoint và dịch vụ intranet"
~~~

Báo cáo thực phải có tên adapter và index **đúng thời điểm**, tool/version, request ID, IP thật theo quyền chia sẻ, ảnh chụp trạng thái trước thay đổi và nguồn logs. Phân biệt *observed*, *hypothesis* và *not proven* để tránh quy chụp.

## 24. Bài tập thực hành có đáp án định hướng

### Bài A — Chọn adapter theo đích

**Đề:** Ethernet có default `0.0.0.0/0` metric thấp, VPN có route `10.40.0.0/16`. Khi kết nối `10.40.5.20:443`, route nào thường phù hợp hơn?

**Đáp án:** Route `10.40.0.0/16` qua VPN cụ thể hơn default `/0`. Kiểm tra `Find-NetRoute`, interface/source thực; không suy Ethernet thắng chỉ vì default metric thấp.

### Bài B — Adapter Up nhưng không có route

**Đề:** Windows báo “VPN Connected” nhưng `Find-NetRoute 10.40.5.20` không thấy VPN route dự kiến. Có thể khẳng định VPN data path tốt không?

**Đáp án:** Không. Trạng thái tunnel Up không đảm bảo route injection hoặc ACL/return path. Kiểm tra VPN policy, route, source và TCP/443.

### Bài C — IPv4 APIPA

**Đề:** Adapter cần DHCP nhưng chỉ có `169.254.72.19/16` và gateway trống. Kết luận đầu tiên hợp lý?

**Đáp án:** Nghi quá trình nhận DHCP lease không hoàn tất hoặc segment chưa đúng. Kiểm tra DHCP enabled, link/VLAN/relay/server/lease và đối chứng máy cùng mạng, không khẳng định DHCP server down.

### Bài D — DNS được trả từ một server chỉ định

**Đề:** `Resolve-DnsName -Server 192.0.2.53` trả IP đúng. Có chứng minh ứng dụng đang dùng DNS server này không?

**Đáp án:** Không. `-Server` ép công cụ hỏi một resolver. Ứng dụng có thể dùng DNS Client policy/NRPT, cache, proxy hoặc DoH. Cần kiểm tra resolver thật và socket của process.

### Bài E — DNS A đúng nhưng TCP timeout

**Đề:** `Resolve-DnsName` trả `10.40.5.20`, còn `Test-NetConnection` TCP/443 timeout. Có nên sửa record A?

**Đáp án:** Chưa. Kiểm tra route, source, interface, VPN, firewall, listener và return path. DNS pass không chứng minh L3/L4 pass.

### Bài F — Gateway ping không phản hồi

**Đề:** Gateway IPv4 không trả ping, nhưng HTTPS qua gateway tới một service hoạt động. Có được ghi “gateway down” không?

**Đáp án:** Không. ICMP Echo có thể bị lọc/rate-limit. TCP hoạt động là bằng chứng đường chuyển tiếp của flow đó đã làm việc; đánh giá gateway bằng route, neighbor và logs phù hợp.

### Bài G — IPv6 link-local next hop

**Đề:** `::/0` qua `fe80::1` trên interface 7. Đây có phải lỗi cần sửa thành gateway GUA?

**Đáp án:** Không. Gateway IPv6 dạng link-local trên cùng interface là bình thường. Xác minh zone `%7`, Neighbor Discovery, RA và route ngoài link.

### Bài H — ifIndex thay sau VPN reconnect

**Đề:** Script kiểm tra `fe80::1%28` sau khi VPN adapter cài lại, nhưng ifIndex hiện là 31. Vì sao phép thử cũ không đáng tin?

**Đáp án:** Zone ID/interface index là cục bộ và có thể thay. Lấy index mới từ `Get-NetAdapter`/`Get-NetIPInterface`; không copy từ máy hoặc phiên trước.

### Bài I — TCP thành công nhưng chứng thư lỗi

**Đề:** `Test-NetConnection -Port 443` thành công; mở `https://203.0.113.20/` báo name mismatch. Có phải DNS hoặc route hỏng?

**Đáp án:** Không tự động. IP literal có thể không có trong SAN và có thể chọn SNI/virtual host khác. Dùng FQDN đúng hoặc `curl.exe --resolve` để thử IP với hostname/SNI và giữ verification.

### Bài J — HTTP 403

**Đề:** DNS và TCP/TLS thành công, server trả HTTP 403. Có nên reset Winsock hay đổi gateway không?

**Đáp án:** Không. Đây là HTTP response. Xem authentication, authorization, WAF/policy, request ID và upstream application logs.

### Bài K — IPv6 bị che bởi IPv4 fallback

**Đề:** `curl.exe -4` nhanh, `curl.exe -6` timeout, browser cuối cùng vẫn tải được. Có thể kết luận cả IPv4/IPv6 tốt?

**Đáp án:** Không. Browser có thể fallback; kiểm tra AAAA, IPv6 route/source/ACL/TCP listener và timing của từng attempt.

### Bài L — Proxy thay đổi remote IP

**Đề:** `Get-NetTCPConnection` cho thấy ứng dụng kết nối `198.51.100.10:8080` thay vì origin `203.0.113.20:443`. Tại sao?

**Đáp án:** Ứng dụng có thể dùng HTTP proxy. Flow client → proxy khác flow proxy → origin; cần proxy logs/DNS/upstream policy. Không mặc định client trực tiếp kết nối origin.

### Bài M — Tên ngắn không phân giải

**Đề:** `intranet.corp.example.test` phân giải được nhưng `intranet` không. Có chứng minh DNS server mất record không?

**Đáp án:** Chưa. Kiểm tra connection-specific suffix, global search list, NRPT và cách ứng dụng phân giải single-label name; thử FQDN trong đúng context.

### Bài N — Traceroute có dấu sao

**Đề:** `tracert` có `* * *` tại hop 3 nhưng hop 4 và 5 trả lời. Hop 3 có làm rơi TCP của ứng dụng không?

**Đáp án:** Không có bằng chứng đó. Hop 3 có thể không phản hồi ICMP probe. Cần TCP/port test, route và log/capture tại path thực.

### Bài O — Hai adapter, hai DNS servers

**Đề:** `ipconfig /all` hiển thị DNS của Wi-Fi trước, DNS của VPN phía sau. Có chắc mọi FQDN dùng DNS Wi-Fi không?

**Đáp án:** Không. Resolver selection theo interface, VPN/NRPT policy, cache và app; cần kiểm tra hostname cụ thể, quyền của process và DNS path thực.

### Bài P — Chỉ nhìn route lookup

**Đề:** `Find-NetRoute` dự kiến Ethernet, nhưng browser kết nối qua proxy VPN. Có mâu thuẫn không?

**Đáp án:** Không. Route lookup tới origin ở shell khác với TCP flow browser → proxy. Cần xác định remote IP thực, source IP và proxy DNS/route.

## Checklist trước khi kết luận

1. Đã ghi **nguồn, đích, FQDN và IP sau phân giải, giao thức/cổng, thời điểm, lỗi chính xác** chưa?
2. Có liệt kê adapter bằng `Get-NetAdapter` và xác định **ifIndex/alias hiện hành**, không copy từ máy khác chưa?
3. Có phân biệt Ethernet, Wi-Fi, VPN, Hyper-V, WSL và network compartment của ứng dụng chưa?
4. Có đọc IPv4/IPv6, prefix, DHCP, lifetimes và `AddressState` đúng adapter chưa?
5. Nếu có `169.254.x.x`, đã kiểm tra DHCP/link/VLAN trước khi quy lỗi server chưa?
6. Có kiểm tra gateway/default route và các route **cụ thể hơn `/0`**, cộng route/interface metric chưa?
7. Có đối chiếu source IP/interface **dự kiến** với `LocalAddress` của socket thực không?
8. Có hiểu `fe80::` là IPv6 link-local và gateway `fe80::...` có thể hoàn toàn hợp lệ chưa?
9. Có xác định DNS theo interface/NRPT/suffix/cache và phân biệt `-Server` với resolver bình thường chưa?
10. Có so A và AAAA, IPv4/IPv6 path, source selection và fallback khi dual-stack không?
11. Có phân biệt ping, route lookup, TCP connect, TLS và HTTP từng lớp, không dùng một phép thử kết luận mọi thứ chưa?
12. Nếu dùng curl, có giữ đúng hostname/SNI/TLS verification và ghi rõ có/không qua proxy chưa?
13. Nếu nghi firewall/drop, có đối chứng route, local/remote socket và logs/capture đa điểm trước khi quy một rule chưa?
14. Có tránh `ipconfig /release /renew /flushdns`, network reset, chỉnh metric/DNS trước khi bảo toàn chứng cứ không?
15. Báo cáo có **observed / hypothesis / not proven**, owner, phê duyệt và phép kiểm chứng/rollback chưa?

## Ghi nhớ

**Adapter đang Up, có IP, có gateway hoặc DNS được cấu hình không đồng nghĩa đó là adapter thực sự được ứng dụng dùng.** Trên Windows, phải đi từ **FQDN/IP đích → resolver/DNS policy → route cụ thể và metric → source IP/interface → TCP/UDP → TLS/HTTP**, đồng thời kiểm tra socket/proxy của tiến trình thật. Dùng `Get-NetAdapter`, `Get-NetIPConfiguration`, `Get-NetIPAddress`, `Get-NetRoute`, `Find-NetRoute`, `Resolve-DnsName`, `Test-NetConnection` và `Get-NetTCPConnection` trong **cùng cửa sổ lỗi** để thu chứng cứ. Không sửa DNS, gateway, VPN metric hoặc reset mạng cho đến khi đã xác định đúng lớp lỗi, điểm đo, owner và phương án kiểm chứng/rollback.
