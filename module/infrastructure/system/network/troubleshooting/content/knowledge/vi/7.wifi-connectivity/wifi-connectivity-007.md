# Phân biệt giới hạn mạng vô tuyến với đường truyền đi ra Internet

Một người dùng phản ánh: «Wi-Fi đủ vạch nhưng mở trang web rất chậm». Câu này chưa cho biết **đường vô tuyến từ thiết bị đến điểm truy cập (AP)** yếu, **mạng nội bộ sau AP** có vấn đề, hay **đường từ mạng nội bộ ra Internet** đang nghẽn. Ngược lại, khi nhiều người cùng báo mạng chậm, không thể lập tức kết luận nhà cung cấp dịch vụ Internet (ISP) bị lỗi: các máy có thể đang dùng chung một AP quá tải hoặc cùng kênh vô tuyến bị nhiễu.

Bài học thuộc chương **Kết nối Wi-Fi** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là biết đặt các phép đo đúng vị trí để phân biệt giới hạn của lớp vô tuyến với lỗi đường uplink và truy cập Internet, rồi mới đi sâu vào DNS, IP, routing, TCP, TLS hoặc HTTP. Thay vì đổi kênh Wi-Fi, khởi động lại router hoặc thay DNS theo phỏng đoán, người học sẽ thu thập bằng chứng có thể kiểm tra lại.

## 1. Trước hết phải biết gói tin đi qua những đoạn nào

Một phiên truy cập HTTPS qua Wi-Fi trong mạng doanh nghiệp hoặc gia đình thường đi theo chuỗi sau:

~~~mermaid
flowchart LR
    C["Thiết bị khách\nWi-Fi client"] -->|"802.11: sóng vô tuyến"| AP["AP / bộ phát"]
    AP -->|"Ethernet hoặc tunnel"| SW["Switch / mạng LAN"]
    SW --> GW["Gateway / firewall / NAT"]
    GW --> ISP["Modem / ISP / WAN"]
    ISP --> WEB["Máy chủ Internet / CDN"]
~~~

Sơ đồ thể hiện **các đoạn chức năng**, không bắt buộc là sáu thiết bị vật lý riêng biệt. Router Wi-Fi gia đình có thể gộp AP, switch, gateway, NAT và modem; hệ thống doanh nghiệp có thể chuyển tiếp dữ liệu qua WLAN controller, tunnel, firewall hoặc proxy. Vì vậy phải vẽ lại đường đi thực tế của môi trường đang điều tra.

| Đoạn kết nối | Thành phần liên quan | Triệu chứng có thể gặp | Quan sát hữu ích |
| --- | --- | --- | --- |
| **Thiết bị ↔ AP qua vô tuyến** | RSSI, SNR, nhiễu, kênh, tốc độ PHY, roaming, tranh chấp airtime | Mất gói cục bộ, độ trễ biến thiên, tốc độ giảm theo vị trí hoặc thời điểm | RSSI/SNR, tỷ lệ retry, channel utilization, BSSID, đo tới máy LAN |
| **AP ↔ mạng LAN** | Cổng Ethernet, PoE, VLAN, trunk, controller/tunnel, switch | Một AP hoặc SSID lỗi dù sóng mạnh | Trạng thái switchport, counters, VLAN, log AP/controller, kiểm tra LAN |
| **LAN ↔ gateway** | IP, DHCP, default route, ACL, tường lửa, VLAN | Kết nối Wi-Fi xong nhưng không tới gateway hoặc mạng khác | IP/mask/gateway, DHCP lease, ARP/ND, bảng route, log ACL |
| **Gateway ↔ Internet** | NAT, WAN, ISP, route ngoài, DNS, proxy | Truy cập LAN tốt nhưng không ra dịch vụ ngoài | Kiểm tra từ host có dây, gateway/WAN status, log NAT, traceroute, HTTP |
| **Dịch vụ Internet** | DNS đích, CDN, TLS, HTTP, ứng dụng | Chỉ một domain, một API hoặc một vùng bị chậm | DNS answer, TCP connect, TLS, HTTP status/timing, log phía dịch vụ |

**Mấu chốt:** kết nối thành công đến SSID chỉ chứng minh thiết bị đã đi qua một số bước của Wi-Fi; nó không bảo đảm đã nhận IP đúng, có default route, phân giải DNS được hoặc ra Internet. Mặt khác, truy cập Internet thất bại không tự chứng minh phần sóng vô tuyến kém.

## 2. Bốn trạng thái không nên gọi chung là «Wi-Fi lỗi»

### 2.1. Không tìm thấy SSID hoặc không liên kết được với AP

Máy khách không thấy SSID, không thực hiện association, hoặc bị từ chối trước khi có kết nối dữ liệu. Hãy kiểm tra SSID có được phát ở khu vực đó không, client hỗ trợ băng tần/kênh và chế độ bảo mật tương ứng không, AP có ngừng phát hoặc đang đổi kênh do DFS không, và log association của AP có ghi lỗi gì.

SSID không hiển thị **không đủ** để kết luận AP mất nguồn: SSID có thể được cấu hình ẩn, chỉ phát trên băng tần khác hoặc thiết bị khách không hỗ trợ kênh đó. Với mạng 6 GHz, yêu cầu hỗ trợ Wi-Fi và bảo mật của client/SSID cũng cần được xác nhận theo thiết kế triển khai.

