# Thiết kế thử nghiệm SEO và báo cáo kết quả với giới hạn suy luận

SEO thường thay đổi trong một môi trường mà nhóm triển khai không kiểm soát hoàn toàn: công cụ tìm kiếm quyết định thời điểm crawl và xử lý lại trang, đối thủ cũng thay đổi nội dung, nhu cầu tìm kiếm biến động theo mùa vụ, còn một lần deploy có thể tác động đồng thời đến nhiều URL. Vì vậy, thấy organic clicks tăng sau khi sửa website chưa đủ để kết luận thay đổi đó đã tạo ra mức tăng.

Thử nghiệm SEO là cách tổ chức một thay đổi có giả thuyết, có nhóm nhận thay đổi, nhóm so sánh và quy tắc đo lường được xác định trước. Thiết kế tốt giúp giảm các cách giải thích thay thế và ước lượng tác động hợp lý hơn. Tuy nhiên, ngay cả thử nghiệm có nhóm đối chứng cũng có thể chịu ảnh hưởng từ thuật toán tìm kiếm, tương tác giữa các trang, độ trễ crawl/index và sai số dữ liệu. Báo cáo cần nói rõ bằng chứng cho phép kết luận đến đâu.

Bài học này hướng dẫn thiết kế thử nghiệm SEO từ câu hỏi kinh doanh đến quyết định rollout: viết giả thuyết, chọn đơn vị thử nghiệm, xây nhóm treatment/control, thiết lập baseline, kiểm tra xu hướng trước thử nghiệm, chọn KPI và guardrails, phân tích Difference-in-Differences hoặc chuỗi thời gian, xử lý giới hạn Search Console, kiểm soát rủi ro A/B testing, đọc độ bất định và viết báo cáo minh bạch. Ví dụ và số liệu trong bài là dữ liệu giả định để thực hành, không phải benchmark.

## 1. Thử nghiệm SEO giải quyết câu hỏi gì?

Một thử nghiệm cần trả lời một câu hỏi cụ thể về thay đổi có thể triển khai. Ví dụ:

- Viết lại title của nhóm category có impressions cao nhưng CTR thấp có làm tăng clicks không?
- Bổ sung internal links đến trang dịch vụ có giúp tăng organic visibility của nhóm trang đó không?
- Cải thiện nội dung chuyên sâu có làm tăng qualified organic sessions không?
- Thay đổi cấu trúc pagination có giúp Googlebot khám phá sản phẩm ở các trang sâu tốt hơn không?
- Tối ưu ảnh và JavaScript của template có cải thiện Core Web Vitals mà không làm giảm conversion không?

Không phải mọi thay đổi SEO đều thích hợp để thử nghiệm. Một lỗi `noindex` diện rộng, redirect loop, trang trả 5xx hoặc nội dung bị ẩn cần được sửa theo quy trình xử lý sự cố; không nên cố tình giữ lại lỗi nghiêm trọng ở nhóm control chỉ để có thí nghiệm.

### 1.1. Phân biệt thử nghiệm SEO với kiểm thử UX

Hai loại thử nghiệm có thể dùng cùng công cụ A/B nhưng đo các kết quả khác nhau:

| Loại thử nghiệm | Đơn vị thường dùng | Kết quả chính |
|---|---|---|
| SEO page-group experiment | URL hoặc cụm trang | Impressions, clicks, CTR, indexability, crawl, organic sessions |
| UX/conversion A/B test | Người dùng hoặc phiên được phân nhóm | CTA clicks, form completion, checkout, conversion rate |
| Technical rollout test | Cohort URL, template hoặc thị trường | Lỗi HTTP, render, crawl, Core Web Vitals, conversion guardrails |

Một UX A/B test có thể cho biết nút CTA nào tạo nhiều form submit hơn nhưng không chứng minh biến thể đó cải thiện thứ hạng tìm kiếm. Một thử nghiệm SEO theo nhóm URL có thể ước lượng tác động đến search visibility nhưng không tự giải thích mọi hành vi người dùng.

### 1.2. Thử nghiệm không phải là chứng minh tuyệt đối

Google Search là hệ thống động. Vị trí không cố định; nhu cầu, đối thủ và hệ thống xếp hạng thay đổi. Thử nghiệm tốt làm cho kết luận đáng tin hơn so với so sánh trước/sau đơn giản, nhưng không loại bỏ mọi yếu tố gây nhiễu.

Hãy phân biệt ba mức phát biểu:

- **Quan sát:** metric thay đổi sau khi triển khai.
- **Ước lượng tác động:** treatment thay đổi nhiều hơn control theo thiết kế so sánh.
- **Bằng chứng nhân quả mạnh hơn:** thiết kế phân nhóm và giả định phân tích đủ tốt để loại trừ phần lớn cách giải thích thay thế.

Không dùng ngôn ngữ “đã chứng minh SEO tăng X%” nếu dữ liệu chỉ cho thấy tương quan trước/sau.

## 2. Xác định câu hỏi và giả thuyết có thể kiểm chứng

Giả thuyết cần nêu thay đổi, đối tượng, metric, hướng kỳ vọng và cơ chế dự kiến.

### 2.1. Mẫu giả thuyết

> Với nhóm trang **[đối tượng]**, nếu thay đổi **[yếu tố]**, thì **[metric chính]** sẽ thay đổi theo hướng **[hướng/mức có ý nghĩa]** trong **[cửa sổ quan sát]**, vì **[cơ chế hợp lý]**, trong khi các guardrails **[danh sách]** không xấu đi quá ngưỡng đã thống nhất.

Ví dụ:

> Với các trang danh mục có impressions cao và CTR thấp, nếu viết lại title để phản ánh rõ loại sản phẩm và lợi ích lựa chọn, clicks trung bình trên mỗi URL trong cửa sổ 28 ngày sẽ tăng so với nhóm danh mục tương đồng không thay đổi, vì snippet khớp intent rõ hơn. Impressions, indexability, conversion rate và lỗi kỹ thuật là các guardrails.

### 2.2. Viết cơ chế thay đổi

Một giả thuyết có cơ chế rõ giúp chọn metric phù hợp:

| Thay đổi | Cơ chế kỳ vọng | Metric có thể phù hợp |
|---|---|---|
| Title/snippet | Tăng mức phù hợp và khả năng thu hút click | CTR, clicks, impressions theo query/page |
| Nội dung category | Bao phủ intent và thông tin cần thiết tốt hơn | Impressions, clicks, organic sessions, conversions |
| Internal links | Tăng khả năng khám phá và phân phối liên kết nội bộ | Crawl, index coverage, clicks của trang đích |
| Pagination | Giúp crawler khám phá URL ở các trang sâu | Crawl coverage, product discovery, index status |
| Structured data | Giúp công cụ hiểu dữ liệu đủ điều kiện hiển thị kết quả nâng cao | Valid items, search appearance, CTR nếu có thay đổi hiển thị |
| Performance | Giảm độ trễ và cải thiện trải nghiệm | LCP/INP/CLS, conversion guardrails; search metrics theo dõi riêng |

Không chọn metric chỉ vì có sẵn trong dashboard. Metric phải phản ánh cơ chế mà giả thuyết dự đoán.

### 2.3. Chọn một primary metric

