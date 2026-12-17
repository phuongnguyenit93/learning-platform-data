# Theo dõi thay đổi crawl sau khi sửa lỗi hoặc cập nhật kiến trúc

Một lỗi crawl được đánh dấu đã sửa trong ticket chưa có nghĩa website đã hoạt động đúng. Đội ngũ có thể đã cập nhật robots.txt nhưng vô tình chặn thư mục quan trọng khác; thêm redirect nhưng vẫn để liên kết nội bộ trỏ đến URL cũ; sửa canonical trên một template nhưng bỏ sót biến thể sản phẩm; hoặc chuyển danh mục sang cấu trúc URL mới mà sitemap vẫn chứa địa chỉ cũ. Những thay đổi này chỉ được xác nhận khi kiểm tra lại website sau triển khai.

Theo dõi crawl sau thay đổi là quá trình ghi nhận trạng thái trước khi sửa, xác định kết quả kỹ thuật mong đợi, thu thập dữ liệu sau triển khai và so sánh để tìm cả cải thiện lẫn tác dụng phụ. Việc theo dõi cần kết hợp crawl mô phỏng, dữ liệu từ Google Search Console, log máy chủ, sitemap, CMS và kiểm tra URL thực tế. Mỗi nguồn trả lời một câu hỏi khác nhau; không có một báo cáo đơn lẻ nào mô tả đầy đủ cách mọi crawler đã truy cập website.

Điều quan trọng là phân biệt ba lớp kết quả. Crawl cho biết crawler có thể phát hiện và truy cập URL như thế nào trong một lần kiểm tra. Index cho biết công cụ tìm kiếm có chọn và lưu URL vào chỉ mục hay không. Hiệu suất tìm kiếm cho biết trang có xuất hiện và nhận lượt nhấp hay không. Sửa một lỗi crawl có thể tạo điều kiện thuận lợi cho việc thu thập dữ liệu, nhưng không bảo đảm URL sẽ được lập chỉ mục hoặc tăng thứ hạng.

Sau bài học này, người học có thể:

- Xác định mục tiêu và tiêu chí nghiệm thu trước khi sửa lỗi crawl hoặc thay đổi kiến trúc.
- Lưu baseline và cấu hình crawl để so sánh trước/sau có ý nghĩa.
- Theo dõi URL, mã phản hồi, robots, canonical, redirect, liên kết nội bộ và độ sâu crawl.
- Kết hợp dữ liệu crawler với Search Console, log máy chủ, sitemap, CMS và analytics.
- Phân biệt kết quả crawl, trạng thái index và hiệu suất tìm kiếm.
- Phát hiện thay đổi ngoài dự kiến như URL tăng đột biến, lỗi máy chủ, trang bị chặn hoặc redirect sai.
- Kiểm tra thay đổi kiến trúc, chuyển URL và sửa template theo từng nhóm trang.
- Lập báo cáo, xác nhận kết quả và đóng yêu cầu bằng bằng chứng.

## 1. Mục tiêu theo dõi sau thay đổi

### Crawl, index và hiệu suất là ba lớp khác nhau

| Lớp | Câu hỏi chính | Nguồn dữ liệu thường dùng |
|---|---|---|
| Crawl | Crawler có phát hiện và truy cập URL không? URL trả mã gì? Có bị chặn hoặc chuyển hướng không? | Crawler, log máy chủ, Google Search Console Crawl Stats |
| Index | URL có đủ điều kiện và được chọn vào chỉ mục không? Canonical nào được chọn? | Search Console Page indexing, URL Inspection |
| Hiệu suất | Trang có hiển thị, nhận lượt nhấp và hoàn thành mục tiêu không? | Search Console Performance, analytics và dữ liệu kinh doanh |

Ví dụ, sửa một liên kết nội bộ đang trỏ đến URL 404 có thể giúp crawler đi đến trang đích hợp lệ. Tuy nhiên, nếu trang đích có nội dung trùng lặp và canonical trỏ sang URL khác, nó vẫn có thể không được lập chỉ mục. Nếu URL được index nhưng truy vấn mục tiêu ít nhu cầu, lượt hiển thị vẫn có thể thấp.

Không dùng một lớp dữ liệu để kết luận thay cho lớp khác. Crawl thành công không đồng nghĩa index thành công; index không đồng nghĩa có thứ hạng hoặc traffic.

### Xác định mục tiêu trước khi triển khai

Mỗi thay đổi cần có một câu mô tả kết quả mong đợi. Ví dụ:

- Sau khi sửa liên kết menu, các liên kết quan trọng phải trỏ trực tiếp đến URL chuẩn trả mã 200.
- Sau khi cập nhật robots.txt, các thư mục nội dung công khai phải tiếp tục được crawl; khu vực đã xác định mới bị hạn chế.
- Sau khi sửa canonical, các trang biến thể phải khai báo URL chính xác theo quy tắc đã duyệt.
- Sau khi chuyển danh mục, URL mới phải có thể truy cập, URL cũ chuyển hướng đến trang tương đương và sitemap chỉ còn URL chuẩn.
- Sau khi sửa template, không còn trang thuộc nhóm mục tiêu trả lỗi 5xx hoặc bị gắn noindex ngoài dự kiến.

Mục tiêu nên có phạm vi, nhóm URL, chỉ số, giá trị kỳ vọng và người xác nhận. Tránh các mục tiêu mơ hồ như “crawl tốt hơn” hoặc “Google index nhanh hơn” nếu không nêu cách kiểm chứng.

