# Chọn thẻ HTML, sitemap hoặc HTTP Link header khi khai báo hreflang cho HTML và PDF

Khi website có nhiều phiên bản của cùng một nội dung cho các ngôn ngữ hoặc khu vực khác nhau, Google cần hiểu những URL nào là phiên bản tương ứng. `hreflang` là tín hiệu giúp Google nhận diện mối quan hệ đó và chọn phiên bản phù hợp hơn với ngôn ngữ hoặc khu vực của người tìm kiếm. Website có thể khai báo `hreflang` bằng thẻ HTML trong `<head>`, bằng phần mở rộng trong XML sitemap hoặc bằng HTTP `Link` header.

Ba phương thức được Google hỗ trợ tương đương từ góc độ Search. Vì vậy, lựa chọn nên dựa trên loại tài nguyên, kiến trúc CMS, cách xuất bản và khả năng duy trì dữ liệu. Thẻ HTML thường thuận tiện với trang HTML khi template kiểm soát được `<head>`. Sitemap phù hợp với website lớn có nhiều URL và nhiều locale cần sinh dữ liệu tập trung. HTTP `Link` header đặc biệt hữu ích cho tài liệu không phải HTML như PDF, vì PDF không có vùng `<head>` để đặt thẻ `<link>`.

Điều quan trọng nhất không nằm ở việc chọn phương thức nào, mà ở tính nhất quán của toàn bộ nhóm phiên bản. Mỗi phiên bản cần khai báo chính nó và các phiên bản tương ứng còn lại; các URL phải là URL tuyệt đối, có thể truy cập và trỏ đúng nội dung. Các phiên bản cũng cần liên kết hai chiều. Nếu một trang khai báo trang khác là phiên bản thay thế nhưng trang kia không xác nhận ngược lại, Google có thể bỏ qua các annotation đó.

Với website có cả trang HTML và PDF, có thể dùng phương thức khác nhau cho từng loại tài nguyên: ví dụ thẻ HTML hoặc sitemap cho các trang sản phẩm, và HTTP `Link` header cho bộ tài liệu PDF tương ứng. Không có lợi ích trong Search khi lặp cả ba phương thức cho cùng một URL; việc duy trì nhiều bản khai báo giống nhau chỉ làm tăng nguy cơ sai lệch.

Sau bài học, người học có thể:

- Giải thích vai trò của `hreflang` và mối quan hệ giữa các phiên bản locale.
- Phân biệt thẻ HTML, XML sitemap và HTTP `Link` header.
- Chọn phương thức phù hợp theo loại tài nguyên và kiến trúc triển khai.
- Tạo bộ `hreflang` có self-reference và liên kết hai chiều.
- Khai báo `x-default` đúng mục đích.
- Dùng mã ngôn ngữ, mã vùng và mã script đúng định dạng được Google hỗ trợ.
- Tạo ví dụ thẻ HTML cho nhiều locale.
- Tạo XML sitemap có namespace XHTML và danh sách alternate đầy đủ.
- Gửi HTTP `Link` header cho các phiên bản PDF và kiểm tra phản hồi GET.
- Phân biệt bộ alternate của trang HTML với bộ alternate của file PDF.
- Phối hợp `hreflang` với canonical, sitemap, redirect và khả năng crawl/index.
- Kiểm tra lỗi thiếu reciprocal, sai mã locale, URL redirect, URL không indexable và header bị CDN loại bỏ.
- Xây dựng quy trình triển khai, kiểm thử và bảo trì khi thêm hoặc gỡ một locale.

## 1. `hreflang` giải quyết vấn đề gì?

Một website có thể có nhiều URL gần tương đương về chủ đề nhưng phục vụ các nhóm người dùng khác nhau. Ví dụ một trang sản phẩm có phiên bản tiếng Anh cho Mỹ, tiếng Anh cho Anh và tiếng Đức cho Đức. Nội dung chính có thể giống nhau, nhưng giá, tiền tệ, đơn vị đo, tồn kho, chính sách giao hàng và cách diễn đạt được điều chỉnh theo từng thị trường.

`hreflang` giúp Google hiểu các URL đó là những phiên bản ngôn ngữ hoặc khu vực của cùng một nội dung. Nhờ vậy, Google Search có thêm tín hiệu để đưa người dùng đến phiên bản phù hợp hơn.

### Ví dụ nhóm phiên bản

| Locale | URL | Nội dung địa phương |
|---|---|---|
| `en-US` | `https://us.example.com/products/widget/` | Tiếng Anh, giá USD, chính sách giao hàng Mỹ. |
| `en-GB` | `https://uk.example.com/products/widget/` | Tiếng Anh, giá GBP, chính sách giao hàng Anh. |
| `de-DE` | `https://de.example.com/produkte/widget/` | Tiếng Đức, giá EUR và thông tin giao hàng Đức. |
| `x-default` | `https://www.example.com/choose-region/` | Trang chọn quốc gia/ngôn ngữ cho người chưa có phiên bản phù hợp. |

Các URL có thể nằm trên cùng domain, subdomain hoặc nhiều domain khác nhau. Điều cần thiết là chúng thực sự là phiên bản tương ứng và website có thể duy trì quan hệ giữa chúng.

### `hreflang` không phải công cụ dịch trang

`hreflang` không dịch nội dung, không tạo phiên bản locale và không tự sửa một trang dùng sai ngôn ngữ. Website cần xuất bản nội dung phù hợp trước, sau đó khai báo mối quan hệ giữa các phiên bản.

### `hreflang` không trực tiếp quyết định ngôn ngữ trang

Google cho biết họ không dùng `hreflang` hoặc thuộc tính HTML `lang` để phát hiện ngôn ngữ của trang. Hệ thống dùng thuật toán để xác định ngôn ngữ dựa trên nội dung. `hreflang` cho biết phiên bản nào nhắm đến người dùng ngôn ngữ/khu vực nào.

Thuộc tính `lang` vẫn hữu ích cho trình duyệt, công nghệ hỗ trợ và ngữ nghĩa HTML, nhưng không thay thế `hreflang`.

### Khi nào nên khai báo phiên bản locale?

- Website có bản dịch đầy đủ sang ngôn ngữ khác.
- Website có nội dung chính tương tự nhưng khác biệt theo quốc gia, ví dụ giá, phí vận chuyển hoặc chính sách.
- Website có nhiều phiên bản cùng ngôn ngữ nhưng nhắm đến các vùng khác nhau.
- Website có trang nội dung do người dùng tạo, trong đó phần nội dung chính có thể giữ nguyên nhưng giao diện được dịch; cần cân nhắc trải nghiệm thực tế và cách nhóm nội dung.

Không cần tạo `hreflang` cho hai URL không có quan hệ nội dung tương ứng, chẳng hạn trang danh mục tiếng Anh và một bài viết tiếng Đức chỉ cùng chủ đề chung.

## 2. Các nguyên tắc phải đúng với cả ba phương thức

Phương thức triển khai có thể khác nhau, nhưng các nguyên tắc về mối quan hệ locale vẫn giống nhau.

### Mỗi phiên bản phải khai báo chính nó

Nếu một nội dung có ba phiên bản `en-US`, `en-GB` và `de-DE`, thì cả ba phiên bản đều cần xuất hiện trong bộ alternate của mỗi trang, bao gồm URL của chính trang đang được tải.

Ví dụ, trang `en-US` không chỉ liệt kê `en-GB` và `de-DE`; nó cũng cần có mục `en-US` trỏ về chính URL `en-US`.

### Các phiên bản phải liên kết hai chiều

Nếu trang A khai báo trang B là phiên bản thay thế, trang B cũng cần khai báo trang A. Google dùng tính đối ứng này để tránh việc một website bên ngoài tự nhận là phiên bản thay thế của trang thuộc website khác.

Nếu website có quá nhiều locale và khó duy trì toàn bộ liên kết giữa mọi phiên bản, Google cho biết có thể bỏ một số ngôn ngữ ở một số trang; các cặp vẫn trỏ qua lại có thể tiếp tục được xử lý. Tuy nhiên, khi mở rộng ngôn ngữ mới, cần ưu tiên liên kết hai chiều với phiên bản gốc hoặc phiên bản chủ đạo.

### Dùng URL tuyệt đối

Mọi URL alternate cần có đầy đủ giao thức và hostname:

```text
Đúng:  https://de.example.com/produkt/a/
Sai:   //de.example.com/produkt/a/
Sai:   /produkt/a/
```

URL phải trỏ đến trang cuối cùng đang hoạt động. Tránh trỏ đến URL chuyển hướng, URL lỗi, URL bị chặn crawl hoặc URL không phải phiên bản nội dung tương ứng.

### Các phiên bản không bắt buộc cùng domain

Google cho phép các URL alternate nằm trên nhiều domain. Điều này hữu ích khi website dùng ccTLD hoặc domain riêng cho từng quốc gia. Cần bảo đảm website có quyền quản lý các phiên bản và khai báo đầy đủ quan hệ giữa chúng.

### Dùng `x-default` cho trường hợp không khớp

