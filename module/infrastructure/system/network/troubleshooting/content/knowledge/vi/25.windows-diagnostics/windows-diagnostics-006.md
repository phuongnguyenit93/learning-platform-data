# Kiểm tra Windows Firewall, profile mạng và chính sách theo ứng dụng

## Mục tiêu bài học

Bài học thuộc chương **Chẩn đoán Windows** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn cách xác định **Windows Firewall có thật sự chặn một kết nối hay không, profile mạng nào đang có hiệu lực và rule nào áp dụng cho đúng ứng dụng**, thay vì thấy một dấu Allow trong giao diện hoặc một kết quả TCP timeout rồi kết luận theo phỏng đoán.

Việc kiểm tra được đặt trong quy trình từ xác định triệu chứng, phạm vi ảnh hưởng, DNS, địa chỉ IP và route đến TCP, TLS, HTTP/gRPC. Windows Defender Firewall (còn được hiển thị là Microsoft Defender Firewall trên một số bản Windows) dùng **Windows Filtering Platform (WFP)**. Các quy tắc có thể do local administrator, Group Policy, MDM/Intune, hệ thống hoặc phần mềm bảo mật khác quản lý. Một thiết bị có thể kết nối nhiều mạng với **Domain, Private và Public profiles** khác nhau. Rule có thể phụ thuộc executable path, Windows service, protocol, local/remote ports, địa chỉ, interface, identity và security conditions.

Sau bài học, người học có thể:

- Phân biệt WFP, Windows Firewall policy, firewall rule, network profile và người quản lý policy.
- Đọc **network category của đúng interface** bằng `Get-NetConnectionProfile` và hiệu lực Domain/Private/Public với `Get-NetFirewallProfile`.
- Xem **ActiveStore** thay vì chỉ rule local, xác định tác động của GPO/MDM và local rule merge.
- Đọc rule kèm **port, address, application, service, interface và security filters**, không tìm LocalPort trực tiếp trong `Get-NetFirewallRule`.
- Phân biệt inbound server **local port** với outbound client **remote port**, TCP với UDP/QUIC, IPv4 với IPv6.
- Kiểm tra socket thực bằng `Get-NetTCPConnection`, PID, executable path và service binding.
- Kết hợp `Resolve-DnsName`, `Test-NetConnection`, Windows Firewall text log, Security WFP events và packet capture hai phía.
- Nhận diện các lớp ngoài Windows Firewall: VPN, WFP callouts, EDR, Hyper-V/WSL2, HNS/container networking, cloud security group và firewall mạng.
- Báo cáo **Observed / Inferred / Unknown**, chỉ đề xuất thay đổi có phạm vi, approval, rollback và bằng chứng xác minh.

> **Nguyên tắc:** Một rule có tên “Allow TCP 8443” không chứng minh kết nối sẽ thành công; một lệnh `Test-NetConnection` thất bại không chứng minh Windows Firewall là nguyên nhân.

## 1. Bài toán đầu vào: rule Allow tồn tại nhưng TCP timeout

Máy Windows Server nhận yêu cầu từ client `10.10.1.15` đến API tại `10.30.0.20:8443`. Trong giao diện Windows Firewall, quản trị viên nhìn thấy rule **Allow MyApp 8443**. Client chạy:

```powershell
Test-NetConnection -ComputerName 10.30.0.20 -Port 8443 -InformationLevel Detailed
```

Kết quả giả định:

```text
ComputerName     : 10.30.0.20
RemoteAddress    : 10.30.0.20
RemotePort       : 8443
TcpTestSucceeded : False
```

Có ít nhất mười giả thuyết cần phân biệt:

1. Rule chỉ gắn **Domain profile**, còn interface nhận packet đang thuộc **Public**.
2. Rule được tạo **local** nhưng GPO/MDM không cho local rules được merge.
3. Rule chỉ cho **UDP**, trong khi client thử **TCP**.
4. Rule inbound có **RemotePort=8443**, nhưng TCP server cần **LocalPort=8443**.
5. Rule chỉ áp cho `C:\Apps\MyApp\v1\server.exe`, trong khi chương trình đang chạy từ thư mục v2.
6. Rule giới hạn remote source `10.10.2.0/24` hoặc interface type khác.
7. Có **Block rule** hiệu lực hoặc WFP callout của endpoint protection chặn flow.
8. Server chỉ **listen loopback 127.0.0.1**, không bind vào địa chỉ NIC.
9. SYN chưa tới Windows do route, VPN, cloud firewall hoặc firewall giữa đường.
10. Server đã trả SYN-ACK, nhưng packet phản hồi mất trên đường về.

Vì vậy cần tìm **client socket/đích TCP thật → server interface/profile → listener → effective rule/filter → WFP decision → packet path và return path**, không tắt firewall để thử.

## 2. Kiến trúc: Windows Firewall không phải toàn bộ WFP

### 2.1. Các lớp cần nhận diện

| Thành phần | Nó quản lý/quan sát gì? | Không tự chứng minh |
|---|---|---|
| **Windows Filtering Platform (WFP)** | Các lớp lọc/inspection của network stack, filters và callouts | Mọi filter đều xuất hiện như rule trong firewall GUI |
| **Windows Defender Firewall** | Firewall policy host theo Domain/Private/Public và điều kiện rules | Gói đã rời host hoặc ứng dụng đã nhận |
| **Windows Firewall with Advanced Security** / `wf.msc` | Giao diện xem/sửa policy và rules | Đây là mọi WFP provider trên máy |
| **NetSecurity PowerShell** | `Get-NetFirewall*` để truy vấn policies và associated filters | Một cmdlet liệt kê được toàn bộ third-party callouts |
| **GPO/Active Directory** | Chính sách máy được áp từ miền | Domain-joined luôn đồng nghĩa Domain profile |
| **MDM/Intune** | Chính sách thiết bị qua kênh quản trị | Local Allow rule được quyền override |
| **VPN/EDR/antivirus network provider** | Có thể gắn WFP filters/inspection riêng | Provider chắc có rule hiển thị trong GUI |
| **Cloud SG/NACL, router, proxy, WAF** | Chính sách ngoài Windows host | Windows firewall sẽ có log nếu packet bị chặn ở đó |

Đừng nhầm Windows Defender Antivirus với Windows Defender Firewall. Bật/tắt antivirus không phải phép kiểm tra tiêu chuẩn cho một TCP timeout.

### 2.2. Sơ đồ theo lớp

```mermaid
flowchart LR
    C["Client: DNS / Route / Proxy"] --> N["VPN / Firewall mạng / Cloud SG"]
    N --> I["Windows NIC hoặc virtual switch<br/>Interface / Profile"]
    I --> W["WFP: Windows Firewall<br/>và các providers khác"]
    W --> S["TCP/UDP socket<br/>Process hoặc Service"]
    S --> A["TLS / HTTP / gRPC<br/>Kết quả nghiệp vụ"]
    G["Local / GPO / MDM"] -. "Quản lý chính sách" .-> W
    E["EDR / VPN provider"] -. "WFP callout" .-> W
```

Đây là sơ đồ khái niệm. Thứ tự các WFP layers và virtual datapaths tùy cấu hình/phiên bản, không phải mọi packet đều đi qua tất cả các thành phần. Packet bị chặn trước Windows NIC có thể không tạo sự kiện Windows Firewall.

### 2.3. Ba mức bằng chứng

- **Rule tồn tại:** một entry trong local store hoặc GUI.
- **Rule có hiệu lực:** nằm trong chính sách hiệu lực ở profile, direction, identity, filters thích hợp.
- **Rule quyết định flow:** có WFP/firewall event, packet/counter hoặc bằng chứng tương đương xác nhận packet thực đã bị xử lý tại điểm đó.

Không được nhảy từ mức 1 đến mức 3.

## 3. Inventory Windows chỉ đọc trước khi tìm rule

Trong bài dùng PowerShell với NetSecurity module trên Windows có quyền phù hợp. Phiên bản Windows, edition, chính sách tổ chức và quyền có thể làm cmdlet/field khác nhau. Nếu thiếu công cụ, ghi rõ giới hạn; không tự cài hoặc nâng quyền ngoài quy trình.

### 3.1. Phiên bản, adapter, IP và DNS

```powershell
Get-ComputerInfo |
  Select-Object WindowsProductName,WindowsVersion,OsBuildNumber

Get-NetAdapter -IncludeHidden |
  Select-Object Name,InterfaceDescription,ifIndex,Status,LinkSpeed

Get-NetIPConfiguration

Get-NetIPAddress |
  Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,IPAddress,PrefixLength

Get-DnsClientServerAddress
```

Các dữ liệu có thể tiết lộ IP nội bộ, adapter VPN và tên hệ thống. Chỉ chia sẻ phần liên quan theo chính sách bảo mật.

### 3.2. Network category và firewall profile

