# Khoanh vùng lỗi xác thực, cấp địa chỉ và captive portal

## Mục tiêu và bối cảnh

Người dùng báo “đã kết nối Wi-Fi nhưng không vào được mạng” không cho biết lỗi nằm ở đâu. Máy có thể chỉ **nhìn thấy tên SSID**, đã **liên kết với điểm truy cập (AP)** nhưng thất bại khi bắt tay bảo mật, đã xác thực thành công song **không nhận được địa chỉ IP**, hoặc đã có IP và DNS nhưng vẫn nằm trong **mạng khách chờ captive portal**. Một trang đăng nhập hiện ra cũng chưa chứng minh thiết bị đã được cấp quyền truy cập sau đăng nhập.

Bài học thuộc chương **Kết nối Wi-Fi** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình xác định triệu chứng, phạm vi ảnh hưởng và dùng log, gói tin, phép thử IP/DNS/TCP/TLS/HTTP để tìm đúng ranh giới lỗi trước khi thay đổi cấu hình.

Học xong, bạn có thể:

- Phân biệt **tìm thấy SSID, liên kết (association), xác thực bảo mật, được cấp quyền truyền dữ liệu, cấp IP và đăng nhập captive portal**.
- Khoanh vùng các sự cố WPA2/WPA3-Personal, 802.1X/EAP với RADIUS, DHCP/VLAN và portal khách dựa trên thông điệp lỗi cụ thể.
- Thu thập bằng chứng trên Windows, Linux, AP/controller, RADIUS, DHCP và firewall mà không nhầm “Wi-Fi connected” với “Internet connected”.
- Thiết kế các phép thử đối chứng giữa hai thiết bị, tài khoản, SSID, AP, VLAN và vùng mạng; giữ thay đổi từng biến rõ ràng.
- Viết kết luận có giới hạn, phân biệt điều đã quan sát với giả thuyết cần kiểm chứng tiếp theo.

> **Nguyên tắc:** Không bắt đầu bằng việc đổi mật khẩu, tắt WPA, vô hiệu hóa kiểm tra chứng chỉ, chuyển tất cả client sang VLAN khác hay cho phép toàn bộ lưu lượng qua captive portal. Trước hết phải biết phiên kết nối dừng tại bước nào và bằng chứng đó đến từ đâu.

## 1. Chuỗi kết nối Wi-Fi: bước nào đã thành công?

Một luồng điển hình của mạng doanh nghiệp hoặc khách có thể được hình dung như sau:

~~~text
Thiết bị              AP / Controller              AAA/DHCP/Portal
   |                         |                             |
   |  Phát hiện SSID/BSSID   |                             |
   |<----------------------->|                             |
   |  802.11 authentication  |                             |
   |  và association         |                             |
   |<----------------------->|                             |
   |                         |                             |
   |  WPA2 4-way handshake   |  (Personal/PSK)             |
   |  hoặc SAE + 4-way       |  (WPA3-Personal)            |
   |  hoặc EAP/802.1X        |-------- RADIUS ----------->| (Enterprise)
   |<----------------------->|<-------- kết quả ----------|
   |                         |                             |
   |  Được mở cổng dữ liệu   |                             |
   |  DHCP Discover/Request  |---- VLAN/relay/DHCP ------->|
   |<------ Offer/ACK -------|<--------- DHCP -------------|
   |                         |                             |
   |  IP + route + DNS       |                             |
   |  HTTP probe, DNS        |------ firewall/portal ----->|
   |<----- redirect/trạng thái portal nếu đang bị giới hạn ---|
   |  Xác thực portal        |------ portal/backend ------>|
   |<----- quyền truy cập hoặc trạng thái chờ/không hợp lệ ---|
   |                         |                             |
   |  DNS → TCP/QUIC → TLS → HTTP/ứng dụng                 |
   |<------------------------------------------------------->|
~~~

Sơ đồ diễn tả **trật tự logic**, không có nghĩa mọi mạng đều dùng tất cả thành phần. Mạng WPA-Personal không nhất thiết có RADIUS; mạng doanh nghiệp không nhất thiết dùng captive portal; một AP có thể tích hợp DHCP hoặc thiết bị định tuyến. Mạng IPv6 còn có Router Advertisement (RA), SLAAC, DHCPv6 hoặc kết hợp, không chỉ luồng DHCPv4.

**Một điểm dễ nhầm:** Trong IEEE 802.11, frame *authentication* kiểu Open System có thể xuất hiện trước *association*. Đó không có nghĩa người dùng đã được xác thực bằng tài khoản doanh nghiệp. Với WPA2-Enterprise, bước 802.1X/EAP thường diễn ra **sau association** và trước khi cổng dữ liệu thông thường được cấp quyền; với WPA3-Personal, SAE tham gia xác thực và việc thiết lập khóa tiếp tục bằng bắt tay bảo mật. Tên các giai đoạn trên giao diện hệ điều hành có thể giản lược hoặc gộp nhiều bước.

### Ba câu hỏi phải trả lời theo thứ tự

1. **Thiết bị có được AP chấp nhận và hoàn tất bảo mật Wi-Fi không?** Xác định SSID, BSSID, trạng thái association, loại bảo mật và lý do disconnect.
2. **Sau khi được phép truyền dữ liệu, thiết bị có cấu hình mạng hợp lệ không?** Xác định VLAN/role, DHCP hoặc cơ chế IPv6, IP/prefix, gateway, DNS và route.
3. **Có chính sách portal/ACL nào đang giới hạn truy cập không?** Xác định client ở trạng thái chờ đăng nhập, đã đăng nhập hay bị từ chối; kiểm tra DNS, HTTP, TLS và đích ứng dụng.

Không nên nhảy ngay sang kiểm tra DNS công cộng nếu máy vẫn chưa vượt qua EAP hoặc chưa được gán IP.

