# Kiểm tra WAF, cơ chế chống bot và giới hạn truy cập ngoài ý muốn

Web Application Firewall (WAF), hệ thống quản lý bot và giới hạn tốc độ truy cập giúp bảo vệ website trước scraping độc hại, đăng nhập tự động, dò lỗ hổng, spam và lưu lượng bất thường. Tuy nhiên, các lớp bảo vệ này đôi khi nhận diện nhầm crawler tìm kiếm hợp lệ hoặc chặn tài nguyên mà crawler cần để đọc trang. Khi đó, website vẫn hoạt động bình thường với một số người dùng nhưng Googlebot hoặc Bingbot có thể nhận `403`, `429`, CAPTCHA, JavaScript challenge, redirect hoặc nội dung rỗng.

Kiểm tra WAF và cơ chế chống bot trong SEO là quá trình xác định crawler nào thực sự bị ảnh hưởng, lớp bảo vệ nào tạo ra phản hồi, quy tắc nào kích hoạt và phạm vi URL bị chặn. Mục tiêu là cho phép crawler tìm kiếm hợp lệ truy cập các nội dung công khai cần thiết, đồng thời giữ nguyên các biện pháp bảo vệ đối với bot giả mạo và lưu lượng có hại.

Không nên tin một request chỉ vì nó tự khai báo `Googlebot` trong `User-Agent`. Chuỗi này có thể bị giả mạo. Cần xác minh nguồn request bằng phương pháp phù hợp, đối chiếu log ở CDN/WAF và máy chủ gốc, sau đó điều chỉnh quy tắc theo phạm vi nhỏ nhất cần thiết. Việc tắt WAF hoặc cho phép mọi request thường tạo rủi ro bảo mật và không phải cách xử lý có kiểm soát.

## 1. Vai trò của WAF và các lớp kiểm soát truy cập

Một request từ crawler đi qua nhiều lớp trước khi nhận nội dung. Nếu chỉ kiểm tra ứng dụng hoặc chỉ nhìn mã HTTP cuối cùng, có thể bỏ sót lớp đã chặn request.

### 1.1. WAF là gì?

WAF phân tích request HTTP/HTTPS và áp dụng các quy tắc để phát hiện hoặc ngăn lưu lượng có dấu hiệu nguy hiểm. WAF có thể hoạt động tại CDN, reverse proxy, load balancer hoặc thiết bị bảo mật trước máy chủ ứng dụng.

WAF thường kiểm tra:

- Địa chỉ IP, dải mạng, ASN và vị trí địa lý.
- `User-Agent`, header, cookie và đặc điểm request.
- Tần suất request, số kết nối và mẫu truy cập.
- URL, query string, phương thức HTTP và kích thước payload.
- Dấu hiệu SQL injection, cross-site scripting (XSS), path traversal hoặc request bất thường.
- Bot score, browser fingerprint hoặc hành vi được hệ thống chống bot đánh giá.
- Trạng thái phiên, token và kết quả challenge trước đó.

Một quy tắc WAF có thể chặn, ghi log, giới hạn tốc độ, yêu cầu CAPTCHA hoặc chuyển request sang một bước xác minh bổ sung. Cấu hình cụ thể phụ thuộc nhà cung cấp.

### 1.2. Phân biệt các lớp kiểm soát

| Cơ chế | Mục đích | Ví dụ tác động đến crawler |
| --- | --- | --- |
| WAF | Phát hiện và chặn request có dấu hiệu tấn công | Trả 403, challenge hoặc chặn theo rule ID. |
| Bot management | Phân loại bot hợp lệ, bot tự động và bot độc hại | Có thể gắn bot score, yêu cầu challenge hoặc chặn crawler chưa được xác minh. |
| Rate limiting | Giới hạn số request theo IP, token, URL hoặc khoảng thời gian | Trả 429 khi vượt ngưỡng. |
| Authentication/authorization | Kiểm soát ai được xem tài nguyên | Trả 401/403 cho nội dung cần đăng nhập hoặc thiếu quyền. |
| Firewall/network ACL | Cho phép hoặc chặn kết nối theo mạng, cổng và nguồn | Request không tới được WAF hoặc máy chủ ứng dụng. |
| CDN/cache rules | Phục vụ nội dung gần người dùng và áp dụng quy tắc edge | Có thể trả challenge, cache lỗi hoặc phiên bản cũ. |
| robots.txt | Hướng dẫn crawler hợp tác về đường dẫn được phép crawl | Không chặn bot ở lớp mạng và không phải cơ chế bảo mật. |

Các cơ chế này có thể cùng tồn tại. Một request nhận 403 có thể bị WAF chặn, bị ứng dụng từ chối quyền hoặc bị firewall chặn trước khi tới ứng dụng. Cần xác định nguồn phản hồi trước khi sửa.

