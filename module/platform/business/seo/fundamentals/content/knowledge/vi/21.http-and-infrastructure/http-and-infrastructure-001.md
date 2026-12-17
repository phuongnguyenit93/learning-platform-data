# Đọc mã trạng thái HTTP và ý nghĩa vận hành của từng nhóm

Mỗi khi trình duyệt, crawler hoặc ứng dụng gọi một URL, máy chủ trả về một HTTP response. Mã trạng thái cho biết request đang tiếp tục, đã thành công, cần chuyển hướng, không thể đáp ứng do request hoặc quyền truy cập, hay máy chủ gặp lỗi. Với SEO, mã trạng thái là tín hiệu kỹ thuật quan trọng vì nó giúp công cụ tìm kiếm quyết định có thể đọc nội dung, đi theo redirect, ngừng sử dụng URL hay thử lại sau.

Không thể nhìn một mã trạng thái rồi kết luận toàn bộ tình trạng của trang. URL trả 200 vẫn có thể chứa trang lỗi hoặc nội dung rỗng; redirect 301 có thể trỏ sai đích; lỗi 503 có thể xuất hiện ở CDN dù máy chủ gốc vẫn hoạt động. Cần hiểu ý nghĩa HTTP theo chuẩn, sau đó đối chiếu cách Googlebot xử lý, nội dung thực tế và vị trí lỗi trong hạ tầng.

Bài học này giúp người làm SEO đọc các nhóm mã 1xx–5xx, chọn mã phù hợp cho từng tình huống, chẩn đoán lỗi qua CDN/proxy/origin, hiểu tác động đến crawl và index, và thiết lập giám sát để phát hiện sự cố trước khi chúng ảnh hưởng diện rộng.

Sau bài học này, người học có thể:

- Giải thích cấu trúc mã HTTP ba chữ số và năm nhóm trạng thái.
- Phân biệt mã phản hồi cuối với phản hồi thông tin trung gian.
- Hiểu các mã thường gặp như 200, 204, 206, 301, 302, 304, 307, 308, 401, 403, 404, 410, 429, 500, 502, 503 và 504.
- Chọn status code phù hợp cho trang tồn tại, trang chuyển, trang đã xóa, bảo trì và lỗi ứng dụng.
- Diễn giải tác động của từng nhóm đối với Googlebot, crawl rate và index.
- Phân biệt 404 thật với soft 404 và trang lỗi trả 200.
- Truy vết lỗi qua CDN, WAF, load balancer, reverse proxy và origin server.
- Kiểm tra response bằng trình duyệt, curl, log và Search Console.
- Xây dựng dashboard, cảnh báo và quy trình xử lý sự cố HTTP.

## 1. HTTP response và mã trạng thái

### Một response gồm những gì?

Một HTTP response thường có:

- Status line: phiên bản HTTP, mã trạng thái và reason phrase nếu có.
- Response headers: metadata như Content-Type, Cache-Control, Location, Retry-After và ETag.
- Response body: nội dung HTML, JSON, ảnh, video hoặc dữ liệu khác; một số mã không có body.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: public, max-age=300

<!doctype html>
<html lang="vi">
  <head><title>Máy lọc nước RO</title></head>
  <body><h1>Máy lọc nước RO</h1></body>
</html>
~~~

Mã 200 cho biết request thành công theo ngữ nghĩa HTTP. Header mô tả loại nội dung và chính sách cache. Body chứa tài liệu mà client sẽ xử lý.

### Mã trạng thái có ba chữ số

Mã trạng thái HTTP hợp lệ nằm trong khoảng 100 đến 599. Chữ số đầu xác định nhóm; hai chữ số sau xác định mã cụ thể trong nhóm. Reason phrase như OK, Not Found hoặc Service Unavailable chỉ là mô tả dễ đọc, không phải phần quyết định ngữ nghĩa của mã.

| Nhóm | Tên | Ý nghĩa tổng quát |
|---|---|---|
| 1xx | Informational | Đã nhận một phần request; quá trình vẫn tiếp tục |
| 2xx | Successful | Request được nhận, hiểu và xử lý thành công |
| 3xx | Redirection | Client cần thực hiện hành động tiếp theo, thường là truy cập URL khác |
| 4xx | Client Error | Request không thể được đáp ứng do vấn đề ở request hoặc quyền truy cập |
| 5xx | Server Error | Máy chủ không thể hoàn thành một request có vẻ hợp lệ |

HTTP là giao thức có thể mở rộng. Client cần hiểu nhóm của một mã ngay cả khi chưa biết mã cụ thể. Ví dụ, mã mở rộng 471 vẫn thuộc nhóm 4xx và được xử lý theo ngữ nghĩa chung của nhóm lỗi phía client.

### Status code không phải kết luận về chất lượng trang

HTTP trả lời câu hỏi “request được xử lý như thế nào?”. Nó không tự đánh giá:

- Nội dung có hữu ích hay không.
- Trang có đủ điều kiện được index hay không.
- Canonical có chính xác hay không.
- Structured data có hợp lệ hay không.
- Trang có đáp ứng nhu cầu tìm kiếm hay không.

Response 200 là điều kiện kỹ thuật thuận lợi để nội dung được xử lý, nhưng không bảo đảm URL được lập chỉ mục.

## 2. Nhóm 1xx — Informational

Mã 1xx là phản hồi tạm thời trong quá trình xử lý request. Nó thông báo tiến trình hoặc trạng thái kết nối trước khi server gửi response cuối cùng thuộc nhóm 2xx–5xx. Phản hồi 1xx không phải kết quả cuối cùng của request và không chứa body.

### Các mã thường gặp

| Mã | Tên | Ý nghĩa |
|---|---|---|
| 100 | Continue | Server nhận phần đầu request và client có thể tiếp tục gửi phần body |
| 101 | Switching Protocols | Server đồng ý chuyển sang giao thức được nêu trong header Upgrade |
| 102 | Processing | Server đã nhận request và đang xử lý; thường gặp trong WebDAV |
| 103 | Early Hints | Server gửi sớm một số header gợi ý trước response cuối, thường để client chuẩn bị tải tài nguyên |

### 100 Continue

