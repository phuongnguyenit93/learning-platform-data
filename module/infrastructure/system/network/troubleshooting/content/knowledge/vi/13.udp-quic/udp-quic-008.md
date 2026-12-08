# Đối chiếu chuyển sang TCP với lỗi đường truyền và lỗi giao thức

## 1. Vì sao chuyển sang TCP lại là phép thử chẩn đoán hữu ích?

Một ứng dụng web mở `https://app.example.test` bình thường khi dùng HTTP/2 trên TCP/443, nhưng gặp timeout hoặc chậm rõ rệt khi thử HTTP/3 trên QUIC/UDP/443. Trình duyệt có thể tự quay về HTTP/2 nên người dùng vẫn mở được trang, chỉ thấy lần truy cập đầu chậm. Ngược lại, có trường hợp HTTP/3 hoạt động nhưng HTTP/2 lỗi vì proxy hoặc cấu hình riêng của đường TCP.

**Không được kết luận ngay rằng “UDP bị chặn” chỉ vì TCP thành công.** Hai phép thử khác nhau ở transport, TLS/ALPN, phiên bản HTTP, cache, proxy, load balancer, IP của CDN, chính sách mạng và thuật toán retry. Chúng tạo ra những giả thuyết cần kiểm chứng, không tự chỉ định nguyên nhân gốc.

Trong module **NETWORK_TROUBLESHOOTING**, mục tiêu là rèn phương pháp xác định triệu chứng, phạm vi, thu số đo DNS/IP/routing/TCP/TLS/HTTP, đối chiếu packet capture và log, rồi mới thay đổi cấu hình. Bài này thuộc chương **UDP và QUIC**, tập trung vào câu hỏi:

> Khi lưu lượng QUIC/UDP gặp lỗi nhưng đường TCP hoạt động (hoặc ngược lại), làm sao chứng minh đó là **lỗi đường truyền/chính sách** hay **lỗi triển khai, thương lượng và xử lý giao thức**?

### Sau bài này bạn có thể

1. Hiểu việc ứng dụng “chuyển sang TCP” thường là **chọn kết nối HTTP khác**, không phải biến một kết nối QUIC thành TCP.
2. Đo riêng HTTP/3/QUIC trên UDP/443, HTTP/2/TLS trên TCP/443, và HTTP/1.1/TLS trên TCP/443 bằng phép thử có điều kiện tương đương.
3. Phân biệt UDP filtering, NAT/firewall timeout, mất gói, PMTU/fragmentation với QUIC version/ALPN/TLS, HTTP/3, proxy và backend.
4. Giải thích giới hạn của `ping`, `traceroute`, `Test-NetConnection`, `curl`, Wireshark/tcpdump khi điều tra QUIC.
5. Xây dựng ma trận đối chứng theo DNS, IP, IPv4/IPv6, nguồn mạng, thời gian và vị trí termination.
6. Lập báo cáo dựa trên bằng chứng: **đã quan sát gì, chưa chứng minh gì, cần phép thử phân biệt nào**.