## 2. Lập baseline trước khi thay đổi

Baseline là ảnh chụp trạng thái trước triển khai. Nếu không có baseline, nhóm khó biết vấn đề đã tồn tại từ trước hay xuất hiện sau thay đổi.

### Ghi lại hiện trạng

Với từng nhóm URL bị ảnh hưởng, ghi:

- Số URL phát hiện và số URL đã crawl.
- Phân bố mã phản hồi HTTP.
- Số URL bị chặn bởi robots hoặc có noindex.
- Canonical khai báo và các trường hợp không nhất quán.
- Redirect, redirect chain và đích cuối.
- Số URL có thể lập chỉ mục theo quy tắc crawler.
- Inlinks, outlinks, click depth và trang mồ côi.
- Title, H1, content type và page type nếu có liên quan.
- Các lỗi crawl, lỗi render hoặc thời gian phản hồi bất thường.
- URL trong sitemap, CMS và danh sách trang quan trọng.

Không nhất thiết phải thu thập mọi trường cho mọi thay đổi. Nếu sửa robots.txt, cần tập trung vào khả năng truy cập theo thư mục và URL đại diện. Nếu sửa điều hướng, cần giữ dữ liệu liên kết, depth và URL đích. Nếu migration, cần baseline toàn bộ URL cũ và bản đồ chuyển hướng.

### Lưu dữ liệu theo thời điểm

Đặt tên snapshot có ngày giờ, môi trường và mục tiêu, ví dụ:

~~~text
2026-12-15_pre-menu-link-fix_production/
  crawl-config.txt
  urls.csv
  links.csv
  sitemap-urls.csv
  important-urls.csv
  findings.md
~~~

Đây là cấu trúc minh họa. Lưu file ở nơi được phép, kiểm soát quyền truy cập và không đưa thông tin xác thực hoặc dữ liệu cá nhân vào báo cáo.

### Ghi rõ cấu hình crawl

Kết quả trước và sau chỉ so sánh được khi biết cách dữ liệu được thu thập. Ghi lại:

- Công cụ và phiên bản crawler.
- User-agent và chế độ crawl.
- Seed URLs và phạm vi domain/subdomain.
- Có tuân thủ robots.txt hay không.
- Có render JavaScript hay không.
- Giới hạn tốc độ, số luồng, số URL và độ sâu.
- Quy tắc xử lý query parameters, canonical và redirect.
- Thời điểm bắt đầu/kết thúc và môi trường.

Nếu cấu hình sau thay đổi, hãy ghi rõ. Một lần crawl sau bật JavaScript rendering có thể phát hiện nhiều liên kết hơn lần crawl HTML thuần; sự chênh lệch đó không nhất thiết do website vừa được sửa.

## 3. Xác định phạm vi URL bị ảnh hưởng

Không phải mọi thay đổi đều yêu cầu crawl lại toàn bộ website. Xác định vùng bị ảnh hưởng theo loại thay đổi:

| Thay đổi | Phạm vi cần kiểm tra |
|---|---|
| Sửa một liên kết nội bộ | Trang nguồn, URL đích và các template chứa liên kết đó |
| Sửa menu hoặc breadcrumb | Các nhóm trang dùng template, trang đích trong menu và các URL cấp dưới |
| Sửa robots.txt | Các thư mục/loại URL bị thay đổi và một số URL đại diện ở vùng không liên quan |
| Sửa canonical | Nhóm URL dùng template hoặc quy tắc canonical bị thay đổi, gồm cả biến thể |
| Sửa redirect | URL cũ, URL đích, các URL liên kết đến URL cũ và redirect chain |
| Sửa sitemap | Sitemap, URL được thêm/bỏ và trạng thái các URL liên quan |
| Cập nhật template | Mẫu trang, các biến thể dữ liệu và nhóm URL dùng template |
| Thay đổi kiến trúc hoặc migration | Toàn bộ URL cũ/mới trong phạm vi chuyển đổi và các trang điều hướng liên quan |

### Chọn URL đại diện

Với website lớn, chọn mẫu có chủ đích:

- Một URL cho mỗi template.
- URL có tham số và không có tham số.
- URL có nhiều biến thể hoặc canonical khác.
- URL thuộc thư mục sâu và thư mục cấp cao.
- Trang có traffic hoặc chuyển đổi quan trọng.
- URL trước đó từng gặp lỗi.
- Một số URL ở vùng không thay đổi để làm nhóm đối chiếu.

Mẫu đại diện giúp phát hiện lỗi template sớm, nhưng không thay thế kiểm tra toàn bộ URL khi thay đổi có phạm vi rộng hoặc rủi ro cao.

## 4. Thu thập dữ liệu sau triển khai

### Crawl mô phỏng

Chạy crawler theo cấu hình baseline nếu có thể. Thu thập các trường:

| Nhóm | Trường cần theo dõi |
|---|---|
| URL | URL nguồn, URL chuẩn hóa, URL cuối |
| Phản hồi | Status code, content type, response time |
| Crawl | Có crawl được không, depth, nguồn phát hiện |
| Indexability | Robots meta, robots.txt, canonical và trạng thái crawler đánh giá |
| Redirect | Mã redirect, số bước, đích cuối |
| Liên kết | Inlinks, unique inlinks, outlinks, anchor và vị trí |
| Nội dung | Title, H1, dấu hiệu template hoặc nội dung chính |
| Render | HTML ban đầu và nội dung/liên kết sau render nếu cần |

