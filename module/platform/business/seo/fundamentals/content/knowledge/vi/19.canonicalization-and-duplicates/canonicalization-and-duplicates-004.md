# Phân biệt canonical tự tham chiếu với canonical trỏ về bản chuẩn trong và ngoài tên miền

Một nội dung có thể truy cập qua nhiều URL: phiên bản có tham số theo dõi, bộ lọc, sắp xếp, đường dẫn cũ, hostname khác hoặc một bản sao được xuất bản trên website khác. Nếu các URL này chứa nội dung giống hoặc rất gần nhau, công cụ tìm kiếm có thể nhóm chúng thành một cụm và chọn một URL đại diện để hiển thị trong kết quả.

Thẻ canonical giúp website thể hiện URL nào nên đại diện cho một nội dung. Tuy nhiên, cách khai báo cần phù hợp với quan hệ giữa các trang. Có ba tình huống thường gặp:

- **Canonical tự tham chiếu:** một trang khai báo chính URL của nó là phiên bản chuẩn.
- **Canonical cùng tên miền:** một URL trùng lặp hoặc rất giống trỏ về URL chuẩn khác trên cùng website.
- **Canonical khác tên miền:** một bản sao trên website khác trỏ về URL đại diện trên tên miền được ưu tiên.

Ba tình huống này không thể dùng thay thế tùy ý. Canonical là tín hiệu để công cụ tìm kiếm xem xét, không phải lệnh bắt buộc. Nếu URL đích không đại diện cho cùng nội dung, website có thể tạo tín hiệu sai, khiến URL quan trọng bị gộp nhầm hoặc không được chọn làm trang chuẩn.

Bài học này thuộc chương **Canonical và trùng lặp** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung giải thích cách hoạt động của canonical tự tham chiếu, canonical trong cùng tên miền và canonical xuyên tên miền; cách chọn URL chuẩn; các trường hợp nên và không nên dùng; cách đồng bộ redirect, internal links, sitemap và hreflang; cùng quy trình kiểm tra và xử lý xung đột canonical.

## 1. Canonical là gì?

Canonical URL là URL được chọn làm phiên bản đại diện cho một trang hoặc một nhóm trang trùng lặp hay rất giống nhau. Công cụ tìm kiếm có thể nhóm nhiều URL thành một cụm nội dung và chọn một URL canonical để đại diện cho cụm đó.

Ví dụ, cùng một sản phẩm có thể được truy cập qua:

~~~text
https://www.example.com/ao-so-mi/
https://www.example.com/ao-so-mi/?utm_source=email
https://www.example.com/ao-so-mi/?sort=price
https://example.com/ao-so-mi/
http://www.example.com/ao-so-mi/
~~~

Nếu các URL này cung cấp cùng một nội dung hoặc các phiên bản gần như tương đương, website có thể chọn một URL chuẩn, chẳng hạn:

~~~text
https://www.example.com/ao-so-mi/
~~~

Các URL trùng lặp có thể khai báo URL chuẩn bằng thẻ canonical hoặc dùng những tín hiệu khác như chuyển hướng và sitemap.

### Canonical giúp giải quyết vấn đề gì?

- Xác định URL website muốn người dùng nhìn thấy trong kết quả tìm kiếm.
- Gom các tín hiệu liên quan đến những URL trùng hoặc rất giống vào một URL đại diện nếu công cụ tìm kiếm chấp nhận lựa chọn đó.
- Giảm sự phân tán dữ liệu đo lường giữa nhiều URL cho cùng một nội dung.
- Hạn chế crawler phải xử lý nhiều phiên bản gần giống nhau khi có thể quản lý cấu trúc URL tốt hơn.
- Giúp website nhất quán giữa liên kết nội bộ, sitemap và URL được ưu tiên.

Canonical không phải là cách bảo vệ nội dung, không phải chuyển hướng người dùng và không bảo đảm URL được khai báo sẽ là URL được Google chọn.

### Canonical là tín hiệu, không phải chỉ thị tuyệt đối

Website có thể đề xuất URL chuẩn, nhưng Google vẫn có thể chọn URL khác nếu các tín hiệu mâu thuẫn hoặc URL khác phù hợp hơn với người dùng.

Các yếu tố có thể ảnh hưởng gồm:

- Nội dung thực tế của các URL.
- Canonical được khai báo trong HTML hoặc HTTP header.
- Redirect giữa các URL.
- Liên kết nội bộ.
- URL được đưa vào sitemap.
- HTTPS và hostname.
- Các tín hiệu bản địa hóa như hreflang.
- Khả năng truy cập và chất lượng của URL đích.

Vì vậy, cần xem canonical được khai báo là một phần của hệ thống tín hiệu, không phải một thẻ có thể buộc công cụ tìm kiếm tuân theo trong mọi trường hợp.

## 2. Phân biệt ba kiểu canonical chính

| Kiểu khai báo | URL đặt canonical | URL được chỉ định | Mục đích |
|---|---|---|---|
| Tự tham chiếu | Chính trang chuẩn | Chính URL đó | Xác nhận URL đại diện của trang |
| Cùng tên miền | Trang trùng hoặc rất giống | URL chuẩn trên cùng website | Gom các biến thể nội bộ |
| Khác tên miền | Bản sao trên website khác | URL chuẩn trên website được ưu tiên | Chỉ định bản đại diện giữa các tên miền |

### Canonical tự tham chiếu

Trang A khai báo canonical trỏ về chính URL A. Đây là cách thể hiện rằng URL đó là phiên bản website muốn dùng làm đại diện.

~~~html
<head>
  <link rel="canonical" href="https://www.example.com/huong-dan/kiem-ke-kho/">
</head>
~~~

### Canonical cùng tên miền

Trang biến thể A khai báo canonical trỏ đến trang chuẩn B trên cùng website.

~~~html
<!-- Trên URL có tham số -->
<link rel="canonical" href="https://www.example.com/ao-so-mi/">
~~~

Trang chuẩn B thường có canonical tự tham chiếu.

### Canonical khác tên miền

Một bản sao trên website đối tác khai báo canonical trỏ về bài gốc trên website nhà xuất bản.

~~~html
<!-- Trên website đối tác -->
<link rel="canonical" href="https://publisher.example.com/bao-cao-thi-truong/">
~~~

Bài gốc trên publisher.example.com thường tự tham chiếu canonical về chính nó.

Canonical xuyên tên miền được Google hỗ trợ cho nội dung trùng hoặc rất giống. Tuy nhiên, nó không phù hợp với mọi tình huống đăng lại hoặc phân phối nội dung. Cần phân biệt bản sao gần như nguyên vẹn với bài syndication đã biên tập, bổ sung hoặc thay đổi đáng kể.

