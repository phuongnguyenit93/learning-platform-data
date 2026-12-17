# Theo dõi sitemap, crawl stats và thông tin xử lý tài nguyên

Trong SEO Fundamentals, Google Search Console giúp chủ website quan sát cách Google phát hiện URL, đọc sitemap, thu thập dữ liệu và xử lý trang trong quá trình lập chỉ mục. Ba nhóm thông tin cần theo dõi thường xuyên là báo cáo Sitemaps, Crawl stats và dữ liệu kiểm tra URL cùng tài nguyên được tải khi Google render trang.

Các báo cáo này trả lời những câu hỏi khác nhau. Sitemap cho Google biết những URL mà website muốn đề xuất thu thập và lập chỉ mục. Crawl stats cho biết hoạt động thu thập dữ liệu mà Google thực hiện trên website trong khoảng thời gian báo cáo. URL Inspection và phần xem trang đã thu thập giúp kiểm tra một URL cụ thể, trạng thái fetch, khả năng lập chỉ mục và những tài nguyên cần thiết để render nội dung. Không báo cáo nào tự bảo đảm một URL sẽ được lập chỉ mục hoặc đạt thứ hạng nhất định.

## 1. Phân biệt sitemap, crawl stats và thông tin xử lý tài nguyên

| Nguồn trong Search Console | Câu hỏi chính | Phạm vi quan sát | Giới hạn |
|---|---|---|---|
| Sitemaps | Google đã đọc sitemap nào và phát hiện bao nhiêu URL? | Tệp sitemap được gửi hoặc phát hiện cho property | URL trong sitemap không mặc nhiên được crawl, lập chỉ mục hoặc xếp hạng |
| Crawl stats | Googlebot đang gửi yêu cầu đến website với tần suất và phản hồi ra sao? | Hoạt động crawl của Google đối với host/property trong báo cáo | Không phải danh sách đầy đủ URL đã lập chỉ mục và không phải công cụ điều khiển crawl budget |
| URL Inspection | Một URL cụ thể có thể được truy cập, render và lập chỉ mục theo trạng thái nào? | Một URL tại thời điểm kiểm tra và thông tin lần crawl được báo cáo | Live test không bảo đảm Google sẽ lập chỉ mục URL sau đó |
| Page indexing | Những URL đã biết được phân loại lập chỉ mục hoặc loại trừ ra sao? | Nhóm URL theo trạng thái mà Search Console báo cáo | Dữ liệu có thể có độ trễ và không thay thế kiểm tra URL cụ thể |
| Thông tin tài nguyên/render | Google có tải được HTML, CSS, JavaScript và tài nguyên cần để hiển thị trang không? | Trang được kiểm tra và các tài nguyên liên quan mà công cụ ghi nhận | Kết quả phụ thuộc thời điểm, môi trường và khả năng truy cập của tài nguyên bên thứ ba |

Hãy dùng các báo cáo như một chuỗi kiểm tra. Sitemap giúp xác định URL dự kiến; Crawl stats cho thấy Google có đang truy cập host và loại tài nguyên đó hay không; URL Inspection giúp tìm hiểu trạng thái của URL cụ thể; phần xem trang đã thu thập giúp phát hiện lỗi render hoặc tài nguyên bị chặn. Nếu số URL trong sitemap khác số URL được lập chỉ mục, cần điều tra nguyên nhân thay vì cố làm cho hai con số bằng nhau.

## 2. Chuẩn bị trước khi theo dõi

Trước khi phân tích, xác nhận đúng Search Console property và quyền truy cập. Domain property bao quát các giao thức và subdomain thuộc domain đã xác minh; URL-prefix property chỉ bao quát tiền tố URL cụ thể. Nếu website có cả `http`, `https`, `www`, non-`www` hoặc nhiều subdomain, hãy biết mình đang xem phạm vi nào để tránh kết luận thiếu dữ liệu.

Ghi nhận các thông tin nền:

- Property đang theo dõi và loại xác minh.
- Host chính thức, biến thể domain và giao thức được chuyển hướng về host chuẩn.
- Sitemap index, sitemap con và đường dẫn thực tế của từng tệp.
- Tổng số URL dự kiến theo loại trang: sản phẩm, danh mục, bài viết, trang địa phương hoặc trang hỗ trợ.
- Các thay đổi gần đây về CMS, cấu trúc URL, robots.txt, canonical, JavaScript, CDN và máy chủ.
- Khoảng thời gian deploy, migration, sự cố hosting hoặc thay đổi chính sách crawl.
- Nhóm URL quan trọng với doanh thu, khách hàng tiềm năng hoặc nhu cầu tìm kiếm.

Nên lưu một mốc baseline trước khi thay đổi. Ghi lại trạng thái sitemap, số URL được phát hiện, các chỉ số Crawl stats, lỗi host và trạng thái của một nhóm URL mẫu. Baseline giúp so sánh sau deploy và tránh nhầm biến động thông thường với sự cố.

## 3. Theo dõi và quản lý sitemap

### Vai trò của sitemap

