# Kiến thức đầu vào và lộ trình từ kiểm tra cơ bản đến phân tích gói tin

Trong mô-đun **NETWORK_TROUBLESHOOTING**, mục tiêu không phải là thuộc lòng một danh sách lệnh mạng. Người học cần rèn quy trình xác định triệu chứng, phạm vi ảnh hưởng, thu thập bằng chứng và kiểm tra có hệ thống các lớp DNS, IP, định tuyến, TCP, TLS và HTTP. Phân tích gói tin là bước đào sâu khi các phép đo thông thường chưa trả lời được câu hỏi lỗi xuất hiện ở đâu; thay đổi cấu hình theo phỏng đoán thường khiến sự cố khó tái hiện hơn.

Bài này thuộc chương **Tư duy chẩn đoán**. Nó trình bày kiến thức tối thiểu cần có, thứ tự thực hành phù hợp, dấu hiệu để chuyển sang bước khó hơn và một tình huống xuyên suốt. Những tên miền `api.demo.example` và địa chỉ `198.51.100.20` bên dưới **chỉ dùng để minh họa** (`.example` và dải `198.51.100.0/24` dành cho ví dụ); hãy thay bằng hệ thống mà bạn được phép kiểm tra khi thực hành.

## 1. Sau bài học, bạn làm được gì?

1. Mô tả một sự cố bằng **triệu chứng đo được**: ai bị ảnh hưởng, tại đâu, từ khi nào, thường xuyên hay gián đoạn, truy cập bằng giao thức nào và thông báo lỗi chính xác là gì.
2. Giải thích vì sao DNS phân giải thành công chưa chứng minh được TCP/TLS/HTTP hoạt động; vì sao ping thất bại chưa đủ kết luận máy đích mất kết nối.
3. Dùng công cụ đơn giản để xác định địa chỉ IP, DNS resolver, tuyến ra, kết nối cổng dịch vụ, bắt tay TLS và phản hồi HTTP.
4. Phát biểu và kiểm tra từng giả thuyết bằng một phép thử có thể lặp lại, giữ lại dữ liệu trước và sau thử nghiệm.
5. Biết **khi nào cần bắt gói tin**, chọn điểm bắt, đặt bộ lọc và đọc dấu hiệu ban đầu thay vì suy diễn ngay từ một gói đơn lẻ.

## 2. Kiến thức đầu vào tối thiểu

Bạn không cần chuyên sâu về giao thức từ đầu, nhưng cần nắm sự khác biệt giữa những thành phần sau:

| Kiến thức | Điều cần hiểu | Câu hỏi khi điều tra |
| --- | --- | --- |
| Giao diện mạng và liên kết | Card mạng, Wi-Fi/Ethernet, VLAN, địa chỉ MAC, ARP cho IPv4 và Neighbor Discovery cho IPv6 | Máy có giao diện đang hoạt động và kết nối đúng mạng chưa? |
| Địa chỉ IP và mạng con | IPv4/IPv6, địa chỉ nguồn/đích, CIDR, gateway mặc định, địa chỉ riêng và NAT | Máy đang chọn IP nguồn và gateway nào để đến đích? |
| DNS | Resolver, bản ghi A/AAAA/CNAME, TTL, cache, các lỗi NXDOMAIN/SERVFAIL/timeout | Tên dịch vụ có được giải thành địa chỉ thích hợp trong đúng môi trường không? |
| Định tuyến và chính sách | Route, next hop, VPN, ACL/firewall, security group, proxy và load balancer | Có đường đi cho chiều gửi **và** chiều trả lời không? |
| TCP và UDP | Cổng dịch vụ, bắt tay TCP, retransmission, RST, timeout; UDP không có bắt tay TCP | Dữ liệu có đến được dịch vụ và được phản hồi không? |
| TLS | Chứng chỉ, CA tin cậy, hostname/SNI, thời hạn, phiên bản giao thức | Kênh mã hóa có thương lượng và xác minh danh tính thành công không? |
| HTTP | URL, Host header, method, mã trạng thái, redirect, xác thực, proxy/ngược và upstream | Dịch vụ có nhận và xử lý yêu cầu như mong đợi không? |
| Công cụ và log | Terminal, timestamp, mã thoát, log ứng dụng, số đo độ trễ | Kết quả nào là bằng chứng, kết quả nào mới chỉ là giả thuyết? |

