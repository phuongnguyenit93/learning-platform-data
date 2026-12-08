# Phân biệt đã kết nối điểm truy cập với đã có kết nối IP

Trong **NETWORK_TROUBLESHOOTING**, câu “máy đã kết nối Wi-Fi nhưng không vào mạng được” chưa đủ để xác định nguyên nhân. Biểu tượng Wi-Fi có thể cho biết máy đã liên kết với một điểm truy cập (Access Point, **AP**) ở tầng vô tuyến, trong khi máy chưa có địa chỉ IP hợp lệ, thiếu default gateway, không nhận DNS, bị chặn bởi chính sách xác thực hoặc không truy cập được dịch vụ đích. Bài thuộc chương **Kết nối Wi-Fi** hướng dẫn tách từng trạng thái bằng dữ kiện từ client, AP/controller, DHCP, gateway và ứng dụng.

Mục tiêu là **khoanh vùng bằng phép đo**, từ triệu chứng và phạm vi ảnh hưởng đến kiểm tra Wi-Fi, DHCP, IPv4/IPv6, định tuyến, DNS, TCP, TLS và HTTP. Cần giữ nguyên trạng thái lỗi đủ lâu để thu thập log; không vội tắt/bật Wi-Fi, quên SSID, đổi DNS hoặc khởi động lại AP theo phỏng đoán.

> **Quy ước ví dụ:** SSID `Office-Staff`, tên miền `api.demo.example`, địa chỉ `192.0.2.10` và `198.51.100.20` chỉ phục vụ tài liệu. Dải `192.0.2.0/24` và `198.51.100.0/24` dành cho ví dụ, không phải endpoint đang hoạt động. Các địa chỉ `10.24.8.0/24` là mô hình mạng riêng giả định; hãy thay bằng địa chỉ thật trong môi trường được phép kiểm tra.

## 1. Kết quả cần đạt

Sau khi học xong, bạn có thể:

1. Giải thích riêng biệt các trạng thái **nhìn thấy SSID**, **association với BSSID**, **xác thực/cài khóa bảo mật**, **có cấu hình IP**, **có đường đến gateway** và **truy cập được ứng dụng**.
2. Kiểm tra trên client xem kết nối Wi-Fi đang dùng AP/BSSID nào, trạng thái tín hiệu, IPv4/IPv6, subnet/prefix, default route, DNS server và IP nguồn dự kiến.
3. Nhận diện dấu hiệu máy chưa lấy được DHCP lease, máy có địa chỉ link-local, cấu hình sai VLAN/subnet, lỗi DNS hoặc captive portal.
4. Phân biệt lỗi riêng một máy, cả một SSID, một AP, một khu vực, một VLAN hay nhiều mạng bằng các điểm đo đối chứng.
5. Đối chiếu log Wi-Fi, RADIUS/802.1X, DHCP, gateway, DNS và gói tin theo timestamp để đưa ra kết luận có giới hạn.

## 2. Vì sao Wi-Fi báo “Connected” vẫn có thể không có mạng?

Wi-Fi và IP thuộc những bước khác nhau. Máy có thể **phát hiện SSID** khi nhìn thấy beacon/probe response của AP. Sau đó máy chọn một **BSSID** (định danh radio/AP cụ thể), thực hiện thủ tục association và các bước bảo mật phù hợp. Tiếp theo, máy cần cấu hình IP và tuyến phù hợp; cuối cùng ứng dụng cần phân giải tên và kết nối dịch vụ.

```mermaid
flowchart TD
    A[Nhìn thấy SSID / chọn BSSID] --> B[802.11 authentication và association]
    B --> C[Bảo mật và được cấp quyền truy cập dữ liệu]
    C --> D[IPv4: DHCP hoặc static; IPv6: RA/SLAAC/DHCPv6]
    D --> E[Kiểm tra subnet, default route, DNS]
    E --> F[Thử gateway và đích IP phù hợp]
    F --> G[Thử DNS, TCP/QUIC, TLS, HTTP]
    G --> H[Ứng dụng sử dụng dịch vụ thành công]
```

Sơ đồ trên là **quy trình quan sát**, không phải một chuỗi cứng cho mọi môi trường. Máy có thể dùng IPv6 mà không có IPv4, cấu hình IP tĩnh mà không chạy DHCP, dùng DNS từ VPN, hoặc tái sử dụng kết nối đang tồn tại. Với mạng doanh nghiệp dùng WPA2/WPA3-Enterprise, xác thực 802.1X/EAP và cấp quyền cổng có thể quyết định client được đưa vào VLAN hoặc chính sách nào. Chỉ báo `Connected` trên hệ điều hành thường gộp vài trạng thái và khác nhau theo phiên bản/driver, vì vậy luôn kiểm tra dữ kiện cụ thể.

### 2.1. Bốn câu hỏi không được đánh đồng

| Câu hỏi | Bằng chứng phù hợp | Chưa chứng minh điều gì? |
| --- | --- | --- |
| **Có liên kết với AP không?** | SSID, BSSID, interface state `connected/associated`, tần số, tín hiệu và log association | Chưa biết DHCP, route, DNS hoặc Internet có chạy |
| **Đã được cho phép trao đổi dữ liệu chưa?** | 802.1X/EAP thành công nếu áp dụng, cài khóa WPA hoàn tất, AP/controller báo client authorized | Chưa chắc DHCP/VLAN, gateway và ứng dụng đúng |
| **Máy có cấu hình IP dùng được không?** | IP/prefix, lease hoặc RA, gateway, DNS và route được xác thực | Chưa chắc gateway đi được hoặc dịch vụ đích phản hồi |
| **Có truy cập dịch vụ đích không?** | Thử đúng URL/port/protocol và nhận phản hồi dự kiến; log server/gateway | Không chứng minh mọi địa chỉ và mọi ứng dụng đều khỏe |

SSID là **tên mạng** và có thể được phát bởi nhiều AP. BSSID thường là MAC định danh một BSS cụ thể. Khi roaming, client có thể giữ SSID nhưng chuyển BSSID; việc đổi AP có thể làm thay đổi chất lượng liên kết, đường VLAN, chính sách và trải nghiệm ứng dụng.

### 2.2. Các trạng thái cần tách ở lớp Wi-Fi

- **Scan/discovery:** client nhìn thấy SSID, chưa liên kết. “Có vạch Wi-Fi” hoặc thấy tên mạng trong danh sách không xác nhận đã vào mạng.
- **802.11 authentication/association:** máy tham gia BSS; trong một số chế độ bảo mật, quá trình xác thực thực tế vẫn tiếp diễn sau association.
- **WPA2/WPA3 bảo mật:** quá trình thiết lập khóa và/hoặc xác thực doanh nghiệp phải thành công để trao đổi dữ liệu bình thường. Với WPA2-Enterprise, EAP qua 802.1X thường liên quan RADIUS; với WPA3-SAE có trao đổi bảo mật khác với WPA2-PSK. Không áp một thứ tự bắt tay đơn giản cho mọi phương thức.
- **Port/client authorized:** AP/controller có thể cho phép dữ liệu, gán VLAN/role/ACL. Hai người dùng kết nối cùng SSID có thể nhận chính sách khác nhau.
- **IP configuration:** hệ điều hành có thể đã kết nối với AP nhưng đang chờ DHCP/RA hoặc đã nhận cấu hình không dùng được.

