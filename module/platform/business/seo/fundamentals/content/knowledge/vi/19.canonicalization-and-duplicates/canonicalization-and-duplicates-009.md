# Xử lý nội dung phân trang và biến thể sản phẩm theo mục đích thực tế

Website có danh mục dài hoặc nhiều lựa chọn sản phẩm thường tạo ra nhiều URL cho cùng một khu vực nội dung. Phân trang chia danh sách thành nhiều trang; bộ lọc và sắp xếp tạo các phiên bản danh mục; biến thể sản phẩm thể hiện màu sắc, kích thước, dung tích, gói hoặc model khác nhau. Nếu mọi URL được xử lý giống nhau, website có thể tạo nhiều bản gần trùng lặp, khiến crawler phải truy cập những trang ít giá trị hoặc công cụ tìm kiếm khó xác định URL nào nên đại diện.

Không phải URL phân trang hay biến thể nào cũng là nội dung trùng lặp. Trang thứ hai của danh mục có thể chứa nhóm sản phẩm khác trang đầu. Một biến thể màu sắc có thể có ảnh, mã hàng, giá và tình trạng tồn kho riêng. Ngược lại, URL chỉ thay đổi tham số tracking hoặc thứ tự hiển thị có thể không tạo ra nội dung độc lập. Quyết định canonical cần dựa trên nội dung và mục đích sử dụng thực tế.

Bài học này hướng dẫn cách đánh giá trang phân trang, trang lọc và biến thể sản phẩm; lựa chọn URL riêng, canonical, redirect hoặc chính sách crawl phù hợp; giữ đường dẫn khám phá sản phẩm; triển khai phân trang có thể truy cập; quản lý ProductGroup và dữ liệu biến thể; đồng thời kiểm tra các tín hiệu trong HTML, sitemap, Search Console và log máy chủ.

## 1. Vì sao phân trang và biến thể sản phẩm cần được quản lý riêng?

Một danh mục thương mại điện tử có thể tạo hàng trăm URL từ một tập sản phẩm. Ví dụ, danh mục máy lọc không khí có thể có:
- Trang đầu và các trang tiếp theo.
- Bộ lọc theo thương hiệu.
- Bộ lọc theo diện tích sử dụng.
- Sắp xếp theo giá hoặc mức độ phổ biến.
- Tổ hợp nhiều bộ lọc.
- Trang sản phẩm riêng.
- URL chọn màu hoặc model.
- Tham số tracking từ chiến dịch.

Những URL này không có cùng vai trò. Trang phân trang thường chứa một phần khác của danh sách; trang lọc có thể thể hiện một nhóm sản phẩm cụ thể; URL sắp xếp chỉ thay thứ tự; URL biến thể có thể đại diện cho một lựa chọn sản phẩm thực tế.

### Ba câu hỏi cốt lõi

1. URL có hiển thị nội dung khác biệt mà người dùng cần truy cập không?
2. URL có đáp ứng một nhu cầu tìm kiếm riêng hoặc một tác vụ riêng không?
3. Website muốn URL này được khám phá, crawl và lập chỉ mục ở mức nào?

Trả lời ba câu hỏi này giúp phân biệt URL cần giữ độc lập với URL chỉ là một biến thể kỹ thuật.

### Phân loại theo mục đích

| Loại URL | Thay đổi chính | Quyết định thường cần xem xét |
|---|---|---|
| Trang phân trang | Nhóm mục trong danh sách | URL riêng, liên kết phân trang và canonical phù hợp |
| Trang sắp xếp | Thứ tự của cùng danh sách | Thường không cần URL index độc lập |
| Trang lọc | Tập sản phẩm được thu hẹp | Giữ riêng nếu có nhu cầu và nội dung hữu ích |
| Tổ hợp lọc | Nhiều thuộc tính cùng lúc | Kiểm soát để tránh URL tăng không giới hạn |
| URL biến thể sản phẩm | Màu, kích thước, model, gói | Giữ URL riêng nếu biến thể có ý nghĩa độc lập |
| URL tracking | Nguồn chiến dịch hoặc đo lường | Thường canonical về URL sạch |
| URL session hoặc trạng thái giao diện | Trạng thái tạm thời | Tránh tạo URL công khai không cần thiết |

Không dùng một quy tắc canonical cho tất cả URL trong cùng thư mục chỉ vì chúng có cùng mẫu đường dẫn.

## 2. Hiểu cách phân trang hoạt động

Phân trang chia một tập nội dung dài thành nhiều URL có liên hệ với nhau. Người dùng có thể đi từ trang đầu sang trang kế tiếp, quay lại hoặc nhảy tới một trang cụ thể.

Ví dụ:

~~~text
/may-loc-khong-khi/
/may-loc-khong-khi/?page=2
/may-loc-khong-khi/?page=3
~~~

Mỗi trang có thể hiển thị một nhóm sản phẩm khác nhau. Trang 2 không nhất thiết là bản sao của trang 1.

### Mỗi trang phân trang cần có URL có thể truy cập

Crawler cần có đường dẫn tới các trang tiếp theo. Có thể dùng liên kết HTML với href:

~~~html
<nav aria-label="Phân trang">
  <a href="/may-loc-khong-khi/">1</a>
  <a href="/may-loc-khong-khi/?page=2">2</a>
  <a href="/may-loc-khong-khi/?page=3">3</a>
  <a href="/may-loc-khong-khi/?page=2">Trang tiếp</a>
