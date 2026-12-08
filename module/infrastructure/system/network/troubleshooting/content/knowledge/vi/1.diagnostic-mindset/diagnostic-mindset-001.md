# Network Troubleshooting là gì và giải quyết những nhóm sự cố nào?

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích **network troubleshooting** (chẩn đoán và xử lý sự cố mạng) theo góc nhìn dịch vụ đầu cuối, thay vì đồng nhất mọi lỗi truy cập với “mất mạng”.
- Nhận diện những nhóm sự cố thường gặp từ kết nối vật lý, IP, định tuyến, DNS đến TCP, TLS, HTTP và dịch vụ phía sau.
- Chọn phép kiểm tra phù hợp với triệu chứng; diễn giải được **kết quả kiểm tra chứng minh điều gì và chưa chứng minh điều gì**.
- Mô tả một sự cố bằng bằng chứng có thể kiểm chứng để phối hợp với nhóm hạ tầng, bảo mật hoặc ứng dụng.

## 1. Network Troubleshooting là gì?

**Network troubleshooting** là quá trình có hệ thống để phát hiện, khoanh vùng, xác định nguyên nhân và xác minh việc khắc phục những trục trặc ảnh hưởng đến truyền thông giữa các thiết bị hoặc dịch vụ. Đầu vào thường là một triệu chứng như “không mở được trang web”, “API phản hồi chậm”, “VPN kết nối nhưng không truy cập được hệ thống nội bộ”. Đầu ra cần là một kết luận có căn cứ: **thành phần hoặc chặng nào lỗi, bằng chứng nào hỗ trợ, ảnh hưởng đến ai và cần kiểm tra hay thay đổi điều gì tiếp theo**.

Mục tiêu không phải chạy thật nhiều lệnh hay thay đổi cấu hình cho đến khi hệ thống hoạt động trở lại. Một lần khởi động lại router có thể làm mất triệu chứng nhưng cũng xóa dấu vết, khiến lỗi lặp lại mà không rõ nguyên nhân. Cách tiếp cận tốt hơn là xây dựng giả thuyết, dùng phép đo để loại trừ từng khả năng, áp dụng thay đổi có kiểm soát và đo lại sau khi sửa.

Ví dụ, câu “người dùng không vào được `https://app.example.com`” chưa cho biết lỗi ở đâu. Truy cập một ứng dụng web thường đi qua nhiều chặng:

```text
Trình duyệt / ứng dụng trên máy người dùng
    |
    +-- Kết nối Ethernet / Wi-Fi và cấu hình IP
    |
    +-- DNS: app.example.com -> địa chỉ IP
    |
    +-- Gateway -> route -> firewall / NAT / VPN (nếu có)
    |
    +-- TCP: thiết lập kết nối tới cổng 443
    |
    +-- TLS: thương lượng mã hóa, kiểm tra chứng chỉ và tên miền
    |
    +-- HTTP: gửi yêu cầu, nhận mã trạng thái / dữ liệu
    |
    +-- Proxy / load balancer -> máy chủ ứng dụng -> database / dịch vụ phụ thuộc
```

Các chặng không nhất thiết nằm trên những máy riêng biệt; DNS có thể đã được cache, HTTP có thể chạy trên HTTP/3 qua QUIC/UDP thay vì TCP, và một proxy có thể kết thúc phiên TLS. Sơ đồ trên là mô hình phổ biến để đặt câu hỏi đúng, không phải quy luật cho mọi ứng dụng.

**Nguyên tắc nền tảng:** phân biệt *triệu chứng* với *nguyên nhân*. “Ping không được” là một kết quả kiểm tra; nó chưa đủ để kết luận “máy chủ đã chết”. “HTTP 502” cho thấy một thành phần xử lý HTTP đang trả lỗi; chưa chắc đường truyền từ thiết bị người dùng tới thành phần đó có vấn đề.

## 2. Những nhóm sự cố Network Troubleshooting cần giải quyết

Có thể phân nhóm theo vị trí trong đường đi của gói tin và theo lớp giao thức. Bảng sau đưa ra dấu hiệu khởi đầu, hướng kiểm tra và cách tránh kết luận vội:

| Nhóm sự cố | Triệu chứng thường thấy | Bước kiểm tra đầu tiên | Điểm cần lưu ý |
|---|---|---|---|
| **1. Kết nối vật lý và liên kết (Layer 1–2)** | Cổng mạng mất link; Wi-Fi rớt; tốc độ liên kết bất thường | Kiểm tra trạng thái interface, cáp, switch port, SSID, tín hiệu và số lần lỗi khung | Có Wi-Fi signal không đồng nghĩa có đường tới Internet |
| **2. Cấu hình địa chỉ và mạng cục bộ** | Có link nhưng không ra khỏi LAN; IP sai dải; không có gateway | Kiểm tra IP, subnet/prefix, DHCP lease, default gateway, ARP/neighbor | IP tự gán `169.254.x.x` trên IPv4 thường gợi ý không nhận được cấu hình DHCP, nhưng cần kiểm tra ngữ cảnh |
| **3. Định tuyến, NAT và đường đi** | Chỉ một subnet/đích không tới được; đi qua VPN thì lỗi | Xem bảng route, route tới IP đích, đường về, chính sách NAT/VPN | `traceroute` bị thiếu hop không tự động chứng minh hop đó hỏng |
| **4. Phân giải tên (DNS)** | Truy cập theo tên lỗi nhưng theo IP hoặc đường kiểm tra thay thế hoạt động | Kiểm tra tên miền, bản ghi A/AAAA/CNAME, resolver đang dùng, cache | DNS trả về một IP chưa khẳng định IP đó đúng cho người dùng hoặc môi trường |
| **5. Giao vận và cổng dịch vụ** | TCP connection timeout, refused hoặc reset; một cổng lỗi nhưng cổng khác hoạt động | Kiểm tra kết nối đúng IP/cổng, listener, ACL và firewall | Timeout có thể do lọc gói, lỗi route, dịch vụ không phản hồi hoặc nhiều nguyên nhân khác |
| **6. TLS và chứng chỉ** | Trình duyệt báo lỗi bảo mật; TCP kết nối được nhưng HTTPS thất bại | Kiểm tra tên miền trên chứng chỉ, hạn dùng, chuỗi CA, SNI và đồng hồ hệ thống | Bỏ kiểm tra chứng chỉ chỉ che triệu chứng, không khắc phục nguyên nhân |
| **7. HTTP, proxy và ứng dụng** | 404, 401, 403, 502, 503, 504; chỉ một API endpoint lỗi | Xem status, headers, thời gian đáp ứng, request ID, log proxy và ứng dụng | Có phản hồi HTTP chứng tỏ đã tới một thành phần HTTP; không bảo đảm backend khỏe |
| **8. Chất lượng và hiệu năng** | Chậm, giật, gián đoạn, tải tập tin không ổn định | Đo RTT, jitter, mất gói, băng thông, retransmission, thời điểm xảy ra | Latency cao, throughput thấp và độ trễ xử lý của server là các vấn đề khác nhau |
| **9. Kiểm soát truy cập và phân đoạn** | Một nhóm người dùng bị chặn; truy cập LAN được nhưng VPN không được | Đối chiếu VLAN, ACL, firewall rule, VPN route, xác thực và chính sách proxy | `403 Forbidden` là phản hồi HTTP; có thể do phân quyền ứng dụng hoặc gateway bảo mật |
| **10. Phụ thuộc dịch vụ / phía máy chủ** | Người dùng tới được gateway nhưng API báo lỗi; chỉ một chức năng lỗi | Kiểm tra backend health, database, DNS nội bộ, kết nối từ proxy đến upstream | Cần phối hợp với chủ dịch vụ; không coi mọi lỗi ứng dụng là lỗi mạng |

### 2.1. Lớp liên kết, IP và đường đi

Tại thiết bị đầu cuối, xác minh interface đang hoạt động và có cấu hình phù hợp: địa chỉ IP, subnet mask/prefix, gateway và DNS server. Khi một máy ở mạng văn phòng có IP hợp lệ nhưng không ra Internet, có thể kiểm tra lần lượt: đến được gateway không; có default route không; có chính sách NAT/firewall chặn lưu lượng ra ngoài không. Đối với mạng có VLAN, một switch port gán sai VLAN có thể khiến thiết bị nhận IP của mạng không mong muốn. Với môi trường cloud, cũng cần xem subnet route table, security policy, network ACL và đường về.

