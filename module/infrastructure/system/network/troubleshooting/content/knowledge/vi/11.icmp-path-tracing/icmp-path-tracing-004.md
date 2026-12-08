# So sánh thăm dò bằng ICMP, UDP và TCP

## Mục tiêu học tập

Trong chương **ICMP và đường đi** của mô-đun **NETWORK_TROUBLESHOOTING**, cùng một đích mạng có thể trả lời ping, không hiện đủ hop trên traceroute UDP, nhưng lại mở TCP/443 bình thường. Những kết quả này không nhất thiết mâu thuẫn. Chúng có thể xuất hiện vì ICMP, UDP và TCP tạo ra các gói tin khác nhau, gặp các chính sách mạng khác nhau và yêu cầu các loại phản hồi khác nhau.

Muốn chẩn đoán đúng, người xử lý phải biết **phép thăm dò gửi gói gì, hy vọng nhận gì, công cụ đo từ đâu và việc không nhận phản hồi có giới hạn kết luận như thế nào**. Bài học tập trung vào việc đo có mục tiêu, đọc gói tin/log, so sánh ba kiểu thăm dò và tránh thay đổi route, firewall hay DNS theo suy đoán.

Sau bài học, bạn có thể:

- Phân biệt **ICMP Echo**, **traceroute dùng UDP**, **traceroute dùng ICMP** và **traceroute dùng TCP SYN**.
- Giải thích vai trò của **TTL/Hop Limit**, **ICMP Time Exceeded**, **ICMP Destination Unreachable**, **TCP SYN-ACK/RST**.
- Đọc kết quả `ping`, `traceroute`, `tracert`, `Test-NetConnection`, `nc` và packet capture theo đúng phạm vi.
- Hiểu vì sao dấu `* * *`, RTT cao ở một hop, hoặc ICMP bị chặn **không tự chứng minh** gói ứng dụng không đi được.
- Thiết kế phép đo đối chứng theo **cùng client, cùng IP đích, thời điểm, giao thức, cổng và đường mạng**, đồng thời nhận diện tác động của ACL, NAT, ECMP và đường trả lời.
- Viết kết luận có bằng chứng để quyết định bước kiểm tra DNS, IP routing, TCP, TLS hay HTTP tiếp theo.

> **Quy tắc:** `ping` và `traceroute` là công cụ quan sát đường đi, không phải giấy chứng nhận dịch vụ hoạt động hoặc tuyến mạng chắc chắn bị lỗi. Luôn đối chiếu với **giao thức và cổng của ứng dụng thật**.

## 1. Một dịch vụ đích, nhiều kiểu thăm dò

Giả sử ứng dụng cần kết nối đến HTTPS của `api.example.test` trên TCP/443. Sau khi xác minh DNS trả về IP `192.0.2.20` (địa chỉ dành cho tài liệu), kỹ thuật viên có thể chọn:

| Cách kiểm tra | Gói thăm dò | Phản hồi mong đợi ở đích | Điều có thể quan sát |
| --- | --- | --- | --- |
| **ICMP Echo (ping)** | ICMPv4 Echo Request hoặc ICMPv6 Echo Request | Echo Reply nếu được phép và host trả lời | Khả năng trao đổi ICMP Echo và thời gian khứ hồi |
| **Traceroute bằng UDP** | Datagram UDP, thường gửi tới cổng đích cao và thay đổi theo probe | Thường ICMP Port Unreachable nếu cổng đích không lắng nghe và gói không bị lọc | Các router phản hồi Time Exceeded, và có thể nhận biết đích bằng Port Unreachable |
| **Traceroute bằng ICMP** | Echo Request có TTL/Hop Limit tăng dần | Echo Reply ở đích nếu được phép | Các router phản hồi Time Exceeded, đích phản hồi Echo Reply |
| **Traceroute bằng TCP** | Thường gói TCP SYN tới một cổng đã chọn, ví dụ 443 | SYN-ACK nếu cổng chấp nhận kết nối, hoặc RST nếu bị từ chối | Đường phản hồi Time Exceeded và dấu hiệu cổng TCP đích đã được tiếp cận |
| **Thử kết nối TCP** | Bắt tay TCP tới đích/cổng cụ thể | SYN-ACK rồi hoàn tất handshake nếu thành công | Khả năng thiết lập kết nối TCP; chưa kiểm tra TLS/HTTP |

**Điểm quan trọng:** phản hồi TCP **RST** từ một đích có thể là bằng chứng đường TCP đến endpoint hoặc một thiết bị trả RST đã hoạt động; nó không đồng nghĩa cổng mở. Một firewall/proxy trung gian cũng có thể tạo RST hoặc ICMP Unreachable, vì vậy cần kiểm tra nguồn phản hồi và cấu trúc mạng trước khi khẳng định do chính máy đích phát.

Cả ba loại traceroute đều dựa trên cơ chế **TTL/Hop Limit**; chúng khác nhau chủ yếu ở gói thăm dò và cách nhận biết phản hồi cuối.

## 2. Cơ chế TTL, Hop Limit và phản hồi ICMP

### 2.1. TTL ở IPv4

Mỗi gói IPv4 có trường **Time To Live (TTL)**. Trong quá trình forwarding, router giảm TTL theo quy tắc IPv4. Khi gói hết TTL trước khi tới đích, router thường bỏ gói và có thể trả **ICMP Time Exceeded** về nguồn. `traceroute` gửi các probe có TTL bắt đầu từ 1, rồi 2, 3… để nhận phản hồi từ các router ở xa dần.

~~~text
Máy A          Router R1           Router R2           Router R3           Máy B
  |                 |                   |                   |                 |
  | -- TTL=1 ------>|                   |                   |                 |
  |<-- Time Exceeded|                   |                   |                 |
  |                 |                   |                   |                 |
  | -- TTL=2 -------------------------->|                   |                 |
  |<----------------- Time Exceeded ----|                   |                 |
  |                 |                   |                   |                 |
  | -- TTL=3 ---------------------------------------------->|                 |
  |<------------------------------------- Time Exceeded ----|                 |
  |                 |                   |                   |                 |
  | -- TTL=4 ---------------------------------------------------------------->|
  |<------------------------- Phản hồi đích tùy loại probe -------------------|