Chỉ định một metric chính trước khi chạy thử nghiệm. Có thể dùng secondary metrics để giải thích cơ chế, nhưng nếu sau khi xem kết quả mới chọn metric tăng đẹp nhất thì rủi ro false positive cao hơn.

Primary metric cần:

- Gắn trực tiếp với giả thuyết.
- Có định nghĩa và nguồn dữ liệu ổn định.
- Có thể tính cho cả treatment và control.
- Có đơn vị phân tích rõ, ví dụ clicks/URL/28 ngày.
- Có mức thay đổi tối thiểu đáng quan tâm về mặt kinh doanh.

### 2.4. Định nghĩa Minimum Detectable Effect

Minimum Detectable Effect (MDE) là mức thay đổi nhỏ nhất mà nhóm muốn có khả năng phát hiện bằng thiết kế đã chọn. MDE cần xuất phát từ giá trị kinh doanh và chi phí triển khai, không nên chọn sau khi nhìn thấy kết quả.

Ví dụ, tăng 0,1% CTR có thể không đủ bù chi phí cập nhật hàng nghìn trang; trong khi tăng 5% clicks ở một nhóm trang chiến lược có thể đáng thử. MDE không phải dự báo chắc chắn rằng thử nghiệm sẽ đạt được mức đó.

### 2.5. Phiếu thiết kế thử nghiệm

Trước khi triển khai, lưu một experiment brief có phiên bản để các nhóm SEO, engineering và analytics cùng dùng một định nghĩa:

```yaml
experiment_id: seo-category-title-01
question: Title mới có tăng clicks của category pages không?
hypothesis: Title mô tả đúng intent sẽ cải thiện CTR và clicks.
unit: canonical_url
treatment: Viết lại title theo quy tắc đã duyệt
control: Giữ nguyên title hiện tại
primary_metric: clicks_per_url_per_28_days
secondary_metrics:
  - impressions
  - ctr
  - average_position
guardrails:
  - indexability
  - canonical_correctness
  - conversion_rate
baseline_window: 28_days
post_window: 28_days
analysis: difference_in_differences
exclusion_rules: Chốt trước khi randomize
decision_owner: SEO lead
```

Đây là mẫu để ghi kế hoạch, không phải cấu hình chạy tự động. Thay tên metric, cửa sổ và điều kiện theo dữ liệu thực của website.

## 3. Chọn đơn vị thử nghiệm và phạm vi can thiệp

Đơn vị thử nghiệm là phần tử được phân vào treatment hoặc control. Trong SEO, lựa chọn thường là URL, cụm URL, category, template hoặc thị trường.

### 3.1. Chọn đơn vị phù hợp

| Đơn vị | Khi phù hợp | Rủi ro |
|---|---|---|
| URL đơn lẻ | Trang tương đối độc lập, thay đổi chỉ áp dụng trên URL đó | Ít trang, nhiễu theo từng URL |
| Cụm URL tương đồng | Nhiều trang cùng intent/template | Có thể bị ảnh hưởng qua internal links hoặc shared components |
| Category/section | Thay đổi áp dụng ở cấp nhóm danh mục | Các section có demand và seasonality khác nhau |
| Template | Thay đổi component dùng chung cho nhiều trang | Hiệu ứng lan sang nhiều nhóm và khó giữ control sạch |
| Market/locale | Thử nghiệm nội dung hoặc cấu trúc theo thị trường | Khác biệt về ngôn ngữ, demand, cạnh tranh và mùa vụ |

Không coi từng impression hoặc click là một đơn vị độc lập nếu thay đổi được áp dụng ở cấp URL. Hàng nghìn clicks trên một trang không tương đương hàng nghìn đơn vị thử nghiệm độc lập.

### 3.2. Xác định phạm vi treatment

Ghi rõ:

- URL nào nhận thay đổi.
- Template/component nào thay đổi.
- Phiên bản trước và sau.
- Thời điểm deploy của từng cohort.
- Những yếu tố được giữ nguyên.
- Những URL bị loại khỏi phân tích và lý do.

Nếu thay đổi đồng thời title, H1, nội dung, schema và internal links, thử nghiệm chỉ có thể đánh giá gói thay đổi. Không thể kết luận riêng yếu tố nào tạo ra tác động nếu không có thiết kế tách riêng.

### 3.3. Tránh contamination giữa treatment và control

Contamination xảy ra khi nhóm control cũng bị ảnh hưởng bởi treatment. Ví dụ:

- Menu hoặc internal links dùng chung được cập nhật và trỏ đến cả hai nhóm.
- Một component header thay đổi cho toàn site.
- Sitemap hoặc canonical được thay đổi trên tất cả URL.
- Nội dung mới trên treatment pages làm thay đổi anchor text và link equity của control pages.
- Một campaign quảng bá chỉ trỏ vào nhóm treatment.

Khi có tác động lan truyền, cân nhắc randomize theo cluster/category hoặc chọn đơn vị lớn hơn. Nếu không thể loại bỏ contamination, ghi rõ nó có thể làm hiệu ứng đo được bị pha loãng hoặc sai lệch.

## 4. Chọn thiết kế thử nghiệm

Không có một thiết kế duy nhất phù hợp với mọi website. Chọn phương pháp dựa trên khả năng phân nhóm, số lượng trang, mức độ can thiệp và rủi ro vận hành.

### 4.1. Randomized page-group test

Nếu có đủ URL tương đồng và có thể áp dụng thay đổi độc lập, phân URL ngẫu nhiên vào treatment và control.

Quy trình:

1. Xác định tập URL đủ điều kiện trước khi randomize.
2. Phân tầng theo template, traffic nền, intent, market hoặc seasonality.
3. Randomize trong từng tầng để hai nhóm có cấu trúc tương đồng.
4. Áp dụng thay đổi chỉ cho treatment.
5. Theo dõi cùng cửa sổ thời gian và cùng định nghĩa metric.
6. Phân tích theo nhóm đã được phân ban đầu (intention-to-treat), đồng thời ghi nhận URL không thực thi đúng treatment.

Randomization giúp giảm sai lệch chọn mẫu kỳ vọng, nhưng không bảo đảm hai nhóm giống nhau hoàn toàn trong một mẫu hữu hạn.

### 4.2. Matched control groups

Khi không thể randomize, ghép các URL treatment với URL control có đặc điểm và lịch sử tương đồng.

Tiêu chí ghép có thể gồm:

- Loại trang/template.
- Search intent/topic cluster.
- Clicks và impressions trong baseline.
- Xu hướng clicks/impressions qua nhiều tuần trước test.
- Quốc gia và device mix.
- Tuổi trang và lịch sử index.
- Internal links/crawl depth.
- Tính mùa vụ và trạng thái sản phẩm.

Không chỉ ghép theo traffic hiện tại. Hai trang có traffic bằng nhau nhưng xu hướng tăng/giảm trước đó khác nhau có thể là control kém.

### 4.3. Phased rollout / stepped rollout

Triển khai thay đổi theo từng cohort ở các thời điểm khác nhau. Ví dụ, nhóm A nhận thay đổi trước, nhóm B nhận sau khi kiểm tra guardrails.

Ưu điểm:

- Giảm rủi ro nếu thay đổi có lỗi diện rộng.
- Có thể so sánh cohort đã nhận thay đổi với cohort chưa nhận.
- Dễ phát hiện vấn đề theo template/market.

Hạn chế:

- Các cohort triển khai ở thời điểm khác nhau nên chịu seasonality và thuật toán khác nhau.
- Nếu nhóm B nhận treatment trước khi nhóm A có đủ thời gian quan sát, cửa sổ so sánh bị rút ngắn.
- Hiệu ứng từ internal links hoặc component dùng chung có thể lan sang nhóm chưa rollout.

### 4.4. Before-and-after analysis

So sánh cùng nhóm URL trước và sau thay đổi. Đây là phương pháp dễ triển khai nhưng yếu hơn khi không có control.

Nên:

- Dùng nhiều tuần baseline và nhiều tuần sau deploy.
- So sánh cùng ngày trong tuần hoặc cùng kỳ mùa vụ.
- Ghi lại các thay đổi đồng thời.
- Kiểm tra trend trước deploy.
- Báo cáo kết quả là biến động quan sát được, không khẳng định tác động nhân quả.

### 4.5. Interrupted time series

Khi không có nhóm control phù hợp, có thể phân tích chuỗi thời gian trước và sau thời điểm can thiệp. Mô hình tìm thay đổi về mức hoặc độ dốc sau mốc triển khai, đồng thời xem xét xu hướng và seasonality.

Phương pháp này cần đủ điểm dữ liệu trước/sau và các biến kiểm soát phù hợp. Một lần thay đổi xảy ra cùng ngày với core update, outage hoặc campaign lớn sẽ làm diễn giải khó hơn.

### 4.6. Chọn thiết kế theo mức độ bằng chứng

| Thiết kế | Mức kiểm soát | Cách diễn giải phù hợp |
|---|---|---|
| Randomized page-group test, ít contamination | Cao hơn | Ước lượng tác động theo phân nhóm và giả định của thiết kế |
| Matched control + kiểm tra pre-trends | Trung bình | Ước lượng tương đối, phụ thuộc chất lượng matching và xu hướng song song |
| Phased rollout | Trung bình | So sánh cohort theo thời gian, cần kiểm soát thời điểm và spillover |
| Before/after | Thấp | Mô tả thay đổi sau can thiệp |
| Interrupted time series | Phụ thuộc số điểm và biến kiểm soát | Ước lượng điểm gãy/mức thay đổi, nhưng khó loại trừ sự kiện đồng thời |

## 5. Xây dựng treatment và control group

Một nhóm control tốt là nhóm có thể đại diện cho điều gì có khả năng xảy ra với treatment nếu không có thay đổi.

### 5.1. Tiêu chí chọn treatment pages

- Thuộc đúng loại trang mà giả thuyết muốn tác động.
- Có đủ dữ liệu lịch sử để thiết lập baseline.
- Không đang trong migration, redesign hoặc incident.
- Có khả năng thực thi thay đổi giống nhau.
- Không nằm trong một campaign đặc biệt không áp dụng cho control.

### 5.2. Tiêu chí chọn control pages

- Cùng loại template và intent hoặc có thể ghép tương đồng.
- Có traffic và biến động nền đủ gần.
- Có xu hướng trước test tương tự treatment.
- Không nhận thay đổi trực tiếp hoặc gián tiếp.
- Không có sự kiện riêng làm thay đổi demand.

### 5.3. Kiểm tra pre-trends

Vẽ metric theo tuần của treatment và control trong giai đoạn trước can thiệp. Hai nhóm không cần có cùng mức tuyệt đối, nhưng nếu dùng Difference-in-Differences thì xu hướng trước test cần tương đối song song.

Nếu treatment tăng đều còn control giảm dần trước khi thử nghiệm, chênh lệch sau deploy có thể chỉ tiếp tục xu hướng đã có. Khi đó cần ghép lại, thêm biến kiểm soát, chọn thiết kế khác hoặc hạ mức kết luận.

### 5.4. Randomization và phân tầng

Nếu randomize, có thể phân tầng trước theo:

- Template/page type.
- Traffic decile hoặc nhóm baseline.
- Country/device.
- Topic/intent.
- Seasonality hoặc business category.

Sau đó randomize trong từng tầng để treatment/control có tỷ lệ tương tự. Lưu seed hoặc danh sách phân nhóm để có thể tái lập.

### 5.5. Không loại URL sau khi đã xem kết quả

Quy định trước tiêu chí loại trừ, ví dụ URL trả 5xx liên tục do incident độc lập, URL bị xóa khỏi catalog hoặc không nhận được treatment do lỗi triển khai. Báo cáo cả số URL đã phân nhóm ban đầu, số URL thực thi thành công và số URL bị loại cùng lý do.

Nếu loại các trang có kết quả xấu sau khi xem dữ liệu, ước lượng có thể bị thiên lệch theo hướng tích cực.

## 6. Thiết lập baseline và cửa sổ quan sát

Baseline giúp hiểu mức độ và biến động thông thường trước khi triển khai.

### 6.1. Chọn baseline

Có thể dùng 4–12 tuần dữ liệu trước thử nghiệm làm điểm khởi đầu cho nhiều website, nhưng đây không phải quy tắc cố định. Cửa sổ cần đủ để bao phủ chu kỳ tuần và mức biến động; ngành có mùa vụ hoặc traffic thấp có thể cần thời gian dài hơn.

Kiểm tra baseline có chứa:

- Campaign/khuyến mại bất thường.
- Core update hoặc spam update.
- Migration, outage hoặc lỗi tracking.
- Thay đổi lớn về giá, tồn kho hoặc danh mục.
- Nội dung/links đã được cập nhật trước khi test.

Nếu có sự kiện đặc biệt, ghi nhận và quyết định trước cách xử lý; không âm thầm bỏ dữ liệu bất lợi.

### 6.2. Cửa sổ sau triển khai

Không có thời lượng SEO experiment đúng cho mọi site. Thời gian cần phụ thuộc:

- Tần suất Googlebot crawl nhóm trang.
- Thời gian render, xử lý và index thay đổi.
- Lượng impressions/clicks của nhóm.
- Độ biến động theo tuần và mùa vụ.
- Loại thay đổi: snippet, nội dung, internal links, schema hay technical architecture.
- Độ trễ của conversion hoặc doanh thu.

Một thay đổi nhỏ có thể được quan sát sớm; thay đổi nội dung hoặc cấu trúc có thể cần nhiều tuần, thậm chí lâu hơn, để phản ánh trong Search. Google cũng lưu ý tác động của thay đổi có thể xuất hiện từ vài giờ đến vài tháng và thường nên chờ vài tuần trước khi đánh giá lợi ích.

### 6.3. Chốt ngày bắt đầu treatment

Ghi timestamp deploy cho từng URL/cohort. Không dùng ngày tạo ticket hoặc ngày merge code nếu URL chỉ được cập nhật sau cache purge, CMS publish hoặc rollout nhiều đợt.

Với SEO, có thể theo dõi hai mốc:

- **Implementation date:** phiên bản mới xuất hiện trên website.
- **Exposure/processing evidence:** lần crawl hoặc xác minh Google đã nhìn thấy phiên bản mới trên mẫu URL.

Không biết chính xác thời điểm Google xử lý mọi URL. Vì vậy, báo cáo cần nêu mốc sử dụng và độ trễ không quan sát được.

### 6.4. Dùng cùng độ dài cửa sổ

