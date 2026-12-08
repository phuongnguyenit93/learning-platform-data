# Chẩn đoán quá trình DHCP, thời hạn lease và lỗi cấp lại địa chỉ

## Mục tiêu học tập

Trong chương **Cấu hình IP** của mô-đun **NETWORK_TROUBLESHOOTING**, một thiết bị có thể kết nối Ethernet hoặc Wi-Fi nhưng chưa có địa chỉ IP phù hợp. Người dùng thường mô tả “mạng tự mất sau vài giờ”, “máy nhận 169.254.x.x” hoặc “có IP nhưng không mở được website”. Những triệu chứng này **chưa đủ** kết luận DHCP server hỏng: lỗi có thể nằm ở VLAN, relay, bộ lọc, scope, chính sách cấp phát, việc gia hạn lease hoặc DNS/gateway được cấp kèm.

Bài học hướng dẫn chẩn đoán từ **triệu chứng → trạng thái IP → các gói DHCP → lease timeline → log client/relay/server**, trước khi thay đổi cấu hình theo phỏng đoán. Sau bài này, bạn có thể:

- Giải thích chu trình DHCPv4 **Discover → Offer → Request → ACK**, cũng như vai trò của NAK, DECLINE, RELEASE và INFORM.
- Tính các mốc **T1, T2 và lease expiration**, nhận ra sự khác nhau giữa RENEWING và REBINDING.
- Thu trạng thái địa chỉ, subnet mask, default gateway, DNS, DHCP server và thời điểm thuê trên Windows/Linux.
- Đọc packet capture và log để biết **gói nào không xuất hiện ở điểm nào**, phân biệt lỗi client, switch/VLAN, relay và DHCP server.
- Nhận diện các khác biệt quan trọng giữa **DHCPv4, DHCPv6, SLAAC và Router Advertisement**.
- Kiểm tra bằng phương pháp ít tác động, bảo toàn bằng chứng trước khi release/renew, restart hay đổi lease time.

## 1. DHCP nằm ở đâu trong đường kết nối?

**DHCPv4** cung cấp cấu hình IPv4 cho client, bao gồm địa chỉ, subnet mask và các option như router, DNS và thời gian lease. Trong LAN đơn giản, client và DHCP server có thể chung broadcast domain. Trong mạng doanh nghiệp, DHCP server thường ở subnet khác và **DHCP relay** trên SVI/router chuyển tiếp gói.

~~~text
Client DHCP         Switch/VLAN 20        Router/relay         DHCP server
    |                     |                    |                     |
    +--- DISCOVER ------->+------------------->+------ relay -------->|
    |<-- OFFER -----------+<-------------------+<---------------------+
    +--- REQUEST -------->+------------------->+-------------------->|
    |<-- ACK -------------+<-------------------+<---------------------+
    |                     |                    |                     |
    v                     v                    v                     v
  IP/prefix            Cổng/VLAN          giaddr, policy       Pool, lease DB
  gateway/DNS
~~~

Sơ đồ chỉ thể hiện luồng logic; địa chỉ nguồn/đích và unicast/broadcast thực tế phụ thuộc trạng thái client, cờ broadcast và cơ chế relay. DHCPv4 sử dụng UDP **port 68 phía client** và **port 67 phía server**.

Phân biệt các kết luận dễ bị nhầm:

| Quan sát | Điều có thể nói | Điều chưa được chứng minh |
| --- | --- | --- |
| NIC/Wi-Fi đã link up | Liên kết tương ứng có hoạt động tại thời điểm đo | DHCP hoặc IP routing đã hoạt động |
| Client nhận một địa chỉ IPv4 | Client có một địa chỉ, nguồn cấp cần kiểm tra | Địa chỉ do DHCP cấp, option đúng hay Internet truy cập được |
| DHCP server gửi DHCPOFFER | Server đề xuất một lease trong giao dịch | Client đã nhận và dùng lease |
| Client nhận DHCPACK, cấu hình IPv4 hợp lệ | DHCP cấp phát đã có bằng chứng hoàn tất ở lần thử đó | DNS, gateway, TCP/TLS/HTTP đều thành công |
| Máy xuất hiện 169.254.x.x | Nhiều hệ thống sử dụng IPv4 link-local khi không có địa chỉ khả dụng khác | Chắc chắn server DHCP ngừng hoạt động |

Trước khi điều tra, ghi client, cổng switch, SSID/BSSID nếu Wi-Fi, VLAN, MAC hoặc client ID, thời điểm UTC, IPv4 hiện tại, subnet/prefix, gateway, DNS, server DHCP, thông điệp lỗi và những máy khác cùng mạng có bị ảnh hưởng hay không.

## 2. DHCPv4 DORA và những gói phải nhận diện

### 2.1. Bốn bước cấp lease