## 3. Canonical tự tham chiếu

Canonical tự tham chiếu là thẻ canonical mà URL đích giống với URL của chính trang đang khai báo. Nó giúp thể hiện rõ URL mà website muốn công cụ tìm kiếm xem là phiên bản chuẩn.

### Khi nào nên dùng?

Canonical tự tham chiếu thường phù hợp với:

- Trang chủ.
- Trang danh mục.
- Trang sản phẩm có URL chính.
- Bài viết và trang hướng dẫn.
- Trang giải pháp.
- Trang giá.
- Trang địa phương.
- Trang nội dung độc lập có URL chuẩn riêng.

Ví dụ:

~~~html
<!-- URL hiện tại: https://www.example.com/dich-vu/seo/ -->
<head>
  <link rel="canonical" href="https://www.example.com/dich-vu/seo/">
</head>
~~~

Nếu trang chỉ có một URL, canonical tự tham chiếu vẫn giúp làm rõ lựa chọn của website. Google khuyến nghị đặt canonical tự tham chiếu trên trang canonical.

### Canonical tự tham chiếu không tự xử lý mọi biến thể URL

Giả sử trang sản phẩm có các URL:

~~~text
https://www.example.com/dien-thoai/abc/
https://www.example.com/dien-thoai/abc/?utm_campaign=sale
https://www.example.com/dien-thoai/abc/?color=black
~~~

Nếu CMS tự tạo canonical từ URL request hiện tại, cả ba URL có thể tự tham chiếu chính chúng. Khi đó website chưa thể hiện rằng tham số theo dõi nên được quy về URL sạch.

Cần xác định tham số nào chỉ phục vụ tracking, tham số nào thay đổi nội dung thực sự, sau đó cấu hình canonical tương ứng.

### Tránh canonical tự tham chiếu sai URL

Các lỗi phổ biến:

- Canonical lấy URL staging thay vì production.
- Canonical trỏ đến HTTP trong khi website ưu tiên HTTPS.
- Canonical dùng hostname non-www trong khi website chuẩn hóa www.
- Canonical chứa tham số tracking.
- Canonical bị sinh từ URL có session ID.
- Canonical thiếu hoặc thừa dấu gạch cuối so với URL chuẩn.
- Canonical thay đổi theo JavaScript sau khi HTML ban đầu được tải.

Canonical tự tham chiếu chỉ hữu ích khi URL được khai báo thực sự là URL chuẩn của nội dung.

## 4. Canonical trỏ đến URL chuẩn trong cùng tên miền

Canonical cùng tên miền được dùng khi một nội dung có nhiều URL trong cùng website và doanh nghiệp muốn chọn một URL đại diện.

### Ví dụ URL tham số

Trang sản phẩm có URL chuẩn:

~~~text
https://www.example.com/may-loc-khong-khi/abc/
~~~

URL có tham số tracking:

~~~text
https://www.example.com/may-loc-khong-khi/abc/?utm_source=newsletter
~~~

Trên URL có tham số, website khai báo:

~~~html
<link rel="canonical" href="https://www.example.com/may-loc-khong-khi/abc/">
~~~

Trang chuẩn tự tham chiếu:

~~~html
<link rel="canonical" href="https://www.example.com/may-loc-khong-khi/abc/">
~~~

### Các trường hợp thường gặp

| URL biến thể | URL chuẩn có thể chọn | Điều kiện |
|---|---|---|
| URL có tham số tracking | URL không có tham số | Nội dung không đổi |
| URL có session ID | URL sạch không có session ID | Session không tạo nội dung riêng |
| URL có tham số sắp xếp | Trang danh mục gốc | Chỉ thay đổi thứ tự hiển thị |
| URL có biến thể hostname | Hostname chuẩn | Nội dung tương đương |
| URL HTTP | URL HTTPS | Website đã chọn HTTPS và đích hoạt động tốt |
| URL có dấu gạch cuối khác nhau | Một định dạng chuẩn | Nội dung tương đương và quy tắc URL nhất quán |
| URL đường dẫn cũ | URL mới | Nội dung được di chuyển và URL cũ có thể redirect |

### Không phải mọi URL tham số đều là bản sao

Một tham số có thể làm thay đổi tập sản phẩm hoặc nội dung trang. Ví dụ:

- Bộ lọc màu đen chỉ hiển thị sản phẩm màu đen.
- Bộ lọc kích thước chỉ hiển thị sản phẩm có kích thước phù hợp.
- Trang tìm kiếm theo một truy vấn cụ thể.
- Trang danh mục con được tạo bởi thuộc tính có nhu cầu tìm kiếm riêng.

Nếu các trang này có giá trị độc lập, nội dung đủ khác biệt và được chủ đích index, không nên tự động canonical tất cả về trang danh mục gốc.

Hãy đánh giá xem URL biến thể có đáp ứng một nhu cầu riêng hay chỉ tạo ra một bản sao không cần thiết.

## 5. Canonical trỏ sang URL chuẩn ở tên miền khác

Canonical xuyên tên miền cho phép một trang khai báo URL đại diện nằm trên một hostname hoặc tên miền khác.

Ví dụ, nội dung gốc được xuất bản tại:

~~~text
https://publisher.example.com/huong-dan/quan-ly-ton-kho/
~~~

Một website khác lưu bản sao gần như nguyên vẹn tại:

~~~text
https://partner.example.net/thu-vien/quan-ly-ton-kho/
~~~

Trên trang partner.example.net, canonical có thể trỏ về trang gốc:

~~~html
<head>
  <link rel="canonical" href="https://publisher.example.com/huong-dan/quan-ly-ton-kho/">
</head>
~~~

Trang gốc trên publisher.example.com tự tham chiếu:

~~~html
<head>
  <link rel="canonical" href="https://publisher.example.com/huong-dan/quan-ly-ton-kho/">
</head>
~~~

### Khi nào canonical khác tên miền phù hợp?

- Một nội dung được mirror nguyên vẹn trên nhiều tên miền do yêu cầu vận hành.
- Website có nhiều domain phục vụ cùng một thư viện nội dung.
- Nội dung được chuyển sang tên miền mới nhưng chưa thể cấu hình redirect phù hợp.
- Một bản sao có nội dung trùng hoặc rất gần với bản gốc và các bên thống nhất URL nào nên đại diện trong Search.
- Tài liệu được lưu ở một domain khác nhưng bản HTML hoặc tài liệu gốc cần là URL đại diện.

### Điều kiện quan trọng

