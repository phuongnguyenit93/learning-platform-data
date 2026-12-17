# Thiết kế URL và canonical cho biến thể sản phẩm

Trang sản phẩm thương mại điện tử thường có nhiều biến thể như màu sắc, kích thước, chất liệu, dung tích, gói cấu hình hoặc phiên bản. Những lựa chọn này có thể được trình bày trên cùng một trang hoặc được truy cập qua các URL riêng. Cách thiết kế URL ảnh hưởng tới khả năng chia sẻ lựa chọn, điều hướng, crawl, lập chỉ mục và cách công cụ tìm kiếm hiểu quan hệ giữa các biến thể.

Nếu mỗi lần người dùng chọn màu, kích thước hoặc bộ lọc lại tạo một URL mới mà không có quy tắc, website có thể phát sinh hàng nghìn URL gần giống nhau. Ngược lại, nếu mọi biến thể đều bị canonical về trang sản phẩm cha trong khi từng biến thể có nhu cầu tìm kiếm, hình ảnh, giá hoặc tình trạng hàng riêng, website có thể làm mất cơ hội hiển thị phù hợp. Vấn đề không nằm ở việc có nhiều URL hay ít URL, mà ở việc mỗi URL có đại diện cho một nội dung và nhu cầu riêng hay không.

Thiết kế URL và canonical cần bắt đầu từ mô hình sản phẩm và mục tiêu index. Sau đó mới chọn path, query parameter, canonical, liên kết nội bộ, sitemap và structured data. Mục tiêu là giúp người dùng mở và chia sẻ đúng biến thể, crawler khám phá được URL có giá trị, còn các trang trùng lặp hoặc trạng thái giao diện không cần index được xử lý nhất quán.

Sau bài học, bạn có thể:

- Phân loại biến thể sản phẩm, trạng thái giao diện và bộ lọc.
- Xác định biến thể nào cần URL riêng và biến thể nào nên dùng chung URL.
- Thiết kế URL theo path hoặc query parameter.
- Chọn canonical cho trang sản phẩm cha và từng biến thể.
- Phân biệt canonical với redirect, noindex và robots.txt.
- Kiểm soát crawl budget và URL phát sinh từ bộ lọc.
- Tổ chức internal links, sitemap và hreflang cho biến thể.
- Khai báo ProductGroup và Product variant đúng với nội dung.
- Xử lý biến thể hết hàng, ngừng bán hoặc thay thế.
- Lập kế hoạch migration URL và kiểm thử sau triển khai.

## 1. Hiểu mô hình sản phẩm và biến thể

Một sản phẩm có thể có nhiều lựa chọn. Trước khi quyết định URL, cần xác định đâu là sản phẩm cha, đâu là biến thể có thể đặt mua và đâu chỉ là trạng thái giao diện.

### Sản phẩm cha

Sản phẩm cha là trang hoặc thực thể đại diện cho nhóm sản phẩm có chung đặc điểm cốt lõi. Ví dụ, áo thun mẫu A có nhiều màu và kích thước. Trang cha có thể giới thiệu kiểu dáng, chất liệu, hướng dẫn chọn size và các lựa chọn hiện có.

### Biến thể sản phẩm

Biến thể là một phiên bản cụ thể có tổ hợp thuộc tính xác định. Ví dụ:

- Áo thun mẫu A, màu đen, size M.
- Áo thun mẫu A, màu trắng, size L.
- Điện thoại mẫu B, bộ nhớ 128 GB, màu xanh.
- Laptop mẫu C, RAM 16 GB, SSD 1 TB.
- Ghế mẫu D, chất liệu vải, màu xám.

Một biến thể có thể có SKU, GTIN, giá, hình ảnh, tồn kho hoặc thuộc tính riêng. Không phải mọi biến thể đều cần một trang index riêng; quyết định phụ thuộc vào nhu cầu tìm kiếm, mức độ khác biệt và giá trị đối với người dùng.

### Trạng thái giao diện

Trạng thái giao diện là lựa chọn tạm thời của người dùng khi tương tác với trang, chẳng hạn:

- Mở tab mô tả.
- Chọn kiểu sắp xếp.
- Mở bộ lọc.
- Chọn số lượng.
- Chọn ảnh trong gallery.
- Mở accordion.
- Thay đổi cách hiển thị dạng lưới hoặc danh sách.

Các trạng thái này thường không đại diện cho một nội dung tìm kiếm độc lập. Không nên tạo URL indexable riêng cho mọi lần mở/đóng hoặc thay đổi giao diện.

### Bộ lọc và tổ hợp thuộc tính

Bộ lọc danh mục có thể tạo nhiều tổ hợp:

- Màu đen.
- Size M.
- Màu đen và size M.
- Giá từ 500.000 đến 1.000.000 đồng.
- Thương hiệu A, màu đen, còn hàng.

Một tổ hợp có thể hữu ích cho người dùng nhưng không nhất thiết có nhu cầu tìm kiếm đủ lớn để tạo landing page indexable. Cần tách bộ lọc điều hướng khỏi landing page SEO được tuyển chọn.

## 2. Phân loại biến thể theo giá trị tìm kiếm

Không nên quyết định URL chỉ dựa vào việc hệ thống có SKU riêng. Hãy đánh giá nhu cầu và mức độ khác biệt thực tế.

### Biến thể nên cân nhắc URL riêng

Một biến thể có thể cần URL riêng khi có một hoặc nhiều đặc điểm:

- Người dùng thường tìm chính biến thể đó.
- Tên, model hoặc mã sản phẩm được tìm kiếm độc lập.
- Màu, kích thước, dung lượng hoặc cấu hình có ý nghĩa quyết định.
- Giá hoặc tình trạng hàng khác đáng kể.
- Hình ảnh và nội dung cần thể hiện chính xác lựa chọn.
- Có thể chia sẻ URL để mở đúng biến thể.
- Biến thể có thể được mua độc lập và có định danh riêng.
- Trang có thể cung cấp đủ nội dung hữu ích, không chỉ đổi một nhãn nhỏ.

Ví dụ, điện thoại 128 GB và 512 GB có thể có intent và giá khác nhau. Một trang riêng cho từng dung lượng có thể hữu ích nếu người mua tìm theo dung lượng và cần thấy đúng giá, tồn kho, SKU.

### Biến thể nên dùng chung URL

Nhiều lựa chọn có thể ở chung một URL khi:

- Chỉ thay đổi giao diện lựa chọn.
- Khác biệt không có nhu cầu tìm kiếm độc lập.
- Nội dung, giá trị và thông tin sản phẩm gần như giống nhau.
- Tạo URL riêng không giúp người dùng có thêm thông tin.
- Số tổ hợp quá lớn và không có landing page hữu ích cho từng tổ hợp.

