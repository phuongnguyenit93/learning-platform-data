# Lập cây giả thuyết, thu thập bằng chứng và ưu tiên nguyên nhân

Khi traffic tìm kiếm giảm, câu hỏi đầu tiên thường là “Google vừa cập nhật thuật toán hay website có lỗi?”. Cả hai đều có thể xảy ra, nhưng kết luận quá sớm dễ dẫn đội ngũ tới hành động sai: sửa nội dung khi tracking bị hỏng, thay canonical khi nhu cầu tìm kiếm đang giảm theo mùa, hoặc viết lại hàng loạt trang khi một lần deploy đã chặn crawler. Một đợt sụt giảm có thể có nhiều nguyên nhân cùng lúc và mỗi nguyên nhân cần một loại bằng chứng khác nhau.

Chẩn đoán tốt bắt đầu bằng việc xác nhận biến động có thật, xác định chính xác metric và phạm vi bị ảnh hưởng, sau đó chia nhỏ dữ liệu để tìm nơi biến động tập trung. Từ đó, nhóm dựng cây giả thuyết theo các cơ chế có thể tạo ra hiện tượng, ghi rõ bằng chứng ủng hộ và phản bác, chọn kiểm tra có khả năng phân biệt các giả thuyết, rồi ưu tiên nguyên nhân theo tác động, độ tin cậy, phạm vi và công sức xác minh hoặc khắc phục.

Bài học này trình bày một quy trình có thể lặp lại để chẩn đoán sụt giảm traffic SEO: xác nhận dữ liệu, phân rã biến động, lập hypothesis tree, thu thập bằng chứng từ Search Console, analytics, logs, crawl và hệ thống kinh doanh, đánh giá nguyên nhân, ưu tiên kiểm tra và theo dõi sau khắc phục. Các số liệu trong ví dụ là giả định để minh họa phương pháp, không phải dữ liệu của một website thực tế.

## 1. Phân biệt triệu chứng với nguyên nhân

Traffic giảm là một triệu chứng. Nó mô tả điều đang xảy ra trong chỉ số, chưa giải thích vì sao xảy ra.

### Các lớp cần tách

- **Symptom:** điều quan sát được, ví dụ organic clicks giảm 18%.
- **Impact:** hậu quả đối với website hoặc kinh doanh, ví dụ giảm qualified leads.
- **Hypothesis:** lời giải thích có thể đúng, ví dụ một nhóm URL bị canonical sang trang khác.
- **Evidence:** dữ liệu ủng hộ hoặc phản bác giả thuyết.
- **Root cause:** nguyên nhân đã được xác minh đủ để giải thích sự cố trong phạm vi xác định.
- **Action:** thay đổi nhằm xử lý nguyên nhân.
- **Validation:** kiểm tra xem action đã khắc phục vấn đề và kết quả có phục hồi hay không.

Không ghi một giả thuyết thành root cause chỉ vì nó nghe hợp lý hoặc trùng thời điểm với biến động. “Google update” là bối cảnh cần kiểm tra, không phải lời giải thích đầy đủ cho mọi website cùng giảm.

### Ví dụ

Quan sát: clicks từ Google Search giảm 25% trên các trang danh mục.

Các giả thuyết có thể gồm:
- Trang bị mất indexability.
- Canonical trỏ sai.
- Nhu cầu tìm kiếm của nhóm danh mục giảm.
- Thứ hạng giảm do nội dung hoặc cạnh tranh.
- SERP thay đổi làm CTR giảm.
- GSC data hoặc pipeline chưa hoàn tất.

Mỗi giả thuyết dẫn tới một phép kiểm tra khác nhau. Trước khi kiểm tra, chưa giả thuyết nào được gọi là nguyên nhân đã xác nhận.

## 2. Xác định chính xác điều gì đang giảm

Từ “traffic” thường được dùng cho nhiều metric khác nhau. Chẩn đoán cần nêu rõ nguồn, định nghĩa, phạm vi và đơn vị đo.

### Các metric thường gặp

| Metric | Nguồn | Điều phản ánh |
|---|---|---|
| Clicks | Google Search Console | Lượt nhấp từ kết quả tìm kiếm Google |
| Impressions | Google Search Console | Lượt hiển thị theo định nghĩa báo cáo |
| CTR | Google Search Console | Clicks chia impressions |
| Average position | Google Search Console | Vị trí trung bình theo cách GSC tổng hợp |
| Organic sessions | Analytics | Phiên được phân loại là organic theo cấu hình |
| Organic users | Analytics | Người dùng được nhận diện trong phạm vi báo cáo |
| Key events/conversions | Analytics | Hành động được đánh dấu quan trọng |
| Qualified leads | CRM | Lead đạt tiêu chí kinh doanh |
| Revenue/contribution | CRM hoặc hệ thống tài chính | Giá trị kinh doanh đã ghi nhận |

Clicks và sessions không phải cùng một metric. Một click không nhất thiết tạo một session được analytics ghi nhận; consent, redirect, tốc độ tải, ad blocker và timezone có thể tạo chênh lệch.

### Câu mô tả sự cố nên đầy đủ

Ví dụ: “GSC Web clicks của URL thuộc market vi-vn giảm 21% trong 14 ngày gần nhất so với cùng thứ trong 4 tuần trước; impressions giảm 15%, trong khi nhóm en-sg ổn định. Dữ liệu đã hoàn tất tới ngày ...”

Mô tả này hữu ích hơn câu “SEO traffic đang giảm” vì đã xác định nguồn, loại tìm kiếm, phạm vi, thời gian và baseline.

## 3. Xác nhận biến động là thật trước khi điều tra SEO

Một số đợt giảm chỉ là vấn đề đo lường, trễ dữ liệu hoặc thay đổi cấu hình báo cáo.

### Kiểm tra dữ liệu đầu tiên

- GSC property có đúng không?
- Search type có bị đổi từ Web sang Image hoặc ngược lại không?
- Date range và timezone có nhất quán không?
- Filter, country, device hoặc page filter có thay đổi không?
- Dữ liệu gần đây đã hoàn tất chưa?
- API export có chạm row limit hoặc quota không?
- BigQuery partition có được nạp đầy đủ không?
- GA4 tracking, consent mode hoặc channel grouping có thay đổi không?
- CRM có thay đổi định nghĩa lead hoặc cách deduplicate không?