### 2.2. Đã thấy AP nhưng xác thực hoặc kết nối bảo mật thất bại

Máy có thể nhận beacon và bắt đầu kết nối nhưng thất bại ở WPA/802.1X/EAP hoặc bắt tay khóa. Ví dụ mật khẩu PSK sai, chứng chỉ EAP không đáng tin, tài khoản bị từ chối, AP/RADIUS không liên hệ được. Đây là lỗi **gia nhập WLAN/xác thực**, chưa phải bằng chứng về băng thông ISP.

Với mạng doanh nghiệp, đối chiếu **thời điểm, SSID, BSSID, MAC/định danh client được phép, mã lỗi association/EAP, log RADIUS**. Không yêu cầu người dùng gửi mật khẩu hoặc xuất token/khóa bí mật vào báo cáo.

### 2.3. Đã liên kết Wi-Fi nhưng chưa có IP/gateway hợp lệ

Ứng dụng có thể báo «Connected, no Internet» dù radio hoạt động. Kiểm tra DHCP, IP, subnet mask/prefix, default gateway, DNS server và VLAN/SSID mapping. Ví dụ máy có địa chỉ tự gán `169.254.x.x` trong môi trường IPv4 thường là tín hiệu không nhận được cấu hình IPv4 qua DHCP, nhưng cần xác nhận môi trường có chủ ý dùng địa chỉ link-local hay không. **DHCP thường là dịch vụ trên LAN**, có thể lỗi do VLAN, DHCP relay hoặc DHCP server, không nhất thiết do RF.

### 2.4. Có IP và gateway nhưng Internet chậm hoặc không truy cập được

Lúc này mới có cơ sở so sánh **đường cục bộ** và **đường ra Internet**. Độ trễ lớn tới một đích công cộng có thể do uplink, ISP hoặc máy chủ đích; cũng có thể bắt đầu từ lỗi vô tuyến khiến gói phải truyền lại nhiều lần. Cần ít nhất một phép đo ở từng phía ranh giới, không chỉ đo một website.

## 3. Giới hạn thực sự của sóng Wi-Fi

Wi-Fi là môi trường truyền chung, **half-duplex** ở từng kênh vô tuyến thông thường: nhiều trạm phải tranh chấp quyền dùng airtime, và mỗi khung có thể phải truyền lại nếu không nhận ACK đúng hạn. Do đó, tốc độ «liên kết» hiển thị trên hệ điều hành không bằng tốc độ tải ứng dụng, còn biểu tượng «đủ vạch» không đo được chất lượng mọi khung dữ liệu.

### 3.1. Đọc tín hiệu, nhiễu và khả năng sử dụng kênh

| Chỉ số | Ý nghĩa | Giới hạn khi dùng để kết luận |
| --- | --- | --- |
| **RSSI** (thường hiển thị dBm) | Mức tín hiệu client nhận được từ AP hoặc ngược lại | Mạnh không bảo đảm ít nhiễu, ít retry hay Internet tốt |
| **Noise floor** (dBm) | Mức nền nhiễu mà thiết bị đo ước lượng | Phụ thuộc chipset/driver, nhiều thiết bị không báo đáng tin cậy |
| **SNR** (dB) | Chênh lệch tín hiệu so với nhiễu; cao thường thuận lợi hơn | Không phản ánh đầy đủ các client cùng kênh gây tranh chấp airtime |
| **PHY/link rate** (Mb/s) | Tốc độ mã hóa/điều chế của liên kết tại thời điểm đo | Không phải throughput TCP/HTTP; có overhead, tranh chấp, retransmission |
| **Retry / retransmission** | Khung 802.11 phải phát lại ở MAC do chưa được ACK | Tăng có thể do suy hao, nhiễu, hidden node hoặc tranh chấp, cần thêm số đo |
| **Channel utilization / airtime** | Mức bận của kênh, đôi khi AP đo cả lưu lượng ngoài mạng | Chỉ số từ các hãng khác nhau có cách tính/chu kỳ lấy mẫu khác nhau |
| **BSSID / channel / band** | AP radio nào và kênh nào client đang sử dụng | Một SSID có thể do nhiều AP/băng tần phát; SSID không xác định điểm liên kết |
| **MCS, NSS, channel width** | Điều chế/mã hóa, số spatial streams, bề rộng kênh | Giá trị cao không bảo đảm thông lượng thực nếu môi trường nhiều nhiễu hoặc client không hỗ trợ |

Một số tài liệu vận hành dùng các mốc kinh nghiệm như RSSI quanh **−67 dBm** cho ứng dụng yêu cầu chất lượng ổn định, hoặc dưới **−75 dBm** thì bắt đầu cần xem lại vùng phủ. Đây chỉ là **ngưỡng tham khảo**, không phải quy tắc tuyệt đối: ứng dụng, băng tần, thiết bị, độ nhiễu, hướng đường truyền và phép đo của mỗi hãng khác nhau. Giá trị dBm **âm ít hơn** (ví dụ −55 dBm) biểu thị tín hiệu mạnh hơn −75 dBm.

