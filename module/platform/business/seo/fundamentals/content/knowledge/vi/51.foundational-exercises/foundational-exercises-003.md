# Audit crawl, index, canonical và JavaScript cho website thực tế

Một website có thể có hàng nghìn URL nhưng chỉ một phần trong số đó cần được công cụ tìm kiếm thu thập và lập chỉ mục. Crawler có thể gặp URL trùng do tham số, trang quan trọng bị chặn, canonical trỏ sai, sitemap chứa URL không phù hợp hoặc nội dung chính chỉ xuất hiện sau khi JavaScript chạy. Những vấn đề này thường không thể phát hiện bằng cách mở vài trang trên trình duyệt.

Bài thực hành này hướng dẫn người học thực hiện một đợt technical SEO audit có thể kiểm chứng trên website đang vận hành. Bạn sẽ xác định phạm vi, thu thập dữ liệu crawl, đối chiếu Search Console và sitemap, kiểm tra robots directives, HTTP status, canonical, internal links, rendered HTML và các phụ thuộc JavaScript. Sau đó, bạn phân loại phát hiện, đánh giá ảnh hưởng, chọn ưu tiên sửa và viết báo cáo có bằng chứng.

Mục tiêu không phải tạo một danh sách thật dài các cảnh báo từ công cụ. Một audit tốt phải trả lời được bốn câu hỏi: URL quan trọng có thể được khám phá không; crawler có thể truy cập và render nội dung cần thiết không; hệ thống có chỉ ra đúng URL đại diện không; và dữ liệu thực tế cho thấy Google đang xử lý các URL đó như thế nào.

## 1. Vai trò của technical SEO audit

Technical SEO audit là quá trình kiểm tra có hệ thống các điều kiện kỹ thuật ảnh hưởng đến việc công cụ tìm kiếm khám phá, truy cập, hiểu và lựa chọn URL. Kết quả audit cần nối lỗi kỹ thuật với trang quan trọng và tác động có thể xảy ra.

Một audit crawl/index/canonical/JavaScript không chỉ hỏi “có lỗi không?” mà còn cần xác định:

- URL hoặc nhóm template nào bị ảnh hưởng?
- Lỗi xảy ra ở raw response, rendered DOM, cấu hình server hay dữ liệu CMS?
- Có bao nhiêu URL và trang Tier 1 bị tác động?
- Google đã báo trạng thái gì cho các URL mẫu?
- Bằng chứng nào xác nhận giả thuyết?
- Cách sửa nào phù hợp và rủi ro triển khai là gì?
- Làm thế nào để xác nhận lỗi đã được khắc phục?

### Phạm vi bài thực hành

Bài tập tập trung vào crawlability, indexability, indexing, HTTP status, robots.txt, meta robots, X-Robots-Tag, sitemap, canonical, internal links và JavaScript rendering. Những chủ đề khác như backlink, content quality hoặc Core Web Vitals có thể xuất hiện như yếu tố liên quan nhưng không phải trọng tâm chính.


## 2. Nguyên tắc làm audit có trách nhiệm

Trước khi thu thập dữ liệu, thống nhất các nguyên tắc:

1. Chỉ kiểm tra website mà bạn có quyền truy cập hoặc được phép crawl.
2. Bắt đầu với phạm vi nhỏ, giới hạn tốc độ và mở rộng khi an toàn.
3. Không gửi biểu mẫu, tạo tài khoản, đặt hàng hoặc thay đổi dữ liệu thật.
4. Không dò quét bảo mật hoặc cố vượt qua cơ chế xác thực.
5. Ẩn dữ liệu cá nhân, token, cookie và thông tin nhạy cảm trong báo cáo.
6. Lưu cấu hình, thời điểm và nguồn dữ liệu để tái hiện kết quả.
7. Phân biệt quan sát, giả thuyết và kết luận.

### Ba mức độ bằng chứng

- Quan sát: crawler trả về status 200, canonical đang trỏ đến URL A.
- Giả thuyết: rule canonical của template có thể khiến biến thể màu bị gộp sai.
- Kết luận có kiểm chứng: nhiều URL cùng template, kiểm tra HTML và URL Inspection đều cho thấy canonical sai theo cùng một quy tắc.

Không nâng một quan sát đơn lẻ thành kết luận toàn website.


## 3. Xác định website và câu hỏi audit

Chọn một website thật mà bạn có quyền kiểm tra. Ghi rõ loại hình và mục tiêu kinh doanh.

### Hồ sơ website

~~~text
Domain:
Business model:
Primary market:
Languages:
Important page types:
Estimated URL count:
CMS / frontend:
JavaScript framework (if known):
Search Console access: Yes / No
Server log access: Yes / No
Audit date and timezone:
Auditor:
Permission / scope owner:
~~~

### Chuyển mục tiêu kinh doanh thành câu hỏi kỹ thuật

Ví dụ:

- Nếu trang sản phẩm là nguồn doanh thu chính, URL sản phẩm có được crawl và index phù hợp không?
- Nếu trang ngành tạo lead B2B, có internal links dẫn đến trang đó không?
- Nếu danh mục dùng bộ lọc, các URL tham số có tạo crawl waste hoặc canonical sai không?
- Nếu frontend render bằng JavaScript, nội dung và link quan trọng có xuất hiện trong HTML/rendered DOM không?
- Nếu vừa migration, sitemap và canonical có trỏ đến URL mới không?

Chọn tối đa vài câu hỏi trọng tâm cho mỗi đợt audit. Điều này giúp kết quả tập trung và có thể hành động.


## 4. Xác định phạm vi và loại trừ URL

Ghi rõ domain, protocol, host chuẩn, subdomain, ngôn ngữ, thiết bị, loại trang và khoảng thời gian dữ liệu. Nếu website có staging, account, checkout hoặc khu vực riêng tư, ghi rõ chúng có nằm trong phạm vi không.

### Xác định URL cần audit

- Trang chủ và landing page chính.
- Trang danh mục/hub.
- Trang sản phẩm hoặc dịch vụ.
- Bài viết/tài liệu.
- Trang ngành/giải pháp/tích hợp.
- Trang địa điểm.
- Trang phân trang.
- URL có query parameters.
- Phiên bản ngôn ngữ/thị trường.

### Không crawl vô hạn

Website có thể tạo vô số URL qua filter, sort, calendar, session hoặc tìm kiếm nội bộ. Xác định quy tắc giới hạn crawl, độ sâu và pattern tham số trước khi chạy. Không để crawler tự theo mọi tổ hợp tham số không giới hạn.


