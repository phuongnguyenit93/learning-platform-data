# So sánh crawl, chỉ mục, lỗi, lưu lượng và chuyển đổi trước và sau khi di chuyển website

Di chuyển website là một thay đổi có thể tác động đồng thời tới URL, cấu trúc thông tin, máy chủ, nội dung, cách render, tracking và hành trình chuyển đổi. Sau migration, việc traffic tăng hoặc giảm không tự động chứng minh dự án thành công hay thất bại. Cần so sánh trạng thái trước và sau trên cùng phạm vi có thể đối chiếu, kiểm tra URL cũ đã chuyển đúng sang URL mới, xác minh crawler có thể truy cập, đánh giá các URL cần index, theo dõi lỗi kỹ thuật và đo kết quả tìm kiếm cùng chuyển đổi.

Một phép so sánh chỉ dựa trên tổng số URL, tổng clicks hoặc tổng sessions thường không đủ. Website mới có thể thay đổi số lượng trang, cấu trúc thư mục, canonical, locale hoặc loại nội dung. Một URL cũ có thể được thay bằng URL mới; một nhóm URL có thể được hợp nhất; một số trang có thể bị loại bỏ có chủ đích. Nếu không có bản đồ tương ứng giữa URL cũ và URL mới, dữ liệu trước/sau sẽ không cùng đối tượng và kết luận dễ sai.

Bài học này hướng dẫn lập baseline trước migration, xây dựng URL mapping, crawl website cũ và mới, so sánh khả năng thu thập dữ liệu, trạng thái index, lỗi, organic performance, analytics và conversion. Nội dung cũng giải thích cách chọn kỳ so sánh, phân nhóm URL tương đương, nhận diện yếu tố gây nhiễu, theo dõi theo giai đoạn và xác định khi nào cần khắc phục, tiếp tục theo dõi hoặc rollback.

Sau bài học, bạn có thể:

- Xác định phạm vi và loại migration cần đánh giá.
- Lưu baseline kỹ thuật, tìm kiếm, analytics và kinh doanh trước khi di chuyển.
- Tạo URL mapping có quan hệ rõ giữa URL cũ và URL mới.
- Crawl hai phiên bản với cấu hình nhất quán.
- So sánh status code, redirects, robots, canonical, sitemap, internal links và rendering.
- Phân biệt crawl, discovery, indexing và search visibility.
- Theo dõi URL cũ rời chỉ mục và URL mới được xử lý.
- Đối chiếu clicks, impressions, sessions, landing pages và conversions.
- So sánh theo cohort URL tương đương, loại trang, locale, device và thị trường.
- Phân biệt tác động migration với mùa vụ, thuật toán, marketing và thay đổi kinh doanh.
- Xây dựng scorecard, cảnh báo và quy trình xử lý sau migration.
- Đưa ra quyết định khắc phục, tiếp tục theo dõi hoặc rollback dựa trên bằng chứng.

## 1. Vì sao phải so sánh trước và sau migration?

Migration thường gồm nhiều thay đổi xảy ra gần nhau. Nếu không lưu trạng thái trước khi triển khai, đội SEO sẽ khó xác định lỗi bắt đầu từ đâu và mức độ ảnh hưởng tới website.

### Các loại migration phổ biến

- Domain migration: chuyển sang tên miền mới.
- Protocol migration: chuyển HTTP sang HTTPS.
- URL migration: thay đổi slug, thư mục hoặc quy tắc URL.
- Platform/CMS migration: đổi hệ thống quản trị nội dung.
- Hosting/infrastructure migration: đổi máy chủ, CDN, DNS hoặc nền tảng hạ tầng.
- Redesign/template migration: thay đổi giao diện, component hoặc template.
- Information architecture migration: thay đổi taxonomy, navigation hoặc cấu trúc danh mục.
- International migration: thay đổi locale, hostname hoặc cấu trúc URL đa ngôn ngữ.
- Consolidation: hợp nhất nhiều website hoặc nhiều nhóm nội dung.
- Separation: tách một website thành nhiều site hoặc subdomain.

Một dự án có thể kết hợp nhiều loại migration. Cần ghi rõ thành phần nào thay đổi và thời điểm triển khai để phân tích tác động.

### Các lớp kết quả cần so sánh

1. **Crawl:** crawler có thể truy cập và tải URL không?
2. **Indexing:** các URL cần index có được khám phá, crawl và lập chỉ mục không?
3. **Technical errors:** có phát sinh 4xx, 5xx, redirect loops, noindex, canonical sai hoặc lỗi render không?
4. **Search performance:** impressions, clicks, CTR và vị trí thay đổi thế nào?
5. **Website traffic:** organic sessions, landing pages và hành vi thay đổi ra sao?
6. **Conversions:** leads, orders, revenue và tỷ lệ chuyển đổi thay đổi thế nào?
7. **User experience:** trang có tải nhanh, hoạt động và điều hướng đúng không?

Không gộp tất cả thành một chỉ số duy nhất. Một migration có thể đạt kỹ thuật nhưng chưa phục hồi traffic vì công cụ tìm kiếm cần thời gian xử lý URL mới. Ngược lại, traffic tổng có thể ổn định trong khi một nhóm URL quan trọng bị lỗi.

## 2. Xác định mục tiêu, phạm vi và thời điểm migration

Trước khi lập baseline, cần ghi rõ điều gì sẽ thay đổi.

### Xác định phạm vi

- Domain và subdomain nguồn.
- Domain và subdomain đích.
- Protocol.
- Thư mục hoặc URL patterns.
- Loại trang và template.
- Ngôn ngữ, locale và quốc gia.
- Search properties.
- Hệ thống CMS, hosting, CDN và DNS.
- Analytics properties, streams và tag.
- Hệ thống form, checkout, CRM và payment.
- Các tích hợp bên ngoài.

### Xác định mốc thời gian

Ghi lại:
- Ngày crawl baseline.
- Ngày export dữ liệu tìm kiếm và analytics.
- Thời điểm freeze nội dung hoặc URL.
- Thời điểm deploy.
- Thời điểm DNS/CDN chuyển đổi nếu có.
- Thời điểm redirect được kích hoạt.
- Thời điểm sitemap mới được publish.
- Thời điểm kiểm tra sau deploy.
- Các đợt rollout hoặc rollback.

Nếu triển khai theo nhiều giai đoạn, ghi phạm vi URL của từng đợt. Không dùng một ngày duy nhất cho toàn bộ migration nếu thực tế website được chuyển dần.

### Xác định tiêu chí thành công

Ví dụ:
- Tất cả URL cũ cần giữ giá trị đều có mapping.
- URL cũ redirect tới trang mới tương đương.
- URL mới trả response đúng.
- Không có noindex hoặc robots block ngoài chủ đích.
- Canonical trỏ tới URL mới mong muốn.
- Sitemap chỉ chứa URL chuẩn.
- Internal links trỏ trực tiếp tới URL mới.
- Các chức năng và conversion events hoạt động.
- Organic performance được theo dõi theo nhóm URL tương đương.
- Không có guardrail kỹ thuật hoặc kinh doanh bị vi phạm.

