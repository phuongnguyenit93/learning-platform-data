# Chọn bộ lọc làm trang đích và xử lý tổ hợp URL rỗng, trùng hoặc vô hạn

Website thương mại điện tử thường cho phép người dùng lọc sản phẩm theo thương hiệu, màu sắc, kích thước, giá, chất liệu, công dụng, tình trạng còn hàng hoặc nhiều thuộc tính khác. Bộ lọc giúp người mua thu hẹp lựa chọn, nhưng mỗi tổ hợp lọc có thể tạo ra một URL mới. Khi số thuộc tính và giá trị tăng lên, website có thể sinh ra hàng nghìn hoặc hàng triệu URL, trong đó phần lớn không có nhu cầu tìm kiếm riêng, không có sản phẩm hoặc gần như trùng nội dung với trang khác.

Bài toán SEO không phải là đưa mọi URL bộ lọc vào chỉ mục. Cần chọn một số tổ hợp có nhu cầu tìm kiếm rõ, danh mục sản phẩm đủ ổn định và nội dung có giá trị để phát triển thành trang đích. Những tổ hợp còn lại cần được chuẩn hóa, giới hạn khả năng crawl hoặc loại khỏi chỉ mục theo cách phù hợp. Cách xử lý phải phân biệt URL rỗng, URL trùng, URL có tham số thứ tự khác nhau, tổ hợp quá rộng và các trang thực sự có ý nghĩa thương mại.

Bài học này hướng dẫn thiết kế chiến lược facet SEO cho website thương mại điện tử: chọn bộ lọc và tổ hợp làm landing page, xây dựng quy tắc URL, quản lý canonical và indexability, ngăn crawl trap, xử lý kết quả rỗng và sản phẩm hết hàng, kiểm soát sort và pagination, tổ chức liên kết nội bộ, sitemap, theo dõi dữ liệu và xây dựng quy trình audit.

## 1. Hiểu bộ lọc và URL facet trong thương mại điện tử

Facet là thuộc tính dùng để phân loại hoặc thu hẹp tập sản phẩm. Một danh mục có thể cho phép người dùng kết hợp nhiều facet để tìm nhóm sản phẩm phù hợp hơn.

### Các loại facet thường gặp

| Nhóm facet | Ví dụ | Đặc điểm |
|---|---|---|
| Thương hiệu | Samsung, Apple, Bosch | Tập giá trị thường hữu hạn |
| Màu sắc | Đen, trắng, xanh | Có thể có nhiều tên đồng nghĩa |
| Kích thước | S, M, L, 42, 43 | Có quy tắc chuẩn hóa theo ngành |
| Chất liệu | Da, cotton, thép không gỉ | Có thể cần taxonomy kiểm soát |
| Giá | Dưới 500.000đ, 500.000–1.000.000đ | Có thể sinh vô số khoảng tùy ý |
| Tính năng | Chống nước, không dây, tiết kiệm điện | Có thể là boolean hoặc nhiều giá trị |
| Đánh giá | Từ 4 sao | Thường là bộ lọc động |
| Tình trạng | Còn hàng, đặt trước | Thay đổi theo thời gian |
| Khu vực/giao hàng | Giao trong ngày, nội thành | Có thể phụ thuộc vị trí người dùng |
| Sắp xếp | Giá tăng dần, mới nhất, bán chạy | Thay đổi thứ tự, không nhất thiết đổi tập sản phẩm |

Facet có thể là đơn lựa chọn hoặc đa lựa chọn. Ví dụ, người dùng chọn một thương hiệu nhưng có thể chọn nhiều màu. Mỗi kiểu kết hợp làm tăng số URL tiềm năng.

### Faceted navigation tạo ra URL như thế nào?

Ví dụ danh mục máy lọc không khí:

~~~text
/may-loc-khong-khi/
/may-loc-khong-khi/?brand=brand-a
/may-loc-khong-khi/?color=white
/may-loc-khong-khi/?brand=brand-a&color=white
/may-loc-khong-khi/?brand=brand-a&color=white&stock=in
~~~

Mỗi URL thể hiện một trạng thái bộ lọc. Với người dùng, đây là cách tìm sản phẩm tiện lợi. Với crawler, nếu mọi trạng thái đều có thể truy cập qua liên kết, website có thể tạo ra một không gian URL rất lớn.

### Phân biệt facet với trang danh mục

Trang danh mục thường là một phần ổn định trong kiến trúc thông tin, có tên gọi và vai trò riêng. URL facet là trạng thái được tạo bằng cách áp dụng một hoặc nhiều điều kiện lên tập sản phẩm.

Một facet có thể được nâng thành landing page SEO nếu nó đại diện cho nhu cầu tìm kiếm đủ rõ và có nội dung xứng đáng. Không phải mọi trạng thái bộ lọc đều cần trở thành trang đích.

## 2. Vì sao không nên index tất cả tổ hợp bộ lọc?

Số URL có thể tăng theo cấp số nhân khi người dùng kết hợp các thuộc tính.

### Minh họa số lượng tổ hợp

Giả sử một danh mục có:
- 8 thương hiệu.
- 6 màu.
- 5 mức giá.
- 4 kích thước.
- 3 trạng thái tính năng.

Nếu mỗi nhóm cho phép chọn một giá trị hoặc bỏ qua, số tổ hợp tối đa theo mô hình đơn giản là:

\[
(8+1)\times(6+1)\times(5+1)\times(4+1)\times(3+1)=15.120
\]

Nếu một số facet cho phép chọn nhiều giá trị, số tổ hợp còn tăng nhanh hơn. Nếu giá có thể nhập tùy ý hoặc có tham số tìm kiếm tự do, không gian URL có thể gần như vô hạn.

### Hệ quả SEO

- Crawler tiêu tốn thời gian vào các URL ít giá trị.
- Trang quan trọng có thể được crawl chậm hơn.
- Nhiều URL gần giống nhau cạnh tranh tín hiệu.
- Chỉ mục chứa trang mỏng, rỗng hoặc ít sản phẩm.
- Internal link bị phân tán qua nhiều trạng thái.
- Báo cáo index trở nên khó phân tích.
- Máy chủ và CDN phải xử lý nhiều request không cần thiết.
- Hệ thống analytics ghi nhận nhiều landing page có lưu lượng rất thấp.

Không phải cứ có nhiều URL là chắc chắn gây hại. Vấn đề nằm ở việc website tạo và phơi bày quá nhiều URL không có giá trị tìm kiếm tương ứng.

### Mục tiêu của facet SEO

