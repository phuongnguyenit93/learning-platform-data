# Chọn canonical qua HTML hoặc HTTP Link header cho trang web và tài liệu PDF

Canonical giúp website chỉ ra URL đại diện khi cùng một nội dung có thể truy cập qua nhiều địa chỉ. Với trang HTML, cách triển khai phổ biến là phần tử liên kết có thuộc tính rel="canonical" trong phần head. Với tài nguyên không phải HTML như PDF, website có thể gửi chỉ thị canonical qua HTTP Link header vì tệp không có phần head HTML để đặt thẻ link.

Chọn đúng phương thức là một phần của quản lý URL và nội dung trùng lặp. Một website có thể có URL chứa tham số tracking, phiên bản www và non-www, trang HTML cùng bản PDF tải xuống, hoặc nhiều địa chỉ dẫn tới cùng một tài liệu. Nếu các tín hiệu canonical không nhất quán, công cụ tìm kiếm có thể chọn một URL khác với URL website mong muốn.

Canonical là tín hiệu, không phải lệnh tuyệt đối. Công cụ tìm kiếm có thể xem xét nội dung, redirect, liên kết nội bộ, sitemap và những tín hiệu khác trước khi chọn URL đại diện. Vì vậy, cần xác định hai URL có thực sự tương đương hay không, chọn đích canonical phù hợp, triển khai đúng ở HTML hoặc HTTP response, rồi kiểm tra trên URL công khai.

Bài học này tập trung vào cách chọn canonical qua HTML cho trang web và qua HTTP Link header cho PDF, cách quyết định giữa HTML và PDF, xử lý URL biến thể, phối hợp với redirect, robots và sitemap, triển khai trên CMS hoặc máy chủ, kiểm tra header thực tế và khắc phục tình trạng công cụ tìm kiếm chọn canonical khác.

## 1. Canonical là gì và giải quyết vấn đề nào?

Canonical là cách website gợi ý URL đại diện cho một nội dung khi có nhiều URL trùng lặp hoặc rất tương tự. URL được chỉ định là canonical thường được gọi là URL chuẩn; các URL còn lại là phiên bản thay thế hoặc biến thể.

Ví dụ, cùng một bài hướng dẫn có thể được truy cập qua:

~~~text
https://www.example.com/huong-dan/ve-sinh-may/
https://www.example.com/huong-dan/ve-sinh-may/?utm_source=email
https://www.example.com/huong-dan/ve-sinh-may/?ref=newsletter
~~~

Nếu các tham số chỉ dùng để đo nguồn truy cập và không thay đổi nội dung chính, website thường muốn URL sạch là phiên bản đại diện.

### Vì sao cần chọn URL đại diện?

- Giảm sự phân tán tín hiệu giữa những URL có nội dung giống hoặc gần giống.
- Giúp công cụ tìm kiếm hiểu phiên bản nào nên được ưu tiên trong chỉ mục.
- Hạn chế việc crawler phải xử lý nhiều biến thể không cần thiết.
- Giữ liên kết nội bộ và sitemap hướng tới URL mong muốn.
- Giúp báo cáo hiệu suất và quản lý nội dung rõ ràng hơn.

Canonical không tự xóa URL thay thế khỏi website và không chuyển người dùng từ URL này sang URL khác. Nếu người dùng truy cập URL có tham số, họ vẫn có thể ở lại URL đó; canonical chỉ là tín hiệu dành cho công cụ tìm kiếm.

### Canonical không phải cách sửa mọi URL trùng lặp

Trước khi khai báo canonical, cần xác định quan hệ giữa các URL:
- Nếu một URL đã được thay thế hoàn toàn và người dùng nên đến URL mới, redirect thường phù hợp hơn.
- Nếu nhiều URL là bản sao hoặc gần tương đương, canonical có thể phù hợp.
- Nếu trang không nên xuất hiện trong tìm kiếm nhưng vẫn có chức năng riêng, có thể cân nhắc noindex.
- Nếu nội dung thực sự khác nhau, không nên ép chúng về cùng một canonical chỉ vì cùng chủ đề.

## 2. Hai cách khai báo canonical: HTML và HTTP Link header

Phương thức triển khai phụ thuộc vào loại tài nguyên và nơi có thể đặt metadata.

### Canonical qua HTML

Với tài liệu HTML, đặt phần tử link trong phần head:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Hướng dẫn vệ sinh máy</title>
  <link rel="canonical" href="https://www.example.com/huong-dan/ve-sinh-may/">
</head>
<body>
  ...
</body>
</html>
~~~

Phần tử canonical cần nằm trong head của HTML. Thuộc tính href nên là URL tuyệt đối và trỏ tới phiên bản chuẩn mà website muốn công cụ tìm kiếm xem xét.

### Canonical qua HTTP Link header

HTTP Link header gửi quan hệ canonical cùng phản hồi của tài nguyên. Ví dụ với PDF:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Link: <https://www.example.com/huong-dan/ve-sinh-may/>; rel="canonical"
~~~

Trong ví dụ này, response của PDF chỉ ra trang HTML là phiên bản đại diện. Crawler có thể đọc header khi tải PDF.

### Vì sao PDF thường cần HTTP Link header?

PDF không có cấu trúc HTML head để đặt phần tử link canonical thông thường. Khi muốn chỉ ra URL đại diện cho PDF, có thể cấu hình Link header trên response của chính tệp PDF.