Ví dụ, một chiếc áo có nhiều size nhưng tất cả size dùng chung mô tả, hình ảnh và giá; người dùng chỉ cần chọn size trước khi thêm vào giỏ. Có thể dùng một URL trang sản phẩm, còn trạng thái size được lưu trong UI hoặc được biểu diễn bằng tham số không index.

### Ma trận quyết định

| Tiêu chí | Nghiêng về URL riêng | Nghiêng về URL chung |
|---|---|---|
| Search demand | Có truy vấn riêng rõ | Không có nhu cầu riêng |
| Nội dung | Có thông tin hữu ích khác biệt | Nội dung gần như giống nhau |
| Giá/tồn kho | Khác biệt quan trọng | Không khác hoặc chỉ thay đổi tạm thời |
| Định danh | SKU/model riêng | Chỉ là lựa chọn UI |
| Hình ảnh | Cần ảnh riêng để thể hiện biến thể | Dùng chung hình ảnh |
| Trải nghiệm | Cần chia sẻ đúng biến thể | Chỉ cần chọn trong cùng trang |
| Quy mô | Có thể quản lý và duy trì | Quá nhiều tổ hợp sinh URL |
| Giá trị SEO | Có landing page đáp ứng intent | Dễ tạo thin/duplicate pages |

Không dùng một tiêu chí đơn lẻ. Ví dụ, có SKU riêng không tự động có nghĩa cần index riêng; có lượng tìm kiếm không có nghĩa trang mỏng có thể đáp ứng intent.

## 3. Mô hình URL cho sản phẩm và biến thể

Có hai cách phổ biến để biểu diễn biến thể: path riêng hoặc query parameter.

### Path riêng

Ví dụ:

~~~text
/products/phone-model-b/
/products/phone-model-b-128gb-blue/
/products/phone-model-b-512gb-blue/
~~~

Ưu điểm:

- URL dễ đọc và dễ chia sẻ.
- Mỗi biến thể có thể có canonical riêng.
- Dễ đưa URL vào sitemap khi biến thể cần index.
- Có thể thể hiện tên model hoặc thuộc tính chính.

Hạn chế:

- Cần quản lý slug khi thuộc tính thay đổi.
- Cần mapping khi sản phẩm đổi tên hoặc model.
- Có thể sinh nhiều URL nếu mọi tổ hợp thuộc tính đều được đưa vào path.

### Query parameter

Ví dụ:

~~~text
/products/phone-model-b/?storage=128gb&color=blue
/products/phone-model-b/?storage=512gb&color=blue
~~~

Ưu điểm:

- Dễ biểu diễn lựa chọn từ giao diện.
- Không cần tạo slug cho mọi tổ hợp.
- Có thể giữ cùng route và xử lý bằng backend hoặc frontend.

Hạn chế:

- Cần kiểm soát canonical và crawl.
- Thứ tự tham số có thể tạo URL trùng lặp.
- Bộ lọc có thể sinh tổ hợp không giới hạn.
- Một số hệ thống cache hoặc routing có thể bỏ qua tham số quan trọng.

### Kết hợp path và query

Có thể dùng path cho biến thể chính và query cho trạng thái UI:

~~~text
/products/phone-model-b/128gb-blue/?gallery=front
~~~

Trong ví dụ này, 128 GB màu xanh là biến thể sản phẩm; gallery=front chỉ chọn ảnh trong giao diện. Canonical nên phản ánh URL biến thể chuẩn, không cần tạo một trang index riêng cho mỗi ảnh đang chọn.

### Fragment

Fragment sau dấu # thường chỉ trạng thái trong tài liệu phía trình duyệt và không được gửi tới server trong HTTP request thông thường. Không dùng fragment làm cơ chế chính để tạo các trang biến thể cần crawl và index riêng.

### Quy tắc URL cơ bản

- Dùng URL nhất quán, dễ đọc và ổn định.
- Chọn một quy tắc chữ thường, dấu gạch nối và trailing slash.
- Không đưa session ID hoặc token tạm thời vào URL công khai.
- Không để tham số tracking tạo URL nội dung mới.
- Mỗi biến thể indexable cần có định danh rõ.
- Không thay đổi URL mỗi lần người dùng hover hoặc mở một thành phần UI.
- URL phải tải trực tiếp được khi người dùng chia sẻ hoặc mở tab mới.
- Tránh URL phụ thuộc trạng thái trong cookie nếu cần crawl.

## 4. Thiết kế URL theo thuộc tính biến thể

Không phải thuộc tính nào cũng nên đưa vào URL. Chỉ đưa thuộc tính cần thiết để xác định một phiên bản có ý nghĩa.

### Thuộc tính thường gặp

| Thuộc tính | Ví dụ | Cần URL riêng khi |
|---|---|---|
| Color | black, white, blue | Có nhu cầu riêng và trang thể hiện đúng màu |
| Size | S, M, L, XL | Size có ý nghĩa tìm kiếm hoặc thông tin độc lập |
| Storage | 128GB, 256GB, 512GB | Cấu hình ảnh hưởng đáng kể tới giá và lựa chọn |
| Material | leather, fabric | Khác biệt sản phẩm và nhu cầu rõ |
| Model | model-2026 | Là model hoặc mã sản phẩm riêng |
| Pack size | 1-pack, 3-pack | Quy cách bán và giá khác |
| Capacity | 1L, 2L | Dung tích là thuộc tính người mua tìm |
| Bundle | starter-kit, pro-kit | Bộ sản phẩm có thành phần và giá riêng |

### Chọn thuộc tính định danh

Nếu một sản phẩm có color, size, material và pattern, không nhất thiết phải đưa tất cả vào path. Có thể chọn một định danh biến thể duy nhất trong hệ thống và dùng slug dễ hiểu cho URL.

Ví dụ:

~~~text
/products/shirt-a/black-medium/
~~~

Nếu có nhiều tổ hợp, hãy xác định thứ tự thuộc tính nhất quán. Tránh một số URL dùng /black-medium/ và URL khác dùng /medium-black/ cho cùng biến thể.

### Dùng ID ổn định

Slug có thể thay đổi theo tên sản phẩm hoặc ngôn ngữ. Backend nên có ID ổn định để xác định variant. Khi slug thay đổi, hệ thống có thể redirect từ URL cũ tới URL mới tương ứng.

Không dùng vị trí của biến thể trong danh sách làm ID vì thứ tự có thể thay đổi.

## 5. Chọn URL đại diện cho sản phẩm cha

Trang sản phẩm cha thường là điểm vào chính khi người dùng tìm tên model hoặc sản phẩm chung.

### Trang cha có lựa chọn mặc định

Có thể dùng URL sản phẩm cha và chọn sẵn một biến thể mặc định. Ví dụ:

~~~text
/products/phone-model-b/
~~~

Trang cần cho người dùng biết biến thể đang được chọn, giá, tồn kho và ảnh tương ứng. Nếu URL cha luôn đại diện cho một biến thể mặc định, hãy bảo đảm trạng thái đó rõ ràng và ổn định.

### Trang cha chỉ là trang tổng quan

Nếu trang cha không bán trực tiếp mà chỉ liệt kê các biến thể, cần có điều hướng tới từng biến thể. Trang cha có thể là landing page tổng hợp, còn mỗi biến thể có trang riêng nếu có giá trị tìm kiếm.

### Không để URL cha và biến thể mâu thuẫn

Nếu URL biến thể màu xanh được mở nhưng giao diện lại hiển thị màu đen do JavaScript không đọc query/path, người dùng và crawler nhận tín hiệu không nhất quán. Cần bảo đảm server render hoặc quá trình hydrate xác định đúng variant từ URL.

## 6. Quyết định canonical cho biến thể

Canonical cho biết URL nào là phiên bản chuẩn mà website muốn công cụ tìm kiếm xem xét trong nhóm nội dung trùng lặp hoặc rất tương tự. Đây là tín hiệu, không phải lệnh tuyệt đối. Google có thể chọn canonical khác nếu các tín hiệu không nhất quán hoặc trang không tương đương như khai báo.

### Trường hợp 1: Biến thể chỉ là trạng thái UI

Nếu màu/size chỉ thay đổi trạng thái trong cùng trang và không có nội dung riêng cần index, URL có tham số có thể canonical về URL sản phẩm cha.

Ví dụ:

~~~html
<link rel="canonical" href="https://shop.example.com/products/shirt-a/">
~~~

URL có thể được dùng để giữ trạng thái đã chọn, nhưng canonical trỏ tới trang sản phẩm chính nếu các trạng thái đó không cần index riêng.

### Trường hợp 2: Biến thể có giá trị tìm kiếm riêng

Nếu biến thể có trang riêng, đáp ứng truy vấn cụ thể và có nội dung khác biệt đủ hữu ích, hãy cân nhắc canonical tự tham chiếu cho từng URL biến thể.

Ví dụ:

~~~text
/products/phone-model-b-128gb-blue/
/products/phone-model-b-512gb-blue/
~~~

Mỗi trang có thể khai báo canonical về chính URL chuẩn của nó. Trang phải thể hiện đúng dung lượng, màu, giá, ảnh, SKU và tình trạng tương ứng.

### Trường hợp 3: URL trùng do tham số không quan trọng

Ví dụ:

~~~text
/products/shirt-a/?color=black&utm_source=newsletter
/products/shirt-a/?utm_source=affiliate&color=black
~~~

Nếu tham số tracking không thay đổi nội dung, canonical nên trỏ tới URL sạch tương ứng với trạng thái nội dung. Cần chuẩn hóa thứ tự tham số và không để tracking tạo hàng loạt canonical khác nhau.

### Trường hợp 4: Bộ lọc và sắp xếp

Các URL sort, filter và view thường tạo nhiều tổ hợp. Phần lớn không cần index riêng. Hãy chọn chiến lược phù hợp:

- URL lọc không có giá trị tìm kiếm riêng có thể canonical về trang danh mục chuẩn.
- Landing page lọc được tuyển chọn và có nhu cầu tìm kiếm có thể có URL chuẩn riêng.
- URL sắp xếp thường nên canonical về danh mục hoặc trang lọc tương ứng, vì thứ tự sản phẩm không tạo nội dung tìm kiếm mới.
- Các trạng thái UI như grid/list không nên tạo trang index riêng.

Không canonical tất cả URL filter về trang chủ hoặc một danh mục không tương đương.

### Ma trận canonical

| Loại URL | Canonical thường phù hợp | Ghi chú |
|---|---|---|
| Trang sản phẩm chuẩn | Self-canonical | Nếu là trang indexable |
| Biến thể độc lập có intent riêng | Self-canonical | Nội dung và dữ liệu đúng variant |
| Biến thể chỉ là UI state | URL sản phẩm cha | Khi nội dung gần như trùng |
| Tracking parameters | URL sạch tương ứng | Không thay đổi nội dung |
| Sort order | Danh mục/lọc chuẩn | Thứ tự không tạo landing page riêng |
| Filter tổ hợp không được chọn index | Danh mục hoặc trang lọc chuẩn tương ứng | Kiểm soát crawl |
| Landing page filter được tuyển chọn | Self-canonical | Có nội dung và nhu cầu riêng |
| URL cũ đã chuyển vĩnh viễn | Redirect tới URL mới | Không dùng canonical thay redirect khi URL đã chuyển |

## 7. Canonical là tín hiệu, không phải giải pháp cho mọi URL

Canonical là một trong các tín hiệu hợp nhất URL. Nó không thay thế việc thiết kế cấu trúc URL, liên kết nội bộ hoặc redirect.

### Canonical và redirect

- Canonical phù hợp khi nhiều URL vẫn truy cập được nhưng website muốn chỉ định phiên bản đại diện.
- Redirect 301/308 phù hợp khi URL cũ đã chuyển sang URL mới và không cần tiếp tục phục vụ nội dung cũ.
- Không giữ nhiều URL cũ hoạt động mãi rồi chỉ dựa vào canonical nếu thực tế URL đã bị thay thế.

### Canonical và noindex

Noindex yêu cầu công cụ tìm kiếm không lập chỉ mục trang sau khi crawl và đọc được chỉ thị. Canonical gợi ý URL đại diện. Không dùng hai cơ chế như thể chúng có cùng ý nghĩa.

Nếu muốn hợp nhất các URL trùng lặp, canonical thường là tín hiệu phù hợp. Nếu muốn một trang không xuất hiện trong index vì lý do riêng, noindex có thể được cân nhắc. Không thêm noindex cho URL mà vẫn kỳ vọng Google hợp nhất tín hiệu qua canonical về trang khác.

### Canonical và robots.txt

Robots.txt kiểm soát crawl, không phải công cụ chọn canonical. Nếu chặn crawler truy cập URL, crawler có thể không đọc được canonical trên trang đó. Không dùng robots.txt để xử lý duplicate URL khi mục tiêu là để Google nhìn thấy canonical.

### Canonical và sitemap

Sitemap nên liệt kê URL chuẩn mà website muốn được xem xét lập chỉ mục. Không đưa mọi URL filter hoặc trạng thái UI vào sitemap chỉ vì chúng tồn tại.

### Canonical và internal links

Internal links nên trỏ tới URL chuẩn. Nếu menu, breadcrumb, sản phẩm liên quan và nội dung chính liên tục trỏ tới URL biến thể không chuẩn, tín hiệu canonical có thể trở nên không nhất quán.

