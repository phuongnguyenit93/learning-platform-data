# Thiết kế website đa ngôn ngữ với bản đồ URL và hreflang

Khi website phục vụ người đọc ở nhiều ngôn ngữ hoặc thị trường, việc dịch nội dung mới chỉ là một phần của công việc. Mỗi phiên bản cần có URL ổn định, nội dung phù hợp với người đọc địa phương, tín hiệu ngôn ngữ và khu vực nhất quán, cùng hệ thống điều hướng giúp người dùng và công cụ tìm kiếm tìm đúng phiên bản. Nếu cấu trúc URL và quan hệ giữa các phiên bản không rõ ràng, website có thể tạo nhiều trang trùng lặp, phân phối sai ngôn ngữ hoặc khiến công cụ tìm kiếm chọn URL không phù hợp cho kết quả.

Một dự án đa ngôn ngữ nên bắt đầu bằng bản đồ URL (URL mapping). Bản đồ này xác định trang gốc, các phiên bản ngôn ngữ/khu vực tương ứng, trạng thái nội dung, URL chuẩn và nhóm hreflang. Từ dữ liệu đó, nhóm nội dung, SEO và kỹ thuật có thể cùng triển khai, kiểm thử và duy trì website mà không phải suy đoán quan hệ giữa các trang.

Bài này hướng dẫn quy trình từ lập cấu trúc đến kiểm tra sau khi xuất bản. Ví dụ dùng tên miền và dữ liệu giả; hãy thay bằng thông tin thật của website, không sao chép nguyên trạng các giá trị minh họa.

## 1. Phân biệt website đa ngôn ngữ và website đa thị trường

Hai khái niệm thường đi cùng nhau nhưng không giống nhau:

- **Đa ngôn ngữ:** cùng một nội dung hoặc chủ đề được cung cấp bằng nhiều ngôn ngữ, ví dụ tiếng Việt và tiếng Anh.
- **Đa thị trường:** website phục vụ các khu vực có khác biệt về nhu cầu, giá, tiền tệ, pháp lý, vận chuyển, sản phẩm hoặc cách diễn đạt, ví dụ Hoa Kỳ và Vương quốc Anh.

Một ngôn ngữ có thể phục vụ nhiều thị trường. Tiếng Anh tại Hoa Kỳ (en-US) và tiếng Anh tại Vương quốc Anh (en-GB) có thể dùng chung ngôn ngữ nhưng khác chính tả, đơn vị đo, giá, điều kiện giao hàng hoặc thông tin pháp lý. Ngược lại, một thị trường có thể cần nhiều ngôn ngữ, chẳng hạn một website tại Canada có phiên bản tiếng Anh và tiếng Pháp.

Trước khi tạo URL, hãy trả lời:

1. Website phục vụ những ngôn ngữ nào?
2. Có cần tách riêng biến thể theo quốc gia/khu vực hay chỉ cần một phiên bản cho mỗi ngôn ngữ?
3. Nội dung nào giống nhau giữa các thị trường và nội dung nào cần bản địa hóa?
4. Giá, tiền tệ, tồn kho, dịch vụ, chính sách và thông tin liên hệ có thay đổi theo khu vực không?
5. Người dùng có được tự chọn ngôn ngữ/khu vực và giữ lựa chọn đó ở những lần truy cập sau không?

Không nên tạo một URL riêng cho mỗi quốc gia chỉ vì có thể làm được. Chỉ tách phiên bản khi có nhu cầu thực tế và khả năng duy trì nội dung, dữ liệu, trải nghiệm tương ứng.

## 2. Chọn cấu trúc URL cho từng phiên bản

Mỗi phiên bản nên có URL riêng, dễ nhận diện và ổn định. Có ba mô hình phổ biến:

| Mô hình | Ví dụ | Điểm mạnh | Điều cần cân nhắc |
| --- | --- | --- | --- |
| Tên miền quốc gia (ccTLD) | example.vn, example.co.uk | Tín hiệu thị trường rõ; có thể phù hợp với hoạt động và thương hiệu địa phương | Cần quản lý nhiều tên miền, hạ tầng, xác minh và uy tín tên miền riêng |
| Subdomain | vi.example.com, en.example.com | Có thể phân tách hệ thống hoặc nhóm vận hành | Cần cấu hình, theo dõi và liên kết nhất quán giữa các subdomain |
| Thư mục con | example.com/vi/, example.com/en/ | Dễ quản lý tập trung trên cùng tên miền và thuận tiện khi mở rộng | Cần quy ước thư mục và định tuyến rõ ràng để tránh trùng URL |

Thư mục con thường là lựa chọn dễ vận hành cho website dùng chung một hệ thống. Tuy nhiên, không có cấu trúc nào luôn tốt nhất cho mọi doanh nghiệp. Nếu từng thị trường có thương hiệu, pháp nhân, tên miền hoặc hệ thống thương mại riêng, ccTLD có thể phù hợp hơn. Quyết định nên dựa trên mô hình kinh doanh, nguồn lực vận hành, khả năng mở rộng và kế hoạch di chuyển về sau.