Nếu PDF là bản tải xuống của một bài hướng dẫn HTML và hai tài nguyên có nội dung tương đương, website có thể chọn trang HTML làm canonical. Nếu PDF là tài liệu gốc có giá trị độc lập và website muốn PDF có thể xuất hiện trong tìm kiếm, không nên tự động canonical nó về một trang HTML chỉ vì có trang giới thiệu tài liệu.

### Bảng chọn phương thức

| Loại tài nguyên | Phương thức thường dùng | Vị trí khai báo |
|---|---|---|
| Trang HTML | HTML canonical | Phần head |
| PDF | HTTP Link header | Response của PDF |
| Ảnh độc lập | HTTP Link header nếu cần khai báo canonical | Response của ảnh |
| Tài liệu tải xuống khác | HTTP Link header nếu crawler hỗ trợ | Response của tệp |
| HTML được phục vụ qua header | Chỉ dùng khi hệ thống và crawler mục tiêu hỗ trợ rõ | HTTP response |

Với HTML, cách triển khai dễ kiểm tra và phổ biến là phần tử link trong head. Với PDF và tài nguyên không phải HTML, HTTP Link header là phương thức phù hợp vì có thể gửi cùng response mà không cần biến tệp thành HTML.

## 3. Chọn URL canonical nào?

Canonical cần trỏ tới URL đại diện đúng về nội dung, mục tiêu và trải nghiệm người dùng. Không nên chọn chỉ dựa vào URL ngắn nhất hoặc URL có nhiều backlink nhất.

### Tiêu chí chọn URL chuẩn

URL canonical nên:
- Đại diện cho nội dung chính mà website muốn giữ trong chỉ mục.
- Truy cập được và trả về phản hồi thành công ổn định.
- Không chuyển hướng sang URL khác.
- Không bị chặn crawl khi crawler cần đọc tín hiệu.
- Không có chỉ thị noindex ngoài ý muốn.
- Có nội dung tương đương với các URL thay thế.
- Dùng giao thức, host và cấu trúc đường dẫn chuẩn của website.
- Được dùng nhất quán trong internal links và sitemap.

### URL tuyệt đối và nhất quán

Nên dùng URL tuyệt đối trong canonical:

~~~html
<link rel="canonical" href="https://www.example.com/huong-dan/">
~~~

URL tuyệt đối làm rõ giao thức và host. Tránh trộn lẫn:
- http và https.
- www và non-www.
- Đường dẫn có dấu gạch cuối và không có dấu gạch cuối.
- Chữ hoa và chữ thường nếu máy chủ xử lý khác nhau.

Chọn một quy ước chuẩn ở cấp website và bảo đảm redirect, liên kết nội bộ, sitemap cùng canonical cùng hướng tới quy ước đó.

### Canonical tự tham chiếu

Trang chuẩn có thể khai báo canonical trỏ về chính URL chuẩn của nó. Ví dụ:

~~~html
<link rel="canonical" href="https://www.example.com/bai-viet/">
~~~

Canonical tự tham chiếu giúp thể hiện rõ URL đại diện, kể cả khi trang có thể được truy cập qua biến thể tracking hoặc tham số không làm thay đổi nội dung.

### Đích canonical phải thực sự tương đương

Không canonical mọi trang về trang chủ, danh mục hoặc bài viết tổng quan chỉ vì chúng có liên quan chủ đề. Ví dụ:
- Trang sản phẩm model X200 không nên canonical về danh mục máy lọc không khí nếu nội dung và mục tiêu khác nhau.
- Bài hướng dẫn thay màng lọc không nên canonical về bài giới thiệu sản phẩm chỉ vì cùng nói về màng lọc.
- Trang ngôn ngữ tiếng Việt không nên mặc định canonical về bản tiếng Anh nếu đây là hai phiên bản phục vụ người đọc khác nhau.

Canonical giữa các trang không tương đương có thể khiến công cụ tìm kiếm bỏ qua URL mà website muốn giữ.

## 4. Canonical cho trang HTML qua phần tử link

Đối với trang web, canonical HTML thường được tạo từ template hoặc CMS. Mỗi URL cần nhận đúng giá trị theo chiến lược chuẩn hóa.

### Cú pháp cơ bản

~~~html
<link rel="canonical" href="https://www.example.com/danh-muc/may-loc/">
~~~

Các điểm cần kiểm tra:
- Phần tử link nằm trong head.
- rel có giá trị canonical.
- href là URL đầy đủ và hợp lệ.
- Chỉ có một canonical chính cho tài liệu.
- URL đích có nội dung tương đương.
- URL đích truy cập được và không redirect.
- Không có plugin hoặc script khác ghi đè canonical.

### Đặt canonical trong CMS

CMS thường tạo canonical dựa trên permalink hoặc cấu hình SEO của từng nội dung. Cần kiểm tra:
- URL chuẩn được tạo từ permalink nào?
- Có hỗ trợ chỉnh canonical riêng cho bài viết không?
- Template danh mục và sản phẩm xử lý tham số thế nào?
- Trang preview hoặc bản nháp có bị phát canonical production không?
- Plugin SEO và mã tùy chỉnh có cùng tạo thẻ canonical không?

Không chỉ nhìn giá trị trong giao diện quản trị. Hãy xem HTML được trả về công khai vì plugin, theme, reverse proxy hoặc JavaScript có thể làm thay đổi kết quả.

### Tránh nhiều canonical trong cùng HTML

Ví dụ không nên có:

~~~html
<link rel="canonical" href="https://www.example.com/bai-viet/">
<link rel="canonical" href="https://www.example.com/bai-viet/?sort=recent">
~~~

