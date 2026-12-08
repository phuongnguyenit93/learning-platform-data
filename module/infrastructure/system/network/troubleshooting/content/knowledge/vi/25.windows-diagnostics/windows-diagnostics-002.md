# Dùng Test-NetConnection để phân biệt kiểm tra ICMP với TCP

Một người dùng Windows báo không truy cập được website HTTPS. Kỹ thuật viên chạy `ping app.example.com` và thấy `Request timed out`, rồi kết luận máy chủ đã mất kết nối. Một người khác chạy `Test-NetConnection -ComputerName app.example.com -Port 443` lại thấy `TcpTestSucceeded : True`. Hai kết quả **không mâu thuẫn**: ICMP Echo và TCP connect kiểm tra hai hành vi khác nhau, có thể chịu firewall, route và chính sách phản hồi khác nhau.

Ngược lại, ping thành công không bảo đảm dịch vụ TCP đang lắng nghe. TCP connect thành công chỉ chứng minh **kết nối TCP tới peer và cổng được chọn có thể thiết lập tại thời điểm kiểm tra**, không chứng minh TLS certificate, HTTP status, auth, gRPC hay backend khỏe. Người phân tích phải ghi rõ nguồn, địa chỉ đích, interface, port, thời điểm và lớp được thử.

Bài thuộc chương **Chẩn đoán Windows**, mô-đun **NETWORK_TROUBLESHOOTING**: xác định triệu chứng và phạm vi ảnh hưởng; kiểm chứng DNS, IP, routing, TCP, TLS, HTTP bằng đo đạc, packet capture và log để khoanh vùng nguyên nhân thay vì đổi cấu hình theo phỏng đoán.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **ICMP Echo Request/Reply** với **TCP SYN/SYN-ACK/ACK** và giải thích vì sao ping và TCP connect có thể cho kết quả trái chiều.
2. Sử dụng `Test-NetConnection` để thử ICMP riêng và TCP `-Port` riêng; hiểu `-InformationLevel Detailed` và `Quiet`.
3. Đọc đúng `PingSucceeded`, `TcpTestSucceeded`, `RemoteAddress`, `RemotePort`, `SourceAddress` và `InterfaceAlias`.
4. Diễn giải bốn tổ hợp ICMP/TCP mà không kết luận vượt quá dữ liệu.
5. Kiểm tra A/AAAA, IPv4/IPv6, VPN, interface, source address, default/specific routes và proxy.
6. Hiểu giới hạn của TCP probe: **không kiểm tra UDP, TLS SNI/certificate, HTTP, gRPC hoặc business operation**.
7. Kết hợp PowerShell, `Resolve-DnsName`, `curl.exe`, Windows Firewall/flow logs, Wireshark và server listener để khoanh vùng.
8. Thiết kế phép thử có đối chứng, xác nhận giả thuyết bằng capture/log rồi thay đổi hẹp với rollback nếu cần.