Cần đạt ba mục tiêu đồng thời:
1. Người dùng vẫn có thể lọc sản phẩm theo cách họ cần.
2. Crawler có thể tìm các landing page quan trọng.
3. Những tổ hợp không có giá trị tìm kiếm không tạo ra một không gian crawl và index không kiểm soát.

## 3. Chọn bộ lọc làm trang đích SEO

Một facet nên được chọn làm landing page khi nó đại diện cho nhu cầu tìm kiếm có thật và có thể phục vụ nhu cầu đó tốt hơn một trang danh mục chung.

### Tiêu chí đánh giá

| Tiêu chí | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| Nhu cầu tìm kiếm | Người dùng có tìm nhóm sản phẩm này không? | Keyword research, Search Console |
| Ý định rõ | Truy vấn có thể gắn với một tập sản phẩm cụ thể không? | SERP, truy vấn, hành vi |
| Sản phẩm đủ nhiều | Trang có đủ lựa chọn hữu ích không? | Số sản phẩm còn bán |
| Tính ổn định | Tập sản phẩm có tồn tại đủ lâu không? | Dữ liệu danh mục và tồn kho |
| Khác biệt | Trang có khác rõ trang cha và facet khác không? | Nội dung, tập sản phẩm, intent |
| Giá trị thương mại | Nhóm sản phẩm có thể hỗ trợ chuyển đổi không? | Revenue, conversion, margin |
| Khả năng duy trì | Có thể cập nhật nội dung và dữ liệu không? | Owner, CMS, quy trình |

Không có một ngưỡng số lượng sản phẩm áp dụng cho mọi ngành. Trang có 5 sản phẩm rất chuyên biệt vẫn có thể hữu ích; trang có 100 sản phẩm nhưng không phù hợp ý định tìm kiếm vẫn có thể kém giá trị.

### Ví dụ facet có tiềm năng

Với danh mục máy lọc không khí, các nhóm sau có thể có nhu cầu riêng:
- Máy lọc không khí cho phòng ngủ.
- Máy lọc không khí Xiaomi.
- Máy lọc không khí có lọc HEPA.
- Máy lọc không khí cho phòng lớn.

Tuy nhiên, mỗi trường hợp cần được xác minh bằng dữ liệu tìm kiếm, tập sản phẩm thực tế và nội dung có thể cung cấp. Không mặc định rằng mọi thuộc tính trong bộ lọc đều có lượng tìm kiếm đáng kể.

### Ví dụ facet ít phù hợp để làm landing page

- Màu sắc rất hiếm chỉ có một sản phẩm tạm thời.
- Khoảng giá do người dùng tự nhập.
- Sắp xếp giá tăng dần.
- Kết hợp thương hiệu, màu, kích thước và tình trạng chỉ có một sản phẩm.
- Bộ lọc theo kho hàng hoặc vị trí giao hàng riêng của người dùng.
- Trạng thái tồn kho thay đổi liên tục mà không có ý định tìm kiếm độc lập.

Những trạng thái này vẫn cần hoạt động tốt cho người mua, nhưng không nhất thiết phải được lập chỉ mục.

## 4. Xây dựng danh sách allowlist cho landing page

Cách quản trị an toàn là xác định rõ những facet hoặc tổ hợp được phép trở thành landing page. Đây là allowlist có chủ đích, thay vì để mọi tổ hợp tự động index.

### Cấu trúc allowlist

Một bản ghi landing page có thể quản lý:
- Category ID.
- Facet key.
- Giá trị facet chuẩn.
- Tổ hợp được phép.
- URL chuẩn.
- Title và H1.
- Mô tả nội dung.
- Quy tắc canonical.
- Trạng thái index.
- Số sản phẩm tối thiểu theo tiêu chí ngành.
- Người chịu trách nhiệm.
- Ngày rà soát gần nhất.

Ví dụ minh họa:

| Danh mục | Tổ hợp được phép | URL đích |
|---|---|---|
| Máy lọc không khí | Thương hiệu A | /may-loc-khong-khi/brand-a/ |
| Máy lọc không khí | Lọc HEPA | /may-loc-khong-khi/loc-hepa/ |
| Máy lọc không khí | Phòng ngủ | /may-loc-khong-khi/cho-phong-ngu/ |
| Máy lọc không khí | Thương hiệu A + HEPA | Chỉ tạo nếu có intent và tập sản phẩm riêng |

Không cần tạo tất cả tổ hợp từ allowlist của từng facet. Một tổ hợp chỉ được mở khi có bằng chứng riêng.

### Quy tắc cấp quyền index

Một tổ hợp chỉ nên được đưa vào allowlist khi:
1. Có nhu cầu tìm kiếm hoặc vai trò điều hướng rõ.
2. Tập sản phẩm đủ phù hợp và không rỗng.
3. Nội dung trang có thể mô tả chính xác nhu cầu.
4. URL có thể ổn định và chuẩn hóa.
5. Có thể duy trì thông tin khi sản phẩm thay đổi.
6. Có liên kết nội bộ hợp lý.
7. Không trùng ý định với một landing page đã tồn tại.

Nếu thiếu một số điều kiện, giữ bộ lọc ở chế độ phục vụ người dùng và không mở indexability tự động.

### Không dựa duy nhất vào volume từ khóa

Volume công cụ nghiên cứu chỉ là ước lượng. Cần xem:
- Search Console của các trang hiện có.
- Truy vấn dài và biến thể ngôn ngữ.
- SERP đang ưu tiên danh mục, bài hướng dẫn hay trang sản phẩm.
- Mức độ sẵn có của sản phẩm.
- Tỷ lệ chuyển đổi và giá trị đơn hàng.
- Khả năng tạo trang tốt hơn đối thủ.

## 5. Phân biệt landing page facet với trạng thái bộ lọc thông thường

Một landing page SEO nên là URL có mục đích và nội dung được quản trị. Trạng thái lọc thông thường là một trạng thái tương tác tạm thời.

### Landing page được quản trị

Ví dụ URL:

~~~text
/may-loc-khong-khi/loc-hepa/
~~~

Trang có thể có:
- Title: Máy lọc không khí HEPA.
- H1: Máy lọc không khí có bộ lọc HEPA.
- Mô tả ngắn về công nghệ lọc.
- Danh sách sản phẩm phù hợp.
- Bộ lọc bổ sung cho người dùng.
- Liên kết tới hướng dẫn liên quan.
- Breadcrumb và liên kết từ danh mục cha.

Trang này có URL ổn định, self-canonical và có thể index nếu đáp ứng các tiêu chí khác.