Đừng bỏ qua **chiều về** của kết nối: gói từ client tới server có thể đến nơi, nhưng gói phản hồi đi sai route hoặc bị lọc. Trường hợp này thường tạo triệu chứng timeout dù server vẫn chạy.

### 2.2. DNS: tìm đúng đích trước khi kết nối

Người dùng truy cập bằng tên, còn giao tiếp IP cần địa chỉ. DNS lỗi có thể là `NXDOMAIN` (không tìm thấy tên theo câu trả lời nhận được), timeout tới resolver, bản ghi cũ, chọn sai resolver nội bộ/bên ngoài, hoặc client ưu tiên AAAA/IPv6 trong khi đường IPv6 gặp sự cố. Do DNS có TTL, cache và các câu trả lời khác nhau theo vùng/địa điểm, hai máy cùng truy cập một tên có thể nhận kết quả khác nhau.

Nếu DNS trả lời thành công, **đừng dừng điều tra**: địa chỉ đã phân giải còn phải có route, cổng dịch vụ phải mở và ứng dụng phải đáp ứng. Khi so sánh truy cập theo tên với truy cập tới IP, HTTPS cần giữ nguyên tên máy chủ trong HTTP Host và TLS SNI để kết quả có ý nghĩa.

### 2.3. TCP, TLS và HTTP: ba ranh giới thường bị nhầm

- **TCP**: một kết nối tới `IP:443` thành công chỉ chứng minh có thể thiết lập phiên TCP tới điểm đó tại thời điểm đo; không kiểm chứng được chứng chỉ hay mã HTTP. `Connection refused` thường là phía đích hoặc thiết bị trung gian chủ động từ chối, còn `timeout` cho biết chưa nhận được phản hồi cần thiết trong khoảng chờ.
- **TLS**: sau khi tạo kết nối, client và server phải thương lượng phiên an toàn, xác minh chứng chỉ và hostname. Sai thời gian hệ thống, thiếu intermediate CA, SNI không đúng hoặc chứng chỉ hết hạn đều có thể làm HTTPS thất bại dù TCP tốt.
- **HTTP**: mã 200 không chứng minh mọi chức năng đều khỏe; 301/302 là chuyển hướng, 401 thường liên quan xác thực, 403 thường liên quan phân quyền hoặc chính sách, 404 cho biết tài nguyên không tìm thấy theo thành phần trả lời. 502 thường gắn với gateway/proxy nhận phản hồi không hợp lệ từ upstream; 503 thường báo tạm không phục vụ; 504 thường báo gateway timeout. Cần log và cấu trúc hệ thống để xác định nguyên nhân chính xác.

Ứng dụng hiện đại cũng có thể dùng HTTP/3 trên QUIC/UDP 443. Khi lỗi chỉ xuất hiện với HTTP/3, cần kiểm tra thêm UDP, chính sách mạng và hành vi fallback, thay vì chỉ thử TCP 443.

## 3. Khoanh vùng sự cố trước khi tìm nguyên nhân

Một lỗi giống nhau về bề ngoài có thể đến từ những phạm vi ảnh hưởng rất khác nhau. Hãy hỏi:

1. **Ai bị ảnh hưởng?** Một người dùng, nhiều máy cùng Wi-Fi, một VLAN, một văn phòng, mọi khu vực hay chỉ một nhóm tài khoản?
2. **Đích nào bị ảnh hưởng?** Một hostname, một IP/cổng, một API endpoint, mọi website, hay chỉ tài nguyên nội bộ?
3. **Xảy ra khi nào?** Luôn luôn, thỉnh thoảng, vào giờ cao điểm, sau khi đổi DNS/firewall, sau triển khai hay khi bật VPN?
4. **Điều gì vẫn hoạt động?** Cùng máy mở được website khác? Cùng dịch vụ truy cập qua mạng di động được? Kết nối trực tiếp qua LAN khác gì khi đi qua proxy?
5. **Dấu hiệu cụ thể là gì?** DNS error, TCP timeout, TLS certificate error, HTTP status, thông báo hệ điều hành hay thời gian đáp ứng tăng?