## 2. Ma trận phân biệt triệu chứng

| Người dùng thấy gì? | Bằng chứng còn thiếu | Hướng điều tra ưu tiên |
| --- | --- | --- |
| Không thấy SSID | BSSID/AP hiện diện, băng tần, kênh, cấu hình SSID, vùng phủ | RF, AP phát SSID, băng tần tương thích, cấu hình AP hoặc chính sách phát sóng |
| Thấy SSID, không association | 802.11 status/reason code, radio, AP client event | AP admission, số lượng client, chính sách PMF, khả năng tương thích bảo mật, RF/roaming |
| Sai mật khẩu trên mạng Personal | Trạng thái bắt tay, loại WPA2/WPA3, cấu hình khóa | PSK/SAE, mật khẩu, security mode, chính sách thiết bị |
| Mạng Enterprise báo lỗi xác thực | EAP phase, chứng chỉ, RADIUS Access-Accept/Reject/timeout | Danh tính/EAP, PKI, RADIUS, policy, thời gian và CA tin cậy |
| Báo connected nhưng IP `169.254.x.x` hoặc không có IP phù hợp | VLAN/role thực tế, DHCP Discover–Offer–Request–ACK | DHCP, relay, trunk, scope, DAI/ACL, cổng dữ liệu sau xác thực |
| Có IP/gateway nhưng không có tên DNS hợp lệ | DHCP option DNS/IPv6 RDNSS, resolver, reply DNS | Resolver, DNS policy, portal chặn DNS, mạng khách |
| Có IP, website bị redirect đến trang chào | Trạng thái portal, redirect URL, nguồn xác thực portal | Captive portal và policy guest, timeout/session, allowlist trước đăng nhập |
| Portal không mở hoặc trắng | HTTP probe, DNS/route, reachability portal, cookie/JS | Portal, DNS, walled garden, redirect, TLS/HSTS, script, backend |
| Portal báo đăng nhập thành công nhưng vẫn bị chặn | Session ID/client ID, role/VLAN, firewall/CoA, accounting | Đồng bộ session, gateway enforcement, timeout, thay đổi MAC, chính sách tài khoản |
| Một thiết bị lỗi, nhiều thiết bị cùng AP tốt | Bản ghi client, phần mềm, cert, private MAC, radio | Máy/định danh/driver/chứng chỉ cụ thể |
| Mọi thiết bị tại một AP lỗi, AP bên cạnh tốt | AP uplink, VLAN tagging, controller event, DHCP relay | Đường AP→switch, cấu hình AP/group/site, tunnel, cổng uplink |
| Nhiều AP/site lỗi cùng một SSID Enterprise | RADIUS, PKI, policy, controller, DHCP chung | Thành phần dùng chung, release/config change, AAA hoặc backend |

**Không có một mã lỗi duy nhất cho mọi nền tảng.** Một chuỗi “authentication failed” có thể nói đến WPA key exchange, EAP policy hoặc captive portal tùy vị trí hiển thị. Hãy ghi *nguồn thông điệp*: OS Wi-Fi, controller, RADIUS hay trang web.

## 3. Khoanh vùng kết nối vô tuyến và bảo mật trước khi xem DHCP

### 3.1. Ghi SSID, BSSID và điều kiện radio

**SSID** là tên mạng người dùng chọn; **BSSID** là định danh của BSS/AP radio cụ thể đang phục vụ phiên. Nhiều AP có thể phát cùng SSID; thử cùng SSID ở vị trí khác có thể thực tế đổi BSSID, channel, RF, controller path và cả VLAN/role.

Những thông tin nên ghi:

- SSID, BSSID, băng tần/kênh, signal/RSSI, loại bảo mật và AP/site.
- Thời điểm bắt đầu lỗi và thời điểm cuối cùng còn kết nối tốt; lỗi xảy ra khi kết nối mới hay khi roaming?
- Số thiết bị bị ảnh hưởng cùng BSSID, cùng SSID hoặc cùng nhóm tài khoản.
- Sự kiện association/disassociation, deauthentication, EAP, handshake, reason/status code và log AP/controller.
- Client dùng WPA2-Personal, WPA3-Personal hay WPA2/WPA3-Enterprise; thiết bị có hỗ trợ PMF hoặc phương thức EAP đang yêu cầu không?

RSSI yếu, nhiễu, mật độ kênh cao hoặc roaming liên tục có thể làm quá trình bắt tay thất bại vì rớt frame, nhưng **một mức RSSI đơn lẻ chưa xác định nguyên nhân**. Nếu phải đo RF, ghi channel utilization, retransmission, signal/noise và số lần roaming ở thời điểm lỗi; tránh đổi kênh/tăng công suất theo suy đoán.

### 3.2. Personal: PSK và WPA3-SAE

Với WPA2-Personal, thiết bị dùng thông tin khóa chung và hoàn tất bắt tay 4 bước để xác lập khóa phiên. Với WPA3-Personal, SAE cung cấp cơ chế xác thực dựa trên mật khẩu, sau đó còn quá trình thiết lập khóa thích hợp. Kết nối có thể thất bại nếu mật khẩu sai, security mode không tương thích, PMF yêu cầu mà client không hỗ trợ hoặc lỗi phát sinh trong quá trình bắt tay.

Phép thử đối chứng nên giữ **cùng SSID, cùng AP/BSSID và cùng thời điểm** nếu có thể, thay một thiết bị hoặc một cấu hình phù hợp được phép. Một máy tốt còn máy khác lỗi không đủ kết luận “mật khẩu bị đổi” cho cả mạng. Việc cập nhật cấu hình lưu trên thiết bị hoặc firmware nên dựa vào log bắt tay và chính sách vận hành.

### 3.3. Enterprise: 802.1X/EAP/RADIUS

