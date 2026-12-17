# Tối ưu tên tệp, văn bản thay thế và ngữ cảnh xung quanh ảnh

Hình ảnh có thể giúp người dùng hiểu sản phẩm, nhận diện địa điểm, làm theo hướng dẫn hoặc tiếp cận thông tin mà văn bản khó truyền tải. Chúng cũng có thể trở thành điểm bắt đầu của một lượt truy cập từ Google Images hoặc phần hình ảnh trong kết quả tìm kiếm. Để công cụ tìm kiếm hiểu ảnh, website cần cung cấp tín hiệu rõ ràng từ chính tệp ảnh, HTML, văn bản thay thế và nội dung của trang chứa ảnh.

Ba yếu tố trong bài học này có vai trò khác nhau:

- **Tên tệp** cung cấp một gợi ý ngắn về chủ đề của ảnh. Google xem đây là tín hiệu nhẹ, vì vậy tên tệp có ích nhưng không thay thế nội dung và alt.
- **Văn bản thay thế (alt text)** mô tả thông tin hoặc chức năng của ảnh. Nó hỗ trợ công cụ tìm kiếm hiểu ảnh và giúp người dùng trình đọc màn hình tiếp cận nội dung.
- **Ngữ cảnh xung quanh ảnh** gồm tiêu đề, đoạn văn, chú thích, nội dung trang và vị trí ảnh. Ngữ cảnh giúp xác định ảnh đang minh họa cho chủ đề nào và có ý nghĩa gì trong trang.

Tối ưu ảnh không phải là lặp từ khóa trong tên tệp và alt. Mục tiêu là làm cho ảnh dễ được phát hiện, dễ hiểu, hữu ích với người đọc và được đặt trong một trang có nội dung liên quan.

Bài học này thuộc chương **SEO hình ảnh** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung hướng dẫn cách đặt tên tệp mô tả, viết alt theo mục đích ảnh, phân biệt ảnh thông tin, ảnh trang trí và ảnh chức năng, sử dụng caption và ngữ cảnh, xử lý ảnh liên kết và biểu đồ, triển khai HTML để crawler phát hiện ảnh, quản lý URL ảnh và image sitemap, rồi kiểm tra chất lượng bằng quy trình audit.

## 1. Công cụ tìm kiếm hiểu nội dung ảnh bằng cách nào?

Ảnh là tài nguyên trực quan, không có cấu trúc ngôn ngữ phong phú như một trang HTML. Google có thể kết hợp nhiều nguồn để xác định chủ đề và ngữ cảnh của ảnh:

- Nội dung hình ảnh và các hệ thống phân tích hình ảnh.
- Tên tệp và URL ảnh.
- Thuộc tính alt của phần tử img.
- Nội dung văn bản trên trang.
- Tiêu đề, đoạn văn và chú thích gần ảnh.
- Tiêu đề trang và metadata.
- Dữ liệu có cấu trúc và metadata chọn ảnh đại diện.
- Khả năng truy cập, tải và xử lý tài nguyên.

Không có một trường đơn lẻ nào bảo đảm ảnh được index hoặc xuất hiện cho một truy vấn cụ thể. Google kết hợp các tín hiệu và tự động chọn hình ảnh phù hợp với kết quả tìm kiếm.

### Ví dụ về cùng một ảnh trong hai ngữ cảnh

Giả sử một ảnh chụp máy pha cà phê màu đen.

**Trang A:** bài viết hướng dẫn vệ sinh máy pha cà phê. Ảnh được đặt dưới tiêu đề “Tháo và vệ sinh khay chứa bã”.

**Trang B:** trang danh mục máy pha cà phê gia đình. Ảnh được đặt dưới tiêu đề “Máy pha cà phê bán tự động”.

Ảnh có thể giống nhau, nhưng vai trò và ngữ cảnh khác nhau. Alt và phần văn bản gần ảnh nên giúp người đọc hiểu ảnh đang minh họa điều gì trong từng trang. Nếu ảnh chỉ là ảnh sản phẩm, không nên mô tả nó như một bước vệ sinh chỉ vì trang A đang nói về vệ sinh.

### Tín hiệu nào quan trọng hơn?

Tên tệp là gợi ý nhẹ. Alt là thuộc tính quan trọng để cung cấp mô tả bằng văn bản và hỗ trợ khả năng tiếp cận. Nội dung trang cùng các tín hiệu trực quan giúp đặt ảnh vào đúng ngữ cảnh.

Không nên xem SEO hình ảnh như một công thức cộng điểm gồm tên tệp, alt và caption. Các yếu tố cần thống nhất để mô tả đúng ảnh và nội dung mà người dùng đang xem.

## 2. Đặt tên tệp ảnh ngắn gọn và mô tả đúng nội dung

Tên tệp là một phần của URL ảnh. Tên tệp rõ ràng giúp con người quản lý thư viện ảnh và cung cấp cho công cụ tìm kiếm một gợi ý nhẹ về chủ đề.

### Tên tệp nên có đặc điểm gì?

- Ngắn gọn nhưng đủ phân biệt ảnh.
- Mô tả đối tượng hoặc hành động chính.
- Dùng từ ngữ tự nhiên, đúng nội dung.
- Các từ được ngăn cách bằng dấu gạch ngang để dễ đọc.
- Tránh tên mặc định như IMG_001.jpg, DSC00045.png hoặc image1.webp.
- Tránh lặp một từ khóa nhiều lần.
- Phần mở rộng phải khớp định dạng tệp thực tế.
- Không đưa thông tin không nhìn thấy hoặc không được xác minh vào tên.

Ví dụ:

| Tên tệp kém mô tả | Tên tệp rõ hơn |
|---|---|
| IMG_001.jpg | may-pha-ca-phe-abc-mat-truoc.jpg |
| image1.webp | huong-dan-ve-sinh-luoi-loc.webp |
| product-final-new2.png | ghe-cong-thai-hoc-lung-luoi.png |
| photo123.jpg | vuon-hoa-cuc-trang-da-lat.jpg |
| banner.jpg | lich-khai-giang-khoa-seo-thang-12.jpg |

Tên tệp rõ giúp người quản trị nhận diện nội dung ngay trong thư viện media, đồng thời cung cấp thêm ngữ cảnh cho công cụ tìm kiếm.

### Dùng từ mô tả thay vì chuỗi từ khóa

Giả sử ảnh cho thấy một chiếc ghế công thái học màu đen, có tựa đầu và phần lưng lưới.

Tên tệp phù hợp:

~~~text
ghe-cong-thai-hoc-lung-luoi-tua-dau.webp
~~~

Tên tệp không phù hợp:

~~~text
ghe-cong-thai-hoc-ghe-van-phong-ghe-gia-re-ghe-tot-mua-ghe.webp
~~~

Tên thứ hai lặp các cụm tìm kiếm và không giúp phân biệt ảnh. Không cần đưa mọi từ khóa mục tiêu vào tên tệp.

### Không cần ép tên tệp dài

Tên tệp không phải nơi chứa mô tả đầy đủ của ảnh. Nếu cần giải thích nhiều chi tiết, hãy dùng alt, caption và nội dung trang.

Ví dụ:

~~~text
may-pha-ca-phe-abc-mat-truoc.webp
~~~

đủ để nhận diện ảnh. Không cần đổi thành một đoạn dài mô tả mọi nút điều khiển, màu sắc, kích thước và tính năng.

### Tên tệp có thể tự động hóa

Website có hàng nghìn ảnh có thể tạo tên theo quy tắc từ CMS hoặc hệ thống quản lý tài sản số.

Một quy tắc có thể gồm:

- Loại nội dung.
- Tên thực thể hoặc mã sản phẩm dễ đọc.
- Góc chụp hoặc biến thể.
- Định dạng ảnh.

Ví dụ:

~~~text
san-pham-may-pha-ca-phe-abc-mat-truoc.webp
san-pham-may-pha-ca-phe-abc-mat-ben.webp
san-pham-may-pha-ca-phe-abc-binh-nuoc.webp
~~~

