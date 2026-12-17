# Phân biệt canonical khai báo với URL chuẩn được máy tìm kiếm lựa chọn

Một trang web có thể truy cập qua nhiều URL khác nhau dù nội dung gần như giống nhau. Ví dụ, cùng một trang sản phẩm có thể xuất hiện ở phiên bản HTTP và HTTPS, có hoặc không có `www`, có dấu gạch chéo cuối, hoặc có thêm tham số theo dõi và sắp xếp. Nếu không quản lý, công cụ tìm kiếm phải tự xác định URL nào đại diện cho nội dung đó.

Website có thể đề xuất URL ưu tiên bằng `rel="canonical"`. Đây là **canonical khai báo** (user-declared canonical). Công cụ tìm kiếm sau khi thu thập và đánh giá các tín hiệu có thể chọn một URL đại diện của riêng mình. Đây là **canonical được máy tìm kiếm lựa chọn** (Google-selected canonical). Hai URL này có thể trùng nhau hoặc khác nhau.

Điểm quan trọng là `rel="canonical"` là tín hiệu mạnh để đề xuất URL chuẩn, nhưng không phải lệnh bắt buộc Google phải tuân theo trong mọi trường hợp. Google có thể chọn URL khác nếu các tín hiệu trên website mâu thuẫn, trang đích không phù hợp hoặc nội dung cho thấy một URL khác mới là phiên bản đại diện tốt hơn.

Bài học này giải thích sự khác nhau giữa hai khái niệm, các tín hiệu ảnh hưởng đến lựa chọn canonical, cách kiểm tra trong Search Console và quy trình xử lý khi canonical Google chọn không khớp với canonical website khai báo.

## 1. Canonicalization là gì?

Canonicalization (chuẩn hóa URL) là quá trình xác định một URL đại diện cho một nội dung khi nội dung đó có thể được truy cập qua nhiều URL trùng lặp hoặc rất tương tự. Mục tiêu là giúp công cụ tìm kiếm hiểu URL nào nên được xem là phiên bản chính trong một nhóm URL.

Ví dụ, các URL sau có thể cùng hiển thị một trang danh mục:

```text
https://www.example.com/may-loc-nuoc/
https://example.com/may-loc-nuoc/
http://www.example.com/may-loc-nuoc/
https://www.example.com/may-loc-nuoc
https://www.example.com/may-loc-nuoc/?utm_source=email
```

Nếu nội dung tương đương, website nên thống nhất phiên bản URL ưu tiên. Nếu không, crawler có thể gặp nhiều địa chỉ cho cùng nội dung, còn tín hiệu liên kết, báo cáo và khả năng quản trị bị phân tán.

### 1.1. Canonical URL

Canonical URL là URL được xem là đại diện cho một nhóm trang trùng lặp hoặc gần trùng lặp. Ví dụ, doanh nghiệp có thể muốn URL HTTPS không có tham số theo dõi là URL chuẩn của trang sản phẩm.

Canonical không phải là cách viết lại URL trên thanh địa chỉ của người dùng. Người dùng vẫn có thể truy cập URL biến thể; canonical chủ yếu cung cấp tín hiệu cho công cụ tìm kiếm về phiên bản đại diện.

### 1.2. Vì sao cần chọn một URL đại diện?

- Hạn chế nhiều URL cạnh tranh hoặc phân tán tín hiệu cho cùng nội dung.
- Giúp công cụ tìm kiếm xác định phiên bản nên ưu tiên trong kết quả.
- Làm báo cáo hiệu suất và phân tích URL nhất quán hơn.
- Giảm sự nhầm lẫn do tham số, hostname, giao thức hoặc đường dẫn khác nhau.
- Hỗ trợ quản lý sitemap, internal links và chuyển đổi URL khi thiết kế lại website.

Canonicalization không bảo đảm trang được index hoặc xếp hạng. Trang canonical vẫn cần truy cập được, có nội dung phù hợp và đáp ứng các điều kiện lập chỉ mục khác.

## 2. Phân biệt canonical khai báo và canonical được Google lựa chọn

Hai khái niệm này mô tả hai phía khác nhau của quá trình.

| Tiêu chí | Canonical khai báo (user-declared) | Canonical được Google lựa chọn (Google-selected) |
|---|---|---|
| Ai xác định? | Website thông qua HTML hoặc HTTP header | Hệ thống Google sau khi đánh giá các tín hiệu |
| Nguồn dữ liệu | `rel="canonical"` trong HTML hoặc header `Link` | Kết quả xử lý và lựa chọn canonical của Google |
| Ý nghĩa | URL mà website muốn đề xuất làm phiên bản đại diện | URL mà Google quyết định xem là đại diện trong nhóm |
| Có bắt buộc phải giống nhau? | Không | Có thể khác canonical khai báo |
| Có thể kiểm tra ở đâu? | Xem HTML/header hoặc công cụ crawl | URL Inspection trong Search Console và báo cáo lập chỉ mục phù hợp |
| Khi không khớp | Cần kiểm tra tín hiệu và cấu hình | Google có thể đã chọn URL khác dựa trên đánh giá của mình |