`x-default` là giá trị dành cho URL fallback khi không có ngôn ngữ/khu vực nào trong bộ `hreflang` phù hợp với người dùng. Nó thường được dùng cho trang chọn quốc gia/ngôn ngữ hoặc trang mặc định không nhắm đến một locale cụ thể.

`x-default` không có nghĩa là tiếng Anh mặc định. Nếu muốn nhắm đến người nói tiếng Anh nói chung, dùng `en`; nếu muốn trang fallback cho các locale chưa được hỗ trợ, dùng `x-default`.

### Chỉ nhóm các trang có quan hệ tương ứng

Các trang nên phục vụ cùng chủ đề, sản phẩm, dịch vụ hoặc tác vụ ở những locale khác nhau. Một phiên bản có thể có giá hoặc chính sách khác, nhưng người dùng vẫn cần nhận ra đó là cùng một nội dung/đối tượng tương ứng.

### Bộ alternate phải nhất quán

Với một nhóm ba phiên bản, danh sách locale và URL nên giống nhau trên từng phiên bản. Không để trang tiếng Anh có danh sách A/B/C nhưng trang tiếng Đức chỉ có A/C nếu không có lý do và kế hoạch quản trị rõ ràng.

## 3. Chọn mã ngôn ngữ và mã khu vực

Giá trị `hreflang` xác định ngôn ngữ và tùy chọn khu vực của URL đích. Sai mã có thể khiến Google bỏ qua một phần hoặc toàn bộ annotation.

### Cấu trúc cơ bản

Thông thường, mã gồm:

`language` hoặc `language-REGION`

- Mã ngôn ngữ dựa trên ISO 639-1.
- Mã khu vực tùy chọn dựa trên ISO 3166-1 Alpha 2.
- Mã khu vực viết hoa theo quy ước, ví dụ `US`, `GB`, `DE`.

Ví dụ:

| Mã | Ý nghĩa |
|---|---|
| `en` | Nội dung tiếng Anh, không giới hạn một quốc gia. |
| `en-US` | Tiếng Anh nhắm đến người dùng tại Mỹ. |
| `en-GB` | Tiếng Anh nhắm đến người dùng tại Vương quốc Anh. |
| `de-DE` | Tiếng Đức nhắm đến người dùng tại Đức. |
| `fr-CA` | Tiếng Pháp nhắm đến người dùng tại Canada. |
| `nl-BE` | Tiếng Hà Lan nhắm đến người dùng tại Bỉ. |

### Không dùng mã quốc gia đứng một mình

Phần đầu tiên phải là mã ngôn ngữ. `GB` không có nghĩa là tiếng Anh ở Anh; phải dùng `en-GB`. `BE` không có nghĩa là tiếng Bỉ; tùy ngôn ngữ cần dùng `nl-BE`, `fr-BE` hoặc `de-BE`.

### Dùng mã khu vực đúng chuẩn

Ví dụ:

- Dùng `en-GB`, không dùng `en-UK`.
- Không dùng `EU` hoặc `UN` làm mã khu vực cho Google Search.
- Không tự tạo mã vùng theo tên marketing của doanh nghiệp.

### Biến thể chữ viết

Google cũng hỗ trợ mã script theo ISO 15924 trong các trường hợp phù hợp, ví dụ:

- `zh-Hans`: tiếng Trung giản thể.
- `zh-Hant`: tiếng Trung phồn thể.
- `zh-Hans-US`: tiếng Trung giản thể cho người dùng ở Mỹ.

Khi dùng biến thể chữ viết, hãy xác định rõ nội dung thực sự khác nhau ở hệ chữ và nhóm người dùng. Không thêm mã script chỉ vì cấu trúc URL có tên thư mục tùy ý.

### Giá trị không hợp lệ hoặc không phù hợp

Không dùng mã ngôn ngữ tự đặt, tên quốc gia đầy đủ hoặc mã vùng không được hỗ trợ. Tài liệu Google hiện hành nêu ví dụ `es-419` không được hỗ trợ trong trường region theo chuẩn ISO 3166-1 Alpha 2; hãy tra bảng mã được hỗ trợ trước khi triển khai các biến thể vùng đặc biệt.

### Giá trị không phân biệt hoa thường nhưng nên nhất quán

Google chấp nhận chữ hoa/chữ thường, nhưng nên chuẩn hóa theo quy ước: phần ngôn ngữ viết thường, phần vùng viết hoa, ví dụ `en-US` và `de-CH`. Điều này giúp kiểm tra tự động và giảm lỗi do cách viết không đồng nhất.

## 4. Ba phương thức khai báo `hreflang`

Google hỗ trợ ba cách:

1. HTML `<link rel="alternate" hreflang="...">`.
2. XML sitemap với phần tử `xhtml:link`.
3. HTTP `Link` header với tham số `hreflang`.

Google xem ba phương thức tương đương trong Search. Không có lợi ích SEO khi triển khai cả ba cho cùng một URL. Hãy chọn phương thức dễ duy trì nhất cho từng nhóm tài nguyên.

### Bảng so sánh

| Tiêu chí | HTML tags | XML sitemap | HTTP Link header |
|---|---|---|---|
| Vị trí khai báo | Trong `<head>` của HTML | Trong file XML sitemap | Trong HTTP response header |
| Tài nguyên phù hợp | Trang HTML | Trang HTML và URL được liệt kê trong sitemap | HTML hoặc non-HTML; đặc biệt hữu ích với PDF |
| Cách triển khai | Template/CMS render thẻ | Sinh XML từ dữ liệu locale | Cấu hình server, ứng dụng hoặc CDN |
| Dễ kiểm tra | Xem source/DOM | Tải sitemap và phân tích XML | Kiểm tra response header thực tế |
| Phù hợp khi | Số phiên bản vừa phải, head được kiểm soát | Website lớn, nhiều URL/locale, có pipeline sitemap | File PDF hoặc tài nguyên không có HTML head |
| Rủi ro chính | Thiếu thẻ ở một locale hoặc render sai head | Sitemap phình to, thiếu alternate ở một entry | Header bị CDN/proxy loại bỏ hoặc format sai |

### Có thể dùng kết hợp cho các loại tài nguyên khác nhau

Ví dụ một website có:

- Trang sản phẩm HTML: khai báo bằng sitemap.
- Bài hướng dẫn HTML: khai báo bằng HTML tags.
- Tài liệu PDF tải về: khai báo bằng HTTP Link header.

Đây là cách phối hợp theo loại tài nguyên. Tránh đồng thời khai báo cả HTML, sitemap và header cho cùng một URL nếu không có lý do vận hành rõ ràng.

## 5. Khi nào nên chọn HTML tags?

HTML tags phù hợp khi website có khả năng kiểm soát phần `<head>` và có thể sinh danh sách locale tương ứng cho từng trang.

### Trường hợp phù hợp

- Website nhỏ hoặc trung bình.
- CMS có template locale rõ ràng.
- Mỗi trang có tập phiên bản tương đối ổn định.
- Đội phát triển muốn thấy annotation ngay trong HTML.
- Không muốn tạo thêm một pipeline sitemap riêng cho hreflang.

### Ưu điểm

- Annotation gắn trực tiếp với trang.
- Dễ kiểm tra bằng view-source hoặc công cụ crawl.
- Có thể cập nhật cùng lúc với dữ liệu locale trong CMS.
- Không cần chỉnh cấu trúc XML sitemap nếu website đã có pipeline HTML tốt.

### Hạn chế

- Mỗi trang cần lặp lại bộ alternate.
- Với hàng trăm nghìn URL và nhiều locale, số lượng thẻ có thể lớn.
- Template sai có thể phát sinh annotation thiếu hoặc trỏ nhầm URL.
- Nếu nội dung được render bằng JavaScript, cần kiểm tra HTML mà crawler thực sự nhận được.

### Quy tắc vị trí

Thẻ `link` phải nằm trong phần `<head>` hợp lệ của HTML. Không đặt trong `<body>`, phần nội dung review hoặc khu vực chỉ xuất hiện sau tương tác người dùng.

Mỗi locale có một thẻ riêng cho từng phiên bản, gồm cả chính nó. Không gộp `hreflang` với các thuộc tính dùng cho mục đích khác như `media` trong cùng một thẻ alternate.

## 6. Ví dụ HTML tags cho ba phiên bản

Giả sử một trang hướng dẫn có ba phiên bản:

| Locale | URL |
|---|---|
| `en-US` | `https://us.example.com/guides/setup/` |
| `en-GB` | `https://uk.example.com/guides/setup/` |
| `de-DE` | `https://de.example.com/anleitung/einrichtung/` |
| `x-default` | `https://www.example.com/choose-region/` |

### Bộ thẻ trên trang tiếng Anh Mỹ

```html
<head>
  <title>Setup guide</title>
  <link rel="alternate" hreflang="en-US"
        href="https://us.example.com/guides/setup/" />
  <link rel="alternate" hreflang="en-GB"
        href="https://uk.example.com/guides/setup/" />
  <link rel="alternate" hreflang="de-DE"
        href="https://de.example.com/anleitung/einrichtung/" />
  <link rel="alternate" hreflang="x-default"
        href="https://www.example.com/choose-region/" />
</head>
```

