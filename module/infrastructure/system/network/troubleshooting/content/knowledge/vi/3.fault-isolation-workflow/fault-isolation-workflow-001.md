# Chọn cách đi từ tầng thấp lên, tầng cao xuống hoặc chia đôi đường đi

## 1. Một sự cố, nhiều cách bắt đầu chẩn đoán

Trong vận hành mạng, câu “không vào được ứng dụng” có thể xuất phát từ Wi-Fi, cấu hình IP, định tuyến, DNS, bộ lọc truy cập, kết nối TCP, bắt tay TLS, proxy, HTTP hoặc chính ứng dụng. Nếu thử thay DNS, khởi động router hay điều chỉnh firewall ngay khi chưa có bằng chứng, ta có thể làm mất dấu vết và tạo thêm lỗi.

**Khoanh vùng sự cố (fault isolation)** là quá trình giảm dần số thành phần có thể gây lỗi bằng các phép kiểm tra có khả năng phân biệt giả thuyết. Ba chiến lược cơ bản của module **NETWORK_TROUBLESHOOTING** là:

1. **Từ tầng thấp lên (bottom-up):** kiểm tra nền tảng kết nối trước, sau đó đi dần đến giao thức và ứng dụng.
2. **Từ tầng cao xuống (top-down):** bắt đầu bằng hành vi ứng dụng thực sự bị lỗi, rồi phân rã ngược qua các phụ thuộc mạng.
3. **Chia đôi đường đi (divide-and-conquer):** chọn một điểm kiểm tra có giá trị phân tách lớn giữa nguồn và đích, hoặc giữa các nhóm tầng giao thức; dựa vào kết quả để thu hẹp phạm vi kiểm tra tiếp.

Cả ba cùng phục vụ một mục tiêu: **quan sát → lập giả thuyết → đo đạc → loại trừ hoặc xác nhận → thu hẹp vùng lỗi**. Không có chiến lược nào luôn đúng cho mọi sự cố.

### Sau bài này, bạn có thể

- Chọn và giải thích vì sao chọn bottom-up, top-down hoặc divide-and-conquer trong một tình huống cụ thể.
- Vẽ đường đi phụ thuộc từ thiết bị người dùng đến dịch vụ, xác định điểm kiểm chứng trung gian.
- Dùng các phép thử DNS, IP/routing, TCP, TLS và HTTP để xác định **bước nào đã hoạt động** và **bước nào còn chưa được chứng minh**.
- Tránh nhầm lẫn giữa mất phản hồi ICMP với mất khả năng truyền lưu lượng ứng dụng.
- Đưa ra kết luận có điều kiện và mẫu báo cáo có thể chuyển giao giữa các ca trực.

## 2. Trước khi chọn chiến lược: định nghĩa chính xác “lỗi”

Hãy tách **triệu chứng**, **phạm vi ảnh hưởng** và **bằng chứng** ngay từ đầu.

Ví dụ “VPN hỏng” là một nhận định quá sớm. Thay bằng:

> Từ 14:05–14:19 (UTC+7), 12 người dùng tại chi nhánh B truy cập https://app.example.com/health qua VPN bị timeout; cùng URL từ mạng tại trung tâm dữ liệu trả HTTP 200. Ping gateway ở chi nhánh thành công, kết nối TCP/443 từ chi nhánh tới IP dịch vụ đang được kiểm tra. Chưa xác định đoạn lỗi.

Một phiếu sự cố ban đầu nên trả lời được:

| Câu hỏi | Cần ghi nhận | Vì sao cần |
| --- | --- | --- |
| Lỗi gì? | Không phân giải tên, không kết nối được, TLS thất bại, HTTP 5xx, phản hồi chậm, tải không hết | Mỗi triệu chứng định hướng tầng kiểm tra khác nhau. |
| Ai bị ảnh hưởng? | Một thiết bị, một VLAN, một chi nhánh, tất cả người dùng hay chỉ một nhóm tài khoản | Tránh điều tra toàn hệ thống khi lỗi chỉ thuộc một phạm vi. |
| Ứng dụng nào? | Một hostname/URL hay mọi dịch vụ; có phụ thuộc proxy/VPN/CDN không | Xác định đích và đường đi thực sự. |
| Khi nào? | Thời điểm bắt đầu, thời lượng, múi giờ, tần suất, thay đổi vừa triển khai | Tìm tương quan với tải, sự kiện cấu hình, log. |
| Đối chứng nào? | Máy đang hoạt động bình thường, mạng khác, giao thức khác, cùng đích | Phép đo đối chứng giúp phân biệt giả thuyết. |
| Đo thế nào? | Nguồn/đích, giao thức/cổng, công cụ, số mẫu, điều kiện tải, thời gian đo | Giúp người khác lặp lại phép thử. |

**Phân biệt “không quan sát thấy lỗi” với “đã loại trừ nguyên nhân”.** Một lần ping thành công chỉ xác nhận phản hồi thăm dò tại thời điểm đó; nó không chứng minh DNS, TLS hoặc HTTP hoạt động.

Đường đi cũng không phải một chuỗi đơn giản trong mọi ứng dụng. Ví dụ một yêu cầu HTTPS có **nhánh phân giải DNS**, **nhánh kết nối dữ liệu**, và có thể qua **VPN, proxy, load balancer** hoặc các dịch vụ phía sau:

~~~mermaid
flowchart LR
    C["Máy khách"] --> D["DNS resolver"]
    D --> A["Trả địa chỉ IP"]
    A --> C
    C --> L["Wi-Fi/Ethernet, IP, gateway"]
    L --> N["LAN / VPN / Internet"]
    N --> P["Firewall / proxy / load balancer"]
    P --> H["TCP + TLS + HTTP"]
    H --> S["Ứng dụng / dịch vụ phụ thuộc"]
