# Đường đi của một yêu cầu từ tiến trình nguồn đến dịch vụ đích

Một yêu cầu HTTPS nhìn từ ứng dụng có vẻ chỉ là thao tác `GET` hoặc `POST`, nhưng để nhận được phản hồi, nhiều thành phần phải phối hợp: tiến trình nguồn, bộ phân giải tên, ngăn xếp mạng của hệ điều hành, mạng nội bộ, gateway, thiết bị trung gian, điểm kết thúc TLS và tiến trình dịch vụ. Khi có lỗi, câu hỏi hữu ích nhất không phải là “nên đổi cấu hình nào?”, mà là **“yêu cầu đã đi được đến ranh giới nào, và bằng chứng nào xác nhận điều đó?”**

## Mục tiêu học tập

Sau bài này, người học có thể:

- Mô tả đường đi của một yêu cầu từ URL trong tiến trình nguồn tới tiến trình dịch vụ và đường phản hồi quay lại.
- Phân biệt vai trò của DNS, địa chỉ IP, cổng, định tuyến, ARP/Neighbor Discovery, TCP, TLS và HTTP; nhận biết chỗ một thiết bị trung gian tạo ra kết nối mới.
- Gắn triệu chứng với từng chặng, thu thập chứng cứ từ máy nguồn trước khi yêu cầu kiểm tra ở gateway, load balancer hoặc máy chủ.
- Dùng một chuỗi phép đo có kiểm soát để thu hẹp nguyên nhân thay vì suy đoán từ một lệnh `ping` hoặc một mã lỗi HTTP.

## 1. Một tình huống xuyên suốt

Giả sử tiến trình chạy trên máy Linux cần gọi API `https://api.example.test/v1/orders`. Hệ thống mẫu có các thành phần sau:

| Thành phần | Giá trị minh họa | Vai trò |
| --- | --- | --- |
| Máy khách | `192.168.10.25/24` | Chạy tiến trình gửi yêu cầu |
| DNS resolver | `192.168.10.53` | Trả lời truy vấn tên miền của máy khách |
| Default gateway | `192.168.10.1` | Chuyển gói đến mạng ngoài subnet của máy khách |
| Tên dịch vụ | `api.example.test` | Tên được ứng dụng dùng trong URL, SNI và HTTP Host |
| IP công bố của dịch vụ (VIP) | `203.0.113.10` | Điểm đến TCP/443 mà DNS có thể trả về |
| Load balancer / reverse proxy | Truy cập qua VIP trên | Có thể kết thúc TLS, định tuyến yêu cầu tới upstream |
| Backend | `10.20.0.15:8080` | Tiến trình xử lý nghiệp vụ ở mạng nội bộ |

**Lưu ý:** `.test` và `203.0.113.0/24` được dùng để minh họa, không phải dịch vụ Internet có thể truy cập. Các câu lệnh dưới đây chỉ chạy ra kết quả tương tự nếu bạn dựng môi trường thử nghiệm hoặc thay bằng tên/IP được phép kiểm tra. Ví dụ giả định một yêu cầu HTTP/1.1 mới, dùng IPv4, kết nối trực tiếp, không qua forward proxy, và có load balancer kết thúc TLS. Thực tế có thể dùng IPv6, kết nối tái sử dụng, HTTP/2, HTTP/3 hoặc nhiều proxy.

~~~mermaid
flowchart LR
    P["Tiến trình nguồn<br/>192.168.10.25"] -->|"1. Tra tên"| D["DNS resolver<br/>192.168.10.53"]
    D -->|"A: 203.0.113.10"| P
    P -->|"2. TCP, TLS, HTTP"| N["Ngăn xếp IP<br/>và NIC"]
    N --> L["LAN, gateway<br/>router / firewall"]
    L --> V["VIP 203.0.113.10:443<br/>Load balancer"]
    V -->|"3. Kết nối upstream"| B["Backend<br/>10.20.0.15:8080"]
~~~

