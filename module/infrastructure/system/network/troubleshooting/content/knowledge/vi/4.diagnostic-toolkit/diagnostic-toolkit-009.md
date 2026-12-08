# Dùng Test-NetConnection để kiểm tra TCP và lựa chọn tuyến trên Windows

Khi người dùng báo “máy Windows không vào được API”, việc thay DNS, tắt firewall hoặc ngắt VPN ngay có thể làm mất dấu nguyên nhân. Trước tiên cần trả lời ba câu hỏi khác nhau: **tên đích được phân giải thành IP nào; Windows định gửi gói qua interface, IP nguồn và tuyến nào; kết nối TCP đến IP/cổng ấy có thành công không?** Cmdlet `Test-NetConnection` hỗ trợ thu thập bằng chứng, nhưng phải dùng đúng chế độ và đọc kết quả trong giới hạn của nó.

Đây là bài thuộc chương **Bộ công cụ** của module `NETWORK_TROUBLESHOOTING`. Mục tiêu là rèn cách khoanh vùng lỗi DNS, IP, routing, TCP, TLS và HTTP bằng phép đo, gói tin và log, thay vì sửa cấu hình theo phỏng đoán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Kiểm tra TCP tới hostname hoặc IP/cổng cụ thể bằng `Test-NetConnection -Port`.
- Diễn giải `RemoteAddress`, `SourceAddress`, `InterfaceAlias`, `TcpTestSucceeded` và `PingSucceeded`.
- Quan sát quyết định chọn interface, địa chỉ nguồn và route với `-DiagnoseRouting`; phân biệt phép chẩn đoán tuyến với thử TCP thực tế.
- Đối chiếu kết quả với DNS, bảng định tuyến IPv4/IPv6, trạng thái adapter và dấu vết gói tin trên Windows.
- Xây dựng kết luận có thể kiểm chứng khi Wi-Fi, VPN, firewall hoặc backend cùng có khả năng gây lỗi.

## 2. Phạm vi và các chế độ của Test-NetConnection

`Test-NetConnection` là cmdlet PowerShell thuộc module `NetTCPIP` trên nhiều phiên bản Windows hiện đại. Nó có những chế độ hữu ích sau:

| Chế độ | Lệnh ví dụ | Trả lời câu hỏi | Không chứng minh |
| --- | --- | --- | --- |
| Kiểm tra cơ bản | `Test-NetConnection api.example.test` | DNS/ICMP tới đích diễn ra thế nào? | TCP/443 hay HTTPS có dùng được không |
| Kiểm tra TCP | `Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed` | TCP tới IP và port đã chọn có bắt tay được không? | TLS, chứng chỉ, HTTP, backend nghiệp vụ |
| Chẩn đoán tuyến | `Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed` | Windows dự định dùng IP nguồn, interface và route nào? | Gói đã đi hết tuyến và TCP có thành công |
| TCP kết quả ngắn | `Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Quiet` | Phép thử TCP thành công hay thất bại? | Nguyên nhân cụ thể khi thất bại |

**Điểm bắt buộc nhớ:** tham số `-Port` và `-DiagnoseRouting` thuộc **các bộ tham số khác nhau**, vì vậy không dùng chúng chung một lệnh. Cần chạy **hai phép thử riêng tới cùng IP**. Các tham số `-ConstrainInterface` và `-ConstrainSourceAddress` cũng thuộc chế độ chẩn đoán route; chúng không ép phép thử TCP ở chế độ `-Port` chạy qua một interface nhất định.

Thông tin đầu ra có thể khác giữa các phiên bản Windows, tùy adapter, IPv4/IPv6 và tình trạng kết nối. Ví dụ trong bài là kết quả **minh họa, đã rút gọn**.

## 3. Tình huống xuyên suốt: laptop có Wi-Fi và VPN

Ứng dụng trên laptop Windows cần gọi `https://api.example.test/v1/orders`. Laptop vừa kết nối Wi-Fi công ty vừa bật VPN, và yêu cầu thỉnh thoảng bị timeout.

| Thành phần | Giá trị ví dụ | Vai trò |
| --- | --- | --- |
| Wi-Fi | IP `192.168.40.27/24`, interface index `14` | Mạng LAN, gateway `192.168.40.1` |
| VPN | IP `10.8.0.27/24`, interface index `42` | Tunnel có thể mang route riêng tới API |
| Hostname đích | `api.example.test` | Tên ứng dụng gọi |
| IP đích trong lab | `203.0.113.20` | IP được DNS trả về ở tình huống này |
| Dịch vụ | TCP `443` | Cổng HTTPS cần kiểm tra |