1. **DHCPDISCOVER:** client chưa có cấu hình hợp lệ tìm server DHCP. Gói thường được broadcast trong VLAN client và chuyển qua relay nếu có.
2. **DHCPOFFER:** một hoặc nhiều server đề xuất địa chỉ cùng các option. Đề xuất chưa chứng minh client sẽ chọn.
3. **DHCPREQUEST:** client chọn offer và yêu cầu server xác nhận. Trong giai đoạn SELECTING/REQUESTING, gói thường broadcast để các server biết server nào được chọn.
4. **DHCPACK:** server xác nhận lease và cấu hình. Client có thể kiểm tra xung đột địa chỉ tùy OS và triển khai, sau đó áp dụng địa chỉ.

~~~text
Client                                 DHCP server
  |--- DHCPDISCOVER  xid=0x1234 ---------->|
  |<---------- DHCPOFFER  xid=0x1234 ------|
  |--- DHCPREQUEST  xid=0x1234 ---------->|
  |<------------ DHCPACK  xid=0x1234 -----|
  |                                       |
  +---- BOUND: IP đã được thuê -----------+
~~~

**Transaction ID (xid)** giúp ghép các gói của cùng một giao dịch DHCPv4. Tuy nhiên khi theo dõi lâu dài cũng phải ghi MAC/client identifier, server identifier và thời gian, tránh ghép các lần thử khác nhau chỉ theo địa chỉ IP.

### 2.2. Các thông điệp khác

| Thông điệp | Ý nghĩa vận hành | Cách hiểu cẩn trọng |
| --- | --- | --- |
| **DHCPNAK** | Server từ chối địa chỉ client yêu cầu | Có thể là hành vi đúng khi client chuyển VLAN; phải xem ngữ cảnh |
| **DHCPDECLINE** | Client thông báo IP đề xuất có dấu hiệu xung đột | Không phải mọi OS đều tạo DECLINE theo một cách |
| **DHCPRELEASE** | Client chủ động trả địa chỉ đã thuê | Ngắt Wi-Fi hoặc tắt máy không nhất thiết phát RELEASE |
| **DHCPINFORM** | Client đã có IP yêu cầu thêm option cấu hình | Không phải quy trình cấp địa chỉ mới |
| **DHCPREQUEST** | Dùng để chọn offer, kiểm tra IP cũ hoặc gia hạn tùy trạng thái | Không mặc định gói REQUEST luôn broadcast |

Nếu client chuyển từ VLAN 10 sang VLAN 20 rồi thử giữ IP cũ, DHCPNAK có thể hoàn toàn hợp lệ vì IP cũ không thuộc mạng mới. Nếu server không ACK REQUEST ở giai đoạn renew, chưa biết do server hay đường gói tin.

### 2.3. Các option DHCPv4 cần đối chiếu

| Option | Mô tả | Nguyên nhân có thể khi sai |
| --- | --- | --- |
| **1** — Subnet Mask | Mask của IPv4 subnet | Host xác định sai địa chỉ on-link |
| **3** — Router | Router/default gateway nếu được cấp | Có IP nhưng không đi được ra mạng khác |
| **6** — DNS Servers | Danh sách resolver | Có IP nhưng không phân giải được hostname |
| **50** — Requested IP | IP client đang xin trong một số trạng thái | Có thể là IP cũ không còn phù hợp |
| **51** — Lease Time | Thời gian thuê IPv4 tính bằng giây | Hết lease mà không gia hạn có thể mất IPv4 |
| **53** — Message Type | Loại bản tin DHCP | Phân biệt Offer, ACK, NAK và các trạng thái |
| **54** — Server Identifier | Nhận diện server cung cấp thông điệp | Phân biệt server ban đầu và server lạ |
| **58** — Renewal Time (T1) | Mốc bắt đầu renew | Đối chiếu thời gian REQUEST unicast |
| **59** — Rebinding Time (T2) | Mốc bắt đầu rebind | Đối chiếu REQUEST broadcast |
| **82** — Relay Agent Information | Thông tin nguồn do relay thêm theo thiết kế | Policy/scope có thể phụ thuộc port, VLAN hoặc relay |

Không phải DHCPACK nào cũng có mọi option. Hãy lưu option thật từ ACK và so với cấu hình **hệ điều hành đang dùng**. Ví dụ DNS trong ACK đúng nhưng VPN ghi đè resolver thì lỗi phân giải tên chưa chắc do DHCP server.

## 3. Lease không chỉ là “đã nhận IP”

Trong DHCPv4, client giữ địa chỉ trong một khoảng thời gian được server cho thuê. Để không mất địa chỉ khi hết hạn, client cố gia hạn trước đó:

- **BOUND:** lease đang hợp lệ, client dùng cấu hình đã nhận.
- **RENEWING, bắt đầu từ T1:** client thường gửi DHCPREQUEST **unicast tới server đã cấp lease**.
- **REBINDING, bắt đầu từ T2:** nếu chưa được gia hạn, client thường gửi DHCPREQUEST **broadcast**, cho phép server phù hợp khác phản hồi.
- **EXPIRED:** nếu không có gia hạn hợp lệ trước khi hết lease, client phải ngừng dùng địa chỉ thuê theo giao thức, rồi quay lại quá trình tìm cấu hình phù hợp.

