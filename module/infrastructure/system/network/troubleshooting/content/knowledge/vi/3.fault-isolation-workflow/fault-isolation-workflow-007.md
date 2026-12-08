# Phân biệt kết quả quan sát với kết luận chưa được chứng minh

## Mục tiêu bài học

Trong chương **Quy trình khoanh vùng** của mô-đun **NETWORK_TROUBLESHOOTING**, kỹ năng quan trọng nhất không phải nhớ thật nhiều lệnh mạng mà là biết **bằng chứng cho phép nói điều gì, và điều gì vẫn chỉ là giả thuyết**. Chẩn đoán từ triệu chứng đến DNS, địa chỉ IP, định tuyến, TCP, TLS và HTTP cần dựa vào phép đo, gói tin và log có thể đối chiếu; thay đổi cấu hình theo phỏng đoán thường làm mất dấu nguyên nhân và gây thêm gián đoạn.

Sau bài này, bạn có thể:

- Phân loại phát biểu thành **quan sát**, **diễn giải có giới hạn**, **giả thuyết**, **kết luận đã kiểm chứng** và **hành động**.
- Nhận ra các bước suy luận vượt quá khả năng chứng minh của một phép thử mạng.
- Viết giả thuyết có thể bác bỏ, thiết kế phép thử phân biệt nhiều nguyên nhân và cập nhật kết luận khi có bằng chứng mới.
- Ghi lại bối cảnh, mốc thời gian, lệnh, kết quả và giới hạn đo để đồng nghiệp có thể kiểm tra độc lập.
- Chuyển một cuộc thảo luận “chắc là do DNS/firewall/backend” thành quy trình điều tra có căn cứ.

## 1. Tách năm loại phát biểu thường bị trộn lẫn

Hãy hình dung người dùng báo: “Không vào được trang quản trị; chắc DNS hỏng”. Đây là **một triệu chứng** kèm **một giả thuyết**, chưa phải kết luận.

| Loại phát biểu | Ví dụ | Tiêu chí nhận biết |
| --- | --- | --- |
| **Triệu chứng được báo cáo** | “Người dùng ở văn phòng A không mở được trang lúc 09:20.” | Mô tả trải nghiệm, cần xác minh điều kiện và phạm vi. |
| **Quan sát/đo đạc** | “Lần gọi `curl` từ máy A lúc 09:22 trả exit code 6, không có HTTP status.” | Có nguồn, thời điểm, thao tác đo, kết quả gốc; người khác có thể kiểm tra lại. |
| **Diễn giải giới hạn** | “Lần thử này không phân giải được hostname theo đường phân giải mà cURL đã sử dụng.” | Diễn giải sát điều phép đo thể hiện; không gán nguyên nhân quá sớm. |
| **Giả thuyết** | “Máy A dùng DNS resolver sai hoặc bản ghi bị lỗi trong view nội bộ.” | Một lời giải thích *có thể đúng*, phải có phép thử làm nó sai đi. |
| **Kết luận có bằng chứng** | “Máy A trỏ tới resolver X; X trả NXDOMAIN, resolver được cấp đúng Y trả bản ghi hợp lệ; sửa cấu hình resolver ở máy A làm các lần gọi tái lập thành công.” | Nêu đủ phạm vi, đối chứng và bằng chứng nối hiện tượng với nguyên nhân. |

**Hành động** là nhóm thứ sáu cần ghi riêng: “chuyển client về resolver Y”. Một hành động có thể giảm triệu chứng nhưng không tự chứng minh giả thuyết ban đầu; ví dụ khởi động lại tiến trình có thể đồng thời xóa cache, kết nối cũ và hàng đợi.

### Nguyên tắc ngôn ngữ trong báo cáo

- Viết **“quan sát thấy”**, **“đo được”** cho kết quả có nguồn; trích **nguyên văn** mã lỗi khi cần.
- Viết **“phù hợp với giả thuyết”**, **“cần kiểm tra”** cho suy luận chưa xác minh.
- Viết **“đã xác nhận trong phạm vi…”** chỉ khi có phép thử hoặc log đủ mạnh; nêu rõ thiết bị, đường đi, thời điểm và các ngoại lệ.
- Tránh các từ **“chắc chắn”**, **“toàn hệ thống”**, **“luôn luôn”** nếu chỉ có một lần đo từ một nơi.