### Đối chiếu nhiều nguồn

Nếu GSC clicks giảm nhưng server sessions hoặc landing page requests ổn định, hãy kiểm tra định nghĩa và pipeline trước khi kết luận người dùng thực sự ít truy cập hơn. Nếu GSC và analytics cùng giảm, đó là tín hiệu đáng điều tra thêm, nhưng vẫn cần xác minh tracking và phạm vi.

### Không dùng một nguồn duy nhất để xác nhận

- GSC cho biết hiệu suất tìm kiếm.
- Analytics cho biết phiên và hành vi được đo trên website.
- Server logs cho biết request tới máy chủ.
- CRM cho biết trạng thái lead và khách hàng.
- Rank tracking cho biết vị trí của tập từ khóa được theo dõi, không đại diện toàn bộ nhu cầu.

Các nguồn đo những phần khác nhau của hành trình. Sự nhất quán giữa chúng làm tăng độ tin cậy; sự khác biệt có thể chỉ ra nơi cần kiểm tra.

## 4. Định lượng mức giảm và chọn baseline phù hợp

Một phần trăm giảm không đủ để mô tả mức độ nghiêm trọng. Cần biết baseline, thay đổi tuyệt đối, thay đổi tương đối và độ dài cửa sổ.

### Công thức cơ bản

\[
Absolute\ Change = Current - Baseline
\]

\[
Relative\ Change =
\frac{Current-Baseline}{Baseline}\times100\%
\]

Ví dụ clicks giảm từ 50.000 xuống 40.000:
- Thay đổi tuyệt đối: -10.000 clicks.
- Thay đổi tương đối: -20%.

### Chọn baseline

Có thể dùng:
- Cùng số ngày liền trước.
- Cùng ngày trong tuần của các tuần trước.
- Cùng kỳ năm trước.
- Rolling 7/28/56 days.
- Baseline đã điều chỉnh mùa vụ.
- Nhóm đối chứng tương đồng.
- Forecast được xây từ lịch sử.

Không có baseline phù hợp cho mọi website. Trang bán quà tặng, trang du lịch và nội dung giáo dục có mùa vụ khác nhau. Một kỳ so sánh ngắn có thể nhầm biến động thứ trong tuần thành sự cố.

### Tránh baseline bất thường

Nếu baseline chứa một đợt campaign lớn, outage hoặc ngày lễ đặc biệt, phần trăm thay đổi có thể bị phóng đại. Ghi ngày bị loại và lý do; không loại dữ liệu chỉ vì nó làm kết quả kém thuận lợi.

## 5. Phân rã sụt giảm theo thời gian

Xác định ngày bắt đầu và hình dạng của biến động giúp thu hẹp nguyên nhân.

### Các dạng thường gặp

- **Sudden drop:** giảm mạnh trong một hoặc vài ngày.
- **Gradual decline:** giảm từ từ qua nhiều tuần.
- **Step change:** chuyển sang một mức thấp mới sau một thời điểm.
- **Volatile decline:** giảm xen kẽ các đợt phục hồi.
- **Seasonal pattern:** biến động lặp lại theo mùa hoặc lịch.
- **Partial recovery:** phục hồi một phần sau sự cố hoặc cập nhật.

### Câu hỏi theo timeline

- Biến động bắt đầu ngày nào?
- Có trùng ngày deploy, migration, đổi robots, canonical hoặc template không?
- Có trùng thời điểm Google công bố hoặc triển khai thay đổi hệ thống không?
- Có ngày dữ liệu GSC chưa hoàn tất không?
- Một segment giảm trước hay toàn site giảm cùng lúc?
- Impressions, clicks, CTR và position bắt đầu đổi cùng lúc hay theo thứ tự?

### Dùng mốc sự kiện

Tạo timeline chung cho:
- Code deploy.
- CMS publishing.
- URL migration.
- Robots/sitemap/canonical changes.
- Thay đổi nội dung lớn.
- Chiến dịch thương hiệu.
- Thay đổi giá, tồn kho hoặc availability.
- Google Search status/ranking updates được xác nhận.
- Sự cố CDN, hosting và analytics.

Tương quan thời gian giúp hình thành giả thuyết, nhưng không tự chứng minh nguyên nhân.

## 6. Phân rã theo phạm vi website

Một đợt giảm toàn site và một đợt giảm cục bộ thường có cây nguyên nhân khác nhau.

### Các chiều nên kiểm tra

- Property hoặc domain.
- Hostname/subdomain.
- Directory.
- Template.
- Market/locale/language.
- Page group hoặc business line.
- Device.
- Search country.
- Search type.
- Branded và non-branded.
- Query cluster.
- Landing page.

### Drilldown theo thứ tự

1. Toàn property.
2. Hostname hoặc market.
3. Directory và template.
4. Device và search type.
5. Page group.
6. URL và query cụ thể.

Bắt đầu bằng các chiều có khả năng chia tách phạm vi lớn. Chỉ thêm nhiều dimensions khi chúng giúp phân biệt các giả thuyết.

### Kiểm tra tỷ trọng

Một segment có thể giảm traffic tuyệt đối nhưng không phải nguồn giảm lớn nhất. Ưu tiên xem:
- Mức giảm tuyệt đối.
- Mức giảm tương đối.
- Tỷ trọng traffic nền.
- Số URL bị ảnh hưởng.
- Giá trị kinh doanh của nhóm.

Nhóm nhỏ giảm 70% có thể ít ảnh hưởng hơn nhóm lớn giảm 10%.

## 7. Xây dựng cây giả thuyết từ cơ chế gây giảm

Hypothesis tree là cấu trúc phân nhóm các nguyên nhân có thể tạo ra triệu chứng. Nó giúp đội ngũ không bỏ sót nhóm nguyên nhân và không nhảy ngay tới một lời giải thích ưa thích.

### Các nhánh cấp cao

1. **Measurement/data:** dữ liệu hoặc tracking thay đổi.
2. **Search demand:** nhu cầu tìm kiếm thay đổi.
3. **Visibility/ranking:** website mất khả năng hiển thị hoặc vị trí.
4. **SERP/CTR:** kết quả vẫn hiển thị nhưng ít click hơn.
5. **Crawl/index/technical:** Google khó truy cập, xử lý hoặc chọn URL.
6. **Content/intent:** nội dung không còn phù hợp hoặc đủ hữu ích.
7. **Authority/competition:** đối thủ hoặc tín hiệu cạnh tranh thay đổi.
8. **Business/availability:** giá, tồn kho, dịch vụ hoặc thị trường thay đổi.