### Bộ thẻ trên trang tiếng Anh Anh

```html
<head>
  <title>Setup guide</title>
  <link rel="alternate" hreflang="en-US"
        href="https://us.example.com/guides/setup/" />
  <link rel="alternate" hreflang="en-GB"
        href="https://uk.example.com/guides/setup/" />
  <link rel="alternate" hreflang="de-DE"
        href="https://de.example.com/anleitung/einrichtung/" />
  <link rel="alternate" hreflang="x-default"
        href="https://www.example.com/choose-region/" />
</head>
```

### Bộ thẻ trên trang tiếng Đức

```html
<head>
  <title>Einrichtungsanleitung</title>
  <link rel="alternate" hreflang="en-US"
        href="https://us.example.com/guides/setup/" />
  <link rel="alternate" hreflang="en-GB"
        href="https://uk.example.com/guides/setup/" />
  <link rel="alternate" hreflang="de-DE"
        href="https://de.example.com/anleitung/einrichtung/" />
  <link rel="alternate" hreflang="x-default"
        href="https://www.example.com/choose-region/" />
</head>
```

Ba bộ thẻ có cùng danh sách locale và URL. Điểm khác nhau chỉ là nội dung trang hiện tại. Mỗi trang đều có self-reference và cùng khai báo các phiên bản còn lại.

### Tạo tự động từ dữ liệu CMS

Thay vì viết thủ công từng bộ thẻ, CMS nên lưu nhóm locale theo một khóa nội dung chung, ví dụ `content_group_id`. Khi render trang, hệ thống lấy toàn bộ URL đã xuất bản trong nhóm và tạo cùng một danh sách alternate.

Không lấy URL từ slug bằng cách nối chuỗi nếu các locale có slug khác nhau. Dùng mapping thực tế để tránh ghép sai trang.

### Kiểm tra HTML đã render

Đừng chỉ xem template hoặc mã nguồn CMS. Hãy kiểm tra HTML response hoặc DOM sau khi render để xác nhận:

- Thẻ nằm trong `<head>`.
- Mỗi locale có đủ alternate.
- URL tuyệt đối và chính xác.
- Không có URL preview/staging.
- Không có alternate trỏ đến trang 404 hoặc redirect.

## 7. Khi nào nên chọn XML sitemap?

XML sitemap phù hợp với website có nhiều URL và nhiều phiên bản locale, đặc biệt khi dữ liệu trang được quản lý tập trung trong catalog, CMS hoặc hệ thống xuất bản.

### Trường hợp phù hợp

- Website ecommerce có hàng nghìn hoặc hàng triệu URL.
- Nhiều locale được tạo tự động từ hệ thống nội dung.
- Template HTML khó thay đổi hoặc có nhiều hệ thống frontend.
- Đội SEO muốn quản lý alternate trong pipeline sitemap.
- Có quy trình kiểm tra XML và triển khai sitemap định kỳ.

### Ưu điểm

- Quản lý tập trung thay vì chèn nhiều thẻ vào mỗi trang.
- Dễ sinh từ bảng mapping locale.
- Có thể tách sitemap theo nhóm nội dung hoặc locale.
- Hỗ trợ quan hệ alternate giữa các domain.
- Không làm tăng số thẻ trong `<head>` của từng trang.

### Hạn chế

- File XML có thể lớn khi mỗi URL phải lặp lại toàn bộ danh sách alternate.
- Pipeline cần bảo đảm mỗi `<url>` có cùng bộ alternate.
- Lỗi namespace hoặc cấu trúc XML có thể làm sitemap không hợp lệ.
- Việc cập nhật nội dung và mapping locale cần đồng bộ với sitemap.

### Quy tắc quan trọng

Mỗi URL phiên bản cần có một phần tử `<url>` riêng với `<loc>` là URL đó. Trong phần tử đó, khai báo tất cả alternate bằng `<xhtml:link>`, bao gồm chính URL hiện tại. Bộ alternate lặp lại trên mỗi `<url>` trong cùng nhóm nội dung.

## 8. Ví dụ XML sitemap có hreflang

Giả sử cùng một bài hướng dẫn có ba phiên bản tiếng Anh, tiếng Đức và tiếng Đức cho Thụy Sĩ.

### Cấu trúc sitemap

```xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>https://www.example.com/en/guide/setup/</loc>
    <xhtml:link rel="alternate" hreflang="en"
                href="https://www.example.com/en/guide/setup/" />
    <xhtml:link rel="alternate" hreflang="de"
                href="https://www.example.de/de/anleitung/setup/" />
    <xhtml:link rel="alternate" hreflang="de-CH"
                href="https://www.example.ch/de/anleitung/setup/" />
  </url>

  <url>
    <loc>https://www.example.de/de/anleitung/setup/</loc>
    <xhtml:link rel="alternate" hreflang="en"
                href="https://www.example.com/en/guide/setup/" />
    <xhtml:link rel="alternate" hreflang="de"
                href="https://www.example.de/de/anleitung/setup/" />
    <xhtml:link rel="alternate" hreflang="de-CH"
                href="https://www.example.ch/de/anleitung/setup/" />
  </url>

  <url>
    <loc>https://www.example.ch/de/anleitung/setup/</loc>
    <xhtml:link rel="alternate" hreflang="en"
                href="https://www.example.com/en/guide/setup/" />
    <xhtml:link rel="alternate" hreflang="de"
                href="https://www.example.de/de/anleitung/setup/" />
    <xhtml:link rel="alternate" hreflang="de-CH"
                href="https://www.example.ch/de/anleitung/setup/" />
  </url>
</urlset>
```

Ví dụ trên dùng domain giả định. Mỗi URL có một `<url>` riêng và cùng ba alternate. Nếu có `x-default`, thêm cùng một phần tử `xhtml:link` cho `x-default` trong cả ba mục `<url>`.

### Vì sao phải lặp alternate trong từng mục?

Google cần biết nhóm phiên bản cho từng URL. Nếu chỉ khai báo danh sách alternate một lần ở mục đầu tiên, các URL còn lại không có bộ quan hệ tương ứng theo cấu trúc sitemap mà Google yêu cầu.

### Namespace XHTML

Phần tử `<xhtml:link>` yêu cầu khai báo namespace:

```xml
xmlns:xhtml="http://www.w3.org/1999/xhtml"
```

Thiếu namespace có thể khiến XML parser không nhận diện đúng phần tử alternate.

### Lưu ý về giới hạn sitemap

Các phần tử `xhtml:link` con không tính vào giới hạn số URL của sitemap theo tài liệu Google. Tuy nhiên, chúng vẫn làm tăng dung lượng file. Website lớn nên chia sitemap theo nhóm nội dung hoặc locale và dùng sitemap index khi cần, đồng thời tuân thủ giới hạn chung về số URL và dung lượng file sitemap.

### Mã hóa XML

Nếu URL có query parameter chứa ký tự `&`, phải escape thành `&amp;` trong XML. Không tự escape hai lần hoặc để ký tự đặc biệt làm hỏng cấu trúc tài liệu.

Ví dụ:

```xml
<loc>https://www.example.com/search/?q=coffee&amp;region=us</loc>
```

### Nơi đặt và gửi sitemap

Sitemap cần được đặt ở vị trí phù hợp với phạm vi URL mà nó quản lý và được gửi/khai báo theo quy trình sitemap của website. Nếu có nhiều sitemap, dùng sitemap index để quản lý tập trung. Việc gửi sitemap không bảo đảm mọi URL sẽ được index; các trang vẫn cần crawl được, trả nội dung hợp lệ và có giá trị.

## 9. Khi nào nên chọn HTTP Link header?

HTTP `Link` header cho phép server gửi quan hệ alternate trong response header. Đây là lựa chọn đặc biệt quan trọng với các tài nguyên không có HTML head.

### Tài nguyên phù hợp

- PDF.
- Tài liệu kỹ thuật tải về.
- File catalog hoặc tài liệu có nhiều bản dịch.
- Một số tài nguyên non-HTML khác mà server có thể trả header.

Google cũng hỗ trợ HTTP header cho HTML, nhưng nếu website đã kiểm soát tốt `<head>` thì HTML tags thường dễ nhìn và kiểm tra hơn. Với PDF, HTTP header là phương thức phù hợp vì không thể chèn thẻ `<link>` vào `<head>` của file PDF.

### Ưu điểm

- Có thể khai báo alternate cho PDF và tài nguyên non-HTML.
- Không cần thay đổi nội dung file PDF.
- Có thể quản lý tại web server, application layer hoặc CDN.
- Dùng cùng nguyên tắc self-reference và reciprocal như hai phương thức khác.

### Hạn chế

- Cần quyền cấu hình response header.
- CDN, reverse proxy hoặc cache có thể loại bỏ hoặc sửa header.
- Khó kiểm tra hơn HTML nếu không quen đọc HTTP response.
- Header dài khi một tài liệu có nhiều phiên bản locale.

### Header phải xuất hiện trong response của tài nguyên

Với PDF, `Link` header phải được trả về trong HTTP response của file PDF khi được yêu cầu bằng GET. Không phải chỉ đặt header trên trang HTML giới thiệu file, cũng không phải thêm dòng chữ vào nội dung PDF.