</nav>
~~~

Liên kết cần trỏ tới URL thực sự hiển thị nội dung tương ứng. Nút chỉ thay đổi trạng thái bằng JavaScript mà không cung cấp URL có thể khiến việc khám phá trang sâu khó hơn.

### Trang 2 và các trang sau thường có nội dung riêng

Nếu trang 1 hiển thị sản phẩm A đến J, trang 2 hiển thị K đến T, hai URL không phải bản sao chỉ vì cùng thuộc một danh mục. Canonical trang 2 về trang 1 có thể khiến công cụ tìm kiếm bỏ qua những URL chứa sản phẩm ở phần sau danh sách.

Với chuỗi phân trang có nội dung riêng, cách triển khai thường phù hợp là mỗi trang có URL ổn định và canonical tự tham chiếu. Cần kiểm tra nội dung, liên kết và mã phản hồi của từng trang.

### Không dựa vào rel=prev/next như tín hiệu lập chỉ mục của Google

Google đã thông báo không còn sử dụng rel=prev/next như tín hiệu lập chỉ mục. Website vẫn có thể dùng các thuộc tính này cho mục đích tương thích hoặc hệ thống khác nếu cần, nhưng không nên dựa vào chúng để thay thế URL phân trang, liên kết href hoặc canonical đúng.

### Trang phân trang cần giữ ngữ cảnh

Mỗi trang nên thể hiện:
- Danh mục hoặc chủ đề đang xem.
- Số trang hiện tại.
- Nhóm sản phẩm hoặc nội dung của trang đó.
- Liên kết tới trang trước và trang tiếp theo khi có.
- Điều hướng quay lại danh mục hoặc bộ lọc đang dùng.

Không nên làm trang 2, 3 chỉ còn danh sách sản phẩm mà mất hoàn toàn tên danh mục và ngữ cảnh.

## 3. Chọn canonical cho chuỗi phân trang

Canonical cần phản ánh nội dung của từng URL. Không mặc định tất cả trang phân trang đều canonical về trang đầu.

### Khi nào mỗi trang nên tự canonical?

Nếu mỗi trang hiển thị một tập mục khác nhau và cần được khám phá, có thể khai báo canonical tự tham chiếu:

~~~html
<!-- Trang 1 -->
<link rel="canonical" href="https://www.example.com/may-loc-khong-khi/">

<!-- Trang 2 -->
<link rel="canonical" href="https://www.example.com/may-loc-khong-khi/?page=2">
~~~

Ví dụ minh họa cần được điều chỉnh theo cách website chuẩn hóa URL. Mục tiêu là canonical của trang 2 không tự trỏ về trang 1 nếu hai trang chứa nội dung khác nhau.

### Khi nào canonical về URL khác có thể phù hợp?

Nếu URL chỉ là một biến thể không tạo nội dung khác biệt, canonical về URL đại diện có thể phù hợp. Ví dụ:
- URL có tham số tracking.
- URL sắp xếp lại cùng tập sản phẩm nhưng không có mục đích tìm kiếm riêng.
- URL chứa tham số giao diện không làm thay đổi nội dung cốt lõi.

Trước khi hợp nhất, xác nhận người dùng không cần chia sẻ hoặc truy cập riêng biến thể đó và nội dung thực sự tương đương.

### Không canonical trang sâu về trang đầu chỉ để giảm số URL

Ví dụ không nên dùng một quy tắc chung:

~~~html
<!-- Không phù hợp nếu trang 2 có danh sách khác trang 1 -->
<link rel="canonical" href="https://www.example.com/may-loc-khong-khi/">
~~~

Cách này có thể khiến trang 2 và các trang sau không được xem là URL đại diện, làm giảm khả năng công cụ tìm kiếm khám phá sản phẩm sâu trong danh mục.

### Canonical phải khớp với nội dung sau khi tải

Nếu URL page=2 nhưng template vẫn trả danh sách của trang 1, cần sửa logic phân trang. Canonical không thể bù cho nội dung URL sai. Hãy kiểm tra:
- Query parameter được máy chủ xử lý đúng.
- Trang hiện tại hiển thị đúng nhóm mục.
- Title và heading phản ánh danh mục.
- Canonical đúng URL.
- Liên kết phân trang dẫn tới URL hợp lệ.
- URL vượt quá số trang thực trả phản hồi phù hợp.

## 4. Thiết kế URL phân trang ổn định và có thể crawl

URL phân trang cần dễ hiểu, ổn định và có thể được tải trực tiếp mà không cần trạng thái phiên.

### Dùng tham số hoặc đường dẫn

Hai mẫu phổ biến:

~~~text
/danh-muc/?page=2
/danh-muc/page/2/
~~~

Cả hai đều có thể dùng nếu được triển khai nhất quán. Cần tránh cùng một trang có nhiều URL tương đương không được chuẩn hóa.

### Trang đầu và tham số page=1

Nếu trang đầu có cả hai URL:

~~~text
/danh-muc/
/danh-muc/?page=1
~~~

có thể redirect hoặc canonical tham số page=1 về URL sạch, tùy kiến trúc. Internal links và sitemap nên ưu tiên URL trang đầu chuẩn.

