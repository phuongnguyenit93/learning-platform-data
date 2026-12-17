# Thiết kế XML sitemap và sitemap index theo nhóm URL

Website có nhiều sản phẩm, danh mục, bài viết, trang thương hiệu và phiên bản ngôn ngữ cần một cách quản lý sitemap có tổ chức. Nếu đưa mọi URL vào một tệp khó kiểm soát, nhóm SEO khó xác định nhóm nội dung nào đang thiếu, URL nào đã lỗi thời và thay đổi nào làm số URL được phát hiện tăng hoặc giảm. Ngược lại, chia sitemap quá vụn theo từng danh mục nhỏ cũng làm hệ thống xuất bản và theo dõi phức tạp.

XML sitemap là tệp liệt kê những URL mà website muốn công cụ tìm kiếm khám phá. Sitemap index là tệp chỉ mục liệt kê các sitemap con. Với website lớn, cách thiết kế hiệu quả thường là phân nhóm URL theo loại nội dung, template, ngôn ngữ hoặc đặc điểm vận hành; sau đó chia nhỏ từng nhóm theo giới hạn số URL và kích thước tệp. Cấu trúc này giúp quản trị, cập nhật và chẩn đoán theo từng nhóm.

Sitemap là tín hiệu khám phá URL, không phải lệnh buộc công cụ tìm kiếm crawl hoặc lập chỉ mục mọi URL được liệt kê. Chất lượng sitemap phụ thuộc vào việc chọn đúng URL chuẩn, còn tồn tại, có thể truy cập và thực sự đáng được xem xét lập chỉ mục. Một sitemap có hàng triệu URL nhưng chứa nhiều redirect, trang noindex, URL trùng lặp hoặc trang lỗi sẽ làm giảm giá trị vận hành của hệ thống.

Sau bài học, người học có thể:

- Giải thích vai trò của XML sitemap và sitemap index trong SEO kỹ thuật.
- Xác định URL nào nên và không nên đưa vào sitemap.
- Thiết kế nhóm sitemap theo loại nội dung, template, host, ngôn ngữ và quy mô.
- Chọn cách chia shard để tuân thủ giới hạn số URL và dung lượng.
- Viết cấu trúc XML hợp lệ cho sitemap URL và sitemap index.
- Quản lý `lastmod` theo thay đổi nội dung có ý nghĩa.
- Thiết kế sitemap động từ CMS hoặc cơ sở dữ liệu.
- Xử lý URL canonical, redirect, noindex, phân trang và đa ngôn ngữ.
- Kiểm tra sitemap trước khi phát hành và theo dõi bằng Search Console.
- Xây quy trình cập nhật, loại bỏ và chẩn đoán lỗi theo từng nhóm URL.

## 1. XML sitemap và sitemap index là gì?

XML sitemap là tài liệu XML liệt kê URL của một website. Nó giúp công cụ tìm kiếm phát hiện các URL mà chủ website muốn được xem xét thu thập dữ liệu. Sitemap có thể cung cấp thêm thông tin như thời điểm nội dung được sửa đổi gần nhất.

Sitemap index là tệp XML liệt kê các sitemap khác. Khi website có nhiều URL hoặc nhiều nhóm nội dung, sitemap index đóng vai trò điểm vào để công cụ tìm kiếm tìm các sitemap con.

### Phân biệt sitemap với điều hướng website

| Thành phần | Đối tượng sử dụng chính | Vai trò |
|---|---|---|
| Menu, danh mục, breadcrumb và liên kết nội bộ | Người dùng và crawler | Giúp khám phá nội dung theo ngữ cảnh và cấu trúc. |
| XML sitemap | Công cụ tìm kiếm | Cung cấp danh sách URL được đề xuất khám phá. |
| Sitemap index | Công cụ tìm kiếm | Tổ chức và trỏ đến nhiều sitemap con. |
| Robots.txt | Crawler | Quy định những đường dẫn crawler được phép yêu cầu theo quy tắc áp dụng. |

Sitemap không thay thế liên kết nội bộ. Một trang quan trọng vẫn cần được kết nối từ hub, danh mục hoặc nội dung liên quan để người dùng tìm thấy và crawler hiểu mối quan hệ của trang trong website.

### Sitemap không bảo đảm crawl hoặc indexing

Khi gửi sitemap, website đang thông báo cho công cụ tìm kiếm về các URL được liệt kê. Công cụ tìm kiếm vẫn tự quyết định có crawl, xử lý và lập chỉ mục từng URL hay không. Trang có thể không được index do nội dung trùng lặp, chất lượng không phù hợp, canonical được chọn khác, `noindex`, lỗi truy cập hoặc các lý do khác.

Vì vậy, mục tiêu không phải là đưa mọi URL mà hệ thống tạo ra vào sitemap. Mục tiêu là cung cấp danh sách URL chuẩn và có giá trị mà website muốn công cụ tìm kiếm xem xét.

## 2. Chọn URL đủ điều kiện đưa vào sitemap

Trước khi chia nhóm, cần xác định tập URL hợp lệ. Nếu dữ liệu đầu vào đã sai, việc chia thành nhiều sitemap chỉ phân tán lỗi sang nhiều tệp.

### Tiêu chí chọn URL

Một URL thường phù hợp để đưa vào sitemap khi:

- Là URL chuẩn mà website muốn công cụ tìm kiếm xem xét lập chỉ mục.
- Trả về nội dung thành công, thường là HTTP 200.
- Không chuyển hướng sang URL khác.
- Không có chỉ thị `noindex` trong meta robots hoặc `X-Robots-Tag`.
- Không bị robots.txt chặn khiến crawler không thể truy cập nội dung cần thiết.
- Canonical khai báo nhất quán với URL được liệt kê.
- Nội dung còn tồn tại, hữu ích và có vai trò rõ ràng.
- Thuộc đúng website/host và phạm vi của sitemap.

Đây là tiêu chí quản trị thông dụng cho sitemap SEO. Một số trường hợp đặc biệt như tài liệu đa phương tiện hoặc sitemap chuyên dụng có thể có quy tắc riêng; cần tách đúng loại sitemap và mục tiêu.

### Những URL thường không nên đưa vào sitemap indexable

| Loại URL | Vì sao cần loại hoặc xem xét riêng |
|---|---|
| URL trả 301/302/307/308 | URL đã chuyển hướng; sitemap nên trỏ đến URL đích chuẩn. |
| URL trả 404 hoặc 410 | Tài nguyên không còn tồn tại. |
| URL có `noindex` | Website đang yêu cầu không lập chỉ mục trang đó. |
| URL canonical sang trang khác | URL này không phải phiên bản đại diện mà website muốn index. |
| URL tham số tracking hoặc session | Thường không tạo nội dung độc lập và có thể sinh nhiều biến thể. |
| Trang kết quả tìm kiếm nội bộ | Có thể tạo không gian URL lớn và nội dung ít giá trị. |
| Trang giỏ hàng, checkout hoặc tài khoản | Thường phục vụ phiên người dùng, không phải nội dung công khai cần index. |
| URL nháp, riêng tư hoặc chưa xuất bản | Chưa phải tài nguyên công khai ổn định. |
| URL bị chặn crawl nhưng vẫn được liệt kê | Tín hiệu mâu thuẫn; crawler có thể không truy cập được nội dung. |