### 2.1. Ví dụ hai giá trị trùng nhau

Website khai báo:

```html
<link rel="canonical" href="https://www.example.com/san-pham/may-loc-a100/">
```

Google sau khi xử lý cũng chọn:

```text
https://www.example.com/san-pham/may-loc-a100/
```

Đây là trạng thái mong muốn khi URL website khai báo là phiên bản phù hợp và các tín hiệu khác nhất quán.

### 2.2. Ví dụ hai giá trị khác nhau

Website khai báo URL có tham số là canonical:

```html
<link rel="canonical" href="https://www.example.com/san-pham/may-loc-a100/?sort=price">
```

Nhưng Google chọn URL sạch:

```text
https://www.example.com/san-pham/may-loc-a100/
```

Điều này có thể xảy ra nếu URL sạch có nội dung tương đương và được hỗ trợ bởi redirect, internal links hoặc sitemap. Trong ví dụ này, lựa chọn của Google có thể hợp lý hơn mong muốn khai báo của website. Cần sửa canonical khai báo để thống nhất với URL sạch nếu đó thực sự là URL mong muốn.

### 2.3. Canonical được chọn không phải lúc nào cũng là URL đang kiểm tra

Khi kiểm tra một URL biến thể, Search Console có thể cho biết Google xem URL khác là canonical. Điều đó không nhất thiết có nghĩa URL đang kiểm tra bị lỗi. Nếu URL đó là bản sao có chủ đích, việc Google chọn URL đại diện khác có thể là kết quả đúng.

Ngược lại, nếu Google chọn một URL không mong muốn, chẳng hạn trang sản phẩm khác hoặc phiên bản ngôn ngữ khác, cần điều tra vì sao các tín hiệu cho thấy URL kia phù hợp hơn.

## 3. Website khai báo canonical bằng cách nào?

Có hai cách phổ biến để khai báo canonical: phần tử link trong HTML và HTTP response header.

### 3.1. Dùng thẻ rel="canonical" trong HTML

Đặt phần tử canonical trong phần `<head>` của trang:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Máy lọc nước A100</title>
  <link
    rel="canonical"
    href="https://www.example.com/san-pham/may-loc-a100/"
  >
</head>
<body>
  <h1>Máy lọc nước A100</h1>
</body>
</html>
```

Nên dùng URL tuyệt đối gồm giao thức và hostname để giảm sự mơ hồ. URL phải là phiên bản website thực sự muốn chọn.

### 3.2. Dùng HTTP Link header

Với tài nguyên không phải HTML như PDF, website có thể khai báo canonical qua HTTP response header:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Link: <https://www.example.com/tai-lieu/huong-dan-may-a100/>; rel="canonical"
```

Header này có thể dùng khi không thể đặt thẻ HTML bên trong tài nguyên. Cần bảo đảm header được gửi nhất quán và URL đích phù hợp.

### 3.3. Mỗi trang nên có một canonical rõ ràng

Thực hành dễ quản trị là chỉ có một khai báo canonical nhất quán trong phản hồi cuối cùng. Nhiều canonical khác nhau trong HTML, HTTP header, template hoặc JavaScript có thể tạo tín hiệu mâu thuẫn.

Kiểm tra:

- CMS có tự sinh canonical hay không.
- Plugin SEO có thêm một canonical khác hay không.
- Template có hard-code canonical ở cấp layout không.
- JavaScript có thay đổi canonical sau khi tải trang không.
- CDN hoặc máy chủ có thêm HTTP Link header khác không.

Không nên dựa vào việc Google sẽ tự chọn một trong nhiều canonical mâu thuẫn. Hãy sửa nguồn tạo tín hiệu để chỉ còn một đề xuất đúng.

### 3.4. Canonical tự tham chiếu

Một trang không có bản sao vẫn có thể khai báo canonical trỏ về chính URL chuẩn của nó (self-referencing canonical). Cách làm này giúp thể hiện rõ phiên bản ưu tiên và hỗ trợ nhất quán khi trang có thể được truy cập qua các tham số hoặc biến thể.

Ví dụ:

```html
<link rel="canonical" href="https://www.example.com/huong-dan/thay-loi-loc/">
```

