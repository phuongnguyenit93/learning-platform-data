# Chẩn đoán trạng thái trang từ kết quả URL Inspection để chọn hướng xử lý

Trong chương **Search Console**, bài học này hướng dẫn đọc kết quả URL Inspection để xác định một trang đang ở trạng thái nào trong Google Search, Google có thể truy cập trang hay không, vì sao trang chưa được index và nên sửa ở lớp kỹ thuật hoặc nội dung nào. Mục tiêu là chuyển một dòng trạng thái trong Search Console thành một quyết định xử lý có căn cứ.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. URL Inspection là công cụ chẩn đoán từng URL, giúp phân biệt lỗi crawl, chỉ thị index, canonical, trạng thái dữ liệu cũ và các vấn đề khác. Nó không phải công cụ bảo đảm một trang sẽ được index hoặc xếp hạng.

Sau bài học, bạn có thể:

- Phân biệt dữ liệu Google Index với kết quả Live Test.
- Đọc verdict tổng thể và các trường Page indexing/Page availability.
- Hiểu Crawl allowed, Page fetch, Indexing allowed, Last crawl và Google-selected canonical.
- Chẩn đoán các trạng thái Discovered - currently not indexed và Crawled - currently not indexed.
- Phân biệt URL bị chặn bởi robots.txt với URL có noindex.
- Xử lý server error, redirect error, soft 404, 401, 403 và 404.
- Đánh giá duplicate URL và canonical được Google lựa chọn.
- Biết khi nào trạng thái không index là kết quả đúng.
- Chọn giữa sửa robots, noindex, canonical, redirect, internal links, sitemap hoặc nội dung.
- Dùng Live Test, Request indexing và Validate fix đúng lúc.
- Xây dựng quy trình kiểm tra, ghi nhận và theo dõi kết quả sau khi sửa.

## 1. URL Inspection dùng để trả lời câu hỏi nào?

URL Inspection cho biết Google đang biết gì về một URL cụ thể trong property Search Console đã chọn. Công cụ cũng cho phép kiểm tra phiên bản hiện tại của URL để xem Google-InspectionTool có thể truy cập và phân tích trang hay không.

Các câu hỏi thường gặp:

- Google đã biết URL này chưa?
- Google đã crawl trang lần cuối khi nào?
- Googlebot có được phép crawl không?
- Máy chủ có trả được nội dung không?
- Trang có chỉ thị noindex không?
- Google đã index URL này chưa?
- Nếu không index, lý do được báo là gì?
- Trang đang khai báo canonical nào?
- Google chọn URL nào làm canonical?
- Google đã nhìn thấy nội dung và tài nguyên được render ra sao?
- Một thay đổi vừa thực hiện đã xuất hiện trong Live Test chưa?

URL Inspection hữu ích khi kiểm tra một URL cụ thể. Để xem xu hướng và nhóm URL gặp cùng một vấn đề, dùng Page indexing report. Hai báo cáo bổ sung cho nhau nhưng không thay thế nhau.

### 1.1. Chọn đúng property trước khi inspect

URL được kiểm tra phải thuộc property hiện đang mở. Ví dụ, nếu đang mở property URL-prefix cho HTTPS trên www, cần chắc chắn URL nằm trong phạm vi đó.

Kiểm tra các biến thể quan trọng:

- http và https.
- www và non-www.
- Domain gốc và subdomain.
- URL có hoặc không có dấu gạch cuối.
- URL có tham số query.
- URL có phân biệt chữ hoa/chữ thường theo cấu hình máy chủ.
- URL cũ và URL đích sau redirect.

Không kết luận URL không tồn tại trong Google chỉ vì đã inspect nhầm property hoặc nhầm biến thể URL.

### 1.2. URL Inspection và Page indexing report khác nhau

| Công cụ | Phạm vi | Câu hỏi phù hợp |
|---|---|---|
| URL Inspection | Một URL | Google đã index URL này chưa, vì sao, canonical nào được chọn? |
| Live Test trong URL Inspection | Một lần kiểm tra URL hiện tại | Google-InspectionTool có truy cập và phân tích trang lúc này không? |
| Page indexing report | Nhóm URL trong property | Có bao nhiêu URL bị cùng một lý do, vấn đề tăng hay giảm? |
| Sitemaps report | Sitemap đã gửi | Sitemap có được đọc và xử lý không? |
| Performance report | Hiệu suất tìm kiếm | Trang nhận impression/click cho truy vấn nào? |

Không dùng Page indexing report để tìm trạng thái của một URL đơn lẻ; hãy inspect URL đó trực tiếp.

Trong Page indexing report, cột Source cho biết vấn đề được quy về Website hay Google. Source = Website thường là dấu hiệu bạn có thể sửa ở cấu hình hoặc nội dung website; Source = Google thường không phải vấn đề bạn có thể trực tiếp sửa. Cột Validation cho biết trạng thái Google kiểm tra lại sau khi bạn yêu cầu xác nhận khắc phục. Đây là dữ liệu theo nhóm issue, không phải verdict riêng của một URL.

## 2. Hai chế độ dữ liệu: Google Index và Live Test

Đây là khác biệt quan trọng nhất khi chẩn đoán.

### 2.1. Google Index

Khi mở URL Inspection, mặc định bạn xem dữ liệu từ Google Index. Dữ liệu này phản ánh phiên bản Google đã crawl và xử lý trong lần gần nhất.

Nó có thể cho biết:

- Trạng thái index được ghi nhận.
- Lần crawl gần nhất.
- Crawler đã dùng.
- Crawl allowed và Page fetch.
- Indexing allowed.
- User-declared canonical.
- Google-selected canonical.
- Sitemap hoặc referring page mà công cụ có thể xác định.
- Structured data hoặc enhancement được phát hiện trong phiên bản đã index.

Dữ liệu này có thể cũ hơn website hiện tại. Nếu vừa xóa noindex, sửa canonical hoặc khôi phục máy chủ, Google Index chưa chắc đã cập nhật ngay.

### 2.2. Live Test

Live Test gửi một yêu cầu kiểm tra đến URL hiện tại và xem Google-InspectionTool có thể truy cập, tải và phân tích trang hay không.

Nó hữu ích khi:

- Vừa sửa robots.txt.
- Vừa bỏ noindex.
- Vừa sửa lỗi máy chủ.
- Vừa sửa redirect.
- Vừa thay canonical.
- Vừa khôi phục nội dung hoặc tài nguyên render.
- Muốn xem ảnh chụp và HTML mà công cụ kiểm tra nhận được.

Live Test là phép kiểm tra tại thời điểm chạy. Kết quả này không phải bằng chứng rằng URL đã được đưa vào Google Index; Google không dùng chính kết quả Live Test như một lần index trang.

### 2.3. Những điều Live Test không xác nhận

Live Test không kiểm tra hoặc không dự đoán được tất cả điều kiện index. Cụ thể, nó không xác nhận:

- URL có trong sitemap hay được liên kết từ trang khác hay không.
- Google sẽ chọn URL đó làm canonical hay chọn URL khác.
- Trang có bị xem là duplicate hay alternate không.
- Chất lượng nội dung có đủ để được index không.
- Trang có manual action hoặc vấn đề bảo mật hay không.
- Trang có bị gỡ vì yêu cầu pháp lý hoặc tạm thời bị chặn trong Search Console hay không.
- Video trên trang có thực sự được index hay không; Live Test chỉ báo video có được phát hiện.
- URL có chắc chắn xuất hiện trong kết quả tìm kiếm hay không.

Vì vậy, không kết luận “đã sửa xong” chỉ dựa vào dòng URL can be indexed trong Live Test.

