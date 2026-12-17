# Theo dõi biến động theo template, thư mục và nhóm thị trường

Tổng traffic organic của toàn website có thể trông ổn định trong khi một nhóm trang quan trọng đang suy giảm mạnh. Một template sản phẩm có thể mất impressions sau khi thay đổi canonical; thư mục blog có thể tăng nhờ nhu cầu theo mùa; phiên bản tiếng Anh có thể tăng trưởng trong khi thị trường Việt Nam giảm; hoặc một lỗi triển khai chỉ ảnh hưởng tới mobile. Nếu chỉ theo dõi một đường tổng clicks, những thay đổi đối nghịch giữa các nhóm sẽ che khuất nguyên nhân và làm chậm phản ứng.

Giám sát theo template, thư mục và nhóm thị trường giúp chuyển từ câu hỏi “website tăng hay giảm?” sang “nhóm nào thay đổi, thay đổi ở đâu, bắt đầu khi nào và tín hiệu nào có thể giải thích?”. Muốn làm được điều đó, cần có taxonomy URL nhất quán, quy tắc phân nhóm có thể kiểm tra, metric phù hợp với từng lớp dữ liệu, baseline có xét mùa vụ, cảnh báo có kiểm soát và quy trình điều tra dựa trên nhiều nguồn.

Bài học này hướng dẫn thiết kế hệ thống giám sát phân đoạn cho SEO: định nghĩa segment, ánh xạ URL, tổ chức dữ liệu theo template/thư mục/thị trường, phân rã biến động, tránh sai lệch do thay đổi cơ cấu traffic, xây dashboard và alert, chẩn đoán sự cố, dùng SQL trên dữ liệu đã chuẩn hóa và quản trị taxonomy theo thời gian. Các số liệu trong ví dụ là giả định để minh họa cách tính.

## 1. Vì sao cần giám sát theo segment?

Một chỉ số tổng hợp có thể che khuất các vấn đề cục bộ. Nếu một nhóm trang tăng 20% và một nhóm khác giảm 25%, tổng website có thể chỉ thay đổi nhẹ tùy tỷ trọng traffic của mỗi nhóm.

### Những tình huống tổng thể dễ che khuất

- Trang danh mục giảm nhưng blog tăng nhờ nhu cầu theo mùa.
- Mobile giảm trong khi desktop tăng.
- Một locale mất indexability nhưng các thị trường khác ổn định.
- Template sản phẩm bị lỗi metadata trên một phần URL.
- Một thư mục mới được phát hành tạo tăng trưởng, che lấp suy giảm ở thư mục cũ.
- Traffic branded tăng làm tổng clicks tăng dù non-branded giảm.
- Một nhóm URL bị redirect hoặc canonical sai, nhưng tổng property chưa giảm rõ.

### Segment giúp trả lời

- Nhóm nào đóng góp phần lớn mức tăng hoặc giảm?
- Vấn đề tập trung ở template, thư mục, thị trường hay giao điểm của chúng?
- Biến động xảy ra đồng loạt hay chỉ ở một số URL?
- Nhóm nào đang có xu hướng khác với baseline?
- Có sự kiện kỹ thuật hoặc kinh doanh nào trùng thời điểm?
- Mức độ ưu tiên phản ứng nên khác nhau ra sao?

Không cần phân đoạn càng nhiều càng tốt. Mục tiêu là tạo các nhóm có ý nghĩa vận hành và đủ dữ liệu để theo dõi.

## 2. Phân biệt template, thư mục và thị trường

Ba chiều này mô tả những khía cạnh khác nhau của website. Chúng có thể giao nhau, nhưng không thay thế cho nhau.

### Template

Template là kiểu cấu trúc hoặc mẫu trang được hệ thống dùng để tạo nội dung, ví dụ:
- Product detail.
- Category listing.
- Article.
- Location page.
- Brand page.
- Service landing page.
- Search result hoặc faceted listing.

Một lỗi trong template có thể ảnh hưởng hàng trăm hoặc hàng nghìn URL cùng lúc.

### Thư mục

Thư mục là vùng URL hoặc nhóm nội dung theo cấu trúc path, ví dụ:
- /blog/
- /products/
- /services/
- /guides/
- /locations/

Thư mục thường phản ánh tổ chức nội dung, nhưng không luôn tương ứng một template. Một thư mục có thể chứa nhiều template; cùng một template cũng có thể xuất hiện ở nhiều thư mục.

### Thị trường

Thị trường là phạm vi kinh doanh hoặc phiên bản phục vụ một nhóm khách hàng. Nó có thể được xác định bởi:
- Locale trong URL, chẳng hạn /vi-vn/ hoặc /en-sg/.
- Hostname hoặc subdomain.
- Ngôn ngữ và quốc gia mục tiêu.
- Currency, catalog hoặc availability.
- Hreflang cluster.
- Thị trường kinh doanh được khai báo trong CMS.

Country trong Search Console mô tả quốc gia của người tìm kiếm theo dữ liệu báo cáo. Nó không đồng nghĩa với market/locale mà trang được thiết kế để phục vụ. Một trang tiếng Việt có thể nhận clicks từ nhiều quốc gia; cần giữ hai khái niệm riêng.

## 3. Xác định mục tiêu và câu hỏi giám sát

Trước khi thiết kế dashboard, ghi rõ quyết định nào sẽ được hỗ trợ.

### Ví dụ câu hỏi

- Template sản phẩm có giảm clicks sau lần deploy gần nhất không?
- Thư mục /blog/ có tăng impressions nhưng CTR giảm không?
- Thị trường Việt Nam có suy giảm non-branded search trong khi Singapore ổn định không?
- Một template có lỗi indexability trên tất cả locale không?
- Mức giảm có tập trung ở mobile hay desktop?
- Một thư mục có nhiều URL mới nhưng không được crawl hoặc index không?
- Mức tăng tổng website đến từ nhóm nào?
- Nhóm trang nào cần kiểm tra ngay khi alert phát ra?

