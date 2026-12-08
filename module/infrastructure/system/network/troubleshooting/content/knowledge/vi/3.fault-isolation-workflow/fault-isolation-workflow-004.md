# Thay đổi một yếu tố mỗi lần để kiểm chứng giả thuyết

## Mục tiêu bài học

Sau khi học, bạn có thể:

- Phân biệt **quan sát**, **giả thuyết** và **thử nghiệm có kiểm soát** trong chẩn đoán sự cố mạng.
- Chọn **một yếu tố cần thay đổi**, xác định các điều kiện phải giữ ổn định và chỉ số dùng để đánh giá kết quả.
- Thực hiện phép thử an toàn, có baseline, đối chứng, thời điểm, bằng chứng và cách quay lại trạng thái ban đầu.
- Diễn giải kết quả phù hợp với giới hạn của phép thử: biết đã khoanh vùng tới đâu, không khẳng định nguyên nhân khi chưa có đủ bằng chứng.
- Vận dụng phương pháp cho các lớp DNS, IP/routing, TCP, TLS và HTTP, kể cả hệ thống có NAT, proxy và load balancer.

Bài thuộc chương **Quy trình khoanh vùng** của mô-đun `NETWORK_TROUBLESHOOTING`. Mục đích của mô-đun là rèn quy trình chẩn đoán từ nhận diện triệu chứng, phạm vi ảnh hưởng tới đo đạc DNS, IP, routing, TCP, TLS và HTTP. Nguyên tắc xuyên suốt là **dùng bằng chứng để loại trừ giả thuyết trước khi thay đổi cấu hình**.

## 1. Vì sao cần thay đổi một yếu tố mỗi lần?

Giả sử ứng dụng không gọi được `https://api.example.com/health`. Một kỹ sư đồng thời đổi DNS resolver, tắt VPN, bỏ kiểm tra chứng chỉ TLS và mở thêm rule firewall. Sau đó yêu cầu thành công. Kết quả chỉ cho biết **một hoặc nhiều thay đổi trong nhóm trên đã ảnh hưởng tới kết quả**; không xác định được thay đổi nào là cần thiết hoặc liệu sự cố có tự hết trong thời gian thử hay không.

Cách điều tra hữu ích hơn là mỗi phép thử trả lời **một câu hỏi cụ thể**:

> Nếu giữ nguyên các điều kiện khác và chỉ thay đổi yếu tố X, chỉ số Y có thay đổi theo dự đoán hay không?

Ví dụ: “Cùng máy khách, cùng URL, cùng giao thức TCP/TLS, cùng thời điểm gần nhau, nếu kết nối tới IP A thay vì IP B thì tỉ lệ lỗi có khác không?”. Câu hỏi này giúp kiểm chứng giả thuyết rằng lỗi **gắn với đường đi hoặc điểm đích được chọn**. Nó chưa đủ để kết luận backend A hỏng vì thay IP cũng có thể thay tuyến mạng, load balancer hoặc chính sách firewall.

Trong chẩn đoán mạng, cần phân biệt ba hoạt động:

| Hoạt động | Ví dụ | Mục đích |
| --- | --- | --- |
| **Quan sát thụ động** | Đọc log, xem `ss`, packet capture, thống kê HTTP status | Xác định triệu chứng và dòng sự kiện mà chưa cố ý thay điều kiện. |
| **Thử nghiệm chủ động** | Gọi cùng URL với IP được chỉ định; dùng hai DNS resolver trong phép đo riêng | Đưa một điều kiện có kiểm soát vào hệ thống để thu thêm bằng chứng. |
| **Thay đổi vận hành** | Sửa cấu hình DNS, route, firewall hoặc timeout phục vụ người dùng thật | Can thiệp hệ thống; chỉ thực hiện khi đã có lý do, thẩm quyền và kế hoạch kiểm chứng/khôi phục. |

**“Thay đổi một yếu tố” không đồng nghĩa “phải sửa cấu hình production”.** Phần lớn giả thuyết có thể kiểm tra trước bằng lệnh quan sát, phép gọi thử hoặc môi trường cách ly. Khi buộc phải thay đổi vận hành, giới hạn phạm vi, chuẩn bị rollback và theo dõi tác động.

## 2. Mô hình một thử nghiệm khoanh vùng có kiểm soát

Một phép thử tốt gồm sáu thành phần:

1. **Giả thuyết có thể bác bỏ:** điều gì được cho là gây lỗi và dự đoán nào sẽ xuất hiện nếu đúng.
2. **Điểm xuất phát (baseline):** mô tả trạng thái hiện tại và kết quả đo trước khi can thiệp.
3. **Biến thay đổi:** một lựa chọn hoặc tham số được chủ ý điều chỉnh.
4. **Điều kiện đối chứng:** các yếu tố cố giữ nguyên hoặc ghi lại nếu không thể khống chế.
5. **Chỉ số kết quả:** điều quan sát được như DNS answer, TCP handshake, TLS verify, HTTP status, latency hoặc tỉ lệ lỗi.
6. **Kết luận có giới hạn:** giả thuyết được hỗ trợ, bị bác bỏ hay vẫn chưa phân biệt được; chỉ ra phép đo tiếp theo.

Sơ đồ thực hiện:

```mermaid
flowchart TD
    A["Ghi triệu chứng và phạm vi ảnh hưởng"] --> B["Thu baseline và bằng chứng"]
    B --> C["Nêu một giả thuyết có thể kiểm chứng"]
    C --> D["Chọn một yếu tố và điều kiện đối chứng"]
    D --> E["Thử có giới hạn, lưu timestamp và kết quả"]
    E --> F{"Kết quả phù hợp dự đoán?"}
    F -->|"Có"| G["Tăng mức tin cậy; kiểm tra giả thuyết thay thế"]
    F -->|"Không"| H["Bác bỏ hoặc sửa giả thuyết"]
    F -->|"Dữ liệu thiếu"| I["Cải thiện phép đo và thử lại"]
    G --> J["Khôi phục nếu có can thiệp, xác nhận trạng thái"]
    H --> J
    I --> D
    J --> K["Ghi kết luận và chọn bước điều tra tiếp"]
```

### 2.1. Ghi baseline đủ để tái hiện

Trước phép thử, cần biết chính xác:

- **Nguồn:** máy, ứng dụng/pod, IP nguồn, vị trí mạng, VPN/proxy, môi trường và nơi chạy lệnh.
- **Đích:** FQDN hoặc URL, IP thực sự kết nối, cổng đích, cổng nguồn nếu quan sát được; vị trí trước/sau NAT hoặc proxy.
- **Giao thức:** IPv4/IPv6, TCP/UDP; TLS và phiên bản HTTP nếu đã xác minh.
- **Thời gian:** mốc bắt đầu/kết thúc ISO 8601 có múi giờ, độ lệch đồng hồ nếu biết, số lần thử, khoảng xảy ra sự cố.
- **Kết quả:** mã thoát, lỗi nguyên văn, DNS answer, TCP/TLS/HTTP status, latency và request/trace ID nếu có.

Ví dụ, ghi “máy VPN A, `10.20.8.17`, `GET https://api.example.com/health`, TCP/443, `2026-12-08T09:42:17+07:00`, 6/10 lần timeout, mỗi lần có `remote_ip`” hữu ích hơn câu “mạng chập chờn”.

Nếu lỗi không ổn định, đo nhiều lần trong khoảng ngắn với **cùng điều kiện**, thống kê số lần thành công/thất bại; đừng lấy một kết quả bất thường làm baseline chắc chắn. Không có số mẫu cố định phù hợp cho mọi sự cố: chọn số lần đủ để nhận ra xu hướng nhưng tránh gây thêm tải lên hệ thống đang gặp sự cố.

### 2.2. Viết giả thuyết ở dạng kiểm chứng được

Một giả thuyết tốt có ba phần: **nguyên nhân nghi ngờ → dự đoán có thể đo → điều kiện có thể làm nó sai**.

| Phát biểu | Đánh giá |
| --- | --- |
| “Có lẽ hệ thống mạng lỗi.” | Quá rộng; không chỉ ra phép đo nào phân biệt đúng/sai. |
| “Có thể VPN bị vấn đề.” | Có hướng nhưng chưa nêu luồng và dự đoán. |
| “Nếu lỗi xảy ra trên đường egress VPN A, cùng đích TCP/443 sẽ timeout từ VPN A nhưng bắt tay thành công từ đường đối chứng; log egress phải giải thích khác biệt.” | Có thể đo và bác bỏ, dù cần kiểm soát việc hai nguồn có quyền truy cập giống nhau. |
| “Nếu chỉ IP `203.0.113.11` có vấn đề, các lần thử ghim IP đó sẽ lỗi nhiều hơn các lần ghim `203.0.113.10` từ cùng nguồn và cùng URL.” | Dự đoán rõ ràng; kết quả sẽ khoanh vùng theo IP/đường đi, chưa chỉ ra nguyên nhân cuối cùng. |