### Cùng bộ header trên mọi phiên bản

Mỗi phiên bản PDF cần trả cùng bộ alternate, bao gồm URL của chính PDF hiện tại. Nếu file tiếng Anh liệt kê bản tiếng Đức nhưng file tiếng Đức không khai báo ngược lại bản tiếng Anh, quan hệ không đầy đủ.

## 10. Ví dụ HTTP Link header cho ba bản PDF

Giả sử tài liệu hướng dẫn có ba phiên bản:

| Locale | PDF URL |
|---|---|
| `en` | `https://docs.example.com/en/manual.pdf` |
| `de-CH` | `https://docs.example.com/de-ch/handbuch.pdf` |
| `de` | `https://docs.example.com/de/handbuch.pdf` |

### Header mẫu

```http
Link: <https://docs.example.com/en/manual.pdf>; rel="alternate"; hreflang="en",
      <https://docs.example.com/de-ch/handbuch.pdf>; rel="alternate"; hreflang="de-CH",
      <https://docs.example.com/de/handbuch.pdf>; rel="alternate"; hreflang="de"
```

Đây là một danh sách link-value trong header `Link`. URL nằm trong dấu `< >`; mỗi mục có `rel="alternate"` và `hreflang` tương ứng.

Các dòng xuống hàng trong ví dụ chỉ để dễ đọc. Khi triển khai, server cần phát ra giá trị header `Link` hợp lệ theo cú pháp HTTP; không chèn ký tự xuống dòng tùy ý vào giữa một header field.

### Response của PDF tiếng Anh

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Link: <https://docs.example.com/en/manual.pdf>; rel="alternate"; hreflang="en",
      <https://docs.example.com/de-ch/handbuch.pdf>; rel="alternate"; hreflang="de-CH",
      <https://docs.example.com/de/handbuch.pdf>; rel="alternate"; hreflang="de"
```

### Response của PDF tiếng Đức Thụy Sĩ

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Link: <https://docs.example.com/en/manual.pdf>; rel="alternate"; hreflang="en",
      <https://docs.example.com/de-ch/handbuch.pdf>; rel="alternate"; hreflang="de-CH",
      <https://docs.example.com/de/handbuch.pdf>; rel="alternate"; hreflang="de"
```

### Response của PDF tiếng Đức chung

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Link: <https://docs.example.com/en/manual.pdf>; rel="alternate"; hreflang="en",
      <https://docs.example.com/de-ch/handbuch.pdf>; rel="alternate"; hreflang="de-CH",
      <https://docs.example.com/de/handbuch.pdf>; rel="alternate"; hreflang="de"
```

Ba response có cùng bộ `Link` header. Nếu có URL fallback, thêm `x-default` vào cả ba response.

### Header có x-default

```http
Link: <https://docs.example.com/en/manual.pdf>; rel="alternate"; hreflang="en",
      <https://docs.example.com/de-ch/handbuch.pdf>; rel="alternate"; hreflang="de-CH",
      <https://docs.example.com/de/handbuch.pdf>; rel="alternate"; hreflang="de",
      <https://docs.example.com/choose-language/manual/>; rel="alternate"; hreflang="x-default"
```

Nếu `x-default` trỏ đến trang HTML chọn ngôn ngữ, hãy xác định rõ mục đích fallback và bảo đảm người dùng có thể chọn đúng tài liệu PDF. Các phiên bản PDF vẫn cần tự khai báo và khai báo lẫn nhau.

### Không nhầm PDF với trang HTML tải PDF

Nếu website có trang HTML mô tả tài liệu và một file PDF đính kèm, đó là hai nhóm tài nguyên khác nhau:

- Các trang HTML mô tả tài liệu có thể dùng HTML tags hoặc sitemap.
- Các file PDF tương ứng có thể dùng HTTP Link header.

Không khai báo trang HTML tiếng Đức là alternate của file PDF tiếng Anh chỉ vì chúng cùng nói về một chủ đề. Alternate cần là phiên bản tương ứng của cùng loại tài nguyên hoặc nội dung.

## 11. Chọn phương thức theo quy mô và kiến trúc website

Không có phương thức nào luôn tốt nhất. Hãy chọn theo cách website quản lý locale và loại tài nguyên.

### Website nhỏ, ít locale

Nếu CMS đã có trường locale và có thể render `<head>`, dùng HTML tags thường dễ triển khai. Người phát triển có thể kiểm tra ngay trên từng trang.

### Ecommerce lớn, nhiều SKU và locale

Nếu dữ liệu sản phẩm và URL được quản lý trong catalog, sitemap có thể phù hợp hơn. Một pipeline có thể lấy mapping SKU/locale và sinh alternate cho từng nhóm sản phẩm.

### Website tài liệu kỹ thuật có PDF

Nếu mỗi tài liệu có nhiều bản dịch PDF và không có trang HTML riêng cho nội dung, dùng HTTP Link header. Có thể cấu hình tại server hoặc CDN để mỗi PDF trả bộ alternate giống nhau.

### Website dùng nhiều hệ thống CMS

Nếu blog, ecommerce và help center dùng các nền tảng khác nhau, cần chọn một nguồn mapping locale đáng tin cậy. Mỗi hệ thống có thể triển khai bằng phương thức khác nhau, nhưng dữ liệu quan hệ phải nhất quán.

### Bảng chọn nhanh

| Tình huống | Phương thức thường phù hợp | Lý do |
|---|---|---|
| CMS có template head và vài locale | HTML tags | Triển khai trực tiếp trên trang. |
| Catalog có hàng trăm nghìn URL | XML sitemap | Sinh tập trung từ dữ liệu locale. |
| PDF có bản dịch theo ngôn ngữ | HTTP Link header | PDF không có HTML head. |
| HTML và PDF cùng tồn tại | HTML/sitemap cho HTML; header cho PDF | Mỗi loại tài nguyên dùng cách phù hợp. |
| Nhiều nền tảng nhưng có locale mapping trung tâm | Chọn theo từng hệ thống | Giảm lệch dữ liệu và đơn giản hóa vận hành. |

## 12. Phối hợp hreflang với canonical

`hreflang` và `rel="canonical"` giải quyết hai vấn đề khác nhau:

- `hreflang` mô tả các phiên bản ngôn ngữ/khu vực tương ứng.
- `canonical` gợi ý URL đại diện cho nội dung trùng lặp hoặc rất tương tự.

Không dùng một cơ chế thay thế cho cơ chế còn lại.

### Phiên bản dịch khác ngôn ngữ

Nếu trang tiếng Anh và tiếng Đức có nội dung chính được dịch tương ứng, thông thường mỗi phiên bản nên có canonical trỏ về URL chuẩn của chính phiên bản đó và `hreflang` liên kết các phiên bản với nhau.

Ví dụ:

```html
<!-- Trang tiếng Anh -->
<link rel="canonical" href="https://www.example.com/en/product-a/" />
<link rel="alternate" hreflang="en" href="https://www.example.com/en/product-a/" />
<link rel="alternate" hreflang="de" href="https://www.example.com/de/produkt-a/" />

<!-- Trang tiếng Đức -->
<link rel="canonical" href="https://www.example.com/de/produkt-a/" />
<link rel="alternate" hreflang="en" href="https://www.example.com/en/product-a/" />
<link rel="alternate" hreflang="de" href="https://www.example.com/de/produkt-a/" />
```

Không canonical bản dịch tiếng Đức về trang tiếng Anh nếu muốn phiên bản tiếng Đức được xem xét độc lập trong Search.

### Biến thể khu vực cùng ngôn ngữ và nội dung gần trùng

Ví dụ hai trang tiếng Anh cho Mỹ và Anh có phần nội dung chính gần giống nhau, chỉ khác một số chi tiết khu vực. Google khuyến nghị dùng canonicalization cùng `hreflang` để giúp hiểu URL khu vực nào nên hiển thị. Cần chọn canonical cùng ngôn ngữ hoặc phiên bản thay thế phù hợp nhất theo nội dung; không mặc định mọi trường hợp đều phải canonical về trang gốc toàn cầu.

### Không để canonical mâu thuẫn với alternate

Kiểm tra rằng URL được khai báo trong `hreflang` không bị canonical sang một URL khác không phù hợp. Nếu alternate trỏ đến URL A nhưng A canonical sang URL B, redirect hoặc không thể index, Google có thể không dùng quan hệ như dự kiến.

### Không dùng noindex để thay canonical

Nếu mục tiêu là hợp nhất các URL trùng lặp, dùng canonical hoặc redirect theo tình huống. `noindex` loại trang khỏi Search và không phải cách thay thế để chỉ định URL đại diện.

## 13. Kết hợp hreflang với sitemap, robots và khả năng crawl

Dù khai báo bằng phương thức nào, Google vẫn cần truy cập được các URL và hiểu nội dung.

### URL alternate cần trả response hợp lệ

Kiểm tra các URL:

- Trả `200 OK` khi là trang đang hoạt động.
- Không redirect qua nhiều bước.
- Không trả `404`, `410` hoặc lỗi server.
- Không bị chặn crawl ngoài ý muốn.
- Không có `noindex` nếu muốn xuất hiện trong Search.
- Có nội dung locale đúng với annotation.

### Robots.txt

Không chặn URL locale trong `robots.txt` nếu Google cần crawl để xem nội dung và các tín hiệu trang. Một URL bị chặn có thể khiến Google không đọc được HTML hoặc xác minh quan hệ alternate.

### Sitemap URL và hreflang

Nếu dùng XML sitemap, chỉ đưa các URL chuẩn, hoạt động và phù hợp vào danh sách. Không đưa URL preview, staging, redirect hoặc trang lỗi vào bộ alternate.

### Internal links

Người dùng cần có đường chuyển giữa các phiên bản ngôn ngữ/khu vực. Có thể dùng bộ chọn ngôn ngữ, liên kết locale trong điều hướng hoặc liên kết trong nội dung. `hreflang` là annotation cho công cụ tìm kiếm, không thay thế điều hướng hữu ích cho người dùng.

### Không tự động chuyển hướng theo IP hoặc ngôn ngữ trình duyệt

Google khuyến nghị dùng URL riêng cho từng phiên bản và tránh tự động chuyển hướng người dùng/crawler dựa trên IP hoặc ngôn ngữ suy đoán theo cách ngăn họ truy cập các phiên bản khác. Hãy cung cấp bộ chọn locale rõ ràng và cho phép người dùng đổi lựa chọn.

## 14. Một bộ locale hoàn chỉnh cho HTML, sitemap và PDF

Một website có thể có cả trang sản phẩm và tài liệu hướng dẫn PDF cho cùng sản phẩm. Cần quản lý hai nhóm mapping riêng.

### Nhóm trang sản phẩm HTML

| Locale | Trang sản phẩm |
|---|---|
| `en-US` | `https://us.example.com/products/a/` |
| `en-GB` | `https://uk.example.com/products/a/` |
| `de-DE` | `https://de.example.com/produkte/a/` |