## 3. Địa chỉ IP “có” chưa chắc “đúng”

Khi đọc `ipconfig` hoặc `ip addr`, hãy hỏi địa chỉ đó **thuộc loại nào, lấy từ đâu và có route phù hợp không**.

| Quan sát | Ý nghĩa có thể có | Bước tiếp theo |
| --- | --- | --- |
| Không thấy IPv4 trên giao diện Wi-Fi | Chưa nhận/cấu hình IPv4, IPv4 bị vô hiệu hoặc chưa có lease | Xem DHCP và cấu hình giao diện; kiểm tra IPv6 riêng |
| IPv4 `169.254.x.x/16` | Địa chỉ IPv4 link-local do máy tự chọn khi không có địa chỉ phù hợp; trên nhiều hệ thống là dấu hiệu DHCP chưa cấp được | Đối chiếu lease, DHCP Discover/Offer, VLAN và DHCP relay; link-local vẫn có thể giao tiếp cục bộ |
| IPv4 `10.24.8.37/24` | Có IPv4 riêng giả định; chưa đủ biết đúng subnet hay không | So scope, gateway, lease server, IP conflict, route |
| IPv4 đúng nhưng không có default route | Có thể liên lạc trong subnet nhưng thiếu đường tới mạng ngoài subnet | Xem DHCP option router, static route và policy |
| Có IPv6 `fe80::/10` | Có IPv6 link-local, thường có trên giao diện IPv6 đang hoạt động | Chưa chứng minh đã có IPv6 toàn cục hoặc default router |
| Có IPv6 toàn cục/ULA | Máy đã có địa chỉ IPv6 ngoài link-local; chưa chắc có route tới đích hay DNS | Xem RA/default route, prefix, firewall/ND và DNS |
| Có IP và default gateway nhưng không truy cập được | Vẫn có thể lỗi ARP/ND, VLAN, gateway, ACL, DNS hoặc dịch vụ | Kiểm tra theo đúng tuyến và giao thức |

**APIPA không tương đương “máy không có IP”.** Trên Windows, `169.254.0.0/16` thường xuất hiện khi IPv4 link-local được dùng sau khi không nhận cấu hình DHCP phù hợp. Địa chỉ này có thể truyền thông với máy cùng miền link-local, nhưng thường không cho phép truy cập các mạng định tuyến doanh nghiệp. Cũng không suy ra mọi thiết bị dùng `169.254/16` đều lỗi: một số hệ thống chuyên dụng chủ động dùng địa chỉ link-local.

**IPv6 có thể đang hoạt động dù IPv4 lỗi.** Nếu máy chỉ thiếu lease IPv4 nhưng được cấp IPv6 hợp lệ, ứng dụng hỗ trợ IPv6 có thể vẫn chạy. Ngược lại, ứng dụng chỉ hỗ trợ IPv4 sẽ hỏng. Vì vậy không kết luận “không có mạng” chỉ vì `ipconfig` không hiển thị địa chỉ IPv4 được mong đợi.

## 4. Chuẩn bị bằng chứng trước khi xử lý

Một biên bản tối thiểu cần có:

1. **Triệu chứng:** ứng dụng/URL nào lỗi, lỗi chính xác là `No Internet`, timeout, DNS failure, `Connection refused`, lỗi TLS hay HTTP status nào?
2. **Thời điểm:** thời gian bắt đầu/kết thúc, múi giờ, có gián đoạn hay liên tục; đồng bộ thời gian máy người dùng và controller khi so log.
3. **Phạm vi:** một thiết bị hay nhiều thiết bị; cùng SSID/BSSID, cùng AP/khu vực, cùng user/role, cùng VLAN, một loại máy hay tất cả.
4. **Kết nối radio:** SSID, BSSID, băng tần/kênh, cường độ tín hiệu, tốc độ liên kết, roaming/disconnection; không công bố địa chỉ MAC cá nhân ở nơi không cần thiết.
5. **Cấu hình IP:** IPv4/IPv6, subnet/prefix, DHCP lease server và thời hạn, default gateway, DNS server, VPN/proxy đang bật hay không.
6. **Đối chứng:** cùng laptop sang SSID khác (khi được phép), laptop khác trên cùng SSID/BSSID, hoặc client dây trong cùng VLAN/mạng dịch vụ.
7. **Lỗi và thử nghiệm:** mỗi lệnh, kết quả thô, điểm đo, biến được giữ nguyên và giả thuyết tiếp theo.

Để có phép thử có thể so sánh, trước tiên ghi nhận khi **sự cố đang xảy ra**. Tắt Wi-Fi, quên SSID, đổi cáp uplink/AP hoặc chạy renew DHCP ngay từ đầu có thể làm mất dấu vết và khiến không tìm được nguyên nhân. Nếu buộc phải thay đổi để phục hồi dịch vụ khẩn cấp, hãy lưu các kết quả tối thiểu, ghi chính xác hành động và thời gian.

## 5. Kiểm tra Windows: Wi-Fi đã associated hay IP đã sẵn sàng?

Các lệnh dưới đây đọc trạng thái trên Windows PowerShell. Tên interface thường là `Wi-Fi` nhưng có thể khác; xác định tên thực bằng `Get-NetAdapter`. Đầu ra phụ thuộc phiên bản Windows và quyền truy cập.

### 5.1. Tầng Wi-Fi: SSID, BSSID, tín hiệu và trạng thái

```powershell
netsh wlan show interfaces
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription
```

Trong `netsh wlan show interfaces`, lưu các trường có mặt như `State`, `SSID`, `BSSID`, `Radio type`, `Channel`, `Signal` và `Receive/Transmit rate`. `State : connected` là bằng chứng máy gắn với mạng Wi-Fi theo báo cáo driver; nó **không xác nhận** đã có địa chỉ IP, DNS hay truy cập được Internet.

`LinkSpeed` hoặc tốc độ TX/RX báo **tốc độ liên kết Wi-Fi được thương lượng/ước lượng**, không phải thông lượng thực tế của HTTP và không bảo đảm uplink AP đang hoạt động. Giá trị tín hiệu phần trăm không đổi tuyến tính sang dBm và khác theo adapter/driver.

### 5.2. Tầng IP: lease, gateway, DNS và route

```powershell
ipconfig /all
Get-NetIPConfiguration -InterfaceAlias "Wi-Fi"
Get-NetIPAddress -InterfaceAlias "Wi-Fi"
Get-DnsClientServerAddress -InterfaceAlias "Wi-Fi"
Get-NetRoute -InterfaceAlias "Wi-Fi"
```

