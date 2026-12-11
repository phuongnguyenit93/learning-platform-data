# Kết nối ra ngoài thành công nhưng không nhận được kết nối vào

Một máy trong mạng riêng có thể mở kết nối ra Internet bình thường nhưng người dùng bên ngoài lại không thể mở kết nối mới vào máy đó. Đây thường là hệ quả của **NAT (Network Address Translation)** kết hợp với firewall có trạng thái, nhưng cũng có thể do dịch vụ không lắng nghe đúng địa chỉ, firewall trên máy chủ, định tuyến bất đối xứng, double NAT hoặc CGNAT của nhà mạng.

Khi một thiết bị bên trong chủ động kết nối ra ngoài, NAT thường tạo một ánh xạ địa chỉ/cổng và firewall ghi nhận trạng thái luồng. Gói phản hồi khớp với luồng đã mở có thể đi vào theo trạng thái đó. Một kết nối mới khởi tạo từ Internet không có ánh xạ hoặc trạng thái tương ứng thường bị loại bỏ. Muốn nhận kết nối mới, cần xác định thiết bị nào giữ địa chỉ công cộng, tạo quy tắc chuyển tiếp đúng giao thức/cổng và cho phép firewall theo chính sách.

## 1. Vì sao outbound hoạt động còn inbound thất bại?

Hãy hình dung máy chủ nội bộ có địa chỉ riêng `192.168.10.20`, gateway NAT có địa chỉ công cộng `203.0.113.10`, và client Internet muốn truy cập TCP port `8443`.

Khi máy nội bộ chủ động mở kết nối ra ngoài, NAT có thể tạo trạng thái như sau:

```text
Inside host:       192.168.10.20:51000
Public NAT:        203.0.113.10:62001
Remote server:     198.51.100.40:443
Protocol:          TCP
```

Gói phản hồi từ `198.51.100.40:443` về `203.0.113.10:62001` khớp với trạng thái đã tạo. NAT dịch đích trở lại `192.168.10.20:51000` và firewall cho phép packet thuộc luồng đã được thiết lập theo policy.

Ngược lại, một client Internet gửi SYN mới đến `203.0.113.10:8443` không nhất thiết có ánh xạ tới `192.168.10.20:8443`. Gateway không biết nên chuyển packet đến máy nội bộ nào; firewall cũng có thể xem đây là kết nối mới không được cho phép. Packet bị drop hoặc reject trước khi đến server.

```mermaid
flowchart LR
    H[Host nội bộ] -->|Kết nối outbound từ LAN| N[Gateway NAT và stateful firewall]
    N -->|Tạo mapping và state| S[Server Internet]
    S -->|Reply khớp state| N
    N -->|Dịch ngược về host nội bộ| H
    C2[Client Internet khác] -->|SYN mới đến public IP:port| N
    N -->|Không có mapping hoặc rule cho phép| D[Drop hoặc reject]
    D -.->|Không đến được| H
```

Điểm quan trọng: **chiều trả lời của một luồng outbound** và **một luồng inbound mới** là hai trường hợp khác nhau. Việc outbound thành công chỉ chứng minh đường đi và policy cho luồng outbound/return tương ứng đang hoạt động; nó không chứng minh inbound mới được phép.

## 2. NAT translation và firewall filtering là hai chức năng khác nhau

NAT thay đổi thông tin địa chỉ IP và đôi khi cả port trong packet. Firewall quyết định packet nào được phép đi qua. Hai chức năng thường nằm chung một router nhưng không nên coi chúng là một khái niệm.