## 5. Lập inventory và phân tầng URL

Lập inventory trước khi diễn giải lỗi. Mỗi URL cần có loại trang, trạng thái xuất bản, giá trị kinh doanh, URL canonical mong muốn và nguồn phát hiện.

### Phân tầng

| Tier | Vai trò | Ví dụ |
|---|---|---|
| Tier 1 | Tác động trực tiếp đến lead/doanh thu | Trang dịch vụ, sản phẩm chủ lực, pricing |
| Tier 2 | Hỗ trợ khám phá và đánh giá | Danh mục, ngành, giải pháp, bài chuyên sâu |
| Tier 3 | Trang phụ hoặc chức năng | Filter không index, search nội bộ, tài khoản |

Tier là cách quản trị ưu tiên của nhóm audit, không phải tín hiệu xếp hạng.

### Mẫu URL inventory

| URL | Page type | Tier | Source | Expected index? | Canonical target |
|---|---|---:|---|---|---|
| / | Homepage | 1 | Navigation | Yes | / |
| /dich-vu/seo/ | Service | 1 | Sitemap | Yes | Same URL |
| /giai-phap/crawl-audit/ | Solution | 2 | Internal link | Yes | Same URL |
| /search?q=seo | Internal search | 3 | Crawl | Usually no | Policy-defined |

Điền dữ liệu thật của website được chọn. Nếu chưa biết canonical target hoặc index policy, đánh dấu “cần xác minh” thay vì tự đoán.


## 6. Phân biệt crawlability, indexability và indexing

Ba khái niệm này liên quan nhưng không đồng nghĩa.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ tín hiệu |
|---|---|---|
| Crawlability | Crawler có thể tìm và truy cập URL không? | Internal links, robots.txt, HTTP response |
| Indexability | URL có đủ điều kiện và không bị directive loại khỏi index không? | noindex, canonical, nội dung, status |
| Indexing | Công cụ tìm kiếm có thực sự đưa URL vào index không? | Search Console, kết quả tìm kiếm, URL Inspection |

URL trả về HTTP 200 không có nghĩa URL đã được index. URL có thể crawl được nhưng bị noindex, được xem là bản sao, không đủ giá trị hoặc chưa được chọn vào index. Ngược lại, URL có thể đang xuất hiện trong index dù hiện tại không còn được liên kết nội bộ tốt; điều đó không có nghĩa cấu trúc hiện tại là lành mạnh.

Một audit phải ghi riêng từng trạng thái. Không kết luận “lỗi index” chỉ từ việc crawler không truy cập được, và không kết luận “đã index” chỉ vì URL có trong sitemap.


## 7. Thiết kế quy trình thu thập bằng chứng

Audit có thể tái hiện cần ghi rõ nguồn của từng phát hiện.

| Nguồn | Dữ liệu cần lấy | Giới hạn |
|---|---|---|
| Crawler | URL, status, indexability, canonical, title, H1, links, directives | Chỉ thấy URL crawler khám phá được hoặc được nạp vào |
| Sitemap | URL khai báo, lastmod, sitemap index | Không chứng minh URL đã được crawl/index |
| robots.txt | Allow/disallow theo user-agent | Không phải công cụ bảo đảm URL biến mất khỏi index |
| Search Console | Page indexing, sitemap processing, query/page performance | Có độ trễ và giới hạn dữ liệu |
| URL Inspection | Trạng thái URL cụ thể và live test | Không đại diện cho toàn bộ website |
| Browser/DevTools | HTML ban đầu, DOM sau render, console, network | Một lần render có thể khác theo thiết bị, cookie hoặc thời điểm |
| HTTP headers | Status, redirect, X-Robots-Tag, content type | Cần kiểm tra chuỗi redirect và response cuối |
| Server logs (nếu được cấp) | Request của Googlebot và response | Cần xác minh bot thật, không chỉ dựa vào user-agent giả |

### Ghi metadata cho mỗi lần thu thập

Ghi ngày giờ, timezone, crawler/user-agent, cấu hình render, giới hạn tốc độ, nguồn URL đầu vào, số URL được crawl và số URL lỗi. Nếu chạy lại sau khi sửa, dùng cấu hình tương đương để so sánh.

### Không nhầm dữ liệu crawler với dữ liệu Google

Crawler SEO mô phỏng cách truy cập theo cấu hình của nó. Kết quả crawler là bằng chứng hữu ích về website, nhưng không thay thế trạng thái Google đã thu thập, render hoặc lập chỉ mục.


## 8. Chạy crawl an toàn và có thể tái hiện

### Cấu hình ban đầu

1. Bắt đầu từ canonical host và URL trang chủ.
2. Chọn user-agent phù hợp với mục đích kiểm tra.
3. Giới hạn tốc độ và số luồng theo khả năng website.
4. Không crawl khu vực đăng nhập, checkout hoặc endpoint tạo dữ liệu.
5. Bật lưu response code, redirect, canonical, robots, links và page title.
6. Ghi lại cấu hình JavaScript rendering nếu dùng.
7. Chạy một crawl nhỏ trước khi mở rộng.

### Crawl theo nhiều nguồn

Thực hiện ít nhất hai góc nhìn:

- Crawl từ internal links để hiểu crawler có thể khám phá gì từ website.
- Crawl từ danh sách URL lấy từ sitemap, Search Console hoặc inventory được cung cấp để kiểm tra URL không có đường dẫn nội bộ.

So sánh hai tập dữ liệu sẽ giúp tìm orphan pages: URL tồn tại trong sitemap hoặc dữ liệu khác nhưng không được khám phá qua liên kết nội bộ.

### Crawl không gây ảnh hưởng

Không chạy nhiều crawler đồng thời trên production nếu chưa được cho phép. Nếu website có dấu hiệu chậm, tăng lỗi 5xx hoặc cảnh báo từ đội vận hành, dừng crawl và báo người quản lý. Không bỏ qua rate limit hoặc cơ chế bảo vệ hệ thống.


## 9. Kiểm tra HTTP status và redirect

HTTP status là lớp đầu tiên cần kiểm tra vì nó ảnh hưởng trực tiếp đến cách crawler xử lý URL.

