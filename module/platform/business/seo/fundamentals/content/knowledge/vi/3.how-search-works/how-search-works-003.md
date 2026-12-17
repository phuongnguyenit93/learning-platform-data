# Vai trò của liên kết, sitemap và tín hiệu khám phá nội dung

Trong chương **Cơ chế tìm kiếm**, bài học này giải thích cách công cụ tìm kiếm phát hiện URL mới hoặc URL vừa được cập nhật. Ba thành phần thường được nhắc đến là liên kết, sitemap XML và những tín hiệu khám phá khác. Hiểu đúng vai trò của chúng giúp đội SEO tổ chức website dễ thu thập dữ liệu, ưu tiên các trang quan trọng và chẩn đoán tình trạng trang chưa được phát hiện hoặc chưa được lập chỉ mục.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và tìm nguyên nhân khi lưu lượng tìm kiếm suy giảm. Vì vậy, bài học không chỉ hướng dẫn tạo sitemap mà còn đặt sitemap và liên kết vào toàn bộ quá trình khám phá, thu thập dữ liệu và xử lý URL.

Sau bài học, bạn có thể:

- Phân biệt khám phá URL, thu thập dữ liệu và lập chỉ mục.
- Giải thích cách liên kết nội bộ và liên kết từ website khác giúp công cụ tìm kiếm tìm thấy trang.
- Xác định những URL nên có trong sitemap XML và kiểm tra sitemap có hợp lệ không.
- Hiểu vai trò cũng như giới hạn của chuyển hướng, canonical, robots.txt và công cụ gửi URL.
- Phát hiện các vấn đề như trang mồ côi, liên kết không thể thu thập dữ liệu, sitemap lỗi và cấu trúc URL gây lãng phí thu thập dữ liệu.
- Xây dựng quy trình kiểm tra khi một trang mới chưa được phát hiện hoặc chưa xuất hiện trong chỉ mục.

## 1. Khám phá URL nằm ở đâu trong quá trình tìm kiếm?

Công cụ tìm kiếm cần biết một URL tồn tại trước khi có thể truy cập và xử lý nội dung của URL đó. Quá trình khái quát thường gồm các giai đoạn sau:

1. **Khám phá (discovery):** công cụ tìm kiếm nhận biết URL từ liên kết, sitemap hoặc nguồn tín hiệu phù hợp khác.
2. **Lập lịch thu thập dữ liệu:** hệ thống quyết định có nên truy cập URL, vào thời điểm nào và với tần suất ra sao.
3. **Thu thập dữ liệu (crawling):** trình thu thập dữ liệu gửi yêu cầu đến URL, nhận phản hồi và tài nguyên được phép truy cập.
4. **Kết xuất và xử lý:** hệ thống phân tích nội dung, có thể kết xuất JavaScript, đọc liên kết, nhận diện ngôn ngữ và các tín hiệu liên quan.
5. **Lập chỉ mục (indexing):** công cụ tìm kiếm đánh giá và có thể lưu URL hoặc nội dung vào chỉ mục.
6. **Phân phối kết quả:** khi có truy vấn phù hợp, hệ thống lựa chọn và sắp xếp kết quả theo nhiều tín hiệu.

Đây là mô hình để hiểu khái niệm; trên thực tế các hệ thống có thể xử lý một số bước song song hoặc lặp lại. Điều quan trọng là không đánh đồng ba trạng thái:

| Trạng thái | Ý nghĩa | Điều trạng thái đó chưa chứng minh |
|---|---|---|
| URL đã được khám phá | Công cụ tìm kiếm đã biết URL tồn tại | URL đã được truy cập hoặc lập chỉ mục |
| URL đã được thu thập dữ liệu | Trình thu thập dữ liệu đã truy cập URL | Nội dung chắc chắn được lập chỉ mục |
| URL đã được lập chỉ mục | Nội dung hoặc URL được lưu trong chỉ mục | URL sẽ xếp hạng cao hoặc luôn xuất hiện với mọi truy vấn |

Ví dụ, bạn xuất bản trang sản phẩm mới và thêm liên kết đến trang đó từ danh mục. Công cụ tìm kiếm có thể phát hiện URL qua liên kết. Sau đó hệ thống quyết định khi nào truy cập. Dù truy cập thành công, trang vẫn có thể chưa được lập chỉ mục vì nội dung trùng lặp, tín hiệu canonical, chất lượng hoặc lý do xử lý khác. Sitemap có thể giúp hệ thống biết URL, nhưng không buộc hệ thống thu thập dữ liệu hay lập chỉ mục URL đó.

## 2. Liên kết là con đường khám phá nội dung

Liên kết giúp người dùng chuyển từ trang này sang trang khác và giúp trình thu thập dữ liệu tìm thấy các URL có liên quan. Một trang có thể được phát hiện thông qua liên kết từ trang chủ, menu, danh mục, bài viết, breadcrumb hoặc một website bên ngoài.

### 2.1. Liên kết nội bộ

Liên kết nội bộ kết nối các trang trong cùng website. Chúng tạo thành cấu trúc đường đi để người dùng và công cụ tìm kiếm khám phá nội dung.

