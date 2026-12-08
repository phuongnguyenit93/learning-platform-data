# Ghi rõ nguồn, đích, giao thức, cổng và thời điểm xảy ra lỗi

## Mục tiêu học tập

Sau bài này, người học có thể:

- Chuyển một phản ánh mơ hồ như “không vào được hệ thống” thành mô tả sự cố mạng có thể kiểm chứng và tái hiện.
- Xác định **nguồn, đích, giao thức, cổng nguồn/đích và mốc thời gian** của một luồng giao tiếp, kể cả khi có DNS, NAT, VPN, proxy hoặc load balancer.
- Phân biệt các dữ kiện **đã quan sát**, **do người dùng cung cấp** và **còn giả định** để tránh kết luận nguyên nhân quá sớm.
- Thu thập chứng cứ bằng lệnh hệ điều hành, kiểm tra kết nối và log; dùng cùng ngữ cảnh đó để trao đổi giữa nhóm mạng, hệ thống và ứng dụng.

Bài thuộc chương **Bối cảnh sự cố** của `NETWORK_TROUBLESHOOTING`. Trong quy trình chẩn đoán từ triệu chứng đến DNS, IP, routing, TCP, TLS và HTTP, việc ghi đúng ngữ cảnh là bước đầu tiên. Nếu không biết lưu lượng phát ra từ đâu, đi đến đâu và lỗi xuất hiện khi nào, kết quả của `ping`, `curl`, `traceroute` hay packet capture rất dễ bị diễn giải sai.

## 1. Một sự cố mạng phải gắn với một luồng giao tiếp cụ thể

Câu “API bị lỗi” chưa đủ để điều tra. Cùng một tên miền có thể được truy cập từ laptop, máy chủ, container hoặc vùng mạng khác nhau; DNS có thể trả về nhiều IP; ứng dụng có thể chọn IPv4 hoặc IPv6; một đường đi qua VPN/proxy có thể khác hoàn toàn đường đi trực tiếp.

Với TCP hoặc UDP, định danh luồng thường được mô tả bằng **5-tuple**:

```text
(source IP, source port, destination IP, destination port, transport protocol)
```

Ví dụ tại máy khách:

```text
10.20.8.17:51730  ->  203.0.113.20:443  TCP
```

Tuy nhiên, 5-tuple **chưa phải toàn bộ bối cảnh sự cố**. Cần ghi thêm tên dịch vụ, hostname mà ứng dụng sử dụng, hướng kết nối, nơi quan sát, mốc thời gian và triệu chứng. Cùng một kết nối HTTPS có thể hoàn tất TCP, thất bại TLS hoặc nhận HTTP 503; mỗi trường hợp dẫn đến nhánh kiểm tra khác nhau.

> Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` trong ví dụ là dải dành cho tài liệu. Khi thực hành, thay chúng cùng với `api.example.com` bằng địa chỉ/tên miền có thật trong môi trường được phép kiểm tra.

## 2. Năm nhóm thông tin bắt buộc

| Nhóm | Ghi gì? | Vì sao cần? |
| --- | --- | --- |
| **Nguồn (source)** | Người dùng/ứng dụng, máy hoặc pod, IP nguồn, mạng/VLAN/namespace, VPN/proxy, nơi chạy phép thử | Xác định chính xác điểm phát sinh lưu lượng và chính sách mạng áp dụng. |
| **Đích (destination)** | Tên dịch vụ/FQDN, IP được phân giải **tại thời điểm lỗi**, IP đích thực tế, môi trường và đường qua VIP/LB nếu biết | Tránh kiểm tra nhầm máy hoặc nhầm backend do DNS, cân bằng tải hay CDN. |
| **Giao thức** | IPv4/IPv6, TCP/UDP/ICMP; giao thức ứng dụng như DNS, TLS, HTTP/1.1, HTTP/2, HTTP/3 nếu đã xác minh | Chọn phép thử phù hợp với lớp đang lỗi. |
| **Cổng** | Cổng đích và cổng nguồn nếu quan sát được; ghi rõ TCP hay UDP | Lọc đúng flow trên firewall, log, socket hoặc packet capture. |
| **Thời điểm** | Ngày giờ đầy đủ, múi giờ/UTC offset, thời lượng, khoảng xảy ra lỗi, tần suất và nơi lấy thời gian | Ghép sự kiện giữa thiết bị, gateway, load balancer và server. |

Ngoài năm nhóm trên, nên ghi **hành vi mong đợi**, **kết quả thực tế**, **mức độ ảnh hưởng** (bao nhiêu người dùng, mạng nào, xảy ra liên tục hay ngắt quãng) và **bằng chứng**. Đây là thông tin để ưu tiên điều tra, không thay thế cho năm nhóm bắt buộc.

### 2.1. Nguồn: đứng ở đúng phía phát sinh lỗi

“Máy khách” có thể là trình duyệt người dùng, job CI, container, pod, máy ảo hoặc một proxy thay mặt máy khách kết nối lên hệ thống phía sau. Hãy ghi cả **định danh logic** và **định danh mạng** của nguồn:

- Tên thiết bị/ứng dụng, phiên bản hoặc workload; ví dụ `laptop-sales-07`, namespace/pod hoặc service account nếu liên quan.
- IP của giao diện thực sự gửi gói tin, loại IP (IPv4/IPv6), mạng nội bộ, vùng/VLAN/subnet; cách truy cập như Wi-Fi, LAN, VPN.
- IP egress sau NAT nếu có bằng chứng, địa chỉ proxy nếu ứng dụng đi qua proxy và vị trí tiến hành phép thử.

Ví dụ, máy khách có IP riêng `10.20.8.17` nhưng firewall ở ranh giới Internet có thể chỉ nhìn thấy IP NAT công cộng. **Không tự suy ra** IP egress hay cổng nguồn sau NAT từ IP riêng; phải đối chiếu thiết bị NAT, log egress hoặc phép đo từ đúng điểm quan sát.

Với Kubernetes, chạy `curl` trên node không tương đương chạy từ pod: namespace mạng, DNS, policy và đường egress có thể khác nhau. Với trình duyệt, cần biết người dùng đang dùng VPN, proxy hệ thống hay cấu hình proxy riêng.

### 2.2. Đích: phân biệt hostname, IP, VIP và backend

Một yêu cầu `https://api.example.com/health` có thể đi theo đường:

```text
Ứng dụng -> DNS -> proxy/egress -> VIP/CDN/LB -> backend -> dịch vụ
```

Tối thiểu cần lưu **FQDN mà ứng dụng yêu cầu** và **IP được dùng trong lần thử cụ thể**. DNS A/AAAA có thể trả về nhiều địa chỉ, thay đổi theo thời gian, vị trí hoặc bộ phân giải; kết quả truy vấn sau sự cố chưa chắc là IP đã dùng khi lỗi xảy ra.

Khi điều tra HTTPS, còn cần phân biệt:

- **TCP destination:** IP:port mà socket thực sự kết nối.
- **TLS SNI:** tên máy chủ client gửi trong TLS handshake (nếu có; có thể bị che trong một số cấu hình).
- **HTTP Host hoặc HTTP/2 `:authority`:** tên đích logic trong HTTP.
- **Backend:** máy xử lý cuối cùng sau proxy/load balancer, đôi khi khác IP công khai.

Các giá trị này có thể khác nhau trong một kiến trúc proxy hoặc gateway. Ghi giá trị đã thấy ở log/trace, tránh tự đồng nhất chúng.

### 2.3. Giao thức: xác định đúng lớp để không thử sai

| Nhu cầu quan sát | Có thể dùng | Điều cần lưu ý |
| --- | --- | --- |
| Truy cập HTTPS phổ biến | TCP đích 443, sau đó TLS và HTTP/1.1 hoặc HTTP/2 | TCP kết nối được **không chứng minh** TLS và HTTP hoạt động. |
| HTTP/3 (QUIC) | UDP đích 443 | Chỉ thử TCP 443 có thể bỏ sót lỗi trên UDP/443. |
| DNS truyền thống | Thường UDP/53; có thể TCP/53 | DNS qua HTTPS (DoH) hay TLS (DoT) sử dụng đường truyền khác. |
| Kiểm tra bằng `ping` | ICMP hoặc ICMPv6 | ICMP **không có cổng TCP/UDP**; ping thành công không đảm bảo HTTP thành công, ping thất bại không đủ kết luận dịch vụ hỏng. |

