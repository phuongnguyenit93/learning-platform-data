# Phân biệt lỗi liên tục, gián đoạn và chỉ xuất hiện dưới tải

Trong xử lý sự cố mạng, câu hỏi đầu tiên không nên là “cần khởi động lại dịch vụ nào?” mà là **lỗi xảy ra theo quy luật nào, với ai, ở đâu và khi nào?** Một kết nối thất bại ở mọi lần thử cần hướng điều tra khác với kết nối thỉnh thoảng mất gói; cả hai lại khác một hệ thống vẫn ổn lúc ít người dùng nhưng phát sinh timeout khi lưu lượng tăng. Nhận diện đúng kiểu xuất hiện giúp chọn phép đo có khả năng kiểm chứng giả thuyết, hạn chế sửa cấu hình theo phỏng đoán.

Bài học thuộc chương **Bối cảnh sự cố** của **NETWORK_TROUBLESHOOTING**. Mục tiêu là xây dựng cách mô tả và phân loại triệu chứng trước khi truy nguyên lần lượt ở DNS, địa chỉ IP, đường định tuyến, TCP, TLS và HTTP. Kết thúc bài, người học có thể:

- Phân biệt **lỗi liên tục**, **lỗi gián đoạn** và **lỗi chỉ xuất hiện dưới tải** bằng dữ liệu có mốc thời gian và điều kiện đo cụ thể.
- Thiết kế phép kiểm tra lặp lại có ghi nhận tỉ lệ lỗi, độ trễ, đích kết nối, mức tải và phạm vi ảnh hưởng.
- Nhận diện dấu hiệu có giá trị ở từng tầng, đồng thời tránh kết luận sai từ một lần `ping`, `curl` hoặc một mã HTTP.
- Đề xuất cách khoanh vùng, xác minh nguyên nhân và chứng minh sự cố đã được khắc phục.

## 1. Ba kiểu biểu hiện: định nghĩa theo điều kiện quan sát

Một lần yêu cầu thất bại **không đủ** để xác định kiểu lỗi. Trước khi phân loại phải cố định hoặc ghi nhận ít nhất: nguồn kiểm tra, đích, giao thức, phiên bản IP, tuyến truy cập, loại thao tác, khoảng thời gian và tải tại thời điểm thử.

| Kiểu | Dấu hiệu quan sát | Câu hỏi nên hỏi | Hướng thử nghiệm ban đầu |
| --- | --- | --- | --- |
| **Liên tục** (*persistent*) | Với cùng điều kiện, hầu hết hoặc tất cả lần thử trong cửa sổ đo đều lỗi; có thể lỗi ổn định ở **một nhóm người dùng** nhưng không phải toàn hệ thống. | Có phải mọi yêu cầu từ cùng nguồn/đến cùng đích đều thất bại? Lỗi bắt đầu ngay sau thay đổi nào? | Kiểm tra DNS, địa chỉ, route, cổng lắng nghe, ACL/firewall, chứng chỉ và cấu hình dịch vụ. |
| **Gián đoạn** (*intermittent*) | Thành công và thất bại xen kẽ, theo cụm hoặc theo chu kỳ; cùng thao tác có thể trả kết quả khác nhau. | Lỗi có trùng một node, một tuyến, thời điểm đổi IP, sự kiện failover hay khoảng mất gói? | Lặp lại phép đo có timestamp; so sánh node/IP/region/ISP; đối chiếu log và sự kiện hạ tầng. |
| **Chỉ xuất hiện dưới tải** (*load-dependent*) | Tỉ lệ lỗi hoặc độ trễ tăng rõ khi một chỉ số tải vượt vùng nhất định; trở lại bình thường khi tải giảm. | Chỉ số nào tăng trước lỗi: request/s, kết nối đồng thời, gói/s, hàng đợi, CPU, bộ nhớ, băng thông hay giới hạn dịch vụ? | Ghép đồ thị tải–lỗi–độ trễ; kiểm tra hàng đợi, giới hạn kết nối, retransmission, rate limit, tài nguyên và upstream. |

**Điểm cần nhớ:** ba nhãn này mô tả *cách lỗi xuất hiện*, chưa xác định *nguyên nhân gốc*. Chúng cũng không hoàn toàn loại trừ nhau:

- Một DNS record sai có thể gây lỗi **liên tục** đối với một vùng mạng và hoàn toàn bình thường ở vùng khác.
- Một thành viên lỗi trong nhóm load balancer có thể khiến các request **gián đoạn** khi ít tải; khi tải cao và bộ cân bằng phân phối nhiều hơn sang thành viên đó, tỉ lệ lỗi có thể tăng.
- Lỗi **dưới tải** thường được nhìn thấy như lỗi **gián đoạn** theo thời gian, nếu tải dao động. Chỉ gọi là “phụ thuộc tải” khi có bằng chứng ghép được lỗi với tải, tốt nhất có đối chứng trong cùng điều kiện.
- Lỗi có chu kỳ đúng giờ không nhất thiết do tải: lịch thay chứng chỉ, tái tạo token, xoay DNS, cron job hoặc bảo trì cũng có thể tạo mẫu tương tự.

