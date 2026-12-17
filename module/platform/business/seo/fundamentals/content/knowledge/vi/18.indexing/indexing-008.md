# Ưu tiên xử lý URL quan trọng và theo dõi quá trình tái xử lý

Một website có thể có hàng nghìn hoặc hàng triệu URL, nhưng không phải URL nào cũng có giá trị như nhau và không phải URL nào cũng cần được lập chỉ mục. Khi phát hiện trang quan trọng chưa được index, bị loại khỏi chỉ mục hoặc Google chọn một canonical khác, nhóm SEO cần xác định nguyên nhân, đánh giá mức độ ảnh hưởng và sắp xếp thứ tự xử lý. Nếu gửi yêu cầu lập chỉ mục cho mọi URL mà không sửa nguyên nhân, công sức sẽ bị phân tán và vấn đề có thể lặp lại.

Tái xử lý URL là quá trình công cụ tìm kiếm thu thập lại, phân tích và đánh giá URL sau khi website có thay đổi hoặc cung cấp tín hiệu mới. Chủ website có thể hỗ trợ quá trình này bằng cách sửa lỗi kỹ thuật, cải thiện nội dung, cập nhật canonical, xây liên kết nội bộ và duy trì sitemap chính xác. Với một số URL riêng lẻ, Search Console có thể cho phép yêu cầu lập chỉ mục; tuy nhiên, yêu cầu chỉ là đề nghị thu thập lại, không bảo đảm URL sẽ được index hoặc xếp hạng.

Chiến lược hiệu quả bắt đầu bằng việc xác định tập URL thực sự cần index, phân loại vấn đề theo nguyên nhân và giá trị, xử lý theo mức ưu tiên, rồi theo dõi bằng bằng chứng trước/sau. Cần phân biệt trạng thái crawl, trạng thái lập chỉ mục, canonical được chọn và hiệu suất tìm kiếm. Một URL có thể được crawl nhưng không được index; một URL có thể được index nhưng không nhận lượt hiển thị; và một URL không cần index vẫn có thể phục vụ tốt một nhiệm vụ người dùng.

Sau bài học, người học có thể:

- Phân biệt crawl, indexing, canonical selection và serving/ranking.
- Xác định tập URL mục tiêu cần được lập chỉ mục theo vai trò nội dung và kinh doanh.
- Đọc dữ liệu Page indexing, URL Inspection, Performance, sitemap, crawl và log.
- Phân biệt lỗi kỹ thuật, vấn đề chất lượng, trùng lặp và trạng thái loại trừ có chủ đích.
- Ưu tiên URL theo tác động, giá trị, mức khẩn cấp, độ chắc chắn và công sức xử lý.
- Chọn cách sửa phù hợp trước khi yêu cầu thu thập lại.
- Sử dụng URL Inspection và sitemap đúng mục đích, không lạm dụng yêu cầu lập chỉ mục.
- Thiết kế quy trình theo dõi quá trình tái xử lý theo nhóm URL.
- Đo thời gian phát hiện, crawl lại, thay đổi trạng thái index và hiệu suất sau xử lý.
- Ghi nhận kết quả, phát hiện lỗi tái diễn và cải tiến quy trình quản trị index.

## 1. Hiểu đúng quá trình tái xử lý URL

Trong hoạt động tìm kiếm, URL thường trải qua các bước khám phá, crawl, xử lý nội dung, lựa chọn canonical, lập chỉ mục và phục vụ kết quả. Các bước có liên quan nhưng không đồng nghĩa. Khi một trang được cập nhật, công cụ tìm kiếm cần phát hiện thay đổi và có thể thu thập lại trang trước khi đánh giá lại nội dung.

### Crawl không đồng nghĩa với indexing

| Trạng thái | Ý nghĩa | Điều cần kiểm tra |
|---|---|---|
| URL được phát hiện | Công cụ tìm kiếm biết URL có thể tồn tại. | Sitemap, liên kết nội bộ, backlink và nguồn khám phá. |
| URL được crawl | Crawler đã yêu cầu và tải URL. | HTTP response, nội dung trả về, rendering, robots và log. |
| URL được xử lý | Nội dung và tín hiệu trang được phân tích. | Nội dung chính, canonical, robots meta, dữ liệu có cấu trúc và chất lượng. |
| URL được chọn vào chỉ mục | URL hoặc một canonical đại diện được lưu để phục vụ tìm kiếm. | Trạng thái index, canonical Google chọn và quan hệ trùng lặp. |
| URL được hiển thị | Trang đủ điều kiện xuất hiện cho một truy vấn trong một bối cảnh. | Mức liên quan, chất lượng, cạnh tranh, nhu cầu và hệ thống xếp hạng. |

URL Inspection có thể cho biết trạng thái được báo cáo của URL trong chỉ mục và một số thông tin từ lần Google xử lý gần nhất. Live test kiểm tra khả năng truy cập hiện tại nhưng không có nghĩa URL đã được index. Vì vậy, không nên diễn giải “URL có thể lập chỉ mục trong live test” thành “URL đã được lập chỉ mục”.

### Tái xử lý không phải một lệnh duy nhất

Trong thực tế, tái xử lý thường xảy ra khi Google phát hiện URL hoặc tín hiệu thay đổi rồi quyết định crawl lại. Website có thể hỗ trợ bằng cách:

- Đảm bảo URL quan trọng có thể truy cập và trả nội dung đúng.
- Cập nhật liên kết nội bộ từ các trang liên quan.
- Duy trì sitemap có URL chuẩn và `lastmod` chính xác.
- Sửa canonical, robots, redirect và các lỗi máy chủ.
- Cải thiện nội dung để trang có giá trị rõ ràng.
- Yêu cầu lập chỉ mục qua URL Inspection khi phù hợp với một số URL riêng lẻ.

Không có thao tác nào buộc công cụ tìm kiếm phải crawl hoặc index ngay lập tức. Quyết định và thời điểm xử lý thuộc về hệ thống tìm kiếm.

### Phân biệt dữ liệu trong chỉ mục và live test

URL Inspection thường hiển thị hai loại thông tin cần phân biệt:

- **Dữ liệu trong chỉ mục:** phản ánh trạng thái được ghi nhận trong lần crawl/xử lý trước đó. Dữ liệu có thể chưa phản ánh thay đổi vừa triển khai.
- **Kiểm tra trực tiếp (live test):** kiểm tra URL hiện tại có thể được truy cập và một số điều kiện kỹ thuật có đáp ứng hay không. Live test không chứng minh URL đã được index và không thay thế việc chờ xử lý lại.

Khi kiểm tra sau triển khai, lưu cả hai loại kết quả cùng thời điểm. Nếu live test đã tốt nhưng dữ liệu trong chỉ mục còn cũ, có thể cần chờ crawler thu thập và xử lý lại.

### Không phải URL nào cũng cần được index

Trang giỏ hàng, tài khoản, trang tìm kiếm nội bộ, URL tracking, bản sao tham số hoặc trang riêng tư có thể không cần xuất hiện trong kết quả tìm kiếm. Một số trang hỗ trợ có thể cần crawl hoặc truy cập cho khách hàng nhưng không cần index công khai.

Trước khi tạo danh sách ưu tiên, hãy xác định URL nào thực sự thuộc tập mục tiêu index. Nếu không, nhóm có thể dành thời gian “sửa” những trạng thái loại trừ đang hoạt động đúng như thiết kế.

## 2. Xác định tập URL mục tiêu cần lập chỉ mục

Ưu tiên xử lý chỉ có ý nghĩa khi mẫu số rõ ràng. Tập URL mục tiêu (indexation target set) là danh sách URL mà website có lý do cụ thể để muốn công cụ tìm kiếm xem xét lập chỉ mục.