### Trạng thái lọc thông thường

Ví dụ:

~~~text
/may-loc-khong-khi/?brand=brand-a&color=white&sort=price-asc
~~~

Đây có thể chỉ là một trạng thái tương tác. Nếu không có nhu cầu tìm kiếm riêng, không cần biến nó thành landing page. Có thể canonical về URL facet được quản trị nếu nội dung tương đương phù hợp, hoặc dùng chính sách noindex/crawl control theo chiến lược đã chọn.

### Không tạo landing page chỉ bằng cách đổi URL

Chuyển một query string thành slug không làm trang tự nhiên có giá trị. URL mới cần có nội dung, intent và dữ liệu sản phẩm phù hợp. Nếu trang chỉ khác cách viết URL nhưng có cùng tập sản phẩm và nội dung, nó có thể tạo thêm bản trùng.

## 6. Thiết kế quy tắc URL cho facet

URL cần dễ hiểu, ổn định và có thể chuẩn hóa. Cần quyết định rõ khi nào dùng path và khi nào dùng query parameter.

### Dùng path cho landing page được chọn

Ví dụ:

~~~text
/dien-thoai/samsung/
/dien-thoai/samsung/5g/
/may-giat/cua-truoc/
~~~

Ưu điểm:
- Dễ đọc và chia sẻ.
- Có thể tổ chức trong cấu trúc danh mục.
- Thuận tiện cho internal linking và breadcrumb.
- Dễ đưa vào sitemap.

Nhược điểm:
- Cần quản lý route và mapping taxonomy.
- Thay đổi slug cần redirect.
- Nếu tạo tự động không kiểm soát, path cũng có thể bùng nổ.

### Dùng query parameter cho bộ lọc tương tác

Ví dụ:

~~~text
/dien-thoai/?brand=samsung
/dien-thoai/?brand=samsung&network=5g
~~~

Query parameter phù hợp cho trạng thái lọc động. Cần xác định rõ những parameter nào được phép tạo URL indexable và những parameter nào chỉ phục vụ giao diện.

### Quy tắc chuẩn hóa

- Chọn một quy tắc chữ hoa/chữ thường, thường dùng lowercase.
- Chuẩn hóa slug và mã giá trị.
- Bỏ parameter mặc định hoặc rỗng.
- Loại giá trị không hợp lệ hoặc không tồn tại.
- Chuẩn hóa thứ tự parameter.
- Xử lý giá trị trùng lặp.
- Chuẩn hóa dấu phân cách và encoding.
- Loại session ID và tracking parameter khỏi URL chuẩn.
- Dùng một dạng dấu slash nhất quán.
- Không để URL tạo ra nhiều cách biểu diễn cùng một trạng thái.

### Ví dụ chuẩn hóa thứ tự parameter

Hai URL sau có thể biểu diễn cùng một trạng thái:

~~~text
/may-loc-khong-khi/?brand=a&color=white
/may-loc-khong-khi/?color=white&brand=a
~~~

Nếu nội dung giống nhau, hãy chọn một URL chuẩn hóa. Có thể redirect về URL chuẩn hoặc dùng canonical phù hợp. Tốt hơn là hệ thống sinh liên kết ngay từ đầu theo một thứ tự cố định.

### Chuẩn hóa giá trị facet

Ví dụ các giá trị có thể đồng nghĩa:
- white, trang, mau-trang.
- 4-star, rating-4, min-rating=4.
- brand-a, Brand-A, brand_a.

Chọn một ID taxonomy chuẩn, ánh xạ các biến thể về một giá trị. Không để mỗi cách nhập tạo một URL và một trang riêng.

## 7. Xử lý URL trùng và tổ hợp tương đương

URL trùng có thể xuất hiện do thứ tự parameter, alias, nhiều route hoặc các trạng thái bộ lọc tạo cùng tập sản phẩm.

### Các dạng trùng phổ biến

1. Cùng bộ lọc nhưng parameter đổi thứ tự.
2. Một facet có nhiều slug đồng nghĩa.
3. Một URL path và một query string đại diện cùng landing page.
4. Parameter mặc định được thêm hoặc bỏ.
5. Filter không làm thay đổi tập sản phẩm.
6. Bộ lọc được chọn nhưng không có giá trị hiệu lực.
7. URL có tracking hoặc session parameter.
8. Hai tổ hợp khác cú pháp nhưng cho cùng nội dung.

### Chọn cách xử lý

| Tình huống | Cách xử lý thường phù hợp |
|---|---|
| URL cũ và mới là cùng một trang, có URL thay thế lâu dài | 301 redirect |
| Hai URL vẫn truy cập nhưng nội dung gần như tương đương | Canonical tới URL ưu tiên |
| Parameter tracking không làm đổi nội dung | Loại khỏi URL chuẩn; redirect hoặc canonical tùy hệ thống |
| Alias facet có mapping rõ | Redirect về slug chuẩn |
| Giá trị filter không hợp lệ | Chuẩn hóa hoặc trả trạng thái phù hợp |
| Tổ hợp khác intent và khác tập sản phẩm thực | Không canonical chỉ vì cùng danh mục cha |

### Canonical là tín hiệu, không phải lệnh tuyệt đối

Canonical giúp chỉ ra URL đại diện trong nhóm trang trùng hoặc rất tương tự. Google có thể chọn canonical khác dựa trên nhiều tín hiệu.

Canonical không:
- Xóa URL khỏi crawl.
- Ngăn crawler khám phá parameter mới.
- Bảo đảm URL được hợp nhất ngay.
- Thay thế việc chuẩn hóa liên kết nội bộ.
- Là công cụ phù hợp cho mọi trang có nội dung khác nhau.

### Không canonical mọi facet về danh mục gốc

Nếu trang “máy lọc không khí HEPA” có tập sản phẩm, nội dung và intent riêng, canonical về danh mục “máy lọc không khí” có thể làm mất tín hiệu của landing page có giá trị. Chỉ canonical khi nội dung thực sự trùng hoặc rất tương tự và URL đích là đại diện phù hợp.

## 8. Xử lý URL rỗng và tổ hợp không có sản phẩm

URL rỗng có thể xuất hiện khi bộ lọc kết hợp không có sản phẩm, giá trị facet không tồn tại, sản phẩm bị gỡ hoặc người dùng tạo một khoảng giá không hợp lệ.

### Phân loại trạng thái rỗng