Ví dụ giả định: trong 10 phút, máy A gọi `https://app.example.com/health` 60 lần đều thất bại, còn máy B thành công 60/60. Đối với **máy A và tuyến truy cập của A**, sự cố có tính liên tục; không thể viết vào báo cáo rằng “dịch vụ sập toàn bộ”. Phạm vi là một phần của định nghĩa.

## 2. Chuẩn hóa phép đo trước khi gắn nhãn

### 2.1. Xác định đơn vị lỗi và tiêu chí thành công

Cần thống nhất “một lần thử” là gì: một truy vấn DNS, một lần bắt tay TCP, một phiên TLS, một HTTP request hay một giao dịch người dùng qua nhiều API. Không nên trộn các đơn vị này vào cùng một tỉ lệ lỗi.

Với một endpoint HTTP, có thể định nghĩa:

- **Thành công:** nhận đúng mã HTTP/kết quả nghiệp vụ mà chức năng đó mong đợi trong thời hạn định trước. HTTP 200 chưa chắc tương đương giao dịch thành công nếu nội dung trả về báo lỗi.
- **Lỗi vận chuyển:** không phân giải được DNS, không thiết lập được TCP, TLS handshake thất bại, connection reset hoặc timeout.
- **Lỗi HTTP/ứng dụng:** nhận HTTP 429, 502, 503, 504, 5xx khác, hoặc phản hồi ứng dụng không hợp lệ. Mã 429 thường phản ánh giới hạn tốc độ; 503 có thể đến từ proxy hoặc backend, không tự chứng minh “mạng bị nghẽn”.
- **Chậm:** request vẫn hoàn thành nhưng vượt ngưỡng độ trễ được quy định cho phép đo. Tách “chậm” và “thất bại” để không làm mất dấu hiệu suy giảm trước khi xảy ra timeout.

Tỉ lệ lỗi theo một cửa sổ thời gian được tính:

`error_rate = số lần thử thất bại / tổng số lần thử hợp lệ × 100%`

Luôn ghi cả **tử số và mẫu số**. “Lỗi 50%” có thể là 1/2 lần thử, cũng có thể là 5.000/10.000 lần thử; mức tin cậy và tác động rất khác. Ghi `p50`, `p95`, `p99` cho độ trễ khi đủ mẫu; với cửa sổ chỉ có vài request, xem từng request cụ thể và tránh diễn giải phân vị như kết luận chắc chắn.

### 2.2. Ghi lại điều kiện đo

Một bản ghi tối thiểu cho mỗi đợt thử nghiệm gồm:

| Trường | Ví dụ minh họa | Vì sao cần |
| --- | --- | --- |
| Thời gian và múi giờ | `2026-12-08T02:15:00Z` | Ghép nhiều nguồn log, tránh lệch giờ. |
| Nguồn | Client ở văn phòng A, mạng ISP X | Nhận ra ảnh hưởng theo vùng/ISP/VPN. |
| Đích và chức năng | `GET /health` tới `app.example.com:443` | Tránh so sánh request khác chức năng. |
| Giao thức và đường đi | IPv4/IPv6, trực tiếp/qua proxy, HTTP/1.1 hoặc HTTP/2 | Phân biệt các tuyến xử lý khác nhau. |
| IP đích thực tế | IP trả về từ DNS và IP remote thực sự dùng | Phát hiện DNS round-robin, dual-stack, node lỗi. |
| Kết quả và pha lỗi | DNS/TCP/TLS/HTTP; mã lỗi; timeout; response code | Biết lỗi xảy ra trước hay sau khi có kết nối. |
| Thời gian thành phần | DNS, TCP connect, TLS, time to first byte, tổng | Khoanh vùng pha kéo dài. |
| Mức tải cùng thời điểm | RPS, kết nối đang mở, CPU, hàng đợi, băng thông | Kiểm định giả thuyết chỉ lỗi khi tải tăng. |
| Dấu vết liên kết | Request ID, trace ID, node xử lý | Ghép client, load balancer, proxy và server. |

Cần đồng bộ đồng hồ bằng NTP hoặc xác định sai lệch của các máy. Nếu không, một spike CPU có thể bị ghép nhầm với lỗi xảy ra trước đó. Bất kỳ phép đo nào cũng cần ghi thời gian bắt đầu và kết thúc, tần suất lấy mẫu và số lượng mẫu.

### 2.3. Chọn cửa sổ và tần suất lấy mẫu

- **Lỗi liên tục:** thử một nhóm request liên tiếp, sau đó kiểm tra từ *nguồn khác* và qua *đường đi khác* để xác định phạm vi.
- **Lỗi gián đoạn:** đo đủ dài để bắt được nhiều lần lỗi, bảo toàn timestamp của từng lần; đừng chỉ dựa vào trung bình 1 giờ vì một cụm lỗi 30 giây có thể bị che khuất.
- **Lỗi dưới tải:** quan sát cả lúc ít tải, khi tăng tải và khi tải giảm. Dùng cửa sổ đo có độ phân giải tương thích với tốc độ thay đổi tải (ví dụ từng 1 phút khi hệ thống có spike ngắn, hoặc từng 5–10 giây nếu có số liệu đáng tin cậy).

Không có số lần thử hoặc ngưỡng phần trăm chung cho mọi hệ thống. Với lỗi hiếm, thời gian đo phải đủ dài; với môi trường sản xuất, cân đối tần suất probe để **không tự tạo thêm tải**.

## 3. Quy trình phân loại có thể lặp lại

