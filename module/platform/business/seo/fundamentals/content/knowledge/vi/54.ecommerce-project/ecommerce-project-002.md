# Bàn giao dự án thương mại điện tử bằng bảng bộ lọc, URL lập chỉ mục và đối chiếu nguồn cấp sản phẩm

Một dự án SEO thương mại điện tử thường liên quan đồng thời tới cấu trúc danh mục, bộ lọc sản phẩm, URL, dữ liệu sản phẩm, nguồn cấp cho kênh bán hàng, nội dung trang chi tiết và quy trình vận hành. Nếu các nhóm chỉ bàn giao danh sách URL hoặc một file feed mà không có quy tắc quyết định, đội phát triển khó biết URL nào cần được lập chỉ mục, đội catalog không biết dữ liệu nào là nguồn chuẩn, còn SEO không có cách xác nhận thay đổi đã được triển khai đúng.

Bàn giao dự án cần biến chiến lược thành các tài liệu và tiêu chí có thể thực hiện, kiểm tra và duy trì. Ba sản phẩm cốt lõi của bài học là: bảng bộ lọc mô tả cách mỗi thuộc tính và tổ hợp thuộc tính hoạt động; ma trận URL lập chỉ mục xác định loại URL nào được phép xuất hiện trong tìm kiếm và vì sao; bảng đối chiếu nguồn cấp sản phẩm phát hiện khác biệt giữa catalog, trang website và feed phân phối. Chúng cần dùng chung product ID, market, taxonomy và quy tắc URL để tránh mỗi nhóm quản lý một phiên bản sự thật khác nhau.

Bài học thuộc phạm vi SEO_FUNDAMENTALS: xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra crawl/index; tối ưu theo thị trường; đo hiệu quả và chẩn đoán biến động. Nội dung hướng dẫn cách chuẩn bị gói bàn giao, xác định nguồn dữ liệu, xây filter matrix, đưa ra quyết định indexability, đối chiếu product feed, tổ chức QA, phân công owner và nghiệm thu sau phát hành. Các ngưỡng và dữ liệu trong ví dụ là giả định để minh họa; dự án thực tế cần hiệu chỉnh theo catalog, nhu cầu, nền tảng và chính sách từng thị trường.

## 1. Mục tiêu của gói bàn giao SEO e-commerce

Bàn giao tốt phải giúp nhóm nhận việc trả lời được năm câu hỏi:
1. Người dùng tìm gì và những nhóm sản phẩm nào cần được khám phá?
2. Bộ lọc nào tạo trải nghiệm hữu ích và bộ lọc nào có thể tạo URL?
3. URL nào đủ điều kiện index, URL nào chỉ phục vụ thao tác lọc?
4. Dữ liệu trên trang sản phẩm, catalog và feed có nhất quán không?
5. Ai thực hiện, ai phê duyệt, kiểm tra bằng cách nào và theo dõi kết quả ở đâu?

### Các deliverable tối thiểu

- Project brief: mục tiêu, phạm vi, thị trường, giả định và ràng buộc.
- Search demand map: nhóm truy vấn, intent, category và cơ hội landing page.
- Filter matrix: thuộc tính, giá trị, tổ hợp và hành vi URL.
- URL indexability matrix: quy tắc index, canonical, robots, sitemap và internal links.
- Product data dictionary: định nghĩa trường và nguồn dữ liệu chuẩn.
- Feed reconciliation report: chênh lệch giữa catalog, website và feed.
- Technical/content tickets: thay đổi cần triển khai, owner và acceptance criteria.
- QA evidence: URL mẫu, kết quả crawl, kiểm tra feed và lỗi còn mở.
- Monitoring plan: metric, alert, baseline và người nhận.
- Handover record: quyết định, ngoại lệ, rủi ro và người tiếp nhận.

Không coi một bảng tính đã gửi qua email là hoàn tất bàn giao. Deliverable cần có phiên bản, owner, ngày cập nhật, nguồn dữ liệu và trạng thái phê duyệt.

## 2. Xác định phạm vi và kết quả dự án

Trước khi thiết kế bộ lọc hoặc thay đổi URL, thống nhất phạm vi website và kết quả kinh doanh.

### Phạm vi cần ghi

- Domain, subdomain và market.
- Ngôn ngữ, currency và catalog.
- Category hoặc business line được triển khai.
- Loại trang: category, subcategory, product detail, brand, collection.
- Bộ lọc đang có và bộ lọc dự kiến.
- Feed hoặc kênh phân phối sản phẩm liên quan.
- Nền tảng CMS, commerce platform, PIM, ERP và feed management.
- Giới hạn kỹ thuật, pháp lý, tồn kho và vận hành.
- Ngày freeze, release window và mốc nghiệm thu.

### Mục tiêu nên đo được

Ví dụ:
- Tăng organic clicks cho nhóm category có nhu cầu đã xác nhận.
- Tăng tỷ lệ sản phẩm đủ điều kiện được crawl và index.
- Giảm số URL filter trùng lặp hoặc không có giá trị.
- Giảm chênh lệch giá và availability giữa website và feed.
- Rút ngắn thời gian cập nhật khi giá, tồn kho hoặc URL thay đổi.
- Tăng organic landing sessions dẫn tới product views và giao dịch.

Không đặt mục tiêu “index tất cả sản phẩm và bộ lọc”. Mục tiêu cần cân bằng nhu cầu tìm kiếm, nguồn cung, chất lượng trang và khả năng crawl.

## 3. Lập bản đồ hệ thống và nguồn dữ liệu

Một dự án e-commerce có thể có nhiều hệ thống cùng chứa thông tin về sản phẩm. Trước khi đối chiếu, xác định dữ liệu nào đến từ đâu và ai chịu trách nhiệm.

### Hệ thống thường gặp

| Hệ thống | Vai trò | Dữ liệu thường quản lý |
|---|---|---|
| PIM | Quản lý thông tin sản phẩm | Tên, mô tả, brand, thuộc tính, mã định danh |
| ERP | Vận hành và tài chính | SKU, giá, tồn kho, trạng thái kinh doanh |
| Commerce platform | Website bán hàng | Product page, variants, cart, availability |
| CMS | Nội dung và landing pages | Category copy, guides, campaign content |
| Feed manager | Tạo feed cho kênh phân phối | Mapping, rules, channel attributes |
| Analytics | Đo hành vi | Sessions, product views, add-to-cart, purchases |
| Search Console | Đo hiệu suất tìm kiếm | Clicks, impressions, CTR, position |
| Warehouse | Hợp nhất dữ liệu | Snapshot, reconciliation và báo cáo |

### Xác định system of record theo từng trường