Không suy luận SNR chính xác chỉ từ RSSI nếu không có số đo nhiễu tin cậy. Khi client đứng gần AP nhưng retry và channel utilization cùng tăng, việc tăng công suất phát thường không giải quyết được nút thắt do tranh chấp kênh.

### 3.2. Phân biệt băng tần, kênh và bề rộng kênh

- **2,4 GHz:** thường xuyên xuyên vật cản tốt hơn trong nhiều môi trường, nhưng phổ ít lựa chọn kênh không chồng lấn, dễ gặp Bluetooth, thiết bị dân dụng và các WLAN lân cận.
- **5 GHz:** nhiều kênh hơn và thường có cơ hội đạt thông lượng cao hơn, song phạm vi phủ thực tế phụ thuộc vật cản, quy định phát sóng và thiết bị. Một số kênh chịu yêu cầu DFS và AP có thể phải chuyển kênh.
- **6 GHz:** thêm phổ cho thiết bị hỗ trợ Wi-Fi 6E/7 và được phép ở khu vực triển khai; phạm vi phủ, kênh và yêu cầu bảo mật không thể suy từ SSID chung của 2,4/5 GHz.
- **Bề rộng kênh 20/40/80/160 MHz:** rộng hơn có thể tăng tốc độ PHY trong điều kiện phù hợp, nhưng cũng chiếm nhiều phổ, tăng nguy cơ đụng độ với mạng khác hoặc giảm khả năng tái sử dụng kênh. Không tự động chọn 80/160 MHz để «tăng tốc» khi khu vực mật độ AP cao.

**Roaming:** khi người dùng di chuyển, client quyết định thời điểm chuyển BSSID theo thuật toán của nó, có thể được hỗ trợ bởi 802.11k/v/r nếu hai phía và cấu hình cho phép. Mất gói ngắn lúc roam không đồng nghĩa ISP mất kết nối. Ghi BSSID cũ/mới, timestamp, RSSI và log AP/controller để xác minh.

## 4. Đo từ thiết bị đang gặp lỗi trước khi rời khỏi Wi-Fi

Muốn so sánh có ý nghĩa, ghi **thiết bị, SSID, BSSID, band/channel, vị trí, thời gian, IP/gateway, loại ứng dụng, biểu hiện lỗi**. Nếu nhiều AP phát cùng SSID, hãy ghi BSSID; di chuyển giữa các AP trong khi đo có thể làm kết quả thay đổi.

### 4.1. Windows

Trong PowerShell hoặc Command Prompt:

~~~powershell
# Xem SSID, BSSID, radio, channel, signal, tốc độ liên kết hiện tại:
netsh wlan show interfaces

# Xem IP, gateway, DHCP, DNS của các adapter:
ipconfig /all

# Xem bảng định tuyến khi cần xác nhận default route:
route print

# Sau khi đã xác nhận địa chỉ gateway thực tế, ví dụ 192.0.2.1:
ping -n 20 192.0.2.1

# Kiểm tra DNS và kết nối TCP/HTTPS:
Resolve-DnsName example.com
Test-NetConnection -ComputerName example.com -Port 443
curl.exe -v --connect-timeout 5 --max-time 15 https://example.com/
~~~

`192.0.2.1` thuộc dải IP dành cho tài liệu và **phải thay bằng gateway thật** trước khi chạy. `netsh wlan` hiện tín hiệu theo phần trăm trên nhiều bản Windows; phần trăm này không thể chuyển thành RSSI dBm một cách chính xác cho mọi chipset. Không dựa chỉ vào giá trị đó để kết luận đường vô tuyến tốt/xấu.

### 4.2. Linux với NetworkManager hoặc iw

~~~bash
# Xác định interface Wi-Fi thực tế; tên có thể là wlan0, wlp2s0, ...
nmcli device status
ip -br address
ip route

# Thay wlan0 bằng interface đã xác định:
iw dev wlan0 link

# Một số driver cho phép xem thống kê từ associated station:
iw dev wlan0 station dump

# Xác nhận kết nối đến gateway thật đã tìm trong ip route:
ping -c 20 -i 0.5 192.0.2.1

# Kiểm tra DNS và giao dịch HTTPS độc lập:
getent ahosts example.com
curl -v --connect-timeout 5 --max-time 15 https://example.com/
~~~

Lệnh `iw` yêu cầu driver/nl80211 hỗ trợ và có thể không có trên container hoặc máy khác. `station dump` trên client có thể không cung cấp tất cả bộ đếm retry hoặc noise, trong khi phía AP có thể có nhiều dữ liệu hơn. `nmcli` chỉ hiện diện nếu dùng NetworkManager. Nếu công cụ thiếu hoặc bị hạn chế quyền, báo rõ **giới hạn phép đo**; không coi đó là lỗi mạng.

Trên macOS hoặc thiết bị di động, có thể dùng Wireless Diagnostics/công cụ Wi-Fi chẩn đoán do hệ điều hành cung cấp, kết hợp trạng thái IP, gateway và log AP. Không giả định điện thoại luôn hiển thị RSSI, kênh hoặc số retry chi tiết.

### 4.3. Tránh những kết luận sai từ phép đo cục bộ

