# Dùng pktmon để thu gói và tìm vị trí gói bị bỏ trong ngăn xếp

## 1. Bối cảnh: packet rời ứng dụng nhưng dừng ở đâu?

Một máy Windows chạy dịch vụ API nội bộ. Người dùng báo thỉnh thoảng kết nối TCP tới cổng 443 timeout; có lúc TCP handshake hoàn tất nhưng TLS handshake chờ lâu. Trên máy chủ, ứng dụng không ghi nhận request tương ứng. Kỹ sư kiểm tra ping thấy gateway trả lời, Test-NetConnection đôi khi thành công và Get-NetAdapter báo card mạng đang Up. Những dữ kiện này chưa giải thích vì sao **một số packet không tới đúng tầng xử lý**.

Trên Windows, một packet có thể đi qua NIC, NDIS miniport/filter, Hyper-V virtual switch, Windows Filtering Platform (WFP), IP/TCP/UDP stack, VPN adapter, socket và ứng dụng. Packet cũng có thể được quan sát tại nhiều component khi đi qua stack. Công cụ **Packet Monitor (pktmon)** giúp ghi nhận packet tại các component mạng Windows, liên kết các bản quan sát trong một trace và ghi lại một số sự kiện packet drop cùng vị trí/lý do mà nền tảng cung cấp.

Mục tiêu của bài không phải chỉ “bắt được file pcap”. Người học cần xác định **packet đã được quan sát ở component nào, tiếp tục xuất hiện ở đâu, có drop event cụ thể nào không, và điểm nào chưa đủ dữ liệu để kết luận**. Một packet không xuất hiện ở component sau có thể bị drop, nhưng cũng có thể do capture filter, component selection, đường đi khác, offload hoặc giới hạn của phiên bản pktmon.

Bài thuộc chương **Chẩn đoán Windows** của mô-đun **NETWORK_TROUBLESHOOTING**. Bài rèn quy trình chẩn đoán từ triệu chứng và phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP; kết hợp công cụ đo đạc, packet capture và log để khoanh vùng nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán.

Sau bài, bạn có thể:

1. Mô tả đường đi packet qua Windows network stack và phân biệt NIC, NDIS, vSwitch, WFP, TCP/IP, VPN adapter và socket.
2. Kiểm tra component IDs bằng lệnh pktmon list, chọn đúng phạm vi capture và hiểu vì sao cùng packet có thể xuất hiện nhiều lần.
3. Dùng pktmon filter, pktmon start, pktmon stop, pktmon counters, pktmon format và pktmon etl2pcap theo cú pháp của phiên bản Windows đang chạy.
4. Phân biệt **packet event**, **drop event**, **packet copy tại component**, **TCP retransmission** và **capture loss**.
5. Đọc component, direction, packet ID và drop reason khi có; biết giới hạn khi Windows/driver không cung cấp lý do cụ thể.
6. Đối chiếu pktmon với Get-NetAdapterStatistics, Get-NetTCPConnection, netstat, Windows Event Log, Windows Firewall/WFP logs và packet capture ở peer.
7. Điều tra riêng inbound/outbound, IPv4/IPv6, TCP/UDP, VPN, Hyper-V/vSwitch và container network.
8. Bàn giao kết luận có bằng chứng, thời điểm, component, flow, giới hạn quan sát và phép kiểm tra tiếp theo an toàn.

> **Nguyên tắc cốt lõi:** pktmon cho biết packet được quan sát hoặc bị drop ở những điểm mà công cụ và driver có thể theo dõi. Nó không tự chứng minh packet đã tới ứng dụng, không xác định mọi drop ở router/ISP bên ngoài máy Windows và không biến một khoảng trống trong trace thành bằng chứng drop.

Các địa chỉ 192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24 và 2001:db8::/32 dưới đây dành cho tài liệu; hostname api.example.com là ví dụ. Chỉ capture trên máy, interface và traffic được cấp quyền. File ETL/pcapng có thể chứa địa chỉ nội bộ, hostname, DNS metadata và payload nhạy cảm.

## 2. pktmon là gì và quan sát điều gì?

pktmon là công cụ Packet Monitor có trong các phiên bản Windows hiện đại, dùng để quan sát packet và một số sự kiện drop trong các thành phần của network stack. Công cụ có thể:

- Liệt kê các network components mà hệ điều hành phơi bày cho pktmon.
- Lọc packet theo tiêu chí được phiên bản hỗ trợ như IP address, port và protocol.
- Thu packet events tại một hoặc nhiều component.
- Ghi drop events và thông tin lý do khi component/driver cung cấp.
- Xuất trace ETL sang dạng văn bản dễ đọc hoặc PCAPNG để phân tích tiếp trong Wireshark.
- Hiển thị counters tổng hợp của phiên monitor theo khả năng phiên bản.

**ETL** (Event Trace Log) là định dạng trace của Windows. File ETL có thể chứa metadata và sự kiện mà PCAPNG không biểu diễn đầy đủ, vì vậy nên giữ bản ETL gốc theo quy trình lưu trữ sự cố. PCAPNG tiện phân tích protocol trong Wireshark nhưng không nhất thiết giữ mọi metadata đặc thù của pktmon.

### 2.1. pktmon khác gì Wireshark/Npcap?

| Công cụ | Điểm mạnh | Giới hạn cần nhớ |
| --- | --- | --- |
| **pktmon** | Theo dõi packet ở nhiều Windows components; có thể ghi drop events và component context | Phụ thuộc Windows build, driver, component coverage và quyền; không thấy mọi điểm ngoài host |
| **Wireshark + Npcap** | Phân tích protocol, TCP sequence, DNS, TLS metadata và packet details tại capture interface | Thường quan sát ở một điểm capture; không tự biết mọi component nội bộ đã xử lý packet |
| **netsh trace / ETW** | Thu nhiều provider/network events, hữu ích cho một số vấn đề WFP, TCP/IP, WLAN và hệ thống | Trace phức tạp, nhiều provider; cần profile và công cụ giải mã phù hợp |
| **Get-NetAdapterStatistics** | Counters giao diện nhận/gửi, errors/discards theo adapter | Không gắn trực tiếp packet drop với một flow hoặc một component nội bộ |
| **Windows Event Log** | Sự kiện driver, link, TCP/IP, WLAN, DNS, service | Không log từng packet drop; provider/event availability khác nhau |
| **TCPView / Resource Monitor** | Liên kết process với endpoint/socket ở mức phù hợp | Không định vị packet drop ở NDIS/WFP/driver |

Không nên chọn một công cụ rồi kỳ vọng nó giải quyết mọi câu hỏi. pktmon phù hợp khi cần **tìm vị trí packet dừng trong Windows stack**; Wireshark phù hợp khi cần giải thích nội dung protocol của những packet đã thu; socket/process logs cho biết ứng dụng đã thấy gì.

### 2.2. Phiên bản Windows và cú pháp

Cú pháp pktmon thay đổi qua các phiên bản Windows 10/11 và Windows Server. Trước khi chạy lệnh, kiểm tra:

~~~powershell
pktmon help
pktmon help list
pktmon help filter
pktmon help start
pktmon help stop
pktmon help counters
pktmon help format
pktmon help etl2pcap
~~~

Không phải mọi bản đều có cùng subcommands, option names hoặc khả năng xuất PCAPNG. Một số bản cũ dùng cách gọi/chuyển đổi khác; một số bản mới có thêm khả năng component/capture. **Output pktmon help trên chính máy sự cố là nguồn cú pháp chuẩn**. Ghi Windows edition/build và pktmon help/version trong báo cáo thay vì sao chép lệnh của máy khác mà không kiểm tra.

## 3. Packet path trong Windows: cần phân biệt các component

### 3.1. Chiều nhận (inbound) đơn giản

~~~text
Network wire
   |
   v
NIC PHY/MAC
   |
   v
NDIS miniport / NIC driver
   |
   v
NDIS filters / virtual switch / VPN filter (nếu có)
   |
   v
Windows Filtering Platform (WFP) callouts / policy points
   |
   v
IP layer (IPv4/IPv6), routing, fragmentation/reassembly
   |
   v
TCP or UDP transport
   |
   v
Socket / AFD / Winsock
   |
   v
Application process
~~~

Đây là sơ đồ khái quát, không phải thứ tự cứng cho mọi Windows build. WFP có nhiều filtering layers; NDIS filters, Hyper-V switch, IPsec, VPN và offload có thể thay đổi đường packet. Một số packet có thể được chuyển tiếp ở kernel/vSwitch mà không đi qua user-mode socket trên host.

### 3.2. Chiều gửi (outbound) đơn giản

~~~text
Application / Winsock
   |
   v
Socket send / TCP or UDP
   |
   v
IP routing / WFP policy / IPsec
   |
   v
Hyper-V vSwitch / NDIS filter (nếu có)
   |
   v
NDIS miniport / NIC TX queue
   |
   v
Network wire
~~~

Khi ứng dụng gọi send() thành công, điều đó thường chỉ có nghĩa dữ liệu được chấp nhận vào một buffer/queue theo API semantics; **không chứng minh** packet đã rời NIC hoặc tới peer. pktmon có thể giúp xác định packet còn được quan sát ở những component nào trên TX path.

### 3.3. Các loại component thường gặp

| Component/nhóm | Vai trò | Dấu hiệu khi điều tra |
| --- | --- | --- |
| **Physical NIC / miniport** | Driver giao tiếp với adapter vật lý hoặc virtual NIC | Link state, receive/transmit, adapter errors, driver reset |
| **NDIS filter** | Filter/driver nằm giữa miniport và protocol stack | Antivirus, VPN, packet inspection, teaming hoặc filter driver |
| **Hyper-V virtual switch** | Chuyển packet giữa VM, host vNIC và uplink | Port policy, vSwitch extensions, VM network adapter |
| **Virtual NIC / vEthernet** | Adapter ảo của host/VM/container | Packet giữa VM/host/vSwitch, không phải physical wire |
| **VPN/IPsec component** | Encapsulation, decapsulation, encryption, policy | Inner/outer tuple khác nhau, tunnel state, crypto path |
| **WFP layer/callout** | Firewall, IPsec, security product và filtering policy | Packet có thể bị block ở filtering layer; cần policy/log bổ sung |
| **TCP/IP stack component** | IP routing, transport, protocol processing | Packet có thể tới IP nhưng không được giao socket |
| **Loopback/virtual path** | Traffic nội bộ hoặc giữa processes/VMs | Không nhất thiết đi qua physical NIC |

