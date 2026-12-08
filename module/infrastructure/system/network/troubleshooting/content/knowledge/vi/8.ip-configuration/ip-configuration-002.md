# Phát hiện địa chỉ chưa được cấp, sai subnet và địa chỉ trùng

Một máy tính hiển thị biểu tượng “đã kết nối mạng” không có nghĩa nó đã nhận được địa chỉ IP hợp lệ hoặc đã đi đúng đường đến dịch vụ. Người dùng có thể không mở được ứng dụng vì **chưa nhận được địa chỉ từ DHCP**, **địa chỉ/mặt nạ mạng không khớp với VLAN và gateway**, hoặc **hai thiết bị đang sử dụng cùng một IP**. Những lỗi này dễ bị nhầm với mất Internet, hỏng DNS hay firewall chặn vì đều có thể biểu hiện dưới dạng timeout.

Bài học thuộc chương **Cấu hình IP** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là hình thành một chuỗi kiểm tra từ xác định triệu chứng và phạm vi ảnh hưởng, thu cấu hình IPv4, đọc route, quan sát DHCP và ARP, đến đối chiếu log/capture để khoanh vùng nguyên nhân. Khi IP đã đúng, người học tiếp tục kiểm tra DNS, routing, TCP, TLS và HTTP nếu thao tác ứng dụng vẫn thất bại. Không chỉnh cấu hình hàng loạt chỉ dựa vào phỏng đoán.

## 1. Phân biệt ba nhóm lỗi

| Nhóm lỗi | Biểu hiện thường gặp | Câu hỏi chẩn đoán chính | Bằng chứng cần tìm |
| --- | --- | --- | --- |
| **Địa chỉ chưa được cấp** | Interface không có IPv4 dự kiến; client DHCP có trạng thái đang xin lease hoặc tự dùng 169.254.x.x | Máy có nhận được cấu hình IP từ cơ chế cấp phát đúng hay không? | Trạng thái interface, lease, log DHCP, chuỗi Discover–Offer–Request–ACK |
| **Sai subnet** | IP có vẻ hợp lệ nhưng không đến gateway/dịch vụ; ARP cho đích đáng lẽ phải qua router; đường trả lời bất đối xứng | IP, subnet mask/prefix và gateway có phù hợp subnet/VLAN thật không? | IP/prefix, route, ARP/neighbour table, DHCP options, sơ đồ VLAN và phạm vi địa chỉ |
| **Địa chỉ trùng** | Kết nối lúc được lúc mất; cảnh báo IP conflict; ARP cho cùng IP trả về MAC khác nhau | Có hai thiết bị cùng nhận/chọn một địa chỉ IP trên cùng miền L2 tại cùng thời điểm không? | ARP replies/announcements, log xung đột, DHCP binding, switch MAC table, vị trí port |

Ba nhóm có thể liên quan: DHCP hết pool làm máy không có địa chỉ; một IP tĩnh đặt trong pool DHCP có thể tạo xung đột; cấp sai mask từ DHCP làm nhiều máy cùng có lỗi subnet. **Quan sát “ping gateway thất bại” chưa đủ để chọn một nhóm**: gateway có thể chặn ICMP, hoặc lỗi còn nằm ở tầng hai, cổng mạng, VLAN, ACL.

Phân biệt thêm hai cách hiểu của “chưa được cấp”:

1. **Chưa gán IP lên interface:** client chưa nhận lease DHCP hoặc cấu hình tĩnh chưa hoàn tất.
2. **Có IP nhưng chưa được phân bổ hợp lệ:** một người tự đặt IP nằm ngoài dải được cấp cho VLAN, dù hệ điều hành vẫn hiển thị địa chỉ đó. Cần đối chiếu inventory/IPAM, DHCP scope và kế hoạch địa chỉ, không chỉ xem IP có “đúng định dạng” hay không.

Ở IPv4, 169.254.0.0/16 là dải **link-local** thường được hệ điều hành tự cấu hình khi không nhận được DHCP; nó chỉ thích hợp liên lạc trên link cục bộ theo điều kiện phù hợp và không được router chuyển tiếp thông thường. Sự hiện diện của 169.254.x.x **gợi ý** DHCP thất bại trong mạng vốn dùng DHCP, nhưng không phải lúc nào cũng là lỗi nếu hệ thống chủ động dùng IPv4 link-local. Ở IPv6, **fe80::/10 là link-local bình thường** và không được coi là bằng chứng máy thiếu cấu hình IPv6; SLAAC/DHCPv6 có quy trình cấp địa chỉ riêng.

## 2. Khoanh vùng trước khi thao tác

Hãy hỏi và ghi lại:

- **Nguồn và đích:** thiết bị nào, interface nào (Ethernet/Wi-Fi/VPN), VLAN/SSID nào, truy cập IP hay hostname nào, gateway dự kiến là gì?
- **Phạm vi:** một máy, một switchport, một VLAN, một tầng hay toàn bộ chi nhánh; máy khác cùng VLAN có hoạt động không?
- **Thời gian:** bắt đầu lúc nào, liên tục hay ngắt quãng; vừa đổi DHCP scope, VLAN, trunk, port security, VM template hoặc địa chỉ tĩnh không?
- **Kết quả thực:** có IP nào, prefix nào, route nào, DHCP server nào, lỗi ở bước lấy IP hay ở bước gọi dịch vụ?
- **Đối chứng:** cùng máy đổi dây/port theo quy trình, hoặc máy khác ở cùng VLAN; giữ nguyên các biến còn lại khi có thể.

Ví dụ mô tả tốt:

> “Từ 09:10 (UTC+7), 7/10 máy mới cắm tại switch SW3 VLAN 120 không nhận IPv4 từ DHCP. Ba máy cũ với lease còn hạn vẫn ping được gateway 10.24.8.65. Một máy mới hiển thị 169.254.38.21/16; log client có DHCP Discover lặp lại, chưa thấy Offer. Chưa xác định lỗi tại DHCP scope, relay, ACL hay đường L2.”

Trong câu mô tả đó, **triệu chứng** đã có bằng chứng. “DHCP server chết” vẫn mới chỉ là một giả thuyết.

## 3. Bước kiểm tra tại máy khách: có IP, mask và route nào?

### Windows PowerShell

~~~powershell
Get-Date -Format o
Get-NetAdapter
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
ipconfig /all
route print -4
arp -a
~~~

Chú ý Adapter Status, IPv4 Address, Subnet Mask/PrefixLength, Default Gateway, DHCP Enabled, DHCP Server, Lease Obtained/Expires và DNS Servers. Windows có thể có nhiều interface, IP phụ, interface VPN và route có metric khác nhau: **phải xác định interface mà lưu lượng thực tế chọn**, không chỉ nhìn adapter đầu tiên.

### Linux

~~~bash
date -Is
ip -br link
ip -4 addr show
ip -4 route show
ip route get 10.24.8.65
ip neigh show
~~~

Với hệ thống dùng NetworkManager, có thể xem cấu hình do dịch vụ quản lý:

~~~bash
nmcli -f GENERAL,IP4 device show
~~~

Không phải bản phân phối nào cũng dùng NetworkManager hoặc cùng DHCP client; có thể dùng systemd-networkd, dhclient, dhcpcd hay công cụ của hệ thống. Đọc log đúng dịch vụ đang vận hành. Khi thấy địa chỉ IP, xác nhận cả **prefix**, VLAN và interface vật lý/ảo mà nó gắn vào.

### Bảng quyết định ban đầu

| Dữ liệu trên máy khách | Diễn giải ban đầu | Kiểm tra tiếp |
| --- | --- | --- |
| Không có IPv4 mong đợi; DHCP enabled | Chưa hoàn tất cấp phát | DHCP client log, DHCP server/relay, VLAN, ACL |
| Có 169.254.x.x trong mạng yêu cầu DHCP riêng | Có thể đang dùng IPv4 link-local sau khi không nhận lease | Capture DHCP, kiểm tra lease và kết nối L2 |
| Có IP nội bộ nhưng prefix/gateway lạ | DHCP option hoặc cấu hình tĩnh có thể sai | So với kế hoạch subnet, scope/lease, route |
| Có IP đúng và gateway reachable nhưng hostname lỗi | Có thể là DNS, không phải cấp IP | DNS server/record; so sánh truy cập bằng IP và hostname |
| Có IP đúng, TCP connect thất bại | IP chỉ là bước đầu; lỗi có thể ở route, ACL, listener | Route hai chiều, TCP SYN/RST, log thiết bị và dịch vụ |

**Không coi ping là phép thử duy nhất.** ICMP bị chặn không chứng minh interface hoặc TCP không hoạt động. Có thể dùng Test-NetConnection trên Windows hoặc curl/ss trên Linux để kiểm tra cổng ứng dụng cụ thể, sau khi xác minh route.

## 4. Phát hiện địa chỉ chưa được cấp: theo dấu DHCP

DHCPv4 dùng thông điệp để client xin cấu hình IP. Một luồng cấp phát phổ biến:

~~~mermaid
sequenceDiagram
    participant C as Client mới
    participant R as DHCP relay (nếu khác subnet)
    participant S as DHCP server
    C->>R: DHCPDISCOVER
    R->>S: Chuyển tiếp Discover
    S-->>R: DHCPOFFER (IP, mask, lease, options)
    R-->>C: Chuyển Offer
    C->>R: DHCPREQUEST
    R->>S: Chuyển Request
    S-->>R: DHCPACK hoặc DHCPNAK
    R-->>C: Chuyển phản hồi