Nếu server không cung cấp Option 58/59, mốc mặc định DHCPv4 thông dụng là **T1 = 50%** và **T2 = 87,5%** thời hạn lease. Nếu server chỉ định T1/T2 hợp lệ, phải dùng giá trị thật; thời điểm thực thi có thể chịu ảnh hưởng từ client/OS và cơ chế retry.

### 3.1. Ví dụ 8 giờ, tính theo UTC

Giả sử DHCPACK hoàn tất lúc **08:00 UTC**, lease = **28.800 giây (8 giờ)** và ACK không gửi T1/T2 riêng:

| Giai đoạn | Thời điểm dự kiến | Phép đo nên thấy |
| --- | --- | --- |
| Lease bắt đầu | 08:00 | Client nhận ACK và cấu hình địa chỉ |
| T1 = 4 giờ | 12:00 | REQUEST unicast tới DHCP server ban đầu |
| T2 = 7 giờ | 15:00 | Nếu chưa ACK, REQUEST broadcast/rebind |
| Hết 8 giờ | 16:00 | Nếu không được gia hạn, địa chỉ thuê hết hiệu lực |

~~~text
08:00                      12:00                 15:00           16:00
  |----------- BOUND --------|---- RENEWING -------|-- REBINDING ---|
  ACK                       T1                     T2             Hết hạn
              Client vẫn có thể dùng lease hợp lệ cho tới khi hết hạn,
              trừ khi gặp NAK hoặc sự kiện khác khiến nó không còn hợp lệ.
~~~

Một ACK mới ở 12:05 sẽ cập nhật thời gian và thông số lease theo ACK đó, làm thay đổi lịch tiếp theo. Không có ACK tại T1 **không đồng nghĩa client mất IP lúc 12:00**; gói tin và trạng thái cần kiểm tra tới T2/expiration.

### 3.2. Ba kiểu DHCPREQUEST cần phân biệt

| Trạng thái | Tình huống | Dạng truyền thường thấy |
| --- | --- | --- |
| SELECTING / REQUESTING | Chọn một offer mới | Broadcast REQUEST, thường có requested IP và server identifier |
| INIT-REBOOT | Khởi động lại và muốn xác nhận IP đã biết | Broadcast REQUEST để xác nhận lease/địa chỉ cũ |
| RENEWING | Lease tới T1 | REQUEST unicast tới server cấp lease |
| REBINDING | Lease tới T2 chưa được ACK | REQUEST broadcast để server phù hợp có thể trả lời |

Do đó, nếu chỉ bắt gói **broadcast** và không thấy DHCPREQUEST ở T1, không thể kết luận client không gia hạn. Cần xem cả unicast UDP 67/68 và DHCP client log.

### 3.3. Cẩn trọng với đồng hồ và lease cũ

Ghi cùng lúc **Lease Obtained, Lease Expires, lease duration, thời điểm UTC và nguồn đồng hồ**. Nếu hai máy lệch giờ, thứ tự log ở relay/server/client có thể không đúng. Khi cần, dùng thời gian tương đối từ packet capture và thời lượng giao dịch để bổ sung.

Địa chỉ client đang dùng cũng có thể là lease cũ được giữ sau khi đổi VLAN/VPN; không tự suy “có địa chỉ nên DHCP đã chạy thành công ở mạng hiện tại”.

## 4. Lấy dữ liệu trên Windows

Trên client gặp lỗi, xác định đúng adapter đang sử dụng, lưu thông tin **trước** thao tác release/renew:

~~~powershell
# Mốc thời gian UTC.
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# Xem DHCP Enabled, DHCP Server, Lease Obtained, Lease Expires,
# IPv4, subnet mask, gateway, DNS theo từng adapter.
ipconfig /all

# Địa chỉ IPv4 và nguồn gán địa chỉ.
Get-NetIPAddress -AddressFamily IPv4 |
  Select-Object InterfaceAlias, IPAddress, PrefixLength, PrefixOrigin

# Đọc cấu hình hiệu lực và trạng thái interface.
Get-NetIPConfiguration
Get-NetAdapter | Select-Object Name, Status, LinkSpeed
~~~

Trường `DHCP Enabled` bằng Yes không tự chứng minh lần thuê gần nhất thành công. Kiểm tra `DHCP Server`, `Lease Obtained`, `Lease Expires`, địa chỉ đang có và trạng thái link.

Các sự kiện Windows DHCP client có thể nằm trong **Event Viewer → Applications and Services Logs → Microsoft → Windows → DHCP-Client**, nhánh Admin hoặc Operational tùy phiên bản. Khi nhánh tồn tại và được phép đọc:

~~~powershell
Get-WinEvent -LogName 'Microsoft-Windows-Dhcp-Client/Admin' -MaxEvents 30 |
  Select-Object TimeCreated, Id, LevelDisplayName, Message
~~~

Đọc thông điệp đầy đủ và thời điểm; Event ID có thể khác theo phiên bản. Tìm renew thất bại, NAK, xung đột địa chỉ, lỗi adapter và các lần cấp phát thành công.

**Không chạy ngay** `ipconfig /release` / `ipconfig /renew`: đây là thao tác thay đổi, có thể làm mất kết nối VPN, RDP, SSH hoặc gián đoạn người dùng. Chỉ tiến hành khi đã thu baseline, có quyền, điểm truy cập phục hồi và một mục tiêu phép thử rõ ràng.