**Tư duy theo luồng dữ liệu.** Khi trình duyệt mở `https://api.demo.example/health`, máy thường phải tìm địa chỉ từ DNS, chọn IP nguồn và đường đi, kết nối với máy đích hoặc proxy, thương lượng TLS rồi mới trao đổi HTTP. Mỗi bước có thể thành công hoặc thất bại độc lập. Đây là cách ánh xạ thực dụng từ các lớp mạng lên hành động kiểm tra, không phải khẳng định mọi hệ thống đều đi đúng một chuỗi: DNS có thể đã được cache, kết nối có thể được tái sử dụng, lưu lượng có thể qua VPN/proxy, và HTTP/3 dùng QUIC trên UDP/443 thay vì TCP.

```mermaid
flowchart TD
    A[Người dùng báo lỗi] --> B[Chốt triệu chứng, thời điểm và phạm vi]
    B --> C[Kiểm tra thiết bị, IP và kết nối nền]
    C --> D[Kiểm tra tên miền và DNS resolver]
    D --> E[Kiểm tra route, VPN, proxy, chính sách mạng]
    E --> F[Kiểm tra TCP hoặc UDP đến cổng dịch vụ]
    F --> G[Kiểm tra TLS nếu có mã hóa]
    G --> H[Kiểm tra HTTP và log ứng dụng]
    H --> I{Đã có bằng chứng đủ khoanh vùng?}
    I -->|Có| J[Ghi kết luận, xử lý có kiểm soát, đo lại]
    I -->|Chưa| K[Bắt gói tin tại điểm có ý nghĩa]
    K --> L[Đối chiếu pcap với log và phép đo]
    L --> I
```

Không biến sơ đồ thành thủ tục cứng nhắc. Nếu ngay từ đầu ứng dụng trả HTTP `503`, hãy bắt đầu tại dịch vụ và thành phần upstream liên quan; việc thử ping mọi hop không giúp nhiều. Ngược lại, nếu nhiều ứng dụng đồng thời mất mạng trên một máy, hãy bắt đầu ở giao diện, gateway và VPN.

## 3. Bước số 0: mô tả đúng sự cố trước khi chạy lệnh

Một câu báo lỗi như “mạng chậm” còn thiếu dữ liệu để xác định phép thử. Hãy ghi rõ:

- **Đối tượng và hành động:** người dùng hoặc workload nào, URL/tên miền/địa chỉ IP nào, cổng và giao thức nào, hành động nào thất bại.
- **Triệu chứng quan sát được:** lỗi `Could not resolve host`, `Connection timed out`, `Connection refused`, cảnh báo chứng chỉ, HTTP `502`, hoặc chỉ có độ trễ tăng; chép đúng thông báo và mã trạng thái.
- **Phạm vi:** một máy hay nhiều máy; một mạng/VPN hay mọi mạng; một hostname hay toàn bộ dịch vụ; IPv4 hay IPv6; chỉ một thời điểm hay liên tục.
- **Thời gian:** giờ bắt đầu, múi giờ, tần suất, thay đổi gần đây; đồng bộ timestamp giữa client, gateway và server khi so sánh log.
- **Đối chứng:** cùng một yêu cầu từ máy khác, từ mạng khác, vào lúc bình thường hoặc tới dịch vụ tương tự đang hoạt động.

Ví dụ, thay vì “API hỏng”, ghi: “09:12–09:18 ICT, laptop A khi bật VPN truy cập `https://api.demo.example/health` bị timeout trong 10 giây; laptop B ở cùng VPN truy cập được; A truy cập URL khác vẫn bình thường; chưa có thay đổi cấu hình được xác nhận.” Mô tả này dẫn tới giả thuyết có thể kiểm chứng về máy A, DNS, proxy và tuyến VPN.

### Nhật ký điều tra ngắn

| Thời điểm (kèm múi giờ) | Điểm đo / điều kiện | Thử nghiệm | Kết quả thô | Giả thuyết tiếp theo |
| --- | --- | --- | --- | --- |
| 09:14 ICT | Laptop A, bật VPN | Tra bản ghi A | Resolver nội bộ trả `198.51.100.20` | Kiểm tra đường đến IP này |
| 09:15 ICT | Laptop A, bật VPN | TCP/443 tới IP | Kết nối timeout | Kiểm tra route/VPN và chặn cổng |
| 09:16 ICT | Laptop B, cùng VPN | TCP/443 tới IP | Kết nối thành công | So sánh route và chính sách A/B |

