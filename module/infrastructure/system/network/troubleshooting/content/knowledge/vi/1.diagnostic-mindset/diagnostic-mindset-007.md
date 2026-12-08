# Chẩn đoán dựa trên giả thuyết, phép thử và bằng chứng có thể đối chiếu

Khi người dùng nói “mạng bị lỗi”, đó mới là **triệu chứng**, chưa phải nguyên nhân. Cùng một thông báo *không truy cập được dịch vụ* có thể xuất phát từ DNS trả sai địa chỉ, máy khách chọn sai tuyến, kết nối TCP bị chặn, chứng chỉ TLS không hợp lệ, proxy trả lỗi hoặc ứng dụng phía sau xử lý quá chậm. Chỉnh DNS, mở firewall hay khởi động lại dịch vụ khi chưa có bằng chứng có thể làm triệu chứng tạm biến mất nhưng đồng thời xóa dấu vết và tạo thêm sự cố.

Trong tư duy chẩn đoán mạng, mục tiêu là chuyển từ phỏng đoán sang một chuỗi có thể kiểm chứng: **quan sát → lập giả thuyết → thiết kế phép thử → thu bằng chứng → đối chiếu → cập nhật kết luận**. Cách làm này áp dụng từ máy cá nhân, mạng doanh nghiệp, VPN đến dịch vụ chạy trong container hoặc trên cloud.

## 1. Phân biệt triệu chứng, giả thuyết và bằng chứng

| Thành phần | Câu hỏi cần trả lời | Ví dụ với `https://api.example.net/health` |
|---|---|---|
| **Triệu chứng** | Điều gì thực sự đã được quan sát? | Từ mạng văn phòng, 8/10 yêu cầu trả HTTP 504 trong khoảng 5 giây; từ mạng khác chưa ghi nhận lỗi. |
| **Giả thuyết** | Cơ chế nào *có thể* tạo ra triệu chứng? | Kết nối từ gateway đến một backend bị timeout. |
| **Dự đoán** | Nếu giả thuyết đúng, ta sẽ thấy tín hiệu gì? | Client vẫn thiết lập được TCP/TLS với gateway; log gateway có timeout khi gọi upstream. |
| **Phép thử** | Làm gì để kiểm tra dự đoán? | Dùng `curl` đo từng giai đoạn; tra log gateway theo request ID; thử truy cập backend từ chính gateway. |
| **Bằng chứng** | Dữ liệu đo được, có nguồn và thời điểm? | `http_code=504`, thời gian tới byte đầu tiên ~5 giây; log `upstream connect timeout` ở cùng request ID. |
| **Kết luận tạm thời** | Bằng chứng ủng hộ hoặc bác bỏ phần nào? | Đường client → gateway hoạt động cho phép thử đó; cần khoanh vùng đoạn gateway → backend. |

Một phát biểu tốt có cấu trúc: **“Vì quan sát A và B được ghi ở cùng thời điểm, giả thuyết H phù hợp hơn; phép thử C tiếp theo sẽ phân biệt H với giả thuyết còn lại.”** Tránh phát biểu “chắc do firewall” chỉ vì thấy timeout: timeout mô tả *kết quả*, không định danh thiết bị hoặc thành phần gây ra nó.

**Giả thuyết hữu ích phải có khả năng bị bác bỏ.** Ví dụ “mạng có vấn đề” quá rộng, không dẫn tới phép thử rõ ràng. “DNS nội bộ trả IP cũ cho tên dịch vụ” cụ thể hơn: nếu tên dịch vụ liên tục phân giải về IP đã xác minh là đúng trên cùng bộ phân giải, ta có lý do giảm ưu tiên giả thuyết đó (dù vẫn cần xét cache, nhiều bản ghi và các lần thử khác).

## 2. Quy trình chẩn đoán bảy bước

### Bước 1 — Định nghĩa hiện tượng bằng số liệu