Có thể khai báo nhóm này bằng HTML tags hoặc XML sitemap. Nếu chọn sitemap, mỗi URL trong nhóm cần có một entry và lặp lại cùng danh sách alternate.

### Nhóm tài liệu PDF

| Locale | PDF |
|---|---|
| `en-US` | `https://docs.example.com/us/product-a/manual.pdf` |
| `en-GB` | `https://docs.example.com/uk/product-a/manual.pdf` |
| `de-DE` | `https://docs.example.com/de/produkt-a/handbuch.pdf` |

Nhóm PDF có thể dùng HTTP Link header. Header phải được trả trong response của từng file PDF và chứa cả ba URL.

### Không trộn URL giữa hai nhóm

Trang sản phẩm HTML không phải phiên bản ngôn ngữ của file PDF. Nếu mỗi locale có cả trang HTML và PDF, hãy tạo hai nhóm alternate độc lập:

- HTML product page ↔ HTML product page.
- PDF manual ↔ PDF manual.

Người dùng có thể đi từ trang sản phẩm đến tài liệu, nhưng điều đó không làm hai loại tài nguyên trở thành alternate của nhau.

## 15. Tổ chức dữ liệu locale để sinh annotation tự động

Ở website lớn, cách an toàn là lưu quan hệ locale trong một nguồn dữ liệu có cấu trúc thay vì tự ghép URL trong template.

### Một nhóm nội dung có ID ổn định

Ví dụ:

```json
{
  "contentGroupId": "product-a-manual",
  "variants": [
    {
      "locale": "en-US",
      "url": "https://us.example.com/manuals/product-a/"
    },
    {
      "locale": "en-GB",
      "url": "https://uk.example.com/manuals/product-a/"
    },
    {
      "locale": "de-DE",
      "url": "https://de.example.com/anleitungen/produkt-a/"
    }
  ],
  "fallbackUrl": "https://www.example.com/choose-region/"
}
```

Đây là dữ liệu minh họa cho một mapping locale. Hệ thống có thể dùng cùng nguồn để sinh HTML tags, XML sitemap hoặc HTTP headers tùy loại tài nguyên.

### Trường dữ liệu nên quản lý

- ID nhóm nội dung.
- Locale code.
- URL canonical cuối cùng.
- Loại tài nguyên: HTML, PDF hoặc loại khác.
- Trạng thái xuất bản.
- Trạng thái indexability.
- URL fallback nếu có.
- Thời điểm cập nhật mapping.
- Owner chịu trách nhiệm.

### Không sinh alternate cho locale chưa xuất bản

Nếu bản dịch chưa hoàn tất, chưa public hoặc đang ở staging, không đưa URL đó vào bộ alternate công khai. Khi phiên bản được xuất bản và kiểm tra xong, cập nhật mapping và tái sinh annotation.

### Không suy ra URL bằng cách nối prefix

Các locale có thể có slug khác nhau, cấu trúc thư mục khác nhau hoặc domain khác nhau. Dùng URL đã lưu và xác minh thay vì ghép `domain + locale + slug` theo giả định.

## 16. Quy trình triển khai HTML hreflang

1. Xác định nhóm trang có các phiên bản locale tương ứng.
2. Xác nhận từng URL đã xuất bản và trả nội dung đúng.
3. Chuẩn hóa locale code.
4. Tạo danh sách URL tuyệt đối cho tất cả phiên bản.
5. Thêm URL hiện tại vào bộ alternate.
6. Thêm các phiên bản còn lại và `x-default` nếu cần.
7. Render cùng bộ alternate trong `<head>` của từng phiên bản.
8. Kiểm tra HTML response thực tế.
9. Crawl tất cả URL để kiểm tra reciprocal links, canonical và status.
10. Đưa thay đổi lên production và theo dõi lỗi sau triển khai.

### Ví dụ checklist cho một template

- Trang locale `en-US` nhận mapping của `en-US`, `en-GB`, `de-DE`.
- Trang locale `en-GB` nhận đúng cùng mapping.
- Trang locale `de-DE` nhận đúng cùng mapping.
- `href` không dùng URL tương đối.
- Không có link đến trang staging.
- Thẻ nằm trong `<head>`.
- Canonical không trỏ sai locale.

## 17. Quy trình triển khai hreflang trong XML sitemap

1. Xác định nhóm URL theo ID nội dung.
2. Lấy các locale đã xuất bản.
3. Chuẩn hóa URL tuyệt đối và locale code.
4. Tạo một `<url>` cho từng URL phiên bản.
5. Trong mỗi `<url>`, thêm `<loc>` của URL hiện tại.
6. Thêm `xhtml:link` cho tất cả phiên bản, gồm cả chính nó.
7. Lặp lại cùng bộ alternate trên từng `<url>` trong nhóm.
8. Kiểm tra XML well-formed và namespace XHTML.
9. Kiểm tra URL có thể crawl và không redirect.
10. Xuất bản sitemap, cập nhật sitemap index nếu có và gửi theo quy trình quản lý sitemap.

### Kiểm tra tự động

Pipeline nên phát hiện:

- Thiếu `<loc>`.
- Thiếu namespace XHTML.
- Thiếu self-reference.
- Thiếu alternate ở một locale.
- Locale code không hợp lệ.
- URL trùng lặp hoặc sai domain.
- URL alternate không còn tồn tại.
- Bộ alternate khác nhau trong cùng một nhóm.

## 18. Quy trình triển khai HTTP Link header cho PDF

1. Lập danh sách PDF tương ứng theo từng locale.
2. Xác nhận mỗi file đã xuất bản, có URL ổn định và trả `200 OK`.
3. Chuẩn hóa locale code và URL tuyệt đối.
4. Tạo cùng một bộ Link header gồm tất cả PDF, kể cả file hiện tại.
5. Cấu hình header tại server, ứng dụng hoặc CDN.
6. Bảo đảm header được trả trên response GET của từng PDF.
7. Kiểm tra header sau toàn bộ proxy/cache/CDN.
8. Kiểm tra reciprocal: mọi file trong nhóm đều trả cùng bộ alternate.
9. Kiểm tra nội dung file và locale thực tế.
10. Theo dõi khi có bản dịch mới, đổi URL hoặc gỡ tài liệu.

### Ví dụ kiểm tra trên Windows PowerShell

Có thể dùng `curl.exe` để gửi GET, hiển thị response headers và bỏ phần body:

```powershell
curl.exe -sS -D - -o NUL "https://docs.example.com/de/produkt-a/handbuch.pdf"
```

Kiểm tra response có:

- Status phù hợp, thường là `200`.
- `Content-Type: application/pdf`.
- `Link` header có đủ locale.
- URL trong header chính xác và tuyệt đối.

Không chỉ kiểm tra cấu hình tại origin. CDN hoặc reverse proxy có thể sửa, cache hoặc loại header trước khi response đến crawler.

### Header dài

Nếu tài liệu có nhiều locale, header có thể dài. Cần kiểm tra giới hạn header của server, proxy và CDN. Không cắt bớt danh sách khiến một số phiên bản không còn reciprocal. Nếu hệ thống không thể quản lý header ổn định, cân nhắc tổ chức lại việc phân phối tài liệu hoặc tạo trang HTML locale có liên kết đến PDF tương ứng.