Hai giá trị khác nhau tạo tín hiệu mâu thuẫn. Cần xác định URL chuẩn và loại bỏ thẻ thừa ở nguồn tạo HTML.

### Canonical không nên được thêm bằng JavaScript nếu có thể tránh

Nên xuất canonical trong HTML ban đầu từ máy chủ hoặc CMS. Nếu JavaScript thay đổi canonical sau khi tải trang, crawler có thể nhìn thấy tín hiệu khác nhau giữa HTML ban đầu và DOM sau render. Hãy giữ một giá trị ổn định và kiểm tra cả hai phiên bản khi nghi ngờ.

## 5. Canonical cho PDF qua HTTP Link header

PDF thường là tài liệu tải xuống độc lập. Vì không có HTML head để khai báo canonical, HTTP Link header là cách phù hợp để chỉ ra URL đại diện.

### Ví dụ PDF canonical về trang HTML

Giả sử có:
- Trang HTML: nội dung hướng dẫn vệ sinh thiết bị.
- PDF: bản tải xuống có cùng nội dung hướng dẫn.

Nếu website muốn trang HTML là kết quả tìm kiếm chính, response PDF có thể gửi:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Link: <https://www.example.com/huong-dan/ve-sinh-thiet-bi/>; rel="canonical"
~~~

Đây là chỉ thị trên response của PDF. Thẻ link canonical trong trang HTML không tự động áp dụng cho tệp PDF được liên kết từ trang đó.

### Ví dụ PDF canonical về một PDF khác

Nếu một tài liệu được thay bằng phiên bản PDF mới có nội dung tương đương, có thể chỉ ra bản đại diện mới:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Link: <https://www.example.com/tai-lieu/huong-dan-v2.pdf>; rel="canonical"
~~~

Chỉ dùng khi hai tài liệu tương đương về nội dung và phiên bản mới là bản đại diện mong muốn. Nếu tài liệu khác phiên bản, có khác biệt pháp lý hoặc có giá trị lưu trữ riêng, cần cân nhắc giữ URL độc lập và mô tả phiên bản thay vì hợp nhất canonical.

### Ví dụ PDF tự canonical

Nếu PDF là tài liệu độc lập mà website muốn giữ trong chỉ mục, có thể khai báo chính URL PDF là canonical:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Link: <https://www.example.com/tai-lieu/bao-cao-thuong-nien.pdf>; rel="canonical"
~~~

Canonical tự tham chiếu không làm PDF chắc chắn được lập chỉ mục; nó chỉ thể hiện URL đại diện. Nội dung, khả năng truy cập và các tín hiệu khác vẫn có ý nghĩa.

### Header phải nằm trên response của đúng tài nguyên

Nếu PDF được lưu trên object storage hoặc CDN, cần bảo đảm header được gắn vào response cuối cùng mà crawler nhận. Thêm canonical vào trang HTML có nút tải PDF không thay thế cho header trên PDF.

Kiểm tra:
- URL PDF cuối cùng sau redirect.
- Content-Type.
- HTTP status.
- Link header.
- Cache ở CDN.
- Quyền truy cập và khả năng tải tệp.
- Có nhiều bản sao PDF tại URL khác không.

## 6. Cú pháp HTTP Link header và các lưu ý

HTTP Link header có thể chứa một hoặc nhiều quan hệ liên kết. Với canonical, dạng cơ bản là:

~~~http
Link: <https://www.example.com/duong-dan-chuan/>; rel="canonical"
~~~

### Các thành phần

- URL nằm trong dấu ngoặc nhọn.
- rel xác định quan hệ canonical.
- Giá trị canonical nằm trong dấu ngoặc kép theo cú pháp ví dụ.
- Header được gửi cùng HTTP response của tài nguyên cần khai báo.

Không đưa toàn bộ HTML element vào header. Ví dụ sau là cú pháp sai cho HTTP header:

~~~http
Link: <link rel="canonical" href="https://www.example.com/duong-dan/">
~~~

Đúng là:

~~~http
Link: <https://www.example.com/duong-dan/>; rel="canonical"
~~~

### Header có thể được tạo ở nhiều tầng

Một response có thể đi qua:
- Ứng dụng.
- Web server.
- Reverse proxy.
- CDN.
- Object storage.

Nếu nhiều tầng cùng thêm Link header, response cuối có thể có nhiều canonical khác nhau. Cần truy nguyên nguồn tạo header và bảo đảm chỉ còn tín hiệu nhất quán.

### Không nhầm Link header canonical với các Link header khác

HTTP Link header còn có thể mô tả quan hệ khác như preload hoặc alternate. Chúng không đồng nghĩa canonical. Khi kiểm tra, đọc đầy đủ giá trị header và rel tương ứng, không kết luận chỉ vì response có trường Link.

### Kiểm tra response cuối cùng

Một request có thể nhận redirect trước khi tới PDF. Cần kiểm tra URL đích cuối và header ở response thực sự chứa tài liệu. Nếu hệ thống trả header khác nhau theo GET và HEAD, hãy xác minh bằng GET vì crawler thường tải tài nguyên theo request thực tế của nó.

## 7. Quyết định canonical giữa HTML và PDF

Một nội dung có thể có cả trang HTML và bản PDF. Chọn canonical cần dựa trên mục đích sử dụng và giá trị của từng phiên bản.

### Trường hợp 1: PDF chỉ là bản tải xuống của bài HTML