Ghi **ai, ở đâu, truy cập gì, bằng giao thức nào, bắt đầu lúc nào, tần suất bao nhiêu và tác động ra sao**. Thay “API rất chậm” bằng “`GET /health` qua HTTPS có p95 khoảng 6 giây trên 20 lượt thử từ VPN lúc 09:10–09:15 ICT; bình thường dưới 300 ms”. Nếu chỉ có vài lượt thử, ghi đúng cỡ mẫu và không gọi đó là p95 đáng tin cậy.

Phải mô tả cả **phạm vi ảnh hưởng**: một máy hay nhiều máy, một subnet hay toàn bộ mạng, IPv4 hay IPv6, một tên miền hay mọi tên miền, một URL hay toàn bộ dịch vụ, lỗi liên tục hay gián đoạn. Với lỗi không liên tục, ghi tỷ lệ thành công trên số lượt thử và khoảng thời gian đo.

### Bước 2 — Tạo mẫu đối chứng và mốc bình thường

Tìm ít nhất một trường hợp hoạt động tốt có thể so sánh: cùng URL từ mạng khác, cùng máy đến endpoint khác, cùng dịch vụ tại thời điểm trước sự cố, hoặc cùng request đến backend khác. Mốc bình thường (*baseline*) nên dựa trên đo đạc hoặc số liệu giám sát, không dựa vào cảm giác.

Khi so sánh, cố gắng chỉ thay **một biến**: vị trí máy khách, DNS resolver, đích IP hoặc đường truyền. Giữ cố định hostname, cổng, giao thức, phương thức HTTP, đường dẫn, header liên quan, trạng thái đăng nhập và thời gian đo gần nhau. So sánh truy cập từ VPN với truy cập qua 4G đồng thời thay cả tài khoản và URL sẽ khó xác định biến nào tạo ra khác biệt.

### Bước 3 — Vẽ chuỗi phụ thuộc tối thiểu

Một yêu cầu HTTPS điển hình có các chặng logic:

```text
Ứng dụng client
    │
    ├─ Phân giải tên: DNS / local cache / hosts file
    ├─ Chọn IP nguồn, interface và route
    ├─ Đi qua NAT, firewall, VPN, proxy, load balancer (nếu có)
    ├─ Bắt tay TCP tới cổng đích
    ├─ Bắt tay TLS: SNI, chứng chỉ, CA, hostname
    ├─ HTTP: Host, đường dẫn, xác thực, mã trạng thái
    └─ Gateway → upstream/backend → dữ liệu phụ thuộc
```

Sơ đồ này **không** có nghĩa mọi luồng đều qua đủ thành phần. Ví dụ HTTP proxy có thể tự phân giải tên đích; VPN có thể dùng split DNS; HTTP/3 dùng QUIC trên UDP thay cho TCP. Vì vậy trước tiên cần xác minh đường thực tế của phép thử: có proxy không, địa chỉ nào được kết nối, sử dụng IPv4 hay IPv6, giao thức nào được thương lượng.

### Bước 4 — Liệt kê các giả thuyết cạnh tranh

Ưu tiên những giả thuyết giải thích được **cả lỗi lẫn trường hợp hoạt động bình thường**. Không cần ghi hàng chục nguyên nhân; thường 3–5 giả thuyết phân biệt được đã đủ để bắt đầu. Xếp ưu tiên theo mức phù hợp với phạm vi ảnh hưởng, bằng chứng hiện có, chi phí và độ an toàn của phép thử.

### Bước 5 — Chọn phép thử có sức phân biệt lớn

Phép thử tốt tạo kết quả khác nhau nếu các giả thuyết khác nhau đúng. Ví dụ `ping` không trả lời **không phân biệt được** máy đích mất mạng với việc ICMP bị lọc. Trong khi đó, thiết lập TCP thành công tới cổng 443 từ đúng máy đang gặp lỗi là bằng chứng cụ thể rằng kết nối TCP đến đích đó hoạt động *tại thời điểm thử*. Một kết quả thành công không chứng minh mọi kết nối, mọi backend hoặc mọi thời điểm đều tốt.