| Chức năng | Câu hỏi nó giải quyết |
|---|---|
| SNAT (Source NAT) | Đổi địa chỉ nguồn khi packet đi ra, thường để nhiều host private dùng chung địa chỉ public |
| PAT/NAPT | Dùng port để phân biệt nhiều luồng khi dịch nhiều host/port qua một địa chỉ public |
| DNAT (Destination NAT) | Đổi địa chỉ đích, thường dùng để chuyển tiếp kết nối từ public endpoint đến server private |
| Stateful firewall | Theo dõi trạng thái luồng và quyết định cho phép packet thuộc luồng đã thiết lập hay packet mở luồng mới |
| ACL/stateless filtering | Lọc theo điều kiện packet như địa chỉ, protocol và port mà không nhất thiết theo dõi toàn bộ vòng đời kết nối |

Outbound NAT thường tạo SNAT/PAT mapping. Inbound server publishing thường cần DNAT hoặc port-forward rule cùng firewall allow rule. Một số thiết bị tự tạo quy tắc liên quan khi cấu hình port forwarding; thiết bị khác yêu cầu cấu hình NAT và firewall riêng.

Không phải mọi NAT đều có cùng hành vi lọc. Mapping behavior và filtering behavior là hai đặc tính riêng. Một NAT có thể giữ mapping theo endpoint-independent hoặc phụ thuộc endpoint; firewall có thể cho phép hoặc hạn chế packet đến theo địa chỉ/port peer. Khi xử lý NAT traversal, cần biết chính xác hành vi thiết bị thay vì chỉ gọi chung là “NAT type”.

## 3. Port forwarding: đưa kết nối mới đến đúng máy nội bộ

**Port forwarding** là quy tắc ánh xạ kết nối đến public IP/port sang private IP/port của server. Ví dụ:

```text
Public endpoint:   203.0.113.10:8443/TCP
Forward to:        192.168.10.20:443/TCP

External client
  -> 203.0.113.10:8443
  -> Gateway DNAT
  -> 192.168.10.20:443
  -> Server application
```

Để quy tắc hoạt động, cần xác minh tất cả điều kiện:

1. Gateway có địa chỉ public thực sự hoặc có thiết bị upstream chuyển tiếp đến nó.
2. Quy tắc dùng đúng protocol (TCP hay UDP), public port và private destination.
3. Private IP của server ổn định, thường được cấu hình tĩnh hoặc DHCP reservation.
4. Firewall gateway cho phép kết nối mới đến đúng public endpoint.
5. Firewall trên host cho phép traffic đến private port.
6. Ứng dụng đang lắng nghe đúng port và đúng interface.
7. Server có đường trả lời đi qua gateway/NAT tương ứng.
8. Client ngoài mạng đang kết nối đúng public IP hoặc DNS record.

Ví dụ một dịch vụ TCP HTTPS nội bộ:

| Thành phần | Giá trị ví dụ |
|---|---|
| Public IP | `203.0.113.10` |
| Public port | `8443/TCP` |
| Private server | `192.168.10.20` |
| Private port | `443/TCP` |
| Host firewall | Allow TCP/443 từ các nguồn được phép |
| Gateway | DNAT `203.0.113.10:8443` đến `192.168.10.20:443` |

Quy tắc TCP/8443 không tự mở UDP/8443. TCP và UDP có không gian port riêng và cần policy riêng.

## 4. Double NAT và CGNAT

Port forwarding trên router trong nhà chỉ đủ khi router đó trực tiếp sở hữu địa chỉ public hoặc router phía trước cũng chuyển tiếp đúng.

### Double NAT

Trong mô hình double NAT, có hai thiết bị NAT nối tiếp:

```text
Internet
   |
[ISP router: upstream address]
   |
[Home router: 192.168.1.1 WAN / 10.0.0.1 LAN]
   |
[Server: 10.0.0.20]
```

Nếu cả modem/router ISP và router riêng đều thực hiện NAT, kết nối inbound phải đi qua cả hai lớp. Có thể:

- Đặt thiết bị ISP ở bridge mode nếu nhà mạng và thiết bị hỗ trợ, để router riêng nhận public IP.
- Cấu hình port forward trên thiết bị ISP đến WAN IP của router riêng, rồi cấu hình tiếp trên router riêng đến server.
- Dùng DMZ host trên thiết bị upstream chỉ khi hiểu rõ phạm vi và chính sách bảo mật; DMZ host thường chuyển nhiều lưu lượng unsolicited đến một thiết bị, nên không phải cách thay thế an toàn cho từng port-forward rule.