### 1.3. Đường đi của request

```mermaid
flowchart TD
    A[Crawler gửi request] --> B[DNS và kết nối TLS]
    B --> C[CDN / Edge]
    C --> D[Bot management]
    D --> E[WAF và rate limiting]
    E --> F[Load balancer / reverse proxy]
    F --> G[Firewall / network ACL]
    G --> H[Web server và ứng dụng]
    H --> I[HTML, header và tài nguyên]
    C --> X[Phản hồi tại edge: block/challenge/cache]
    D --> X
    E --> X
```

Nếu request bị chặn tại edge, ứng dụng có thể không ghi nhận request đó trong log. Vì vậy, log CDN/WAF thường là nguồn đầu tiên cần kiểm tra khi Search Console hoặc log ứng dụng cho thấy crawler không thể truy cập.

## 2. Hiểu các loại bot và crawler

Không phải mọi bot đều có mục đích giống nhau. Chính sách bảo vệ cần phân biệt crawler tìm kiếm hợp lệ, công cụ giám sát do doanh nghiệp vận hành, bot của bên thứ ba và bot gây hại.

### 2.1. Crawler tìm kiếm

Crawler tìm kiếm thu thập các trang công khai để xây dựng chỉ mục hoặc phục vụ tính năng tìm kiếm. Ví dụ:

- Googlebot cho hoạt động crawl của Google Search.
- Bingbot cho hoạt động crawl của Bing.
- Crawler của các công cụ tìm kiếm khác mà doanh nghiệp muốn phục vụ.

Crawler có thể dùng nhiều user-agent hoặc loại thiết bị. Googlebot Smartphone là crawler phổ biến cho việc lập chỉ mục mobile-first. Chính sách WAF cần áp dụng theo crawler và mục tiêu được xác minh, không dựa trên giả định mọi request bot đều giống nhau.

### 2.2. Bot do doanh nghiệp hoặc đối tác sử dụng

Các công cụ kiểm tra uptime, kiểm tra SEO, giám sát bảo mật, đối tác dữ liệu hoặc hệ thống preview có thể truy cập website tự động. Chúng không mặc nhiên là crawler tìm kiếm và không nhất thiết cần quyền truy cập giống Googlebot.

Hãy quản lý riêng theo chủ sở hữu, mục đích, IP/range được xác nhận, lịch chạy và phạm vi URL. Chỉ cấp quyền cần thiết cho từng tích hợp.

### 2.3. Bot giả mạo và bot độc hại

Một request có thể tự khai báo `Googlebot`, `Bingbot` hoặc tên crawler khác trong header nhưng thực tế đến từ máy chủ không liên quan. Bot độc hại có thể sao chép user-agent, thay đổi IP hoặc phân tán request qua nhiều nguồn.

Các dấu hiệu đáng điều tra:

- User-agent tự nhận là crawler nhưng IP không thuộc nguồn đã xác minh.
- Request có hành vi bất thường, dò đường dẫn nhạy cảm hoặc gửi payload độc hại.
- Tần suất truy cập cao, tập trung vào endpoint tốn tài nguyên.
- Không tuân theo các mẫu truy cập bình thường của crawler tìm kiếm.
- Thường xuyên đổi IP hoặc tạo nhiều phiên không có mục đích rõ ràng.

Không nên tự động cho phép mọi request có user-agent giống bot tìm kiếm. Điều này tạo đường vòng đơn giản cho bot giả mạo vượt qua lớp bảo vệ.

## 3. Xác minh crawler hợp lệ

Xác minh danh tính là bước quan trọng trước khi tạo ngoại lệ WAF. `User-Agent` chỉ là thông tin do request gửi lên và có thể bị giả mạo.

### 3.1. Không dùng User-Agent làm bằng chứng duy nhất

Ví dụ header:

```http
User-Agent: Googlebot
```

Header trên không chứng minh request đến từ Google. Bất kỳ client nào cũng có thể gửi chuỗi tương tự. Nếu WAF cho phép chỉ dựa vào chuỗi này, bot giả mạo có thể vượt qua chính sách chống bot.

### 3.2. Xác minh bằng IP và DNS

Với crawler có hướng dẫn xác minh chính thức, có thể dùng một trong các cách phù hợp:

1. Đối chiếu IP nguồn với dải IP crawler được nhà cung cấp công bố và duy trì cập nhật.
2. Thực hiện reverse DNS để tìm hostname của IP nguồn.
3. Kiểm tra hostname có kết thúc bằng miền hợp lệ của nhà cung cấp theo ranh giới tên miền chính xác.
4. Thực hiện forward DNS trên hostname đó và xác nhận kết quả có chứa lại IP nguồn ban đầu.