Tên miền `.test` và dải `203.0.113.0/24` chỉ dành cho tài liệu. Chúng **không phải hệ thống Internet công cộng có thể kiểm tra trực tiếp**. Nếu muốn chạy lệnh, thay bằng tên/IP lab hoặc dịch vụ được phép đo; luôn lấy interface index trên máy thực, không sao chép số `14` hay `42` như giá trị cố định.

Giả sử có default route qua Wi-Fi, nhưng VPN thêm route `203.0.113.0/24`. Windows có thể chọn VPN để đi tới `203.0.113.20` dù trình duyệt vẫn vào các trang Internet khác qua Wi-Fi. Đó là lý do cần đo đường đi **đúng với đích đang lỗi**.

~~~mermaid
flowchart LR
    A["Tiến trình Windows"] --> B["DNS chọn IP đích"]
    B --> C{"Chọn tuyến cho IP đích"}
    C -->|"Default route"| W["Wi-Fi, IP nguồn LAN"]
    C -->|"Route riêng"| V["VPN, IP nguồn tunnel"]
    W --> D["Thử TCP đến đích:443"]
    V --> D
    D -->|"Thành công"| E["Kiểm tra TLS và HTTP"]
    D -->|"Thất bại"| F["Capture, ACL, listener, đường về"]
~~~

## 4. Kiểm tra DNS và TCP tại máy nguồn

### 4.1. Xác định đích và môi trường thực của tiến trình

Ghi lại URL, hostname, cổng, thời điểm có múi giờ, máy/VM/container chạy ứng dụng, adapter, trạng thái VPN và HTTP proxy nếu có. PowerShell chạy trên host có thể không đại diện cho ứng dụng ở container, VM hoặc ứng dụng được cấu hình forward proxy.

~~~powershell
# Xem trả lời DNS cho cả hai họ địa chỉ
Resolve-DnsName api.example.test -Type A
Resolve-DnsName api.example.test -Type AAAA

# Xem địa chỉ, interface và default gateway
Get-NetIPConfiguration

# Ghi mốc thời gian để đối chiếu log
Get-Date -Format o
~~~

Kết quả `Resolve-DnsName` là câu trả lời của phép thử tại thời điểm chạy; tiến trình lỗi có thể dùng cache, file hosts, DNS riêng hoặc chọn địa chỉ IPv6 thay vì IPv4. Khi có nhiều IP, đừng mặc định kết quả đầu tiên là đích thực mà ứng dụng đã chọn.

### 4.2. Thử TCP với hostname và đọc từng trường

~~~powershell
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed
~~~

Đầu ra **minh họa**, các trường hiển thị tùy phiên bản:

~~~text
ComputerName     : api.example.test
RemoteAddress    : 203.0.113.20
RemotePort       : 443
InterfaceAlias   : VPN
SourceAddress    : 10.8.0.27
PingSucceeded    : False
TcpTestSucceeded : True
~~~

Diễn giải:

- `RemoteAddress` là IP mà lần thử TCP sử dụng; `RemotePort` là cổng đích.
- `SourceAddress` là IP nguồn được máy khách chọn; `InterfaceAlias` gợi ý adapter được dùng. NAT ở các hop sau có thể thay IP/cổng khi server nhìn thấy.
- `TcpTestSucceeded : True` chứng minh bắt tay TCP đến **IP/cổng ấy, tại thời điểm ấy** thành công. Nó **chưa** chứng minh chứng chỉ TLS đúng, đường dẫn HTTP đúng, backend khỏe hay nghiệp vụ thành công.
- `PingSucceeded : False` có thể xuất hiện đồng thời với `TcpTestSucceeded : True` vì phép thử ping dùng ICMP còn kết nối dịch vụ dùng TCP.
- `TcpTestSucceeded : False` chỉ chứng minh phép thử không thiết lập TCP được. Chưa thể kết luận firewall chặn, cổng không có listener, máy chủ tắt hay mất route chiều về nếu thiếu bằng chứng khác.

Để cô lập DNS khỏi TCP, hãy thử IP literal đã xác định:

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Detailed
~~~