Không để tên tự động sinh ra chỉ gồm mã database hoặc timestamp nếu có thể tạo tên mô tả. Nếu tên tệp được tạo từ dữ liệu sản phẩm, cần có bước kiểm tra để tránh chuỗi rỗng, tên sai hoặc trùng lặp khó phân biệt.

## 3. Quản lý tên tệp khi website dùng nhiều ngôn ngữ

Tên tệp nên phù hợp với ngôn ngữ và thị trường mà ảnh phục vụ. Nếu website có các phiên bản ảnh được bản địa hóa, có thể dịch tên tệp theo ngôn ngữ tương ứng.

Ví dụ:

~~~text
vi/ban-do-duong-di-den-cua-hang.webp
en/directions-to-store.webp
~~~

### Có nên dùng dấu tiếng Việt trong URL ảnh?

URL có thể chứa ký tự ngoài ASCII nếu được mã hóa đúng. Tuy nhiên, để dễ quản lý, chia sẻ, xử lý trong hệ thống và tránh lỗi do công cụ cũ, nhiều website chọn tên tệp không dấu.

Ví dụ:

~~~text
may-pha-ca-phe-abc.webp
~~~

thay vì:

~~~text
máy-pha-cà-phê-abc.webp
~~~

Đây là lựa chọn về tính tương thích và vận hành, không phải quy tắc xếp hạng riêng. Nếu dùng ký tự Unicode, phải bảo đảm URL được encode và xử lý nhất quán trong HTML, CDN, sitemap và hệ thống quản lý nội dung.

### Không đổi tên ảnh tùy tiện sau khi xuất bản

Đổi tên tệp làm thay đổi URL ảnh. Nếu URL cũ đang được dùng trong nhiều trang, email, nguồn bên ngoài hoặc kết quả tìm kiếm, việc đổi tên có thể làm ảnh bị lỗi.

Trước khi đổi:

1. Tìm mọi vị trí đang tham chiếu URL cũ.
2. Cập nhật HTML, CSS, structured data và sitemap.
3. Thiết lập redirect phù hợp nếu hạ tầng hỗ trợ và việc chuyển URL cần duy trì.
4. Kiểm tra CDN và cache.
5. Kiểm tra phản hồi của URL mới.
6. Theo dõi lỗi crawl và ảnh bị thiếu.

Nếu chỉ muốn cải thiện tên tệp nhưng URL đang hoạt động tốt, cần cân nhắc lợi ích thực tế so với rủi ro thay đổi URL.

### Dùng URL ổn định cho ảnh được tái sử dụng

Nếu cùng một ảnh xuất hiện trên nhiều trang, hãy tham chiếu cùng một URL khi có thể. Điều này giúp hệ thống cache và crawler tái sử dụng tài nguyên, tránh tạo nhiều URL gần giống cho cùng một tệp.

## 4. Alt text là gì và vì sao quan trọng?

Alt text là văn bản thay thế được khai báo bằng thuộc tính alt của phần tử img trong HTML.

Ví dụ:

~~~html
<img
  src="/images/may-pha-ca-phe-abc.webp"
  alt="Máy pha cà phê ABC màu đen, nhìn từ phía trước"
>
~~~

Alt có hai vai trò chính:

- Cung cấp mô tả bằng văn bản để công cụ tìm kiếm hiểu nội dung ảnh trong ngữ cảnh trang.
- Giúp người dùng không nhìn thấy ảnh, bao gồm người dùng trình đọc màn hình hoặc người có kết nối chậm, tiếp cận thông tin hoặc chức năng mà ảnh truyền tải.

Google sử dụng alt cùng nội dung trang và các hệ thống phân tích hình ảnh để hiểu chủ đề của ảnh. Nếu ảnh được dùng làm liên kết, alt còn có thể đóng vai trò như anchor text của liên kết hình ảnh.

### Alt không phải nơi nhồi từ khóa

Alt cần mô tả ảnh và ý nghĩa của ảnh trong ngữ cảnh. Không nên biến nó thành danh sách truy vấn tìm kiếm.

Ví dụ không phù hợp:

~~~html
<img
  src="/images/ghe-van-phong.jpg"
  alt="ghế văn phòng ghế công thái học ghế giá rẻ ghế đẹp ghế ergonomic mua ghế văn phòng tốt"
>
~~~

Ví dụ tốt hơn:

~~~html
<img
  src="/images/ghe-cong-thai-hoc-lung-luoi.webp"
  alt="Ghế công thái học màu đen với tựa lưng lưới và tựa đầu điều chỉnh được"
>
~~~

Alt tốt giúp người đọc hình dung đúng ảnh. Nó không cần chứa mọi biến thể từ khóa liên quan đến sản phẩm.

### Không có một giới hạn ký tự cố định áp dụng cho mọi ảnh

Alt nên ngắn gọn và đủ thông tin. Độ dài phụ thuộc vào mục đích và độ phức tạp của ảnh. Nếu cần nhiều câu để mô tả biểu đồ hoặc sơ đồ, hãy cung cấp mô tả dài trong nội dung trang và dùng alt ngắn để nhận diện ảnh.

Không cố kéo dài alt để đạt một số ký tự cố định.

## 5. Phân loại ảnh trước khi viết alt

Không phải ảnh nào cũng cần alt mô tả dài. Cần xác định ảnh đang làm nhiệm vụ gì trong trang.

### Ảnh thông tin (informative image)

Ảnh truyền tải thông tin mà người đọc cần để hiểu nội dung.

Ví dụ:

- Ảnh sản phẩm có đặc điểm quan trọng.
- Ảnh minh họa một thao tác kỹ thuật.
- Ảnh địa điểm hoặc cửa hàng.
- Ảnh một loài cây hoặc động vật.
- Ảnh thể hiện kết quả trước và sau.

Alt cần truyền đạt thông tin cốt lõi của ảnh.

~~~html
<img
  src="/images/bo-loc-nuoc-abc-3-cap.webp"
  alt="Bộ lọc nước ABC gồm ba lõi lọc xếp dọc trong vỏ máy"
>
~~~

### Ảnh trang trí (decorative image)

Ảnh chỉ tạo điểm nhấn thị giác, không bổ sung thông tin hoặc chức năng cần thiết.

Ví dụ:

- Họa tiết nền.
- Đường viền trang trí.
- Hình minh họa đã được mô tả đầy đủ trong đoạn văn gần đó.
- Biểu tượng trang trí không mang ý nghĩa riêng.
- Ảnh tạo không khí nhưng không truyền tải thông tin cần thiết.

Với ảnh trang trí dùng phần tử img, đặt alt rỗng:

~~~html
<img src="/images/hoa-tiet-trang-tri.svg" alt="">
~~~

Không bỏ hẳn thuộc tính alt. Nếu thiếu thuộc tính, một số trình đọc màn hình có thể đọc tên tệp, gây nhiễu cho người dùng.

Nếu ảnh chỉ phục vụ trang trí, có thể dùng CSS background image khi phù hợp. Ảnh CSS nền không phải cách nhúng ảnh nội dung để Google Image Search khám phá.

### Ảnh chức năng (functional image)

Ảnh được dùng như một liên kết hoặc nút. Alt cần mô tả chức năng hoặc đích đến, không chỉ mô tả hình dạng.

Ví dụ nút tìm kiếm chỉ có biểu tượng:

~~~html
<button type="submit">
  <img src="/icons/search.svg" alt="Tìm kiếm">
</button>
~~~

Ví dụ logo là liên kết về trang chủ:

~~~html
<a href="/">
  <img src="/images/logo-example.svg" alt="Example">
</a>
~~~

Nếu liên kết đã có văn bản mô tả chức năng bên cạnh và ảnh chỉ lặp lại phần trang trí, ảnh có thể dùng alt rỗng để tránh trình đọc màn hình đọc cùng một nội dung hai lần.

### Ảnh chứa chữ

Nếu ảnh chứa chữ có ý nghĩa và chữ đó không được trình bày ở nơi khác, alt cần truyền tải nội dung chữ quan trọng.