Tên và số ID cụ thể được liệt kê bởi **chính máy đang thu**. Không giả định component ID 4 ở laptop là component ID 4 trên server khác; ID có thể đổi theo adapter, driver, Hyper-V topology, VPN và boot.

### 3.4. Packet có thể xuất hiện nhiều lần

Một packet có thể được pktmon ghi tại NIC, NDIS filter, vSwitch và TCP/IP component khi nó đi qua stack. Đây là các **observations/copies của cùng một packet trong đường xử lý**, không nhất thiết là retransmission hoặc packet trùng lặp trên wire.

~~~text
Packet P-100
   |
   +-- observed at NIC component
   |
   +-- observed at NDIS filter
   |
   +-- observed at TCP/IP component
   |
   +-- delivered / dropped / forwarded
~~~

Nếu cùng packet ID xuất hiện ở nhiều component, đó là tín hiệu hữu ích để dựng đường đi **trong cùng trace/session**. Không dùng packet ID làm định danh toàn cục giữa nhiều ETL files, nhiều máy hoặc nhiều lần capture. Khi chuyển sang PCAPNG, metadata liên kết có thể được biểu diễn khác hoặc không đầy đủ như ETL.

## 4. Phân biệt packet event, drop event và packet không được capture

Ba trạng thái này thường bị nhầm:

1. **Packet event:** pktmon quan sát packet tại component. Nó không chứng minh ứng dụng đã nhận packet.
2. **Drop event:** pktmon ghi một thành phần đã loại packet và có thể kèm component/reason. Đây là bằng chứng mạnh nhất để khoanh điểm drop, nhưng vẫn cần xác định policy/driver thực sự tạo ra quyết định đó.
3. **Không thấy packet ở component sau:** chỉ là một khoảng trống trong trace. Có thể do drop, component không được chọn, filter không match, path khác, capture bị giới hạn, hoặc sự kiện không được phiên bản/driver ghi nhận.

### 4.1. Ví dụ diễn giải đúng

~~~text
Observed packet ID 100 at NIC
Observed packet ID 100 at NDIS filter
Drop event packet ID 100 at WFP-related component

Kết luận có thể viết:
  Packet được quan sát ở NIC và NDIS filter,
  sau đó pktmon ghi drop event tại component WFP-related.
  Cần tra policy/filter/provider để xác định rule/callout.

Không nên viết:
  NIC hỏng; hoặc firewall rule X chắc chắn block,
  nếu trace chưa chỉ ra rule identity.
~~~

### 4.2. Vì sao drop reason có thể không rõ?

Drop reason phụ thuộc vào component/driver và nơi packet bị loại. Một số nơi có thể ghi lý do chi tiết; nơi khác chỉ ghi một loại drop chung, mã không được giải nghĩa bởi build hiện tại hoặc không phát drop event mà pktmon có thể quan sát. Security products/NDIS filters/WFP callouts bên thứ ba cũng có thể có metadata riêng.

Nếu output ghi Unknown, Unspecified, mã số hoặc không có reason:

- Giữ ETL gốc và ghi nguyên văn output.
- Ghi component ID/name, direction, packet ID, tuple và timestamp.
- Đối chiếu Windows Firewall/WFP logs, VPN/security agent logs, adapter/driver events.
- So capture ở điểm trước/sau hoặc peer.
- Báo cáo **drop location được quan sát** nhưng **drop cause chưa xác định**.

Không tự ánh xạ một mã số sang lý do từ một phiên bản Windows khác.

## 5. Preflight: xác định build, quyền và phạm vi

### 5.1. Ghi hệ điều hành và pktmon

~~~powershell
# Đọc thông tin Windows build và phiên bản PowerShell
Get-ComputerInfo |
  Select-Object WindowsProductName, WindowsVersion, OsBuildNumber

$PSVersionTable.PSVersion

# Xác minh pktmon hiện có và đọc help tại máy
Get-Command pktmon
pktmon help
~~~

Một số Windows Server/Core installations hoặc image tối giản có khả năng/command khác; không có pktmon trong PATH chưa chứng minh Windows networking không hỗ trợ packet monitoring bằng phương thức khác.

### 5.2. Cần quyền Administrator cho capture

Liệt kê một số trạng thái có thể đọc không nhất thiết cần quyền cao, nhưng bắt packet/component events và truy cập một số logs/counters thường yêu cầu **elevated PowerShell/Command Prompt**. Nếu bị Access Denied, ghi chính xác lỗi và nhờ quản trị viên thực hiện trong phạm vi được duyệt; không tìm cách vượt UAC hoặc quyền bảo mật.

### 5.3. Chốt incident window

~~~powershell
Get-Date -Format o
Get-Date -AsUTC -Format o
Get-CimInstance Win32_OperatingSystem |
  Select-Object LastBootUpTime, Caption, Version, BuildNumber
~~~

Ghi timezone, boot time, thời điểm người dùng tái hiện và clock offset với server/peer. Windows event timestamps và packet capture timestamps phải được đối chiếu cùng chuẩn thời gian; đừng kết luận packet đi qua hai máy theo thứ tự microsecond nếu clock chưa đồng bộ.

### 5.4. Xác định adapter, route và endpoint

~~~powershell
# Adapter hiện có; tên và LinkSpeed chỉ là trạng thái local link
Get-NetAdapter |
  Format-Table Name, InterfaceDescription, Status, LinkSpeed

# IP, DNS và default gateway của interface
Get-NetIPConfiguration

# Route table và lựa chọn đường tới server
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Find-NetRoute -RemoteIPAddress 198.51.100.20
~~~

Find-NetRoute availability tùy Windows/NetTCPIP module; nếu không có, dùng route table và Test-NetConnection -DiagnoseRouting nếu phiên bản hỗ trợ. Route lookup hiện tại không nhất thiết phản ánh route/metric ở thời điểm incident, policy route của VPN hoặc path của process/container.

## 6. Liệt kê components và chọn đúng điểm capture

### 6.1. pktmon list

~~~powershell
# Liệt kê network components pktmon có thể quan sát trên máy
pktmon list
~~~

Output thường có component ID, tên/loại và mô tả tùy build. Đọc danh sách để nhận diện:

- Adapter vật lý mà traffic thực sự đi qua.
- Virtual NIC hoặc vEthernet nếu VM/Hyper-V tham gia.
- VPN adapter/NDIS filter nếu client kết nối qua VPN.
- Component TCP/IP hoặc network stack mà phiên bản hiển thị.
- vSwitch/bridge/extension nếu máy chạy virtualization.

**Không chọn tất cả components theo thói quen** nếu chỉ cần kiểm một interface và trace có thể rất lớn. Ngược lại, nếu mục tiêu là định vị nơi packet bị drop giữa các lớp, chỉ chọn NIC có thể làm mất điểm so sánh ở component sau. Một capture ngắn có filter hẹp với --comp all có thể hữu ích cho lần đầu, sau đó thu hẹp component khi đã hiểu path.

### 6.2. Component ID là cục bộ theo máy và thời điểm

Ghi bảng mapping trước khi capture:

| ID trong output | Component name | Loại | Vai trò trong flow | Được chọn? |
| --- | --- | --- | --- | --- |
| ID thực tế | Ethernet adapter | NIC/miniport | Wire-facing interface | Có/Không |
| ID thực tế | vEthernet / vSwitch | Virtual | Host/VM path | Có/Không |
| ID thực tế | VPN/filter component | NDIS/filter | Tunnel/security path | Có/Không |
| ID thực tế | TCP/IP-related component | Stack | IP/transport processing | Có/Không |

Các dòng “ID thực tế” phải điền từ pktmon list của incident, không sao chép ID của một máy khác. Nếu adapter bị recreate, driver update, VPN reconnect hoặc vSwitch thay đổi, component map có thể đổi.

### 6.3. Đừng nhầm adapter physical với VPN/virtual adapter

Ví dụ:

~~~text
App → TCP/IP → VPN virtual adapter
                  |
                  +-- inner packet: 10.20.0.10 → 10.30.0.20:443
                  |
                  v
              VPN encryption/filter
                  |
                  +-- outer packet: 198.51.100.10 → 203.0.113.10:UDP/4500
                  |
                  v
              Physical Ethernet/Wi-Fi NIC
~~~

Capture trên physical NIC có thể chỉ thấy outer VPN packets, còn virtual adapter có thể thấy inner IP flow. Một packet inner không match filter theo backend IP ở outer interface. Muốn xác định packet dừng ở đâu, cần map **inner và outer flows** và ghi component/adapter tương ứng.

## 7. pktmon filters: thu đúng traffic cần điều tra

Pktmon có bộ lọc capture riêng. Tên options/cách kết hợp criteria có thể khác giữa Windows builds; đọc help tại máy trước khi thêm filter:

~~~powershell
pktmon help filter
pktmon help filter add
pktmon filter list
~~~

### 7.1. Filter theo endpoint và port

Ví dụ một số bản hỗ trợ cú pháp:

~~~powershell
# Ví dụ lọc IP address và port của service cần điều tra
pktmon filter add -i 192.0.2.10 -p 443

# Ví dụ DNS port nếu sự cố liên quan resolver
pktmon filter add -p 53

# Kiểm tra filter thực tế đã cấu hình
pktmon filter list
~~~

Không giả định filter -i chỉ match source hoặc chỉ match destination; cần xem help của build và xác minh output bằng traffic lab. Khi cần chỉ định direction/protocol cụ thể, dùng đúng options mà pktmon help filter add trên máy hỗ trợ. Không sao chép cú pháp của tcpdump vào pktmon.

### 7.2. Trạng thái filter có thể được chia sẻ

Pktmon filters là cấu hình cho công cụ trên máy, không phải filter riêng tư gắn với một người dùng hoặc một cửa sổ PowerShell. Trước khi thêm/xóa:

1. Ghi pktmon filter list để lưu trạng thái hiện tại theo quy trình.
2. Xác minh có người khác đang chạy capture/monitor không.
3. Thêm filter hẹp cho endpoint/port được phép.
4. Kiểm tra lại pktmon filter list và xác nhận filter match traffic tái hiện.
5. Không dùng pktmon filter remove để xóa toàn bộ filters hiện có nếu chưa được owner cho phép và chưa lưu cấu hình trước đó.

Một số phiên bản có cách xóa filter theo tên/ID; hãy dùng help của bản cài. Nếu chỉ có lệnh remove toàn bộ, chỉ dùng trong một phiên diagnostic độc quyền đã được điều phối.