Không mặc định một hệ thống là nguồn chuẩn cho mọi dữ liệu. Ví dụ:
- Product ID/SKU: PIM hoặc ERP theo kiến trúc.
- Giá bán thực tế: commerce/ERP theo quy tắc thị trường.
- Availability: inventory service hoặc commerce platform.
- Nội dung biên tập: PIM hoặc CMS.
- Canonical URL: quy tắc routing của website.
- Product title/description trong feed: mapping từ catalog, có thể được chuẩn hóa theo channel.
- Clicks/impressions: Search Console.

Tài liệu bàn giao cần ghi nguồn chuẩn cho từng trường, nguồn đồng bộ, độ trễ cho phép và owner xử lý khi xung đột.

## 4. Xây dựng data dictionary dùng chung

Data dictionary ngăn các nhóm dùng cùng một tên trường nhưng hiểu khác nhau.

### Trường dữ liệu sản phẩm thường gặp

| Field | Định nghĩa | Ví dụ |
|---|---|---|
| product_id | ID ổn định của sản phẩm | P-10025 |
| variant_id | ID của biến thể | P-10025-BLK-M |
| sku | Mã quản lý hàng | SKU-10025-BM |
| gtin | Mã định danh thương mại nếu có | Chuỗi mã hợp lệ |
| mpn | Mã nhà sản xuất nếu có | MPN-25 |
| brand | Thương hiệu | Acme |
| title | Tên sản phẩm | Áo khoác chạy bộ |
| description | Mô tả sản phẩm | Chất liệu, tính năng, cách dùng |
| category_id | Mã taxonomy | apparel-running |
| market | Thị trường | vi-vn |
| currency | Đơn vị tiền | VND |
| price | Giá hiện tại | 1.290.000 |
| availability | Trạng thái bán | in_stock |
| condition | Tình trạng | new |
| canonical_url | URL chính của sản phẩm | URL tuyệt đối |
| image_url | Ảnh đại diện | URL ảnh |
| updated_at | Lần cập nhật nguồn | Timestamp |

### Định nghĩa phải bao gồm

- Kiểu dữ liệu và format.
- Giá trị được phép.
- Field bắt buộc hay tùy chọn theo loại sản phẩm/kênh.
- Nguồn chuẩn.
- Quy tắc chuyển đổi.
- Timezone và currency.
- Quy tắc null/unknown.
- Validation và owner.

Không tự tạo GTIN, MPN hoặc brand để lấp trường trống. Mã định danh phải đến từ nguồn hợp lệ.

## 5. Nối SEO với nhu cầu tìm kiếm và taxonomy sản phẩm

Filter matrix không nên được thiết kế chỉ từ những thuộc tính có sẵn trong database. Cần hiểu người dùng tìm sản phẩm theo cách nào và trang nào có thể đáp ứng intent đó.

### Nguồn nghiên cứu

- Query và landing page trong Search Console.
- Keyword research theo category và market.
- Search nội bộ trên website.
- Bộ lọc được sử dụng trong analytics.
- Dữ liệu bán hàng và tìm kiếm không có kết quả.
- SERP quan sát theo thiết bị và quốc gia.
- Câu hỏi của khách hàng và dữ liệu hỗ trợ.

### Nhóm intent

- Category discovery: tìm một nhóm sản phẩm.
- Attribute discovery: tìm theo thương hiệu, màu, kích thước hoặc tính năng.
- Price intent: tìm trong khoảng giá.
- Use-case intent: tìm theo mục đích sử dụng.
- Brand intent: tìm sản phẩm của thương hiệu cụ thể.
- Product intent: tìm model hoặc SKU cụ thể.
- Transactional intent: so sánh giá, availability hoặc điều kiện giao hàng.

### Ánh xạ truy vấn

Mỗi query cluster cần được nối với:
- Category hoặc collection phù hợp.
- Thuộc tính có ý nghĩa.
- Market/language.
- Loại trang nên phục vụ.
- URL hiện tại hoặc URL đề xuất.
- Nhu cầu và mức cạnh tranh.
- Dữ liệu sản phẩm có đủ để tạo trang hữu ích không.

Một thuộc tính có thể phổ biến trong catalog nhưng không có nhu cầu tìm kiếm đáng kể. Ngược lại, một intent quan trọng có thể cần tạo taxonomy hoặc nội dung bổ sung thay vì chỉ thêm filter.

## 6. Phân loại thuộc tính và giá trị bộ lọc

Trước khi quyết định URL, lập danh mục tất cả thuộc tính mà người dùng có thể lọc.

### Nhóm thuộc tính thường gặp

- Brand.
- Category/subcategory.
- Price range.
- Color.
- Size.
- Material.
- Product type.
- Compatibility.
- Rating.
- Availability.
- Promotion.
- Shipping/fulfillment.
- Use case.
- Technical specifications.

### Thuộc tính có thể thay đổi

- Price.
- Stock.
- Promotion.
- Rating.
- Delivery estimate.
- New/featured status.

Các thuộc tính biến động nhanh cần cân nhắc kỹ trước khi dùng làm landing URL indexable. Nếu trang thay đổi liên tục hoặc thường rỗng, giá trị tìm kiếm và khả năng duy trì sẽ thấp.

### Chuẩn hóa giá trị

- Dùng taxonomy ID thay vì nhãn hiển thị làm khóa.
- Chuẩn hóa synonym và cách viết.
- Xác định thứ tự giá trị.
- Phân biệt màu hiển thị và mã màu nội bộ.
- Chuẩn hóa đơn vị kích thước.
- Định nghĩa khoảng giá theo currency/market.
- Xử lý sản phẩm có nhiều giá trị thuộc tính.

## 7. Thiết kế filter matrix

Filter matrix là tài liệu trung tâm để SEO, product, UX và engineering thống nhất hành vi của từng filter.

### Các cột nên có

| Cột | Mục đích |
|---|---|
| filter_id | Mã ổn định |
| category_scope | Category áp dụng |
| attribute | Thuộc tính |
| allowed_values | Giá trị hợp lệ |
| user_label | Nhãn người dùng thấy |
| query_cluster | Nhu cầu tìm kiếm liên quan |
| combination_rule | Có thể kết hợp với filter nào |
| url_behavior | Path, query parameter hoặc UI state |
| indexability | Index, noindex hoặc không tạo URL crawlable |
| canonical_rule | URL canonical dự kiến |
| robots_rule | Crawl policy |
| inventory_threshold | Điều kiện nguồn cung nội bộ |
| content_requirement | Nội dung bổ sung cần có |
| sitemap_policy | Có đưa vào sitemap không |
| owner | Người chịu trách nhiệm |
| qa_case | Test case cần chạy |

### Ví dụ filter matrix rút gọn