### Quy tắc thiết kế URL

- Dùng một mẫu nhất quán cho mọi phiên bản, ví dụ /vi/, /en/, /en-gb/.
- Chọn chữ thường, quy tắc dấu phân cách và dấu gạch cuối URL thống nhất.
- Dùng slug mô tả nội dung bằng ngôn ngữ phù hợp; không bắt buộc mọi ngôn ngữ phải có slug dịch từng chữ nếu slug ổn định hiện tại vẫn rõ nghĩa.
- Tránh dùng tham số truy vấn như ?lang=vi làm cách phân biệt chính nếu có thể tạo URL tĩnh rõ ràng.
- Không dựa duy nhất vào cookie, session hoặc IP để thay nội dung tại cùng một URL.
- Giữ URL ổn định sau khi đã xuất bản; nếu đổi, phải có bản đồ chuyển hướng và cập nhật mọi tham chiếu.

Ví dụ cấu trúc thư mục:

~~~text
https://example.com/vi/
https://example.com/vi/gioi-thieu/
https://example.com/vi/dich-vu/tu-van-seo/

https://example.com/en/
https://example.com/en/about/
https://example.com/en/services/seo-consulting/

https://example.com/en-gb/
https://example.com/en-gb/about/
https://example.com/en-gb/services/seo-consulting/
~~~

Trong ví dụ này, /en/ là tiếng Anh dùng cho thị trường mặc định đã xác định, còn /en-gb/ là biến thể tiếng Anh dành riêng cho Vương quốc Anh. Nếu hai phiên bản không có khác biệt nội dung hoặc thị trường đáng kể, hãy cân nhắc chỉ duy trì một phiên bản tiếng Anh.

## 3. Lập danh sách locale và quy ước mã ngôn ngữ

Hreflang sử dụng mã ngôn ngữ và có thể kèm mã khu vực. Nên dùng thẻ ngôn ngữ theo quy ước BCP 47 và chọn mã phù hợp với nội dung thực tế.

| Phiên bản | Mã hreflang minh họa | Ý nghĩa |
| --- | --- | --- |
| Tiếng Việt | vi hoặc vi-VN | Tiếng Việt; thêm vùng khi cần nhắm một biến thể cụ thể |
| Tiếng Anh chung | en | Tiếng Anh không giới hạn một khu vực cụ thể |
| Tiếng Anh Hoa Kỳ | en-US | Tiếng Anh dành cho Hoa Kỳ |
| Tiếng Anh Vương quốc Anh | en-GB | Tiếng Anh dành cho Vương quốc Anh |
| Tiếng Pháp Canada | fr-CA | Tiếng Pháp dành cho Canada |
| Trang lựa chọn mặc định | x-default | URL dự phòng khi không có phiên bản phù hợp hơn |

Mã ngôn ngữ là phần bắt buộc; mã khu vực là phần tùy chọn. Dùng mã vùng chuẩn, không tự đặt mã như uk-en hoặc tên viết tắt nội bộ. UK không phải mã vùng phù hợp trong thẻ hreflang; dùng GB cho Vương quốc Anh.

Không nhầm thuộc tính lang trong HTML với hreflang. Thuộc tính lang mô tả ngôn ngữ của nội dung trang hiện tại, ví dụ html lang="vi". Hreflang mô tả quan hệ giữa các URL tương đương dành cho các nhóm ngôn ngữ/khu vực khác nhau. Hai tín hiệu hỗ trợ những mục đích khác nhau và cần được khai báo chính xác.

## 4. Xây dựng bản đồ URL

Bản đồ URL là tài liệu điều phối trung tâm của dự án. Mỗi dòng đại diện cho một URL của một phiên bản cụ thể; các URL có cùng nội dung tương đương được nhóm vào một cụm (cluster) để triển khai hreflang.

### Các cột nên có

| Trường | Ý nghĩa |
| --- | --- |
| Page ID | Mã nội dung ổn định, không phụ thuộc ngôn ngữ |
| Page type | Loại trang: trang chủ, giới thiệu, dịch vụ, sản phẩm, bài viết, hỗ trợ |
| Source URL | URL hiện tại hoặc URL của bản gốc |
| Locale | Mã ngôn ngữ/khu vực của phiên bản |
| Target URL | URL dự kiến hoặc URL đã xuất bản |
| Content owner | Người phụ trách nội dung phiên bản |
| Translation status | Chưa dịch, đang dịch, chờ duyệt, đã duyệt, đã xuất bản |
| Market differences | Khác biệt về giá, tiền tệ, sản phẩm, chính sách hoặc nội dung |
| Canonical URL | URL chuẩn mà trang khai báo |
| Hreflang cluster | Mã nhóm các URL thay thế cho nhau |
| Indexability | Trạng thái cho phép lập chỉ mục theo chính sách |
| Redirect from | URL cũ cần chuyển hướng, nếu có |
| QA status | Trạng thái kiểm tra URL, nội dung, canonical và hreflang |