### Bước 1 — Chốt triệu chứng và phạm vi

Ghi lời mô tả quan sát được: “Người dùng ở chi nhánh A truy cập trang đăng nhập gặp timeout kể từ 09:10; chi nhánh B vẫn hoạt động”. Phân biệt người dùng bị ảnh hưởng, endpoint cụ thể, IPv4/IPv6, ISP, khu vực, thiết bị và proxy/VPN. Hỏi thời điểm bắt đầu, thay đổi gần nhất, mức độ ảnh hưởng và có đường vòng tạm thời nào đã được xác minh.

### Bước 2 — Thu thập chuỗi sự kiện

Lấy lịch sử thành công/thất bại theo mốc thời gian; cùng lúc lấy lưu lượng, kết nối đang mở, tài nguyên, log edge/load balancer/backend, sự kiện deploy, đổi DNS/certificate, autoscaling và cảnh báo. Dùng **cùng múi giờ**; ưu tiên dữ liệu theo request hoặc các bucket đủ nhỏ để không che lấp đợt lỗi.

### Bước 3 — Tạo đối chứng

Giữ cố định thao tác, rồi thay **một yếu tố mỗi lần**: nguồn mạng, DNS resolver, IPv4/IPv6, IP đích, node backend, thời điểm, concurrency hoặc loại request. Một phép thử “từ laptop thấy chạy được” không bác bỏ sự cố ở data center hoặc từ thiết bị người dùng. Nếu hệ thống có nhiều IP, ghi lại IP thực sự được kết nối cho từng lần thử.

### Bước 4 — Gắn nhãn tạm thời và ghi mức tin cậy

Có thể áp dụng cây quyết định sau:

~~~mermaid
flowchart TD
    A["Thu thập nhiều phép thử với cùng điều kiện"] --> B{"Mọi hoặc gần như mọi lần đều lỗi?"}
    B -- "Có" --> C["Liên tục trong phạm vi đang đo"]
    B -- "Không" --> D{"Lỗi xuất hiện xen kẽ/theo đợt?"}
    D -- "Có" --> E["Gián đoạn"]
    D -- "Không" --> F["Chưa đủ mẫu hoặc cần định nghĩa lại tiêu chí"]
    C --> G["So sánh nguồn, tuyến, IP và tầng lỗi"]
    E --> H{"Tỉ lệ lỗi/độ trễ gắn rõ với mức tải?"}
    H -- "Có" --> I["Bổ sung nhãn phụ thuộc tải"]
    H -- "Chưa rõ" --> J["Đo thêm tải, chu kỳ, node và thay đổi"]
    I --> K["Kiểm tra giới hạn, hàng đợi và tài nguyên"]
~~~

Nhãn ban đầu phải có câu điều kiện đi kèm, chẳng hạn: **“Gián đoạn, 18/240 request timeout trong 20 phút từ mạng A, chỉ qua IPv6, tải ổn định; chưa có bằng chứng phụ thuộc tải.”** Đây là mô tả có thể kiểm chứng, tốt hơn “mạng lúc được lúc không”.

### Bước 5 — Xác định tầng đầu tiên thất bại

Đi theo chuỗi **DNS → IP/route → TCP → TLS → HTTP → phụ thuộc phía server**. Không cần kiểm tra mọi tầng nếu dữ liệu đã chỉ rõ điểm lỗi. Ví dụ không có DNS answer hợp lệ thì chưa thể quy lỗi cho TCP; nếu TLS hoàn tất và server trả 503 thì cần truy log proxy/backend trước khi giả định đứt tuyến mạng.

### Bước 6 — Kiểm chứng giả thuyết và theo dõi sau sửa

Một giả thuyết tốt dự đoán được kết quả của phép thử: “Nếu một IP trong DNS pool bị lỗi, ép request tới IP đó sẽ tái hiện lỗi, trong khi IP còn lại vẫn thành công”. Chỉ thay đổi cấu hình sau khi đã có bằng chứng và phương án rollback. Sau sửa, lặp lại phép đo **cùng điều kiện**, đồng thời kiểm tra đủ khoảng thời gian/chu kỳ từng gây lỗi; riêng lỗi dưới tải phải xác nhận tại mức tải tương đương.

## 4. Bộ công cụ đo theo kiểu sự cố

Các ví dụ sử dụng tên miền tài liệu `app.example.com`; thay bằng hostname và endpoint bạn được phép kiểm tra. Cú pháp dưới đây chủ yếu dành cho Linux/macOS dùng Bash; trên Windows nên gọi `curl.exe` để tránh nhầm alias `curl` của PowerShell cũ, và dùng `Resolve-DnsName`, `Test-NetConnection` khi phù hợp. Chạy thử có giới hạn tần suất, tránh ghi token và dữ liệu cá nhân vào log.

### 4.1. Ghi thời gian DNS, TCP, TLS, TTFB và tổng thời gian

~~~bash
curl --retry 0 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

Ý nghĩa các trường:

- `time_namelookup`: thời điểm hoàn thành phân giải tên; nếu đã có cache hoặc dùng IP trực tiếp thì giá trị có thể gần 0.
- `time_connect`: thời gian tính từ đầu request tới khi kết nối TCP hoàn thành; **không phải** riêng thời gian bắt tay TCP. Muốn ước lượng phần TCP sau DNS, lấy `time_connect - time_namelookup` khi các mốc hợp lệ.
- `time_appconnect`: thời điểm hoàn tất TLS handshake, tính từ đầu request; ước lượng phần TLS bằng `time_appconnect - time_connect`. Nếu thất bại trước khi tới TLS, giá trị có thể bằng 0.
- `time_starttransfer`: thời điểm bắt đầu nhận byte phản hồi; trừ đi `time_appconnect` (với HTTPS) để ước lượng phần chờ xử lý/đường truyền sau TLS, nhưng không quy toàn bộ thời gian này cho server.
- `time_total`: tổng thời gian của lần gọi. `http=000` thường nghĩa là chưa nhận được phản hồi HTTP hoàn chỉnh; phải đọc **exit code và lỗi stderr** để biết DNS, TCP, TLS hay timeout.

Các mốc có tính **tích lũy**; không cộng chúng lại. HTTP/2 multiplexing, proxy, cache, kết nối tái sử dụng hoặc quãng thời gian chờ có thể khiến cách diễn giải cần thay đổi. Khi cần điều tra sâu hơn, dùng trace/log ở hai đầu và packet capture được cho phép.

### 4.2. Phân biệt liên tục với gián đoạn bằng probe lặp có timestamp

~~~bash
for i in $(seq 1 36); do
  printf '%s' "$(date -u +%FT%TZ)"
  curl --retry 0 -sS --connect-timeout 3 --max-time 10 \
    -o /dev/null \
    -w ' http=%{http_code} remote=%{remote_ip} total=%{time_total}s' \
    https://app.example.com/health
  printf ' exit=%s\n' "$?"
  sleep 5
done
~~~

Đoạn trên tạo tối đa 36 lần thử, cách nhau ít nhất 5 giây sau mỗi lần hoàn tất; đây **không phải** lịch lấy mẫu cách đều chính xác 5 giây vì thời gian gọi có thể kéo dài tới 10 giây. `exit=0` chỉ cho biết cURL hoàn thành giao thức, **không bảo đảm HTTP 2xx**; cần kiểm tra mã HTTP và đáp án nghiệp vụ. `--retry 0` tránh retry tự động che mất lỗi gián đoạn. Nếu ứng dụng/client có retry ở tầng khác, ghi nhận cả kết quả lần đầu và sau retry.

Khi đọc log mẫu, hãy hỏi:

1. Các lỗi liên tiếp hay rải đều? Có chu kỳ 5 phút, 1 giờ hoặc chỉ xảy ra lúc failover?
2. Mọi lần lỗi đều đến cùng một `remote_ip`, hostname, AZ, phiên bản IP hoặc node?
3. Các lần lỗi đều dừng ở một pha (DNS/TCP/TLS/HTTP) hay nhiều pha khác nhau?
4. Có spike của request/s, kết nối mới/s, queue, CPU hoặc băng thông trước thời điểm lỗi không?

Mẫu đo tại một nguồn duy nhất không cho phép suy ra phạm vi toàn hệ thống. Nên chạy probe từ ít nhất một nguồn đối chứng khi khả thi.

### 4.3. Tách DNS và IP đích

~~~bash
dig +time=2 +tries=1 app.example.com A
dig +time=2 +tries=1 app.example.com AAAA
dig +time=2 +tries=1 @1.1.1.1 app.example.com A
curl -4 -sS -o /dev/null -w 'ipv4 http=%{http_code} peer=%{remote_ip}\n' https://app.example.com/health
curl -6 -sS -o /dev/null -w 'ipv6 http=%{http_code} peer=%{remote_ip}\n' https://app.example.com/health
~~~

Chỉ dùng `@1.1.1.1` như resolver đối chứng nếu chính sách mạng cho phép; kết quả DNS từ resolver công cộng có thể **khác hợp lệ** so với DNS nội bộ hoặc geo-routing. Lệnh `-6` thất bại vì máy không có IPv6 không chứng minh server IPv6 lỗi. Nếu hostname được load balance qua nhiều IP, dùng IP thực tế đã ghi để so sánh từng đích.

~~~bash
# Địa chỉ 203.0.113.10 chỉ là IP ví dụ thuộc dải dành cho tài liệu.
# Thay bằng IP thật của endpoint được phép kiểm tra.
curl --resolve app.example.com:443:203.0.113.10 \
  --connect-timeout 3 --max-time 10 -v \
  https://app.example.com/health
~~~

`--resolve` ép cURL kết nối tới IP chỉ định nhưng vẫn dùng hostname trong URL cho Host header/SNI khi truy cập HTTPS; nhờ đó có thể so sánh các IP phục vụ cùng một hostname. Thử nghiệm này có thể bị ảnh hưởng bởi proxy hoặc routing đặc thù, nên phải ghi nhận đường đi thực tế. Tuyệt đối không bỏ xác minh TLS bằng `-k` chỉ để làm request “thành công”, vì sẽ che một nhóm lỗi quan trọng.

### 4.4. Phân biệt lỗi tuyến, TCP, TLS và HTTP

~~~bash
# Kiểm tra cổng TCP có thiết lập kết nối được không.
nc -vz -w 3 app.example.com 443

# Kiểm tra TLS handshake với đúng SNI.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com -brief </dev/null