| Phép đo | Điều nó thực sự quan sát | Điều chưa chứng minh |
| --- | --- | --- |
| Nhìn thấy SSID | Có beacon/probe response trong phạm vi nhận của client | Xác thực thành công, có IP, DHCP/DNS/Internet hoạt động |
| Wi-Fi «connected» | Client đã hoàn tất một số bước liên kết/bảo mật theo trạng thái hệ điều hành | Gateway, route, WAN, DNS đều tốt |
| `ping` gateway | Một luồng ICMP đến gateway và nhận phản hồi trong thời gian thử | Mọi loại traffic, TCP/UDP và Internet chắc chắn tốt; gateway có thể hạn chế ICMP |
| `ping` 1.1.1.1 hoặc địa chỉ công cộng | ICMP tới địa chỉ ngoài được chọn | DNS, HTTPS và mọi dịch vụ khác hoạt động; đích có thể chặn/giới hạn ICMP |
| `curl` tới một URL | Giao dịch HTTP(S) qua đường thực tế của client tại thời điểm thử | Cả Internet đều lỗi hoặc cả Internet đều tốt; URL có thể qua CDN/proxy |
| Speed test Internet | Thông lượng đầu-cuối tới server đo qua cả Wi-Fi, LAN, WAN, ISP | Chính xác đoạn nào đang nghẽn |

**Nguyên tắc:** một phép đo đầu-cuối chậm nói rằng **có nút thắt trên một hoặc nhiều chặng**, không chỉ ra vị trí của nó.

## 5. Thiết kế phép thử để tách phần vô tuyến khỏi đường Internet

Tốt nhất nên có **một máy chủ đo trong LAN nối dây** (cùng miền mạng phù hợp), **một máy khách có dây dùng chung gateway/WAN**, và **máy khách Wi-Fi gặp lỗi**. Giữ thời điểm và tải hệ thống gần nhau để tránh so sánh sai do giờ cao điểm.

~~~mermaid
flowchart TB
    WF["Client Wi-Fi"] -->|"Đo A: đến server LAN"| LAN["Server LAN có dây\nđiểm đo được kiểm soát"]
    WF -->|"Đo B: tới Internet"| NET["Internet endpoint"]
    WD["Client có dây\ncùng VLAN/đường egress nếu có thể"] -->|"Đo C: tới Internet"| NET
    AP["AP, Ethernet uplink, switch"] -. "A/B có thể đi qua" .-> WF
    GW["Gateway, firewall, ISP"] -. "B/C đi qua" .-> NET
~~~

Để tránh nhầm, cần nhớ **đo A** từ client Wi-Fi đến server LAN có dây vẫn đi qua AP và đường Ethernet/switch nội bộ, không chỉ riêng không khí vô tuyến. Nếu đo A chậm, cần tiếp tục phân biệt RF với AP uplink, VLAN, switch hoặc chính server LAN. Tuy nhiên đo A hữu ích vì **không phải đi qua WAN/ISP** khi server được đặt đúng trong LAN.

### 5.1. Dùng iperf3 khi có máy chủ LAN và được phép tạo lưu lượng

Ví dụ trên **server LAN có dây** đã được đội vận hành cho phép:

~~~bash
# Trên máy chủ đo ở LAN: mở listener TCP iperf3 (mặc định cổng 5201).
iperf3 -s
~~~

Từ máy Wi-Fi:

~~~bash
# 192.0.2.20 là IP minh họa của server LAN có dây.
# Phép thử TCP có thể dùng nhiều băng thông: chỉ chạy trong thời gian được phép.
iperf3 -c 192.0.2.20 -t 10

# Thử chiều server -> client để xem khác biệt theo hướng:
iperf3 -c 192.0.2.20 -t 10 -R
~~~

Trước khi chạy phải thay IP ví dụ bằng địa chỉ thật, xác nhận cổng TCP 5201 được phép, và đảm bảo server không bị giới hạn CPU, NIC, disk hoặc kết nối. Trong môi trường đông người dùng, thử thông lượng tối đa có thể gây ảnh hưởng; chỉ đo trong khung giờ/điều kiện được phê duyệt và có thể giảm thời lượng, giới hạn lưu lượng bằng phương pháp phù hợp. **Kết quả iperf3 TCP là thông lượng luồng thử nghiệm**, chịu ảnh hưởng cả TCP, CPU, driver và đường LAN; không phải con số PHY/radio thuần túy.

Đo thêm từ máy có dây đến **cùng server LAN**, cùng công cụ và thời điểm. Nếu cả hai client đều chậm tới server, nghi ngờ server, switch hoặc LAN trước khi quy lỗi RF. Nếu máy có dây đạt tốc độ bình thường, Wi-Fi thấp kèm retry/channel utilization cao, bằng chứng hướng mạnh hơn vào Wi-Fi/AP. Thử chiều đi và về có thể tách khác biệt truyền của client/AP hoặc uplink bất đối xứng.

### 5.2. So sánh độ trễ nội bộ và độ trễ Internet

~~~bash
# Chạy trên Linux sau khi xác minh gateway thật:
ping -c 30 -i 0.2 192.0.2.1

# Đích Internet chỉ dùng khi chính sách cho phép và thực sự đáp ứng ICMP:
ping -c 30 -i 0.2 1.1.1.1

# Đo mốc DNS, TCP, TLS, TTFB và mã HTTP của một giao dịch HTTPS:
curl -sS -o /dev/null \
  -w 'remote_ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s http=%{http_code}\n' \
  --connect-timeout 5 --max-time 20 https://example.com/