WAN IP của router riêng nằm trong dải private hoặc shared address là dấu hiệu có NAT upstream. Tuy nhiên, cần kiểm tra sơ đồ thực tế và địa chỉ do ISP cấp.

### Carrier-Grade NAT (CGNAT)

Nhà mạng có thể đặt nhiều thuê bao sau một NAT dùng chung địa chỉ IPv4 public. Router nhà bạn nhận một địa chỉ WAN thuộc dải private hoặc shared address space, ví dụ `100.64.0.0/10`, thay vì public IPv4 có thể nhận kết nối trực tiếp.

Trong CGNAT, bạn không kiểm soát NAT ở phía nhà mạng. Cấu hình port forwarding trên router nhà không thể tự tạo mapping ở CGNAT. Các lựa chọn hợp lệ tùy nhà mạng và yêu cầu dịch vụ:

- Yêu cầu ISP cấp public IPv4 hoặc dịch vụ inbound/static IP.
- Dùng IPv6 toàn cục nếu ISP cấp và firewall IPv6 được cấu hình phù hợp.
- Dùng VPN/tunnel hoặc reverse tunnel từ máy nội bộ đến một endpoint public mà bạn kiểm soát.
- Đặt dịch vụ trên hạ tầng có public endpoint.

Không nên nhầm địa chỉ `100.64.0.0/10` với public IPv4. Đây là Shared Address Space được dành cho môi trường CGNAT.

## 5. NAT mapping có thời hạn, đặc biệt với UDP

Nhiều NAT và firewall duy trì state theo timeout. Mapping được tạo khi thấy traffic phù hợp và có thể bị xóa sau một khoảng thời gian không hoạt động.

- TCP state thường được theo dõi theo trạng thái bắt tay, truyền dữ liệu và đóng kết nối; timeout khác nhau cho established, closing và half-open.
- UDP không có handshake hay FIN ở tầng vận chuyển. Thiết bị thường dùng idle timeout cho UDP mapping; thời hạn phụ thuộc loại NAT/firewall và cấu hình.
- Một UDP service có thể hoạt động ngay sau khi gửi datagram outbound nhưng không nhận được datagram inbound sau khi mapping hết hạn.

Nếu ứng dụng cần duy trì khả năng nhận phản hồi UDP qua mapping outbound, nó có thể gửi keepalive theo chu kỳ phù hợp với timeout thiết bị. Keepalive tiêu tốn traffic và không bảo đảm mọi NAT/firewall giữ mapping vô hạn. Với một dịch vụ cần nhận datagram mới từ peer bất kỳ, keepalive outbound cũng không thay thế port forwarding hoặc policy inbound.

### TCP keepalive không mở public listener

TCP keepalive có thể giúp phát hiện peer không còn phản hồi hoặc giữ state cho một kết nối đã được thiết lập tùy thiết bị. Nó không biến một TCP connection outbound thành một server public có thể nhận kết nối TCP mới trên port tùy ý. Muốn nhận connection mới, vẫn cần public route/mapping và firewall policy phù hợp.

## 6. IPv6: không nhất thiết có NAT nhưng vẫn có firewall

Trong mạng IPv6, host thường có địa chỉ unicast toàn cục có thể định tuyến mà không cần NAT44/PAT như IPv4. Tuy nhiên, router và host firewall vẫn có thể chặn kết nối inbound mới theo mặc định.

Vì vậy, nếu máy IPv6 truy cập outbound được nhưng inbound không được:

- Kiểm tra host có global unicast address hay chỉ có link-local/ULA.
- Kiểm tra route IPv6 hai chiều.
- Kiểm tra firewall trên router và host.
- Kiểm tra ứng dụng bind vào IPv6 address hoặc wildcard phù hợp.
- Kiểm tra DNS có AAAA record đúng và client đang thực sự dùng IPv6.