### Chuyển câu hỏi thành đặc tả

Mỗi câu hỏi nên có:
- Segment hoặc tổ hợp segment.
- Metric chính.
- Metric hỗ trợ.
- Grain thời gian.
- Baseline hoặc nhóm so sánh.
- Ngưỡng cảnh báo.
- Owner nhận cảnh báo.
- Hành động điều tra dự kiến.

Nếu không xác định được hành động sau cảnh báo, có thể metric đó chưa cần nằm trên dashboard vận hành.

## 4. Thiết kế taxonomy segment

Taxonomy là bộ định nghĩa chính thức để phân loại URL và dữ liệu. Cần ổn định đủ lâu để so sánh lịch sử, nhưng có cơ chế thay đổi khi website phát triển.

### Các chiều nền tảng

| Dimension | Ví dụ giá trị | Nguồn phân loại |
|---|---|---|
| Template | product, category, article | CMS, route hoặc page type |
| Directory | products, blog, services | URL path |
| Market | vi-vn, en-sg, en-us | Locale registry, host, CMS |
| Language | vi, en, th | Locale metadata |
| Search country | VN, SG, US | Search Console |
| Device | mobile, desktop, tablet | Search Console/analytics |
| Brand class | branded, non-branded | Query classification |
| Business line | retail, enterprise, support | CMS hoặc business mapping |

Không bắt buộc bật tất cả dimensions cho mọi báo cáo. Chọn chiều liên quan tới quyết định cần theo dõi.

### Quy tắc taxonomy

- Có danh sách giá trị được phép.
- Có định nghĩa cho từng giá trị.
- Có owner chịu trách nhiệm.
- Có ngày hiệu lực.
- Có giá trị unknown hoặc unmapped.
- Không dùng chuỗi tự do nếu có thể dùng mã chuẩn.
- Không thay đổi định nghĩa cũ mà không lưu version.

## 5. Xây dựng URL-to-segment mapping

Muốn so sánh theo thời gian, cần ánh xạ URL tới template, thư mục và market một cách nhất quán.

### Thứ tự nguồn ưu tiên

Có thể dùng kết hợp:
1. Metadata có cấu trúc từ CMS hoặc database sản phẩm.
2. Route/template ID do ứng dụng cung cấp.
3. Locale registry và market configuration.
4. URL path pattern.
5. Quy tắc suy luận dự phòng.

CMS thường đáng tin hơn việc đoán template từ slug, nhưng phải kiểm tra độ đầy đủ và thời điểm cập nhật.

### Không phân loại chỉ bằng từ trong slug

Một URL chứa /guide/ không chắc là article; nó có thể là landing page hoặc tài liệu hỗ trợ. Một URL /products/ có thể là category hoặc product detail. Dùng route ID hoặc metadata nếu có.

### Mapping nên có các trường

| Trường | Ý nghĩa |
|---|---|
| normalized_url | URL chuẩn hóa dùng để nối dữ liệu |
| raw_url | URL gốc được quan sát |
| template | Template của trang |
| directory | Nhóm path |
| market | Thị trường website phục vụ |
| language | Ngôn ngữ nội dung |
| page_type | Loại nội dung chi tiết nếu cần |
| valid_from | Ngày bắt đầu hiệu lực |
| valid_to | Ngày kết thúc hiệu lực |
| mapping_source | CMS, route, rule hoặc manual |
| mapping_version | Phiên bản quy tắc |
| confidence | Mức tin cậy nếu có suy luận |

### Xử lý URL chưa ánh xạ

Không bỏ im lặng URL chưa phân loại. Đưa vào unknown hoặc unmapped, theo dõi tỷ lệ và tạo công việc bổ sung mapping. Nếu nhóm unknown tăng đột ngột, có thể website vừa phát hành route mới hoặc quy tắc phân loại bị lỗi.

## 6. Chuẩn hóa URL trước khi phân nhóm

Cùng một trang có thể xuất hiện dưới nhiều URL do protocol, hostname, trailing slash, query parameter hoặc redirect. Nếu mapping không chuẩn hóa, một segment có thể bị chia nhỏ hoặc đếm trùng.

### Các bước chuẩn hóa cần định nghĩa

- Hostname chuẩn.
- HTTP/HTTPS.
- Quy tắc www/non-www.
- Chữ hoa/chữ thường trong path theo đặc tính máy chủ.
- Trailing slash.
- URL encoding.
- Query parameters.
- Fragment.
- Redirect và canonical mapping.
- Locale prefix.

### Giữ cả URL gốc và URL chuẩn

Không ghi đè raw URL. Duy trì:
- raw_url: địa chỉ nguồn.
- normalized_url: địa chỉ sau quy tắc chuẩn hóa.
- canonical_url: canonical quan sát được nếu có.
- final_url: URL cuối sau redirect nếu có.

Các trường này phục vụ câu hỏi khác nhau. Không tự động coi normalized URL là canonical mà Google chọn.

### Thận trọng với query parameters

Không loại mọi query string. Một số tham số thay đổi nội dung hoặc phiên bản sản phẩm; một số chỉ là tracking. Quy tắc cần theo loại URL và mục tiêu phân tích.

## 7. Chọn grain dữ liệu cho monitoring

Grain là cấp độ mỗi dòng dữ liệu đại diện. Không xác định grain sẽ dẫn tới join sai và cộng metrics nhiều lần.

### Các grain thường dùng

- Property × date × search type.
- Page × date × search type.
- Page × date × device.
- Segment × date × search type.
- Query × date × market/search country.
- Template × market × date.
- Directory × market × date.

