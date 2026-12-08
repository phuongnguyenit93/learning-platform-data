# Dùng ICMP để kiểm tra khả năng tiếp cận và đo RTT

Một người dùng báo “API rất chậm”. Trên máy ứng dụng, lệnh `ping` tới địa chỉ đích trả lời trong 8 ms, nhưng một số yêu cầu HTTPS mất hơn 5 giây. Người khác lại thấy `ping` hoàn toàn timeout trong khi truy cập web vẫn thành công. Hai kết quả này **không mâu thuẫn**: ICMP cung cấp một góc nhìn về khả năng trao đổi gói và độ trễ khứ hồi; ứng dụng thực còn phụ thuộc DNS, IP, định tuyến, TCP, TLS, HTTP, proxy và dịch vụ phía sau.

Bài thuộc chương **ICMP và đường đi** của `NETWORK_TROUBLESHOOTING`. Mục tiêu là dùng **ICMP Echo Request/Echo Reply**, các thông điệp lỗi ICMP và phép đo **Round-Trip Time (RTT)** để thu thập bằng chứng, đánh giá mất gói/dao động độ trễ, khoanh vùng chặng có vấn đề và biết khi nào phải chuyển sang bắt gói, route, TCP hoặc log ứng dụng. Không đổi firewall hay định tuyến theo phỏng đoán chỉ vì một lần ping thất bại.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích ICMP Echo, RTT, số thứ tự gói, TTL/Hop Limit, mất gói và ý nghĩa của các thông báo unreachable/time exceeded.
- Dùng `ping` trên Linux và Windows để đo đích theo IP hoặc hostname, chọn đúng IPv4/IPv6 và giới hạn số lần gửi.
- Tính tỷ lệ mất gói, min/avg/max và nhận diện độ trễ tăng đột biến; hiểu khác biệt giữa RTT đo được và độ trễ một chiều.
- Phân biệt “không có Echo Reply” với “host down”, ICMP bị lọc/rate-limit với lỗi TCP/TLS/HTTP.
- Kết hợp phép đo từ nhiều điểm, route và capture để xác định ranh giới gói tin không còn được quan sát.
- Lập báo cáo sự cố có nguồn/đích, thời điểm, số mẫu, giao thức, các chỉ số và mức chắc chắn của kết luận.

## 2. ICMP là gì và liên quan thế nào tới ping?

**Internet Control Message Protocol (ICMP)** truyền các thông báo điều khiển/chẩn đoán trong mạng IP. Nó không phải TCP hoặc UDP và không mang cổng dịch vụ như `443`. Công cụ `ping` thường gửi **ICMP Echo Request**, mong nhận **ICMP Echo Reply** từ đích. ICMP còn có thông báo **Destination Unreachable**, **Time Exceeded** và các thông báo hỗ trợ khám phá đường đi.

| Tình huống | ICMPv4 | ICMPv6 | Cách hiểu |
| --- | --- | --- | --- |
| Ping hỏi và nhận phản hồi | Echo Request **type 8**, Echo Reply **type 0** | Echo Request **type 128**, Echo Reply **type 129** | Phản hồi liên hệ tới gói hỏi bằng identifier/sequence và dữ liệu phù hợp |
| Đích/chặng không tới được | Destination Unreachable **type 3** | Destination Unreachable **type 1** | Nội dung `code` và địa chỉ thiết bị gửi lỗi quyết định nguyên nhân cụ thể |
| TTL/Hop Limit hết | Time Exceeded **type 11** | Time Exceeded **type 3** | Có thể đến từ router trung gian khi giới hạn hop giảm về 0 |
| Gói quá lớn so với đường đi | IPv4 Destination Unreachable, `fragmentation needed` (type 3/code 4) | Packet Too Big **type 2** | Thông tin cần thiết cho Path MTU Discovery nếu được truyền đúng |

Trong IPv6, **ICMPv6** còn tham gia những cơ chế cốt lõi như Neighbor Discovery (Router Solicitation/Advertisement, Neighbor Solicitation/Advertisement). Vì thế “chặn toàn bộ ICMPv6 để bảo mật” có thể làm hỏng chức năng mạng quan trọng. Chính sách bảo mật nên dựa trên **loại thông báo, nguồn và ngữ cảnh**, không phải tắt sạch ICMP.

### Một chuyến đi của Echo Request

~~~mermaid
sequenceDiagram
    participant C as Máy nguồn 10.30.1.25
    participant R as Gateway / Router
    participant S as Máy đích 10.60.2.15
    C->>R: ICMP Echo Request (id, seq, payload)
    R->>S: Chuyển IP packet theo route
    S-->>R: ICMP Echo Reply (id, seq, payload)
    R-->>C: Echo Reply theo đường về
    Note over C: RTT đo từ lúc gửi Request đến khi nhận Reply
~~~

Nếu không nhận được Echo Reply, có nhiều khả năng: Request không rời máy nguồn; mất ở link/router; firewall chặn Request; máy đích không trả lời; Reply bị chặn trên đường về; gói bị rate-limit; hoặc chính công cụ đo/cơ chế xử lý cục bộ gặp vấn đề. Vì **cần cả hai chiều**, chỉ từ một timeout không thể biết mất gói ở chiều đi hay chiều về.

## 3. Phân biệt ba câu hỏi: đến được, nhanh không, ứng dụng dùng được không?