Cần đọc có chọn lọc:

- **IPv4 Address/IPv6 Address, PrefixLength/Subnet Mask:** IP có nằm trong mạng mong đợi không? Có địa chỉ link-local thay vì IP DHCP mong muốn không?
- **DHCP Enabled, DHCP Server, Lease Obtained/Expires:** client có dùng DHCP không, được server nào cấp và lease còn hiệu lực không? Nếu dùng IP tĩnh, không được tìm DHCP lỗi như nguyên nhân mặc định.
- **Default Gateway:** có cổng mặc định phù hợp cho IPv4/IPv6 không? Nếu chỉ liên lạc nội bộ cùng subnet thì có thể không cần default route.
- **DNS Servers:** có địa chỉ resolver nhưng chưa chắc resolver trả lời được. Máy có thể dùng VPN/DoH hoặc cấu hình DNS khác với resolver hiển thị.
- **Routes/metrics:** VPN, Ethernet hoặc giao diện ảo có thể cung cấp đường ưu tiên hơn Wi-Fi. Vì thế IP trên Wi-Fi đúng không có nghĩa request ứng dụng đi qua Wi-Fi.

Sau đó kiểm tra theo tầng, thay hostname/địa chỉ ví dụ bằng đích được phép:

```powershell
# Thử gateway thực được cấp trong môi trường, ví dụ giả định 10.24.8.1
Test-NetConnection 10.24.8.1 -InformationLevel Detailed

# Thử đúng TCP port dịch vụ nếu được phép
Test-NetConnection api.demo.example -Port 443

# Xác minh DNS; phân biệt A và AAAA
Resolve-DnsName api.demo.example -Type A
Resolve-DnsName api.demo.example -Type AAAA

# Kiểm tra phản hồi HTTPS bằng chương trình curl thật
curl.exe -v --connect-timeout 3 --max-time 10 https://api.demo.example/health
```

**Giới hạn của các phép thử:** ping/ICMP có thể bị chặn, nên `PingSucceeded: False` không khẳng định gateway hỏng; xem ARP/ND, TCP đúng port và log gateway. `TcpTestSucceeded: True` chỉ xác nhận thiết lập TCP tới điểm kết nối được thử, chưa xác nhận TLS/HTTP. `curl.exe` thất bại vì DNS khác với timeout TCP; giữ nguyên lỗi chi tiết.

### 5.3. Quan sát Wi-Fi event thay vì khởi động lại ngay

Trên Windows, trình xem sự kiện và tính năng chẩn đoán WLAN có thể cung cấp association/disconnection, lý do roaming và tình trạng xác thực. `netsh wlan show wlanreport` (nếu có trong phiên Windows và có quyền) tạo báo cáo HTML về phiên Wi-Fi; báo cáo có thể chứa thông tin nhạy cảm. Xem vị trí file mà lệnh trả về và chỉ chia sẻ phần được phép. Với 802.1X, cần đối chiếu event client với log RADIUS/controller đúng thời gian.

Đừng tự làm các thao tác `ipconfig /release`, `ipconfig /renew` hoặc `netsh wlan delete profile` trước khi lưu bằng chứng: chúng thay đổi trạng thái kết nối, có thể gây gián đoạn và làm mất khả năng tái hiện.

## 6. Kiểm tra Linux: association tách khỏi DHCP và routing

Tên interface Wi-Fi thường như `wlan0` hoặc `wlp2s0`. Ví dụ sử dụng `wlan0`; hãy thay bằng tên thực.

### 6.1. Association và chất lượng vô tuyến

```bash
# Xem giao diện hiện có
ip -br link

# Phụ thuộc iw và driver hỗ trợ
iw dev wlan0 link

# Nếu máy dùng NetworkManager
nmcli device status
nmcli -f GENERAL,IP4,IP6 device show wlan0
```

`iw dev wlan0 link` thường hiển thị `Connected to <BSSID>`, SSID, tần số, tín hiệu (dBm) và bitrate. Nếu hiển thị `Not connected`, vấn đề nằm trước tầng IP; cần xem SSID, sóng, mật khẩu/phương thức xác thực, roaming và log. Nếu liên kết đã có, hãy đọc tiếp IP: **đừng dừng chẩn đoán ở kết quả “Connected to...”**.

Một mức RSSI âm dBm ít âm hơn thường là tín hiệu nhận mạnh hơn (ví dụ `-55 dBm` mạnh hơn `-75 dBm`), nhưng ngưỡng đủ dùng còn tùy noise floor, SNR, băng tần, lưu lượng và thiết bị. RSSI tốt vẫn có thể có nhiễu đồng kênh, retry cao hoặc airtime bị chiếm. Công cụ không có khả năng truy xuất radio statistics thì không chứng minh môi trường vô tuyến sạch.

### 6.2. IPv4/IPv6, DNS, route và neighbor

```bash
ip -4 addr show dev wlan0
ip -6 addr show dev wlan0
ip -4 route
ip -6 route
ip neigh show dev wlan0

# Nếu dùng systemd-resolved
resolvectl status

# Route cục bộ sẽ chọn đến IP đích ví dụ (không chứng minh gói đi hết đường)
ip route get 198.51.100.20
```

Với NetworkManager, `nmcli device show wlan0` có thể cho biết IPv4 lease, gateway, DNS và thiết lập IP từ manager; kết quả phụ thuộc backend. Không thấy một trường DHCP trong `nmcli` chưa đủ kết luận không có lease nếu máy dùng networkd hoặc phương thức khác.

`ip neigh` hiển thị ARP (IPv4) và Neighbor Discovery (IPv6) theo trạng thái cache. Một mục `FAILED` sau thử reachability phù hợp có thể gợi ý không phân giải được MAC của neighbor; nhưng `STALE` không đồng nghĩa lỗi, và việc không có entry trước khi thử lưu lượng có thể bình thường. Máy qua VPN/proxy hoặc default route khác có thể không cần ARP tới IP ứng dụng.

### 6.3. Thử đúng lớp, đúng điểm đo

```bash
# Chỉ dùng gateway thực trong lab, ví dụ 10.24.8.1
ping -c 3 10.24.8.1

# DNS trong bối cảnh máy đang dùng resolver tương ứng
getent ahosts api.demo.example

# Nếu có dig, tra bản ghi A/AAAA rõ ràng
dig api.demo.example A +noall +answer
dig api.demo.example AAAA +noall +answer

# Thử TCP và HTTP(S) cho endpoint được phép
curl -v --connect-timeout 3 --max-time 10 \
  https://api.demo.example/health
```

`getent` phản ánh cơ chế phân giải qua NSS trên nhiều hệ Linux, còn `dig` thường hỏi DNS theo cấu hình công cụ; kết quả có thể khác khi hosts file, mDNS, cache, DNS-over-HTTPS hoặc policy khác can thiệp. Để chẩn đoán DNS đúng, hãy biết **ứng dụng đang sử dụng cơ chế phân giải nào**.