Đừng viết chung chung “HTTPS port 443” nếu chưa biết kết nối thực sự dùng TCP hay QUIC/UDP. Tương tự, `curl` báo lỗi chứng chỉ là bằng chứng ở TLS; một HTTP 502/503 là phản hồi của tầng HTTP, không tự động chứng minh đường mạng bị chặn.

### 2.4. Cổng: ghi cả hai phía và chiều lưu lượng

Cổng **đích** thường cho biết dịch vụ mong muốn, chẳng hạn `TCP/443`, `TCP/22` hoặc `UDP/53`. Cổng **nguồn** thường được hệ điều hành cấp động (ephemeral port), ví dụ `51730`; mỗi lần thử có thể đổi cổng. Khi đối chiếu firewall state, NAT translation hoặc gói tin, cổng nguồn giúp ghép chính xác một phiên kết nối.

Luôn ghi hướng `client IP:source port -> server IP:destination port` cùng giao thức vận chuyển. Trên máy khách, `10.20.8.17:51730 -> 203.0.113.20:443 TCP`; sau NAT, máy chủ có thể thấy một tuple nguồn khác. Nếu lấy log từ hai vị trí, ghi rõ **trước hay sau NAT** để không so sánh nhầm.

Với ICMP, ghi **type/code**, IP nguồn/đích và thời gian thay cho cổng; không tự gán “port 0”.

### 2.5. Thời điểm: đủ độ chính xác để ghép log

Ghi ngày, giờ, giây, múi giờ và **nguồn đồng hồ**, ưu tiên ISO 8601:

```text
Lần thử từ client: 2026-12-08T09:42:17.350+07:00
Cùng thời điểm UTC: 2026-12-08T02:42:17.350Z
Khoảng xảy ra lỗi: 2026-12-08T09:40:00+07:00 đến 2026-12-08T09:48:00+07:00
Thời lượng phép thử: 15 giây; 4/4 lần timeout
```

“Hôm qua khoảng 9 giờ” hoặc “09:42” không đủ để đối chiếu log của nhiều hệ thống. Nên ghi thời điểm **bắt đầu thao tác**, **thời điểm nhận lỗi**, **độ trễ**, **lần đầu/lần cuối gặp lỗi** và thời điểm thử lại. Nếu xảy ra ngắt quãng, ghi cả lần thành công để so sánh.

Log có thể dùng UTC, local time hoặc timestamp không có múi giờ. Kiểm tra NTP/độ lệch đồng hồ khi dấu vết giữa client và server không khớp; nếu biết máy lệch khoảng 90 giây, ghi rõ sai lệch và không trình bày thời gian là chính xác tuyệt đối.

## 3. Thu thập ngữ cảnh theo thứ tự dễ kiểm chứng

### Bước 1 — Hỏi và ghi nhận triệu chứng tại đúng nguồn

Trước khi thay đổi DNS, firewall hay routing, xác nhận: người nào/ứng dụng nào lỗi, đang ở mạng nào, truy cập endpoint nào, dùng HTTP method gì nếu liên quan, lỗi cụ thể là gì, thời gian, tần suất và phạm vi người bị ảnh hưởng. Yêu cầu thông báo lỗi hoặc mã HTTP nguyên văn **sau khi đã che dữ liệu nhạy cảm**.

Đặt cạnh nhau một lần **lỗi** và một lần **thành công** từ cùng nguồn hoặc từ nguồn đối chứng. Sự khác biệt về IP, DNS resolver, VPN/proxy, IPv4/IPv6 hoặc thời gian có thể là manh mối quan trọng; không mặc định hai phép thử đi cùng đường.

### Bước 2 — Xác định địa chỉ, DNS và route nhìn từ máy khách

Trên Linux (thay placeholder bằng đích thực tế):

```bash
date --iso-8601=seconds
ip -br addr
getent ahosts api.example.com
dig +time=2 +tries=1 api.example.com A
dig +time=2 +tries=1 api.example.com AAAA
ip route get 203.0.113.20
```

`getent` cho biết góc nhìn tra cứu tên của hệ thống ở nhiều cấu hình; `dig` trực tiếp hỏi DNS, vì vậy hai kết quả có thể khác khi máy dùng hosts file, cache hay resolver riêng. `ip route get` cho biết route/giao diện và địa chỉ nguồn mà kernel dự định dùng tới IP đã chọn; nó **không** cho biết chắc IP sau NAT, cũng không chứng minh gói đã tới server.