Canonical tự tham chiếu không phải yêu cầu bắt buộc trong mọi tình huống, nhưng thường hữu ích cho hệ thống CMS và website lớn.

## 4. Những tín hiệu Google có thể dùng để chọn canonical

Google xem xét nhiều tín hiệu để xác định URL đại diện. Không có một công thức công khai đơn giản cho mọi trường hợp, và website không thể ép buộc kết quả chỉ bằng một khai báo.

### 4.1. Redirect

Redirect vĩnh viễn từ URL cũ sang URL mới là tín hiệu rõ ràng rằng địa chỉ cũ đã được thay thế. Nếu website luôn chuyển HTTP sang HTTPS hoặc non-www sang www, redirect hỗ trợ việc thống nhất URL.

Ví dụ:

```text
http://example.com/san-pham/a100/
    301 → https://www.example.com/san-pham/a100/
```

Nếu redirect, canonical và internal links đều hướng đến cùng một URL, các tín hiệu sẽ nhất quán hơn.

### 4.2. rel="canonical"

Canonical do website khai báo là tín hiệu quan trọng về URL mà chủ website muốn xem là phiên bản chính. Tuy nhiên, Google có thể chọn URL khác nếu các tín hiệu khác hoặc nội dung không ủng hộ khai báo.

### 4.3. Internal links

Các liên kết nội bộ nên trỏ đến URL chuẩn. Nếu menu, breadcrumb, bài viết và module sản phẩm liên tục liên kết đến URL có tham số hoặc phiên bản khác, website đang gửi tín hiệu không nhất quán.

Hãy rà soát:

- Menu và breadcrumb.
- Liên kết trong nội dung.
- Danh sách sản phẩm và module gợi ý.
- Phân trang và bộ lọc.
- Liên kết từ sitemap HTML hoặc trang điều hướng.

### 4.4. XML sitemap

Sitemap nên chứa URL chuẩn mà website muốn công cụ tìm kiếm khám phá. Nếu sitemap chứa URL biến thể trong khi canonical trỏ đến URL khác, tín hiệu trở nên thiếu nhất quán.

Sitemap là tín hiệu hỗ trợ discovery và canonicalization, không phải lệnh bắt buộc Google index mọi URL được liệt kê. Chỉ đưa URL chuẩn, truy cập được và phù hợp với chính sách index vào sitemap.

### 4.5. HTTPS và phiên bản hostname

Nếu cùng nội dung tồn tại ở HTTP/HTTPS hoặc www/non-www, website nên chọn một phiên bản nhất quán. Redirect, canonical, sitemap và internal links cần hướng về cùng hostname/giao thức.

Không nên để canonical trỏ HTTPS trong khi internal links và sitemap liên tục dùng HTTP, hoặc để hai hostname đều phục vụ nội dung giống nhau mà không có chính sách chuẩn hóa.

### 4.6. Mức độ tương đồng của nội dung

Canonical phù hợp nhất khi các URL chứa nội dung trùng lặp hoặc rất tương tự. Nếu hai trang phục vụ ý định khác nhau, canonical chéo có thể khiến Google không chọn URL mà website mong muốn.

Ví dụ, trang sản phẩm và trang hướng dẫn sử dụng sản phẩm có thể cùng nhắc đến model A100 nhưng không phải bản sao. Không nên canonical trang hướng dẫn về trang sản phẩm chỉ vì chúng cùng nói về một sản phẩm.

### 4.7. Không có thứ tự tín hiệu cố định cho mọi trường hợp

Redirect và canonical thường là những tín hiệu rõ ràng, trong khi sitemap hỗ trợ xác định URL muốn khám phá. Tuy nhiên, không nên xem đây là bảng điểm cứng hoặc giả định một tín hiệu luôn thắng mọi tín hiệu khác. Nội dung, khả năng truy cập, cấu trúc URL và các chỉ thị kỹ thuật đều có thể ảnh hưởng đến kết quả.

## 5. Vì sao Google chọn canonical khác với website khai báo?

Khi hai giá trị không khớp, cần xem xét các nguyên nhân thay vì lập tức kết luận Google mắc lỗi.

### 5.1. Các tín hiệu canonical mâu thuẫn

Ví dụ:

- Canonical trong HTML trỏ đến URL A.
- Sitemap liệt kê URL B.
- Internal links chủ yếu trỏ đến URL C.
- URL A lại redirect đến URL D.

Trong trường hợp này, website đang gửi nhiều thông điệp khác nhau. Hãy thống nhất tất cả tín hiệu về URL đại diện dự kiến.

### 5.2. Canonical đích không truy cập được hoặc không phù hợp

