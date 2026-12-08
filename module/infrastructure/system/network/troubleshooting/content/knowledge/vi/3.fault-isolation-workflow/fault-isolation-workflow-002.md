# Tách kiểm tra phía máy khách, đường truyền, trung gian và máy chủ

Một lời báo lỗi như “không mở được trang”, “API chậm” hoặc “kết nối lúc được lúc không” chưa cho biết sự cố nằm ở đâu. Cùng một triệu chứng có thể do ứng dụng trên máy khách dùng proxy sai, DNS phân giải đến IP cũ, mạng trung gian làm mất gói, load balancer định tuyến tới backend lỗi hoặc máy chủ không có tiến trình lắng nghe. Muốn khoanh vùng nhanh, cần **chia đường đi thành những vùng có ranh giới kiểm chứng được**, sau đó đo ở đúng phía của từng ranh giới.

Bài này thuộc chương **Quy trình khoanh vùng** của `NETWORK_TROUBLESHOOTING`. Sau khi học, bạn có thể:

- Phác họa đường đi thực của một yêu cầu từ máy khách qua đường truyền, thiết bị/dịch vụ trung gian đến máy chủ.
- Chọn điểm quan sát và phép thử phù hợp cho từng vùng: DNS, địa chỉ IP, routing, TCP, TLS, HTTP, gói tin và log.
- So sánh kết quả từ hai phía của một ranh giới để biết lỗi xảy ra **trước**, **tại** hay **sau** ranh giới đó.
- Viết kết luận có phạm vi rõ ràng, phân biệt dữ kiện, giả thuyết, nguyên nhân đã xác nhận và bước kiểm tra tiếp theo.
- Kiểm tra phục hồi bằng cách lặp lại phép thử ban đầu thay vì thay đổi cấu hình theo phỏng đoán.

> **Nguyên tắc:** “Ở điểm A hoạt động” không tự động suy ra “toàn bộ hành trình hoạt động”. Chỉ khẳng định điều mà phép thử tại A thực sự đã chứng minh.

## 1. Bốn vùng của một luồng yêu cầu

Xét một ứng dụng gọi `https://api.example.net/orders` qua HTTPS. Một đường đi phổ biến:

```text
[Máy khách]             [Đường truyền]              [Trung gian]                 [Máy chủ]
App / OS / DNS cache -> LAN / VPN / NAT / route -> FW / proxy / LB / WAF -> Backend / OS / app
    |                         |                         |                             |
  Điểm A                   Điểm B                   Điểm C                       Điểm D
    |------------------- TCP/TLS/HTTP có thể kết thúc ở các điểm khác nhau ----------------|
```

Sơ đồ là **mô hình kiểm tra**, không khẳng định mọi hệ thống đều có các thành phần này. Proxy có thể tự truy vấn DNS; reverse proxy có thể kết thúc TLS rồi mở kết nối khác tới backend; CDN có thể trả nội dung cache mà không liên hệ origin; VPN có thể chọn route và DNS theo domain; HTTP/3 chạy trên QUIC/UDP thay vì TCP.

| Vùng | Thuộc phạm vi nào? | Dấu hiệu nên tìm | Điểm quan sát hữu ích |
|---|---|---|---|
| **Máy khách** | Ứng dụng, OS, DNS/cache/hosts, IP nguồn, proxy, VPN, chứng chỉ tin cậy, firewall máy khách | Chỉ một ứng dụng/máy lỗi; URL tương đương dùng công cụ khác lại chạy; máy chọn IP hoặc proxy khác | Trình duyệt/curl, cấu hình mạng và proxy, system log của client |
| **Đường truyền** | Kết nối vật lý/wifi, subnet, gateway, route, NAT, ACL, VPN, liên kết giữa mạng nguồn và mạng đích | TCP timeout, loss/latency theo đường, route sai, hành vi khác nhau giữa hai mạng nguồn | Route từ nguồn, TCP connect, capture hai đầu, counter/log của thiết bị có thẩm quyền |
| **Trung gian** | Forward proxy, firewall L7, WAF, CDN, ingress, gateway, load balancer, TLS terminator | 407/502/503/504, backend được chọn khác nhau, TLS/Host/SNI khác, lỗi theo node upstream | Access/error log, request ID, health check, upstream, capture ở cổng vào/ra |
| **Máy chủ** | NIC/route/firewall host, cổng lắng nghe, TLS tại origin, web/app, queue, connection pool, dependency | Không có listener, backlog đầy, ứng dụng treo, trả 5xx, lỗi database hoặc tài nguyên | `ss`, log ứng dụng, log OS, truy cập loopback và truy cập từ ngoài host |

Bốn vùng không nhất thiết trùng với bốn lớp OSI. **Cách phân vùng dựa trên quyền sở hữu, điểm đo và ranh giới kết nối thực tế**, vì đó là những nơi có thể thu bằng chứng hoặc bàn giao cho đội vận hành phụ trách.

## 2. Trước khi kiểm tra: xác định đúng luồng đang lỗi