Một số phép so sánh mang lại thông tin lớn:

| So sánh | Giá trị chẩn đoán |
|---|---|
| Một máy lỗi, máy cùng mạng hoạt động | Ưu tiên kiểm tra máy lỗi, DNS cache, proxy, host firewall, route và tài khoản |
| Mọi máy cùng VLAN lỗi, VLAN khác hoạt động | Ưu tiên gateway, DHCP, VLAN, ACL và đường đi riêng của VLAN |
| Truy cập từ mạng di động được, Wi-Fi văn phòng lỗi | Tập trung vào đường mạng văn phòng, DNS, proxy/firewall và chính sách |
| TCP 443 thành công, TLS thất bại | Tập trung handshake, SNI, chứng chỉ, phiên bản TLS và thiết bị can thiệp |
| TCP/TLS/HTTP tới reverse proxy thành công, `/api` trả 502 | Kiểm tra upstream của proxy, kết nối backend và log ứng dụng |
| Chỉ chậm giờ cao điểm | Tương quan thời gian với tải, queue, mất gói, retransmission và tài nguyên server |

Các so sánh chỉ giúp **ưu tiên giả thuyết**, chưa tự động loại trừ toàn bộ khả năng còn lại. Một máy hoạt động và một máy lỗi có thể do cả hai đi tới hai backend khác nhau.

## 4. Quy trình chẩn đoán dựa trên bằng chứng

### Bước 1 — Viết lại triệu chứng dưới dạng có thể kiểm tra

Thay vì “mạng chập chờn”, ghi: “Từ máy A tại VLAN 20, yêu cầu HTTPS tới `app.example.com:443` timeout khoảng 8/10 lần trong khung 09:00–09:10, trong khi từ máy B ở VLAN 30 thành công”. Ghi mốc thời gian kèm múi giờ, nguồn, đích, giao thức, cổng, tần suất và tác động.

### Bước 2 — Dựng đường đi và xác định ranh giới kiểm tra

Xác định client, DNS resolver, gateway, VPN/proxy, firewall, load balancer, server và backend liên quan. Với mỗi chặng, đặt một câu hỏi có câu trả lời kiểm chứng được: client có IP hợp lệ không; DNS trả lời gì; gói có route tới đích không; kết nối cổng có hoàn thành không; TLS báo gì; HTTP trả về gì?

### Bước 3 — Đưa ra các giả thuyết phân biệt được

Ví dụ với “không mở được HTTPS”: (H1) DNS trả sai IP; (H2) TCP 443 bị chặn; (H3) chứng chỉ TLS không hợp lệ; (H4) backend lỗi. Mỗi giả thuyết cần ít nhất một phép thử phù hợp. Không nên bắt đầu bằng việc sửa cả DNS, firewall và cấu hình máy chủ cùng lúc.

### Bước 4 — Chạy phép thử từ đúng vị trí

Một `curl` trên laptop không đại diện cho `curl` từ container ứng dụng; hai nơi có DNS, route, firewall và proxy khác nhau. Ghi vị trí thực hiện, thời điểm, lệnh, kết quả và các điều kiện có thể ảnh hưởng (VPN bật/tắt, IPv4/IPv6, proxy, hostname).

### Bước 5 — Kết hợp kết quả theo lớp

Nếu phân giải DNS lỗi thì kiểm tra resolver trước. Nếu DNS tốt và TCP 443 timeout, tìm đường đi/chính sách hoặc listener, tránh quy kết TLS. Nếu TCP tốt nhưng xác minh chứng chỉ lỗi, khoanh vùng TLS. Nếu đã nhận HTTP 502, điều tra thành phần tạo mã 502 và upstream liên quan. Khi phép đo mâu thuẫn nhau, kiểm tra cache, cân bằng tải, khác biệt máy nguồn và thời điểm.

### Bước 6 — Khắc phục có kiểm soát, đo lại và lưu bằng chứng