Quy trình reverse DNS rồi forward DNS được gọi là forward-confirmed reverse DNS. Phải xác minh theo tài liệu chính thức của từng nhà cung cấp và loại crawler. Không suy diễn một quy tắc của Google cho Bing hoặc crawler khác.

Ví dụ logic kiểm tra ở mức khái niệm:

```text
ip = request.source_ip
hostname = reverse_dns(ip)

if hostname thuộc miền crawler hợp lệ theo tài liệu chính thức:
    resolved_ips = forward_dns(hostname)
    verified = ip nằm trong resolved_ips
else:
    verified = false
```

Đây là mô tả quy trình, không phải cấu hình WAF có thể dùng nguyên xi. Cần xử lý DNS timeout, nhiều bản ghi, cache, IPv4/IPv6 và cập nhật dải IP theo cách an toàn.

### 3.3. Dùng dải IP được công bố

Một số nhà cung cấp công bố dải IP cho crawler hoặc cung cấp danh sách JSON có thể tự động đồng bộ. Khi dùng phương pháp này:

- Lấy dữ liệu từ nguồn chính thức.
- Xác minh định dạng và tính toàn vẹn trước khi cập nhật.
- Tự động đồng bộ theo lịch có giám sát.
- Lưu phiên bản, thời điểm cập nhật và kết quả đồng bộ.
- Có cơ chế rollback nếu dữ liệu mới lỗi hoặc rỗng bất thường.
- Xử lý cả IPv4 và IPv6 nếu nhà cung cấp công bố.

Không sao chép một danh sách IP tĩnh vào WAF rồi bỏ quên. Dải IP có thể thay đổi; danh sách cũ làm crawler hợp lệ bị chặn hoặc cho phép sai nguồn.

### 3.4. Kiểm tra phạm vi xác minh

Sau khi xác minh crawler, cần gắn kết quả với:

- IP nguồn và hostname đã xác nhận.
- Loại crawler và nhà cung cấp.
- Thời điểm xác minh.
- URL, phương thức và mã phản hồi.
- Rule WAF/rate limit có tác động hay không.

Không coi một IP từng xác minh là hợp lệ vĩnh viễn nếu nguồn xác minh thay đổi hoặc request mới có dấu hiệu khác. Chính sách nên dựa trên nguồn cập nhật và quy trình xác thực định kỳ.

## 4. Các cách WAF và chống bot có thể chặn nhầm crawler

Một website có thể tải bình thường với trình duyệt của nhân viên nhưng crawler vẫn bị chặn. Những nguyên nhân phổ biến gồm:

### 4.1. Bot score hoặc browser fingerprint

Hệ thống bot management có thể đánh giá request dựa trên header, TLS fingerprint, hành vi JavaScript, cookie hoặc tín hiệu trình duyệt. Crawler tìm kiếm không hoạt động giống trình duyệt người dùng đầy đủ, nên một quy tắc quá nghiêm có thể gắn điểm rủi ro cao.

Kiểm tra bot score, lý do phân loại, rule ID và hành động được áp dụng. Không nên bỏ toàn bộ bot management chỉ vì một crawler bị nhận diện sai; hãy tạo ngoại lệ hẹp sau khi xác minh nguồn.

### 4.2. JavaScript challenge và CAPTCHA

Challenge có thể yêu cầu trình duyệt chạy JavaScript, đặt cookie hoặc hoàn thành CAPTCHA. Một số crawler không tương tác như người dùng và có thể không vượt qua challenge.

Nếu challenge xuất hiện trên URL công khai quan trọng, hãy xác định điều kiện kích hoạt và xem có thể cho crawler đã xác minh đi qua theo chính sách nhà cung cấp hay không. Không loại bỏ CAPTCHA khỏi mọi khu vực; các luồng đăng nhập, biểu mẫu nhạy cảm hoặc endpoint rủi ro vẫn có thể cần bảo vệ.

### 4.3. Rate limit quá thấp

Giới hạn theo IP hoặc URL có thể chặn crawler khi nó thu thập nhiều trang trong thời gian ngắn. Tình trạng thường biểu hiện bằng 429, đôi khi là 403 hoặc challenge tùy cấu hình.

Rà soát:

- Ngưỡng request trong mỗi cửa sổ thời gian.
- Burst limit và giới hạn đồng thời.
- Phạm vi áp dụng: toàn host, từng thư mục hay endpoint.
- Cách gom IP qua NAT, CDN hoặc proxy.
- Rule có phân biệt crawler đã xác minh với nguồn chưa xác minh không.
- `Retry-After` có được trả khi phù hợp không.

Không tăng giới hạn vô hạn. Chọn ngưỡng dựa trên năng lực máy chủ, baseline hợp lệ và mức độ rủi ro của endpoint.

### 4.4. Chặn theo quốc gia, ASN hoặc IP reputation