Ví dụ:
- Trang HTML có hướng dẫn đầy đủ, mục lục và liên kết liên quan.
- PDF chứa bản sao gần như nguyên vẹn để người dùng lưu hoặc in.

Nếu website muốn HTML là trang chính trong tìm kiếm, có thể đặt HTTP Link header canonical trên PDF trỏ về URL HTML.

~~~http
Content-Type: application/pdf
Link: <https://www.example.com/huong-dan/lap-dat/>; rel="canonical"
~~~

Trang HTML nên có canonical tự tham chiếu. Internal links và sitemap nên ưu tiên URL HTML.

### Trường hợp 2: PDF là tài liệu gốc có giá trị độc lập

Ví dụ:
- Báo cáo kỹ thuật chỉ được phát hành dưới dạng PDF.
- Biểu mẫu chính thức cần tải xuống.
- Tài liệu nghiên cứu có bố cục và nội dung không được tái tạo đầy đủ trên HTML.

Trong trường hợp này, không nên tự động canonical PDF về trang giới thiệu ngắn. Có thể giữ PDF là URL độc lập, cân nhắc canonical tự tham chiếu và tạo trang HTML giới thiệu có nội dung riêng cùng liên kết tải xuống.

### Trường hợp 3: HTML là bản tóm tắt, PDF chứa nội dung đầy đủ

Không mặc định hai phiên bản là trùng lặp. Hãy đánh giá:
- Người dùng tìm kiếm nội dung nào?
- Trang HTML có trả lời đầy đủ nhu cầu không?
- PDF có bảng, phụ lục hoặc dữ liệu độc lập không?
- Có nên để cả hai URL được tìm thấy không?
- Có thể tạo HTML đầy đủ hơn để phục vụ khả năng truy cập không?

Nếu nội dung khác biệt đáng kể, canonical không phải cách thay thế cho chiến lược nội dung.

### Trường hợp 4: Nhiều PDF là các bản cập nhật

Nếu các bản PDF khác nhau về năm, phiên bản, số liệu hoặc điều khoản, chúng có thể là những tài liệu khác nhau. Không canonical bản cũ sang bản mới nếu người dùng cần truy cập lịch sử hoặc hai bản không tương đương.

Có thể:
- Giữ từng bản và ghi rõ phiên bản.
- Dùng redirect nếu bản cũ đã được thay thế hoàn toàn và không cần giữ URL cũ.
- Dùng canonical khi các tệp thực sự tương đương và muốn hợp nhất URL.
- Cung cấp trang lịch sử phiên bản nếu cần tra cứu.

### Ma trận lựa chọn HTML/PDF

| Quan hệ nội dung | URL đại diện thường cân nhắc | Cách triển khai |
|---|---|---|
| PDF là bản sao của bài HTML | HTML | X-Robots không cần thiết; Link canonical trên PDF |
| PDF là tài liệu gốc độc lập | PDF | Giữ PDF riêng; cân nhắc canonical tự tham chiếu |
| HTML tóm tắt, PDF có phụ lục riêng | Có thể giữ cả hai | Đánh giá nội dung và intent |
| PDF cũ được thay hoàn toàn bằng bản mới tương đương | PDF mới | Canonical header hoặc redirect tùy mục tiêu |
| Hai PDF khác phiên bản có giá trị riêng | Mỗi PDF riêng | Không hợp nhất nếu không tương đương |

## 8. Canonical cho URL có tham số và các biến thể

Tham số URL có thể tạo ra nhiều địa chỉ cho cùng nội dung. Tuy nhiên, không phải tham số nào cũng có thể bỏ qua.

### Tham số tracking

Ví dụ:
~~~text
https://www.example.com/dich-vu/
https://www.example.com/dich-vu/?utm_source=email
https://www.example.com/dich-vu/?campaign=spring
~~~

Nếu tham số chỉ phục vụ đo lường và không thay đổi nội dung, trang có thể canonical về URL sạch.

### Tham số sắp xếp

Ví dụ:
~~~text
/san-pham/?sort=price-asc
/san-pham/?sort=price-desc
~~~

Nếu hai URL chỉ thay đổi thứ tự hiển thị cùng tập sản phẩm, có thể cân nhắc canonical về trang danh mục cơ sở. Nhưng cần xác minh hệ thống có tạo nội dung hoặc mục tiêu tìm kiếm riêng không.

### Tham số lọc

Bộ lọc có thể tạo landing page có giá trị tìm kiếm riêng, ví dụ danh mục sản phẩm theo thương hiệu hoặc loại thiết bị. Không nên canonical mọi URL lọc về danh mục gốc nếu trang lọc có nội dung khác biệt và cần được lập chỉ mục.

Hãy phân loại:
- Bộ lọc có nhu cầu tìm kiếm và tập sản phẩm ổn định.
- Bộ lọc chỉ hỗ trợ trải nghiệm người dùng.
- Tổ hợp lọc trùng lặp.
- URL lọc không có kết quả.
- Tham số tracking hoặc session.

### Phân trang

Không mặc định canonical mọi trang phân trang về trang đầu. Trang 2, 3 có thể chứa các sản phẩm hoặc nội dung khác. Hãy dùng URL phân trang có thể truy cập, liên kết rõ ràng và chính sách canonical phù hợp với cấu trúc thực tế.

### URL có chữ hoa, dấu gạch cuối hoặc host khác

Chuẩn hóa bằng redirect khi cần chuyển người dùng về một phiên bản thống nhất; dùng canonical như tín hiệu hỗ trợ nếu các biến thể có thể truy cập. Cần tránh để canonical trỏ tới URL redirect hoặc URL lỗi.