### 2.4. Ví dụ về hai chế độ khác nhau

Một trang sản phẩm từng có noindex. Đội kỹ thuật đã xóa noindex hôm nay.

| Nguồn | Kết quả | Cách hiểu |
|---|---|---|
| Google Index | Indexing allowed: No | Phiên bản Google crawl lần trước vẫn có noindex |
| Live Test | Indexing allowed: Yes | Phiên bản hiện tại đã bỏ noindex |
| Google Index | Last crawl: 5 ngày trước | Google chưa crawl lại sau khi sửa |
| Live Test | URL can be indexed | Không thấy lỗi truy cập/index directive trong phép thử hiện tại |

Hướng xử lý: xác minh noindex đã bị xóa ở HTML và HTTP header, kiểm tra các điều kiện khác, rồi có thể yêu cầu index lại nếu trang quan trọng. Chờ Google crawl và cập nhật dữ liệu index. Không coi Live Test là xác nhận trang đã được index.

## 3. Đọc verdict tổng thể

Phần đầu URL Inspection đưa ra kết luận tổng quát về khả năng URL xuất hiện trong Google Search. Các nhãn hiển thị có thể thay đổi theo ngôn ngữ giao diện; hãy đọc cả phần chi tiết thay vì chỉ nhìn màu hoặc biểu tượng.

| Verdict | Ý nghĩa | Hướng xử lý |
|---|---|---|
| URL is on Google | URL đã được index và đủ điều kiện có thể xuất hiện, nhưng không bảo đảm sẽ được hiển thị cho mọi truy vấn | Kiểm tra Page indexing, canonical và Performance nếu trang không có traffic |
| URL is on Google, but has issues | URL đã được index nhưng có vấn đề ở enhancement hoặc trải nghiệm bổ sung | Mở phần lỗi để xác định ảnh hưởng; không mặc định trang bị loại khỏi index |
| URL is not on Google | URL hiện không có trong Google Index | Mở Page indexing để đọc lý do cụ thể |
| URL is an alternate version | Theo mô tả của URL Inspection, URL này là phiên bản AMP thay thế cho trang non-AMP canonical | Kiểm tra canonical đích; không xem đây là lỗi nếu quan hệ đúng |

### 3.1. URL is on Google không có nghĩa chắc chắn có impression

URL đã được index vẫn có thể không xuất hiện cho truy vấn mà bạn kỳ vọng. Search Console không bảo đảm một URL sẽ được hiển thị ở mọi vị trí, thiết bị, quốc gia hoặc truy vấn.

Nếu URL đã index nhưng không có traffic, tiếp tục kiểm tra:

- Trang có phù hợp với truy vấn mục tiêu không?
- Có nhu cầu tìm kiếm cho chủ đề không?
- Title và nội dung có đáp ứng ý định không?
- Có cạnh tranh hoặc thay đổi SERP không?
- Trang có được liên kết nội bộ và dễ khám phá không?
- Có manual action, security issue hoặc yêu cầu gỡ nội dung không?
- Dữ liệu Performance có đủ thời gian và bộ lọc đúng không?

Không yêu cầu index lại chỉ vì trang có ít impression.

### 3.2. URL is on Google, but has issues

Một trang có thể đã index nhưng structured data, AMP hoặc enhancement gặp lỗi. Điều đó có thể ảnh hưởng cách hiển thị kết quả nâng cao, không nhất thiết ngăn trang xuất hiện dưới dạng kết quả thông thường.

Hãy mở đúng mục Enhancement/Experience, đọc loại lỗi và phạm vi ảnh hưởng. Sửa structured data khi dữ liệu thực tế trên trang đủ điều kiện; không thêm markup để khai báo thông tin không hiển thị hoặc không đúng.

### 3.3. URL is an alternate version

Nhãn alternate version trong URL Inspection mô tả một trang AMP là phiên bản thay thế của trang non-AMP canonical. Google-selected canonical cho biết URL đại diện.

Không diễn giải nhãn này thành báo cáo đầy đủ về hreflang hoặc mọi phiên bản mobile/desktop. Search Console không dùng trạng thái alternate này để liệt kê các trang ngôn ngữ tương ứng.

## 4. Đọc các trường trong Page indexing hoặc Page availability

Tên phần có thể khác nhau tùy đang xem Google Index hay Live Test. Dữ liệu cốt lõi cần đọc gồm:

| Trường | Câu hỏi | Cách sử dụng |
|---|---|---|
| Indexing status / Availability | URL đã index hay có thể index không? | Đọc lý do cụ thể |
| Last crawl | Google crawl lần cuối khi nào? | Xác định dữ liệu có cũ không |
| Crawled as | Google dùng crawler nào? | Kiểm tra phiên bản mobile/desktop |
| Crawl allowed? | robots.txt có cho crawl không? | Tìm rule đang chặn |
| Page fetch | Google có tải được trang không? | Kiểm tra HTTP, server và access |
| Indexing allowed? | Có noindex hoặc directive chặn index không? | Kiểm tra meta robots và HTTP header |
| User-declared canonical | Website khai báo URL canonical nào? | So sánh với mục tiêu của website |
| Google-selected canonical | Google chọn URL nào làm đại diện? | Chẩn đoán duplicate/canonical |
| Sitemaps | Sitemap đã gửi nào được công cụ ghi nhận có chứa URL? | Kiểm tra discovery và khai báo |
| Referring page | Trang nào có thể đã giúp Google phát hiện URL? | Kiểm tra đường dẫn khám phá |

### 4.1. Last crawl

Last crawl là thời điểm Google truy cập URL trong lần crawl được báo cáo. Nội dung và chỉ thị Google Index hiển thị được tạo từ lần crawl đó.

Nếu website thay đổi sau thời điểm này:

- Kết quả Google Index có thể chưa phản ánh bản mới.
- Chạy Live Test để kiểm tra bản hiện tại.
- So sánh HTML, response header và trạng thái.
- Nếu thay đổi quan trọng và trang cần được xử lý lại, có thể Request indexing sau khi sửa.

Nếu Last crawl trống, URL có thể chưa được Google crawl. Kiểm tra URL có được phát hiện qua internal link hoặc sitemap không.

### 4.2. Crawled as

Trường này cho biết loại user agent Google dùng khi crawl, thường là smartphone hoặc desktop tùy loại crawl và công cụ.

Với website responsive, hãy kiểm tra nội dung chính và liên kết quan trọng xuất hiện trong bản render trên thiết bị di động. Đừng giả định HTML ban đầu hoặc bản desktop là toàn bộ nội dung Google thấy.

### 4.3. Crawl allowed?

- Yes: robots.txt không chặn crawler tại URL được kiểm tra.
- No: có rule robots.txt đang ngăn crawl.

Nếu URL cần được crawl, xác định đúng rule trong robots.txt và sửa phạm vi tối thiểu cần thiết. Đừng xóa toàn bộ quy tắc robots.txt nếu chỉ một đường dẫn bị chặn.

### 4.4. Page fetch

Page fetch cho biết Google có tải được trang từ máy chủ trong lần crawl hay không.

- Successful: Google tải được response; vẫn có thể không index vì lý do khác.
- Failed: xem mã hoặc lý do lỗi cụ thể.
- N/A: lỗi tổng quát mà công cụ không cung cấp chi tiết đầy đủ.

Nếu fetch lỗi, kiểm tra response thực tế, CDN, firewall, DNS, TLS, server logs, WAF, giới hạn tốc độ và khả năng phục vụ crawler hợp lệ.

### 4.5. Indexing allowed?

Trường này cho biết Google có thấy directive cấm index hay không.