| Trạng thái | Ý nghĩa phổ biến trong audit |
|---|---|
| 200 | Server trả nội dung; vẫn cần kiểm tra chất lượng và indexability |
| 301/308 | Redirect vĩnh viễn; kiểm tra đích và chuỗi |
| 302/307 | Redirect tạm thời; xác minh có đúng ý định không |
| 404 | Không tìm thấy tài nguyên |
| 410 | Tài nguyên đã bị gỡ bỏ có chủ đích |
| 401/403 | Cần xác thực hoặc bị từ chối |
| 429 | Bị giới hạn request |
| 5xx | Lỗi máy chủ |

### Những điều cần phát hiện

- Redirect chain hoặc loop.
- Redirect đến trang chủ không liên quan.
- Internal link trỏ đến URL redirect hoặc 404.
- Trang quan trọng trả 5xx theo thời điểm.
- Soft 404: response 200 nhưng nội dung thể hiện trang không tồn tại hoặc không có giá trị.
- HTTP và HTTPS hoặc www/non-www không hội tụ về host chuẩn.

### Kiểm tra chuỗi redirect

Ghi URL ban đầu, từng hop, status, URL cuối và số lần chuyển hướng. Cập nhật internal links để trỏ trực tiếp đến URL đích cuối cùng khi phù hợp. Không thay đổi redirect chỉ dựa vào số lượng; cần giữ đúng ý định người dùng và quan hệ nội dung.

Ví dụ kiểm tra header:

~~~bash
curl -I -L --max-redirs 10 https://example.com/duong-dan/
~~~

Lệnh trên chỉ là ví dụ đọc header và theo redirect. Thay domain bằng website được phép kiểm tra; không dùng lệnh tải lặp hoặc kiểm thử tải trên production.


## 10. Kiểm tra robots.txt

robots.txt là quy tắc crawl ở cấp host. Nó không phải cơ chế bảo mật và không bảo đảm URL bị loại khỏi index.

### Câu hỏi audit

- File có truy cập được tại /robots.txt không?
- Có rule theo user-agent cụ thể không?
- Có Disallow bao phủ thư mục hoặc pattern quan trọng không?
- Có quy tắc xung đột giữa Allow và Disallow không?
- Sitemap được khai báo có đúng URL không?
- Rule có vô tình chặn CSS, JavaScript hoặc tài nguyên cần cho render không?
- Staging hoặc khu vực riêng tư có được bảo vệ đúng cách không?

### Phân biệt robots.txt và noindex

Nếu URL bị chặn crawl, crawler có thể không đọc được meta robots hoặc X-Robots-Tag trên URL đó. Vì vậy, không dùng Disallow như cách thay thế noindex khi mục tiêu là để crawler đọc directive loại URL khỏi index. Ngược lại, noindex cần URL có thể được crawl để công cụ tìm kiếm nhìn thấy directive.

### Đọc rule theo ngữ cảnh

Một rule Disallow cho đường dẫn search có thể nhằm giảm crawl các trang kết quả tìm kiếm nội bộ. Nhưng nếu cấu trúc URL của nội dung quan trọng cũng nằm dưới pattern đó, rule có thể chặn nhầm. Luôn đối chiếu pattern với URL thật.

### Ví dụ

~~~text
User-agent: *
Disallow: /cart/
Disallow: /account/
Allow: /

Sitemap: https://example.com/sitemap.xml
~~~

Đây chỉ là ví dụ minh họa. Mỗi website cần rule dựa trên kiến trúc URL và chính sách truy cập riêng.


## 11. Kiểm tra meta robots và X-Robots-Tag

Directive indexability có thể được gửi trong HTML hoặc HTTP header.

### Meta robots

Ví dụ:

~~~html
<meta name="robots" content="noindex, follow">
~~~

Kiểm tra directive trong HTML response và rendered DOM. Nếu website có nhiều template, so sánh trang cùng loại để tìm lỗi áp dụng nhầm toàn bộ nhóm.

### X-Robots-Tag

Server có thể trả directive trong HTTP response header, ví dụ:

~~~text
X-Robots-Tag: noindex
~~~

Directive này có thể áp dụng cho HTML hoặc tài nguyên không phải HTML. Cần kiểm tra response cuối sau redirect, không chỉ request URL đầu tiên.

### Phát hiện xung đột

- Meta robots nói index nhưng header nói noindex.
- Template mặc định chèn noindex trên trang production.
- Trang preview bị index do thiếu kiểm soát.
- Directive khác nhau giữa HTML ban đầu và HTML render.
- Header trên CDN khác với origin.

Ghi rõ nguồn directive, URL, thời điểm, status và template. Không chỉ chụp một dòng HTML mà bỏ qua response headers.


## 12. Kiểm tra XML sitemap

Sitemap giúp khai báo URL mà chủ website muốn công cụ tìm kiếm khám phá. Sitemap không bảo đảm URL được crawl hoặc index.

### Kiểm tra cấu trúc

- Sitemap index có trỏ đến sitemap con hợp lệ không?
- XML parse được và trả content type phù hợp không?
- URL có dùng đúng host, protocol và encoding không?
- Sitemap có chứa URL redirect, 404, noindex hoặc canonical sang URL khác không?
- Có URL tham số hoặc trang tìm kiếm nội bộ không?
- lastmod có phản ánh thay đổi đáng kể hay bị cập nhật hàng loạt giả tạo?
- Sitemap có vượt giới hạn số URL hoặc kích thước theo chuẩn không?

### So sánh sitemap với indexability

Mỗi URL trong sitemap nên là URL canonical, có thể crawl và phù hợp để index. Nếu sitemap chứa nhiều URL không đủ điều kiện, đó là tín hiệu cấu hình hoặc workflow xuất bản cần sửa.

### Phân nhóm sitemap

Website lớn có thể tách sitemap theo loại trang, ngôn ngữ hoặc nhóm nội dung. Cách chia giúp phát hiện nhóm URL có vấn đề và theo dõi thay đổi theo cohort.

### Không nhầm submitted với indexed

Số URL gửi trong sitemap và số URL được index là hai số khác nhau. Đối chiếu Search Console để tìm nhóm URL không được index và điều tra nguyên nhân theo template, canonical, nội dung và khả năng crawl.

 

## 13. Kiểm tra JavaScript rendering

Website dùng JavaScript có thể tạo nội dung, liên kết, metadata hoặc structured data sau khi trình duyệt chạy mã. Cần kiểm tra cả HTML ban đầu và kết quả sau render để hiểu crawler có thể tiếp cận nội dung như thế nào.