Treatment và control phải dùng cùng date range, search type, country/device filters và timezone. Nếu nhóm treatment được đo 35 ngày còn control 28 ngày, so sánh tổng clicks trực tiếp sẽ sai.

## 7. Chọn KPI, secondary metrics và guardrails

Metric cần phản ánh đúng giả thuyết và không bị diễn giải quá mức.

### 7.1. KPI tìm kiếm

| Metric | Ý nghĩa | Cảnh báo khi diễn giải |
|---|---|---|
| Impressions | Mức độ xuất hiện trong kết quả tìm kiếm | Phụ thuộc demand, query mix và cách ghi nhận |
| Clicks | Lượt click từ Search | Chịu ảnh hưởng cả impressions, CTR và SERP |
| CTR | Clicks / impressions | Có thể thay đổi theo position và query mix |
| Average position | Vị trí trung bình theo cách tổng hợp của GSC | Không phải thứ hạng cố định của một từ khóa |
| Query coverage | Số nhóm query có impressions/clicks | Query hiếm có thể bị ẩn hoặc thiếu trong bảng |
| Index coverage | Tình trạng URL đủ điều kiện được index | Không phải mọi URL không index đều là lỗi |

### 7.2. KPI website và kinh doanh

- Organic sessions theo landing page.
- Engaged sessions hoặc engagement event phù hợp.
- Lead, form submit hoặc trial signup hợp lệ.
- Add-to-cart, purchase, revenue hoặc qualified lead tùy mô hình.
- Conversion rate theo cohort và nguồn traffic.

Không thay clicks bằng sessions rồi gọi là cùng một metric. Search Console và analytics có cách ghi nhận, lọc bot, consent, timezone và attribution khác nhau.

### 7.3. Guardrails

Guardrail là metric cần không bị xấu đi quá mức chấp nhận trong khi primary metric cải thiện.

Ví dụ:

- Indexability và canonical correctness.
- HTTP 5xx/4xx và redirect loops.
- Crawl requests đến URL quan trọng.
- LCP, INP và CLS.
- Conversion rate hoặc revenue per session.
- Form errors, checkout errors và JavaScript errors.
- Tỷ lệ URL thực thi đúng treatment.

Đặt ngưỡng trước test và ghi rõ ai có quyền dừng thử nghiệm khi guardrail bị vi phạm.

### 7.4. Không chọn quá nhiều primary metrics

Nếu kiểm tra 20 metric và chỉ báo cáo metric tăng mạnh nhất, xác suất thấy một kết quả có vẻ tích cực do ngẫu nhiên sẽ tăng. Chọn một primary metric; các metric còn lại là secondary hoặc exploratory. Nếu có nhiều primary outcomes, cần điều chỉnh cách kiểm định hoặc nêu rõ phân tích đa kiểm định.

## 8. Thiết kế đo lường và phương pháp phân tích

### 8.1. So sánh thay đổi trước/sau

Với mỗi nhóm:

\[
\Delta_T=T_{post}-T_{pre}
\]

\[
\Delta_C=C_{post}-C_{pre}
\]

So sánh hai delta giúp biết treatment đã thay đổi bao nhiêu so với control. Nhưng nếu baseline khác nhau nhiều hoặc nhóm có quy mô khác, nên chuẩn hóa metric theo URL/ngày hoặc dùng mô hình phù hợp.

### 8.2. Difference-in-Differences

Difference-in-Differences (DiD) đo chênh lệch giữa mức thay đổi của treatment và mức thay đổi của control:

\[
DiD=(T_{post}-T_{pre})-(C_{post}-C_{pre})
\]

Trong đó T là metric của treatment, C là metric của control. Metric có thể là clicks trung bình trên mỗi URL trong một cửa sổ cố định, CTR hoặc một kết quả phù hợp khác.

DiD không tự tạo ra quan hệ nhân quả. Diễn giải cần dựa trên các giả định, đặc biệt là xu hướng song song: nếu không có treatment, hai nhóm sẽ có xu hướng thay đổi tương tự. Cần xem pre-trends và các sự kiện riêng của từng nhóm.

### 8.3. Chuẩn hóa theo số URL và thời gian

Nếu số URL trong hai nhóm khác nhau hoặc có URL bị loại, tổng clicks không thể so trực tiếp. Có thể tính:

\[
Clicks\ per\ URL\ per\ day=\frac{Clicks}{Eligible\ URLs\times Days}
\]

Chỉ đưa URL đủ điều kiện vào mẫu số theo quy tắc định trước. Nếu URL mới được publish giữa kỳ, phải xử lý exposure time rõ ràng.

### 8.4. Relative change và absolute change

\[
Relative\ Change=\frac{Post-Pre}{Pre}\times100\%
\]

\[
Absolute\ Change=Post-Pre
\]

Luôn báo cả số tuyệt đối và phần trăm. Tăng 100% từ 2 lên 4 clicks có quy mô khác tăng 5% từ 100.000 lên 105.000 clicks.

### 8.5. Interrupted time series

Khi không có control, có thể mô hình hóa chuỗi thời gian:

\[
Y_t=\beta_0+\beta_1t+\beta_2Post_t+\beta_3TimeAfter_t+\epsilon_t
\]

Trong đó:

- (Y_t): metric tại thời điểm t.
- (t): xu hướng theo thời gian trước/sau.
- (Post_t): bằng 0 trước can thiệp, 1 sau can thiệp.
- (TimeAfter_t): số kỳ kể từ khi can thiệp.
- (eta_2): thay đổi mức ban đầu sau can thiệp.
- (eta_3): thay đổi độ dốc sau can thiệp.

Mô hình cần xử lý seasonality, autocorrelation và sự kiện đồng thời khi phù hợp. Không dùng một đường hồi quy đơn giản nếu dữ liệu có xu hướng tuần/tháng mạnh.

## 9. Độ bất định, cỡ mẫu và ý nghĩa thực tiễn

Một ước lượng điểm như +7 clicks/URL không cho biết mức độ chắc chắn. Cần xem độ phân tán giữa các URL và khoảng giá trị có thể phù hợp với dữ liệu.

### 9.1. Đơn vị độc lập là trang hoặc cluster, không phải mỗi click

Nếu treatment được áp dụng trên 80 URL, việc có 100.000 impressions không có nghĩa có 100.000 đơn vị thử nghiệm độc lập. Kết quả giữa các ngày trên cùng URL có tương quan; các URL cùng template cũng có thể tương quan.

Phân tích nên tôn trọng cấu trúc phân nhóm, ví dụ:

- Tính metric theo URL/tuần rồi so sánh phân phối giữa nhóm.
- Bootstrap theo URL hoặc cluster thay vì resample từng click như quan sát độc lập.
- Dùng mô hình có cluster-robust standard errors khi thiết kế và dữ liệu phù hợp.
- Với randomization, có thể dùng randomization inference theo đơn vị đã phân nhóm.

### 9.2. Ước lượng cỡ mẫu

Cỡ mẫu phụ thuộc:

- Baseline metric và phương sai giữa các URL.
- MDE có ý nghĩa kinh doanh.
- Mức sai lầm loại I (alpha) và power mong muốn.
- Mức tương quan trong cùng category/template.
- Tỷ lệ URL không nhận treatment hoặc bị loại.
- Số lượng cluster độc lập thực tế.