| Category | Filter | Giá trị | URL behavior | Index policy |
|---|---|---|---|---|
| Running shoes | Brand | Acme | Path landing được quản lý | Allowlist nếu có demand và nguồn cung |
| Running shoes | Color | Black | Query parameter | Thường không index mặc định |
| Running shoes | Size | 40, 41, 42 | UI state hoặc parameter | Không index mặc định |
| Running shoes | Price | Range | Query parameter | Không index mặc định |
| Running shoes | Brand + color | Acme + black | Combination | Chỉ index nếu được duyệt riêng |
| Running shoes | Sort | Price ascending | Parameter | Không tạo URL index riêng |
| Running shoes | Availability | In stock | Dynamic filter | Thường không index mặc định |

Bảng là ví dụ. Không có quy tắc rằng mọi brand filter phải index hoặc mọi color filter phải noindex. Quyết định cần dựa trên demand, distinctness, inventory, stability và giá trị người dùng.

## 8. Đánh giá tổ hợp filter trước khi tạo landing page

Số tổ hợp có thể tăng theo cấp số nhân. Nếu có 8 brand, 12 color, 10 size và 6 khoảng giá, hệ thống có thể tạo ra hàng nghìn tổ hợp dù chỉ một phần nhỏ có nhu cầu.

### Các tiêu chí đánh giá

1. Search demand: có nhóm truy vấn rõ không?
2. Distinctness: kết quả có khác biệt đủ đáng kể không?
3. Supply: có đủ sản phẩm phù hợp không?
4. Stability: nguồn cung có duy trì đủ lâu không?
5. Usefulness: trang có giúp người dùng chọn sản phẩm không?
6. Content: có thể cung cấp title, heading và nội dung riêng không?
7. Maintenance: có owner duy trì taxonomy và nội dung không?
8. Technical cost: số URL và crawl load có hợp lý không?

### Quy tắc allowlist

Chỉ những tổ hợp được đánh giá và phê duyệt mới trở thành landing page indexable. Danh sách allowlist cần có:
- Combination ID.
- Category.
- Giá trị thuộc tính.
- URL đích.
- Query cluster.
- Ngày hiệu lực.
- Owner.
- Điều kiện giữ hoặc loại khỏi allowlist.

### Ngưỡng nguồn cung

Có thể dùng ngưỡng số sản phẩm tối thiểu làm guardrail, nhưng không dùng một con số cố định cho mọi category. Một trang chuyên biệt với ít sản phẩm có thể hữu ích nếu sản phẩm hiếm và intent rõ; một trang có nhiều sản phẩm nhưng trùng lặp có thể vẫn không có giá trị riêng.

## 9. Ma trận quyết định URL indexability

Filter matrix mô tả bộ lọc; URL indexability matrix mô tả cách công cụ tìm kiếm xử lý từng loại URL.

### Các loại URL phổ biến

| Page/URL type | Index policy gợi ý | Canonical | Sitemap |
|---|---|---|---|
| Homepage | Index | Self canonical | Có |
| Category landing | Index nếu hữu ích | Self canonical | Có |
| Subcategory | Index nếu distinct | Self canonical | Có |
| Approved facet landing | Index theo allowlist | Self canonical | Có |
| Unapproved facet combination | Không index | Theo quy tắc duplicate nếu phù hợp | Không |
| Sort parameter | Không tạo index URL | URL không sort nếu nội dung tương đương | Không |
| Tracking parameter | Không tạo index URL | URL sạch | Không |
| Internal search result | Thường không index | Theo policy tìm kiếm nội bộ | Không |
| Product detail | Index nếu hợp lệ và hữu ích | URL sản phẩm chính | Có |
| Variant URL | Theo mô hình biến thể và nội dung khác biệt | URL chính hoặc self canonical theo thiết kế | Theo policy |
| Pagination page | Xử lý theo nội dung và khả năng khám phá | Không mặc định canonical tất cả về trang 1 | Thường không cần sitemap riêng |
| Empty result | Không tạo landing index mỏng | Theo loại URL | Không |
| Discontinued product | Giữ, redirect hoặc remove theo giá trị | Theo quyết định lifecycle | Theo policy |

### Các trạng thái indexability

Dùng thuật ngữ rõ:
- Indexable: trang được phép index và có giá trị.
- Crawlable but noindex: crawler cần truy cập để đọc chỉ thị noindex.
- Blocked: robots chặn crawl; crawler không thể đọc nội dung trang để thấy canonical/noindex mới.
- Redirected: URL chuyển tới URL đích.
- Removed: trả 404/410 khi không còn nội dung.
- Canonicalized: URL là bản trùng/biến thể và tín hiệu canonical hướng tới phiên bản ưu tiên.

Không dùng robots.txt như cách thay thế noindex. Nếu cần Google thấy noindex hoặc canonical trên một URL, URL phải crawl được để crawler đọc chỉ thị.

## 10. Quyết định canonical cho URL filter

Canonical là tín hiệu hợp nhất URL trùng hoặc rất tương tự. Không nên dùng nó như công cụ gom mọi filter về category gốc.

### Trường hợp có thể canonical về URL sạch

- Tracking parameters không thay đổi nội dung.
- Tham số sort chỉ thay đổi thứ tự nhưng tập sản phẩm tương đương.
- Tham số UI không tạo nội dung độc lập.
- Các biến thể URL khác nhau do thứ tự query parameter nhưng nội dung giống nhau.

### Trường hợp cần đánh giá riêng

- Brand filter tạo tập sản phẩm rõ và có landing page được duyệt.
- Category + brand có intent riêng.
- Variant product có nội dung, giá hoặc availability riêng.
- Filter thay đổi đáng kể tập kết quả và mục tiêu người dùng.

Nếu trang facet có giá trị độc lập và được chọn làm landing page, hãy dùng URL ổn định, nội dung riêng và canonical tự tham chiếu theo policy. Nếu một trang khác biệt đáng kể nhưng bị canonical về category gốc, công cụ tìm kiếm có thể bỏ qua URL facet đó.

## 11. Robots, noindex và crawl policy

Bảng bàn giao cần phân biệt mục tiêu index và mục tiêu crawl.

### Noindex

Dùng khi trang có thể crawl nhưng không cần xuất hiện trong index. Crawler phải truy cập được để đọc meta robots hoặc X-Robots-Tag.

### Robots.txt

Dùng để quản lý crawl ở cấp host/path theo chiến lược crawl. Không chặn một URL trước khi crawler đọc được noindex hoặc canonical mà website cần truyền tải.

### Crawl policy cho faceted URLs

- Xác định nhóm parameter có thể tạo vô số tổ hợp.
- Giảm liên kết crawlable tới tổ hợp không cần thiết.
- Dùng URL chuẩn hóa và trạng thái UI phù hợp.
- Theo dõi crawl logs và URL discovery.
- Thử nghiệm thay đổi theo từng nhóm.
- Đánh giá tác động tới khả năng khám phá sản phẩm.

### Ghi rõ trong ma trận

