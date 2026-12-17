# Lập kế hoạch kiểm thử SEO khi thay đổi framework frontend

Thay đổi framework frontend có thể làm thay đổi cách website tạo HTML, tải JavaScript, điều hướng, sinh metadata, gọi API và phân phối tài nguyên. Một trang vẫn có thể hiển thị bình thường trong trình duyệt nhưng HTML ban đầu thiếu nội dung, liên kết không còn được crawler phát hiện, canonical bị sai hoặc URL cũ trả trạng thái không phù hợp. Nếu chỉ kiểm thử giao diện và chức năng người dùng, nhóm có thể bỏ sót lỗi SEO cho tới khi lượt truy cập tự nhiên giảm.

Kiểm thử SEO cần được đưa vào kế hoạch migration ngay từ đầu. Nhóm phải ghi nhận trạng thái website hiện tại, xác định những thành phần có thể thay đổi, chọn URL đại diện cho từng template, kiểm tra hệ thống mới trong môi trường thử nghiệm, đặt điều kiện phát hành và theo dõi sau khi triển khai. Mục tiêu là bảo đảm nội dung, URL, tín hiệu index, khả năng crawl, hiệu năng và đo lường vẫn hoạt động đúng sau khi chuyển framework.

Sau bài học, bạn có thể:

- Xác định phạm vi SEO chịu ảnh hưởng khi thay đổi framework frontend.
- Thu thập baseline và lập danh sách URL/template cần kiểm thử.
- Xây dựng ma trận kiểm thử chức năng, crawl, render, index, metadata và hiệu năng.
- So sánh HTML ban đầu với DOM sau render trên hệ thống cũ và mới.
- Kiểm tra URL, redirect, canonical, robots, hreflang, structured data và internal links.
- Thiết lập tiêu chí nghiệm thu, quy trình phát hành và phương án rollback.
- Theo dõi chỉ số SEO và trải nghiệm người dùng sau migration.
- Phân công trách nhiệm và ghi lại kết quả kiểm thử có thể kiểm chứng.

## 1. Vì sao thay đổi framework frontend cần kế hoạch kiểm thử SEO?

Framework frontend quyết định hoặc ảnh hưởng tới cách route được xử lý, nội dung được render, dữ liệu được lấy, component được hydrate và tài nguyên được phân phối. Khi chuyển framework hoặc thay đổi kiến trúc trong cùng framework, nhiều hành vi có thể thay đổi dù giao diện nhìn gần như không khác.

Các thay đổi thường gặp:

- CSR chuyển sang SSR, SSG, ISR hoặc hybrid rendering.
- SSR chuyển sang static generation hoặc ngược lại.
- Thay đổi router, quy tắc trailing slash hoặc cách xử lý query parameters.
- Thay đổi cách tạo title, meta description, canonical và robots directive.
- Thay đổi component tạo menu, breadcrumb, pagination hoặc liên kết sản phẩm.
- Chuyển dữ liệu từ HTML server sang API tải bằng JavaScript.
- Thay đổi lazy loading, hydration, streaming hoặc client-side navigation.
- Thay đổi asset path, CDN, ảnh responsive, CSS và JavaScript bundle.
- Thay đổi status code, redirect, xử lý lỗi hoặc fallback route.
- Thay đổi tracking, consent và cách gửi sự kiện analytics.

### Ví dụ lỗi khó thấy bằng kiểm tra giao diện

Một trang sản phẩm có thể trông giống hệt trước migration nhưng:

- HTML ban đầu chỉ còn một thẻ root và nội dung xuất hiện sau JavaScript.
- Canonical của mọi sản phẩm cùng trỏ về trang danh mục.
- Liên kết sản phẩm được tạo bằng sự kiện click nhưng không có thuộc tính href.
- Trang không tồn tại trả HTTP 200 với nội dung “Không tìm thấy”.
- Breadcrumb chỉ hiển thị trên giao diện nhưng không có trong HTML hoặc cấu trúc dữ liệu cần thiết.
- JavaScript bị chặn do đường dẫn asset mới chưa được cập nhật trong robots.txt.
- Trang được cache bằng dữ liệu của thị trường hoặc ngôn ngữ khác.

Những lỗi này có thể ảnh hưởng tới crawler, index, trải nghiệm và báo cáo tìm kiếm. Vì vậy, kiểm thử cần quan sát cả giao diện, phản hồi HTTP, HTML ban đầu, DOM sau render và dữ liệu thực tế.

## 2. Xác định phạm vi migration và rủi ro SEO

Trước khi lập test case, hãy ghi rõ điều gì sẽ thay đổi và điều gì được kỳ vọng giữ nguyên.

### Những phạm vi cần kiểm kê

| Phạm vi | Câu hỏi cần trả lời | Rủi ro SEO |
|---|---|---|
| URL và routing | Đường dẫn, hostname, slash hoặc query có đổi không? | URL lỗi, redirect sai, mất lịch sử URL |
| Rendering | Nội dung chuyển giữa CSR, SSR, SSG, ISR hay hybrid? | Crawler không thấy nội dung hoặc metadata |
| Data fetching | Nội dung lấy từ server, API hay client? | Nội dung thiếu, chậm hoặc khác nhau |
| Metadata | Title, description, canonical và robots được tạo ở đâu? | Tín hiệu index sai hoặc trùng |
| Navigation | Menu, breadcrumb, pagination được triển khai lại không? | Mất đường khám phá URL |
| Assets | CSS, JS, ảnh, font chuyển vị trí không? | Tài nguyên bị chặn hoặc lỗi tải |
| Structured data | Schema được tạo từ component hay dữ liệu server? | JSON-LD thiếu, sai hoặc không khớp nội dung |
| Internationalization | Locale routing và hreflang có thay đổi không? | Sai phiên bản ngôn ngữ/thị trường |
| Performance | Bundle, cache, SSR và tải ảnh có thay đổi không? | CWV hoặc tốc độ suy giảm |
| Analytics | Data layer, consent và event tracking có thay đổi không? | Mất hoặc đếm sai chuyển đổi |
| Error handling | 404, 410, 5xx và fallback route có thay đổi không? | Soft 404, URL lỗi hoặc trang rỗng |

