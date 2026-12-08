# Đối chiếu bảng định tuyến, metric giao diện và lựa chọn địa chỉ nguồn

## Mục tiêu học tập

Trong chương **Chẩn đoán Windows** của mô-đun **NETWORK_TROUBLESHOOTING**, người vận hành có thể gặp các triệu chứng như “Wi-Fi vào Internet được nhưng VPN không tới mạng nội bộ”, “hai adapter đều có gateway, ứng dụng lại gửi theo đường khác”, “firewall thấy một source IP ngoài dự kiến” hoặc “IPv4 hoạt động nhưng IPv6 timeout”. Chẩn đoán đúng đòi hỏi phân biệt **địa chỉ đích được DNS/ứng dụng chọn**, **route tới đích**, **metric của route và giao diện**, **source address** và **đường đi của kết nối thật**.

Windows có thể đồng thời sử dụng Ethernet, Wi-Fi, VPN, Hyper-V/WSL virtual interfaces, IPv4 và IPv6. Chỉ nhìn một dòng metric thấp nhất hoặc một địa chỉ IP trên adapter **không đủ** xác định nguồn/đường mà socket dùng. Bài này hướng dẫn quan sát có mục tiêu bằng `Get-NetRoute`, `Get-NetIPInterface`, `Get-NetIPAddress`, `Find-NetRoute`, `Test-NetConnection`, `route print` và log/packet capture để khoanh vùng, **không chỉnh cấu hình theo phỏng đoán**.

Sau bài học, bạn có thể:

1. Giải thích **longest-prefix match**, default route, host/subnet route, next hop và route on-link.
2. Ghép `RouteMetric` với `InterfaceMetric` khi đánh giá những route ứng viên cùng độ cụ thể.
3. Đọc địa chỉ IPv4/IPv6, interface index, `AutomaticMetric`, `SkipAsSource` và trạng thái địa chỉ.
4. Dùng `Find-NetRoute -RemoteIPAddress` xác minh route và source address dự kiến, biết giới hạn của nó.
5. So `Test-NetConnection` và `Get-NetTCPConnection` với route table để phân biệt route được dự đoán và flow TCP thật.
6. Phân tích VPN split/full tunnel, Wi-Fi/Ethernet, IPv6 default route, DNS A/AAAA và network compartment/virtualization.
7. Phân biệt routing với DNS, TCP, TLS, HTTP/gRPC và firewall/NAT.
8. Ghi một báo cáo có mốc UTC, IP nguồn/đích thực tế, interface/metric và giả thuyết còn cần kiểm chứng.

> **Nguyên tắc:** **route khớp prefix dài hơn được ưu tiên trước việc so metric thông thường**. RouteMetric nhỏ không bảo đảm thắng một route cụ thể hơn; default route IPv4 có metric thấp không tự quyết định ứng dụng dùng IPv4 thay vì IPv6.

## 1. Năm quyết định khác nhau của một kết nối

Giả sử client Windows gọi `https://api.example.test/health`:

~~~text
Ứng dụng cần truy cập hostname
               |
               v
DNS/cache trả A/AAAA, client chọn destination IP
               |
               v
IP route lookup -> route/prefix/ifIndex/next hop
               |
               v
Source address selection -> local IP phù hợp
               |
               v
TCP connection -> local IP:port / remote IP:443
               |
               v
TLS/SNI/certificate -> HTTP response hoặc lỗi
~~~

| Giai đoạn | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| DNS | Hostname trả IP nào? | `Resolve-DnsName` và app log |
| Đường | Destination match route nào? | `Get-NetRoute`, `Find-NetRoute` |
| Interface | Route dùng adapter/index nào? | `Get-NetIPInterface`, `Get-NetAdapter` |
| Source | Local IP nào được chọn? | `Find-NetRoute`, `Get-NetIPAddress`, socket |
| Kết nối | TCP dùng remote/local IP thực nào? | `Test-NetConnection`, `Get-NetTCPConnection` |
| Ứng dụng | TLS/HTTP thực sự thành công? | cURL/TLS/HTTP logs và request ID |

DNS query output **không chắc giống resolver/cache của browser**. Một browser có thể chạy Happy Eyeballs, tái sử dụng TCP connection hoặc dùng proxy, khiến địa chỉ thật khác IP vừa được liệt kê trong PowerShell.

## 2. Đọc các trường trong bảng route

Ví dụ route **minh họa**:

~~~text
DestinationPrefix: 198.51.100.0/24
NextHop:           192.0.2.1
InterfaceIndex:    12
InterfaceAlias:    Ethernet
RouteMetric:       10
PolicyStore:       ActiveStore
~~~

- **DestinationPrefix**: mạng/host đích được route bao phủ.
- **PrefixLength**: số bit prefix; IPv4 `/32` chỉ một host, `/24` một subnet và `/0` là default route.
- **NextHop**: IP router kế tiếp, hoặc ký hiệu/on-link route không dùng gateway L3 theo định dạng tương ứng.
- **InterfaceIndex** (`ifIndex`): khóa nối route với cấu hình adapter và source IP.
- **InterfaceAlias**: tên dễ đọc; có thể thay đổi khi adapter được tạo lại.
- **RouteMetric**: trọng số của bản thân route.
- **InterfaceMetric**: trọng số của IP interface, phải đọc từ `Get-NetIPInterface`.
- **PolicyStore**: phạm vi cấu hình/route store, không trực tiếp cho biết packet đã đi qua hop nào.

### 2.1. Các prefix nên nhận ra ngay

| Prefix | Vai trò |
| --- | --- |
| `0.0.0.0/0` | Default route IPv4 |
| `::/0` | Default route IPv6 |
| `192.0.2.0/24` | IPv4 subnet/on-link tùy route |
| `198.51.100.20/32` | IPv4 host route |
| `2001:db8:20::/64` | IPv6 subnet route |
| `2001:db8:20::10/128` | IPv6 host route |

Nếu `NextHop` được công cụ thể hiện là `0.0.0.0` hoặc `::` trong một on-link route, đó **không phải địa chỉ router 0.0.0.0/:: để ping**. Phải đọc ý nghĩa “on-link” và interface gắn với route.

### 2.2. Active routes khác persistent routes

Route do VPN, DHCP, Router Advertisement hoặc static configuration tạo có thể **chỉ hoạt động khi interface đang Up**. Một persistent route không bảo đảm đang được dùng; một route active có thể mất khi VPN ngắt. Ghi thời điểm/PolicyStore trước khi so.

~~~powershell
# Chỉ đọc, không thêm hoặc xóa route.
Get-NetRoute -PolicyStore ActiveStore
route print -4
route print -6
~~~

Không đọc một bảng route nhiều giờ sau sự cố rồi khẳng định trạng thái ấy đã tồn tại vào lúc request lỗi.

## 3. Longest-prefix match: quy tắc ưu tiên đầu tiên

Giả sử Windows có các route IPv4 cùng hợp lệ:

| Prefix | Interface | Next hop | Metric tổng giả định |
| --- | --- | --- | ---: |
| `0.0.0.0/0` | Wi-Fi | `192.0.2.1` | 10 |
| `198.51.100.0/24` | VPN | `10.8.0.1` | 70 |
| `198.51.100.20/32` | Ethernet | `192.0.2.254` | 100 |

