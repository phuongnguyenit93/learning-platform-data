# Xác định socket, tiến trình lắng nghe và cổng đang sử dụng

Một API chạy trên máy Windows báo lỗi “port 8443 already in use” sau khi triển khai. Quản trị viên nhìn thấy nhiều dòng có **:8443** trong netstat rồi cho rằng có nhiều tiến trình cùng chiếm cổng. Ở một máy khác, Windows Service báo **Running**, nhưng người dùng không thể truy cập TCP/8443 từ mạng bên ngoài. Người vận hành định tắt firewall hoặc kết thúc PID đầu tiên xuất hiện trong netstat. Cả hai cách đều có thể gây sự cố lớn hơn nếu chưa biết **socket nào đang LISTEN, nó bind địa chỉ nào, PID nào thực sự sở hữu và lưu lượng bị chặn ở tầng nào**.

Bài thuộc chương **Chẩn đoán Windows** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình xác định socket, tiến trình đang lắng nghe, TCP/UDP port và các kết nối đang sử dụng trên Windows; sau đó đối chiếu với DNS, IP, routing, firewall, TCP, TLS, HTTP/gRPC và log để khoanh vùng nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán.

Những địa chỉ **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, **2001:db8::/32**, hostname **api.example.test**, PID, port và log trong bài chỉ là **ví dụ minh họa**. Các lệnh quan sát được dùng trên host và dịch vụ có quyền quản trị; các phép thử TCP/HTTP chỉ hướng tới endpoint được cấp quyền. Không dừng dịch vụ, mở firewall, xóa reservation hoặc thay port khi chưa có bằng chứng và phê duyệt.

## 1. Cổng dịch vụ khác với socket và kết nối

Một cổng **TCP/443** chỉ là số định danh transport. Việc thấy số 443 trong output **không có nghĩa tiến trình đang lắng nghe trên 443**.

| Khái niệm | Ví dụ | Điều thực sự xác nhận |
| --- | --- | --- |
| TCP listener | 0.0.0.0:8443 LISTEN | Có socket TCP đang chờ kết nối mới trên địa chỉ/port được bind |
| TCP connection | 192.0.2.10:8443 ↔ 198.51.100.25:53120 ESTABLISHED | Có một phiên TCP đã hoàn tất bắt tay theo trạng thái kernel |
| Client ephemeral port | 198.51.100.25:53120 → 192.0.2.10:8443 | Cổng nguồn do client dùng cho phiên đi ra |
| UDP endpoint | 0.0.0.0:5353 hoặc địa chỉ cụ thể | Có socket UDP được bind; **UDP không có TCP LISTEN/ESTABLISHED** |
| Firewall rule | Inbound TCP 8443 allow theo profile/điều kiện | Chính sách cho phép trong phạm vi match, **không tạo listener** |
| Service status | Windows Service = Running | Service Control Manager coi service đang chạy; **chưa chứng minh port đã bind** |
| HTTP.sys URL reservation | URLACL dành cho URL prefix | Quyền đăng ký URL prefix, **không tự là TCP listener** |
| DNS record | api.example.test → 192.0.2.10 | Tên phân giải tới IP, **không chứng minh cổng mở** |

Với TCP, server thường gọi **bind → listen → accept**. Client sử dụng **connect**, tạo một socket có source IP:port và remote IP:port. Với UDP, ứng dụng có thể bind port để nhận datagram nhưng không có handshake TCP.

### Định danh TCP connection

Về mặt thực hành, một kết nối TCP được định danh theo bộ:

\[
(\text{protocol},\ \text{local IP},\ \text{local port},\ \text{remote IP},\ \text{remote port})
\]

Khi quan sát từ máy chủ, **local port** thường là service port; khi quan sát từ client, **remote port** mới là service port và local port thường là ephemeral. **Một local port có thể xuất hiện trong nhiều dòng ESTABLISHED** vì các remote endpoints khác nhau; đây không phải bằng chứng port conflict.

## 2. Các trạng thái TCP cần phân biệt

| TCP State thường gặp | Ý nghĩa thực hành | Cạm bẫy |
| --- | --- | --- |
| **Listen** | Socket đang nhận yêu cầu kết nối TCP mới | Chưa bảo đảm firewall cho phép hoặc ứng dụng khỏe |
| **SynSent** | Client đã bắt đầu handshake, chờ SYN-ACK | Có thể do route, filter, server hoặc chiều về |
| **SynReceived** | Phía nhận đã nhận SYN, đang chờ hoàn tất handshake | Cần xem SYN backlog, ACK, SYN flood hoặc packet loss |
| **Established** | TCP handshake đã hoàn tất | Chưa bảo đảm TLS, HTTP hay gRPC thành công |
| **FinWait1/FinWait2** | Bên chủ động đóng đang hoàn tất quá trình đóng | Không tự là rò rỉ socket |
| **CloseWait** | Peer đã gửi FIN, ứng dụng local chưa đóng socket | Nếu kéo dài và tích tụ, kiểm tra code/reader |
| **LastAck** | Chờ ACK cho FIN cuối từ local | Có thể cần xem ứng dụng/return path |
| **TimeWait** | Kernel giữ trạng thái sau khi đóng để bảo đảm ngữ nghĩa TCP | Không phải listener; nhiều dòng chưa chắc port exhaustion |
| **Closing** | Hai phía đang đóng đồng thời | Cần đọc flow cụ thể, không suy lỗi |
| **Bound** hoặc trạng thái khác | Socket đang ở giai đoạn bind/OS-specific | Tùy công cụ và phiên bản Windows |

**LISTEN** cho biết có điểm nhận kết nối, **ESTABLISHED** cho biết một kết nối đang tồn tại, còn **TIME_WAIT** thuộc quá trình đóng. Không trộn các trạng thái khi đếm “cổng bị chiếm”.

## 3. Chuỗi chẩn đoán từ tên dịch vụ đến socket

~~~mermaid
flowchart TD
    A["Người dùng báo không vào api.example.test:8443"] --> B["Xác định DNS A/AAAA và IP đích thực"]
    B --> C["Xác định protocol TCP hay UDP, nguồn và port"]
    C --> D["Trên server: socket có Listen/UDP endpoint đúng IP không?"]
    D --> E{"Tìm thấy endpoint?"}
    E -->|Không| F["Kiểm tra process/service, bind errors, config, reservation"]
    E -->|Có| G["Truy OwningProcess → PID → process/service/HTTP.sys"]
    G --> H["Test loopback, local NIC, client remote, IPv4/IPv6"]
    H --> I{"TCP connect tới được?"}
    I -->|Không| J["Route, firewall/WFP, NAT/LB, SYN/SYN-ACK captures"]
    I -->|Có| K["TLS SNI/certificate, HTTP/gRPC, request logs"]
    F --> L["Ghi cơ chế trực tiếp và nguyên nhân gốc nếu có bằng chứng"]
    J --> L
    K --> L
~~~

**Thứ tự quan trọng:** trước khi khẳng định “port 8443 không mở”, phải biết request chạy **TCP hay UDP**, tới **IP nào** (IPv4/IPv6), từ **nguồn nào**, ứng dụng dự kiến **bind địa chỉ/port nào**, có **reverse proxy/load balancer** hay không.

## 4. Thu bối cảnh ban đầu trên Windows

Các lệnh PowerShell quan sát, không thay cấu hình:

~~~powershell
Get-Date -Format o
$env:COMPUTERNAME
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
~~~

Đọc các thông tin:

- Host, OS, timestamp kèm timezone, nguồn yêu cầu và kết quả lỗi.
- NIC/IP trên server: IP public/private, địa chỉ loopback, IPv6 link-local/global và DNS.
- FQDN đã phân giải ra IP nào, ứng dụng chọn A hay AAAA.
- Port dự kiến và transport thực: TCP/443, TCP/8443, UDP/53, UDP/443 cho QUIC...
- VIP/LB/CDN/HTTP proxy có đứng trước host hay không; IP máy chủ nội bộ có thể không phải đích mà client kết nối trực tiếp.
- Service name, process executable, app binding config và phiên bản triển khai dự kiến.

DNS trên Windows:

~~~powershell
Resolve-DnsName -Name api.example.test -Type A
Resolve-DnsName -Name api.example.test -Type AAAA
~~~

Đây là các ví dụ tên tài liệu, không phải hostname thật để thử ngay. DNS thành công chỉ xác nhận bước phân giải; **không suy server có listener** từ một bản ghi A/AAAA.

## 5. Get-NetTCPConnection: tìm listener đúng port

Lệnh hiện đại trên Windows PowerShell (module NetTCPIP, tùy phiên bản Windows):

~~~powershell
Get-NetTCPConnection -State Listen |
  Sort-Object LocalPort,LocalAddress |
  Select-Object LocalAddress,LocalPort,State,OwningProcess
~~~

Để tìm port **8443**:

~~~powershell
Get-NetTCPConnection -LocalPort 8443 -State Listen |
  Format-Table LocalAddress,LocalPort,State,OwningProcess -AutoSize
~~~

Output giả định:

~~~text
LocalAddress   LocalPort State  OwningProcess
------------   --------- -----  -------------
0.0.0.0        8443      Listen 7420
::             8443      Listen 7420
~~~

**Giải thích:** PID 7420 có các listener/đại diện endpoint gắn với port 8443; vẫn phải xác minh app/socket thực và behavior IPv4/IPv6. **0.0.0.0** thường nghĩa bind trên mọi địa chỉ IPv4 local phù hợp; **::** thường là IPv6 unspecified, nhưng listener IPv6 có nhận được IPv4-mapped connections hay không phụ thuộc socket dual-mode/IPv6Only và hệ điều hành/cấu hình. Không suy cả hai giao thức đều hoạt động chỉ từ một dòng.

### Đọc cả các kết nối chứ không chỉ listener

~~~powershell
Get-NetTCPConnection -LocalPort 8443 |
  Sort-Object State,RemoteAddress |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess
~~~

Một listener có thể có **hàng trăm dòng Established** dùng cùng local port 8443 với remote IP/port khác nhau. Đừng tính “hàng trăm tiến trình chiếm 8443”; hãy đếm **distinct OwningProcess**, trạng thái và tuple của từng connection.

## 6. Phân biệt LocalPort và RemotePort

Nếu quan sát tại **client Windows** đang gọi API:

~~~powershell
Get-NetTCPConnection -State Established |
  Where-Object { $_.RemotePort -eq 8443 } |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess
~~~

Ví dụ:

~~~text
LocalAddress   LocalPort   RemoteAddress   RemotePort  State
192.0.2.25     53120       203.0.113.80    8443        Established
~~~