Các nhánh có thể đồng thời đúng. Ví dụ một deploy làm canonical sai, trong khi nhu cầu tìm kiếm cũng đang giảm theo mùa.

### Cây phải gắn với metric

- Clicks giảm vì impressions giảm, CTR giảm, hoặc cả hai.
- Impressions giảm vì demand, visibility, eligibility hoặc phạm vi dữ liệu.
- Position xấu đi có thể liên quan cạnh tranh, nội dung, technical hoặc thay đổi query mix.
- Analytics sessions giảm có thể do clicks giảm hoặc tracking/landing page issue.
- Conversions giảm có thể do traffic, intent, UX, offer hoặc đo lường.

Đừng dùng một cây chung mà không nối mỗi nhánh với hiện tượng cụ thể.

## 8. Nhánh 1: Measurement và data pipeline

Trước khi quy kết SEO, kiểm tra xem dữ liệu có bị mất hoặc thay đổi cách ghi nhận.

### Các giả thuyết

- GSC property hoặc filter sai.
- Search type thay đổi.
- API request bị giới hạn hoặc lỗi phân trang.
- BigQuery export thiếu partition.
- Analytics tag bị xóa hoặc lỗi.
- Consent banner làm giảm khả năng ghi nhận.
- Cross-domain hoặc redirect làm mất source.
- Channel grouping thay đổi.
- CRM deduplication hoặc trạng thái lead thay đổi.

### Bằng chứng cần thu thập

- Raw export và metadata query.
- Pipeline run logs.
- Số dòng và partition theo ngày.
- Tag manager/deployment history.
- Analytics DebugView hoặc event QA.
- Server logs.
- Thử nghiệm form hoặc transaction end-to-end.
- So sánh GSC clicks với landing requests và analytics sessions.

### Dấu hiệu gợi ý

Nếu mọi channel trong GA4 cùng giảm đúng ngày analytics deploy, trong khi GSC clicks và server requests ổn định, giả thuyết tracking có sức nặng hơn giả thuyết SEO ranking.

## 9. Nhánh 2: Search demand và mùa vụ

Nhu cầu tìm kiếm có thể giảm dù website không mất thứ hạng.

### Các giả thuyết

- Sản phẩm hoặc chủ đề hết mùa.
- Nhu cầu thị trường suy giảm.
- Một sự kiện hoặc tin tức thúc đẩy đợt tăng trước đó đã kết thúc.
- Hành vi tìm kiếm chuyển sang từ khóa hoặc nền tảng khác.
- Thị trường hoặc ngôn ngữ mục tiêu thay đổi.

### Bằng chứng

- Impressions và clicks theo query cluster.
- Dữ liệu cùng kỳ năm trước.
- Trends hoặc nguồn nghiên cứu nhu cầu phù hợp.
- Biến động trên các nhóm trang và thị trường khác.
- Dữ liệu tìm kiếm của đối thủ nếu có nguồn đáng tin.
- Sales, inventory hoặc demand forecast.

### Dấu hiệu gợi ý

Nếu impressions giảm trên nhiều website hoặc nhiều nguồn độc lập trong cùng chủ đề, position của website tương đối ổn định và biến động có tính mùa vụ, demand decline có thể là lời giải thích hợp lý.

Không dùng một chỉ số xu hướng bên ngoài như phép đo chính xác tổng volume. Hãy coi nó là một nguồn bằng chứng bổ sung.

## 10. Nhánh 3: Visibility và ranking

Website có thể xuất hiện ít hơn vì mất vị trí, mất query coverage hoặc thay đổi tập trang đủ điều kiện.

### Các giả thuyết

- Trang tụt vị trí trên query quan trọng.
- Đối thủ xuất bản hoặc cải thiện nội dung.
- Google chọn URL khác trong cùng website.
- Query intent thay đổi.
- Trang không còn đủ phù hợp với kết quả.
- Search feature mới chiếm nhiều không gian hiển thị.
- Một nhóm URL mất khả năng đủ điều kiện xuất hiện.

### Bằng chứng

- GSC impressions, clicks và average position theo query/page.
- Query cluster trước và sau.
- Landing page mapping.
- Rank tracking cho tập từ khóa đã định nghĩa.
- SERP snapshots theo thiết bị và thị trường.
- Đối thủ mới xuất hiện.
- Internal cannibalization giữa các URL.

### Cảnh báo về average position

Average position là số tổng hợp. Nó có thể thay đổi vì query mix hoặc URL mix thay đổi, ngay cả khi vị trí của từng query không thay đổi nhiều. Phân tích theo query cluster và page trước khi kết luận ranking giảm.

## 11. Nhánh 4: SERP và CTR

Clicks có thể giảm trong khi impressions và visibility tương đối ổn định, nếu tỷ lệ nhấp giảm.

### Các giả thuyết

- SERP có thêm quảng cáo hoặc tính năng mới.
- Snippet, title hoặc description kém hấp dẫn.
- Search intent thay đổi.
- Thiết bị hoặc quốc gia có tỷ lệ CTR khác nhau chiếm tỷ trọng lớn hơn.
- Brand result hoặc đối thủ nổi bật hơn.
- Search appearance thay đổi.

### Bằng chứng

- CTR theo query, page, device và country.
- SERP screenshots hoặc quan sát thủ công có ghi ngày.
- Search appearance reports.
- Title/snippet deployment history.
- Query mix và vị trí theo segment.
- So sánh CTR của nhóm trang không thay đổi.

### Không kết luận chỉ từ CTR tổng

CTR tổng có thể giảm do tỷ trọng impressions chuyển sang query có CTR vốn thấp. Cần phân tích trong cùng query/device/market hoặc chuẩn hóa mix khi phù hợp.

## 12. Nhánh 5: Crawl, indexing và technical SEO

Các thay đổi kỹ thuật có thể khiến Google không truy cập hoặc không chọn đúng URL.

### Các giả thuyết

