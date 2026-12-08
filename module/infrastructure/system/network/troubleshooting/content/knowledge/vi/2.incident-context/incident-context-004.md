# Thu thông báo lỗi gốc, mã trạng thái và thời gian chờ thực tế

## Mục tiêu học tập

Trong chương **Bối cảnh sự cố** của mô-đun **NETWORK_TROUBLESHOOTING**, bước đầu tiên của chẩn đoán mạng là ghi lại **điều hệ thống thực sự quan sát được**. Trước khi kiểm tra DNS, IP, routing, TCP, TLS hoặc HTTP, người điều tra cần phân biệt lời mô tả của người dùng với bằng chứng do trình duyệt, ứng dụng, proxy và máy chủ ghi nhận. Việc này giúp khoanh vùng nguyên nhân bằng phép đo thay vì sửa cấu hình theo phỏng đoán.

Sau bài này, bạn có thể:

- Thu nguyên văn thông báo lỗi và nguyên nhân gốc (nếu có), gắn với yêu cầu cụ thể, thời điểm và nơi phát sinh.
- Phân biệt **mã HTTP do một máy chủ trả về**, **mã lỗi của công cụ/thư viện** và **lỗi kết nối không có phản hồi HTTP**.
- Đo tổng thời gian thực tế và các mốc DNS, kết nối TCP, bắt tay TLS, chờ byte đầu tiên và tải phản hồi.
- Đối chiếu timeout ở client, proxy và ứng dụng để chọn bước kiểm tra tiếp theo có căn cứ.

## 1. Vì sao phải bắt đầu bằng thông báo lỗi gốc?

Câu nói “API không chạy”, “mạng bị timeout” hay “trả lỗi 500” chưa cho biết thành phần nào thất bại. Một ứng dụng có thể hiển thị “Không thể kết nối” trong cả ba tình huống khác nhau: DNS không phân giải được tên, chứng chỉ TLS không hợp lệ, hoặc máy chủ đã trả HTTP 503 nhưng lớp giao diện chỉ hiện một thông báo chung.

**Thông báo lỗi gốc** là thông điệp gần nơi lỗi thực sự phát sinh nhất mà bạn có thể lấy được, ví dụ `curl: (6) Could not resolve host`, `connect ETIMEDOUT`, `certificate verify failed` hoặc dòng HTTP `HTTP/1.1 504 Gateway Timeout`. Nếu một thư viện bọc lỗi thành `NetworkError` hoặc `Request failed`, hãy giữ cả thông điệp bên ngoài lẫn thuộc tính `cause`, stack trace, mã lỗi nội bộ và thông tin phản hồi bên trong (nếu có).

Một bản ghi sự cố có giá trị cần trả lời được sáu câu hỏi:

| Câu hỏi | Dữ liệu cần thu | Lý do |
| --- | --- | --- |
| **Ai gặp lỗi?** | Máy trạm/ứng dụng, môi trường, vùng mạng, phiên bản ứng dụng | Xác định phạm vi ảnh hưởng và khác biệt giữa các client |
| **Gọi gì?** | Scheme, hostname, cổng, phương thức, đường dẫn API đã ẩn dữ liệu nhạy cảm | Biết chính xác đích và thao tác đang lỗi |
| **Khi nào?** | Thời điểm bắt đầu/kết thúc, ngày và múi giờ (ưu tiên UTC) | Ghép sự kiện ở các hệ thống không cùng máy |
| **Thấy gì?** | Thông báo nguyên văn, mã lỗi của công cụ, HTTP status, response headers thích hợp | Phân biệt lớp gây lỗi |
| **Mất bao lâu?** | Thời gian đo được, timeout đã cấu hình, số lần retry | Phân biệt hết hạn phía client và phản hồi từ upstream |
| **Liên kết log nào?** | Request ID, trace ID, correlation ID hoặc ID giao dịch | Theo cùng một request qua các tầng |

**Lưu ý:** lưu thông tin đủ để tái hiện, nhưng che access token, cookie, API key, mật khẩu, dữ liệu cá nhân và phần query string nhạy cảm trước khi chia sẻ log, screenshot hoặc HAR. Đừng gửi toàn bộ nội dung yêu cầu chứa thông tin thật chỉ để minh họa lỗi mạng.

## 2. Thu lỗi ở đúng nguồn, trước khi các lớp bọc làm mất chi tiết

Đi từ nơi người dùng nhìn thấy lỗi đến nơi có thông tin kỹ thuật gần lỗi nhất:

1. **Giao diện hoặc ứng dụng gọi API:** chụp thông báo, thời điểm, thao tác và số lần thử; mở log ứng dụng để lấy mã lỗi, stack trace và `cause`. Ghi lại phiên bản client, cấu hình timeout và retry có hiệu lực.
2. **Trình duyệt:** mở Developer Tools → **Network**, tái hiện một lần có kiểm soát, chọn request lỗi. Ghi lại **Request URL** (đã ẩn thông tin nhạy cảm), **Method**, **Status**, **Timing**, request/response headers, redirect và request/trace ID nếu có. Bật **Preserve log** khi thao tác làm điều hướng trang. Kiểm tra **Console** để thấy lỗi TLS, CORS hoặc lỗi JavaScript bổ sung.
3. **Dòng lệnh:** chạy một yêu cầu đọc an toàn bằng `curl` với cùng hostname, cổng, scheme và đường dẫn. Lưu riêng exit code, HTTP code và các mốc thời gian. Việc chuyển từ POST sang GET hoặc từ HTTPS sang HTTP có thể tạo một kết quả khác: phải ghi rõ sự khác biệt.
4. **Gateway, reverse proxy, load balancer và server:** tìm theo trace/request ID trong cùng khoảng thời gian. So sánh HTTP status do từng tầng phát sinh, upstream status, thời gian xử lý, thời gian chờ backend, sự kiện ngắt kết nối và retry.

Trình duyệt hiển thị `(failed)`, `status 0` hoặc JavaScript `TypeError: Failed to fetch` không chứng minh máy chủ đã trả HTTP 0: **HTTP không có mã trạng thái 0**. Lỗi kết nối, TLS, CORS hoặc một số chính sách trình duyệt có thể khiến JavaScript không đọc được phản hồi HTTP. Hãy kiểm tra Network/Console và log phía server trước khi kết luận.

### Phân biệt ba loại “mã lỗi”

| Dấu hiệu quan sát | Ý nghĩa có thể rút ra | Điều chưa thể kết luận |
| --- | --- | --- |
| `curl: (6) Could not resolve host` | cURL không phân giải được hostname trong lần thử đó | Chưa đủ bằng chứng rằng máy chủ ứng dụng đang down |
| `curl: (7) Failed to connect` | Không thiết lập được kết nối TCP tới đích mà cURL đã chọn | Chưa xác định do firewall, dịch vụ không nghe cổng hay đường đi |
| `curl: (35)` hoặc `(60)` | Có sự cố liên quan bắt tay SSL/TLS hoặc xác thực chứng chỉ | Không nên “sửa” bằng cách tắt xác minh chứng chỉ |
| `curl: (28) Operation timed out` | Đã hết một thời hạn cURL áp dụng cho yêu cầu | Timeout có thể ở phân giải tên, kết nối hoặc chờ dữ liệu; phải xem thời điểm và log |
| `http_code=000` | cURL không nhận được HTTP status hợp lệ cho lần đo | Không phải mã trạng thái HTTP do server trả |
| HTTP `408` | Một thành phần HTTP trả *Request Timeout* | Không đồng nghĩa với timeout do client tự báo |
| HTTP `429` | Có phản hồi giới hạn tốc độ yêu cầu | Không tự suy ra trục trặc DNS/routing |
| HTTP `502` / `503` / `504` | Một tầng HTTP đã trả lỗi gateway, tạm không sẵn sàng hoặc gateway timeout | Chưa xác định nguyên nhân nằm ở backend nào |
| `499` trong access log Nginx | Nginx ghi nhận client đóng kết nối trước khi nhận phản hồi hoàn chỉnh | 499 là mã log không chuẩn, không mặc nhiên là status đã trả đến client |

Lưu ý rằng `curl` mặc định có thể **thoát với exit code 0 ngay cả khi nhận HTTP 404 hoặc 504** vì đã nhận được phản hồi HTTP hợp lệ về mặt giao thức. Tùy chọn `--fail` thay đổi hành vi này. Do vậy **exit code của chương trình**, **HTTP status** và **thông báo lỗi** phải được ghi thành các trường riêng.

## 3. “Chờ 5 giây” là chờ ở giai đoạn nào?

Từ “timeout” mô tả một **thời hạn đã hết**, không tự chỉ ra vị trí lỗi. Một request HTTPS có thể trải qua các bước:

~~~text
Client
  │  [Phân giải DNS]
  ├──[Kết nối TCP đến đích / proxy]
  ├──[Bắt tay TLS nếu dùng HTTPS]
  ├──[Gửi request]
  ├──[Chờ byte đầu tiên: TTFB]
  └──[Nhận hết response] ──> Hoàn tất
        ↑
        Mỗi tầng có thể có deadline/timeout riêng
