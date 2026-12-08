# Đối chiếu lỗi roaming với thời điểm ứng dụng mất kết nối

Một nhân viên đi từ phòng họp sang hành lang, điện thoại vẫn hiển thị Wi-Fi nhưng cuộc gọi trực tuyến bị gián đoạn. Hệ thống WLAN ghi cùng thời điểm thiết bị chuyển từ access point (AP) này sang AP khác. **Roaming có gây rớt cuộc gọi không?** Hay radio đã kém trước khi client chuyển AP, hoặc ứng dụng lỗi do VPN, DHCP, routing, TCP/QUIC hay server? Hai sự kiện gần nhau chỉ tạo **tương quan thời gian**; để xác nhận nguyên nhân phải biết chính xác thời điểm mất lưu lượng, các bước xác thực và cách ứng dụng phát hiện timeout.

Bài thuộc chương **Kết nối Wi-Fi** của module **NETWORK_TROUBLESHOOTING**. Nội dung rèn quy trình xác định triệu chứng/phạm vi ảnh hưởng, thu thập số đo Wi-Fi và log, phân tích gói tin, rồi đối chiếu DNS, IP, routing, TCP, TLS và HTTP để khoanh vùng sự cố **trước khi đổi cấu hình theo phỏng đoán**. Tên SSID, BSSID, IP và log trong bài là **ví dụ giả lập**, không phải dữ liệu từ hạ tầng thật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt roaming, mất association, xác thực lại, đổi IP/VLAN và mất phiên ứng dụng.
2. Giải thích sự kiện chuyển BSSID, vai trò và giới hạn của 802.11k/v/r trong quá trình roaming.
3. Thu thập timeline từ máy khách, AP/controller, RADIUS, gateway/VPN và ứng dụng; quy đổi múi giờ và kiểm tra độ lệch đồng hồ.
4. Nhận biết bằng chứng roaming làm gián đoạn traffic, hoặc roaming chỉ tình cờ xuất hiện gần lúc ứng dụng lỗi.
5. Chọn phép thử đối chứng, ghi mức độ chắc chắn và xác minh lại trải nghiệm ứng dụng sau khi khắc phục.

## 2. Hiểu đúng các lớp trạng thái

### 2.1. SSID và BSSID không giống nhau

**SSID** là tên mạng Wi-Fi, ví dụ `Corp-WiFi`. **BSSID** định danh một basic service set, thường được biểu diễn bằng địa chỉ MAC; một SSID có thể được nhiều AP/radio phát với nhiều BSSID khác nhau. BSSID thay đổi có thể là chuyển AP vật lý, chuyển radio hoặc chuyển BSS trên cùng phần cứng; cần đối chiếu inventory/controller trước khi kết luận vị trí thiết bị.

```text
SSID Corp-WiFi
    AP-A | BSSID 02:11:22:33:44:01 | 5 GHz, channel 36
    AP-B | BSSID 02:11:22:33:44:02 | 5 GHz, channel 44

Laptop ban đầu nối BSSID 02:11:22:33:44:01
  Đi dọc hành lang
Laptop chuyển sang BSSID 02:11:22:33:44:02
```

Một client có thể dùng **private/randomized MAC** khác MAC của card in trên nhãn. Các thiết bị có Wi-Fi 7 Multi-Link Operation (MLO) có thể có nhiều link trong một kết nối, vì vậy phải xem khả năng và cách báo sự kiện của client/controller thay vì máy móc coi mọi thay đổi BSSID là mất hẳn radio. Phần thực hành tập trung tình huống một link phổ biến.

### 2.2. Roaming, mất kết nối Wi-Fi và đứt ứng dụng

| Sự kiện | Ý nghĩa | Chưa thể kết luận |
|---|---|---|
| **Roaming/reassociation** | Client chọn hoặc chuyển sang BSSID khác | Ứng dụng có mất phiên hay không |
| **Disassociation/deauthentication** | Trạng thái liên kết hoặc xác thực Wi-Fi bị kết thúc | AP chủ động đuổi client hay client tự rời |
| **802.1X/EAP/FT thành công** | Khâu bảo mật của WLAN hoàn tất theo cấu hình | DHCP/IP, route, DNS và VPN đang ổn |
| **IP/gateway đổi** | Client chuyển cấu hình/miền mạng | Radio có mất quá lâu hay không |
| **Ứng dụng báo timeout/reset** | Một luồng hoặc phiên của ứng dụng không còn đáp ứng kỳ vọng | Wi-Fi là nguyên nhân; có thể backend/proxy/VPN |

**Roaming** thường là quyết định từ phía client. AP/controller có thể cung cấp thông tin, chính sách hoặc đề nghị chuyển, nhưng không mặc định client phải tuân theo. Chuyển BSSID có thể diễn ra đủ nhanh để người dùng không nhận thấy gì. Ngược lại, máy giữ nguyên BSSID vẫn có thể bị nhiễu vô tuyến, nghẽn airtime, lỗi uplink AP hoặc backend.

### 2.3. Roaming lớp 2 và thay đổi đường lớp 3

**Roaming lớp 2** giữa các AP trong cùng miền VLAN/subnet thường giữ IP nguồn, gateway và phiên TCP/UDP. Trong thời gian chuyển, frame có thể bị tạm ngắt do quét kênh, xác thực, trao đổi khóa hoặc cập nhật đường chuyển tiếp.

Nếu mạng chuyển sang **VLAN/subnet khác**, client có thể cần DHCP, IP/gateway mới, route/VPN hoặc NAT state mới. Một số hệ thống controller dùng mobility anchor/tunnel để giữ IP dù AP nằm ở các uplink khác nhau. Vì thế không có quy tắc “đổi AP chắc chắn đổi IP”; cũng không được coi “giữ nguyên IP” là bằng chứng chưa từng roaming.