Ví dụ sửa phát biểu:

> **Quá mức:** “Ping timeout nên firewall đang chặn toàn bộ mạng.”  
> **Đúng mức:** “ICMP Echo từ máy kiểm tra không nhận phản hồi trong 4 lần thử. Chưa kiểm tra kết nối TCP/443; cần đối chiếu với yêu cầu HTTPS cùng đích.”

Bằng chứng âm tính, ví dụ “không thấy dòng log”, cần đặc biệt thận trọng: hệ thống có thể lấy mẫu log, đồng hồ lệch, tìm sai request ID, ghi log ở tầng khác hoặc không ghi ở thời điểm đó.

## 2. Mỗi công cụ chỉ nhìn thấy một phần của đường đi

Một yêu cầu HTTPS thường phụ thuộc nhiều tầng, nhưng mỗi công cụ chỉ đo một phần:

~~~text
Client
  │
  ├── DNS / hosts / cache: tìm địa chỉ cho hostname
  │
  ├── IP / routing / NAT / firewall: chuyển gói tới đích
  │
  ├── TCP: thiết lập kết nối tới một cổng
  │
  ├── TLS: bắt tay, chọn SNI, xác thực chứng chỉ
  │
  └── HTTP: gửi request, nhận status/headers/body
          └── ứng dụng, cơ sở dữ liệu, dịch vụ phụ thuộc…
~~~

| Kết quả quan sát | Có thể khẳng định | **Không** thể tự kết luận | Phép kiểm tra tiếp theo |
| --- | --- | --- | --- |
| `nslookup` trả một địa chỉ IP | Resolver được truy vấn trả câu trả lời DNS ở thời điểm đó. | Đích có thể kết nối; tất cả client dùng cùng DNS; câu trả lời luôn đúng. | Đối chiếu resolver ứng dụng sử dụng, địa chỉ cURL kết nối, A/AAAA và môi trường khác. |
| `ping` không có Echo Reply | Không nhận được phản hồi ICMP Echo trong lần đo. | Server chết, TCP/443 bị chặn, DNS lỗi hoặc toàn bộ tuyến không hoạt động. | Thử TCP/443 hoặc HTTPS đúng dịch vụ, kiểm tra chính sách ICMP. |
| `traceroute` / `tracert` có hop `* * *` | Không nhận được phản hồi TTL/ICMP kỳ vọng từ hop đó. | Router đó làm rớt dữ liệu ứng dụng; hop sau chắc chắn không đi qua được. | Kiểm tra có đến đích hay không, so sánh phép thử TCP và trace từ đầu kia nếu được phép. |
| Kết nối TCP/443 thành công | Có thiết lập kết nối TCP tới endpoint mà công cụ đã chọn. | TLS hợp lệ; HTTP hoặc ứng dụng hoạt động; truy cập mọi backend đều thông. | Thử TLS với đúng hostname/SNI, sau đó HTTP. |
| TLS handshake thành công | Đàm phán TLS cho kết nối thử đã hoàn thành. | Chứng chỉ luôn hợp lệ với mọi client; backend khỏe; API trả dữ liệu đúng. | Kiểm tra tên/chứng chỉ theo chính sách client và gửi request HTTP. |
| `curl` nhận HTTP 200 | Đã nhận phản hồi HTTP 200 cho **request được thử**. | Nghiệp vụ luôn thành công, dữ liệu chính xác, người dùng khác không lỗi. | Kiểm tra body/JSON, định danh request, luồng ứng dụng và tập client ảnh hưởng. |
| `curl` nhận HTTP 504 | Một thành phần HTTP trả mã Gateway Timeout. | Chắc chắn DNS hay TCP lỗi; chắc chắn backend đã chết. | Xác định thành phần tạo 504, xem upstream status, request ID và thời gian tại proxy/backend. |
| `curl` báo `http_code=000` | Không có HTTP status hợp lệ được cURL nhận trong lần thử. | Server đã trả “HTTP 000” — **000 không phải mã trạng thái HTTP**. | Đọc exit code, stderr/verbose và các mốc thời gian để xác định giai đoạn thất bại. |