### Grain vận hành gợi ý

Giữ dữ liệu page-level và daily ở lớp nền, sau đó tổng hợp thành:
- Daily segment summary.
- Weekly segment summary.
- Monthly trend.
- Alert feature table.

Điều này cho phép truy ngược từ segment bất thường về URL cụ thể.

### Không cộng các bảng khác grain

Không cộng property-level với page-level. Không cộng query-level với page-level nếu cùng metrics có thể bị lặp. Mỗi mart cần ghi rõ grain và nguồn.

## 8. Chọn metric cho từng lớp giám sát

Không một metric nào giải thích đầy đủ hiệu suất SEO. Cần kết hợp tín hiệu tìm kiếm, trải nghiệm, kỹ thuật và kinh doanh.

### Search performance

- Clicks.
- Impressions.
- CTR.
- Average position.
- Branded/non-branded clicks.
- Search appearance khi có dữ liệu.

### Analytics và kinh doanh

- Organic sessions.
- Engaged sessions hoặc engagement metric theo định nghĩa analytics.
- Key events.
- Leads và qualified leads.
- Transactions, revenue và contribution.
- Conversion rate theo mẫu số được định nghĩa.

### Technical signals

- HTTP status distribution.
- Canonical mismatch.
- Noindex/robots changes.
- Indexing status.
- Internal link count.
- Crawl requests và response codes từ server logs.
- Render errors.
- Sitemap eligibility.
- Core Web Vitals hoặc response time.

### Đặt tên metric rõ

Ví dụ organic_clicks_gsc, organic_sessions_ga4, qualified_leads_crm giúp tránh nhầm các metric cùng được gọi chung là organic traffic.

## 9. Theo dõi template như một đơn vị rủi ro kỹ thuật

Template là một đơn vị quan trọng vì một thay đổi code có thể tác động tới nhiều URL.

### Các tín hiệu nên theo dõi

- Số URL thuộc template.
- Clicks và impressions theo ngày.
- Tỷ lệ URL indexable.
- Canonical đúng theo quy tắc.
- Tỷ lệ HTTP 200, 3xx, 4xx và 5xx.
- Số internal links tới template.
- Nội dung chính có trong raw/rendered HTML.
- Structured data validity khi liên quan.
- Response time và lỗi rendering.
- Số URL mới hoặc URL bị loại.

### Cohort theo phiên bản template

Khi template thay đổi, lưu:
- Template ID.
- Version hoặc release ID.
- Ngày deploy.
- Nhóm URL nhận phiên bản.
- Ngày rollback nếu có.
- Các thay đổi đi kèm.

Điều này giúp so sánh URL dùng phiên bản cũ và mới, đồng thời tránh coi toàn bộ template là một nhóm không đổi trong suốt lịch sử.

### Phân biệt lỗi template với lỗi nội dung

Nếu mọi URL cùng template suy giảm, kiểm tra template, rendering và deploy. Nếu chỉ một số URL giảm, kiểm tra nội dung, intent, canonical riêng hoặc thay đổi liên kết của từng trang.

## 10. Theo dõi thư mục và cấu trúc thông tin

Thư mục thường tương ứng nhóm nội dung hoặc mục tiêu kinh doanh. Monitoring theo path giúp phát hiện vùng website thay đổi bất thường.

### Các tín hiệu

- URL count theo thư mục.
- New/removed URLs.
- Clicks và impressions.
- CTR và position.
- Tỷ lệ URL indexable.
- Sitemap coverage.
- Internal links và depth.
- 404/redirect/5xx.
- Organic landing sessions và conversions.

### Theo dõi tăng trưởng URL

Nếu thư mục /blog/ tăng từ 2.000 lên 8.000 URL trong thời gian ngắn, cần biết:
- Nội dung mới có được duyệt và xuất bản không?
- Có archive hoặc tag pages phát sinh hàng loạt không?
- Pagination hoặc filter tạo URL không cần thiết không?
- Sitemap có phản ánh đúng URL chuẩn không?
- Internal links có hỗ trợ khám phá không?
- Chất lượng nội dung có đồng đều không?

Tăng số URL không đồng nghĩa tăng giá trị tìm kiếm.

### Theo dõi thay đổi taxonomy

Nếu chuyển bài viết từ /blog/ sang /guides/, lịch sử theo thư mục sẽ thay đổi dù nội dung và hiệu suất có thể không đổi. Cần lưu migration mapping và báo cáo riêng tác động của việc đổi cấu trúc.

## 11. Theo dõi theo thị trường, locale và quốc gia tìm kiếm

Monitoring theo thị trường giúp phát hiện vấn đề bản địa hóa, indexability và nhu cầu khác nhau.

### Market website và search country

Giữ riêng:
- market: thị trường website nhắm tới.
- locale: phiên bản ngôn ngữ/khu vực.
- language: ngôn ngữ nội dung.
- search_country: quốc gia của người tìm kiếm trong báo cáo GSC.
- currency/catalog: cấu hình thương mại nếu có.

Một URL /en/ có thể nhận traffic từ nhiều quốc gia. Không suy ra thị trường kinh doanh chỉ từ search_country.

### Metric theo thị trường

- Clicks và impressions.
- Branded/non-branded demand.
- CTR và position.
- Indexability theo locale.
- Hreflang correctness.
- Organic sessions và conversion.
- Revenue/lead theo currency và thị trường.
- Tỷ lệ trang thiếu nội dung bản địa hóa.

### Cẩn trọng khi so sánh thị trường

Thị trường khác nhau về:
- Quy mô nhu cầu.
- Ngôn ngữ và hành vi tìm kiếm.
- Mức độ cạnh tranh.
- Mùa vụ và ngày lễ.
- Giá và availability.
- Mức độ trưởng thành của website.

