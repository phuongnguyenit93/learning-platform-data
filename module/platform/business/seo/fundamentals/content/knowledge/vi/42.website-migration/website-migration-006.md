# Cập nhật canonical, hreflang, sitemap và liên kết nội bộ

Khi di chuyển website, thay đổi domain, cấu trúc URL, nền tảng hoặc cách tổ chức phiên bản ngôn ngữ, bốn thành phần cần được cập nhật đồng bộ là canonical, hreflang, sitemap và liên kết nội bộ. Chúng giúp công cụ tìm kiếm hiểu URL nào là phiên bản chuẩn, trang nào phục vụ từng ngôn ngữ/thị trường, URL mới nào cần được khám phá và cách các trang trong website kết nối với nhau.

Nếu chỉ chuyển hướng URL cũ mà không cập nhật các tín hiệu còn lại, website có thể tạo ra một hệ thống mâu thuẫn: sitemap vẫn liệt kê URL cũ, canonical trỏ về domain cũ, hreflang tham chiếu các phiên bản đã redirect và liên kết nội bộ tiếp tục đưa người dùng qua nhiều bước chuyển hướng. Các tín hiệu này làm quá trình xử lý migration khó khăn hơn và có thể kéo dài thời gian công cụ tìm kiếm nhận diện cấu trúc mới.

Trong SEO Fundamentals, mục tiêu của việc cập nhật không phải chỉ làm cho mọi URL mới trả về 200. Cần bảo đảm từng URL đích đúng nội dung, có canonical phù hợp, khai báo phiên bản ngôn ngữ tương ứng, được đưa vào sitemap khi đủ điều kiện lập chỉ mục và được liên kết trực tiếp từ những trang liên quan.

## 1. Xác định loại migration và phạm vi URL

Trước khi thay đổi tín hiệu SEO, xác định chính xác loại migration vì phạm vi cập nhật có thể khác nhau.

| Loại migration | Ví dụ | Những thành phần thường cần cập nhật |
|---|---|---|
| Đổi domain | `old-example.com` sang `new-example.com` | Redirect, canonical, hreflang, sitemap, internal links, Search Console properties |
| Đổi giao thức/host | HTTP sang HTTPS, `www` sang non-`www` | Redirect, canonical, sitemap, internal links, hreflang nếu URL đầy đủ thay đổi |
| Đổi cấu trúc URL | `/blog/abc/` sang `/kien-thuc/abc/` | URL mapping, redirect, canonical, sitemap, internal links, hreflang |
| Đổi CMS hoặc nền tảng | Website cũ sang nền tảng mới | Template canonical, hreflang, sitemap generation, navigation và internal links |
| Tái cấu trúc ngôn ngữ/thị trường | `/en/` sang `/en-gb/`, thêm phiên bản tiếng Việt | Hreflang, canonical, sitemap, URL mapping và internal links |
| Kết hợp nhiều thay đổi | Đổi domain, CMS và cấu trúc locale cùng lúc | Toàn bộ tín hiệu và quy trình kiểm tra cần được quản lý theo từng nhóm URL |

Lập danh sách URL cũ và URL mới theo quan hệ tương ứng. Mỗi URL cũ cần có một quyết định: chuyển hướng đến trang thay thế tương đương, giữ nguyên nếu không thay đổi, hoặc trả 404/410 khi nội dung thực sự bị loại bỏ và không có trang thay thế phù hợp. Không chuyển tất cả URL cũ về trang chủ.

### Tạo URL mapping trước khi triển khai

URL mapping là bảng ánh xạ từ URL cũ sang URL mới. Nên có các trường:

| Trường | Ý nghĩa |
|---|---|
| Old URL | URL đang tồn tại trước migration |
| New URL | URL đích tương ứng sau migration |
| Page type/template | Loại trang để kiểm tra theo nhóm |
| Locale/market | Ngôn ngữ và thị trường của phiên bản |
| Mapping type | Giữ nguyên, redirect, hợp nhất hoặc loại bỏ |
| Expected status | Mã phản hồi dự kiến của URL nguồn và đích |
| Expected canonical | URL chuẩn dự kiến trên trang đích |
| Hreflang cluster | Các phiên bản ngôn ngữ/thị trường tương ứng |
| Sitemap group | Sitemap mới chứa URL nếu đủ điều kiện |
| Validation status | Trạng thái kiểm tra sau migration |

URL mapping phải được tạo từ dữ liệu thực tế như crawl website hiện tại, sitemap, Search Console, analytics, CMS và các trang có backlink/traffic. Chỉ lấy URL từ sitemap có thể bỏ sót trang mồ côi hoặc URL còn giá trị nhưng đã bị loại khỏi sitemap.

## 2. Cập nhật canonical trên website mới

### Canonical có vai trò gì?