### Phân loại theo vai trò trang

| Loại trang | Mục tiêu index thường gặp | Điều kiện cần xác minh |
|---|---|---|
| Trang chủ | Thường cần index | URL chuẩn, nội dung nhận diện rõ và truy cập ổn định. |
| Danh mục/landing page chính | Thường cần index | Có nhu cầu riêng, nội dung hữu ích và cấu trúc rõ. |
| Trang sản phẩm đang kinh doanh | Thường cần index nếu có giá trị riêng | Sản phẩm còn phù hợp, nội dung và thông tin chính xác, URL chuẩn. |
| Bài viết/hướng dẫn | Thường cần index nếu đáp ứng nhu cầu | Nội dung hữu ích, không trùng lặp và có nguồn/độ tin cậy phù hợp. |
| Trang lọc được chọn | Có thể cần index | Có nhu cầu tìm kiếm rõ, URL ổn định và nội dung khác biệt đủ ý nghĩa. |
| Trang phân trang | Tùy cấu trúc và mục tiêu | URL truy cập được, danh sách có nội dung riêng và hỗ trợ khám phá. |
| Trang tìm kiếm nội bộ | Thường không cần index đại trà | Hữu ích cho người dùng tại website nhưng dễ tạo URL vô hạn. |
| Giỏ hàng/tài khoản/checkout | Không cần index công khai | Phục vụ phiên hoặc dữ liệu riêng tư. |
| URL tracking/session | Không cần index như tài liệu riêng | Không tạo nội dung độc lập. |
| Trang hết hạn/đã xóa | Tùy có trang thay thế hay không | Cân nhắc cập nhật, hợp nhất, redirect hoặc trả 404/410. |

Đây là định hướng chung; từng website có thể có ngoại lệ. Điều quan trọng là có chính sách rõ và được áp dụng nhất quán.

### Tạo danh sách URL mục tiêu có thể quản lý

Với mỗi URL, nên lưu tối thiểu:

- URL gốc và URL chuẩn mong muốn.
- Loại trang/template và ngôn ngữ/thị trường.
- Trạng thái xuất bản và chủ sở hữu nội dung.
- Mục tiêu index: cần index, không cần index hoặc cần đánh giá.
- Canonical khai báo và canonical Google chọn nếu có dữ liệu.
- Trạng thái HTTP, robots, noindex và khả năng render.
- Ngày xuất bản/cập nhật có ý nghĩa.
- Hiệu suất tìm kiếm, chuyển đổi hoặc vai trò kinh doanh.
- Vấn đề hiện tại, quyết định xử lý và người phụ trách.

Giữ URL gốc để truy vết dữ liệu, đồng thời dùng URL chuẩn hóa để đối chiếu. Không gộp các URL khác nội dung chỉ vì chúng có cùng path gần giống hoặc cùng tham số.

### Chọn phạm vi ưu tiên theo đợt

Không nhất thiết phải xử lý toàn bộ website cùng lúc. Có thể chọn một nhóm có tác động cao như:

- Trang sản phẩm đang bán nhưng bị loại khỏi chỉ mục bất thường.
- Trang danh mục quan trọng có lỗi canonical.
- Nội dung mới có giá trị nhưng chưa được phát hiện.
- URL đã sửa lỗi máy chủ nhưng trạng thái index chưa cập nhật.
- Nhóm trang cùng template bị ảnh hưởng bởi một lần triển khai.

Nhóm theo template giúp sửa nguyên nhân ở cấp hệ thống, thay vì chỉ xử lý từng URL riêng lẻ.

## 3. Thu thập bằng chứng trước khi xếp hạng ưu tiên

Không nên xếp hạng chỉ dựa trên nhãn trạng thái trong một báo cáo. Cần kết hợp dữ liệu từ Search Console, crawl, sitemap, log và hệ thống nội dung để xác định vấn đề thực sự.

### Page indexing trong Search Console

Báo cáo Page indexing giúp xem các nhóm URL được Google lập chỉ mục hoặc không được lập chỉ mục theo trạng thái báo cáo. Một số nhóm thường gặp gồm:

- Đã lập chỉ mục.
- Được phát hiện nhưng hiện chưa được lập chỉ mục.
- Đã crawl nhưng hiện chưa được lập chỉ mục.
- Bị loại bởi `noindex`.
- Bị chặn bởi robots.txt.
- Trang có chuyển hướng.
- Bản sao, Google chọn canonical khác.
- Lỗi máy chủ hoặc lỗi truy cập.
- Soft 404.

Tên trạng thái và cách phân nhóm trong giao diện có thể thay đổi. Cần mở ví dụ URL, kiểm tra nguyên nhân cụ thể và xác nhận URL có thực sự nên index hay không.

Một trạng thái “không được lập chỉ mục” không tự động là lỗi. Ví dụ, trang có `noindex` theo chính sách có thể được loại đúng; URL canonical khác có thể là bản sao hợp lệ.

### URL Inspection

URL Inspection hỗ trợ kiểm tra một URL cụ thể. Cần ghi lại:

- URL có được Google biết đến hoặc đã được crawl chưa.
- Trạng thái trong chỉ mục.
- Lần crawl gần nhất nếu dữ liệu có sẵn.
- Canonical do website khai báo.
- Canonical Google chọn.
- Robots và khả năng truy cập.
- Kết quả live test sau khi sửa.

Live test không thay thế dữ liệu trong chỉ mục. Nếu URL hiện tại truy cập tốt nhưng báo cáo index còn cũ, ghi rõ rằng cần chờ lần crawl/xử lý mới.

### Performance

Performance cho biết URL đã nhận lượt hiển thị, nhấp, truy vấn, CTR và vị trí trung bình như thế nào trong khoảng thời gian được chọn. Dữ liệu này giúp đánh giá giá trị tìm kiếm và mức độ ưu tiên.

Một trang có nhiều impressions trước khi bị rớt khỏi chỉ mục có thể cần ưu tiên cao hơn một URL mới không có nhu cầu rõ. Tuy nhiên, Performance có độ trễ và giới hạn dữ liệu; không thấy URL trong báo cáo không chứng minh trang không có giá trị.

### Sitemap

Kiểm tra URL có nằm trong sitemap đúng nhóm không, sitemap có được đọc gần đây không và URL trong sitemap có đáp ứng điều kiện không. Sitemap cần chứa URL chuẩn, có thể truy cập và được chọn để index. Không đưa URL redirect, noindex hoặc bản sao canonical khác vào tập sitemap indexable.

### Crawl nội bộ

Chạy crawl để kiểm tra:

- URL có được khám phá qua liên kết nội bộ không.
- Inlink và crawl depth.
- HTTP status và redirect chain.
- Canonical, meta robots và X-Robots-Tag.
- Title, heading, nội dung chính và bản sao.
- Liên kết đến trang có lỗi hoặc trang không còn phù hợp.

Nếu website dùng JavaScript, cần xác minh crawler nội bộ có render đúng hoặc so sánh HTML ban đầu với DOM đã render. Không kết luận trang không có nội dung chỉ từ một lần crawl không bật rendering khi website phụ thuộc JavaScript.

### Log máy chủ

Log giúp xác nhận Googlebot đã yêu cầu URL chưa và máy chủ đã trả phản hồi gì. Phân tích theo URL, thời điểm, user-agent đã xác minh, mã HTTP và thời gian phản hồi.

Không tin user-agent đơn lẻ vì bot có thể giả mạo. Khi cần xác minh crawler của Google, thực hiện theo quy trình xác thực chính thức. Log không cho biết trực tiếp Google đã quyết định index URL hay chưa; nó chỉ chứng minh yêu cầu và phản hồi ở tầng máy chủ.