Với destination `198.51.100.20`, route `/32` khớp cụ thể nhất nên thường được ưu tiên **dù metric 100 lớn hơn 10**. Với destination `198.51.100.21`, route `/32` không khớp, nên route `/24` ưu tiên hơn default `/0`.

**Không có quy tắc “giao diện có metric nhỏ nhất nhận tất cả traffic”.** Chỉ so metric **sau khi xác định những route ứng viên phù hợp và độ dài prefix cạnh tranh**.

### 3.1. Khi cùng prefix, tổng metric quan trọng

Giả sử hai route cùng `203.0.113.0/24`:

| Route | RouteMetric | InterfaceMetric | Tổng tham khảo |
| --- | ---: | ---: | ---: |
| Ethernet | 10 | 20 | 30 |
| VPN | 5 | 45 | 50 |

Trong ngữ cảnh thông thường của Windows, **RouteMetric + InterfaceMetric** giúp chọn giữa những route cùng prefix; Ethernet được ưu tiên trong ví dụ vì tổng 30 thấp hơn 50. Nếu chỉ nhìn RouteMetric 5 của VPN và bỏ InterfaceMetric 45 thì kết luận sẽ sai.

Đây là **mô hình đơn giản**. Trong thực tế còn route state, interface state, policy, routing compartment, source constraints và các cơ chế chọn đường/ECMP. Khi kết quả khó giải thích, dùng `Find-NetRoute` trên đích **cụ thể**, không tự chọn dòng route bằng mắt.

### 3.2. IPv4 và IPv6 không so metric trực tiếp với nhau

IPv4 `0.0.0.0/0` và IPv6 `::/0` thuộc **hai address families khác nhau**. Việc client thử A hay AAAA trước còn phụ thuộc DNS, source/destination address selection và Happy Eyeballs của ứng dụng. Không kết luận “IPv4 được dùng vì default metric 10 thấp hơn IPv6 metric 25”.

## 4. Phân biệt RouteMetric, InterfaceMetric và AutomaticMetric

Trên Windows, `RouteMetric` là thông số riêng của route; `InterfaceMetric` là thông số giao diện cho address family tương ứng. Khi `AutomaticMetric` bật, Windows có thể tự tính metric giao diện dựa trên thuộc tính link/driver và chính sách, **không bảo đảm phản ánh throughput WAN đo thực tế**.

~~~powershell
# Giao diện và metric của từng family.
Get-NetIPInterface |
    Select-Object InterfaceIndex, InterfaceAlias, AddressFamily, ConnectionState, AutomaticMetric, InterfaceMetric, NlMtu

# Default routes.
Get-NetRoute -AddressFamily IPv4 -DestinationPrefix "0.0.0.0/0"
Get-NetRoute -AddressFamily IPv6 -DestinationPrefix "::/0"

# Bảng active route theo family.
Get-NetRoute -AddressFamily IPv4 -PolicyStore ActiveStore
Get-NetRoute -AddressFamily IPv6 -PolicyStore ActiveStore
~~~

### 4.1. Metric không phải latency hoặc packet loss

`InterfaceMetric=20` không có nghĩa 20 ms RTT, 20 Mbps hoặc 20% packet loss. Đó là trọng số route selection. Virtual/VPN adapters có thể báo link speed khác xa tốc độ tunnel thực, vì vậy **metric tự động không phải thước đo chất lượng đường**.

### 4.2. Cẩn trọng với cột Metric trong route print

`route print` có cột Metric theo cách bảng truyền thống trình bày, có thể đã phản ánh metric tổng hợp của đường. `Get-NetRoute` hiển thị `RouteMetric` riêng còn `Get-NetIPInterface` hiển thị `InterfaceMetric`. **Không cộng InterfaceMetric thêm lần nữa vào số Metric đã được công cụ trình bày như metric hiệu dụng**.

Khi báo cáo, luôn ghi **metric lấy từ lệnh nào**, và nếu tính tổng thì nêu rõ hai thành phần.

### 4.3. Không chỉnh metric để “thử xem ứng dụng có chạy không”

`Set-NetIPInterface`, `Set-NetRoute`, `route add/delete/change` có thể thay đường đi cho VPN, RDP, SMB, DNS, HTTP và ứng dụng khác; nguy cơ làm mất kết nối quản trị hoặc đi sai chính sách egress. Bước đầu tiên phải là **đọc, giữ baseline, lập giả thuyết**. Chỉ thay đổi khi có owner, phê duyệt, canary và rollback.

## 5. Xác minh đúng giao diện và ifIndex

~~~powershell
# Adapter hiện có, có thể bao gồm Wi-Fi, Ethernet, VPN.
Get-NetAdapter |
    Select-Object Name, InterfaceDescription, ifIndex, Status, LinkSpeed, MacAddress

# Virtual/hidden interfaces nếu cần và được phép quan sát.
Get-NetAdapter -IncludeHidden |
    Select-Object Name, ifIndex, Status, InterfaceDescription

# IP interface index và metric.
Get-NetIPInterface |
    Select-Object InterfaceIndex, InterfaceAlias, AddressFamily, ConnectionState, InterfaceMetric, AutomaticMetric, NlMtu
~~~

InterfaceIndex cho phép ghép route, interface IP và địa chỉ. **Alias có thể giống nhau theo cách hiển thị, còn ifIndex có thể thay đổi** sau VPN reconnect, driver update hoặc adapter recreate; không lưu ifIndex nhiều tháng rồi mặc định nó vẫn mô tả cùng interface.

### 5.1. Ethernet, Wi-Fi, VPN, vEthernet và WSL

- Adapter vật lý có link speed, driver, IP và gateway theo LAN.
- VPN có thể là tunnel interface và routes chỉ tới prefixes nội bộ (split tunnel) hoặc default route (full tunnel).
- Hyper-V `vEthernet` và WSL2/container thường có routes on-link tới mạng ảo, không tự nhận mọi traffic Internet.
- Loopback `127.0.0.1`/`::1` chỉ có phạm vi local.
- Một adapter `Status=Up` không có nghĩa destination bạn đang hỏi sẽ dùng nó; phải có route khớp.

### 5.2. Network profile là tín hiệu phụ, không phải route proof

~~~powershell
Get-NetConnectionProfile |
    Select-Object InterfaceIndex, InterfaceAlias, NetworkCategory, IPv4Connectivity, IPv6Connectivity
~~~

Network category có thể ảnh hưởng firewall profile; `IPv4Connectivity`/`IPv6Connectivity` là đánh giá network connectivity của OS, **không chứng minh một TCP port cụ thể reachable** và không thay `Find-NetRoute`.

## 6. Get-NetIPAddress: những nguồn địa chỉ có thể dùng

~~~powershell
# IPv4 addresses và những thuộc tính liên quan tới nguồn.
Get-NetIPAddress -AddressFamily IPv4 |
    Select-Object InterfaceAlias, InterfaceIndex, IPAddress, PrefixLength, AddressState, SkipAsSource, PrefixOrigin, SuffixOrigin

# IPv6 có thể có nhiều địa chỉ tạm thời, deprecated hoặc link-local.
Get-NetIPAddress -AddressFamily IPv6 |
    Select-Object InterfaceAlias, InterfaceIndex, IPAddress, PrefixLength, AddressState, SkipAsSource, PrefixOrigin, SuffixOrigin, PreferredLifetime, ValidLifetime
~~~

Một interface có nhiều IP không có nghĩa tất cả đều được OS dùng làm source như nhau. Cần đọc AddressState, scope, source selection policy, `SkipAsSource`, route và hành vi socket.