```powershell
# NetworkCategory của từng connection/interface.
Get-NetConnectionProfile |
  Format-Table Name,InterfaceAlias,InterfaceIndex,NetworkCategory,IPv4Connectivity,IPv6Connectivity

# Policy hiệu lực của ba firewall profiles.
Get-NetFirewallProfile -PolicyStore ActiveStore |
  Format-Table Name,Enabled,DefaultInboundAction,DefaultOutboundAction

# Chính sách local-rule merge và logging.
Get-NetFirewallProfile -PolicyStore ActiveStore |
  Format-List Name,Enabled,AllowLocalFirewallRules,AllowInboundRules,LogBlocked,LogAllowed,LogFileName
```

**Phải đối chiếu hai nhóm output:** `Get-NetConnectionProfile` cho biết một connection/interface là DomainAuthenticated, Private hay Public; `Get-NetFirewallProfile` cho biết policy của **mỗi loại profile**. Một profile Enabled=True không có nghĩa mọi NIC dùng profile đó.

### 3.3. Ví dụ giả định

```text
InterfaceAlias       NetworkCategory
--------------       ----------------
Ethernet             DomainAuthenticated
Wi-Fi                Public
vEthernet (Guest)    Public

Name      Enabled   DefaultInboundAction   DefaultOutboundAction
----      -------   --------------------   ---------------------
Domain    True      Block                  Allow
Private   True      Block                  Allow
Public    True      Block                  Allow
```

Đây là dữ liệu minh họa, không phải policy mặc định được bảo đảm. Nếu flow tới API trên interface Wi-Fi/Public, một rule **Domain-only** có thể không match dù máy đang join domain.

## 4. Domain, Private, Public: profile của đúng đường packet

### 4.1. Ý nghĩa ba loại

- **Domain:** Windows nhận diện/xác thực mạng domain theo cơ chế Network Location Awareness và môi trường liên quan.
- **Private:** network category được coi tin cậy trong phạm vi do quản trị viên/user/policy xác định.
- **Public:** network category ít tin cậy; policy thường hạn chế inbound hơn.

**Domain-joined không đồng nghĩa mọi network interface luôn DomainAuthenticated.** Một laptop công ty trên Wi-Fi khách, một Windows Server không liên hệ được domain controller hoặc máy đang bật VPN có thể có profile khác. DNS suffix giống miền không tự xác nhận Domain profile.

### 4.2. Nhiều NIC có thể nhiều profile cùng lúc

```text
Ethernet 10.30.0.20   -> DomainAuthenticated
Wi-Fi 198.51.100.20  -> Public
VPN 10.8.0.20        -> Private hoặc Public, tùy thực tế
vEthernet (WSL)       -> Profile riêng tùy network mode
```

Khi đọc rule có `Profile=Domain`, phải biết **packet vào interface nào** ở đúng thời điểm. Không lấy profile của Ethernet áp cho VPN hay Wi-Fi.

### 4.3. Đọc đường đi, không chỉ nhãn Wi-Fi

```powershell
Get-NetConnectionProfile |
  Select-Object InterfaceAlias,InterfaceIndex,NetworkCategory

Get-NetRoute -AddressFamily IPv4 |
  Select-Object InterfaceAlias,InterfaceIndex,DestinationPrefix,NextHop,RouteMetric

Get-NetIPInterface -AddressFamily IPv4 |
  Select-Object InterfaceAlias,InterfaceIndex,InterfaceMetric,ConnectionState
```

Route table là dữ liệu cần có nhưng không tự chứng minh packet thực đi qua interface được đoán: VPN, source selection, proxy, NAT và virtual switches có thể thay đổi điểm quan sát. Với inbound flow, không mặc định server reply route chính là interface mà SYN đã vào.

### 4.4. Không đổi Public→Private chỉ để thử

Thay NetworkCategory có thể làm **nhiều rules cho file sharing, discovery và ứng dụng khác** có hiệu lực, không chỉ service đang lỗi. `Set-NetConnectionProfile` là thao tác thay đổi cấu hình; chỉ được đề xuất qua policy owner khi đã xác minh nguyên nhân và rủi ro.

## 5. Inbound/outbound và default action

### 5.1. Hai chiều tương đối với Windows host

Một Windows **server** listen TCP/8443:

```text
Client 10.10.1.15:51500 ---- SYN ----> Windows 10.30.0.20:8443
                                     Inbound, LocalPort=8443
```

Một Windows **client** gọi HTTPS ra ngoài:

```text
Windows 10.10.1.15:51500 ---- SYN ----> API 203.0.113.80:443
Outbound, RemotePort=443
```

Không nhầm inbound rule ở máy client với outbound request. Trên firewall stateful, lưu lượng trả lời của một connection được phép thường không đòi mở inbound ephemeral ports hàng loạt. Không tạo rule mở dải cổng động chỉ vì client tải HTTPS.

### 5.2. Default inbound/outbound policy

```powershell
Get-NetFirewallProfile -PolicyStore ActiveStore |
  Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction
```

Nhiều hệ thống có inbound mặc định Block và outbound mặc định Allow, **nhưng tổ chức có thể cấu hình khác**. DefaultInboundAction=Block không có nghĩa tất cả inbound đều bị chặn: những rules hợp lệ vẫn có thể cho phép. DefaultOutboundAction=Allow không có nghĩa mọi ứng dụng được ra Internet khi có explicit Block hoặc provider khác.

### 5.3. Block và Allow không giống chain order kiểu iptables

Windows Firewall xử lý matching qua policy/WFP, không phải một danh sách tuần tự nơi rule đứng trên luôn thắng. Explicit **Block** thường ưu tiên hơn ordinary **Allow** đối với rules trùng phạm vi, nhưng có ngoại lệ theo authenticated bypass và chính sách IPsec/các điều kiện đặc biệt. Không tuyên bố một Allow cụ thể hơn chắc chắn override Block chung.

Cần xét **condition match, profile, policy source, rule action, security requirements và WFP decision**.

### 5.4. Không có log không chứng minh allow

Một connection có thể bị default action Block nhưng logging disabled; một allow rule có thể không tạo event được audit. Vì vậy “không thấy DROP” chưa chứng minh “host không chặn”.

## 6. Các thành phần của một firewall rule theo ứng dụng

Một Windows Firewall rule có nhiều điều kiện. Đừng chỉ tìm tên và cổng.

| Nhóm điều kiện | Ví dụ | Sai lầm thường gặp |
|---|---|---|
| Enabled | True / False | Rule hiển thị nhưng disabled |
| Direction | Inbound / Outbound | Đọc outbound thay inbound server |
| Action | Allow / Block | Chỉ lọc Allow, quên Block |
| Profile | Domain / Private / Public / Any | Interface Public, rule Domain-only |
| Protocol | TCP / UDP / ICMPv4 / ICMPv6 | UDP/8443 không mở TCP/8443 |
| LocalPort | 8443 | Nhầm remote port thành cổng server |
| RemotePort | 443 | Nhầm local port thành cổng HTTPS đích khi outbound |
| LocalAddress / RemoteAddress | Any, IP, CIDR | IP bị NAT/VPN đổi ngoài phạm vi |
| Application/Program | Executable path | Phiên bản mới chạy path khác |
| Service | Windows service name | Shared svchost; thiếu service filter |
| Package | App identity | Packaged app khác desktop exe |
| Interface / InterfaceType | Ethernet, Wireless, RemoteAccess | Packet thực vào VPN/virtual adapter |
| Security filter | IPsec/authentication, users/computers | Rule Allow nhưng đòi xác thực |
| Policy source | PersistentStore/GPO/MDM/ActiveStore | Local rule không có hiệu lực |

Các tiêu chí thường phải đồng thời khớp trong một rule. Một rule có đúng cổng vẫn không match nếu sai executable, profile, subnet hoặc direction.

### 6.1. Ví dụ rule không match dù trông hợp lý

```text
Rule:
  DisplayName   = MyApp inbound 8443
  Action        = Allow
  Direction     = Inbound
  Profile       = Domain
  Program       = C:\Apps\Orders\v1\orders-api.exe
  Protocol      = TCP
  LocalPort     = 8443
  RemoteAddress = 10.10.1.0/24
  InterfaceType = Wired

Flow thực:
  Client source = 10.10.2.15
  Server interface = Wi-Fi, Public
  Process path = C:\Apps\Orders\v2\orders-api.exe
```

Rule không match **source subnet, profile, interface type lẫn program path**. Mở rộng thành Any/Any để “chữa” có thể làm lộ service mà vẫn chưa xử lý đúng nguồn lỗi.

### 6.2. Rule identity

`DisplayName` có thể trùng hoặc được bản địa hóa; `Name` và PolicyStoreSource/PolicyStoreSourceType giúp xác định nguồn rule. Khi rule được tạo lại, tên/ID/nguồn có thể thay đổi. Luôn ghi **snapshot thời điểm xảy ra sự cố**.

## 7. Đọc rule và associated filters bằng PowerShell

### 7.1. Tìm rule trong ActiveStore