Chỉ thực hiện thay đổi sau khi xác định phạm vi và có kế hoạch quay lui phù hợp. Sau sửa, chạy lại **cùng phép đo**, từ **cùng nguồn**, với **cùng đích** và quan sát đủ thời gian để xác nhận lỗi biến mất. Lưu nguyên nhân đã xác nhận, thay đổi thực hiện và dấu hiệu cảnh báo có thể giám sát để phòng tái diễn.

## 5. Bộ công cụ kiểm tra cơ bản

Các lệnh dưới đây giúp phân biệt những lớp sự cố quan trọng. Thay `app.example.com` bằng hostname được phép kiểm tra, dùng tài khoản và máy chẩn đoán phù hợp với hệ thống. `example.com` và các địa chỉ `203.0.113.0/24` thuộc không gian dành cho ví dụ tài liệu.

### 5.1. Trên Linux

```bash
# Kiểm tra địa chỉ interface và đường đi tới một IP
ip -br address
ip route
ip route get 1.1.1.1

# Xác minh máy đang phân giải hostname ra địa chỉ nào
getent ahosts app.example.com
dig app.example.com A
dig app.example.com AAAA

# Thử một kết nối TCP tới đúng cổng (nếu có netcat)
nc -vz -w 3 app.example.com 443

# Đọc lỗi DNS, TCP, TLS và HTTP từ một yêu cầu HTTPS
curl -v --connect-timeout 3 --max-time 10 https://app.example.com/

# Đo thời gian DNS, kết nối TCP, TLS, phản hồi đầu tiên và tổng thời gian
curl -sS -o /dev/null --connect-timeout 3 --max-time 15 \
  -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total} status=%{http_code}\n' \
  https://app.example.com/
```

`ip route get` cho biết route mà máy dự kiến dùng; nó không tự xác nhận gói qua được firewall hoặc server có phản hồi. Những mốc `curl -w` là thời gian tích lũy tính từ khi yêu cầu bắt đầu; muốn ước tính riêng pha TLS, có thể lấy `time_appconnect - time_connect` trong một lượt đo phù hợp. Đo lặp lại và so sánh với baseline vì một phép đo đơn lẻ dễ bị nhiễu.

Khi cần kiểm tra một IP cụ thể mà vẫn giữ đúng hostname HTTP/TLS:

```bash
# 203.0.113.10 chỉ là IP minh họa: thay bằng IP thực sự cần kiểm tra.
curl -v --resolve app.example.com:443:203.0.113.10 \
  https://app.example.com/
```

`--resolve` buộc `curl` dùng địa chỉ chỉ định cho `host:port` nhưng vẫn gửi đúng Host/SNI và kiểm tra hostname của chứng chỉ. Đây là cách cô lập tác động của DNS trong phép thử; không thể tự nó chứng minh bản ghi DNS là nguyên nhân.

### 5.2. Trên Windows (PowerShell)

```powershell
# Kiểm tra interface, DNS và default gateway
Get-NetIPConfiguration

# Xem câu trả lời DNS
Resolve-DnsName app.example.com

# Xem khả năng kết nối TCP tới cổng dịch vụ
Test-NetConnection app.example.com -Port 443

# Gợi ý về đường đi IP; có hop không phản hồi là chuyện có thể xảy ra
tracert app.example.com

# Phép thử HTTPS nếu phiên bản Windows có curl.exe
curl.exe -v --connect-timeout 3 --max-time 10 https://app.example.com/
```

Nếu đang dùng proxy doanh nghiệp, cần xác định liệu công cụ có đi qua proxy hay không; trình duyệt và lệnh CLI có thể dùng các đường khác nhau. Với VPN, ghi rõ trạng thái VPN và xem route tới IP đích, không chỉ xem biểu tượng “Connected”.

### 5.3. Công cụ nào chứng minh được điều gì?