Sơ đồ thể hiện **luồng logic**. Tra DNS là một hoặc nhiều giao dịch mạng riêng; TCP, TLS và HTTP của yêu cầu chính được truyền qua các chặng IP trong cùng đường đi. Nếu load balancer kết thúc TLS, nó nhận yêu cầu trên kết nối phía khách rồi có thể mở **một kết nối khác** tới backend. Phản hồi đi ngược qua những thành phần phù hợp với trạng thái định tuyến và phiên kết nối; đường đi IP thực tế có thể bất đối xứng.

## 2. Theo dấu yêu cầu qua từng ranh giới

### Bước 1 — Tiến trình xác định đích và chính sách kết nối

Từ URL `https://api.example.test/v1/orders`, thư viện HTTP có thể rút ra:

- **Scheme `https`**: dùng HTTP được bảo vệ bởi TLS; cổng mặc định là **443**.
- **Hostname `api.example.test`**: dùng để phân giải địa chỉ, gửi Server Name Indication (SNI) trong TLS và xác định HTTP authority/Host.
- **Path `/v1/orders`**: được gửi trong yêu cầu HTTP sau khi kết nối bảo mật sẵn sàng, không tham gia chọn tuyến IP.
- **Phương thức, header và body**: do ứng dụng tạo ra; có thể chứa xác thực, nội dung nghiệp vụ, mã theo dõi yêu cầu.

Ngay ở đây cần xác minh **tiến trình thực sự gọi tới đâu**: tên miền nào, scheme/cổng nào, forward proxy có được cấu hình không, có redirect không, và client có dùng kết nối đã mở từ trước không. Với HTTPS đi qua forward proxy, máy khách có thể kết nối TCP đến **proxy** rồi dùng `CONNECT` để tạo đường hầm tới tên đích. Khi ấy `remote_ip` của socket trên máy khách có thể là IP proxy, không phải VIP của dịch vụ.

Một lần “gọi API” cũng có thể sinh nhiều hoạt động: tra DNS, bắt tay, đổi hướng HTTP 3xx, thử lại sau timeout, hoặc gọi dịch vụ phụ. Đừng mặc định mỗi thao tác ứng dụng ứng với đúng một gói tin hay một kết nối.

### Bước 2 — Chuyển tên miền thành địa chỉ có thể kết nối

Ứng dụng hoặc thư viện gọi bộ phân giải của hệ điều hành (thường qua `getaddrinfo`) hoặc dùng bộ phân giải riêng. Quy trình có thể kiểm tra cache, file hosts, cấu hình phân giải tên, rồi hỏi DNS resolver. Bản ghi **A** cung cấp IPv4; **AAAA** cung cấp IPv6; **CNAME** có thể dẫn qua tên trung gian. DNS trả về địa chỉ và TTL theo chính sách của bản ghi/cơ chế cache, nhưng **không tạo kết nối TCP đến dịch vụ**.

Trong tình huống mẫu, kết quả được chọn là `203.0.113.10`. Một ứng dụng có thể nhận nhiều IP và thử các địa chỉ khác nhau. Máy có IPv4 và IPv6 cũng có thể áp dụng chiến lược kiểu *Happy Eyeballs* để giảm thời gian chờ khi một họ địa chỉ hoạt động kém.

Cần phân biệt các nguồn chứng cứ:

- `getent ahosts api.example.test` trên nhiều hệ Linux phản ánh cơ chế phân giải tên của hệ thống (bao gồm cấu hình NSS), gần với nhiều ứng dụng dùng thư viện hệ thống.
- `dig @192.168.10.53 api.example.test A` hỏi **trực tiếp một DNS server**; hữu ích để xem phản hồi DNS, nhưng không chứng minh ứng dụng đã dùng đúng server đó hoặc không có cache/hosts.
- Trình duyệt hay SDK có thể dùng DNS over HTTPS (DoH), DNS over TLS (DoT) hoặc bộ nhớ đệm riêng. Việc không thấy lưu lượng UDP/53 trên máy khách **không đủ để kết luận là không tra tên**.

**Ranh giới chẩn đoán:** nếu phân giải tên thất bại, yêu cầu chính có thể chưa tạo socket kết nối tới IP đích. Hãy xác nhận tên, loại bản ghi, resolver thực tế và sự khác biệt giữa các máy trước khi điều tra TCP/443.