### 4.1. Nhận diện 169.254.x.x

Một địa chỉ IPv4 trong `169.254.0.0/16` thường là cấu hình **link-local** khi không có địa chỉ IPv4 DHCP phù hợp (ví dụ APIPA trên Windows). Nó cho biết client chưa dùng được địa chỉ DHCP mong đợi tại thời điểm quan sát, nhưng có nhiều nguyên nhân:

- Adapter không có link hoặc Wi-Fi chưa xác thực xong.
- Cổng switch sai VLAN; không chuyển được gói broadcast.
- DHCP relay/SVI không chuyển tiếp Discover.
- Server hết pool, policy từ chối hoặc ACK/Offer thất lạc.
- Client DHCP service, driver hoặc cấu hình local gặp lỗi.

Vì vậy, hãy đối chiếu trạng thái link, VLAN, packet capture và log relay/server trước khi kết luận “server DHCP down”.

## 5. Lấy dữ liệu trên Linux

### 5.1. Interface được NetworkManager quản lý

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
ip -br link
ip -4 address
ip -4 route

# Thay enp3s0 bằng interface thật đang lỗi.
nmcli device show enp3s0
nmcli -f DHCP4.OPTION device show enp3s0

journalctl -u NetworkManager --since "2026-12-08 02:00:00 UTC" \
  --until "2026-12-08 03:00:00 UTC"
~~~

Thông tin DHCP4.OPTION phụ thuộc NetworkManager, phiên bản và trạng thái thực của lease. Nếu interface không do NetworkManager quản lý, kết quả không đủ để nói “không có DHCP”.

### 5.2. Interface dùng systemd-networkd

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
ip -4 address show dev enp3s0
ip -4 route
networkctl status enp3s0
journalctl -u systemd-networkd --since "2026-12-08 02:00:00 UTC"
~~~

Hệ Linux có thể dùng `dhclient`, `dhcpcd`, NetworkManager, systemd-networkd hoặc plugin riêng. File lease và tên trường phụ thuộc phần mềm; không dùng đường dẫn file lease của một distro làm giả định cho mọi máy. VM/container có thể có IP do host/bridge/orchestrator cấp mà DHCP không chạy bên trong network namespace đang kiểm tra.

### 5.3. Các lệnh thay đổi cần tránh ở bước điều tra đầu

- `dhclient -r` có thể release địa chỉ và ảnh hưởng luồng mạng hiện tại.
- Tắt/mở interface, khởi động lại NetworkManager/systemd-networkd hoặc thay profile có thể xóa dấu vết trạng thái.
- Đổi gateway, VLAN hay DNS trực tiếp trên client có thể làm khác tuyến kiểm tra và che nguyên nhân.
- Xóa lease database, khởi động lại DHCP server, đổi lease duration có thể ảnh hưởng nhiều client.

Chỉ dùng các thao tác này trong phép thử có chủ đích, được phép, đã ghi baseline và có cách phục hồi.

## 6. Packet capture: tìm gói nào mất ở đoạn nào

### 6.1. Chọn điểm capture

~~~text
Client A               Switch/VLAN         DHCP relay            DHCP server
   |--- Discover ---------->|----------------->|---------------------->|
   |<-- Offer --------------|<-----------------|<----------------------|
   |--- Request ----------->|----------------->|---------------------->|
   |<-- ACK ----------------|<-----------------|<----------------------|
   |                        |                  |                       |
Client capture        Port/VLAN log       giaddr/Option82       Pool/server log
~~~

- **Client capture:** client có gửi Discover/Request và nhận Offer/ACK/NAK hay không?
- **Relay/SVI log hoặc capture:** broadcast tới đúng VLAN, relay tạo thông điệp có `giaddr` đúng, chuyển qua tuyến nào, có nhận phản hồi không?
- **Server log:** server nhận yêu cầu nào, chọn scope nào, có pool trống, policy chặn, log ACK/NAK hay failover thay đổi không?

Nếu server ghi “ACK sent” mà client vẫn chưa có IP, chưa được kết luận client hỏng. Cần kiểm tra ACK có đi đến relay và tới client không, client có từ chối địa chỉ do conflict/driver/stack hay không.

### 6.2. Lệnh đọc gói có giới hạn

Ví dụ trên Linux, chỉ sau khi xác định đúng interface và được phép capture:

~~~bash
# Trong tối đa 20 giây hoặc 80 gói DHCPv4; không chủ động renew.
sudo timeout 20 tcpdump -ni enp3s0 -s 320 -c 80 -vv \
  'udp and (port 67 or port 68)'
~~~

Trong Wireshark, có thể lọc hiển thị với `dhcp` (tùy phiên bản cũ có thể dùng `bootp`) hoặc lọc UDP port 67/68. Khi phân tích giữ **xid, message type, client MAC/identifier, server identifier, requested IP, yiaddr, lease time, giaddr, option 82** và timestamp.