### Phân loại mức rủi ro

Có thể chia hạng mục kiểm thử theo mức độ ảnh hưởng:

- **P0 – Chặn phát hành:** URL quan trọng bị chặn/noindex sai, nội dung chính không render, redirect loop, canonical sai hàng loạt, lỗi 5xx diện rộng hoặc dữ liệu riêng bị lộ.
- **P1 – Phải xử lý trước khi mở rộng:** metadata thiếu theo template, internal links hỏng, structured data sai, trang 404 trả 200, hiệu năng suy giảm đáng kể.
- **P2 – Theo dõi và lên kế hoạch sửa:** khác biệt nhỏ ở giao diện, metadata phụ hoặc một số lỗi không ảnh hưởng trang trọng yếu.

Mức ưu tiên cần được thống nhất với đội kỹ thuật và SEO. Một lỗi đơn lẻ trên trang có doanh thu lớn có thể nghiêm trọng hơn một lỗi xảy ra ở nhiều URL không có giá trị tìm kiếm.

## 3. Thu thập baseline trước migration

Baseline là bản ghi trạng thái website trước khi thay đổi. Không có baseline thì khó xác định hệ thống mới có làm mất nội dung, thay đổi URL, giảm hiệu năng hoặc làm sai dữ liệu hay không.

### Baseline URL và crawl

Lưu một bản crawl với các trường:

- URL và URL cuối sau redirect.
- HTTP status code.
- Title, meta description và H1.
- Canonical và robots directive.
- Hreflang nếu website đa ngôn ngữ.
- Structured data hoặc loại schema.
- Số internal inlinks, click depth và breadcrumb.
- Nội dung chính hoặc bản trích xuất nội dung.
- Ảnh, tài nguyên và liên kết quan trọng.
- Loại trang/template.

Lưu cấu hình crawler, user-agent, khả năng render JavaScript, phạm vi crawl và thời điểm chạy. Khi so sánh, cố gắng dùng cùng cấu hình trên hệ thống cũ và mới.

### Baseline tìm kiếm

Từ Google Search Console, lưu:

- Clicks và impressions theo trang, truy vấn, quốc gia và thiết bị.
- CTR và vị trí trung bình.
- Trạng thái index của các URL quan trọng.
- Báo cáo sitemap và các nhóm URL không được index.
- Các truy vấn và landing page tạo giá trị.

Chọn khoảng thời gian đủ đại diện cho hoạt động thông thường. Với website có mùa vụ, nên ghi thêm cùng kỳ năm trước hoặc giai đoạn tương ứng nếu dữ liệu sẵn có.

### Baseline analytics và kinh doanh

Lưu:

- Organic sessions và landing pages.
- Event quan trọng, lead, đơn hàng, doanh thu hoặc cuộc gọi.
- Tỷ lệ chuyển đổi theo loại trang và thiết bị.
- Luồng điều hướng chính.
- Các sự kiện tracking, attribution và consent đang sử dụng.

Đừng coi clicks trong Search Console và sessions trong analytics là cùng một chỉ số. Ghi định nghĩa, múi giờ, bộ lọc và nguồn dữ liệu của từng metric.

### Baseline hiệu năng và hạ tầng

- Core Web Vitals: LCP, INP và CLS.
- TTFB, FCP và thời gian tải tài nguyên.
- Kích thước JavaScript bundle và thời gian thực thi.
- Cache hit ratio và thời gian phản hồi API.
- Tỷ lệ 4xx/5xx, timeout và lỗi JavaScript.
- Hiệu năng theo thiết bị, template và thị trường.

Kết hợp dữ liệu lab với field data. Lab test giúp tái hiện vấn đề trong môi trường kiểm soát; field data phản ánh trải nghiệm người dùng thực tế.

## 4. Chọn URL đại diện cho từng template

Không thể kiểm thử thủ công mọi URL của một website lớn. Hãy chọn mẫu có chủ đích theo template và rủi ro.

### Các nhóm URL nên có trong bộ kiểm thử

| Nhóm | URL đại diện cần chọn |
|---|---|
| Trang chủ | Trang chủ của từng hostname hoặc thị trường chính |
| Danh mục | Danh mục cấp cao, danh mục con và danh mục có bộ lọc |
| Sản phẩm | Sản phẩm còn hàng, hết hàng, có biến thể và có dữ liệu phong phú |
| Bài viết | Bài mới, bài cũ, bài có ảnh/video và bài cập nhật |
| Dịch vụ | Trang dịch vụ chính và trang theo khu vực |
| Phân trang | Trang đầu và các trang sâu trong danh sách |
| Tìm kiếm/bộ lọc | URL query, sort, filter và kết quả tìm kiếm nội bộ |
| Đa ngôn ngữ | Một URL cho mỗi locale/market và quan hệ hreflang |
| Trang chức năng | Login, cart, account hoặc form nếu có liên quan tới routing |
| Trang lỗi | URL 404, URL redirect, URL đã gỡ và endpoint lỗi |

### Chọn mẫu có rủi ro cao

Ưu tiên:

- Trang có nhiều organic clicks hoặc chuyển đổi.
- Trang có backlink quan trọng.
- Trang có nhiều liên kết nội bộ.
- Trang phụ thuộc JavaScript hoặc API.
- Trang có canonical, hreflang hoặc schema phức tạp.
- Trang có nhiều biến thể URL.
- Trang thay đổi thường xuyên hoặc có dữ liệu theo thị trường.
- Trang từng có lỗi crawl/index.