### Bước 3 — Hệ điều hành chọn IP nguồn, cổng nguồn, tuyến và next hop

Sau khi đã có địa chỉ đích, tiến trình yêu cầu hệ điều hành mở socket. Với một kết nối TCP mới, kernel lựa chọn địa chỉ nguồn phù hợp với tuyến và thường cấp **cổng tạm thời (ephemeral port)**, chẳng hạn `53042`. Một luồng TCP được nhận diện bằng giao thức cùng bộ bốn địa chỉ/cổng:

~~~text
TCP 192.168.10.25:53042  →  203.0.113.10:443
    IP nguồn:cổng nguồn       IP đích:cổng đích
~~~

Kernel tra bảng định tuyến theo **IP đích**: đích cùng subnet có thể gửi trực tiếp; đích ngoài subnet thường gửi đến next hop như `192.168.10.1`. Trên Ethernet, máy cần tìm **địa chỉ MAC của next hop**, dùng ARP (IPv4) hoặc Neighbor Discovery (IPv6). Với đích ở xa, máy thường ARP cho **gateway**, không ARP cho IP public của dịch vụ.

Ví dụ trên Linux:

~~~bash
ip addr show
ip route get 203.0.113.10
ip neigh show
~~~

`ip route get` giúp thấy tuyến, interface và IP nguồn dự kiến trong network namespace đang chạy lệnh. Tuy nhiên tiến trình có thể ở container, namespace khác, dùng policy routing, VPN hoặc có socket bind vào địa chỉ/interface riêng; phải kiểm tra **trong đúng ngữ cảnh của tiến trình**. Kết quả bảng route chỉ cho biết quyết định dự kiến ở máy nguồn, chưa bảo đảm gateway hay các hop tiếp theo chuyển tiếp thành công.

### Bước 4 — Gói IP đi qua mạng và thiết bị trung gian

Máy nguồn đóng gói dữ liệu TCP vào gói IP rồi frame lớp liên kết và gửi qua card mạng (NIC). Switch chuyển frame trong LAN; gateway/router định tuyến gói theo IP đích, thay đổi header lớp liên kết ở từng hop và giảm TTL (IPv4) hoặc Hop Limit (IPv6). Đường đi có thể bao gồm VLAN, VPN, ACL, firewall, NAT, thiết bị chống DDoS và load balancer.

Một số điểm cần tách bạch:

| Thành phần | Nó có thể làm gì? | Bằng chứng cần tìm khi nghi lỗi |
| --- | --- | --- |
| NIC / switch / LAN | Truyền frame, lọc VLAN, học MAC | Trạng thái link, lỗi interface, ARP/neighbor, capture hai đầu |
| Router / gateway | Chọn next hop, áp dụng policy route | Route đúng chiều, route về, counter drop, traceroute có giới hạn |
| Firewall / ACL | Cho phép, chặn, từ chối hoặc theo dõi phiên | Policy hit, session log, drop/reset, địa chỉ nguồn sau NAT |
| NAT | Đổi IP/cổng của một hoặc hai phía và lưu ánh xạ | Bảng NAT, 5-tuple trước/sau dịch, thời hạn phiên |
| Load balancer | Chọn backend, health-check, có thể proxy L4/L7 | Listener, trạng thái pool, log lỗi upstream, IP đích thực tế |

NAT **không phải thành phần bắt buộc**. Khi có NAT, gói quan sát ở phía sau thiết bị có thể mang IP/cổng nguồn khác ban đầu; đối chiếu log phải theo cả hai phía của ánh xạ. Để phản hồi quay lại đúng socket, thiết bị stateful/NAT thường cần trạng thái phiên còn hợp lệ. Hai hướng đi và về không nhất thiết đi cùng chuỗi router.

MTU cũng có thể gây lỗi khó nhận ra: gói nhỏ qua được nhưng dữ liệu lớn bị treo khi Path MTU Discovery bị cản trở hoặc đường hầm làm giảm MTU hữu dụng. Tuy vậy, chỉ kết luận khi có dấu vết như retransmission, thông báo ICMP phù hợp hay thử nghiệm MTU có kiểm soát.

### Bước 5 — TCP thiết lập phiên tới điểm nhận