So sánh xu hướng trong cùng thị trường thường hữu ích hơn so sánh số clicks tuyệt đối giữa hai thị trường có quy mô khác nhau.

## 12. Tạo segment kết hợp mà không bùng nổ số nhóm

Nếu kết hợp template, directory, market, device, country, brand và intent cùng lúc, số segment có thể tăng rất nhanh. Nhiều segment sẽ có quá ít dữ liệu để phân tích.

### Cách tiếp cận nhiều lớp

**Lớp 1 — Segment chính:** template, directory, market.

**Lớp 2 — Dimension chẩn đoán:** device, search country, branded/non-branded, search appearance.

**Lớp 3 — URL/query drilldown:** chỉ dùng khi một segment chính có bất thường.

Không cần tạo dashboard cho mọi tổ hợp có thể có.

### Quy tắc tạo segment

- Có ý nghĩa với quyết định.
- Có số lượng URL hoặc volume đủ để theo dõi.
- Có owner.
- Có metric chính.
- Có baseline.
- Có hành động khi bất thường.
- Không trùng lặp khi dùng để phân rã tổng.

### Phân biệt segment rời nhau và segment chồng lặp

Các thư mục có thể được định nghĩa rời nhau để tổng hợp toàn site. Nhưng các dashboard theo template và market là những lát cắt khác nhau và có thể chồng lặp. Không cộng tổng của hai dashboard để tạo tổng website.

## 13. Thiết lập baseline theo từng segment

Mỗi segment có mức traffic, biến động và mùa vụ khác nhau. Dùng một ngưỡng chung cho mọi nhóm sẽ tạo nhiều cảnh báo sai hoặc bỏ lỡ vấn đề.

### Baseline cần ghi

- Khoảng thời gian tham chiếu.
- Metric và grain.
- Segment definition/version.
- Ngày bị loại do tracking hoặc sự cố.
- Cách xử lý mùa vụ.
- Nguồn dữ liệu và trạng thái final/provisional.
- Số URL và volume nền.

### Các cách so sánh

- WoW: tuần này so với tuần trước.
- YoY: so cùng kỳ năm trước.
- Rolling 7/28 days: so cửa sổ trượt.
- Same weekdays: so các ngày tương ứng trong tuần.
- Pre/post: trước và sau deploy hoặc thay đổi.
- Control segment: so với nhóm không nhận can thiệp.

Không dùng WoW đơn lẻ cho website có mùa vụ hoặc traffic biến động mạnh. YoY cũng cần xem xét ngày lễ thay đổi và cơ cấu website.

### Chọn baseline đủ ổn định

Một baseline quá ngắn dễ bị nhiễu. Baseline quá dài có thể trộn nhiều phiên bản template hoặc cấu trúc website khác nhau. Chọn cửa sổ theo chu kỳ kinh doanh và lịch sử thay đổi.

## 14. Phân rã thay đổi tổng thành đóng góp của segment

Khi các segment được định nghĩa rời nhau và bao phủ cùng một phạm vi, tổng thay đổi bằng tổng thay đổi tuyệt đối của từng segment.

\[
\Delta Total = \sum_{i=1}^{n}\Delta Segment_i
\]

### Ví dụ giả định

Website có bốn nhóm rời nhau, cùng search type và cùng cửa sổ thời gian:

| Segment | Kỳ trước | Kỳ hiện tại | Chênh lệch | Thay đổi |
|---|---:|---:|---:|---:|
| VI category template | 10.000 | 8.800 | -1.200 | -12,0% |
| EN product template | 40.000 | 40.400 | +400 | +1,0% |
| VI article template | 30.000 | 29.700 | -300 | -1,0% |
| Other market/category | 20.000 | 17.100 | -2.900 | -14,5% |
| **Tổng** | **100.000** | **96.000** | **-4.000** | **-4,0%** |

Tổng website giảm 4.000 clicks, tương đương 4%. Nhóm Other market/category đóng góp -2.900 clicks, là phần giảm lớn nhất trong ví dụ.

### Tỷ trọng đóng góp vào mức giảm

Có thể tính:

\[
Contribution_i = \frac{\Delta Segment_i}{\Delta Total}
\]

Khi tổng thay đổi âm, dấu và cách diễn giải cần được giữ rõ. Với ví dụ:
- Other market/category: \(-2.900/-4.000=72,5\%\) mức giảm ròng.
- VI category: \(-1.200/-4.000=30\%\).
- VI article: \(-300/-4.000=7,5\%\).
- EN product: \(+400/-4.000=-10\%\), tức nhóm này bù lại 10% mức giảm.

Các tỷ lệ có thể vượt 100% hoặc âm khi một số nhóm tăng bù cho nhóm giảm. Đó không phải lỗi nếu segment rời nhau và phép tính được giải thích đúng.

## 15. Phân biệt thay đổi volume và thay đổi tỷ trọng

Một segment có thể tăng tỷ trọng trong tổng traffic chỉ vì các nhóm khác giảm, dù clicks của chính nó không tăng.

### Hai chỉ số khác nhau

- Segment volume: clicks hoặc sessions tuyệt đối của nhóm.
- Segment share: phần trăm nhóm đóng góp vào tổng.

\[
Share_i = \frac{Metric_i}{Total\ Metric}\times100\%
\]

Ví dụ:
- Nhóm A giữ nguyên 10.000 clicks.
- Tổng website giảm từ 100.000 xuống 80.000.
- Share của A tăng từ 10% lên 12,5%.

Nhóm A không tăng clicks; tỷ trọng tăng do mẫu số giảm.

### Cách báo cáo

Hiển thị volume và share cạnh nhau. Không gọi segment share tăng là tăng trưởng nếu volume không tăng.

## 16. Kiểm soát mix shift và Simpson's paradox