Tiêu chí phải được xác định trước khi di chuyển. Không hạ tiêu chuẩn sau migration chỉ vì một kiểm tra chưa đạt.

## 3. Xây dựng baseline trước migration

Baseline là ảnh chụp dữ liệu và trạng thái website trước khi thay đổi. Đây là điểm tham chiếu cho mọi so sánh sau đó.

### Baseline kỹ thuật

Lưu:
- Danh sách URL.
- HTTP status.
- Redirect destination và chain.
- Canonical khai báo.
- Meta robots và X-Robots-Tag.
- Robots.txt.
- Sitemap files.
- Title, meta description và headings.
- Internal links và click depth.
- Structured data.
- Hreflang.
- Rendered content.
- Mobile behavior.
- Core Web Vitals hoặc dữ liệu hiệu năng phù hợp.
- Crawl errors.
- Server/CDN logs nếu có.

### Baseline tìm kiếm

Từ Search Console hoặc công cụ tương ứng, lưu:
- Clicks.
- Impressions.
- CTR.
- Average position.
- Query groups.
- Landing pages.
- Country.
- Device.
- Search type.
- Indexing status.
- Sitemap status.
- URL Inspection cho các URL trọng yếu.
- Manual Actions hoặc Security Issues nếu có.

Ghi rõ property, bộ lọc, search type, date range, timezone và ngày export. Query data có thể bị giới hạn hoặc ẩn; không coi báo cáo truy vấn là danh sách đầy đủ mọi tìm kiếm.

### Baseline analytics và kinh doanh

Lưu:
- Organic sessions.
- Organic users.
- Landing page sessions.
- Engaged sessions.
- Conversions/key events.
- Leads.
- Orders.
- Revenue.
- Conversion rate.
- Average order value nếu phù hợp.
- Source/medium.
- Country/device.
- Funnel steps.
- Form submissions và checkout events.

Ghi rõ analytics property, stream, channel definitions, consent configuration, attribution settings và timezone.

### Baseline người dùng và chức năng

Kiểm tra:
- Navigation.
- Search/filter.
- Forms.
- Login/account.
- Add to cart.
- Checkout/payment.
- Contact actions.
- Language switcher.
- Mobile interactions.
- Third-party integrations.

Nếu một chức năng quan trọng đã lỗi trước migration, ghi rõ trạng thái đó để không quy lỗi cũ cho bản mới.

## 4. Chuẩn hóa dữ liệu để so sánh

Hai tập dữ liệu chỉ có thể so sánh khi phạm vi, định nghĩa và thời gian đủ tương đồng.

### So sánh cùng kỳ

Có thể sử dụng:
- Cùng số ngày trước và sau migration.
- Cùng thứ trong tuần.
- Cùng kỳ năm trước khi có mùa vụ.
- Rolling averages hoặc median của nhiều tuần.
- Cửa sổ riêng cho giai đoạn rollout và giai đoạn ổn định.

Không so một tuần đầy đủ với một tuần chỉ có vài ngày dữ liệu.

### Ghi rõ độ trễ dữ liệu

Search Console, analytics, hệ thống CRM và data warehouse có thể cập nhật ở các thời điểm khác nhau. Chỉ so sánh các ngày đã hoàn tất theo quy tắc của từng nguồn.

### Chuẩn hóa metric

- Clicks không bằng sessions.
- Sessions không bằng users.
- Server requests không bằng pageviews.
- Indexed URLs không bằng sitemap URLs.
- Crawl requests không bằng số URL được index.
- Conversion count không bằng số đơn hàng nếu có duplicate hoặc event chưa deduplicate.

Giữ metric gốc của từng nguồn và nêu định nghĩa. Không ép các hệ thống phải cho cùng một con số.

### Chuẩn hóa URL

Khi URL thay đổi, dùng URL mapping để đưa dữ liệu cũ và mới về cùng đơn vị phân tích. Nếu một URL cũ được hợp nhất vào một trang mới, ghi quan hệ many-to-one thay vì giả định một-một.

### Chọn phạm vi phân tích

Có thể phân tích:
- Toàn website.
- Nhóm URL có mapping.
- Loại trang.
- Thư mục.
- Locale.
- Country.
- Device.
- Query group.
- Nhóm conversion/business value.

Luôn báo cáo tổng quan và các nhóm quan trọng. Tổng traffic ổn định có thể che giấu một nhóm trang doanh thu cao đang giảm mạnh.

## 5. Tạo URL inventory và URL mapping

URL mapping là bảng liên kết URL nguồn với URL đích mong muốn sau migration. Đây là một trong những tài liệu quan trọng nhất của dự án.

### Các trường nên có

- Old URL.
- New URL.
- Page type.
- Locale/market.
- Mapping type.
- Redirect status expected.
- Canonical target.
- Sitemap inclusion.
- Business priority.
- Baseline clicks/impressions/sessions/conversions.
- Validation status.
- Notes/reason.

### Các loại mapping

| Mapping type | Ý nghĩa | Xử lý thường gặp |
|---|---|---|
| One-to-one | Một URL cũ sang một URL mới tương đương | Redirect trực tiếp |
| Many-to-one | Nhiều URL cũ hợp nhất vào một trang mới phù hợp | Redirect từng URL về đích tương ứng |
| One-to-many | Một trang cũ được tách thành nhiều trang mới | Chọn đích phù hợp cho URL cũ và cập nhật liên kết nội bộ theo ngữ cảnh |
| Retired/no replacement | Trang bị gỡ và không có nội dung thay thế tương đương | Trả trạng thái phù hợp như 404/410 |
| Unchanged | URL không đổi | Xác minh vẫn hoạt động |
| New URL | Trang mới không có URL cũ | Kiểm tra nội dung, canonical, internal links và sitemap |

Không redirect tất cả URL không có mapping về homepage. Redirect không liên quan có thể gây trải nghiệm kém và bị xem như soft 404.

### Xử lý nhiều URL cũ về một trang mới

Chỉ hợp nhất khi nội dung và mục đích thực sự tương đương. Nếu hai bài viết khác intent, không nên redirect cả hai về một trang chung chỉ để tránh 404.

### URL có tham số

Xác định:
- Query parameters cần giữ.
- Tracking parameters có thể bỏ.
- Filter/sort parameters.
- Session IDs.
- Product variants.
- Các URL duplicate.

Không loại tham số có ý nghĩa chức năng hoặc nội dung mà chưa kiểm tra.

### Chất lượng mapping

Kiểm tra:
- Không trùng old URL với nhiều đích xung đột.
- Không có new URL không tồn tại.
- Không tạo redirect loop.
- Không có chain không cần thiết.
- Đích trả status đúng.
- Đích có nội dung tương đương.
- Mapping bao phủ URL có traffic, backlinks và conversion.
- Lý do loại bỏ URL được ghi lại.