Crawler mô phỏng hành vi theo cấu hình của nó. Nó không phải Googlebot và không thể xác nhận Google đã crawl URL ở thời điểm đó.

### Google Search Console

Các báo cáo có thể hỗ trợ theo dõi:

- **Crawl Stats:** xu hướng crawl của Googlebot, phản hồi máy chủ, loại tệp và các nhóm crawler theo dữ liệu báo cáo.
- **Page indexing:** nhóm URL được lập chỉ mục hoặc chưa được lập chỉ mục và lý do được báo cáo.
- **URL Inspection:** trạng thái của một URL cụ thể, canonical do Google chọn và thông tin lần crawl gần nhất khi có.
- **Performance:** lượt hiển thị, nhấp, CTR và vị trí theo trang/truy vấn.

Dữ liệu Search Console có độ trễ và phạm vi báo cáo riêng. Không kỳ vọng dashboard thay đổi ngay khi vừa triển khai.

### Log máy chủ

Log có thể cho biết yêu cầu thực tế đã đến máy chủ:

- Thời điểm và URL được yêu cầu.
- User-agent và địa chỉ IP theo cách ghi log.
- Mã phản hồi và thời gian xử lý nếu được ghi.
- Tần suất yêu cầu theo thư mục hoặc nhóm URL.

Để nhận diện Googlebot, không nên chỉ tin chuỗi user-agent vì có thể bị giả mạo. Khi cần xác minh bot, dùng phương pháp xác minh chính thức như hướng dẫn của Google. Log cũng chỉ phản ánh khoảng thời gian lưu trữ và cấu hình ghi log của hệ thống.

### Sitemap, CMS và analytics

- Sitemap giúp đối chiếu URL được khai báo với URL chuẩn dự kiến.
- CMS cho biết trạng thái xuất bản, loại trang, template và quan hệ nội dung.
- Analytics giúp xác định URL có người dùng truy cập và hành động, nhưng không chứng minh crawler có thể khám phá URL.
- Danh sách URL quan trọng từ kinh doanh giúp ưu tiên kiểm tra trang có giá trị cao.

Khi ghép nhiều nguồn, chuẩn hóa URL và lưu nguồn gốc dữ liệu để tránh cộng nhầm các URL khác nhau hoặc loại bỏ biến thể có ý nghĩa.

## 5. Các chỉ số cần so sánh trước và sau

### Số lượng URL và trạng thái phản hồi

Theo dõi:

- Tổng URL phát hiện.
- Tổng URL được crawl thành công.
- Số URL trả 2xx, 3xx, 4xx và 5xx.
- Số URL bị timeout hoặc không thể truy cập.
- Số URL mới, biến mất hoặc thay đổi trạng thái.

Một thay đổi kiến trúc có thể làm số URL tăng hợp lý, ví dụ tách trang chủ đề thành nhiều trang chi tiết. Nhưng URL tăng đột biến do tham số lọc, session hoặc phân trang vô hạn có thể là dấu hiệu crawl trap.

### Trạng thái crawl và indexability

So sánh:

- URL bị robots chặn.
- URL có meta robots hoặc X-Robots-Tag noindex.
- URL trả mã 200 nhưng nội dung chính không tải.
- URL canonical tự tham chiếu hoặc canonical sang URL khác theo quy tắc.
- URL có redirect và đích cuối.
- URL không có trong sitemap nhưng được crawl, hoặc có trong sitemap nhưng không thể crawl.

Không đồng nhất robots.txt với noindex. Robots.txt điều khiển việc crawler truy cập; noindex là chỉ thị lập chỉ mục khi crawler có thể đọc được. Chặn crawl không bảo đảm URL bị loại khỏi chỉ mục.

### Liên kết nội bộ và độ sâu

Theo dõi:

- Unique inlinks của URL quan trọng.
- Outlinks từ trang nguồn sau thay đổi.
- Tỷ lệ liên kết trỏ đến redirect hoặc URL lỗi.
- Click depth từ cùng seed.
- Số trang orphan hoặc không còn đường đi.
- Số nhóm trang có kết nối phù hợp.

Khi sửa điều hướng, không chỉ kiểm tra tổng inlinks. Cần xác minh các trang nguồn quan trọng đang liên kết đến đúng URL chuẩn và người dùng có thể đi theo hành trình mong muốn.

### Tốc độ và khả năng phản hồi

Theo dõi response time, timeout và tỷ lệ lỗi máy chủ theo nhóm URL. Một đợt crawl nhanh hơn không nhất thiết do kiến trúc tốt hơn; có thể do giới hạn crawler khác, cache nóng hoặc máy chủ có tải khác. So sánh trong điều kiện tương đương và đối chiếu log.

### Chỉ số Search Console

Theo dõi xu hướng crawl của Googlebot, nhóm trạng thái index, canonical được chọn và hiệu suất của nhóm trang bị ảnh hưởng. Dùng cùng khoảng thời gian và nhóm URL khi so sánh; tách yếu tố mùa vụ và nhu cầu tìm kiếm.

## 6. So sánh dữ liệu trước và sau

### Chuẩn hóa trước khi tạo diff

Trước khi so sánh:

1. Chuẩn hóa URL theo cùng quy tắc.
2. Giữ URL gốc và URL cuối để truy vết redirect.
3. Ghép dữ liệu theo URL chuẩn hoặc khóa phù hợp.
4. Giữ riêng trạng thái canonical, redirect và indexability.
5. Phân loại URL theo page type, thư mục và template.
6. Ghi lại các khác biệt về cấu hình crawl.