~~~

Trong IPv4, bản tin **ICMP Time Exceeded** do TTL hết thường có **Type 11, Code 0**. Với IPv6, cơ chế tương tự dùng **Hop Limit** và **ICMPv6 Time Exceeded**, thường là **Type 3, Code 0** cho hop limit exceeded in transit.

Router **có thể không gửi** Time Exceeded vì filtering, rate limiting, chính sách điều khiển hay thiết kế forwarding. Vì thế, traceroute thiếu một hop chưa đủ chứng minh router đó không forward traffic.

### 2.2. ICMP Time Exceeded khác ICMP Echo Reply

- **Echo Reply** cho biết có một bên phản hồi Echo Request và gói trả về đến điểm đo.
- **Time Exceeded** cho biết một thiết bị mạng đã xử lý probe với TTL/Hop Limit không còn đủ để đi tiếp và đã tạo thông báo phản hồi.
- **Destination Unreachable** có nhiều loại/code: có thể báo cổng UDP không có dịch vụ, mạng/host không đến được hoặc traffic bị từ chối theo chính sách.
- **Không có phản hồi** có thể do probe bị lọc, thiết bị không tạo ICMP, gói ICMP trả về bị chặn hoặc hạn thời gian của công cụ quá ngắn.

Trong IPv4, thông báo **Destination Unreachable, Port Unreachable** thường có **Type 3, Code 3**. Với IPv6, ICMPv6 **Destination Unreachable, Port Unreachable** thường là **Type 1, Code 4**. Các thông báo này có ý nghĩa khác hoàn toàn với Echo Reply hay Time Exceeded, và sự xuất hiện của chúng không tự chứng minh ứng dụng đích có một UDP service hoạt động.

### 2.3. Thời gian RTT của từng hop đo gì?

Một traceroute có thể hiện:

~~~text
1   1.1 ms    1.2 ms     1.3 ms
2   3.8 ms    4.1 ms     4.0 ms
3   96.0 ms   4.4 ms     5.2 ms
4   6.7 ms    7.1 ms     6.9 ms
5   8.0 ms    8.1 ms     8.3 ms
~~~

RTT ở hop 3 là **thời gian khứ hồi của probe tạo ra thông báo ICMP từ hop đó**, không phải độ trễ một chiều của đường R2→R3 và cũng không phải thời gian forwarding mọi gói qua router. Router có thể xử lý và rate-limit ICMP ở control plane khác với chuyển tiếp gói dữ liệu. Khi hop sau và đích có RTT bình thường, **không nên kết luận hop 3 đang gây thêm 90 ms vào toàn tuyến**.

Các RTT ở các hop khác nhau còn chịu ảnh hưởng của **đường trả về**, vị trí interface phát ICMP, hàng đợi, tải CPU và lịch chọn probe. Không lấy RTT hop N trừ RTT hop N−1 rồi coi đó là độ trễ chính xác của một liên kết vật lý.

## 3. ICMP Echo: thuận tiện nhưng không đại diện cho mọi dịch vụ

### 3.1. Ping thực sự kiểm tra điều gì?

`ping` thường gửi ICMP Echo Request và đợi Echo Reply. Với IPv4, Echo Request và Echo Reply có **ICMP Type 8 và Type 0**. Với IPv6, cặp tương ứng có **ICMPv6 Type 128 và Type 129**.

Nếu nhận Echo Reply, bạn có bằng chứng rằng gói Echo và gói trả lời đã đi qua đường phù hợp ở lần đo đó. **Không suy ra** mọi cổng TCP mở hoặc TLS/HTTP hoạt động.

Nếu mất Echo Reply, có thể là:

- Host, gateway hoặc firewall **chủ động không trả lời Echo**.
- ICMP bị lọc hoặc bị **rate-limit** theo nguồn, giao diện hoặc loại thông điệp.
- Đường đi hoặc đường trả có lỗi packet loss, routing/NAT.
- Địa chỉ đích sai, host mất kết nối, hoặc kết quả DNS trỏ sai IP.
- Công cụ dùng IPv6 nhưng dịch vụ thực dùng IPv4, hoặc ngược lại.

Đây là các **giả thuyết**, không phải kết luận.

### 3.2. Phép thử có giới hạn

Linux/macOS, với địa chỉ IP đã xác minh:

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Ba Echo Request; tùy hệ điều hành, cú pháp timeout khác nhau.
ping -c 3 192.0.2.20
~~~

Windows PowerShell hoặc Command Prompt:

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")
ping -n 3 -w 1000 192.0.2.20
~~~

Trên Linux, nếu muốn đặt thời hạn đợi cho từng Echo, có thể dùng `ping -c 3 -W 1 192.0.2.20` theo cú pháp của iputils; không giả định mọi bản `ping` trên macOS/BSD diễn giải `-W` giống Linux.

Ghi **số probe gửi/nhận, packet loss, min/avg/max RTT, địa chỉ thực**, hệ điều hành, thời điểm, loại địa chỉ IPv4/IPv6 và bối cảnh VPN/route. Không chạy ping liên tục vô hạn trên tuyến đang sự cố nếu chưa có lý do và giới hạn rõ ràng.

### 3.3. Ping gateway khác ping đích ứng dụng

Ping được default gateway chỉ chứng minh đường ICMP tới gateway trong phép thử; nó không đảm bảo đường tới backend đi qua router, firewall, VPN hoặc Internet hoạt động. Ngược lại, không ping được gateway vì gateway không trả ICMP **không tự chứng minh** gateway không chuyển tiếp TCP.

Khi nghi lỗi ứng dụng TCP/443, nên đo TCP/443 thật và so với ICMP Echo, không kết thúc điều tra ở một phép ping.

## 4. Traceroute bằng UDP: vì sao dễ bị firewall làm sai lệch?

### 4.1. Cách hoạt động điển hình