Trong mạng WPA2/WPA3-Enterprise, thiết bị là **supplicant**, AP/controller thường là **authenticator**, và RADIUS là **authentication server**. Tùy phương thức, các bước EAP có thể dùng chứng chỉ máy/client, chứng chỉ máy chủ, danh tính người dùng hoặc thiết bị. RADIUS có thể trả **Access-Accept**, **Access-Reject** hoặc không phản hồi trong thời gian chờ; thông tin vendor-specific có thể chỉ định VLAN/role.

| Dấu hiệu quan sát | Câu hỏi ưu tiên | Nguồn kiểm chứng |
| --- | --- | --- |
| Client từ chối chứng chỉ máy chủ xác thực | CA, SAN/tên máy chủ, thời gian hệ thống và cấu hình EAP có hợp lệ? | Log supplicant, PKI, policy EAP |
| EAP-TLS thất bại khi gửi chứng chỉ client | Chứng chỉ/khóa có tồn tại, còn hạn, đúng EKU/policy và có thể truy cập? | Certificate store, log supplicant, RADIUS/EAP server |
| RADIUS Access-Reject | Policy nào từ chối, danh tính/nhóm nào áp dụng? | Log RADIUS/NPS/AAA tương ứng với client và mốc lỗi |
| RADIUS timeout | AP/controller có tới server, có bị lọc hoặc quá tải? | Controller logs, RADIUS server, network path và thời gian |
| Access-Accept nhưng client vẫn không truyền dữ liệu | 4-way handshake, VLAN/role/dACL, AP uplink có đúng? | Client state, controller, switch trunk, DHCP |
| Chỉ tài khoản hoặc thiết bị nhóm A lỗi | Policy/role, chứng chỉ, session, thuộc tính dynamic VLAN? | AAA logs và inventory, so nhóm B hoạt động |

**Access-Accept không đồng nghĩa có Internet.** Nó thường chỉ nói RADIUS chấp nhận một lần xác thực theo policy; phiên còn cần hoàn tất bước bảo mật liên quan, có cấu hình VLAN/role và được DHCP/route/DNS phục vụ. Một số hạ tầng RADIUS dùng UDP 1812 cho authentication và UDP 1813 cho accounting, nhưng cổng/transport và kiến trúc thực tế có thể khác; không lấy một phép thử “UDP port mở” làm bằng chứng giao dịch EAP hoàn tất.

Khi xác thực dựa trên chứng chỉ, **không bỏ xác minh máy chủ RADIUS hoặc chấp nhận chứng chỉ không đáng tin chỉ để thử kết nối**. Điều đó phá điều kiện bảo mật và tạo kết quả khó dùng để chẩn đoán nguyên nhân.

## 4. Sau khi xác thực: phát hiện lỗi cấp địa chỉ và VLAN

Đối với IPv4 sử dụng DHCP, chuỗi phổ biến là:

~~~text
Client                   AP/switch/relay                    DHCP server
  | DHCPDISCOVER (broadcast) |                                  |
  |------------------------->|---------- forwarded ----------->|
  |                          |<----------- DHCPOFFER -----------|
  |<------ DHCPOFFER --------|                                  |
  | DHCPREQUEST              |                                  |
  |------------------------->|------------ REQUEST ------------>|
  |                          |<------------- DHCPACK -----------|
  |<-------- DHCPACK --------|                                  |
  |                          |                                  |
  | Cấu hình IP/prefix, gateway, DNS, lease và bảng route      |
~~~

Đây là mô hình DORA cho phiên cấp mới; việc **gia hạn lease** có thể dùng luồng khác, gồm unicast DHCPREQUEST và DHCPACK. Không kết luận “mất gói Discover” nếu đang xem một lần renew. AP có thể bridge hoặc tunnel lưu lượng tới controller, và có thể có DHCP relay ở L3 gateway.

### 4.1. Nhận biết có IP chưa đủ

Một client cần kiểm tra:

- IPv4 đã nhận có thuộc **subnet dự kiến của SSID/role/VLAN** không?
- Prefix/subnet mask, default gateway, DNS server và thời hạn lease có phù hợp?
- Nếu không có IPv4 hợp lệ, địa chỉ **`169.254.0.0/16` link-local** có thể xuất hiện khi tự gán địa chỉ; trong mạng doanh nghiệp vốn yêu cầu DHCP, đây là dấu hiệu không nhận được cấu hình mong đợi.
- Có địa chỉ IPv6 link-local `fe80::/10` là chuyện bình thường, **không** chứng minh có khả năng truy cập Internet bằng IPv6. Xem RA, prefix, default route và DNS IPv6.
- Một client có thể **đã có lease cũ** nhưng không liên lạc được với gateway do chuyển VLAN, session role không đồng bộ hoặc ARP/NDP; cần xem bảng route/neighbor và thử đúng next hop.

| Trường hợp quan sát | Giả thuyết có thể | Phép đo phân biệt |
| --- | --- | --- |
| Không thấy DHCPDISCOVER trên đường AP→VLAN dù client báo gửi | Client chưa được mở data plane, AP bridge/tunnel, VLAN, filter/capture sai điểm | Client state 802.1X, AP forwarding, capture hai đầu |
| Có Discover nhưng không có Offer tại VLAN/server | Relay hoặc DHCP server không nhận/xử lý, scope cạn, ACL/route | DHCP server log, relay config, giám sát scope, capture |
| Server có Offer nhưng client không thấy | Đường trả lời, VLAN/trunk, DHCP snooping/policy, AP tunnel | Capture server/relay/AP/client theo timestamp |
| Client thấy Offer nhưng không có ACK | Request chưa đến server, DHCPNAK, chính sách hoặc conflict | DHCP transaction ID và log theo MAC/client ID |
| Có ACK và IP nhưng sai subnet/gateway | Sai scope/relay/VLAN/dynamic role hoặc cấu hình bất thường | Đối chiếu AAA attributes, switch/AP VLAN mapping, DHCP options |
| Có IP đúng nhưng không ping gateway | ARP/NDP, VLAN path, ACL, gateway hoặc ICMP filter | Neighbor table, capture ARP/NDP, thử TCP/UDP được phép |
| Chỉ client sau roaming mất mạng | VLAN/anchor thay đổi, renew/ARP, tunnel handoff, client state | BSSID timeline, controller roam, DHCP và route trước/sau |