Tên hiển thị sau đây là **giả định**, phải thay bằng rule có thật trên hệ thống:

```powershell
$rules = Get-NetFirewallRule -PolicyStore ActiveStore |
    Where-Object { $_.DisplayName -eq 'MyApp inbound 8443' }

$rules |
    Select-Object Name,DisplayName,Enabled,Direction,Action,Profile,PolicyStoreSource,PolicyStoreSourceType
```

Không mặc định chỉ một rule có cùng DisplayName. `ActiveStore` thể hiện policy hiệu lực theo góc nhìn NetSecurity; không liệt kê mọi third-party WFP filter. Nếu danh sách quá lớn, giới hạn theo Name/Group/Direction hoặc lọc trong PowerShell và tránh paste toàn bộ ruleset.

### 7.2. Xem associated filters

```powershell
$rules | Get-NetFirewallPortFilter |
    Format-Table Protocol,LocalPort,RemotePort

$rules | Get-NetFirewallAddressFilter |
    Format-Table LocalAddress,RemoteAddress

$rules | Get-NetFirewallApplicationFilter |
    Format-Table Program,Package

$rules | Get-NetFirewallServiceFilter |
    Format-Table Service

$rules | Get-NetFirewallInterfaceTypeFilter |
    Format-Table InterfaceType

$rules | Get-NetFirewallInterfaceFilter |
    Format-Table InterfaceAlias

$rules | Get-NetFirewallSecurityFilter |
    Format-List
```

**`Get-NetFirewallRule` không hiển thị LocalPort, RemoteAddress và Program như những thuộc tính đơn giản của chính rule.** Cần đọc PortFilter, AddressFilter, ApplicationFilter và ServiceFilter. Nếu cmdlet/field không khả dụng trên bản OS hiện tại, ghi giới hạn; không kết luận rule thiếu điều kiện.

### 7.3. Đọc Block rules, không chỉ Allow

```powershell
Get-NetFirewallRule -PolicyStore ActiveStore -Enabled True -Action Block |
    Select-Object Name,DisplayName,Direction,Profile,PolicyStoreSource
```

Danh sách Block rule chỉ là **candidates**. Muốn gán một packet cho rule, phải biết associated filters và WFP decision. Không có explicit Block vẫn có thể bị default Block, software provider khác hoặc network firewall.

### 7.4. Lấy chi tiết theo Name

```powershell
# Chỉ là tên minh họa; phải chọn Name thực được trả về ở máy đích.
$r = Get-NetFirewallRule -PolicyStore ActiveStore -Name 'Demo-Orders-In'
if ($null -ne $r) {
    $r | Format-List Name,DisplayName,Enabled,Direction,Action,Profile,PolicyStoreSource
    $r | Get-NetFirewallPortFilter | Format-List
    $r | Get-NetFirewallAddressFilter | Format-List
    $r | Get-NetFirewallApplicationFilter | Format-List
    $r | Get-NetFirewallServiceFilter | Format-List
}
```

### 7.5. Tìm theo LocalPort phải nhớ Any/port range

```powershell
# Tìm chính xác TCP LocalPort=8443 trong active store, ví dụ hẹp.
$filters = Get-NetFirewallPortFilter -PolicyStore ActiveStore |
    Where-Object { $_.Protocol -eq 'TCP' -and $_.LocalPort -eq '8443' }

$filters | Get-NetFirewallRule |
    Select-Object Name,DisplayName,Direction,Enabled,Action,Profile
```

Không có kết quả **không chứng minh** không rule nào ảnh hưởng: có rule LocalPort=Any, port ranges, program-only, service policies hoặc firewall provider khác. Việc dò một thuộc tính bằng equality **không thay thế đọc toàn bộ điều kiện match**.

## 8. Xác định process/service thực sở hữu socket

### 8.1. Listener là điều kiện khác firewall allow

```powershell
# Server đang nghe TCP/8443 trên IP nào?
Get-NetTCPConnection -LocalPort 8443 -State Listen |
    Select-Object LocalAddress,LocalPort,State,OwningProcess

# Với một PID ĐÃ ĐƯỢC XÁC MINH từ dòng trên:
Get-Process -Id 4321 |
    Select-Object Id,ProcessName,Path

# Windows service nào có cùng PID?
Get-CimInstance Win32_Service |
    Where-Object { $_.ProcessId -eq 4321 } |
    Select-Object Name,DisplayName,State,ProcessId,PathName
```

**PID 4321 chỉ minh họa, không dùng nếu chưa thay bằng PID thật.** Một PID có thể chứa nhiều Windows services, một Windows service có thể dùng `svchost.exe` chung, và HTTP.sys có thể cung cấp listener ở kernel. Với những trường hợp này, chỉ đọc ProgramFilter có thể không đủ; kiểm tra ServiceFilter và HTTP.sys/URL binding qua công cụ được chủ hệ thống cho phép.

### 8.2. Loopback binding không được chữa bằng firewall

Nếu:

```text
LocalAddress   LocalPort   State
------------   ---------   -----
127.0.0.1      8443        Listen
```

thì service chỉ listen local loopback IPv4, **không nhận TCP trực tiếp từ LAN gửi tới `10.30.0.20:8443`**. Một Allow rule không làm service tự bind ra NIC. Ngược lại `0.0.0.0:8443` là wildcard IPv4; không chứng minh có IPv6 listener tại `[::]:8443`.

### 8.3. Path đã thay sau nâng cấp

Rule theo program:

```text
C:\Program Files\Demo\App\v1\server.exe
```

nhưng process thực:

```text
C:\Program Files\Demo\App\v2\server.exe
```

thì application filter có thể không match nữa. Không lập tức mở AnyProgram/AnyPort để tránh rủi ro; cần sửa app-scoped rule trong **nguồn policy đúng** khi xác minh nguyên nhân.

### 8.4. Service và package restrictions

Ứng dụng packaged/UWP có identity khác desktop app; Windows service có thể dùng service-specific filtering. Cùng `svchost.exe` không đồng nghĩa mọi service có cùng quyền network. Kiểm tra AppFilter, ServiceFilter, SecurityFilter và WFP logs, tránh lấy program path làm chìa khóa duy nhất.

## 9. Ports, protocol và direction: bốn lỗi cấu hình kinh điển

### 9.1. Windows server inbound TCP

```text
Client 10.10.1.15:51500 -> Server 10.30.0.20:8443, TCP

Server rule có khả năng liên quan:
  Direction=Inbound
  Protocol=TCP
  LocalPort=8443
  RemoteAddress=10.10.1.15 hoặc prefix được phép
```

Rule `RemotePort=8443` trên server inbound có thể match source port của client (thường là ephemeral), **không phải** cổng listener server.

### 9.2. Windows client outbound HTTPS

```text
Windows 10.10.1.15:51500 -> API 203.0.113.80:443, TCP

Client rule có khả năng liên quan:
  Direction=Outbound
  Protocol=TCP
  RemotePort=443
  RemoteAddress=203.0.113.80 hoặc prefix thích hợp
```

Không tạo inbound allow local port 443 trên client chỉ để gửi HTTPS request. Các packet trả lời của flow đã được phép thường được firewall stateful xử lý theo trạng thái, không cần mở toàn bộ ephemeral port range.

### 9.3. HTTP/3/QUIC và ICMP

HTTP/3 chạy qua QUIC/UDP, thường UDP/443: **TCP/443 Allow không tự mở UDP/443**. ICMP Echo không tương đương kết nối TCP/443; một `PingSucceeded=False` có thể đi cùng `TcpTestSucceeded=True`. Đừng quy DNS, TCP, TLS hoặc HTTP lỗi từ chỉ một phép ping.

### 9.4. Không nhầm địa chỉ trước/sau NAT

Server có thể thấy source `198.51.100.25` sau SNAT thay vì client gốc `10.10.1.15`. Rule RemoteAddress phải được so với **địa chỉ tại điểm Windows thực đánh giá flow**. HTTP header như `X-Forwarded-For` không phải địa chỉ IP nguồn của TCP socket và không tự tham gia Windows Firewall rule.

## 10. IPv4, IPv6, interface type và scope

### 10.1. DNS A/AAAA và network path

```powershell
Resolve-DnsName -Name api.example.com -Type A
Resolve-DnsName -Name api.example.com -Type AAAA

Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6

Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
```

`Resolve-DnsName` không bảo đảm mọi ứng dụng dùng cùng resolver (có thể có cache, hosts, DoH hoặc proxy). Khi cùng hostname có A/AAAA, app có thể chọn IPv6 dù bạn thử IPv4 và thấy OK. Kiểm tra listener, firewall address filters và route **trên cùng IP family**.

### 10.2. Multiple adapters và LocalAddress

Nếu rule giới hạn LocalAddress `10.30.0.21` nhưng service được gọi tới `10.30.0.20`, rule có thể không match. Nếu rule giới hạn InterfaceType=Wired nhưng packet thực đi VPN/RemoteAccess, cũng có thể không match. Tránh suy interface type chỉ từ underlying physical Ethernet của VPN.