Nhiều phiên bản `traceroute` trên Unix/Linux ở chế độ mặc định gửi **UDP** tới các cổng đích cao, thường bắt đầu gần **33434**, với TTL tăng dần. Cổng có thể tăng giữa các probe. Khi TTL hết, router trung gian có thể gửi **ICMP Time Exceeded**.

Nếu probe tới đích tại một UDP port không có ứng dụng lắng nghe, đích có thể phản hồi **ICMP Port Unreachable**; nhiều trình traceroute coi đây là dấu hiệu đã tới đích và dừng.

~~~text
Nguồn A                 Router R1          Router R2              Đích B
  | UDP dport 33434 TTL1 -->|
  |<--------- Time Exceeded |
  | UDP dport 33435 TTL2 ----------------->|
  |<------------------------ Time Exceeded |
  | UDP dport 33436 TTL3 ----------------------------------->|
  |<------------------------------------- Port Unreachable --|
~~~

**Cẩn trọng:** quy tắc cổng UDP và cách xử lý đích thay đổi theo công cụ, hệ điều hành và tùy chọn; không mặc định mọi traceroute UDP đều dùng một cổng cố định.

### 4.2. Khi nào UDP traceroute không đi đến kết thúc?

- Firewall hoặc ACL chặn các **UDP destination ports cao** mà traceroute dùng, trong khi TCP/443 vẫn được cho phép.
- Router hoặc đích không tạo/không cho ICMP Time Exceeded và Port Unreachable trả về.
- NAT/middlebox thay đổi thông tin luồng khiến phản hồi không ghép được với probe.
- ECMP/load balancing chọn đường khác cho probe có cổng UDP khác nhau.
- Đường trả về từ router/đích bị lọc hoặc ICMP trả về bị rate-limit.
- Đích có UDP service thật trên cổng được dùng hoặc xử lý UDP im lặng, nên không có Port Unreachable dù gói có thể đã đến.

**Một traceroute UDP dừng ở hop 8 không chứng minh hop 8 hay hop 9 đã hỏng.** Nó chỉ chứng minh công cụ không nhận đủ các phản hồi được mong đợi sau vị trí đó, trong cấu hình thử cụ thể.

## 5. Traceroute bằng ICMP: đọc khác ping và UDP thế nào?

Một traceroute ICMP thường gửi **ICMP Echo Request** với TTL lần lượt 1, 2, 3… Đích có thể trả **Echo Reply**, còn router trung gian có thể trả **Time Exceeded**.

Điều này khác ping ở chỗ ping thông thường dùng TTL đủ lớn để **hướng tới đích ngay**, còn traceroute cố ý giảm TTL để thăm dò các hop.

Trên Windows, `tracert` truyền thống dùng **ICMP Echo Request** để dò tuyến. Trên Linux có thể chọn chế độ ICMP với `traceroute -I` nếu bản công cụ hỗ trợ.

### 5.1. Điểm mạnh và giới hạn

- ICMP traceroute có thể đi xa hơn UDP traceroute nếu chính sách mạng ưu tiên/cho phép Echo nhưng chặn UDP cổng cao.
- Nó có thể không hiện đích nếu đích chặn Echo Reply dù một dịch vụ TCP vẫn hoạt động.
- ICMP Time Exceeded ở router trung gian vẫn có thể bị rate-limit/lọc độc lập với Echo Reply.
- Khác biệt giữa ICMP và UDP path có thể do firewall hoặc **hashing ECMP theo giao thức/flow**, không tự chứng minh route thay đổi về mặt cấu hình.

Khi so ICMP traceroute với UDP traceroute, nên đo **cùng IP, nguồn, thời điểm gần nhau**, ghi rõ công cụ và số probe mỗi hop. Không dùng kết quả ICMP đến hostname A so với UDP đến một IP khác được DNS trả theo thời điểm khác rồi quy kết do giao thức.

## 6. Traceroute bằng TCP: gần với luồng ứng dụng hơn nhưng chưa đủ

Trong các công cụ hỗ trợ, TCP traceroute có thể gửi **TCP SYN** tới một cổng ứng dụng cụ thể, ví dụ TCP/443. Điều này giúp kiểm tra đường đi chịu chính sách mạng gần với kết nối HTTPS hơn so với UDP cổng cao hoặc ICMP Echo.

Nếu SYN tới được endpoint và cổng được cho phép, nguồn có thể nhận **SYN-ACK**. Nếu cổng bị từ chối, có thể nhận **RST**. Một firewall hoặc proxy có thể tạo phản hồi thay đích thực; kết quả cần đọc cùng topology và địa chỉ nguồn.

**Không nhầm:** TCP traceroute nhận SYN-ACK **chưa chứng minh** một phiên TCP hoàn chỉnh, TLS handshake hoặc HTTP request hoạt động. Để kiểm tra dịch vụ thật, phải làm phép thử kết nối TCP hoặc HTTPS riêng.

### 6.1. Các tình huống cần chú ý

| Dấu hiệu TCP traceroute | Ý nghĩa có thể có | Giới hạn |
| --- | --- | --- |
| Có SYN-ACK từ endpoint thích hợp | TCP SYN tới cổng có bên chấp nhận; đường trả SYN-ACK hoạt động | Chưa biết ứng dụng xử lý TLS/HTTP ra sao |
| Có RST | Có thiết bị đã từ chối kết nối hoặc cổng không mở | RST có thể do firewall/middlebox, không nhất thiết chính server |
| Không phản hồi | Probe hoặc phản hồi có thể bị lọc/thất lạc, timeout | Không chỉ ra chính xác hop lỗi |
| Một số hop không có Time Exceeded nhưng cuối có SYN-ACK | Forwarding dữ liệu TCP có thể hoạt động qua những hop đó | Hop im lặng không chứng minh bị hỏng |
| Kết quả khác traceroute ICMP/UDP | Policy hoặc flow path khác nhau | Không tự xác định thay đổi routing |

