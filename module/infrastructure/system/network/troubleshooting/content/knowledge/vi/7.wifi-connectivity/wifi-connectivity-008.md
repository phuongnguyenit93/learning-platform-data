# So sánh kết nối có dây và Wi-Fi trong cùng điều kiện

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Thiết kế phép thử đối chứng giữa **Ethernet có dây** và **Wi-Fi** từ cùng thiết bị, tới cùng dịch vụ và trong khoảng thời gian gần nhau.
- Nhận diện các điều kiện phải giữ giống nhau hoặc ghi rõ khác biệt: ứng dụng, đích, DNS, VLAN, route, IP family, VPN, proxy, xác thực, tải nền và điểm đo.
- Thu thập tốc độ liên kết, RSSI, BSSID, băng tần/kênh, mức nhiễu khi có dữ liệu, độ trễ, mất gói, retransmission và thông số DNS/TCP/TLS/HTTP.
- Phân biệt lỗi **truy nhập vô tuyến** với lỗi DHCP, DNS, định tuyến, ACL, gateway, uplink của AP hoặc ứng dụng phía xa.
- Viết kết luận đúng phạm vi bằng chứng và lập biên bản có thể tái hiện, tránh đổi kênh, tắt bảo mật hay sửa cấu hình mạng theo phỏng đoán.

Bài thuộc chương **Kết nối Wi-Fi** của mô-đun **NETWORK_TROUBLESHOOTING**. Phương pháp chính của mô-đun là đi từ triệu chứng, phạm vi ảnh hưởng và dữ liệu đo đến khoanh vùng DNS, IP, routing, TCP, TLS và HTTP. So sánh với kết nối có dây giúp xác định **đường truy cập nào có liên quan tới lỗi**; nó không tự động chứng minh sóng Wi-Fi yếu hay access point (AP) hỏng.

## 1. So sánh đúng câu hỏi trước khi đo

Hãy bắt đầu từ một nhận định có thể kiểm chứng:

> “Cùng laptop, cùng tài khoản, cùng URL, cùng thời điểm gần nhau: truy cập qua Ethernet thành công nhưng qua Wi-Fi chậm hoặc thất bại. Điều gì khác giữa hai đường?”

Sơ đồ đơn giản:

```text
                   +-- Ethernet NIC -- cáp -- Switch -----+
Laptop / ứng dụng  |                                    |-- Gateway -- DNS / dịch vụ
                   +-- Wi-Fi NIC ~~~ AP -- uplink --------+
```

Trên mạng thực, hai nhánh có thể khác **VLAN, IP subnet, DNS resolver, gateway, NAT, ACL, VPN, proxy hoặc đường tới Internet**. Vì vậy, cách diễn giải cẩn thận là:

- **Quan sát:** request qua Ethernet thành công, request qua Wi-Fi thất bại.
- **Kết luận bước đầu:** vấn đề có tương quan với đường truy cập hoặc chính sách gắn với Wi-Fi.
- **Chưa thể kết luận:** nguyên nhân nằm ở tín hiệu vô tuyến; AP có lỗi; máy chủ chắc chắn bình thường.
- **Bước tiếp:** so IP/DNS/route/policy và số liệu liên kết vô tuyến để tìm khác biệt có khả năng giải thích kết quả.

**“Trong cùng điều kiện” là mục tiêu kiểm soát biến**, không phải lời khẳng định hai đường vật lý giống hệt. Đổi Ethernet sang Wi-Fi vốn đã đổi adapter và đường truy cập; thường kéo theo các điều kiện phụ. Ta phải cố giữ ổn định những biến có thể điều khiển và ghi đầy đủ phần không thể giữ nguyên.

### 1.1. Bốn lớp kết quả cần tách biệt

| Lớp cần kiểm tra | Ethernet và Wi-Fi có thể khác gì? | Chỉ số quan sát |
| --- | --- | --- |
| **Liên kết/truy nhập** | Cáp, NIC, switch port so với association, RSSI, AP, kênh và airtime | Link up/down, speed/duplex, signal, PHY rate, retry, channel utilization, roaming |
| **IP và chính sách** | DHCP, IP/subnet, gateway, VLAN/SSID, 802.1X, ACL, DNS, IPv4/IPv6 | Lease, route, DNS servers, source IP, gateway reachability |
| **Vận chuyển và bảo mật** | RTT/loss, MTU, NAT, TCP retransmission, QUIC, TLS interception, proxy/VPN | TCP connect, handshake, TLS verify, capture, log gateway |
| **Ứng dụng** | Endpoint thực, HTTP version, session, cache, API, backend | HTTP status, time to first byte, request ID, lỗi nguyên văn |

Một link Wi-Fi báo “Connected” chỉ xác nhận một trạng thái kết nối ở mức nào đó với mạng không dây. Nó **không chứng minh** DHCP, DNS, routing, TCP, TLS và HTTP đã thông. Tương tự, Ethernet báo 1 Gb/s chỉ là tốc độ liên kết danh nghĩa, không bảo đảm tốc độ tải API.

## 2. Thiết kế phép thử có kiểm soát

### 2.1. Dùng cùng endpoint và cùng ứng dụng