### 2.1. Viết mô tả sự cố có thể đo lại

Thay “mạng rất chập chờn” bằng:

> Từ máy `client-17` trên VPN, 6/20 yêu cầu `GET https://api.example.net/orders` trong khoảng 09:10–09:15 ICT trả 504 sau khoảng 5 giây. Các lượt còn lại trả 200. Từ máy đối chứng không dùng VPN, 20/20 lượt trả 200 trong cùng khoảng. Đích HTTPS dự kiến ở port 443.

Ghi thêm đường dẫn, HTTP method, thông tin xác thực cần thiết, phiên bản giao thức, thời điểm bắt đầu và tác động. Nếu endpoint có dữ liệu riêng theo người dùng, giữ điều kiện so sánh tương đương nhưng **không đưa token, cookie hoặc payload nhạy cảm vào báo cáo**.

### 2.2. Phác họa đường đi và xác định điểm kết thúc kết nối

Câu hỏi đầu tiên không phải “firewall nào hỏng?” mà là:

1. Client thực sự dùng DNS resolver nào và kết nối tới IP nào? Có chọn IPv4 hay IPv6 không?
2. Có forward proxy, VPN, split tunnel, service mesh, CDN, ingress hoặc load balancer không?
3. Kết nối TCP hoặc QUIC tới thành phần nào? TLS kết thúc ở đâu? HTTP request được chuyển tới upstream nào?
4. Có thể chạy phép thử an toàn tại những điểm quan sát nào, và ai sở hữu log/capture ở mỗi điểm?

Không đo được ở một điểm không có nghĩa phải bỏ qua điểm đó. Có thể thu dấu vết từ hai phía gần nhất rồi ghi rõ khoảng chưa quan sát.

### 2.3. Tạo đối chứng, giữ cố định các biến quan trọng

Các đối chứng có giá trị gồm **cùng máy + endpoint khác**, **máy khác + cùng endpoint**, **cùng hostname + IP backend khác** (khi được phép), hoặc **cùng yêu cầu trước/sau một thay đổi đã ghi nhận**.

| Biến | Cần ghi hoặc giữ cố định khi đối chiếu |
|---|---|
| Đích | Hostname, IP thực sự, port, giao thức, đường dẫn/API, HTTP method |
| Nguồn | Máy, IP nguồn, VLAN/subnet, VPN/proxy, IPv4/IPv6 |
| Thời gian | Timestamp, múi giờ, khoảng đo gần nhau, đồng bộ đồng hồ |
| Ứng dụng | Phiên bản client, header, trạng thái xác thực, cache/connection reuse |
| Điều kiện mạng | Route, DNS resolver, độ tải, node LB/upstream nếu truy vết được |

Hai phép thử khác cả hostname, mạng nguồn và tài khoản sẽ khó phân biệt biến nào làm kết quả thay đổi.

## 3. Quy trình khoanh vùng theo ranh giới

Dùng vòng lặp **đo tại nguồn → xác nhận tới điểm kế tiếp → so khớp ở đầu nhận → chuyển sang ranh giới tiếp theo**.

```mermaid
flowchart TD
    A["Xác định yêu cầu lỗi và mẫu đối chứng"] --> B["Đo trên máy khách: DNS, IP đích, TCP/TLS, HTTP"]
    B --> C{"Client tới điểm trung gian/đích đầu tiên thành công?"}
    C -- "Không" --> D["Kiểm tra client, local gateway, route và đường truyền"]
    C -- "Có" --> E["Đối chiếu log/capture phía nhận và request ID"]
    E --> F{"Thiết bị trung gian chuyển tiếp đúng?"}
    F -- "Không" --> G["Kiểm tra policy, proxy, TLS, upstream, health check"]
    F -- "Có" --> H["Kiểm tra máy chủ: listener, app, dependency, phản hồi"]
    D --> I["Đặt phép thử phân biệt tại hai đầu ranh giới nghi lỗi"]
    G --> I
    H --> I
    I --> J["Ghi bằng chứng, cập nhật giả thuyết, kiểm chứng lại"]
```

**Điểm mấu chốt:** cùng một lệnh có thể cho kết quả khác tùy chạy ở đâu. `curl` chạy trên laptop đo laptop → dịch vụ; `curl` chạy trên gateway đo gateway → dịch vụ. Kết quả của phép thử sau không thay thế kết quả của phép thử trước.

### 3.1. Vùng máy khách: xác định cấu hình và hành vi thực tế

Bắt đầu ở chính máy hoặc container có sự cố. Thu những thông tin tối thiểu:

- Địa chỉ, subnet, default gateway, interface/VPN và route tới IP đích.
- Kết quả DNS từ resolver mặc định; địa chỉ mà **ứng dụng thực sự chọn**.
- Proxy, biến môi trường `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY`, hosts file hoặc cấu hình DoH nếu liên quan.
- Lỗi theo giai đoạn: phân giải DNS, TCP connect, TLS handshake/xác minh, HTTP status/response.

Trên Linux (lệnh có sẵn tùy bản phân phối):