- Nội dung ở hai URL phải trùng hoặc rất giống nhau; URL đích cần đại diện đầy đủ cho nội dung ở URL bản sao.
- Mỗi URL bản sao cần ánh xạ đến đúng URL gốc tương ứng.
- URL đích phải truy cập được và đại diện cho cùng nội dung.
- Bản gốc nên có canonical tự tham chiếu.
- Bản sao cần khai báo đúng URL đích tuyệt đối.
- Các bên phải hiểu rằng công cụ tìm kiếm có thể không chấp nhận tín hiệu.
- Liên kết và sitemap nên nhất quán với URL được ưu tiên khi có thể.

Không nên trỏ mọi trang trên domain phụ về trang chủ của domain chính. Canonical cần ánh xạ từng nội dung với URL đại diện tương ứng, không phải một quy tắc gom toàn bộ website.

### Canonical xuyên tên miền không phải redirect

Khi người dùng truy cập URL trên partner.example.net, họ vẫn ở trên website đối tác. Canonical không tự chuyển trình duyệt sang publisher.example.com.

Nếu muốn người dùng và crawler được chuyển sang domain mới, cần dùng redirect phù hợp. Canonical chỉ truyền tín hiệu về URL đại diện.

## 6. Phân biệt mirror nội dung và syndication

Hai tình huống này thường bị nhầm lẫn khi sử dụng canonical khác tên miền.

### Mirror nội dung

Mirror là bản sao được duy trì gần như giống nguyên bản. Hai URL có cùng nội dung chính, cấu trúc và mục đích, nhưng được phục vụ trên các tên miền khác nhau.

Ví dụ:

- Một thư viện tài liệu được lưu trên domain chính và domain khu vực.
- Một bản HTML được phục vụ trên nhiều hostname do kiến trúc hệ thống.
- Một tài liệu kỹ thuật được mirror nguyên vẹn trên website đối tác.

Với nội dung trùng hoặc rất giống, canonical xuyên tên miền có thể là tín hiệu phù hợp nếu các bên muốn một URL đại diện.

### Syndication nội dung

Syndication là việc một nhà xuất bản khác đăng lại bài viết hoặc nội dung của nguồn ban đầu. Bản đăng lại có thể thay đổi:

- Tiêu đề.
- Đoạn mở đầu.
- Hình ảnh.
- Cấu trúc.
- Bình luận hoặc phân tích.
- Liên kết.
- Thông tin giới thiệu nhà xuất bản.
- Nội dung bổ sung theo độc giả riêng.

Nếu hai trang khác nhau đáng kể, canonical có thể không được công cụ tìm kiếm chấp nhận vì chúng không còn là bản sao đủ tương đồng.

Google hiện không khuyến nghị dùng canonical để ngăn trùng lặp từ các đối tác syndication, vì các bản đăng lại thường khác nhau. Nếu đối tác không muốn bản đăng lại xuất hiện trong Google Search, giải pháp hiệu quả hơn là đối tác dùng noindex cho bài đó theo thỏa thuận.

### Bảng so sánh

| Tiêu chí | Mirror | Syndication |
|---|---|---|
| Mức độ giống nội dung | Gần như nguyên vẹn | Có thể được biên tập hoặc bổ sung |
| Mục tiêu | Duy trì cùng một nội dung trên nhiều URL | Phân phối nội dung đến độc giả của đối tác |
| Canonical xuyên tên miền | Có thể phù hợp nếu nội dung trùng hoặc rất giống | Không nên mặc định sử dụng |
| Nếu bản sao không được xuất hiện trong Search | Canonical có thể là tín hiệu nếu đúng trường hợp | Đối tác nên dùng noindex theo thỏa thuận |
| Cần mapping URL | Có, từng trang một | Có thể cần quy ước riêng cho từng bài |
| Kết quả | Công cụ tìm kiếm có thể chọn URL đại diện | Không bảo đảm bản gốc sẽ được chọn chỉ nhờ canonical |

### Thống nhất trước khi phân phối

Trước khi syndicate nội dung, các bên nên thống nhất:

- Bên nào là nguồn xuất bản gốc.
- Bản đăng lại có được chỉnh sửa không.
- Đối tác có muốn bài xuất hiện trong tìm kiếm không.
- Có dùng noindex hoặc canonical hay không.
- Ai chịu trách nhiệm kiểm tra cấu hình.
- Cách xử lý khi nội dung gốc được cập nhật hoặc gỡ bỏ.

Canonical không thay thế thỏa thuận về bản quyền, quyền phân phối hoặc trách nhiệm nội dung.

## 7. Chọn URL chuẩn phù hợp

URL canonical nên là phiên bản tốt nhất để đại diện cho nội dung trong kết quả tìm kiếm và trải nghiệm người dùng.

### Tiêu chí lựa chọn

- Nội dung đầy đủ và đúng với mục đích trang.
- URL ổn định, có thể truy cập.
- Trả về HTTP 200 nếu là trang nội dung hoạt động bình thường.
- Có thể crawl và không bị noindex ngoài ý muốn.
- Dùng giao thức HTTPS khi website đã chuẩn hóa HTTPS.
- Dùng hostname chuẩn của website.
- Không chứa tham số tracking không cần thiết.
- Không phải URL redirect.
- Phù hợp với ngôn ngữ và thị trường của nội dung.
- Có liên kết nội bộ và sitemap trỏ nhất quán.

### Canonical nên trỏ trực tiếp đến URL cuối cùng

Tránh chuỗi:

~~~text
URL A -> canonical URL B -> canonical URL C
~~~

Nên để URL A trỏ trực tiếp đến URL C nếu C là trang đại diện cuối cùng.

Nếu URL B chuyển hướng sang C, hãy cập nhật canonical để trỏ thẳng đến C và đồng bộ liên kết nội bộ.

### Không chọn canonical chỉ vì URL ngắn hơn

URL ngắn và dễ đọc thường thuận tiện, nhưng độ dài không phải tiêu chí quyết định. URL chuẩn phải đại diện cho đúng nội dung và đáp ứng nhu cầu người dùng.

Ví dụ, một trang sản phẩm chi tiết có thể là URL đại diện phù hợp hơn trang danh mục chung, dù URL sản phẩm dài hơn.

## 8. Cách khai báo canonical trong HTML

Với trang HTML, canonical thường được khai báo bằng phần tử link trong khu vực head.

### Canonical tự tham chiếu

~~~html
<!doctype html>
<html lang="vi">
<head>
  <title>Hướng dẫn quản lý tồn kho</title>
  <link
    rel="canonical"
    href="https://www.example.com/huong-dan/quan-ly-ton-kho/"
  >
</head>
<body>
  <h1>Hướng dẫn quản lý tồn kho</h1>
</body>
</html>
~~~