Ở kịch bản HTTP/1.1 trên TCP, máy khách phải thiết lập kết nối đến VIP cổng 443:

~~~text
Client                              VIP / TLS endpoint
  SYN (seq=x)           --------->
                        <---------  SYN, ACK (seq=y, ack=x+1)
  ACK (ack=y+1)         --------->
                  Kết nối TCP đã thiết lập
~~~

Ba bước này chứng minh **hai đầu TCP đã có thể trao đổi gói để mở phiên tại thời điểm đó**. Nó chưa chứng minh chứng chỉ TLS hợp lệ, URL đúng, backend khỏe hay nghiệp vụ thành công. TCP còn có retransmission, điều khiển luồng, điều khiển nghẽn và đóng kết nối. Cổng nguồn `53042` chỉ là ví dụ; cổng thực tế có thể khác.

Khi sự cố xảy ra, phân biệt:

- **SYN lặp lại, không có SYN-ACK**: có thể mất gói, bị lọc, sai route/route về, đích không đáp hoặc capture chưa thấy chiều về. Không tự quy ngay cho firewall.
- **Nhận RST**: một endpoint hoặc thiết bị trung gian chủ động từ chối/đóng phiên. Cần xem ai gửi RST và ở thời điểm nào.
- **Bắt tay thành công rồi đứng**: vấn đề có thể ở TLS, ứng dụng, dữ liệu truyền, MTU hoặc trung gian; cần xem gói tiếp theo.

`ping` thường dùng ICMP, còn dịch vụ này cần TCP/443. Ping thành công không chứng minh TCP/443 hoạt động; ping thất bại cũng không chứng minh HTTPS hỏng vì ICMP có thể bị chặn.

### Bước 6 — TLS xác thực đích và thương lượng bảo mật

Sau khi TCP sẵn sàng, phía khách bắt tay TLS với endpoint đang phục vụ cổng 443. ClientHello thường mang **SNI** (`api.example.test`) và danh sách giao thức ứng dụng hỗ trợ qua **ALPN** (ví dụ `http/1.1`, `h2`). Server trả thông tin bắt tay và chứng chỉ; phía khách kiểm tra chuỗi tin cậy, thời hạn, tên phù hợp với hostname, cùng các yêu cầu chính sách TLS. Hai bên thiết lập khóa để mã hóa lưu lượng ứng dụng.

Với TLS 1.3, thứ tự bản tin khác TLS 1.2; session resumption có thể làm ngắn bắt tay. Vì vậy không nên xem một mẫu số lượng gói là bắt buộc trong mọi kết nối. Nếu có reverse proxy kết thúc TLS ở VIP, chứng chỉ mà client kiểm tra thuộc endpoint đó; đoạn từ proxy tới backend có thể dùng HTTP hoặc một **phiên TLS độc lập**, tùy kiến trúc.

Lỗi ở giai đoạn này thường thể hiện dưới dạng không thương lượng được phiên bản/cipher, chứng chỉ hết hạn, thiếu CA tin cậy, tên không khớp, SNI sai hoặc bị thiết bị trung gian ngắt. Tắt xác minh chứng chỉ để “chữa lỗi” sẽ che mất nguyên nhân và làm giảm bảo mật. Cần kiểm tra chính xác hostname, SNI, chứng chỉ và thời điểm lỗi.

### Bước 7 — HTTP đến reverse proxy, rồi tới tiến trình dịch vụ

Sau khi TLS sẵn sàng, client gửi yêu cầu HTTP đã mã hóa, ví dụ:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
X-Request-ID: diag-20261208-001

~~~

Ở cấu hình ví dụ, load balancer/reverse proxy nhận và giải mã HTTPS, đối chiếu hostname/path với rule định tuyến, chọn upstream `10.20.0.15:8080`, rồi chuyển yêu cầu qua kết nối riêng. Backend nhận ở socket của nó, đưa request đến HTTP server và handler ứng dụng. Handler có thể gọi database, cache hay dịch vụ khác trước khi tạo phản hồi.

Điểm cần nhận diện là **có thể tồn tại hai kết nối, hai IP đích và hai miền lỗi**:

| Chặng | Kết nối ví dụ | Nếu lỗi, kiểm tra |
| --- | --- | --- |
| Client → VIP | `192.168.10.25:53042 → 203.0.113.10:443` (TCP/TLS) | DNS, route, firewall, TCP, TLS, listener |
| Proxy → backend | `IP_proxy:cổng_tạm → 10.20.0.15:8080` | Pool/health-check, route nội bộ, cổng backend, timeout upstream |

HTTP status chỉ có nghĩa khi biết **ai trả mã đó**. `401` có thể đến từ lớp xác thực; `403` có thể từ proxy, WAF hoặc ứng dụng; `502` thường gợi ý gateway/proxy không nhận được phản hồi upstream hợp lệ; `503` có thể do quá tải/không có backend khả dụng; `504` thường là gateway/proxy hết thời gian chờ upstream. Nhưng phải dùng log, request ID và cấu hình thực tế để xác nhận thay vì suy luận chỉ từ mã.

### Bước 8 — Phản hồi trở về đúng socket nguồn

Backend tạo status, header và body. Nếu qua reverse proxy, proxy nhận phản hồi upstream, có thể chỉnh header, nén, cache hoặc ghi log, rồi mã hóa phản hồi TLS và gửi về client. Router tiếp tục chuyển gói theo route chiều về; NAT stateful nếu có sẽ áp dụng ánh xạ ngược. Kernel máy khách ghép các segment TCP thành luồng byte, thư viện TLS giải mã, thư viện HTTP phân tích nội dung và trả kết quả cho tiến trình.

Tiến trình cuối cùng có thể gặp lỗi **sau khi đã nhận HTTP 200**, chẳng hạn JSON sai schema, body bị cắt hoặc không khớp điều kiện nghiệp vụ. Vì vậy “nhận được 200” chỉ xác nhận một phần đường đi thành công; cần đối chiếu yêu cầu, nội dung phản hồi và log phía dịch vụ nếu mục tiêu là kiểm chứng nghiệp vụ.

## 3. Quan sát từng chặng bằng chứng cứ

Trước khi chạy lệnh, ghi lại **thời điểm có múi giờ, máy/namespace nguồn, URL và cổng, phương thức, dấu hiệu lỗi, mạng/VPN đang dùng, proxy, kết quả IPv4 và IPv6, request ID nếu có**. Khi đo, ưu tiên cùng một nguồn và cùng điều kiện với tiến trình gặp lỗi. Lệnh kiểm tra từ laptop quản trị không luôn đại diện cho pod, container hoặc máy chủ đang lỗi.

### 3.1. Kiểm tra tên và tuyến tại máy nguồn

~~~bash
# Linux: tên được phân giải theo cơ chế hệ thống (nếu ứng dụng dùng cơ chế đó)
getent ahosts api.example.test

# Hỏi trực tiếp DNS resolver trong ví dụ; xem answer, status, TTL
dig @192.168.10.53 api.example.test A
dig @192.168.10.53 api.example.test AAAA

# Nếu đã biết IP đích, xem kernel định gửi qua giao diện/next hop nào
ip route get 203.0.113.10
ip neigh show
~~~

Nếu hệ thống chọn IPv6, phải xem route và chính sách IPv6 thay vì chỉ kiểm tra `203.0.113.10`. `dig` có thể trả đúng trong khi ứng dụng vẫn lỗi vì hosts, cache, proxy, DNS riêng hoặc khác network namespace. Khi nghi DNS, nên so **IP mà tiến trình thực sự kết nối** với kết quả tra tên đã đo.

Trên Windows PowerShell, các phép thử gần tương ứng là:

~~~powershell
Resolve-DnsName api.example.test -Type A -Server 192.168.10.53
Test-NetConnection api.example.test -Port 443 -InformationLevel Detailed
route print
~~~

`Test-NetConnection -Port 443` kiểm tra khả năng mở **TCP**, không kiểm tra TLS, HTTP hay tính đúng đắn của API. Trong PowerShell 5.1, `curl` có thể là alias; khi cần chương trình curl thực, hãy gọi `curl.exe`.

### 3.2. Đo DNS, TCP, TLS và thời điểm có byte HTTP đầu tiên