Mỗi quy tắc cần có:
- URL pattern.
- Cách crawler có thể phát hiện.
- Chỉ thị robots/noindex.
- Canonical target.
- Kết quả mong muốn.
- Test URL và bằng chứng QA.

## 12. Xử lý sort, pagination và tracking parameters

Các tham số này thường tạo nhiều URL nhưng không nhất thiết tạo nội dung tìm kiếm mới.

### Sort

Sắp xếp theo giá, tên hoặc mức độ phổ biến thường thay đổi thứ tự sản phẩm. Nếu tập sản phẩm không đổi, URL sort thường không cần index riêng; canonical có thể hướng về URL không sort theo quy tắc đã thống nhất.

### Pagination

Trang 2, 3, 4 có thể chứa các sản phẩm khác nhau và giúp crawler khám phá sản phẩm sâu. Không mặc định canonical tất cả về trang 1 nếu nội dung không tương đương. Duy trì liên kết crawlable và quy tắc URL rõ.

### Tracking parameters

UTM và các tham số đo lường không nên tạo bản URL index riêng. Canonical và internal links nên dùng URL sạch; hệ thống analytics vẫn có thể ghi nhận campaign parameters ở request.

### Parameter order

URL có brand=acme và color=black không nên tạo hai trạng thái riêng chỉ vì thứ tự tham số khác nhau. Chuẩn hóa thứ tự và encoding.

## 13. Thiết kế URL cho product variants

Sản phẩm có biến thể màu, kích thước, dung lượng hoặc cấu hình có thể dùng một URL hay nhiều URL tùy trải nghiệm và nội dung.

### Một URL cho nhiều variants

Phù hợp khi:
- Các biến thể là lựa chọn trong cùng sản phẩm.
- Nội dung chính giống nhau.
- Người dùng chọn variant trong trang.
- Không có nhu cầu tìm kiếm riêng đáng kể cho từng variant.

### URL riêng cho variant

Có thể phù hợp khi:
- Variant có nhu cầu tìm kiếm riêng.
- Giá, availability hoặc nội dung khác biệt đáng kể.
- Người dùng cần chia sẻ trực tiếp lựa chọn.
- URL có thể duy trì ổn định.
- Có quy tắc canonical và structured data nhất quán.

### Bảng quyết định

Ghi rõ product_id, variant_id, URL, canonical target, indexability, availability và sitemap eligibility. Không tạo URL indexable cho mọi tổ hợp biến thể nếu chúng chỉ khác trạng thái UI.

## 14. Quản lý product lifecycle và discontinued products

Trang sản phẩm không chỉ có trạng thái còn hàng/hết hàng. Cần phân biệt các trạng thái kinh doanh.

### Trạng thái gợi ý

- Draft.
- Active.
- In stock.
- Out of stock.
- Temporarily unavailable.
- Preorder.
- Discontinued.
- Replaced.
- Archived.
- Removed.

### Quyết định SEO

- Hết hàng tạm thời: thường giữ trang nếu sản phẩm vẫn có thể quay lại; hiển thị trạng thái chính xác và lựa chọn thay thế.
- Ngừng bán nhưng có giá trị thông tin/backlink: cân nhắc giữ trang archive, cập nhật rõ trạng thái và sản phẩm thay thế.
- Có sản phẩm thay thế tương đương: cân nhắc redirect khi URL cũ thực sự được thay thế.
- Không còn giá trị và không có thay thế: trả 404/410 theo policy.
- Không canonical mọi sản phẩm đã ngừng bán về category chung.

### Tránh thông tin sai

Không giữ giá cũ như giá đang bán. Không để nút mua hoạt động khi sản phẩm không còn khả dụng. Không đánh dấu availability trong structured data hoặc feed khác với thực tế.

## 15. Đối chiếu nguồn cấp sản phẩm: mục tiêu và phạm vi

Product feed có thể phục vụ quảng cáo mua sắm, marketplace, affiliate hoặc đối tác phân phối. Feed không thay thế nội dung trang sản phẩm và không phải nguồn duy nhất cho SEO organic.

### Mục tiêu reconciliation

- Xác định sản phẩm có trong catalog nhưng thiếu trên website/feed.
- Phát hiện URL feed không khớp canonical URL.
- So sánh title, brand, ID, GTIN/MPN.
- So sánh price, currency và sale price.
- So sánh availability và condition.
- Kiểm tra image URL và trang đích.
- Phát hiện dữ liệu cũ hoặc đồng bộ trễ.
- Xác định lỗi mapping theo market/channel.

### Ba lớp cần đối chiếu

1. **Master catalog:** dữ liệu chuẩn từ PIM/ERP/commerce.
2. **Landing page:** nội dung và trạng thái người dùng thấy trên website.
3. **Channel feed:** dữ liệu gửi tới kênh phân phối.

Có thể thêm lớp Merchant Center/feed diagnostics để xem lỗi xử lý của kênh. Một feed hợp lệ về cú pháp vẫn có thể sai so với landing page.

## 16. Xây dựng field mapping giữa catalog, website và feed

Mỗi trường cần chỉ rõ nguồn chuẩn, mapping và cách so sánh.

### Ví dụ field mapping

| Business field | Master source | Website field | Feed field | Reconciliation |
|---|---|---|---|---|
| Product ID | PIM/ERP | data attribute/internal ID | id | Exact match |
| Title | PIM + editorial rules | H1/title | title | Normalized text comparison |
| Description | PIM/CMS | visible description | description | Coverage/meaningful diff |
| Brand | PIM | visible brand | brand | Normalized exact match |
| GTIN | PIM | product data | gtin | Exact format/value |
| Price | Commerce/ERP | visible price | price | Amount + currency |
| Sale price | Commerce | sale price | sale_price | Amount + validity period |
| Availability | Inventory/commerce | stock state | availability | State mapping |
| Product URL | URL registry | canonical URL | link | Normalized URL match |
| Image | DAM/PIM | primary image | image_link | URL and image availability |
| Condition | Catalog | condition if relevant | condition | Controlled mapping |
| Market | Market registry | locale/currency | channel target | Exact market scope |

### Chuẩn hóa trước khi so sánh

- Trim whitespace.
- Chuẩn hóa Unicode khi cần.
- Chuẩn hóa URL, host, slash và tracking parameters.
- Chuẩn hóa currency code.
- Chuyển price về decimal, không so chuỗi định dạng hiển thị.
- Ánh xạ availability state về vocabulary thống nhất.
- Chuẩn hóa brand alias theo dictionary được duyệt.
- Không bỏ leading zeros trong ID nếu chúng có ý nghĩa.

## 17. Quy tắc so sánh giá và availability

Giá và tồn kho là các trường dễ thay đổi và thường tạo mismatch giữa hệ thống.

### Giá

So sánh:
- Amount.
- Currency.
- Sale price.
- Sale price effective date.
- Tax/shipping presentation theo thị trường.
- Giá variant được chọn.
- Giá thực tế trên landing page.