### Canonical cùng tên miền

Trên URL biến thể:

~~~html
<head>
  <link
    rel="canonical"
    href="https://www.example.com/danh-muc/may-loc-khong-khi/"
  >
</head>
~~~

### Canonical khác tên miền

Trên website đối tác:

~~~html
<head>
  <link
    rel="canonical"
    href="https://publisher.example.com/bao-cao/thi-truong/"
  >
</head>
~~~

### Quy tắc triển khai

- Đặt canonical trong phần head hợp lệ của HTML.
- Dùng URL tuyệt đối gồm giao thức và hostname.
- Chỉ khai báo một URL canonical nhất quán cho mỗi trang.
- Không để plugin SEO và template cùng sinh hai canonical khác nhau.
- Không tạo canonical trong body.
- Không dùng fragment URL làm canonical.
- Đảm bảo canonical đích không chuyển hướng hoặc trả lỗi.
- Không để JavaScript ghi đè canonical theo cách mâu thuẫn.
- Kiểm tra HTML được render cuối cùng, không chỉ cấu hình trong CMS.

Google hỗ trợ URL tương đối, nhưng khuyến nghị dùng URL tuyệt đối để giảm lỗi khi chuyển môi trường hoặc thay đổi hostname.

## 9. Canonical bằng HTTP response header

Với một số tài nguyên không phải HTML, chẳng hạn PDF, website có thể khai báo canonical bằng HTTP Link header.

Ví dụ, một file DOCX là bản sao của PDF và muốn PDF làm URL đại diện:

~~~http
HTTP/1.1 200 OK
Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document
Link: <https://www.example.com/tai-lieu/bao-cao.pdf>; rel="canonical"
~~~

Cách này hữu ích khi không có HTML head để đặt thẻ canonical.

### Khi nào nên dùng?

- PDF và tài liệu tải xuống.
- Tài nguyên có định dạng không hỗ trợ phần tử HTML head.
- Hệ thống có thể cấu hình response header chính xác.

### Lưu ý

- Dùng URL tuyệt đối.
- Kiểm tra header thực tế qua response.
- Chọn một phương pháp khai báo (HTML hoặc HTTP header) để giảm nguy cơ hai nguồn gửi URL khác nhau.
- Đảm bảo URL đích là nội dung đại diện tương ứng.
- Kiểm tra tài liệu kỹ thuật của công cụ tìm kiếm về định dạng được hỗ trợ.

Google hỗ trợ canonical qua HTTP header cho web search; cách triển khai cần được kiểm tra theo loại tài nguyên và mục tiêu tìm kiếm.

## 10. Kết hợp canonical với redirect và sitemap

Canonical không phải phương pháp duy nhất để chọn URL đại diện. Redirect và sitemap cũng là các tín hiệu canonicalization.

### Mức độ tín hiệu theo hướng dẫn Google

| Phương pháp | Mức tín hiệu tương đối | Trường hợp sử dụng |
|---|---|---|
| Redirect vĩnh viễn | Mạnh nhất trong ba phương pháp | URL cũ không còn cần phục vụ độc lập |
| rel="canonical" | Mạnh | URL trùng hoặc rất giống vẫn cần truy cập |
| Sitemap inclusion | Yếu | Khai báo URL chuẩn mà website muốn công cụ tìm kiếm biết |

Các tín hiệu có thể được kết hợp để làm rõ lựa chọn. Theo hướng dẫn Google, redirect là tín hiệu mạnh hơn rel="canonical", còn sitemap là tín hiệu yếu hơn. Tuy nhiên, không nên để các phương pháp chỉ đến những URL khác nhau.

### Ví dụ cấu hình nhất quán

Giả sử URL chuẩn là:

~~~text
https://www.example.com/san-pham/abc/
~~~

Website nên:

- Redirect HTTP sang HTTPS.
- Redirect hostname non-www sang www nếu www là chuẩn.
- Đặt canonical tự tham chiếu trên URL chuẩn.
- Để URL chuẩn trong sitemap.
- Dùng URL chuẩn trong internal links.
- Để URL tham số tracking canonical về URL sạch.
- Không khai báo một canonical khác trong HTTP header.

### Khi nào dùng redirect thay canonical?

Dùng redirect khi URL cũ không cần tiếp tục phục vụ nội dung độc lập, ví dụ:

- Chuyển domain.
- Thay đổi cấu trúc URL.
- Gộp hai trang thành một.
- Loại bỏ URL cũ và chuyển người dùng đến nội dung thay thế phù hợp.
- Chuẩn hóa www/non-www hoặc HTTP/HTTPS.

Dùng canonical khi URL biến thể vẫn cần truy cập, nhưng website muốn công cụ tìm kiếm ưu tiên một URL đại diện.

Không redirect các trang có nội dung khác nhau chỉ vì chúng cùng chủ đề. Redirect cần đưa người dùng đến nội dung thay thế hợp lý.

## 11. Phân biệt canonical với noindex và robots.txt

Ba cơ chế này xử lý ba vấn đề khác nhau.

| Cơ chế | Mục tiêu | Tác động |
|---|---|---|
| Canonical | Chọn URL đại diện trong nhóm nội dung trùng hoặc rất giống | Gợi ý URL nào nên đại diện |
| noindex | Yêu cầu không đưa trang vào chỉ mục | Trang bị loại khỏi kết quả sau khi crawler đọc chỉ thị |
| robots.txt | Hướng dẫn crawler không truy cập một đường dẫn | Ngăn hoặc hạn chế crawl theo quy tắc |

### Không dùng robots.txt để canonicalize

Nếu URL bị chặn bởi robots.txt, crawler có thể không đọc được canonical trên trang. URL vẫn có thể được biết đến và xuất hiện trong chỉ mục mà không có nội dung đầy đủ.

### Không dùng noindex để chọn URL canonical thay thế

Nếu một URL là bản sao của trang khác và muốn gom tín hiệu về URL chuẩn, canonical thường phù hợp hơn noindex. Noindex yêu cầu loại trang khỏi Search, không phải chuyển tín hiệu canonical sang trang khác.

### Khi nào noindex phù hợp?

- Trang kết quả tìm kiếm nội bộ không cần xuất hiện trong Search.
- Trang tiện ích không có giá trị tìm kiếm riêng.
- Bản đăng lại được đối tác syndication chủ động không cho index.
- Trang thử nghiệm hoặc nội dung nội bộ có thể truy cập nhưng không nên xuất hiện công khai, nếu không cần kiểm soát truy cập bảo mật.

Không dùng noindex thay thế authentication hoặc phân quyền. Trang riêng tư phải được bảo vệ ở tầng ứng dụng và máy chủ.