~~~

Các IP gateway trong ví dụ phải thay theo hệ thống. `1.1.1.1` là địa chỉ công cộng của dịch vụ DNS Cloudflare, nhưng ở đây chỉ làm **đích kiểm tra ICMP khi có quyền và đích phản hồi**; không suy ra DNS hoạt động từ việc ping IP đó. Các mốc `curl` là thời gian **tính từ đầu giao dịch**, không phải thời gian riêng biệt từng pha; nếu dùng proxy, redirect, tái sử dụng kết nối hoặc HTTP/3, việc diễn giải phải theo kết nối thực tế.

Không so riêng độ trễ ping gateway với ping Internet rồi khẳng định ISP chậm: ICMP có thể bị ưu tiên khác nhau, còn tuyến tới hai đích khác nhau. Ưu tiên **xu hướng, độ mất gói, độ dao động và phép đo đối chứng**, kết hợp log giao thức thật của ứng dụng.

### 5.3. Ma trận so sánh quan trọng nhất

| Wi-Fi → server LAN có dây | Client có dây → server LAN | Wi-Fi → Internet | Client có dây → Internet | Hướng điều tra ưu tiên |
| --- | --- | --- | --- | --- |
| Chậm | Tốt | Chậm | Tốt | Đường Wi-Fi/AP-uplink đến LAN; xem RSSI/SNR, retry, kênh, AP Ethernet, client |
| Tốt | Tốt | Chậm | Chậm | Gateway, WAN/ISP, proxy, DNS hoặc dịch vụ ngoài (nếu cùng đường egress) |
| Tốt | Tốt | Chậm | Tốt | Khác biệt của client Wi-Fi về DNS, proxy, VPN, chính sách theo SSID/VLAN/NAT, hoặc biến động RF không bắt được trong phép đo LAN |
| Chậm | Chậm | Chậm | Chậm | Server LAN đo có thể là nút thắt của phép thử nội bộ; đồng thời kiểm tra LAN chung, gateway và tải hệ thống |
| Tốt | Tốt | Tốt | Tốt | Lỗi có thể đã hết, xảy ra từng lúc hoặc giới hạn ở endpoint/ứng dụng nhất định; cần timestamp và log ứng dụng |

**Điều kiện tiên quyết:** kết luận trong bảng chỉ đáng tin nếu các client đang dùng cùng VLAN/chính sách egress hoặc sự khác biệt được ghi nhận; server LAN hoạt động tốt; các phép đo có cùng kiểu tải và thời điểm hợp lý. Ví dụ Wi-Fi dùng SSID khách và máy có dây thuộc VLAN nội bộ có firewall khác thì hai đường ra Internet **không thực sự tương đương**.

## 6. Khi vấn đề là Wi-Fi: tìm ra loại giới hạn vô tuyến

Đừng vội chuyển ngay sang cấu hình kênh. Ghi số đo RF **tại thời điểm lỗi xảy ra**, trên **đúng BSSID** đang phục vụ client:

1. **Vùng phủ yếu:** RSSI xấu, SNR thấp, MCS/link rate giảm, lỗi tăng khi đi xa AP hoặc có tường chắn. Thử so sánh tại vị trí gần AP nhưng giữ cùng BSSID nếu có thể.
2. **Kênh bận/đông client:** RSSI có thể mạnh nhưng channel utilization và thời gian chờ airtime cao, retry/latency tăng vào giờ đông. Kiểm tra số client đang hoạt động, ứng dụng tải nặng và thống kê kênh từ AP/controller.
3. **Nhiễu/chồng kênh/hidden node:** tỷ lệ retry tăng, throughput giảm, có thể khác giữa 2,4/5/6 GHz. Nhiễu không phải lúc nào cũng được thể hiện bằng noise floor của client; nên đối chiếu phổ/kênh, log AP và phép đo nhiều thời điểm.
4. **Roaming không ổn định:** mất kết nối ngắn khi client chuyển BSSID, thay đổi IP/VLAN hoặc kiểm tra chính sách 802.1X khi roam. Thu timestamp và sự kiện roam; đo lúc client đứng yên để có đối chứng.
5. **Vấn đề riêng một thiết bị:** driver, firmware, khả năng hỗ trợ chuẩn/kênh, chế độ tiết kiệm pin, VPN hoặc proxy riêng. So cùng vị trí, cùng SSID/BSSID với một client khác; không kết luận lỗi AP chỉ vì một laptop chậm.
6. **AP hoặc đường nối của AP:** cổng uplink thương lượng ở tốc độ thấp, lỗi CRC, packet drops, PoE thiếu công suất, AP reboot, tunnel/controller chập chờn. Vẫn có thể thấy Wi-Fi mạnh vì radio hoạt động trong khi dữ liệu ra LAN không ổn định.

Trường hợp AP báo nhiều lần retry, muốn kết luận RF là nguyên nhân phải kiểm tra thêm **nguồn số liệu và thời điểm**. Bộ đếm retry tích lũy từ lúc boot không phản ánh riêng khoảng lỗi nếu chưa tính chênh lệch theo thời gian hoặc tỷ lệ trên số frame.

## 7. Khi RF tốt nhưng truy cập Internet thất bại