### 6.1. AddressState

Các trạng thái như `Preferred`, `Deprecated`, `Tentative` và `Duplicate` có ý nghĩa vận hành khác nhau. Một địa chỉ Tentative/Duplicate có thể chưa dùng được bình thường; Deprecated thường không được ưu tiên cho outbound connection mới trong các tình huống phù hợp.

### 6.2. SkipAsSource

`SkipAsSource=True` là tín hiệu Windows không tự chọn địa chỉ ấy làm source trong các trường hợp áp dụng, và còn ảnh hưởng hành vi đăng ký địa chỉ trong DNS. Nhưng ứng dụng tự `bind()` một IP, route/policy khác hoặc proxy có thể tạo kết quả khác dự đoán.

~~~text
Ethernet ifIndex 12:
  192.0.2.40/24   Preferred, SkipAsSource=False
  192.0.2.41/24   Preferred, SkipAsSource=True

Đích 198.51.100.20 qua Ethernet:
  Windows có thể chọn 192.0.2.40 cho socket không bind source.
  Không được kết luận cho mọi ứng dụng nếu chưa đo local IP thật.
~~~

### 6.3. Link-local không chứng minh Internet route

IPv4 `169.254.0.0/16` thường là APIPA/link-local khi không có IPv4 DHCP usable; IPv6 `fe80::/10` hoạt động trong phạm vi link/interface. **Có link-local IPv6 không đồng nghĩa có IPv6 Internet**, cần route/global source thích hợp.

## 7. Find-NetRoute: trả lời “đích cụ thể đi đâu và dùng source nào?”

~~~powershell
# Chỉ route/source lookup, không phát TCP/UDP đến endpoint.
Find-NetRoute -RemoteIPAddress "198.51.100.20"

# Với IPv6 destination.
Find-NetRoute -RemoteIPAddress "2001:db8:20::10"
~~~

`Find-NetRoute` trả thông tin route và local source phù hợp theo kernel/current routing context của PowerShell, với cấu trúc output tùy Windows version. Hãy lưu **route, next hop, interface và source address** thực được cmdlet báo.

### 7.1. Khi output khác suy đoán

Kiểm tra theo thứ tự:

1. Đích thật sau DNS là IP nào?
2. Route active có prefix dài nhất phù hợp là route nào?
3. Nếu cùng prefix, RouteMetric và InterfaceMetric là bao nhiêu?
4. Interface/next hop đang Up và có usable source không?
5. `SkipAsSource`, AddressState và IPv4/IPv6 family ra sao?
6. VPN/virtual route, compartment, application source bind hay proxy có làm thay context không?

### 7.2. Find-NetRoute có giới hạn

Đây là **lựa chọn dự kiến**, không phải xác nhận app đã truyền packet tới server. Kết quả có thể khác socket thực nếu app tự bind local IP, dùng policy/routing compartment khác, chạy trong container/WSL, qua proxy hoặc route thay đổi giữa hai thời điểm. Đối chiếu local/remote IP của flow thật khi có thể.

## 8. Test-NetConnection: chẩn đoán route khác TCP connect

### 8.1. TCP connectivity (có tạo traffic nhỏ)

~~~powershell
# Chỉ kiểm tra trên endpoint/port được phép.
Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName "198.51.100.20" -Port 443 -InformationLevel Detailed
~~~

Output có thể bao gồm `RemoteAddress`, `SourceAddress`, `InterfaceAlias` và `TcpTestSucceeded`. Thông tin thực có thể khác theo Windows/PowerShell version.

- TCP connect thành công **không chứng minh** TLS certificate hoặc HTTP status 200.
- `PingSucceeded=False` không tự phủ định TCP vì ICMP Echo có thể bị chặn.
- TCP connect thất bại không tự xác định route sai: server có thể không listen, firewall deny hoặc SYN-ACK không về.

### 8.2. Chế độ route diagnosis (không phải tải ứng dụng)

~~~powershell
# Truy vấn routing lựa chọn tới IP đích.
Test-NetConnection -ComputerName "198.51.100.20" -DiagnoseRouting -InformationLevel Detailed
~~~

Một số bản hỗ trợ ràng buộc source/interface khi diagnose, nhưng phải kiểm tra cú pháp qua `Get-Help Test-NetConnection -Full` tại chính host; các parameter sets có thể không cho kết hợp `-Port` với `-DiagnoseRouting`. Không xem lỗi cú pháp của cmdlet là bằng chứng network timeout.

## 9. route print và netsh: công cụ đọc để đối chiếu

~~~powershell
# Bảng IPv4/IPv6 truyền thống, bao gồm thông tin persistent nếu có.
route print -4
route print -6

# IP interface index và metric theo command-line truyền thống.
netsh interface ipv4 show interfaces
netsh interface ipv6 show interfaces

# IPv6 prefix policy; chỉ đọc.
netsh interface ipv6 show prefixpolicies
~~~

**IPv6 prefix policy** ảnh hưởng **source/destination address selection**, không phải một dòng IP route có thể so trực tiếp với RouteMetric. Đừng dùng precedence/label của IPv6 policy table để tuyên bố Windows đã kết nối tới AAAA nào nếu chưa biết socket thực.

**Tuyệt đối tránh trong bước đọc:** `route add/delete/change`, `New-NetRoute`, `Set-NetRoute`, `Set-NetIPInterface`, `netsh interface ipv6 set prefixpolicy`.

## 10. IPv4 source selection: chọn địa chỉ phù hợp route

Cùng một interface có thể có nhiều IPv4; OS cần chọn một địa chỉ nguồn phù hợp với route cho socket outbound (trừ khi ứng dụng đã bind địa chỉ cụ thể).

~~~text
IfIndex 12, Ethernet:
  192.0.2.40/24   SkipAsSource=False
  192.0.2.41/24   SkipAsSource=True

Route:
  198.51.100.0/24 via 192.0.2.1 (Ethernet)

Không có explicit bind:
  Source dự kiến có thể là 192.0.2.40.
Có explicit bind 192.0.2.41:
  Source thực có thể khác, hoặc connect thất bại.
~~~

Source IP khác **NextHop**: `192.0.2.1` là router, không phải source IP của client. Trên VPN, inner source IP có thể là tunnel IP, còn outer encrypted packets dùng địa chỉ Wi-Fi/Ethernet.

Nếu firewall phía đích thấy source IP khác IP local trên Windows, xét **NAT/SNAT/VPN egress/proxy** trước khi kết luận Windows chọn sai nguồn.

## 11. IPv6 source selection, scope và temporary addresses

IPv6 có nhiều loại địa chỉ: global unicast, ULA `fc00::/7`, link-local `fe80::/10`, temporary/privacy, deprecated và tentative. Source selection chịu ảnh hưởng scope, route, prefix policy và address state.

~~~powershell
Get-NetIPAddress -AddressFamily IPv6 |
    Select-Object InterfaceAlias, InterfaceIndex, IPAddress, AddressState, PrefixOrigin, SuffixOrigin, SkipAsSource

Get-NetRoute -AddressFamily IPv6 -DestinationPrefix "::/0"
netsh interface ipv6 show prefixpolicies
Find-NetRoute -RemoteIPAddress "2001:db8:20::10"
~~~