Ví dụ với một website bán đồ chạy bộ:

```mermaid
flowchart TD
    A[Trang chủ] --> B[Danh mục giày chạy bộ]
    A --> C[Hướng dẫn chọn giày]
    B --> D[Giày chạy đường nhựa]
    B --> E[Giày chạy địa hình]
    C --> D
    C --> E
    D --> F[Trang sản phẩm A]
    E --> G[Trang sản phẩm B]
```

Trong cấu trúc này, trang sản phẩm có thể được tìm thấy qua danh mục và bài hướng dẫn. Nếu sản phẩm chỉ tồn tại trong cơ sở dữ liệu nhưng không có liên kết HTML nào dẫn đến nó, công cụ tìm kiếm có thể khó phát hiện URL đó.

Một liên kết nội bộ hữu ích thường có các đặc điểm:

- **Đích đến hợp lệ:** liên kết trỏ đến URL có thể truy cập, phù hợp với mục đích điều hướng.
- **Dạng liên kết có thể thu thập dữ liệu:** với website HTML, nên dùng phần tử liên kết có thuộc tính `href` chứa URL đích.
- **Ngữ cảnh rõ ràng:** văn bản liên kết mô tả tự nhiên nội dung mà người dùng sẽ mở.
- **Vị trí hợp lý:** liên kết xuất hiện trong điều hướng, nội dung hoặc khu vực liên quan mà người dùng có thể sử dụng.
- **Tính nhất quán:** các trang quan trọng có đường dẫn từ những trang khác; không phụ thuộc hoàn toàn vào thao tác tìm kiếm nội bộ hoặc biểu mẫu.

Ví dụ liên kết HTML:

```html
<a href="/huong-dan/chon-giay-chay-bo/">
  Hướng dẫn chọn giày chạy bộ
</a>
```

Với trình thu thập dữ liệu, dạng liên kết này cung cấp URL trong thuộc tính `href`. Một phần tử chỉ bắt sự kiện JavaScript khi nhấp nhưng không có đích URL rõ ràng có thể không cung cấp cùng khả năng khám phá. JavaScript vẫn có thể được dùng để xây dựng giao diện; tuy nhiên, các đường dẫn quan trọng nên được thể hiện bằng liên kết có URL thật và cần kiểm tra kết quả kết xuất.

### 2.2. Văn bản liên kết (anchor text)

Anchor text là phần chữ người dùng nhìn thấy và nhấp vào để mở liên kết. Văn bản này giúp người dùng dự đoán nội dung trang đích và cung cấp ngữ cảnh cho công cụ tìm kiếm.

Nên viết anchor text ngắn gọn, tự nhiên và mô tả đúng đích đến. Ví dụ, “xem hướng dẫn chọn giày chạy địa hình” hữu ích hơn “nhấp vào đây” khi liên kết dẫn đến bài hướng dẫn đó.

Không cần lặp một từ khóa chính xác ở mọi liên kết. Việc nhồi từ khóa, tạo nhiều liên kết không liên quan hoặc dùng văn bản gây hiểu lầm làm giảm chất lượng điều hướng và có thể tạo tín hiệu spam.

### 2.3. Liên kết từ website khác

Liên kết bên ngoài trỏ từ một website khác đến website của bạn. Chúng có thể giúp công cụ tìm kiếm phát hiện URL mới, đồng thời giúp người dùng tìm đến nguồn thông tin được tham chiếu.

Một nội dung có nghiên cứu, dữ liệu, công cụ, hướng dẫn thực tế hoặc tài nguyên độc đáo có thể được các website khác trích dẫn tự nhiên. Tuy nhiên:

- Một liên kết bên ngoài không bảo đảm URL sẽ được thu thập dữ liệu ngay.
- Số lượng liên kết không tự quyết định chất lượng hoặc thứ hạng.
- Liên kết có thể mang thuộc tính như `nofollow`, `sponsored` hoặc `ugc`, ảnh hưởng cách công cụ tìm kiếm diễn giải liên kết.
- Mua bán liên kết hoặc tạo mạng lưới liên kết nhằm thao túng thứ hạng có thể vi phạm chính sách spam.

Đối với liên kết trả phí hoặc có quan hệ tài trợ, website cần đánh dấu phù hợp, chẳng hạn `rel="sponsored"`. Nội dung do người dùng tạo có thể được đánh dấu `rel="ugc"`; `rel="nofollow"` có thể dùng khi website không muốn ngụ ý xác nhận liên kết. Các thuộc tính này là gợi ý về mối quan hệ và cách xử lý liên kết, không phải công cụ bảo đảm một kết quả xếp hạng cụ thể.

### 2.4. Độ sâu liên kết và trang mồ côi

Độ sâu liên kết mô tả số bước điều hướng cần đi từ một trang có thể truy cập, thường là trang chủ hoặc trang danh mục, để đến một trang đích. Trang càng khó tìm trong cấu trúc website thì càng có nguy cơ bị người dùng bỏ sót và ít được khám phá thường xuyên.