~~~

Sơ đồ trên chỉ thể hiện các **phụ thuộc logic**. DNS có thể chạy qua mạng khác hoặc dùng cache; TCP/TLS có thể được kết thúc ở reverse proxy; máy khách có thể chọn IPv6 thay vì IPv4; thiết bị đi và về có thể theo hai tuyến khác nhau. Do đó phải kiểm tra cả **đường thực tế** thay vì giả định tất cả yêu cầu đều đi đúng một lộ trình.

## 3. Ba chiến lược và khi nào nên chọn

| Chiến lược | Điểm khởi đầu | Phù hợp khi | Ưu điểm | Rủi ro nếu dùng máy móc |
| --- | --- | --- | --- | --- |
| **Bottom-up** | Link/Wi-Fi/NIC → IP/gateway → routing → DNS/TCP → TLS/HTTP | Nhiều ứng dụng cùng lỗi, thiết bị không có IP, mất mạng cục bộ, có dấu hiệu lỗi kết nối nền tảng | Tìm được lỗi hạ tầng sớm; từng bước có tiêu chí đạt/không đạt | Tốn thời gian kiểm tra tầng thấp khi chỉ một endpoint ứng dụng bị lỗi. |
| **Top-down** | Hành vi ứng dụng → HTTP/log → TLS/TCP → DNS/IP | Một URL/API hoặc chức năng lỗi, HTTP trả 4xx/5xx, giao diện chạy chậm nhưng mạng chung bình thường | Bám sát tác động người dùng, tận dụng log/request ID | Có thể mất công dò backend khi cả mạng truy cập đang có vấn đề. |
| **Divide-and-conquer** | Kiểm tra ranh giới giữa các miền hoặc tầng để phân nửa giả thuyết | Đường đi dài, nhiều đội quản lý, có điểm quan sát đáng tin cậy, cần cô lập phía client/mạng/server | Giảm số phép thử và giúp chuyển đúng đội xử lý | Dễ kết luận sai khi phép kiểm tra hai phía không tương đương hoặc đường đi bất đối xứng. |

### Quy tắc chọn nhanh

- **Không có link, thiếu địa chỉ IP, nhiều dịch vụ đồng loạt không hoạt động:** thường bắt đầu **bottom-up**.
- **Kết nối nền tảng tốt, chỉ một nghiệp vụ/URL chậm hoặc trả lỗi:** thường bắt đầu **top-down**.
- **Có nhiều chặng cần phân định trách nhiệm (LAN → firewall → VPN → proxy → server):** thường chọn **divide-and-conquer**, với một điểm kiểm chứng trung gian đáng tin cậy.
- **Chưa biết phạm vi:** làm một số phép thử định hướng chi phí thấp (nguồn/đích, gateway, phân giải tên, TCP port, HTTP endpoint) rồi chọn hướng có khả năng loại trừ nhiều giả thuyết nhất.

Chiến lược có thể **chuyển trong lúc điều tra**. Ví dụ top-down phát hiện TCP timeout; từ đó chuyển bottom-up trên thiết bị lỗi, hoặc chia đôi tại gateway VPN. Không cần giữ nguyên cách tiếp cận chỉ vì đã chọn ban đầu.

~~~mermaid
flowchart TD
    A["Ghi triệu chứng, phạm vi, thời gian và đối chứng"] --> B{"Có dấu hiệu mất kết nối nền tảng hay nhiều ứng dụng cùng lỗi?"}
    B -->|Có| C["Bắt đầu bottom-up"]
    B -->|Không| D{"Lỗi tập trung ở URL, chức năng hay phản hồi ứng dụng?"}
    D -->|Có| E["Bắt đầu top-down"]
    D -->|Chưa rõ| F["Chọn checkpoint phân chia đường đi"]
    C --> G["Thu bằng chứng, loại trừ giả thuyết"]
    E --> G
    F --> G
    G --> H{"Đã cô lập được miền lỗi?"}
    H -->|Chưa| I["Chọn phép thử phân biệt tiếp hoặc đổi chiến lược"]
    I --> G
    H -->|Rồi| J["Xác nhận bằng log/capture/counters và kiểm tra lại"]
~~~

## 4. Chiến lược bottom-up: kiểm tra nền tảng trước

Bottom-up đi từ kết nối vật lý và tầng liên kết lên các thành phần cần chúng hoạt động. Ý tưởng là: nếu một điều kiện tiên quyết đã thất bại, việc kiểm tra thành phần phụ thuộc ở trên có thể khó diễn giải.

### 4.1. Tầng truy cập và liên kết

Kiểm tra trước các dấu hiệu quan sát được, chẳng hạn:

- Thiết bị có nhận link Ethernet không? Cổng switch có bị down, errors, discards hay thay đổi tốc độ/duplex bất thường không?
- Với Wi-Fi: thiết bị có kết nối đúng SSID/VLAN? tín hiệu, retry, roaming, mức dùng kênh có thay đổi đúng thời điểm lỗi không?
- Lỗi xuất hiện trên một NIC hay mọi thiết bị cùng access point/switch? Có máy đối chứng cắm cùng mạng không?

Dùng thông tin tại máy khách, switch và AP khi có quyền truy cập. **Không suy lỗi từ một bộ đếm tăng đơn lẻ:** cần xem tỷ lệ, diễn biến theo thời gian và sự tương quan với triệu chứng.

Trên Windows PowerShell:

~~~powershell
Get-NetAdapter
Get-NetIPConfiguration
~~~

Trên Linux:

~~~bash
ip -br link
ip -br addr
~~~

Đây là lệnh đọc trạng thái, không tự thay đổi cấu hình. Khi Wi-Fi có liên kết nhưng giao tiếp chập chờn, cần tiếp tục đo gateway và so với máy dùng Ethernet, thay vì coi “connected” là bằng chứng mạng tốt.