**Không thấy gói trong 20 giây không chứng minh giao thức không hoạt động:** client đang BOUND có thể chưa tới thời điểm renew. Nếu phải tái hiện có chủ đích, cần kế hoạch giảm tác động và tránh release/renew trên máy điều hành từ xa không có kênh truy cập dự phòng.

Gói DHCP mang MAC, hostname, client identifier, vendor option và thông tin mạng nội bộ; cần hạn chế thời gian/độ dài capture và bảo vệ file pcap/log theo quy trình.

### 6.3. Ví dụ DORA trong gói

~~~text
02:00:00.000 Client  0.0.0.0:68 → 255.255.255.255:67
              DISCOVER xid=0x7b19, chaddr=02:00:00:00:20:51
02:00:00.012 Server/Relay → Client
              OFFER xid=0x7b19, yiaddr=192.168.20.51,
              server-id=192.168.100.10, lease=28800s
02:00:00.020 Client → broadcast
              REQUEST xid=0x7b19, requested-ip=192.168.20.51
02:00:00.032 Server/Relay → Client
              ACK xid=0x7b19, yiaddr=192.168.20.51,
              mask=255.255.255.0, gateway=192.168.20.1,
              DNS=192.168.100.53, lease=28800s
~~~

Đây là **dữ liệu minh họa**, không phải capture thật. Nếu ACK được client chấp nhận và địa chỉ xuất hiện trong OS, quá trình thuê đã có bằng chứng thành công cho giao dịch đó. Nhưng kết quả này chưa xác nhận IP route, DNS, TCP, TLS hay HTTP.

### 6.4. Bảng suy luận khi thiếu gói

| Bằng chứng tại điểm đo | Các giả thuyết cạnh tranh | Phép thử tiếp |
| --- | --- | --- |
| Client không phát Discover trong giao dịch mới | Client DHCP không chạy, NIC sai, interface chưa có link hoặc capture sai | Xem driver, DHCP client log, link, adapter/namespace |
| Client phát Discover, không thấy Offer | VLAN/relay không chuyển, server không nhận, pool/policy lỗi, Offer không về | So client–relay–server cùng xid |
| Server thấy Discover và phát Offer, client không thấy | Relay, ACL, snooping, broadcast flag, đường hồi | Bắt gói gần relay và client |
| Client nhận Offer nhưng không Request | Chọn Offer khác, state change, client từ chối option | Xem nhiều Offer và client log |
| Client Request nhưng không ACK | Server NAK, Request thất lạc, ACK bị lọc | Kiểm tra server log, NAK và đường ACK |
| ACK tới client nhưng OS không dùng IP | Xung đột địa chỉ, client stack/driver, thay trạng thái interface | Log DHCP client, ARP conflict/DECLINE |
| ACK và IP hợp lệ nhưng không có Internet | Gateway, DNS, route, firewall hay dịch vụ phía sau | Đo theo từng tầng từ IP tới HTTP |

Không suy từ một cột trong bảng thành kết luận nguyên nhân duy nhất; luôn có nhiều khả năng cùng giải thích một hiện tượng.

## 7. DHCP relay, VLAN và address pool

### 7.1. Relay và `giaddr`

Broadcast DHCPDISCOVER thông thường **không tự vượt qua router**. Nếu server nằm ngoài subnet client, relay trên SVI/router sẽ chuyển tiếp yêu cầu và thường đặt địa chỉ `giaddr` để server nhận diện subnet thích hợp.

Điểm cần kiểm tra:

1. Cổng/SSID thuộc đúng VLAN; interface SVI/relay của VLAN đó đang hoạt động.
2. Cấu hình relay/`ip helper` trỏ đúng DHCP server được phép, đường tới server và đường trả về hoạt động.
3. Firewall/ACL cho phép lưu lượng DHCP trên đúng các đoạn truyền; DHCP snooping không chặn phản hồi hợp lệ.
4. `giaddr` và Option 82 (nếu dùng) khiến server chọn đúng scope và policy.
5. DHCP scope tương ứng đang bật, còn pool, reservation/exclusion và không xung đột.
6. Server HA/failover có trạng thái hợp lệ, lease DB và chính sách cấp phát không lệch.

**Một VLAN cấp được địa chỉ còn VLAN khác không cấp được** làm tăng ưu tiên điều tra relay/SVI/scope/policy của VLAN lỗi. Chưa có căn cứ restart server DHCP chung.

### 7.2. Hết pool và IP conflict

Khi pool hết địa chỉ khả dụng, client mới có thể không nhận Offer, trong khi client có lease hiện tại tiếp tục hoạt động. Xem kích thước scope, địa chỉ đang thuê, reservation/exclusion, conflict, thời hạn lease và các client ID mới liên tục xuất hiện.

Nếu client phát hiện địa chỉ trùng, một số triển khai sẽ phát DHCPDECLINE hoặc ghi log conflict. Cần đối chiếu địa chỉ và MAC với thiết bị đang giữ IP, DHCP lease DB và packet capture ARP. **Không xóa hàng loạt lease** để “giải phóng IP”: có thể gây cấp trùng và mất dấu bằng chứng.

### 7.3. Hai DHCP server trả cấu hình khác nhau