| Câu hỏi | Phép đo tiêu biểu | Kết luận tối đa khi thành công | Chưa chứng minh |
| --- | --- | --- | --- |
| Máy đích có trả lời ICMP Echo? | `ping -c 5 10.60.2.15` | Gói Echo trao đổi khứ hồi thành công ở thời điểm đo | TCP/443, TLS, HTTP, DNS hostname hoặc mọi gói ứng dụng |
| Router chọn tuyến nào? | `ip route get 10.60.2.15` hoặc chẩn đoán tuyến Windows | Máy nguồn dự kiến dùng IP nguồn, interface và next hop nào | Tuyến đi/về thật sự thông và đích trả lời |
| Kết nối TCP có mở được? | `Test-NetConnection -Port 443` hoặc client TCP phù hợp | TCP handshake tới IP/cổng được thử thành công | Chứng chỉ TLS, request HTTP, backend |
| HTTPS có xử lý yêu cầu không? | `curl -v https://hostname/health` | Quan sát DNS/TCP/TLS/HTTP của chính phép thử | Ứng dụng khác có cùng network namespace, proxy, chứng thực và đường đi |

**Ping thành công** là dấu hiệu hữu ích rằng máy đích (hoặc thiết bị trả lời thay mặt đích) đã phản hồi Echo, nhưng **không đồng nghĩa “dịch vụ tốt”**. **Ping thất bại** là “không quan sát được Echo Reply” trong điều kiện thử, **không đồng nghĩa host hoặc API đã hỏng**.

Ví dụ: một firewall cho phép TCP/443 nhưng chặn ICMP Echo; HTTPS có thể hoạt động dù ping toàn bộ timeout. Ở chiều ngược lại, ICMP trả lời 2 ms nhưng tiến trình API không listen port 443 thì TCP sẽ bị từ chối hoặc timeout.

## 4. Thiết kế một phép thử có ý nghĩa

Trước khi chạy lệnh, thu thập **bối cảnh của phiên bị lỗi**:

1. **Nguồn thật:** hostname/máy, container hoặc VM, network namespace, interface, IP nguồn; VPN/proxy có bật không?
2. **Đích thật:** URL/hostname, IP cụ thể, IPv4 hay IPv6, dịch vụ dùng port/giao thức gì; DNS có nhiều A/AAAA không?
3. **Phạm vi:** một người dùng hay tất cả; chỉ một site/VLAN hay nhiều nơi; chỉ một IP backend hoặc mọi IP trong pool?
4. **Thời gian:** timestamp có timezone, kéo dài bao lâu, lỗi diễn ra liên tục hay theo đợt; đồng hồ các thiết bị có đồng bộ?
5. **Mục tiêu phép đo:** đang cần chứng minh loopback, cùng subnet, gateway, đích nhiều hop, hay đang muốn đo một API?

Đo từ laptop quản trị khác có thể sử dụng DNS, source IP, route/VPN hoặc firewall khác máy ứng dụng. Nếu tiến trình chạy trong container, `127.0.0.1` và route trong container thường khác host. Đặt phép thử **tại nguồn thật** trước khi mở rộng sang router và server.

### Chọn IP hay hostname?

| Đích nhập cho ping | Điều được bao gồm trong phép thử | Rủi ro suy luận |
| --- | --- | --- |
| IP literal như `10.60.2.15` | Không cần tra DNS cho tên đích | Không chứng minh hostname ứng dụng phân giải đúng |
| Hostname như `api.example.test` | Có bước phân giải tên trước Echo | DNS có thể chọn IP khác mỗi lần; tên có A/AAAA |
| `127.0.0.1` hoặc `::1` | Loopback **trong cùng network namespace** | Không đi qua NIC, gateway hoặc Internet |
| `fe80::...` IPv6 link-local | Chỉ có ý nghĩa trên link/interface được chỉ định | Không thể định tuyến bình thường qua router tới link khác |

Với tên miền có nhiều địa chỉ, ghi **IP mà ping thực sự dùng** và so với IP của kết nối ứng dụng. Trên Linux có thể quan sát `getent ahosts` (nếu ứng dụng dùng resolver hệ thống); trên Windows dùng `Resolve-DnsName`. Khi cần so sánh IPv4/IPv6, ép từng họ địa chỉ thay vì gộp hai phép thử.

## 5. Thực hành ping trên Linux

Các lệnh sau **không thay cấu hình mạng**; chỉ tạo số lượng nhỏ ICMP Echo. Địa chỉ `10.60.2.15` giả định thuộc mạng lab hoặc dịch vụ bạn được phép đo.

~~~bash
# Năm Echo Request tới IP nội bộ (cùng/khác subnet tùy topology)
ping -c 5 10.60.2.15

# Hai mươi gói, cách nhau một giây; đợi tối đa 2 giây cho từng Reply
ping -c 20 -i 1 -W 2 10.60.2.15

# Ép IPv4 hoặc IPv6 khi dùng hostname có nhiều bản ghi
ping -4 -c 5 api.example.test
ping -6 -c 5 api.example.test

# Kiểm tra loopback mà không đi ra network card
ping -c 3 127.0.0.1
ping -6 -c 3 ::1
~~~