### 4.2. Địa chỉ IP, gateway và định tuyến

Sau khi link hoạt động, xác minh **IP/prefix**, gateway mặc định và route được chọn:

~~~powershell
# Windows PowerShell
Get-NetIPConfiguration
Get-NetRoute
~~~

~~~bash
# Linux
ip -br addr
ip route
ip route get 198.51.100.40
~~~

Địa chỉ **198.51.100.40** là địa chỉ ví dụ trong dải dành cho tài liệu; hãy thay bằng IP đích thật được phép kiểm thử. Kiểm tra xem nguồn và gateway phù hợp với VLAN/VPN mong đợi không, route có chọn giao diện sai không, chính sách VPN có tạo đường đi khác dự kiến không.

Dùng ping để kiểm tra phản hồi ICMP tại các điểm được phép trả lời. Trên Windows:

~~~powershell
ping -n 20 192.0.2.1
ping -n 20 198.51.100.40
~~~

Trên Linux/macOS:

~~~bash
ping -c 20 192.0.2.1
ping -c 20 198.51.100.40
~~~

Với ví dụ trên, **192.0.2.1** là gateway minh họa. Ghi số gói gửi/nhận, RTT, thời điểm và điều kiện tải. Nếu gateway không trả ICMP, cần xác minh chính sách và thử bằng chứng khác: ARP/neighbor table, counters hoặc lưu lượng dịch vụ thực sự. **Gateway không ping được không đủ chứng minh gateway không chuyển tiếp gói.**

Khi kiểm tra đường đi qua nhiều router, có thể dùng:

~~~powershell
# Windows
tracert 198.51.100.40
~~~

~~~bash
# Linux (khi đã cài và có quyền)
traceroute 198.51.100.40
~~~

Traceroute sử dụng thăm dò TTL; dấu sao hoặc RTT của một hop chỉ thể hiện **phản hồi thăm dò**, không trực tiếp là tỷ lệ mất gói của lưu lượng ứng dụng. Router có thể giới hạn ICMP; đường đi của gói thăm dò có thể không khớp hoàn toàn với TCP/443 do ECMP, chính sách hoặc NAT.

### 4.3. DNS: phụ thuộc khác với đường dữ liệu

Một ứng dụng truy cập bằng **tên miền** cần kết quả phân giải tên phù hợp. Có thể kiểm tra sớm hoặc sau IP tùy triệu chứng; không nhất thiết cưỡng ép DNS vào thứ tự tầng OSI.

~~~powershell
# Windows PowerShell
Resolve-DnsName -Name app.example.com -Type A
Resolve-DnsName -Name app.example.com -Type AAAA
~~~

~~~bash
# Linux/macOS, nếu có dig
dig app.example.com A
dig app.example.com AAAA
~~~

So sánh máy bị lỗi và máy đối chứng: resolver đang dùng, kết quả A/AAAA, thời gian trả lời, TTL/cache, lỗi NXDOMAIN hoặc SERVFAIL, điều kiện VPN/split DNS. Một câu trả lời DNS đúng **không chứng minh TCP đến địa chỉ trả về hoạt động**; ngược lại ping IP thành công nhưng không tra được tên dẫn đến lỗi tại nhánh DNS. Với ứng dụng có CDN/load balancing, IP khác nhau giữa các điểm đo có thể là hành vi hợp lệ.

### 4.4. Kết nối TCP, TLS và yêu cầu HTTP

Kiểm tra TCP đúng **host và port** của dịch vụ:

~~~powershell
# Windows PowerShell
Test-NetConnection -ComputerName app.example.com -Port 443
~~~

~~~bash
# Linux/macOS, nếu có netcat
nc -vz -w 5 app.example.com 443
~~~

TCP connect thành công chứng minh có thể lập một kết nối TCP đến điểm cuối đó trong điều kiện thử; nó **không** xác nhận chứng chỉ TLS, HTTP, quyền truy cập ứng dụng hoặc thao tác nghiệp vụ đã thành công. TCP connect thất bại có thể do route, ACL, firewall, đích không lắng nghe, cân bằng tải hoặc chính sách bảo vệ.

Tiếp theo chạy yêu cầu HTTPS thật:

~~~bash
curl --connect-timeout 5 --max-time 15 -sS -o /dev/null \
  -w 'code=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

Trên Windows dùng **curl.exe** (để tránh alias ở PowerShell phiên bản cũ):

~~~powershell
curl.exe --connect-timeout 5 --max-time 15 -sS -o NUL -w "code=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n" https://app.example.com/health
~~~

Các trường thời gian của curl là **mốc tích lũy từ khi bắt đầu yêu cầu**. Ví dụ time_appconnect = 0,10 s và time_starttransfer = 1,20 s nghĩa là khoảng 1,10 s từ khi hoàn thành TLS đến byte đầu tiên, **không phải** cộng 0,10 + 1,20. Với kết nối tái sử dụng, proxy hoặc cache, một số mốc có thể không đại diện cho lần bắt tay mới. Luôn ghi mã HTTP và kiểm tra đúng URL có tác dụng nghiệp vụ mong đợi.

**Điều kiện dừng của bottom-up:** đã thấy điểm bắt đầu lỗi cụ thể, ví dụ link down → chưa có IP; IP/route ổn → không thể kết nối TCP tới một đích; TCP thành công → bắt tay TLS thất bại; TLS thành công → HTTP 503. Sau đó chuyển sang phép thử chi tiết **ở ngay ranh giới lỗi**, tránh kiểm tra lại mọi tầng một cách máy móc.

## 5. Chiến lược top-down: bắt đầu từ hành vi ứng dụng