Client có thể gửi header Expect: 100-continue trước khi gửi body lớn. Nếu server trả 100, client tiếp tục gửi body. Server sau đó vẫn phải gửi response cuối, ví dụ 201 hoặc 400.

### 101 Switching Protocols

Server chấp nhận chuyển giao thức, ví dụ từ HTTP sang WebSocket khi request có cơ chế Upgrade phù hợp. 101 không có nghĩa trang HTML đã được trả về.

### 103 Early Hints

103 cho phép server gửi một số gợi ý sớm, thường liên quan đến preload hoặc preconnect, trước khi nội dung response cuối sẵn sàng. Nó có thể giúp trình duyệt bắt đầu tải tài nguyên sớm hơn nhưng không thay thế response cuối và không phải tín hiệu index riêng.

### Ý nghĩa đối với SEO

Crawler hoặc client phải tiếp tục chờ response cuối. Không đánh giá URL chỉ dựa trên 100 hoặc 103. Khi debug, xem toàn bộ chuỗi response trong Network hoặc log để biết mã cuối cùng là gì.

## 3. Nhóm 2xx — Successful

Nhóm 2xx cho biết request được nhận, hiểu và xử lý thành công theo ngữ nghĩa của phương thức HTTP. Tuy nhiên, “thành công” không phải lúc nào cũng có nghĩa server trả về một trang HTML hoàn chỉnh.

### 200 OK

200 OK là mã thường gặp nhất khi tải trang HTML. Nó cho biết request thành công và response body mang nội dung phù hợp với phương thức request.

Đối với SEO:

- Google có thể chuyển nội dung nhận được sang bước xử lý tiếp theo, bao gồm hệ thống index.
- 200 không bảo đảm URL được index.
- Nếu body là trang trắng, thông báo lỗi hoặc nội dung không tồn tại, Google có thể nhận diện soft 404.
- Trang lỗi tùy biến vẫn cần trả 404 nếu tài nguyên thực sự không tồn tại.

### 201 Created

201 Created cho biết request đã tạo ra một hoặc nhiều tài nguyên mới. Server thường cung cấp tài nguyên mới trong response hoặc header Location để client biết URL được tạo.

Ví dụ API tạo một bài đăng mới có thể trả 201. Với trang web công khai, nếu URL bài viết mới đã được tạo và có thể truy cập, request GET đến URL đó thường sẽ trả 200.

### 202 Accepted

202 Accepted cho biết request đã được chấp nhận để xử lý nhưng công việc chưa hoàn tất. Đây là trạng thái phù hợp với tác vụ bất đồng bộ, chẳng hạn yêu cầu tạo báo cáo hoặc xử lý video trong hàng đợi.

Không nên dùng 202 như response mặc định cho trang HTML cần trả nội dung ngay. Theo tài liệu Google, crawler có thể chờ một khoảng thời gian giới hạn rồi chuyển nội dung nhận được sang bước tiếp theo; giới hạn có thể phụ thuộc user-agent.

### 203 Non-Authoritative Information

203 Non-Authoritative Information cho biết proxy đã biến đổi response từ server gốc. Nội dung có thể vẫn được sử dụng, nhưng cần hiểu rằng client nhận một biểu diễn đã được intermediary xử lý.

Trong vận hành, nếu response bị proxy thay đổi, hãy kiểm tra nội dung, header và cache để bảo đảm HTML cuối cùng vẫn chính xác.

### 204 No Content

204 No Content cho biết request thành công nhưng response không có nội dung. Mã này phù hợp với API thực hiện thao tác mà không cần trả body, ví dụ cập nhật một trạng thái.

Không dùng 204 cho trang HTML cần nội dung để Google xử lý. Nếu URL trang chính trả 204, crawler không nhận được nội dung trang.

### 205 Reset Content

205 Reset Content cho biết client nên reset giao diện hoặc trạng thái nhập liệu sau khi request hoàn tất. Nó không phải response thông thường cho trang nội dung SEO.

### 206 Partial Content

206 Partial Content cho biết server trả một phần biểu diễn theo Range request. Mã này thường dùng cho video, âm thanh hoặc file lớn cho phép tải theo đoạn.

Ví dụ:

~~~http
HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 0-999/5000
Content-Length: 1000
~~~

206 phù hợp khi client chủ động yêu cầu một dải byte. Không cấu hình website trả 206 cho toàn bộ request GET HTML thông thường.

### Bảng diễn giải 2xx trong SEO

| Mã | Khi nào phù hợp? | Lưu ý SEO |
|---|---|---|
| 200 | Trang hoặc tài nguyên đã tải thành công | Nội dung vẫn cần được đánh giá; 200 không bảo đảm index |
| 201 | Request tạo tài nguyên thành công | Thường gặp ở API tạo dữ liệu, không phải response GET trang thông thường |
| 202 | Tác vụ đã nhận nhưng còn xử lý | Không nên trả placeholder lâu dài cho trang cần index |
| 203 | Proxy trả response đã biến đổi | Kiểm tra nội dung sau proxy |
| 204 | Thành công nhưng không có body | Không dùng cho trang HTML cần nội dung |
| 205 | Yêu cầu client reset giao diện | Ít gặp trong crawl nội dung |
| 206 | Trả một phần dữ liệu theo Range | Phù hợp với tài nguyên hỗ trợ tải từng phần |

## 4. Nhóm 3xx — Redirection

Nhóm 3xx cho biết client cần thực hiện hành động tiếp theo để hoàn thành request. Phần lớn trường hợp website dùng 3xx để chuyển URL cũ sang URL mới, chuẩn hóa host hoặc HTTPS.

### 301 Moved Permanently

301 cho biết tài nguyên đã được chuyển vĩnh viễn sang URL khác. Response thường có header Location:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://example.com/danh-muc-moi/
~~~

Dùng khi URL cũ không còn là địa chỉ chuẩn và URL mới sẽ thay thế lâu dài, ví dụ:

- HTTP chuyển sang HTTPS.
- Host cũ chuyển sang host chuẩn.
- URL sản phẩm đổi slug vĩnh viễn.
- Hai trang được hợp nhất vào một URL tương đương.

Google xem 301 là tín hiệu mạnh rằng URL đích nên được xử lý như URL thay thế. Redirect vẫn cần đúng ngữ cảnh; không chuyển hàng loạt URL cũ sang trang chủ nếu nội dung không tương đương.