Sau khi chứng minh luồng nội bộ đến server LAN tốt, hãy đi theo các tầng:

### 7.1. IP, DHCP, gateway và routing

- **Có đúng IP/prefix, gateway và DNS chưa?** Địa chỉ DHCP sai scope hoặc khác VLAN có thể khiến máy không ra ngoài dù kết nối Wi-Fi hoàn tất.
- **ARP/Neighbor Discovery tới gateway có hoạt động không?** Trong IPv4, nếu không học được MAC gateway, tập trung vào VLAN, client isolation, ACL hoặc vấn đề LAN thay vì vội quy lỗi WAN.
- **Default route có trỏ đúng gateway/VPN không?** VPN split-tunnel/full-tunnel hoặc nhiều adapter cùng default route có thể thay đổi đường egress của một client.
- **SSID có captive portal hoặc client isolation không?** Một SSID khách có thể chặn LAN, buộc xác nhận portal trước khi cấp Internet hoặc áp dụng ACL theo danh tính; đây là hành vi/chính sách, không phải lúc nào cũng là sự cố RF.

### 7.2. DNS so với kết nối IP

~~~bash
# Hỏi DNS qua resolver được cấu hình cho client Linux:
getent ahosts example.com

# Nếu có dig, xem câu trả lời A/AAAA và mã DNS:
dig example.com A
dig example.com AAAA

# Theo dõi giao dịch HTTPS tới hostname (có DNS, TCP/TLS và HTTP):
curl -v --connect-timeout 5 --max-time 15 https://example.com/
~~~

Nếu phân giải hostname thất bại nhưng kết nối IP đến một đích đã biết vẫn được, nghi ngờ DNS hoặc chính sách ứng dụng/proxy; không thay DNS công cộng ngay trên mạng doanh nghiệp vì có thể có split DNS, DNSSEC, quy định nội bộ hoặc mạng chỉ cho resolver được chỉ định. `dig` và ứng dụng có thể dùng cơ chế phân giải khác nhau (`/etc/hosts`, DoH, proxy hoặc cache), nên kiểm tra từ chính ứng dụng lỗi.

Nếu có DNS answer đúng nhưng không thiết lập được TCP, kiểm tra gateway, NAT/ACL/firewall, tuyến WAN và trạng thái upstream. Lưu ý ping Internet thất bại không tự chứng minh HTTPS không kết nối được.

### 7.3. Kiểm tra TCP, TLS, HTTP và đích ngoài

Một giao dịch có thể:

- **TCP timeout:** chưa chứng minh đường đến IP:port hoàn tất; kiểm tra egress firewall, NAT, routing, sự cố ISP hoặc host đích.
- **TLS certificate verify failed:** TCP có thể đã kết nối, lỗi nằm ở xác minh TLS, chứng chỉ hoặc proxy can thiệp HTTPS; không dùng tùy chọn bỏ xác minh làm giải pháp.
- **HTTP 401/403:** máy chủ hoặc gateway nhận yêu cầu và từ chối theo xác thực/chính sách; đây không phải bằng chứng sóng yếu.
- **HTTP 502/504:** proxy/gateway có vấn đề liên hệ upstream hoặc chờ phản hồi; cần xem request ID/log gateway và backend.
- **HTTP 200 nhưng chậm:** TTFB, nội dung tải lớn, cache, server/CDN, lưu lượng hoặc proxy đều có thể là nguyên nhân. So với một endpoint khác và máy có dây cùng WAN.

Trên mạng Wi-Fi công cộng, captive portal có thể trả redirect hoặc chặn một số URL trước khi đăng nhập; trình duyệt có thể hiển thị «No Internet» dù liên kết đến AP vẫn tốt. Phải ghi rõ **thành phần nào trả thông báo**.

## 8. Bốn tình huống chẩn đoán có số liệu

### Tình huống A — Sóng mạnh nhưng Wi-Fi vẫn chậm

**Quan sát giả định:** Laptop ở cách AP vài mét, hiển thị RSSI −55 dBm; máy có dây cùng VLAN truy cập Internet 200 Mb/s; laptop đo tới server LAN có dây chỉ đạt 12 Mb/s. Controller ghi channel utilization cao, retry tăng mạnh giờ cao điểm, nhiều client trên cùng kênh 2,4 GHz.

**Kết luận có căn cứ:** nút thắt xảy ra **trước WAN**, trong miền Wi-Fi/AP hoặc đường LAN đầu gần; các số liệu airtime/retry phù hợp giả thuyết kênh bị tranh chấp. Chưa đủ dữ liệu để chọn một kênh mới cụ thể. Kiểm tra số client, lưu lượng/kênh, BSSID, AP uplink và thử có kiểm soát trên băng tần khác để xác nhận.

### Tình huống B — Wi-Fi LAN bình thường, cả máy có dây cũng không ra Internet

**Quan sát giả định:** Client Wi-Fi và client có dây đều đạt thông lượng bình thường tới server LAN; cả hai không thiết lập được TCP đến một dịch vụ ngoài; dashboard gateway báo WAN interface down đúng thời điểm.

