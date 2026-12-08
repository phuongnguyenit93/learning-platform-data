# Chọn công cụ theo tầng mạng và câu hỏi cần trả lời

## Mục tiêu bài học

Khi một người dùng báo “không vào được ứng dụng”, việc mở terminal và chạy hàng loạt lệnh chưa chắc tạo ra thông tin hữu ích. Mỗi công cụ chỉ quan sát được **một phần của đường đi**; kết quả thành công ở một phần không chứng minh toàn bộ dịch vụ hoạt động, còn kết quả thất bại thường chưa chỉ rõ thiết bị nào gây lỗi.

Trong chương **Bộ công cụ** của mô-đun **NETWORK_TROUBLESHOOTING**, bài học này hướng dẫn lựa chọn phép đo theo **câu hỏi cần trả lời**. Quy trình xuyên suốt là xác nhận triệu chứng và phạm vi ảnh hưởng, kiểm tra IP/routing, DNS, TCP, TLS, HTTP, sau đó đối chiếu gói tin và log để khoanh vùng nguyên nhân bằng bằng chứng.

Sau bài này, bạn có thể:

- Chọn **một hoặc vài công cụ phân biệt được các giả thuyết**, thay vì chạy mọi công cụ rồi đoán.
- Nhận biết lớp nào đã được xác minh và lớp nào vẫn chưa có bằng chứng.
- Đọc đúng ý nghĩa của `ping`, `traceroute`, `ip route`, `Resolve-DnsName`, `dig`, `Test-NetConnection`, `nc`, `openssl`, `curl`, `tcpdump`/Wireshark và log.
- Tổ chức phép thử đối chứng giữa máy lỗi và máy tốt, ghi nhận thời điểm, IP thực tế, cổng, giao thức, thông báo lỗi và giới hạn kết luận.
- Tạo ghi chú sự cố đủ cụ thể để người khác có thể lặp lại phép đo và xác minh giả thuyết.

> **Nguyên tắc làm việc:** Bắt đầu bằng câu hỏi “Cần phân biệt hai khả năng nào?”, rồi chọn phép thử có kết quả khác nhau trong hai khả năng đó. Không thay DNS, route, firewall, VPN hay cấu hình ứng dụng chỉ vì một lệnh vừa thất bại.

## 1. Dùng mô hình tầng mạng đúng mục đích

Các tầng trong bảng dưới đây là **mô hình thực hành**, không phải bản ánh xạ cứng từng công cụ vào một tầng OSI. DNS về mặt giao thức là dịch vụ tầng ứng dụng, nhưng được kiểm tra trước khi tạo kết nối tới hostname; TLS nằm trên transport và dưới HTTP; HTTP/3 dùng QUIC trên UDP thay vì TCP.

| Phạm vi kiểm tra | Câu hỏi chính | Công cụ thường dùng | Điều công cụ **không** tự chứng minh |
| --- | --- | --- | --- |
| Vật lý và liên kết cục bộ | Interface có hoạt động? Máy có vào đúng Wi-Fi/VLAN? Có trao đổi với next hop? | Trạng thái NIC/Wi-Fi, `ip link`, `Get-NetAdapter`, `ip neigh`, `arp`, log switch/AP | Không chứng minh Internet hay dịch vụ đích đang tốt |
| Địa chỉ IP và đường đi | IP/prefix/gateway có phù hợp? Gói đi interface và route nào? | `ip addr`, `ip route get`, `ip rule`, `ipconfig /all`, `route print` | Route tồn tại chưa chứng minh các hop chuyển tiếp được |
| Khả năng đến đích theo IP | Có phản hồi ICMP? Đường đi biểu kiến qua những hop nào? | `ping`, `traceroute`, `tracert`, `tracepath`, `mtr` | ICMP bị lọc không đồng nghĩa TCP/HTTPS hỏng |
| Phân giải tên | Tên miền trả A/AAAA/CNAME gì? Resolver nào dùng? | `dig`, `resolvectl`, `getent`, `Resolve-DnsName`, `nslookup` | Có IP không đồng nghĩa kết nối hoặc ứng dụng hoạt động |
| Transport | Bắt tay TCP tới đúng IP:cổng có thành công? | `Test-NetConnection`, `nc`, `ss`, `Get-NetTCPConnection`, capture SYN/SYN-ACK/RST | TCP 443 mở chưa chứng minh TLS và HTTP thành công |
| TLS/định danh | Bắt tay TLS có hoàn tất? SNI và chứng chỉ có khớp hostname? | `openssl s_client`, `curl -v`, nhật ký TLS của proxy/ingress | TLS thành công chưa xác nhận HTTP hoặc thao tác nghiệp vụ |
| HTTP và ứng dụng | Request nào thất bại? Status, redirect, độ trễ, backend và request ID? | `curl`, DevTools, access/error log, APM/tracing | HTTP 200 trang chủ chưa chứng minh chức năng đăng nhập/thanh toán tốt |
| Gói tin và telemetry liên tầng | Gói có tới/đi khỏi điểm quan sát? Hai đầu đang bất đồng ở đâu? | `tcpdump`, Wireshark, log firewall, DNS, load balancer, hệ điều hành, metric | Không thấy gói ở một nơi chưa chứng minh nó không tồn tại ở chỗ khác |