### Ma trận URL và template

| Template | URL mẫu | Mức ưu tiên | Nội dung cần xác minh | Người phụ trách |
|---|---|---|---|---|
| Trang chủ | URL chính | P0 | Status, metadata, nội dung, liên kết | SEO + Frontend |
| Danh mục | URL có traffic cao | P0 | SSR/SSG, sản phẩm, canonical, pagination | SEO + Frontend |
| Sản phẩm | URL chủ lực | P0 | Giá, tồn kho, schema, ảnh, canonical | SEO + Product |
| Bài viết | URL chiến lược | P1 | Nội dung, tác giả, heading, liên kết | SEO + Content |
| Locale | URL từng thị trường | P1 | Hreflang, locale, canonical | SEO + Frontend |
| Trang lỗi | URL không tồn tại | P0 | Status 404/410, không soft 404 | QA + Backend |

Bảng này là mẫu lập kế hoạch. Nhóm cần thay URL, mức ưu tiên và owner bằng dữ liệu thực tế của dự án.

## 5. Xây dựng ma trận kiểm thử SEO

Mỗi test case cần có điều kiện đầu vào, thao tác, kết quả mong đợi, kết quả thực tế, trạng thái và bằng chứng. Không nên chỉ ghi “đã kiểm tra SEO”.

### Các lớp kiểm thử

| Lớp kiểm thử | Mục tiêu | Cách kiểm tra |
|---|---|---|
| URL/routing | URL cũ và mới hoạt động đúng | HTTP request, redirect map, crawl |
| HTML ban đầu | Nội dung và tín hiệu có trong response | View Source, curl hoặc crawler |
| Render JavaScript | DOM cuối có đủ nội dung | Browser automation, URL Inspection |
| Metadata | Title, description, canonical, robots đúng | HTML và DOM |
| Navigation | Liên kết nội bộ có thể khám phá | Crawl links, kiểm tra href |
| Indexability | Trang chuẩn đủ điều kiện index | Robots, noindex, canonical, status |
| Structured data | Schema đúng và khớp nội dung | Validator và kiểm tra dữ liệu thực |
| International SEO | Hreflang/locale nhất quán | Crawl và đối chiếu URL |
| Performance | Không suy giảm vượt ngưỡng chấp nhận | Lab, field, server/CDN metrics |
| Analytics | Event và conversion tiếp tục ghi nhận | DebugView, network, báo cáo |
| Accessibility/function | Giao diện và hành động chính hoạt động | E2E và kiểm thử thiết bị |

### Mẫu test case

~~~text
Test ID:
Template:
URL:
Mức ưu tiên:
Điều kiện trước:
Thao tác:
Kết quả mong đợi:
Kết quả thực tế:
Trạng thái: PASS / FAIL / BLOCKED
Bằng chứng:
Owner:
Issue ID:
Ngày kiểm thử:
~~~

Một test case có thể có nhiều bằng chứng: HTTP response, HTML source, screenshot, log, kết quả crawler hoặc URL Inspection. Ghi lại build/version đã kiểm tra để kết quả có thể tái hiện.

## 6. Kiểm thử URL, routing và redirect

Thay đổi router hoặc framework có thể thay đổi cách xử lý đường dẫn, query string, trailing slash, chữ hoa/thường và URL lỗi.

### Kiểm tra URL cũ

- URL cũ quan trọng có tiếp tục hoạt động không?
- Nếu URL đổi, có redirect 301/308 tới trang thay thế tương đương không?
- Redirect có đi thẳng tới URL cuối, tránh chain và loop không?
- URL không còn tồn tại có trả 404/410 đúng không?
- URL lỗi có vô tình trả 200 với thông báo lỗi (soft 404) không?
- Query parameter có được giữ hoặc xử lý đúng khi redirect không?

### Kiểm tra URL mới

- URL có ổn định và nhất quán không?
- Có sinh thêm biến thể do slash, hostname hoặc query không?
- URL có mã hóa ký tự đúng không?
- URL có phân biệt locale và thị trường chính xác không?
- Route động có xử lý ID không hợp lệ hoặc dữ liệu không tồn tại đúng không?

### Redirect mapping

Nếu migration đổi URL, tạo bảng ánh xạ trước khi phát hành:

| URL cũ | URL mới | Loại xử lý | Lý do | Kết quả test |
|---|---|---|---|---|
| /old-category/ | /category/ | 301/308 | Đổi cấu trúc route | Chưa test |
| /old-product-a/ | /products/a/ | 301/308 | Đổi template/slug | Chưa test |
| /removed-page/ | Không có | 404/410 | Nội dung bị gỡ | Chưa test |

Không redirect tất cả URL lỗi về trang chủ. Chỉ redirect khi có đích thay thế phù hợp về nội dung và mục đích.

## 7. Kiểm thử HTML ban đầu và JavaScript rendering

Đây là một trong những phần quan trọng nhất khi thay đổi framework hoặc mô hình render.

### Kiểm tra HTML ban đầu

Lấy phản hồi HTML trực tiếp từ máy chủ/CDN, trước khi JavaScript thay đổi DOM. Xác minh:

- H1 và nội dung chính có xuất hiện không?
- Title và meta description có đúng theo URL không?
- Canonical và robots directive có hợp lệ không?
- Các liên kết điều hướng chính có href không?
- Breadcrumb và nội dung quan trọng có trong HTML không?
- Structured data có xuất hiện đúng và hợp lệ không?
- HTML có phải một shell trống chỉ chứa root element không?

Có thể dùng View Source, công cụ HTTP hoặc crawler không render để kiểm tra. Inspect Element thường hiển thị DOM hiện tại sau khi JavaScript đã chạy, nên không thể thay thế việc xem HTML ban đầu.