Ứng dụng có thể mất kết nối vì 300 ms gián đoạn nếu timeout quá gắt, hoặc vẫn hoạt động sau vài giây nhờ TCP retransmission, QUIC recovery, jitter buffer và logic reconnect. Phải đọc chính ngưỡng timeout và hành vi ứng dụng; **không tồn tại một ngưỡng roaming an toàn chung cho tất cả dịch vụ**.

## 3. Quá trình chuyển AP và cơ chế hỗ trợ

Một trình tự khái quát, thay đổi theo bảo mật và thiết kế WLAN:

```text
Client đang trao đổi dữ liệu qua AP-A
             |
RSSI/SNR suy giảm, retry/load tăng hoặc chính sách chọn BSS khác
             |
Tìm/đánh giá AP-B (có thể đã biết từ 802.11k/v)
             |
Authentication / reassociation với AP-B
             |
Hoàn tất khóa bảo mật, cập nhật forwarding/controller
             |
Kiểm chứng IP, gateway, route, VPN vẫn hoạt động
             |
Ứng dụng tiếp tục hoặc phải reconnect
```

Một số bước quét/xác thực có thể diễn ra trước khi client ngừng sử dụng AP cũ. Vì thế **thời lượng từ log bắt đầu roam đến log hoàn tất không đồng nghĩa chính xác thời lượng mất gói ứng dụng**.

### 3.1. 802.11k, 802.11v và 802.11r

| Chuẩn/tính năng | Vai trò chính | Điều không được suy ra |
|---|---|---|
| **802.11k** | Cung cấp đo lường/neighbor report, giúp client biết AP ứng viên | Không ép client chuyển hay bảo đảm scan nhanh |
| **802.11v BSS Transition Management (BTM)** | AP/controller có thể đề xuất BSSID khác | BTM request không chứng minh client đã roam |
| **802.11r Fast BSS Transition (FT)** | Giảm phần trao đổi khóa/xác thực khi chuyển BSS có hỗ trợ | Không chữa nhiễu RF, sai VLAN, DHCP, VPN, route hay timeout backend |

Mạng **WPA2/WPA3-Enterprise** có thể sử dụng 802.1X/EAP, RADIUS, PMK caching hoặc cơ chế FT tùy thiết kế; không phải mỗi roam đều thực hiện EAP đầy đủ. Mạng Personal cũng có quy trình bảo mật cần hoàn thành. Các thiết bị cũ hoặc IoT có thể không tương thích với một số cấu hình FT, nên không bật/tắt `802.11r` hàng loạt chỉ vì thấy ứng dụng rớt trong lúc di chuyển.

### 3.2. Những thời điểm cần phân biệt

- `T_radio_degraded`: chất lượng tín hiệu/airtime bắt đầu suy giảm.
- `T_last_good_packet`: lưu lượng ứng dụng hoặc probe gần nhất còn được xác nhận.
- `T_roam_start`: mốc hệ thống phát hiện/bắt đầu chuyển BSS.
- `T_assoc_complete`: association/keys hoàn tất theo log.
- `T_first_good_packet`: lưu lượng trở lại ở điểm quan sát.
- `T_app_error`: ứng dụng ghi lỗi/timeout.
- `T_app_recovered`: người dùng sử dụng được chức năng thực tế trở lại.

Những mốc này **không nhất thiết trùng nhau**. Ví dụ heartbeat WebSocket có thể báo timeout lúc 09:15:05 dù packet đầu tiên đã mất từ 09:15:00. Phân biệt thời điểm **lỗi xảy ra**, thời điểm **bị phát hiện**, và thời điểm **được ghi log**.

## 4. Thu thập bốn nguồn bằng chứng

| Nguồn | Thông tin nên lưu | Câu hỏi giúp trả lời |
|---|---|---|
| **Client/driver** | SSID, BSSID cũ/mới, kênh, RSSI/SNR nếu có, roam/disconnect, driver version | Thực sự đổi BSSID hay mất link? |
| **AP/controller/RADIUS** | Association/reassociation, deauth reason, EAP/FT, RADIUS latency, retry, BTM, VLAN | Gián đoạn ở radio, bảo mật hay forwarding? |
| **IP/gateway/DHCP/VPN** | IP trước/sau, subnet, gateway, ARP/NDP, route, DHCP lease, VPN renegotiation | Chuyển AP có làm thay đổi đường IP hoặc tunnel? |
| **Ứng dụng và lưu lượng** | TCP retransmit, UDP/QUIC loss, WebSocket timeout, call jitter, HTTP, backend log | Người dùng mất chức năng vào lúc nào và vì điều gì? |

### 4.1. Đồng bộ mốc thời gian

Dùng timestamp có **ngày và múi giờ**, ví dụ `2026-12-08T09:15:04.250+07:00`. Controller có thể lưu UTC, Windows hiển thị giờ địa phương, RADIUS dùng múi giờ máy chủ, còn một app ghi thời gian nội bộ. Quy đổi về cùng hệ quy chiếu, kiểm tra NTP/clock skew và độ phân giải của từng nguồn. Nếu đồng hồ lệch 4 giây trong khi downtime chỉ 500 ms thì không thể dựa vào thứ tự log chưa đồng bộ để suy nhân quả.

Lưu ý controller đôi khi ghi thời điểm **nhận event** sau thời điểm frame được truyền; báo lỗi của app cũng có thể được đưa vào log trễ do buffer. Nên giữ raw log và chú giải `timestamp semantics`.

### 4.2. Timeline ví dụ

Dữ liệu minh họa:

| Thời gian (GMT+7) | Nguồn | Sự kiện |
|---|---|---|
| 09:15:00.000 | Client | Đang liên kết AP-A |
| 09:15:00.200 | Packet probe | Gateway bắt đầu không phản hồi |
| 09:15:00.450 | WLAN | Reassociation sang AP-B bắt đầu |
| 09:15:03.200 | WLAN | Xác thực/khóa trên AP-B hoàn tất |
| 09:15:03.450 | Packet probe | Gateway lại phản hồi |
| 09:15:05.100 | App | WebSocket heartbeat timeout |
| 09:15:05.600 | App | Bắt đầu reconnect |