Một đường truyền có thể **đúng ở tầng thấp nhưng lỗi ở tầng cao**: DNS phân giải được, TCP kết nối, TLS bắt tay, nhưng HTTP 503. Ngược lại, nhận được HTTP 503 là bằng chứng đã đi đủ xa để có **phản hồi HTTP** qua đường đi đã sử dụng; không nên diễn giải ngay rằng chính DNS không hoạt động.

## 3. Phân biệt tương quan, dấu hiệu và nguyên nhân

Ba nhận định sau có độ mạnh rất khác nhau:

1. **Tương quan:** “Thời điểm tăng lỗi HTTP 502 trùng với lúc triển khai bản mới.”
2. **Giả thuyết có cơ sở:** “Log gateway cho thấy các request lỗi đi tới nhóm upstream vừa triển khai; có thể bản triển khai làm upstream từ chối kết nối.”
3. **Nguyên nhân được xác nhận:** “Request ID của các lần lỗi đều nhận `connection refused` khi kết nối tới upstream mới; ứng dụng mới không lắng nghe cổng cấu hình. Sau khi sửa port, test cùng tuyến và request thành công, tỷ lệ 502 trở về nền.”

Sự kiện A xảy ra trước B **chưa đủ** chứng minh A gây B. Thời điểm trùng nhau có thể do thay đổi lưu lượng, DNS cache hết hạn, failover, đường mạng khác hoặc một dịch vụ phụ thuộc. Hãy tìm **cơ chế** nối nguyên nhân đến triệu chứng và một phép thử đối chứng loại bỏ các lời giải thích cạnh tranh.

### Lập “sổ bằng chứng” đơn giản

| ID | Phát biểu | Loại | Nguồn và thời gian | Giới hạn/độ tin cậy |
| --- | --- | --- | --- | --- |
| E1 | Client A nhận `curl: (6) Could not resolve host` | Quan sát | stderr cURL, 02:10 UTC | Một máy, một lần thử; chưa biết đường DNS của client B |
| E2 | Resolver nội bộ trả NXDOMAIN với hostname đích | Quan sát | `nslookup`, 02:11 UTC | Chỉ phản ánh resolver được hỏi, có thể là dữ liệu cache/view |
| H1 | Resolver đang dùng cấu hình sai zone nội bộ | Giả thuyết | Suy ra từ E1, E2 | Cần đối chiếu resolver đúng và cấu hình client |
| E3 | Cùng máy hỏi resolver đúng thì nhận địa chỉ hợp lệ | Quan sát | Truy vấn đối chứng, 02:13 UTC | Chưa chứng minh request HTTPS đã thành công |
| C1 | Lỗi DNS trên đường phân giải của client A | Kết luận có điều kiện | E1–E3 cùng cấu hình | Cần thêm bằng chứng chính xác về resolver mà ứng dụng dùng để xác nhận nguyên nhân cuối cùng |

**Quy tắc:** mỗi kết luận trong báo cáo phải chỉ ngược được đến các bằng chứng. Khi dữ liệu mới mâu thuẫn với một giả thuyết, cập nhật hoặc bỏ giả thuyết; không sửa lời diễn giải để “cứu” kết luận ban đầu.

## 4. Viết giả thuyết có thể bị bác bỏ

Một giả thuyết hữu ích cần nêu **cơ chế**, **dự đoán có thể quan sát** và **kết quả khiến giả thuyết yếu đi**.