```bash
ip -br addr
ip route
ip route get 203.0.113.20
getent ahosts api.example.net
dig api.example.net A +time=2 +tries=1
dig api.example.net AAAA +time=2 +tries=1
env | grep -iE '^(http_proxy|https_proxy|no_proxy)='
```

Trên Windows PowerShell:

```powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Resolve-DnsName api.example.net -Type A
Resolve-DnsName api.example.net -Type AAAA
Test-NetConnection api.example.net -Port 443 -InformationLevel Detailed
Get-ChildItem Env:*proxy*
```

Địa chỉ `203.0.113.20` thuộc dải tài liệu ví dụ; thay bằng IP thực tế đã xác minh. `ip route get` cho biết kernel **dự kiến chọn** route và IP nguồn; nó không xác nhận đường chuyển tiếp phía sau thành công. `dig` truy vấn DNS theo cách của công cụ, trong khi ứng dụng có thể dùng cache, hosts file, DoH hoặc proxy. Vì vậy cần nhìn cả địa chỉ được `curl -v`, trình duyệt hoặc log ứng dụng sử dụng.

Đo HTTPS từ máy khách với timeout rõ ràng:

```bash
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'remote=%{remote_ip} code=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.net/orders
```

Các trường thời gian của `curl -w` là **mốc tích lũy tính từ đầu yêu cầu**, không phải từng giai đoạn độc lập. Chẳng hạn, thời gian TLS riêng của một kết nối mới có thể ước lượng bằng `time_appconnect - time_connect`, nhưng cần xem proxy và kiểu kết nối; nếu không có TLS, `time_appconnect` có thể là 0. `code=000` nghĩa là chưa nhận được HTTP status hợp lệ, phải đọc thông báo lỗi cụ thể. Trên Windows nên dùng `curl.exe` và thay `-o /dev/null` bằng `-o NUL`.

Để phân biệt vấn đề phân giải DNS với vấn đề tại một IP đã biết, có thể thử **một lần riêng biệt**:

```bash
curl -v --connect-timeout 3 --max-time 10 \
  --resolve api.example.net:443:203.0.113.20 \
  https://api.example.net/orders
```

`--resolve` cho phép giữ hostname trong URL, HTTP Host và TLS SNI, nhưng định tuyến kết nối trực tiếp tới IP đã chỉ định. **Kiểm tra proxy trước**: khi `curl` đang dùng forward proxy, IP được chỉ định có thể không phải IP mà proxy kết nối. Kết quả khác biệt giữa hai phép thử chỉ gợi ý hướng điều tra tiếp theo, chưa chứng minh DNS là nguyên nhân gốc.

**Diễn giải tại vùng máy khách:**

- Chỉ trình duyệt lỗi, `curl` từ cùng máy thành công: ưu tiên kiểm tra proxy/trust store/cache/chính sách/extension của trình duyệt, nhưng cần đảm bảo cả hai cùng dùng một luồng tương đương.
- Một máy lỗi, nhiều máy cùng subnet chạy tốt: tăng ưu tiên cấu hình local, IP nguồn, ACL theo identity, endpoint security; chưa loại trừ lỗi gián đoạn trên đường.
- DNS phân giải thất bại: xác nhận resolver, cache và đường DNS trước khi kết luận máy chủ web không chạy.
- TCP connect thành công: chỉ xác nhận chặng **TCP tới IP:port đã đo**; chưa xác nhận TLS, HTTP hay upstream.

### 3.2. Vùng đường truyền: kiểm tra reachability và quan sát gói ở hai đầu

Sau khi biết **IP đích thực sự** và IP nguồn, kiểm tra route và cổng dịch vụ. Tránh chỉ dựa vào `ping`: ICMP echo có thể bị lọc hoặc hạn chế ngay khi HTTPS vẫn hoạt động.

Trên Linux:

```bash
ip route get 203.0.113.20
nc -vz -w 3 203.0.113.20 443
traceroute -T -p 443 203.0.113.20
```

Trên Windows:

```powershell
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed
tracert 203.0.113.20
route print
```

`traceroute -T` cần công cụ hỗ trợ và có thể cần quyền phù hợp; `tracert` trên Windows dùng kiểu probe khác. Các hop có dấu `*` **không đủ** để kết luận router đó chặn traffic tới đích: router có thể không trả lời ICMP TTL exceeded nhưng vẫn chuyển tiếp gói. Một đường có load balancing cũng có thể làm chuỗi hop quan sát thay đổi.

Đối với TCP, các dấu hiệu phải được hiểu đúng:

| Quan sát tại nguồn | Ý nghĩa gần nhất | Chưa đủ để suy ra |
|---|---|---|
| Nhận SYN-ACK rồi ACK hoàn tất | TCP three-way handshake tới IP:port đó thành công | TLS, HTTP, dữ liệu ứng dụng đều tốt |
| Nhận RST khi kết nối | Có thực thể phản hồi từ chối/đặt lại kết nối | Chắc chắn chính tiến trình đích tạo RST; firewall/NAT cũng có thể trả RST |
| SYN truyền lại, không nhận phản hồi | Không hoàn tất handshake trong khoảng thử | Chắc chắn firewall chặn; cũng có thể route, host, loss, ACL hoặc chiều về |
| ICMP unreachable phù hợp với đích | Có chỉ báo về lỗi chuyển tiếp hoặc chính sách | Toàn bộ mạng sập; phải xem loại/mã ICMP và vị trí sinh |
| RTT tăng, retransmission xuất hiện | Có trễ/mất gói hoặc hành vi phía nhận cần phân tích | Xác định ngay link cụ thể gây lỗi nếu chỉ quan sát từ một đầu |

Khi có quyền vận hành, bắt một **mẫu nhỏ** ở hai đầu ranh giới, giới hạn host và port:

```bash
# Ở đầu phát/thiết bị phù hợp
sudo tcpdump -ni any -tttt -c 40 'host 203.0.113.20 and tcp port 443'
```

Nếu cần phân tích phía server, bắt gói tương ứng tại interface **đúng nơi lưu lượng đi vào**, ghi thời gian, IP nguồn/đích, port nguồn/đích và các TCP flag. Nhớ rằng NAT/proxy có thể **đổi địa chỉ và port**, vì vậy tuple ở hai phía không nhất thiết giống hệt nhau. Việc khớp cần dựa thêm vào thời gian, mapping NAT, session log hoặc request ID.

Ví dụ: nếu đầu gửi thấy `SYN` lặp lại, còn capture ở interface của đích **không thấy** `SYN` tại thời điểm đó, lỗi nằm trong đoạn chưa quan sát giữa hai điểm hoặc cách bắt gói chưa đúng. Nếu đích nhận `SYN` nhưng không phát `SYN-ACK`, tập trung kiểm tra firewall host, trạng thái listener, kernel và policy trên host. Nếu đích phát `SYN-ACK` nhưng nguồn không thấy, cần kiểm tra **đường phản hồi** và NAT/route bất đối xứng. Những kết luận này phải được kiểm chứng thêm, không gán đích danh thiết bị chỉ từ một capture.

### 3.3. Vùng trung gian: xác định proxy/gateway nhận gì và chuyển gì

Các thiết bị/dịch vụ trung gian có thể vừa là **đích của kết nối client** vừa là **máy khách của kết nối mới** tới backend. Đây là ranh giới rất dễ nhầm:

```text
Client --TCP/TLS--> Ingress / reverse proxy --TCP/(TLS)--> Backend
         Luồng 1                                Luồng 2
```

Một lần client hoàn tất TCP/TLS và nhận HTTP 504 từ gateway **không chứng minh** gateway kết nối được tới backend. Phải đo và đọc log ở cả **luồng 1** lẫn **luồng 2**.

Các câu hỏi thực hành:

1. Lưu lượng có thực sự vào gateway mong đợi? Log request đến từ IP/identity nào? Có request ID xuyên suốt không?
2. Gateway đã áp policy gì (ACL, WAF, authentication, rate limit)? Có response bị cache hoặc được sinh ngay ở gateway không?
3. Hostname, SNI, HTTP Host và route rule có dẫn tới upstream đúng không? Backend được chọn là node nào?
4. Gateway có mở kết nối tới upstream không? Cấu hình timeout, retry, circuit breaker, connection pool và health check là gì?
5. Log gateway nói `connect timeout`, `read timeout`, `connection refused` hay `upstream closed connection`? Những lỗi này diễn ra tại các giai đoạn khác nhau.

Một số mã trạng thái thường gặp:

| Mã/hiện tượng | Điều có thể quan sát | Nên kiểm tra tiếp |
|---|---|---|
| HTTP 407 | Proxy yêu cầu xác thực ở chặng proxy | Cấu hình và quyền sử dụng forward proxy, không nhầm thành lỗi ứng dụng đích |
| HTTP 502 | Gateway/proxy không có phản hồi hợp lệ từ upstream hoặc gặp lỗi giao tiếp tương ứng | Error log, connect/reset, TLS upstream, Host/SNI, backend chọn |
| HTTP 503 | Thành phần trả mã cho biết tạm thời không phục vụ yêu cầu | Health check, pool upstream, overload, maintenance, quota; xác định thành phần phát mã |
| HTTP 504 | Gateway/proxy hết thời gian chờ phản hồi upstream trong một giai đoạn | Kết nối gateway→backend, timeout, độ trễ xử lý, log và trace |
| TLS alert hoặc certificate error | Thất bại tại chặng TLS đang quan sát | Điểm TLS termination, SNI, chứng chỉ, CA và hostname ở chính chặng đó |

Mã HTTP có ý nghĩa chuẩn chung nhưng **cách gateway cấu hình để phát mã khác nhau**. Không coi `502 = backend chết` hay `504 = đường mạng lỗi` mà chưa đọc nguồn phát mã và thông tin upstream.

Để đo TLS ở cạnh client→gateway:

```bash
openssl s_client -connect api.example.net:443 \
  -servername api.example.net \
  -verify_hostname api.example.net \
  -verify_return_error -brief </dev/null
```

Tùy cài đặt OpenSSL, việc xác thực chứng chỉ phụ thuộc trust store của môi trường chạy; ghi rõ môi trường và lỗi xác thực. Nếu gateway kết thúc TLS rồi mở TLS tới backend, phải kiểm tra **TLS upstream bằng một phép thử riêng từ phía gateway**, đúng SNI và CA dự kiến. Không tắt xác minh TLS rồi coi hệ thống đã được sửa.

Đối với log, kết nối câu chuyện bằng **request ID**: mã trả ở client → access log của gateway → bản ghi chọn upstream → log ở backend. Cẩn thận với đồng hồ lệch, request ID thay đổi sau proxy, cơ chế retry tạo nhiều yêu cầu upstream, và trường hợp request bị chặn tại gateway nên không có log ở backend.

### 3.4. Vùng máy chủ: tách lỗi host, listener, ứng dụng và dependency

Đến được interface máy chủ chưa đồng nghĩa đến được ứng dụng. Kiểm tra từ gần ra xa:

1. Host có nhận packet đúng IP/port không? Route chiều về có phù hợp không?
2. Có tiến trình lắng nghe cổng mong đợi, trên đúng interface/address không?
3. Từ loopback, endpoint có đáp ứng không? Từ một máy **khác** cùng vùng mạng, endpoint có đáp ứng không?
4. Ứng dụng đã nhận request chưa? Phản hồi chậm ở xử lý nội bộ, database, queue, DNS outbound hay dependency?
5. Có dấu hiệu quá tải tài nguyên, lỗi file descriptor, backlog, connection pool hoặc restart đúng thời điểm lỗi không?

Trên host Linux chạy ứng dụng tại cổng 8080:

```bash
ip -br addr
ip route
ss -lntp '( sport = :8080 )'
curl -sS -i --connect-timeout 2 --max-time 8 \
  -H 'Host: api.example.net' http://127.0.0.1:8080/health
```

Nếu ứng dụng chỉ bind `127.0.0.1:8080`, thử loopback thành công nhưng kết nối từ gateway đến IP mạng của máy chủ có thể thất bại. Ngược lại, ứng dụng bind `0.0.0.0:8080` chỉ nói rằng có listener trên các IPv4 interface phù hợp, không đảm bảo firewall hoặc route cho phép truy cập từ xa.

Ở hệ thống dùng systemd, nếu bạn có quyền phù hợp:

```bash
systemctl status api-service --no-pager
journalctl -u api-service --since '2026-12-08 09:00:00' --until '2026-12-08 09:30:00' --no-pager
```

Tên `api-service` và khoảng thời gian chỉ là ví dụ; thay bằng service và thời điểm thực. Với container/Kubernetes, `127.0.0.1` là loopback của **network namespace** đang chạy lệnh: lệnh trong container/pod và lệnh trên host có thể đi qua các đường khác nhau. Phải ghi rõ nơi chạy thử và không suy luận từ kết quả trên namespace sai.

Nếu loopback trả 200 nhưng gọi từ gateway timeout, ưu tiên chặng host ingress, IP/port bind, network policy, route, NAT và firewall; nếu gateway kết nối TCP được nhưng request chậm, xem log/tracing xử lý và phụ thuộc của ứng dụng. HTTP 200 từ `/health` chỉ chứng minh endpoint đó trả lời trong điều kiện thử, không xác nhận mọi nghiệp vụ hoặc database đều khỏe.

## 4. Ma trận khoanh vùng: phép thử nào phân biệt được vùng nào?

| Triệu chứng và bằng chứng ban đầu | Phép thử phân biệt tiếp theo | Vùng ưu tiên nếu kết quả phù hợp |
|---|---|---|
| Một ứng dụng lỗi nhưng công cụ khác cùng máy chạy tốt | So sánh IP đích, proxy, SNI, cert trust, HTTP version, header của hai công cụ | Máy khách/ứng dụng |
| Từ VPN timeout, từ mạng ngoài chạy được | Ghi IP nguồn/đích, route, NAT, TCP SYN ở hai đầu; xem ACL theo mạng nguồn | Đường truyền hoặc policy trung gian |
| DNS nội bộ trả IP khác DNS công cộng | Xác minh thiết kế split DNS, IP **thực sự được dùng**, thử cố định IP đúng điều kiện | DNS/client/điều phối đích; IP khác chưa chắc sai |
| TCP/443 thành công, TLS handshake lỗi | Đọc lỗi chứng chỉ, SNI, CA, protocol và điểm TLS termination | TLS client hoặc thiết bị/host kết thúc TLS |
| TLS thành công, HTTP 403 từ WAF | Kiểm tra policy, rule ID, request ID, headers và nguồn phát mã | Trung gian L7, sau đó xét tính hợp lệ của policy |
| HTTP 504 từ gateway, request ID có upstream timeout | Thử gateway→upstream, xem log/backend/capture trong cùng khoảng | Kết nối/ứng dụng ở chặng trung gian→máy chủ |
| TCP tới backend bị refused và host không có listener | Kiểm tra tiến trình và bind address trên backend | Máy chủ/tiến trình |
| Loopback backend nhanh; từ gateway tới backend nhanh; toàn request vẫn chậm | So khớp request thực, thời gian gateway, body/headers, dependencies, tải | Có thể ở gateway hoặc luồng ứng dụng chưa được thử tương đương |