| Trường hợp | Ví dụ | Cách xem xét |
|---|---|---|
| Giá trị không hợp lệ | brand=unknown | Chuẩn hóa hoặc trả 404 |
| Tổ hợp hợp lệ nhưng hiện không có sản phẩm | brand=a&color=rare | Không index; cân nhắc nội dung thay thế |
| Tồn kho tạm thời bằng 0 | Một sản phẩm đang hết hàng | Giữ trang nếu có nhu cầu và khả năng bổ sung |
| Trang đã ngừng tồn tại vĩnh viễn | Danh mục bị loại bỏ | 301 nếu có trang thay thế tương đương; nếu không, 404/410 |
| Bộ lọc tạo khoảng vô nghĩa | min=100000&max=500 | Chuẩn hóa hoặc báo lỗi input |
| Không có kết quả do kết hợp quá chặt | brand=a&size=small&color=blue | Giữ trạng thái UI nhưng không tạo landing page indexable |

### Không tạo landing page indexable cho kết quả rỗng

Một trang không có sản phẩm và không cung cấp giá trị thay thế thường không phù hợp làm landing page tìm kiếm. Hãy:
- Không đưa vào sitemap.
- Không liên kết nội bộ như trang đích SEO.
- Dùng trạng thái indexability phù hợp.
- Cho phép người dùng xóa bộ lọc hoặc quay lại danh mục.
- Gợi ý nhóm sản phẩm gần nhất nếu hữu ích.

### Khi nào dùng 404 hoặc 410?

Nếu URL đại diện cho một tài nguyên không tồn tại và sẽ không quay lại, 404 hoặc 410 có thể phù hợp. Nếu URL là một trạng thái lọc hợp lệ nhưng hiện không có sản phẩm do tồn kho thay đổi, trả 404 có thể không đúng với vòng đời trang.

Không trả 200 cho mọi URL bất kể giá trị có hợp lệ hay không. Các trang lỗi có nội dung gần như rỗng nhưng trả 200 có nguy cơ bị xem là soft 404.

### Khi nào giữ trang hết hàng?

Một trang sản phẩm hoặc facet có thể giữ lại nếu:
- Sản phẩm dự kiến có lại.
- Trang có nhu cầu tìm kiếm hoặc liên kết bên ngoài.
- Có thông tin hữu ích và sản phẩm thay thế.
- Người dùng vẫn cần biết tình trạng.
- Trang có thể được cập nhật khi hàng về.

Cần phân biệt hết hàng tạm thời với danh mục không còn tồn tại. Không tự động xóa hoặc noindex mọi trang chỉ vì số lượng tồn kho tại một thời điểm bằng 0.

### Thông báo rỗng hữu ích

Trang có thể hiển thị:
- Không tìm thấy sản phẩm phù hợp.
- Bộ lọc đang áp dụng.
- Nút xóa một hoặc tất cả bộ lọc.
- Gợi ý mở rộng khoảng giá hoặc chọn thuộc tính khác.
- Liên kết về danh mục cha.
- Một số sản phẩm thay thế có liên quan.

Đây là trải nghiệm cho người dùng. Nó không đồng nghĩa trang phải được index.

## 9. Kiểm soát tổ hợp URL vô hạn và crawl trap

Crawl trap xuất hiện khi crawler có thể tiếp tục khám phá các URL mới mà không có điểm dừng thực tế hoặc các URL không mang lại giá trị tương xứng.

### Nguồn tạo URL vô hạn

- Khoảng giá tùy ý: min=1, min=2, min=3...
- Bộ lọc đa lựa chọn tạo tổ hợp mũ.
- Nhiều cách sắp xếp.
- Nhiều cách hiển thị số sản phẩm mỗi trang.
- Parameter tracking và session.
- Bộ lọc theo vị trí hoặc thời gian thực.
- Calendar, ngày tháng hoặc bộ lọc thời gian tùy ý.
- Search query tự do.
- Pagination không có giới hạn.
- Link từ trạng thái lọc này sang trạng thái khác theo mọi tổ hợp.

### Giới hạn không gian URL

- Chỉ cho phép các facet có giá trị từ taxonomy đã kiểm soát.
- Giới hạn số facet kết hợp trong UI nếu phù hợp.
- Chuẩn hóa parameter và thứ tự.
- Không tạo link crawlable tới mọi tổ hợp có thể.
- Không dùng URL mới cho trạng thái không làm thay đổi kết quả.
- Không cho phép khoảng giá tùy ý sinh hàng nghìn URL được liên kết.
- Giới hạn pagination theo số trang thực.
- Loại bỏ session và tracking parameter khỏi liên kết nội bộ.

### Tách trải nghiệm người dùng khỏi chính sách crawl

Người dùng có thể cần kết hợp nhiều bộ lọc để tìm đúng sản phẩm. Điều đó không có nghĩa tất cả tổ hợp phải được mở crawl hoặc index.

Có thể:
- Dùng form hoặc JavaScript để cập nhật trạng thái tương tác.
- Giữ URL chia sẻ được cho các trạng thái cần thiết.
- Chỉ tạo liên kết HTML tới các landing page được quản trị.
- Không phơi bày liên kết tới mọi tổ hợp trên toàn website.
- Cung cấp đường dẫn HTML tới các trang SEO quan trọng.

Không chặn toàn bộ JavaScript hoặc nội dung bộ lọc nếu điều đó làm hỏng trải nghiệm hoặc render. Mục tiêu là kiểm soát URL được khám phá, không phá chức năng mua sắm.

### Crawl budget và website quy mô lớn

Với website có hàng trăm nghìn hoặc hàng triệu URL, việc giảm crawl vào URL facet không cần thiết có thể giúp crawler tập trung vào sản phẩm, danh mục và landing page quan trọng. Tuy nhiên, crawl budget không phải lý do để tối ưu quá mức cho website nhỏ. Trước tiên hãy sửa cấu trúc URL, liên kết và trạng thái indexability.

## 10. Chọn canonical, noindex và robots.txt đúng trường hợp

Ba cơ chế này có mục đích khác nhau. Không dùng thay thế lẫn nhau.

### Canonical

Dùng khi có nhiều URL trùng hoặc rất tương tự và muốn chỉ ra URL đại diện. Crawler cần truy cập được trang để đọc canonical. Canonical thường phù hợp với:
- Parameter thứ tự khác nhau.
- Alias URL cùng nội dung.
- Biến thể URL không tạo giá trị nội dung riêng.
- Sort order khi nội dung chỉ thay đổi thứ tự và có URL chuẩn khác.

### Noindex