Cơ cấu traffic giữa các nhóm có thể thay đổi theo thời gian. Một metric tổng hợp như CTR hoặc conversion rate có thể đổi chỉ vì tỷ trọng segment thay đổi.

### Ví dụ

Một website có traffic từ hai nhóm:
- Nhóm A có CTR cao.
- Nhóm B có CTR thấp.

Nếu tỷ trọng impressions chuyển từ A sang B, CTR tổng có thể giảm dù CTR của từng nhóm không đổi. Ngược lại, CTR tổng có thể tăng dù từng nhóm giảm nếu tỷ trọng chuyển sang nhóm vốn có CTR cao hơn.

### Cách kiểm tra

- Xem metric theo segment.
- Xem tỷ trọng impressions hoặc sessions của từng segment.
- So sánh cùng mix hoặc chuẩn hóa trọng số khi cần.
- Kiểm tra thay đổi số URL trong từng nhóm.
- Phân tích theo template × market thay vì chỉ tổng.

### Không chuẩn hóa tùy tiện

Một metric chuẩn hóa chỉ hữu ích nếu trọng số và mục tiêu được định nghĩa. Giữ cả số tổng thực tế và số chuẩn hóa để người đọc thấy khác biệt giữa thay đổi hiệu suất bên trong nhóm và thay đổi cơ cấu.

## 17. Theo dõi xu hướng và phát hiện bất thường

Một alert không nên chỉ so hai điểm dữ liệu. Dùng baseline và lịch sử đủ để nhận diện biến động bất thường.

### Phương pháp đơn giản

- So rolling average 7 hoặc 28 ngày.
- So cùng ngày trong tuần.
- So cùng kỳ năm trước.
- Dùng median để giảm ảnh hưởng outlier.
- Theo dõi tỷ lệ thay đổi và chênh lệch tuyệt đối.
- So với segment đối chứng hoặc tổng thị trường.

### Phương pháp nâng cao

Khi dữ liệu đủ và đội ngũ có năng lực thống kê, có thể dùng:
- Control charts.
- Seasonal decomposition.
- Change-point detection.
- Robust z-score.
- Forecast residuals.
- Difference-in-differences cho nhóm can thiệp/đối chứng.

Các phương pháp này có giả định riêng. Không dùng ngưỡng z-score hoặc control limits máy móc cho chuỗi có mùa vụ, autocorrelation hoặc volume rất thấp.

### Tách anomaly khỏi business event

Một đợt giảm có thể là bất thường kỹ thuật hoặc biến động hợp lý do:
- Ngày lễ.
- Hết hàng.
- Thay đổi giá.
- Campaign kết thúc.
- Sản phẩm ngừng kinh doanh.
- Thị trường giảm nhu cầu.

Dashboard cần có lịch sự kiện để hỗ trợ diễn giải.

## 18. Thiết kế cảnh báo theo segment

Alert cần đủ nhạy để phát hiện sự cố nhưng không quá ồn khiến người nhận bỏ qua.

### Thành phần của một alert

- Segment ID và định nghĩa.
- Metric bị ảnh hưởng.
- Giá trị hiện tại.
- Baseline.
- Chênh lệch tuyệt đối và tương đối.
- Số URL hoặc mẫu số liên quan.
- Thời gian bắt đầu.
- Mức confidence của dữ liệu.
- Các tín hiệu đi kèm.
- Owner và bước điều tra đầu tiên.

### Ví dụ rule minh họa

Cảnh báo khi đồng thời:
- Organic clicks của một segment giảm hơn 20% so với baseline tương ứng.
- Mức giảm tuyệt đối vượt 300 clicks.
- Dữ liệu đủ hoàn tất.
- Biến động kéo dài ít nhất hai ngày so sánh hoặc vượt điều kiện xác nhận.

Ngưỡng phải hiệu chỉnh theo segment. Với nhóm nhỏ, phần trăm thay đổi lớn có thể chỉ là vài clicks; cần volume threshold và mẫu số tối thiểu.

### Phân cấp alert

- Critical: sự cố diện rộng, indexability hoặc server lỗi trên nhóm trang cốt lõi.
- High: suy giảm lớn ở segment quan trọng, có bằng chứng lặp lại.
- Medium: bất thường cần điều tra trong kỳ làm việc.
- Informational: thay đổi đáng theo dõi nhưng chưa cần phản ứng ngay.

Không dùng một ngưỡng chung cho mọi template và market.

## 19. Kết hợp nhiều tín hiệu để chẩn đoán

Clicks giảm không chỉ có một nguyên nhân. Kết hợp impressions, CTR, position, indexing, logs và analytics để thu hẹp giả thuyết.

### Ma trận chẩn đoán ban đầu

| Tín hiệu | Giả thuyết cần kiểm tra |
|---|---|
| Impressions giảm, position xấu đi | Mất thứ hạng, cạnh tranh, nội dung hoặc technical issue |
| Impressions giảm, position ổn định | Nhu cầu giảm, query mix thay đổi hoặc mất eligibility |
| Impressions ổn định, CTR giảm | SERP thay đổi, title/snippet hoặc mix query/device |
| Clicks giảm, GSC ổn định nhưng GA4 sessions giảm | Tracking, redirect, consent hoặc landing page loading |
| Indexable URLs giảm | Robots, noindex, canonical, server hoặc template change |
| 5xx tăng | Hạ tầng, deploy, CDN hoặc origin |
| Một market giảm, market khác ổn định | Locale, hreflang, bản địa hóa hoặc nhu cầu riêng |
| Một template giảm trên nhiều thư mục | Lỗi template hoặc component dùng chung |
| Một thư mục giảm trên nhiều template | Vấn đề taxonomy, internal linking hoặc nội dung theo chủ đề |

