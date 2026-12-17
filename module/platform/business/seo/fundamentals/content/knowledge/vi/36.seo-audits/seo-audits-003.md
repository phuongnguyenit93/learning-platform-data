# Cấu hình crawler theo quy mô, xác thực và khả năng render

Một lần crawl SEO chỉ có giá trị khi crawler truy cập đúng phạm vi, thu thập đủ dữ liệu cần thiết và không gây tải quá mức cho website. Cấu hình phù hợp cho website vài trăm URL có thể không phù hợp với website thương mại điện tử có hàng triệu URL tham số, bộ lọc và biến thể sản phẩm. Tương tự, crawler chỉ đọc HTML ban đầu có thể kiểm tra tốt website tĩnh nhưng bỏ sót nội dung, liên kết và trạng thái được tạo sau khi JavaScript chạy.

Cấu hình crawler cần được thiết kế theo mục tiêu kiểm toán, quy mô URL, kiến trúc website, cơ chế xác thực, mức phụ thuộc JavaScript và giới hạn hạ tầng. Trước khi chạy toàn bộ website, hãy xác định phạm vi, kiểm tra quyền truy cập, thử trên một mẫu nhỏ, theo dõi phản hồi máy chủ và đối chiếu kết quả giữa HTML thô với DOM sau render. Khi phát hiện vấn đề, cần phân biệt lỗi của website với giới hạn hoặc cấu hình của crawler.

Bài học này hướng dẫn lựa chọn chế độ crawl, ước tính quy mô và tài nguyên, điều chỉnh tốc độ và concurrency, xử lý URL tham số, xác thực website có bảo vệ, kiểm tra staging và khu vực đăng nhập, cấu hình JavaScript rendering, quản lý tài nguyên và phiên crawl, kiểm soát tải máy chủ, xác minh kết quả và xây dựng hồ sơ cấu hình có thể lặp lại.

## 1. Xác định mục tiêu trước khi chọn cấu hình

Không có một cấu hình crawler tối ưu cho mọi cuộc kiểm toán. Cấu hình phải trả lời câu hỏi cần kiểm tra và tạo ra dữ liệu đủ để đưa ra quyết định.

### Các mục tiêu crawl phổ biến

| Mục tiêu | Dữ liệu cần thu thập | Chế độ thường phù hợp |
|---|---|---|
| Kiểm tra khả năng khám phá URL | Internal links, depth, sitemap, orphan candidates | Spider crawl kết hợp sitemap |
| Kiểm toán trạng thái HTTP | Status code, redirect chain, response time | HTML crawl |
| Kiểm tra indexability | Robots directives, canonical, status, meta robots | HTML crawl; render khi directive phụ thuộc JS |
| Kiểm tra nội dung | Title, heading, text, metadata, duplicate | HTML và rendered HTML tùy website |
| Kiểm tra website JavaScript | Rendered DOM, links, content, resource errors | JavaScript rendering |
| Kiểm tra migration | URL cũ/mới, redirect, canonical, status | List crawl và crawl so sánh |
| Kiểm tra khu vực cần đăng nhập | URL sau xác thực, session, quyền truy cập | Authenticated crawl có giới hạn |
| Kiểm tra một danh sách URL đã biết | Status, metadata, canonical của từng URL | List mode |
| Kiểm tra website rất lớn | Coverage theo mẫu, phân vùng và log | Crawl phân đoạn, có kiểm soát |

### Chọn câu hỏi kiểm toán cụ thể

Ví dụ, nếu mục tiêu là tìm trang trả 404, không cần render toàn bộ JavaScript. Nếu cần xác định nội dung chính có xuất hiện sau hydration hay không, HTML crawl đơn thuần chưa đủ. Nếu cần kiểm tra URL mà Googlebot có thể khám phá, phải quan sát robots, internal links, sitemap và các chỉ thị indexability, không chỉ mở trực tiếp từng URL.

### Phân biệt crawl toàn website và crawl theo danh sách

- **Spider crawl:** bắt đầu từ một hoặc nhiều URL seed, theo các liên kết được tìm thấy trong phạm vi.
- **List crawl:** chạy qua danh sách URL đã chuẩn bị, phù hợp với migration, sitemap hoặc tập URL từ analytics.
- **Sitemap crawl:** lấy URL từ sitemap để kiểm tra trạng thái và nội dung; không chứng minh các URL đó có thể được khám phá qua liên kết nội bộ.
- **Comparison crawl:** so sánh hai snapshot hoặc hai môi trường.
- **Segmented crawl:** chia website theo hostname, thư mục, loại trang hoặc nhóm URL để quản lý quy mô.

Có thể kết hợp nhiều chế độ. Ví dụ, spider crawl để hiểu cấu trúc liên kết và list crawl từ sitemap để kiểm tra URL chưa được khám phá.

## 2. Chốt phạm vi và quyền được phép crawl

Phạm vi sai là nguyên nhân phổ biến khiến báo cáo thiếu hoặc thừa dữ liệu. Trước khi chạy, cần xác định chính xác host, giao thức, thư mục và loại URL được phép truy cập.

### Phạm vi kỹ thuật

Ghi rõ:
- Domain và hostname mục tiêu.
- Có bao gồm www và subdomain không.
- HTTP, HTTPS hay cả hai.
- Các thư mục được phép crawl.
- Các hostname bên ngoài có được theo dõi hay không.
- URL đăng nhập, checkout, tài khoản hoặc API có nằm trong phạm vi không.
- Có môi trường staging hoặc production riêng không.
- Có giới hạn theo quốc gia, ngôn ngữ hoặc thiết bị không.

Một crawl chỉ giới hạn ở www.example.com sẽ không tự động bao gồm blog.example.com. Ngược lại, bật crawl tất cả subdomain có thể đưa staging, API hoặc hệ thống nội bộ vào dữ liệu nếu không có allowlist.

### Tạo allowlist và denylist

Allowlist xác định host, path hoặc nhóm URL được crawl. Denylist loại bỏ khu vực không liên quan hoặc có nguy cơ tạo crawl trap.

Ví dụ nhóm cần xem xét loại trừ:
- Khu vực quản trị.
- Giỏ hàng và checkout.
- Tìm kiếm nội bộ với vô số truy vấn.
- URL logout hoặc hành động thay đổi trạng thái.
- API không phải nội dung công khai.
- Trang cá nhân chứa dữ liệu riêng tư.
- Calendar hoặc bộ lọc tạo URL vô hạn.
- Môi trường thử nghiệm không thuộc mục tiêu.

Không loại trừ chỉ vì một thư mục có nhiều URL. Trước hết cần xác định nó có giá trị SEO, có thể index và có nằm trong mục tiêu kiểm toán không.

### Robots.txt và quyền truy cập là hai việc khác nhau

Robots.txt là hướng dẫn cho crawler tuân thủ, không phải cơ chế xác thực hay bảo vệ dữ liệu. Một URL bị Disallow vẫn có thể được biết tới từ nguồn khác; nội dung có thể không được crawl nhưng URL vẫn có khả năng xuất hiện trong kết quả tìm kiếm trong một số điều kiện.

Đối với crawler kiểm toán:
- Tôn trọng robots.txt theo mục tiêu và chính sách đã thống nhất.
- Ghi user-agent được dùng.
- Lưu nội dung robots.txt tại thời điểm crawl.
- Không coi Disallow là bằng chứng URL không thể index.
- Không truy cập khu vực riêng tư chỉ vì crawler có thể bỏ qua robots.