Tên `app.example.com`, `db.example.com` và địa chỉ thuộc các dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` là **dữ liệu tài liệu**, không phải IP thử Internet thực tế. Chỉ probe hệ thống được phép, ưu tiên endpoint read-only và tần suất nhỏ.

## 2. ICMP và TCP kiểm tra điều gì?

### 2.1. ICMP Echo không có TCP destination port

~~~mermaid
sequenceDiagram
    participant C as Windows client
    participant H as Host hoặc edge
    C->>H: ICMP Echo Request
    H-->>C: ICMP Echo Reply nếu trả lời được phép
    Note over C,H: Không có TCP port 443 trong Echo packet
~~~

ICMP Echo trong IPv4 và ICMPv6 Echo trong IPv6 là các thông điệp kiểm tra riêng. Chúng **không gửi TCP SYN** tới dịch vụ. Máy chủ có thể cố ý bỏ qua Echo Reply nhưng vẫn cho HTTPS; router có thể rate-limit ICMP mà vẫn chuyển tiếp TCP. Ping fail **không chứng minh** máy đích down hay port 443 bị chặn.

Ping thành công chứng minh có Echo Reply cho phép thử đó trên đường đi/về, chứ không kiểm tra listener/TLS/HTTP.

### 2.2. TCP connect là phép thử cổng cụ thể

~~~mermaid
sequenceDiagram
    participant C as Windows client
    participant S as TCP service hoặc VIP
    C->>S: SYN tới destination TCP/443
    S-->>C: SYN+ACK
    C->>S: ACK
    Note over C,S: TCP connection established
    Note over C,S: Chưa xác minh TLS/HTTP
~~~

`Test-NetConnection -Port 443` dùng TCP connect tới một IP và port được chọn. `TcpTestSucceeded=True` thường chỉ ra socket connect hoàn tất trong lúc đo. Nhưng peer có thể là load balancer hoặc TCP proxy nhận kết nối dù backend down; một kết nối TCP thành công chưa gửi `GET /health` hoặc kiểm tra certificate.

### 2.3. Đặt hai nhánh phép thử đúng chỗ

~~~mermaid
flowchart TD
    A["DNS: tên được phân giải thành IP nào?"] --> B["IP: nguồn, route, VPN, NAT, interface"]
    B --> C["ICMP Echo: phản hồi mức mạng"]
    B --> D["TCP connect: IP và port cụ thể"]
    D --> E["TLS: SNI, cert, trust, ALPN"]
    E --> F["HTTP/gRPC: status, auth, backend, nghiệp vụ"]
~~~

ICMP và TCP không phải hai bước phụ thuộc tuần tự. **ICMP False, TCP True** có thể là trạng thái bình thường; **ICMP True, TCP False** cũng hoàn toàn có thể xảy ra.

## 3. Lệnh PowerShell cần biết

`Test-NetConnection` thuộc NetTCPIP trên các hệ Windows hỗ trợ, được dùng phổ biến trong Windows PowerShell. Không mặc định Windows build, PowerShell 7 hoặc môi trường khác đều có cùng command và output. Kiểm tra công cụ:

~~~powershell
Get-Command Test-NetConnection
Get-Help Test-NetConnection -Full
$PSVersionTable.PSVersion
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber
~~~

### 3.1. Kiểm tra ICMP riêng

~~~powershell
Test-NetConnection -ComputerName app.example.com
Test-NetConnection -ComputerName app.example.com -InformationLevel Detailed
~~~

Trong kết quả chế độ ping thường có `PingSucceeded`, `RemoteAddress`, `InterfaceAlias`, `SourceAddress` và chi tiết RTT khi Echo Reply được nhận. Một số field có thể vắng tùy build và điều kiện lỗi; không ép mọi output vào một schema tưởng tượng.

### 3.2. Kiểm tra TCP riêng

~~~powershell
Test-NetConnection -ComputerName app.example.com -Port 443
Test-NetConnection -ComputerName app.example.com -Port 443 -InformationLevel Detailed
~~~

Trường trọng tâm là **`TcpTestSucceeded`**. Nếu bản công cụ cho thêm `PingSucceeded` trong output port test, vẫn phải đọc chúng như **hai tín hiệu riêng**, không dùng ping thay kết quả TCP.

### 3.3. Detailed và Quiet

~~~powershell
$tcp = Test-NetConnection -ComputerName app.example.com -Port 443 -InformationLevel Detailed
$tcp | Format-List *
$tcp.TcpTestSucceeded
$tcp.RemoteAddress
$tcp.InterfaceAlias
$tcp.SourceAddress

$ok = Test-NetConnection -ComputerName app.example.com -Port 443 -InformationLevel Quiet
if ($ok) {
    'TCP connect succeeded'
} else {
    'TCP connect failed or could not be completed'
}
~~~

`Quiet` trả Boolean của phép thử yêu cầu. `False` không mô tả nguyên nhân; có thể DNS, route, firewall, port đóng, listener overload hoặc timeout. Muốn điều tra nên giữ thông tin `Detailed` và lỗi/warnings nguyên văn.

Alias `tnc` thường tồn tại trên Windows, nhưng trong runbook nên viết đầy đủ `Test-NetConnection` để rõ mục đích. `Test-Connection` là cmdlet **khác**; tham số và behavior có thể khác theo PowerShell version.

## 4. Mẫu output giả lập và các trường ý nghĩa

**ICMP mode**, chỉ là ví dụ minh họa:

~~~text
PS> Test-NetConnection -ComputerName app.example.com -InformationLevel Detailed

ComputerName           : app.example.com
RemoteAddress          : 203.0.113.20
InterfaceAlias         : Ethernet
SourceAddress          : 192.0.2.10
PingSucceeded          : False
~~~

Đã **không xác nhận** được Echo Reply qua phép thử này. Không được nói host/HTTPS down. Nếu hiển thị RTT=0 hoặc không có RTT khi fail, **không hiểu là RTT thực bằng 0 ms**.

**TCP port mode**, giả định cùng IP nguồn/đích:

~~~text
PS> Test-NetConnection -ComputerName app.example.com -Port 443 -InformationLevel Detailed

ComputerName     : app.example.com
RemoteAddress    : 203.0.113.20
RemotePort       : 443
InterfaceAlias   : Ethernet
SourceAddress    : 192.0.2.10
TcpTestSucceeded : True
~~~

Kết quả cho phép nói TCP connect từ `192.0.2.10` đến `203.0.113.20:443` thành công **tại thời điểm thử**. Nó không chứng minh certificate hợp lệ, HTTP 200 hoặc endpoint gốc có nghiệp vụ khỏe.

| Field | Ý nghĩa | Bẫy suy luận |
| --- | --- | --- |
| `ComputerName` | Tên/địa chỉ yêu cầu thử | Không nhất thiết là IP socket thực |
| `RemoteAddress` | IP được probe chọn | DNS có thể trả nhiều A/AAAA |
| `RemotePort` | TCP port kiểm tra | Không có ý nghĩa tương ứng ở ICMP |
| `SourceAddress` | Local IP được route chọn | Có thể khác sau SNAT |
| `InterfaceAlias` | Interface OS chọn | App/proxy có thể dùng đường khác |
| `PingSucceeded` | Echo test có phản hồi hợp lệ | Không xác nhận TCP service |
| `TcpTestSucceeded` | TCP connect đã đạt | Không xác minh TLS/HTTP |
| `PingReplyDetails` | Chi tiết Echo Reply nếu có | Không đồng nhất TCP RTT |

Hostname có thể phân giải thành nhiều địa chỉ. Hai lệnh gọi có thể thử IP khác nhau, family khác hoặc route thay đổi theo VPN/metric. **Chỉ so ping và TCP như hai thử nghiệm cùng đích khi RemoteAddress, SourceAddress, interface và khoảng thời gian đủ tương đương.**

## 5. Ma trận ICMP/TCP và giới hạn kết luận

| PingSucceeded | TcpTestSucceeded | Kết luận có thể | Điều chưa được chứng minh |
| --- | --- | --- | --- |
| True | True | Echo Reply và TCP connect tới port thử đều thành công | TLS, HTTP, business operation |
| True | False | Echo path hoạt động, TCP connect chưa thành công | Server hoàn toàn down hoặc firewall chắc chắn chặn |
| False | True | Echo không có reply, TCP connect vẫn thành công | Cần mở ICMP để ứng dụng chạy |
| False | False | Cả hai phép thử chưa thành công | IP chắc không route; có thể khác chính sách/probe |

Điều kiện dùng bảng: cùng client/vantage, **cùng destination IP**, đúng TCP port, không có proxy làm đổi đường, time window gần nhau.

### 5.1. ICMP False, TCP True

Đây có thể là thiết kế bảo mật bình thường: web server chỉ cho TCP/443, chặn ping từ Internet. Không mở mọi ICMP chỉ để `PingSucceeded=True`. Health check HTTPS được phép với certificate verification mới là phép thử phù hợp cho dịch vụ.

### 5.2. ICMP True, TCP False

Có thể sai port, không có listener, host firewall, cloud security group, ACL, load balancer health hoặc route TCP riêng. Cần server listener, firewall verdict và packet captures nếu cần phân biệt SYN không tới hay SYN-ACK không về.

### 5.3. Cả hai False

Trước tiên xác định tên có DNS answer không, source/interface/route có usable không và IP có đúng không. Một timeout không đủ để khẳng định server down. Nếu cần khoanh vùng, so SYN capture ở client/server và flow logs.

### 5.4. Cả hai True

Nếu ứng dụng vẫn báo lỗi, chuyển sang TLS SNI/certificate/trust/ALPN, HTTP Host/path/status, WAF/auth, gRPC trailers và backend dependency. Không đóng sự cố chỉ vì `TcpTestSucceeded=True`.



## 6. Giới hạn của TCP connect thành công

`TcpTestSucceeded=True` phản ánh việc một TCP connect tới peer và cổng đích thành công, **không đồng nghĩa** backend, giao thức cao hơn hay toàn bộ các lần gọi sau sẽ thành công:

- **Đúng cổng:** TCP/443 không chứng minh TCP/8443, RDP/3389, SMB/445 hoặc gRPC/50051 hoạt động.
- **Đúng giao thức:** `-Port 53` kiểm tra TCP/53, **không kiểm tra DNS UDP/53**. TCP/443 thành công **không kiểm tra QUIC/HTTP3 UDP/443**.
- **Đúng thời điểm:** kết quả kết nối trong một khoảnh khắc không chứng minh phiên dài, thời điểm cao tải hay vùng mạng khác không bị lỗi.
- **Đúng peer:** TCP handshake có thể kết thúc ở VIP, reverse proxy hoặc load balancer; backend origin có thể đang chết.
- **Đúng địa chỉ:** nếu DNS có nhiều A/AAAA, một IP khỏe không nói tất cả IP đều khỏe.
- **Đúng chiều:** một kết nối đã thành công từ laptop quản trị không chứng minh service-to-service chiều khác được phép.
- **Chưa có TLS:** chưa có ClientHello, SNI, certificate verification, mTLS, TLS version hoặc ALPN.
- **Chưa có HTTP:** chưa thử Host/path/method, HTTP status, authorization, WAF và business logic.
- **Chưa có gRPC:** chưa xem HTTP/2 trailers và `grpc-status`; HTTP/2 `:status=200` cũng chưa đủ cho RPC success.

Ngôn ngữ báo cáo đúng: **“Tại UTC T, từ nguồn X qua interface I, TCP connect tới Y:443 thành công; các tầng TLS/HTTP và backend chưa được phép thử này xác minh.”** Không báo “hệ thống hoạt động bình thường” từ một Boolean.

## 7. DNS: IP nào đang được thử?

### 7.1. Hỏi A và AAAA từ đúng client

~~~powershell
Resolve-DnsName -Name app.example.com -Type A
Resolve-DnsName -Name app.example.com -Type AAAA
Get-DnsClientServerAddress

# So hai lần tại những thời điểm rõ ràng.
[DateTimeOffset]::UtcNow.ToString('o')
Test-NetConnection -ComputerName app.example.com -Port 443 -InformationLevel Detailed
~~~

**Ghi thời điểm UTC:** biểu thức `[DateTimeOffset]::UtcNow.ToString('o')` tương thích rộng với Windows PowerShell; nên lưu cả thời điểm bắt đầu và kết thúc khi phép thử kéo dài.

Các trường hợp thường gặp:

1. **Round-robin DNS/CDN:** resolver trả nhiều A/AAAA; mỗi probe chọn edge khác.
2. **Split-horizon:** máy trong VPN nhận IP nội bộ, máy ngoài VPN nhận public edge.
3. **Cache:** client hoặc browser giữ A/AAAA cũ sau deploy, TTL không nhất thiết tác động ngay lên connection pooling.
4. **DNS-over-HTTPS:** browser có resolver riêng, không nhất thiết giống `Resolve-DnsName`.
5. **CNAME chain:** ứng dụng đi qua tên alias tới edge; một lỗi DNS ở một chặng có thể ảnh hưởng.
6. **IPv4/IPv6 selection:** ứng dụng có Happy Eyeballs/fallback, còn phép thử chọn một IP theo cách khác.
7. **Forward proxy:** proxy có thể resolve origin; kết quả DNS từ laptop không phải IP proxy thực dial.

### 7.2. Thử IP literal để bỏ biến DNS

~~~powershell
# Chỉ cú pháp minh họa; thay bằng địa chỉ test thật.
Test-NetConnection -ComputerName '203.0.113.20' -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName '2001:db8:10::20' -Port 443 -InformationLevel Detailed
~~~

Đây là cách tách DNS khỏi connect tới **một địa chỉ cụ thể**. Tuy nhiên nếu sau đó gọi `https://203.0.113.20/`, HTTPS Host/SNI/certificate có thể khác hostname, nên thử nghiệm TLS không còn tương đương. Muốn ép một IP nhưng giữ hostname TLS, dùng công cụ HTTP client phù hợp như cURL `--resolve` trong môi trường được phép.

### 7.3. Giữ UTC và peer được chọn

Một bảng tối thiểu cho cùng hostname:

| Time UTC | Client | Requested name | RemoteAddress | SourceAddress | Family | TCP/443 |
| --- | --- | --- | --- | --- | --- | --- |
| 09:00:00 | Laptop A | app.example.com | 203.0.113.20 | 192.0.2.10 | IPv4 | True |
| 09:00:04 | Laptop A | app.example.com | 203.0.113.21 | 192.0.2.10 | IPv4 | False |
| 09:00:10 | Laptop B | app.example.com | 2001:db8:10::20 | 2001:db8:100::5 | IPv6 | False |

Các con số/IP đều giả định. Bảng này giúp đặt giả thuyết **một IP/edge hoặc một address family lỗi**, thay vì kết luận DNS/ứng dụng toàn cục down.

## 8. Route, interface, VPN và IP nguồn

### 8.1. Máy Windows có thể có nhiều đường ra

Laptop doanh nghiệp thường có Ethernet, Wi-Fi, VPN, vEthernet, IPv6 và network adapter ảo. Windows chọn route theo destination prefix, metrics và chính sách. Một ứng dụng dùng VPN hoặc proxy có thể khác PowerShell chạy ngoài VPN.

~~~powershell
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6

Get-NetIPInterface -AddressFamily IPv4
Get-NetIPInterface -AddressFamily IPv6

Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
~~~

Kiểm tra `InterfaceAlias`, `SourceAddress`, `RemoteAddress` trong output `Test-NetConnection` với dữ liệu route. Một adapter có IPv4/IPv6 không chứng minh có đường tới endpoint; default route có thể bị route cụ thể hơn hoặc VPN policy override.

### 8.2. DiagnoseRouting không phải TCP/443 test