Ưu tiên dùng **cùng một laptop**, cùng hệ điều hành, cùng tài khoản, cùng phiên bản công cụ, cùng URL và method (ví dụ `GET https://api.example.com/health`). Khi đổi kết nối, chạy phép thử trong thời gian gần nhau để giảm nhiễu do tải hệ thống, deploy, thời điểm DNS thay đổi hoặc server bị quá tải.

Các điều kiện nên cố giữ:

1. Host, CPU/tải nền, phiên bản hệ điều hành, ứng dụng và các tham số timeout.
2. FQDN, scheme, port, HTTP method/path, header cần thiết, phiên xác thực và cùng loại HTTP/TLS khi có thể.
3. Đích đo trong mạng nội bộ hoặc máy chủ cùng khu vực, và một đích ứng dụng thực tế; ghi IP thực kết nối ở **từng lần**.
4. Tần suất và số lượng yêu cầu, khoảng thời gian thử, hướng truyền và độ dài payload.
5. Vị trí laptop gần AP, tư thế/độ che chắn, trạng thái di chuyển; ghi khoảng cách tương đối và chướng ngại nếu có.
6. VPN, proxy, tường lửa endpoint, chế độ tiết kiệm điện; nếu thay đổi do adapter hoặc chính sách, phải ghi rõ.

Nếu Ethernet nằm ở VLAN 10 còn SSID đưa vào VLAN 20, bạn đã thay đổi cả **đường truy cập lẫn chính sách mạng**. Vẫn có thể so sánh trải nghiệm end-to-end, nhưng để kiểm tra riêng lớp vô tuyến phải có phép đo bổ sung qua AP/uplink và gateway.

### 2.2. Xác nhận đường đi thực sự sử dụng đúng adapter

Khi Ethernet và Wi-Fi cùng bật, hệ điều hành có thể ưu tiên một default route; yêu cầu “đang thử Wi-Fi” vẫn đi qua Ethernet. Không kết luận dựa trên biểu tượng Wi-Fi đang hiện trên thanh tác vụ.

Trên Linux, kiểm tra:

```bash
date --iso-8601=seconds
ip -br addr
ip route
ip route get 203.0.113.20
```