**Lớp thấp hơn tốt không kéo theo lớp cao hơn tốt.** Máy có địa chỉ IP và ping gateway thành công vẫn có thể sai DNS; TCP 443 thông vẫn có thể TLS lỗi; TLS thông vẫn có thể HTTP 503; trang chủ HTTP 200 vẫn có thể đăng nhập thất bại. Ngược lại, nếu TLS đã thương lượng thành công qua TCP tới đúng IP và cổng, đã có bằng chứng đường TCP của phiên đó hoạt động tại thời điểm đo.

## 2. Chuyển triệu chứng thành câu hỏi chẩn đoán

Đầu tiên thống nhất **một thao tác cần tái hiện**: ví dụ mở `https://api.example.com/health` hoặc đăng nhập theo kịch bản thử nghiệm. Các hostname `example.com`, IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` trong bài được dành cho tài liệu minh họa; khi thực hành phải thay bằng giá trị thật của hệ thống được phép kiểm tra.

Một phiếu thông tin tối thiểu nên có:

| Thông tin | Ví dụ ghi nhận |
| --- | --- |
| Hành động và kết quả mong đợi | GET `https://api.example.com/health` trả 200 kèm nội dung kiểm tra đúng |
| Kết quả thực tế | Trình duyệt báo lỗi tên miền, hoặc curl `code=000`, hoặc máy chủ trả 502 |
| Nguồn | Laptop Windows, Wi-Fi VLAN 20, có/không VPN/proxy, tài khoản thử nghiệm |
| Đích | Hostname, port, IP được kết nối thực, HTTP method và đường dẫn |
| Mốc thời gian | 10:15 UTC+7; lỗi liên tục hay gián đoạn |
| Điểm đối chứng | Máy khác cùng mạng, hoặc cùng máy trên mạng khác được phép sử dụng |
| Bằng chứng | Lệnh đã dùng, exit code, stderr, HTTP status, request ID và log liên quan |

**Không thay nhiều biến trong một phép đối chứng.** So sánh hai máy phải giữ URL/tài khoản/mạng tương đương; so sánh hai mạng phải cố giữ máy/tài khoản/URL; so sánh hai IP của dịch vụ HTTPS phải giữ hostname trong URL, TLS SNI và HTTP Host.

### Bảng chọn phép thử đầu tiên theo triệu chứng

| Triệu chứng quan sát được | Câu hỏi phân biệt cần trả lời | Phép thử ưu tiên |
| --- | --- | --- |
| Mất kết nối ngay khi cắm cáp/kết nối Wi-Fi | Interface, địa chỉ IP và next hop có đúng không? | Trạng thái adapter → địa chỉ/gateway → bảng route → ARP/NDP |
| Chỉ tên miền không hoạt động | Máy khách phân giải tên được không? Kết quả DNS và đường IP có khác nhau? | Resolver thực tế → A/AAAA → phép thử giữ hostname nhưng ép IP qua `curl --resolve` |
| DNS thành công nhưng kết nối timeout | SYN có được gửi và nhận SYN-ACK không? Có đi đúng tuyến không? | Route, TCP probe, log firewall, packet capture tại nguồn/đích |
| Báo lỗi chứng chỉ hoặc TLS alert | Bắt tay TLS và xác minh tên chứng chỉ có hợp lệ không? | `openssl s_client` có SNI + hostname verification, `curl -v` |
| HTTP 401/403 | Có phải kết nối mạng thất bại hay chính sách truy cập từ chối? | HTTP headers/status, log xác thực/WAF, so tài khoản và IP nguồn |
| HTTP 502/503/504 | Proxy có tới backend không? Backend nào, request ID nào lỗi? | `curl` ghi thời gian, reverse proxy/access/error log, APM và health backend |
| Lỗi lúc có lúc không | Có phụ thuộc IP/CDN edge, vùng, phiên bản, thời gian hay transport không? | Lặp phép đo có timestamp và IP thực kết nối, phân nhóm log/metric |
| Chỉ trình duyệt lỗi, curl tốt | Trình duyệt có dùng proxy/DoH/HTTP3/cookie/certificate store khác? | Browser DevTools, cấu hình trình duyệt, so HTTP version/proxy/địa chỉ |

Một dấu hiệu có thể tương ứng nhiều nguyên nhân. Chẳng hạn timeout không chỉ ra chính xác firewall nào chặn; 403 có thể do ứng dụng, reverse proxy hoặc WAF; `NXDOMAIN` có thể là câu trả lời DNS hợp lệ cho tên không tồn tại.

## 3. Công cụ kiểm tra liên kết, IP và đường đi

### 3.1. Interface, địa chỉ và gateway

Trên Linux:

~~~bash
# Trạng thái link, địa chỉ IP và route
ip -br link
ip -br addr
ip route
ip -6 route

# Tuyến được kernel chọn cho một địa chỉ đích cụ thể
ip route get 203.0.113.20

# Trong môi trường dùng policy routing/VPN
ip rule show

# Thông tin ARP/Neighbor Discovery gần máy
ip neigh show
~~~

Trên Windows PowerShell:

~~~powershell
Get-NetAdapter
Get-NetIPConfiguration
Get-DnsClientServerAddress
ipconfig /all
route print -4
route print -6
arp -a
~~~

**Câu hỏi rút ra từ kết quả:**