Top-down phát huy hiệu quả khi **kết nối mạng chung có vẻ bình thường**, nhưng chỉ một ứng dụng, URL hoặc thao tác xảy ra lỗi. Bắt đầu với yêu cầu có thể tái hiện được và quan sát chuỗi xử lý của nó.

### 5.1. Ghi nhận biểu hiện ở tầng ứng dụng

Trả lời những câu hỏi cụ thể:

- Có nhận được **mã HTTP** không? 401/403 có thể liên quan xác thực/ủy quyền hoặc lớp bảo vệ, 404 có thể là route/tài nguyên, 429 có thể là giới hạn tốc độ, 502/503/504 có thể từ proxy/gateway/backend. Mã HTTP cho biết thành phần nào trả lời nếu có log và header tương ứng, **không tự chỉ ra root cause**.
- Lỗi ở bước **đăng nhập**, **gửi yêu cầu**, **chờ byte đầu tiên**, **truyền dữ liệu**, hay **hiển thị giao diện**?
- Có request ID/correlation ID hoặc mã lỗi từ ứng dụng không? Chỉ một tài khoản hoặc tenant bị lỗi không?
- Endpoint khác cùng hostname có hoạt động không? Từ máy đối chứng có tái hiện cùng yêu cầu, cùng quyền và payload không?

Ví dụ một API trả HTTP 503 cho một nhóm yêu cầu nhưng endpoint /health trả 200: không thể từ health check kết luận toàn bộ ứng dụng khỏe. Cần so trạng thái của **chức năng người dùng bị ảnh hưởng** và các phụ thuộc tương ứng.

### 5.2. Dùng thời gian từng giai đoạn và log

Tách các chặng:

| Quan sát | Điều cần kiểm tra tiếp |
| --- | --- |
| Không thể phân giải tên | Resolver, bản ghi, VPN split DNS, cache, chính sách DNS |
| DNS trả địa chỉ nhưng TCP timeout | Route, ACL/firewall, proxy, địa chỉ/vùng mạng đích, dịch vụ lắng nghe |
| TCP thành công, TLS thất bại | Chứng chỉ, SNI/hostname, trust chain, phiên bản/cipher, proxy/TLS termination, đồng hồ |
| TLS thành công, HTTP trả 502/503/504 | Proxy/gateway, upstream, pool backend, timeout, tài nguyên server, log |
| HTTP 200 nhưng thao tác chậm | TTFB, lượng dữ liệu, truy vấn DB, cache, tải máy, xử lý trình duyệt |
| Chỉ người dùng/tenant cụ thể lỗi | AuthN/AuthZ, cấu hình dữ liệu, policy, quota, backend mapping |

Ví dụ curl đo DNS = 0,012 s, TCP = 0,040 s, TLS = 0,090 s, TTFB = 1,260 s, total = 1,300 s. Đây là dữ liệu giả định cho thấy phần chờ sau kết nối đáng kiểm tra. Nếu log cùng request ID ghi truy vấn DB kéo dài 1,05 s, giả thuyết xử lý phía server mạnh hơn giả thuyết “độ trễ mạng cao”. Vẫn cần đối chiếu log gateway, tracing và trạng thái tải để xác nhận.

Nếu có quyền đọc log, ghép **thời gian cùng múi giờ**, **request ID**, **hostname/endpoint**, **mã trạng thái** và **latency**. Tránh kết luận từ một log đơn lẻ không cùng yêu cầu; nhiều lớp reverse proxy hoặc microservice có đồng hồ và mốc đo khác nhau.

### 5.3. Khi nào đi xuống các tầng thấp?

Đi xuống tầng mạng khi bằng chứng ứng dụng chỉ về **lỗi thiết lập/kết nối**:

- DNS lookup thất bại → kiểm tra chính sách và đường tới resolver.
- TCP connect timeout/retransmissions → kiểm tra IP route, ACL, kết nối trung gian, số liệu mạng.
- TLS alert hoặc lỗi chứng chỉ → kiểm tra SNI, chuỗi CA, phiên bản, nơi kết thúc TLS, thay đổi chứng chỉ.
- HTTP 5xx nhưng log backend không thấy request → kiểm tra ingress/load balancer và đường proxy → upstream.