Không nên dùng một quy tắc loại bỏ cứng cho mọi website mà không kiểm tra mục tiêu. Ví dụ, một landing page bộ lọc có nhu cầu tìm kiếm riêng có thể là URL đáng index; một trang hỗ trợ có thể cần crawl cho người dùng nhưng không cần index. Hãy phân loại theo chức năng và chính sách nội dung.

### Sitemap và canonical cần nhất quán

Nếu sitemap liệt kê `https://example.com/ao/` nhưng trang khai báo canonical là `https://example.com/ao-thun/`, website đang gửi hai tín hiệu khác nhau. Hãy quyết định URL đại diện, sửa canonical hoặc sitemap để đồng bộ. Canonical là tín hiệu chứ không phải lệnh tuyệt đối, nhưng sự nhất quán giúp công cụ tìm kiếm hiểu lựa chọn của website.

### Sitemap và robots.txt

Robots.txt điều khiển quyền crawler truy cập đường dẫn; sitemap thông báo URL cần khám phá. Đưa URL bị robots.txt chặn vào sitemap thường không hữu ích vì crawler không thể tải nội dung để đánh giá. Nếu muốn loại một trang khỏi chỉ mục bằng `noindex`, crawler cần được phép truy cập để đọc chỉ thị đó.

Không dùng robots.txt để bảo vệ dữ liệu riêng tư. Nội dung cần bảo mật phải được kiểm soát bằng xác thực và phân quyền ở máy chủ.

## 3. Chọn cách phân nhóm sitemap

Với website lớn, nên chia sitemap theo nhóm URL có ý nghĩa đối với vận hành và phân tích. Một nhóm tốt giúp người quản trị trả lời được: tệp này chứa loại trang nào, ai chịu trách nhiệm, URL được thêm/xóa theo sự kiện nào và lỗi trong nhóm có thể bắt nguồn từ template nào.

### Nhóm theo loại nội dung

Đây là cách phổ biến và dễ quản lý:

```text
sitemap_index.xml
  sitemap-products-1.xml
  sitemap-products-2.xml
  sitemap-categories.xml
  sitemap-brands.xml
  sitemap-guides.xml
  sitemap-articles.xml
  sitemap-static-pages.xml
```

Lợi ích:

- Dễ so sánh tình trạng sản phẩm với bài viết hoặc danh mục.
- Dễ tìm nguồn lỗi từ template hoặc hệ thống tạo nội dung.
- Có thể cập nhật sitemap sản phẩm thường xuyên hơn sitemap trang tĩnh.
- Dễ giao trách nhiệm giữa nhóm thương mại điện tử, nội dung và kỹ thuật.

Không cần tạo sitemap riêng cho mọi loại trang nếu số lượng nhỏ và không có nhu cầu theo dõi độc lập. Có thể gộp các nhóm nhỏ có vòng đời và người phụ trách tương tự.

### Nhóm theo template hoặc hệ thống xuất bản

Nếu nhiều loại URL được tạo từ các template khác nhau, có thể tách theo template:

- Product detail.
- Category landing page.
- Editorial article.
- Help center article.
- Brand landing page.

Cách này hữu ích khi lỗi sitemap thường xuất phát từ template. Ví dụ, nếu tất cả trang sản phẩm đều có canonical sai, nhóm có thể khoanh vùng một sitemap sản phẩm và một template cụ thể.

### Nhóm theo ngôn ngữ hoặc thị trường

Website đa ngôn ngữ có thể tổ chức sitemap theo ngôn ngữ hoặc thị trường khi cách phân nhóm giúp quản trị. Ví dụ:

```text
sitemap_index.xml
  sitemap-vi-products.xml
  sitemap-vi-guides.xml
  sitemap-en-products.xml
  sitemap-en-guides.xml
```

Mỗi URL cần thuộc đúng host/path của phiên bản ngôn ngữ. Nếu các phiên bản có quan hệ hreflang, cần bảo đảm các URL thay thế được khai báo nhất quán và có liên kết qua lại. Sitemap phân nhóm theo ngôn ngữ không tự động thay thế cấu hình hreflang.

Không tách sitemap theo ngôn ngữ chỉ để tạo thêm tệp nếu website nhỏ và các URL có vòng đời giống nhau. Chọn cấu trúc giúp nhóm hiểu và vận hành tốt hơn.

### Nhóm theo tần suất thay đổi

Có thể tách nhóm nội dung cập nhật thường xuyên và nhóm ổn định:

- Sản phẩm và giá/tình trạng tồn kho.
- Tin tức hoặc nội dung thời sự.
- Tài liệu hướng dẫn ổn định.
- Trang pháp lý và giới thiệu doanh nghiệp.

Phân nhóm này hữu ích khi các hệ thống cập nhật khác nhau hoặc cần theo dõi `lastmod`. Không nên coi nhóm “cập nhật thường xuyên” là cam kết công cụ tìm kiếm sẽ crawl thường xuyên hơn; đây là cách tổ chức vận hành và tín hiệu cập nhật chính xác.

### Nhóm theo host hoặc subdomain

Nếu website có các host độc lập như `www.example.com`, `shop.example.com` và `help.example.com`, hãy xác định phạm vi sitemap và quyền xác minh từng host/property. Mỗi nhóm URL cần tuân thủ quy tắc vị trí tệp sitemap và phạm vi URL của giao thức. Với nhiều website/host, có thể cần sitemap index hoặc sitemap riêng được gửi trong đúng phạm vi được hỗ trợ.

Không gộp URL từ nhiều host vào một sitemap mà không kiểm tra quy tắc host và cơ chế cross-site sitemap hiện hành của công cụ tìm kiếm. Cách an toàn trong vận hành là tổ chức sitemap theo host, xác minh từng property và gửi sitemap tương ứng.

Nếu sitemap cần bao phủ toàn bộ URL của một host, nên đặt sitemap hoặc sitemap index ở thư mục gốc, chẳng hạn `/sitemap_index.xml`. Theo quy tắc vị trí thông thường, sitemap đặt trong thư mục con chỉ áp dụng cho URL thuộc thư mục đó và các nhánh bên dưới; Google cho phép sitemap được gửi qua Search Console nằm ở vị trí khác trên cùng website. Với sitemap index, các sitemap con được tham chiếu phải nằm cùng thư mục hoặc thấp hơn trong cấu trúc thư mục so với tệp index. Nếu có nhu cầu khai báo URL ngoài phạm vi host thông thường, hãy dùng cơ chế cross-site sitemap được công cụ tìm kiếm hỗ trợ và xác minh quyền sở hữu theo yêu cầu, thay vì tự ý trộn host.

### Kết hợp các chiều phân nhóm

Có thể kết hợp loại nội dung và shard:

```text
sitemap_index.xml
  products/sitemap-products-0001.xml
  products/sitemap-products-0002.xml
  categories/sitemap-categories.xml
  guides/sitemap-guides-0001.xml
  guides/sitemap-guides-0002.xml
  static/sitemap-static.xml
```

Chỉ thêm chiều ngôn ngữ, thị trường hoặc tần suất khi nó mang lại lợi ích vận hành rõ ràng. Cấu trúc càng nhiều tầng càng cần tài liệu hóa quy tắc tạo và cập nhật.

## 4. Hiểu giới hạn của sitemap và sitemap index