Crawler có thể truy cập từ hạ tầng phân tán. Quy tắc chặn một quốc gia hoặc ASN có thể ảnh hưởng crawler hợp lệ nếu nó đi qua một vùng bị chặn.

Kiểm tra IP nguồn đã xác minh, ASN, edge location và rule ID. Tránh suy luận rằng crawler chỉ đến từ quốc gia nơi doanh nghiệp đặt máy chủ.

### 4.5. Chặn theo header, cookie hoặc phương thức

Một số WAF yêu cầu cookie, header hoặc chuỗi điều hướng giống trình duyệt. Crawler có thể không gửi các giá trị đó. Quy tắc cũng có thể chặn nhầm `GET`, `HEAD` hoặc request đến tài nguyên tĩnh.

Hãy kiểm tra request thực tế của crawler và điều kiện cụ thể của rule. Không yêu cầu cookie người dùng cho nội dung công khai chỉ vì một số endpoint giao dịch cần xác thực.

### 4.6. Chặn tài nguyên cần cho render

HTML có thể được trả về thành công nhưng CSS, JavaScript, ảnh hoặc API công khai cần thiết lại bị WAF chặn. Khi đó crawler có thể không render được nội dung như dự kiến.

Kiểm tra riêng:

- Bundle JavaScript và stylesheet.
- Ảnh sản phẩm, ảnh nội dung và font cần thiết.
- API công khai cung cấp dữ liệu chính.
- Endpoint JSON hoặc dữ liệu bootstrap.
- Tài nguyên tải từ subdomain/CDN khác.

Không mở toàn bộ API hoặc thư mục chỉ để sửa một URL. Xác định chính xác tài nguyên cần truy cập và chỉ cấp quyền cần thiết.

### 4.7. Cache challenge hoặc cache lỗi tại CDN

Nếu response challenge hoặc lỗi bị cache sai, nhiều request hợp lệ có thể nhận cùng trang chặn dù rule đã thay đổi. Kiểm tra cache status, cache key, TTL, header và thời điểm purge. Đảm bảo response cá nhân hóa hoặc challenge không bị cache công khai ngoài chủ đích.

### 4.8. Chặn robots.txt hoặc sitemap

WAF cũng có thể chặn nhầm `/robots.txt` hoặc sitemap XML, đặc biệt khi rule chống bot áp dụng chung cho mọi đường dẫn. Khi crawler không lấy được robots.txt hoặc sitemap, việc đọc quy tắc crawl và khám phá URL có thể bị gián đoạn.

Kiểm tra đúng host và giao thức:

- `/robots.txt` trả nội dung văn bản dự kiến, không phải trang CAPTCHA hoặc access denied.
- Sitemap index và sitemap con trả XML hợp lệ, không redirect đến trang đăng nhập/challenge.
- Các request này không bị rate limit hoặc cache lỗi ngoài chủ đích.
- WAF không yêu cầu cookie hoặc JavaScript challenge để đọc tài nguyên công khai.

Không tạo ngoại lệ rộng cho toàn bộ thư mục chỉ vì sitemap bị chặn. Hãy giới hạn theo đúng đường dẫn công khai và crawler đã xác minh.

## 5. Đọc mã HTTP và dấu hiệu của lớp bảo vệ

Mã HTTP giúp định hướng điều tra nhưng không luôn chỉ ra chính xác lớp tạo ra phản hồi. Hãy đọc cả header, response body, server/edge log và rule ID.

| Phản hồi | Ý nghĩa thường gặp | Điều cần xác minh |
| --- | --- | --- |
| `200 OK` | Request thành công | Có phải nội dung thật hay trang challenge/lỗi giả trả 200? |
| `301` / `302` / `307` / `308` | Redirect | Có bị chuyển đến trang CAPTCHA, đăng nhập hoặc challenge không? |
| `401 Unauthorized` | Cần xác thực | URL có thực sự riêng tư hay quy tắc xác thực áp dụng nhầm? |
| `403 Forbidden` | Request bị từ chối | WAF, firewall, quyền ứng dụng hay ACL tạo phản hồi? |
| `404 Not Found` | Không tìm thấy tài nguyên | Có phải URL thật sự không tồn tại hay rule đang che giấu tài nguyên? |
| `429 Too Many Requests` | Vượt giới hạn truy cập | Rate limit theo IP, URL, bot score hay burst? |
| `500` / `502` / `503` / `504` | Lỗi máy chủ hoặc gateway | WAF/upstream có tạo lỗi, hay ứng dụng/dependency đang lỗi? |

### 5.1. Header và nội dung phản hồi

Một số dấu hiệu có thể giúp nhận diện lớp bảo vệ:

- Header riêng của CDN/WAF hoặc tên nhà cung cấp.
- Request ID, Ray ID, incident ID hoặc rule ID.
- Trang HTML có tiêu đề “Access denied”, “Checking your browser” hoặc CAPTCHA.
- Cookie challenge được đặt nhưng không có ở request tiếp theo.
- `Retry-After` trên phản hồi 429 hoặc 503.
- Header cache cho thấy response được phục vụ từ edge.