## 6. Crawl website cũ trước migration

Crawl trước migration tạo baseline kỹ thuật và giúp phát hiện các lỗi đã tồn tại.

### Cấu hình crawl

Ghi:
- Crawler/tool và phiên bản.
- User-agent.
- Crawl scope.
- Crawl depth.
- Robots handling.
- JavaScript rendering setting.
- Authentication nếu cần.
- Rate limit.
- Thời điểm crawl.
- Các giới hạn và URL không thể crawl.

Cấu hình nên được lưu để có thể lặp lại gần giống trên website mới.

### Dữ liệu cần export

- URL discovered.
- Status code.
- Redirect chain.
- Indexability.
- Canonical.
- Meta robots.
- Title/H1.
- Meta description.
- Internal links.
- Inlinks/outlinks.
- Click depth.
- Structured data.
- Hreflang.
- Images/resources.
- Rendered text.
- Response time.
- Crawl errors.

### Xác định URL quan trọng

Không chỉ crawl URL trong sitemap. Kết hợp:
- Sitemap.
- Internal links.
- Search Console landing pages.
- Analytics landing pages.
- Server logs.
- Backlink URL list.
- URL từ CMS.
- URL được chia sẻ hoặc có conversion.

Một URL quan trọng có thể không nằm trong sitemap nhưng vẫn nhận traffic hoặc backlinks.

### Lưu raw export

Giữ bản crawl gốc trước khi chuẩn hóa. Ghi timestamp, scope và cấu hình. Không ghi đè baseline khi crawl lại.

## 7. Crawl website mới sau migration

Crawl sau deploy với phạm vi và cấu hình gần giống baseline.

### Kiểm tra khả năng truy cập

- Domain đích phân giải đúng.
- HTTPS và TLS hợp lệ.
- Robots.txt truy cập được.
- Server trả phản hồi ổn định.
- Không có authentication ngoài ý muốn.
- CDN/WAF không chặn crawler hợp lệ.
- CSS/JS cần thiết có thể tải.
- Không có staging restrictions còn sót.

### Kiểm tra URL mới

- URL có trong mapping?
- URL trả status mong đợi?
- Có canonical đúng?
- Có noindex ngoài chủ đích?
- Có thể crawl từ internal links?
- Nội dung chính render đầy đủ?
- Metadata và structured data còn đúng?
- Hreflang có trỏ đúng phiên bản?
- Có lỗi tài nguyên hoặc JavaScript?

### So sánh cùng cấu hình

Nếu crawl cũ dùng JavaScript rendering nhưng crawl mới không render, kết quả không thể so trực tiếp về nội dung và link. Ghi các khác biệt cấu hình và chạy lại khi cần.

### Crawl nhiều lớp

- Crawl toàn site để kiểm tra độ bao phủ.
- Crawl URL mapping để xác minh chuyển hướng.
- Crawl nhóm trang quan trọng để kiểm tra chi tiết.
- Crawl mẫu theo template và locale.
- Crawl các URL có traffic hoặc conversion lớn.

## 8. So sánh crawl trước và sau

Không chỉ so tổng số URL được crawl. So theo trạng thái và nhóm trang.

### Các chỉ số crawl

- Tổng URL discovered.
- Tổng URL crawled.
- Crawl success rate.
- 2xx.
- 3xx.
- 4xx.
- 5xx.
- Redirect chains.
- Redirect loops.
- Blocked by robots.
- Noindex.
- Canonical mismatch.
- Soft 404.
- Orphan URLs.
- Rendering failures.
- Response time.

### Bảng so sánh minh họa

| Chỉ số | Trước migration | Sau migration | Cần xem xét |
|---|---:|---:|---|
| URL trong inventory | 5.000 | 5.200 | Có thể thay đổi do mapping và trang mới |
| URL trả 2xx | 4.800 | 4.900 | Kiểm tra trang cần index |
| URL trả 3xx | 120 | 180 | Kiểm tra redirect đúng và chain |
| URL trả 4xx | 50 | 90 | Phân loại lỗi có chủ đích hay ngoài ý muốn |
| URL trả 5xx | 5 | 30 | Ưu tiên điều tra hạ tầng |
| URL chưa có response trong crawl | 25 | 0 | Kiểm tra crawl coverage và nguyên nhân chưa được crawl |
| URL bị noindex | 25 | 70 | Kiểm tra có áp dụng nhầm |
| Canonical mismatch | 40 | 110 | Kiểm tra template và mapping |

Số liệu chỉ minh họa cách lập bảng. Không dùng số URL thô để kết luận nếu quy mô và cấu trúc website đã thay đổi.

### So sánh theo tỷ lệ

Ví dụ:
- Tỷ lệ URL indexable trả 2xx.
- Tỷ lệ mapping có redirect hợp lệ.
- Tỷ lệ URL mới có canonical đúng.
- Tỷ lệ URL quan trọng có internal links.
- Tỷ lệ template có lỗi render.

Tỷ lệ giúp so sánh khi số lượng URL trước và sau khác nhau, nhưng vẫn cần xem số lượng tuyệt đối và mức độ quan trọng của URL.

## 9. So sánh redirect và URL mapping

Redirect là cầu nối giữa URL cũ và URL mới. Một mapping đúng trên spreadsheet chưa đủ; cần xác minh response thực tế.

### Kiểm tra từng URL cũ

- Có trả 301/308 khi chuyển vĩnh viễn?
- Có trỏ tới đúng URL mới?
- Có redirect trực tiếp?
- Đích có trả 200?
- Có redirect loop?
- Có chain nhiều bước?
- Có redirect tới nội dung không liên quan?
- Có khác biệt theo mobile, locale hoặc user-agent?
- Query parameters quan trọng có được giữ?

301/308 thường được dùng cho chuyển hướng vĩnh viễn; chọn mã phù hợp với trạng thái thực của việc di chuyển. Không dùng redirect tạm thời chỉ vì tiện nếu URL thực sự đã chuyển vĩnh viễn.

### Kiểm tra redirect chain

Ví dụ không mong muốn:
- Old URL → URL trung gian → URL mới.
- Old HTTP → HTTPS cũ → domain mới → URL mới.

Ưu tiên redirect một bước từ URL cũ tới URL cuối cùng khi có thể. Chain kéo dài có thể làm chậm truy cập và tăng rủi ro lỗi.

### URL không có trang thay thế

Nếu nội dung đã bị loại bỏ và không có nội dung tương đương:
- Trả 404 hoặc 410 phù hợp.
- Cập nhật internal links.
- Xóa URL khỏi sitemap.
- Không redirect về homepage chỉ để tránh lỗi.

### Giữ redirect

Duy trì redirect đủ lâu để người dùng, crawler và liên kết bên ngoài có thể chuyển sang URL mới. Với URL quan trọng có backlinks hoặc traffic, nên giữ lâu dài nếu khả thi; không xóa redirect sớm chỉ vì migration đã kết thúc.