### 302 Found

302 cho biết tài nguyên tạm thời được tìm thấy ở URL khác. Dùng khi dự kiến URL gốc sẽ được sử dụng lại, ví dụ chuyển tạm trong một chiến dịch hoặc khi bảo trì ngắn hạn.

Google thường đi theo 302 nhưng xem đây là tín hiệu yếu hơn 301 về việc chọn URL đích làm URL chuẩn.

### 303 See Other

303 yêu cầu client truy cập tài nguyên khác bằng GET để xem kết quả của request trước. Mã này thường được dùng trong luồng POST/Redirect/GET sau khi xử lý form.

### 304 Not Modified

304 không phải redirect thông thường. Nó được trả khi client gửi request có điều kiện, ví dụ If-None-Match hoặc If-Modified-Since, và tài nguyên chưa thay đổi so với bản đã cache.

Response 304 không chứa body; client dùng bản cache hiện có. Với Google, 304 báo cho hệ thống xử lý tiếp rằng nội dung giống lần crawl trước. Đây là cơ chế cache hiệu quả, không phải lỗi trang.

### 307 Temporary Redirect

307 là redirect tạm thời và yêu cầu client giữ nguyên phương thức request khi truy cập URL đích. Ví dụ POST phải tiếp tục là POST.

Google xử lý 307 tương tự 302 trong việc theo redirect, nhưng ý nghĩa HTTP về phương thức vẫn khác.

### 308 Permanent Redirect

308 là redirect vĩnh viễn và giữ nguyên phương thức request. Google xử lý 308 tương tự 301 như tín hiệu chuyển vĩnh viễn.

### Bảng chọn redirect

| Mã | Tính chất | Phương thức request | Dùng khi |
|---|---|---|---|
| 301 | Vĩnh viễn | Có thể chuyển theo quy tắc của client; không bảo toàn mọi phương thức như 307/308 | URL đã chuyển lâu dài |
| 302 | Tạm thời | Có thể chuyển POST thành GET theo hành vi lịch sử của client | Chuyển tạm |
| 303 | Chuyển đến tài nguyên khác | Client truy cập đích bằng GET/HEAD | POST/Redirect/GET |
| 307 | Tạm thời | Bảo toàn phương thức | Chuyển tạm cần giữ POST/PUT |
| 308 | Vĩnh viễn | Bảo toàn phương thức | Chuyển vĩnh viễn cần giữ phương thức |
| 304 | Không thay đổi | Không phải chuyển URL | Xác nhận bản cache còn mới |

### Quy tắc vận hành redirect tốt

- Chuyển đến URL tương đương nhất về nội dung và mục đích.
- Cập nhật internal links để trỏ trực tiếp đến URL mới.
- Cập nhật canonical và sitemap theo URL chuẩn.
- Tránh redirect chain dài; ưu tiên một bước đến đích cuối.
- Không tạo redirect loop.
- Không dùng redirect hàng loạt về trang chủ để xử lý mọi URL đã xóa.
- Kiểm tra cả HTTP và HTTPS, www/non-www, dấu slash và tham số URL.

Google thường theo tối đa 10 redirect hops khi crawl nội dung web nói chung, nhưng một số công cụ kiểm tra có giới hạn khác. Không nên thiết kế redirect dựa trên giới hạn tối đa; một bước là mục tiêu vận hành tốt hơn.

## 5. Nhóm 4xx — Client Error

Nhóm 4xx cho biết server không thể hoặc không muốn đáp ứng request do vấn đề được xem là thuộc phía client, cú pháp, quyền truy cập hoặc tài nguyên đích.

### 400 Bad Request

Request không hợp lệ hoặc server không thể xử lý cú pháp/framing của request. Nguyên nhân có thể là URL hoặc header sai, dữ liệu request lỗi hay proxy chuyển tiếp không đúng.

Nếu crawler nhận 400 cho URL công khai, kiểm tra URL encoding, query string, header, WAF và routing.

### 401 Unauthorized

Tài nguyên yêu cầu thông tin xác thực hợp lệ. Server thường gửi WWW-Authenticate để nêu cơ chế xác thực.

Dùng 401 cho khu vực cần đăng nhập hoặc API cần credential. Không dùng 401 để điều tiết tốc độ crawl; Google xử lý 4xx (ngoại trừ 429) như URL không có nội dung và không xem chúng là tín hiệu giảm crawl rate.

### 403 Forbidden

Server hiểu request nhưng từ chối cấp quyền truy cập. Có thể do quyền người dùng, IP allowlist, WAF, geo restriction hoặc chính sách bảo mật.

Nếu trang công khai trả 403 cho Googlebot, kiểm tra rule WAF/CDN, bot protection, IP reputation và routing. Không mở quyền truy cập dữ liệu riêng tư chỉ để crawler đọc; cần phân biệt nội dung công khai với khu vực được bảo vệ.

### 404 Not Found

Server không tìm thấy tài nguyên tại URL được yêu cầu. Dùng 404 khi URL không tồn tại hoặc không có nội dung thay thế tương đương.

Đối với Google Search, URL trả 404 không được index; nếu trước đó đã index, URL sẽ được loại khỏi chỉ mục theo thời gian. Crawl frequency của URL có thể giảm dần.

Trang 404 tùy biến vẫn nên trả status 404 thật:

~~~http
HTTP/1.1 404 Not Found
Content-Type: text/html; charset=utf-8
~~~

Body có thể trình bày trang lỗi thân thiện, gợi ý tìm kiếm hoặc liên kết về danh mục. Nội dung thân thiện không thay đổi status code.

### 405 Method Not Allowed

Server biết phương thức request nhưng không cho phép phương thức đó trên tài nguyên. Header Allow nên liệt kê các phương thức được hỗ trợ.

Ví dụ endpoint chỉ hỗ trợ GET nhưng nhận POST. Nếu crawler dùng GET mà nhận 405, kiểm tra cấu hình route và phương thức trên CDN/proxy.

### 410 Gone

410 cho biết tài nguyên đã bị gỡ và tình trạng này được xem là có chủ đích, có khả năng lâu dài. Dùng khi doanh nghiệp xác định URL đã kết thúc vòng đời và không có trang thay thế phù hợp.