### 10.3. Scope và identity có thể thay theo lúc xảy ra lỗi

Một máy bật/tắt VPN có thể đổi source IP, route, profile và remote address mà firewall phía server thấy. Cần log theo **cùng timestamp** với lỗi; snapshot sau khi VPN ngắt không tái dựng chính xác trạng thái lúc lỗi.

## 11. Policy source: local, ActiveStore, GPO và MDM

### 11.1. Phân biệt rule local và hiệu lực

```powershell
# Rule lưu local trên host.
Get-NetFirewallRule -PolicyStore PersistentStore |
    Select-Object Name,DisplayName,Enabled,Direction,Action,Profile

# Rule hiệu lực theo NetSecurity.
Get-NetFirewallRule -PolicyStore ActiveStore |
    Select-Object Name,DisplayName,Enabled,Direction,Action,Profile,PolicyStoreSource,PolicyStoreSourceType

# Chính sách merge local rules và default actions.
Get-NetFirewallProfile -PolicyStore ActiveStore |
    Format-List Name,Enabled,AllowLocalFirewallRules,AllowInboundRules,DefaultInboundAction,DefaultOutboundAction
```

Một rule có trong PersistentStore nhưng không có trong ActiveStore có thể bị policy merge restrictions hoặc khác biệt cấu hình. Không tự kết luận mọi thay đổi cục bộ được áp, cũng không xem ActiveStore như **danh sách mọi third-party WFP callout**.

### 11.2. Xác định GPO khi có

```powershell
gpresult /scope computer /r
```

`gpresult` cho biết những GPO áp vào máy theo quyền hiện có, nhưng không phải báo cáo đầy đủ mọi **MDM policy** hay WFP filters. Nếu tổ chức quản lý qua Intune hoặc agent khác, cần phối hợp owner để đọc desired policy và nguồn thay đổi.

### 11.3. Local rule merge bị vô hiệu

Khi chính sách tập trung tắt `AllowLocalFirewallRules` ở profile liên quan, local Allow có thể không xuất hiện trong effective policy hoặc không được xét như người dùng mong. Tạo thêm local rules có thể vô ích. Yêu cầu cho phép đúng application/port/source cần được phê duyệt và triển khai qua **GPO/MDM source** phù hợp.

### 11.4. Policy refresh và drift

Rule được quản trị viên thêm bằng GUI có thể bị thay đổi/reconcile khi policy refresh. Nếu cứ sau vài giờ rule biến mất, phải xác định **ai sở hữu cấu hình bền vững**, không lặp lại fix thủ công. Ghi snapshot ActiveStore, policy source và mốc refresh.

## 12. Giao diện `wf.msc`: dùng đúng chỗ, không dừng ở chữ Allow

Windows Defender Firewall with Advanced Security có các mục **Inbound Rules**, **Outbound Rules**, **Monitoring** và properties của rule (General, Programs and Services, Protocols and Ports, Scope, Advanced, v.v. tùy version). Dùng GUI để:

1. Tìm đúng rule bằng ID/Name/source, không chỉ DisplayName dễ trùng.
2. Kiểm **Enabled, Action, Direction và Profile**.
3. Đọc **Program/Service, protocol, local/remote ports, source/destination IP và interface**.
4. Xem có Block rules cùng phạm vi hoặc authenticated/IPsec conditions.
5. Đối chiếu với PowerShell **ActiveStore**, listener và network category.
6. Chỉ khẳng định flow bị chặn khi có WFP/firewall/capture evidence.

**Một dấu check màu xanh hoặc trạng thái Allow trong GUI không phải kết quả thử nghiệm end-to-end.**

## 13. Xác định tầng lỗi trước khi quy cho firewall

### 13.1. Chuỗi theo lớp

```text
Client báo không kết nối được
       |
       v
Hostname đã giải đúng A/AAAA? Proxy/VPN có đổi đích?
       |
       v
Client route và TCP/UDP thực đi endpoint nào?
       |
       v
SYN có rời client không?
       |
       v
SYN có đến đúng Windows NIC/interface/profile không?
       |
       +-- Không --> Network/Cloud SG/VPN/route/capture
       |
       v
WFP cho qua? Local socket có LISTEN đúng IP:port không?
       |
       v
SYN-ACK có về client, TCP ESTABLISHED không?
       |
       v
TLS SNI/ALPN/certificate, HTTP/gRPC status có đúng?
```

### 13.2. Phép thử chỉ đọc

```powershell
# Client-side DNS:
Resolve-DnsName -Name api.example.com -Type A
Resolve-DnsName -Name api.example.com -Type AAAA

# Client-side TCP connect; không thay cho kiểm tra TLS/HTTP.
Test-NetConnection -ComputerName api.example.com -Port 8443 -InformationLevel Detailed
Test-NetConnection -ComputerName 10.30.0.20 -Port 8443 -InformationLevel Detailed

# Server-side TCP listener:
Get-NetTCPConnection -LocalPort 8443 -State Listen |
    Select-Object LocalAddress,LocalPort,State,OwningProcess

# UDP endpoint nếu thực là UDP/QUIC:
Get-NetUDPEndpoint -LocalPort 443 |
    Select-Object LocalAddress,LocalPort,OwningProcess
```

**Giới hạn:** `TcpTestSucceeded=True` chỉ chứng minh TCP connect trong phép thử đã thành công; chưa kiểm chứng TLS trust, Host header, HTTP response hay gRPC trailers. `TcpTestSucceeded=False` không định danh lý do SYN không được trả lời. Kiểm DNS của ứng dụng thật nếu nó dùng proxy/DoH/custom resolver.

### 13.3. So return path

Server có nhiều NIC có thể nhận SYN qua adapter A, nhưng SYN-ACK về client qua adapter B hoặc VPN. Đọc route tới **source mà server thực nhìn thấy sau SNAT**, capture cả chiều đi/về. Một firewall trung gian không có state có thể chặn SYN-ACK, dù Windows Firewall đã cho phép SYN.

## 14. Windows Firewall logs và Security WFP events

### 14.1. Firewall text log có thể chưa được bật

Windows Firewall có thể ghi traffic allowed/blocked vào file theo profile, nhưng logging **không phải lúc nào cũng bật**. Trước khi đọc, xác định vị trí và cờ đang hiệu lực:

```powershell
Get-NetFirewallProfile -PolicyStore ActiveStore |
    Select-Object Name,LogBlocked,LogAllowed,LogFileName,LogMaxSizeKilobytes
```

Một đường dẫn thường gặp:

```text
%SystemRoot%\System32\LogFiles\Firewall\pfirewall.log
```

Khi đã xác minh file thực tồn tại và bạn có quyền đọc:

```powershell
Get-Content -LiteralPath "$env:SystemRoot\System32\LogFiles\Firewall\pfirewall.log" -Tail 80
```

**Không thấy file hoặc không thấy DROP không chứng minh Windows Firewall không chặn**: logging có thể disabled, file đã rotate, đường dẫn khác hoặc packet bị xử lý bởi WFP provider khác. Không tự bật full logging trên production: có thể phát sinh lưu lượng log lớn và metadata nhạy cảm.

Một đoạn log minh họa:

```text
#Fields: date time action protocol src-ip dst-ip src-port dst-port size ...
2026-12-08 02:10:07 DROP TCP 10.10.1.15 10.30.0.20 51500 8443 ...
```

Đọc **thứ tự field trên header file thực**, đồng bộ timezone/clock với client capture và app log. Không suy “đúng flow” chỉ vì gần trùng giây và trùng port nếu có hàng trăm clients đồng thời.

### 14.2. Windows Security: các sự kiện WFP thường gặp

Một số Security log event IDs có thể hữu ích khi audit policy phù hợp **đã được bật**:

| Event ID | Ý nghĩa khái quát | Điều cần phân biệt |
|---|---|---|
| **5152** | Windows Filtering Platform blocked a packet | Packet-level evidence, không tự chỉ ra Windows Firewall GUI rule |
| **5156** | WFP permitted a connection | Một kết nối được phép ở tầng WFP, không chứng minh TLS/HTTP thành công |
| **5157** | WFP blocked a connection | Cần đối chiếu Filter Run-Time ID, Layer, application và provider |
| **Policy change events** | Một rule/policy bị thay trong thời gian incident | Policy change khác với packet decision |

Ví dụ truy vấn không thay đổi audit settings:

```powershell
$start = (Get-Date).AddMinutes(-30)
Get-WinEvent -FilterHashtable @{
    LogName   = 'Security'
    Id        = 5152,5156,5157
    StartTime = $start
} -MaxEvents 100 |
    Select-Object TimeCreated,Id,ProviderName,Message
```

Các event có thể không xuất hiện vì chưa bật **Audit Filtering Platform Connection/Packet Drop**, log bị giới hạn hoặc tài khoản không có quyền đọc Security. Nếu cần bật auditing hoặc tracing, đó là thay đổi có thể tăng CPU/storage và độ nhạy thông tin; yêu cầu owner, approval, duration và rollback.