Page ID nên ổn định giữa các ngôn ngữ. Ví dụ trang giới thiệu có thể dùng ABOUT-001, dù URL tiếng Việt là /vi/gioi-thieu/ và URL tiếng Anh là /en/about/. Nhờ vậy, nhóm có thể tìm các phiên bản tương ứng mà không cần dựa vào slug giống nhau.

### Ví dụ bản đồ URL

Giả sử website có ba phiên bản: tiếng Việt, tiếng Anh Hoa Kỳ và tiếng Anh Vương quốc Anh. Bảng dưới minh họa một cụm trang giới thiệu và một cụm trang dịch vụ:

| Page ID | Locale | Target URL | Hreflang cluster | Trạng thái |
| --- | --- | --- | --- | --- |
| ABOUT-001 | vi | https://example.com/vi/gioi-thieu/ | ABOUT-001 | Đã duyệt |
| ABOUT-001 | en-US | https://example.com/en/about/ | ABOUT-001 | Đã duyệt |
| ABOUT-001 | en-GB | https://example.com/en-gb/about/ | ABOUT-001 | Đã duyệt |
| SERVICE-SEO-001 | vi | https://example.com/vi/dich-vu/tu-van-seo/ | SERVICE-SEO-001 | Đã duyệt |
| SERVICE-SEO-001 | en-US | https://example.com/en/services/seo-consulting/ | SERVICE-SEO-001 | Đã duyệt |
| SERVICE-SEO-001 | en-GB | https://example.com/en-gb/services/seo-consulting/ | SERVICE-SEO-001 | Chờ bản địa hóa |

Phiên bản en-GB của dịch vụ đang chờ bản địa hóa nên chưa được đưa vào nhóm hreflang công khai. Không tạo thẻ hreflang trỏ đến URL chưa tồn tại, trang lỗi, trang noindex hoặc trang chưa được phê duyệt. Khi URL hoàn tất và đủ điều kiện, cập nhật toàn bộ thành viên trong cụm.

### Quy tắc ghép cụm

Chỉ đưa các URL thực sự là phiên bản thay thế của cùng một nội dung hoặc cùng một mục đích vào một cụm. Trang giới thiệu tiếng Việt không nên trỏ hreflang đến một bài blog tiếng Anh chỉ vì cả hai đều nói về doanh nghiệp. Nếu một bài không có bản dịch tương ứng, nó vẫn có thể tồn tại và được lập chỉ mục độc lập mà không cần hreflang đến một trang không tương đương.

## 5. Phân biệt dịch thuật và bản địa hóa

Dịch thuật chuyển nội dung sang ngôn ngữ khác. Bản địa hóa điều chỉnh nội dung để phù hợp với người đọc và điều kiện của thị trường. Website đa ngôn ngữ cần cả hai khi có khác biệt về cách dùng từ, nhu cầu, đơn vị, quy định hoặc sản phẩm.

Những yếu tố có thể cần bản địa hóa:

- Cách viết ngày tháng, số thập phân, đơn vị đo và định dạng địa chỉ.
- Tiền tệ, giá, thuế, phương thức thanh toán và điều kiện giao hàng.
- Sản phẩm, dịch vụ, tính năng hoặc gói chỉ có ở một thị trường.
- Quy định, điều khoản, chính sách bảo hành, quyền riêng tư và thông tin pháp lý.
- Ví dụ, hình ảnh, lời chứng thực và tình huống quen thuộc với người đọc địa phương.
- Từ khóa và cách diễn đạt thực tế trong ngôn ngữ/khu vực đó.

Không dịch máy rồi xuất bản tự động mà không kiểm tra. Cần người có năng lực ngôn ngữ và hiểu thị trường xác nhận nội dung, đặc biệt với giá, điều khoản, thông tin sức khỏe/tài chính, cam kết sản phẩm và dữ liệu pháp lý. Các phiên bản có khác biệt đáng kể nên có chủ sở hữu nội dung và lịch cập nhật riêng.

Nếu một trang chưa được dịch, hãy quyết định có nên xuất bản phiên bản tạm thời hay giữ URL ở trạng thái chưa công khai. Không tạo trang chỉ có tiêu đề và một đoạn thông báo sơ sài rồi gắn hreflang như thể đó là bản thay thế đầy đủ.

## 6. Triển khai hreflang bằng HTML

Hreflang giúp công cụ tìm kiếm hiểu các URL nào là phiên bản ngôn ngữ/khu vực thay thế nhau. Với các trang HTML, có thể khai báo trong phần head của mỗi trang.

Giả sử ba URL cùng thuộc cụm ABOUT-001:

- https://example.com/vi/gioi-thieu/
- https://example.com/en/about/
- https://example.com/en-gb/about/

Trong head của từng URL, khai báo toàn bộ phiên bản trong cụm, bao gồm cả URL hiện tại:

~~~html
<!-- Cùng bộ liên kết này xuất hiện trên ba trang locale và trang dự phòng -->
<link rel="alternate" hreflang="vi"
      href="https://example.com/vi/gioi-thieu/">