### Trang vượt phạm vi

Nếu danh mục chỉ có 5 trang nhưng người dùng truy cập page=99, website cần phản hồi nhất quán. Không tạo trang trống trả 200 nếu nội dung không tồn tại. Có thể trả 404 hoặc xử lý theo quy tắc ứng dụng phù hợp.

### Không dùng session ID trong URL

Session ID hoặc mã tạm thời có thể tạo nhiều URL cho cùng danh mục, làm khó crawl và gây rủi ro riêng tư. Dùng cookie hoặc cơ chế phiên phù hợp thay vì tạo URL công khai cho trạng thái tạm.

### URL cần có thể mở trực tiếp

Người dùng hoặc crawler cần có thể mở URL page=2 từ thanh địa chỉ và nhận đúng nội dung. Không yêu cầu người dùng phải truy cập trang đầu, cuộn hoặc bấm nút trước để ứng dụng mới biết cần tải dữ liệu trang 2.

## 5. Xử lý infinite scroll và nút “Tải thêm”

Infinite scroll và nút “Tải thêm” có thể cải thiện trải nghiệm duyệt danh mục dài. Tuy nhiên, nếu chỉ có một URL và nội dung phía sau chỉ tải khi tương tác, crawler có thể khó khám phá các mục sâu.

### Kết hợp trải nghiệm cuộn với URL phân trang

Một giải pháp là:
- Giữ giao diện cuộn vô hạn cho người dùng.
- Cung cấp các URL phân trang độc lập.
- Có liên kết href tới trang tiếp theo trong HTML.
- Bảo đảm từng URL trả đúng nhóm sản phẩm khi mở trực tiếp.
- Dùng JavaScript để cải thiện trải nghiệm nhưng không loại bỏ đường dẫn cơ bản.

### Nút tải thêm cần có đường dẫn dự phòng

Nếu nút chỉ gọi API và nối sản phẩm vào DOM, cần có cơ chế phân trang crawlable tương ứng. Nút tương tác có thể được dùng cho trải nghiệm, nhưng URL trang kế tiếp vẫn nên có thể truy cập và khám phá.

### Không tạo URL giả cho mỗi lần cuộn

Nếu mỗi lần cuộn tạo một URL tạm không thể tải lại trực tiếp, người dùng có thể không chia sẻ được trạng thái và crawler khó tái tạo nội dung. Chỉ thay đổi URL khi nó đại diện cho một trạng thái nội dung có thể truy cập ổn định.

### Kiểm tra lịch sử trình duyệt

Với giao diện cập nhật URL bằng History API, cần bảo đảm:
- URL mới mở trực tiếp được.
- Nút Back và Forward hoạt động đúng.
- Nội dung khớp URL.
- Reload không làm mất trang đang xem.
- Crawler có thể tìm các liên kết phân trang từ HTML hoặc DOM được xử lý.

## 6. Phân biệt phân trang với sắp xếp và lọc

Ba chức năng này thường cùng xuất hiện trên danh mục nhưng tạo ra ý nghĩa khác nhau.

### Phân trang thay đổi nhóm mục đang xem

Trang 1, 2, 3 thường chứa các sản phẩm khác nhau. Vì vậy, URL cần thể hiện số trang và liên kết giữa các trang phải hoạt động.

### Sắp xếp thay đổi thứ tự

Ví dụ:
- Giá tăng dần.
- Giá giảm dần.
- Mới nhất.
- Bán chạy.

Nếu cùng một tập sản phẩm chỉ đổi thứ tự, URL sắp xếp thường không cần một trang tìm kiếm độc lập. Có thể canonical về danh mục không sắp xếp, nhưng cần kiểm tra cách ứng dụng kết hợp sort với page và filter.

### Lọc thay đổi tập sản phẩm

Bộ lọc có thể tạo trang có ý nghĩa riêng:
- Máy lọc không khí cho phòng ngủ.
- Máy lọc không khí thương hiệu A.
- Máy lọc không khí có bộ lọc HEPA.

Nếu nhóm lọc có nhu cầu tìm kiếm, tập sản phẩm ổn định và nội dung hữu ích, có thể xây dựng landing page riêng. Nếu chỉ là trạng thái giao diện hoặc tổ hợp ngẫu nhiên, không nhất thiết cần index.

### Ma trận quyết định

| Chức năng | Nội dung thay đổi | Hướng xử lý thường xem xét |
|---|---|---|
| Page 2, page 3 | Nhóm sản phẩm | URL riêng, self canonical |
| Sort theo giá | Thứ tự | Canonical về danh mục cơ sở nếu tương đương |
| Filter theo thương hiệu | Tập sản phẩm | Landing page riêng nếu có nhu cầu và nội dung |
| Filter theo nhiều thuộc tính | Tập sản phẩm tổ hợp | Chỉ giữ tổ hợp có giá trị |
| Tracking | Nguồn truy cập | Canonical về URL sạch |
| Session | Trạng thái phiên | Tránh tạo URL indexable |

## 7. Quản lý faceted navigation và tổ hợp bộ lọc

Faceted navigation cho phép người dùng kết hợp nhiều thuộc tính để thu hẹp danh sách. Nó hữu ích cho trải nghiệm nhưng có thể tạo số lượng URL rất lớn.

### URL explosion