- Adapter đang `DOWN`, mất carrier hoặc chưa gắn đúng SSID/VLAN? Kiểm tra liên kết cục bộ trước khi điều tra backend.
- Máy thiếu địa chỉ IPv4 dự kiến, có địa chỉ tự gán `169.254.x.x` trong mạng cần DHCP IPv4? Kiểm tra DHCP, VLAN, AP/switch, cấu hình thủ công. Địa chỉ link-local tự thân không phải lúc nào cũng sai, nhưng là dấu hiệu bất thường nếu hệ thống yêu cầu địa chỉ do DHCP cấp.
- Default gateway sai hoặc không có tuyến tới IP đích? Kiểm tra interface, prefix, VPN và policy route trước khi quy lỗi cho DNS.
- `ip route get` cho thấy máy chọn interface hoặc next hop không dự kiến? Tập trung routing/policy/VPN. Đây mới là **quyết định định tuyến tại máy**, không phải bằng chứng gói đã đến đích.
- Neighbor ở trạng thái `INCOMPLETE` kéo dài? Có thể gặp vấn đề ARP/NDP hoặc liên kết tới next hop; cần quan sát gói và trạng thái switch, không kết luận chỉ từ một lần đọc cache.

Các bảng route và thông tin interface là **ảnh chụp tại thời điểm chạy lệnh**. Máy nhiều NIC, VPN hay chính sách theo nguồn có thể chọn tuyến khác nhau cho từng IP/ứng dụng; cần ghi đúng IP nguồn và IP đích đang xét.

### 3.2. Ping và traceroute trả lời câu gì?

~~~bash
# Linux: ICMP Echo tới gateway và địa chỉ đích thử nghiệm
ping -c 4 192.0.2.1
ping -c 4 203.0.113.20

# Thăm dò tuyến; cần cài công cụ nếu máy chưa có
traceroute 203.0.113.20
tracepath 203.0.113.20
~~~

~~~powershell
# Windows
ping -n 4 192.0.2.1
tracert 203.0.113.20
pathping 203.0.113.20
~~~

`ping` gửi ICMP Echo; `traceroute` và `tracert` khai thác TTL/Hop Limit cùng các thông điệp phản hồi của thiết bị trung gian. Phương thức probe mặc định có thể khác giữa hệ điều hành (UDP/ICMP); các hop có thể không trả lời vì bộ lọc, rate limit hoặc chính sách bảo vệ router.

**Diễn giải an toàn:**

- Ping gateway thành công: có phản hồi ICMP từ gateway tại thời điểm đo; chưa chứng minh DNS/TCP/TLS/HTTP.
- Ping tới đích thất bại, HTTPS vẫn hoạt động: hoàn toàn có thể do ICMP bị chặn.
- Một hop hiện `*` nhưng các hop sau vẫn trả lời: không được coi hop đó là vị trí lỗi.
- `mtr` hoặc traceroute cho thấy mất gói ở hop giữa nhưng hop cuối không mất: có thể router giới hạn phản hồi probe; đừng dùng tỉ lệ mất ở hop giữa làm bằng chứng mất gói dữ liệu đi xuyên qua.
- Tuyến dừng ở một hop: là dấu hiệu cần điều tra từ nhiều điểm đo và log router/firewall; chưa đủ để xác định thiết bị đó gây sự cố.

Khi nghi ngờ MTU/PMTUD, có thể kiểm tra kích thước gói và thông điệp ICMP “packet too big/fragmentation needed” bằng công cụ thích hợp trên hệ điều hành và capture. MTU của VPN/tunnel có thể nhỏ hơn LAN; **không** tự hạ MTU toàn hệ thống khi chưa chứng minh quan hệ với triệu chứng.

## 4. Chọn công cụ DNS để phân biệt tên và đường IP

**Câu hỏi:** Client có nhận được bản ghi phù hợp của hostname không, từ resolver nào, và khi giữ nguyên hostname nhưng chọn một IP cụ thể thì dịch vụ có hoạt động không?

Linux:

~~~bash
# Nếu hệ thống có systemd-resolved
resolvectl status
resolvectl query api.example.com

# Truy vấn A, AAAA và CNAME qua resolver mà dig đang sử dụng
dig +noall +answer api.example.com A
dig +noall +answer api.example.com AAAA
dig +noall +answer api.example.com CNAME

# Kết quả tra cứu theo thư viện phân giải hệ thống trên máy Linux
getent ahosts api.example.com
~~~

Windows:

~~~powershell
Get-DnsClientServerAddress
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA
Resolve-DnsName api.example.com -Type CNAME
~~~

**Phân loại phản hồi DNS:**

| Kết quả | Ý nghĩa cần phân biệt |
| --- | --- |
| Có A/AAAA | Có thông tin địa chỉ trong ngữ cảnh truy vấn, **không** bảo đảm IP có thể truy cập |
| `NXDOMAIN` | Resolver trả rằng tên truy vấn không tồn tại theo cách nhìn của nó; có thể đúng hoặc do cấu hình split DNS/zone |
| `NOERROR` nhưng không có bản ghi loại đã hỏi | Tên có thể tồn tại nhưng không có A hoặc AAAA được yêu cầu |
| `SERVFAIL` | Resolver không xử lý hoàn tất truy vấn, có thể do upstream, DNSSEC, zone hoặc vấn đề nội bộ |
| Timeout | Không nhận được phản hồi phù hợp trong thời gian chờ: xem đường tới resolver, firewall, resolver quá tải và transport DNS |
| IP khác nhau theo vị trí | Có thể là CDN, split-horizon DNS, geo routing hoặc cache/TTL; chưa tự chứng minh lỗi |