Điều quan trọng là **mỗi phép thử có khả năng loại bớt ít nhất một giả thuyết**. Nếu chạy lệnh mà không biết kết quả nào sẽ dẫn tới nhánh điều tra nào, hãy thiết kế lại phép thử.

## 5. Ca thực hành xuyên suốt: HTTP 504 chỉ xuất hiện từng lúc

### 5.1. Bối cảnh giả định

Hệ thống có kiến trúc:

```text
Văn phòng / VPN ----> gateway HTTPS 203.0.113.20:443
                             |
                             +----> backend A 10.30.0.11:8080
                             |
                             +----> backend B 10.30.0.12:8080
```

Người dùng tại văn phòng báo `GET /orders` đôi khi nhận HTTP 504 sau 5 giây. Người dùng ngoài VPN gần như không gặp lỗi. Các IP thuộc dải tài liệu ví dụ và private network; mọi log, số đo dưới đây là **dữ liệu giả định dùng để học cách suy luận**.

### 5.2. Thu bằng chứng có thứ tự

| Mốc | Điểm đo | Quan sát giả định | Kết luận có giới hạn |
|---|---|---|---|
| 09:10–09:12 ICT | Client VPN và client đối chứng | VPN lỗi 4/12 lần; ngoài VPN lỗi 0/12 lần | Có khác biệt theo nhóm nguồn hoặc cách phân phối yêu cầu; 12 mẫu còn ít |
| 09:13 ICT | Client VPN | DNS chọn `203.0.113.20` ở cả lượt tốt/lỗi; TCP và TLS kết nối thành công trên các lượt trả 504 | Các lượt lỗi vẫn đến được điểm TLS/HTTP gateway; giảm ưu tiên DNS/TCP/TLS client→gateway |
| 09:14 ICT | Client VPN | Một lượt trả `504` sau 5,03 giây, header `x-request-id: ex-204` | Có mã từ tầng HTTP; biết định danh để tra ngược |
| 09:14 ICT | Gateway | `ex-204` được route tới backend B, log `upstream connect timeout`; lượt tới A thành công | Khoanh vùng luồng gateway→B, chưa biết điểm rơi |
| 09:15 ICT | Gateway | TCP connect tới B:8080 timeout; tới A:8080 thành công | Khác biệt thuộc chặng/kết thúc tại B |
| 09:16 ICT | Capture phía gateway và phía B | Cả hai thấy SYN từ gateway đi vào B:8080; không thấy B phát SYN-ACK | Gói đã đến interface được bắt tại B; cần xem host stack, ingress policy và listener |
| 09:17 ICT | Backend B | Có listener trên `0.0.0.0:8080`; log firewall host ghi DROP đúng source của gateway, dest B:8080 và thời điểm SYN | Cùng request/tuple/thời gian ủng hộ mạnh kết luận firewall host B chặn kết nối |

**Kết luận sau chuỗi kiểm tra:** Đường client→gateway và TLS đã hoàn tất ở các lượt trả 504. Gateway chọn B nhưng không mở được TCP tới B. Việc SYN tới interface B, không có phản hồi và bản ghi firewall host B khớp tuple/thời điểm là bằng chứng mạnh về chính sách ingress trên B. Chỉ **sau khi** xác nhận rule tương ứng có hiệu lực mới gọi đó là nguyên nhân được xác nhận cho các lượt thử này.

Nếu log firewall không có hoặc capture ở B chưa đáng tin cậy, kết luận phải dừng ở **“chưa hoàn tất TCP đến B, cần điều tra tại host B hoặc đường về”**, không được tự đặt tên firewall.

### 5.3. Phân tách trước/sau khi khắc phục

Khi đội vận hành xác nhận đây là rule sai, mọi thay đổi phải tuân theo quy trình quản lý hệ thống. Phép thử xác minh gồm:

- Gateway kết nối TCP đến **cả A và B** ổn định trên nhiều lượt có timeout giới hạn.
- Backend B ghi nhận request thực, đáp ứng đúng HTTP, không chỉ mở cổng.
- Client VPN chạy lại cùng `GET /orders`, ghi IP đích, status, latency, tỷ lệ lỗi, request ID; đối chứng ngoài VPN vẫn hoạt động.
- Theo dõi trong khoảng đủ dài so với sự cố ban đầu; xác nhận không có 504 mới từ upstream B và không phát sinh lỗi ở upstream A.

Một lần trả 200 không đủ xác nhận lỗi gián đoạn đã hết.