Sitemap là tệp liệt kê những URL mà website muốn công cụ tìm kiếm khám phá. Sitemap đặc biệt hữu ích với website lớn, website có nhiều nội dung mới, cấu trúc liên kết sâu hoặc các trang không dễ được tìm thấy qua điều hướng thông thường.

Sitemap hỗ trợ khám phá URL nhưng không phải lệnh lập chỉ mục. Google có thể chọn không crawl hoặc không lập chỉ mục một URL trong sitemap nếu trang bị chặn, chuyển hướng, trả lỗi, canonical sang URL khác, nội dung không đủ giá trị hoặc không phù hợp để lập chỉ mục.

### Nguyên tắc chọn URL đưa vào sitemap

Chỉ nên đưa vào sitemap những URL chuẩn mà website muốn được lập chỉ mục và có thể truy cập bình thường. Trước khi đưa một URL vào, kiểm tra:

- URL trả về mã HTTP 200 và phục vụ nội dung chính.
- URL không bị chặn thu thập dữ liệu ngoài ý muốn.
- Trang không có chỉ thị `noindex` nếu mục tiêu là lập chỉ mục.
- Canonical trỏ về chính URL đó hoặc phản ánh đúng phiên bản chuẩn mà website muốn lập chỉ mục.
- URL không phải trang redirect, URL lỗi, trang tìm kiếm nội bộ hoặc biến thể tham số không có giá trị độc lập.
- Nội dung có mục đích và giá trị riêng, phù hợp với người dùng.

Không đưa mọi URL mà CMS tạo ra vào sitemap. Ví dụ, website thương mại điện tử có thể sinh hàng nghìn URL bộ lọc, sắp xếp, phiên tìm kiếm hoặc tham số theo dõi. Chỉ những trang lọc có giá trị tìm kiếm độc lập và được thiết kế để lập chỉ mục mới nên xuất hiện trong sitemap.

### Cấu trúc và giới hạn tệp

Sitemap XML thường dùng cấu trúc `urlset` cho danh sách URL và `sitemapindex` để liệt kê nhiều sitemap con. Một tệp sitemap đơn lẻ có giới hạn tối đa 50.000 URL hoặc 50 MB khi chưa nén. Website vượt giới hạn nên chia thành nhiều tệp và dùng sitemap index.

Ví dụ sitemap đơn giản:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://example.com/vi/danh-muc/</loc>
    <lastmod>2026-12-10</lastmod>
  </url>
  <url>
    <loc>https://example.com/vi/huong-dan/kiem-tra-san-pham/</loc>
    <lastmod>2026-12-12</lastmod>
  </url>