Các lệnh `dig`/`nslookup` có thể hỏi resolver khác với ứng dụng thực. Trình duyệt có thể dùng DNS over HTTPS (DoH), cache riêng; máy trạm có tệp hosts; proxy có thể phân giải tên tại phía proxy. Vì vậy, khi trình duyệt và terminal mâu thuẫn, hãy xác minh **cơ chế phân giải đang được ứng dụng bị lỗi sử dụng**.

### So “bằng tên” và “bằng IP” đúng cách với HTTPS

Giả sử DNS công bố IP minh họa `203.0.113.20`. Lệnh:

~~~bash
curl -sS -o /dev/null -w 'http=%{http_code} ip=%{remote_ip}\n' --connect-timeout 4 --max-time 12 https://api.example.com/health

# Giữ URL, TLS SNI, tên xác minh chứng chỉ và HTTP Host;
# chỉ thử kết nối tới IP đã xác nhận thuộc dịch vụ.
curl -sS -o /dev/null -w 'http=%{http_code} ip=%{remote_ip}\n' --connect-timeout 4 --max-time 12 --resolve 'api.example.com:443:203.0.113.20' https://api.example.com/health
~~~

Nếu gọi trực tiếp `https://203.0.113.20/health`, bạn đã đổi hostname trong URL; máy khách có thể không gửi SNI của `api.example.com`, kiểm tra chứng chỉ theo IP và gửi HTTP Host là IP. Hai request không còn tương đương. **Đừng thêm `-k` để bỏ xác minh chứng chỉ rồi dùng kết quả đó làm bằng chứng HTTPS đã tốt.** Khi dùng proxy, `--resolve` trên client có thể không chi phối IP do proxy kết nối; phải đối chiếu cấu hình và log proxy.

Nếu tên truy vấn thất bại nhưng `--resolve` thành công trên **cùng máy, cùng mạng, cùng URL** thì nghi vấn DNS mạnh hơn. Nếu một IP thành công còn IP khác lỗi, hãy kiểm tra địa chỉ nào được client chọn, tình trạng CDN/edge/backend, giao thức và chính sách kết nối; lỗi không nhất thiết ở resolver.

## 5. TCP: dịch vụ có nhận kết nối ở đúng IP và cổng không?

**Câu hỏi:** Từ máy nguồn, kết nối TCP tới IP:cổng cụ thể có hoàn tất bắt tay ba bước (`SYN → SYN-ACK → ACK`) không?

Windows:

~~~powershell
Test-NetConnection api.example.com -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State Established
~~~

Linux:

~~~bash
# Cần có netcat (nc); tham số hỗ trợ phụ thuộc bản cài đặt
nc -vz -w 4 api.example.com 443

# Liệt kê socket TCP và trạng thái của chúng
ss -tan
~~~

| Quan sát TCP | Điều có thể suy ra | Phép thử tiếp theo |
| --- | --- | --- |
| Bắt tay TCP thành công | Có một đường TCP hoạt động tới IP:cổng đã chọn tại thời điểm đo | Kiểm tra TLS, rồi HTTP và thao tác ứng dụng |
| RST hoặc `Connection refused` | Có phản hồi từ phía đích hoặc thiết bị trung gian từ chối phiên | So địa chỉ đích, listener, ACL, proxy và capture |
| Hết thời gian chờ | Không hoàn tất bắt tay trong giới hạn chờ | Kiểm tra route, SYN/SYN-ACK bằng capture hai đầu, firewall, NAT, mất gói |
| Lúc thành công lúc timeout | Có thể liên quan một IP/edge, đường bất ổn, tải, NAT hoặc cân bằng tải | Lặp có timestamp, IP thực, nguồn và loại kết nối |

`Test-NetConnection -Port 443` xác nhận **TCP**, không xác nhận chứng chỉ TLS, HTTP hay **HTTP/3 qua QUIC/UDP 443**. `nc -z` chỉ thử mở socket, không kiểm tra nội dung giao thức. Một kết nối tới hostname có thể chọn A hoặc AAAA; kiểm tra riêng IPv4/IPv6 nếu nghi ngờ khác đường.

Khi kết nối TCP timeout, từ phía client có thể thấy SYN gửi đi nhưng không nhận SYN-ACK. **Không đủ cơ sở** gán lỗi cho firewall gần nhất: gói có thể mất ở chiều đi, đích không trả lời, SYN-ACK mất ở chiều về hoặc NAT/routing không đối xứng. Muốn định vị, so capture ở hai điểm và log mạng liên quan.

## 6. TLS: bắt tay, SNI và chứng chỉ có đúng không?

Khi TCP 443 thành công nhưng curl hoặc trình duyệt báo lỗi chứng chỉ, **chuyển sang kiểm tra TLS**:

~~~bash
# Dùng hostname cho SNI và kiểm tra tên trên chứng chỉ.
openssl s_client -connect api.example.com:443 -servername api.example.com -verify_hostname api.example.com -verify_return_error -brief </dev/null

# Có thể quan sát riêng kết nối tới IP cụ thể nhưng vẫn giữ SNI/hostname:
openssl s_client -connect 203.0.113.20:443 -servername api.example.com -verify_hostname api.example.com -verify_return_error -brief </dev/null

# Curl thực hiện toàn bộ HTTPS và hiển thị thông tin bắt tay/lỗi
curl -v --connect-timeout 4 --max-time 12 https://api.example.com/health
~~~