## 9. Canonical, redirect, noindex và robots.txt

Các cơ chế này có quan hệ nhưng không thay thế lẫn nhau.

### Canonical là tín hiệu hợp nhất URL đại diện

Canonical phù hợp khi nhiều URL tương đương vẫn có thể truy cập và website muốn chỉ ra phiên bản chính. Công cụ tìm kiếm có thể chọn URL khác nếu các tín hiệu không thống nhất hoặc nội dung không đủ tương đương.

### Redirect là chuyển người dùng và crawler sang URL khác

Nếu URL cũ đã được thay thế và không còn cần truy cập độc lập, redirect vĩnh viễn phù hợp hơn. Redirect là một tín hiệu mạnh về URL đích, đồng thời người dùng được đưa tới địa chỉ mới.

Không cần giữ URL cũ trả 200 chỉ để đặt canonical nếu mục tiêu thực tế là chuyển toàn bộ truy cập sang URL mới.

### Noindex loại URL khỏi chỉ mục

Noindex dùng khi URL vẫn có chức năng hoặc nội dung nhưng không cần xuất hiện trong tìm kiếm. Crawler phải truy cập được để đọc meta robots hoặc X-Robots-Tag.

Không dùng noindex như cách hợp nhất canonical. Nếu mục tiêu là chọn URL đại diện trong một nhóm bản sao, canonical thường là tín hiệu phù hợp hơn.

### Robots.txt kiểm soát quyền crawl

Robots.txt hạn chế crawler truy cập URL. Nếu URL bị chặn, crawler có thể không đọc được canonical, noindex hoặc nội dung. Không chặn URL bằng robots.txt rồi kỳ vọng crawler xử lý canonical bên trong tài nguyên.

### Bảng so sánh

| Cơ chế | Mục tiêu chính | Người dùng có được chuyển URL không? | Crawler có cần tải trang để đọc chỉ thị? |
|---|---|---|---|
| Canonical | Gợi ý URL đại diện | Không | Có |
| Redirect | Chuyển sang URL khác | Có | Cần xử lý phản hồi redirect |
| Noindex | Không đưa URL vào chỉ mục | Không | Có |
| Robots.txt | Hạn chế crawl | Không | Không tải nội dung bị chặn |

## 10. Phối hợp canonical với internal links, sitemap và hreflang

Canonical hiệu quả hơn khi các tín hiệu khác của website cùng hướng tới URL chuẩn.

### Internal links

Các liên kết nội bộ nên trỏ trực tiếp tới URL canonical, tránh đi qua URL tham số hoặc redirect không cần thiết. Điều này giúp người dùng tới đúng trang và giảm sự phân tán đường dẫn.

Kiểm tra:
- Menu.
- Breadcrumb.
- Liên kết trong bài viết.
- Thẻ sản phẩm.
- Khối nội dung liên quan.
- Phân trang và bộ lọc.

### Sitemap XML

Sitemap nên chứa URL mà website muốn công cụ tìm kiếm xem xét lập chỉ mục, thường là URL canonical. Tránh đưa biến thể redirect, URL noindex hoặc bản sao không cần thiết vào sitemap.

Sitemap không thay thế canonical và cũng không bảo đảm công cụ sẽ chọn URL được liệt kê.

### Hreflang

Các trang theo ngôn ngữ hoặc khu vực thường là phiên bản phục vụ nhóm người đọc khác nhau, không nên canonical tất cả về một ngôn ngữ. Mỗi phiên bản thường có canonical phù hợp với chính nó và được liên kết với các phiên bản tương đương qua hreflang khi triển khai đúng.

Ví dụ:
- Bản tiếng Việt có canonical tới URL tiếng Việt.
- Bản tiếng Anh có canonical tới URL tiếng Anh.
- Hreflang kết nối hai phiên bản phù hợp.

Không dùng canonical để thay thế hreflang.

### Tín hiệu nhất quán

| Thành phần | Hướng nên thống nhất |
|---|---|
| HTML canonical | URL đại diện |
| HTTP Link header | URL đại diện của tài nguyên không HTML |
| Internal links | URL đại diện |
| Sitemap | URL đại diện |
| Redirect | URL đích cuối |
| Hreflang | Phiên bản ngôn ngữ/khu vực tương đương |
| HTTP status | URL đại diện truy cập thành công |

## 11. Triển khai canonical trong CMS, web server và CDN

Canonical có thể được tạo ở nhiều tầng. Cần chọn nơi quản lý rõ ràng để tránh phát sinh giá trị khác nhau.

### CMS và plugin SEO

Với trang HTML, CMS thường lấy permalink làm canonical mặc định. Plugin SEO có thể cho phép biên tập viên thay đổi canonical theo từng URL.

Quy trình kiểm tra:
1. Mở nội dung trong CMS.
2. Xác nhận permalink và canonical tùy chỉnh.
3. Kiểm tra trạng thái xuất bản.
4. Xem HTML công khai.
5. Kiểm tra canonical có trỏ tới URL trả 200 không.
6. Kiểm tra template hoặc plugin khác có tạo thêm canonical không.

Không để biên tập viên tùy ý đặt canonical sang một trang không tương đương. Có thể giới hạn quyền hoặc hướng dẫn rõ trường hợp được phép override.

### Ứng dụng và template

Với website tùy chỉnh, canonical có thể được tạo từ route chuẩn hóa. Tránh ghép URL từ host do request gửi lên nếu hệ thống không kiểm soát host, vì có thể tạo canonical sai hoặc không an toàn.