## 8. Điều kiện của một canonical hợp lệ

Trước khi khai báo canonical, kiểm tra:

- URL đích trả HTTP 200.
- URL đích có thể crawl và index theo mục tiêu.
- URL đích không redirect sang URL khác.
- Nội dung URL đích đại diện đúng cho nhóm trang.
- Không có canonical chain hoặc canonical loop.
- Canonical dùng URL tuyệt đối và đúng protocol/hostname.
- Không khai báo nhiều canonical mâu thuẫn.
- HTML và HTTP header không chỉ tới các URL khác nhau.
- Internal links và sitemap nhất quán với canonical.
- Trang biến thể không khai báo canonical tới một sản phẩm khác không tương đương.

### Canonical tự tham chiếu

Một trang indexable thường nên có canonical tự tham chiếu để xác định URL chuẩn của chính nó. Điều này hữu ích khi URL có thể được truy cập qua tham số tracking hoặc biến thể routing. Tuy nhiên, phải xác định URL sạch thực sự và không tạo canonical sai cho các biến thể độc lập.

### Canonical tuyệt đối

Ví dụ:

~~~html
<link rel="canonical" href="https://shop.example.com/products/shirt-a/black/">
~~~

Dùng URL tuyệt đối giúp giảm mơ hồ giữa protocol, hostname và đường dẫn.

### Không tạo canonical động sai

Canonical cần được render theo URL thực tế và quyết định index. Nếu template luôn in canonical về trang sản phẩm cha, mọi biến thể sẽ bị hợp nhất dù có trang riêng. Nếu template luôn self-canonical, hàng loạt filter và tracking URL có thể trở thành URL indexable ngoài ý muốn.

## 9. URL biến thể có thể chia sẻ và tải trực tiếp

Một URL biến thể có giá trị với người dùng khi nó mở đúng lựa chọn mà họ muốn xem.

### Deep linking

Khi người dùng sao chép URL màu xanh hoặc dung lượng 512 GB, người nhận mở URL phải thấy đúng biến thể. Không nên yêu cầu người dùng chọn lại từ đầu.

### Điều hướng trình duyệt

Kiểm tra:

- Back/forward khôi phục lựa chọn trước.
- Refresh không làm mất biến thể.
- Mở URL trong tab mới vẫn hiển thị đúng.
- Chia sẻ URL giữ đúng trạng thái.
- Không có phụ thuộc vào session hoặc local state không được đồng bộ với URL.

### Server rendering và JavaScript

Nếu nội dung biến thể chỉ xuất hiện sau khi JavaScript chạy, cần bảo đảm:
- URL được server nhận diện đúng.
- HTML hoặc rendered DOM có nội dung phù hợp.
- Giá, SKU, availability và ảnh phản ánh biến thể.
- Crawler không nhận trang mặc định khác với người dùng.
- Không tạo nội dung khác nhau theo user-agent để thao túng.

### Trạng thái không hợp lệ

Nếu URL yêu cầu một biến thể không tồn tại:
- Trả trạng thái phù hợp hoặc chuyển tới biến thể gần nhất với thông báo rõ.
- Không hiển thị sản phẩm khác mà vẫn giữ URL cũ.
- Không trả trang lỗi giả dưới HTTP 200 nếu nội dung không tồn tại.
- Không canonical một URL không tồn tại về một biến thể không liên quan.

## 10. Kiểm soát URL từ bộ lọc và facet navigation

Trang danh mục thường có bộ lọc theo thương hiệu, màu, size, giá, đánh giá và tình trạng hàng. Nếu mọi tổ hợp đều crawlable, website có thể tạo một không gian URL rất lớn.

### URL phát sinh từ facet

Ví dụ:

~~~text
/category/shoes/?brand=a
/category/shoes/?brand=a&color=black
/category/shoes/?brand=a&color=black&size=42
/category/shoes/?brand=a&color=black&size=42&sort=price_asc
~~~

Một số URL có thể có nhu cầu riêng, nhưng phần lớn tổ hợp không cần tạo trang indexable.

### Phân loại facet

| Facet | Giá trị có thể có | Cách xử lý |
|---|---|---|
| Brand | Thương hiệu cụ thể | Có thể tạo landing page nếu có demand |
| Color | Màu phổ biến | Chọn lọc theo nhu cầu và nội dung |
| Size | Size cụ thể | Thường là lựa chọn UI; đánh giá theo ngành |
| Price range | Khoảng giá tùy chỉnh | Hạn chế tổ hợp vô hạn |
| Rating | Số sao | Thường không cần index |
| Availability | Còn hàng | Trạng thái thay đổi, thường không phải landing page |
| Sort | Giá tăng dần, phổ biến | Không tạo nội dung tìm kiếm mới |
| View | Grid/list | Trạng thái UI |

### Allowlist landing page

Có thể xây dựng danh sách landing page được phép index:
- Danh mục có nhu cầu tìm kiếm riêng.
- Thương hiệu quan trọng.
- Nhóm sản phẩm được tuyển chọn.
- Một số tổ hợp thuộc tính có nhu cầu rõ và nội dung đủ hữu ích.

Những tổ hợp khác không cần được đưa vào sitemap hoặc điều hướng crawl như landing page.

### Giới hạn tổ hợp

- Chuẩn hóa thứ tự tham số.
- Giới hạn giá trị không hợp lệ.
- Tránh sinh URL cho mọi tổ hợp tùy ý.
- Không tạo URL mới khi người dùng chỉ mở/đóng filter.
- Dùng quy tắc canonical/noindex phù hợp cho URL không index.
- Giữ đường dẫn tới các landing page được tuyển chọn.

## 11. Internal links cho trang cha và biến thể

Internal links giúp người dùng và crawler khám phá sản phẩm. Cấu trúc link cần phản ánh chiến lược index.

### Từ danh mục tới sản phẩm

Danh mục nên liên kết tới URL sản phẩm chuẩn hoặc landing page biến thể được chọn. Tránh liên kết ngẫu nhiên tới hàng loạt URL có tham số UI.

### Từ trang cha tới biến thể

Nếu biến thể có URL riêng:
- Dùng link hoặc điều khiển có thể tạo URL trực tiếp.
- Hiển thị lựa chọn màu/dung lượng rõ ràng.
- Cung cấp URL có thể chia sẻ.
- Giữ anchor hoặc ngữ cảnh đủ mô tả.
- Đảm bảo variant page liên kết ngược về nhóm sản phẩm.

### Từ biến thể tới trang cha

Breadcrumb và liên kết sản phẩm liên quan giúp người dùng trở lại nhóm sản phẩm. Nếu trang cha là landing page tổng hợp, liên kết cần trỏ tới URL chuẩn của trang cha.