Chỉ bỏ qua robots trong một bài kiểm tra có phạm vi, quyền cho phép và mục đích rõ ràng, chẳng hạn so sánh một crawler kiểm toán với quy tắc mà crawler tìm kiếm phải tuân thủ. Không biến việc bỏ qua robots thành cấu hình mặc định.

## 3. Ước tính quy mô website và số URL cần crawl

Quy mô không chỉ là số URL trong sitemap. Một website có thể tạo ra nhiều URL thông qua tham số, bộ lọc, phân trang, biến thể, tìm kiếm nội bộ và liên kết lịch.

### Ước tính nguồn URL

Thu thập các con số ban đầu từ:
- XML sitemaps.
- URL được phát hiện qua internal links.
- Search Console hoặc công cụ quản trị tìm kiếm.
- Analytics landing pages.
- Log máy chủ.
- Danh sách URL sản phẩm, danh mục hoặc bài viết từ CMS.
- Crawl trước đó.
- Các hostname và thư mục có nội dung riêng.

Các nguồn này có thể chồng lặp. Không cộng số lượng thô rồi coi là tổng URL duy nhất.

### Phân biệt URL, page và crawl request

- URL là địa chỉ được yêu cầu.
- Page là tài nguyên nội dung có thể tương ứng một hoặc nhiều URL.
- Crawl request là một lần crawler gửi request tới server.
- Một trang được render có thể kéo thêm CSS, JavaScript, font, ảnh và API.
- Redirect có thể tạo thêm request cho mỗi bước.
- Retry có thể làm tăng tổng request.

Do đó, crawl 10.000 URL HTML có thể tạo nhiều hơn 10.000 request nếu bật rendering và tải tài nguyên.

### Ước tính sơ bộ

Một mô hình đơn giản:

\[
N_{crawl} = N_{known} + N_{discovered} - N_{duplicate}
\]

Trong đó:
- \(N_{known}\) là URL đầu vào từ sitemap, list hoặc seed.
- \(N_{discovered}\) là URL mới tìm được qua liên kết.
- \(N_{duplicate}\) là URL trùng theo quy tắc chuẩn hóa đã chọn.

Đây là ước tính trong phạm vi crawl, không phải số trang được Google index.

### Phân loại quy mô để chọn cách chạy

| Quy mô tham khảo | Đặc điểm | Cách tiếp cận |
|---|---|---|
| Nhỏ: vài trăm tới vài nghìn URL | Ít hostname, cấu trúc tương đối đơn giản | Có thể crawl toàn phạm vi sau pilot |
| Trung bình: hàng chục nghìn URL | Nhiều template, tham số và locale | Phân vùng, giới hạn URL và kiểm soát concurrency |
| Lớn: hàng trăm nghìn tới hàng triệu URL | Nhiều loại trang, tham số, tài nguyên nặng | Crawl theo segment, dùng sitemap/log và sampling |
| Rất lớn hoặc liên tục thay đổi | URL phát sinh động, nhiều hệ thống | Crawl có lịch, phân vùng, API/log và mục tiêu cụ thể |

Các ngưỡng trên chỉ để định hướng tổ chức công việc. Khả năng thực tế phụ thuộc crawler, máy chạy, website, độ nặng của trang và mục tiêu thu thập.

## 4. Cấu hình crawl depth, URL limit và giới hạn thời gian

Crawl depth và URL limit kiểm soát độ rộng và độ sâu của quá trình khám phá. Chọn giới hạn quá thấp có thể bỏ sót trang sâu; không đặt giới hạn có thể khiến crawler đi vào không gian URL vô hạn.

### Crawl depth

Depth thường là số bước liên kết từ URL seed tới URL được phát hiện. Ví dụ:
- Depth 0: URL seed.
- Depth 1: liên kết trực tiếp từ seed.
- Depth 2: liên kết từ trang depth 1.

Cách đếm cụ thể có thể khác giữa các công cụ. Ghi rõ định nghĩa trong cấu hình.

### URL limit

Có thể đặt:
- Tổng số URL tối đa.
- Số URL tối đa mỗi hostname.
- Số URL tối đa mỗi thư mục.
- Số URL tối đa theo loại trang.
- Giới hạn riêng cho tham số hoặc URL ngoài phạm vi.

Khi chạm giới hạn, báo cáo phải thể hiện crawl đã bị cắt. Không gọi đó là crawl hoàn tất.

### Time limit và memory limit

Cần kiểm soát:
- Thời lượng tối đa.
- Dung lượng lưu trữ.
- RAM dành cho crawler và browser rendering.
- Kích thước tối đa response.
- Số trang render đồng thời.
- Số request retry.
- Số lần redirect tối đa.

Với website lớn, lưu snapshot và dữ liệu theo từng segment sẽ an toàn hơn giữ mọi thứ trong một phiên duy nhất.

### Không dùng depth như giới hạn duy nhất

Một trang quan trọng có thể nằm sâu vì internal linking yếu. Ngược lại, một URL tham số có thể tạo hàng nghìn URL ở depth thấp. Kết hợp depth với URL patterns, loại trang, URL limit và kiểm tra log.

## 5. Điều chỉnh concurrency và tốc độ request

Concurrency là số request hoặc tác vụ crawler xử lý đồng thời. Tăng concurrency có thể rút ngắn thời gian nhưng cũng làm tăng tải máy chủ và nguy cơ gây ảnh hưởng tới người dùng thật.

### Những yếu tố quyết định tốc độ an toàn

- Số request đồng thời.
- Delay giữa các request.
- Response time trung bình và độ biến động.
- Tỷ lệ 429, 403, 5xx và timeout.
- Tài nguyên server và CDN.
- Độ nặng của HTML và tài nguyên render.
- Giờ cao điểm và lưu lượng người dùng.
- Giới hạn được chủ website hoặc nhà cung cấp hạ tầng quy định.

### Ước tính throughput

Nếu crawler có \(C\) request đồng thời và thời gian phản hồi trung bình là \(L\) giây, throughput lý thuyết gần đúng có thể được ước tính:

\[
R \approx \frac{C}{L}
\]

Ví dụ, 2 request đồng thời với response time trung bình 1 giây tương ứng khoảng 2 request/giây trong điều kiện lý tưởng. Đây không phải cam kết tốc độ thực tế; delay, giới hạn crawler, thời gian xử lý và tài nguyên mạng có thể làm throughput thấp hơn.

### Đặt tốc độ ban đầu thận trọng

Quy trình:
1. Bắt đầu với concurrency thấp.
2. Chạy thử một nhóm URL đại diện.
3. Theo dõi response time, 429, 5xx và timeout.
4. Kiểm tra tải máy chủ hoặc CDN nếu có quyền.
5. Tăng từng bước nhỏ nếu hệ thống ổn định.
6. Giảm tốc hoặc tạm dừng khi lỗi tăng.
7. Ghi lại cấu hình cuối cùng.

Không tăng concurrency chỉ vì crawler chạy chậm. Trước tiên kiểm tra URL trap, rendering, redirect loop, response lớn hoặc host phản hồi chậm.

### Dấu hiệu cần giảm tải

- Tỷ lệ 429 hoặc 503 tăng.
- 5xx xuất hiện nhiều hơn baseline.
- Response time tăng liên tục.
- CPU, memory hoặc database load của origin tăng.
- Người dùng thật gặp lỗi hoặc trang chậm.
- CDN bắt đầu rate-limit crawler.
- WAF hoặc hệ thống bảo vệ phát hiện hành vi bất thường.

