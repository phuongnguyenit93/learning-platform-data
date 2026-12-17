# Xác định tài nguyên và loại trang quan trọng đối với quá trình crawl

Crawler có thể truy cập rất nhiều URL và tài nguyên trên một website, nhưng không phải tất cả đều có giá trị như nhau. Một website thương mại điện tử có thể có hàng nghìn trang danh mục và sản phẩm, đồng thời phát sinh hàng triệu URL từ bộ lọc, sắp xếp, tìm kiếm nội bộ và tham số. Nếu không phân loại, crawler có thể dành nhiều yêu cầu cho các URL lặp lại trong khi trang sản phẩm mới, danh mục quan trọng hoặc nội dung vừa cập nhật khó được khám phá.

Quản lý crawl bắt đầu từ việc hiểu website có những loại trang và tài nguyên nào, trang nào cần được khám phá thường xuyên, trang nào có thể lập chỉ mục, trang nào chỉ phục vụ chức năng và URL nào nên được hạn chế khám phá. Việc này cần kết hợp mục tiêu kinh doanh, nhu cầu tìm kiếm, kiến trúc liên kết, trạng thái kỹ thuật và dữ liệu crawl thực tế.

Sau bài học, bạn có thể:

- Phân biệt URL trang với tài nguyên phục vụ việc tải và hiển thị trang.
- Kiểm kê các loại URL trên website và xác định vai trò của từng nhóm.
- Ưu tiên trang crawl theo giá trị kinh doanh, nhu cầu tìm kiếm, tính độc lập và mức độ cập nhật.
- Nhận diện URL trùng lặp, URL tham số và trang chức năng có thể tạo ra crawl không cần thiết.
- Xác định tài nguyên CSS, JavaScript, hình ảnh và video cần cho việc render hoặc khám phá nội dung.
- Sử dụng liên kết nội bộ, sitemap, robots.txt và log máy chủ đúng mục đích.
- Xây dựng ma trận ưu tiên và quy trình rà soát crawl theo nhóm URL.

## 1. Crawl là gì và crawler đang truy cập những gì?

Crawl là quá trình chương trình tự động truy cập URL để lấy nội dung hoặc tài nguyên. Với công cụ tìm kiếm, crawler phát hiện URL qua liên kết, sitemap và các nguồn khám phá khác, sau đó gửi yêu cầu tới máy chủ để tải nội dung. Nội dung có thể được xử lý và đánh giá tiếp cho các bước như render, chuẩn hóa URL và lập chỉ mục.

Một lượt crawl có thể truy cập nhiều loại tài nguyên:

- **Trang HTML:** trang chủ, danh mục, sản phẩm, bài viết, trang dịch vụ và trang địa phương.
- **Tài nguyên giao diện:** CSS, JavaScript, font chữ và các tệp cần để hiển thị trang.
- **Hình ảnh:** ảnh sản phẩm, ảnh minh họa, infographic và ảnh có thể xuất hiện trong tìm kiếm hình ảnh.
- **Video và tài nguyên đa phương tiện:** video, thumbnail, phụ đề và tệp liên quan.
- **Tài liệu:** PDF hoặc tài liệu có thể truy cập công khai.
- **Endpoint và dữ liệu:** API hoặc tài nguyên được ứng dụng sử dụng để tải nội dung.
- **URL chức năng:** trang tìm kiếm nội bộ, giỏ hàng, đăng nhập, bộ lọc, sắp xếp và các trang tiện ích.

Không phải mọi tài nguyên đều là một trang cần lập chỉ mục. CSS và JavaScript thường cần được truy cập để công cụ tìm kiếm hiểu cách trang được hiển thị; trang tìm kiếm nội bộ hoặc URL giỏ hàng thường chỉ phục vụ chức năng cho người dùng. Vì vậy, cần phân biệt **tầm quan trọng đối với việc render** với **tầm quan trọng như một trang đích tìm kiếm**.

### Crawl, render và index là các bước khác nhau

| Khái niệm | Câu hỏi cần trả lời |
|---|---|
| Crawl | Crawler có thể phát hiện và tải URL/tài nguyên không? |
| Render | Nội dung và liên kết cần thiết có xuất hiện sau khi xử lý HTML, CSS và JavaScript không? |
| Index | URL có được chọn để lưu vào chỉ mục và có thể xuất hiện trong kết quả tìm kiếm không? |

Một URL có thể được crawl nhưng không được lập chỉ mục. Một trang có thể được lập chỉ mục dù không phải tài nguyên nào trên website cũng cần được crawl thường xuyên. Không nên dùng một chỉ số duy nhất để đại diện cho cả ba bước.

## 2. Kiểm kê loại trang và tài nguyên trên website

Trước khi quyết định ưu tiên crawl, hãy lập danh sách các mẫu trang và nguồn URL. Mỗi loại cần có vai trò, quy tắc URL, khả năng index và mức ưu tiên riêng.

### Các loại trang phổ biến