Cổng **53120** là source port tạm thời của client, còn **8443** là service port của peer theo session này. Nếu chạy **Get-NetTCPConnection -LocalPort 8443** trên client mà không có kết quả, **không suy client không thể kết nối service 8443**: port 8443 là **RemotePort** trong phiên client.

Tương tự, trên máy chủ:

~~~text
LocalAddress   LocalPort   RemoteAddress   RemotePort  State
203.0.113.80   8443        192.0.2.25      53120       Established
~~~

Local/remote là góc nhìn từng host, không phải nhãn nguồn/đích bất biến của toàn hệ thống. Khi NAT thay địa chỉ/port, tuple ở server cũng có thể khác tuple ở client.

## 7. Truy PID từ listener về tiến trình

**OwningProcess** của Get-NetTCPConnection là PID do Windows gán cho endpoint tại thời điểm snapshot. Ví dụ PID **7420**:

~~~powershell
$ownerPid = 7420
Get-Process -Id $ownerPid |
  Select-Object Id,ProcessName,StartTime,Path
~~~

Nếu cần xem command line/executable metadata với quyền phù hợp:

~~~powershell
$ownerPid = 7420
Get-CimInstance Win32_Process -Filter "ProcessId = $ownerPid" |
  Select-Object ProcessId,Name,ExecutablePath,CommandLine
~~~

**Chú ý bảo mật:** command line có thể chứa token, path nhạy cảm hoặc thông tin khách hàng; chỉ thu những trường cần thiết, lưu trong kênh hạn chế, không sao chép nguyên văn bí mật vào ticket. Thông tin **Path, CommandLine, StartTime** có thể không xem được cho protected process hoặc do quyền truy cập; đó không tự chứng minh process đáng ngờ.

### Không dùng biến $PID để lưu OwningProcess

Trong PowerShell, **$PID** là biến tự động đại diện process PowerShell hiện tại và không nên gán giá trị. Dùng **$ownerPid** hoặc tên khác. Tránh cách viết:

~~~powershell
# KHÔNG dùng để gán PID khác:
# $PID = 7420
~~~

### Một port có thể có nhiều binding

Khi lọc theo port, **không lấy dòng đầu tiên rồi bỏ các dòng còn lại**. Có thể có listener cho địa chỉ IPv4 cụ thể, loopback, IPv6 hoặc các IP khác. Nên lưu toàn bộ:

~~~powershell
$listeners = @(Get-NetTCPConnection -LocalPort 8443 -State Listen -ErrorAction SilentlyContinue)
$listeners | Format-Table LocalAddress,LocalPort,State,OwningProcess -AutoSize
$listeners |
  Select-Object -ExpandProperty OwningProcess -Unique |
  ForEach-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue } |
  Select-Object Id,ProcessName,StartTime
~~~

Nếu không có listener ở thời điểm snapshot, **chưa chứng minh port vĩnh viễn không được mở**: process có thể crash/restart, dùng port động, bind interface khác hoặc service chạy trên node khác sau load balancing.

## 8. Service nào gắn với PID?

Nhiều ứng dụng chạy dưới **Windows Service**; một service có thể có process riêng hoặc **chia sẻ process svchost.exe** với service khác. Dùng:

~~~powershell
$ownerPid = 7420
Get-CimInstance Win32_Service -Filter "ProcessId = $ownerPid" |
  Select-Object Name,DisplayName,State,StartName,ProcessId
~~~

Lệnh tương đương hỗ trợ đối chứng:

~~~powershell
tasklist /svc /FI "PID eq 7420"
~~~

Nếu output rỗng, PID có thể thuộc **ứng dụng tương tác, scheduled task, process không đăng ký Windows Service hoặc process đã thoát**. Đừng coi process “không có service” là tự động độc hại.

Kiểm tra một service được biết theo tên cấu hình:

~~~powershell
Get-Service -Name "ExampleApiSvc"
Get-CimInstance Win32_Service -Filter "Name = 'ExampleApiSvc'" |
  Select-Object Name,State,StartMode,PathName,ProcessId
~~~

**ExampleApiSvc chỉ là tên minh họa.** Trạng thái **Running** nghĩa service controller coi service đang chạy, **không cam kết listener tồn tại**: có thể app đang khởi tạo, worker lỗi, phụ thuộc chưa sẵn sàng hoặc dùng cổng khác.

## 9. PID 4/System và HTTP.sys: không vội kết thúc tiến trình

Trên Windows, các dịch vụ dùng **HTTP.sys** có thể xuất hiện listener dưới **PID 4 / System** thay vì PID của ứng dụng nhận request. IIS, một số self-hosted HTTP APIs và Windows components có thể sử dụng kernel-mode HTTP listener/URL routing.

Các lệnh chỉ đọc:

~~~powershell
Get-NetTCPConnection -LocalPort 443 -State Listen |
  Select-Object LocalAddress,LocalPort,OwningProcess
netsh http show servicestate
netsh http show urlacl
netsh http show sslcert
netsh http show iplisten
~~~

Phân biệt rõ:

| Lệnh/thông tin | Cho biết gì? | Không tự chứng minh gì? |
| --- | --- | --- |
| Get-NetTCPConnection, PID 4 | Kernel-owned TCP endpoint tại port được quan sát | Ứng dụng cụ thể nào phục vụ mọi request |
| netsh http show servicestate | Trạng thái đăng ký/URL groups/request queues của HTTP service | Mọi URL hoạt động và backend khỏe |
| netsh http show urlacl | Quyền reservation của URL prefix | Port hiện đang LISTEN |
| netsh http show sslcert | SSL certificate bindings của HTTP.sys | Chứng thư đang được client tin cậy, TLS thực thành công |
| netsh http show iplisten | Danh sách IP listen được HTTP.sys cấu hình nếu có | Tất cả socket TCP của Windows |

**Không kill PID 4/System.** Phải truy HTTP.sys URL registrations/request queues, Windows Service/IIS app pool và application logs để xác định owner logic. Một URLACL tồn tại không đồng nghĩa có chương trình đang listen; một SSL binding tồn tại không bảo đảm chứng thư chưa hết hạn hoặc hostname/SNI hợp lệ.

## 10. netstat: phương án dự phòng và cách đọc đúng

Các lệnh trong PowerShell/CMD:

~~~powershell
netstat -ano -p tcp
netstat -ano -p udp
~~~

Để tìm port thủ công, có thể dùng bộ lọc text nhưng **phải đọc cột và trạng thái**, không chỉ grep chuỗi:

~~~powershell
netstat -ano -p tcp | findstr ":8443"
~~~

**Bẫy:** lệnh trên tìm cả **Local Address** và **Foreign Address** chứa “:8443”, nên kết quả có thể là kết nối client với **remote** port 8443 chứ không phải local listener. Dùng **Get-NetTCPConnection -LocalPort 8443 -State Listen** khi có thể để tách chính xác.

Để thử xem executable gắn với connection (thường cần chạy shell nâng quyền và có thể tốn tài nguyên):

~~~powershell
netstat -abno
~~~

**-a** hiện active/listening endpoints, **-b** cố truy executable, **-n** dùng dạng số không phân giải tên, **-o** in PID. Một số thông tin có thể bị từ chối do quyền; **không nâng quyền tùy tiện** chỉ để chạy tất cả lệnh. Trên host tải cao, netstat -abno có thể mất thời gian; ưu tiên lọc read-only bằng cmdlet trước.

## 11. UDP endpoint: không có trạng thái TCP LISTEN

Một chương trình dùng UDP/53, UDP/123 hoặc UDP/443 có thể bind port để nhận datagram; **UDP không có handshake SYN/SYN-ACK/ACK, ESTABLISHED hay TIME_WAIT theo TCP**. Vì thế không thể xác minh listener UDP bằng Get-NetTCPConnection.

~~~powershell
Get-NetUDPEndpoint |
  Sort-Object LocalPort,LocalAddress |
  Select-Object LocalAddress,LocalPort,OwningProcess

Get-NetUDPEndpoint -LocalPort 5353 |
  Select-Object LocalAddress,LocalPort,OwningProcess
~~~

Hoặc:

~~~powershell
netstat -ano -p udp
~~~

Một UDP endpoint bind 0.0.0.0:5353 không có nghĩa mọi UDP datagram từ bên ngoài sẽ đến ứng dụng. **Firewall, IP binding, route, NAT, multicast group membership và ứng dụng có đọc datagram hay không** vẫn quyết định behavior.

Đặc biệt, **UDP không có trạng thái LISTEN trong output netstat giống TCP**; dòng UDP thường chỉ mang local/foreign address và PID. Nếu ứng dụng HTTP/3 dùng **QUIC/UDP/443**, việc TCP/443 LISTEN không chứng minh QUIC được phục vụ và ngược lại.

### TCP và UDP cùng số port không mặc nhiên xung đột

Một process dùng TCP/53 và process khác dùng UDP/53 có thể hoạt động theo thiết kế vì **transport protocol khác nhau**. Khi điều tra “port 53 đang bị dùng”, phải ghi rõ **TCP hay UDP** và address family, không chỉ số 53.

## 12. Lắng nghe trên loopback, địa chỉ cụ thể hay wildcard?

| LocalAddress | Giải thích thực hành | Có thể nhận từ mạng bên ngoài? |
| --- | --- | --- |
| **127.0.0.1** | IPv4 loopback, chỉ máy local trong network stack tương ứng | **Không trực tiếp** qua remote NIC thông thường |
| **::1** | IPv6 loopback | **Không trực tiếp** qua remote NIC |
| **192.0.2.10** | Bind một địa chỉ IPv4 cụ thể của host | Có thể, nếu path/firewall/route phù hợp |
| **0.0.0.0** | Bind wildcard IPv4 | Có thể với các địa chỉ IPv4 local phù hợp, tùy policy |
| **::** | Bind wildcard IPv6 | IPv6 có thể; IPv4-mapped tùy socket dual-mode/IPv6Only |
| **2001:db8:20::10** | Bind địa chỉ IPv6 cụ thể | Phụ thuộc route, IPv6 firewall, NDP và address lifetime |

**Một socket LISTEN trên 127.0.0.1:8080 có thể hoạt động khi gọi localhost nhưng không thể được kết nối trực tiếp tới 192.0.2.10:8080 từ máy khác.** Đó là vấn đề binding/interface thiết kế, không nhất thiết do firewall chặn.

Ví dụ:

~~~text
LocalAddress LocalPort State   PID
127.0.0.1    8080      Listen  7420
~~~

Nhận định có căn cứ: process 7420 có TCP listener giới hạn ở IPv4 loopback:8080 trong snapshot này. Chưa có bằng chứng nó đang listen trên **192.0.2.10:8080**. Nếu ứng dụng cần được truy cập qua reverse proxy cục bộ, loopback binding có thể **đúng thiết kế**: proxy nhận 443 từ xa rồi kết nối 127.0.0.1:8080 ở backend.