### 14.3. WFP event không nhất thiết do Windows Defender Firewall rule

Một event 5157 có thể chứa **Filter Run-Time ID** và Layer Name, nhưng WFP cho phép nhiều providers/callouts. Nếu event cho thấy blocked, chưa thể tự gán event đó cho rule tên “MyApp Allow”. Việc map filter/provider có thể đòi **WFP/ETW diagnostic state** và đội endpoint security hỗ trợ.

**Báo cáo an toàn:** “Quan sát WFP 5157 đúng 5-tuple/timestamp, đang xác minh filter provider” thay cho “Windows Firewall rule X chặn” khi chưa có mapping.

### 14.4. Trạng thái log không thay thế packet

Windows firewall text log, Security WFP event và packet capture trả lời những câu hỏi khác nhau:

- **Log/action:** một cơ chế ghi nhận một quyết định phù hợp điều kiện.
- **PCAP:** packet có/không có tại một điểm quan sát.
- **Socket/app log:** process có listen, nhận, trả dữ liệu hoặc lỗi gì.
- **Rule inventory:** điều kiện có thể match nếu flow qua đúng path/profile.

Ghép cả bốn nguồn khi kết luận nghiêm trọng; không dùng một sự kiện Allow để bỏ qua TCP return-path timeout.

## 15. Packet capture tại đúng điểm và kiểm chứng hai chiều

### 15.1. Các vị trí đo có giá trị

```text
Client PCAP                Windows Server PCAP           WFP/OS/app logs
-----------                -------------------           ---------------
SYN outbound  ---------->  SYN inbound?                  Firewall decision?
SYN retrans.  ---------->  SYN inbound?                  Listener?
SYN-ACK?      <----------  SYN-ACK outbound?            Return route?
TLS ClientHello -------->  Đã nhận ở endpoint TLS?       TLS logs?
HTTP request  ---------->  HTTP status/response?         Application logs?
```

**Client có SYN, server không thấy** có thể là drop trước host, nhưng cũng có thể sai interface, capture filter, IPv4/IPv6, VPN tunnel, virtual switch hoặc capture loss. **Server thấy SYN, chưa có SYN-ACK** chưa đủ để định danh firewall: listener bind, CPU/backlog, WFP filter, route hoặc điểm capture đều có thể liên quan.

### 15.2. Công cụ capture trên Windows

Tùy môi trường và quyền, có thể dùng:

- Wireshark/Npcap trên interface thật.
- PktMon hoặc Netsh trace/ETW do quản trị viên phê duyệt.
- Packet capture ở Hyper-V/vSwitch, VPN gateway hoặc cloud flow logs.
- Capture tại client Linux/thiết bị phía trước nếu không được phép cài công cụ trên Windows.

Bắt gói, bật trace hoặc tạo ETL/PCAP có thể **ghi file, tăng tải và thu nội dung nhạy cảm**. Đọc tool/version trước, chỉ thực hiện trong cửa sổ được phép, không bật full capture trên toàn máy. Bài học không yêu cầu bật tracing/ghi file ngay khi học.

### 15.3. Timestamp và NAT mapping

Lưu ở mỗi điểm: host/interface, time window và timezone, dropped packets, filter, snaplen, source/destination IP:port **tại chính điểm đó**. Nếu SNAT/DNAT hoặc proxy chuyển flow, 5-tuple thay đổi. Backend có thể thấy IP của reverse proxy thay vì client; HTTP `X-Forwarded-For` không phải TCP source.

Với TLS-terminating proxy, client→proxy và proxy→backend là **hai connections** có sequence numbers độc lập. Không dùng packet capture frontend TCP/443 để quy kết backend TCP/8443 bị WFP drop.

### 15.4. Capture chỉ metadata khi đủ để chứng minh

Để biết SYN đến host và có SYN-ACK hay không, thường chỉ cần packet timestamps, addresses/ports, TCP flags, sequence/ACK. Không cần HTTP body hoặc TLS key log. Nếu file có bearer token, Cookie, hostname nội bộ hoặc data khách hàng, tuân thủ phân loại và redaction trước khi chia sẻ.

## 16. Hyper-V, WSL2, Windows containers và VPN: nhiều lớp firewall

### 16.1. Windows host khác Linux guest

Một máy Windows chạy Hyper-V hoặc WSL2 có thể có **vEthernet**, virtual switch/NAT/port forwarding, WFP trên host và firewall riêng bên trong guest. `Get-NetFirewallRule` trên Windows host không liệt kê Linux `iptables/nftables` trong guest. Ngược lại guest mở TCP port không tự chứng minh external LAN client tới được host.

### 16.2. WSL2 network mode có thể khác theo phiên bản

Một số hệ thống WSL2 dùng NAT, số khác dùng mirrored networking tùy Windows/WSL version và cấu hình. Vì vậy không phát biểu “WSL2 luôn dùng NAT” hoặc “Windows Allow 8080 đủ để host chuyển gói vào guest”.

Kiểm tra:

1. Process chạy ở Windows host hay Linux guest?
2. Guest listen `127.0.0.1` hay `0.0.0.0`?
3. Guest/host IP, virtual switch, network mode và port exposure thực?
4. Windows WFP/firewall cùng guest firewall/route/namespace?
5. Source thực của packet LAN và đường về?

Không tạo `portproxy`, tắt WSL firewall hay sửa virtual switch chỉ vì một TCP test failed.

### 16.3. Windows containers và HNS

Windows container networking có thể dùng **Host Networking Service (HNS)**, vSwitch/NAT và policy tương ứng. Một inbound Allow rule trên host có thể không bảo đảm container endpoint có mapping hoặc application listener hợp lệ. Dùng runtime/cluster network owner, endpoint metadata và hai điểm capture để xác minh.

### 16.4. VPN/EDR WFP filters

Khi bật VPN, route, DNS, source IP, profile và WFP provider có thể thay đổi. Endpoint security/network protection có thể chặn theo program hoặc policy không có dạng rule trong GUI. Nếu sự cố chỉ xuất hiện khi VPN bật, so **trạng thái cùng flow trước/sau VPN**, logs của VPN/EDR và WFP filter/provider; không gỡ VPN hoặc disable EDR để thử như bước mặc định.

## 17. “Allow” có mặt nhưng không hiệu lực: cách đối chiếu nhanh

### 17.1. Chín điều kiện phải qua

| Bước | Câu hỏi | Nếu không khớp |
|---|---|---|
| 1 | Flow thuộc **host/guest** nào? | Đang xem nhầm Windows policy store |
| 2 | Packet vào interface nào, **NetworkCategory** gì? | Rule sai profile |
| 3 | App có **LISTEN đúng IP:port** không? | Lỗi binding/startup, chưa hẳn firewall |
| 4 | Inbound/outbound và TCP/UDP đúng chưa? | Rule không áp connection |
| 5 | LocalPort/RemotePort đúng phía chưa? | Rule match cổng khác |
| 6 | Source/destination IP sau NAT có vào scope? | AddressFilter không match |
| 7 | Program/service/package có phải process thật? | AppFilter/ServiceFilter không match |
| 8 | Rule ở **ActiveStore**, có GPO/MDM override không? | Rule local không hiệu lực |
| 9 | Có Block/third-party WFP/filter ngoài host? | Allow không bảo đảm end-to-end |

**Không được coi việc một rule match là đã chứng minh packet được phép qua mọi WFP layer**. Log và capture là bước xác minh cuối cùng.

### 17.2. Các dấu hiệu cần chuyển sang tầng khác

- **TCP connect true, TLS hostname mismatch:** tập trung vào SNI/certificate chain/trust, không sửa firewall.
- **HTTP 403 từ WAF:** đã nhận HTTP response; điều tra WAF/auth/route.
- **HTTP 502/504 từ proxy:** downstream TCP/HTTP có thể khỏe, cần upstream connection và backend logs.
- **gRPC 14 UNAVAILABLE:** kiểm HTTP/2 stream status/deadline, proxy upstream và transport.
- **DNS NXDOMAIN:** xử lý query/resolver/suffix trước khi nói firewall chặn TCP.
- **ICMP echo fail nhưng TCP 443 succeed:** ICMP không tương đương TCP.

## 18. Mẫu truy vấn theo một flow cụ thể

Giả sử điều tra Windows host `10.30.0.20` và TCP port 8443. Đoạn PowerShell **chỉ đọc**, không giả định Name của rule tồn tại:

```powershell
# 1. Tìm interface, profile.
Get-NetConnectionProfile |
    Select-Object InterfaceAlias,InterfaceIndex,NetworkCategory

# 2. Các policy profile hiệu lực.
Get-NetFirewallProfile -PolicyStore ActiveStore |
    Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction,AllowLocalFirewallRules

# 3. Xem listener nếu là Windows server.
Get-NetTCPConnection -LocalPort 8443 -State Listen |
    Select-Object LocalAddress,LocalPort,OwningProcess

# 4. Tập ứng viên inbound enabled rules.
Get-NetFirewallRule -PolicyStore ActiveStore -Direction Inbound -Enabled True |
    Select-Object Name,DisplayName,Action,Profile,PolicyStoreSource

# 5. Kiểm associated filters của một Name có thật sau khi xác định.
$r = Get-NetFirewallRule -PolicyStore ActiveStore -Name 'Demo-Orders-In'
if ($null -ne $r) {
    $r | Get-NetFirewallPortFilter
    $r | Get-NetFirewallAddressFilter
    $r | Get-NetFirewallApplicationFilter
    $r | Get-NetFirewallServiceFilter
    $r | Get-NetFirewallInterfaceTypeFilter
}

# 6. Chính sách logging; không tự bật.
Get-NetFirewallProfile -PolicyStore ActiveStore |
    Select-Object Name,LogBlocked,LogFileName
```

Tên `Demo-Orders-In` chỉ minh họa. Host nhiều rules có thể tạo output lớn; ưu tiên lọc mục tiêu và bảo vệ metadata. Nếu tool/netsh/PowerShell khác cần admin, không mượn quyền hoặc vô hiệu policy ngoài quy trình.

### 18.1. Bảng so rule với flow thực

| Điều kiện | Flow thật | Rule minh họa | Khớp? |
|---|---|---|---|
| Direction | Inbound Windows server | Inbound | Có |
| Protocol | TCP | TCP | Có |
| LocalPort | 8443 | 8443 | Có |
| RemoteAddress | 10.10.1.15 | 10.10.2.0/24 | **Không** |
| Profile | Public | Domain | **Không** |
| Program | `C:\Apps\Orders\v2\server.exe` | `C:\Apps\Orders\v1\server.exe` | **Không** |
| Enabled | — | True | Có, nhưng chưa đủ |
| Action | — | Allow | Chỉ có ích khi tất cả conditions phù hợp |

Đây là bảng của **một rule**, chưa phải kết luận toàn bộ firewall: các rules khác, default policy, WFP filters hoặc network security devices vẫn có thể tham gia.

## 19. Từ hiện tượng đến giả thuyết phân biệt

```text
Client không connect được tới Windows service
        |
        v
Có DNS A/AAAA và remote IP/port thực?
        |
        v
Server socket LISTEN đúng IP:port?
        |   \
        |    \-- Không: app binding/startup/port
        v
Packet SYN có tới Windows host trên đúng NIC?
        |   \
        |    \-- Không: route/VPN/cloud/network/capture
        v
NetworkCategory và ActiveStore rules match?
        |   \
        |    \-- Không: profile/app/scope/GPO/MDM
        v
WFP block event hoặc firewall log đúng tuple?
        |   \
        |    \-- Có: map filter/provider/layer
        v
Server có gửi SYN-ACK và client có nhận?
        |   \
        |    \-- Không: outbound WFP/return path/NAT/route
        v
TLS/HTTP/gRPC result, retry và nghiệp vụ có đúng?
```

Không dùng flowchart như máy tự động quy trách nhiệm: có thể đồng thời lỗi app binding và policy, hoặc packet không tới vì cloud SG trong lúc local rule cũng sai. Chọn **phép đo phân biệt hai giả thuyết** thay vì thay nhiều cấu hình một lần.

## 20. Quy trình chẩn đoán có kiểm chứng trong 12 bước

### Bước 1 — Ghi symptom và phạm vi

“Client Wi-Fi guest TCP/8443 tới server `10.30.0.20` timeout, Ethernet domain OK; lỗi từ 09:10 ICT” cụ thể hơn “Windows firewall lỗi”. Ghi hostname, IP family, TCP/UDP, source/dest/port, proxy/VPN, request ID.

### Bước 2 — Xác định endpoint thật

DNS, proxy, remote socket và ứng dụng đang dùng TCP/IPv4, TCP/IPv6 hay UDP/QUIC? Không lấy URL làm 5-tuple khi có HTTP CONNECT/reverse proxy.

### Bước 3 — Xác định process/listener

Ở Windows server: `Get-NetTCPConnection`/`Get-NetUDPEndpoint`, bind address, PID, executable path/service/package. Nếu không listen đúng IP:port, điều tra app trước.

### Bước 4 — Chốt route/interface/namespace

Adapter alias/index, vEthernet/WSL/VPN, cloud SG/NAT, server return route. Bắt đúng interface và điểm nhìn.

### Bước 5 — Xác minh NetworkCategory

Đọc `Get-NetConnectionProfile` theo interface có lỗi, kể cả khi máy domain-joined. Ghi profile tại thời điểm xảy ra lỗi.

### Bước 6 — Đọc effective firewall profile

`Get-NetFirewallProfile -PolicyStore ActiveStore`: Enabled, default inbound/outbound, AllowLocalFirewallRules và logging status.

### Bước 7 — Đọc rules cùng associated filters

Tìm Allow lẫn Block. Đọc Direction, Profile, Program, Service, Protocol, LocalPort, RemotePort, Local/RemoteAddress, interface và security conditions. Không xem một Allow tên đẹp là câu trả lời.

### Bước 8 — Xác minh nguồn policy

GPO, MDM/Intune, local PersistentStore, ActiveStore, WFP providers/EDR. Ghi owner và thời điểm refresh; không sửa local khi bị central policy loại.

### Bước 9 — Ghép logs

Firewall text log và Security 5152/5156/5157 nếu đã có audit, timestamp/5-tuple/process/filter ID/layer. Vắng log không chứng minh allow.

### Bước 10 — Bắt hai điểm khi cần

Client SYN egress, server SYN ingress, server SYN-ACK egress và client reply ingress. Ghi capture loss, NAT mapping, timezone, clock, IP family và interface. Không thu full payload khi chỉ cần handshake.

### Bước 11 — Viết giả thuyết có thể bác bỏ

“Domain-only rule không match Public Wi-Fi” dự đoán interface Public và thiếu allow hiệu lực; nếu server nhận SYN và gửi SYN-ACK, giả thuyết chặn SYN ingress cần xem lại. Một phép đo mới phải thay đổi **mức chắc chắn** chứ không chỉ tăng log.

### Bước 12 — Chuyển fix đúng owner, kiểm lại cả lớp ứng dụng

Chỉ khi có đủ căn cứ mới đề xuất rule hẹp theo program/service/port/source/profile; triển khai qua GPO/MDM/local owner, approval/rollback, positive/negative tests. Đo TCP → TLS → HTTP/gRPC và tác động lên endpoints khác, không chỉ `TcpTestSucceeded=True`.

## 21. Tám tình huống thực hành

### Tình huống A — Máy join domain nhưng Wi-Fi là Public

**Triệu chứng:** Windows Server join domain, rule Allow TCP/8443 chỉ Domain. Sau một đợt thay đổi VPN/NLA, interface nhận packet ở Public; client timeout.

**Bằng chứng cần:** `Get-NetConnectionProfile` đúng adapter/time, ActiveStore Profile, firewall default inbound/log, listener, SYN capture và policy source. Nếu thấy WFP block khớp packet, kết luận profile mismatch được củng cố.

**Không làm:** Tắt Public profile hoặc tự chuyển toàn NIC sang Private chỉ để mở cổng.

### Tình huống B — Program path thay đổi sau nâng cấp

**Triệu chứng:** Service được nâng từ `v1\server.exe` sang `v2\server.exe`; old Allow rule còn path v1. `Get-NetTCPConnection` thấy TCP/8443 LISTEN ở PID của v2.

**Phép thử:** Xem PID→path, AppFilter, ServiceFilter, ActiveStore, Block rules và logs. Path mismatch là lý do old rule không match **nhưng chưa tự chứng minh final DROP** nếu còn rules khác.

**Hướng xử lý:** Đề xuất cập nhật app-scoped rule trong GPO/MDM hoặc owner tương ứng, không mở AnyProgram.

### Tình huống C — Sai port và protocol

**Triệu chứng:** Admin “đã mở port 8443”, nhưng rule là Outbound UDP RemotePort=8443 trên Windows server. Client đang Inbound TCP LocalPort=8443.

**Phép thử:** `Get-NetFirewallRule` + PortFilter/Direction, đối chiếu SYN TCP 5-tuple. Rule đó không áp flow. Đề xuất rule đúng chiều/protocol/port/source nếu policy cho phép, không mở mọi port.

### Tình huống D — Local rule không merge vì GPO

**Triệu chứng:** Rule Allow hiện trong PersistentStore, nhưng không xuất hiện trong ActiveStore. Policy của profile không cho local rule merging.

**Phép thử:** So Local/ActiveStores, `AllowLocalFirewallRules`, `gpresult` và MDM owner; xác minh flow không bị WFP provider khác chặn.