- Robots.txt chặn nhầm.
- Meta robots hoặc X-Robots-Tag đặt noindex.
- Canonical trỏ sai hoặc không nhất quán.
- Redirect chain hoặc redirect loop.
- 404/410/5xx tăng.
- Rendering làm mất nội dung hoặc liên kết quan trọng.
- Sitemap thiếu URL chuẩn hoặc chứa URL lỗi.
- Internal links bị gỡ.
- Hreflang hoặc locale routing sai.
- Duplicate/faceted URLs làm phân tán tín hiệu.

### Bằng chứng

- Crawl snapshot trước/sau.
- HTTP status và response headers.
- Robots.txt và meta robots.
- Canonical declared và canonical selected khi có thể kiểm tra.
- Sitemap entries.
- URL Inspection mẫu.
- Server logs và crawl requests.
- Rendered HTML và internal links.
- Deployment diff.

### Phạm vi kỹ thuật

Một lỗi chỉ ảnh hưởng template hoặc locale cụ thể thường tạo mẫu suy giảm tương ứng. Nếu mọi template và market đều giảm cùng thời điểm, vẫn kiểm tra technical, nhưng cần xem các nguyên nhân toàn site như server, robots hoặc analytics.

## 13. Nhánh 6: Content quality và search intent

Trang có thể vẫn crawl và index nhưng mất hiệu quả vì nội dung không còn đáp ứng nhu cầu.

### Các giả thuyết

- Nội dung lỗi thời.
- Thiếu thông tin quan trọng hoặc chiều sâu.
- Không trả lời intent chính.
- Nội dung chung chung hoặc trùng lặp.
- Giá, thông số, availability hoặc chính sách sai.
- Trang bị cannibalize với URL khác.
- Đối thủ cung cấp nội dung hữu ích hơn.
- Nội dung do người dùng tạo bị spam hoặc suy giảm chất lượng.

### Bằng chứng

- Query/page performance trước và sau.
- Content diff và ngày cập nhật.
- Kiểm tra thủ công SERP và intent.
- So sánh nội dung cạnh tranh.
- Internal linking và content cluster.
- Feedback người dùng, conversion và engagement.
- Indexing/canonical status để loại trừ vấn đề kỹ thuật.

Không kết luận nội dung kém chỉ vì traffic giảm. Cần chỉ ra điểm không đáp ứng intent hoặc bằng chứng về sự thay đổi cạnh tranh.

## 14. Nhánh 7: Authority, liên kết và cạnh tranh

Sự thay đổi trong môi trường cạnh tranh có thể ảnh hưởng visibility của website.

### Các giả thuyết

- Đối thủ có nội dung mới hoặc tốt hơn.
- Đối thủ nhận liên kết hoặc được nhắc tới nhiều hơn.
- Website mất các backlink quan trọng.
- Một số liên kết nội bộ hoặc external links bị gỡ.
- Thương hiệu mất độ hiện diện trong thị trường.
- SERP chuyển sang ưu tiên loại nguồn khác.

### Bằng chứng

- Backlink history từ công cụ phù hợp.
- Referring domains và trang liên kết bị mất.
- SERP competitor changes.
- Brand search trends.
- Nội dung mới của đối thủ.
- Mentions và PR activity.
- Internal link changes.

Không đồng nhất một chỉ số authority của công cụ bên thứ ba với cách Google đánh giá website. Dùng chúng như tín hiệu để điều tra, không phải bằng chứng trực tiếp về thuật toán.

## 15. Nhánh 8: Business, product và market changes

SEO phụ thuộc vào khả năng phục vụ nhu cầu thực tế. Một trang có thể giảm hiển thị hoặc chuyển đổi vì sản phẩm không còn phù hợp.

### Các giả thuyết

- Sản phẩm hết hàng hoặc ngừng kinh doanh.
- Giá hoặc ưu đãi thay đổi.
- Dịch vụ không còn được cung cấp ở một khu vực.
- Catalog hoặc availability bị thu hẹp.
- Thị trường thay đổi chính sách hoặc nhu cầu.
- Nội dung không phản ánh điều kiện giao hàng, bảo hành hoặc pháp lý hiện tại.

### Bằng chứng

- Inventory và product feed.
- Price history.
- Catalog change logs.
- CRM và sales data.
- Market calendar.
- Business owner confirmation.
- URL status và nội dung trang.

Một đợt giảm ở trang sản phẩm có thể phản ánh thay đổi cung ứng hợp lý. Không phải mọi suy giảm đều cần “SEO fix”.

## 16. Biến cây giả thuyết thành phép kiểm tra có thể bác bỏ

Một giả thuyết tốt phải tạo ra dự đoán quan sát được. Nếu mọi kết quả đều có thể được giải thích là “thuật toán”, giả thuyết đó không hữu ích cho điều tra.

### Mẫu hypothesis card

- ID.
- Phát biểu giả thuyết.
- Cơ chế gây ra triệu chứng.
- Segment dự kiến bị ảnh hưởng.
- Metric sẽ thay đổi.
- Bằng chứng ủng hộ hiện có.
- Bằng chứng phản bác hiện có.
- Phép kiểm tra phân biệt.
- Kết quả nào sẽ làm giảm niềm tin.
- Owner.
- Trạng thái.

### Ví dụ

**H-01: canonical sai sau deploy**

- Cơ chế: trang danh mục trỏ canonical tới URL locale khác.
- Phạm vi dự kiến: category template tại vi-vn.
- Dự đoán: canonical declared thay đổi sau deploy; Google chọn URL khác hoặc impressions của nhóm giảm.
- Bằng chứng cần: HTML/crawl snapshot, deploy diff, URL Inspection mẫu.
- Bằng chứng phản bác: canonical nhất quán và URL Inspection cho thấy Google chọn đúng URL trên mẫu đủ đại diện.
- Kiểm tra tiếp: crawl toàn bộ URL thuộc template và so sánh với release trước.

Giả thuyết có thể được củng cố, suy yếu hoặc tạm thời chưa xác định sau kiểm tra.

## 17. Thiết kế ma trận bằng chứng

Evidence matrix giúp ghi nhận điều đã biết thay vì để giả thuyết thay đổi theo trí nhớ hoặc quan điểm của người điều tra.

### Cấu trúc gợi ý