| Giả thuyết | Nếu đúng, kỳ vọng quan sát gì? | Bằng chứng nào làm nó yếu đi? |
| --- | --- | --- |
| H1: client đang dùng resolver không có zone nội bộ | Truy vấn qua resolver hiện tại thất bại; resolver chuẩn của môi trường trả bản ghi. | Cả hai resolver trả cùng địa chỉ đúng và ứng dụng thật sự dùng resolver chuẩn. |
| H2: cổng 443 bị chặn giữa client và đích | TCP SYN được gửi nhưng không có SYN-ACK hoặc nhận tín hiệu từ chối, phù hợp log network policy. | TCP 3-way handshake hoàn thành tới đúng IP/port qua cùng đường mạng ở thời điểm lỗi. |
| H3: lỗi tên chứng chỉ TLS | Client nhận lỗi xác minh hostname; SAN của chứng chỉ không bao phủ tên đang gọi. | Client dùng hostname tương ứng SAN, xác minh chứng chỉ thành công với cùng endpoint và trust store. |
| H4: gateway không đợi được backend | Gateway có request ID, upstream timeout hoặc thời gian chờ gần deadline của gateway. | Gateway không nhận request tương ứng, hoặc có bằng chứng client thất bại trước khi gửi được HTTP request. |

Không cần làm *tất cả* phép thử ngay. Chọn phép thử **phân biệt rõ nhất** hai hay nhiều giả thuyết đang cạnh tranh, ưu tiên phép thử đọc an toàn, nhỏ và có thể đối chiếu.

Một nguyên tắc thực dụng: **một thay đổi mỗi lần, cùng bối cảnh kiểm tra**. Nếu đồng thời đổi DNS, tắt proxy và tăng timeout rồi hệ thống chạy lại, bạn biết có cải thiện nhưng không biết thay đổi nào tạo ra cải thiện.

## 5. Quy trình khoanh vùng dựa trên bằng chứng

### Bước 1 — Khóa chặt bối cảnh sự cố

Ghi giờ UTC và múi giờ hiển thị; người dùng/máy/namespace; mạng nội bộ hay Internet; hostname, scheme, port, URL path; method; môi trường; version; proxy/VPN; tần suất; mã lỗi gốc; request ID/trace ID; timeout/retry; lần thử đối chứng. Xác định **ai bị ảnh hưởng và ai không** bằng dữ liệu thực tế.

Ví dụ “chỉ văn phòng A bị lỗi” cần được xác nhận bằng các lần thử cùng request ở A, B và có thể ở cùng một máy khi đổi sang một đường mạng khác có kiểm soát. Khác đường mạng thường kéo theo khác DNS, proxy, NAT và security policy, vì vậy phải ghi những yếu tố thay đổi.

### Bước 2 — Giữ nguyên kết quả thô

Ghi lệnh thực thi hoặc thao tác tái hiện, exit code, stderr, HTTP status, response headers phù hợp, thời gian từng giai đoạn, và log có request ID. Không chỉ ghi một câu “test thất bại”.

Ví dụ lệnh cURL trên Linux/macOS để lấy nhiều tín hiệu trong **một lần thử**; thay URL bằng endpoint được phép kiểm tra:

~~~bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 --max-time 12 \
  --write-out 'http=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://example.org/'
printf 'curl_exit=%s\n' "$?"
~~~

Trên Windows PowerShell, dùng `curl.exe` để tránh alias cũ của PowerShell:

~~~powershell
curl.exe --silent --show-error --output NUL --connect-timeout 3 --max-time 12 --write-out "http=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n" "https://example.org/"
$LASTEXITCODE
~~~

**Giới hạn:** các mốc cURL nêu trên là **thời gian cộng dồn từ đầu lần gọi**, không phải từng khoảng độc lập. `time_connect` đo đến khi kết nối TCP hoàn thành; `time_appconnect` đo đến khi hoàn tất TLS nếu có; `time_starttransfer` đo đến byte đầu tiên và bao gồm nhiều dạng chờ, không đồng nghĩa với thời gian chạy backend. DNS cache, tái sử dụng kết nối, proxy và HTTP/2 có thể làm một số mốc rất nhỏ hoặc bằng 0. Lệnh ví dụ chủ động đặt timeout 3/12 giây; ghi rõ nếu khác cấu hình ứng dụng.

**Phân biệt mã:** cURL có thể trả **exit code 0 khi HTTP status là 500/504**, vì chương trình đã nhận được một phản hồi HTTP; `http_code=000` thường đi cùng lỗi trước khi nhận status và **không phải HTTP 000**. Phải giữ ba trường tách biệt: stderr, exit code và HTTP status. Không bật `-k` / `--insecure` để che lỗi chứng chỉ khi điều tra TLS.