Trên Windows PowerShell:

```powershell
Get-Date -Format o
Get-NetIPAddress
Resolve-DnsName -Name api.example.com -Type A
Resolve-DnsName -Name api.example.com -Type AAAA
Test-NetConnection api.example.com -Port 443 -InformationLevel Detailed
```

`Test-NetConnection -Port` kiểm tra khả năng thiết lập **TCP** đến đích. Kết quả thành công không xác nhận TLS, HTTP, chứng chỉ hoặc đường UDP của HTTP/3. Nếu một tên miền trả nhiều IP, ghi IP được chọn cho phép thử đó, thay vì chỉ ghi danh sách DNS.

### Bước 3 — Tái hiện yêu cầu ứng dụng và lưu kết quả

Từ đúng máy/vùng mạng xảy ra lỗi, khi được phép thực hiện phép thử:

```bash
curl -sS -v --connect-timeout 5 --max-time 15 -o /dev/null -w 'remote_ip=%{remote_ip} local_ip=%{local_ip} local_port=%{local_port} http_code=%{http_code} connect_s=%{time_connect} tls_s=%{time_appconnect}\n' https://api.example.com/health
```

Ghi timestamp trước/sau lệnh, mã thoát, `remote_ip`, `local_ip`, `local_port`, mã HTTP và phần thông báo lỗi. `time_connect` là thời gian đến khi hoàn tất kết nối TCP; `time_appconnect` phản ánh thời điểm hoàn tất handshake TLS khi có áp dụng, không phải riêng thời gian bắt tay TLS. Nếu không thiết lập được kết nối, những chỉ số thời gian về sau có thể bằng 0 hoặc không có ý nghĩa.

`curl` có thể chịu ảnh hưởng của proxy môi trường, `NO_PROXY`, phiên bản TLS và cách phân giải DNS. Ghi nhận chúng nếu liên quan. Với API có xác thực, tránh sao chép token, cookie, URL chứa thông tin cá nhân hoặc header nhạy cảm vào ticket; lệnh `-v` có thể in header cần che trước khi chia sẻ. Không tắt kiểm tra chứng chỉ bằng `-k` chỉ để khiến phép thử “thành công”.

Nếu cần kiểm tra một IP cụ thể mà vẫn giữ hostname cho TLS/HTTP, có thể dùng:

```bash
curl -sS -v --connect-timeout 5 --max-time 15 --resolve api.example.com:443:203.0.113.20 https://api.example.com/health
```

Đây là **phép thử có chủ đích ghim IP**; phải ghi rõ khác với yêu cầu theo DNS thông thường, không dùng kết quả để khẳng định tất cả các IP của dịch vụ đều tốt hoặc xấu. Nếu có HTTP proxy, cần xác minh phép thử thực sự dùng IP mong muốn thay vì chỉ kết nối đến proxy.

### Bước 4 — Ghi socket hoặc gói tin tại thời điểm tái hiện

Ví dụ trên Linux:

```bash
sudo ss -tnp
sudo tcpdump -i any -nn -tttt -c 30 'host 203.0.113.20 and (tcp port 443 or udp port 443)'
```

`ss` giúp quan sát cặp địa chỉ/cổng, trạng thái socket và tiến trình (tùy quyền và thời điểm lấy mẫu). `tcpdump` cần quyền phù hợp; giới hạn IP, cổng, số gói và thời gian để tránh thu thập thừa. `-tttt` in thời gian theo múi giờ của máy thực thi: phải ghi rõ múi giờ và điểm capture. Không xuất hoặc chia sẻ payload chứa dữ liệu nhạy cảm khi chỉ cần header/timing.

Với TCP, một chuỗi SYN lặp lại mà **không thấy SYN-ACK tại điểm bắt gói** cho biết máy đo chưa nhận phản hồi bắt tay. Bằng chứng đó **chưa đủ** kết luận firewall phía nào chặn: còn có thể do route, NAT, đích không phản hồi hoặc chiều trả về. Muốn xác định điểm mất gói cần so sánh các điểm quan sát trên đường đi.