| Hypothesis | Evidence supporting | Evidence against | Missing evidence | Confidence |
|---|---|---|---|---|
| Canonical sai | Deploy trùng ngày, canonical khác trên mẫu | Chưa có URL Inspection | Cần crawl toàn segment | Medium |
| Demand giảm | Impressions giảm ở nhiều nhóm | Query chính vẫn giữ position | Cần kiểm tra mùa vụ | Low/Medium |
| Tracking lỗi | GA4 giảm mạnh sau tag release | GSC clicks cũng giảm | Cần server logs và QA | Low |
| CTR giảm do SERP | Impressions ổn, CTR giảm | Chưa quan sát SERP | Cần snapshot theo device | Medium |

### Quy tắc cập nhật

- Ghi ngày và nguồn của mỗi bằng chứng.
- Phân biệt bằng chứng trực tiếp với suy luận.
- Không xóa bằng chứng phản bác.
- Ghi phạm vi mẫu và giới hạn coverage.
- Cập nhật confidence khi có dữ liệu mới.
- Giữ lịch sử thay đổi giả thuyết.

Confidence là mức tin cậy của nhóm dựa trên bằng chứng hiện có, không phải xác suất khách quan nếu chưa có mô hình định lượng.

## 18. Đánh giá chất lượng bằng chứng

Không phải mọi nguồn đều có cùng độ tin cậy hoặc cùng phạm vi.

### Các chiều đánh giá

**Relevance:** bằng chứng có trực tiếp liên quan tới giả thuyết không?

**Coverage:** bao phủ bao nhiêu URL, query, ngày hoặc thị trường?

**Freshness:** dữ liệu có đủ mới và hoàn tất không?

**Specificity:** bằng chứng có phân biệt giả thuyết này với các nguyên nhân khác không?

**Independence:** các nguồn có thực sự độc lập hay đều lấy từ cùng một pipeline?

**Reproducibility:** người khác có thể lặp lại phép kiểm tra không?

### Ví dụ

Một screenshot của một URL bị canonical sai là bằng chứng trực tiếp cho URL đó, nhưng chưa đủ để kết luận toàn bộ category template bị lỗi. Crawl hàng nghìn URL với cùng pattern, kết hợp deployment diff, sẽ nâng coverage và độ đặc hiệu.

### Tránh đếm trùng bằng chứng

GSC dashboard, Looker dashboard và file CSV có thể đều xuất phát từ cùng một nguồn GSC. Ba bản trình bày không phải ba nguồn độc lập.

## 19. Ưu tiên nguyên nhân theo tác động và khả năng xác minh

Khi có nhiều giả thuyết, nhóm cần chọn việc điều tra tiếp theo. Ưu tiên kiểm tra và ưu tiên khắc phục có thể khác nhau.

### Các yếu tố chính

- **Impact:** nếu đúng, nguyên nhân ảnh hưởng bao nhiêu clicks, leads hoặc giá trị kinh doanh?
- **Confidence:** bằng chứng hiện tại hỗ trợ giả thuyết tới đâu?
- **Scope:** bao nhiêu URL, template, market hoặc người dùng bị ảnh hưởng?
- **Urgency:** có đang tiếp tục gây thiệt hại hoặc tạo rủi ro lớn không?
- **Verification effort:** cần bao nhiêu công sức để xác minh?
- **Fix effort:** nếu đúng, cần bao nhiêu công sức để khắc phục?
- **Reversibility:** hành động có dễ rollback không?
- **Dependency:** có cần một nhóm khác hoặc dữ liệu khác trước khi hành động không?

### Tách hai quyết định

- **Investigation priority:** kiểm tra giả thuyết nào trước để nhanh chóng giảm bất định.
- **Fix priority:** khắc phục nguyên nhân nào trước khi đã đủ bằng chứng.

Một giả thuyết có impact rất lớn nhưng confidence thấp có thể được kiểm tra sớm vì phép kiểm tra rẻ. Điều đó không có nghĩa được triển khai fix rủi ro cao ngay lập tức.

## 20. Dùng ma trận Impact × Confidence

Một cách đơn giản là phân loại tác động và độ tin cậy theo ba mức.

| | Confidence thấp | Confidence trung bình | Confidence cao |
|---|---|---|---|
| Impact cao | Xác minh khẩn cấp | Ưu tiên điều tra/khắc phục có kiểm soát | Ưu tiên xử lý |
| Impact trung bình | Thu thập thêm dữ liệu | Xếp lịch điều tra | Xử lý theo nguồn lực |
| Impact thấp | Theo dõi | Backlog | Xử lý khi thuận tiện |

### Ý nghĩa vận hành

- High impact + high confidence: có cơ sở để ưu tiên fix.
- High impact + low confidence: ưu tiên phép kiểm tra phân biệt nhanh.
- Low impact + low confidence: thường theo dõi hoặc gom vào đợt phân tích.
- Medium impact + high confidence: lên lịch xử lý theo effort và dependency.

Không dùng ma trận này thay thế đánh giá rủi ro. Một lỗi robots có phạm vi nhỏ nhưng có thể chặn trang kinh doanh cốt lõi vẫn cần mức ưu tiên cao.

## 21. Ví dụ chấm điểm giả thuyết

Có thể dùng thang điểm nội bộ 1–5 để hỗ trợ thảo luận. Điểm không phải xác suất thống kê và không thay thế bằng chứng.

### Công thức minh họa

\[
Priority =
\frac{Impact \times Confidence \times Scope \times Urgency}
{Verification\ Effort}
\]

Trong đó các yếu tố được chấm 1–5; effort cao làm giảm mức ưu tiên điều tra nếu mọi yếu tố khác bằng nhau.

### Ví dụ giả định

| Hypothesis | Impact | Confidence | Scope | Urgency | Verification effort |
|---|---:|---:|---:|---:|---:|
| H1: canonical sai ở category | 5 | 4 | 4 | 5 | 2 |
| H2: nhu cầu tìm kiếm giảm | 3 | 2 | 3 | 2 | 2 |
| H3: tracking GA4 lỗi | 4 | 3 | 5 | 4 | 1 |

Tính điểm:
- H1: \(5\times4\times4\times5/2=200\).
- H2: \(3\times2\times3\times2/2=18\).
- H3: \(4\times3\times5\times4/1=240\).

H3 có điểm điều tra cao vì tác động và phạm vi lớn, đồng thời xác minh tương đối rẻ. H1 cũng cần kiểm tra sớm. H2 có thể được xem xét sau khi có tín hiệu về demand.