### Kiểm tra DOM sau render

- Nội dung chính có được tải đầy đủ không?
- Các liên kết có được tạo đúng và dẫn tới URL hợp lệ không?
- Có lỗi JavaScript, API hoặc tài nguyên không?
- Có nội dung bị lặp sau hydration không?
- Có hydration mismatch hoặc component bị render lại bất thường không?
- Metadata có thay đổi sai sau khi client-side navigation không?
- Nội dung chính có bị ẩn hoặc chỉ xuất hiện sau thao tác không cần thiết không?

### Kiểm tra trạng thái không có JavaScript

Với trang quan trọng cho SEO, kiểm tra trải nghiệm khi JavaScript không chạy hoặc bị lỗi. Không phải mọi trang đều phải hoạt động hoàn toàn không JavaScript, nhưng nội dung chính và đường dẫn quan trọng không nên phụ thuộc vào một tương tác không thể phát hiện.

### Kiểm tra các trạng thái điều hướng

Thử mở trực tiếp URL, tải lại trang, đi từ trang khác bằng client-side navigation, nhấn back/forward và mở trong tab mới. Một route có thể hoạt động khi đi từ trang chủ nhưng lỗi khi truy cập trực tiếp do server không xử lý fallback đúng.

## 8. Kiểm thử metadata, canonical và robots

Framework mới có thể thay đổi nơi metadata được tạo: server, static build, component hoặc client. Cần xác minh giá trị đúng trong HTML và sau render.

### Title và meta description

- Mỗi URL quan trọng có title phù hợp với nội dung.
- Title không bị dùng chung ngoài ý muốn giữa các route.
- Meta description không rỗng hoặc lấy nhầm dữ liệu của trang khác.
- Metadata thay đổi đúng khi chuyển route phía client.
- Locale và nội dung thị trường được phản ánh chính xác.

### Canonical

- URL chuẩn là URL tuyệt đối và hợp lệ.
- Canonical trỏ tới chính URL đại diện mong muốn.
- Không có canonical chain, loop hoặc nhiều canonical mâu thuẫn.
- Canonical không trỏ tới URL redirect, noindex hoặc bị chặn ngoài ý muốn.
- URL biến thể có canonical phù hợp với nội dung.

### Robots

- Trang cần index không bị noindex.
- Trang cần noindex có chỉ thị trong HTML hoặc HTTP header mà crawler đọc được.
- Không có quy tắc robots.txt mới chặn nhầm trang hoặc tài nguyên cần render.
- Header X-Robots-Tag không bị thay đổi ngoài ý muốn.
- Cấu hình staging không bị đưa nhầm lên production.

### Metadata trong client-side navigation

Với ứng dụng điều hướng không tải lại tài liệu, kiểm tra title, description, canonical và robots được cập nhật khi route thay đổi. Đồng thời kiểm tra khi người dùng refresh trực tiếp URL hoặc mở URL trong tab mới, vì server phải trả đúng metadata cho route đó.

## 9. Kiểm thử internal links, breadcrumb và pagination

Router mới có thể thay cách tạo liên kết hoặc chuyển trang. Các liên kết quan trọng cần giữ khả năng khám phá và điều hướng.

### Internal links

- Liên kết được tạo bằng phần tử anchor với href hợp lệ khi phù hợp.
- URL đích trả status code mong đợi.
- Không có liên kết trỏ tới hostname hoặc protocol cũ.
- Menu, footer, sidebar và nội dung trỏ tới URL chuẩn.
- Không có liên kết quan trọng chỉ hoạt động khi click handler chạy.
- Không tạo quá nhiều URL tham số không cần thiết.

### Breadcrumb

- Cấu trúc phản ánh đúng phân cấp website.
- Mỗi cấp liên kết tới URL đúng.
- Breadcrumb trên giao diện khớp với HTML và structured data.
- Không tạo breadcrumb trỏ tới URL redirect hoặc canonical sai.

### Pagination và infinite scroll

- URL trang 2, 3... truy cập trực tiếp được nếu có.
- Các trang phân trang chứa tập mục đúng.
- Liên kết tới trang tiếp theo được phát hiện.
- Infinite scroll có cách truy cập nội dung bằng URL hoặc liên kết phù hợp.
- Canonical không gộp sai các trang có tập nội dung khác nhau.

### Kiểm tra orphan pages

So sánh URL từ sitemap/CMS với URL phát hiện qua crawl. Kiểm tra các trang quan trọng không còn internal inlinks sau khi thay menu, router hoặc template.

## 10. Kiểm thử structured data và nội dung hiển thị

Khi chuyển framework, schema có thể được tạo từ component hoặc dữ liệu server. Cần bảo đảm structured data phản ánh đúng nội dung mà người dùng nhìn thấy.

### Các loại dữ liệu có thể cần kiểm tra

- Organization hoặc LocalBusiness.
- Product và Offer.
- Article hoặc BlogPosting.
- BreadcrumbList.
- Event, Recipe hoặc loại phù hợp với website.
- Review/Rating nếu dữ liệu và chính sách cho phép.

### Các điểm xác minh

- JSON-LD hợp lệ về cú pháp.
- Loại schema phù hợp với nội dung trang.
- Tên, URL, ảnh, giá, tình trạng và ngày tháng chính xác.
- Không tạo dữ liệu có cấu trúc cho nội dung không hiển thị hoặc không có thật.
- Không lặp nhiều bản schema mâu thuẫn.
- URL trong schema nhất quán với URL chuẩn.
- Schema được render trong HTML hoặc có thể được crawler xử lý ổn định.

Dùng công cụ kiểm tra dữ liệu có cấu trúc phù hợp và kiểm tra thủ công dữ liệu nguồn. Schema hợp lệ không bảo đảm có rich result; công cụ tìm kiếm có quyền quyết định hiển thị.

