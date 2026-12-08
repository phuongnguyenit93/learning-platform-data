# Kiểm tra default route, next hop và khả năng tiếp cận gateway

Một máy trạm có địa chỉ IP và DNS hợp lệ vẫn có thể truy cập được máy cùng VLAN nhưng không kết nối được ứng dụng ở mạng khác. Một máy chủ cũng có thể trả lời yêu cầu từ subnet nội bộ nhưng thất bại với người dùng ở chi nhánh. Khi đó cần kiểm tra **route được chọn**, **next hop mà gói thực sự gửi đến**, và **khả năng chuyển tiếp qua gateway**, thay vì vội đổi DNS, firewall hay khởi động lại router.

Bài học thuộc chương **Định tuyến** của module **NETWORK_TROUBLESHOOTING**. Người học sẽ xây dựng quy trình xác định triệu chứng và phạm vi ảnh hưởng, đọc bảng định tuyến IPv4/IPv6, phân biệt default route với route cụ thể hơn, kiểm tra kết nối tới next hop ở tầng hai và tầng ba, quan sát log/capture để tìm điểm hỏng, rồi đối chiếu TCP, TLS và HTTP để xác minh kết quả. Mục đích là khoanh vùng nguyên nhân từ bằng chứng đo được, tránh sửa cấu hình theo phỏng đoán.

## 1. Bốn khái niệm cần phân biệt

| Thuật ngữ | Ý nghĩa khi chẩn đoán | Ví dụ |
| --- | --- | --- |
| **Route** | Quy tắc chọn đường đi cho gói IP có đích thuộc một prefix | 192.0.2.0/24 trực tiếp trên eth0 |
| **Default route** | Đường đi dự phòng khi không có route đích phù hợp cụ thể hơn; IPv4 là 0.0.0.0/0, IPv6 là ::/0 | default via 192.0.2.1 dev eth0 |
| **Next hop** | Thiết bị kế tiếp mà gói được chuyển tới trên đường đến đích; có thể là router láng giềng | 192.0.2.1 trên Ethernet cục bộ |
| **Gateway reachability** | Khả năng truyền frame/gói tới gateway và khả năng gateway xử lý/chuyển tiếp đúng yêu cầu | ARP học MAC của 192.0.2.1, gateway có tuyến tiếp tới đích |

**Có default route** không bảo đảm đích có thể truy cập: next hop có thể sai, đường tầng hai bị lỗi, gateway không có route tiếp theo, ACL/NAT chặn hoặc đường phản hồi thiếu route. **Ping gateway thành công** chỉ chứng minh một kiểu lưu lượng tới địa chỉ của gateway ở thời điểm đó; nó không chứng minh gateway sẽ forward TCP 443 tới server. Ngược lại, gateway không phản hồi ICMP Echo có thể do chính sách bảo vệ control plane trong khi forwarding vẫn hoạt động.

Một điểm hay bị nhầm: máy trạm trên Ethernet thường cần next hop thuộc mạng **on-link** mà máy có thể phân giải địa chỉ phần cứng qua ARP (IPv4) hoặc Neighbor Discovery (IPv6). Với một số topology chuyên biệt, route đệ quy, tunnel, điểm-điểm hoặc cấu hình **onlink**, cách giải quyết next hop có thể khác. Vì vậy phải xem route thật của hệ điều hành, không suy tuyệt đối chỉ từ IP và subnet mask.

## 2. Hệ điều hành thực sự chọn đường đi như thế nào?

Giả sử một máy Linux có cấu hình **minh họa**:

~~~text
Interface eth0: 192.0.2.10/24
Gateway:       192.0.2.1
Máy cùng LAN:  192.0.2.20
Đích xa:       203.0.113.80

Routing table:
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10
default via 192.0.2.1 dev eth0
~~~

Các dải 192.0.2.0/24 và 203.0.113.0/24 là **địa chỉ dành cho tài liệu**, không phải hệ thống Internet thực để thử kết nối. Trong lab, thay bằng dải IP được cấp và đích được phép kiểm tra.

Khi gửi tới 192.0.2.20, máy dùng route **192.0.2.0/24** và tìm MAC của 192.0.2.20 trên LAN. Khi gửi tới 203.0.113.80, máy không có route cụ thể tới đích nên chọn **default route** và tìm MAC của **192.0.2.1**; frame Ethernet mang MAC đích của gateway nhưng gói IP bên trong vẫn có **IP đích 203.0.113.80**. Router nhận frame rồi thực hiện quyết định định tuyến tiếp.