Trên Windows PowerShell:

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Test-NetConnection api.example.com -Port 443 -InformationLevel Detailed
```

`ip route get` cho biết kernel dự kiến chọn đường và source IP tới **IP đã chỉ định**; `Test-NetConnection` cho thông tin về thử kết nối TCP, nhưng vẫn phải kiểm tra interface/source IP thực được chọn. Nếu DNS trả nhiều IP hoặc có IPv6, ghi cả địa chỉ đích của lần thử.

Trong môi trường kiểm tra được phép, có thể tách từng adapter khỏi đường truyền trong thời gian ngắn hoặc sử dụng công cụ hỗ trợ bind interface/source, rồi xác nhận qua route/capture. **Không tự ngắt adapter đang dùng cho phiên quản trị từ xa hoặc thao tác trên mạng production** nếu có nguy cơ mất kết nối. Bind một địa chỉ nguồn cũng không đảm bảo toàn bộ DNS/proxy/route đã đổi theo; luôn kiểm chứng điểm phát lưu lượng.

### 2.3. Dùng trình tự A–B–A để nhận biết yếu tố thời gian

Phép đo một lần qua cáp rồi một lần qua Wi-Fi rất dễ sai do biến động tải. Trình tự đề xuất:

```text
A1 = Ethernet, thời điểm T1 -> ghi đầy đủ kết quả
B1 = Wi-Fi,     thời điểm T2 -> ghi đầy đủ kết quả
A2 = Ethernet, thời điểm T3 -> ghi đầy đủ kết quả
B2 = Wi-Fi,     thời điểm T4 -> ghi đầy đủ kết quả nếu cần
```

Nếu Ethernet A1 và A2 đều tốt, còn B1/B2 liên tục lỗi, có bằng chứng mạnh hơn rằng đường truy cập Wi-Fi liên quan. Nhưng vẫn cần phân biệt RF, SSID/VLAN, DHCP, DNS, firewall hoặc AP backhaul. Nếu A1 tốt nhưng A2 cũng lỗi, có thể vấn đề do server hoặc thời gian, không phải riêng Wi-Fi.

Chạy đủ số mẫu để phân biệt sự cố ngắt quãng nhưng không tạo tải lớn. Với dịch vụ đang quá tải, thử endpoint đọc nhẹ và ghi giới hạn số lần thử. Khi có chính sách đo tải, tuân thủ tần suất cho phép.

## 3. Thu thập dấu vết liên kết của mỗi phía

### 3.1. Ethernet: link speed và error counter

**Linux**, thay `enp2s0` bằng đúng interface:

```bash
ip -br link show dev enp2s0
sudo ethtool enp2s0
ip -s link show dev enp2s0
```

Ghi operational speed, duplex, auto-negotiation, link detected và counter RX/TX error/drop theo thời gian. Nếu cần, `ethtool -S enp2s0` cho thống kê driver/NIC có hỗ trợ. Tốc độ `1000Mb/s Full` là link PHY danh nghĩa; nếu thử thông lượng chỉ đạt 100 Mb/s, cần xét cả các giới hạn ứng dụng, CPU, ổ đĩa và tuyến đích.

**Windows**:

```powershell
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription -AutoSize
Get-NetAdapterStatistics -Name "Ethernet"
```

Tên adapter phụ thuộc máy. Nếu cáp có dấu hiệu mất carrier, CRC/FCS tăng hoặc speed bị hạ bất thường, so trạng thái **cả NIC và cổng switch**. Không xem kết nối có dây là “đối chứng chuẩn” khi bản thân cáp/switch port đang lỗi.

### 3.2. Wi-Fi: association, BSSID, băng tần, RSSI và bitrate

Trên Linux dùng NetworkManager hoặc công cụ wireless:

```bash
date --iso-8601=seconds
nmcli device status
nmcli -f IN-USE,SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY device wifi list
iw dev
iw dev wlan0 link
```

Các lệnh mang tính ví dụ; thay `wlan0` bằng tên wireless interface thật và kiểm tra công cụ/driver có sẵn. `iw dev wlan0 link` thường cho biết SSID, BSSID, tần số, signal dBm và bitrate TX/RX nếu driver cung cấp. `nmcli ... wifi list` có thể hiển thị những AP đang quét được; **không đồng nhất toàn bộ danh sách với AP đang kết nối**. Dùng thông tin “connected” để ghi BSSID hiện tại.

Trên Windows:

```powershell
Get-Date -Format o
Get-NetAdapter | Format-Table Name, Status, LinkSpeed -AutoSize
netsh wlan show interfaces
Get-NetIPConfiguration
```

`netsh wlan show interfaces` thường cho SSID, BSSID, Radio type, Channel, Signal và tốc độ nhận/gửi tính theo Mbps tùy adapter/driver. Phần trăm `Signal` của Windows là cách hiển thị tương đối; không tự đổi tuyến tính sang dBm. Khi cần giá trị RSSI/SNR chính xác, lấy từ driver, AP hoặc WLAN controller được quản lý.

**Những trường nên ghi trong mỗi lần thử Wi-Fi:**

| Trường | Ý nghĩa khi điều tra |
| --- | --- |
| **SSID / security / 802.1X state** | Đang ở đúng mạng và đã hoàn tất xác thực hay chưa; có captive portal không. |
| **BSSID và AP** | Radio/AP cụ thể đang phục vụ, giúp đối chiếu controller và hiện tượng roaming. |
| **Band / channel / channel width** | Nhận biết 2,4 / 5 / 6 GHz, độ rộng kênh và khả năng nhiễu/chồng kênh. |
| **RSSI (dBm)** | Cường độ tín hiệu nhận được; số âm gần 0 hơn thường mạnh hơn (ví dụ -50 dBm mạnh hơn -75 dBm). |
| **SNR (dB), noise, channel utilization** | Chất lượng tín hiệu tương đối với nhiễu và mức chiếm dụng airtime nếu thiết bị cung cấp. |
| **TX/RX PHY rate, MCS, spatial streams** | Tốc độ điều chế/liên kết tức thời, thay đổi theo điều kiện; **không phải** tốc độ ứng dụng. |
| **Retry, packet error, roam/disconnect events** | Dấu hiệu chất lượng RF, va chạm truy cập hoặc di chuyển giữa AP cần đối chiếu thời gian. |

Không áp một ngưỡng RSSI cứng cho mọi thiết bị. Tại cùng RSSI, chất lượng kết nối có thể khác do nhiễu, channel utilization, chuẩn 802.11, anten, số luồng không gian, vị trí máy, kênh và năng lực AP/client. RSSI tốt **không bảo đảm** airtime rảnh hoặc uplink AP hoạt động.

### 3.3. Không trộn “link rate” và “throughput”

Ví dụ Wi-Fi báo `Transmit rate: 866 Mbps`, Ethernet báo `LinkSpeed: 1 Gbps`. Không được kết luận Ethernet nhanh hơn đúng tỷ lệ 1000/866. Wi-Fi chia sẻ môi trường vô tuyến, có overhead và contention, thay đổi MCS và retry; Ethernet full duplex có overhead và có thể nghẽn ở thiết bị trung gian. Cần đo **thông lượng thực tế có kiểm soát đến cùng server**.

Tương tự, lệnh speed test Internet phụ thuộc CDN, ISP, đường routing và server đo; nó không đủ để xác định riêng chất lượng radio Wi-Fi. Nên có cả phép đo LAN tới một iperf3 server kiểm soát được và phép đo dịch vụ ứng dụng đích.

## 4. Quy trình phép thử từ LAN đến HTTP

### Bước 1 — Ghi mốc thời gian và cấu hình IP trước mỗi lần đo

Cả Ethernet và Wi-Fi đều cần bản ghi riêng: IPv4/IPv6, subnet, gateway, DNS server, route, proxy, VPN, tên SSID/BSSID (với Wi-Fi). Ghi thời gian ISO 8601 có múi giờ, ví dụ `2026-12-08T10:15:30+07:00`, đồng hồ client có đồng bộ không.

Trên Linux:

```bash
date --iso-8601=seconds
ip -br addr
ip route
ip -6 route
resolvectl status
```

`resolvectl` chỉ có nếu môi trường dùng systemd-resolved. Nếu không có, dùng công cụ resolver tương đương và ghi rõ DNS thực mà ứng dụng sử dụng. Với split DNS, danh sách DNS toàn hệ thống chưa chắc là resolver áp dụng cho mỗi tên miền/interface.

Trên Windows:

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-DnsClientServerAddress
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
```