<link rel="alternate" hreflang="en-US"
      href="https://example.com/en/about/">
<link rel="alternate" hreflang="en-GB"
      href="https://example.com/en-gb/about/">
<link rel="alternate" hreflang="x-default"
      href="https://example.com/language/">
~~~

URL /language/ là trang chọn ngôn ngữ giả định trong ví dụ. Nếu website không có trang lựa chọn riêng, có thể chọn một URL dự phòng phù hợp, chẳng hạn trang chủ toàn cầu hoặc phiên bản mặc định. x-default không phải mã ngôn ngữ; nó chỉ định URL dự phòng khi không có phiên bản ngôn ngữ/khu vực phù hợp hơn.

### Các nguyên tắc bắt buộc

1. Mỗi URL trong cụm phải khai báo chính nó và các phiên bản thay thế tương ứng.
2. Các trang phải có liên kết hreflang hai chiều. Nếu trang A trỏ đến B, B cũng cần trỏ lại A trong cùng cụm.
3. Dùng URL tuyệt đối, đầy đủ giao thức và hostname chuẩn.
4. Mỗi mã hreflang trong một cụm chỉ nên ánh xạ đến một URL rõ ràng.
5. Chỉ đưa URL có thể truy cập, được phép lập chỉ mục và thực sự tương đương về nội dung vào cụm.
6. Giữ nhất quán giữa mã ngôn ngữ/khu vực, nội dung thực tế và thuộc tính lang của trang.

Nếu trang tiếng Việt khai báo tiếng Anh nhưng URL tiếng Anh không trỏ lại trang tiếng Việt, quan hệ có thể bị bỏ qua. Vì vậy, không chỉ kiểm tra một trang đơn lẻ; cần kiểm tra toàn bộ cụm.

## 7. Kết hợp hreflang với canonical

Canonical và hreflang giải quyết hai vấn đề khác nhau:

- Canonical chỉ định URL đại diện trong nhóm URL trùng hoặc gần như trùng.
- Hreflang mô tả các phiên bản ngôn ngữ/khu vực thay thế nhau để hệ thống có thể chọn phiên bản phù hợp.

Với các phiên bản ngôn ngữ độc lập, mỗi trang thường nên có canonical tự tham chiếu. Không đặt canonical của tất cả bản dịch về trang ngôn ngữ mặc định, vì điều đó có thể khiến các bản dịch bị xem là bản sao không phải URL đại diện.

Ví dụ trên trang tiếng Việt:

~~~html
<link rel="canonical"
      href="https://example.com/vi/gioi-thieu/">
<link rel="alternate" hreflang="vi"
      href="https://example.com/vi/gioi-thieu/">
<link rel="alternate" hreflang="en-US"
      href="https://example.com/en/about/">
<link rel="alternate" hreflang="en-GB"
      href="https://example.com/en-gb/about/">
~~~

Trang tiếng Anh Hoa Kỳ cần canonical trỏ về URL tiếng Anh Hoa Kỳ; trang tiếng Anh Vương quốc Anh cần canonical trỏ về URL tiếng Anh Vương quốc Anh, nếu mỗi trang là nội dung độc lập dành cho thị trường riêng. Nếu hai URL thực sự là bản sao và doanh nghiệp không có lý do duy trì riêng, hãy cân nhắc hợp nhất thay vì giữ hai URL và khai báo chúng như các phiên bản địa phương khác nhau.

Không dùng hreflang để xử lý URL trùng do tham số theo dõi, chữ hoa/thường hoặc biến thể kỹ thuật. Những trường hợp đó cần quy tắc URL chuẩn, chuyển hướng hoặc canonical thích hợp.

## 8. Triển khai hreflang trong sitemap XML

Với website có nhiều URL, có thể quản lý hreflang trong sitemap XML. Cách này hữu ích khi nhóm kỹ thuật muốn sinh dữ liệu từ cùng nguồn bản đồ URL thay vì lặp markup ở từng template.