Nếu xuất hiện dấu hiệu ảnh hưởng dịch vụ, dừng crawl và phối hợp với người quản lý hạ tầng. Không cố vượt rate limit bằng cách xoay IP hoặc giả mạo user-agent.

## 6. Tính thời gian crawl và chi phí rendering

Ước tính thời gian giúp lập kế hoạch, nhưng phải tính cả request phụ và retry.

### Mô hình thời gian đơn giản

Nếu có \(N\) URL và tốc độ thực tế \(R\) URL/giây:

\[
T \approx \frac{N}{R}
\]

Ví dụ, 30.000 URL với tốc độ thực tế 2 URL/giây cần khoảng 15.000 giây, tương đương hơn 4 giờ, chưa tính thời gian render, retry và xử lý dữ liệu.

### Rendering làm tăng số request

Một trang được render có thể tải:
- HTML document.
- JavaScript bundles.
- CSS.
- Fonts.
- Images.
- API requests.
- Các tài nguyên bên thứ ba.

Nếu mỗi URL tạo trung bình 8 request tài nguyên bổ sung, 10.000 URL có thể tạo khoảng 90.000 request tổng cộng theo mô hình minh họa gồm HTML và tài nguyên. Số thực tế thay đổi theo cache, browser, trang và crawler.

### Tách crawl HTML và render

Một cách tiết kiệm:
- Crawl HTML trước để lập inventory.
- Chọn mẫu URL đại diện theo template.
- Render mẫu để xác định khác biệt.
- Chỉ mở rộng render cho các nhóm có phụ thuộc JavaScript hoặc lỗi đáng nghi.

Cách này giúp giảm thời gian và tài nguyên, đồng thời giữ khả năng xác định trang nào thực sự cần render.

## 7. Xử lý URL tham số, bộ lọc và crawl trap

Website thương mại điện tử, tìm kiếm nội bộ và trang listing có thể tạo rất nhiều biến thể URL.

### Các nguồn phát sinh URL

- Sort order.
- Filter theo màu, kích thước, giá hoặc thương hiệu.
- Pagination.
- Search query.
- Session ID.
- Tracking parameters.
- Calendar và archive.
- Faceted navigation.
- URL có nhiều thứ tự tham số.
- Internal links sinh động bằng JavaScript.

### Phân loại tham số

| Loại tham số | Ví dụ | Cách xử lý khi crawl |
|---|---|---|
| Tracking | utm_source, gclid | Có thể chuẩn hóa hoặc loại theo mục tiêu |
| Sorting | sort=price | Xác định có tạo trang nội dung riêng không |
| Filter | color=red | Giới hạn tổ hợp và kiểm tra indexability |
| Pagination | page=2 | Giữ nếu cần phân tích phân trang |
| Search | q=keyword | Thường cần giới hạn hoặc loại khỏi spider |
| Session | sid=... | Tránh tạo URL duy nhất theo phiên |
| Variant | size=large | Kiểm tra quan hệ canonical và nội dung |

Không loại mọi query string theo một quy tắc chung. Một tham số có thể thay đổi nội dung hoặc sản phẩm thực sự.

### Dùng parameter rules

- Giới hạn giá trị và tổ hợp.
- Chặn các URL không thuộc mục tiêu bằng exclude pattern.
- Đặt giới hạn số URL mỗi pattern.
- Giữ một số URL đại diện để kiểm tra.
- Ghi lại quy tắc đã áp dụng.
- Đối chiếu với canonical và sitemap.
- Kiểm tra xem URL bị loại có thực sự không cần audit hay không.

### Nhận diện crawl trap

Dấu hiệu:
- URL liên tục tăng nhưng nội dung gần như giống nhau.
- Crawler đi vào calendar không có điểm kết thúc.
- Filter tạo tổ hợp không giới hạn.
- URL session thay đổi theo mỗi request.
- Trang tìm kiếm nội bộ liên kết tới truy vấn mới.
- Pagination tạo liên kết vòng hoặc vô tận.

Khi nghi ngờ, xem mẫu URL và đường dẫn khám phá trước khi chặn cả thư mục. Có thể một quy tắc exclude quá rộng sẽ loại nhầm trang danh mục quan trọng.

## 8. Cấu hình sitemap và URL seed

Sitemap là nguồn khám phá URL có ích, nhưng không thay thế crawl liên kết nội bộ.

### Dùng sitemap đúng cách

- Thu thập sitemap index và sitemap con.
- Ghi ngày và trạng thái fetch.
- Kiểm tra URL có nằm trong scope không.
- Kiểm tra URL trả 200 và có thể index.
- So sánh URL trong sitemap với URL được spider phát hiện.
- Kiểm tra sitemap có chứa redirect, 404, noindex hoặc canonical sang URL khác không.

### Các nhóm seed URL

- Homepage.
- Trang danh mục chính.
- Trang locale.
- Trang tài nguyên.
- Trang sản phẩm hoặc dịch vụ đại diện.
- Trang được biết từ analytics hoặc Search Console.
- URL quan trọng nhưng chưa có internal link tốt.
- URL từ sitemap.

### Tìm orphan candidates

So sánh các tập:
- URL phát hiện qua crawl.
- URL trong sitemap.
- URL trong analytics.
- URL trong Search Console.
- URL từ CMS hoặc database.

URL có trong sitemap hoặc analytics nhưng không được spider phát hiện có thể là orphan candidate hoặc do phạm vi crawl không bao phủ. Cần xác minh trước khi kết luận orphan.

## 9. Chọn user-agent và xử lý robots

Crawler cần nhận diện rõ mình là công cụ nào và tuân thủ chính sách truy cập phù hợp.

### User-agent

User-agent giúp server và robots.txt nhận diện crawler. Dùng user-agent chính thức của công cụ hoặc chuỗi nhận diện do tổ chức quản lý. Không giả làm Googlebot hoặc Bingbot nếu crawler không phải crawler của các nền tảng đó.

### Kiểm tra robots.txt

- Lưu nội dung robots.txt.
- Ghi user-agent áp dụng.
- Kiểm tra nhóm User-agent và Disallow/Allow.
- Kiểm tra Sitemap directive nếu có.
- Ghi thời điểm tải file.
- Xác định crawler có tuân thủ quy tắc đó không.

Một quy tắc áp dụng cho một user-agent có thể khác quy tắc áp dụng cho crawler khác. Cần đọc đúng group thay vì chỉ tìm một dòng Disallow.

### Kiểm tra meta robots và X-Robots-Tag

Crawler có thể cần thu thập:
- Meta robots trong HTML.
- X-Robots-Tag trong HTTP response.
- Chỉ thị noindex, nofollow và các giá trị liên quan.
- Header áp dụng cho PDF hoặc tài nguyên không phải HTML.

Không nhầm robots.txt với noindex. Nếu crawler bị robots.txt chặn, nó có thể không đọc được meta robots bên trong trang.

## 10. Cấu hình xác thực cho website cần đăng nhập

Một số cuộc kiểm toán cần truy cập staging, khu vực khách hàng hoặc trang nội bộ được phép kiểm tra. Xác thực phải được cấu hình an toàn và theo nguyên tắc quyền tối thiểu.

### Các phương thức phổ biến

**HTTP Basic Authentication:** crawler gửi username/password theo cơ chế HTTP Basic khi server yêu cầu. Phù hợp với môi trường staging đơn giản, nhưng cần HTTPS và tài khoản riêng.