## 19. Thêm một locale mới vào nhóm đang hoạt động

Giả sử website đang có `en-US` và `de-DE`, sau đó xuất bản thêm `fr-FR`.

### Các bước cần làm

1. Xuất bản trang hoặc file tiếng Pháp.
2. Xác nhận URL cuối cùng, status, canonical và nội dung.
3. Thêm `fr-FR` vào bộ alternate.
4. Cập nhật annotation trên `en-US`.
5. Cập nhật annotation trên `de-DE`.
6. Đảm bảo `fr-FR` tự khai báo và khai báo lại các phiên bản cũ.
7. Nếu dùng sitemap, cập nhật từng `<url>` trong nhóm.
8. Nếu dùng HTTP header, cập nhật Link header của tất cả file PDF trong nhóm.
9. Crawl lại toàn bộ nhóm để xác nhận reciprocal.
10. Ghi nhận ngày phát hành và owner.

### Không chỉ thêm link trên trang mới

Nếu chỉ trang tiếng Pháp biết đến trang tiếng Anh và Đức nhưng các trang cũ không khai báo tiếng Pháp, quan hệ không đầy đủ. Cần cập nhật cả nhóm.

### Khi chưa thể cập nhật tất cả locale

Google có thể xử lý các cặp alternate đối ứng dù một số ngôn ngữ bị bỏ qua ở một số trang. Tuy nhiên, hãy ưu tiên liên kết hai chiều với phiên bản gốc/chủ đạo và hoàn tất mapping đầy đủ càng sớm càng tốt.

## 20. Gỡ hoặc thay URL của một locale

URL locale có thể bị gỡ vì ngừng bán tại thị trường, thay đổi domain, hợp nhất nội dung hoặc tái cấu trúc website.

### Khi gỡ một phiên bản

- Xác định URL thay thế có tương đương không.
- Cập nhật bộ alternate của tất cả phiên bản còn lại.
- Xóa URL cũ khỏi sitemap nếu đã gỡ hoặc redirect.
- Cập nhật Link header nếu tài nguyên là PDF.
- Cập nhật internal links và bộ chọn locale.
- Không để các trang còn lại tiếp tục khai báo URL đã 404.

### Khi đổi domain hoặc đường dẫn

1. Thiết lập redirect phù hợp từ URL cũ sang URL mới nếu di chuyển vĩnh viễn.
2. Cập nhật mapping locale sang URL mới cuối cùng.
3. Cập nhật canonical.
4. Cập nhật hreflang trên tất cả phiên bản liên quan.
5. Cập nhật sitemap hoặc HTTP headers.
6. Kiểm tra redirect chain và reciprocal links.

### Không giữ URL cũ trong alternate chỉ vì redirect vẫn hoạt động

Alternate nên trỏ đến URL chuẩn cuối cùng của phiên bản locale. Trỏ đến URL redirect làm tăng bước crawl và có thể gây tín hiệu không nhất quán.

## 21. Kiểm tra và chẩn đoán lỗi hreflang

Kiểm tra cần bao gồm cả cấu trúc annotation và tình trạng thực tế của các URL.

### Kiểm tra HTML

- Xem HTML source hoặc response.
- Xác nhận thẻ nằm trong `<head>`.
- Đếm số alternate và kiểm tra self-reference.
- Kiểm tra URL tuyệt đối.
- Kiểm tra locale code.
- So sánh bộ thẻ giữa các phiên bản.

### Kiểm tra sitemap

- XML có well-formed không?
- Có namespace XHTML không?
- Mỗi URL có `<loc>` riêng không?
- Mỗi `<url>` có toàn bộ alternate không?
- Bộ alternate có nhất quán không?
- Có URL redirect, 404, noindex hoặc staging không?

### Kiểm tra HTTP Link header

- Gửi GET trực tiếp đến từng file.
- Kiểm tra header trong response cuối cùng.
- Xác nhận mọi file trả cùng danh sách alternate.
- Kiểm tra dấu `< >`, `rel="alternate"` và `hreflang`.
- Kiểm tra header qua CDN và cache.

### Kiểm tra reciprocity

Với mỗi cặp A → B, kiểm tra B → A. Với nhóm nhiều locale, mỗi trang cần liệt kê cùng bộ phiên bản theo cấu hình đã chọn.

### Kiểm tra canonical và indexability

URL alternate cần có khả năng được crawl và phù hợp để index. Kiểm tra canonical, robots meta, robots.txt, redirect và response status. Một trang được khai báo trong `hreflang` nhưng canonical sang trang khác không phù hợp có thể làm Google khó sử dụng annotation.

### Kiểm tra ngôn ngữ nội dung

Đảm bảo nội dung chính thực sự ở ngôn ngữ được khai báo. Không chỉ đổi navigation/footer rồi gắn mã ngôn ngữ khác nếu phần nội dung chính vẫn không đáp ứng người dùng locale đó.

## 22. Ma trận lỗi và cách khắc phục

| Lỗi | Hậu quả có thể xảy ra | Cách khắc phục |
|---|---|---|
| Thiếu self-reference | Bộ alternate không đầy đủ | Thêm URL hiện tại vào danh sách. |
| Thiếu reciprocal | Google có thể bỏ qua quan hệ | Cập nhật cả hai chiều trên mọi phiên bản. |
| Chỉ trang gốc khai báo locale | Trang mới không xác nhận quan hệ | Thêm bộ alternate tương ứng trên trang mới. |
| URL tương đối | Không đúng định dạng yêu cầu | Dùng URL tuyệt đối gồm `https://` và hostname. |
| Sai mã vùng/ngôn ngữ | Annotation có thể bị bỏ qua | Dùng mã ngôn ngữ và vùng được hỗ trợ. |
| Dùng `UK` thay `GB` | Mã vùng không hợp lệ theo quy ước | Dùng `en-GB`. |
| Dùng mã quốc gia đứng riêng | Không xác định ngôn ngữ | Dùng mã ngôn ngữ trước, ví dụ `fr-CA`. |
| Thiếu namespace XHTML trong sitemap | XML extension không được nhận diện đúng | Thêm namespace `xmlns:xhtml`. |
| Sitemap chỉ liệt kê alternate một lần | Các URL còn lại thiếu mapping | Lặp cùng bộ `xhtml:link` trong từng `<url>`. |
| Link header chỉ có trên một PDF | Thiếu quan hệ hai chiều | Trả cùng header trên mọi PDF locale. |
| CDN loại bỏ Link header | Crawler không nhận được annotation | Cấu hình lại và kiểm tra response public. |
| Alternate trỏ đến redirect | Tăng bước crawl, tín hiệu không nhất quán | Trỏ đến URL đích cuối cùng. |
| Alternate trỏ đến 404/noindex | Phiên bản không thể phục vụ Search | Sửa URL hoặc gỡ khỏi nhóm alternate. |
| Trang tiếng Đức canonical về tiếng Anh | Có thể làm mất tín hiệu locale mong muốn | Xem lại canonical theo ngôn ngữ/khu vực. |
| Nhóm các trang không tương ứng | Người dùng có thể nhận sai phiên bản | Chỉ liên kết các trang cùng nội dung/tác vụ. |
| Bộ alternate khác nhau giữa locale | Quan hệ không nhất quán | Sinh từ một nguồn mapping trung tâm. |
| Dùng `x-default` như mã tiếng Anh | Sai mục đích fallback | Dùng `en` cho tiếng Anh chung; `x-default` cho locale chưa khớp. |
| Chỉ thêm `lang` vào HTML | Không thay thế hreflang | Dùng `hreflang` để khai báo phiên bản locale. |
| Dùng cả ba cách cho cùng URL mà không kiểm soát | Tăng nguy cơ mâu thuẫn | Chọn một phương thức chính cho mỗi nhóm tài nguyên. |

## 23. Hreflang cho PDF và tài liệu không phải HTML

PDF là trường hợp quan trọng vì file không có cấu trúc HTML `<head>`. Nếu tài liệu được xuất bản bằng nhiều ngôn ngữ, người dùng và Google cần nhận biết các bản tương ứng.

### Xác định đúng nhóm PDF

Ví dụ bộ tài liệu cài đặt máy A:

- `manual-en.pdf`: hướng dẫn tiếng Anh.
- `manual-de.pdf`: hướng dẫn tiếng Đức.
- `manual-fr.pdf`: hướng dẫn tiếng Pháp.

Các file cần cùng nói về một model, phiên bản hoặc phạm vi tài liệu. Nếu tài liệu tiếng Đức là hướng dẫn cho model B còn tiếng Anh dành cho model A, không nên khai báo chúng là alternate chỉ vì cùng tên dòng sản phẩm.

### Mỗi PDF trả Link header

Từng file PDF phải trả cùng danh sách alternate. Kiểm tra bằng GET và xác nhận header đi qua hệ thống phân phối công khai.

### PDF có thể được liên kết từ trang HTML

Trang HTML có thể có liên kết tải PDF theo locale. Điều này hữu ích cho người dùng nhưng không thay thế HTTP header trên PDF nếu muốn khai báo phiên bản PDF với Google.