### Hai trạng thái cần so sánh

- Raw HTML: response HTML nhận trực tiếp từ server/CDN.
- Rendered HTML/DOM: DOM sau khi JavaScript chạy trong môi trường trình duyệt hoặc công cụ render.

So sánh title, meta description, canonical, robots, H1, nội dung chính, internal links, ảnh và structured data. Ghi nhận phần nào chỉ xuất hiện sau render và phần nào biến mất hoặc thay đổi.

### Các lỗi thường gặp

- Nội dung chính chỉ tải sau thao tác click hoặc scroll mà không có cơ chế khám phá phù hợp.
- API lỗi hoặc chậm khiến trang render rỗng.
- JavaScript exception ngăn component chính hiển thị.
- Canonical hoặc robots bị thay đổi sau render.
- Link được tạo bằng event handler nhưng không có URL trong thuộc tính `href`.
- Hydration thay nội dung hoặc metadata sai.
- Consent banner hoặc personalization che nội dung quan trọng.
- Bot hoặc môi trường render nhận dữ liệu khác người dùng.

### Kiểm tra bằng DevTools

1. Mở URL ở cửa sổ ẩn danh hoặc trạng thái sạch phù hợp.
2. Xem View Source để lấy HTML ban đầu.
3. Mở tab Elements để kiểm tra DOM sau render.
4. Xem Console để tìm lỗi JavaScript.
5. Xem Network để kiểm tra request API, status và thời gian.
6. Tắt JavaScript tạm thời để quan sát nội dung phụ thuộc client-side.
7. Thử viewport mobile và desktop.
8. Ghi lại khác biệt có ảnh hưởng đến nội dung hoặc khả năng crawl.

Tắt JavaScript trong trình duyệt là phép thử chẩn đoán, không mô phỏng hoàn toàn cách Google xử lý trang.

### Dùng URL Inspection

Trong Search Console, kiểm tra indexed version và chạy live test cho một số URL đại diện. So sánh HTML/rendered screenshot và thông tin được công cụ cung cấp. Live test cho biết trạng thái kiểm tra tại thời điểm chạy; nó không đồng nghĩa URL đã được index.

### Google có thể render JavaScript

Không nên kết luận mọi nội dung JavaScript đều không thể SEO. Google có thể crawl và render JavaScript, nhưng rendering có thể diễn ra sau và phụ thuộc tài nguyên, API, trạng thái truy cập cùng giới hạn xử lý. Với nội dung quan trọng, ưu tiên server-side rendering hoặc prerender nếu phù hợp, đồng thời đảm bảo kết quả cuối cùng vẫn đúng.


## 14. Kiểm tra link và điều hướng do JavaScript tạo

Liên kết điều hướng nên được biểu diễn bằng HTML có URL thực.

Ví dụ phù hợp:

~~~html
<a href="/giai-phap/quan-ly-ticket/">Giải pháp quản lý ticket</a>
~~~

Ví dụ cần xem xét:

~~~html
<div onclick="window.location='/giai-phap/quan-ly-ticket/'">
  Giải pháp quản lý ticket
</div>
~~~

Ví dụ thứ hai có thể hoạt động với người dùng nhưng không thể hiện một liên kết HTML chuẩn. Hãy kiểm tra cả rendered DOM và hành vi thực tế; ưu tiên thẻ anchor với thuộc tính `href` cho điều hướng.

### Kiểm tra pagination và infinite scroll

- Có URL riêng cho các trang phân trang khi phù hợp.
- Các URL tiếp theo có thể truy cập trực tiếp.
- Link đến trang kế tiếp có thuộc tính `href`.
- Nội dung không chỉ được nạp sau một thao tác không thể tái hiện.
- Trạng thái tải lỗi không làm mất toàn bộ danh sách.
- Không tạo vô hạn URL khi cuộn hoặc thay đổi filter.


## 15. Kiểm tra metadata và structured data sau render

Với website JavaScript, metadata có thể được tạo ở server, thay đổi khi hydration hoặc bị cập nhật theo route.

### Các trường cần so sánh

- Title.
- Meta description.
- Canonical.
- Meta robots.
- Hreflang.
- Open Graph nếu có yêu cầu.
- JSON-LD hoặc structured data khác.

Kiểm tra một số trường hợp chuyển route bằng client-side navigation và tải trực tiếp URL. Một trang có thể hiển thị đúng khi đi từ trang chủ nhưng trả HTML ban đầu sai khi được mở trực tiếp.

### Structured data

Xác minh JSON-LD có mặt trong HTML/rendered DOM, cú pháp hợp lệ và dữ liệu khớp với nội dung người dùng thấy. Không chỉ kiểm tra một mẫu trang rồi kết luận toàn bộ template đúng.


## 16. Đối chiếu Search Console

Crawler cho biết website phản hồi như thế nào theo cấu hình audit. Search Console cung cấp góc nhìn về cách Google đã xử lý URL và dữ liệu hiệu suất tìm kiếm.

### Page indexing

Phân nhóm URL theo trạng thái được báo cáo, ví dụ:

- Indexed.
- Discovered – currently not indexed.
- Crawled – currently not indexed.
- Duplicate, Google chose different canonical than user.
- Alternate page with proper canonical tag.
- Excluded by noindex.
- Blocked by robots.txt.
- Not found (404).
- Server error (5xx).

Tên trạng thái và giao diện có thể thay đổi. Đọc mô tả hiện tại trong Search Console và kiểm tra URL cụ thể trước khi kết luận.

### Sitemaps

Kiểm tra sitemap được gửi, trạng thái xử lý và số URL được phát hiện. Đối chiếu với sitemap thực tế và inventory. Số URL discovered không phải số URL đã index.

### URL Inspection

Chọn URL Tier 1 và các mẫu có vấn đề. Ghi trạng thái URL trong index, last crawl nếu được hiển thị, crawled as, page fetch hoặc crawl status, user-declared canonical, Google-selected canonical, kết quả live test và khác biệt giữa phiên bản đã index với live test.

Không chỉ nhìn một URL rồi suy rộng cho cả website. Nếu nhiều URL cùng template, kiểm tra nhiều mẫu và tìm quy luật.

### Performance report

Kết hợp query, page, country, device và thời gian. Một URL có impressions thấp không tự động là lỗi crawl/index; có thể nhu cầu thấp, intent lệch hoặc trang chưa có sức cạnh tranh. Dùng Performance để xác định mức độ quan trọng của URL và tác động kinh doanh.