Không giả định địa chỉ IP, DNS hay gateway phải giống nhau giữa hai NIC. Nếu khác, coi đây là **biến quan sát có thể gây nhiễu**, phải ghi để hiểu nguyên nhân.

### Bước 2 — Tách DNS khỏi khả năng tới IP đích

Lấy tên miền và bản ghi A/AAAA ở từng lượt:

```bash
getent ahosts api.example.com
dig +time=2 +tries=1 api.example.com A
dig +time=2 +tries=1 api.example.com AAAA
```

Trên Windows:

```powershell
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA
```

Lưu ý `dig` truy vấn DNS, trong khi `getent` có thể tuân theo nguồn phân giải hostname khác như hosts/NSS. So resolver, record, thời gian và IP **thực được ứng dụng kết nối**. Nếu DNS của Ethernet và Wi-Fi trả IP khác nhau, so sánh thời gian HTTP cũng có thể là so hai backend/CDN khác nhau.

Nếu muốn khoanh vùng IP đích cụ thể, khi đang đi trực tiếp (không qua proxy) có thể dùng `curl --resolve` để giữ hostname và TLS SNI nhưng ghim IP. Phép thử này **chủ ý bỏ qua lựa chọn địa chỉ DNS của request thử**, vì vậy không dùng nó làm bằng chứng DNS đang hoạt động đúng trên adapter đó.

### Bước 3 — Đo tới default gateway hoặc điểm LAN gần nhất

Từ adapter đang kiểm tra và sau khi xác minh route, ping **gateway thực của chính adapter**; không mặc định hai mạng cùng gateway.

```bash
ping -c 20 -W 1 192.0.2.1
```

Windows:

```powershell
ping -n 20 192.0.2.1
```

`192.0.2.1` là địa chỉ ví dụ, thay bằng gateway đang dùng. Ghi số gói gửi/nhận, min/avg/max RTT, biến thiên, thời điểm, điều kiện thử. Nếu ICMP bị chặn hoặc rate-limit, mất phản hồi ping **không chứng minh** mất gói đối với TCP/HTTP.

Một phép thử tới gateway Wi-Fi cho thấy kết quả của **đường từ client qua radio/AP và đường tới gateway**, chứ không cô lập hoàn toàn radio; gateway có thể ở xa và cùng lúc chịu tải. Có thể bổ sung ping địa chỉ quản trị AP nếu thiết kế cho phép, nhưng AP cũng có thể rate-limit ICMP và kết quả ICMP quản trị không đại diện hoàn toàn cho chuyển tiếp dữ liệu.

### Bước 4 — Đo TCP/TLS/HTTP cùng endpoint

Mỗi lượt thử chạy lệnh giống nhau với **cùng URL**, timeout và HTTP version nếu muốn so TCP/TLS trực tiếp. Ví dụ Linux/macOS có `curl` hỗ trợ write-out:

```bash
date --iso-8601=seconds
curl --http1.1 -sS --connect-timeout 5 --max-time 15 -o /dev/null \
  -w 'ip=%{remote_ip} local=%{local_ip} http=%{http_code} dns_s=%{time_namelookup} tcp_s=%{time_connect} tls_total_s=%{time_appconnect} ttfb_s=%{time_starttransfer} total_s=%{time_total}\n' \
  https://api.example.com/health
```

Lệnh ví dụ cố định HTTP/1.1 qua HTTPS để so cùng nhánh TCP/TLS. Nếu ứng dụng thật dùng **HTTP/3 qua QUIC/UDP**, cần đo riêng giao thức đó; kết quả TCP/HTTP1.1 không mô tả đầy đủ HTTP/3. Nếu client sử dụng proxy, phải giữ nguyên và ghi rõ cấu hình proxy ở cả hai lượt; khi `curl` đi qua proxy, `remote_ip` có thể là IP proxy. Tránh đưa token, cookie và header nhạy cảm vào đầu ra/ticket.

Diễn giải thời gian:

- `time_namelookup`: thời gian tích lũy để hoàn tất phân giải tên nếu có; có thể chịu ảnh hưởng cache/proxy.
- `time_connect`: thời gian từ đầu đến khi TCP connect hoàn tất; không phải RTT thuần.
- `time_appconnect`: thời gian tích lũy đến khi TLS handshake hoàn tất khi có áp dụng, **không phải thời gian TLS riêng lẻ**.
- `time_starttransfer`: thời gian đến byte phản hồi đầu tiên, bao gồm các bước trước đó.
- `time_total`: tổng thời gian của yêu cầu; không chỉ thời gian server xử lý.
- `http_code=000` trong lỗi kết nối **không phải** HTTP status do server gửi.

Ghi thêm **exit code**, lỗi nguyên văn, URL/method, số lần thử, IP nguồn/đích và request ID nếu có. Một kết quả HTTP 503 có nghĩa đã nhận phản hồi HTTP, khác bản chất với TCP connect timeout.

### Bước 5 — So thông lượng cùng server nội bộ khi được phép