### Nếu không kiểm soát được header

Nếu nền tảng lưu trữ không cho phép cấu hình HTTP headers, cân nhắc:

- Đưa tài liệu vào hệ thống phân phối có thể cấu hình header.
- Tạo trang HTML locale làm tài nguyên chính và liên kết đến PDF phù hợp.
- Dùng một kiến trúc xuất bản tài liệu có mapping locale tập trung.

Không thêm dòng `hreflang` vào nội dung PDF và kỳ vọng Google đọc nó như thẻ HTML.

### Tài liệu không có bản dịch

Nếu chỉ có một PDF và không có phiên bản tương ứng, không cần tạo nhóm alternate giả. Có thể cung cấp trang HTML mô tả tài liệu bằng nhiều ngôn ngữ, nhưng cần phân biệt trang HTML đó với file PDF gốc.

## 24. Hreflang cho HTML và PDF trong cùng một website

Khi website có nội dung HTML và tài liệu tải về, hãy lập bản đồ tài nguyên riêng.

### Ví dụ cấu trúc

```text
Product page group
  en-US HTML product page
  en-GB HTML product page
  de-DE HTML product page

Manual PDF group
  en-US manual PDF
  en-GB manual PDF
  de-DE manual PDF
```

Nhóm trang HTML có thể khai báo bằng thẻ HTML hoặc sitemap. Nhóm PDF dùng HTTP Link header. Không đưa URL HTML vào bộ alternate PDF hoặc ngược lại.

### Tách mapping theo loại tài nguyên

Mỗi nhóm nên có ID riêng, ví dụ:

- `product-a-page`.
- `product-a-manual-pdf`.
- `product-a-warranty-pdf`.

Điều này tránh việc một trang sản phẩm trỏ nhầm đến PDF bảo hành hoặc tài liệu của model khác.

### Kiểm tra quan hệ nội dung

Đảm bảo:

- Bản dịch đúng sản phẩm và model.
- Phiên bản khu vực có thông tin phù hợp.
- Tài liệu không bị lỗi thời.
- URL cuối cùng truy cập được.
- Người dùng có thể tải đúng file.

## 25. Quy trình vận hành khi website có nhiều locale

### Bước 1: Lập inventory

Liệt kê URL theo nhóm nội dung, locale, loại tài nguyên và trạng thái xuất bản.

### Bước 2: Xác nhận quan hệ tương ứng

Đối chiếu sản phẩm, bài viết, tài liệu và intent. Không ghép các trang chỉ dựa vào slug giống nhau.

### Bước 3: Chuẩn hóa locale code

Dùng bảng mã được hỗ trợ, kiểm tra ngôn ngữ, vùng và script nếu có.

### Bước 4: Chọn phương thức

Chọn HTML tags, sitemap hoặc HTTP header theo loại tài nguyên và khả năng kỹ thuật. Có thể phối hợp giữa các nhóm tài nguyên khác nhau.

### Bước 5: Sinh annotation từ nguồn dữ liệu chuẩn

Dùng một mapping locale duy nhất để tránh mỗi hệ thống tạo một danh sách khác nhau.

### Bước 6: Kiểm tra self-reference và reciprocal

Xác nhận mọi phiên bản liệt kê chính nó và các alternate cần thiết; mỗi URL đều có thể truy cập.

### Bước 7: Kiểm tra canonical, status và robots

Loại bỏ URL redirect, lỗi, noindex hoặc bị chặn ngoài ý muốn khỏi bộ alternate.

### Bước 8: Kiểm tra trên môi trường public

Với HTML, kiểm tra response và `<head>`. Với sitemap, tải XML. Với PDF, gửi GET và đọc `Link` header sau CDN.

### Bước 9: Triển khai và theo dõi

Ghi lại ngày triển khai, số URL, số nhóm locale và kết quả validation. Theo dõi lỗi crawl/index hoặc URL locale bất thường.

### Bước 10: Cập nhật khi có thay đổi

Thêm locale, gỡ locale, đổi domain, đổi slug hoặc thay tài liệu đều cần cập nhật toàn bộ nhóm liên quan.

### Sơ đồ quy trình

```mermaid
flowchart TD
    A[Lập inventory URL theo locale và loại tài nguyên] --> B[Xác nhận các trang/file thực sự tương ứng]
    B --> C[Chuẩn hóa mã ngôn ngữ và vùng]
    C --> D{Loại tài nguyên?}
    D -->|HTML| E{Quản lý bằng cách nào?}
    E -->|Template| F[Thêm link hreflang trong head]
    E -->|Pipeline sitemap| G[Sinh xhtml:link trong XML sitemap]
    D -->|PDF/non-HTML| H[Cấu hình HTTP Link header]
    F --> I[Kiểm tra self-reference và reciprocal]
    G --> I
    H --> I
    I --> J[Kiểm tra status, canonical, robots và URL cuối]
    J --> K{Validation đạt?}
    K -->|Không| L[Sửa mapping hoặc response]
    L --> I
    K -->|Có| M[Triển khai và theo dõi]
    M --> N[Cập nhật khi thêm, gỡ hoặc đổi locale]
```

## 26. Ví dụ thực hành: website bán thiết bị có trang HTML và manual PDF

### Bối cảnh giả định

Một doanh nghiệp bán thiết bị gia dụng tại Mỹ, Anh và Đức. Website có ba phiên bản trang sản phẩm và ba bản PDF hướng dẫn sử dụng. Các trang HTML hiện được quản lý bởi CMS; PDF được lưu trên CDN.

| Tài nguyên | Locale | URL |
|---|---|---|
| Product HTML | `en-US` | `https://us.example.com/products/air-a/` |
| Product HTML | `en-GB` | `https://uk.example.com/products/air-a/` |
| Product HTML | `de-DE` | `https://de.example.com/produkte/air-a/` |
| Manual PDF | `en-US` | `https://docs.example.com/us/air-a/manual.pdf` |
| Manual PDF | `en-GB` | `https://docs.example.com/uk/air-a/manual.pdf` |
| Manual PDF | `de-DE` | `https://docs.example.com/de/air-a/handbuch.pdf` |

Các trang HTML có giá, đơn vị đo và chính sách địa phương khác nhau. Các PDF là bản dịch của cùng một tài liệu cho model Air A. Website muốn thêm một trang chọn locale làm fallback.

### Nhiệm vụ

1. Chọn phương thức khai báo phù hợp cho nhóm Product HTML.
2. Chọn phương thức khai báo phù hợp cho nhóm Manual PDF.
3. Tạo bộ locale gồm `en-US`, `en-GB`, `de-DE` và `x-default`.
4. Viết ví dụ HTML tags cho trang sản phẩm Mỹ.
5. Viết một mục XML sitemap cho trang sản phẩm và mô tả cách lặp cho hai URL còn lại.
6. Viết HTTP Link header cho PDF và xác định header cần trả trên những file nào.
7. Giải thích vì sao không trộn Product HTML với Manual PDF trong cùng một nhóm alternate.
8. Xác định canonical phù hợp cho từng phiên bản sản phẩm.
9. Lập danh sách kiểm tra sau CDN để xác minh header PDF.
10. Nêu các lỗi có thể xảy ra khi thêm locale `fr-FR` sau này.

### Sản phẩm cần nộp

- Bảng mapping locale theo từng loại tài nguyên.
- Bộ HTML hreflang.
- XML sitemap có namespace XHTML.
- HTTP Link header cho PDF.
- Quy tắc canonical và x-default.
- Checklist validation và kế hoạch cập nhật locale.

### Gợi ý tự đối chiếu

Product HTML có thể dùng HTML tags vì CMS kiểm soát `<head>`, hoặc sitemap nếu đội ngũ muốn quản lý tập trung. Manual PDF nên dùng HTTP Link header vì file không có HTML head và CDN có thể cấu hình response. Mỗi nhóm chỉ liên kết các phiên bản cùng loại tài nguyên. Cả ba URL HTML phải có cùng bộ alternate; cả ba PDF phải trả cùng bộ Link header. Mỗi trang locale cần canonical phù hợp với phiên bản của nó; không canonical tất cả về tiếng Anh nếu muốn các bản dịch được xem xét riêng. Khi thêm `fr-FR`, phải cập nhật bộ alternate của tất cả trang HTML và toàn bộ PDF tương ứng.

## 27. Những sai lầm thường gặp