Nên dùng cấu hình host chuẩn của website và quy tắc chuẩn hóa URL được xác định rõ.

### Web server và reverse proxy

Với PDF hoặc tệp khác, server có thể thêm Link header theo đường dẫn hoặc loại nội dung. Quy tắc cần giới hạn chính xác để không áp dụng canonical của một PDF cho mọi tệp trong cùng host.

Ví dụ logic triển khai:
- Các PDF trong thư mục tài liệu có metadata canonical riêng.
- PDF là bản tải xuống của trang HTML thì header trỏ tới URL HTML tương ứng.
- Tệp độc lập không nhận header trỏ nhầm về trang chung.
- Header được giữ trên response cuối cùng sau khi qua proxy.

Cấu hình cụ thể phụ thuộc Apache, Nginx, ứng dụng, object storage hoặc CDN. Không sao chép một đoạn cấu hình server vào môi trường khác mà chưa kiểm tra cú pháp và phạm vi.

### CDN và cache

Nếu CDN lưu response có Link header, thay đổi cấu hình có thể chưa xuất hiện ngay do cache. Sau khi triển khai:
- Kiểm tra response từ URL công khai.
- Xác minh header ở response cuối.
- Kiểm tra cache key và biến thể URL.
- Purge cache theo quy trình khi cần.
- Kiểm tra lại sau khi cache được làm mới.

### Tránh cấu hình canonical ở nhiều nơi

Một response PDF có thể nhận Link header từ ứng dụng và CDN. Một trang HTML có thể nhận canonical từ CMS và plugin. Nếu các giá trị khác nhau, cần chọn một nguồn có thẩm quyền và loại bỏ phần dư thừa.

## 12. Kiểm tra canonical trong HTML và HTTP response

Không kết luận canonical đúng chỉ từ giao diện quản trị hoặc file cấu hình. Cần xem những gì crawler nhận được.

### Kiểm tra HTML

Mở View Source hoặc tải HTML ban đầu, tìm:

~~~html
<link rel="canonical" href="https://www.example.com/duong-dan-chuan/">
~~~

Xác minh:
- Thẻ nằm trong head.
- href đúng URL tuyệt đối.
- Không có canonical trùng.
- URL đích trả 200 và có thể crawl.
- Canonical không trỏ tới URL noindex hoặc redirect.
- HTML và DOM sau render không tạo giá trị khác nhau.

### Kiểm tra PDF bằng curl

Có thể dùng:

~~~bash
curl -sS -D - -o /dev/null https://www.example.com/tai-lieu/huong-dan.pdf
~~~

Lệnh hiển thị response header và bỏ phần body. Tìm:
- HTTP status.
- Content-Type.
- Link.
- Location nếu có redirect.
- Header cache liên quan.

Nếu server xử lý HEAD khác GET, hãy kiểm tra bằng GET như ví dụ trên. Không chỉ xem response của trang HTML chứa liên kết tải xuống.

### Kiểm tra URL đích

Sau khi đọc canonical:
1. Mở URL trong href hoặc Link header.
2. Xác minh URL không redirect.
3. Kiểm tra mã phản hồi.
4. Kiểm tra robots và noindex.
5. So sánh nội dung với URL nguồn.
6. Kiểm tra canonical của chính URL đích.
7. Xác nhận sitemap và internal links dùng URL mong muốn.

### Kiểm tra bằng crawler SEO

Crawler có thể thu thập:
- Canonical khai báo trong HTML.
- Canonical qua HTTP header nếu công cụ hỗ trợ.
- Canonical đích.
- HTTP status và redirect.
- URL có trong sitemap.
- Liên kết nội bộ trỏ tới URL nào.

Cần xác nhận cấu hình crawler có đọc HTTP Link header và crawl được loại tài nguyên đang kiểm tra. Không phải công cụ audit nào cũng hiển thị cùng một trường.

## 13. Đọc canonical trong Google Search Console

URL Inspection có thể hiển thị URL canonical do website khai báo và URL canonical mà Google chọn, khi có dữ liệu.

### User-declared canonical

Đây là URL website khai báo trong HTML hoặc HTTP header. Nếu trường này trống, kiểm tra:
- Trang HTML có thẻ canonical không?
- PDF có Link header không?
- Header có được gửi trên response cuối không?
- Công cụ đã crawl tài nguyên chưa?

Với PDF, không tìm một thẻ HTML trong tệp. Hãy kiểm tra HTTP response của PDF.

### Google-selected canonical

Đây là URL Google chọn làm đại diện trong chỉ mục. Nếu khác với URL website khai báo, cần so sánh các tín hiệu:
- Nội dung có tương đương không?
- URL chuẩn có trả 200 không?
- Redirect có nhất quán không?
- Internal links và sitemap có trỏ cùng URL không?
- Có nhiều phiên bản host hoặc tham số không?
- Trang có hreflang hoặc khác biệt ngôn ngữ không?

Google có thể chọn URL khác nếu tín hiệu của website không nhất quán hoặc các trang không được xem là tương đương.

### Không sửa canonical chỉ để khớp một trường báo cáo

Trước hết xác định URL nào thực sự nên đại diện cho nội dung. Nếu Google chọn một URL khác nhưng đó là phiên bản phù hợp, có thể cập nhật internal links và sitemap để phản ánh URL đó. Nếu Google chọn sai, củng cố các tín hiệu chuẩn hóa và kiểm tra lại nội dung.