### Không tạo liên kết tới mọi tổ hợp vô nghĩa

Nếu một sản phẩm có 12 màu và 8 size, hệ thống không nhất thiết phải tạo liên kết cho mọi tổ hợp nếu một số tổ hợp không có hàng hoặc không tồn tại. Chỉ liên kết tới biến thể thực tế có thể truy cập.

## 12. Sitemap cho biến thể sản phẩm

Sitemap nên phản ánh URL chuẩn và có giá trị index.

### Khi biến thể có URL indexable riêng

Có thể đưa từng URL biến thể vào sitemap nếu:
- URL trả 200.
- Có canonical tự tham chiếu.
- Nội dung thể hiện đúng biến thể.
- Không bị noindex hoặc chặn crawl.
- Có nhu cầu và giá trị riêng.
- Structured data phù hợp.

### Khi biến thể canonical về trang cha

Không cần đưa URL biến thể duplicate vào sitemap như một URL độc lập. Hãy đưa URL canonical của trang cha.

### Cập nhật sitemap

Khi:
- Thêm biến thể mới.
- Ngừng bán biến thể.
- Thay URL hoặc slug.
- Thay đổi canonical.
- Chuyển từ một trang cha sang nhiều URL variant.
- Hợp nhất các URL trùng lặp.

Sitemap không thay thế internal links và canonical. Cả ba cần thống nhất.

## 13. Structured data ProductGroup và Product variant

Với sản phẩm có nhiều biến thể, Schema.org có thể mô tả quan hệ giữa nhóm sản phẩm và từng Product variant.

### ProductGroup

ProductGroup đại diện cho nhóm các biến thể cùng một sản phẩm. Một số thuộc tính quan trọng:
- productGroupID: định danh nhóm ổn định.
- variesBy: thuộc tính mà các biến thể khác nhau, ví dụ color hoặc size.
- hasVariant: các Product thuộc nhóm.
- name và description: mô tả nhóm khi phù hợp.

### Product variant

Mỗi Product variant có thể mô tả:
- name.
- sku.
- gtin hoặc mpn nếu có.
- color, size, material hoặc thuộc tính phù hợp.
- image đúng biến thể.
- offers với giá, tiền tệ và availability.
- url của biến thể.
- isVariantOf để thể hiện quan hệ với ProductGroup nếu dùng cách biểu diễn đó.

Không điền GTIN, SKU, giá hoặc tồn kho giả định. Mỗi giá trị phải khớp hệ thống thương mại và nội dung người dùng nhìn thấy.

### Ví dụ JSON-LD

Ví dụ minh họa một nhóm áo có hai biến thể. URL, SKU, giá và dữ liệu là giả định; cần thay bằng thông tin thật trước khi dùng.

~~~json
{
  "@context": "https://schema.org",
  "@type": "ProductGroup",
  "name": "Áo thun mẫu A",
  "description": "Áo thun cotton cổ tròn, có các lựa chọn màu sắc và kích thước.",
  "productGroupID": "SHIRT-A",
  "variesBy": [
    "https://schema.org/color",
    "https://schema.org/size"
  ],
  "brand": {
    "@type": "Brand",
    "name": "Example"
  },
  "hasVariant": [
    {
      "@type": "Product",
      "name": "Áo thun mẫu A màu đen size M",
      "sku": "SHIRT-A-BLK-M",
      "color": "Đen",
      "size": "M",
      "image": [
        "https://shop.example.com/images/shirt-a-black-front.jpg"
      ],
      "url": "https://shop.example.com/products/shirt-a/black-m/",
      "offers": {
        "@type": "Offer",
        "price": "299000",
        "priceCurrency": "VND",
        "availability": "https://schema.org/InStock"
      }
    },
    {
      "@type": "Product",
      "name": "Áo thun mẫu A màu trắng size L",
      "sku": "SHIRT-A-WHT-L",
      "color": "Trắng",
      "size": "L",
      "image": [
        "https://shop.example.com/images/shirt-a-white-front.jpg"
      ],
      "url": "https://shop.example.com/products/shirt-a/white-l/",
      "offers": {
        "@type": "Offer",
        "price": "299000",
        "priceCurrency": "VND",
        "availability": "https://schema.org/OutOfStock"
      }
    }
  ]
}
~~~

### Kiểm tra tính nhất quán

- productGroupID giống nhau cho các biến thể thuộc cùng nhóm.
- variesBy phản ánh đúng thuộc tính biến thể.
- SKU và GTIN thuộc đúng biến thể.
- URL trong structured data mở đúng lựa chọn.
- Ảnh hiển thị đúng màu hoặc cấu hình.
- Giá và availability cập nhật theo biến thể.
- ProductGroup không gom các sản phẩm khác bản chất.
- JSON-LD khớp với nội dung hiển thị và dữ liệu backend.

Structured data giúp mô tả quan hệ sản phẩm; nó không thay thế URL, canonical hoặc nội dung trang. Markup hợp lệ cũng không bảo đảm có rich result.

## 14. Canonical và structured data phải nhất quán

Một trang có thể khai báo canonical về URL cha nhưng JSON-LD lại mô tả một Product variant với URL riêng. Điều này tạo tín hiệu không thống nhất nếu website không có chủ đích rõ.

### Trường hợp URL biến thể được index

- Canonical tự tham chiếu tới URL biến thể.
- Nội dung hiển thị đúng variant.
- Product hoặc ProductGroup markup có URL đúng.
- Internal links trỏ tới URL chuẩn.
- Sitemap có URL biến thể nếu đủ điều kiện.

### Trường hợp URL biến thể chỉ là UI state

- Canonical về trang sản phẩm chuẩn.
- Không đưa URL UI state vào sitemap.
- Structured data nên mô tả nội dung đại diện của trang chuẩn.
- Giá, ảnh hoặc availability không được mô tả sai với nội dung hiển thị.
- Không tạo một Product riêng trong markup cho trạng thái không có trang hoặc sản phẩm tương ứng.

### Tránh canonical mâu thuẫn

Ví dụ sai:
- URL /blue/ canonical về /red/.
- JSON-LD lại khai báo URL blue và ảnh red.
- Internal links trỏ sang URL khác.
- Sitemap liệt kê cả hai như trang chuẩn.

Cần đồng bộ URL, canonical, markup và dữ liệu thực tế.

## 15. Xử lý biến thể hết hàng và ngừng bán

Tình trạng tồn kho thay đổi thường xuyên. Không nên thay URL hoặc xóa trang ngay khi một biến thể tạm hết hàng.

### Hết hàng tạm thời