Nếu No:
- Tìm meta robots noindex trong HTML.
- Kiểm tra X-Robots-Tag trong HTTP response header.
- Kiểm tra template/CMS có tự thêm noindex không.
- Kiểm tra môi trường staging hoặc rule publish.
- Nếu trang cần index, gỡ directive khỏi đúng URL và kiểm tra Live Test.

Nếu trang chủ ý không index, trạng thái này có thể hoàn toàn đúng.

**Lưu ý quan trọng:** nếu robots.txt chặn crawl, Google không thể đọc meta robots hoặc header của trang. Khi đó Indexing allowed? có thể hiển thị Yes dù trang có noindex ở response mà Google chưa đọc được. URL vẫn có thể được index dựa trên thông tin bên ngoài, dù Google không crawl được nội dung. Muốn ngăn index bằng noindex, crawler phải được phép truy cập để nhìn thấy directive.

### 4.6. User-declared canonical và Google-selected canonical

Hai trường này trả lời hai câu hỏi khác nhau:

- User-declared canonical: website muốn URL nào đại diện.
- Google-selected canonical: Google chọn URL nào làm đại diện sau khi phân tích các URL tương tự.

Nếu hai giá trị khác nhau, không vội kết luận Google bị lỗi. Hãy kiểm tra:

- Nội dung hai URL có thực sự giống hoặc gần giống không?
- Canonical có trỏ đến URL trả 200 và có thể index không?
- Redirect có đưa đến URL khác không?
- Internal links có trỏ nhất quán về URL mong muốn không?
- Sitemap có liệt kê URL canonical không?
- Có nhiều biến thể tham số, chữ hoa/thường hoặc dấu gạch cuối không?
- Các tín hiệu canonical có mâu thuẫn giữa HTML, header, sitemap và redirect không?

Google-selected canonical chỉ có trong dữ liệu index; Live Test không dự đoán được canonical Google sẽ chọn.

### 4.7. Sitemaps và Referring page

Sitemaps cho biết sitemap đã gửi trong Search Console hoặc được khai báo trong robots.txt mà công cụ có thể liên kết với URL. Không thấy sitemap ở đây không chứng minh Google không biết URL.

Referring page có thể là trang trực tiếp liên kết đến URL hoặc một trang cha sâu hơn trong đường dẫn khám phá. Trường này có thể trống dù URL được phát hiện qua một nguồn khác.

Cách xử lý:
- Bảo đảm URL quan trọng có trong sitemap phù hợp.
- Bảo đảm trang quan trọng có internal link crawlable.
- Không đưa URL redirect, noindex hoặc canonical không mong muốn vào sitemap.
- Không coi sitemap là lệnh buộc Google index.

## 5. Chẩn đoán các trạng thái chưa được index

Không phải mọi URL chưa index đều là lỗi. Mục tiêu là index đúng các URL canonical có giá trị, không phải đạt 100% tổng số URL.

### 5.1. URL is unknown to Google

**Ý nghĩa:** Google chưa biết URL hoặc chưa ghi nhận đã thấy URL đó.

Nguyên nhân có thể:
- Trang mới xuất bản.
- Không có internal link dẫn đến trang.
- Sitemap chưa được gửi hoặc chưa được xử lý.
- Trang nằm sâu trong cấu trúc website.
- Property hoặc biến thể URL đang inspect không đúng.

Hướng xử lý:
1. Xác minh URL công khai, trả 200 và không yêu cầu đăng nhập.
2. Thêm internal link từ trang đã được crawl.
3. Đưa URL canonical vào sitemap phù hợp.
4. Kiểm tra robots.txt và noindex.
5. Dùng Live Test để xác nhận có thể truy cập.
6. Với một URL quan trọng, có thể Request indexing.

### 5.2. Discovered - currently not indexed

**Ý nghĩa:** Google đã phát hiện URL nhưng chưa crawl. Google có thể đã lên kế hoạch crawl rồi dời lịch để tránh gây quá tải cho website; trường Last crawl thường trống.

Đây là trạng thái discovery/crawl, không phải bằng chứng rằng Google đã đọc và đánh giá nội dung.

Kiểm tra:
- URL có quan trọng và cần index không?
- Có internal link rõ từ trang quan trọng không?
- Sitemap có chứa URL canonical không?
- Có quá nhiều URL tham số, bộ lọc, phân trang hoặc biến thể không cần index không?
- Máy chủ có ổn định và đáp ứng tốt không?
- Có đột biến số lượng URL mới khiến crawl bị dàn trải không?

Hướng xử lý:
- Ưu tiên crawl path cho trang quan trọng qua internal links.
- Giảm URL trùng hoặc biến thể không có giá trị.
- Giữ sitemap sạch, cập nhật lastmod khi nội dung thực sự thay đổi.
- Theo dõi tải máy chủ và log crawler.
- Không gửi Request indexing liên tục cho hàng nghìn URL; công cụ có giới hạn theo property và không bảo đảm index.

### 5.3. Crawled - currently not indexed

**Ý nghĩa:** Google đã crawl trang nhưng hiện chưa đưa trang vào index. Đây là trạng thái phổ biến và không tự động có nghĩa website gặp lỗi kỹ thuật.

Kiểm tra theo thứ tự:
1. Nội dung có độc lập và hữu ích so với URL khác không?
2. Trang có nội dung chính đủ rõ hay chủ yếu là template, menu và đoạn chung?
3. Có nội dung trùng lặp hoặc gần trùng không?
4. Google có chọn canonical khác không?
5. Nội dung có được render đầy đủ không?
6. Trang có trả nội dung lỗi, trang trống hoặc thông báo không tìm thấy nhưng HTTP 200 không?
7. Internal links có thể hiện vai trò của trang trong website không?
8. Trang có phù hợp với mục tiêu index của website không?

Hướng xử lý:
- Bổ sung thông tin độc lập, có ích và đáp ứng intent.
- Hợp nhất các trang thực sự trùng lặp khi phù hợp.
- Sửa canonical nếu khai báo sai.
- Sửa nội dung render, lỗi server hoặc response nếu có.
- Giảm các URL biến thể không cần index.
- Kiểm tra lại sau khi có thay đổi đáng kể.

Không có một nút hoặc thủ thuật bảo đảm chuyển trạng thái Crawled - currently not indexed thành indexed. Request indexing không thay thế việc cải thiện giá trị và tính độc lập của trang.

### 5.4. Phân biệt Discovered và Crawled

| Trạng thái | Google đã phát hiện URL? | Google đã crawl URL? | Trọng tâm chẩn đoán |
|---|---|---|---|
| Discovered - currently not indexed | Có | Chưa | Discovery, ưu tiên crawl, cấu trúc link, sitemap, tải máy chủ |
| Crawled - currently not indexed | Có | Có | Nội dung, chất lượng, duplicate, canonical, render và index signals |

Đừng xử lý hai trạng thái bằng cùng một checklist. Nếu chưa crawl, cải thiện khả năng khám phá và khả năng phục vụ. Nếu đã crawl, kiểm tra Google đã nhận nội dung gì và vì sao trang chưa được chọn để index.

## 6. Chẩn đoán lỗi crawl và HTTP

### 6.1. URL blocked by robots.txt

**Ý nghĩa:** robots.txt ngăn Google crawl URL.

Kiểm tra:
- Rule User-agent áp dụng.
- Allow/Disallow cụ thể.
- Wildcard và ký tự kết thúc.
- Đường dẫn thư mục có bị chặn ngoài ý muốn không.
- URL có query hoặc biến thể đường dẫn khác không.