Không so giá VND với USD bằng phép so chuỗi. Nếu chuyển đổi currency để phân tích, vẫn giữ giá và currency gốc trong feed.

### Availability

Chuẩn hóa trạng thái nội bộ, ví dụ:
- in_stock.
- out_of_stock.
- preorder.
- backorder.
- discontinued.

Sau đó mapping sang giá trị mà channel chấp nhận. Không gửi in_stock chỉ vì sản phẩm tồn tại trong PIM nếu inventory service báo hết hàng.

### Tần suất đồng bộ

Đặt SLA theo biến động:
- Giá và availability có thể cần đồng bộ thường xuyên.
- Title/description có thể theo lịch xuất bản.
- Image và taxonomy có thể thay đổi ít hơn.
- URL phải cập nhật ngay khi migration được phê duyệt.

SLA thực tế phụ thuộc feed channel, volume và khả năng của hệ thống.

## 18. Phân loại mismatch và mức độ nghiêm trọng

Không phải mọi khác biệt đều có cùng mức độ.

### Mismatch nghiêm trọng

- Product ID không khớp.
- Feed link trả 404 hoặc redirect sai.
- Giá hoặc currency không khớp.
- Availability sai.
- Sản phẩm đã ngừng bán nhưng feed vẫn active.
- URL feed trỏ sang market khác.
- Trang không thể crawl hoặc không tải được.
- GTIN/brand sai với sản phẩm cần định danh.

### Mismatch cần review

- Title khác cách viết nhưng vẫn đúng nội dung.
- Description rút gọn theo giới hạn channel.
- Ảnh feed khác ảnh đầu trang nhưng cùng sản phẩm.
- Sale price có khoảng hiệu lực.
- Brand alias được mapping theo quy tắc.

### Phân cấp

- Critical: có thể gây sai giao dịch, sai giá, sản phẩm không tồn tại hoặc vi phạm channel policy.
- High: URL/availability/identity sai trên nhóm sản phẩm lớn.
- Medium: nội dung hoặc ảnh thiếu nhất quán nhưng chưa làm sai sản phẩm.
- Low: khác biệt trình bày không ảnh hưởng meaning hoặc eligibility.

Mức độ cần gắn với market, số SKU, thời gian tồn tại và giá trị kinh doanh.

## 19. Thiết kế reconciliation report

Báo cáo cần giúp người nhận biết mismatch nằm ở đâu và phải sửa gì.

### Cột đề xuất

- Run ID và snapshot timestamp.
- Market/channel.
- Product ID và variant ID.
- SKU/GTIN/brand.
- Catalog status.
- Website status.
- Feed status.
- Catalog URL, website canonical và feed link.
- Catalog price/currency.
- Landing page price/currency.
- Feed price/currency.
- Availability theo từng nguồn.
- Image URL.
- Mismatch type.
- Severity.
- Source of truth.
- Owner.
- Due date.
- Resolution status.
- Evidence link.

### Tách summary và detail

**Summary:** tổng SKU, tỷ lệ match, mismatch theo loại và market, critical issues, freshness.

**Detail:** một dòng cho từng product/variant/market có khác biệt cần xử lý.

Không chỉ báo cáo phần trăm match. Một lỗi 1% trên sản phẩm bán chạy có thể nghiêm trọng hơn 10% lỗi ở sản phẩm không còn kinh doanh.

## 20. Ví dụ đối chiếu dữ liệu sản phẩm

Giả sử dự án có ba sản phẩm tại market vi-vn:

| Product ID | Catalog price | Website price | Feed price | Catalog availability | Feed availability |
|---|---:|---:|---:|---|---|
| P-100 | 1.290.000 VND | 1.290.000 VND | 1.290.000 VND | in_stock | in_stock |
| P-200 | 890.000 VND | 890.000 VND | 990.000 VND | out_of_stock | in_stock |
| P-300 | 2.490.000 VND | 2.490.000 VND | 2.490.000 VND | discontinued | in_stock |

### Kết quả cần phân loại

- P-100: các trường so sánh khớp.
- P-200: feed price cao hơn website 100.000 VND và availability không khớp. Cần kiểm tra snapshot, currency/price mapping và inventory sync.
- P-300: catalog đã discontinued nhưng feed còn active. Cần gỡ hoặc cập nhật theo channel policy và kiểm tra landing page.

### Không sửa dữ liệu tại báo cáo

Reconciliation report là nơi phát hiện và giao việc. Người xử lý phải cập nhật system of record hoặc mapping đúng owner, sau đó chạy lại đối chiếu. Không chỉnh tay một file output rồi đánh dấu đã sửa nếu nguồn chuẩn vẫn sai.

## 21. Ví dụ SQL reconciliation theo product và market

Ví dụ giả định có ba bảng snapshot: catalog_snapshot, website_product_snapshot và channel_feed_snapshot. Mỗi bảng có một dòng cho mỗi product_id, market và snapshot_date. Tên bảng/cột cần thay theo warehouse thực tế.

~~~sql
-- BigQuery Standard SQL: compare product data across three systems
WITH catalog AS (
  SELECT
    product_id,
    market,
    price AS catalog_price,
    currency AS catalog_currency,
    availability AS catalog_availability,
    canonical_url AS catalog_url
  FROM catalog_snapshot
  WHERE snapshot_date = @snapshot_date
),
website AS (
  SELECT
    product_id,
    market,
    price AS website_price,
    currency AS website_currency,
    availability AS website_availability,
    canonical_url AS website_canonical
  FROM website_product_snapshot
  WHERE snapshot_date = @snapshot_date
),
feed AS (
  SELECT
    product_id,
    market,
    price AS feed_price,
    currency AS feed_currency,
    availability AS feed_availability,
    link AS feed_link
  FROM channel_feed_snapshot
  WHERE snapshot_date = @snapshot_date
),
joined AS (
  SELECT
    COALESCE(c.product_id, w.product_id, f.product_id) AS product_id,
    COALESCE(c.market, w.market, f.market) AS market,
    c.catalog_price,
    w.website_price,
    f.feed_price,
    c.catalog_currency,
    w.website_currency,
    f.feed_currency,
    c.catalog_availability,
    w.website_availability,
    f.feed_availability,
    c.catalog_url,
    w.website_canonical,
    f.feed_link
  FROM catalog AS c
  FULL OUTER JOIN website AS w
    ON c.product_id = w.product_id AND c.market = w.market
  FULL OUTER JOIN feed AS f
    ON COALESCE(c.product_id, w.product_id) = f.product_id
   AND COALESCE(c.market, w.market) = f.market
)
SELECT
  *,
  CASE
    WHEN catalog_price IS NULL THEN 'missing_in_catalog'
    WHEN website_price IS NULL THEN 'missing_on_website'
    WHEN feed_price IS NULL THEN 'missing_in_feed'
    WHEN catalog_currency != website_currency
      OR catalog_currency != feed_currency THEN 'currency_mismatch'
    WHEN catalog_price != website_price
      OR catalog_price != feed_price THEN 'price_mismatch'
    WHEN catalog_availability != website_availability
      OR catalog_availability != feed_availability THEN 'availability_mismatch'
    WHEN website_canonical != feed_link THEN 'url_mismatch'
    ELSE 'match'
  END AS reconciliation_status