# Quan sát route tới IP sau khi phân giải (Linux).
ip route get 203.0.113.10

# Lấy tóm tắt socket và trạng thái TCP tại máy Linux.
ss -s
~~~

Lưu ý:

- `ping` sử dụng ICMP; ICMP bị chặn hoặc ưu tiên thấp có thể khiến ping timeout dù HTTPS vẫn bình thường. Ping thành công cũng **không** chứng minh cổng 443 hay ứng dụng chạy tốt.
- `traceroute`/`mtr` mô tả các hop phản hồi probe, nhưng hop trung gian không trả lời hoặc bị rate limit không tự chứng minh packet loss đầu-cuối. Đọc kết quả cùng probe tới đích và log hai phía.
- `nc` kết nối TCP thành công chưa xác minh TLS hoặc HTTP. `openssl s_client` handshake thành công cũng chưa chứng minh API trả kết quả đúng.
- `ss -s` là ảnh chụp nhanh của một máy; muốn nhận ra cạn socket, retransmission hoặc backlog tăng phải xem **biến thiên theo thời gian** và số liệu trên đúng host/container.
- Nếu bắt gói bằng `tcpdump`/Wireshark, xin quyền theo quy trình vận hành; giới hạn interface/filter, thời lượng và bảo vệ dữ liệu nhạy cảm. Phân biệt SYN bị retransmit, RST, TLS alert và HTTP response bằng dấu vết thực tế; TCP retransmission có thể là hệ quả của quá tải hoặc mất gói và không tự chỉ ra thiết bị gây lỗi.

## 5. Dấu hiệu ở từng tầng: mẫu hình và cách kiểm chứng

| Tầng | Liên tục — ví dụ giả thuyết | Gián đoạn — ví dụ giả thuyết | Dưới tải — ví dụ giả thuyết | Bằng chứng nên tìm |
| --- | --- | --- | --- | --- |
| **DNS** | Record sai/không tồn tại, resolver nội bộ không truy cập được. | Cache/TTL khác nhau, một resolver lỗi, cập nhật DNS chưa đồng nhất. | Resolver chạm giới hạn truy vấn, bị drop/timeout khi QPS tăng. | `rcode` (NXDOMAIN, SERVFAIL), thời gian trả lời, resolver, answer/TTL theo thời gian; đối chiếu kết nối tới IP đã biết. |
| **IP/routing** | Route/ACL sai, không có đường tới subnet đích. | Route flap, thiết bị HA chuyển trạng thái, ECMP có nhánh lỗi. | Interface drop, thiết bị chuyển tiếp nghẽn hoặc đạt giới hạn bảng trạng thái. | Route/next hop, counter interface, thay đổi BGP/OSPF, loss đầu-cuối và log thiết bị theo thời gian. |
| **TCP** | Cổng không lắng nghe, firewall từ chối, SYN không đến đích. | Một node reset, retransmission theo tuyến, NAT mapping bất ổn. | SYN backlog, connection tracking, giới hạn file descriptor/ephemeral ports, retransmission tăng. | SYN/SYN-ACK/RST, trạng thái socket, counters và giới hạn trên máy liên quan. |
| **TLS** | Chứng chỉ hết hạn/sai hostname, phiên bản hoặc cipher không tương thích. | Backend có cert khác, xoay cert chưa đồng bộ, handshake bị reset theo node. | TLS termination quá tải, connection churn cao khiến handshake latency tăng. | TLS alert, chain/cert theo IP, SNI, phiên bản TLS, latency handshake, CPU và log TLS termination. |
| **HTTP/proxy** | Rule routing hoặc auth sai cho endpoint cụ thể. | Một upstream lỗi, keep-alive bất ổn, lỗi theo một nhóm request. | 429/503/504, request queue, timeout upstream, giới hạn concurrency hoặc rate limit. | Status và nguồn phát status, upstream timing, request ID, error log, số request/queue và cấu hình limit. |
| **Backend/phụ thuộc** | Database/endpoint nội bộ không hoạt động. | Pool connection lỗi rải rác, node ứng dụng không khỏe. | Pool cạn, thread/event-loop chậm, truy vấn DB tăng độ trễ. | Distributed trace, saturation, connection pool, thread, DB, queue và dependency logs. |

Bảng trên là danh sách **giả thuyết có thể kiểm chứng**, không phải phép ánh xạ một-một từ triệu chứng sang nguyên nhân. Ví dụ một HTTP 504 có thể do upstream xử lý quá lâu, upstream không trả lời trên mạng hoặc proxy đặt timeout quá ngắn; cần log proxy, trace upstream và tình trạng TCP để phân biệt.

## 6. Khi nào được kết luận “chỉ xuất hiện dưới tải”?

Tương quan theo giờ cao điểm chưa đủ. Cần xác định **biến tải có ý nghĩa** và thứ tự sự kiện:

- **Throughput:** request/s, transaction/s, packet/s, byte/s. Tải băng thông không tương đương số lượng request; nhiều request nhỏ có thể làm đầy connection table dù chưa dùng hết Mbps.
- **Concurrency:** số request đang xử lý, kết nối đồng thời, TLS handshakes/s. Hai hệ thống có cùng RPS nhưng thời gian xử lý khác nhau sẽ có concurrency khác nhau.
- **Saturation và queue:** CPU, memory pressure, thread/worker pool, hàng đợi, SYN backlog, conntrack, file descriptors, giới hạn NAT, giới hạn truy vấn DNS, pool DB, rate-limit counters.
- **Kết quả:** error rate, timeout, HTTP 429/503/504, TCP reset/retransmit, p95/p99 latency, SLO burn rate.