IPv6 không đồng nghĩa “mọi host đều mở ra Internet”. Firewall stateful vẫn thường cho phép traffic trả lời của kết nối outbound nhưng chặn kết nối mới từ Internet. Không cần NAT không có nghĩa không cần policy bảo vệ.

## 7. Dịch vụ có thể không lắng nghe đúng địa chỉ hoặc port

Trước khi kết luận NAT chặn inbound, xác minh server thực sự đang mở socket ở đúng endpoint.

Các tình huống phổ biến:

- Ứng dụng chỉ bind `127.0.0.1`, nên chỉ nhận kết nối từ chính host.
- Ứng dụng bind vào private IP khác với IP mà DNAT chuyển đến.
- Ứng dụng chỉ mở TCP nhưng client đang dùng UDP, hoặc ngược lại.
- Port cấu hình ở gateway khác port ứng dụng đang lắng nghe.
- Service chưa chạy, bị crash hoặc chỉ lắng nghe trong container/network namespace khác.
- Container publish port chưa đúng hoặc host firewall chặn port được publish.

Trên Linux:

```bash
ss -lntup
ss -lntp 'sport = :443'
ss -lnup 'sport = :5353'
```

Trên Windows:

```powershell
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
netstat -ano
```

`ss`/`netstat` cho biết socket local đang listen/bind và port; cần liên hệ PID/process để xác nhận đúng service. Với UDP, không có trạng thái LISTEN giống TCP trong TCP state machine, nhưng socket vẫn có thể bind vào địa chỉ/port để nhận datagram.

## 8. Return path và định tuyến bất đối xứng

Ngay cả khi inbound packet đến server, kết nối vẫn có thể thất bại nếu response đi ra sai gateway hoặc bị firewall khác chặn.

Ví dụ:

```text
Inbound:
Client -> Router A -> Server

Return:
Server -> Router B -> Client
```

Nếu Router B không có state tương ứng hoặc packet trả lời không đi qua NAT đã tạo mapping, NAT/firewall có thể drop response hoặc client không nhận được. Đây là vấn đề định tuyến bất đối xứng (asymmetric routing).

Kiểm tra:

- Default gateway của server.
- Policy routing, nhiều NIC, VPN và route tĩnh.
- Source address mà server chọn khi gửi response.
- Firewall state table ở cả hai chiều.
- NAT state và route giữa gateway upstream/downstream.

Với server nhiều interface hoặc nhiều đường Internet, cần bảo đảm request và response dùng đường đi tương thích với stateful firewall/NAT. Không nên chỉ kiểm tra SYN đến server rồi kết luận inbound hoạt động.

## 9. Hairpin NAT: thử public IP từ bên trong có thể thất bại

Một client trong cùng LAN truy cập public IP của router để vào một server nội bộ là tình huống **NAT loopback/hairpin NAT**. Không phải router nào cũng hỗ trợ hoặc bật tính năng này.

Ví dụ, máy trong LAN truy cập `203.0.113.10:8443`, trong khi server thật là `192.168.10.20:443`. Router cần xử lý cả DNAT và thường cả SNAT để response quay lại đúng đường. Nếu không hỗ trợ hairpin, truy cập public IP từ bên trong có thể thất bại dù client bên ngoài Internet truy cập được.

Để phân biệt, thử từ một mạng thực sự bên ngoài, chẳng hạn kết nối di động không đi qua Wi-Fi LAN. Nếu external test thành công nhưng LAN test qua public IP thất bại, kiểm tra hairpin NAT hoặc dùng split-horizon DNS để client nội bộ phân giải trực tiếp private IP.

## 10. NAT traversal cho ứng dụng peer-to-peer

Một số ứng dụng cần hai peer phía sau NAT trao đổi trực tiếp. Chúng có thể dùng kỹ thuật NAT traversal:

- **STUN** giúp endpoint khám phá địa chỉ/port được quan sát từ phía server STUN và một số đặc tính NAT.
- **ICE** thu thập và thử các candidate đường truyền, có thể chọn direct path hoặc relay.
- **TURN** chuyển tiếp traffic qua relay khi direct connectivity không thể thiết lập.
- **Hole punching** khiến hai peer gửi traffic outbound gần đồng thời để tạo mapping/filter state phù hợp trên một số loại NAT.

Các kỹ thuật này không bảo đảm kết nối trực tiếp qua mọi NAT/firewall. Symmetric mapping, endpoint-dependent filtering, CGNAT, firewall policy và timeout có thể khiến direct path thất bại; relay là phương án dự phòng phổ biến.

STUN không phải công cụ mở port tùy ý trên router và không thay thế firewall rule. TURN relay cần một dịch vụ public có thể truy cập và có chi phí băng thông/độ trễ. ICE thường kết hợp nhiều candidate và kiểm tra connectivity thay vì giả định một NAT type là đủ để dự đoán kết quả.

## 11. UPnP, NAT-PMP và PCP

Một số gateway hỗ trợ giao thức để thiết bị trong LAN yêu cầu tạo port mapping:

- **UPnP IGD** cho phép ứng dụng yêu cầu gateway tạo hoặc xóa port mapping.
- **NAT-PMP** và **PCP (Port Control Protocol)** cung cấp cách yêu cầu mapping qua NAT gateway theo đặc tả tương ứng.

Các cơ chế này có thể thuận tiện cho game, media hoặc ứng dụng peer-to-peer, nhưng khả năng hỗ trợ và policy phụ thuộc router/ISP. Không nên bật quản trị mapping tự động rộng rãi trên mạng không tin cậy; cần giới hạn thiết bị được phép yêu cầu mapping, thời hạn lease và port được mở. Một mapping được tạo thành công ở router nhà cũng không vượt qua CGNAT upstream nếu ISP không hỗ trợ mapping tương ứng.

## 12. Quy trình chẩn đoán theo từng điểm trên đường đi

Khi outbound hoạt động nhưng inbound thất bại, đừng bắt đầu bằng cách thay đổi nhiều firewall rule cùng lúc. Xác định packet dừng ở đâu.

### Bước 1: xác minh endpoint public

- Kiểm tra public IPv4/IPv6 mà ISP cấp và so sánh với địa chỉ WAN của router.
- Nếu WAN IP là private hoặc thuộc `100.64.0.0/10`, tìm NAT upstream/double NAT/CGNAT.
- Kiểm tra DNS A/AAAA record trỏ đúng địa chỉ public hiện tại.
- Xác nhận client thử nghiệm nằm ngoài LAN để loại trừ hairpin NAT.

### Bước 2: xác minh service trên host

- Xác nhận service đang chạy.
- Kiểm tra TCP listener hoặc UDP socket bind đúng private IP/port.
- Kiểm tra bind address không chỉ là loopback.
- Kiểm tra host firewall, container port publishing và namespace.
- Thử kết nối từ một host khác trong cùng LAN đến private IP/port.

### Bước 3: xác minh NAT và firewall gateway

- Kiểm tra DNAT/port-forward rule đúng protocol, public port và private destination.
- Kiểm tra firewall allow rule cho nguồn cần thiết.
- Kiểm tra rule order, zone/interface và log drop.
- Nếu double NAT, kiểm tra mapping ở cả thiết bị upstream và router riêng.
- Nếu CGNAT, xác định phương án public endpoint hoặc tunnel phù hợp.

### Bước 4: bắt packet ở nhiều điểm

| Điểm capture | Câu hỏi |
|---|---|
| Bên ngoài gateway | SYN hoặc UDP datagram có đến public IP không? |
| LAN phía sau gateway | Packet đã được DNAT và chuyển đến private host chưa? |
| Trên server | Packet có đến NIC/socket host không? |
| Chiều trả lời | Server có gửi SYN-ACK/UDP response không, và packet đi qua gateway nào? |