**Kết luận có căn cứ:** mạng truy cập nội bộ hoạt động ở các phép thử này; sự cố phù hợp đường WAN/gateway hoặc upstream. Kiểm tra cổng WAN, log gateway/ISP, định tuyến và NAT trước khi thay cấu hình sóng. Nếu chỉ một đích ngoài lỗi, vẫn cần loại trừ sự cố dịch vụ đích thay vì kết luận toàn bộ ISP mất mạng.

### Tình huống C — Chỉ Wi-Fi SSID khách không vào được một API

**Quan sát giả định:** Truy cập server LAN nội bộ bị cấm theo thiết kế SSID khách; Wi-Fi vẫn vào các website thông thường. API doanh nghiệp trả HTTP 403 trên SSID khách nhưng HTTP 200 từ LAN nhân viên. RSSI tốt, retry thấp, HTTPS hoàn tất tới gateway.

**Kết luận có căn cứ:** khác biệt chính sách/authorization hoặc firewall/WAF theo mạng nguồn đáng nghi hơn RF. Không dùng phép thử tới server LAN bị cấm để đánh giá tốc độ Wi-Fi; sử dụng endpoint đo được cấp phép trên cùng vùng bảo mật, đối chiếu request ID và log gateway.

### Tình huống D — Mất kết nối theo lúc người dùng di chuyển

**Quan sát giả định:** Laptop đang gọi VoIP; thời điểm âm thanh bị đứt trùng với sự kiện chuyển BSSID từ AP-1 sang AP-2. Cổng WAN và máy có dây không ghi nhận mất kết nối; RSSI AP-1 giảm trước khi roam, log cho thấy xác thực lại mất thời gian.

**Kết luận có căn cứ:** vấn đề liên quan roaming và xử lý WLAN/authentication. Kiểm tra độ phủ chồng lấn, chính sách 802.1X, hỗ trợ 802.11k/v/r và driver client; không mặc nhiên đổi nhà cung cấp Internet hoặc tắt các cơ chế bảo mật.

## 9. Những lỗi đo đạc thường làm chẩn đoán sai

| Cách đo sai | Vì sao dễ kết luận nhầm | Cách làm tốt hơn |
| --- | --- | --- |
| So tốc độ Wi-Fi hôm nay với tốc độ LAN tuần trước | Khác thời điểm, tải, server đo, ISP và cấu hình | Đo Wi-Fi/LAN gần cùng thời điểm, cùng endpoint và ghi chép điều kiện |
| Chỉ nhìn số vạch Wi-Fi | Không quan sát contention, retries, uplink hoặc WAN | Ghi RSSI/SNR, BSSID, kênh, retry, đo LAN và Internet |
| Ping một máy công cộng không trả lời rồi kết luận mất Internet | ICMP có thể bị rate-limit/chặn | Kiểm HTTPS/TCP và đối chiếu nhiều đích đã biết |
| Dùng speed test Internet để kết luận do Wi-Fi | Phép đo gồm radio, LAN, WAN và server đo | Đo tới server LAN có dây để loại WAN, rồi so client có dây |
| Dùng máy có dây ở VLAN quản trị làm đối chứng cho SSID khách | ACL, proxy, NAT và định tuyến khác | Cố gắng so cùng policy egress; ghi khác biệt bắt buộc |
| Bắt gói ở laptop nhưng không thấy retry 802.11 | Driver/capture thông thường có thể chỉ thấy Ethernet đã giải mã, không có radiotap | Dùng thống kê AP/controller, hoặc monitor mode/capture được cấp phép |
| Chỉ xem snapshot retry hoặc RSSI sau khi lỗi đã qua | Mất dấu thời điểm xảy ra sự cố | Gắn timestamp, thu chuỗi số liệu, thử tái hiện có kiểm soát |
| Thay DNS, kênh, công suất và khởi động lại AP cùng lúc | Không còn biết thay đổi nào tác động tới lỗi | Giữ baseline, kiểm từng giả thuyết, đổi từng biến có phê duyệt |

Lưu ý: capture trên interface Wi-Fi client ở chế độ managed có thể chỉ thấy gói IP/Ethernet sau xử lý của driver; muốn quan sát beacon, management frame, retry bit hoặc handshake 802.11 thường cần thiết bị/driver/capture hỗ trợ monitor mode và quyền thích hợp. Khi bắt gói, giới hạn thời gian, bộ lọc và bảo vệ dữ liệu vì có thể chứa địa chỉ MAC, metadata hoặc thông tin nhạy cảm.

## 10. Quy trình chẩn đoán có thể áp dụng tại hiện trường

~~~mermaid
flowchart TD
    A["Ghi người dùng, thiết bị, vị trí, SSID/BSSID, thời điểm"] --> B{"Thấy và liên kết Wi-Fi được?"}
    B -- "Không" --> B1["Xem sóng, kênh, hỗ trợ client, association/auth log"]
    B -- "Có" --> C{"IP, DNS, gateway, route hợp lệ?"}
    C -- "Không" --> C1["Xem DHCP, VLAN/SSID mapping, ACL, client config"]
    C -- "Có" --> D["Đo đến server LAN có dây + kiểm RF/AP uplink"]
    D --> E{"LAN cục bộ có ổn định?"}
    E -- "Không" --> E1["Tách RF, AP uplink, switch/VLAN, server LAN bằng đối chứng"]
    E -- "Có" --> F["So Internet từ Wi-Fi và máy có dây cùng đường egress"]
    F --> G{"Cả hai đều lỗi/chậm?"}
    G -- "Có" --> G1["Xem gateway, WAN/ISP, NAT/DNS/proxy, endpoint ngoài"]
    G -- "Không" --> H["Xem SSID policy, VPN, DNS client, proxy, IPv4/IPv6, biến động Wi-Fi"]
    B1 --> Z["Thu log, packet, metric; chứng minh giả thuyết trước khi thay cấu hình"]
    C1 --> Z
    E1 --> Z
    G1 --> Z
    H --> Z