Giả sử danh mục có:
- 8 thương hiệu.
- 6 mức giá.
- 5 diện tích phòng.
- 4 loại bộ lọc.
- 3 mức công suất.

Khi người dùng kết hợp nhiều bộ lọc, số tổ hợp URL có thể tăng nhanh. Không phải tổ hợp nào cũng có nhu cầu tìm kiếm hoặc nội dung đủ khác biệt.

### Chọn landing page lọc có giá trị

Một trang lọc có thể được giữ riêng nếu:
- Có nhu cầu tìm kiếm thực tế.
- Nhóm sản phẩm đủ ổn định và có lựa chọn phù hợp.
- Tiêu đề và nội dung mô tả đúng nhóm sản phẩm.
- Có thể truy cập bằng URL ổn định.
- Không chỉ là tổ hợp tham số vô nghĩa.
- Có giá trị điều hướng và chuyển đổi.

Ví dụ, landing page “máy lọc không khí cho phòng 20m2” có thể hữu ích nếu có đủ sản phẩm và thông tin tư vấn thực tế. Một URL kết hợp màu sắc, giá tùy chỉnh, sort và nhiều thuộc tính ngẫu nhiên có thể không cần được lập chỉ mục.

### Quản lý tổ hợp không có giá trị

Tùy kiến trúc, có thể:
- Không tạo liên kết crawlable cho tổ hợp không cần index.
- Canonical các biến thể thực sự tương đương về URL đại diện.
- Dùng noindex khi crawler cần truy cập và website muốn loại URL khỏi chỉ mục.
- Dùng robots.txt để kiểm soát crawl trong trường hợp phù hợp, sau khi đánh giá tác động tới việc đọc canonical/noindex.
- Giới hạn những tổ hợp lọc không hợp lý.
- Dùng URL sạch cho landing page được biên tập.

Không dùng robots.txt, noindex và canonical như các nút thay thế lẫn nhau. Chọn theo mục tiêu cụ thể và kiểm tra crawler có đọc được tín hiệu cần thiết không.

### Kết hợp filter và pagination

Nếu URL có cả filter và page, cần bảo đảm mỗi trang phân trang hiển thị đúng nhóm sản phẩm trong bộ lọc đó. Ví dụ:

~~~text
/may-loc-khong-khi/thuong-hieu-a/
/may-loc-khong-khi/thuong-hieu-a/?page=2
~~~

Nếu landing page thương hiệu được giữ riêng, trang thứ hai của chính nhóm lọc cũng cần có đường dẫn và canonical phù hợp với nội dung trang đó. Không tự động canonical page=2 về trang lọc đầu nếu danh sách khác nhau.

## 8. Hiểu biến thể sản phẩm và quan hệ với sản phẩm chính

Một sản phẩm có thể có nhiều biến thể theo màu sắc, kích thước, dung tích, gói bán hoặc model. Cách tổ chức URL phụ thuộc cách người dùng chọn hàng và mức độ khác biệt giữa các biến thể.

### Biến thể là lựa chọn của cùng một sản phẩm

Ví dụ một máy lọc có:
- Màu trắng và màu đen.
- Phiên bản bộ lọc tiêu chuẩn và bộ lọc nâng cấp.
- Gói một máy và gói kèm phụ kiện.

Nếu các lựa chọn chỉ thay đổi một thuộc tính nhỏ và nội dung trang gần như giống nhau, có thể dùng một trang sản phẩm chính với bộ chọn biến thể. Trang cần hiển thị đúng giá, tồn kho, ảnh và mã hàng theo lựa chọn người dùng.

### Biến thể có thể là URL riêng

Một biến thể có thể cần URL riêng nếu:
- Có nhu cầu tìm kiếm riêng đáng kể.
- Có tên hoặc model riêng.
- Có thông số, ảnh, giá hoặc tình trạng tồn kho khác biệt.
- Người dùng cần chia sẻ trực tiếp biến thể đã chọn.
- Trang cung cấp nội dung đủ riêng để có giá trị độc lập.

Khi mỗi biến thể là một trang độc lập có ý nghĩa, cân nhắc canonical tự tham chiếu cho từng URL và bảo đảm nội dung tương ứng chính xác.

### Không phải mọi khác biệt thuộc tính đều cần URL indexable

Một sản phẩm có 20 màu không đồng nghĩa cần 20 trang tìm kiếm. Nếu khác biệt chỉ là màu và trang không có nội dung độc lập, một trang sản phẩm với lựa chọn màu có thể phù hợp hơn. Quyết định phải dựa vào nhu cầu, trải nghiệm và dữ liệu sản phẩm.

### Phân biệt model khác nhau với biến thể nhỏ

Model X200 và X300 có thể có công suất, bộ lọc, diện tích phù hợp và giá khác nhau. Nếu khách hàng tìm kiếm theo model, mỗi model có thể cần trang riêng. Trong khi đó, hai màu của cùng model có thể được quản lý như biến thể trong một trang.

Không dùng cùng một quy tắc cho mọi ngành hàng. Với quần áo, kích thước và màu có thể là lựa chọn quan trọng; với điện tử, model và cấu hình bộ nhớ có thể tạo ý định tìm kiếm riêng.

## 9. Chọn URL và canonical cho biến thể sản phẩm