## 10. So sánh robots, noindex và khả năng crawl

Một lỗi cấu hình có thể khiến hàng loạt trang mới không thể được crawl hoặc index.

### Robots.txt

Kiểm tra:
- User-agent groups.
- Disallow/Allow.
- Các thư mục quan trọng.
- CSS/JS cần cho rendering.
- Sitemap directive.
- Khác biệt staging và production.
- Không chặn toàn bộ website ngoài chủ đích.

Robots.txt điều khiển crawl, không phải cách bảo đảm xóa URL khỏi index. Nếu crawler không thể truy cập URL, nó có thể không đọc được meta noindex trên trang.

### Meta robots và X-Robots-Tag

Kiểm tra:
- Index/noindex.
- Follow/nofollow.
- HTTP headers.
- Template rules.
- HTML gốc và rendered DOM.
- Các URL chỉ định noindex có chủ đích.

### Crawl access

- Crawler có nhận 403/429 bất thường?
- WAF có chặn user-agent hoặc IP hợp lệ?
- Rate limiting có quá nghiêm?
- Server có timeout?
- DNS hoặc TLS có lỗi?
- API/rendering resources có bị chặn?

Xác minh crawler theo hướng dẫn của nhà cung cấp. Không tin user-agent đơn thuần vì có thể bị giả mạo.

## 11. So sánh canonical và tín hiệu URL chuẩn

Sau migration, canonical phải nhất quán với URL mới được chọn làm phiên bản đại diện.

### Kiểm tra canonical

- URL mới có self-referencing canonical khi phù hợp?
- Canonical có trỏ về domain cũ?
- Có trỏ tới URL redirect?
- Có trỏ nhầm locale?
- Có canonical khác nhau giữa HTML và rendered DOM?
- Có nhiều canonical xung đột?
- Template có sinh canonical sai cho một nhóm trang?

### Canonical và redirect

- Redirect chuyển người dùng/crawler từ URL cũ sang URL mới.
- Canonical là tín hiệu về URL đại diện trong nhóm trang trùng hoặc tương tự.
- Không dùng canonical thay thế redirect khi URL đã chuyển vĩnh viễn.
- Không canonical mọi trang về homepage hoặc category nếu nội dung khác nhau.

### Google-selected canonical

Khi công cụ cung cấp, so sánh user-declared canonical với canonical được chọn. Nếu khác nhau, kiểm tra:
- Redirect.
- Internal links.
- Sitemap.
- Nội dung trùng lặp.
- Hreflang.
- URL parameters.
- Tín hiệu domain và cấu trúc.

Không kết luận canonical đã được xử lý chỉ vì source HTML có giá trị mong muốn.

## 12. So sánh sitemap và internal links

Sitemap và internal links cần phản ánh cấu trúc mới sau migration.

### Sitemap

- Sitemap mới truy cập được?
- Có URL cũ không?
- Có URL redirect hoặc lỗi?
- URL có canonical đúng?
- URL có noindex?
- lastmod có phản ánh thay đổi thật?
- Sitemap index và sitemap con hợp lệ?
- Sitemap locale có đúng phiên bản?
- Property mới đã được xác minh và gửi sitemap?

Không dùng sitemap để thay thế internal links. Sitemap giúp discovery, còn internal links thể hiện cấu trúc và mức độ quan trọng trong website.

### Internal links

- Link nội bộ có trỏ thẳng URL mới?
- Breadcrumb có cập nhật?
- Navigation có cập nhật?
- Footer và module liên quan?
- Link trong nội dung?
- Có orphan pages?
- Anchor text có còn phù hợp?
- Có link đi qua redirect không cần thiết?

### So sánh click depth

Nếu trang quan trọng trở nên sâu hơn nhiều cấp sau migration, khả năng khám phá và phân phối internal link equity có thể bị ảnh hưởng. Kiểm tra theo loại trang và mục tiêu kiến trúc.

## 13. So sánh rendering, nội dung và metadata

Migration CMS hoặc JavaScript framework có thể làm thay đổi nội dung mà crawler nhận được.

### Nội dung chính

- Main content có đầy đủ?
- Heading hierarchy còn đúng?
- Title và meta description có được giữ?
- Nội dung quan trọng có bị ẩn?
- Tab/accordion có render đúng?
- Internal links có xuất hiện?
- Hình ảnh và alt text?
- Structured data có khớp nội dung hiển thị?
- Ngày xuất bản/cập nhật có đúng?

### HTML và rendered DOM

So sánh:
- HTML response.
- Rendered DOM.
- Nội dung nhìn thấy.
- Metadata.
- Structured data.
- Internal links.

Một trang hiển thị đúng trong trình duyệt không bảo đảm crawler nhận được nội dung giống hệt. Kiểm tra JavaScript errors, API requests và rendering resources.

### Nội dung bị thay đổi ngoài kế hoạch

Nếu migration đồng thời viết lại nội dung, thay title, thay schema và đổi template, sẽ khó tách tác động của từng thay đổi. Ghi rõ các thay đổi đồng thời và nếu có thể, giữ nội dung tương đương trong giai đoạn chuyển đổi đầu tiên.

## 14. So sánh hreflang và locale

Website đa ngôn ngữ có thể mất tín hiệu locale nếu URL hoặc domain thay đổi nhưng hreflang không được cập nhật.

### Kiểm tra

- Mỗi locale có URL mới tương ứng?
- Hreflang trỏ tới URL mới?
- Các phiên bản có liên kết qua lại phù hợp?
- Canonical của từng locale đúng?
- Không trỏ tất cả locale về một trang?
- Language switcher cập nhật?
- Sitemap hreflang nếu sử dụng?
- Locale routing và geolocation hoạt động?
- Nội dung đúng ngôn ngữ và thị trường?

Hreflang mô tả quan hệ giữa các phiên bản ngôn ngữ/khu vực; canonical xử lý URL đại diện. Hai tín hiệu có vai trò khác nhau và cần được kiểm tra riêng.

## 15. So sánh structured data và rich results

Migration có thể làm mất schema hoặc thay đổi cách sinh dữ liệu có cấu trúc.

### Kiểm tra

- Schema types còn đúng?
- Required properties còn đủ?
- URL và image URL cập nhật domain mới?
- Product price, availability, rating có chính xác?
- Organization/website identifiers có nhất quán?
- Breadcrumbs phản ánh đường dẫn mới?
- Markup có khớp nội dung hiển thị?
- Không có schema trùng hoặc xung đột?

### Phân biệt ba trạng thái

- Markup hợp lệ về cú pháp.
- Trang đủ điều kiện theo hướng dẫn cho một loại rich result.
- Công cụ tìm kiếm thực sự hiển thị rich result.

Không cam kết rich result sẽ xuất hiện chỉ vì công cụ kiểm tra không báo lỗi.

## 16. So sánh indexing trước và sau migration