**Mất phản hồi ICMP không tự xác định gateway hỏng.** Gateway có thể chặn ping, trong khi các phiên TCP/UDP qua nó vẫn tốt; cần kiểm tra neighbor, route và ứng dụng đúng giao thức.

### 4.2. Dynamic VLAN và role sau khi RADIUS thành công

Trong nhiều hệ thống Enterprise, policy RADIUS hoặc controller có thể gán **dynamic VLAN**, **downloadable ACL (dACL)** hoặc role. Cùng một SSID có thể đưa người dùng vào các phân đoạn khác nhau.

Ví dụ: RADIUS chấp nhận hai máy, nhưng máy A vào VLAN 120 có DHCP scope còn chỗ, máy B vào VLAN 121 chưa được trunk tới gateway. Khi đó cả hai được báo “authenticated”, nhưng B không nhận IP. Phải so **VLAN/role thực tế của từng client**, cổng switch/trunk, relay và log DHCP; kiểm tra mật khẩu sẽ không phân biệt được tình huống này.

### 4.3. DHCP snooping, bảo vệ ARP và việc hiểu đúng capture

Hạ tầng có thể chặn Offer/ACK từ DHCP server không được tin cậy hoặc giới hạn DHCP theo cổng. ARP Inspection có thể chặn ARP của thiết bị IP tĩnh nếu binding không phù hợp. Những cơ chế này cần được đối chiếu với log switch/controller, không vô hiệu hóa đại trà để xử lý lỗi.

Trong môi trường Wi-Fi, máy trạm thường chỉ thấy gói dữ liệu sau khi đã giải mã thành công, còn việc bắt frame quản lý/EAPOL trên sóng có thể cần thiết bị/cấu hình capture ở monitor mode và quyền truy cập phù hợp. **Không thấy gói trong capture tại một vị trí** không chứng minh nó không đi qua vị trí khác; so nhiều điểm thu và timestamp.

## 5. Captive portal: một lớp cấp quyền sau khi đã vào Wi-Fi

**Captive portal** là cơ chế yêu cầu người dùng chấp nhận điều khoản, đăng nhập hoặc hoàn tất bước cho phép truy cập trước khi mạng mở quyền thông thường. Portal có thể xuất hiện trên mạng khách dùng SSID mở, WPA-Personal hoặc mô hình có xác thực Wi-Fi riêng. Vì vậy **mật khẩu Wi-Fi đúng và DHCP thành công** vẫn có thể chỉ dẫn tới **vùng truy cập hạn chế** (*walled garden*).

Một luồng điển hình:

~~~text
Máy khách đã association/authenticated và có IP
       |
       +--> DNS truy vấn tên portal và tên đích
       |
       +--> HTTP tới endpoint thử được phép
       |       |
       |       +--> gateway trả redirect hoặc nội dung báo cần login
       |
       +--> Trình duyệt / Captive Network Assistant mở portal
       |
       +--> Người dùng hoàn tất bước login/điều khoản
       |
       +--> Portal/backend thông báo gateway/controller cập nhật session
       |
       +--> DNS + TCP/TLS/HTTP tới dịch vụ thật theo policy được phép
~~~

Các hệ điều hành thường dùng **connectivity probe** để phát hiện portal. Cách phát hiện, hostname và cơ chế captive portal API thay đổi theo hệ điều hành và chính sách doanh nghiệp, nên đừng giả định client nào cũng tự bật cửa sổ đăng nhập. Một số mạng công bố thông tin captive portal bằng DHCP/RA option; điều này không thay thế việc đo trạng thái session thực.

### 5.1. Không cưỡng ép HTTPS để hiện trang portal

Với HTTPS, một gateway không thể thay nội dung HTTP hợp lệ của website đích mà vẫn giữ kiểm tra TLS của trình duyệt nếu không có cấu hình/tin cậy thích hợp. Việc chặn hoặc redirect HTTPS có thể gây lỗi chứng chỉ, HSTS hoặc timeout, đặc biệt khi người dùng mở website HTTPS trước khi portal được xác thực.

Để điều tra:

1. Xác nhận client có IP, gateway, DNS và route trước.
2. Dùng **HTTP endpoint kiểm tra không nhạy cảm, được tổ chức phê duyệt**, biết rõ trạng thái HTTP mong đợi khi đã có Internet, để quan sát redirect hoặc nội dung portal.
3. Ghi response code, header `Location`, URL cuối cùng, nguồn DNS và thông điệp trên portal, không nhập dữ liệu tài khoản thật vào website không xác minh được.
4. Xác minh hostname portal, TLS certificate hợp lệ khi portal dùng HTTPS, rồi kiểm tra API/backend xác thực và policy session.
5. Sau đăng nhập, lặp phép thử ở một endpoint HTTP/HTTPS hợp lệ và đúng ứng dụng người dùng cần truy cập.

**Không tắt kiểm tra TLS, bỏ qua cảnh báo chứng chỉ hoặc thêm CA lạ chỉ để portal hoạt động.** Nếu URL portal hoặc chứng chỉ không đáng tin, điều tra nguồn redirect, DNS, proxy và cấu hình hạ tầng.

### 5.2. Những tình huống phổ biến sau khi mở portal