## 13. IPv4, IPv6 và dual-stack: nhìn đúng family và remote peer

Một hostname có thể phân giải cả A và AAAA:

~~~text
api.example.test
  A    192.0.2.10
  AAAA 2001:db8:20::10
~~~

Người dùng Windows có thể kết nối IPv6 khi ứng dụng ưu tiên AAAA, trong khi server chỉ có IPv4 listener, hoặc IPv6 firewall policy khác. Do đó:

1. Đọc **Resolve-DnsName** cho A/AAAA và IP thực client chọn.
2. Kiểm tra **Get-NetTCPConnection -State Listen** có binding IPv4/IPv6 phù hợp.
3. Thực hiện phép thử **IPv4 và IPv6 riêng** từ nguồn được phép.
4. Đọc **RemoteAddress** của kết nối đã Establish để biết endpoint thực.
5. Kiểm tra IPv6 route/Neighbor Discovery/firewall nếu chỉ IPv6 lỗi.

**Không khẳng định socket [::]:8443 luôn chấp nhận IPv4**: tính dual-mode tùy chương trình và OS socket settings. Một số framework tạo hai listeners riêng; một số socket IPv6 có thể cho IPv4-mapped connections. **Bằng chứng cuối là thử kết nối và xem listener/config thực cho từng family**, không chỉ ký hiệu wildcard.

Khi so hai máy, IPv4-mapped IPv6 address như **::ffff:192.0.2.10** có thể xuất hiện trong telemetry của một stack. Phải biết đây là cách biểu diễn địa chỉ, không tự kết luận dịch vụ chuyển giao thức qua NAT64.

## 14. Dynamic/ephemeral port range của Windows

Client thường dùng **ephemeral source port** khi mở kết nối TCP ra ngoài. Có thể đọc dải cấp phát cổng động bằng các lệnh chỉ đọc:

~~~powershell
netsh int ipv4 show dynamicport tcp
netsh int ipv6 show dynamicport tcp
netsh int ipv4 show dynamicport udp
netsh int ipv6 show dynamicport udp
~~~

**Không suy chính xác dải port của mọi host từ một giá trị nhớ sẵn**; Windows version, cấu hình và nhóm giao thức có thể khác. Đọc cấu hình thực trước khi phân tích cạn cổng (*ephemeral port exhaustion*).

### Excluded port ranges

Windows có thể bảo lưu hoặc loại trừ các dải port cho mục đích hệ thống/hypervisor/container, và việc bind có thể chịu các giới hạn liên quan:

~~~powershell
netsh int ipv4 show excludedportrange protocol=tcp
netsh int ipv6 show excludedportrange protocol=tcp
netsh int ipv4 show excludedportrange protocol=udp
netsh int ipv6 show excludedportrange protocol=udp
~~~

**Một port nằm trong excluded range không chứng minh có process đang LISTEN trên port đó.** Ngược lại, port không có listener cũng không có nghĩa ứng dụng chắc chắn bind được: chính sách, address conflict, quyền, namespace/compartment, HTTP.sys URL reservation hoặc excluded ranges có thể liên quan. Đọc **lỗi bind thực**, OS logs và tài liệu của tính năng đã tạo reservation.

**Không xóa excluded ranges hoặc chỉnh dynamicport range trên production** để “giải phóng port”. Có thể ảnh hưởng Hyper-V, WSL, container platform, NAT hoặc dịch vụ hệ thống; cần owner thiết kế, change approval và rollback.

## 15. TIME_WAIT, nhiều kết nối và nguy cơ cạn ephemeral ports

Ví dụ một API client mở/đóng rất nhiều kết nối ngắn. Netstat có hàng nghìn dòng **TIME_WAIT** với các local ephemeral ports khác nhau. Điều này **không đồng nghĩa server đang có hàng nghìn listeners**.

Các snapshot chỉ đọc:

~~~powershell
Get-NetTCPConnection |
  Group-Object State |
  Sort-Object Count -Descending |
  Select-Object Name,Count

Get-NetTCPConnection -State TimeWait |
  Group-Object LocalAddress |
  Select-Object Name,Count
~~~

**TIME_WAIT** là trạng thái bảo vệ ngữ nghĩa đóng TCP; số lượng lớn có thể là hệ quả của connection churn bình thường hoặc hoạt động với request rate cao. Chỉ nghi **port exhaustion** khi có triệu chứng phù hợp như **connect/bind failures**, error codes, số kết nối lớn vào cùng đích, dải ephemeral/reservation và counters theo đúng process/time.

Để đánh giá:

- Dùng **Get-NetTCPConnection -OwningProcess** nếu bản cmdlet hỗ trợ, hoặc filter trên object theo PID để xác định process.
- Xem **unique local ports** và remote tuples, không chỉ tổng TimeWait.
- Đối chiếu client connection pooling, HTTP keep-alive, HTTP/2 multiplexing, retry storm và NAT/SNAT port allocation.
- Ghi event/application socket exceptions lúc lỗi, không phỏng đoán từ một ảnh chụp.
- Nếu nhiều ứng dụng cùng host, kiểm tra process nào tạo phần lớn outbound connections.

**Không tự chỉnh TcpTimedWaitDelay hoặc các registry/timer không được quản trị phê duyệt.** Giảm TIME_WAIT tùy tiện có thể che triệu chứng hoặc gây tương tác bất lợi với TCP/NAT; ưu tiên xác định connection churn và hành vi ứng dụng.

## 16. Port conflict: đọc chính xác lỗi bind

Khi ứng dụng không khởi động vì port, hãy thu **thông báo lỗi nguyên văn**. Một số Winsock error thường gặp:

| Lỗi | Ý nghĩa thường gặp | Điều cần kiểm tra |
| --- | --- | --- |
| **WSAEADDRINUSE (10048)** | Address/port combination đang được sử dụng theo quy tắc bind | Listener đang có, binding scope, SO_REUSEADDR/exclusive policy |
| **WSAEACCES (10013)** | Access denied/permission hoặc restriction áp dụng | Excluded port range, security policy, bind constraints |
| **WSAEADDRNOTAVAIL (10049)** | Địa chỉ được bind không có/không hợp lệ trong ngữ cảnh socket | Local IP/NIC, DNS/address changes, IPv4/IPv6 family |
| **WSAENOBUFS (10055)** | Thiếu tài nguyên/buffer cho socket | Resource exhaustion, counters, socket allocation |
| **WSAENETUNREACH (10051)** | Không có route tới network | Routing/VRF/VPN, không nhất thiết listener |
| **WSAECONNREFUSED (10061)** | Kết nối bị từ chối theo phản hồi/stack | Port không có listener hoặc active reject, cần packet evidence |
| **WSAETIMEDOUT (10060)** | Kết nối timeout | Filter/drop, path, peer không trả lời, cần packet/route |

Đây là ý nghĩa **thường gặp**, không phải ánh xạ một-một sang root cause. Một port có thể đang dùng bởi listener trên **một địa chỉ local cụ thể**, nhưng ứng dụng mới muốn bind **0.0.0.0 cùng port**, tạo xung đột binding dù bạn chỉ nhìn vào dòng IP cụ thể trước đó. Một TCP service và UDP service cùng port không nhất thiết đụng nhau.

**SO_REUSEADDR/SO_EXCLUSIVEADDRUSE**, socket dual-stack, HTTP.sys và cơ chế port-sharing tạo những trường hợp đặc biệt; không áp quy tắc “mỗi số port chỉ có đúng một process trên máy” cho mọi thiết kế Windows.

### Khi port “trống” nhưng bind vẫn báo lỗi

Trình tự:

1. Chụp lỗi bind nguyên văn, process/service startup time và app config IP/port.
2. Kiểm tra **TCP/UDP, IPv4/IPv6** bằng Get-NetTCPConnection/Get-NetUDPEndpoint.
3. Kiểm tra listener wildcard vs địa chỉ cụ thể, không chỉ số port.
4. Truy OwningProcess, service/HTTP.sys; cân nhắc process thoát nhanh giữa snapshots.
5. Xem excludedport ranges và event log liên quan sau khi xác định OS feature owner.
6. Đối chiếu quyền service account, binding địa chỉ chưa được cấp, interface renumber và security policy.
7. Chỉ sau khi xác minh, đề xuất chuyển port/binding hoặc giải quyết xung đột theo kiến trúc.

Không chạy lệnh tự chiếm cổng bằng một “listener thử nghiệm” trên production khi ứng dụng có thể tự khởi động lại bất kỳ lúc nào; phép thử ấy có thể gây port conflict mới.

## 17. Windows Firewall: có listener không có nghĩa người dùng tới được

Một socket có thể ở trạng thái **Listen** nhưng inbound TCP từ máy khác vẫn timeout do **Windows Defender Firewall, policy domain/enterprise, WFP callout, security agent, cloud security group, NAT/LB hoặc ACL trên đường**.

Các lệnh đọc:

~~~powershell
Get-NetFirewallProfile |
  Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction

Get-NetFirewallRule -Direction Inbound -Enabled True |
  Select-Object DisplayName,Action,Profile,Direction
~~~

Lệnh thứ hai có thể trả nhiều rules. Muốn xem port filters của **một rule cụ thể đã biết**:

~~~powershell
Get-NetFirewallRule -DisplayName "Example HTTPS Inbound" |
  Get-NetFirewallPortFilter
~~~

**Example HTTPS Inbound** là tên minh họa, không phải rule mặc định tồn tại. Phải xem thêm **address/program/service/interface filters**, active policy store, profile thực của interface, chiều inbound/outbound và mức ưu tiên/block rules; thấy một ALLOW port 8443 trong danh sách không chứng minh mọi nguồn đều được phép.

**Không tắt toàn bộ Windows Firewall** chỉ để chứng minh port mở. Nếu cần kiểm chứng, ưu tiên rule/counter/WFP telemetry và packet capture được cấp quyền; mọi thay đổi thử nghiệm phải giới hạn scope, có phê duyệt và rollback.

## 18. Test-NetConnection: phép thử TCP từ nguồn phù hợp

Chạy trên **client được cấp quyền**, với đích/port được phép:

~~~powershell
Test-NetConnection -ComputerName api.example.test -Port 8443 -InformationLevel Detailed
~~~

Một output có thể gồm **RemoteAddress, RemotePort, SourceAddress, InterfaceAlias, TcpTestSucceeded**, các mục ICMP tùy phiên bản. Đừng chỉ nhìn **PingSucceeded**: ICMP Echo có thể bị lọc trong khi TCP connect thành công, hoặc ping thành công nhưng TCP bị chặn.

Để tách lỗi loopback/binding và remote path, thiết kế đối chứng:

~~~powershell
Test-NetConnection -ComputerName 127.0.0.1 -Port 8443
Test-NetConnection -ComputerName 192.0.2.10 -Port 8443
Test-NetConnection -ComputerName api.example.test -Port 8443
~~~

Địa chỉ ví dụ chỉ đại diện phép thử **trên server với IP thật**, và phép thử thứ ba trên **client khác**. Local connect tới IP NIC có thể đi qua Windows stack mà **không kiểm tra đường vật lý từ xa**; không coi kết quả thứ hai thay thế remote test.

| Kết quả | Khả năng cần kiểm tra |
| --- | --- |
| Loopback thành công, remote IP thất bại | Bind chỉ loopback, firewall hoặc route/NAT/ACL |
| Loopback thất bại, không có listener | Process/config/startup/bind error |
| Loopback thất bại nhưng listener trên IP cụ thể | Test sai địa chỉ, không phải listener chắc hỏng |
| Remote TCP thành công, HTTPS thất bại | TLS SNI/certificate/trust, HTTP Host/routing/backend |
| Chỉ IPv6 remote thất bại | IPv6 listener, firewall, route, ND/PMTU, AAAA endpoint |
| Client A thành công, client B thất bại | Source-specific firewall/profile, ISP/VPN, route hoặc proxy |

**TcpTestSucceeded=True** chứng minh TCP connect thành công từ một nguồn tới một IP/port ở thời điểm đo. Nó **không chứng minh TLS certificate đúng, HTTP status tốt, gRPC thành công, hay endpoint được LB giữ ổn định**.

## 19. Port LISTEN rồi biến mất: snapshot khác lịch sử

Một tiến trình có thể mở listener trong vài giây, gặp lỗi startup rồi thoát; một Windows Service khác tự restart khiến **PID thay đổi**. Một lần chạy netstat ở 10:00 và lần chạy Get-Process ở 10:05 có thể trỏ tới **hai tiến trình khác nhau** do PID được tái sử dụng.

### Những trường cần giữ cùng timestamp

| Dữ liệu | Vì sao cần |
| --- | --- |
| Thời điểm ISO 8601 | Ghép listener với log/sự kiện kết nối |
| LocalAddress:LocalPort | Xác định binding/IP family |
| State và OwningProcess | Tránh lẫn Listen với Established/TimeWait |
| Process name/path/start time | Phân biệt process mới được cấp lại cùng PID |
| Windows Service Name/State/ProcessId | Ghép service controller với worker process |
| Event log ứng dụng | Phân biệt bind failure, crash, config error |
| Service restart/health check | Phân biệt port bị mở ngắn hạn với listener ổn định |
| Remote test tại cùng khoảng | Biết user có tới được ngay lúc listener tồn tại không |

Một vòng quan sát thủ công **không thay đổi cấu hình**:

~~~powershell
Get-Date -Format o
$listeners = @(Get-NetTCPConnection -State Listen -LocalPort 8443 -ErrorAction SilentlyContinue)
$listeners | Select-Object LocalAddress,LocalPort,State,OwningProcess
$listeners | ForEach-Object {
  Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue |
    Select-Object Id,ProcessName,StartTime,Path
}
~~~

Không tự viết vòng poll cực nhanh vô hạn trên máy chủ tải cao. Nếu cần theo dõi khởi động lại, dùng **Event Viewer, Windows Service logs, app logs hoặc diagnostic tooling đã được tổ chức phê duyệt**. **StartTime** có thể bị giới hạn quyền với protected process; không tự nâng quyền chỉ vì thiếu một trường.

### Đọc Event Log có giới hạn thời gian

Ví dụ tham khảo (đọc tối đa sự kiện thuộc cửa sổ):

~~~powershell
$since = (Get-Date).AddMinutes(-30)
Get-WinEvent -FilterHashtable @{ LogName='System'; StartTime=$since } -MaxEvents 100 |
  Select-Object TimeCreated,ProviderName,Id,LevelDisplayName,Message
~~~

Thông tin service startup/shutdown/crash có thể ở **System** hoặc **Application**, tùy nhà phát triển và chính sách logging. Đừng gắn một Event ID bất kỳ với bind error khi chưa xem source/provider và thời điểm phù hợp. **Không bật audit/logging dung lượng lớn** trên production mà chưa cân nhắc bảo mật và hiệu năng.

## 20. Phân biệt Service, Process, worker và listener

Không phải lúc nào quan hệ cũng là **một service → một process → một port**.

~~~mermaid
flowchart TD
  A["Windows Service Control Manager"] --> B["Service A: Running"]
  B --> C["svchost.exe hoặc service process"]
  C --> D["Worker process / child process"]
  D --> E["TCP Listen 0.0.0.0:8443"]
  B --> F["Health report / service state"]
  E --> G["Firewall / client TCP test"]
  G --> H["TLS/HTTP/gRPC thực"]
~~~

Một service **Running** có thể chỉ là supervisor; worker thực tế mở socket. Một process **svchost.exe** có thể chứa nhiều services. Một **reverse proxy** có thể sở hữu public listener và gửi request vào backend trên cổng nội bộ khác. Một **kernel HTTP.sys listener** có thể được báo PID 4 dù URL group/service request queue thuộc ứng dụng khác.

### Xác định nhiều services chia sẻ một PID

~~~powershell
$ownerPid = 7420
Get-CimInstance Win32_Service -Filter "ProcessId = $ownerPid" |
  Sort-Object Name |
  Select-Object Name,DisplayName,State,ProcessId,StartName
~~~

Nếu nhiều services cùng PID, **không kết luận service nào sở hữu socket dựa trên PID một mình**; cần configuration, service-specific log, binding URL/API, HTTP.sys request queue, owner của worker hoặc tài liệu triển khai. Tránh dừng tất cả services trong svchost khi chưa định danh owner.

## 21. HTTP.sys, IIS và URL routing theo hostname/path

Giả sử Windows host dùng IIS hoặc HTTP Server API:

~~~text
Internet client
   |
   v
VIP:443 / Firewall / Load balancer
   |
   v
Windows HTTP.sys:443 (có thể PID 4)
   |
   +--> URL group/site A: api.example.test/
   |
   +--> URL group/site B: admin.example.test/
   |
   +--> Worker process/app pool/backend service
~~~

Một listener trên **0.0.0.0:443** không đủ chỉ ra site sẽ phục vụ request. Với HTTPS, **SNI**, TLS certificate binding và HTTP **Host/:authority** có thể quyết định route. Với IIS cần xác nhận site bindings/app pool theo cấu hình và công cụ quản trị phù hợp (nếu IIS được cài và người điều tra có quyền); với HTTP.sys dùng servicestate, sslcert và URL registrations để tìm owner.

Đặc biệt:

- **URLACL** là quyền đăng ký URL prefix, không phải DNS record hay listener đang sống.
- **SSL certificate binding** của HTTP.sys không xác minh hostname SAN hoặc chuỗi tin cậy của client.
- Một PID 4 ở :443 **không có nghĩa System là mã ứng dụng phục vụ API**.
- Hai site khác hostname có thể dùng cùng TCP listener :443 mà không xung đột TCP port theo cách người dùng hình dung.
- **HTTP 404/503** có thể xuất hiện sau khi TCP/TLS thành công; cần xem URL routing, request queue, app pool và backend status.

Một request thực cần được gắn **hostname, SNI, Host, URL path, listener, request queue và process owner**. Không xóa URLACL, SSL binding hay restart HTTP service để “giải phóng cổng 443” khi chưa xác định phạm vi ảnh hưởng.

## 22. WSL, Hyper-V, container và NAT làm “port owner” khó thấy

Máy Windows chạy Docker Desktop, Hyper-V, WSL, port forwarding hoặc proxy có thể làm client thấy **TCP/8443** dù ứng dụng cuối nằm trong VM/container/Linux namespace.

~~~text
Client: 198.51.100.25:53120
    |
    v
Windows listener hoặc NAT/port proxy :8443
    |
    v
WSL/VM/container network
    |
    v
Application :8080 (trong guest/namespace)
~~~

**Một PID Windows** có thể thuộc proxy/forwarder, không phải worker xử lý HTTP. Để truy đúng owner:

1. Xác định trên Windows có process/socket ở local port nào và service/config owner.
2. Kiểm tra mapping port từ host vào guest/container thông qua công cụ runtime được phép.
3. Xác định port thực trong guest và địa chỉ bind của ứng dụng.
4. Đo TCP connect ở từng ranh giới, ghép NAT/forwarding logs và request ID.
5. Không tự tắt WSL/Hyper-V, sửa excluded ranges hoặc xóa portproxy khi chưa biết workload đang dùng.

Nếu có cấu hình Windows **portproxy**, có thể đọc trạng thái:

~~~powershell
netsh interface portproxy show all
~~~

**Portproxy không đại diện mọi kiểu NAT/container forwarding**; output trống không chứng minh không có ánh xạ cổng qua driver/VFP/WFP, reverse proxy, firewall hoặc cloud load balancer.

## 23. Phân biệt bước TCP, TLS và ứng dụng bằng curl.exe

Khi **Test-NetConnection -Port 8443** trả kết nối thành công, bước tiếp theo là kiểm tra giao thức ứng dụng trên endpoint được cấp quyền. Trên Windows PowerShell, dùng **curl.exe** để tránh nhầm alias PowerShell tên curl ở những phiên bản cũ:

~~~powershell
curl.exe -v --connect-timeout 5 --max-time 15 https://api.example.test:8443/health
~~~

Theo dõi output:

- **Connected to ...** chỉ xác nhận một bước transport, không khẳng định request cuối thành công.
- **TLS handshake / SNI / certificate validation** cho biết giao dịch TLS diễn ra và client có tin chứng thư không.
- **HTTP status/headers** cho biết kết quả phản hồi ứng dụng hoặc reverse proxy.
- **HTTP 200** chưa tự bảo đảm health toàn backend hoặc một gRPC RPC thành công.
- Nếu dùng **gRPC trên HTTP/2**, cần grpc-status/trailers hoặc endpoint logs để phân biệt RPC lỗi với kết nối HTTP/2 sống.

Không dùng cờ bỏ kiểm tra certificate như **-k/--insecure** làm “cách sửa TLS”. Nó có thể che hostname/SAN/trust-chain issue. Nếu cần kiểm tra một IP đã được cấp quyền mà vẫn giữ URL hostname/SNI:

~~~powershell
curl.exe -v --resolve api.example.test:8443:192.0.2.10 https://api.example.test:8443/health
~~~

Phép **--resolve** gắn IP cho đúng URL host:port trong curl, giữ URL hostname cho TLS SNI/HTTP Host theo hành vi thông thường; **không bảo đảm bỏ qua proxy** hoặc chứng minh resolver DNS đã hoạt động. Nếu tổ chức sử dụng proxy, phải ghi trạng thái proxy và không tự bypass policy.