Không có quy tắc chung như “20 URL mỗi nhóm là đủ”. Với dữ liệu SEO nhiều nhiễu, cần dùng lịch sử của chính website để mô phỏng hoặc ước lượng power. Nếu không đủ URL, ghi thử nghiệm là exploratory và hạ mức kết luận.

### 9.3. Confidence interval

Khoảng tin cậy thể hiện độ bất định quanh ước lượng theo mô hình đã chọn. Ví dụ, effect estimate là +7 clicks/URL với khoảng tin cậy 95% từ -2 đến +16 sẽ chưa loại trừ khả năng không có tác động hoặc tác động âm nhỏ.

Không diễn giải khoảng tin cậy 95% như xác suất 95% rằng giá trị thật nằm trong đúng khoảng đã quan sát. Diễn giải chuẩn phụ thuộc giả định của phương pháp lấy mẫu và mô hình.

### 9.4. Statistical significance không đồng nghĩa business significance

Một thay đổi rất nhỏ có thể có p-value thấp nếu dữ liệu lớn, nhưng không đủ giá trị để triển khai. Ngược lại, một hiệu ứng có ý nghĩa kinh doanh nhưng mẫu nhỏ có thể chưa đạt ngưỡng thống kê.

Báo cáo cần trả lời:

- Ước lượng tác động là bao nhiêu?
- Khoảng bất định rộng đến đâu?
- Có đạt MDE không?
- Guardrails có bị vi phạm không?
- Chi phí triển khai và duy trì là bao nhiêu?
- Kết quả có đủ ổn định để rollout không?

### 9.5. Tránh peeking và dừng sớm tùy tiện

Nếu liên tục xem kết quả mỗi ngày và dừng đúng lúc metric tăng, xác suất báo kết quả dương giả sẽ tăng. Đặt thời điểm review hoặc phương pháp sequential testing trước khi chạy. Chỉ dừng sớm vì guardrail an toàn/incident hoặc theo quy tắc dừng đã định trước.

## 10. Search Console và giới hạn dữ liệu

Search Console là nguồn quan trọng để đo hiệu suất tìm kiếm, nhưng cách tổng hợp dữ liệu có thể làm thay đổi kết quả phân tích.

### 10.1. Property aggregation và page aggregation

Performance report có thể tổng hợp theo property hoặc page. Khi nhiều URL cùng một website xuất hiện cho một query, số impressions, clicks, CTR và position có thể khác tùy cách nhóm. Chart tổng và bảng theo Pages không phải lúc nào cũng cộng khớp.

Khi so sánh treatment/control theo URL, dùng page-level data và giữ cách lọc/nhóm nhất quán qua các kỳ.

### 10.2. Query ẩn danh và giới hạn dòng

Một số query hiếm hoặc nhạy cảm bị ẩn để bảo vệ quyền riêng tư; bảng cũng có giới hạn số dòng. Khi lọc theo query hoặc URL, tổng có thể thay đổi do query ẩn danh và data truncation.

Vì vậy:

- Không coi bảng query là danh sách đầy đủ mọi truy vấn.
- Không dùng query-level totals đã lọc làm tổng tuyệt đối của website.
- Ưu tiên page-level metrics cho thử nghiệm theo URL.
- Ghi rõ dữ liệu lấy từ UI, API hay bulk export.
- Nếu dùng bulk export, aggregate theo đúng khóa và metric trước khi tính.

### 10.3. Preliminary data và độ trễ

Dữ liệu ngày gần nhất có thể còn preliminary và thay đổi sau đó. Dùng các ngày hoàn chỉnh cho phân tích chính, ghi thời điểm export và chờ dữ liệu ổn định theo quy trình báo cáo.

### 10.4. Timezone

Search Console Performance report dùng Pacific Time cho dữ liệu ngày trong phần lớn chế độ xem, trong khi analytics có thể dùng timezone của property. Chuyển về cùng timezone hoặc tổng hợp theo tuần để tránh lệch ngày ở ranh giới.

### 10.5. Giữ filter nhất quán

Ghi lại:

- Search type (Web, Image, Video, News...).
- Date range.
- Country.
- Device.
- Page/URL filter.
- Search appearance nếu dùng.
- Cách xử lý branded query.

Không thay filter giữa baseline và post-period mà không ghi rõ.

## 11. Các yếu tố gây nhiễu cần kiểm soát

Yếu tố gây nhiễu là sự kiện khác có thể ảnh hưởng đến metric trong cùng thời gian.

### 11.1. Thay đổi từ Google Search

- Core update hoặc spam update.
- Thay đổi SERP features.
- Điều chỉnh hệ thống ranking hoặc crawling.
- Biến động hiển thị AI/vertical search.

Ghi ngày bắt đầu/kết thúc rollout từ Search Status Dashboard. Nếu biến động trùng core update, cần đánh giá riêng và tránh quy kết ngay cho treatment.

### 11.2. Thị trường và đối thủ

- Mùa vụ, ngày lễ và sự kiện ngành.
- Nhu cầu tìm kiếm thay đổi.
- Đối thủ thay đổi giá, nội dung, sản phẩm hoặc khuyến mại.
- Tin tức hoặc sự kiện tạo spike demand.
- Thay đổi thương hiệu hoặc mức độ nhận biết.

### 11.3. Website và vận hành

- Deploy khác, migration hoặc đổi URL.
- Outage, DNS, CDN, WAF hoặc server errors.
- Thay đổi robots.txt, canonical, sitemap hoặc internal links.
- Thay đổi giá, tồn kho, sản phẩm hoặc chính sách.
- Thay đổi paid media/PR/campaign.
- Tracking, consent hoặc analytics configuration.

### 11.4. Cách ghi confounder log

| Thời điểm | Sự kiện | Nhóm chịu ảnh hưởng | Cách xử lý |
|---|---|---|---|
| Tuần -2 | Campaign ngành hàng bắt đầu | Cả hai nhóm | Ghi nhận và kiểm tra mức tác động |
| Ngày 0 | Treatment deploy | Treatment | Ghi release ID và URL list |
| Tuần 2 | Google core update | Toàn site | Ghi timeline, phân tích độ nhạy |
| Tuần 3 | Một phần control gặp 5xx | Control subset | Báo cáo riêng, không loại tùy tiện |

Ví dụ chỉ minh họa cấu trúc log. Trong báo cáo thật, ghi nguồn xác minh và phạm vi URL bị ảnh hưởng.

## 12. A/B testing an toàn với Google Search

Nếu thử nghiệm tạo nhiều phiên bản nội dung hoặc URL, cần tránh làm sai lệch cách Google nhìn thấy trang. Tài liệu Google Search Central trong phần tham khảo tập trung vào việc giảm tác động tiêu cực của A/B testing lên Search; nó không thay thế quy trình thiết kế treatment/control và phân tích thống kê được trình bày trong bài này.

### 12.1. Không cloaking

Không phục vụ một nội dung cho Googlebot và nội dung khác cho người dùng chỉ nhằm tác động đến ranking. Biến thể cần được phân phối theo logic thử nghiệm minh bạch, không dựa trên việc nhận diện crawler để ưu tiên phiên bản.

### 12.2. Khi có URL biến thể gần trùng lặp