Crawl thành công không đồng nghĩa URL được index. Cần theo dõi quá trình URL cũ rời chỉ mục và URL mới được khám phá, crawl và xử lý.

### Tách các trạng thái

- Discovered: URL được biết đến.
- Crawled: crawler đã truy cập.
- Indexed: URL được đưa vào chỉ mục theo báo cáo của công cụ.
- Search-visible: URL có thể xuất hiện và nhận impressions.
- Clicked: người dùng nhấp vào kết quả.

Các trạng thái này không đồng nghĩa. Một URL có thể được crawl nhưng chưa index; được index nhưng không có impressions; có impressions nhưng không có clicks.

### So sánh theo URL mapping

Với từng old URL:
- URL cũ còn được index không?
- Redirect đã được crawler xử lý chưa?
- URL mới có được phát hiện?
- URL mới có được crawl?
- URL mới có được index?
- Canonical được chọn có đúng?
- URL mới có nhận impressions/clicks?

Không so tổng số indexed URLs trước và sau mà không xét URL mapping và phạm vi indexable. Một migration có thể loại bỏ hàng nghìn URL duplicate có chủ đích nhưng vẫn bảo toàn các trang quan trọng.

### Google Search Console

- Xác minh property cũ và mới.
- Giữ quyền truy cập property cũ để theo dõi.
- Gửi sitemap mới.
- Dùng URL Inspection cho các URL quan trọng.
- Theo dõi Page indexing và các trạng thái liên quan.
- Dùng Change of Address khi migration đủ điều kiện theo hướng dẫn hiện hành của Google.

Change of Address không phải bước áp dụng cho mọi loại migration. Nó chỉ dùng trong các trường hợp di chuyển site được công cụ hỗ trợ; thay đổi đường dẫn hoặc chuyển HTTP sang HTTPS không nên được xem như một domain move mặc định.

### Không yêu cầu index hàng loạt liên tục

URL submission hoặc request indexing không bảo đảm crawl hoặc index. Ưu tiên sitemap đúng, internal links, response ổn định và nội dung có giá trị. Dùng công cụ kiểm tra cho URL trọng yếu theo hướng dẫn và giới hạn của nền tảng.

## 17. Theo dõi lỗi sau migration

Một số lỗi cần kiểm tra ngay sau deploy vì có thể ảnh hưởng rộng.

### Nhóm lỗi HTTP

- 4xx tăng ngoài dự kiến.
- 5xx hoặc timeout.
- Redirect loops.
- Redirect chains.
- Đích redirect không tồn tại.
- Soft 404.
- DNS/TLS errors.

### Nhóm lỗi indexability

- Robots block nhầm.
- Noindex ngoài ý muốn.
- Canonical về domain cũ.
- Canonical về trang không tương đương.
- Sitemap chứa URL lỗi.
- Trang quan trọng không có internal links.
- URL mới bị duplicate.

### Nhóm lỗi rendering/content

- Main content không render.
- JavaScript/API errors.
- Title/H1 mất hoặc trùng.
- Nội dung cũ không được chuyển.
- Structured data mất.
- Hreflang sai.
- Hình ảnh hoặc tài nguyên bị chặn.

### Nhóm lỗi tracking/business

- Analytics tag không tải.
- Duplicate page_view hoặc conversion events.
- Source/medium bị thay đổi.
- Cross-domain measurement không hoạt động.
- Form hoặc checkout lỗi.
- Currency/transaction ID sai.
- CRM không nhận lead.

### Ưu tiên theo tác động

Ưu tiên lỗi ảnh hưởng:
1. Toàn site hoặc nhiều template.
2. URL có traffic/backlinks/conversion cao.
3. Crawl/indexability.
4. Trang giao dịch và chức năng chính.
5. Nhóm URL nhỏ hoặc lỗi có thể xử lý sau.

Không chỉ sắp xếp theo số lượng lỗi. Một lỗi trên trang checkout hoặc trang tạo phần lớn doanh thu có thể quan trọng hơn hàng trăm URL ít giá trị.

## 18. So sánh organic performance trước và sau

Khi migration đã có dữ liệu mới, so sánh hiệu suất tìm kiếm theo phạm vi tương đương.

### Search Console metrics

- Clicks.
- Impressions.
- CTR.
- Average position.
- Query groups.
- Pages.
- Country.
- Device.
- Search type.

### Analytics metrics

- Organic sessions.
- Organic users.
- Landing page sessions.
- Engaged sessions.
- Conversions/key events.
- Revenue.
- Conversion rate.
- Source/medium.

### So sánh theo URL mapping

Có thể tạo bảng:
- Old URL.
- New URL.
- Old clicks.
- New clicks.
- Old impressions.
- New impressions.
- Old sessions.
- New sessions.
- Old conversions.
- New conversions.
- Index status.
- Redirect validation.

Với mapping many-to-one, tổng hợp dữ liệu các URL nguồn theo quy tắc đã định trước để so với URL đích. Không đếm một URL đích nhiều lần khi nó nhận nhiều URL nguồn.

### So sánh theo cohort

Tạo các nhóm:
- Product pages.
- Category pages.
- Articles.
- Location pages.
- Locale.
- High-value pages.
- URL có backlinks.
- URL có traffic baseline cao.
- URL mới không có tiền thân.

Phân tích cohort giúp nhận diện migration ảnh hưởng một loại trang hoặc thị trường cụ thể.

### Không dùng tổng traffic làm bằng chứng duy nhất

Traffic toàn site có thể giữ ổn định do một nhóm URL tăng bù cho nhóm khác giảm. Cần báo cáo cả:
- Tổng.
- Median/trung bình mỗi URL.
- Tỷ lệ URL tăng/giảm.
- Các nhóm quan trọng.
- Phân phối thay đổi.

## 19. So sánh sessions và conversion sau migration

Một migration có thể giữ clicks nhưng làm hỏng trải nghiệm sau khi người dùng vào website.

### Analytics validation

- Measurement ID đúng?
- Tag có hoạt động trên template mới?
- Pageview có bị duplicate?
- Consent behavior có thay đổi?
- Source/medium có bị ghi thành referral hoặc direct?
- Landing page được ghi nhận đúng?
- Cross-domain journey có được cấu hình khi cần?
- Payment gateway hoặc hệ thống ngoài có tạo unwanted referrals?
- Event parameters còn đúng?

### Kiểm tra conversion

Với ecommerce:
- View item.
- Add to cart.
- Begin checkout.
- Purchase.
- Transaction ID.
- Revenue.
- Currency.
- Deduplication.

Với lead generation:
- Form view.
- Form submit.
- Successful submission.
- Phone/email click.
- CRM lead creation.
- Lead quality.

Không chỉ kiểm tra event được gửi; xác minh hành động thực sự thành công ở backend hoặc CRM khi có thể.

### Phân tích funnel

So sánh:
- Landing sessions.
- Product/detail views.
- Add to cart hoặc lead intent.
- Checkout/form start.
- Purchase/submission.
- Revenue/qualified lead.