Trong mạng có SYN proxy, load balancer hoặc NAT, TCP handshake có thể kết thúc ở thiết bị trung gian. Do đó, **địa chỉ đích ứng dụng thực sự kết nối** và cách thiết bị trung gian xử lý cũng phải được biết.

## 7. Bộ lệnh so sánh trên Linux

Ví dụ này dùng **IP tài liệu 192.0.2.20**, chỉ để mô tả cú pháp. Trên hệ thống thật, phải thay bằng IP đích được xác minh và được phép kiểm tra. Một số thao tác traceroute TCP/ICMP có thể cần quyền phù hợp, hoặc công cụ chưa được cài.

### 7.1. Ba kiểu thăm dò cùng một đích

~~~bash
# Mốc đo
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# ICMP Echo tới đích (ba gói)
ping -c 3 192.0.2.20

# Traceroute UDP mặc định theo triển khai traceroute trên Linux
# -n: không thực hiện DNS reverse lookup cho IP các hop
# -m: giới hạn số hop; -w: thời gian đợi; -q: một probe/hop
traceroute -n -m 16 -w 1 -q 1 192.0.2.20

# Traceroute ICMP Echo (nếu hỗ trợ)
traceroute -I -n -m 16 -w 1 -q 1 192.0.2.20

# Traceroute TCP SYN tới cổng 443 (nếu hỗ trợ)
traceroute -T -p 443 -n -m 16 -w 1 -q 1 192.0.2.20
~~~

**Lưu ý tương thích:** các cờ `-I`, `-T`, `-p`, `-q`, `-m` và `-w` trong ví dụ mô tả cách dùng thường thấy của `traceroute` trên Linux. Phiên bản BSD/macOS hoặc công cụ traceroute khác có thể không hỗ trợ cùng cú pháp hay tùy chọn TCP. Xem trợ giúp bản đang cài và ghi phiên bản trước khi diễn giải. Không cố cài công cụ hoặc nâng quyền trên máy sản xuất chỉ để chạy một phép thử chưa được phê duyệt.

`-n` giúp tránh việc tên reverse DNS chậm hoặc thất bại làm nhiễu việc quan sát đường đi. Nếu muốn định danh router, hãy làm việc tra tên riêng có kiểm soát; hostname hiển thị trong traceroute không tự chứng minh quyền sở hữu một hop.

### 7.2. Kiểm tra cổng TCP thật

~~~bash
# Một phép thử kết nối TCP tới 443, thời hạn ngắn
nc -vz -w 3 192.0.2.20 443
~~~

Nếu ứng dụng sử dụng HTTPS theo hostname, nên kiểm tra **đúng hostname/SNI** với một request đọc an toàn để không vô tình tạo lỗi xác thực tên chứng chỉ:

~~~bash
# Ví dụ chỉ minh họa; thay hostname bằng endpoint được phép.
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 10 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http=%{http_code} tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/health'
printf 'curl_exit=%s\n' "$?"
~~~

Nếu DNS trả nhiều IP, ghi lại `remote_ip` thực tế. Kết quả `nc` tới một IP có thể khác với cURL theo hostname đến IP khác. Các thời gian cURL là **mốc cộng dồn** từ đầu request, không phải các khoảng độc lập; TCP connect tốt không đảm bảo TLS/HTTP thành công. Tránh `--insecure` để che lỗi TLS.

## 8. Bộ lệnh trên Windows và các giới hạn

`tracert` Windows truyền thống thăm dò bằng **ICMP Echo** với TTL tăng dần. Các lệnh minh họa:

~~~powershell
# Thời gian UTC
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# Ba ICMP Echo Request, thời hạn 1 giây mỗi request
ping -n 3 -w 1000 192.0.2.20

# Tracert ICMP, tắt reverse DNS, giới hạn 16 hop và 1 giây đợi/hop
tracert -d -h 16 -w 1000 192.0.2.20

# TCP connectivity thật tới port 443
Test-NetConnection -ComputerName "192.0.2.20" -Port 443 -InformationLevel Detailed
~~~

`Test-NetConnection -Port 443` kiểm tra TCP đến một cổng, **không tương đương** TCP traceroute qua các TTL. Windows `tracert` cũng không tự biến thành UDP/TCP traceroute khi đổi cổng. Nếu cần thực hiện TCP/UDP traceroute trên Windows, sử dụng công cụ được tổ chức phê duyệt và xác minh cách nó sinh probe; không tự tải công cụ lạ về hệ thống vận hành.

**Không kết luận:** `TcpTestSucceeded: True` có nghĩa dịch vụ web khỏe. Nó cho biết kết nối TCP trong phép thử thành công, còn TLS, HTTP status và nội dung ứng dụng phải được kiểm tra riêng.

## 9. Đọc dấu sao, hop cuối và đường đi bất đối xứng

### 9.1. Dấu `* * *` không đồng nghĩa “router hỏng”

Ví dụ minh họa với ba probe/hop:

~~~text
 1  192.0.2.1       1.0 ms   1.1 ms   1.0 ms
 2  198.51.100.1    3.0 ms   3.2 ms   3.1 ms
 3  *               *        *
 4  203.0.113.9     8.0 ms   8.1 ms   8.0 ms
 5  192.0.2.20     10.0 ms  10.2 ms   9.9 ms
~~~

Hop 3 không trả lời probe, nhưng các hop sau và đích có phản hồi. Đây là bằng chứng rất rõ rằng **việc không thấy Time Exceeded từ hop 3 không tự chứng minh lưu lượng bị chặn tại hop 3**.

Những nguyên nhân phổ biến gồm:

- Router không gửi ICMP Time Exceeded, hoặc giới hạn tốc độ tạo ICMP.
- ICMP response không về được client theo đường trả.
- Firewall lọc probe/response, nhưng vẫn forward gói ứng dụng.
- Traceroute ghép probe vào những đường ECMP khác nhau.
- Một số thiết bị/đoạn mạng không biểu lộ hop IP như mong đợi, tùy kỹ thuật tunneling/MPLS/overlay.

### 9.2. Nếu từ hop N trở đi đều sao