Trên phiên bản Windows hỗ trợ:

~~~powershell
Test-NetConnection -ComputerName app.example.com -DiagnoseRouting -InformationLevel Detailed

# Kiểm tra route table (read-only).
Get-NetRoute -AddressFamily IPv4 | Sort-Object RouteMetric, InterfaceMetric
~~~

`-DiagnoseRouting` giúp phân tích route/source selection, **không thay thế `-Port 443`**. Các parameter sets của `Test-NetConnection` không cho phép kết hợp tùy ý `-Port`, `-TraceRoute`, `-DiagnoseRouting` và constraint options; đọc `Get-Help` phiên bản đang dùng. Không “ép source interface” bằng lệnh thay route nếu chưa chứng minh route policy có vấn đề.

### 8.3. Traceroute và ICMP không định vị chính xác TCP drop

~~~powershell
Test-NetConnection -ComputerName app.example.com -TraceRoute
tracert -d 203.0.113.20
~~~

Trace route thường phụ thuộc TTL/Hop Limit và phản hồi ICMP. Một hop hiển thị dấu `*` có thể do router rate-limit hoặc không phát ICMP Time Exceeded, trong khi traffic TCP vẫn qua. Đường qua VPN, service mesh hoặc proxy còn có thể khác tuyến lệnh này quan sát. Muốn xác định TCP drop, dùng capture và flow logs đúng IP/port và hai chiều.

### 8.4. Split-tunnel làm kết quả khác nhau

Trong VPN split-tunnel, route cho `10.20.0.0/16` có thể đi VPN còn Internet `0.0.0.0/0` đi trực tiếp. Một hostname public/app có A nội bộ và A public sẽ chọn path tùy DNS/resolver/VPN policy. Trước khi tắt VPN hoặc sửa route để “thử”, ghi route prefix, source và policy; thay đổi VPN có thể làm lộ luồng dữ liệu ngoài phạm vi bảo vệ.

## 9. Firewall: ICMP và TCP là hai loại rule khác nhau

### 9.1. ICMP Echo và TCP/443 không dùng cùng rule

Một Windows Defender Firewall, cloud security group, NACL hoặc enterprise firewall có thể:

~~~text
ALLOW TCP source = approved users -> destination app VIP:443
DENY  ICMP Echo Request from untrusted zones
ALLOW/track stateful return traffic for permitted TCP connections
~~~

Trong mô hình đó `PingSucceeded=False` và `TcpTestSucceeded=True` là kết quả phù hợp. Đừng **disable Windows Firewall toàn máy**, tắt antivirus hoặc mở any/any để “cho ping xanh”; đó là thay đổi vượt quá mục tiêu chẩn đoán và có thể gây rủi ro lớn.

### 9.2. Đọc rule đang có theo quyền

~~~powershell
Get-NetFirewallProfile

# Lệnh chỉ đọc; kết quả có thể nhiều dòng.
Get-NetFirewallRule -PolicyStore ActiveStore |
  Where-Object { $_.Enabled -eq 'True' -and $_.Direction -eq 'Outbound' } |
  Select-Object -First 20 DisplayName, Action, Profile

# Với tên rule thực đã biết và được cấp phép kiểm tra:
Get-NetFirewallRule -DisplayName 'Allow App HTTPS' | Get-NetFirewallPortFilter
~~~

Tên `Allow App HTTPS` chỉ là ví dụ, không giả định có sẵn trên máy thật. Firewall policy hiệu lực có thể đến từ Group Policy/MDM và các layers khác, không chỉ local static rules. Việc port filter trả TCP/443 **không chứng minh rule áp lên đúng interface/remote address/app** nếu còn address filter, program/service filter, profile, precedence hoặc policy nguồn khác.

### 9.3. TCP port fail chưa chắc do firewall

Nếu server không có process listen, Windows/OS TCP stack có thể từ chối kết nối; nếu firewall DROP, client có thể timeout. Nhưng `Test-NetConnection` thường báo Boolean, không cho chi tiết packet để phân biệt **RST do port đóng** với **SYN bị drop** ở một chặng. Cần kết hợp:

- Server listener và process/service state;
- Packet capture ở client và server, cùng 5-tuple;
- Firewall rule ID, action/verdict, flow logs và NAT mapping;
- Connection attempts theo thời gian, retransmissions và trạng thái firewall/session;
- Route đi **và route về**.

**Không có deny log** chưa loại trừ firewall: logging có thể tắt/sampling, hoặc packet chưa tới điểm kiểm tra đó. **Có deny log** cũng cần khớp thời gian, source/destination IP/port và protocol, tránh gán nhầm request khác.

## 10. Kiểm tra TCP listener ở server đích

### 10.1. Nếu server cũng chạy Windows

Trên server được cấp quyền, đọc listening sockets và process:

~~~powershell
Get-NetTCPConnection -State Listen |
  Sort-Object LocalPort |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Chỉ hiển thị listener cổng 443 nếu có:
Get-NetTCPConnection -State Listen -LocalPort 443

# Nếu đã biết PID từ output và được phép đọc:
Get-Process -Id 1234
~~~

PID `1234` là ví dụ; thay PID thực. Kết quả `LocalAddress=0.0.0.0` có nghĩa bind wildcard IPv4, không tự suy IPv6; `::` là IPv6 wildcard với behavior IPv4-mapped còn tùy stack/socket option. Một listener trên `127.0.0.1:443` có thể không nhận kết nối từ bên ngoài.

### 10.2. Server Linux hoặc container

~~~bash
# Trên server Linux được phép.
ss -lntp
ss -lntp -4
ss -lntp -6
~~~

Nếu service chỉ listen localhost trong container/host network namespace khác, client remote có thể fail dù process đang chạy. Cần kiểm tra load balancer service mapping, container port publish, security group và listener thực được chọn.

### 10.3. Listener có mặt vẫn chưa đủ

Một process lắng nghe 443 có thể chấp nhận TCP rồi trả TLS alert hoặc HTTP 503 do backend pool trống. Một firewall hoặc load balancer có thể kết thúc TCP ngay trước backend. Muốn xác minh ứng dụng, phải kiểm tra HTTP/TLS ở cùng hostname/path, không chỉ server socket table.

## 11. Chuyển từ TCP connect sang TLS và HTTP

### 11.1. Dùng curl.exe với hostname thật

Trên bản Windows có `curl.exe`:

~~~powershell
# Quan sát TLS/HTTP cùng hostname, không vô hiệu hóa cert verification.
curl.exe -v --connect-timeout 5 --max-time 15 https://app.example.com/health

# Tóm tắt IP thực và các mốc thời gian của cURL.
curl.exe -sS -o NUL -w 'remote=%{remote_ip} http=%{http_code} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s' https://app.example.com/health
~~~

Trong Windows PowerShell truyền thống, `curl` có thể là alias tới `Invoke-WebRequest`; dùng `curl.exe` khi muốn đúng cURL CLI. Không thêm `-k`/`--insecure` để bỏ xác minh certificate rồi kết luận HTTPS khỏe. Với HTTPS, hostname trong URL ảnh hưởng **SNI, HTTP Host và certificate hostname verification**.

Các `time_connect`/`time_appconnect`/`time_total` là mốc tích lũy theo semantics cURL; đừng cộng chúng như các khoảng thời gian độc lập. Nếu HTTP code bằng `000` hoặc cURL trả lỗi, xem stderr và exit code; không mặc định tất cả đều do mạng.

### 11.2. Invoke-WebRequest có lỗi HTTP/TLS riêng

~~~powershell
try {
    $response = Invoke-WebRequest -Uri 'https://app.example.com/health' -Method Get -TimeoutSec 15 -UseBasicParsing
    'HTTP status: ' + $response.StatusCode
} catch {
    'HTTP/TLS/error: ' + $_.Exception.Message
}
~~~

`-UseBasicParsing` giúp tương thích Windows PowerShell 5.1; trên PowerShell mới hành vi có thể khác. HTTP 401/403/500 có thể khiến PowerShell throw ở một số phiên bản, nhưng **một HTTP response đã được nhận** chứng minh có tiến triển đến L7, không tương đương TCP connect fail. Dùng GET read-only theo hợp đồng; không gửi POST production có side effect làm health probe.

### 11.3. Giữ hostname nhưng cố định địa chỉ IP

Để so từng A record mà vẫn giữ SNI/cert, trên cURL build hỗ trợ:

~~~powershell
curl.exe --resolve app.example.com:443:203.0.113.20 -v https://app.example.com/health

# Với IPv6 literal trong mapping:
curl.exe --resolve 'app.example.com:443:[2001:db8:10::20]' -v https://app.example.com/health
~~~

Đây chỉ là cú pháp minh họa; địa chỉ tài liệu không hoạt động trên Internet. Nếu client đi qua **forward proxy**, proxy có thể tự resolve origin và `--resolve` không thử được chặng bạn tưởng; phải xác minh proxy logs và remote IP thực.

### 11.4. HTTP/3 và gRPC

HTTP/3 sử dụng QUIC trên UDP/443, vì vậy TCP/443 True không kiểm tra QUIC. gRPC thường chạy trên HTTP/2/TLS, và HTTP/2 status 200 chưa đủ nếu `grpc-status` trong trailers khác 0. Dùng grpc client/health-check được phê duyệt và backend logs, không suy từ TCP Boolean.