Nếu trang cần index:
1. Xác định rule đang chặn.
2. Sửa rule để cho phép crawl URL cần thiết.
3. Kiểm tra robots.txt sau khi cập nhật.
4. Chạy Live Test.
5. Nếu không còn bị chặn và trang đủ điều kiện, có thể Request indexing.

Nếu trang cần loại khỏi index, robots.txt không phải cơ chế thay thế noindex. Cần cho phép Google crawl để đọc directive noindex, hoặc dùng phương án gỡ URL phù hợp với mục tiêu.

### 6.2. URL marked noindex

**Ý nghĩa:** Google thấy chỉ thị noindex và không index URL.

Nguồn có thể:
- Meta robots trong HTML.
- X-Robots-Tag trong HTTP response header.
- Cấu hình CMS hoặc plugin SEO.
- Template hoặc rule theo loại trang.
- Môi trường staging bị đẩy lên production.

Nếu trang cần index:
- Xóa noindex ở đúng nguồn phát sinh.
- Kiểm tra cả HTML và response header.
- Kiểm tra bản render của trang.
- Chạy Live Test.
- Sau khi xác nhận directive đã hết, có thể Request indexing.

Nếu trang không nên index, giữ noindex và kiểm tra các URL biến thể cũng được xử lý nhất quán.

### 6.3. Server error (5xx)

**Ý nghĩa:** máy chủ trả lỗi nhóm 5xx khi Google yêu cầu trang.

Nguyên nhân có thể:
- 500 do ứng dụng.
- 502/503 do upstream hoặc bảo trì.
- 504 do timeout.
- CDN hoặc load balancer không kết nối được origin.
- Máy chủ quá tải.
- WAF hoặc middleware xử lý request sai.

Hướng xử lý:
1. Đối chiếu thời gian lỗi với server logs.
2. Kiểm tra status thực tế từ nhiều lần request.
3. Kiểm tra origin, CDN, load balancer và database.
4. Kiểm tra timeout và giới hạn tài nguyên.
5. Xác minh Googlebot thật không bị chặn nhầm; không dựa vào user-agent tự khai báo mà không xác thực.
6. Sau khi hệ thống ổn định, chạy Live Test và theo dõi lần crawl tiếp theo.

Nếu Google gặp lỗi 5xx, phiên bản cũ đã index có thể còn được hiển thị trong một thời gian. Không giả định mọi URL biến mất ngay lập tức.

### 6.4. Redirect error

Google có thể báo lỗi khi gặp:
- Redirect loop.
- Redirect chain quá dài.
- URL redirect vượt giới hạn độ dài.
- URL đích rỗng hoặc sai trong chuỗi redirect.

Hướng xử lý:
- Dùng công cụ kiểm tra HTTP để ghi lại từng hop.
- Sửa loop.
- Rút chuỗi về một redirect trực tiếp đến URL cuối.
- Kiểm tra scheme, host, path và query.
- Cập nhật internal links và sitemap dùng URL cuối cùng.
- Kiểm tra canonical của trang đích.

URL redirect thường không phải URL cần index; URL đích mới là URL cần được kiểm tra.

### 6.5. Soft 404

**Ý nghĩa:** trang trả HTTP 200 nhưng nội dung trông giống trang không tồn tại hoặc không có nội dung hữu ích.

Ví dụ:
- Trang sản phẩm hết hàng chỉ hiện thông báo “không tìm thấy”.
- Trang danh mục rỗng nhưng vẫn trả 200.
- Trang lỗi tùy chỉnh trả 200.
- URL sai hiển thị trang chung chung.

Hướng xử lý:
- Nếu tài nguyên đã bị xóa và không có thay thế, trả 404 hoặc 410 đúng ngữ nghĩa.
- Nếu có trang thay thế thực sự tương ứng, redirect đến trang thay thế.
- Nếu trang vẫn cần tồn tại, bổ sung nội dung có giá trị và đảm bảo người dùng có thể hoàn thành tác vụ.
- Kiểm tra screenshot và HTML trong Live Test để hiểu Google thấy gì.

Không redirect mọi soft 404 về trang chủ; đích không liên quan có thể tạo trải nghiệm kém và không giải quyết nguyên nhân.

### 6.6. Not found (404)

404 không nhất thiết là lỗi cần sửa.

| Tình huống | Hướng xử lý |
|---|---|
| Trang đã xóa và không có thay thế | Giữ 404 hoặc 410 |
| Trang chuyển sang URL mới tương ứng | Redirect 301 đến URL mới |
| Trang bị xóa nhầm | Khôi phục trang hoặc URL phù hợp |
| Internal link vẫn trỏ đến URL đã xóa | Sửa hoặc gỡ internal link |
| Sitemap còn chứa URL 404 | Xóa URL khỏi sitemap |
| URL sai do lỗi nhập liệu hoặc liên kết ngoài | Không tạo redirect tùy tiện nếu không có trang thay thế |

Google có thể tiếp tục crawl URL 404 đã biết trong một thời gian để xác định đây có phải lỗi tạm thời không.

### 6.7. 401, 403 và các lỗi 4xx khác

- 401 Unauthorized: URL yêu cầu xác thực; Googlebot không đăng nhập như người dùng có tài khoản.
- 403 Forbidden: máy chủ từ chối request của Googlebot.
- Other 4xx: lỗi client khác không thuộc nhóm được phân loại riêng.

Nếu trang công khai cần index:
- Kiểm tra login wall và quyền truy cập.
- Kiểm tra CDN, firewall, WAF, rate limit và rule chống bot.
- Xác minh Googlebot bằng phương pháp chính thức trước khi tạo ngoại lệ.
- Không mở toàn bộ hệ thống hoặc bỏ bảo vệ chỉ để xử lý một URL.
- Kiểm tra lại bằng Live Test.

## 7. Chẩn đoán duplicate và canonical

Google không cần index mọi URL có thể truy cập. Nếu nhiều URL có nội dung giống hoặc rất gần nhau, Google có thể nhóm chúng và chọn một URL canonical đại diện.

### 7.1. Duplicate without user-selected canonical

**Ý nghĩa:** Google thấy URL là bản trùng của một URL khác nhưng website không khai báo canonical rõ ràng; Google tự chọn URL đại diện.

Nếu URL thay thế không cần xuất hiện riêng, trạng thái này có thể hoàn toàn bình thường.

Nếu URL cần index riêng:
- Xác định nội dung có thực sự khác biệt về mục đích và giá trị không.
- Nếu khác biệt thực chất, thể hiện rõ trong nội dung và cấu trúc.
- Nếu thực sự là bản trùng, chọn canonical phù hợp.
- Đồng bộ internal links, sitemap và redirect với lựa chọn canonical.

### 7.2. Duplicate, Google chose different canonical than user

**Ý nghĩa:** website khai báo một URL canonical nhưng Google cho rằng URL khác là bản đại diện tốt hơn.

Quy trình:
1. Inspect URL đang bị báo.
2. Ghi lại User-declared canonical.
3. Ghi lại Google-selected canonical.
4. Mở cả hai URL và so sánh nội dung.
5. Kiểm tra status code, redirect và indexability.
6. Kiểm tra internal links và sitemap.
7. Kiểm tra canonical trong HTML và HTTP header.
8. Xác định liệu hai URL có thực sự tương đương không.

Nếu Google chọn URL đúng theo mục tiêu, không cần cố ép URL duplicate xuất hiện.

Nếu Google chọn sai:
- Sửa canonical về URL có nội dung tương ứng và có thể index.
- Đảm bảo URL canonical trả 200 và không noindex.
- Dùng URL canonical nhất quán trong internal links và sitemap.
- Tránh redirect/canonical chéo mâu thuẫn.
- Nếu hai trang không phải duplicate, làm rõ khác biệt về nội dung và mục đích; không chỉ thay vài từ hoặc title.