### Cảnh báo khi dùng điểm

- Thang điểm cần được định nghĩa trước.
- Không chấm confidence cao chỉ vì người đề xuất tin vào giả thuyết.
- Không so điểm giữa các đội nếu cách chấm khác nhau.
- Không để công thức che mất rủi ro nghiêm trọng.
- Giữ ghi chú giải thích cho từng điểm.
- Cập nhật điểm khi có bằng chứng mới.

## 22. Chọn phép kiểm tra có giá trị thông tin cao

Phép kiểm tra tốt giúp phân biệt nhiều giả thuyết với chi phí thấp và thời gian ngắn.

### Ví dụ các kiểm tra có khả năng phân biệt

| Phép kiểm tra | Giả thuyết được phân biệt |
|---|---|
| So GSC với GA4 và server logs | Tracking/pipeline hay giảm search clicks thật |
| Crawl URL theo template | Canonical, noindex, robots, status code |
| So impressions và CTR | Visibility/demand hay SERP/CTR |
| So query cluster và market | Demand/intent hay lỗi locale |
| Kiểm tra deploy diff | Technical/content change |
| Xem inventory và giá | Business availability |
| Kiểm tra URL Inspection mẫu | Google chọn canonical hoặc trạng thái URL |
| So nhóm đối chứng | Biến động chung hay tác động cục bộ |

### Ưu tiên theo giá trị thông tin

Một phép kiểm tra đáng làm sớm khi:
- Có thể loại trừ một nhánh lớn.
- Chi phí thấp.
- Kết quả nhanh.
- Phạm vi kiểm tra đủ rộng.
- Có khả năng thay đổi quyết định.

Không chạy một cuộc crawl lớn nếu một truy vấn metadata hoặc kiểm tra deploy có thể xác nhận ngay lỗi rõ ràng.

## 23. Dùng query/page decomposition để tìm nguồn giảm

GSC cho phép phân rã clicks và impressions theo page, query, country, device và các dimension được hỗ trợ. Cần giữ đúng grain và giới hạn dữ liệu.

### Phân tích page

Tìm:
- URL đóng góp mức giảm tuyệt đối lớn nhất.
- Template hoặc thư mục có nhiều URL cùng giảm.
- URL mới mất impressions.
- URL có canonical hoặc status thay đổi.
- Trang có impressions ổn nhưng clicks giảm.

### Phân tích query

Tìm:
- Query cluster mất impressions.
- Query giữ impressions nhưng CTR giảm.
- Query brand và non-brand biến động khác nhau.
- Query chuyển landing page.
- Query mới xuất hiện hoặc biến mất.

### Giới hạn dữ liệu

Query ẩn danh, row limits và khác biệt aggregation có thể khiến tổng query rows không bằng property totals. Không phân bổ phần chênh lệch cho một nhóm từ khóa giả định.

## 24. Ví dụ cây giả thuyết cho một đợt sụt giảm

Giả sử GSC Web clicks của website giảm 20% trong 14 ngày. Impressions giảm 14%, CTR giảm từ 3,0% xuống 2,8%. Mức giảm tập trung ở category pages của market vi-vn; product pages và market en-sg tương đối ổn định.

### Cây giả thuyết ban đầu

~~~text
Clicks giảm trên category / vi-vn
|
+-- A. Measurement/data
|   +-- A1. GSC filter/property thay đổi
|   +-- A2. Export thiếu ngày hoặc row cap
|   +-- A3. Analytics tracking thay đổi
|
+-- B. Demand
|   +-- B1. Nhu cầu category giảm theo mùa
|   +-- B2. Query mix thay đổi
|
+-- C. Visibility/ranking
|   +-- C1. Category URL tụt vị trí
|   +-- C2. Google chọn URL khác
|   +-- C3. Đối thủ tăng hiện diện
|
+-- D. SERP/CTR
|   +-- D1. SERP features thay đổi
|   +-- D2. Title/snippet kém cạnh tranh
|
+-- E. Technical
|   +-- E1. Canonical locale sai
|   +-- E2. Noindex/robots thay đổi
|   +-- E3. Internal links bị gỡ
|   +-- E4. Rendering hoặc 5xx
|
+-- F. Content/business
    +-- F1. Nội dung không còn phù hợp intent
    +-- F2. Giá, tồn kho hoặc catalog thay đổi
~~~

Cây này là danh sách giả thuyết ban đầu, không phải kết luận. Mỗi nhánh phải được kiểm tra bằng dữ liệu tương ứng.

### Kế hoạch thu thập bằng chứng

1. Kiểm tra GSC property, filters, date range và data freshness.
2. Đối chiếu clicks với server landing requests.
3. So impressions, CTR và position theo query/page.
4. Crawl category URL thuộc market vi-vn.
5. Kiểm tra canonical, robots, status code và internal links.
6. Đọc deployment history.
7. Kiểm tra demand trend và query mix.
8. Kiểm tra giá, inventory và nội dung trang.

## 25. Ví dụ cập nhật confidence sau khi có bằng chứng

Giả sử kết quả điều tra giả định:
- GSC property, filter và pipeline không đổi.
- Server logs cho thấy request organic landing tới category giảm tương ứng.
- Crawl snapshot cho thấy 68% URL category vi-vn có canonical trỏ sang locale en-sg sau một deploy.
- Nhóm category en-sg không có thay đổi tương tự.
- Impressions giảm mạnh nhất ở các URL có canonical sai.

### Diễn giải

Bằng chứng trực tiếp về canonical và sự tập trung theo locale hỗ trợ mạnh giả thuyết E1. Tuy nhiên, cần kiểm tra Google đã chọn canonical nào và xác nhận phạm vi URL. Chưa thể khẳng định toàn bộ mức giảm 20% chỉ do canonical nếu CTR cũng giảm và có thể còn nguyên nhân SERP hoặc demand.

### Cập nhật ma trận

| Hypothesis | Evidence after investigation | Confidence |
|---|---|---|
| Canonical locale sai | 68% URL mẫu có canonical sang locale khác sau deploy; segment bị ảnh hưởng khớp | High |
| Demand giảm | Chưa có bằng chứng đủ mạnh; cần so query demand | Low/Medium |
| Tracking lỗi | GSC và server logs cùng cho thấy giảm | Low |
| SERP/CTR thay đổi | CTR giảm nhưng chưa có SERP snapshot | Medium |
| Nội dung kém phù hợp | Chưa có content comparison | Low |