Google có thể không chọn URL khai báo nếu URL đích:

- Trả `404`, `5xx` hoặc redirect sang URL khác.
- Bị chặn crawl khiến nội dung không thể được đánh giá.
- Có `noindex` hoặc chỉ thị không phù hợp với mục tiêu index.
- Không tồn tại hoặc có nội dung khác đáng kể.
- Không phải phiên bản tốt nhất để đại diện cho nhóm trang.

Canonical target nên là URL cuối cùng, trả trạng thái thành công, có thể crawl và phù hợp với nội dung cần đại diện.

### 5.3. Nội dung không đủ giống nhau

Nếu trang nguồn và URL canonical đích khác nhau nhiều về sản phẩm, ngôn ngữ, nội dung hoặc ý định tìm kiếm, Google có thể chọn URL khác hoặc không chấp nhận gộp như mong muốn.

Canonical không nên được dùng để gom các trang chỉ có liên quan về chủ đề nhưng phục vụ nhiệm vụ khác nhau.

### 5.4. URL biến thể được liên kết và khai báo rộng rãi hơn

Nếu phần lớn internal links, sitemap hoặc backlink trỏ đến URL biến thể, còn canonical chỉ xuất hiện trong một template, tín hiệu tổng thể có thể không rõ. Hãy cập nhật nguồn tạo liên kết và dữ liệu URL, không chỉ chỉnh một thẻ canonical.

### 5.5. Canonical được tạo khác nhau theo thiết bị hoặc request

Template, JavaScript, CDN hoặc cache có thể trả canonical khác nhau tùy user-agent, cookie, locale hoặc thời điểm. Cần kiểm tra HTML gốc và response header, sau đó so sánh với DOM sau render.

Nếu người dùng nhận canonical A nhưng crawler nhận canonical B, hoặc phiên bản cache cũ vẫn còn, hệ thống có thể chọn URL ngoài dự kiến.

### 5.6. Google chưa xử lý phiên bản mới

Sau khi sửa canonical, Google cần crawl lại URL và xử lý tín hiệu mới. URL Inspection có thể hiển thị dữ liệu lần crawl trước đó; kết quả không nhất thiết cập nhật ngay khi website triển khai thay đổi.

Không nên thay canonical liên tục chỉ vì báo cáo chưa cập nhật. Hãy xác minh cấu hình hiện tại, bảo đảm các tín hiệu nhất quán và cho crawler thời gian xử lý.

## 6. Canonical không phải redirect, noindex hay robots.txt

Các cơ chế này có mục đích khác nhau và không nên dùng thay thế lẫn nhau.

| Cơ chế | Tác dụng chính | Người dùng có được chuyển URL không? | Crawler có thể đọc nội dung URL không? |
|---|---|---|---|
| Canonical | Gợi ý URL đại diện trong nhóm trùng lặp/tương tự | Có thể truy cập URL gốc như bình thường | Có, nếu URL không bị chặn |
| Redirect 301/308 | Chuyển vĩnh viễn sang URL mới | Có, trình duyệt được chuyển đến đích | Crawler nhận tín hiệu chuyển URL |
| `noindex` | Yêu cầu không đưa URL vào chỉ mục | Không tự chuyển URL | Cần truy cập để đọc chỉ thị |
| robots.txt `Disallow` | Hạn chế crawler yêu cầu URL | Không ảnh hưởng trực tiếp đến người dùng | Bot tuân thủ không fetch URL bị chặn |
| 404/410 | Báo tài nguyên không tồn tại/đã bị gỡ | Không tự chuyển URL | Crawler nhận mã trạng thái lỗi |

### 6.1. Khi nào dùng canonical?

Dùng khi nhiều URL chứa nội dung trùng lặp hoặc rất tương tự, nhưng website vẫn cần các URL đó hoạt động cho người dùng. Ví dụ, URL có tham số theo dõi hoặc sắp xếp có thể canonical về URL sạch nếu nội dung tương đương.

### 6.2. Khi nào dùng redirect?

Dùng khi URL cũ đã được thay thế và không cần tiếp tục phục vụ riêng. Redirect phù hợp khi đổi domain, HTTPS, cấu trúc URL hoặc hợp nhất trang có nội dung tương đương.

### 6.3. Khi nào dùng noindex?

Dùng khi trang vẫn cần truy cập được nhưng không muốn xuất hiện trong kết quả tìm kiếm. Noindex không phải tín hiệu chọn URL đại diện cho nhóm bản sao. Nếu mục tiêu là hợp nhất tín hiệu giữa các bản sao, canonical thường phù hợp hơn.