Trước mỗi lần thử, viết thêm: “**Nếu kết quả không như dự đoán, tôi sẽ kết luận gì?**”. Điều này giảm xu hướng chỉ chọn dữ kiện củng cố giả định ban đầu.

### 2.3. Chọn biến thay đổi và biến cần giữ nguyên

Giả sử đang kiểm tra ảnh hưởng của **địa chỉ IP đích được chọn**. Hãy giữ nguyên máy và mạng nguồn, FQDN, scheme, path, HTTP method, port, công cụ, timeout, proxy và thời gian thử càng gần nhau càng tốt. Chỉ ghim kết nối lần lượt vào IP A và IP B.

Ngược lại, nếu mục tiêu là so sánh **DNS resolver**, hãy giữ nguyên thiết bị nguồn và câu hỏi DNS (FQDN, record type, thời điểm gần nhau), sau đó truy vấn từng resolver. Phép thử này xác định **sự khác biệt về câu trả lời/độ trễ DNS**; chưa chứng minh chất lượng kết nối ứng dụng vì mỗi resolver có thể trả IP khác nhau.

Bảng gợi ý cách chọn điều kiện:

| Giả thuyết | Thay đổi chủ ý | Cố giữ nguyên | Điều có thể quan sát |
| --- | --- | --- | --- |
| Một IP đích có liên quan đến lỗi | IP kết nối, bằng `curl --resolve` khi đi trực tiếp | Nguồn, hostname/SNI, URL, TCP/443, timeout, proxy | IP nào có handshake/TLS/HTTP lỗi; không chứng minh ngay backend đó hỏng. |
| Hai DNS resolver trả kết quả khác | Resolver được truy vấn | Nguồn, FQDN, type A/AAAA, khoảng thời gian | Answer, TTL, response code, latency. |
| Lỗi chỉ liên quan HTTP path | Đường dẫn `/health` so với một endpoint đọc khác | Cùng IP, hostname, method, phiên xác thực nếu phù hợp | Mã HTTP, thời gian, request ID; ứng dụng có thể xử lý khác nhau. |
| Một thiết lập TLS không tương thích | Phiên bản TLS trong phép thử lab | IP:port, hostname/SNI, trust store, nguồn | Khả năng handshake và lỗi TLS; không nên hạ chuẩn TLS production để thử. |
| Lỗi phụ thuộc mạng truy cập | Nguồn qua VPN so với mạng văn phòng | Cùng FQDN/port và công cụ; ghi khác biệt DNS/egress | Mức ảnh hưởng theo nguồn; lưu ý mạng nguồn thay kéo theo route và policy. |

Một biến chủ ý vẫn có thể kéo theo nhiều hệ quả: đổi IP đích thường đổi đường định tuyến, thiết bị trung gian và backend; chuyển IPv4 sang IPv6 đổi cả địa chỉ, policy và đường đi. **Vì vậy phải diễn giải đúng mức khoanh vùng**, không gọi kết quả là chứng minh đơn nhất cho một thành phần.

## 3. Quy trình thực hành theo từng bước

### Bước 1 — Ưu tiên phép đo ít tác động

Bắt đầu bằng dữ liệu có sẵn: log DNS, log ingress/egress, HTTP status, session TCP, metric theo IP/backend, packet capture phạm vi hẹp. Chỉ thực hiện truy vấn chủ động sau khi biết nơi cần đo. Không xóa DNS cache, restart service, đổi route hay mở firewall chỉ để “xem có hết lỗi không”; những thao tác này làm mất baseline và có thể ảnh hưởng người dùng khác.

### Bước 2 — Tách câu hỏi theo lớp

Khi URL không truy cập được, có thể đặt các câu hỏi độc lập theo thứ tự:

| Lớp | Câu hỏi có thể kiểm chứng | Bằng chứng nên thu |
| --- | --- | --- |
| DNS | Tên miền được phân giải ra IP nào, bằng resolver nào, lúc nào? | Record A/AAAA/CNAME, status/rcode, TTL, response time. |
| IP/routing | Máy nguồn dự định gửi gói qua interface và next hop nào? | `ip route get`, route table, trace tại các hop nếu được phép. |
| TCP | SYN có được phản hồi? Có RST, timeout hay retransmission không? | Socket state, `tcpdump`/Wireshark, log firewall/NAT. |
| TLS | TCP đã thông; TLS handshake và xác thực chứng chỉ đến đâu? | Lỗi TLS, tên SNI, tên trên cert, chain, phiên bản TLS, thời gian hệ thống. |
| HTTP | TLS thông nhưng server trả trạng thái gì? Có khác nhau theo path/header/backend không? | HTTP status, latency, request ID, proxy/backend logs. |

Không dùng `ping` thành công để coi là TCP/443, TLS hoặc HTTP đã thông. ICMP có thể bị chặn mà TCP vẫn hoạt động. Tương tự, HTTP 503 là **phản hồi ứng dụng/gateway**; nó không cùng loại với TCP connect timeout.

### Bước 3 — Xác định điều kiện thử, dữ liệu và tiêu chí dừng

Trước khi chạy, ghi:

- Thử ở **nguồn nào**, trong **khoảng thời gian nào**, với bao nhiêu yêu cầu tối đa.
- Yếu tố nào thay đổi; những gì phải giữ giống hệt hoặc ghi nhận nếu khác.
- **Chỉ số chính** (ví dụ TCP connect timeout 3 giây; HTTP status 200; tỷ lệ 5xx; TLS verify) và dấu hiệu quyết định bước tiếp.
- Cách trả lại trạng thái cũ nếu đã sửa cấu hình hoặc dùng override tạm thời.
- Ngưỡng dừng khi tạo thêm lỗi, tải bất thường hoặc dữ liệu không còn so sánh được.

**Lưu ý:** thử nghiệm “không đổi cấu hình” vẫn có thể tạo tải. Với hệ thống nhạy cảm, dùng endpoint đọc nhẹ và tần suất thấp; phối hợp với chủ dịch vụ nếu việc đo có khả năng ảnh hưởng.

### Bước 4 — Chạy thử và ghi cả kết quả âm tính

Nên ghi mã thoát, kết quả của cả lần **thành công** và **thất bại**. Nếu điều kiện thay đổi theo thời gian (load, bản ghi DNS, deploy), xen kẽ đối chứng: A → B → A → B hoặc A → B → A. Chạy tất cả A lúc ít tải rồi tất cả B lúc cao điểm có thể gây nhầm sự khác biệt theo **thời gian** thành do biến B.

Với phép thử sinh thay đổi vận hành, đo trước → thay **một** tham số trong phạm vi nhỏ → đo lại → rollback → đo lại. Nếu không thể rollback vì đang xử lý khẩn cấp, phải ghi rõ quyết định, phạm vi và dữ liệu trước/sau; lúc đó bằng chứng thực nghiệm thường yếu hơn do thiếu đối chứng phục hồi.

### Bước 5 — Đánh giá mức độ hỗ trợ giả thuyết

Sau khi thử, dùng một trong ba mô tả:

- **Được hỗ trợ:** dữ liệu thay đổi theo dự đoán, lặp lại được, chưa thấy yếu tố gây nhiễu lớn; cần bằng chứng bổ sung nếu muốn xác định nguyên nhân gốc.
- **Bị bác bỏ trong điều kiện đã thử:** dự đoán không xuất hiện; xem xét giả thuyết khác hoặc xác định lại phạm vi.
- **Chưa đủ kết luận:** số mẫu ít, kết quả ngắt quãng, điều kiện thay đổi ngoài kiểm soát, hoặc kết quả đo chỉ chứng minh một lớp khác.

Tránh kết luận “firewall chặn” chỉ vì thấy SYN mà không thấy SYN-ACK tại máy khách: mất phản hồi cũng có thể do route, NAT, chính server hoặc chiều trả về. Cần so packet capture/log tại các điểm trung gian, cùng mốc thời gian và flow.

## 4. Thực hành có kiểm soát: một FQDN trả về hai IP

### Bối cảnh và giả thuyết

Một máy Linux trong mạng thử nghiệm truy cập `https://api.example.com/health` qua TCP/443 và thỉnh thoảng timeout. DNS của máy có thể trả hai IPv4:

```text
api.example.com.  A  203.0.113.10
api.example.com.  A  203.0.113.11
```

Đây là địa chỉ thuộc dải dành cho tài liệu; thực hành phải thay bằng địa chỉ thật của hệ thống được phép đo. Giả thuyết: **sự cố liên quan đến một trong hai IP đích/đường đi cụ thể**.

Biến cần kiểm tra là **IP được chọn làm TCP destination**. Giữ nguyên máy, VPN, proxy policy, FQDN, URL, TCP port, HTTP method, timeout và công cụ.

### Thu baseline

Trên Linux, lấy thời gian, địa chỉ và DNS:

```bash
date --iso-8601=seconds
ip -br addr
getent ahostsv4 api.example.com
dig +time=2 +tries=1 api.example.com A
```

Để tránh proxy tự động thay đổi đối tượng đo, ví dụ dưới đây giả định luồng **trực tiếp**, và cùng thêm `--noproxy '*'` cho **mọi** lệnh `curl`. Nếu ứng dụng đang gặp lỗi thực sự dùng proxy, phải thử qua đúng proxy của ứng dụng thay vì coi phép thử trực tiếp là tương đương.

Lệnh baseline:

```bash
date --iso-8601=seconds
curl --noproxy '*' -sS -o /dev/null --connect-timeout 3 --max-time 8 \
  -w 'remote=%{remote_ip} code=%{http_code} tcp_s=%{time_connect} tls_total_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.com/health
```

`remote_ip` ghi đích thực sự được chọn. `time_connect` là thời gian tới khi hoàn tất TCP connect; `time_appconnect` tính từ đầu đến khi hoàn tất kết nối TLS, **không phải chỉ riêng** thời gian TLS. Với kết nối thất bại sớm, trường thời gian của bước sau có thể bằng 0. Ghi cả mã thoát và thông báo lỗi của `curl`; HTTP status `000` không phải mã HTTP do server trả về.

### Thử A và B: giữ hostname/SNI, thay IP đích

Phép thử A:

```bash
date --iso-8601=seconds
curl --noproxy '*' -sS -o /dev/null --connect-timeout 3 --max-time 8 \
  --resolve api.example.com:443:203.0.113.10 \
  -w 'remote=%{remote_ip} code=%{http_code} tcp_s=%{time_connect} tls_total_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.com/health
```

Phép thử B (chỉ thay IP được ghim):

```bash
date --iso-8601=seconds
curl --noproxy '*' -sS -o /dev/null --connect-timeout 3 --max-time 8 \
  --resolve api.example.com:443:203.0.113.11 \
  -w 'remote=%{remote_ip} code=%{http_code} tcp_s=%{time_connect} tls_total_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.com/health
```

`--resolve` buộc `curl` dùng IP chỉ định cho cặp hostname:port, trong khi URL vẫn là `api.example.com`; vì vậy hostname phục vụ HTTP và TLS SNI thông thường vẫn được giữ. Không dùng `https://203.0.113.10/` để thay thế vì cách đó có thể đồng thời thay hostname, SNI và kiểm tra chứng chỉ. Không bỏ qua chứng chỉ bằng `-k` để cho qua một phép thử thất bại: như vậy lại thêm một yếu tố thay đổi.

Lặp A/B vài lần với tải nhỏ, ghi kết quả vào bảng; nếu nghi ngờ biến động thời gian, thử theo thứ tự A–B–A–B và so sánh.

**Ví dụ dữ liệu giả định (không phải kết quả thực đo):**

| Lần thử | IP ghim | Kết quả | Chứng cứ |
| --- | --- | --- | --- |
| A1 | `203.0.113.10` | HTTP 200 | TCP/TLS hoàn tất, 180 ms |
| B1 | `203.0.113.11` | TCP timeout | Không hoàn tất TCP connect trong 3 s |
| A2 | `203.0.113.10` | HTTP 200 | TCP/TLS hoàn tất, 195 ms |
| B2 | `203.0.113.11` | TCP timeout | Không hoàn tất TCP connect trong 3 s |

**Kết luận phù hợp:** hiện tượng lỗi có tương quan mạnh với việc chọn `203.0.113.11` từ nguồn đã kiểm tra; lỗi xuất hiện trước khi hoàn tất TCP. **Chưa thể kết luận** server `.11` bị tắt hay firewall nào chặn, vì IP đó có thể gắn với một tuyến, ACL, NAT hoặc thiết bị đích khác. Bước tiếp theo là so route và gói SYN/SYN-ACK qua hai IP tại các điểm quan sát, hoặc đối chiếu log LB/firewall theo thời gian.