Confidence cao cho giả thuyết canonical không có nghĩa đã giải thích toàn bộ mức giảm. Cần tiếp tục lượng hóa số URL, clicks và impressions liên quan.

## 26. Đánh giá phạm vi ảnh hưởng và giá trị kinh doanh

Ưu tiên root cause cần tính tới mức thiệt hại, không chỉ tỷ lệ phần trăm.

### Các thành phần impact

- Clicks bị mất mỗi ngày/tuần.
- Organic sessions bị mất.
- Qualified leads hoặc transactions bị mất.
- Revenue hoặc contribution có nguy cơ.
- Số URL bị ảnh hưởng.
- Giá trị chiến lược của template/market.
- Rủi ro tiếp tục lan rộng.
- Khả năng phục hồi khi sửa.

### Ước tính có điều kiện

Có thể ước tính traffic gap so với baseline hoặc đối chứng, nhưng phải ghi rõ giả định. Không tự động nhân clicks mất với conversion rate toàn site nếu nhóm trang có intent và chất lượng traffic khác nhau.

Nếu dùng giá trị kinh doanh:
1. Chọn segment tương ứng.
2. Dùng conversion rate của segment hoặc cohort gần nhất.
3. Dùng qualified lead rate nếu có.
4. Dùng contribution thay vì revenue gộp khi phù hợp.
5. Ghi khoảng ước tính và giới hạn.

### Tách impact quan sát và impact tiềm năng

- **Observed impact:** mức giảm đã ghi nhận.
- **Estimated impact:** phần giảm được ước tính so với counterfactual.
- **Potential impact:** thiệt hại có thể xảy ra nếu lỗi tiếp tục.
- **Recovered impact:** phần đã phục hồi sau khắc phục.

Không cộng các đại lượng này nếu chúng mô tả cùng một tổn thất ở các góc nhìn khác nhau.

## 27. Phân biệt ưu tiên điều tra, ưu tiên khắc phục và mức độ nghiêm trọng

Ba khái niệm này liên quan nhưng không đồng nhất.

### Investigation priority

Chọn giả thuyết hoặc phép kiểm tra cần thực hiện trước để giảm bất định.

### Fix priority

Chọn lỗi đã đủ bằng chứng cần sửa trước theo impact, urgency, effort và dependency.

### Severity

Mức nghiêm trọng của sự cố dựa trên phạm vi, tác động, thời gian kéo dài và rủi ro. Severity thường gắn với incident management; priority còn xét thứ tự sử dụng nguồn lực.

### Ví dụ

- Canonical sai trên hàng nghìn trang cốt lõi: severity cao, fix priority cao.
- Một alert giảm clicks trên nhóm nhỏ nhưng dữ liệu chưa final: investigation priority thấp hoặc chờ dữ liệu.
- Tracking sai trên toàn site nhưng GSC ổn: impact báo cáo lớn, cần khắc phục measurement để khôi phục khả năng ra quyết định.
- Một query lớn giảm do mùa vụ: có thể impact cao nhưng không có technical fix cần triển khai.

## 28. Lập kế hoạch điều tra theo vòng lặp

Không cần kiểm tra tất cả giả thuyết cùng lúc. Dùng vòng lặp để mỗi lần thu thập dữ liệu làm cây giả thuyết nhỏ lại.

### Vòng lặp

1. Ghi triệu chứng và phạm vi.
2. Liệt kê các nhánh nguyên nhân.
3. Chọn giả thuyết có impact cao hoặc phép kiểm tra rẻ.
4. Xác định bằng chứng cần và owner.
5. Thu thập dữ liệu.
6. Cập nhật evidence matrix.
7. Giữ, hạ hoặc loại giả thuyết.
8. Chọn bước kiểm tra tiếp theo.
9. Khi đủ bằng chứng, xác nhận root cause và lập fix plan.
10. Đo lại sau khắc phục.

### Giữ giả thuyết mở khi cần

Một giả thuyết có thể ở trạng thái:
- New.
- Testing.
- Supported.
- Weakened.
- Rejected.
- Confirmed.
- Blocked by missing evidence.

Không buộc phải chọn một root cause duy nhất nếu sự cố có nhiều nguyên nhân.

## 29. Ví dụ SQL tìm segment đóng góp mức giảm

Ví dụ dưới đây giả định dữ liệu đã được chuẩn hóa theo ngày và segment, với một dòng cho mỗi date × template × directory × market × search type. Cần thay tên bảng và tham số theo warehouse thực tế.

~~~sql
-- BigQuery Standard SQL: compare equal-length windows by segment
WITH period_metrics AS (
  SELECT
    template,
    directory,
    market,
    SUM(IF(data_date BETWEEN @baseline_start AND @baseline_end,
           clicks, 0)) AS baseline_clicks,
    SUM(IF(data_date BETWEEN @current_start AND @current_end,
           clicks, 0)) AS current_clicks
  FROM project.dataset.daily_segment_metrics
  WHERE search_type = 'web'
    AND (
      data_date BETWEEN @baseline_start AND @baseline_end
      OR data_date BETWEEN @current_start AND @current_end
    )
  GROUP BY template, directory, market
)
SELECT
  template,
  directory,
  market,
  baseline_clicks,
  current_clicks,
  current_clicks - baseline_clicks AS delta_clicks,
  SAFE_DIVIDE(current_clicks - baseline_clicks,
              baseline_clicks) AS relative_change
FROM period_metrics
ORDER BY delta_clicks ASC;
~~~

### Kiểm tra trước khi dùng

- Hai cửa sổ có cùng số ngày và phù hợp weekday/seasonality.
- Segment definitions không thay đổi ngoài dự kiến.
- Không có duplicate rows.
- Dữ liệu ngày đã hoàn tất.
- Các segment dùng cùng property và search type.
- Bảng nguồn không trộn grain.
- Zero baseline được xử lý riêng khi tính relative change.

SQL giúp xếp nhóm theo mức giảm tuyệt đối. Nó không tự xác định nguyên nhân.

## 30. Viết incident brief có thể hành động

Khi sự cố đủ lớn, tạo một bản brief để các nhóm SEO, engineering, content, analytics và business cùng làm việc trên một bộ dữ kiện.