Vẫn **không đủ** chứng minh hop N là nơi packet data bị mất. Có thể:

1. Tất cả các router/đích phía sau đều lọc Time Exceeded/Echo/Port Unreachable.
2. Loại probe bị ACL chặn nhưng TCP/443 đi được.
3. Đường trả lời ICMP bị lọc ở một điểm khác.
4. TTL/hop limit của công cụ đã đến giới hạn hoặc timeout quá ngắn.
5. Địa chỉ đích không phản hồi hoặc không có tuyến thực sự.

Phép đo tiếp nên là **TCP/443 tới đúng đích**, traceroute theo loại probe khác, log firewall/router, hoặc capture ở hai đầu khi cần. Không lập tức yêu cầu thay router ở hop cuối có số.

### 9.3. Đường đi và đường trả có thể khác

Traceroute quan sát các phản hồi về nguồn; **đường đi của probe hướng tới đích và đường hồi của ICMP** có thể khác nhau. Mạng Internet, VPN doanh nghiệp, WAN đa đường và định tuyến bất đối xứng khiến hop RTT hoặc tuyến một chiều không thể suy ra chính xác chỉ từ một traceroute.

Nếu điều tra lỗi một chiều, phối hợp đo từ cả hai đầu/điểm mạng được phép và log tuyến thực, tránh diễn giải traceroute theo chiều A→B như sơ đồ bắt buộc cho B→A.

### 9.4. ECMP và thay đổi thông tin probe

**Equal-Cost Multi-Path (ECMP)** thường chọn next hop theo hash các thuộc tính luồng như IP nguồn/đích, giao thức và cổng. Traceroute UDP mặc định có thể **đổi destination port giữa probe**, khiến mỗi probe được hash sang một nhánh khác nhau. Vì thế, hai traceroute cùng đích nhưng khác giao thức hoặc cổng **có thể hiện đường đi khác** mà không hề có thay đổi route.

Một số công cụ như Paris traceroute cố giữ tính nhất quán của định danh luồng để giảm nhiễu ECMP, nhưng sự hỗ trợ và giới hạn tùy công cụ. Trong điều tra thực tế, ghi loại probe, port, địa chỉ nguồn và các điều kiện ảnh hưởng hash, rồi đối chiếu log tuyến trước khi gọi đây là “route flap”.

## 10. Chọn phép thử ít tác động và có giá trị nhất

| Câu hỏi đang cần trả lời | Phép thử đầu tiên thường hữu ích | Vì sao |
| --- | --- | --- |
| Đích có trả lời Echo Request không? | 2–3 gói `ping` có thời hạn | Kiểm tra ICMP Echo một cách ít tải |
| Các hop có tạo Time Exceeded cho một loại probe không? | `traceroute` giới hạn số hop/probe | Quan sát phản hồi trung gian, không đo mọi gói dữ liệu |
| UDP probe bị chặn khác ICMP không? | UDP traceroute so ICMP traceroute cùng IP | Phân biệt phần nào ảnh hưởng của giao thức/ACL |
| TCP/443 của ứng dụng có được phép đi qua mạng không? | TCP probe/connection tới cổng 443 | Gần với traffic thực hơn ICMP Echo |
| TCP được nhưng HTTPS vẫn lỗi vì sao? | cURL/HTTPS đúng hostname và log gateway | Kiểm tra TLS, HTTP và backend |
| Vì sao traceroute thiếu hop? | Đọc ACL/router control plane, capture có giới hạn | Xác định có thiếu phản hồi ICMP hay thật sự mất luồng |
| Đường đi khác giữa hai lần thử? | So source/destination/protocol/port/ECMP và thời gian | Tránh kết luận route thay đổi từ probe hash khác nhau |

**Không mặc định chạy cả bộ lệnh cho mọi sự cố.** Hãy xác định giả thuyết cần phân biệt và chọn phép thử tạo ít tải nhất. Trên dịch vụ đang quá tải, probe nhiều hop, nhiều luồng hoặc chạy liên tục có thể làm tăng noise và chiếm tài nguyên; giảm số probe, TTL tối đa và thời gian đo.

## 11. Packet capture: kiểm tra gói probe và phản hồi thật

Khi kết quả công cụ chưa đủ rõ, packet capture ngắn có thể cho biết **gói đi đã rời client chưa và thông báo trả về thuộc loại gì**. Thu capture tại đúng interface, có quyền và giới hạn thời gian/số gói. Địa chỉ IP trong ví dụ là địa chỉ tài liệu.

### 11.1. Capture có giới hạn trên Linux

~~~bash
# Ví dụ: tối đa 15 giây hoặc 150 gói, chỉ giao thức thăm dò quan trọng.
# Cần xác nhận enp3s0 là interface đang dùng và được phép capture.
sudo timeout 15 tcpdump -ni enp3s0 -c 150 -s 160 \
  'icmp or icmp6 or (host 192.0.2.20 and (tcp or udp))'
~~~

**Lưu ý:** filter này vẫn có thể ghi thông tin liên quan phiên TCP/UDP hoặc các gói ICMP khác trên interface, không chỉ một ứng dụng. Nếu cần bảo mật hơn, giới hạn thêm địa chỉ/cổng theo tình huống. Không capture payload hoặc bật debug toàn tuyến không giới hạn trong sự cố. Bảo vệ IP/MAC, hostname và dữ liệu có thể nhận dạng trong pcap theo quy trình tổ chức.

### 11.2. Ghép phản hồi với probe

Ví dụ minh họa:

~~~text
02:00:00.000 A -> B: UDP dst 33434 TTL=1
02:00:00.004 R1 -> A: ICMP Time Exceeded (quote UDP probe)

02:00:00.100 A -> B: UDP dst 33435 TTL=2
02:00:00.107 R2 -> A: ICMP Time Exceeded (quote UDP probe)

02:00:00.200 A -> B: UDP dst 33436 TTL=3
02:00:00.212 B -> A: ICMP Destination Unreachable, Port Unreachable
~~~