| Loại trang | Vai trò | Câu hỏi về crawl/index |
|---|---|---|
| Trang chủ | Giới thiệu website và điều hướng tới các khu vực chính | Có liên kết rõ tới danh mục và trang quan trọng không? |
| Trang danh mục | Gom nhóm sản phẩm hoặc nội dung | Có nội dung độc lập và tập mục đủ hữu ích không? |
| Trang sản phẩm | Cung cấp thông tin về một sản phẩm cụ thể | URL chuẩn, tình trạng sản phẩm và nội dung có ổn định không? |
| Trang bài viết/hướng dẫn | Giải quyết câu hỏi hoặc nhu cầu thông tin | Trang có nội dung hữu ích, cập nhật và được liên kết không? |
| Trang dịch vụ/giải pháp | Mô tả dịch vụ và chuyển đổi | Có phục vụ nhu cầu tìm kiếm riêng không? |
| Trang địa phương | Cung cấp dịch vụ hoặc thông tin theo khu vực | Mỗi trang có thông tin địa phương thực sự riêng không? |
| Trang phân trang | Cho phép truy cập các phần tiếp theo của danh sách | Crawler có thể theo liên kết tới các trang tiếp theo không? |
| Trang lọc | Thu hẹp danh sách theo thuộc tính | Biến thể nào có nhu cầu và nội dung riêng để index? |
| Trang sắp xếp | Thay đổi thứ tự hiển thị | Có tạo URL trùng lặp không cần thiết không? |
| Trang tìm kiếm nội bộ | Trả kết quả theo từ khóa người dùng nhập | Có cần được công cụ tìm kiếm lập chỉ mục không? |
| Giỏ hàng/đăng nhập/tài khoản | Phục vụ tác vụ cá nhân hoặc giao dịch | Có cần xuất hiện trong tìm kiếm công khai không? |
| Trang chính sách/liên hệ | Cung cấp thông tin vận hành và tin cậy | Có cần crawl để người dùng và công cụ tìm kiếm truy cập không? |

### Các nhóm URL phát sinh

Ngoài URL nội dung chính, website có thể tạo URL từ:

- Tham số tracking như UTM hoặc mã chiến dịch.
- Tham số sắp xếp, phân trang và chế độ hiển thị.
- Tổ hợp bộ lọc nhiều thuộc tính.
- ID phiên hoặc tham số cá nhân hóa.
- Biến thể hostname, giao thức, chữ hoa/thường hoặc dấu gạch chéo.
- Trang in, bản xem trước hoặc phiên bản tải xuống.
- Bộ lọc theo khoảng giá, ngày, màu sắc, kích thước hoặc thương hiệu.

Hãy xác định URL nào thực sự đại diện cho nội dung riêng và URL nào chỉ thay đổi cách hiển thị cùng một tập nội dung. Việc này giúp tránh để crawler truy cập vô hạn biến thể gần giống nhau.

### Lập inventory theo mẫu URL

Không nhất thiết phải kiểm tra thủ công từng URL ngay từ đầu. Có thể nhóm theo pattern, template hoặc loại trang rồi lấy mẫu để xác minh:

| Trường inventory | Nội dung cần ghi |
|---|---|
| Page type | Sản phẩm, danh mục, bài viết, bộ lọc, tìm kiếm... |
| URL pattern | Quy tắc hoặc mẫu đường dẫn |
| Số URL ước tính | Quy mô nhóm |
| Nguồn phát hiện | Menu, internal links, sitemap, log, hệ thống tạo URL |
| HTTP status | Mã trạng thái phổ biến trong nhóm |
| Canonical | URL chuẩn được khai báo |
| Robots/index directive | Chính sách crawl và index |
| Search/business value | Giá trị tìm kiếm hoặc kinh doanh |
| Update frequency | Tần suất nội dung thay đổi |
| Crawl behavior | Tần suất crawler truy cập và phản hồi máy chủ |
| Quyết định | Ưu tiên, giữ, giới hạn, chuẩn hóa hoặc loại khỏi sitemap |

Khi nhóm theo pattern, cần kiểm tra mẫu URL thực tế để bảo đảm không gom nhầm trang có vai trò khác nhau.

## 3. Xác định trang quan trọng đối với doanh nghiệp và tìm kiếm

Không nên ưu tiên crawl chỉ vì một nhóm có nhiều URL hoặc được tạo gần đây. Một trang quan trọng thường có vai trò rõ trong việc phục vụ khách hàng, tạo doanh thu, giải đáp nhu cầu tìm kiếm hoặc hỗ trợ một hành trình thiết yếu.

### Tiêu chí giá trị

**Giá trị kinh doanh**

- Trang có giới thiệu sản phẩm, dịch vụ hoặc danh mục quan trọng không?
- Trang có hỗ trợ lead, đơn hàng, đăng ký, cuộc gọi hoặc giữ chân không?
- Trang có liên quan tới nhóm khách hàng hoặc thị trường ưu tiên không?

**Giá trị tìm kiếm**

- Có truy vấn và nhu cầu tìm kiếm phù hợp không?
- Trang có nhận impressions/clicks hoặc có tiềm năng phục vụ một cụm nhu cầu chưa được đáp ứng không?
- SERP có cho thấy người dùng cần loại trang này không?

**Giá trị nội dung**

- Trang có thông tin độc lập và hữu ích không?
- Có dữ liệu, sản phẩm hoặc hướng dẫn riêng không?
- Nội dung có được cập nhật khi thông tin thay đổi không?

**Vai trò trong kiến trúc**

- Trang có phải danh mục cha, trang trụ cột hoặc điểm điều hướng chính không?
- Có liên kết nội bộ từ những trang liên quan không?
- Trang có giúp người dùng tới sản phẩm hoặc thông tin sâu hơn không?

**Mức độ thay đổi**

- Sản phẩm hoặc thông tin có thường xuyên thay đổi không?
- Trang mới hoặc vừa cập nhật có cần crawler khám phá lại không?
- Có thay đổi giá, tồn kho, sự kiện hoặc chính sách cần phản ánh kịp thời không?

Một trang có giá trị kinh doanh cao nhưng không có nhu cầu tìm kiếm công khai vẫn có thể cần được crawl để hoạt động đúng và hỗ trợ người dùng. Ngược lại, không phải mọi URL được tạo ra từ một truy vấn đều cần trở thành trang có thể index.

## 4. Phân loại mức ưu tiên crawl