### Cấu trúc brief

**Summary:** metric, mức giảm, thời điểm và phạm vi.

**Impact:** clicks, sessions, leads hoặc contribution bị ảnh hưởng; ghi rõ phần quan sát và phần ước tính.

**Scope:** template, directory, market, URL và query cluster.

**Timeline:** deploy, content changes, Google events và các mốc dữ liệu.

**Hypothesis tree:** nhánh đã kiểm tra, đang kiểm tra và chưa kiểm tra.

**Evidence:** nguồn, ngày, coverage, supporting/contradicting evidence.

**Priority:** severity, investigation priority, fix priority.

**Actions:** bước tiếp theo, owner, deadline và expected evidence.

**Validation:** metric và điều kiện xác nhận phục hồi.

### Nguyên tắc

- Dùng một nơi lưu trữ làm nguồn sự thật.
- Ghi người cập nhật và thời gian.
- Đính kèm bằng chứng có thể tái lập.
- Tách fact khỏi interpretation.
- Cập nhật khi có bằng chứng phản bác.
- Không gửi một giả thuyết chưa kiểm chứng như thông báo root cause.

## 31. Những sai lầm thường gặp khi chẩn đoán sụt giảm

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Gọi mọi traffic giảm là Google update | Bỏ qua nguyên nhân nội bộ và demand | Dựng cây giả thuyết nhiều nhánh |
| Nhầm clicks với sessions | Chẩn đoán sai metric | Ghi rõ nguồn và định nghĩa |
| Kết luận từ một ngày | Bị nhiễu bởi data freshness hoặc weekday | Chọn baseline phù hợp |
| Chỉ xem tổng website | Bỏ lỡ segment suy giảm | Drilldown template/path/market |
| Chỉ xem phần trăm | Bỏ qua volume và impact | Ghi cả absolute và relative |
| Coi tương quan thời gian là nguyên nhân | Quy kết sai deploy hoặc update | Tìm cơ chế và bằng chứng trực tiếp |
| Chỉ tìm bằng chứng ủng hộ | Confirmation bias | Ghi evidence against |
| Chấm confidence theo cảm giác | Ưu tiên sai | Định nghĩa rubric và nguồn |
| Coi một URL mẫu đại diện toàn template | Khái quát quá rộng | Kiểm tra coverage và mẫu có hệ thống |
| Sửa trước khi xác minh | Làm phức tạp việc tìm root cause | Ghi snapshot và kiểm tra có thứ tự |
| Cộng query rows để khớp GSC total | Sai vì query privacy/row limits | Giữ grain và coverage caveat |
| Dùng average position tổng để kết luận ranking | Bị ảnh hưởng query mix | Phân tích query/page segments |
| Bỏ qua thay đổi business | Tối ưu trang không còn cung ứng | Kiểm tra catalog, price, stock |
| Gọi alert là incident | Tạo escalation không cần thiết | Xác minh theo runbook |
| Không đo sau fix | Không biết vấn đề đã được xử lý | Định nghĩa validation trước |

## 32. Checklist nghiệm thu chẩn đoán

### Xác nhận sự cố

- [ ] Metric, nguồn, search type và property được xác định.
- [ ] Date range và baseline phù hợp.
- [ ] Dữ liệu đã hoàn tất hoặc được gắn nhãn provisional.
- [ ] Tracking, filter và pipeline được kiểm tra.
- [ ] Mức giảm tuyệt đối và tương đối được tính.
- [ ] Ngày bắt đầu và timeline sự kiện được ghi.

### Phân rã và giả thuyết

- [ ] Biến động được phân đoạn theo template, directory, market và các chiều liên quan.
- [ ] Có phân tích clicks, impressions, CTR và position.
- [ ] Có phân biệt demand, visibility và SERP.
- [ ] Có cây giả thuyết với cơ chế rõ.
- [ ] Mỗi giả thuyết có phép kiểm tra có thể bác bỏ.
- [ ] Có evidence supporting và evidence against.
- [ ] Coverage và giới hạn dữ liệu được ghi.

### Ưu tiên và hành động

- [ ] Impact được định lượng theo volume và business value.
- [ ] Confidence có căn cứ.
- [ ] Investigation priority tách khỏi fix priority.
- [ ] Verification effort và dependency được xem xét.
- [ ] Có owner và bước tiếp theo.
- [ ] Không triển khai fix rủi ro cao chỉ dựa trên giả thuyết yếu.

### Xác nhận nguyên nhân và phục hồi

- [ ] Root cause có bằng chứng đủ cụ thể.
- [ ] Phạm vi ảnh hưởng được xác nhận.
- [ ] Fix có acceptance criteria.
- [ ] Có kế hoạch rollback nếu cần.
- [ ] Có validation sau sửa.
- [ ] Có ghi nhận phần phục hồi và phần chưa phục hồi.
- [ ] Bài học được đưa vào monitoring để phát hiện sớm lần sau.

## Kết luận

Chẩn đoán sụt giảm traffic SEO là quá trình giảm dần bất định, không phải cuộc thi đoán đúng nguyên nhân đầu tiên. Hãy xác nhận metric và dữ liệu trước, định lượng mức giảm, tìm thời điểm bắt đầu, rồi phân rã theo template, thư mục, thị trường, thiết bị, query và page. Dựng cây giả thuyết theo các cơ chế measurement, demand, visibility, SERP, technical, content, authority và business; mỗi nhánh cần dự đoán quan sát được cùng bằng chứng có thể ủng hộ hoặc bác bỏ.

Ưu tiên kiểm tra dựa trên impact, confidence, scope, urgency và effort xác minh; tách thứ tự điều tra khỏi quyết định khắc phục. Dùng GSC, analytics, server logs, crawl, deployment history, CMS và CRM theo đúng phạm vi đo; ghi cả bằng chứng phản bác và những giới hạn chưa giải quyết. Chỉ xác nhận root cause khi bằng chứng đủ cụ thể, sau đó sửa theo phạm vi có kiểm soát và đo lại bằng tiêu chí đã định trước. Một quy trình tốt giúp đội ngũ xử lý nguyên nhân có khả năng nhất, tránh thay đổi vội vàng và biến mỗi sự cố thành một cải tiến cho hệ thống giám sát.