| Tham số Linux (iputils thường gặp) | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `-c 20` | Gửi số lượng Request xác định, rồi kết thúc | Không để `ping` chạy vô thời hạn trên production |
| `-i 1` | Khoảng cách giữa các lần gửi khoảng 1 giây | Không đặt quá nhỏ khi không cần; rate limit có thể làm sai kết quả |
| `-W 2` | Thời gian đợi Reply theo cơ chế của phiên bản ping, tính bằng giây | Không nhầm với Windows `-w` tính bằng mili giây |
| `-4` / `-6` | Chọn IPv4 hoặc IPv6 | Cần địa chỉ/route phù hợp và DNS có bản ghi tương ứng |
| `-I eth0` | Chỉ định interface hoặc địa chỉ nguồn theo cách bản `ping` hỗ trợ | Xác nhận interface/IP thực, quyền và policy routing; kiểm tra source thật khi cần |
| `-s 56` | Kích thước **payload ICMP** mặc định thường 56 byte | Chưa tính header ICMP và IP; liên quan khi thử MTU |

Một kết quả **minh họa** của Linux:

~~~text
$ ping -c 5 10.60.2.15
PING 10.60.2.15 (10.60.2.15) 56(84) bytes of data.
64 bytes from 10.60.2.15: icmp_seq=1 ttl=61 time=11.2 ms
64 bytes from 10.60.2.15: icmp_seq=2 ttl=61 time=12.0 ms
64 bytes from 10.60.2.15: icmp_seq=3 ttl=61 time=13.1 ms
64 bytes from 10.60.2.15: icmp_seq=5 ttl=61 time=80.3 ms

--- 10.60.2.15 ping statistics ---
5 packets transmitted, 4 received, 20% packet loss
~~~

Trong ví dụ, không có Echo Reply ứng với `icmp_seq=4`. Giá trị `time=80.3 ms` ở gói thứ năm lớn hơn các gói còn lại; cần xem đây là outlier hay xu hướng lặp lại. `ttl=61` là giá trị TTL **còn lại trên Echo Reply khi đến nguồn**, không phải trực tiếp “đã đi 61 hop”. Để ước lượng số hop bằng TTL phải biết TTL khởi tạo của hệ thống đích, vốn không luôn xác định chắc chắn.

**Đừng giả định “mỗi dòng output = mỗi gói ứng dụng”.** Ping là Echo ICMP với kích thước payload, chu kỳ và xử lý riêng; nó có thể được ưu tiên/thấp ưu tiên khác TCP/HTTPS trong mạng.

### Kiểm tra source/interface và tuyến trước khi phân tích timeout

~~~bash
# Liệt kê interface/IP, route và gateway hiện tại
ip -br address
ip -4 route show
ip -6 route show

# Hỏi kernel chọn IP nguồn và next hop nào cho IP đích
ip route get 10.60.2.15

# Nếu cần quan sát ARP (IPv4) hoặc ND (IPv6) của gateway/link
ip neigh show
~~~

Nếu `ip route get` báo tuyến qua `10.30.1.1 dev eth0 src 10.30.1.25`, đó mới là **quyết định route trên máy nguồn**, không chứng minh đường qua mọi router và đường về đang hoạt động. Nếu dùng VPN/VRF/policy routing, phải hỏi route tại đúng ngữ cảnh, không chỉ đọc default route trong namespace khác.

## 6. Thực hành trên Windows

Windows dùng tham số khác Linux; `-n` là số lần gửi và `-w` là thời gian chờ bằng **mili giây**:

~~~powershell
# Gửi 10 Echo Request; timeout tối đa 2.000 ms mỗi lần
ping -n 10 -w 2000 10.60.2.15

# Ép họ địa chỉ khi hostname có bản ghi A và AAAA
ping -4 api.example.test
ping -6 api.example.test

# Xem IP, gateway, DNS và route hiện tại
ipconfig /all
route print

# Xem DNS trả địa chỉ nào
Resolve-DnsName api.example.test -Type A
Resolve-DnsName api.example.test -Type AAAA
~~~

Một đầu ra Windows minh họa:

~~~text
PS> ping -n 4 -w 2000 10.60.2.15
Reply from 10.60.2.15: bytes=32 time=13ms TTL=61
Reply from 10.60.2.15: bytes=32 time=15ms TTL=61
Request timed out.
Reply from 10.60.2.15: bytes=32 time=14ms TTL=61

Packets: Sent = 4, Received = 3, Lost = 1 (25% loss)
Approximate round trip times in milli-seconds:
    Minimum = 13ms, Maximum = 15ms, Average = 14ms
~~~

Lưu ý Windows thông thường hiển thị `bytes=32` (payload Echo mặc định 32 byte), khác `56` của Linux. Phép thử với hai hệ điều hành có thể khác kích thước, timeout và xử lý ICMP; phải chuẩn hóa trước khi so.

**Các thông báo cần đọc đúng:**

- `Reply from <IP>`: đã nhận phản hồi; kiểm tra **IP nguồn phản hồi** có đúng đích đang đo không.
- `Request timed out`: không nhận được Echo Reply trong khoảng chờ; **không đủ kết luận server tắt**.
- `Destination host unreachable` hoặc `Destination net unreachable`: một thiết bị hoặc chính máy nguồn báo không thể chuyển tiếp tới đích; cần xem **địa chỉ của thiết bị phát thông báo** và tuyến hiện tại.
- `General failure`: có thể xuất phát từ ngăn xếp mạng hoặc chính sách cục bộ; kiểm tra interface, route, VPN, firewall và công cụ trong bối cảnh thực tế.

Nếu cần nhìn thông tin tuyến trên Windows:

~~~powershell
# Chẩn đoán định tuyến riêng
Test-NetConnection -ComputerName 10.60.2.15 -DiagnoseRouting -InformationLevel Detailed

# Phép thử kết nối TCP/443 riêng, không kết hợp -Port với -DiagnoseRouting
Test-NetConnection -ComputerName 10.60.2.15 -Port 443 -InformationLevel Detailed
~~~