Trên Windows, `openssl` chỉ có nếu đã được cài đặt riêng; dùng `curl.exe -v` hoặc công cụ TLS tương đương khi không có OpenSSL. Khi debug, không đăng log `curl -v` nguyên vẹn nếu có cookie, Authorization header hoặc thông tin nhạy cảm.

| Nhóm lỗi TLS | Cần kiểm tra |
| --- | --- |
| Chứng chỉ hết hạn/chưa có hiệu lực | Ngày giờ hệ thống, thời gian hiệu lực và cấu hình chứng chỉ của endpoint |
| Tên chứng chỉ không khớp | Hostname trong URL, SNI, Subject Alternative Name (SAN), virtual host và CDN/ingress |
| Chuỗi CA không đáng tin cậy | CA trung gian, kho tin cậy client, proxy kiểm tra TLS, thiết bị có chứng chỉ nội bộ |
| Alert hoặc handshake bị reset | Phiên bản/cipher được hỗ trợ, chính sách TLS, mTLS, SNI, thiết bị trung gian |
| TCP tốt, TLS lỗi trên một IP/edge | So cấu hình chứng chỉ và chính sách TLS của từng endpoint với cùng SNI |

TLS thành công chỉ cho biết phiên có thể bảo vệ trao đổi và xác minh điều kiện chứng chỉ trong phép thử đó. Nó **không** chứng minh API trả dữ liệu đúng. Ngược lại, lệnh `openssl s_client` không gửi request HTTP ứng dụng, nên không thể thay thế hoàn toàn `curl`.

## 7. HTTP: kết nối được rồi, chức năng nào mới thật sự lỗi?

**Câu hỏi:** Dịch vụ trả status nào, sau bao lâu, từ IP nào và khi thực hiện đúng method/path nào? Nếu người dùng báo “không đăng nhập được”, kiểm tra GET trang chủ không đủ.

Linux/macOS:

~~~bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} ip=%{remote_ip} lookup=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 https://api.example.com/health
~~~

Windows PowerShell:

~~~powershell
curl.exe -sS -o NUL -w 'status=%{http_code} ip=%{remote_ip} lookup=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' --connect-timeout 4 --max-time 15 https://api.example.com/health
~~~

Cần thay `/health` bằng endpoint thật được phép thử; không giả định mọi dịch vụ có endpoint này. Các mốc của curl là **thời gian tích lũy từ đầu request**: `time_connect` bao gồm thời gian trước đó, `time_appconnect` đến khi hoàn tất bắt tay TLS, `time_starttransfer` đến byte phản hồi đầu tiên, `time_total` đến khi tác vụ hoàn tất. Muốn ước tính riêng một đoạn, lấy hiệu hai mốc tương ứng và xét cả proxy/redirect nếu có.

`status=000` nghĩa là curl chưa có mã phản hồi HTTP hợp lệ; phải đọc **stderr và exit code** để phân biệt lỗi phân giải tên, kết nối, TLS, timeout hoặc vấn đề khác. Curl mặc định có thể trả exit code 0 dù HTTP status là 404 hoặc 503 nếu không sử dụng tùy chọn fail; luôn ghi cả HTTP status. Nếu ứng dụng dùng redirect 302, phải xác định redirect đó có được kỳ vọng hay không; không mặc định mọi 3xx là lỗi.

| HTTP status/triệu chứng | Câu hỏi nên hỏi tiếp |
| --- | --- |
| 200 nhưng thao tác lỗi | Đây có đúng endpoint/method và dữ liệu nghiệp vụ? Có request JavaScript/API khác thất bại không? |
| 301/302/307/308 | Redirect tới đâu? Có vòng lặp, đổi hostname/cổng/scheme, mất cookie hoặc sai callback không? |
| 401 | Đây là phản hồi mong đợi khi chưa đăng nhập, hay token/SSO đã sai/hết hạn? |
| 403 | Chính sách quyền, WAF, IP nguồn, mTLS hoặc tenant nào từ chối? |
| 404/405 | URL/path đúng chưa? API có hỗ trợ method đang dùng không? `HEAD` có thể khác `GET` |
| 429 | Có rate limit, quota hoặc giới hạn theo IP/tài khoản không? |
| 500 | Backend nào phát lỗi, request ID và stack trace đã được ghi nhận chưa? |
| 502 | Reverse proxy/gateway nhận lỗi từ upstream nào? Kiểm tra kết nối và log upstream |
| 503 | Có backend khả dụng không, dịch vụ đang quá tải/bảo trì hay edge từ chối? |
| 504 | Gateway đợi upstream quá lâu tại chặng nào? Timeout policy hay backend chậm? |

Một phép thử `curl -I` thường gửi **HEAD**; không thể dùng HEAD đại diện cho POST đăng nhập hoặc GET với cùng xử lý nghiệp vụ. Nếu phải tái hiện POST, dùng môi trường/tài khoản thử nghiệm và payload an toàn được phê duyệt. Browser DevTools giúp xem request con, protocol, timing và status; kiểm tra các request thực sự thất bại, không chỉ nhìn trang HTML đầu tiên.

## 8. Phân tích gói tin: dùng khi các lệnh mức cao chưa đủ phân biệt

**Câu hỏi:** Gói có thực sự rời máy nguồn, tới điểm quan sát bên kia, được phản hồi và quay về không? Capture cho phép quan sát dấu hiệu SYN/SYN-ACK/RST, DNS query/response, retransmission, ICMP lỗi và một số metadata TLS/QUIC.