Các kết quả trong bảng là **giả định** để minh họa cách ghi nhật ký. Một thử nghiệm tốt chỉ thay đổi một yếu tố mỗi lần. Thử tắt firewall, đổi DNS, sửa route và khởi động lại cùng lúc có thể làm sự cố biến mất mà không còn biết nguyên nhân.

## 4. Lộ trình kiểm tra từ đơn giản đến chuyên sâu

### Chặng 1 — Thiết bị, địa chỉ IP và kết nối nền

Trước tiên xem giao diện có đang hoạt động và có địa chỉ đúng lớp mạng không; kiểm tra gateway, VPN và việc nhận cấu hình qua DHCP nếu liên quan. Địa chỉ tự gán `169.254.0.0/16` trên máy IPv4 thường là dấu hiệu chưa nhận được cấu hình DHCP phù hợp, nhưng cần xem bối cảnh vì mạng link-local có thể được dùng có chủ đích.

Trên Linux:

```bash
ip -br addr
ip route
ip route get 198.51.100.20
```

Trên Windows PowerShell:

```powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4 | Sort-Object RouteMetric
```

Đọc địa chỉ IP và prefix của giao diện đang dùng, gateway, đường đi đến đích và IP nguồn được chọn. `ip route get` cho biết **quyết định định tuyến cục bộ**, không chứng minh gói đã đi hết đường hoặc server đã nhận. Nếu kết nối qua proxy ứng dụng, tuyến TCP thực tế có thể đến **proxy** thay vì hostname đích.

### Chặng 2 — DNS: tên dịch vụ được giải đúng chưa?

Xem DNS mà client thực sự dùng, sau đó hỏi bản ghi A/AAAA và so sánh với môi trường hoạt động. Một hostname có thể phân giải khác nhau trong VPN, mạng văn phòng, mạng Internet hoặc theo vùng địa lý. Đừng mặc định kết quả từ DNS công cộng là chuẩn cho dịch vụ nội bộ.

Linux (cần `dig`; lệnh `resolvectl` tùy hệ thống):

```bash
resolvectl status
dig api.demo.example A +noall +answer
dig api.demo.example AAAA +noall +answer
dig api.demo.example CNAME +noall +answer
```

Windows PowerShell:

```powershell
Get-DnsClientServerAddress
Resolve-DnsName api.demo.example -Type A
Resolve-DnsName api.demo.example -Type AAAA
```

Phân biệt các kết quả thường gặp:

| Kết quả DNS | Ý nghĩa sơ bộ | Kiểm tra tiếp |
| --- | --- | --- |
| Có A/AAAA | Resolver trả địa chỉ; chưa nói được port/TLS/HTTP | Xác nhận địa chỉ, TTL, IPv4/IPv6 và truy cập cổng |
| `NXDOMAIN` | Resolver thông báo tên không tồn tại theo góc nhìn của nó | Kiểm tra tên gõ, search domain, vùng DNS, split DNS và cache |
| `SERVFAIL` | Resolver không hoàn thành truy vấn | Xem resolver, khả năng truy vấn upstream, DNSSEC nếu dùng |
| Timeout | Không nhận phản hồi DNS đúng hạn | Kiểm tra DNS server, route, VPN, chính sách UDP/TCP/53 hoặc cơ chế DoH/DoT đang dùng |
| Có IP nhưng khác máy tốt | Khác đường phân giải/caching/geo/policy có thể là nguyên nhân | So sánh resolver, TTL, A và AAAA, môi trường của hai máy |

`dig` hỏi DNS theo đường công cụ của nó, trong khi trình duyệt có thể sử dụng DNS cache hoặc DNS-over-HTTPS riêng. Khi kết quả không khớp, xác định **ứng dụng đang dùng resolver nào** trước khi kết luận. CNAME là bí danh; cần kiểm tra chuỗi phân giải tới A/AAAA nếu bản ghi đó tồn tại.

### Chặng 3 — IP, định tuyến và phạm vi mất gói

Sau khi có IP đích, kiểm tra tuyến ra, cổng mạng cần dùng và các thành phần trung gian: VPN, firewall, NAT, proxy, load balancer. Đường đi chiều về cũng phải hợp lệ. Nếu chỉ một subnet hoặc một nhóm nguồn lỗi, so sánh route, NAT và chính sách theo nguồn/đích có giá trị hơn đổi cấu hình ngẫu nhiên.