Có `::/0` chưa chứng minh endpoint AAAA reachable: cần usable source, next-hop reachability, Neighbor Discovery, firewall và return path. Địa chỉ temporary có thể được Windows chọn làm source khiến allow-list theo IPv6 source khác dự kiến.

**Không so metric IPv4 default và IPv6 default để đoán family thắng.** Client chọn DNS A/AAAA và có thể Happy Eyeballs race connections; cần actual remote/local IP và timestamps.

## 12. VPN split tunnel: prefix cụ thể hơn thắng default route

~~~text
Wi-Fi:
  0.0.0.0/0             via 192.0.2.1   metric tổng 15

Corporate VPN:
  10.20.0.0/16          qua VPN         metric tổng 35
  198.51.100.0/24       qua VPN         metric tổng 35

Destination 198.51.100.20 -> VPN /24
Destination 203.0.113.50  -> Wi-Fi default /0
~~~

Wi-Fi metric 15 **không lấn át route VPN /24** dành cho destination cụ thể. Một VPN full-tunnel có thể cài default IPv4, default IPv6 hoặc cả hai; một VPN split-tunnel chỉ đưa các prefix được định nghĩa qua tunnel.

### 12.1. Những trường hợp cần phân biệt

- VPN có IPv4 prefix route nhưng không có IPv6 route tương ứng: A và AAAA có thể đi hai đường khác nhau.
- VPN thay DNS suffix/resolver: hostname nội bộ có thể trả destination IP khác trước khi kết nối VPN.
- VPN reconnect: routes và interface metric thay đổi theo thời gian.
- Có nhiều default routes: không nhất thiết là lỗi; quyết định còn prefix/matching routes.
- Route VPN tồn tại nhưng service không mở port hoặc firewall không allow: route selection đúng vẫn có thể TCP timeout.

Không tắt VPN hoặc điều chỉnh metric chỉ để “test” khi chưa có quyền, baseline và đánh giá ảnh hưởng truy cập doanh nghiệp.

## 13. DNS A/AAAA: địa chỉ đích thực tế trước khi tra route

Một hostname có thể trả nhiều A và AAAA, CNAME hoặc dữ liệu khác nhau theo resolver/VPN/CDN. Nếu người dùng báo lỗi với **hostname**, phải xác định **destination IP nào thật sự được thử** trước khi đối chiếu route.

~~~powershell
# Chỉ đọc DNS theo resolver của phép gọi PowerShell.
Resolve-DnsName -Name "api.example.test" -Type A
Resolve-DnsName -Name "api.example.test" -Type AAAA

# DNS servers theo từng interface, đọc thôi.
Get-DnsClientServerAddress |
    Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, ServerAddresses

# DNS suffix của từng adapter khi cần phân tích split DNS.
Get-DnsClient |
    Select-Object InterfaceAlias, InterfaceIndex, ConnectionSpecificSuffix
~~~

**Giới hạn:**

- `Resolve-DnsName` không chắc dùng cùng cache, resolver hoặc DoH của browser/app.
- Một client có thể **thử IPv6 rồi chọn IPv4** qua Happy Eyeballs; DNS answer order không phải SYN order.
- Ứng dụng có proxy có thể gửi DNS hostname tới proxy để **proxy resolve**, không phải máy client resolve.
- CDN có thể trả nhiều addresses; một backend IPv6 hỏng không chứng minh mọi IPv6 backend hỏng.
- Nếu VPN đổi DNS resolver/suffix, hostname có thể trỏ tới **IP khác**, khiến route khác **mà không cần metric thay**.

### 13.1. Quy trình cho hostname

1. Ghi hostname, URL, resolver được dùng, A/AAAA, TTL và thời điểm UTC.
2. Ghi **RemoteAddress thực** từ kết nối TCP/app log nếu có.
3. Truy vấn `Find-NetRoute` **đối với remote IP ấy**, không chọn tùy tiện IP đầu tiên trong DNS.
4. Nếu remote IP khác dữ liệu DNS shell vừa trả, kiểm tra caching, DNS split policy, CDN, proxy hoặc connection reuse.

## 14. Get-NetTCPConnection: xác nhận source và remote IP của socket thật

`Find-NetRoute` là lựa chọn dự kiến; `Get-NetTCPConnection` có thể xem **những sockets TCP đang tồn tại thực** trong TCP/IP stack mà cmdlet truy vấn.

~~~powershell
# Tất cả TCP connections established (chỉ đọc).
Get-NetTCPConnection -State Established |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# Khoanh các flows có remote TCP port 443.
Get-NetTCPConnection -State Established |
    Where-Object { $_.RemotePort -eq 443 } |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

# PID đã biết từ connection; chỉ đọc process name.
Get-Process -Id 2345 |
    Select-Object Id, ProcessName
~~~

Cần ghép cùng flow 4-tuple (**source IP:port và destination IP:port**), process và thời điểm. Một kết nối TCP ngắn có thể đóng giữa hai snapshot, nên **không thấy một dòng không chứng minh không từng có connection**.

### 14.1. Ba nguồn về source IP có ý nghĩa khác nhau

| Nguồn | Trả lời | Không trả lời |
| --- | --- | --- |
| `Get-NetIPAddress` | IP nào có trên máy và trạng thái | Socket đã dùng IP nào |
| `Find-NetRoute` | Đường và source IP dự kiến cho đích | Application có bind/proxy không |
| `Get-NetTCPConnection` | Local IP của TCP socket đang tồn tại | Source sau NAT ở firewall ngoài |
| Server/firewall log | Source IP mà phía đích thực nhìn thấy | Local source trên host trước NAT |

Ví dụ Windows có socket local `192.0.2.40` nhưng firewall đối tác thấy `203.0.113.80`. Cần xét **SNAT/VPN egress/NAT gateway hoặc proxy**, không mặc định Windows đã tự gán 203.0.113.80 lên Ethernet.

### 14.2. Một socket đã established vẫn có thể dùng route thay đổi

VPN hoặc interface có thể đổi trạng thái sau khi connection mở. Một lookup route mới sau sự kiện không chắc giống route của flow đã bắt đầu trước đó; network stack có thể dùng state/cache và app có thể reconnect. Ghi thời gian của cả socket và route snapshot.

### 14.3. UDP và QUIC cần công cụ khác

~~~powershell
# UDP endpoints, chỉ đọc. Không có TCP State/handshake.
Get-NetUDPEndpoint |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

UDP endpoint không hiển thị remote peer giống TCP connection thông thường; QUIC/HTTP3 chạy UDP còn có connection IDs và congestion/retry riêng. Không tìm QUIC connection trong `Get-NetTCPConnection` rồi tuyên bố browser không gửi traffic.

## 15. Proxy, Hyper-V, WSL và routing compartment

### 15.1. HTTP proxy thay đổi destination của kết nối Windows

~~~text
Browser Windows -- TCP tới proxy:8080 --> Proxy P
                                              |
                                              v
                                   DNS + TCP tới origin API:443
~~~

Khi ứng dụng dùng HTTP(S) proxy, **destination để Windows tra route là proxy IP**, không phải A/AAAA của origin. Proxy có thể tự resolve hostname, chọn IPv4/IPv6 và tạo connection độc lập.

Nếu browser bị HTTP 502/504, `Find-NetRoute` trên IP origin từ Windows client có thể **không liên quan tới flow đã lỗi**. Cần xem proxy configuration, client→proxy TCP socket, proxy→upstream route và request ID trong log.