Theo giao thức sitemap phổ biến, mỗi tệp sitemap có giới hạn tối đa 50.000 URL hoặc 50 MB (52.428.800 byte) khi chưa nén. Sitemap index cũng có giới hạn tối đa 50.000 sitemap được tham chiếu hoặc 50 MB khi chưa nén.

Các giới hạn này áp dụng cho nội dung chưa nén. Nén gzip giúp giảm kích thước truyền tải nhưng không cho phép vượt giới hạn kích thước chưa nén. Khi gần chạm giới hạn, nên chia tệp sớm để có dư địa cho tăng trưởng.

### Giới hạn cần ghi nhớ

| Tệp | Số lượng tối đa | Kích thước tối đa chưa nén |
|---|---:|---:|
| Một XML sitemap | 50.000 URL | 50 MB |
| Một sitemap index | 50.000 sitemap con | 50 MB |

Một sitemap index trỏ đến các sitemap URL; không dùng sitemap index lồng nhau như một cấp chỉ mục khác. Nếu số sitemap con tiến gần giới hạn, cần xem lại kiến trúc host hoặc phân vùng website và cách gửi sitemap theo phạm vi phù hợp.

### Chia tệp trước khi chạm giới hạn

Không nên đợi đến khi có 50.000 URL chính xác mới chia. Hãy đặt ngưỡng nội bộ thấp hơn, ví dụ khoảng 40.000 URL mỗi shard, nếu website tăng nhanh hoặc có biến động lớn. Ngưỡng nội bộ là quyết định vận hành, không phải quy định của giao thức.

Kích thước byte cũng cần được đo vì URL dài, XML escape và metadata có thể khiến tệp chạm giới hạn dung lượng trước giới hạn số URL.

### Không tạo quá nhiều sitemap nhỏ không cần thiết

Chia nhỏ giúp khoanh vùng, nhưng hàng nghìn tệp chỉ chứa vài URL làm tăng chi phí quản trị và số tham chiếu trong sitemap index. Hãy cân bằng khả năng chẩn đoán với độ đơn giản. Nhóm URL nên có đủ quy mô hoặc lý do vận hành để tồn tại độc lập.

## 5. Cấu trúc XML sitemap URL

Một sitemap URL dùng phần tử gốc `urlset` và namespace của giao thức sitemap. Mỗi URL được đặt trong một phần tử `url`, với `loc` là trường bắt buộc. `lastmod` có thể được thêm nếu dữ liệu cập nhật chính xác.

### Ví dụ sitemap cơ bản

```xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://www.example.com/</loc>
    <lastmod>2026-11-18</lastmod>
  </url>
  <url>
    <loc>https://www.example.com/danh-muc/may-loc-nuoc/</loc>
    <lastmod>2026-11-16T10:30:00+07:00</lastmod>
  </url>
  <url>
    <loc>https://www.example.com/kien-thuc/bao-duong-may-loc-nuoc/</loc>
    <lastmod>2026-10-29</lastmod>
  </url>
</urlset>
```

`loc` cần là URL tuyệt đối. `lastmod` có thể biểu diễn ngày hoặc thời điểm theo định dạng ngày/giờ hợp lệ. Hãy dùng múi giờ nhất quán và phản ánh thời điểm cập nhật thực tế.

Các trường `changefreq` và `priority` có trong một số ví dụ sitemap cũ nhưng Google không sử dụng chúng để quyết định tần suất crawl hoặc mức độ ưu tiên. Không cần thêm hai trường này với kỳ vọng điều khiển Googlebot; tập trung vào URL chuẩn, liên kết nội bộ, `lastmod` chính xác và chất lượng nội dung.

### XML cần được escape đúng

Trong XML, các ký tự đặc biệt phải được mã hóa phù hợp. Ví dụ, dấu `&` trong query string cần được viết thành `&amp;` trong nội dung XML:

```xml
<loc>https://www.example.com/san-pham/?color=den&amp;size=m</loc>
```

Không chèn HTML entity tùy tiện vào URL lưu trong hệ thống; việc escape là thao tác khi serialize XML. Dùng thư viện XML chuẩn thay vì ghép chuỗi thủ công để tránh lỗi ký tự, dấu ngoặc và encoding.

### Không dùng fragment để đại diện trang riêng

Fragment như `#thong-so` thường chỉ đến một phần của cùng tài liệu và không phải URL tài liệu riêng cần liệt kê như một trang độc lập. Sitemap nên liệt kê URL tài liệu chuẩn, không tạo một bản ghi cho mỗi anchor trong trang.

### URL phải thống nhất với phiên bản chuẩn

Kiểm tra giao thức HTTPS, host, dấu gạch chéo cuối và chữ hoa/chữ thường theo cấu hình website. Tránh đưa cả `http` và `https`, `www` và non-www hoặc nhiều biến thể tương đương vào cùng tập sitemap.

## 6. Cấu trúc XML sitemap index

Sitemap index dùng phần tử gốc `sitemapindex`. Mỗi phần tử `sitemap` chứa URL của một sitemap con trong `loc`; `lastmod` có thể mô tả thời điểm tệp sitemap con được sửa đổi.

### Ví dụ sitemap index

```xml
<?xml version="1.0" encoding="UTF-8"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <sitemap>
    <loc>https://www.example.com/sitemaps/sitemap-products-1.xml</loc>
    <lastmod>2026-11-18T08:00:00+07:00</lastmod>
  </sitemap>
  <sitemap>
    <loc>https://www.example.com/sitemaps/sitemap-categories.xml</loc>
    <lastmod>2026-11-17T17:30:00+07:00</lastmod>
  </sitemap>
  <sitemap>
    <loc>https://www.example.com/sitemaps/sitemap-guides.xml</loc>
    <lastmod>2026-11-15T09:15:00+07:00</lastmod>
  </sitemap>
</sitemapindex>
```

`lastmod` trong sitemap index nói về thời điểm tệp sitemap con được sửa đổi, không phải ngày cập nhật mới nhất của một URL bất kỳ. Chỉ cập nhật khi nội dung sitemap con thực sự thay đổi.

### Sitemap index không chứa URL trang trực tiếp

Trong sitemap index, `loc` trỏ đến tệp sitemap con. Không đặt URL sản phẩm hoặc bài viết trực tiếp vào phần tử `sitemap`. URL trang phải nằm trong sitemap URL tương ứng.

### Một sitemap index làm điểm vào chính

Thông thường, website lớn nên có một sitemap index chính trỏ đến các sitemap con trong phạm vi phù hợp. Nếu có nhiều host hoặc property độc lập, có thể duy trì sitemap index riêng theo host. Mỗi sitemap index phải được kiểm tra số lượng tham chiếu và tính hợp lệ của từng sitemap con.

## 7. Chia shard và quản lý số lượng URL

Khi một nhóm nội dung vượt giới hạn, cần chia thành nhiều tệp. Cách chia nên ổn định để lần cập nhật tiếp theo không làm toàn bộ URL chuyển qua lại giữa các tệp một cách khó kiểm soát.

### Chia theo khoảng ID hoặc phân vùng dữ liệu

Nếu sản phẩm có ID tăng dần, có thể chia theo khoảng ID hoặc partition:

```text
sitemap-products-0001.xml  product_id 1 - 40000
sitemap-products-0002.xml  product_id 40001 - 80000
sitemap-products-0003.xml  product_id 80001 - 120000
```

Cách này dễ tái tạo, nhưng khi sản phẩm bị xóa hoặc tăng nhanh, cần cập nhật mapping và tránh để một shard vượt giới hạn.

### Chia theo hash bucket

Có thể phân URL vào bucket dựa trên hash ổn định của ID hoặc khóa nội dung. Ví dụ, 16 bucket giúp phân phối đều các bản ghi. Cách này phù hợp khi ID không liên tục hoặc dữ liệu đến từ nhiều nguồn.

Nhược điểm là khi số bucket thay đổi, nhiều URL có thể chuyển shard. Vì vậy, chọn số bucket có dư địa và giữ quy tắc ổn định trong thời gian dài.

### Chia theo thời gian hoặc vòng đời

Với tin tức hoặc nội dung xuất bản theo thời gian, có thể chia theo năm/tháng nếu cách này giúp vận hành và kiểm tra. Tuy nhiên, không nên tạo sitemap mới cho từng ngày nếu số URL ít và không có lợi ích rõ.

### Chia theo nhóm nội dung rồi mới shard

Một cấu trúc thực tế có thể là:

1. Chia theo loại nội dung: products, categories, guides, articles.
2. Chia từng loại thành shard theo số lượng hoặc partition.
3. Đưa tất cả sitemap con vào sitemap index.

Cách này giúp phân tích vấn đề theo template trước, sau đó xác định shard cụ thể.

### Mỗi URL chỉ nên có một vị trí quản trị chính

Tránh liệt kê cùng một URL trong nhiều sitemap con chỉ vì nó thuộc nhiều nhãn nội bộ. Nếu cần phân tích nhiều chiều, hãy lưu nhãn trong hệ thống dữ liệu hoặc báo cáo, còn sitemap nên có một vị trí chính theo quy tắc đã chọn.

## 8. Thiết kế sitemap động từ CMS hoặc cơ sở dữ liệu

Website lớn thường không tạo XML thủ công. Sitemap được sinh từ CMS, database, dịch vụ nội dung hoặc pipeline xuất bản. Điều quan trọng là định nghĩa một nguồn dữ liệu chuẩn và điều kiện lọc nhất quán.

### Nguồn dữ liệu đầu vào

Một bản ghi nội dung có thể cần các trường:

| Trường | Mục đích |
|---|---|
| `id` | Định danh ổn định để phân shard. |
| `url` | URL công khai được hệ thống tạo. |
| `canonical_url` | URL chuẩn sau quy tắc canonical. |
| `status` | Nháp, xuất bản, hết hạn, riêng tư hoặc đã xóa. |
| `http_status` | Trạng thái phản hồi dự kiến/được kiểm tra. |
| `robots_indexable` | Nội dung có cho phép lập chỉ mục không. |
| `updated_at` | Thời điểm cập nhật nội dung có ý nghĩa. |
| `locale` | Ngôn ngữ hoặc thị trường. |
| `content_type` | Sản phẩm, danh mục, bài viết, trang tĩnh. |
| `published_at` | Thời điểm xuất bản nếu cần cho quy tắc vòng đời. |

Không nhất thiết phải lưu mọi trường đúng tên như trên; cần có dữ liệu tương đương để quyết định URL có đủ điều kiện.

### Quy tắc lọc URL

Một truy vấn tạo sitemap thường cần lọc:

- Bản ghi đã xuất bản và công khai.
- URL chuẩn đã xác định.
- Không bị xóa hoặc hết hạn theo chính sách.
- Không có `noindex`.
- Không phải URL redirect hoặc bản sao canonical.
- Đúng ngôn ngữ/host của sitemap.
- Có nội dung cần được công cụ tìm kiếm xem xét.

Nếu hệ thống không lưu trạng thái HTTP thực tế cho từng URL, có thể kết hợp quy tắc ứng dụng với kiểm tra crawl định kỳ để phát hiện URL trả lỗi. Không nên gửi request HTTP cho hàng triệu URL mỗi lần build sitemap nếu có thể kiểm soát chất lượng từ dữ liệu nguồn và kiểm tra theo mẫu/chu kỳ.

### Tạo tệp theo batch

Với dữ liệu lớn, đọc theo batch hoặc cursor thay vì tải toàn bộ bản ghi vào bộ nhớ. Serialize XML theo luồng (streaming) nếu cần để giới hạn RAM. Theo dõi số URL và số byte của từng tệp trong lúc tạo.

Pseudo-code:

```text
for each content_group:
    create empty sitemap shard
    for each eligible_record in stable_order:
        url = resolve_canonical_url(eligible_record)
        if url is valid and belongs_to_group(url):
            append XML url entry
            if url_count reaches internal_limit
               or uncompressed_bytes approaches size_limit:
                close shard
                create next shard
    close final shard

build sitemap index from generated shard URLs
validate all sitemap files and index
publish files atomically
```

Đây là logic mô tả, không phải mã triển khai hoàn chỉnh. Cần xử lý lỗi dữ liệu, XML escaping, file rỗng, tên shard, quyền truy cập và khả năng rollback.

### Phát hành nguyên tử

Không nên để crawler đọc một sitemap index mới trong khi một nửa sitemap con chưa được ghi xong. Có thể tạo tệp ở vị trí tạm, xác thực tất cả tệp, sau đó đổi tên hoặc cập nhật index theo cách nguyên tử phù hợp với hệ thống lưu trữ.

Nếu dùng object storage/CDN, cần kiểm soát cache và thứ tự phát hành: upload sitemap con trước, xác minh chúng có thể truy cập, rồi mới cập nhật sitemap index. Khi loại sitemap cũ, chỉ gỡ sau khi index mới đã được phục vụ ổn định.

### Quản lý file rỗng và shard cũ

Khi nhóm không còn URL, không nhất thiết giữ một sitemap rỗng được tham chiếu. Cập nhật sitemap index để bỏ tệp không còn dùng. Nếu một shard được thay thế, tránh để index tham chiếu cả bản mới và bản cũ chứa các URL trùng nhau.

## 9. Quản lý `lastmod` chính xác

`lastmod` là thời điểm nội dung của URL được sửa đổi đáng kể. Đây là tín hiệu có ích khi được duy trì chính xác; nó không phải trường để cập nhật theo lịch nhằm yêu cầu crawler quay lại.

### Khi nào nên cập nhật lastmod?

Có thể cập nhật khi:

- Nội dung chính được viết lại hoặc bổ sung thông tin quan trọng.
- Thông số, giá trị hoặc dữ liệu sản phẩm quan trọng thay đổi.
- Chính sách hoặc tài liệu hướng dẫn thay đổi về nội dung.
- Một trang được cập nhật thực chất để phản ánh tình trạng hiện hành.
- Một nội dung được dịch hoặc hiệu chỉnh đáng kể trong phiên bản ngôn ngữ đó.

Không nên cập nhật chỉ vì:

- Sitemap được tạo lại theo lịch.
- Máy chủ deploy phiên bản ứng dụng mới nhưng nội dung trang không đổi.
- Bộ đếm lượt xem hoặc dữ liệu cá nhân hóa thay đổi.
- Một lỗi định dạng nhỏ được sửa mà không ảnh hưởng đáng kể đến nội dung.
- Hệ thống tự động ghi thời điểm build vào tất cả URL.

