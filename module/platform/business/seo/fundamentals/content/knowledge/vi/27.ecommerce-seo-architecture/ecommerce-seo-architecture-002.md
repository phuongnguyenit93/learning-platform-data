# Thiết kế trang danh mục và trang sản phẩm đáp ứng ý định mua

Trong website thương mại điện tử, trang danh mục và trang sản phẩm là hai điểm đến quan trọng nhưng phục vụ những nhu cầu khác nhau. Người tìm một nhóm sản phẩm thường muốn khám phá, lọc và so sánh lựa chọn; người tìm một model cụ thể thường cần xác nhận thông số, giá, phiên bản, tồn kho, giao hàng và điều kiện mua. Nếu hai loại trang không được thiết kế theo đúng nhu cầu, website có thể có nhiều URL nhưng vẫn thiếu trang phù hợp để trả lời truy vấn.

Trang danh mục cần giúp người mua thu hẹp lựa chọn và tìm thấy sản phẩm. Trang sản phẩm cần cung cấp đủ thông tin để người mua đánh giá một mặt hàng cụ thể và quyết định hành động. Hai loại trang phải liên kết với nhau bằng cấu trúc điều hướng rõ ràng, URL ổn định và nội dung nhất quán. Google cũng cần có thể khám phá sản phẩm qua các liên kết HTML, thay vì chỉ dựa vào hộp tìm kiếm nội bộ hoặc thao tác JavaScript.

Bài học này trình bày cách phân loại ý định mua, ánh xạ truy vấn vào trang danh mục hoặc trang sản phẩm, xây dựng taxonomy, thiết kế bộ lọc, quản lý URL và pagination, tổ chức nội dung trang sản phẩm, xử lý biến thể, giá và tồn kho, triển khai Product structured data, rồi đo lường hiệu quả tìm kiếm và chuyển đổi. Mục tiêu là tạo một kiến trúc vừa thuận tiện cho người mua vừa dễ crawl, index và duy trì khi danh mục hàng hóa thay đổi.

## 1. Hiểu ý định mua trong tìm kiếm thương mại điện tử

Ý định mua thể hiện mức độ cụ thể và mục đích của người tìm kiếm. Không phải mọi truy vấn có tên sản phẩm đều có cùng nhu cầu. Một người tìm “máy lọc nước” có thể đang khám phá thị trường; người tìm “máy lọc nước RO dưới 5 triệu” đã có tiêu chí; người tìm một mã model cụ thể có thể đang so sánh giá hoặc chuẩn bị mua.

### Các giai đoạn phổ biến

| Giai đoạn | Ví dụ truy vấn | Nhu cầu chính | Trang phù hợp |
|---|---|---|---|
| Khám phá | máy lọc nước | Hiểu nhóm sản phẩm và lựa chọn | Trang danh mục |
| Xác định tiêu chí | máy lọc nước RO gia đình | Thu hẹp theo công nghệ hoặc mục đích | Danh mục con hoặc landing page lọc có giá trị |
| So sánh | máy lọc nước RO 8 lõi dưới 5 triệu | So sánh các lựa chọn theo tiêu chí | Trang danh mục/landing page chọn lọc |
| Đánh giá sản phẩm | đánh giá máy lọc nước Model A | Xác minh một sản phẩm cụ thể | Trang sản phẩm hoặc bài đánh giá biên tập |
| Giao dịch | mua máy lọc nước Model A | Kiểm tra giá, tồn kho và mua | Trang sản phẩm |
| Điều hướng thương hiệu | cửa hàng thương hiệu X máy lọc nước | Tìm sản phẩm của thương hiệu cụ thể | Trang thương hiệu hoặc danh mục thương hiệu |

Các giai đoạn có thể chồng lấn. Một người có thể tìm “máy lọc nước RO Model A giá” và mong đợi trang sản phẩm; một truy vấn “máy lọc nước RO loại nào tốt” có thể phù hợp với bài tư vấn hoặc trang danh mục có nội dung so sánh. Hãy xem kết quả tìm kiếm hiện tại, ngôn ngữ truy vấn, dữ liệu Search Console và hành vi khách hàng để quyết định.

### Phân biệt truy vấn danh mục và truy vấn sản phẩm

- Truy vấn danh mục thường mô tả loại hàng, công dụng, phân khúc, thương hiệu hoặc thuộc tính rộng.
- Truy vấn sản phẩm thường có tên model, mã sản phẩm, dung lượng, kích thước, màu sắc hoặc cấu hình cụ thể.
- Truy vấn so sánh thường chứa từ như “so sánh”, “loại nào”, “tốt nhất”, “khác nhau” hoặc nêu nhiều model.
- Truy vấn giao dịch thường chứa “mua”, “giá”, “đặt hàng”, “còn hàng”, “giao nhanh” hoặc tên nhà bán.

Không nên chỉ dựa vào một từ như “giá” để quyết định loại trang. Truy vấn “giá máy lọc nước” có thể cần danh mục với khoảng giá; truy vấn “giá Model A” cần trang sản phẩm.

## 2. Phân vai rõ ràng giữa trang danh mục và trang sản phẩm

Hai trang có thể cùng nhắc đến một loại hàng nhưng phải có nhiệm vụ riêng.

| Tiêu chí | Trang danh mục | Trang sản phẩm |
|---|---|---|
| Đối tượng chính | Một nhóm sản phẩm | Một sản phẩm hoặc một nhóm biến thể của cùng sản phẩm |
| Câu hỏi người mua | Có những lựa chọn nào? Nên lọc theo tiêu chí nào? | Sản phẩm này có phù hợp không? Giá và điều kiện mua ra sao? |
| Nội dung trọng tâm | Giới thiệu nhóm hàng, bộ lọc, danh sách sản phẩm, hướng dẫn lựa chọn | Tên model, hình ảnh, thông số, giá, tồn kho, biến thể, giao hàng, đổi trả |
| Hành động chính | Lọc, sắp xếp, mở trang sản phẩm | Chọn biến thể, thêm giỏ, mua hoặc liên hệ |
| Truy vấn điển hình | máy lọc nước RO, laptop văn phòng | laptop Model X 16GB 512GB |
| Structured data | WebPage/CollectionPage và breadcrumb khi phù hợp | Product và Offer khi đáp ứng điều kiện |
| Rủi ro SEO | Trang mỏng, trùng lặp, URL lọc vô hạn | Nội dung nhà cung cấp trùng lặp, thiếu dữ liệu giá/tồn kho, biến thể không rõ |

### Không biến trang danh mục thành một trang sản phẩm lớn

Trang danh mục có thể giới thiệu tiêu chí lựa chọn, thương hiệu và nhóm sản phẩm, nhưng không nên dành toàn bộ nội dung cho một mặt hàng duy nhất. Nếu truy vấn tập trung vào model, hãy đưa người dùng đến trang sản phẩm có thông tin đầy đủ.

### Không biến trang sản phẩm thành trang danh mục thu nhỏ

Trang sản phẩm có thể gợi ý sản phẩm liên quan hoặc phụ kiện, nhưng nội dung chính phải tập trung vào mặt hàng đang được xem. Nếu trang liệt kê nhiều sản phẩm khác nhau mà không có một sản phẩm chính, đó là trang danh mục hoặc trang bộ sưu tập.

## 3. Ánh xạ từ khóa và truy vấn vào đúng loại trang

Ánh xạ truy vấn giúp giảm cạnh tranh nội bộ giữa các URL và xác định trang nào cần được xây dựng hoặc cải thiện.

### Quy trình ánh xạ

1. Thu thập truy vấn từ Search Console, công cụ nghiên cứu từ khóa, tìm kiếm nội bộ và dữ liệu bán hàng.
2. Gom truy vấn theo chủ thể, thuộc tính, thương hiệu, model và mục đích.
3. Xác định kết quả tìm kiếm thường ưu tiên danh mục, sản phẩm, bài tư vấn hay trang thương hiệu.
4. Chọn một URL chính cho mỗi cụm ý định.
5. Ghi rõ các truy vấn phụ và nội dung cần có trên URL đó.
6. Kiểm tra các URL hiện tại có trùng ý định hoặc cạnh tranh với nhau không.