| Công cụ | Trả lời tốt câu hỏi | Không đủ để kết luận |
|---|---|---|
| `ip`, `Get-NetIPConfiguration` | Máy có IP, gateway, DNS, route thế nào? | Kết nối thực tế tới dịch vụ có thành công không? |
| `dig`, `Resolve-DnsName` | Resolver trả lời gì cho tên này? | TCP/TLS/HTTP tới IP đó có hoạt động không? |
| `ping` | Có phản hồi ICMP Echo và RTT quan sát được không? | Dịch vụ TCP 443 có sống không; không trả ICMP không đồng nghĩa host chết |
| `traceroute`, `tracert` | Các router có phản hồi thông điệp đo đường đi ở hop nào? | Hop im lặng có phải là vị trí sự cố không; đường chiều về có giống chiều đi không |
| `nc`, `Test-NetConnection` | Có thiết lập được TCP tới cổng được chỉ định không? | TLS, quyền truy cập ứng dụng hoặc dữ liệu có đúng không? |
| `curl -v` | Phân giải, kết nối, TLS, HTTP có thông báo và status nào? | Backend phía sau proxy đã hoạt động đầy đủ chưa |
| `tcpdump` / Wireshark | Trên interface quan sát được gói đi/đến, retransmission, RST, bắt tay nào? | Chắc chắn mạng ở chặng không quan sát được đã làm gì |
| Log firewall / proxy / server | Thành phần ghi nhận accept/deny, upstream error, request ID nào? | Toàn bộ đường đi đầu cuối, nếu thiếu log ở các thành phần khác |

Khi đã xác định được lưu lượng cần quan sát và có quyền phù hợp, có thể bắt gói trong khoảng ngắn, giới hạn bộ lọc và phạm vi lưu trữ. Ví dụ với một máy đích cụ thể:

```bash
# Chạy trên interface và máy có quyền quan sát lưu lượng liên quan.
# Thay 203.0.113.10 bằng IP thực tế; Ctrl+C để dừng.
sudo tcpdump -ni any 'host 203.0.113.10 and tcp port 443'
```

Nếu chỉ thấy SYN lặp lại mà không thấy SYN-ACK tại **điểm đo này**, đó là bằng chứng không thấy hoàn tất bắt tay ở đây; cần kiểm tra tại phía đích hoặc ở thiết bị trung gian để biết gói rơi ở đâu. Nếu thấy RST, cần xác định ai phát RST. TLS mã hóa nội dung ứng dụng nên packet capture thông thường không thể tự hiển thị HTTP payload đã mã hóa. Dữ liệu gói và log có thể chứa IP cá nhân, token hoặc thông tin nhạy cảm; giới hạn truy cập và chia sẻ bản đã che dữ liệu cần thiết.

## 6. Tình huống thực hành

### Tình huống A — “Không truy cập được theo tên, nhưng dịch vụ vẫn hoạt động”

**Triệu chứng:** Máy A báo `Could not resolve host: app.example.com`; máy B cùng môi trường phân giải được và mở HTTPS thành công.

1. Từ máy A, kiểm tra cấu hình resolver và chạy `Resolve-DnsName` hoặc `dig`; ghi nguyên văn loại lỗi (ví dụ timeout hay NXDOMAIN).
2. Từ máy B, ghi địa chỉ A/AAAA trả về và resolver đang sử dụng. So sánh cấu hình DNS, VPN, search domain, cache và thời điểm.
3. Nếu đã có IP hợp lệ từ nguồn tin cậy, thử `curl --resolve` từ máy A để giữ hostname/TLS và kiểm tra đường kết nối, chỉ khi IP đó thực sự thuộc dịch vụ cần kiểm tra.
4. Nếu thử nghiệm với IP đúng hoạt động, trong khi truy vấn DNS vẫn lỗi, tăng mức ưu tiên điều tra resolver, cấu hình phân giải hoặc cache. Nếu thử nghiệm với IP cũng lỗi, còn tồn tại vấn đề kết nối hoặc ứng dụng.

**Kết luận đúng mức:** đã có bằng chứng phân giải tên ở máy A không hoạt động như kỳ vọng; chưa đủ để chỉ đích danh máy chủ DNS hỏng nếu chưa phân biệt sai cấu hình, vùng DNS, VPN hoặc chính sách mạng.

### Tình huống B — “DNS đúng nhưng cổng 443 bị timeout”

**Triệu chứng:** Tên `api.example.com` trả về IP dự kiến; thử TCP 443 từ VLAN 20 timeout, từ VLAN 30 thành công.