~~~

Các mốc thời gian quan trọng trong `curl -w` là **mốc cộng dồn tính từ đầu lần gọi**, không phải thời lượng riêng lẻ của từng giai đoạn:

| Chỉ số cURL | Ý nghĩa | Cách đọc đúng |
| --- | --- | --- |
| `time_namelookup` | Đến khi hoàn tất phân giải tên | Có thể rất nhỏ do cache hoặc không cần phân giải mới |
| `time_connect` | Đến khi kết nối TCP hoàn thành | Muốn ước lượng riêng TCP: lấy mốc này trừ mốc DNS (khi cùng luồng kết nối) |
| `time_appconnect` | Đến khi bắt tay TLS/SSL hoàn thành | Thường bằng 0 khi không có bắt tay TLS mới |
| `time_pretransfer` | Đến lúc sẵn sàng chuyển dữ liệu request | Không đồng nhất với lúc backend bắt đầu xử lý |
| `time_starttransfer` | Đến lúc client nhận byte đầu tiên của phản hồi | Chứa nhiều thành phần chờ: đường truyền, proxy, hàng đợi và backend |
| `time_total` | Đến khi lần truyền kết thúc hoặc thất bại | Đối chiếu với timeout thực tế và kích thước response |

Ví dụ: `time_connect = 0.040 s`, `time_appconnect = 0.110 s`, `time_starttransfer = 8.200 s` và `time_total = 8.205 s`. Việc kết nối và TLS hoàn thành nhanh nhưng phải chờ byte đầu tiên lâu là **dấu hiệu cần kiểm tra các tầng sau kết nối**. Chưa thể khẳng định backend xử lý mất 8 giây: proxy có thể xếp hàng, đợi upstream, hoặc tuyến mạng sau proxy bị chậm.

**Thời gian chờ cấu hình khác thời gian đã quan sát:** tùy chọn connect timeout, tổng timeout, timeout chờ đọc, idle timeout của proxy và deadline của request là các giới hạn khác nhau. Tổng thời gian thực tế có thể dài hơn một chút do cách đo và scheduler; cũng có thể ngắn hơn vì một tầng khác cắt kết nối trước. Ghi cả hai con số kèm đơn vị và nơi cấu hình.

Ví dụ hệ thống có client timeout **5 s**, gateway upstream timeout **10 s**, ứng dụng backend deadline **30 s**. Nếu client chủ động ngắt ở khoảng 5 s thì client **không nhất thiết nhận được** HTTP 504 do gateway phát sau đó. Người điều tra phải so sánh log cùng request ID tại ba tầng, tránh lấy mã 504 ở một lần thử khác để giải thích lần thử đã kết thúc ở client.

## 4. Thực hành đo bằng cURL

Chỉ chạy thử trên endpoint và môi trường bạn được phép truy cập; ưu tiên GET/health check chỉ đọc. Dùng đúng scheme/hostname/port/path đã ghi nhận. Lần đo dưới đây **chủ động đặt** connect timeout 3 giây và tổng timeout 15 giây, vì vậy phải ghi lại hai giá trị đó trong báo cáo; chúng có thể khác cấu hình của ứng dụng đang gặp lỗi.

### Linux / macOS

~~~bash
curl --silent --show-error \
  --output /dev/null \
  --dump-header response-headers.txt \
  --connect-timeout 3 --max-time 15 \
  --write-out 'http=%{http_code} ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ready=%{time_pretransfer}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://example.org/health'
printf 'curl_exit=%s\n' "$?"
~~~

### Windows PowerShell

Trong Windows PowerShell, hãy gọi **`curl.exe`** để tránh nhầm với alias `curl` của `Invoke-WebRequest` ở một số phiên bản.

~~~powershell
curl.exe --silent --show-error --output NUL --dump-header response-headers.txt --connect-timeout 3 --max-time 15 --write-out "http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ready=%{time_pretransfer}s ttfb=%{time_starttransfer}s total=%{time_total}s\n" "https://example.org/health"
$LASTEXITCODE
~~~

Các lệnh ghi HTTP status và các mốc đo dù phản hồi là lỗi HTTP. File `response-headers.txt` có thể chứa cookie hoặc header nhạy cảm, vì vậy cần bảo vệ và che dữ liệu trước khi chia sẻ. Dùng `curl -v` hoặc `--trace-time` khi cần thêm dấu thời gian và chi tiết kết nối; kiểm tra và che thông tin xác thực trong bản log verbose trước khi gửi cho người khác. **Không** sử dụng `-k` / `--insecure` để làm lỗi chứng chỉ “biến mất” khi đang điều tra TLS.