**Cookie/session authentication:** đăng nhập qua trình duyệt hoặc quy trình được công cụ hỗ trợ, sau đó dùng session cookie để crawl. Session có thể hết hạn hoặc bị vô hiệu hóa.

**Form-based authentication:** crawler gửi thông tin vào form đăng nhập. Cách này dễ bị ảnh hưởng bởi CSRF, CAPTCHA, MFA, redirect và thay đổi giao diện.

**SSO hoặc identity provider:** có thể yêu cầu luồng đăng nhập phức tạp, MFA hoặc thiết bị được quản lý. Không phải crawler nào cũng hỗ trợ.

**IP allowlist hoặc VPN:** server chỉ cho phép nguồn mạng đã phê duyệt. Phải phối hợp với đội hạ tầng và bảo mật.

### Chọn phương thức phù hợp

| Phương thức | Phù hợp | Giới hạn cần kiểm tra |
|---|---|---|
| Basic Auth | Staging hoặc môi trường kiểm thử | HTTPS, quyền tài khoản, phạm vi host |
| Cookie/session | Ứng dụng web có phiên đăng nhập | Session expiry, CSRF, cookie scope |
| Form login | Form đăng nhập đơn giản | MFA, CAPTCHA, token, thay đổi DOM |
| SSO/MFA | Hệ thống doanh nghiệp | Khả năng hỗ trợ của crawler và quy trình phê duyệt |
| IP allowlist/VPN | Hệ thống nội bộ | Quyền mạng, nguồn IP và kiểm soát truy cập |

Không chọn phương thức chỉ vì dễ cấu hình. Cần phù hợp chính sách bảo mật và khả năng kiểm soát của tổ chức.

## 11. Quản lý credential và session an toàn

Thông tin đăng nhập là dữ liệu nhạy cảm. Cấu hình crawler không được làm lộ tài khoản hoặc mở quyền vượt nhu cầu audit.

### Nguyên tắc bảo vệ

- Dùng tài khoản riêng cho crawler, không dùng tài khoản cá nhân của nhân viên.
- Cấp quyền read-only hoặc quyền thấp nhất có thể.
- Giới hạn host và thư mục nếu hệ thống hỗ trợ.
- Dùng HTTPS.
- Lưu credential trong secret store hoặc cơ chế bảo mật của công cụ.
- Không ghi username/password vào URL, spreadsheet hoặc báo cáo.
- Không commit cookie hoặc token vào repository.
- Giới hạn người có quyền xem cấu hình.
- Thiết lập thời hạn và thu hồi sau khi audit.
- Ghi người cấp quyền, mục đích và thời điểm.

### Session lifecycle

Cần kiểm tra:
- Cookie có được gửi đúng hostname/path không?
- Session hết hạn sau bao lâu?
- Crawler có tự đăng nhập lại không?
- CSRF token có thay đổi theo phiên không?
- Redirect sau đăng nhập có về đúng trang không?
- Có trang nào yêu cầu quyền cao hơn không?
- Session có bị giới hạn số request hoặc thiết bị không?

### Dấu hiệu crawl không còn xác thực

- Trang bị chuyển về login.
- Response 401 hoặc 403.
- Crawler chỉ thu thập trang đăng nhập.
- Nội dung có cùng title hoặc body cho nhiều URL.
- Redirect loop giữa trang đích và login.
- Session cookie không được gửi.
- Một phần crawl thành công rồi đột ngột chuyển sang unauthorized.

Nếu session hết hạn, không coi các trang login được crawl là nội dung của website. Đánh dấu phiên crawl không hợp lệ và chạy lại sau khi khôi phục xác thực.

## 12. Kiểm toán staging và môi trường không công khai

Staging thường dùng để kiểm tra thay đổi trước khi phát hành. Cấu hình crawler cần giữ ranh giới rõ giữa staging và production.

### Xác minh môi trường

- Xác nhận hostname và owner.
- Xác nhận staging không chứa dữ liệu khách hàng thật không cần thiết.
- Xác nhận tài khoản có quyền truy cập.
- Xác nhận crawl không thể gửi form, đặt hàng hoặc thay đổi dữ liệu.
- Kiểm tra robots, noindex và cơ chế bảo vệ.
- Ghi rõ kết quả chỉ áp dụng cho staging tại thời điểm audit.

### Staging không nên được index công khai

Biện pháp bảo vệ phù hợp có thể gồm:
- HTTP authentication hoặc access control.
- IP allowlist hoặc VPN.
- Noindex như lớp kiểm soát bổ sung khi phù hợp.
- Không đưa URL staging vào sitemap production.
- Kiểm tra canonical và link không trỏ nhầm sang staging.
- Không để staging được liên kết công khai không cần thiết.

Robots.txt Disallow không phải cơ chế bảo mật. Nếu nội dung staging nhạy cảm, dùng xác thực hoặc kiểm soát truy cập ở tầng máy chủ.

### Không để crawler thực hiện hành động thay đổi trạng thái

Cần loại trừ hoặc vô hiệu hóa:
- Logout links.
- Delete hoặc update actions.
- Add-to-cart nếu có tác động hệ thống.
- Submit form.
- Đặt hàng hoặc thanh toán.
- Trigger gửi email.
- API mutation.
- Các URL thực hiện hành động qua GET không an toàn.

Crawler kiểm toán nên hoạt động ở chế độ đọc. Nếu ứng dụng có hành động thay đổi trạng thái qua GET, cần loại trừ bằng pattern hoặc môi trường thử nghiệm phù hợp.

## 13. Cấu hình JavaScript rendering

Nhiều website dùng JavaScript để tạo nội dung, liên kết, metadata hoặc trạng thái giao diện. Crawler chỉ tải HTML ban đầu có thể không nhìn thấy những gì người dùng thấy sau khi trình duyệt chạy script.

### Hai lớp HTML cần phân biệt

**Raw HTML:** response HTML mà server gửi về trước khi JavaScript chạy.

**Rendered DOM/HTML:** cấu trúc sau khi browser thực thi JavaScript và cập nhật DOM.

So sánh hai lớp giúp tìm:
- Nội dung chỉ xuất hiện sau render.
- Liên kết được tạo bằng JavaScript.
- Title, meta description hoặc canonical bị thay đổi.
- Nội dung bị thiếu do script lỗi.
- Trang phụ thuộc API hoặc dữ liệu client-side.
- Khác biệt giữa trải nghiệm crawler và người dùng.

### Khi nào cần render?

- Nội dung chính không có trong raw HTML.
- Internal links được tạo sau khi chạy script.
- Ứng dụng SPA dùng client-side routing.
- Metadata được cập nhật bằng JavaScript.
- Nội dung sản phẩm hoặc danh mục tải qua API.
- Lazy-loaded content ảnh hưởng tới nội dung quan trọng.
- Cần kiểm tra trải nghiệm sau hydration.

Nếu HTML ban đầu đã chứa đầy đủ nội dung và liên kết, render toàn bộ website có thể không cần thiết.

### Render bằng browser engine

Crawler có thể dùng browser engine headless để:
1. Tải HTML.
2. Nạp CSS và JavaScript.
3. Thực thi script.
4. Gửi API requests.
5. Cập nhật DOM.
6. Chờ điều kiện hoàn tất.
7. Trích xuất rendered HTML, links và metadata.

Các browser session tốn CPU, RAM và thời gian hơn HTTP fetch thông thường. Cần giới hạn số trang render đồng thời.