Đặt trước câu hỏi: “Nếu ra kết quả X thì tôi loại bớt giả thuyết nào? Nếu ra Y thì kiểm tra tiếp ở đâu?”. Nếu không trả lời được, phép thử có thể chỉ tạo thêm dữ liệu mà không giảm bất định.

### Bước 6 — Ghi dấu vết và đối chiếu từ nhiều nguồn

Lưu thời điểm kèm múi giờ, vị trí đo, lệnh và tham số, IP/hostname đích, mã lỗi, thời gian đo, log tương ứng và request/trace ID nếu có. Ưu tiên **bằng chứng độc lập**: kết quả ở client, log reverse proxy, log backend, quan sát gói tin tại hai đầu. Hai dòng log từ cùng một nguồn không phải lúc nào cũng là hai xác nhận độc lập.

### Bước 7 — Cập nhật kết luận rồi mới can thiệp

Phân biệt ba mức: **đã xác nhận**, **được ủng hộ nhưng chưa loại trừ hết**, và **chưa đủ dữ liệu**. Khi cần sửa cấu hình, ghi thay đổi, dự kiến tín hiệu phục hồi, cách hoàn tác và cách kiểm tra không gây tác dụng phụ. Sau khắc phục, lặp lại phép thử ban đầu trên nhóm bị lỗi và đối chứng; không coi một lần `curl` thành công là đủ chứng minh lỗi gián đoạn đã hết.

## 3. Tạo ma trận giả thuyết trước khi chạy lệnh

Giả sử một client không mở được `https://api.example.net/health`. Bảng dưới đây chỉ ra phép thử nào giúp phân biệt nguyên nhân:

| Giả thuyết | Dự đoán nếu đúng | Phép thử và bằng chứng cần thu | Điều **chưa thể** kết luận |
|---|---|---|---|
| **H1 — DNS sai, lỗi hoặc không nhất quán** | IP trả về khác với bản ghi đã xác minh; có `SERVFAIL`/`NXDOMAIN`; hoặc lỗi thay đổi theo resolver. | `dig`/`nslookup`; xem mã trả lời, TTL, CNAME, A/AAAA; so sánh resolver và máy đối chứng. | IP khác nhau luôn là sai: CDN, cân bằng tải, split-horizon DNS có thể hợp lệ. |
| **H2 — Route, firewall hoặc TCP có vấn đề** | Không hoàn tất TCP handshake hoặc kết nối đi sai tuyến từ vị trí đang lỗi. | Kiểm tra route, `nc`/`Test-NetConnection`, bắt gói SYN/SYN-ACK ở điểm phù hợp. | `ping` timeout không chứng minh TCP/443 bị chặn; một timeout không xác định firewall nào gây lỗi. |
| **H3 — TLS không hợp lệ** | TCP kết nối được nhưng TLS lỗi xác minh, hostname, thời gian chứng chỉ hoặc thương lượng. | `openssl s_client` với SNI và kiểm tra hostname; `curl -v` giữ xác minh chứng chỉ. | Không dùng `curl -k` rồi kết luận TLS đã được sửa; cờ này bỏ qua bước kiểm chứng. |
| **H4 — HTTP/gateway/backend lỗi** | TCP và TLS thành công nhưng trả 5xx, phản hồi chậm hoặc ngắt trong khi xử lý yêu cầu. | Ghi HTTP status, latency, response headers, request ID; tra log gateway và backend cùng thời điểm. | HTTP 504 riêng lẻ chưa chỉ ra ứng dụng, mạng upstream hay giới hạn timeout là nguyên nhân cuối. |
| **H5 — Lỗi chỉ ở client hoặc proxy** | Máy/mạng khác thành công; client lỗi có cấu hình proxy, cache, phiên bản giao thức hoặc chính sách khác. | So sánh `curl -v`, biến môi trường proxy, VPN, hosts file, IPv4/IPv6 và kết quả từ máy đối chứng. | Truy cập từ mạng khác thành công không chứng minh đường đang lỗi cũng thông suốt. |