Không nên vừa canonical một URL sang trang A vừa đặt `noindex` trên URL đó như một cách gửi hai chỉ thị khác nhau. Hãy xác định mục tiêu chính và cấu hình nhất quán.

### 6.4. Khi nào dùng robots.txt?

Dùng để hạn chế crawler truy cập một đường dẫn hoặc nhóm URL, chẳng hạn một số không gian tham số không cần crawl. Robots.txt không cho crawler biết URL nào là canonical và không bảo đảm URL bị chặn sẽ biến mất khỏi chỉ mục.

Nếu cần bot đọc canonical hoặc noindex trong trang, không được chặn URL đó bằng robots.txt.

## 7. Cách xử lý các tình huống canonical thường gặp

### 7.1. URL có tham số theo dõi

URL:

```text
https://www.example.com/may-loc-nuoc/?utm_source=email
```

Nếu nội dung giống URL sạch, canonical nên trỏ về:

```text
https://www.example.com/may-loc-nuoc/
```

Đồng thời, không gắn tham số theo dõi vào liên kết nội bộ nếu không cần. Giữ nguyên cơ chế đo campaign ở nơi phù hợp.

### 7.2. URL sắp xếp danh mục

Các URL:

```text
/may-loc-nuoc/?sort=price-asc
/may-loc-nuoc/?sort=popular
```

Nếu chúng chỉ đổi thứ tự của cùng tập sản phẩm, canonical về danh mục sạch có thể phù hợp. Nếu tham số tạo một nhóm sản phẩm khác có nhu cầu tìm kiếm riêng và nội dung độc lập, cần đánh giá như landing page riêng.

### 7.3. URL lọc sản phẩm

Không canonical tất cả URL lọc về danh mục gốc một cách máy móc. Một landing page “Máy lọc nước RO” có thể có nội dung và ý định riêng so với danh mục tổng “Máy lọc nước”. Ngược lại, tổ hợp lọc màu, giá và thứ tự sắp xếp ngẫu nhiên thường không cần trở thành URL canonical riêng.

Hãy phân loại:

- Landing page lọc được nghiên cứu và có giá trị: URL sạch, nội dung riêng, self-canonical.
- Bộ lọc giao diện gần trùng lặp: canonical về URL đại diện phù hợp hoặc kiểm soát cách tạo URL.
- Tổ hợp không có kết quả: không tạo landing page indexable và xử lý theo logic ứng dụng.

### 7.4. Trang phân trang

Các trang phân trang thường chứa những nhóm mục khác nhau. Không nên mặc định canonical trang 2, 3, 4 về trang 1 nếu mỗi trang có nội dung riêng và cần được khám phá.

Thực hành phổ biến là để mỗi trang phân trang có URL ổn định và canonical tự tham chiếu, đồng thời cung cấp liên kết phân trang crawlable. Cần đánh giá theo loại nội dung và cách website tổ chức danh sách.

### 7.5. Phiên bản HTTP/HTTPS và www/non-www

Chọn một phiên bản chính, ví dụ HTTPS và www. Dùng redirect vĩnh viễn từ các phiên bản khác, canonical trỏ đến URL cuối cùng và cập nhật sitemap/internal links để dùng cùng phiên bản.

Không nên chỉ đặt canonical mà vẫn để các phiên bản phụ hoạt động độc lập và được liên kết rộng rãi nếu có thể chuẩn hóa bằng redirect.

### 7.6. Nội dung đa ngôn ngữ

Các phiên bản ngôn ngữ thường không phải bản sao cần gộp nếu chúng phục vụ người dùng và thị trường khác nhau. Mỗi phiên bản nên có canonical phù hợp với URL của chính ngôn ngữ đó, đồng thời dùng `hreflang` để khai báo quan hệ giữa các phiên bản khi cần.

Ví dụ:

```html
<!-- Trang tiếng Việt -->
<link rel="canonical" href="https://www.example.com/vi/may-loc-nuoc/">
<link rel="alternate" hreflang="vi" href="https://www.example.com/vi/may-loc-nuoc/">
<link rel="alternate" hreflang="en" href="https://www.example.com/en/water-purifiers/">
```

Không canonical tất cả ngôn ngữ về một phiên bản tiếng Việt hoặc tiếng Anh nếu mỗi trang là nội dung được bản địa hóa riêng và cần phục vụ tìm kiếm tại thị trường tương ứng.

### 7.7. Nội dung được đăng lại trên website khác