Với Google Search, 410 cũng thuộc nhóm 4xx và được xử lý tương tự 404 về việc ngừng sử dụng URL trong chỉ mục theo thời gian. Sự khác biệt chính là ý nghĩa vận hành: 410 diễn đạt rõ hơn rằng tài nguyên đã gone.

### 416 Range Not Satisfiable

Server không thể đáp ứng Range request vì dải byte yêu cầu không hợp lệ hoặc nằm ngoài biểu diễn hiện có. Mã này thường liên quan đến tải file/media theo đoạn, không phải trang HTML thông thường.

### 429 Too Many Requests

Server hoặc intermediary cho biết client gửi quá nhiều request trong một khoảng thời gian. Có thể kèm header Retry-After để hướng dẫn thời điểm thử lại.

Đây là ngoại lệ quan trọng trong nhóm 4xx. Google xem 429 như tín hiệu server đang quá tải và xử lý tương tự lỗi phía server; crawl rate có thể giảm tạm thời.

Nếu Googlebot gặp 429:

- Kiểm tra rate limit ở CDN, WAF, API gateway và origin.
- Phân biệt bot hợp lệ với traffic tự động độc hại.
- Kiểm tra Retry-After và ngưỡng giới hạn.
- Điều chỉnh quota theo tải thực tế thay vì chặn crawler diện rộng.

### Bảng 4xx thường gặp

| Mã | Ý nghĩa | Tình huống |
|---|---|---|
| 400 | Request sai | URL/query/header không hợp lệ |
| 401 | Cần xác thực | API hoặc khu vực đăng nhập |
| 403 | Bị từ chối truy cập | Quyền, WAF hoặc chính sách bảo mật |
| 404 | Không tìm thấy | URL sai hoặc trang đã không còn |
| 405 | Phương thức không được phép | POST vào endpoint chỉ hỗ trợ GET |
| 410 | Đã gỡ có chủ đích | Nội dung hết vòng đời, không có thay thế |
| 416 | Range không hợp lệ | Yêu cầu một phần file không tồn tại |
| 429 | Quá nhiều request | Rate limit hoặc máy chủ đang quá tải |

## 6. Nhóm 5xx — Server Error

Nhóm 5xx cho biết server không thể hoàn thành một request có vẻ hợp lệ. Nguyên nhân thường nằm ở ứng dụng, máy chủ gốc, cơ sở dữ liệu, proxy, CDN hoặc một dịch vụ phụ thuộc.

### 500 Internal Server Error

500 là lỗi máy chủ chung khi ứng dụng gặp tình trạng không xử lý được request. Nguyên nhân thường gặp:

- Exception không được xử lý.
- Cấu hình sai sau deployment.
- Lỗi kết nối database.
- Thiếu tài nguyên hoặc memory.
- Lỗi plugin, module hoặc template.

Nếu 500 xảy ra trên nhiều URL quan trọng, crawler có thể giảm tốc độ truy cập. URL tiếp tục trả lỗi server trong thời gian dài có thể bị loại khỏi index.

### 501 Not Implemented

501 cho biết server không hỗ trợ chức năng hoặc phương thức cần thiết để đáp ứng request. Ví dụ, một endpoint nhận phương thức mà server không triển khai.

### 502 Bad Gateway

502 cho biết gateway hoặc reverse proxy nhận response không hợp lệ từ upstream server. Ví dụ Nginx, load balancer hoặc CDN không nhận được phản hồi hợp lệ từ origin.

Điều tra cả lớp proxy và origin; không mặc định lỗi nằm ở ứng dụng.

### 503 Service Unavailable

503 cho biết server tạm thời không thể xử lý request, thường do quá tải hoặc bảo trì. Có thể gửi Retry-After để gợi ý thời điểm thử lại.

Dùng 503 cho bảo trì ngắn hạn hoặc sự cố tạm thời:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 3600
Content-Type: text/html; charset=utf-8
~~~

Không trả 200 cho trang “Website đang bảo trì” nếu nội dung chính không thể phục vụ. Cũng không duy trì 503 trong thời gian dài; Google có thể giảm crawl và cuối cùng bỏ URL nếu lỗi kéo dài.

### 504 Gateway Timeout

504 cho biết gateway hoặc proxy không nhận được response kịp thời từ upstream. Nguyên nhân có thể là truy vấn database chậm, dịch vụ phụ thuộc treo, timeout cấu hình quá thấp hoặc origin quá tải.

### Các mã khác

| Mã | Ý nghĩa | Ví dụ |
|---|---|---|
| 505 | HTTP Version Not Supported | Server không hỗ trợ phiên bản HTTP trong request |
| 507 | Insufficient Storage | Không đủ dung lượng để hoàn thành thao tác; thường gặp trong WebDAV |
| 508 | Loop Detected | Phát hiện vòng lặp trong xử lý tài nguyên, thường liên quan WebDAV |

Các mã 5xx mở rộng có thể được sử dụng bởi hạ tầng hoặc ứng dụng. Khi gặp mã không quen thuộc, hãy xem chữ số đầu để xác định nhóm và kiểm tra tài liệu của nhà cung cấp tạo ra mã đó.

### Tác động chung của 5xx đối với Google

- Googlebot có thể giảm crawl rate tạm thời.
- URL đã index có thể vẫn được giữ trong chỉ mục một thời gian.
- Nếu lỗi kéo dài, URL có thể bị loại khỏi index.
- Khi máy chủ hoạt động lại và trả 2xx, Google có thể tăng crawl rate dần dần.

Không nên xem một lỗi 5xx đơn lẻ là bằng chứng URL đã mất index. Theo dõi tần suất, thời lượng, số URL bị ảnh hưởng và dữ liệu Search Console.

## 7. Google xử lý các nhóm status như thế nào?

Ngữ nghĩa HTTP là chuẩn chung cho client và server. Google Search có cách xử lý cụ thể phục vụ crawl và index; cần tách hai lớp này khi diễn giải.