Nếu test tạo alternate URLs chứa nội dung gần trùng hoặc biến thể của trang gốc, Google khuyến nghị dùng `rel="canonical"` trên các URL thay thế để chỉ rõ URL gốc được ưu tiên. Không dùng `noindex` chỉ vì muốn gom các bản test gần trùng nếu mục tiêu thực sự là canonicalization.

### 12.3. Redirect thử nghiệm

Nếu chuyển người dùng từ URL gốc sang URL biến thể trong thời gian test, dùng redirect tạm thời `302` thay vì `301` vĩnh viễn để thể hiện tính chất tạm thời. Gỡ redirect và URL thử nghiệm khi kết thúc.

### 12.4. Chỉ chạy đủ lâu để thu thập dữ liệu cần thiết

Không kéo dài thử nghiệm vô thời hạn. Khi đã đủ dữ liệu theo kế hoạch, chọn biến thể, cập nhật URL chính và loại bỏ các script/alternate URLs không còn cần. Nếu thử nghiệm kéo dài bất thường hoặc phân phối biến thể sai mục đích, có thể tạo rủi ro cho Search.

### 12.5. Thử nghiệm trên cùng URL

Có thể thay đổi nội dung bằng JavaScript mà không tạo URL mới, nhưng cần bảo đảm người dùng và crawler không bị phân biệt theo cách vi phạm chính sách. Googlebot thường không hỗ trợ cookies như trình duyệt người dùng; nếu công cụ test phân nhóm bằng cookie, crawler có thể chỉ thấy phiên bản dành cho trình duyệt không chấp nhận cookie. Kiểm tra rendered HTML, khả năng Googlebot truy cập tài nguyên và phiên bản thực tế được phục vụ. Với thử nghiệm thay đổi yếu tố ranking như nội dung chính, title hoặc internal links, page-group test thường dễ diễn giải hơn UX A/B test theo user.

## 13. Kiểm soát triển khai và chất lượng dữ liệu

Trước khi bắt đầu đo, xác nhận thử nghiệm được triển khai đúng như thiết kế.

### 13.1. Implementation QA

- URL treatment đã nhận đúng thay đổi.
- URL control không bị cập nhật nhầm.
- Template version và timestamp được ghi nhận.
- Canonical, robots, hreflang và status code đúng.
- Không có redirect loop hoặc soft 404 mới.
- Nội dung chính hiển thị trong rendered DOM.
- Internal links và sitemap đúng với thiết kế.
- Mobile/desktop không có lỗi chức năng nghiêm trọng.

### 13.2. Data QA

- URL list treatment/control không trùng lẫn.
- Không mất URL do filter hoặc canonicalization.
- GSC page dimension được dùng nhất quán.
- GA4 sessions/conversions có cùng định nghĩa và timezone.
- Không đếm một conversion nhiều lần.
- Dữ liệu mới nhất không còn preliminary trong phân tích cuối.
- Tất cả metric có cùng cửa sổ thời gian.

### 13.3. Theo dõi độ tuân thủ treatment

Tính tỷ lệ URL treatment thực sự nhận thay đổi. Nếu 100 URL được phân vào treatment nhưng chỉ 72 URL được publish, báo cáo cần nêu rõ. Phân tích theo assignment và phân tích theo actual exposure có thể trả lời các câu hỏi khác nhau; không tự loại 28 URL còn lại sau khi xem kết quả.

### 13.4. Dừng vì an toàn

Dừng rollout hoặc rollback nếu xảy ra lỗi nghiêm trọng như:

- Noindex hoặc robots directive sai diện rộng.
- Canonical trỏ sai nhiều URL quan trọng.
- 5xx hoặc redirect loop tăng vượt ngưỡng.
- Nội dung chính không render.
- Conversion/checkout bị hỏng.
- Dữ liệu người dùng hoặc consent bị xử lý sai.

Đây là quyết định vận hành để bảo vệ website, không phải bằng chứng treatment thất bại về mặt SEO.

## 14. Ví dụ thực hành: thử nghiệm title trên trang danh mục

### 14.1. Bối cảnh

Một website thương mại điện tử có nhiều trang danh mục. Nhóm SEO nhận thấy một số trang có impressions ổn định nhưng CTR thấp so với các trang cùng intent. Giả thuyết là title hiện tại quá chung chung và chưa mô tả rõ loại sản phẩm.

Nhóm chọn 160 URL danh mục đủ dữ liệu, chia thành 80 treatment và 80 control. Hai nhóm được ghép theo category type, query intent, traffic nền, device mix và xu hướng trước thử nghiệm. Sau đó randomize trong các cặp tương đồng.

Treatment chỉ thay đổi title tag theo quy tắc mới. H1, nội dung, internal links, schema, giá và assortment được giữ nguyên trong thời gian thử nghiệm. Control giữ nguyên title.

### 14.2. Giả thuyết và metric

- Primary metric: clicks trung bình trên mỗi URL trong 28 ngày.
- Secondary metrics: impressions, CTR, average position và organic sessions.
- Guardrails: indexability, canonical correctness, conversion rate và lỗi kỹ thuật.
- Baseline: 28 ngày hoàn chỉnh trước deploy, có thêm dữ liệu các tuần trước để kiểm tra pre-trends.
- Post-period: 28 ngày sau khi treatment đã được triển khai và kiểm tra trên URL mẫu; thời gian này là giả định của bài tập, không phải thời lượng chuẩn cho mọi thử nghiệm.

### 14.3. Dữ liệu giả định

| Metric | Treatment trước | Treatment sau | Control trước | Control sau |
|---|---:|---:|---:|---:|
| Số URL | 80 | 80 | 80 | 80 |
| Clicks | 9.600 | 10.800 | 8.000 | 8.640 |
| Clicks/URL | 120 | 135 | 100 | 108 |
| Impressions | 240.000 | 250.000 | 200.000 | 210.000 |
| CTR | 4,00% | 4,32% | 4,00% | 4,11% |

Các con số là dữ liệu giả định để luyện tính toán. Chúng chưa bao gồm phương sai giữa URL hoặc khoảng tin cậy.

### 14.4. Tính thay đổi treatment và control

Treatment:

\[
135-120=+15\ clicks/URL
\]

Control:

\[
108-100=+8\ clicks/URL
\]

Difference-in-Differences:

\[
DiD=(135-120)-(108-100)=+7\ clicks/URL
\]

Ước lượng tổng tác động tương đối trên 80 URL treatment:

\[
7\times80=560\ clicks
\]

Tỷ lệ tăng thêm so với baseline treatment:

\[
\frac{7}{120}\times100\%\approx5,83\%
\]

CTR treatment tăng 0,32 điểm phần trăm; CTR control tăng khoảng 0,11 điểm phần trăm. Chênh lệch thay đổi CTR xấp xỉ 0,21 điểm phần trăm.

### 14.5. Diễn giải kết quả

Trong dữ liệu giả định, treatment tăng 15 clicks/URL trong khi control tăng 8 clicks/URL. DiD ước lượng mức thay đổi tăng thêm là 7 clicks/URL, tương đương khoảng 560 clicks trên 80 URL treatment trong cửa sổ đo.

Đây chưa phải kết luận thống kê. Muốn đánh giá độ tin cậy, cần phân phối clicks theo từng URL/tuần, kiểm tra pre-trends, ước lượng khoảng tin cậy theo đơn vị URL hoặc cluster và kiểm tra contamination. Không thể suy ra p-value hay confidence interval từ bảng tổng hợp này.