### 15.2. Hyper-V, WSL2, container và virtual switch

Một app chạy trong VM/WSL2/container có thể có **bảng route riêng** bên trong guest/network namespace, trong khi Windows host nhìn thấy `vEthernet`, vSwitch và NAT. Host `Get-NetRoute` không tự đại diện mọi route trong guest.

~~~text
Windows host
  Ethernet/Wi-Fi public route
  vEthernet virtual subnet
       |
       v
WSL2/VM/Container guest
  guest IP/source/routes
       |
       v
Host NAT, virtual switch, physical egress
~~~

Để điều tra, cần biết **process ứng dụng chạy ở host hay guest**, và đọc route/source tại ngữ cảnh đó bằng công cụ thích hợp, không trộn guest source với host NAT egress.

### 15.3. Routing compartments và source constraints

Windows có thể duy trì nhiều **network compartments** cho networking/virtualization. `Find-NetRoute` trong shell hiện tại không luôn tái hiện route table hoặc source choice của process ở compartment khác. Nếu có dấu hiệu lệch, ghi host/guest/compartment, process ID và actual connection tuple; tránh chỉnh default route của host khi lỗi nằm trong guest.

### 15.4. Full tunnel không bảo đảm tất cả traffic ở một family

VPN có thể cài default IPv4 qua tunnel nhưng IPv6 vẫn đi Wi-Fi, hoặc ngược lại. Nếu hostname dual-stack, browser có thể chọn địa chỉ họ khác. Điều tra phải gồm **DNS A/AAAA, default IPv4/IPv6, source selection và socket thật**, không chỉ trạng thái VPN “Connected”.

## 16. Nhiều default gateways và route cụ thể chồng lấn

Giả sử Windows có:

~~~text
0.0.0.0/0   Ethernet   total metric 35
0.0.0.0/0   Wi-Fi      total metric 15
10.40.0.0/16 VPN       total metric 80
10.40.5.0/24 Ethernet  total metric 120
~~~

- Đích `8.8.8.8` (nếu chỉ có hai default routes phù hợp) có thể đi Wi-Fi do metric thấp hơn.
- Đích `10.40.7.10` có thể đi VPN `/16`.
- Đích `10.40.5.20` có thể đi Ethernet `/24` dù metric 120.

**Địa chỉ chỉ dùng để minh họa logic**, không phải lệnh yêu cầu ping hoặc truy cập các IP đó. Những route này phải đang hợp lệ và cùng context; thực tế còn policy/caching/ECMP.

### 16.1. Equal metric và ECMP

Nếu nhiều route có cùng prefix và metric tương đương, kết quả có thể chịu ảnh hưởng cách Windows xử lý routes có chi phí bằng nhau, flow hashing, interface state và policy. **Không hứa tất cả packets của một flow chia đều** giữa hai NIC, và không lấy thứ tự in ra làm bảo đảm tuyến được dùng. Kiểm chứng theo đúng destination/connection.

### 16.2. On-link route không nhất thiết có router gateway

Một subnet on-link có thể hiển thị NextHop `0.0.0.0` hoặc “On-link”. Điều đó nói tới forwarding L3 **trực tiếp trên interface được gắn**, nhưng vẫn cần ARP (IPv4) hoặc Neighbor Discovery (IPv6) để liên lạc tới next-hop/link-local peer.

Nếu route đúng mà TCP timeout, còn có thể do neighbor resolution thất bại, VLAN/SSID isolation, switch, host firewall hoặc server không listen.

### 16.3. Kiểm tra neighbor cache có giới hạn

~~~powershell
# Neighbor cache trên Windows; chỉ đọc.
Get-NetNeighbor -AddressFamily IPv4 |
    Select-Object InterfaceIndex, IPAddress, LinkLayerAddress, State

Get-NetNeighbor -AddressFamily IPv6 |
    Select-Object InterfaceIndex, IPAddress, LinkLayerAddress, State
~~~

Một entry `Stale` không tự có nghĩa link hỏng: neighbor cache có các trạng thái bình thường. Không xóa ARP/neighbor cache để “thử” trước khi ghi baseline; khi cần xem ARP/ND thực trên dây, dùng packet capture được phép.

## 17. Phân biệt lỗi routing với firewall, TCP, TLS và HTTP

| Dấu hiệu | Lớp nghi vấn | Bước phân biệt |
| --- | --- | --- |
| `Find-NetRoute` không có route phù hợp | Routing/source | Route active, gateway, interface Up |
| Destination match VPN prefix nhưng source là interface khác | Route/source/compartment | Route, `SkipAsSource`, binding, guest/proxy |
| Route đúng, TCP connect timeout | Firewall/network/listener/return path | `Test-NetConnection`, server listener, packet trace |
| TCP connect bị refused | Listener/RST/policy | Server port/process và RST source |
| TCP connect thành công, TLS verify failure | TLS | SNI, certificate, chain/trust store |
| TCP/TLS OK, HTTP 503/504 | Proxy/application | HTTP logs, request ID, upstream health |
| A hoạt động, AAAA timeout | IPv6/DNS/route/ACL | Route/source từng family và IPv6 packet trace |
| DNS lookup trả IP khác khi bật VPN | Split DNS/resolver | A/AAAA, resolver, suffix, route tới hai IP |
| Ping thất bại nhưng TCP OK | ICMP policy | Không quy ping failure thành TCP loss |
| API dùng HTTP proxy | Client→proxy và proxy→origin | Route theo IP proxy, upstream logs |

### 17.1. Ping không phải TCP/HTTP proof

ICMP Echo có thể bị chặn/rate-limit, trong khi TCP/443 hoạt động. Ngược lại, ping tới router thành công không chứng minh TLS/HTTP lên backend. Nếu cần probe chủ động, chọn endpoint được phép và giới hạn thời gian/số gói.

### 17.2. TCP test thành công không chứng minh source trong ứng dụng giống nhau

`Test-NetConnection` tạo test flow của **PowerShell**, có thể không giống process bind source, VPN compartment, HTTP proxy hoặc browser Happy Eyeballs. Xem actual socket/log của ứng dụng, không áp kết quả một công cụ cho mọi client.

### 17.3. Route lookup chưa kiểm tra chiều về

Một outbound route tới server đúng vẫn có thể lỗi do **return route, asymmetric routing, NAT state, firewall rule hoặc MTU/PMTU**. Nếu SYN rời client nhưng không thấy SYN-ACK, cần capture/log hai phía và đánh giá chất lượng capture, không suy immediate “metric sai”.

## 18. Quy trình chẩn đoán tám bước, ưu tiên lệnh chỉ đọc

### Bước 1 — Ghi triệu chứng gốc

Ghi ứng dụng, URL/hostname, port, IP nguồn/đích nếu biết, mã lỗi nguyên văn, thời gian UTC, client OS/PowerShell version, VPN state, số người ảnh hưởng và có proxy hay không. Một lỗi HTTP 504 khác hẳn “No route to host”.

### Bước 2 — Ghi trạng thái adapter

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

Get-NetAdapter |
    Select-Object Name, ifIndex, Status, LinkSpeed

Get-NetIPInterface |
    Select-Object InterfaceIndex, InterfaceAlias, AddressFamily, AutomaticMetric, InterfaceMetric, ConnectionState
~~~

Mục tiêu là biết ifIndex và IP family; đừng tự chọn “card nhanh nhất” bằng LinkSpeed.