### Phân biệt lastmod của URL và sitemap index

| Vị trí | Ý nghĩa |
|---|---|
| `lastmod` trong phần tử `url` | Thời điểm nội dung của URL được cập nhật đáng kể. |
| `lastmod` trong phần tử `sitemap` của sitemap index | Thời điểm tệp sitemap con được sửa đổi. |

Hai mốc này không nhất thiết giống nhau. Một sitemap con có thể được tái tạo vì một URL được thêm hoặc xóa, trong khi nhiều URL khác không thay đổi nội dung.

### Định dạng ngày giờ

Có thể dùng ngày ISO như `2026-11-18` hoặc thời điểm có múi giờ như `2026-11-18T10:30:00+07:00`. Chọn một quy ước nhất quán và lưu đúng timezone. Không tạo ngày tương lai hoặc dùng thời điểm không phản ánh dữ liệu thực.

## 10. Sitemap cho website đa ngôn ngữ và hreflang

Website có nhiều phiên bản ngôn ngữ cần giúp công cụ tìm kiếm hiểu quan hệ giữa các URL tương ứng. Sitemap có thể chứa khai báo hreflang qua namespace mở rộng `xhtml`.

### Ví dụ URL tiếng Việt và tiếng Anh

```xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>https://www.example.com/vi/huong-dan/kiem-ke/</loc>
    <xhtml:link rel="alternate" hreflang="vi"
                href="https://www.example.com/vi/huong-dan/kiem-ke/" />
    <xhtml:link rel="alternate" hreflang="en"
                href="https://www.example.com/en/guides/stocktaking/" />
    <xhtml:link rel="alternate" hreflang="x-default"
                href="https://www.example.com/guides/stocktaking/" />
  </url>
  <url>
    <loc>https://www.example.com/en/guides/stocktaking/</loc>
    <xhtml:link rel="alternate" hreflang="vi"
                href="https://www.example.com/vi/huong-dan/kiem-ke/" />
    <xhtml:link rel="alternate" hreflang="en"
                href="https://www.example.com/en/guides/stocktaking/" />
    <xhtml:link rel="alternate" hreflang="x-default"
                href="https://www.example.com/guides/stocktaking/" />
  </url>
</urlset>
```

Ví dụ chỉ minh họa cấu trúc. Trong triển khai thực tế, mỗi URL ngôn ngữ cần có các alternate tương ứng nhất quán, gồm tham chiếu về chính nó và các phiên bản thay thế phù hợp. Chỉ khai báo những phiên bản thực sự tương đương về nội dung/nhiệm vụ; không gắn mọi ngôn ngữ vào cùng một trang chủ chung nếu không tương ứng.

### Sitemap theo ngôn ngữ và hreflang là hai việc riêng

Chia sitemap thành `vi` và `en` giúp quản trị nhóm URL. Hreflang mô tả mối quan hệ giữa các phiên bản ngôn ngữ/thị trường. Chỉ chia sitemap theo thư mục ngôn ngữ không tự tạo ra tín hiệu hreflang.

Nếu website triển khai hreflang trong HTML hoặc HTTP header, cần tránh tạo bộ khai báo mâu thuẫn giữa các phương thức. Chọn cách quản trị có thể duy trì chính xác khi trang mới được xuất bản hoặc dịch.

## 11. Sitemap chuyên biệt và các phần mở rộng

Giao thức sitemap có thể mở rộng cho một số loại nội dung như hình ảnh, video hoặc tin tức. Chỉ dùng khi website có nhu cầu cụ thể và đáp ứng yêu cầu của loại sitemap tương ứng.

### Image sitemap

Có thể bổ sung thông tin hình ảnh nếu hình ảnh quan trọng với nội dung và cần được khám phá. Tuy nhiên, không nên liệt kê mọi ảnh trang trí, ảnh tracking hoặc ảnh không có giá trị. Cần kiểm tra URL ảnh công khai, quyền sử dụng và khả năng truy cập.

### Video sitemap

Video sitemap có thể cung cấp thông tin về video được nhúng hoặc lưu trên website. Cần bảo đảm video có thể truy cập, nội dung trang có video tương ứng và metadata chính xác. Không khai báo video không tồn tại hoặc nội dung không liên quan.

### News sitemap

Website tin tức có thể dùng sitemap tin tức theo yêu cầu riêng của Google News. Phạm vi URL và thời gian bài viết cần tuân thủ hướng dẫn hiện hành. Không dùng news sitemap thay thế sitemap thông thường cho toàn bộ nội dung cũ.

Các phần mở rộng có namespace riêng và yêu cầu dữ liệu khác nhau. Không thêm namespace chỉ để làm tệp XML trông đầy đủ; chỉ triển khai khi nhóm hiểu mục đích và có thể duy trì metadata chính xác.

## 12. Kiểm tra và xác thực sitemap trước khi phát hành

Sitemap cần được kiểm tra cả cú pháp XML lẫn chất lượng URL. XML hợp lệ vẫn có thể chứa hàng nghìn URL sai canonical hoặc trả lỗi.

### Kiểm tra cấu trúc XML

- Tệp được mã hóa UTF-8.
- Có XML declaration phù hợp.
- Phần tử gốc đúng `urlset` hoặc `sitemapindex`.
- Namespace đúng.
- Mọi phần tử mở/đóng hợp lệ.
- Các ký tự đặc biệt được escape.
- `loc` chứa URL tuyệt đối hợp lệ.
- Không có ký tự điều khiển hoặc nội dung HTML lẫn vào XML.

Dùng parser XML hoặc validator phù hợp. Không chỉ mở tệp trên trình duyệt rồi nhìn xem có hiển thị hay không.

### Kiểm tra giới hạn

- Số URL trong mỗi sitemap không vượt 50.000.
- Kích thước mỗi tệp chưa nén không vượt 50 MB.
- Số sitemap con trong sitemap index không vượt 50.000.
- Kích thước sitemap index chưa nén không vượt 50 MB.
- File gzip có thể giải nén và nội dung chưa nén vẫn nằm trong giới hạn.

Nên đặt ngưỡng nội bộ an toàn thấp hơn giới hạn giao thức để có dư địa tăng trưởng.

### Kiểm tra URL

Với toàn bộ URL hoặc mẫu kiểm tra đủ đại diện, xác minh:

- URL đúng host và giao thức.
- URL trả 200, không redirect.
- Canonical trỏ đến chính URL mong muốn.
- Không có `noindex`.
- Robots.txt cho phép crawler truy cập.
- Nội dung thực sự tồn tại và không phải soft 404.
- URL không trùng với URL khác trong cùng sitemap hoặc sitemap khác.
- URL có ngữ cảnh và giá trị phù hợp để index.

Với website rất lớn, có thể kiểm tra tự động theo batch, kết hợp kiểm tra toàn bộ các điều kiện từ database và crawl định kỳ theo mẫu. Các lỗi nghiêm trọng như redirect/noindex trong sitemap nên được phát hiện càng sớm càng tốt.

### Kiểm tra sitemap index