## 12. Canonical và hreflang cho website đa ngôn ngữ

Canonical và hreflang giải quyết hai vấn đề khác nhau:

- Canonical chỉ định URL đại diện trong nhóm nội dung trùng hoặc rất giống.
- Hreflang chỉ ra phiên bản ngôn ngữ hoặc khu vực phù hợp với người dùng.

### Mỗi ngôn ngữ thường có canonical riêng

Ví dụ:

~~~text
https://www.example.com/vi/phan-mem-quan-ly-kho/
https://www.example.com/en/inventory-management-software/
~~~

Nếu hai trang phục vụ hai ngôn ngữ và thị trường khác nhau, mỗi trang nên canonical về chính URL cùng ngôn ngữ của nó. Hreflang kết nối các phiên bản ngôn ngữ/khu vực.

Không nên canonical tất cả phiên bản tiếng Việt, tiếng Anh và tiếng Nhật về một URL tiếng Anh chỉ vì chúng cùng chủ đề.

### Ví dụ HTML minh họa

~~~html
<head>
  <link rel="canonical" href="https://www.example.com/vi/phan-mem-quan-ly-kho/">
  <link rel="alternate" hreflang="vi" href="https://www.example.com/vi/phan-mem-quan-ly-kho/">
  <link rel="alternate" hreflang="en" href="https://www.example.com/en/inventory-management-software/">
  <link rel="alternate" hreflang="x-default" href="https://www.example.com/">
</head>
~~~

Mỗi phiên bản cần có cấu hình phù hợp và các tín hiệu hreflang tương ứng. Canonical nên trỏ đến trang cùng ngôn ngữ, hoặc phương án thay thế phù hợp nhất nếu không có trang tương ứng.

### Nội dung cùng ngôn ngữ ở nhiều thị trường

Nếu hai trang tiếng Anh cho Mỹ và Anh gần như giống nhau, Google có thể xem chúng là bản trùng. Hreflang có thể giúp hệ thống hiểu phiên bản khu vực phù hợp. Hãy giữ nội dung, giá, đơn vị, điều kiện và thông tin địa phương nhất quán với thị trường.

Không dùng canonical về một quốc gia mặc định nếu website thực sự muốn phục vụ các phiên bản địa phương riêng.

## 13. Các tình huống canonical trong thương mại điện tử

Website thương mại điện tử thường sinh nhiều URL từ bộ lọc, sắp xếp, biến thể sản phẩm và chiến dịch.

### URL sắp xếp

Nếu URL chỉ thay đổi thứ tự hiển thị:

~~~text
/dien-thoai/
/dien-thoai/?sort=price-asc
/dien-thoai/?sort=rating
~~~

Có thể canonical các URL sắp xếp về danh mục gốc nếu nội dung cơ bản là cùng một tập sản phẩm.

### URL bộ lọc

Nếu bộ lọc tạo ra tập sản phẩm khác:

~~~text
/dien-thoai/?brand=abc
/dien-thoai/?brand=abc&price=10-20
/dien-thoai/?color=black
~~~

Không nên tự động canonical tất cả về danh mục gốc. Hãy xem tổ hợp bộ lọc có nhu cầu tìm kiếm, nội dung riêng và giá trị độc lập không.

- Nếu chỉ là biến thể tạm thời, ít giá trị và rất giống trang gốc, có thể canonical về URL gốc.
- Nếu là landing page có nhu cầu tìm kiếm riêng và nội dung hữu ích, cân nhắc URL chuẩn riêng.
- Nếu tổ hợp tạo vô số URL không cần thiết, quản lý crawl và index theo chiến lược faceted navigation.

### Biến thể sản phẩm

Ví dụ một sản phẩm có nhiều màu:

~~~text
/ao-khoac/abc/
/ao-khoac/abc/?color=black
/ao-khoac/abc/?color=blue
~~~

Nếu các biến thể gần như giống nhau và người dùng có thể chọn màu trên cùng trang, canonical về trang sản phẩm chính có thể phù hợp.

Nếu mỗi biến thể có thông tin riêng, tồn kho, giá, hình ảnh và nhu cầu tìm kiếm độc lập, cần đánh giá xem nên giữ URL riêng và tự tham chiếu hay không.

### Trang phân trang

Trang 1 và trang 2 thường chứa các tập sản phẩm khác nhau. Không nên canonical mọi trang phân trang về trang 1 chỉ vì cùng danh mục.

Nếu trang 2 có nội dung riêng, hãy dùng URL canonical phù hợp cho chính nó, trừ khi đó thực sự là bản trùng của trang khác. Không dùng canonical để xóa các trang có nội dung khác nhau.

## 14. Canonical trong quá trình chuyển domain và thay đổi URL

Khi website chuyển domain hoặc thay đổi cấu trúc URL, mục tiêu là giữ cho người dùng và công cụ tìm kiếm nhận diện được nội dung tương ứng.

### Ưu tiên redirect vĩnh viễn khi có thể

Ví dụ:

~~~text
old.example.com/bai-viet-a/
new.example.com/bai-viet-a/
~~~

Nếu nội dung đã chuyển hẳn, dùng redirect vĩnh viễn từ URL cũ sang URL mới tương ứng. Redirect giúp người dùng và crawler đến địa chỉ mới.

### Khi không thể redirect

Canonical xuyên tên miền có thể là một tín hiệu thay thế trong một số tình huống mirror nội dung, nhưng không mạnh và rõ như redirect đối với việc chuyển địa chỉ lâu dài.

Cần:

- Mapping từng URL cũ sang URL mới tương ứng.
- Không trỏ toàn bộ URL cũ về trang chủ.
- Giữ nội dung tương ứng ở URL đích.
- Cập nhật canonical, sitemap và internal links.
- Kiểm tra redirect nếu sau đó có thể triển khai.
- Theo dõi canonical Google chọn và trạng thái index.

### Không dùng canonical như công cụ di chuyển duy nhất khi có thể redirect

Canonical không chuyển người dùng, không tự cập nhật bookmark và không bảo đảm mọi tín hiệu sẽ được chuyển giống redirect. Nếu URL cũ không còn cần hoạt động, redirect thường là phương án phù hợp hơn.

## 15. Các lỗi canonical thường gặp

### Canonical trỏ đến URL lỗi

URL đích trả 404, 5xx, redirect hoặc bị chặn. Khi đó, công cụ tìm kiếm khó dùng URL này làm đại diện.

Cách xử lý: canonical trỏ trực tiếp đến URL cuối cùng, có thể truy cập và trả nội dung hợp lệ.

### Canonical trỏ đến trang không liên quan