Không gộp URL chỉ vì chúng có cùng title hoặc nội dung gần giống. Cần xác định canonical, redirect và mục đích của từng URL.

### Bảng so sánh

| Chỉ số | Trước | Sau | Chênh lệch | Diễn giải |
|---|---:|---:|---:|---|
| URL đích quan trọng trả 200 | 72 | 80 | +8 | Các URL mới trong migration đã truy cập được |
| Liên kết nội bộ trỏ đến redirect | 46 | 5 | -41 | Còn một số nguồn chưa cập nhật |
| URL quan trọng có unique inlinks | 65 | 78 | +13 | Độ bao phủ liên kết tăng |
| URL quan trọng depth 4+ | 21 | 9 | -12 | Một số trang dễ tiếp cận hơn từ seed |
| URL ngoài dự kiến bị noindex | 0 | 3 | +3 | Cần điều tra template hoặc cấu hình |

Số liệu trên chỉ là ví dụ giả định. Chênh lệch cần được diễn giải theo mục tiêu và phạm vi thay đổi; không phải cứ giảm hoặc tăng là tốt.

### Phân biệt thêm, mất và thay đổi

Trong bản diff, chia URL thành:

- **Added:** URL mới được phát hiện.
- **Removed:** URL không còn được phát hiện.
- **Changed:** URL vẫn tồn tại nhưng status, canonical, robots, depth hoặc liên kết thay đổi.
- **Unchanged:** không có khác biệt đáng kể trong các trường được theo dõi.

Với mỗi URL bị loại khỏi crawl, xác định lý do: bị xóa có chủ đích, redirect, robots, lỗi máy chủ, không còn liên kết hay nằm ngoài phạm vi. Không coi mọi URL biến mất là lỗi.

### So sánh theo nhóm

Tổng số toàn site có thể che giấu lỗi ở một template nhỏ. Luôn phân đoạn theo:

- Page type và template.
- Thư mục hoặc subdomain.
- URL cũ và URL mới trong migration.
- Trang quan trọng về traffic/chuyển đổi.
- URL có tham số và URL chuẩn.
- Nhóm đã thay đổi và nhóm đối chiếu không thay đổi.

## 7. Theo dõi theo loại thay đổi

### Sửa liên kết nội bộ

Kỳ vọng:

- Liên kết nguồn trỏ trực tiếp đến URL đích chuẩn.
- URL đích trả mã phù hợp và nội dung đúng.
- Không tạo vòng lặp hoặc chuỗi redirect không cần thiết.
- Anchor và ngữ cảnh phù hợp với trang đích.
- Các template dùng chung không còn phát sinh liên kết sai.

Kiểm tra cả HTML được trả về và liên kết sau render nếu website dùng JavaScript.

### Sửa robots.txt hoặc robots meta

Kỳ vọng:

- Các đường dẫn cần crawl không bị chặn ngoài dự kiến.
- Quy tắc mới không vô tình ảnh hưởng thư mục khác.
- Trang cần noindex vẫn có thể được crawler truy cập để đọc chỉ thị noindex.
- Không dùng robots.txt để thay thế cơ chế bảo vệ nội dung riêng tư.

Sau thay đổi, kiểm tra URL đại diện ở cả vùng được phép và vùng bị hạn chế. Đối chiếu Search Console và log sau khi Googlebot có cơ hội truy cập.

### Sửa canonical

Kỳ vọng:

- Canonical trỏ đến URL có nội dung tương đương và có thể truy cập.
- Không có canonical chain hoặc vòng lặp ngoài dự kiến.
- URL canonical nhất quán với redirect, sitemap và liên kết nội bộ.
- Trang cần giữ độc lập không bị canonical nhầm sang trang khác.

Canonical là tín hiệu để hợp nhất URL, không phải lệnh tuyệt đối bảo đảm Google chọn đúng URL. Theo dõi canonical do Google chọn trong URL Inspection cho các URL quan trọng.

### Sửa redirect

Kỳ vọng:

- URL cũ chuyển đến trang đích tương đương.
- Đích cuối trả mã 200 và có thể truy cập.
- Không có redirect loop hoặc chain dài không cần thiết.
- Liên kết nội bộ và sitemap được cập nhật để dùng URL đích mới.
- Redirect không chuyển hàng loạt trang đến trang chủ nếu không tương đương.

### Cập nhật sitemap

Kỳ vọng:

- Sitemap chứa URL chuẩn, có thể truy cập và được phép index theo ý định.
- URL đã redirect, lỗi hoặc canonical sang URL khác được xử lý khỏi sitemap.
- Các sitemap con và sitemap index được cập nhật đúng.
- Không tạo sitemap chứa URL tham số hoặc URL thử nghiệm ngoài ý muốn.

Sitemap hỗ trợ phát hiện URL, không bảo đảm crawl hay index.

## 8. Theo dõi cập nhật kiến trúc và migration

Thay đổi kiến trúc có thể bao gồm đổi thư mục URL, hợp nhất danh mục, tách nhóm nội dung, thay menu, chuyển CMS hoặc đổi domain. Những thay đổi này cần theo dõi cả URL cũ, URL mới và đường dẫn nội bộ.

### Trước khi triển khai