## 12. Windows PowerShell script đối chứng hai phép thử

Một script read-only tối giản, ghi thời điểm UTC và **giữ các phép thử riêng**:

~~~powershell
$target = 'app.example.com'
$port = 443
$timeUtc = [DateTimeOffset]::UtcNow.ToString('o')

$icmp = Test-NetConnection -ComputerName $target -InformationLevel Detailed
$tcp = Test-NetConnection -ComputerName $target -Port $port -InformationLevel Detailed

[pscustomobject]@{
    TimestampUtc     = $timeUtc
    ComputerName     = $target
    IcmpRemoteIP     = [string]$icmp.RemoteAddress
    IcmpSourceIP     = [string]$icmp.SourceAddress
    IcmpInterface    = $icmp.InterfaceAlias
    PingSucceeded    = $icmp.PingSucceeded
    TcpRemoteIP      = [string]$tcp.RemoteAddress
    TcpSourceIP      = [string]$tcp.SourceAddress
    TcpInterface     = $tcp.InterfaceAlias
    TcpPort          = $port
    TcpTestSucceeded = $tcp.TcpTestSucceeded
    SameRemoteIP     = ([string]$icmp.RemoteAddress -eq [string]$tcp.RemoteAddress)
} | Format-List
~~~

Giới hạn của script:

- Nó làm **hai probes tuần tự**, không phải phép đo hoàn toàn đồng thời; timestamp là mốc bắt đầu, nếu cần thêm start/end time cho từng probe.
- Nếu một probe trả exception/null, phải kiểm tra error handling và output trước khi kết luận Boolean; script này chỉ minh họa.
- `SameRemoteIP=False` có nghĩa **không nên diễn giải ma trận như cùng endpoint** trước khi thử từng IP cụ thể.
- Không đo mất gói/RTT thống kê từ một lần; muốn độ tin cậy cần nhiều mẫu có kiểm soát, tránh probe tần suất gây ảnh hưởng.
- Không lưu vô ý dữ liệu nhạy cảm từ logs; trên production nên ghi hostname/IP đã được phép và lưu theo retention policy.



## 13. Quan sát SYN/SYN-ACK/RST: phân biệt timeout với từ chối chủ động

### 13.1. Vì sao Boolean False chưa đủ?

Một `TcpTestSucceeded=False` có thể đi kèm nhiều đường đi khác nhau:

~~~text
A. Không có DNS answer -> không chọn được IP -> chưa phát TCP SYN
B. DNS có IP, local route unreachable -> chưa tới được next-hop
C. Client gửi SYN, firewall drop -> SYN retransmissions, timeout
D. Server nhận SYN, port không listen -> server hoặc firewall phát RST
E. Server nhận SYN, gửi SYN-ACK, reply bị chặn -> client timeout
F. TCP handshake hoàn tất rồi service close ngay -> probe có thể báo True,
   nhưng ứng dụng TLS/HTTP sau đó vẫn lỗi
~~~

Muốn phân biệt, cần **packet capture, server listener hoặc flow logs** đúng client, source port, destination IP/port và UTC. Không thể suy chính xác nguyên nhân một packet drop chỉ từ output `TcpTestSucceeded=False`.

### 13.2. Capture với Wireshark hoặc công cụ được phê duyệt

Ở máy có quyền và cấu hình capture thích hợp:

~~~text
Capture filter (libpcap/BPF):
tcp and host 203.0.113.20 and port 443

Display filters (Wireshark):
tcp.port == 443
ip.addr == 203.0.113.20
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
~~~

**Capture filter và display filter khác cú pháp**. `tcp.stream==N` là chỉ số Wireshark gán sau dissection, không có trên wire; không đưa vào capture filter.

Trên Windows hiện đại, `pktmon`/ETW có thể được dùng khi tổ chức đã chuẩn hóa quy trình, nhưng cú pháp, mức quyền, capture stage và lưu lượng ảnh hưởng khác nhau theo Windows build. Không tự chạy capture toàn hệ thống kéo dài hoặc thay driver/firewall trên production. Lưu PCAP có kiểm soát: địa chỉ nội bộ, metadata TLS, cookie/token và payload chưa mã hóa có thể là dữ liệu nhạy cảm.

### 13.3. Đọc đúng các dấu hiệu TCP

| Client PCAP | Server PCAP / flow logs | Nhận định có cơ sở |
| --- | --- | --- |
| Không có SYN trong khoảng probe | Không có SYN | DNS/source/route/app không phát SYN, hoặc capture sai |
| Client SYN lặp, server không thấy | Không SYN ở server | Có thể drop trên đường đi, hoặc thiếu capture |
| SYN đến server, RST/ACK trả về | Port không listen hoặc REJECT | Có điểm từ chối chủ động, xác minh nguồn RST |
| Server thấy SYN và phát SYN-ACK, client không thấy reply | Server egress có SYN-ACK | Return path, NAT, stateful firewall |
| SYN/SYN-ACK/ACK có đủ | Established | Bắt đầu xét TLS/HTTP, không gọi TCP timeout |
| TCP established rồi RST | Có session rồi abort | Client/server/proxy timeout hoặc app close, cần log |

Một PCAP ở client **không đủ chứng minh server có nhận SYN hay không**. Nếu không thấy gói, có thể sai interface, filter, VPN tunnel, cloud mirroring, clock skew hoặc capture drops. Khi hai máy có đồng hồ lệch, không dùng chênh timestamp của hai PCAP để kết luận one-way delay tuyệt đối.

### 13.4. Source port và NAT làm lệch dấu vết

Client `192.0.2.10:53120` kết nối `203.0.113.20:443`, qua SNAT có thể thành `198.51.100.5:42310`. Capture phía server sẽ thấy **tuple sau NAT**, không thấy source gốc. Ghép NAT translation logs hoặc flow identifier; không bảo rằng server không nhận vì filter nhầm source IP/port.

## 14. Phân biệt Test-NetConnection với TCP session thật của ứng dụng

### 14.1. Một probe ngắn không đại diện kết nối dài

`Test-NetConnection -Port 443` thường tạo một TCP connect ngắn, sau đó đóng mà **không gửi TLS/HTTP request đúng ứng dụng**. Một WebSocket, gRPC stream hoặc database session kéo dài có thể lỗi vì idle timeout, NAT state expiration, middlebox reset hoặc resource pressure **sau khi kết nối đã established**.

~~~text
Probe Test-NetConnection:
  TCP connect -> True -> đóng probe

Giao dịch ứng dụng:
  TCP connect -> TLS -> auth -> HTTP request
  -> backend wait -> streaming payload -> idle timer
  -> response / RST / timeout
~~~

Muốn kiểm tra vấn đề long-lived, phải thu **cùng protocol và thời lượng** theo cách được phê duyệt; không đủ chỉ ping hoặc thử TCP một lần.

### 14.2. TCP connect tới load balancer có thể qua dù origin chết

~~~mermaid
flowchart LR
    C["Windows client"] -->|"TCP connect True"| V["VIP / reverse proxy"]
    V -->|"TCP hoặc HTTP upstream fail"| B["Backend service"]
    V -->|"HTTP 502/503/504"| C
~~~

Một edge trả TCP SYN-ACK nhanh nhưng pool backend unhealthy. Khi client nhận HTTP 502/503/504, nên xem selected upstream, target health, proxy logs, DNS/route/chính sách giữa proxy và backend. Không mở thêm port trên client nếu TCP và TLS tới edge đã hoạt động.

### 14.3. TLS error không chữa bằng ping

Có thể gặp `TcpTestSucceeded=True` rồi cURL báo certificate hostname mismatch hoặc trust chain error. Điều đó chứng minh transport tới một peer hoạt động, lỗi ở **TLS identity/trust** hoặc chọn nhầm edge. Dùng hostname thật và SNI đúng; không bỏ verify cert bằng `-k` chỉ để “pass” health check.

### 14.4. HTTP status không phải TCP failure

- **401**: có HTTP response từ server/proxy, có thể thiếu authentication.
- **403**: có HTTP response bị từ chối theo authorization/WAF policy.
- **404**: Host/path/route không đúng hoặc resource không tồn tại.
- **429**: rate limit ở HTTP/application.
- **500/502/503/504**: application/proxy/upstream/backend có lỗi hay không sẵn sàng, cần logs.
- **gRPC status khác 0**: RPC thất bại dù HTTP/2 response có thể có status 200.

Những status này không mô tả TCP connect fail; điều tra đúng tầng, đừng đổi ICMP/firewall L3/L4 nếu không có bằng chứng chặn TCP.

## 15. Các phép thử sai mục tiêu rất thường gặp

### 15.1. “Port 53 mở” không chứng minh DNS UDP khỏe

~~~powershell
Test-NetConnection -ComputerName '192.0.2.53' -Port 53
~~~

Lệnh thử **TCP/53**. Nhiều DNS queries dùng **UDP/53**, một số dùng TCP/53, DoT hoặc DoH tùy client/network. TCP/53 True có thể tồn tại khi UDP/53 bị chặn; TCP/53 False không có nghĩa mọi truy vấn DNS bị hỏng. Muốn thử DNS, dùng `Resolve-DnsName` đúng server/record và xem resolver/packet evidence; phân biệt protocol thực.

### 15.2. “Port 443 mở” không chứng minh QUIC UDP/443 khỏe