## 17. Đối chiếu server logs khi có quyền

Log máy chủ có thể giúp xác định crawler có thực sự request URL và nhận status nào.

### Trường dữ liệu hữu ích

- Timestamp.
- Requested URL.
- User-agent.
- Status code.
- Response size.
- Response time.
- Referrer nếu có.
- IP hoặc thông tin xác minh bot theo chính sách bảo mật.

### Xác minh Googlebot

Không tin mọi request có user-agent chứa `Googlebot`. Nếu cần xác minh, dùng phương pháp xác thực crawler được Google công bố, chẳng hạn kiểm tra reverse DNS rồi forward DNS hoặc đối chiếu dải IP được công bố. Tuân thủ quy định bảo mật và quyền truy cập log.

### Câu hỏi từ log

- Googlebot có request URL quan trọng không?
- Có nhiều request vào URL tham số không cần thiết không?
- Crawler nhận 429/5xx ở thời điểm nào?
- Tài nguyên JavaScript/CSS quan trọng có bị lỗi không?
- Sau khi deploy, crawl pattern thay đổi ra sao?

Log là bằng chứng request ở máy chủ, không tự chứng minh URL đã được render hoặc index.


## 18. Bộ dữ liệu thực hành: website giả định

Nếu chưa được cấp quyền với website thật, dùng bộ dữ liệu giả định dưới đây để luyện cách suy luận. Tất cả URL, số liệu và tên doanh nghiệp trong phần này là dữ liệu mô phỏng, không phải kết quả đo từ một website đang hoạt động.

### Bối cảnh

Website https://www.minhhoa-seo.example bán thiết bị văn phòng và có blog hướng dẫn. Site có các template danh mục, sản phẩm, bài viết và trang thương hiệu. Website vừa thay đổi frontend sang ứng dụng JavaScript.

Mục tiêu kinh doanh: người dùng tìm và mua sản phẩm; nhóm nội dung thu hút truy vấn hướng dẫn; danh mục quan trọng cần được khám phá và index.

### Crawl snapshot

| URL | HTTP | Index directive | Canonical khai báo | Internal links | Ghi chú |
|---|---:|---|---|---:|---|
| / | 200 | index | / | 42 | Trang chủ |
| /may-in/ | 200 | index | /may-in/ | 18 | Danh mục |
| /may-in/?sort=price | 200 | index | /may-in/ | 6 | Sắp xếp giá |
| /may-in/?color=black | 200 | index | /may-in/?color=black | 4 | Bộ lọc |
| /san-pham/may-in-a/ | 200 | index | /san-pham/may-in-a/ | 7 | Sản phẩm |
| /san-pham/may-in-b/ | 200 | noindex | /san-pham/may-in-b/ | 3 | Có thể bị template chèn nhầm |
| /blog/cach-chon-may-in/ | 200 | index | /blog/cach-chon-may-in/ | 5 | Bài viết |
| /blog/huong-dan-may-in-cu/ | 404 | — | — | 2 | Link nội bộ còn tồn tại |
| /brand/brand-a/ | 200 | index | /brand/brand-a/ | 0 | Không có internal link |
| /search?q=may+in | 200 | index | /search?q=may+in | 1 | Kết quả tìm kiếm nội bộ |
| /old/may-in-a/ | 301 | — | — | 8 | Redirect đến sản phẩm |
| /tai-khoan/ | 200 | noindex | /tai-khoan/ | 1 | Khu vực tài khoản |

### HTTP và header bổ sung

| URL | Header/response bổ sung |
|---|---|
| /san-pham/may-in-b/ | X-Robots-Tag: noindex |
| /blog/huong-dan-may-in-cu/ | 404 |
| /old/may-in-a/ | 301 đến /san-pham/may-in-a/, đích trả 200 |
| /search?q=may+in | 200, có thể truy cập trực tiếp |

### Robots.txt snapshot

~~~text
User-agent: *
Disallow: /search
Disallow: /assets/
Sitemap: https://www.minhhoa-seo.example/sitemap.xml
~~~

### Sitemap snapshot

Sitemap có các URL:

~~~text
/
/may-in/
/may-in/?sort=price
/san-pham/may-in-a/
/san-pham/may-in-b/
/blog/cach-chon-may-in/
/brand/brand-a/
/old/may-in-a/
~~~

### JavaScript snapshot

| Thành phần | HTML ban đầu | Sau render |
|---|---|---|
| H1 trang danh mục | Có | Có |
| Danh sách sản phẩm | Placeholder rỗng | Có 24 sản phẩm |
| Link sản phẩm | Không có | Có trong DOM |
| Canonical | /may-in/ | /may-in/ |
| Meta robots | Không có | noindex do route config |
| JSON-LD Product trên trang sản phẩm | Không có | Có sau khi API trả dữ liệu |
| Ảnh hero | Có | Có |

### Search Console snapshot

| URL | Trạng thái được báo cáo |
|---|---|
| /may-in/ | Indexed |
| /may-in/?sort=price | Alternate page with proper canonical tag |
| /may-in/?color=black | Duplicate, Google chose different canonical |
| /san-pham/may-in-a/ | Indexed |
| /san-pham/may-in-b/ | Excluded by noindex |
| /blog/cach-chon-may-in/ | Indexed |
| /brand/brand-a/ | Discovered – currently not indexed |
| /search?q=may+in | Blocked by robots.txt |
| /old/may-in-a/ | Page with redirect |

Dữ liệu mô phỏng này chứa một số vấn đề độc lập. Không kết luận chỉ từ một cột; hãy kết hợp crawl, robots, sitemap, headers, rendered DOM và Search Console.


## 19. Bài tập 1: Phát hiện lỗi crawlability

Sử dụng crawl snapshot và robots.txt ở phần trước.

1. Liệt kê URL có status không phải 200.
2. Xác định internal links nào đang dẫn đến 404 hoặc redirect.
3. Xác định URL nào có thể là orphan page.
4. Đánh giá ảnh hưởng của rule Disallow đối với trang tìm kiếm nội bộ.
5. Kiểm tra liệu rule chặn assets có thể ảnh hưởng render hay không; cần thêm bằng chứng gì?
6. Đề xuất cách xử lý từng vấn đề và cách xác minh sau sửa.