Đây là chuỗi **phù hợp** với giả thuyết mất lưu lượng trong quá trình chuyển AP rồi app báo timeout muộn hơn. Chưa xác định gói mất do RF, 802.1X, chuyển VLAN hay gateway. Với probe cách quãng, khoảng từ phản hồi cuối đến phản hồi đầu chỉ là **cửa sổ quan sát**, không phải phép đo duration chính xác tới mili giây.

## 5. Quy trình khoanh vùng theo giả thuyết

**Bước 1: Chốt triệu chứng.** Ghi rõ ứng dụng nào lỗi (video call, SSH, VPN, WebSocket, API), mã lỗi, thời gian, chỉ khi di chuyển hay cả lúc ngồi yên, một máy hay cùng nhóm driver/SSID/AP. Có lỗi từ mạng Ethernet không? Thay đổi gần đây ở WLAN, RADIUS, DHCP, VPN, firmware hoặc ứng dụng là manh mối, chưa phải nguyên nhân đã chứng minh.

**Bước 2: Chọn đối chứng.** So máy lỗi di chuyển qua vùng AP-A/AP-B với một máy đứng yên cùng dịch vụ, hoặc cùng thiết bị ở vị trí cố định, hoặc thiết bị/driver khác cùng SSID. Ghi khác biệt VPN, DNS, tài khoản, giao thức để tránh so sánh sai điều kiện.

**Bước 3: Thu log không làm xáo trộn lỗi.** Đọc BSSID/SSID, security state, thời điểm mất IP/gateway, client WLAN log và AP/controller. Không khởi động lại adapter, xóa Wi-Fi profile hay thay kênh/AP chỉ vì một dấu hiệu chưa được xác thực.

**Bước 4: Dựng timeline.** Tính thời gian chuyển BSSID, thời gian mất packet, thời gian từ packet mất đến app báo timeout và thời gian app phục hồi. So với cấu hình heartbeat/keepalive thực tế.

**Bước 5: Kiểm theo chặng đầu tiên sai khác.** Từ radio/association → security → AP uplink/VLAN → IP/gateway/DNS/VPN → TCP/QUIC/TLS/HTTP. Thu thêm log/capture tại chặng đó và so đối chứng.

**Bước 6: Xác minh giải pháp.** Nếu đã có bằng chứng đủ để thay RF policy, FT, VLAN mobility, DHCP hoặc app timeout theo quy trình, kiểm thử nhiều lượt roam và các thiết bị khác cùng SSID. Kết quả cần dựa trên **người dùng giữ được phiên hoặc khôi phục đúng kỳ vọng**, không chỉ log “roam success”.


## 6. Windows: kiểm tra BSSID, roaming và log WLAN

Trên máy Windows bị ảnh hưởng, dùng các lệnh đọc sau trong PowerShell/CMD:

```powershell
# SSID, BSSID đang nối, channel, tín hiệu và trạng thái radio
netsh wlan show interfaces

# Tính năng Wi-Fi và chế độ bảo mật driver hỗ trợ
netsh wlan show drivers

# Danh sách BSSID gần đó tại thời điểm đo
netsh wlan show networks mode=bssid

# Địa chỉ IP, gateway, DNS và route
Get-NetIPConfiguration
Get-NetAdapter | Format-Table Name, Status, LinkSpeed
route print
```

`netsh wlan show interfaces` hiển thị **BSSID đang kết nối**, không cho biết lịch sử BSSID trước sự cố. Ghi nhiều mẫu có timestamp hoặc dựa vào log AutoConfig/controller. Trường tín hiệu `Signal` hiển thị phần trăm theo cách hệ thống quy đổi, không được mặc định là RSSI dBm.

### 6.1. Log WLAN-AutoConfig

```powershell
# Lấy tối đa 100 sự kiện gần nhất và thời điểm ghi trên Windows
Get-WinEvent -LogName 'Microsoft-Windows-WLAN-AutoConfig/Operational' -MaxEvents 100 |
  Select-Object TimeCreated, Id, Message
```

Xem nội dung `Message` của các event kết nối, disconnect, association, authentication và reason được driver cung cấp. Đừng chỉ dựa Event ID vì cách ghi giữa OS/driver có thể khác nhau. Log có thể cần quyền đọc hoặc đã bị xoay; thiếu log không chứng minh client không roam.

Lệnh `netsh wlan show wlanreport` có thể **tạo báo cáo HTML** về lịch sử kết nối trên máy. Vì thao tác này ghi file và báo cáo có thể chứa SSID/BSSID nội bộ, chỉ chạy nếu quy trình thu thập của tổ chức cho phép.

### 6.2. Xác nhận gateway và ứng dụng

```powershell
# Gateway và đích giả lập trong tài liệu
ping -n 4 10.20.30.1

# Kiểm tra TCP/443 tới dịch vụ thật, khi DNS hợp lệ
Test-NetConnection -ComputerName app.internal.test -Port 443

# TLS/HTTP thực tế; curl.exe tránh alias cũ của PowerShell
curl.exe -v --connect-timeout 5 --max-time 15 https://app.internal.test/health
```

`ping` chỉ chứng minh các probe ICMP được hồi đáp, không kiểm dịch vụ video/QUIC hay WebSocket. `Test-NetConnection` thành công xác nhận TCP handshake tới điểm cuối trả lời, chưa chứng minh TLS/HTTP. Một lần ping bốn gói có thể bỏ sót gián đoạn vài trăm mili giây.

## 7. Linux: xem BSSID, supplicant và kernel log

Thay `wlan0` bằng interface thật (chẳng hạn `wlp2s0`). Máy có thể quản lý Wi-Fi bằng NetworkManager, iwd hoặc wpa_supplicant; chọn lệnh tương ứng với dịch vụ hiện có.