Nếu biến thể dự kiến có hàng lại:
- Giữ URL nếu trang vẫn hữu ích.
- Hiển thị trạng thái hết hàng rõ ràng.
- Cập nhật availability trong Offer.
- Đề xuất biến thể thay thế.
- Cho phép thông báo khi có hàng lại nếu phù hợp.
- Giữ canonical ổn định.

### Hết hàng lâu dài nhưng còn nhu cầu

Nếu người dùng vẫn tìm model hoặc biến thể:
- Giữ trang nếu còn thông tin hữu ích.
- Hiển thị trạng thái không còn hàng.
- Đề xuất sản phẩm thay thế tương đương.
- Không giả mạo availability InStock.
- Theo dõi nhu cầu và backlink.

### Ngừng bán vĩnh viễn

Có thể:
- Redirect tới sản phẩm thay thế gần nhất nếu đáp ứng cùng nhu cầu.
- Redirect về trang cha nếu trang cha thực sự là điểm đến phù hợp.
- Trả 404/410 nếu không còn nội dung thay thế hữu ích.
- Giữ trang lưu trữ nếu có giá trị tham khảo và được đánh dấu rõ.

Không redirect mọi biến thể đã ngừng bán về trang chủ. Redirect không liên quan có thể gây trải nghiệm xấu và không giúp hợp nhất đúng tín hiệu.

### Biến thể quay lại

Nếu biến thể được bán lại, URL cũ có thể được giữ để tránh tạo URL mới không cần thiết. Kiểm tra canonical, availability, giá và sitemap sau khi cập nhật.

## 16. Biến thể theo thị trường và ngôn ngữ

Một sản phẩm có thể có giá, tên gọi, cấu hình hoặc availability khác nhau theo thị trường.

### Không gộp các thị trường khác nhau bằng canonical

Nếu trang Việt Nam và trang thị trường khác có giá, điều kiện giao hàng hoặc nội dung địa phương riêng, không tự động canonical tất cả về một URL toàn cầu. Hãy đánh giá quan hệ nội dung và dùng hreflang khi các trang là phiên bản ngôn ngữ/khu vực tương đương.

### Hreflang và biến thể

- Mỗi phiên bản ngôn ngữ cần URL ổn định.
- Các URL hreflang phải trỏ tới trang tương đương đúng thị trường.
- Canonical nên nhất quán với phiên bản mà trang đại diện.
- Không dùng hreflang để hợp nhất các biến thể sản phẩm khác nhau.
- Giá, tiền tệ và availability phải phản ánh thị trường tương ứng.

### Thay đổi giá và tiền tệ

Giá biến động không nhất thiết cần URL riêng. Nếu cùng một trang thay giá theo thị trường hoặc vị trí, cần kiểm soát cache và nội dung hiển thị. Nếu thị trường có landing page riêng, URL phải phản ánh rõ locale và canonical/hreflang phù hợp.

## 17. Kiểm soát crawl cho hàng nghìn biến thể

Website lớn có thể có hàng triệu URL kết hợp sản phẩm, màu, size, filter, sort và tracking. Không phải URL nào cũng nên được crawl thường xuyên.

### Xác định URL ưu tiên

Ưu tiên:
- Trang sản phẩm chuẩn.
- Biến thể có nhu cầu tìm kiếm rõ.
- Landing page thương hiệu/danh mục được tuyển chọn.
- URL có nội dung độc lập và đang kinh doanh.
- Trang có giá trị chuyển đổi và thông tin đầy đủ.

### Giảm URL không cần thiết

- Chuẩn hóa query parameters.
- Hạn chế tổ hợp filter vô hạn.
- Không sinh URL cho mọi thao tác UI.
- Tránh calendar, sort hoặc session parameter tạo không gian crawl lớn.
- Dùng internal links có chọn lọc.
- Không đưa URL duplicate vào sitemap.
- Dùng canonical/noindex phù hợp sau khi xác định mục tiêu.
- Theo dõi log để biết crawler đang tiêu tốn request ở đâu.

### Faceted navigation

Bộ lọc có thể hữu ích cho người dùng nhưng tạo nhiều URL. Thiết kế cần xác định:
- Facet nào có demand.
- Facet nào có thể tạo landing page riêng.
- Facet nào chỉ phục vụ điều hướng.
- Thứ tự tham số có được chuẩn hóa không.
- Tổ hợp nào nên được crawl.
- Trang nào có thể index.

Không chặn hàng loạt URL bằng robots.txt trước khi xác định chúng có canonical hoặc tín hiệu cần crawler đọc hay không.

## 18. Kiểm tra URL và canonical bằng crawler

Crawl website bằng cấu hình gần với Googlebot smartphone khi phù hợp. Xuất các trường:
- URL.
- Status code.
- Redirect target.
- Canonical khai báo.
- Canonical được phát hiện.
- Robots meta và X-Robots-Tag.
- Title và H1.
- Product SKU/variant ID nếu crawler trích xuất được.
- Internal inlinks.
- Sitemap inclusion.
- Structured data types.
- Availability và giá nếu có thể trích xuất.

### Các kiểm tra tự động

1. URL có nhiều canonical khác nhau không?
2. Canonical có trỏ tới URL 404 hoặc redirect không?
3. Trang indexable có self-canonical đúng không?
4. URL biến thể có canonical về trang cha ngoài ý muốn không?
5. URL filter có được đưa vào sitemap không?
6. Internal links có trỏ tới URL non-canonical không?
7. Canonical chain hoặc loop có tồn tại không?
8. JSON-LD variant URL có khớp URL trang không?
9. Trang variant có trả đúng nội dung khi truy cập trực tiếp không?
10. URL có tạo nhiều bản sao do thứ tự query parameters không?

### Ví dụ báo cáo

| URL | Canonical | Index intent | Kết quả |
|---|---|---|---|
| /products/shirt-a/ | Self | Index | PASS |
| /products/shirt-a/black-m/ | Self | Index | PASS nếu có nội dung riêng |
| /products/shirt-a/?tab=reviews | /products/shirt-a/ | UI state | PASS |
| /products/shirt-a/?sort=price | /products/shirt-a/ | Sort state | PASS |
| /products/shirt-a/blue-m/ | /products/shirt-a/black-m/ | Index variant | FAIL nếu hai biến thể khác nhau |
| /products/shirt-a/?utm_source=x | URL sạch tương ứng | Tracking | PASS |

Báo cáo cần có ngữ cảnh. Một canonical về trang cha không phải lúc nào cũng lỗi; nó chỉ sai khi URL cần đại diện cho nội dung độc lập hoặc URL đích không tương đương.

## 19. Quy trình thiết kế URL và canonical