## 24. Kết quả “connection refused” khác với timeout

Ví dụ từ máy khách:

| Triệu chứng client | Packet-level ứng viên | Hướng xác minh |
| --- | --- | --- |
| TCP connect báo **refused** nhanh | RST hoặc active reject | Server listener, firewall reject, NAT/proxy |
| TCP connect **timeout** | SYN hoặc SYN-ACK không được trả tới client | Route, DROP firewall, server reachability, return path |
| DNS thất bại | Chưa có IP đích hợp lệ | Resolver, cache, policy, record A/AAAA |
| TCP connect thành công, TLS alert | TLS handshake/policy/certificate | SNI, cert/SAN/CA, TLS logs |
| TLS thành công, HTTP 404 | Host/path/site binding không đúng hoặc URL không có | App/IIS/proxy routes |
| TLS thành công, HTTP 503 | Upstream/pool/app unavailable | Worker/queue/backend logs |
| HTTP 200 nhưng RPC lỗi | grpc-status/trailers/deadline | gRPC logs và request trace |

**“Connection refused” không luôn do ứng dụng đích tự trả**: firewall/LB có thể chủ động trả RST. **Timeout không luôn là firewall drop**: SYN chưa ra NIC, route không đúng, upstream packet loss hoặc SYN-ACK mất chiều về đều có thể gây timeout.

Một listener LISTEN ở server không loại trừ **accept queue/syn backlog saturation**, resource exhaustion hoặc process có listener nhưng không accept được; kiểm tra host TCP telemetry, application logs và packet capture khi dấu hiệu này xuất hiện.

## 25. Packet capture hai đầu để xác minh ai nhận SYN và ai gửi RST

Khi xác minh binding đã đúng nhưng remote connect thất bại:

~~~text
C1: client NIC              C2: Windows server NIC
    SYN ------------------------>
    <---------------------- SYN-ACK hoặc RST
    ACK ------------------------>

Firewall / NAT / LB có thể nằm giữa C1 và C2,
thay địa chỉ/port hoặc tạo một TCP session độc lập.
~~~

Một số Windows hỗ trợ **Wireshark/Npcap, pktmon hoặc netsh trace**; cú pháp, driver và trường quan sát thay đổi theo phiên bản OS và quyền. Phải dùng quy trình bắt gói được phê duyệt, giới hạn thời gian/flow, không bật tracing toàn lưu lượng hoặc ghi payload nhạy cảm vô thời hạn.

**Bằng chứng nên ghi:** timestamp UTC, client/server IP/port trước và sau NAT, capture interface, SYN seq, SYN-ACK ack, RST direction, TCP retransmission, drop counters và firewall/WFP action logs theo cùng time window. Nếu proxy terminate TCP, không đòi SYN seq xuyên qua proxy trùng nhau.

| Client C1 | Server C2 | Hướng điều tra |
| --- | --- | --- |
| Phát SYN | Không thấy SYN | Client path, NAT, firewall, capture/filter |
| Phát SYN | Thấy SYN, server không phát SYN-ACK | Listener/backlog/local policy/host capture |
| Phát SYN | Server phát SYN-ACK, client không thấy | Return path, stateful firewall, NAT/HA |
| Nhận RST mang source IP server | Server không phát RST | Middlebox có thể tạo RST |
| TCP established | Server trả TLS alert/HTTP error | TLS/HTTP/site/worker/backend |

Không suy “firewall làm mất SYN” khi chỉ có PCAP client và server. **Capture miss, NIC offload, filter sai, asymmetric route, time skew** cũng có thể khiến packet vắng mặt trong file. Nếu cần định vị chính xác, thêm capture/counters tại firewall inside/outside hoặc LB.

## 26. Tình huống A — Nhìn thấy :8443 nhưng đó là RemotePort

**Bối cảnh:** một Windows client gọi API ở 203.0.113.80:8443. Quản trị viên chạy netstat và thấy:

~~~text
TCP 192.0.2.25:53120 203.0.113.80:8443 ESTABLISHED 7420
~~~

Người vận hành nói “PID 7420 đang chiếm port 8443 trên máy client”, nhưng bảng cột cho thấy **LocalPort là 53120**, **RemotePort là 8443**. PID 7420 đang sở hữu **client socket outbound**.

**Kiểm chứng:**

~~~powershell
Get-NetTCPConnection -State Established -RemotePort 8443 |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess
Get-NetTCPConnection -State Listen -LocalPort 8443
~~~

Nếu lệnh listener không có dòng nào, không được quy process 7420 chiếm local port 8443. Cũng không có lý do dừng process 7420 nếu nó là client được phép đang hoạt động.

## 27. Tình huống B — Service chỉ LISTEN trên loopback

**Bối cảnh:** một API trên Windows trả kết quả tốt khi chạy **http://127.0.0.1:8080** ở chính máy chủ nhưng người dùng bên ngoài không kết nối được vào **192.0.2.10:8080**.

~~~text
LocalAddress LocalPort State  PID
127.0.0.1    8080      Listen 5200
~~~

**Cơ chế trực tiếp:** listener chỉ bind IPv4 loopback, nên chưa có TCP endpoint trực tiếp trên NIC IP. Nếu đó là backend sau một reverse proxy trên cùng máy, đây **có thể là đúng thiết kế**. Nếu app phải nhận remote trực tiếp, kiểm tra app listen address/config và chính sách firewall trước khi đề xuất bind IP phù hợp.

**Không sửa bằng cách mở firewall toàn cục**: firewall không làm socket loopback tự bind vào NIC. Nghiệm thu cần thử từ **máy khác**, không chỉ một lệnh connect ngay trên server.

## 28. Tình huống C — Windows Service Running nhưng không có listener

**Bối cảnh:** Service **ExampleApiSvc** đang Running. Tuy nhiên:

~~~text
Get-Service ExampleApiSvc      -> Running
Get-NetTCPConnection -LocalPort 8443 -State Listen -> không có kết quả
Application log: bind failed, address not available
~~~

**Giả thuyết phù hợp:** service controller hoặc supervisor còn sống nhưng worker không tạo listener; IP bind có thể đã thay sau renumber, service đang lỗi init hoặc ứng dụng dùng port khác. Cần đối chiếu **Win32_Service.ProcessId, worker process, config, event log và address binding**.

**Chưa đủ để nói:** firewall chặn TCP. Nếu socket không được tạo, việc tạo rule allow không tự làm chương trình lắng nghe. Không restart vô hạn để “thử lại” nếu root cause là IP không tồn tại.

## 29. Tình huống D — Port 443 thuộc PID 4, ứng dụng nào thật sự phục vụ?

**Bối cảnh:** Get-NetTCPConnection cho thấy 0.0.0.0:443 LISTEN, OwningProcess=4. Đội vận hành muốn dừng PID 4 vì nghĩ nó chiếm cổng của API mới.

**Phân tích:** PID 4 thường đại diện **System/kernel networking**. Khi HTTP.sys sở hữu listener, phải xác định **URL groups, request queues, certificate binding và web/application service**:

~~~powershell
netsh http show servicestate
netsh http show urlacl
netsh http show sslcert
~~~

**Không kill PID 4** hay xóa URLACL. Nếu một API mới định bind trực tiếp vào cổng HTTP.sys đã sở hữu, cần giải quyết kiến trúc **site/URL registration/port owner** theo thiết kế thay vì can thiệp kernel.

## 30. Tình huống E — svchost.exe có nhiều Windows Services

**Bối cảnh:** netstat cho PID 3200 đang LISTEN port 5357. Get-Process cho process **svchost**; tasklist /svc liệt kê vài services cùng PID.

**Diễn giải:** biết PID **chưa xác định service con nào** đăng ký endpoint. Cần service configuration, event logs, request queue hoặc tài liệu của Windows component. Dừng một service tùy ý có thể không giải phóng socket hoặc ảnh hưởng các dịch vụ khác.

**Kiểm chứng:** xác định TCP hay UDP, IP bind, mối liên hệ với Windows component dự kiến, active service registrations và remote/client usage. Nếu endpoint là dịch vụ hệ thống hợp lệ, việc “cổng không quen thuộc” chưa phải bằng chứng sự cố hay mã độc.

## 31. Tình huống F — Wildcard bind xung đột với một địa chỉ cụ thể

**Bối cảnh:** chương trình A đã LISTEN tại **192.0.2.10:8443**, chương trình B khởi động với cấu hình bind **0.0.0.0:8443** và báo **WSAEADDRINUSE (10048)**.

**Cơ chế ứng viên:** B muốn bind wildcard IPv4, phạm vi có thể chồng lên địa chỉ mà A đã sở hữu trên cùng TCP port. Đây là vấn đề socket binding chứ không phải nhiều client Established dùng local 8443.

**Phải kiểm tra:** địa chỉ/port của cả hai process, OS socket options/exclusive binding, ứng dụng nào được thiết kế public listener và ứng dụng nào nằm sau reverse proxy. Nếu hai ứng dụng cần chia sẻ HTTPS port theo hostname, cân nhắc **L7 proxy/IIS HTTP.sys routing** được thiết kế; không áp giả định mỗi hostname sẽ tự tương ứng một TCP listener riêng trên cùng IP:port.

## 32. Tình huống G — Không có listener nhưng port bị loại trừ

**Bối cảnh:** ứng dụng báo **WSAEACCES (10013)** khi bind TCP/50000. Get-NetTCPConnection không thấy listener local port ấy; netsh excludedportrange cho thấy địa chỉ port thuộc một khoảng được loại trừ.

**Quan sát:** điều kiện loại trừ port là ứng viên có cơ sở cho bind restriction; nhưng còn phải kiểm tra **quyền, OS feature owner, protocol, address family** và lỗi nguyên văn. Exclusion không phải bằng chứng có process đang dùng port.

**Hành động an toàn:** kiểm tra ai tạo reservation (Hyper-V, WSL, container/NAT hoặc policy), lựa chọn port theo thiết kế và kế hoạch thay đổi. Không chạy lệnh xóa dải excluded hay thu hẹp dynamicport range một cách tùy tiện.

## 33. Tình huống H — Dịch vụ QUIC/UDP nhưng chỉ kiểm tra TCP

**Bối cảnh:** ứng dụng chạy HTTP/3 qua UDP/443. Quản trị viên:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 443
~~~

Không thấy kết quả và kết luận “port 443 đóng”. Nhưng:

~~~powershell
Get-NetUDPEndpoint -LocalPort 443
~~~

Cho thấy một UDP endpoint được bind.