### 7.3. Filter quá hẹp có thể che mất bằng chứng

Ví dụ chỉ filter destination TCP 443 có thể không giữ:

- DNS UDP/TCP 53 xảy ra trước đó.
- ICMP Fragmentation Needed hoặc ICMPv6 Packet Too Big.
- VPN outer UDP/ESP thay vì inner TCP 443.
- TCP SYN-ACK/reply nếu filter chỉ khớp một chiều.
- Packet từ proxy/backend sau khi NAT hoặc connection proxy tạo tuple mới.
- IPv6 flow khi chỉ lọc IPv4 address.

Nếu nghi PMTU, VPN, DNS hoặc WFP filtering, thiết kế capture mở rộng vừa đủ cho ICMP/outer interface và cả hai hướng. Không thu toàn bộ traffic nhiều giờ khi một capture 15–30 giây có thể tái hiện triệu chứng.

## 8. Thu packet với pktmon: quy trình có giới hạn

### 8.1. Tạo thư mục đầu ra ngoài vùng repo

Ví dụ dùng thư mục tạm dành cho incident:

~~~powershell
$CaptureDir = Join-Path $env:TEMP 'Pktmon-Incident'
New-Item -ItemType Directory -Path $CaptureDir -Force | Out-Null
~~~

Đây là ví dụ để người vận hành chạy trên máy Windows được cấp quyền; không phải file thuộc dự án. Chọn volume đủ dung lượng, ACL phù hợp và retention ngắn theo chính sách.

### 8.2. Bắt đầu capture ngắn

Một cú pháp phổ biến trên Windows hiện đại:

~~~powershell
# Chạy PowerShell elevated, sau khi kiểm help/filter/component.
# --comp all tăng độ phủ component; filter phải đủ hẹp.
# --pkt-size 128 giới hạn số byte packet được lưu theo phiên bản.
pktmon start --capture --comp all --pkt-size 128 --file-name (Join-Path $CaptureDir 'incident.etl')
~~~

Nếu cần chỉ một component, thay all bằng component ID **đã xác minh từ pktmon list**. Với điều tra drop location, capture ở nhiều component liên quan thường hữu ích hơn một NIC đơn lẻ.

**Packet size:** giá trị 128 chỉ là ví dụ header-limited. Một packet có VLAN, IPv6 extension headers, encapsulation, TCP options hoặc tunnel headers có thể cần nhiều hơn để decode đầy đủ. Một số build hỗ trợ --pkt-size 0 để lưu toàn packet; chỉ dùng khi được phê duyệt và thật sự cần payload. Full capture có thể chứa credentials, tokens, personal data và application payload.

### 8.3. Tái hiện một lần và dừng

~~~powershell
# Sau khi bắt đầu, tái hiện đúng thao tác người dùng trong cửa sổ đã thống nhất.
# Ghi timestamp ngay trước/sau thao tác:
Get-Date -Format o

# ... người dùng thực hiện một request thử nghiệm được phép ...

Get-Date -Format o

# Dừng capture để flush trace
pktmon stop
~~~

Không để capture chạy vô thời hạn. Một cửa sổ ngắn có timestamp và một thao tác tái hiện rõ giúp phân biệt flow cần điều tra với traffic nền. Nếu không tái hiện được, ghi rõ capture không bao phủ sự kiện, không kết luận “không có packet drop”.

### 8.4. Kiểm counters của pktmon

~~~powershell
pktmon counters
~~~

pktmon counters hiển thị counters theo khả năng phiên bản và trạng thái monitor. Đọc help để biết counter scope/reset semantics. Ghi snapshot trước/sau nếu công cụ hỗ trợ và đừng coi tổng counters của pktmon là counters riêng cho một ứng dụng nếu chưa có filter/scope phù hợp. pktmon counters không thay thế Get-NetAdapterStatistics, driver counters hoặc Windows event logs.

## 9. Chuyển ETL thành văn bản và PCAPNG

### 9.1. Giữ file ETL gốc

Sau khi pktmon stop hoàn tất, xác nhận ETL tồn tại, kích thước hợp lý và timestamp đúng. ETL là nguồn gốc để xem metadata pktmon/drop/component. Không chỉ giữ bản pcapng nếu cần chứng minh vị trí drop.

### 9.2. Xuất bản văn bản để đọc component/drop

Một số phiên bản hỗ trợ:

~~~powershell
pktmon format (Join-Path $CaptureDir 'incident.etl') -o (Join-Path $CaptureDir 'incident.txt')
~~~

Output text thường dễ đọc packet records, component, direction, packet ID và drop information mà trace chứa. Cấu trúc/labels có thể thay theo build. Không chỉnh sửa file ETL gốc; giữ text export cùng version/tool information.

### 9.3. Chuyển sang PCAPNG cho Wireshark

Trên các phiên bản có subcommand etl2pcap:

~~~powershell
pktmon etl2pcap (Join-Path $CaptureDir 'incident.etl') --out (Join-Path $CaptureDir 'incident.pcapng')
~~~

Một số bản cũ dùng subcommand hoặc option khác (ví dụ pcapng và -o). Hãy kiểm pktmon help etl2pcap hoặc help tương ứng trước khi chạy. Không đổi tên file ETL thành .pcapng; đó không phải chuyển đổi định dạng.

PCAPNG có thể giúp xem Ethernet/IP/TCP/UDP, sequence/ACK, DNS/TLS metadata, packet timestamps và các frame được export. Nhưng một số metadata pktmon đặc thù về **drop reason/component/packet ID** có thể không giữ hoặc không hiển thị giống trong ETL text. Khi câu hỏi là “drop ở component nào”, phải đối chiếu ETL gốc.

### 9.4. Đối chiếu trong Wireshark

Một số display filters thường hữu ích sau khi chuyển đổi (nếu field được dissector nhận diện):

~~~text
ip.addr == 192.0.2.10
tcp.port == 443
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
tcp.flags.reset == 1
dns
tls.handshake.type == 1
icmp || icmpv6
~~~

Đây là **Wireshark display filters**, không phải cú pháp filter của pktmon hoặc netsh trace. Nếu packet không được decode, kiểm link type, truncation, protocol, IP family và version. tcp.analysis.retransmission là phân tích dựa trên packet đã thu, không phải drop reason của pktmon.

## 10. Đọc pktmon trace: component, direction, packet ID và drop reason

### 10.1. Bốn trường cần ghi

| Trường | Câu hỏi | Ghi chú |
| --- | --- | --- |
| **Timestamp** | Packet/drop xảy ra lúc nào? | So với app logs và peer clocks; ghi timezone/uncertainty |
| **Component ID/name** | Sự kiện được ghi ở đâu? | Mapping từ pktmon list trên đúng máy |
| **Direction** | Inbound hay outbound theo component? | Direction có thể được biểu diễn theo component/path; kiểm help/output |
| **Packet ID / drop reason** | Những observations có thể thuộc cùng packet? Vì sao bị loại? | ID cục bộ trong trace; reason có thể không rõ hoặc phụ thuộc driver |

### 10.2. Ví dụ trace minh họa

~~~text
Time             Component              Direction  Packet ID  Event
10:01:02.100     Ethernet NIC            RX         0x120      Packet
10:01:02.101     NDIS filter             RX         0x120      Packet
10:01:02.102     TCP/IP-related          RX         0x120      Packet

10:01:03.200     Ethernet NIC            RX         0x121      Packet
10:01:03.201     NDIS filter             RX         0x121      Packet
10:01:03.202     WFP-related component   RX         0x121      Drop: reason reported
~~~

Đây là **bản ghi giả định** để minh họa cách đọc, không phải output cố định của pktmon. Với packet 0x120, trace cho thấy packet được quan sát qua các component đã chọn. Với packet 0x121, drop event được ghi tại component WFP-related. Cần tra WFP provider/filter để biết policy cụ thể; không suy tên firewall rule nếu ETL không cung cấp.

### 10.3. Đường đi packet và điểm dừng

~~~text
NIC (RX)
  |
  v
NDIS filter
  |
  v
vSwitch / VPN / WFP (tùy topology)
  |
  v
IP/TCP stack
  |
  v
Socket
  |
  v
Application

Nếu có DROP event:
  component + direction + reason + timestamp
  là bằng chứng trực tiếp về nơi ghi nhận drop.
~~~

Nếu packet xuất hiện tại NIC nhưng không thấy ở TCP/IP, có thể component/filter/vSwitch/WFP ở giữa đã drop, nhưng chỉ khi **đã chọn đủ component**, capture filters bao phủ cả packet, trace không bị thiếu và đường đi được xác minh. Nếu không có explicit drop event, kết luận đúng là **“packet được quan sát ở A; không có observation tương ứng ở B trong trace này”**, không phải “B đã drop”.

### 10.4. Một packet có nhiều bản ghi không phải duplicate trên dây

Pktmon có thể ghi packet ở nhiều component; Wireshark PCAPNG sau export có thể hiện nhiều frames/copies với metadata interface/component khác nhau tùy build. Để phân biệt:

- So packet ID trong ETL, timestamp, component và packet content.
- So tuple, IP ID/fragment, TCP sequence/ACK, payload length.
- Kiểm tra direction và interface.
- Đối chiếu NIC wire capture hoặc capture peer nếu cần biết packet có thực sự được phát hai lần trên dây.

TCP retransmission thường có sequence range được gửi lại sau một khoảng thời gian; một packet copy tại NIC và NDIS trong cùng thời điểm không phải retransmission. Không đếm mọi frame pktmon export thành tổng số packet on-wire.

### 10.5. Drop reason là chứng cứ ở component, không phải root cause đầy đủ

Ví dụ drop event tại WFP có thể gợi ý filtering, nhưng để biết rule/provider:

1. Ghi component, layer/context và reason nguyên văn từ ETL.
2. Đối chiếu Windows Defender Firewall profile/log và policy hiệu lực.
3. Kiểm WFP callout/security agent/VPN/endpoint protection.
4. Ghép endpoint/port/protocol/direction và thời điểm.
5. Nếu cần, thu WFP/ETW diagnostics riêng theo quy trình được phê duyệt.

Drop event tại NIC/NDIS có thể liên quan driver/adapter/filter; vẫn cần driver counters, adapter event logs và vendor documentation. Không chuyển một drop reason chung thành kết luận “Windows Firewall chặn”.

## 11. Đối chiếu packet với adapter statistics và driver

pktmon cho biết packet events/drop events ở component; adapter statistics cung cấp một góc nhìn khác về traffic/errors/discards của interface. Hai nguồn phải được ghép theo **adapter, thời gian và hướng**.