- Xuất danh sách URL cũ từ crawl, sitemap, CMS và Search Console.
- Ghi traffic, backlink hoặc giá trị kinh doanh của URL quan trọng.
- Tạo mapping URL cũ sang URL mới theo nội dung tương đương.
- Xác định trang không có URL thay thế và phương án phù hợp.
- Kiểm tra robots, canonical, hreflang nếu có, sitemap và internal links.
- Crawl staging hoặc môi trường kiểm thử nếu có thể.
- Lưu baseline và danh sách URL đại diện.

### Sau khi triển khai

- Crawl URL mới và xác minh status, canonical, robots và nội dung.
- Kiểm tra redirect từ URL cũ đến đúng URL mới.
- Cập nhật liên kết nội bộ để trỏ trực tiếp đến URL mới.
- Cập nhật sitemap và các tham chiếu liên quan.
- Kiểm tra hreflang, breadcrumb, structured data và điều hướng nếu có.
- Theo dõi URL cũ còn được crawl và URL mới bắt đầu được phát hiện như thế nào.
- Dùng Search Console để kiểm tra trạng thái index và hiệu suất theo nhóm URL.

### Bảng mapping URL

| URL cũ | URL mới | Redirect | Nội dung tương đương? | Trạng thái kiểm tra |
|---|---|---|---|---|
| /may-loc-nuoc/ro-cu/ | /may-loc-nuoc/ro/ | 301 | Có | Chờ xác minh |
| /huong-dan/thay-loi-a/ | /ho-tro/thay-loi-model-a/ | 301 | Có | Chờ xác minh |
| /bai-cu-khong-con-phu-hop/ | Không có | Không tự động chuyển | Không | Cần quyết định |

Ví dụ chỉ minh họa. Không chuyển hướng một URL đến trang không liên quan chỉ để tránh 404. Nếu không có trang thay thế phù hợp, chọn cách xử lý theo giá trị và trạng thái nội dung.

### Theo dõi theo giai đoạn

| Giai đoạn | Việc cần kiểm tra |
|---|---|
| Trước triển khai | Baseline, URL mapping, crawl staging, robots/canonical/redirect và backup |
| Ngay sau triển khai | Smoke test URL quan trọng, status, redirect, robots, canonical và liên kết |
| Sau khi crawl lại | So sánh URL, lỗi, depth, internal links và sitemap |
| Khi công cụ tìm kiếm xử lý | Theo dõi Crawl Stats, Page indexing, URL Inspection và log |
| Giai đoạn ổn định | Đánh giá hiệu suất, lỗi còn lại và các trang bị ảnh hưởng |

Khoảng thời gian theo dõi phụ thuộc quy mô website, tần suất crawl và mức độ rủi ro. Không có một thời hạn cố định bảo đảm Google xử lý migration trong một số ngày nhất định.

## 9. Phát hiện và điều tra thay đổi ngoài dự kiến

### URL tăng đột biến

Nguyên nhân có thể:

- Bộ lọc hoặc sắp xếp tạo nhiều tổ hợp URL.
- Tham số tracking bị phát hiện như URL riêng.
- Lịch hoặc phân trang tạo đường dẫn vô hạn.
- Session ID xuất hiện trong URL.
- Internal search hoặc calendar tạo crawl trap.
- Menu hoặc template phát sinh liên kết sai.

Kiểm tra nhóm URL mới, query parameters, mẫu đường dẫn, nguồn liên kết và response. Không chặn toàn bộ tham số trước khi hiểu URL nào có giá trị tìm kiếm độc lập.

### 4xx hoặc 5xx tăng

Kiểm tra:

- Deployment có làm sai route hoặc rewrite không.
- URL nguồn có trỏ đến trang đã xóa không.
- Máy chủ, CDN, WAF hoặc ứng dụng có từ chối crawler không.
- Tài nguyên phụ có lỗi khiến nội dung chính không hiển thị không.
- Lỗi tập trung ở một template, vùng địa lý hoặc thời điểm không.

Đối chiếu log và kiểm tra URL trực tiếp. Một số 404 có thể là kết quả đúng khi trang đã bị xóa; cần xem các liên kết và nhu cầu thay thế.

### URL bị robots hoặc noindex ngoài ý muốn

Kiểm tra:

- Quy tắc robots.txt sau deployment.
- Meta robots được render trong HTML.
- X-Robots-Tag từ header HTTP.
- Quy tắc theo template, môi trường hoặc biến thể ngôn ngữ.
- Thẻ noindex có xuất hiện do cấu hình staging bị đưa lên production không.

Nếu URL bị chặn bởi robots, crawler có thể không đọc được meta noindex trên trang. Cần xử lý đúng nguyên nhân và xác minh bằng công cụ kiểm tra phù hợp.

### Canonical hoặc redirect sai

Tìm:

- Canonical trỏ sang trang không tương đương.
- Canonical chain hoặc loop.
- Redirect đến trang chủ hàng loạt.
- Redirect đích lại chuyển hướng lần nữa.
- URL mới tự canonical về URL cũ.
- Sitemap khai báo URL khác với canonical dự kiến.

Kiểm tra nhóm URL cùng template để tìm lỗi quy tắc, không chỉ sửa từng URL riêng lẻ nếu nguyên nhân nằm trong template.

### Crawl depth hoặc inlinks thay đổi mạnh

Depth tăng có thể do menu bị bỏ, breadcrumb mất, trang hub không còn liên kết hoặc seed thay đổi. Inlinks giảm có thể là kết quả mong muốn nếu loại bỏ link lặp, nhưng cũng có thể là lỗi nếu trang quan trọng mất đường dẫn.