```bash
# Linux: tuyến mà hệ điều hành định dùng cho IP đích
ip route get 198.51.100.20

# Linux: ICMP, nếu môi trường cho phép
ping -c 3 198.51.100.20

# Linux: quan sát hop; cần cài traceroute
traceroute 198.51.100.20
```

```powershell
# Windows
Test-NetConnection 198.51.100.20 -InformationLevel Detailed
tracert 198.51.100.20
```

**Giới hạn quan trọng:** ICMP Echo có thể bị chặn, hạn chế tốc độ hoặc ưu tiên thấp; một máy không trả ping vẫn có thể phục vụ HTTPS bình thường. Một hop hiện dấu `*` trong traceroute chỉ nói hop đó không trả phản hồi dò đường theo cách công cụ đang dùng. Nó **không tự chứng minh** lưu lượng ứng dụng bị chặn tại hop ấy. Tại môi trường có VPN, ECMP hoặc NAT, hai phép dò khác giao thức/cổng cũng có thể đi khác đường.

### Chặng 4 — TCP/UDP và cổng dịch vụ

Khi tên và đường đi có vẻ hợp lý, thử **đúng giao thức và cổng** mà ứng dụng dùng. Với HTTPS truyền thống trên TCP/443:

```bash
# Linux/macOS nếu có netcat; cú pháp tùy phiên bản nc
nc -vz -w 3 api.demo.example 443
```

```powershell
# Windows
Test-NetConnection api.demo.example -Port 443
```

Trên Windows, `TcpTestSucceeded: True` chỉ chứng minh TCP tới điểm đích kiểm tra đã thiết lập; ứng dụng vẫn có thể thất bại ở TLS/HTTP. Trên Linux, `nc` thành công có ý nghĩa tương tự. Đọc kết quả theo nhóm:

- **`Connection refused` / TCP RST:** đường truyền tới một điểm đã phản hồi từ chối, nhưng có thể là host đích hoặc thiết bị trung gian. Kiểm tra listener, IP/port và chính sách từ chối chủ động.
- **Timeout:** không nhận kết quả kết nối đúng hạn; có thể mất SYN, mất SYN-ACK, lọc âm thầm, nghẽn hoặc server không phản hồi. Cần bằng chứng bổ sung để xác định vị trí.
- **Kết nối TCP thành công:** chuyển sang TLS và tầng ứng dụng; đừng kết luận dịch vụ đã khỏe.

HTTP/3 dùng QUIC trên **UDP/443** nên phép thử TCP/443 không đại diện đầy đủ. Khi phân tích trình duyệt hoặc ứng dụng hỗ trợ HTTP/3, xác định giao thức thực tế bằng log, công cụ client hoặc bản bắt gói tin.

### Chặng 5 — TLS: phiên bảo mật có bắt tay và xác minh được không?

TLS có thể lỗi khi TCP đã kết nối thành công. Các nguyên nhân thường gặp gồm chứng chỉ hết hạn hoặc chưa có chuỗi tin cậy phù hợp, tên miền không khớp chứng chỉ, thời gian máy sai, SNI sai, phiên bản TLS không tương thích hay cấu hình proxy cân bằng tải.

```bash
# OpenSSL: gửi SNI và kiểm tra hostname đúng với URL
openssl s_client -connect api.demo.example:443 \
  -servername api.demo.example \
  -verify_hostname api.demo.example \
  -verify_return_error
```

Hãy xem lỗi xác minh chứng chỉ, hostname, chuỗi CA và giai đoạn bắt tay. Công cụ phải dùng kho chứng chỉ phù hợp với môi trường; kết quả xác minh có thể khác trình duyệt hoặc runtime ứng dụng. Kiểm tra thời gian hệ thống nếu chứng chỉ bị báo chưa có hiệu lực/hết hiệu lực. Tránh dùng `curl -k` hoặc bỏ xác minh chứng chỉ làm kết luận “TLS ổn”: tùy chọn đó có thể che đúng lỗi cần điều tra.

### Chặng 6 — HTTP, phụ thuộc ứng dụng và số đo độ trễ

Lúc này cần xem phản hồi thực từ đúng URL, method, Host và cơ chế xác thực. Với Linux/macOS:

```bash
curl -v --connect-timeout 3 --max-time 10 \
  https://api.demo.example/health

curl -sS -o /dev/null --connect-timeout 3 --max-time 10 \
  -w 'dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s http=%{http_code}\n' \
  https://api.demo.example/health
```