```bash
# Tần số, BSSID, SSID, tín hiệu và bitrate hiện tại
iw dev wlan0 link

# Mạng xung quanh và thông tin interface (nếu có NetworkManager)
nmcli device status
nmcli device wifi list ifname wlan0

# Địa chỉ, route và neighbor
ip -br addr show dev wlan0
ip route
ip route get 10.20.30.1
ip neigh show dev wlan0
```

Trạng thái `iw dev wlan0 link` sau khi người dùng báo lỗi chỉ là **ảnh chụp tức thời**; có thể client đã trở lại AP-B, trong khi sự kiện lỗi nằm ở AP-A trước đó.

### 7.1. Theo dõi thay đổi Wi-Fi và log

```bash
# Theo dõi sự kiện roaming / kết nối (nếu iw hỗ trợ)
iw event -t

# Cửa sổ log NetworkManager trên máy sử dụng dịch vụ này
journalctl -u NetworkManager --since "2026-12-08 09:10:00" \
  --until "2026-12-08 09:20:00"
```

Nếu dùng iwd, đọc log `journalctl -u iwd`; với wpa_supplicant quản lý như một service, đọc `journalctl -u wpa_supplicant` khi service tồn tại. Log driver có thể nằm trong `journalctl -k`. Tên event và mức chi tiết phụ thuộc driver/distro; đọc timeline theo cùng múi giờ với controller.

Khi wpa_supplicant có control socket:

```bash
# Chỉ xem trạng thái kết nối và bảo mật
wpa_cli -i wlan0 status
```

`wpa_state=COMPLETED` phản ánh trạng thái bảo mật WLAN theo supplicant, **không chứng minh** IP, route hay Internet hoạt động. Sự kiện `CTRL-EVENT-CONNECTED`, `CTRL-EVENT-DISCONNECTED`, `CTRL-EVENT-ASSOC-REJECT` và event EAP/FT (nếu có) giúp xem client đã làm gì. Không restart NetworkManager, xóa profile, flush lease hoặc bật/tắt radio khi chưa lưu bằng chứng, vì thay đổi tạo ra các event mới che triệu chứng ban đầu.

## 8. Controller, AP và RADIUS: xác định bước gây chậm

Client log chỉ mô tả những gì **client nhận thấy**. Phía AP/controller hoặc RADIUS có thể cung cấp thông tin chính xác hơn về association, keying và policy. Mỗi hãng khác nhau về tên trường; không so chỉ số khi chưa rõ định nghĩa.

| Nhóm log | Trường cần lấy | Câu hỏi khoanh vùng |
|---|---|---|
| Association/reassociation | Client ID/MAC, SSID, BSSID, AP trước/sau, success/fail, thời gian | Có thực sự chuyển BSS hay reconnect cùng AP? |
| Security/802.1X/FT | EAP/RADIUS latency, reject, timeout, key cache và FT state | Mất dữ liệu nằm ở xác thực/khóa hay phần khác? |
| Deauth/disassoc | Bên phát, reason code, timestamp, AP/client log | Client chủ động rời hay AP từ chối/chính sách? |
| Steering | BTM request/response, neighbor report, band steering, load | Client đã chấp nhận lời đề nghị của AP chưa? |
| RF | RSSI, SNR, noise, retries, airtime và channel utilization | Chất lượng radio suy giảm trước hay sau roaming? |
| Mobility/data path | VLAN, mobility anchor, IP, AP uplink, DHCP, policy | Association xong nhưng IP vẫn mất đường đi? |

Một số bản ghi `roam time` được tính từ BTM request tới reassociation; số khác đo từ disconnect đến key install. Không coi các số này là **thời gian mất packet** nếu không biết cách đo.

RSSI là công suất tín hiệu nhận tính theo dBm: `-55 dBm` thường mạnh hơn `-75 dBm`, nhưng **RSSI tốt không đảm bảo link tốt**; còn nhiễu, SNR, retry, airtime congestion và uplink. Client có thể thấy tín hiệu khác AP vì radio/antenna hai phía khác nhau.

Reason code trong log deauth/disassoc là **manh mối**, không kết luận ngay “AP chủ động đuổi client”. Client có thể tự rời BSS, driver lỗi, mất sóng hoặc controller áp policy. Cần ghép log hai đầu và xác định bên phát thông điệp.

## 9. Packet capture: quan sát packet thay vì chỉ log kết nối

### 9.1. Vị trí capture quyết định giá trị bằng chứng

| Vị trí | Thấy được | Không đủ để khẳng định |
|---|---|---|
| Client IP interface | TCP retransmit, UDP, DHCP, ARP, ICMP, DNS truyền thống | Các management frame 802.11 như roam, deauth |
| Monitor mode đúng kênh | Frame association, reassociation/deauth, BSSID, một số radio retransmission | Mọi gói ở AP-B nếu AP-B dùng kênh khác |
| AP/controller | RF/association/roaming, client state và policy | Thời điểm app thực sự timeout nếu không có app log |
| AP uplink/switch/gateway | VLAN, ARP/ND, IP/TCP/UDP sau AP | Nguyên nhân vô tuyến trực tiếp |
| Server/proxy | Kết nối và xử lý yêu cầu HTTP/TLS | Client có roam hay không |

Capture ở client thường phản ánh frame sau khi driver đã xử lý Wi-Fi thành Ethernet/IP. Vì vậy **không thấy reassociation trong tcpdump thông thường không có nghĩa là không roaming**. Capture monitor mode cần hỗ trợ phần cứng, đúng kênh, và quyền phù hợp; không nên chặn/đổi kênh hoặc bật monitor mode trên máy sản xuất khi đang sử dụng dịch vụ.

### 9.2. Mẫu lệnh bắt gói có kiểm soát

```bash
# Quan sát các gói tới gateway hoặc cổng dịch vụ, chọn đúng interface
sudo tcpdump -ni wlan0 \
  'arp or icmp or icmp6 or (udp port 53) or (tcp port 443) or (udp port 443)'
```