| Nhóm/mã | Cách Google Search thường xử lý | Ý nghĩa vận hành |
|---|---|---|
| 1xx | Là response trung gian, chờ response cuối | Kiểm tra mã cuối cùng |
| 2xx | Xem nội dung để xử lý, có thể đưa vào pipeline index | 200 không bảo đảm index; 204 không có nội dung để xử lý |
| 301 | Theo redirect; tín hiệu mạnh cho URL đích | Dùng khi chuyển vĩnh viễn |
| 302/303/307 | Theo redirect; 302/307 là tín hiệu yếu hơn 301 | Dùng đúng ý định tạm thời và semantics |
| 304 | Xác nhận nội dung không đổi so với lần crawl trước | Cơ chế cache, không phải lỗi redirect |
| 4xx trừ 429 | Nội dung bị bỏ qua; URL mới không được index và URL cũ bị loại dần | Sửa lỗi nếu URL phải tồn tại; dùng 404/410 có chủ đích khi URL đã mất |
| 429 | Xem như lỗi server/quá tải; có thể giảm crawl rate | Kiểm tra rate limit và Retry-After |
| 5xx | Tạm giảm crawl; URL đã index được giữ trước khi có thể bị loại nếu lỗi kéo dài | Khôi phục máy chủ và theo dõi hồi phục |

### Một số chi tiết quan trọng

- Google thường theo tối đa 10 redirect hops cho crawl nội dung web nói chung; một số công cụ có giới hạn riêng.
- Google xem 301/308 là tín hiệu chuyển vĩnh viễn mạnh hơn 302/307.
- Google xem 4xx ngoại trừ 429 là nội dung không tồn tại; các mã này không làm giảm crawl rate theo cách 5xx/429 làm.
- 429 và 5xx có thể khiến Google tạm giảm crawl rate.
- Khi server trở lại 2xx, crawl rate có thể tăng dần.

Các quy tắc này mô tả cách Google xử lý HTTP status trong crawl. Chúng không thay thế việc kiểm tra nội dung, canonical, robots và chất lượng trang.

## 8. Phân biệt 404 thật và soft 404

### 404 thật

URL không có tài nguyên tương ứng và server trả 404. Body có thể chứa thông báo thân thiện, tìm kiếm nội bộ và liên kết gợi ý. Đây là cách phù hợp cho URL không tồn tại.

### Soft 404

Soft 404 xảy ra khi trang có vẻ như không tồn tại hoặc không có nội dung hữu ích nhưng server trả mã 2xx, thường là 200. Ví dụ:

- Trang sản phẩm đã xóa nhưng vẫn trả 200 với thông báo “Không tìm thấy sản phẩm”.
- URL sai trả về trang chủ với status 200.
- Trang tìm kiếm không có kết quả trả 200 với nội dung rỗng.
- Ứng dụng SPA hiển thị lỗi trong DOM nhưng server vẫn trả 200.

Google có thể nhận diện nội dung lỗi hoặc trang trống trong response 2xx và báo soft 404 trong Search Console.

### Cách chọn status

| Tình huống | Cách xử lý thường phù hợp |
|---|---|
| URL sai hoặc chưa từng tồn tại | 404 |
| Nội dung bị xóa vĩnh viễn, không có thay thế | 404 hoặc 410 |
| Nội dung chuyển sang URL tương đương | 301 |
| Nội dung tạm chuyển | 302 hoặc 307 tùy phương thức |
| Trang tồn tại nhưng tạm bảo trì | 503 |
| Trang tồn tại và có nội dung | 200 |
| Trang có nội dung rỗng do lỗi ứng dụng | Khắc phục lỗi; không trả 200 giả |

### Không redirect mọi trang lỗi về trang chủ

Nếu URL sản phẩm đã bị xóa và không có sản phẩm tương đương, redirect về trang chủ không tạo trải nghiệm thay thế phù hợp. Google có thể xem redirect không liên quan là soft 404. Hãy giữ 404/410 hoặc chuyển đến một trang thay thế thực sự tương đương.

## 9. Redirect, canonical và URL chuẩn

Redirect và canonical đều liên quan đến việc chọn URL chuẩn nhưng chúng không thay thế nhau.

- Redirect làm cho client được yêu cầu truy cập URL khác.
- Canonical là tín hiệu trong HTML hoặc HTTP header để chỉ ra URL đại diện cho các trang trùng lặp/tương tự.
- Sitemap nên ưu tiên URL chuẩn.
- Internal links nên trỏ trực tiếp đến URL chuẩn.

### Ví dụ chuyển URL

URL cũ:

~~~text
https://example.com/category/ro-filter
~~~

URL mới:

~~~text
https://example.com/may-loc-nuoc/ro/
~~~

Nếu URL mới thay thế vĩnh viễn và nội dung tương đương:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://example.com/may-loc-nuoc/ro/
~~~

Sau đó:

1. Cập nhật menu, breadcrumb và nội dung liên kết sang URL mới.
2. Cập nhật canonical tự tham chiếu của trang mới.
3. Cập nhật sitemap để chứa URL mới.
4. Giữ redirect từ URL cũ trong thời gian đủ dài để người dùng và crawler cập nhật.
5. Theo dõi redirect, crawl, index và traffic.

### Không dùng canonical thay cho redirect khi URL cũ đã bỏ

Nếu URL cũ không còn phục vụ nội dung và cần chuyển người dùng sang URL mới, redirect là cách xử lý trực tiếp. Canonical không chuyển người dùng và không bảo đảm URL cũ ngừng hoạt động.

## 10. HTTP và các lớp hạ tầng

Một response có thể được tạo hoặc thay đổi ở nhiều lớp. Khi crawler thấy lỗi, cần biết lớp nào đã phát sinh status.

### Các thành phần thường gặp

~~~text
Crawler / Browser
       |
       v
DNS và kết nối mạng
       |
       v
CDN / WAF
       |
       v
Load Balancer
       |
       v
Reverse Proxy
       |
       v
Application Server
       |
       v
Database / Cache / API phụ thuộc
~~~

Ví dụ:

- CDN có thể trả 403 do rule bảo mật.
- WAF có thể trả 429 khi vượt rate limit.
- Load balancer có thể trả 502 khi upstream không khỏe.
- Reverse proxy có thể trả 504 khi origin phản hồi quá chậm.
- Ứng dụng có thể trả 500 khi exception xảy ra.
- Database timeout có thể khiến ứng dụng trả 503 hoặc 500.

