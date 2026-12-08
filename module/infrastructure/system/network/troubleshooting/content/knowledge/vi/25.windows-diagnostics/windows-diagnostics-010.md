# Ghi nhận sự kiện và bằng chứng trước khi đặt lại cấu hình mạng

## 1. Tình huống: reset xong hết lỗi, nhưng nguyên nhân biến mất

Một nhân viên dùng Windows 11 bị gián đoạn truy cập `https://api.example.test/health` khi VPN đang kết nối. Người trực hỗ trợ muốn chạy ngay:

~~~powershell
ipconfig /flushdns
netsh winsock reset
netsh int ip reset
~~~

sau đó khởi động lại máy. Nếu lỗi tạm hết, nhóm không còn biết trước thay đổi client đã dùng DNS/NRPT policy nào, có nhận sai DHCP lease không, TCP SYN bị chặn ở VPN hay firewall, proxy/PAC có thay đổi hay Wi-Fi vừa roam khỏi AP. Reset có thể làm mất trạng thái **đang cần để phân tích**; sự biến mất của lỗi sau reset **không phải bằng chứng về nguyên nhân gốc**.

Bài thuộc chương **Chẩn đoán Windows** của module **NETWORK_TROUBLESHOOTING**: rèn cách xác định triệu chứng, phạm vi ảnh hưởng rồi kiểm DNS, IP, routing, TCP, TLS và HTTP bằng đo đạc, packet capture và logs, trước khi thay cấu hình theo phỏng đoán.

### Mục tiêu học tập

1. Xây dựng bộ chứng cứ **trước can thiệp**: thời gian, IP/DHCP, DNS/cache, route/interface, socket/process, proxy/VPN/Wi-Fi, Event Viewer, application logs.
2. Dùng PowerShell, `ipconfig`, `route`, `netsh`, `Test-NetConnection`, `Resolve-DnsName`, `Get-WinEvent` và `curl.exe` để quan sát không làm thay đổi network state.
3. Định vị thất bại theo chuỗi DNS → IP/route → TCP → TLS → HTTP; phân biệt lỗi client, VPN, Wi-Fi, firewall, proxy, endpoint.
4. Chọn evidence snapshot, Windows event history hoặc ETW/packet trace phù hợp và đánh giá giới hạn riêng của mỗi loại.
5. Hiểu việc reset DNS cache, DHCP, adapter, Winsock/IP stack hoặc Network Reset có thể làm mất gì và gây gián đoạn ra sao.
6. Viết timeline, giả thuyết có thể bác bỏ, chọn một thay đổi có phê duyệt và so sánh số liệu trước/sau.
7. Bảo quản bản gốc, hạn chế thu dữ liệu nhạy cảm và bàn giao một báo cáo có thể được nhóm khác kiểm chứng.