- **Chỉ khai báo từ trang gốc:** các phiên bản còn lại không xác nhận quan hệ. Thêm cùng bộ alternate trên từng phiên bản.
- **Thiếu self-reference:** mỗi trang không liệt kê chính nó. Thêm URL hiện tại vào danh sách.
- **Thiếu reciprocal:** A trỏ B nhưng B không trỏ A. Kiểm tra hai chiều.
- **Dùng URL tương đối:** annotation không đáp ứng yêu cầu URL đầy đủ. Dùng URL tuyệt đối.
- **Dùng sai locale code:** ví dụ dùng `en-UK` hoặc chỉ `UK`. Dùng mã ngôn ngữ và vùng hợp lệ.
- **Nhầm `en` với `x-default`:** một mã là ngôn ngữ chung, một mã là fallback không khớp. Dùng đúng mục tiêu.
- **Đặt HTML link ngoài `<head>`:** Google có thể không đọc đúng annotation. Đặt trong head hợp lệ.
- **Sitemap thiếu namespace XHTML:** parser không nhận đúng phần tử. Khai báo namespace.
- **Chỉ lặp alternate ở một `<url>`:** các URL khác thiếu mapping. Lặp bộ link trong từng mục.
- **PDF chỉ có header trên một phiên bản:** thiếu quan hệ đối ứng. Trả cùng header trên mọi file.
- **Chỉ kiểm tra header tại origin:** CDN có thể loại bỏ. Kiểm tra response public sau proxy/CDN.
- **Đưa trang HTML và PDF vào cùng nhóm:** hai loại tài nguyên không phải alternate của nhau. Tạo mapping riêng.
- **Alternate trỏ đến URL redirect:** gây thêm bước crawl và tín hiệu không nhất quán. Dùng URL cuối cùng.
- **Alternate trỏ đến trang lỗi hoặc noindex:** phiên bản không thể phục vụ Search như dự kiến. Sửa hoặc gỡ khỏi nhóm.
- **Canonical mọi locale về ngôn ngữ mặc định:** có thể khiến phiên bản địa phương không được xem xét riêng. Phối hợp canonical và hreflang đúng ngôn ngữ.
- **Khai báo các trang không tương ứng:** người dùng có thể được dẫn đến nội dung không liên quan. Chỉ nhóm trang cùng nội dung/tác vụ.
- **Dùng hreflang để ép xếp hạng ở quốc gia:** đây là annotation locale, không phải bảo đảm xếp hạng. Nội dung và khả năng phục vụ vẫn quan trọng.
- **Dùng HTML `lang` thay hreflang:** hai thuộc tính có mục đích khác nhau. Dùng hreflang để khai báo alternate.
- **Triển khai cả ba phương thức cho cùng URL mà không có lý do:** tăng nguy cơ sai lệch. Chọn một phương thức chính cho từng nhóm tài nguyên.
- **Không cập nhật khi thêm locale:** phiên bản mới không được các trang cũ tham chiếu. Cập nhật toàn bộ nhóm.
- **Không xóa locale đã ngừng hoạt động:** bộ alternate còn URL 404 hoặc redirect. Gỡ khỏi mọi annotation và sitemap.
- **Tự động chuyển hướng theo IP:** có thể ngăn người dùng/crawler truy cập phiên bản khác. Dùng URL locale riêng và bộ chọn rõ ràng.

## 28. Checklist chọn phương thức và kiểm tra hreflang

### Trước khi triển khai

- [ ] Đã xác định các URL thực sự là phiên bản tương ứng.
- [ ] Đã phân loại tài nguyên HTML, PDF hoặc non-HTML.
- [ ] Đã xác định locale code hợp lệ.
- [ ] Đã có URL tuyệt đối và URL cuối cùng.
- [ ] Đã chọn một phương thức chính cho từng nhóm tài nguyên.
- [ ] Đã xác định có cần `x-default` hay không.
- [ ] Đã kiểm tra nội dung và trạng thái xuất bản của từng phiên bản.

### HTML tags

- [ ] Thẻ nằm trong `<head>`.
- [ ] Có self-reference.
- [ ] Có đầy đủ alternate cần thiết.
- [ ] Bộ thẻ giống nhau trên mọi phiên bản.
- [ ] URL dùng HTTPS/hostname đầy đủ.
- [ ] Không có URL staging, redirect hoặc lỗi.

### XML sitemap

- [ ] Có namespace XHTML.
- [ ] Mỗi URL có một `<url>` và `<loc>` riêng.
- [ ] Mỗi `<url>` có đầy đủ `xhtml:link`.
- [ ] Có self-reference.
- [ ] Bộ alternate lặp nhất quán.
- [ ] XML hợp lệ và URL đã được kiểm tra.
- [ ] Sitemap/index được cập nhật sau khi locale thay đổi.

### HTTP Link header

- [ ] Header có `rel="alternate"` và `hreflang`.
- [ ] URL nằm trong dấu `< >` và là URL tuyệt đối.
- [ ] Có self-reference và mọi phiên bản cần thiết.
- [ ] Mọi PDF locale trả cùng bộ header.
- [ ] GET response thực tế có header.
- [ ] CDN/proxy không loại bỏ hoặc sửa header.
- [ ] `Content-Type` phản ánh đúng loại file.

### Kiểm tra chung

- [ ] Reciprocal links đầy đủ.
- [ ] Canonical phù hợp với locale.
- [ ] URL không bị chặn crawl hoặc noindex ngoài ý muốn.
- [ ] Nội dung thực sự khớp locale.
- [ ] Internal links và bộ chọn locale hoạt động.
- [ ] Có quy trình cập nhật khi thêm/gỡ/đổi URL.

## 29. Tự kiểm tra kiến thức

1. `hreflang` giúp Google hiểu điều gì về các phiên bản locale?
2. Vì sao `hreflang` không thay thế việc bản địa hóa nội dung?
3. Ba phương thức HTML, sitemap và HTTP headers có khác nhau về cách Google xử lý không?
4. Khi nào nên chọn HTML tags?
5. Vì sao XML sitemap phù hợp với website có nhiều URL và locale?
6. Vì sao HTTP Link header phù hợp với PDF?
7. Mỗi phiên bản cần khai báo những URL nào?
8. Reciprocal links có ý nghĩa gì và điều gì có thể xảy ra nếu thiếu?
9. URL alternate cần có định dạng ra sao?
10. `en-GB` khác `en` và `x-default` như thế nào?
11. Vì sao không dùng `UK` làm mã vùng trong `en-UK`?
12. XML sitemap cần namespace nào cho phần tử `xhtml:link`?
13. Vì sao mỗi `<url>` cần lặp lại toàn bộ bộ alternate?
14. HTTP Link header của các phiên bản PDF cần giống nhau ở điểm nào?
15. Làm thế nào kiểm tra header sau CDN?
16. `hreflang` và canonical giải quyết hai vấn đề nào khác nhau?
17. Vì sao không nên canonical mọi bản dịch về trang ngôn ngữ gốc?
18. Khi thêm một locale mới, những phiên bản nào cần được cập nhật?
19. Vì sao trang HTML và PDF cần hai nhóm alternate riêng?
20. Những lỗi nào cần có trong quy trình validation tự động?

Người học đạt yêu cầu khi có thể chọn đúng phương thức cho HTML/PDF, tạo bộ alternate đầy đủ và đối ứng, giải thích cách phối hợp với canonical và kiểm tra được response thực tế của từng loại tài nguyên.

## 30. Nguyên tắc áp dụng vào website đa ngôn ngữ

Hãy xác định các trang hoặc file thực sự là phiên bản tương ứng trước khi khai báo `hreflang`. Chuẩn hóa locale code, dùng URL tuyệt đối, thêm self-reference và bảo đảm liên kết hai chiều. Dùng `x-default` khi cần một trang fallback cho người dùng không khớp với locale đã hỗ trợ.

Chọn HTML tags khi CMS kiểm soát tốt `<head>`; chọn XML sitemap khi cần quản lý tập trung nhiều URL/locale; chọn HTTP `Link` header cho PDF và tài nguyên non-HTML. Các phương thức tương đương từ góc nhìn Google, vì vậy không lặp cả ba cho cùng một URL nếu không có lý do. Có thể phối hợp phương thức giữa các nhóm tài nguyên, ví dụ sitemap cho trang sản phẩm và HTTP header cho manual PDF.

Phối hợp `hreflang` với canonical, status, robots và sitemap. Mỗi phiên bản cần có URL hoạt động, nội dung đúng locale và canonical phù hợp. Khi thêm, gỡ hoặc đổi URL locale, cập nhật toàn bộ nhóm liên quan. Kiểm tra HTML source, XML sitemap và HTTP GET response sau CDN để xác nhận dữ liệu công khai đúng như cấu hình.

## 31. Tài liệu tham khảo

- Google Search Central, [Tell Google about localized versions of your page](https://developers.google.com/search/docs/specialty/international/localized-versions): ba phương thức HTML, HTTP headers, sitemap; nguyên tắc self-reference, reciprocal, URL tuyệt đối, mã locale và `x-default`.
- Google Search Central, [Managing multi-regional and multilingual sites](https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites): cấu trúc URL locale, cách Google xử lý nội dung đa ngôn ngữ và các lưu ý về điều hướng/chuyển hướng.
- Google Search Central, [What is URL canonicalization](https://developers.google.com/search/docs/crawling-indexing/canonicalization): canonicalization và quan hệ giữa phiên bản ngôn ngữ/khu vực.
- Google Search Central, [How to specify a canonical URL with rel="canonical" and other methods](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): canonical và cách phối hợp với `hreflang`.
- IETF, [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288): cú pháp HTTP `Link` header và tham số `hreflang`.
- Sitemaps.org, [Sitemaps XML format](https://www.sitemaps.org/protocol.html): cấu trúc XML sitemap cơ bản.