### 14.6. Kiểm tra các cách giải thích khác

Trước khi khuyến nghị rollout, kiểm tra:

- Query mix của treatment có thay đổi khác control không?
- Average position có thay đổi theo hướng giải thích clicks không?
- Có core update hoặc thay đổi SERP trong kỳ không?
- Có URL nào chưa được Google crawl lại sau khi đổi title không?
- Có campaign, giá hoặc tồn kho chỉ tác động đến một nhóm không?
- Conversion rate có giữ ổn định không?
- Kết quả có nhất quán giữa mobile/desktop và các category không?

Nếu treatment tăng clicks chủ yếu do impressions tăng trong khi CTR không cải thiện, cơ chế “title làm snippet hấp dẫn hơn” chưa được hỗ trợ rõ. Nếu CTR tăng nhưng conversion giảm, cần kiểm tra title có hứa hẹn không đúng với nội dung/assortment hay không.

## 15. Báo cáo kết quả thử nghiệm

Một báo cáo tốt giúp người đọc hiểu câu hỏi, thiết kế, dữ liệu, kết quả, độ bất định và quyết định tiếp theo mà không cần tự suy đoán.

### 15.1. Cấu trúc báo cáo

| Phần | Nội dung cần có |
|---|---|
| Executive summary | Câu hỏi, ước lượng chính và quyết định |
| Hypothesis | Thay đổi, đối tượng, cơ chế và MDE |
| Experiment design | Unit, treatment/control, randomization/matching, thời gian |
| Data | Nguồn, định nghĩa metric, filters, timezone và coverage |
| Baseline | Mức nền và pre-trends của hai nhóm |
| Results | Absolute/relative change, DiD hoặc mô hình đã chọn |
| Uncertainty | Confidence interval, p-value/power nếu tính hợp lệ |
| Guardrails | Indexing, crawl, CWV, conversion và lỗi kỹ thuật |
| Confounders | Core update, seasonality, campaign, outage, competitor changes |
| Limitations | Contamination, sample size, lag, data gaps và giả định |
| Recommendation | Rollout, iterate, stop hoặc tiếp tục thu thập dữ liệu |

### 15.2. Báo cáo cả effect size và uncertainty

Không chỉ ghi “tăng 5,83%”. Hãy báo:

- Mức tăng tuyệt đối.
- Mức thay đổi tương đối.
- Khoảng tin cậy hoặc độ bất định phù hợp.
- Số URL/cluster và số URL thực thi treatment.
- Mức độ phù hợp của control/pre-trends.
- MDE và ý nghĩa kinh doanh.

Nếu chưa tính được confidence interval, ghi rõ “chưa ước lượng độ bất định” thay vì tự tạo con số.

### 15.3. Phân loại kết quả

| Kết quả | Điều kiện | Quyết định có thể cân nhắc |
|---|---|---|
| Positive and robust | Effect có ý nghĩa thực tiễn, uncertainty phù hợp, guardrails ổn định | Rollout theo giai đoạn và tiếp tục giám sát |
| Negative | Effect âm hoặc guardrail bị vi phạm | Dừng, rollback hoặc thiết kế lại |
| Inconclusive | Khoảng bất định rộng, mẫu nhỏ hoặc effect không rõ | Thu thập thêm dữ liệu hoặc cải thiện thiết kế |
| Invalid | Treatment không thực thi đúng, control contamination hoặc dữ liệu lỗi nghiêm trọng | Không diễn giải kết quả; sửa quy trình và chạy lại nếu cần |

“Không có ý nghĩa thống kê” không đồng nghĩa “không có tác động”. Nó có thể phản ánh mẫu nhỏ, biến động lớn hoặc thiết kế thiếu power.

### 15.4. Mẫu kết luận có giới hạn

Ví dụ diễn đạt phù hợp:

> Trong cửa sổ 28 ngày, nhóm treatment tăng 15 clicks/URL và nhóm control tăng 8 clicks/URL. Ước lượng DiD là +7 clicks/URL, tương đương khoảng +560 clicks trên 80 URL treatment. Kết quả phù hợp với giả thuyết title mới có thể cải thiện hiệu suất, nhưng bảng tổng hợp chưa cung cấp phương sai hoặc khoảng tin cậy. Cần xác minh pre-trends, query mix, mức độ Google recrawl và các sự kiện đồng thời trước khi coi đây là bằng chứng đủ mạnh để rollout toàn bộ.

Không viết “title mới chắc chắn tạo thêm 560 clicks” khi con số chỉ là ước lượng DiD trên một ví dụ giả định.

## 16. Những giới hạn suy luận cần nêu rõ

### 16.1. Parallel trends không thể được chứng minh chỉ bằng vài điểm dữ liệu

Pre-trends tương tự làm giả định DiD đáng tin hơn, nhưng không bảo đảm hai nhóm sẽ tiếp tục có xu hướng giống nhau nếu không có treatment.

### 16.2. Googlebot không crawl mọi URL cùng lúc

Treatment có thể được triển khai ngay nhưng Google chỉ xử lý một phần URL trong cửa sổ quan sát. Kết quả sớm có thể pha trộn trang đã được recrawl và trang chưa được recrawl.

### 16.3. Search metrics bị ảnh hưởng bởi demand và SERP

Impressions, clicks và CTR có thể thay đổi vì query demand, vị trí, đối thủ, SERP features hoặc thị trường. Không phải mọi biến động đều do nội dung.

### 16.4. Treatment có thể lan sang control

Internal links, shared templates, domain-level signals và campaign có thể tạo spillover. Hiệu ứng quan sát có thể bị pha loãng hoặc sai lệch.

### 16.5. GSC không phải dữ liệu đầy đủ của mọi query

Query hiếm có thể bị ẩn, bảng có giới hạn dòng, chart và table có thể khác cách aggregation. Page-level data phù hợp hơn cho test theo URL nhưng vẫn cần ghi rõ cách export và xử lý.

### 16.6. Nhiều thay đổi đồng thời làm mất khả năng quy kết

Nếu đổi title, content, internal links và template trong cùng kỳ, kết quả chỉ nói về gói thay đổi. Muốn biết thành phần nào hiệu quả cần thử nghiệm tách biệt hoặc thiết kế factorial đủ lực.

### 16.7. Kết quả không tự động khái quát cho toàn website

Thử nghiệm trên category pages ở một thị trường không bảo đảm hiệu ứng giống product pages, blog hoặc locale khác. Khi rollout, theo dõi các nhóm ngoài phạm vi thử nghiệm và kiểm tra tính ổn định.

### 16.8. Attribution không đồng nghĩa incrementality

Một trang có thể xuất hiện trước conversion nhưng không có nghĩa trang đó tạo ra conversion. Attribution phân bổ/ghi nhận touchpoint; incrementality cần thiết kế để ước lượng kết quả tăng thêm so với tình huống không can thiệp.

## 17. Ra quyết định sau thử nghiệm

### 17.1. Rollout

Chọn rollout khi:

- Treatment thực thi đúng.
- Effect có ý nghĩa thực tiễn.
- Uncertainty phù hợp với mức rủi ro.
- Guardrails không bị vi phạm.
- Kết quả không phụ thuộc vào một vài URL ngoại lệ.
- Có kế hoạch theo dõi sau mở rộng.