### Hệ thống CMS và dữ liệu kinh doanh

CMS giúp xác định URL đã xuất bản, hết hạn, riêng tư, bị thay thế hay có người chịu trách nhiệm cập nhật. Dữ liệu sản phẩm, tồn kho, chuyển đổi và hỗ trợ khách hàng giúp tránh ưu tiên những URL không còn giá trị.

## 4. Chẩn đoán nguyên nhân trước khi yêu cầu tái xử lý

Mỗi nhóm trạng thái có nguyên nhân và cách sửa khác nhau. Trước khi gửi yêu cầu thu thập lại, hãy xác định vấn đề nằm ở khả năng truy cập, chỉ thị index, canonical, nội dung hay kiến trúc URL.

### Lỗi truy cập và máy chủ

Các dấu hiệu:

- URL trả 5xx, timeout hoặc 429 không chủ đích.
- Trang trả 200 nhưng nội dung lỗi hoặc rỗng (soft 404).
- CDN/WAF chặn crawler hợp lệ.
- Nội dung phụ thuộc session hoặc cookie không có sẵn.
- Máy chủ trả HTML khác nhau theo user-agent hoặc thời điểm.

Hướng xử lý: sửa máy chủ, API, database, cache, WAF và nội dung trả về. Sau đó kiểm tra lại URL trực tiếp, live test và log.

### Chỉ thị robots và noindex

Kiểm tra:

- Robots.txt có chặn URL hoặc tài nguyên cần thiết không.
- Meta robots có `noindex` không.
- HTTP header `X-Robots-Tag` có chỉ thị loại khỏi chỉ mục không.
- Trang có bị chặn khiến crawler không đọc được chỉ thị cần thiết không.

Nếu URL cần index nhưng đang bị `noindex`, sửa tại template/CMS và xác nhận HTML hoặc header cuối cùng đã thay đổi. Nếu trang không cần index, giữ chính sách đó và loại URL khỏi sitemap indexable. Robots.txt không thay thế `noindex`; crawler cần truy cập được trang để đọc chỉ thị.

### Canonical và URL trùng lặp

Một URL có thể không được index riêng vì Google chọn URL khác làm canonical. Kiểm tra:

- Canonical khai báo có đúng URL mong muốn không.
- Canonical Google chọn có khác không.
- Nội dung hai URL có thực sự tương đương không.
- Redirect, sitemap và liên kết nội bộ có cùng hướng đến URL chuẩn không.
- Có tham số, chữ hoa/thường, host hoặc giao thức tạo biến thể không.

Nếu URL là bản sao đúng chủ đích, không cần ép index cả hai. Nếu Google chọn sai canonical vì tín hiệu xung đột, đồng bộ canonical, redirect, sitemap và inlink. Nếu hai trang phục vụ ý định khác nhau, cải thiện nội dung và cấu trúc để làm rõ khác biệt thay vì canonical hóa tùy tiện.

### Nội dung mỏng, trùng lặp hoặc ít giá trị

Các trang có thể được crawl nhưng chưa được index nếu nội dung không mang lại giá trị riêng, quá giống trang khác, thiếu thông tin cần thiết hoặc không đáp ứng nhu cầu tìm kiếm.

Hướng xử lý:

- Bổ sung thông tin thực sự hữu ích, dữ liệu riêng hoặc hướng dẫn cụ thể.
- Hợp nhất các trang trùng lặp khi chúng cùng giải quyết một nhu cầu.
- Cập nhật dữ liệu đã lỗi thời.
- Loại bỏ đoạn nội dung tự động lặp và phần không phục vụ người đọc.
- Làm rõ chủ đề, đối tượng và phạm vi trang.
- Bảo đảm nội dung chính có thể được truy cập và hiển thị ổn định.

Không thêm chữ chỉ để tăng độ dài. Mục tiêu là làm trang có lý do tồn tại độc lập.

### Trang mới chưa được phát hiện

Nếu URL mới chưa được Google biết đến, kiểm tra:

- Trang có liên kết từ hub/danh mục hoặc trang liên quan không.
- URL có nằm trong sitemap phù hợp không.
- Sitemap có được đọc và URL có đúng chuẩn không.
- Trang có bị robots hoặc xác thực chặn không.
- URL có nằm quá sâu trong cấu trúc hoặc chỉ có thể đến qua thao tác JavaScript không.

Thêm liên kết nội bộ có ngữ cảnh và cập nhật sitemap chính xác thường là bước nền tảng. Yêu cầu lập chỉ mục có thể dùng cho một số URL quan trọng sau khi đã sửa và xác minh.

### Trang đã được crawl nhưng chưa index

Nếu Google đã crawl mà chưa index, đừng chỉ yêu cầu crawl lại ngay. Kiểm tra nội dung, mức độ khác biệt, canonical, trạng thái mềm 404, chất lượng template và tín hiệu liên kết. Nếu không có thay đổi thực chất, gửi yêu cầu nhiều lần thường không giải quyết được nguyên nhân.

## 5. Xây dựng mô hình ưu tiên xử lý URL

Ưu tiên nên phản ánh tác động thực tế và khả năng giải quyết, không chỉ số lượng URL trong một nhóm trạng thái. Một lỗi template ảnh hưởng 20.000 trang có thể cần xử lý trước 20.000 URL riêng lẻ; một trang có chuyển đổi cao có thể cần được xử lý trước trang ít giá trị dù cùng trạng thái.

### Năm yếu tố cần đánh giá

| Yếu tố | Câu hỏi | Bằng chứng |
|---|---|---|
| Giá trị tìm kiếm/kinh doanh | Trang có nhu cầu, traffic, chuyển đổi hoặc vai trò hỗ trợ rõ không? | GSC Performance, analytics, dữ liệu bán hàng/hỗ trợ. |
| Mức độ ảnh hưởng | Bao nhiêu URL hoặc template bị ảnh hưởng? Trang có đang mất khả năng index không? | Page indexing, crawl, log và phân tích template. |
| Mức khẩn cấp | Vấn đề có gây mất doanh thu, thông tin sai hoặc ảnh hưởng chiến dịch hiện tại không? | Trạng thái kinh doanh, thời điểm, sự cố đang diễn ra. |
| Độ chắc chắn của nguyên nhân | Đã có bằng chứng xác nhận nguyên nhân và cách sửa chưa? | URL Inspection, HTML, response, canonical, log. |
| Công sức và rủi ro | Cần thay đổi ở cấp URL hay template; có nguy cơ ảnh hưởng URL khác không? | Ước lượng kỹ thuật, QA, phụ thuộc và rollback. |

### Phân cấp ưu tiên

| Mức | Tiêu chí điển hình | Cách xử lý |
|---|---|---|
| P0 – Khẩn cấp | Lỗi máy chủ diện rộng, robots chặn nhầm toàn bộ nhóm quan trọng, canonical/noindex sai trên template cốt lõi. | Điều tra và khắc phục ngay; xác minh phạm vi ảnh hưởng trước/sau. |
| P1 – Cao | Trang doanh thu hoặc landing page quan trọng bị loại khỏi index; URL mới quan trọng chưa được phát hiện; lỗi ảnh hưởng nhóm lớn. | Đưa vào đợt xử lý gần nhất, có người phụ trách và mốc xác minh. |
| P2 – Trung bình | Trang có giá trị nhưng ít traffic, nhóm URL có lỗi cục bộ hoặc nội dung cần cập nhật. | Lập kế hoạch theo nhóm, xử lý sau P0/P1. |
| P3 – Thấp/không cần xử lý | Trạng thái loại trừ đúng chủ đích, URL không có giá trị index, trang thay thế đã tồn tại. | Ghi nhận, giữ chính sách hoặc đóng ticket với lý do. |