- Mỗi `loc` trỏ đến sitemap con có thể truy cập.
- Sitemap con trả về XML hợp lệ.
- Không tham chiếu tệp đã bị xóa hoặc phiên bản cũ.
- Không có URL sitemap con trùng lặp không cần thiết.
- Số lượng tệp và dung lượng index nằm trong giới hạn.
- Tất cả sitemap thuộc đúng host/phạm vi được quản trị.

### Báo cáo kiểm tra mẫu

| Kiểm tra | Kết quả mong đợi | Khi thất bại |
|---|---|---|
| XML parse | Hợp lệ | Sửa serialization hoặc encoding trước khi gửi. |
| URL count/size | Trong giới hạn | Chia shard và tạo index lại. |
| HTTP status | URL đích trả 200 | Sửa nguồn dữ liệu, redirect hoặc trạng thái nội dung. |
| Canonical | Khớp URL trong sitemap | Sửa canonical hoặc thay URL sitemap. |
| Robots/noindex | Có thể crawl và không noindex nếu mục tiêu index | Điều chỉnh chính sách URL hoặc loại khỏi sitemap. |
| Duplicate | Không có URL lặp không cần thiết | Chuẩn hóa và khử trùng lặp. |
| Lastmod | Có bằng chứng cập nhật | Sửa nguồn dữ liệu hoặc bỏ trường nếu không đáng tin. |
| Sitemap index | Tất cả tệp con hợp lệ và truy cập được | Phát hành lại index sau khi sửa tệp con. |

## 13. Gửi và theo dõi sitemap trong Search Console

Sau khi phát hành, cần thông báo sitemap cho công cụ tìm kiếm và theo dõi trạng thái xử lý. Gửi sitemap là bước khám phá; không phải yêu cầu lập chỉ mục từng URL.

### Khai báo trong robots.txt

Có thể thêm dòng `Sitemap` trong robots.txt để chỉ ra vị trí sitemap index hoặc sitemap chính:

```text
User-agent: *
Disallow: /tai-khoan/

Sitemap: https://www.example.com/sitemap_index.xml
```

Đường dẫn sitemap cần là URL tuyệt đối và có thể truy cập công khai. Nếu có nhiều sitemap index theo host, khai báo phù hợp trong robots.txt của từng host.

### Gửi trong Google Search Console

Trong Search Console, chọn đúng property rồi gửi URL sitemap index hoặc sitemap cần theo dõi. Kiểm tra trạng thái xử lý, thời điểm đọc gần nhất và số URL được phát hiện theo giao diện hiện tại.

Nếu sitemap báo lỗi, mở chi tiết để xác định lỗi truy cập, XML, URL hoặc giới hạn. Không gửi lặp lại liên tục khi nguyên nhân chưa được sửa.

### Phân biệt discovered và indexed

Số URL được phát hiện từ sitemap không đồng nghĩa số URL được lập chỉ mục. Hãy đối chiếu với báo cáo Page indexing và URL Inspection cho các URL quan trọng. Một sitemap có thể được đọc thành công nhưng nhiều URL bên trong vẫn không được index.

### Theo dõi theo nhóm sitemap

Nếu sitemap chia theo loại nội dung, hãy theo dõi riêng:

- Products: số URL được phát hiện, trạng thái index, lỗi redirect/noindex.
- Categories: URL chuẩn, độ bao phủ danh mục và các landing page quan trọng.
- Guides/articles: trạng thái crawl, nội dung mới và URL đã cập nhật.
- Locale: số URL theo ngôn ngữ và tính nhất quán hreflang.
- Static pages: URL pháp lý, giới thiệu và hỗ trợ công khai.

So sánh theo thời gian để nhận ra nhóm nào đột ngột giảm số URL, tăng lỗi hoặc phát sinh nhiều URL ngoài dự kiến.

## 14. Thiết kế quy trình cập nhật sitemap

Sitemap cần được cập nhật cùng vòng đời nội dung. Nếu nhóm chỉ tạo tệp một lần rồi quên, URL cũ sẽ tồn tại trong sitemap và URL mới có thể không được thêm.

### Sự kiện xuất bản

Khi trang mới được xuất bản:

1. Xác định URL chuẩn.
2. Kiểm tra trạng thái công khai và indexability.
3. Thêm vào đúng nhóm sitemap.
4. Cập nhật `lastmod` theo thời điểm xuất bản/nội dung.
5. Cập nhật sitemap index nếu cần tạo shard mới.
6. Xác minh URL trả 200 và canonical phù hợp.

### Sự kiện cập nhật nội dung

Khi nội dung thay đổi đáng kể, cập nhật `lastmod` của URL. Không cần thay đổi vị trí shard nếu khóa phân nhóm ổn định. Nếu tệp sitemap con thay đổi, cập nhật `lastmod` của sitemap con trong sitemap index.

### Sự kiện đổi URL

Khi slug hoặc URL thay đổi:

1. Thiết lập redirect từ URL cũ sang URL mới tương đương.
2. Cập nhật canonical của trang mới.
3. Cập nhật liên kết nội bộ để trỏ trực tiếp đến URL mới.
4. Xóa URL cũ khỏi sitemap.
5. Thêm URL mới vào sitemap phù hợp.
6. Kiểm tra không có chuỗi redirect hoặc vòng lặp.

### Sự kiện gỡ nội dung

Khi trang bị xóa hoặc hết giá trị:

- Loại URL khỏi sitemap.
- Xóa liên kết nội bộ còn trỏ đến URL không tồn tại.
- Chọn 404/410 hoặc redirect đến nội dung thay thế thực sự tương đương.
- Không chuyển hướng tất cả URL bị gỡ về trang chủ.
- Lưu lịch sử nếu cần cho kiểm toán và khôi phục.

### Tạo lại định kỳ và cập nhật theo sự kiện

Website có thể tạo sitemap theo lịch hoặc theo sự kiện. Tạo theo lịch đơn giản nhưng có thể tốn tài nguyên; cập nhật theo sự kiện nhanh hơn nhưng cần xử lý lỗi đồng bộ và tính nhất quán. Nhiều hệ thống kết hợp: cập nhật chỉ mục theo sự kiện và chạy tác vụ kiểm tra/đối soát định kỳ.

## 15. Ví dụ thiết kế sitemap cho website thương mại điện tử

### Bối cảnh giả định

Một website bán thiết bị gia dụng có:

- 120.000 URL sản phẩm đang kinh doanh.
- 3.200 danh mục và landing page thương hiệu.
- 7.500 bài viết và hướng dẫn.
- 180 trang tĩnh và chính sách.
- Hai ngôn ngữ: tiếng Việt và tiếng Anh.
- Một số sản phẩm cũ đã redirect hoặc bị ngừng kinh doanh.
- Các URL lọc theo màu, giá và thương hiệu.

Nhóm SEO muốn theo dõi riêng sản phẩm và nội dung, đồng thời phát hiện nhanh nếu sitemap sản phẩm có nhiều URL lỗi.

### Cấu trúc đề xuất

```text
/sitemap_index.xml
  /sitemaps/vi-products-0001.xml
  /sitemaps/vi-products-0002.xml
  /sitemaps/vi-categories.xml
  /sitemaps/vi-guides.xml
  /sitemaps/vi-static.xml
  /sitemaps/en-products-0001.xml
  /sitemaps/en-products-0002.xml
  /sitemaps/en-categories.xml
  /sitemaps/en-guides.xml
  /sitemaps/en-static.xml
```