Sau khi đánh giá, có thể phân trang thành các nhóm vận hành. Đây là cách quản trị nội bộ; crawler của công cụ tìm kiếm không nhất thiết hiểu nhãn “ưu tiên cao” mà nhóm gán.

| Nhóm | Đặc điểm | Cách quản lý |
|---|---|---|
| P1 – Trang trọng yếu | Trang chủ, danh mục cốt lõi, sản phẩm/dịch vụ chủ lực, nội dung chiến lược | Đảm bảo liên kết dễ khám phá, trả trạng thái tốt và cập nhật đúng |
| P2 – Trang giá trị | Bài viết, trang sản phẩm và danh mục hỗ trợ nhu cầu quan trọng | Có đường dẫn nội bộ phù hợp, sitemap khi đủ điều kiện và kiểm tra định kỳ |
| P3 – Trang hỗ trợ/chức năng | Trang tiện ích, nội dung phụ hoặc trang cần cho trải nghiệm nhưng không nhất thiết index | Cho phép crawl khi cần để hoạt động; kiểm soát index theo vai trò |
| P4 – Biến thể không cần thiết | URL lọc/sắp xếp/tracking trùng lặp hoặc tổ hợp vô hạn | Chuẩn hóa, hạn chế tạo liên kết có thể crawl và áp dụng chính sách URL phù hợp |
| P5 – URL lỗi/đã loại bỏ | URL 404/410, redirect cũ hoặc URL không còn hợp lệ | Sửa liên kết nguồn, xử lý redirect/status đúng và loại URL không phù hợp khỏi sitemap |

Không nên dùng một danh sách ưu tiên tĩnh cho mọi thời điểm. Một sản phẩm mới ra mắt có thể cần ưu tiên khám phá cao trong giai đoạn đầu; một trang sự kiện đã kết thúc có thể giảm mức quan trọng sau đó.

### Ma trận giá trị và khả năng index

| Giá trị trang | Có nên index? | Hướng xử lý |
|---|---|---|
| Cao, nội dung độc lập, đáp ứng nhu cầu tìm kiếm | Thường có | Ưu tiên liên kết, crawl và cập nhật |
| Cao với người dùng nhưng không phục vụ tìm kiếm công khai | Tùy chức năng | Giữ khả năng truy cập cần thiết, đặt chính sách index phù hợp |
| Thấp, trùng lặp và không có nhu cầu riêng | Thường không | Chuẩn hóa hoặc hạn chế URL biến thể |
| Chưa rõ giá trị hoặc nội dung chưa hoàn thiện | Chưa nên quyết định vội | Rà soát nội dung, intent và mục tiêu trước |

“Không index” không đồng nghĩa “chặn crawl”. Crawler có thể cần truy cập trang để đọc chỉ thị noindex hoặc hiểu redirect/canonical. Cần xác định mục tiêu trước khi chọn cơ chế.

## 5. Xác định tài nguyên cần cho render

Một trang HTML có thể phụ thuộc vào nhiều tài nguyên để hiển thị nội dung và tương tác. Nếu chặn nhầm tài nguyên cần thiết, công cụ tìm kiếm có thể không hiểu trang giống như người dùng nhìn thấy.

### CSS

CSS quyết định bố cục, kiểu chữ, khả năng hiển thị và trạng thái của thành phần. Nếu CSS thiết yếu bị chặn, trang có thể được render khác với dự kiến hoặc gây khó khăn cho việc đánh giá trải nghiệm.

### JavaScript

JavaScript có thể tạo menu, tải danh sách sản phẩm, hiển thị nội dung hoặc gắn liên kết. Cần kiểm tra nội dung và đường dẫn quan trọng có thể được phát hiện sau render hay không. Không nên phụ thuộc hoàn toàn vào sự kiện click hoặc thao tác mà crawler không thể thực hiện để khám phá trang.

### Hình ảnh

Ảnh có thể truyền tải thông tin sản phẩm, sơ đồ hoặc minh họa. Để hỗ trợ khám phá:

- Dùng URL ảnh có thể truy cập.
- Cung cấp ngữ cảnh và văn bản thay thế phù hợp.
- Dùng phần tử ảnh và thuộc tính nguồn theo cách trình duyệt có thể xử lý.
- Không lazy-load ảnh đầu trang quan trọng theo cách khiến ảnh không được tải đúng lúc.
- Khai báo kích thước hoặc tỷ lệ để giảm dịch chuyển bố cục.

### Video và tài liệu

Video, thumbnail, phụ đề và PDF có thể là tài sản quan trọng nếu chúng mang nội dung người dùng cần tìm. Cần xác định tài sản nào cần truy cập công khai, URL nào là trang đích chính và cách liên kết từ trang HTML.

### Kiểm tra tài nguyên bằng render

Với các mẫu trang quan trọng:

1. Mở URL như người dùng trên trình duyệt.
2. Kiểm tra nội dung chính, menu và liên kết sau khi tải.
3. So sánh HTML ban đầu với DOM sau render nếu cần.
4. Kiểm tra tài nguyên CSS/JS có bị chặn, lỗi hoặc tải quá muộn không.
5. Xác minh crawler được phép truy cập tài nguyên cần thiết.
6. Kiểm tra nội dung quan trọng không bị ẩn do lỗi script hoặc điều kiện đăng nhập.

Không cần ưu tiên crawl mọi tệp CSS/JS như một trang SEO. Hãy bảo đảm tài nguyên cần thiết cho render có thể truy cập và tập trung ưu tiên URL HTML có giá trị.

## 6. Phân biệt URL cần crawl với URL cần index

Đây là quyết định cốt lõi khi quản lý tài nguyên.

### URL chức năng và URL cần crawler truy cập vì lý do kỹ thuật

Ví dụ:

- Trang đăng nhập, giỏ hàng và tài khoản chủ yếu phục vụ người dùng; thường không cần được ưu tiên khám phá hoặc lập chỉ mục trong tìm kiếm công khai.
- Trang kết quả tìm kiếm nội bộ thường phục vụ thao tác trên website; không nên để crawler khám phá hàng loạt truy vấn do người dùng tạo.
- URL bộ lọc có thể cần cho thao tác lọc, nhưng chỉ một số biến thể có nhu cầu riêng mới đáng cân nhắc thành trang đích tìm kiếm.
- Tài nguyên CSS và JavaScript cần được crawler truy cập khi chúng thiết yếu để render nội dung hoặc liên kết quan trọng.
- URL chuyển hướng có thể cần được crawler truy cập để nhận biết đích mới; URL cần đọc chỉ thị kỹ thuật phải không bị chặn trước khi crawler có thể đọc chỉ thị đó.

Nhóm URL chức năng thường không cần được đưa vào sitemap SEO hoặc tạo thêm liên kết khám phá cho crawler. Chỉ cho crawler truy cập khi có lý do kỹ thuật rõ ràng; chính sách cần giữ cho người dùng sử dụng chức năng bình thường và không làm lộ dữ liệu riêng tư.

### URL có thể phù hợp để index

Thường gồm:

- Trang chủ và danh mục có nội dung riêng.
- Trang sản phẩm còn kinh doanh hoặc có giá trị thay thế phù hợp.
- Bài viết, hướng dẫn và tài liệu công khai hữu ích.
- Trang dịch vụ hoặc địa phương có thông tin thực tế riêng.
- Landing page đáp ứng một ý định tìm kiếm cụ thể.

Điều kiện thực tế cần xem xét gồm status code, nội dung, canonical, robots directive, khả năng truy cập và tính phù hợp với nhu cầu tìm kiếm.

### Tránh ba nhầm lẫn

1. **Robots.txt không phải công cụ xóa URL khỏi chỉ mục.** Chặn crawl có thể khiến crawler không đọc được chỉ thị noindex trên trang.
2. **Canonical là tín hiệu chuẩn hóa, không phải lệnh bảo đảm.** Công cụ tìm kiếm có thể chọn URL khác nếu tín hiệu không nhất quán.
3. **Sitemap không bảo đảm index.** Sitemap giúp thông báo URL, nhưng URL vẫn cần đáp ứng điều kiện và được công cụ tìm kiếm lựa chọn.

Hãy phối hợp liên kết nội bộ, canonical, robots, status code và sitemap thành một chính sách nhất quán.

## 7. Kiểm soát URL bộ lọc, sắp xếp và tìm kiếm nội bộ

Website có bộ lọc có thể tạo ra rất nhiều URL từ các tổ hợp thuộc tính. Ví dụ, một danh mục có 10 thương hiệu, 6 khoảng giá, 5 kích thước và 4 màu có thể sinh ra rất nhiều tổ hợp, trong đó nhiều URL chỉ khác nhau một vài sản phẩm.

### Phân loại URL biến thể

| Loại URL | Ví dụ | Cân nhắc |
|---|---|---|
| Bộ lọc có nhu cầu riêng | Máy lọc không khí cho phòng ngủ | Có thể tạo landing page riêng nếu có nội dung và tập sản phẩm khác biệt |
| Bộ lọc tổ hợp nhỏ | Thương hiệu + màu + mức giá | Thường chỉ phục vụ thao tác lọc, không cần index mọi tổ hợp |
| Sắp xếp | Giá tăng dần, mới nhất | Thường không tạo nội dung tìm kiếm riêng |
| Tracking | UTM, mã chiến dịch | Chuẩn hóa để không tạo biến thể nội dung |
| Tìm kiếm nội bộ | Kết quả cho cụm từ người dùng nhập | Thường không cần index hàng loạt |
| Phiên/người dùng | Session ID hoặc tham số cá nhân hóa | Tránh để tạo URL công khai có thể crawl |

### Cách quản lý

- Xác định tổ hợp nào có nhu cầu tìm kiếm riêng được xác nhận.
- Tạo landing page có nội dung riêng cho những tổ hợp thực sự cần thiết.
- Hạn chế liên kết crawlable tới các tổ hợp vô hạn không có giá trị.
- Chuẩn hóa URL cho tham số tracking và sắp xếp khi phù hợp.
- Dùng canonical, robots hoặc noindex theo đúng mục tiêu và hiểu rõ cách các chỉ thị tương tác.
- Tránh tạo liên kết nội bộ tới mọi tổ hợp lọc có thể có.
- Kiểm tra URL phát sinh qua crawl và log thay vì chỉ xem cấu hình trên giao diện.

Không chặn một URL bằng robots.txt nếu vẫn cần crawler đọc noindex hoặc canonical trên URL đó. Nếu cần loại URL khỏi index, phải chọn cách xử lý cho phép công cụ tìm kiếm nhận biết chỉ thị phù hợp.

## 8. Quản lý phân trang và danh sách dài

Danh mục hoặc trang nội dung có thể chia thành nhiều trang để người dùng duyệt danh sách. Các trang phân trang có thể chứa sản phẩm hoặc nội dung khác nhau, vì vậy không nên mặc định mọi trang sau trang đầu đều là bản sao.

### Điều cần kiểm tra

- Người dùng có thể đi tới trang tiếp theo bằng liên kết rõ ràng không?
- URL phân trang có ổn định và có thể truy cập trực tiếp không?
- Mỗi trang có hiển thị tập mục phù hợp không?
- Liên kết tới sản phẩm ở các trang sâu có thể được crawler khám phá không?
- Các URL phân trang có canonical và status code phù hợp không?
- Có cơ chế “load more” hoặc infinite scroll nhưng thiếu URL/đường dẫn thay thế để truy cập nội dung không?