FROM joined;
~~~

### Kiểm tra trước khi dùng

- Snapshot date phải tương ứng cùng một thời điểm hoặc có SLA độ trễ được ghi rõ.
- Mỗi bảng phải unique theo product/variant ID × market.
- Nếu feed có nhiều channel, thêm channel vào grain và join key.
- Nếu product có variants, dùng variant ID hoặc offer ID đúng grain.
- URL cần chuẩn hóa trước khi so sánh.
- Giá phải cùng currency và cùng logic giá.
- Availability phải được mapping về vocabulary chung.
- FULL OUTER JOIN giúp phát hiện bản ghi thiếu ở một hệ thống.

SQL chỉ tạo danh sách khác biệt. Nó không tự xác định nguồn nào đúng; quyết định dựa trên data dictionary và system of record.

## 22. Đối chiếu feed với trang đích và trải nghiệm người dùng

Feed có thể khớp catalog nhưng landing page vẫn sai do cache, routing hoặc dữ liệu render.

### Kiểm tra landing page

- URL trả status phù hợp.
- Trang tải được trên thiết bị mục tiêu.
- Product ID/variant trên trang đúng.
- Title và brand hiển thị đúng.
- Giá và currency khớp market.
- Availability khớp trạng thái bán.
- Ảnh đại diện tải được và đúng sản phẩm.
- Canonical trỏ đúng URL chính.
- Nội dung sản phẩm không bị thiếu sau render.
- CTA mua hàng phản ánh availability.

### Kiểm tra structured data

Nếu trang có Product markup:
- Product identity phải khớp trang.
- Price và currency phải phản ánh giá hiển thị.
- Availability phải đúng.
- Variant/offer phải được mô tả theo mô hình thực tế.
- Không đánh dấu rating hoặc review không tồn tại.
- Không tạo dữ liệu markup mâu thuẫn với nội dung trang.

Feed và structured data là hai đầu ra khác nhau. Cả hai cần khớp dữ liệu thực tế, nhưng không nên sao chép máy móc một schema vào mọi channel.

## 23. Quản lý market, locale và currency

Một sản phẩm có thể có giá, availability, title hoặc URL khác nhau theo thị trường.

### Các trường theo market

- Market ID.
- Locale/language.
- Currency.
- Catalog/assortment.
- Price list.
- Availability.
- Shipping region.
- Tax handling.
- Canonical URL.
- Hreflang mapping.
- Feed destination/channel.

### Nguyên tắc

- Đối chiếu cùng market.
- Không so giá khác currency như cùng một giá trị.
- Không dùng availability của một quốc gia cho thị trường khác.
- Feed link phải tới landing page đúng market.
- Hreflang chỉ nối các phiên bản thực sự tương đương.
- Trang sản phẩm chỉ được index khi có nội dung và khả năng phục vụ thị trường tương ứng.

### Ví dụ

P-100 có thể có giá 1.290.000 VND tại vi-vn và 79 SGD tại en-sg. Đây không phải mismatch nếu mỗi feed và landing page thuộc đúng market. Nếu feed vi-vn trỏ sang URL en-sg, đó là lỗi market mapping cần xử lý.

## 24. Tổ chức QA cho filter matrix và indexability

QA cần kiểm tra cả quy tắc và kết quả URL thực tế.

### Test case cho filter

- Một filter đơn.
- Hai filter kết hợp.
- Filter không có kết quả.
- Filter có một sản phẩm.
- Giá trị không hợp lệ.
- Thứ tự parameter khác nhau.
- Sort kết hợp filter.
- Pagination kết hợp filter.
- Mobile và desktop.
- Locale khác nhau.
- Product vừa hết hàng.
- Product mới được thêm vào category.

### Kiểm tra SEO

- URL tạo ra đúng pattern.
- Parameter được encode chính xác.
- Canonical đúng policy.
- Robots/noindex đúng policy.
- Trang indexable có title/H1 và nội dung phù hợp.
- Internal links dùng URL chuẩn.
- Sitemap chỉ chứa URL đủ điều kiện.
- Không có redirect loop hoặc soft 404.
- Crawler có thể khám phá product detail pages.

### Coverage

Chọn test theo:
- Mỗi filter type.
- Mỗi rule combination.
- Mỗi market.
- Mỗi template.
- Các trường hợp biên.
- Các URL có lượng truy cập hoặc giá trị kinh doanh cao.

Không chỉ test một category rồi suy rộng toàn bộ site nếu template và rule khác nhau.

## 25. QA cho product feed và reconciliation

### Kiểm tra cấu trúc feed

- Schema/format đúng.
- Encoding và delimiter đúng.
- Required attributes theo channel có mặt.
- ID unique theo grain.
- Currency và price format hợp lệ.
- URL và image URL truy cập được.
- Availability mapping hợp lệ.
- Product status được xử lý đúng.
- Market/channel mapping chính xác.

### Kiểm tra nội dung

- Title mô tả đúng sản phẩm.
- Description không bị cắt sai hoặc chứa markup không phù hợp.
- Brand và product identifiers chính xác.
- Giá và sale period hợp lệ.
- Ảnh đúng sản phẩm và không lỗi.
- Feed link dẫn đúng landing page.
- Không có sản phẩm discontinued vẫn active ngoài policy.

### Kiểm tra freshness

Đo:
- Thời điểm nguồn chuẩn cập nhật.
- Thời điểm feed được tạo.
- Thời điểm feed được fetch/ingest.
- Thời điểm website cache được làm mới.
- Độ trễ giữa các lớp.

Một mismatch có thể do snapshot lệch thời gian. Báo cáo cần phân biệt lỗi dữ liệu thực với độ trễ đồng bộ nằm trong SLA.

## 26. Lập kế hoạch triển khai theo giai đoạn

Không nên thay toàn bộ URL rules và feed mapping cùng lúc nếu chưa có bằng chứng từ staging hoặc canary.

### Giai đoạn 1 — Discovery

- Chốt mục tiêu và phạm vi.
- Thu thập taxonomy, query và URL hiện tại.
- Xác định hệ thống và nguồn chuẩn.
- Lập baseline.
- Ghi rủi ro và dependency.

### Giai đoạn 2 — Design