Nếu nội dung được syndicate (đăng lại) trên một website đối tác, hai bên có thể phối hợp khai báo canonical về bản gốc khi phù hợp và khi nền tảng hỗ trợ. Tuy nhiên, website đăng lại không phải lúc nào cũng tuân theo khai báo của bên xuất bản. Cách tốt nhất là có thỏa thuận rõ, liên kết về nguồn gốc và bảo đảm trang gốc được xuất bản/khám phá trước nếu đó là mục tiêu.

### 7.8. Tài liệu PDF

Nếu PDF trùng nội dung với một trang HTML, có thể dùng HTTP Link header để khai báo canonical từ PDF về trang HTML tương ứng nếu hệ thống hỗ trợ. Cần bảo đảm URL đích thật sự đại diện cho nội dung trong PDF.

## 8. Kiểm tra canonical trong Google Search Console

Search Console cung cấp thông tin về URL website khai báo và URL Google chọn cho một số URL có thể kiểm tra.

### 8.1. Dùng URL Inspection

Quy trình:

1. Mở Search Console của đúng property.
2. Nhập URL đầy đủ cần kiểm tra.
3. Xem trạng thái lập chỉ mục được báo cáo.
4. Tìm trường “User-declared canonical” (canonical do website khai báo).
5. Tìm trường “Google-selected canonical” (canonical Google lựa chọn) nếu dữ liệu có sẵn.
6. So sánh hai giá trị.
7. Kiểm tra lần crawl gần nhất và các chi tiết phản hồi được cung cấp.

Tên trường hoặc vị trí trong giao diện có thể thay đổi theo phiên bản công cụ. Nếu URL chưa được crawl hoặc dữ liệu chưa có, trường canonical Google chọn có thể chưa xuất hiện.

### 8.2. Cách diễn giải kết quả

| Kết quả | Cách hiểu | Hành động |
|---|---|---|
| User-declared và Google-selected giống nhau | Google chọn đúng URL website đề xuất | Duy trì tín hiệu nhất quán |
| Google chọn URL khác nhưng URL đó là bản sao phù hợp | Có thể là kết quả hợp lý | Kiểm tra lại mục tiêu; điều chỉnh canonical khai báo nếu cần |
| Google chọn URL khác ngoài dự kiến | Có thể có tín hiệu mâu thuẫn hoặc nội dung không đủ giống | Audit canonical, redirect, links, sitemap và nội dung |
| Chưa có Google-selected canonical | Google có thể chưa xử lý hoặc chưa có dữ liệu đủ | Kiểm tra crawl/indexability và chờ lần crawl phù hợp |
| URL bị loại do noindex/robots/404 | Vấn đề không chỉ nằm ở canonical | Xử lý trạng thái truy cập hoặc chỉ thị trước |

### 8.3. URL Inspection không thay thế crawl audit

URL Inspection giúp kiểm tra một URL cụ thể. Với website lớn, cần crawl theo mẫu hoặc toàn bộ phạm vi phù hợp để phát hiện:

- Canonical thiếu hoặc trùng.
- Canonical trỏ đến URL lỗi hoặc redirect.
- Nhiều canonical khác nhau trên cùng trang.
- Canonical không khớp sitemap và internal links.
- Canonical thay đổi giữa HTML gốc và DOM sau render.
- Các nhóm URL tham số có chính sách không nhất quán.

Kết hợp Search Console với crawl audit và log máy chủ để hiểu cả tín hiệu do website gửi lẫn cách Google truy cập URL.

## 9. Quy trình xử lý khi canonical khai báo và canonical Google chọn không khớp

Không nên đổi thẻ canonical một cách ngẫu nhiên. Hãy kiểm tra từ URL đích, nội dung và các tín hiệu xung quanh.

### Bước 1: Xác định URL mong muốn

Ghi rõ URL nào doanh nghiệp muốn làm phiên bản đại diện và vì sao. Kiểm tra URL đó có thực sự là nội dung chính, có ổn định và đáp ứng cùng ý định không.

### Bước 2: Kiểm tra URL canonical đích

- Trả `200 OK` hay redirect?
- Có bị robots.txt chặn không?
- Có `noindex` hoặc header loại khỏi index không?
- Nội dung có tương đương trang nguồn không?
- Có canonical tự tham chiếu hoặc canonical khác không?
- URL có đúng hostname, HTTPS và dấu gạch chéo không?

### Bước 3: Kiểm tra tín hiệu trên trang nguồn

- Canonical trong HTML gốc.
- Canonical trong HTTP header nếu có.
- Canonical sau khi JavaScript render.
- Redirect từ URL nguồn.
- Các chỉ thị robots.
- Nội dung thực tế và các biến thể.

### Bước 4: Kiểm tra tín hiệu toàn website