Phép thử tới IP không cần phân giải hostname của tham số đích, nhưng cũng **không kiểm tra** hostname TLS/SNI hay HTTP Host. Nếu hostname lỗi còn IP thành công, cần so `RemoteAddress` thực tế, lựa chọn IPv4/IPv6, DNS và proxy trước khi kết luận DNS sai.

Chế độ Quiet hữu ích trong script sàng lọc:

~~~powershell
$tcpOK = Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Quiet
if ($tcpOK) {
    'TCP connect succeeded'
} else {
    'TCP connect failed; collect detailed diagnostics'
}
~~~

Giá trị Boolean không cho biết **chặng nào** đã làm hỏng kết nối. Khi có lỗi, dùng `-InformationLevel Detailed`, log thiết bị và capture để đi sâu.

## 5. Windows định chọn route nào?

### 5.1. Chạy DiagnoseRouting tới cùng IP

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed
~~~

Ví dụ kết quả rút gọn nếu hệ thống chọn VPN:

~~~text
RemoteAddress             : 203.0.113.20
SelectedSourceAddress     : 10.8.0.27
OutgoingInterfaceIndex    : 42
SelectedNetRoute          : ... DestinationPrefix : 203.0.113.0/24 ...
RouteDiagnosticsSucceeded : True
~~~

`SelectedNetRoute` có thể được PowerShell hiển thị thành đối tượng nhiều dòng, kèm `DestinationPrefix`, `NextHop`, `InterfaceIndex` và các metric. Cần phân biệt:

| Thuộc tính | Cho biết | Không cho biết |
| --- | --- | --- |
| `SelectedSourceAddress` | IP nguồn được chọn theo chẩn đoán | Server sẽ nhìn thấy đúng IP đó sau NAT |
| `OutgoingInterfaceIndex` | Index giao diện dự kiến gửi | Gói sẽ qua được gateway hoặc VPN |
| `SelectedNetRoute` | Tuyến phù hợp được chọn | Đường đi hai chiều hoạt động hết các hop |
| `RouteDiagnosticsSucceeded` | Bộ chẩn đoán lựa chọn tuyến thành công | TCP đến đích đã thành công |

Nếu TCP thử với hostname nhưng route chẩn đoán tới IP khác, hai kết quả không thể đối chiếu trực tiếp. Hãy lấy `RemoteAddress` của phép thử TCP và dùng **chính IP đó** cho `-DiagnoseRouting`, trong cùng trạng thái mạng/VPN.

### 5.2. Đối chiếu interface và bảng route

~~~powershell
# Xác nhận index, trạng thái và metric adapter IPv4
Get-NetIPInterface -AddressFamily IPv4 |
    Select-Object ifIndex, InterfaceAlias, ConnectionState, InterfaceMetric |
    Format-Table -AutoSize

# Xem prefix, next hop, interface và metric tuyến
Get-NetRoute -AddressFamily IPv4 |
    Select-Object DestinationPrefix, NextHop, InterfaceIndex, RouteMetric |
    Format-Table -AutoSize

# Bảng route IPv4 kiểu truyền thống
route print -4
~~~

Giả sử có hai route:

| Route | Interface | Hệ quả đối với `203.0.113.20` |
| --- | --- | --- |
| `0.0.0.0/0` qua gateway Wi-Fi `192.168.40.1` | Index `14` | Route mặc định; chỉ áp dụng khi không có route phù hợp hơn |
| `203.0.113.0/24` qua VPN | Index `42` | Khớp prefix dài hơn nên được ưu tiên trong trường hợp thông thường |

Quy tắc cơ bản là **độ dài prefix khớp lớn nhất** được ưu tiên, rồi mới xem metric hiệu dụng và các yếu tố chọn tuyến khác giữa ứng viên tương đương. Route metric và interface metric đều có thể ảnh hưởng. Vì vậy, default route metric 10 không nhất thiết thắng route `/24` metric 100. Cần quan sát `SelectedNetRoute` để biết máy đã chọn gì.

Các lưu ý quan trọng:

- Adapter báo “Connected” chỉ chứng minh trạng thái kết nối cục bộ, không chứng minh đích ứng dụng reachable.
- Route `On-link` thể hiện đích được xem là đi trực tiếp qua interface; trên VPN/tunnel, cách biểu diễn next hop có thể khác Ethernet.
- Nếu kết nối thực dùng IPv6, xem `Get-NetRoute -AddressFamily IPv6`. `route print -4` không phản ánh tuyến IPv6.
- Route policy, split-tunnel VPN, interface/compartment, địa chỉ nguồn bị bind và môi trường của VM/container có thể làm lựa chọn tuyến khác dự đoán thông thường.