~~~mermaid
flowchart TD
    A["Ứng dụng gửi đến IP đích"] --> B{"Tra cứu route theo quy tắc/chính sách"}
    B --> C{"Có route phù hợp?"}
    C -->|Không| X["Không có route: lỗi Network unreachable"]
    C -->|Có| D{"Route là connected/on-link?"}
    D -->|Có| E["ARP/ND cho IP đích nếu cần"]
    D -->|Không| F["Xác định next hop và interface đi ra"]
    F --> G["ARP/ND next hop nếu là Ethernet on-link"]
    E --> H["Gửi frame/gói ra interface"]
    G --> H
    H --> I["Thiết bị kế tiếp kiểm tra route, policy, NAT..."]
    I --> J["Đích xử lý và trả lời theo đường về"]
~~~

### Longest prefix match là quy tắc nền tảng

Khi có nhiều route có thể khớp, hệ thống ưu tiên tuyến có **prefix dài nhất** trong phạm vi bảng/chính sách được chọn. Ví dụ:

~~~text
192.0.2.0/24    dev eth0
203.0.113.0/24  via 192.0.2.254 dev eth0
0.0.0.0/0       via 192.0.2.1   dev eth0
~~~

Đích 203.0.113.80 đi qua **192.0.2.254** vì /24 cụ thể hơn /0, ngay cả khi default gateway **192.0.2.1** vẫn hoạt động. Nếu .254 không còn tồn tại, việc chỉnh default route sẽ **không sửa** luồng tới 203.0.113.80; cần tìm route /24 đã được cài từ đâu.

Khi các route có **cùng prefix**, hệ điều hành hoặc router có thể chọn theo administrative distance/route preference, metric, policy hoặc ECMP; cách áp dụng phụ thuộc hệ điều hành và giao thức. Trên máy nhiều NIC/VPN còn có các **routing table và policy rule** khác nhau. Không chỉ đọc dòng default rồi cho rằng mọi lưu lượng đều đi theo dòng đó.

## 3. Chuẩn bị hồ sơ sự cố và các phép đo đối chứng

Trước khi thao tác, ghi:

1. **Nguồn:** hostname, IP/prefix, interface, VLAN/SSID/VPN, hệ điều hành, route và địa chỉ nguồn được chọn.
2. **Đích:** IP hoặc hostname, giao thức/cổng; nếu dùng hostname, lưu kết quả DNS và IP nào ứng dụng thực sự kết nối.
3. **Phạm vi:** một máy, một subnet, một VLAN, cả chi nhánh hay chỉ một đích; máy khác cùng mạng có thành công không?
4. **Thời gian:** lần cuối hoạt động bình thường, thời điểm lỗi đầu tiên, có thay đổi DHCP, VPN, gateway HA, tường lửa hoặc dynamic routing không?
5. **Dấu hiệu có thể lặp lại:** lỗi “Network unreachable”, timeout, “No route to host”, TCP RST, 502/504 hay chỉ ping không có phản hồi?
6. **Đối chứng:** cùng nguồn tới đích trong LAN, cùng nguồn tới IP khác ngoài LAN, nguồn khác tới cùng đích, truy cập bằng IP so với hostname.

Ví dụ mô tả có ích:

> “Từ 14:20 (UTC+7), máy A 192.0.2.10/24 truy cập server 203.0.113.80:443 thất bại; máy cùng VLAN 192.0.2.20 truy cập được. Route lookup trên A chọn 192.0.2.254 cho 203.0.113.80; ARP next hop .254 không hoàn tất. Default route vẫn là 192.0.2.1. Chưa xác minh nguồn tạo route /24.”

Mô tả này cung cấp ranh giới đo được, chưa tự gán lỗi cho router hoặc firewall.

## 4. Đọc default route, prefix và next hop trên Linux

Các lệnh dưới đây **chỉ đọc** trên máy Linux có bộ công cụ iproute2. Chọn đúng interface thay cho eth0.

~~~bash
date -Is
ip -br link
ip -4 address show
ip -4 route show table main
ip -4 rule show
ip -4 route show table all
~~~

**Điểm cần xem:**