Ví dụ, mọi trang sản phẩm đều canonical về trang chủ. Đây không phải cách xử lý trùng lặp hợp lệ vì trang chủ không đại diện cho nội dung của từng sản phẩm.

Cách xử lý: ánh xạ từng trang trùng về URL đại diện tương ứng; nếu không có nội dung tương đương, giữ trang riêng hoặc quyết định vòng đời URL.

### Canonical tự tham chiếu trên mọi biến thể

CMS lấy URL request hiện tại và tự sinh canonical. URL tracking hoặc filter vì vậy tự canonical thay vì trỏ về URL chuẩn.

Cách xử lý: chuẩn hóa URL dựa trên logic nội dung và quy tắc tham số.

### Nhiều canonical trên cùng trang

Plugin SEO, theme và mã tùy chỉnh có thể sinh nhiều thẻ canonical khác nhau.

Cách xử lý: chỉ giữ một canonical rõ ràng, kiểm tra HTML cuối cùng và HTTP header.

### Canonical trong body

Thẻ canonical đặt sai vị trí hoặc HTML head không hợp lệ có thể khiến tín hiệu bị bỏ qua.

Cách xử lý: đặt phần tử link canonical trong head hợp lệ hoặc dùng HTTP Link header phù hợp với loại tài nguyên.

### Canonical xung đột với sitemap và internal links

HTML chỉ URL A, sitemap liệt kê URL B, còn internal links trỏ URL C.

Cách xử lý: đồng bộ tất cả tín hiệu về một URL chuẩn.

### Canonical chéo tên miền do cấu hình sai hoặc bị xâm nhập

Một mã độc hoặc cấu hình sai có thể chèn canonical trỏ đến website khác. Đây là dấu hiệu cần điều tra bảo mật, đặc biệt nếu URL đích không thuộc doanh nghiệp.

Cách xử lý:

- Kiểm tra mã nguồn và template.
- Kiểm tra plugin, CMS và quyền quản trị.
- So sánh HTML nguồn với HTML render.
- Kiểm tra HTTP Link header.
- Tìm các thay đổi bất thường trong hệ thống deploy.
- Khôi phục canonical đúng và kiểm tra URL Inspection.

## 16. Quy trình chọn canonical cho một nhóm URL

### Bước 1: Thu thập URL trong cùng cụm

Lấy URL từ crawl, sitemap, CMS, Search Console và dữ liệu phân tích. Nhóm các URL có nội dung giống hoặc rất gần nhau.

### Bước 2: So sánh nội dung

Kiểm tra:

- Chủ đề và mục đích.
- Nội dung chính.
- Sản phẩm hoặc dữ liệu hiển thị.
- Title và H1.
- Ngôn ngữ và thị trường.
- Các phần khác biệt có ảnh hưởng đến người dùng.
- Tính độc lập của nhu cầu tìm kiếm.

Không chỉ so sánh URL hoặc title. Hai URL khác nhau có thể cùng nội dung; hai URL gần giống nhau về tên có thể lại phục vụ hai nhu cầu khác nhau.

### Bước 3: Xác định URL đại diện

Chọn URL:

- Đúng nội dung.
- Ổn định.
- Có thể truy cập.
- Có thể index.
- Phù hợp ngôn ngữ.
- Có thể duy trì lâu dài.
- Là URL mà doanh nghiệp muốn người dùng nhìn thấy.

### Bước 4: Chọn phương pháp

- Redirect nếu URL cũ không cần phục vụ riêng.
- rel="canonical" nếu bản sao vẫn cần truy cập nhưng muốn chỉ định URL đại diện.
- Sitemap để củng cố lựa chọn URL chuẩn.
- Noindex nếu trang thực sự không nên xuất hiện trong Search và không cần gom tín hiệu canonical.
- Không dùng robots.txt làm phương pháp canonicalization.

### Bước 5: Đồng bộ tín hiệu

- Canonical trong HTML hoặc HTTP header.
- Internal links.
- Sitemap.
- Redirect.
- HTTPS và hostname.
- Hreflang nếu website đa ngôn ngữ.

### Bước 6: Kiểm tra và theo dõi

- Crawl lại toàn bộ nhóm URL.
- Kiểm tra response status.
- Xem canonical được khai báo.
- Xem canonical Google chọn trong URL Inspection.
- Theo dõi trạng thái index và dữ liệu tìm kiếm.
- Ghi lại URL nguồn, URL đích và người chịu trách nhiệm.

~~~mermaid
flowchart TD
    A["Thu thập các URL có nội dung giống hoặc rất gần"] --> B["So sánh nội dung và mục đích"]
    B --> C{"Có thực sự trùng hoặc rất giống?"}
    C -->|Không| D["Giữ URL riêng và tự tham chiếu nếu phù hợp"]
    C -->|Có| E{"URL cũ có cần tiếp tục phục vụ?"}
    E -->|Không| F["Dùng redirect vĩnh viễn"]
    E -->|Có| G{"Bản sao cùng tên miền?"}
    G -->|Có| H["Canonical về URL chuẩn cùng domain"]
    G -->|Không| I["Đánh giá cross-domain canonical và thỏa thuận"]
    D --> J["Đồng bộ sitemap và internal links"]
    F --> J
    H --> J
    I --> J
    J --> K["Crawl và kiểm tra canonical Google chọn"]
    K --> L["Theo dõi index và hiệu suất"]
~~~

## 17. Kiểm tra canonical bằng công cụ

### Xem HTML nguồn

Mở trang và kiểm tra phần head trong View Source hoặc công cụ developer. Tìm phần tử link có rel canonical.

Kiểm tra:

- Có đúng một canonical không?
- URL có phải absolute URL không?
- Có trỏ đến URL chuẩn dự kiến không?
- URL đích có trả 200 không?
- Canonical có thay đổi sau JavaScript không?
- Có thẻ canonical trong body hoặc HTML lỗi không?

### Kiểm tra HTTP response header

Với tài nguyên PDF hoặc trường hợp canonical được khai báo ở HTTP header, kiểm tra response header để tìm Link có rel canonical.

Không chỉ nhìn HTML nếu máy chủ cũng gửi canonical header. Hai phương pháp không nên chỉ đến các URL khác nhau.

### Dùng Search Console URL Inspection

URL Inspection giúp xem:

- User-declared canonical: canonical website khai báo.
- Google-selected canonical: canonical Google chọn.
- Trạng thái lập chỉ mục.
- Lần crawl gần nhất.
- Một số thông tin về trang đã crawl.

Nếu Google chọn canonical khác, hãy xem đó là tín hiệu cần điều tra. Không nên chỉ gửi yêu cầu index lại mà không kiểm tra nội dung và các tín hiệu kỹ thuật.