### Vì sao phải truy vết theo lớp?

Nếu chỉ kiểm tra ứng dụng trên localhost, có thể bỏ sót lỗi ở CDN hoặc WAF. Nếu chỉ xem trang trong trình duyệt của nhân viên, cookie hoặc IP allowlist có thể khiến request thành công trong khi crawler công khai nhận 403.

Hãy ghi nhận:

- URL và phương thức request.
- Thời điểm và vùng địa lý.
- Status code và response headers.
- Request ID/correlation ID.
- CDN cache status, WAF rule ID hoặc upstream status nếu có.
- Log ứng dụng và database.

### Phân biệt origin status và edge status

Origin có thể trả 200 nhưng CDN trả 403 hoặc 502. Ngược lại, origin trả 500 nhưng cache có thể tiếp tục phục vụ một bản 200 đã lưu nếu chính sách cho phép. Khi phân tích, cần biết status mà client thực sự nhận và status từ từng lớp.

## 11. Header hỗ trợ chẩn đoán và vận hành

### Location

Header Location chỉ URL đích trong response redirect. Kiểm tra giá trị này khi xác minh 301, 302, 303, 307 hoặc 308.

### Retry-After

Retry-After có thể chỉ thời gian chờ bằng số giây hoặc một HTTP-date. Header thường hữu ích với 429 và 503 để client biết khi nào nên thử lại.

### Cache-Control

Cache-Control định nghĩa cách response được cache, ví dụ:

~~~http
Cache-Control: public, max-age=300
~~~

Cache có thể giảm tải origin, nhưng cấu hình sai có thể giữ trang lỗi hoặc nội dung cũ. Khi debug, kiểm tra cả cache hit/miss và chính sách stale/error caching.

### ETag và Last-Modified

ETag và Last-Modified là validator cho conditional request. Client có thể gửi If-None-Match hoặc If-Modified-Since; nếu nội dung chưa đổi, server trả 304.

### Content-Type

Content-Type mô tả loại nội dung response. Trang HTML thường trả text/html; API trả application/json; PDF trả application/pdf. Nếu status là 200 nhưng Content-Type sai, trình duyệt hoặc crawler có thể xử lý nội dung không như mong đợi.

### Server, Via và các header chẩn đoán

Một số hạ tầng cung cấp Server, Via, X-Cache, trace ID hoặc header riêng. Chúng có thể giúp xác định response đi qua proxy/CDN nào. Không dựa vào một header đơn lẻ để xác thực danh tính crawler hoặc kết luận nguyên nhân.

## 12. Kiểm tra status code bằng công cụ

### Dùng trình duyệt

Trong Chrome DevTools:

1. Mở tab Network.
2. Tải lại URL.
3. Chọn request loại Document.
4. Xem Status, Headers, Response và Timing.
5. Kiểm tra các request JS, CSS, API và tài nguyên liên quan.
6. Xem redirect chain nếu có.

Kiểm tra ở chế độ đăng xuất hoặc cửa sổ riêng tư để phát hiện lỗi phụ thuộc cookie.

### Dùng curl xem header

~~~bash
curl -I https://example.com/
~~~

-I gửi HEAD request. HEAD không trả body; nó giúp kiểm tra header nhanh nhưng không phải mọi ứng dụng đều xử lý HEAD giống GET. Nếu status hoặc header khác thường, kiểm tra bằng GET.

### Dùng GET và in response headers

~~~bash
curl -sS -D - -o /dev/null https://example.com/
~~~

Lệnh này gửi GET, in response headers và bỏ body khỏi output.

### Theo redirect chain

~~~bash
curl -sS -L -D - -o /dev/null https://example.com/old-url
~~~

-L yêu cầu curl theo redirect. Các header của từng bước giúp xác định chain, nhưng cần chú ý giới hạn redirect và hành vi client. Ghi lại URL cuối cùng và status cuối.

### So sánh GET với HEAD

Nếu HEAD trả 405 nhưng GET trả 200, có thể server không hỗ trợ HEAD. Googlebot thường sử dụng GET để crawl nội dung. Không kết luận trang lỗi chỉ từ HEAD; hãy kiểm tra GET và phương thức crawler thực tế dùng.

### Kiểm tra bằng crawler SEO

Crawler có thể xuất:

- Status code của từng URL.
- Redirect source và destination.
- Redirect chain.
- Content type.
- Inlinks đến URL lỗi.
- URL cuối và canonical.
- Response time.

Đối chiếu kết quả crawl với log máy chủ để phân biệt lỗi thật, lỗi tạm thời và khác biệt do user-agent hoặc vùng mạng.

## 13. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| Nhiều URL công khai trả 403 | WAF, IP rule, bot protection, geo rule | Kiểm tra WAF logs, user-agent và IP đã xác minh |
| URL quan trọng trả 429 | Rate limit quá chặt hoặc origin quá tải | Kiểm tra Retry-After, request rate và rule theo đường dẫn |
| Nhiều URL trả 5xx cùng lúc | Deployment, database, CDN, origin hoặc dịch vụ phụ thuộc | So sánh thời điểm, request ID, upstream logs và error rate |
| 502/504 chỉ xuất hiện qua CDN | Upstream health hoặc timeout giữa proxy và origin | So sánh edge/origin status và latency |
| URL xóa vẫn có trong index | Google chưa xử lý lại, URL còn nguồn khám phá hoặc response chưa trả 404/410 | Kiểm tra GET, sitemap, internal links và URL Inspection |
| Trang lỗi được index | Trang lỗi trả 200 hoặc nội dung trông như trang hợp lệ | Kiểm tra soft 404 và status thực |
| Redirect không được hợp nhất như dự kiến | Redirect sai loại, chain, loop hoặc đích không liên quan | Kiểm tra Location, canonical, internal links và đích cuối |
| Crawler nhận 200 nhưng nội dung rỗng | App lỗi, API không tải, cache lỗi hoặc soft 404 | Kiểm tra response body, render và API |

### Phân biệt lỗi diện rộng với lỗi theo template

Nếu mọi URL trên website cùng trả 5xx, ưu tiên điều tra hạ tầng chung như CDN, load balancer, origin hoặc database. Nếu chỉ một nhóm trang sản phẩm lỗi, kiểm tra route, template, dữ liệu và truy vấn liên quan đến nhóm đó.