Giả định một endpoint có số liệu sau, đo ở cùng cấu hình và cùng loại request:

| Lưu lượng quan sát | Request đang xử lý | p95 latency | Lỗi/1.000 request | Nhận xét |
| ---: | ---: | ---: | ---: | --- |
| 40 req/s | 15 | 90 ms | 1 | Vùng bình thường theo mẫu giả định. |
| 100 req/s | 55 | 170 ms | 3 | Độ trễ tăng nhưng chưa có đột biến lỗi. |
| 180 req/s | 200 | 1.400 ms | 85 | Queue tăng, timeout xuất hiện nhiều. |
| 50 req/s sau cao điểm | 17 | 100 ms | 2 | Hồi phục khi tải giảm. |

Điều này **ủng hộ** giả thuyết phụ thuộc tải, nhưng chưa chỉ ra cổ chai nằm ở mạng hay ứng dụng. Cần so sánh cùng lúc độ dài queue, giới hạn pool, interface drops, TCP retransmit và trace downstream. Chú ý quan hệ nhân quả: nếu backend chậm trước, concurrency tăng có thể là **hệ quả** của latency, không phải tác nhân đầu tiên. Nếu tỉ lệ lỗi bắt đầu tăng sau khi một đợt deploy trùng giờ cao điểm, phải xét cả thay đổi phần mềm.

### Thử tải có kiểm soát

Ưu tiên quan sát **tải thật** và telemetry production trước. Chỉ chủ động tạo tải trên môi trường thử nghiệm hoặc trong cửa sổ được phê duyệt, với giới hạn an toàn và người phụ trách. Ví dụ k6 trên staging:

~~~javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '1m', target: 5 },
    { duration: '2m', target: 20 },
    { duration: '1m', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500'],
  },
};

export default function () {
  const response = http.get('https://staging.example.com/health');
  check(response, { 'HTTP 200': (r) => r.status === 200 });
  sleep(1);
}
~~~

Đây là ví dụ minh họa, không phải SLO bắt buộc: ngưỡng lỗi `<1%` và `p95 <500 ms` phải thay bằng mục tiêu thực tế. Số VU (*virtual users*) **không đồng nghĩa RPS**; cần ghi thông lượng đạt được, phân bố thời gian phản hồi, số kết nối và saturation thực tế. Tăng tải theo bậc, ghi phép đo tại mỗi bậc và giảm về 0 khi có dấu hiệu nguy hiểm. Một bài thử chỉ gọi `/health` không phản ánh đầy đủ tải của luồng nghiệp vụ; chọn request đại diện và dữ liệu thử an toàn.

Nếu có thể, kiểm tra lại sau khi giảm tải: lỗi có hết không, có độ trễ hồi phục hoặc tình trạng cạn pool kéo dài không? Sau sửa, tái hiện mức tải đã từng gây lỗi để xác nhận kết quả, thay vì chỉ test khi hệ thống nhàn.

## 7. Ba tình huống thực hành

### Tình huống A — Truy cập lỗi liên tục từ một mạng

**Triệu chứng:** nhân viên tại chi nhánh A không truy cập được `portal.example.com` trong 20 phút, nhưng người dùng qua mạng di động vẫn vào được. Probe ở A thất bại 40/40; probe qua mạng di động thành công 40/40. Người vận hành chưa thay đổi cấu hình.

**Cách khoanh vùng:**

1. Kiểm tra DNS từ hai mạng, ghi rcode, resolver và IP nhận được. Nếu A trả NXDOMAIN còn mạng di động trả bản ghi hợp lệ, lỗi dừng ở bước phân giải tên của A.
2. So sánh DNS nội bộ và vùng DNS authoritative theo quyền truy cập; xác định A có dùng split-horizon DNS hoặc resolver proxy đặc thù hay không.
3. Nếu cả hai phân giải đúng, đo TCP 443/TLS từ cả hai nguồn và đối chiếu firewall/route. Không suy rằng “DNS hỏng” chỉ vì web không mở.

**Bằng chứng kết luận ví dụ:** resolver nội bộ tại A trả NXDOMAIN cho hostname do một record nội bộ bị thiếu; kiểm tra cùng hostname qua resolver dự phòng theo chính sách cho kết quả hợp lệ. Khi bổ sung record đúng và chờ/clear negative cache theo quy trình, probe tại A thành công. Báo cáo kết luận **lỗi liên tục trong phạm vi chi nhánh A**, nguyên nhân cụ thể là cấu hình DNS nội bộ; không gọi đây là outage toàn hệ thống.

### Tình huống B — Timeout gián đoạn do một node phía sau load balancer

**Triệu chứng:** từ cùng máy kiểm tra, 120 request trong 10 phút có 17 timeout, 103 thành công. Tải và CPU trung bình ổn định. Có hai backend A và B, được cân bằng tải.

**Cách khoanh vùng:**