Với Windows PowerShell, gọi **`curl.exe`** để tránh nhầm với alias `curl` trong Windows PowerShell phiên bản cũ:

```powershell
curl.exe -v --connect-timeout 3 --max-time 10 https://api.demo.example/health
```

Các biến `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, `time_total` là **mốc tích lũy từ lúc bắt đầu request**, không phải thời lượng độc lập của từng chặng. Có thể ước lượng thời gian riêng bằng hiệu giữa các mốc liên tiếp khi phiên làm việc phù hợp; cache, tái sử dụng kết nối và proxy khiến việc diễn giải cần thận trọng.

| Quan sát HTTP | Điều đã biết | Bước cần làm |
| --- | --- | --- |
| HTTP `200` cho `/health` | Endpoint thử nghiệm phản hồi thành công | Kiểm tra tiếp nghiệp vụ cụ thể nếu người dùng vẫn gặp lỗi |
| HTTP `301/302` | Server yêu cầu chuyển hướng | Xem `Location`, hostname/cổng mới, vòng lặp redirect |
| HTTP `401/403` | Có phản hồi ứng dụng/gateway; vấn đề có thể ở quyền/xác thực/chính sách | Kiểm tra token, ACL, người dùng, Host/path và log |
| HTTP `502` | Gateway/proxy nhận lỗi từ upstream hoặc không có phản hồi hợp lệ | Đối chiếu gateway log, kết nối upstream và trạng thái backend |
| HTTP `503` | Dịch vụ/gateway không sẵn sàng hoặc quá tải theo cơ chế triển khai | Kiểm tra health backend, tải và log liên quan |
| HTTP `504` | Gateway báo upstream vượt thời gian chờ | Đo thời gian xử lý backend, timeout và network giữa gateway–upstream |

Mã HTTP giúp **thu hẹp tầng lỗi** nhưng không độc lập xác nhận nguyên nhân gốc. Ví dụ, `502` có thể do upstream reset, giao thức lệch, cấu hình proxy sai hoặc backend lỗi. Cần đối chiếu log cùng thời điểm.

Nếu nghi ngờ DNS nhưng muốn thử truy cập một IP **vẫn giữ hostname/SNI**, `curl --resolve` sẽ gắn tạm bản ghi tên miền vào yêu cầu (không đổi cấu hình DNS của máy):

```bash
curl -v --resolve api.demo.example:443:198.51.100.20 \
  https://api.demo.example/health
```

Khi dùng cách này, bạn kiểm tra đường tới IP đã chọn trong khi vẫn dùng `api.demo.example` cho URL và xác minh chứng chỉ. Nó hữu ích để so sánh IP cũ/mới nhưng có thể bỏ qua phân phối tải, CDN hoặc chính sách định tuyến DNS thông thường. Nếu môi trường có HTTP proxy, xác nhận đường kết nối thực tế trước khi diễn giải phép thử.

## 5. Khi nào cần phân tích gói tin?

Chỉ chuyển sang pcap khi đã có câu hỏi rõ ràng mà kết quả DNS, route, kiểm tra port, HTTP và log chưa trả lời được. Một số câu hỏi điển hình: “Client gửi SYN nhưng server có nhận không?”, “DNS query mất ở đường đi hay resolver trả SERVFAIL?”, “Server đã gửi phản hồi, vì sao client vẫn timeout?”, “Reset xuất phát từ phía nào?”.

Trước khi bắt, xác định **điểm đo, khoảng thời gian, IP/port và giả thuyết**. Bắt ở client cho thấy những gì client nhìn thấy; bắt ở server cho thấy gói tới server; bắt tại proxy/gateway cho thấy hành vi ở điểm trung gian đó. Hai bản bắt ở hai phía cùng thời gian thường hữu ích hơn một bản lớn nhưng không rõ bối cảnh. Đồng bộ giờ và ghi lại NAT/proxy để đối chiếu đúng luồng.

### Bắt gói có mục đích

Trên Linux, thay `eth0`, IP và đường dẫn theo môi trường thực tế; cần quyền phù hợp:

```bash
# Chỉ luồng IP minh họa và TCP/UDP cổng 443
sudo tcpdump -i eth0 -nn -s 0 -w incident-443.pcap \
  'host 198.51.100.20 and (tcp port 443 or udp port 443)'