Sau khi sửa, cần chờ crawler truy cập và xử lý lại. Live test thành công không bảo đảm canonical được chọn ngay lập tức.

## 14. Các lỗi canonical thường gặp và cách xử lý

### Canonical trỏ tới URL 404 hoặc 5xx

Nguyên nhân có thể là URL đã bị xóa, đổi cấu trúc hoặc dữ liệu permalink sai.

Cách xử lý:
- Sửa canonical tới URL thay thế hợp lệ.
- Nếu trang đã chuyển hẳn, dùng redirect phù hợp.
- Cập nhật sitemap và internal links.
- Kiểm tra URL đích trả thành công.

### Canonical trỏ tới URL chuyển hướng

Canonical nên trỏ trực tiếp tới URL cuối cùng, tránh qua redirect chain. Hãy cập nhật canonical và internal links về đích cuối.

### Canonical tự tham chiếu sai do tham số

Template có thể lấy URL request hiện tại và giữ nguyên tham số tracking hoặc sort. Hãy chuẩn hóa URL theo quy tắc nội dung, không chỉ lấy nguyên địa chỉ từ request.

### Nhiều canonical trong HTML

Kiểm tra CMS, theme, plugin và script. Chọn một nguồn quản lý chính, loại bỏ thẻ thừa và kiểm tra HTML công khai sau triển khai.

### Header và HTML khai báo canonical khác nhau

Nếu HTML canonical và HTTP Link header cùng xuất hiện nhưng chỉ tới các URL khác nhau, tín hiệu sẽ mâu thuẫn. Với HTML, ưu tiên một khai báo rõ ràng trong head; với PDF, quản lý header trên response PDF. Nếu hệ thống phát cả hai, bảo đảm chúng thống nhất hoặc loại bỏ nguồn không cần thiết.

### PDF canonical về sai trang HTML

PDF có thể được cấu hình theo thư mục nên mọi tệp cùng trỏ tới một trang chung. Cần dùng mapping theo tài liệu hoặc metadata để từng PDF trỏ tới đúng trang tương đương.

### Canonical giữa các ngôn ngữ khác nhau

Không canonical bản tiếng Việt về bản tiếng Anh chỉ vì nội dung gần giống. Nếu hai phiên bản phục vụ người đọc khác ngôn ngữ, giữ URL chuẩn riêng và dùng hreflang phù hợp.

### Canonical và noindex cùng tồn tại không đúng mục tiêu

Nếu một URL noindex nhưng canonical trỏ tới URL khác, cần xác định mục tiêu thực:
- Muốn hợp nhất bản sao: cân nhắc canonical và không chặn crawler đọc.
- Muốn loại URL riêng khỏi chỉ mục: noindex có thể phù hợp.
- Muốn chuyển hẳn người dùng: redirect có thể phù hợp.

Không kết hợp các chỉ thị chỉ để “thêm tín hiệu SEO”.

## 15. Ví dụ thực hành: trang HTML và PDF cùng nội dung

Giả sử website có bài hướng dẫn lắp đặt máy lọc không khí và một PDF để khách hàng tải về, in ra hoặc lưu trên thiết bị.

URL:
- HTML: /huong-dan/lap-dat-may-loc/
- PDF: /tai-lieu/lap-dat-may-loc.pdf

Nội dung PDF là bản trình bày tương đương với bài HTML và website muốn bài HTML là kết quả tìm kiếm chính.

### Cấu hình đề xuất

Trang HTML khai báo canonical tự tham chiếu:

~~~html
<head>
  <title>Hướng dẫn lắp đặt máy lọc không khí</title>
  <link rel="canonical" href="https://www.example.com/huong-dan/lap-dat-may-loc/">
</head>
~~~

Response của PDF gửi canonical tới trang HTML:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Link: <https://www.example.com/huong-dan/lap-dat-may-loc/>; rel="canonical"
~~~

Trang HTML có liên kết tải PDF rõ ràng:

~~~html
<a href="/tai-lieu/lap-dat-may-loc.pdf">
  Tải hướng dẫn lắp đặt dạng PDF
</a>
~~~

Liên kết tải giúp người dùng truy cập tài liệu. Nó không thay thế Link header canonical trên PDF.

### Kiểm tra sau triển khai

- HTML trả 200 và canonical tự tham chiếu.
- PDF trả 200 và Content-Type là application/pdf.
- Response PDF có Link header trỏ đúng HTML.
- URL HTML không redirect và không có noindex ngoài ý muốn.
- Sitemap chứa HTML canonical nếu đủ điều kiện.
- Internal links ưu tiên HTML.
- PDF vẫn tải được cho người dùng.
- Search Console được kiểm tra sau khi Google crawl lại.

### Nếu PDF có nội dung riêng

Nếu PDF chứa phụ lục kỹ thuật hoặc bảng thông số không có trong HTML, không nên giả định hai phiên bản hoàn toàn tương đương. Có thể bổ sung nội dung đó vào HTML hoặc giữ PDF là tài nguyên độc lập tùy mục tiêu. Quyết định cần dựa trên nội dung thực, không chỉ tên tệp.

## 16. Quy trình chọn và triển khai canonical

**Bước 1: Thu thập URL liên quan**

Liệt kê URL HTML, PDF và các biến thể có thể chứa cùng nội dung. Ghi trạng thái, loại tài nguyên và nguồn tạo URL.

**Bước 2: So sánh nội dung**

Xác định chúng là bản sao, phiên bản tương đương, bản tóm tắt hay tài liệu độc lập. Không chỉ so sánh title hoặc slug.