Ví dụ trên Linux, thực hiện trên **interface được phép giám sát**; thay `eth0` bằng interface thực:

~~~bash
# Chỉ quan sát một phần gói và giới hạn số lượng để giảm thu thập dư thừa.
sudo tcpdump -ni eth0 -s 128 -c 80 'host 203.0.113.20 and (tcp port 443 or udp port 443)'

# Quan sát DNS thông thường chạy qua port 53, nếu môi trường dùng loại này.
sudo tcpdump -ni eth0 -s 128 -c 60 'udp port 53 or tcp port 53'
~~~

Một số bộ lọc hiển thị hữu ích trong Wireshark:

~~~text
dns
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
tcp.flags.reset == 1
tls
quic
http.response.code >= 500
~~~

**Không suy luận quá mức từ capture:**

- **SYN gửi đi, không thấy SYN-ACK ở client:** vẫn cần quan sát tại firewall/đích và đường về để xác định nơi thất lạc; sự vắng mặt ở một điểm không chỉ ra hop gây lỗi.
- **RST xuất hiện:** xem chiều và IP gửi, NAT/proxy, trạng thái socket. Một thiết bị trung gian có thể tạo RST thay đích.
- **DNS không thấy trên port 53:** ứng dụng có thể dùng DoH/DoT, resolver cache, proxy hoặc tên đã được phân giải; đừng tuyên bố “không tra DNS”.
- **Không thấy HTTP trong Wireshark:** nội dung HTTPS được mã hóa; filter `http.response.code` thường không hiển thị nội dung TLS nếu không có giải mã hợp lệ. TLS 1.3 cũng mã hóa nhiều thông tin handshake/alert sau bước đầu.
- **UDP 443:** có thể là QUIC/HTTP3; bắt tay TCP thành công không đồng nghĩa phiên QUIC thành công.
- **Capture ở phía máy nguồn:** phần cứng/offload hoặc vị trí gắn capture có thể làm hiện thị segment/checksum khác gói thực sự đi trên dây.

Packet capture có thể chứa địa chỉ nội bộ, domain, SNI, cookie hoặc nội dung nghiệp vụ nếu bắt HTTP không mã hóa. Giới hạn thời gian, interface, filter, dung lượng và quyền truy cập; chỉ thu thập trong phạm vi được cho phép, làm sạch dữ liệu trước khi chia sẻ. Nếu cần lưu pcap, dùng vị trí lưu trữ được quy định; không tự phát tán dữ liệu capture.

## 9. Log và metric: xác nhận cả hai đầu của đường truyền

Công cụ trên client cho thấy **người dùng quan sát gì**; log và metric phía dịch vụ cho thấy **yêu cầu đã đi được đến đâu**. Hãy liên kết hai nhóm bằng thời điểm (ghi múi giờ), IP nguồn/đích, hostname, endpoint và request/trace ID khi có.

| Điểm thu thập | Câu hỏi chẩn đoán | Ví dụ tín hiệu |
| --- | --- | --- |
| DHCP, switch, Wi-Fi controller | Thiết bị có vào đúng mạng, nhận lease và chuyển mạch bình thường? | Lease failure, port down, VLAN mismatch |
| DNS resolver/forwarder | Truy vấn có tới resolver và được trả lời không? | Query, rcode, upstream timeout, cache, DNSSEC |
| Router/firewall/VPN/NAT | Gói nguồn→đích được cho phép, định tuyến và ánh xạ thế nào? | Deny, route change, conntrack/NAT exhaustion |
| Load balancer/ingress/CDN | Request có tới edge? Tên/SNI/Host đi vào backend nào? | Edge ID, upstream connect/error, TLS alert, 502/504 |
| Backend/app/IdP | Có request/trace ID không? Chính sách và tác vụ nào thất bại? | Exception, timeout dependency, 401/403, 500 |
| Synthetic monitor/RUM/APM | Lỗi xảy ra ở những vùng/mạng/chức năng nào? | Error rate, latency, HTTP status, country/ISP, endpoint |

Trên Linux, `journalctl` dùng khi dịch vụ ghi vào systemd journal; ví dụ `journalctl -u nginx --since '2026-12-08 10:00:00'` chỉ phù hợp nếu có unit `nginx` và nguồn log đáng tin. Với ứng dụng container hoặc cloud, cần xem log tại nơi thực sự chạy service. Đối chiếu clock skew giữa client, proxy và backend trước khi kết luận “không có request”; time zone và đồng hồ lệch có thể khiến tìm sai cửa sổ.

**Điều log không nói:** Không có access log tại backend không chứng minh client không gửi request; request có thể dừng ở DNS, firewall, TLS, WAF hoặc proxy. Một lỗi 502 ở proxy cũng chưa đủ quy hoàn toàn cho backend: cần xem upstream error và các chặng mà request đã đi qua.

## 10. Quy trình thực hành: chọn phép đo kế tiếp theo kết quả vừa có

~~~text
Triệu chứng cụ thể + URL/method + thời điểm + điểm đối chứng
                    |
           Máy có link, IP và route phù hợp?
             | Không → NIC / DHCP / VLAN / gateway / VPN / policy route
             | Có
             v
           Hostname có được phân giải phù hợp?
             | Không → resolver / split DNS / DoH / cache / proxy
             | Có (hoặc đã thử IP đích hợp lệ)
             v
           Kết nối transport đúng IP:cổng có thành công?
             | Không → route / ACL / NAT / firewall / listener;
             |          phân tích SYN, phản hồi và đường về
             | Có
             v
           TLS/SNI/chứng chỉ có hợp lệ? (nếu sử dụng TLS)
             | Không → chain / SAN / thời gian / mTLS / policy / edge
             | Có
             v
           HTTP có trả đúng status/nội dung/hành động?
             | Không → proxy, backend, IdP, WAF, API, dependency
             | Có → tái hiện chính xác chức năng, môi trường và thời điểm lỗi
             v
           Đối chiếu log, metric và phép thử từ điểm tốt độc lập