### 11.1. Lấy adapter statistics

~~~powershell
# Chọn đúng adapter từ Get-NetAdapter, không đoán tên
Get-NetAdapterStatistics -Name 'Ethernet' | Format-List *

# Lấy tất cả adapters để đối chiếu virtual/physical interfaces
Get-NetAdapterStatistics | Format-Table Name, ReceivedBytes, ReceivedUnicastPackets, ReceivedDiscardedPackets, ReceivedPacketErrors, OutboundBytes, OutboundUnicastPackets, OutboundDiscardedPackets, OutboundPacketErrors
~~~

Property availability và tên có thể khác theo Windows build, NIC driver và adapter type. Dùng Format-List * để xem fields thực có trên máy; không giả định mọi adapter đều expose đủ errors/discards.

### 11.2. Cách đọc nhóm counters

| Counter thường gặp | Ý nghĩa khái quát | Cần thận trọng |
| --- | --- | --- |
| ReceivedBytes / OutboundBytes | Byte được adapter statistics ghi nhận theo chiều | Không đồng nhất với application goodput |
| ReceivedUnicastPackets / OutboundUnicastPackets | Packet unicast theo adapter accounting | Không nhất thiết gồm mọi broadcast/multicast |
| ReceivedDiscardedPackets | Packet bị discard ở receive path theo driver/OS accounting | Không tự chỉ ra lý do hoặc component |
| ReceivedPacketErrors | Lỗi nhận theo adapter statistics | Không luôn tương đương CRC/FCS |
| OutboundDiscardedPackets | Packet bị discard trên chiều phát theo accounting | Có thể do queue/resource/driver; không mặc định là firewall |
| OutboundPacketErrors | Lỗi phát theo adapter statistics | Cần đối chiếu NIC/driver/switch và hướng |

Một adapter ảo có thể trả counter khác adapter vật lý; các counter có thể tích lũy từ boot hoặc từ lúc driver khởi tạo. Ghi hai snapshot T0/T1, tính delta và xác minh interface không bị recreate/restart giữa hai lần đọc.

### 11.3. So với pktmon component

Ví dụ:

~~~text
pktmon:
  packet P-120 được thấy ở virtual adapter và vSwitch
  drop event tại một component sau đó

Get-NetAdapterStatistics:
  physical Ethernet RX/TX bytes tiếp tục tăng
  discard counter không đổi

Suy luận:
  Drop event có thể xảy ra trên đường virtual/filter
  trước khi packet được tính vào adapter vật lý.
  Cần kiểm component mapping và packet direction.
~~~

Đây là ví dụ mô phỏng. Không phải mọi packet drop đều làm adapter discarded counter tăng; cũng không phải mọi adapter counter tăng đều có drop event tương ứng trong pktmon.

### 11.4. Lấy counter delta an toàn

~~~powershell
$T0 = Get-Date
$Before = Get-NetAdapterStatistics -Name 'Ethernet'

# Tái hiện một thao tác được phép trong cửa sổ đã thống nhất.
# Đợi khoảng đo phù hợp, không tạo traffic flood.
Start-Sleep -Seconds 10

$T1 = Get-Date
$After = Get-NetAdapterStatistics -Name 'Ethernet'

[pscustomobject]@{
    StartTime = $T0.ToString('o')
    EndTime = $T1.ToString('o')
    RxBytesDelta = $After.ReceivedBytes - $Before.ReceivedBytes
    RxDiscardDelta = $After.ReceivedDiscardedPackets - $Before.ReceivedDiscardedPackets
    RxErrorDelta = $After.ReceivedPacketErrors - $Before.ReceivedPacketErrors
    TxBytesDelta = $After.OutboundBytes - $Before.OutboundBytes
    TxDiscardDelta = $After.OutboundDiscardedPackets - $Before.OutboundDiscardedPackets
    TxErrorDelta = $After.OutboundPacketErrors - $Before.OutboundPacketErrors
}
~~~

Đoạn script là mẫu đọc-only; có thể cần chỉnh property theo adapter. Nếu một property không tồn tại, dừng và kiểm Format-List * thay vì tự thay bằng field gần giống. Delta âm có thể là counter reset/interface recreation, không được lấy trị tuyệt đối để che sự kiện.

## 12. TCP, UDP và socket trên Windows

pktmon cho biết packet đi qua component nào; socket view giúp kiểm tra liệu TCP/UDP stack có tạo hoặc giao dữ liệu cho endpoint ứng dụng hay không.

### 12.1. Xem TCP connections

~~~powershell
# Kết nối TCP đang established
Get-NetTCPConnection -State Established |
  Sort-Object RemoteAddress, RemotePort |
  Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# Tập trung vào port đích 443
Get-NetTCPConnection -RemotePort 443 |
  Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# netstat thay thế nếu NetTCPIP module không khả dụng
netstat -ano
netstat -s -p tcp
~~~

OwningProcess là PID, không phải tên ứng dụng; nếu cần ánh xạ và có quyền:

~~~powershell
Get-Process -Id 1234
~~~

Thay PID bằng giá trị thật từ output. Không chia sẻ danh sách connections/processes rộng rãi vì có thể lộ địa chỉ nội bộ, service ports và process names.

### 12.2. Xem TCP statistics tổng hợp

~~~powershell
# Nếu NetTCPIP cmdlet được Windows build cung cấp
Get-NetTCPStatistics | Format-List *

# Thống kê TCP từ netstat
netstat -s -p tcp
~~~

Các field như segments received/sent/retransmitted hoặc connection failures là **counters tổng hợp theo scope của hệ điều hành**. Chúng không gắn trực tiếp với một process hay packet ID trong pktmon. Ghi delta theo cùng thời điểm và so với packet trace của flow cụ thể.

### 12.3. UDP endpoints và socket

~~~powershell
# UDP listeners/endpoints
Get-NetUDPEndpoint |
  Sort-Object LocalPort |
  Format-Table LocalAddress, LocalPort, OwningProcess

# UDP protocol statistics
netstat -s -p udp
~~~

UDP không có TCP handshake, sequence/ACK hoặc retransmission tự động tương đương TCP. Packet xuất hiện ở NIC nhưng không được ứng dụng đọc có thể do WFP, IP/UDP validation, socket binding, receive buffer, process scheduling hoặc packet tới sai port.

### 12.4. Listen socket và backlog

~~~powershell
# TCP listener
Get-NetTCPConnection -State Listen |
  Sort-Object LocalPort |
  Format-Table LocalAddress, LocalPort, State, OwningProcess

# Kết nối và trạng thái theo port cần điều tra
Get-NetTCPConnection -LocalPort 443
~~~

Listener tồn tại không chứng minh accept queue không đầy hoặc application đang xử lý kịp. Nếu pktmon thấy SYN vào host nhưng client không hoàn tất handshake, đối chiếu SYN-ACK, Windows Firewall/WFP, TCP statistics, application listener, CPU và Event Logs. Không tăng backlog/registry values chỉ vì có connect timeout.

### 12.5. TCP retransmission không chỉ ra hop bị mất

Nếu netstat TCP retransmitted tăng và Wireshark thấy sequence range lặp, đó là dấu hiệu TCP recovery. Packet có thể bị mất trên LAN/WAN, bị drop ở host/driver/filter, ACK bị mất, packet reorder hoặc capture bị thiếu. pktmon có thể định vị một số drop **trong Windows stack**, nhưng nếu packet đã rời physical NIC và không đến peer thì cần capture/telemetry ở peer hoặc gateway để khoanh đoạn bên ngoài máy Windows.

## 13. Windows Event Log, firewall và WFP

### 13.1. Đọc System log theo thời gian

~~~powershell
$Start = Get-Date '2026-12-08 10:00:00'
$End = Get-Date '2026-12-08 10:05:00'

Get-WinEvent -FilterHashtable @{
    LogName = 'System'
    StartTime = $Start
    EndTime = $End
} |
Where-Object {
    $_.ProviderName -match 'NDIS|Tcpip|Netwtw|e1|NetAdapter|Kernel-PnP'
} |
Select-Object TimeCreated, ProviderName, Id, LevelDisplayName, Message
~~~

Provider names khác nhau theo driver vendor, Windows build và hardware. Bộ lọc trên chỉ là ví dụ; cần xem full System log trong cửa sổ sự cố nếu chưa biết provider. Event ID cũng không có một mapping chung cho mọi NIC.

### 13.2. Xem trạng thái Windows Defender Firewall

~~~powershell
Get-NetFirewallProfile |
  Format-List Name, Enabled, LogFileName, LogBlocked, LogAllowed

netsh advfirewall show allprofiles
~~~

Đây là lệnh đọc trạng thái. Firewall log có thể bị tắt, đường dẫn khác hoặc không ghi mọi loại drop. Không thấy dòng trong pfirewall.log không chứng minh WFP không block: third-party callouts, IPsec, security agent và các WFP layers khác có thể tham gia.

### 13.3. WFP không chỉ là một rule Windows Firewall

Windows Filtering Platform là framework filtering của Windows; Windows Defender Firewall là một consumer, và nhiều security/VPN products có thể cài callouts/providers riêng. Một drop event ở WFP-related component không nhất thiết do rule inbound/outbound mà người quản trị nhìn thấy trong GUI.

Khi nghi WFP:

1. Ghi packet tuple, direction, component, timestamp và drop reason từ ETL.
2. Kiểm firewall profile và logging configuration.
3. Đối chiếu VPN/endpoint protection/EDR/antivirus logs trong cùng cửa sổ.
4. Nếu được phê duyệt, lấy WFP state/diagnostic trace theo tài liệu Windows build.
5. Yêu cầu owner xác định filter/callout/provider tương ứng trước khi thay policy.

Một số máy hỗ trợ lệnh đọc trạng thái WFP:

~~~powershell
netsh wfp show state
~~~

Output có thể rất lớn và chứa thông tin nhạy cảm về providers, filters, layers và policy. Chỉ xuất/lưu trong vị trí hạn chế quyền; đọc help của netsh trên máy trước khi dùng tùy chọn ghi file. Không tự chạy các thao tác reset firewall hoặc xóa WFP filters để thử.

### 13.4. Phân biệt firewall block với application reject