Một giả thuyết có thể đúng đồng thời với giả thuyết khác. Ví dụ DNS chọn IP của một node lỗi, còn node đó đang gặp lỗi TCP. Phương pháp này dùng để **thu hẹp từng tầng**, không ép tìm một nguyên nhân duy nhất ngay từ đầu.

## 4. Bộ phép thử thực hành theo từng tầng

Các tên `api.example.net`, địa chỉ `203.0.113.10` và IP nội bộ dưới đây chỉ là **giá trị minh họa**; thay bằng địa chỉ thuộc hệ thống được phép kiểm tra. Chạy lệnh tại **đúng nơi phát sinh lỗi** trước khi chuyển sang gateway hoặc máy đối chứng.

### 4.1. DNS: xác minh câu trả lời, nguồn trả lời và cache

Trên Linux/macOS khi có `dig`:

```bash
dig api.example.net A +time=2 +tries=1
dig api.example.net AAAA +time=2 +tries=1
dig @10.0.0.53 api.example.net A +time=2 +tries=1
getent ahosts api.example.net           # Linux: xem kết quả qua NSS của hệ điều hành
```

Trên Windows:

```powershell
nslookup api.example.net
Resolve-DnsName api.example.net -Type A
ipconfig /displaydns
```

Ghi resolver thực tế, mã phản hồi (`NOERROR`, `NXDOMAIN`, `SERVFAIL`), IP, TTL, thời điểm, trạng thái cache và chuỗi CNAME nếu có. `dig` trực tiếp hỏi DNS, còn ứng dụng có thể dùng hosts file, cache của runtime, DNS qua HTTPS hoặc proxy; vì thế kết quả `dig` không luôn trùng đường phân giải của ứng dụng. Nếu nhiều địa chỉ A/AAAA, phải kiểm tra IP **thực sự được chọn** khi yêu cầu thất bại.

Để phân biệt vấn đề DNS với vấn đề tại một IP cụ thể, có thể cố định ánh xạ tên → IP cho một lần thử HTTPS:

```bash
curl -v --resolve api.example.net:443:203.0.113.10 \
  --connect-timeout 3 --max-time 10 https://api.example.net/health
```

`--resolve` giữ hostname trong URL nên vẫn gửi HTTP Host và TLS SNI phù hợp, trong khi chủ động chọn IP cho kết nối trực tiếp. Kiểm tra trước xem `curl` có dùng proxy hay không; khi có proxy, cách phân giải và điểm thiết lập kết nối có thể thay đổi, làm phép so sánh mất ý nghĩa. Kết quả thành công khi cố định IP chỉ **ủng hộ** giả thuyết về phân giải/điều phối đích, vẫn cần đối chiếu DNS, tình trạng từng node và chính sách mạng.

### 4.2. IP, route và TCP: thử đúng cổng dịch vụ

Trên Linux:

```bash
ip -br addr
ip route get 203.0.113.10
nc -vz -w 3 api.example.net 443
```

Trên Windows PowerShell:

```powershell
ipconfig /all
route print
Test-NetConnection api.example.net -Port 443 -InformationLevel Detailed
```

`ip route get` cho biết kernel dự kiến dùng route, interface và IP nguồn cho đích cụ thể; không khẳng định các thiết bị giữa đường sẽ chuyển tiếp thành công. `nc` hoặc `Test-NetConnection` thành công xác nhận **TCP connect** ở thời điểm đo, nhưng chưa chứng minh TLS/HTTP chạy được. Kết quả `connection refused` thường cho biết đã nhận được tín hiệu từ chối, khác với timeout không nhận được phản hồi; cả hai vẫn cần ngữ cảnh NAT, ACL, proxy và các lần thử khác.