P0/P1 không chỉ dựa vào traffic. Lỗi bảo mật, nội dung sai hoặc trang pháp lý có thể cần xử lý khẩn cấp dù không nhận lượt tìm kiếm.

### Ma trận tác động và công sức

| | Công sức thấp | Công sức cao |
|---|---|---|
| Tác động cao | Ưu tiên sửa sớm sau khi xác minh. | Tách thành kế hoạch, xử lý nguyên nhân gốc và phụ thuộc. |
| Tác động thấp | Gom vào đợt bảo trì hoặc backlog. | Cân nhắc không đầu tư, hợp nhất hoặc loại URL khỏi tập mục tiêu. |

### Chấm điểm nội bộ nếu cần

Với danh sách lớn, nhóm có thể dùng thang điểm nội bộ để sắp xếp. Ví dụ:

```text
Priority score =
  (2 × Search/Business value
   + 2 × Index impact
   + Urgency
   + Confidence)
  / Effort
```

Mỗi thành phần có thể chấm từ 1 đến 5. Đây là công cụ quản trị backlog do nhóm tự định nghĩa, không phải công thức của Google và không dự đoán thứ hạng. Cần ghi rõ lý do chấm điểm, tránh tạo cảm giác điểm số có độ chính xác tuyệt đối.

### Ưu tiên sửa nguyên nhân gốc theo template

Nếu 15.000 URL sản phẩm cùng bị canonical sang trang danh mục do lỗi template, sửa template có thể giải quyết vấn đề cho cả nhóm. Trước khi phát hành, kiểm tra một tập URL đại diện gồm sản phẩm mới, cũ, biến thể và các trường hợp ngoại lệ.

Sau khi sửa template, theo dõi một số URL đại diện và crawl lại toàn nhóm. Không đánh dấu toàn bộ 15.000 URL hoàn tất chỉ vì code đã deploy; cần xác nhận HTML cuối cùng và dữ liệu sau khi crawler xử lý lại.

## 6. Chọn hành động phù hợp theo loại vấn đề

Yêu cầu tái xử lý chỉ nên đến sau khi trang đã sẵn sàng. Hành động phụ thuộc vào nguyên nhân.

| Vấn đề | Hành động chính | Bằng chứng cần có trước khi theo dõi |
|---|---|---|
| 5xx/timeout | Sửa hạ tầng, database, CDN hoặc ứng dụng. | URL trả 200 ổn định, log không còn lỗi lặp. |
| Robots chặn nhầm | Sửa robots.txt hoặc phạm vi rule. | Crawler có thể truy cập URL và tài nguyên cần thiết. |
| Noindex sai | Sửa meta/header trong CMS/template. | HTML/header thực tế không còn chỉ thị sai. |
| Canonical sai | Đồng bộ canonical, redirect, sitemap và inlink. | Canonical khai báo đúng và tín hiệu URL nhất quán. |
| URL redirect | Cập nhật internal links và sitemap về đích cuối. | Đích trả 200, không có chuỗi redirect. |
| Soft 404 | Cung cấp nội dung thực hoặc trả mã 404/410 đúng. | Nội dung và mã HTTP phản ánh đúng tài nguyên. |
| Nội dung mỏng/trùng | Bổ sung giá trị, hợp nhất hoặc loại URL. | Nội dung đã cập nhật và có mục đích riêng rõ. |
| URL mới chưa phát hiện | Thêm liên kết nội bộ và sitemap phù hợp. | URL có thể truy cập, liên kết hoạt động và sitemap hợp lệ. |
| JavaScript không render | Sửa rendering/HTML và liên kết. | Nội dung, canonical và liên kết có trong HTML/DOM mà crawler nhận được. |
| Trang hết giá trị | Hợp nhất, redirect tương đương hoặc 404/410. | Sitemap và inlink đã được cập nhật. |

### Sửa tại nguồn tạo ra vấn đề

Nếu CMS hoặc plugin tự sinh `noindex` sai, sửa từng trang bằng tay sẽ không bền vững. Xác định nguồn tạo metadata và sửa ở template, cấu hình hoặc quy tắc xuất bản. Tương tự, nếu sitemap tự đưa URL redirect vào, sửa pipeline tạo sitemap thay vì chỉ xóa một bản ghi thủ công.

### Kiểm tra URL đại diện trước khi sửa hàng loạt

Chọn mẫu bao gồm:

- URL hoạt động bình thường.
- URL có biến thể hoặc tham số.
- URL mới và URL đã cập nhật.
- URL có nhiều canonical hoặc redirect.
- URL thuộc nhiều ngôn ngữ/host.
- URL có trạng thái sản phẩm hoặc nội dung khác nhau.

Kiểm tra cả HTML, HTTP response, robots, canonical, sitemap và liên kết. Chỉ mở rộng sau khi hiểu rõ ảnh hưởng của thay đổi.

## 7. Sử dụng URL Inspection và yêu cầu lập chỉ mục

URL Inspection là công cụ kiểm tra và hỗ trợ yêu cầu Google xem xét thu thập lại một số URL. Cần dùng sau khi sửa và xác minh, đặc biệt với URL quan trọng cần được xử lý lại.

### Khi nào nên yêu cầu lập chỉ mục?

Có thể cân nhắc khi:

- Trang mới quan trọng đã xuất bản và có thể truy cập.
- Trang quan trọng vừa sửa lỗi kỹ thuật hoặc cập nhật nội dung đáng kể.
- URL chuẩn đã thay đổi và các tín hiệu liên quan đã đồng bộ.
- Trang đã được khôi phục sau sự cố và live test xác nhận có thể truy cập.

Không cần yêu cầu cho mọi URL trong website. Với tập URL lớn, hãy dùng sitemap chính xác, liên kết nội bộ và cấu trúc URL để hỗ trợ khám phá theo quy mô.

### Trình tự kiểm tra trước khi yêu cầu

1. Mở URL chuẩn trong trình duyệt và xác nhận nội dung đúng.
2. Kiểm tra mã HTTP và đích cuối của redirect.
3. Kiểm tra robots.txt, meta robots và `X-Robots-Tag`.
4. Kiểm tra canonical khai báo và URL chuẩn mong muốn.
5. Kiểm tra nội dung chính có thể truy cập/render.
6. Kiểm tra liên kết nội bộ và sitemap nếu trang cần index.
7. Dùng live test trong URL Inspection khi phù hợp.
8. Chỉ yêu cầu lập chỉ mục sau khi lỗi đã được sửa và trang sẵn sàng.

### Giới hạn và kỳ vọng

Yêu cầu lập chỉ mục không bảo đảm:

- Google sẽ crawl ngay.
- URL sẽ được đưa vào chỉ mục.
- Google sẽ chọn canonical do website khai báo.
- URL sẽ giữ thứ hạng hoặc có lượt hiển thị.
- Nội dung được cập nhật trong SERP ngay lập tức.

Search Console có giới hạn sử dụng và có thể không cho phép yêu cầu liên tục cho cùng URL hoặc số lượng lớn URL. Giao diện sẽ thông báo khi đạt giới hạn; không cố lách giới hạn bằng nhiều tài khoản hoặc cách gửi lặp.

### Không dùng Indexing API cho mọi trang web

Google Indexing API chỉ dành cho các loại nội dung được hỗ trợ theo tài liệu chính thức, chẳng hạn trang có `JobPosting` và một số nội dung livestream đủ điều kiện. Không dùng API này để gửi bài viết, sản phẩm hoặc trang thông thường. Với các URL thông thường, dùng sitemap, liên kết nội bộ và URL Inspection theo phạm vi phù hợp.