### Ví dụ ánh xạ

| Cụm truy vấn | Trang chính | Nội dung cần đáp ứng |
|---|---|---|
| máy lọc nước | /may-loc-nuoc/ | Các loại máy, bộ lọc, thương hiệu và tiêu chí chọn |
| máy lọc nước RO | /may-loc-nuoc/ro/ | Công nghệ RO, lựa chọn theo nhu cầu và sản phẩm RO |
| máy lọc nước RO dưới 5 triệu | Landing page có lựa chọn và nội dung riêng nếu có nhu cầu tìm kiếm | Danh sách thực sự phù hợp, giá cập nhật và tiêu chí chọn |
| máy lọc nước Model A | /may-loc-nuoc/model-a/ | Thông số, ảnh, giá, tồn kho, bảo hành và giao hàng |
| Model A có tốt không | Trang sản phẩm hoặc bài đánh giá độc lập tùy ý định | Ưu nhược điểm, điều kiện sử dụng và bằng chứng đánh giá |
| lõi lọc thay thế Model A | Trang phụ kiện tương thích | Mã lõi, model tương thích và hướng dẫn thay |

### Khi nào cần landing page cho một bộ lọc?

Chỉ tạo URL có thể index cho một tổ hợp lọc khi tổ hợp đó:

- Có nhu cầu tìm kiếm đủ rõ.
- Đại diện một nhóm sản phẩm có ý nghĩa.
- Có danh sách sản phẩm ổn định và đủ lựa chọn.
- Có nội dung hoặc cách tuyển chọn riêng hữu ích.
- Có thể duy trì khi sản phẩm hết hàng hoặc thay đổi.

Không tạo hàng nghìn landing page chỉ vì bộ lọc cho phép kết hợp màu, kích thước, giá và thương hiệu. Một tổ hợp không có nhu cầu hoặc không có sản phẩm phù hợp thường không cần một URL tìm kiếm riêng.

## 4. Xây dựng taxonomy và cấu trúc danh mục

Taxonomy là hệ thống phân loại sản phẩm. Một taxonomy tốt phản ánh cách người mua suy nghĩ và cách doanh nghiệp quản lý hàng hóa.

### Các chiều phân loại thường gặp

- Loại sản phẩm: điện thoại, laptop, máy lọc nước.
- Công dụng: học tập, văn phòng, gia đình, chuyên nghiệp.
- Công nghệ hoặc cấu tạo: OLED, IPS, RO, ion kiềm.
- Thương hiệu: Brand A, Brand B.
- Phân khúc: phổ thông, trung cấp, cao cấp.
- Đối tượng sử dụng: trẻ em, người lớn, doanh nghiệp.
- Thuộc tính kỹ thuật: dung lượng, kích thước, công suất, vật liệu.

Không phải chiều nào cũng cần trở thành cấp danh mục. Những thuộc tính có quá nhiều giá trị hoặc thay đổi thường xuyên thường phù hợp với bộ lọc hơn.

### Cấu trúc phân cấp mẫu

~~~text
Trang chủ
└── Thiết bị gia dụng
    └── Máy lọc nước
        ├── Máy lọc nước RO
        ├── Máy lọc nước Nano
        └── Máy lọc nước để bàn
            ├── Trang sản phẩm Model A
            └── Trang sản phẩm Model B
~~~

### Tiêu chí tạo danh mục con

Tạo danh mục con khi có sự khác biệt thực sự về:

- Nhu cầu hoặc mục đích mua.
- Tập sản phẩm.
- Thuộc tính lựa chọn.
- Nội dung tư vấn.
- Truy vấn tìm kiếm.

Nếu hai danh mục chỉ khác một giá trị lọc nhưng có cùng sản phẩm và nội dung, có thể giữ một danh mục và dùng bộ lọc.

### Tránh taxonomy quá sâu

Nếu người mua phải đi qua nhiều cấp mới tìm được sản phẩm, việc khám phá trở nên khó khăn. Hãy giới hạn số cấp cần thiết, dùng menu và breadcrumb rõ ràng, đồng thời cung cấp liên kết trực tiếp đến danh mục quan trọng và sản phẩm chủ lực.

## 5. Thiết kế URL cho danh mục và sản phẩm

URL nên ngắn, mô tả được nội dung và ổn định. Google có thể sử dụng từ trong URL để hiểu trang, nhưng cấu trúc liên kết giữa các trang vẫn là tín hiệu quan trọng để nhận biết kiến trúc website.

### Mẫu URL tham khảo

~~~text
/may-loc-nuoc/
/may-loc-nuoc/ro/
/may-loc-nuoc/ro/model-a/
/may-loc-nuoc/ro/model-b/
~~~

Không bắt buộc URL sản phẩm phải lồng toàn bộ đường dẫn danh mục. Một sản phẩm có thể thuộc nhiều danh mục; nếu URL phụ thuộc vào danh mục được truy cập, cùng một sản phẩm có thể sinh ra nhiều URL khác nhau. Hãy chọn một URL chuẩn ổn định cho trang sản phẩm.

### Quy tắc URL

- Dùng một kiểu chữ thống nhất, thường là chữ thường.
- Dùng từ mô tả có ý nghĩa.
- Tránh ID ngẫu nhiên nếu có thể có slug ổn định.
- Không tạo nhiều URL cho cùng nội dung.
- Không dùng fragment để biểu diễn biến thể cần được crawl riêng.
- Tránh session ID, timestamp hoặc tham số theo phiên người dùng.
- Dùng cùng URL trong liên kết nội bộ, sitemap và canonical.
- Mỗi trang indexable cần canonical tự tham chiếu phù hợp.

### Query parameter

Nếu dùng query parameter, hãy đặt tên rõ:

~~~text
/laptop?color=black
/laptop?page=2
/may-loc-nuoc?brand=brand-a
~~~

Tránh các dạng khó diễn giải như ?2 hoặc ?black. Không lặp cùng một tham số nhiều lần nếu không có lý do kỹ thuật rõ ràng. URL cần ổn định để crawler có thể hiểu và truy cập lại.

## 6. Thiết kế trang danh mục theo hành trình khám phá

Trang danh mục cần trả lời nhanh ba câu hỏi:

1. Đây là nhóm sản phẩm nào?
2. Có những lựa chọn nào?
3. Người mua có thể thu hẹp danh sách bằng cách nào?

### Cấu trúc nội dung gợi ý

~~~text
Breadcrumb
H1: Máy lọc nước RO
Giới thiệu ngắn về nhóm sản phẩm
Liên kết danh mục con hoặc thương hiệu quan trọng
Bộ lọc và sắp xếp
Số lượng kết quả
Danh sách sản phẩm
Nội dung tư vấn chọn mua
FAQ hữu ích (nếu có câu hỏi thực tế)
Liên kết đến hướng dẫn, chính sách và danh mục liên quan
~~~

### Phần đầu trang

- Breadcrumb cho biết vị trí trong taxonomy.
- H1 mô tả chính xác danh mục.
- Đoạn giới thiệu ngắn giúp người dùng xác nhận họ đang ở đúng nhóm hàng.
- Liên kết đến danh mục con hoặc nhóm phổ biến nếu có ích.
- Bộ lọc cần dễ nhận diện, đặc biệt trên mobile.

Không đẩy toàn bộ danh sách sản phẩm xuống quá sâu chỉ để hiển thị một đoạn SEO dài. Người mua thường muốn nhìn lựa chọn sớm.

### Danh sách sản phẩm

Mỗi thẻ sản phẩm nên hiển thị thông tin giúp người mua sàng lọc:

- Ảnh đại diện đúng sản phẩm.
- Tên sản phẩm dễ nhận diện.
- Giá hiện tại và giá khuyến mại nếu có.
- Một hoặc hai thuộc tính phân biệt quan trọng.
- Tình trạng hàng hoặc thông tin giao hàng nếu hữu ích.
- Đánh giá thực tế nếu có.
- Liên kết đến trang sản phẩm.