| Dấu hiệu | Câu hỏi cần trả lời |
| --- | --- |
| DNS không phân giải được cả hostname portal | DNS resolver có được phép trong walled garden và trả IP đúng? |
| HTTP probe bị timeout thay vì redirect | ACL chặn, gateway không xử lý, URL probe không tương thích hay chưa có route? |
| Portal mở nhưng ảnh/script không tải | Các hostname CDN/API phụ có nằm trong allowlist trước đăng nhập? |
| Portal redirect loop | Cookie/session, client identifier, thời gian, HTTP method, proxy, chính sách và callback có đồng bộ? |
| Login thành công, vẫn captive | Portal backend có gửi kết quả tới gateway/controller? Session/role/CoA có được áp dụng? |
| Đổi sang MAC ngẫu nhiên, portal yêu cầu login lại | Hạ tầng có gắn session với MAC hoặc định danh client cũ? |
| Một số app lỗi, trình duyệt được | App dùng TLS pinning, DNS riêng, QUIC, VPN hoặc không hỗ trợ tương tác với portal? |
| Portal tự biến mất sau vài phút | Session TTL, idle timeout, roaming, gateway failover hoặc đồng bộ session? |

Một trạng thái “đã đăng nhập” trên trang web có thể khác trạng thái enforcement ở gateway. Cần xem **cùng session/client** ở controller, captive portal service, firewall/NAT và AAA. Với mạng dùng RADIUS Change of Authorization (CoA), kiểm tra log request và kết quả áp dụng chính sách, nhưng không mặc định mọi kiến trúc portal đều sử dụng CoA.

## 6. Công cụ trên Windows: dựng timeline một lần kết nối

Chạy các lệnh đọc thông tin trên máy Windows bị lỗi. Thay tên interface bằng giá trị thực tế; các hostname minh họa `app.example.com` và IP thuộc dải tài liệu không phải máy chủ chẩn đoán thật.

~~~powershell
# Xác định SSID, BSSID, radio/channel, trạng thái association và bảo mật
netsh wlan show interfaces

# Các profile Wi-Fi được lưu (không hiển thị khóa bí mật)
netsh wlan show profiles

# Xem adapter Wi-Fi và trạng thái
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription

# IP, gateway, DNS, DHCP đã nhận
Get-NetIPConfiguration
ipconfig /all

# Xác định tuyến tới gateway hoặc IP đích khi có địa chỉ cụ thể
route print -4
route print -6

# Xem neighbor của interface phù hợp khi nghi ngờ kết nối LAN
Get-NetNeighbor -AddressFamily IPv4

# Xem log kết nối Wi-Fi trong Windows (nếu nguồn log tồn tại)
Get-WinEvent -LogName 'Microsoft-Windows-WLAN-AutoConfig/Operational' -MaxEvents 50 |
    Select-Object TimeCreated, Id, LevelDisplayName, Message
~~~

**Cách đọc theo tầng:**

- `netsh wlan show interfaces` cho biết trạng thái kết nối tới AP, SSID/BSSID và chất lượng tín hiệu nhưng chưa xác nhận DHCP hay captive portal.
- `ipconfig /all` cho biết IP/gateway/DNS/DHCP mà hệ điều hành đang sử dụng. Đối chiếu subnet với VLAN/role dự kiến.
- Nếu OS ghi rõ lỗi bảo mật trước khi có data session, tập trung log Wi-Fi/EAP/controller; đừng suy diễn chỉ từ việc không có IP.
- Nếu có IP và route hợp lệ, kiểm tra DNS, next hop và HTTP probe được phép, đồng thời đối chiếu session portal.

Có thể kiểm tra lớp dịch vụ sau khi IP đã hợp lệ:

~~~powershell
# Kiểm tra DNS bằng resolver hiện hành theo cách Resolve-DnsName nhìn thấy
Resolve-DnsName app.example.com

# Kiểm tra TCP 443, không chứng minh TLS hoặc HTTP
Test-NetConnection app.example.com -Port 443 -InformationLevel Detailed

# Kiểm tra URL HTTPS hợp lệ được phép dùng trong môi trường
curl.exe -sS -o NUL -w 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' --connect-timeout 4 --max-time 15 https://app.example.com/health
~~~

Đường dẫn `/health` chỉ dùng khi dịch vụ thực sự cung cấp và cho phép truy cập. `http=000` nghĩa là chưa nhận được mã HTTP hợp lệ; phải đọc **stderr và mã thoát** để phân biệt DNS/TCP/TLS/timeout. Mã HTTP 302 có thể là redirect hợp lệ hoặc portal, tùy **đích Location** và phép thử mong đợi.

Lưu ý một số máy Windows dùng **network detection riêng** và trình duyệt có thể dùng DoH/proxy. `Resolve-DnsName` thành công không tự chứng minh trình duyệt đang dùng đúng resolver hoặc cùng đường mạng.

## 7. Công cụ trên Linux: phân biệt supplicant, DHCP và portal

Các ví dụ sau giả định máy Linux dùng NetworkManager, interface Wi-Fi là `wlan0` và systemd journal. Tên dịch vụ, interface, command có thể khác theo bản phân phối hoặc thiết bị.

~~~bash
# Xác định kết nối và SSID/BSSID, signal và loại bảo mật
nmcli device status
nmcli -f IN-USE,SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY device wifi list ifname wlan0
iw dev wlan0 link

# Cấu hình địa chỉ, gateway và resolver do NetworkManager đang biết
nmcli -f GENERAL,IP4,IP6 device show wlan0
ip -br addr show dev wlan0
ip -4 route
ip -6 route

# Nếu hệ điều hành dùng systemd-resolved
resolvectl status
resolvectl query app.example.com

# Thông điệp của NetworkManager trong khoảng sự cố
journalctl -u NetworkManager --since '2026-12-08 09:00:00'
~~~