Bộ lọc trên có thể thu nhiều dữ liệu; trong môi trường thật cần giới hạn theo IP/host, thời gian và quyền thu thập. Tránh thu/chia sẻ payload chứa thông tin cá nhân, cookie, token. HTTP/TLS/QUIC có payload mã hóa; DNS-over-HTTPS hoặc DNS-over-TLS không hiện dưới dạng truy vấn UDP/53 truyền thống.

| Quan sát IP/transport | Giả thuyết ưu tiên | Bằng chứng kế tiếp |
|---|---|---|
| TCP ACK tốt trước roam, nhiều retransmit trong roam, ACK trở lại sau | Mất/chậm dữ liệu trong cửa sổ chuyển BSS | Log RF, EAP/FT và capture AP/gateway |
| IP nguồn đổi sau roam | Chuyển VLAN/subnet hoặc DHCP/mobility tác động tới session | So gateway, lease, VPN và route |
| ARP/NDP gateway không được đáp sau khi đã association với AP-B | VLAN/forwarding/uplink/gateway | Capture phía AP và gateway, policy mobility |
| Gateway phản hồi ICMP nhưng HTTP 503 | Service/proxy/backend đang trả lỗi | Request ID, backend/proxy log |
| UDP/443 đứt trong khi TCP/443 vẫn tốt | Có thể QUIC/NAT/policy khác nhau | QUIC logs và firewall UDP/443 |
| SYN không có SYN-ACK phía client | Client không nhận hồi đáp tại điểm capture | Capture phía đích và kiểm route hai chiều |

### 9.3. Probe gateway có timestamp

Nếu Linux dùng phiên bản ping iputils hỗ trợ tham số sau:

```bash
# Probe gateway 100 lần mỗi 0,2 giây; chỉ dùng khi được phép
ping -D -n -i 0.2 -c 100 10.20.30.1
```

Tùy phiên bản, `-D` in timestamp cho phản hồi nhận được; gói mất không nhất thiết tạo dòng timestamp riêng. Khoảng không nhận phản hồi là **cửa sổ mẫu**, không phải độ dài downtime chính xác nếu khoảng đo lớn. ICMP có thể bị lọc/rate limit; xác nhận qua gói TCP/UDP ứng dụng trước khi kết luận mất đường truyền.


## 10. Bốn tình huống timeline và cách rút kết luận

### 10.1. Tình huống A: gián đoạn đúng cửa sổ reassociation

**Kết quả giả lập, đồng hồ đã quy đổi GMT+7:**

```text
09:15:00.000  Client     Video call đang ổn định trên AP-A
09:15:00.200  Client     Mất phản hồi gateway, TCP/UDP có dấu hiệu ngắt
09:15:00.450  WLAN       Client bắt đầu reassociation AP-A → AP-B
09:15:01.200  RADIUS     EAP/FT còn chờ hoàn tất
09:15:03.200  WLAN       Association và keys với AP-B thành công
09:15:03.450  Client     Gateway trả lời trở lại
09:15:05.100  App        WebSocket heartbeat timeout; cuộc gọi bị rời
09:15:05.600  App        Bắt đầu reconnect
```

Bằng chứng này **phù hợp về thời gian** với giả thuyết chuyển AP hoặc xác thực gây gián đoạn dài hơn ngưỡng chịu đựng của ứng dụng. Tuy nhiên packet đã bắt đầu mất **trước** mốc reassociation, nên RF suy giảm hoặc tắc nghẽn có thể là sự kiện khởi phát, còn roaming là phản ứng để khôi phục. Muốn quy nguyên nhân chính xác, phải so radio retries/SNR và timestamp packet với EAP, controller và capture phía gateway.

Nếu trên ba lượt di chuyển, hai lượt có packet gap 2–3 giây và ứng dụng rớt, nhưng máy đứng yên không lỗi, đây là bằng chứng thực nghiệm có ích. Mẫu vẫn nhỏ; ghi rõ số lượt, điều kiện kiểm soát, sai số thời gian và không coi tương quan đó là chứng minh duy nhất.

### 10.2. Tình huống B: roaming nhanh, đổi IP mới là vấn đề chính

```text
10:02:00.100  WLAN       Roam AP-A → AP-B, hoàn tất khoảng 250 ms
10:02:00.500  Client     Gateway vẫn phản hồi
10:02:01.500  DHCP       Client chuyển IP 10.20.30.25 → 10.20.40.25
10:02:01.700  VPN        Tunnel reconnect do đổi mạng nguồn
10:02:03.000  App        HTTP/2 stream reset, người dùng đăng nhập lại
```

Gián đoạn radio ngắn không giải thích toàn bộ thời gian app mất phiên. Hãy xác nhận **SSID-to-VLAN mapping**, cấu hình mobility anchor/tunnel, DHCP lease, route, firewall và VPN policies trước/sau roam. Có hệ thống chủ động chuyển subnet; chỉ coi là lỗi nếu trái thiết kế hoặc mất phiên vượt kỳ vọng. Việc đổi IP có thể làm đứt kết nối TCP cũ hoặc ép VPN renegotiate, nhưng mức tác động lên QUIC và ứng dụng phụ thuộc cách endpoint/stack xử lý đổi đường.

### 10.3. Tình huống C: ứng dụng lỗi trước khi client roam

```text
14:20:00.000  App        Upstream của dịch vụ bắt đầu trả HTTP 503
14:20:01.000  Client     Ping gateway và TCP/443 tới proxy vẫn có phản hồi
14:20:02.000  WLAN       Roam AP-A → AP-B thành công
14:20:02.300  Client     Không có packet gap rõ tại gateway
14:20:10.000  App        503 tiếp tục với cả client đang đứng yên
```