## 14. Cấu hình thời gian chờ và điều kiện render hoàn tất

Một trang có thể tải HTML nhanh nhưng cần thêm thời gian để lấy dữ liệu API. Nếu crawler chụp DOM quá sớm, nội dung chưa xuất hiện. Nếu chờ mọi network request kết thúc, một số ứng dụng analytics hoặc polling liên tục có thể khiến crawler chờ vô hạn.

### Các kiểu chờ thường gặp

- Navigation/load event.
- DOMContentLoaded.
- Network idle.
- Selector cụ thể xuất hiện.
- JavaScript condition hoặc thời gian chờ cố định.
- Wait after navigation.

### Chọn điều kiện theo ứng dụng

- Dùng DOMContentLoaded khi nội dung chính đã có sớm.
- Dùng selector khi có một phần tử đại diện cho nội dung chính.
- Dùng network idle thận trọng với trang có polling hoặc analytics liên tục.
- Dùng timeout cố định chỉ khi đã kiểm tra thời gian tải thực tế.
- Ghi lại trang timeout và lý do.

Không có một wait condition phù hợp cho mọi trang. Cần thử trên từng template quan trọng.

### Phân biệt timeout và lỗi nội dung

Nếu crawler timeout, có thể:
- Server chậm.
- Script bị lỗi.
- API không phản hồi.
- Trang chờ tài nguyên bên thứ ba.
- Điều kiện wait quá nghiêm ngặt.
- Browser thiếu tài nguyên.
- Trang thật sự có vấn đề.

Kiểm tra browser console, network log và rendered screenshot trước khi kết luận trang bị lỗi.

## 15. Xử lý lazy loading, infinite scroll và nội dung tương tác

Một số nội dung chỉ tải khi người dùng cuộn, bấm nút hoặc thay đổi bộ lọc.

### Lazy loading

Ảnh hoặc nội dung có thể được tải khi phần tử gần viewport. Crawler có thể:
- Cuộn trang theo bước.
- Chờ ảnh tải.
- Kiểm tra thuộc tính src, srcset hoặc data-src.
- So sánh nội dung trước và sau scroll.

Không cần cuộn mọi trang tới cuối nếu mục tiêu không liên quan tới nội dung lazy-loaded. Chọn mẫu trang có vấn đề.

### Infinite scroll

Infinite scroll có thể tạo nội dung liên tục. Cần giới hạn:
- Số lần scroll.
- Số batch được tải.
- Tổng số URL phát hiện.
- Thời gian tối đa.
- Điểm dừng khi nội dung lặp.

Nếu website có pagination URL ổn định, kiểm tra cả liên kết phân trang thay vì dựa hoàn toàn vào scroll.

### Nút bấm và tương tác

Không tự động bấm mọi nút. Một số nút có thể:
- Gửi form.
- Thay đổi trạng thái tài khoản.
- Thêm sản phẩm vào giỏ.
- Xóa hoặc cập nhật dữ liệu.
- Khởi tạo thanh toán.

Chỉ mô phỏng tương tác được phê duyệt và cần thiết cho audit. Ưu tiên thao tác đọc và tránh các hành động có tác động ngoài ý muốn.

## 16. Theo dõi resource loading và lỗi JavaScript

Rendered crawl có thể thất bại do tài nguyên bị chặn, script lỗi hoặc API trả response không hợp lệ.

### Những gì cần ghi

- Console errors.
- Failed network requests.
- JavaScript exceptions.
- Blocked resources.
- API status.
- Mixed content.
- CSP violations.
- Font/image load errors khi có ảnh hưởng.
- Thời gian render.
- DOM size hoặc số lượng node nếu công cụ cung cấp.

### Phân loại lỗi

| Lỗi | Khả năng ảnh hưởng | Kiểm tra |
|---|---|---|
| JS bundle 404 | Không chạy được ứng dụng | URL asset, deploy và cache |
| API 401/403 | Nội dung không tải được | Token, quyền và session |
| API 5xx | Nội dung động bị thiếu | Backend và log |
| CSP block | Script/resource bị chặn | Policy và nguồn tài nguyên |
| Mixed content | Một số tài nguyên không tải | HTTP/HTTPS |
| Timeout | DOM chưa hoàn tất | Wait condition và server latency |
| Third-party script fail | Widget hoặc tracking lỗi | Xác định có ảnh hưởng nội dung chính không |

Không phải console error nào cũng là lỗi SEO nghiêm trọng. Ưu tiên lỗi làm mất nội dung chính, liên kết, metadata, canonical hoặc khả năng truy cập.

### Đối chiếu browser thực tế

Với URL quan trọng:
- Mở trong trình duyệt thông thường.
- Kiểm tra khi chưa đăng nhập và khi có quyền nếu phù hợp.
- So sánh raw HTML với DOM.
- Kiểm tra console và network.
- Chụp screenshot.
- Ghi phiên bản browser và thời điểm kiểm tra.

Điều này giúp phân biệt lỗi crawler với lỗi mà người dùng thực sự gặp.

## 17. Phân biệt nội dung render được với nội dung có thể index

Crawler render được không đồng nghĩa công cụ tìm kiếm chắc chắn index nội dung đó. Rendering là một phần trong quá trình xử lý; indexing còn phụ thuộc chất lượng, canonical, robots, duplicate và nhiều tín hiệu khác.

### Các câu hỏi cần kiểm tra

- Nội dung chính có xuất hiện trong rendered DOM không?
- Nội dung có được tải ổn định hay phụ thuộc tương tác?
- Liên kết có phải thẻ anchor với href có thể khám phá không?
- Title, description và canonical có chính xác không?
- Meta robots có thay đổi sau render không?
- Nội dung có giống giữa raw và rendered không?
- Có API hoặc script yêu cầu cookie không?
- Trang có trả status phù hợp không?

### Liên kết JavaScript

Nếu liên kết chỉ được tạo sau khi bấm nút, crawler tìm kiếm có thể không khám phá như một liên kết thông thường. Với điều hướng quan trọng, nên dùng anchor có href rõ ràng và cấu trúc liên kết có thể crawl.

### Không dùng screenshot làm bằng chứng duy nhất

Screenshot cho biết giao diện hiển thị, nhưng không cho biết đầy đủ:
- DOM structure.
- Anchor href.
- Canonical.
- Robots directives.
- Response headers.
- Status code.
- Nội dung ẩn hoặc duplicate.

Kết hợp screenshot với rendered HTML, network data và response headers.

## 18. Kiểm tra canonical, robots và metadata sau render

Một số website cập nhật metadata bằng JavaScript. Cần biết crawler đang lấy dữ liệu từ HTML gốc hay DOM cuối cùng.

### Trường cần đối chiếu

- HTTP status.
- Title.
- Meta description.
- Meta robots.
- X-Robots-Tag.
- Canonical.
- Hreflang.
- H1 và heading.
- Structured data.
- Internal links.
- Nội dung chính.

### So sánh raw và rendered

Có thể tạo bảng:

| Trường | Raw HTML | Rendered DOM | Kết luận |
|---|---|---|---|
| Title | Giá trị ban đầu | Giá trị sau JS | Có thay đổi không? |
| Canonical | URL gốc | URL cuối | Có xung đột không? |
| Meta robots | Có/không | Có/không | Có bị thay đổi không? |
| H1 | Nội dung server | Nội dung sau render | Nội dung có ổn định không? |
| Main content | Có/thiếu | Có/thiếu | Có phụ thuộc API không? |
| Internal links | Số lượng | Số lượng | Có link được tạo động không? |