`ping` và `traceroute` hữu ích khi có phản hồi, nhưng ICMP có thể bị lọc, giới hạn tốc độ hoặc đi theo đường khác TCP. Không dùng một dấu `*` ở hop trung gian làm bằng chứng thiết bị đó làm rớt traffic tới đích.

### 4.3. TLS: phân biệt lỗi kết nối với lỗi xác thực

```bash
openssl s_client -connect api.example.net:443 \
  -servername api.example.net \
  -verify_hostname api.example.net \
  -verify_return_error -brief </dev/null
```

Đối chiếu phiên bản TLS, việc xác thực chuỗi chứng chỉ, hostname và lỗi cụ thể (`certificate has expired`, `hostname mismatch`, `unknown ca`, `handshake failure`...). `-servername` gửi SNI để thiết bị đích chọn chứng chỉ phù hợp. Nếu TLS được kết thúc tại load balancer, phép thử này chỉ đánh giá **client → điểm kết thúc TLS**, không đánh giá kết nối riêng từ load balancer đến backend.

Không tắt kiểm tra chứng chỉ chỉ để nhận một HTTP 200: điều đó thay đổi điều kiện của phép thử. Nếu buộc phải thử chế độ không xác minh để cô lập lỗi, ghi rõ kết quả ấy **không chứng minh kết nối TLS an toàn** và không dùng làm cách khắc phục chính thức.

### 4.4. HTTP: thu cùng lúc mã trạng thái và thời gian theo giai đoạn

```bash
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'ip=%{remote_ip} code=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.net/health
```

Các trường thời gian là **mốc tích lũy tính từ đầu yêu cầu**; ví dụ `time_appconnect` là lúc hoàn tất TLS, không phải riêng thời lượng bắt tay TLS. `time_starttransfer` bao gồm cả các bước trước khi nhận byte phản hồi đầu tiên. Chênh lệch giữa các mốc mới giúp định vị pha bị kéo dài. `code=000` thường nghĩa là chưa nhận được mã HTTP hợp lệ, cần xem lỗi `curl`, không suy diễn thành mã của server.

Trên Windows PowerShell, dùng `curl.exe` để tránh nhầm với alias `curl` trong một số phiên bản; đường dẫn đầu ra bỏ đi có thể dùng `-o NUL` thay cho `/dev/null`. Với lỗi cần phân tích header, thêm `-v` hoặc `-D -` và ghi mã lỗi, request ID nếu có. Luôn xóa cookie, token, Authorization header và dữ liệu cá nhân trước khi chia sẻ log.

Một HTTP 200 của `/health` chỉ chứng minh endpoint ấy trả lời trong điều kiện thử; không đảm bảo các endpoint khác, database hoặc luồng đăng nhập đều tốt. Tương tự, HTTP 401/403 có thể chứng minh đã đến lớp HTTP, nhưng cần xét logic xác thực và chính sách truy cập trước khi gán lỗi cho mạng.

## 5. Ca thực hành: từ “không vào được API” đến khoanh vùng upstream

**Bối cảnh giả định:** Lúc 09:15 ICT, người dùng trong một văn phòng báo truy cập `https://api.example.net/health` thỉnh thoảng chậm và trả 504; một nhóm ở mạng khác không gặp lỗi. Kiến trúc đã xác minh có reverse proxy/gateway phía trước hai backend `10.10.5.12:8080` và `10.10.5.13:8080`.

**Câu hỏi cần giải:** Đâu là chặng lỗi, và dữ liệu nào đủ mạnh để bác bỏ những giả thuyết còn lại?