Canonical là tín hiệu giúp công cụ tìm kiếm nhận diện URL đại diện khi có nhiều URL chứa nội dung trùng lặp hoặc rất tương tự. Canonical có thể được khai báo bằng thẻ trong HTML hoặc HTTP header tùy loại tài nguyên.

Ví dụ trang mới có canonical tự tham chiếu:

```html
<link rel="canonical" href="https://new-example.com/vi/dich-vu/seo/">
```

Với URL mới độc lập và cần lập chỉ mục, canonical thường nên trỏ đến chính URL chuẩn của trang đó. Nếu có các biến thể tham số hoặc URL trùng nội dung, cần xác định phiên bản đại diện và áp dụng nhất quán.

### Các nguyên tắc khi chuyển canonical

- Canonical trên trang mới phải dùng URL mới đã chuẩn hóa, không tiếp tục trỏ về domain hoặc cấu trúc URL cũ.
- URL canonical phải là URL cuối cùng, trả về 200, có thể crawl và không có `noindex` ngoài ý muốn.
- Canonical phải tương ứng với nội dung thực tế. Không canonical mọi trang về trang chủ hoặc một trang danh mục chung.
- URL trong sitemap nên khớp với canonical mà website muốn công cụ tìm kiếm lập chỉ mục.
- Liên kết nội bộ nên trỏ trực tiếp đến URL canonical mới.
- Với các phiên bản ngôn ngữ/thị trường có nội dung riêng, không tự động canonical tất cả về một phiên bản mặc định.

### Canonical trong migration đổi domain

Giả sử URL cũ:

```text
https://old-example.com/vi/dich-vu/seo/
```

được chuyển sang:

```text
https://new-example.com/vi/dich-vu/seo/
```

Trang mới nên khai báo canonical về URL mới:

```html
<link rel="canonical" href="https://new-example.com/vi/dich-vu/seo/">
```

Không để canonical trên trang mới trỏ về URL cũ đã redirect. Tín hiệu canonical và redirect cần cùng hướng đến phiên bản mới.

### Canonical với trang ngôn ngữ và thị trường

Giả sử website có ba phiên bản:

```text
https://new-example.com/vi/dich-vu/seo/
https://new-example.com/en/services/seo/
https://new-example.com/en-sg/services/seo/
```

Nếu đây là ba trang phục vụ các đối tượng và nội dung địa phương khác nhau, mỗi trang thường tự khai báo canonical về URL chuẩn của chính nó. Hreflang sẽ kết nối các phiên bản tương ứng. Không dùng canonical từ mọi phiên bản về trang tiếng Anh mặc định nếu điều đó khiến các trang địa phương độc lập bị hợp nhất ngoài ý muốn.

Nếu hai URL thực sự trùng lặp và chỉ khác cách viết hoặc tham số không có ý nghĩa, canonical có thể hợp nhất về URL đại diện. Cần phân biệt nội dung trùng lặp với nội dung được bản địa hóa cho thị trường khác.

### Kiểm tra canonical sau migration

Với mỗi nhóm template, kiểm tra:

1. HTML trả về có canonical không?
2. Canonical có dùng domain, giao thức và đường dẫn mới không?
3. Canonical có trỏ đến URL 200 cuối cùng không?
4. URL canonical có được phép crawl và index không?
5. Canonical có tương ứng nội dung và locale không?
6. Sitemap và internal links có dùng cùng URL chuẩn không?
7. URL Inspection có báo Google chọn canonical khác với canonical khai báo không?

Google có thể chọn canonical khác với khai báo của website. Vì vậy, kiểm tra sau migration không dừng ở việc xem thẻ canonical trong HTML; cần theo dõi URL Inspection và báo cáo lập chỉ mục khi dữ liệu được cập nhật.

## 3. Cập nhật hreflang cho phiên bản ngôn ngữ và thị trường

### Hreflang dùng để làm gì?

Hreflang là chú thích giúp công cụ tìm kiếm hiểu mối quan hệ giữa các phiên bản ngôn ngữ hoặc khu vực của cùng một nội dung. Nó hỗ trợ chọn phiên bản phù hợp với ngôn ngữ và thị trường của người tìm kiếm.

Hreflang không phải redirect, không phải canonical và không bảo đảm một URL sẽ được hiển thị cho mọi người dùng ở quốc gia tương ứng. Các phiên bản cần tồn tại, có thể crawl và có nội dung phù hợp.

### Dùng mã ngôn ngữ và khu vực chính xác

Giá trị hreflang dùng mã ngôn ngữ theo ISO 639-1 và mã khu vực theo ISO 3166-1 Alpha-2 khi khai báo khu vực. Ví dụ:

| Mã | Ý nghĩa |
|---|---|
| `vi` | Tiếng Việt |
| `en` | Tiếng Anh |
| `en-GB` | Tiếng Anh cho Vương quốc Anh |
| `en-SG` | Tiếng Anh cho Singapore |
| `en-US` | Tiếng Anh cho Hoa Kỳ |
| `x-default` | Phiên bản mặc định khi không có phiên bản phù hợp cụ thể |

Không dùng mã quốc gia đứng một mình như `GB` hoặc `SG` để biểu thị ngôn ngữ. `en-UK` cũng không phải cách viết mã khu vực chuẩn cho Vương quốc Anh; dùng `en-GB`. Hãy thống nhất cách viết và tránh mã tự tạo như `vn-VI`.

### Hreflang cần có tham chiếu hai chiều

Mỗi phiên bản trong một cụm hreflang cần khai báo chính nó và các phiên bản thay thế. Các URL được tham chiếu phải trả về URL hợp lệ, không nên trỏ đến URL cũ đang redirect hoặc URL không tồn tại.

Ví dụ trang tiếng Việt có thể khai báo:

```html
<link rel="alternate" hreflang="vi" href="https://new-example.com/vi/dich-vu/seo/">
<link rel="alternate" hreflang="en" href="https://new-example.com/en/services/seo/">
<link rel="alternate" hreflang="en-SG" href="https://new-example.com/en-sg/services/seo/">
<link rel="alternate" hreflang="x-default" href="https://new-example.com/">
```

Trang tiếng Anh và tiếng Anh Singapore cũng cần khai báo lại các phiên bản tương ứng. Nếu trang A trỏ đến trang B nhưng trang B không trả tham chiếu về A, cụm hreflang có thể không được xử lý như mong muốn.

### Hreflang và canonical phải nhất quán

Một cấu hình thường dùng cho các phiên bản locale độc lập:

- Trang tiếng Việt canonical về URL tiếng Việt.
- Trang tiếng Anh canonical về URL tiếng Anh.
- Trang tiếng Anh Singapore canonical về URL Singapore.
- Mỗi trang khai báo hreflang đến các phiên bản thay thế và chính nó.

Không khai báo hreflang đến một URL mà canonical của URL đó lại trỏ sang phiên bản ngôn ngữ khác không tương đương. Điều này tạo tín hiệu không nhất quán về URL đại diện và phiên bản dành cho người dùng.

Nếu một trang không có phiên bản dịch hoặc phiên bản khu vực tương ứng, không tự tạo hreflang đến trang chủ hay một bài viết không cùng chủ đề. Chỉ liên kết các URL thực sự là phiên bản thay thế tương ứng. Một trang không có alternate vẫn có thể hoạt động bình thường.

### Chọn vị trí triển khai hreflang

Có thể triển khai hreflang bằng:

- HTML `<link rel="alternate" hreflang="...">` trong phần head.
- HTTP header, hữu ích với một số loại tài nguyên không phải HTML.
- Sitemap XML với các thẻ `xhtml:link`.

Chọn phương thức phù hợp với hệ thống và duy trì tính nhất quán. Không cần khai báo cùng một tập hreflang ở mọi phương thức nếu việc đồng bộ khó kiểm soát; nếu triển khai nhiều nơi, dữ liệu phải khớp nhau.

### Hreflang trong sitemap XML

Ví dụ một URL tiếng Việt cùng các alternate:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>https://new-example.com/vi/dich-vu/seo/</loc>
    <xhtml:link rel="alternate" hreflang="vi"
      href="https://new-example.com/vi/dich-vu/seo/" />
    <xhtml:link rel="alternate" hreflang="en"
      href="https://new-example.com/en/services/seo/" />
    <xhtml:link rel="alternate" hreflang="en-SG"
      href="https://new-example.com/en-sg/services/seo/" />
    <xhtml:link rel="alternate" hreflang="x-default"
      href="https://new-example.com/" />
  </url>
</urlset>
```

Khi dùng sitemap, cần bảo đảm các URL alternate được liệt kê nhất quán trên các trang trong cùng cụm. Tệp phải đúng namespace, mã locale hợp lệ và URL tuyệt đối. Không đưa URL cũ hoặc URL redirect vào alternate chỉ vì dữ liệu cũ chưa được làm sạch.

### Khi nào dùng x-default?

`x-default` thường trỏ đến trang chọn ngôn ngữ/khu vực hoặc phiên bản mặc định phù hợp khi không có alternate cụ thể. Nó không bắt buộc trong mọi cụm hreflang. Không nên luôn trỏ `x-default` về trang chủ nếu trang chủ không giúp người dùng chọn phiên bản phù hợp.

## 4. Cập nhật sitemap sau migration

### Chỉ đưa URL chuẩn mới đủ điều kiện vào sitemap

Sitemap mới nên phản ánh cấu trúc URL sau migration. Thông thường, URL được đưa vào cần:

- Trả về mã HTTP 200.
- Là URL chuẩn theo canonical.
- Không bị `noindex`.
- Không bị robots.txt chặn ngoài ý muốn.
- Có nội dung thực tế và mục tiêu rõ ràng.
- Không phải URL redirect, URL lỗi hoặc biến thể tham số không cần index.

Không đưa URL cũ đã redirect vào sitemap mới. URL cũ vẫn có thể được Google biết đến qua liên kết cũ và redirect; nhiệm vụ của sitemap mới là giúp khám phá tập URL chuẩn hiện tại.

### Chia sitemap theo loại nội dung hoặc locale

Với website lớn hoặc đa ngôn ngữ, có thể chia sitemap theo loại trang hoặc thị trường:

```text
sitemap-index.xml
  sitemap-vi-pages.xml
  sitemap-en-pages.xml
  sitemap-en-sg-pages.xml
  sitemap-products.xml
  sitemap-articles.xml