Số shard sản phẩm được chọn theo ngưỡng nội bộ khoảng 40.000 URL mỗi tệp để còn dư địa tăng trưởng. URL bộ lọc chỉ được đưa vào sitemap nếu đó là landing page được chọn để index và có nội dung phù hợp. Các tổ hợp lọc tùy ý, tham số tracking, URL redirect và trang noindex bị loại.

### Quy tắc dữ liệu

| Nhóm | Điều kiện đưa vào | Lastmod |
|---|---|---|
| Products | Đang công khai, có URL chuẩn, trang trả 200, không noindex. | Cập nhật khi thông tin sản phẩm quan trọng thay đổi. |
| Categories | Danh mục đang hoạt động, có nội dung và URL chuẩn. | Cập nhật khi cấu trúc hoặc nội dung danh mục thay đổi đáng kể. |
| Guides | Bài đã xuất bản, còn hữu ích và indexable. | Cập nhật khi nội dung chính được sửa đổi. |
| Static | Trang công khai cần được tìm kiếm biết đến. | Cập nhật khi chính sách/nội dung trang thay đổi. |
| Filter landing pages | Chỉ các tổ hợp được quản trị như trang đích riêng. | Theo thay đổi nội dung/nhóm sản phẩm có ý nghĩa. |

### Quy trình phát hành

1. CMS xuất danh sách URL đủ điều kiện theo ngôn ngữ và loại nội dung.
2. Bộ tạo sitemap chia URL sản phẩm theo ID ổn định và ngưỡng nội bộ.
3. Tệp XML được serialize, đếm URL và đo kích thước chưa nén.
4. Validator kiểm tra XML, URL, canonical, robots và trạng thái theo dữ liệu có sẵn.
5. Tải sitemap con lên nơi lưu trữ công khai.
6. Kiểm tra từng tệp con có thể truy cập.
7. Tạo và phát hành sitemap index sau cùng.
8. Search Console được kiểm tra theo từng nhóm sau khi công cụ đọc lại.

### Kết quả mong đợi

Nhóm có thể xác định riêng tình trạng sitemap sản phẩm, danh mục và bài viết. Nếu URL sản phẩm tăng đột ngột hoặc sitemap guides không còn được cập nhật, có thể khoanh vùng pipeline liên quan thay vì rà soát toàn bộ website. Cấu trúc này cũng giúp kiểm tra sự khác biệt giữa các phiên bản ngôn ngữ.

## 16. Những sai lầm thường gặp khi thiết kế sitemap

- **Đưa mọi URL từ database vào sitemap:** bản ghi nháp, redirect, noindex hoặc URL lỗi có thể bị đưa vào. Lọc theo trạng thái xuất bản, canonical và mục tiêu index.
- **Coi sitemap là công cụ bảo đảm index:** sitemap chỉ hỗ trợ khám phá. Kiểm tra nội dung, canonical và khả năng truy cập riêng.
- **Đưa URL redirect vào sitemap:** công cụ nhận URL trung gian thay vì đích chuẩn. Cập nhật sang URL cuối.
- **Đưa URL canonical khác vào sitemap:** tạo tín hiệu mâu thuẫn. Chỉ liệt kê URL chuẩn mong muốn.
- **Đưa URL noindex vào sitemap:** website vừa yêu cầu không index vừa đề xuất URL để index. Đồng bộ chính sách.
- **Chia sitemap theo quá nhiều nhóm nhỏ:** tăng chi phí quản trị mà không giúp phân tích. Chỉ tách khi có lý do vận hành.
- **Để một sitemap vượt giới hạn:** tệp có thể không được xử lý đúng. Theo dõi số URL và byte chưa nén, chia shard sớm.
- **Chỉ đo kích thước file gzip:** giới hạn kích thước áp dụng cho nội dung chưa nén. Kiểm tra cả bản giải nén.
- **Đưa URL nhiều host vào tệp mà không xét phạm vi:** có thể vi phạm quy tắc vị trí/host hoặc gửi sitemap. Quản trị theo host và xác minh property.
- **Cập nhật lastmod mỗi lần build:** làm tín hiệu không phản ánh nội dung. Dùng timestamp của thay đổi có ý nghĩa.
- **Dùng sitemap index lồng nhau:** sitemap index trỏ đến sitemap con, không dùng như một tầng chỉ mục lồng tiếp. Thiết kế một cấp index phù hợp.
- **Không cập nhật sitemap khi đổi URL:** URL cũ tiếp tục được khai báo và URL mới có thể thiếu. Đồng bộ redirect, canonical, inlink và sitemap.
- **Tạo file mới nhưng quên cập nhật sitemap index:** sitemap con không được tham chiếu từ điểm vào chính. Phát hành index sau khi file con đã sẵn sàng.
- **Xóa sitemap cũ trước khi index mới ổn định:** có thể tạo khoảng trống tham chiếu. Dùng quy trình phát hành nguyên tử.
- **Nhầm lastmod URL với lastmod sitemap:** hai trường mô tả hai đối tượng khác nhau. Ghi đúng mốc cho từng cấp.
- **Chỉ kiểm tra XML parse:** cú pháp hợp lệ không có nghĩa URL hợp lệ. Kiểm tra HTTP, canonical, robots, noindex và nội dung.
- **Không theo dõi từng nhóm:** lỗi trong một pipeline có thể bị che bởi số tổng. Dùng nhóm sitemap có ý nghĩa và so sánh theo thời gian.

## 17. Checklist thiết kế, phát hành và vận hành

### Thiết kế nhóm URL

- [ ] Đã xác định host, ngôn ngữ và loại nội dung trong phạm vi.
- [ ] Có tiêu chí rõ để chọn URL đủ điều kiện.
- [ ] URL redirect, lỗi, noindex, canonical khác và URL riêng tư được xử lý.
- [ ] Nhóm sitemap phản ánh template hoặc quy trình vận hành có ý nghĩa.
- [ ] Không tạo quá nhiều sitemap nhỏ không cần thiết.
- [ ] Mỗi URL có một vị trí quản trị chính trong cấu trúc sitemap.

### Cấu trúc và giới hạn

- [ ] Sitemap URL dùng `urlset` và namespace đúng.
- [ ] Sitemap index dùng `sitemapindex` và chỉ tham chiếu sitemap con.
- [ ] `loc` là URL tuyệt đối và đúng host/phạm vi.
- [ ] XML dùng UTF-8 và escape ký tự đúng.
- [ ] Mỗi sitemap không vượt 50.000 URL hoặc 50 MB chưa nén.
- [ ] Sitemap index không vượt 50.000 sitemap con hoặc 50 MB chưa nén.
- [ ] Shard được chia trước khi chạm giới hạn.
- [ ] Tệp gzip được kiểm tra sau giải nén.

### Dữ liệu và lastmod

- [ ] URL trong sitemap là canonical mong muốn.
- [ ] URL trả 200 và không có noindex.
- [ ] URL có thể crawl và nội dung thực sự tồn tại.
- [ ] Không có URL trùng lặp hoặc biến thể tracking không cần thiết.
- [ ] `lastmod` phản ánh thay đổi nội dung có ý nghĩa.
- [ ] `lastmod` của sitemap index phản ánh thời điểm tệp con thay đổi.
- [ ] Hreflang được khai báo nhất quán nếu sử dụng.