# Bắt truy vấn DNS truyền thống trên cổng 53 (bắt riêng)
sudo tcpdump -i eth0 -nn -s 0 -w incident-dns.pcap 'port 53'
```

`-i` chọn giao diện, `-nn` không tự phân giải tên/cổng khi hiển thị, `-s 0` lấy toàn bộ độ dài gói mà card/hệ điều hành cung cấp, `-w` ghi pcap. Dừng ghi sau khi tái hiện vài lần để giới hạn dữ liệu. Chọn đúng giao diện VPN/tunnel nếu luồng chạy qua đó. DNS-over-HTTPS sẽ xuất hiện dưới dạng TLS/HTTPS thay vì DNS UDP/TCP/53 thông thường. Gói chứa thông tin vận hành nhạy cảm (IP nội bộ, tên miền, thậm chí payload không mã hóa); chỉ bắt trên hệ thống được phép, giới hạn phạm vi, bảo quản và chia sẻ file theo quy định.

### Đọc pcap theo câu hỏi, không chỉ theo màu cảnh báo

Mở pcap bằng Wireshark, áp dụng các **display filter** sau tùy vấn đề:

```text
dns
ip.addr == 198.51.100.20 && tcp.port == 443
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
tcp.flags.reset == 1
tls.handshake
udp.port == 443
```

Lưu ý display filter của Wireshark khác **capture filter** theo cú pháp BPF dùng trong `tcpdump` và trường hợp một bộ lọc quá hẹp có thể làm mất chính gói cần xem (ví dụ gói DNS đi đến resolver khác IP máy chủ). Luôn bắt đầu từ luồng, endpoint và timestamp, sau đó đi vào cờ TCP, sequence/acknowledgment, độ trễ và bản ghi TLS.

Một kết nối HTTPS trên TCP điển hình có chuỗi khái niệm:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S-->>C: SYN, ACK
    C->>S: ACK
    C->>S: TLS ClientHello (SNI nếu hiển thị)
    S-->>C: TLS ServerHello và các bản tin TLS
    C->>S: HTTP request qua TLS (đã mã hóa)
    S-->>C: HTTP response qua TLS (đã mã hóa)
```

| Dấu hiệu trong bản bắt | Diễn giải **có điều kiện** | Bước xác minh |
| --- | --- | --- |
| Client gửi SYN lặp lại, không thấy SYN-ACK ở client | TCP chưa hoàn tất bắt tay theo quan sát client | Bắt ở server/gateway để phân biệt SYN mất chiều đi, SYN-ACK mất chiều về, lọc hoặc server không trả lời |
| Server thấy SYN, gửi SYN-ACK nhưng client không thấy | Có khả năng lỗi trên đường trả lời hoặc ở thiết bị trung gian | Đối chiếu NAT, route chiều về và bản bắt ở hai phía |
| Nhận RST | Một endpoint hoặc thiết bị trung gian chấm dứt kết nối đột ngột | Xác định IP/MAC/TTL theo vị trí bắt, log ứng dụng và firewall; không đoán nguồn RST chỉ từ màu đỏ |
| Có TCP handshake, không hoàn thành TLS | Điểm nghi vấn sau TCP, trong thương lượng TLS hoặc xử lý phía server | Xem ClientHello/ServerHello, alert nếu thấy được, SNI, chứng chỉ, phiên bản và log TLS |
| Có retransmission | TCP đã truyền lại dữ liệu do không nhận xác nhận phù hợp kịp thời | Xem RTT, mất gói, thứ tự bắt, chất lượng điểm đo và tải server trước khi kết luận nghẽn mạng |
| TCP zero window | Bên nhận báo không còn cửa sổ nhận khả dụng tại thời điểm đó | Kiểm tra hiệu năng tiến trình nhận, bộ đệm, tốc độ tiêu thụ dữ liệu |
| DNS trả NXDOMAIN/SERVFAIL | Có phản hồi DNS dạng lỗi | Đối chiếu resolver, vùng DNS, cache, quyền truy vấn và trạng thái upstream |

Trong TLS 1.3, nhiều bản tin và dữ liệu ứng dụng được mã hóa; ECH (nếu được dùng) còn có thể che tên máy chủ thực. Vì vậy, pcap thường cho biết **thời điểm, hướng và trạng thái kết nối** rõ hơn là nội dung HTTP. “Follow TCP Stream” không có nghĩa đọc được payload TLS đã mã hóa. Ngoài ra, TCP retransmission có thể được phân tích sai khi pcap bị mất gói tại chính điểm bắt hoặc do offload của card mạng. Luôn kiểm tra bối cảnh đo.