Browser có thể ưu tiên HTTP/3/QUIC qua UDP/443, bị chặn UDP rồi fallback HTTP/2/TCP hoặc thất bại theo deadline. `Test-NetConnection -Port 443` không dùng UDP, nên chỉ xác nhận **TCP/443**. Cần QUIC-capable client và UDP logs/capture nếu incident thuộc HTTP/3.

### 15.3. “Ping website được” không có nghĩa TLS website khỏe

Ping có thể nhắm A record khác với HTTPS, không dùng Host/SNI hoặc kiểm certificate. Nếu certificate, mTLS hoặc WAF sai, ping vẫn True. Đừng kết luận lỗi TLS phải do mạng khi ping pass.

### 15.4. Test từ đúng server vẫn có thể sai nguồn

Một lệnh chạy từ backend tới chính localhost hoặc VIP của nó có thể đi **loopback/hairpin/short route**, khác người dùng ở VPN/ISP. Muốn mô phỏng người dùng, chạy từ đúng **source network/identity** hoặc có probe tương đương; ghi đường đi và vị trí của firewall/NAT.

### 15.5. Test public hostname trong VPN và ngoài VPN

VPN có thể cung cấp private DNS A và route riêng; cùng hostname khi ra Internet lại trỏ CDN. So bằng hostname mà không ghi resolved IP/source/VPN dễ tạo kết luận mâu thuẫn giả. Luôn ghi RemoteAddress, SourceAddress, InterfaceAlias và resolver.

## 16. Quy trình chẩn đoán tám bước dựa trên bằng chứng

### Bước 1 — Xác định triệu chứng và phạm vi

Ghi ứng dụng/URL/port/protocol, lỗi nguyên văn, thời điểm UTC, client/OS/VPN, mạng người dùng, số người bị ảnh hưởng, thay đổi gần đây về DNS/firewall/deploy. Phân biệt “website load fail” với “RDP port 3389 không connect” hoặc “DNS truy vấn UDP timeout”.

### Bước 2 — Ghi hostname và địa chỉ được phân giải

Chạy `Resolve-DnsName` A/AAAA từ client thực, xem CNAME/resolver và chọn một endpoint cụ thể. Nếu DNS fail thì điều tra resolver trước; không mong TCP probe tới hostname giải quyết DNS issue.

### Bước 3 — Đọc source/interface/route

Kiểm tra `SourceAddress`, `InterfaceAlias`, `RemoteAddress` trên output Detailed, so với `Get-NetIPConfiguration` và `Get-NetRoute`, VPN split-tunnel và source family IPv4/IPv6. Phép thử từ laptop admin chỉ là một vantage.

### Bước 4 — Tách ICMP và TCP

Chạy ICMP test **không `-Port`** và TCP test **có `-Port`**. Ghi từng kết quả riêng. Nếu hai lần chọn khác IP, chạy tiếp với một IP literal đã được xác minh thay vì điền ma trận sai.

### Bước 5 — Nếu TCP False, kiểm chứng nơi SYN dừng

Xem listener server, firewall/flow logs, NAT mapping, routing đi/về và packet capture theo cùng source/dest/port/UTC. Không tắt toàn firewall hoặc flush routes để thử.

### Bước 6 — Nếu TCP True, đi lên TLS/HTTP/gRPC

Dùng `curl.exe`/`Invoke-WebRequest` tới đúng hostname/path, không bỏ certificate verification; ghi TLS errors, HTTP status, request ID và proxy target. Nếu có nhiều A/AAAA, thử từng IP và giữ SNI.

### Bước 7 — Đối chứng trước/sau khi sửa hẹp

Nếu chứng minh policy deny đúng flow, chỉ điều chỉnh rule với source/dest/port/protocol/zone cụ thể theo approval. Kiểm tra **positive flow** phải pass và **negative controls** ngoài phạm vi vẫn deny. Với DNS/route/listener/TLS/app cũng chọn thay đổi nhỏ nhất đúng tầng.

### Bước 8 — Báo cáo giới hạn và hậu kiểm

Ghi tên/IP/source/interface/time, kết quả ICMP/TCP/TLS/HTTP, matched rule/logs/capture, điều đã chứng minh và điều còn thiếu. Theo dõi lúc đủ tải hoặc đủ thời gian tái hiện; không nói “đã fix” chỉ vì một TCP connect True sau change.

## 17. Ma trận chọn công cụ theo triệu chứng

| Triệu chứng | Phép thử đầu tiên | Vì sao |
| --- | --- | --- |
| Không phân giải được hostname | `Resolve-DnsName`, DNS server config | Chưa có IP để so ICMP/TCP |
| Ping fail nhưng HTTPS có thể chạy | `Test-NetConnection -Port 443` và HTTPS GET | Tách ICMP policy khỏi TCP/HTTP |
| Ping pass, port 443 False | TCP listener + firewall logs + capture | ICMP không thử port |
| Port 443 True, browser certificate error | `curl.exe -v`/TLS log | TCP pass, TLS identity/trust fail |
| Port 443 True, HTTP 503 | HTTP/edge/backend trace | 503 là kết quả tầng HTTP |
| Chỉ lỗi qua VPN | `SourceAddress`/`InterfaceAlias`/route/DNS | Split DNS/tunnel/path |
| Chỉ lỗi một IP trong nhiều A | Per-IP TCP và HTTPS giữ hostname | Khoanh vùng edge/route riêng |
| IPv6 fail, IPv4 pass | A/AAAA, route v6, per-IP TCP/HTTPS | IPv4/IPv6 policy khác |
| DNS hoạt động, UDP service fail | Test UDP/protocol-specific client | `-Port` không kiểm thử UDP |
| TCP connect rồi connection reset sau idle | PCAP/flow logs và app keepalive | Probe ngắn không đại diện session dài |
| Chỉ một subnet user fail | Probe từ source đúng subnet + policy | Rule/route theo source/zone |
| Chỉ gRPC fail, HTTPS GET pass | gRPC health/client, ALPN, trailers | HTTP/2 route và RPC semantics |

## 18. Tạo bảng đo có thể so sánh lại

Ghi mỗi phép thử một dòng:

| Field | Ví dụ | Lý do |
| --- | --- | --- |
| `timestamp_utc` | 2026-12-08T09:00:00Z | Ghép packet/counter/app logs |
| `client` | Win11-Laptop-A, VPN enabled | Vantage và network context |
| `hostname` | app.example.com | Nhận diện service |
| `remote_ip` | 203.0.113.20 | Một DNS record có thể lỗi riêng |
| `source_ip` | 192.0.2.10 | Source identity/route |
| `interface` | Ethernet | Path/VPN selection |
| `test_type` | ICMP Echo hoặc TCP connect | Không trộn protocol |
| `dest_port` | 443 chỉ với TCP | Cổng dịch vụ |
| `result` | Ping False, TCP True | Kết quả riêng |
| `tls_http` | cert valid / HTTP 200 nếu đã thử | Xác minh tầng cao |
| `evidence` | request ID, frame #, rule ID | Có thể tái kiểm chứng |
| `limit` | một địa chỉ, một thời điểm | Tránh suy rộng |

Không ghi “port open” chỉ từ một số đếm request hoặc ping reply; phải ghi đúng **source/dest/protocol** và mốc thời gian.



## 19. Tình huống A — Ping fail nhưng HTTPS thực sự khỏe

**Bối cảnh giả định:** một máy chủ `app.example.com` ở DMZ chỉ cho người dùng kết nối HTTPS và chủ động chặn ICMP Echo từ Internet. Người dùng nói “ping không được, phải mở ICMP thì mới truy cập được web”.

~~~text
09:00 UTC, source laptop 192.0.2.10
Resolve-DnsName A: app.example.com -> 203.0.113.20

Test-NetConnection app.example.com (ICMP):
  RemoteAddress=203.0.113.20, PingSucceeded=False

Test-NetConnection app.example.com -Port 443:
  RemoteAddress=203.0.113.20, TcpTestSucceeded=True

curl.exe -v https://app.example.com/health:
  TLS certificate verified, HTTP 200, health payload hợp lệ
~~~

**Phân tích:** ICMP không có Echo Reply nhưng TCP/443, TLS và HTTP đều thành công từ cùng client. Điều này **ủng hộ cấu hình ICMP bị giới hạn mà không ảnh hưởng HTTPS**. Không cần nới firewall nếu chủ đích security policy là chặn Echo và mục tiêu chỉ bảo đảm dịch vụ web.

**Bằng chứng thêm khi cần:** matched firewall deny chỉ ICMP Echo, allow cho TCP/443, không có app errors. Nếu health endpoint vẫn 200 nhưng nghiệp vụ khác lỗi, tiếp tục test đúng API route; ping không giải quyết phần đó.

**Kết luận báo cáo:** “Không xác nhận được ICMP Echo Reply tại nguồn thử; TCP/443 connect thành công và HTTPS health trả 200 với certificate hợp lệ. Không có bằng chứng ứng dụng lỗi do ping bị chặn.”

## 20. Tình huống B — Ping pass, TCP/443 không connect

**Bối cảnh giả định:** server mới triển khai. Địa chỉ IP vẫn trả lời ping, nhưng trình duyệt báo cannot connect.

~~~text
Client:
  PingSucceeded=True
  TcpTestSucceeded=False (203.0.113.20:443)