> **Địa chỉ minh họa:** `app.example.test` và các dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` chỉ dùng để trình bày. Không kỳ vọng các IP ví dụ phản hồi. Thay bằng tên, VIP, IP và endpoint thử nghiệm mà bạn được phép truy cập. Không thay firewall, tắt HTTP/3 hay tăng lưu lượng probe trên sản xuất khi chưa được phê duyệt.

## 2. Phân biệt ba đường HTTP thường gặp

| Lựa chọn giao thức | Transport | Bảo mật thường gặp trên HTTPS | Dấu hiệu cần xác nhận |
| --- | --- | --- | --- |
| **HTTP/3** (`h3`) | **QUIC trên UDP**, thường cổng 443 | TLS 1.3 tích hợp trong QUIC; handshake và packet protection của QUIC | Phiên HTTP thực sự được chọn là HTTP/3, có gói QUIC/UDP tới đúng endpoint |
| **HTTP/2** (`h2`) | **TCP**, thường cổng 443 với HTTPS | TLS, thương lượng HTTP/2 qua ALPN `h2` | Giao thức báo HTTP/2, có TCP handshake; TLS/ALPN chọn h2 |
| **HTTP/1.1** (`http/1.1`) | **TCP**, thường cổng 443 với HTTPS | TLS khi dùng HTTPS; có thể có ALPN http/1.1 | HTTP/1.1 thực sự được dùng, request và response tương ứng |

QUIC là **giao thức transport** có tính năng quản lý connection, phục hồi mất gói, điều khiển tắc nghẽn và stream multiplexing, chạy trên UDP. **HTTP/3** sử dụng QUIC để trao đổi HTTP. Ngược lại, HTTP/2 qua HTTPS thông thường chạy trên TLS/TCP. Do vậy HTTP/3 và HTTP/2 không chỉ khác “số hiệu phiên bản”; đường xử lý ở client, middlebox và server có thể khác.

### 2.1. “Fallback sang TCP” nghĩa là gì?

Khi không dùng được HTTP/3, client có thể **khởi tạo một kết nối TCP mới** rồi dùng HTTP/2 hoặc HTTP/1.1, tùy chính sách và khả năng thương lượng. QUIC không tự chuyển tiếp stream đã mã hóa thành một TCP stream đang hoạt động. Ứng dụng phải xử lý lựa chọn protocol, retry request, idempotency và các giới hạn của phiên.

~~~mermaid
flowchart TD
    A["Client cần truy cập HTTPS"] --> B{"HTTP/3 được quảng bá/hỗ trợ?"}
    B -->|Có| C["Thử QUIC/UDP 443 và TLS/ALPN h3"]
    B -->|Không| D["Dùng TLS/TCP 443 và ALPN h2 hoặc http/1.1"]
    C --> E{"Kết nối và request HTTP/3 thành công?"}
    E -->|Có| F["Tiếp tục HTTP/3"]
    E -->|Không| G{"Client cho phép fallback?"}
    G -->|Có| D
    G -->|Không| H["Trả lỗi hoặc retry theo chính sách"]
    D --> I{"TCP/TLS/HTTP thành công?"}
    I -->|Có| J["Ứng dụng hoạt động qua TCP; chưa chứng minh nguyên nhân lỗi QUIC"]
    I -->|Không| K["Kiểm tra tiếp TCP/TLS/HTTP, proxy và backend"]
~~~

Sơ đồ là **một khả năng của ứng dụng**, không phải mọi client đều thử QUIC trước hoặc đều fallback. Một số trình duyệt có cơ chế chọn đường, cache thông tin hỗ trợ, “racing” nhiều lựa chọn hoặc tạm tránh HTTP/3 sau khi lỗi; các thư viện khác có thể chỉ hỗ trợ TCP. Nhiều thao tác có side effect **không được tự động retry mù quáng** vì có thể tạo giao dịch trùng lặp.

### 2.2. Một URL không đảm bảo cùng backend qua hai giao thức

HTTP/3 có thể kết thúc ở edge/CDN A, còn HTTP/2 đi tới edge B hoặc proxy khác. Hai đường có thể sử dụng **cùng hostname nhưng IP, POP, cấu hình TLS hoặc upstream khác nhau**. Để đối chiếu có ý nghĩa, cần ghi:

- Hostname và IP thực sự client chọn;
- IPv4/IPv6, DNS resolver, record A/AAAA/HTTPS và chính sách CDN;
- Source IP/VPN và thời điểm;
- VIP, edge/CDN, reverse proxy, backend ID (nếu có);
- HTTP version được thương lượng **thực tế**, không chỉ tùy chọn client yêu cầu;
- Cùng HTTP method, path, header, authentication và điều kiện cache khi được phép.

## 3. Một mô hình lỗi theo tầng: đừng đổ lỗi cho giao thức quá sớm

~~~mermaid
flowchart LR
    C["Client"] --> D["DNS/địa chỉ/route"]
    D --> N["LAN/VPN/NAT/firewall"]
    N --> L["LB/CDN/QUIC hoặc TCP listener"]
    L --> T["TLS/QUIC handshake và ALPN"]
    T --> H["HTTP/3 hoặc HTTP/2 handler"]
    H --> A["Ứng dụng, cache, database"]
~~~

| Vùng có thể lỗi | Khi thử QUIC/UDP | Khi thử TCP | Bằng chứng phân biệt |
| --- | --- | --- | --- |
| **Định tuyến, IPv4/IPv6** | QUIC có thể thử IP/họ khác | TCP có thể đi IP/họ khác | Cố định cùng IP/họ/source, kiểm tra route |
| **UDP/443 bị lọc** | Gói UDP không tới edge hoặc reply bị lọc | TCP/443 vẫn thành công | Flow logs/capture ở client và edge, firewall counters theo protocol |
| **NAT/UDP idle timeout** | Connection ID vẫn có thể tồn tại ở app nhưng NAT binding hết hạn | TCP mapping có idle policy khác | So idle age, 5-tuple, NAT entries và thử request đầu sau idle |
| **PMTU/fragmentation/ICMP** | QUIC Initial và các datagram lớn có thể bị ảnh hưởng | TCP MSS/segmentation thường khác | So kích thước gói, PTB/ICMP, counters và probe có kiểm soát |
| **QUIC version/transport parameters** | Version negotiation, retry, transport error | Không dùng QUIC | QUIC/TLS/edge logs cho biết handshake và error code |
| **TLS/ALPN** | TLS 1.3 trong QUIC với ALPN h3 | TLS/TCP với ALPN h2 hoặc http/1.1 | Client/server logs, TLS/QUIC handshake metadata |
| **HTTP/3/QPACK/stream** | H3 request có thể lỗi sau khi kết nối QUIC thành công | H2/H1 handler có thể thành công | H3 logs, stream reset, HTTP status/trace |
| **Proxy/CDN/backend** | Có thể đến upstream khác | Có thể đến upstream khác | Edge/backend request ID và upstream health |

**Khóa suy luận:** TCP thành công chỉ giúp loại bớt một số giả thuyết “đứt toàn bộ IP/routing tới đích”; **không loại trừ UDP-specific loss, QUIC handshake bug hoặc đường đi khác**. Tương tự, QUIC thành công chưa chứng minh mọi TLS/TCP hoặc HTTP/2 hoạt động.

## 4. Dịch vụ có HTTP/3 hay client chỉ đang dùng HTTP/2?

Trước khi diễn giải “fallback”, hãy chứng minh **HTTP/3 được quảng bá, được thử và có/không được chọn**.

### 4.1. Quảng bá bằng Alt-Svc

Server HTTP/2/HTTP/1.1 có thể trả header như:

~~~http
HTTP/2 200
alt-svc: h3=":443"; ma=86400
~~~

Header `Alt-Svc` báo cho client rằng endpoint có một lựa chọn service thay thế hỗ trợ HTTP/3. `ma` là thời gian cache quảng bá theo giây. Nhưng:

- **Có Alt-Svc không chứng minh** UDP/443 đang hoạt động.
- **Không nhìn thấy Alt-Svc trong một response** không chứng minh client không biết HTTP/3; client có thể có cache Alt-Svc, DNS HTTPS/SVCB hoặc cơ chế discovery khác.
- Client có thể bỏ qua Alt-Svc do chính sách, cache, hỗ trợ HTTP/3 hoặc lỗi trước đó.
- Backend có thể trả header thông qua CDN dù edge chưa được triển khai đồng nhất.

Dùng cùng hostname và chính sách truy cập thực tế, đọc header khi có quyền:

~~~bash
# Đọc response header; có thể không dùng HEAD nếu endpoint không hỗ trợ HEAD
curl -I --http2 https://app.example.test/
~~~

Nếu endpoint không hỗ trợ HEAD, thử GET và in header có giới hạn. Không coi sự khác biệt HTTP method là lỗi HTTP/3.

### 4.2. HTTPS/SVCB DNS record và resolver

DNS record type `HTTPS` có thể quảng bá endpoint/protocol và tham số như `alpn`, `port`, `ipv4hint`, `ipv6hint` tùy cấu hình. Công cụ DNS hỗ trợ có thể hỏi:

~~~bash
dig app.example.test. A
dig app.example.test. AAAA
dig app.example.test. HTTPS
~~~

Bản `dig` cũ có thể không diễn giải đẹp record HTTPS; cần kiểm tra hỗ trợ công cụ. DNS HTTPS/SVCB **không thay** việc xác minh protocol cuối cùng ứng dụng chọn. Các hint IP có vai trò khác bản ghi A/AAAA thông thường và việc chọn endpoint tùy client/chính sách.

### 4.3. Browser fallback có thể diễn ra âm thầm

Khi người dùng nói “website vẫn mở bình thường”, chưa biết trình duyệt đang dùng HTTP/3 hay HTTP/2. Hãy kiểm tra thông tin **Protocol** trong công cụ Network/DevTools (nếu có) hoặc nhật ký network của browser theo chính sách tổ chức. Ghi HTTP version của **chính request lỗi**, không chỉ request static asset khác.

Với browser sử dụng cache, connection pooling, service worker và nhiều origin, cùng một trang có thể đồng thời gửi request qua **nhiều phiên bản giao thức**. Một cột Protocol của một request không đại diện cho mọi connection.

## 5. Lập ma trận đối chiếu HTTP/3 và HTTP/2 bằng curl

### 5.1. Kiểm tra khả năng của công cụ trước

`curl` và `libcurl` phải được biên dịch với hỗ trợ HTTP/3 (phụ thuộc phiên bản/build và thư viện QUIC). Trước tiên:

~~~bash
curl --version
~~~

Tìm tính năng `HTTP3` trong danh sách features nếu có. Nếu `--http3-only` không được hỗ trợ, đó là **giới hạn công cụ**, không phải bằng chứng server hay UDP bị lỗi. Không tự cài/cập nhật phần mềm trên máy sản xuất chỉ để có một kết quả đo.

### 5.2. Thử riêng HTTP/3, HTTP/2 và HTTP/1.1

Các lệnh ví dụ bên dưới dùng endpoint GET không gây side effect:

~~~bash
# Buộc chỉ dùng HTTP/3/QUIC nếu bản curl hỗ trợ
curl --http3-only --noproxy '*' --connect-timeout 5 --max-time 15 \
  -sS -o /dev/null \
  -w 'want=h3 got=%{http_version} remote=%{remote_ip} code=%{http_code} total=%{time_total}s\n' \
  https://app.example.test/health

# Yêu cầu HTTP/2 qua TLS/TCP; PHẢI đọc got để biết thương lượng thành công chưa
curl --http2 --noproxy '*' --connect-timeout 5 --max-time 15 \
  -sS -o /dev/null \
  -w 'want=h2 got=%{http_version} remote=%{remote_ip} code=%{http_code} total=%{time_total}s\n' \
  https://app.example.test/health

# Buộc HTTP/1.1 qua TCP/TLS
curl --http1.1 --noproxy '*' --connect-timeout 5 --max-time 15 \
  -sS -o /dev/null \
  -w 'want=h1 got=%{http_version} remote=%{remote_ip} code=%{http_code} total=%{time_total}s\n' \
  https://app.example.test/health
~~~

**Giải thích:**

- `--http3-only` là phép thử **chỉ QUIC/HTTP/3** khi công cụ có tính năng. Nó không tự động fallback sang TCP; nếu handshake không hoàn tất, lệnh có thể báo lỗi.
- `--http3` (không có “only”) có thể sử dụng cơ chế thử QUIC rồi kết nối HTTP/TCP song song hoặc fallback tùy curl/build; **không dùng riêng exit code thành công của `--http3` để tuyên bố QUIC hoạt động**. Hãy xem `%{http_version}` và trace.
- `--http2` yêu cầu HTTP/2 nhưng HTTP/1.1 vẫn có thể được sử dụng nếu thương lượng không chọn h2. `--http1.1` yêu cầu HTTP/1.1.
- `--noproxy '*'` loại bỏ HTTP proxy một cách **cố ý**, để hỏi đường trực tiếp. Nếu ứng dụng của người dùng **phải qua proxy**, cần chạy thêm phép thử qua proxy theo thiết kế và ghi rõ đường nào đã kiểm tra.
- `remote_ip` là IP mà curl báo cho kết nối của nó. Nếu qua proxy, đó có thể là IP của proxy, không phải origin.
- `http_code` 000 có thể là không nhận được response HTTP, nhưng **không nói riêng được nguyên nhân**: xem exit code, stderr, verbose và capture.

Đối với Windows PowerShell có thể dùng `curl.exe` nếu bản cài có hỗ trợ HTTP/3. Khi xuất kết quả ra tệp null trên Windows, dùng `-o NUL` thay `-o /dev/null`. Không dùng alias `curl` của các PowerShell cũ nếu nó trỏ tới lệnh khác.

### 5.3. Cùng IP, cùng họ địa chỉ mới giảm được biến nhiễu

Ví dụ hostname có hai địa chỉ edge. Nếu lần HTTP/3 kết nối tới `203.0.113.11` và HTTP/2 tới `203.0.113.22`, bạn đã thay đổi **transport lẫn server/POP**. Khi có quyền và biết IP thuộc cùng dịch vụ, dùng `--resolve` để cố định ánh xạ trong một phép thử:

~~~bash
# IP minh họa; giữ hostname cho Host/SNI và chứng chỉ
curl --http3-only --noproxy '*' \
  --resolve app.example.test:443:203.0.113.11 \
  -sS -o /dev/null \
  -w 'proto=%{http_version} remote=%{remote_ip} code=%{http_code} total=%{time_total}s\n' \
  https://app.example.test/health

curl --http2 --noproxy '*' \
  --resolve app.example.test:443:203.0.113.11 \
  -sS -o /dev/null \
  -w 'proto=%{http_version} remote=%{remote_ip} code=%{http_code} total=%{time_total}s\n' \
  https://app.example.test/health
~~~

`--resolve` giúp giữ hostname trong URL, Host và SNI đúng, đồng thời định hướng tới IP đã chọn; nó **bỏ qua cơ chế phân giải DNS bình thường của phép thử**. Với CDN/anycast/edge policy, cùng một IP chưa chắc đi tới cùng máy vật lý từ mọi mạng. Ghi điều kiện này và không dùng IP chưa được tổ chức cho phép.

Nếu muốn so IPv4 với IPv6, phải thực hiện **một cặp thử cho từng họ IP**, thay vì so HTTP/3 IPv6 với HTTP/2 IPv4 rồi gọi đó là lỗi UDP. `-4` và `-6` trong curl giúp buộc họ địa chỉ, nhưng vẫn phải kiểm tra `remote_ip` và các endpoint thực tế.

### 5.4. Phép thử thông lượng/độ trễ có thể sai vì cache

Một GET `/health` nhỏ chỉ kiểm tra handshake và phản hồi nhỏ, **không đủ** để phát hiện lỗi datagram lớn hoặc congestion dưới tải. Ngược lại, tải một file lớn qua HTTP/3 có thể đi đường cache/CDN khác HTTP/2 và không đo cùng backend.

Chọn ít nhất hai phép thử **có quyền và tải giới hạn**: request nhỏ để kiểm tra handshake/HTTP, và một response có kích thước đủ khác biệt để kiểm tra đường truyền nếu cần. Ghi cache status, content length, method, authentication, backend và thời điểm. Tránh gửi hàng loạt request gây tải để “tìm điểm lỗi” trên sản xuất.

## 6. Chuyển TCP thành công chứng minh được gì và chưa chứng minh được gì?

Giả định hai phép thử đã chọn cùng hostname/IP/source và thời điểm:

~~~text
HTTP/3 only, UDP/443: không có HTTP response trong 5 giây
HTTP/2, TCP/443:    HTTP 200 trong 120 ms
~~~

Kết quả này hỗ trợ nhận định **đường HTTP/2/TCP đang phục vụ được request được thử**, trong khi **đường HTTP/3/QUIC không hoàn tất** trong điều kiện đó. Nó **chưa** xác định chính xác:

- UDP bị firewall chặn ở đâu;
- Client không hỗ trợ QUIC version nào;
- QUIC Retry/Initial/Handshake có gặp lỗi;
- Server chưa bật HTTP/3 trên edge tương ứng;
- TLS/ALPN hoặc chứng chỉ của h3 cấu hình sai;
- NAT rebinding, PMTU hoặc mất gói chỉ ảnh hưởng QUIC;
- H3 handler có crash hay trả lỗi sau handshake.

Một cách diễn giải có thể bàn giao:

> “Từ client VLAN 20, 10:15–10:20 (UTC+7), cùng IP 203.0.113.11:443: 10 lần `curl --http3-only` không hoàn tất HTTP/3, 10 lần `curl --http2` thương lượng được HTTP/2 và nhận HTTP 200. Chưa xác định lỗi nằm trên đường UDP/443 hay tại QUIC listener; bước kế tiếp là đối chiếu UDP flow tại edge, handshake metadata và QUIC logs.”

**Không viết:** “Đã chứng minh UDP bị chặn; mở ngay UDP/443.” Đó là vượt quá bằng chứng.

## 7. Những nhóm lỗi thường xuất hiện khi QUIC/UDP không hoạt động

### 7.1. Chính sách UDP/443 ở firewall, ACL, NAT hoặc VPN

Một mạng có thể cho TCP/443 nhưng không cho UDP/443; đây có thể là **chính sách có chủ đích** chứ không phải hỏng hóc. Ví dụ:

- ACL chỉ mở TCP/443 theo yêu cầu cũ;
- Firewall có quy tắc riêng theo protocol hoặc profile mạng;
- Proxy bắt buộc chỉ hỗ trợ HTTP CONNECT qua TCP;
- NAT có state tracking cho UDP và TCP khác nhau;
- Cổng UDP ở cloud security group hoặc host firewall chưa mở;
- Thiết bị security chủ động giới hạn/loại QUIC theo chính sách.

**Dấu hiệu nên tìm:** client gửi QUIC Initial/UDP tới IP:443 nhưng không có phản hồi; tại ingress edge không thấy packet (nghi đường giữa), hoặc firewall counter/flow log cho thấy drop theo `protocol=UDP, dst_port=443`. Nếu edge **đã nhận** Initial, không thể tiếp tục gọi lỗi “UDP bị chặn toàn đường tới edge”.

Không chạy `Test-NetConnection -Port 443` rồi kết luận UDP/443 tốt: lệnh này thử **TCP**. Cũng không dùng “UDP port scan không trả lời” như kết luận chắc chắn, vì UDP thường không trả lời datagram không hợp lệ; QUIC cần gói handshake hợp lệ mới phản hồi thích hợp.

### 7.2. UDP bị giới hạn theo thời gian idle

UDP không có bắt tay/teardown ở tầng transport như TCP. NAT/firewall thường duy trì entry theo 5-tuple và **idle timer**. QUIC quản lý connection riêng qua **Connection ID**, nhưng thiết bị NAT vẫn có thể quản lý mapping UDP theo thời hạn của nó.

Tình huống dễ nhầm:

1. HTTP/3 hoạt động khi vừa mở trang;
2. Sau một khoảng idle, request mới trên connection cũ chậm hoặc timeout;
3. Kết nối QUIC có thể cần khôi phục địa chỉ/đường đi hoặc client phải kết nối lại;
4. HTTP/2/TCP hoặc một phiên QUIC mới hoạt động bình thường.

Cần đối chiếu **thời gian idle**, `QUIC idle_timeout` được thương lượng, keep-alive (nếu có), NAT state và thời điểm packet đi/đến. Connection ID hỗ trợ các tính năng như connection migration/rebinding nhưng **không đảm bảo** mọi NAT, đường mạng hoặc server triển khai đều xử lý chuyển đường thành công.

### 7.3. PMTU, datagram lớn và black-hole

QUIC cần hỗ trợ một **minimum QUIC datagram size** và trong QUIC v1, client gửi Initial datagram được mở rộng thành tối thiểu **1200 byte UDP payload** (trong điều kiện áp dụng của handshake). Đường truyền có MTU hữu dụng thấp, tunnel/VPN overhead, hoặc thiết bị chặn ICMP Packet Too Big có thể làm datagram lớn bị rơi, trong khi probe rất nhỏ vẫn đi qua.

TCP dùng MSS, segmentation và PMTUD theo cách khác; vì vậy TCP/443 hoạt động **không chứng minh** đường UDP mang được datagram QUIC kích thước cần thiết.

Cần quan sát:

- Kích thước UDP datagram và IP packet tại client/edge;
- Fragmentation, drop counters, MTU trên interface và VPN/tunnel;
- ICMPv4 Fragmentation Needed hoặc ICMPv6 Packet Too Big, nếu được phát/nhận;
- QUIC handshake retry/loss, tỷ lệ request nhỏ/lớn và network path.

**Không đặt kết luận “MTU chắc chắn lỗi” chỉ vì HTTP/3 treo còn HTTP/2 chạy**. QUIC có thể sử dụng cơ chế phát hiện PMTU và tránh fragmentation, nhưng kết quả còn phụ thuộc implementation và môi trường; cần bằng chứng kích thước/gói. Không chặn toàn bộ ICMP: một số thông điệp ICMP rất quan trọng cho Path MTU Discovery.

### 7.4. Mất gói, shaping, QoS khác nhau cho UDP và TCP

Một thiết bị có thể áp policer/QoS theo protocol/port, hoặc đường UDP trải qua điều kiện congestion khác TCP. **UDP không có cơ chế bảo đảm giao hàng ở tầng UDP**; nhưng QUIC **có cơ chế phục hồi mất gói và điều khiển tắc nghẽn** của chính nó. Vì vậy không được nói đơn giản “QUIC trên UDP cứ mất gói là lỗi vì UDP không retransmit”.

Từ capture có thể thấy QUIC packets/range bị mất hoặc retransmission của **frame/data** trong packet QUIC khác, nhưng các packet number và payload được mã hóa khiến việc diễn giải không đơn giản như TCP sequence/retransmission. Ưu tiên log thống kê QUIC từ endpoint: loss detection, PTO, congestion window, RTT, packets sent/received/dropped, ECN (nếu áp dụng) và lý do kết thúc connection.

### 7.5. QUIC version negotiation, transport parameters và Retry

Một số lỗi chỉ có trên HTTP/3:

- Server/client không thống nhất được **QUIC version**;
- QUIC listener không hoạt động hoặc chưa được triển khai trên VIP;
- QUIC Retry/connection validation thất bại hoặc bị thiết bị trung gian làm hỏng;
- Client và server không thống nhất QUIC transport parameters;
- Server giới hạn tài nguyên hoặc từ chối kết nối trong lúc handshake;
- Lỗi certificate, TLS 1.3 handshake hoặc ALPN `h3` trên đường QUIC.

Phân tích cần dựa vào **QUIC connection/transport error code, log của client/server và metadata handshake**. Một QUIC Version Negotiation packet hay Retry packet **không tự là lỗi**; đó có thể là bước bình thường của quá trình thiết lập. Lỗi chỉ được kết luận khi quá trình không hoàn tất, có error code/log hoặc timeout phù hợp.

### 7.6. QUIC anti-amplification và phản hồi bị kẹt

Trước khi xác minh địa chỉ client, QUIC server có **giới hạn lượng dữ liệu có thể gửi** so với số byte đã nhận từ địa chỉ chưa được validate, nhằm giảm rủi ro khuếch đại lưu lượng. Nếu mất gói Initial, chứng chỉ/handshake lớn hoặc vấn đề PMTU làm traffic thiếu cân bằng, biểu hiện có thể là handshake chậm hoặc thất bại.

Đừng gán mọi handshake timeout cho anti-amplification. Cần kiểm tra client/server transport logs, byte sent/received ở giai đoạn đầu, packet loss, Retry và đường về. Không tăng ồ ạt handshake để “xác nhận” trên sản xuất.

### 7.7. Lỗi ở HTTP/3 sau khi QUIC đã kết nối

Kết nối QUIC đã hoàn thành handshake **không có nghĩa HTTP/3 request nhất định tốt**. Sau handshake, có thể gặp:

- HTTP/3 stream error hoặc connection error;
- Lỗi QPACK/header processing;
- Quản lý stream/flow control, request cancellation và retry;
- HTTP status 4xx/5xx do ứng dụng hay upstream;
- Lỗi ở proxy translation từ h3 bên ngoài sang h2/h1 bên trong.

Nếu edge log thấy QUIC handshake thành công và request HTTP/3 được nhận, nhưng response 502 hoặc stream reset, ưu tiên **HTTP/3 handler, upstream, chính sách và ứng dụng**. Mở UDP firewall lúc này hiếm khi là phép sửa có cơ sở.

## 8. Capture và log: tìm ranh giới gói QUIC đi được tới đâu

### 8.1. Bắt UDP/443 và TCP/443 cùng cửa sổ

Trên máy Linux được cấp quyền, sau khi xác minh interface thật:

~~~bash
# Chỉ bắt traffic liên quan trong giới hạn 300 gói
sudo tcpdump -ni eth0 -tttt -s 256 -c 300 \
  'host 203.0.113.11 and (udp port 443 or tcp port 443)'

# Tập trung QUIC/UDP ở một lần thử riêng
sudo tcpdump -ni eth0 -tttt -s 256 -c 150 \
  'host 203.0.113.11 and udp port 443'
~~~

Các lệnh trên chỉ mang tính minh họa. Chọn source/destination, interface (kể cả VPN/tunnel/container) và filter phù hợp. Packet capture có thể chứa thông tin vận hành nhạy cảm; giới hạn thời lượng, số gói và nơi lưu theo chính sách. Nếu dùng snap length quá nhỏ, có thể **mất dữ liệu cần decode QUIC**; tăng snap length trên lab hoặc theo quyền khi thật sự cần.

**Lưu ý:** UDP/443 **không đồng nghĩa mọi gói đều là QUIC**. Cần decode metadata và đối chiếu endpoint/ứng dụng. Với TLS/QUIC encryption, không thể dựa vào capture thô để đọc toàn bộ payload HTTP; có thể cần key log trong môi trường kiểm thử có quyền, hoặc log của endpoint. Không ghi lại khóa TLS, cookies hay secrets của người dùng trên hệ thống sản xuất chỉ để phân tích một flow.

### 8.2. Ba điểm capture có giá trị nhất

~~~text
Client --> Firewall/VPN/NAT --> Edge/LB UDP:443 --> QUIC/H3 server
     [A]                 [B]                  [C]
~~~

Với cùng một lần thử, đặt câu hỏi:

1. **A – phía client:** Có thực sự gửi UDP/443/QUIC Initial tới đúng IP? Có nhận phản hồi không?
2. **B – ranh giới mạng:** Flow có bị deny/drop theo giao thức/port, direction, NAT mapping hoặc policy nào không?
3. **C – ingress edge:** Có nhận Initial không? Có phản hồi UDP/443 và log handshake không?

Bảng suy luận:

| Quan sát cùng lúc | Hướng điều tra phù hợp | Chưa thể kết luận |
| --- | --- | --- |
| Client không hề gửi UDP/443 | Client không thử h3, policy/Alt-Svc/DNS/feature/proxy | Không thể nói UDP bị mạng chặn |
| Client gửi Initial, edge không thấy; flow log có UDP deny | ACL/firewall/NAT/path trước edge | Chưa chỉ ra lỗi của QUIC server |
| Edge thấy Initial và gửi phản hồi, client không thấy | Đường về, NAT, UDP ACL, MTU, asymmetric routing | Chưa nói TLS/ALPN đúng hay sai |
| Cả hai đầu có UDP trao đổi, handshake QUIC thất bại với error | QUIC/TLS/ALPN/transport params, hoặc mất gói trong handshake | Không tự suy h3 handler đã xử lý request |
| Handshake thành công, edge ghi h3 request, trả 5xx | H3 handler/proxy/backend/dependency | Lỗi có thể không còn ở UDP transport |
| TCP/443 thành công, QUIC/UDP chưa được client thử | Thiếu bằng chứng về UDP/QUIC | Không gọi đây là “fallback sau lỗi UDP” |

Mốc thời gian ở các thiết bị phải được **chuẩn hóa múi giờ và độ lệch đồng hồ**. Gói bị NAT có source port/địa chỉ biến đổi; dùng flow mapping hoặc QUIC Connection ID (khi phù hợp) để đối chiếu. Connection ID có thể thay đổi trong vòng đời QUIC; đừng coi một ID là định danh vĩnh viễn của toàn dịch vụ.

### 8.3. Thông tin QUIC hữu ích từ Wireshark/qlog

Khi có quyền và công cụ:

- **Initial/Handshake/1-RTT**, QUIC version và Connection ID;
- QUIC Retry, Version Negotiation, connection close;
- Packet loss và PTO qua log endpoint/qlog;
- TLS handshake/ALPN `h3` và kết quả xác thực khi log cung cấp;
- HTTP/3 request/response, stream reset và status ở edge logs;
- Đường client ↔ LB, LB ↔ origin nếu termination tách lớp.

QUIC mã hóa nhiều metadata hơn TCP; **không thấy nội dung H3 trong capture không nghĩa là không có request**. Khi không có key logs, dùng timing, kích thước gói, 5-tuple, Connection ID và **server/application logs** để suy luận. `qlog` (nếu implementation hỗ trợ) có thể cung cấp thông tin chi tiết về transport events; không mọi QUIC stack đều bật qlog.

## 9. ICMP ping, traceroute và Test-NetConnection không thay phép thử QUIC

### 9.1. Ping nói gì?

`ping` kiểm tra ICMP Echo theo một chiều đi và một chiều về. ICMP có thể được firewall giới hạn/ưu tiên khác UDP và TCP; ping thành công **không chứng minh UDP/443 qua được**, còn ping thất bại **không chứng minh h3 thất bại**.

Ngoài ra, các thiết bị trung gian có thể giới hạn phản hồi ICMP Time Exceeded nên `traceroute` có dấu sao giữa đường dù traffic vẫn chuyển tiếp.

### 9.2. TCP/443 thành công là phép đối chứng, không phải phép thử UDP

Trên Windows:

~~~powershell
# Đây là phép thử TCP, KHÔNG thử UDP/443
Test-NetConnection -ComputerName app.example.test -Port 443

# Xem TCP endpoints hiện tại trên máy
Get-NetTCPConnection -State Established |
    Where-Object { $_.RemotePort -eq 443 } |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
~~~

Dữ liệu giúp xác minh **kết nối TCP cụ thể**. Không dùng `Test-NetConnection -Port 443` làm bằng chứng QUIC/UDP khỏe hay hỏng. Trên Windows, `Get-NetUDPEndpoint` liệt kê các UDP socket cục bộ nhưng không hiển thị “UDP ESTABLISHED” như TCP; vắng một socket trên host không chứng minh toàn bộ ứng dụng/browser không chạy QUIC trong namespace/process khác.

### 9.3. Traceroute UDP/TCP theo flow cần giữ điều kiện

Trên Linux với công cụ hỗ trợ:

~~~bash
# ICMP/traceroute thông thường chỉ cho góc nhìn về hop, không xác nhận h3
traceroute -n 203.0.113.11

# TCP probe tới cổng 443: gần với TCP flow nhưng không thay thế UDP/QUIC
traceroute -n -T -p 443 203.0.113.11
~~~

Trên mạng ECMP, luồng UDP/443 và TCP/443 có thể bị hash tới **những nhánh khác nhau**. Vì vậy ngay cả khi giữ source/destination IP, so hai protocol vẫn có thể đổi đường vật lý. Nếu có flow telemetry và routing data, xác minh next hop/ECMP path hoặc capture ở ranh giới. Không định vị chính xác router lỗi chỉ từ một traceroute không phản hồi.

## 10. Xây quy trình từ triệu chứng đến kết luận đủ bằng chứng

~~~mermaid
flowchart TD
    A["Chốt triệu chứng, URL, client, time, VPN/proxy"] --> B["Kiểm tra hỗ trợ HTTP/3 và Alt-Svc/HTTPS record"]
    B --> C["Đo h3-only, h2 và h1; ghi protocol thực, IP, status"]
    C --> D{"HTTP/3 thất bại, HTTP/TCP thành công?"}
    D -->|Không| E["So mọi kết quả và xác định layer chung hoặc HTTP-specific"]
    D -->|Có| F{"Client thực sự gửi QUIC/UDP tới IP?"}
    F -->|Không| G["Kiểm tra client support, policy, discovery, proxy"]
    F -->|Có| H{"Edge nhận và trả UDP/QUIC?"}
    H -->|Không| I["So ACL/NAT/VPN/route/MTU, capture 2 đầu"]
    H -->|Có| J{"QUIC handshake hoàn tất?"}
    J -->|Không| K["Xem QUIC version, Retry, TLS, ALPN, loss/PMTU"]
    J -->|Có| L["Xem HTTP/3 stream/status/proxy/backend"]
    E --> M["Đối chứng một biến và đo app thật"]
    G --> M
    I --> M
    K --> M
    L --> M
    M --> N["Báo cáo quan sát, mức chắc chắn, phép thử tiếp theo"]
~~~

### Bước 1 — Định nghĩa vấn đề theo người dùng

Ghi cụ thể:

- URL, hostname, method, path, cổng;
- Client/browser/app và phiên bản hỗ trợ h3;
- Họ địa chỉ (IPv4/IPv6), DNS/HTTPS record, IP remote;
- LAN/Wi-Fi/VPN, proxy và nguồn địa chỉ;
- Thời gian có múi giờ, tần suất, request ID;
- Biểu hiện: chậm lần đầu, timeout handshake, HTTP/3 lỗi nhưng h2 được, hay HTTP status cụ thể.

Không dùng mỗi dòng “UDP lỗi” để mở đầu vì đó chính là giả thuyết cần kiểm tra.

### Bước 2 — Chuẩn hóa một phép thử đối chứng

Chọn **cùng client nguồn, hostname, IP, port, URL/method, authentication và thời điểm**, chỉ thay protocol khi có thể. Ghi trước khi đổi gì: `curl --version`, chính sách proxy, A/AAAA và liệu endpoint có h3 không.

Chạy `--http3-only` thay vì `--http3` nếu muốn **không fallback**; chạy `--http2` và xác nhận `http_version` là 2. Nếu `--http3-only` không được cài hỗ trợ, báo **giới hạn công cụ** và dùng browser có thể ghi protocol hoặc môi trường test có thư viện QUIC, không kết luận từ lỗi CLI.

### Bước 3 — Đặt vị trí thăm dò có thể phân biệt network và server

Theo cùng cửa sổ đo, thu:

- Client pcap/timestamp: QUIC Initial có rời host không?
- Firewall/VPN/NAT flow log: UDP/443 có bị deny, aged out, translated sai không?
- Edge/server pcap hoặc QUIC log: Initial đến chưa, handshake có hoàn tất không?
- H3 handler/backend log: có nhận HTTP request và trả status không?
- TCP/H2 đối chứng: IP, TLS, HTTP status, edge/backend có trùng không?

Nếu edge nhận Initial và log “unsupported QUIC version”, vấn đề không đơn giản là “UDP không đi được đến edge”. Nếu edge đã gửi response mà client không thấy, điều tra **đường về**, NAT và MTU.

### Bước 4 — Tách kết nối khỏi nghiệp vụ

Một kết quả “HTTP/3 response 503” chứng minh đã có thành phần trả HTTP/3 response, nhưng upstream có thể không khỏe. Một kết quả HTTP/2 200 của `/health` không đảm bảo endpoint `/orders` trên h3 xử lý đúng. Đặt phép thử nghiệp vụ giống nhau, so headers/status, logs và request trace; tránh thực hiện POST có side effect để thử lại nhiều lần.

### Bước 5 — Chốt mức chắc chắn

**Quan sát:** “h3-only timeout; h2 HTTP 200 trên cùng IP”.

**Giả thuyết:** “vấn đề nằm ở đường QUIC/UDP hoặc QUIC/H3 termination, cần phân tách bằng capture/edge logs”.

**Đã xác minh (ví dụ):** “firewall policy log ghi deny cho đúng UDP/443 flow, client pcap có Initial, edge không nhận; sau cập nhật ACL được phê duyệt, h3-only thành công và log edge thấy handshake”. Chỉ dùng mức “đã xác minh” khi đã có số liệu kiểm chứng trước/sau phù hợp.

## 11. Các tình huống điển hình

### Tình huống A — UDP/443 bị ACL chặn, HTTP/2 vẫn tốt

**Triệu chứng:** trong chi nhánh B, cùng URL qua h2 200, h3-only timeout.

**Bằng chứng giả định:** client gửi UDP/443 Initial; firewall giữa chi nhánh và CDN ghi `deny protocol=17 dst_port=443`; edge không thấy UDP từ nguồn đó. TCP/443 có state và nhận HTTP 200.

**Suy luận:** bằng chứng phù hợp mạnh với **chính sách chặn UDP/443 trên ranh giới quan sát**; chưa phải lỗi của QUIC server. Cần kiểm tra chính sách tổ chức: chặn QUIC có thể là chủ đích. Chỉ đề nghị thay ACL khi nhu cầu nghiệp vụ và chính sách bảo mật cho phép; nếu không, fallback h2 là hành vi chấp nhận được.

**Sau thay đổi có phê duyệt:** xác minh h3-only thành công trên cùng nguồn/IP, flow log cho allow, edge nhận Initial và HTTP/3 response đúng.

### Tình huống B — Edge nhận QUIC Initial nhưng không hoàn tất handshake

**Triệu chứng:** cả mạng LAN lẫn VPN có h3-only timeout; h2 TCP 200.

**Bằng chứng giả định:** edge capture thấy QUIC Initial và có một số response; QUIC server log ghi TLS/ALPN error hoặc không hỗ trợ h3 tại listener mới triển khai. Firewall counters không tăng drop.

**Suy luận:** ưu tiên điều tra **cấu hình/khả năng QUIC/TLS/ALPN ở edge**, không mở cổng UDP chỉ vì TCP tốt. Đối chiếu version server, certificate config và deployment trên VIP, kiểm tra một edge khác đã cấu hình đúng.

**Lưu ý:** chỉ một vài packet Initial và response chưa đủ kết luận handshake thành công; xem handshake completion và error code.

### Tình huống C — Lỗi chỉ khi đi qua VPN có MTU thấp

**Triệu chứng:** h3-only thường treo ngay bước đầu qua VPN, h2 thành công; ngoài VPN h3 bình thường. UDP datagram nhỏ giữa hai điểm lab có thể qua được.

**Bằng chứng giả định:** tunnel có MTU hữu dụng thấp, capture hai đầu ghi một số UDP datagram lớn không tới đích; thông báo ICMP Packet Too Big/Fragmentation Needed bị chặn ở ranh giới. VPN counters liên quan fragmentation/drops tăng khi kiểm thử.

**Suy luận:** giả thuyết **MTU/PMTUD black hole trên đường UDP/QUIC** được củng cố. Cần xác minh kích thước datagram, path, policy ICMP và khả năng ứng dụng xử lý PMTU trước khi sửa. Đừng giảm MTU toàn hệ thống hoặc tắt chặn ICMP rộng rãi theo phỏng đoán.

**Sau xử lý:** so lại h3-only trên VPN, phép thử response nhỏ/lớn, counters và ứng dụng thật.

### Tình huống D — Gặp lỗi chỉ ở request đầu sau 5 phút idle

**Triệu chứng:** HTTP/3 hoạt động khi vừa vào trang, sau khoảng 5 phút không dùng request kế tiếp chậm; client có thể quay về HTTP/2.

**Bằng chứng giả định:** firewall UDP state hết hạn sau khoảng thời gian đó; client giữ QUIC connection ID nhưng NAT mapping bị loại; trace cho thấy packet gửi từ 5-tuple cũ không nhận response. H2/TCP dùng thời gian giữ state khác.

**Suy luận:** ưu tiên kiểm tra **UDP NAT/firewall idle, QUIC idle timeout, connection migration/rebinding** và đường phục hồi của client, không chỉ TLS certificate. Kiểm tra flow log và QUIC transport log để xác minh.

**Hướng xử lý:** phối hợp cấu hình idle/keepalive của thiết bị/ứng dụng trong giới hạn được hỗ trợ, không khuyến nghị heartbeat ồ ạt trên mọi client.

### Tình huống E — HTTP/3 kết nối thành công nhưng trả 502

**Triệu chứng:** `curl --http3-only` nhận HTTP/3 502; `--http2` nhận 200. Cùng IP edge, cùng path và auth.

**Bằng chứng giả định:** edge QUIC handshake thành công; H3 handler nhận request; log edge ghi upstream pool hoặc route bị lỗi riêng cho đường h3.

**Suy luận:** mạng UDP đến edge **đã hoạt động cho phép thử này**; nguyên nhân được khoanh tới **H3 proxy/route/upstream**. Không sửa firewall UDP. Đối chiếu cấu hình routing, request ID và backend logs, kiểm tra h2/h3 có thực sự tới cùng upstream không.

### Tình huống F — Browser không hề thử HTTP/3

**Triệu chứng:** người dùng bảo “trình duyệt fallback sang TCP”, nhưng capture chỉ thấy TCP/443, không có UDP/443.

**Bằng chứng giả định:** trình duyệt có policy vô hiệu QUIC; hoặc Alt-Svc không được quảng bá/đã hết cache; hoặc đang đi qua HTTP proxy chỉ hỗ trợ h2. Không có QUIC Initial.

**Suy luận:** **chưa quan sát thấy một thất bại QUIC**. Vấn đề là **client selection, discovery hoặc proxy policy**. Cần xem browser protocol/netlog và đặc điểm kết nối; không gọi đây là UDP packet loss.

### Tình huống G — HTTP/3 IPv6 lỗi nhưng HTTP/2 IPv4 tốt

**Triệu chứng:** h3-only từ một mạng IPv6 timeout, h2 TCP 200.

**Bằng chứng giả định:** log cho thấy h3 thử AAAA `2001:db8::11`, h2 thử A `203.0.113.11`; cùng hostname nhưng khác họ IP/đường mạng.

**Suy luận:** phép so **chưa kiểm soát biến**. Cần thử HTTP/3 và HTTP/2 **trên cùng IPv4**, và lặp lại **trên cùng IPv6** khi có hỗ trợ. Sau đó mới phân biệt lỗi UDP-specific với lỗi IPv6 route/ACL/CDN.

### Tình huống H — QUIC version không tương thích ở một cụm CDN

**Triệu chứng:** h3-only chỉ lỗi với một cụm edge, h2 thành công ở mọi cụm.

**Bằng chứng giả định:** client và edge trao đổi Version Negotiation/Retry nhưng không hoàn tất handshake; log chỉ ra deployment cấu hình QUIC version/ALPN không tương thích, trong khi edge khác nhận HTTP/3 tốt.

**Suy luận:** ưu tiên **lỗi giao thức/triển khai cụ thể ở edge**. Version Negotiation/Retry có thể là bước bình thường; chứng cứ mạnh là **error code, ma trận version, handshake không hoàn tất và khác biệt theo cụm**. Kiểm thử sau fix phải chứng minh HTTP/3 thực tế, không chỉ TCP thành công.

## 12. Bảng phán đoán nhanh theo dữ liệu quan sát

| Tín hiệu nổi bật | Hướng điều tra ưu tiên | Điều không được tự kết luận |
| --- | --- | --- |
| H3-only timeout, H2 200; client gửi UDP, firewall log deny | Chính sách UDP/443, ACL và phạm vi được phép | QUIC server hỏng |
| H3-only timeout, H2 200; edge nhận Initial | QUIC handshake/TLS/ALPN, PMTU hoặc đường về | Toàn bộ UDP bị chặn |
| H3-only HTTP 502, H2 HTTP 200 | H3 HTTP handler, proxy upstream, backend route | Mất gói UDP là nguyên nhân |
| H3-only success, H2 fail TLS | Cấu hình TLS/ALPN trên TCP/h2, đường proxy, cert | Mọi TCP trong mạng đều hỏng |
| UDP và TCP đều timeout từ một VLAN | DNS/IP/routing/VPN, firewall chung, service availability | Lỗi riêng QUIC |
| UDP chỉ lỗi sau idle, phiên mới hoạt động | UDP NAT mapping, QUIC idle/connection migration | Bắt buộc phải đổi MTU |
| H3 không hề được thử | Client feature/policy/discovery/proxy | UDP có packet loss |
| H3 IPv6 fail, H2 IPv4 pass | Kiểm soát IP family, source/route | Do transport UDP ngay lập tức |
| H3 handshake tốt nhưng request treo | H3 stream/QPACK/flow control/HTTP handler/app | Firewall đang chặn tất cả UDP |
| h3 qua một edge tốt, edge khác lỗi | Deployment/CDN POP/load balancer/QUIC listener | Cấu hình mọi edge giống nhau |

## 13. Bài tập thực hành có lời giải định hướng

### Bài 1 — Tại sao thành công của HTTP/2 chưa đủ kết luận “UDP bị chặn”?

Dữ liệu:

~~~text
curl --http3-only: timeout
curl --http2: HTTP 200, got=2
curl --version: HTTP3 available
Không có firewall log hoặc packet capture.
~~~

**Yêu cầu:** nêu ít nhất bốn nguyên nhân cạnh tranh và hai phép thử kế tiếp.

**Gợi ý:** UDP/443 bị ACL/NAT chặn; server chưa bật h3; QUIC/TLS/ALPN lỗi; PMTU; CDN edge khác; client có policy. Bước kế tiếp: cố định IP/họ địa chỉ và thu client UDP/443 capture; đối chiếu edge UDP ingress/QUIC logs/flow log. Chưa có bằng chứng đủ để chỉ định firewall.

### Bài 2 — Diễn giải h3 handshake thành công nhưng HTTP lỗi

~~~text
Client h3: QUIC handshake complete
Edge h3 logs: GET /health received, response HTTP 503
Client h2: same path, HTTP 200
Firewall UDP drops: 0 trong cửa sổ phép thử
~~~

**Hỏi:** hướng nào ưu tiên?

**Gợi ý:** h3 đã trao đổi dữ liệu với edge nên không phù hợp giả thuyết UDP bị chặn toàn đường. So request ID, edge H3 route, upstream pool, cache, auth, backend và deployment; 503 là tín hiệu HTTP/application. Firewall drops 0 **không chứng minh toàn mạng không mất gói**, nhưng kết hợp handshake/response đã thu hẹp miền lỗi.

### Bài 3 — Kiểm tra biến nhiễu IPv6

~~~text
H3 test: IPv6 remote=2001:db8::11; timeout
H2 test: IPv4 remote=203.0.113.11; HTTP 200
DNS: A + AAAA đều có
~~~

**Hỏi:** kết luận gì? Cặp thử nào hợp lệ hơn?

**Gợi ý:** chưa tách được UDP với IPv6. Thử h3/h2 cùng IPv4 và h3/h2 cùng IPv6 bằng cách giữ họ IP/remote edge phù hợp; kiểm tra route, ACL, listener theo IPv4/IPv6 và capture. Nếu cùng IPv4 h3 thất bại trong khi h2 thành công, giả thuyết riêng đường UDP/QUIC mạnh hơn.

### Bài 4 — Điều tra idle timeout

Dữ liệu:

~~~text
QUIC vừa mở: HTTP/3 200
Sau 300 giây idle: request đầu timeout, sau đó HTTP/2 200
Firewall UDP idle timeout ghi nhận: 240 giây
Không có kết quả capture hoặc QUIC log
~~~

**Hỏi:** đã chứng minh NAT mapping hết hạn là nguyên nhân chưa?

**Gợi ý:** chưa. Khoảng 240/300 giây tạo tương quan đáng điều tra, nhưng còn QUIC idle timeout, server policy và browser connection reuse. Cần flow state tại thời điểm test, packet flow trước/sau idle, connection ID và transport logs; so 60, 180, 300 giây trong lab (không gây tải). Không chỉnh keepalive toàn sản xuất ngay.

### Bài 5 — Chọn công cụ phù hợp

Gán công cụ với câu hỏi:

1. `Test-NetConnection -Port 443`;
2. `curl --http3-only` có hỗ trợ HTTP3;
3. `tcpdump udp port 443` trên client;
4. QUIC handshake/error logs ở edge;
5. `dig name HTTPS`.

**Hướng giải:** (1) thử TCP, không thử QUIC; (2) thử h3 trực tiếp và báo protocol/status; (3) thấy UDP rời/đến client; (4) biết edge nhận, handshake, lỗi QUIC; (5) xem quảng bá HTTPS/SVCB, không kiểm tra UDP có tới được edge.

### Bài 6 — Đọc capture hai đầu

~~~text
Client pcap: QUIC Initial UDP/443 gửi lúc 12:00:01, 12:00:02, 12:00:04
Edge ingress: không có packet cùng flow
Firewall log: deny UDP dst=203.0.113.11:443 từ subnet client
TCP/443: allow và HTTP/2 200
~~~

**Hỏi:** miền lỗi đã được khoanh tới đâu? Có được sửa ACL ngay không?

**Gợi ý:** có bằng chứng mạnh về policy chặn UDP/443 trên ranh giới firewall quan sát. Cần xác định **chính sách có chủ đích hay sai cấu hình**, phạm vi nguồn/dịch vụ và rủi ro bảo mật trước khi đề xuất mở. Không tự thay ACL. Sau thay đổi có phê duyệt, xác minh flow allow, QUIC edge ingress, HTTP/3 response thực và tác động người dùng.

### Bài 7 — Phân biệt PMTU với handshake version

Hai giả thuyết khi h3 timeout qua VPN:

- **H1:** UDP datagram lớn bị rơi do MTU/tunnel hoặc ICMP PTB bị chặn.
- **H2:** QUIC server ở VIP không hỗ trợ version/ALPN client.

**Yêu cầu:** đề xuất hai phép thử mà kết quả có khả năng phân biệt H1/H2.

**Gợi ý:** so h3 cùng client/IP khi bỏ VPN được phép, phân tích kích thước datagram, fragment/PTB và counters ở tunnel; song song lấy server QUIC logs cho Version Negotiation, ALPN, Retry, handshake error. Nếu edge nhận Initial đầy đủ và ghi lỗi unsupported version, H2 mạnh hơn. Nếu edge nhận một số datagram nhưng gói lớn mất theo kích thước trên VPN, H1 mạnh hơn. Không ép MTU thấp toàn máy để thử ngẫu nhiên.

### Bài 8 — Báo cáo hành vi fallback mà không diễn giải quá mức

Quan sát:

~~~text
Browser opens page after 3 seconds
Network request eventually reports h2
No pcap and no browser netlog
Server advertises Alt-Svc: h3=":443"
~~~

**Hỏi:** có bằng chứng browser đã thử và thất bại với QUIC trước khi dùng TCP chưa?

**Gợi ý:** chưa. h2 thành công và Alt-Svc tồn tại không chứng minh client thực sự gửi QUIC Initial; browser có thể chưa hỗ trợ, có policy tắt QUIC hoặc không thử vì cache trạng thái. Cần browser netlog/protocol details và pcap theo quyền, ghi source/destination/connection timeline. Tránh gọi 3 giây là “UDP timeout” khi chưa có thời gian thử QUIC.

## 14. Mẫu báo cáo sự cố để bàn giao

~~~text
Mã sự cố, triệu chứng, tác động và mốc thời gian:
Ứng dụng/browser/libcurl version, hỗ trợ HTTP3:
Source device/IP, VLAN/VPN/proxy, thời điểm và múi giờ:
URL, hostname, method, path, auth và cache status:
DNS A/AAAA/HTTPS, resolver, IP/họ thực sự dùng:
VIP/CDN POP/edge ID, backend ID và vị trí TLS/QUIC termination:
HTTP3 advertised: Alt-Svc / HTTPS RR / client policy:
Phép thử h3-only: lệnh, exit code, http_version, remote_ip, HTTP code, latency:
Phép thử h2: lệnh, negotiated http_version, remote_ip, HTTP code, latency:
Phép thử h1 (nếu có): trạng thái và kết quả:
Kết quả sau idle vs kết nối mới, QUIC connection ID/5-tuple:
Client pcap: UDP Initial, response, timestamps, kích thước:
Network flow/counters: UDP/TCP ACL, NAT state, MTU, ICMP PTB:
Edge ingress pcap: đã nhận UDP chưa, gửi phản hồi chưa:
QUIC version, Retry, TLS/ALPN, handshake/error, qlog (nếu có):
HTTP3 handler/proxy/upstream logs, request ID và status:
So ECMP/return path, IPv4/IPv6, cache và backend:
Quan sát xác minh / giả thuyết / điều chưa được chứng minh:
Phép thử phân biệt tiếp theo và quyền thực hiện:
Thay đổi được phê duyệt, rollback và đo lại HTTP3/H2 + ứng dụng thật:
~~~

**Tiêu chí chất lượng:** mọi câu “UDP bị chặn”, “QUIC lỗi” hay “HTTP/3 fallback” đều có **bằng chứng xác minh đúng tầng**, kèm thời điểm, nguồn/đích, protocol được thương lượng và điểm quan sát. Nếu mới có một kết quả curl, hãy ghi “chưa xác định”.

## 15. Những nhầm lẫn cần tránh

| Nhầm lẫn | Vì sao nguy hiểm | Cách làm đúng |
| --- | --- | --- |
| “Website mở được qua TCP, chắc chắn firewall chặn UDP.” | QUIC server, TLS/ALPN, PMTU, client policy còn là giả thuyết | So capture hai đầu, flow logs và QUIC logs |
| “Chạy `curl --http3` thành công tức HTTP/3 chạy.” | Curl có thể dùng TCP fallback tùy build/chính sách | Dùng h3-only và xác minh `http_version` |
| “`Test-NetConnection -Port 443` xác nhận QUIC.” | Lệnh kiểm tra TCP connect | Dùng client HTTP/3 thực và UDP capture |
| “Có Alt-Svc thì h3 luôn được thử.” | Client có thể bỏ qua vì policy/cache/support | Xem browser netlog và UDP Initial |
| “Đã thấy UDP packet tức QUIC handshake thành công.” | Initial chưa nói quá trình đã hoàn tất | Xem handshake complete và H3 request log |
| “UDP là không tin cậy nên QUIC không retransmit.” | QUIC có loss recovery ở transport, truyền lại dữ liệu trong packet mới | Đọc QUIC transport stats/qlog |
| “HTTP/3 timeout do payload lớn thì cứ giảm MTU.” | Lỗi cũng có thể ở ACL, QUIC params hoặc handshake | Đo kích thước datagram, PTB, counters |
| “Chặn hết ICMP để tránh ping.” | Có thể làm hỏng PMTUD/ICMPv6 quan trọng | Kiểm soát type/code theo thiết kế |
| “H3 503 là UDP packet loss.” | Đã có HTTP response, có thể lỗi upstream/app | Theo request ID và edge/backend log |
| “Cùng hostname tức cùng IP và edge.” | DNS/CDN/IPv4/v6/proxy có thể đổi endpoint | Ghi `remote_ip`, family và edge ID |
| “Tất cả kết nối qua LB đều cùng session.” | LB có thể terminate QUIC và dùng TCP tới backend | Xác định từng ranh giới transport |
| “Mở UDP/443 ngay cho mọi nguồn sẽ chữa lỗi.” | Có thể trái chính sách và mở rộng bề mặt truy cập | Xác minh quyền, phạm vi, rule và rollback |

## 16. Ghi nhớ

- **HTTP/3 sử dụng QUIC/UDP**, còn HTTP/2/HTTP/1.1 qua HTTPS thường dùng TLS/TCP. Chuyển sang TCP là **một lựa chọn kết nối/giao thức khác**, không phải cùng kết nối QUIC được đổi kiểu.
- **TCP thành công, QUIC thất bại** chỉ xác nhận hai đường hoạt động khác nhau trong điều kiện thử; không tự nói rằng UDP bị chặn hay server lỗi. Cần kiểm soát **cùng hostname/IP/họ địa chỉ, nguồn, method, thời gian và backend**.
- `curl --http3-only` hữu ích khi bản curl có HTTP/3; `--http3` có thể fallback. **Luôn ghi phiên bản HTTP thực tế**, IP remote, status và lỗi.
- Tách **UDP/path** (ACL/NAT/MTU/congestion/đường về) khỏi **QUIC/TLS/HTTP3** (version/Retry/ALPN/transport params/stream/handler) bằng packet capture hai đầu và server logs.
- `ping`, `traceroute` và TCP port check không thay thế QUIC test. UDP port scan không nhận trả lời cũng không tự chứng minh cổng đóng.
- Nếu edge nhận Initial và handshake báo lỗi giao thức, điều tra QUIC/TLS; nếu handshake hoàn tất và HTTP 5xx, điều tra HTTP3/proxy/backend; nếu edge không nhận UDP và firewall log deny, điều tra chính sách mạng.
- **Không chỉnh firewall, tắt HTTP/3, đổi MTU hoặc tăng probe** theo phỏng đoán. Ghi từng bằng chứng, đề xuất thử phân biệt và chỉ sửa có phê duyệt, sau đó đo lại cả HTTP/3 và đường TCP đối chứng.

**Nguyên tắc cốt lõi:** việc HTTP chuyển sang TCP giúp bạn **khoanh vùng sự khác biệt**, không tự cung cấp nguyên nhân gốc. Một kết luận có giá trị phải nói rõ **gói QUIC đã đi tới đâu, handshake đã đến bước nào, HTTP request có vào ứng dụng không, và phép đối chứng TCP đã thực sự kiểm tra cùng đích hay chưa**.