### Bước 3 — Ghi IP local và source policies

~~~powershell
Get-NetIPAddress |
    Select-Object InterfaceIndex, InterfaceAlias, IPAddress, PrefixLength, AddressFamily, AddressState, SkipAsSource
~~~

Xác định usable source IP, IPv4 APIPA, IPv6 link-local, source tạm thời và địa chỉ bị SkipAsSource.

### Bước 4 — Xác nhận đúng destination

~~~powershell
Resolve-DnsName -Name "api.example.test" -Type A
Resolve-DnsName -Name "api.example.test" -Type AAAA
~~~

Nếu ứng dụng có proxy/DNS riêng, dùng app logs/actual remote IP; không tự cho DNS PowerShell là nguồn duy nhất.

### Bước 5 — Đối chiếu route + metric

~~~powershell
Get-NetRoute -PolicyStore ActiveStore
Find-NetRoute -RemoteIPAddress "198.51.100.20"
~~~

Tìm route prefix dài nhất, so RouteMetric và InterfaceMetric khi cần, kiểm tra next hop và interface/source. Ghi cả kết quả từ route print nếu đang xử lý cấu hình Windows truyền thống.

### Bước 6 — Đối chiếu connection thật

~~~powershell
Get-NetTCPConnection -State Established |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
~~~

Nếu chỉ có một socket ngắn không còn tồn tại, ưu tiên logs hoặc một phép TCP connect **nhỏ, có quyền**. Không dùng scan port hàng loạt, throughput test hoặc đổi route để đo.

### Bước 7 — Kiểm tra tầng tiếp theo và đường về

Nếu route/source đúng nhưng TCP timeout, xem firewall, NAT, listener, SYN/ACK và return routing. Nếu TCP OK nhưng TLS/HTTP lỗi, xem SNI/certificate/ALPN, proxy và application logs. Nếu IPv6-only lỗi, kiểm tra IPv6 source/ND/PMTU/ACL.

### Bước 8 — Ghi kết luận có thể kiểm chứng

Phân tách **quan sát** (route + ifIndex + SourceAddress/RemoteAddress) với **giả thuyết** (firewall drop, application bind sai, tunnel policy). Chỉ sau khi có phê duyệt mới đề xuất thay route/metric, có baseline, canary và rollback.

## 19. Mười hai tình huống thực hành có lời giải

### Tình huống A — VPN /24 thắng default Wi-Fi metric thấp

~~~text
Wi-Fi:  0.0.0.0/0         total metric 10
VPN:    198.51.100.0/24  total metric 80
Đích:   198.51.100.20
~~~

**Đáp án/diễn giải:** VPN `/24` khớp cụ thể hơn default `/0`, nên có thể được chọn bất chấp metric 80. Không giảm VPN metric chỉ vì 80 lớn hơn 10. Kiểm tra `Find-NetRoute` và route state.

### Tình huống B — RouteMetric nhỏ nhưng InterfaceMetric lớn

~~~text
Cùng 203.0.113.0/24:
Ethernet RouteMetric=10, InterfaceMetric=20 => tổng 30
VPN      RouteMetric=5,  InterfaceMetric=45 => tổng 50
~~~

**Diễn giải:** Ethernet ưu tiên trong ví dụ cùng prefix và route hợp lệ. Chỉ nhìn VPN RouteMetric 5 rồi kết luận VPN thắng là sai. Ghi các trường của từng cmdlet.

### Tình huống C — Hai default gateways khi cắm Ethernet và Wi-Fi

Host có `0.0.0.0/0` trên cả Ethernet và Wi-Fi; kết nối tới một public IP đổi đường khi unplug Ethernet.

**Diễn giải:** interface state/route metrics có thể đổi; còn chính sách source/routing context. Lấy snapshots trước và sau, `Find-NetRoute`, actual TCP local IP và app logs. Không cho rằng hai default gateways tự động là lỗi.

### Tình huống D — IP nguồn khác kỳ vọng do SkipAsSource

Một Ethernet NIC có `192.0.2.40` với SkipAsSource=False và `192.0.2.41` với True. Người dùng khẳng định mọi outbound connections sẽ dùng .41 vì .41 được thêm sau.

**Diễn giải:** thứ tự thêm IP không phải quy tắc source selection. `SkipAsSource` gợi ý chọn .40 cho socket không explicit bind. Kiểm tra `Find-NetRoute` và `Get-NetTCPConnection` của flow thật.

### Tình huống E — Firewall thấy IP khác Windows socket

Windows socket local `192.0.2.40`, firewall đích thấy `203.0.113.80`.

**Diễn giải:** có thể có SNAT/VPN/proxy egress ở giữa. Không kết luận Windows đã bind public IP. Ghép NAT mappings, egress logs và đường route.

### Tình huống F — IPv6 chỉ có link-local

Host có `fe80::` nhưng thiếu IPv6 default/global usable source. DNS AAAA tồn tại và `Find-NetRoute` cho đích IPv6 không có đường thích hợp.

**Diễn giải:** hiện diện IPv6 link-local không đồng nghĩa IPv6 Internet. Kiểm tra RA/default route, global/ULA address, VPN/IPv6 policy; không tự tắt IPv6.

### Tình huống G — IPv4 và IPv6 đi qua hai egress

VPN đẩy IPv4 routes, còn IPv6 `::/0` đi ISP/Wi-Fi. Một API có cả A/AAAA; chỉ một số browser lỗi.

**Diễn giải:** cần biết browser thử/chọn remote IP nào, route/source theo **mỗi family**, Happy Eyeballs và firewall policies. Không so metric IPv4/IPv6 trực tiếp để đoán kết quả.

### Tình huống H — Host route /32 override VPN subnet

VPN có `198.51.100.0/24`, nhưng một host route `198.51.100.20/32` trỏ Ethernet. Chỉ IP .20 đi sai đường, các IP .21/.22 vẫn qua VPN.

**Diễn giải:** host route /32 cụ thể hơn /24. Xác minh route owner, policy, lịch sử cấu hình; không xóa ngay nếu có mục đích đặc biệt.

### Tình huống I — Route đúng, port 443 timeout

`Find-NetRoute` cho correct VPN interface và source, nhưng `Test-NetConnection -Port 443` thất bại.

**Diễn giải:** route lookup đúng chưa chứng minh TCP connect. Kiểm tra server listener, firewall/ACL, NAT state, SYN-ACK return path, VPN MTU hoặc endpoint availability. Không tự đổi metric.

### Tình huống J — TCP thành công nhưng TLS báo certificate mismatch

Socket TCP đã established từ local source dự kiến, nhưng cURL báo `certificate subject name mismatch`.

**Diễn giải:** chẩn đoán chuyển sang TLS SNI/certificate SAN/chain/CDN routing. Không sửa source selection để chữa lỗi certificate nếu chưa có bằng chứng endpoint IP/TLS config sai theo family.

### Tình huống K — WSL2 dùng địa chỉ khác host

Windows host `Find-NetRoute` dự kiến Wi-Fi source `192.0.2.40`, còn app chạy trong WSL2 có guest source thuộc mạng ảo và NAT.

**Diễn giải:** host route lookup không thay thế guest routing/source, và public egress source có thể bị NAT. Xem đúng guest/container context, vEthernet/WSL integration và remote logs.

### Tình huống L — HTTP proxy đổi destination phải tra route