Tuy nhiên, không nên dùng ảnh thay cho văn bản thật nếu có thể hiển thị chữ bằng HTML. Văn bản HTML dễ thay đổi kích thước, tìm kiếm, dịch và tiếp cận hơn.

Ví dụ poster sự kiện có ngày và địa điểm:

- Nếu ngày, giờ và địa điểm đã được viết đầy đủ ngay cạnh poster, ảnh có thể là ảnh minh họa và dùng alt rỗng.
- Nếu poster là nơi duy nhất có thông tin sự kiện, alt hoặc nội dung thay thế phải truyền tải thông tin quan trọng đó.

### Ảnh phức tạp (complex image)

Biểu đồ, bản đồ, sơ đồ quy trình và infographic có thể chứa nhiều thông tin hơn một câu ngắn.

Nên dùng:

- Alt ngắn để nhận diện loại ảnh và chủ đề.
- Đoạn mô tả dài hoặc bảng dữ liệu gần ảnh để cung cấp nội dung tương đương.
- Liên kết đến dữ liệu hoặc bản mô tả nếu nội dung quá dài.

Ví dụ:

~~~html
<figure>
  <img
    src="/images/traffic-organic-theo-quy.png"
    alt="Biểu đồ cột so sánh lượt truy cập tìm kiếm tự nhiên theo quý"
    aria-describedby="traffic-chart-description"
  >
  <figcaption>Biến động lượt truy cập tìm kiếm tự nhiên trong bốn quý.</figcaption>
</figure>

<div id="traffic-chart-description">
  <p>
    Lượt truy cập lần lượt là 12.000, 15.000, 14.000 và 19.000
    trong quý I, II, III và IV. Quý IV cao nhất; quý III giảm nhẹ
    so với quý II.
  </p>
  <table>
    <thead>
      <tr><th>Quý</th><th>Lượt truy cập</th></tr>
    </thead>
    <tbody>
      <tr><td>I</td><td>12.000</td></tr>
      <tr><td>II</td><td>15.000</td></tr>
      <tr><td>III</td><td>14.000</td></tr>
      <tr><td>IV</td><td>19.000</td></tr>
    </tbody>
  </table>
</div>
~~~

Alt ngắn giúp nhận diện biểu đồ; đoạn mô tả và bảng cung cấp số liệu cho người không thể đọc trực tiếp hình ảnh.

## 6. Cách viết alt rõ ràng và hữu ích

Hãy viết alt như đang giải thích cho một người không nhìn thấy ảnh nhưng cần hiểu thông tin liên quan đến nội dung trang.

### Quy trình viết alt

1. Xác định ảnh đang truyền tải thông tin, chức năng hay chỉ trang trí.
2. Xác định chi tiết quan trọng nhất mà người đọc cần biết.
3. Đối chiếu với đoạn văn và tiêu đề gần ảnh.
4. Viết một cụm từ hoặc câu ngắn, tự nhiên.
5. Bỏ chi tiết không nhìn thấy hoặc không thể xác minh.
6. Kiểm tra xem alt có lặp lại toàn bộ nội dung đã có trong liên kết hoặc văn bản gần đó không.

### Mô tả điều thực sự nhìn thấy

Nếu ảnh chỉ cho thấy mặt trước sản phẩm, không mô tả mặt sau hoặc tính năng bên trong.

Không phù hợp:

~~~html
<img
  src="/images/may-loc-khong-khi-abc.jpg"
  alt="Máy lọc không khí ABC có cảm biến bụi, lọc virus và tiết kiệm điện"
>
~~~

nếu ảnh không thể hiện các đặc tính đó và nội dung trang cũng không xác nhận chúng.

Phù hợp hơn:

~~~html
<img
  src="/images/may-loc-khong-khi-abc.jpg"
  alt="Máy lọc không khí ABC màu trắng, bảng điều khiển ở phía trên"
>
~~~

### Đặt thông tin quan trọng ở đầu

Người dùng trình đọc màn hình có thể nghe alt trong luồng đọc. Hãy đưa đối tượng hoặc chức năng quan trọng lên trước.

Ví dụ:

- “Bản đồ vị trí cửa hàng Example tại Quận 1”.
- “Mặt sau máy ảnh ABC với màn hình và các nút điều khiển”.
- “Biểu đồ đường thể hiện doanh thu tăng từ tháng 1 đến tháng 6”.

### Tránh từ ngữ thừa

Không cần bắt đầu mọi alt bằng:

- “Hình ảnh của...”
- “Ảnh chụp...”
- “Đây là...”

Trình đọc màn hình đã nhận biết phần tử là hình ảnh. Chỉ dùng các cụm này khi chúng giúp phân biệt nội dung trong ngữ cảnh.

### Không phỏng đoán danh tính hoặc chi tiết

Nếu ảnh stock có người, không tự đặt tên hoặc chức danh cho họ. Nếu không xác định được địa điểm, không gán địa danh cụ thể. Nếu màu sắc hoặc vật thể không rõ, hãy mô tả ở mức chắc chắn.

### Không lặp cùng một alt cho cả thư viện

Nếu nhiều ảnh cùng một sản phẩm nhưng thể hiện các góc hoặc chi tiết khác nhau, alt nên phân biệt:

~~~html
<img src="/images/ghe-abc-mat-truoc.webp"
     alt="Mặt trước ghế công thái học ABC với tựa đầu">

<img src="/images/ghe-abc-mat-ben.webp"
     alt="Mặt bên ghế công thái học ABC với cần điều chỉnh độ cao">

<img src="/images/ghe-abc-lung-luoi.webp"
     alt="Cận cảnh phần tựa lưng lưới của ghế ABC">
~~~

Nếu ảnh giống hệt nhau và không cung cấp thêm thông tin, cân nhắc chỉ dùng một ảnh hoặc đặt alt rỗng cho ảnh lặp mang tính trang trí.

## 7. Ngữ cảnh xung quanh ảnh giúp giải thích ảnh

Google có thể sử dụng nội dung trang, caption và image title để hiểu ảnh. Đặt ảnh gần phần văn bản liên quan giúp người dùng và công cụ tìm kiếm liên hệ ảnh với đúng chủ đề.

### Những thành phần tạo ngữ cảnh

- Tiêu đề trang.
- H1 và H2 của phần nội dung.
- Đoạn văn ngay trước hoặc sau ảnh.
- Chú thích ảnh.
- Nội dung của danh sách hoặc bảng gần ảnh.
- Liên kết đến trang chi tiết.
- Các thuộc tính sản phẩm hoặc địa điểm được mô tả.
- Nội dung chính của landing page.

### Ví dụ ngữ cảnh phù hợp

~~~html
<section>
  <h2>Cách tháo và vệ sinh lưới lọc</h2>
  <p>
    Tắt máy, rút nguồn điện rồi mở nắp phía sau để lấy lưới lọc.
    Dùng chổi mềm loại bỏ bụi bám trước khi lắp lại.
  </p>

  <figure>
    <img
      src="/images/thao-luoi-loc-may-loc-abc.webp"
      alt="Kỹ thuật viên tháo lưới lọc phía sau máy lọc không khí ABC"
    >
    <figcaption>
      Tháo lưới lọc sau khi đã ngắt nguồn điện của máy.
    </figcaption>
  </figure>
</section>
~~~

Ảnh, tiêu đề, đoạn văn và caption cùng nói về thao tác tháo lưới lọc. Người đọc hiểu ảnh đang minh họa bước nào.

### Ví dụ ngữ cảnh không phù hợp

Một ảnh máy lọc không khí được đặt trong phần bài viết về bảo hiểm xe máy, với alt “máy lọc không khí tốt nhất”.

Từ khóa trong alt không thể sửa được sự thiếu liên quan giữa ảnh và nội dung trang. Hãy đặt ảnh vào trang và phần nội dung phù hợp với chủ đề thực tế.

### Không cần lặp từ khóa ở mọi thành phần

Nếu H2, đoạn văn, caption và alt đều lặp nguyên cụm từ khóa chính, nội dung sẽ thiếu tự nhiên.