- Có địa chỉ IPv4/prefix đúng trên interface đi ra không?
- Có default route **0.0.0.0/0** trong bảng mà lưu lượng đang sử dụng không?
- Default route dùng **via IP nào**, **dev nào**, **metric nào** và **src nào**?
- Có route đích cụ thể hơn (ví dụ /24) hoặc route kiểu unreachable/blackhole/prohibit không?
- Có policy routing qua **ip rule**, VRF, namespace hoặc VPN khiến tra cứu khác bảng main không?

Quan trọng nhất là hỏi hệ điều hành **đã chọn tuyến nào cho đích đang lỗi**:

~~~bash
ip -4 route get 203.0.113.80
ip -4 route get 192.0.2.20
~~~

Ví dụ output minh họa cho route đúng:

~~~text
203.0.113.80 via 192.0.2.1 dev eth0 src 192.0.2.10 uid 1000
    cache
~~~

Ý nghĩa: gói từ máy này tới 203.0.113.80 dự kiến đi qua next hop 192.0.2.1 trên eth0, nguồn 192.0.2.10. Từ **“via”** chỉ next hop được chọn; nó **chưa chứng minh** gói có tới router hoặc router đã forward. Một số phiên bản có thể không hiển thị dòng cache hoặc có thêm trường khác.

Nếu cần so theo một địa chỉ nguồn cụ thể trên máy nhiều interface:

~~~bash
ip -4 route get 203.0.113.80 from 192.0.2.10
~~~

Lệnh chỉ kiểm tra quyết định route theo tham số cung cấp; ứng dụng thật có thể bind interface, source, network namespace, fwmark hoặc dùng VPN/policy khác. Khi kết quả của ứng dụng và route lookup khác nhau, hãy điều tra yếu tố đó.

## 5. Đọc bảng định tuyến trên Windows

Trong PowerShell với quyền phù hợp, các phép kiểm tra đọc:

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPInterface -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
route print -4
Find-NetRoute -RemoteIPAddress 203.0.113.80
~~~

Kiểm tra:

- **DestinationPrefix:** 0.0.0.0/0 cho IPv4 default route; các route cụ thể có thể thắng default.
- **NextHop, InterfaceIndex, InterfaceAlias:** next hop và NIC thực tế.
- **RouteMetric, InterfaceMetric:** chỉ số ưu tiên trong quá trình chọn tuyến phù hợp; cần xét prefix trước và quy tắc của Windows.
- **IPv4Address và prefix:** có đúng subnet được cấp hay không; VPN/Wi-Fi có thể chèn default route mới.

Ví dụ minh họa:

~~~text
DestinationPrefix  NextHop       InterfaceAlias  RouteMetric
0.0.0.0/0          192.0.2.1     Ethernet         0
203.0.113.0/24     192.0.2.254   Ethernet         10
~~~

Nếu 203.0.113.80 thất bại nhưng các đích khác vẫn thông, route **203.0.113.0/24** đáng được kiểm tra trước vì nó cụ thể hơn default. Với Windows, metric hiển thị trong các công cụ khác nhau có thể bao gồm hoặc tách route metric và interface metric; dùng kết quả **Find-NetRoute** để xem lựa chọn thực, không chỉ so sánh một con số thủ công.

## 6. Kiểm tra khả năng tiếp cận next hop trên Ethernet

Sau khi biết next hop, đặt câu hỏi: **máy nguồn có thể chuyển frame tới gateway trên cùng link không?** Trên IPv4 Ethernet, hệ điều hành thường dùng ARP để tìm MAC của next hop; trên IPv6 dùng Neighbor Discovery (ND).

### IPv4: ARP/neighbor và tầng hai

Linux:

~~~bash
ip -4 neigh show
ip -4 neigh show to 192.0.2.1 dev eth0
ping -n -c 3 -I eth0 192.0.2.1
~~~

Windows:

~~~powershell
Get-NetNeighbor -AddressFamily IPv4
arp -a
ping 192.0.2.1
~~~

Một số trạng thái Linux thường thấy:

| Trạng thái | Diễn giải |
| --- | --- |
| REACHABLE | Gần đây có bằng chứng neighbor phản hồi; không bảo đảm gateway chuyển tiếp đúng mọi traffic |
| STALE | Đã có ánh xạ MAC nhưng cần xác nhận lại khi sử dụng; **không phải lỗi tự thân** |
| DELAY / PROBE | Cơ chế phát hiện neighbor đang kiểm tra khả năng tiếp cận |
| INCOMPLETE | Đang phân giải địa chỉ phần cứng; chưa có mapping dùng được |
| FAILED | Nỗ lực xác thực neighbor/phân giải vừa thất bại; cần kiểm tra link và quan sát gói |

**Ping gateway không phải điều kiện đủ hoặc điều kiện cần** cho forwarding. Gateway có thể hạn chế ICMP; ngược lại, giao diện quản trị router trả ping được nhưng route/ACL/NAT tới đích vẫn sai.

Nếu ARP next hop liên tục INCOMPLETE/FAILED, đối chiếu:

- Link/NIC thực sự **up**, IP và prefix của nguồn có đúng không?
- Switchport gán đúng VLAN; trunk allowed VLAN, native VLAN, port security, STP và các chính sách tầng hai có phù hợp không?
- Địa chỉ next hop có nằm trong miền on-link như thiết kế? Có bị nhầm với router/gateway cũ không?
- Gateway đã bật đúng interface/SVI và có sở hữu IP ấy không? Có ARP inspection/DAI, ARP suppression hoặc HA gateway không?
- Capture thấy **ARP request** từ nguồn và **ARP reply** từ gateway không? Nếu server trả reply nhưng client không nhận, kiểm tra chiều về và switch.

Một phép capture ARP có giới hạn trên Linux, với quyền được cấp:

~~~bash
sudo tcpdump -i eth0 -nn -e -c 100 \
  'arp or (icmp and host 192.0.2.1)'
~~~

Nếu thấy nhiều request “Who has 192.0.2.1?” nhưng không có reply tại máy nguồn, kết luận chính xác là **client không nhận được ARP reply trong cửa sổ capture**. Chưa đủ để quy cho firewall hay gateway hỏng. Cần capture ở cổng gateway, đối chiếu MAC table và log switch hoặc thiết bị mạng.

### Gateway on-link và địa chỉ ngoài prefix