```

Tên tệp chỉ là ví dụ. Cách chia nên hỗ trợ quản trị và khoanh vùng lỗi. Nếu dùng hreflang trong sitemap, dữ liệu alternate cần được sinh đồng bộ với từng URL.

### Cập nhật lastmod có ý nghĩa

`lastmod` nên phản ánh thời điểm nội dung của URL được cập nhật đáng kể. Migration có thể làm URL thay đổi hàng loạt, nhưng không nên tự động đặt cùng một ngày mới cho tất cả URL nếu nội dung không thực sự được cập nhật. Nếu nội dung được chuyển sang template mới nhưng phần chính không đổi, cân nhắc cách quản lý lastmod phù hợp và nhất quán.

### Gửi sitemap mới trong Search Console

Sau khi publish:

1. Kiểm tra sitemap mới truy cập được và đúng XML.
2. Mở property của domain/URL prefix mới trong Search Console.
3. Gửi sitemap index hoặc sitemap chính.
4. Theo dõi trạng thái đọc tệp, số URL phát hiện và lỗi cụ thể.
5. So sánh URL phát hiện với tập URL mapping đủ điều kiện.
6. Kiểm tra Page indexing và URL Inspection trên mẫu URL quan trọng.

Nếu đổi domain, giữ property cũ để theo dõi redirect và dữ liệu còn lại. Không xóa property cũ ngay sau khi gửi sitemap mới. Việc gửi sitemap không thay thế redirect và không bảo đảm index ngay.

## 5. Cập nhật liên kết nội bộ đến URL mới

### Vì sao cần cập nhật internal links?

Redirect giúp xử lý request đến URL cũ, nhưng liên kết nội bộ nên trỏ trực tiếp đến URL chuẩn mới. Nếu website vẫn liên kết đến URL cũ, người dùng và crawler phải đi qua redirect không cần thiết. Điều này có thể làm tăng độ trễ, tạo redirect chain và khiến hệ thống tín hiệu nội bộ kém rõ ràng.

Các khu vực cần rà soát:

- Navigation chính và menu theo thị trường.
- Breadcrumb và liên kết danh mục cha/con.
- Liên kết trong nội dung bài viết, trang dịch vụ và trang sản phẩm.
- Footer, sidebar và các component dùng chung.
- Related articles, sản phẩm liên quan và module đề xuất.
- Pagination, filter links và điều hướng tìm kiếm nội bộ.
- HTML sitemap và trang danh sách nội dung nếu có.
- Structured data chứa URL như `url`, `item`, `itemListElement`, `sameAs` hoặc URL hình ảnh khi phù hợp.
- Canonical, hreflang và các URL trong dữ liệu CMS.

### Quy tắc cập nhật

- Thay URL cũ bằng URL mới tương ứng, không chỉ thay domain bằng phép tìm-thay toàn cục nếu slug hoặc cấu trúc đã đổi.
- Liên kết đến URL cuối trả về 200 và canonical đúng.
- Giữ anchor text mô tả đúng nội dung đích; không thay mọi anchor bằng một từ khóa thương mại.
- Không tạo liên kết đến URL noindex, URL redirect hoặc URL không tồn tại ngoài mục đích đặc biệt.
- Cập nhật link theo locale để phiên bản tiếng Việt dẫn đến nội dung tiếng Việt phù hợp, phiên bản Singapore dẫn đến nội dung Singapore tương ứng.
- Giữ các liên kết ngoài có giá trị nếu đích vẫn hợp lệ; chỉ cập nhật khi có URL thay thế đúng.

### Kiểm tra trang mồ côi sau migration

Sau khi cập nhật, crawl website mới và tìm các URL quan trọng không có internal links. Đối chiếu với sitemap, CMS và dữ liệu hiệu suất. Một trang trong sitemap nhưng không có liên kết nội bộ vẫn có thể được phát hiện, nhưng trang quan trọng thường cần được tích hợp vào kiến trúc thông tin để người dùng và crawler dễ khám phá.

Không tự động thêm mọi URL vào menu chỉ để loại bỏ orphan pages. Chọn vị trí liên kết theo cấu trúc nội dung và hành trình người dùng. Trang chiến dịch ngắn hạn hoặc trang tiện ích có thể không cần liên kết trong navigation chính.

## 6. Đồng bộ bốn tín hiệu trong cùng một URL cluster

Canonical, hreflang, sitemap và internal links cần mô tả cùng một cấu trúc URL chuẩn.

Ví dụ website có ba phiên bản của trang dịch vụ SEO:

| Phiên bản | URL chuẩn | Canonical | Hreflang |
|---|---|---|---|
| Tiếng Việt | `https://new-example.com/vi/dich-vu/seo/` | Tự tham chiếu | `vi`, `en`, `en-SG`, `x-default` |
| Tiếng Anh | `https://new-example.com/en/services/seo/` | Tự tham chiếu | `vi`, `en`, `en-SG`, `x-default` |
| Tiếng Anh Singapore | `https://new-example.com/en-sg/services/seo/` | Tự tham chiếu | `vi`, `en`, `en-SG`, `x-default` |