## 6. Những trường hợp biên dễ nhầm vị trí lỗi

### 6.1. TCP kết nối được, nhưng server không nhận request HTTP

Có thể request bị chặn trước khi tới ứng dụng: TLS kết thúc tại gateway, WAF từ chối, proxy lỗi đọc body, Host/SNI không khớp, hoặc request được phục vụ từ cache. Cần xác minh điểm kết thúc của TCP/TLS và xem **access log của đúng thành phần**. Việc không thấy log ở backend chỉ có ý nghĩa khi biết log hoạt động và đã khớp thời gian/định danh.

### 6.2. Ping lỗi nhưng web vẫn bình thường

Một số hệ thống chặn ICMP echo hoặc không trả lời TTL-expired. Kiểm tra cổng và giao thức ứng dụng; không coi `tracert` có dấu sao là bằng chứng đường truyền bị ngắt ở hop đó.

### 6.3. Lúc thành công, lúc thất bại

Xác định mỗi lượt được đưa đến **IP nào, backend nào, stack IPv4/IPv6 nào, kết nối mới hay reused, proxy nào**. Hành vi theo node rất khác hành vi ngẫu nhiên toàn tuyến. Một mẫu đối chứng nên có timestamp và đủ lượt, nhưng giới hạn số request để tránh làm nặng hệ thống đang quá tải.

### 6.4. Backend chạy tốt trên loopback nhưng gateway timeout

Một endpoint `127.0.0.1` không kiểm tra đường ingress qua NIC hoặc network namespace. Kiểm tra listener bind address, host firewall, policy container, ingress, route chiều về và việc gateway kết nối tới đúng IP/port. Tránh chuyển ngay sang “backend lỗi ứng dụng” khi chưa xác minh TCP tới interface ngoài.

### 6.5. HTTPS bị lỗi chứng chỉ sau khi đổi proxy

Mỗi chặng TLS có chuỗi CA, SNI và hostname cần xác minh riêng. Nếu TLS interception được tổ chức triển khai hợp lệ, client có thể thấy chứng chỉ do proxy phát hành; phải đối chiếu cấu hình và chính sách tin cậy. **Không dùng `-k`/`--insecure` làm giải pháp**, vì nó vô hiệu xác minh chứng chỉ và làm thay đổi tính chất của phép thử.

### 6.6. Request đi qua NAT hoặc route bất đối xứng

Ở hai đầu đường truyền có thể thấy **IP/port nguồn khác nhau**. Cần log NAT mapping/flow hoặc dữ liệu từ thiết bị chuyển tiếp mới so khớp được kết nối. Nếu phía server trả SYN-ACK mà client không nhận, kiểm tra đường chiều về; không khẳng định server đã kết nối thành công chỉ vì nó gửi phản hồi.

### 6.7. QUIC/HTTP/3 hoặc giao thức không phải TCP

Các lệnh `nc` tới 443/TCP chỉ kiểm tra TCP; chúng không xác minh được UDP/443, QUIC hoặc phiên HTTP/3. Xác nhận giao thức client thực sự sử dụng và chọn công cụ/capture tương ứng, chẳng hạn xem thương lượng HTTP version trong `curl -v` hoặc trình duyệt. Nếu buộc phải chuyển sang HTTP/1.1 để cô lập, ghi rõ **đó là phép thử với giao thức khác**.

## 7. Mẫu nhật ký khoanh vùng có thể bàn giao

Kết luận khoa học cần **nguồn gốc bằng chứng**: ai đo, đo ở đâu, khi nào, lệnh gì, kết quả gốc và điều đã/chưa chứng minh. Ví dụ mẫu ghi:

```text
Incident: api-orders intermittent HTTP 504
Time: 2026-12-08T09:14:02+07:00 (UTC+07:00)
Request: GET https://api.example.net/orders
Client: vpn-client-17 | client IP: [đã ẩn]
Resolved/connected IP: 203.0.113.20:443
Proxy/VPN/HTTP: no forward proxy / VPN on / HTTP/1.1
Result: HTTP 504, 5.03 s, x-request-id=ex-204
Client evidence: DNS success, TCP success, TLS verified, HTTP gateway 504
Gateway log: ex-204 -> upstream 10.30.0.12:8080, connect timeout
Gateway test: TCP to B timeout; to A success
Backend B: SYN received; firewall DROP matches gateway source and port 8080
Assessment: failure isolated to gateway->backend B ingress policy
Next action: review exact rule, authorized correction, repeat both client tests
```

Cần giữ lại log gốc theo quyền truy cập của tổ chức, bảo vệ token, cookie, địa chỉ nhạy cảm và dữ liệu khách hàng. Thời gian của các máy phải được đồng bộ; nếu lệch giờ, ghi rõ độ lệch để không ghép sai các sự kiện. Khi ghi packet capture, giới hạn khoảng thời gian, giao thức và số gói cần thiết; bắt gói và xem log chỉ trên hệ thống có quyền vận hành.

Một mẫu ghi kết luận tốt gồm ba câu:

1. **Đã chứng minh:** “Yêu cầu `ex-204` hoàn tất TLS với gateway, gateway trả 504 và ghi upstream connect timeout tới B”.
2. **Chưa thể khẳng định:** “Các lần lỗi khác đều do cùng rule; cần thêm kết quả đồng nhất theo thời gian”.
3. **Kiểm tra kế tiếp:** “Đối chiếu rule DROP với các lượt mới và xác nhận phục hồi từ cả gateway lẫn client”.

## 8. Tự luyện tập

**Bài 1 — Chỉ một client bị lỗi.** Laptop A truy cập `https://portal.example.net` nhận lỗi proxy `407`; laptop B cùng Wi-Fi nhận HTTP 200. `curl` trên A với cấu hình proxy hiện tại cũng trả 407. Kết luận phù hợp nhất và thử gì tiếp?

**Đáp án gợi ý:** Đã đến một forward proxy có yêu cầu xác thực, vì vậy cần ưu tiên kiểm tra cấu hình proxy và quyền truy cập của A, phân biệt proxy được tổ chức yêu cầu với proxy cấu hình nhầm. Đối chiếu proxy URL, identity/session và log proxy, không kết luận Internet hoặc web server đích bị hỏng. Không tự ý bypass proxy đang được chính sách yêu cầu.

**Bài 2 — Client tới gateway tốt nhưng backend không nhận SYN.** Client nhận 504; log gateway là `connect timeout` tới `10.30.0.12:8080`; capture gateway cho thấy nhiều SYN nhưng capture tại backend B không thấy SYN. Đã xác định firewall nào chặn chưa?

**Đáp án gợi ý:** **Chưa.** Nếu capture đúng interface, đúng thời gian và bộ lọc, sự cố có thể nằm ở đoạn chuyển tiếp chưa quan sát giữa gateway và backend, bao gồm route/NAT/ACL; cũng có thể do sai điểm bắt gói. Xác minh đường thực, interface, mapping NAT rồi thu log/capture ở hai phía của điểm nghi vấn.

**Bài 3 — Loopback nhanh nhưng phía ngoài chậm.** `curl http://127.0.0.1:8080/health` trên host trả 200 sau 20 ms; `nc` từ gateway tới `10.30.0.12:8080` timeout. Vì sao chưa kết luận database của ứng dụng chậm?

**Đáp án gợi ý:** Phép thử từ gateway chưa qua TCP connect, tức chưa đến giai đoạn xử lý nghiệp vụ. Kiểm tra listener bind IP, interface, firewall host, policy mạng và route chiều về trước. Kết quả loopback chỉ chứng minh tiến trình có thể trả lời qua loopback.

**Bài 4 — 200 xen 504.** Gateway có hai backend, client không nhìn thấy tên backend. Bạn cần bổ sung trường nào để xác định có lỗi theo node?

**Đáp án gợi ý:** Ghi timestamp, request ID, HTTP status, thời gian, hostname và IP đích từ client; trên gateway tra request ID để lấy upstream address, upstream status, thời gian connect/response và retry. Nhóm lỗi theo upstream thay vì chỉ đếm mã HTTP toàn dịch vụ.

## 9. Checklist trước khi đóng sự cố

- [ ] Mô tả lỗi đủ rõ: người dùng, nguồn, đích, giao thức, tần suất, thời gian, ảnh hưởng.
- [ ] Có sơ đồ đường đi thực và biết nơi TCP/TLS/HTTP được kết thúc; phân biệt proxy/CDN/gateway/backend.
- [ ] Có kết quả từ máy gặp lỗi **và** trường hợp đối chứng tương đương.
- [ ] Biết client dùng DNS resolver, IP đích, route, proxy/VPN, IPv4/IPv6 và HTTP version nào.
- [ ] Đã kiểm tra đúng protocol/port; không suy ra lỗi TCP chỉ từ `ping` hoặc một hop `traceroute`.
- [ ] Nếu nghi mất gói, đã đối chiếu ở hai điểm đo và xét NAT/route chiều về.
- [ ] Nếu có gateway, đã nối được request ID, log ingress, upstream và log backend khi có thể.
- [ ] Nếu nghi backend, đã phân biệt listener, host firewall, HTTP app và dependency.
- [ ] Kết luận tách rõ bằng chứng, giả thuyết còn mở và phạm vi thời gian của phép thử.
- [ ] Thay đổi đã được xác nhận bằng số liệu trước/sau tại cả nhóm bị lỗi và đối chứng, nhất là lỗi gián đoạn.

Khả năng khoanh vùng không phụ thuộc vào số lượng lệnh đã chạy mà phụ thuộc vào việc **mỗi phép thử loại được hướng điều tra nào**. Khi đo nhất quán ở máy khách, đường truyền, trung gian và máy chủ, đội vận hành có thể chuyển giao sự cố đúng thành phần, bảo toàn dấu vết và sửa nguyên nhân được xác nhận thay vì thay đổi cấu hình theo cảm tính.