Tên header khác nhau theo nhà cung cấp; không nên dùng một header duy nhất làm bằng chứng. Đối chiếu với log và cấu hình tại thời điểm request.

### 5.2. Soft block trả mã 200

Một số hệ thống trả trang challenge hoặc thông báo chặn với mã `200 OK`. Điều này khiến kiểm tra chỉ dựa trên mã HTTP cho kết quả sai: crawler nhận phản hồi thành công nhưng nội dung không phải trang dự kiến.

Kiểm tra body, title, nội dung DOM, canonical, meta robots và response header. Nếu trang sản phẩm trả 200 nhưng body chỉ chứa CAPTCHA, đó vẫn là một lần truy cập không cung cấp nội dung cần thiết.

### 5.3. Redirect đến challenge

Một chuỗi redirect có thể dẫn crawler từ URL nội dung sang trang xác minh. Kiểm tra toàn bộ chuỗi, URL cuối cùng và mã phản hồi ở mỗi bước. Đảm bảo crawler hợp lệ không bị yêu cầu hoàn thành challenge tương tác để xem nội dung công khai.

## 6. Dữ liệu cần thu thập khi điều tra

Không nên thay đổi WAF chỉ dựa trên ảnh chụp Search Console. Cần ghép dữ liệu từ Search Console, CDN/WAF, reverse proxy, ứng dụng và log hạ tầng.

### 6.1. Search Console

Sử dụng:

- Crawl Stats để xem yêu cầu crawl, thời gian phản hồi và nhóm phản hồi theo thời gian.
- URL Inspection để kiểm tra trạng thái crawl/index và khả năng truy cập URL cụ thể.
- Live Test khi cần xác minh khả năng truy cập hiện tại.
- Page Indexing report để tìm nhóm URL bị ảnh hưởng.

Search Console không cung cấp toàn bộ chi tiết rule WAF đã kích hoạt. Dùng báo cáo để xác định thời điểm và URL, rồi tìm request tương ứng trong log của hệ thống bảo vệ.

### 6.2. Log CDN/WAF

Các trường nên lưu:

- Timestamp và timezone.
- Source IP, ASN và country/region nếu có.
- User-agent và các header liên quan.
- Host, path, query string và HTTP method.
- Action: allow, block, challenge, rate-limit, log-only hoặc skip.
- Rule ID, rule description và bot score nếu có.
- HTTP status, response source (edge/origin) và request ID.
- Cache status, latency và kích thước response.
- Trạng thái xác minh crawler.

### 6.3. Log reverse proxy và ứng dụng

Đối chiếu request ID hoặc timestamp để biết request có đi qua WAF hay không. Nếu WAF ghi block nhưng ứng dụng không có request tương ứng, khả năng cao request bị chặn trước origin. Nếu ứng dụng nhận request và trả 403, cần kiểm tra authorization hoặc logic ứng dụng.

### 6.4. Bảng phân tích mẫu

| Thời điểm | URL group | Bot đã xác minh? | WAF action | HTTP | Rule ID | Kết luận sơ bộ |
| --- | --- | --- | --- | --- | --- | --- |
| 09:10 | `/products/` | Có | Challenge | 403 | BOT-17 | Kiểm tra false positive ở bot score. |
| 09:12 | `/assets/app.js` | Có | Allow | 200 | — | Script được tải bình thường. |
| 09:15 | `/guides/` | Không | Block | 403 | REP-04 | Cần xác minh bot; không tự động allow. |
| 09:18 | `/search/` | Có | Rate limit | 429 | RL-08 | Kiểm tra ngưỡng và nhu cầu crawl của endpoint. |

Các dòng là dữ liệu minh họa, không phải log thực tế. Trong hệ thống thật, không lưu hoặc chia sẻ dữ liệu cá nhân, token hay cookie nhạy cảm ngoài nhu cầu vận hành và chính sách bảo mật.

## 7. Quy trình chẩn đoán crawler bị chặn

### Bước 1: Xác nhận có ảnh hưởng SEO thật

Xác định URL quan trọng, thời điểm, loại crawler và triệu chứng. So sánh báo cáo Crawl Stats, URL Inspection, phản hồi HTTP và log. Phân biệt crawler bị chặn với URL không được crawl vì chưa có nhu cầu hoặc chưa được phát hiện.

### Bước 2: Xác minh crawler

Không dùng user-agent làm bằng chứng duy nhất. Xác minh IP bằng dải IP chính thức hoặc quy trình reverse DNS/forward DNS phù hợp. Ghi nhận loại crawler và thời điểm xác minh.

### Bước 3: Tìm request ở edge