Nếu lưu lượng qua load balancer, reverse proxy hoặc NAT, đối chiếu log từng hop bằng thời gian, request ID/trace ID (nếu có), địa chỉ/cổng và mapping nguồn/đích. Một kết nối từ client tới proxy và kết nối từ proxy tới backend là **hai flow khác nhau**; không ghép chúng bằng 5-tuple giống hệt nhau.

### Bước 5 — Ghép chứng cứ và cập nhật giả thuyết

Dùng bảng nhỏ sau để định hướng điều tra; đây là diễn giải theo **bằng chứng đã thu được**, không phải kết luận tuyệt đối:

| Bằng chứng quan sát | Nhóm cần kiểm tra tiếp |
| --- | --- |
| Truy vấn tên không trả IP hợp lệ hoặc resolver timeout | Resolver, cấu hình DNS, bản ghi, đường tới máy chủ DNS, TTL/cache |
| Có IP đích nhưng không nhận phản hồi bắt tay TCP tại máy nguồn | Route, ACL/firewall, NAT, path chiều đi/về, trạng thái lắng nghe của đích |
| TCP thiết lập nhưng TLS handshake thất bại | SNI, hostname, chain chứng chỉ, chính sách TLS, tương thích giao thức, đồng hồ |
| TLS hoàn tất nhưng HTTP trả 502/503 | Gateway/LB, upstream, ứng dụng, health check, quota hoặc lỗi tại backend |
| Chỉ một mạng/VPN lỗi, mạng khác hoạt động | DNS split-horizon, egress/NAT, policy theo nguồn, routing hoặc proxy của từng mạng |

## 4. Mẫu biên bản ngữ cảnh sự cố

Dùng một mẫu thống nhất cho ticket, kênh trực vận hành hoặc biên bản incident. Giá trị chưa có chứng cứ phải ghi **“chưa xác minh”**, không để người tiếp nhận tưởng đã được kiểm tra.

```yaml
incident_id: INC-20261208-014
reported_symptom: "Không gọi được API; curl báo Connection timed out"
expected_behavior: "GET /health trả HTTP 200 trong 2 giây"
observed_behavior: "Không thiết lập được kết nối TCP trong 5 giây"
impact: "4/4 lần thử trên laptop thuộc mạng VPN A; mạng ngoài chưa thử"
source:
  workload: "laptop-sales-07"
  location: "VPN A, máy khách Linux"
  source_ip_before_nat: "10.20.8.17"
  source_port_observed: 51730
  egress_public_ip: "chưa xác minh"
destination:
  fqdn: "api.example.com"
  resolved_ip_at_test: "203.0.113.20"
  destination_port: 443
  ip_family: "IPv4"
  proxy_or_lb: "chưa xác minh"
protocol:
  transport: "TCP"
  application: "HTTPS dự kiến; chưa đến TLS"
time:
  start: "2026-12-08T09:42:17.350+07:00"
  end: "2026-12-08T09:42:22.350+07:00"
  client_clock_sync: "chưa xác minh"
evidence:
  - "DNS trả 203.0.113.20 tại thời điểm tái hiện"
  - "tcpdump phía nguồn thấy SYN thử lại, không thấy SYN-ACK"
  - "Chưa có log firewall/NAT phía egress"
next_check: "Đối chiếu NAT/route và gói tại điểm egress, rồi phía đích"
```

Ví dụ giả định trên cho phép người khác tái hiện đúng nguồn/đích và biết điểm chưa kiểm chứng. Nó **không khẳng định** firewall đã chặn traffic. Trong thực tế, lưu nguyên lệnh, phiên bản công cụ, request/trace ID, file log hoặc đường dẫn bằng chứng theo quy định vận hành; hạn chế ghi IP cá nhân, token và nội dung người dùng không cần thiết.

## 5. Ví dụ phân tích: hai lỗi cùng URL nhưng khác vị trí hỏng