## 11. Kiểm thử hreflang và nội dung đa thị trường

Nếu website có nhiều ngôn ngữ hoặc quốc gia, migration frontend có thể thay đổi locale routing, domain, thư mục ngôn ngữ hoặc cách sinh thẻ hreflang.

Kiểm tra:

- Mỗi trang có hreflang đúng với phiên bản tương ứng.
- URL hreflang trả status phù hợp và là URL chuẩn.
- Các phiên bản có liên kết hai chiều khi yêu cầu.
- Canonical không gộp các phiên bản ngôn ngữ khác nhau sai mục đích.
- x-default được dùng đúng khi có trang lựa chọn ngôn ngữ mặc định.
- Locale switcher đưa người dùng tới trang tương đương, không luôn quay về trang chủ.
- Nội dung, title, description và dữ liệu có cấu trúc đúng ngôn ngữ.
- Không cache nhầm nội dung giữa các locale.

Chọn URL mẫu cho từng thị trường chính, bao gồm trang chủ, danh mục, sản phẩm và bài viết. Kiểm tra cả request trực tiếp lẫn chuyển route phía client.

## 12. Kiểm thử hiệu năng và Core Web Vitals

Migration có thể thay đổi bundle JavaScript, cách tải CSS, font, ảnh, cache, SSR và API. Một giao diện nhìn nhanh trên máy phát triển vẫn có thể chậm trên thiết bị di động hoặc mạng yếu.

### Chỉ số cần theo dõi

- **LCP:** thời gian hiển thị phần tử nội dung lớn nhất.
- **INP:** độ phản hồi khi người dùng tương tác.
- **CLS:** mức dịch chuyển bố cục ngoài dự kiến.
- **TTFB:** thời gian nhận byte đầu tiên từ máy chủ.
- **FCP:** thời điểm nội dung đầu tiên xuất hiện.
- **JS bundle/execution:** kích thước và thời gian thực thi JavaScript.

### So sánh công bằng

- Dùng cùng URL hoặc cùng template trên hệ thống cũ và mới.
- Dùng cùng thiết bị, mạng và cấu hình lab khi so sánh.
- Kiểm tra cả desktop và mobile.
- Chạy nhiều lần và xem xu hướng thay vì dựa vào một lần đo.
- Đối chiếu lab data với field data.
- Phân tích ảnh, font, script, API và cache khi chỉ số xấu đi.

### Kiểm tra riêng theo mô hình render

**CSR:** kiểm tra thời gian tải bundle, API, main-thread blocking và thời điểm nội dung chính xuất hiện.

**SSR:** kiểm tra TTFB, thời gian truy vấn dữ liệu và khả năng cache.

**SSG:** kiểm tra tốc độ CDN, tài nguyên tĩnh và độ mới nội dung sau build.

**ISR:** kiểm tra cache hit, revalidation, invalidation và thời gian phục vụ bản cũ.

Không đặt một ngưỡng hiệu năng chung cho mọi template. Xác định ngưỡng nghiệm thu từ baseline, mục tiêu sản phẩm và yêu cầu trải nghiệm.

## 13. Kiểm thử analytics và conversion tracking

Framework mới có thể thay đổi cách tải tag, route change, data layer, consent và event. Một website có thể vẫn nhận traffic nhưng báo cáo chuyển đổi bị mất hoặc đếm trùng.

### Kiểm tra pageview

- Pageview có được ghi khi mở trang trực tiếp không?
- Client-side navigation có tạo pageview theo quy ước không?
- Back/forward có đếm sai hoặc bỏ sót không?
- Page title và URL gửi lên analytics có đúng không?
- Có đếm hai lần khi hydration hoặc route transition không?

### Kiểm tra sự kiện và chuyển đổi

- Form submit.
- Click gọi điện hoặc email.
- Add to cart, begin checkout và purchase.
- Lead, demo request, đăng ký hoặc đặt lịch.
- Các sự kiện tương tác quan trọng khác.

### Kiểm tra consent và attribution

- Consent banner hoạt động theo chính sách.
- Tag không chạy trước khi có sự đồng ý nếu yêu cầu.
- UTM và referrer không bị mất khi chuyển route.
- Cross-domain tracking hoạt động nếu có.
- Event không gửi thông tin cá nhân nhạy cảm ngoài ý muốn.
- Data layer có cấu trúc nhất quán trước và sau migration.

Kiểm tra bằng chế độ debug, network request và báo cáo thử nghiệm. Không dùng dữ liệu production giả để kiểm thử purchase hoặc lead nếu có thể gây sai lệch báo cáo thật.

## 14. Kiểm thử bảo mật, quyền truy cập và cache

Render server-side hoặc cache HTML có thể tạo rủi ro nếu dữ liệu riêng tư bị đưa vào phản hồi công khai.

Kiểm tra:

- Nội dung tài khoản chỉ hiển thị sau xác thực.
- API kiểm tra quyền ở máy chủ, không chỉ ẩn component.
- Cache key không trộn dữ liệu giữa người dùng, locale hoặc tenant.
- Trang cá nhân không bị cache công khai.
- Staging và preview không bị index.
- Robots/noindex của staging không bị giữ lại trong production.
- Không đưa token, session ID hoặc dữ liệu riêng vào URL công khai.
- Lỗi API không làm lộ stack trace hoặc dữ liệu nhạy cảm.

Staging thường cần xác thực hoặc giới hạn truy cập. Noindex có thể là lớp bảo vệ bổ sung nhưng không thay thế xác thực; robots.txt cũng không phải cơ chế bảo mật.

## 15. Kiểm thử trong môi trường staging

Staging giúp kiểm tra trước khi thay đổi ảnh hưởng tới website đang hoạt động. Tuy nhiên, môi trường thử nghiệm phải đủ gần production để kết quả có ý nghĩa.