Dùng khi trang có thể được crawl nhưng không muốn xuất hiện trong chỉ mục. Ví dụ:
- Tổ hợp facet không có nhu cầu tìm kiếm riêng.
- Trạng thái lọc quá hẹp nhưng vẫn cần URL hoạt động.
- Trang kết quả tìm kiếm nội bộ không dành cho index.

Crawler phải truy cập được trang để đọc meta robots noindex hoặc X-Robots-Tag. Nếu robots.txt chặn URL, crawler không thể đọc chỉ thị noindex trong response.

### Robots.txt

Dùng để quản lý việc crawl các mẫu URL không cần thiết khi chiến lược đã xác định. Có thể cân nhắc chặn các pattern tạo crawl trap, nhưng cần:
- Kiểm tra URL quan trọng có bị chặn nhầm không.
- Hiểu robots.txt không phải công cụ deindex.
- Không chặn URL đang cần crawler đọc canonical hoặc noindex.
- Kiểm tra nhiều thứ tự parameter.
- Kiểm tra rule trên đúng host và protocol.
- Theo dõi URL-only indexing nếu URL bị chặn nhưng vẫn được biết tới.

### Ma trận lựa chọn

| Mục tiêu | Canonical | Noindex | Robots.txt |
|---|---|---|---|
| Hợp nhất URL gần trùng | Phù hợp | Không phải lựa chọn chính | Không phù hợp nếu cần đọc canonical |
| Giữ trang hoạt động nhưng loại khỏi index | Không nhất thiết | Phù hợp | Không dùng nếu cần đọc noindex |
| Giảm crawl URL vô hạn đã xác định | Không đủ | Có thể tốn crawl để đọc | Có thể phù hợp sau khi đánh giá |
| Giữ landing page SEO | Self-canonical thường phù hợp | Không | Không chặn |
| Chặn tài nguyên riêng tư | Không | Không đủ bảo mật | Không phải bảo mật; dùng xác thực |

### Tránh tín hiệu mâu thuẫn

Không nên:
- Chặn URL bằng robots.txt nhưng kỳ vọng Google đọc noindex.
- Đặt noindex trên trang rồi canonical sang một trang khác như hai tín hiệu thay thế.
- Canonical về URL đang redirect hoặc bị chặn.
- Internal link tới URL noindex trong khi có URL đích indexable tương đương.
- Đưa URL noindex hoặc redirect vào XML sitemap.

Hãy chọn một mục tiêu rõ cho từng nhóm URL và triển khai nhất quán.

## 11. Xử lý sort, view mode và tham số không làm đổi tập sản phẩm

Các tham số sắp xếp và hiển thị thường tạo URL mới nhưng không tạo nhu cầu tìm kiếm mới.

### Sort order

Ví dụ:
- sort=price-asc.
- sort=price-desc.
- sort=newest.
- sort=popular.

Nếu chỉ thay đổi thứ tự cùng một tập sản phẩm, đây thường là trạng thái giao diện chứ không phải landing page SEO. Có thể canonical về URL danh mục hoặc facet chuẩn không có sort, hoặc dùng cách quản lý URL khác phù hợp.

### View mode

Ví dụ:
- view=grid.
- view=list.
- layout=compact.

Nếu chỉ thay đổi cách trình bày, không tạo nội dung riêng. Không nên cho các URL này vào sitemap hoặc index.

### Số sản phẩm mỗi trang

Ví dụ:
- limit=24.
- limit=48.
- per_page=100.

Thay đổi số lượng hiển thị có thể tạo URL với nội dung chồng lặp. Cần xác định một quy tắc pagination và canonical nhất quán. Không để limit tùy ý tạo nhiều phiên bản gần giống.

### Tracking parameter

Ví dụ:
- utm_source.
- utm_campaign.
- gclid.
- ref.

Các tham số theo dõi thường không làm thay đổi nội dung trang. Liên kết nội bộ nên dùng URL sạch; canonical có thể bỏ tham số tracking nếu nội dung giống nhau. Không cần đưa các URL tracking vào sitemap.

## 12. Pagination kết hợp với facet

Pagination giúp người dùng và crawler tiếp cận sản phẩm ở các trang sâu. Khi kết hợp với facet, số URL tăng nhanh hơn.

### Phân biệt trang 1 và trang 2

Ví dụ:
- /may-loc-khong-khi/brand-a/
- /may-loc-khong-khi/brand-a/?page=2

Hai trang có tập sản phẩm khác nhau. Không nên mặc định canonical trang 2 về trang 1 nếu trang 2 chứa sản phẩm riêng và cần được crawler khám phá. Mỗi trang phân trang cần URL ổn định, liên kết tới trang kế tiếp và nội dung thực sự khác.

Google không còn sử dụng rel=prev/next như tín hiệu lập chỉ mục. Cần xây dựng liên kết HTML và cấu trúc phân trang rõ ràng.

### Pagination của facet không được phép index

Nếu facet chỉ là trạng thái lọc không indexable, pagination của nó cũng không nên vô tình trở thành landing page. Cần thống nhất canonical/noindex hoặc crawl control cho toàn bộ nhóm URL.

### Không tạo trang pagination vô hạn

- Chỉ liên kết tới trang tiếp theo tồn tại.
- Không tạo page=999999 nếu không có dữ liệu.
- Trang ngoài phạm vi trả trạng thái phù hợp.
- Không tạo URL pagination mới khi danh sách không đổi.
- Giữ liên kết sản phẩm có thể crawl.

### Infinite scroll

Nếu giao diện dùng infinite scroll:
- Cung cấp URL phân trang riêng.
- Mỗi phần nội dung có thể truy cập bằng URL ổn định.
- Có liên kết HTML tới trang tiếp theo khi phù hợp.
- Đảm bảo crawler không phải mô phỏng cuộn vô hạn để khám phá toàn bộ sản phẩm.

## 13. Tổ chức liên kết nội bộ cho landing page facet

Landing page có thể được index nhưng vẫn khó cạnh tranh nếu không có liên kết nội bộ rõ ràng.

### Liên kết từ danh mục cha

Từ danh mục chính, liên kết tới một số facet có giá trị:
- Máy lọc không khí HEPA.
- Máy lọc không khí cho phòng ngủ.
- Máy lọc không khí thương hiệu A.

Chỉ hiển thị các trang được quản trị và có ích. Không cần đưa toàn bộ tổ hợp bộ lọc vào một khối link.

### Breadcrumb

Ví dụ:

~~~text
Trang chủ > Điện gia dụng > Máy lọc không khí > Máy lọc không khí HEPA
~~~

Breadcrumb giúp người dùng hiểu vị trí và cung cấp liên kết phân cấp. Cấu trúc cần phản ánh kiến trúc thực, không tạo breadcrumb giả chỉ để thêm keyword.