</urlset>
```

`lastmod` nên phản ánh thời điểm nội dung chính được cập nhật đáng kể. Không thay ngày này mỗi lần chạy job hoặc deploy nếu nội dung không đổi. Giá trị không chính xác làm giảm độ tin cậy của tín hiệu cập nhật và khó giúp công cụ tìm kiếm xác định URL nào thực sự mới.

Với website có nhiều loại nội dung, có thể tách sitemap theo nhóm để dễ theo dõi, chẳng hạn `sitemap-products.xml`, `sitemap-categories.xml`, `sitemap-articles.xml` và `sitemap-locations.xml`. Cách chia cần phản ánh cấu trúc quản trị và giúp khoanh vùng lỗi; không nhất thiết tạo một sitemap cho mỗi thư mục nhỏ.

### Gửi sitemap trong Search Console

Trong property phù hợp, mở báo cáo Sitemaps, nhập URL sitemap hoặc sitemap index rồi gửi. Nếu website khai báo sitemap trong `robots.txt`, Google cũng có thể phát hiện tệp qua chỉ dẫn đó. Việc gửi lại một sitemap không phải cách yêu cầu Google lập chỉ mục ngay lập tức.

Sau khi gửi, theo dõi các thông tin chính:

- **Sitemap URL:** đường dẫn tệp được gửi hoặc phát hiện.
- **Type:** loại sitemap mà Search Console nhận diện, chẳng hạn sitemap XML hoặc sitemap index.
- **Submitted:** thời điểm sitemap được gửi.
- **Last read:** lần gần nhất Google đọc sitemap theo báo cáo.
- **Status:** kết quả xử lý, ví dụ thành công hoặc có lỗi.
- **Discovered URLs:** số URL được phát hiện từ sitemap; đây không phải số URL đã lập chỉ mục.

Tên trường và cách trình bày có thể thay đổi theo phiên bản giao diện. Khi báo cáo có lỗi, mở chi tiết để xem tệp nào hoặc URL nào liên quan; không chỉ ghi lại trạng thái tổng.

### Diễn giải trạng thái sitemap

| Trạng thái/hiện tượng | Có thể có nghĩa gì | Việc cần kiểm tra |
|---|---|---|
| Success | Google đọc và xử lý sitemap thành công | Kiểm tra số URL phát hiện, tính hợp lệ của danh sách và trạng thái lập chỉ mục riêng |
| Couldn't fetch | Google không lấy được tệp sitemap tại thời điểm thử | Kiểm tra mã HTTP, DNS, TLS, máy chủ, CDN, robots.txt, quyền truy cập và URL tệp |
| Has errors | Tệp có thể đọc nhưng một phần cấu trúc hoặc URL có vấn đề | Mở chi tiết lỗi, kiểm tra XML, namespace, URL sai định dạng, URL ngoài phạm vi hoặc phản hồi không hợp lệ |
| Không thấy URL được phát hiện như kỳ vọng | Tệp có thể rỗng, sai sitemap index, URL không hợp lệ hoặc chưa được đọc lại | Mở tệp trực tiếp, kiểm tra nội dung và thời điểm Last read |
| Số URL phát hiện cao nhưng ít URL được lập chỉ mục | Sitemap được đọc nhưng nhiều URL không được chọn lập chỉ mục | Đối chiếu Page indexing, canonical, noindex, chất lượng nội dung và trạng thái crawl |

Một sitemap có trạng thái Success vẫn có thể chứa URL không nên lập chỉ mục. Ngược lại, URL có thể được Google khám phá qua liên kết nội bộ hoặc nguồn khác ngay cả khi không nằm trong sitemap. Vì vậy, không dùng trạng thái sitemap làm kết luận duy nhất về sức khỏe index.

### Sitemap và robots.txt

Có thể khai báo sitemap trong `robots.txt` bằng chỉ dẫn `Sitemap:` trỏ đến URL tuyệt đối của tệp. Robots.txt điều khiển việc crawler được phép yêu cầu đường dẫn nào; nó không phải cơ chế bảo đảm URL không xuất hiện trong chỉ mục. Nếu cần loại một trang khỏi kết quả tìm kiếm, dùng chỉ thị lập chỉ mục phù hợp trên trang có thể được crawl, hoặc xử lý URL theo mục tiêu thực tế.

Không chặn đường dẫn sitemap trong robots.txt. Nếu chặn trang bằng robots.txt, Google có thể không đọc được `noindex` trong HTML của trang đó. Nếu sitemap liệt kê URL nhưng robots.txt chặn URL, website đang gửi tín hiệu không nhất quán: đề xuất URL để khám phá nhưng đồng thời ngăn bot tải nội dung.

## 4. Đọc và diễn giải Crawl stats

### Crawl stats cho biết điều gì?

Báo cáo Crawl stats trong phần Settings của Search Console mô tả hoạt động crawl của Google đối với website. Báo cáo thường cung cấp tổng quan số yêu cầu crawl, dung lượng tải xuống, thời gian phản hồi trung bình, trạng thái host và các phân nhóm yêu cầu.

Các chỉ số cần hiểu:

- **Total crawl requests:** số yêu cầu crawl được ghi nhận trong khoảng thời gian báo cáo.
- **Total download size:** tổng dung lượng dữ liệu được tải trong các yêu cầu được báo cáo.
- **Average response time:** thời gian phản hồi trung bình của máy chủ đối với các yêu cầu crawl.
- **Host status:** tình trạng Google truy cập host, bao gồm các vấn đề liên quan đến DNS, kết nối máy chủ hoặc khả năng tải robots.txt khi được báo cáo.
- **Crawl request breakdown:** phân nhóm yêu cầu theo phản hồi, loại tệp, mục đích crawl và loại Googlebot.

Đọc xu hướng theo thời gian thay vì kết luận từ một ngày đơn lẻ. Số yêu cầu tăng có thể do website xuất bản nhiều URL mới, thay đổi nội dung, tăng số trang được khám phá hoặc Google cần thu thập lại sau một đợt deploy. Số yêu cầu giảm có thể là bình thường nếu website ít thay đổi, hoặc đáng điều tra nếu đồng thời có lỗi host, URL quan trọng không được crawl và hiệu suất tìm kiếm suy giảm.

### Phân tích theo phản hồi HTTP

Nhóm phản hồi giúp nhận diện Googlebot đang nhận loại kết quả nào khi truy cập website:

| Nhóm phản hồi | Cách diễn giải | Hướng kiểm tra |
|---|---|---|
| 200 | Máy chủ trả nội dung thành công | Kiểm tra nội dung, canonical, robots và khả năng render; 200 không đồng nghĩa URL được lập chỉ mục |
| 3xx | URL chuyển hướng | Kiểm tra đích, chuỗi redirect, vòng lặp và liên kết nội bộ còn trỏ đến URL cũ không |
| 4xx | URL không tìm thấy hoặc yêu cầu không được phép | Phân biệt 404/410 hợp lệ với URL quan trọng bị lỗi, 401/403 hoặc chặn ngoài ý muốn |
| 5xx | Máy chủ gặp lỗi khi xử lý yêu cầu | Kiểm tra log, tải máy chủ, timeout, CDN, ứng dụng và thời gian sự cố |
| DNS/network errors | Google gặp khó khăn khi phân giải hoặc kết nối host | Kiểm tra DNS, TLS, firewall, CDN, routing và tính ổn định của hạ tầng |
| Robots-related | Google không tải hoặc không đọc được robots.txt như mong đợi | Kiểm tra URL robots.txt, mã phản hồi, nội dung, cú pháp và khả năng truy cập |

Một tỷ lệ 3xx hoặc 404 nhất định có thể xuất hiện tự nhiên khi website thay URL hoặc loại bỏ nội dung. Điều cần quan tâm là những URL nào đang trả phản hồi đó và có đường dẫn nội bộ, giá trị tìm kiếm hoặc vai trò kinh doanh hay không.

### Phân tích theo loại tệp

Crawl stats có thể phân loại yêu cầu theo loại tài nguyên như HTML, hình ảnh, JavaScript, CSS, PDF hoặc các loại tệp khác. Phân nhóm này giúp hiểu Google đang dành yêu cầu cho nội dung nào.

Nếu yêu cầu HTML thấp nhưng yêu cầu tài nguyên tăng mạnh, hãy xem website có tạo nhiều URL tài nguyên, query string hoặc phiên bản ảnh không. Nếu CSS và JavaScript thường xuyên lỗi, cần kiểm tra khả năng render trang. Nếu hình ảnh chiếm phần lớn dung lượng, kiểm tra kích thước, định dạng, biến thể và cách phân phối; tuy nhiên, không kết luận hình ảnh làm cạn crawl budget chỉ từ tỷ trọng dung lượng.

### Phân tích theo mục đích và loại Googlebot

Mục đích crawl có thể cho thấy Google đang làm mới dữ liệu đã biết hay khám phá nội dung mới. Loại Googlebot giúp phân biệt các hoạt động như crawl trang web, hình ảnh hoặc những loại tài nguyên khác được báo cáo.

Nếu một đợt crawl tăng sau migration, hãy đối chiếu với số URL cũ, redirect và URL mới. Nếu bot hình ảnh truy cập nhiều hơn sau khi thay đổi thư viện ảnh, kiểm tra sitemap hình ảnh, URL ảnh và phản hồi máy chủ. Nếu nhiều loại bot gặp cùng lỗi host, ưu tiên điều tra hạ tầng thay vì sửa riêng từng URL.

### Đánh giá Host status

Host status giúp nhận biết Google có gặp vấn đề khi truy cập máy chủ hay không. Các phần được báo cáo có thể liên quan đến DNS resolution, kết nối máy chủ và việc tải robots.txt.

Khi trạng thái host có vấn đề:

1. Kiểm tra website có truy cập bình thường từ mạng bên ngoài hay không.
2. Kiểm tra DNS record, thời gian phân giải, chứng chỉ TLS và các thay đổi gần đây.
3. Đối chiếu log máy chủ/CDN tại thời điểm Google ghi nhận lỗi.
4. Kiểm tra firewall, WAF, rate limit và quy tắc chặn user-agent/IP.
5. Xác nhận robots.txt trả về nội dung hợp lệ và ổn định.
6. Kiểm tra lại sau khi hạ tầng được khôi phục.

Không cho phép mọi yêu cầu không xác định chỉ để làm giảm lỗi crawl. Cần xác minh danh tính crawler theo hướng dẫn chính thức và phối hợp với đội hạ tầng để bảo đảm bot hợp lệ có thể truy cập.

## 5. Hiểu crawl demand, crawl capacity và crawl budget

Google quyết định tần suất crawl dựa trên nhiều yếu tố, trong đó có nhu cầu thu thập dữ liệu và khả năng máy chủ đáp ứng. Website có nội dung cập nhật thường xuyên hoặc nhiều URL có thể được crawl nhiều hơn; máy chủ chậm hoặc lỗi có thể khiến hoạt động crawl bị điều chỉnh.

Không nên coi số crawl requests trong Search Console là một quota cố định mà website phải đạt. Crawl budget là khái niệm hữu ích chủ yếu với website rất lớn hoặc có nhiều URL được tạo liên tục. Với website nhỏ và vừa, vấn đề thường nằm ở khả năng khám phá, chất lượng URL, liên kết nội bộ, trạng thái index và hiệu suất máy chủ hơn là thiếu một con số crawl budget.

Khi cần tối ưu crawl cho website lớn:

- Hạn chế tạo URL trùng lặp từ filter, sort, search nội bộ và tham số không cần thiết.
- Giữ sitemap tập trung vào URL chuẩn có giá trị.
- Liên kết nội bộ rõ ràng đến nội dung quan trọng.
- Xử lý redirect chain, URL lỗi và soft 404.
- Dùng robots.txt có chủ đích với các không gian URL không cần crawl, sau khi hiểu tác động và không dùng nó để thay `noindex`.
- Duy trì máy chủ ổn định, giảm timeout và phản hồi 5xx.
- Đảm bảo các trang cập nhật quan trọng có đường dẫn khám phá và thông tin cập nhật đáng tin cậy.

Không chặn một thư mục chỉ vì crawler đang yêu cầu nhiều URL trong đó trước khi xác minh các URL có cần Google truy cập để thấy canonical, noindex hoặc nội dung hay không. Một quy tắc robots quá rộng có thể làm mất khả năng đọc tín hiệu quan trọng.

## 6. Kiểm tra URL Inspection và trạng thái fetch

URL Inspection giúp kiểm tra một URL cụ thể trong property. Báo cáo có thể cho biết URL có được Google biết đến, trạng thái lập chỉ mục, lần crawl được ghi nhận, canonical do website khai báo và canonical Google chọn, cùng thông tin về khả năng truy cập trang.

Phân biệt hai thao tác:

- **Dữ liệu đã lập chỉ mục:** phản ánh thông tin Google lưu trong chỉ mục từ lần xử lý trước. Đây là trạng thái được báo cáo, có thể chưa phản ánh thay đổi vừa triển khai.
- **Test Live URL:** yêu cầu Google kiểm tra URL hiện tại để xem có thể truy cập và xử lý hay không. Kết quả này không bảo đảm URL sẽ được lập chỉ mục hoặc xuất hiện trên kết quả tìm kiếm.

Khi kiểm tra, chú ý:

- URL có được phép crawl không?
- Fetch có thành công không và máy chủ trả mã gì?
- Trang có cho phép lập chỉ mục không?
- Canonical do website khai báo có đúng không?
- Google chọn canonical nào?
- Nội dung chính có hiện diện trong phiên bản được render không?
- Có tài nguyên quan trọng nào không tải được không?

Nếu URL Inspection báo “URL is not on Google”, hãy đọc lý do cụ thể và kiểm tra xem trang có thực sự cần lập chỉ mục không. Một URL tham số, trang lọc không có giá trị độc lập hoặc trang đã bị loại bỏ có thể không cần xuất hiện trong chỉ mục. Không gửi yêu cầu lập chỉ mục lặp lại cho mọi URL khi nguyên nhân gốc chưa được xử lý.

## 7. Kiểm tra tài nguyên và quá trình render

### Vì sao tài nguyên ảnh hưởng đến việc xử lý trang?

Google cần lấy và xử lý các tài nguyên cần thiết để hiểu trang. HTML chứa nội dung, liên kết và chỉ thị; CSS ảnh hưởng cách trình bày; JavaScript có thể tạo hoặc thay đổi nội dung; hình ảnh và các tài nguyên khác có thể cung cấp thông tin quan trọng. Nếu tài nguyên cần thiết bị chặn, lỗi hoặc chỉ tải được trong một số điều kiện, nội dung Google nhìn thấy có thể khác với trải nghiệm người dùng.

Các tình huống thường gặp:

- CSS hoặc JavaScript bị chặn bởi robots.txt hoặc trả 403.
- JavaScript phụ thuộc API bên thứ ba nhưng API timeout hoặc từ chối yêu cầu.
- Nội dung chính chỉ xuất hiện sau thao tác người dùng như click, cuộn hoặc nhập liệu.
- Tài nguyên được tải từ domain khác nhưng domain đó gặp lỗi DNS, TLS hoặc giới hạn truy cập.
- CDN trả phiên bản khác nhau theo user-agent, khu vực hoặc cookie.
- JavaScript lỗi khiến nội dung, liên kết hoặc dữ liệu sản phẩm không được render.

Không phải mọi tài nguyên bị lỗi đều làm trang không thể lập chỉ mục. Cần xác định tài nguyên đó có cần để hiển thị nội dung chính, liên kết hoặc thông tin quan trọng hay chỉ là phần trang trí.

### Dùng URL Inspection để xem trang đã kiểm tra

Sau khi kiểm tra URL hoặc chạy Live Test, mở phần xem trang đã kiểm tra nếu có. Tùy giao diện và loại kết quả, Search Console có thể cung cấp ảnh chụp, HTML đã render và thông tin bổ sung về tài nguyên hoặc thông báo JavaScript.

Đối chiếu:

1. Nội dung chính có xuất hiện trong HTML đã render không?
2. Tiêu đề, mô tả, liên kết nội bộ và dữ liệu quan trọng có được tạo đúng không?
3. Ảnh chụp có thể hiện trạng thái trang gần với trải nghiệm người dùng không?
4. Có CSS/JS hoặc tài nguyên cần thiết nào bị chặn, lỗi hoặc không tải không?
5. Có thông báo JavaScript nào liên quan trực tiếp đến phần nội dung bị thiếu không?
6. Kết quả Live Test có khác với dữ liệu lần crawl đã lập chỉ mục không?

Ảnh chụp là một góc nhìn tại thời điểm kiểm tra, không phải bản sao hoàn chỉnh của mọi trạng thái tương tác. Nếu trang cần thao tác để hiển thị nội dung, hãy kiểm tra thiết kế tải nội dung và bảo đảm thông tin quan trọng có thể được phát hiện mà không phụ thuộc vào hành động không được thực hiện trong quá trình render.

### Phân biệt tài nguyên quan trọng và không quan trọng

| Tài nguyên | Tác động có thể có | Hướng xử lý |
|---|---|---|
| JavaScript tạo nội dung chính | Google có thể không thấy phần nội dung hoặc liên kết nếu script lỗi | Kiểm tra render, API, lỗi console và cách tải nội dung; cân nhắc cung cấp nội dung chính trong HTML |
| CSS bố cục chính | Trang có thể hiển thị sai hoặc khó đọc trong ảnh chụp | Kiểm tra khả năng tải, phản hồi và quy tắc robots; đánh giá mức ảnh hưởng đến hiểu nội dung |
| Ảnh sản phẩm hoặc sơ đồ mang thông tin | Người dùng và công cụ có thể thiếu thông tin trực quan quan trọng | Kiểm tra URL ảnh, phản hồi, kích thước, thuộc tính alt và sitemap ảnh khi phù hợp |
| Script analytics hoặc quảng cáo | Có thể ảnh hưởng đo lường hoặc quảng cáo, nhưng thường không phải nội dung chính | Xử lý riêng mục tiêu analytics/ads; không mặc định là lỗi index |
| Widget bên thứ ba | Có thể cung cấp review, bản đồ, giá hoặc nội dung phụ | Kiểm tra nội dung cốt lõi có phụ thuộc hoàn toàn vào widget không và tài nguyên có ổn định không |

Không cần mở quyền cho mọi tài nguyên hoặc domain bên thứ ba. Chỉ sửa những tài nguyên cần thiết để người dùng và Google truy cập nội dung chính một cách ổn định. Tuân thủ quyền riêng tư và chính sách bảo mật khi điều chỉnh tài nguyên bên ngoài.

### Kiểm tra robots và các lớp chặn

Một tài nguyên có thể không tải do nhiều lớp:

- Quy tắc `robots.txt` chặn đường dẫn tài nguyên.
- Máy chủ trả 401/403 hoặc yêu cầu cookie/đăng nhập.
- CDN/WAF chặn bot hợp lệ hoặc giới hạn tốc độ.
- CORS hoặc cấu hình API không cho phép yêu cầu cần thiết.
- DNS, TLS hoặc mạng không ổn định.
- JavaScript yêu cầu token hoặc phiên người dùng không có trong môi trường crawl.

Kiểm tra log và phản hồi thực tế để phân biệt nguyên nhân. Không dùng `robots.txt` để bảo vệ dữ liệu riêng tư; robots.txt là chỉ dẫn crawl công khai, không phải cơ chế kiểm soát truy cập. Nội dung nhạy cảm cần xác thực và kiểm soát quyền ở tầng máy chủ.

## 8. Kết hợp sitemap, crawl stats và URL Inspection để chẩn đoán

Các nguồn sẽ hữu ích hơn khi được đối chiếu theo cùng nhóm URL và cùng khoảng thời gian.

| Hiện tượng | Sitemaps | Crawl stats | URL Inspection/Resource view | Hướng điều tra |
|---|---|---|---|---|
| Sitemap Success nhưng URL không được index | URL được phát hiện | Có thể có hoặc không có yêu cầu crawl | Kiểm tra noindex, canonical, fetch, nội dung render và trạng thái index | Xác định URL có giá trị độc lập và đủ điều kiện lập chỉ mục không |
| URL quan trọng chưa được crawl | Kiểm tra URL có trong sitemap và sitemap đã được đọc | Xem crawl requests, loại URL và host status | Kiểm tra URL có thể truy cập, robots và liên kết khám phá | Sửa sitemap, internal links, robots hoặc lỗi host tùy bằng chứng |
| Crawl requests tăng, server response time cũng tăng | Kiểm tra có thêm nhiều URL mới hoặc URL tham số không | Phân tích response time, 5xx, 429 và file type | Kiểm tra URL mẫu và tài nguyên tải nặng | Tìm nguồn tạo URL, tải máy chủ và tài nguyên lặp |
| Crawl requests giảm đột ngột | Kiểm tra sitemap có lỗi hoặc thay đổi không | Xem host status, phản hồi, DNS và robots | Test URL quan trọng và tài nguyên cần thiết | Xác minh sự cố host, WAF, robots hoặc thay đổi crawl scope |
| URL Inspection render thiếu nội dung | Sitemap chỉ xác nhận URL được đề xuất | Xem yêu cầu HTML/JS và lỗi host nếu có | Kiểm tra HTML render, tài nguyên bị chặn và JavaScript errors | Xử lý dependency, tài nguyên và cách render nội dung chính |
| Nhiều URL 3xx/4xx trong crawl stats | Kiểm tra sitemap có chứa URL cũ không | Phân nhóm mã phản hồi và loại URL | Kiểm tra URL nguồn, đích và trạng thái từng mẫu | Cập nhật sitemap/internal links, sửa redirect hoặc giữ 404/410 hợp lệ |

### Quy trình điều tra khi URL quan trọng chưa được lập chỉ mục

1. Xác nhận URL có cần được lập chỉ mục và có nội dung độc lập.
2. Kiểm tra URL có trong sitemap đúng loại và sitemap đã được Google đọc chưa.
3. Dùng URL Inspection xem trạng thái index, canonical, robots và lần crawl được ghi nhận.
4. Chạy Live Test để kiểm tra khả năng fetch tại thời điểm hiện tại.
5. Xem HTML render và tài nguyên nếu nội dung chính không xuất hiện.
6. Đối chiếu Crawl stats và log máy chủ để tìm phản hồi 4xx/5xx, timeout hoặc host issue.
7. Kiểm tra internal links, sitemap, canonical và trạng thái URL trong CMS.
8. Sửa nguyên nhân gốc, sau đó kiểm tra lại một mẫu đại diện và theo dõi dữ liệu sau khi Google crawl.

Không gửi yêu cầu lập chỉ mục trước khi sửa lỗi chặn crawl, `noindex`, canonical sai hoặc nội dung chưa sẵn sàng. Yêu cầu lập chỉ mục chỉ là đề nghị Google xem xét URL; nó không thay thế việc bảo đảm URL hợp lệ.

## 9. Ví dụ thực tế: sitemap báo thành công nhưng nhiều trang sản phẩm không được index

Một website thương mại điện tử có sitemap sản phẩm ở trạng thái Success và Search Console ghi nhận nhiều URL được phát hiện. Tuy nhiên, một nhóm sản phẩm mới không xuất hiện trên Google.

### Dữ kiện ban đầu

| Quan sát | Ý nghĩa ban đầu |
|---|---|
| Sitemap trạng thái Success | Google đọc được tệp; chưa chứng minh từng URL đủ điều kiện index |
| URL sản phẩm được phát hiện | Google biết URL qua sitemap; chưa xác nhận đã crawl hoặc lập chỉ mục |
| Một số URL có canonical về danh mục | Có thể cấu hình template sai hoặc sản phẩm thực sự là biến thể không độc lập |
| Crawl stats ghi nhận một số phản hồi 5xx trong giai đoạn deploy | Có khả năng Google gặp lỗi máy chủ khi tải một phần URL |
| Live Test tải HTML nhưng thiếu thông tin tồn kho do API lỗi | Nội dung render không đầy đủ tại thời điểm kiểm tra |

### Cách điều tra

Nhóm SEO chọn URL mẫu theo ngày xuất bản, danh mục và trạng thái sản phẩm. URL Inspection cho thấy một số trang có canonical sai về danh mục; một số trang khác có canonical tự tham chiếu nhưng API cung cấp tồn kho không tải được. Crawl stats và log xác nhận có đợt 5xx trùng thời điểm deploy.

Nhóm kỹ thuật sửa cấu hình canonical cho sản phẩm độc lập, khôi phục API tồn kho và xử lý nguyên nhân 5xx. Nhóm nội dung kiểm tra các trang sản phẩm có đủ thông tin riêng, mô tả và dữ liệu cần thiết. Sitemap được cập nhật để chỉ chứa URL chuẩn, trả về 200 và được phép lập chỉ mục.

### Kiểm tra sau sửa

- Crawl lại URL mẫu để xác nhận mã 200, canonical và robots.
- Dùng Live Test kiểm tra nội dung chính và tài nguyên cần thiết được tải.
- Đối chiếu sitemap và internal links.
- Theo dõi Crawl stats để xem phản hồi host và hoạt động crawl có ổn định hơn không.
- Theo dõi Page indexing và URL Inspection theo thời gian; không kỳ vọng toàn bộ URL được lập chỉ mục ngay lập tức.

Ví dụ cho thấy trạng thái sitemap thành công chỉ xác nhận việc đọc tệp. Cần kết hợp thông tin crawl, canonical, fetch, render và chất lượng trang để tìm nguyên nhân thực tế.

## 10. Các sai lầm thường gặp

**Coi Discovered URLs là số URL đã index.** Đây là số URL Google phát hiện từ sitemap theo báo cáo, không phải số URL xuất hiện trên kết quả tìm kiếm.

**Gửi sitemap nhiều lần để ép index.** Gửi lại không khắc phục canonical sai, `noindex`, lỗi máy chủ, nội dung kém giá trị hoặc liên kết nội bộ yếu.

**Đưa mọi URL CMS sinh ra vào sitemap.** URL tham số, trang tìm kiếm, URL lỗi và biến thể không có giá trị có thể làm danh sách kém tập trung.

**Dùng robots.txt để loại URL khỏi chỉ mục.** Robots.txt điều khiển crawl; nó không bảo đảm URL không được index. Nếu cần noindex, crawler phải truy cập được chỉ thị đó.

**Coi crawl requests thấp là lỗi.** Tần suất crawl phụ thuộc nhu cầu, quy mô, mức cập nhật và khả năng máy chủ. Số thấp không tự chứng minh Google bỏ qua website.

**Coi crawl requests cao là thành công.** Nhiều yêu cầu có thể đến từ URL trùng lặp, tham số hoặc tài nguyên không cần thiết. Cần xem loại URL và mục đích crawl.

**Nhầm Crawl stats với báo cáo index.** Crawl stats mô tả hoạt động yêu cầu đến host; Page indexing và URL Inspection cung cấp thông tin khác về trạng thái lập chỉ mục.

**Chỉ xem HTML mà bỏ qua render.** Với website phụ thuộc JavaScript, cần xem nội dung sau render và các tài nguyên cần thiết.

**Mở toàn bộ tài nguyên để làm crawler hài lòng.** Chỉ điều chỉnh những tài nguyên cần thiết, bảo đảm an toàn và quyền truy cập phù hợp.

**Kết luận từ một lần kiểm tra.** Một lỗi DNS, 5xx hoặc API có thể tạm thời. Đối chiếu thời gian, log và kiểm tra lại trước khi xác định xu hướng.

## 11. Mẫu nhật ký theo dõi sitemap và crawl

Có thể dùng mẫu sau cho mỗi lần rà soát định kỳ hoặc sau một đợt deploy:

```text
PROPERTY:
NGÀY KIỂM TRA:
NGƯỜI PHỤ TRÁCH:
THAY ĐỔI GẦN ĐÂY:

1. SITEMAPS
- URL sitemap/index:
- Last read:
- Status:
- Discovered URLs:
- Lỗi/cảnh báo chi tiết:
- URL không chuẩn hoặc không indexable:

2. CRAWL STATS
- Khoảng thời gian báo cáo:
- Total crawl requests:
- Total download size:
- Average response time:
- Host status:
- Phản hồi nổi bật (2xx/3xx/4xx/5xx):
- Loại tệp/mục đích/Googlebot đáng chú ý:

3. URL VÀ TÀI NGUYÊN MẪU
- URL:
- Indexing status:
- Crawl/fetch status:
- Canonical khai báo / Google chọn:
- HTML render:
- CSS/JS/image/API có lỗi:
- Log hoặc bằng chứng bổ sung:

4. KẾT LUẬN VÀ HÀNH ĐỘNG
- Vấn đề đã xác minh:
- Phạm vi ảnh hưởng:
- Nguyên nhân:
- Hành động và người phụ trách:
- Tiêu chí nghiệm thu:
- Ngày kiểm tra lại:
```

Khi so sánh qua nhiều lần, giữ cùng cách tính và phạm vi property. Nếu thay đổi cách chia sitemap hoặc cấu hình crawler, ghi rõ để không diễn giải sai biến động số liệu.

## 12. Checklist theo dõi định kỳ

**Sitemap**

- [ ] Đã xác nhận đúng property và host chuẩn.
- [ ] Sitemap có thể truy cập, đúng định dạng và không vượt giới hạn tệp.
- [ ] Chỉ chứa URL chuẩn, trả về 200 và được phép lập chỉ mục.
- [ ] `lastmod` phản ánh cập nhật nội dung có ý nghĩa.
- [ ] Sitemap index và các sitemap con được đọc thành công.
- [ ] Đã điều tra lỗi và so sánh URL phát hiện với trạng thái lập chỉ mục.

**Crawl stats**

- [ ] Đã xem xu hướng crawl requests, download size và response time.
- [ ] Đã phân tích phản hồi HTTP và host status.
- [ ] Đã xem loại tệp, mục đích và loại Googlebot khi có biến động.
- [ ] Đã đối chiếu thời điểm lỗi với deploy, CDN, DNS và log máy chủ.
- [ ] Không kết luận crawl budget chỉ từ tổng số yêu cầu.

**URL và tài nguyên**

- [ ] Đã kiểm tra URL quan trọng bằng URL Inspection.
- [ ] Đã phân biệt dữ liệu index với Live Test.
- [ ] HTML render có nội dung chính và liên kết cần thiết.
- [ ] CSS, JavaScript, hình ảnh và API quan trọng có thể tải.
- [ ] Đã xác minh robots, WAF, CDN và quyền truy cập tài nguyên.

**Sau thay đổi**

- [ ] Đã kiểm tra lại URL mẫu và sitemap sau deploy.
- [ ] Đã theo dõi Crawl stats và log sau khi hạ tầng ổn định.
- [ ] Đã ghi nhận độ trễ khi Google crawl và xử lý lại.
- [ ] Đã lưu bằng chứng, người phụ trách và kết quả nghiệm thu.

## Kết luận

Theo dõi sitemap, Crawl stats và thông tin xử lý tài nguyên giúp người làm SEO hiểu cách Google khám phá URL, gửi yêu cầu đến host và render trang. Sitemap cần tập trung vào URL chuẩn có giá trị; Crawl stats cần được đọc theo xu hướng, phản hồi và trạng thái host; URL Inspection cần được dùng để xác minh từng trang cùng tài nguyên quan trọng. Khi đối chiếu các nguồn này với Page indexing, analytics và log máy chủ, đội ngũ có thể phân biệt lỗi sitemap, vấn đề crawl, lỗi render và giới hạn dữ liệu, từ đó chọn hành động đúng thay vì chạy theo số lượng URL hoặc điểm công cụ.