### Không yêu cầu lập chỉ mục trước khi sửa nguyên nhân

Nếu URL đang bị `noindex`, trả 5xx, canonical sai hoặc nội dung chưa hoàn thiện, yêu cầu lập chỉ mục không giải quyết vấn đề. Trước tiên sửa trạng thái, xác minh live test và HTML, sau đó mới hỗ trợ crawler khám phá lại.

## 8. Theo dõi quá trình tái xử lý theo từng giai đoạn

Theo dõi cần bắt đầu từ lúc phát hiện vấn đề và kết thúc khi có bằng chứng trạng thái đã thay đổi hoặc quyết định giữ nguyên được xác nhận. Không nên chỉ ghi “đã gửi request” rồi đóng ticket.

### Giai đoạn 1: Trước khi sửa

Lưu trạng thái ban đầu:

- URL và canonical mong muốn.
- Trạng thái Page indexing.
- Canonical Google chọn nếu có.
- Ngày crawl gần nhất được báo cáo.
- HTTP status, robots và noindex.
- Kết quả live test.
- Sitemap và inlink.
- Performance trước xử lý.
- Ảnh chụp hoặc bản xuất dữ liệu liên quan.

### Giai đoạn 2: Sau khi sửa tại website

Kiểm tra thay đổi thực tế đã xuất hiện:

- HTML được render đã đúng chưa?
- Header và robots meta đã đúng chưa?
- Canonical có khớp không?
- URL có trả 200 ổn định không?
- Sitemap đã cập nhật chưa?
- Liên kết nội bộ có trỏ đến URL chuẩn không?
- Máy chủ có phục vụ crawler bình thường không?

Đây là bước xác minh triển khai, chưa phải bằng chứng Google đã xử lý lại.

### Giai đoạn 3: Crawler phát hiện và truy cập lại

Theo dõi log đã xác minh hoặc dữ liệu có sẵn trong Search Console để biết URL có được yêu cầu lại không. Ghi thời gian, user-agent, status và response time. Nếu URL chưa được truy cập lại, kiểm tra tín hiệu khám phá, liên kết và sitemap; đồng thời chờ chu kỳ crawl phù hợp.

Không giả định mọi lần Googlebot truy cập đều là lần crawl có ý nghĩa cho index. Một số request có thể chỉ tải tài nguyên phụ hoặc kiểm tra lại URL.

### Giai đoạn 4: Google xử lý và cập nhật trạng thái

Kiểm tra lại URL Inspection và Page indexing. Xác định:

- Trạng thái index đã thay đổi chưa.
- Google đã chọn canonical nào.
- Lần crawl được báo cáo có mới hơn mốc sửa không.
- Lý do loại khỏi index có còn không.
- URL có đang nằm trong nhóm trạng thái khác không.

Nếu dữ liệu chưa đổi nhưng live test tốt và log xác nhận crawler đã truy cập, có thể cần chờ quá trình xử lý tiếp theo. Nếu lỗi vẫn tồn tại, quay lại bước chẩn đoán thay vì gửi yêu cầu lặp.

### Giai đoạn 5: Đánh giá hiệu suất sau xử lý

Sau khi URL được index, theo dõi Performance theo truy vấn, thiết bị, quốc gia và khoảng thời gian. Không coi trạng thái “đã lập chỉ mục” là kết quả cuối cùng của SEO. Trang cần được đánh giá cả về mức liên quan, CTR, traffic và mục tiêu kinh doanh.

## 9. Xây bảng theo dõi URL tái xử lý

Với nhiều URL, cần một bảng công việc thống nhất để tránh gửi request lặp và bỏ sót bước xác minh.

### Các trường nên có

| Trường | Ý nghĩa |
|---|---|
| `url` | URL gốc đang được xử lý. |
| `target_canonical` | URL chuẩn website muốn công cụ chọn. |
| `template` | Loại trang hoặc template. |
| `priority` | P0, P1, P2 hoặc P3. |
| `business_value` | Giá trị tìm kiếm/kinh doanh và lý do. |
| `index_status_before` | Trạng thái trước khi sửa. |
| `google_canonical_before` | Canonical Google chọn trước xử lý. |
| `root_cause` | Nguyên nhân đã xác minh. |
| `fix` | Thay đổi đã thực hiện. |
| `deployed_at` | Thời điểm phát hành thay đổi. |
| `live_test_result` | Kết quả kiểm tra trực tiếp sau sửa. |
| `request_submitted_at` | Thời điểm gửi yêu cầu nếu có. |
| `last_googlebot_visit` | Lần truy cập crawler đã xác minh gần nhất. |
| `index_status_after` | Trạng thái sau khi Google xử lý lại. |
| `google_canonical_after` | Canonical được chọn sau xử lý. |
| `performance_after` | Impressions, clicks, CTR, query hoặc conversion theo kỳ. |
| `owner` | Người chịu trách nhiệm. |
| `next_review_at` | Mốc kiểm tra tiếp theo. |
| `decision` | Hoàn tất, chờ crawl, cần sửa tiếp, giữ ngoài index hoặc đóng. |

### Quy tắc trạng thái công việc

Có thể dùng các trạng thái nội bộ:

- `NEW`: URL vừa được phát hiện.
- `TRIAGED`: đã phân loại và có mức ưu tiên.
- `FIX_IN_PROGRESS`: đang sửa nguyên nhân.
- `FIX_VERIFIED`: thay đổi đã được kiểm tra trên website.
- `WAITING_FOR_RECRAWL`: website đã sẵn sàng, đang chờ crawler.
- `CRAWLED_WAITING_FOR_PROCESSING`: có bằng chứng crawler đã truy cập, chờ dữ liệu index cập nhật.
- `INDEXED_OR_CANONICAL_CONFIRMED`: trạng thái sau xử lý phù hợp với mục tiêu.
- `FOLLOW_UP_REQUIRED`: nguyên nhân còn tồn tại hoặc trạng thái mới không phù hợp.
- `CLOSED_INTENTIONAL_EXCLUSION`: URL không thuộc tập mục tiêu index và được loại trừ có chủ đích.

Đây là nhãn workflow nội bộ, không phải trạng thái chính thức của Google Search Console.

### Tránh đóng ticket quá sớm

Không đóng khi mới deploy code hoặc mới gửi yêu cầu lập chỉ mục. Chỉ đóng khi:

- Website đã phục vụ thay đổi đúng.
- Có bằng chứng crawl/xử lý mới nếu mục tiêu là cập nhật index.
- Trạng thái index/canonical phù hợp với mục tiêu; hoặc
- Đã xác nhận URL không cần index và chính sách loại trừ là chủ đích.

Nếu chưa có dữ liệu mới, để trạng thái chờ và đặt mốc kiểm tra tiếp theo. Không tự gán “thành công” chỉ vì live test đã pass.

## 10. Chỉ số đo lường quá trình tái xử lý

Không có một chỉ số duy nhất phản ánh đầy đủ quá trình. Nên đo theo từng giai đoạn và theo tập URL mục tiêu.

### Chỉ số kỹ thuật

- Tỷ lệ URL mục tiêu trả 200 ổn định.
- Tỷ lệ URL có canonical phù hợp.
- Tỷ lệ URL không bị robots/noindex chặn nhầm.
- Tỷ lệ URL mục tiêu có inlink và có trong sitemap phù hợp.
- Số URL lỗi 5xx, 429, timeout, redirect chain và soft 404.

### Chỉ số tái xử lý