HTTP 503 xuất hiện **trước roam** và trên nhóm đối chứng. Đó là bằng chứng mạnh hơn cho vấn đề proxy/upstream/ứng dụng. Không đề xuất chỉnh roaming hoặc 802.11r khi chưa có một dấu hiệu WLAN phù hợp với phạm vi lỗi.

### 10.4. Tình huống D: không roam nhưng RF xấu

```text
15:00–15:05   Client     Vẫn kết nối BSSID AP-A
15:02–15:04   AP         Retries và channel utilization tăng mạnh
15:02:10      App        Jitter cao, audio bị đứt quãng
15:03:00      Client     TCP/UDP vẫn truyền, RTT và loss tăng
```

Đây là tình huống **chất lượng vô tuyến** bất thường, chưa phải roaming failure. Xem interference, airtime, hidden-node, channel, công suất, QoS, số client, driver và AP uplink; so với client khác cùng AP và máy cắm Ethernet. Không thể kết luận nguyên nhân chỉ từ một số RSSI.

## 11. Bảng quyết định dựa trên bằng chứng

| Quan sát đã được xác nhận | Giả thuyết ưu tiên | Cần đo gì tiếp? |
|---|---|---|
| BSSID đổi; gap packet trùng EAP/FT chờ lâu | Roam/security/RADIUS hoặc RF | AP/AAA logs, reason code, FT/EAP timing và capture |
| Controller ghi BTM request nhưng client không đổi BSSID | Client từ chối/không hỗ trợ steering hoặc chọn AP khác | BTM response, neighbor report, client capabilities, RF |
| Signal/retries xấu **trước** roaming | Coverage/interference/airtime hoặc sticky-client | RSSI/SNR/retry theo thời gian, đối chứng AP và client |
| Association xong, IP đổi subnet hoặc gateway khác | VLAN mapping/mobility/DHCP/VPN | VLAN/AP policy, lease, route, tunnel log |
| Client giữ IP nhưng ARP/NDP gateway không đáp trên AP-B | AP uplink, VLAN, mobility tunnel hoặc forwarding | Capture AP/gateway, counters, VLAN/ACL |
| Gateway tốt nhưng chỉ TCP/443 tới một server timeout | Routing/ACL/TCP đích hoặc return path | SYN/SYN-ACK hai đầu, firewall log |
| TCP/TLS OK nhưng HTTP 401/403 | Auth/session/token/WAF | Request ID, token expiry, policy và app log |
| Nhiều client trên nhiều AP cùng nhận HTTP 502/503/504 | Proxy/upstream/backend | Gateway/proxy log, upstream health và timeout |
| Chỉ một model client lỗi, cùng AP có model khác hoạt động | Driver/client roaming/security compatibility | OS/driver version, profile, FT mode, thử đối chứng |
| Nhiều client trên một AP mất cùng giây, AP uplink flap | AP/switch/PoE/controller | Uplink counter, syslog switch, PoE alarm |
| Không đổi BSSID nhưng retry/loss tăng trong giờ đông người | RF congestion, airtime, QoS | Channel utilization, AP/client retries, tải |
| Chỉ HTTP/3/QUIC gặp lỗi sau đổi AP | UDP/NAT/QUIC connection migration hoặc app | QUIC logs, UDP 443 policy, IP trước/sau |

Bảng gợi ý **phép thử tiếp theo**. Một mạng có thể đồng thời có nhiều vấn đề; cần nêu bằng chứng đã loại trừ các khả năng khác thay vì ép mỗi triệu chứng vào đúng một nguyên nhân.

## 12. Các lỗi suy luận phổ biến

1. **“Có biểu tượng Wi-Fi là có Internet.”** Association chỉ là một phần đường đi; IP, DHCP, DNS, route, VPN, proxy và server vẫn có thể hỏng.
2. **“Roam và rớt cuộc gọi cùng phút nên roaming gây lỗi.”** Cần timeline đủ phân giải, log đồng bộ và kiểm packet gap.
3. **“802.11r luôn làm cuộc gọi không rớt.”** FT chỉ giúp một phần chuyển xác thực/khóa, không chữa RF, uplink hay app timeout.
4. **“802.11v buộc client chuyển sang AP mới.”** BTM thường là đề nghị, hành vi cuối cùng phụ thuộc client/policy.
5. **“RSSI -55 dBm thì Wi-Fi chắc chắn tốt.”** Signal mạnh vẫn có thể có nhiễu, queue/retry, băng thông và độ trễ kém.
6. **“Ping không mất nên app không thể rớt.”** ICMP không cùng giao thức/ưu tiên/timeout; sampling thưa có thể bỏ gián đoạn ngắn.
7. **“Một dòng deauth chứng minh AP chủ động đuổi client.”** Phải xem bên gửi, reason code, client driver và event xung quanh.
8. **“Không thấy frame roaming trong tcpdump trên client nghĩa là không roaming.”** Host capture ở tầng IP thường không thấy 802.11 management frames.
9. **“Thời điểm app log timeout chính là khi packet đầu tiên mất.”** Heartbeat và retry khiến lỗi được báo muộn hơn.
10. **“Vừa đổi IP sau roam tức là AP cấu hình sai.”** Có thiết kế L3 mobility hoặc SSID/VLAN policy khác; xác định mong đợi trước.
11. **“Reboot AP để tái hiện cho nhanh.”** Reboot tạo sự cố mới, ảnh hưởng người dùng khác và xóa dấu vết; chỉ thực hiện theo thử nghiệm được duyệt.
12. **“Roam complete nghĩa là toàn bộ ứng dụng đã phục hồi.”** Association chỉ xác nhận trạng thái WLAN; đường IP, VPN và session có thể chưa trở lại.
13. **“Roaming 800 ms là chắc chắn gây rớt app.”** Ảnh hưởng tùy buffer, heartbeat, RTCP/QUIC/TCP recovery, và cách đo thời gian.
14. **“Nhiều client cùng AP rớt nghĩa là tất cả cùng roam.”** AP uplink, PoE, controller hoặc DHCP chung có thể gây gián đoạn cùng thời điểm.
15. **“Không có log WLAN mới thì mạng không xảy ra lỗi.”** Event bị mất, xoay log, quyền hạn hoặc telemetry không đầy đủ; cần thêm đối chứng.