~~~mermaid
flowchart TD
    A[Kiểm kê sản phẩm và thuộc tính biến thể] --> B[Phân loại variant, UI state và facet]
    B --> C{Biến thể có nhu cầu và nội dung độc lập?}
    C -- Có --> D[Thiết kế URL riêng và self-canonical]
    C -- Không --> E[Dùng URL cha và canonical hợp nhất]
    D --> F[Đồng bộ ProductGroup/Product data]
    E --> G[Chuẩn hóa query và trạng thái UI]
    F --> H[Internal links và sitemap]
    G --> H
    H --> I[Crawl, render và kiểm tra canonical]
    I --> J{URL, nội dung và tín hiệu nhất quán?}
    J -- Không --> K[Sửa URL, canonical, markup hoặc link]
    K --> I
    J -- Có --> L[Theo dõi index, traffic và chuyển đổi]
~~~

### Bước 1: Lập inventory

Ghi nhận sản phẩm, biến thể, SKU, thuộc tính, URL hiện tại, trạng thái index, traffic và tồn kho.

### Bước 2: Đánh giá nhu cầu

Nghiên cứu truy vấn theo model, màu, size, dung lượng hoặc cấu hình. Đối chiếu SERP và mục đích tìm kiếm.

### Bước 3: Chọn mô hình URL

Quyết định path, query hoặc một URL chung. Định nghĩa URL cho sản phẩm cha, variant và UI state.

### Bước 4: Đặt quy tắc canonical

Xác định URL nào self-canonical, URL nào canonical về trang cha và URL nào cần redirect.

### Bước 5: Đồng bộ hệ thống

Cập nhật backend, template, internal links, sitemap, ProductGroup markup, breadcrumb và các thành phần liên quan.

### Bước 6: Kiểm thử

Kiểm tra truy cập trực tiếp, render, response, canonical, structured data, URL filter và trạng thái tồn kho.

### Bước 7: Theo dõi

Theo dõi index, impressions, clicks, organic landing pages, crawl requests, conversion và lỗi URL sau triển khai.

## 20. Ví dụ thực hành: sản phẩm có màu và dung lượng

Một cửa hàng bán điện thoại Model Z có các lựa chọn:
- Màu đen, xanh và bạc.
- Dung lượng 128 GB và 256 GB.
- Giá khác nhau theo dung lượng.
- Hình ảnh khác nhau theo màu.
- SKU riêng cho mỗi tổ hợp.

### Phân tích nhu cầu

Người dùng thường tìm:
- Điện thoại Model Z.
- Điện thoại Model Z 256 GB.
- Điện thoại Model Z màu xanh.
- Giá điện thoại Model Z 128 GB.

Các truy vấn cho thấy dung lượng và màu có thể ảnh hưởng quyết định. Tuy nhiên, nhóm cần kiểm tra SERP, lượng nhu cầu và nội dung có thể cung cấp cho từng trang.

### Mô hình URL đề xuất

Nếu từng biến thể được xác định là landing page hữu ích:

~~~text
/products/model-z/
/products/model-z/128gb-black/
/products/model-z/128gb-blue/
/products/model-z/256gb-black/
/products/model-z/256gb-blue/
~~~

Mỗi URL biến thể mở đúng màu và dung lượng, có SKU, ảnh, giá và availability tương ứng.

### Canonical

- Trang tổng quan sản phẩm: self-canonical.
- Mỗi biến thể indexable: self-canonical.
- URL tracking: canonical về URL sạch tương ứng.
- Tab, gallery state hoặc sort: canonical về URL nội dung chuẩn.
- Tổ hợp không tồn tại: trả trạng thái phù hợp, không tạo trang giả.

### Structured data

ProductGroup đại diện nhóm Model Z. Các Product variant có SKU, color, storage, image, URL và Offer phù hợp. Không dùng chung một giá hoặc availability cho mọi variant nếu thực tế khác nhau.

### Tiêu chí nghiệm thu

| Kiểm tra | Kết quả cần đạt |
|---|---|
| Mở URL variant | Đúng màu và dung lượng |
| Refresh/share | Giữ đúng variant |
| Canonical | Self-canonical cho variant được index |
| Internal links | Trỏ tới URL chuẩn |
| Sitemap | Chỉ gồm URL indexable |
| ProductGroup | Nhóm đúng variant |
| Offer | Giá và availability chính xác |
| UI state | Không tạo URL indexable không cần thiết |

## 21. Ví dụ thực hành: size chỉ là lựa chọn giao diện

Một cửa hàng bán áo có nhiều size S, M, L, XL. Các size có cùng giá, mô tả, hình ảnh và không có nhu cầu tìm kiếm riêng đáng kể. Người mua chỉ cần chọn size để thêm giỏ.

### Mô hình

Dùng một URL sản phẩm:

~~~text
/products/t-shirt-basic/
~~~

Khi người dùng chọn size, UI cập nhật trạng thái lựa chọn. Nếu cần URL để chia sẻ lựa chọn, có thể dùng query parameter nhưng canonical vẫn trỏ về URL sản phẩm chuẩn nếu trạng thái đó không phải landing page riêng.

### Lý do

- Không tạo trang gần như giống nhau cho từng size.
- Tránh hàng loạt URL indexable.
- Giữ nội dung sản phẩm tập trung.
- Người dùng vẫn có thể chọn size trong cùng trang.
- Canonical và sitemap đơn giản.

### Kiểm tra

- Trang hiển thị đầy đủ size có sẵn.
- Lựa chọn size được lưu đúng khi thêm giỏ.
- Không tạo URL mới cho mọi click nếu không cần.
- Nếu có query state, canonical về URL sản phẩm.
- Structured data không khai báo sai SKU hoặc availability.

## 22. Migration từ một URL cha sang URL riêng cho biến thể

Đôi khi website thay đổi chiến lược: trước đây mọi biến thể nằm trên một URL, nay cần URL riêng để phục vụ search demand. Đây là thay đổi kiến trúc, cần triển khai có kiểm soát.

### Trước migration

~~~text
/products/phone-z/?color=blue&storage=256
~~~

### Sau migration

~~~text
/products/phone-z/256gb-blue/
~~~

### Các bước

1. Lập danh sách biến thể được chọn để có URL riêng.
2. Xác định URL mới và dữ liệu variant tương ứng.
3. Cập nhật template để render đúng variant.
4. Thiết lập canonical cho URL mới theo chiến lược index.
5. Cập nhật internal links, sitemap và structured data.
6. Chọn redirect cho URL cũ nếu URL cũ được thay thế hoàn toàn.
7. Với query URL còn cần hỗ trợ trạng thái UI, bảo đảm canonical và mapping đúng.
8. Crawl lại và kiểm tra redirect chain.
9. Theo dõi index và traffic theo từng biến thể.

Không redirect mọi query URL về trang cha nếu query URL đại diện cho biến thể có giá trị và cần chuyển sang URL mới tương ứng.