Server:
  Get-NetTCPConnection -State Listen -LocalPort 443 -> không có listener
  Ứng dụng chưa start, port thực hiện tại 8443
  Firewall có policy riêng 443/8443
~~~

**Phân tích:** ping pass chỉ chứng minh host trả Echo; TCP/443 fail có thể đơn giản vì **không có process listen trên 443** hoặc VIP/config mapping sai. Không tự kết luận firewall chặn nếu server listener vắng. Nếu packet capture nhận RST/ACK từ host ngay sau SYN, đó là bằng chứng có điểm chủ động từ chối; xem nguồn RST và logs.

**Phép sửa hẹp:** chỉnh ứng dụng/listener hoặc LB port mapping theo hợp đồng dịch vụ đã duyệt, không “mở all TCP ports”. Trước khi đổi 443→8443, xác minh URL/health check, TLS certificate, reverse proxy và điều kiện security.

**Nghiệm thu:** từ client, TCP/443 đạt nếu 443 là cổng dự kiến; TLS và HTTP route hoạt động; các cổng không được phép vẫn bị chặn.

## 21. Tình huống C — Cả ping và TCP fail do chọn route sai qua VPN

**Bối cảnh giả định:** người dùng làm việc qua VPN split-tunnel. `app.example.com` được DNS nội bộ trả địa chỉ private `10.60.20.25`; VPN route cho `10.60.20.0/24` bị rút sau thay policy. Laptop vẫn có Internet qua Wi-Fi bình thường.

~~~text
Client nguồn:
  VPN: Connected
  DNS A: app.example.com -> 10.60.20.25
  Test-NetConnection ping -> False
  Test-NetConnection -Port 443 -> False
  SourceAddress/InterfaceAlias: Wi-Fi ngoài VPN hoặc route không phù hợp
  Route table: không có đường cụ thể tới 10.60.20.0/24 qua VPN
~~~

**Phân tích:** cả hai phép thử thất bại có thể vì **đường tới IP private không được chọn đúng**, không phải backend chết. Ping một website public khác thành công cũng không chứng minh đường VPN tới subnet ứng dụng đúng.

**Điều tra:** kiểm tra DNS/route từ đúng VPN profile, prefix/metric, source address, tunnel policy; so với máy đồng nghiệp có VPN route hợp lệ. Nếu cần thay route/VPN config, phải theo change process; không “thử” bằng cách tắt security hoặc mở private app ra Internet.

**Nghiệm thu:** nguồn client chọn đúng VPN interface/route, TCP/443 qua private IP hoàn tất và HTTPS route đúng; ứng dụng ngoài VPN vẫn tuân thủ access policy.

## 22. Tình huống D — DNS có hai A records, một edge lỗi

**Bối cảnh giả định:** `app.example.com` trả `203.0.113.20` và `203.0.113.21`. Địa chỉ .20 có TCP/443 khỏe, .21 không còn listener hoặc security rule áp sai. Một số users lỗi gián đoạn theo chọn DNS address.

~~~powershell
Resolve-DnsName -Name app.example.com -Type A

# Thử mỗi IP được quyền, tách DNS selection khỏi transport.
Test-NetConnection -ComputerName '203.0.113.20' -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName '203.0.113.21' -Port 443 -InformationLevel Detailed

# Thử HTTPS giữ hostname/SNI theo từng IP (cURL build hỗ trợ).
curl.exe --resolve app.example.com:443:203.0.113.20 -v https://app.example.com/health
curl.exe --resolve app.example.com:443:203.0.113.21 -v https://app.example.com/health
~~~

**Bằng chứng:** .20 TCP True, TLS/HTTP 200; .21 TCP False hoặc TLS/HTTP lỗi riêng. DNS resolver của user có thể chọn các IP khác nhau giữa những lần thử, và browser có cache/connections cũ.

**Phân tích:** việc “đôi lúc PingSucceeded True” không phân biệt được **edge nào đang bị lỗi**. Cần per-IP/region logs, host listener/firewall, selected backend và route hai chiều.

**Khắc phục:** sửa đúng edge .21 hoặc rút đúng record .21 theo change process/TTL/rollback nếu cần mitigation. Không xóa toàn bộ A records hoặc nới tất cả firewall khi chỉ một edge sai.

**Nghiệm thu:** từng IP còn được publish đều TCP/TLS/HTTP pass; không gây regression với edge đang tốt.

## 23. Tình huống E — TCP/443 True nhưng TLS certificate mismatch

**Bối cảnh giả định:** nhóm hạ tầng thay LB TLS listener. TCP port vẫn mở, nhưng người dùng nhận thông báo certificate hostname mismatch.

~~~text
Test-NetConnection app.example.com -Port 443:
  TcpTestSucceeded=True

curl.exe -v https://app.example.com/health:
  TCP connected
  TLS peer certificate: không có SAN app.example.com
  TLS hostname verification: FAIL
  HTTP request: không hoàn tất an toàn
~~~

**Phân tích:** TCP connect pass nhưng **TLS identity sai**. ICMP ping có True hay False đều không giải thích certificate mismatch. Có thể hostname trỏ sai IPv4/IPv6 VIP, LB dùng certificate mặc định, SNI routing sai hoặc deploy chain/cert chưa đồng nhất.

**Kiểm chứng:** cURL/OpenSSL ở đúng hostname/SNI, đọc certificate Subject Alternative Names, chain/trust, listener và edge IP. Không thêm `--insecure`/`-k` để làm health pass; điều đó che lỗi và giảm bảo vệ.

**Sửa hẹp:** sửa TLS listener/certificate/vhost của đúng edge đã chứng minh lỗi. **Nghiệm thu:** TCP, TLS verification và HTTP route đúng; không thay DNS/firewall nếu không có bằng chứng liên quan.

## 24. Tình huống F — TCP/443 True, ứng dụng trả HTTP 503

**Bối cảnh giả định:** trước reverse proxy, client TCP và TLS đều pass, nhưng API báo 503 do backend pool không còn healthy targets.

~~~text
Client:
  TcpTestSucceeded=True
  TLS cert valid
  GET /api/items -> HTTP 503
  response request-id=req-2459

Proxy logs:
  frontend 203.0.113.20:443 accepted
  upstream group app-backend: no healthy targets
  HTTP status=503, request-id=req-2459
~~~

**Phân tích:** TCP/443 healthy **chỉ tới frontend**. Root cause nằm ở target health/upstream application/routing từ proxy tới backend, không phải ICMP Echo policy. Nếu proxy→backend TCP/8443 fail, đó là **flow khác**: source của proxy, destination backend và cổng upstream phải được thử từ đúng source/zone.

**Cách kiểm chứng:** health check target group, backend listener, firewall giữa proxy/backend, request ID và app logs; tránh gửi POST production nếu chỉ cần health probe.

**Kết luận:** “TCP/TLS từ client tới LB pass, HTTP 503 được sinh ở proxy vì không có healthy upstream; cần điều tra chặng LB→backend riêng.”

## 25. Tình huống G — TCP/53 không giống DNS UDP/53

**Bối cảnh giả định:** client không phân giải được `db.example.com` qua một resolver. Nhóm vận hành kiểm tra `Test-NetConnection -ComputerName resolver -Port 53` thành công và kết luận DNS service không thể lỗi.

~~~text
Test-NetConnection 192.0.2.53 -Port 53:
  TcpTestSucceeded=True

Resolve-DnsName db.example.com -Server 192.0.2.53:
  timeout trong đường truy vấn cần kiểm tra
DNS/flow log:
  UDP/53 bị chặn theo rule ở một chặng
~~~

**Phân tích:** TCP/53 và UDP/53 là hai đường transport khác nhau. Một recursive DNS query thông thường có thể dùng UDP; EDNS, fallback TCP, DoT/DoH có behavior riêng. Test-NetConnection không kiểm thử UDP. Vì vậy TCP True **không loại trừ UDP bị filter**.

**Xác minh:** xác định resolver thực, truy vấn loại record và transport đã sử dụng, packet capture UDP/53 và firewall verdict, không chỉ port scan TCP. Nếu phải sửa policy, cấp quyền theo đúng DNS flow và network zone đã duyệt; không mở all UDP traffic.

**Kết luận:** “TCP/53 connect được nhưng DNS query qua transport đang dùng vẫn lỗi; cần sửa đúng DNS resolver/UDP policy theo bằng chứng.”

## 26. Tình huống H — IPv4/TCP pass, IPv6/TCP fail

**Bối cảnh giả định:** website có cả A và AAAA. IPv4 frontend vận hành tốt; IPv6 VIP chưa có default return route hoặc ingress rule TCP/443. Browser dual-stack đôi khi vẫn vào được vì fallback IPv4.

~~~text
A record:    203.0.113.20
AAAA record: 2001:db8:10::20

Test-NetConnection '203.0.113.20' -Port 443:
  TcpTestSucceeded=True

Test-NetConnection '2001:db8:10::20' -Port 443:
  TcpTestSucceeded=False

Client browser:
  Trang có thể mở sau fallback qua IPv4
~~~

**Phân tích:** cùng hostname không có nghĩa hai address families dùng chung route/firewall/listener. Một `PingSucceeded=False` với IPv6 không đủ chứng minh TCP fail; ở đây **TCP port test IPv6 riêng** mới cho thấy khác biệt transport. Kiểm tra source IPv6, route/ND, default gateway, firewall IPv6, listener và return path.