Với TCP:

- Không thấy SYN ở WAN: kiểm tra client, DNS, ISP route hoặc upstream firewall.
- Có SYN ở WAN nhưng không có SYN ở LAN: kiểm tra DNAT và firewall gateway.
- Có SYN ở server nhưng không có SYN-ACK: kiểm tra service listener, host firewall và TCP stack.
- Có SYN-ACK ở server nhưng client không nhận: kiểm tra return route, NAT state và firewall chiều về.
- Handshake hoàn tất nhưng ứng dụng lỗi: kiểm tra protocol, TLS, authentication và logic service.

Với UDP, không có handshake chuẩn để xác nhận đường đi. Dùng packet capture hai đầu, sequence/message ID ở tầng ứng dụng và response/telemetry nếu giao thức có. Một datagram outbound thành công không chứng minh một datagram inbound mới sẽ được phép.

## 13. Công cụ quan sát và packet capture

### Linux

Kiểm tra socket:

```bash
ss -lntup
ip route
ip rule
```

Bắt TCP SYN đến port dịch vụ:

```bash
sudo tcpdump -nn -i any 'tcp port 443 and (tcp[tcpflags] & tcp-syn != 0)'
```

Bắt UDP đến port dịch vụ:

```bash
sudo tcpdump -nn -i any 'udp port 5353'
```

Theo dõi conntrack trên Linux nếu công cụ và module có sẵn:

```bash
sudo conntrack -L
sudo conntrack -E
```

`conntrack -L` hiển thị các flow state đang theo dõi; `conntrack -E` theo dõi sự kiện state. Cần quyền phù hợp và cài gói công cụ tương ứng. Output phụ thuộc kernel và cấu hình conntrack.

### Windows

Kiểm tra route và socket:

```powershell
Get-NetRoute
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
Get-NetFirewallProfile
```

Có thể dùng Windows Defender Firewall logging hoặc Windows Filtering Platform diagnostics để tìm rule drop. `Test-NetConnection` hữu ích cho TCP từ một máy client:

```powershell
Test-NetConnection 203.0.113.10 -Port 8443 -InformationLevel Detailed
```

Lệnh này kiểm tra TCP connectivity từ điểm chạy lệnh; nó không kiểm tra UDP và không thay thế capture ở server/gateway.

### Wireshark display filter

| Filter | Mục đích |
|---|---|
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | SYN mới từ client |
| `tcp.flags.syn == 1 && tcp.flags.ack == 1` | SYN-ACK trả về |
| `tcp.port == 8443` | Lưu lượng TCP có một đầu dùng port 8443 |
| `udp.port == 5353` | Lưu lượng UDP có một đầu dùng port 5353 |
| `icmp || icmpv6` | Thông báo ICMP/ICMPv6 liên quan đến lỗi hoặc unreachable |

Capture trên host có thể chịu ảnh hưởng offload; với vấn đề NAT, capture đồng thời ở WAN và LAN của gateway thường hữu ích hơn một capture đơn lẻ trên server.

## 14. Ví dụ phân tích một kết nối TCP inbound thất bại

Giả sử:

```text
Public endpoint: 203.0.113.10:8443/TCP
Private server:  192.168.10.20:443/TCP
Client:          198.51.100.77:53000
```

Packet capture ở WAN gateway thấy:

```text
198.51.100.77:53000 -> 203.0.113.10:8443  SYN
```

Nhưng capture ở LAN không thấy packet đến `192.168.10.20:443`. Điều này thu hẹp phạm vi điều tra về gateway: DNAT rule không khớp, firewall drop, sai interface/zone, sai protocol/port hoặc rule không áp dụng vào đúng public IP.

Nếu LAN capture thấy:

```text
198.51.100.77:53000 -> 192.168.10.20:443  SYN
```

nhưng server không trả SYN-ACK, kiểm tra `ss -lntp`, bind address, host firewall và trạng thái TCP stack. Nếu server trả SYN-ACK nhưng WAN capture không thấy packet trả ra, kiểm tra gateway state, route và policy chiều về.

Không nên suy ra NAT hoạt động chỉ vì thấy SYN ở WAN; cần thấy packet đã được dịch/chuyển đúng vào LAN và response quay lại đúng client.

## 15. Những hiểu lầm cần tránh

**“Outbound hoạt động nghĩa là port inbound cũng mở.”** Không đúng. Outbound tạo state/mapping cho luồng cụ thể; kết nối inbound mới cần mapping và policy riêng.

**“NAT và firewall là cùng một chức năng.”** Không đúng. NAT dịch địa chỉ/port; firewall quyết định packet được phép đi qua. Chúng thường phối hợp nhưng cần kiểm tra riêng.

**“Port forwarding trên router nhà luôn đủ.”** Không đúng nếu có double NAT hoặc CGNAT upstream. Cần mapping trên từng lớp hoặc một public endpoint có thể nhận kết nối.

**“IPv6 không có NAT nên inbound luôn mở.”** Không đúng. Stateful firewall trên router hoặc host vẫn có thể chặn kết nối mới.

**“TCP keepalive mở port để client mới kết nối vào.”** Không đúng. Keepalive thuộc một kết nối TCP đã tồn tại, không tạo listener hoặc mapping server inbound tùy ý.

**“UDP không có handshake nên không thể biết packet đến nơi.”** Không đúng hoàn toàn. UDP không có ACK chuẩn, nhưng ứng dụng có thể định nghĩa response, sequence ID hoặc telemetry để xác nhận ở tầng ứng dụng.

**“Test public IP từ trong LAN luôn phản ánh kết quả từ Internet.”** Không đúng. Router có thể không hỗ trợ hairpin NAT; cần thử từ mạng ngoài.

**“STUN tự mở port trên mọi NAT.”** Không đúng. STUN hỗ trợ khám phá địa chỉ và đặc tính NAT; direct traversal có thể thất bại và cần TURN relay.

## 16. Checklist xử lý sự cố

Khi máy nội bộ kết nối outbound được nhưng không nhận inbound:

1. Ghi rõ protocol, public IP, public port, private IP, private port và nguồn client thử nghiệm.
2. Xác minh service đang listen/bind đúng địa chỉ và port trên host.
3. Thử từ một máy khác trong LAN để tách lỗi ứng dụng/host khỏi NAT.
4. So sánh WAN IP router với public IP quan sát từ Internet để phát hiện double NAT/CGNAT.
5. Kiểm tra DNAT/port forwarding và firewall rule ở mọi lớp NAT.
6. Kiểm tra host firewall, container mapping và network namespace.
7. Bắt packet ở WAN, LAN và server để xác định vị trí packet bị dừng.
8. Kiểm tra response route, nhiều NIC, VPN và asymmetric routing.
9. Với UDP, xem mapping timeout, keepalive, sequence ID và application response.
10. Với IPv6, xác minh global address, route và firewall thay vì tìm NAT port mapping.
11. Thử từ mạng thực sự bên ngoài để loại trừ hairpin NAT.
12. Sau khi sửa, chỉ mở protocol/port và phạm vi nguồn cần thiết; ghi lại rule và xác minh bằng capture hai chiều.

Outbound thành công và inbound thất bại thường xuất phát từ khác biệt giữa traffic trả lời của một flow đã có state và kết nối mới từ Internet. Xác định public endpoint, NAT mapping, firewall policy, service listener và return path theo từng chặng sẽ cho biết packet dừng ở đâu. Port forwarding chỉ giải quyết một phần của đường đi; toàn bộ gateway, host và ứng dụng đều phải được cấu hình phù hợp.