## 14. Theo dõi status code và thiết lập cảnh báo

### Các chỉ số nên theo dõi

- Tổng request theo status code.
- Tỷ lệ 2xx, 3xx, 4xx, 429 và 5xx.
- Số URL duy nhất bị ảnh hưởng.
- Tỷ lệ 5xx theo host, thư mục và template.
- Tỷ lệ 404/410 của URL quan trọng.
- Số redirect hops trung bình và số chain dài.
- Tỷ lệ request bị WAF chặn.
- Response time p50, p95 và p99.
- Cache hit ratio và upstream error rate.
- Số URL quan trọng bị ảnh hưởng trong crawl và Search Console.

### Không chỉ nhìn tỷ lệ tổng

Một website có hàng triệu request tài nguyên tĩnh có thể có tỷ lệ lỗi tổng thấp dù toàn bộ trang sản phẩm quan trọng đang trả 500. Phân đoạn theo:

- HTML Document so với JS/CSS/image/API.
- Page type và template.
- Thư mục URL.
- Host/subdomain.
- CDN region hoặc origin pool.
- User-agent đã xác minh.
- URL quan trọng về traffic/chuyển đổi.

### Thiết lập cảnh báo

Ví dụ ngưỡng vận hành nội bộ, không phải ngưỡng của Google:

- Cảnh báo ngay nếu homepage hoặc trang công khai quan trọng trả 5xx.
- Cảnh báo nếu 5xx của HTML tăng vượt ngưỡng baseline trong vài phút.
- Cảnh báo nếu một template có nhiều URL quan trọng chuyển sang 404.
- Cảnh báo nếu 403/429 tăng mạnh sau thay đổi WAF.
- Cảnh báo nếu redirect loop hoặc chain xuất hiện sau migration.

Chọn ngưỡng theo traffic, quy mô và mức độ quan trọng của website. Dùng baseline theo giờ/ngày để tránh cảnh báo giả do đợt tải bình thường.

## 15. Quy trình xử lý sự cố HTTP

Khi phát hiện status bất thường, có thể theo quy trình:

1. **Xác định phạm vi:** URL đơn lẻ, template, thư mục, host hay toàn website?
2. **Xác minh từ bên ngoài:** gửi GET công khai, kiểm tra status cuối và response body.
3. **Xác định lớp phát sinh:** CDN/WAF, load balancer, proxy, ứng dụng hay database.
4. **Đối chiếu thời gian:** deployment, thay đổi cấu hình, traffic spike hoặc sự cố phụ thuộc.
5. **Đánh giá tác động SEO:** số URL đã index, URL quan trọng, thời lượng lỗi và crawl activity.
6. **Khắc phục nguyên nhân:** sửa route, rule WAF, ứng dụng, database, cache hoặc redirect.
7. **Kiểm tra lại:** xác nhận status, body, headers và URL đích sau sửa.
8. **Theo dõi hồi phục:** crawl lại, log bot và Search Console.
9. **Ghi nhận:** nguyên nhân gốc, phạm vi, thời gian, biện pháp và hành động phòng ngừa.

### Ví dụ: 503 trong thời gian bảo trì

Nếu website cần bảo trì ngắn:

- Trả 503 cho các URL bị ảnh hưởng.
- Có thể gửi Retry-After với thời điểm dự kiến.
- Giữ response body đơn giản và giải thích thời gian bảo trì.
- Không trả 200 cho nội dung “đang bảo trì”.
- Khôi phục 200 ngay khi nội dung hoạt động.
- Kiểm tra Googlebot và các URL quan trọng sau khi khôi phục.

Không duy trì 503 lâu hơn thời gian cần thiết; sự cố kéo dài có thể ảnh hưởng crawl và index.

## 16. Ví dụ thực hành: xử lý URL trong website thương mại điện tử

Một website bán máy lọc nước có các URL sau:

| URL | Tình trạng thực tế | Status phù hợp |
|---|---|---|
| /may-loc-nuoc/ | Danh mục đang hoạt động | 200 |
| /san-pham/model-a/ | Sản phẩm đang bán | 200 |
| /san-pham/model-old/ | URL cũ chuyển sang model thay thế tương đương | 301 đến URL mới |
| /san-pham/model-x/ | Sản phẩm đã xóa, không có thay thế | 404 hoặc 410 |
| /tai-khoan/ | Khu vực cần đăng nhập | 401 hoặc luồng xác thực phù hợp |
| /api/search/ | API bị giới hạn tốc độ | 429 khi vượt rate limit |
| /bao-tri/ | Website đang bảo trì ngắn hạn | 503 |

### Tình huống 1: URL sản phẩm cũ trả 200 với thông báo lỗi

Crawler thấy:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
~~~

Body hiển thị “Sản phẩm không còn tồn tại”. Đây có thể là soft 404. Nếu URL không có nội dung thay thế, hãy trả 404/410 thật.

### Tình huống 2: URL cũ chuyển qua ba bước

~~~text
/model-old
  -> /product/model-old
  -> /products/model-a
  -> /san-pham/model-a/
~~~

Rút gọn redirect để URL cũ đi thẳng đến URL chuẩn cuối cùng. Cập nhật mọi internal links để trỏ trực tiếp đến URL chuẩn.

### Tình huống 3: WAF chặn Googlebot

Nhân viên mở website thành công, nhưng log CDN cho thấy request từ crawler nhận 403. Kiểm tra rule bot protection và xác minh request có thực sự đến từ Googlebot. Điều chỉnh rule cho nội dung công khai sau khi xác minh; không tắt toàn bộ bảo vệ cho mọi nguồn truy cập.

### Tình huống 4: Origin quá tải