Trên Linux, một phép đo cơ bản:

~~~bash
curl -sS -v -o /dev/null \
  -w 'dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s code=%{http_code} remote=%{remote_ip}\n' \
  https://api.example.test/v1/orders
~~~

Cần hiểu rằng các mốc `time_*` là **thời gian tích lũy từ lúc bắt đầu yêu cầu**, không phải thời gian độc lập của mỗi tầng. Giả sử kết quả mô phỏng:

~~~text
dns=0.021s tcp=0.045s tls=0.080s ttfb=0.220s total=0.235s code=200 remote=203.0.113.10
~~~

Diễn giải:

| Khoảng | Cách tính | Ý nghĩa gần đúng |
| --- | --- | --- |
| Phân giải tên | `0.021 s` | Thời gian tra tên theo phép đo của curl |
| Từ hết DNS đến TCP connect | `0.045 − 0.021 = 0.024 s` | Phần thiết lập kết nối sau tra tên |
| Từ TCP connect đến xong TLS | `0.080 − 0.045 = 0.035 s` | Phần bắt tay TLS |
| Từ xong TLS đến byte phản hồi đầu tiên | `0.220 − 0.080 = 0.140 s` | Bao gồm truyền yêu cầu, xử lý proxy/backend và độ trễ mạng |
| Từ byte đầu tới xong phản hồi | `0.235 − 0.220 = 0.015 s` | Phần nhận nội dung còn lại |

Các số chỉ minh họa, không phải ngưỡng chuẩn. Kết nối được tái sử dụng, DNS cache, proxy, redirect và HTTP/2 có thể khiến một số mốc bằng 0 hoặc khó gán cho đúng một chặng. `ttfb` cao **không tự chứng minh backend chậm** vì còn bao gồm proxy, hàng đợi và mạng. `http_code=000` thường có nghĩa curl chưa nhận được mã HTTP, không phải HTTP status 000 do server trả.

Để kiểm tra riêng giả thuyết **DNS trả IP sai** nhưng vẫn dùng đúng hostname cho HTTP Host và SNI:

~~~bash
curl -v --resolve api.example.test:443:203.0.113.10 \
  https://api.example.test/v1/orders
~~~

`--resolve` gán địa chỉ cho đúng cặp host/cổng trong thử nghiệm curl, không làm chứng chỉ của IP tự nhiên hợp lệ. Chỉ dùng IP đã xác minh thuộc dịch vụ được phép kiểm tra; **giữ xác minh TLS** để biết endpoint có phục vụ đúng tên hay không.

### 3.3. Xác định chặng bắt tay và xem gói tin

Nếu DNS đúng mà `connect` timeout, cần tìm xem SYN rời máy chưa, có SYN-ACK trở lại không, và tuyến chiều về có hợp lệ không.

~~~bash
# Quan sát kết nối TCP đang có (quyền xem tên tiến trình có thể bị hạn chế)
ss -tnp

# Quan sát lưu lượng thử nghiệm tới VIP; cần quyền capture
sudo tcpdump -nn -i any 'host 203.0.113.10 and tcp port 443'
~~~

Trong capture, nhìn theo trật tự **SYN → SYN-ACK → ACK → dữ liệu TLS → phản hồi**. Nếu chỉ thấy SYN đi mà không có trả lời, tiếp tục kiểm chứng ở gateway/firewall/VIP và kiểm tra chiều về. Nếu đã thấy trao đổi TLS, không cần quay lại kết luận “DNS không hoạt động” cho **chính kết nối ấy**. TLS mã hóa nội dung HTTP, nên tcpdump thông thường không hiển thị path hoặc body HTTPS. Chỉ thu thập gói trên hệ thống bạn có quyền kiểm tra, với phạm vi và thời lượng vừa đủ.

`traceroute` hoặc `tracert` có thể cho manh mối về các router trung gian, nhưng hop không trả lời ICMP không đồng nghĩa lưu lượng ứng dụng bị chặn ở hop đó. Cân nhắc lọc theo giao thức/port tương ứng và đối chiếu log thiết bị thay vì chỉ nhìn dấu `*`.

### 3.4. Kiểm tra TLS, HTTP và dấu vết qua proxy