### Những gì cần giống production

- Cấu hình route và rendering.
- Template, component và dữ liệu đại diện.
- Quy tắc metadata, canonical và robots.
- Cấu hình CDN/cache gần tương đương.
- Asset path và cách tải API.
- Redirect map và status code.
- Locale, hreflang và structured data.

### Những gì cần kiểm soát

- Staging cần được bảo vệ khỏi truy cập công khai không mong muốn.
- Không để staging xuất hiện trong index.
- Dữ liệu thử nghiệm không chứa thông tin khách hàng thật nếu không được phép.
- Analytics cần dùng property/test stream phù hợp.
- Không gửi email, đơn hàng hoặc thanh toán thật khi chạy E2E.

### Kiểm tra URL staging

Nếu dùng hostname staging khác production, canonical có thể tự sinh sai hostname. Hãy kiểm tra cấu hình base URL và bảo đảm production build tạo canonical theo domain thật sau khi triển khai.

Một số hành vi như redirect ở CDN, robots trên domain chính hoặc cookie production không thể xác minh hoàn toàn trong staging. Ghi rõ những kiểm tra cần chạy lại ngay sau phát hành.

## 16. Release gates: điều kiện trước khi phát hành

Release gate là các điều kiện phải đạt trước khi đưa phiên bản mới lên production hoặc mở rộng rollout.

### Gate kỹ thuật và SEO P0

- Trang quan trọng trả status code đúng.
- Không có redirect loop hoặc 5xx diện rộng.
- URL quan trọng không bị robots/noindex sai.
- Nội dung chính có thể crawl và render.
- Canonical và metadata đúng theo từng URL.
- Internal links quan trọng hoạt động.
- Không có mất dữ liệu hoặc rò rỉ thông tin riêng.

### Gate nội dung và indexability

- Các template quan trọng giữ được nội dung và cấu trúc chính.
- Sitemap chỉ chứa URL chuẩn phù hợp.
- Hreflang và structured data không có lỗi nghiêm trọng.
- Trang 404/410 không trở thành soft 404.
- URL cũ có redirect mapping khi cần.

### Gate hiệu năng và tracking

- Không có suy giảm vượt ngưỡng đã thống nhất.
- Không có lỗi JavaScript/API diện rộng.
- Analytics pageview và conversion hoạt động.
- Cache và revalidation đáp ứng yêu cầu độ mới.
- Có dashboard hoặc quy trình theo dõi sau phát hành.

### Ma trận quyết định phát hành

| Kết quả | Quyết định |
|---|---|
| Tất cả P0 PASS, P1 được xử lý hoặc có chấp thuận rõ | Có thể phát hành |
| Có P0 FAIL | Không phát hành |
| Có P1 FAIL ảnh hưởng trang trọng yếu | Sửa và kiểm thử lại trước khi mở rộng |
| Chỉ còn P2 đã ghi nhận owner và thời hạn | Có thể phát hành theo quyết định của người chịu trách nhiệm |
| Không có baseline hoặc không thể xác minh hành vi chính | Chưa đủ bằng chứng để nghiệm thu |

Không dùng “trang mở được” làm điều kiện nghiệm thu duy nhất.

## 17. Rollout, giám sát và rollback

Với website lớn, có thể triển khai theo giai đoạn hoặc theo template nếu kiến trúc cho phép. Mỗi giai đoạn cần có tiêu chí theo dõi và khả năng khôi phục.

### Trước rollout

- Lưu bản build và cấu hình đang chạy.
- Lưu redirect map, robots.txt, sitemap và metadata rules.
- Chuẩn bị dashboard crawl, error, performance và conversion.
- Xác định người trực xử lý sự cố.
- Ghi thời điểm triển khai để đối chiếu dữ liệu.
- Kiểm tra lại URL quan trọng sau khi production sẵn sàng.

### Ngay sau phát hành

- Kiểm tra trang chủ, danh mục, sản phẩm, bài viết và locale chính.
- Kiểm tra status code, redirect và canonical.
- Lấy HTML trực tiếp từ production và xác minh nội dung.
- Chạy crawl smoke test trên nhóm URL ưu tiên.
- Kiểm tra robots.txt, sitemap và tài nguyên render.
- Kiểm tra analytics và các chuyển đổi thử nghiệm phù hợp.
- Theo dõi 4xx/5xx, lỗi JavaScript, API và cache.

### Giai đoạn theo dõi

**Trong vài giờ đầu:** tập trung vào lỗi phát hành, status, render, routing, robots, API và tracking.

**Trong những ngày tiếp theo:** theo dõi crawl log, index reports, sitemap processing, Core Web Vitals và organic landing pages. Dữ liệu Search Console có độ trễ; không kết luận index thất bại chỉ từ một lần kiểm tra ngay sau deploy.

**Trong các tuần tiếp theo:** so sánh clicks, impressions, truy vấn, chuyển đổi và hiệu năng theo template với baseline, đồng thời kiểm tra mùa vụ, SERP và thay đổi thị trường.

### Điều kiện rollback

Rollback hoặc tạm dừng mở rộng khi:

- Trang quan trọng trả lỗi hoặc redirect sai trên diện rộng.
- Nội dung chính không render hoặc bị thiếu.
- Robots/noindex/canonical sai làm mất khả năng index của nhóm URL quan trọng.
- Dữ liệu riêng tư bị cache hoặc hiển thị sai.
- Lỗi JavaScript/API ảnh hưởng nghiêm trọng tới điều hướng hoặc chuyển đổi.
- Hiệu năng vượt ngưỡng rủi ro đã thống nhất và không thể sửa nhanh.
- Tracking mất dữ liệu ở hành động kinh doanh trọng yếu.