### 7.3. Alternate page with proper canonical tag

Đây thường là trạng thái hợp lệ khi một URL là phiên bản thay thế của URL canonical và quan hệ canonical được thiết lập đúng, ví dụ một số quan hệ AMP hoặc phiên bản thiết bị.

Không cần cố index tất cả URL alternate. Hãy kiểm tra URL canonical đã được index và có đúng trang đại diện không.

Trạng thái alternate trong Page indexing không phải danh sách toàn bộ phiên bản ngôn ngữ. Hãy dùng kiểm tra hreflang riêng cho kiến trúc đa ngôn ngữ.

### 7.4. Indexed, though blocked by robots.txt

Một URL có thể được index dù robots.txt chặn crawl, nếu Google biết URL qua nguồn bên ngoài hoặc liên kết khác.

Khi đó:
- Google không thể crawl nội dung.
- Google có thể chỉ biết URL và một số thông tin từ nguồn khác.
- Snippet có thể rất hạn chế.
- Google không thể đọc noindex bị đặt trong trang mà robots.txt đang chặn.

Nếu muốn trang index với nội dung đầy đủ, cho phép crawl. Nếu muốn loại trang khỏi index, cần cho phép crawl để Google đọc noindex hoặc dùng quy trình gỡ URL phù hợp.

### 7.5. Page indexed without content

Trạng thái này có nghĩa URL đã được index nhưng Google không đọc được nội dung như mong đợi. Nguyên nhân có thể liên quan đến định dạng không được hỗ trợ hoặc cloaking.

Kiểm tra:
- HTML response có nội dung chính không?
- JavaScript có render nội dung quan trọng không?
- Nội dung có phụ thuộc tương tác mà crawler không thực hiện được không?
- Máy chủ có trả nội dung khác theo user-agent không?
- Có lỗi encoding hoặc content type không?
- Có nội dung bị chặn bởi tài nguyên cần thiết không?
- Có trang trung gian, challenge hoặc nội dung bảo vệ bot không?

Dùng View crawled page và Live Test để kiểm tra HTML, tài nguyên tải và bản render. Không vội thay đổi canonical nếu vấn đề thực sự là Google không đọc được nội dung.

## 8. Chọn hướng xử lý theo tín hiệu

Một trình tự thực dụng giúp tránh sửa sai lớp.

| Kết quả inspect | Kiểm tra đầu tiên | Hướng xử lý chính |
|---|---|---|
| URL unknown to Google | Property, internal links, sitemap | Tăng khả năng khám phá |
| Discovered - currently not indexed | Discovery, số lượng URL, tải máy chủ | Ưu tiên link, giảm URL rác, kiểm tra crawl capacity |
| Crawled - currently not indexed | Nội dung, duplicate, canonical, render | Tăng giá trị riêng hoặc sửa tín hiệu index |
| Crawl allowed: No | robots.txt | Cho phép crawl nếu trang cần index |
| Indexing allowed: No | meta robots/X-Robots-Tag | Gỡ noindex nếu trang cần index |
| Page fetch failed 5xx | Server/CDN/WAF/logs | Sửa độ ổn định và khả năng phục vụ |
| Redirect error | Redirect chain/loop | Sửa chuỗi và đích cuối |
| Soft 404 | Nội dung và HTTP status | Trả đúng 404/410 hoặc bổ sung nội dung thật |
| 401/403 | Authentication/WAF | Mở truy cập công khai đúng phạm vi |
| Duplicate without user canonical | Quan hệ nội dung và canonical | Chọn canonical nếu cần |
| Google chose different canonical | So sánh user-declared với Google-selected | Đồng bộ tín hiệu hoặc làm rõ tính độc lập |
| Alternate with proper canonical | URL canonical đích | Thường không cần sửa |
| Indexed, though blocked by robots | robots.txt và mục tiêu index | Cho crawl nếu cần nội dung; dùng noindex đúng cách nếu cần loại |
| Page indexed without content | Rendered HTML, JS, response | Sửa khả năng đọc và nội dung được render |
| URL is on Google but has issues | Enhancements/Experience | Sửa lỗi enhancement nếu cần rich result |

## 9. Quy trình chẩn đoán một URL từ đầu đến cuối

### Bước 1: Xác định mục tiêu của URL

Trước khi sửa, trả lời:
- Đây có phải trang cần index không?
- Có phải URL canonical của nhóm nội dung không?
- Trang có cần xuất hiện độc lập trong Search không?
- Trang là sản phẩm, danh mục, bài viết, bộ lọc, trang tìm kiếm nội bộ hay URL tracking?
- Có trang thay thế phù hợp không?

Một URL noindex hoặc duplicate có thể đang hoạt động đúng theo thiết kế.

### Bước 2: Inspect URL trong Google Index

Ghi lại:
- Verdict tổng thể.
- Indexing status.
- Last crawl.
- Crawled as.
- Crawl allowed.
- Page fetch.
- Indexing allowed.
- User-declared canonical.
- Google-selected canonical.
- Sitemaps.
- Referring page.

Không chỉ chụp phần đầu verdict rồi kết luận. Lý do thường nằm trong phần Page indexing chi tiết.

### Bước 3: Chọn nhánh nguyên nhân

- Chưa biết URL: kiểm tra discovery.
- Chưa crawl: kiểm tra crawl priority và khả năng phục vụ.
- Đã crawl nhưng chưa index: kiểm tra nội dung, duplicate và canonical.
- Crawl bị chặn: kiểm tra robots.
- Index bị chặn: kiểm tra noindex.
- Fetch lỗi: kiểm tra HTTP/server.
- Canonical khác mong muốn: kiểm tra tín hiệu canonical.
- URL đã index nhưng không có traffic: chuyển sang phân tích nhu cầu, intent, thứ hạng và SERP.

### Bước 4: Chạy Live Test khi cần

Dùng Live Test để kiểm tra bản hiện tại:
- URL có truy cập được không?
- Robots có cho crawl không?
- Fetch có thành công không?
- Indexing directive có cho phép không?
- HTML và tài nguyên render có đúng không?
- Screenshot có hiển thị nội dung chính không?

Nhớ rằng Live Test không xác nhận sitemap, referring page, duplicate hay canonical được Google chọn.

### Bước 5: Xem rendered page và response

Dùng View crawled page hoặc View tested page để kiểm tra:
- HTML được trả về.
- HTTP response và headers.
- Tài nguyên đã tải.
- JavaScript output.
- Screenshot của Live Test.
- Lỗi hoặc tài nguyên không tải được.

Nếu Google thấy nội dung khác người dùng, kiểm tra server, CDN, JavaScript, cache và điều kiện user-agent.

### Bước 6: Đối chiếu hệ thống website

Kiểm tra:
- robots.txt.
- Meta robots.
- X-Robots-Tag.
- Canonical.
- Redirect.
- Sitemap.
- Internal links.
- CMS template.
- Server/CDN/WAF logs.
- Nội dung thực tế và tính độc lập.

### Bước 7: Sửa đúng nguyên nhân

Mỗi lần nên ghi rõ:
- Nguyên nhân đã xác minh.
- URL hoặc nhóm URL bị ảnh hưởng.
- Thành phần được sửa.
- Thời điểm deploy.
- Kết quả kiểm tra sau sửa.
- Rủi ro hoặc URL cần theo dõi.

Không thay cùng lúc robots, canonical, nội dung và redirect nếu chưa hiểu mối quan hệ; nếu kết quả thay đổi sẽ khó xác định nguyên nhân.