**Khắc phục:** sửa đúng IPv6 route/ACL/listener khi chứng minh, hoặc điều chỉnh AAAA có kiểm soát, đánh giá cả IPv6-only users. Không mở `::/0` mọi port hoặc tắt IPv6 toàn tổ chức.

**Nghiệm thu:** TCP/TLS/HTTP qua từng family hoạt động theo hợp đồng, IPv4 không regression và các negative controls ngoài phạm vi vẫn deny.



## 27. Bài tập tự kiểm tra và đáp án

### Bài 1 — ICMP Echo kiểm tra port nào?

Khi chạy `Test-NetConnection -ComputerName app.example.com` không có `-Port`, phép thử đang kiểm tra TCP/443 hay ICMP?

**Đáp án:** Chế độ kiểm tra kết nối cơ bản dùng ICMP Echo (theo công cụ/OS hỗ trợ), không có destination TCP port. Ping success không chứng minh TCP/443 hoạt động.

### Bài 2 — TCP/443 khác HTTPS health

`Test-NetConnection app.example.com -Port 443` cho `TcpTestSucceeded=True`. Có thể nói HTTP 200 và certificate hợp lệ chưa?

**Đáp án:** Chưa. TCP connect không gửi TLS handshake đầy đủ có xác minh certificate hoặc HTTP request. Phải thử HTTPS đúng hostname/path bằng công cụ như `curl.exe`.

### Bài 3 — Ping False, TCP True

Ping thất bại nhưng TCP/443 thành công từ cùng IP nguồn đến cùng IP đích. Điều đó có nhất thiết mâu thuẫn không?

**Đáp án:** Không. ICMP Echo có thể bị block/rate-limit độc lập, trong khi TCP/443 được cho qua. Nếu HTTPS hoạt động đúng thì không cần mở ping chỉ để đổi Boolean.

### Bài 4 — Ping True, TCP False

Server trả lời ping nhưng TCP connect tới 8443 fail. Nêu ba giả thuyết hợp lý.

**Đáp án:** Sai port hoặc chưa có listener, firewall/ACL chỉ chặn TCP/8443, route/return path/chính sách TCP khác ICMP. Cần listener, packet capture và verdict logs, không từ ping suy lỗi phải ở client.

### Bài 5 — Cả hai False

Nếu PingSucceeded=False và TcpTestSucceeded=False, có chắc IP unreachable không?

**Đáp án:** Không. Cả ICMP và TCP có thể bị firewall chặn riêng, hoặc DNS/route/source bị sai. Kiểm tra RemoteAddress, SourceAddress, interface, DNS và packet path trước.

### Bài 6 — Cả hai True

Ping và TCP/443 thành công nhưng API trả HTTP 500. Có nên tăng quyền Windows Firewall?

**Đáp án:** Không mặc định. Đã có HTTP response ở L7; điều tra app/backend/database, request ID và HTTP logs. Chỉ sửa firewall khi có bằng chứng rule cụ thể gây lỗi.

### Bài 7 — Lệnh nào kiểm tra TCP?

Trong các lệnh sau, lệnh nào kiểm tra TCP/3389?

~~~powershell
Test-NetConnection -ComputerName rdp.example.com
Test-NetConnection -ComputerName rdp.example.com -Port 3389
~~~

**Đáp án:** Lệnh thứ hai. Lệnh thứ nhất là kiểm tra ICMP cơ bản. Việc thử RDP/3389 chỉ nên thực hiện với hệ được cấp quyền, và TCP True chưa chứng minh đăng nhập RDP thành công.

### Bài 8 — Quiet vs Detailed

Tại sao `-InformationLevel Quiet` không phù hợp làm chứng cứ duy nhất trong ticket phức tạp?

**Đáp án:** Nó thường chỉ trả Boolean, bỏ thông tin IP nguồn/đích/interface và ngữ cảnh. Dùng `Detailed`, lưu warning/error, UTC và kết quả cùng tầng ứng dụng.

### Bài 9 — DNS nhiều A

Tên miền trả hai A records. `PingSucceeded=True` từ lần đầu và `TcpTestSucceeded=False` lần hai có thể đang so hai endpoint khác không?

**Đáp án:** Có. Phải xem `RemoteAddress` của từng probe, thử từng IP literal trong phạm vi cho phép và giữ hostname/SNI khi kiểm tra HTTPS.

### Bài 10 — SourceAddress khác địa chỉ server nhìn thấy

Client báo SourceAddress `192.0.2.10`, backend logs thấy source `198.51.100.5`. Có phải chắc logs sai?

**Đáp án:** Không. Có thể SNAT/NAT gateway đã đổi source IP và port. Ghép NAT translation/flow logs và 5-tuple trước/sau NAT.

### Bài 11 — IPv4 vs IPv6

TCP/443 tới A record True, tới AAAA False. Điều gì cần kiểm?

**Đáp án:** IPv6 source address/route/ND, IPv6 firewall và listener/return path; không coi TCP/443 IPv4 True là bảo đảm IPv6 và không mở `::/0` toàn bộ ports.

### Bài 12 — VPN split-tunnel

Máy ngoài VPN tới public edge True nhưng trong VPN tới private A record False. Có được suy backend chắc chết?

**Đáp án:** Chưa. So DNS, RemoteAddress, SourceAddress, InterfaceAlias và route/VPN policy; có thể đường đi tới private subnet bị thiếu.

### Bài 13 — TCP/53

`Test-NetConnection -Port 53` True, nhưng DNS resolver queries timeout. Điều này có bất hợp lý không?

**Đáp án:** Không. Lệnh kiểm tra TCP/53, trong khi DNS queries có thể dùng UDP/53, DoT hoặc DoH. Cần thử resolver/protocol đúng và xem flow logs.

### Bài 14 — UDP/443 QUIC

TCP/443 True, trình duyệt HTTP/3 lỗi. `Test-NetConnection` đã chứng minh UDP/443 cho qua chưa?

**Đáp án:** Chưa. QUIC dùng UDP, cần công cụ QUIC/HTTP3 và UDP policy/packet capture; TCP test không chứng minh UDP.

### Bài 15 — TLS certificate mismatch

`TcpTestSucceeded=True`, `curl.exe` báo certificate không khớp hostname. Root cause có thể nằm ở đâu?

**Đáp án:** TLS listener/vhost/SNI/certificate SAN/trust hoặc sai edge IP. Không bỏ certificate verification để biến lỗi thành “pass”.

### Bài 16 — HTTP 503

Client TCP/TLS tới VIP thành công nhưng proxy trả HTTP 503 vì no healthy upstream. Có nên mở ICMP Echo ở VIP?

**Đáp án:** Không. Xác minh backend target health, proxy→backend connection, listener và L7 logs; ICMP Echo không chữa upstream 503.

### Bài 17 — TCP SYN không có SYN-ACK

Client capture thấy SYN retransmissions, server capture không thấy SYN. Có đủ kết luận firewall F chặn không?

**Đáp án:** Chưa. Gợi ý gói không đến server hoặc capture thiếu, cần NAT mapping, route/ACL và capture/flow logs trung gian để quy đúng chặng.

### Bài 18 — Server gửi SYN-ACK nhưng client không nhận

Hướng điều tra nào ưu tiên?

**Đáp án:** Return path, NAT mapping, asymmetric routing, stateful inspection, ingress phía client và capture đúng interface/UTC. Không chỉ kiểm tra server listener vì server đã gửi phản hồi.

### Bài 19 — SYN→RST/ACK

Client nhận TCP RST/ACK ngay sau SYN. Có thể nói port bị drop silently không?

**Đáp án:** Không. Một điểm chủ động từ chối kết nối (listener không có hoặc policy REJECT). Cần xác định RST source; firewall có thể tạo RST thay server.

### Bài 20 — Windows listener trên localhost

Server có listener `127.0.0.1:443` và ping public IP True; client public TCP/443 False. Vì sao?

**Đáp án:** Listener loopback không tự tiếp nhận kết nối đến external interface. Cần kiểm tra bind address, port publish/LB và firewall theo kiến trúc đã duyệt.

### Bài 21 — App dùng forward proxy

`Test-NetConnection -ComputerName origin.example.com -Port 443` False nhưng browser HTTPS qua proxy True. Có mâu thuẫn không?

**Đáp án:** Không. PowerShell probe có thể đi trực tiếp origin còn browser dùng proxy, nơi thực hiện kết nối tới origin. Phải xác định chặng client→proxy và proxy→origin, mỗi chặng cần nguồn/port policy riêng.

### Bài 22 — Timeout connection sau idle

TCP/443 probe một lần True, nhưng gRPC stream dài bị reset sau 60 giây idle. Có thể tuyên bố TCP layer đã được kiểm chứng đủ chưa?

**Đáp án:** Chưa. Probe ngắn không kiểm tra idle timeout/session expiration, TCP keepalive, HTTP/2 PING hoặc proxy/backend state. Cần flow timeline/capture và long-lived test có quyền.

### Bài 23 — Một lỗi ở gRPC nhưng HTTPS GET khỏe

GET `/health` trả 200, gRPC call có `grpc-status: 14`. TNC TCP True có giúp xác định nguyên nhân không?

**Đáp án:** Chỉ hỗ trợ bằng chứng TCP connect được. Cần kiểm tra HTTP/2 ALPN, grpc-status/trailers, deadline, backend method/route và service logs.