Một kết quả **minh họa** khi gateway trả HTTP 504 sau khoảng 10 giây:

~~~text
http=504 ip=203.0.113.10 dns=0.015s tcp=0.043s tls=0.095s ready=0.100s ttfb=10.116s total=10.118s
curl_exit=0
~~~

Đọc kết quả theo thứ tự:

1. `http=504` chứng minh cURL đã nhận **một phản hồi HTTP** báo Gateway Timeout. Xem header `Server`, `Via` và log request ID để xác định thành phần phát mã này; không kết luận ngay backend là thủ phạm.
2. DNS, TCP và TLS đều hoàn tất trong khoảng **0,1 giây**. Thời gian chủ yếu nằm trước khi nhận byte đầu tiên.
3. `total=10.118s` là thời gian thực tế của lần thử; nó gần ngưỡng 10 giây có thể được áp dụng bởi một gateway, nhưng cần kiểm tra cấu hình và log để xác minh.
4. `curl_exit=0` cho biết công cụ đã nhận phản hồi thành công ở mức truyền HTTP; nó **không** có nghĩa nghiệp vụ trả về thành công.

Một kết quả khác:

~~~text
curl: (28) Operation timed out after 5002 milliseconds with 0 bytes received
http=000 dns=0.019s tcp=0.050s tls=0.120s ready=0.121s ttfb=0.000s total=5.002s
curl_exit=28
~~~

Ở đây client đã hoàn tất TLS nhưng không nhận được HTTP status/byte đầu tiên trước khi hết giới hạn 5 giây. Bước tiếp theo là đối chiếu access log và deadline của gateway/backend cùng thời điểm. Không thể gán nguyên nhân cho TCP chỉ vì có chữ “timeout”. Lưu ý ví dụ này giả định một lần thử **đặt `--max-time 5`**, khác giới hạn 15 giây ở lệnh mẫu phía trên.

### Các sai lệch thường gặp khi đo

- Đo GET `/health` rồi dùng kết quả đó để khẳng định POST `/orders` ổn: đường xử lý, method và dữ liệu khác nhau. Chỉ thử thao tác có tác dụng phụ khi đã được cho phép, và đánh dấu rõ request thử.
- So sánh một lần thử qua proxy với một lần thử đi trực tiếp, hoặc hai máy client dùng DNS khác nhau, mà không ghi đường đi. `remote_ip`, proxy, VPN và môi trường cần được ghi nhận.
- Bật cache, keep-alive, HTTP/2 multiplexing hoặc retry mà không ghi rõ: các mốc DNS/kết nối có thể bằng 0 hoặc thuộc một kết nối tái sử dụng; nhiều lần thử có thể bị gộp thành một tổng thời gian ở lớp ứng dụng.
- Kết luận **TTFB = thời gian chạy hàm backend**: TTFB còn phụ thuộc độ trễ mạng, proxy và hàng đợi.
- Chỉ chụp status trên giao diện và bỏ qua exit code, thông báo lỗi và timestamp, khiến các sự kiện thuộc những lần thử khác nhau bị trộn lẫn.

## 5. Ghép bằng chứng theo dòng thời gian và request ID

Ví dụ một sự cố được phản ánh là “đôi lúc API quá chậm”. Sau khi đồng bộ thời gian ở client và server, bạn tìm thấy các bản ghi **minh họa** sau:

| Nguồn | Thời điểm UTC | Bằng chứng |
| --- | --- | --- |
| Client | 02:15:00.000 | Bắt đầu GET `/api/items`, trace ID `req-7`, timeout cấu hình 5.000 ms |
| Gateway | 02:15:00.080 | Nhận request `req-7`, bắt đầu chờ upstream |
| Client | 02:15:05.003 | Phát `ETIMEDOUT` sau 5.003 ms, không nhận HTTP status |
| Gateway | 02:15:10.091 | Ghi log upstream timeout 10.011 ms cho `req-7` |

Hai con số khoảng **5 giây** và **10 giây** cùng đúng: client hết hạn trước, gateway tiếp tục chờ upstream và chỉ sau đó ghi lỗi của nó. Nếu gateway tạo HTTP 504 khi client đã đóng kết nối, **không được** ghi “client nhận HTTP 504” nếu không có bằng chứng từ phía client. Kiểm tra gateway có thấy client disconnect hay không và dùng trace ID để truy tiếp log backend. Nếu đồng hồ giữa các máy lệch nhau, dùng duration riêng từng tầng và ghi rõ sai số đồng hồ trước khi dựng thứ tự.