Nếu sessions ổn nhưng conversion giảm, hãy kiểm tra giao diện, form, payment, navigation, tốc độ và dữ liệu event.

### Đối chiếu GSC với analytics

Clicks và sessions không phải cùng metric. So sánh xu hướng trong phạm vi gần tương đương, không kỳ vọng số liệu bằng nhau. Nếu GSC ổn nhưng sessions giảm mạnh, kiểm tra tracking, consent và landing page. Nếu cả hai cùng giảm, có thể có mất traffic thực tế nhưng vẫn cần xác minh các yếu tố khác.

## 20. Chọn kỳ theo dõi sau migration

Không phải mọi chỉ số đều có thể kết luận ngay sau deploy.

### Ngay sau deploy

Tập trung:
- Domain/DNS/TLS.
- HTTP status.
- Redirects.
- Robots/noindex.
- Canonical.
- Sitemap.
- Rendering.
- Analytics tag.
- Form/checkout.
- Các URL trọng yếu.

### Giai đoạn crawler xử lý lại

Theo dõi:
- Crawl requests.
- URL cũ được redirect.
- URL mới được phát hiện/crawl.
- Indexing status.
- Canonical selection.
- Sitemap processing.
- Các lỗi mới.

### Giai đoạn hiệu suất tìm kiếm

Theo dõi:
- Clicks và impressions.
- Query/page.
- Country/device.
- Organic sessions.
- Conversion.
- Cohort URL.
- Thay đổi SERP và nhu cầu.

Thời gian xử lý phụ thuộc quy mô website, crawl frequency, loại migration và trạng thái kỹ thuật. Không hứa hẹn mọi URL sẽ được index hoặc traffic phục hồi trong một số ngày cố định.

### So sánh nhiều cửa sổ

Có thể dùng:
- Baseline trước migration.
- Giai đoạn ngay sau deploy.
- Giai đoạn crawler xử lý.
- Giai đoạn ổn định tương đối.
- Cùng kỳ năm trước nếu có mùa vụ.

Đánh dấu ngày deploy, rollback, campaign, core updates và thay đổi khác trên biểu đồ.

## 21. Kiểm soát yếu tố gây nhiễu

Migration thường trùng với nhiều hoạt động khác. Cần ghi nhận chúng để tránh quy mọi biến động cho việc di chuyển.

### Các yếu tố thường gặp

- Mùa vụ và ngày lễ.
- Core update hoặc spam update.
- Đối thủ thay đổi nội dung.
- Chiến dịch quảng cáo/PR.
- Thay đổi giá và tồn kho.
- Backlinks mới hoặc mất.
- Thay đổi nội dung ngoài phạm vi migration.
- Thay đổi title, schema và internal links cùng lúc.
- Tracking/consent thay đổi.
- Sự cố server/CDN.
- Thay đổi search demand.

### Cách kiểm soát

- Giữ change log.
- Ghi các thay đổi đồng thời.
- So sánh cùng kỳ.
- Dùng URL mapping và cohort.
- Tách nhóm trang bị thay đổi nội dung khỏi nhóm chỉ đổi hạ tầng nếu có thể.
- Kiểm tra query demand và SERP.
- Báo cáo giới hạn khi không thể tách tác động.

Nếu migration kết hợp redesign, rewrite content, thay đổi URL và đổi tracking cùng lúc, sẽ khó xác định phần nào gây biến động. Ghi rõ điều này trong kết luận.

## 22. Đánh giá mức độ hoàn tất migration

Không nên dùng một tỷ lệ duy nhất để gọi migration hoàn tất. Có thể xây dựng scorecard theo lớp.

### Technical scorecard

- Mapping coverage.
- Redirect pass rate.
- 2xx rate trên URL đích.
- 4xx/5xx rate.
- Robots/noindex correctness.
- Canonical correctness.
- Sitemap validity.
- Internal link correctness.
- Rendering pass rate.
- Hreflang/schema validation.

### Search scorecard

- Old URL redirect processing.
- New URL discovery.
- New URL crawl.
- New URL indexing.
- Canonical selection.
- Clicks/impressions trend.
- Query coverage.
- Performance by cohort.

### Business scorecard

- Organic sessions.
- Landing page engagement.
- Conversion events.
- Leads/orders.
- Revenue.
- Conversion rate.
- Funnel completion.
- Mobile/desktop outcomes.

### Cách diễn giải

- Technical pass, search pending: website đã triển khai đúng, cần theo dõi crawler.
- Technical fail: khắc phục trước khi đánh giá hiệu suất.
- Search visibility giảm nhưng technical pass: điều tra ranking, demand, SERP và nội dung.
- Traffic ổn nhưng conversion giảm: kiểm tra trải nghiệm và tracking.
- Aggregate ổn nhưng cohort quan trọng giảm: xử lý theo nhóm URL.
- Measurement issue: sửa tracking và ghi chú khoảng dữ liệu bị ảnh hưởng.

## 23. Ví dụ thực hành: migration domain và URL

Một website chuyển từ domain cũ sang domain mới, đồng thời chuẩn hóa cấu trúc URL sản phẩm.

### Baseline trước migration

- 4.000 URL sản phẩm.
- 600 URL danh mục.
- 300 bài viết.
- Organic clicks và sessions theo URL trong 12 tuần.
- Crawl export có status, canonical, robots, title, H1 và internal links.
- Conversion và revenue theo landing page.
- Danh sách URL có backlinks.

### Kế hoạch mapping

- Product URL cũ sang product URL mới tương ứng.
- Category URL cũ sang category URL mới.
- Article URL cũ sang bài viết tương đương.
- Trang hết nội dung không có đích phù hợp được xử lý riêng.
- URL không đổi được xác minh.

### Kiểm tra sau deploy

1. Old URLs redirect tới đúng new URLs.
2. Redirect không tạo loop hoặc chain.
3. New URLs trả 200.
4. Canonical trỏ về domain mới.
5. Robots/noindex đúng.
6. Sitemap mới chỉ chứa URL chuẩn.
7. Internal links dùng URL mới.
8. Hreflang và schema cập nhật.
9. Analytics tag hoạt động.
10. Purchase và lead events được xác minh.

### Đánh giá sau migration

Không so tổng 4.900 URL cũ với tổng URL mới rồi kết luận từ chênh lệch. So từng cohort và URL mapping. Theo dõi old URL redirect, new URL discovery/indexing, clicks, sessions và conversions. Nếu product pages giảm nhưng articles ổn định, điều tra mapping/template sản phẩm thay vì chỉ nhìn tổng domain.

## 24. Ví dụ thực hành: clicks ổn định nhưng conversion giảm

Một migration redesign giữ URL và organic clicks tương đối ổn định nhưng doanh thu giảm.

### Dữ liệu minh họa