### 6.4. Log kết nối Wi-Fi và DHCP

```bash
# Nếu NetworkManager và systemd-journald được dùng
journalctl -u NetworkManager --since "2026-12-08 09:00:00" \
  --until "2026-12-08 10:00:00"

# Kernel log về Wi-Fi/driver nếu log được ghi
journalctl -k --since "2026-12-08 09:00:00" \
  --until "2026-12-08 10:00:00"
```

Tìm authentication timeout, disassociation/deauthentication, 4-way handshake failure, DHCP no offer, failed address assignment, reconnect hoặc đổi BSSID. Tên dịch vụ và log thay đổi tùy máy: hệ dùng `wpa_supplicant`, `iwd` hoặc `systemd-networkd` có nguồn log khác. Không tự gán mọi dòng `deauth` là mật khẩu sai; có thể do roaming, AP restart hoặc policy.

## 7. Bốn bước DHCPv4 và cách nhận diện “associated nhưng không có IPv4”

Trong mạng phổ biến dùng DHCPv4, client cần nhận các thông tin như IP/prefix, gateway và DNS. Trao đổi cơ bản thường được gọi là **DORA**:

```mermaid
sequenceDiagram
    participant C as Wi-Fi client
    participant A as AP / VLAN
    participant D as DHCP server hoặc relay
    C->>A: DHCPDISCOVER (UDP 68→67, thường broadcast)
    A->>D: Chuyển tiếp qua mạng/VLAN; relay nếu khác subnet
    D-->>A: DHCPOFFER (địa chỉ và tùy chọn đề xuất)
    A-->>C: Offer
    C->>A: DHCPREQUEST (chọn/đề nghị lease)
    A->>D: Forward Request
    D-->>A: DHCPACK (xác nhận lease) hoặc NAK
    A-->>C: ACK / NAK
```

Đây là sơ đồ đơn giản hóa trường hợp cấp lease mới. Tùy trạng thái client (renew/rebind), DHCP có thể sử dụng unicast hoặc trao đổi khác. AP bridge thường chuyển tiếp frame ở L2; DHCP relay thường nằm ở gateway/L3, **không mặc định nằm trên AP**. Nếu SSID ánh xạ sang VLAN riêng và server ở subnet khác, relay phải hoạt động đúng.

| Quan sát khi chờ DHCPv4 | Giả thuyết cần kiểm tra | Bằng chứng tiếp theo |
| --- | --- | --- |
| Không thấy DISCOVER phát ra từ client | DHCP client, giao diện, 802.1X chưa authorized, driver hoặc điểm bắt không thấy frame | Log client, trạng thái IP mode và capture phù hợp |
| Client gửi DISCOVER, không nhận OFFER | Broadcast bị chặn/sai VLAN, DHCP relay lỗi, server không phản hồi, scope hết địa chỉ hoặc gói trả về thất lạc | Pcap tại client và tại gateway/relay/server; DHCP server log |
| Có OFFER nhưng không có REQUEST | Client không chấp nhận offer, policy/option bất thường hoặc capture thiếu | Xem DHCP state machine và log client |
| REQUEST gửi nhưng không có ACK | ACK thất lạc, server từ chối/không phản hồi, lỗi relay | Log server với transaction ID/MAC đã được ẩn phù hợp; pcap hai phía |
| Có ACK nhưng máy không dùng IP | Lease/cấu hình bị client từ chối, IP conflict, network manager hoặc policy | DHCP client log, duplicate address detection/ARP, bảng địa chỉ |
| Lease đúng nhưng không tới gateway | ARP/VLAN/policy, gateway sai, ACL hoặc L2 bất ổn | Route, neighbor/ARP, gateway log, AP/client role |

**Ví dụ:** laptop hiện SSID `Office-Staff`, BSSID của AP tầng 3 và `State: connected`; `ipconfig /all` cho thấy IPv4 `169.254.57.31`, không có default gateway IPv4. Đây là bằng chứng **liên kết vô tuyến tồn tại nhưng chưa có IPv4 định tuyến như mong đợi**. Cần kiểm tra DHCP lease và luồng DHCP qua SSID/VLAN. Không thể kết luận riêng DHCP server hỏng vì vấn đề cũng có thể nằm ở 802.1X authorization, VLAN, DHCP snooping, relay hoặc đường quay về của offer.

Nếu **một máy** thất bại còn máy khác trên cùng AP/SSID có lease đúng, ưu tiên log client, MAC/client policy, network adapter, profile, IP conflict. Nếu **mọi máy trong một VLAN** không lấy được lease nhưng VLAN khác ổn, so ánh xạ SSID→VLAN, relay, DHCP scope và policy theo VLAN.

## 8. IPv6: link-local, Router Advertisement và default route

IPv6 không nhất thiết phải dùng DHCPv6 để có địa chỉ và default gateway:

- Địa chỉ **link-local** `fe80::/10` thường xuất hiện để giao tiếp trong cùng liên kết; một mình nó không chứng minh có kết nối ra mạng IPv6 khác.
- Router có thể gửi **ICMPv6 Router Advertisement (RA)** để thông báo prefix và default router. Client có thể tự tạo IPv6 bằng **SLAAC** khi được cấu hình phù hợp.
- DHCPv6 có thể cung cấp địa chỉ và/hoặc tùy chọn như DNS theo thiết kế mạng, nhưng **default gateway IPv6 được học qua RA**, không qua một tùy chọn default gateway chuẩn của DHCPv6.
- Neighbor Discovery (NS/NA) thay thế một số chức năng ARP trong IPv6 và liên quan trực tiếp đến reachability của gateway/neighbor.
- Chính sách chặn ICMPv6 một cách không đúng có thể làm hỏng Neighbor Discovery/Path MTU Discovery và kết nối IPv6 dù có địa chỉ.

Trên Linux:

```bash
ip -6 addr show dev wlan0
ip -6 route show
ip -6 neigh show dev wlan0
```

Trên Windows:

```powershell
Get-NetIPAddress -AddressFamily IPv6 -InterfaceAlias "Wi-Fi"
Get-NetRoute -AddressFamily IPv6 -InterfaceAlias "Wi-Fi"
```

Nếu thấy IPv6 `fe80::...` nhưng không có global/ULA phù hợp và không có default route IPv6, điều đó chưa ảnh hưởng các ứng dụng **chỉ dùng IPv4** nếu IPv4 vẫn đúng. Khi hai máy cùng SSID có hành vi khác, kiểm tra ứng dụng đang chọn IPv4 hay IPv6 (Happy Eyeballs và DNS A/AAAA có thể làm kết quả khác nhau). Không coi việc “có IPv6” là tự động có Internet.

## 9. Đã có IP: kiểm tra gateway, DNS và ứng dụng theo đúng thứ tự