~~~

Sơ đồ minh họa trường hợp có relay. Nếu client và server cùng miền broadcast, gói tin có thể đi trực tiếp, không cần relay. DHCPv4 thường dùng **UDP 68 phía client** và **UDP 67 phía server**; client ban đầu có thể gửi từ 0.0.0.0 đến 255.255.255.255. DHCP server cũng có thể kiểm tra địa chỉ, từ chối hoặc không cấp phát vì nhiều lý do.

### Đọc capture và log thay vì đoán

Trên Linux ở interface được phép theo dõi (thay eth0 bằng đúng tên interface):

~~~bash
sudo tcpdump -i eth0 -nn -e -vv \
  'udp port 67 or udp port 68'
~~~

Trong Wireshark, bộ lọc hiển thị DHCPv4 có thể là **bootp** (tên giao thức lịch sử) hoặc **dhcp** tùy phiên bản. Đối chiếu **DHCP transaction ID**, MAC/client identifier, thời điểm, DHCP server identifier, địa chỉ được đề nghị, option subnet mask, router và DNS. Capture ở client chỉ chứng minh những gì client thấy; nếu cần xác định gói bị mất tại đâu, đối chiếu capture trên SVI/relay, switch và DHCP server.

| Dữ liệu quan sát | Giả thuyết cần phân biệt | Phép thử tiếp theo |
| --- | --- | --- |
| Client phát Discover lặp lại, không thấy Offer | Sai VLAN; DHCP server không nhận; relay chưa chuyển; ACL/DHCP snooping chặn; scope hết địa chỉ | Kiểm tra port/VLAN, relay, log server, pool utilization, flow log |
| Server nhận Discover và gửi Offer, client không thấy | Lỗi đường về, VLAN/ACL, relay hoặc chính sách thiết bị trung gian | Capture hai phía cùng transaction ID, counters và policy |
| Client thấy Offer nhưng không có ACK | Request không tới server, server NAK/không chấp thuận, gói phản hồi mất | Đọc toàn bộ chuỗi, server log và lease/binding |
| Có ACK nhưng IP/mask/gateway không đúng | Option cấu hình sai; scope gán nhầm; rogue server; client giữ cấu hình khác | Kiểm tra server identifier, option, interface và DHCP binding |
| Máy cũ hoạt động, máy mới không nhận IP | Lease cũ vẫn dùng được; DHCP scope/relay có thể lỗi với yêu cầu mới | Kiểm tra lease còn hạn và thử client mới trong cùng VLAN |

Đặc biệt, **DHCP scope exhausted** chỉ được xác nhận khi xem pool/lease trên server hoặc log liên quan, không suy ra từ một client thiếu IP. DHCP snooping, relay address (giaddr), Option 82, DHCP reservations và chính sách cấp phát theo nhóm có thể làm những client khác nhau nhận kết quả khác nhau.

### Những hành động cần cân nhắc

Gia hạn lease, disable/enable interface, xóa ARP hoặc flush cache đều **thay đổi hiện trạng** và có thể làm mất bằng chứng. Khi đang điều tra sự cố nhiều máy, trước tiên lưu ipconfig/route, log, capture ngắn và timestamp. Chỉ chạy thao tác renew sau khi có phép đo ban đầu và đánh giá ảnh hưởng với host đang hoạt động. Renew không giải quyết nguyên nhân nếu DHCP server hoặc relay vẫn lỗi.

## 5. Sai subnet: kiểm tra IP bằng toán học, không bằng cảm giác

Subnet mask/prefix quyết định địa chỉ nào client coi là **on-link** và địa chỉ nào cần đi qua router. Hai IP trông giống nhau chưa chắc cùng subnet; một IP “đúng dải” nhưng mask sai có thể làm client gửi ARP thay vì gửi traffic tới gateway.

### Ví dụ tính subnet /26

Giả sử địa chỉ client là **10.24.8.70/26**, gateway dự kiến **10.24.8.65**:

~~~text
IP:                  10.24.8.70
Prefix:              /26 = 255.255.255.192
Kích thước block:    256 - 192 = 64 địa chỉ / subnet
Các block octet cuối: 0-63 | 64-127 | 128-191 | 192-255
Địa chỉ mạng:        10.24.8.64
Broadcast IPv4:      10.24.8.127
Host thông thường:   10.24.8.65 - 10.24.8.126
Gateway:             10.24.8.65 (cùng subnet, hợp lệ theo ví dụ)
~~~