Không cần đưa toàn bộ thông số kỹ thuật lên thẻ. Hãy giữ thẻ dễ quét và chuyển thông tin chi tiết sang trang sản phẩm.

### Nội dung hỗ trợ lựa chọn

Phần tư vấn danh mục nên giúp người mua chọn đúng nhóm, chẳng hạn:

- Khác biệt giữa công nghệ RO và Nano.
- Cách chọn dung tích hoặc công suất.
- Những tiêu chí cần so sánh.
- Khi nào nên chọn một phân khúc giá.
- Những phụ kiện hoặc chi phí cần tính đến.

Nội dung phải dựa trên kiến thức sản phẩm và câu hỏi thật, không chỉ lặp lại danh sách từ khóa.

## 7. Tổ chức bộ lọc và điều hướng theo thuộc tính

Bộ lọc giúp người mua giảm số lựa chọn theo tiêu chí. Chọn thuộc tính lọc dựa trên yếu tố ảnh hưởng thực sự đến quyết định mua.

### Các nhóm bộ lọc phổ biến

| Nhóm | Ví dụ |
|---|---|
| Thương hiệu | Brand A, Brand B |
| Giá | Dưới 2 triệu, 2–5 triệu, trên 5 triệu |
| Công nghệ | RO, Nano, UV |
| Kích thước | 13 inch, 14 inch, 15 inch |
| Màu sắc | Đen, bạc, trắng |
| Tình trạng | Mới, đã qua sử dụng, refurbished |
| Tính năng | Wi-Fi, chống nước, lọc nóng lạnh |
| Tồn kho | Còn hàng, đặt trước |

### Sắp xếp bộ lọc

Đặt tiêu chí quan trọng nhất với nhóm hàng ở vị trí dễ thấy. Ví dụ, laptop có thể ưu tiên giá, thương hiệu, RAM, CPU và kích thước màn hình; quần áo có thể ưu tiên kích thước, màu và chất liệu.

### Hiển thị trạng thái lọc

Người mua cần biết:

- Đang áp dụng bộ lọc nào.
- Có thể bỏ từng điều kiện hay xóa tất cả.
- Có bao nhiêu kết quả sau khi lọc.
- Có kết quả nào phù hợp hay không.
- URL hiện tại có thể chia sẻ hoặc quay lại hay không.

### Bộ lọc không thay thế taxonomy

Nếu “máy lọc nước RO” là một nhóm tìm kiếm lớn và có tập sản phẩm riêng, nên cân nhắc một danh mục con ổn định. Nếu “màu đen” chỉ là thuộc tính trong nhiều danh mục, nó thường phù hợp với filter hơn.

## 8. Quản lý faceted navigation và URL bộ lọc

Faceted navigation là điều hướng theo nhiều thuộc tính. Mỗi tổ hợp lọc có thể tạo một URL. Nếu có 10 thương hiệu, 8 khoảng giá, 6 màu và 5 tính năng, số tổ hợp có thể tăng rất nhanh.

### Rủi ro crawl

- Crawler truy cập nhiều URL gần như trùng lặp.
- Ngân sách crawl bị tiêu tốn vào tổ hợp ít giá trị.
- Máy chủ phải xử lý nhiều truy vấn và render không cần thiết.
- Google khó phát hiện sản phẩm mới hoặc URL quan trọng.
- Search Console có thể xuất hiện nhiều URL tham số không mong muốn.

### Chia URL bộ lọc thành ba nhóm

| Nhóm | Ví dụ | Chiến lược |
|---|---|---|
| Landing page có giá trị tìm kiếm | /laptop-gaming/ | URL ổn định, nội dung riêng, indexable |
| Bộ lọc phục vụ người dùng | /laptop?ram=16gb&color=black | Có thể giữ chức năng; thường không cần index |
| Sắp xếp hoặc trạng thái giao diện | /laptop?sort=price-asc | Tránh tạo URL indexable trùng nội dung |

### Quyết định có index một URL lọc không

Đánh giá:

1. Có nhu cầu tìm kiếm riêng không?
2. Danh sách sản phẩm có đủ ổn định và hữu ích không?
3. Trang có thể có tiêu đề, heading và nội dung riêng không?
4. Có khác biệt thực chất so với danh mục gốc không?
5. Có thể duy trì khi sản phẩm hết hàng hoặc thay đổi không?

Nếu không có lý do tìm kiếm rõ ràng, hãy giữ URL lọc phục vụ trải nghiệm người dùng và ngăn chúng tạo ra lượng URL index không cần thiết.

### Chọn cơ chế kiểm soát

Tùy kiến trúc, có thể:

- Dùng robots.txt để ngăn crawl các pattern tham số không cần thiết.
- Dùng fragment cho trạng thái giao diện không cần được Google crawl như URL riêng.
- Dùng canonical để hợp nhất các URL tương đương về URL chuẩn.
- Dùng noindex cho URL có thể crawl nhưng không muốn index.
- Hạn chế tạo liên kết crawlable đến tổ hợp không có giá trị.

Không coi các biện pháp này là có thể thay thế lẫn nhau. Robots.txt ngăn crawler tải trang nên Google không thể đọc canonical hoặc noindex nằm trong HTML của URL bị chặn. Nếu cần Google đọc chỉ thị noindex, URL phải được crawl. Canonical là tín hiệu hợp nhất, không phải lệnh chặn crawl tuyệt đối.

### Ví dụ robots.txt cho filter không cần crawl