**Nếu cả A và B đều thành công** nhưng baseline vẫn lỗi ngắt quãng, không ép giả thuyết ban đầu cho khớp. Kiểm tra lại tính đại diện của baseline, IPv6/AAAA, proxy, cache, DNS answer khác, connection reuse hoặc biến động thời gian.

## 5. Một ví dụ khác: tách TCP và TLS, không đổi nhiều tham số

Tình huống: một yêu cầu HTTPS có thể thiết lập TCP nhưng thất bại khi xác thực TLS. Có người đề nghị tăng timeout, đổi DNS và tắt verify chứng chỉ đồng thời. Điều đó sẽ che mất bằng chứng.

Thay vào đó:

1. Giữ nguyên hostname, IP/port, nguồn và đường mạng; ghi phép thử HTTP bình thường cùng thông báo lỗi chứng chỉ.
2. Kiểm tra kết nối TCP có hoàn tất hay không bằng log kết nối hoặc packet capture. Nếu TCP hoàn tất, lỗi không nằm ở bước tạo TCP session trong lần thử đó.
3. Đọc chi tiết lỗi TLS: hostname không khớp, chứng chỉ hết hạn, không tìm được CA, lỗi thời gian hệ thống hay bất tương thích phiên bản. Kiểm tra chain và SNI ở **cùng đích**.
4. Chỉ thay **một** yếu tố trong môi trường kiểm chứng, chẳng hạn chọn một trust store hợp lệ khác có chủ đích; so kết quả nhưng giữ nguyên IP, SNI và TLS policy. Không biến thao tác bỏ verify thành “cách sửa” production.
5. Đối chiếu chứng cứ server/gateway và certificate chain để xác định điều kiện nào đã khiến xác thực khác đi.

Ví dụ, `openssl s_client` có thể hiển thị thông tin handshake tới một đích cố định:

```bash
openssl s_client -connect 203.0.113.20:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error < /dev/null
```

Đừng chỉ nhìn dòng “CONNECTED”: việc tạo TCP socket không đồng nghĩa chứng chỉ hợp lệ. Cần kiểm tra thông báo verify, chain, thời hạn, hostname và kết quả handshake. Lệnh trên dùng dải IP tài liệu; bản thực hành phải sử dụng endpoint được phép kiểm tra.

## 6. Những yếu tố gây nhiễu thường gặp trong mạng

Không phải lúc nào mọi thứ ngoài biến chủ ý cũng giữ nguyên được. Khi không thể khống chế, **ghi lại** để hạn chế kết luận sai.

| Yếu tố gây nhiễu | Cách tác động | Cách giảm tác động |
| --- | --- | --- |
| DNS TTL/cache, nhiều A/AAAA | Mỗi lần thử có thể chọn IP khác. | Ghi IP thực dùng; dùng ghim IP có chủ đích cho phép thử so IP; ghi TTL/resolver. |
| Load balancer, CDN, anycast | Cùng FQDN/IP có thể dẫn tới backend hoặc edge khác. | Ghi request ID, điểm vào, backend ID nếu log có, thời điểm. |
| Proxy, VPN, NAT | 5-tuple phía server khác phía client; có thể thêm hop, policy. | Ghi đường đi và điểm quan sát; không so phép thử trực tiếp với phép thử qua proxy mà không nêu khác biệt. |
| Retry/keep-alive/connection pool | Một lời gọi có thể tái sử dụng connection hoặc tự retry. | Ghi cấu hình retry, kết nối mới/cũ, request ID; kiểm tra log/capture thực tế. |
| IPv4 so với IPv6 | Khác IP, route, chính sách và thiết bị đích. | Ghi IP family và coi đây là so sánh hai **nhánh đường đi**, chưa chứng minh một nguyên nhân duy nhất. |
| Deploy/rollout/traffic spike | Hệ thống thay đổi trong lúc A/B. | Thử đối chứng xen kẽ, gắn timestamp, đối chiếu log deploy và tải. |
| Đồng hồ giữa các host lệch | Log ghép sai thứ tự sự kiện. | Ghi múi giờ/UTC offset và tình trạng đồng bộ NTP. |
| Bộ đệm/timeout khác nhau | Kết quả khác dù đường mạng tương tự. | Giữ nguyên timeout, cookie/header cần thiết, method, URL và cấu hình client. |
| Hạn chế quyền/ACL theo nguồn | Hai mạng không có cùng chính sách truy cập. | So chính sách và identity, không coi hai nguồn là đối chứng hoàn toàn tương đương. |