Hãy để mỗi thành phần thực hiện một vai trò:

- Heading xác định chủ đề phần.
- Đoạn văn giải thích thông tin.
- Alt mô tả ảnh.
- Caption bổ sung chi tiết hoặc nguồn ảnh.

Các thành phần nên nhất quán nhưng không cần lặp nguyên văn.

## 8. Phân biệt alt, caption, title và tên tệp

Các thành phần này thường bị nhầm lẫn vì đều có thể chứa văn bản mô tả ảnh.

| Thành phần | Vị trí | Mục đích |
|---|---|---|
| Tên tệp | URL tài nguyên | Nhận diện tệp và cung cấp gợi ý ngắn về nội dung |
| Alt | Thuộc tính alt của img | Mô tả thông tin hoặc chức năng ảnh bằng văn bản |
| Caption | Nội dung hiển thị gần ảnh, thường dùng figcaption | Giải thích ảnh cho mọi người đọc |
| Title attribute | Thuộc tính title nếu có | Thông tin bổ sung, không thay thế alt |
| Heading | Tiêu đề phần nội dung | Đặt chủ đề cho cả phần |
| Đoạn văn | Nội dung trang | Cung cấp giải thích và ngữ cảnh |

### Ví dụ kết hợp

~~~html
<figure>
  <img
    src="/images/cua-hang-example-quan-1.webp"
    alt="Mặt tiền cửa hàng Example trên đường Nguyễn Huệ"
    title="Cửa hàng Example tại Quận 1"
  >
  <figcaption>
    Cửa hàng Example tại số 10 Nguyễn Huệ, Quận 1.
  </figcaption>
</figure>
~~~

Alt mô tả nội dung ảnh; caption cung cấp thông tin địa chỉ có ý nghĩa với người đọc; title chỉ là thông tin bổ sung. Nếu caption đã chứa thông tin quan trọng, không cần lặp toàn bộ caption vào alt.

### Caption không phải lúc nào cũng cần có

Dùng caption khi ảnh cần chú thích, nguồn, địa điểm, thời điểm hoặc giải thích thêm. Không thêm caption chung chung như “Hình ảnh minh họa” cho mọi ảnh nếu nó không giúp người đọc hiểu hơn.

## 9. Ảnh được dùng làm liên kết

Khi ảnh nằm trong thẻ a, alt có thể trở thành văn bản liên kết. Nội dung cần giúp người dùng hiểu liên kết sẽ dẫn đến đâu hoặc thực hiện hành động gì.

### Ảnh là nội dung duy nhất của liên kết

~~~html
<a href="/san-pham/may-pha-ca-phe-abc/">
  <img
    src="/images/may-pha-ca-phe-abc.webp"
    alt="Xem máy pha cà phê ABC"
  >
</a>
~~~

Alt diễn đạt chức năng của liên kết.

### Ảnh và văn bản cùng nằm trong liên kết

~~~html
<a href="/san-pham/may-pha-ca-phe-abc/">
  <img src="/images/may-pha-ca-phe-abc.webp" alt="">
  <span>Máy pha cà phê ABC</span>
</a>
~~~

Văn bản liên kết đã cung cấp đích đến, nên ảnh có thể là trang trí và dùng alt rỗng để tránh lặp thông tin.

### Không dùng alt làm danh sách từ khóa điều hướng

Không viết alt kiểu “máy pha cà phê giá rẻ mua máy pha cà phê ABC tại Hà Nội” nếu liên kết chỉ dẫn đến trang sản phẩm. Hãy mô tả chức năng hoặc đích đến một cách tự nhiên.

## 10. Ảnh sản phẩm và thư viện nhiều góc chụp

Website thương mại điện tử thường có nhiều ảnh cho cùng một sản phẩm. Mỗi ảnh nên giúp người dùng hiểu một đặc điểm hoặc góc nhìn cụ thể.

### Cách tổ chức ảnh

- Ảnh chính: thể hiện toàn bộ sản phẩm.
- Ảnh mặt trước hoặc mặt sau: cho thấy hình dáng và cấu trúc.
- Ảnh chi tiết: thể hiện chất liệu, nút điều khiển hoặc bộ phận.
- Ảnh sản phẩm trong bối cảnh sử dụng: minh họa kích thước hoặc cách dùng.
- Ảnh phụ kiện: cho thấy những thành phần đi kèm nếu có.

### Ví dụ alt theo từng ảnh

| Ảnh | Alt phù hợp |
|---|---|
| Ảnh toàn bộ sản phẩm | Máy pha cà phê ABC màu đen nhìn từ phía trước |
| Ảnh bảng điều khiển | Cận cảnh các nút điều khiển trên máy pha cà phê ABC |
| Ảnh bình nước | Bình chứa nước tháo rời của máy pha cà phê ABC |
| Ảnh trong bếp | Máy pha cà phê ABC đặt trên bàn bếp gia đình |

Không thêm thông số như công suất, áp suất hoặc dung tích vào alt nếu không được xác minh. Thông số kỹ thuật nên nằm trong nội dung sản phẩm hoặc bảng thông số.

### Ảnh biến thể màu sắc

Nếu ảnh thể hiện biến thể màu sắc, có thể mô tả màu để phân biệt:

~~~html
<img src="/images/ao-khoac-abc-den.webp"
     alt="Áo khoác ABC màu đen nhìn từ phía trước">

<img src="/images/ao-khoac-abc-xanh.webp"
     alt="Áo khoác ABC màu xanh navy nhìn từ phía trước">
~~~

Không dùng cùng một alt chung cho tất cả biến thể nếu màu sắc là thông tin người mua cần biết.

## 11. Ảnh địa điểm, con người và nội dung biên tập

### Ảnh địa điểm

Alt nên mô tả địa điểm hoặc chi tiết nhận diện được trong ảnh.

Ví dụ:

~~~html
<img
  src="/images/cua-hang-example-mat-tien.webp"
  alt="Mặt tiền cửa hàng Example tại đường Nguyễn Huệ"
>
~~~

Nếu ảnh được đặt trong phần giới thiệu chi nhánh, đoạn văn xung quanh nên cung cấp địa chỉ, giờ hoạt động hoặc thông tin liên quan. Không đoán vị trí chỉ từ hình dáng tòa nhà.

### Ảnh chân dung

Mô tả tên và vai trò khi đã xác minh danh tính và vai trò đó có liên quan đến nội dung.

Ví dụ:

~~~html
<img
  src="/images/nguyen-an-chuyen-gia-seo.webp"
  alt="Nguyễn An, chuyên gia SEO, tại buổi hội thảo"
>
~~~

Nếu là ảnh stock không rõ danh tính, chỉ mô tả nội dung nhìn thấy hoặc ý nghĩa của ảnh. Không gán tên người thật cho ảnh minh họa.

### Ảnh biên tập và ảnh tin tức

Ảnh cần có ngữ cảnh đúng với sự kiện, địa điểm hoặc chủ thể. Caption có thể ghi nguồn ảnh, thời gian hoặc thông tin biên tập cần thiết.

Không dùng ảnh cũ để minh họa sự kiện mới nếu người đọc có thể hiểu nhầm. Không mô tả ảnh như một sự kiện đã được xác minh khi nguồn ảnh không chứng minh điều đó.

## 12. Ảnh biểu đồ, sơ đồ và infographic

Ảnh phức tạp thường chứa thông tin không thể truyền tải đầy đủ bằng một cụm alt ngắn.

### Cấu trúc mô tả hai phần

1. Alt ngắn để nhận diện loại ảnh và chủ đề.
2. Mô tả dài bằng văn bản hoặc bảng để truyền tải dữ liệu và kết luận quan trọng.

Ví dụ:

~~~html
<figure>
  <img
    src="/images/so-sanh-traffic-theo-kenh.png"
    alt="Biểu đồ cột so sánh traffic từ organic, direct và referral"
    aria-describedby="traffic-description"
  >
  <figcaption>
    Tỷ trọng traffic theo ba kênh trong tháng 11.
  </figcaption>