### Liên kết từ nội dung hướng dẫn

Một bài viết về chọn máy lọc cho phòng ngủ có thể liên kết tới landing page máy lọc không khí cho phòng ngủ nếu đó là đích phù hợp. Anchor text cần mô tả trang đích tự nhiên.

### Không tạo footer link tới hàng nghìn tổ hợp

Footer hoặc block liên kết không nên liệt kê mọi thương hiệu, màu, kích thước và khoảng giá kết hợp. Chọn các trang quan trọng, giữ cấu trúc gọn và tránh làm loãng điều hướng.

### Liên kết phải dùng URL chuẩn

Mọi internal link tới landing page nên dùng URL chuẩn hóa, không dùng:
- Parameter tracking.
- Thứ tự query ngẫu nhiên.
- Alias cũ.
- URL redirect.
- URL noindex.
- URL sort hoặc view mode.

## 14. Tạo nội dung riêng cho landing page facet

Landing page facet không nên chỉ là danh sách sản phẩm với một H1 thay đổi theo filter. Nội dung cần giúp người dùng hiểu nhóm sản phẩm và chọn đúng.

### Những thành phần có thể hữu ích

- H1 mô tả chính xác nhóm sản phẩm.
- Mô tả ngắn về đặc điểm của nhóm.
- Danh sách sản phẩm phù hợp.
- Bộ lọc bổ sung.
- Thông tin lựa chọn hoặc so sánh.
- Câu hỏi thường gặp nếu thực sự có giá trị.
- Liên kết tới hướng dẫn hoặc danh mục liên quan.
- Thông tin giá, tồn kho và vận chuyển chính xác.

### Không tạo nội dung tự động chỉ thay tên facet

Ví dụ nội dung mỏng:

“Đây là các sản phẩm máy lọc không khí HEPA tốt nhất. Hãy chọn sản phẩm phù hợp.”

Nếu hàng trăm trang dùng cùng đoạn văn và chỉ thay “HEPA” bằng “màu trắng”, chúng không tạo khác biệt có ý nghĩa.

Nội dung nên phản ánh thực tế:
- HEPA có ý nghĩa gì trong nhóm sản phẩm?
- Người mua cần so sánh thông số nào?
- Nhóm này phù hợp nhu cầu nào?
- Có giới hạn hoặc lưu ý gì?
- Những sản phẩm nào đang có sẵn?

Không bịa tuyên bố kỹ thuật hoặc công dụng để làm trang có vẻ chuyên sâu.

### Nội dung động theo tập sản phẩm

Có thể tạo một phần nội dung từ dữ liệu có cấu trúc, nhưng cần kiểm soát chất lượng. Ví dụ:
- Số sản phẩm phù hợp.
- Khoảng giá hiện tại.
- Thương hiệu có mặt.
- Đặc điểm chung của nhóm.
- Ngày cập nhật tồn kho.

Không dùng dữ liệu động để tạo hàng loạt câu vô nghĩa hoặc thay đổi liên tục mà không có ích cho người dùng.

## 15. Quản lý facet thay đổi theo tồn kho và mùa vụ

Một landing page có thể có nhu cầu tìm kiếm ổn định nhưng tập sản phẩm thay đổi. Cần có chính sách rõ cho trạng thái sản phẩm và tính mùa vụ.

### Tồn kho tạm thời

Nếu nhóm sản phẩm tạm hết hàng:
- Giữ trang nếu có khả năng bổ sung và nhu cầu còn.
- Hiển thị trạng thái rõ.
- Gợi ý sản phẩm thay thế.
- Không khai báo còn hàng sai.
- Theo dõi thời gian hết hàng.
- Cập nhật lại khi sản phẩm về.

### Sản phẩm ngừng kinh doanh

Nếu một sản phẩm bị ngừng bán:
- Gỡ khỏi danh sách sản phẩm đang bán.
- Có thể giữ trang sản phẩm nếu có giá trị lịch sử hoặc hỗ trợ người dùng.
- Liên kết tới model thay thế thực sự phù hợp.
- Nếu toàn bộ facet không còn sản phẩm và không có nhu cầu duy trì, đánh giá redirect hoặc 404/410.
- Không redirect mọi trang hết hàng về trang chủ.

### Landing page theo mùa

Ví dụ “máy sưởi mùa đông” hoặc “quạt điều hòa mùa hè”:
- Xem xét nhu cầu lặp lại theo mùa.
- Có thể giữ URL ổn định qua các mùa.
- Khi hết mùa, cập nhật nội dung và tình trạng sản phẩm.
- Không tạo URL mới cho từng tháng nếu không có lý do.
- Nếu trang không có giá trị ngoài mùa, cân nhắc chiến lược nội dung và index phù hợp.

### Tránh biến động indexability quá thường xuyên

Không nên tự động noindex/index mỗi ngày chỉ vì số lượng sản phẩm dao động nhỏ. Xác định ngưỡng và thời gian ổn định, có cơ chế rà soát và tránh thay đổi liên tục gây tín hiệu không nhất quán.

## 16. Đo lường hiệu quả của landing page facet

Facet SEO cần được đo bằng cả chỉ số tìm kiếm và kết quả thương mại.

### Chỉ số tìm kiếm

- Impressions theo URL và truy vấn.
- Clicks và CTR.
- Vị trí trung bình.
- Số landing page facet có impression.
- Tỷ lệ URL được index trong nhóm được phép.
- Truy vấn mới hoặc truy vấn dài.
- Search appearance nếu có.

### Chỉ số thương mại

- Sessions từ organic.
- Product clicks.
- Add-to-cart.
- Conversion rate.
- Revenue.
- Average order value.
- Tỷ lệ không có kết quả.
- Tỷ lệ thoát hoặc tương tác thấp.
- Tỷ lệ người dùng xóa bộ lọc hoặc đổi facet.

### Chỉ số crawl và chất lượng URL

- Số URL facet được crawler yêu cầu.
- Tỷ lệ request tới URL không indexable.
- Số URL rỗng, trùng hoặc lỗi.
- Tỷ lệ redirect và canonical consolidation.
- Số URL tham số không được quản trị.
- Crawl hits trên landing page quan trọng.
- Số trang trong sitemap có trạng thái lỗi.

### Đặt KPI theo mục tiêu

Ví dụ:
- Tăng organic clicks cho nhóm landing page thương hiệu.
- Tăng conversion từ nhóm facet có ý định mua rõ.
- Giảm crawl request vào sort, tracking và tổ hợp rỗng.
- Tăng tỷ lệ landing page được index trong allowlist.
- Giảm số URL gần trùng được khám phá.