Có nhiều DHCPOFFER không tự chứng minh rogue DHCP: mạng có thể triển khai server dự phòng hoặc phân phối có chủ đích. Nếu hai Offer cấp gateway/DNS khác nhau, đọc Option 54, source MAC/IP, relay info, scope và danh sách server được phép. DHCP snooping, ACL hoặc chính sách HA có thể góp phần ngăn server lạ; không tắt cơ chế bảo vệ theo phỏng đoán.

## 8. Đặc điểm của DHCPv6 và Router Advertisement

**DHCPv6** sử dụng UDP port **546** phía client, **547** phía server/relay. Chu trình cấp địa chỉ phổ biến khác DHCPv4:

~~~text
DHCPv6 client                     DHCPv6 server
    |--- SOLICIT ---------------------->|
    |<---------------- ADVERTISE -------|
    |--- REQUEST --------------------->|
    |<------------------- REPLY --------|
    |--- RENEW ----------------------->|
    |<------------------- REPLY --------|
    |--- REBIND nếu cần -------------->|
~~~

Có trường hợp hỗ trợ Rapid Commit với `SOLICIT → REPLY`. DHCPv6 dùng định danh kiểu **DUID/IAID**; các tham số T1/T2, preferred lifetime và valid lifetime của địa chỉ IPv6 khác các option DHCPv4, không nên áp tỷ lệ và định nghĩa DHCPv4 một cách máy móc.

**IPv6 default router thường đến từ Router Advertisement (RA)**, không phải từ DHCPv6 theo cách DHCPv4 cấp Option 3. Client có thể tự tạo địa chỉ bằng **SLAAC**, lấy cấu hình từ DHCPv6 hoặc kết hợp. DNS có thể đến từ RDNSS trong RA hoặc DHCPv6; hành vi tùy OS và cấu hình.

Nếu máy có `fe80::/10` link-local nhưng thiếu IPv6 global/ULA như thiết kế, xem RA, prefix, DHCPv6 và chính sách ICMPv6. Nếu có địa chỉ nhưng thiếu default route, kiểm tra **RA và route** thay vì tìm Option Router của DHCPv4 trong DHCPv6.

Linux:

~~~bash
ip -6 address
ip -6 route
ip -6 neigh
~~~

Windows PowerShell:

~~~powershell
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
Get-DnsClientServerAddress -AddressFamily IPv6
~~~

Capture với giới hạn:

~~~bash
sudo timeout 20 tcpdump -ni enp3s0 -c 80 -s 320 \
  'icmp6 or (udp and (port 546 or port 547))'
~~~

Không chặn toàn bộ ICMPv6 hoặc RA để “buộc DHCPv6 cấp gateway”; ND và đường IPv6 cần các bản tin ICMPv6 thiết yếu.

## 9. Quy trình khoanh vùng ít tác động

**Bước 1 — Xác nhận tình huống.** Ghi client, MAC/client ID, link, interface, VLAN/SSID, thời gian UTC, IP hiện tại, DHCP enabled, lease obtained/expires và phạm vi ảnh hưởng. Nhìn xem các máy cùng VLAN hay chỉ một adapter gặp lỗi.

**Bước 2 — Lưu bằng chứng trước khi thay.** Lưu kết quả cấu hình, log DHCP client, log relay/server, số lease khả dụng và sự kiện gần thời điểm lỗi. Không release/renew hoặc restart để “làm mới”.

**Bước 3 — Dựng timeline lease.** Từ ACK và duration, tính T1/T2/expiration; xem tại mỗi mốc client có REQUEST và có ACK/NAK không. Nếu mất kết nối trước T1, không nên coi lease expiry là nguyên nhân ưu tiên mà chưa xem Wi-Fi/VLAN/DNS/TCP.

**Bước 4 — Chọn đúng điểm bắt gói.** Nếu thiếu ACK tại client, so gói cùng xid ở relay/server. Nếu không có Discover, xem interface và DHCP client; nếu server không có Offer, xem pool/policy và đường request.

**Bước 5 — Xác minh cấu hình sau lease.** Nếu client có ACK, kiểm tra IP/prefix/gateway/DNS thật, next-hop/route, DNS query, TCP tới dịch vụ và TLS/HTTP. Không sửa DHCP scope khi lỗi nằm ở chứng chỉ TLS hoặc ứng dụng trả 503.

**Bước 6 — Can thiệp có kiểm soát nếu cần.** Khi bằng chứng chỉ tới scope/relay/firewall/policy, ghi cấu hình cũ, thiết bị ảnh hưởng, điều kiện thành công và rollback. Thử trên canary phù hợp khi có thể, kiểm tra renew và nguy cơ IP conflict, rồi mới mở rộng.

## 10. Tình huống thực hành

### Tình huống A — Client có 169.254.x.x

**Quan sát:** laptop có link up, nhận `169.254.33.77/16` thay vì `192.168.20.x/24`. Cả ba laptop cùng VLAN 20 cũng gặp lỗi, VLAN 10 vẫn hoạt động.