~~~

Phiếu ghi nhận tối thiểu:

~~~text
Thời gian / múi giờ / người hoặc thiết bị gặp lỗi:
Vị trí vật lý / SSID / BSSID / band / channel:
AP/controller, firmware hoặc driver liên quan (nếu biết):
RSSI/SNR (nếu đo được), retry, channel utilization, số client:
IP/prefix / gateway / DNS / DHCP / VPN / proxy:
Đường đi AP -> LAN -> gateway -> WAN/ISP:
Kết quả đến gateway và server LAN có dây:
Kết quả đối chứng từ client có dây (cùng policy egress?):
Kết quả DNS/TCP/TLS/HTTP tới đích ngoài, thời gian và request ID:
Điều đã chứng minh / giả thuyết còn lại:
Phép đo tiếp theo / thay đổi được phép / tiêu chí xác nhận:
~~~

## 11. Bài tập thực hành và đáp án

1. **Máy kết nối SSID, RSSI mạnh, không có IPv4 hợp lệ:** việc đầu tiên là kiểm tra gì?  
   **Đáp án:** kiểm tra DHCP, địa chỉ IP/gateway, mapping VLAN và log trao đổi DHCP. Không thể coi việc đã liên kết radio là bằng chứng WAN lỗi; cũng không đổi kênh khi chưa thấy vấn đề RF.

2. **Tới server LAN có dây chỉ đạt 8 Mb/s, máy có dây cùng LAN đạt 300 Mb/s, retry Wi-Fi tăng:** nghi ngờ gì?  
   **Đáp án:** một nút thắt trên đường client Wi-Fi/AP hoặc uplink AP; kiểm tra RSSI/SNR, airtime/channel, driver, BSSID, cổng Ethernet AP. Đối chứng chưa đủ để quy trách nhiệm hoàn toàn cho nhiễu sóng.

3. **Cả laptop Wi-Fi và desktop có dây tải từ hai website ngoài đều rất chậm; cùng lúc truy cập LAN ổn:** tìm ở đâu trước?  
   **Đáp án:** gateway/WAN/ISP, NAT, DNS/proxy hoặc tuyến ngoài, với phép đo/log thêm để phân biệt. Giả thuyết lỗi radio ít phù hợp hơn nếu client có dây dùng cùng egress cũng chậm.

4. **Chỉ một website không mở được, các trang khác bình thường, từ Wi-Fi và máy có dây đều giống nhau:** nên kết luận Internet hỏng không?  
   **Đáp án:** chưa. Kiểm tra DNS của hostname đó, TCP/TLS/HTTP, proxy/CDN và trạng thái dịch vụ đích. Có thể là lỗi ứng dụng hoặc định tuyến riêng đến endpoint.

5. **Trong lúc đi từ phòng A sang B, cuộc gọi đứt 2 giây, cùng lúc BSSID thay đổi:** dữ kiện tiếp theo là gì?  
   **Đáp án:** timestamp roam, RSSI hai AP, log xác thực và khả năng hỗ trợ các cơ chế roaming; so với tình huống đứng yên. Một sự kiện roam trùng thời gian là bằng chứng mạnh, nhưng cần log để phân biệt do RF, 802.1X hay thiết bị.

6. **Thiết bị có Wi-Fi signal 90% nhưng tốc độ tới máy LAN thấp:** có mâu thuẫn không?  
   **Đáp án:** không. Signal chỉ phản ánh một mặt của liên kết; airtime tranh chấp, retry, AP uplink hoặc client đều có thể hạn chế thông lượng. So thêm channel utilization, PHY rate, retry, kết quả chiều upload/download và LAN có dây.

## 12. Điều cần ghi nhớ

Để phân biệt giới hạn vô tuyến và đường ra Internet, phải **đặt phép thử ở hai phía ranh giới**: client Wi-Fi → mạng LAN có dây (để giảm ảnh hưởng WAN), rồi client Wi-Fi/máy có dây → Internet (để đối chiếu phần gateway/WAN/ISP). Sau đó dùng RSSI, SNR, retry, channel utilization, log AP/controller, thông tin IP/DNS/route và phép đo TCP/TLS/HTTP để phân đoạn tiếp nơi hỏng.

Sóng mạnh không đồng nghĩa tốc độ tốt; tốc độ Internet thấp không đồng nghĩa lỗi sóng; truy cập LAN tốt cũng không đảm bảo DNS, NAT hoặc dịch vụ ngoài hoạt động. Giá trị của một kết luận chẩn đoán nằm ở **nguồn đo, chặng đã đo, thời điểm, phép đối chứng và giới hạn bằng chứng**, không nằm ở việc khởi động lại thiết bị hay thay cấu hình nhanh đến mức nào.