### Dùng crawler SEO

Công cụ crawl website có thể giúp tìm:

- URL thiếu canonical.
- Nhiều canonical trên một trang.
- Canonical trỏ đến redirect.
- Canonical trỏ đến 404 hoặc 5xx.
- Canonical khác tên miền ngoài dự kiến.
- Canonical không nằm trong sitemap.
- URL nội bộ liên kết đến phiên bản không chuẩn.
- Canonical chain hoặc vòng lặp.
- URL có canonical khác nhau giữa HTML và HTTP header.

Kết quả crawl cần được đối chiếu với dữ liệu Search Console và log khi cần. Công cụ nội bộ chỉ đọc tín hiệu website khai báo, không thể biết chắc Google đã chọn URL nào.

## 18. Đo lường kết quả canonicalization

Không đánh giá canonicalization chỉ bằng số lượng URL được gộp. Cần xem các URL quan trọng có được đại diện đúng và dữ liệu có trở nên nhất quán hơn không.

### Chỉ số kỹ thuật

| Chỉ số | Mục đích |
|---|---|
| Tỷ lệ URL có canonical hợp lệ | Kiểm tra mức độ triển khai |
| Canonical trỏ đến redirect | Phát hiện URL đích chưa được chuẩn hóa |
| Canonical trỏ đến lỗi | Phát hiện URL đích không hoạt động |
| Canonical khác hostname ngoài dự kiến | Phát hiện lỗi cấu hình hoặc rủi ro bảo mật |
| URL trong sitemap không phải canonical | Phát hiện tín hiệu mâu thuẫn |
| Internal links đến URL biến thể | Kiểm tra sự nhất quán điều hướng |
| Google-selected canonical khác user-declared | Tìm nhóm cần điều tra |

### Chỉ số tìm kiếm

- Lượt hiển thị và lượt nhấp của URL canonical.
- Trạng thái lập chỉ mục của URL đại diện.
- Số URL trùng được nhóm lại.
- Truy vấn mà URL canonical nhận được.
- Mức ổn định của URL trong Search Console.
- Hiệu suất sau khi hợp nhất các phiên bản trùng lặp.

Khi canonical trỏ sang tên miền khác mà doanh nghiệp không sở hữu, dữ liệu Search Console của website nguồn có thể không hiển thị toàn bộ traffic của bản sao trên property bên ngoài. Cần lưu ý giới hạn này khi tổng hợp báo cáo.

### Ghi nhận trước và sau

Trước khi triển khai, lưu:

- Danh sách URL trong cụm.
- Canonical khai báo.
- Canonical Google chọn.
- HTTP status.
- Sitemap và internal links.
- Lượt hiển thị, lượt nhấp.
- Ngày kiểm tra.

Sau khi triển khai, crawl lại cùng phạm vi và theo dõi dữ liệu Search Console. Việc đánh giá lại canonical có thể cần thời gian sau khi Google crawl và xử lý lại các URL.

## 19. Ví dụ thực hành: canonical tự tham chiếu và canonical cùng tên miền

Một website bán thiết bị gia dụng có trang sản phẩm:

~~~text
https://www.example.com/may-loc-khong-khi/abc/
~~~

Trang này có URL tracking:

~~~text
https://www.example.com/may-loc-khong-khi/abc/?utm_source=email
~~~

Và URL sắp xếp trong danh mục:

~~~text
https://www.example.com/may-loc-khong-khi/?sort=price
~~~

### Cấu hình đề xuất

| URL | Canonical đề xuất | Lý do |
|---|---|---|
| Trang sản phẩm chuẩn | Tự tham chiếu | Là URL đại diện của sản phẩm |
| Trang sản phẩm có UTM | URL sản phẩm chuẩn | UTM không thay đổi nội dung |
| Danh mục sắp xếp theo giá | Danh mục gốc nếu chỉ thay thứ tự | Nội dung cơ bản là cùng tập sản phẩm |

Nếu một URL bộ lọc chỉ hiển thị sản phẩm màu đen và có giá trị tìm kiếm riêng, cần đánh giá riêng thay vì canonical máy móc về danh mục gốc.

### Kiểm tra sau triển khai

- Trang sản phẩm chuẩn trả 200.
- URL UTM khai báo canonical về trang sản phẩm chuẩn.
- Internal links trỏ đến URL sạch.
- Sitemap chứa URL chuẩn.
- Không có canonical khác trong HTTP header.
- Search Console ghi nhận canonical mong muốn sau lần crawl phù hợp.

## 20. Ví dụ thực hành: canonical xuyên tên miền cho bản mirror

Một doanh nghiệp xuất bản báo cáo kỹ thuật trên domain chính và mirror nguyên vẹn trên domain khu vực do yêu cầu hạ tầng.

URL gốc:

~~~text
https://docs.example.com/reports/seo-audit/
~~~

URL mirror:

~~~text
https://library.example.net/reports/seo-audit/
~~~

### Cấu hình

Trên docs.example.com:

~~~html
<link rel="canonical" href="https://docs.example.com/reports/seo-audit/">
~~~

Trên library.example.net:

~~~html
<link rel="canonical" href="https://docs.example.com/reports/seo-audit/">
~~~

### Điều cần xác minh

- Hai trang có cùng nội dung hoặc rất gần nhau.
- URL gốc trả 200 và có thể crawl.
- Canonical trên bản mirror trỏ chính xác đến URL gốc.
- Không có redirect hoặc noindex mâu thuẫn.
- Mỗi trang được ánh xạ đúng một-một.
- Các bên thống nhất URL nào nên đại diện trong Search.
- URL gốc có thể truy cập từ người dùng mục tiêu.

Nếu bản mirror được dịch, bổ sung nội dung hoặc điều chỉnh đáng kể theo thị trường, không nên mặc định canonical về bản gốc. Hãy đánh giá nhu cầu độc lập và cấu hình hreflang nếu đó là các phiên bản ngôn ngữ/khu vực.

## 21. Ví dụ thực hành: syndication bài viết

Một nhà xuất bản đăng bài phân tích trên website chính. Đối tác đăng lại bài, nhưng thay tiêu đề, đoạn mở đầu, thêm bình luận của biên tập viên và hình ảnh riêng.

Hai trang không còn là bản mirror nguyên vẹn. Google khuyến nghị không mặc định dùng canonical để ngăn trùng lặp trong trường hợp syndication vì các bản thường khác nhau đáng kể.

### Các lựa chọn cần thống nhất