### Bước 8: Kiểm tra lại và yêu cầu crawl khi phù hợp

Sau khi sửa:
1. Chạy Live Test.
2. Xác minh đúng trạng thái mong muốn.
3. Nếu một URL quan trọng đã thay đổi, có thể Request indexing.
4. Nếu cập nhật nhiều URL, cập nhật sitemap và gửi sitemap thay vì gửi yêu cầu từng URL.
5. Với issue trong Page indexing report, chỉ Validate fix sau khi đã sửa tất cả URL thuộc phạm vi cần sửa.
6. Theo dõi trạng thái sau lần crawl tiếp theo.

## 10. Request indexing, sitemap và Validate fix

### 10.1. Request indexing

Request indexing thông báo cho Google rằng một URL mới hoặc đã cập nhật sẵn sàng được xem xét crawl lại.

Điều cần biết:
- Có giới hạn số lần gửi theo property mỗi ngày.
- Không bảo đảm URL được index.
- Không bảo đảm thứ hạng hoặc thời điểm xuất hiện.
- Không thay thế sitemap cho số lượng lớn URL.
- Không giải quyết vấn đề nội dung yếu, duplicate hoặc canonical sai.

Chỉ yêu cầu khi URL quan trọng, đã sửa vấn đề hoặc vừa xuất bản nội dung cần được khám phá.

### 10.2. Khi nào dùng sitemap?

Dùng sitemap để khai báo tập URL canonical quan trọng, đặc biệt với website lớn hoặc khi có nhiều trang mới/cập nhật.

Sitemap nên:
- Chỉ chứa URL canonical muốn index.
- Không chứa URL redirect, noindex hoặc lỗi.
- Dùng URL đầy đủ, đúng host và giao thức.
- Cập nhật lastmod khi nội dung thực sự thay đổi.
- Được khai báo hoặc gửi trong Search Console.

Sitemap giúp Google khám phá URL; nó không buộc Google index từng URL.

### 10.3. Validate fix trong Page indexing report

Validate fix dùng để yêu cầu Google kiểm tra lại các URL thuộc một issue trong Page indexing report sau khi đã sửa.

Quy trình:
1. Mở issue cụ thể trong Page indexing report.
2. Xem phạm vi URL và source của issue.
3. Sửa tất cả trường hợp cần sửa.
4. Xác minh mẫu URL bằng Live Test.
5. Chọn Validate fix.
6. Theo dõi trạng thái validation và URL còn lỗi.

Không bấm Validate fix trước khi sửa toàn bộ phạm vi. Nếu Google tìm thấy một trường hợp vẫn còn lỗi, quá trình validation có thể thất bại.

Validation có thể mất nhiều ngày hoặc lâu hơn; không xem trạng thái Pending/Started là bằng chứng sửa lỗi đã hoàn tất.

## 11. Phân biệt lỗi cần sửa với trạng thái đúng

Không phải mọi dòng Not indexed đều cần được chuyển thành Indexed.

Ví dụ không cần index:
- Trang kết quả tìm kiếm nội bộ.
- URL lọc/sắp xếp trùng với danh mục.
- Trang có noindex theo chủ đích.
- URL redirect sang trang mới.
- Bản duplicate không phải canonical.
- Trang đã xóa và trả 404/410.
- Trang chỉ phục vụ hệ thống hoặc người dùng đã đăng nhập.

Ví dụ cần kiểm tra:
- Trang sản phẩm đang bán nhưng bị noindex ngoài ý muốn.
- Bài viết quan trọng bị robots.txt chặn.
- Trang mới không có internal link.
- Trang canonical bị Google chọn sang URL sai.
- Trang có nội dung nhưng trả soft 404.
- URL quan trọng liên tục trả 5xx.

Mục tiêu là index đúng trang đại diện và có giá trị, không phải tối đa hóa số URL xanh.

## 12. Ví dụ chẩn đoán thực tế

### 12.1. Trang sản phẩm mới ở trạng thái Discovered - currently not indexed

Dữ liệu:
- URL đã xuất hiện trong sitemap.
- Last crawl trống.
- Trang sản phẩm trả 200 khi truy cập trực tiếp.
- Không có noindex.
- Internal link chỉ xuất hiện ở trang phân trang sâu.

Chẩn đoán:
- Google đã biết URL nhưng chưa crawl.
- Khả năng khám phá nội bộ còn yếu.
- Chưa có bằng chứng Google đã đọc và đánh giá nội dung.

Hành động:
- Thêm link từ danh mục hoặc trang sản phẩm liên quan.
- Đảm bảo sitemap hợp lệ và URL canonical.
- Kiểm tra máy chủ không bị quá tải.
- Live Test để xác minh truy cập.
- Có thể Request indexing vì đây là URL quan trọng.
- Theo dõi lần crawl tiếp theo.

### 12.2. Bài hướng dẫn ở trạng thái Crawled - currently not indexed

Dữ liệu:
- Crawl allowed: Yes.
- Page fetch: Successful.
- Indexing allowed: Yes.
- Canonical tự tham chiếu.
- Google đã crawl nhưng chưa index.

Chẩn đoán:
- Không thấy lỗi truy cập hoặc directive.
- Cần xem chất lượng và tính độc lập của nội dung.
- Bài có thể gần giống nhiều trang hướng dẫn khác, hoặc phần lớn nội dung chỉ là template.

Hành động:
- So sánh với các bài cùng chủ đề.
- Bổ sung quy trình, ảnh thực tế, thông số và câu trả lời riêng nếu có bằng chứng.
- Xóa đoạn chung lặp lại.
- Kiểm tra rendered HTML.
- Giữ canonical nếu URL là trang đại diện.
- Kiểm tra lại sau thay đổi có ý nghĩa.

### 12.3. Trang quan trọng bị robots.txt chặn

Dữ liệu:
- Crawl allowed: No.
- Indexing allowed: Yes.
- URL không được crawl.

Chẩn đoán:
- Google không thể đọc nội dung và cũng không thể thấy meta robots trong trang.
- Trường Indexing allowed: Yes không có nghĩa URL chắc chắn indexable.

Hành động:
- Kiểm tra rule robots.txt.
- Nếu trang cần index, bỏ rule chặn đúng phạm vi.
- Live Test lại.
- Kiểm tra directive noindex sau khi Google có thể crawl.
- Request indexing khi trang đã đủ điều kiện.

### 12.4. Google chọn canonical khác

Dữ liệu:
- User-declared canonical: /products/airpure-a300-red/
- Google-selected canonical: /products/airpure-a300/
- Hai trang gần như giống nhau, khác màu sắc và một số ảnh.

Chẩn đoán:
- Google coi URL màu đỏ là duplicate của URL sản phẩm chính.
- Có thể nội dung và tín hiệu website chưa thể hiện đây là biến thể cần index riêng.

Hành động:
- Xác định biến thể màu có cần landing page riêng không.
- Nếu cần URL riêng, cung cấp nội dung và thông tin sản phẩm riêng có giá trị, tránh chỉ thay một vài từ.
- Nếu biến thể không cần index độc lập, giữ canonical về sản phẩm đại diện.
- Đồng bộ internal links, sitemap và canonical theo lựa chọn.

### 12.5. URL is on Google nhưng không có click

Dữ liệu:
- Page indexing status: Page is indexed.
- URL is on Google.
- Performance có impression nhưng click thấp.

Chẩn đoán:
- Đây không phải lỗi index.
- Cần kiểm tra truy vấn, vị trí, CTR, title/snippet, intent và đối thủ trên SERP.