**Tình huống A — TCP timeout.** Lúc `2026-12-08T09:42:17+07:00`, client trong VPN `10.20.8.17:51730` thử tới `api.example.com` đã phân giải ra `203.0.113.20:443/TCP`. DNS trả địa chỉ, `curl` hết thời gian chờ kết nối; capture ở client thấy nhiều SYN nhưng không thấy SYN-ACK. Tại thời điểm này, ta chỉ biết lỗi nằm **trước khi hoàn tất TCP handshake tại máy nguồn**. Bước tiếp theo là kiểm tra route và NAT egress, so sánh packet capture hai đầu nếu có thể, và đối chiếu rule theo đúng 5-tuple cùng mốc thời gian.

**Tình huống B — HTTP 503.** Cũng máy khách, FQDN, TCP/443 nhưng ở `2026-12-08T10:05:03+07:00`, lần thử khác hoàn tất TCP và TLS rồi nhận `HTTP 503` từ gateway. Không thể gọi đây là “không kết nối được cổng 443” theo cùng nghĩa với tình huống A. Cần lưu HTTP status, request ID và thời điểm; tiếp tục kiểm tra health/backend, log proxy và ứng dụng. Dù URL giống nhau, IP đích và backend vẫn cần ghi lại vì DNS hoặc LB có thể đã chọn hướng khác.

Điểm quan trọng là **một mô tả tốt không đoán nguyên nhân**. Nó giúp chia rõ việc gì đã xảy ra, ở tầng nào có bằng chứng và phép đo tiếp theo cần đặt ở đâu.

## 6. Lỗi ghi nhận thường gặp và cách sửa

| Ghi nhận thiếu chính xác | Cách viết có thể hành động |
| --- | --- |
| “Server lỗi từ sáng” | “Client trong VPN A gặp TCP timeout tới `203.0.113.20:443/TCP`, 09:40–09:48 UTC+07, 4/4 lần”. |
| “Ping được nên mạng ổn” | “ICMP echo có phản hồi; chưa xác minh kết nối TCP/443, TLS hoặc HTTP”. |
| “Mở port 443 rồi” | “Xác nhận rule theo nguồn, IP đích, **TCP/UDP**, hướng kết nối, thời điểm và điểm NAT/LB”. |
| “DNS đang trỏ đúng” | “Lúc tái hiện, client/resolver X trả A=`203.0.113.20`; kiểm tra thêm AAAA và kết nối IP thực tế”. |
| “Log lúc 9 giờ” | “Log tại `2026-12-08T02:42:17Z`, tương đương `09:42:17+07:00`; xác nhận đồng hồ đồng bộ”. |
| “Không thấy packet trên server” | “Capture tại interface Y, filter Z trong khoảng T không thấy gói; cần đối chiếu đường đi và điểm thu”. |

## 7. Bài thực hành tự kiểm tra

Một người báo lúc “khoảng 14 giờ” không mở được trang nội bộ qua VPN, còn đồng nghiệp truy cập từ văn phòng bình thường. Hãy thu thập và viết lại incident context **trước khi đề nghị chỉnh DNS hoặc firewall**.

1. Xác nhận chính xác thiết bị, IP nguồn, loại VPN, FQDN/URL (đã che thông tin nhạy cảm), IP A/AAAA mà ứng dụng thực sự dùng và cổng/giao thức vận chuyển.
2. Tái hiện có timestamp đầy đủ cùng UTC offset, ghi thông báo lỗi, số lần thử, khoảng thời gian, TCP/TLS/HTTP ở bước nào và nguồn đồng hồ.
3. Ghi điểm quan sát (máy VPN, gateway hay backend), 5-tuple tại điểm đó, sự thay đổi nếu có NAT/proxy; lấy một mẫu thành công tại văn phòng để so sánh.
4. Đánh dấu dữ kiện “đã xác minh” và “chưa xác minh”, rồi đề xuất **một phép đo tiếp theo** phân biệt được hai giả thuyết, chẳng hạn so DNS và đích thực tế ở hai mạng hoặc kiểm tra SYN tại gateway VPN.

**Tiêu chí hoàn thành:** một kỹ sư khác có thể đọc biên bản, biết đúng **ai/đâu -> dịch vụ/IP nào -> qua giao thức và cổng nào -> lúc nào -> đã quan sát gì**, từ đó lặp lại phép thử mà không phải đoán ngữ cảnh. Chỉ sau khi thu được dữ kiện đó mới chuyển sang khoanh vùng DNS, routing, TCP, TLS hoặc HTTP và quyết định có cần thay đổi cấu hình hay không.