Ví dụ sitemap cho một cụm ba phiên bản:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset
  xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
  xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>https://example.com/vi/gioi-thieu/</loc>
    <xhtml:link rel="alternate" hreflang="vi"
      href="https://example.com/vi/gioi-thieu/"/>
    <xhtml:link rel="alternate" hreflang="en-US"
      href="https://example.com/en/about/"/>
    <xhtml:link rel="alternate" hreflang="en-GB"
      href="https://example.com/en-gb/about/"/>
    <xhtml:link rel="alternate" hreflang="x-default"
      href="https://example.com/language/"/>
  </url>
  <url>
    <loc>https://example.com/en/about/</loc>
    <xhtml:link rel="alternate" hreflang="vi"
      href="https://example.com/vi/gioi-thieu/"/>
    <xhtml:link rel="alternate" hreflang="en-US"
      href="https://example.com/en/about/"/>
    <xhtml:link rel="alternate" hreflang="en-GB"
      href="https://example.com/en-gb/about/"/>
    <xhtml:link rel="alternate" hreflang="x-default"
      href="https://example.com/language/"/>
  </url>
  <url>
    <loc>https://example.com/en-gb/about/</loc>
    <xhtml:link rel="alternate" hreflang="vi"
      href="https://example.com/vi/gioi-thieu/"/>
    <xhtml:link rel="alternate" hreflang="en-US"
      href="https://example.com/en/about/"/>
    <xhtml:link rel="alternate" hreflang="en-GB"
      href="https://example.com/en-gb/about/"/>
    <xhtml:link rel="alternate" hreflang="x-default"
      href="https://example.com/language/"/>
  </url>
  <url>
    <loc>https://example.com/language/</loc>
    <xhtml:link rel="alternate" hreflang="vi"
      href="https://example.com/vi/gioi-thieu/"/>
    <xhtml:link rel="alternate" hreflang="en-US"
      href="https://example.com/en/about/"/>
    <xhtml:link rel="alternate" hreflang="en-GB"
      href="https://example.com/en-gb/about/"/>
    <xhtml:link rel="alternate" hreflang="x-default"
      href="https://example.com/language/"/>
  </url>
</urlset>
~~~

Ví dụ rút gọn này chỉ minh họa một cụm. Trong sitemap thực tế, mỗi URL của cụm phải có cùng tập liên kết alternate. Đảm bảo XML hợp lệ, namespace đúng và URL đều là phiên bản chuẩn. Không tạo một sitemap chứa hreflang trỏ đến URL không tồn tại hoặc URL đã chuyển hướng.

Hreflang cũng có thể được gửi qua HTTP Link header cho một số loại tài liệu không phải HTML, chẳng hạn PDF. Cách triển khai cần tuân theo cú pháp header và giới hạn của máy chủ; hãy chọn một nguồn dữ liệu quản lý rõ ràng để tránh các phương thức khai báo mâu thuẫn nhau.

## 9. Tạo bộ chọn ngôn ngữ và trải nghiệm chuyển phiên bản

Bộ chọn ngôn ngữ cần giúp người dùng chủ động chuyển sang phiên bản phù hợp. Nên đặt ở vị trí dễ tìm, dùng tên ngôn ngữ mà người đọc nhận ra, ví dụ “Tiếng Việt”, “English (US)” và “English (UK)”.

Khi người dùng chuyển ngôn ngữ từ một trang cụ thể, hãy đưa họ đến trang tương đương trong phiên bản đích nếu trang đó tồn tại. Ví dụ, từ trang dự án tiếng Việt chuyển sang tiếng Anh thì mở trang dự án tiếng Anh tương ứng, không đưa người dùng về trang chủ nếu có URL tương đương.

Nếu chưa có trang tương ứng, hãy đưa người dùng đến trang danh mục hoặc trang chọn ngôn ngữ phù hợp và giải thích rõ. Không tạo URL đích giả chỉ để bộ chọn luôn có liên kết.

### Không ép chuyển hướng chỉ dựa vào IP

Địa chỉ IP có thể không phản ánh ngôn ngữ mong muốn: người dùng đi du lịch, dùng VPN, làm việc từ xa hoặc dùng thiết bị có ngôn ngữ khác khu vực. Tránh tự động chuyển hướng cứng mọi người dùng theo IP hoặc ngôn ngữ trình duyệt mà không cho họ lựa chọn.

Có thể đề xuất phiên bản phù hợp bằng thông báo nhẹ, giữ nguyên URL hiện tại và cho người dùng chọn. Nếu ghi nhớ lựa chọn, cần tuân theo chính sách quyền riêng tư và cơ chế đồng ý dữ liệu của website. Không dùng cookie hoặc session làm cách duy nhất để xác định nội dung cho cùng một URL mà trình thu thập cần khám phá.

Trang chọn ngôn ngữ toàn cầu có thể dùng x-default nếu nó là điểm đến dự phòng có ích. Trang này nên cung cấp các lựa chọn rõ ràng, có liên kết crawlable đến các phiên bản chính và không chỉ là một trang trống hoặc tự chuyển hướng ngay lập tức.

## 10. Điều hướng, liên kết nội bộ và sitemap theo locale

Mỗi phiên bản nên có hệ thống điều hướng nhất quán bằng ngôn ngữ của phiên bản đó. Menu tiếng Việt không nên trỏ ngẫu nhiên sang trang tiếng Anh nếu đã có trang tiếng Việt tương ứng. Tương tự, breadcrumb và liên kết bài liên quan cần giữ người đọc trong cùng locale khi có nội dung phù hợp.

Các quy tắc thực hành:

- Header và footer của mỗi locale trỏ đến trang cùng locale.
- Liên kết trong nội dung ưu tiên phiên bản cùng ngôn ngữ/khu vực.
- Nếu trang đích chưa được dịch, có thể liên kết đến phiên bản gốc và nói rõ ngôn ngữ của trang đích.
- Breadcrumb phản ánh cấu trúc của locale hiện tại.
- Sitemap có thể chia theo locale hoặc loại nội dung để dễ vận hành, nhưng phải liệt kê URL chuẩn.
- Không tạo liên kết nội bộ đến URL chuyển hướng hoặc URL biến thể không chuẩn.