Khi địa chỉ, prefix, default route và DNS trông hợp lý, vẫn cần kiểm tra **khả năng sử dụng**. Một phương pháp là dùng endpoint đã được phép thử với cùng điều kiện ở các tầng:

```mermaid
flowchart TD
    A[Wi-Fi báo connected] --> B{Có IP/prefix phù hợp?}
    B -->|Không| C[DHCPv4 hoặc IPv6 RA/SLAAC/DHCPv6; VLAN/802.1X]
    B -->|Có| D{Có default route khi cần ra subnet?}
    D -->|Không| E[DHCP option router, RA, cấu hình route/VPN]
    D -->|Có| F[Thử reachability tới next hop và đích IP]
    F --> G{Đến đích IP/port mong muốn?}
    G -->|Không| H[Neighbor/ARP, ACL, NAT, route và TCP/UDP]
    G -->|Có| I{Giải DNS đúng hostname?}
    I -->|Không| J[Resolver, split DNS, DoH và cache]
    I -->|Có| K[Thử TLS/HTTP, auth, captive portal, app logs]
```

**Cách hiểu phép thử gateway:** nếu gateway không trả ping nhưng ARP/ND đã có neighbor và kết nối TCP đến dịch vụ nội bộ vẫn hoạt động, có thể ICMP bị chặn hoặc ưu tiên thấp. Không tuyên bố “mất L2” chỉ từ ping timeout. Ngược lại, ping gateway thành công chưa chứng minh DNS hay Internet khỏe.

**Cách hiểu thử DNS:** `Resolve-DnsName`/`dig` trả IP chưa chứng minh IP có route, TCP port mở hoặc TLS hợp lệ. Nếu DNS sai chỉ khi dùng Wi-Fi nhưng đúng khi cắm dây, xem DNS của DHCP scope/RA, split DNS, VPN và chính sách máy. Không tự thay DNS nội bộ bằng DNS công cộng khi hệ thống có private zones: làm vậy có thể khiến tên nội bộ ngừng phân giải.

**Cách hiểu kiểm tra HTTP:** HTTP `200` của trang kiểm tra chỉ xác nhận endpoint đó phản hồi; `302` có thể là redirect captive portal, `401/403` có thể là xác thực hoặc chính sách, `502/504` có thể là gateway/upstream. Nếu HTTPS thất bại và DNS/TCP ổn, xem TLS hostname/SNI, chứng chỉ, thời gian máy và proxy. Trình duyệt có thể dùng proxy hoặc DoH riêng làm kết quả khác dòng lệnh.

### 9.1. Tránh để VPN hoặc mạng di động che đường lỗi

Laptop có Ethernet, Wi-Fi, VPN và bộ điều hợp ảo đồng thời; điện thoại có thể chuyển sang dữ liệu di động khi Wi-Fi không truy cập được Internet. Thử HTTP thành công khi đang thấy biểu tượng Wi-Fi **không chứng minh request đi qua Wi-Fi**.

Ghi route, interface, IP nguồn và cấu hình proxy thực sự của phép thử. Với client được phép, thử so sánh bằng công cụ có tùy chọn chọn interface/source IP khi hiểu đúng hậu quả; không tự tắt VPN doanh nghiệp hoặc vô hiệu hóa mạng di động của người khác. Nếu lỗi chỉ xuất hiện khi VPN bật, xem split tunnel, DNS policy, route priority và các quy định bảo mật.

## 10. Vấn đề vô tuyến vẫn có thể gây lỗi IP gián đoạn

Máy đã nhận IP trước đó không đồng nghĩa liên kết Wi-Fi luôn ổn định. Một laptop có thể giữ DHCP lease trong khi rớt kết nối vô tuyến hoặc roaming giữa AP, gây timeout và packet loss.

| Dấu hiệu Wi-Fi | Có thể ảnh hưởng đến IP/ứng dụng ra sao? | Kiểm tra |
| --- | --- | --- |
| Tín hiệu RSSI yếu, SNR kém | Retransmission 802.11, tốc độ dao động, mất frame | RSSI/SNR/PHY rate và retry theo thời gian; không dùng một ngưỡng cứng |
| Nhiễu đồng kênh, airtime bận | Độ trễ cao dù tín hiệu mạnh | Channel utilization, retry, số client, log AP |
| Roaming sang BSSID khác | Gián đoạn tạm thời hoặc đổi VLAN/role khi thiết kế không nhất quán | Thời điểm roam, BSSID, auth/802.1X, IP/route trước-sau |
| AP mất uplink nhưng vẫn phát SSID | Client vẫn associated nhưng không tới DHCP/gateway | Log uplink, switch port, DHCP path, AP/controller |
| AP client isolation / ACL | Máy có thể lấy IP nhưng không giao tiếp một số đích hoặc neighbor | Policy trên SSID/role, log drop; xác định traffic bị chặn |
| Deauthentication/disassociation liên tiếp | Session bị rớt, DHCP/ứng dụng phải khôi phục | Reason code, log controller, driver, 802.1X, sự kiện nguồn |
| DFS channel change / radio restart | Client chuyển kênh/ngắt radio ngắn hoặc phải reassociate | Channel event và timestamp AP/client |

**Không đánh đồng RSSI tốt với IP tốt.** Kết nối có thể có tín hiệu mạnh nhưng đi vào VLAN sai hoặc DHCP server không hoạt động. Ngược lại, tín hiệu yếu có thể gây gián đoạn DHCP và khiến một bản bắt chỉ thấy Discover lặp lại; khi đó gốc có thể là loss trên radio thay vì DHCP server.

## 11. Kiểm tra phía AP/controller, VLAN, RADIUS và DHCP

Khi có quyền vận hành hoặc cần bàn giao cho đội mạng, hãy yêu cầu cùng một bộ bằng chứng theo thời gian:

| Thành phần | Dữ liệu cần đối chiếu | Ý nghĩa |
| --- | --- | --- |
| Client và Wi-Fi adapter | SSID/BSSID, assoc/auth result, reconnect, roaming, driver log | Xác nhận client đã qua bước nào |
| AP/controller | Association state, client authorized, WLAN/SSID policy, RSSI/SNR/retry, radio/uplink | Client có thể truyền dữ liệu qua AP không? |
| RADIUS/802.1X (nếu có) | EAP success/failure, reason, session identifier, VLAN/role attributes | Quyền truy cập, VLAN và policy có được cấp đúng không? |
| Switch/uplink | Port state, VLAN tagging/allowed VLAN, CRC, uplink errors, DHCP snooping | Lưu lượng của SSID có tới gateway đúng đường không? |
| DHCP relay/server | Transaction ID, client identity đã được bảo vệ, scope, pool, Discover/Offer/Request/ACK, relay/log | Lease thất bại ở chặng nào? |
| Router/Firewall | ARP/ND, route, interface VLAN, policy deny, NAT, IPv6 RA | IP có reachability/đường đi phù hợp không? |
| DNS resolver | Request/response, timeout, split-horizon, forwarder | Tên miền có được phân giải đúng trong mạng này không? |
| Ứng dụng/proxy | TCP/TLS/HTTP status, request ID, upstream error, captive portal redirect | Lỗi thực xuất hiện ở tầng nào? |