</figure>

<div id="traffic-description">
  <p>
    Organic mang lại 60% traffic, direct 25% và referral 15%.
    Organic là nguồn lớn nhất, cao gấp bốn lần referral.
  </p>
</div>
~~~

Mô tả dài cần có trong nội dung trang, không chỉ nằm trong một thuộc tính khó tìm. Với dữ liệu số, nên cung cấp bảng để người dùng có thể đọc và so sánh.

### Không chép mọi chi tiết trực quan vào alt

Alt không nên trở thành một đoạn văn dài liệt kê mọi điểm dữ liệu. Hãy tóm tắt mục đích và nội dung chính, sau đó cung cấp bảng hoặc mô tả đầy đủ.

### Infographic

Nếu infographic chứa nhiều bước hoặc thông tin, hãy chuyển nội dung chính thành văn bản có cấu trúc:

- Heading cho từng phần.
- Danh sách cho các bước.
- Bảng cho dữ liệu so sánh.
- Liên kết đến nguồn dữ liệu.
- Alt ngắn để nhận diện infographic.

Điều này giúp nội dung vẫn có thể hiểu được khi ảnh không tải hoặc người đọc không nhìn thấy ảnh.

## 13. Sử dụng HTML image element để crawler phát hiện ảnh

Google có thể phát hiện ảnh từ thuộc tính src của phần tử img, kể cả khi img nằm trong picture. Google không index ảnh được nhúng chỉ bằng CSS background image.

### Dùng img với src

~~~html
<img
  src="/images/may-loc-khong-khi-abc.webp"
  alt="Máy lọc không khí ABC màu trắng đặt trong phòng khách"
  width="1200"
  height="800"
>
~~~

Đây là cách nhúng ảnh nội dung cơ bản. URL ảnh có thể được crawler phát hiện từ src.

### Không dùng CSS background cho ảnh nội dung chính

~~~html
<div class="product-image"
     style="background-image: url('/images/may-loc-khong-khi-abc.webp')">
</div>
~~~

Nếu ảnh chứa thông tin quan trọng về sản phẩm, hãy dùng img. CSS background phù hợp hơn với ảnh trang trí không cần được công cụ tìm kiếm hiểu như nội dung ảnh độc lập.

### Dùng picture với ảnh dự phòng

~~~html
<picture>
  <source
    type="image/avif"
    srcset="/images/may-loc-abc.avif"
  >
  <source
    type="image/webp"
    srcset="/images/may-loc-abc.webp"
  >
  <img
    src="/images/may-loc-abc.jpg"
    alt="Máy lọc không khí ABC màu trắng nhìn từ phía trước"
    width="1200"
    height="800"
  >
</picture>
~~~

Luôn có img fallback với src. Alt được khai báo trên img, không phải trên source.

### Không để ảnh quan trọng chỉ xuất hiện sau thao tác không cần thiết

Nếu ảnh chỉ được tạo sau click hoặc chỉ có URL trong một sự kiện JavaScript, crawler có thể khó phát hiện. Hãy kiểm tra rendered HTML và bảo đảm ảnh quan trọng có URL trong markup mà công cụ tìm kiếm có thể xử lý.

## 14. Responsive image và nhiều kích thước

Ảnh responsive cho phép trình duyệt chọn phiên bản phù hợp với kích thước màn hình và mật độ điểm ảnh.

### Dùng srcset và sizes

~~~html
<img
  src="/images/may-pha-ca-phe-abc-800.webp"
  srcset="
    /images/may-pha-ca-phe-abc-400.webp 400w,
    /images/may-pha-ca-phe-abc-800.webp 800w,
    /images/may-pha-ca-phe-abc-1200.webp 1200w
  "
  sizes="(max-width: 600px) 100vw, 50vw"
  alt="Máy pha cà phê ABC màu đen nhìn từ phía trước"
  width="1200"
  height="900"
>
~~~

### Lợi ích

- Thiết bị nhỏ không cần tải ảnh quá lớn.
- Màn hình lớn có thể nhận ảnh có độ phân giải phù hợp.
- Giảm dung lượng truyền tải.
- Cải thiện trải nghiệm tải trang.

### Những điểm cần kiểm tra

- src có URL dự phòng hợp lệ.
- Các URL trong srcset là những phiên bản của cùng một ảnh.
- sizes phản ánh kích thước hiển thị thực tế.
- Alt mô tả cùng nội dung cho các biến thể kích thước.
- Không tạo quá nhiều URL gần giống không cần thiết.
- Tệp và phần mở rộng khớp định dạng thực tế.

Không tạo alt khác nhau chỉ vì ảnh có kích thước 400px hay 1200px nếu nội dung thị giác là cùng một ảnh.

## 15. Image sitemap hỗ trợ phát hiện ảnh

Image sitemap cho phép cung cấp URL ảnh mà Google có thể chưa phát hiện được, đặc biệt khi ảnh được tải bằng JavaScript hoặc nằm trong các cấu trúc khó khám phá.

Có thể:

- Tạo sitemap ảnh riêng.
- Thêm các thẻ image vào sitemap XML hiện có.
- Khai báo nhiều ảnh thuộc cùng một trang.
- Khai báo URL ảnh được lưu trên CDN ở domain khác, với điều kiện xác minh domain phù hợp trong Search Console.

### Ví dụ image sitemap

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset
  xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
  xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"
>
  <url>
    <loc>https://www.example.com/san-pham/may-pha-ca-phe-abc/</loc>
    <image:image>
      <image:loc>https://cdn.example.com/images/may-pha-ca-phe-abc.webp</image:loc>
    </image:image>
    <image:image>
      <image:loc>https://cdn.example.com/images/may-pha-ca-phe-abc-mat-ben.webp</image:loc>
    </image:image>
  </url>
</urlset>
~~~

### Quy tắc sử dụng

- URL trang trong loc phải đúng trang chứa ảnh.
- image:loc phải là URL ảnh thực tế.
- Không đưa ảnh đã xóa hoặc ảnh không thể truy cập.
- Không đưa URL staging hoặc ảnh nội bộ không công khai.
- Cập nhật sitemap khi ảnh hoặc trang thay đổi.
- Nếu dùng CDN ở domain khác, xác minh domain đó trong Search Console theo hướng dẫn Google.
- Không xem sitemap là bảo đảm ảnh sẽ được index.

Image sitemap là tín hiệu hỗ trợ khám phá, không thay thế HTML image element, alt và nội dung trang.

## 16. Ngữ cảnh landing page và ảnh đại diện

Google xem xét cả trang chứa ảnh khi xác định ảnh có liên quan đến truy vấn và hình ảnh nào có thể được dùng làm bản xem trước.

### Trang chứa ảnh cần có chủ đề rõ

- Title và H1 mô tả đúng nội dung.
- Đoạn văn giải thích ảnh hoặc đối tượng ảnh.
- Ảnh nằm gần phần nội dung liên quan.
- Nội dung trang không mâu thuẫn với ảnh.
- Ảnh đại diện cho chủ đề chính thay vì logo chung chung.
- Metadata không trỏ đến một ảnh khác không liên quan.

### Chỉ định ảnh đại diện

Có thể cung cấp ảnh đại diện qua Schema.org primaryImageOfPage hoặc thuộc tính image gắn với thực thể chính. Có thể khai báo og:image để cung cấp ảnh xem trước cho các nền tảng và hệ thống hỗ trợ Open Graph.

Ví dụ:

~~~html
<meta
  property="og:image"
  content="https://www.example.com/images/may-pha-ca-phe-abc-1200.webp"
>
~~~

Ví dụ Schema.org:

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "WebPage",
  "url": "https://www.example.com/san-pham/may-pha-ca-phe-abc/",
  "primaryImageOfPage": {
    "@type": "ImageObject",
    "contentUrl": "https://www.example.com/images/may-pha-ca-phe-abc-1200.webp"
  }
}
</script>
~~~

### Chọn ảnh đại diện phù hợp