Trong hệ thống phân tán, “mỗi lần một yếu tố” là **nguyên tắc thiết kế phép thử**. Một biến logic như “IP đích” đôi khi kéo theo nhiều thay đổi vật lý. Khi cần kết luận sâu hơn, kết hợp số liệu ở nhiều lớp và nhiều điểm quan sát để loại trừ yếu tố gây nhiễu.

## 7. Ghi lại thí nghiệm để người khác kiểm chứng được

Mỗi thử nghiệm nên có **bản ghi độc lập**. Ví dụ mẫu:

```yaml
experiment_id: NET-20261208-004
incident: "HTTPS timeout ngắt quãng từ VPN A"
hypothesis: "Lỗi gắn với IP đích 203.0.113.11 hoặc đường tới IP đó"
predicted_result: "Cùng client/URL, kết nối .11 timeout nhiều hơn .10"
source:
  host: "vpn-client-07"
  ip_before_nat: "10.20.8.17"
  vpn: "VPN A"
  proxy: "không dùng trong phép đo này"
destination:
  fqdn: "api.example.com"
  url: "https://api.example.com/health"
  transport: "TCP"
  port: 443
  addresses_tested: ["203.0.113.10", "203.0.113.11"]
controlled_conditions:
  - "cùng host và network"
  - "cùng URL, HTTP method GET, TLS SNI"
  - "curl direct với --noproxy '*', timeout 3/8 giây"
changed_factor: "IP đích được ghim bằng --resolve"
baseline: "6/10 phép thử DNS bình thường timeout; remote_ip đã ghi"
samples:
  - { time: "2026-12-08T09:42:17+07:00", target: "203.0.113.10", outcome: "HTTP 200" }
  - { time: "2026-12-08T09:42:32+07:00", target: "203.0.113.11", outcome: "TCP timeout" }
  - { time: "2026-12-08T09:42:48+07:00", target: "203.0.113.10", outcome: "HTTP 200" }
  - { time: "2026-12-08T09:43:03+07:00", target: "203.0.113.11", outcome: "TCP timeout" }
interpretation: "Hỗ trợ giả thuyết liên quan IP/đường .11; chưa xác định hop gây mất gói"
remaining_uncertainty: "Chưa có capture phía egress và phía đích"
next_test: "So SYN/SYN-ACK tại hai điểm mạng cho đúng flow và timestamp"
rollback: "Không thay đổi cấu hình; bỏ tham số --resolve sau thử nghiệm"
```

Bản ghi trên chỉ minh họa cấu trúc, **không phải kết quả được đo từ hệ thống thật**. Với incident thực, đính kèm bằng chứng cần thiết (log, thống kê, trace/request ID, filter capture) sau khi che token, cookie, dữ liệu cá nhân và các chi tiết nhạy cảm. Không lưu nguyên `curl -v` chứa header xác thực vào ticket công khai.

Khi nhiều nhóm cùng xử lý, một bảng theo dõi chung sẽ tránh lặp lại phép thử và giúp phản biện giả thuyết:

| Giả thuyết | Phép thử/biến đổi | Bằng chứng | Kết luận tạm thời | Bước tiếp |
| --- | --- | --- | --- | --- |
| DNS resolver X trả IP sai | So answer resolver X/Y tại cùng client | A record, rcode, TTL, timestamp | Có/không có khác biệt DNS | Kiểm tra đường đến IP tương ứng |
| IP .11 bị lỗi TCP | Ghim IP .10/.11, giữ URL/SNI | Mã thoát, packet SYN/SYN-ACK | Lỗi liên quan IP/đường .11 | Capture tại egress và đích |
| HTTP chỉ lỗi ở một backend | So request ID và backend log | HTTP status, backend ID | Backend nào gắn với lỗi | Kiểm tra upstream theo ID |

## 8. Những sai lầm cần tránh