Nếu giao diện dùng infinite scroll, cần bảo đảm các phần nội dung có thể được truy cập qua URL hoặc liên kết phân trang phù hợp. Không dựa vào việc crawler cuộn như người dùng để khám phá mọi mục.

Không áp dụng một canonical chung về trang đầu cho tất cả trang phân trang nếu mỗi URL có nội dung khác nhau. Hãy kiểm tra cách hệ thống tạo URL, nội dung từng trang và tài liệu kỹ thuật hiện hành trước khi chọn chính sách.

## 9. Dùng liên kết nội bộ để hướng crawler tới trang quan trọng

Liên kết nội bộ là một trong những cách quan trọng để crawler khám phá URL. Một trang cần thiết nhưng không có đường dẫn từ các trang khác có thể khó được phát hiện qua cấu trúc website.

### Ưu tiên liên kết từ nguồn phù hợp

Có thể tạo đường dẫn từ:

- Trang chủ tới các danh mục và khu vực quan trọng.
- Danh mục cha tới danh mục con.
- Danh mục tới sản phẩm hoặc nội dung tiêu biểu.
- Bài viết nền tảng tới bài chuyên sâu.
- Trang giải pháp tới tính năng, giá, case study hoặc hướng dẫn.
- Trang sản phẩm tới hướng dẫn sử dụng và tài liệu hỗ trợ.

Nguồn liên kết cần liên quan về chủ đề và giúp người dùng chuyển tiếp tự nhiên. Không thêm hàng loạt liên kết chỉ để tăng inlinks.

### Kiểm tra orphan pages

Orphan page là URL không nhận liên kết nội bộ trong phạm vi crawl được xác định. Một trang có thể vẫn nằm trong sitemap hoặc được truy cập từ nguồn bên ngoài, nhưng thiếu liên kết nội bộ khiến người dùng và crawler khó tìm thấy qua cấu trúc website.

Để tìm orphan pages:

1. Thu thập URL từ crawl website.
2. Lấy URL trong sitemap và các nguồn dữ liệu khác.
3. Hợp nhất và chuẩn hóa URL theo quy tắc nhất quán.
4. Tìm URL có trong nguồn nhưng không được phát hiện qua liên kết nội bộ.
5. Kiểm tra thủ công vai trò và trạng thái của từng nhóm.
6. Thêm liên kết phù hợp, gộp hoặc xử lý URL nếu không còn cần thiết.

Không phải mọi URL orphan đều cần được thêm liên kết. URL cá nhân, trang chức năng hoặc URL cũ có thể không cần xuất hiện trong cấu trúc tìm kiếm.

## 10. Dùng sitemap để hỗ trợ khám phá URL quan trọng

XML sitemap là tệp liệt kê URL mà website muốn thông báo cho công cụ tìm kiếm. Sitemap hỗ trợ khám phá URL, đặc biệt với website lớn hoặc có cấu trúc phức tạp, nhưng không thay thế liên kết nội bộ.

### URL nên có trong sitemap

Thông thường, ưu tiên:

- URL chuẩn (canonical).
- URL trả trạng thái thành công.
- Trang công khai và có thể truy cập.
- Trang có nội dung hữu ích, phù hợp chính sách index của website.
- URL cần công cụ tìm kiếm biết tới hoặc theo dõi cập nhật.

### URL thường không nên đưa vào sitemap

- URL redirect.
- URL lỗi 404/410.
- URL có noindex.
- URL trùng lặp hoặc biến thể tham số không có giá trị riêng.
- URL bị chặn hoặc không thể truy cập theo chính sách.
- URL không phải phiên bản chuẩn.

### Kiểm tra tính nhất quán

Đối chiếu sitemap với:

- Canonical trên từng trang.
- Status code.
- Robots directive.
- Liên kết nội bộ.
- Ngôn ngữ/thị trường và quan hệ phiên bản nếu website đa ngôn ngữ.

Sitemap chỉ là một tín hiệu khám phá. Trang vẫn cần có chất lượng, tính độc lập và khả năng truy cập phù hợp.

## 11. Robots.txt và các chỉ thị crawl

Robots.txt quy định những đường dẫn crawler được yêu cầu không truy cập theo quy tắc áp dụng cho user-agent. Nó không phải cơ chế bảo mật và không bảo đảm URL bị chặn sẽ biến mất khỏi kết quả tìm kiếm.

### Khi cân nhắc robots.txt

- Hạn chế crawler truy cập các khu vực không cần thu thập.
- Giảm khám phá một số nhóm URL sinh ra từ chức năng không có giá trị crawl.
- Tránh crawler tải những tài nguyên không cần thiết khi việc chặn không làm ảnh hưởng render.

### Khi không nên chặn

- CSS hoặc JavaScript cần để render nội dung chính.
- Trang cần crawler đọc thẻ noindex hoặc canonical.
- URL cần truy cập để đọc redirect hoặc trạng thái thực tế.
- Tài nguyên quan trọng để hiểu nội dung và bố cục.

### Phân biệt công cụ

| Cơ chế | Vai trò chính | Lưu ý |
|---|---|---|
| robots.txt | Điều khiển yêu cầu crawl | Không bảo đảm loại URL khỏi index |
| meta robots / X-Robots-Tag | Chỉ thị index/follow ở cấp trang hoặc tài nguyên phù hợp | Crawler cần truy cập để đọc chỉ thị |
| canonical | Gợi ý URL đại diện cho nội dung trùng/gần giống | Là tín hiệu, không phải lệnh tuyệt đối |
| HTTP status | Cho biết trạng thái tài nguyên | 404/410, 301/302 và 5xx có ý nghĩa khác nhau |
| XML sitemap | Thông báo URL cần khám phá | Không bảo đảm crawl hoặc index |