Sau rollback, xác minh lại trang, route, metadata, robots và tracking. Không giả định chỉ cần đưa code cũ trở lại là toàn bộ cache/CDN và dữ liệu đã tự khôi phục; kiểm tra các lớp cấu hình và cache liên quan.

## 18. Chẩn đoán các dấu hiệu sau migration

### Organic traffic giảm

Kiểm tra theo thứ tự:

1. Phạm vi giảm: toàn site, một template, một thị trường hay một thiết bị?
2. Clicks hay impressions giảm? CTR hoặc vị trí có thay đổi không?
3. URL cũ có redirect đúng và URL mới có được index không?
4. Nội dung chính, metadata và internal links có còn trong HTML/render không?
5. Canonical, robots, hreflang hoặc sitemap có thay đổi không?
6. Có lỗi 5xx, timeout, JavaScript hoặc API không?
7. Có thay đổi thuật toán, SERP, mùa vụ hoặc nhu cầu thị trường không?

### Trang được crawl nhưng không được index

Kiểm tra:

- Nội dung có đủ giá trị và độc lập không?
- Canonical có trỏ sang URL khác không?
- Có noindex hoặc status bất thường không?
- Trang có gần giống nhiều URL khác không?
- HTML và DOM sau render có nội dung chính không?
- Internal links và sitemap có nhất quán không?

### Trang có impressions nhưng clicks giảm

Kiểm tra title, description, snippet, vị trí, truy vấn và bố cục SERP. Không mặc định nguyên nhân là rendering nếu nội dung và index vẫn bình thường.

### Core Web Vitals suy giảm

Phân tích theo metric và template:

- LCP: ảnh hero, font, server response, CSS và thời điểm tải nội dung chính.
- INP: bundle JavaScript, long tasks, event handlers và hydration.
- CLS: ảnh thiếu kích thước, font swap, nội dung chèn muộn.
- TTFB: SSR, API, cache miss và truy vấn dữ liệu.

### Analytics giảm nhưng Search Console ổn định

Kiểm tra tag, consent, route-change pageview, event, attribution và data layer. Có thể traffic tìm kiếm vẫn đến nhưng hệ thống analytics không ghi nhận đúng.

## 19. Ví dụ kế hoạch kiểm thử cho migration React sang framework hỗ trợ SSR

Giả sử một website bán thiết bị đang dùng CSR. Nhóm chuyển sang framework hỗ trợ SSR và static generation. URL dự kiến giữ nguyên, nhưng router, metadata, data fetching và cách tạo HTML thay đổi.

### Phạm vi

- Trang chủ.
- Danh mục.
- Chi tiết sản phẩm.
- Bài hướng dẫn.
- Trang tìm kiếm nội bộ.
- Tài khoản khách hàng.

### Mục tiêu

- Giữ nguyên URL và khả năng truy cập trang hiện tại.
- Nội dung chính có trong HTML ban đầu đối với trang công khai quan trọng.
- Metadata, canonical và structured data đúng theo URL.
- Menu, breadcrumb và liên kết sản phẩm hoạt động.
- Giá và tồn kho không cũ hơn giới hạn dữ liệu mà dự án chấp nhận.
- Hiệu năng không suy giảm vượt ngưỡng dự án.
- Analytics và chuyển đổi tiếp tục ghi nhận.

### Bộ kiểm thử mẫu

| ID | Hạng mục | Thao tác | Kết quả mong đợi | Ưu tiên |
|---|---|---|---|---|
| SEO-001 | HTML trang danh mục | Lấy response HTML trực tiếp | H1, mô tả và liên kết sản phẩm có trong HTML | P0 |
| SEO-002 | Trang sản phẩm | Mở URL trực tiếp và refresh | Nội dung, giá, canonical đúng | P0 |
| SEO-003 | Routing | Mở URL cũ | Trang tải đúng, không redirect ngoài dự kiến | P0 |
| SEO-004 | Metadata | Kiểm tra nhiều URL cùng template | Title/description/canonical riêng và đúng | P0 |
| SEO-005 | Internal links | Crawl menu và breadcrumb | Không có link hỏng, URL chuẩn được dùng | P0 |
| SEO-006 | Structured data | Validate trang sản phẩm | Product/Offer khớp nội dung hiển thị | P1 |
| SEO-007 | JavaScript | Tắt JS hoặc mô phỏng lỗi API | Nội dung chính không biến mất ngoài dự kiến | P1 |
| SEO-008 | Performance | Đo mobile và desktop | Đạt ngưỡng dự án | P1 |
| SEO-009 | Analytics | Mở trang và chuyển route | Pageview không thiếu hoặc trùng | P1 |
| SEO-010 | Conversion | Thực hiện luồng thử nghiệm | Event ghi nhận đúng | P0 |
| SEO-011 | Trang lỗi | Truy cập URL không tồn tại | HTTP 404/410 phù hợp | P0 |
| SEO-012 | Account | Truy cập khi chưa đăng nhập | Không lộ dữ liệu, cache đúng | P0 |

### Quyết định render

- Bài hướng dẫn: SSG hoặc ISR.
- Danh mục: ISR hoặc SSR có cache.
- Sản phẩm: SSR/ISR kết hợp dữ liệu giá và tồn kho theo yêu cầu cập nhật.
- Tìm kiếm nội bộ: CSR hoặc SSR và có chính sách index riêng.
- Tài khoản: CSR sau xác thực hoặc SSR riêng tư có cache an toàn.

### Phát hành

1. Chạy crawl baseline trên website cũ.
2. Chạy bộ test trên staging.
3. So sánh HTML, DOM, metadata, URL và performance.
4. Sửa toàn bộ lỗi P0 và các lỗi P1 trọng yếu.
5. Lưu build cũ và cấu hình rollback.
6. Phát hành production.
7. Chạy smoke test trên các URL ưu tiên.
8. Theo dõi lỗi, crawl, index, traffic và chuyển đổi theo lịch.