Rollout theo cohort giúp phát hiện sớm lỗi khi mở rộng sang nhóm URL khác.

### 17.2. Iterate

Chọn iterate khi cơ chế có vẻ đúng nhưng biến thể chưa đạt mục tiêu. Ví dụ title mới tăng CTR nhưng conversion giảm; cần xem lại promise, intent match và nội dung landing page.

Thay đổi tiếp theo cần được ghi thành thử nghiệm mới hoặc một nhánh đã định trước, không chỉnh liên tục rồi gộp tất cả dữ liệu vào một test.

### 17.3. Stop hoặc rollback

Dừng khi guardrails critical bị vi phạm, lỗi triển khai xuất hiện hoặc effect âm có ý nghĩa thực tiễn. Rollback phải kiểm tra lại HTML, canonical, robots, redirect và tracking.

### 17.4. Không mở rộng khi kết quả inconclusive chỉ vì muốn có quyết định

Nếu uncertainty quá lớn, có thể:

- Tăng số URL/cluster độc lập.
- Kéo dài cửa sổ theo kế hoạch đã định.
- Cải thiện matching hoặc randomization.
- Giảm số biến thay đổi.
- Chọn metric ít nhiễu hơn.
- Ghi nhận rằng hiện chưa đủ bằng chứng và chuyển sang thử nghiệm khác.

## 18. Những lỗi thường gặp khi thiết kế SEO experiment

- **Không có giả thuyết cụ thể:** thay đổi xong mới tìm metric để giải thích.
- **Chỉ so sánh trước/sau:** bỏ qua xu hướng và sự kiện chung.
- **Control không tương đồng:** hai nhóm vốn có hành vi khác nhau.
- **Không kiểm tra pre-trends:** dùng DiD dù xu hướng trước thử nghiệm đã khác.
- **Randomize theo user cho câu hỏi ranking:** sai đơn vị thử nghiệm của thay đổi cấp URL.
- **Đếm mỗi click như một quan sát độc lập:** đánh giá thấp độ bất định.
- **Thay nhiều yếu tố cùng lúc:** không biết yếu tố nào tạo hiệu ứng.
- **Không ghi timestamp deploy/crawl:** không xác định được cửa sổ exposure.
- **Dừng khi thấy metric tăng:** tạo bias do peeking.
- **Chọn metric sau khi xem kết quả:** tăng nguy cơ false positive.
- **Bỏ qua query mix và position:** diễn giải sai CTR/clicks.
- **So sánh GSC property totals với page totals:** khác cách aggregation.
- **Dùng dữ liệu preliminary:** kết quả có thể thay đổi.
- **Bỏ qua core update và seasonality:** quy kết sai cho treatment.
- **Cloaking hoặc redirect vĩnh viễn cho test tạm:** tạo rủi ro Search.
- **Dùng `noindex` cho URL test gần trùng mà không hiểu mục tiêu canonical:** có thể tạo tín hiệu không mong muốn.
- **Không kiểm tra conversion guardrail:** traffic tăng nhưng kết quả kinh doanh xấu đi.
- **Khái quát hóa cho toàn site:** vượt quá phạm vi mẫu thử nghiệm.
- **Gọi attribution là causal impact:** đánh đồng touchpoint với tác động tăng thêm.
- **Không lưu negative/inconclusive results:** tạo thiên lệch công bố kết quả.

## 19. Checklist trước, trong và sau thử nghiệm

### Trước thử nghiệm

- [ ] Câu hỏi và giả thuyết có thể kiểm chứng.
- [ ] Một primary metric và MDE đã được xác định.
- [ ] Đơn vị thử nghiệm phù hợp với câu hỏi.
- [ ] Treatment/control được randomize hoặc match có căn cứ.
- [ ] URL list và tiêu chí loại trừ được khóa trước.
- [ ] Baseline và pre-trends được kiểm tra.
- [ ] Cửa sổ quan sát và timezone được ghi.
- [ ] Guardrails và điều kiện dừng được thống nhất.
- [ ] Phương pháp phân tích và cách tính uncertainty được chọn trước.
- [ ] Confounder log được chuẩn bị.

### Trong thử nghiệm

- [ ] Treatment triển khai đúng trên URL được chỉ định.
- [ ] Control không nhận thay đổi ngoài kế hoạch.
- [ ] Không cloaking hoặc tạo redirect vĩnh viễn cho test tạm.
- [ ] Ghi deploy/crawl evidence và incident.
- [ ] Kiểm tra guardrails theo lịch.
- [ ] Không dừng chỉ vì kết quả tạm thời có vẻ tích cực.
- [ ] Ghi mọi sai lệch và contamination.

### Sau thử nghiệm

- [ ] Dùng date range và filters nhất quán.
- [ ] Loại dữ liệu preliminary khỏi kết luận cuối.
- [ ] Kiểm tra GSC aggregation, query privacy và row limits.
- [ ] Tính absolute change, relative change và DiD/mô hình đã chọn.
- [ ] Ước lượng uncertainty theo đúng đơn vị thử nghiệm.
- [ ] Kiểm tra secondary metrics và guardrails.
- [ ] Nêu confounders và limitations.
- [ ] Phân loại positive, negative, inconclusive hoặc invalid.
- [ ] Ghi quyết định rollout/iterate/stop và owner.
- [ ] Gỡ URL/script/redirect thử nghiệm không còn cần.

## 20. Tài liệu chính thức nên tham khảo

- [Google Search Central — Minimize A/B testing impact in Google Search](https://developers.google.com/search/docs/crawling-indexing/website-testing): tránh cloaking, dùng canonical cho URL biến thể gần trùng, redirect 302 cho thử nghiệm tạm thời và kết thúc test khi đủ dữ liệu.
- [Search Console Help — Performance report: About the data](https://support.google.com/webmasters/answer/17011364): cách tổng hợp theo property/page và dữ liệu preliminary.
- [Search Console Help — Advanced filtering and comparison](https://support.google.com/webmasters/answer/17011165): filter/compare theo query, page, country, device và giới hạn do anonymized queries/data truncation.
- [Google Search Central — Core updates and your website](https://developers.google.com/search/docs/ranking/core-updates): cách đánh giá biến động trùng core update và lựa chọn date range.
- [Google Search Central — SEO Starter Guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide): độ trễ có thể có trước khi thay đổi phản ánh trong Search.

## Kết luận

Một thử nghiệm SEO đáng tin cậy bắt đầu từ câu hỏi và giả thuyết rõ, chọn đúng đơn vị URL/cluster, có treatment và control phù hợp, baseline đủ dài, pre-trends có thể so sánh, một primary metric và guardrails được xác định trước. Randomized page-group test hoặc matched control thường mạnh hơn so sánh trước/sau đơn giản; DiD có ích khi giả định xu hướng song song hợp lý, còn interrupted time series có thể hỗ trợ khi không có control. Search Console cần được đọc theo đúng aggregation, timezone, độ trễ và giới hạn query. Khi báo cáo, luôn trình bày effect size, uncertainty, mức độ thực thi, confounders và phạm vi có thể khái quát. Kết quả dương không tự chứng minh quan hệ nhân quả; kết quả chưa rõ cũng không chứng minh thay đổi vô tác dụng. Quyết định rollout cần cân bằng bằng chứng, giá trị kinh doanh, rủi ro và khả năng giám sát sau triển khai.