- Số URL được sửa và xác minh trên website.
- Số URL có bằng chứng Googlebot truy cập lại.
- Thời gian từ khi deploy đến lần crawl lại được xác minh.
- Số URL có trạng thái index/canonical được cập nhật.
- Tỷ lệ URL mục tiêu chuyển sang trạng thái phù hợp sau xử lý.
- Số URL cần sửa lại vì nguyên nhân chưa được giải quyết.

### Chỉ số hiệu suất

- Impressions, clicks, CTR và vị trí trung bình trong GSC.
- Truy vấn mới hoặc truy vấn quay lại sau xử lý.
- Organic sessions và chuyển đổi theo mục tiêu.
- Hiệu suất theo thiết bị, quốc gia, ngôn ngữ và template.

### Công thức nội bộ tham khảo

```text
Tỷ lệ URL mục tiêu được xử lý phù hợp =
  Số URL có trạng thái index/canonical đúng mục tiêu
  / Tổng URL mục tiêu đã đủ thời gian theo dõi
  × 100%

Tỷ lệ tái crawl được xác minh =
  Số URL có log crawler hợp lệ sau khi sửa
  / Số URL đã xác minh triển khai
  × 100%

Thời gian tái crawl =
  Thời điểm crawler truy cập lại hợp lệ
  - Thời điểm thay đổi được phát hành
```

Đây là KPI nội bộ. Cần xác định thế nào là URL đủ thời gian theo dõi, cách xác thực crawler và trường hợp URL không cần index. Không tính URL cố ý loại trừ vào mẫu số của tỷ lệ URL mục tiêu.

### Phân tích theo nhóm thay vì chỉ xem tổng

Tách dữ liệu theo template, loại vấn đề, mức ưu tiên, host và ngôn ngữ. Nếu tổng số URL được index tăng nhưng nhóm sản phẩm quan trọng giảm, số tổng có thể che giấu vấn đề. Theo dõi cohort trước/sau giúp đánh giá tác động rõ hơn.

## 11. Ví dụ thực hành: ưu tiên và theo dõi tái xử lý

### Bối cảnh giả định

Một website thương mại điện tử có bốn nhóm URL được phát hiện trong báo cáo lập chỉ mục và kiểm tra nội bộ:

| Nhóm | Quy mô | Trạng thái ban đầu | Giá trị/ảnh hưởng |
|---|---:|---|---|
| A. Trang sản phẩm đang kinh doanh | 1.200 URL | Canonical khai báo trỏ nhầm sang trang danh mục do lỗi template. | Cao; ảnh hưởng trực tiếp đến trang sản phẩm. |
| B. Bài hướng dẫn mới | 35 URL | Được phát hiện nhưng chưa được crawl; có trong sitemap nhưng thiếu liên kết nội bộ. | Trung bình đến cao; nội dung mới, có nhu cầu tìm kiếm. |
| C. Trang tìm kiếm nội bộ | 18.000 URL | Được crawl nhưng không index do chính sách/đặc điểm nội dung. | Thấp; trạng thái loại trừ có thể đúng chủ đích. |
| D. Trang chính sách giao hàng | 1 URL | Bị loại khỏi index sau khi máy chủ trả 5xx trong đợt triển khai. | Cao về hỗ trợ và thông tin khách hàng. |

Đây là dữ liệu giả định cho bài học. Nhóm đã xác minh rằng A và D cần index; B cần index sau khi hoàn thiện điều kiện khám phá; C không thuộc tập URL mục tiêu index.

### Phân loại và ưu tiên

| Nhóm | Ưu tiên | Lý do |
|---|---|---|
| A | P0/P1 | Lỗi template ảnh hưởng 1.200 URL có giá trị cao; cần sửa nguyên nhân gốc. |
| D | P1 | Trang chính sách quan trọng, lỗi máy chủ đã được xác định và cần khôi phục. |
| B | P1/P2 | Nội dung mới có giá trị nhưng cần kiểm tra chất lượng, liên kết và sitemap. |
| C | P3 – đóng theo chủ đích | Không cần index; không nên gửi yêu cầu lập chỉ mục cho 18.000 URL. |

### Kế hoạch xử lý

**Nhóm A – sản phẩm:** sửa template canonical, kiểm tra một mẫu URL đại diện, crawl lại, xác nhận canonical self-referencing cho trang sản phẩm đủ điều kiện và cập nhật sitemap/inlink nếu có sai lệch. Sau đó theo dõi URL Inspection theo mẫu và trạng thái của toàn nhóm.

**Nhóm D – chính sách:** khôi phục máy chủ, xác nhận trang trả 200 ổn định, nội dung và canonical đúng. Dùng live test sau sửa; yêu cầu lập chỉ mục nếu phù hợp và theo dõi log crawler.

**Nhóm B – bài hướng dẫn:** kiểm tra nội dung đã hoàn thiện, URL trả 200, không noindex, canonical đúng. Thêm liên kết từ hub chủ đề và cập nhật sitemap. Có thể yêu cầu lập chỉ mục cho một số URL quan trọng, sau đó theo dõi crawl và index.

**Nhóm C – tìm kiếm nội bộ:** giữ chính sách không index theo thiết kế, kiểm soát nguồn URL phát sinh và không gửi yêu cầu lập chỉ mục. Đóng ticket với lý do loại trừ có chủ đích.

### Bảng theo dõi mẫu

| Nhóm | Thay đổi phát hành | Kiểm tra website | Theo dõi sau triển khai | Điều kiện đóng |
|---|---|---|---|---|
| A | Sửa canonical template | HTML/crawl xác nhận canonical đúng | Log crawler, URL Inspection mẫu, Page indexing | Google xử lý lại và canonical phù hợp; tiếp tục theo dõi phần còn lại. |
| B | Thêm inlink, hoàn thiện sitemap | URL 200, nội dung và robots đúng | Log, URL Inspection, Performance | Được phát hiện/crawl và trạng thái index phù hợp hoặc có lý do mới để điều tra. |
| C | Giữ chính sách không index | Xác nhận trạng thái loại trừ đúng | Kiểm tra nguồn URL phát sinh | Đóng theo chủ đích, không tính vào mục tiêu index. |
| D | Sửa lỗi máy chủ | Live test và response ổn định | Log crawler, URL Inspection | Trạng thái index cập nhật hoặc có bằng chứng cần điều tra tiếp. |

### Đánh giá kết quả

Không thể kết luận nhóm A thành công ngay khi template đã sửa. Cần kiểm tra HTML mới, xác nhận Google đã crawl lại và quan sát canonical trong dữ liệu index. Nhóm B có thể cần thời gian để được phát hiện và xử lý; nếu chưa được crawl, kiểm tra lại liên kết và sitemap. Nhóm C không phải thất bại vì không index. Nhóm D cần được đánh giá cả độ ổn định máy chủ lẫn trạng thái sau khi Google xử lý.

## 12. Quy trình vận hành từ phát hiện đến đóng việc

### Bước 1: Xác định URL và mục tiêu index

Ghi URL, template, host, ngôn ngữ và lý do URL cần hoặc không cần index. Loại URL trùng theo canonical nhưng giữ dữ liệu nguồn để truy vết.

### Bước 2: Thu thập trạng thái ban đầu

Lấy dữ liệu Page indexing, URL Inspection, Performance, sitemap, crawl và log nếu có. Ghi thời gian và giới hạn của từng nguồn.

### Bước 3: Xác minh nguyên nhân

Kiểm tra HTTP, robots, noindex, canonical, nội dung, rendering, inlink và sitemap. Không dùng nhãn trạng thái tổng hợp làm kết luận duy nhất.

### Bước 4: Đánh giá tác động và ưu tiên