**Ví dụ với WPA2-Enterprise:** client liên kết radio và bắt đầu EAP, nhưng RADIUS trả reject. Client có thể vẫn hiển thị vài trạng thái Wi-Fi tạm thời tùy driver, song không được truy cập dữ liệu như đã xác thực. Ngược lại, EAP success có thể dẫn tới gán động VLAN không đúng, khiến client authenticated nhưng không nhận IP trong scope kỳ vọng. Phải kiểm tra **cả auth result và VLAN/role thực**.

Một chính sách “guest” có thể chỉ cho DNS/DHCP/captive portal trước khi đăng nhập, rồi thay ACL/role sau khi hoàn tất. Khi đó DNS và DHCP có thể hoạt động bình thường nhưng HTTPS tới endpoint nội bộ bị chặn **theo thiết kế**; không sửa cấu hình IP để giải quyết vấn đề quyền truy cập.

## 12. Bắt gói đúng nơi để tách lỗi lớp Wi-Fi và lỗi lớp IP

Chỉ bắt gói tin trên máy, AP hoặc hệ thống mà bạn được phép truy cập. File pcap có thể chứa MAC, địa chỉ IP, DHCP hostname, DNS và dữ liệu nhạy cảm. Bắt ngắn trong thời điểm tái hiện, dùng bộ lọc phù hợp và bảo quản theo quy định.

### 12.1. Capture DHCPv4, ARP, IPv6 RA và DHCPv6 trên Linux

```bash
# Tìm interface Wi-Fi trước khi bắt
ip -br link

# Bắt lưu lượng DHCPv4 tại máy: nếu client/driver cho phép truy xuất packet
sudo tcpdump -i wlan0 -nn -s 0 -w wifi-dhcpv4.pcap \
  'udp port 67 or udp port 68'

# ARP giúp kiểm tra ánh xạ IPv4 next-hop
sudo tcpdump -i wlan0 -nn -s 0 -w wifi-arp.pcap 'arp'

# ICMPv6 Neighbor Discovery / Router Advertisement và DHCPv6
sudo tcpdump -i wlan0 -nn -s 0 -w wifi-ipv6.pcap \
  'icmp6 or udp port 546 or udp port 547'
```

Những ví dụ trên **không chạy đồng thời theo cách được liệt kê**; chọn một mục tiêu cho mỗi lần tái hiện, dừng bằng Ctrl+C sau khi đã thu đủ. `tcpdump -i wlan0` với adapter/driver chạy chế độ client thường nhìn thấy frame dữ liệu đã được kernel chuyển lên dạng Ethernet hoặc giao thức tương ứng, **không bảo đảm thấy beacon, association, EAPOL hay management frame Wi-Fi nguyên bản**. Muốn phân tích 802.11 management frames thường cần thiết bị/driver hỗ trợ monitor mode và kênh/radio phù hợp, theo quy trình được phép. Không coi việc thiếu frame trên một điểm bắt là bằng chứng gói không tồn tại trên sóng.

Trong Wireshark, một số **display filter** tham khảo:

```text
bootp
arp
eapol
wlan.fc.type_subtype == 0x00
icmpv6.type == 134
icmpv6.type == 135 || icmpv6.type == 136
dhcpv6
dns
tcp.flags.syn == 1
```

`bootp` thường được dùng cho DHCPv4 trong Wireshark; `wlan.fc.type_subtype == 0x00` nhắm tới Association Request **khi bản bắt thật sự chứa 802.11 management frame**. Các phiên bản dissector có thể khác; dùng tên trường mà bản Wireshark hiện hành của bạn hỗ trợ. **Display filter** của Wireshark không giống cú pháp **capture filter** BPF trong tcpdump.

### 12.2. Đối chiếu ở hai phía ranh giới

Nếu client phát DHCPDISCOVER nhưng không nhận DHCPOFFER, hãy so capture client với capture/log tại AP/uplink, gateway relay và DHCP server:

```mermaid
flowchart LR
    C[Client: DHCP Discover] --> A[AP: SSID / role]
    A --> V[Switch VLAN / uplink]
    V --> R[Gateway / DHCP relay]
    R --> D[DHCP server]
    D --> R
    R --> V
    V --> A
    A --> C
```

- **Chỉ thấy Discover ở client, không thấy ở gateway:** nghi mất frame radio, authorization/VLAN, uplink, DHCP snooping hoặc khác biệt điểm capture; tiếp tục đo hai phía của đoạn nghi vấn.
- **Gateway có Discover, DHCP server không nhận:** kiểm tra relay, route và policy giữa gateway–server.
- **Server gửi Offer, client không nhận:** kiểm tra chiều về qua relay/VLAN/AP, chính sách lọc, radio loss và điểm bắt.
- **Client nhận ACK nhưng vẫn thiếu IP:** kiểm tra DHCP client state, ARP duplicate-address detection, network manager, cấu hình static/VPN hoặc ACL ở OS.

Không kết luận “DHCP server chết” chỉ vì một client không nhận lease. Bằng chứng về vị trí thất lạc gói nên đến từ **hai điểm đo ở hai phía ranh giới**, có timestamp và client transaction ID tương ứng.

## 13. Năm tình huống thường gặp

### Tình huống A — Wi-Fi connected, IPv4 là `169.254.x.x`

**Quan sát giả định:** hai máy cùng SSID `Office-Staff`, đều associated với AP. Máy A có IPv4 `169.254.57.31`, không có default gateway IPv4; máy B có `10.24.8.38/24`, gateway `10.24.8.1` và hoạt động. Log A ghi DHCP timeout.

**Suy luận:** A chưa có cấu hình DHCPv4 phù hợp ở thời điểm đo. Vì B hoạt động trên cùng SSID, ưu tiên so BSSID, 802.1X role, VLAN thực, loại thiết bị, MAC policy, DHCP transaction và radio retry của A trước khi quy lỗi cho toàn bộ server. Nếu A vẫn có IPv6 global và route hợp lệ, một số dịch vụ IPv6 có thể còn hoạt động.

**Bước tiếp:** kiểm tra DHCP Discover/Offer ở client và mạng, xác nhận profile DHCP hay static, so controller client role. Sau khi người có quyền khắc phục, xác nhận A nhận lease đúng và truy cập gateway, DNS, ứng dụng.

### Tình huống B — Có IP nhưng gateway không đúng subnet

**Quan sát giả định:** AP cùng SSID cung cấp client A địa chỉ `10.25.8.42/24` nhưng thiết kế cho user role đó phải vào `10.24.8.0/24`; default gateway được nhận là `10.25.8.1` và URL nội bộ không truy cập được.