## 13. Thực hành: ghép ba loại log trong một ca trực

**Bối cảnh giả lập:** LAP-17 truy cập `Corp-WiFi`, đi từ AP-A (BSSID `02:11:22:33:44:01`, kênh 36) sang AP-B (`02:11:22:33:44:02`, kênh 44). Cuộc gọi trực tuyến ngắt giữa hành lang. Laptop khác đứng yên dưới AP-A không bị lỗi.

### 13.1. Phiếu thu thập trước khi tái hiện

Ghi ngày, giờ và múi giờ của client/controller, RADIUS, ứng dụng; kiểm đồng bộ NTP. Thu phiên bản OS/driver và chế độ bảo mật; lấy BSSID, channel, signal, IP/gateway/VLAN trước và sau. Lưu log AP/AAA, app heartbeat/reconnect, packet ở client và nếu cần tại gateway. Lặp một số lượt đi qua vùng có lỗi; ghi rõ lượt nào mất phiên, lượt nào không.

### 13.2. Bộ dữ liệu minh họa

```text
09:42:10.000   Client       Đang dùng BSSID AP-A
09:42:10.300   AP-A         RSSI/SNR kém dần, retries tăng
09:42:11.100   Client       Probe gateway cuối cùng được hồi đáp
09:42:11.400   Controller   BTM request, chuyển hướng AP-B
09:42:13.800   Controller   Reassociation AP-B và keys hoàn tất
09:42:14.000   Client       Gateway có phản hồi trở lại
09:42:14.900   App          Video call disconnect: heartbeat timeout
09:42:15.600   App          Reconnect thành công
```

**Quan sát:** packet gap trùng khoảng chuyển AP và RF đã suy giảm **trước** event BTM. Không được coi BTM là nguyên nhân nếu không chứng minh gói mất sau khi policy can thiệp.

**Ba giả thuyết có thể phân biệt:**

- **H1: RF suy giảm trước khi roam.** Kiểm RSSI/SNR, retry, airtime, packet last-good và mốc bắt đầu roaming.
- **H2: FT/EAP/reassociation chậm.** Kiểm mốc keying, RADIUS response, client capabilities và các lần roam đối chứng.
- **H3: IP forwarding/AP-B khác AP-A.** So IP/gateway/VLAN, ARP/ND, policy, capture trên AP-B và uplink.

Nếu chỉ có log ứng dụng ghi disconnect, phải **thu thêm bằng chứng**, không xếp ngay H1/H2/H3 theo cảm tính.

### 13.3. Viết kết luận với độ chắc chắn

Ví dụ kết luận phù hợp:

> Trong hai trên ba lượt di chuyển có cùng điều kiện thử, LAP-17 có khoảng không nhận phản hồi gateway khoảng 2–3 giây quanh thời điểm chuyển từ AP-A sang AP-B. Ứng dụng ghi heartbeat timeout sau đó. Controller báo hoàn tất reassociation, nhưng chưa có đủ log phân tách thời gian scan, RF loss, FT/EAP và cập nhật forwarding. Có cơ sở nghi khoảng gián đoạn WLAN góp phần làm ứng dụng rớt; chưa đủ bằng chứng xác định cấu hình nào cần thay. Bước tiếp theo là đối chiếu AP/RADIUS log và capture phía gateway, đồng thời so với client đứng yên.

Nếu sau này đã chứng minh nguyên nhân và thay đổi được phê duyệt, cần kiểm tra **nhiều lượt roam thật**, thời gian mất packet, khả năng giữ cuộc gọi và các nhóm thiết bị khác trên cùng SSID. Một lệnh ping hoặc một báo cáo `roam success` không đủ để đóng sự cố.

## 14. Tình huống khác: VPN mất 12 giây dù radio roam 400 ms

**Bối cảnh giả lập:** laptop chuyển AP cùng VLAN, giữ IP `10.20.30.25`. Probe gateway cho thấy ngắt khoảng 0,4 giây, nhưng VPN phải reconnect 12 giây và ứng dụng SaaS đăng xuất.

Ở đây cần tách **thời gian radio không truyền được** khỏi **thời gian khôi phục VPN/ứng dụng**. Đọc tunnel keepalive/DPD, IKE/TLS reconnect, route và DNS sau sự kiện; kiểm app session/cookies và log proxy. Một gián đoạn ngắn có thể **kích hoạt** cơ chế timeout/reconnect kéo dài, nhưng không thể gọi toàn bộ 12 giây là “roaming time”.

Đối chứng hữu ích: cùng laptop đo chức năng LAN nội bộ qua Wi-Fi trong lúc VPN ngắt; nếu chính sách cho phép, so ứng dụng dùng và không dùng đường VPN. Không tắt VPN hoặc giảm cơ chế bảo vệ chỉ để làm phép đo “đẹp” hơn.

## 15. Mẫu báo cáo sự cố roaming

| Trường | Ví dụ ghi nhận |
|---|---|
| Sự cố / thời gian | INC-WIFI-014, 2026-12-08 09:42 GMT+7 (mô phỏng) |
| Client / OS / driver | LAP-17, phiên bản thực đo từ máy |
| SSID / BSSID cũ → mới | Corp-WiFi, `02:11:22:33:44:01` → `02:11:22:33:44:02` |
| AP/radio/kênh | AP-A ch36 → AP-B ch44, 5 GHz |
| IP/gateway/VLAN trước/sau | `10.20.30.25`, `10.20.30.1`, VLAN30, không đổi |
| Mốc WLAN | BTM 09:42:11.400; keys hoàn tất 09:42:13.800 |
| Mốc dữ liệu | Gateway gap quan sát khoảng 2–3 giây |
| Mốc ứng dụng | Video call timeout 09:42:14.900, reconnect sau đó |
| Đồng bộ thời gian | Xác minh UTC/GMT+7, chênh lệch chưa biết phải ghi rõ |
| Đối chứng | Laptop đứng yên AP-A vẫn duy trì cuộc gọi |
| Giả thuyết | RF/roam hoặc security gây gap vượt heartbeat |
| Dữ kiện còn thiếu | Phân rã thời gian EAP/FT, RF trước roam, packet gateway |
| Phép thử tiếp | Thu log/capture trong các lượt di chuyển cùng điều kiện |
| Tiêu chí đóng | Ứng dụng giữ phiên sau roam; các nhóm client khác không suy giảm |