Nếu raw và rendered khác nhau, cần xác định phiên bản nào được dùng trong quy trình kiểm tra và kiểm tra bằng URL Inspection hoặc công cụ tìm kiếm phù hợp khi cần.

## 19. Cấu hình crawl cho website thương mại điện tử

E-commerce thường có số lượng URL lớn và nhiều tổ hợp biến thể. Cần phân chia theo template và mục tiêu.

### Các nhóm URL

- Homepage.
- Category.
- Subcategory.
- Product detail.
- Brand pages.
- Faceted navigation.
- Search results.
- Cart và checkout.
- Account.
- Editorial/blog.
- Location hoặc store pages.

### Ưu tiên crawl

Thường ưu tiên:
1. Homepage và category quan trọng.
2. Product pages có traffic hoặc doanh thu.
3. Trang brand và landing page chiến lược.
4. Blog/resource.
5. Các nhóm filter/pagination cần kiểm toán.
6. Khu vực không index như cart, account, checkout được loại hoặc xử lý riêng.

### Xử lý biến thể

Kiểm tra:
- URL biến thể có nội dung khác biệt không?
- Canonical trỏ đúng không?
- Có biến thể cần index riêng không?
- Filter nào tạo trang có nhu cầu tìm kiếm?
- Filter nào chỉ tạo tổ hợp vô ích?
- Sitemap chứa URL chuẩn hay cả URL tham số?
- Internal links có đưa crawler vào crawl trap không?

Không mặc định mọi filter đều phải chặn. Một số landing page theo filter có thể có giá trị tìm kiếm và cần được quản trị riêng.

## 20. Cấu hình crawl cho website đa ngôn ngữ và đa quốc gia

Website nhiều locale cần crawl đủ các phiên bản và kiểm tra mối quan hệ giữa chúng.

### Phạm vi locale

Ghi:
- Domain/subdomain hoặc thư mục locale.
- Ngôn ngữ.
- Khu vực.
- URL mặc định.
- Trang tương đương giữa các locale.
- Các trang chỉ có ở một thị trường.

### Những trường cần kiểm tra

- Hreflang.
- Canonical.
- Language declaration.
- Internal links giữa các locale.
- Redirect theo IP hoặc cookie.
- Sitemap theo locale.
- Nội dung bản địa hóa.
- URL locale bị thiếu hoặc trả sai ngôn ngữ.

### Tránh tự động redirect khi crawl

Nếu website tự chuyển người dùng theo IP, crawler có thể chỉ thấy một locale. Khi cần kiểm tra nhiều phiên bản:
- Dùng URL trực tiếp từng locale.
- Ghi vị trí mạng hoặc cấu hình geo nếu có.
- Kiểm tra cookie và header.
- Tắt tự động redirect chỉ trong môi trường kiểm thử nếu được phép.
- Không giả định một crawl từ một vị trí đại diện cho toàn bộ thị trường.

## 21. Cấu hình crawl cho website lớn theo từng phân đoạn

Với website có hàng trăm nghìn hoặc hàng triệu URL, một crawl toàn bộ có thể quá tốn tài nguyên và khó diễn giải. Chia phân đoạn giúp kiểm soát phạm vi và tìm nguyên nhân cụ thể.

### Các cách phân đoạn

- Theo hostname.
- Theo thư mục.
- Theo template.
- Theo loại trang.
- Theo locale.
- Theo trạng thái hoặc nhóm URL.
- Theo mức độ ưu tiên kinh doanh.
- Theo nguồn phát hiện URL.

### Ví dụ kế hoạch phân đoạn

| Segment | Phạm vi | Mục tiêu |
|---|---|---|
| A | Homepage và category | Điều hướng và indexability |
| B | Product pages | Canonical, nội dung và structured data |
| C | Blog/resource | Nội dung, internal links và metadata |
| D | Filter/pagination | Crawl traps và URL bloat |
| E | Locale | Hreflang và canonical |
| F | Staging sample | Render và regression |

Mỗi segment cần có seed, URL limit, cấu hình auth/render, ngày chạy và tiêu chí hoàn tất riêng.

### Kết hợp full crawl và sample crawl

- Full crawl để hiểu cấu trúc và phát hiện lỗi diện rộng khi khả thi.
- Sample crawl để kiểm tra sâu template hoặc JavaScript.
- List crawl để kiểm tra URL quan trọng từ dữ liệu kinh doanh.
- Log analysis để hiểu crawler tìm kiếm thực tế truy cập URL nào.

Không dùng sample crawl để tuyên bố đã kiểm tra mọi URL. Ghi rõ cách chọn mẫu và phạm vi kết luận.

## 22. Thiết kế pilot trước khi chạy quy mô lớn

Pilot giúp xác minh cấu hình và giảm rủi ro trước khi tăng tải.

### Chọn mẫu đại diện

Mẫu nên bao gồm:
- Homepage.
- Trang danh mục.
- Trang sản phẩm hoặc dịch vụ.
- Bài viết.
- Trang có tham số.
- Trang locale.
- Trang cần đăng nhập nếu được phép.
- Trang có JavaScript nặng.
- Trang có redirect hoặc canonical đặc biệt.

### Các kiểm tra cần đạt

- Crawler vào đúng hostname.
- Không vượt allowlist.
- Robots được xử lý theo chính sách.
- Xác thực hoạt động.
- Không bị chuyển về login.
- Raw và rendered HTML được lưu đúng.
- Canonical, robots và links được trích xuất.
- Không tạo tải bất thường.
- Không submit form hoặc thay đổi dữ liệu.
- Kết quả có thể xuất và đọc lại.

### Tiêu chí dừng pilot

Dừng hoặc điều chỉnh khi:
- Có 429/5xx tăng rõ rệt.
- Crawler vào khu vực ngoài phạm vi.
- Authentication không ổn định.
- Render timeout hàng loạt.
- URL count tăng bất thường.
- Tài nguyên máy chạy cạn.
- Có dấu hiệu tác động tới người dùng thật.

Chỉ tăng quy mô sau khi các điều kiện chính được xác nhận.

## 23. Theo dõi log và phản hồi máy chủ trong khi crawl

Theo dõi server giúp biết crawler đang gây tải ra sao và các request có được xử lý đúng không.

### Các tín hiệu nên theo dõi

- Request rate.
- Response time.
- HTTP status distribution.
- 429, 403, 5xx và timeout.
- Bytes transferred.
- Cache hit/miss nếu có.
- CPU, memory và database load.
- WAF/CDN events.
- Request theo user-agent.
- Request theo path hoặc template.

### Phân biệt phản hồi của origin, CDN và WAF

Crawler có thể nhận:
- Response từ origin.
- Cached response từ CDN.
- Challenge hoặc block từ WAF.
- Rate-limit response.
- Trang lỗi tùy chỉnh nhưng trả status 200.

Kiểm tra header và log phù hợp để xác định lớp nào trả response. Một trang block có status 200 có thể khiến crawler hiểu nhầm là nội dung bình thường nếu chỉ nhìn status code.

### Điều chỉnh khi có lỗi

- Giảm concurrency.
- Tăng delay.
- Giới hạn host hoặc thư mục.
- Loại pattern gây trap.
- Giảm tỷ lệ render.
- Tạm dừng để đội hạ tầng kiểm tra.
- Chạy lại segment nhỏ sau khi khắc phục.