Hreflang không thay thế liên kết nội bộ. Một URL có hreflang nhưng không có đường dẫn nào để người dùng hoặc trình thu thập khám phá vẫn có thể khó được phát hiện. Cần phối hợp sitemap, điều hướng, liên kết ngữ cảnh và cấu trúc URL.

## 11. Quy trình quản lý nội dung đa ngôn ngữ

Quy trình xuất bản cần theo dõi trạng thái của từng locale. Không nên coi bản dịch đã hoàn tất chỉ vì văn bản đã được nhập vào CMS.

Một luồng cơ bản:

1. **Tạo nội dung nguồn:** xác định Page ID, mục tiêu, đối tượng, URL và người sở hữu nội dung.
2. **Đánh giá khả năng dịch:** xác định những locale cần có và khác biệt về thị trường.
3. **Dịch và bản địa hóa:** giao cho người dịch hoặc biên tập viên phù hợp; cung cấp ngữ cảnh, thuật ngữ và tài liệu tham chiếu.
4. **Duyệt nội dung:** kiểm tra ngôn ngữ, thông tin, liên kết, giá, chính sách và CTA.
5. **Tạo URL:** dùng quy ước slug và locale đã thống nhất.
6. **Thiết lập metadata:** title, description, canonical, robots, lang và dữ liệu có cấu trúc nếu cần.
7. **Gắn hreflang:** chỉ kết nối các URL đã tồn tại và được xác nhận tương đương.
8. **Kiểm thử:** kiểm tra nội dung, liên kết, trạng thái HTTP, canonical, hreflang, sitemap và bộ chọn ngôn ngữ.
9. **Phát hành:** công khai theo kế hoạch và lưu người duyệt, thời điểm.
10. **Bảo trì:** đồng bộ các thay đổi nguồn, cập nhật bản địa hóa và kiểm tra lại cụm URL.

Khi nội dung nguồn thay đổi, không phải lúc nào cũng cần cập nhật tất cả bản dịch cùng lúc. Tuy nhiên, cần đánh dấu bản dịch nào đã cũ, phần nào có ảnh hưởng đến thông tin quan trọng và ai chịu trách nhiệm cập nhật. Giá, chính sách, tính năng, điều kiện pháp lý và thông tin an toàn cần được ưu tiên rà soát.

## 12. Kiểm thử kỹ thuật cho từng cụm hreflang

Kiểm thử nên bắt đầu từ bản đồ URL và xác nhận cả từng URL lẫn quan hệ giữa các URL.

### Kiểm tra từng URL

- URL trả mã HTTP phù hợp, thông thường là 200 đối với trang đang hoạt động.
- URL không bị chặn thu thập dữ liệu ngoài ý muốn.
- Trang không có noindex nếu cần xuất hiện trong kết quả tìm kiếm.
- Canonical trỏ đến URL chuẩn của chính phiên bản đó khi đây là trang locale độc lập.
- Nội dung và thuộc tính lang phản ánh đúng ngôn ngữ thực tế.
- Title, description và nội dung chính được bản địa hóa phù hợp.
- URL được đưa vào sitemap nếu đủ điều kiện theo chính sách.

### Kiểm tra toàn bộ cụm

1. Mỗi URL trong cụm khai báo tất cả phiên bản thay thế dự kiến.
2. Mỗi trang có liên kết hreflang tự tham chiếu.
3. Quan hệ hai chiều đầy đủ; không có URL A trỏ đến B nhưng B thiếu A.
4. Mã ngôn ngữ/khu vực hợp lệ và khớp nội dung.
5. URL đích là URL chuẩn, truy cập được, không chuyển hướng và không trả lỗi.
6. x-default trỏ đến trang dự phòng thực sự phù hợp.
7. Không có hai URL cùng khai báo một mã hreflang nhưng khác đích trong cùng cụm.
8. Các phiên bản trong cụm thực sự tương đương về chủ đề và mục đích.

### Ví dụ phát hiện lỗi