1. Xác nhận hai máy đang dùng cùng IP đích, cổng, thời điểm và đường proxy/VPN tương đương.
2. So sánh route, gateway, ACL/firewall theo nguồn VLAN 20 và VLAN 30; kiểm tra xem server chỉ cho phép một số dải nguồn hay không.
3. Đọc firewall flow log hoặc bắt gói ở hai đầu tại thời điểm thử: SYN có rời máy nguồn, tới đích và nhận SYN-ACK hay không?
4. Nếu có bản ghi deny khớp nguồn, đích và cổng, mới coi đó là bằng chứng trực tiếp của chính sách chặn. Nếu không có log hoặc capture, giữ nhiều giả thuyết như asymmetric routing, lọc gói, NAT hoặc server chưa nghe cổng ở đường đang xét.

**Bài học:** DNS thành công không bảo đảm kết nối TCP; timeout đơn lẻ không cho biết chính xác thiết bị làm rơi gói.

### Tình huống C — “Website mở được nhưng API trả HTTP 502”

**Triệu chứng:** Trang chủ trả 200, nhưng `GET /api/orders` trả 502. `curl -v` cho thấy kết nối TCP và TLS tới proxy hoàn tất.

1. Ghi mã HTTP, thời điểm, URL/path và request ID nếu response có cung cấp; không đưa token hoặc cookie vào báo cáo.
2. Xác định proxy/load balancer nào tạo 502 qua cấu hình và log; không mặc định mọi mã 502 đến từ cùng một lớp.
3. Từ môi trường proxy, kiểm tra DNS nội bộ của upstream, cổng backend, trạng thái health check, kết nối mạng tới backend và log ứng dụng.
4. Đối chiếu lỗi 502 với sự kiện triển khai, backend restart, quá tải hoặc lỗi phụ thuộc. Sau khi sửa đúng nguyên nhân, kiểm tra lại `/api/orders` và các đường dẫn liên quan.

**Bài học:** người dùng có thể kết nối thành công tới proxy nhưng luồng từ proxy tới backend lỗi; đây vẫn là một ca troubleshooting đầu cuối cần phối hợp mạng và ứng dụng.

### Tình huống D — “Ứng dụng chậm thất thường”

**Triệu chứng:** Người dùng báo mở trang mất 5–10 giây vào giờ cao điểm; thỉnh thoảng thao tác bình thường.

1. Đo nhiều lượt bằng `curl -w` tại cùng nguồn, phân biệt thời gian DNS, TCP, TLS, first byte và total; ghi thời điểm từng lượt.
2. So sánh với vị trí khác và dữ liệu server: CPU, hàng đợi, số kết nối, thời gian xử lý request, tỷ lệ lỗi.
3. Nếu TCP connect tăng và thấy retransmission/mất gói trên đúng đường, điều tra chất lượng mạng, nghẽn, shaping hoặc thiết bị trung gian.
4. Nếu kết nối nhanh nhưng `time_starttransfer` tăng mạnh, điều tra proxy, backend, truy vấn dữ liệu và phụ thuộc; chưa quy hết cho mạng.
5. Kiểm tra cả IPv4/IPv6, Wi-Fi so với Ethernet hoặc VPN khi có dấu hiệu các đường khác nhau cho kết quả khác.

**Bài học:** “chậm” là triệu chứng cần phân tách thành độ trễ kết nối, độ trễ xử lý và tốc độ truyền dữ liệu. Một phép `ping` nhanh không chứng minh ứng dụng nhanh.

## 7. Các sai lầm thường gặp