| Thứ tự phép thử | Kết quả minh họa có ghi tại 09:15–09:17 ICT | Diễn giải sau phép thử |
|---|---|---|
| 1. So sánh 10 lần từ văn phòng và mạng đối chứng | Văn phòng 4/10 lần HTTP 504; mạng đối chứng 0/10 lần. | Có sự khác biệt cần điều tra; cỡ mẫu nhỏ, chưa kết luận do mạng văn phòng. |
| 2. Đối chiếu DNS và IP đích thực tế | Các lượt thành công/thất bại cùng chọn `203.0.113.10`; bản ghi phù hợp với cấu hình đã xác minh. | Giảm ưu tiên H1 cho các lượt đo, chưa loại trừ hoàn toàn thay đổi theo thời gian. |
| 3. Đo TCP/TLS trên lượt trả lỗi | TCP kết nối trong ~0,04 s; xác thực TLS thành công ở ~0,11 s. | Đường client → TLS gateway hoàn tất trên những lượt ấy; H2/H3 không giải thích trực tiếp mã 504. |
| 4. Ghi HTTP và request ID | `code=504`, `first_byte≈5.1s`; `x-request-id: req-42` trên một lượt lỗi. | Có phản hồi HTTP từ tầng gateway/proxy sau khoảng chờ; cần đối chiếu log phía server. |
| 5. Tra log gateway theo `req-42` | `upstream=10.10.5.12:8080`, `upstream_connect_timeout` sau 5 s; yêu cầu cùng loại đến `.13:8080` thành công. | Bằng chứng khoanh vùng mạnh hơn về kết nối gateway → backend `.12`. |
| 6. Thử từ host/network namespace của gateway đến từng backend | Kết nối TCP đến `.12:8080` timeout; đến `.13:8080` thành công vào cùng thời điểm. | Tăng độ tin cậy cho vùng lỗi `.12`/đường tới `.12`; chưa biết do tiến trình, host firewall hay đường mạng. |

Như vậy, kết luận **được chứng minh trong phạm vi phép thử** là: luồng từ client tới gateway đã hoàn tất DNS, TCP, TLS và nhận mã HTTP 504; kết quả từ gateway và log tương ứng chỉ tới việc kết nối upstream `10.10.5.12:8080` không thành công. Không đủ bằng chứng để viết “firewall chặn” hoặc “backend chết”.

Để tiến tới nguyên nhân gốc, lấy thêm bằng chứng ở đúng hai đầu của chặng gateway → `.12`:

```bash
# Trên gateway: kiểm tra route và thử đúng cổng backend
ip route get 10.10.5.12
nc -vz -w 3 10.10.5.12 8080

# Tại backend .12: kiểm tra tiến trình có lắng nghe cổng 8080 không
ss -lntp '( sport = :8080 )'

# Bắt gói tại một đầu, với quyền phù hợp; chỉ quan sát 20 gói liên quan
sudo tcpdump -ni any -c 20 'host 10.10.5.12 and tcp port 8080'
```

Nếu gateway gửi `SYN` lặp lại nhưng không thấy `SYN-ACK`, cần quan sát thêm tại backend hoặc thiết bị trung gian: backend có nhận `SYN` không, có trả lời không, phản hồi có quay về đúng đường không. Nếu backend không có tiến trình lắng nghe, kết quả có thể là `RST`/connection refused; nếu gói bị loại ở giữa, có thể chỉ thấy truyền lại `SYN`. **Một capture tại một điểm không tự xác định nơi gói bị rơi.** Capture và log phải cùng khoảng thời gian, cùng địa chỉ/cổng và tốt nhất cùng request ID hoặc tuple kết nối.

Khi đã tìm ra sự kiện cụ thể gây lỗi, mới cân nhắc sửa cấu hình hoặc tiến trình liên quan. Sau thay đổi, đo lại hai nhóm client, cả hai backend và tỷ lệ lỗi trong khoảng thời gian đủ dài để bao phủ tính gián đoạn ban đầu.

## 6. Làm cho bằng chứng có thể đối chiếu và tái hiện

Một bản ghi đo tốt chứa đủ sáu nhóm thông tin sau:

1. **Bối cảnh:** thời điểm theo ISO 8601 với offset múi giờ, máy/namespace/VPN đang thử, subnet/IP nguồn nếu được phép ghi, phiên bản công cụ.
2. **Đối tượng:** hostname, IP thực sự dùng, port, protocol, HTTP method/path; thông tin proxy, SNI, IPv4/IPv6 nếu ảnh hưởng.
3. **Phép thử:** lệnh chính xác và các tùy chọn timeout, retry, DNS override; tránh lưu token hoặc mật khẩu.
4. **Kết quả gốc:** mã trả về, lỗi chuẩn, thời gian DNS/TCP/TLS/HTTP, header/request ID, đoạn log hoặc capture tương ứng.
5. **Đối chứng:** kết quả trên trường hợp khỏe, đo sát thời điểm và nhất quán các biến cần giữ cố định.
6. **Diễn giải:** giả thuyết được ủng hộ/bác bỏ, mức chắc chắn và câu hỏi còn mở.

Ví dụ nhật ký ngắn, có thể đưa vào phiếu xử lý sự cố:

```text
2026-12-08T09:16:12+07:00 | src=office-client-03 | proxy=none
target=api.example.net:443 | resolved=203.0.113.10 | GET /health
tcp=0.041s | tls=0.113s | first_byte=5.120s | http=504
request_id=req-42 | gateway_upstream=10.10.5.12:8080
gateway_log=upstream_connect_timeout | comparison=10.10.5.13:8080 OK
assessment=client->gateway OK for this attempt; gateway->.12 timeout
next=observe SYN/SYN-ACK at gateway and backend .12 during same failure
```

Tên máy và địa chỉ nội bộ trong báo cáo nên tuân theo quy định chia sẻ của tổ chức. Khi sự cố nhạy cảm, lưu log gốc tại nơi kiểm soát quyền truy cập, còn bản chia sẻ nên che thông tin xác thực và dữ liệu người dùng. Độ chính xác của thời gian rất quan trọng: hai máy lệch đồng hồ vài phút có thể khiến so khớp log sai, nên kiểm tra đồng bộ thời gian trước khi suy diễn về thứ tự sự kiện.

## 7. Các bẫy suy luận thường gặp

| Bẫy | Vì sao dẫn tới kết luận sai | Cách sửa |
|---|---|---|
| Chạy một lệnh rồi gán nguyên nhân | Một quan sát thường phù hợp với nhiều cơ chế. | Nêu ít nhất hai giả thuyết cạnh tranh và tìm phép thử phân biệt. |
| “Ping không được, chắc mất mạng” | ICMP có thể bị chặn dù TCP/HTTPS hoạt động. | Thử đúng protocol/cổng dịch vụ và so sánh trường hợp tốt. |
| “DNS trả IP khác nên sai” | CDN, DNS nội bộ, nhiều A/AAAA và cân bằng tải có thể trả khác nhau đúng thiết kế. | So với kỳ vọng đã xác minh và IP thực tế được client sử dụng. |
| “TCP 443 mở nghĩa là dịch vụ khỏe” | TCP connect chưa kiểm tra chứng chỉ, HTTP, ứng dụng và upstream. | Kiểm tra tiếp TLS, status/latency và log server. |
| “HTTP 504 chứng minh backend bị down” | Timeout cũng có thể do ACL, route, pool kết nối hoặc giới hạn gateway. | Đối chiếu request ID, phép thử từ gateway và capture hai phía. |
| Thay nhiều cấu hình cùng lúc | Không biết biến nào tạo ra cải thiện hoặc làm xấu đi tình hình. | Mỗi lần thay đổi một yếu tố có chủ đích; lưu kết quả trước/sau. |
| Bỏ qua proxy, VPN, cache, IPv6 | Phép thử không đi cùng đường như ứng dụng thật. | Ghi đường kết nối thực, chọn cùng giao thức và môi trường. |
| Tắt TLS verification để “sửa” lỗi | Che dấu lỗi xác thực, có thể tạo rủi ro bảo mật. | Kiểm tra CA, hostname, SNI, thời gian hệ thống và chuỗi chứng chỉ. |
| Kết luận từ một lượt thành công | Sự cố ngắt quãng, theo node hoặc theo tải có thể chưa xuất hiện. | Đo lặp có giới hạn, ghi tỷ lệ lỗi, khoảng thời gian và IP/backend mỗi lượt. |