Hành động:
- Phân tích truy vấn có impression.
- So sánh title/snippet với nhu cầu tìm kiếm.
- Kiểm tra vị trí và loại kết quả trên SERP.
- Cải thiện nội dung và cách trình bày nếu có cơ sở.
- Theo dõi Performance sau thay đổi.

## 13. Cây quyết định nhanh

~~~mermaid
flowchart TD
    A[Inspect URL trong Google Index] --> B{URL is on Google?}
    B -->|Yes| C{Có issues?}
    C -->|No| D[Kiểm tra Performance nếu thiếu traffic]
    C -->|Yes| E[Đọc Enhancement / Experience]
    B -->|No| F[Đọc Page indexing status]
    F --> G{Nguyên nhân chính?}
    G -->|Unknown / Discovered| H[Discovery, internal links, sitemap, crawl capacity]
    G -->|Crawled not indexed| I[Content, duplicate, canonical, rendered page]
    G -->|Robots blocked| J[Kiểm tra robots.txt]
    G -->|Noindex| K[Kiểm tra meta robots / X-Robots-Tag]
    G -->|Fetch / HTTP error| L[Server, CDN, WAF, redirect, 4xx/5xx]
    G -->|Duplicate / canonical| M[So sánh user-declared và Google-selected]
    H --> N[Live Test sau khi sửa]
    I --> N
    J --> N
    K --> N
    L --> N
    M --> N
    N --> O{Live Test đạt?}
    O -->|No| P[Sửa lỗi còn lại]
    P --> N
    O -->|Yes| Q[Request indexing nếu URL quan trọng]
    Q --> R[Theo dõi Google Index sau lần crawl tiếp theo]
~~~

Cây quyết định giúp định hướng bước tiếp theo. Kết quả cuối cùng vẫn cần đối chiếu dữ liệu thực tế, mục tiêu index của URL và chất lượng trang.

## 14. Mẫu ghi nhận một ca chẩn đoán

Dùng mẫu sau để đội SEO, content và kỹ thuật cùng làm việc trên một kết luận thống nhất.

| Trường | Nội dung cần ghi |
|---|---|
| URL | URL tuyệt đối được inspect |
| Property | Domain property hoặc URL-prefix property |
| Mục tiêu index | Có/không; lý do |
| Verdict | URL is on Google / not on Google / alternate |
| Indexing status | Nguyên văn trạng thái trong công cụ |
| Last crawl | Ngày giờ được báo cáo |
| Crawl allowed | Yes/No |
| Page fetch | Successful/Failed/N/A và mã lỗi |
| Indexing allowed | Yes/No |
| User-declared canonical | URL được website khai báo |
| Google-selected canonical | URL Google chọn |
| Sitemap/referring page | Nguồn khám phá được ghi nhận |
| Live Test | Kết quả hiện tại |
| Root cause | Nguyên nhân đã xác minh |
| Fix | Thay đổi cụ thể |
| Owner | Người/bộ phận chịu trách nhiệm |
| Recheck | Ngày kiểm tra lại |
| Outcome | Trạng thái sau lần crawl tiếp theo |

### 14.1. Ví dụ bản ghi

| Trường | Giá trị minh họa |
|---|---|
| URL | https://shop.example.com/guides/choose-air-purifier/ |
| Mục tiêu index | Có |
| Verdict | URL is not on Google |
| Indexing status | Crawled - currently not indexed |
| Last crawl | 2026-12-02 |
| Crawl allowed | Yes |
| Page fetch | Successful |
| Indexing allowed | Yes |
| User-declared canonical | Chính URL đang kiểm tra |
| Google-selected canonical | Chưa có canonical khác được chọn trong dữ liệu |
| Root cause | Bài có phần nội dung chính quá giống các trang hướng dẫn khác; cần đánh giá thêm trước khi kết luận |
| Fix | Bổ sung quy trình đo và ví dụ thực tế đã xác minh; rà soát nội dung trùng |
| Recheck | Sau khi deploy và Google crawl lại |

Dữ liệu trên chỉ là tình huống học tập, không phải kết quả từ một property thật.

## 15. Những lỗi diễn giải thường gặp

| Cách hiểu sai | Cách hiểu đúng |
|---|---|
| URL is on Google nghĩa là chắc chắn có impression | Chỉ cho biết URL đã index và đủ điều kiện có thể xuất hiện |
| Live Test đạt nghĩa là trang đã index | Live Test chỉ kiểm tra khả năng truy cập/phân tích hiện tại |
| Not indexed luôn là lỗi | Duplicate, noindex có chủ đích hoặc URL đã xóa có thể là trạng thái đúng |
| robots.txt chặn và noindex giống nhau | robots.txt chặn crawl; noindex là directive index mà Google phải crawl để đọc |
| Indexing allowed: Yes chứng minh không có noindex | Nếu robots chặn, Google không thể đọc noindex |
| Discovered - currently not indexed nghĩa là nội dung kém | URL chưa được crawl; kiểm tra discovery và crawl scheduling |
| Crawled - currently not indexed nghĩa là Google có lỗi | Google đã crawl nhưng chưa index; kiểm tra nội dung, duplicate và tín hiệu |
| Google-selected canonical luôn phải trùng user-declared | Google có thể chọn URL khác nếu tín hiệu cho thấy đó là đại diện phù hợp hơn |
| Không thấy sitemap trong URL Inspection nghĩa là Google không biết URL | URL có thể được phát hiện qua nguồn khác |
| Request indexing bảo đảm index trong ngày | Không bảo đảm và có giới hạn theo property |
| Phải index 100% URL trong website | Chỉ các URL canonical quan trọng cần được index |
| Validate fix là nút gửi yêu cầu index một URL | Đây là quy trình xác nhận sửa một issue trong Page indexing report |

## 16. Checklist chẩn đoán URL Inspection

### Trước khi inspect
- [ ] Đã chọn đúng property.
- [ ] Đã xác định URL cần index hay không.
- [ ] Đã kiểm tra đúng biến thể URL.
- [ ] Đã xác định URL canonical dự kiến.

### Trong Google Index
- [ ] Đã đọc verdict tổng thể.
- [ ] Đã đọc Page indexing status.
- [ ] Đã ghi Last crawl và Crawled as.
- [ ] Đã kiểm tra Crawl allowed.
- [ ] Đã kiểm tra Page fetch.
- [ ] Đã kiểm tra Indexing allowed.
- [ ] Đã so sánh User-declared canonical và Google-selected canonical.
- [ ] Đã xem Sitemaps và Referring page nếu có.

### Trong Live Test
- [ ] Đã kiểm tra URL có thể truy cập.
- [ ] Đã kiểm tra robots và fetch.
- [ ] Đã kiểm tra directive index.
- [ ] Đã xem rendered page và tài nguyên cần thiết.
- [ ] Đã nhớ rằng Live Test không kiểm tra duplicate/canonical, sitemap hoặc chất lượng index.

### Sau khi chẩn đoán
- [ ] Đã xác định nguyên nhân thay vì chỉ ghi lại trạng thái.
- [ ] Đã sửa đúng lớp: discovery, crawl, HTTP, noindex, canonical hoặc content.
- [ ] Đã kiểm tra URL và các template/URL cùng nhóm.
- [ ] Đã chạy Live Test sau sửa.
- [ ] Chỉ Request indexing khi URL quan trọng và đã sẵn sàng.
- [ ] Dùng sitemap cho nhiều URL.
- [ ] Chỉ Validate fix sau khi sửa toàn bộ phạm vi issue.
- [ ] Đã ghi owner, thời điểm và kết quả kiểm tra lại.