Đây là ví dụ minh họa. Mỗi dự án cần điều chỉnh URL, ngưỡng nghiệm thu, công cụ và người phụ trách theo hệ thống thực tế.

## 20. Mẫu kế hoạch kiểm thử SEO cho frontend migration

~~~text
TÊN DỰ ÁN:
Framework hiện tại:
Framework mới:
Ngày dự kiến phát hành:
Owner kỹ thuật:
Owner SEO:
Owner QA:

1. PHẠM VI
- Route/template thay đổi:
- URL có thay đổi:
- Rendering strategy thay đổi:
- Metadata/routing thay đổi:
- Asset/CDN/API thay đổi:
- Locale/market bị ảnh hưởng:
- Analytics/tracking bị ảnh hưởng:

2. BASELINE
- Crawl snapshot:
- URL quan trọng:
- Search Console:
- Analytics/conversion:
- Core Web Vitals:
- Error/log/cache:

3. TEST MATRIX
- URL/routing/redirect:
- HTML ban đầu:
- DOM sau render:
- Metadata/canonical/robots:
- Internal links/breadcrumb/pagination:
- Structured data:
- Hreflang:
- Performance:
- Analytics/conversion:
- Security/cache:

4. RELEASE GATES
- P0 PASS:
- P1 xử lý hoặc chấp thuận:
- Performance threshold:
- Tracking verified:
- Rollback ready:
- Người phê duyệt:

5. POST-RELEASE
- Smoke test:
- Crawl comparison:
- Error monitoring:
- Index monitoring:
- Organic performance:
- Conversion:
- Lịch review:

6. ISSUE LOG
- Test ID:
- Mô tả lỗi:
- Mức độ:
- URL/template:
- Bằng chứng:
- Owner:
- Cách sửa:
- Retest result:
~~~

## 21. Những sai lầm thường gặp

- **Chỉ kiểm tra giao diện:** bỏ sót HTML ban đầu, metadata và status code.
- **Chỉ test trang chủ:** không phát hiện lỗi riêng của template sản phẩm, bài viết hoặc locale.
- **Không lưu baseline:** không biết hệ thống mới đã làm thay đổi điều gì.
- **Chỉ dùng staging screenshot:** không kiểm tra phản hồi HTTP và crawler rendering.
- **Bỏ qua URL cũ:** làm mất traffic, backlink và liên kết đã tồn tại.
- **Không test refresh trực tiếp:** route hoạt động qua client navigation nhưng lỗi khi request trực tiếp.
- **Không kiểm tra canonical theo URL:** nhiều trang cùng trỏ về một canonical sai.
- **Chặn staging nhưng quên production:** robots/noindex staging bị triển khai nhầm.
- **Không kiểm tra CDN và cache:** nội dung cũ hoặc sai locale tiếp tục được phân phối.
- **Không kiểm tra analytics:** traffic vẫn đến nhưng conversion tracking bị mất.
- **Đánh giá index quá sớm:** Search Console và crawler cần thời gian cập nhật sau phát hành.
- **Không có rollback:** lỗi nghiêm trọng kéo dài trong khi nhóm chưa có đường khôi phục.
- **Đặt ngưỡng chung cho mọi trang:** bỏ qua khác biệt về template và mục tiêu.
- **Không ghi bằng chứng:** lỗi không thể tái hiện hoặc xác nhận đã sửa.

## Checklist kiểm thử SEO khi thay đổi framework frontend

- [ ] Đã xác định phạm vi migration và các rủi ro SEO.
- [ ] Đã lưu baseline crawl, Search Console, analytics và performance.
- [ ] Đã chọn URL đại diện cho tất cả template và thị trường quan trọng.
- [ ] Đã lập ma trận test case với owner, mức ưu tiên và bằng chứng.
- [ ] URL cũ, routing mới và redirect hoạt động đúng.
- [ ] HTML ban đầu chứa nội dung chính và metadata cần thiết.
- [ ] DOM sau render có nội dung, liên kết và trạng thái đúng.
- [ ] Direct access, refresh, back/forward và client navigation đều hoạt động.
- [ ] Title, description, canonical và robots đúng theo từng URL.
- [ ] Internal links, breadcrumb, pagination và sitemap nhất quán.
- [ ] Structured data và hreflang hợp lệ.
- [ ] CSS, JavaScript, ảnh, API và tài nguyên thiết yếu tải được.
- [ ] 404/410, redirect và lỗi server trả status phù hợp.
- [ ] Core Web Vitals và hiệu năng đạt ngưỡng dự án.
- [ ] Analytics, consent và conversion tracking đã được xác minh.
- [ ] Cache không làm lộ dữ liệu hoặc trộn locale/người dùng.
- [ ] Tất cả lỗi P0 đã được xử lý trước phát hành.
- [ ] Có bản build cũ, rollback plan và người trực.
- [ ] Đã chạy production smoke test sau phát hành.
- [ ] Có lịch theo dõi crawl, index, traffic và conversion.

## Ghi nhớ

Thay đổi framework frontend là thay đổi có thể ảnh hưởng đồng thời tới URL, rendering, metadata, liên kết, hiệu năng và tracking. Hãy lập baseline trước migration, kiểm thử theo từng template và URL có rủi ro cao, so sánh HTML ban đầu với DOM sau render, xác minh status/redirect/canonical/robots/hreflang/schema và đo Core Web Vitals. Đặt release gates rõ ràng, chuẩn bị rollback và kiểm tra production ngay sau phát hành. Sau đó theo dõi crawl, index, organic performance và chuyển đổi trong khoảng thời gian đủ để dữ liệu cập nhật. Một migration chỉ được nghiệm thu khi cả chức năng, khả năng khám phá, tín hiệu SEO và dữ liệu đo lường đều được xác minh.