Bằng chứng cần nộp: danh sách URL và status, export crawler, robots.txt tại thời điểm audit, mẫu internal link gây lỗi và lý do chọn mức độ ưu tiên. Không kết luận việc chặn assets là lỗi nếu chưa xác định tài nguyên đó có cần thiết cho render hay không.


## 20. Bài tập 2: Phát hiện lỗi indexability

Sử dụng meta robots, X-Robots-Tag và Search Console snapshot.

1. Tìm URL có directive noindex.
2. Xác định URL nào cần noindex theo mục tiêu website và URL nào cần được xem xét lại.
3. Phân tích trường hợp meta robots không có trong HTML ban đầu nhưng xuất hiện sau render.
4. Giải thích vì sao trang tìm kiếm nội bộ vừa bị Disallow vừa có thể có trạng thái index khác với kỳ vọng.
5. Đề xuất cách xử lý cho trang tài khoản và trang sản phẩm B.

Câu hỏi bắt buộc:

- Nếu URL bị Disallow, Google có thể đọc được meta noindex trên URL đó không?
- Nếu URL có status 200, điều đó có chứng minh URL indexable không?
- Nếu URL có trong sitemap, điều đó có yêu cầu Google phải index không?
- Cần kiểm tra response header nào ngoài HTML?

Trả lời bằng cách phân biệt crawlability, indexability và indexing.


## 21. Bài tập 3: Kiểm tra canonical và sitemap

Sử dụng crawl snapshot và sitemap snapshot.

1. Phân tích canonical của URL sắp xếp giá.
2. Phân tích canonical tự tham chiếu của URL lọc màu.
3. Xác định URL trong sitemap không phù hợp.
4. Kiểm tra URL redirect có nên xuất hiện trong sitemap không.
5. Đề xuất canonical target và sitemap membership cho từng URL.
6. Nêu trường hợp nào cần redirect thay vì canonical.

| URL | Canonical hiện tại | Sitemap? | Vấn đề | Hành động đề xuất |
|---|---|---|---|---|
| /may-in/ | | | | |
| /may-in/?sort=price | | | | |
| /may-in/?color=black | | | | |
| /san-pham/may-in-b/ | | | | |
| /old/may-in-a/ | | | | |

Không chọn canonical chỉ vì URL ngắn hơn. Cần xem nội dung và intent có tương đương hay không.


## 22. Bài tập 4: Phân tích JavaScript rendering

Sử dụng JavaScript snapshot.

1. Xác định nội dung nào chỉ xuất hiện sau render.
2. Đánh giá việc danh sách sản phẩm và link sản phẩm không có trong HTML ban đầu.
3. Phân tích khác biệt meta robots giữa raw HTML và rendered DOM.
4. Xác định nguy cơ khi JSON-LD chỉ xuất hiện sau khi API trả dữ liệu.
5. Đề xuất cách kiểm tra bằng URL Inspection, DevTools và crawler render.
6. Nêu phương án kỹ thuật phù hợp nếu nội dung quan trọng thường xuyên render chậm hoặc thất bại.

Bằng chứng cần nộp: raw HTML và rendered DOM của URL đại diện, console errors, request API có liên quan, screenshot/export rendered HTML, kết quả URL Inspection nếu có quyền và mô tả ảnh hưởng đến crawler/người dùng.

Không kết luận rằng Google chắc chắn không thấy nội dung chỉ vì HTML ban đầu rỗng. Cần kiểm tra khả năng render và trạng thái thực tế.


## 23. Bài tập 5: Đối chiếu dữ liệu giữa các nguồn

Tạo một bảng hợp nhất từ crawl, sitemap, robots, Search Console và rendered HTML. Với từng URL trong dataset, ghi:

- URL được phát hiện từ nguồn nào.
- Crawl status và redirect chain.
- robots.txt có cho phép crawl không.
- Meta robots/X-Robots-Tag.
- Canonical khai báo và canonical do Google chọn nếu có dữ liệu.
- Có trong sitemap không.
- Có internal links không.
- Raw HTML và rendered HTML khác nhau thế nào.
- Trạng thái index được Search Console báo cáo.

Nếu không có Search Console access, ghi “không có dữ liệu” thay vì “không được index”. Nếu crawler không phát hiện URL, kiểm tra URL có nằm trong sitemap hoặc inventory không trước khi kết luận orphan.


## 24. Bài tập 6: Viết finding và đánh giá mức độ ưu tiên

Mỗi finding cần mô tả vấn đề, bằng chứng, phạm vi, ảnh hưởng, nguyên nhân có khả năng, hành động và cách xác minh.

~~~text
Finding ID:
Title:
Affected URL / template:
Evidence source:
Observed behavior:
Expected behavior:
Scope / URL count:
Business impact:
Likely root cause:
Recommended fix:
Owner:
Priority:
Validation method:
Status:
~~~

| Mức | Tiêu chí | Ví dụ |
|---|---|---|
| Critical | Trang Tier 1 bị chặn/noindex hàng loạt hoặc canonical sai diện rộng | Rule robots chặn toàn bộ thư mục sản phẩm |
| High | Nhóm URL quan trọng bị ảnh hưởng đáng kể | Template sản phẩm chèn noindex |
| Medium | Vấn đề có phạm vi hẹp hoặc có đường khám phá thay thế | Một số internal links trỏ redirect |
| Low | Tối ưu nhỏ, chưa chứng minh tác động lớn | Một số URL phụ có metadata không nhất quán |

Mức ưu tiên phải dựa trên phạm vi, giá trị trang, bằng chứng và khả năng khắc phục. Không xếp tất cả cảnh báo crawler thành Critical.


## 25. Bài tập 7: Lập kế hoạch khắc phục

Nhóm các finding theo nguyên nhân gốc thay vì tạo một ticket cho từng URL nếu chúng cùng xuất phát từ một template hoặc quy tắc.

Kế hoạch cần có vấn đề và nguyên nhân gốc, template/hệ thống chịu trách nhiệm, URL và số lượng URL ảnh hưởng, owner kỹ thuật/nghiệp vụ, thay đổi dự kiến, rủi ro/phụ thuộc, môi trường kiểm thử, tiêu chí Go/No-Go, cách xác nhận sau deploy và ngày theo dõi lại.

Thứ tự sửa gợi ý:

1. Gỡ chặn hoặc noindex ngoài ý muốn trên nhóm URL Tier 1.
2. Sửa canonical sai diện rộng.
3. Khắc phục response lỗi và redirect quan trọng.
4. Đưa URL canonical phù hợp vào sitemap và loại URL không phù hợp.
5. Sửa internal links đến 404/redirect và bổ sung đường dẫn cho trang quan trọng.
6. Khắc phục lỗi render nội dung/link/metadata quan trọng.
7. Theo dõi Search Console và crawl lại.

Thứ tự thực tế còn tùy mức độ ảnh hưởng. Ví dụ lỗi 5xx đang diễn ra có thể cần xử lý trước các vấn đề cấu hình ít cấp bách.


## 26. Bài tập mở rộng trên website thật

Sau khi làm bộ dữ liệu mô phỏng, áp dụng quy trình với website được phép audit.

### Phần A: Chọn mẫu

Chọn ít nhất ba loại template và tối thiểu năm URL cho mỗi loại nếu quy mô website cho phép. Bao gồm URL hoạt động bình thường và URL có dấu hiệu bất thường.

### Phần B: Crawl

Chạy crawl từ internal links và crawl danh sách URL từ sitemap. Ghi cấu hình, số URL, status, canonical, directives, internal links và redirect.

### Phần C: Index

Trong Search Console, chọn URL Tier 1, URL có noindex, URL có canonical khác và URL không được index. Dùng URL Inspection để ghi bằng chứng.

### Phần D: JavaScript

Chọn URL dùng client-side rendering. So sánh raw HTML và rendered DOM; kiểm tra link, nội dung, canonical, robots, JSON-LD, console và network.

### Phần E: Kết luận

Tạo danh sách findings đã xác minh, giả thuyết cần kiểm tra thêm và giới hạn dữ liệu. Không biến thiếu quyền truy cập thành kết luận lỗi.


## 27. Mẫu báo cáo technical SEO audit

~~~text
TECHNICAL SEO AUDIT

Website:
Audit date:
Auditor:
Scope:
Tools and versions:
Search Console period:
URL sample / crawl count:

1. EXECUTIVE SUMMARY
- Most important findings:
- Affected page types:
- Business impact:
- Immediate actions:

2. CRAWLABILITY
- Crawl discovery:
- Robots.txt:
- HTTP status:
- Redirects:
- Internal links / orphan URLs:

3. INDEXABILITY AND INDEXING
- Meta robots:
- X-Robots-Tag:
- Search Console states:
- Sitemap comparison:
- URL Inspection evidence:

4. CANONICAL
- Declared canonical:
- Google-selected canonical:
- Conflicts:
- Duplicate URL patterns:

5. JAVASCRIPT
- Raw vs rendered HTML:
- Main content:
- Links:
- Metadata:
- Structured data:
- Console / network errors:

6. PRIORITIZED FINDINGS
- Finding ID / severity / scope / owner / due date

7. REMEDIATION AND VALIDATION
- Fix:
- Test environment:
- Acceptance criteria:
- Post-release checks:

8. LIMITATIONS
- Missing access:
- Sample limitations:
- Data freshness:
- Assumptions:
~~~


## 28. Đáp án tự đối chiếu cho bộ dữ liệu mô phỏng

Phần này dùng để kiểm tra cách suy luận sau khi bạn hoàn thành các bài tập. Một số quyết định cần thêm dữ liệu trước khi đưa ra kết luận cuối cùng.

### Crawlability

- `/blog/huong-dan-may-in-cu/` trả 404 nhưng vẫn có hai internal links. Cần sửa hoặc gỡ các liên kết theo quyết định nội dung; nếu có trang thay thế tương đương, cân nhắc redirect.
- `/old/may-in-a/` trả 301 và có tám internal links. Cập nhật các link để trỏ thẳng đến `/san-pham/may-in-a/`; URL redirect không nên là đích liên kết nội bộ thường xuyên.
- `/brand/brand-a/` có zero internal links trong crawl nhưng xuất hiện trong sitemap. Đây là orphan candidate; kiểm tra các nguồn link ngoài phạm vi crawl và bổ sung liên kết nếu trang có giá trị.
- `/search?q=may+in` bị Disallow theo `/search`. Nếu đây là tìm kiếm nội bộ, việc hạn chế crawl có thể là chủ đích; cần xem URL có được index hay không và có lý do giữ crawl không. Không mở crawl chỉ để tăng số URL.
- Rule `/assets/` cần được kiểm tra với CSS/JavaScript/ảnh quan trọng. Chỉ kết luận lỗi nếu tài nguyên bị chặn làm ảnh hưởng render hoặc hiểu nội dung.

### Indexability

- `/san-pham/may-in-b/` có noindex trong crawl và X-Robots-Tag. Nếu đây là sản phẩm cần SEO, cần kiểm tra vì sao header được áp dụng và sửa tại nguồn cấu hình. Nếu sản phẩm không nên index, cần xác nhận đây là chính sách có chủ đích.
- `/tai-khoan/` noindex có thể hợp lý vì là khu vực tài khoản riêng tư; vẫn cần xác nhận không chứa nội dung công khai quan trọng.
- Trang tìm kiếm nội bộ có thể được kiểm soát crawl/index, nhưng robots.txt chặn crawl sẽ khiến Google không đọc được noindex bên trong trang. Không dùng cả hai một cách máy móc; xác định mục tiêu cụ thể.

### Canonical và sitemap

- `/may-in/?sort=price` canonical về `/may-in/`, Search Console báo alternate canonical phù hợp. Nếu chỉ là thay đổi sắp xếp, đây có thể là hành vi mong muốn; nên loại URL tham số khỏi sitemap.
- `/may-in/?color=black` tự canonical và Google chọn canonical khác. Cần đánh giá bộ lọc màu có nhu cầu tìm kiếm và nội dung độc lập không. Nếu không, dùng policy nhất quán để canonical về danh mục đại diện và hạn chế đưa URL vào sitemap. Nếu có landing page lọc thực sự có giá trị, cần thiết kế nội dung và tín hiệu rõ ràng.
- `/san-pham/may-in-b/` noindex nhưng có trong sitemap. Nếu không index, loại khỏi sitemap. Nếu cần index, điều tra và gỡ noindex ngoài ý muốn.
- `/old/may-in-a/` là redirect nên loại khỏi sitemap và dùng URL đích.
- `/brand/brand-a/` có thể giữ trong sitemap nếu canonical, indexable và hữu ích; đồng thời cần internal links.

### JavaScript