Các URL này cần được kiểm tra theo cùng nguyên tắc:

1. Mỗi URL trả về 200 và có nội dung phù hợp với locale.
2. Canonical trỏ đến URL chuẩn mới của chính phiên bản đó.
3. Hreflang dùng URL mới, đầy đủ và có tham chiếu hai chiều.
4. Sitemap chứa URL chuẩn đủ điều kiện, cùng alternate nếu dùng hreflang trong sitemap.
5. Internal links dẫn trực tiếp đến URL chuẩn mới và đúng locale.
6. URL cũ chuyển hướng đến phiên bản mới tương ứng, không redirect tất cả về một ngôn ngữ mặc định.

### Bảng đối chiếu tín hiệu

| Thành phần | Trạng thái đúng | Dấu hiệu không nhất quán |
|---|---|---|
| Canonical | URL chuẩn mới, 200, phù hợp nội dung | Canonical về domain cũ, URL redirect hoặc locale khác không tương đương |
| Hreflang | Các alternate mới, mã locale hợp lệ, hai chiều | Trỏ URL cũ, thiếu return link, mã sai hoặc trang không tương ứng |
| Sitemap | URL chuẩn mới đủ điều kiện index | Chứa URL cũ, redirect, noindex, 404 hoặc canonical khác |
| Internal links | Link trực tiếp đến URL chuẩn mới | Vẫn trỏ URL cũ, redirect chain hoặc sai locale |
| Redirect | URL cũ đến URL mới tương đương | Loop, chain dài, đích sai hoặc fallback về trang chủ |

Nếu các tín hiệu không thống nhất, ưu tiên sửa nguồn tạo dữ liệu như CMS, template hoặc mapping thay vì chỉnh thủ công từng URL. Với website đa ngôn ngữ, cần kiểm tra từng locale và từng cụm nội dung, không chỉ một trang đại diện toàn site.

## 7. Quy trình triển khai trước, trong và sau migration

### Trước migration

1. Crawl website hiện tại và xuất danh sách URL, canonical, hreflang, status code và internal links.
2. Thu thập sitemap, URL có clicks/impressions, URL có traffic/chuyển đổi và URL có backlink quan trọng.
3. Xác định loại migration, host và locale bị ảnh hưởng.
4. Lập URL mapping cũ-mới, ghi rõ trang giữ nguyên, redirect, hợp nhất hoặc loại bỏ.
5. Xác định canonical và hreflang dự kiến cho từng cụm phiên bản.
6. Thiết kế sitemap mới và quy tắc sinh `lastmod`.
7. Xác định nguồn internal links trong CMS, navigation và template.
8. Tạo checklist nghiệm thu và mẫu URL theo từng loại trang/ngôn ngữ.

### Trong migration

1. Publish nội dung và template mới trong môi trường đã kiểm tra.
2. Bật redirect mapping theo kế hoạch.
3. Cập nhật canonical trên URL mới.
4. Cập nhật hreflang để chỉ tham chiếu các phiên bản mới còn hợp lệ.
5. Publish sitemap mới và bảo đảm robots.txt production cho phép crawl các URL cần thiết.
6. Cập nhật internal links, navigation, breadcrumb và liên kết trong nội dung.
7. Kiểm tra URL mẫu ngay sau khi phát hành.
8. Ghi timestamp, release ID, phạm vi rollout và lỗi phát sinh.

### Sau migration