Đây là hướng điều tra, không phải kết luận tự động. Một tín hiệu có thể có nhiều nguyên nhân.

## 20. Phân tích template × directory × market

Khi phát hiện bất thường ở một chiều, giao điểm giữa các chiều giúp thu hẹp phạm vi.

### Ví dụ cách drill down

1. Toàn website giảm clicks.
2. Phân theo market: chỉ vi-vn giảm mạnh.
3. Trong vi-vn, phân theo directory: /products/ và /categories/ giảm.
4. Trong hai thư mục đó, phân theo template: product detail ổn định, category listing giảm.
5. Kiểm tra category template tại vi-vn: canonical thay đổi sau deploy.
6. Kiểm tra URL mẫu và xác định logic locale tạo canonical sai.

### Không tạo quá nhiều lát cắt cùng lúc

Drill down theo trình tự giúp giảm số nhóm nhỏ và dễ theo dõi giả thuyết. Bắt đầu bằng market hoặc template có tín hiệu rõ, sau đó thêm chiều cần thiết.

### Kiểm tra mẫu số

Nếu một tổ hợp chỉ có 12 URL hoặc rất ít impressions, không nên diễn giải một tỷ lệ biến động như bằng chứng chắc chắn. Hiển thị số URL, clicks và impressions cùng tỷ lệ.

## 21. Theo dõi indexability và crawl health theo segment

Hiệu suất tìm kiếm có thể giảm sau khi vấn đề crawl/index xuất hiện. Cần theo dõi kỹ thuật cùng segment mà dashboard hiệu suất sử dụng.

### Các metric kỹ thuật

- URL discovered.
- URL crawled.
- URL trả 200/3xx/4xx/5xx.
- URL bị robots block.
- URL có noindex.
- Canonical mismatch.
- URL trong sitemap nhưng không indexable.
- Crawl requests theo template/path.
- Render success rate.
- Internal link depth.
- Orphan candidates.

### Cohort URL

Theo dõi một cohort URL ổn định theo thời gian:
- URL có mặt trước deploy.
- URL mới xuất bản.
- URL đã redirect hoặc retired.
- URL thuộc template version cụ thể.
- URL trong một market.

Nếu mỗi kỳ dùng một tập URL khác nhau, thay đổi metric có thể đến từ thay đổi composition thay vì hiệu suất từng trang.

### GSC indexing report không phải bảng đầy đủ theo mọi segment

Một số báo cáo GSC cung cấp dữ liệu tổng hợp hoặc mẫu URL. Dùng crawl, logs, sitemap và URL Inspection phù hợp để điều tra sâu; không giả định có thể lấy mọi trạng thái index theo từng URL bằng một phép export duy nhất.

## 22. Theo dõi nội dung và nhu cầu tìm kiếm theo nhóm

Không phải mọi biến động là lỗi kỹ thuật. Một segment có thể giảm vì nội dung không còn đáp ứng intent hoặc nhu cầu thị trường thay đổi.

### Các tín hiệu nội dung

- Impressions theo query cluster.
- Clicks và CTR theo landing page.
- Query mới và query mất impressions.
- Branded/non-branded mix.
- Trang mới và trang cũ.
- Content freshness và ngày cập nhật.
- Overlap giữa các trang cùng intent.
- Internal links và đường dẫn tới trang quan trọng.

### Phân biệt demand decline và visibility decline

- Nếu nhu cầu tìm kiếm của thị trường giảm, nhiều nhóm hoặc nguồn độc lập có thể cùng suy giảm.
- Nếu nhu cầu tương đối ổn nhưng position/impressions của website giảm, kiểm tra visibility, nội dung và kỹ thuật.
- Nếu impressions ổn định nhưng clicks giảm, kiểm tra CTR và SERP.
- Nếu query mix thay đổi, phân tích lại theo cluster và intent.

Dữ liệu xu hướng tìm kiếm bên ngoài chỉ là tín hiệu tham khảo, không phải phép đo tuyệt đối toàn bộ nhu cầu.

## 23. Xây dashboard theo ba lớp

Một dashboard tốt phục vụ cả lãnh đạo, SEO lead và người trực tiếp điều tra.

### Lớp 1 — Tổng quan

- Organic clicks và impressions toàn property.
- Thay đổi WoW/YoY.
- Top segment tăng/giảm.
- Alert đang mở.
- Ngày dữ liệu cuối cùng và trạng thái hoàn tất.

### Lớp 2 — Segment performance

Bảng hoặc heatmap theo:
- Template.
- Directory.
- Market.
- Template × market.
- Directory × market.

Các cột:
- URL count.
- Clicks.
- Impressions.
- CTR.
- Position.
- Organic sessions.
- Conversions hoặc qualified leads.
- Change absolute và relative.

### Lớp 3 — Diagnostic drilldown

- URL cụ thể.
- Query cluster.
- Device và search country.
- HTTP status.
- Canonical/robots.
- Crawl/render errors.
- Deployment timeline.
- Owner và ticket.

Không đặt tất cả dữ liệu vào một màn hình. Dùng liên kết hoặc bộ lọc để đi từ tổng quan tới nguyên nhân.

## 24. Ví dụ SQL tổng hợp theo template, thư mục và market

Ví dụ dưới đây giả định đã có hai bảng chuẩn hóa:
- fact_gsc_page_daily: dữ liệu Search Console ở grain page × date × search type.
- dim_page_segment_history: mapping URL sang template, directory và market với ngày hiệu lực.

Tên bảng và cột cần thay theo warehouse thực tế. Đảm bảo mapping không có hai bản ghi hiệu lực cho cùng một URL trong cùng ngày.