Browser bật proxy `proxy.example.test:8080`, DNS origin A=`198.51.100.20`. Người điều tra tra route tới origin và bảo browser đang đi VPN; thực tế TCP socket tới proxy IP trên Ethernet.

**Diễn giải:** với proxy, route phía client dùng **proxy destination**, không phải origin. Cần xem proxy config/connection và upstream routing/logs để giải thích HTTP 502/504.

## 20. Bài thực hành mẫu: thu bằng chứng mà không đổi route

Giả sử người dùng báo: “Chỉ khi bật VPN, `api.example.test` chậm/timeout”.

**Chuỗi quan sát theo thứ tự:**

~~~powershell
# 1) Mốc thời gian.
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# 2) Interface state/metrics.
Get-NetIPInterface |
    Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, AutomaticMetric, InterfaceMetric, ConnectionState

# 3) Các local IP cùng source flags.
Get-NetIPAddress |
    Select-Object InterfaceIndex, IPAddress, AddressFamily, PrefixLength, AddressState, SkipAsSource

# 4) DNS answers (có thể khác resolver của app).
Resolve-DnsName -Name "api.example.test" -Type A
Resolve-DnsName -Name "api.example.test" -Type AAAA

# 5) Active routes.
Get-NetRoute -PolicyStore ActiveStore

# 6) Lookup route/source cho IP thực từ app hoặc DNS.
Find-NetRoute -RemoteIPAddress "198.51.100.20"

# 7) Sockets TCP hiện có.
Get-NetTCPConnection -State Established |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
~~~

Không cần chạy tất cả nếu một bước cho kết quả đủ; mục tiêu là đối chiếu **trước/sau VPN** hoặc **client bị lỗi/client không lỗi** mà không tự ngắt VPN trên máy production nếu chưa được phép.

### 20.1. Phép TCP nhỏ sau khi đã đọc đủ baseline

~~~powershell
# Chỉ sau khi có quyền probe đúng endpoint.
Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed
~~~

So `RemoteAddress` và `SourceAddress` trong output với `Find-NetRoute`, xem `TcpTestSucceeded`. Nếu TCP thành công nhưng người dùng vẫn lỗi HTTP, chuyển sang log request/TLS thay vì tiếp tục điều chỉnh routing.

### 20.2. cURL để phân biệt family và HTTP, khi sẵn có

Windows PowerShell 5.1 có thể dùng alias `curl` cho `Invoke-WebRequest`; khi muốn dùng cURL thật hãy gọi `curl.exe` và xác minh binary bằng `curl.exe --version`.

~~~powershell
# Chỉ đọc dữ liệu/GET trên URL được cấp quyền, giới hạn thời gian.
curl.exe -4 --silent --show-error --output NUL --connect-timeout 4 --max-time 10 --write-out "family=v4 local=%{local_ip} remote=%{remote_ip} http=%{http_code} total=%{time_total}\n" "https://api.example.test/health"

curl.exe -6 --silent --show-error --output NUL --connect-timeout 4 --max-time 10 --write-out "family=v6 local=%{local_ip} remote=%{remote_ip} http=%{http_code} total=%{time_total}\n" "https://api.example.test/health"
~~~

**Cảnh báo:** ví dụ hostname dành cho tài liệu, thay bằng URL/endpoint thực được phép. `curl -4/-6` đo cURL path, không đồng nhất behavior browser. Nếu máy đang dùng HTTP proxy, source/remote IP của TCP path có thể là proxy. Không dùng `-k`/`--insecure` để bỏ qua TLS certificate verification vì làm thay điều kiện an toàn và che lỗi chứng chỉ.

### 20.3. Nếu vẫn cần packet capture

Chỉ thu khi cần xác nhận **SYN/SYN-ACK, ICMP, Neighbor Discovery, TCP RST hoặc đường về** tại interface cụ thể. Dùng công cụ tổ chức cho phép như Wireshark/Npcap hoặc Windows tracing theo quy trình, giới hạn thời gian/filter/dung lượng và bảo vệ secrets. **Pcap thiếu gói không chứng minh gói không tồn tại** nếu capture bị drop ở NIC/collector; ghi capture health.

## 21. Mẫu biên bản route/source điều tra

~~~text
Incident ID / người điều tra:
Timestamp UTC và cửa sổ lỗi:
Client Windows version, PowerShell version:
Application, URL/RPC, lỗi nguyên văn, request ID:
VPN state, proxy state, WSL/VM/container context:
DNS A/AAAA trả về, resolver, TTL/cache khi biết:
Destination IP thực mà application đã kết nối/thử:
Address family IPv4/IPv6:
Interface alias/index, adapter state/link speed:
Active routes phù hợp (prefix, NextHop, RouteMetric):
InterfaceMetric và AutomaticMetric tương ứng:
Route có prefix dài nhất:
Route cùng prefix và metric tổng nếu có:
Find-NetRoute selected route/source:
Get-NetIPAddress local IP, state, SkipAsSource:
Get-NetTCPConnection local/remote 4-tuple:
Application explicit source bind hoặc proxy nếu có:
Source IP server/firewall nhìn thấy sau SNAT:
Test-NetConnection TCP result và SourceAddress:
TLS/HTTP/gRPC result và timing:
Network compartment/NAT/VPN mapping:
Neighbor resolution, firewall/route/packet counters:
Các snapshot T0/T1 và biến thay đổi giữa chúng:
Quan sát E1/E2/E3 có timestamp và nguồn:
Các giả thuyết H1/H2 cạnh tranh:
Phép đo đọc an toàn phân biệt giả thuyết:
Đề xuất thay đổi (nếu cần), owner/canary/rollback:
Kết luận thực chứng và điều chưa chứng minh:
~~~

### 21.1. Ví dụ kết luận có căn cứ

> Trong cửa sổ 02:10–02:13 UTC, Windows client C có default IPv4 route qua Wi-Fi với tổng metric 15 và route `198.51.100.0/24` qua VPN với tổng metric 35. Destination API là `198.51.100.20` nên `Find-NetRoute` chọn VPN `/24` vì prefix cụ thể hơn. Địa chỉ nguồn dự kiến thuộc VPN; TCP probe tới :443 không hoàn tất trong thời gian thử. Những dữ kiện này **cho thấy lựa chọn route không bị default Wi-Fi lấn át**, nhưng chưa xác định nguyên nhân TCP timeout. Bước tiếp theo là kiểm tra VPN firewall, route chiều về và listener/capture tại endpoint, không đổi metric theo phỏng đoán.

Báo cáo **không khẳng định “VPN làm hỏng TCP”** nếu chỉ dựa vào một phép route lookup và connect timeout; cần bằng chứng bổ sung về chặng lỗi.

## 22. Bài tập tự đánh giá có đáp án

### Bài 1 — Metric thấp có thắng prefix dài không?

Default Wi-Fi `0.0.0.0/0` có metric 10; VPN `198.51.100.0/24` metric 80. Destination `198.51.100.20` sẽ ưu tiên route nào?

**Đáp án:** VPN `/24` vì cụ thể hơn default `/0`, nếu route hợp lệ và cùng routing context.

### Bài 2 — Hai route cùng prefix

Cùng `203.0.113.0/24`, Ethernet RouteMetric 10 + InterfaceMetric 20; VPN RouteMetric 5 + InterfaceMetric 45. Route nào thường ưu tiên?