Trong kết quả TCP, `TcpTestSucceeded=True` có thể xảy ra cùng lúc với `PingSucceeded=False` vì TCP và ICMP được xử lý bằng rule khác nhau. Chẩn đoán route thành công cũng không chứng minh TCP thành công.

## 7. RTT thực sự đo những gì?

**Round-Trip Time (RTT)** là thời gian từ lúc phía gửi bắt đầu gửi Echo Request cho đến khi phía đó nhận Echo Reply tương ứng:

\[
\mathrm{RTT} = t_{\mathrm{receive\ reply}} - t_{\mathrm{send\ request}}
\]

RTT đo được có thể bao gồm:

- Thời gian xếp hàng và truyền gói ở **chiều đi**.
- Thời gian xử lý/đợi trả lời ICMP ở thiết bị đích.
- Thời gian xếp hàng và truyền ở **chiều về**.
- Độ trễ lập lịch, timestamp và xử lý ngăn xếp mạng tại máy nguồn.

Vì hai chiều có thể khác đường hoặc tải, **RTT 20 ms không cho phép kết luận mỗi chiều chính xác 10 ms**. Muốn đo one-way delay cần phương pháp và đồng bộ đồng hồ phù hợp ở hai đầu. ICMP Echo đo RTT theo loại traffic nó tạo, không tự động dự báo độ trễ HTTP request.

### 7.1. Mất gói: đếm đúng số Request và Reply

Công thức:

\[
\mathrm{Loss\ Rate} =
\frac{N_{\mathrm{sent}}-N_{\mathrm{received}}}{N_{\mathrm{sent}}}
\times 100\%.
\]

Ví dụ gửi 100 Echo Request và nhận 94 Echo Reply hợp lệ:

\[
\frac{100-94}{100}\times100\%=6\%.
\]

**Phải ghi kích thước mẫu.** Một gói mất trong 4 lần thử là 25%, nhưng chưa chắc phản ánh tỷ lệ mất gói dài hạn. Một phép thử 0% loss trên 5 gói cũng không chứng minh mạng không có lỗi chập chờn; cần lấy mẫu qua các thời điểm xảy ra sự cố và so nguồn/đích.

Nếu có nhiều Reply trễ, lặp (duplicate) hoặc thông báo lỗi ICMP, một số triển khai `ping` có cách đếm/hiển thị riêng. Khi kết quả lạ, đối chiếu output đầy đủ và packet capture thay vì chỉ lấy dòng phần trăm.

### 7.2. Min, avg, max và outlier

Giả sử nhận 5 RTT (ms): `11, 12, 13, 14, 80`.

| Chỉ số | Giá trị | Cách đọc |
| --- | ---: | --- |
| Min | 11 ms | Mẫu thấp nhất được quan sát |
| Avg | (11 + 12 + 13 + 14 + 80)/5 = **26 ms** | Bị kéo lên đáng kể bởi một mẫu 80 ms |
| Median (trung vị) | 13 ms | Mức điển hình của năm mẫu này |
| Max | 80 ms | Độ trễ đỉnh trong cửa sổ đo |
| Range | 80 − 11 = **69 ms** | Chênh lệch giữa min và max |

Độ trễ có thể tăng vì nghẽn đường truyền, queueing, xử lý ICMP ở đích/router bị thấp ưu tiên, scheduling trên VM, Wi-Fi retransmission, thay đường, hoặc nguyên nhân khác. **Một spike không tự chứng minh congestion**. Hãy so nhiều đích và các phép đo TCP/ứng dụng cùng thời điểm.

Trên Linux, một số bản `ping` hiển thị `rtt min/avg/max/mdev`. `mdev` thể hiện mức phân tán RTT theo cách triển khai của công cụ, **không phải** đo trực tiếp jitter theo tiêu chuẩn RTP hay one-way delay. Khi phân tích tail latency, có thể tính thêm percentile như p95/p99 nếu **số mẫu đủ lớn** và dùng cùng định nghĩa percentile; với 5 mẫu, p99 không mang nhiều giá trị thống kê.

### 7.3. Đọc liên tục để thấy hình dạng sự cố

Để phân biệt nền ổn định với mất gói theo đợt, thu một khoảng đủ dài nhưng **giữ lưu lượng vừa phải**:

~~~bash
# 60 gói, mỗi giây 1 gói; chỉ thực hiện với hệ thống được phép đo
ping -c 60 -i 1 -W 2 10.60.2.15
~~~

Đối chiếu hai câu hỏi:

1. **Mất gói xảy ra thành cụm hay rải đều?** Cụm 5 gói timeout liên tiếp có thể tương quan với flap link/route hoặc ngắt Wi-Fi; nhưng cần log và capture xác nhận.
2. **RTT tăng dần trước khi timeout hay tăng đột biến không có mẫu mất?** Đôi khi phù hợp giả thuyết queueing, nhưng ưu tiên xử lý ICMP và CPU phía đích cũng có thể tạo hình dạng tương tự.

Tránh `flood ping` hoặc chạy nhiều tiến trình đo tần suất cao trên production khi không có phê duyệt; chúng tạo thêm tải và có thể làm méo chính kết quả cần đo.

## 8. Kiểm tra theo từng chặng: từ máy nguồn đến đích

Nếu một IP không trả lời Echo, cách hữu ích là thử **một vài điểm đã biết trong topology** thay vì đo ngẫu nhiên nhiều địa chỉ:

~~~mermaid
flowchart LR
    A["Máy nguồn 10.30.1.25"] --> B["Gateway 10.30.1.1"]
    B --> C["Router/VPN nội bộ"]
    C --> D["Đích 10.60.2.15"]
    D --> E["TCP 443 → TLS → HTTP"]
~~~

Trên máy nguồn Linux:

~~~bash
# 1. Xác nhận ngăn xếp mạng cục bộ
ping -c 3 127.0.0.1

# 2. Xác nhận có IP/route/interface dự kiến
ip -br address
ip route get 10.60.2.15

# 3. Kiểm tra gateway thuộc đúng mạng của máy (giả định)
ping -c 5 10.30.1.1

# 4. Kiểm tra đích nội bộ (có thể nhiều hop)
ping -c 10 10.60.2.15
~~~

| Kết quả | Điều có thể nói | Chưa được suy ra |
| --- | --- | --- |
| Loopback fail | Cần kiểm tra stack/namespace/công cụ cục bộ | Không thể ngay lập tức quy cho switch vật lý |
| Loopback OK, không có IP/route phù hợp | Cấu hình L3 phía nguồn có dấu hiệu thiếu | Chưa kết luận gateway/switch hỏng |
| Gateway không trả lời Echo | ICMP tới gateway không thành công; xem ARP/ND, link, VLAN, ACL | Gateway chắc chắn down — nó có thể chặn ICMP |
| Gateway trả lời, đích không trả lời | ICMP tới gateway hoạt động; đích/hop sau hoặc chính sách có thể khác | Đường tới dịch vụ chắc chắn mất — cần TCP, route, capture |
| Đích trả lời với RTT ổn | Echo hai chiều hoạt động trong cửa sổ đo | TCP/443/TLS/HTTP khỏe |

Đặc biệt, thử gateway chỉ chứng minh khả năng giao tiếp với **địa chỉ IP gateway** qua ICMP. Nó không chứng minh router có route tới dịch vụ hoặc firewall cho phép lưu lượng đi qua.

### 8.1. Khi cần biết gói đi qua những router nào

`traceroute`/`tracert` sử dụng cơ chế giảm **TTL (IPv4)** hoặc **Hop Limit (IPv6)** để router có thể trả về **ICMP Time Exceeded** khi giới hạn hop hết. Công cụ và chế độ có thể gửi UDP, ICMP Echo hoặc TCP probe; vì vậy đường hiển thị phụ thuộc loại probe và filter.

~~~bash
# Linux: traceroute với ICMP Echo nếu công cụ traceroute đã được cài
traceroute -I 10.60.2.15

# Quan sát riêng route được kernel chọn
ip route get 10.60.2.15
~~~

~~~powershell
# Windows: tracert dùng Echo kiểu ICMP và hiển thị hop
tracert -d 10.60.2.15
~~~

**Đọc đúng dấu `*` trong traceroute:** một router không trả lời TTL Exceeded có thể **vẫn chuyển tiếp gói ứng dụng bình thường**. ICMP control-plane có thể bị rate-limit, filtering hoặc được xử lý ưu tiên thấp hơn data-plane. Nếu hop 4 hiện `* * *` nhưng hop 5 và đích vẫn trả lời, không được kết luận hop 4 là nơi mất gói. Các đường ECMP cũng có thể làm mỗi probe dùng nhánh khác nhau.

Đối chiếu traceroute với IP nguồn, address family và đường route/FIB thật, không chỉ dựa trên danh sách hostname của hop. Khi phân tích latency từng hop, RTT hiển thị ở hop n là **RTT giữa nguồn và router đó**, không phải độ trễ riêng của đoạn hop (n−1 → n).

### 8.2. ICMP lỗi có thể cung cấp bằng chứng hơn cả Echo timeout

| Thông báo | Điều cần hỏi tiếp |
| --- | --- |
| `Destination host/network unreachable` | Ai phát thông báo — kernel nguồn, gateway hay router trung gian? Có route, next hop và ARP/ND không? |
| `Administratively prohibited` (nếu được trả về) | Policy/ACL nào phát ICMP? Rule có áp dụng cho đúng IP/port/protocol không? |
| `Time exceeded` | TTL/Hop Limit đã cạn ở đâu? Có vòng lặp định tuyến, TTL đặt quá thấp, hay chỉ là một probe traceroute? |
| `Fragmentation needed` / IPv6 `Packet Too Big` | MTU của chặng nào quá nhỏ? Thông báo có tới nguồn hay bị lọc gây PMTU black hole? |

Một thông báo lỗi ICMP do thiết bị trung gian gửi cần được gắn với **packet gốc** trong phần trích dẫn payload của thông báo, đặc biệt trong mạng có NAT hoặc nhiều luồng đồng thời. Không phải mọi lỗi đều được báo ICMP; im lặng cũng không đồng nghĩa không có vấn đề.

## 9. Dùng ICMP để hỗ trợ chẩn đoán MTU

Một trường hợp hay gặp: ping với payload nhỏ thành công, nhưng kết nối HTTPS hoặc luồng gửi dữ liệu lớn bị treo khi qua VPN/tunnel. Một trong các giả thuyết là **Path MTU Discovery (PMTUD)** gặp vấn đề: gói quá lớn không đi được và ICMP báo MTU cần thiết bị chặn.

Giả sử **Ethernet IPv4 MTU 1500 byte**, không có IPv4 options và gói Echo thông thường:

- IPv4 header: khoảng **20 byte**.
- ICMP Echo header: **8 byte**.
- Payload ICMP tối đa để tổng IP packet là 1500: **1500 − 20 − 8 = 1472 byte**.