- Ảnh có liên quan trực tiếp đến nội dung trang.
- Ảnh đại diện đúng thực thể chính.
- Tránh logo chung chung nếu trang nói về một sản phẩm cụ thể.
- Tránh ảnh chỉ chứa chữ quảng cáo.
- Tránh tỷ lệ khung hình quá hẹp hoặc quá rộng.
- Ưu tiên ảnh có độ phân giải tốt.
- URL ảnh truy cập được và không bị chặn.

Việc cung cấp metadata ảnh đại diện giúp Google hiểu lựa chọn mong muốn, nhưng Google vẫn tự động chọn ảnh hiển thị. Không có bảo đảm ảnh được khai báo sẽ luôn được chọn.

## 17. Đảm bảo ảnh có thể được crawl và truy cập

Tên tệp và alt tốt không giúp ích nếu Googlebot không tải được ảnh.

### Kiểm tra URL ảnh

- URL trả HTTP 200 với ảnh hợp lệ.
- Content-Type phù hợp với định dạng.
- Không yêu cầu đăng nhập.
- Không bị robots.txt chặn ngoài ý muốn.
- Không bị CDN hoặc hotlink protection từ chối request của crawler hợp lệ.
- Không redirect qua nhiều bước hoặc đến URL lỗi.
- Không trỏ đến tài nguyên đã xóa.
- HTTPS và chứng chỉ hoạt động bình thường.

### Kiểm tra robots.txt

Nếu ảnh bị Disallow, Googlebot có thể không crawl được nội dung ảnh. Hãy rà soát quy tắc cho thư mục ảnh, CDN và các hostname chứa tài nguyên.

Không mở toàn bộ thư mục riêng tư chỉ để phục vụ SEO. Chỉ cho phép crawl những ảnh công khai mà website muốn xuất hiện trong tìm kiếm.

### Kiểm tra CDN và hotlink protection

Nếu ảnh được phục vụ từ CDN, cần kiểm tra:

- Domain CDN đã được xác minh trong Search Console khi cần.
- CDN không chặn Googlebot hợp lệ.
- Cache không trả 403 hoặc ảnh cũ.
- URL trong HTML và sitemap trùng với URL đang hoạt động.
- Không có quy tắc referrer chỉ cho phép trình duyệt của website nhưng chặn crawler.

Không phân biệt bot và người dùng để cố tình phục vụ nội dung ảnh khác nhau. Cấu hình cần cho phép crawler hợp lệ truy cập nội dung công khai.

## 18. Định dạng, chất lượng và hiệu năng ảnh

Google Search hỗ trợ ảnh được tham chiếu trong src của img ở các định dạng BMP, GIF, JPEG, PNG, WebP, SVG và AVIF. Phần mở rộng tên tệp nên khớp với định dạng thực tế.

### Chọn định dạng phù hợp

| Định dạng | Trường hợp sử dụng thường gặp |
|---|---|
| JPEG | Ảnh chụp và ảnh nhiều màu |
| PNG | Ảnh cần độ trong suốt hoặc đồ họa ít màu |
| WebP | Ảnh web cần cân bằng chất lượng và dung lượng |
| AVIF | Ảnh cần tối ưu dung lượng với hỗ trợ trình duyệt phù hợp |
| SVG | Logo, icon và đồ họa vector |
| GIF | Ảnh động đơn giản |
| BMP | Tương thích một số quy trình cũ, thường có dung lượng lớn |

Không chọn định dạng chỉ vì tên gọi mới. Hãy kiểm tra chất lượng, dung lượng, khả năng hỗ trợ trình duyệt và quy trình CDN.

### Giữ chất lượng hình ảnh

- Không dùng ảnh mờ hoặc vỡ hạt.
- Giữ chi tiết quan trọng khi nén.
- Chọn kích thước phù hợp với vùng hiển thị.
- Tránh phóng to ảnh nhỏ khiến ảnh bị nhòe.
- Không dùng ảnh có watermark hoặc chữ che khuất chủ thể nếu có thể tránh.
- Không làm ảnh bị crop mất chi tiết quan trọng.

### Khai báo kích thước

Khai báo width và height giúp trình duyệt dành trước không gian cho ảnh, giảm layout shift khi ảnh tải xong.

~~~html
<img
  src="/images/may-pha-ca-phe-abc.webp"
  alt="Máy pha cà phê ABC màu đen"
  width="1200"
  height="900"
>
~~~

Tỷ lệ khai báo phải khớp tỷ lệ ảnh thực tế.

## 19. Lazy loading và ảnh ở màn hình đầu tiên

Lazy loading trì hoãn tải ảnh cho đến khi ảnh gần xuất hiện trong viewport. Điều này hữu ích với trang dài có nhiều ảnh, nhưng cần tránh làm chậm ảnh quan trọng ở màn hình đầu tiên.

### Ảnh bên dưới vùng nhìn ban đầu

Có thể dùng native lazy loading:

~~~html
<img
  src="/images/huong-dan-ve-sinh-may-pha-ca-phe.webp"
  alt="Dùng khăn mềm lau khay nước của máy pha cà phê"
  width="1200"
  height="800"
  loading="lazy"
>
~~~

### Ảnh chính ở màn hình đầu tiên

Không nên đặt loading="lazy" cho ảnh LCP hoặc ảnh chính cần hiển thị ngay khi mở trang. Trình duyệt cần phát hiện và tải ảnh quan trọng sớm.

Có thể cân nhắc fetchpriority="high" cho ảnh LCP đã xác định, nhưng không gán mức ưu tiên cao cho mọi ảnh.

### Không trì hoãn việc phát hiện ảnh

- Đảm bảo ảnh có URL trong src hoặc cơ chế responsive image hợp lệ.
- Không chỉ đặt URL trong data-src mà không có logic tải có thể xử lý.
- Kiểm tra ảnh sau khi JavaScript render.
- Không yêu cầu click để ảnh nội dung chính mới được tạo.
- Kiểm tra ảnh trên mạng chậm và thiết bị di động.

## 20. Tạo quy trình quản lý ảnh trong CMS

Website có nhiều biên tập viên cần quy tắc thống nhất để tránh tên tệp và alt bị bỏ trống hoặc tạo ngẫu nhiên.

### Trường dữ liệu nên có

Một CMS hoặc thư viện media có thể lưu:

- Tệp gốc.
- Tên tệp xuất bản.
- Alt text.
- Caption.
- Nguồn hoặc người sở hữu ảnh.
- Quyền sử dụng hoặc giấy phép.
- Chủ đề hoặc sản phẩm liên quan.
- Biến thể kích thước và định dạng.
- URL CDN.
- Ngày cập nhật.
- Trạng thái sử dụng.

### Hướng dẫn cho người biên tập

Khi tải ảnh:

1. Chọn ảnh đúng chủ đề và có chất lượng đủ tốt.
2. Đổi tên tệp theo quy tắc của website.
3. Xác định ảnh là thông tin, trang trí hay chức năng.
4. Viết alt dựa trên nội dung thực tế.
5. Thêm caption nếu cần giải thích hoặc ghi nguồn.
6. Đặt ảnh gần phần nội dung liên quan.
7. Chọn kích thước phù hợp với vị trí hiển thị.
8. Kiểm tra ảnh trên desktop và mobile.
9. Xác minh quyền sử dụng và nguồn ảnh.
10. Xem trước trang trước khi xuất bản.

### Tạo alt tự động

Có thể dùng hệ thống gợi ý alt tự động để hỗ trợ biên tập, nhưng không nên xuất bản không kiểm tra.

Alt tự động có thể:

- Nhận diện sai đối tượng.
- Bỏ sót chi tiết quan trọng.
- Đưa ra thông tin không có trong ảnh.
- Không hiểu ngữ cảnh trang.
- Lặp lại cùng một câu cho nhiều ảnh.

Người biên tập cần kiểm tra ảnh, ngữ cảnh và mục đích trước khi chấp nhận gợi ý.

## 21. Quy trình audit tên tệp, alt và ngữ cảnh

Một cuộc audit tốt cần đánh giá từng ảnh trong bối cảnh trang, không chỉ chạy công cụ tìm các thuộc tính bị thiếu.