~~~bash
# Kiểm tra TLS theo hostname (không bỏ qua xác minh certificate/hostname)
openssl s_client -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test -verify_return_error -brief

# In chi tiết kết nối, chứng chỉ, redirect/header, mã HTTP nếu có
curl -v -i https://api.example.test/v1/orders
~~~

Lưu ý đầu ra OpenSSL phụ thuộc phiên bản và kho CA trên máy kiểm tra. Với `curl -v`, xem dòng chỉ IP thực sự được thử, proxy được dùng, protocol được thương lượng, kết quả TLS và status HTTP. Nếu HTTP đã tới proxy, thu thập **request ID / trace ID** và đối chiếu access log của proxy với log backend theo mốc thời gian. Nên ghi rõ log của hệ thống nào, địa chỉ nguồn nhìn thấy ở đó, upstream được chọn, thời gian upstream và lý do trả mã lỗi.

## 4. Từ triệu chứng đến giả thuyết có thể kiểm chứng

| Quan sát ban đầu | Chặng ưu tiên điều tra | Bước kiểm chứng tiếp theo |
| --- | --- | --- |
| `Could not resolve host`, không có IP đích | Tên miền, resolver, hosts/cache | So `getent` với `dig`, xem cấu hình DNS và log resolver |
| `curl` báo timeout trước khi TCP kết nối | Route, firewall, VIP, đường về | `ip route get`, capture SYN/SYN-ACK ở hai điểm, log thiết bị |
| Bị `Connection refused` hoặc thấy RST khi connect | Listener đích hoặc thiết bị gửi RST | Xác định IP/MAC gửi reset, kiểm tra listener và rule từ chối |
| TCP thiết lập xong, TLS báo hostname/certificate error | Endpoint TLS, SNI, chain tin cậy | Kiểm tra hostname, ALPN/SNI, SAN, thời hạn, CA và cấu hình TLS |
| HTTP `502`/`503`/`504` từ gateway | Proxy, pool, upstream và timeout | Dùng request ID, proxy log, trạng thái backend, thử từ mạng proxy |
| Máy này lỗi, máy khác thành công | DNS kết quả khác, IPv4/IPv6, proxy, nguồn/route/policy | So IP đích thực, IP nguồn, proxy, namespace, DNS và đường mạng |
| Request nhỏ thành công, payload lớn bị treo | MTU/PMTUD, tải, timeout, xử lý body | So kích thước, capture retransmission/ICMP, thời gian từng chặng |
| HTTP `200` nhưng chương trình vẫn báo lỗi | Dữ liệu trả về, schema, mã ứng dụng | Đối chiếu body, content-type, request ID và log handler |

Đây là **bảng ưu tiên điều tra**, không phải bảng kết luận. Ví dụ RST có thể đến từ server hoặc một firewall trên đường; cần quan sát nguồn phát và tình huống. Cùng một thông báo timeout có thể xuất phát từ timeout TCP, TLS, proxy hoặc deadline của ứng dụng.

## 5. Bài thực hành: khoanh vùng mà không đổi cấu hình

Đề bài: cùng một API dùng được từ máy A nhưng gọi từ máy B bị lỗi. Người vận hành không được sửa DNS, mở firewall hoặc đổi certificate trước khi chỉ ra chứng cứ. Làm lần lượt:

1. **Tái hiện và đóng khung:** ghi URL, thời gian, hệ điều hành/container, proxy/VPN, lệnh `curl -v`, lỗi đầy đủ, timeout đã đặt và request ID. Dùng cùng hostname, port và phương thức cho hai máy.
2. **So tên và IP:** lấy kết quả phân giải trên A/B, kiểm tra cả A lẫn AAAA, đối chiếu IP mà kết nối thực sự chọn. Nếu khác nhau, thử `--resolve` với IP được phép kiểm tra để cô lập ảnh hưởng phân giải tên.
3. **So tuyến và TCP:** lấy IP nguồn/tuyến trên A/B, thử connect cổng 443, xem capture. Chỉ chuyển sang kiểm tra TLS khi đã thấy TCP handshake thành công trên kết nối đang xét.
4. **So TLS và HTTP:** xác minh SNI/certificate, protocol và status; nếu có mã lỗi upstream, đối chiếu log proxy/backend theo request ID.
5. **Viết kết luận có thể phản bác:** nêu dữ kiện, điểm cuối cùng đã thành công, điểm đầu tiên thất bại, giả thuyết và một phép thử phân biệt giả thuyết đó với khả năng khác.