Không dùng các cơ chế này thay thế lẫn nhau. Trước khi thay đổi robots.txt trên website lớn, cần kiểm tra toàn bộ nhóm URL và xác minh bằng công cụ phù hợp để tránh chặn nhầm.

## 12. Crawl budget: khi nào cần quan tâm?

Crawl budget thường được dùng để nói về mức độ và tốc độ crawler có thể, muốn và nên thu thập URL trên một website trong một khoảng thời gian. Với phần lớn website nhỏ và vừa có cấu trúc rõ, nội dung tốt và không tạo nhiều URL thừa, crawl budget thường không phải vấn đề cần tối ưu riêng.

Nên quan tâm sâu hơn khi:

- Website có quy mô URL rất lớn.
- Nội dung hoặc tồn kho thay đổi thường xuyên.
- Website tạo nhiều URL động hoặc tổ hợp bộ lọc.
- Crawler thường truy cập URL trùng lặp hoặc URL ít giá trị.
- Trang quan trọng mới cập nhật khó được khám phá lại.
- Log cho thấy crawler dành nhiều yêu cầu cho nhóm URL không cần thiết.
- Có sự cố máy chủ khiến crawler không thể tải trang ổn định.

### Hai khía cạnh cần phân biệt

- **Crawl capacity limit:** giới hạn crawler có thể truy cập dựa trên khả năng phản hồi và độ ổn định của máy chủ.
- **Crawl demand:** mức độ crawler muốn thu thập URL dựa trên nhu cầu cập nhật, chất lượng, mức phổ biến và các tín hiệu khác.

Nhóm SEO không thể chỉ tăng crawl bằng cách thêm nhiều liên kết hoặc đưa mọi URL vào sitemap. Cần giảm URL lặp, cải thiện khả năng truy cập, ưu tiên nội dung có giá trị và bảo đảm máy chủ phản hồi tốt.

### Không theo đuổi crawl budget bằng mọi giá

Nếu website chỉ có vài trăm URL quan trọng, vấn đề thường nằm ở liên kết, nội dung, canonical, robots hoặc lỗi kỹ thuật hơn là thiếu crawl budget. Hãy xác định bằng chứng trước khi thay đổi chính sách crawl.

## 13. Dùng log máy chủ để hiểu crawler đang truy cập gì

Log máy chủ ghi lại các yêu cầu tới website. Khi có thể phân tích, log giúp biết crawler đã truy cập URL nào, vào thời điểm nào, nhận phản hồi gì và nhóm URL nào chiếm nhiều yêu cầu.

### Trường log thường hữu ích

- Thời điểm yêu cầu.
- URL được yêu cầu.
- User-agent.
- Địa chỉ IP hoặc thông tin xác minh bot.
- HTTP status code.
- Kích thước phản hồi.
- Thời gian xử lý.
- Referrer nếu hệ thống ghi nhận.

### Phân tích log theo nhóm

- Tỷ lệ yêu cầu tới trang sản phẩm, danh mục, bài viết và URL tham số.
- Số yêu cầu tới URL 3xx, 4xx và 5xx.
- URL quan trọng có được crawler truy cập không?
- URL biến thể nào đang tiêu thụ nhiều yêu cầu?
- Tài nguyên CSS/JS quan trọng có bị lỗi không?
- Tần suất crawler quay lại trang thường xuyên cập nhật so với trang ít thay đổi.

### Xác minh crawler

Không nên tin mọi user-agent tự nhận là Googlebot hoặc crawler của một công cụ tìm kiếm. Bot giả có thể dùng cùng chuỗi user-agent. Cần xác minh theo hướng dẫn kỹ thuật của nhà cung cấp hoặc kiểm tra IP/ngược DNS khi quy trình yêu cầu.

Log cho thấy một yêu cầu đã tới máy chủ, không chứng minh trang đã được lập chỉ mục. Cần kết hợp dữ liệu index và hiệu suất tìm kiếm.

## 14. Xây dựng ma trận ưu tiên crawl cho từng nhóm trang

Ma trận giúp chuyển nhận định định tính thành quy tắc vận hành.

### Ví dụ ma trận

| Nhóm URL | Giá trị | Index dự kiến | Crawl cần thiết | Hành động |
|---|---|---|---|---|
| Trang chủ | Rất cao | Có | Cao | Liên kết rõ, status ổn định, cập nhật điều hướng |
| Danh mục cốt lõi | Cao | Có nếu có giá trị riêng | Cao | Liên kết từ menu, trang chủ và danh mục liên quan |
| Sản phẩm còn kinh doanh | Cao | Thường có nếu nội dung đủ điều kiện | Theo cập nhật sản phẩm | Liên kết từ danh mục, giữ URL chuẩn |
| Sản phẩm hết hàng tạm thời | Tùy | Có thể giữ nếu còn giá trị và có thông tin thay thế | Theo thay đổi | Hiển thị trạng thái và lựa chọn thay thế |
| Bài viết chiến lược | Cao | Có | Theo lịch cập nhật | Liên kết từ pillar và trang liên quan |
| Bộ lọc tổ hợp vô hạn | Thấp hoặc trùng | Thường không | Hạn chế khám phá | Kiểm soát URL và liên kết phát sinh |
| URL sắp xếp/tracking | Không tạo giá trị riêng | Không | Không cần crawl hàng loạt | Chuẩn hóa và tránh liên kết nội bộ không cần |
| Giỏ hàng/đăng nhập | Cao về chức năng, thấp về tìm kiếm | Thường không | Chỉ khi cần cho chức năng | Chính sách index phù hợp, không đưa vào sitemap SEO |
| CSS/JS cần render | Cao cho render | Không phải trang HTML | Cần truy cập khi tải trang | Không chặn nhầm |
| URL lỗi đã loại bỏ | Không còn | Không | Không cần crawl lặp lại | Sửa link nguồn, 410/redirect phù hợp |