ICMP Error thường chứa phần đầu của gói gây lỗi để bên gửi ghép với probe. Khi phân tích cần đối chiếu **IP nguồn/đích, giao thức, port, TTL và timestamp**; NAT hoặc middlebox có thể làm thông tin thay đổi. Đừng ghép phản hồi chỉ vì thời gian gần nhau nếu có nhiều probe đồng thời.

### 11.3. Khi chỉ thấy một nửa luồng

| Capture client | Capture/log ở router hoặc đích | Điều có thể suy luận |
| --- | --- | --- |
| Probe rời A, không thấy reply | Router nhận probe, có gửi ICMP | Nghi đường hồi/ACL/điểm capture; chưa chứng minh router không forward |
| Probe rời A, không thấy reply | Router không nhận probe | Nghi lỗi trước router hoặc sai nguồn/interface; cần đo đoạn gần hơn |
| TCP SYN rời A, SYN-ACK về A | Có phản hồi chấp nhận kết nối tới SYN ở tuyến thử | Chưa chứng minh TLS hoặc HTTP |
| TCP SYN rời A, RST về A | Có bên từ chối kết nối | Xác minh thiết bị phát RST, port/service và policy |
| ICMP traceroute không có reply, TCP traceroute có | Giao thức probe chịu chính sách/flow khác nhau | Không gọi đó là “đường mạng ICMP hỏng” nếu chưa xem ACL/log |
| UDP probe tới đích, không có ICMP Port Unreachable | Đích có thể bỏ qua UDP hoặc ICMP bị lọc | Không kết luận gói UDP không tới |

**Capture một phía có giới hạn.** Nếu cần kết luận nơi mất gói, cố gắng đối chiếu capture hai đầu hoặc thêm firewall/router log, có tính đến đường trả về bất đối xứng và khả năng thiết bị ghi log lấy mẫu.

## 12. Những điểm dễ diễn giải sai

### 12.1. “Ping timeout nên server chết”

Không đúng. Server có thể chặn ICMP Echo nhưng vẫn trả HTTP 200 qua TCP/443. Bằng chứng phù hợp hơn: “Ở thời điểm T, ICMP Echo từ A không có phản hồi; TCP/443 và HTTPS từ cùng A đến B vẫn thành công.”

### 12.2. “Traceroute có một hop 150 ms nên link đó gây lag”

Chưa đủ. RTT của một ICMP Time Exceeded có thể bị control-plane policing, trong khi hop sau RTT thấp và đường dữ liệu không bị chậm tương ứng. Cần xem RTT/loss ở đích theo thời gian, traffic thực, interface errors và log.

### 12.3. “UDP traceroute dừng nhưng TCP traceroute tới đích nên router chặn mọi UDP”

Chưa chứng minh. Có thể do high UDP destination port không được phép, đích không trả Port Unreachable hoặc reply ICMP bị lọc. Cần test **UDP service thực** (nếu có), đúng port, và xem hai đầu; không suy từ traceroute UDP high port sang DNS UDP/53 hay QUIC UDP/443.

### 12.4. “TCP traceroute thành công nghĩa HTTPS ổn”

Không đúng. TCP SYN-ACK mới xác nhận một phần đường TCP. TLS certificate/SNI, HTTP Host, mã status, reverse proxy và backend là các tầng riêng cần kiểm tra.

### 12.5. “Traceroute A khác B nghĩa routing đổi”

Không nhất thiết. Địa chỉ đích được DNS chọn khác, VPN/proxy, ECMP hash theo protocol/port, đối xứng đường trả hoặc thời điểm có tải khác nhau đều làm kết quả khác. Chỉ kết luận thay đổi route sau khi đối chiếu route table, thiết bị và log thích hợp.

### 12.6. “Chặn toàn bộ ICMP cho an toàn không ảnh hưởng ứng dụng”

Không luôn đúng. Một số ICMP/ICMPv6 Error mang thông tin thiết yếu cho **Path MTU Discovery**, ví dụ IPv4 ICMP Fragmentation Needed hoặc IPv6 ICMPv6 Packet Too Big. Chặn tùy tiện có thể gây hiện tượng gói nhỏ đi được nhưng gói lớn hoặc kết nối ứng dụng bị treo. Cần phân biệt ICMP Echo với ICMP error cần thiết, áp dụng policy theo thiết kế thay vì tắt ICMP toàn bộ.

## 13. Bốn tình huống khoanh vùng có hướng dẫn

### Tình huống A — ICMP không trả lời, TCP/443 hoạt động

**Triệu chứng:** người dùng báo không ping được một HTTPS endpoint nên cho rằng server down.

Dữ liệu minh họa:

~~~text
ICMP Echo (3 probes): 100% không có Echo Reply
TCP/443 connection: succeeded
HTTPS GET /health: HTTP 200, total 0.180s
~~~

**Quan sát:** từ điểm đo cụ thể, ICMP Echo không có phản hồi, nhưng kết nối TCP và phản hồi HTTPS thành công. **Kết luận đúng mức:** không thể dùng ping thất bại làm bằng chứng server chết trong thời gian đo. Có thể policy chặn Echo hoặc giới hạn trả lời; nếu cần biết lý do phải đọc firewall/router/server config/log.

**Không được** kết luận mọi endpoint HTTPS đều khỏe hoặc lỗi người dùng ở thời gian khác không tồn tại. Phép đo chỉ đúng với endpoint, thời điểm, IP và path đã thử.

### Tình huống B — UDP traceroute dừng ở hop 6, TCP traceroute tới đích

**Dữ liệu minh họa:**

~~~text
UDP traceroute: nhận Time Exceeded đến hop 6; sau đó toàn dấu *
TCP SYN traceroute đến 192.0.2.20:443: có các hop tiếp theo và tới đích
HTTPS bằng cURL cùng IP/SNI: HTTP 200
~~~

**Diễn giải:** mạng cho phép TCP/443 ở lần thử đó; việc traceroute UDP không hiện đích phù hợp với khác biệt xử lý probe/ICMP. **Chưa kết luận:** một router tại hop 6 làm rơi mọi UDP, hay tuyến UDP và TCP chắc chắn đi cùng một đường.