Nếu có **máy chủ iperf3 chuyên đo** và được phép tạo tải, dùng cùng địa chỉ/port, TCP stream, thời lượng và hướng, mỗi lần chọn đúng adapter nguồn rồi xác minh route:

```bash
# Đo hướng client -> server, tối đa 10 giây trong bài tập có kiểm soát
iperf3 -c 192.0.2.100 -t 10 -P 1

# Đo hướng server -> client, là phép thử riêng
iperf3 -c 192.0.2.100 -t 10 -P 1 -R
```

`192.0.2.100` là địa chỉ ví dụ. Không tự chạy iperf3 qua WAN hay hệ thống đang quá tải; bài test bão hòa TCP có thể ảnh hưởng người dùng khác. Thử ở LAN được giám sát, trong cửa sổ phê duyệt, và ghi tốc độ, retransmission TCP, hướng truyền cùng mức sử dụng AP/switch. Chỉ số iperf3 không thể áp trực tiếp làm throughput Internet hoặc HTTP nếu đường đích khác.

Để tách kiểm tra radio khỏi uplink AP, cần số liệu **tại AP/controller và switchport uplink**, chẳng hạn airtime/channel utilization, retry %, association events, uplink errors/drops, VLAN/policy; không thể chỉ từ một phép iperf3 end-to-end quyết định thiết bị nào là nguyên nhân.

## 5. Diễn giải các cặp kết quả thường gặp

| Quan sát có đối chứng | Giả thuyết cần ưu tiên | Cần thu tiếp gì? |
| --- | --- | --- |
| Ethernet tốt; Wi-Fi mất association hoặc bị ngắt ngay. | WLAN auth, tín hiệu, roaming, AP/driver/802.1X. | BSSID, RSSI, event association/deauth có reason code, AP/controller log. |
| Wi-Fi kết nối SSID nhưng thiếu IP/gateway; Ethernet có IP bình thường. | DHCP, VLAN/SSID mapping, relay, 802.1X authorization, policy. | DHCP Discover/Offer/Request/Ack nếu phù hợp; lease, VLAN, AP/SSID policy và switch uplink. |
| Wi-Fi có IP, gateway nhưng chỉ DNS fail. | Resolver khác, split DNS, ACL đến DNS, captive portal, policy theo SSID. | DNS servers thực, query/rcode, resolver logs, IP DNS đích và đường tới resolver. |
| Wi-Fi RTT/gói mất tăng ngay trên đoạn tới gateway, đồng thời retry/airtime cao; Ethernet sạch. | RF, contention/interference, roaming, AP hoặc uplink Wi-Fi. | RF metrics theo AP/channel, client retry, uplink switch counters, so nhiều vị trí/thời điểm. |
| Wi-Fi tới gateway ổn nhưng TCP/443 timeout; Ethernet kết nối được. | Khác route, NAT/ACL, proxy/VPN, DNS→IP, MTU hoặc đường sau gateway. | FQDN/remote IP, 5-tuple, route, firewall/LB logs và capture hai phía. |
| Hai đường đều lỗi DNS/TCP/HTTP cùng thời điểm, với cùng IP đích. | Thành phần chung như backend, upstream, Internet, DNS shared. | So nhiều client và network, trạng thái gateway/upstream, server logs. |
| Ethernet hạ tốc độ 100 Mb/s/lỗi FCS, Wi-Fi tốt. | Vấn đề cáp/NIC/switchport có dây. | Speed/duplex/autoneg hai đầu, counter delta, log link transitions. |
| HTTP 502/503 chỉ xảy ra Wi-Fi, TCP/TLS hoàn tất. | Gateway/ACL/upstream hoặc định tuyến/backend theo nguồn. | Request ID, Host/SNI, IP remote, upstream logs, policy theo subnet/SSID. |
| Wi-Fi chậm tại giờ đông người, RSSI tốt nhưng channel utilization/retry cao. | Cạnh tranh airtime, mật độ client, nhiễu cùng kênh, cấu hình radio. | Controller time series, channel width, AP load, vị trí và retry rate. |
| Wi-Fi tốt lúc đứng yên nhưng gián đoạn khi di chuyển. | Roaming/802.11r/k/v, BSSID change, auth rekey, vùng phủ. | BSSID timeline, reassociation, authentication events, thời gian mất kết nối. |

Dấu hiệu RF mạnh chỉ khi có **tương quan cùng thời điểm** giữa triệu chứng và dữ liệu vô tuyến, cùng với việc loại trừ VLAN/DNS/route/uplink. Một giá trị RSSI thấp đơn lẻ chưa đủ kết luận. Nếu nhiều client cùng AP gặp vấn đề còn các AP khác trong cùng SSID bình thường, ưu tiên so chính AP, kênh và uplink; vẫn phải xét chính sách/controller áp dụng khác nhau.

## 6. Ví dụ phân tích: Ethernet ổn, Wi-Fi timeout

### 6.1. Ngữ cảnh giả định

Người dùng báo lúc `2026-12-08T10:15:00+07:00` rằng họ vào `https://api.example.com/health` qua Ethernet bình thường nhưng dùng Wi-Fi thì hay lỗi. Dùng cùng laptop với một cổng Ethernet và một adapter Wi-Fi. Hai đường được kiểm tra nối tiếp, mỗi lần xác minh route tới IP được chọn.