**Kết luận đúng:** cần xác định dịch vụ đang sử dụng **QUIC/UDP**, không dùng TCP listener state để kiểm tra. UDP endpoint tồn tại chưa chứng minh QUIC handshake, route, firewall, TLS-over-QUIC và HTTP/3 thành công. Cần phép thử đúng protocol và endpoint logs.

## 34. Tình huống I — IPv4 hoạt động, IPv6 kết nối thất bại

**Bối cảnh:** FQDN có cả A và AAAA. Windows app bind **192.0.2.10:8443** (IPv4 cụ thể) nhưng không có listener IPv6 tương ứng; client IPv4 hoạt động, client IPv6 timeout/refused tùy path.

**Kiểm chứng:** Resolve-DnsName A/AAAA, Get-NetTCPConnection local IPv4/IPv6, IPv6 route/neighbor/firewall và phép thử TCP IPv6 thực. Nếu thấy listener **::**, phải xác minh socket dual-mode và IPv6Only; không mặc định nó luôn nhận IPv4.

**Khắc phục chỉ khi đúng thiết kế:** app bind IPv6 address hoặc dual-stack listener, bảo đảm firewall/route/AAAA đúng và TLS certificate hợp lệ cho hostname. Không xóa AAAA theo phỏng đoán khi khách hàng cần dual-stack.

## 35. Tình huống J — Listener đúng, firewall chặn inbound từ xa

**Bối cảnh:** Server S có **0.0.0.0:8443 LISTEN PID 7420**, loopback TCP connect thành công; client C trong subnet khác timeout. Host firewall/WFP policy chỉ cho phép source subnet nội bộ.

**Đối chiếu:**

~~~text
S: Get-NetTCPConnection LISTEN đúng local IP/port
S: Test-NetConnection 127.0.0.1:8443 thành công
C: Test-NetConnection 192.0.2.10:8443 thất bại
S/WFP: inbound policy/counter/drop event phù hợp source C
~~~

**Cơ chế ứng viên:** source-specific inbound filtering, không phải app không listen. Để kết luận chính xác, ghép **SYN tại C, SYN tới NIC S và WFP/firewall action logs**. Nếu SYN chưa đến S, điều tra route/LB/network ACL trước host firewall. Không tắt firewall thay vì điều chỉnh rule scope đúng theo phê duyệt.

## 36. Tình huống K — TIME_WAIT nhiều nhưng port server vẫn LISTEN

**Bối cảnh:** Windows host có 20.000 TimeWait entries, API client thỉnh thoảng báo “socket address/port unavailable”. Người vận hành nghĩ cần kill process đang LISTEN TCP/443.

**Phân tích:** TIME_WAIT có thể đến từ **outbound ephemeral connections**, đặc biệt nhiều kết nối ngắn/retries; nó không có nghĩa TCP/443 server listener chiếm 20.000 port. Đọc **local ephemeral ranges, unique local ports, remote tuples, process connection churn, retry pool và Winsock errors**.

**Bằng chứng cần để quy exhaustion:** connect/bind failures đúng thời điểm, process liên quan, socket/port pressure và policy allocation; nhiều TimeWait entries đơn lẻ chưa đủ. Giải pháp ứng viên là **connection pooling/keep-alive**, xử lý retry storm hoặc tối ưu kiến trúc egress, không phải dừng HTTPS listener sai process.

## 37. Tình huống L — Reverse proxy/WSL sở hữu port, backend ở port khác

**Bối cảnh:** client truy cập Windows :8443, Get-NetTCPConnection chỉ ra process proxy. Ứng dụng thực bên trong guest Linux listen :8080 và thỉnh thoảng không nhận được request.

**Quy trình:** xác định Windows listener và owner → proxy/portproxy/container mapping → guest IP/port/listener → capture/log upstream → application health. Có thể TCP connect vào Windows :8443 thành công ngay cả khi upstream backend :8080 lỗi, vì proxy đã nhận connection nhưng trả HTTP 502.

**Không kết luận** rằng PID Windows proxy là tiến trình backend; không xóa port forwarding nếu đó là phần thiết kế đang phục vụ workload khác.

## 38. Tình huống M — TCP connect thành công nhưng TLS/HTTP lỗi

**Bối cảnh:** Test-NetConnection báo **TcpTestSucceeded=True**, listener server LISTEN đúng :8443, nhưng curl.exe báo **certificate hostname mismatch** hoặc HTTP 404.

**Phân tích:** đây không phải bằng chứng TCP port bị chặn. Với TLS: kiểm tra SNI, URL hostname, SAN, CA trust, certificate thực và TLS policy. Với HTTP 404: kiểm tra Host/:authority, site binding, URL/path, proxy route và backend. Với gRPC: kiểm tra status/trailers/deadline dù HTTP/2 connection có thể sống.

**Cạm bẫy:** dùng IP trực tiếp trong HTTPS có thể thay hostname/SNI và nhận chứng thư khác. Một phép thử curl --resolve giữ URL hostname thường thích hợp hơn khi mục tiêu là cô lập DNS khỏi TLS hostname, nếu proxy policy cho phép.

## 39. Tình huống N — Tiến trình restart, PID được tái sử dụng

**Bối cảnh:** app listener :8443 tồn tại trong một snapshot lúc 10:00, mất lúc 10:01 rồi xuất hiện lại ở PID khác lúc 10:02. Một PID cũ về sau lại được hệ thống cấp cho process không liên quan.

**Cơ chế ứng viên:** worker crash/restart, health supervisor, service recovery hoặc deployment rollout. Phải ghép **PID + process start time + path + service + log và timestamp**. Không gửi lệnh kill dựa vào PID ghi trong ticket cũ.

**Bằng chứng quyết định:** process lifecycle, crash/bind error, application health và sự hiện diện listener đúng thời điểm client báo lỗi; đừng lấy snapshot sau khi hồi phục để phủ nhận mất listener lúc sự cố.

## 40. Checklist chẩn đoán theo đúng thứ tự

~~~mermaid
flowchart TD
  A["Lỗi cổng / không kết nối Windows service"] --> B["Xác định DNS, IP thật, TCP/UDP, source và time"]
  B --> C["Get-NetTCPConnection / Get-NetUDPEndpoint"]
  C --> D{"Endpoint đúng address và port tồn tại?"}
  D -->|Không| E["App/service state, startup/bind logs, exclusions"]
  D -->|Có| F["OwningProcess → process/service/HTTP.sys"]
  F --> G["Đối chứng loopback vs NIC IP vs remote client"]
  G --> H{"Remote TCP kết nối được?"}
  H -->|Không| I["Firewall/WFP, route/NAT/LB, SYN/ACK capture"]
  H -->|Có| J["TLS certificate/SNI, HTTP Host, backend/gRPC"]
  E --> K["Ghi kết luận và mức bằng chứng"]
  I --> K
  J --> K
  K --> L["Can thiệp tối thiểu, phê duyệt, rollback, nghiệm thu"]
~~~

Quy trình:

1. **Xác nhận triệu chứng:** ai lỗi, từ đâu, TCP hay UDP, FQDN và port, thông báo lỗi nguyên văn, timestamp.
2. **Xác định IP thật:** DNS A/AAAA, client IPv4/IPv6 selection, proxy/VIP/forwarding, source subnet.
3. **Kiểm tra interface và route:** server IP có còn được cấp? Client có đường tới đúng server/NAT/Load Balancer?
4. **Đọc socket theo protocol:** TCP Listen bằng Get-NetTCPConnection; UDP bằng Get-NetUDPEndpoint, đừng lẫn LocalPort/RemotePort.
5. **Đọc binding scope:** loopback, wildcard, IP cụ thể, IPv4/IPv6, address family thực.
6. **Truy OwningProcess:** PID, process name/path/start time, Win32_Service/tasklist /svc; phân biệt PID 4 HTTP.sys.
7. **Đọc startup logs và port allocation:** WSA error, config bind, excluded range, dynamic port settings nếu liên quan.
8. **Test theo ba góc nhìn:** loopback và NIC IP từ chính server, rồi remote TCP từ client bị ảnh hưởng. Ghi rõ source.
9. **Đọc firewall/path:** active rules, address/program filters, WFP/third-party policy, NAT mapping, LB và SYN/ACK hai đầu.
10. **Xác minh ứng dụng:** curl/TLS hostname/SNI, HTTP/gRPC, request ID, upstream/backend logs.
11. **Đối chiếu thay đổi:** service restart, deployment, listener PID/time, certificate renewal, firewall/GPO và port reservations.
12. **Kết luận & nghiệm thu:** nêu cơ chế trực tiếp và root cause nếu có bằng chứng; thay đổi theo phê duyệt, rollback, đo lại từ nguồn từng lỗi.

### Bảng chọn phép thử theo triệu chứng

| Hiện tượng | Công cụ quan sát đầu tiên | Bằng chứng tiếp |
| --- | --- | --- |
| “Port already in use” | Get-NetTCPConnection local port, Get-NetUDPEndpoint | PID/process, bind address, error 10048 |
| “Access denied bind” | Get-NetTCPConnection, excludedportrange | 10013 logs, reservation owner, policy |
| Service Running không nhận cổng | Get-Service, Win32_Service, app logs | Worker state, listener snapshot, bind IP |
| Chỉ localhost chạy được | Get-NetTCPConnection LocalAddress | NIC/loopback binding, remote firewall |
| Chỉ IPv6 thất bại | Resolve-DnsName AAAA, listeners, Test-NetConnection | IPv6 route/firewall/ND, dual-mode |
| TCP/443 thành công, HTTPS lỗi | curl.exe -v | SNI/cert/HTTP Host, HTTP.sys bindings |
| PID 4 ở TCP/443 | netsh http show servicestate | URL groups, IIS/worker/service |
| Nhiều TIME_WAIT | Get-NetTCPConnection grouped by State | Ephemeral range, churn/retries, errors |
| Chỉ remote source B lỗi | Test-NetConnection ở B, firewall rules | WFP/source-scope, route/NAT, packet capture |
| UDP app không thấy “Listen” | Get-NetUDPEndpoint | UDP datagrams/filter, app read logs |
| Cổng trên host map vào VM | netsh portproxy, runtime mapping | Listener trong guest, upstream status |

## 41. Mẫu lệnh ghi nhận nhanh không thay đổi cấu hình

Trên **server Windows** có quyền đọc, điều chỉnh port theo dịch vụ thực:

~~~powershell
$servicePort = 8443
Get-Date -Format o

# Listener TCP đúng local port và PID
$tcpListeners = @(Get-NetTCPConnection -State Listen -LocalPort $servicePort -ErrorAction SilentlyContinue)
$tcpListeners |
  Format-Table LocalAddress,LocalPort,State,OwningProcess -AutoSize