1. Crawl website mới và kiểm tra URL mapping, status, canonical, hreflang và internal links.
2. Kiểm tra redirect từ URL cũ đến URL mới tương ứng.
3. Gửi sitemap mới trong Search Console và theo dõi lỗi.
4. Kiểm tra URL Inspection trên các trang quan trọng.
5. Theo dõi Page indexing, Crawl stats và hiệu suất theo trang/thị trường.
6. Kiểm tra các phiên bản ngôn ngữ có được Google chọn đúng URL canonical không.
7. Sửa lỗi theo template hoặc nguồn tạo dữ liệu, sau đó crawl lại.
8. Giữ redirect cũ hoạt động đủ lâu theo kế hoạch migration và nhu cầu truy cập/backlink.

Không kết luận migration thành công chỉ vì trang chủ mới mở được. Cần kiểm tra nhiều loại trang, locale, URL có giá trị và các đường dẫn cũ.

## 8. Ví dụ thực tế: đổi domain và cấu trúc thư mục đa ngôn ngữ

Một website đang dùng domain `old-example.com` với cấu trúc:

```text
https://old-example.com/vi/dich-vu/seo/
https://old-example.com/en/seo-services/
https://old-example.com/sg/seo-services/
```

Sau migration, website dùng domain mới và chuẩn hóa locale:

```text
https://new-example.com/vi/dich-vu/seo/
https://new-example.com/en/services/seo/
https://new-example.com/en-sg/services/seo/
```

### URL mapping

| URL cũ | URL mới | Quyết định |
|---|---|---|
| `/vi/dich-vu/seo/` trên domain cũ | `/vi/dich-vu/seo/` trên domain mới | 301 đến phiên bản tiếng Việt tương ứng |
| `/en/seo-services/` trên domain cũ | `/en/services/seo/` trên domain mới | 301 đến phiên bản tiếng Anh tương ứng |
| `/sg/seo-services/` trên domain cũ | `/en-sg/services/seo/` trên domain mới | 301 đến phiên bản Singapore tương ứng |

### Canonical và hreflang trên trang mới

Trang tiếng Việt tự canonical về URL tiếng Việt mới và khai báo alternate `en`, `en-SG` cùng `x-default` nếu website có trang chọn ngôn ngữ phù hợp. Trang tiếng Anh và tiếng Anh Singapore cũng khai báo đầy đủ các alternate và return references.

### Sitemap

Sitemap index mới liệt kê các sitemap chứa URL chuẩn trên domain mới. Không đưa URL cũ hoặc URL đang redirect vào sitemap mới. Nếu dùng hreflang trong XML, các alternate trong từng URL entry đều trỏ đến domain mới và có mã locale chính xác.

### Internal links

Navigation, breadcrumb, footer và nội dung được cập nhật để dẫn trực tiếp đến domain mới. Liên kết từ trang tiếng Việt sang trang dịch vụ tiếng Việt; liên kết ở phiên bản Singapore dẫn đến nội dung Singapore tương ứng. Các liên kết đến URL cũ trong nội dung nội bộ được thay bằng mapping mới.

### Kiểm tra nghiệm thu

- URL cũ trả 301 một bước đến đúng URL mới.
- URL mới trả 200, canonical tự tham chiếu và không có noindex ngoài ý muốn.
- Hreflang có return links và không trỏ URL redirect.
- Sitemap mới chỉ chứa URL chuẩn đủ điều kiện.
- Internal links không còn trỏ URL cũ trong phạm vi đã kiểm tra.
- URL Inspection và Search Console được theo dõi sau khi Google crawl lại.

Ví dụ cho thấy đổi domain và đổi cấu trúc locale cần được quản lý như một bộ thay đổi thống nhất. Nếu chỉ thay host trong sitemap mà không sửa hreflang hoặc internal links, website vẫn có thể phát ra các tín hiệu cũ.

## 9. Các lỗi phổ biến và cách phát hiện

| Lỗi | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Canonical vẫn trỏ domain cũ | HTML trang mới có canonical về URL cũ đang redirect | Sửa template/CMS để canonical dùng URL mới chuẩn |
| Canonical mọi locale về một trang | Trang tiếng Việt hoặc Singapore bị canonical về trang tiếng Anh mặc định | Đánh giá nội dung từng locale và dùng canonical phù hợp với phiên bản độc lập |
| Hreflang trỏ URL cũ | Alternate trả 301 hoặc không tồn tại | Cập nhật toàn bộ cụm hreflang sang URL mới cuối cùng |
| Hreflang thiếu tham chiếu hai chiều | Trang A trỏ B nhưng B không trỏ A | Đồng bộ dữ liệu alternate ở mọi phiên bản |
| Mã locale sai | Dùng `en-UK`, `GB` hoặc mã tự tạo | Dùng mã ngôn ngữ/khu vực hợp lệ và kiểm tra chuẩn |
| Hreflang ghép trang không tương ứng | Trang chủ tiếng Anh được khai báo là bản dịch của bài viết tiếng Việt | Chỉ liên kết các phiên bản cùng nội dung/chủ đề tương ứng |
| Sitemap chứa URL redirect | URL cũ hoặc URL chuyển hướng vẫn được liệt kê | Chỉ xuất URL canonical cuối cùng đủ điều kiện index |
| Sitemap có URL noindex hoặc canonical khác | Discovered URLs cao nhưng index không như kỳ vọng | Đồng bộ quy tắc sinh sitemap với canonical và indexability |
| Internal links vẫn trỏ URL cũ | Crawl phát hiện nhiều link nội bộ đi qua 301 | Cập nhật nguồn link trong CMS, navigation và template |
| Redirect sai locale | Người dùng tiếng Việt bị chuyển đến trang tiếng Anh | Sửa URL mapping theo nội dung và locale tương ứng |
| Redirect chain hoặc loop | URL cũ đi qua nhiều bước hoặc quay lại URL trước | Chuẩn hóa mapping một bước và kiểm tra lại |
| Trang mới bị robots chặn | URL có trong sitemap nhưng crawler không thể tải | Kiểm tra robots.txt production và quy tắc WAF/CDN |