> **An toàn:** `api.example.test` và các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` là ví dụ tài liệu, không mặc định là endpoint đang hoạt động. Lệnh có tác động trong bài **chỉ để nhận biết và lên kế hoạch**, không tự chạy trên hệ thống sản xuất. Chỉ thu event logs/pcap trên thiết bị được phép và cất trong kho bảo mật. Không xóa lịch sử sự kiện hoặc tắt bảo vệ endpoint để “thử mạng”.

## 2. Bản chất bằng chứng: snapshot, lịch sử, trace và log ứng dụng

Đừng nhầm những nguồn sau:

- **Snapshot trạng thái hiện tại:** địa chỉ IP, lease/DHCP, DNS server, route metric, adapter, connection profile, TCP sessions. Chúng có thể đổi ngay sau reconnect, renew hoặc reset.
- **Event history:** các sự kiện đã ghi bởi Windows networking, driver, DHCP Client, WLAN AutoConfig, VPN client hoặc ứng dụng. Log có retention, có thể bị tắt hoặc ghi thiếu mức chi tiết cần thiết.
- **ETW/packet capture:** theo dõi packet hoặc network events từ lúc trace **được bật**; không tạo lại được toàn bộ traffic đã xảy ra trước đó.
- **Application, VPN, proxy và backend logs:** request IDs, error codes, upstream timing, policy denies; giúp ghép tương quan qua nhiều thiết bị.

| Thay đổi sớm | Dữ kiện có thể bị thay/không còn | Hệ quả vận hành |
| --- | --- | --- |
| `ipconfig /flushdns` | Positive/negative DNS cache entries, TTL còn lại | Làm lại resolution, có thể tạm che sự cố |
| `ipconfig /release` và `/renew` | IP lease, DHCP options, DNS/gateway cũ | Gián đoạn thiết bị, có thể mất remote access |
| Disable/Enable adapter | Association, link state, TCP sessions, metrics | Ngắt Wi-Fi/VPN và kết nối ứng dụng |
| `netsh winsock reset` | Winsock catalog/protocol provider state | Có thể yêu cầu restart, ảnh hưởng agent/VPN |
| `netsh int ip reset` | TCP/IP stack và một số IP settings | Phụ thuộc bản OS, cần recovery/rollback |
| Network Reset trong Settings | Network adapter/component settings | Can thiệp rộng, có thể phải thiết lập lại VPN |
| Reboot | In-memory socket/driver/queue/cache/trace trạng thái tạm | Mất điều kiện tái hiện và phiên đăng nhập |
| Xóa Event Viewer logs | Record history, event chronology | Giảm khả năng điều tra và audit |

**Lưu ý:** phạm vi chi tiết của mỗi thao tác phụ thuộc Windows build, driver, agent bảo mật, VPN, Group Policy/MDM. Không tự suy “reset này luôn xóa mọi cấu hình” hoặc “reset này an toàn tuyệt đối”.

### 2.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Người dùng báo mất mạng / DNS lỗi / HTTPS timeout"] --> B["Ghi chính xác symptom, phạm vi, giờ và tác động"]
    B --> C["Snapshot chỉ đọc: adapter, IP, route, DNS, sockets"]
    C --> D["Đối chiếu event logs + VPN/Wi-Fi + application"]
    D --> E{"Cần trace lúc lỗi tái hiện?"}
    E -->|Có, đã được phép| F["Bật ETW/packet capture hữu hạn rồi dừng"]
    E -->|Không| G["Khoanh vùng DNS/IP/TCP/TLS/HTTP"]
    F --> G
    G --> H["H1/H2 và phép thử bác bỏ từng giả thuyết"]
    H --> I{"Can thiệp có approval và rollback?"}
    I -->|Không| J["Báo giới hạn; tiếp tục quan sát"]
    I -->|Có| K["Thay đổi một biến có kiểm soát"]
    K --> L["Đo lại, ghi kết luận và lưu chứng cứ"]
~~~

Không phải mọi sự cố đều có thể dành nhiều thời gian trước khi khôi phục. Trong khẩn cấp, thu **bằng chứng tối thiểu khả thi**, ghi lý do bỏ qua bước nào, ai phê duyệt và mốc can thiệp. Với thiết bị nghi bị tấn công, ưu tiên quy trình security/forensics, vì reboot/reset có thể phá evidence.

## 3. Bảo quản chuỗi bằng chứng và tính riêng tư

### 3.1. Ghi mốc thời gian đúng, không chỉ “lỗi lúc sáng”

Một phiếu tiếp nhận nên gồm:

~~~text
Ticket INC-xxxx; nguồn báo và người thu:
Thời gian local + timezone, mốc UTC:
First seen / last known good / lần tái hiện mới nhất:
Máy, OS build, reboot gần nhất, user session/remote support:
Loại mạng Ethernet/Wi-Fi/VPN/VM; vị trí mạng:
App và phiên bản; hostname/IP:port thực, IPv4/IPv6:
Lỗi nguyên văn, HTTP/gRPC status, request/trace ID nếu có:
Phạm vi: một app, một máy, một site, nhiều users:
Ảnh hưởng hoạt động và điều kiện xảy ra (tải, VPN, roaming):
Những hành động đã thử: flush, renew, reboot, update, policy:
Quyền thu thập, file lưu, retention, dữ liệu cần ẩn:
~~~

Nếu timestamp ở client, VPN gateway, DNS server và backend không cùng time reference, không ghép chúng như sự kiện đồng thời chỉ từ chuỗi giờ in trên log. Ghi đồng hồ/time zone và sai số nếu biết; **không đổi clock máy để làm log trông khớp**.

### 3.2. Bản gốc và bản phân tích

Lưu EVTX/ETL/pcap/nguyên bản output được phép trong nơi có phân quyền. Tạo bản đã che dữ liệu để đính kèm ticket. Một file đã xuất có thể được kiểm tra SHA-256:

~~~powershell
# Chỉ dùng khi file đã được xuất hợp lệ vào vùng an toàn
Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\SecureEvidence\client-system.evtx'
~~~

Hash giúp kiểm tra file **không bị thay đổi sau thời điểm hash**, không chứng minh log đúng giờ, không bị thiếu hoặc không bị sửa trước khi thu. Ghi tool, nguồn log, người thu và thời gian xuất.

### 3.3. Thu tối thiểu, hạn chế lộ dữ liệu

`ipconfig /all` có thể chứa địa chỉ DNS, MAC, domain; `Get-NetTCPConnection` có remote IP nội bộ; proxy PAC URL, SSID/BSSID và VPN gateway có thể nhạy cảm. Trace có thể chứa DNS names, cookie, token, Authorization headers hoặc payload plaintext của dịch vụ khác. **Không xuất VPN private key, Wi-Fi passwords hay credentials**. Không gửi raw trace lên website bên ngoài tổ chức; không đính kèm log bảo mật nguyên bản vào ticket công khai.

## 4. Bộ snapshot trong năm phút đầu: clock, OS, adapter, IP

### 4.1. Mốc thời gian và build Windows

~~~powershell
# Các lệnh chỉ đọc; offset-aware local/UTC timestamps
[DateTimeOffset]::Now.ToString('o')
[DateTimeOffset]::UtcNow.ToString('o')
Get-TimeZone

# Phiên bản hệ điều hành và lần boot gần đây
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, LastBootUpTime
$PSVersionTable.PSVersion

# Source và trạng thái Windows Time khi có quyền
w32tm /query /status
~~~

`LastBootUpTime` hữu ích để so “lỗi biến mất sau reboot” với log, nhưng không xác định nguyên nhân. `w32tm` cung cấp thông tin nguồn đồng hồ, không tự chứng minh độ chính xác tuyệt đối. Đọc time status nhưng không chỉnh time service hoặc time source trong giai đoạn lấy bằng chứng.

### 4.2. Giao diện, IP, DHCP, connection profile

~~~powershell
# Gồm adapter ảo/ẩn nếu bản Windows hỗ trợ
Get-NetAdapter -IncludeHidden |
  Select-Object Name, InterfaceDescription, InterfaceIndex, Status, LinkSpeed, MacAddress

Get-NetIPConfiguration -Detailed

Get-NetIPAddress |
  Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, IPAddress, PrefixLength, PrefixOrigin, SuffixOrigin, AddressState

Get-NetIPInterface |
  Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, ConnectionState, Dhcp, InterfaceMetric, NlMtu

Get-NetConnectionProfile

# Đọc trạng thái mạng legacy, KHÔNG release/renew ở bước này
ipconfig /all
~~~

Lưu **InterfaceIndex, IP family, prefix, gateway, DHCP enabled, DNS, metric, link state** cho đúng interface. Một máy có Ethernet, Wi-Fi, Hyper-V vEthernet, WSL, VPN TAP/TUN và nhiều adapter bảo mật; đừng chọn interface theo tên “Ethernet” đơn thuần.

### 4.3. Route, neighbor table, counters

~~~powershell
Get-NetRoute | Sort-Object InterfaceIndex, DestinationPrefix |
  Select-Object InterfaceIndex, DestinationPrefix, NextHop, RouteMetric, PolicyStore

route print -4
route print -6

Get-NetNeighbor |
  Select-Object InterfaceIndex, IPAddress, LinkLayerAddress, State

Get-NetAdapterStatistics |
  Select-Object Name, ReceivedBytes, SentBytes, ReceivedUnicastPackets, SentUnicastPackets, ReceivedDiscardedPackets, OutboundDiscardedPackets
~~~

Một số counters không có trên một driver/build hoặc được tính ở mức khác; giá trị null **không đồng nghĩa 0**. Muốn biết discard tăng lúc lỗi, cần **snapshot lần 1 và lần 2** với khoảng cách thời gian và cùng adapter, tính delta. Counter tích lũy từ boot không tự giải thích lỗi vừa phát sinh.

### 4.4. Ví dụ địa chỉ APIPA trước khi renew

~~~text
Adapter: CorpWiFi (InterfaceIndex 19)
IPv4: 169.254.42.11/16
DHCP enabled: Yes
Default gateway: none
DNS servers: missing/unexpected
Wi-Fi association: connected
~~~

Đây là bằng chứng của **không có cấu hình DHCP hợp lệ cho giao diện ấy tại thời điểm đo**; nguyên nhân có thể ở DHCP server/relay, VLAN/AP, lease renewal, NIC driver, policy hoặc đường L2. Nếu renew xong nhận `10.40.7.123`, trạng thái ban đầu đã thay đổi. Thu cùng lúc **DHCP/WLAN event history** trước khi renew, không kết luận “DHCP server chết” chỉ từ 169.254.

## 5. Wi-Fi, VPN, Hyper-V/WSL và nhiều đường ra mạng

### 5.1. Adapter Up không chứng minh ứng dụng hoạt động

~~~powershell
Get-NetAdapter -IncludeHidden |
  Sort-Object InterfaceIndex |
  Format-Table Name, InterfaceDescription, InterfaceIndex, Status, LinkSpeed -AutoSize

Get-NetAdapter |
  Select-Object Name, DriverVersion, DriverDate, DriverFileName
~~~

`Status=Up` thường phản ánh link-level state và driver visibility; nó **không chứng minh** DNS, TCP/443, TLS, HTTP hoặc proxy. Máy có thể đang truy cập VPN bằng route khác adapter Wi-Fi mà người vận hành vừa ping.

### 5.2. Dữ liệu Wi-Fi trước khi tắt/bật card

~~~powershell
netsh wlan show interfaces
netsh wlan show profiles
~~~

Quan tâm SSID, BSSID, signal, channel/band, association, authentication, time of roam và driver events. Danh sách profile names có thể là dữ liệu nhạy cảm; không export cleartext Wi-Fi keys. Tránh `netsh wlan delete profile` hoặc “Forget network” trước khi giữ evidence và phương án tái kết nối.

### 5.3. VPN và split tunnel

~~~powershell
# Chỉ các VPN do Windows cmdlet quản lý tương ứng
Get-VpnConnection

# Kiểm default route và DNS servers/interface metrics
Get-NetRoute | Where-Object DestinationPrefix -in '0.0.0.0/0', '::/0'
Get-DnsClientServerAddress
~~~

`Get-VpnConnection` không nhất thiết hiển thị mọi VPN agent của hãng thứ ba. Khi dùng corporate VPN client, phải lấy **adapter status, agent logs, route/split-DNS policy và thời gian tunnel up/down** từ công cụ hỗ trợ. Không dump saved credentials, VPN keys hoặc toàn bộ cấu hình bí mật vào ticket.

### 5.4. Windows host khác ngữ cảnh WSL2/VM

Windows có thể có `vEthernet` và NAT/virtual switch; app trong WSL2 hoặc VM có network stack, resolver, routes riêng. `Get-NetIPConfiguration` ở host **không tự mô tả** namespace/route bên trong guest. Packet ở guest veth/virtual adapter và host physical NIC có thể được quan sát hai lần, đôi khi trước/sau NAT hay encapsulation. Không đếm các bản ghi ấy thành hai HTTP requests.

### 5.5. Route metrics phải xét đích cụ thể

~~~text
0.0.0.0/0 via 192.0.2.1 ifIndex 19 Wi-Fi interfaceMetric 40
0.0.0.0/0 via 10.30.0.1 ifIndex 42 VPN  interfaceMetric 10
10.40.0.0/16 via VPN ifIndex 42
~~~

Routing quyết định bằng **longest-prefix match**, kết hợp route/interface metrics, address family và policies/source. Một route cụ thể /16 có thể thắng default route khác. **Đừng suy chỉ từ nhãn “VPN Connected”**; phải lấy IP backend mà app thực truy cập và route tới IP đó, ghi time window.

## 6. DNS: cache/NRPT/split DNS trước thao tác flush

### 6.1. Chụp trạng thái DNS nguyên vẹn

~~~powershell
Get-DnsClientServerAddress |
  Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, ServerAddresses

Get-DnsClient |
  Select-Object InterfaceAlias, InterfaceIndex, ConnectionSpecificSuffix, RegisterThisConnectionsAddress

Get-DnsClientCache

# Legacy read-only cache view
ipconfig /displaydns

# Nếu cmdlet/module hỗ trợ, kiểm Name Resolution Policy Table
Get-DnsClientNrptPolicy
~~~

`Get-DnsClientCache` không nhất thiết thấy DNS của một browser dùng Secure DNS/DoH, một app có cache riêng hoặc một proxy resolves remotely. TTL có thể hết trong khi bạn đang điều tra. **Phải ghi cache trước `ipconfig /flushdns`**, nhất là các negative cache entries và split-DNS names. Không ngụy tạo snapshot cache trước khi flush nếu thao tác đã được thực hiện.

### 6.2. Truy vấn so A/AAAA và server

~~~powershell
# Chỉ thực hiện với tên và server hợp lệ trong môi trường có quyền
Resolve-DnsName -Name api.example.test -Type A
Resolve-DnsName -Name api.example.test -Type AAAA
Resolve-DnsName -Name api.example.test -Type A -Server 192.0.2.53

nslookup api.example.test
~~~

`Resolve-DnsName -Server`/`nslookup` có thể không đi qua cùng hosts/NSS/cache/NRPT/proxy behavior như ứng dụng. NXDOMAIN tại DNS public không bác bỏ một private name trong VPN split DNS. Đối chiếu **server queried, record type, response code, search suffix, timestamp, VPN state và actual remote IP**.

### 6.3. Vì sao VPN reconnect dễ làm DNS thay?

~~~text
10:00 VPN on:
  private api.example.test -> 10.40.9.20
  corporate DNS/NRPT selects internal resolver

10:05 VPN disconnect:
  app may use cached IP, public DNS or error

10:06 VPN reconnect:
  DNS server/route/NRPT state or app cache may differ
~~~

Chỉ flush cache có thể làm lỗi tạm biến mất hoặc khiến lỗi lộ ra; không chứng minh VPN split DNS đã đúng. Thu VPN timeline và resolver context **trước**, sau đó mới thử từng giả thuyết.


## 7. Kiểm route, TCP sessions và đường đi: từ “không mở được” đến một chặng cụ thể

### 7.1. Xác định endpoint thực, không chỉ FQDN

Một hostname có thể trả IPv4/IPv6, CDN edge khác nhau hoặc được ứng dụng gửi qua proxy. Để khoanh vùng, ghi **actual remote IP:port, source IP/interface, protocol và time window**, cùng trạng thái VPN. Một lệnh ping tới gateway không kiểm đường TCP đến backend.

~~~powershell
# Dùng hostname thực được cấp quyền thay tên minh họa
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed

# Đọc toàn bộ route theo address family, không thay cấu hình
route print -4
route print -6

# Dùng nguồn test phù hợp nếu cần xác minh ICMP/path
ping -4 -n 8 203.0.113.30
tracert -d 203.0.113.30
~~~

`Test-NetConnection -Port` xác minh TCP connection (theo semantics của công cụ), **không chứng minh TLS certificate, HTTP Host, proxy hay application backend đã thành công**. Windows `ping -n` là **số lần gửi**, khác Linux `ping -n` thường biểu thị numeric output. ICMP có thể bị rate-limit/deprioritize, vì vậy ping/tracert mất reply tại một hop không đủ kết luận mất packet trên transit path.

### 7.2. TCP state gắn với owning process

~~~powershell
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

Get-NetTCPConnection -State SynSent |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# Cross-check tiện dùng, có PID nhưng không tự gắn request ID
netstat -ano
~~~

Snapshot `SynSent` có thể không thấy một kết nối thất bại cực ngắn; cũng có thể xuất hiện do các ứng dụng khác cùng lúc. Dựa vào PID/process identity, timestamp, remote tuple và app log để ghép đúng. Một HTTP client đi qua proxy có TCP remote peer là **proxy**, không phải server origin; đừng tính route trực tiếp đến origin như route của app.

### 7.3. Phân biệt lỗi trước và sau TCP handshake

| Bằng chứng | Nên kiểm tiếp | Điều chưa thể kết luận |
| --- | --- | --- |
| DNS query fail/NXDOMAIN | Resolver, VPN NRPT, cache, DoH, split DNS | Server TCP bị down |
| IP không có default/specific route | DHCP/IP, route family, VPN metric | Backend firewall drop |
| SYN ra nhưng không thấy SYN-ACK | ACL, return path, NAT, server backlog, capture filter | Chắc chỉ server hoặc chỉ client sai |
| RST ngay sau SYN | Port/listener, policy reject, LB/proxy RST | Packet loss |
| TCP Established, TLS alert | SNI, cert, TLS version, mTLS, proxy | Windows IP route sai |
| HTTP 401/403 | Auth/policy/app | Reset Winsock có thể fix |
| HTTP 502/504 | Proxy upstream/backends, DNS riêng của proxy, timeout | DNS của laptop chắc chắn sai |
| RTT p99 cao theo Wi-Fi roam | Radio/driver/queue/QoS | DNS là nguyên nhân duy nhất |

### 7.4. Port test không thay thế thử ứng dụng

Một endpoint 443 có thể accept TCP nhưng trả TLS handshake failure khi SNI sai. HTTP/2 gRPC có thể multiplex nhiều streams, tạo deadline ngay cả khi TCP còn Established. Nếu đã qua tầng TCP, tiếp tục kiểm TLS/HTTP/log ứng dụng thay vì đẩy tất cả vào “Network Reset”.

## 8. Proxy, TLS, HTTP và browser: bằng chứng ngoài IP stack

### 8.1. WinHTTP và user proxy không giống nhau

~~~powershell
# WinHTTP system/service proxy (phụ thuộc ứng dụng)
netsh winhttp show proxy

# Per-user Internet Settings, có thể lộ PAC URL nên chỉ lưu bảo mật
Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings' |
  Select-Object ProxyEnable, ProxyServer, AutoConfigURL
~~~

Một service có thể dùng WinHTTP, browser dùng user proxy/PAC, VPN client có extension/proxy riêng, app có `HTTPS_PROXY`/`NO_PROXY` hoặc remote DNS qua proxy. **Không khẳng định `netsh winhttp show proxy` trả Direct access nghĩa tất cả ứng dụng không dùng proxy.**

Trước khi chạy `netsh winhttp reset proxy`, phải biết ứng dụng đích sử dụng WinHTTP hay proxy loại khác, có quản lý GPO/MDM và kế hoạch rollback.

### 8.2. Curl đo các mốc nhưng không phải OWD

~~~powershell
# Dùng curl.exe thay vì alias PowerShell; URL chỉ là ví dụ
curl.exe --connect-timeout 3 --max-time 12 -sS -o NUL -w 'remote=%{remote_ip} code=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' 'https://api.example.test/health'
~~~

Các `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` thường là **mốc thời gian tính từ đầu transfer** (giây), **không phải durations độc lập để cộng**. HTTP/2 connection reuse, TLS resumption, proxy hoặc HTTP/3 làm semantics các mốc thay đổi. Test `curl.exe` có thể không đi qua cùng browser proxy, cookie hay corporate trust như ứng dụng thật.

Khi muốn kiểm IP đích cụ thể mà vẫn giữ HTTPS Host/SNI, trong môi trường có endpoint hợp lệ:

~~~powershell
curl.exe --resolve 'api.example.test:443:203.0.113.30' --connect-timeout 3 --max-time 12 -sS -o NUL -w 'remote=%{remote_ip} code=%{http_code} total=%{time_total}\n' 'https://api.example.test/health'
~~~

Không dùng `-k` để bỏ certificate validation như một cách “chữa mạng”. Nếu certificate mismatch, đó là **bằng chứng TLS/SNI/trust** cần giữ, không phải lỗi được phép bỏ qua. Không lưu `curl -v` kèm Authorization/Cookie token vào ticket không bảo mật.

### 8.3. Chrome/Edge, trình duyệt và ứng dụng có resolver khác nhau

Một browser có thể sử dụng Secure DNS/DoH, DNS cache, service worker, HTTP/3/QUIC, proxy/PAC và session reuse riêng. Windows `Get-DnsClientCache` có thể không chứa mọi DNS lookup của browser. Nếu browser fail nhưng `Resolve-DnsName` OK, cần **browser-specific network diagnostics đã được tổ chức cho phép**, proxy logs và actual remote connections, không kết luận Windows DNS Client cache lỗi theo mặc định.

### 8.4. HTTPS status code cần được ghi nguyên văn

| Trạng thái | Ý nghĩa gợi ý | Phép thử tiếp |
| --- | --- | --- |
| TLS certificate verify failure | Trust chain, time/cert validity, TLS interception, SNI | Cert chain, proxy/security agent và time source |
| TLS handshake reset | TLS policy/cipher/version, mTLS, firewall/proxy | Client/server TLS logs, capture handshake |
| HTTP 301/302 loop | Redirect logic, proxy, cookie, scheme | Location headers đã che tokens, server logs |
| HTTP 401/403 | Auth, identity, policy, WAF | Request ID, auth logs |
| HTTP 408/504 | Request/proxy timeout, upstream delays | Upstream timing, TCP RTT/loss, backend logs |
| HTTP 502 | Gateway/backend upstream connect/TLS/HTTP failure | Proxy upstream logs và endpoint trace |
| gRPC DeadlineExceeded | RPC end-to-end deadline, queue/retry/flow control | gRPC request trace, server status, HTTP/2 |
| TCP connect refused | RST/no listener/policy | Port/listener, LB state và wire evidence |

**Giữ message nguyên văn** và timestamp trước reset, vì “network error” trong UI có thể là TLS certificate, captive portal, auth hoặc backend response khác nhau.

## 9. Event Viewer: tìm đúng channel và cắt đúng cửa sổ thời gian

### 9.1. Event logs giúp trả lời điều gì?

Event Viewer/Windows Event Log có thể ghi:

- NIC driver link reset, hardware warnings, device power/sleep transitions.
- Wi-Fi connect/roam/disconnect và authentication failures.
- DHCP Client lease attempt/renew/decline/timeouts.
- DNS Client resolver warnings nếu channel hoạt động.
- VPN/RAS/WinHTTP hoặc service-specific failures (tùy Windows và phần mềm).
- TCP/IP stack, Windows Filtering Platform, firewall/audit events **khi provider/log được bật**.
- Service lifecycle, system reboot, time correction, patch/driver install.

**Không phải mỗi DNS query hay mỗi TCP drop đều phát Event Viewer record.** Có channel bị disabled, ETW provider chỉ ghi khi session hoạt động, audit policy không bật; “không thấy event” không đồng nghĩa “không có lỗi”.

### 9.2. Khám phá channels hiện có, không đoán cứng tên

~~~powershell
# Chỉ liệt kê log/channels; dấu * là mẫu tên
Get-WinEvent -ListLog '*DNS*'
Get-WinEvent -ListLog '*Dhcp*'
Get-WinEvent -ListLog '*WLAN*'
Get-WinEvent -ListLog '*Network*'

# Xem log metadata của những channel mà máy thật có
Get-WinEvent -ListLog 'System'
Get-WinEvent -ListLog 'Application'
~~~

Các tên `Microsoft-Windows-DNS-Client/Operational`, `Microsoft-Windows-WLAN-AutoConfig/Operational` hoặc `Microsoft-Windows-Dhcp-Client/Admin` có thể tồn tại trên một số phiên bản, nhưng **không mặc định có, enabled hoặc có record trên mọi máy**. Kiểm `IsEnabled`, `RecordCount` và quyền truy cập; nếu command báo channel không tồn tại, không đổi thành “Windows không có DNS lỗi”.

### 9.3. Trích một time window bằng PowerShell

~~~powershell
# Ví dụ: đọc 2 giờ gần đây trong System, giới hạn số events
$since = (Get-Date).AddHours(-2)
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since} -MaxEvents 200 |
  Select-Object TimeCreated, ProviderName, Id, LevelDisplayName, RecordId, Message
~~~

Lệnh này **chỉ đọc**, và chọn tối đa 200 events nên có thể bỏ sót sự kiện liên quan nếu máy đang sinh log dày. Trong một incident thực, lọc thêm provider/event IDs **sau khi khám phá** và thu đủ quanh mốc lỗi, không cắt ngẫu nhiên rồi coi thiếu record là không có event.

Nếu đã xác minh channel có thật:

~~~powershell
$since = (Get-Date).AddHours(-2)
Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-DNS-Client/Operational'; StartTime=$since} -MaxEvents 200 |
  Select-Object TimeCreated, ProviderName, Id, LevelDisplayName, RecordId, Message
~~~

`Event ID` chỉ có ý nghĩa **kèm ProviderName + Channel + OS/build**. Cùng số ID từ hai providers có thể chỉ hai tình huống khác nhau. Cũng không suy một ID luôn mang cùng semantics qua mọi Windows release.

### 9.4. Xuất EVTX nguyên bản trước reset hoặc log rotation

Sau khi có sự cho phép, thư mục đã tồn tại và dung lượng phù hợp:

~~~powershell
# TẠO file evidence: chỉ ví dụ, không chạy nếu chưa có quyền/lưu trữ an toàn
wevtutil epl System 'C:\SecureEvidence\System-before.evtx'
wevtutil epl Application 'C:\SecureEvidence\Application-before.evtx'

# Chỉ khi tên channel đã được xác minh ở máy đích
wevtutil epl 'Microsoft-Windows-DNS-Client/Operational' 'C:\SecureEvidence\DNSClient-before.evtx'
~~~

`wevtutil epl` **xuất bản sao** log; không xóa log nguồn. Ngược lại `wevtutil cl` là **clear log**, không dùng trong bước bảo tồn bằng chứng. Nếu không thể xuất do quyền, ghi blocker và nhờ nhóm có quyền; không giảm audit security để né hạn chế.

### 9.5. Chính sách log, dữ liệu thiếu và Security/WFP

Một số log firewall/WFP drop chỉ có khi audit policy tương ứng bật; trên máy khác không thấy event 5152/5157 là bình thường. Không bật logging mức cao trên toàn máy để “thử một lần” khi chưa đánh giá CPU/disk/privacy. Khi WFP/EDR/Defender for Endpoint chặn, có thể cần **centralized security logs** từ đội vận hành, không nhất thiết có local event đại diện.

## 10. Ghép timeline: event log và packet/app event theo cùng câu chuyện

Ví dụ dữ liệu giả định:

~~~text
09:58:22+07:00  WLAN event: device roamed AP A -> AP B
09:58:23+07:00  DHCP Client: renewal attempt / no expected reply
09:58:24+07:00  ipconfig snapshot: IPv4 169.254.x.x, no gateway
09:58:26+07:00  App error: connect to api.example.test:443 fails
09:59:03+07:00  WLAN re-association successful
09:59:05+07:00  DHCP new lease and gateway assigned
09:59:06+07:00  HTTPS success on same URL
~~~

Nếu log/counters thực ủng hộ chuỗi này, giả thuyết **Wi-Fi association/roam + DHCP state** mạnh hơn “Winsock hỏng”. Nhưng vẫn phải kiểm adapter đúng, server-side metrics và timestamps; sequence trên log **chưa tự chứng minh nhân-quả**.

### 10.1. Timeline nên có các cột nào?

| Time (offset-aware) | Source | Observation | Flow/adapter | Giả thuyết được hỗ trợ | Độ tin cậy |
| --- | --- | --- | --- | --- | --- |
| 09:58:22+07 | WLAN channel | AP transition | ifIndex 19, BSSID đã che | Link thay đổi trước timeout | Có event |
| 09:58:24+07 | ipconfig snapshot | APIPA, thiếu gateway | ifIndex 19 | DHCP/path lỗi | Snapshot một lần |
| 09:58:26+07 | App trace | Connect timeout | destination IP:443 | Người dùng chịu ảnh hưởng | Có request ID |
| 09:59:05+07 | DHCP event | Lease mới | ifIndex 19 | Cấu hình phục hồi | Có event |
| 09:59:06+07 | HTTPS test | HTTP 200 | same origin/path | Phục hồi tạm thời | Một request, chưa đủ SLA |

**Mốc giờ giống nhau chưa có nghĩa cùng sự kiện**. Kiểm clock synchronization, Windows time corrections, độ trễ ghi log, event provider và request IDs. Với VM hay VPN gateway, time-zone/clock có thể lệch.

### 10.2. Đặt H1/H2 có thể bác bỏ

Ví dụ:

- **H1:** Wi-Fi roaming làm mất L2/DHCP lease → không có default route. Dự đoán: link/DHCP events đi trước lỗi, adapter state/route biến mất và sau association phục hồi.
- **H2:** DNS negative cache sai gây NXDOMAIN → TCP không được thử. Dự đoán: adapter/gateway vẫn ổn, DNS Client cache/error cùng hostname, route/TCP tới IP cố định vẫn có thể hoạt động.

Nếu bắt đúng thời điểm có **no default route**, H1 mạnh lên và H2 không giải thích toàn bộ. Nếu adapter route ổn, DNS fail rõ ràng trước mọi TCP SYN thì H2 cần điều tra. Không flush DNS hoặc disable adapter **trước khi có các dấu hiệu phân biệt ấy**.

## 11. Firewall, WFP, IPsec và endpoint security: thu trước khi reset policy

### 11.1. Snapshot firewall profile và kết nối thực

~~~powershell
# Chỉ đọc profile trạng thái
Get-NetFirewallProfile |
  Select-Object Name, Enabled, DefaultInboundAction, DefaultOutboundAction, LogAllowed, LogBlocked

# Giới hạn quan sát rule set bằng scope; ví dụ liệt kê policy đang hiệu lực
Get-NetFirewallRule -PolicyStore ActiveStore |
  Select-Object -First 40 DisplayName, Enabled, Direction, Action, Profile, PolicyStoreSourceType
~~~

Dữ liệu rule có thể nhiều và phức tạp: **port/address/application filters có thể nằm ở filter objects khác**, rule name không đủ để kết luận gói cụ thể bị chặn. `Get-NetFirewallRule -PolicyStore ActiveStore` cho thông tin rules ở policy store đang hiệu lực khi cmdlet hỗ trợ, nhưng có thể còn WFP callouts/EDR/VPN drivers, IPsec và firewall ngoài máy.

Không chạy `netsh advfirewall reset` hoặc tắt Windows Defender Firewall để test tùy tiện: đó là thay đổi bảo mật rộng, có thể che chính sách GPO/MDM và tạo rủi ro không đáng có.

### 11.2. Windows Filtering Platform và các nguồn event khác

Windows Filtering Platform (WFP) được nhiều thành phần firewall/security dùng. Tùy audit policy và channel, có thể có sự kiện block; khi không có event không thể khẳng định không bị WFP drop. Với môi trường có EDR/VPN DLP, xem **central agent logs/management portal** theo quyền; đừng tự gỡ agent hay tắt driver.

### 11.3. Cần đúng chiều và network compartment

Trong VPN, Hyper-V và container/WSL, một packet có thể bị xử lý bởi adapter ảo/physical, NAT, policy tại host, VPN tunnel hoặc appliance bên ngoài. Snapshot firewall host không cho thấy **toàn bộ đường end-to-end**; chọn capture points và source/destination translation theo flow thật.

## 12. Khi nào cần ETW hoặc packet trace, và cách bảo quản

### 12.1. Snapshot không thể trả lời mọi câu hỏi

Một `Get-NetTCPConnection` lúc 10:01 có thể không thấy SYN-SENT xảy ra 200 ms lúc 10:00. Nếu cần biết có DNS query đi ra, SYN retransmission, TLS handshake reset hay firewall drop trong một cửa sổ ngắn, **trace có thể hữu ích**. Nhưng ETW/packet trace chỉ thấy event sau khi start và phụ thuộc provider, snaplen, drop counters và hook placement.

### 12.2. Kiểm capabilities và phạm vi trước

~~~powershell
# Chỉ xem hỗ trợ, không bật trace
netsh trace show scenarios
pktmon help
~~~

`netsh trace` là công cụ ETW/network diagnostics của Windows; `pktmon` là Packet Monitor tích hợp trên nhiều Windows releases, với cú pháp/tính năng thay theo phiên bản. Ngoài ra Wireshark/Npcap có thể được tổ chức cấp phép cài sẵn. **Không cài driver packet capture mới, bật promiscuous mode hoặc thu toàn bộ traffic trong production nếu chưa có approval**.

### 12.3. Ví dụ trace ETW có giới hạn, khi được phê duyệt

~~~powershell
# THAY ĐỔI TRẠNG THÁI TRACE, TẠO FILE; chỉ chạy bởi admin được phép.
# Thư mục C:\SecureEvidence phải tồn tại, đã được kiểm quyền/dung lượng.
netsh trace start scenario=InternetClient capture=yes report=no tracefile='C:\SecureEvidence\client-net.etl' maxsize=256

# Tái hiện MỘT lần lỗi cụ thể đã được phép, ghi đồng hồ/request ID

# Dừng trace để hoàn tất file và tránh chạy kéo dài
netsh trace stop
~~~

Các options/phạm vi chính xác phụ thuộc Windows release và scenario; kiểm `netsh trace start help` trên máy thật. `capture=yes` có thể làm tăng chi phí và thu dữ liệu nhạy cảm, file ETL có thể lớn; phải **ước lượng disk, CPU, retention, phạm vi và dừng trace**. Một trace “InternetClient” chưa bảo đảm có mọi WFP/driver events hoặc mọi packets của VM/VPN; ghi giới hạn.

**Không chạy lại start nhiều lần nếu một trace đang active.** Lưu trạng thái tracing và giờ start/stop vào incident log; nếu mất điện/reboot, trace có thể thiếu phần kết.

### 12.4. PktMon, Npcap và Wireshark

`pktmon` có thể nhìn packet/flow/drop metadata tại một số networking components theo Windows build. Trước khi thực hiện, đọc `pktmon help` hoặc lệnh help theo bản đang cài, chọn filter và capture duration hữu hạn. Npcap/Wireshark có thể thấy các adapters khác nhau, nhưng:

- Một flow qua VPN/Hyper-V/WSL có **inner packet** trên virtual adapter và **outer/NAT packet** trên physical adapter; không đếm đôi thành hai HTTP requests.
- NIC checksum/segmentation offload làm checksum/packet size trong host capture khác wire-side.
- TLS mã hóa payload; packet capture không tự giải mã credentials, HTTP/2 frames, QUIC requests.
- SPAN/mirror/sampling và local capture drops có thể làm packet vắng mặt.
- Trace ở client không tự chứng minh server nhận packet; cần server-side evidence hoặc thiết bị trung gian.

### 12.5. Thu gói đúng giả thuyết và dừng khi đủ

| Giả thuyết | Đo ở đâu | Dấu hiệu cần xem | Chú ý |
| --- | --- | --- | --- |
| DNS query không có reply | Windows DNS client/adapter + DNS server | Query, response, retry, resolver policy | DoH/DoT không dùng UDP/53 |
| TCP SYN mất | Physical/VPN adapter và server ingress | SYN, SYN-ACK, RST, retransmit | NAT/route làm tuple đổi |
| TLS handshake fail | Client + proxy/server logs | ClientHello/SNI khi thấy được, alert, handshake end | Payload encrypted, privacy |
| HTTP 504 | Client + reverse proxy/backend | Request ID, upstream connect/timeout | HTTP 504 là gateway response |
| VPN reconnect drops | VPN adapter, physical adapter, agent logs | Tunnel events, outer/inner flows | Outer encrypted khác inner |
| Wi-Fi link drops | WLAN events, AP/controller stats, capture nếu được phép | Roam, disconnect, retransmissions, radio noise | IP-level trace có thể không thấy Wi-Fi L2 retries |

**Một packet vắng trong trace không tự chứng minh firewall drop** nếu capture point sai, filter không match, có packet loss trong bộ thu, hoặc flow đi qua interface khác.


## 13. Các mức “reset mạng” khác nhau ra sao, và khi nào được cân nhắc?

### 13.1. Trình tự ưu tiên: thay đổi hẹp nhất có thể

Không có một lệnh “reset network” chung cho mọi nguyên nhân. Những hành động sau có **phạm vi khác nhau**:

| Hành động | Tác động tương đối | Khi nào mới hợp lý | Điều phải giữ trước |
| --- | --- | --- | --- |
| Tái chạy **phép đo** (không reset) | Thấp; có thể tạo ít traffic | Cần xác minh DNS/TCP/HTTPS | Target, timestamp, response, actual IP |
| `ipconfig /flushdns` | Xóa Windows DNS Client resolver cache | Negative/stale Windows DNS cache đã được xác minh và có quyền | Cache entries, TTL, DNS/NRPT config, kết quả trước |
| DHCP `/release`, `/renew` | Gỡ/lấy lại dynamic IP lease theo interface | Có bằng chứng DHCP lease/gateway/DNS sai; có đường quản trị dự phòng | Full `ipconfig /all`, DHCP/WLAN events, route/profile |
| VPN reconnect | Ngắt/tạo lại tunnel, route/split DNS | Agent/tunnel failure đã phân biệt với DNS app hoặc backend | VPN status, logs, adapter/routes, reauthentication plan |
| Disable/Enable NIC | Restart link/driver state, rơi sockets | NIC/driver stuck được xác minh; có quyền và local/alternate access | Link/driver/WLAN events, counters, IP/route, traffic trace |
| `netsh winsock reset` | Đặt lại Winsock catalog | Có cơ sở về Winsock provider/catalog corruption | Provider state, app/VPN/security agent details, config backup |
| `netsh int ip reset` | Reset một phần IP stack/config | Hỏng cấu hình TCP/IP cụ thể; có backup/rollback | IP/routes/interfaces/policy/driver details |
| Windows Network Reset | Can thiệp rộng network adapters/components | Các bước hẹp thất bại, approval rõ ràng | Toàn bộ snapshot, VPN/virtual switch plan, access recovery |
| Reinstall NIC/VPN driver | Thay thành phần kernel/driver | Driver failure chứng minh bằng event/vendor logs | Driver version, device ID, installer/rollback package |

Bảng **không phải đề xuất chạy đồng loạt từ trên xuống**. Nếu điều tra cho thấy backend HTTP 503 hoặc certificate expired, **không hành động reset client nào là hợp lý**. Nếu có dấu hiệu sự cố security, báo đội bảo mật trước mọi thao tác phá volatile evidence.

### 13.2. Vì sao flush DNS không phải phép thử duy nhất cho mọi lỗi DNS?

`ipconfig /flushdns` chỉ làm mất **Windows DNS Client cache**, không tự sửa DNS server, router, VPN split-DNS policy, NRPT, TLS certificate, browser DoH cache hay server-side DNS. Có thể làm một negative cache entry biến mất, nhưng nếu vấn đề là nameserver unreachable, lỗi sẽ tái diễn.

Trước khi cân nhắc, cần ghi record/name/type/TTL, query result qua resolver thật, DNS servers per interface và VPN status. Sau đó muốn kiểm hiệu quả phải **đo lại cùng FQDN, IP family, interface/VPN context**, không chỉ thấy browser mở lại trang.

### 13.3. DHCP renew có thể cắt mất đường hỗ trợ từ xa

Nếu kết nối support đang qua chính NIC có lỗi, `ipconfig /release` có thể làm mất IP ngay và cắt phiên làm việc. Trước khi thao tác phải biết người dùng có thể đăng nhập local, VPN có thể reconnect, DHCP server reachable, có alternative management path và có ai được phép thao tác. Lưu gateway, lease time, DNS option, route table và các DHCP event trước.

### 13.4. Winsock/IP reset không sửa lỗi HTTP hay certificate

`netsh winsock reset` và `netsh int ip reset` là các thao tác hệ thống **có tác động**, thường cần elevated privileges và có thể cần reboot để hoàn tất. Chúng không tự sửa proxy backend trả 502, TLS cert invalid, user authentication failure hay router upstream chặn SYN. Đối với endpoint do GPO/MDM/EDR/VPN quản lý, reset có thể bị policy đưa về trạng thái khác hoặc yêu cầu agent repair; cần change owner/phê duyệt.

Không chạy các lệnh trên như bước đầu của checklist hỗ trợ chỉ vì “mạng có vẻ chập chờn”.

### 13.5. Network Reset là phương án can thiệp rộng, không phải công cụ phân tích

Tính năng Windows Network Reset có thể reinstall/đặt lại adapters và cấu hình network-related. Với laptop doanh nghiệp, có thể tác động vào Wi-Fi profiles, VPN, 802.1X, ảo hóa/Hyper-V, corporate security stack và khả năng kết nối remote. Trước khi dùng phải có **backup/config inventory, quyền admin, phương án khôi phục network profile, địa chỉ quản trị thay thế, và chấp thuận downtime**. Không giả định reset xong là mọi VPN/proxy/driver tự phục hồi.

## 14. Đo lại trước/sau: phân biệt tương quan với quan hệ nhân quả

### 14.1. Cùng phép thử, cùng điều kiện

Một ca “reset xong hết lỗi” chỉ có ý nghĩa khi:

- Trước/sau đều thử **cùng hostname hoặc IP, cùng protocol/port, cùng IP family**, hoặc đã ghi rõ điểm khác.
- Có **source adapter/VPN/proxy state** tương đương và time window được ghi.
- Ghi số lần thành công, timeouts, DNS result, TCP connect, TLS/HTTP response và latency distribution.
- Biết có **server/network changes độc lập** cùng thời điểm (DHCP server phục hồi, AP roam, incident resolved).
- Không dùng một `ping` nhỏ để xác nhận ứng dụng HTTP/gRPC tải lớn hoặc qua proxy đã khỏe.

### 14.2. Bảng kết quả giả định

| Hạng mục | Trước thay đổi | Sau thay đổi | Điều có thể nói |
| --- | --- | --- | --- |
| Client IP | APIPA 169.254.42.11 | DHCP 10.40.7.123 | Lease đã thay |
| Default gateway | Trống | 10.40.7.1 | Route xuất hiện |
| DNS server | Không có | 10.40.0.53 | DHCP/DNS config thay |
| DNS A/AAAA | Error | A record nội bộ | Resolution hoạt động tại thời điểm sau |
| HTTPS request | Connect timeout | HTTP 200 | Dịch vụ hiện thành công |
| WLAN/driver event | Disconnect trước lỗi | Stable sau reconnect | Hỗ trợ giả thuyết link/DHCP, chưa chứng minh root cause |
| Server-side logs | Không thu | HTTP 200 | Thiếu bằng chứng server thời điểm trước |

Các kết quả **không tự chứng minh** rằng reset Winsock là biện pháp đúng. Nếu DHCP nhận lease đúng ngay sau khi AP/controller phục hồi, thay đổi xảy ra đồng thời. Cần nhìn timestamp và phép đo bổ sung.

### 14.3. “Một thay đổi một lần” cần được hiểu thực tế

Trong production, restart adapter cũng khiến DHCP renew, route recomputation, VPN reconnect và DNS refresh. Dù bạn chỉ bấm một nút, **nhiều biến đổi bên trong xảy ra cùng lúc**. Phải ghi các state changes đi kèm, không tuyên bố có thử nghiệm hoàn toàn cô lập chỉ vì một action.

### 14.4. Cách so delta counters thay vì tổng tích lũy

Giả sử adapter counter trước 10:00 có `ReceivedDiscardedPackets=120` và 10:05 có `150`, số discard trong 5 phút là \(150-120=30\) theo cùng driver/interface. Nếu adapter bị reset/restarted trong thời gian đó, counters có thể reset hoặc đổi semantics, **không trừ xuyên reset** như bộ đếm đơn điệu.

Với ping/TCP/application, dùng số probes/thời lượng và không bỏ timeout. Để đánh giá p95/p99, phải có đủ sample count; 3 probe thành công sau reset không bảo đảm ổn định cả ngày.

## 15. Ma trận phân biệt sự cố mà không reset trước

| Triệu chứng | Đo bổ sung cần ưu tiên | Điều không nên sửa ngay |
| --- | --- | --- |
| Windows `169.254.x.x`, thiếu gateway | DHCP/WLAN/System events, link/VLAN, adapter snapshot | Winsock/certificate |
| IPv4 đủ IP nhưng DNS NXDOMAIN private name | VPN split DNS, DNS/NRPT/cache, A/AAAA, resolver | Default route/adapter |
| `Resolve-DnsName` OK, browser error | Browser DoH/cache, PAC/proxy, TLS, session | Windows DNS cache theo mặc định |
| VPN connected, chỉ private API fail | Actual route, VPN policy/agent log, proxy/SNI | Wi-Fi NIC reset |
| DNS + TCP connect OK, TLS cert fail | System clock, SNI, trust chain, TLS intercept | IP reset |
| TCP connects, HTTP 502 | Edge proxy/upstream logs, request ID, backend | Release/renew DHCP |
| Wi-Fi drops lúc roam | WLAN AutoConfig history, AP metrics, DHCP/link change | Xóa WLAN profiles |
| Một process fail, app khác OK | OwningProcess, proxy environment, service identity, ACL | Network Reset toàn máy |
| IPv6 fail, IPv4 OK | AAAA, IPv6 route/RA/ND/PMTU/firewall | Tắt toàn bộ IPv6 tùy tiện |
| Không thấy WFP event | Audit policy, agent logs, firewall counters, capture | Tắt firewall để thử |
| Remote session mất sau renew | DHCP/route/VPN change, recovery contact | Tiếp tục reset từ xa |
| Sau reboot tạm khỏi nhưng tái diễn | Pre-reboot evidence, driver/lease/policy timeline | Lặp reset mỗi ngày |

## 16. Tám ca điều tra thực tế, mỗi ca có phép đo đối chứng

### Ca A — Windows APIPA sau chuyển phòng họp

**Triệu chứng:** sau đổi Wi-Fi AP, người dùng không mở được intranet; `ipconfig /all` có `169.254.42.11/16` và gateway trống.

**Bằng chứng nên thu trước renew:** Wi-Fi BSSID/association, DHCP Client events cùng thời điểm, adapter InterfaceIndex, link speed/counters, SSID/VLAN mapping ở controller nếu có quyền. `route print -4` chưa có default gateway phù hợp.

**Giả thuyết:** AP/VLAN/DHCP relay, DHCP server reachability hoặc client adapter renewal failed. Phép thử: so DHCP discover/offer timeline tại client/AP/server, đối chứng một máy cùng VLAN, kiểm link ổn định. **Không** dùng Winsock reset như bước đầu. Nếu phải renew để khôi phục, lưu evidence tối thiểu và ghi chính xác mốc renew.

### Ca B — VPN split DNS sai, flush DNS chỉ che triệu chứng

**Triệu chứng:** FQDN private resolve được khi VPN vừa lên, sau reconnect ứng dụng báo NXDOMAIN, trong khi Internet bình thường.

**Bằng chứng:** `Get-DnsClientServerAddress` khác giữa Wi-Fi/VPN, `Get-DnsClientNrptPolicy`, cache entry âm/dương và TTL; VPN client log có thay đổi tunnel state, DNS query server khác trước/sau.

**Giả thuyết:** split-DNS/NRPT hoặc application resolver cache không theo trạng thái VPN. Phép thử: query qua server corporate được phép, so actual application DNS path/remote IP và VPN routes. Flush cache có thể là **thao tác khôi phục hẹp được duyệt** sau khi snapshot, không phải bằng chứng NRPT đã đúng.

### Ca C — Proxy/PAC lỗi, direct curl thành công

**Triệu chứng:** browser/ứng dụng công ty timeout tới HTTPS, còn `Test-NetConnection target:443` và một `curl.exe` direct test thành công.

**Bằng chứng:** user proxy PAC URL, WinHTTP proxy state, application proxy logs/connection target, PAC decision và backend/request ID. TCP sessions của browser tới **proxy IP**, không phải origin.

**Giả thuyết:** proxy selection, PAC script, proxy pool, auth hoặc DNS ở proxy. Phép thử: đối chứng bằng client dùng **cùng proxy context** khi được phép, không chỉ direct path. **Không** xóa proxy config/GPO hoặc reset Winsock để “sửa” một proxy upstream lỗi.

### Ca D — HTTP 504 nhưng network path client tốt

**Triệu chứng:** application trả 504 sau khoảng 30 giây; ping/TCP tới front proxy ổn định.

**Bằng chứng:** `curl.exe` có time_connect nhỏ, time_starttransfer lớn; reverse proxy log ghi upstream timeout cho request ID, backend trace có queue hoặc DB timeout. Client TCP thành công.

**Giả thuyết:** backend/proxy upstream bottleneck, không phải client Winsock. Phép thử: đối chiếu proxy upstream connect/TTFB và backend timings cùng request ID, check packet loss nếu có dấu hiệu TCP retry. **Không** reset client networking chỉ vì mã 504 xuất hiện.

### Ca E — Wi-Fi driver roam rồi DHCP renew làm gián đoạn app

**Triệu chứng:** sau khi chuyển tầng, app gRPC có deadline exceeded, Wi-Fi disconnect khoảng vài giây.

**Bằng chứng:** WLAN AutoConfig logs có roam/reassociate, DHCP Client events sát thời điểm, NIC driver/System events và app timestamps trùng cửa sổ; RTT khi Wi-Fi ổn bình thường.

**Giả thuyết:** L2 association/roaming/802.1X hoặc power-saving/driver trước DNS/TCP. Phép thử: AP/controller telemetry, Wi-Fi signal/counters và so với Ethernet trong cùng điều kiện. Nếu phải restart adapter, cần approval và ghi downtime; không xóa Wi-Fi profile trước khi thu logs.

### Ca F — IPv6 thất bại nhưng IPv4 hoạt động

**Triệu chứng:** app thỉnh thoảng timeout tới dual-stack FQDN. `Resolve-DnsName` trả A và AAAA, `ping -4` thành công nhưng `Test-NetConnection` khi dùng IPv6/actual socket không thành công.

**Bằng chứng:** `route print -6`, interface IPv6 addresses, ND/RA state, DNS A/AAAA result, app remote peer; IPv6 PMTU/firewall có thể khác. Snapshot default routes còn là chứng cứ cho Happy Eyeballs/IPv4 fallback tùy app.

**Giả thuyết:** IPv6 path/RA/DNS selection/PMTU hoặc policy, không phải toàn bộ stack hỏng. Phép thử: tách IPv4/IPv6 kết nối đúng service/port; không tắt IPv6 toàn máy như workaround trước khi hiểu ràng buộc.

### Ca G — Máy ảo/WSL2 mất mạng, Windows host vẫn thông

**Triệu chứng:** Windows host truy cập Internet thành công; app trong WSL2/VM báo DNS/TCP timeout sau đổi VPN.

**Bằng chứng:** Windows `vEthernet`/HNS/Hyper-V adapter state và routes, guest IP/resolv.conf/route, VPN adapter/agent logs, NAT mapping, packets tại guest và host. Host TCP sessions không đại diện guest.

**Giả thuyết:** guest-specific DNS, virtual switch/NAT, VPN split tunneling hoặc host firewall cho guest path. Phép thử đúng ngữ cảnh guest và biên host virtual adapter. **Không** thực hiện Windows Network Reset, vì có thể phá toàn bộ ảo hóa mà chưa xác định lỗi.

### Ca H — Bằng chứng WFP/EDR chặn connection bị che bởi reboot

**Triệu chứng:** chỉ một endpoint agent không kết nối được tới TCP/443 sau policy update; ping và DNS vẫn tốt.

**Bằng chứng cần giữ:** security agent version/policy timestamp, Windows Firewall profile/active rules, WFP/security event nếu audit bật, TCP SYN/RST trace, EDR portal logs. Một máy nhóm control cùng subnet/OS vẫn kết nối.

**Giả thuyết:** endpoint policy/agent callout block hoặc proxy mTLS policy, không mặc định Internet mất. Phép thử đối chứng qua chính sách được đội security quản lý, không tự tắt Defender/EDR hoặc xóa logs. Nếu security incident đang được điều tra, **đội bảo mật quyết định** thứ tự thu và remediation.


## 17. Mười bài tập thực hành có hướng giải

### Bài 1 — Lập bộ bằng chứng trước DHCP renew

Ticket: laptop Wi-Fi lúc 10:04 có `169.254.25.8/16`, không có gateway, nhân viên đề nghị `ipconfig /release` và `/renew`.

**Yêu cầu:** liệt kê ít nhất tám nguồn thông tin phải xem/lưu trước.

**Hướng giải:**

1. Thời điểm local/UTC, timezone và ticket symptoms.
2. `ipconfig /all`; interface index/alias, DHCP lease/config hiện tại.
3. `Get-NetIPConfiguration -Detailed`, `Get-NetIPAddress` và `Get-NetIPInterface`.
4. `Get-NetRoute`/`route print -4`: có default gateway hay không.
5. `Get-DnsClientServerAddress` và DNS cache khi có liên quan.
6. `netsh wlan show interfaces`: association, BSSID/channel/signal.
7. DHCP Client/WLAN AutoConfig/System event channels trong cửa sổ lỗi.
8. NIC driver version, interface counters và link state.
9. Đối chứng một máy cùng Wi-Fi/VLAN và DHCP server/relay log nếu có quyền.
10. Phương án local access/remote support fallback trước renew.

**Không kết luận DHCP server chết** chỉ từ APIPA: có thể Wi-Fi/VLAN/relay/client driver/authorization.

### Bài 2 — “Flush DNS đã sửa lỗi” có chứng minh nguyên nhân?

Dữ liệu:

~~~text
09:00 VPN connected, api.example.test -> 10.40.9.20
09:10 VPN disconnected
09:11 App reports NXDOMAIN
09:12 ipconfig /flushdns executed
09:13 VPN reconnect
09:14 App resolves private IP again and succeeds
~~~

**Câu hỏi:** Có thể tuyên bố “Windows cache là root cause” không?

**Hướng giải:** **không**. Flush và VPN reconnect diễn ra liền nhau; không có kết quả cache/server/NRPT/actual DNS query path trước flush. Phải thu VPN status, resolver policy, DNS cache/TTL và app resolver logs **trước lần tái hiện tiếp theo**. Sự thành công sau hai thay đổi cùng lúc chỉ là tương quan, không tách được H1 cache stale khỏi H2 VPN split DNS hồi phục.

### Bài 3 — DNS thành công nhưng HTTPS chưa chắc thành công

~~~text
Resolve-DnsName A api.example.test -> 203.0.113.30
Test-NetConnection api.example.test:443 -> TcpTestSucceeded=True
curl.exe -> certificate verify failed
~~~

**Câu hỏi:** tầng lỗi còn nằm đâu? Có nên reset TCP/IP?

**Đáp án:** DNS resolution và TCP connection trong **ngữ cảnh phép thử** thành công, nhưng TLS trust/SNI/chain/system time/proxy intercept hoặc mTLS có thể lỗi. Kiểm TLS error nguyên văn, certificate chain, Windows clock và proxy/TLS endpoint. **Không** reset IP stack hoặc chạy `curl -k` như biện pháp sửa production.

### Bài 4 — Route cạnh tranh sau khi bật VPN

~~~text
Client app destination: 10.40.9.20:443
Default route via Wi-Fi 192.0.2.1
Specific route 10.40.0.0/16 via VPN interface 42
VPN status: connected
~~~

**Hỏi:** mặc định route Wi-Fi có nghĩa app sẽ dùng Wi-Fi không?

**Đáp án:** **không**; route `10.40.0.0/16` là **longest prefix match** so với `0.0.0.0/0`, nên được ưu tiên cho đích này khi route hợp lệ, còn cần xét metrics, policies và actual source/process path. Kiểm `Get-NetRoute`, InterfaceIndex, IP family, app proxy và VPN tunnel state; không tắt Wi-Fi để đoán.

### Bài 5 — Nhận diện tác động của Event Viewer retention

Ticket báo lỗi lúc 09:00; kỹ thuật viên lúc 15:00 đọc `Get-WinEvent -MaxEvents 30` cho System và không thấy DHCP errors.

**Hỏi:** có thể kết luận DHCP không lỗi không?

**Đáp án:** **không**. 30 events mới nhất có thể chỉ bao phủ 14:59–15:00; channel DHCP có thể riêng, disabled hoặc retention đã xoay vòng. Phải thu đúng provider/channel và time window, kiểm `IsEnabled`/record count, đối chiếu DHCP server và WLAN logs; nếu dữ liệu đã không còn, ghi thiếu bằng chứng, không bịa rằng không có event.

### Bài 6 — Đặt trace hữu hạn an toàn

Một VPN client kết nối nội bộ lúc được lúc không. Nhóm yêu cầu capture để xem SYN và DNS. Người thực hành có quyền thu trên máy thử đã được phê duyệt.

**Yêu cầu:** nêu tối thiểu tám bước.

**Hướng giải:**

1. Định nghĩa DNS name/IP/port, time window, payload và quyền thu.
2. Kiểm disk quota, CPU, file retention, mức dữ liệu nhạy cảm.
3. Lưu snapshot IP/routes/DNS/cache/VPN/proxy trước.
4. Khám phá ETW scenario hoặc pktmon version, chọn điểm capture thích hợp.
5. Ghi giờ start và request/test identifier, **không bắt cả ngày**.
6. Tái hiện một request đã được phép.
7. Dừng trace và xác nhận file hoàn chỉnh, không còn trace session chạy.
8. Lưu EVTX/app/VPN logs cùng thời điểm và flow.
9. Kiểm missing packets/capture drops, NAT/outer tunnel representation.
10. Bảo quản bản gốc, hash sau export và chỉ chia sẻ bản đã che dữ liệu.

Không công bố TLS tokens, VPN credentials hoặc payload không cần thiết.

### Bài 7 — TCP Established nhưng HTTP 504

~~~text
Test-NetConnection TCP/443: success
curl time_connect=0.025 s
curl time_starttransfer=30.040 s
HTTP status=504
Proxy log: upstream request timed out after 30 s
~~~

**Hỏi:** lỗi nằm ở đâu? Chọn bước tiếp theo.

**Đáp án:** client→proxy TCP hoạt động; 504 là **proxy/gateway response**, chưa xác định backend nào gây timeout. Ưu tiên request ID, proxy upstream connect/TLS/TTFB, backend logs, pool/queue và packet loss giữa proxy→backend nếu có dấu hiệu. Reset Winsock client không có bằng chứng hỗ trợ.

### Bài 8 — Chứng minh cải thiện sau thay đổi mà không nhầm counters

~~~text
10:00 ReceivedDiscardedPackets=120
10:10 ReceivedDiscardedPackets=150
10:11 Adapter disabled and enabled
10:12 ReceivedDiscardedPackets=0
10:20 ReceivedDiscardedPackets=4
~~~

**Hỏi:** có được báo “trước reset 30 drops, sau reset giảm còn 4” không?

**Hướng giải:** trước reset có delta \(150-120=30\) trên 10 phút nếu counter đáng tin; sau reset có 4 trong 8 phút, nhưng **không cùng duration, traffic load hay counter lifecycle**. Cần chuẩn hóa rate/packet count/tải và kiểm counter semantics. Không lấy \(4-150=-146\) là “âm drops”. Đo app success/timeouts cùng time windows.

### Bài 9 — Lựa chọn thứ tự các phép kiểm khi không có quyền admin

Nhân viên support không có quyền `wevtutil epl` cho Security log, không thể bật netsh trace hoặc thay firewall. Browser fail, command `Test-NetConnection` thành công.

**Hướng giải:** vẫn thu được bằng chứng hợp lệ: timestamps, `ipconfig /all`, DNS cache/config nếu được phép, `Get-NetRoute`, `Test-NetConnection`, `curl.exe` với mã lỗi, user proxy/PAC đã che, Event Viewer channels được phép, application request ID. Ghi **quyền bị giới hạn**, gửi yêu cầu được phê duyệt cho đội quản trị/security để xuất/thu thêm; không giảm UAC, tắt EDR hoặc tự nâng quyền.

### Bài 10 — Incident response quyết định không reset ngay

Một laptop có network timeout, nhưng EDR báo kết nối lạ và security team đang phân tích; người dùng yêu cầu “reset network để khỏi chậm”.

**Đáp án:** ưu tiên quy trình **security incident** đã thiết lập. Việc reboot/reset/cài lại driver có thể phá volatile process/socket evidence và network traces. Người phụ trách phải điều phối với security/forensics, thu bằng chứng hợp lệ tối thiểu, đánh giá containment và quyền xử lý. Không tự quyết định tắt firewall/EDR hoặc xóa logs để đạt tốc độ truy cập.

## 18. Checklist điều tra trong 15 phút đầu khi còn quyền truy cập

Đây là một quy trình **tham khảo cho môi trường hỗ trợ doanh nghiệp**, không phải SLA buộc phải hoàn thành trong một khoảng thời gian nhất định.

### Pha 1 — Chốt triệu chứng và môi trường

Ghi mốc giờ, error message nguyên văn, URL/IP/port, app version, user scope, Wi-Fi/VPN/proxy, những thao tác đã làm, OS build và reboot gần nhất. Đặt hai giả thuyết cạnh tranh ngay từ đầu để không thu dữ liệu tràn lan.

### Pha 2 — Snapshot read-only

~~~powershell
[DateTimeOffset]::Now.ToString('o')
ipconfig /all
route print -4
route print -6
Get-NetAdapter -IncludeHidden | Select-Object Name, InterfaceIndex, Status, LinkSpeed
Get-DnsClientServerAddress
Get-DnsClientCache
netsh winhttp show proxy
~~~

Nếu cmdlet không có trên phiên bản OS hoặc thiếu quyền, ghi đúng lỗi lệnh và điều kiện giới hạn. **Không cài module/driver hoặc thay policy chỉ để làm lệnh chạy được.**

### Pha 3 — Tái hiện hẹp theo lớp

1. DNS: `Resolve-DnsName` cho A và AAAA, actual resolver path.
2. Route/adapter: `Get-NetRoute`, InterfaceIndex/metrics/VPN state.
3. TCP: `Test-NetConnection -Port` và `Get-NetTCPConnection` theo PID.
4. TLS/HTTP: `curl.exe` timings/status, SNI/cert/error message.
5. Event history: DHCP/WLAN/DNS/driver/System logs đúng cửa sổ.
6. Nếu không đủ: xin quyền ETW/packet capture hữu hạn.

### Pha 4 — Phân loại kết quả và trình bày phương án

~~~mermaid
flowchart TD
    A["Lưu symptom, clock, IP/adapter/DNS/route"] --> B{"Tên đích resolve được đúng context?"}
    B -->|Không| C["Resolver/NRPT/VPN/cache/DoH"]
    B -->|Có| D{"Có route và TCP connect?"}
    D -->|Không| E["Adapter/DHCP/route/VPN/ACL/SYN"]
    D -->|Có| F{"TLS/HTTP thành công?"}
    F -->|Không| G["SNI/CA/mTLS/proxy/backend"]
    F -->|Có| H["Đo loss/latency/load/retries của ứng dụng"]
    C --> I["Chọn phép thử phân biệt có bằng chứng"]
    E --> I
    G --> I
    H --> I
    I --> J["Thay đổi hẹp nhất có phê duyệt, đo lại"]
~~~

### Pha 5 — Chỉ thay đổi khi đủ điều kiện

Trước mỗi hành động, xác định người có quyền, scope, người bị ảnh hưởng, mức gián đoạn, cách rollback, đường truy cập thay thế, bằng chứng đã bảo quản và metric xác minh sau. Nếu chưa đủ, báo rõ **BLOCKER: thiếu quyền / log channel disabled / incident security / không có cơ hội tái hiện** thay vì tuyên bố “Windows hỏng network stack”.

## 19. Một mẫu snapshot PowerShell chỉ đọc để lưu evidence có kiểm soát

Đoạn dưới minh họa cách lập **gói evidence bằng những lệnh chỉ đọc** và ghi kết quả vào một thư mục bảo mật **đã được tạo và cấp quyền trước**. Bản thân việc xuất file là một thao tác ghi: chỉ dùng khi có quyền, thư mục đủ dung lượng và phù hợp chính sách. Không bao gồm thao tác reset.

~~~powershell
# THỰC THI CHỈ TRÊN MÁY ĐƯỢC PHÉP VÀ THƯ MỤC BẢO MẬT CÓ SẴN
$out = 'C:\SecureEvidence\INC-Example'
if (-not (Test-Path -LiteralPath $out -PathType Container)) {
    throw 'Evidence directory not prepared; ask authorized owner to create it.'
}

# Chụp thời gian/OS dưới dạng text
@(
    [DateTimeOffset]::Now.ToString('o')
    [DateTimeOffset]::UtcNow.ToString('o')
    (Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, LastBootUpTime | Out-String)
) | Out-File -LiteralPath (Join-Path $out 'clock-os.txt') -Encoding utf8

# Network configuration snapshots
ipconfig /all | Out-File -LiteralPath (Join-Path $out 'ipconfig-before.txt') -Encoding utf8
route print -4 | Out-File -LiteralPath (Join-Path $out 'route4-before.txt') -Encoding utf8
route print -6 | Out-File -LiteralPath (Join-Path $out 'route6-before.txt') -Encoding utf8

Get-NetAdapter -IncludeHidden |
    Select-Object Name, InterfaceDescription, InterfaceIndex, Status, LinkSpeed |
    Export-Csv -NoTypeInformation -Encoding UTF8 -LiteralPath (Join-Path $out 'adapters-before.csv')

Get-DnsClientServerAddress |
    Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, ServerAddresses |
    Export-Csv -NoTypeInformation -Encoding UTF8 -LiteralPath (Join-Path $out 'dns-servers-before.csv')

# Hạn chế phạm vi log gần đây; nếu thiếu quyền, ghi blocker thay vì bypass
$since = (Get-Date).AddHours(-2)
Get-WinEvent -FilterHashtable @{LogName='System';StartTime=$since} -MaxEvents 200 |
    Select-Object TimeCreated, ProviderName, Id, RecordId, LevelDisplayName, Message |
    Export-Csv -NoTypeInformation -Encoding UTF8 -LiteralPath (Join-Path $out 'system-events-before.csv')

# Kiểm checksum sau khi xuất, không tự gửi dữ liệu lên mạng ngoài
Get-ChildItem -LiteralPath $out -File |
    Get-FileHash -Algorithm SHA256 |
    Select-Object Path, Hash
~~~

**Giới hạn của mẫu script:** nếu có quá nhiều System events, `-MaxEvents 200` có thể bỏ sót cửa sổ cũ; trường ServerAddresses trong CSV có thể được PowerShell biểu diễn như một mảng không thuận tiện; process/session/permissions có thể không cho truy cập. Mẫu không thay thế **EVTX gốc**, không thu đủ DNS/VPN/HTTP/packet data cho mọi incident. Dùng output làm baseline và mở rộng **theo giả thuyết**, không coi script là chứng minh tất cả networking layers đã được kiểm.

Trong môi trường PowerShell quản trị từ xa, cần biết lệnh chạy **trên client thật hay máy admin**, quyền delegated và đường `C:\SecureEvidence` thuộc **máy nào**. Không lưu output vào public share hoặc user Desktop nếu có chính sách riêng tư.

## 20. Mẫu báo cáo bằng chứng trước/sau để bàn giao

~~~text
INCIDENT ID:
Người thu / quyền / thời điểm thu local+UTC:
Thiết bị, Windows edition/build, driver/VPN/security agent version:
Người dùng/ứng dụng bị ảnh hưởng, scope và mức độ:
Last-known-good, first-bad và thời điểm tái hiện:
URL/service, FQDN, actual A/AAAA, remote IP:port/protocol:
Wi-Fi/Ethernet/BSSID/SSID (đã che), InterfaceAlias/Index:
VPN/virtual adapter/Hyper-V/WSL context và route:
IPv4/IPv6 addresses, prefix, DHCP flags, lease/gateway/DNS:
Route table/metrics và actual source path:
DNS Client cache records, TTL/negative cache, NRPT/split DNS:
Proxy WinHTTP và app/user/PAC context (đã che secrets):
TCP OwningProcess, local/remote tuple, SYN/RST/retries:
TLS SNI/cert/ALPN/CA/mTLS, error message:
HTTP/gRPC status, curl DNS/connect/TLS/TTFB/total:
DHCP/WLAN/DNS/System/Security channels thực sự được bật:
Event IDs + ProviderName + Channel + RecordId + TimeCreated:
Lỗi/giới hạn quyền khi truy xuất Event Viewer:
ETW/pcap name, start/stop, scenario, snaplen, capture loss:
VPN/CNI/endpoint security/proxy logs và request/trace ID:
Time-sync quality/clock steps/time zone:
Observations H1 và phép thử bác bỏ:
Observations H2 và phép thử bác bỏ:
Dữ kiện còn thiếu, negative results và độ tin cậy:
Nguồn file gốc EVTX/ETL/pcap/text, SHA256, retention/access:
Bảng số liệu trước: success/loss/latency/actual endpoint:
Thay đổi đề xuất, approval, tác động, rollback:
Giờ thay đổi, người thực hiện và biến đổi phụ:
Bảng số liệu sau ở điều kiện tương đương:
Kết luận: đã xác minh nguyên nhân hay mới khôi phục tạm:
Hướng theo dõi nếu sự cố tái diễn / owner:
~~~

Ví dụ kết luận chặt chẽ:

> “Trước khi renew DHCP, interface Wi-Fi ifIndex 19 có địa chỉ APIPA, không có default route, WLAN AutoConfig báo mất association lúc 09:58:22 và DHCP Client không nhận lease đúng cửa sổ. Sau khi AP được khôi phục và renew có phê duyệt, client nhận địa chỉ/gateway, HTTPS thành công. **Chưa chứng minh lỗi nằm ở DHCP server**; cần đối chiếu AP/controller và DHCP relay logs.”

Mẫu trên hữu ích hơn câu “Đã reset mạng, lỗi hết” vì **giữ được nguyên nhân nghi vấn, bằng chứng, thời điểm, giới hạn và trách nhiệm follow-up**.

## 21. Hai mươi ngộ nhận thường làm mất bằng chứng

| Khẳng định vội | Sửa cách hiểu |
| --- | --- |
| “Reset xong hết nghĩa Winsock hỏng.” | Reset thay nhiều biến, chỉ chứng minh triệu chứng thay |
| “Không có Event Viewer record nghĩa không có lỗi.” | Channel/audit/retention/permissions có thể thiếu |
| “Event ID 1001 luôn là cùng lỗi mạng.” | Phải đi cùng ProviderName, Channel và OS build |
| “Bật trace sau khi lỗi hết sẽ thấy packet trước đó.” | Trace chỉ ghi sau khi bắt đầu, trừ khi có telemetry từ trước |
| “Flush DNS cache là phép thử không tác động.” | Nó xóa dữ liệu chẩn đoán, đổi resolver behavior |
| “DHCP renew luôn an toàn qua remote session.” | Có thể mất IP và cắt đường quản trị |
| “Adapter Up nghĩa Internet tốt.” | Link state chưa chứng minh route/DNS/TCP/TLS |
| “Ping gateway tốt thì backend phải tốt.” | Khác đích, đường, giao thức và policy |
| “Traceroute hop trung gian mất 50% nghĩa packet mất end-to-end.” | Router ICMP có thể rate-limit/deprioritize |
| “Resolve-DnsName OK nghĩa browser DNS giống hệt.” | Browser DoH/cache/proxy có thể khác |
| “NXDOMAIN từ DNS public chứng minh private name sai.” | Split DNS/NRPT có resolver view khác |
| “Get-VpnConnection trống nghĩa không dùng VPN.” | Third-party VPN có tool/agent riêng |
| “WinHTTP Direct nghĩa tất cả app không proxy.” | Per-user PAC, environment và embedded proxy khác |
| “TCP/443 connected là HTTP healthy.” | TLS, HTTP, auth, upstream/backend còn có thể lỗi |
| “HTTP 504 nghĩa laptop mất mạng.” | Gateway có thể timeout tới upstream |
| “Wi-Fi đổi BSSID là root cause chắc chắn.” | Có thể roam bình thường, phải đối chiếu DHCP/app/time |
| “Một NIC counter drop lớn chứng minh đang mất gói.” | Cần delta cùng adapter/cửa sổ và hiểu driver |
| “Pktmon/Wireshark không thấy SYN nghĩa firewall chặn.” | Sai interface/filter, tunnel, capture drop có thể che |
| “Tắt firewall/EDR để thử là ít rủi ro.” | Thay security controls và có thể phá evidence |
| “Network Reset không ảnh hưởng VPN/Hyper-V.” | Có thể làm mất adapter/config, cần recovery plan |

## 22. Checklist cuối trước mọi thao tác reset

- Đã ghi **mốc local+UTC**, triệu chứng nguyên văn, last-known-good và hành động đã thử chưa?
- Đã xác định **scope** một process/máy/VLAN/site hay nhiều users, và kiểm cả IP family IPv4/IPv6 chưa?
- Đã thu **interface identity, IP, DHCP, DNS/cache/NRPT, routes/metrics, socket PID và proxy/VPN state** chưa?
- Đã xem **WLAN/DHCP/DNS/System/Application event channels thực sự có**, cùng time window và provider, không tự suy chỉ từ Event IDs chưa?
- Đã ghép **request ID, TCP result, TLS handshake/HTTP status** để biết lỗi nằm ở tầng nào chưa?
- Có **clock/timezone/trace coverage** đủ đối chiếu event log giữa client, VPN, proxy và server không?
- Có cần **packet/ETW trace lúc lỗi tái hiện** không, và có quyền/dung lượng/retention để thu an toàn không?
- Đã ghi **negative evidence** và giới hạn “không có log”/“capture drop”/“thiếu quyền” chưa?
- Đã giữ bản gốc EVTX/ETL/pcap/text, đặt quyền và tính checksum khi cần chưa?
- Có đang ở **security incident** cần chuyển cho đội bảo mật thay vì reset không?
- Reset dự kiến có **chỉ nhắm đúng giả thuyết** hay đang đổi quá nhiều thành phần cùng lúc?
- Có người có quyền, approval, backup, đường truy cập dự phòng, rollback và tiêu chí đo sau không?
- Nếu vấn đề tự phục hồi trong lúc làm, đã tránh kết luận “lệnh reset sửa đúng nguyên nhân” khi không có đối chứng chưa?

## 23. Tổng kết

**Chẩn đoán Windows hiệu quả bắt đầu bằng bảo tồn bằng chứng, không bằng reset.** Mỗi lần flush DNS, DHCP renew, reconnect VPN, restart adapter, Winsock/IP reset, Windows Network Reset hoặc reboot đều có thể xóa/thay đổi dấu vết của nguyên nhân ban đầu.

Người vận hành nên giữ năm nhóm nguồn chính: **(1) thời gian và phạm vi**, **(2) adapter–IP–route–DNS–cache–proxy/VPN–socket**, **(3) Event Viewer và lịch sử thiết bị**, **(4) ETW/packet capture đúng thời điểm khi cần**, và **(5) log DNS/TCP/TLS/HTTP/proxy/backend có request ID**. Không phải mọi nguồn đều có sẵn; hãy nói rõ giới hạn thay vì suy từ dữ liệu không tồn tại.

Một thay đổi chỉ đáng làm khi có **giả thuyết hỗ trợ, rủi ro được đánh giá, quyền và rollback**, kèm phép đo trước/sau cùng điều kiện. Mất kết nối tạm thời sau reset hoặc HTTP thành công một lần không phải chẩn đoán nguyên nhân gốc.

**Nguyên tắc cuối:** trước khi đặt lại cấu hình mạng Windows, hãy trả lời **“Tôi đã lưu những gì cần để chứng minh vấn đề thuộc DNS, địa chỉ IP/DHCP, routing/VPN, TCP/firewall, TLS, HTTP hay ứng dụng chưa; và thao tác reset sắp tới sẽ xóa mất bằng chứng nào?”**. Nếu chưa có câu trả lời, ưu tiên thu trạng thái, timeline và phép thử phân biệt rồi mới thay đổi có kiểm soát.