Không dùng số lượng URL index như mục tiêu độc lập. Chỉ số này cần đi cùng chất lượng traffic và chuyển đổi.

## 17. Ví dụ thực hành: danh mục máy lọc không khí

Giả sử danh mục có các facet:
- Thương hiệu: A, B, C, D.
- Phòng sử dụng: phòng ngủ, phòng khách, văn phòng.
- Công nghệ lọc: HEPA, than hoạt tính, ion.
- Giá: nhiều khoảng.
- Tình trạng: còn hàng, đặt trước.
- Sắp xếp: giá, mới nhất, phổ biến.

### Chọn landing page

Sau khi nghiên cứu truy vấn và kiểm tra danh mục, nhóm có thể quyết định:
- Máy lọc không khí thương hiệu A: có nhu cầu rõ và nhiều sản phẩm.
- Máy lọc không khí HEPA: có ý định tìm kiếm cụ thể.
- Máy lọc không khí cho phòng ngủ: có ngữ cảnh sử dụng rõ.
- Thương hiệu A + HEPA: chỉ mở nếu có tập sản phẩm và nhu cầu riêng đủ tốt.

Không mở tất cả các tổ hợp màu, giá, tình trạng và sort.

### Ma trận URL

| URL | Mục tiêu | Indexability dự kiến |
|---|---|---|
| /may-loc-khong-khi/ | Danh mục chính | Index |
| /may-loc-khong-khi/brand-a/ | Landing page thương hiệu | Index nếu đạt tiêu chí |
| /may-loc-khong-khi/loc-hepa/ | Landing page công nghệ | Index nếu đạt tiêu chí |
| /may-loc-khong-khi/cho-phong-ngu/ | Landing page nhu cầu | Index nếu đạt tiêu chí |
| ?brand=a&color=white | Bộ lọc tương tác | Không index nếu không có intent riêng |
| ?sort=price-asc | Sắp xếp | Canonical về URL danh mục/facet chuẩn phù hợp |
| ?brand=unknown | Giá trị không hợp lệ | Chuẩn hóa hoặc 404 |
| ?brand=a&color=rare | Không có sản phẩm | Không index; hiển thị trạng thái rỗng hữu ích |
| ?min_price=1&max_price=2 | Khoảng giá tùy ý | Không mở crawl/index tự động |

### Quy tắc vận hành

- Landing page được quản trị bằng allowlist.
- Internal link từ danh mục và nội dung liên quan.
- URL chuẩn dùng path ổn định.
- Query parameter chỉ dùng cho filter UI không được chọn.
- Sort và view mode không tạo trang indexable.
- Tổ hợp rỗng không được đưa vào sitemap.
- Sitemap chỉ chứa URL canonical, indexable và trả 200.
- Theo dõi crawl log và Search Console định kỳ.

## 18. Quy trình audit và triển khai facet SEO

**Bước 1: Lập danh sách facet**

Thu thập toàn bộ facet, giá trị, kiểu đơn/đa lựa chọn, sort, pagination và parameter phát sinh từ UI.

**Bước 2: Đo không gian URL**

Ước tính số tổ hợp, xác định facet có cardinality cao, khoảng giá tùy ý, parameter tracking và các đường dẫn có thể tạo URL vô hạn.

**Bước 3: Nghiên cứu nhu cầu**

Phân tích keyword, SERP, Search Console, intent, sản phẩm và giá trị thương mại. Chọn các facet có khả năng trở thành landing page.

**Bước 4: Xây allowlist**

Ghi rõ tổ hợp được phép, URL chuẩn, title, H1, nội dung, owner và điều kiện duy trì.

**Bước 5: Chuẩn hóa URL**

Thiết lập mapping giá trị, thứ tự parameter, loại bỏ mặc định, tracking và alias. Chọn path cho landing page quản trị khi phù hợp.

**Bước 6: Xác định chính sách index**

Chọn self-canonical, canonical, noindex, robots hoặc status code theo mục tiêu từng nhóm. Không tạo tín hiệu mâu thuẫn.

**Bước 7: Xử lý empty và duplicate**

Phân biệt giá trị không hợp lệ, tổ hợp rỗng tạm thời, trang ngừng tồn tại và URL tương đương. Xử lý bằng normalize, redirect, canonical hoặc status phù hợp.

**Bước 8: Kiểm soát crawl**

Không tạo link tới mọi tổ hợp. Giới hạn URL range, sort, tracking và pagination. Giữ đường crawl tới landing page quan trọng.

**Bước 9: Hoàn thiện nội dung và internal link**

Tạo nội dung khác biệt có ích, breadcrumb, liên kết từ danh mục cha và các bài hướng dẫn liên quan.

**Bước 10: Kiểm tra sitemap và triển khai**

Chỉ đưa URL canonical, indexable và trả 200 vào sitemap. Test template trên nhóm URL đại diện trước khi mở rộng.

**Bước 11: Theo dõi sau triển khai**

Dùng crawl, log, URL Inspection, Page indexing và Performance report để đánh giá index, crawl, traffic và conversion.

~~~mermaid
flowchart TD
    A["Liệt kê facet và parameter"] --> B["Ước tính số tổ hợp và crawl space"]
    B --> C["Nghiên cứu nhu cầu và intent"]
    C --> D{"Facet có giá trị landing page?"}
    D -- "Có" --> E["Đưa vào allowlist và tạo URL chuẩn"]
    D -- "Không" --> F["Giữ là trạng thái lọc tương tác"]
    E --> G["Tạo nội dung và internal links"]
    F --> H["Chuẩn hóa, canonical/noindex/robots theo nhóm"]
    G --> I["Kiểm tra crawl, index và sitemap"]
    H --> I
    I --> J["Theo dõi log, Search Console và conversion"]
~~~