| Dấu vết | Giả thuyết | Cần xác minh |
| --- | --- | --- |
| pktmon ghi drop tại WFP component, có reason liên quan filtering | WFP policy/callout có thể loại packet | WFP provider/filter và policy logs |
| SYN tới TCP stack, host trả RST | Không có listener hoặc stack/policy chủ động reject | Listener state, process logs, WFP |
| TCP handshake hoàn tất, HTTP trả 403/429 | Application/auth/API policy | Web/API access logs; không phải packet drop mặc định |
| SYN rời client NIC nhưng không thấy reply | Có thể drop ngoài host hoặc return path | Gateway/server capture, route, firewall logs hai đầu |
| TLS handshake thất bại sau TCP established | TLS/certificate/protocol policy | Schannel/application logs, server certificate/ALPN |

Không dùng từ “firewall block” cho mọi timeout. Một HTTP 403 là response ứng dụng; một TCP RST là sự kiện transport; một WFP drop event là sự kiện filtering ở host. Ba hiện tượng này cần bằng chứng khác nhau.

## 14. DNS, route, TCP, TLS và HTTP: pktmon đứng ở đâu trong chẩn đoán?

pktmon định vị packet trong stack Windows, nhưng cần đặt nó vào đúng câu hỏi protocol.

### 14.1. DNS: packet query có đến adapter và stack không?

~~~powershell
# Cấu hình DNS hiện tại của adapter
Get-DnsClientServerAddress

# Cache DNS của client
Get-DnsClientCache

# Truy vấn thử hostname trong phạm vi được phép
Resolve-DnsName api.example.com
~~~

Nếu DNS query không thấy trong pktmon:

- Có thể cache đã trả lời, query không phát ra mạng.
- DNS client dùng resolver/interface khác, VPN split DNS hoặc NRPT.
- Query dùng DoH/DoT hoặc proxy/resolver nội bộ thay vì UDP/TCP 53 plaintext.
- Filter/component selection không bao phủ packet.
- Query xảy ra ngoài capture window.

Nếu pktmon thấy query ở NIC nhưng có drop event tại WFP/NDIS, kiểm policy/provider tương ứng. Nếu thấy query rời NIC mà không có response ở máy, cần kiểm resolver, route và capture phía resolver/gateway. Không kết luận DNS server lỗi từ việc client không có packet response trong một capture đơn lẻ.

### 14.2. Routing và interface selection

~~~powershell
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Get-NetIPInterface
Find-NetRoute -RemoteIPAddress 198.51.100.20

# TCP reachability cơ bản tới endpoint được phép
Test-NetConnection 198.51.100.20 -Port 443 -InformationLevel Detailed
~~~

Test-NetConnection kiểm tra một phần reachability/TCP connect; nó không đo HTTP status, TLS trust, throughput hay packet loss end-to-end. VPN, interface metric, policy routing, IPv6 preference và route cache có thể làm đường khác dự đoán.

### 14.3. TCP handshake

Trong ETL/PCAPNG, đối chiếu:

~~~text
Client → Server: SYN
Server → Client: SYN-ACK
Client → Server: ACK
~~~

Nếu pktmon thấy SYN ở NIC RX nhưng drop tại component nội bộ, đó là dấu vết host-side. Nếu SYN được thấy ở NIC outbound nhưng không thấy trên server, cần capture phía server/gateway. Nếu SYN-ACK tới NIC nhưng không được giao lên TCP/IP, tìm component/filter drop. Nếu handshake hoàn tất nhưng app không accept, xem listener/worker/backlog.

### 14.4. TLS: packet transport có thể tốt nhưng handshake vẫn lỗi

TCP established chỉ chứng minh transport connection state. TLS có thể lỗi do certificate chain, hostname/SNI, TLS version/cipher policy, Schannel, mTLS, proxy interception hoặc clock. pktmon có thể giúp xác định ClientHello/ServerHello packets đi qua stack và có bị drop; **không tự giải mã toàn bộ TLS application data**.

Windows Schannel/application logs và proxy logs thường cần thiết để xác định certificate validation hoặc alert bị mã hóa. Không tắt certificate validation, TLS inspection hoặc mTLS để “thử cho dễ”.

### 14.5. HTTP/gRPC: response ứng dụng khác packet drop

Nếu TCP/TLS thành công và server gửi encrypted application data, pktmon không cho biết HTTP status nếu nội dung mã hóa. Đối chiếu:

- IIS/HTTP.sys, reverse proxy hoặc API gateway access/error logs.
- Request/correlation/trace ID.
- HTTP status, TTFB, upstream connect/response time.
- gRPC method, deadline, status/trailers ở endpoint logs.
- Application worker, thread pool, database và dependency metrics.

Một HTTP 502/504 có thể được proxy tạo khi upstream chậm; không mặc định packet bị Windows drop. Ngược lại, packet bị WFP drop trước socket có thể khiến ứng dụng không có log request. Phải ghép hai nguồn.

## 15. Hyper-V, vSwitch, VPN và container network

### 15.1. Hyper-V host và VM

~~~text
VM application
    |
VM virtual NIC
    |
Hyper-V virtual switch
    |             |
    |             +-- Host vNIC (vEthernet)
    |
Physical uplink NIC
    |
External network
~~~

Một packet có thể được quan sát ở VM vNIC, vSwitch extension, host vNIC và physical uplink. Nếu chỉ capture physical NIC, traffic giữa hai VM trên cùng vSwitch có thể không xuất hiện ở đó. Nếu chỉ capture host vNIC, traffic VM-to-VM có thể đi một virtual path khác.

Các lệnh đọc trạng thái khi có quyền:

~~~powershell
Get-VMSwitch
Get-VMNetworkAdapter -All
Get-NetAdapter -IncludeHidden
~~~

Availability phụ thuộc Hyper-V role/module và quyền. Không tự thay switch extension, VLAN, port ACL hoặc VM network adapter trong bước chẩn đoán.

### 15.2. VPN: phân biệt inner và outer packet

~~~text
Inner flow:
  10.20.0.10:53000 → 10.30.0.20:443/TCP

VPN encapsulation:
  encrypted inner packet

Outer flow:
  198.51.100.10:500 → 203.0.113.10:4500/UDP
~~~

Ở VPN virtual adapter có thể thấy inner tuple; ở physical NIC có thể chỉ thấy outer peer. Pktmon component map có thể giúp xác định packet được quan sát trước/sau một filter hoặc tunnel component nếu build/driver expose điểm đó. Không giả định một packet ID giữ nguyên giữa inner packet và outer encapsulated packet.

### 15.3. Container và HNS/virtual network

Windows containers có thể dùng Hyper-V isolation, process isolation, HNS, vSwitch, NAT hoặc overlay. Packet path tùy mode và host configuration. Một interface vEthernet trên host không nhất thiết đại diện toàn bộ container traffic. Xác định:

- Container ID/workload và isolation mode.
- HNS network/endpoint, vSwitch và adapter tương ứng theo quyền.
- IP/port trước/sau NAT.
- Điểm capture host vs container/VM boundary.
- Policy của Windows Firewall, HNS, vSwitch và security extensions.

Không đọc hoặc xuất toàn bộ endpoint/network configuration của nhiều tenants nếu sự cố chỉ liên quan một workload.

### 15.4. Khi component không xuất hiện trong pktmon list

Có thể driver/OS không expose component, component không hỗ trợ capture, virtual path được offload, hoặc build không có provider tương ứng. **Không thấy component trong danh sách không chứng minh component đó không tồn tại trong packet path**. Khi cần, dùng telemetry của Hyper-V/HNS/VPN vendor hoặc capture ở hai phía ranh giới.

## 16. Tình huống chẩn đoán có lời giải

### Tình huống A — SYN tới NIC nhưng bị drop ở WFP

**Bối cảnh:** Client không kết nối được TCP 443 vào máy Windows Server.

**Bằng chứng:** pktmon trace ghi SYN ở physical NIC và NDIS component, sau đó có drop event tại WFP-related component. Windows Firewall/WFP diagnostics cùng timestamp chỉ ra provider/filter cần điều tra.

**Nhận định:** Có bằng chứng packet bị loại trong WFP path của host. Cần xác minh đúng filter/callout và owner policy; không chỉ dựa component name để nói một inbound firewall rule cụ thể đã block.

### Tình huống B — SYN-ACK được gửi nhưng không rời đúng interface

**Bối cảnh:** Server có listener, client timeout, pktmon thấy SYN tới server.

**Bằng chứng:** Trace cho thấy SYN vào TCP/IP, server tạo SYN-ACK, packet outbound xuất hiện ở TCP/IP nhưng có drop event ở một component filter/virtual path trước physical NIC. Adapter counters không tăng TX bytes tương ứng.

**Nhận định:** Nghi vấn nằm trên host outbound path sau TCP/IP. Kiểm component/drop reason, VPN/NDIS/WFP filters và route/interface selection; cần capture peer để xác nhận SYN-ACK không tới client.

### Tình huống C — Không thấy packet ở component sau nhưng không có drop event

**Bối cảnh:** Packet xuất hiện ở NIC nhưng không thấy ở TCP/IP trong ETL.

**Bằng chứng:** Component capture chỉ chọn NIC và một component khác; filter hẹp theo port, không bao gồm ICMP hoặc inner/outer VPN path.

**Nhận định:** Chưa thể kết luận drop. Capture thiếu component hoặc filter có thể che packet. Liệt kê components, mở rộng có kiểm soát và tái hiện lại.

### Tình huống D — Một packet xuất hiện nhiều lần, không phải retransmission

**Bối cảnh:** PCAPNG export từ pktmon có nhiều frames trông giống nhau.

**Bằng chứng:** ETL cho thấy cùng packet ID ở NIC, NDIS filter và vSwitch trong một khoảng thời gian rất ngắn; tuple và TCP sequence trùng nhau.

**Nhận định:** Đây là các observations của cùng packet tại nhiều components, không tự động là duplicate trên wire. Đối chiếu ETL packet IDs và capture NIC/peer trước khi đếm retransmissions.

### Tình huống E — VPN inner flow mất nhưng outer tunnel vẫn chạy

**Bối cảnh:** Ứng dụng qua VPN timeout; physical NIC vẫn có UDP 4500 packets hai chiều.

**Bằng chứng:** Outer tunnel traffic tiếp tục, nhưng trace ở virtual adapter/inner path có drop event hoặc không thấy packet tới TCP/IP; VPN client logs ghi policy/session event tương ứng.

**Nhận định:** Tunnel outer connectivity không bảo đảm inner packet được chuyển tới socket. Kiểm VPN component, policy, route, MTU và inner/outer mapping. Không kết luận ISP drop chỉ vì app không nhận.

### Tình huống F — Hyper-V VM không thấy ở physical capture