Kiểm tra nguồn link trước/sau, loại link, template và hành trình người dùng. Không đánh giá chỉ từ tổng số.

## 10. Phân biệt lỗi triển khai với biến động tự nhiên

Không phải mọi thay đổi trong Search Console đều do lần sửa gần nhất. Cần đối chiếu:

- Thời điểm deployment với thời điểm thay đổi trong dữ liệu.
- URL bị ảnh hưởng có trùng với phạm vi triển khai không.
- Nhóm URL không thay đổi có cùng xu hướng không.
- Nhu cầu tìm kiếm và mùa vụ có biến động không.
- Có thay đổi thuật toán, SERP hoặc đối thủ không.
- Có sự cố hosting, CDN, DNS, bảo mật hoặc tracking không.
- Crawler có thay đổi cấu hình giữa các lần đo không.

Nếu chỉ nhóm URL dùng một template mới gặp lỗi, khả năng nguyên nhân nằm trong template tăng lên. Nếu toàn site cùng giảm trong khi crawl kỹ thuật ổn định, cần mở rộng điều tra sang nhu cầu, SERP và các yếu tố khác.

### Dùng nhóm đối chiếu

Khi phù hợp, chọn:

- Nhóm URL đã thay đổi.
- Nhóm URL tương tự nhưng không thay đổi.
- Khoảng thời gian trước và sau có độ dài tương đương.
- Cùng quốc gia, thiết bị và loại truy vấn trong báo cáo hiệu suất.

Đây không phải thí nghiệm kiểm soát hoàn hảo, nhưng giúp tránh quy kết mọi biến động cho một thay đổi duy nhất.

## 11. Tiêu chí nghiệm thu sau khi sửa

Một yêu cầu chỉ nên đóng khi tiêu chí kỹ thuật và mục tiêu người dùng đã được xác nhận.

### Checklist nghiệm thu

- [ ] Phạm vi URL và nhóm template bị ảnh hưởng đã được xác định.
- [ ] Baseline và cấu hình crawl trước thay đổi đã được lưu.
- [ ] URL quan trọng trả mã phản hồi mong đợi.
- [ ] Không có lỗi 4xx/5xx mới ngoài dự kiến.
- [ ] Robots và noindex đúng với mục đích.
- [ ] Canonical trỏ đến URL phù hợp.
- [ ] Redirect đi đến đích tương đương, không có loop hoặc chain ngoài dự kiến.
- [ ] Sitemap chứa URL chuẩn cần được khám phá.
- [ ] Liên kết nội bộ trỏ đến URL đích đúng và có thể truy cập.
- [ ] Click depth và đường đi của trang quan trọng phù hợp.
- [ ] Không phát sinh URL vô hạn hoặc biến thể không mong muốn.
- [ ] Các URL đại diện đã được kiểm tra thủ công.
- [ ] Dữ liệu Search Console/log được theo dõi khi có thể.
- [ ] Kết quả, giới hạn và công việc còn lại được ghi trong báo cáo.

Không đánh dấu PASS nếu mới kiểm tra một URL trong khi thay đổi áp dụng cho hàng nghìn trang cùng template. Dùng mẫu đại diện để kiểm tra nhanh, sau đó crawl toàn bộ phạm vi phù hợp với rủi ro.

## 12. Mẫu báo cáo theo dõi sau thay đổi

| Trường | Nội dung |
|---|---|
| Change ID | Mã yêu cầu hoặc deployment |
| Mục tiêu | Vấn đề cần sửa và kết quả mong đợi |
| Phạm vi | Domain, thư mục, template và nhóm URL |
| Thời điểm | Thời điểm triển khai và các lần kiểm tra |
| Baseline | Vị trí lưu dữ liệu trước thay đổi |
| Crawl config | Công cụ, user-agent, seed, JS, robots, giới hạn |
| URL added/removed/changed | Số lượng và nhóm URL |
| HTTP status | Phân bố 2xx/3xx/4xx/5xx và lỗi |
| Robots/canonical | Thay đổi và bất thường |
| Redirect | URL cũ, URL đích, chain và loop |
| Internal links | Inlinks, outlinks, depth và link đến URL lỗi |
| Search Console/log | Dữ liệu quan sát được và thời điểm |
| Tác dụng phụ | Những thay đổi ngoài mục tiêu |
| Kết luận | Pass, pass có điều kiện hoặc cần xử lý tiếp |
| Người xác nhận | Người kiểm tra và người đóng yêu cầu |

### Ví dụ báo cáo ngắn

**Thay đổi:** sửa menu danh mục để liên kết trực tiếp đến URL chuẩn.

**Kỳ vọng:** các liên kết menu đến danh mục trả 200; không còn redirect qua URL cũ; số trang nguồn liên kết đến danh mục giữ ổn định hoặc tăng theo thiết kế.

**Kết quả giả định:** 42 liên kết menu trước đây trỏ đến redirect; sau triển khai, 40 liên kết trỏ trực tiếp đến URL chuẩn, 2 liên kết còn sót ở một template mobile. Không phát sinh 4xx/5xx mới. Các URL danh mục đại diện trả 200 và canonical tự tham chiếu.

**Kết luận:** chưa đóng yêu cầu; cần sửa template mobile và crawl lại. Ví dụ này cho thấy số liệu tổng thể có thể tốt lên nhưng một nhóm template vẫn còn lỗi.

## 13. Quy trình vận hành lặp lại

Có thể chuẩn hóa hoạt động theo chu trình:

1. **Đề xuất thay đổi:** mô tả lỗi hoặc cập nhật kiến trúc, phạm vi và lý do.
2. **Đánh giá tác động:** liệt kê URL, template, hệ thống và nhóm người dùng bị ảnh hưởng.
3. **Định nghĩa tiêu chí nghiệm thu:** xác định trạng thái mong đợi và cách đo.
4. **Lưu baseline:** crawl và xuất dữ liệu cần thiết trước triển khai.
5. **Kiểm tra trước triển khai:** thử nghiệm trên staging hoặc nhóm URL đại diện.
6. **Triển khai:** ghi thời điểm, phiên bản và người thực hiện.
7. **Smoke test:** kiểm tra ngay các URL quan trọng và quy tắc kỹ thuật.
8. **Crawl sau thay đổi:** chạy lại theo phạm vi và cấu hình tương đương.
9. **So sánh và triage:** phân loại cải thiện, lỗi mới và thay đổi ngoài dự kiến.
10. **Theo dõi dữ liệu thực tế:** Search Console, log, index và hiệu suất trong thời gian phù hợp.
11. **Khắc phục phần còn lại:** cập nhật ticket, người phụ trách và hạn xử lý.
12. **Nghiệm thu và lưu hồ sơ:** đóng khi đạt tiêu chí, ghi giới hạn và bài học.

Với thay đổi rủi ro cao, cần có phương án rollback hoặc cách khôi phục trước khi triển khai. Rollback không thay thế việc tìm nguyên nhân; sau khi khôi phục, cần ghi rõ phiên bản và lỗi đã xảy ra.

## 14. Ví dụ: theo dõi sau khi chuyển cấu trúc danh mục

Một website thương mại điện tử chuyển danh mục từ cấu trúc cũ:

~~~text
/category/may-loc-nuoc-ro/
~~~

sang cấu trúc mới:

~~~text
/may-loc-nuoc/ro/
~~~

Nhóm SEO lập danh sách URL cũ, mapping URL mới và dự kiến dùng redirect 301 cho các cặp tương đương.

### Baseline trước triển khai

- 120 URL danh mục và trang con trong phạm vi.
- 18 URL quan trọng có liên kết nội bộ trỏ đến phiên bản cũ.
- 9 URL có redirect hoặc canonical chưa nhất quán từ lần crawl trước.
- Sitemap chứa URL cũ.
- Lưu crawl config, danh sách URL, liên kết và dữ liệu Search Console theo nhóm.

Đây là dữ liệu giả định để minh họa quy trình.

### Kiểm tra ngay sau triển khai

- 120 URL mới được kiểm tra theo mapping.
- URL cũ phải redirect đến trang mới tương đương.
- URL mới phải trả 200 và có canonical phù hợp.
- Menu, breadcrumb, bài hướng dẫn và liên kết sản phẩm phải dùng URL mới.
- Sitemap được cập nhật với URL chuẩn mới.

### Crawl lại và phát hiện

Giả sử crawl sau thay đổi cho thấy:

| Phát hiện | Số lượng | Hành động |
|---|---:|---|
| URL mới trả 200 | 116 | Đạt bước truy cập với nhóm này |
| URL mới trả 404 | 4 | Kiểm tra route và mapping |
| Liên kết nội bộ còn trỏ URL cũ | 7 | Cập nhật template và nội dung nguồn |
| Redirect chain dài hơn một bước | 3 | Rút ngắn về đích cuối |
| Sitemap còn URL cũ | 1 sitemap con | Tạo lại sitemap và xác minh |

Các con số giả định. Không đóng migration chỉ vì phần lớn URL đã hoạt động; cần xử lý các URL quan trọng còn lỗi và kiểm tra tác động đến trang phụ thuộc.

### Theo dõi sau khi sửa phần còn lại

- Crawl lại các URL lỗi và các trang nguồn liên kết.
- Kiểm tra URL cũ vẫn chuyển đến đúng trang mới.
- Theo dõi Crawl Stats và Page indexing khi dữ liệu được cập nhật.
- Kiểm tra canonical do Google chọn ở các URL quan trọng.
- So sánh lượt hiển thị và nhấp theo nhóm URL cũ/mới, có xét độ trễ và nhu cầu.
- Lưu báo cáo cuối cùng cùng danh sách ngoại lệ được chấp nhận.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Không lưu baseline | Không biết thay đổi nào xuất hiện sau deployment | Lưu crawl và cấu hình trước thay đổi |
| So sánh hai lần crawl có cấu hình khác nhau mà không ghi nhận | Hiểu nhầm khác biệt do website | Dùng cấu hình nhất quán hoặc chú thích thay đổi |
| Chỉ kiểm tra trang chủ | Bỏ sót lỗi ở template hoặc thư mục sâu | Crawl theo phạm vi và URL đại diện |
| Dùng crawler để kết luận Google đã crawl | Nhầm mô phỏng với dữ liệu bot thực tế | Đối chiếu Search Console và log đã xác minh |
| Coi crawl thành công là index thành công | Đưa ra kết luận sai về trạng thái tìm kiếm | Theo dõi riêng Page indexing và URL Inspection |
| Chỉ nhìn tổng URL | Bỏ sót URL tăng hoặc giảm bất thường theo nhóm | Phân đoạn theo page type, thư mục và template |
| Đổi robots để chặn lỗi mà không kiểm tra tác động | Có thể chặn cả trang cần crawl | Kiểm tra quy tắc theo URL đại diện và vùng lân cận |
| Chuyển mọi URL cũ về trang chủ | Mất tính tương đương và gây trải nghiệm xấu | Mapping đến trang thay thế phù hợp |
| Không cập nhật internal links sau migration | Crawler và người dùng vẫn đi qua redirect | Sửa liên kết nội bộ trỏ trực tiếp đến URL mới |
| Đóng ticket khi số liệu tổng thể đẹp | Lỗi ở một template hoặc nhóm URL vẫn tồn tại | Kiểm tra ngoại lệ và tiêu chí nghiệm thu theo phạm vi |