Đây là ví dụ để xây dựng quy tắc. Mỗi website cần xác nhận theo sản phẩm, hành trình người dùng, quy mô URL và chính sách nội dung.

### Chấm điểm ưu tiên nội bộ

Có thể chấm một số tiêu chí từ 1 đến 5:

- Giá trị kinh doanh.
- Nhu cầu tìm kiếm.
- Mức độc lập và hữu ích của nội dung.
- Mức độ cập nhật hoặc tính thời sự.
- Vai trò trong kiến trúc website.
- Tình trạng crawl hiện tại.

Ví dụ công thức:

~~~text
Điểm ưu tiên = (Giá trị kinh doanh x 3)
             + (Nhu cầu tìm kiếm x 2)
             + (Giá trị nội dung x 2)
             + (Mức độ cập nhật x 1)
             + (Vai trò kiến trúc x 2)
             + (Mức thiếu hụt crawl x 2)
~~~

Trọng số chỉ là công cụ thống nhất quyết định trong nhóm. Không nên coi điểm số là công thức xếp hạng của công cụ tìm kiếm hoặc bằng chứng chắc chắn crawler sẽ truy cập URL theo thứ tự đó.

## 15. Quy trình xác định và rà soát tài nguyên quan trọng

Có thể thực hiện theo quy trình sau:

1. **Xác định mục tiêu website:** sản phẩm, thị trường, phân khúc và kết quả kinh doanh.
2. **Kiểm kê URL:** lấy URL từ crawl, sitemap, CMS, log và hệ thống tạo trang.
3. **Phân loại page type:** danh mục, sản phẩm, bài viết, dịch vụ, chức năng, biến thể và tài nguyên.
4. **Chuẩn hóa URL:** xác định hostname, protocol, tham số và quy tắc canonical.
5. **Đánh giá giá trị:** nhu cầu tìm kiếm, vai trò kinh doanh, nội dung và tần suất cập nhật.
6. **Đánh giá indexability:** status code, robots, canonical và khả năng truy cập.
7. **Đánh giá khả năng khám phá:** internal links, click depth, sitemap và orphan pages.
8. **Kiểm tra render:** CSS, JavaScript, hình ảnh và nội dung tải động.
9. **Phân tích log/crawl:** xác định crawler dành yêu cầu cho nhóm URL nào và gặp lỗi ở đâu.
10. **Đặt chính sách:** ưu tiên, giữ, chuẩn hóa, hạn chế hoặc loại URL khỏi sitemap.
11. **Triển khai và kiểm tra:** xác minh robots, canonical, redirect, liên kết và sitemap.
12. **Theo dõi định kỳ:** cập nhật inventory khi sản phẩm, nội dung hoặc kiến trúc thay đổi.

### Tần suất rà soát

| Loại website/thay đổi | Nhịp kiểm tra gợi ý |
|---|---|
| Website nhỏ, ít thay đổi | Rà soát định kỳ theo tháng hoặc quý và sau thay đổi lớn |
| Website thương mại điện tử | Kiểm tra thường xuyên hơn với nhóm URL sản phẩm, bộ lọc và tồn kho |
| Website tin tức/sự kiện | Theo dõi gần thời gian thực với nội dung mới và URL thời sự |
| Website vừa migration | Kiểm tra trước phát hành, ngay sau phát hành và theo dõi sát giai đoạn đầu |
| Website có crawl anomalies | Tăng tần suất kiểm tra log và nhóm URL gây lỗi cho tới khi ổn định |

Đây là nhịp tham khảo. Tần suất thực tế phụ thuộc tốc độ thay đổi, mức rủi ro, năng lực vận hành và dữ liệu crawler.

## 16. Ví dụ thực hành: website thương mại điện tử

Giả sử một cửa hàng thiết bị gia dụng có:

- 20 danh mục chính.
- 1.500 sản phẩm đang kinh doanh.
- 300 sản phẩm ngừng bán hoặc hết hàng.
- Bộ lọc theo thương hiệu, giá, công suất và màu.
- Trang tìm kiếm nội bộ.
- Bài viết hướng dẫn mua và sử dụng.

Hệ thống có thể tạo ra hàng trăm nghìn URL biến thể nếu người dùng kết hợp nhiều bộ lọc và sắp xếp.

### Phân loại ưu tiên

| Nhóm | Ví dụ | Quyết định ban đầu |
|---|---|---|
| Danh mục chính | Máy lọc không khí, máy xay, tủ lạnh | Ưu tiên crawl/index nếu có nội dung và nhu cầu riêng |
| Sản phẩm đang bán | URL chi tiết từng mẫu | Ưu tiên theo giá trị và tình trạng cập nhật |
| Sản phẩm hết hàng | Mẫu sản phẩm tạm hết | Xem xét giữ trang nếu còn giá trị, có thông tin và lựa chọn thay thế |
| Bộ lọc có nhu cầu rõ | Máy lọc không khí cho phòng ngủ | Cân nhắc landing page riêng khi tập sản phẩm và nội dung đủ khác biệt |
| Bộ lọc kết hợp | Màu trắng + giá + công suất + thương hiệu | Hạn chế crawl/index hàng loạt |
| Sắp xếp | Giá thấp đến cao | Không tạo URL SEO riêng nếu chỉ đổi thứ tự |
| Tìm kiếm nội bộ | Kết quả theo từ khóa tự nhập | Thường không index hàng loạt |
| Hướng dẫn mua hàng | Cách chọn máy lọc theo diện tích phòng | Ưu tiên nếu đáp ứng nhu cầu thông tin |