Trang mồ côi (orphan page) là trang không có liên kết nội bộ nào dẫn đến nó trong cấu trúc website được kiểm tra. URL đó vẫn có thể được biết qua sitemap hoặc liên kết bên ngoài, nhưng người dùng khó tìm thấy qua điều hướng thông thường.

Để giảm trang mồ côi:

- Tạo liên kết từ danh mục, trang chủ đề hoặc bài viết liên quan.
- Dùng breadcrumb để thể hiện vị trí trang trong cấu trúc khi phù hợp.
- Bảo đảm trang quan trọng có mặt trong điều hướng hoặc luồng sử dụng hợp lý.
- Kiểm tra liên kết hỏng, liên kết bị chặn và những trang chỉ có thể mở sau khi gửi biểu mẫu.
- Đối chiếu danh sách URL trong sitemap với dữ liệu crawl website để tìm URL không có liên kết nội bộ.

Không cần ép mọi URL nằm ngay dưới trang chủ. Mục tiêu là tạo cấu trúc dễ hiểu, có quan hệ chủ đề rõ và giúp người dùng tiếp cận trang quan trọng bằng số bước hợp lý.

## 3. Sitemap XML giúp công cụ tìm kiếm biết những URL quan trọng

Sitemap XML là tệp liệt kê các URL mà chủ website muốn công cụ tìm kiếm xem xét khám phá. Sitemap đặc biệt hữu ích với website lớn, website có cấu trúc phức tạp, website mới hoặc những trang có ít liên kết nội bộ.

Sitemap bổ sung thông tin cho quá trình khám phá URL. Nó không thay thế điều hướng nội bộ và không bảo đảm mọi URL được liệt kê sẽ được thu thập dữ liệu hoặc lập chỉ mục.

### 3.1. Ví dụ cấu trúc sitemap XML

Một sitemap đơn giản có thể như sau:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://example.com/danh-muc/giay-chay-bo/</loc>
    <lastmod>2026-12-10</lastmod>
  </url>
  <url>
    <loc>https://example.com/huong-dan/chon-giay-chay-bo/</loc>
    <lastmod>2026-12-12</lastmod>
  </url>
</urlset>
```

Các thành phần thường gặp:

- `<urlset>` là phần tử gốc của sitemap URL thông thường.
- `<url>` chứa thông tin của một URL.
- `<loc>` chứa URL tuyệt đối, gồm giao thức và tên miền.
- `<lastmod>` cho biết thời điểm nội dung URL được sửa đổi đáng kể gần nhất, nếu website có dữ liệu đáng tin cậy.

XML yêu cầu cú pháp hợp lệ. Các ký tự đặc biệt trong giá trị cần được escape theo quy tắc XML, ví dụ dấu `&` trong URL cần viết thành `&amp;`. URL trong sitemap cần được mã hóa và chuẩn hóa phù hợp.

### 3.2. Chọn URL nào để đưa vào sitemap?

Thông thường, sitemap nên tập trung vào các URL:

- Có nội dung quan trọng và website muốn công cụ tìm kiếm xem xét lập chỉ mục.
- Trả về mã HTTP thành công phù hợp, thường là `200`.
- Có thể được thu thập dữ liệu và không bị đặt `noindex`.
- Là phiên bản URL chuẩn mà website muốn ưu tiên, nhất quán với canonical.
- Có nội dung hữu ích, không phải URL trùng lặp hoặc biến thể kỹ thuật không cần thiết.

Không nên đưa vào sitemap những URL:

- Trả về lỗi `404`, `410`, lỗi máy chủ hoặc chuyển hướng sang URL khác.
- Bị chặn thu thập dữ liệu nhưng vẫn được liệt kê như URL cần lập chỉ mục.
- Có chỉ thị `noindex`.
- Là phiên bản trùng lặp hoặc không phải URL canonical mà website muốn ưu tiên.
- Chỉ tạo ra do tham số lọc, sắp xếp, phiên tìm kiếm nội bộ hoặc tổ hợp URL vô hạn mà không có giá trị tìm kiếm độc lập.

Nếu website có nhiều loại nội dung, có thể tạo sitemap riêng cho sản phẩm, bài viết, danh mục hoặc hình ảnh. Cách chia này giúp quản trị và theo dõi lỗi theo nhóm dễ hơn. Các sitemap thành phần có thể được khai báo trong sitemap index.

### 3.3. Giới hạn và quy tắc định dạng

Theo giao thức sitemap phổ biến, một tệp sitemap XML thông thường có giới hạn tối đa **50.000 URL** hoặc **50 MB (52.428.800 byte) chưa nén**, tùy điều kiện nào đến trước. Có thể dùng sitemap index để tham chiếu nhiều sitemap thành phần. Sitemap có thể được nén bằng gzip để giảm dung lượng truyền tải; giới hạn kích thước được xét trên nội dung chưa nén.

Một số quy tắc thực hành:

- Dùng URL tuyệt đối và đúng giao thức, tên miền, đường dẫn.
- Lưu tệp ở vị trí phù hợp và tuân thủ phạm vi URL mà sitemap được phép mô tả.
- Bảo đảm sitemap được mã hóa UTF-8 và XML hợp lệ.
- Dùng `<lastmod>` khi hệ thống có thể cung cấp thời điểm cập nhật nội dung thực sự; không thay ngày hàng loạt chỉ để báo URL mới.
- Không dựa vào thẻ `<priority>` hoặc `<changefreq>` để yêu cầu Google ưu tiên URL; Google không sử dụng các giá trị này.
- Cập nhật sitemap khi URL quan trọng được thêm, xóa hoặc thay đổi.

`<lastmod>` không phải cam kết rằng công cụ tìm kiếm sẽ crawl lại URL ngay tại thời điểm đó. Giá trị này có ích khi phản ánh trung thực thay đổi đáng kể và được duy trì nhất quán.

### 3.4. Khai báo và gửi sitemap

Bạn có thể giúp công cụ tìm kiếm tìm sitemap bằng một hoặc nhiều cách:

1. Khai báo đường dẫn sitemap trong tệp `robots.txt` bằng chỉ thị `Sitemap`.
2. Gửi sitemap qua công cụ quản trị website như Google Search Console hoặc Bing Webmaster Tools.
3. Đặt sitemap index nếu website có nhiều sitemap thành phần.

Ví dụ dòng khai báo trong `robots.txt`:

```text
User-agent: *
Disallow: /admin/