Khi chia sẻ report, bảo vệ MAC/BSSID, SSID nội bộ, định danh người dùng, tài khoản, token và payload theo quy trình tổ chức. Giữ lại các mốc, IP/cổng, session ID cần thiết để chứng minh giả thuyết nhưng không thu thập quá mức.

## 16. Bài luyện tập có đáp án

**Bài A.** Controller báo `roam complete` lúc 09:15:02, app ghi WebSocket timeout lúc 09:15:07. Có thể kết luận thời gian roaming là 5 giây?

*Đáp án:* Không. Đó là chênh lệch giữa hai sự kiện; app có thể phát hiện timeout muộn. Cần mốc bắt đầu roam, hoàn tất keys, packet cuối/đầu và ngưỡng heartbeat.

**Bài B.** Sau chuyển AP, client từ `10.20.30.25` nhận `10.20.40.25` rồi VPN reconnect. Kiểm gì trước?

*Đáp án:* SSID/VLAN policy, mobility tunnel, DHCP, gateway, IP, route và VPN log trước/sau; xác định việc đổi subnet có đúng thiết kế không.

**Bài C.** Controller có BTM request nhưng BSSID không đổi. Có thể kết luận AP yêu cầu roaming thất bại?

*Đáp án:* Chưa. Client có thể từ chối, không hỗ trợ, chưa đủ điều kiện RF hoặc tìm AP tốt hơn. Xem BTM response và client capability.

**Bài D.** Nhiều roam được ghi trong Windows nhưng không ứng dụng nào lỗi. Có nên tắt 802.11r để ngừng roaming?

*Đáp án:* Không. Roaming bình thường giúp duy trì phủ sóng; không thay cơ chế bảo mật khi không có bằng chứng lỗi. Theo dõi thời gian gián đoạn, tần suất và nhu cầu người dùng.

**Bài E.** Client giữ BSSID, retry tăng và audio giật khi nhiều người cùng sử dụng AP.

*Đáp án:* Chưa có bằng chứng roam. Điều tra channel utilization/airtime, interference, QoS, AP uplink, driver và so với mạng dây.

**Bài F.** Controller ghi deauth ngay trước khi app rớt; đủ kết luận AP chủ động ngắt client?

*Đáp án:* Không. Cần bên phát message, reason code, log client, radio và policy đầy đủ; event có thể là kết quả client tự roam.

**Bài G.** Các client trên nhiều AP nhận HTTP 503, gateway ping tốt, chỉ một thiết bị đang đi giữa AP.

*Đáp án:* Ưu tiên proxy/backend/service, request ID và health check; roaming một client không giải thích phạm vi nhiều AP.

**Bài H.** Đồng hồ client và controller lệch 4 giây nhưng khoảng mất gói đo được chỉ 1 giây.

*Đáp án:* Chưa thể dùng thứ tự log để quy quan hệ nhân quả. Đồng bộ/hiệu chỉnh clock skew hoặc dùng sự kiện chung/capture có thời gian đáng tin cậy.

## 17. Checklist hoàn tất chẩn đoán

- [ ] Đã ghi **ứng dụng cụ thể**, thông báo lỗi, thời điểm, thiết bị/nhóm ảnh hưởng.
- [ ] Có SSID, BSSID cũ/mới, AP/radio/kênh và thời điểm chuyển thực sự.
- [ ] Phân biệt mất association, 802.1X/EAP/FT, VLAN/IP đổi và mất phiên ứng dụng.
- [ ] Có client log và AP/controller log ở cùng cửa sổ; RADIUS nếu liên quan.
- [ ] Đồng bộ timestamp, múi giờ, độ lệch đồng hồ và cách mỗi log ghi sự kiện.
- [ ] Đo khoảng mất **dữ liệu IP/transport thực**, không chỉ dựa trạng thái “Connected”.
- [ ] Đã kiểm trước/sau roaming: IP, gateway, ARP/NDP, DHCP, DNS, VPN và route khi cần.
- [ ] Có đối chứng đứng yên hoặc dùng đường/driver/AP khác, ghi điều kiện phép thử.
- [ ] Có log ứng dụng cho heartbeat, timeout, reconnect, TCP/QUIC/TLS/HTTP nếu liên quan.
- [ ] Đã phân biệt **roaming gây gián đoạn** với RF suy giảm trước roam và backend lỗi không liên quan.
- [ ] Mọi thay đổi RF, FT, steering, mobility hoặc app timeout được dựa trên bằng chứng và kiểm thử sau thay đổi.
- [ ] Chỉ kết thúc khi **người dùng giữ hoặc khôi phục phiên đúng kỳ vọng** qua các lượt di chuyển và nhóm thiết bị khác không bị ảnh hưởng.

**Điểm cần nhớ:** Đối chiếu roaming với mất kết nối ứng dụng là bài toán **nhân quả theo thời gian và theo lớp mạng**. Hãy ghép BSSID trước/sau, khoảng packet thực sự mất, thời điểm xác thực/IP được khôi phục và chính sách timeout ứng dụng. Một sự kiện roam có thể là nguyên nhân, phản ứng trước RF kém hoặc chỉ tình cờ xảy ra gần lúc backend hỏng. Đo đạc và đối chứng quyết định cách xử lý.