### Bước 1: Thu thập danh sách ảnh

Lấy URL ảnh từ:

- HTML img.
- Picture và srcset.
- Thư viện media.
- Image sitemap.
- CDN hoặc hệ thống quản lý tài sản.
- Các trang có ảnh quan trọng với chuyển đổi.

### Bước 2: Phân loại ảnh

Đánh dấu:

- Ảnh thông tin.
- Ảnh trang trí.
- Ảnh chức năng.
- Ảnh liên kết.
- Ảnh phức tạp.
- Ảnh sản phẩm hoặc biến thể.
- Ảnh đại diện của trang.

### Bước 3: Kiểm tra tên tệp

- Có tên mặc định không?
- Tên có mô tả đúng nội dung không?
- Có từ khóa lặp không?
- Có trùng lặp khó phân biệt không?
- Phần mở rộng có khớp định dạng không?
- URL có ổn định không?

### Bước 4: Kiểm tra alt

- Ảnh thông tin có alt phù hợp không?
- Ảnh trang trí có alt rỗng không?
- Alt có mô tả sai nội dung không?
- Alt có nhồi từ khóa không?
- Alt có lặp lại văn bản liên kết không?
- Ảnh liên kết có mô tả đúng chức năng hoặc đích đến không?
- Biểu đồ có phần mô tả dữ liệu dài không?

### Bước 5: Kiểm tra ngữ cảnh

- Ảnh có nằm gần phần văn bản liên quan không?
- Heading có xác định đúng chủ đề không?
- Caption có bổ sung thông tin cần thiết không?
- Nội dung trang có nhất quán với ảnh không?
- Ảnh có bị đặt trong phần nội dung không liên quan không?
- Trang có cung cấp đủ thông tin về thực thể được mô tả không?

### Bước 6: Kiểm tra kỹ thuật

- Googlebot có thể truy cập ảnh không?
- URL có trả 200 và Content-Type đúng không?
- Ảnh có được nhúng qua img src không?
- Srcset có src fallback không?
- Ảnh có bị robots.txt chặn không?
- CDN có trả đúng ảnh không?
- Image sitemap có URL hợp lệ không?

### Bước 7: Ưu tiên sửa lỗi

Ưu tiên theo mức độ ảnh hưởng:

1. Ảnh quan trọng bị lỗi hoặc không thể crawl.
2. Ảnh nội dung chính thiếu alt hoặc có alt sai.
3. Ảnh sản phẩm và ảnh landing page không liên quan.
4. Ảnh phức tạp thiếu phần mô tả dữ liệu.
5. Tên tệp chung chung ở nhóm ảnh quan trọng.
6. Caption và ngữ cảnh chưa đủ rõ.
7. Các lỗi đặt tên hoặc trùng lặp ít ảnh hưởng hơn.

Không cần đổi tên toàn bộ thư viện ảnh chỉ để làm sạch quy tắc nếu việc đổi URL tạo rủi ro lớn hơn lợi ích.

## 22. Ví dụ audit thực tế: ảnh sản phẩm

Một website bán máy pha cà phê có trang sản phẩm với bốn ảnh.

### Trước khi audit

~~~html
<img src="/uploads/IMG_001.jpg" alt="máy pha cà phê máy pha cà phê giá rẻ">
<img src="/uploads/IMG_002.jpg" alt="máy pha cà phê tốt nhất">
<!-- Cố ý thiếu alt để minh họa lỗi cần phát hiện trong audit. -->
<img src="/uploads/IMG_003.jpg">
<img src="/uploads/IMG_004.jpg" alt="máy pha cà phê ABC">
~~~

Vấn đề:

- Tên tệp không mô tả nội dung.
- Alt bị nhồi từ khóa.
- Ảnh thứ ba thiếu alt.
- Alt thứ tư không phân biệt góc chụp.
- Không biết ảnh nào là ảnh chính và ảnh nào là ảnh chi tiết.

### Sau khi audit

~~~html
<img
  src="/images/may-pha-ca-phe-abc-mat-truoc.webp"
  alt="Máy pha cà phê ABC màu đen nhìn từ phía trước"
>

<img
  src="/images/may-pha-ca-phe-abc-bang-dieu-khien.webp"
  alt="Cận cảnh bảng điều khiển trên máy pha cà phê ABC"
>

<img
  src="/images/may-pha-ca-phe-abc-binh-nuoc.webp"
  alt="Bình chứa nước tháo rời của máy pha cà phê ABC"
>

<img
  src="/images-misc/hoa-tiet-nen-san-pham.svg"
  alt=""
>
~~~

Ảnh thứ tư chỉ là họa tiết trang trí, nên alt rỗng. Nếu ảnh đó thực ra là một chi tiết sản phẩm có ý nghĩa, cần viết alt mô tả đúng chi tiết thay vì để rỗng.

### Ngữ cảnh trang

H1: Máy pha cà phê ABC

Đoạn mô tả: giới thiệu loại máy, cách sử dụng và các bộ phận chính.

H2: Thiết kế và bảng điều khiển

Ảnh bảng điều khiển được đặt ngay dưới phần này, với caption “Bảng điều khiển cho phép chọn chế độ pha và lượng nước”. Alt mô tả chính bảng điều khiển, không cần chép lại toàn bộ caption.

## 23. Ví dụ audit thực tế: infographic hướng dẫn

Một bài viết hướng dẫn SEO có infographic gồm năm bước kiểm tra khả năng crawl.

### Cách làm chưa tốt

~~~html
<img
  src="/images/seo-checklist.png"
  alt="SEO checklist"
>
~~~

Alt quá chung, không cho người đọc biết nội dung chính. Nếu infographic là nguồn duy nhất của các bước, người dùng không nhìn thấy ảnh sẽ mất thông tin.

### Cách làm tốt hơn

~~~html
<figure>
  <img
    src="/images/nam-buoc-kiem-tra-crawl-seo.png"
    alt="Infographic năm bước kiểm tra khả năng crawl của website"
    aria-describedby="crawl-infographic-description"
  >
  <figcaption>
    Năm bước kiểm tra crawl trước khi phân tích index.
  </figcaption>
</figure>

<div id="crawl-infographic-description">
  <ol>
    <li>Kiểm tra robots.txt.</li>
    <li>Kiểm tra HTTP status và redirect.</li>
    <li>Kiểm tra liên kết nội bộ.</li>
    <li>Kiểm tra sitemap XML.</li>
    <li>Kiểm tra URL Inspection trong Search Console.</li>
  </ol>
</div>
~~~

Mô tả ngắn nhận diện infographic, còn danh sách HTML cung cấp toàn bộ nội dung. Người đọc có thể tiếp cận thông tin mà không cần nhìn ảnh.

## 24. Theo dõi hiệu quả SEO hình ảnh

Không đánh giá hiệu quả chỉ bằng số lượng ảnh đã có alt hoặc số từ khóa được đưa vào tên tệp.

### Chỉ số trong Google Search Console

Trong Performance report, có thể chọn Search type là Image để theo dõi:

- Impressions từ tìm kiếm hình ảnh.
- Clicks.
- CTR.
- Truy vấn có hiển thị ảnh.
- Trang và nhóm nội dung nhận traffic.
- Thay đổi theo thời gian.

### Chỉ số kỹ thuật

- Số URL ảnh crawl được.
- Số URL ảnh trả lỗi.
- Số ảnh bị robots.txt chặn ngoài ý muốn.
- Số ảnh có alt thiếu hoặc sai.
- Tỷ lệ ảnh có tên tệp mô tả.
- Tỷ lệ ảnh chính được đặt trong ngữ cảnh phù hợp.
- Số URL ảnh trùng lặp không cần thiết.
- Tỷ lệ ảnh được phục vụ đúng kích thước và định dạng.

### Chỉ số trải nghiệm