Sitemap: https://example.com/sitemap.xml
```

Đường dẫn sitemap nên là URL có thể truy cập công khai. Việc gửi sitemap giúp công cụ tìm kiếm biết vị trí tệp và có thể cung cấp báo cáo về quá trình đọc tệp. Trạng thái gửi thành công chỉ cho biết sitemap đã được tiếp nhận hoặc xử lý ở mức tương ứng; không có nghĩa mọi URL bên trong đã được lập chỉ mục.

## 4. Các tín hiệu khác giúp khám phá URL

Liên kết và sitemap là hai phương thức phổ biến, nhưng không phải những nguồn duy nhất. Một số tín hiệu kỹ thuật khác có thể giúp hệ thống nhận biết URL hoặc phiên bản nội dung.

### 4.1. Chuyển hướng (redirect)

Chuyển hướng thông báo rằng một URL dẫn người dùng và trình thu thập dữ liệu đến URL khác. Ví dụ, khi thay đổi đường dẫn sản phẩm, website có thể dùng chuyển hướng `301` hoặc `308` để đưa URL cũ đến URL mới phù hợp.

Chuyển hướng có thể giúp công cụ tìm kiếm khám phá URL đích khi truy cập URL nguồn. Hãy:

- Chuyển hướng đến trang mới có nội dung tương đương hoặc phù hợp.
- Cập nhật liên kết nội bộ và sitemap sang URL đích.
- Tránh chuỗi chuyển hướng dài và vòng lặp chuyển hướng.
- Giữ chuyển hướng đủ lâu khi cần bảo toàn hành trình người dùng và tín hiệu của URL cũ.
- Không chuyển mọi URL đã xóa về trang chủ nếu không có nội dung thay thế phù hợp.

Chuyển hướng là cách xử lý URL đã thay đổi, không phải phương pháp thay thế việc tạo liên kết nội bộ đến trang mới.

### 4.2. Canonical

Thẻ canonical cho biết URL nào là phiên bản chuẩn mà website muốn công cụ tìm kiếm xem xét khi có nhiều URL chứa nội dung trùng lặp hoặc rất tương tự.

Ví dụ, một sản phẩm có thể được mở qua URL có tham số theo dõi hoặc bộ lọc. Website có thể khai báo canonical trỏ về URL sản phẩm chuẩn. Canonical giúp hợp nhất tín hiệu và làm rõ lựa chọn URL, nhưng là tín hiệu để công cụ tìm kiếm cân nhắc chứ không phải mệnh lệnh tuyệt đối.

Canonical không phải công cụ bảo đảm URL mới được khám phá. Hãy dùng liên kết nội bộ và sitemap để tham chiếu nhất quán đến URL chuẩn. Nếu canonical trỏ sang URL khác, sitemap vẫn liệt kê URL cũ hoặc liên kết nội bộ vẫn trỏ đến biến thể, website đang gửi các tín hiệu không nhất quán.

### 4.3. RSS và Atom feed

Một số website xuất bản RSS hoặc Atom feed để công bố bài viết hay nội dung mới. Feed giúp hệ thống và người dùng theo dõi cập nhật, đồng thời có thể là một nguồn bổ sung để nhận biết nội dung mới trong những hệ thống hỗ trợ.

Feed không thay thế liên kết nội bộ hoặc sitemap. Hãy bảo đảm bài viết mới có liên kết từ trang danh mục, trang chủ đề hoặc trang lưu trữ phù hợp; nếu website có feed thì duy trì nội dung và URL nhất quán.

### 4.4. Gửi URL và công cụ quản trị website

Google Search Console có công cụ kiểm tra URL và chức năng yêu cầu lập chỉ mục cho một số trường hợp. Bing Webmaster Tools cũng cung cấp các công cụ quản trị và gửi URL theo phạm vi hỗ trợ của nền tảng.

Các công cụ này hữu ích khi kiểm tra một URL cụ thể, xem thông tin công cụ tìm kiếm đã ghi nhận hoặc yêu cầu xem xét URL sau khi cập nhật. Chúng không bảo đảm URL được crawl ngay, được lập chỉ mục hoặc có thứ hạng nhất định. Không nên xem thao tác yêu cầu lập chỉ mục thủ công là quy trình thay thế cho cấu trúc liên kết và sitemap được duy trì tốt.

Một số API lập chỉ mục có phạm vi sử dụng rất cụ thể. Không nên mặc định rằng mọi loại website hoặc mọi trang sản phẩm đều có thể dùng một API gửi URL để yêu cầu lập chỉ mục tức thì. Hãy kiểm tra tài liệu chính thức về điều kiện áp dụng của từng công cụ.

### 4.5. Liên kết và đề cập từ bên ngoài

Website khác có thể liên kết đến bài viết, tài liệu hoặc trang sản phẩm của bạn. Những liên kết đó có thể giúp công cụ tìm kiếm nhận biết URL mà website của bạn chưa liên kết nội bộ tới. Đề cập thương hiệu không có liên kết có thể giúp người dùng biết đến website, nhưng không nên mặc định mọi đề cập đều là một tín hiệu khám phá URL tương đương với liên kết.

Chiến lược phù hợp là tạo nội dung có ích, xây dựng quan hệ xuất bản lành mạnh và giúp người đọc tìm thấy tài nguyên. Tránh tạo liên kết nhân tạo chỉ để buộc công cụ tìm kiếm khám phá hoặc xếp hạng URL.

## 5. Robots.txt và các tín hiệu khám phá: tránh nhầm chức năng

Robots.txt điều khiển quyền truy cập thu thập dữ liệu của những trình thu thập dữ liệu tuân thủ quy tắc trong tệp. Nó không phải cơ chế bảo mật và cũng không phải lệnh xóa URL khỏi chỉ mục.

Một số điểm cần phân biệt:

| Thành phần | Vai trò chính | Không nên dùng để |
|---|---|---|
| Liên kết HTML | Kết nối trang và giúp phát hiện URL | Nhồi từ khóa hoặc tạo đường dẫn không liên quan |
| Sitemap XML | Cung cấp danh sách URL muốn công cụ tìm kiếm xem xét | Ép URL phải được crawl hoặc index |
| Robots.txt | Kiểm soát đường dẫn được phép crawl | Bảo đảm URL biến mất khỏi chỉ mục |
| `noindex` | Yêu cầu công cụ tìm kiếm không lập chỉ mục nội dung khi đọc được chỉ thị | Chặn crawl trước khi công cụ có thể đọc chỉ thị |
| Canonical | Gợi ý URL chuẩn trong nhóm nội dung trùng lặp/tương tự | Điều hướng người dùng hoặc bảo đảm URL được khám phá |
| Redirect | Chuyển từ URL này sang URL khác | Thay thế toàn bộ liên kết nội bộ và cập nhật sitemap |

Nếu một URL bị chặn trong robots.txt, trình thu thập dữ liệu có thể không đọc được nội dung hoặc thẻ `noindex` trên trang. Vì vậy, nếu mục tiêu là yêu cầu không lập chỉ mục, cần chọn phương án để công cụ tìm kiếm có thể đọc được chỉ thị phù hợp. Nếu nội dung cần bảo vệ, hãy dùng cơ chế xác thực hoặc kiểm soát truy cập thực sự thay vì dựa vào robots.txt.

## 6. Những lỗi thường làm URL khó được khám phá

### 6.1. Trang không có liên kết nội bộ

Trang mới được tạo nhưng không xuất hiện trong menu, danh mục, bài liên quan hoặc sitemap. URL có thể chỉ được biết qua một đường dẫn bên ngoài hoặc một danh sách không được công cụ tìm kiếm truy cập.

**Cách xử lý:** thêm liên kết HTML từ trang có liên quan, kiểm tra URL có nằm trong sitemap phù hợp và xác nhận đường dẫn hoạt động.

### 6.2. Liên kết chỉ hoạt động qua thao tác JavaScript

Một nút hoặc thành phần giao diện chỉ chạy sự kiện khi người dùng nhấp, nhưng không cung cấp URL đích trong `href`. Trình thu thập dữ liệu có thể không khám phá được đích theo cách mong muốn.

**Cách xử lý:** dùng liên kết HTML có `href` cho điều hướng, kiểm tra HTML được kết xuất và bảo đảm URL đích có thể truy cập.

### 6.3. Điều hướng tạo không gian URL vô hạn

Bộ lọc, sắp xếp, lịch, tìm kiếm nội bộ hoặc tham số kết hợp có thể tạo ra rất nhiều URL gần giống nhau. Trình thu thập dữ liệu có thể dành thời gian cho những biến thể ít giá trị thay vì trang quan trọng.

**Cách xử lý:** xác định biến thể nào có giá trị tìm kiếm thực sự; kiểm soát liên kết tạo URL, dùng canonical phù hợp, tránh đưa biến thể không cần thiết vào sitemap và thiết kế quy tắc crawl có chủ đích. Không chặn hàng loạt tham số khi chưa hiểu tác động đến khả năng truy cập các trang cần thiết.

### 6.4. Sitemap chứa URL lỗi hoặc không chuẩn

Sitemap vẫn liệt kê URL đã chuyển hướng, trả về lỗi, bị `noindex` hoặc có canonical sang URL khác. Điều này tạo tín hiệu không nhất quán và làm giảm chất lượng danh sách URL.

**Cách xử lý:** tạo lại sitemap từ nguồn dữ liệu chuẩn, chỉ giữ URL mong muốn lập chỉ mục, kiểm tra mã phản hồi và canonical, rồi gửi lại sitemap.

### 6.5. Chặn nhầm tài nguyên hoặc đường dẫn

Quy tắc robots.txt quá rộng có thể ngăn trình thu thập dữ liệu truy cập trang quan trọng hoặc tài nguyên cần thiết để hiển thị nội dung.

**Cách xử lý:** kiểm tra quy tắc theo từng user-agent và đường dẫn; dùng công cụ kiểm tra URL hoặc kiểm tra trực tiếp để xác nhận trang được truy cập và hiển thị đúng.

### 6.6. Liên kết hỏng hoặc chuyển hướng không hợp lý

Liên kết nội bộ trỏ đến URL `404`, chuyển hướng qua nhiều bước hoặc vòng lặp có thể làm trải nghiệm kém và khiến quá trình khám phá kém hiệu quả.

**Cách xử lý:** cập nhật liên kết đến URL đích cuối cùng, sửa URL sai, rút ngắn chuỗi chuyển hướng và kiểm tra các liên kết đến trang đã xóa.

## 7. Quy trình triển khai và kiểm tra liên kết, sitemap

Một quy trình đơn giản cho website mới hoặc nhóm trang mới có thể gồm các bước sau.

### Bước 1: Xác định URL cần khám phá

Lập danh sách trang quan trọng theo loại nội dung: trang chủ, danh mục, bài viết, sản phẩm, trang dịch vụ hoặc trang địa phương. Xác định URL chuẩn cho từng trang và bỏ các biến thể kỹ thuật không cần thiết.

### Bước 2: Tạo đường dẫn nội bộ

Thêm liên kết từ trang có liên quan. Kiểm tra menu, breadcrumb, danh mục và liên kết trong nội dung. Đảm bảo người dùng có thể đi đến trang đích mà không cần dựa hoàn toàn vào tìm kiếm nội bộ.

### Bước 3: Kiểm tra khả năng truy cập

Truy cập URL và kiểm tra mã HTTP, chuyển hướng, robots.txt, chỉ thị `noindex`, canonical và nội dung được kết xuất. Xác nhận liên kết có URL đích rõ ràng.

### Bước 4: Cập nhật sitemap

Đưa URL chuẩn, có thể truy cập và muốn lập chỉ mục vào sitemap. Cập nhật `<lastmod>` khi nội dung thực sự thay đổi. Nếu có nhiều tệp, cập nhật sitemap index.

### Bước 5: Khai báo sitemap

Đặt chỉ thị `Sitemap` trong robots.txt và gửi sitemap qua công cụ quản trị website phù hợp. Kiểm tra công cụ có đọc được tệp và có báo lỗi định dạng hoặc URL không.

### Bước 6: Theo dõi phát hiện, crawl và index

Dùng Search Console hoặc công cụ tương ứng để kiểm tra URL mẫu, báo cáo sitemap và trạng thái lập chỉ mục. Nếu có quyền truy cập nhật ký máy chủ, phân tích yêu cầu của trình thu thập dữ liệu để biết URL nào được truy cập và phản hồi ra sao.

### Bước 7: Duy trì tính nhất quán

Khi URL đổi, cập nhật liên kết nội bộ, canonical, chuyển hướng và sitemap cùng một kế hoạch. Khi xóa nội dung, quyết định rõ nên trả `404`/`410`, chuyển hướng đến nội dung thay thế hay giữ trang được cập nhật; tránh để sitemap tiếp tục liệt kê URL không còn phù hợp.

## 8. Ví dụ thực tế: phát hiện sản phẩm mới chưa xuất hiện trên tìm kiếm

Một cửa hàng vừa thêm 120 sản phẩm mới. Sau một thời gian, đội SEO nhận thấy một số sản phẩm chưa xuất hiện khi kiểm tra trên công cụ tìm kiếm. Thay vì chỉ gửi yêu cầu lập chỉ mục cho từng URL, đội ngũ có thể điều tra theo trình tự:

1. **Kiểm tra URL mẫu:** chọn một số sản phẩm thuộc các nhóm khác nhau, kiểm tra URL có trả về `200`, có nội dung chính và không bị `noindex` hay chặn crawl không.
2. **Kiểm tra liên kết:** xác nhận từng sản phẩm có liên kết từ danh mục, bộ sưu tập hoặc trang liên quan. Nếu chỉ tồn tại trong hệ thống quản trị và không có liên kết công khai, bổ sung đường dẫn.
3. **Kiểm tra sitemap:** xác nhận 120 URL có trong sitemap sản phẩm, là URL canonical, không phải URL tham số và không trả về chuyển hướng hoặc lỗi.
4. **Kiểm tra khai báo:** xác nhận sitemap được gửi và công cụ tìm kiếm có thể tải tệp.
5. **Kiểm tra trạng thái:** dùng công cụ kiểm tra URL để phân biệt URL chưa được biết, đã crawl nhưng chưa index, bị loại do canonical hoặc gặp lỗi truy cập.
6. **Tìm mẫu chung:** nếu nhiều URL cùng lỗi, kiểm tra mẫu trang, quy tắc sinh sitemap, cấu trúc danh mục hoặc cấu hình kỹ thuật dùng chung.
7. **Theo dõi sau sửa:** ghi lại nhóm URL đã thay đổi, thời điểm triển khai và trạng thái sau đó. Không kết luận một thay đổi có tác dụng chỉ từ một URL đơn lẻ.

Ví dụ, nếu URL có trong sitemap nhưng công cụ tìm kiếm báo đã chọn một canonical khác, vấn đề nằm ở sự không nhất quán của tín hiệu URL. Hãy so sánh canonical trong HTML, liên kết nội bộ, sitemap và chuyển hướng. Nếu URL chưa được khám phá, hãy xem lại liên kết nội bộ và khả năng truy cập sitemap. Nếu URL đã được crawl nhưng chưa index, cần đánh giá nội dung, tính trùng lặp và những yếu tố liên quan đến quyết định lập chỉ mục; gửi lại sitemap không tự giải quyết vấn đề đó.

## 9. Đo lường và chẩn đoán hiệu quả khám phá

Không có một chỉ số duy nhất mô tả đầy đủ khả năng khám phá. Hãy kết hợp nhiều nguồn dữ liệu:

| Câu hỏi | Dữ liệu hoặc công cụ phù hợp | Cách diễn giải |
|---|---|---|
| Sitemap có được đọc không? | Báo cáo sitemap trong công cụ quản trị website | Kiểm tra trạng thái tệp, thời điểm đọc và lỗi URL được báo cáo |
| Một URL đã được biết chưa? | Công cụ kiểm tra URL | Phân biệt chưa được biết, đã crawl, đã index hoặc trạng thái khác |
| Trình thu thập dữ liệu có truy cập website không? | Nhật ký máy chủ, báo cáo thống kê crawl nếu có | Xem URL, thời điểm, user-agent đã xác minh và mã phản hồi |
| Trang quan trọng có đường dẫn nội bộ không? | Công cụ crawl website và kiểm tra cấu trúc liên kết | Tìm trang mồ côi, liên kết hỏng, độ sâu và đường dẫn không hợp lý |
| Khả năng xuất hiện trên tìm kiếm thay đổi thế nào? | Báo cáo hiệu suất tìm kiếm | Theo dõi lượt hiển thị, lượt nhấp, truy vấn, trang, quốc gia và thiết bị |

Khi đánh giá dữ liệu, lưu ý:

- Báo cáo lập chỉ mục thường có độ trễ; trạng thái có thể chưa phản ánh ngay thay đổi vừa triển khai.
- Nhật ký máy chủ cho biết yêu cầu thực tế đến máy chủ, nhưng cần xác minh user-agent trước khi coi đó là bot của công cụ tìm kiếm.
- Không phải mọi lần khám phá URL hoặc mọi quyết định xử lý đều hiển thị đầy đủ trong một báo cáo.
- Số URL trong sitemap không phải mục tiêu tăng trưởng. Một sitemap nhỏ nhưng chính xác có thể hữu ích hơn một sitemap lớn chứa nhiều URL lỗi.
- Lượt crawl tăng không tự động đồng nghĩa thứ hạng hoặc lưu lượng tăng.

Một số chỉ số vận hành có thể theo dõi theo tuần hoặc theo lần phát hành:

- Tỷ lệ URL sitemap trả về mã thành công.
- Số URL sitemap bị chuyển hướng, lỗi hoặc không phải canonical.
- Số trang quan trọng không có liên kết nội bộ.
- Số lỗi crawl theo nhóm URL và mẫu trang.
- Tỷ lệ URL quan trọng đã được lập chỉ mục, phân nhóm theo loại nội dung.
- Lượt hiển thị và lượt nhấp tự nhiên của nhóm trang sau khi được phát hiện và lập chỉ mục.

Hãy định nghĩa rõ mẫu số và phạm vi mỗi chỉ số. Ví dụ, tỷ lệ index nên tính trên tập URL chuẩn mà website thực sự muốn lập chỉ mục, không tính trên toàn bộ URL tham số được tạo ra bởi bộ lọc.

## 10. Checklist trước khi phát hành URL hoặc nhóm nội dung mới

- [ ] URL có nội dung hữu ích và có phiên bản chuẩn rõ ràng.
- [ ] Trang trả về mã HTTP phù hợp và không có chuỗi chuyển hướng không cần thiết.
- [ ] Trang không bị chặn crawl ngoài chủ đích và không có `noindex` trái mục tiêu.
- [ ] Canonical trỏ đến URL dự kiến và nhất quán với các tín hiệu khác.
- [ ] Có ít nhất một đường dẫn nội bộ hợp lý từ trang có thể truy cập.
- [ ] Liên kết điều hướng dùng URL đích rõ ràng trong `href`.
- [ ] Anchor text mô tả đúng nội dung đích và tự nhiên với người đọc.
- [ ] URL chuẩn được đưa vào sitemap phù hợp.
- [ ] Sitemap hợp lệ, có thể tải, không chứa URL lỗi hoặc biến thể không cần thiết.
- [ ] Sitemap được khai báo trong robots.txt hoặc gửi qua công cụ quản trị website.
- [ ] Có kế hoạch kiểm tra URL, trạng thái crawl/index và theo dõi sau phát hành.

## 11. Tự kiểm tra kiến thức

**Câu 1.** Một URL có trong sitemap XML. Điều đó có bảo đảm công cụ tìm kiếm sẽ lập chỉ mục URL không?

**Gợi ý trả lời:** Không. Sitemap giúp công cụ tìm kiếm biết URL và xem xét khám phá URL. Hệ thống vẫn quyết định có crawl và index hay không.

**Câu 2.** Vì sao liên kết nội bộ quan trọng ngay cả khi website đã có sitemap?

**Gợi ý trả lời:** Liên kết nội bộ giúp người dùng điều hướng, tạo cấu trúc chủ đề và cung cấp đường dẫn để trình thu thập dữ liệu khám phá nội dung. Sitemap chỉ là danh sách URL, không thể thay thế cấu trúc liên kết có ích.

**Câu 3.** Một trang sản phẩm có trong sitemap nhưng canonical trỏ đến trang danh mục. Bạn nên kiểm tra điều gì?

**Gợi ý trả lời:** Kiểm tra xem canonical có đúng không, nội dung sản phẩm có trùng lặp hay không, liên kết nội bộ và sitemap có trỏ đến URL chuẩn không. Nếu trang sản phẩm cần được lập chỉ mục riêng, hãy sửa canonical và các tín hiệu URL không nhất quán.

**Câu 4.** Robots.txt chặn một URL. Vì sao điều đó không đồng nghĩa URL đã bị xóa khỏi chỉ mục?

**Gợi ý trả lời:** Robots.txt điều khiển việc crawl. Công cụ tìm kiếm có thể biết URL từ nguồn khác mà không truy cập được nội dung để đọc chỉ thị `noindex`. Robots.txt không phải lệnh xóa khỏi chỉ mục.

**Câu 5.** Một website có hàng nghìn URL lọc và sắp xếp. Vì sao cần kiểm soát liên kết tạo ra các URL này?

**Gợi ý trả lời:** Các biến thể có thể tạo không gian URL rất lớn, nhiều trang gần trùng lặp và làm phân tán khả năng thu thập dữ liệu. Cần xác định biến thể nào có giá trị tìm kiếm, kiểm soát đường dẫn và gửi các URL chuẩn, quan trọng trong sitemap.

## 12. Nguồn tham khảo

- **Google Search Central – Links crawlable:** https://developers.google.com/search/docs/crawling-indexing/links-crawlable — cách tạo liên kết mà công cụ tìm kiếm có thể thu thập dữ liệu.
- **Google Search Central – Build and submit a sitemap:** https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap — hướng dẫn tạo và gửi sitemap.
- **Google Search Central – Learn about sitemaps:** https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview — vai trò và cách sử dụng sitemap.
- **Google Search Central – Introduction to robots.txt:** https://developers.google.com/search/docs/crawling-indexing/robots/intro — chức năng và giới hạn của robots.txt.
- **Google Search Central – How to specify a canonical URL:** https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls — cách hợp nhất URL trùng lặp.
- **Sitemaps XML format:** https://www.sitemaps.org/protocol.html — đặc tả định dạng sitemap XML.
- **Google Search Console Help:** https://support.google.com/webmasters/ — hướng dẫn báo cáo sitemap, kiểm tra URL và lập chỉ mục.

Khi sử dụng tài liệu, hãy kiểm tra phiên bản và ngày cập nhật. Tài liệu chính thức mô tả cách công cụ công bố hỗ trợ; dữ liệu crawl và Search Console phản ánh tình trạng của website cụ thể. Kết luận về nguyên nhân cần dựa trên nhiều tín hiệu nhất quán.

## Kết luận

Liên kết nội bộ tạo đường đi để người dùng và công cụ tìm kiếm khám phá nội dung; liên kết từ website khác có thể mở thêm con đường phát hiện URL; sitemap XML cung cấp danh sách URL quan trọng để công cụ tìm kiếm xem xét. Chuyển hướng, canonical, feed và công cụ quản trị website hỗ trợ những phần khác nhau của quá trình này. Muốn khám phá hiệu quả, hãy giữ các tín hiệu nhất quán: URL chuẩn có thể truy cập, liên kết nội bộ rõ ràng, sitemap chính xác và cấu hình crawl phù hợp. Sau đó theo dõi riêng trạng thái khám phá, crawl, index và hiệu suất tìm kiếm để xác định đúng vấn đề cần xử lý.