### Bước 3 — Xếp dữ kiện theo tầng, không nhảy thẳng đến nguyên nhân

~~~text
Có hostname cần phân giải?
   │
   ├── Kết quả DNS và resolver đang dùng đã biết?
   │      └── Chưa → đo thêm DNS, so sánh client/mạng
   │
   ├── Đúng IP và cổng? Có bằng chứng kết nối TCP?
   │      └── Chưa → đo TCP, route, log firewall
   │
   ├── HTTPS? Bắt tay TLS và xác thực tên/chứng chỉ?
   │      └── Chưa → xem TLS alert, SNI, chuỗi chứng chỉ
   │
   └── Có phản hồi HTTP?
          ├── Không → xem timeout, reset, proxy và log theo request
          └── Có → xem status, headers, body, gateway/upstream/backend
~~~

Cây này là **thứ tự thu bằng chứng**, không mặc định mọi lỗi phải qua tất cả bước: một client truy cập IP trực tiếp có thể không cần DNS; đường đi qua HTTP proxy có thể làm DNS/route/TLS ở vị trí khác; HTTP/3 dùng QUIC trên UDP thay vì TCP. Hãy ghi rõ giao thức và topology của request thực tế.

### Bước 4 — Thiết kế phép thử đối chứng có khả năng phân biệt

Thí dụ một người báo “DNS lỗi” vì không mở được HTTPS; giả thuyết cạnh tranh là DNS, TCP bị chặn, TLS sai chứng chỉ, hoặc ứng dụng trả HTTP 503.

| Phép thử | Kết quả và suy luận hợp lệ |
| --- | --- |
| `nslookup example.org` hoặc `dig example.org` | Xem một resolver trả gì. Nếu trả IP, chỉ xác nhận bước phân giải **của công cụ đó**; chưa chứng minh đường HTTPS. |
| `curl -v https://example.org/` | Xem remote IP, thông điệp kết nối, TLS và HTTP của **lần thử cụ thể**. Che Authorization/cookie trước khi chia sẻ trace. |
| `Test-NetConnection example.org -Port 443` trên PowerShell | Kiểm tra TCP đến IP/port đã chọn; `TcpTestSucceeded: True` không xác nhận TLS hay response HTTP. |
| `tracert example.org` trên Windows; `traceroute example.org` trên hệ Unix có công cụ | Chỉ hỗ trợ nhìn đường phản hồi TTL/ICMP; hop không trả lời không tự chứng minh gói ứng dụng bị chặn. |
| Đối chiếu gateway/backend theo **cùng request ID** | Có thể chỉ ra gateway nhận request hay chưa, upstream status/timing, client disconnect và lỗi xử lý. |

Nếu nghi DNS trả IP sai, có thể dùng cURL `--resolve` với **IP đích đã được xác minh và được phép thử** để giữ nguyên hostname/SNI mà gán địa chỉ cho đúng một lần gọi:

~~~bash
# IP 192.0.2.10 dưới đây thuộc dải dành cho tài liệu:
# đây là ví dụ cú pháp, KHÔNG phải endpoint thực tế.
curl --resolve 'api.example.test:443:192.0.2.10' \
  --connect-timeout 3 --max-time 12 \
  'https://api.example.test/health'
~~~

Đổi sang IP của máy chủ thật sau khi xác minh. Kết quả khác nhau giữa phép thử bình thường và `--resolve` có thể tăng độ tin cậy cho giả thuyết DNS hoặc khác biệt địa chỉ đích, nhưng vẫn phải xét cân bằng tải, CDN, proxy, TLS và topology. `--resolve` chỉ thay phần ánh xạ host/port cho cURL, không mô phỏng toàn bộ cơ chế DNS của ứng dụng. Không dùng lệnh bỏ qua proxy hoặc bỏ qua kiểm tra TLS một cách tùy tiện.

### Bước 5 — Đối chiếu ít nhất hai góc nhìn khi cần kết luận nguyên nhân