### Phân biệt lỗi thật với khác biệt có chủ đích

Không phải mọi khác biệt giữa URL cũ và mới đều là lỗi. Một số trang có thể được hợp nhất vì nội dung trùng lặp; một số locale không có bản dịch tương ứng; một trang cũ có thể bị loại bỏ hợp lệ. Cần đối chiếu URL mapping và quyết định nội dung đã duyệt trước khi tạo ticket.

Nếu một trang cũ không có nội dung thay thế phù hợp, 404/410 có thể là phản hồi đúng. Không tạo redirect về trang chủ chỉ để giảm số lượng lỗi trong crawler.

## 10. Bộ kiểm tra tự động cho canonical, hreflang, sitemap và internal links

Có thể tích hợp các kiểm tra sau vào crawler hoặc quy trình release:

### Canonical checks

- URL mới có canonical tuyệt đối và dùng host/giao thức chuẩn.
- Canonical trỏ đến URL 200 cuối cùng.
- URL cần index không có canonical sang trang không tương đương.
- Sitemap URL và internal link URL khớp canonical.
- Không còn canonical đến domain cũ ngoài ngoại lệ đã ghi nhận.

### Hreflang checks

- Mã locale hợp lệ.
- URL alternate trả 200 và có thể crawl.
- Mỗi phiên bản khai báo self-reference.
- Các alternate có return references.
- URL alternate thuộc cùng nội dung hoặc nhóm trang tương ứng.
- Không trỏ đến URL redirect, 404, noindex hoặc canonical sang locale khác ngoài chủ đích.
- `x-default` trỏ đến trang chọn locale hoặc phiên bản mặc định phù hợp nếu được dùng.

### Sitemap checks

- XML parse thành công và sitemap index trỏ đúng sitemap con.
- URL trong sitemap trả 200 và là canonical.
- Không có URL redirect, 4xx, 5xx hoặc noindex ngoài dự kiến.
- Sitemap không trộn domain cũ và mới ngoài cấu hình được phép.
- Hreflang annotations trong sitemap hợp lệ nếu có.
- `lastmod` phản ánh cập nhật thực tế.

### Internal links checks

- Link nội bộ trỏ trực tiếp URL mới.
- Không còn link đến URL cũ đã redirect trong phạm vi website.
- Link đích trả 200 và đúng locale.
- Anchor text mô tả đúng nội dung đích.
- Trang quan trọng không trở thành orphan page ngoài ý muốn.

### Mẫu logic kiểm tra

```text
for each indexable_url in new_site:
    assert response_status(indexable_url) == 200
    assert robots_allows_crawl(indexable_url)
    assert not has_unexpected_noindex(indexable_url)
    assert canonical_target(indexable_url) == expected_canonical(indexable_url)

for each hreflang_cluster:
    assert all_locale_codes_are_valid(cluster)
    assert all_alternates_resolve_to_final_200(cluster)
    assert all_members_have_self_reference(cluster)
    assert all_required_return_links_exist(cluster)

for each sitemap_url:
    assert response_status(sitemap_url) == 200
    assert is_canonical(sitemap_url)
    assert not is_redirect(sitemap_url)

for each internal_link:
    if internal_link.target_is_migrated:
        assert internal_link.target == final_new_url(internal_link.target)
```

Đây là logic minh họa, không phải script hoàn chỉnh. Cần định nghĩa ngoại lệ cho trang không index, trang không có bản dịch, URL đã loại bỏ và các loại nội dung đặc thù. Nếu không có danh sách trạng thái mong đợi, kiểm tra tự động có thể báo quá nhiều false positive.

## 11. Theo dõi sau migration trong Search Console

Sau khi phát hành, dùng Search Console để quan sát việc Google xử lý domain và URL mới:

- Gửi sitemap mới trong property tương ứng.
- Kiểm tra Page indexing để tìm nhóm URL không được lập chỉ mục hoặc canonical khác dự kiến.
- Dùng URL Inspection cho trang chủ, URL doanh thu, mẫu từng template và các locale quan trọng.
- Theo dõi Crawl stats để phát hiện lỗi host, response time, 5xx hoặc thay đổi hoạt động crawl.
- Kiểm tra Links report khi cần quan sát các liên kết được báo cáo.
- Nếu là migration đổi domain đủ điều kiện, sử dụng công cụ Change of Address theo hướng dẫn của Google Search Console.
- Tiếp tục duy trì property cũ và theo dõi redirect từ domain cũ.

Search Console có độ trễ và dữ liệu có thể được cập nhật theo từng giai đoạn. Không đánh giá migration chỉ sau vài giờ. Theo dõi xu hướng clicks, impressions, index và crawl theo nhóm URL, đồng thời ghi nhận ngày deploy và các thay đổi khác.

## 12. Checklist nghiệm thu

**URL mapping và redirect**

- [ ] Đã crawl và lưu URL cũ từ nhiều nguồn dữ liệu.
- [ ] Mỗi URL cũ có quyết định giữ, redirect, hợp nhất hoặc loại bỏ.
- [ ] URL redirect đến trang mới tương đương, đúng locale.
- [ ] Không có redirect loop hoặc chain không cần thiết.

**Canonical**

- [ ] Canonical trên trang mới dùng host/giao thức/đường dẫn chuẩn.
- [ ] Trang độc lập cần index có canonical phù hợp.
- [ ] Canonical không trỏ về URL cũ đang redirect hoặc trang không tương đương.
- [ ] Canonical, sitemap và internal links nhất quán.

**Hreflang**

- [ ] Mã ngôn ngữ và khu vực hợp lệ.
- [ ] Mỗi trang khai báo phiên bản của chính nó và các alternate tương ứng.
- [ ] Các alternate tham chiếu hai chiều.
- [ ] URL alternate là URL mới cuối cùng, trả 200 và có thể crawl.
- [ ] Không ghép các trang khác intent hoặc không phải bản địa hóa tương ứng.
- [ ] `x-default` được dùng đúng mục đích nếu có.

**Sitemap**

- [ ] Sitemap mới truy cập được và XML hợp lệ.
- [ ] Chỉ chứa URL chuẩn mới đủ điều kiện lập chỉ mục.
- [ ] Không chứa URL cũ redirect, URL lỗi hoặc URL noindex ngoài dự kiến.
- [ ] Hreflang trong sitemap nhất quán nếu triển khai phương thức này.
- [ ] Đã gửi sitemap trong property mới và theo dõi trạng thái đọc.

**Internal links**

- [ ] Navigation, breadcrumb, footer và nội dung trỏ trực tiếp đến URL mới.
- [ ] Không còn link nội bộ đến URL cũ trong phạm vi đã kiểm tra.
- [ ] Link dẫn đến đúng phiên bản ngôn ngữ/thị trường.
- [ ] Trang quan trọng có đường dẫn khám phá phù hợp.

**Theo dõi sau phát hành**

- [ ] Đã crawl website mới và kiểm tra mẫu theo template/locale.
- [ ] Đã kiểm tra URL Inspection, Page indexing và Crawl stats.
- [ ] Đã lưu baseline và theo dõi clicks/impressions theo nhóm URL.
- [ ] Đã giữ property cũ và theo dõi redirect sau migration.
- [ ] Các lỗi còn lại có owner, mức ưu tiên và ngày kiểm tra lại.

## Tài liệu tham khảo chính thức

- [Google Search Central — Site moves with URL changes](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes)
- [Google Search Central — Consolidate duplicate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)
- [Google Search Central — Tell Google about localized versions of your page](https://developers.google.com/search/docs/specialty/international/localized-versions)
- [Google Search Central — Build and submit a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)
- [Google Search Console — Change of Address tool](https://support.google.com/webmasters/answer/9370220)

## Kết luận

Trong migration, canonical, hreflang, sitemap và internal links cần được cập nhật đồng bộ theo URL mapping mới. Canonical phải chỉ đến phiên bản chuẩn phù hợp; hreflang phải kết nối các trang ngôn ngữ/thị trường tương ứng với mã hợp lệ và tham chiếu hai chiều; sitemap chỉ chứa URL chuẩn đủ điều kiện; internal links phải dẫn trực tiếp đến URL mới. Kiểm tra theo từng template và locale, kết hợp crawl, URL Inspection, Page indexing và log sau phát hành. Khi các tín hiệu cùng mô tả một cấu trúc URL nhất quán, công cụ tìm kiếm và người dùng sẽ dễ khám phá, hiểu và truy cập đúng phiên bản nội dung sau migration.