Tra log CDN/WAF theo IP, URL, timestamp và request ID. Tìm action, rule ID, bot score, challenge và response source. Nếu không thấy log, kiểm tra firewall, DNS, TLS hoặc lớp mạng khác.

### Bước 4: Đối chiếu với origin

Kiểm tra reverse proxy và ứng dụng có nhận request không. Nếu không, tìm lớp chặn phía trước. Nếu có, kiểm tra authorization, routing, ứng dụng và dependency.

### Bước 5: Xác định phạm vi

Lỗi xảy ra với:

- Tất cả URL hay chỉ một thư mục?
- HTML hay chỉ CSS/JS/API/ảnh?
- Một crawler hay nhiều crawler?
- Một IP/range, ASN, quốc gia hay edge location?
- Một phương thức HTTP hoặc query parameter cụ thể?
- Một thời điểm cao điểm hay liên tục?

Phạm vi giúp tránh thay đổi rule toàn cục khi lỗi chỉ xuất hiện trên một endpoint.

### Bước 6: Kiểm tra điều kiện rule

Đọc biểu thức và thứ tự rule đang áp dụng. Kiểm tra điều kiện IP, user-agent, bot score, header, cookie, path, method, rate và action. Xác định rule nào thắng nếu nhiều rule cùng khớp.

### Bước 7: Đề xuất ngoại lệ hẹp

Chỉ sau khi xác minh crawler và xác định false positive, tạo ngoại lệ ở phạm vi nhỏ nhất: đúng crawler, đúng host/path hoặc tài nguyên công khai cần thiết. Giữ các kiểm tra bảo vệ khác cho endpoint nhạy cảm.

### Bước 8: Kiểm thử và theo dõi

Kiểm tra URL đại diện từ crawler hợp lệ và request không được xác minh. Đảm bảo crawler nhận nội dung thật, bot giả mạo vẫn chịu chính sách bảo vệ và hệ thống không tăng lỗi hoặc quá tải.

### Bước 9: Ghi nhận và rà soát

Ghi rule ID, lý do, người duyệt, phạm vi, ngày hết hạn hoặc ngày rà soát, nguồn IP/DNS và cách rollback. Kiểm tra lại sau khi nhà cung cấp cập nhật danh sách IP hoặc thay đổi cơ chế bot.

## 8. Thiết kế ngoại lệ WAF an toàn

Ngoại lệ cho crawler hợp lệ nên cụ thể, có thể kiểm toán và không mở rộng hơn mục tiêu.

### 8.1. Nguyên tắc tối thiểu quyền truy cập

- Chỉ áp dụng cho crawler đã xác minh.
- Chỉ áp dụng cho host và đường dẫn công khai cần crawl.
- Không bỏ qua toàn bộ WAF cho mọi request từ một user-agent.
- Không cho phép truy cập endpoint quản trị, đăng nhập hoặc giao dịch nếu không cần.
- Vẫn giữ kiểm tra request bất thường và bảo vệ tầng ứng dụng.
- Ghi log để phát hiện lưu lượng khác thường sau khi tạo ngoại lệ.

### 8.2. Dùng rule theo thứ tự rõ ràng

Một mô hình logic minh họa:

```text
IF source_is_verified_search_crawler
   AND host_is_public_site
   AND path_is_public_content_or_required_asset
THEN apply_limited_crawler_policy
ELSE apply_standard_bot_and_WAF_policy
```

Đây là logic khái niệm, không phải cú pháp cho một nhà cung cấp cụ thể. `source_is_verified_search_crawler` phải dựa trên xác minh nguồn, không phải chỉ so khớp `User-Agent`.

### 8.3. Không bỏ qua mọi quy tắc bảo mật

Ngay cả crawler hợp lệ cũng không cần truy cập dữ liệu riêng tư hoặc endpoint thay đổi trạng thái. Một ngoại lệ crawl có thể bỏ qua challenge trình duyệt không phù hợp, nhưng vẫn giữ giới hạn tải hợp lý và các biện pháp bảo vệ ứng dụng.

### 8.4. Rate limit riêng theo loại request

Trang nội dung công khai, API tìm kiếm, endpoint đăng nhập và API giao dịch có mức rủi ro khác nhau. Nếu cần rate limit, phân nhóm theo chức năng và năng lực hệ thống. Không áp dụng cùng một ngưỡng thấp cho toàn host nếu nó làm crawler không thể lấy các trang công khai.

### 8.5. Không tạo allowlist vĩnh viễn thiếu kiểm soát

Mỗi ngoại lệ cần có:

- Chủ sở hữu và lý do.
- Nguồn xác minh IP/DNS.
- Phạm vi host/path/method.
- Rule bị ghi đè hoặc bỏ qua.
- Ngày tạo và ngày rà soát.
- Cảnh báo khi nguồn IP thay đổi hoặc dữ liệu đồng bộ thất bại.
- Hướng rollback.