Đây là quyết định trọng tâm khi một sản phẩm có nhiều URL.

### Mô hình 1: Một URL cho sản phẩm, lựa chọn biến thể trong giao diện

Ví dụ:

~~~text
/san-pham/may-loc-x200/
~~~

Người dùng chọn màu hoặc phụ kiện trên cùng trang. URL chính có thể là canonical tự tham chiếu. Dữ liệu sản phẩm trên trang phải cập nhật đúng khi chọn biến thể, và người dùng cần biết lựa chọn hiện tại.

Ưu điểm:
- Ít URL trùng lặp.
- Dễ quản lý nội dung chính.
- Hạn chế crawl các tổ hợp biến thể không cần thiết.

Cần bảo đảm lựa chọn được lưu hoặc chia sẻ nếu đó là yêu cầu trải nghiệm. Không nên để giao diện hiển thị một biến thể nhưng giá và structured data vẫn mô tả biến thể khác.

### Mô hình 2: Mỗi biến thể có URL riêng nhưng cùng trang sản phẩm chính

Ví dụ:

~~~text
/san-pham/may-loc-x200/?color=white
/san-pham/may-loc-x200/?color=black
~~~

Nếu hai URL chỉ khác màu và nội dung trang gần như giống nhau, website có thể chọn URL sản phẩm cơ sở làm canonical cho các biến thể. Tuy nhiên, cần đánh giá liệu người dùng có cần URL chia sẻ riêng và công cụ tìm kiếm có cần hiểu từng biến thể không.

Nếu biến thể có dữ liệu khác biệt đáng kể và cần được khám phá riêng, không canonical máy móc về URL cơ sở.

### Mô hình 3: Mỗi biến thể có trang và URL riêng

Ví dụ:

~~~text
/san-pham/may-loc-x200-trang/
/san-pham/may-loc-x200-den/
~~~

Nếu từng biến thể có thông tin, hình ảnh, mã SKU, giá, tồn kho và nhu cầu riêng, có thể giữ từng URL độc lập với canonical tự tham chiếu. Cần tránh tạo các trang gần như trống chỉ khác một nhãn màu.

### Mô hình 4: Nhiều URL truy cập cùng một biến thể

Ví dụ URL có tham số tracking hoặc cách viết khác nhau nhưng cùng chọn màu đen. Nếu nội dung và lựa chọn không đổi, canonical có thể trỏ tới URL biến thể chuẩn. URL tracking không nên trở thành phiên bản đại diện.

### Bảng quyết định biến thể

| Trường hợp | URL | Canonical thường xem xét |
|---|---|---|
| Màu sắc chỉ là lựa chọn trên cùng trang | Một URL sản phẩm | Tự canonical |
| Tham số chọn màu không tạo nội dung riêng | URL biến thể và URL cơ sở | Về URL sản phẩm cơ sở nếu tương đương |
| Model khác thông số và mục đích | URL riêng từng model | Tự canonical từng model |
| Biến thể có nhu cầu tìm kiếm và nội dung độc lập | URL riêng | Tự canonical từng biến thể |
| URL có tracking | URL có tham số và URL sạch | Về URL sạch tương ứng |
| Hai URL chỉ khác cách viết nhưng cùng sản phẩm | Nhiều URL tương đương | Chuẩn hóa hoặc canonical về một URL |

## 10. Dữ liệu sản phẩm và ProductGroup

Khi sản phẩm có biến thể, dữ liệu có cấu trúc giúp mô tả quan hệ giữa nhóm sản phẩm và từng biến thể. Nó không thay thế canonical, nhưng giúp công cụ hiểu cấu trúc sản phẩm.

### Product và ProductGroup

Có thể mô hình hóa:
- ProductGroup: nhóm sản phẩm có các biến thể liên quan.
- Product: từng biến thể cụ thể.
- variesBy: thuộc tính tạo khác biệt như màu hoặc kích thước.
- hasVariant: các biến thể thuộc nhóm.
- isVariantOf: quan hệ ngược từ biến thể tới nhóm.
- productGroupID: mã nhóm sản phẩm nếu phù hợp.

Tên thuộc tính và cú pháp cần tuân thủ schema.org cùng hướng dẫn của công cụ tìm kiếm mục tiêu.

### Ví dụ minh họa cấu trúc JSON-LD

~~~json
{
  "@context": "https://schema.org",
  "@type": "ProductGroup",
  "name": "Máy lọc không khí X200",
  "productGroupID": "X200",
  "variesBy": [
    "https://schema.org/color"
  ],
  "hasVariant": [
    {
      "@type": "Product",
      "name": "Máy lọc không khí X200 màu trắng",
      "sku": "X200-WH",
      "color": "Trắng",
      "url": "https://www.example.com/san-pham/x200-trang/"
    },
    {
      "@type": "Product",
      "name": "Máy lọc không khí X200 màu đen",
      "sku": "X200-BK",
      "color": "Đen",
      "url": "https://www.example.com/san-pham/x200-den/"
    }
  ]
}
~~~

Ví dụ trên chỉ minh họa quan hệ nhóm và biến thể. Dữ liệu thực tế cần bổ sung các thuộc tính phù hợp như hình ảnh, offers, giá, tình trạng, thương hiệu và định danh; mọi giá trị phải khớp nội dung hiển thị.