Ví dụ client phát hiện timeout ở 5,002 giây nhưng reverse proxy ghi upstream timeout ở 10,015 giây cho cùng request ID. Đây **không nhất thiết mâu thuẫn**: client đã hết deadline và rời kết nối trước khi proxy hết hạn. Kết luận “server trả 504 đến người dùng” chỉ đúng khi phía client có bằng chứng đã nhận HTTP 504.

Để kết luận một giai đoạn bị chậm, phải so thời gian cộng dồn ở client với log gateway/backend và chú ý các đồng hồ khác nhau có thể lệch. Nếu không có ID, ghép theo timestamp, phương thức, đường dẫn, nguồn và một số thuộc tính không nhạy cảm, đồng thời ghi mức chắc chắn của việc ghép.

### Bước 6 — Cập nhật giả thuyết và quyết định bước tiếp

Sau mỗi phép thử, ghi:

1. **Dữ liệu mới**: kết quả gốc, từ đâu, khi nào.
2. **Giả thuyết nào được củng cố hoặc suy yếu**; vì sao.
3. **Giới hạn còn lại**: kết quả có áp dụng cho mọi người dùng hay chỉ một đường đi?
4. **Phép thử tiếp theo**: rẻ, an toàn, phân biệt rõ và thu được bằng chứng mới.

Chỉ đề xuất sửa cấu hình khi cơ chế đủ rõ hoặc cần hành động giảm thiểu có kiểm soát. Nếu cần giảm thiểu ngay, ghi đó là **mitigation** và theo dõi kết quả; quá trình tìm nguyên nhân gốc vẫn có thể tiếp tục.

## 6. Ba tình huống phân tích suy luận sai

### Tình huống 1 — “Ping không được, server chắc đã chết”

Dữ liệu quan sát:

~~~text
ping 192.0.2.25
Request timed out.

curl -sS -o /dev/null -w 'http=%{http_code} total=%{time_total}\n' https://example.org/
http=200 total=0.190
~~~

Đây là **hai phép thử đến các đích có thể khác nhau**. Bạn *không được* dùng kết quả HTTP của `example.org` để bác bỏ lỗi kết nối tới `192.0.2.25`. Muốn so sánh, cần kiểm tra cùng một hostname/địa chỉ dịch vụ, xác nhận IP cURL chọn, đường đi và thời điểm.

Nếu phép thử TCP/HTTPS đến **chính đích 192.0.2.25** thành công trong lúc ICMP Echo không có phản hồi, có bằng chứng **ICMP không phản hồi nhưng dịch vụ HTTPS vẫn truy cập được** trên đường thử đó. Các khả năng như ICMP bị lọc, rate-limit hay server không trả Echo vẫn cần xem cấu hình/log để kết luận cụ thể.

**Bài học:** chỉ một phép thử đo tới đúng endpoint, giao thức và thời điểm mới có giá trị đối chứng trực tiếp.

### Tình huống 2 — “Trả 504 nên lỗi chắc ở firewall”

Dữ liệu minh họa:

~~~text
curl_exit=0
http=504
time_connect=0.041
time_appconnect=0.102
time_starttransfer=10.127
time_total=10.129
~~~

**Quan sát:** cURL kết nối và TLS thành công trong lần gọi; một tầng HTTP đã trả 504 sau khoảng 10,13 giây. **Diễn giải hợp lệ:** thời gian chờ byte đầu tiên lớn hơn nhiều so với giai đoạn kết nối và TLS. **Giả thuyết cần kiểm tra:** gateway chờ upstream quá hạn, backend xử lý chậm, upstream mất kết nối hoặc một tầng trung gian áp thời hạn.

**Kết luận không được phép:** “firewall chặn toàn bộ kết nối tới server”. Muốn phân biệt, lấy request ID và log gateway/upstream, kiểm tra timeout hữu hiệu, kết nối từ gateway tới backend và thời gian backend phục vụ cùng request.

### Tình huống 3 — “Đổi DNS xong hết lỗi nên lỗi do DNS”

Dữ liệu quan sát: sau khi kỹ thuật viên đồng thời **đổi DNS, ngắt VPN, xóa cache, khởi động lại trình duyệt**, người dùng truy cập lại được.