**Kết luận:** Local rule có thể không hiệu lực; tạo thêm local rules không sửa nguồn policy. Chuyển request cho quản trị GPO/MDM.

### Tình huống E — Service chỉ listen loopback

**Triệu chứng:** Trên server `Test-NetConnection 127.0.0.1 -Port 8443` thành công, client LAN tới `10.30.0.20` timeout. Rule Allow trông hợp lệ.

**Bằng chứng:** Listener chỉ `127.0.0.1:8443`. Firewall không làm process tự listen trên NIC. Điều tra app bind/config và reverse proxy cần thiết, không tạo Allow mới.

### Tình huống F — Source IP đổi sau VPN/NAT

**Triệu chứng:** Rule RemoteAddress chỉ cho `10.10.1.0/24`, nhưng request qua VPN tới server có source `10.8.0.25`. LAN client OK, remote client timeout.

**Phép thử:** Capture tại server IP sau translation, NAT session mapping, AddressFilter và đúng profile. Nếu có WFP DROP khớp, mới quy policy; không sửa RemoteAddress=Any.

### Tình huống G — WSL2/Hyper-V có thêm lớp mạng

**Triệu chứng:** API trong Linux WSL2 listen port 8080; host Windows Allow TCP/8080 nhưng LAN client không vào được.

**Phép thử:** Xác minh WSL networking mode (NAT/mirrored), guest listener IP, host vEthernet, forwarding/NAT, guest firewall, host WFP, capture hai phía. Rule Windows đơn lẻ không chắc chuyển traffic vào guest. Không tự tạo portproxy khi chưa biết topology.

### Tình huống H — SYN-ACK không về client

**Triệu chứng:** Server thấy SYN đến, có listener và gửi SYN-ACK; client chỉ retransmit SYN. Không có deny log Windows Firewall.

**Phân tích:** Không có bằng chứng mạnh để quy inbound Windows Firewall chặn toàn bộ SYN nếu server đã tạo reply, nhưng phải xác minh capture point và outgoing WFP. Kiểm server return route, VPN/cloud SG/firewall state và client ingress.

**Kết luận:** Ưu tiên kiểm đường về, không mở toàn bộ inbound rule hoặc kết luận Windows Firewall hoàn toàn vô can khi chưa đo đủ.

## 22. Case study đầy đủ: Domain-only rule trên interface Public

Một máy Windows Server có hai adapters: Ethernet domain và Wi-Fi guest. Service HTTPS TCP/8443 listen trên IPv4 wildcard. Client qua Ethernet được HTTP 200; client qua Wi-Fi báo TCP timeout.

### 22.1. Bảng bằng chứng minh họa

| Bằng chứng | Kết quả | Ý nghĩa |
|---|---|---|
| Server listener | `0.0.0.0:8443 LISTEN`, PID/path đúng | Không phải chỉ listen loopback |
| Ethernet profile | DomainAuthenticated | Rule Domain-only có thể match |
| Wi-Fi profile | Public | Domain-only rule không match |
| ActiveStore inbound Allow | TCP LocalPort=8443, Program đúng, Profile Domain | Không mở Wi-Fi/Public |
| Public DefaultInboundAction | Block | Không có allow phù hợp có thể block |
| Wi-Fi ingress PCAP | Có SYN từ source thực | Packet tới host observation point |
| Firewall log | DROP TCP cùng tuple/time, đã kiểm clock | Bằng chứng chặn cần map owner |
| Client PCAP | SYN + retransmissions, không SYN-ACK | TCP không hoàn tất |

### 22.2. Tách cấp độ kết luận

**Observed:** Wi-Fi Public, rule chỉ Domain, Public default inbound Block, có SYN tại server và một log DROP khớp tuple/timing.

**Inferred có căn cứ mạnh:** Windows Firewall policy tại interface Public có thể đang từ chối inbound connection này.

**Cần xác nhận:** Log/action đến từ WFP filter/provider nào, có GPO/MDM bắt buộc không, guest client có được phép truy cập API hay bị deny by design?

### 22.3. Kiểm thử sau thay đổi được phê duyệt

Một policy hẹp nếu được security owner chấp thuận cần giới hạn **app/service, TCP local port, source CIDR và profile thích hợp**. Xác minh từ client được phép TCP/TLS/HTTP đều thành công, và client ngoài phạm vi **vẫn không được truy cập**. Kiểm rule còn hiệu lực sau GPO/MDM refresh; không chỉ test một port.

## 23. Mẫu biên bản Windows Firewall troubleshooting

Dữ liệu trong mẫu chỉ để học, không phải incident thực:

```text
INCIDENT ID          : WIN-FW-DEMO-006
Service              : Orders API / HTTPS tcp/8443
Time window          : 2026-12-08 09:10–09:25 ICT (UTC+07:00)
Client/source        : 10.10.1.15:51500
Server/destination   : 10.30.0.20:8443 TCP/IPv4
Proxy/VPN/NAT        : Đã xác minh path; không suy từ URL
Windows OS           : Version/build điền theo host thực
Server process       : PID/path/service đã được xác minh
Listener             : 0.0.0.0:8443
Inbound interface    : Wi-Fi, ifIndex thực cần ghi
NetworkCategory      : Public tại thời điểm lỗi
Profile policy       : Public Enabled=True, DefaultInboundAction=Block
Allow rule           : Domain-only; không match Public
Block rule           : Chưa xác định explicit rule cụ thể
Policy source        : GPO/MDM/Local; source thực cần xác nhận
Local rule merge     : Đã đọc từ ActiveStore
Address/port filters : TCP LocalPort=8443, RemoteAddress theo policy
Client capture       : SYN + retransmission
Server capture       : SYN ingress, SYN-ACK chưa thấy
Firewall log         : DROP cùng tuple/time nếu có; ghi thiếu log nếu không
Security WFP event   : ID/filter/layer nếu auditing đã bật
Other WFP providers  : Chưa được kiểm chứng
Return path          : Chưa đủ bằng chứng nếu chưa bắt chiều về
Observed             : Profile/rule mismatch và SYN tới interface
Inferred             : Host firewall có thể chặn inbound flow
Unknown              : WFP filter/provider cuối, policy owner
Next test            : Log/5157 filter mapping, hai điểm capture, ActiveStore
Proposed action      : Owner duyệt rule app-scoped theo profile/source thực
Not performed        : Không tắt firewall, không đổi Public->Private tùy tiện
After-fix verification: TCP/TLS/HTTP OK + negative test khác scope
Privacy/retention    : Chỉ dữ liệu cần thiết, ACL và thời hạn theo chính sách
```

### 23.1. Cách phát biểu kết luận đúng mức

| Cấp | Ví dụ có thể bảo vệ | Không nên nói |
|---|---|---|
| **Observed** | “Rule Domain-only trong ActiveStore không match Wi-Fi Public.” | “Chắc chắn toàn host drop SYN.” |
| **Inferred** | “DefaultInbound Block và thiếu allow thích hợp khiến host policy đáng nghi.” | “Chính rule có tên X là nguyên nhân” khi chưa map WFP |
| **Confirmed** | “Log/WFP filter ID, PCAP và tuple/time xác nhận drop tại host, policy source đã xác minh.” | “Không cần đo đường về và TLS” |

### 23.2. Checklist bàn giao cho owner

```text
[ ] Affected process/service/package, actual executable path/PID
[ ] Source/destination IP:port, TCP/UDP, IPv4/IPv6, proxy/VPN
[ ] Interface alias/index và NetworkCategory tại thời điểm lỗi
[ ] ActiveStore firewall profile và default inbound/outbound policy
[ ] Rule action/direction/profile + associated filters
[ ] Local/PersistentStore vs ActiveStore, GPO/MDM merge policy
[ ] Listener LocalAddress và server return route
[ ] Firewall text log, 5152/5156/5157 và filter/provider nếu có
[ ] Client/server packet captures, timestamp, NAT, capture loss
[ ] Proposed least-privilege change, approval, rollback, negative test
```

## 24. Những sai lầm phổ biến