### Canonical và ProductGroup giải quyết hai việc khác nhau

- Canonical gợi ý URL đại diện khi có nhiều URL tương đương.
- ProductGroup mô tả quan hệ giữa sản phẩm chính và các biến thể.

Không dùng structured data để thay thế canonical, và không dùng canonical để mô tả đầy đủ quan hệ sản phẩm.

### Dữ liệu biến thể phải khớp trang

Nếu URL là biến thể màu đen, trang và structured data phải phản ánh:
- Tên biến thể.
- SKU hoặc mã hàng tương ứng.
- Ảnh đúng màu.
- Giá hiện tại.
- Tình trạng còn hàng.
- Thuộc tính màu.
- URL của biến thể.

Không khai báo dữ liệu của biến thể trắng trên trang màu đen chỉ vì chúng thuộc cùng ProductGroup.

## 11. Giá, tồn kho và biến thể đã ngừng bán

Tình trạng sản phẩm thay đổi theo thời gian. Canonical không nên được dùng để xử lý mọi trường hợp hết hàng hoặc ngừng kinh doanh.

### Biến thể tạm hết hàng

Nếu biến thể tạm hết nhưng vẫn có thể quay lại:
- Giữ URL nếu nó có giá trị và vẫn là lựa chọn sản phẩm.
- Cập nhật availability đúng.
- Cho người dùng biết tình trạng và lựa chọn thay thế.
- Giữ nội dung, ảnh và thông số có ích.
- Không tự động canonical sang một màu khác nếu đó không phải cùng biến thể.

### Biến thể ngừng bán vĩnh viễn

Nếu một biến thể đã bị ngừng:
- Nếu sản phẩm chính vẫn còn và lựa chọn được thay thế tương đương, cập nhật trang hoặc redirect khi phù hợp.
- Nếu URL cũ có nội dung hữu ích và người dùng cần tham khảo, có thể giữ trang với trạng thái rõ.
- Nếu không còn tài nguyên thay thế, trả trạng thái phù hợp thay vì trang trống 200.
- Chỉ canonical về biến thể khác khi nội dung thực sự tương đương và quyết định đó phù hợp.

### Không để canonical thay đổi theo tồn kho ngắn hạn

Nếu canonical đổi qua lại mỗi khi một màu hết hàng, tín hiệu URL sẽ không ổn định. Tồn kho là trạng thái thương mại có thể thay đổi; canonical nên phản ánh quan hệ nội dung và cấu trúc URL, không chạy theo từng biến động ngắn hạn.

## 12. Xử lý trang lọc, phân trang và biến thể cùng lúc

Một danh mục có thể đồng thời chứa filter, sort, page và variant. Nếu không có quy tắc ưu tiên, website dễ tạo URL dài và khó quản lý.

### Xác định thứ tự và ý nghĩa tham số

Ví dụ:

~~~text
/danh-muc/?brand=a&sort=price&page=2
/danh-muc/?brand=a&page=2&sort=price
~~~

Hai URL có thứ tự tham số khác nhau nhưng có thể biểu diễn cùng trạng thái. Hệ thống nên chuẩn hóa cách tạo URL và tránh để cả hai trở thành URL độc lập không cần thiết.

### Canonical theo nội dung chứ không chỉ theo chuỗi tham số

Nếu sort chỉ đổi thứ tự, canonical có thể về danh mục lọc chuẩn. Nhưng nếu page=2 chứa nhóm sản phẩm khác, canonical cần phản ánh trang phân trang của tập lọc đó khi URL này được giữ riêng.

Ví dụ:
- Trang danh mục thương hiệu A: URL riêng nếu có giá trị.
- Trang 2 của thương hiệu A: URL phân trang riêng.
- Sort giá tăng dần của thương hiệu A: có thể canonical về trang lọc cơ sở nếu chỉ đổi thứ tự.
- Tham số tracking: canonical về URL tương ứng không tracking.

### Tránh canonical chéo sai nhóm

Không để trang 2 của thương hiệu A canonical về trang 1 của danh mục tất cả thương hiệu nếu nội dung không tương đương. Tương tự, không để biến thể sản phẩm canonical về một trang sản phẩm khác model.

### Giới hạn crawl trap

- Chỉ tạo liên kết crawlable cho tổ hợp có ý nghĩa.
- Hạn chế tổ hợp lọc vô hạn.
- Không để sort và filter sinh vòng lặp URL.
- Kiểm soát tham số session và tracking.
- Bảo đảm page=2 có nội dung khác page=1.
- Theo dõi log để phát hiện crawler dành quá nhiều request cho biến thể vô ích.

## 13. Ví dụ thực hành: danh mục máy lọc không khí

Giả sử website có danh mục máy lọc không khí với 48 sản phẩm, hiển thị 12 sản phẩm mỗi trang. Danh mục hỗ trợ lọc thương hiệu, diện tích phòng và sắp xếp giá. Một sản phẩm X200 có hai màu trắng và đen.

### Cấu trúc URL

~~~text
/may-loc-khong-khi/
/may-loc-khong-khi/?page=2
/may-loc-khong-khi/?page=3
/may-loc-khong-khi/thuong-hieu-a/
/may-loc-khong-khi/thuong-hieu-a/?page=2
/may-loc-khong-khi/?sort=price-asc
/san-pham/x200/
/san-pham/x200/?color=white
/san-pham/x200/?color=black
~~~