Ba ví dụ kết luận có cấu trúc:

> **Tình huống A:** Máy B nhận `Could not resolve host`; truy vấn tới resolver cấu hình của B trả `SERVFAIL`, trong khi máy A nhận bản ghi A hợp lệ. **Đã xác nhận** lỗi ở nhánh phân giải tên của B; bước tiếp theo là kiểm tra resolver/đường tới resolver, chưa có bằng chứng lỗi TCP hay backend.
>
> **Tình huống B:** B phân giải đúng VIP; capture trên B thấy SYN lặp lại, không có SYN-ACK; A bắt tay TCP được. **Đã xác nhận** chỗ thất bại trước khi TCP thiết lập. Cần đối chiếu capture/log trên gateway và VIP để phân biệt gói đi không tới, phản hồi đi không về hoặc thiết bị chặn.
>
> **Tình huống C:** B bắt tay TCP được nhưng TLS báo hostname không khớp; cùng IP/vùng kết nối, A nhận chứng chỉ đúng. **Đã xác nhận** lỗi ở xác minh định danh TLS của kết nối B. So SNI, hostname thực gọi, proxy can thiệp và chứng chỉ được gửi; không dùng `-k` làm giải pháp.

### Mẫu ghi biên bản ngắn

~~~text
Thời điểm/múi giờ:
Tiến trình và nơi chạy (host/container/namespace):
URL, phương thức, cổng, proxy/VPN:
IP DNS trả / IP thực sự kết nối / IP nguồn:
Tuyến, next hop, trạng thái TCP:
TLS (SNI, certificate, ALPN) / HTTP status:
Request ID, log liên quan:
Ranh giới cuối cùng đã chứng minh hoạt động:
Ranh giới đầu tiên chưa chứng minh hoạt động:
Giả thuyết, phép thử phân biệt, kết quả:
~~~

## 6. Những ngoại lệ cần nhớ khi áp dụng

- **HTTP/2** có thể ghép nhiều request trên một kết nối TCP/TLS; một request chậm không đồng nghĩa phải có TCP handshake mới. **HTTP/3** dùng QUIC trên UDP (thường UDP/443), nên không có ba bước bắt tay TCP trong đường đó.
- **Kết nối giữ lâu, connection pool, TLS resumption, cache DNS và cache HTTP** có thể bỏ qua hoặc rút ngắn một số chặng trong lần gọi tiếp theo. Muốn khảo sát kết nối mới cần thiết kế phép đo phù hợp.
- **DNS trả nhiều địa chỉ** và cơ chế thử lại/failover có thể khiến các lần gọi giống nhau đi tới những backend hoặc vùng mạng khác nhau. Đừng chỉ nhìn một đáp án DNS rồi kết luận đích thực tế.
- **Proxy, service mesh, ingress, container networking và VPN** có thể thêm hop hoặc thay IP nguồn/đích. Một log tại backend có thể chỉ thấy IP của proxy; cần liên kết trace và log ở từng ranh giới.
- **Mã HTTP và độ trễ không nói hết nguyên nhân**. Dấu hiệu ở tầng trên có thể bắt nguồn từ tầng dưới, nhưng phải có chứng cứ đo được cho mối liên hệ đó.

Ghi nhớ một chuỗi câu hỏi có thể dùng lại cho nhiều ca mạng: **Tên có phân giải đúng không? IP và tuyến có đúng không? Gói có tới điểm nhận và có đường về không? TCP (hoặc QUIC) có thiết lập được không? TLS có xác thực đúng đích không? HTTP có được proxy và dịch vụ xử lý đúng không?** Ở mỗi câu hỏi, hãy lưu chứng cứ và chỉ mở rộng sang hop tiếp theo khi cần. Đây là cốt lõi của tư duy chẩn đoán mạng dựa trên quan sát.