~~~

Sơ đồ là thứ tự kiểm chứng điển hình, **không buộc phải bắt đầu từ tầng thấp nhất**. Nếu đã có log HTTP 503 của đúng request ở ingress, ta biết request đó vượt qua một số bước phía client và có thể bắt đầu phân tích upstream; không cần thử ping trước. Nếu không có đủ bằng chứng, chọn phép thử rẻ, an toàn và phân biệt tốt nhất tại ranh giới đang nghi vấn.

### Thực hành A: một chi nhánh chỉ truy cập được bằng IP được ép

**Bối cảnh giả định:** Nhiều máy tại chi nhánh Đà Nẵng không truy cập được `https://api.example.com/health`; các điểm đo Hà Nội bình thường.

1. `ipconfig /all` và `route print` tại một máy lỗi cho thấy địa chỉ/gateway phù hợp; điều này **không** loại trừ DNS.
2. `Resolve-DnsName api.example.com` qua resolver doanh nghiệp tại chi nhánh trả `SERVFAIL` nhiều lần; cùng tên tại Hà Nội trả A/AAAA hợp lệ.
3. Tại chính máy lỗi, `curl --resolve 'api.example.com:443:203.0.113.20' https://api.example.com/health` thành công với chứng chỉ hợp lệ và kết quả nghiệp vụ mong đợi.
4. Nghi vấn ưu tiên chuyển sang **DNS resolver/forwarder hoặc đường tra cứu tên tại chi nhánh**, thay vì TCP/TLS/HTTP tới IP `.20` trong phép thử đó.
5. Kiểm chứng log DNS, upstream, split zone và phạm vi các VLAN bị ảnh hưởng; không tự đổi resolver của toàn chi nhánh.

**Kết luận mẫu:** “Tại chi nhánh Đà Nẵng, DNS resolver đang dùng trả SERVFAIL cho hostname được kiểm tra; cùng máy truy cập endpoint thành công khi giữ hostname và ép IP dịch vụ. Nghi vấn DNS/forwarder của mạng chi nhánh; chưa kết luận chính xác thành phần DNS hỏng hoặc phạm vi tất cả ứng dụng.”

### Thực hành B: TCP 443 được nhưng TLS không thành công

**Bối cảnh giả định:** `Test-NetConnection api.example.com -Port 443` báo TCP thành công, nhưng `curl.exe` trả lỗi chứng chỉ tên không khớp.

1. Dùng `curl -v` hoặc `openssl s_client -servername api.example.com -verify_hostname api.example.com` để thấy chứng chỉ thực và lỗi xác minh.
2. Ghi `remote_ip` hoặc IP đã kết nối; so lại với kết quả từ máy tốt **trên cùng hostname và đường truy cập**.
3. Nếu chỉ một địa chỉ CDN/ingress trả chứng chỉ sai, kiểm tra cấu hình SNI, certificate deployment và mapping virtual host ở địa chỉ đó.
4. Không dùng `-k` để vượt qua lỗi rồi kết luận đã khắc phục.

**Kết luận mẫu:** “TCP tới port 443 thành công; TLS không vượt qua bước xác minh hostname, nghi vấn chứng chỉ/SNI ở endpoint đã ghi nhận. Chưa có bằng chứng lỗi ứng dụng HTTP vì request chưa được gửi thành công.”

### Thực hành C: HTTP 504, cần phân biệt proxy với backend

**Bối cảnh giả định:** DNS, TCP và TLS bình thường; `curl` nhận HTTP 504 sau khoảng thời gian lặp lại, log ở ingress cho biết request ID và upstream timeout.

1. Ghi chính xác request ID, thời điểm, IP edge/ingress, upstream đã chọn và mốc phản hồi.
2. Đối chiếu log upstream: request có tới backend không, backend bị chậm xử lý hay ingress không nối được tới backend?
3. Kiểm tra health/latency theo endpoint, dependency và khả năng một backend/zone quá tải; so với request thành công cùng thời điểm.
4. Phân biệt **timeout chính sách ở gateway** với nguyên nhân gây chậm sâu hơn; không tăng timeout tùy tiện trước khi biết lớp lỗi.

**Kết luận mẫu:** “Đường DNS/TCP/TLS tới ingress đáp ứng; request cụ thể nhận 504 và ingress báo upstream timeout. Điều tra tiếp trên chặng ingress→backend hoặc tác vụ backend theo request ID; chưa xác định root cause.”

### Thực hành D: trình duyệt lỗi, TCP probe tốt

Nếu trình duyệt thương lượng HTTP/3/QUIC UDP 443 nhưng `Test-NetConnection` chỉ thử TCP 443, hai kết quả có thể khác nhau mà không mâu thuẫn. Hãy kiểm tra protocol thực tế trong DevTools, DNS/proxy/DoH và các chính sách của trình duyệt. Khi được phép, so phép thử qua HTTP/2 trên TCP và HTTP/3 trên QUIC trong cùng điều kiện; nếu chỉ QUIC lỗi, hướng điều tra nằm ở UDP 443, chính sách mạng hoặc edge hỗ trợ HTTP/3, không phải tự động ở DNS.