- **Sửa trước, đo sau:** thay DNS, tắt firewall hoặc khởi động lại hàng loạt sẽ làm mờ nguyên nhân và tạo rủi ro mới. Cần ghi bằng chứng và phạm vi trước khi đổi cấu hình.
- **Coi ping như phép đo toàn bộ dịch vụ:** ICMP có thể bị giới hạn hoặc chặn, trong khi HTTPS vẫn chạy tốt. Hãy thử giao thức và cổng thực tế.
- **Nhìn một kết quả rồi kết luận:** một phép traceroute, một lần curl hoặc một HTTP 5xx chưa đủ khẳng định thủ phạm. Kết hợp từ phía nguồn, đường đi và phía đích.
- **Bỏ qua IPv6 và proxy:** phân giải AAAA, proxy tự động hay VPN split tunneling có thể khiến hai công cụ trên cùng máy đi hai đường khác nhau.
- **Bỏ qua sự khác biệt theo thời gian:** DNS cache, cân bằng tải, quá tải giờ cao điểm và chính sách thay đổi theo phiên có thể khiến lỗi không tái hiện ngay.
- **Vô hiệu hóa bảo mật để “hết lỗi”:** `curl -k` hoặc bỏ kiểm tra chứng chỉ có thể giúp quan sát trong một số phép thử được phép, nhưng không phải cách khắc phục lỗi TLS. Phải tìm nguyên nhân xác minh chứng chỉ thất bại.
- **Đọc log thiếu ngữ cảnh:** một dòng “connection reset” cần gắn với nguồn, đích, request ID, timestamp và chiều kết nối; tránh quy kết sai thành phần.

## 8. Mẫu ghi nhận và bàn giao sự cố

Một báo cáo ngắn nhưng có khả năng tái hiện nên chứa:

```text
Triệu chứng       : HTTPS /api/orders trả 502, khoảng 7/10 yêu cầu
Bắt đầu           : 2026-12-08 09:05 ICT (UTC+07:00)
Phạm vi           : Người dùng ở văn phòng A; văn phòng B chưa ghi nhận
Nguồn             : Máy kiểm tra tại VLAN 20 (ghi IP nội bộ trong hệ thống ticket)
Đích              : app.example.com:443, đường dẫn /api/orders
Bằng chứng        : DNS ra IP dự kiến; TCP và TLS hoàn tất;
                    proxy trả HTTP 502; request ID đã ghi lại
Đối chứng         : /health trả 200; từ mạng B /api/orders trả 200
Giả thuyết        : Lỗi upstream theo đường/nhóm backend của văn phòng A
Việc cần kiểm tra : Proxy log theo request ID, trạng thái backend và route liên quan
Sau thay đổi      : Lặp lại cùng phép thử, ghi tỷ lệ lỗi và thời gian đáp ứng
```

Các giá trị trên **chỉ là ví dụ giả định**, không phải dữ liệu sự cố thực tế. Với hệ thống thật, lưu output nguyên gốc ở nơi được quản lý, đồng bộ mốc giờ và loại bỏ mật khẩu, token, cookie cùng thông tin không cần thiết trước khi chia sẻ.

## 9. Tự kiểm tra kiến thức

1. Một dịch vụ trả HTTP 503. Bạn đã chứng minh được điều gì về đường từ client tới thành phần trả 503? Còn những lớp nào cần điều tra?
2. DNS trả IP đúng nhưng `Test-NetConnection -Port 443` thất bại. Vì sao chưa thể khẳng định firewall là nguyên nhân?
3. Một máy kết nối VPN thành công nhưng không truy cập được subnet nội bộ. Bạn sẽ đối chiếu những thông tin nào về địa chỉ IP, route, split tunneling, DNS và ACL?
4. Nếu `curl` báo lỗi xác minh chứng chỉ, tại sao kiểm tra lại bằng `curl -k` không phải là cách sửa?

**Gợi ý:** (1) đã nhận phản hồi từ một thành phần HTTP nhưng backend có thể vẫn lỗi; (2) listener, route, đường về và thiết bị lọc đều có thể liên quan; (3) đối chiếu route tới IP đích, DNS và chính sách cho traffic VPN tại cả hai đầu; (4) bỏ xác minh chỉ che lỗi bảo mật, cần kiểm tra certificate chain, hostname, thời gian và cấu hình TLS.

Tư duy chẩn đoán mạng tốt bắt đầu bằng việc mô tả rõ **ai gặp lỗi, tới đâu, ở lớp nào, khi nào và bằng chứng nào cho thấy điều đó**. Khi kiểm tra lần lượt từ DNS/IP/routing tới TCP/TLS/HTTP và các phụ thuộc ứng dụng, người xử lý có thể thu hẹp phạm vi nguyên nhân trước khi thay đổi hệ thống và xác minh được sự cố thực sự đã được giải quyết.