## 9. Robots.txt, WAF và quyền truy cập

Ba cơ chế thường bị nhầm lẫn:

| Cơ chế | Điều khiển điều gì? | Có bảo vệ dữ liệu không? |
| --- | --- | --- |
| robots.txt | Hướng dẫn crawler hợp tác không yêu cầu một số URL | Không. Bot có thể bỏ qua; URL còn có thể được biết từ nguồn khác. |
| WAF/firewall | Cho phép hoặc chặn request ở lớp mạng/HTTP | Có thể giảm truy cập trái phép, nhưng không thay thế authorization trong ứng dụng. |
| Authentication/authorization | Xác định người dùng hoặc client có quyền đọc/thay đổi tài nguyên không | Có, nếu được triển khai đúng ở máy chủ và toàn bộ endpoint. |

Nếu không muốn trang xuất hiện trong chỉ mục, dùng chỉ thị `noindex` phù hợp và bảo đảm crawler có thể truy cập để đọc chỉ thị. Nếu nội dung riêng tư, dùng xác thực/phân quyền. Không dùng robots.txt để bảo vệ nội dung và không dùng WAF challenge như cách quản lý index.

## 10. Ví dụ thực hành

Các tình huống dưới đây là ví dụ giả định để minh họa quy trình điều tra.

### 10.1. Googlebot nhận 403 trên trang sản phẩm

**Hiện tượng:** Search Console cho thấy một nhóm URL sản phẩm có lỗi truy cập. Người dùng mở trang bình thường.

**Dữ kiện:** log WAF ghi `BLOCK`, rule `BOT-SCORE-LOW`; user-agent là Googlebot nhưng IP chưa được xác minh.

**Phân tích:** chưa thể kết luận đây là Googlebot thật. Cần xác minh IP bằng nguồn chính thức. Nếu IP không hợp lệ, giữ chính sách chặn. Nếu IP hợp lệ, đây có thể là false positive của bot score.

**Hành động:** tạo ngoại lệ hẹp cho crawler đã xác minh trên các URL sản phẩm công khai, giữ các kiểm tra bảo mật khác, sau đó kiểm tra response body, status và log origin.

### 10.2. Crawler nhận 429 trong giờ cao điểm

**Hiện tượng:** crawl request giảm trong lúc lưu lượng người dùng tăng.

**Dữ kiện:** WAF rate limit theo IP áp dụng chung cho mọi request; log ghi 429 trên nhiều URL nội dung.

**Phân tích:** ngưỡng chung có thể không phân biệt crawler hợp lệ với bot chưa xác minh. Cần xác định crawler, mức request thực tế và khả năng máy chủ.

**Hành động:** phân nhóm policy cho crawler đã xác minh, điều chỉnh burst/rate theo capacity, giữ giới hạn cho endpoint nặng và theo dõi p95/5xx để tránh quá tải.

### 10.3. HTML trả 200 nhưng crawler thấy CAPTCHA

**Hiện tượng:** kiểm tra mã trạng thái cho thấy 200, nhưng rendered page chỉ có challenge.

**Dữ kiện:** CDN cache một trang challenge với TTL dài; response body không chứa nội dung sản phẩm.

**Phân tích:** đây là soft block. Mã 200 không có nghĩa crawler đã nhận nội dung mong muốn.

**Hành động:** sửa cache rule để challenge không bị cache công khai ngoài chủ đích, xác minh policy cho crawler và kiểm tra lại body/DOM sau render.

### 10.4. JavaScript của trang bị WAF chặn

**Hiện tượng:** HTML trả 200, nhưng bundle JavaScript hoặc API dữ liệu trả 403.

**Dữ kiện:** rule WAF áp dụng nhầm lên `/assets/` và endpoint dữ liệu công khai.

**Phân tích:** crawler lấy được HTML nhưng không thể render đầy đủ nội dung phụ thuộc script/API.

**Hành động:** xác định chính xác tài nguyên công khai cần thiết, sửa rule theo host/path và giữ bảo vệ cho endpoint nhạy cảm. Kiểm tra rendered HTML sau khi thay đổi.

### 10.5. Bot giả mạo Googlebot vượt qua allowlist

**Hiện tượng:** lưu lượng lớn với user-agent Googlebot nhưng nguồn IP thay đổi và truy cập nhiều endpoint bất thường.

**Dữ kiện:** allowlist hiện tại chỉ so khớp chuỗi user-agent.

**Phân tích:** quy tắc không xác minh danh tính crawler nên bot giả mạo được cho phép.

**Hành động:** thay điều kiện user-agent đơn thuần bằng xác minh IP/DNS hoặc dải IP chính thức; giới hạn ngoại lệ theo đường dẫn công khai; rà soát log và kiểm tra lại các request bị chặn.