Với subnet phổ thông /26, địa chỉ đầu của block là network address, cuối block là directed broadcast, không gán cho host thông thường. **Không áp dụng máy móc quy tắc “bỏ hai địa chỉ” cho mọi prefix**: /31 có quy tắc dùng riêng cho liên kết point-to-point; /32 biểu diễn một địa chỉ.

### Sai mask làm sai quyết định on-link

Hai phân đoạn được router tách riêng:

- VLAN A dự kiến **10.24.8.64/26**, gateway **10.24.8.65**, client **10.24.8.70/26**.
- VLAN B dự kiến **10.24.8.128/26**, có server **10.24.8.150/26**.

Client A có mask đúng /26 sẽ thấy 10.24.8.150 nằm **ngoài subnet**, nên gửi gói qua gateway 10.24.8.65. Nếu client A cấu hình nhầm **/24**, nó sẽ xem 10.24.8.150 là **cùng link** và thường phát ARP tìm MAC của 10.24.8.150 ngay trong VLAN A. Nếu thiết bị B thực sự ở VLAN khác, ARP đó không tới B; kết nối có thể thất bại dù các route L3 khác đang đúng.

~~~text
Đúng:  Client A 10.24.8.70/26 -> gateway 10.24.8.65 -> L3 -> B 10.24.8.150
Sai:   Client A 10.24.8.70/24 -> ARP trực tiếp cho 10.24.8.150 ở VLAN A
                                            (B không thuộc VLAN A)
~~~

Điểm kiểm chứng: so **route được hệ điều hành chọn** và ARP/neighbor table trước khi sửa. Linux:

~~~bash
ip route get 10.24.8.150
ip neigh show
~~~

Windows:

~~~powershell
Find-NetRoute -RemoteIPAddress 10.24.8.150
Get-NetNeighbor -AddressFamily IPv4
~~~

Nếu có route cụ thể hơn hoặc policy routing, kết quả có thể khác ví dụ đơn giản. Vì vậy kiểm tra **bảng route thực tế** thay vì khẳng định mọi máy /24 nhất định phải ARP theo một đường.

### Sai default gateway và sai VLAN

Nếu client **10.24.8.70/26** đặt gateway **10.24.8.1**, địa chỉ gateway nằm ngoài subnet **10.24.8.64/26**. Nhiều hệ điều hành sẽ từ chối route qua next hop không on-link hoặc cần route/flag đặc biệt; đừng mặc định mọi hệ điều hành xử lý giống nhau. Đọc route table để biết gateway có thực sự được cài vào bảng định tuyến.

Nếu IP, mask và gateway khớp giấy tờ nhưng switchport gán nhầm VLAN, client vẫn có thể không ARP được gateway đúng. Kiểm tra access VLAN/trunk, SVI, ARP table, DHCP relay và port description theo quy trình quản trị thiết bị. Một subnet mask đúng không chứng minh đường tầng hai đúng.

### Bảng kiểm phù hợp subnet

| Thành phần | Câu hỏi bắt buộc |
| --- | --- |
| IP address | Có nằm trong phạm vi cấp cho VLAN/host không? Có phải địa chỉ network/broadcast của prefix này không? |
| Prefix/subnet mask | Có đúng với kế hoạch địa chỉ và DHCP option 1 hay cấu hình tĩnh được phê duyệt không? |
| Gateway | Có reachable theo đường on-link hợp lệ không? Gateway dùng đúng SVI/VLAN không? |
| Connected route | Có route trực tiếp tới subnet dự kiến trên đúng interface không? |
| Default route | Có next hop và metric phù hợp không? VPN/interface khác có ưu tiên hơn không? |
| ARP/neighbor | Client tìm MAC của gateway hay đang ARP nhầm cho đích ở VLAN khác? |
| DHCP assignment | Server/relay có trả option mask/router sai hoặc scope nhầm không? |

## 6. Phát hiện IP trùng: quan sát ARP và nguồn cấp phát

Hai thiết bị dùng cùng IPv4 trên **cùng miền L2** có thể trả lời ARP cho cùng một địa chỉ, khiến các host khác thay đổi IP → MAC mapping, gửi traffic tới nhầm thiết bị và gây kết nối thất thường. Tranh chấp này có thể sinh cảnh báo duplicate address, disconnect, TCP reset hoặc gián đoạn từng đợt; biểu hiện cụ thể phụ thuộc hệ điều hành và thời điểm ARP cache được cập nhật.

Ví dụ hai máy A (MAC **02:00:00:00:00:0a**) và B (MAC **02:00:00:00:00:0b**) đều cấu hình **10.24.8.70/26** ở VLAN A.