**Suy luận:** IP này có thể là một lease **hợp lệ của VLAN khác**, không phải “DHCP không hoạt động”. Điều tra chính sách SSID→VLAN, dynamic VLAN từ RADIUS, AP/controller role, gateway/ACL giữa các VLAN và định tuyến. Không tự đặt IP tĩnh `10.24.8.x` để bỏ qua lỗi VLAN trên hệ thống sản xuất.

**Bước tiếp:** đối chiếu RADIUS attributes, session client, DHCP scope/log và tagging uplink; sửa nguyên nhân bằng quy trình thay đổi có kiểm soát, đo lại cùng máy/vị trí.

### Tình huống C — Có IP, truy cập IP được nhưng hostname lỗi

**Quan sát giả định:** máy nhận IPv4 `10.24.8.37/24`, gateway `10.24.8.1`, TCP/443 tới endpoint IP được phép thử thành công nhưng `Resolve-DnsName api.demo.example` báo timeout hoặc `SERVFAIL`.

**Suy luận:** khả năng tới IP/port cụ thể đã có; điều tra resolver, DHCP DNS option, VPN split DNS, chính sách DNS/DoH, DNS upstream. Không đánh đồng tên miền không phân giải với Wi-Fi association thất bại.

**Bước tiếp:** thử cùng hostname từ client đối chứng trên cùng mạng, đối chiếu resolver, đường UDP/TCP/53 hoặc DoH theo triển khai, DNS server log và cache.

### Tình huống D — Trình duyệt báo “No Internet” nhưng trang đăng nhập xuất hiện

**Quan sát giả định:** client associated, có lease IP, DNS và default gateway; mở HTTP tới trang thử được phép thì bị redirect tới captive portal, hoặc thiết bị bị chặn cho tới khi người dùng chấp nhận điều khoản.

**Suy luận:** lớp vô tuyến và IP đã hoạt động đủ để tới portal. Trạng thái “No Internet” có thể phản ánh phép kiểm connectivity của hệ điều hành hoặc policy chưa mở truy cập Internet; không tự đồng nhất với sự cố DHCP. Khi truy cập HTTPS, portal có thể không redirect được do TLS nên trình duyệt báo timeout/lỗi.

**Bước tiếp:** kiểm tra yêu cầu xác thực/đăng ký qua portal hợp lệ, log controller/ACL và thử lại cùng endpoint sau khi được cấp quyền. Không cố vượt captive portal hoặc ACL.

### Tình huống E — Có IP đúng, nhưng chỉ mất kết nối lúc di chuyển

**Quan sát giả định:** máy có cùng IPv4 lease trước và sau khi đi qua hai khu vực, song log cho thấy BSSID thay đổi, có deauth/reassoc liên tục; ứng dụng bị timeout trong vài giây sau roam.

**Suy luận:** sự cố có thể gắn với roaming, 802.1X reauthentication, băng tần/kênh, firmware, policy VLAN không đồng nhất hoặc L2 uplink. Lease chưa hết không chứng minh dữ liệu có thể truyền liên tục.

**Bước tiếp:** so timestamp roam, radio RSSI/SNR/retry, client log, controller event, VLAN/role trước-sau roam; đo HTTP/TCP theo thời điểm. Tránh chỉ đổi DNS vì triệu chứng theo chuyển BSSID.

## 14. Bảng điều tra nhanh theo triệu chứng

| Triệu chứng tại client | Kết quả cần kiểm đầu tiên | Nhánh chẩn đoán hợp lý |
| --- | --- | --- |
| Không tìm thấy SSID | Scan, băng tần, radio AP, coverage, SSID broadcast policy | Radio/SSID hoặc tương thích thiết bị |
| Thấy SSID nhưng liên kết thất bại | Association/auth failure, bảo mật WPA, BSSID và client log | 802.11, WPA/EAP/802.1X, chính sách |
| Associated, 802.1X liên tục thất bại | EAP state, client và RADIUS log, chứng chỉ/tài khoản | Xác thực và cấp quyền |
| Associated, thiếu IPv4 DHCP | IP mode, DHCP Discover/Offer, VLAN, relay, scope | DHCP/IP hoặc đường L2/ACL cho DHCP |
| Có `169.254/16` | Lease/gateway, bản bắt DHCP và trạng thái IPv6 riêng | Không suy ra toàn bộ IP stack ngừng chạy |
| IP đúng, thiếu default route | DHCP router option, IPv6 RA, routing policy/VPN | Cấu hình/tuyến |
| Gateway không ping được | ARP/ND, route, ICMP policy và thử dịch vụ đúng cổng | Không vội kết luận mất link |
| IP/port đích được, tên miền lỗi | DNS resolver và cơ chế phân giải của ứng dụng | DNS/split DNS/DoH |
| DNS/TCP được nhưng HTTPS lỗi | TLS handshake, certificate, SNI, proxy | TLS hoặc chính sách |
| HTTP redirect sang portal hoặc nhận `403` | Controller session, auth/ACL/WAF | Captive portal, quyền truy cập |
| Chỉ lỗi khi roam | BSSID transition, reauth, radio và uplink | Roaming/role/coverage |
| Nhiều client một AP cùng lỗi | AP uplink, DHCP VLAN path, radio, PSU/PoE | Phần tử chung tại AP/khu vực |

## 15. Mẫu biên bản, thực hành và tự đánh giá

### 15.1. Mẫu biên bản dùng khi bàn giao

```text
Mã sự cố và thời gian (kèm múi giờ):
Triệu chứng ứng dụng / URL / loại lỗi:
Client OS, adapter, driver, VPN/proxy:
SSID / BSSID / AP / băng tần / kênh / RSSI:
Association state / security method / authorized role:
IP mode (DHCP/static), IPv4/prefix, IPv6/prefix:
DHCP server, lease time, transaction ID khi phù hợp:
Default route, gateway, route metrics:
DNS server và kết quả A/AAAA:
Phép thử gateway và đích IP/port:
Phép thử TCP/TLS/HTTP và mã lỗi:
So sánh máy khác / AP khác / SSID khác:
Controller/RADIUS/DHCP/gateway logs và thời điểm:
Pcap điểm đo và giới hạn quan sát:
Giả thuyết được hỗ trợ / bị bác bỏ:
Việc thay đổi được cho phép và cách đo lại:
Điều chưa có bằng chứng và đầu mối tiếp theo:
```

### 15.2. Bài thực hành 1 — Chứng minh Wi-Fi và IPv4 là hai trạng thái khác nhau

Trong môi trường lab được phép, thu `netsh wlan show interfaces` cùng `ipconfig /all` (Windows) hoặc `iw dev wlan0 link` cùng `ip -4 addr` (Linux). Giả sử công cụ Wi-Fi báo associated nhưng IPv4 là `169.254.x.x`. Hãy mô tả **điều đã được chứng minh**, **điều chưa được chứng minh** và xác định hai điểm tiếp theo để tìm DHCP Discover/Offer.