1. Ghi timestamp, request ID, upstream IP/node cho từng lần thử tại log load balancer; đừng chỉ xem code cuối cùng nếu client có retry.
2. So sánh tỉ lệ lỗi theo node. Giả sử 17/50 request tới B thất bại, 0/70 tới A thất bại.
3. Kiểm tra health check, socket state, lỗi mạng và log của B tại đúng thời điểm. Nếu có thể và được phép, chạy thử có định tuyến trực tiếp riêng tới A/B bằng hostname/SNI phù hợp.
4. Dùng packet capture hoặc TCP counter ở B và load balancer để xác định timeout xảy ra trước TCP, trong TLS hay lúc backend xử lý.

**Kết luận tạm thời có chứng cứ:** lỗi **gián đoạn theo phân phối request** và **tập trung ở B**. Cần tìm sự kiện trên B trước khi chọn giải pháp. Gỡ B khỏi pool tạm thời có thể khôi phục dịch vụ theo quy trình, nhưng vẫn phải điều tra nguyên nhân B lỗi (ví dụ backlog, firewall hoặc ứng dụng treo). Không kết luận “do mạng” chỉ từ timeout.

### Tình huống C — Chỉ lỗi vào cao điểm, HTTP 503 tăng

**Triệu chứng:** sau 18:00, RPS tăng từ 40 lên 180; p95 tăng từ 90 ms lên 1,4 giây; số lỗi 503 tăng. Khi RPS hạ, các số liệu trở lại bình thường. Có cả người dùng bị timeout và người dùng nhận 503.

**Cách khoanh vùng:**

1. Phân biệt 503 do gateway phát sinh hay backend chủ động trả, qua upstream status và error logs.
2. Đo request queue, upstream active connections, worker pool, CPU, memory, DB pool, retransmission và interface drops theo cùng trục thời gian.
3. Giả sử gateway log `upstream timed out`; trace cho thấy backend chờ DB pool, DB pool đã đạt giới hạn trước lúc p95 tăng, trong khi TCP retransmission/interface drop không tăng đáng kể.
4. Kiểm tra thay đổi gần thời điểm bắt đầu; đo lại khi pool/hiệu năng được xử lý và lưu lượng trở về vùng 180 req/s.

**Kết luận ví dụ:** sự cố **phụ thuộc tải**, cổ chai minh họa ở DB connection pool khiến upstream chậm và gateway trả 503/504. Đây không phải bằng chứng thiết bị mạng bị nghẽn; tầng biểu hiện HTTP có thể khác tầng nguyên nhân. Nếu thay vì đó có interface drop và retransmission đồng thời tăng, cần chuyển trọng tâm sang đường truyền và thiết bị tương ứng.

## 8. Những ngộ nhận thường khiến phân loại sai

| Nhận định vội | Vì sao chưa đủ căn cứ | Cách sửa |
| --- | --- | --- |
| “Ping mất gói nên web lỗi do mạng.” | ICMP có thể bị chặn/rate limit; đường ICMP và HTTPS không phản ánh cùng một hành vi. | Đo TCP/TLS/HTTP đầu-cuối, kèm counter và log. |
| “Truy cập một lần thành công, tức đã hết lỗi.” | Lỗi gián đoạn có thể xảy ra hiếm, theo chu kỳ hoặc trên một node. | Thử nhiều lần trong thời gian đủ dài; phân nhóm theo node và nguồn. |
| “Đúng giờ cao điểm nên chắc chắn do quá tải.” | Giờ cao điểm có thể trùng deploy, cron, DNS TTL hoặc refresh token. | Ghép tải với lỗi và xem thứ tự sự kiện, dùng đối chứng. |
| “HTTP 500/503 là lỗi đường truyền.” | 5xx thuộc tầng HTTP, có thể do proxy, ứng dụng hoặc phụ thuộc phía sau. | Đối chiếu request ID, upstream status, trace, TCP metrics. |
| “Tỉ lệ lỗi chỉ 0,1%, không đáng kể.” | Tổng request rất lớn có thể khiến nhiều người bị ảnh hưởng; lỗi tập trung ở một nhóm nhỏ. | Ghi số tuyệt đối, phân nhóm, SLO và tác động thực tế. |
| “CURL exit 0 nên chắc không có lỗi.” | cURL mặc định có thể trả exit 0 dù HTTP 4xx/5xx. | Kiểm tra `http_code`, nội dung đáp án và tiêu chí nghiệp vụ; dùng `--fail-with-body` nếu phù hợp phiên bản và yêu cầu. |
| “Đặt retry nhiều hơn sẽ khắc phục.” | Retry che triệu chứng và có thể làm tải tăng thêm khi backend suy yếu. | Đo lỗi lần đầu và lần sau retry; dùng backoff/jitter hợp lý khi thiết kế client, tìm nguyên nhân gốc. |
| “p95 cao là mạng chậm.” | TTFB bao gồm thời gian xử lý server/upstream; p95 ít mẫu dễ gây hiểu nhầm. | Tách pha, xem trace server và đủ số mẫu. |

Một lưu ý quan trọng nữa là **lỗi phân vùng**: traffic toàn hệ thống vẫn xanh có thể che một nhóm người dùng IPv6, một ISP, một region hoặc một API route hỏng. Trên dashboard cần có chiều phân tích theo nguồn, tuyến, node, endpoint và status, trong giới hạn dữ liệu được phép thu thập.

## 9. Mẫu biên bản chẩn đoán nhanh