Các địa chỉ IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và tên `api.example.com` trong bài là **dữ liệu tài liệu**. Khi thực hành, dùng IP/hostname có thật trên hệ thống được phép đo.

### 6.2. Bộ số liệu đối chứng

| Chỉ số | A1 Ethernet 10:15 | B1 Wi-Fi 10:17 | A2 Ethernet 10:20 |
| --- | --- | --- | --- |
| Adapter/IP nguồn | `enp2s0` / `192.0.2.25` | `wlan0` / `198.51.100.25` | `enp2s0` / `192.0.2.25` |
| FQDN/remote IP | `api.example.com` / `203.0.113.20` | Cùng FQDN/IP | Cùng FQDN/IP |
| Default gateway | `192.0.2.1` | `198.51.100.1` | `192.0.2.1` |
| DNS resolver | Resolver-A | Resolver-B | Resolver-A |
| Liên kết | 1 Gb/s Full | SSID Office, BSSID radio-1, RSSI -72 dBm | 1 Gb/s Full |
| Ping gateway | 0/20 mất | 3/20 mất | 0/20 mất |
| HTTP GET, 5 lần | 5/5 HTTP 200 | 3/5 timeout TCP; 2/5 HTTP 200 | 5/5 HTTP 200 |
| Controller Wi-Fi | Không áp dụng | Retry tăng trong cửa sổ thử | Không áp dụng |

**Diễn giải:** trải nghiệm Wi-Fi yếu hơn Ethernet trong cửa sổ đo. Bằng chứng gợi ý kiểm tra radio/AP hoặc uplink do gateway ping có mất và retry tăng, nhưng hai đường dùng **gateway, subnet và DNS resolver khác nhau**. Chưa đủ khẳng định lỗi do RF. Cần so BSSID, channel utilization, log AP và switch uplink, xác minh mất gói tới gateway có trùng với lỗi TCP, đồng thời xem policy/route khác biệt giữa hai subnet.

**Phép thử tiếp theo:** giữ laptop ở vị trí cũ, đo lặp Wi-Fi cùng BSSID và tới một server LAN kiểm soát được; thu đồng thời retry/channel utilization và uplink errors tại AP/switch. Có thể thử vị trí gần AP sau khi có baseline, nhưng **đó là một biến thay đổi mới (vị trí/tín hiệu)**; không gộp kết quả với A/B ban đầu như thể cùng điều kiện.

### 6.3. Phân biệt ba tình huống khác dù bề ngoài giống nhau

**Tình huống 1 — Wi-Fi yếu gần AP:** dữ liệu gói mất tăng khi client xa AP, RSSI thay đổi rõ, retry tăng cùng thời điểm và tốt hơn khi gần AP trong phép thử có kiểm soát. Giả thuyết RF được hỗ trợ; vẫn kiểm tra AP uplink trước khi khẳng định.

**Tình huống 2 — Wi-Fi gán DNS sai:** Wi-Fi có RSSI tốt, ping gateway và TCP kết nối theo IP tốt nhưng DNS truy vấn `SERVFAIL` hoặc trả địa chỉ không phù hợp; Ethernet dùng resolver khác. Trọng tâm là DHCP/DNS/policy theo SSID, không phải thay anten.

**Tình huống 3 — AP uplink lỗi:** nhiều client cùng AP có Wi-Fi association ổn, nhưng switchport uplink AP ghi link flap hoặc FCS error cùng thời điểm; client ở AP khác bình thường. Có thể cần kiểm tra cáp, switch port, PoE, VLAN/trunk hoặc phần cứng AP. RSSI của client vẫn có thể tốt nên không được bỏ qua đường dây phía sau AP.

## 7. Các yếu tố gây nhiễu và cách xử lý

| Yếu tố | Vì sao ảnh hưởng so sánh? | Cách kiểm soát hoặc ghi nhận |
| --- | --- | --- |
| **Cả Ethernet và Wi-Fi bật đồng thời** | OS có thể gửi mọi request qua interface ưu tiên. | Xem route, source IP, capture; chỉ thay adapter có kiểm soát khi được phép. |
| **Khác subnet/VLAN/gateway** | Dẫn tới route, policy, QoS, NAT khác. | Ghi từng cấu hình; chỉ kết luận theo nhánh mạng, không quy trực tiếp RF. |
| **DNS/cache/IPv6** | Hai lượt có thể chọn IP đích hoặc IP family khác. | Ghi A/AAAA, remote IP, resolver, lần thử; có thể ghim IP trong phép đo chuyên biệt. |
| **VPN/proxy/captive portal** | Một adapter có thể bị buộc qua tunnel hoặc HTTP proxy riêng. | Ghi proxy/VPN/SSID policy; dùng ứng dụng thật để kiểm chứng, giữ consistent. |
| **802.1X/WPA/roaming** | Thành công kết nối SSID nhưng chưa được cấp quyền IP hoặc đang đổi AP. | Thu auth/association/rekey logs, BSSID timeline. |
| **MAC randomization** | MAC Wi-Fi khác MAC phần cứng và Ethernet. | Ghi MAC thực đang dùng, đối chiếu DHCP/controller; không suy danh tính từ MAC. |
| **Băng tần 2,4/5/6 GHz và kênh** | Khác vùng phủ, nhiễu, hỗ trợ thiết bị và tốc độ. | Ghi channel/band/width/BSSID, thử từng thay đổi riêng khi cần. |
| **Wi-Fi airtime và client khác** | Tải/nhiễu biến động dù client không di chuyển. | Ghi channel utilization, client count và retry trong cửa sổ đo. |
| **Power saving/driver** | Adapter đổi hành vi theo pin, sleep hoặc firmware. | Ghi power mode/driver, không thay nhiều setting cùng lúc. |
| **AP uplink/PoE/switch** | Cổng AP có thể nghẽn hoặc mất link dù RF ổn. | Thu switchport errors/drops/PoE events, log AP. |
| **TCP retry, connection reuse và HTTP/3** | Hai lượt thử có thể dùng giao thức/connection khác. | Giữ HTTP version/method/timeout, ghi QUIC/TCP và request ID. |
| **Server tải/deploy trong lúc đo** | A/B có thể khác do thời gian, backend hoặc cache. | Xen kẽ A–B–A, dùng cùng đích; đối chiếu server logs. |