- Hoàn thiện filter matrix.
- Hoàn thiện URL indexability matrix.
- Chốt field mapping.
- Định nghĩa reconciliation rules.
- Thiết kế test cases và acceptance criteria.
- Phê duyệt owner.

### Giai đoạn 3 — Build

- Implement URL normalization.
- Implement filter behavior.
- Cập nhật canonical/robots/sitemap.
- Cập nhật product page/feed mapping.
- Xây reconciliation pipeline.
- Thêm logging và alert.

### Giai đoạn 4 — QA/staging

- Test filter và URL.
- Crawl staging.
- Validate product data.
- Chạy feed reconciliation.
- Kiểm tra market và currency.
- Chốt lỗi critical/high.

### Giai đoạn 5 — Release

- Deploy theo nhóm category/market.
- Kiểm tra URL live.
- Kiểm tra feed ingestion.
- Theo dõi logs, GSC và analytics.
- Rollback nếu điều kiện lỗi đã định trước xảy ra.

### Giai đoạn 6 — Handover

- Bàn giao tài liệu và quyền sở hữu.
- Đào tạo người vận hành.
- Chuyển các lỗi còn mở thành ticket.
- Xác nhận lịch monitoring.
- Ký acceptance record.

## 27. Phân công owner và RACI

Một bảng có thể đúng về kỹ thuật nhưng không được duy trì nếu không có người chịu trách nhiệm.

### Vai trò điển hình

- SEO lead: mục tiêu tìm kiếm, indexability policy và acceptance SEO.
- Product owner: trải nghiệm lọc và ưu tiên sản phẩm.
- Catalog/PIM owner: taxonomy và dữ liệu sản phẩm.
- Commerce engineering: URL, rendering, template và integration.
- Feed/data engineer: feed pipeline và reconciliation.
- Analytics: tracking, baseline và báo cáo.
- QA: test coverage và bằng chứng.
- Market owner: locale, currency và quy định thị trường.
- Operations: monitoring, incident và SLA.

### RACI minh họa

| Hoạt động | SEO | Product | Catalog | Engineering | Feed/Data | QA |
|---|---|---|---|---|---|---|
| Search demand map | A/R | C | C | I | I | I |
| Filter matrix | A | R | C | C | I | C |
| URL indexability policy | A/R | C | I | R | I | C |
| Taxonomy values | C | A | R | C | I | I |
| Product field mapping | C | C | A | C | R | C |
| Feed reconciliation | C | I | A | C | R | C |
| Technical implementation | C | C | C | A/R | R | C |
| SEO acceptance | A/R | C | C | C | C | R |
| Release approval | C | A | I | R | C | R |

Mỗi dòng cần một Accountable. Tổ chức có thể đổi tên role hoặc tách nhỏ nhóm, nhưng phải giữ rõ người chịu trách nhiệm cuối cùng.

## 28. Quản lý ticket và acceptance criteria

Ticket phải mô tả hành vi mong muốn và cách xác minh, không chỉ ghi “fix SEO”.

### Ticket filter/URL nên có

- Filter ID.
- Category và market.
- URL hiện tại.
- URL mong muốn.
- Rule canonical/robots/indexability.
- Ví dụ input và output.
- Expected internal links.
- Sitemap expectation.
- Test cases.
- Owner và approver.
- Release target.

### Ticket feed nên có

- Product/variant ID.
- Field bị mismatch.
- Source of truth.
- Giá trị hiện tại theo từng nguồn.
- Giá trị mong muốn.
- Snapshot timestamp.
- Market/channel.
- Severity.
- Cách xác minh sau sửa.

### Acceptance criteria phải quan sát được

Ví dụ:
- Khi người dùng chọn sort, URL không tạo landing page indexable mới.
- Khi người dùng chọn facet trong allowlist, URL chuẩn và canonical đúng.
- Khi một tổ hợp không được allowlist, không xuất hiện trong sitemap.
- Khi giá catalog thay đổi, website và feed cập nhật trong SLA đã chốt.
- Khi product bị discontinued, feed và landing page phản ánh trạng thái mới.
- Khi feed link trỏ sai market, reconciliation tạo mismatch có owner.

## 29. Monitoring sau bàn giao

Bàn giao không kết thúc khi code được deploy. Cần theo dõi xem quy tắc hoạt động đúng với dữ liệu thật.

### SEO metrics

- Clicks và impressions theo category/facet/product.
- CTR và position theo query cluster.
- Số URL indexable theo loại.
- Crawl requests theo path/parameter.
- Canonical mismatch.
- URL soft 404/4xx/5xx.
- Sitemap errors.
- Số sản phẩm orphan hoặc khó khám phá.

### Commerce/feed metrics

- Feed item count.
- Approval/disapproval rate theo channel.
- Price mismatch rate.
- Availability mismatch rate.
- Missing product/image/link rate.
- Feed freshness.
- Product page availability.
- Product view, add-to-cart, checkout và purchase.

### Alert cần có ngữ cảnh

Mỗi alert ghi market, category, product ID hoặc URL, snapshot time, baseline, mức chênh lệch, severity và owner. Không chỉ gửi một thông báo “feed error”.

## 30. Xử lý sự cố sau release

### Ví dụ sự cố

Sau khi triển khai filter mới, số URL được crawl tăng mạnh nhưng organic clicks không tăng; đồng thời feed reconciliation phát hiện nhiều URL product bị redirect sang market khác.

### Quy trình

1. Xác nhận dữ liệu và thời điểm release.
2. Phân nhóm URL theo filter và market.
3. Kiểm tra canonical, robots, parameter order và sitemap.
4. Kiểm tra feed link với canonical landing page.
5. Xác định số product ID/market bị ảnh hưởng.
6. Phân biệt lỗi URL rule và lỗi feed mapping.
7. Ưu tiên sửa nhóm có impact cao.
8. Triển khai fix có kiểm soát hoặc rollback.
9. Crawl lại và chạy reconciliation.
10. Theo dõi GSC, feed diagnostics và commerce funnel.

Không thay đổi đồng thời nhiều rule khi chưa biết lỗi nằm ở lớp nào. Lưu snapshot trước/sau để so sánh.

## 31. Cấu trúc gói bàn giao cuối cùng

Gói bàn giao nên có cấu trúc dễ tìm và có phiên bản.

### Tài liệu và bảng

1. project-brief: mục tiêu, scope, stakeholder, timeline.
2. search-demand-map: query cluster, intent và category.
3. filter-matrix: filter, combination và URL behavior.
4. url-indexability-matrix: index, canonical, robots, sitemap.
5. product-data-dictionary: field definition và source of truth.
6. feed-field-mapping: catalog-to-website-to-feed.
7. reconciliation-report: mismatch, severity, owner và resolution.
8. qa-test-cases: test inputs, expected outputs và evidence.
9. release-runbook: deployment, monitoring và rollback.
10. decision-log: ngoại lệ, giả định và quyết định đã duyệt.
11. open-issues: lỗi còn mở và owner.
12. handover-record: người bàn giao, người nhận và sign-off.