## 11. Tạo chuỗi bằng chứng có thể bàn giao

Khi điều tra sự cố, bản ghi kỹ thuật nên trả lời **câu hỏi nào, phép thử nào, kết quả gì, suy ra được gì và chưa suy ra được gì**. Mẫu ngắn:

~~~text
Mốc thời gian/múi giờ: ...
Nguồn đo: máy, OS, IP nguồn, interface, VLAN, VPN, proxy, mạng/ISP
Đích logic: hostname, URL, method, path, hành động nghiệp vụ
Đích kết nối: IP thực, IPv4/IPv6, port, transport (TCP/UDP)
Triệu chứng: lỗi nguyên văn, HTTP status hoặc hành động thất bại
Điểm đối chứng: nguồn khác hoặc cùng nguồn đổi một biến

Câu hỏi 1: ...
Công cụ/lệnh và tham số: ...
Kết quả: exit code, stderr, IP, status, mốc thời gian/log/trace ID
Nhận định và giới hạn: ...

Câu hỏi 2: ...
Công cụ/lệnh và tham số: ...
Kết quả: ...
Nhận định và giới hạn: ...

Phạm vi tạm xác nhận: ...
Giả thuyết ưu tiên: ...
Chưa xác minh: ...
Bước đo kế tiếp, người phụ trách: ...
~~~

Ví dụ trình tự ghi đủ mạnh:

- **Quan sát:** Cùng URL từ hai điểm đo, một điểm có DNS SERVFAIL, điểm còn lại phân giải và HTTPS thành công.
- **Phép thử phân biệt:** Tại điểm lỗi, giữ hostname và ép IP dịch vụ đã xác minh bằng `curl --resolve`; TLS/HTTP thành công.
- **Suy luận có giới hạn:** Nhánh DNS tại điểm lỗi là nghi vấn ưu tiên; không kết luận “toàn hệ thống lỗi DNS” khi chưa xem các resolver và vùng khác.
- **Bước tiếp theo:** Tra log resolver, upstream và đánh giá ảnh hưởng theo site/VLAN với cùng hostname trong cùng khoảng thời gian.

Đừng chép nguyên token, cookie, nội dung Authorization, mật khẩu, mã MFA hoặc dữ liệu khách hàng vào ticket. Nếu cần packet capture hay log chi tiết, dùng quyền hạn và chính sách lưu trữ của tổ chức. Chuỗi chứng cứ rõ ràng giúp các nhóm mạng, hệ thống và ứng dụng cộng tác mà không phải thay cấu hình theo cảm tính.

## 12. Tự kiểm tra

**Câu 1.** `ping api.example.com` thất bại nhưng `curl https://api.example.com/health` trả kết quả đúng. Có mâu thuẫn không?

**Giải thích:** Không. ICMP Echo có thể bị lọc trong khi TCP 443/TLS/HTTP vẫn hoạt động. Kết quả curl của đúng endpoint có giá trị trực tiếp hơn khi triệu chứng liên quan HTTPS.

**Câu 2.** `Resolve-DnsName` trả hai IP; `Test-NetConnection` theo tên thành công; trình duyệt vẫn có lúc timeout. Nên làm gì?

**Giải thích:** Ghi IP thực được chọn trong mỗi lần thử, phân biệt IPv4/IPv6, proxy/DoH và transport. Lặp `curl` với IP thực và thử `--resolve` cho từng IP để phát hiện nhánh chỉ lỗi ở một edge/tuyến.

**Câu 3.** `Test-NetConnection -Port 443` thành công nhưng trình duyệt báo lỗi chứng chỉ. Đã chứng minh TLS tốt chưa?

**Giải thích:** Chưa. TCP kết nối được; cần dùng công cụ TLS có SNI và xác minh hostname để kiểm tra chứng chỉ và handshake.

**Câu 4.** Capture tại client cho thấy SYN gửi đi nhiều lần, không thấy SYN-ACK. Có thể kết luận firewall ở gateway đang chặn không?

**Giải thích:** Chưa. Cần đối chiếu capture và log ở các chặng khác, gồm chiều đi, đích và chiều về. SYN-ACK cũng có thể thất lạc trên đường quay lại.

**Câu 5.** API trả 503 nhưng `curl` có exit code 0. Có phải công cụ đo sai?

**Giải thích:** Không nhất thiết. Theo mặc định, curl có thể hoàn tất trao đổi HTTP và vẫn trả exit code 0 khi nhận HTTP 4xx/5xx. Phải ghi cả `http_code` và kiểm tra nội dung phản hồi/nghiệp vụ.

**Bài tập thực hành:** Chọn một endpoint được phép thử và một máy đối chứng hoạt động tốt. Ghi sáu quan sát: (1) IP và route, (2) DNS A/AAAA, (3) transport/IP:cổng, (4) TLS nếu dùng HTTPS, (5) HTTP status và thời gian, (6) log hoặc packet capture liên quan khi cần. Với mỗi quan sát, viết một câu **đã kiểm chứng được điều gì** và một câu **chưa thể kết luận điều gì**. Tiêu chí hoàn thành là chọn được phép thử tiếp theo dựa trên bằng chứng và chỉ ra được ranh giới nghi vấn cụ thể trước mọi thay đổi cấu hình.