Nếu dùng `wpa_supplicant`, `iwd` hoặc trình quản lý khác, cần đọc log của dịch vụ **thực sự điều khiển Wi-Fi**, không mặc định `NetworkManager` hiện diện. Ghi lại thời điểm và múi giờ. Thao tác đọc log có thể cần quyền phù hợp.

### Quan sát DHCP bằng capture ở đúng interface

~~~bash
# Khi được cho phép và cần theo dõi DHCPv4 trong một khoảng ngắn
sudo tcpdump -ni wlan0 -tttt -c 80 'udp port 67 or udp port 68'

# Quan sát ARP khi đã có IPv4 và cần kiểm tra gateway/next hop
sudo tcpdump -eni wlan0 -tttt -c 60 'arp'
~~~

Nếu client chưa vượt qua xác thực Wi-Fi, lưu lượng DHCP có thể **chưa được phép đi qua**; đó là bằng chứng cần kiểm tra lại state của supplicant/AP, không mặc nhiên là DHCP server hỏng. Một số hệ thống chỉ hiển thị gói sau khi driver giải mã dữ liệu và không phơi bày toàn bộ frame EAPOL/management cho tcpdump thông thường. Để bắt giao thức trên sóng cần thiết bị/điểm giám sát được cấp phép; tránh các thao tác phát frame deauth hoặc giả mạo AP.

### Kiểm tra HTTP redirect của captive portal

Chỉ dùng một endpoint HTTP thử nghiệm **do tổ chức kiểm soát/cho phép** và không mang dữ liệu nhạy cảm:

~~~bash
# URL bên dưới là tên minh họa, không mặc định dịch vụ có thật.
# Trong lab hãy thay bằng endpoint HTTP được phê duyệt
# và biết trước expected status, chẳng hạn HTTP 204.
curl -sS -D - -o /dev/null --connect-timeout 4 --max-time 12 \
  http://probe.example.com/generate_204
~~~

Đọc HTTP status và `Location` (nếu có) để phân biệt response được kỳ vọng với chuyển hướng portal. URL ví dụ không phải endpoint được bảo đảm hoạt động. **Không dùng `-L` ngay trong phép thử đầu tiên** nếu mục tiêu là xem bước redirect đầu tiên; nếu theo redirect ở phép thử sau, ghi đầy đủ hostname, scheme và chứng chỉ mà client đã đi qua.

## 8. Phép thử đối chứng: đổi một biến, đọc cùng mốc lỗi

Để phân biệt phạm vi:

| Phép thử | Giữ nguyên | Đổi một biến | Kết quả gợi ý |
| --- | --- | --- | --- |
| Máy A và B cùng SSID/BSSID, cùng VLAN, B vào được | AP, SSID, địa điểm, thời điểm, loại ứng dụng | Thiết bị | Nếu chỉ A lỗi, tập trung profile, NIC/driver, cert hoặc định danh A |
| Tài khoản X và Y trên cùng thiết bị Enterprise | Thiết bị, SSID, AP, thời điểm | Tài khoản | Nếu X lỗi, Y tốt: tập trung danh tính/policy nhưng nhớ kiểm tra session/cert |
| Cùng thiết bị chuyển từ AP1 sang AP2 cùng SSID | Thiết bị, profile, thao tác | BSSID/đường AP | Nếu chỉ AP1 lỗi, kiểm tra AP/controller uplink, VLAN, RF, DHCP tại AP1 |
| Cùng thiết bị trên SSID doanh nghiệp và guest | Thiết bị, radio, địa điểm | SSID và chính sách đi kèm | Phép thử định hướng; đã đổi cả auth/VLAN/policy, cần đọc từng yếu tố trước kết luận |
| Máy đã xác thực nhưng VLAN 120 có DHCP, VLAN 121 không | Thiết bị, SSID, loại auth | VLAN/role sau AAA | Kiểm tra tagging, relay, scope, ACL của VLAN 121 |
| Cùng client trước và sau captive login | AP, địa chỉ/thiết bị, URL test | Trạng thái portal | Nếu sau login vẫn bị captive, kiểm tra session propagation và enforcement |

**Giới hạn quan trọng:** “Cùng SSID” không đảm bảo cùng VLAN, controller, subnet hoặc bộ policy. Khi dùng nhiều AP, cần biết điểm đo thực tế đang bám BSSID nào. Khi chuyển sang mạng di động làm website hoạt động, nhiều biến cùng đổi như DNS, route, IP nguồn, WAF/CDN và proxy; đó là phép thử hữu ích để xác định phạm vi, chưa chỉ thẳng nguyên nhân.

### Thu thập bằng chứng đúng chuỗi thời gian

Một timeline mẫu:

~~~text
09:02:11  Client thấy SSID Guest-A, BSSID 02:00:00:00:AA:01
09:02:13  Association thành công, WPA handshake thành công
09:02:14  Client đã vào role "guest-preauth", VLAN 230
09:02:15  DHCPDISCOVER từ client ID X (vùng giám sát AP)
09:02:16  DHCPOFFER / DHCPACK cho 192.0.2.61/24, GW .1, DNS .53
09:02:18  HTTP probe nhận 302 tới portal.example.com
09:02:29  Portal ghi login success cho session X
09:02:30  Gateway vẫn hiển thị role "guest-preauth"
09:02:35  HTTP probe vẫn 302 tới portal
~~~

Đây là **dữ liệu giả định**. Với chuỗi này, **không có bằng chứng lỗi WPA hay DHCP**: chúng đã hoàn tất trong lần thử. Điểm bất thường rõ nhất là **đăng nhập portal và trạng thái enforcement không đồng bộ**. Cần đối chiếu session ID, client identifier/MAC, VLAN/role, controller/gateway và log CoA/callback phù hợp, thay vì đổi DNS hoặc yêu cầu người dùng nhập lại mật khẩu Wi-Fi.