~~~text
09:12:10   ARP reply: 10.24.8.70 is-at 02:00:00:00:00:0a
09:12:12   ARP reply: 10.24.8.70 is-at 02:00:00:00:00:0b
09:12:14   Client C thay đổi ARP cache cho 10.24.8.70
09:12:15   Kết nối đến 10.24.8.70 thất thường
~~~

Đây là bằng chứng **nghi vấn trùng IP mạnh** nếu cả hai MAC thực sự đang đồng thời chủ động nhận cùng một địa chỉ. Nhưng còn những trường hợp hợp lệ cần loại trừ: **VRRP/HSRP**, IP ảo cho HA/failover, proxy ARP, live migration, hoặc thay đổi thiết bị có chủ đích. Một IP có nhiều MAC xuất hiện nối tiếp sau failover **chưa chắc** là xung đột.

### Cách thu bằng chứng

1. **Từ host bị ảnh hưởng:** ghi các entry ARP theo thời gian bằng arp -a (Windows) hoặc ip neigh show (Linux). Không xóa cache trước khi ghi bằng chứng.
2. **Từ điểm SPAN/mirror được phép:** bắt ARP request/reply/announcement cùng thời điểm xung đột.
3. **Từ switch:** tra MAC table theo địa chỉ MAC, VLAN và switchport; tra log MAC move nếu có. MAC table chủ yếu ánh xạ **MAC → port**, không tự xác nhận địa chỉ IP.
4. **Từ DHCP/IPAM:** xem lease/binding, reservation và dải cấp phát; tìm IP tĩnh có nằm trong pool động hoặc có rogue DHCP cấp trùng không.
5. **Từ hai thiết bị nghi vấn:** xác minh cấu hình thực tế và tình trạng sử dụng đồng thời. Không tắt interface bất kỳ khi chưa xác định vai trò sản xuất.

Một capture ngắn trên Linux:

~~~bash
sudo tcpdump -i eth0 -nn -e -vv -c 200 arp
~~~

Trong Wireshark có thể dùng:

~~~text
arp
arp.src.proto_ipv4 == 10.24.8.70
~~~

Nếu cần thử một **địa chỉ dự định cấp nhưng chưa cấu hình**, trên một số Linux có tiện ích arping (cú pháp thay đổi giữa bản phân phối), phép thử Duplicate Address Detection có thể là:

~~~bash
sudo arping -D -I eth0 -c 3 10.24.8.90
~~~

**Chỉ dùng khi được phép, đúng interface/VLAN và IP đang được xem xét.** Phản hồi ARP có thể cho biết địa chỉ đã được một host khác sử dụng, nhưng **không có phản hồi không chứng minh IP hoàn toàn trống**: host đích có thể offline, ARP bị lọc, có proxy ARP hoặc điều kiện mạng không thuận lợi. Để cấp phát chính thức phải kiểm tra IPAM, DHCP bindings và chính sách quản lý địa chỉ. Không dùng công cụ dò địa chỉ như một phép quét tùy tiện trên mạng production.

### Phân biệt trùng IP với MAC flapping

**IP conflict:** hai chủ thể đồng thời sử dụng **cùng IP**, thường có hai MAC cùng phản hồi ARP cho IP ấy.

**MAC flapping:** switch liên tục học **cùng MAC** ở nhiều port; nguyên nhân có thể là L2 loop, VM migration, NIC teaming hoặc vấn đề LAG. Hai sự kiện có thể cùng xảy ra nhưng **không thay thế nhau**. Một máy ảo clone giữ cả IP lẫn MAC trùng còn khó phát hiện hơn qua quy tắc “hai MAC cho một IP”; phải đối chiếu port, log hypervisor và inventory.

### Các nguyên nhân gốc thường gặp

- Đặt IP tĩnh nằm trong pool DHCP nhưng không có reservation/exclusion.
- Hai máy ảo được clone giữ nguyên địa chỉ tĩnh hoặc cấu hình network identity.
- Hai DHCP server/scope không được phối hợp hoặc rogue DHCP trả cùng địa chỉ.
- Quản lý cấp phát IP bằng bảng thủ công không đồng bộ với IPAM/DHCP.
- Cấu hình HA/virtual IP không nhất quán khiến hai node cùng giữ địa chỉ ngoài thiết kế.

Đây là **giả thuyết phổ biến**, không phải nguyên nhân gốc có thể khẳng định từ một dòng ARP. Cần kiểm tra log cấu hình, thời gian thay đổi và bằng chứng từ hai thiết bị.

## 7. Quy trình chẩn đoán theo lớp: IP chỉ là một mắt xích