| Mục tiêu | Cách xử lý có thể phù hợp |
|---|---|
| Đối tác không muốn bài đăng lại xuất hiện trong Google Search | Đối tác đặt noindex cho bài theo thỏa thuận |
| Hai bên muốn mỗi bài phục vụ độc giả riêng | Mỗi trang có thể tự tham chiếu; cần chấp nhận công cụ tìm kiếm có thể lọc một bản nếu chúng quá giống |
| Hai bên có bản mirror gần như giống hệt | Có thể cân nhắc canonical xuyên tên miền |
| Nội dung đã được viết lại thành bài độc lập | Không dùng canonical chỉ vì chủ đề giống nhau |

Không nên dùng canonical như cách bảo đảm website gốc luôn được xếp hạng cao hơn. Nếu bản đăng lại không có quyền kiểm soát canonical hoặc noindex, nhà xuất bản gốc không thể tự đặt thẻ trên website đối tác.

## 22. Checklist nghiệm thu canonical

### Xác định quan hệ nội dung

- Các URL có thực sự trùng hoặc rất giống nhau không?
- Có khác biệt ảnh hưởng đến nhu cầu người dùng không?
- Có phải phiên bản ngôn ngữ hoặc thị trường riêng không?
- Có phải mirror hay syndication?
- Mỗi trang có cần tồn tại và được index riêng không?

### Chọn URL chuẩn

- URL đại diện đúng nội dung.
- URL đích ổn định và truy cập được.
- URL đích trả HTTP 200 nếu là trang hoạt động.
- URL đích không bị noindex ngoài ý muốn.
- URL đích không bị robots.txt chặn.
- URL đích phù hợp ngôn ngữ.
- Canonical trỏ trực tiếp đến URL cuối cùng.

### Triển khai

- Canonical nằm trong head hợp lệ hoặc HTTP header phù hợp.
- Dùng URL tuyệt đối.
- Chỉ có một canonical nhất quán.
- Trang chuẩn tự tham chiếu.
- Trang trùng trỏ đến đúng URL chuẩn.
- Không có canonical xung đột giữa HTML và header.
- Không có canonical khác trong sitemap.
- Internal links dùng URL chuẩn.
- Redirect được cấu hình đúng khi URL cũ không còn cần phục vụ.

### Kiểm tra và theo dõi

- Crawl lại các URL trong cụm.
- Kiểm tra response status.
- Kiểm tra canonical được khai báo.
- Kiểm tra Google-selected canonical.
- Kiểm tra sitemap và internal links.
- Theo dõi trạng thái index.
- Ghi nhận ngày, người phụ trách và lý do thay đổi.
- Kiểm tra lại sau khi nội dung hoặc cấu trúc URL thay đổi.

## 23. Những sai lầm cần tránh

- **Tự tham chiếu trên mọi URL biến thể:** tham số tracking bị biến thành URL chuẩn riêng.
- **Canonical mọi trang về trang chủ:** URL đích không đại diện cho nội dung.
- **Canonical giữa các trang chỉ cùng chủ đề:** canonical dành cho nội dung trùng hoặc rất giống, không phải thay thế liên kết nội bộ.
- **Canonical mọi bộ lọc về danh mục gốc:** có thể xóa tín hiệu của trang lọc có giá trị riêng.
- **Canonical trang 2 về trang 1:** hai trang phân trang có nội dung khác nhau.
- **Canonical mọi ngôn ngữ về một ngôn ngữ:** làm sai cấu trúc quốc tế hóa.
- **Dùng canonical cho syndication theo mặc định:** nội dung đăng lại có thể khác đáng kể.
- **Dùng canonical thay redirect khi URL đã ngừng hoạt động:** người dùng vẫn ở URL cũ.
- **Dùng noindex để chọn URL đại diện:** làm URL bị loại khỏi Search thay vì gom tín hiệu.
- **Dùng robots.txt để canonicalize:** crawler có thể không đọc được canonical.
- **Canonical trỏ đến redirect hoặc lỗi:** URL đích không phải phiên bản cuối cùng.
- **Có nhiều canonical trên một trang:** tín hiệu mâu thuẫn.
- **Không đồng bộ sitemap và internal links:** website tự gửi các tín hiệu khác nhau.
- **Không kiểm tra canonical Google chọn:** giả định thẻ khai báo luôn được tuân thủ.
- **Không điều tra canonical chéo tên miền bất thường:** có thể bỏ lỡ lỗi cấu hình hoặc xâm nhập.

## 24. Nguồn tham khảo chính thức

Canonicalization là một phần của quy trình crawl và indexing. Khi triển khai, hãy đối chiếu tài liệu hiện hành của Google và tiêu chuẩn liên quan:

- Google Search Central – [How to specify a canonical URL with rel="canonical" and other methods](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): cách khai báo canonical, thứ tự tín hiệu, self-referencing canonical, redirect, sitemap và HTTP header.
- Google Search Central – [Fix canonicalization issues](https://developers.google.com/search/docs/crawling-indexing/canonicalization-troubleshooting): cách điều tra Google-selected canonical, lỗi kỹ thuật, nội dung đa ngôn ngữ, mirror và syndication.
- Search Console Help – [Canonical URL](https://support.google.com/webmasters/answer/10347851): khái niệm URL canonical và cách Google nhóm các trang trùng hoặc gần giống, kể cả khác tên miền.
- Google Search Central – [Redirects and Google Search](https://developers.google.com/search/docs/crawling-indexing/301-redirects): cách redirect ảnh hưởng đến lựa chọn URL đại diện.
- IETF – [RFC 6596: The Canonical Link Relation](https://www.rfc-editor.org/rfc/rfc6596): định nghĩa quan hệ canonical và yêu cầu tài nguyên đích là nội dung trùng hoặc bao hàm nội dung nguồn.

## Kết luận

Canonical tự tham chiếu xác nhận URL mà website muốn dùng làm đại diện cho chính trang đó. Canonical cùng tên miền giúp các URL biến thể hoặc bản sao trong một website trỏ về URL chuẩn. Canonical khác tên miền có thể dùng cho bản mirror hoặc nội dung trùng rất giống trên một domain khác, nhưng cần mapping chính xác và sự nhất quán giữa các bên.

Hãy chọn canonical dựa trên quan hệ nội dung thực tế. Dùng redirect khi URL cũ không còn cần phục vụ; dùng canonical khi bản sao vẫn cần truy cập nhưng nên có một URL đại diện; dùng noindex khi nội dung thực sự không nên xuất hiện trong Search; và dùng hreflang để kết nối các phiên bản ngôn ngữ/khu vực. Sau triển khai, đồng bộ internal links, sitemap và các tín hiệu kỹ thuật, rồi kiểm tra URL canonical Google chọn để phát hiện cấu hình sai hoặc nội dung bị nhóm nhầm.