**Ưu tiên phép thử an toàn và có giới hạn.** Cấu hình timeout rõ ràng, hạn chế số lượt retry, tránh tạo tải trên hệ thống đang yếu; chỉ bắt gói, truy cập log hoặc thử từ hệ thống mà bạn có quyền. Đừng bật debug chi tiết kéo dài trên dịch vụ production nếu chưa đánh giá tác động.

## 8. Bài luyện tập tự kiểm tra

**Tình huống A:** Người dùng báo “DNS lỗi” vì trình duyệt không mở `https://shop.example.net`, nhưng `dig` trả IP hợp lệ và `Test-NetConnection` tới port 443 thành công. `curl -v` hiển thị `SSL certificate problem: certificate has expired`.

- Giả thuyết nào được ủng hộ nhất? **Lỗi xác minh chứng chỉ TLS** trên đường được `curl` sử dụng.
- Có đủ dữ liệu nói DNS hoàn toàn không lỗi không? **Chưa**; nhưng kết nối đã tiến tới TLS trong lượt thử này nên DNS không giải thích lỗi chứng chỉ quan sát được.
- Phép thử tiếp theo? Xem ngày hệ thống, chuỗi chứng chỉ, hostname/SNI, cert đang phục vụ tại IP thực tế và so sánh với client khỏe; không dùng `-k` làm cách sửa.

**Tình huống B:** Một pod không truy cập được `10.20.0.50:5432`, trong khi pod khác cùng cluster kết nối được. `ping` thất bại ở cả hai pod nhưng kết nối TCP thành công ở pod đối chứng.

- Bằng chứng nào hữu ích nhất? **Thử TCP đúng cổng** từ từng pod tại thời điểm gần nhau, đồng thời ghi node, namespace, IP nguồn, route và chính sách mạng liên quan.
- Có kết luận “database chết” được chưa? **Không**, vì ít nhất một pod vẫn kết nối được; cần kiểm tra đường đi, policy, identity và log ở phía server.
- Vì sao kết quả `ping` ít giá trị? Cả pod tốt lẫn pod lỗi đều không nhận phản hồi ICMP, nên phép thử này không phân biệt được hai trạng thái.

## 9. Checklist trước khi chốt nguyên nhân

- [ ] Mô tả được lỗi có thể tái hiện bằng thời gian, địa điểm, đích, tần suất và mức ảnh hưởng.
- [ ] Có đối chứng khỏe, kiểm soát được những biến khác nhau quan trọng.
- [ ] Có từ hai giả thuyết có dự đoán riêng, gồm điều kiện có thể bác bỏ.
- [ ] Phép thử đi qua đúng đường thật: DNS, IP, route, proxy, TCP/UDP, TLS, HTTP khi phù hợp.
- [ ] Kết quả có dữ liệu gốc, timestamp/múi giờ và định danh để đối chiếu log hoặc packet capture.
- [ ] Kết luận chỉ khẳng định những chặng đã có bằng chứng; phần chưa rõ được ghi thành phép thử tiếp theo.
- [ ] Nếu đã can thiệp, có số liệu trước/sau và đã xác minh cả trường hợp lỗi lẫn đối chứng.

Điểm mấu chốt của chẩn đoán theo giả thuyết là **mỗi phép thử phải làm thay đổi hiểu biết của ta về sự cố**. Một kết quả âm tính tốt giúp loại bỏ hướng điều tra không phù hợp; một kết quả dương tính cần được xác nhận bằng dấu vết tương ứng. Khi bằng chứng có thể đối chiếu giữa client, hạ tầng mạng và server, việc khoanh vùng nguyên nhân sẽ nhanh và đáng tin cậy hơn việc thay đổi cấu hình theo phỏng đoán.