### Tài nguyên cần cho render

- CSS và JavaScript hiển thị danh mục, bộ lọc và thông tin sản phẩm cần truy cập được.
- Ảnh sản phẩm chính cần tải đúng và có ngữ cảnh.
- Liên kết tới sản phẩm cần là đường dẫn có thể truy cập, không phụ thuộc hoàn toàn vào sự kiện JavaScript.
- Trạng thái tồn kho và giá cần hiển thị nhất quán với dữ liệu thực.

### Kiểm tra sau khi phân loại

1. Crawl website và nhóm URL theo pattern.
2. So sánh số URL được phát hiện với số URL sản phẩm/danh mục thực tế.
3. Tìm nhóm URL bộ lọc chiếm nhiều yêu cầu.
4. Kiểm tra sitemap có chứa URL chuẩn và đủ điều kiện không.
5. Kiểm tra trang sản phẩm quan trọng có internal links từ danh mục không.
6. Đối chiếu log để xem crawler đang truy cập URL nào.
7. Theo dõi index và hiệu suất tìm kiếm của nhóm trang mục tiêu.

Nếu log cho thấy phần lớn yêu cầu dành cho URL sắp xếp và bộ lọc không có giá trị riêng, nhóm có thể điều chỉnh cách tạo liên kết, chuẩn hóa URL và chính sách crawl. Không nên chặn toàn bộ bộ lọc nếu một số landing page lọc đã được xác định là tài sản tìm kiếm quan trọng.

## 17. Những sai lầm thường gặp

- **Coi mọi URL đều quan trọng như nhau:** crawler bị dẫn tới nhiều trang không có giá trị riêng.
- **Coi mọi trang cần crawl đều cần index:** bỏ qua sự khác biệt giữa chức năng và trang đích tìm kiếm.
- **Chặn CSS/JavaScript thiết yếu:** làm công cụ tìm kiếm khó render nội dung.
- **Chặn URL trước khi đặt noindex:** crawler có thể không đọc được chỉ thị cần thiết.
- **Đưa mọi URL vào sitemap:** làm sitemap chứa nhiều URL trùng, lỗi hoặc không chuẩn.
- **Dựa hoàn toàn vào sitemap:** trang thiếu liên kết nội bộ vẫn khó được khám phá qua cấu trúc website.
- **Đưa mọi tổ hợp lọc thành trang indexable:** tạo URL vô hạn và nội dung gần giống nhau.
- **Coi crawl budget là vấn đề của mọi website:** tối ưu sai trọng tâm khi nguyên nhân thật là cấu trúc hoặc nội dung.
- **Chỉ xem tổng số crawl:** không biết nhóm URL nào tiêu thụ yêu cầu.
- **Tin user-agent mà không xác minh:** có thể phân tích nhầm bot giả.
- **Đánh đồng crawl với index:** URL được truy cập không đồng nghĩa được lập chỉ mục.
- **Không kiểm tra sau migration:** URL quan trọng có thể bị mất liên kết hoặc đổi canonical.
- **Dùng điểm ưu tiên như công thức của Google:** nhầm lẫn công cụ quản trị nội bộ với cơ chế xếp hạng.
- **Không cập nhật inventory:** chính sách cũ không còn phù hợp với sản phẩm và kiến trúc hiện tại.

## Checklist xác định tài nguyên và loại trang quan trọng đối với crawl

- [ ] Đã kiểm kê URL và nhóm tài nguyên của website.
- [ ] Đã phân biệt trang HTML với CSS, JavaScript, hình ảnh, video và endpoint.
- [ ] Đã phân loại page type và URL pattern.
- [ ] Đã xác định trang có giá trị kinh doanh, tìm kiếm và nội dung.
- [ ] Đã tách trang cần crawl khỏi trang phù hợp để index.
- [ ] Đã xác định URL chuẩn, biến thể tham số và nhóm URL trùng lặp.
- [ ] Đã kiểm tra bộ lọc, sắp xếp, phân trang và tìm kiếm nội bộ.
- [ ] CSS/JS thiết yếu cho render không bị chặn ngoài ý muốn.
- [ ] Trang quan trọng có liên kết nội bộ phù hợp và không bị orphan.
- [ ] Sitemap chứa URL chuẩn, hợp lệ và phù hợp chính sách.
- [ ] Robots.txt, meta robots, canonical và status code nhất quán.
- [ ] Log/crawl được phân tích theo nhóm URL và crawler đã xác minh.
- [ ] Đã xác định nhóm URL tiêu thụ nhiều yêu cầu nhưng ít giá trị.
- [ ] Có ma trận ưu tiên và owner quản lý từng nhóm.
- [ ] Có lịch rà soát sau khi nội dung, sản phẩm hoặc kiến trúc thay đổi.

## Ghi nhớ

Quản lý crawl hiệu quả bắt đầu từ việc biết website có những loại trang và tài nguyên nào, mỗi nhóm phục vụ mục tiêu gì và URL nào xứng đáng được crawler khám phá. Hãy phân biệt tài nguyên render với trang đích tìm kiếm, đánh giá giá trị kinh doanh và nhu cầu của từng loại trang, kiểm soát URL phát sinh từ bộ lọc và tham số, rồi phối hợp internal links, sitemap, robots và log. Ưu tiên những URL chuẩn, hữu ích và có vai trò rõ ràng; hạn chế crawl lãng phí nhưng không chặn nhầm tài nguyên cần thiết cho render hoặc trang người dùng cần truy cập.