- Danh sách sản phẩm và link chỉ có sau render. Điều này cần kiểm tra với rendered HTML và URL Inspection; không thể kết luận Google chắc chắn không thấy nội dung.
- Meta robots thay đổi thành noindex sau render là rủi ro nghiêm trọng. Directive cần nhất quán giữa server response và rendered DOM. Kiểm tra route config và logic hydration.
- JSON-LD chỉ xuất hiện sau API response có thể được render, nhưng cần kiểm tra độ ổn định và tính nhất quán với nội dung hiển thị. Với trang sản phẩm Tier 1, cân nhắc render dữ liệu quan trọng sớm hơn.

### Search Console

- `/brand/brand-a/` Discovered – currently not indexed: kiểm tra internal links, nội dung, canonical, chất lượng và khả năng crawl; trạng thái này không tự chứng minh một lỗi kỹ thuật cụ thể.
- `/search?q=may+in` Blocked by robots.txt: Google không thể crawl nội dung URL trong trạng thái bị chặn; không thể dựa vào trạng thái này để xác minh noindex bên trong trang.
- `/san-pham/may-in-b/` Excluded by noindex: phù hợp với directive crawler phát hiện được; cần quyết định chính sách có đúng mục tiêu không.


## 29. Checklist kết thúc audit

### Phạm vi và bằng chứng

- [ ] Có quyền kiểm tra và phạm vi rõ ràng.
- [ ] Đã ghi domain, host, ngôn ngữ, template và thời điểm.
- [ ] Có URL inventory và phân tầng giá trị.
- [ ] Có crawl từ internal links và URL list.
- [ ] Đã lưu cấu hình và giới hạn crawl.

### Crawlability

- [ ] Đã kiểm tra robots.txt theo URL thực.
- [ ] Đã kiểm tra HTTP status và redirect chain.
- [ ] Đã phát hiện internal links đến 404/redirect.
- [ ] Đã kiểm tra orphan candidates.
- [ ] Đã đánh giá ảnh hưởng của tài nguyên bị chặn.

### Indexability và indexing

- [ ] Đã kiểm tra meta robots.
- [ ] Đã kiểm tra X-Robots-Tag.
- [ ] Đã đối chiếu sitemap với URL canonical/indexable.
- [ ] Đã kiểm tra URL Inspection cho URL mẫu.
- [ ] Đã phân biệt dữ liệu thiếu với URL không được index.

### Canonical và JavaScript

- [ ] Canonical trỏ đến URL phù hợp, truy cập được.
- [ ] Canonical HTML/header/render không xung đột.
- [ ] Đã so sánh raw HTML và rendered DOM.
- [ ] Đã kiểm tra nội dung chính, link và metadata.
- [ ] Đã kiểm tra console/network/API.
- [ ] Đã xác minh structured data trên trang mẫu.

### Kết quả và follow-up

- [ ] Mỗi finding có URL, bằng chứng và phạm vi.
- [ ] Có phân biệt observation, hypothesis và conclusion.
- [ ] Có severity, owner và remediation.
- [ ] Có acceptance criteria và cách xác minh.
- [ ] Có ngày crawl lại và review Search Console.


## 30. Những sai lầm thường gặp khi audit

| Sai lầm | Vì sao không đủ tin cậy | Cách làm tốt hơn |
|---|---|---|
| HTTP 200 đồng nghĩa đã index | Status chỉ cho biết response | Kiểm tra directive, canonical và Search Console |
| URL trong sitemap chắc chắn được index | Sitemap là tín hiệu khám phá | Đối chiếu Page indexing và URL Inspection |
| Disallow là cách noindex | Crawler có thể không đọc directive | Chọn robots/noindex theo mục tiêu |
| Mọi canonical phải self-reference | URL biến thể có thể cần canonical về bản đại diện | Đánh giá nội dung và intent |
| Google không thể đọc JavaScript | Google có thể render JS | So sánh raw/rendered và kiểm tra URL Inspection |
| Crawler không thấy URL nghĩa là URL không tồn tại | URL có thể nằm trong sitemap hoặc nguồn khác | Hợp nhất nhiều nguồn URL |
| Mọi URL cùng query là cannibalization | SERP có thể cần nhiều loại trang | So sánh intent, URL và tác động |
| Sửa lỗi mà không crawl lại | Không chứng minh đã khắc phục | Re-crawl cùng cấu hình và xác minh mẫu |
| Báo cáo chỉ liệt kê cảnh báo | Không giúp nhóm triển khai | Gắn scope, impact, owner và acceptance criteria |


## 31. Tài liệu tham khảo và nguyên tắc cập nhật

Đối chiếu tài liệu chính thức hiện hành trước khi kết luận về hành vi crawler và quy tắc index:

- Google Search Central, Introduction to robots.txt: https://developers.google.com/search/docs/crawling-indexing/robots/intro
- Google Search Central, Robots meta tag and X-Robots-Tag: https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag
- Google Search Central, How to specify a canonical URL: https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls
- Google Search Central, JavaScript SEO basics: https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics
- Google Search Central, Build and submit a sitemap: https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap
- Google Search Console Help, URL Inspection tool: https://support.google.com/webmasters/answer/9012289
- Google Search Console Help, Page indexing report: https://support.google.com/webmasters/answer/7440203
- Google Search Console Help, Performance report: https://support.google.com/webmasters/answer/7576553

Giao diện Search Console, tên trạng thái và hướng dẫn có thể thay đổi. Khi thực hiện audit thật, ưu tiên mô tả hiện hành trong tài liệu Google và ghi ngày kiểm tra.

## Kết luận

Một technical SEO audit có giá trị phải kết hợp dữ liệu crawler, robots.txt, HTTP response, sitemap, canonical, internal links, rendered HTML và Search Console. Mỗi nguồn trả lời một phần câu hỏi; không nguồn nào đơn lẻ chứng minh toàn bộ trạng thái crawl và index.

Hãy bắt đầu từ các URL quan trọng, ghi rõ phạm vi và cách thu thập, sau đó phân biệt crawlability, indexability và indexing. Kiểm tra canonical theo mức độ tương đương nội dung, so sánh HTML ban đầu với DOM sau render và dùng URL Inspection cho những URL đại diện. Cuối cùng, chuyển phát hiện thành finding có bằng chứng, phạm vi, mức độ ưu tiên, owner và tiêu chí xác nhận. Chỉ khi crawl lại và kiểm tra sau sửa, nhóm mới có cơ sở kết luận vấn đề đã được xử lý.