**Bối cảnh:** Hai VM cùng host giao tiếp nhưng capture trên physical uplink không có packet.

**Bằng chứng:** VM traffic được quan sát tại virtual NIC/vSwitch components; không có reason drop và hai VM logs xác nhận kết nối.

**Nhận định:** Traffic VM-to-VM có thể được chuyển trong virtual switch và không đi ra physical NIC. Chọn đúng virtual components để phân tích; không coi physical capture trống là packet bị mất.

### Tình huống G — Driver/NIC drop có adapter counter tăng

**Bối cảnh:** Inbound packet không tới TCP stack; user báo timeout.

**Bằng chứng:** pktmon drop event ở NIC/NDIS receive path; Get-NetAdapterStatistics ReceivedDiscardedPackets tăng trong cùng cửa sổ, driver logs có reset/no-buffer event và switch counters có dấu hiệu tương ứng.

**Nhận định:** Receive NIC/driver path là vùng lỗi có bằng chứng mạnh. Cần xác định nguyên nhân cụ thể bằng driver version, firmware, ring/queue telemetry và switch peer; không tự thay driver hoặc ring sizes ngoài change process.

### Tình huống H — TCP handshake hoàn tất nhưng HTTP 504

**Bối cảnh:** Client nhận 504 từ reverse proxy; pktmon cho thấy TCP packets hai chiều và TLS records đi qua host.

**Bằng chứng:** Không có host-side drop event cho flow trong trace; proxy access log ghi upstream timeout, backend log có worker/DB delay.

**Nhận định:** Packet capture không hỗ trợ giả thuyết Windows stack drop. Chuyển trọng tâm sang proxy/backend application path; 504 là kết quả HTTP ở tầng ứng dụng.

### Tình huống I — DNS UDP query bị drop ở host

**Bối cảnh:** Windows client không phân giải hostname trong một VLAN.

**Bằng chứng:** pktmon thấy DNS query ở NIC RX/TX path theo hướng phù hợp và ghi drop event tại WFP-related component; DNS Client log ghi timeout. Query thử từ một resolver/host khác thành công.

**Nhận định:** Có bằng chứng host filtering ảnh hưởng DNS query/response cụ thể. Xác minh policy/provider và đúng chiều packet; không đổi DNS server nếu chưa xác định packet nào bị drop.

### Tình huống J — Packet không được capture vì filter một chiều

**Bối cảnh:** Trace chỉ có SYN đi ra, kỹ sư kết luận server không trả SYN-ACK.

**Bằng chứng:** Filter đã cấu hình chỉ match source IP hoặc chiều đi; capture peer và pktmon filter help cho thấy response không nằm trong phạm vi filter.

**Nhận định:** Không có bằng chứng server im lặng. Điều chỉnh filter theo cú pháp phiên bản để bao gồm cả hai chiều và capture lại trong cửa sổ ngắn.

### Tình huống K — TLS alert không đọc được nhưng packet vẫn đi qua

**Bối cảnh:** TCP established; ứng dụng báo TLS certificate failure, pktmon không ghi drop.

**Bằng chứng:** Client Schannel/application log ghi certificate validation error; trace cho thấy handshake packets qua NIC/stack, payload TLS sau đó không thể đọc hoàn toàn.

**Nhận định:** Lỗi TLS ở endpoint có thể xảy ra mà không có packet drop. Dùng Schannel/client/server logs và certificate chain validation; không tắt TLS verification để “sửa mạng”.

### Tình huống L — UDP 443 không được nhận diện là QUIC

**Bối cảnh:** pktmon/PCAPNG có UDP 443 nhưng Wireshark filter quic không match.

**Bằng chứng:** UDP datagrams được capture, nhưng QUIC version/dissector support hoặc packet đầu handshake không có trong cửa sổ; endpoint logs cho biết ứng dụng thử HTTP/3 rồi fallback.

**Nhận định:** UDP 443 không tự chứng minh QUIC, và filter quic không match không loại trừ QUIC. Kiểm phiên bản dissector, capture window, packet đầu và application telemetry.

## 17. Quy trình 9 bước từ triệu chứng đến vị trí drop

~~~text
User/app symptom
      |
      v
Chốt flow: IP, port, protocol, direction, time
      |
      v
Xác định adapter/route/VPN/vSwitch
      |
      v
pktmon list: map component IDs
      |
      v
pktmon filter: phạm vi hẹp, đủ hai chiều
      |
      v
pktmon start: capture ngắn, đúng components
      |
      v
pktmon stop: giữ ETL gốc
      |
      v
format / etl2pcap: đọc component và protocol
      |
      v
Ghép drop reason, adapter stats, WFP,
socket, Event Log và peer capture
      |
      v
Kết luận có giới hạn + bước kiểm chứng
~~~

### Bước 1 — Chốt triệu chứng và flow

Ghi hostname, IP thực, port, protocol, source/destination, direction theo góc nhìn host, timestamp và lỗi nguyên văn. Phân biệt DNS timeout, TCP connect timeout, TLS alert, HTTP 502/504 và UDP loss.

### Bước 2 — Xác định network path

Dùng Get-NetAdapter, Get-NetIPConfiguration, Get-NetRoute và Find-NetRoute nếu hỗ trợ. Ghi physical/virtual adapter, VPN, Hyper-V/vSwitch, NAT và interface mà flow thật sự đi qua.

### Bước 3 — Ghi component map

Chạy pktmon list và lưu ID/name/type từ chính máy sự cố. Đánh dấu component cần theo dõi ở inbound/outbound. Không sao chép ID giữa máy hoặc giữa các lần capture.

### Bước 4 — Kiểm filter và phạm vi

Đọc pktmon help filter/add, lưu pktmon filter list hiện tại, xác định criteria đủ hai chiều và những packet phụ trợ như DNS/ICMP/VPN outer. Không xóa filter người khác đang dùng.

### Bước 5 — Capture ngắn

Bắt đầu pktmon với component phù hợp, packet size tối thiểu đủ phân tích, file ETL ở thư mục hạn chế quyền. Tái hiện đúng một thao tác, ghi timestamp và dừng ngay sau đó.

### Bước 6 — Phân tích ETL trước

Dùng pktmon format để xem packet/drop events, component IDs/names, direction, packet ID và reason. Xác định explicit drop event; phân biệt với việc không thấy packet ở component tiếp theo.

### Bước 7 — Chuyển PCAPNG để phân tích protocol

Nếu phiên bản hỗ trợ, dùng pktmon etl2pcap và mở trong Wireshark. Kiểm tra TCP handshake/retransmission, DNS, ICMP, TLS metadata và tuple; giữ ETL gốc vì PCAPNG có thể không giữ đầy đủ drop/component metadata.

### Bước 8 — Đối chiếu độc lập

Ghép Get-NetAdapterStatistics, driver/NDIS events, WFP/Firewall logs, Get-NetTCPConnection, netstat, application logs và capture peer. Dùng cùng time window và ghi clock offset.

### Bước 9 — Báo cáo đúng mức chứng cứ

Nêu component đã ghi drop, hoặc packet được quan sát ở A nhưng không thấy ở B. Ghi lý do đã biết/chưa biết, capture limitations, giả thuyết cạnh tranh và phép thử an toàn tiếp theo. Không tự thay firewall, VPN, NIC driver hoặc route để kiểm chứng.

## 18. Khi pktmon không ghi nhận packet hoặc drop event

Một trace trống hoặc không có drop events **không đồng nghĩa stack không có lỗi**. Cần xem lần lượt khả năng công cụ không quan sát đúng điểm, phạm vi filter sai, hoặc packet chưa đi tới Windows host.

### 18.1. Ma trận kiểm tra trace trống

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra tiếp |
| --- | --- | --- |
| File ETL rỗng/không tạo | Capture chưa start, thiếu quyền, sai option/path, lệnh lỗi | Đọc output/exit code, pktmon help start, kiểm file và quyền |
| Có ETL nhưng không có packet | Filter quá hẹp, sai IP/port, sai interface/component, sự kiện ngoài cửa sổ | pktmon filter list, pktmon list, tái hiện có timestamp |
| Có packet ở NIC nhưng không ở component dự kiến | Component chưa được chọn/không expose, đường vSwitch/VPN khác | Mở rộng component có kiểm soát, map route/virtual path |
| Có packet event nhưng không có drop event | Packet có thể đã được xử lý; điểm drop nằm ngoài host hoặc không được provider ghi | Capture peer/gateway, adapter counters, app logs |
| Có UDP nhưng không thấy QUIC | Port không phải QUIC, thiếu Initial, version/dissector không hỗ trợ | Endpoint telemetry, mở rộng capture đầu phiên |
| Có TCP SYN nhưng không có SYN-ACK | Reply chưa đến, sai filter direction, capture thiếu, host không trả | Kiểm cả hai chiều, server stack, route, firewall/WFP |
| Có TCP handshake nhưng app không nhận request | TLS/app error, listener/worker, socket/process path | Schannel, HTTP/gRPC logs, Get-NetTCPConnection |
| pktmon reports drop nhưng không có reason rõ | Driver/component không cung cấp reason chi tiết | Ghi nguyên văn, kiểm driver/WFP/vendor logs |

### 18.2. Kiểm tra command output và file

Sau mỗi lệnh capture/convert, lưu:

- Command line thực tế và output.
- Exit code nếu gọi từ script/terminal có hỗ trợ.
- Thời điểm start/stop.
- ETL path, file size, modified time.
- Phiên bản Windows, pktmon help và component map.

Không chỉ dựa trên việc file tồn tại. Một ETL nhỏ có thể là capture đúng nhưng traffic ít; một ETL lớn có thể chứa rất nhiều traffic nền không liên quan. Kiểm nội dung bằng pktmon format và đối chiếu một thao tác đã biết.

### 18.3. Component coverage và hardware offload

Một số packet path có thể được xử lý bởi NIC hardware offload, Hyper-V switch, vSwitch extension, VPN driver hoặc security filter không expose đầy đủ events cho pktmon. RSS, VMQ, checksum/segmentation offload và NIC teaming có thể làm packet được phân phối/biến đổi trước hoặc sau điểm capture. Vì vậy:

- Không coi pktmon là một tap vật lý độc lập nằm ngoài mọi offload.
- So adapter statistics, driver counters và peer capture.
- Ghi offload state khi liên quan, nhưng không tắt offload chỉ để “làm trace đẹp”.
- Nếu cần, thu thêm trace ETW/provider chuyên biệt hoặc dùng switch mirror/capture ở peer theo quyền.