Xem giá trị tìm kiếm/kinh doanh, quy mô ảnh hưởng, mức khẩn cấp, độ chắc chắn và công sức. Phân cấp P0–P3 và giao người chịu trách nhiệm.

### Bước 5: Chọn cách xử lý

Sửa tại template/CMS/hạ tầng nếu vấn đề có tính hệ thống. Với trang không cần index, xác nhận chính sách loại trừ thay vì cố đưa vào chỉ mục.

### Bước 6: Kiểm tra trên website

Xác minh response, HTML, canonical, robots, sitemap và liên kết. Chạy crawl lại theo mẫu hoặc toàn nhóm tùy quy mô.

### Bước 7: Hỗ trợ khám phá và tái xử lý

Đảm bảo inlink và sitemap phù hợp. Dùng URL Inspection request indexing cho URL riêng lẻ quan trọng khi đủ điều kiện; không gửi hàng loạt lặp lại.

### Bước 8: Theo dõi crawler

Kiểm tra log đã xác minh hoặc dữ liệu crawl để biết crawler đã truy cập lại. Ghi thời gian và phản hồi; nếu chưa có request mới, kiểm tra lại đường khám phá và chờ theo chu kỳ phù hợp.

### Bước 9: Xác minh trạng thái index

Kiểm tra dữ liệu trong chỉ mục, canonical Google chọn và trạng thái Page indexing sau khi có lần xử lý mới. Phân biệt live test với dữ liệu đã index.

### Bước 10: Đánh giá hiệu suất và đóng việc

Theo dõi Performance và mục tiêu kinh doanh. Đóng khi trạng thái phù hợp hoặc khi loại trừ có chủ đích đã được xác nhận. Nếu chưa có dữ liệu mới, giữ trạng thái chờ và đặt lịch kiểm tra tiếp.

### Sơ đồ quy trình

```mermaid
flowchart TD
    A[Phát hiện URL có vấn đề] --> B{URL có cần index?}
    B -->|Không| C[Xác nhận loại trừ có chủ đích]
    C --> D[Đóng với lý do]
    B -->|Có| E[Thu thập GSC, crawl, sitemap và log]
    E --> F[Xác minh nguyên nhân]
    F --> G[Đánh giá giá trị, tác động, khẩn cấp và công sức]
    G --> H[Ưu tiên và giao người xử lý]
    H --> I[Sửa nguyên nhân gốc]
    I --> J[Kiểm tra HTTP, HTML, robots, canonical và inlink]
    J --> K{Website đã sẵn sàng?}
    K -->|Chưa| F
    K -->|Rồi| L[Hỗ trợ khám phá hoặc yêu cầu URL Inspection phù hợp]
    L --> M[Theo dõi crawler và lần xử lý mới]
    M --> N[Kiểm tra trạng thái index/canonical]
    N --> O{Đã phù hợp mục tiêu?}
    O -->|Chưa| F
    O -->|Rồi| P[Đánh giá Performance và đóng việc]
```

## 13. Những sai lầm thường gặp

- **Coi mọi URL không index là lỗi:** một số trang được loại trừ có chủ đích. Xác định tập URL mục tiêu trước.
- **Đánh giá thành công chỉ từ live test:** live test chỉ phản ánh khả năng truy cập hiện tại. Kiểm tra dữ liệu trong chỉ mục sau khi xử lý.
- **Gửi yêu cầu lập chỉ mục trước khi sửa:** nguyên nhân vẫn còn và URL có thể tiếp tục bị loại. Sửa, xác minh rồi mới yêu cầu.
- **Gửi request lặp lại cho mọi URL:** tiêu tốn công sức và không bảo đảm kết quả. Dùng sitemap và internal links cho quy mô lớn.
- **Dùng Indexing API cho mọi loại trang:** API chỉ hỗ trợ loại nội dung nhất định. Dùng đúng phạm vi tài liệu chính thức.
- **Chỉ ưu tiên theo traffic:** bỏ qua trang quan trọng với kinh doanh, hỗ trợ hoặc pháp lý. Đánh giá nhiều chiều.
- **Không phân biệt canonical với indexability:** URL bản sao có thể không được index riêng một cách đúng đắn. Kiểm tra quan hệ nội dung và canonical.
- **Chặn robots khi muốn Google đọc noindex:** crawler không thể tải trang để đọc chỉ thị. Cho phép crawl khi cần đọc noindex.
- **Sửa từng URL dù lỗi nằm ở template:** vấn đề sẽ tái diễn. Tìm nguồn sinh canonical, robots hoặc sitemap.
- **Đưa URL lỗi/noindex vào sitemap:** tạo tín hiệu không nhất quán. Duy trì sitemap chỉ gồm URL mục tiêu phù hợp.
- **Không lưu trạng thái trước xử lý:** khó chứng minh thay đổi có tác động gì. Lưu baseline và mốc triển khai.
- **Đóng ticket ngay sau deploy:** Google có thể chưa crawl lại hoặc cập nhật chỉ mục. Theo dõi qua các giai đoạn.
- **Coi crawl lại là đã index:** crawler có thể truy cập nhưng không chọn URL vào chỉ mục. Kiểm tra trạng thái index riêng.
- **Coi đã index là đã có thứ hạng:** index không bảo đảm hiển thị hoặc traffic. Theo dõi Performance và nhu cầu.
- **Đánh giá bằng số tổng:** nhóm URL quan trọng có thể giảm trong khi nhóm khác tăng. Phân tích theo template và cohort.
- **Không có lịch kiểm tra tiếp:** trạng thái có thể chưa cập nhật hoặc lỗi tái diễn. Đặt mốc review và người phụ trách.

## 14. Checklist ưu tiên và theo dõi tái xử lý

### Trước khi xử lý

- [ ] Đã xác định URL có thực sự cần index không.
- [ ] Đã ghi URL chuẩn, template, host và ngôn ngữ.
- [ ] Đã lưu trạng thái Page indexing và URL Inspection ban đầu.
- [ ] Đã kiểm tra Performance và vai trò kinh doanh.
- [ ] Đã kiểm tra HTTP, robots, noindex, canonical và rendering.
- [ ] Đã đối chiếu sitemap, internal links, crawl và log khi cần.
- [ ] Đã xác định nguyên nhân gốc hoặc ghi rõ phần còn chưa chắc chắn.
- [ ] Đã đánh giá tác động, mức khẩn cấp, độ chắc chắn và công sức.
- [ ] Đã gán mức ưu tiên, owner và mốc xử lý.

### Sau khi sửa

- [ ] Thay đổi được kiểm tra trên HTML/response thực tế.
- [ ] URL trả trạng thái HTTP phù hợp và ổn định.
- [ ] Canonical và robots đúng mục tiêu.
- [ ] Sitemap và internal links đã được đồng bộ.
- [ ] Không còn redirect chain hoặc URL lỗi trong sitemap.
- [ ] Live test được thực hiện khi phù hợp.
- [ ] Yêu cầu lập chỉ mục chỉ được gửi cho URL riêng lẻ quan trọng và đủ điều kiện.
- [ ] Đã ghi thời điểm deploy và request nếu có.

### Theo dõi và đóng việc

- [ ] Đã theo dõi log crawler hoặc dữ liệu crawl mới.
- [ ] Đã phân biệt crawler truy cập với trạng thái index.
- [ ] Đã kiểm tra lại canonical Google chọn.
- [ ] Đã kiểm tra trạng thái Page indexing sau lần xử lý mới.
- [ ] Đã theo dõi Performance sau khoảng thời gian phù hợp.
- [ ] Đã ghi kết quả, giới hạn dữ liệu và quyết định tiếp theo.
- [ ] URL không cần index được đóng theo chính sách có chủ đích.
- [ ] Ticket chưa đủ bằng chứng vẫn ở trạng thái chờ với lịch review.