## 19. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Cho index mọi tổ hợp facet | URL bùng nổ, nhiều trang mỏng | Dùng allowlist có chủ đích |
| Chỉ chọn facet dựa vào volume | Landing page không có sản phẩm hoặc không đúng intent | Kết hợp demand, SERP, inventory và conversion |
| Canonical mọi facet về danh mục gốc | Mất tín hiệu trang facet có giá trị riêng | Chỉ canonical khi nội dung tương đương |
| Dùng noindex nhưng robots chặn URL | Crawler không đọc được noindex | Cho phép crawl nếu cần đọc chỉ thị |
| Dùng robots.txt để deindex | URL có thể vẫn xuất hiện dạng URL-only | Phân biệt crawl control và index control |
| Tạo URL theo mọi thứ tự parameter | Nhiều URL cùng nội dung | Chuẩn hóa và redirect/canonical |
| Không chuẩn hóa alias facet | Tạo nhiều trang trùng | Mapping về taxonomy chuẩn |
| Index trang không có sản phẩm | Landing page kém hữu ích, có thể soft 404 | Phân loại empty và loại khỏi index |
| Xóa trang ngay khi hết hàng tạm thời | Mất URL và tín hiệu tích lũy | Xét vòng đời và khả năng bổ sung |
| Trả 200 cho URL không hợp lệ | Tạo soft 404 hoặc trang vô nghĩa | Normalize hoặc trả status phù hợp |
| Index sort và view mode | URL trùng, không có intent riêng | Canonical/noindex hoặc không tạo link crawl |
| Canonical page 2 về page 1 | Cản trở khám phá sản phẩm trang sâu | URL pagination riêng và canonical phù hợp |
| Tạo link tới mọi tổ hợp trong sidebar | Crawl trap và điều hướng rối | Chỉ liên kết landing page được chọn |
| Sitemap chứa URL noindex/redirect | Tín hiệu sitemap mâu thuẫn | Chỉ gửi URL canonical, indexable, 200 |
| Nội dung facet chỉ thay tên | Trang hàng loạt thiếu giá trị | Nội dung dựa trên đặc điểm thật |
| Dùng khoảng giá tùy ý thành URL crawlable | Gần như vô hạn URL | Giới hạn giá trị hoặc không phơi bày link |
| Không kiểm tra crawl log | Không biết crawler đang tiêu tốn vào đâu | Phân tích log theo pattern URL |
| Không có owner cho landing page | Trang lỗi thời khi taxonomy thay đổi | Giao trách nhiệm và lịch rà soát |

## 20. Checklist nghiệm thu kiến trúc facet

### Chiến lược landing page

- [ ] Đã lập danh sách facet và giá trị.
- [ ] Đã xác định facet đơn và đa lựa chọn.
- [ ] Đã phân tích nhu cầu tìm kiếm và SERP.
- [ ] Đã kiểm tra tập sản phẩm và độ ổn định.
- [ ] Đã chọn landing page theo allowlist.
- [ ] Mỗi landing page có intent rõ.
- [ ] Không mở index chỉ vì facet có trong UI.
- [ ] Có người chịu trách nhiệm cập nhật.

### URL và chuẩn hóa

- [ ] URL landing page ổn định và dễ đọc.
- [ ] Parameter được chuẩn hóa thứ tự.
- [ ] Alias được ánh xạ về giá trị chuẩn.
- [ ] Parameter rỗng và mặc định được xử lý.
- [ ] Tracking và session không nằm trong URL chuẩn.
- [ ] Sort và view mode không tạo landing page.
- [ ] URL không hợp lệ được normalize hoặc trả status phù hợp.
- [ ] Không có URL vô hạn do khoảng giá hoặc filter tự do.

### Canonical và indexability

- [ ] Landing page có self-canonical khi phù hợp.
- [ ] Canonical chỉ hợp nhất trang trùng hoặc rất tương tự.
- [ ] Không canonical facet có intent riêng về danh mục cha một cách máy móc.
- [ ] Noindex được crawler đọc nếu cần.
- [ ] Robots.txt chỉ chặn pattern đã đánh giá.
- [ ] Không có tín hiệu canonical/noindex/robots mâu thuẫn.
- [ ] Trang rỗng không được index tự động.
- [ ] Trang hết hàng được xử lý theo vòng đời thực tế.
- [ ] Trang không tồn tại trả status phù hợp.

### Crawl và liên kết

- [ ] Không tạo liên kết tới mọi tổ hợp.
- [ ] Landing page quan trọng có internal link.
- [ ] Breadcrumb phản ánh kiến trúc thật.
- [ ] Link dùng URL chuẩn.
- [ ] Pagination có URL và link ổn định.
- [ ] Infinite scroll có đường dẫn phân trang có thể crawl.
- [ ] Không có crawl trap do sort, filter hoặc tracking.

### Nội dung và sitemap

- [ ] Title và H1 phản ánh intent.
- [ ] Nội dung có giá trị khác biệt.
- [ ] Danh sách sản phẩm phù hợp với facet.
- [ ] Dữ liệu giá và tồn kho chính xác.
- [ ] Trang rỗng có hướng dẫn hữu ích cho người dùng.
- [ ] Sitemap chỉ chứa URL canonical, indexable và trả 200.
- [ ] URL redirect, noindex, rỗng hoặc trùng không nằm trong sitemap.

### Theo dõi và bảo trì

- [ ] Có báo cáo số URL theo từng nhóm facet.
- [ ] Theo dõi request crawler theo pattern.
- [ ] Theo dõi Page indexing và URL Inspection.
- [ ] Theo dõi impressions, clicks, CTR và conversion.
- [ ] Theo dõi tỷ lệ kết quả rỗng.
- [ ] Có cảnh báo khi số URL facet tăng bất thường.
- [ ] Có lịch rà soát landing page và taxonomy.
- [ ] Kiểm tra lại sau thay đổi bộ lọc, CMS hoặc URL routing.

## Kết luận

Facet navigation cần phục vụ hai nhu cầu khác nhau: giúp người mua lọc sản phẩm linh hoạt và giúp công cụ tìm kiếm khám phá một tập landing page có giá trị. Hãy chọn một số facet hoặc tổ hợp có nhu cầu tìm kiếm, sản phẩm đủ phù hợp và nội dung hữu ích để đưa vào allowlist. Những trạng thái còn lại có thể tiếp tục hoạt động cho người dùng nhưng không cần trở thành trang indexable.

Kiến trúc tốt cần chuẩn hóa URL, xử lý alias và thứ tự parameter, phân biệt canonical với noindex và robots.txt, kiểm soát sort cùng pagination, phân loại kết quả rỗng theo vòng đời sản phẩm và tránh tạo link tới mọi tổ hợp. Sitemap và internal link chỉ nên ưu tiên URL chuẩn có thể index. Cuối cùng, theo dõi crawl log, Search Console, traffic và chuyển đổi để biết crawler đang truy cập URL nào và landing page facet có thực sự tạo giá trị hay không. Không có một quy tắc index chung cho mọi bộ lọc; quyết định phải dựa trên intent, dữ liệu sản phẩm, cấu trúc URL và khả năng duy trì của website.