- Dung lượng ảnh trung bình.
- Thời gian tải ảnh chính.
- LCP của nhóm trang có ảnh lớn.
- CLS do ảnh thiếu kích thước.
- Tỷ lệ lỗi tải ảnh trên thiết bị di động.
- Tỷ lệ người dùng tương tác với gallery sản phẩm nếu có đo lường.

### Đánh giá trước và sau

1. Chọn nhóm trang có nhiều ảnh hoặc có giá trị kinh doanh.
2. Lưu dữ liệu Search Console và hiệu năng trước khi thay đổi.
3. Sửa tên tệp, alt và ngữ cảnh theo nhóm.
4. Kiểm tra HTML, URL ảnh và khả năng crawl.
5. Theo dõi sau khi Google xử lý lại.
6. So sánh clicks, impressions và trải nghiệm tải ảnh.
7. Ghi nhận thay đổi về nội dung, mùa vụ hoặc thiết kế trong thời gian đo.

Alt và tên tệp tốt không bảo đảm tăng thứ hạng. Kết quả cần được đánh giá trong bối cảnh chất lượng ảnh, nội dung trang, khả năng truy cập và nhu cầu tìm kiếm.

## 25. Những sai lầm thường gặp

- **Đặt tên tệp bằng mã ngẫu nhiên:** khiến con người khó quản lý và không cung cấp gợi ý hữu ích.
- **Nhồi từ khóa vào tên tệp:** làm tên dài và thiếu tự nhiên.
- **Dùng cùng một alt cho mọi ảnh:** không phân biệt nội dung và góc chụp.
- **Bỏ trống alt của ảnh thông tin:** làm mất mô tả cho người dùng trình đọc màn hình.
- **Bỏ hẳn thuộc tính alt của ảnh trang trí:** có thể khiến trình đọc màn hình đọc tên tệp.
- **Viết alt như đoạn quảng cáo:** mô tả không còn phản ánh ảnh.
- **Dùng alt để chèn toàn bộ từ khóa:** tạo trải nghiệm kém và có thể bị xem là spam.
- **Dùng title thay alt:** title không thay thế văn bản thay thế cần thiết.
- **Lặp alt và caption nguyên văn:** tạo nội dung lặp không cần thiết.
- **Dùng CSS background cho ảnh nội dung:** Google không index ảnh CSS như ảnh được nhúng bằng img.
- **Để ảnh quan trọng chỉ tải sau click:** crawler có thể khó phát hiện.
- **Thiếu src fallback trong picture:** giảm khả năng tương thích với một số trình duyệt và crawler.
- **Đổi URL ảnh không cập nhật nơi tham chiếu:** tạo lỗi ảnh trên nhiều trang.
- **Đưa ảnh không liên quan vào trang:** làm ngữ cảnh và trải nghiệm không nhất quán.
- **Không có mô tả dài cho biểu đồ:** người không nhìn thấy ảnh không tiếp cận được dữ liệu.
- **Dùng image sitemap thay cho HTML:** sitemap không thay thế việc nhúng ảnh và tạo ngữ cảnh trên trang.
- **Không kiểm tra CDN và robots.txt:** ảnh có thể không truy cập được dù HTML có alt đúng.
- **Kỳ vọng alt bảo đảm thứ hạng:** alt là tín hiệu mô tả và hỗ trợ tiếp cận, không phải cam kết vị trí tìm kiếm.

## 26. Checklist nghiệm thu tên tệp, alt và ngữ cảnh ảnh

### Tên tệp

- Tên ngắn gọn và mô tả đúng ảnh.
- Tránh tên mặc định từ máy ảnh.
- Không nhồi từ khóa.
- Phần mở rộng khớp định dạng.
- Tên biến thể phân biệt được các góc hoặc màu sắc.
- URL ổn định sau khi xuất bản.
- Tên được bản địa hóa khi cần.

### Alt text

- Ảnh thông tin có mô tả phù hợp.
- Ảnh trang trí dùng alt rỗng.
- Ảnh chức năng mô tả chức năng hoặc đích đến.
- Alt phản ánh nội dung thực tế.
- Không có chi tiết suy đoán.
- Không nhồi từ khóa.
- Không lặp nội dung liên kết hoặc caption không cần thiết.
- Biểu đồ và infographic có mô tả dài khi cần.

### Ngữ cảnh

- Ảnh nằm gần văn bản liên quan.
- Heading và đoạn văn nói đúng chủ đề.
- Caption bổ sung thông tin hữu ích.
- Trang có nội dung liên quan đến ảnh.
- Ảnh đại diện phản ánh thực thể chính.
- Không dùng ảnh chung chung thay ảnh đại diện cụ thể.

### Kỹ thuật

- Ảnh được nhúng qua img src.
- Picture có img fallback.
- Srcset và sizes hợp lý.
- URL ảnh trả response hợp lệ.
- Googlebot có thể truy cập ảnh.
- Không bị robots.txt chặn ngoài ý muốn.
- Image sitemap đúng nếu cần.
- CDN và domain ảnh được cấu hình phù hợp.
- Có width và height.
- Lazy loading không trì hoãn ảnh LCP.

### Kiểm tra sau xuất bản

- Kiểm tra trang bằng trình duyệt.
- Kiểm tra HTML và URL ảnh.
- Kiểm tra URL Inspection.
- Theo dõi Search Console Image search.
- Theo dõi lỗi tải ảnh.
- Kiểm tra Core Web Vitals.
- Kiểm tra lại sau khi đổi tên hoặc di chuyển ảnh.

## 27. Nguồn tham khảo chính thức

Các hướng dẫn về Google Images và khả năng tiếp cận có thể được cập nhật. Khi triển khai, hãy đối chiếu tài liệu hiện hành:

- Google Search Central – [Google image SEO best practices](https://developers.google.com/search/docs/appearance/google-images): cách Google khám phá ảnh, tên tệp, alt text, ngữ cảnh, định dạng, responsive images và metadata ảnh đại diện.
- Google Search Central – [Image sitemaps](https://developers.google.com/search/docs/crawling-indexing/sitemaps/image-sitemaps): khai báo URL ảnh trong sitemap, ảnh trên CDN và điều kiện xác minh domain.
- Google Search Central – [SEO Starter Guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide): chất lượng ảnh, văn bản alt và vị trí ảnh gần nội dung liên quan.
- W3C Web Accessibility Initiative – [Images Tutorial](https://www.w3.org/WAI/tutorials/images/): cách phân biệt ảnh thông tin, trang trí, chức năng và ảnh phức tạp.
- W3C Web Accessibility Initiative – [Informative Images](https://www.w3.org/WAI/tutorials/images/informative/): viết văn bản thay thế cho ảnh truyền tải thông tin.
- W3C Web Accessibility Initiative – [Decorative Images](https://www.w3.org/WAI/tutorials/images/decorative/): sử dụng alt rỗng cho ảnh trang trí.
- W3C Web Accessibility Initiative – [Complex Images](https://www.w3.org/WAI/tutorials/images/complex/): mô tả ngắn và mô tả dài cho biểu đồ, sơ đồ và infographic.

## Kết luận

Tối ưu tên tệp, alt và ngữ cảnh xung quanh ảnh là công việc kết hợp giữa SEO và khả năng tiếp cận. Tên tệp nên ngắn, mô tả đúng nội dung và tránh lặp từ khóa. Alt cần truyền tải thông tin hoặc chức năng của ảnh; ảnh trang trí dùng alt rỗng, còn biểu đồ và infographic cần phần mô tả dài hoặc dữ liệu tương đương trong trang.

Đặt ảnh gần tiêu đề, đoạn văn và caption liên quan để tạo ngữ cảnh rõ ràng. Dùng img src cho ảnh nội dung, có URL ổn định, kiểm tra khả năng crawl và bổ sung image sitemap khi cần. Sau khi xuất bản, kiểm tra ảnh bằng trình duyệt, URL Inspection và Search Console, đồng thời theo dõi hiệu năng tải ảnh. Một ảnh được tối ưu tốt phải vừa dễ hiểu với công cụ tìm kiếm, vừa hữu ích với người đọc và không làm mất thông tin đối với người dùng công nghệ hỗ trợ.