### Quyết định theo từng URL

| URL | Nội dung | Quyết định đề xuất |
|---|---|---|
| Danh mục gốc | 12 sản phẩm đầu | URL chuẩn, self canonical |
| Page 2 | 12 sản phẩm tiếp theo | URL riêng, self canonical |
| Page 3 | 12 sản phẩm tiếp theo | URL riêng, self canonical |
| Landing thương hiệu A | Nhóm sản phẩm thương hiệu A | Giữ riêng nếu có nhu cầu và nội dung |
| Page 2 thương hiệu A | Phần tiếp theo của nhóm A | URL riêng nếu có sản phẩm khác |
| Sort giá tăng | Cùng sản phẩm, đổi thứ tự | Canonical về URL tương ứng không sort nếu phù hợp |
| X200 màu trắng | Biến thể trắng | Một URL chính hoặc URL riêng tùy nhu cầu |
| X200 màu đen | Biến thể đen | Một URL chính hoặc URL riêng tùy nhu cầu |

### Cách triển khai nếu hai màu dùng một trang

- URL sản phẩm X200 là URL chính.
- Bộ chọn màu thay đổi ảnh, SKU, giá hoặc tồn kho theo lựa chọn.
- Canonical trỏ về URL sản phẩm X200.
- Structured data mô tả ProductGroup và các Product variant phù hợp.
- URL tham số màu chỉ được giữ nếu có lý do trải nghiệm và được chuẩn hóa.

### Cách triển khai nếu hai màu có trang riêng

Nếu mỗi màu có URL, nội dung, ảnh và dữ liệu riêng:
- Mỗi URL có canonical tự tham chiếu.
- Liên kết giữa các màu giúp người dùng chuyển đổi.
- Dữ liệu sản phẩm phản ánh đúng SKU và màu.
- ProductGroup kết nối các biến thể.
- Trang sản phẩm chính có thể giới thiệu nhóm và dẫn tới từng biến thể.

### Kiểm tra sau triển khai

- Trang 2 và 3 thực sự hiển thị nhóm sản phẩm khác nhau.
- URL phân trang mở trực tiếp được.
- Link phân trang có href.
- Canonical không dồn các trang sâu về trang đầu.
- Landing thương hiệu A có nội dung riêng.
- Sort không tạo quá nhiều URL indexable.
- Biến thể màu phản ánh đúng dữ liệu.
- Structured data không mô tả sai giá hoặc tồn kho.
- Sitemap chỉ chứa URL được chọn để index.
- Log không cho thấy crawler mắc kẹt trong tổ hợp tham số vô hạn.

## 14. Quy trình audit nội dung phân trang và biến thể

**Bước 1: Thu thập URL**

Lấy URL từ sitemap, crawler, CMS, dữ liệu sản phẩm và server log. Phân loại page, sort, filter, variant và tracking.

**Bước 2: Nhóm URL theo mẫu**

Nhóm theo template và tham số. Tách trang phân trang, trang lọc có giá trị, tổ hợp lọc, URL sắp xếp và URL biến thể.

**Bước 3: So sánh nội dung thực tế**

Kiểm tra tập sản phẩm, thứ tự, thông tin biến thể, ảnh, giá, tồn kho và nội dung mô tả. Không kết luận trùng lặp chỉ dựa trên URL.

**Bước 4: Xác định nhu cầu tìm kiếm**

Xem truy vấn, Search Console, nhu cầu thị trường và vai trò thương mại của landing page. Xác định trang nào có mục tiêu độc lập.

**Bước 5: Chọn chính sách URL**

Quyết định URL riêng, self canonical, canonical về URL khác, redirect hoặc không tạo liên kết crawlable cho tổ hợp không cần thiết.

**Bước 6: Kiểm tra đường khám phá**

Xác minh liên kết phân trang, danh mục, bộ lọc và biến thể có href hoặc đường truy cập ổn định. Kiểm tra sản phẩm sâu có thể được khám phá.

**Bước 7: Kiểm tra dữ liệu sản phẩm**

Đối chiếu tên, SKU, GTIN nếu có, màu, kích thước, giá, availability và ProductGroup với trang hiển thị.

**Bước 8: Triển khai theo template**

Sửa logic URL và canonical ở nguồn tạo trang, tránh sửa thủ công từng URL khi lỗi phát sinh từ template.

**Bước 9: Crawl lại và đối chiếu**

Kiểm tra status, canonical, indexability, link graph, số URL tham số và nội dung sau render.

**Bước 10: Theo dõi**

Dùng Search Console, log và dữ liệu thương mại để xem URL nào được crawl/index, nhóm nào tạo traffic và nhóm nào gây lãng phí crawl.

~~~mermaid
flowchart TD
    A["Thu thập URL danh mục và sản phẩm"] --> B["Phân loại page, sort, filter và variant"]
    B --> C["So sánh nội dung và mục đích"]
    C --> D{"URL có giá trị độc lập?"}
    D -- "Có" --> E["Giữ URL riêng và canonical phù hợp"]
    D -- "Không" --> F["Chuẩn hóa hoặc hợp nhất biến thể"]
    E --> G["Kiểm tra liên kết và dữ liệu sản phẩm"]
    F --> G
    G --> H["Crawl audit và kiểm tra response"]
    H --> I["Theo dõi index, traffic và crawl"]