**Phép thử tiếp nếu ứng dụng dùng UDP:** test **đúng ứng dụng UDP và cổng thật**, xem log firewall/đích; nếu ứng dụng HTTPS dùng TCP, ưu tiên giữ bằng chứng TCP/HTTPS và không đòi sửa UDP traceroute vô cớ.

### Tình huống C — RTT cao bất thường tại một router nhưng đích ổn

~~~text
Hop 1: 1 ms
Hop 2: 4 ms
Hop 3: 140 ms
Hop 4: 8 ms
Hop 5 (đích): 9 ms
TCP/443 to đích: stable
~~~

**Quan sát:** ICMP từ hop 3 phản hồi chậm hơn các hop khác, nhưng đích có RTT thấp hơn. **Giả thuyết:** router ưu tiên thấp hoặc rate-limit Time Exceeded; cần xem thêm sample và log nếu vấn đề ảnh hưởng thật.

**Không được:** trừ 140−4 rồi tuyên bố đoạn hop 2→3 thêm 136 ms vào ứng dụng. Nếu người dùng có độ trễ cao, đo latency/loss đầu cuối theo thời gian cùng TCP/HTTPS và metric thiết bị mạng.

### Tình huống D — Traceroute nhiều dấu sao, HTTP 504

**Triệu chứng:** một API đôi lúc trả 504; traceroute qua mạng ngoài có nhiều hop không phản hồi.

**Quan sát cần ghi:** TCP connect time, TLS time, HTTP status, TTFB/total từ cURL; request ID; log gateway/upstream cùng thời điểm; traceroute loại probe nào và đích IP nào. HTTP 504 là **phản hồi HTTP từ một thành phần gateway/proxy** trong đường thử, không chứng minh traceroute mất hop là nguyên nhân.

**Phép thử hữu ích:** đối chiếu timeout client/gateway/backend, upstream response times và packet capture có giới hạn khi có reset/timeout TCP. Không tăng timeout hoặc thay route chỉ vì dấu `*`.

### Tình huống E — Hai traceroute đi hai nhánh ECMP

Hai phép UDP traceroute tới cùng IP có những hop khác nhau, dù không có sự kiện cấu hình tuyến. Mỗi probe có source/destination port khác nhau theo công cụ.

**Giả thuyết:** ECMP hash khiến probe đi nhánh khác. **Kiểm chứng:** ghi 5-tuple/port từng probe, đối chiếu next-hop/routing và log thiết bị hoặc dùng phép thử duy trì flow identifier nếu công cụ hỗ trợ. Không khẳng định “route flap” chỉ từ hai đầu ra khác nhau.

### Tình huống F — UDP ứng dụng im lặng nhưng TCP probe có RST

Bạn thử UDP tới một port không có dịch vụ, không nhận phản hồi; TCP tới cùng số port nhận RST.

**Diễn giải:** UDP không bắt buộc có handshake và nhiều thiết bị drop im lặng, trong khi TCP dùng cơ chế reset khi bị từ chối. Hai quan sát **không** chứng minh UDP mạng hỏng hoặc TCP dịch vụ hoạt động. Nếu đang kiểm tra DNS UDP/53, dùng DNS query/response thực theo cùng resolver, không thay bằng UDP probe tùy ý.

## 14. Mẫu thu bằng chứng để so sánh công bằng

~~~text
Incident ID / người thu:
Thời điểm UTC và khoảng thời gian lỗi:
Điểm đo: client/VM/container, interface, source IP, VLAN/VPN:
Host đích và IP thực tế sau DNS; IPv4 hay IPv6:
Application protocol: TCP, UDP, ICMP; cổng dịch vụ:
Đường proxy/NAT/load balancer đã biết:
Phép thử 1: ICMP Echo (số gói, loss, RTT, stderr):
Phép thử 2: traceroute UDP (cổng đích, hop, probe/hop, timeout):
Phép thử 3: traceroute ICMP (hop, timeout, kết quả đích):
Phép thử 4: traceroute TCP (cổng đích, SYN-ACK/RST/timeout):
Thử TCP/HTTPS/UDP service thật: command, exit, status, thời gian:
Các hop không trả lời và hop sau vẫn trả lời:
Sự kiện ACL/firewall, ICMP rate limit, ECMP/route policy:
Packet capture client/router/server, thời gian và filter:
Quan sát E1/E2/E3 có nguồn:
Giả thuyết H1/H2; kết quả có thể bác bỏ:
Thay đổi được phép (nếu có), cấu hình trước, rollback:
Kết luận trong phạm vi điểm đo/protocol/port/thời điểm:
~~~

Ví dụ kết luận:

> Lúc 02:10 UTC, ICMP Echo từ client A đến IP B không nhận phản hồi; traceroute UDP cũng thiếu các hop cuối. Tuy nhiên, từ chính client A, TCP/443 tới B bắt tay thành công và HTTPS GET nhận HTTP 200. Kết quả hiện tại không ủng hộ giả thuyết dịch vụ HTTPS bị mất kết nối toàn bộ; cần xem ICMP/UDP policy nếu đây là yêu cầu vận hành riêng, không sửa routing của luồng HTTPS chỉ dựa vào traceroute.

Điểm mạnh của báo cáo là **có thể lần ngược từ kết luận đến phép đo**, không phải có nhiều dòng output.

## 15. Bài tập tự đánh giá có đáp án

### Bài 1 — Hop không phản hồi

Traceroute hiện hop 3 là `* * *` nhưng hop 4, 5 và đích vẫn trả RTT bình thường. Có thể kết luận router hop 3 làm mất traffic không?

**Đáp án:** không. Nó có thể chỉ không gửi hoặc không được phép trả ICMP Time Exceeded. Forwarding qua đoạn đó vẫn có thể hoạt động; cần kết quả dịch vụ thật và log/capture nếu muốn xác định lỗi.

### Bài 2 — Ping thất bại, TCP vẫn kết nối