**Giả thuyết ưu tiên:** relay/SVI/scope hoặc chính sách trên đường VLAN 20 hơn lỗi đơn lẻ của một client. **Phép đo tiếp:** xem Discover tại các client, relay log của SVI 20, `giaddr`, ACL/snooping và pool VLAN 20. Không kết luận server chung hỏng nếu chưa xem gói đến server.

### Tình huống B — Lease 8 giờ, mất kết nối đúng lúc hết hạn

~~~text
08:00 UTC — DHCPACK, lease 8h
12:00 UTC — client REQUEST unicast, không ACK
15:00 UTC — client REQUEST broadcast, không ACK
16:00 UTC — lease hết hạn, client dừng sử dụng IP thuê
~~~

**Quan sát:** các lần gia hạn đã xảy ra nhưng không có ACK ở phía client. **Giả thuyết:** server không nhận REQUEST, relay/route/ACL chặn một hoặc cả hai hướng, hoặc server không xử lý được. **Bước tiếp:** so cùng client ID, địa chỉ server identifier và thời gian tại client/relay/server; kiểm tra đường unicast và broadcast. Tăng lease time có thể trì hoãn triệu chứng, chưa sửa được nguyên nhân.

### Tình huống C — Chuyển VLAN rồi nhận DHCPNAK

Máy trước đó dùng `192.168.10.50/24` thuộc VLAN 10. Sau khi sang VLAN 20, client thử xác nhận địa chỉ cũ và server phản hồi NAK; tiếp đó client DORA lấy `192.168.20.50/24` với gateway mới.

**Diễn giải:** NAK có thể là **đúng thiết kế** khi địa chỉ cũ không còn phù hợp. Không ghi “server bị lỗi” chỉ vì có NAK. Nếu vẫn không truy cập được dịch vụ, kiểm tra VLAN 20, gateway, DNS và policy.

### Tình huống D — Đã có IP nhưng DNS không hoạt động

DHCPACK cấp:

~~~text
IPv4: 192.168.40.25/24
Gateway: 192.168.40.1
DNS: 192.168.90.53
Lease time: 28800 seconds
~~~

Client truy cập dịch vụ theo IP được nhưng không truy cập theo hostname. **Giả thuyết cạnh tranh:** DNS option sai, resolver không reachable, tên không nằm trong zone hoặc resolver bị VPN/policy ghi đè. **Phép thử:** so Option 6 trong ACK với resolver OS dùng, kiểm tra route và truy vấn DNS tới resolver, rồi mới cân nhắc sửa scope.

### Tình huống E — Offer tới server nhưng không tới client

Server ghi DHCPOFFER với `yiaddr=192.168.50.65`; capture phía client không thấy Offer. **Chưa kết luận:** client DHCP hỏng. Cần xem luồng qua relay/switch, DHCP snooping trusted port, broadcast flags, MAC đích và VLAN chính xác.

### Tình huống F — Có hai server trả Offer khác nhau

Server A đề xuất gateway `192.168.60.1`, server B đề xuất `192.168.99.1`. Client chọn B. **Điều đã thấy:** hai offer khác nhau và một offer được chọn. **Chưa xác định:** B có phải rogue DHCP hay server dự phòng cấu hình sai. Xác minh danh sách server hợp lệ, Option 54, relay information, scope/policy và log quản trị trước khi tắt server hoặc thay switch security policy.

## 11. Mẫu nhật ký chẩn đoán DHCP

~~~text
Incident ID / người ghi:
Thời gian UTC, thời gian triệu chứng:
Client ID / MAC / OS / adapter (bảo vệ thông tin định danh):
VLAN / SSID / switch port / trạng thái link:
IP/prefix đang dùng, nguồn địa chỉ, gateway, DNS:
DHCP Enabled / DHCP server identifier:
Lease Obtained / Lease Expires / duration:
T1 và T2 theo ACK hoặc giá trị mặc định đã ghi rõ:
Lỗi gốc, message client log:
Discover xid / Offer xid / Request xid / ACK/NAK:
Requested IP / yiaddr / giaddr / Option 82 nếu có:
Điểm capture, khoảng thời gian và các gói nhìn thấy:
Log relay: received/forwarded/dropped và policy:
Log server: scope, free pool, lease, reservation, failover:
Quan sát E1/E2/E3 cùng timestamp:
Giả thuyết H1/H2 và bằng chứng phản bác:
Phép thử kế tiếp ít tác động nhất:
Thay đổi đã thực hiện / rollback / đối chứng sau thay đổi:
Kết luận và giới hạn:
~~~

Ví dụ kết luận đúng mức:

> Client A hết lease lúc 16:00 UTC. Packet capture phía client ghi nhận DHCPREQUEST ở T1 và T2 nhưng không có DHCPACK. Hiện chưa đủ bằng chứng xác định DHCP server không xử lý; cần đối chiếu cùng client ID và thời điểm tại relay/server để biết REQUEST hoặc ACK đã dừng ở đoạn nào.

Không ghi “DHCP server down” chỉ từ triệu chứng 169.254.x.x hoặc một renew timeout. Một máy có ACK cũng chưa chứng minh mọi VLAN được cấp đúng.