| Lỗi | Hậu quả có thể xảy ra | Cách xử lý |
| --- | --- | --- |
| Thiếu liên kết trả về | Công cụ tìm kiếm có thể bỏ qua quan hệ hreflang | Sinh cùng một tập alternate từ nguồn dữ liệu chung cho mọi URL trong cụm |
| Hreflang trỏ đến URL 404 hoặc chuyển hướng | Tín hiệu trỏ đến đích không chuẩn | Cập nhật URL trong bản đồ và thay tham chiếu ở tất cả trang liên quan |
| Canonical của bản dịch trỏ về bản gốc | Bản dịch có thể bị coi là không phải URL chuẩn | Dùng canonical tự tham chiếu nếu phiên bản là nội dung độc lập |
| Gắn sai mã khu vực | Người dùng có thể được đưa đến phiên bản không phù hợp | Chuẩn hóa mã theo BCP 47 và đối chiếu nội dung thực tế |
| Một trang tiếng Anh được gắn cho nhiều thị trường dù nội dung khác biệt lớn | Người dùng nhận giá hoặc chính sách không đúng | Tách phiên bản khi có khác biệt đủ lớn và có khả năng duy trì |
| Bản dịch chưa hoàn tất đã được đưa vào hreflang | Người dùng có thể vào trang sơ sài hoặc sai ngôn ngữ | Chỉ đưa URL vào cụm sau khi nội dung được duyệt và xuất bản |
| Trang dùng redirect tự động theo IP | Người dùng và trình thu thập có thể khó truy cập phiên bản mong muốn | Cho phép chọn thủ công và giữ URL locale ổn định |

## 13. Ví dụ triển khai một cụm trang dịch vụ

Giả sử doanh nghiệp cung cấp dịch vụ tư vấn SEO tại Việt Nam và Hoa Kỳ. Website có hai phiên bản:

| Thuộc tính | Việt Nam | Hoa Kỳ |
| --- | --- | --- |
| Locale | vi-VN | en-US |
| URL | https://example.com/vi/dich-vu/tu-van-seo/ | https://example.com/en/services/seo-consulting/ |
| Ngôn ngữ trang | vi | en-US |
| Thị trường | Việt Nam | Hoa Kỳ |
| Nội dung địa phương | Phạm vi dịch vụ, ví dụ và điều kiện áp dụng tại Việt Nam | Phạm vi dịch vụ, ví dụ và điều kiện áp dụng tại Hoa Kỳ |
| Canonical | Tự tham chiếu URL Việt Nam | Tự tham chiếu URL Hoa Kỳ |

Hai trang cùng giải quyết nhu cầu tìm hiểu dịch vụ tư vấn SEO nhưng nội dung được điều chỉnh theo thị trường. Nếu chúng thực sự tương đương về mục đích, có thể khai báo:

~~~html
<!-- Trên cả trang tiếng Việt và trang tiếng Anh -->
<link rel="alternate" hreflang="vi-VN"
      href="https://example.com/vi/dich-vu/tu-van-seo/">
<link rel="alternate" hreflang="en-US"
      href="https://example.com/en/services/seo-consulting/">
<link rel="alternate" hreflang="x-default"
      href="https://example.com/services/seo-consulting/">
~~~

Trang dự phòng /services/seo-consulting/ trong ví dụ cần thực sự tồn tại và cung cấp trải nghiệm phù hợp, chẳng hạn trang chọn thị trường hoặc phiên bản mặc định. Nếu không có trang dự phòng hợp lý, chọn một URL phù hợp khác hoặc bỏ x-default; không khai báo URL giả.

Trước khi phát hành, nhóm nội dung xác nhận phạm vi dịch vụ và các điều khoản tại mỗi thị trường. Nhóm SEO xác nhận URL, canonical và mã hreflang. Kỹ thuật xác nhận template sinh markup nhất quán. QA kiểm tra cả hai URL và xác nhận liên kết hai chiều.

## 14. Di chuyển hoặc thay đổi cấu trúc URL đa ngôn ngữ

Thay đổi từ query parameter sang thư mục con, đổi mã locale hoặc chuyển tên miền cần có kế hoạch di chuyển. Làm đồng thời quá nhiều thay đổi có thể khiến khó xác định nguyên nhân nếu traffic hoặc index biến động.

Trước khi di chuyển:

- Xuất danh sách URL hiện tại theo locale.
- Ghép từng URL cũ với URL mới tương đương.
- Xác định trang không có bản thay thế và quyết định giữ, gộp hay loại bỏ.
- Chuẩn bị chuyển hướng 301 một bước từ URL cũ đến URL mới.
- Cập nhật canonical, hreflang, sitemap, menu, breadcrumb và liên kết nội bộ.
- Kiểm tra liên kết ngoài quan trọng và các tích hợp dùng URL cũ.
- Lưu bản crawl và số liệu tìm kiếm trước khi phát hành.

Sau khi di chuyển:

- Crawl lại cả URL cũ và URL mới.
- Xác nhận URL cũ chuyển hướng đúng, không tạo vòng lặp hoặc chuỗi chuyển hướng dài.
- Kiểm tra canonical và hreflang chỉ trỏ đến URL mới.
- Xác nhận sitemap không còn liệt kê URL cũ đã chuyển.
- Theo dõi crawl, index, impressions, clicks và lỗi theo từng locale.
- Ghi nhận thời điểm phát hành và xử lý các URL lỗi phát sinh.

Không xóa ngay mọi URL cũ khỏi hệ thống theo dõi. Giữ dữ liệu để kiểm tra chuyển hướng và quan sát quá trình công cụ tìm kiếm cập nhật tín hiệu.

## 15. Theo dõi hiệu quả theo ngôn ngữ và thị trường