## 6. Tình huống mẫu: ứng dụng báo timeout dù DNS trả địa chỉ

**Bối cảnh giả định:** một nhóm người dùng dùng VPN truy cập `https://api.demo.example/health`. DNS nội bộ trả `198.51.100.20`; máy A timeout, máy B bình thường.

**Bước 1 — Khóa phạm vi và đối chứng.** Ghi thời gian, VPN profile, mạng nguồn, kết quả của A và B. Cùng một URL chưa đủ chứng minh cùng IP đích vì DNS, proxy hoặc IPv6 có thể khác; xác nhận điểm kết nối thực tế.

**Bước 2 — Kiểm tra chênh lệch cơ bản.** So sánh resolver, kết quả A/AAAA, địa chỉ nguồn, `ip route get` (Linux) hoặc bảng route (Windows), trạng thái proxy/VPN. Không đổi DNS hoặc tắt VPN ngay: cần giữ môi trường lỗi để lấy bằng chứng.

**Bước 3 — Thử đúng cổng.** Nếu A kết nối TCP/443 timeout nhưng B thành công, nghi ngờ đường đi, chính sách theo IP nguồn hoặc đường trả lời của A. Nếu cả hai TCP/443 đều thành công mà riêng A lỗi chứng chỉ, chuyển sang so sánh thời gian hệ thống, hostname/SNI, CA và TLS.

**Bước 4 — Bắt tại hai đầu khi cần.** Giả sử pcap ở A cho thấy SYN lặp lại và không có SYN-ACK. Bắt cùng khoảng thời gian tại server:

- Server **không nhìn thấy SYN**: kiểm tra các chặng trung gian chiều đi, VPN route, ACL/security group, NAT và thiết bị lọc. Không đủ bằng chứng để chỉ đích danh một firewall nếu chưa có log/pcap tại đó.
- Server **thấy SYN và gửi SYN-ACK**, nhưng A không nhận: ưu tiên tuyến chiều về, NAT trạng thái và chính sách áp dụng cho gói trả lời.
- Server **thấy TCP handshake hoàn chỉnh**, sau đó xuất hiện TLS alert hoặc kết nối đóng: chuyển trọng tâm sang TLS, proxy hoặc server; không tiếp tục điều tra DNS như thể đó là nguyên nhân chính.

**Bước 5 — Xác nhận sau xử lý.** Khi người phụ trách hệ thống thực hiện thay đổi có kiểm soát theo bằng chứng (ví dụ sửa tuyến VPN sai), chạy lại **cùng phép thử** từ A và B, xác nhận TCP, TLS và HTTP cùng thành công; kiểm tra log, độ trễ và ghi thời gian phục hồi. Nếu kết quả chưa đúng, quay lại giả thuyết chứ không liên tiếp chỉnh thêm nhiều cấu hình.

## 7. Bảng định hướng nhanh theo triệu chứng

| Triệu chứng ban đầu | Lớp cần ưu tiên | Phép thử đầu tiên | Đừng kết luận vội |
| --- | --- | --- | --- |
| `Could not resolve host` | DNS, resolver của client | `dig`/`Resolve-DnsName`, so sánh resolver và mạng | “Máy chủ web đang chết” |
| Có IP nhưng TCP timeout | Route, ACL, NAT, máy đích | `ip route get`/`Test-NetConnection`, log mạng, pcap SYN | “DNS sai” hoặc “chắc chắn firewall chặn” |
| TCP báo refused | Listener, port, chính sách từ chối | Xác nhận IP/port và listener server | “Toàn bộ mạng bị đứt” |
| TCP được, TLS báo lỗi xác minh | Certificate, CA, hostname, thời gian | `openssl s_client` với SNI và hostname; xem log TLS | “Dùng `-k` là đã sửa xong” |
| Có HTTP `401/403` | AuthN/AuthZ, gateway policy | Kiểm tra yêu cầu, quyền, token và log | “Kết nối mạng không hoạt động” |
| Có HTTP `502/504` | Gateway và upstream | Correlation ID, gateway/backend log, probe từng hop | “Client phải đổi DNS” |
| Chỉ chậm vào giờ cao điểm | Tải, queue, packet loss, backend | `curl -w`, quan sát RTT/retransmission, CPU/queue và log | “Có retransmission nên chắc chắn đường truyền xấu” |
| Chỉ lỗi khi bật VPN hoặc với IPv6 | Route/policy/split DNS/IPv6 | So sánh A/AAAA, tuyến, proxy, phép thử `curl -4`/`curl -6` khi hỗ trợ | “Mọi người dùng đều bị” |