Sau chiến dịch quảng cáo, nhiều request sản phẩm trả 502/504. Cần kiểm tra database pool, cache, upstream timeout, tải CPU/RAM và request concurrency. Khi máy chủ hồi phục, xác nhận URL quan trọng trả 200 và theo dõi crawl rate tăng trở lại.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Cho rằng mọi 2xx đều có nội dung | 204 có thể không có body; 202 chưa hoàn tất | Đọc status cụ thể và response body |
| Cho rằng 200 đồng nghĩa được index | Bỏ qua soft 404, canonical và chất lượng | Kiểm tra nội dung và Search Console |
| Dùng 302 cho thay đổi vĩnh viễn | Tín hiệu URL thay thế yếu hơn | Dùng 301/308 khi chuyển vĩnh viễn |
| Dùng 301 cho bảo trì ngắn hạn | Có thể làm URL đích bị hiểu là thay thế lâu dài | Dùng 503 cho gián đoạn tạm thời |
| Redirect mọi URL lỗi về trang chủ | Đích không tương đương, có thể thành soft 404 | Giữ 404/410 hoặc chuyển đến nội dung tương đương |
| Để redirect chain dài | Tăng độ trễ và nguy cơ lỗi | Cập nhật link và redirect trực tiếp đến đích cuối |
| Trả 200 cho trang không tồn tại | Tạo soft 404 | Trả 404/410 |
| Dùng 401/403 để giảm crawl | Google xử lý chúng như lỗi 4xx, không phải tín hiệu giảm crawl rate | Dùng biện pháp kiểm soát tải phù hợp; với crawler hợp lệ, kiểm tra rate và hạ tầng |
| Bỏ qua 429 | Google có thể xem như tín hiệu server quá tải | Điều chỉnh rate limit và Retry-After |
| Duy trì 503 quá lâu | Crawl giảm và URL có thể bị loại nếu lỗi kéo dài | Giới hạn thời gian bảo trì và khôi phục sớm |
| Chỉ kiểm tra origin | Bỏ sót lỗi CDN/WAF/proxy | Kiểm tra status từ client và từng lớp hạ tầng |
| Chỉ dùng HEAD để kiểm tra | HEAD có thể được xử lý khác GET | Xác minh bằng GET khi có nghi vấn |

## 18. Bài tập tự kiểm tra

Một website thương mại điện tử ghi nhận các kết quả sau sau khi triển khai phiên bản mới:

- Trang chủ trả 200.
- 120 URL sản phẩm trả 404 dù sản phẩm vẫn đang bán.
- 35 URL cũ trả 302 đến trang chủ.
- Trang bảo trì trả 200 với nội dung “Hệ thống đang nâng cấp”.
- API tìm kiếm trả 429 khi crawler gửi nhiều request.
- Một số URL quan trọng trả 502 trong khoảng thời gian tải cao.

Hãy tự trả lời:

1. Vấn đề nào cần ưu tiên xử lý ngay và vì sao?
2. Vì sao 120 URL sản phẩm trả 404 có thể ảnh hưởng đến crawl/index?
3. Có nên đổi 35 redirect 302 thành 301 không? Cần xác minh điều gì trước?
4. Trang bảo trì nên trả mã nào?
5. 429 khác các lỗi 4xx thông thường như thế nào trong cách Google xử lý?
6. Cần kiểm tra những lớp hạ tầng nào để tìm nguyên nhân 502?

**Gợi ý đối chiếu:** 120 URL sản phẩm còn tồn tại nhưng trả 404 là lỗi nghiêm trọng cần ưu tiên khôi phục route hoặc dữ liệu; Google có thể xem URL không có nội dung và loại URL khỏi index theo thời gian. Với 35 redirect, cần xác minh việc chuyển là vĩnh viễn hay tạm thời và đích có tương đương hay không trước khi chọn 301. Bảo trì tạm thời nên trả 503, có thể kèm Retry-After. Google xử lý 429 như tín hiệu server quá tải và có thể giảm crawl rate, khác với 4xx thông thường. Với 502, kiểm tra CDN, load balancer, reverse proxy, upstream/origin, ứng dụng và database, đối chiếu request ID và thời điểm tải cao.

## 19. Ghi nhớ

- Chữ số đầu của status code xác định nhóm 1xx, 2xx, 3xx, 4xx hoặc 5xx.
- 1xx là phản hồi thông tin trung gian; cần xem response cuối.
- 2xx cho biết request thành công nhưng 200 không bảo đảm URL được index.
- 204 không có body; 206 dành cho nội dung tải theo đoạn.
- 301/308 là redirect vĩnh viễn; 302/307 là tạm thời; 304 xác nhận nội dung không đổi.
- 404 và 410 thể hiện tài nguyên không còn; trang lỗi tùy biến vẫn phải trả status phù hợp.
- 429 là ngoại lệ trong nhóm 4xx và được Google xem như lỗi quá tải phía server.
- 5xx có thể làm Google giảm crawl rate; lỗi kéo dài có thể khiến URL bị loại khỏi index.
- Phân biệt lỗi ở CDN, WAF, proxy, origin, ứng dụng và database.
- Kiểm tra GET, response headers, body, redirect chain, logs và Search Console.
- Theo dõi theo URL quan trọng, template và loại tài nguyên, không chỉ nhìn tỷ lệ toàn site.

## Tài liệu tham khảo

Các tài liệu dưới đây là chuẩn HTTP và hướng dẫn chính thức của Google. Cách xử lý của crawler có thể thay đổi; kiểm tra tài liệu hiện hành khi vận hành:

1. [IETF RFC 9110: HTTP Semantics — Section 15, Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15) — định nghĩa chuẩn của các nhóm và mã trạng thái HTTP.
2. [Google Crawling Infrastructure: How HTTP Status Codes Affect Google's Crawlers](https://developers.google.com/crawling/docs/troubleshooting/http-status-codes) — cách Google xử lý 2xx, redirect, 4xx, 429 và 5xx khi crawl.
3. [Google Search Central: Redirects and Google Search](https://developers.google.com/search/docs/crawling-indexing/301-redirects) — cách Google xử lý redirect và các thực hành chuyển URL.
4. [Google Search Central: Soft 404 Errors](https://support.google.com/webmasters/answer/181708) — nhận diện và khắc phục soft 404.
5. [Google Search Central: Learn How to Limit Crawl Rate](https://developers.google.com/search/docs/crawling-indexing/large-site-managing-crawl-budget) — quản lý tải crawl và các vấn đề máy chủ.
6. [IANA: HTTP Status Code Registry](https://www.iana.org/assignments/http-status-codes/http-status-codes.xhtml) — danh mục mã HTTP đã đăng ký.