~~~sql
-- BigQuery Standard SQL: weekly segment monitoring
WITH page_daily AS (
  SELECT
    data_date,
    normalized_url,
    SUM(clicks) AS clicks,
    SUM(impressions) AS impressions
  FROM project.dataset.fact_gsc_page_daily
  WHERE property_id = @property_id
    AND search_type = 'web'
    AND data_date BETWEEN @start_date AND @end_date
  GROUP BY data_date, normalized_url
),
mapped AS (
  SELECT
    p.data_date,
    p.normalized_url,
    d.template,
    d.directory,
    d.market,
    p.clicks,
    p.impressions
  FROM page_daily AS p
  LEFT JOIN project.dataset.dim_page_segment_history AS d
    ON p.normalized_url = d.normalized_url
   AND p.data_date >= d.valid_from
   AND (d.valid_to IS NULL OR p.data_date < d.valid_to)
)
SELECT
  DATE_TRUNC(data_date, WEEK(MONDAY)) AS week_start,
  COALESCE(template, 'unknown') AS template,
  COALESCE(directory, 'unknown') AS directory,
  COALESCE(market, 'unknown') AS market,
  COUNT(DISTINCT normalized_url) AS active_urls,
  SUM(clicks) AS clicks,
  SUM(impressions) AS impressions,
  SAFE_DIVIDE(SUM(clicks), SUM(impressions)) AS ctr
FROM mapped
GROUP BY week_start, template, directory, market
ORDER BY week_start, market, directory, template;
~~~

### Kiểm tra trước khi dùng

- Bảng nguồn chỉ chứa một grain phù hợp; không trộn query-level và page-level.
- Mapping có hiệu lực đúng ngày.
- Không có khoảng thời gian mapping chồng lấn.
- URL chuẩn hóa giống nhau giữa fact và dimension.
- unknown được theo dõi như một nhóm riêng.
- Search type và property scope nhất quán.

Nếu mapping chồng lấn, join sẽ nhân bản clicks và impressions. Cần kiểm tra uniqueness trước khi dùng kết quả trong dashboard.

## 25. Thiết kế alert runbook và quy trình phản ứng

Một alert chỉ có giá trị khi người nhận biết cách xác minh và hành động.

### Nội dung runbook

1. Xác nhận dữ liệu đã hoàn tất và không có lỗi pipeline.
2. Xác định segment, metric và thời điểm bắt đầu.
3. Kiểm tra mức thay đổi tuyệt đối và tương đối.
4. So với baseline, cùng kỳ và segment đối chứng.
5. Drill down template, directory, market và device.
6. Kiểm tra deploy, CMS, robots, canonical, sitemap và redirect.
7. Kiểm tra Search Console, analytics, crawl và server logs.
8. Xác định phạm vi URL và mức ưu tiên.
9. Giao owner, ghi giả thuyết và bước tiếp theo.
10. Theo dõi sau khắc phục và đóng alert khi đạt điều kiện.

### Phân biệt cảnh báo và incident

- Alert là tín hiệu cần xác minh.
- Incident là sự cố đã được xác nhận hoặc có rủi ro đủ lớn cần quy trình phản ứng.
- Finding là vấn đề đã được ghi nhận với bằng chứng và phạm vi.
- Root cause là nguyên nhân đã được xác định.

Không tự động tạo incident cho mọi anomaly.

### Điều kiện đóng alert

- Metric trở lại trong phạm vi baseline theo quy tắc.
- Nguyên nhân đã được xử lý hoặc chấp nhận.
- Dữ liệu đủ hoàn tất.
- Không có regression đáng kể.
- Owner ghi nhận kết quả và thời điểm.

## 26. Quản trị thay đổi segment theo thời gian

Website thay đổi cấu trúc, thêm locale, đổi template hoặc di chuyển thư mục. Nếu taxonomy thay đổi mà không lưu lịch sử, dashboard có thể tạo ra biến động giả.

### Các trường hợp cần versioning

- URL migration.
- Đổi thư mục.
- Thêm hoặc gộp template.
- Thay đổi market/locale.
- CMS chuyển loại nội dung.
- Một route được chia thành nhiều template.
- Đổi quy tắc chuẩn hóa URL.

### Quản lý effective date

Mỗi mapping nên có valid_from và valid_to. Khi phân tích lịch sử, dùng mapping có hiệu lực tại ngày dữ liệu hoặc tạo thêm góc nhìn theo taxonomy hiện tại với nhãn rõ.

### Hai cách xem lịch sử

- As-was: phân loại theo cấu trúc tại thời điểm đó.
- Restated: phân loại dữ liệu lịch sử theo taxonomy hiện tại để so sánh nhóm tương đương.

Cả hai có ích nhưng trả lời câu hỏi khác nhau. Giữ nguồn mapping và ngày restatement để có thể tái lập báo cáo.

## 27. Đảm bảo chất lượng dữ liệu và coverage

Dashboard có thể đẹp nhưng sai nếu segment mapping thiếu, dữ liệu trễ hoặc metric bị nhân bản.

### Kiểm tra coverage

- Tỷ lệ URL có template.
- Tỷ lệ URL có directory.
- Tỷ lệ URL có market.
- Tỷ lệ clicks/impressions thuộc nhóm unknown.
- Số URL trùng khóa.
- Số URL mapping chồng lấn.
- Ngày dữ liệu thiếu.
- Tỷ lệ dữ liệu provisional.
- Chênh lệch tổng giữa raw và mart.

### Kiểm tra logic

- Tổng segment rời nhau phải đối chiếu được với tổng nguồn trong cùng scope.
- Segment chồng lặp không được cộng thành total.
- CTR phải tính từ tổng clicks/impressions.
- Không lấy trung bình cộng CTR segment để tạo CTR toàn site.
- Position cần giữ đúng định nghĩa và cách tổng hợp.
- URL count phải nói rõ là active URLs, crawled URLs hay indexed URLs.

### Theo dõi data freshness