### 18.4. Packet bị drop trước khi tới máy Windows

Nếu packet không xuất hiện ở NIC component và adapter counters không ghi nhận arrival, nó có thể chưa tới host. Những điểm cần kiểm nằm ngoài pktmon host:

- Switch/VLAN/ACL, router, firewall hoặc load balancer upstream.
- Cloud security group/network ACL/virtual network path.
- VPN underlay peer, ISP route hoặc upstream policer.
- Server gửi response qua route/interface khác.

Lúc này cần capture ở peer hoặc gateway và đồng bộ timestamp; pktmon trên host không thể chỉ ra packet đã bị drop ở một router xa mà nó không quan sát.

## 19. Kết hợp pktmon với các nguồn Windows khác

### 19.1. Bảng nguồn dữ liệu theo câu hỏi

| Câu hỏi | Nguồn nên đối chiếu | Giá trị |
| --- | --- | --- |
| Adapter có link/traffic không? | Get-NetAdapter, Get-NetAdapterStatistics | Link state, speed, bytes/errors/discards |
| Driver/NIC có reset hoặc lỗi? | System Event Log, vendor diagnostics, adapter stats | Link events, driver reset, error counters |
| Packet bị drop ở Windows component nào? | pktmon ETL và pktmon format | Component, direction, packet ID, drop reason nếu có |
| Firewall/WFP có policy liên quan? | Firewall profile/log, WFP state/diagnostics, security product logs | Provider/filter/policy context |
| TCP socket có tồn tại? | Get-NetTCPConnection, netstat, process logs | State, tuple, PID |
| UDP endpoint có bind port? | Get-NetUDPEndpoint, netstat -s -p udp | Listener/endpoints, aggregate UDP counters |
| DNS client đã query/resolution ra sao? | Resolve-DnsName, Get-DnsClientCache, DNS Client event log | Cache, resolver config, client-side error |
| TLS handshake thất bại ở đâu? | Schannel/Application logs, proxy/server TLS logs | Certificate, protocol, trust, alert context |
| HTTP/gRPC request có tới ứng dụng? | IIS/HTTP.sys/proxy/API/application logs | Request ID, status, TTFB, upstream timing |
| Wi-Fi link có radio issue? | WLAN AutoConfig events, WLAN report, AP controller telemetry | Roaming, signal, retries, disconnects |

### 19.2. WLAN và adapter wireless

Nếu sự cố chỉ xảy ra qua Wi-Fi, pktmon có thể cho thấy packet đi qua wireless adapter stack, nhưng không giải thích đầy đủ radio retries/airtime. Đối chiếu:

~~~powershell
netsh wlan show interfaces
netsh wlan show drivers
netsh wlan show wlanreport
~~~

WLAN report có thể tạo HTML report chứa SSID, BSSID, thời gian kết nối, adapter và thông tin mạng nhạy cảm. Chỉ tạo/xuất trong phạm vi được phép. AP/controller telemetry về RSSI/SNR, channel utilization, retry rate và roaming có thể cần để xác định radio path.

### 19.3. Schannel và TLS

TLS errors có thể được ghi trong System/Application logs tùy cấu hình, version và client/server component. Dùng Get-WinEvent trong đúng cửa sổ và xem provider/message thay vì chỉ lọc một Event ID được sao chép từ một máy khác. TLS 1.3 mã hóa nhiều handshake messages; pktmon/PCAPNG không tự cho biết certificate validation failure nếu không có endpoint log.

### 19.4. WFP state và firewall logs

Firewall profile cho biết logging được bật ở mức nào; WFP state có thể cho thấy filters/providers hiện tại nhưng không tự chứng minh filter nào đã xử lý packet cụ thể. Ghép thời gian và packet tuple từ ETL với policy state, firewall log và vendor callout logs. Nếu cần WFP capture sâu hơn, dùng tài liệu/owner của Windows build và ghi rõ trace scope; không reset firewall hoặc gỡ security agent để thử.

### 19.5. Counter performance và sampling

Windows Performance Monitor có thể theo dõi counters network interface/TCP, nhưng tên counter và locale có thể khác. Có thể khám phá counter sets:

~~~powershell
Get-Counter -ListSet '*Network Interface*'
Get-Counter -ListSet '*TCP*'
~~~

Sau khi xác định counter path có trên máy, lấy mẫu ngắn:

~~~powershell
# Thay counter path bằng tên thực từ Get-Counter -ListSet.
Get-Counter -Counter '\Network Interface(*)\Bytes Total/sec' -SampleInterval 1 -MaxSamples 5
~~~

Tên tiếng Anh trong ví dụ có thể không tồn tại trên Windows localized hoặc build khác. Không copy path này rồi kết luận counter không có; khám phá bằng ListSet và ghi tên thực tế. Sampling interval 1 giây cũng có thể bỏ microbursts ngắn.

## 20. Các lỗi suy luận thường gặp

1. **Không thấy packet ở component sau rồi kết luận component đó drop.** Cần explicit drop event hoặc đối chứng capture đầy đủ.
2. **Coi mọi packet copy là retransmission.** pktmon có thể quan sát cùng packet tại nhiều components.
3. **Coi packet ID là global ID.** ID chỉ có ý nghĩa trong trace/session theo phạm vi công cụ.
4. **Dùng component ID từ máy khác.** ID phải lấy từ pktmon list trên đúng host và thời điểm.
5. **Chỉ capture NIC khi cần định vị giữa NDIS/WFP/vSwitch.** Thiếu component observations thì không thể xác định đoạn trong host.
6. **Chọn --comp all nhưng không filter, để trace chạy lâu.** File phình to, chứa dữ liệu nhạy cảm và khó tìm flow.
7. **Dùng filter một chiều.** Có thể bỏ SYN-ACK, ACK, response hoặc ICMP.
8. **Chỉ filter TCP 443 khi nghi PMTU/VPN/DNS.** Có thể bỏ ICMP, UDP outer, DNS và proxy upstream.
9. **Coi UDP 443 là QUIC.** Phải xác nhận protocol/dissector/endpoint telemetry.
10. **Coi PCAPNG export giữ mọi drop/component metadata.** ETL gốc vẫn là nguồn cần giữ.
11. **Coi drop reason chung là tên firewall rule.** Cần provider/filter/policy evidence.
12. **Coi Get-NetAdapterStatistics là per-process counters.** Đây là adapter-level statistics.
13. **Coi LinkSpeed là end-to-end bandwidth.** Nó chỉ mô tả local link negotiation.
14. **Coi TCP established là TLS/HTTP thành công.** TCP, TLS và application là các tầng khác nhau.
15. **Coi HTTP 403/429/502 là packet drop.** Đây là status ứng dụng/gateway khi response tới được client.
16. **Coi firewall profile logging không có dòng nghĩa WFP không drop.** Nhiều providers/callouts và log scope khác nhau.
17. **Coi capture trống là không có traffic.** Có thể sai filter, component, route, interface hoặc window.
18. **Bỏ qua VPN/Hyper-V/containers.** Inner/outer và virtual paths có thể khác physical NIC.
19. **Không ghi Windows build/driver.** Component coverage, pktmon syntax và reason decoding có thể khác.
20. **Dùng ETL/pcapng làm file chia sẻ không kiểm soát.** Có thể lộ topology, hostname, DNS và payload.
21. **Để pktmon chạy liên tục.** Có thể ảnh hưởng tài nguyên, tạo trace lớn và đụng session của người khác.
22. **Xóa toàn bộ pktmon filters mà không kiểm tra owner.** Có thể ảnh hưởng capture đang chạy hoặc cấu hình dùng chung.
23. **Tắt firewall/EDR/VPN để kiểm chứng.** Làm thay đổi bề mặt bảo mật và không phải phép thử chẩn đoán mặc định.
24. **Dùng một capture trên host để kết luận router/ISP drop.** Cần điểm đo ở peer/gateway hoặc telemetry ngoài host.

## 21. Mẫu báo cáo pktmon

~~~text
Incident ID / triệu chứng / phạm vi người dùng: ...
Host name, Windows edition/build, PowerShell version: ...
pktmon command/help version và quyền thực thi: ...
Ngày giờ/timezone, clock offset, boot time: ...
Client/server, hostname, IP family, 5-tuple, protocol: ...
Hướng flow theo góc nhìn host: inbound / outbound / inner / outer
Adapter/interface, physical/virtual/VPN/vSwitch role: ...
Route/interface selection và NAT/proxy mapping: ...

pktmon list component map:
  ID / component name / type / role: ...
pktmon filter list trước và sau: ...
pktmon start options, selected components, packet size: ...
Capture start/stop timestamps: ...
ETL original path, file size, retention/ACL: ...
pktmon counters trước/sau (nếu có): ...

Packet ID(s), tuple, direction và timestamps: ...
Components nơi packet được quan sát: ...
Explicit drop event? component/reason nguyên văn: ...
Packet không thấy ở component sau? phạm vi capture có đủ?: ...
ETL format output và PCAPNG export version: ...
Wireshark filters / frame numbers: ...

Get-NetAdapterStatistics T0/T1: ...
System/NDIS/TCPIP/Schannel/WLAN event logs: ...
WFP/firewall/VPN/security product evidence: ...
Get-NetTCPConnection / UDP endpoint / netstat findings: ...
DNS/TLS/HTTP/gRPC/application logs và request ID: ...
Peer/gateway capture hoặc counters đối chứng: ...

Kết luận được chứng minh: ...
Giả thuyết còn lại / dữ kiện chưa có: ...
Giới hạn filter/component/offload/clock/trace: ...
Phép kiểm tra tiếp theo, owner và quyền: ...
Thay đổi được phê duyệt / rollback / validation: ...
~~~

### 21.1. Cách diễn đạt kết luận có giới hạn

| Mức chứng cứ | Cách viết |
| --- | --- |
| Quan sát | “Pktmon ghi packet ID 0x121 tại NIC và NDIS filter lúc 10:01:03.” |
| Drop event | “Trace ghi drop event cho packet ID 0x121 tại component X, reason Y theo output của build này.” |
| Chưa đủ | “Không có observation tương ứng ở component TCP/IP; trace chưa chọn đủ components để xác định packet bị drop.” |
| Đối chiếu | “Get-NetAdapterStatistics discard delta tăng cùng cửa sổ, nhưng chưa chứng minh cùng packet/flow.” |
| Xác minh | “Sau thay đổi policy được duyệt, capture cùng flow không còn drop event và ứng dụng hoàn tất request; theo dõi thêm để xác nhận bền vững.” |