# UDP endpoint cùng số cổng (nếu dịch vụ dùng UDP)
Get-NetUDPEndpoint -LocalPort $servicePort -ErrorAction SilentlyContinue |
  Format-Table LocalAddress,LocalPort,OwningProcess -AutoSize

# Process của các TCP listeners, chỉ đọc
$tcpListeners |
  Select-Object -ExpandProperty OwningProcess -Unique |
  ForEach-Object {
    Get-Process -Id $_ -ErrorAction SilentlyContinue |
      Select-Object Id,ProcessName,StartTime
  }
~~~

**Đừng biến output trống thành “port chắn chắn không phục vụ người dùng”**. Có thể đây là UDP service, port ở LB/proxy, app ở VM, listener chỉ tồn tại trong cửa sổ khác hoặc tool không xem được socket của một compartment. Khi có lỗi rõ, ghi lý do và tiếp tục kiểm tra owner/path.

Để truy chi tiết **một PID cụ thể vừa xuất hiện**:

~~~powershell
$ownerPid = 7420
Get-CimInstance Win32_Process -Filter "ProcessId = $ownerPid" |
  Select-Object ProcessId,Name,ExecutablePath
Get-CimInstance Win32_Service -Filter "ProcessId = $ownerPid" |
  Select-Object Name,DisplayName,State,ProcessId
~~~

Chỉ ghi CommandLine nếu thực sự cần và chính sách cho phép vì có thể chứa bí mật. Một service có thể gọi child worker; mapping PID trực tiếp không phải lúc nào cũng đủ.

## 42. Những ngộ nhận cần sửa trước khi xử lý cổng

| Ngộ nhận | Điều đúng cần kiểm chứng |
| --- | --- |
| “Trong netstat có :443 thì ứng dụng đang listen local :443.” | Đọc **Local Address vs Foreign Address** và State |
| “ESTABLISHED nghĩa server đang sẵn sàng nhận connection mới.” | Chỉ chứng minh phiên ấy tồn tại; listener có thể đã đóng |
| “TIME_WAIT là port bị một process đang chiếm.” | Thuộc TCP teardown, không phải listener |
| “Không có TCP LISTEN thì UDP service chết.” | UDP dùng Get-NetUDPEndpoint |
| “Windows Service Running nghĩa port đã mở.” | Phải tìm socket và app startup logs |
| “PID 4 phải bị kill để trả port.” | Kernel/HTTP.sys, cần tìm URL group/service owner |
| “svchost chỉ chứa đúng một service.” | Một PID có thể chứa nhiều services |
| “0.0.0.0 nghĩa Internet nào cũng vào được.” | Bind IPv4 wildcard không vượt firewall/route/NAT |
| “127.0.0.1:8080 chạy nên máy khác phải vào được.” | Loopback không bind remote NIC trực tiếp |
| “:: luôn phục vụ cả IPv4 và IPv6.” | Cần kiểm tra dual-mode/IPv6Only và kết nối thật |
| “Có excluded range nghĩa process khác đang listen.” | Reservation/exclusion khác socket ownership |
| “Port 53 chỉ có thể do một process sử dụng.” | Phân biệt TCP/UDP, binding IP và socket policy |
| “Nhiều dòng local :8443 là port conflict.” | Một server port có thể có nhiều established connections |
| “Get-NetTCPConnection không thấy port, firewall chắc chặn.” | Listener còn chưa tồn tại; đọc process/config |
| “Có rule ALLOW port 8443 là ai cũng tới được.” | Rule còn profile/address/program/service/path |
| “TcpTestSucceeded=True nghĩa HTTPS tốt.” | TLS cert/SNI/HTTP/gRPC còn có thể lỗi |
| “Connection refused chắc do server app.” | Middlebox có thể chủ động RST |
| “TCP timeout chắc do Windows Firewall.” | Có thể route, SYN-ACK chiều về, LB, server |
| “Một process path không đọc được nghĩa mã độc.” | Quyền/protected process có thể hạn chế |
| “PID trong ticket vẫn là process cũ.” | PID có thể tái sử dụng; kiểm tra StartTime |
| “Truy port của Docker/WSL chỉ cần netstat host.” | Port forwarding/proxy/guest còn một tầng khác |
| “Mở firewall để thử là vô hại.” | Có thể mở bề mặt tấn công, cần hạn chế scope và phê duyệt |

## 43. Thay đổi an toàn và phép nghiệm thu

| Thay đổi tiềm năng | Khi nào có cơ sở | Rủi ro nếu tùy tiện |
| --- | --- | --- |
| Sửa app bind IP/port | Socket thiếu/sai scope so với thiết kế | Mất reachability của proxy hoặc service khác |
| Điều chỉnh service dependency/worker | App logs xác nhận khởi động lỗi | Restart chain, gián đoạn các phiên đang tốt |
| Điều chỉnh HTTP.sys/IIS binding | URL group/SSL/site mapping xung đột đã xác minh | Ảnh hưởng nhiều website chia sẻ port |
| Thay port ứng dụng | Port thật bị service khác sở hữu và kiến trúc cho phép | Client config, firewall, monitor và LB phải cập nhật |
| Sửa firewall/WFP rule | Đúng SYN/source/port bị filter theo policy không mong muốn | Mở quyền quá rộng, vi phạm security control |
| Chỉnh NAT/portproxy/guest forwarding | Host listener tốt nhưng upstream mapping sai | Tác động container/VM khác và connection state |
| Sửa IPv4/IPv6 binding/routing | Một family thiếu endpoint/route, cần dual-stack | Thay đổi traffic selection và ACL |
| Tối ưu connection pool/retry | Client ephemeral churn/exhaustion được xác minh | Throughput/timeout thay đổi, có thể quá tải backend |
| Cập nhật port reservation owner | Excluded range gây bind failure và owner phê duyệt | Ảnh hưởng Hyper-V/WSL/container |

**Không dùng Stop-Process -Force, taskkill /F, Restart-Service, Set-NetFirewallRule, netsh delete, thay registry/TCP timers hoặc reboot như phép chẩn đoán đầu tiên.** Đó là **các thao tác thay đổi trạng thái** có thể làm gián đoạn người dùng và làm mất bằng chứng. Nếu cần mitigation khẩn, phải xác định blast radius, owner, phê duyệt, rollback và thông báo.

Nghiệm thu phải bao gồm:

1. Listener đúng **protocol, LocalAddress, LocalPort, PID/process/service** và tồn tại ổn định sau restart theo thiết kế.
2. Kết nối từ **nguồn từng lỗi** tới IP/port thực thành công cho IPv4/IPv6 phù hợp.
3. Firewall/route/NAT/LB hoạt động đúng scope, không mở quyền vượt nhu cầu.
4. TLS handshake, SNI/SAN/certificate và HTTP/gRPC response thành công.
5. Số lỗi bind/connect/timeouts, listener churn và service restarts giảm đúng mục tiêu.
6. Nếu có proxy/VM/container, kiểm tra cả frontend port và upstream backend port.
7. Kết quả đối chứng nhiều client/vùng cùng cấu hình và đường hồi về; có cách rollback nếu lỗi tái phát.

## 44. Mẫu biên bản xác định socket và owner

~~~text
Incident ID, người điều tra và timestamp ISO 8601:
Triệu chứng, nguồn bị lỗi, số lượng user/host ảnh hưởng:
FQDN, A/AAAA, IP đích thực, transport TCP/UDP, port:
Client source IP:port, proxy/VPN/ISP/region:
Server IPs/NICs, OS build, IPv4/IPv6, route/VIP/LB:
Expected app listener IP/port và cấu hình triển khai:
Get-NetTCPConnection State/LocalAddress/LocalPort:
Get-NetUDPEndpoint LocalAddress/LocalPort nếu UDP:
netstat đối chứng và Local vs Foreign Address:
OwningProcess PID, process name/path/start time:
Win32_Service Name/State/ProcessId/service account:
Nếu PID 4: HTTP.sys servicestate, URL group/request queue:
HTTP.sys URLACL/SSL binding nếu liên quan:
Nếu svchost: các services chung PID và owner đã xác minh:
Nếu VM/container/WSL: port forwarding/NAT mapping:
Local bind error WSA code và full application log:
Dynamic/ephemeral port range, excluded ranges nếu cần:
Windows firewall active profile, rule filters/owner:
Test loopback, local NIC, remote source: results:
Client DNS/connect/TLS/HTTP/gRPC outputs:
Capture C1/C2 TCP SYN/SYN-ACK/RST, translated tuple:
Capture quality/time sync/WFP/firewall counters:
App/worker health, restarts, HTTP request ID:
Đối chứng client tốt và client lỗi, IPv4/IPv6:
Cơ chế trực tiếp, bằng chứng loại trừ, mức chắc chắn:
Root cause và lịch sử thay đổi nếu đã xác minh:
Change approval/impact/rollback/owner:
Nghiệm thu từ nguồn từng lỗi và thời gian giám sát:
~~~

### Mẫu kết luận chưa đủ cơ sở

> “Máy Windows S có Windows Service ExampleApiSvc ở trạng thái Running, nhưng tại 10:20 chưa thấy TCP listener local 8443 trong Get-NetTCPConnection. Chưa có app startup/bind log hoặc xác minh IP/port cấu hình của worker. Không thể kết luận firewall gây lỗi; cần xác nhận worker process, địa chỉ bind và WSA error trước khi sửa network policy.”

### Mẫu kết luận có cơ chế được xác minh

> “Từ 10:20–10:23, API PID 7420 LISTEN duy nhất trên 127.0.0.1:8080. Test local loopback thành công; Test-NetConnection từ client C tới 192.0.2.10:8080 thất bại. Configuration deployment xác nhận backend được thiết kế chỉ cho reverse proxy local sử dụng 8080, còn public HTTPS phải đi qua proxy :443. Cơ chế trực tiếp của lần thử thất bại là client đang kết nối sai endpoint :8080. Không cần mở firewall hoặc đổi app bind; cần sửa URL/port client theo kiến trúc được duyệt.”

### Mẫu kết luận host firewall có căn cứ

> “Server S LISTEN 0.0.0.0:8443 bằng PID 7420 trong suốt cửa sổ đo; SYN từ C được ghi tại NIC S và WFP drop event khớp source/destination/port/policy cùng thời điểm. TCP từ subnet quản trị vẫn hoạt động, còn subnet C bị chặn bởi rule inbound có scope khác. Cơ chế trực tiếp là host firewall policy chặn flow từ C. Root cause của thay đổi rule/GPO cần đối chiếu change history; chỉ đề xuất điều chỉnh source scope có phê duyệt.”

**Một biên bản tốt tách “đã quan sát” khỏi “đã chứng minh cơ chế” và “nguyên nhân gốc”.** Không gán nhãn mã độc, firewall hoặc ứng dụng lỗi chỉ vì tên process lạ, số cổng cao hay một lệnh không trả kết quả.