## 9. Bốn tình huống thực hành có lời giải

### Tình huống A — Một nhóm người dùng Enterprise không xác thực được

**Bối cảnh giả định:** Cùng SSID `Corp-Secure`, các máy dùng EAP-TLS được cấu hình bởi tổ chức; hai thiết bị mới không kết nối được, thiết bị cũ vẫn vào mạng.

| Quan sát | Kết quả |
| --- | --- |
| SSID/BSSID và sóng | Hai máy mới đều thấy AP, signal tốt; association xảy ra |
| Supplicant log | EAP-TLS thất bại trước khi client được cấp data session |
| RADIUS log | Policy không chấp nhận chứng chỉ client do thuộc tính/chuỗi chứng chỉ chưa hợp lệ |
| DHCP log | Không có phiên DHCP từ hai thiết bị trong cửa sổ lỗi |
| Máy cũ cùng AP | EAP thành công, được gán VLAN dự kiến và nhận IP |

**Nhận định:** Trọng tâm là **chứng chỉ/PKI hoặc chính sách EAP-TLS dành cho nhóm máy mới**. Việc không có DHCP là hệ quả hợp lý của việc chưa được phép truyền dữ liệu, không phải bằng chứng DHCP server hỏng. Kiểm tra profile EAP, certificate chain, EKU, thời gian máy, enrollment và RADIUS policy; không vô hiệu hóa kiểm tra chứng chỉ để “chạy được”.

### Tình huống B — Xác thực thành công nhưng không nhận IPv4 ở một AP

**Bối cảnh giả định:** Người dùng tại tầng 3 kết nối `Corp-Secure`, controller ghi Access-Accept, client được gán VLAN 120 nhưng chỉ có địa chỉ link-local IPv4. Tầng 2 với cùng SSID/tài khoản hoạt động tốt.

**Bằng chứng bổ sung:** AP tầng 3 có uplink trunk thiếu VLAN 120; capture tại AP cho thấy DHCPDISCOVER nhưng relay tại gateway VLAN 120 không thấy. DHCP server có scope và không cạn địa chỉ.

**Nhận định:** Lỗi nằm trên **đường dữ liệu/VLAN từ AP tầng 3 tới gateway/relay**, không phải mật khẩu hoặc RADIUS. Xác nhận mapping, trunk allowed VLAN, tunnel/controller path và log switch; phối hợp thay đổi cấu hình theo quy trình. Sau sửa phải đo DORA/lease, gateway, DNS và truy cập ứng dụng cùng endpoint.

### Tình huống C — Portal hiện ra nhưng đăng nhập xong vẫn bị redirect

**Bối cảnh giả định:** Khách vào `Guest`, nhận IPv4 và DNS hợp lệ, truy cập HTTP test được redirect portal. Portal ghi login success, nhưng truy cập HTTP test lại tiếp tục redirect; một máy khác cùng AP/SSID đăng nhập xong hoạt động.

**Bằng chứng bổ sung:** Session portal gắn với MAC cũ; thiết bị đang dùng private/randomized MAC đã thay đổi sau khi kết nối lại. Gateway vẫn để client hiện tại ở role preauth.

**Nhận định:** Nghi vấn **session binding/định danh client và đồng bộ quyền giữa portal với gateway**. Kiểm tra timestamp, client ID, MAC/BSSID, accounting/CoA và role được áp dụng. Không bỏ kiểm tra captive portal toàn mạng hoặc tắt random MAC của mọi thiết bị nếu chưa xác minh chính sách và tác động; đưa ra giải pháp theo cơ chế nhận diện client của hệ thống.

### Tình huống D — Wi-Fi connected, DNS tốt, HTTPS vẫn lỗi

**Bối cảnh giả định:** Thiết bị đã association và WPA thành công, có IPv4/gateway, resolve `app.example.com` đúng; `curl` tới dịch vụ báo TLS certificate name mismatch. Máy khác cùng VLAN nhận phản hồi HTTPS hợp lệ.

**Nhận định:** Chưa có bằng chứng lỗi xác thực Wi-Fi hoặc DHCP trong phép thử này. Kiểm tra **URL/SNI, proxy/inspection, captive state và chứng chỉ tại endpoint đang kết nối**; đối chiếu IP thực, hostname trong URL và chuỗi CA. Nếu máy chưa hoàn tất portal, một cơ chế chặn HTTPS không đúng cách có thể gây lỗi TLS; tuyệt đối không dùng `--insecure` rồi coi ứng dụng đã tốt.

## 10. Sơ đồ chẩn đoán ngắn theo tầng

~~~text
Người dùng không truy cập được khi dùng Wi-Fi
   |
   +-- Không thấy SSID / không association?
   |      -> RF, BSSID/AP, kênh, bảo mật hỗ trợ, AP admission
   |
   +-- Association được, bảo mật thất bại?
   |      -> WPA/SAE/PMF hoặc 802.1X/EAP/RADIUS/certificate
   |
   +-- Đã xác thực nhưng không có IP/route đúng?
   |      -> data role/VLAN -> DHCP/relay/scope/ACL;
   |         nếu IPv6, xem RA/SLAAC/DHCPv6
   |
   +-- Có IP + gateway, DNS không đạt?
   |      -> resolver, DHCP DNS option, policy, VPN/proxy
   |
   +-- DNS đạt nhưng HTTP probe báo captive?
   |      -> portal/walled garden/session/gateway enforcement
   |
   +-- Portal đã thông qua nhưng ứng dụng vẫn lỗi?
          -> TCP/QUIC, TLS/SNI, HTTP status, API, WAF,
             routing/NAT và log ứng dụng
~~~

Sơ đồ không yêu cầu chạy mọi lệnh. Nếu đã có log EAP failure rõ ràng, bắt đầu ở RADIUS/supplicant; nếu có IP/TCP/TLS và server trả HTTP 503 ở đúng request, chuyển ngay sang dịch vụ và proxy. Luôn kiểm chứng **đúng thao tác người dùng đang gặp lỗi**.