### Metadata cho mỗi artifact

- Tên và version.
- Owner.
- Người phê duyệt.
- Ngày cập nhật.
- Nguồn dữ liệu.
- Phạm vi market/category.
- Trạng thái draft/approved/deprecated.
- Liên kết tới ticket hoặc evidence.

## 32. Ví dụ handover package cho một category

Giả sử dự án triển khai category “Giày chạy bộ” tại market vi-vn.

### Filter matrix rút gọn

| Filter | Giá trị | URL | Index policy | Lý do |
|---|---|---|---|---|
| Brand | Acme | /giay-chay/acme/ | Allowlist | Có query demand và nguồn cung ổn định |
| Color | Đen | ?color=black | Noindex theo policy | Chủ yếu là tiện ích lọc |
| Size | 40 | ?size=40 | Noindex theo policy | Tập kết quả thay đổi theo tồn kho |
| Sort | Giá tăng dần | ?sort=price_asc | Không index | Chỉ thay thứ tự |
| Brand + color | Acme + đen | ?brand=acme&color=black | Chờ đánh giá riêng | Chưa xác nhận nhu cầu và nội dung riêng |

### URL indexability decisions

- Category gốc: index, self canonical, sitemap.
- Brand landing đã duyệt: index, self canonical, sitemap.
- Color/size/sort parameters: crawl/index policy theo ma trận; không đưa vào sitemap.
- Product detail hợp lệ: index, self canonical, sitemap.
- Product discontinued: quyết định archive/redirect/remove theo lifecycle.
- Internal search: không index mặc định.

### Feed reconciliation

Bàn giao một snapshot có:
- Product ID/variant ID.
- Market.
- Website canonical.
- Feed link.
- Price/currency.
- Availability.
- Brand/GTIN.
- Image URL.
- Mismatch severity và owner.

### Sign-off

SEO owner xác nhận search intent và URL policy; Product owner xác nhận trải nghiệm filter; Catalog owner xác nhận taxonomy và dữ liệu; Engineering xác nhận implementation; Feed/Data owner xác nhận reconciliation; QA đính kèm bằng chứng; Operations nhận runbook.

## 33. Những lỗi thường gặp khi bàn giao dự án

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ bàn giao keyword list | Không có quy tắc URL và triển khai | Gắn query với page type và filter matrix |
| Không có filter matrix | Mỗi nhóm hiểu filter khác nhau | Dùng ID, value, URL behavior và owner |
| Index mọi tổ hợp filter | URL bùng nổ, trùng lặp và crawl waste | Allowlist theo demand/supply/value |
| Dùng robots để thay noindex | Crawler không đọc được chỉ thị | Phân biệt crawl policy và index policy |
| Canonical mọi facet về category | Có thể triệt tiêu landing page hữu ích | Canonical theo mức độ tương đương |
| Không xử lý sort/pagination | Duplicate URL hoặc product discovery kém | Quy tắc URL và test riêng |
| Feed chỉ so với PIM | Landing page thực tế vẫn sai | Đối chiếu cả catalog, website và feed |
| So giá khác currency | Báo mismatch giả | So theo market và currency |
| Không có snapshot time | Nhầm độ trễ với lỗi dữ liệu | Ghi timestamp và SLA |
| Không có source of truth | Các nhóm sửa sai hệ thống | Field-level ownership |
| Không có owner mismatch | Lỗi tồn tại lâu | Severity, owner, due date |
| Chỉ nghiệm thu staging | Production có thể khác | Post-release QA |
| Không có rollback plan | Sự cố kéo dài | Release runbook |
| Không bàn giao quyết định ngoại lệ | Nhóm vận hành phải đoán | Decision log và sign-off |

## 34. Checklist nghiệm thu và bàn giao

### Project scope và dữ liệu

- [ ] Có project brief và phạm vi market/category.
- [ ] Có search demand map và query-to-page mapping.
- [ ] Có system map và source of truth theo field.
- [ ] Có data dictionary.
- [ ] Product ID và variant ID được chuẩn hóa.
- [ ] Currency, locale và availability có định nghĩa.

### Filter matrix và URL policy

- [ ] Mọi filter quan trọng có ID và allowed values.
- [ ] Combination rules được ghi.
- [ ] Có allowlist landing pages.
- [ ] Có inventory/supply và content criteria.
- [ ] URL normalization được định nghĩa.
- [ ] Có indexability matrix.
- [ ] Canonical, robots, noindex và sitemap được phân biệt.
- [ ] Sort, tracking, pagination và internal search có quy tắc.
- [ ] Product variants có quyết định URL/canonical.
- [ ] Test cases có expected results.

### Product feed reconciliation

- [ ] Có field mapping catalog–website–feed.
- [ ] Có source of truth từng field.
- [ ] Snapshot time và SLA được ghi.
- [ ] So sánh ID, URL, price, currency, availability, brand, identifiers và image.
- [ ] Mismatch có severity và owner.
- [ ] Missing records được phát hiện bằng full outer comparison.
- [ ] Feed link được kiểm tra với landing page.
- [ ] Có quy trình chạy lại sau sửa.

### QA, release và vận hành

- [ ] Staging QA pass theo test matrix.
- [ ] Production sample URLs đã được xác minh.
- [ ] Feed diagnostics đã được kiểm tra.
- [ ] Có monitoring và alert owner.
- [ ] Có release runbook và rollback plan.
- [ ] Có open issues và due dates.
- [ ] Có decision log.
- [ ] Người nhận đã xác nhận tài liệu và quyền sở hữu.

## Kết luận

Bàn giao dự án SEO thương mại điện tử cần nối nhu cầu tìm kiếm, hành vi bộ lọc, quy tắc URL và dữ liệu sản phẩm thành một bộ quyết định thống nhất. Filter matrix xác định thuộc tính và tổ hợp nào có ý nghĩa; URL indexability matrix biến các quyết định đó thành quy tắc index, canonical, robots, sitemap và internal links; product feed reconciliation bảo đảm catalog, trang đích và dữ liệu phân phối mô tả cùng một sản phẩm, cùng market và cùng trạng thái.

Hãy xác định source of truth theo từng trường, dùng product/variant ID ổn định, so sánh dữ liệu cùng snapshot và currency, phân loại mismatch theo impact, rồi giao owner xử lý. Mỗi thay đổi cần test case, acceptance criteria, bằng chứng staging/production, monitoring và rollback. Gói bàn giao chỉ hoàn chỉnh khi nhóm nhận biết được phải triển khai gì, dựa trên dữ liệu nào, URL nào được index, lỗi nào còn mở, ai chịu trách nhiệm và cách xác minh kết quả sau phát hành.