## 45. Bài tự luyện và gợi ý đáp án

### Bài 1 — LocalPort hay RemotePort?

Netstat tại client in **192.0.2.25:53120 → 203.0.113.80:8443 ESTABLISHED PID 7420**. PID 7420 có đang LISTEN local :8443 không?

**Gợi ý:** chưa. 8443 là **RemotePort** của một client connection, local port là 53120. Cần tìm **State Listen + LocalPort=8443** mới nói listener local 8443.

### Bài 2 — Nhiều ESTABLISHED cùng local port

Server có 500 dòng ESTABLISHED với LocalPort=8443 và nhiều RemotePort khác. Có phải 500 processes tranh cổng?

**Gợi ý:** không. Một listener có thể phục vụ nhiều established connections có remote tuples khác nhau. Kiểm tra distinct OwningProcess và loại State.

### Bài 3 — UDP có LISTEN không?

App dùng UDP/5353; Get-NetTCPConnection -State Listen -LocalPort 5353 rỗng. Dịch vụ có chắc đã tắt?

**Gợi ý:** không. Dùng **Get-NetUDPEndpoint -LocalPort 5353**, netstat -ano -p udp và phép thử UDP/app logs. UDP không có TCP Listen state.

### Bài 4 — Service Running nhưng port trống

Get-Service ExampleApiSvc báo Running, Get-NetTCPConnection -LocalPort 8443 -State Listen không có. Hướng điều tra?

**Gợi ý:** truy Win32_Service.ProcessId/worker, startup/bind errors, app config IP/port, HTTP.sys/proxy và process restart. Service Running không bảo đảm listener.

### Bài 5 — Truy PID

Get-NetTCPConnection cho OwningProcess=7420. Hãy nêu hai lệnh PowerShell để biết process và Windows Services có PID tương ứng.

**Gợi ý:** **Get-Process -Id 7420** và **Get-CimInstance Win32_Service -Filter "ProcessId = 7420"**; kiểm tra process StartTime/Path khi có quyền.

### Bài 6 — Tại sao không gán $PID?

Trong PowerShell, vì sao nên dùng $ownerPid thay vì gán $PID=7420?

**Gợi ý:** $PID là biến tự động của phiên PowerShell hiện tại; dùng tên riêng để giữ PID được tra từ socket.

### Bài 7 — PID 4/System

Windows báo listener TCP/443 thuộc PID 4. Có nên Stop-Process -Id 4 -Force để app mới bind cổng?

**Gợi ý:** tuyệt đối không. Truy HTTP.sys servicestate, URL groups, IIS/web worker và owner của cổng. PID 4 thuộc System/kernel.

### Bài 8 — URLACL có phải listener?

netsh http show urlacl có reservation cho https://api.example.test:443/. Có thể khẳng định app đang LISTEN 443 không?

**Gợi ý:** không. URLACL thể hiện quyền URL prefix, không chứng minh socket đang lắng nghe. Cần Get-NetTCPConnection và HTTP.sys servicestate.

### Bài 9 — SSL binding có bảo đảm TLS trust?

netsh http show sslcert có certificate binding cho port 443. Có đủ chứng minh certificate SAN khớp hostname và client tin cậy?

**Gợi ý:** không. Phải đo TLS handshake thật và kiểm tra SNI, SAN, validity, chain và trust store.

### Bài 10 — Loopback listener

Một app chỉ LISTEN 127.0.0.1:8080. Test trên máy chủ thành công nhưng laptop bên ngoài tới 192.0.2.10:8080 không được. Có phải vì Windows firewall chắc chắn chặn?

**Gợi ý:** chưa. Listener chỉ bind loopback, không phục vụ trực tiếp NIC IP. Có thể đúng thiết kế nếu chỉ reverse proxy local được phép truy cập.

### Bài 11 — Wildcard IPv4 và dual-stack

Get-NetTCPConnection cho 0.0.0.0:8443 LISTEN. Có thể kết luận IPv6 2001:db8:20::10:8443 cũng nhận kết nối?

**Gợi ý:** không. Đây là IPv4 wildcard; cần IPv6 listener và remote IPv6 test theo firewall/route.

### Bài 12 — IPv6 wildcard

Một listener có LocalAddress :: và port 8443. Có thể mặc định nó nhận IPv4 connection không?

**Gợi ý:** không. Socket dual-mode/IPv6Only và framework ảnh hưởng; phải thử đúng IPv4/IPv6 và xem config.

### Bài 13 — TCP 53 và UDP 53

Server có UDP/53 endpoint và TCP/53 listener của hai process khác nhau. Có nhất thiết là port conflict?

**Gợi ý:** không. TCP và UDP là hai transport khác nhau; một số dịch vụ DNS dùng cả hai theo thiết kế.

### Bài 14 — Excluded port không có listener

Get-NetTCPConnection không thấy TCP/50000, nhưng netsh excludedportrange cho thấy 50000 thuộc khoảng loại trừ và app bind báo WSAEACCES. Bạn cần phân biệt gì?

**Gợi ý:** reservation/exclusion khác process sở hữu listener. Kiểm tra owner của excluded range, Windows feature/policy, address family và lỗi bind trước khi thay đổi.

### Bài 15 — WSAEADDRINUSE

Program A LISTEN 192.0.2.10:8443, program B muốn bind 0.0.0.0:8443 và gặp 10048. Vì sao có thể xung đột?

**Gợi ý:** wildcard IPv4 có phạm vi chồng lên IP đã bind bởi A trên cùng TCP port, tùy socket policy. Phải xác minh owner và kiến trúc, không kill A ngay.

### Bài 16 — TIME_WAIT

Máy khách có 10.000 TIME_WAIT entries và một số request kết nối thất bại. Có thể kết luận ephemeral port exhaustion chưa?

**Gợi ý:** chưa. Cần Winsock errors, local ephemeral range, unique local ports, connection churn theo process, retry/pooling, NAT/SNAT và thời điểm.

### Bài 17 — Firewall listener vẫn Listen

Server LISTEN :8443, localhost connect thành công, remote client timeout. Có thể từ đó khẳng định firewall Windows DROP không?

**Gợi ý:** chưa. Capture SYN tại client/server, đọc route, NAT/LB và WFP/firewall rule/action theo tuple; SYN có thể mất trước server.

### Bài 18 — TCP connect thành công, TLS lỗi

Test-NetConnection TcpTestSucceeded=True, nhưng curl.exe báo mismatch SAN certificate. Bạn nên sửa cổng hay chứng thư?

**Gợi ý:** lỗi đã qua tầng TCP; kiểm tra URL hostname, SNI, certificate thực, SAN/chain, TLS endpoint/proxy. Không mở firewall hay bỏ TLS verification làm giải pháp.

### Bài 19 — HTTP 503 khi TCP sống

Get-NetTCPConnection ghi Established và curl.exe trả HTTP 503. Có thể gọi port đóng không?

**Gợi ý:** không. TCP đã thành công, cần HTTP.sys/IIS/proxy/backend logs, request queue, worker health và upstream status.

### Bài 20 — Reverse proxy trên Windows host

Public TCP/443 do proxy sở hữu, backend process LISTEN 127.0.0.1:8080. User báo HTTP 502. Bạn truy tiến trình nào?

**Gợi ý:** xem **cả proxy và backend**, mapping request ID, upstream connect, worker health. Port 443 listener tốt không chứng minh backend 8080 hoạt động.

### Bài 21 — PID được cấp lại

Trong ticket cũ PID 7420 được ghi là app API. Hôm nay Get-Process -Id 7420 cho process khác. Có nên dừng PID 7420?

**Gợi ý:** không. PID có thể tái sử dụng; cần snapshot mới, path/start time, service mapping và thời điểm lỗi.

### Bài 22 — Không được dùng netstat findstr đơn độc

Vì sao netstat -ano | findstr ":443" có thể trả nhiều dòng không liên quan tới local listener?

**Gợi ý:** chuỗi tìm xuất hiện cả Local và Foreign address, cả TCP/UDP và nhiều states. Lọc protocol, LocalPort, State và PID bằng cmdlet khi có thể.

### Bài 23 — Nguồn thử khác nhau

Test-NetConnection trên server tới chính IP NIC thành công, nhưng laptop ở VLAN khác timeout. Phép thử trên server có loại trừ firewall/NAT trên đường từ laptop không?

**Gợi ý:** không. Local NIC test có thể không đi qua đường vật lý từ laptop; phải thử từ nguồn bị lỗi và so SYN/ACK/counters.

### Bài 24 — Windows container/WSL

Trên host có portproxy :8443 trỏ vào guest :8080, Get-NetTCPConnection host cho PID proxy. Backend trong guest timeout. Bạn cần kiểm tra ở đâu?

**Gợi ý:** mapping host→guest, IP/port/bind trong guest, TCP capture/log từng ranh giới và request ID. Không đồng nhất Windows proxy PID với backend owner.

### Bài 25 — Viết kết luận dựa trên bằng chứng

Tại 10:15 Windows Service Running, không có listener :8443, app log ghi WSAEADDRNOTAVAIL cho 192.0.2.99:8443; Get-NetIPAddress không chứa 192.0.2.99. Viết kết luận và hành động phù hợp.

**Gợi ý:** trong cửa sổ đo, ứng dụng không bind được IP cấu hình **không có trên host**, nên không tạo listener; đối chiếu config/địa chỉ sau triển khai, sửa binding đúng theo thiết kế được phê duyệt rồi thử lại remote TCP/TLS/HTTP. Không quy firewall vì chưa có socket.

## Ghi nhớ

**Để xác định socket và cổng trên Windows, phải ghép đúng protocol, LocalAddress, LocalPort, State, OwningProcess và thời điểm.** TCP **LISTEN** khác TCP **ESTABLISHED/TIME_WAIT**; UDP có endpoint nhưng **không có TCP Listen state**. Dùng **Get-NetTCPConnection**, **Get-NetUDPEndpoint**, **netstat -ano/-abno**, **Get-Process**, **Win32_Service** và **tasklist /svc** để truy owner; cảnh giác PID 4/HTTP.sys, svchost nhiều service, proxy, WSL/container và PID reuse. Một cổng chỉ bind loopback không phục vụ trực tiếp NIC; port wildcard IPv4 không chứng minh IPv6; excluded port range không tự là một process listener. **Listener tồn tại chưa chứng minh inbound firewall cho phép, TCP connect thành công chưa chứng minh TLS/HTTP/gRPC thành công.** Luôn thử từ nguồn từng lỗi, đối chiếu DNS/route, SYN/SYN-ACK, policy và application logs, rồi chỉ sửa đúng cơ chế đã được chứng minh, có phê duyệt, rollback và nghiệm thu end-to-end.