| Metric | Trước | Sau | Thay đổi |
|---|---:|---:|---:|
| GSC clicks | 30.000 | 29.700 | -1,0% |
| Organic sessions | 24.000 | 23.800 | -0,8% |
| Add to cart events | 3.600 | 3.000 | -16,7% |
| Purchases | 720 | 540 | -25,0% |
| Revenue | 900 triệu | 675 triệu | -25,0% |

### Nhận định

Acquisition gần ổn định nhưng funnel và conversion giảm. Đây chưa phải bằng chứng migration làm SEO mất traffic; cần điều tra trải nghiệm và tracking sau khi vào website.

### Điều tra

- Kiểm tra add-to-cart và checkout UI.
- Kiểm tra mobile interactions.
- Kiểm tra payment errors.
- Kiểm tra transaction ID và event deduplication.
- Kiểm tra giá, tồn kho và shipping.
- Đối chiếu CRM/order backend.
- Phân đoạn theo device và landing page.

### Kết luận minh họa

Nếu backend xác nhận đơn hàng giảm và checkout có lỗi trên mobile, ưu tiên khắc phục chức năng. Không đổi title hoặc nội dung SEO khi vấn đề chính nằm trong funnel.

## 25. Ví dụ thực hành: URL mới chưa index nhưng crawl đã thành công

Sau migration, crawler nội bộ crawl được 95% URL mới và hầu hết trả 200. Tuy nhiên, Search Console mới ghi nhận một phần URL được index.

### Điều tra

- Kiểm tra URL mới có trong sitemap.
- Kiểm tra internal links.
- Kiểm tra robots/noindex.
- Kiểm tra canonical.
- Kiểm tra duplicate hoặc nội dung mỏng.
- Xác minh old URL redirect đúng.
- Dùng URL Inspection cho nhóm URL quan trọng.
- Theo dõi logs và Page indexing theo thời gian.

### Diễn giải

Crawl thành công không bảo đảm index. Nếu kỹ thuật đúng và crawler đã truy cập, cần tiếp tục xem canonical, chất lượng, duplicate và quá trình xử lý của công cụ tìm kiếm. Không gửi lặp lại URL hàng loạt như cách ép index.

## 26. Quy trình so sánh migration

~~~mermaid
flowchart TD
    A[Xác định phạm vi và loại migration] --> B[Lưu baseline crawl, index, traffic và conversion]
    B --> C[Tạo URL inventory và mapping]
    C --> D[Crawl website cũ và lưu export]
    D --> E[Deploy migration và kiểm tra smoke test]
    E --> F[Crawl website mới cùng cấu hình]
    F --> G[So sánh redirects, status, robots, canonical và links]
    G --> H[Kiểm tra sitemap, rendering, hreflang và schema]
    H --> I[Theo dõi discovery, crawl và indexing]
    I --> J[So sánh clicks, sessions và conversions theo cohort]
    J --> K[Kiểm tra seasonality, campaigns và confounders]
    K --> L{Technical và business guardrails đạt?}
    L -- Không --> M[Khắc phục hoặc rollback theo incident plan]
    L -- Có --> N[Tiếp tục monitoring và đánh giá hiệu suất]
    N --> O[Lưu scorecard, evidence và đóng migration]
~~~

### Giai đoạn 1: Trước migration

- Xác định scope.
- Lưu baseline.
- Crawl website cũ.
- Tạo URL inventory.
- Hoàn thiện URL mapping.
- Kiểm tra analytics và conversion.
- Chốt tiêu chí nghiệm thu.

### Giai đoạn 2: Ngay sau deploy

- Kiểm tra DNS/TLS/domain.
- Kiểm tra redirects.
- Kiểm tra response code.
- Kiểm tra robots/noindex/canonical.
- Kiểm tra sitemap và internal links.
- Kiểm tra rendering.
- Kiểm tra tag và conversion.

### Giai đoạn 3: Crawler xử lý lại

- Theo dõi logs.
- Theo dõi crawl/index.
- Kiểm tra URL cũ và mới.
- Kiểm tra canonical selection.
- Sửa lỗi theo mức độ ảnh hưởng.

### Giai đoạn 4: Đánh giá hiệu suất

- So sánh Search Console.
- So sánh analytics.
- So sánh conversion và revenue.
- Phân tích theo cohort.
- Kiểm soát mùa vụ và các thay đổi khác.

### Giai đoạn 5: Đóng migration

- Hoàn thành technical scorecard.
- Ghi nhận search status.
- Ghi nhận business outcomes.
- Lưu evidence.
- Chuyển các vấn đề còn lại thành issue riêng.
- Duy trì redirect và monitoring.

## 27. Mẫu Migration Comparison Log

~~~text
MIGRATION ID:
WEBSITE:
OWNER:
MIGRATION TYPE:
SOURCE DOMAIN:
DESTINATION DOMAIN:
PLANNED DATE:
ACTUAL DEPLOY DATE:
TIMEZONE:

SCOPE
- URL patterns:
- Templates:
- Locales/markets:
- Systems changed:
- Exclusions:

BASELINE
- Crawl date/config:
- URL inventory:
- GSC property/date range:
- Analytics property/date range:
- Clicks/impressions:
- Organic sessions:
- Conversions/revenue:
- Important URLs/backlinks:
- Known existing issues:

URL MAPPING
- Old URL:
- New URL:
- Mapping type:
- Expected redirect:
- Canonical target:
- Sitemap status:
- Business priority:
- Validation result:

POST-MIGRATION TECHNICAL
- Crawl date/config:
- 2xx:
- 3xx:
- 4xx:
- 5xx:
- Redirect chains/loops:
- Robots/noindex:
- Canonical:
- Sitemap:
- Internal links:
- Rendering:
- Hreflang/schema:
- Performance:

INDEXING
- Old URL status:
- New URL discovery:
- New URL crawl:
- New URL index:
- Selected canonical:
- Follow-up URLs:

PERFORMANCE
- GSC clicks/impressions/CTR/position:
- Analytics sessions/users:
- Landing page cohorts:
- Country/device:
- Conversions:
- Revenue:
- Conversion rate:

CONFOUNDERS
- Seasonality:
- Search updates/SERP:
- Campaigns:
- Content/price/inventory changes:
- Tracking/consent changes:
- Infrastructure incidents:

DECISION
- Technical status:
- Search status:
- Business status:
- Open issues:
- Owner:
- Next review:
- Evidence links:
~~~

## 28. Scorecard trước và sau migration

| Lớp | Chỉ số | Trước | Sau | Kết quả/ghi chú |
|---|---|---|---|---|
| URL | Mapping coverage |  |  |  |
| Redirect | Valid redirect rate |  |  |  |
| Crawl | 2xx/4xx/5xx |  |  |  |
| Crawl | Robots blocked |  |  |  |
| Index | Indexable URLs |  |  |  |
| Index | New URLs indexed |  |  |  |
| Canonical | Correct canonical rate |  |  |  |
| Sitemap | Valid submitted URLs |  |  |  |
| Internal links | Links to final URLs |  |  |  |
| Rendering | Main content pass rate |  |  |  |
| Search | Clicks/impressions |  |  |  |
| Traffic | Organic sessions |  |  |  |
| Business | Leads/orders/revenue |  |  |  |
| UX | Core Web Vitals/errors |  |  |  |