## 8. Mẫu biên bản đo Ethernet và Wi-Fi

Mẫu YAML sau là **ví dụ giả định** để người trực ghi dữ liệu đo và giới hạn kết luận; không phải số liệu hệ thống đang hoạt động.

```yaml
incident_id: NET-20261208-047
topic: "So sánh Ethernet và Wi-Fi tới API nội bộ"
symptom: "Timeout ngắt quãng trên Wi-Fi; Ethernet ổn"
impact: "Một laptop; chưa xác minh các client khác"
client:
  asset: "laptop-lab-07"
  app: "curl HTTP/1.1 GET /health"
  vpn: "không"
  proxy: "không trong phép thử"
destination:
  fqdn: "api.example.com"
  remote_ip: "203.0.113.20"
  transport: "TCP"
  port: 443
test_design:
  sequence: ["ethernet-A1", "wifi-B1", "ethernet-A2"]
  control: "cùng laptop, URL, method, công cụ và timeout"
  changes: "adapter và đường truy cập; subnet/gateway/resolver thay theo mạng"
  max_requests_per_round: 5
samples:
  - id: "ethernet-A1"
    timestamp: "2026-12-08T10:15:00+07:00"
    interface: "enp2s0"
    local_ip: "192.0.2.25"
    gateway: "192.0.2.1"
    dns: "Resolver-A"
    link: "1000 Mb/s Full"
    gateway_loss: "0/20"
    app_result: "5/5 HTTP 200"
  - id: "wifi-B1"
    timestamp: "2026-12-08T10:17:00+07:00"
    interface: "wlan0"
    local_ip: "198.51.100.25"
    gateway: "198.51.100.1"
    dns: "Resolver-B"
    ssid: "Office"
    bssid: "đã ghi riêng trong log controller"
    rssi_dbm: -72
    gateway_loss: "3/20"
    app_result: "2/5 HTTP 200, 3/5 TCP timeout"
  - id: "ethernet-A2"
    timestamp: "2026-12-08T10:20:00+07:00"
    interface: "enp2s0"
    local_ip: "192.0.2.25"
    gateway: "192.0.2.1"
    dns: "Resolver-A"
    gateway_loss: "0/20"
    app_result: "5/5 HTTP 200"
observations:
  - "Wi-Fi có loss tới gateway và retry tăng trong cùng cửa sổ"
  - "Hai mạng khác VLAN/gateway/DNS; chưa cô lập hoàn toàn RF"
hypothesis: "Lỗi liên quan nhánh Wi-Fi/AP hoặc chính sách/đường đi riêng"
missing_evidence:
  - "Chưa có channel utilization và capture tại AP uplink"
  - "Chưa so kết quả với client Wi-Fi khác cùng BSSID"
changes_made: "không chỉnh cấu hình AP, DNS hoặc firewall"
next_test: >-
  Thu retry/channel utilization theo BSSID, log uplink switch và
  đường tới gateway; kiểm tra lặp từ cùng vị trí và một client đối chứng.
owner: "đội WLAN phối hợp đội LAN và ứng dụng"
```

Khi áp dụng thật, thêm **request ID, bản ghi lệnh, exit code, capture location, timestamp có timezone và kết quả của cả lần tốt/xấu**. Nếu Wi-Fi liên quan tài khoản định danh, chỉ lưu thông tin tối thiểu theo quyền truy cập; không đưa PSK, token, cookie hoặc dữ liệu người dùng lên ticket rộng.

## 9. Những sai lầm thường gặp

**“Wi-Fi chậm, Ethernet nhanh, chắc chắn sóng yếu.”** Chưa đủ. Phải so SSID/VLAN, DHCP, DNS, route, VPN/proxy, AP uplink, load và RF metrics trong cùng cửa sổ.

**Chỉ chạy speed test Internet một lần.** Kết quả bị chi phối bởi CDN/ISP/đích và thời điểm; dùng thêm gateway/LAN test có kiểm soát và phép thử ứng dụng thật.

**Đổi adapter nhưng không xác minh route.** Hai card cùng hoạt động có thể làm phép thử Wi-Fi chạy qua Ethernet. Cần ghi interface thực/source IP và đích kết nối.