Trên Linux hỗ trợ `ping -M do`:

~~~bash
# Chỉ dùng trên hệ thống của bạn; không chạy phép thử tải lớn vào đích lạ
# -M do yêu cầu không phân mảnh IPv4 tại nguồn
ping -4 -c 3 -M do -s 1472 10.60.2.15

# So với payload nhỏ hơn
ping -4 -c 3 -M do -s 1200 10.60.2.15
~~~

Nếu payload nhỏ hoạt động còn payload lớn thất bại, **chưa đủ chứng minh MTU là nguyên nhân**: firewall có thể lọc ICMP theo kích thước, đích có giới hạn xử lý, hoặc đường đi bất đối xứng. Đọc kết quả như `message too long`, `Frag needed and DF set` hoặc capture ICMP `fragmentation needed` và so với lưu lượng TCP thực.

IPv6 không được router trung gian phân mảnh giống IPv4. Router có thể gửi **ICMPv6 Packet Too Big** khi gói lớn hơn MTU đường đi; chặn loại ICMPv6 này có thể gây black hole với ứng dụng cần payload lớn. Chỉ thử kích thước có kiểm soát, xác nhận header/tunnel overhead và hiểu rằng khả năng nhận Echo payload lớn **không đồng nghĩa** mọi ứng dụng sẽ xử lý payload lớn giống vậy.

**Đừng đổi MTU hoặc tắt firewall trước khi có bằng chứng** về đường, interface, ICMP PTB/fragmentation needed và triệu chứng ở TCP/HTTPS.

## 10. Bắt gói ICMP để xác nhận request và reply đã đi đâu

Khi kết quả ping không đủ giải thích, quan sát cùng một probe tại **nguồn và điểm trung gian/đích** bằng capture được phép:

~~~bash
# Bắt cả ICMPv4 lẫn ICMPv6 trên interface có traffic
sudo tcpdump -nni eth0 'icmp or icmp6'

# Nếu muốn lọc chỉ Echo/ICMP liên quan IP đích IPv4 giả định
sudo tcpdump -nni eth0 'icmp and host 10.60.2.15'
~~~

Để xác định đúng gói, đối chiếu **source/destination IP, ICMP type, identifier, sequence, payload/timestamp**. Nếu quan sát được:

| Nguồn | Interface sau router | Đích | Kết luận tạm thời |
| --- | --- | --- | --- |
| Có Echo Request rời máy | Không thấy Request | Không thấy ở ranh giới đang quan sát | Cần kiểm tra route, link, ACL, capture đúng interface/VRF và thiết bị giữa hai điểm |
| Có Request | Có Request | Có Request, **không có Reply** | Đích đã nhận request tại điểm capture; kiểm tra ICMP policy/CPU/stack của đích |
| Có Request | Có Request và Reply chiều về | Đích có Reply | Nếu nguồn không thấy Reply, kiểm tra chặng trả về, NAT/firewall và capture ingress |
| Có Request và Reply tại nguồn | Có thể không cần bắt thêm | Đích đã phản hồi | ICMP trao đổi thành công; nếu ứng dụng lỗi, chuyển sang TCP/TLS/HTTP |

Độ chính xác phụ thuộc điểm bắt gói: bắt trên host NIC trước/sau NAT, tại bridge, veth/container hoặc gateway có thể nhìn thấy IP khác nhau; kernel/hardware offload và sampling cũng có thể thay đổi quan sát. **Không thấy gói tại một interface** có thể vì bắt **sai interface/namespace hoặc filter**, nên cần đối chiếu route, log và counter trước khi kết luận nơi mất.

Ghi capture trong thời gian ngắn và lọc theo địa chỉ đích/nguồn đủ cụ thể. Không lưu payload nhạy cảm không cần thiết; thực hiện theo quyền và chính sách của hệ thống.

## 11. Các tình huống suy luận thường gặp

### Tình huống A: Ping timeout nhưng HTTPS thành công

**Triệu chứng:** `ping -c 10 10.60.2.15` không có phản hồi; `curl -v https://api.internal.example.test/health` trả `200`.

**Diễn giải có căn cứ:** Có thể đích/firewall giới hạn hoặc chặn Echo ICMP, trong khi TCP/443 được phép và ứng dụng đang phục vụ. Nếu curl thực sự kết nối tới **cùng IP `10.60.2.15`**, cùng thời điểm và không qua proxy khác, phép thử HTTPS là bằng chứng mạnh hơn về khả năng sử dụng dịch vụ. Nếu hostname dẫn đến IP khác, không được so trực tiếp hai phép đo.

**Bước tiếp:** so IP thật mà curl dùng, proxy/VPN, log firewall và request ID; chỉ điều tra ICMP nếu chính khả năng trả lời Echo là yêu cầu vận hành.

### Tình huống B: Ping gateway ổn, ping server nhiều hop mất 30%

**Triệu chứng:** gateway `10.30.1.1` trả 1–2 ms, đích `10.60.2.15` mất 30% Echo Reply trong 100 mẫu.

**Diễn giải có căn cứ:** Lỗi ICMP quan sát được ở hành trình nhiều hop hoặc ở cách đích phản hồi, **không nằm ở phép thử Echo tới gateway**. Nhưng chưa biết có mất gói ứng dụng hay không. Có thể là ICMP rate-limit, đường truyền sâu hơn, đích quá tải hoặc route về.