### 5.3. Hỏi chẩn đoán tuyến khi ràng buộc interface hoặc IP nguồn

Sau khi lấy đúng index trên máy, có thể chạy:

~~~powershell
# Chỉ chẩn đoán tuyến nếu giới hạn ở interface VPN index 42
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -ConstrainInterface 42 -InformationLevel Detailed

# Chỉ chẩn đoán tuyến nếu giới hạn ở địa chỉ nguồn VPN
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -ConstrainSourceAddress 10.8.0.27 -InformationLevel Detailed
~~~

Các tham số ràng buộc này hỗ trợ nghiên cứu giả thuyết về route và source selection, **không cấu hình lại Windows**. Nếu bộ chẩn đoán không tìm được route với điều kiện mong muốn, cần xem chính sách route/interface. Tuy nhiên, kể cả chẩn đoán thành công, vẫn phải thử kết nối TCP riêng và xác minh gói tin/thiết bị trung gian khi xảy ra lỗi. Không suy ra “ép TCP đi qua VPN” từ `-ConstrainInterface` vì nó không đi cùng `-Port`.

## 6. Ghép bằng chứng TCP và route

Lấy hai phép đo trong cùng điều kiện:

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed
~~~

| Quan sát | Kết luận có cơ sở | Phép đo tiếp theo |
| --- | --- | --- |
| TCP `True`, IP nguồn/tuyến như dự kiến | TCP đến đích hoạt động tại thời điểm thử | Nếu ứng dụng lỗi, kiểm tra TLS, HTTP và backend |
| Ping `False`, TCP `True` | ICMP không đáp nhưng TCP vẫn kết nối được | Không dùng kết quả ping làm chứng cứ HTTPS hỏng |
| TCP `False`, route chọn VPN ngoài dự kiến | Tuyến bị chọn khác với giả thuyết; chưa chứng minh VPN chặn | Xem VPN policy, capture SYN, log thiết bị và đường về |
| TCP `False`, route có vẻ đúng | Local route chọn được nhưng kết nối không mở được | Capture phía nguồn/đích, kiểm tra ACL, RST, listener và NAT |
| IP literal TCP `True`, hostname TCP `False` | Có thể khác IP được chọn, IPv6, DNS hoặc proxy | So `RemoteAddress`, A/AAAA, proxy, thời điểm |
| TCP `True`, HTTPS báo lỗi certificate | TCP thành công, TLS/định danh có vấn đề | Kiểm tra hostname, SNI, chuỗi CA, thời hạn chứng chỉ |
| TCP `True`, HTTP `502` hoặc `504` | Đã nối TCP tới endpoint; proxy/upstream có thể gặp lỗi | Đối chiếu request ID, log gateway/proxy và backend |

Hãy ghi thời điểm chính xác: nếu VPN bật/tắt hoặc DHCP thay đổi giữa hai lần đo, kết quả route và TCP có thể phản ánh **hai trạng thái mạng khác nhau**.

~~~mermaid
flowchart TD
    A["Ứng dụng báo kết nối lỗi"] --> B["Xác minh hostname, IP, cổng"]
    B --> C{"TCP/port thành công?"}
    C -->|"Có"| D["Kiểm tra TLS, HTTP, proxy, log ứng dụng"]
    C -->|"Không"| E["DiagnoseRouting cùng IP đích"]
    E --> F{"Route và IP nguồn đúng kỳ vọng?"}
    F -->|"Không"| G["Đối chiếu VPN, route, interface, policy"]
    F -->|"Có"| H["Capture SYN/SYN-ACK, kiểm tra ACL, listener, chiều về"]
    G --> H
    H --> I["Kết luận tại ranh giới lỗi có bằng chứng"]
~~~

## 7. Ba tình huống thực tế

### Tình huống A — Ping thất bại, TCP/443 thành công

Kết quả ghi `PingSucceeded=False` nhưng `TcpTestSucceeded=True`. Đích có thể không trả lời ICMP nhưng vẫn nhận TCP. Nếu người dùng không mở được API, tiếp tục xem TLS và HTTP:

~~~powershell
curl.exe -v -o NUL https://api.example.test/v1/orders
~~~