~~~

## 15. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Canonical mọi trang phân trang về page 1 | Trang sâu có thể bị xem là bản sao | Đánh giá nội dung từng trang, thường self canonical nếu khác danh sách |
| Chỉ có infinite scroll không có URL phân trang | Crawler khó khám phá mục sâu | Cung cấp URL phân trang và href |
| Nút tải thêm không có đường dẫn | Không có URL ổn định để mở trực tiếp | Kết hợp trải nghiệm JS với liên kết phân trang |
| Page=2 hiển thị lại page=1 | URL tạo nội dung trùng | Sửa logic phân trang |
| Trang vượt số trang trả 200 trống | Soft 404 và URL rác | Trả trạng thái phù hợp |
| Canonical mọi bộ lọc về danh mục gốc | Có thể bỏ qua landing page hữu ích | Giữ trang lọc có nhu cầu và nội dung riêng |
| Index mọi tổ hợp filter | URL explosion | Chọn tổ hợp có giá trị |
| Canonical màu đen về màu trắng dù khác sản phẩm/ý định | Tín hiệu sai quan hệ | Đánh giá biến thể và URL riêng |
| Tạo URL riêng cho mọi màu không có giá trị | Nhiều trang gần trùng lặp | Dùng một trang sản phẩm với bộ chọn biến thể |
| Giá và tồn kho không khớp biến thể | Người dùng và công cụ nhận dữ liệu sai | Đồng bộ dữ liệu theo SKU |
| Structured data dùng chung cho mọi biến thể | Markup không phản ánh trang | Khai báo ProductGroup và Product đúng |
| Dùng noindex hoặc robots cho mọi URL tham số | Có thể chặn URL cần crawl hoặc index | Phân loại tham số trước |
| Sitemap chứa URL sort và biến thể rác | Tín hiệu URL không nhất quán | Chỉ liệt kê URL muốn index |
| Không theo dõi server log | Không thấy crawler bị hút vào filter | Phân tích request theo mẫu URL |

## 16. Checklist kiểm tra phân trang và biến thể sản phẩm

- [ ] Đã phân biệt URL phân trang, sắp xếp, lọc, tracking và biến thể.
- [ ] Mỗi trang phân trang hiển thị đúng nhóm sản phẩm.
- [ ] Trang 2 và các trang sau không bị canonical về trang 1 khi nội dung khác nhau.
- [ ] Trang phân trang có URL ổn định và mở trực tiếp được.
- [ ] Liên kết phân trang dùng href hợp lệ.
- [ ] Có đường dẫn để crawler khám phá sản phẩm ở các trang sâu.
- [ ] Infinite scroll hoặc nút tải thêm có URL phân trang tương ứng.
- [ ] URL page=1 được chuẩn hóa nhất quán.
- [ ] URL vượt phạm vi không trả trang trống 200 ngoài ý muốn.
- [ ] Trang sort không tạo URL indexable không cần thiết.
- [ ] Landing page filter được giữ khi có nhu cầu và nội dung riêng.
- [ ] Tổ hợp lọc không tạo crawl trap.
- [ ] URL biến thể phản ánh đúng lựa chọn của người dùng.
- [ ] Đã quyết định biến thể nào dùng chung trang và biến thể nào có URL riêng.
- [ ] Canonical của từng biến thể phản ánh đúng quan hệ nội dung.
- [ ] Không canonical giữa các model khác biệt đáng kể.
- [ ] Giá, ảnh, SKU, màu, kích thước và tồn kho khớp URL.
- [ ] ProductGroup và Product structured data mô tả đúng quan hệ.
- [ ] Sitemap chỉ chứa URL được chọn để lập chỉ mục.
- [ ] Internal links hướng tới URL chuẩn.
- [ ] Robots, noindex, canonical và redirect không mâu thuẫn.
- [ ] Đã crawl lại và kiểm tra log sau triển khai.
- [ ] Đã theo dõi index, impressions, clicks và chuyển đổi theo nhóm URL.

## Kết luận

Phân trang và biến thể sản phẩm phải được xử lý theo nội dung thực tế và mục đích người dùng. Các trang phân trang thường chứa những nhóm sản phẩm khác nhau nên cần URL ổn định, liên kết href và canonical phù hợp với từng trang; không nên dồn tất cả về trang đầu. Infinite scroll có thể cải thiện trải nghiệm nhưng cần đường dẫn phân trang có thể truy cập để crawler khám phá nội dung sâu.

Với sản phẩm, quyết định dùng một URL chung hay URL riêng phụ thuộc mức độ khác biệt của biến thể, nhu cầu tìm kiếm và giá trị cho người dùng. Biến thể có thông tin và mục đích độc lập có thể cần trang riêng; lựa chọn chỉ thay đổi một thuộc tính nhỏ có thể dùng chung trang với bộ chọn biến thể. ProductGroup giúp mô tả quan hệ sản phẩm, còn canonical giúp chỉ ra URL đại diện khi nội dung tương đương. Hãy phân loại page, sort, filter và variant trước khi áp dụng chính sách URL; sau đó kiểm tra liên kết, canonical, dữ liệu sản phẩm, sitemap và log để tránh trùng lặp cũng như crawl trap.