Có thể dùng mẫu này trong ticket/on-call để mọi người tiếp nối điều tra mà không phải suy đoán lại:

~~~text
SỰ CỐ: [ID / mô tả hành vi người dùng]
BẮT ĐẦU: [timestamp + múi giờ]     TRẠNG THÁI: [đang xảy ra / đã hết]
PHẠM VI: [nguồn, vùng, ISP, IPv4/IPv6, dịch vụ, endpoint, nhóm người dùng]
ĐIỀU KIỆN TÁI HIỆN: [client, đường đi, thao tác, timeout, số lần và tần suất]
SỐ LIỆU: [x/y request lỗi, latency p50/p95/p99, error code, cửa sổ đo]
TẢI CÙNG THỜI ĐIỂM: [RPS, concurrent, network throughput, saturation, queue]
PHA LỖI: [DNS / route / TCP / TLS / HTTP / backend / chưa xác định]
DẤU VẾT: [request ID, log, IP đích, upstream, trace và timestamp đã đối chiếu]
PHÂN LOẠI TẠM THỜI: [liên tục / gián đoạn / phụ thuộc tải; phạm vi và mức tin cậy]
GIẢ THUYẾT 1: [dự đoán có thể kiểm chứng]
THỬ NGHIỆM ĐỐI CHỨNG: [giữ gì cố định, thay gì, kết quả kỳ vọng]
THAY ĐỔI / ROLLBACK: [đã làm gì, người duyệt, khả năng hoàn nguyên]
XÁC MINH: [đo lại trước–sau, khoảng thời gian và mức tải tương đương]
TỒN ĐỌNG: [nguyên nhân chưa chứng minh, dữ liệu còn thiếu, người phụ trách]
~~~

Chỉ báo cáo “đã khắc phục” khi:

1. Phép thử từng gây lỗi nay vượt qua với cùng nguồn, endpoint, phiên bản IP và điều kiện phù hợp.
2. Mức lỗi, độ trễ và log đã trở lại vùng mong đợi; các cảnh báo liên quan không tái xuất hiện trong khoảng quan sát có ý nghĩa.
3. Đã xác minh cả nhóm người dùng từng bị ảnh hưởng, không chỉ người kiểm thử. Với lỗi theo chu kỳ, cần quan sát qua chu kỳ đó; với lỗi dưới tải, cần xác nhận ở mức tải từng gây sự cố.
4. Có bằng chứng giải thích mối liên hệ giữa thay đổi và kết quả; nếu chưa chứng minh được root cause, ghi rõ là **khôi phục dịch vụ, nguyên nhân gốc đang điều tra**.

## 10. Bài tập tự kiểm tra

**Bài 1.** Một công ty báo 100% người dùng ở văn phòng X bị timeout khi gọi API, nhưng người dùng di động thành công. Bạn phân loại gì, và ba phép đo đầu tiên là gì?

*Gợi ý đáp án:* Tạm phân loại **liên tục trong phạm vi văn phòng X**. Ghi lại DNS answer/resolver ở hai mạng; kiểm tra kết nối TCP/TLS tới cùng hostname và IP; đối chiếu route, proxy/VPN và firewall theo nguồn. Không tự mở rộng kết luận tới toàn dịch vụ.

**Bài 2.** Trong 10 phút có 200 request, 20 lỗi. Các lỗi tập trung vào một IP trong ba IP trả về từ DNS, tải không tăng. Nên gọi là lỗi gì và kiểm tra tiếp ở đâu?

*Gợi ý đáp án:* **Gián đoạn theo phân phối tới IP**, chưa có bằng chứng phụ thuộc tải. Ghép IP thực tế, request ID và log node tương ứng, so sánh thử nghiệm tới từng IP bằng cùng hostname/SNI, kiểm tra health check và trạng thái TCP/TLS/ứng dụng của node lỗi.

**Bài 3.** Lỗi HTTP 504 tăng sau khi request/s tăng gấp ba, trong khi thiết bị mạng không ghi nhận interface drop và TCP retransmission không tăng. Kết luận nào hợp lý?

*Gợi ý đáp án:* Có bằng chứng **phụ thuộc tải**, nhưng không đủ để quy cho băng thông hay thiết bị mạng. Tiếp tục xem gateway upstream timing, backend queue, thread pool và các dịch vụ phụ thuộc; so sánh thời điểm bắt đầu saturation với thời điểm 504.

**Bài 4.** Sau một thay đổi cấu hình, kỹ sư gọi API 3 lần đều thành công và đóng sự cố “gián đoạn mỗi 20 phút một lần”. Thiếu bước nào?

*Gợi ý đáp án:* Chưa đủ cửa sổ quan sát và phép đo đối chứng. Cần probe/log qua nhiều chu kỳ 20 phút, đúng nhóm người dùng và đúng điều kiện từng lỗi, rồi mới xác nhận đã sửa.

Điểm cốt lõi khi xử lý sự cố là luôn viết được một câu có thể kiểm chứng: **“Trong khoảng thời gian T, từ nguồn S tới đích D, với tải L, có X/Y lần thất bại ở pha P; lỗi tương ứng/không tương ứng với thay đổi C.”** Câu mô tả này định hướng toàn bộ quá trình chẩn đoán từ triệu chứng đến bằng chứng và cách xác minh.