Trên Windows, `curl.exe` gọi đúng chương trình curl, tránh nhầm alias `curl` của một số phiên bản Windows PowerShell. Kiểm tra thông tin IP đã kết nối, chứng chỉ và mã HTTP. Với API nhạy cảm, chọn phương thức/đối tượng kiểm tra phù hợp; phép thử minh họa ở trên dùng GET. **Không bỏ xác minh chứng chỉ** chỉ để vượt qua lỗi TLS.

### Tình huống B — API timeout sau khi bật VPN

Trước khi bật VPN, TCP/443 thành công qua Wi-Fi. Sau khi bật VPN, `-DiagnoseRouting` chọn index 42 và nguồn `10.8.0.27`, đồng thời TCP chuyển thành `False`. Điều đã có bằng chứng: route được chọn thay đổi cùng thời điểm kết nối TCP thất bại. Chưa thể chỉ ra VPN/firewall là thủ phạm nếu thiếu quan sát gói.

~~~powershell
Get-NetIPInterface -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4 |
    Where-Object { $_.DestinationPrefix -in @('0.0.0.0/0', '203.0.113.0/24') }
route print -4
~~~

Tiếp tục thu thập capture phía laptop, gateway VPN hoặc VIP nếu được cấp quyền. Nếu chỉ thấy SYN rời laptop mà không có SYN-ACK, phải kiểm tra liệu SYN có tới điểm nhận và phản hồi có đường về không. Nếu thấy RST, cần nhận diện endpoint/thiết bị nào gửi reset. Mãi đến khi log ACL/capture xác định rõ điểm chặn mới đề xuất thay đổi policy.

### Tình huống C — Hai máy cùng văn phòng cho kết quả khác nhau

Máy A và B đều phân giải hostname thành `203.0.113.20`. TCP trên A thành công, B thất bại. Cả hai có route qua Wi-Fi nhưng IP nguồn hoặc VLAN khác. Không nên kết luận “dịch vụ down” khi A đã có TCP thành công.

Ghi lại IP nguồn, interface, subnet, VPN/proxy và thời gian trên từng máy. Quan sát kết nối TCP đang tồn tại trên B khi có lưu lượng:

~~~powershell
Get-NetTCPConnection -RemoteAddress 203.0.113.20 -RemotePort 443 |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
~~~

Cmdlet `Get-NetTCPConnection` chỉ cho biết các socket **đang có tại thời điểm chạy**. Không thấy dòng nào không chứng minh TCP SYN chưa từng được gửi, vì kết nối thất bại hoặc đã đóng có thể biến mất rất nhanh. Hãy dùng công cụ bắt gói phù hợp (Wireshark, Packet Monitor hoặc giải pháp đã được cấp quyền), rồi so SYN, SYN-ACK, RST và retransmission với log firewall/server.

## 8. Thu thập một biên bản có thể lặp lại

Đoạn PowerShell sau chạy hai phép thử đến đúng một IP và tóm tắt những trường hữu ích. Nó **không chỉnh route, DNS hay firewall**:

~~~powershell
$destination = '203.0.113.20'   # Thay bằng IP dịch vụ được phép kiểm tra
$port = 443
$measuredAt = Get-Date -Format o

$tcp = Test-NetConnection -ComputerName $destination -Port $port -InformationLevel Detailed
$routeDecision = Test-NetConnection -ComputerName $destination -DiagnoseRouting -InformationLevel Detailed

[pscustomobject]@{
    MeasuredAt                  = $measuredAt
    Target                      = ('{0}:{1}' -f $destination, $port)
    TcpTestSucceeded            = $tcp.TcpTestSucceeded
    RemoteAddress               = $tcp.RemoteAddress
    TcpSourceAddress            = $tcp.SourceAddress
    TcpInterfaceAlias           = $tcp.InterfaceAlias
    RouteDiagnosticsSucceeded   = $routeDecision.RouteDiagnosticsSucceeded
    RouteSourceAddress          = $routeDecision.SelectedSourceAddress
    RouteInterfaceIndex         = $routeDecision.OutgoingInterfaceIndex
    SelectedNetRoute            = $routeDecision.SelectedNetRoute
} | Format-List
~~~

Để giải quyết ticket, bổ sung: ứng dụng/tiến trình được đo, hostname và DNS A/AAAA, IP thực tế được ứng dụng dùng, mạng/VPN/proxy, bản tin lỗi, thời gian và múi giờ, request ID, bằng chứng log/capture nếu có. Khi DNS có nhiều IP hoặc kết nối tự retry, đo riêng từng IP thay vì trộn kết quả.

### Ví dụ ghi kết luận