### Phát hành và theo dõi

- [ ] Tệp con được tải lên và xác minh trước khi cập nhật index.
- [ ] Sitemap index tham chiếu đúng các tệp hiện hành.
- [ ] Robots.txt khai báo đúng sitemap chính nếu áp dụng.
- [ ] Sitemap được gửi trong đúng Search Console property.
- [ ] Trạng thái đọc sitemap và URL được phát hiện được theo dõi.
- [ ] Page indexing được đối chiếu với tập URL mục tiêu.
- [ ] Có cảnh báo khi số URL hoặc lỗi trong nhóm thay đổi bất thường.
- [ ] Có quy trình cập nhật khi xuất bản, đổi URL và gỡ nội dung.

## 18. Bài tập thực hành

### Bối cảnh

Một website thương mại điện tử có 95.000 URL sản phẩm, 2.400 danh mục, 5.600 bài hướng dẫn và hai phiên bản ngôn ngữ. Sitemap hiện tại gồm một tệp sản phẩm, một tệp bài viết và một sitemap index. Báo cáo kiểm tra cho thấy:

- Sitemap sản phẩm có 72.000 URL.
- 6.500 URL trong sitemap sản phẩm trả 301 đến model thay thế.
- 2.100 URL có `noindex` do sản phẩm đã hết kinh doanh.
- Một số URL chứa `utm_source` và tham số sắp xếp.
- `lastmod` của toàn bộ sản phẩm được cập nhật mỗi đêm dù nhiều trang không đổi.
- Sitemap index chưa có sitemap danh mục và sitemap tiếng Anh.
- Nhóm nội dung muốn theo dõi riêng sản phẩm, danh mục và bài hướng dẫn.

Các số liệu trên là dữ liệu giả định cho bài tập. Người học cần đưa ra quyết định dựa trên mục tiêu index và quy tắc sitemap, không coi tất cả URL hiện có là URL bắt buộc giữ lại.

### Nhiệm vụ

1. Xác định lỗi về giới hạn số URL và các vấn đề chất lượng trong sitemap hiện tại.
2. Thiết kế cấu trúc sitemap index và các sitemap con theo loại nội dung/ngôn ngữ.
3. Đề xuất cách chia shard sản phẩm và ngưỡng nội bộ để có dư địa tăng trưởng.
4. Xác định cách xử lý URL redirect, noindex, UTM và tham số sắp xếp.
5. Đề xuất quy tắc `lastmod` cho sản phẩm và bài viết.
6. Nêu cách đưa URL danh mục và phiên bản tiếng Anh vào sitemap.
7. Viết một ví dụ XML sitemap URL và một ví dụ sitemap index phù hợp.
8. Thiết kế các bước validate XML, URL, canonical, robots và kích thước.
9. Xây quy trình phát hành tệp con và cập nhật sitemap index.
10. Đề xuất chỉ số theo dõi trong Search Console sau khi gửi sitemap mới.

### Sản phẩm cần nộp

- Sơ đồ sitemap index và sitemap con.
- Ma trận điều kiện URL được đưa vào từng nhóm.
- Ví dụ XML `urlset` và `sitemapindex`.
- Quy tắc shard và `lastmod`.
- Checklist validation và phát hành.
- Bộ chỉ số theo dõi theo nhóm URL.

### Gợi ý tự đối chiếu

Một lời giải tốt phải chia sitemap sản phẩm vì tệp hiện tại vượt giới hạn 50.000 URL; đồng thời loại URL redirect, noindex và biến thể không cần thiết. Sitemap index cần tham chiếu sitemap con theo nhóm có ý nghĩa, bao gồm danh mục và ngôn ngữ tiếng Anh nếu các URL đó đủ điều kiện. `lastmod` phải dựa trên thay đổi thực tế. Quy trình phát hành cần xác minh các tệp con trước khi cập nhật sitemap index.

## 19. Tự kiểm tra kiến thức

1. XML sitemap và sitemap index khác nhau ở mục đích nào?
2. Vì sao sitemap không thay thế liên kết nội bộ?
3. Những điều kiện nào thường cần có trước khi đưa URL vào sitemap indexable?
4. Vì sao URL redirect, noindex và canonical khác không nên được liệt kê như URL mục tiêu?
5. Các cách phân nhóm sitemap nào phù hợp với website lớn?
6. Giới hạn số URL và kích thước của sitemap là bao nhiêu?
7. Vì sao phải kiểm tra kích thước chưa nén ngay cả khi dùng gzip?
8. Phần tử gốc của sitemap URL và sitemap index là gì?
9. `lastmod` trong URL entry khác `lastmod` trong sitemap index như thế nào?
10. Làm thế nào chia shard ổn định khi website liên tục thêm sản phẩm?
11. Chia sitemap theo ngôn ngữ có tự động tạo hreflang không?
12. Cần kiểm tra những gì ngoài cú pháp XML trước khi phát hành?
13. Vì sao nên tải sitemap con trước rồi mới cập nhật sitemap index?
14. Làm thế nào dùng Search Console để theo dõi từng nhóm sitemap?

Người học đạt yêu cầu khi có thể thiết kế cấu trúc sitemap theo nhóm URL, tạo XML hợp lệ, chia shard đúng giới hạn và xây quy trình cập nhật/kiểm tra có thể vận hành lâu dài.

## 20. Nguyên tắc áp dụng vào Robots và Sitemap

Hãy bắt đầu bằng việc xác định tập URL chuẩn mà website muốn công cụ tìm kiếm xem xét. Loại URL lỗi, redirect, noindex, bản sao canonical và biến thể không tạo giá trị; sau đó phân nhóm URL theo loại nội dung, template, ngôn ngữ hoặc host khi điều đó giúp vận hành và chẩn đoán.

Tạo sitemap URL bằng XML hợp lệ, dùng URL tuyệt đối và quản lý `lastmod` theo thay đổi nội dung thực tế. Khi nhóm vượt giới hạn, chia shard ổn định và liệt kê các tệp con trong sitemap index. Phát hành tệp con trước, xác minh khả năng truy cập rồi cập nhật index. Duy trì robots.txt, canonical, liên kết nội bộ và sitemap như các tín hiệu có vai trò khác nhau nhưng nhất quán.

Sau khi gửi sitemap, theo dõi trạng thái xử lý và đối chiếu số URL được phát hiện với báo cáo lập chỉ mục của nhóm URL mục tiêu. Một sitemap tốt không phải tệp có nhiều URL nhất; đó là danh sách rõ ràng, chính xác và được cập nhật đáng tin cậy, giúp công cụ tìm kiếm khám phá đúng nội dung khi website tiếp tục mở rộng.

## 21. Tài liệu tham khảo

- Google Search Central, [Build and submit a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap): tiêu chí chọn URL, vị trí sitemap, giới hạn kích thước và cách gửi sitemap.
- Google Search Central, [Manage your sitemaps with a sitemap index file](https://developers.google.com/search/docs/crawling-indexing/sitemaps/large-sitemaps): cấu trúc sitemap index, giới hạn và quy tắc vị trí các sitemap con.
- Sitemap Protocol, [Sitemaps XML format](https://www.sitemaps.org/protocol.html): cấu trúc XML, namespace và giới hạn giao thức.