## 17. Bài tập tự kiểm tra

Một website thương mại điện tử có bốn URL cần kiểm tra:

**URL A – Trang sản phẩm mới**
- URL có trong sitemap.
- Last crawl trống.
- Verdict: URL is not on Google.
- Trạng thái: Discovered - currently not indexed.
- Trang trả HTTP 200 khi truy cập trực tiếp.

**URL B – Bài hướng dẫn**
- Last crawl cách đây ba ngày.
- Crawl allowed: Yes.
- Page fetch: Successful.
- Indexing allowed: Yes.
- Trạng thái: Crawled - currently not indexed.
- Nội dung gần giống một bài khác trên cùng website.

**URL C – Trang danh mục**
- Crawl allowed: No.
- Indexing allowed: Yes.
- robots.txt có rule Disallow áp dụng cho thư mục danh mục.
- Doanh nghiệp muốn trang này được index.

**URL D – Trang sản phẩm đã đổi URL**
- URL đang inspect là URL mới và trả HTTP 200.
- URL cũ trả redirect 301 đến URL mới.
- Page indexing của URL mới báo Duplicate, Google chose different canonical than user.
- User-declared canonical trên URL mới vẫn trỏ về URL cũ.
- Google-selected canonical là URL mới.
- Internal links vẫn trỏ phần lớn về URL cũ.

**Yêu cầu:**
1. Phân biệt URL nào chưa được crawl, URL nào đã crawl nhưng chưa index.
2. Đề xuất bước tiếp theo cho URL A và lý do không nên gửi yêu cầu index lặp lại.
3. Chọn hướng cải thiện URL B mà không chỉ thay title hoặc lặp từ khóa.
4. Xác định rule cần sửa cho URL C và giải thích vì sao Indexing allowed vẫn là Yes.
5. Sắp xếp lại redirect, canonical, internal links và sitemap cho URL D.
6. Nêu cách kiểm tra sau khi sửa và khi nào dùng Request indexing hoặc Validate fix.

**Gợi ý tự đối chiếu:**
- URL A đã được phát hiện nhưng chưa crawl. Ưu tiên internal link, sitemap sạch và kiểm tra tải máy chủ; có thể yêu cầu index một lần nếu đây là URL quan trọng.
- URL B đã được crawl và tải thành công nhưng chưa index. So sánh nội dung với bài kia, quyết định hợp nhất hoặc tạo giá trị riêng thực chất.
- URL C bị robots.txt chặn. Google không đọc được directive trong trang, nên Indexing allowed có thể vẫn là Yes. Gỡ đúng rule nếu trang cần crawl/index.
- URL D cần redirect URL cũ trực tiếp đến URL mới, canonical tự tham chiếu ở URL mới, internal links và sitemap dùng URL mới. Không giữ tín hiệu trỏ về URL cũ.
- Sau khi sửa, dùng Live Test để kiểm tra trạng thái hiện tại; Request indexing nếu URL mới quan trọng; Validate fix nếu có issue nhóm trong Page indexing report và đã sửa toàn bộ URL bị ảnh hưởng.

### Câu hỏi củng cố

**Câu 1.** Google Index và Live Test khác nhau thế nào?

**Gợi ý trả lời:** Google Index là dữ liệu từ lần crawl/index gần nhất; Live Test kiểm tra URL hiện tại theo thời gian thực và không dự đoán được canonical hoặc bảo đảm index.

**Câu 2.** Discovered - currently not indexed có nghĩa Google đã đọc nội dung chưa?

**Gợi ý trả lời:** Chưa. Google đã phát hiện URL nhưng chưa crawl.

**Câu 3.** Crawled - currently not indexed có nghĩa gì?

**Gợi ý trả lời:** Google đã crawl nhưng chưa đưa URL vào index. Cần xem chất lượng, duplicate, canonical và nội dung render; đây không tự động là lỗi.

**Câu 4.** Vì sao robots.txt chặn có thể đi cùng Indexing allowed: Yes?

**Gợi ý trả lời:** Google không thể crawl trang nên không đọc được meta robots hoặc X-Robots-Tag noindex. Trường này không chứng minh trang không có directive.

**Câu 5.** Live Test đạt có bảo đảm URL được index không?

**Gợi ý trả lời:** Không. Live Test không đánh giá đầy đủ canonical, duplicate, chất lượng, manual actions và các điều kiện khác.

**Câu 6.** Có cần index mọi URL trên website không?

**Gợi ý trả lời:** Không. Mục tiêu là index các URL canonical quan trọng; duplicate, trang lọc hoặc URL noindex có chủ đích có thể không cần index.

**Câu 7.** Khi nào nên Request indexing?

**Gợi ý trả lời:** Khi một URL quan trọng vừa được xuất bản hoặc sửa đáng kể, đã đủ điều kiện crawl/index và cần Google xem xét lại. Không dùng liên tục cho mọi URL.

## 18. Nguồn tham khảo

- **Google Search Console Help – URL Inspection tool:** https://support.google.com/webmasters/answer/9012289 — dữ liệu Google Index, Live Test, các trường crawl/index/canonical, giới hạn và điều kiện không được kiểm tra.
- **Google Search Console Help – Inspect and troubleshoot a single page:** https://support.google.com/webmasters/answer/12482179 — quy trình inspect một URL, verdict, Last crawl, Crawl allowed, Page fetch, Indexing allowed và canonical.
- **Google Search Console Help – Page indexing report:** https://support.google.com/webmasters/answer/7440203 — trạng thái indexed/not indexed, nguồn issue, validation, duplicate, redirect và các lý do không index.
- **Google Search Central – Ask Google to recrawl your URLs:** https://developers.google.com/search/docs/crawling-indexing/ask-google-to-recrawl — Request indexing, giới hạn và cách dùng sitemap khi có nhiều URL.
- **Google Search Central – How to specify a canonical URL:** https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls — canonical, duplicate và tín hiệu chọn URL đại diện.
- **Google Search Central – Robots meta tag, data-nosnippet, and X-Robots-Tag:** https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag — cách dùng noindex và HTTP header.
- **Google Search Central – Introduction to robots.txt:** https://developers.google.com/search/docs/crawling-indexing/robots/intro — cách robots.txt kiểm soát crawl và khác biệt với noindex.

Tài liệu Google Search Central và Search Console Help là căn cứ cho tên trạng thái, giới hạn công cụ và quy trình xử lý. Giao diện có thể được bản địa hóa hoặc thay đổi; khi thao tác, ưu tiên phần giải thích chi tiết đang hiển thị trong property thay vì chỉ dựa vào màu sắc hay vị trí nút.

## Kết luận

Chẩn đoán URL Inspection cần bắt đầu bằng việc phân biệt Google Index với Live Test. Google Index cho biết kết quả của lần crawl/index gần nhất; Live Test cho biết URL hiện tại có thể được truy cập và phân tích hay không, nhưng không bảo đảm index và không dự đoán canonical. Đọc verdict cùng Crawl allowed, Page fetch, Indexing allowed, Last crawl và hai trường canonical để xác định đúng lớp nguyên nhân. Discovered - currently not indexed cần kiểm tra discovery và crawl; Crawled - currently not indexed cần kiểm tra nội dung, duplicate và canonical. Robots, noindex, HTTP errors, redirect và soft 404 cần cách xử lý khác nhau. Chỉ Request indexing khi URL quan trọng đã sẵn sàng; dùng sitemap cho nhiều URL và Validate fix cho issue nhóm sau khi đã sửa toàn bộ phạm vi. Mục tiêu là index đúng URL canonical có giá trị, không phải đưa mọi URL vào Google Index.