Khi sự cố khó tái hiện, nên ghi nhiều lần thử ở các thời điểm khác nhau (cả thành công và thất bại), kèm tần suất, nguồn mạng và cùng cấu hình. **Không** lặp lại các thao tác ghi dữ liệu hoặc tăng tải vào hệ thống đang gặp sự cố chỉ để lấy thêm log.

## 6. Mẫu biên bản thu bằng chứng

Một bản ghi ngắn nhưng đủ dữ kiện để bàn giao cho người phụ trách DNS, mạng, gateway hoặc ứng dụng:

~~~text
Mã sự cố / người ghi:
Triệu chứng người dùng thấy:
Môi trường / client / phiên bản:
Nguồn mạng, proxy/VPN (nếu có):
Thời điểm bắt đầu (UTC) / thời điểm kết thúc (UTC):
Đích (scheme, hostname, port, path đã ẩn dữ liệu nhạy cảm):
HTTP method / thao tác và điều kiện tái hiện:
Thông báo lỗi nguyên văn / inner cause / stack trace liên quan:
Mã lỗi thư viện hoặc curl exit:
HTTP status client thực sự nhận (hoặc "không có"):
Response headers liên quan (đã che dữ liệu nhạy cảm):
Request ID / trace ID / số lần retry:
Timeout cấu hình (loại, giá trị, tầng đặt):
Thời gian thực tế: DNS / TCP / TLS / TTFB / tổng:
Log đối chiếu ở gateway và backend:
Tần suất, lần thử thành công dùng để so sánh:
Giả thuyết hiện tại, bằng chứng ủng hộ/phản bác:
Bước đo/kiểm tra kế tiếp:
~~~

Ví dụ cách viết **kết luận quan sát** có thể kiểm chứng:

> Lúc 02:15:05.003 UTC, client `req-7` kết thúc sau 5,003 giây với `ETIMEDOUT` và không nhận HTTP status; gateway ghi upstream timeout cho cùng request sau khoảng 10 giây. Cần kiểm tra deadline 5 giây phía client và thời gian chờ upstream tại gateway/backend trước khi thay đổi cấu hình.

Tránh viết “lỗi chắc do DNS”, “tăng timeout lên 60 giây sẽ hết” khi chưa có số liệu về quá trình phân giải, kết nối và xử lý yêu cầu.

## 7. Bài tập tình huống

**Tình huống A:** một máy trạm ghi `curl: (6) Could not resolve host: api.example.org`, `http_code=000`, `total=0.04s`. Người dùng nói “server trả 500”.

- Dữ kiện thực tế là **không thu được HTTP status**, và lần thử của cURL dừng ở bước phân giải tên.
- Hãy kiểm tra hostname, cấu hình DNS và khả năng phân giải tên từ **đúng máy/mạng đang lỗi**. Không bắt đầu bằng việc sửa mã ứng dụng vì chưa có request HTTP đến ứng dụng.

**Tình huống B:** client nhận HTTP 504 sau 10.1 giây, kết nối TLS hoàn thành trong 0.1 giây.

- Lỗi là **phản hồi HTTP ở tầng gateway**, không phải mã lỗi kết nối TLS.
- Ghi request ID và đối chiếu thời gian chờ upstream, trạng thái backend và chính sách gateway; chưa đủ dữ kiện để kết luận backend chết hay mạng chặn.

**Tình huống C:** ứng dụng di động báo timeout sau 3 giây; log reverse proxy của cùng trace ID cho thấy backend trả 200 sau 4 giây.

- Hai quan sát không mâu thuẫn: client có thể đã hết deadline và ngắt trước khi phản hồi hoàn tất.
- Kiểm tra timeout thực tế ở client, retry, thời điểm proxy nhận request, server duration và việc proxy gửi được bao nhiêu byte đến client. Mã 200 ở log backend không chứng minh người dùng đã nhận 200.

**Tự kiểm tra:** với mỗi tình huống, hãy trả lời (1) client đã nhận **HTTP status nào**, nếu có; (2) **đã biết chắc** giai đoạn nào thành công/thất bại; (3) cần **một phép đo hay log tiếp theo** nào để thu hẹp nguyên nhân. Phân biệt rõ *quan sát* và *giả thuyết* là yêu cầu quan trọng nhất của bước thu thập bối cảnh sự cố.