- Internal links có trỏ đến URL chuẩn không?
- Sitemap có liệt kê đúng URL không?
- Các phiên bản HTTP/HTTPS, www/non-www có được chuẩn hóa không?
- Các URL tham số có được xử lý nhất quán không?
- Hreflang có tham chiếu đúng các URL canonical không?
- Có backlink hoặc nguồn bên ngoài dẫn đến phiên bản khác không?

### Bước 5: Chọn hành động phù hợp

- Sửa canonical để trỏ đến URL chuẩn mong muốn.
- Cập nhật redirect nếu URL cũ đã được thay thế.
- Sửa internal links và sitemap.
- Hợp nhất nội dung nếu các trang trùng lặp nhưng khác biệt không cần thiết.
- Tách trang nếu chúng phục vụ ý định khác nhau và cần tồn tại độc lập.
- Chuẩn hóa tham số và template để ngăn phát sinh biến thể mới.

### Bước 6: Kiểm tra sau triển khai

- Crawl lại URL nguồn và URL đích.
- Kiểm tra response status, canonical và robots.
- Xác nhận sitemap/internal links đã nhất quán.
- Dùng URL Inspection sau khi Google crawl lại.
- Ghi nhận kết quả và theo dõi thay đổi trong báo cáo index.

```mermaid
flowchart TD
    A[Phát hiện canonical Google chọn khác khai báo] --> B[Xác định URL chuẩn mong muốn]
    B --> C[Kiểm tra URL đích: status, robots, nội dung]
    C --> D[Kiểm tra canonical HTML/header/render]
    D --> E[Kiểm tra redirect, internal links, sitemap, hreflang]
    E --> F{Các tín hiệu có nhất quán?}
    F -- Không --> G[Sửa tín hiệu và chuẩn hóa URL]
    F -- Có --> H[Đánh giá mức tương đồng và mục tiêu trang]
    H --> I{Trang nguồn có cần tồn tại riêng?}
    I -- Không --> J[Hợp nhất hoặc redirect phù hợp]
    I -- Có --> K[Tách nội dung và self-canonical]
    G --> L[Crawl và kiểm tra lại]
    J --> L
    K --> L
    L --> M[Theo dõi Google-selected canonical]
```

## 10. Ví dụ thực hành: canonical của trang sản phẩm có tham số

Một website thương mại điện tử có trang sản phẩm:

```text
https://www.example.com/san-pham/may-loc-a100/
```

Người dùng có thể truy cập thêm các biến thể:

```text
https://www.example.com/san-pham/may-loc-a100/?utm_source=email
https://www.example.com/san-pham/may-loc-a100/?variant=white
https://www.example.com/san-pham/may-loc-a100/?sort=popular
```

Nhóm SEO muốn URL không có tham số làm canonical cho trang sản phẩm.

### 10.1. Kiểm tra ý nghĩa từng tham số

| URL/Tham số | Nội dung thay đổi | Quyết định ban đầu |
|---|---|---|
| `utm_source=email` | Chỉ phục vụ attribution | Canonical về URL sạch |
| `sort=popular` | Chỉ thay đổi cách sắp xếp nếu trang là danh sách | Canonical về URL danh mục sạch khi nội dung tương đương |
| `variant=white` | Có thể thay đổi màu, SKU, ảnh, giá hoặc tồn kho | Cần đánh giá biến thể có phải trang độc lập hay chỉ trạng thái sản phẩm |

Không nên tự động canonical mọi tham số về URL gốc nếu một biến thể thực sự có nội dung, mã sản phẩm hoặc ý định tìm kiếm riêng.

### 10.2. Kiểm tra tín hiệu hiện tại

Giả sử website đang có:

- Canonical trên trang tham số trỏ về URL sạch.
- Sitemap chỉ liệt kê URL sạch.
- Một số module nội bộ vẫn liên kết đến URL có `utm_source`.
- URL có tham số variant được canonical về URL sạch dù nội dung và SKU thay đổi đáng kể.
- Google-selected canonical của URL variant đôi khi là URL sạch, đôi khi là URL biến thể khác.

Nhóm cần tách tham số theo chức năng, không dùng một quy tắc cho tất cả.

### 10.3. Chuẩn hóa

1. Loại tham số theo dõi khỏi liên kết nội bộ.
2. Giữ canonical về URL sạch cho tham số chỉ theo dõi hoặc chỉ thay đổi cách trình bày.
3. Đánh giá biến thể màu theo dữ liệu sản phẩm, nội dung, nhu cầu và cấu trúc URL.
4. Nếu biến thể không cần URL độc lập, giữ trạng thái trong trang sản phẩm và canonical về URL đại diện.
5. Nếu biến thể có giá trị tìm kiếm và nội dung đủ khác biệt, cân nhắc URL riêng, nội dung rõ ràng và self-canonical.
6. Cập nhật sitemap, internal links và template.
7. Kiểm tra lại trong Search Console sau khi Google crawl các URL.