## 8. Thực hành tự kiểm chứng theo ba cấp độ

Hãy sử dụng một endpoint được phép truy cập và thay các giá trị ví dụ. Mỗi bài thực hành nên lưu **lệnh, thời điểm, kết quả, giả thuyết và kết luận có giới hạn**.

**Cấp 1 — Nền tảng (khoảng 10–15 phút thực hành):** xem IP, gateway và resolver thực tế; tra A/AAAA; so sánh URL dùng hostname với IP được trả về. Viết hai câu giải thích vì sao tra DNS thành công chưa khẳng định HTTP thành công và vì sao ping thất bại chưa chứng minh endpoint HTTPS không phục vụ.

**Cấp 2 — Phân lập từng lớp:** dùng phép thử TCP/port, `curl -v` và phép đo thời gian; ghi rõ kết nối dừng ở DNS, TCP, TLS hay HTTP. Nếu hệ thống có nhiều IP hợp lệ, dùng `curl --resolve` với **IP mà bạn được phép thử** và ghi sự khác biệt, nhưng vẫn xác minh cơ chế proxy và cân bằng tải để diễn giải đúng.

**Cấp 3 — Phân tích gói:** trên môi trường lab do bạn quản lý, bắt một phiên TCP/TLS ngắn. Tìm ba gói TCP bắt tay, xác định chiều của ClientHello và chỉ ra bản tin nào thực sự nhìn thấy trong pcap. Nếu chủ động tạo một tình huống chặn cổng trong lab, so sánh pcap client/server để phân biệt thất lạc chiều đi và chiều về. Dừng capture, giới hạn file và xóa theo chính sách lưu trữ dữ liệu của lab.

### Câu hỏi tự đánh giá

1. Hai máy nhận cùng bản ghi DNS, nhưng chỉ một máy TCP timeout. Bạn cần đối chiếu thêm tối thiểu ba đặc điểm nào? **Gợi ý:** IP nguồn, route/VPN, proxy/firewall; nếu cần, pcap hai đầu.
2. Ping không trả lời nhưng `curl` nhận HTTP `200`. Điều này có mâu thuẫn không? **Không.** ICMP và HTTPS khác giao thức/chính sách; thành công HTTP chứng minh đường ứng dụng đã phục vụ phép thử đó.
3. Client thấy SYN gửi lại nhiều lần. Có thể kết luận server không nhận SYN? **Chưa.** Cần quan sát từ phía server hoặc điểm trung gian để tách mất gói chiều đi và chiều trả lời.
4. Vì sao `curl -k` không phải biện pháp xử lý chứng chỉ? Vì nó bỏ qua xác minh, khiến yêu cầu có thể chạy trong khi căn nguyên trust/hostname/time vẫn chưa được sửa.
5. Khi nhận HTTP `504`, bạn sẽ tìm gì trước? Thời điểm request, gateway log, backend/upstream log, thời gian xử lý và timeout giữa chúng; mã `504` riêng lẻ chưa chỉ ra nguyên nhân gốc.

## 9. Tiêu chuẩn hoàn thành một phiên chẩn đoán

Một kết quả có thể bàn giao cho đồng nghiệp phải nêu được: **(1)** triệu chứng và phạm vi, **(2)** dữ liệu đã quan sát cùng thời gian và vị trí đo, **(3)** giả thuyết đã kiểm tra, **(4)** tầng/đoạn đường đã khoanh vùng với mức độ chắc chắn, **(5)** hành động khắc phục được ủy quyền và phép đo xác nhận, **(6)** giới hạn còn chưa chứng minh. Nếu bằng chứng mới chỉ dừng ở “TCP timeout tại client”, hãy ghi đúng như vậy, đừng quy lỗi dứt khoát cho DNS, server hay firewall.

Thứ tự học hiệu quả là **hiểu luồng dữ liệu → mô tả phạm vi → kiểm tra IP/DNS/route → xác minh cổng TCP/UDP → kiểm tra TLS/HTTP → đối chiếu log → bắt và giải thích gói tin khi cần**. Khả năng phân biệt một quan sát với một suy đoán chính là nền tảng của xử lý sự cố mạng có thể lặp lại và kiểm chứng được.