## 23. Migration từ nhiều URL biến thể về một URL chuẩn

Nếu website có quá nhiều trang gần trùng nhau và không có nhu cầu tìm kiếm riêng, có thể hợp nhất về trang sản phẩm cha.

### Các bước

- Kiểm kê URL variant và traffic.
- Xác định trang cha có thể đáp ứng toàn bộ lựa chọn.
- Đưa lựa chọn và thông tin cần thiết lên trang cha.
- Cập nhật canonical của URL duplicate nếu vẫn cần truy cập.
- Redirect URL đã bị loại bỏ khi phù hợp.
- Cập nhật internal links và sitemap.
- Giữ thông tin SKU, giá, tồn kho và hình ảnh trong UI.
- Kiểm tra các backlink hoặc campaign còn dùng URL cũ.

### Cảnh báo

Không hợp nhất một trang biến thể có nội dung và nhu cầu riêng về một trang cha không cung cấp thông tin tương đương. Trước migration, cần đánh giá organic traffic, backlink, conversion và khả năng đáp ứng intent.

## 24. Mẫu quản lý URL và canonical cho biến thể

~~~text
PRODUCT GROUP
- Product group ID:
- Parent product URL:
- Parent canonical:
- Product name:
- Primary search intent:

VARIANT
- Variant ID:
- SKU:
- GTIN/MPN:
- Color:
- Size/storage/material:
- Price:
- Availability:
- Variant URL:
- Canonical URL:
- Index decision:
- Search demand evidence:
- Unique content:
- Image URL:

URL RULES
- Path/query model:
- Parameter order:
- Tracking parameter handling:
- UI state handling:
- Filter policy:
- Sort policy:
- Invalid variant behavior:

DISCOVERY
- Internal links:
- Breadcrumb:
- Sitemap inclusion:
- Structured data:
- Hreflang/market:

MIGRATION
- Old URL:
- New URL:
- Redirect:
- Rollout:
- Validation:
- Owner:
- Review date:
~~~

## 25. Những lỗi thường gặp

- **Mọi biến thể đều có URL indexable:** tạo hàng loạt trang gần trùng lặp.
- **Mọi biến thể đều canonical về cha:** có thể làm mất trang có nhu cầu tìm kiếm riêng.
- **Self-canonical cho mọi filter:** khiến tổ hợp vô hạn có thể được index.
- **Canonical tới trang không tương đương:** làm sai tín hiệu nội dung.
- **Canonical đích trả redirect hoặc lỗi:** tín hiệu không ổn định.
- **Canonical chain/loop:** gây khó cho hệ thống hợp nhất URL.
- **Robots chặn URL trước khi crawler đọc canonical:** crawler không thấy tín hiệu cần thiết.
- **Noindex và canonical dùng lẫn mục đích:** không có chiến lược hợp nhất rõ.
- **Internal links trỏ tới URL không chuẩn:** tạo tín hiệu mâu thuẫn.
- **Sitemap liệt kê URL duplicate:** giảm chất lượng danh sách URL ưu tiên.
- **URL variant không mở đúng lựa chọn:** người dùng refresh hoặc chia sẻ bị sai trạng thái.
- **Dùng fragment cho variant cần index:** crawler không nhận được một URL trang riêng theo cách mong muốn.
- **Query parameter không được chuẩn hóa:** tạo nhiều URL cho cùng một biến thể.
- **Tham số tracking tạo bản sao:** crawl và analytics bị phân mảnh.
- **ProductGroup gom sai sản phẩm:** các biến thể không cùng nhóm bị gộp.
- **SKU, giá hoặc availability không khớp:** structured data gây hiểu nhầm.
- **Xóa trang ngay khi hết hàng:** mất nội dung, backlink và nhu cầu còn tồn tại.
- **Redirect mọi sản phẩm cũ về trang chủ:** không giữ tương đương nội dung.
- **Không kiểm tra sau migration:** URL cũ, canonical và sitemap không đồng bộ.

## Checklist thiết kế URL và canonical cho biến thể

- [ ] Đã kiểm kê sản phẩm cha và toàn bộ biến thể thực tế.
- [ ] Đã phân biệt variant với UI state và facet filters.
- [ ] Đã nghiên cứu nhu cầu tìm kiếm theo thuộc tính biến thể.
- [ ] Có tiêu chí rõ để quyết định biến thể nào cần URL riêng.
- [ ] URL path/query có quy tắc ổn định và nhất quán.
- [ ] URL variant mở trực tiếp đúng lựa chọn và có thể chia sẻ.
- [ ] Canonical phản ánh đúng quyết định index của từng URL.
- [ ] Trang indexable có canonical hợp lệ và phù hợp.
- [ ] URL duplicate không được đưa vào sitemap.
- [ ] Internal links trỏ tới URL chuẩn.
- [ ] Không dùng robots.txt thay canonical.
- [ ] Không dùng noindex và canonical như cùng một chỉ thị.
- [ ] Filter, sort và tracking parameters được kiểm soát.
- [ ] ProductGroup/Product variant markup khớp dữ liệu thật.
- [ ] SKU, GTIN, giá, ảnh và availability chính xác.
- [ ] Hết hàng và ngừng bán có chính sách URL rõ.
- [ ] Phiên bản thị trường/ngôn ngữ có canonical và hreflang phù hợp.
- [ ] Redirect map giữ tương đương nội dung và không có chain/loop.
- [ ] Đã crawl, render và kiểm tra URL sau triển khai.
- [ ] Có theo dõi index, traffic, conversion và lỗi URL theo variant.

## Ghi nhớ

Hãy bắt đầu từ mô hình sản phẩm và nhu cầu tìm kiếm để phân biệt biến thể thực với trạng thái giao diện. Biến thể có intent, nội dung và dữ liệu riêng có thể cần URL riêng cùng self-canonical; lựa chọn chỉ phục vụ UI thường nên dùng chung URL sản phẩm và canonical về trang chuẩn. URL path hoặc query đều có thể dùng nếu ổn định, mở đúng biến thể và được kiểm soát. Canonical là tín hiệu hợp nhất, không thay thế redirect, noindex, robots hoặc internal links. Sitemap chỉ nên chứa URL chuẩn có giá trị index; ProductGroup và Product variant phải khớp SKU, giá, ảnh và availability thực tế. Khi hết hàng hoặc migration, giữ quan hệ URL có ý nghĩa, chuyển hướng tới nội dung tương đương và kiểm tra lại toàn bộ tín hiệu. Cấu trúc tốt giúp người mua chia sẻ đúng lựa chọn, crawler tập trung vào trang có giá trị và website duy trì kiến trúc thương mại điện tử nhất quán khi danh mục mở rộng.