**Đáp án:** Ethernet, tổng metric 30 so với 50 trong mô hình thông thường khi cả hai hợp lệ.

### Bài 3 — RouteMetric và cột Metric trong route print

Có nên lấy Metric in từ `route print` rồi cộng thêm InterfaceMetric một lần nữa?

**Đáp án:** không tự động. Phải hiểu con số trong output đã tổng hợp thế nào; `Get-NetRoute` dùng RouteMetric riêng, `Get-NetIPInterface` cho InterfaceMetric.

### Bài 4 — IP đầu tiên trong Get-NetIPAddress

Máy có `192.0.2.40` và `192.0.2.41`, chỉ nhìn thứ tự in ra có biết outbound source không?

**Đáp án:** không. Cần AddressState, SkipAsSource, route/source selection và socket thật/app bind.

### Bài 5 — Find-NetRoute có gửi TCP SYN không?

`Find-NetRoute -RemoteIPAddress 198.51.100.20` chứng minh TCP/443 tới đích mở?

**Đáp án:** không. Nó thực hiện route/source lookup trong context, không kiểm tra TCP listener.

### Bài 6 — TCP test thành công nhưng HTTPS fail

`TcpTestSucceeded=True` còn cURL báo certificate mismatch. Phải xử lý route metric ngay không?

**Đáp án:** không. TCP connect thành công, cần điều tra TLS SNI/certificate/endpoint config.

### Bài 7 — IP source sau NAT

Windows local socket source `192.0.2.40`, firewall đối tác thấy `203.0.113.80`. Windows tự đổi source ngoài NIC?

**Đáp án:** chưa có bằng chứng. NAT/SNAT, VPN egress hoặc proxy ở giữa có thể biến đổi source.

### Bài 8 — IPv6 fe80 đủ ra Internet?

Host có `fe80::` nhưng không có usable global IPv6 route. Có thể nói có IPv6 Internet không?

**Đáp án:** không. Link-local khác global routing; cần source/route/ND thích hợp.

### Bài 9 — So metric hai default route khác family

IPv4 default metric 10, IPv6 default metric 25. Browser chắc chắn dùng IPv4 khi A và AAAA cùng có?

**Đáp án:** không. Client address selection và Happy Eyeballs, DNS/cache, source suitability quyết định attempts/winner.

### Bài 10 — VPN split tunnel

Wi-Fi có default route metric 5, VPN có subnet `10.20.0.0/16` metric 70. Đích `10.20.3.4` route nào?

**Đáp án:** route VPN `/16` cụ thể hơn, nếu active/hợp lệ.

### Bài 11 — Host route override

VPN `198.51.100.0/24` nhưng Ethernet có `198.51.100.20/32`. Vì sao chỉ .20 đi khác?

**Đáp án:** host route `/32` thắng route `/24` đối với đúng .20.

### Bài 12 — App dùng HTTP proxy

Browser kết nối TCP tới proxy, không trực tiếp origin. Muốn tra route tại client thì tra IP nào?

**Đáp án:** IP proxy mà client thực kết nối. Route proxy→origin phải kiểm tra ở proxy hoặc logs hạ tầng tương ứng.

### Bài 13 — WSL2 và host

Một app WSL2 có source khác source gợi ý từ host `Find-NetRoute`. Có chắc Windows host chọn sai route không?

**Đáp án:** không. Guest network namespace/virtual interface/NAT có context khác; quan sát đúng nơi app chạy.

### Bài 14 — Route đúng nhưng TCP timeout

`Find-NetRoute` chọn đúng VPN, TCP/443 timeout. Đã chứng minh metric sai chưa?

**Đáp án:** chưa. Cần kiểm tra listener, ACL/firewall, packet SYN/SYN-ACK, NAT/return route và endpoint.

### Bài 15 — Neighbor state Stale

`Get-NetNeighbor` có State Stale. Có thể gọi link down không?

**Đáp án:** không. Stale có thể là trạng thái cache bình thường; cần link/ARP/ND traffic và connectivity evidence.

### Bài 16 — Chọn phương pháp ít tác động

Khi người dùng phản ánh VPN route sai, nên ưu tiên (a) xóa default route rồi thử lại; (b) lưu `Get-NetRoute`, `Get-NetIPInterface`, `Find-NetRoute`, source IP và logs.

**Đáp án:** (b). Lệnh đọc giữ baseline, giúp phân biệt giả thuyết mà không làm mất kết nối/ảnh hưởng traffic.

## 23. Checklist trước khi sửa route hoặc interface metric

- [ ] Đã ghi triệu chứng, URL/IP, port, lỗi nguyên văn và UTC.
- [ ] Đã xác định host/VM/container/compartment đang chạy ứng dụng.
- [ ] Đã ghi A/AAAA và remote IP thực, không chọn IP đầu tiên trong DNS theo phỏng đoán.
- [ ] Đã phân biệt IPv4 route table với IPv6 route table.
- [ ] Đã tìm **prefix dài nhất khớp destination** trước khi so metric.
- [ ] Đã tách RouteMetric, InterfaceMetric và biết AutomaticMetric có bật không.
- [ ] Đã không cộng trùng metric khi đọc `route print`.
- [ ] Đã ghép interface alias với ifIndex đúng tại thời điểm đo.
- [ ] Đã kiểm tra interface active/virtual/VPN và IP source usable.
- [ ] Đã xem AddressState, SkipAsSource và multiple IPv4/IPv6 addresses.
- [ ] Không coi IPv6 link-local là bằng chứng IPv6 Internet.
- [ ] Đã dùng `Find-NetRoute` cho destination IP cụ thể.
- [ ] Đã biết giới hạn của route lookup nếu app bind source/proxy/compartment riêng.
- [ ] Đã so local/remote IP của socket TCP thực khi có thể.
- [ ] Không coi `TcpTestSucceeded=True` là TLS/HTTP thành công.
- [ ] Đã xét VPN split/full tunnel, route push và DNS split-horizon.
- [ ] Đã xét vEthernet/WSL/NAT và guest routing context.
- [ ] Đã xét on-link ARP/ND, firewall/ACL, return path và server listener nếu TCP lỗi.
- [ ] Không suy router drop chỉ vì một pcap thiếu gói; phải kiểm tra capture quality.
- [ ] Không chạy `Set-NetIPInterface`, `New-NetRoute`, `route delete`, reset stack hoặc tắt IPv6 để thử.
- [ ] Đã có owner/approval/baseline/canary/rollback nếu thay đổi được đề xuất.
- [ ] Kết luận chỉ rõ route, metric, interface, source IP, destination, thời gian và điều chưa chứng minh.

**Kết luận bài học:** khi **đối chiếu bảng định tuyến, metric giao diện và lựa chọn địa chỉ nguồn** trên Windows, phải xác định **địa chỉ đích thật**, tìm **route có prefix khớp dài nhất**, rồi mới xét RouteMetric và InterfaceMetric giữa các đường tương đương. Nguồn IP còn chịu ảnh hưởng địa chỉ usable, SkipAsSource, IPv4/IPv6 policies và application binding; VPN, proxy, NAT, Hyper-V/WSL có thể tạo thêm ngữ cảnh định tuyến. Một kết luận đáng tin phải ghép `Get-NetRoute`, `Get-NetIPInterface`, `Get-NetIPAddress`, `Find-NetRoute` với **flow TCP/log thực**, và không tự thay route/metric trước khi chứng minh chặng lỗi.