## 12. Bài tập tự đánh giá có đáp án

### Bài 1 — Tính mốc gia hạn

DHCPACK lúc **09:00 UTC**, lease **12 giờ**, không có T1/T2 trong ACK. Các mốc dự kiến?

**Đáp án:** T1 = 6 giờ, vào **15:00 UTC**; T2 = 10,5 giờ, vào **19:30 UTC**; lease hết vào **21:00 UTC**. Nếu có ACK gia hạn mới, lịch tính lại theo lease mới.

### Bài 2 — Offer có nghĩa là cấp phát hoàn tất?

Server log đã gửi Offer nhưng client không có IP. Bạn kết luận gì?

**Đáp án:** Offer cho biết server đề xuất địa chỉ; chưa có bằng chứng client nhận/chọn Offer và ACK. Cần packet capture cùng xid, client identifier tại hai đầu và log Request/ACK/NAK.

### Bài 3 — Không thấy REQUEST broadcast ở T1

Một kỹ thuật viên chỉ lọc broadcast, không thấy REQUEST tại T1. Client có chắc không renew?

**Đáp án:** không. Trong RENEWING, REQUEST thường **unicast** tới server ban đầu. Bắt UDP 67/68 cho cả hai kiểu truyền và xem log client/server.

### Bài 4 — DHCPNAK sau chuyển VLAN

Client đổi VLAN, xin dùng địa chỉ cũ và bị NAK, sau đó DORA thành công ở subnet mới. DHCPNAK có chứng minh lỗi server?

**Đáp án:** không. NAK có thể là phản hồi hợp lệ khi địa chỉ cũ không còn thuộc subnet thích hợp. Kiểm tra gateway/DNS/policy mới nếu vẫn mất truy cập.

### Bài 5 — Hết pool

Server thông báo scope hết IP. Có nên xóa mọi lease rồi restart DHCP server?

**Đáp án:** chưa. Xem lease còn hiệu lực, reservation, exclusion, conflict, số client và scope design. Xóa lease có nguy cơ cấp trùng và xóa bằng chứng; thay đổi pool/lease cần kế hoạch.

### Bài 6 — IPv6 có địa chỉ nhưng không có default route

Client nhận IPv6 qua DHCPv6 nhưng không có IPv6 default gateway. Cần xem gì?

**Đáp án:** kiểm tra **Router Advertisement**, router lifetime, IPv6 route và ICMPv6 policy. DHCPv6 không cung cấp default router theo mô hình Option 3 của DHCPv4.

### Bài 7 — Một VLAN lỗi

DHCP hoạt động cho VLAN 10 nhưng VLAN 30 liên tục không có Offer. Bước đầu nào hiệu quả hơn restart server?

**Đáp án:** đọc VLAN/SVI/relay, helper, `giaddr`, ACL/snooping và scope của VLAN 30; so Discover tại client với log relay/server. Server có thể vẫn khỏe và chỉ đường chuyển tiếp của VLAN 30 gặp sự cố.

## 13. Checklist chẩn đoán trước khi đổi cấu hình

- [ ] Đã xác định client/interface/VLAN đúng và phạm vi ảnh hưởng theo thời điểm UTC.
- [ ] Đã lưu link state, DHCP enabled, IP/prefix, gateway, DNS, server identifier và lease time.
- [ ] Đã phân biệt DHCPv4, static IPv4, link-local IPv4 và các cơ chế IPv6.
- [ ] Đã hiểu DORA, NAK/DECLINE và các dạng DHCPREQUEST theo trạng thái.
- [ ] Đã tính T1/T2/expiration từ ACK, không nhầm T1 với thời điểm IP hết hạn.
- [ ] Đã ghép packet theo xid/client ID qua client, relay và DHCP server khi cần.
- [ ] Đã kiểm tra VLAN, relay/giaddr/Option 82, ACL/DHCP snooping và server pool/policy.
- [ ] Đã kiểm tra tình trạng HA/failover, reservation/lease conflict hoặc server lạ nếu có dấu hiệu.
- [ ] Với IPv6, đã kiểm tra RA/SLAAC/DHCPv6 và UDP 546/547, không nhầm default router của RA với DHCPv6.
- [ ] Chưa release/renew, restart hoặc đổi scope/lease toàn mạng trước khi lưu bằng chứng.
- [ ] Sau khi có IP, đã kiểm tra riêng route, DNS, TCP, TLS và HTTP nếu triệu chứng còn tồn tại.
- [ ] Kết luận nêu rõ **đã đo được gì, chưa chứng minh điều gì và cần phép thử nào tiếp**.

**Thông điệp cốt lõi:** DHCP là một chu trình cấp phát **và duy trì lease**, không chỉ một lần nhận IP. Khi nắm DORA, T1/T2, cơ chế RENEWING/REBINDING và đường đi client–relay–server, bạn có thể khoanh vùng đúng packet bị thiếu và phân biệt lỗi DHCP với lỗi mạng/tên miền/ứng dụng. Bằng chứng, thời gian và phép thử có kiểm soát đáng tin cậy hơn việc tăng lease hoặc restart theo phỏng đoán.