**Không tự thêm tùy chọn bỏ xác minh chứng chỉ** chỉ để “thử cho qua”: kết quả đó thay đổi điều kiện kiểm thử và có thể che mất nguyên nhân thực sự. Nếu cần phân biệt lỗi DNS với đường TCP, có thể dùng tùy chọn curl \`--resolve\` với một IP đã xác minh và giữ nguyên hostname cho SNI/Host; phải ghi rõ đây là phép thử có kiểm soát vì có thể bỏ qua định tuyến theo DNS/CDN thường lệ.

## 6. Chiến lược divide-and-conquer: kiểm tra tại ranh giới có giá trị

Chiến lược chia đôi thường được giải thích bằng **tìm kiếm nhị phân**: thay vì thử mọi điểm từ đầu đến cuối, ta đo tại một mốc trung gian rồi chọn nửa còn khả nghi. Trong mạng thực tế, cần hiểu chính xác **đang chia cái gì**.

### 6.1. Chia theo nhóm tầng giao thức

Nếu trình duyệt báo “không kết nối được”, có thể đặt câu hỏi ở lớp giữa:

1. **TCP/443 tới đúng địa chỉ/hostname có kết nối thành công không?**
2. Nếu **không**, ưu tiên nhóm giả thuyết IP/routing/ACL/firewall/service listener, sau đó chọn một phép thử ranh giới tiếp.
3. Nếu **có**, ưu tiên TLS/HTTP/ứng dụng; chạy yêu cầu HTTPS và xem kết quả.
4. Nếu **TLS thất bại**, thử giải thích từ chứng chỉ/SNI/proxy; nếu **TLS thành công nhưng HTTP 5xx**, chuyển sang log gateway/backend.

Điểm chia là **một điều kiện quan sát được** (TCP connect thành công), không phải tuyên bố tuyệt đối rằng mọi thành phần “bên dưới tầng 4” đã hoàn hảo. Một kết nối TCP thành công không loại trừ lỗi thoáng qua, lỗi với payload lớn, đường đi của các luồng khác hoặc vấn đề MTU.

### 6.2. Chia theo đoạn đường mạng và miền quản lý

Giả sử đường kết nối:

~~~mermaid
flowchart LR
    C["Client chi nhánh"] --> G["Gateway LAN"]
    G --> F["Firewall chi nhánh"]
    F --> V["Đường VPN/WAN"]
    V --> P["Proxy tại DC"]
    P --> A["Ứng dụng"]
~~~

Các điểm kiểm tra có thể là gateway LAN, firewall, đầu xa VPN, proxy và server. Hãy ưu tiên mốc **nằm giữa hai miền quản lý**, có thể kiểm tra từ hai phía và có số liệu độc lập (flow log, interface counters, synthetic probe, tracing).

Một quy trình chia đôi khả thi:

1. **Chứng minh lỗi từ nguồn tới đích:** máy khách chi nhánh gửi yêu cầu HTTPS thật đến ứng dụng và ghi kết quả.
2. **Kiểm tra từ phía đích:** từ máy kiểm thử được phép đặt gần proxy/app, gửi **cùng yêu cầu** theo điều kiện tương đương. Nếu phía đích thành công nhưng nguồn thất bại, vùng khác biệt thường nằm trước điểm kiểm thử hoặc trong chính sự khác biệt cấu hình giữa hai điểm đo.
3. **Chọn ranh giới giữa:** so từ máy khách tới gateway/firewall và bộ đếm/flow tại đầu VPN; nếu có điểm thử chủ động tại phía xa VPN, kiểm tra cùng IP/cổng/URL để chia tiếp.
4. **Lặp lại có chủ đích:** mỗi bước nên loại trừ được một nhóm nguyên nhân rõ ràng. Dừng khi xác định được một miền đủ nhỏ để kiểm tra capture/log/counters.

Ví dụ:

| Điểm kiểm chứng | Kết quả ví dụ | Ý nghĩa tạm thời |
| --- | --- | --- |
| Client chi nhánh → app HTTPS | Timeout | Tái hiện lỗi |
| Synthetic agent tại DC → cùng app HTTPS | HTTP 200 | Phía DC **có thể** phục vụ yêu cầu trong điều kiện agent |
| Client → gateway LAN | Link/IP hợp lệ, trao đổi được | Loại trừ một số lỗi truy cập LAN cơ bản |
| Firewall chi nhánh → đầu xa VPN | Tunnel báo up, flow log không ghi nhận phiên TCP/443 mong đợi | Hướng điều tra là policy/route/điểm quan sát trước hoặc tại firewall |
| Trên máy khách: route tới IP ứng dụng | Chọn giao diện khác với VPN dự kiến | Có bằng chứng cụ thể cho giả thuyết sai đường định tuyến; cần xác nhận với packet trace/flow |

**Tunnel “up” không đủ chứng minh lưu lượng ứng dụng thực sự đi qua tunnel.** Tương tự, TCP/443 từ DC thành công không có nghĩa vấn đề nhất định nằm trên WAN: hai nguồn có thể dùng DNS, IP backend, ACL và đường ra khác nhau.

### 6.3. Điều kiện để chia đôi có giá trị

Chiến lược chỉ tiết kiệm thời gian khi phép thử trung gian có thể **phân loại** giả thuyết rõ ràng:

- Hai bên cùng đo đúng giao thức/cổng và cùng đích **hoặc** biết chính xác sự khác biệt cần kiểm soát.
- Có quyền quan sát thực sự ở ranh giới; biết thiết bị có trả lời probe không.
- Cùng cửa sổ thời gian sự cố, cùng loại yêu cầu, với nguồn/đích rõ ràng.
- Đường đi đủ ổn định để suy luận; nếu có ECMP, NAT, proxy hay asymmetric routing, cần kiểm tra từng luồng.
- Không giả định chỉ có một lỗi khi bằng chứng cho thấy nhiều thành phần cùng suy giảm.

**“Thử ping hop giữa” không phải chia đôi hợp lệ** nếu hop đó chặn ICMP. Traceroute/mtr cho biết dấu hiệu hỗ trợ, nhưng không tạo ra tính chất “nửa trước chắc chắn tốt/nửa sau chắc chắn xấu” của tìm kiếm nhị phân thuần túy.

## 7. Bảng quyết định cho từng loại triệu chứng

| Triệu chứng đầu vào | Ưu tiên ban đầu | Phép thử phân biệt đầu tiên | Bước đi tiếp theo theo kết quả |
| --- | --- | --- | --- |
| Máy vừa chuyển vị trí, không vào được dịch vụ nào | Bottom-up | Link, VLAN/SSID, IP, gateway | Nếu IP sai: kiểm tra cấp phát/cấu hình; nếu IP đúng: xác minh route và kết nối dịch vụ |
| Chỉ một URL trả HTTP 504, các URL khác bình thường | Top-down | Tái hiện đúng URL; xem status, TTFB, request ID/log gateway | Kiểm tra timeout upstream, pool backend, thời gian ứng dụng |
| Một chi nhánh không vào app, DC khác vẫn dùng được | Divide-and-conquer | So cùng yêu cầu từ chi nhánh và DC; đo tại ranh giới VPN/proxy | Thu hẹp miền LAN/VPN/WAN/ingress và chuyển sang log/capture tương ứng |
| Ping ngoài Internet thành công, trình duyệt báo lỗi chứng chỉ | Top-down | Xem lỗi TLS, hostname/SNI, chain và thời gian hệ thống | Kiểm tra cert, TLS proxy và endpoint; không thay DNS tùy tiện |
| Tất cả ứng dụng qua Wi-Fi chập chờn nhưng Ethernet bình thường | Bottom-up | Gateway RTT/loss cùng thời điểm; Wi-Fi retries/roaming | Tập trung tầng truy cập vô tuyến, đối chiếu tải AP |
| TCP/443 hoạt động từ LAN, không hoạt động qua VPN | Divide-and-conquer | So route, source IP, firewall/VPN flows, NAT và ACL | Chọn ranh giới có thể kiểm chứng giữa LAN/VPN/đích |
| Tải file chậm nhưng yêu cầu nhỏ nhanh | Chọn theo dữ liệu, thường top-down rồi chia đoạn | Thời gian kết nối vs truyền nội dung, throughput từng hướng, retransmissions | Xem congestion, MTU/PMTUD, server/disk, chính sách tốc độ |

Nếu không chắc chiến lược, hãy chọn phép thử **an toàn, đọc trạng thái và có khả năng thay đổi quyết định**. Không cần chạy toàn bộ danh sách công cụ mới được phép khoanh vùng.

## 8. Ví dụ xuyên suốt A — Không truy cập được gì sau khi đổi Wi-Fi

**Bối cảnh:** laptop đã chuyển từ Ethernet sang Wi-Fi, sau đó không truy cập được trang nội bộ, email và hệ thống chấm công. Một laptop khác dùng Ethernet bình thường.

**Lựa chọn:** **bottom-up**, vì lỗi xảy ra trên nhiều dịch vụ và gắn với thay đổi liên kết.

**Chuỗi đo giả định:**

1. Kiểm tra adapter: Wi-Fi kết nối SSID mong đợi nhưng nhận IP thuộc dải guest không có quyền tới mạng nội bộ.
2. So cấu hình IP/gateway/VLAN với máy kết nối Wi-Fi doanh nghiệp hoạt động; xác nhận laptop đang ở nhóm mạng khác.
3. Xem chính sách SSID/nhóm truy cập từ hệ thống quản trị có thẩm quyền; kiểm tra log xác thực và cấp VLAN.
4. Sau khi đội phụ trách sửa ánh xạ truy cập đúng quy trình, kiểm tra lại IP/route, mở TCP/443 và truy cập đúng các ứng dụng đã lỗi.

**Kết luận có chứng cứ:** cấu hình phân đoạn mạng của kết nối Wi-Fi không khớp nhu cầu truy cập nội bộ. Kết luận xuất phát từ IP/VLAN, chính sách và log, **không phải** do “ping không chạy nên Wi-Fi yếu”.

**Bài học về chọn hướng:** bắt đầu bằng curl HTTP ở đây có thể chỉ trả timeout trên tất cả ứng dụng. Kiểm tra link, IP và VLAN phân tách giả thuyết nhanh hơn.

## 9. Ví dụ xuyên suốt B — API chỉ chậm với một thao tác

**Bối cảnh:** người dùng báo thao tác tìm đơn hàng mất 2–3 giây, trong khi trang chủ và chức năng đăng nhập bình thường.

**Lựa chọn:** **top-down**, vì triệu chứng nằm ở một thao tác ứng dụng.

**Chuỗi đo giả định:**

1. Ghi chính xác endpoint tìm kiếm, dữ liệu đầu vào, request ID, thời điểm và phân vị latency từ phía ứng dụng.
2. Curl cùng endpoint cho số đo: DNS 0,010 s; TCP 0,042 s; TLS 0,096 s; TTFB 2,100 s; total 2,140 s.
3. Trace máy chủ theo cùng request ID cho thấy bước truy vấn cơ sở dữ liệu chiếm khoảng 1,85 s; HTTP 200 khi hoàn thành.
4. So cùng truy vấn ở thời điểm bình thường và phân tích DB query plan/tài nguyên theo quy trình của nhóm ứng dụng.

**Kết luận tạm thời:** độ trễ nằm chủ yếu ở giai đoạn phía ứng dụng chờ trả byte đầu tiên; dữ liệu trace liên kết triệu chứng với truy vấn. Kiểm tra IP/routing toàn bộ mạng từ đầu khó có thêm giá trị bằng kiểm tra đúng request.

**Chú ý:** TTFB cao không tự nó chứng minh DB chậm; ở tình huống này **trace ứng dụng** mới bổ sung bằng chứng xác nhận hướng điều tra.

## 10. Ví dụ xuyên suốt C — Chỉ chi nhánh B không mở được ứng dụng

**Bối cảnh:** chi nhánh A và DC truy cập hệ thống HTTPS được, chi nhánh B timeout từ 10:00. Chi nhánh B vẫn duyệt một số website công cộng.

**Lựa chọn:** **divide-and-conquer** ở ranh giới LAN → VPN → proxy, vì đường đi qua nhiều miền quản lý và phạm vi chỉ một chi nhánh.

**Chuỗi đo giả định:**

1. Từ máy chi nhánh B, yêu cầu đến đúng hostname/URL bị timeout trước khi hình thành TCP; từ máy tham chiếu chi nhánh A thành công. Cả hai dùng cùng IP dịch vụ sau khi kiểm tra DNS.
2. Xem route trên máy chi nhánh B: lưu lượng đến subnet dịch vụ theo hướng gateway VPN dự kiến; gateway cục bộ hoạt động với phép thử phù hợp.
3. Đối chiếu flow log phía firewall chi nhánh B và đầu xa VPN cho cùng thời gian, 5-tuple phù hợp (source IP, source port, destination IP, destination port, protocol); tính đến NAT nếu có.
4. Flow log firewall B ghi phiên vào, nhưng đầu xa VPN không quan sát được lưu lượng tương ứng; đồng thời bộ đếm tunnel cho thấy discard tăng theo chiều B → DC trong thời gian lỗi.
5. Đội mạng kiểm tra chính sách/MTU/tunnel theo thay đổi gần đây; dùng capture ở hai đầu theo quyền được cấp để xác nhận chính xác đoạn mất.

**Kết luận hợp lý tại bước 4:** bằng chứng ưu tiên miền VPN/đường truyền giữa hai đầu; chưa chỉ định chính xác thiết bị hay nguyên nhân trước khi đối chiếu capture, bộ đếm và cấu hình. Nếu chi nhánh B sử dụng NAT, cần ánh xạ địa chỉ và cổng để ghép đúng phiên.

**Bài học về chọn hướng:** chỉ ping một router trung gian và thấy “100% loss” không đủ giá trị để phân định trách nhiệm. Flow log cùng phiên và số liệu hai đầu là phép kiểm chứng có sức phân tách tốt hơn.

## 11. Làm sao biết đã khoanh vùng đủ hẹp?

“Đã tìm ra một dòng log” chưa đồng nghĩa với “đã xác định nguyên nhân gốc”. Cần phân biệt:

- **Triệu chứng:** điều người dùng trải nghiệm, chẳng hạn HTTP timeout.
- **Vùng lỗi (fault domain):** nơi bằng chứng chỉ tới, chẳng hạn đoạn giữa firewall chi nhánh và đầu xa VPN.
- **Cơ chế gây lỗi:** ví dụ ACL từ chối phiên, dịch vụ backend quá tải, lỗi route hoặc PMTUD.
- **Nguyên nhân gốc (root cause):** thay đổi hoặc điều kiện làm cơ chế đó xuất hiện, được xác minh qua dữ liệu và thử nghiệm/khôi phục có kiểm soát.

Mức bằng chứng thường đủ để **chuyển trách nhiệm điều tra** khi:

1. Có một phép thử tái hiện đáng tin cậy đúng triệu chứng.
2. Có một đối chứng hoặc phép thử tại ranh giới giúp phân biệt hai miền nguyên nhân.
3. Có log, counters, capture hoặc tracing chứng thực giả thuyết và cùng thời điểm.
4. Nêu rõ các điểm chưa chứng minh, người tiếp nhận và phép kiểm chứng kế tiếp.

Khi đã xác minh và được phép sửa, chỉ đổi **một biến có kiểm soát**, ghi thời điểm, đo lại đúng phép thử và so với baseline. Sự cố biến mất sau một lần restart **chưa tự chứng minh** restart là cách giải quyết bền vững hoặc nguyên nhân gốc.

### Những bẫy cần tránh

| Bẫy | Hậu quả | Cách sửa cách nghĩ |
| --- | --- | --- |
| “Ping tới Internet thành công nên không có lỗi mạng” | Bỏ qua tuyến đến ứng dụng, cổng TCP, DNS, VPN, TLS | Đo đúng host, port, giao thức và đường đi của ứng dụng |
| “Router trung gian không trả ICMP tức là router hỏng” | Quy nhầm lỗi do ICMP bị giới hạn hoặc chặn | Đo tại đích, xem hành vi chuyển tiếp và log/counters |
| “TCP connect thành công chứng tỏ HTTPS thành công” | Bỏ sót chứng chỉ, SNI, proxy, lỗi HTTP | Kiểm tra TLS và yêu cầu HTTP thực tế |
| “HTTP 200 ở /health chứng minh thao tác tìm kiếm khỏe” | Health check không kiểm thử phụ thuộc của chức năng | Kiểm thử đúng thao tác lỗi, cùng request và dữ liệu |
| “Từ DC chạy được tức lỗi 100% do WAN” | Hai điểm đo có thể khác DNS, ACL, VPN và backend | Giữ các điều kiện tương đương, ghi rõ mọi khác biệt |
| “Mtr loss ở hop 3 = mạng rơi gói 30%” | Thiết bị trung gian ưu tiên thấp ICMP | Xem đích và các hop sau; xác minh bằng giao thức ứng dụng |
| “Không có packet trên capture thì chắc chắn packet chưa được gửi” | Capture có thể đặt sai interface, sai filter, mất gói do tải | Xác nhận điểm bắt, bộ lọc, hướng, số liệu counter và đồng hồ |
| “Đổi DNS/MTU/firewall liên tiếp để thử” | Mất bằng chứng và có thể ảnh hưởng nhiều người | Một giả thuyết, một phép thử hoặc thay đổi được ghi nhận |

## 12. Thực hành tự lực: chọn chiến lược và vẽ phép thử phân biệt

### Bài tập 1 — Chọn cách khởi đầu

Với mỗi tình huống, chọn một chiến lược ưu tiên và một phép thử đầu tiên:

1. Sau khi chuyển qua switch mới, 18 máy không lấy được địa chỉ IP, không truy cập được cả các dịch vụ nội bộ.
2. Một endpoint checkout trả HTTP 502, endpoint catalog và auth trên cùng website vẫn hoạt động.
3. Người dùng trên mạng văn phòng truy cập ứng dụng bình thường, nhưng qua VPN từ xa không được; có log tại firewall và VPN gateway.
4. Lỗi được báo chung là “Internet chậm”, chưa rõ ứng dụng, nguồn, thời điểm, và không có số đo.

**Gợi ý giải:**

| Trường hợp | Chiến lược | Phép thử đầu tiên hữu ích |
| --- | --- | --- |
| 1 | Bottom-up | Link/VLAN, IP/DHCP lease và gateway; so máy trên switch cũ |
| 2 | Top-down | Tái hiện đúng yêu cầu checkout; xem HTTP 502, request ID, proxy/upstream log |
| 3 | Divide-and-conquer | Đo cùng hostname/port qua VPN và LAN; đối chiếu route và flow ở ranh giới VPN |
| 4 | Chưa chọn vội | Thu phạm vi và tạo baseline: đúng nguồn, đích, lúc lỗi, tác động; rồi chọn hướng |

### Bài tập 2 — Đọc bảng bằng chứng

Cho kết quả giả định:

| Phép thử | Kết quả |
| --- | --- |
| Phân giải app.example.com | Thành công, IP đúng như máy đối chứng |
| TCP tới app.example.com:443 | Thành công |
| TLS với app.example.com | Thành công |
| GET /orders/slow | HTTP 504 sau khoảng 30 s |
| GET /health | HTTP 200 sau 80 ms |
| Log API gateway của /orders/slow | Timeout khi gọi dịch vụ downstream |

**Câu hỏi:** tiếp tục đo tín hiệu Wi-Fi hay kiểm tra downstream service trước? Có thể nói “mạng hoàn toàn không có lỗi” không?

**Đáp án:** nên ưu tiên **top-down tại gateway/downstream**, vì cùng hostname thiết lập TCP/TLS và health check thành công; log cho biết yêu cầu cụ thể timeout ở bước gọi phụ thuộc. Tuy nhiên không thể loại trừ mọi lỗi mạng, nhất là **đường gateway → downstream**. Phép thử kế tiếp: đối chiếu request ID, timeout, connect/response timings và các phép đo giữa gateway với upstream/downstream.

### Bài tập 3 — Thiết kế checkpoint chia đôi

Hệ thống có đường: **client → gateway LAN → firewall chi nhánh → VPN → ingress DC → API**. Chỉ client tại chi nhánh bị timeout TCP/443 tới API. Bạn có thể đọc flow log firewall hai đầu và metric ingress, nhưng không được thay cấu hình.

Hãy đề xuất:

1. Điểm quan sát hoặc phép thử đầu tiên có thể phân biệt “lỗi trước firewall chi nhánh” với “lỗi sau firewall chi nhánh”.
2. Một bằng chứng bổ sung để phân biệt “VPN không vận chuyển phiên” với “ingress từ chối phiên”.
3. Một yếu tố có thể làm kết quả sai lệch khi ghép các log.

**Hướng giải:** kiểm tra flow log firewall chi nhánh theo cùng **thời gian và 5-tuple**, xem có phiên từ client đi đến thiết bị không và quyết định policy là gì. Nếu đã qua firewall, so với flow ở đầu xa VPN và metric/ingress log cùng phiên để biết nó tới DC hay bị từ chối sau đó. Cẩn thận **NAT làm đổi IP/port, bất đối xứng đường về, lệch đồng hồ, bộ lọc capture và log sampling**; phải chuẩn hóa các yếu tố này trước khi kết luận.

## 13. Mẫu ghi chép sự cố dùng được trong ca trực

~~~text
Tiêu đề / mã sự cố:
Triệu chứng người dùng và phạm vi ảnh hưởng:
Thời gian bắt đầu, kết thúc, múi giờ:
Nguồn / đích / hostname / IP / cổng / giao thức:
Đường kết nối: LAN, Wi-Fi, VPN, proxy, IPv4/IPv6:
Baseline và đối chứng:
Chiến lược khởi đầu: bottom-up / top-down / divide-and-conquer
Vì sao chọn chiến lược:
Giả thuyết đang kiểm chứng:
  H1:
  H2:
Phép thử 1 (thời điểm, điểm đo, công cụ, điều kiện, kết quả):
Phép thử 2 (thời điểm, điểm đo, công cụ, điều kiện, kết quả):
Ranh giới đã xác nhận hoạt động:
Ranh giới có bằng chứng bất thường:
Log / counters / capture / request ID liên quan:
Điều chưa chứng minh và rủi ro diễn giải:
Phép thử phân biệt kế tiếp:
Nhóm xử lý / người tiếp nhận:
Thay đổi đã được phê duyệt (nếu có), thời điểm:
Kết quả kiểm chứng sau thay đổi và mức tác động còn lại:
~~~

Một báo cáo tốt không chỉ ghi “đã chạy ping/traceroute” mà phải giải thích **vì sao phép thử đó loại trừ hoặc củng cố một giả thuyết**. Đặc biệt, cần tách sự thật quan sát được (“TCP tới cổng 443 timeout ở chi nhánh B”) khỏi suy đoán (“ISP chặn kết nối”).

## 14. Ghi nhớ

- **Bottom-up** thích hợp khi dấu hiệu cho thấy nền tảng kết nối đang hỏng hoặc nhiều dịch vụ cùng bị ảnh hưởng; đi qua link, IP, route, DNS, TCP rồi lên TLS/HTTP theo bằng chứng thực tế.
- **Top-down** thích hợp khi lỗi đặc thù ở API/website/chức năng; bắt đầu từ yêu cầu thật, mã lỗi, thời gian từng giai đoạn và log có request ID.
- **Divide-and-conquer** thích hợp khi có nhiều miền cần khoanh vùng; chọn checkpoint ở ranh giới có thể đo lường, so cùng phiên/đích/giao thức, rồi thu hẹp tiếp.

Chiến lược đúng là chiến lược tạo ra **phép đo phân biệt có giá trị nhất với chi phí và rủi ro thấp nhất** tại thời điểm đó. Khi dữ liệu mới xuất hiện, hãy đổi chiến lược nếu cần. Điểm kết thúc của chẩn đoán là một vùng lỗi đủ hẹp, giả thuyết có bằng chứng độc lập và bước xác minh rõ ràng — không phải một thay đổi cấu hình theo phỏng đoán.