Không viết “Windows Firewall đã block” nếu chỉ biết WFP-related component drop; không viết “NIC hỏng” nếu chỉ thấy packet không tới TCP/IP; không viết “packet không tồn tại” khi capture filter chưa bao phủ.

## 22. Câu hỏi tự kiểm tra

**Câu 1.** pktmon khác Wireshark ở điểm quan trọng nào khi điều tra packet drop trong Windows?

**Đáp án:** pktmon có thể ghi packet/drop events tại nhiều Windows components và cung cấp component context; Wireshark chủ yếu phân tích packet đã capture tại điểm quan sát, không tự biết toàn bộ đường xử lý nội bộ.

**Câu 2.** Vì sao cùng một packet có thể xuất hiện nhiều lần trong pktmon trace?

**Đáp án:** Packet có thể được quan sát ở NIC, NDIS filter, vSwitch và TCP/IP components. Những bản ghi này có thể là copies/observations của cùng packet, không nhất thiết là retransmissions trên wire.

**Câu 3.** Component ID lấy từ laptop có thể dùng trên server khác không?

**Đáp án:** Không. ID phải lấy từ pktmon list trên đúng máy và lần capture; topology/adapter/driver có thể làm ID thay đổi.

**Câu 4.** Không thấy packet ở component TCP/IP có chứng minh NDIS đã drop không?

**Đáp án:** Không. Có thể component chưa được capture, filter loại packet, đường đi khác, trace thiếu hoặc packet không được ghi. Cần explicit drop event hoặc capture đủ phạm vi.

**Câu 5.** Drop event tại WFP có tự cho biết tên Windows Firewall rule không?

**Đáp án:** Không. Cần WFP provider/filter/policy logs hoặc diagnostics để ánh xạ callout/rule cụ thể.

**Câu 6.** Vì sao phải giữ ETL gốc sau khi xuất PCAPNG?

**Đáp án:** ETL có thể giữ metadata pktmon như component/drop reason/packet ID mà PCAPNG export không thể hiện đầy đủ hoặc cùng cách.

**Câu 7.** pktmon start --comp all có nên để chạy nhiều giờ không?

**Đáp án:** Không mặc định. Capture toàn component có thể tạo file lớn, ảnh hưởng tài nguyên và thu dữ liệu nhạy cảm. Dùng filter hẹp, cửa sổ ngắn và component cần thiết.

**Câu 8.** --pkt-size 128 luôn đủ để decode mọi packet không?

**Đáp án:** Không. VLAN, IPv6 extension headers, TCP options, tunnel encapsulation và protocol headers có thể vượt 128 bytes. Chọn packet size theo mục tiêu và quyền riêng tư.

**Câu 9.** pktmon filter add -p 443 có chắc chỉ match TCP 443 không?

**Đáp án:** Không thể giả định nếu chưa kiểm help của phiên bản. Port filter có thể áp cho nhiều transport; phải xác nhận criteria/protocol semantics tại máy.

**Câu 10.** Vì sao không nên dùng pktmon filter remove ngay khi bắt đầu?

**Đáp án:** Filters có thể là trạng thái dùng chung hoặc thuộc phiên diagnostic khác. Ghi trạng thái hiện tại, xác minh owner và chỉ xóa theo quy trình được phép.

**Câu 11.** pktmon thấy SYN ở NIC và drop event ở component WFP. Có thể kết luận gì?

**Đáp án:** Có bằng chứng packet bị drop trong WFP-related path trên host tại thời điểm đó. Cần thêm provider/filter/policy evidence để xác định rule/callout và root cause.

**Câu 12.** pktmon thấy SYN-ACK ở TCP/IP nhưng không thấy ở NIC TX. Nên kiểm đâu?

**Đáp án:** Các component nằm giữa TCP/IP và physical NIC, route/virtual adapter, WFP/NDIS filters, vSwitch và driver. Cần component map/drop event và peer capture.

**Câu 13.** Get-NetAdapterStatistics có thể gắn discarded packets với một process cụ thể không?

**Đáp án:** Không. Đây là adapter-level statistics. Cần pktmon flow/packet correlation, socket/process data và telemetry khác.

**Câu 14.** Get-NetTCPConnection State Established chứng minh HTTP request đã thành công không?

**Đáp án:** Không. Nó chỉ phản ánh TCP state. TLS, HTTP/gRPC và application result cần log/telemetry ở tầng trên.

**Câu 15.** UDP 443 không match filter quic chứng minh không có QUIC không?

**Đáp án:** Không. Có thể thiếu Initial, version/dissector không hỗ trợ, capture bắt muộn hoặc packet không đủ. Cần endpoint telemetry và packet window đầy đủ.

**Câu 16.** Physical NIC capture không thấy inner VPN IP có phải VPN không chuyển packet?

**Đáp án:** Không. Physical NIC thường thấy outer encrypted tunnel packets; inner flow có thể quan sát ở VPN virtual adapter hoặc sau decapsulation.

**Câu 17.** Hai VM cùng vSwitch giao tiếp mà physical NIC không thấy packet có bất thường không?

**Đáp án:** Không nhất thiết. VM-to-VM traffic có thể được chuyển trong virtual switch mà không đi qua physical uplink.

**Câu 18.** Vì sao phải ghi Windows build và driver version?

**Đáp án:** pktmon syntax, component coverage, drop reason decoding, adapter statistics và provider/event availability phụ thuộc Windows build/driver.

**Câu 19.** Firewall log không có dòng block có chứng minh WFP không drop không?

**Đáp án:** Không. Logging có thể tắt/giới hạn; third-party WFP callouts, IPsec và security products có thể xử lý packet ngoài log đó.

**Câu 20.** Test-NetConnection thành công có chứng minh TLS và HTTP thành công không?

**Đáp án:** Không. Nó kiểm tra reachability/TCP connect ở mức nhất định; không xác minh certificate trust, HTTP status, throughput hoặc backend processing.

**Câu 21.** Một packet ID có thể dùng để ghép hai file ETL của hai máy không?

**Đáp án:** Không. Packet ID không phải global identifier. Ghép qua tuple, sequence/ACK, timestamps, NAT mapping và request/trace ID.

**Câu 22.** Nếu ETL không ghi drop reason, có thể tự suy reason từ component name không?

**Đáp án:** Không. Ghi nguyên văn reason/unknown, đối chiếu driver/WFP/vendor logs và báo cáo drop location với cause chưa xác định.

**Câu 23.** TCP retransmission trong Wireshark có phải drop event của pktmon không?

**Đáp án:** Không. Retransmission là phân tích transport dựa trên sequence/timing; drop event là sự kiện component loại packet được pktmon ghi nhận.

**Câu 24.** Nếu packet xuất hiện ở NIC outbound nhưng không thấy ở server, pktmon có thể chỉ ra router ISP nào drop không?

**Đáp án:** Không. Cần capture/telemetry tại gateway/peer hoặc ISP. pktmon trên host chỉ quan sát phần Windows stack của host.

**Câu 25.** Một HTTP 504 khi TCP/TLS packets đi qua bình thường nên kiểm gì?

**Đáp án:** Proxy access/error logs, upstream timing, backend health/worker/DB logs và request ID. HTTP 504 là response tầng ứng dụng, không tự chứng minh Windows packet drop.

## 23. Bài thực hành tổng hợp

Thực hành trong **lab Windows hoặc máy được cấp quyền**, với client thử nghiệm, server nội bộ và một flow TCP 443 có thể tái hiện. Không bắt toàn bộ traffic production, không tắt firewall/EDR/VPN và không xóa filter của người khác.

### Bài A — Lập bản đồ component

Chạy pktmon list và Get-NetAdapter. Lập bảng component ID/name/type, đánh dấu physical NIC, vEthernet/vSwitch, VPN adapter và component stack mà build hiển thị. Giải thích vì sao component IDs của hai máy không thể so trực tiếp.

### Bài B — Thu một flow ngắn

Đọc pktmon help filter/start/stop. Lưu pktmon filter list ban đầu, thêm filter IP/port phù hợp, kiểm tra lại. Bắt đầu capture ngắn với component cần thiết và packet size được phê duyệt; tái hiện một kết nối; dừng và giữ ETL gốc. Ghi timestamp, command, output và file size.

### Bài C — Theo dấu packet

Xuất text bằng pktmon format. Chọn một packet có thể nhận diện qua tuple/time/packet ID. Ghi các components nơi packet xuất hiện, direction và drop event nếu có. Nếu không thấy packet ở component sau, liệt kê ít nhất ba lý do khác ngoài packet drop.

### Bài D — Chuyển PCAPNG và phân tích TCP

Nếu build hỗ trợ, chuyển ETL sang PCAPNG. Mở Wireshark, kiểm tra SYN/SYN-ACK/ACK, TCP reset/retransmission và TLS ClientHello. Đối chiếu frame timestamps với ETL; giải thích vì sao Wireshark packet copies không nhất thiết là retransmission.

### Bài E — Đối chiếu adapter/socket/log

Thu Get-NetAdapterStatistics hai lần trong cùng cửa sổ, Get-NetTCPConnection, netstat TCP statistics và System Event Log. So counter deltas với pktmon. Nêu rõ adapter-level statistics không phải per-process counters và TCP established không chứng minh HTTP thành công.

### Bài F — Phân biệt WFP drop và application reject

Giảng viên cung cấp hai trace giả lập: một trace có WFP drop event; một trace có TCP handshake hoàn tất và HTTP 403/504 trong application log. Phân loại mỗi dấu vết, chỉ ra nguồn log cần kiểm và viết kết luận không đánh đồng filtering với application response.

### Bài G — Viết báo cáo

Dùng mẫu phần 21. Báo cáo cần có:

- Flow, direction, interface/component map và time window.
- Filter trước/sau, capture scope, packet size, ETL và PCAPNG.
- Packet IDs/components/drop reasons hoặc giới hạn quan sát.
- Adapter/socket/WFP/application evidence đối chiếu.
- Một giả thuyết cạnh tranh và phép đo có thể bác bỏ.
- Quyền/owner cho bước tiếp theo, retention và cách che dữ liệu.

**Tiêu chí đạt:** Người học phân biệt rõ **packet event**, **drop event**, **packet không được quan sát**, **packet copy ở nhiều components**, **TCP retransmission** và **application error**; xác định được mức kết luận mà dữ liệu pktmon thực sự hỗ trợ, không biến khoảng trống capture thành bằng chứng drop.