### Bài 24 — Test-NetConnection -TraceRoute

Một hop traceroute hiển thị ba dấu sao. Có chắc đó là nơi TCP/443 bị drop không?

**Đáp án:** Không. TTL/Hop Limit/ICMP Time Exceeded có thể bị lọc/rate-limit. Trace route không tương đương TCP port flow; cần capture/flow logs trên đường thật.

### Bài 25 — Thay đổi policy có kiểm soát

Sau khi log chứng minh một rule deny sai TCP/8443 của subnet được phép, thay đổi tối thiểu cần những thông tin nào?

**Đáp án:** Đúng source identity/CIDR, destination IP/zone, TCP/8443, hướng, NAT stage, rule priority/owner, logging, time window và rollback. Kiểm tra positive flow được phép và negative controls ngoài nguồn/cổng/đích vẫn deny.

### Bài 26 — Port có mở không khi PingSucceeded=False?

Một script chỉ dùng `if (-not $icmp.PingSucceeded) { throw 'Host down' }` trước khi thử TCP port. Sai ở đâu?

**Đáp án:** Script dùng ICMP Echo làm prerequisite giả tạo cho TCP; sẽ false-negative trên máy chủ chặn ping hợp lệ. Phải ghi hai kết quả riêng, không dừng TCP test vì ICMP fail nếu mục tiêu là service TCP.

### Bài 27 — Một lần pass có đại diện toàn ngày?

TCP/443 True lúc 10:00 nhưng lỗi xảy ra dưới tải từ 16:00–17:00. Kết luận thế nào?

**Đáp án:** Chưa xác minh được cửa sổ lỗi. Cần đo đúng thời điểm/tải, source group, selected IP, latency/error rate và session state, tránh phát probe không giới hạn gây thêm sự cố.

### Bài 28 — Bảo mật khi thu PCAP

PCAP chứa private IP, hostname, HTTP cookie chưa mã hóa và thông tin TLS metadata. Có thể đính kèm lên ticket công khai không?

**Đáp án:** Không. Giữ trong kho có quyền, redact/tokenize nhạy cảm, hạn chế retention và chỉ capture flow cần thiết; không chia sẻ credential hoặc TLS key material.

## 28. Mẫu biên bản chẩn đoán Windows theo từng lớp

~~~text
INCIDENT:
Ticket, owner, timestamp UTC, thời lượng và tỷ lệ lỗi:
Client device/OS/PowerShell version:
Source network, VPN status, proxy setting và interface:
Application hostname, URL, method/path, protocol và port:
Thông báo lỗi nguyên văn từ người dùng/app:
Có thay DNS/firewall/VPN/LB/service gần đây?

DNS:
Resolver client, A, AAAA, CNAME, RCODE/cache:
Địa chỉ app thực chọn và TTL/split DNS/DoH:
Có nhiều IP/edge? Có kiểm từng IP không?

ICMP PROBE (riêng):
Command và thời điểm UTC:
ComputerName, RemoteAddress, SourceAddress, InterfaceAlias:
PingSucceeded, RTT nếu có, warning/error:
Có kiểm đúng IP/nguồn với TCP không?
Giới hạn của Echo test:

TCP PROBE (riêng):
Command Test-NetConnection có -Port:
RemoteAddress, RemotePort, SourceAddress, InterfaceAlias:
TcpTestSucceeded và warnings/errors:
TCP 5-tuple/source port nếu thu được:
Packet capture: SYN, SYN-ACK, ACK, RST, retransmissions:
Server listener và firewall verdict/flow ID:
NAT mapping, route đi/route về nếu fail:

APPLICATION FOLLOW-UP:
TLS SNI, certificate trust/hostname, ALPN:
HTTP URL Host/path, status, request ID:
gRPC status/trailers nếu liên quan:
Forward proxy/CDN/LB chosen upstream/target health:
UDP/53 hoặc UDP/443 nếu protocol thực sử dụng UDP:
Backend/service logs và business result:

HYPOTHESIS/CHANGE:
Điều đã chứng minh và lớp lỗi đầu tiên:
Giả thuyết chưa đủ bằng chứng:
Change hẹp, source/dest/port/protocol/zone/owner:
Positive tests, negative controls và regression:
Canary/time window, rollback và tiêu chí dừng:

POST-CHANGE:
Thử lại trên cùng client/source/RemoteAddress/port/UTC:
Ping/TCP/TLS/HTTP kết quả riêng:
Error rate/p95 tại cửa sổ từng gây lỗi:
Rule verdict, listener/route/selected backend:
Không ảnh hưởng traffic ngoài phạm vi:
Người xác nhận, thời gian theo dõi và giới hạn còn lại:
~~~

**Ví dụ kết luận có căn cứ:** “09:00 UTC trên laptop A (SourceAddress 192.0.2.10, Ethernet), hostname app.example.com phân giải thành 203.0.113.20. Test-NetConnection không có -Port cho PingSucceeded=False; kiểm tra TCP/443 đến cùng IP cho TcpTestSucceeded=True. cURL tới URL hostname thật xác minh certificate hợp lệ và GET /health trả HTTP 200. Kết quả cho thấy ICMP Echo không được trả lời nhưng TCP/TLS/HTTP health hoạt động trong thời điểm thử. Chưa xác minh mọi API route hoặc giờ cao điểm; không có cơ sở mở ICMP Echo để sửa ứng dụng.”

## 29. Checklist nghiệm thu

- [ ] Tiêu đề và nội dung đúng mục tiêu: **ICMP Echo khác TCP connect đến port**.
- [ ] Đã phân biệt `Test-NetConnection` ping mode và `-Port` mode.
- [ ] Đã đọc `PingSucceeded`, `TcpTestSucceeded` riêng, không lấy một trường thay trường kia.
- [ ] Ghi `ComputerName`, `RemoteAddress`, `SourceAddress`, `InterfaceAlias` và TCP port/time.
- [ ] Kiểm tra cùng destination IP khi so ICMP/TCP; có nhiều A/AAAA thì thử từng IP phù hợp.
- [ ] Đã xem DNS resolver, split DNS, DoH/cache hoặc IPv4/IPv6 selection khi có dấu hiệu.
- [ ] Phân biệt `Quiet` Boolean với `Detailed` có ngữ cảnh và output khác nhau theo build.
- [ ] Đã kiểm tra source/interface/route, VPN và NAT mapping trong đúng network vantage.
- [ ] Không dùng traceroute ICMP là bằng chứng trực tiếp một port TCP bị chặn.
- [ ] Hiểu port TCP/53 không đại diện DNS UDP/53; TCP/443 không đại diện QUIC UDP/443.
- [ ] TCP True không tự chứng minh TLS/HTTP/gRPC hay backend origin hoạt động.
- [ ] Nếu TCP True nhưng app lỗi, đã kiểm tra certificate/SNI/Host/path/status và backend logs.
- [ ] Nếu TCP False, đã phân biệt listener/RST với drop/SYN retransmission và return path.
- [ ] Nếu packet capture, đã dùng đúng interface, 5-tuple, NAT, đồng hồ UTC và quyền dữ liệu.
- [ ] Không dùng ping fail làm lý do disable Windows Firewall hoặc mở any/any.
- [ ] Đã xác định effective firewall profile/rule/zone trước khi chỉnh policy và giữ default deny.
- [ ] Mọi thay đổi có owner, phê duyệt, phạm vi hẹp, canary/rollback và negative controls.
- [ ] Đã thử từ đúng source/client/subnet, không chỉ từ laptop admin hoặc local loopback.
- [ ] Phân biệt kiểm tra TCP ngắn với session dài chịu idle timeout, proxy, auth và DB.
- [ ] Có thử ứng dụng thực với request read-only hoặc test tenant, không gây side effects production.
- [ ] Kết quả sau sửa bao gồm TCP, TLS, HTTP/business và regression theo cùng thời điểm/tải.
- [ ] Biên bản ghi rõ **điều đã chứng minh, giới hạn và bước cần kiểm thêm**, không suy rộng từ một Boolean.

## 30. Tóm tắt cách diễn giải kết quả

~~~text
Bắt đầu từ một endpoint cụ thể:
  1) DNS trả IP nào? IPv4 hay IPv6?
  2) Source IP/interface và route/VPN nào?
  3) ICMP Echo có reply không? (một phép thử độc lập)
  4) TCP connect tới IP:PORT có thành công không?
  5) Nếu TCP fail: SYN không rời client, drop, RST hay lỗi đường về?
  6) Nếu TCP pass: TLS SNI/cert/ALPN có đúng không?
  7) HTTP/gRPC business response và selected backend có đúng không?
  8) Đối chứng cùng source/path/time, thay đổi hẹp rồi hậu kiểm.
~~~

**Nguyên tắc cốt lõi:** **Ping kiểm tra khả năng nhận ICMP Echo Reply; `Test-NetConnection -Port` kiểm tra TCP connect tới cổng đích.** Hai phép thử không thay thế nhau và đều chưa đủ xác nhận toàn bộ ứng dụng. Luôn giữ đúng **hostname/IP được chọn, source/interface, thời điểm và giao thức**, đọc `PingSucceeded` khác `TcpTestSucceeded`, rồi kiểm chứng tiếp DNS/routing, TLS và HTTP bằng capture/log và phép thử có kiểm soát thay vì tắt firewall hoặc thay đổi cấu hình theo phỏng đoán.