> **Triệu chứng:** Laptop B gọi `https://api.example.test/v1/orders` bị timeout từ 09:25 +07:00; laptop A thành công.
>
> **Đã quan sát:** B phân giải hostname thành `203.0.113.20`, TCP/443 thất bại; `-DiagnoseRouting` chọn VPN index 42 và nguồn `10.8.0.27`. A kết nối TCP thành công qua Wi-Fi. Chưa có capture phía VPN gateway.
>
> **Kết luận tạm thời:** Lỗi nằm trong quá trình thiết lập TCP từ B theo đường VPN. Chưa có chứng cứ quy trách nhiệm cho firewall hay backend. **Phép thử tiếp theo:** so gói SYN tại B và gateway VPN, kiểm tra route về và policy ACL cho IP nguồn của B.

## 9. Những hiểu lầm cần tránh

| Hiểu lầm | Cách dùng đúng |
| --- | --- |
| “Ping fail chứng minh server lỗi” | Ping là ICMP; cần xem `TcpTestSucceeded` theo đúng cổng dịch vụ |
| “TCP True chứng minh HTTPS thành công” | TCP mới là tầng vận chuyển; phải kiểm tra TLS/HTTP và log ứng dụng |
| “Default gateway là Wi-Fi nên API luôn đi Wi-Fi” | Route cụ thể hơn của VPN có thể được chọn cho IP dịch vụ |
| “RouteDiagnosticsSucceeded True nghĩa là mạng thông” | Chỉ chứng minh chẩn đoán route hoàn tất, không phải handshake TCP |
| “ConstrainInterface ép kết nối cổng 443 đi qua VPN” | Đây là ràng buộc của **chế độ chẩn đoán route**, không áp dụng cùng `-Port` |
| “TCP False chắc chắn do firewall” | Có thể sai tuyến/đường về, mất gói, RST, listener không mở, endpoint quá tải |
| “Thử bằng hostname và bằng IP luôn tương đương” | DNS có thể trả nhiều IP/IPv6; IP literal bỏ qua phân giải tên |
| “Test-NetConnection trên host đại diện cho mọi ứng dụng” | VM, container, proxy, VPN và socket bind có thể làm đường đi khác |

## 10. Bài tập tự kiểm tra

**Bài 1.** `PingSucceeded=False`, `TcpTestSucceeded=True` tới `203.0.113.20:443`. Có cần mở ICMP để HTTPS hoạt động không?

*Gợi ý:* Chưa có chứng cứ cần mở ICMP. TCP/443 đã kết nối được; nếu API vẫn lỗi, chuyển sang TLS/HTTP và log.

**Bài 2.** Default route `0.0.0.0/0` qua Wi-Fi có metric 10, route `203.0.113.0/24` qua VPN có metric 100. IP đích `203.0.113.20` thường chọn route nào?

*Gợi ý:* Route `/24` thường được ưu tiên vì khớp prefix dài hơn. Xác nhận thực tế bằng `SelectedNetRoute`, xét thêm policy/ngữ cảnh nếu kết quả khác.

**Bài 3.** `RouteDiagnosticsSucceeded=True` nhưng `TcpTestSucceeded=False`. Hai kết quả có mâu thuẫn?

*Gợi ý:* Không. Chẩn đoán tuyến trả lời Windows **muốn gửi đường nào**; TCP xác định **có bắt tay được**. Cần capture và log nếu muốn biết chỗ mất gói hoặc bị từ chối.

**Bài 4.** Vì sao khi ghép hai phép thử, nên dùng IP literal giống nhau thay vì một lệnh dùng hostname và lệnh khác dùng một IP bất kỳ?

*Gợi ý:* Hostname có thể trỏ nhiều IP, có cả IPv4/IPv6 hoặc thay đổi theo thời gian. So khác địa chỉ sẽ dẫn tới so khác đường đi.

## Ghi nhớ

Quy trình ngắn: **xác nhận tên/IP/cổng → thử TCP bằng `-Port` → chẩn đoán route đến cùng IP bằng `-DiagnoseRouting` → đối chiếu interface, IP nguồn, VPN và bảng route → dùng capture/log hoặc kiểm tra TLS/HTTP để xác định chặng lỗi**. Mỗi kết luận nên nêu rõ phép đo, vị trí đo, thời điểm và điểm đầu tiên chưa chứng minh hoạt động; đó mới là cơ sở cho thay đổi cấu hình an toàn và có mục đích.