**Đổi nhiều tham số cùng lúc.** Ví dụ vừa đổi DNS vừa tắt proxy rồi gọi lại URL. Nếu thành công, bạn không biết điều nào quyết định. Tách thành các thử nghiệm nối tiếp hoặc xây bảng nhiều biến có kế hoạch rõ ràng khi một yếu tố đơn lẻ không đủ.

**Đọc kết quả vượt quá phạm vi phép thử.** `curl --resolve` tới IP A thành công không chứng minh DNS hỏng; nó chỉ chứng minh đường thực thi tới IP A với hostname đã cho có thể thành công trong lần đó. Cần kiểm tra DNS answer, IP thực dùng ở lần lỗi và đường tới các IP còn lại.

**Không lưu baseline hoặc mốc thời gian.** Kết nối phục hồi do deploy/traffic giảm có thể trùng lúc thử nghiệm. Lưu số liệu trước/sau và lặp đối chứng để phân biệt.

**Nhầm khác biệt định tuyến với khác biệt ứng dụng.** Hai IP hoặc hai VPN có thể đi qua các firewall, NAT, proxy và backend khác nhau. Nếu chưa đối chiếu flow/hop, chỉ kết luận ở mức “lỗi gắn với nhánh đường đi này”.

**Dùng biện pháp bỏ bảo vệ làm kết quả hợp lệ.** Tắt TLS verification, mở `0.0.0.0/0` hoặc vô hiệu firewall có thể che lỗi và tăng rủi ro. Phép thử cần giới hạn và được phê duyệt khi có ảnh hưởng hệ thống; ưu tiên thu log và thử nghiệm không can thiệp.

**Bỏ qua dữ liệu đi ngược dự đoán.** Một lần thành công trên nhánh nghi lỗi là thông tin có giá trị. Ghi lại và xem giả thuyết có cần sửa thành “ngắt quãng dưới tải” hay không.

## 9. Bài tập thực hành và đáp án định hướng

**Tình huống:** Một ứng dụng nội bộ đôi khi nhận `HTTP 502` khi gọi `https://orders.example.com/status`. Bạn thấy hai bản ghi A nhưng chưa biết lỗi gắn với IP nào. Một đồng nghiệp đề xuất: “Đổi DNS sang resolver công cộng, tăng timeout và restart gateway cùng lúc”.

**Yêu cầu:**

1. Viết một giả thuyết có thể bác bỏ mà **không đoán chắc** DNS là nguyên nhân.
2. Nêu một biến thay đổi, ít nhất năm điều kiện giữ nguyên và chỉ số kết quả.
3. Mô tả cách thử A–B–A–B tại mức request, ghi thời gian và IP thực tế.
4. Nếu IP A trả 200 còn IP B trả 502 ở nhiều lần thử, kết luận nào hợp lệ? Chưa được kết luận điều gì?
5. Nếu cả A và B đều trả 200 trong khi người dùng vẫn báo 502, bước kiểm chứng tiếp là gì?

**Đáp án định hướng:** Giả thuyết có thể là “lỗi HTTP 502 liên quan đến một IP/nhánh upstream được lựa chọn”. Ghim từng IP qua cùng FQDN và URL, giữ nguồn, mạng, method, TLS/SNI, port, proxy, timeout và thời gian thử gần nhau; ghi HTTP status, thời lượng, `remote_ip` và request ID. Nếu 502 gắn ổn định với IP B, có cơ sở ưu tiên kiểm tra gateway/upstream của nhánh B, **chưa** đủ để khẳng định DNS hỏng hoặc backend cụ thể gây lỗi. Nếu cả hai IP ghim đều thông, kiểm tra tính đại diện của endpoint, IP thực của người dùng, IPv6, proxy, connection reuse, những IP chưa thử, tải và thời điểm tái hiện. Không restart gateway hoặc đổi DNS production khi bằng chứng chưa chỉ ra nhu cầu đó.

## Kết luận vận dụng

Trước mỗi thao tác chẩn đoán, hãy tự trả lời được năm câu: **Đang kiểm chứng giả thuyết nào? Thay đổi chính xác điều gì? Giữ nguyên hoặc ghi lại điều gì? Đo kết quả nào? Nếu kết quả khác dự đoán thì làm gì tiếp?** Khi trả lời được, mỗi phép thử đều làm giảm bất định về nguyên nhân. Khi chưa trả lời được, hãy bổ sung quan sát và log trước khi can thiệp cấu hình.