## 11. Ghi chứng cứ và bàn giao sự cố

~~~text
Thời gian, múi giờ và phạm vi ảnh hưởng: ...
Thiết bị/hệ điều hành, phiên bản driver (nếu liên quan): ...
SSID / BSSID / AP / vị trí / radio band & channel: ...
Chế độ bảo mật: Personal/SAE hoặc Enterprise/EAP: ...
Trạng thái association / reason-status code / roaming: ...
Kết quả EAP/4-way handshake (nếu có) và mốc thời gian: ...
RADIUS transaction/policy/result (ẩn danh tính nhạy cảm): ...
Client role/dynamic VLAN theo controller: ...
DHCP: Discover/Offer/Request/ACK hoặc renew, transaction ID: ...
IP/prefix/gateway/DNS/IPv6 RA/route thực tế: ...
ARP/NDP tới next hop, kết quả DNS: ...
Trạng thái captive portal: preauth/authenticated/expired/unknown
HTTP probe: expected status, thực tế, Location nếu redirect: ...
TCP/TLS/HTTP của ứng dụng cần kiểm tra: ...
Điểm tốt đối chứng: ...
Quan sát đã xác nhận: ...
Giả thuyết và các khả năng còn mở: ...
Phép thử phân biệt tiếp theo, đội phụ trách: ...
~~~

Không đính kèm mật khẩu Wi-Fi, PSK, private key, token, cookie, mã OTP, thông tin tài khoản hoặc payload chứa dữ liệu cá nhân vào ticket. MAC, địa chỉ IP và RADIUS identity cũng có thể là thông tin nhận dạng; chia sẻ theo phạm vi cần thiết và chính sách bảo vệ dữ liệu. Nếu xem packet capture hoặc log chứa thông tin nhạy cảm, chọn điểm đo được phép, giới hạn thời gian, lọc dữ liệu và kiểm soát quyền truy cập.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Người dùng đã thấy SSID và trạng thái `Connected` nhưng có IPv4 `169.254.14.8`, trong khi mạng yêu cầu DHCP. Có được kết luận mạng đã hoạt động không?

**Đáp án:** Chưa. Cần kiểm tra association/bảo mật đã hoàn tất, VLAN/role và DHCP Discover–Offer–Request–ACK. IPv4 link-local cho thấy không có cấu hình IPv4 mong đợi tại thời điểm đo, nhưng không chỉ rõ nguyên nhân là DHCP server.

**Câu 2.** RADIUS ghi Access-Accept nhưng client không có IP. Điều nào đã được xác nhận, và điều nào chưa?

**Đáp án:** AAA đã chấp nhận lần xác thực theo policy; chưa xác nhận bắt tay bảo mật hoàn tất, data session được mở, dynamic VLAN đúng hoặc DHCP hoạt động. Đọc controller client state, VLAN/role và log DHCP.

**Câu 3.** Máy khách vào Guest và trang web HTTPS cảnh báo chứng chỉ trước khi hiện portal. Có nên tắt xác minh TLS?

**Đáp án:** Không. Kiểm tra IP/DNS và truy cập HTTP probe được cho phép để quan sát captive portal; xác minh URL và chứng chỉ portal. HTTPS/HSTS không thể bị thay nội dung tùy ý mà vẫn đảm bảo TLS hợp lệ.

**Câu 4.** Hai máy cùng SSID nhưng một máy ở VLAN 120, máy kia ở VLAN 121. Có thể coi đây là phép so sánh cùng mạng?

**Đáp án:** Không. Cùng SSID có thể có dynamic VLAN/role khác nhau. Phải ghi VLAN, AP, gateway, DHCP scope và policy của từng máy khi so kết quả.

**Câu 5.** RADIUS timeout xuất hiện đồng thời trên nhiều AP, một số client báo sai mật khẩu. Bước nào hữu ích nhất?

**Đáp án:** Kiểm tra controller–RADIUS reachability, trạng thái dịch vụ và log request/timeout theo thời gian; không mặc định người dùng nhập sai mật khẩu khi AAA server không phản hồi.

**Câu 6.** Portal ghi login success nhưng gateway vẫn `preauth` và client tiếp tục nhận redirect. Đội xử lý nên đo gì?

**Đáp án:** So session/client identifier, MAC, role/VLAN, thời gian, log portal callback/CoA và trạng thái enforcement; xác minh liệu kết quả login đã tới và được áp dụng tại gateway.

**Câu 7.** DNS và TCP 443 từ máy khách đều hoạt động nhưng ứng dụng trả HTTP 503. Điều này nói gì về Wi-Fi?

**Đáp án:** Ít nhất đường Wi-Fi/IP/DNS và kết nối TCP của phép thử đã hoạt động tới điểm nhận yêu cầu. Không nên quy 503 cho xác thực Wi-Fi hoặc DHCP nếu không có bằng chứng bổ sung; chuyển kiểm tra proxy/backend và request ID, đồng thời ghi rõ độ rộng phạm vi.

**Bài thực hành kết thúc:** Trên một SSID thử nghiệm được cho phép, thu một phiên kết nối bị lỗi và một phiên thành công. Với mỗi phiên, lập timeline **SSID/BSSID → association → WPA/EAP → VLAN/role → IPv4/IPv6 → DNS → portal → TCP/TLS/HTTP**. Chọn điểm đầu tiên mà hai timeline khác nhau, nêu hai giả thuyết cạnh tranh và đề xuất một phép thử phân biệt không làm gián đoạn mạng sản xuất. Bản kết luận phải chỉ rõ **điều đã xác minh, điều chưa xác minh và nguồn log hoặc gói tin hỗ trợ**.