~~~text
User-agent: Googlebot
Disallow: /*?*color=
Disallow: /*?*size=
Disallow: /*?*sort=
~~~

Đây chỉ là ví dụ minh họa. Trước khi áp dụng, hãy kiểm tra pattern thực tế, thứ tự tham số và các URL quan trọng có dùng cùng tên tham số hay không. Không chặn nhầm URL sản phẩm hoặc landing page cần crawl.

### URL lọc không có kết quả

Nếu một tổ hợp lọc không thể trả về kết quả hợp lệ, hãy trả mã HTTP 404 cho URL đó. Không trả trang danh mục rỗng với status 200 hoặc chuyển hướng mọi tổ hợp không có kết quả về một trang lỗi chung.

## 9. Sắp xếp, pagination, load more và infinite scroll

Danh mục lớn cần chia kết quả để trang không phải tải hàng trăm sản phẩm cùng lúc. Có thể dùng pagination, nút “Tải thêm” hoặc infinite scroll, nhưng phải bảo đảm crawler có thể khám phá các sản phẩm ở phần sau.

### Pagination

Mỗi trang phân trang cần URL riêng, ví dụ:

~~~text
/laptop/
/laptop?page=2
/laptop?page=3
~~~

Các trang cần liên kết tuần tự bằng thẻ anchor có href. Mỗi trang indexable trong chuỗi pagination nên có canonical riêng trỏ đến chính URL đó, không canonical tất cả về trang đầu.

### Load more và infinite scroll

Các mẫu này có thể cải thiện trải nghiệm nhưng thường phụ thuộc JavaScript. Googlebot không nhấp nút và không nhất thiết kích hoạt các hành động của người dùng. Hãy cung cấp các URL phân trang crawlable hoặc một cơ chế liên kết tương đương để sản phẩm phía sau vẫn được khám phá.

### Sắp xếp

Các URL như giá tăng dần, giá giảm dần, bán chạy hoặc mới nhất thường hiển thị cùng tập sản phẩm theo thứ tự khác nhau. Thông thường, không cần index từng biến thể sort. Hãy chọn một URL danh mục chuẩn và kiểm soát các URL sắp xếp.

### Không dùng fragment cho số trang

Không dùng /laptop/#page=2 làm URL phân trang. Google không sử dụng fragment để xác định trang nội dung riêng. Dùng path hoặc query parameter ổn định.

### Liên kết tuần tự

Trang 1 cần liên kết đến trang 2, trang 2 đến trang 3, v.v. Có thể liên kết từ các trang sâu về trang đầu để làm rõ điểm bắt đầu của tập danh mục. Google không còn dùng rel next và rel prev để nhận biết pagination, dù các liên kết đó có thể hữu ích cho hệ thống khác.

## 10. Thiết kế thẻ sản phẩm trong danh mục

Thẻ sản phẩm là điểm chuyển từ khám phá sang đánh giá chi tiết. Nó cần cung cấp đủ thông tin để người mua quyết định có mở trang sản phẩm hay không.

### Thành phần đề xuất

- Ảnh chính đúng sản phẩm.
- Tên sản phẩm rõ ràng.
- Giá hiện tại.
- Giá gốc nếu thực sự có chương trình giảm giá.
- Một hoặc hai thuộc tính phân biệt.
- Tình trạng còn hàng hoặc đặt trước nếu quan trọng.
- Điểm đánh giá và số lượng đánh giá thật.
- Liên kết sản phẩm bằng anchor có href.

### Tên sản phẩm trong thẻ

Tên nên dễ quét và phân biệt model. Ví dụ:

Máy lọc nước RO Model A, 8 lõi, nóng lạnh

Tránh tên quá dài chứa nhiều từ khóa không cần thiết. Thông tin như bảo hành, công suất và kích thước có thể hiển thị trong các nhãn hoặc phần thông số ngắn.

### Liên kết sản phẩm

~~~html
<a href="/may-loc-nuoc/ro/model-a/">
  Máy lọc nước RO Model A
</a>
~~~

Không chỉ dùng sự kiện click trên div hoặc button để chuyển trang. Anchor có href giúp crawler, trình đọc màn hình và người dùng mở liên kết trong tab mới dễ dàng hơn.

### Không nhồi từ khóa trong thẻ

Mỗi sản phẩm nên có tên và mô tả ngắn tự nhiên. Không lặp “mua giá rẻ chính hãng tốt nhất” trong mọi thẻ sản phẩm. Thông tin cần giúp phân biệt lựa chọn, không phải làm thẻ dài hơn.

## 11. Thiết kế trang sản phẩm theo quyết định mua

Trang sản phẩm cần giảm sự không chắc chắn. Người mua nên có thể xác định nhanh mặt hàng là gì, có phù hợp không, giá bao nhiêu, có sẵn không và sẽ nhận hàng theo điều kiện nào.

### Cấu trúc trang sản phẩm gợi ý

~~~text
Breadcrumb
Tên sản phẩm (H1)
Ảnh và video sản phẩm
Giá, khuyến mại và tình trạng
Chọn màu/kích thước/cấu hình
Thông tin giao hàng và đổi trả
Nút thêm giỏ hoặc mua
Tóm tắt lợi ích và thông số nổi bật
Thông số kỹ thuật đầy đủ
Mô tả chi tiết và hướng dẫn sử dụng
Bảo hành, hỗ trợ và phụ kiện tương thích
Đánh giá và câu hỏi của khách hàng
Sản phẩm liên quan hoặc thay thế
~~~

Không phải sản phẩm nào cũng cần mọi phần. Hãy sắp xếp theo loại hàng và mức độ rủi ro khi mua. Thiết bị điện tử có thể cần bảng thông số chi tiết; quần áo cần size chart, chất liệu và hướng dẫn chọn size; đồ nội thất cần kích thước, vật liệu và hướng dẫn lắp đặt.

### Khu vực đầu trang

Đầu trang cần giúp người mua nhận diện sản phẩm và hành động:

- H1 nêu tên model.
- Ảnh chính hiển thị rõ.
- Giá và đơn vị tiền tệ.
- Tình trạng tồn kho hoặc đặt trước.
- Bộ chọn biến thể.
- Thông tin giao hàng hoặc khả năng nhận tại cửa hàng.
- Nút mua hoặc thêm vào giỏ.

Không để giá hoặc trạng thái tồn kho chỉ xuất hiện sau một chuỗi thao tác phức tạp nếu đó là thông tin quyết định mua.

## 12. Viết tên, mô tả và thông số sản phẩm

### Tên sản phẩm

Tên cần chứa các yếu tố phân biệt quan trọng:

- Thương hiệu.
- Model hoặc mã.
- Loại sản phẩm.
- Biến thể quan trọng nếu URL đại diện cho biến thể cụ thể.

Ví dụ:

Laptop Brand A Pro 14, Core Ultra 7, RAM 16 GB, SSD 512 GB

Không thêm thuộc tính không đúng hoặc không có trên sản phẩm.

### Mô tả ngắn

Mô tả ngắn nên trả lời:

- Sản phẩm dành cho ai hoặc nhu cầu nào?
- Điểm khác biệt quan trọng là gì?
- Người mua cần biết điều gì trước khi chọn?

### Mô tả chi tiết

Nội dung chi tiết nên kết hợp dữ liệu nhà sản xuất với thông tin có giá trị từ nhà bán:

- Giải thích thông số có ý nghĩa gì.
- Nêu điều kiện sử dụng.
- So sánh phiên bản.
- Giải thích tương thích phụ kiện.
- Hướng dẫn lắp đặt hoặc bảo quản.
- Nêu giới hạn và điều kiện bảo hành.

Không chỉ sao chép mô tả của nhà cung cấp rồi thay tên cửa hàng. Nếu cùng một nội dung xuất hiện trên nhiều website, trang của bạn khó tạo thêm giá trị cho người mua. Hãy bổ sung ảnh thật, hướng dẫn, bảng so sánh, câu trả lời và thông tin dịch vụ có thể xác minh.

### Bảng thông số

| Thuộc tính | Giá trị minh họa | Vì sao quan trọng |
|---|---|---|
| Model | Model A | Xác định đúng phiên bản |
| Công nghệ lọc | RO | Phân biệt cấu tạo |
| Số lõi | 8 | Cho biết cấu hình |
| Công suất | 10 lít/giờ | Đánh giá nhu cầu sử dụng |
| Kích thước | Theo tài liệu sản phẩm | Kiểm tra không gian lắp đặt |
| Bảo hành | Theo chính sách thực tế | Hiểu quyền lợi sau mua |

Các giá trị trong bảng chỉ minh họa. Khi xuất bản, chỉ dùng thông số được nhà sản xuất hoặc nguồn đáng tin cậy xác nhận.

## 13. Quản lý biến thể sản phẩm

Một sản phẩm có thể có nhiều màu, kích thước, dung lượng, chất liệu hoặc cấu hình. Cần quyết định biến thể nào dùng chung một trang và biến thể nào có URL riêng.

### Biến thể dùng chung một trang

Phù hợp khi người dùng có thể chọn màu hoặc kích thước trên cùng trang và nội dung cốt lõi không thay đổi đáng kể. Khi lựa chọn thay đổi, ảnh, giá, SKU và tồn kho phải cập nhật đúng.

### Biến thể có URL riêng

Phù hợp khi từng biến thể cần được chọn trực tiếp qua URL, có thông tin khác biệt đáng kể hoặc cần được crawl riêng. Ví dụ:

~~~text
/ao-khoac/model-a?color=green&size=m
/ao-khoac/model-a?color=blue&size=l
~~~

Mỗi URL cần mở đúng biến thể, hiển thị ảnh, giá, tồn kho và lựa chọn đã chọn. Không dùng URL khác nhau nhưng luôn trả về cùng trạng thái mặc định.

### ProductGroup và Product

Google hỗ trợ ProductGroup để mô tả một nhóm sản phẩm có các biến thể. Các thuộc tính thường dùng:

- productGroupID: định danh nhóm sản phẩm.
- variesBy: thuộc tính tạo nên khác biệt như size hoặc color.
- hasVariant: danh sách các Product biến thể.
- inProductGroupWithID: liên kết Product với nhóm khi mô hình cần.

Mỗi biến thể cần định danh riêng, chẳng hạn SKU hoặc GTIN. ProductGroup giúp mô tả thuộc tính chung như brand và các thuộc tính riêng như màu, kích thước hoặc hình ảnh.

### Canonical cho biến thể

Chiến lược phụ thuộc cách website triển khai:

- Với một trang có thể chọn mọi biến thể, thường có một canonical cho ProductGroup; URL không có biến thể được chọn thường là URL nhóm chuẩn.
- Với nhiều trang riêng cho các biến thể, mỗi trang cần dữ liệu đầy đủ cho biến thể của nó; không giả định luôn phải hợp nhất mọi URL về một URL duy nhất.
- Nếu query parameter chỉ là trạng thái tùy chọn và nội dung tương đương, hãy chọn canonical phù hợp và giữ liên kết nội bộ nhất quán.

Không dùng fragment như #blue để nhận diện biến thể cần được Google khám phá. Google không dùng fragment để lập chỉ mục nội dung riêng.

## 14. Giá, khuyến mại và tồn kho phải nhất quán

Giá và tồn kho thay đổi thường xuyên nhưng lại là thông tin quan trọng trong quyết định mua. Chúng cần nhất quán giữa trang, structured data, nguồn dữ liệu thương mại và trải nghiệm checkout.

### Giá hiện tại

Hiển thị rõ:

- Giá bán hiện tại.
- Đơn vị tiền tệ.
- Giá gốc nếu có căn cứ.
- Điều kiện áp dụng giá thành viên hoặc mã giảm giá.
- Thời hạn khuyến mại nếu có.

Không gạch giá gốc nếu giá đó không phải mức giá tham chiếu thực tế. Không hiển thị giá thấp nhất của một biến thể khi biến thể mặc định hoặc lựa chọn đang hiển thị có giá khác mà không giải thích.

### Tồn kho

Các trạng thái cần phân biệt:

- Còn hàng.
- Hết hàng tạm thời.
- Đặt trước.
- Ngừng kinh doanh.
- Chỉ có tại cửa hàng.
- Đang chờ nhập.

Thông tin trên trang cần cập nhật gần với nguồn tồn kho thực. Không hiển thị “còn hàng” nếu checkout không thể đặt sản phẩm.

### Giao hàng và đổi trả

Thông tin có thể ảnh hưởng mạnh đến quyết định:

- Phạm vi giao hàng.
- Phí giao hàng.
- Thời gian xử lý và vận chuyển.
- Nhận hàng tại cửa hàng.
- Điều kiện đổi trả.
- Thời hạn bảo hành.
- Phụ phí hoặc điều kiện đặc biệt.

Trình bày điều kiện rõ ràng, không chỉ dùng nhãn “giao nhanh” hoặc “đổi trả dễ dàng” mà không nêu phạm vi.

## 15. Bổ sung bằng chứng tin cậy và nội dung hỗ trợ mua

Người mua thường cần xác minh sản phẩm trước khi thanh toán. Trang nên cung cấp bằng chứng và chính sách có thể kiểm tra.

### Đánh giá và nhận xét

- Hiển thị đánh giá từ người dùng thực.
- Nêu số lượng đánh giá và thời điểm nếu phù hợp.
- Cho phép xem nhận xét chi tiết.
- Không xóa có chọn lọc mọi phản hồi tiêu cực theo cách gây hiểu nhầm.
- Không tạo review hoặc điểm sao giả.

### Câu hỏi thường gặp

FAQ nên trả lời câu hỏi thực tế:

- Sản phẩm có tương thích với thiết bị nào?
- Kích thước thực tế bao nhiêu?
- Bộ sản phẩm gồm những gì?
- Bảo hành ở đâu?
- Có lắp đặt tại nhà không?
- Phụ kiện nào cần mua thêm?

Không thêm câu hỏi chỉ để lặp từ khóa. Nếu câu trả lời giống nhau cho mọi sản phẩm, có thể đặt ở trang chính sách hoặc hướng dẫn chung và liên kết đến đó.

### Ảnh và video

Ảnh nên thể hiện đúng model và biến thể. Video có thể minh họa thao tác, cách sử dụng hoặc chi tiết mà ảnh tĩnh không thể hiện. Dùng alt text mô tả ảnh có ích và caption khi cần giải thích góc chụp hoặc nội dung.

## 16. Product structured data trên trang sản phẩm

Google có hai nhóm tính năng Product chính:

- Product snippets: phù hợp với trang sản phẩm hoặc trang đánh giá biên tập mà người dùng không thể mua trực tiếp trên trang.
- Merchant listings: phù hợp với trang nơi khách hàng có thể mua sản phẩm từ người bán.

Một trang sản phẩm thương mại điện tử thường nên xem xét Merchant listing markup. Dữ liệu có thể mô tả giá, tình trạng, giao hàng và chính sách đổi trả. Trang danh mục liệt kê nhiều sản phẩm không phải trang phù hợp để đánh dấu Product rich result cho từng thẻ; Google yêu cầu trang Product tập trung vào một sản phẩm hoặc các biến thể của cùng sản phẩm.

### Ví dụ Product và Offer

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Product",
  "@id": "https://www.example.com/may-loc-nuoc/model-a/#product",
  "name": "Máy lọc nước RO Model A",
  "description": "Máy lọc nước RO Model A với cấu hình 8 lõi lọc.",
  "image": [
    "https://www.example.com/images/model-a-1x1.jpg",
    "https://www.example.com/images/model-a-4x3.jpg",
    "https://www.example.com/images/model-a-16x9.jpg"
  ],
  "sku": "MODEL-A-RO",
  "brand": {
    "@type": "Brand",
    "name": "Brand A"
  },
  "offers": {
    "@type": "Offer",
    "url": "https://www.example.com/may-loc-nuoc/model-a/",
    "price": 4990000,
    "priceCurrency": "VND",
    "availability": "https://schema.org/InStock",
    "itemCondition": "https://schema.org/NewCondition"
  }
}
</script>
~~~

Đây là ví dụ minh họa. Giá, tiền tệ, SKU, thương hiệu, ảnh và tồn kho phải lấy từ dữ liệu thực tế. Không giữ InStock trong markup nếu sản phẩm đã hết hàng.

### Những trường cần quan tâm

| Thuộc tính | Mục đích |
|---|---|
| name | Tên sản phẩm |
| image | Ảnh đại diện có thể truy cập |
| description | Mô tả đúng nội dung trang |
| sku | Mã hàng của nhà bán |
| gtin | Mã thương phẩm toàn cầu nếu có |
| mpn | Mã sản phẩm của nhà sản xuất nếu có |
| brand | Thương hiệu |
| offers.price | Giá hiện tại |
| offers.priceCurrency | Mã tiền tệ ISO 4217 |
| offers.availability | Trạng thái tồn kho |
| offers.itemCondition | Tình trạng sản phẩm |
| aggregateRating | Điểm đánh giá tổng hợp thực tế nếu đủ điều kiện |
| review | Nhận xét thực tế nếu được hiển thị trên trang |

### Giá khuyến mại

Khi có giá bán hiện tại và giá niêm yết bị gạch, cần đánh dấu đúng vai trò của từng mức giá. Google hỗ trợ StrikethroughPrice trong UnitPriceSpecification để mô tả giá gốc tham chiếu. Không đánh dấu giá hiện tại là giá gạch ngang.

### Shipping và return policy

Có thể khai báo thông tin giao hàng và chính sách trả hàng theo hướng dẫn Merchant listing. Nếu chính sách chung áp dụng cho phần lớn sản phẩm, Google khuyến nghị mô tả ở cấp Organization; chỉ ghi đè ở Offer khi sản phẩm có chính sách riêng hoặc không có chính sách chung phù hợp.

### Không dùng Product markup cho trang danh mục

Trang danh mục tập trung vào một nhóm nhiều sản phẩm. Google khuyến nghị đặt Product structured data trên trang sản phẩm, không phải trang liệt kê như “laptop trong cửa hàng”. Có thể dùng cấu trúc trang phù hợp như CollectionPage hoặc ItemList cho mục đích mô tả, nhưng không coi đó là cách thay thế điều kiện Product rich result.

## 17. Tối ưu liên kết nội bộ và breadcrumb

Google phân tích mối quan hệ giữa các trang qua liên kết. Menu, danh mục và liên kết chéo giúp crawler hiểu cấu trúc website và khám phá sản phẩm.

### Chuỗi liên kết cơ bản

~~~mermaid
flowchart TD
    H[Trang chủ] --> C[Danh mục chính]
    C --> S[Danh mục con]
    S --> P1[Trang sản phẩm A]
    S --> P2[Trang sản phẩm B]
    P1 --> R[Sản phẩm liên quan]
    P1 --> A[Phụ kiện tương thích]
~~~

### Quy tắc liên kết

- Menu liên kết đến danh mục quan trọng.
- Danh mục chính liên kết đến danh mục con.
- Danh mục con liên kết đến tất cả sản phẩm cần được index.
- Trang sản phẩm liên kết đến phụ kiện hoặc sản phẩm thay thế có liên quan.
- Bài tư vấn liên kết đến danh mục và sản phẩm phù hợp.
- Dùng anchor text mô tả tên sản phẩm hoặc danh mục.

Không dựa vào hộp tìm kiếm nội bộ để Google tìm sản phẩm. Googlebot thường không gửi truy vấn vào search box của website. Nếu sản phẩm chỉ có thể tìm thấy qua ô tìm kiếm, crawler có thể không khám phá được chúng.

### Breadcrumb

Breadcrumb giúp người mua biết vị trí và quay lại cấp danh mục. Nó nên phản ánh taxonomy và đường đi có ý nghĩa:

~~~text
Trang chủ > Thiết bị gia dụng > Máy lọc nước > Máy lọc nước RO > Model A
~~~

URL sản phẩm có thể ngắn hơn đường breadcrumb. Không cần ép cấu trúc URL phải giống hệt taxonomy nếu điều đó tạo nhiều URL cho cùng một sản phẩm.

## 18. Kiểm soát crawl, index và canonical

Một kiến trúc thương mại điện tử có thể tạo ra rất nhiều URL: danh mục, trang sản phẩm, biến thể, bộ lọc, sort, phân trang, tìm kiếm nội bộ và tham số tracking. Cần xác định URL nào thực sự cần được index.

### Nhóm URL nên ưu tiên

- Trang danh mục chính có nhu cầu tìm kiếm.
- Danh mục con có tập sản phẩm và nội dung riêng.
- Trang sản phẩm đang bán hoặc có giá trị tìm kiếm lâu dài.
- Landing page lọc đã được chọn chủ đích.
- Trang biến thể có URL riêng và nội dung phù hợp nếu chiến lược yêu cầu.

### Nhóm URL thường không cần index

- Bộ lọc kết hợp không có nhu cầu tìm kiếm.
- URL sắp xếp cùng một tập sản phẩm.
- URL tracking hoặc session.
- Trang tìm kiếm nội bộ.
- Trang giỏ hàng, checkout hoặc tài khoản.
- URL trạng thái giao diện không tạo nội dung riêng.

### Canonical và sitemap

- Mỗi trang indexable có canonical phù hợp.
- Dùng URL canonical trong liên kết nội bộ.
- Chỉ đưa URL canonical vào XML sitemap.
- Không đưa URL lọc hoặc URL sort không mong muốn vào sitemap.
- Tránh canonical nhiều trang danh mục khác nhau về một URL không tương đương.
- Trang phân trang có URL riêng và canonical riêng.

### Robots và noindex

Robots.txt kiểm soát crawl; meta robots noindex kiểm soát khả năng index sau khi Google crawl trang. Nếu URL bị chặn trong robots.txt, Google có thể không đọc được noindex trong HTML. Hãy chọn phương pháp theo mục tiêu:

- Muốn Google không crawl pattern URL: xem xét robots.txt.
- Muốn Google crawl nhưng không index: dùng noindex và để URL có thể truy cập.
- Muốn hợp nhất URL tương đương: dùng canonical.

Không dùng canonical như một giải pháp duy nhất cho mọi tổ hợp lọc có thể tạo ra vô hạn URL.

## 19. Quản lý sản phẩm hết hàng và ngừng kinh doanh

Sản phẩm hết hàng không nhất thiết phải xóa khỏi website. Quyết định phụ thuộc khả năng nhập lại, nhu cầu tìm kiếm và lựa chọn thay thế.

### Hết hàng tạm thời

- Giữ URL nếu sản phẩm có thể nhập lại hoặc vẫn có nhu cầu.
- Hiển thị rõ trạng thái hết hàng.
- Cung cấp ngày dự kiến nếu có căn cứ.
- Gợi ý sản phẩm thay thế.
- Không đánh dấu Offer là InStock.
- Giữ thông tin sản phẩm và lịch sử đánh giá khi vẫn hữu ích.

### Ngừng kinh doanh vĩnh viễn

Chọn một trong các phương án:

- Giữ trang nếu có giá trị tham khảo, lịch sử hoặc lượng truy cập; ghi rõ đã ngừng bán và gợi ý mẫu thay thế.
- Chuyển hướng 301 đến sản phẩm thay thế thực sự tương đương nếu người dùng có thể tiếp tục nhu cầu.
- Trả 404 hoặc 410 nếu trang không còn giá trị và không có thay thế phù hợp.

Không chuyển tất cả sản phẩm đã xóa về trang chủ hoặc danh mục chung. Chuyển hướng không liên quan có thể gây trải nghiệm xấu và không bảo toàn đúng ý định.

### Danh mục rỗng

Nếu danh mục chỉ tạm hết sản phẩm, có thể giữ trang với thông tin và lựa chọn thay thế hữu ích. Nếu danh mục không còn sản phẩm, không còn nhu cầu và không có nội dung độc lập, hãy cân nhắc noindex hoặc trả 404 khi danh mục bị loại khỏi điều hướng. Không để hàng loạt danh mục rỗng trả status 200.

## 20. Tối ưu trải nghiệm mobile và hiệu năng

Người mua thường xem danh mục, lọc và kiểm tra sản phẩm trên điện thoại. Giao diện mobile cần giữ được thông tin và thao tác quan trọng.

### Trang danh mục mobile

- Bộ lọc dễ mở và dễ xóa.
- Số lượng kết quả rõ ràng.
- Thẻ sản phẩm không quá dày thông tin.
- Ảnh đủ lớn để nhận diện.
- Giá và trạng thái hàng dễ nhìn.
- Nút hoặc liên kết mở trang sản phẩm dễ thao tác.

### Trang sản phẩm mobile

- Ảnh và giá xuất hiện sớm.
- Bộ chọn biến thể dễ dùng.
- CTA mua không bị che khuất.
- Thông số có thể mở rộng theo nhóm.
- Bảng thông số không tràn ngang khó đọc.
- Thông tin giao hàng và đổi trả dễ tìm.

### Hiệu năng

- Tạo ảnh responsive với kích thước phù hợp.
- Lazy-load ảnh dưới vùng nhìn đầu tiên.
- Không lazy-load ảnh LCP nếu làm tài nguyên chính được phát hiện muộn.
- Khai báo width/height hoặc aspect-ratio để tránh layout shift.
- Giảm script bên thứ ba không cần thiết.
- Tải bộ lọc và thành phần tương tác theo nhu cầu.
- Tránh render lại toàn bộ danh sách sau mỗi thao tác lọc.

### Nội dung và dữ liệu phải hiện diện ổn định

Tên, giá, trạng thái và thông số chính cần có trong HTML được render hoặc có thể được Google xử lý. Nếu Product markup chỉ xuất hiện sau nhiều lần chạy JavaScript, việc thu thập giá và tồn kho có thể kém ổn định hơn. Google khuyến nghị merchant đặt Product structured data trong HTML ban đầu khi có thể.

## 21. Tối ưu theo thị trường và khả năng phục vụ

Một sản phẩm có thể có giá, tiền tệ, tồn kho, phí giao hàng và điều kiện bảo hành khác nhau theo thị trường.

### Những yếu tố cần địa phương hóa

- Ngôn ngữ và tên thuộc tính.
- Tiền tệ và cách hiển thị giá.
- Đơn vị đo.
- Tình trạng hàng theo kho hoặc khu vực.
- Phí và thời gian giao hàng.
- Chính sách đổi trả.
- Điều kiện bảo hành.
- Phương thức thanh toán.

Không hiển thị cùng một giá hoặc tồn kho cho mọi thị trường nếu dữ liệu bán hàng khác nhau. Với trang có giá bằng nhiều tiền tệ, Google khuyến nghị URL riêng cho mỗi loại tiền tệ khi triển khai Merchant listing.

### Liên kết thị trường

Nếu website có phiên bản ngôn ngữ hoặc quốc gia riêng, dùng URL và tín hiệu quốc tế phù hợp, giữ nội dung, giá và điều kiện bán hàng tương ứng. Không dùng một trang duy nhất tự đổi nội dung theo IP mà không có URL ổn định cho từng phiên bản cần được tìm kiếm.

## 22. Đo lường hiệu quả trang danh mục và sản phẩm

Không đánh giá kiến trúc chỉ bằng số lượng URL được index. Cần đo cả khả năng tìm kiếm, hành vi khám phá và kết quả kinh doanh.

### Chỉ số trang danh mục

- Impressions và clicks theo cụm truy vấn.
- CTR và vị trí trung bình.
- Organic sessions.
- Số lượt mở sản phẩm từ danh mục.
- Tỷ lệ sử dụng bộ lọc.
- Tỷ lệ không có kết quả sau lọc.
- Tỷ lệ chuyển đổi theo danh mục.
- Doanh thu organic theo danh mục.

### Chỉ số trang sản phẩm

- Impressions/clicks theo tên model và mã sản phẩm.
- Organic sessions.
- Add-to-cart rate.
- Tỷ lệ bắt đầu checkout và hoàn tất mua.
- Tỷ lệ hết hàng hoặc không thể đặt.
- Tỷ lệ thoát sau khi xem giá.
- Doanh thu và giá trị đơn hàng.
- Tỷ lệ chuyển đổi theo thiết bị và thị trường.

### Nguồn dữ liệu

| Nguồn | Dùng để |
|---|---|
| Google Search Console | Truy vấn, impression, click, CTR, index và rich result |
| Web analytics | Session, hành vi, add-to-cart, checkout và conversion |
| Hệ thống thương mại điện tử | Giá, tồn kho, đơn hàng, hủy đơn và lợi nhuận |
| Search nội bộ | Từ khóa khách hàng dùng để tìm sản phẩm |
| Log máy chủ | Crawl, status code, URL tham số và lỗi truy cập |

Phân đoạn theo template, thương hiệu, nhóm hàng, thiết bị và thị trường. Một chỉ số toàn website có thể che giấu danh mục có traffic cao nhưng chuyển đổi thấp hoặc trang sản phẩm có nhu cầu nhưng thiếu hàng.

## 23. Chẩn đoán vấn đề thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Sản phẩm không được index | Không có liên kết crawlable, noindex, canonical sai hoặc trang không truy cập | URL Inspection, sitemap, internal links |
| Danh mục có impression nhưng CTR thấp | Title không đúng ý định, giá trị lựa chọn chưa rõ | Đối chiếu truy vấn, title và snippet |
| Nhiều URL filter được crawl | Faceted navigation sinh vô hạn URL | Log crawl, robots và URL pattern |
| Trang sản phẩm trùng lặp | Nhiều URL cho cùng SKU hoặc nội dung nhà cung cấp giống nhau | Canonical, URL mapping và nội dung |
| Trang biến thể hiển thị sai giá | URL không preselect biến thể hoặc dữ liệu JS không đồng bộ | Mở URL trực tiếp, kiểm tra HTML và Offer |
| Rich result thiếu giá | Offer thiếu price/currency hoặc dữ liệu không khớp | Rich Results Test và Product markup |
| Sản phẩm hết hàng vẫn hiện InStock | Markup không cập nhật theo tồn kho | Đối chiếu CMS, feed và trang |
| Danh mục rỗng vẫn index | Trang trả 200 nhưng không có nội dung hữu ích | HTTP status, Search Console |
| Sản phẩm sâu khó được tìm thấy | Cấu trúc liên kết quá sâu hoặc thiếu liên kết danh mục | Crawl site và kiểm tra anchor |
| Mobile conversion thấp | Bộ lọc khó dùng, giá/CTA khó thấy, trang chậm | Phân tích funnel và thiết bị |
| Traffic giảm sau thay đổi taxonomy | URL đổi, redirect sai hoặc liên kết bị mất | Log redirect, sitemap, internal links |

### Trình tự điều tra

1. Xác định loại trang và cụm truy vấn bị ảnh hưởng.
2. Kiểm tra URL canonical và status code.
3. Kiểm tra robots, noindex và sitemap.
4. Kiểm tra liên kết nội bộ đến URL.
5. Kiểm tra rendered HTML, nội dung chính và dữ liệu Product.
6. Đối chiếu giá, tồn kho và biến thể với nguồn dữ liệu.
7. Kiểm tra log crawl và URL filter phát sinh.
8. Đánh giá hành vi người dùng và funnel chuyển đổi.
9. Sửa nguyên nhân, kiểm tra lại URL đại diện và theo dõi sau crawl.

## 24. Ví dụ thực hành: thiết kế danh mục máy lọc nước

Một cửa hàng có các dòng máy lọc nước RO, Nano và để bàn. Người mua thường tìm theo công nghệ, mức giá, số lõi, chức năng nóng lạnh và thương hiệu.

### Kiến trúc đề xuất

~~~text
/may-loc-nuoc/
  /may-loc-nuoc/ro/
  /may-loc-nuoc/nano/
  /may-loc-nuoc/de-ban/
  /may-loc-nuoc/ro/model-a/
  /may-loc-nuoc/ro/model-b/
~~~

### Thiết kế danh mục chính

- H1: Máy lọc nước.
- Giới thiệu ngắn về các loại máy.
- Liên kết đến RO, Nano và để bàn.
- Bộ lọc giá, công nghệ, thương hiệu, số lõi và chức năng.
- Danh sách sản phẩm.
- Nội dung tư vấn chọn theo số người dùng, nhu cầu nước và không gian lắp đặt.

### Quyết định URL filter

- /may-loc-nuoc/ro/ là danh mục con có giá trị tìm kiếm rõ.
- ?brand=brand-a có thể là filter phục vụ người dùng; chỉ tạo landing page riêng nếu có nhu cầu và nội dung riêng.
- ?sort=price-asc chỉ thay thứ tự, không cần index.
- Tổ hợp không có sản phẩm trả 404 nếu URL đó được xử lý như một tài nguyên không tồn tại.

### Trang sản phẩm Model A

Trang hiển thị đúng model, ảnh thật, công nghệ RO, số lõi, công suất, giá, tình trạng, bảo hành và dịch vụ lắp đặt. Product/Offer markup dùng giá và tồn kho hiện tại. Trang liên kết ngược về danh mục RO, đồng thời gợi ý lõi lọc tương thích và model thay thế.

## 25. Những sai lầm thường gặp khi thiết kế kiến trúc

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng một trang cho mọi truy vấn | Không đáp ứng ý định cụ thể | Ánh xạ truy vấn vào category/product |
| Tạo danh mục con cho mọi thuộc tính | Taxonomy quá sâu và trùng lặp | Dùng filter cho thuộc tính không cần URL riêng |
| Index mọi tổ hợp filter | Overcrawl và nhiều trang ít giá trị | Chọn landing page có nhu cầu thật |
| Chỉ dùng search box để tìm sản phẩm | Crawler khó khám phá sản phẩm | Tạo liên kết category-to-product |
| Dùng JavaScript event thay anchor | Liên kết khó crawl và truy cập | Dùng thẻ a có href |
| URL sản phẩm phụ thuộc danh mục | Một SKU có nhiều URL | Chọn URL sản phẩm ổn định |
| Dùng fragment cho biến thể | Google không nhận diện URL riêng | Dùng path hoặc query parameter |
| Canonical tất cả trang pagination về trang đầu | Các trang sâu có thể bị bỏ qua | Mỗi trang pagination có URL và canonical riêng |
| Product schema cho cả category | Sai loại trang cho Product rich result | Product markup trên trang tập trung một sản phẩm |
| Giá và tồn kho không đồng bộ | Thông tin tìm kiếm gây hiểu nhầm | Sinh markup từ dữ liệu thương mại hiện tại |
| Review hoặc rating giả | Vi phạm nguyên tắc dữ liệu có cấu trúc | Chỉ đánh dấu đánh giá thực |
| Nội dung sản phẩm sao chép hoàn toàn | Thiếu giá trị riêng | Thêm thông tin, ảnh và hướng dẫn có ích |
| Xóa ngay sản phẩm hết hàng | Mất URL có nhu cầu và lịch sử | Xử lý theo khả năng nhập lại và giá trị trang |
| Chuyển sản phẩm ngừng bán về trang chủ | Redirect không liên quan | Giữ trang, redirect tương đương hoặc 404/410 |
| Không theo dõi URL sau migration | Mất liên kết và tín hiệu | Crawl, redirect map và Search Console |

## 26. Checklist thiết kế trang danh mục và trang sản phẩm

### Ý định và kiến trúc

- [ ] Đã phân biệt truy vấn khám phá, so sánh và giao dịch.
- [ ] Đã ánh xạ cụm truy vấn vào category, product hoặc bài tư vấn.
- [ ] Mỗi URL chính có nhiệm vụ rõ ràng.
- [ ] Taxonomy phản ánh cách người mua phân loại sản phẩm.
- [ ] Không tạo danh mục con chỉ vì có một giá trị thuộc tính.
- [ ] Có quy tắc xử lý danh mục rỗng và sản phẩm ngừng bán.

### Trang danh mục

- [ ] H1 và nội dung giới thiệu đúng nhóm sản phẩm.
- [ ] Danh mục con và thương hiệu quan trọng có liên kết.
- [ ] Bộ lọc dựa trên tiêu chí mua thực tế.
- [ ] Thẻ sản phẩm hiển thị ảnh, tên, giá và thuộc tính chính.
- [ ] Danh sách có liên kết HTML crawlable đến sản phẩm.
- [ ] Có nội dung tư vấn giúp lựa chọn.
- [ ] Pagination hoặc load more có URL/link crawlable.

### Trang sản phẩm

- [ ] Tên model và H1 rõ ràng.
- [ ] Ảnh đúng model và biến thể.
- [ ] Giá và tiền tệ chính xác.
- [ ] Tồn kho và tình trạng sản phẩm cập nhật.
- [ ] Có thông số kỹ thuật đầy đủ.
- [ ] Có chính sách giao hàng, đổi trả và bảo hành.
- [ ] Có CTA mua hoặc hành động phù hợp.
- [ ] Có review, FAQ và media thực tế khi hữu ích.
- [ ] Nội dung không chỉ sao chép mô tả nhà cung cấp.

### URL, crawl và index

- [ ] URL mô tả, ổn định và không sinh bản sao không cần thiết.
- [ ] Canonical phù hợp cho từng trang.
- [ ] Liên kết nội bộ, sitemap và canonical dùng cùng URL.
- [ ] Filter và sort URLs có chính sách crawl/index rõ.
- [ ] Mỗi trang pagination có URL riêng và canonical riêng.
- [ ] Trang sản phẩm được liên kết từ danh mục hoặc nguồn crawlable khác.
- [ ] Không dùng fragment cho nội dung hoặc biến thể cần index.
- [ ] Không chặn nhầm tài nguyên cần thiết trong robots.txt.

### Structured data và dữ liệu thương mại

- [ ] Product markup đặt trên trang tập trung một sản phẩm hoặc nhóm biến thể.
- [ ] Offer price và priceCurrency khớp giá hiển thị.
- [ ] Availability khớp tồn kho thực tế.
- [ ] SKU/GTIN/MPN chính xác nếu có.
- [ ] ProductGroup mô tả biến thể khi phù hợp.
- [ ] Review và aggregateRating là dữ liệu thật.
- [ ] Shipping và return policy phản ánh chính sách đang áp dụng.
- [ ] Structured data được kiểm tra bằng Rich Results Test và URL Inspection.

### Hiệu năng và đo lường

- [ ] Trang hoạt động tốt trên mobile.
- [ ] Ảnh responsive và có kích thước.
- [ ] CTA, bộ lọc và lựa chọn biến thể dễ thao tác.
- [ ] Có đo impressions, clicks và CTR theo loại trang.
- [ ] Có đo add-to-cart, checkout và conversion.
- [ ] Có phân đoạn theo thiết bị, danh mục và thị trường.
- [ ] Có theo dõi tồn kho, URL tham số và lỗi crawl.

## 27. Tài liệu tham khảo và nguyên tắc cập nhật

Hướng dẫn tìm kiếm và structured data có thể thay đổi. Khi triển khai, hãy đối chiếu các nguồn chính thức:

- Google Search Central, Help Google understand your ecommerce website structure: https://developers.google.com/search/docs/specialty/ecommerce/help-google-understand-your-ecommerce-site-structure
- Google Search Central, Designing a URL structure for ecommerce websites: https://developers.google.com/search/docs/specialty/ecommerce/designing-a-url-structure-for-ecommerce-sites
- Google Crawling Infrastructure, Managing crawling of faceted navigation URLs: https://developers.google.com/crawling/docs/faceted-navigation
- Google Search Central, Pagination and incremental page loading: https://developers.google.com/search/docs/specialty/ecommerce/pagination-and-incremental-page-loading
- Google Search Central, Introduction to Product structured data: https://developers.google.com/search/docs/appearance/structured-data/product
- Google Search Central, Merchant listing structured data: https://developers.google.com/search/docs/appearance/structured-data/merchant-listing
- Google Search Central, Product variant structured data: https://developers.google.com/search/docs/appearance/structured-data/product-variants
- Google Search Central, Product snippet structured data: https://developers.google.com/search/docs/appearance/structured-data/product-snippet
- Schema.org, Product: https://schema.org/Product
- Schema.org, ProductGroup: https://schema.org/ProductGroup
- Schema.org, Offer: https://schema.org/Offer

Các nguyên tắc cần nhớ:

- Trang danh mục giúp khám phá và thu hẹp lựa chọn; trang sản phẩm giúp đánh giá và mua một mặt hàng cụ thể.
- Ánh xạ truy vấn vào đúng loại trang để tránh nhiều URL cạnh tranh cùng một ý định.
- Cấu trúc menu và liên kết HTML giúp Google khám phá danh mục và sản phẩm.
- Chỉ tạo landing page filter indexable khi có nhu cầu và giá trị nội dung thực.
- Quản lý faceted navigation để tránh không gian URL gần như vô hạn.
- Mỗi trang pagination cần URL riêng và canonical riêng.
- Product rich result phù hợp với trang tập trung một sản phẩm hoặc các biến thể của cùng sản phẩm.
- Giá, tồn kho, biến thể và chính sách trong markup phải khớp dữ liệu hiển thị.
- Đo cả hiệu quả tìm kiếm và hành vi mua hàng.

## Kết luận

Thiết kế trang danh mục và trang sản phẩm hiệu quả bắt đầu từ việc hiểu người mua đang khám phá nhóm hàng hay đánh giá một model cụ thể. Trang danh mục cần cung cấp taxonomy dễ hiểu, bộ lọc hữu ích, danh sách sản phẩm rõ ràng và liên kết crawlable. Trang sản phẩm cần mô tả đúng model, biến thể, hình ảnh, thông số, giá, tồn kho, giao hàng, đổi trả và hành động mua.

Hãy quản lý URL, canonical, pagination và faceted navigation để chỉ đưa những trang có giá trị vào chỉ mục. Dùng Product và Offer structured data trên trang phù hợp, đồng bộ dữ liệu với hệ thống thương mại và theo dõi hiệu quả bằng cả Search Console lẫn analytics. Khi kiến trúc phản ánh đúng ý định mua và giúp crawler khám phá nội dung quan trọng, website có nền tảng tốt hơn để thu hút truy vấn phù hợp, hỗ trợ quyết định mua và duy trì hiệu quả SEO khi danh mục mở rộng.