## 15. Bài tập thực hành

### Bối cảnh

Một website bán thiết bị gia dụng vừa triển khai phiên bản CMS mới. Nhóm SEO phát hiện các tình huống sau:

| Mã | URL/nhóm | Bằng chứng hiện có | Mục tiêu của website |
|---|---|---|---|
| A | 850 trang sản phẩm đang kinh doanh | Page indexing cho biết nhiều URL được crawl nhưng chưa index; canonical trong HTML trỏ về danh mục. | Cần index từng sản phẩm có nội dung riêng. |
| B | 24 bài hướng dẫn mới | Có trong sitemap, chưa thấy crawl trong log; không có liên kết từ hub. | Cần index vì nội dung giải quyết nhu cầu tìm kiếm. |
| C | 9.000 URL tìm kiếm nội bộ | Được crawl, có `noindex`; URL phát sinh từ truy vấn người dùng. | Không cần index. |
| D | Trang chính sách đổi trả | Trả 503 trong hai ngày triển khai; hiện đã trả 200 nhưng trạng thái index chưa cập nhật. | Cần index để khách hàng tìm thấy chính sách. |
| E | 2.500 URL biến thể màu sắc | Google chọn canonical là URL sản phẩm chính; nội dung gần như giống nhau. | Chỉ URL sản phẩm chính cần index. |

Các dữ kiện là giả định cho bài tập. Người học cần dùng chúng để lập kế hoạch, đồng thời nêu rõ bằng chứng nào còn cần thu thập trước khi kết luận.

### Nhiệm vụ

1. Phân loại URL/nhóm nào thuộc tập mục tiêu index và nhóm nào được loại trừ có chủ đích.
2. Xếp hạng A–E theo P0, P1, P2 hoặc P3 và giải thích tiêu chí.
3. Xác định nguyên nhân gốc có khả năng xảy ra và dữ liệu cần kiểm tra thêm cho từng nhóm.
4. Đề xuất cách sửa template canonical của nhóm A và cách kiểm thử trước khi triển khai rộng.
5. Đề xuất cách thêm liên kết nội bộ và theo dõi crawl cho nhóm B.
6. Xác định cách quản lý nhóm C và E mà không gửi yêu cầu lập chỉ mục không cần thiết.
7. Lập trình tự kiểm tra sau khi khôi phục máy chủ cho nhóm D.
8. Thiết kế bảng theo dõi gồm trạng thái trước/sau, thời điểm sửa, lần crawler truy cập lại và kết quả index.
9. Đề xuất KPI theo nhóm và điều kiện đóng ticket.

### Sản phẩm cần nộp

- Bảng xác định tập URL mục tiêu index.
- Bảng ưu tiên P0–P3 kèm lý do.
- Danh sách nguyên nhân và bằng chứng cần xác minh.
- Kế hoạch sửa theo nhóm/template.
- Bảng theo dõi tái xử lý.
- KPI và checklist sau triển khai.

### Gợi ý tự đối chiếu

Một lời giải tốt cần ưu tiên lỗi canonical trên nhóm sản phẩm có giá trị, khôi phục trang chính sách sau sự cố máy chủ và tăng khả năng khám phá bài viết mới. Nhóm tìm kiếm nội bộ và biến thể màu sắc không nên bị coi là mục tiêu index nếu chính sách hiện tại là đúng. Sau khi sửa, phải xác minh HTML/response, theo dõi crawler truy cập lại, kiểm tra trạng thái trong chỉ mục và đánh giá Performance riêng.

## 16. Tự kiểm tra kiến thức

1. Tái xử lý URL khác yêu cầu lập chỉ mục như thế nào?
2. Vì sao live test thành công không có nghĩa URL đã được index?
3. Làm thế nào xác định tập URL mục tiêu cần index?
4. Những nguồn dữ liệu nào giúp xác minh nguyên nhân URL chưa được lập chỉ mục?
5. Vì sao URL Inspection, Page indexing và Performance cần được đọc riêng?
6. Khi nào nên sửa template thay vì xử lý từng URL?
7. Những yếu tố nào nên dùng để xếp hạng ưu tiên URL?
8. Vì sao không nên gửi yêu cầu lập chỉ mục trước khi sửa nguyên nhân?
9. Indexing API được phép dùng cho loại nội dung nào theo phạm vi hỗ trợ của Google?
10. Làm thế nào theo dõi crawler đã truy cập lại URL?
11. Những bằng chứng nào cần có trước khi đóng ticket tái xử lý?
12. Vì sao URL đã được index vẫn cần theo dõi Performance?

Người học đạt yêu cầu khi có thể xây tập URL mục tiêu, phân tích nguyên nhân, ưu tiên xử lý theo tác động và theo dõi được các giai đoạn từ triển khai đến khi trạng thái index phù hợp.

## 17. Nguyên tắc áp dụng vào lập chỉ mục

Hãy xác định URL nào thực sự cần index trước khi xem báo cáo không được lập chỉ mục là danh sách lỗi. Thu thập bằng chứng từ Page indexing, URL Inspection, Performance, sitemap, crawl, log và CMS. Phân biệt URL chưa được phát hiện, đã crawl nhưng chưa index, bản sao canonical, lỗi truy cập và trạng thái loại trừ có chủ đích.

Ưu tiên theo giá trị tìm kiếm/kinh doanh, mức ảnh hưởng, độ khẩn cấp, độ chắc chắn của nguyên nhân và công sức. Sửa ở nguồn tạo lỗi, đặc biệt với template, canonical, robots, sitemap và hệ thống sinh URL. Chỉ hỗ trợ tái xử lý khi trang đã sẵn sàng; dùng sitemap và liên kết nội bộ cho nhóm URL, còn URL Inspection phù hợp với một số URL riêng lẻ. Không dùng Indexing API ngoài các loại nội dung được hỗ trợ.

Theo dõi riêng việc website đã sửa, crawler đã truy cập lại, Google đã cập nhật trạng thái index và trang đã có hiệu suất tìm kiếm hay chưa. Ghi mốc thời gian, canonical được chọn, kết quả live test và trạng thái sau xử lý. Đóng việc khi có bằng chứng phù hợp với mục tiêu hoặc khi chính sách loại trừ được xác nhận. Cách làm này giúp nhóm tập trung vào URL có giá trị và duy trì chất lượng lập chỉ mục khi website tiếp tục phát triển.

## 18. Tài liệu tham khảo

- Google Search Central, [Ask Google to recrawl your URLs](https://developers.google.com/search/docs/crawling-indexing/ask-google-to-recrawl): cách yêu cầu thu thập lại, giới hạn và kỳ vọng.
- Google Search Central, [URL Inspection tool](https://support.google.com/webmasters/answer/9012289): dữ liệu trong chỉ mục và kiểm tra trực tiếp URL.
- Google Search Central, [How Google Search works](https://developers.google.com/search/docs/fundamentals/how-search-works): các giai đoạn crawl, indexing và serving.
- Google Search Central, [Get your website on Google](https://developers.google.com/search/docs/fundamentals/get-on-google): các điều kiện và nguyên tắc để nội dung có thể xuất hiện trong tìm kiếm.
- Google Search Central, [Introduction to robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/intro): vai trò của robots.txt và giới hạn của cơ chế chặn crawl.
- Google Search Central, [About the Indexing API](https://developers.google.com/search/apis/indexing-api/v3/using-api): phạm vi nội dung được hỗ trợ bởi Indexing API.