### Cách chấm trạng thái

- Pass: đạt tiêu chí đã định.
- Watch: chưa có lỗi nghiêm trọng nhưng cần theo dõi.
- Fail: tiêu chí quan trọng không đạt.
- Pending: dữ liệu hoặc xử lý của crawler chưa đủ.
- Not applicable: không áp dụng cho loại migration.

Không đánh dấu Pass chỉ vì chưa thấy lỗi. Cần có bằng chứng và phạm vi kiểm tra.

## 29. Khi nào cần khắc phục hoặc rollback?

Không phải mọi dao động sau migration đều cần rollback. Quyết định dựa trên mức độ ảnh hưởng, nguyên nhân và khả năng khôi phục.

### Ưu tiên khắc phục ngay

- Redirect diện rộng sai đích.
- Robots/noindex chặn nhầm.
- Canonical trỏ về domain cũ.
- Hàng loạt URL quan trọng trả 4xx/5xx.
- Sitemap mới sai hoặc không truy cập.
- DNS/TLS khiến website không truy cập.
- Nội dung chính không render.
- Checkout/form hoặc chức năng quan trọng bị hỏng.
- Analytics/conversion tracking bị mất trên toàn site.

### Cân nhắc rollback

- Migration gây mất truy cập diện rộng.
- Không thể khắc phục nhanh lỗi routing/redirect nghiêm trọng.
- Nhiều trang quan trọng không thể crawl hoặc index do cấu hình mới.
- Chức năng kinh doanh cốt lõi bị hỏng.
- Rủi ro dữ liệu hoặc giao dịch.
- Có bản ổn định trước đó và rollback an toàn.

### Không rollback chỉ vì

- Một vài URL chưa được index ngay.
- Traffic dao động trong vài ngày đầu.
- Một báo cáo chưa cập nhật.
- Một query giảm nhưng các nhóm khác ổn.
- Search engine cần thời gian xử lý redirect và canonical.

Cần xác minh kỹ thuật trước, theo dõi quá trình xử lý và đánh giá xu hướng phù hợp. Rollback không thay thế việc sửa mapping, redirect hoặc dữ liệu đã thay đổi.

## 30. Những sai lầm thường gặp

- **Không lưu baseline:** không có điểm tham chiếu.
- **Chỉ so tổng traffic:** bỏ qua cohort và URL quan trọng.
- **Không có URL mapping:** không biết URL mới thay URL cũ nào.
- **Redirect tất cả về homepage:** tạo đích không tương đương.
- **Chỉ kiểm tra homepage:** bỏ sót lỗi template và thư mục.
- **Crawl hai phiên bản bằng cấu hình khác nhau:** so sánh không hợp lệ.
- **Coi crawl là index:** nhầm request với trạng thái chỉ mục.
- **So tổng indexed URLs:** không xét URL được hợp nhất hoặc loại bỏ.
- **Quên canonical:** URL mới vẫn trỏ về URL cũ.
- **Quên robots/noindex:** vô tình chặn toàn site hoặc nhóm trang.
- **Không cập nhật internal links:** người dùng và crawler vẫn đi qua redirect.
- **Sitemap chứa URL cũ:** tín hiệu discovery không nhất quán.
- **Bỏ qua hreflang:** locale trỏ sai domain hoặc URL.
- **Không kiểm tra rendering:** nội dung mới không có trong rendered DOM.
- **Không kiểm tra analytics:** tracking mất sau khi đổi template.
- **Clicks bằng sessions:** nhầm hai đơn vị đo.
- **Bỏ qua conversion:** traffic giữ nhưng checkout hỏng.
- **So sánh kỳ khác mùa vụ:** quy nhầm demand thành tác động migration.
- **Đóng migration quá sớm:** chưa theo dõi crawl/index và performance.
- **Xóa redirect sớm:** làm hỏng liên kết cũ và đường truy cập.
- **Rollback vì dao động ngắn hạn:** phản ứng với noise.
- **Không lưu change log:** khó xác định nguyên nhân và người phụ trách.

## Checklist so sánh trước và sau migration

- [ ] Loại migration, scope và mốc thời gian được ghi rõ.
- [ ] Baseline crawl, index, search, analytics và conversion đã lưu.
- [ ] URL inventory được chốt.
- [ ] URL mapping có đích tương đương và lý do cho URL bị loại.
- [ ] Crawl trước/sau dùng cấu hình có thể so sánh.
- [ ] Redirect hoạt động đúng và không có loop/chain không cần thiết.
- [ ] URL mới trả status phù hợp.
- [ ] Robots.txt và noindex đúng.
- [ ] Canonical trỏ tới URL mới mong muốn.
- [ ] Sitemap mới hợp lệ và chỉ chứa URL chuẩn.
- [ ] Internal links trỏ trực tiếp URL mới.
- [ ] Rendering và nội dung chính được xác minh.
- [ ] Hreflang và structured data được kiểm tra.
- [ ] Crawl errors và server errors được phân loại.
- [ ] Old URL và new URL được theo dõi riêng trong indexing.
- [ ] GSC property cũ/mới được xác minh và theo dõi.
- [ ] Analytics tag, source/medium và consent hoạt động.
- [ ] Form, checkout và conversion events được xác minh.
- [ ] Organic performance được so sánh theo URL mapping/cohort.
- [ ] Seasonality, search updates, campaigns và thay đổi đồng thời được ghi.
- [ ] Technical, search và business scorecards được cập nhật.
- [ ] Các issue còn lại có owner và follow-up date.
- [ ] Redirect và monitoring được duy trì sau khi đóng dự án.

## Ghi nhớ

Đánh giá migration cần dựa trên baseline và quan hệ giữa URL cũ với URL mới. Trước khi di chuyển, lưu crawl, indexing, Search Console, analytics, conversion và URL inventory. Sau migration, crawl lại với cấu hình tương đương; so sánh redirect, status, robots, canonical, sitemap, internal links, rendering và lỗi theo từng nhóm trang. Theo dõi riêng discovery, crawl, index và search visibility vì chúng là các trạng thái khác nhau. Đối chiếu clicks, sessions và conversions theo URL mapping/cohort, giữ nguyên định nghĩa metric và kiểm soát mùa vụ, chiến dịch, cập nhật tìm kiếm cùng thay đổi tracking. Khắc phục lỗi kỹ thuật hoặc chức năng nghiêm trọng ngay; không rollback chỉ vì biến động ngắn hạn hoặc URL chưa index tức thì. Lưu scorecard, evidence, issue owner và lịch theo dõi để chứng minh migration đã đạt yêu cầu kỹ thuật, tìm kiếm và kinh doanh.