~~~mermaid
flowchart TD
    A["Xác định nguồn, VLAN, thời điểm và phạm vi lỗi"] --> B{"Interface có IP/prefix đúng?"}
    B -->|Không| C["Kiểm tra DHCP/static, lease, relay, VLAN, log"]
    B -->|Có| D{"Route tới gateway và đích hợp lý?"}
    D -->|Không| E["Tính subnet, so mask/gateway, route table"]
    D -->|Có| F{"ARP/neighbor mapping ổn định?"}
    F -->|Không| G["Kiểm tra conflict, MAC/port, ARP capture"]
    F -->|Có| H["Kiểm tra DNS, TCP, TLS, HTTP và phía server"]
    C --> I["Chỉ sửa sau khi có bằng chứng; đo lại"]
    E --> I
    G --> I
    H --> I
~~~

Sơ đồ là **gợi ý thứ tự điều tra**, không phải khẳng định các lớp hoàn toàn tách rời. Một cổng VLAN sai có thể đồng thời làm DHCP, ARP và DNS lỗi. Một máy có IP đúng vẫn có thể bị firewall chặn TCP.

Trong thực tế, phân loại bản ghi thành ba cột:

| Triệu chứng quan sát | Cơ chế trực tiếp đã đo | Ứng viên nguyên nhân gốc cần xác minh |
| --- | --- | --- |
| Máy mới không có IP nội bộ | Client phát DHCP Discover nhưng không nhận Offer | Relay chưa cấu hình; ACL chặn; pool hết IP; DHCP server không xử lý |
| Máy 10.24.8.70 không kết nối 10.24.8.150 | Client sai /24 nên ARP cho IP thuộc VLAN khác | DHCP scope phát sai mask hoặc ảnh máy tính cấu hình tĩnh lỗi |
| Kết nối tới 10.24.8.70 lúc được lúc mất | Hai MAC đồng thời trả lời ARP cho cùng IP ở VLAN A | IP tĩnh trùng pool DHCP; VM clone; rogue DHCP |

**Cơ chế trực tiếp cần chứng cứ:** “Không thấy Offer tại client” là một quan sát, chưa đủ kết luận **nó bị chặn bởi ACL**. Phải so server có gửi không, relay đã chuyển chưa và đường về thế nào. Tương tự, “hai MAC trả lời cùng IP” cần phân biệt IP ảo hợp lệ và xung đột thực sự.

## 8. Ba tình huống thực hành có dữ liệu đối chứng

### Tình huống A — Máy mới nhận 169.254 sau thay đổi VLAN

**Bối cảnh giả định:** phòng kế toán chuyển sang VLAN 120. Máy có lease cũ vẫn dùng tạm, máy mới nhận 169.254.45.12; máy ở VLAN 110 vẫn nhận DHCP bình thường.

**Kết quả minh họa:**

~~~text
09:10  Switch access Gi1/0/20: VLAN 120, link up.
09:11  Client mới: DHCP Discover x4, không thấy Offer.
09:12  DHCP server: không thấy Discover từ VLAN 120.
09:13  SVI VLAN 120: chưa cấu hình DHCP relay/helper tới server.
09:14  VLAN 110: relay có cấu hình và cấp lease bình thường.
~~~

**Triệu chứng:** máy mới trong VLAN 120 không nhận IP mong đợi.

**Cơ chế trực tiếp (khi xác minh hai đầu):** Discover từ client không được relay từ VLAN 120 tới DHCP server, nên client không nhận Offer.

**Nguyên nhân gốc ứng viên:** bước triển khai VLAN mới bỏ sót cấu hình relay và bài kiểm tra DHCP end-to-end. Phải đối chiếu thay đổi và cấu hình mong muốn trước khi xác nhận. Khắc phục theo quy trình là bổ sung relay đúng, kiểm tra firewall/route tới DHCP server, sau đó thử cấp lease cho client kiểm thử. Nếu server thực ra có nhận Discover, kết luận “thiếu relay” phải được xem lại.

### Tình huống B — Sai mask làm ARP nhầm đích