## 16. Bài tập tự kiểm tra

Một website có 2.000 URL trong nhóm danh mục và sản phẩm. Nhóm kỹ thuật vừa thay đổi template điều hướng, cập nhật robots.txt và chuyển một số URL sang cấu trúc mới. Sau triển khai, crawler báo:

- Tổng URL phát hiện tăng 35%.
- URL trả 5xx tăng từ 2 lên 28.
- 14 URL sản phẩm quan trọng có noindex.
- Số liên kết nội bộ trỏ đến redirect giảm mạnh.
- Click depth trung bình giảm.
- Search Console chưa có thay đổi rõ ràng trong ngày đầu tiên.

Hãy tự trả lời:

1. Những chỉ số nào là tín hiệu tốt và tín hiệu nào cần xử lý khẩn?
2. Cần kiểm tra gì để xác định nguyên nhân URL tăng 35%?
3. Làm sao xác minh 28 lỗi 5xx là do template, máy chủ hay crawler?
4. Vì sao 14 URL noindex quan trọng cần được xử lý trước khi đánh giá kết quả SEO?
5. Có thể kết luận migration thành công khi depth trung bình giảm không?
6. Nguồn dữ liệu nào cần theo dõi trong những ngày tiếp theo?

**Gợi ý đối chiếu:** Việc giảm liên kết trỏ đến redirect và depth giảm có thể là cải thiện, nhưng cần xác minh đường đi và URL đích. URL tăng 35% cần phân tích theo mẫu path và query để tìm bộ lọc, tham số hoặc crawl trap. Với 5xx, đối chiếu log, thời gian triển khai, response time, CDN/WAF và nhóm template; không chỉ dựa trên một lần crawl. Noindex trên sản phẩm quan trọng có thể ngăn lập chỉ mục nên phải xác minh meta/header và nguồn tạo chỉ thị. Depth trung bình giảm không chứng minh mọi URL quan trọng hoạt động; kiểm tra URL mapping, redirect, canonical và ngoại lệ. Theo dõi crawl lại, log, Crawl Stats, Page indexing, URL Inspection và Performance khi dữ liệu được cập nhật.

## 17. Ghi nhớ

- Xác định kết quả mong đợi và lưu baseline trước khi sửa lỗi hoặc thay đổi kiến trúc.
- So sánh trước/sau bằng cấu hình crawl tương đương và URL đã chuẩn hóa.
- Kết hợp crawler, Search Console, log, sitemap, CMS và analytics theo đúng vai trò từng nguồn.
- Theo dõi URL, status, robots, canonical, redirect, internal links, depth và response time.
- Phân biệt crawl, index và hiệu suất tìm kiếm; không dùng một lớp để kết luận lớp khác.
- Phân đoạn theo page type, template, thư mục và mức độ quan trọng để phát hiện ngoại lệ.
- Kiểm tra URL cũ, URL mới, redirect mapping và liên kết nội bộ khi migration.
- Điều tra URL tăng đột biến, 4xx/5xx, noindex và canonical bất thường.
- Chỉ nghiệm thu khi đạt tiêu chí, kiểm tra ngoại lệ và lưu bằng chứng.

## Tài liệu tham khảo

Các tài liệu dưới đây là hướng dẫn chính thức của Google Search Central và Search Console. Tên báo cáo và giao diện có thể thay đổi; hãy kiểm tra hướng dẫn hiện hành khi triển khai:

1. [Google Search Central: Monitor and Debug Google Search Crawling](https://developers.google.com/search/docs/monitor-debug/googlebot-crawling) — theo dõi hoạt động crawl, log và các nguồn chẩn đoán.
2. [Google Search Console Help: Crawl Stats Report](https://support.google.com/webmasters/answer/9679690) — xem hoạt động crawl của Googlebot và phản hồi máy chủ.
3. [Google Search Console Help: URL Inspection Tool](https://support.google.com/webmasters/answer/9012289) — kiểm tra trạng thái crawl, index và canonical của URL.
4. [Google Search Central: Page Indexing Report](https://support.google.com/webmasters/answer/7440203) — hiểu các nhóm trạng thái lập chỉ mục trong Search Console.
5. [Google Search Central: Site Moves with URL Changes](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes) — lập kế hoạch và theo dõi chuyển đổi URL.
6. [Google Search Central: Redirects and Google Search](https://developers.google.com/search/docs/crawling-indexing/301-redirects) — cách Google xử lý redirect.
7. [Google Search Central: Robots.txt Introduction](https://developers.google.com/search/docs/crawling-indexing/robots/intro) — cách robots.txt điều khiển việc crawl.
8. [Google Search Central: Consolidate Duplicate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls) — canonical và URL trùng lặp.
9. [Google Search Central: Build and Submit a Sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) — tạo, cập nhật và gửi sitemap.
10. [Google Search Central: JavaScript SEO Basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics) — kiểm tra nội dung và liên kết được render bằng JavaScript.