**Bước tiếp:** kiểm tra route/VRF tại điểm phân nhánh, thử TCP dịch vụ cùng thời điểm, lấy capture ở hai phía vùng nghi ngờ và đối chiếu log link/firewall/server. Không quy lỗi cho một hop traceroute chỉ vì nó không phản hồi.

### Tình huống C: RTT tăng cao chỉ lúc sao lưu dữ liệu

**Triệu chứng:** thông thường RTT 5–8 ms, trong khung backup có gói 200–400 ms và request HTTP đôi lúc timeout.

**Giả thuyết:** queueing/congestion, thiết bị xử lý ICMP ưu tiên thấp hoặc tải CPU/storage của endpoint. **Phép thử phân biệt:** đối chiếu throughput, queue/drop counters, retransmission TCP, RTT đến gateway và đích, log CPU của host và request duration. Nếu RTT đến gateway ổn nhưng endpoint RTT tăng, vùng nghi ngờ nằm sau gateway hoặc ở chính đích; vẫn cần chứng cứ để chọn nguyên nhân.

### Tình huống D: IPv4 ping được, IPv6 ping không được

**Triệu chứng:** cùng hostname, `ping -4` thành công nhưng `ping -6` thất bại.

**Giả thuyết:** A và AAAA dẫn đến hệ thống khác, chưa có route IPv6, IPv6 firewall policy khác, đích không trả lời ICMPv6 hoặc đường IPv6 lỗi. **Bước tiếp:** ghi IP của cả hai phép thử; kiểm tra `ip -6 addr`, `ip -6 route`/route Windows, ICMPv6 Neighbor Discovery, và dùng client HTTPS buộc `-4`/`-6` nếu đích hỗ trợ. Không kết luận “Internet lỗi toàn bộ” từ một họ địa chỉ.

### Tình huống E: Ping nhỏ tốt, TCP tải lớn treo qua VPN

**Triệu chứng:** Echo 56 byte ổn, TLS handshake thành công nhưng upload/download lớn đứng.

**Giả thuyết:** MTU/tunnel overhead/PMTUD black hole có thể liên quan; cũng có thể là congestion, proxy hoặc application timeout. **Bước tiếp:** thử ICMP payload có kiểm soát, tìm ICMP fragmentation-needed/Packet Too Big, quan sát TCP retransmission và MSS, đối chiếu cấu hình/tunnel MTU. Không tăng/giảm MTU production theo phép ping đơn lẻ.

## 12. Quy trình chẩn đoán nhanh và bảng ghi bằng chứng

~~~mermaid
flowchart TD
    A["Ứng dụng báo chậm / không kết nối"] --> B["Ghi nguồn, hostname, IP, port, IPv4/IPv6, thời điểm"]
    B --> C["Xem interface/IP, DNS, route và gateway"]
    C --> D["Ping số mẫu đủ, giới hạn tốc độ; lưu loss và RTT"]
    D --> E{"Có Echo Reply?"}
    E -->|"Có"| F["Xem mức RTT, outlier, phạm vi/đích so sánh"]
    E -->|"Không"| G["Kiểm tra ICMP policy, route, bắt request/reply hai chiều"]
    F --> H["Đo đúng TCP, TLS, HTTP cùng IP/hostname"]
    G --> H
    H --> I["Đối chiếu log/capture và timeline, xác định ranh giới lỗi"]
    I --> J["Kết luận có bằng chứng; tránh sửa theo phỏng đoán"]
~~~

### Checklist vận hành

1. **Nguồn và đích:** xác nhận đúng máy/pod/namespace, hostname, IP thật, IPv4 hay IPv6, service port và proxy/VPN.
2. **Baseline:** ghi mốc giờ có timezone; `ip/route` hoặc `ipconfig/route print`; tình trạng NIC, gateway, link và neighbor ARP/ND.
3. **ICMP có giới hạn:** chọn `ping -c/-n` đủ mẫu, chu kỳ gửi vừa phải, ghi số sent/received, loss và min/avg/max; mô tả các spike.
4. **So chặng:** thử loopback/gateway/đích có liên quan; chỉ dùng traceroute như bằng chứng bổ sung, không kết luận từ một `*`.
5. **Đúng giao thức ứng dụng:** đo TCP đến đúng IP/cổng, TLS theo hostname và HTTP status/log; dùng cùng thời gian thử để đối chiếu.
6. **Capture khi cần:** đặt điểm bắt trước/sau ranh giới nghi ngờ để xem Echo Request/Reply, error ICMP và gói TCP chiều đi/về.
7. **Kết luận minh bạch:** nêu điều quan sát được, điều chưa chứng minh, giả thuyết cạnh tranh và phép thử tiếp theo.

### Mẫu biên bản có thể dùng lại

~~~text
Mốc thời gian (ISO 8601 + múi giờ), độ đồng bộ đồng hồ:
Nguồn thực (host/pod/namespace, interface, IP nguồn, VPN/proxy):
Đích (hostname, IP được DNS chọn, IPv4/v6, port ứng dụng):
Mục đích phép thử (loopback/gateway/site/đích cuối):
Lệnh ping, payload, số gói, chu kỳ, timeout:
Số Request, Reply, loss %, min/avg/max và biến động RTT:
Route/next hop, ARP/ND, interface/link status:
ICMP error quan sát được (type/code, IP bên phát):
Capture request/reply tại những điểm nào và thời điểm:
TCP connect / TLS / HTTP, log ứng dụng hoặc request ID:
Chặng cuối có bằng chứng hoạt động:
Chặng đầu chưa có bằng chứng hoạt động:
Giả thuyết, phép thử phân biệt và kết luận có mức chắc chắn:
~~~