Một báo cáo tổng hợp toàn website có thể che khuất vấn đề của một locale. Cần phân đoạn dữ liệu theo thư mục, hostname hoặc thuộc tính locale trong hệ thống phân tích.

Các chỉ số nên theo dõi riêng:

- URL hợp lệ và URL được lập chỉ mục theo locale.
- Lượt hiển thị, lượt nhấp, CTR và vị trí theo truy vấn, trang, quốc gia và thiết bị.
- Phiên tự nhiên, trang đích, tương tác và chuyển đổi theo phiên bản.
- Tỷ lệ trang có title, description, canonical và hreflang hợp lệ.
- Số cụm hreflang thiếu thành viên, thiếu liên kết trả về hoặc trỏ đến URL lỗi.
- Tỷ lệ nội dung đã dịch, đã duyệt và cần cập nhật.
- Tỷ lệ chuyển đổi theo thị trường, sản phẩm hoặc dịch vụ.

Không so sánh trực tiếp tổng lượt truy cập giữa hai locale mà không xét quy mô nhu cầu, thị trường, mùa vụ, ngân sách và mức độ trưởng thành của phiên bản. Nên xem xu hướng theo từng thị trường và so sánh với mục tiêu phù hợp của thị trường đó.

Khi một locale giảm traffic, kiểm tra theo thứ tự: trạng thái phát hành và URL; robots, canonical và hreflang; khả năng crawl; chất lượng và độ đầy đủ của bản địa hóa; nhu cầu tìm kiếm và đối thủ; tracking và chuyển đổi. Hreflang có thể giúp chọn đúng phiên bản nhưng không thay thế chất lượng nội dung, khả năng lập chỉ mục hoặc nhu cầu tìm kiếm.

## 16. Checklist triển khai website đa ngôn ngữ

**Chiến lược và cấu trúc**

- [ ] Đã xác định ngôn ngữ, thị trường và khác biệt nội dung cần phục vụ.
- [ ] Đã chọn cấu trúc tên miền, subdomain hoặc thư mục con có thể duy trì.
- [ ] Đã thống nhất quy tắc URL, slug và mã locale.
- [ ] Mỗi trang có Page ID ổn định để ghép phiên bản.

**Bản đồ URL và nội dung**

- [ ] Có bản đồ URL cho từng locale và từng trang.
- [ ] Mỗi cụm chỉ nhóm các trang thực sự tương đương.
- [ ] Trạng thái dịch, bản địa hóa, duyệt và xuất bản được ghi nhận.
- [ ] Nội dung địa phương, giá, chính sách và thông tin pháp lý đã được xác minh.

**Canonical và hreflang**

- [ ] Mỗi trang locale độc lập có canonical phù hợp, thường là tự tham chiếu.
- [ ] Mỗi URL trong cụm khai báo chính nó và các phiên bản thay thế.
- [ ] Liên kết hreflang hai chiều đầy đủ.
- [ ] Mã ngôn ngữ/khu vực hợp lệ và đúng với nội dung.
- [ ] URL alternate là URL chuẩn, truy cập được và đủ điều kiện lập chỉ mục.
- [ ] x-default chỉ được dùng khi có URL dự phòng thực sự hữu ích.

**Trải nghiệm và kỹ thuật**

- [ ] Thuộc tính lang của HTML đúng với ngôn ngữ trang.
- [ ] Bộ chọn ngôn ngữ dẫn đến trang tương đương khi có thể.
- [ ] Người dùng có thể chủ động chọn và thay đổi locale.
- [ ] Không ép chuyển hướng cứng chỉ dựa vào IP.
- [ ] Menu, breadcrumb và liên kết nội bộ ưu tiên cùng locale.
- [ ] Sitemap chứa URL chuẩn và dữ liệu hreflang đồng nhất.
- [ ] Trang trả mã trạng thái, robots và nội dung đúng.

**Phát hành và bảo trì**

- [ ] Đã kiểm thử từng URL và toàn bộ cụm hreflang.
- [ ] Đã kiểm tra sitemap, redirect, canonical và liên kết nội bộ.
- [ ] Có người sở hữu nội dung và lịch cập nhật cho từng locale.
- [ ] Có dữ liệu theo dõi riêng theo ngôn ngữ/thị trường.
- [ ] Có kế hoạch di chuyển và chuyển hướng khi URL thay đổi.

Thiết kế website đa ngôn ngữ hiệu quả cần một nguồn dữ liệu rõ ràng cho URL, locale và quan hệ giữa các phiên bản. Khi bản đồ URL được duy trì cùng quy trình bản địa hóa, canonical và hreflang, nhóm có thể xuất bản đúng phiên bản, phát hiện lỗi liên kết giữa các locale và theo dõi hiệu quả theo từng thị trường. Hreflang là tín hiệu hỗ trợ lựa chọn phiên bản; kết quả bền vững vẫn phụ thuộc vào nội dung hữu ích, URL ổn định, khả năng thu thập dữ liệu và trải nghiệm phù hợp với người đọc.