Không cố vượt cơ chế bảo vệ. Nếu website yêu cầu giới hạn, cần phối hợp để có cửa sổ crawl được phê duyệt.

## 24. Kiểm tra dữ liệu đầu ra và độ đầy đủ của crawl

Crawl hoàn tất về mặt kỹ thuật không có nghĩa dữ liệu đã đầy đủ hoặc chính xác.

### Các kiểm tra đầu ra

- Tổng URL discovered, crawled và excluded.
- URL theo status code.
- URL theo content type.
- URL theo depth.
- URL theo thư mục và hostname.
- Số redirect và redirect chain.
- Canonical target.
- Robots directives.
- Raw/rendered differences.
- Internal links.
- URL lỗi render.
- URL lỗi xác thực.
- URL bị giới hạn bởi URL cap hoặc time cap.

### Phân loại URL chưa crawl

- Excluded by scope.
- Blocked by robots.
- Duplicate/normalized.
- URL limit reached.
- Crawl depth limit.
- Authentication failure.
- Timeout.
- Server error.
- Redirect limit.
- Unsupported content type.

Không gộp mọi URL chưa crawl vào một nhóm “not found”. Mỗi nguyên nhân dẫn tới hành động khác nhau.

### Đối chiếu với nguồn khác

So sánh với:
- Sitemap.
- CMS inventory.
- Analytics landing pages.
- Search Console pages.
- Server logs.
- Danh sách URL từ hệ thống sản phẩm.

Chênh lệch giúp phát hiện orphan candidates, URL không còn liên kết, sitemap lỗi hoặc crawl scope chưa đầy đủ.

## 25. Hồ sơ cấu hình crawler có thể tái sử dụng

Lưu cấu hình theo mục tiêu để các lần audit có thể so sánh. Không chỉ ghi một ảnh chụp giao diện hoặc tên profile.

### Các trường cấu hình cần lưu

| Nhóm | Trường |
|---|---|
| Nhận diện | Crawl ID, tên profile, owner, ngày |
| Mục tiêu | Audit type, câu hỏi kiểm toán |
| Scope | Domain, hostname, path, include/exclude |
| Discovery | Seed URLs, sitemap, crawl mode |
| Limits | Max URLs, depth, time, response size |
| Speed | Concurrency, delay, rate cap |
| Robots | User-agent, robots handling |
| Auth | Method, credential reference, expiry, scope |
| Rendering | Engine, wait condition, timeout, resource rules |
| Parameters | Keep/remove rules, facet limits |
| Output | Raw HTML, rendered DOM, headers, logs, exports |
| Safety | Read-only mode, excluded actions, approval |
| Results | URLs crawled, excluded, errors, completion status |

Không lưu password, cookie hoặc token trực tiếp trong hồ sơ cấu hình. Chỉ lưu tham chiếu tới secret store hoặc hệ thống quản lý thông tin xác thực.

### Ví dụ cấu hình khái quát

Đoạn dưới đây là schema minh họa để mô tả quyết định cấu hình, không phải file cấu hình chạy trực tiếp cho một sản phẩm crawler cụ thể.

~~~yaml
crawl_profile:
  name: technical-audit-sample
  target:
    start_urls:
      - https://www.example.test/
    allowed_hosts:
      - www.example.test
    include_paths:
      - /
    exclude_patterns:
      - /cart/
      - /checkout/
      - /account/
      - /search?
  discovery:
    mode: spider_and_sitemap
    max_urls: 20000
    max_depth: 8
  request:
    user_agent: approved-audit-crawler
    concurrency: 2
    delay_ms: 1000
    respect_robots: true
  authentication:
    enabled: false
    secret_reference: null
  rendering:
    mode: sample
    max_concurrent_browsers: 1
    wait_condition: domcontentloaded
    timeout_seconds: 20
  safety:
    read_only: true
    submit_forms: false
    follow_logout_links: false
  output:
    save_raw_html: true
    save_rendered_dom: true
    save_response_headers: true
    save_errors: true
~~~

Các giá trị là ví dụ khởi đầu. Cần điều chỉnh theo hạ tầng, crawler, phạm vi và phê duyệt thực tế. Đặc biệt, concurrency 2 và delay 1000 ms không phải ngưỡng an toàn chung cho mọi máy chủ.

## 26. Chẩn đoán lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Chỉ crawl được homepage | Internal links không được phát hiện, scope sai hoặc JS chưa render | Kiểm tra HTML, rendered DOM và allowlist |
| URL count tăng vô hạn | Search/filter/calendar trap | Xem pattern URL và nguồn discovery |
| Mọi trang trả 401/403 | Auth sai hoặc thiếu quyền | Kiểm tra session, cookie và account |
| Crawl bắt đầu tốt rồi chuyển về login | Session hết hạn | Kiểm tra expiry và refresh flow |
| Nội dung chính trống | JS/API chưa hoàn tất hoặc API bị chặn | Xem console, network và wait condition |
| Raw có nội dung, rendered mất nội dung | Script lỗi hoặc render condition sai | So sánh DOM, console và API |
| Canonical khác giữa raw và rendered | JavaScript thay metadata | Kiểm tra template và logic hydration |
| Nhiều trang timeout | Browser concurrency cao hoặc wait quá lâu | Giảm render parallelism, đổi wait condition |
| Nhiều 429/503 | Crawl rate quá cao hoặc server giới hạn | Giảm tốc và phối hợp hạ tầng |
| Sitemap có nhiều URL nhưng crawl không thấy | URL ngoài scope, orphan hoặc robots | Đối chiếu từng nguyên nhân |
| Trang block trả 200 | WAF/challenge hoặc error template | Kiểm tra body, header và log |
| Thiếu một locale | Redirect theo IP/cookie hoặc scope không đủ | Crawl URL locale trực tiếp |
| Link nội bộ thiếu sau render | Link được tạo qua script hoặc tương tác | Kiểm tra anchor và rendered DOM |
| Kết quả thay đổi giữa các lần chạy | Session, cache, dữ liệu động hoặc config khác | So sánh profile, timestamp và môi trường |

### Trình tự điều tra

1. Xác nhận crawl scope và seed.
2. Kiểm tra response trực tiếp của URL đại diện.
3. Kiểm tra robots và redirect.
4. Kiểm tra authentication.
5. So sánh raw HTML và rendered DOM.
6. Xem console/network và server logs.
7. Kiểm tra URL patterns và giới hạn.
8. Chạy lại một mẫu nhỏ sau khi sửa.

Không thay nhiều tham số cùng lúc vì sẽ khó xác định yếu tố nào đã giải quyết vấn đề.

## 27. Checklist trước, trong và sau khi crawl

### Trước khi chạy

- [ ] Mục tiêu kiểm toán đã rõ.
- [ ] Đã xác định domain, hostname, protocol và path.
- [ ] Đã xác nhận quyền được phép crawl.
- [ ] Đã lập allowlist và denylist.
- [ ] Đã chọn spider, list, sitemap hoặc segmented crawl.
- [ ] Đã ước tính số URL và request tài nguyên.
- [ ] Đã đặt URL limit, depth và time limit.
- [ ] Đã chọn user-agent và cách xử lý robots.
- [ ] Đã chuẩn bị credential an toàn nếu cần.
- [ ] Đã chọn HTML hay JavaScript rendering.
- [ ] Đã xác định read-only và loại trừ hành động thay đổi trạng thái.
- [ ] Đã chạy pilot trên URL đại diện.

### Trong khi chạy