- **“Windows đã join domain nên profile chắc Domain.”** Mỗi network connection có NetworkCategory riêng.
- **“Đã thấy Allow 8443 thì host phải reachable.”** Rule còn profile, program, protocol, port, source, interface và security filters.
- **“Windows Firewall và WFP là một danh sách.”** WFP có nhiều providers/callouts ngoài GUI rules.
- **“Allow luôn thắng Block vì Allow cụ thể hơn.”** Có action precedence và policy exceptions; phải so điều kiện match.
- **“Block rule nào cũng áp mọi connection.”** Cần match flow/protocol/profile/identity.
- **“Rule ở PersistentStore nghĩa đã hiệu lực.”** Local merge có thể bị GPO/MDM giới hạn.
- **“GPO là nguồn duy nhất của mọi policy.”** MDM/endpoint agent còn có thể tham gia.
- **“Tên rule đẹp nghĩa program thực đang được phép.”** Executable path/service/package có thể khác.
- **“Get-NetFirewallRule cho LocalPort ngay trên rule.”** Phải xem associated PortFilter.
- **“RemotePort=8443 inbound là mở server port 8443.”** Thường cần LocalPort=8443.
- **“Outbound Allow 443 trên server mở inbound HTTPS.”** Sai direction/local-vs-remote.
- **“TCP/443 Allow là HTTP/3 Allow.”** QUIC dùng UDP.
- **“Ping fail nghĩa TCP fail.”** ICMP có rules/path khác.
- **“Không có 5157 nên firewall không chặn.”** Audit/logging có thể disabled.
- **“Có WFP 5157 chắc là GUI rule MyApp.”** Cần xác minh filter ID/provider/layer.
- **“Chỉ listen 127.0.0.1 vẫn được truy cập từ LAN nếu mở firewall.”** Rule không thay TCP bind.
- **“IPv4 wildcard chứng minh IPv6 listener.”** Cần kiểm riêng IPv6.
- **“DNS A OK là AAAA/IPv6 cũng OK.”** Dual-stack có hai paths khác.
- **“Windows server luôn thấy IP gốc client.”** NAT/proxy có thể đổi source.
- **“Host firewall rule phản ánh guest Linux/WSL2 firewall.”** Host và guest có network stacks khác.
- **“SYN tới server, không thấy SYN-ACK chắc là Windows Firewall.”** Còn listener, WFP khác, stack, capture và route.
- **“Server phát SYN-ACK thì client chắc nhận.”** Return path có thể drop.
- **“Test-NetConnection true nghĩa HTTPS/gRPC nghiệp vụ OK.”** Chỉ cho thấy TCP connect test thành công.
- **“HTTP 403/502 nghĩa Windows Firewall drop TCP.”** Đó là HTTP response từ application/gateway.
- **“Đổi Public→Private để thử là vô hại.”** Có thể mở rules khác và sai security posture.
- **“Tắt firewall là phép thử nhanh nhất.”** Gây rủi ro, che nguyên nhân và làm thay đổi hiện trường.
- **“Tạo Any/Any Allow cho chắc.”** Quá rộng, có thể vi phạm chính sách và không chữa lỗi thật.
- **“Gửi raw PCAP, ActiveStore dump cho vendor luôn an toàn.”** Có thể lộ credentials, topology và user traffic.

## 25. Bài tập tự đánh giá

### Bài tập 1 — Domain-joined nhưng Public

Máy đã join domain, `Get-NetConnectionProfile` cho thấy Wi-Fi Public. Inbound rule chỉ Domain. Rule chắc chắn match SYN tới Wi-Fi chứ?

**Đáp án:** Không. Domain membership khác NetworkCategory của interface. Cần profile thực lúc packet vào, ActiveStore rules và WFP evidence.

### Bài tập 2 — Sai direction/port

Windows server nghe TCP/8443, firewall có Outbound UDP RemotePort=8443. Rule đó mở inbound TCP/8443 không?

**Đáp án:** Không. Cần đánh giá Inbound TCP LocalPort=8443 theo application/profile/source thích hợp. Đó là hai flows khác nhau.

### Bài tập 3 — Program path

Rule Program trỏ `C:\Apps\v1\server.exe`; listener PID chạy `C:\Apps\v2\server.exe`. Có thể nói gì?

**Đáp án:** Rule v1 có thể không match process v2. Xem AppFilter và path thực, nhưng còn phải đọc rules khác trước khi nói host đã drop.

### Bài tập 4 — Local rule merge

Local Allow có trong PersistentStore, không có trong ActiveStore; chính sách không merge local rules. Bạn nên làm gì?

**Đáp án:** Chuyển yêu cầu đến owner GPO/MDM, xác minh desired state và tạo rule qua nguồn quản lý đúng. Không lặp lại thay local.

### Bài tập 5 — Không có listener

`Get-NetTCPConnection -LocalPort 8443 -State Listen` rỗng. Firewall chắc chắn chặn?

**Đáp án:** Không. Kiểm application process/binding/port thực trước. Firewall không tạo socket.

### Bài tập 6 — Chỉ listen loopback

Server chỉ LISTEN `127.0.0.1:8443` nhưng client gọi `10.30.0.20:8443`. Mở inbound Allow rộng có giải quyết không?

**Đáp án:** Không trực tiếp. Cần app bind tới địa chỉ phù hợp hoặc thiết kế proxy được phép, sau đó mới đánh giá firewall.

### Bài tập 7 — Hai NIC hai profiles

Ethernet Domain, Wi-Fi Public; request đến Wi-Fi. Dùng profile nào để kiểm Rule?

**Đáp án:** Public của interface Wi-Fi thực nhận packet, xác minh qua adapter/route/capture.

### Bài tập 8 — Không thấy WFP event

Không có 5157 và không có firewall DROP log. Có chứng minh allow không?

**Đáp án:** Không. Có thể auditing/logging disabled hoặc packet bị chặn ở network, WFP callout khác; cần PCAP và policy.

### Bài tập 9 — Event 5157

Security log 5157 khớp 5-tuple/timestamp. Có thể gán ngay cho một Windows Firewall Allow rule trong GUI không?

**Đáp án:** Không. Đây là WFP blocked connection event; cần filter ID/layer/provider mapping, không tự quy rule.

### Bài tập 10 — IPv4 OK, IPv6 timeout

TCP IPv4 thành công, IPv6 timeout cùng hostname. Kiểm gì?

**Đáp án:** Listener IPv6, route/source, firewall profiles/address filters, VPN/cloud policy, capture TCP/IPv6 và đường về. IPv4 success không chứng minh IPv6.

### Bài tập 11 — HTTP/3

Chỉ cho TCP/443 nhưng browser thử QUIC/UDP 443. Rule có mở HTTP/3 không?

**Đáp án:** Không. Xác định transport thực và UDP rule/path, fallback HTTP/2, không suy từ URL HTTPS.

### Bài tập 12 — Source sau NAT

Rule chỉ `RemoteAddress=10.10.1.0/24`; server thấy source `10.8.0.25` do VPN NAT. Rule chắc match không?

**Đáp án:** Không mặc định. Cần xem source ở điểm Windows và NAT mapping, không đổi thành Any tùy tiện.

### Bài tập 13 — Allow và Block

Có Allow TCP/8443 và explicit Block cùng program/profile/source. Có thể bỏ qua Block vì Allow “cụ thể hơn” không?

**Đáp án:** Không. Đọc match conditions, precedence, policy exceptions và WFP decision. Explicit Block thường ưu tiên với rules thông thường.

### Bài tập 14 — WSL2 không vào LAN

Service trong WSL2 listen 0.0.0.0:8080, Windows host Allow inbound 8080 nhưng LAN không vào. Cần gì?

**Đáp án:** Kiểm WSL2 network mode, host/guest IP, virtual switch/NAT/forwarding, guest firewall, host WFP và hai điểm capture. Host Allow chưa bảo đảm tới guest.

### Bài tập 15 — TCP thành công, TLS mismatch

`Test-NetConnection -Port 443` true, app báo certificate hostname mismatch. Firewall có phải chỗ sửa trước không?

**Đáp án:** Không. Kiểm TLS SNI/hostname/certificate chain và endpoint selection. TCP đã hoàn tất trong phép thử.

### Bài tập 16 — SYN-ACK mất

Server có SYN và gửi SYN-ACK, client không nhận. Có được nói chắc Windows inbound rule làm rơi SYN không?

**Đáp án:** Không; cần xem điểm capture/WFP output và đường reply. Ưu tiên return path/NAT/VPN/cloud firewall.

### Bài tập 17 — GPO refresh

Local Allow biến mất khỏi effective policy sau GPO refresh. Tạo lại bằng local admin nhiều lần là fix đúng chứ?

**Đáp án:** Không. Xác định policy owner/merge settings, sửa nguồn GPO/MDM được duyệt và kiểm hiệu lực sau refresh.

### Bài tập 18 — Chia sẻ log và PCAP

Vendor chỉ cần biết SYN tới Windows host chưa. Có nên gửi full PCAP chứa HTTPS payload và toàn bộ ruleset không?

**Đáp án:** Không mặc định. Chọn TCP metadata, timeline và logs đã giảm dữ liệu, hạn chế scope, có phê duyệt và bảo vệ dữ liệu nhạy cảm.

---

**Kết luận:** Để **kiểm tra Windows Firewall, profile mạng và chính sách theo ứng dụng**, hãy đi theo chuỗi **symptom → DNS/endpoint thực → route/interface → NetworkCategory → ActiveStore firewall policy → associated rule filters → program/service listener → WFP/provider/GPO/MDM → logs và packet capture hai chiều → TCP/TLS/HTTP/gRPC**. Chỉ thay đổi policy qua đúng owner với phạm vi tối thiểu, approval, rollback và kiểm chứng cả kết quả nghiệp vụ. Không sửa cấu hình mạng theo phỏng đoán.