### 10.4. Kết quả mong đợi

Website khai báo canonical nhất quán với URL thực sự đại diện; các URL biến thể được phân loại theo chức năng; internal links và sitemap dùng URL chuẩn; Google có đủ tín hiệu để chọn URL mong muốn. Không đặt mục tiêu bắt buộc Google phải chọn một URL trong mọi trường hợp, vì quyết định cuối cùng vẫn thuộc hệ thống tìm kiếm.

## 11. Những sai lầm thường gặp

- **Coi canonical là lệnh:** cho rằng Google bắt buộc phải chọn URL được khai báo.
- **Nhầm hai giá trị:** xem canonical khai báo là bằng chứng Google đã chọn URL đó.
- **Canonical đến trang không tương đương:** gộp các trang chỉ liên quan chủ đề nhưng có ý định khác nhau.
- **Canonical đến URL lỗi hoặc redirect:** chọn đích không ổn định hoặc không phải URL cuối.
- **Nhiều canonical trên một trang:** CMS, plugin, template và JavaScript gửi tín hiệu khác nhau.
- **Sitemap và internal links không nhất quán:** khai báo một URL nhưng các nguồn khác ưu tiên URL khác.
- **Canonical mọi trang phân trang về trang đầu:** bỏ qua nội dung khác nhau giữa các trang.
- **Canonical các phiên bản ngôn ngữ về một ngôn ngữ:** làm mất khả năng phục vụ thị trường địa phương.
- **Dùng canonical thay redirect:** vẫn để URL cũ hoạt động và người dùng không được chuyển đến URL mới dù đó là mục tiêu.
- **Dùng canonical thay noindex:** nhầm tín hiệu chọn phiên bản đại diện với yêu cầu loại URL khỏi index.
- **Chặn robots URL cần đọc canonical:** crawler không thể truy cập để thấy chỉ thị.
- **Đổi canonical liên tục:** không chờ crawl lại hoặc không xác minh nguyên nhân gốc.
- **Chỉ kiểm tra một URL:** bỏ qua các biến thể cùng template và các tín hiệu toàn website.

## 12. Checklist kiểm tra canonical

- [ ] Đã xác định URL chuẩn mong muốn cho từng nhóm nội dung.
- [ ] Canonical khai báo dùng URL tuyệt đối, ổn định và chính xác.
- [ ] URL canonical đích trả `200 OK`, có thể crawl và không bị `noindex` ngoài ý muốn.
- [ ] Canonical không trỏ qua redirect chain hoặc vòng lặp.
- [ ] Mỗi trang chỉ có một canonical nhất quán trong phản hồi cuối.
- [ ] HTML gốc, HTTP header và DOM sau render không mâu thuẫn.
- [ ] Internal links trỏ đến URL chuẩn.
- [ ] Sitemap chứa URL chuẩn cần được khám phá.
- [ ] Redirect, HTTPS và hostname thống nhất với canonical.
- [ ] Trang nguồn và trang đích thực sự trùng lặp hoặc rất tương tự.
- [ ] Trang phân trang và phiên bản ngôn ngữ được xử lý theo nội dung riêng.
- [ ] URL biến thể được phân loại theo ý nghĩa tham số, không áp dụng quy tắc chung máy móc.
- [ ] Đã so sánh User-declared canonical với Google-selected canonical trong URL Inspection khi có dữ liệu.
- [ ] Đã điều tra tín hiệu mâu thuẫn trước khi sửa.
- [ ] Đã crawl và theo dõi lại sau khi triển khai.

## Kết luận

Canonical khai báo là đề xuất của website về URL đại diện; canonical được Google lựa chọn là kết quả hệ thống xác định sau khi đánh giá nội dung và nhiều tín hiệu khác. Hai giá trị có thể khác nhau, và `rel="canonical"` không phải lệnh bắt buộc Google tuân theo. Khi phát hiện không khớp, hãy kiểm tra URL đích, mức độ tương đồng, redirect, internal links, sitemap, robots, hreflang và các canonical được tạo từ HTML/header/render. Chuẩn hóa tất cả tín hiệu về URL mong muốn, chỉ hợp nhất những trang thực sự trùng lặp hoặc rất tương tự, rồi xác minh lại bằng crawl audit và Search Console sau lần crawl mới. Cách làm này giúp website quản lý URL nhất quán và giúp công cụ tìm kiếm hiểu đúng trang nào nên đại diện cho nội dung.