- [ ] Theo dõi request rate và response time.
- [ ] Theo dõi 429, 403, 5xx và timeout.
- [ ] Xác nhận crawler ở đúng scope.
- [ ] Kiểm tra session không hết hạn.
- [ ] Theo dõi URL count và crawl traps.
- [ ] Theo dõi RAM, CPU và browser processes.
- [ ] Dừng nếu có dấu hiệu ảnh hưởng dịch vụ.
- [ ] Ghi lại thay đổi cấu hình trong phiên.

### Sau khi chạy

- [ ] Ghi tổng URL discovered, crawled và excluded.
- [ ] Phân loại lý do URL không được crawl.
- [ ] Kiểm tra status, canonical và robots directives.
- [ ] So sánh raw và rendered cho mẫu phù hợp.
- [ ] Kiểm tra lỗi JS, API và tài nguyên.
- [ ] Đối chiếu sitemap, CMS, analytics và log.
- [ ] Ghi giới hạn crawl và phần chưa bao phủ.
- [ ] Lưu cấu hình, timestamp và snapshot.
- [ ] Xóa hoặc thu hồi credential/session khi hết nhu cầu.
- [ ] Chỉ đưa ra kết luận trong phạm vi dữ liệu đã kiểm tra.

## 28. Ví dụ thực hành: website thương mại điện tử có 120.000 URL

Một website bán hàng có khoảng 120.000 URL trong sitemap, nhiều bộ lọc và một số thành phần nội dung được tải bằng JavaScript. Nhóm SEO cần kiểm tra indexability, canonical, nội dung sản phẩm và khả năng khám phá danh mục.

### Dữ kiện

- 120.000 URL trong sitemap.
- 70.000 URL sản phẩm và danh mục theo CMS.
- Có URL filter theo giá, thương hiệu và màu sắc.
- Nội dung sản phẩm chính có trong raw HTML, nhưng một số khối đánh giá và đề xuất được tải qua API.
- Staging được bảo vệ bằng Basic Auth.
- Production có CDN và WAF.
- Nhóm được phép crawl production trong cửa sổ bảo trì đã thống nhất.
- Nhóm được phép crawl staging bằng tài khoản riêng chỉ đọc.

### Kế hoạch cấu hình

**Phân đoạn 1: HTML inventory**
- Crawl homepage, danh mục và URL sản phẩm theo sitemap.
- Dùng spider và sitemap.
- Giới hạn URL theo nhóm.
- Không render toàn bộ.
- Theo dõi canonical, robots, status và internal links.

**Phân đoạn 2: Filter và pagination**
- Lấy mẫu các tổ hợp filter.
- Giới hạn số tổ hợp và depth.
- Kiểm tra URL tham số có canonical và indexability đúng.
- Loại search nội bộ và URL session khỏi phạm vi.

**Phân đoạn 3: JavaScript**
- Chọn mẫu sản phẩm và danh mục.
- Render để kiểm tra review, recommendation và link động.
- Chờ selector nội dung cần kiểm tra.
- Ghi console và API errors.

**Phân đoạn 4: Staging**
- Dùng Basic Auth qua HTTPS.
- Dùng tài khoản read-only.
- Giới hạn hostname staging.
- Không submit form hoặc thực hiện giao dịch.
- Xóa session sau khi hoàn tất.

### Ví dụ ước tính tải

Giả sử pilot cho thấy tốc độ thực tế an toàn được đội hạ tầng chấp thuận là 1,5 HTML URL/giây. Nếu cần crawl 70.000 URL sản phẩm và danh mục:

\[
T = \frac{70,000}{1.5} \approx 46,667\ seconds
\]

Tương đương khoảng 13 giờ nếu chạy liên tục và không tính thời gian nghỉ, retry hoặc xử lý. Nếu phải render 5.000 URL mẫu, lập lịch riêng vì mỗi trang render tạo thêm request tài nguyên và tiêu tốn CPU/RAM.

Đây là ước tính lập kế hoạch, không phải cam kết thời gian. Nhóm cần theo dõi tải và dừng nếu điều kiện server thay đổi.

### Tiêu chí hoàn tất

- URL quan trọng được crawl trong đúng scope.
- Không có crawl trap không kiểm soát.
- Các URL bị loại có lý do.
- Canonical và robots được thu thập.
- Rendered sample có nội dung cần kiểm tra.
- Không có dấu hiệu ảnh hưởng production.
- Dữ liệu được đối chiếu với sitemap và CMS.
- Các giới hạn còn lại được ghi trong báo cáo.

## 29. Ví dụ thực hành: website JavaScript có khu vực đăng nhập

Một nền tảng nội dung dùng SPA. Bài viết được tải từ API sau khi ứng dụng khởi tạo. Một số bài chỉ dành cho thành viên đã đăng nhập. Nhóm SEO được phép kiểm tra các trang public và một tài khoản test có quyền đọc.

### Phân loại khu vực

- Public pages: được crawl không cần auth.
- Member preview: chỉ kiểm tra bằng tài khoản test được cấp.
- Account settings: ngoài phạm vi.
- Billing và checkout: ngoài phạm vi.
- Admin: ngoài phạm vi.

### Cấu hình

- Dùng raw HTML crawl trước để kiểm tra shell của ứng dụng.
- Render các URL public đại diện.
- Chọn selector cho tiêu đề và nội dung bài.
- Kiểm tra API response và console.
- Dùng session test có quyền read-only cho member preview.
- Giới hạn host/path và thời gian phiên.
- Không truy cập account settings, billing hoặc admin.
- Không bấm nút mua, đăng ký hoặc thay đổi dữ liệu.

### Cách diễn giải

Nếu raw HTML chỉ chứa application shell nhưng rendered DOM có nội dung, cần xác định nội dung được tải ổn định và có thể khám phá. Nếu crawler thấy nội dung đăng nhập thay cho bài viết, kiểm tra session trước khi kết luận trang không có nội dung. Nếu nội dung chỉ xuất hiện sau một thao tác không tự động xảy ra, cần đánh giá lại trải nghiệm khám phá và cấu trúc liên kết.

## 30. Kết luận và nguyên tắc vận hành

Cấu hình crawler phải phù hợp với mục tiêu kiểm toán, quy mô website, cấu trúc URL, hạ tầng, quyền truy cập và mức phụ thuộc JavaScript. Hãy xác định scope và quyền crawl trước, ước tính URL cùng request tài nguyên, đặt giới hạn depth, URL, thời gian và concurrency, rồi chạy pilot trên các template đại diện. Với website lớn, chia segment và ghi rõ phần chưa bao phủ; với website có đăng nhập, dùng credential riêng, quyền tối thiểu và session có thời hạn; với website JavaScript, so sánh raw HTML và rendered DOM, chọn điều kiện chờ theo nội dung thực tế.

Trong suốt phiên crawl, theo dõi response time, status code, rate limit, server load, URL count và lỗi render. Dừng khi có dấu hiệu ảnh hưởng dịch vụ hoặc crawler vượt phạm vi. Sau khi chạy, phân loại URL bị loại, kiểm tra canonical, robots, metadata và liên kết, đối chiếu với sitemap, CMS, analytics và log. Lưu profile, raw output, thời điểm và giới hạn để có thể tái lập kết quả. Một cuộc crawl tốt không phải cuộc crawl gửi nhiều request nhất, mà là cuộc crawl thu thập đúng dữ liệu cần thiết với tải có kiểm soát và kết luận nằm trong phạm vi đã xác minh.