Từ cùng client và cùng IP đích, ICMP Echo timeout, TCP/443 bắt tay thành công. Câu nào đúng nhất?

**Đáp án:** “ICMP Echo không có phản hồi trong phép thử, nhưng TCP/443 có thể thiết lập kết nối.” Chưa đủ chứng minh vì sao ICMP bị chặn; cũng chưa đảm bảo TLS/HTTP thành công.

### Bài 3 — UDP traceroute và TCP traceroute

UDP traceroute tới high ports dừng ở hop 7, TCP SYN traceroute tới 443 đến đích. Có đủ cơ sở kết luận UDP/53 bị firewall chặn không?

**Đáp án:** không. Cổng UDP của traceroute và DNS/53 khác nhau, chính sách có thể khác. Nếu điều tra DNS, hãy thực hiện truy vấn DNS UDP/53 tới resolver được phép và so gói request/response.

### Bài 4 — ICMP RTT ở hop trung gian

Hop 5 có RTT 100 ms, hop 6 và đích chỉ 15 ms. Có nên nói liên kết hop 4→5 chậm thêm 85 ms?

**Đáp án:** không. RTT đo phản hồi ICMP của hop, không phải độ trễ từng liên kết; control plane/rate limiting và đường trả có thể khác nhau. Xem độ trễ đầu cuối và dữ liệu forward-plane nếu cần.

### Bài 5 — RST ở TCP port 443

TCP SYN nhận RST ngay. Bạn có thể nói server ứng dụng HTTPS đang hoạt động không?

**Đáp án:** không. Có thiết bị từ chối kết nối; chưa chắc RST từ server thật. Kiểm tra IP nguồn, firewall/NAT/load balancer, cổng lắng nghe và log. Nếu cần HTTP, phải xác nhận TCP connect, TLS và HTTP.

### Bài 6 — Mất kết nối chỉ với gói lớn

Gói nhỏ và một số TCP handshake hoạt động, nhưng truyền payload lớn hay bị treo. Việc chặn toàn bộ ICMP có thể liên quan không?

**Đáp án:** có thể. Nếu Path MTU Discovery cần ICMP Fragmentation Needed (IPv4) hoặc ICMPv6 Packet Too Big mà bị lọc, kết nối có thể không xác định đúng MTU. Cần kiểm tra PMTU, MTU, ICMP Error cần thiết và packet capture; không mở toàn bộ ICMP tùy tiện nhưng cũng không chặn tất cả.

### Bài 7 — Đường đi thay đổi giữa hai lần đo

Hai traceroute cùng IP đích hiện các hop khác nhau, nhưng probe khác source port và thời gian. Có thể tuyên bố route table đổi không?

**Đáp án:** chưa. ECMP hash, NAT, policy và đường trả khác nhau có thể tạo kết quả khác. Ghi 5-tuple và đối chiếu log/route table cùng thời điểm trước khi kết luận cấu hình routing thay đổi.

### Bài 8 — DNS, ping và HTTP

`dig` cho IP A, ping hostname thất bại nhưng `curl` theo hostname kết nối tới IP B và trả HTTP 200. Bạn cần làm gì?

**Đáp án:** trước hết ghi **IP đích thực sự** của cả hai phép thử. DNS có thể trả nhiều A/AAAA, hệ thống chọn địa chỉ khác theo IPv4/IPv6 hoặc cân bằng tải; so hai phép đo khác đích không đủ kết luận ICMP và TCP phản ứng khác trên một IP. Sau đó mới thử cùng IP/đường mạng có kiểm soát.

## 16. Danh sách kiểm trước khi kết luận đường đi lỗi

- [ ] Đã ghi điểm đo, thời gian UTC, source/destination IP, IPv4/IPv6, giao diện, VPN/NAT/proxy và dịch vụ đích.
- [ ] Đã tách **ICMP Echo**, **UDP traceroute**, **ICMP traceroute**, **TCP traceroute** và **TCP connection thật**.
- [ ] Đã hiểu traceroute dựa trên TTL/Hop Limit và Time Exceeded, không mặc định router luôn phản hồi.
- [ ] Đã ghi giao thức, destination port, timeout, số probe/hop, TTL tối đa và phiên bản công cụ.
- [ ] Đã xem ý nghĩa RST/SYN-ACK, ICMP Port Unreachable, Time Exceeded và việc không nhận phản hồi.
- [ ] Không kết luận lỗi từ một hop `* * *` hoặc RTT cao ở hop trung gian khi hop sau/đích vẫn trả lời.
- [ ] Đã cân nhắc ACL, ICMP rate limit, ECMP/hash, NAT, proxy, tunneling và đường trả bất đối xứng.
- [ ] Đã xác nhận IP ứng dụng thực dùng, không nhầm kết quả DNS/IPv4/IPv6 khác địa chỉ.
- [ ] Đã chọn phép đo ít tác động, giới hạn số gói/hop, không chạy dò tuyến liên tục hoặc quét port hàng loạt.
- [ ] Nếu cần capture/log, đã ghép probe và response ở đúng interface, bảo vệ dữ liệu nhạy cảm.
- [ ] Đã kiểm tra **giao thức/cổng ứng dụng thật** và tiếp tục tới TLS/HTTP khi TCP thành công.
- [ ] Kết luận nêu rõ phạm vi bằng chứng, giả thuyết cạnh tranh và phép thử tiếp theo, không sửa route/firewall theo phỏng đoán.

**Kết luận bài học:** ICMP, UDP và TCP thăm dò các điều kiện khác nhau trên đường truyền. Traceroute sử dụng TTL/Hop Limit để nhận phản hồi từ các hop, nhưng việc một router không gửi ICMP chưa chứng minh luồng ứng dụng không được forward. So sánh các kiểu probe với **cùng endpoint và ngữ cảnh**, đọc packet/log khi cần, rồi xác minh TCP/TLS/HTTP hoặc dịch vụ UDP thật sẽ giúp tìm đúng vị trí và bản chất sự cố mà không cần đoán hay sửa cấu hình vội vàng.