## 11. Theo dõi tác động SEO sau thay đổi

Sau khi điều chỉnh WAF, cần xác nhận cả khả năng crawl lẫn sức khỏe hệ thống. Chỉ thấy một request test thành công chưa đủ để kết luận vấn đề đã được giải quyết.

### 11.1. Chỉ số cần theo dõi

- Tỷ lệ allow/block/challenge/rate-limit theo crawler đã xác minh.
- Số request 403, 429, 5xx và timeout theo URL group.
- Tỷ lệ crawler nhận nội dung thật thay vì challenge hoặc trang lỗi.
- Thời gian phản hồi p50/p95/p99 và tải origin.
- Crawl request và response trong Search Console Crawl Stats.
- URL Inspection của nhóm trang quan trọng.
- Tỷ lệ index và lý do không index theo nhóm URL.
- Tỷ lệ lỗi tài nguyên CSS/JS/API cần cho render.

### 11.2. So sánh trước và sau

Lưu baseline trước khi thay đổi: thời điểm, URL group, crawler, rule ID, action, status, latency và số request. Sau thay đổi, so sánh cùng khoảng thời gian và nhóm URL tương đương.

Nếu số request crawler tăng nhưng 5xx và latency cũng tăng, ngoại lệ có thể đang tạo tải vượt khả năng. Nếu WAF allow nhưng Search Console vẫn báo lỗi, kiểm tra cache, DNS/TLS, ứng dụng hoặc tài nguyên khác.

### 11.3. Kiểm tra nội dung thực tế

Với URL đại diện, xác nhận:

- HTTP status phù hợp.
- Body chứa nội dung dự kiến.
- Không có CAPTCHA hoặc challenge ngoài chủ đích.
- Canonical và meta robots đúng.
- robots.txt và sitemap công khai truy cập được, không bị challenge.
- Tài nguyên render công khai truy cập được.
- Redirect không dẫn đến trang xác minh.

## 12. Checklist nghiệm thu WAF và bot management

### Xác minh crawler

- [ ] Không dùng User-Agent làm bằng chứng duy nhất.
- [ ] IP được xác minh qua nguồn chính thức hoặc reverse/forward DNS.
- [ ] Quy tắc xử lý IPv4/IPv6 và cập nhật dải IP có giám sát.
- [ ] Bot giả mạo không được hưởng ngoại lệ của crawler hợp lệ.

### Chẩn đoán lớp chặn

- [ ] Đã xác định URL, thời điểm và loại crawler bị ảnh hưởng.
- [ ] Đã kiểm tra log CDN/WAF, rule ID, action và bot score.
- [ ] Đã đối chiếu log reverse proxy và ứng dụng.
- [ ] Đã kiểm tra 403, 429, 5xx, redirect, CAPTCHA và soft block 200.
- [ ] Đã kiểm tra CSS, JavaScript, ảnh và API công khai cần thiết.
- [ ] Đã phân biệt WAF với authentication, firewall và robots.txt.

### Điều chỉnh policy

- [ ] Ngoại lệ chỉ áp dụng cho crawler đã xác minh.
- [ ] Phạm vi host/path/method là nhỏ nhất cần thiết.
- [ ] Không tắt toàn bộ WAF hoặc bỏ qua mọi quy tắc bảo mật.
- [ ] Rate limit phù hợp với capacity và loại endpoint.
- [ ] Challenge không bị cache sai trên URL công khai.
- [ ] Có người sở hữu, lý do, thời hạn rà soát và hướng rollback.

### Xác nhận sau triển khai

- [ ] Crawler hợp lệ nhận được nội dung công khai cần thiết.
- [ ] Request không xác minh vẫn chịu chính sách bảo vệ.
- [ ] Không phát sinh tăng bất thường về 5xx, latency hoặc tải origin.
- [ ] Search Console, log và URL Inspection được theo dõi sau thay đổi.
- [ ] Có ghi nhận kết quả, ngoại lệ và hành động tiếp theo.

## Kết luận

WAF và bot management bảo vệ website nhưng có thể chặn nhầm crawler tìm kiếm hoặc tài nguyên cần để render. Hãy xác định lớp tạo phản hồi, xác minh crawler bằng IP/DNS hoặc dải IP chính thức, đọc log rule/action và kiểm tra nội dung thật thay vì chỉ nhìn `User-Agent` hay mã HTTP. Ngoại lệ cần giới hạn theo crawler đã xác minh, host và đường dẫn công khai cần thiết; vẫn giữ bảo vệ cho endpoint nhạy cảm và lưu lượng chưa xác minh. Kết hợp Search Console, log CDN/WAF, log origin và kiểm tra URL trước/sau thay đổi sẽ giúp duy trì khả năng crawl mà không làm suy yếu an toàn hệ thống.