Hiển thị last_successful_load, latest_complete_date và trạng thái pipeline. Không so sánh ngày hiện tại chưa hoàn tất với một baseline hoàn chỉnh mà không gắn cờ.

## 28. Phân biệt thay đổi hiệu suất với thay đổi đo lường

Một biến động trong dashboard có thể do tracking hoặc pipeline thay đổi thay vì hành vi tìm kiếm.

### Các dấu hiệu

- GSC ổn định nhưng GA4 organic sessions giảm đột ngột.
- Mọi channel trong GA4 cùng giảm sau deploy.
- Một market biến mất khỏi report do property/filter thay đổi.
- Số URL unknown tăng sau cập nhật mapping.
- Metrics bị nhân đôi sau thay đổi join.
- Một ngày thiếu dữ liệu rồi được backfill.
- Consent banner hoặc analytics tag thay đổi.

### Cách xử lý

- Kiểm tra raw source trước khi mart được tổng hợp.
- Kiểm tra event/tag QA.
- So với server logs và GSC.
- Kiểm tra pipeline run và schema version.
- Kiểm tra filter, property và timezone.
- Ghi measurement incident riêng nếu cần.

Không quy mọi chênh lệch giữa GSC clicks và GA4 sessions thành lỗi tracking; hai hệ thống đo khác nhau.

## 29. Những sai lầm thường gặp khi monitoring theo segment

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ theo dõi total organic traffic | Bỏ sót vấn đề cục bộ | Phân theo template, directory và market |
| Coi market là search country | Phân nhóm sai | Giữ market, locale và search_country riêng |
| Suy template từ slug | Mapping thiếu chính xác | Dùng CMS/route ID khi có |
| Không version taxonomy | Lịch sử biến động giả | Lưu effective date và mapping version |
| Cộng các dashboard chồng lặp | Double count | Chỉ cộng segment rời nhau |
| Chỉ xem phần trăm | Nhóm nhỏ tạo alert nhiễu | Hiển thị volume và mẫu số |
| Dùng một threshold cho mọi nhóm | False alerts hoặc bỏ sót | Hiệu chỉnh theo segment |
| So sánh kỳ không cùng mùa | Kết luận sai | Dùng baseline phù hợp |
| Không xét mix shift | Hiểu nhầm CTR hoặc conversion rate | Phân tích từng nhóm và tỷ trọng |
| Không theo dõi unknown | Bỏ sót route mới | Đặt coverage alert |
| Gộp GSC và GA4 metrics | Nhầm clicks với sessions | Giữ định nghĩa nguồn |
| Dùng mapping hiện tại cho toàn lịch sử | Gán sai market/template quá khứ | Dùng history hoặc restatement rõ ràng |
| Không drilldown tới URL | Khó tìm root cause | Có diagnostic layer |
| Coi anomaly là incident | Alert fatigue | Xác minh trước khi escalation |
| Không có owner | Cảnh báo không được xử lý | Gán owner và runbook |

## 30. Checklist nghiệm thu hệ thống giám sát segment

### Taxonomy và mapping

- [ ] Đã định nghĩa template, directory, market, locale và search country riêng.
- [ ] Có nguồn mapping và owner.
- [ ] Có URL normalization rules.
- [ ] Có effective dates và version.
- [ ] Có nhóm unknown/unmapped.
- [ ] Không có mapping chồng lấn ngoài dự kiến.

### Dữ liệu và metric

- [ ] Grain của từng bảng được ghi rõ.
- [ ] Property và search type nhất quán.
- [ ] GSC clicks, GA4 sessions và CRM outcomes được tách.
- [ ] CTR tính từ tổng clicks/impressions.
- [ ] URL count có định nghĩa.
- [ ] Data freshness và trạng thái provisional được hiển thị.
- [ ] Segment totals được đối chiếu với nguồn.

### Baseline và alert

- [ ] Baseline phù hợp mùa vụ và chu kỳ.
- [ ] Có cả absolute và relative change.
- [ ] Có volume threshold và sample minimum.
- [ ] Alert được hiệu chỉnh theo segment.
- [ ] Có lịch deploy/campaign/seasonality.
- [ ] Có owner và runbook.
- [ ] Có điều kiện đóng alert.

### Chẩn đoán và quản trị

- [ ] Có drilldown template × directory × market.
- [ ] Có URL-level evidence.
- [ ] Có technical signals và search metrics.
- [ ] Có quy trình kiểm tra tracking/pipeline.
- [ ] Có versioning taxonomy.
- [ ] Có phân biệt alert, incident, finding và root cause.
- [ ] Có lịch rà soát coverage và chất lượng dữ liệu.

## Kết luận

Theo dõi SEO theo template, thư mục và nhóm thị trường giúp phát hiện biến động mà chỉ số toàn website có thể che khuất. Hãy xây taxonomy rõ ràng, ánh xạ URL từ nguồn đáng tin cậy, lưu lịch sử mapping và xác định grain trước khi tổng hợp. Giữ market/locale tách khỏi search country, template tách khỏi directory, và các metric GSC, GA4, CRM theo đúng định nghĩa.

Khi phân tích, xem cả volume, tỷ trọng và mức thay đổi; phân rã tổng bằng các segment rời nhau; kiểm soát mix shift, mùa vụ và baseline; đặt alert theo cả ngưỡng tuyệt đối lẫn tương đối. Dùng clicks, impressions, CTR, position cùng indexability, crawl, logs và dữ liệu kinh doanh để drill down từ bất thường tới URL và nguyên nhân. Mọi alert cần có runbook, owner, điều kiện xác minh và cách đóng. Một hệ thống monitoring hữu ích phải giúp nhóm biết nhóm trang nào thay đổi, vì sao cần quan tâm và bước điều tra nào nên thực hiện tiếp theo.