Với máy 192.0.2.10/**24**, default via **192.0.2.1** là next hop cùng subnet. Nếu ai đó đặt default via **198.51.100.1** trên eth0 mà không có cơ chế route tới next hop, hệ điều hành có thể từ chối cài route hoặc không phân giải được next hop. Tuy nhiên trong môi trường point-to-point, tunnel hoặc cấu hình onlink/recursive routing đặc biệt, một next hop ngoài prefix có thể được hỗ trợ. Kiểm tra route đã được hệ thống **chấp nhận** và cách nó phân giải, không khẳng định sai chỉ từ số IP.

## 7. Gateway reachable nhưng vẫn không truy cập được đích

Khi ARP/ND và một số phép thử tới gateway thành công, việc tìm lỗi **chưa kết thúc**. Router còn phải có route đi tiếp; thiết bị trung gian có thể áp ACL, NAT, firewall state, policy routing hoặc traffic shaping; đích cũng phải có route hồi đáp.

Để phân biệt lớp mạng và dịch vụ, thử từ đúng host nguồn:

**Linux:**

~~~bash
ip -4 route get 203.0.113.80
traceroute -n 203.0.113.80
curl -v --connect-timeout 5 --max-time 12 \
  https://example.invalid/
~~~

Lệnh curl tới example.invalid chỉ là **minh họa cú pháp**, không phải đích Internet dùng để kiểm tra thật; thay bằng tên/URL đã được cấp phép và DNS được xác minh. **traceroute** có thể chưa được cài trên mọi máy. Nếu cần kiểm tra trực tiếp một IP/cổng, dùng tên thật kết hợp tùy chọn --resolve khi phù hợp để giữ hostname/SNI; tránh bỏ kiểm chứng TLS như một cách “sửa” lỗi.

**Windows:**

~~~powershell
tracert -d 203.0.113.80
Test-NetConnection -ComputerName 203.0.113.80 -Port 443 -InformationLevel Detailed
~~~

### Diễn giải traceroute đúng giới hạn

Traceroute dựa trên TTL/Hop Limit để nhận phản hồi từ các nút trung gian. Một hop in dấu sao **không đồng nghĩa** hop đó làm rớt gói ứng dụng: router có thể chặn/rate-limit ICMP Time Exceeded, có ECMP, NAT hoặc các chính sách khác nhau đối với gói probe. Một đích trả ping hoặc traceroute không bảo đảm TCP 443 thông. Nếu cần xác định điểm drop, phối hợp capture ở nguồn/đích, counters, flow logs và quyết định routing **trên thiết bị trung gian** trong cùng thời điểm.

### Phân biệt đường đi và đường về

Giả sử client A gửi SYN tới server B qua router R1, B nhận được SYN nhưng A không thấy SYN-ACK. Điều đó có thể do firewall ở chiều về, route hồi đáp sai, NAT state không khớp hoặc server không gửi đáp ứng. Nếu chỉ capture ở A, chưa đủ chứng minh R1 chặn:

1. Bắt gói ở A: SYN có gửi ra? Có RST, ICMP lỗi hay trả lời nào về không?
2. Bắt gói ở B hoặc load balancer: SYN có đến? B có gửi SYN-ACK không?
3. So bảng route, ACL, NAT session/flow logs ở các thiết bị giữa A và B, cho **cả hai chiều**.
4. Giữ cùng 5-tuple, interface và timestamp để đối chiếu; lưu ý firewall stateful và NAT có thể làm địa chỉ/cổng thay đổi giữa các điểm.

Một default route đúng trên **máy A** không đảm bảo route của **máy B** về mạng nguồn A tồn tại. Nguyên nhân trực tiếp có thể là return path bị thiếu ở B hoặc router của B, dù chiều gửi đi đã thành công.

## 8. IPv6: default route và gateway link-local

IPv6 default route là **::/0**. Trên LAN, router thường quảng bá default route qua **Router Advertisement (RA)**; next hop thường là một địa chỉ **link-local fe80::/10** gắn với interface. Đừng xem gateway link-local là lỗi: nó chỉ có ý nghĩa trên link tương ứng và phải chỉ rõ interface nếu cần.

Linux:

~~~bash
ip -6 address show dev eth0
ip -6 route show
ip -6 route get 2001:db8:20::10
ip -6 neigh show dev eth0
ping -6 -c 3 -I eth0 fe80::1
~~~

Ví dụ output minh họa:

~~~text
default via fe80::1 dev eth0 proto ra metric 1024
2001:db8:10::/64 dev eth0 proto ra metric 256
~~~

**2001:db8::/32** là prefix IPv6 dành cho tài liệu. Khi IPv6 hoạt động bất thường, kiểm tra RA được phép nhận ở interface nào, policy quản trị RA, Neighbor Solicitation/Advertisement, prefix được cấp, default route và route source-specific nếu có. **DHCPv6 không tự thay thế mọi chức năng của RA**: host IPv6 thường vẫn học default router qua RA. Không đồng nhất việc IPv4 gateway đúng với IPv6 gateway đúng; ứng dụng dual-stack có thể chọn địa chỉ IPv6 trước rồi thất bại do route hoặc filter.

Windows có thể đọc:

~~~powershell
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
Get-NetNeighbor -AddressFamily IPv6
route print -6
~~~

Nếu không dùng IPv6 tại tổ chức, ghi rõ điều kiện đó; không vô hiệu hóa IPv6 trên host chỉ vì có triệu chứng chưa chẩn đoán.

## 9. Các tình huống chẩn đoán minh họa

### Tình huống A — Thiếu default route sau khi cấp IP tĩnh

**Bối cảnh:** máy ứng dụng A được đặt IPv4 tĩnh 192.0.2.10/24, có thể truy cập server B 192.0.2.20 trong cùng VLAN nhưng không truy cập 203.0.113.80:443.

~~~text
A$ ip -4 route show
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10

A$ ip -4 route get 203.0.113.80
RTNETLINK answers: Network is unreachable
~~~

**Triệu chứng:** A chỉ giao tiếp được subnet nội bộ; đích ngoài subnet thất bại.

**Nguyên nhân trực tiếp:** không có route phù hợp tới 203.0.113.80 trong ngữ cảnh routing của A, nên kernel không chọn được next hop. Đây là kết luận từ route lookup, không phải lỗi DNS/TLS.

**Nguyên nhân gốc cần xác minh:** biểu mẫu cấp IP tĩnh hoặc template máy thiếu bước cấu hình default gateway; phải đối chiếu yêu cầu, lịch sử triển khai và trạng thái quản lý cấu hình. Nếu A là server chỉ được truy cập mạng nội bộ có chủ đích, **không tự thêm default route** vì phạm vi an ninh có thể đã thiết kế như vậy.

**Khắc phục và đối chứng:** sau khi xác nhận gateway được phê duyệt (ví dụ 192.0.2.1) và lên kế hoạch rollback, người có quyền cập nhật route qua quy trình quản lý cấu hình; sau đó đo lại route lookup, ARP next hop và TCP/TLS/HTTP tới đích. Không coi “ping ra Internet” là tiêu chí duy nhất.

### Tình huống B — Có default route nhưng một đích vẫn lỗi

**Bối cảnh:** máy A 192.0.2.10/24 có default qua 192.0.2.1. Sau khi bật VPN, ứng dụng tới 203.0.113.80 lỗi nhưng các đích khác vẫn hoạt động.

~~~text
A$ ip -4 route show
192.0.2.0/24 dev eth0 scope link src 192.0.2.10
203.0.113.0/24 via 192.0.2.254 dev eth0
default via 192.0.2.1 dev eth0

A$ ip -4 route get 203.0.113.80
203.0.113.80 via 192.0.2.254 dev eth0 src 192.0.2.10

A$ ip -4 neigh show to 192.0.2.254 dev eth0
192.0.2.254 dev eth0 FAILED
~~~

**Triệu chứng:** một dải đích không kết nối được.

**Nguyên nhân trực tiếp:** hệ thống chọn next hop 192.0.2.254 của route /24 cụ thể, nhưng không phân giải được neighbor cho next hop đó trong điều kiện đo; default 192.0.2.1 không được chọn cho đích ấy.

**Nguyên nhân gốc ứng viên:** phần mềm VPN hoặc script cấu hình route đã cài tuyến /24 sai, hoặc gateway .254 đã rời VLAN nhưng cấu hình còn tồn tại. Kiểm tra nhật ký kết nối VPN, rule/routing table và thời điểm route được tạo; **không** xóa tuyến chỉ vì nó khác default nếu đó là đường bắt buộc của doanh nghiệp.

**Phép thử đối chứng:** thử đích thuộc dải khác để xác nhận default vẫn hoạt động; xác định .254 có phải next hop được phép, xem ARP/capture ở hai đầu và ghi hành vi route trước/sau khi VPN kết nối. Chỉ chỉnh cấu hình chính xác sau khi chứng minh nguyên nhân.

### Tình huống C — Gateway trả lời nhưng TCP vẫn timeout

**Bối cảnh:** client A và gateway 192.0.2.1 ARP/ping được, route lookup tới 203.0.113.80 chọn gateway đúng. Tuy nhiên TCP 443 timeout.

| Bằng chứng minh họa | Diễn giải |
| --- | --- |
| ARP của 192.0.2.1 REACHABLE | Máy A có mapping tới gateway trong thời gian đo |
| A gửi SYN tới 203.0.113.80:443, không nhận SYN-ACK | TCP handshake chưa hoàn tất từ góc nhìn A |
| Capture tại server B thấy SYN đến và gửi SYN-ACK | Forward path đã tới B; cần kiểm tra return path |
| Flow log firewall chiều về ghi drop vì thiếu route/state | Có dấu hiệu cụ thể về cơ chế làm mất phản hồi |

**Triệu chứng:** TCP kết nối từ A tới server timeout. **Nguyên nhân trực tiếp:** SYN-ACK bị drop trên đường về theo flow log/capture đã đối chiếu, không phải do A thiếu default route. **Nguyên nhân gốc** có thể là static route trả về bị xóa, thay đổi NAT/firewall policy hoặc bất đối xứng đường đi sau nâng cấp; phải truy lịch sử và cấu hình trước khi chốt.

**Khắc phục:** theo quy trình, sửa route/policy chính xác ở thiết bị liên quan; xác minh TCP 443, sau đó TLS và HTTP từ đúng nguồn từng bị ảnh hưởng. Một gateway ping thành công không đại diện cho toàn bộ luồng ứng dụng.

### Tình huống D — Đổi VLAN, default gateway trở nên không on-link

**Bối cảnh:** máy C chuyển sang VLAN với subnet mới 198.51.100.0/24, nhận IP 198.51.100.10/24 nhưng script vẫn dùng gateway cũ 192.0.2.1.

**Bằng chứng cần xác minh:** cấu hình IP/mask đúng VLAN mới, route tới gateway cũ không được cài hoặc bị coi không reachable, DHCP/router option trên VLAN mới là 198.51.100.1, switchport ở đúng VLAN. Nếu gateway .1 mới nằm ở interface khác, cần kiểm tra route thực và ND/ARP tương ứng.

**Kết luận:** đừng chỉ gán nhãn “sai subnet” từ dãy IP. Cần chỉ ra **next hop không có đường on-link hợp lệ** hoặc **bảng route thực chọn sai**; sau đó xác nhận template/option DHCP chưa cập nhật khi chuyển VLAN là nguyên nhân gốc, nếu có bằng chứng.

## 10. Cạm bẫy thường gặp khi đọc route và kiểm tra gateway

| Kết luận vội | Cách kiểm chứng đáng tin hơn |
| --- | --- |
| “Có default gateway nên route chắc chắn đúng.” | Kiểm tra route lookup theo IP đích, source, interface, policy và route cụ thể hơn. |
| “Ping gateway thành công, mạng không có lỗi.” | Kiểm tra forwarding qua gateway, route tiếp theo, ACL/NAT, TCP/HTTP và đường hồi đáp. |
| “Gateway không ping nên nó đã chết.” | Đọc ARP/ND, log/counters, thử luồng được phép; ICMP có thể bị hạn chế. |
| “Dấu sao ở traceroute là nơi gói bị rớt.” | Router có thể không trả probe; cần capture, counters và log của đường dữ liệu thực. |
| “Xóa hết route rồi tạo default mới sẽ hết.” | Sao lưu trạng thái, xác định route gây lỗi, nguồn tạo và cách rollback trước khi sửa. |
| “Máy ping IP được nên DNS/TLS/HTTP cũng ổn.” | Kiểm tra từng tầng và từng điểm đầu-cuối ứng dụng. |
| “Route bảng main là quyết định của mọi tiến trình.” | Kiểm tra policy rules, VRF, namespace, VPN, source address và bảng thực dùng. |
| “Vấn đề chỉ nằm ở chiều client → server.” | Đối chiếu capture và route chiều server → client; nhiều lỗi là return path. |

### Những giới hạn cần ghi trong báo cáo

- Các phép đo phải có **thời gian, nguồn, interface, đích, cổng, route table và trạng thái VPN** đi kèm.
- **ARP REACHABLE** và **ping OK** có ý nghĩa khác nhau; cả hai chưa chứng minh gateway có route cho mọi đích.
- Tình trạng route có thể thay đổi rất nhanh khi DHCP gia hạn, VPN bật/tắt, protocol động hội tụ hoặc gateway HA failover.
- Trong môi trường sử dụng ECMP hoặc policy routing, hai luồng khác nhau có thể đi đường khác nhau dù cùng IP đích; cần lưu đủ 5-tuple và điều kiện route.
- Việc thay default route trên máy truy cập từ xa có thể **làm mất phiên quản trị**; trước thay đổi cần có console/out-of-band hoặc phương án rollback và phạm vi quyền phù hợp.

## 11. Mẫu phiếu điều tra và bài tự luyện

### Mẫu ghi nhận thực tế

~~~text
Mã sự cố / thời điểm và múi giờ:
Nguồn (hostname, IPv4/IPv6, prefix, interface, VLAN/VRF/VPN):
Đích (IP hoặc hostname, giao thức/cổng, DNS result nếu có):
Triệu chứng, thời điểm bắt đầu và phạm vi ảnh hưởng:
Route table(s), policy rules và default route:
Kết quả lookup route đúng địa chỉ đích/nguồn:
Next hop/IP gateway, interface được chọn, metric:
ARP/ND neighbor state, MAC, packet capture ngắn:
Kiểm tra ICMP/TCP/TLS/HTTP với timestamp:
Traceroute và các giới hạn của phép thử:
Route/ACL/NAT/flow log tại điểm trung gian và đường về:
Giả thuyết cạnh tranh cùng bằng chứng bác bỏ:
Nguyên nhân trực tiếp đã xác nhận:
Nguyên nhân gốc / thay đổi liên quan / mức tin cậy:
Thao tác khôi phục, rollback và người phụ trách:
Đối chứng trước–sau và xác minh với người dùng:
Biện pháp chống tái diễn, cảnh báo và chủ sở hữu:
~~~

### Bài 1 — Route nào thắng?

Máy có:

~~~text
default via 192.0.2.1 dev eth0
203.0.113.0/24 via 192.0.2.254 dev eth0
203.0.113.128/25 via 192.0.2.253 dev eth0
~~~

**Hỏi:** Gói tới 203.0.113.180 chọn next hop nào? Gói tới 203.0.113.80 chọn next hop nào?

**Gợi ý đáp án:** .180 thuộc 203.0.113.128/25 nên chọn 192.0.2.253; .80 chỉ khớp 203.0.113.0/24 nên chọn 192.0.2.254. Cả hai bỏ qua default vì đã có route cụ thể hơn. Kết quả này áp dụng khi cả ba tuyến có hiệu lực trong cùng bảng/chính sách và không bị route policy khác ghi đè.

### Bài 2 — Không có default route

Máy 192.0.2.10/24 truy cập 192.0.2.20 được nhưng gửi tới 203.0.113.80 nhận “Network is unreachable”. Bảng route chỉ có 192.0.2.0/24 dev eth0.

**Gợi ý đáp án:** triệu chứng đích ngoài subnet không tới được; cơ chế trực tiếp là không có route phù hợp đến đích. Kiểm tra kế hoạch mạng xác nhận máy có cần truy cập ngoài subnet hay không, rồi truy nguyên vì sao template cấp IP hoặc DHCP/router option không tạo gateway. Sau sửa được phê duyệt, kiểm tra lookup, ARP và TCP đến đích.

### Bài 3 — Ping gateway không thành công

Máy A chọn default qua 192.0.2.1, ARP thấy MAC gateway và TCP tới một server qua gateway **vẫn thành công**, nhưng ping gateway luôn timeout. Có thể kết luận gateway không reachable không?

**Gợi ý đáp án:** không. Gateway có thể hạn chế ICMP đến chính nó, còn forwarding hoạt động. Phân biệt khả năng gửi đến địa chỉ điều khiển của gateway với chức năng chuyển tiếp. Kiểm tra policy ICMP/CPU guard và số liệu lưu lượng thực; tránh thay default route chỉ vì ping.

### Bài 4 — Đường đi tốt, đường về lỗi

Capture ở client chỉ thấy SYN lặp lại. Capture tại server thấy SYN đến và gửi SYN-ACK, nhưng router phía server không có route trả về subnet client. Hãy phân loại ba mức nguyên nhân.

**Gợi ý đáp án:** triệu chứng là TCP timeout; nguyên nhân trực tiếp là SYN-ACK không về được phía client vì thiếu route chiều về đã được xác nhận tại router; nguyên nhân gốc có thể là thay đổi cấu hình/routing distribution bỏ sót mạng nguồn. Kiểm tra lịch sử và route mong muốn trước khi khẳng định nguyên nhân gốc.

### Bài 5 — IPv6 và next hop link-local

Một máy IPv6 nhận prefix 2001:db8:10::/64 và default route via fe80::1 dev eth0. Kỹ sư kết luận gateway sai vì fe80::1 không phải địa chỉ global. Nhận xét này đúng không?

**Gợi ý đáp án:** không. Router IPv6 thường dùng địa chỉ link-local làm next hop và máy xác định link bằng interface. Cần kiểm tra RA, Neighbor Discovery, default route và kết nối IPv6 qua gateway; không đòi gateway phải có global unicast mới là hợp lệ.

## Ghi nhớ

**Default route** là phương án dự phòng khi không có route cụ thể hơn; **next hop** là thiết bị kế tiếp được chọn, còn **gateway reachable** không đồng nghĩa “mọi đích phía sau gateway hoạt động”. Quy trình đáng tin là: ghi triệu chứng → xem IP/prefix và policy → tra route cho **đúng đích và nguồn** → kiểm tra ARP/ND tới next hop → đối chiếu chuyển tiếp và đường về bằng log/capture → thử TCP/TLS/HTTP của ứng dụng → đo lại sau khắc phục. Khi kết luận, nêu rõ điều đã quan sát, cơ chế trực tiếp có bằng chứng và nguyên nhân gốc chỉ khi đã xác minh được lịch sử hoặc cấu hình gây ra nó.