**Bối cảnh giả định:** máy A trong VLAN A có 10.24.8.70/**24** nhưng kế hoạch mạng yêu cầu /26; gateway 10.24.8.65. API 10.24.8.150 nằm ở VLAN B, subnet 10.24.8.128/26.

~~~text
Client A: ip route get 10.24.8.150
=> 10.24.8.150 dev eth0 src 10.24.8.70

Packet capture client A:
=> Who has 10.24.8.150? Tell 10.24.8.70
=> Không có ARP reply vì server nằm ở VLAN B.
~~~

**Triệu chứng:** client A không kết nối API, trong khi client khác có mask /26 truy cập bình thường. **Cơ chế trực tiếp:** route on-link sai do mask /24 làm A phát ARP cho đích không thuộc link. **Nguyên nhân gốc cần truy:** DHCP option subnet mask sai hoặc template cấu hình tĩnh của client bị nhập nhầm. Kiểm tra nguồn cấp cấu hình rồi mới sửa; xác minh route chuyển sang gateway, ARP học MAC gateway và TCP đến API được thiết lập.

**Phản chứng quan trọng:** nếu có route cụ thể hơn tới API qua gateway, máy A có thể vẫn truyền đúng dù connected route /24 rộng. Vì vậy phải đọc bảng route thực tế, không suy từ mask một cách tuyệt đối.

### Tình huống C — Địa chỉ tĩnh trùng lease DHCP

**Bối cảnh giả định:** máy in có IP tĩnh 10.24.8.90 trong VLAN A; pool DHCP cũng chứa 10.24.8.90 và cấp cho laptop mới.

~~~text
10:05  DHCP lease: laptop MAC 02:00:00:00:00:2a -> 10.24.8.90
10:06  Máy in MAC 02:00:00:00:00:9b vẫn giữ IP tĩnh 10.24.8.90
10:06  Capture: cả hai MAC xuất hiện trong ARP replies cho 10.24.8.90
10:07  Máy gửi lệnh in lúc kết nối được, lúc thất bại
~~~

**Triệu chứng:** in ấn ngắt quãng. **Cơ chế trực tiếp:** hai host dùng cùng địa chỉ khiến ARP mapping không ổn định. **Nguyên nhân gốc:** địa chỉ tĩnh chưa được loại khỏi pool DHCP hoặc chưa có reservation phù hợp, sau khi xác minh server scope và lịch sử quản lý IP.

**Khắc phục có kiểm soát:** thống nhất IP hợp lệ cho từng thiết bị, cập nhật IPAM và cấu hình DHCP exclusion/reservation theo chính sách; sau đó chỉ đổi địa chỉ/renew lease ở máy liên quan theo cửa sổ được duyệt, kiểm tra ARP và luồng in. Không chỉ xóa ARP cache hay khởi động lại máy in vì trùng IP sẽ tái diễn.

## 9. Quy tắc thao tác an toàn và kiểm tra sau xử lý

| Hành động | Vì sao cần thận trọng | Phép kiểm chứng hợp lý |
| --- | --- | --- |
| Renew/release DHCP lease | Có thể làm một máy đang hoạt động mất kết nối tạm thời và xóa chứng cứ trạng thái cũ | Lưu cấu hình/lease trước; kiểm tra Discover–ACK và IP/prefix mới |
| Đổi IP tĩnh | Có thể gây gián đoạn phiên, IP xung đột mới hoặc thay đổi ACL/DNS | Kiểm tra IPAM, phạm vi, hostname/DNS, route và ứng dụng |
| Đổi mask/gateway | Có thể làm mất đường quản trị máy ở xa | Xác nhận console/out-of-band/rollback; thử route đến gateway và đích |
| Chỉnh DHCP scope/relay | Ảnh hưởng nhiều client và lease đang sử dụng | Kiểm tra option, log server, client mới ở đúng VLAN; giám sát sau thay đổi |
| Xóa ARP/neighbor table | Làm mất dữ liệu giúp xác định IP conflict | Ghi lại IP–MAC và thời gian trước; kiểm tra ổn định sau khi đã sửa nguồn gây trùng |

Để xác nhận đã xử lý xong một sự cố, cần kiểm tra **cùng nguồn và đích từng bị ảnh hưởng**:

1. Máy có IP, prefix, gateway, DNS theo **kế hoạch địa chỉ** và lease hợp lệ nếu dùng DHCP.
2. Route tới gateway/đích được chọn đúng; ARP/neighbor không còn bất ổn bất thường.
3. Không còn xung đột trên DHCP/IPAM, ARP capture và log của các host liên quan trong khoảng giám sát hợp lý.
4. Tác vụ người dùng phục hồi thực tế: DNS phân giải, TCP kết nối, TLS bắt tay, HTTP phản hồi hay ứng dụng nội bộ hoạt động theo yêu cầu.
5. Ghi biện pháp chống tái diễn: DHCP exclusion/reservation, kiểm soát template VM, IPAM duy nhất, kiểm thử relay và subnet option khi tạo VLAN, cảnh báo conflict.

Một lệnh ping thành công chỉ chứng minh một phần đường đi tại một thời điểm; một lần cấp DHCP thành công không chứng minh toàn bộ pool hoặc relay không còn lỗi.

## 10. Mẫu phiếu điều tra và câu hỏi tự luyện

### Mẫu ghi nhận tối thiểu

~~~text
Mã sự cố, thời điểm và múi giờ:
Nguồn, interface, switchport/VLAN, vị trí:
Phạm vi ảnh hưởng và thao tác thất bại:
IPv4 address / prefix / gateway / DHCP server / DNS:
Kế hoạch subnet/VLAN và địa chỉ được phân bổ hợp lệ:
Route đến gateway/đích và ARP/neighbor:
DHCP transaction ID, Discover/Offer/Request/ACK/NAK:
DHCP server/relay/snooping log, pool/binding:
MAC/IP conflict evidence, switchport và timestamp:
Giả thuyết cạnh tranh, phép thử để bác bỏ:
Nguyên nhân trực tiếp có bằng chứng:
Nguyên nhân gốc/điều kiện góp phần (nếu đã xác minh):
Biện pháp tạm thời, thay đổi chính thức và rollback:
Kiểm chứng sau sửa, ứng dụng người dùng, thời gian theo dõi:
Hành động phòng ngừa, chủ sở hữu:
~~~

### Bài 1 — Tính và đối chiếu subnet

Client IP **10.24.8.70/26**, gateway **10.24.8.65**, server **10.24.8.150/26** ở VLAN khác. Client có nên ARP trực tiếp cho server?

**Gợi ý:** không, vì 10.24.8.70/26 thuộc mạng 10.24.8.64–127, còn 10.24.8.150 nằm ở mạng 10.24.8.128/26. Route thông thường là gửi tới gateway 10.24.8.65. Cần kiểm tra route table vì các route cụ thể hơn và policy có thể thay đổi quyết định.

### Bài 2 — Không có Offer không nhất thiết do server hỏng

Client VLAN 200 phát Discover ba lần, không thấy Offer. Client VLAN 100 vẫn có lease mới. Có thể kết luận DHCP server “đang chết” không?

**Gợi ý:** chưa. Kiểm tra server log có nhận Discover từ VLAN 200 không, DHCP relay trên SVI VLAN 200, ACL, DHCP snooping, đường phản hồi, scope và pool. Chỉ một capture tại client không xác định gói đã bị chặn ở đâu.

### Bài 3 — MAC thay đổi có chắc chắn là IP trùng?

Một IP ảo 10.24.8.99 do hai node HA dùng để phục vụ dịch vụ; MAC thay đổi một lần khi failover có log hợp lệ. Người dùng không gặp lỗi. Có nên gán “duplicate IP”?

**Gợi ý:** không chỉ từ thông tin này. Xác định thiết kế HA, trạng thái active/standby, thời điểm IP–MAC thay đổi và liệu hai node có đồng thời trả lời ARP cho IP đó hay không. Failover hợp lệ có thể làm mapping thay đổi.

### Bài 4 — Có IP nhưng truy cập bằng tên không được

Máy có IP/mask/gateway đúng; gọi API bằng IP thành công, bằng hostname thất bại vì DNS trả NXDOMAIN. Nhóm lỗi chính là gì?

**Gợi ý:** bằng chứng ưu tiên lỗi phân giải tên DNS; không đổi mask hay DHCP pool theo cảm tính. Kiểm tra DNS resolver/zone, bản ghi, suffix và câu trả lời authoritative trong điều kiện có liên quan. Nếu ứng dụng HTTPS dùng tên miền, kiểm tra thêm TLS SNI/hostname khi đối chứng bằng IP.

### Bài 5 — Tìm nguyên nhân gốc trùng IP

Một laptop nhận 10.24.8.90 từ DHCP và trùng IP tĩnh của máy in. Hãy phân loại ba cấp độ và đề xuất biện pháp phòng ngừa.

**Gợi ý:** triệu chứng: kết nối tới máy in ngắt quãng; nguyên nhân trực tiếp: cùng IP được hai host dùng đồng thời khiến ARP mapping không ổn định; nguyên nhân gốc: IP tĩnh của máy in chưa được ghi nhận/loại khỏi pool động, nếu inventory và scope xác nhận. Phòng ngừa qua IPAM đồng bộ, DHCP reservation/exclusion, kiểm thử và kiểm soát phân bổ địa chỉ.

## Ghi nhớ

Một địa chỉ IP nhìn “đúng dạng” chưa đủ để mạng hoạt động. Hãy kiểm tra **địa chỉ đã thực sự được cấp**, **prefix và gateway có đúng miền mạng**, rồi **IP có đang thuộc về nhiều thiết bị cùng lúc** hay không. DHCP log và packet capture giải thích quá trình cấp phát; route table và ARP cho biết host đang gửi traffic như thế nào; DHCP/IPAM và switch MAC table giúp truy ngược nguồn xung đột. Chỉ sau khi nối được triệu chứng với cơ chế trực tiếp bằng chứng cứ và xác minh giả thuyết nguyên nhân gốc mới nên thay đổi cấu hình. Phép thử ứng dụng sau sửa là bước khép lại chẩn đoán, không chỉ một kết quả ping.