Đây là **kết quả sau nhiều thay đổi**, chưa đủ phân lập nguyên nhân. Có thể là DNS, proxy qua VPN, một phiên TLS lỗi, cache ứng dụng hoặc sự cố thoáng qua đã tự hết. Hãy ghi thời điểm và các thay đổi; kiểm tra DNS response trước/sau (nếu còn log), tuyến truy cập, cấu hình VPN và lịch sử lỗi. Khi cần thử lại, chỉ đổi một biến có kiểm soát trên môi trường được phép, tránh gây tái phát cho người dùng thật.

**Bài học:** cải thiện sau thao tác không tự biến thao tác thành nguyên nhân gốc đã xác minh.

## 7. Mẫu nhật ký điều tra có thể bàn giao

~~~text
Sự cố: INC-2026-EXAMPLE (minh họa)
Tác động: 8/12 client tại văn phòng A báo không vào được /health;
          client văn phòng B vẫn truy cập được (đã đo cùng thời điểm).
Thời gian: 2026-12-08 02:20:00–02:25:00 UTC
Nguồn kiểm tra: client-A1; mạng office-A; proxy/VPN: ...
Đích: HTTPS api.example.test:443 /health; method GET
Cách đo / phiên bản công cụ: curl ...; timeout kết nối 3 s, tổng 12 s
Quan sát E1: request #1, curl exit=6; http=000; stderr='Could not resolve host'
Quan sát E2: resolver đang cấu hình trả NXDOMAIN lúc 02:21 UTC
Quan sát E3: resolver chuẩn môi trường trả IP nội bộ lúc 02:22 UTC
Quan sát E4: (nếu có) truy vấn qua đường ứng dụng thực tế ...
Giả thuyết H1: client A dùng DNS resolver không có internal zone
Điều ủng hộ: E1, E2, E3
Điều chưa biết: ứng dụng có dùng cùng DNS resolver không; cache có cũ không
Phép thử tiếp theo: xác nhận resolver app sử dụng và test HTTPS cùng IP/SNI
Quyết định: chưa đổi cấu hình trên diện rộng khi chưa xác minh
Owner / thời gian cập nhật tiếp theo: ...
~~~

Trong tài liệu vận hành thực tế, thay mọi giá trị minh họa bằng số đo thật. Che token, cookie, thông tin cá nhân, URL có query nhạy cảm và nội dung payload trước khi lưu trữ/chia sẻ. Gắn **request ID**, **thời điểm UTC**, **điều kiện đo** và **số lần thử** để người khác có thể đọc độc lập; không sử dụng từ “đã xác định root cause” khi chỉ có E1–E3 như ví dụ.

## 8. Bài tập tự đánh giá có đáp án

### Bài A — Nhận diện loại phát biểu

Phân loại từng câu dưới đây:

1. “Trình duyệt báo `ERR_CERT_COMMON_NAME_INVALID` khi mở `https://service.example.test` lúc 10:15.”
2. “Chắc chắn hệ thống bị tấn công man-in-the-middle.”
3. “Chứng chỉ server hoặc proxy có thể không khớp hostname/SNI; cần kiểm tra SAN, đường đi và trust store.”
4. “Đối chiếu phiên bắt tay TLS ở client cho thấy chứng chỉ nhận về có SAN không chứa hostname được yêu cầu; cấu hình vhost TLS đã trỏ nhầm chứng chỉ, và sau khi sửa tên chứng chỉ, kết nối có xác minh TLS thành công trên cùng endpoint.”

**Đáp án:** (1) quan sát lỗi được báo cáo, cần giữ log để xác minh; (2) kết luận **không có chứng cứ đủ**; (3) giả thuyết và phép kiểm tra; (4) một kết luận có thể bảo vệ nếu có bằng chứng cấu hình, phiên TLS và phép thử lại phù hợp. Lỗi tên chứng chỉ không tự chứng minh có kẻ tấn công.

### Bài B — Kiểm tra giới hạn bằng chứng