**Gợi ý:** association tồn tại theo driver; địa chỉ IPv4 định tuyến theo thiết kế chưa được cấp. Chưa biết AP/VLAN, relay hay server gây lỗi; cần log client/capture ở client và gateway/relay. Kiểm tra IPv6 để tránh khẳng định toàn bộ IP không hoạt động.

### 15.3. Bài thực hành 2 — Phạm vi theo AP hay theo client?

Giả sử ba máy cùng SSID: A/B trên BSSID 1 không có DHCP lease; C trên BSSID 2 cùng khu vực có IP đúng. Đặt tối thiểu ba giả thuyết và mỗi giả thuyết một bằng chứng phân biệt.

**Gợi ý:** (1) uplink/VLAN mapping của AP/BSSID 1 có vấn đề → so switch trunk và controller WLAN mapping; (2) radio loss/retry cao trên AP 1 → xem RSSI/SNR/retry và capture DHCP ở hai phía; (3) chính sách client role theo AP/group sai → so RADIUS/client role, DHCP scope. Nếu cả hai AP vẫn chung DHCP relay, cần xác minh ranh giới thực của đường đi.

### 15.4. Bài thực hành 3 — IPv6 hoạt động trong lúc IPv4 mất DHCP

Máy chỉ có IPv4 link-local, có IPv6 global và default route IPv6, truy cập một dịch vụ IPv6-only thành công. Bạn có được kết luận “máy không có kết nối IP” không?

**Gợi ý:** Không. Máy có kết nối IP qua IPv6 cho phép thử đó; sự cố có thể giới hạn ở IPv4. Kiểm tra DHCPv4, đường IPv4 và yêu cầu giao thức của ứng dụng bị ảnh hưởng.

### 15.5. Bài thực hành 4 — Có IP nhưng vướng captive portal

Client nhận IP/gateway/DNS đúng, thử HTTP được redirect sang trang đăng nhập mạng khách, HTTPS tới ứng dụng nội bộ bị timeout. Hãy nêu lý do không nên đổi DNS trước và bằng chứng nên tìm.

**Gợi ý:** DHCP/DNS có thể đang hoạt động và policy chưa cho truy cập ngoài portal. Xem controller session, captive portal state, VLAN/ACL và log deny. Xác thực hợp lệ qua portal rồi đo lại.

### 15.6. Bài thực hành 5 — Giải thích gói DHCP bị thiếu

Client pcap có DHCPDISCOVER, tại relay thấy cùng giao dịch nhưng server không có log/pcap nhận. Có thể kết luận client mất Wi-Fi hay DHCP server “chết” không?

**Gợi ý:** Chưa. Frame đã đến relay theo bằng chứng đang có, nên phải xem relay configuration, đường relay→server, policy và điểm bắt tại server. Cần xác nhận transaction ID/relay address và timestamp, không đổ lỗi cho sóng Wi-Fi từ phép quan sát này.

### 15.7. Câu hỏi tự kiểm tra

1. **SSID đang hiển thị trong danh sách có nghĩa máy đã kết nối AP?** Không. Chỉ chứng minh client nhìn thấy mạng để lựa chọn.
2. **`netsh wlan show interfaces` báo Connected thì DHCP đã xong?** Không. Cần đọc IP, lease, gateway và DNS trên giao diện.
3. **Máy chỉ có `fe80::`, không có IPv4 hay default route; có đủ kết luận có Internet IPv6?** Không. Link-local IPv6 chỉ hoạt động trên liên kết cục bộ, cần cấu hình và route phù hợp cho đích ngoài liên kết.
4. **`169.254.x.x` có phải “không có IP”?** Không; đó là IPv4 link-local. Trong mạng thiết kế dùng DHCP định tuyến, nó gợi ý chưa có lease như mong đợi.
5. **Ping gateway thất bại có chứng minh VLAN sai không?** Không. ICMP có thể bị chặn; so ARP/ND, route, cổng ứng dụng và log.
6. **HTTP `200` thành công khi VPN đang bật có chứng minh lưu lượng đi qua Wi-Fi?** Không. Kiểm tra interface, source IP, route/proxy và điểm kết nối thực tế.
7. **Máy có IPv4/gateway đúng nhưng hostname lỗi thì ưu tiên bước nào?** Resolver và cơ chế DNS ứng dụng dùng; đối chiếu DNS server, split DNS, log và kết quả A/AAAA.
8. **Tại sao cần biết BSSID chứ không chỉ SSID?** Nhiều AP cùng SSID; BSSID giúp khoanh vùng AP/radio, roaming, uplink và chính sách theo điểm kết nối.

## 16. Tiêu chí hoàn thành một phiên chẩn đoán Wi-Fi → IP

Một báo cáo đủ để bàn giao cho người xử lý tiếp phải trả lời theo thứ tự:

1. Client có thực sự **associated/authorized** với AP hay chỉ thấy SSID? Dựa vào log/counter nào và thời điểm nào?
2. Client có **cấu hình IPv4 và/hoặc IPv6 phù hợp** không; có lease/RA/default route, gateway và DNS đúng thiết kế không?
3. Phạm vi lỗi là **một client, BSSID/AP, SSID, VLAN hay nhiều mạng**? Điểm đo đối chứng nào hỗ trợ nhận định đó?
4. Lỗi đang được quan sát ở **radio/auth, DHCP/RA, neighbor, route, DNS, TCP/TLS hay HTTP**? Bằng chứng và giới hạn quan sát là gì?
5. Log client, AP/controller, RADIUS, DHCP, gateway và ứng dụng đã được **đối chiếu theo thời gian và luồng** chưa?
6. Sau thay đổi được cho phép, máy ban đầu có kết nối lại cùng SSID/BSSID hoặc điều kiện thử tương đương, nhận IP đúng và truy cập **đúng ứng dụng từng lỗi** ổn định không?

Một kết luận có chất lượng có thể là: **“Client đã associated với BSSID X theo driver; tại thời điểm lỗi không có IPv4 DHCP theo thiết kế, chỉ có IPv4 link-local. Client đã gửi DHCPDISCOVER nhưng chưa quan sát thấy OFFER ở điểm bắt client; chưa xác định gói bị mất tại radio, VLAN, relay hay server.”** Kết luận này chính xác hơn “Wi-Fi yếu” hoặc “DHCP server hỏng” khi chưa có thêm bằng chứng.

Trong **NETWORK_TROUBLESHOOTING**, cần nhớ: **kết nối AP ≠ kết nối IP ≠ truy cập ứng dụng**. Phân biệt từng trạng thái bằng IP, route, DNS, log và gói tin giúp xác định chặng sự cố thực sự, giảm việc thay đổi cấu hình theo phỏng đoán và tạo ra kết quả chẩn đoán có thể tái hiện.