**Ví dụ kết luận chuẩn:**

> **Triệu chứng:** API từ app `10.30.1.25` tới `10.60.2.15:443` thỉnh thoảng timeout trong khoảng 10:00–10:05 +07:00.
>
> **Đã quan sát:** Gateway `10.30.1.1` trả đủ 30/30 Echo (RTT 1–2 ms); đích `10.60.2.15` trả 25/30 Echo, có spike 180 ms. Một số TCP SYN cùng thời điểm retransmit. Chưa có capture phía đích.
>
> **Kết luận tạm:** ICMP tới gateway ổn trong mẫu đo; có sự bất ổn trên phép đo khứ hồi tới đích và hiện tượng retransmission TCP tương quan thời gian. **Chưa thể quy nguyên nhân** cho route, firewall hay backend.
>
> **Phép thử tiếp:** bắt gói TCP/ICMP tại ingress/egress router và server, so route về và log NIC/firewall, rồi xác định chặng đầu tiên không còn thấy packet.

## 13. Bài tập tự kiểm tra

**Câu 1.** `ping` gửi 50 gói, nhận 45 gói. Tỷ lệ mất gói là bao nhiêu? Có đủ chứng minh ứng dụng mất đúng tỷ lệ đó không?

*Đáp án:* `(50−45)/50 × 100% = 10%` mất Echo Reply. Chưa thể kết luận TCP cũng mất 10% vì ICMP có thể bị giới hạn/ưu tiên riêng và gói được đo theo hai chiều.

**Câu 2.** `ping` tới `127.0.0.1` cho 0% loss. Điều đó chứng minh được gì và không chứng minh được gì?

*Đáp án:* ICMP loopback hoạt động trong cùng network namespace tại thời điểm đo; không xác nhận NIC vật lý, gateway, DNS, Internet, hoặc backend của dịch vụ từ xa.

**Câu 3.** Linux ghi RTT lần lượt `11, 12, 13, 14, 80 ms`. Trung bình, trung vị và max là bao nhiêu? Vì sao chỉ báo avg có thể gây hiểu lầm?

*Đáp án:* Average `26 ms`, median `13 ms`, max `80 ms`. Outlier 80 ms kéo avg lên dù phần lớn mẫu chỉ 11–14 ms.

**Câu 4.** Traceroute hiện `* * *` ở hop 3 nhưng hop 4 và đích có phản hồi. Kết luận hop 3 làm mất gói ứng dụng có đúng không?

*Đáp án:* Không. Hop 3 có thể không trả ICMP Time Exceeded hoặc bị rate-limit, nhưng vẫn chuyển tiếp traffic; cần capture, route và phép thử giao thức ứng dụng.

**Câu 5.** Server không trả lời Echo nhưng `Test-NetConnection -Port 443` báo `TcpTestSucceeded=True`. Điều này có mâu thuẫn không?

*Đáp án:* Không. ICMP và TCP dùng các rule và cách xử lý khác nhau; TCP handshake đến đích/cổng đã thử thành công, nhưng HTTPS vẫn cần kiểm tra TLS/HTTP.

**Câu 6.** Ping một đích xa mất 5/20 Echo, còn ping gateway 0/20 mất. Đã xác định được router nào làm mất gói chưa?

*Đáp án:* Chưa. Mẫu cho thấy các phép đo có kết quả khác nhau, nhưng ICMP rate limit, endpoint, chiều về và thời điểm cũng có thể ảnh hưởng. Cần bắt gói ở các ranh giới có liên quan và đo TCP cùng thời điểm.

**Câu 7.** Gói ICMP Echo IPv4 muốn có kích thước IP packet 1500 byte, không có IP options, ICMP header 8 byte. Payload là bao nhiêu? Nếu thử 1472 byte thất bại mà 1200 byte thành công, đã đủ kết luận lỗi PMTU chưa?

*Đáp án:* Payload `1500−20−8=1472 byte`. Chưa: cần thấy thông báo ICMP fragmentation needed/Packet Too Big hoặc gói TCP bị ảnh hưởng và loại trừ policy chặn ICMP theo kích thước.

**Câu 8.** Một lệnh ping cho RTT 20 ms. Có thể khẳng định chiều đi 10 ms và chiều về 10 ms không?

*Đáp án:* Không. RTT bao gồm truyền hai chiều và thời gian xử lý; độ trễ từng chiều có thể bất đối xứng, không suy được bằng phép chia hai.

## Ghi nhớ

**ICMP Echo là phép thử quan sát khứ hồi, không phải bài kiểm tra sức khỏe toàn bộ dịch vụ.** `ping` hữu ích để xác nhận có phản hồi, thống kê loss và RTT và phát hiện vấn đề theo thời gian; ICMP error có thể cung cấp dấu hiệu về route, TTL hoặc MTU. Nhưng timeout có thể do chính sách ICMP, rate limit, routing, đường về hoặc đích; RTT chịu ảnh hưởng của cả hai chiều và cách thiết bị xử lý Echo.

Quy trình đáng tin cậy là **xác định đúng nguồn/đích → kiểm tra IP/DNS/route → dùng ICMP có giới hạn và ghi số mẫu → so gateway/đích theo topology → đo TCP/TLS/HTTP → đối chiếu capture/log tại ranh giới đầu tiên thất bại**. Chỉ từ dữ kiện đó mới đưa ra kết luận và đề xuất thay đổi có kiểm chứng, thay vì “ping không được thì mở tất cả ICMP”.