Bạn thấy `nslookup` phân giải được IP và `Test-NetConnection` báo TCP/443 thành công, nhưng ứng dụng vẫn lỗi. Có thể khẳng định ứng dụng hoạt động không? Chọn bước kiểm tra nào?

**Đáp án:** Không. Hai công cụ chỉ xác nhận kết quả DNS của truy vấn và kết nối TCP ở lần thử tương ứng. Kiểm tra TLS xác thực đúng hostname/SNI, request HTTP thật với đúng Host/path/method, status/body và log application cùng request ID. Nếu ứng dụng qua proxy mà công cụ kiểm tra đi trực tiếp, cần đo lại đúng đường đi ứng dụng.

### Bài C — Một log 200 có đủ không?

Backend log HTTP 200 lúc 11:00:07; client báo timeout lúc 11:00:05. Người điều tra viết “Người dùng chắc đã nhận HTTP 200”.

**Đáp án:** Không. Status 200 tại backend chứng minh backend đã tạo hoặc ghi nhận kết quả 200 theo cách ghi log của nó; chưa chứng minh byte response đến client trước deadline. Đối chiếu **cùng request ID**, thời gian của gateway, trạng thái client disconnect, socket write và kết quả đọc từ client.

### Bài D — Chọn phép thử phân biệt

Từ một máy, `curl` không kết nối được TCP/443 đến hostname X. Bạn đang cân nhắc hai giả thuyết: H1 DNS trả IP sai; H2 IP đúng nhưng kết nối bị chặn. Hãy chọn phép thử tiếp theo.

**Đáp án gợi ý:** Ghi `remote_ip` hoặc địa chỉ đích mà cURL đang dùng, đối chiếu với bản ghi được kỳ vọng từ resolver có thẩm quyền với môi trường đó; nếu có IP đúng đã xác minh, thực hiện thử TCP/443 và HTTPS giữ nguyên Host/SNI tới IP đó trên đường được phép (có thể sử dụng `--resolve`). Nếu cùng IP đúng vẫn thất bại ở TCP, H1 suy yếu và tiếp tục kiểm tra route, ACL/firewall hoặc dịch vụ lắng nghe cổng. Nếu kết nối được khi ghim IP nhưng lỗi khi phân giải thông thường, tiếp tục kiểm tra DNS/cache/split-horizon; chưa đủ cơ sở bỏ qua mọi khác biệt proxy hoặc cân bằng tải.

## 9. Danh sách kiểm trước khi viết kết luận

- [ ] Tôi đã phân biệt **lời người dùng báo**, **kết quả đo gốc**, **suy luận**, **giả thuyết** và **kết luận**.
- [ ] Mỗi quan sát có nguồn, thời điểm, máy/mạng, hostname/IP/port, phương thức và điều kiện thử.
- [ ] Mã lỗi công cụ, HTTP status, timeout đã cấu hình và thời gian thực tế được ghi thành các trường riêng.
- [ ] Tôi đã chỉ ra phép thử **chứng minh được điều gì** và **không chứng minh được điều gì**.
- [ ] Tôi đã xem ít nhất một giả thuyết cạnh tranh và một phép thử có thể bác bỏ giả thuyết chính.
- [ ] Tôi không suy từ ICMP sang TCP/TLS/HTTP, từ DNS sang khả năng kết nối, hoặc từ HTTP 200 sang thành công nghiệp vụ.
- [ ] Các quan sát từ client, gateway và backend được ghép theo cùng request ID hoặc nêu rõ độ bất định.
- [ ] Tôi đã phân biệt việc hệ thống **phục hồi sau thay đổi** với việc **chứng minh nguyên nhân gốc**.
- [ ] Mọi thông tin xác thực và dữ liệu nhạy cảm đã được che trước khi chia sẻ log hoặc trace.

**Nguyên tắc chốt:** một chẩn đoán tốt luôn có thể lần ngược từ kết luận đến các dữ kiện đo được và chỉ ra bước thử nào có thể làm kết luận đó sai. Khi chưa có đủ bằng chứng, ghi rõ **“chưa xác minh”** là kết quả kỹ thuật trung thực và hữu ích hơn một nguyên nhân được khẳng định theo trực giác.