**Bước 3: Chọn URL đại diện**

Chọn URL có nội dung, trải nghiệm và mục tiêu tìm kiếm phù hợp nhất. Kiểm tra URL có truy cập ổn định và có thể lập chỉ mục không.

**Bước 4: Chọn phương thức**

- HTML: phần tử link canonical trong head.
- PDF: HTTP Link header trên response PDF.
- URL đã được thay thế: cân nhắc redirect.
- Trang cần loại khỏi chỉ mục: cân nhắc noindex.
- URL trùng lặp: canonical khi các nội dung thực sự tương đương.

**Bước 5: Đồng bộ tín hiệu**

Cập nhật internal links, sitemap, redirect, canonical và hreflang nếu có. Loại bỏ khai báo mâu thuẫn.

**Bước 6: Triển khai tại đúng tầng**

HTML được quản lý trong CMS/template; PDF thường được quản lý ở ứng dụng, web server, storage hoặc CDN. Ghi lại nguồn tạo canonical để dễ bảo trì.

**Bước 7: Kiểm tra response công khai**

Đọc HTML ban đầu hoặc HTTP header của PDF. Kiểm tra status, URL đích, redirect và cache.

**Bước 8: Kiểm tra bằng công cụ tìm kiếm**

Dùng URL Inspection để xem user-declared canonical và Google-selected canonical khi có. Đối chiếu với crawler audit và log nếu cần.

**Bước 9: Theo dõi và sửa**

Nếu công cụ chọn URL khác, kiểm tra tính tương đương và tín hiệu toàn site trước khi thay đổi. Ghi nhận thời điểm crawl lại và kết quả.

~~~mermaid
flowchart TD
    A["Tập hợp các URL có nội dung tương tự"] --> B["So sánh nội dung và mục tiêu"]
    B --> C{"Các tài nguyên có tương đương?"}
    C -- "Không" --> D["Giữ URL độc lập hoặc điều chỉnh nội dung"]
    C -- "Có" --> E["Chọn URL đại diện"]
    E --> F{"Loại tài nguyên nguồn"}
    F -- "HTML" --> G["Khai báo canonical trong head"]
    F -- "PDF" --> H["Gửi HTTP Link header trên PDF"]
    G --> I["Đồng bộ redirect, internal links và sitemap"]
    H --> I
    I --> J["Kiểm tra response và URL đích"]
    J --> K["Đối chiếu canonical trong Search Console"]
    K --> L["Theo dõi sau lần crawl tiếp theo"]
~~~

## 17. Checklist kiểm tra canonical HTML và PDF

- [ ] Đã xác định các URL có nội dung trùng hoặc gần tương đương.
- [ ] Đã kiểm tra nội dung thực tế, không chỉ dựa vào slug hoặc title.
- [ ] Đã chọn URL đại diện phù hợp với người dùng và mục tiêu tìm kiếm.
- [ ] URL canonical trả về phản hồi thành công và không redirect.
- [ ] URL canonical không bị noindex hoặc chặn crawl ngoài dự kiến.
- [ ] Trang HTML có một canonical hợp lệ trong head.
- [ ] href của canonical là URL tuyệt đối và chính xác.
- [ ] Không có nhiều thẻ canonical mâu thuẫn trong HTML.
- [ ] PDF cần canonical có Link header trên response của chính PDF.
- [ ] Cú pháp header dùng URL trong dấu ngoặc nhọn và rel="canonical".
- [ ] Header được giữ trên response cuối sau CDN hoặc proxy.
- [ ] PDF và trang HTML chỉ canonical với nhau khi nội dung thực sự tương đương.
- [ ] Các phiên bản PDF khác nhau không bị hợp nhất nhầm.
- [ ] Internal links trỏ tới URL canonical.
- [ ] Sitemap chứa URL đại diện phù hợp.
- [ ] Redirect đưa URL cũ tới đích cuối khi cần.
- [ ] Hreflang và canonical được dùng đúng vai trò cho từng ngôn ngữ.
- [ ] Không dùng robots.txt để ngăn crawler đọc canonical.
- [ ] Đã kiểm tra HTML, HTTP status, Content-Type và Link header thực tế.
- [ ] Đã đối chiếu canonical khai báo với canonical được công cụ tìm kiếm chọn.
- [ ] Đã lưu thời điểm triển khai và kế hoạch kiểm tra sau crawl.

## Kết luận

Với trang HTML, canonical thường được khai báo bằng phần tử link trong head. Với PDF và các tài nguyên không phải HTML, HTTP Link header cho phép gửi quan hệ canonical cùng response của chính tài nguyên. Khi một PDF là bản sao tương đương của bài HTML và website muốn trang HTML đại diện trong tìm kiếm, có thể đặt Link header trên PDF trỏ về URL HTML. Nếu PDF là tài liệu độc lập hoặc có nội dung khác biệt đáng kể, không nên hợp nhất chỉ vì nó có liên quan tới một trang web.

Hãy chọn canonical sau khi so sánh nội dung và mục tiêu của từng URL. URL đích cần truy cập ổn định, có thể crawl và không bị noindex ngoài ý muốn. Đồng bộ canonical với redirect, internal links, sitemap và hreflang; kiểm tra HTML ban đầu cùng HTTP response cuối cùng sau khi đi qua CDN hoặc proxy. Canonical là tín hiệu để công cụ tìm kiếm cân nhắc, vì vậy cần theo dõi URL được chọn trong công cụ tìm kiếm và điều chỉnh khi các tín hiệu không nhất quán.