**Lấy phần trăm Signal làm tốc độ.** Signal của Windows hay RSSI không tương đương throughput; MCS, channel utilization, interference và retransmission quyết định kết quả thực.

**Thấy ping loss và kết luận link hỏng.** ICMP có thể bị rate-limit, gateway có thể quá tải control plane. So ứng dụng/TCP và dữ liệu tại AP/switch, không chỉ ping.

**Thay nhiều cấu hình cùng lúc.** Đổi channel, channel width, DNS, power mode và DHCP policy trong một lần khiến phép thử không xác định được yếu tố nào cải thiện. Thử từng giả thuyết, ghi baseline và rollback.

**Chỉ thử lúc đứng yên.** Lỗi có thể do roaming, mất xác thực, đổi BSSID hoặc vùng phủ. Ghi vị trí, thời gian, chuyển AP và sự kiện rekey khi lỗi xuất hiện trong lúc di chuyển.

## 10. Bài tập vận dụng

### Bài A — Hai mạng không cùng subnet

**Đề bài:** Laptop qua Ethernet ở VLAN 10 dùng gateway X, qua Wi-Fi ở VLAN 20 dùng gateway Y; Ethernet gọi API được, Wi-Fi TCP timeout. Người trực kết luận “radio lỗi”.

**Yêu cầu:** Kết luận đúng hiện tại là gì? Chỉ ra ít nhất năm dữ liệu cần bổ sung.

**Đáp án định hướng:** Có tương quan với **nhánh Wi-Fi hoặc chính sách/đường đi khác**. Thu source IP/subnet, gateway, route, DNS resolver và IP thực của API, chính sách ACL/NAT theo VLAN, BSSID/RSSI/airtime, log firewall và capture tại AP uplink. Kiểm chứng đúng TCP/443 trước khi quy nguyên nhân cho radio.

### Bài B — RSSI tốt nhưng thông lượng thấp

**Đề bài:** RSSI -48 dBm, PHY rate hiển thị cao, nhưng Wi-Fi chỉ đạt 25 Mb/s qua server LAN, Ethernet 700 Mb/s. Controller báo channel utilization cao và retry lớn trong lúc đo.

**Đáp án định hướng:** RSSI tốt không bảo đảm airtime còn trống. Ưu tiên điều tra contention/interference, số client, kênh, channel width và AP uplink; so cùng server, hướng đo và cửa sổ. Không kết luận AP hỏng hoặc thay anten chỉ từ chênh lệch throughput.

### Bài C — HTTP lỗi trên cả Ethernet và Wi-Fi

**Đề bài:** Trong phép A–B–A, cả hai đường đều phân giải cùng IP, TCP/TLS hoàn tất và nhận HTTP 503, đồng thời proxy log ghi upstream unhealthy.

**Đáp án định hướng:** Dữ liệu ủng hộ nhánh gateway/upstream/ứng dụng chung hơn là lỗi RF riêng. Bàn giao request ID, HTTP status, timestamp và log health cho nhóm proxy/backend; tiếp tục giám sát ảnh hưởng theo nguồn, không đổi kênh Wi-Fi để sửa mã 503.

### Bài D — Chỉ lỗi khi chuyển phòng

**Đề bài:** Trong phòng họp A, Wi-Fi ổn; khi đi qua hành lang tới phòng B, ứng dụng mất kết nối 3–5 giây, Ethernet tại bàn luôn ổn.

**Đáp án định hướng:** Cần đo lịch sử BSSID/roam, RSSI/SNR/PHY rate theo vị trí, 802.1X reauthentication, controller/client logs và trạng thái AP đích. Đối chứng khi đứng yên tại A và B, sau đó thử di chuyển theo lộ trình kiểm soát. Không kết luận ngay do “thiếu AP” vì cũng có thể là roaming/auth hoặc chuyển VLAN.

### Bài E — Laptop có hai interface cùng bật

**Đề bài:** Người đo thấy biểu tượng Wi-Fi sáng, chạy `curl` thành công rồi ghi “Wi-Fi tốt”. Bảng route lại cho thấy default route ưu tiên Ethernet.

**Đáp án định hướng:** Phép đo chưa chứng minh lưu lượng đi qua Wi-Fi. Kiểm tra source IP/interface bằng route/capture; lặp lại trong điều kiện đã bảo đảm kết nối cần thử thật sự truyền qua wireless. Ghi cụ thể cách xác minh và tránh ngắt kết nối quản trị từ xa.

## Ghi nhớ

**So sánh Ethernet và Wi-Fi là phép thử khoanh vùng, không phải phép đo riêng chất lượng sóng.** Để kết luận đáng tin, dùng cùng laptop và ứng dụng, đo luân phiên trong thời gian gần nhau, xác nhận đường thực sự đi qua adapter nào, ghi DNS/IP/route/policy/BSSID và thu số liệu TCP/TLS/HTTP cùng thông số vô tuyến. Chỉ khi bằng chứng từ nhiều lớp cùng chỉ về RF, AP hoặc uplink mới chọn phép can thiệp tương ứng; nếu hai nhánh khác VLAN hay gateway, phải làm rõ các khác biệt đó trước khi đổi cấu hình.
