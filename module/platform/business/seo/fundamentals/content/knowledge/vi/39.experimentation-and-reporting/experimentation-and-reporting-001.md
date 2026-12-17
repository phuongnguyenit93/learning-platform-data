# Xây dựng giả thuyết SEO có thể kiểm chứng

Trong chương **Thử nghiệm và báo cáo**, bài học này hướng dẫn chuyển một ý tưởng tối ưu SEO thành giả thuyết có thể kiểm tra bằng dữ liệu. Một giả thuyết tốt nêu rõ nhóm trang hoặc người dùng, thay đổi cần thử, cơ chế dự kiến, chỉ số đánh giá, mức cải thiện có ý nghĩa, khoảng thời gian và những chỉ số không được phép suy giảm.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Thử nghiệm giúp giảm việc quyết định dựa trên cảm giác hoặc một biến động ngắn hạn. Tuy nhiên, tìm kiếm chịu ảnh hưởng của mùa vụ, nhu cầu, cạnh tranh, cập nhật hệ thống, thay đổi SERP và thời điểm Google crawl/index. Một kết quả trước-sau đơn giản vì vậy không tự động chứng minh thay đổi SEO là nguyên nhân.

Sau bài học, bạn có thể:

- Viết giả thuyết rõ ràng, có thể bác bỏ bằng dữ liệu.
- Phân biệt câu hỏi nghiên cứu, giả thuyết, dự đoán và kết luận.
- Chọn một chỉ số chính, các chỉ số phụ, guardrails và chỉ số chất lượng dữ liệu.
- Chọn đơn vị thử nghiệm phù hợp: URL, nhóm trang, cụm trang hoặc người dùng.
- Thiết kế nhóm treatment và control có thể so sánh.
- Xác định baseline, thời gian đo, mức cải thiện tối thiểu có ý nghĩa và yêu cầu về cỡ mẫu.
- Kiểm soát mùa vụ, thay đổi thuật toán, query mix và các yếu tố gây nhiễu.
- Phân biệt SEO page-group experiment với A/B test trải nghiệm người dùng.
- Tuân thủ hướng dẫn của Google khi thử nghiệm URL hoặc nội dung trang.
- Phân tích kết quả bằng so sánh trước-sau, nhóm đối chứng và difference-in-differences.
- Phân biệt kết quả tích cực, tiêu cực, không đủ bằng chứng và thử nghiệm không hợp lệ.
- Viết báo cáo để người khác có thể kiểm tra và tái lập quyết định.

## 1. Thử nghiệm SEO giải quyết vấn đề gì?

Thử nghiệm SEO là cách đánh giá một thay đổi có tạo ra kết quả mong muốn hay không, trong điều kiện đã xác định trước. Thay đổi có thể nằm ở nội dung, liên kết nội bộ, cấu trúc trang, dữ liệu có cấu trúc, khả năng thu thập dữ liệu, hiệu suất hoặc cách trình bày kết quả tìm kiếm.

Ví dụ câu hỏi:

- Việc viết lại title theo nhu cầu mua hàng có làm tăng clicks từ kết quả tìm kiếm không?
- Thêm liên kết nội bộ theo ngữ cảnh có giúp trang hướng dẫn được khám phá và nhận organic clicks tốt hơn không?
- Làm rõ nội dung và phương pháp có giúp nhóm bài viết tăng impressions cho truy vấn không có thương hiệu không?
- Triển khai structured data hợp lệ có làm tăng số lần trang xuất hiện dưới dạng rich result đủ điều kiện không?
- Cải thiện tốc độ và khả năng sử dụng trên mobile có làm tăng tỷ lệ hoàn thành tác vụ sau khi người dùng truy cập từ tìm kiếm không?

Một thử nghiệm tốt không bắt đầu bằng câu “thay đổi này chắc chắn tăng thứ hạng”. Nó bắt đầu bằng một dự đoán cụ thể và chấp nhận khả năng dữ liệu không ủng hộ dự đoán đó.

### 1.1. Phân biệt tương quan và quan hệ nhân quả

Giả sử organic clicks tăng sau khi website cập nhật nội dung. Có thể thay đổi đã góp phần tạo ra mức tăng, nhưng cũng có thể cùng lúc xảy ra:

- Nhu cầu tìm kiếm tăng theo mùa.
- Đối thủ giảm ngân sách hoặc mất thứ hạng.
- Google cập nhật hệ thống xếp hạng.
- Website chạy chiến dịch thương hiệu.
- Một danh mục mới được mở rộng.
- SERP xuất hiện hoặc biến mất một tính năng.
- Website thay đổi giá, tồn kho hoặc khuyến mãi.
- Google vừa crawl và index một nhóm URL lớn.

So sánh trước-sau chỉ cho thấy hai giai đoạn khác nhau. Muốn ước lượng tác động của thay đổi, cần một nhóm đối chứng hoặc thiết kế thời gian phù hợp, đồng thời kiểm tra các yếu tố có thể làm sai lệch kết quả.

### 1.2. Thử nghiệm không phải bảo đảm thứ hạng

Google không công bố một công thức để dự đoán một thay đổi sẽ tăng bao nhiêu vị trí. Kết quả SEO phụ thuộc vào nhiều hệ thống và đối thủ. Thử nghiệm giúp ước lượng tác động trong bối cảnh website, nhóm trang và thời gian cụ thể; không bảo đảm kết quả tương tự ở mọi thị trường hoặc thời điểm.

## 2. Cấu trúc của một giả thuyết có thể kiểm chứng

Một giả thuyết SEO nên có đủ sáu thành phần:

1. **Đối tượng:** trang, nhóm trang, truy vấn, thị trường hoặc người dùng nào được thử nghiệm?
2. **Can thiệp:** thay đổi cụ thể nào sẽ được áp dụng?
3. **Cơ chế:** vì sao thay đổi có thể ảnh hưởng đến hành vi hoặc kết quả tìm kiếm?
4. **Chỉ số chính:** kết quả nào dùng để đánh giá giả thuyết?
5. **Mức thay đổi và thời gian:** cải thiện tối thiểu bao nhiêu mới đáng quan tâm, đo trong khoảng nào?
6. **Điều kiện bảo vệ:** chỉ số nào không được suy giảm và dữ liệu nào phải đáng tin?

### 2.1. Mẫu viết giả thuyết

Có thể dùng cấu trúc:

~~~text
Với [nhóm trang/đối tượng đủ điều kiện],
khi áp dụng [thay đổi cụ thể],
chúng tôi dự đoán [chỉ số chính] sẽ [tăng/giảm]
ít nhất [mức thay đổi có ý nghĩa] trong [khoảng đo],
so với [nhóm đối chứng hoặc baseline],
vì [cơ chế tác động].
Chúng tôi sẽ kiểm tra [guardrails] và chỉ kết luận
khi [điều kiện chất lượng dữ liệu/thống kê] đạt.
~~~

Mẫu này buộc người viết nói rõ thay đổi, kết quả và lý do. Nếu không thể xác định chỉ số hoặc kết quả có thể bác bỏ, ý tưởng chưa đủ cụ thể để trở thành giả thuyết.

### 2.2. Ví dụ giả thuyết tốt

~~~text
Với 40 trang hướng dẫn không có tính mùa vụ,
việc thêm liên kết nội bộ theo ngữ cảnh từ các trang
danh mục có liên quan sẽ làm tăng organic clicks
trên mỗi trang ít nhất 8% trong giai đoạn đo đã
đăng ký trước, so với nhóm trang tương đồng không
thay đổi.

Cơ chế dự kiến là người dùng và crawler có thêm
đường dẫn phù hợp để khám phá nội dung hướng dẫn.

Chỉ số bảo vệ gồm tỷ lệ URL được index, organic
clicks của trang danh mục nguồn và tỷ lệ chuyển đổi
từ organic sessions.
~~~

Đây là ví dụ minh họa. Mức 8%, số trang và khoảng đo phải được xác định từ baseline, độ biến động và giá trị kinh doanh thực tế, không phải ngưỡng chung cho mọi website.

### 2.3. Ví dụ giả thuyết chưa đủ tốt

~~~text
Chúng ta nên cải thiện SEO để traffic tăng.
~~~

Vấn đề:
- Không nêu trang nào được thay đổi.
- Không mô tả thay đổi cụ thể.
- Không có cơ chế dự kiến.
- Không có metric hoặc khoảng đo.
- Không có tiêu chí kết luận.
- Không thể xác định dữ liệu nào sẽ bác bỏ ý tưởng.

Có thể viết lại:

~~~text
Với nhóm trang danh mục có impressions ổn định,
việc viết lại title để thể hiện loại sản phẩm và
lợi ích lựa chọn sẽ làm tăng organic clicks trên
mỗi trang trong giai đoạn thử nghiệm, so với nhóm
trang tương đồng giữ nguyên title, vì title mới
mô tả rõ hơn nội dung và ý định tìm kiếm.
~~~

Sau đó phải bổ sung metric chính, mức cải thiện tối thiểu, khoảng đo và guardrails.

### 2.4. Giả thuyết phải có khả năng bị bác bỏ

Giả thuyết không thể kiểm chứng nếu mọi kết quả đều được diễn giải là thành công.

Ví dụ không kiểm chứng được:
- Nếu clicks tăng, thay đổi có hiệu quả.
- Nếu clicks không tăng, Google chưa cập nhật.
- Nếu clicks giảm, cần chờ thêm vì thay đổi có thể hiệu quả sau này.

Một giả thuyết có thể kiểm chứng cần nêu trước:
- Kết quả nào ủng hộ dự đoán.
- Kết quả nào bác bỏ dự đoán.
- Trường hợp nào không đủ dữ liệu để kết luận.
- Điều kiện nào khiến thử nghiệm không hợp lệ.

### 2.5. Giả thuyết không và giả thuyết đối

Trong kiểm định thống kê, có thể mô tả:

- **Giả thuyết không (H0):** thay đổi không tạo ra khác biệt về chỉ số chính so với nhóm đối chứng.
- **Giả thuyết đối (H1):** thay đổi tạo ra khác biệt theo hướng đã dự đoán.

Ví dụ:
- H0: chênh lệch organic clicks trên mỗi trang giữa treatment và control bằng 0.
- H1: treatment có organic clicks trên mỗi trang cao hơn control.

Nếu câu hỏi cho phép tác động theo cả hai hướng, dùng kiểm định hai phía. Nếu chỉ có một hướng đã được đăng ký trước và có lý do rõ ràng, có thể chọn kiểm định một phía theo kế hoạch thống kê. Không đổi loại kiểm định sau khi đã xem kết quả.

## 3. Từ câu hỏi đến cơ chế tác động

Một giả thuyết tốt giải thích vì sao thay đổi có thể tạo ra kết quả. Cơ chế giúp chọn đúng metric và phân biệt tác động trực tiếp với kết quả xa hơn.

### 3.1. Ví dụ chuỗi tác động

**Thay đổi liên kết nội bộ:**

~~~text
Thêm link theo ngữ cảnh
        |
        v
Tăng đường dẫn khám phá
        |
        v
Crawler và người dùng dễ đến trang hơn
        |
        v
Trang có cơ hội được crawl/index và nhận traffic
        |
        v
Có thể tăng organic clicks hoặc chuyển đổi
~~~

Mỗi bước có thể được đo bằng một chỉ số khác nhau. Số lần crawl tăng không tự động chứng minh thứ hạng tăng; số link nội bộ tăng cũng không bảo đảm clicks tăng.

**Thay đổi title:**

~~~text
Viết lại title rõ hơn
        |
        v
Snippet có thể phù hợp hơn với truy vấn
        |
        v
Người tìm có thể chọn kết quả thường xuyên hơn
        |
        v
CTR và clicks có thể tăng
~~~

Title có thể được Google viết lại. CTR còn phụ thuộc vị trí, loại truy vấn, thiết bị, đối thủ và tính năng SERP. Vì vậy cần kiểm tra cả query mix và vị trí, không quy toàn bộ thay đổi CTR cho title.

### 3.2. Tách metric theo tầng tác động

| Tầng | Câu hỏi | Ví dụ metric |
|---|---|---|
| Triển khai | Thay đổi có được phát hành đúng không? | Tỷ lệ URL có template mới, markup hợp lệ |
| Crawl | Google có thể khám phá và truy cập không? | Crawl requests, fetch success, status code |
| Index | URL có được index như dự kiến không? | Số URL canonical được index, trạng thái Page indexing |
| Search visibility | Trang có xuất hiện nhiều hơn không? | Impressions, query coverage |
| Search engagement | Người tìm có nhấp không? | Clicks, CTR |
| On-site behavior | Người truy cập có sử dụng trang không? | Engaged sessions, scroll, tool usage |
| Business outcome | Tác động có giá trị kinh doanh không? | Leads, orders, revenue, qualified conversions |

Không dùng một metric ở tầng triển khai để thay thế metric ở tầng kinh doanh. Ví dụ, markup hợp lệ là bằng chứng triển khai đúng cú pháp, không phải bằng chứng doanh thu tăng.

## 4. Chọn metric trước khi chạy thử nghiệm

Metric phải gắn với mục tiêu và cơ chế của thay đổi. Chọn quá nhiều metric chính khiến nhóm dễ tìm thấy một kết quả có vẻ tích cực do ngẫu nhiên.

### 4.1. Primary metric

Primary metric là chỉ số chính dùng để trả lời giả thuyết. Nên chọn một metric chính hoặc một số rất ít metric có vai trò được định nghĩa rõ.

Ví dụ:

| Thay đổi | Primary metric có thể phù hợp |
|---|---|
| Viết lại title | Organic clicks trên nhóm URL hoặc CTR trong cohort truy vấn được định nghĩa |
| Thêm internal links | Organic clicks hoặc số URL mục tiêu được crawl/index, tùy giả thuyết |
| Làm mới nội dung | Non-brand clicks hoặc impressions trên nhóm trang |
| Structured data | Impressions/clicks của search appearance liên quan sau khi markup được phát hiện |
| Cải thiện tốc độ | Core Web Vitals/độ trễ tải hoặc tỷ lệ hoàn thành tác vụ, tùy mục tiêu |
| Cải thiện landing page | Organic conversion rate hoặc qualified leads trên organic sessions |

Primary metric phải được chọn trước khi xem kết quả. Nếu đổi metric sau khi thấy dữ liệu, báo cáo phải nêu rõ đó là phân tích khám phá, không phải kết luận xác nhận ban đầu.

### 4.2. Secondary metrics

Secondary metrics giúp hiểu cơ chế hoặc giải thích kết quả.

Ví dụ:
- Impressions.
- CTR.
- Average position.
- Query coverage.
- Non-brand clicks.
- Số URL được index.
- Referral/organic sessions.
- Engagement.
- Conversion rate.
- Revenue per organic session.

Không nên diễn giải một secondary metric tích cực thành thành công nếu primary metric không đạt, trừ khi kế hoạch đã định nghĩa trước trường hợp đó.

### 4.3. Guardrail metrics

Guardrail là chỉ số bảo vệ, giúp phát hiện tác động xấu ngoài mục tiêu chính.

Ví dụ:
- Tỷ lệ chuyển đổi không giảm quá giới hạn chấp nhận.
- Organic clicks của nhóm trang nguồn không giảm mạnh.
- Tỷ lệ URL bị noindex hoặc lỗi crawl không tăng.
- LCP hoặc INP không xấu đi vượt ngưỡng nội bộ.
- Tỷ lệ lỗi JavaScript không tăng.
- Tỷ lệ hoàn tất tác vụ không giảm.
- Doanh thu hoặc lead chất lượng không bị ảnh hưởng tiêu cực.

Guardrail không nhất thiết phải tăng. Nó cần giữ trong giới hạn chấp nhận được.

### 4.4. Data quality metrics

Trước khi đọc kết quả, phải biết dữ liệu thử nghiệm có đáng tin không.

Các chỉ số kiểm tra:
- Số URL được phân vào từng nhóm.
- Tỷ lệ URL thực sự nhận treatment.
- Tỷ lệ URL crawl/index thành công.
- Tỷ lệ event analytics bị thiếu.
- Tỷ lệ pageview hoặc session bị trùng.
- Sample Ratio Mismatch (SRM) nếu phân nhóm ngẫu nhiên.
- Tỷ lệ URL bị loại khỏi phân tích và lý do.
- Mức chênh lệch traffic giữa hai nhóm trước khi thử nghiệm.

Nếu dữ liệu chất lượng kém, không thể kết luận tác động từ các metric kết quả.

## 5. Hiểu các chỉ số Search Console trước khi dùng làm metric

Performance report trong Search Console thường cung cấp clicks, impressions, CTR và average position. Mỗi chỉ số có cách tính và giới hạn riêng.

### 5.1. Clicks

Clicks là số lần người dùng nhấp vào kết quả dẫn đến property. Đây là chỉ số gần với lượng truy cập từ kết quả tìm kiếm, nhưng không đồng nghĩa với sessions trong analytics.

Một click có thể không tạo ra session được ghi nhận nếu:
- Trang không tải hoàn tất.
- Analytics không chạy.
- Người dùng từ chối consent.
- Trình duyệt chặn script.
- Cách ghi nhận session khác với cách Search Console ghi click.

### 5.2. Impressions

Impressions đo số lần kết quả của property được hiển thị theo quy tắc của loại kết quả tìm kiếm. Cách tính có thể khác giữa Web Search, Image, Video, News hoặc Discover.

Khi so sánh, giữ cùng Search type và hiểu định nghĩa impression của loại kết quả đang đo.

### 5.3. CTR

Công thức:

~~~text
CTR = Clicks / Impressions x 100%
~~~

CTR có thể tăng vì:
- Title/snippet phù hợp hơn.
- Vị trí tốt hơn.
- Query mix thay đổi.
- SERP thay đổi.
- Đối thủ mất hiển thị.

CTR có thể giảm dù title tốt hơn nếu impressions tăng mạnh ở truy vấn rộng hoặc vị trí trung bình giảm. Vì vậy nên phân tích theo trang, truy vấn, thiết bị và quốc gia khi dữ liệu cho phép.

### 5.4. Average position

Average position là vị trí trung bình theo cách Google tổng hợp các lần hiển thị. Không nên xem nó như một thứ hạng cố định của một từ khóa.

Chỉ số này có thể thay đổi khi:
- Query mix thay đổi.
- Thiết bị hoặc quốc gia thay đổi.
- Nhiều URL cùng property xuất hiện.
- SERP có nhiều loại tính năng.
- Google chọn canonical khác.
- Một nhóm truy vấn mới bắt đầu tạo impressions.

Không kết luận title mới làm ranking tăng chỉ vì average position tốt lên trong một giai đoạn ngắn.

### 5.5. Query data không đầy đủ

Search Console ẩn một số truy vấn hiếm hoặc nhạy cảm để bảo vệ quyền riêng tư. Các truy vấn ẩn thường vẫn được tính trong chart totals nhưng không xuất hiện trong bảng query; khi lọc theo query, phần dữ liệu ẩn có thể bị loại khỏi kết quả lọc.

Bảng cũng có giới hạn số dòng. Vì vậy:
- Tổng chart có thể lớn hơn tổng các dòng query.
- Các bộ lọc include/exclude query có thể không cộng lại bằng tổng chưa lọc.
- Không xem danh sách query hiển thị là toàn bộ truy vấn.
- Không dùng dữ liệu query thiếu để kết luận không có nhu cầu tìm kiếm.

Giao diện báo cáo có thể chỉ hiển thị tối đa 1.000 dòng trong bảng. Với website lớn, dữ liệu export hoặc API cũng cần được hiểu theo giới hạn và cách xử lý riêng; không mặc định bảng đang xem là toàn bộ dữ liệu.

### 5.6. Canonical aggregation và grouping

Performance report thường gán dữ liệu page cho URL canonical Google chọn. Click vào một URL duplicate có thể được ghi nhận cho canonical URL thay vì URL người dùng thực sự mở.

Cần phân biệt:
- Biểu đồ được tổng hợp theo property, kể cả khi chọn dimension Pages.
- Bảng có thể được nhóm theo page; khi đó dữ liệu được phân bổ theo URL canonical.
- Query và page dimension có thể làm thay đổi cách đọc tổng số.
- Dữ liệu của các biến thể URL có thể được hợp nhất.

Khi thử nghiệm theo nhóm URL, kiểm tra Google-selected canonical để tránh gán dữ liệu cho sai nhóm.

### 5.7. Data freshness và timezone

Dữ liệu mới nhất có thể là preliminary và được điều chỉnh sau đó. Search Console thường có độ trễ xử lý; dữ liệu thường xuất hiện sau khoảng 2–3 ngày, nhưng thời điểm có thể thay đổi.

Daily data trong Performance report được gắn theo múi giờ Pacific Time, không nhất thiết trùng múi giờ vận hành tại Việt Nam. Khi ghép với analytics, CRM hoặc log theo giờ Việt Nam, cần chuẩn hóa timezone và ngày.

Không so sánh một giai đoạn đã hoàn tất với một giai đoạn còn preliminary.

## 6. Chọn loại thử nghiệm phù hợp với câu hỏi

Không phải mọi A/B test đều đo tác động SEO.

### 6.1. SEO page-group experiment

Phân một nhóm URL vào treatment và nhóm URL tương đồng vào control. Treatment nhận thay đổi SEO; control giữ nguyên trong thời gian đo.

Phù hợp với:
- Title và meta description.
- Nội dung hoặc cấu trúc heading.
- Internal links.
- Breadcrumbs.
- Structured data.
- Template danh mục hoặc sản phẩm.
- Thay đổi kỹ thuật áp dụng cho một nhóm trang.

Đây là thiết kế thường phù hợp hơn khi câu hỏi là thay đổi có ảnh hưởng đến organic visibility hoặc indexing không.

### 6.2. User-level UX A/B test

Người dùng được chia ngẫu nhiên để xem hai trải nghiệm khác nhau, thường trên cùng URL.

Phù hợp với:
- Vị trí nút CTA.
- Bố cục form.
- Nội dung nút.
- Cách trình bày bảng giá.
- Luồng đặt hàng.
- Cách hiển thị bộ lọc.

Loại thử nghiệm này thường đo conversion, click, completion hoặc engagement. Nếu cả hai phiên bản nằm trên cùng URL, Search Console thường không thể tách organic clicks theo biến thể người dùng; cần dùng analytics event để ghi nhận exposure và outcome.

Không dùng kết quả UX A/B test để khẳng định biến thể đã làm tăng thứ hạng Google nếu thử nghiệm không đo được sự thay đổi trong crawl/index/search visibility.

### 6.3. Before-after test

Đo cùng một nhóm trang trước và sau thay đổi.

Ưu điểm:
- Dễ triển khai khi không thể giữ control.
- Phù hợp với thay đổi nhỏ hoặc một số ít URL.
- Có thể dùng khi cần đánh giá triển khai structured data theo hướng dẫn Google.

Hạn chế:
- Dễ bị ảnh hưởng bởi mùa vụ, cập nhật Google, đối thủ và thay đổi nhu cầu.
- Không phân biệt chắc chắn tác động của thay đổi với xu hướng tự nhiên.

Nếu có thể, bổ sung nhóm đối chứng tương đồng.

### 6.4. Matched-control experiment

Ghép từng trang treatment với trang control có đặc điểm gần nhau:
- Cùng loại trang.
- Mức impressions/clicks baseline tương đương.
- Xu hướng trước thử nghiệm tương tự.
- Chủ đề và intent tương tự.
- Cùng thị trường/thiết bị chính.
- Tình trạng index/canonical tương đương.

Sau đó phân treatment ngẫu nhiên trong các cặp hoặc nhóm đã ghép. Cách này giảm chênh lệch nền nhưng không bảo đảm loại bỏ mọi yếu tố gây nhiễu.

### 6.5. Staggered rollout hoặc interrupted time series

Khi không có đủ trang để giữ control:
- Triển khai theo từng đợt.
- Ghi thời điểm chính xác mỗi nhóm nhận thay đổi.
- So sánh xu hướng trước/sau theo chuỗi thời gian.
- Dùng nhóm chưa triển khai làm control tạm thời nếu phù hợp.

Thiết kế này hữu ích khi thay đổi lớn hoặc áp dụng toàn website, nhưng cần thận trọng khi diễn giải nhân quả.

## 7. Thiết kế treatment và control

### 7.1. Xác định population

Population là tập trang đủ điều kiện để thử nghiệm.

Ví dụ:
- Trang danh mục sản phẩm đang index.
- Trang có impressions trong baseline.
- Trang không bị thay đổi nội dung khác trong giai đoạn gần đây.
- Trang không thuộc chiến dịch mùa vụ.
- Trang có canonical tự tham chiếu.
- Trang trả 200 và không noindex.

Nêu rõ tiêu chí đưa vào và loại ra trước khi chia nhóm. Không loại trang sau khi nhìn thấy kết quả chỉ vì nó làm kết quả kém đẹp.

### 7.2. Chọn đơn vị phân nhóm

Đơn vị có thể là:
- URL.
- Cụm URL cùng chủ đề.
- Danh mục.
- Template.
- Người dùng.
- Session.

Đối với thay đổi ảnh hưởng crawl, index hoặc thứ hạng, thường cần phân nhóm ở cấp trang hoặc cụm trang. Nếu các URL liên kết chặt chẽ hoặc dùng chung template, có thể cần randomize theo cluster để tránh lan tác động giữa treatment và control.

### 7.3. Randomization

Nếu có đủ trang:
1. Xác định population.
2. Chia nhóm theo loại trang hoặc mức traffic.
3. Randomize trong từng nhóm.
4. Lưu danh sách URL và assignment.
5. Không đổi nhóm trong khi thử nghiệm, trừ khi có quy tắc đã đăng ký trước.

Randomization giúp giảm việc người vận hành vô tình chọn trang tốt hơn vào treatment.

### 7.4. Matching khi không thể randomize hoàn toàn

Nếu phải chọn cặp tương đồng:
- So sánh baseline cùng độ dài.
- So sánh xu hướng theo tuần.
- So sánh impressions/clicks và query mix.
- So sánh thị trường và thiết bị.
- So sánh tuổi URL và trạng thái index.
- Ghi rõ khác biệt còn lại giữa hai nhóm.

Matching giúp tăng độ tương đồng nhưng không tương đương hoàn toàn với randomization.

### 7.5. Tránh contamination

Contamination xảy ra khi nhóm control bị ảnh hưởng bởi thay đổi dành cho treatment.

Ví dụ:
- Thêm link từ mọi trang danh mục đến bài hướng dẫn, nhưng bài hướng dẫn treatment và control nằm cùng một cụm.
- Cập nhật template chung khiến control cũng nhận title hoặc structured data mới.
- Chạy chiến dịch PR trỏ link đến cả hai nhóm.
- Một URL trong control canonical về URL treatment.
- Một thay đổi site-wide tác động đến toàn bộ nhóm.

Cần xác định đường lan truyền trước khi chọn đơn vị phân nhóm.

## 8. Baseline, MDE, cỡ mẫu và thời gian đo

### 8.1. Baseline là gì?

Baseline là dữ liệu trước khi thay đổi, dùng để hiểu mức nền và độ biến động của metric.

Nên thu thập:
- Clicks và impressions.
- CTR và average position.
- Organic sessions và conversions.
- Số URL indexable/indexed.
- Crawl requests hoặc status code nếu liên quan.
- Device, country và query mix.
- Các thay đổi đã diễn ra trong giai đoạn nền.

Chọn baseline đủ dài để thấy xu hướng và mùa vụ phù hợp. Google khuyến nghị với phép đo structured data trước-sau nên chọn trang có dữ liệu Search Console trong vài tháng, tránh trang chịu ảnh hưởng thời điểm trong năm hoặc nội dung thay đổi liên tục.

### 8.2. Minimum Detectable Effect (MDE)

MDE (minimum detectable effect) là mức tác động nhỏ nhất mà thiết kế thử nghiệm có khả năng phát hiện ở mức alpha và statistical power đã chọn. Doanh nghiệp cần xác định trước mức cải thiện nhỏ nhất có ý nghĩa thực tế; từ đó tính cỡ mẫu và thời gian để thử nghiệm có khả năng phát hiện mức tác động đó.

Ví dụ:
- CTR tăng ít nhất 0,5 điểm phần trăm.
- Organic clicks tăng ít nhất 8%.
- Organic conversion rate tăng ít nhất 3%.
- Số URL mục tiêu được index tăng thêm 10 URL trong nhóm đủ điều kiện.

MDE cần xuất phát từ giá trị kinh doanh, chi phí triển khai và độ biến động baseline. Nếu mức cải thiện nhỏ không đủ bù chi phí, không cần thiết kế thử nghiệm để phát hiện một khác biệt cực nhỏ. Nếu lượng traffic hoặc số URL không đủ để phát hiện MDE đã chọn, kết quả có thể không kết luận được; không nên hạ ngưỡng sau khi xem dữ liệu chỉ để tạo kết quả tích cực.

### 8.3. Cỡ mẫu

Cỡ mẫu phụ thuộc:
- Mức baseline của metric.
- Độ biến động giữa các trang hoặc người dùng.
- MDE.
- Mức sai lầm loại I (alpha) đã chọn.
- Statistical power mong muốn.
- Cấu trúc cluster và mức tương quan giữa các quan sát.

Không có một số URL tối thiểu đúng cho mọi thử nghiệm SEO. 10 trang có traffic lớn và ổn định có thể cung cấp thông tin khác với 100 trang rất ít impressions. Cần dùng dữ liệu lịch sử và phương pháp tính power phù hợp với loại metric.

Các mức alpha 5% và power 80% thường được dùng làm quy ước trong nhiều thử nghiệm, nhưng không phải tiêu chuẩn bắt buộc cho mọi bài toán. Hãy chọn trước và giải thích vì sao phù hợp.

### 8.4. Mức độ biến động và phân phối

Clicks, impressions và conversions thường có phân phối lệch:
- Một số trang nhận phần lớn traffic.
- Nhiều trang có giá trị thấp hoặc bằng 0.
- Traffic có thể tăng đột biến do một truy vấn hoặc tin tức.
- Dữ liệu theo ngày của cùng URL có tương quan với nhau.

Không coi mỗi ngày của cùng một URL là một quan sát độc lập. Khi randomize theo page, phân tích cần tính đến đơn vị page hoặc cluster; không phóng đại cỡ mẫu bằng cách xem mỗi impression như một đơn vị thử nghiệm độc lập.

### 8.5. Thời gian thử nghiệm

Thời gian cần thiết phụ thuộc:
- Tần suất crawl và index.
- Loại thay đổi.
- Số trang và lượng impressions.
- Độ biến động theo tuần/tháng.
- Mùa vụ.
- Thời gian để metric kinh doanh phát sinh.

Đối với thay đổi có thể ảnh hưởng cách Google hiểu trang, cần đủ thời gian để Google crawl và xử lý. Google hướng dẫn phép đo structured data theo cách before-after trong vài tháng; đây là hướng dẫn cho bối cảnh đó, không phải một mốc bắt buộc cho mọi SEO test.

Không dừng thử nghiệm chỉ vì một ngày có kết quả đẹp. Xác định thời gian hoặc quy tắc dừng trước khi bắt đầu.

## 9. Kiểm soát yếu tố gây nhiễu

Một yếu tố gây nhiễu ảnh hưởng đến cả thay đổi và kết quả, làm cho tác động quan sát được không còn phản ánh riêng treatment.

| Yếu tố | Ví dụ | Cách kiểm soát |
|---|---|---|
| Mùa vụ | Sản phẩm tăng nhu cầu vào dịp Tết | Chọn nhóm không mùa vụ hoặc dùng cùng giai đoạn cho control |
| Google updates | Core update trong thời gian thử nghiệm | Ghi mốc cập nhật, theo dõi cả treatment/control và tránh kết luận vội |
| Đối thủ | Đối thủ giảm giá hoặc đóng trang | Theo dõi SERP và ghi nhận thay đổi cạnh tranh |
| Nhu cầu tìm kiếm | Truy vấn tăng do tin tức | Theo dõi impressions, query mix và xu hướng thị trường |
| Khuyến mãi | Chỉ treatment được giảm giá | Giữ điều kiện tương đương hoặc ghi rõ confounder |
| Thay đổi kỹ thuật | Template hoặc robots được sửa toàn site | Khóa thay đổi ngoài kế hoạch hoặc triển khai đồng đều |
| Crawl/index delay | Google chưa crawl lại treatment | Theo dõi Last crawl và trạng thái index trước khi đo outcome |
| Query mix | Treatment bắt đầu nhận query rộng hơn | Phân tích theo cohort truy vấn, không chỉ CTR tổng |
| Device/country | Traffic mobile tăng mạnh | Phân tầng hoặc giữ cùng cơ cấu phân tích |
| Cannibalization | Treatment lấy clicks từ URL khác trên site | Đo cả nhóm URL liên quan và property-level outcomes |
| Tracking | Event analytics chỉ hoạt động ở treatment | Kiểm tra data quality và instrumentation trước khi kết luận |

### 9.1. Google Search updates

Nếu một cập nhật hệ thống diễn ra giữa thử nghiệm:
- Ghi ngày bắt đầu và kết thúc theo thông tin công khai.
- Xem treatment và control có biến động cùng hướng không.
- Kiểm tra các nhóm chủ đề hoặc loại trang bị ảnh hưởng.
- Không loại dữ liệu sau khi xem kết quả chỉ vì nó bất lợi.
- Có thể kéo dài hoặc lặp lại thử nghiệm nếu kế hoạch và dữ liệu cho phép.

Nếu cả treatment và control đều tăng tương tự, thay đổi SEO có thể không giải thích phần tăng đó.

### 9.2. Cannibalization

Một thay đổi có thể làm trang treatment tăng clicks nhưng lấy clicks từ một trang khác cùng website. Nếu chỉ đo URL treatment, kết quả có vẻ tích cực dù tổng traffic không đổi.

Vì vậy:
- Đo URL treatment.
- Đo URL control.
- Đo các URL cùng cluster có khả năng cạnh tranh.
- Đo property-level hoặc topic-level outcome khi phù hợp.

### 9.3. Không thay đổi định nghĩa metric giữa thử nghiệm

Nếu đầu kỳ tính organic sessions theo một quy tắc nhưng cuối kỳ đổi channel grouping hoặc attribution, kết quả sẽ không còn so sánh trực tiếp.

Hãy ghi:
- Công thức metric.
- Nguồn dữ liệu.
- Filter và dimension.
- Timezone.
- Attribution window.
- Quy tắc loại bot hoặc traffic nội bộ.
- Phiên bản tracking.

## 10. Thống kê và cách diễn giải kết quả

### 10.1. Statistical significance không đồng nghĩa với giá trị kinh doanh

Một khác biệt nhỏ có thể có ý nghĩa thống kê khi sample rất lớn nhưng không đáng chi phí triển khai. Ngược lại, một mức tăng lớn có thể chưa đạt ý nghĩa thống kê khi sample quá nhỏ.

Cần xem:
- Effect size: tác động ước lượng lớn bao nhiêu?
- Confidence interval: phạm vi bất định của tác động?
- Statistical significance: dữ liệu có đủ bằng chứng chống lại H0 theo ngưỡng đã chọn?
- Practical significance: tác động có đáng giá về kinh doanh không?

Không chỉ báo cáo một p-value.

### 10.2. Confidence interval

Khoảng tin cậy giúp thể hiện độ bất định quanh tác động ước lượng.

Ví dụ:
- Tác động ước lượng: +8%.
- Khoảng tin cậy 95%: từ +2% đến +14%.

Trong điều kiện giả định của mô hình, kết quả này cung cấp bằng chứng về hướng tăng, nhưng khoảng tác động còn rộng.

Nếu khoảng tin cậy là từ -4% đến +12%, dữ liệu chưa phân biệt được tác động giảm nhẹ với tăng đáng kể. Không nên tuyên bố “không có tác động”; kết quả có thể chưa đủ chính xác.

### 10.3. P-value

P-value là xác suất quan sát kết quả hiện tại hoặc cực đoan hơn, giả sử giả thuyết không và các giả định của phép kiểm định là đúng. Nó không phải xác suất giả thuyết không đúng, cũng không phải xác suất kết quả sẽ lặp lại.

Không diễn giải:
- p = 0,04 nghĩa là có 96% khả năng thay đổi thành công.
- p = 0,08 nghĩa là thay đổi không có tác động.
- p nhỏ nghĩa là tác động có giá trị kinh doanh lớn.

### 10.4. Multiple comparisons

Nếu thử 20 title, 15 loại schema và 10 nhóm trang rồi chỉ báo cáo metric có kết quả đẹp, xác suất tìm được một kết quả dương tính giả tăng lên.

Cách hạn chế:
- Đăng ký trước primary metric.
- Giới hạn số giả thuyết chính.
- Xác định cách điều chỉnh multiple testing khi cần.
- Ghi rõ phân tích nào là exploratory.
- Lặp lại kết quả quan trọng ở một nhóm dữ liệu mới khi khả thi.

### 10.5. Peeking và dừng sớm

Không nên kiểm tra p-value mỗi ngày rồi dừng ngay khi đạt ngưỡng mong muốn nếu kế hoạch không cho phép sequential testing.

Việc xem kết quả liên tục và chọn thời điểm có lợi có thể làm tăng false positive.

Hãy:
- Đặt thời gian và quy tắc dừng trước.
- Có thể theo dõi guardrails và lỗi triển khai trong quá trình chạy.
- Chỉ dừng sớm vì lý do an toàn, lỗi dữ liệu hoặc quy tắc sequential đã được thiết kế.
- Không dừng vì một ngày traffic tăng đột biến.

### 10.6. Sample Ratio Mismatch (SRM)

Trong thử nghiệm phân nhóm ngẫu nhiên, SRM xảy ra khi tỷ lệ đơn vị được phân vào các nhóm thực tế khác đáng kể với tỷ lệ phân nhóm đã định trước. Đơn vị cần kiểm tra là đơn vị randomization đã chọn, chẳng hạn URL/cluster trong SEO page-group test hoặc người dùng trong UX A/B test; không tự động dùng số impressions thay cho số đơn vị được phân nhóm.

Ví dụ:
- Kế hoạch: 50% treatment, 50% control.
- Thực tế: 70% treatment, 30% control.

Nguyên nhân có thể:
- Lỗi phân nhóm.
- Một nhóm không được ghi nhận event.
- Điều kiện eligibility khác nhau.
- Redirect hoặc cookie làm mất assignment.
- Bot hoặc traffic bị lọc không đồng đều.

Nếu có SRM chưa giải thích được, kết quả thử nghiệm không đáng tin. Cần kiểm tra randomization và tracking trước khi diễn giải outcome.

## 11. Thiết kế thử nghiệm SEO không vi phạm chính sách Google

Google có hướng dẫn riêng về thử nghiệm website nhằm giảm tác động không mong muốn đến Search. Hướng dẫn này không dạy cách thiết kế thống kê hay tính cỡ mẫu; nó tập trung vào cách triển khai biến thể an toàn đối với tìm kiếm.

### 11.1. Không cloaking

Không cung cấp một phiên bản cho Googlebot và một phiên bản khác cho người dùng với mục đích thao túng thứ hạng hoặc đánh lừa người tìm.

Nếu dùng cookie để phân phối thử nghiệm, lưu ý Googlebot thường không hỗ trợ cookie và có thể chỉ thấy phiên bản mặc định dành cho trình duyệt không chấp nhận cookie.

### 11.2. Dùng canonical cho URL biến thể gần trùng

Nếu thử nghiệm tạo nhiều URL gần giống nhau:
- Có thể dùng rel=canonical trên các URL biến thể để chỉ URL gốc là phiên bản ưu tiên.
- Google khuyến nghị cách này phù hợp hơn noindex trong tình huống các URL chỉ là biến thể thử nghiệm gần trùng.
- Không dùng canonical nếu các trang thực sự khác biệt và cần được index độc lập.
- Sau khi thử nghiệm, xóa URL và markup thử nghiệm không còn cần thiết.

### 11.3. Dùng redirect tạm thời

Nếu URL gốc chuyển hướng người dùng sang URL biến thể trong thời gian thử nghiệm, Google khuyến nghị dùng 302 temporary redirect thay vì 301 permanent redirect.

302 báo hiệu chuyển hướng tạm thời trong thời gian test. Sau khi kết thúc, bỏ redirect thử nghiệm và đưa URL gốc về trạng thái dự kiến.

### 11.4. Chỉ chạy thử nghiệm trong thời gian cần thiết

- Không giữ các URL biến thể lâu hơn nhu cầu thử nghiệm.
- Khi kết thúc, triển khai phiên bản được chọn.
- Gỡ script, redirect, URL thay thế và markup chỉ dùng cho thử nghiệm.
- Kiểm tra canonical, sitemap và internal links sau cleanup.
- Theo dõi crawl/index sau khi triển khai phiên bản cuối.

### 11.5. Đừng dùng noindex như biện pháp mặc định cho URL test

Với các URL biến thể gần trùng, Google hướng dẫn dùng canonical về URL gốc phù hợp với ý định gom các biến thể về trang đại diện. Dùng noindex có thể khiến kết quả khác với mục tiêu dự kiến.

Nếu URL test là một trang độc lập không trùng lặp, cần xác định chính sách index phù hợp thay vì áp dụng máy móc.

### 11.6. Khi nào thử nghiệm không cần thay URL?

Một số thay đổi UX có thể được thực hiện trên cùng URL bằng JavaScript. Khi đó:
- Search Console không tách được traffic theo từng biến thể người dùng trên cùng URL.
- Analytics cần ghi nhận exposure và outcome của từng variant.
- Không được phân phối nội dung cho Googlebot theo cách khác với người dùng nhằm thao túng.
- Kết quả đo chủ yếu là hành vi người dùng, không tự động chứng minh tác động xếp hạng.

## 12. Quy trình thực hiện một thử nghiệm SEO

### Bước 1: Mô tả vấn đề

Viết câu hỏi cụ thể, ví dụ:
“Các trang hướng dẫn có impressions nhưng organic clicks thấp; title hiện tại chưa thể hiện rõ lợi ích hoặc phạm vi nội dung.”

Không bắt đầu bằng giải pháp. Trước hết phải mô tả hiện tượng và phạm vi.

### Bước 2: Xem baseline

Thu thập:
- URL và loại trang.
- Clicks, impressions, CTR, average position.
- Query mix và branded/non-branded nếu phù hợp.
- Device và country.
- Index/canonical status.
- Organic sessions và conversions.
- Các thay đổi website trong giai đoạn nền.

### Bước 3: Viết giả thuyết

Nêu:
- Treatment.
- Control.
- Primary metric.
- MDE.
- Thời gian.
- Guardrails.
- Cơ chế dự kiến.
- Điều kiện bác bỏ hoặc không đủ dữ liệu.

### Bước 4: Chọn mẫu và chia nhóm

- Xác định population.
- Loại trang không đủ điều kiện theo quy tắc đã ghi.
- Ghép hoặc phân tầng theo baseline.
- Randomize nếu khả thi.
- Lưu danh sách assignment.

### Bước 5: Kiểm tra triển khai

Trước khi bắt đầu:
- Xác nhận đúng trang treatment nhận thay đổi.
- Xác nhận control không bị ảnh hưởng.
- Kiểm tra canonical, robots, noindex và status code.
- Kiểm tra analytics hoặc logging.
- Kiểm tra URL Inspection với trang mẫu.
- Kiểm tra nội dung không khác nhau theo bot/user.

### Bước 6: Đăng ký kế hoạch đo

Lưu:
- Ngày bắt đầu.
- Ngày kết thúc dự kiến.
- Metric chính và công thức.
- Metric phụ và guardrails.
- Phương pháp thống kê.
- Quy tắc dừng.
- Các sự kiện cần ghi nhận.
- Người chịu trách nhiệm.

### Bước 7: Chạy thử nghiệm

- Giữ treatment và control ổn định.
- Theo dõi lỗi kỹ thuật và guardrails.
- Không thêm thay đổi khác vào riêng một nhóm.
- Ghi nhận Google crawl/index khi thay đổi có liên quan.
- Không dừng sớm chỉ vì kết quả tạm thời thuận lợi.

### Bước 8: Kiểm tra chất lượng dữ liệu

- Có đủ số trang và thời gian đo không?
- Có SRM không?
- Có trang nào chưa nhận treatment không?
- Có trang nào bị noindex, redirect hoặc canonical sai không?
- Có mất dữ liệu analytics không?
- Có thay đổi lớn ngoài kế hoạch không?
- Dữ liệu Search Console đã hoàn chỉnh chưa?

### Bước 9: Phân tích

- Tính primary metric cho treatment và control.
- So sánh baseline và post-period.
- Tính effect size.
- Tính confidence interval hoặc kiểm định phù hợp.
- Đọc secondary metrics và guardrails.
- Kiểm tra phân khúc query/device/country khi đã định trước.
- Ghi các yếu tố gây nhiễu.

### Bước 10: Ra quyết định

Chọn một trong các kết luận:
- Triển khai rộng hơn.
- Giữ nguyên và chạy thêm thử nghiệm.
- Điều chỉnh giả thuyết hoặc thiết kế thử nghiệm mới.
- Không triển khai vì tác động âm hoặc guardrail bị vi phạm.
- Chưa đủ bằng chứng để kết luận.
- Thử nghiệm không hợp lệ do lỗi dữ liệu hoặc phân nhóm.

### Bước 11: Cleanup và theo dõi

- Bỏ redirect hoặc URL biến thể không còn dùng.
- Xóa script và markup thử nghiệm.
- Kiểm tra canonical và sitemap.
- Triển khai phiên bản đã chọn.
- Theo dõi Google crawl/index và Performance sau rollout.
- Lưu báo cáo và bài học để các thử nghiệm sau có thể tái sử dụng.

## 13. Phân tích kết quả bằng Difference-in-Differences

Khi có treatment và control, có thể dùng difference-in-differences (DiD) để so sánh mức thay đổi của hai nhóm.

Công thức:

~~~text
DiD = (Treatment_after - Treatment_before)
    - (Control_after - Control_before)
~~~

Ý tưởng:
- Treatment cho biết nhóm nhận thay đổi biến động bao nhiêu.
- Control cho biết xu hướng nền trong cùng khoảng thời gian.
- Hiệu số giữa hai mức biến động ước lượng phần thay đổi thêm gắn với treatment.

### 13.1. Ví dụ số liệu

Giả sử thử nghiệm cập nhật title cho 30 trang danh mục và giữ 30 trang tương đồng làm control.

Metric chính: organic clicks trung bình trên mỗi trang trong mỗi chu kỳ 28 ngày.

| Nhóm | Baseline | Sau thử nghiệm | Thay đổi |
|---|---:|---:|---:|
| Treatment | 120 | 150 | +30 |
| Control | 110 | 121 | +11 |

Tính:

~~~text
DiD = (150 - 120) - (121 - 110)
    = 30 - 11
    = 19 clicks/trang/28 ngày
~~~

Ước lượng point estimate là treatment tăng thêm 19 clicks mỗi trang trong chu kỳ 28 ngày so với xu hướng control. Với 30 trang treatment, mức tăng thêm ước tính là:

~~~text
19 x 30 = 570 clicks trong chu kỳ 28 ngày
~~~

Đây chỉ là ước lượng minh họa. Trước khi kết luận cần kiểm tra:
- Xu hướng baseline của hai nhóm có tương đồng không?
- Có thay đổi ngoài kế hoạch không?
- Treatment đã được Google crawl và xử lý chưa?
- Query mix có thay đổi đáng kể không?
- Có cannibalization từ trang khác không?
- Khoảng tin cậy có đủ hẹp không?
- Guardrails có bị vi phạm không?

DiD dựa trên giả định xu hướng của hai nhóm sẽ tương đồng nếu không có treatment. Nếu giả định này không hợp lý, ước lượng có thể sai lệch. Matching và đồ thị xu hướng trước thử nghiệm giúp đánh giá giả định nhưng không chứng minh tuyệt đối.

### 13.2. Không chỉ nhìn phần trăm tăng

Nếu treatment tăng 25% và control tăng 10%, chênh lệch tốc độ tăng là 15 điểm phần trăm. Tuy nhiên, khi tính DiD trên số clicks, phải dùng giá trị tuyệt đối cùng đơn vị và cùng mẫu số như bảng trên. Đừng trộn tỷ lệ phần trăm với số clicks trong cùng phép tính.

## 14. Cách diễn giải bốn loại kết quả

### 14.1. Tích cực và đáng triển khai

Điều kiện có thể gồm:
- Primary metric tăng theo hướng dự đoán.
- Effect size đạt mức có ý nghĩa thực tế.
- Confidence interval hỗ trợ kết luận theo tiêu chí đã đăng ký.
- Guardrails không vượt giới hạn.
- Data quality đạt.
- Không có confounder lớn chưa giải thích.

Hành động:
- Rollout theo từng đợt.
- Theo dõi nhóm trang sau rollout.
- Kiểm tra tác động có duy trì hay không.
- Ghi rõ phạm vi mà kết quả có thể áp dụng.

### 14.2. Tiêu cực

Nếu primary metric giảm có ý nghĩa hoặc guardrail bị vi phạm:
- Không rollout toàn bộ.
- Kiểm tra triển khai và data quality.
- Xác định tác động tập trung ở nhóm nào.
- Có thể rollback nếu rủi ro vượt ngưỡng.
- Ghi nhận kết quả để tránh lặp lại cùng giả định sai.

### 14.3. Không đủ bằng chứng

Nếu confidence interval còn rộng hoặc sample chưa đủ:
- Không tuyên bố thành công.
- Không tuyên bố không có tác động.
- Có thể thu thập thêm dữ liệu theo kế hoạch.
- Xem xét tăng sample hoặc chọn metric ít biến động hơn trong thử nghiệm mới.
- Không thay đổi MDE sau khi đã xem kết quả chỉ để làm thử nghiệm có vẻ đạt.

### 14.4. Thử nghiệm không hợp lệ

Ví dụ:
- SRM chưa giải thích.
- Control nhận treatment.
- Tracking thiếu ở một nhóm.
- URL treatment bị noindex ngoài ý muốn.
- Canonical gộp dữ liệu sang URL khác.
- Thay đổi ngoài kế hoạch chỉ tác động một nhóm.
- Dữ liệu Search Console còn preliminary hoặc sai timezone.

Khi đó không diễn giải outcome như một thử nghiệm hợp lệ. Sửa lỗi thiết kế và chạy lại nếu giá trị kinh doanh đủ lớn.

## 15. Báo cáo thử nghiệm SEO

Báo cáo nên giúp người đọc hiểu câu hỏi, phương pháp, dữ liệu, kết quả và giới hạn mà không cần tham gia cuộc họp ban đầu.

### 15.1. Cấu trúc báo cáo

| Phần | Nội dung |
|---|---|
| Tên thử nghiệm | Thay đổi và nhóm trang |
| Vấn đề | Hiện tượng dẫn đến thử nghiệm |
| Giả thuyết | Dự đoán có thể bác bỏ |
| Cơ chế | Vì sao thay đổi có thể tác động |
| Population | URL/đối tượng đủ điều kiện |
| Treatment/control | Cách phân nhóm và assignment |
| Baseline | Metric trước thay đổi |
| Primary metric | Chỉ số chính và công thức |
| Secondary metrics | Chỉ số giải thích |
| Guardrails | Giới hạn chấp nhận |
| MDE/sample size | Mức hiệu quả tối thiểu và cơ sở cỡ mẫu |
| Thời gian | Baseline, rollout, post-period |
| Data quality | SRM, tracking, crawl/index |
| Kết quả | Effect size, interval, metric và phân khúc |
| Confounders | Các thay đổi ngoài kế hoạch |
| Kết luận | Positive/negative/inconclusive/invalid |
| Quyết định | Rollout, rollback, retest hoặc dừng |
| Owner | Người chịu trách nhiệm |
| Hạn chế | Điều chưa thể kết luận |

### 15.2. Mẫu báo cáo ngắn

~~~text
Tên: Internal links cho trang hướng dẫn

Vấn đề:
Các trang hướng dẫn quan trọng có ít organic clicks
và ít internal links từ danh mục liên quan.

Giả thuyết:
Thêm link theo ngữ cảnh từ trang danh mục sẽ tăng
organic clicks trên mỗi trang hướng dẫn so với control.

Population:
60 trang hướng dẫn đủ điều kiện.

Thiết kế:
30 treatment, 30 control; phân nhóm trong các
strata theo loại trang và baseline clicks.

Primary metric:
Organic clicks trung bình trên mỗi URL trong 28 ngày.

Guardrails:
Indexability, organic clicks của trang danh mục nguồn,
conversion rate và lỗi template.

Kết quả:
[Điền effect size, confidence interval, data quality]

Kết luận:
[Positive / Negative / Inconclusive / Invalid]

Quyết định:
[Rollout / Retest / Rollback / No change]
~~~

### 15.3. Báo cáo cả kết quả không như kỳ vọng

Một thử nghiệm không tăng traffic vẫn có giá trị nếu:
- Giả thuyết được kiểm tra đúng.
- Dữ liệu đủ tin cậy.
- Giới hạn được mô tả.
- Nhóm học được điều gì không nên tiếp tục đầu tư.
- Kết quả được lưu để tránh lặp lại cùng thử nghiệm.

Không chỉ lưu các case thành công. Một kho thử nghiệm chỉ có kết quả tích cực sẽ dễ tạo thiên lệch lựa chọn.

## 16. Ví dụ thiết kế ba thử nghiệm SEO

### 16.1. Thử nghiệm title cho trang danh mục

**Vấn đề:** một số trang có impressions nhưng CTR thấp.

**Giả thuyết:** title mô tả rõ loại sản phẩm và lợi ích lựa chọn sẽ cải thiện organic clicks so với title chung chung.

**Treatment:** viết lại title cho nhóm trang được chọn.

**Control:** giữ nguyên title trong cùng giai đoạn.

**Primary metric:** organic clicks trên mỗi trang trong giai đoạn đo.

**Secondary metrics:** impressions, CTR, average position và query mix.

**Guardrails:** conversion rate, indexability và lỗi hiển thị title.

**Rủi ro gây nhiễu:** Google viết lại title, query mix đổi, vị trí SERP thay đổi, chương trình khuyến mãi.

**Diễn giải:** nếu clicks tăng nhưng impressions tăng mạnh do nhu cầu thị trường, cần xem control và query mix trước khi gán kết quả cho title.

### 16.2. Thử nghiệm internal links cho bài hướng dẫn

**Vấn đề:** bài hướng dẫn ít được khám phá từ các trang có liên quan.

**Giả thuyết:** thêm internal links theo ngữ cảnh sẽ tăng discovery và organic clicks cho nhóm bài hướng dẫn.

**Treatment:** thêm link từ các danh mục có liên quan.

**Control:** giữ cấu trúc link hiện tại.

**Primary metric:** organic clicks trên mỗi trang hướng dẫn.

**Secondary metrics:** impressions, crawl activity, index status và referring internal pages.

**Guardrails:** clicks của trang nguồn, lỗi điều hướng và page performance.

**Rủi ro gây nhiễu:** thay đổi danh mục, sản phẩm hết hàng, Google crawl chưa đồng đều, canonical sai.

**Diễn giải:** nếu số crawl tăng nhưng clicks không tăng, thay đổi có thể cải thiện discovery mà chưa chứng minh được tác động search performance.

### 16.3. Thử nghiệm structured data

**Vấn đề:** trang đủ điều kiện có thể thiếu structured data phù hợp.

**Giả thuyết:** triển khai markup hợp lệ, phản ánh đúng nội dung hiển thị, sẽ làm tăng cơ hội trang đủ điều kiện xuất hiện dưới dạng rich result.

**Treatment:** thêm structured data cho nhóm trang.

**Control:** nhóm trang tương đồng chưa thay đổi trong giai đoạn thử nghiệm.

**Primary metric:** impressions/clicks của search appearance liên quan nếu báo cáo có dữ liệu.

**Secondary metrics:** số item hợp lệ, số lỗi, URL Inspection phát hiện markup.

**Guardrails:** tính chính xác nội dung, lỗi structured data, khả năng index và chính sách rich result.

**Rủi ro gây nhiễu:** Google không bảo đảm rich result sẽ xuất hiện; loại rich result có thể thay đổi hoặc không còn được hỗ trợ; crawl/index chưa hoàn tất.

**Diễn giải:** markup hợp lệ và được Google phát hiện là điều kiện triển khai, không phải bảo đảm có rich result hoặc tăng ranking.

## 17. Checklist trước, trong và sau thử nghiệm

### Trước thử nghiệm

- [ ] Vấn đề được mô tả bằng dữ liệu.
- [ ] Giả thuyết có thể bác bỏ.
- [ ] Có cơ chế tác động rõ.
- [ ] Population và đơn vị phân nhóm được xác định.
- [ ] Treatment và control có thể so sánh.
- [ ] Có baseline đủ dài.
- [ ] Primary metric được chọn trước.
- [ ] Secondary metrics và guardrails được xác định.
- [ ] MDE và cỡ mẫu có cơ sở.
- [ ] Thời gian và quy tắc dừng được đăng ký.
- [ ] Confounders đã được liệt kê.
- [ ] URL, canonical, robots và indexability đã được kiểm tra.
- [ ] Phương án triển khai tuân thủ chính sách Google.

### Trong thử nghiệm

- [ ] Treatment được triển khai đúng nhóm.
- [ ] Control không bị contamination.
- [ ] Tracking hoạt động đồng đều.
- [ ] Sample ratio được kiểm tra nếu randomize.
- [ ] Guardrails được theo dõi.
- [ ] Crawl/index được ghi nhận nếu liên quan.
- [ ] Các thay đổi ngoài kế hoạch được ghi lại.
- [ ] Không dừng sớm chỉ vì metric tạm thời đẹp.

### Sau thử nghiệm

- [ ] Dữ liệu đã hoàn chỉnh và timezone nhất quán.
- [ ] Đã kiểm tra query anonymization và row limits.
- [ ] Đã kiểm tra canonical aggregation.
- [ ] Effect size và confidence interval được báo cáo.
- [ ] Primary metric được đánh giá theo tiêu chí ban đầu.
- [ ] Guardrails được kiểm tra.
- [ ] Confounders được ghi nhận.
- [ ] Kết luận đúng mức độ bằng chứng.
- [ ] URL/redirect/script/markup thử nghiệm đã được cleanup.
- [ ] Có quyết định rollout, rollback hoặc retest.
- [ ] Báo cáo được lưu để tái sử dụng.

## 18. Bài tập tự kiểm tra

Một website thương mại điện tử muốn thử nghiệm việc viết lại title cho trang danh mục. Đội SEO có 80 URL đủ điều kiện, dữ liệu Search Console trong ba tháng và analytics cho organic sessions/conversions.

Dữ liệu baseline trung bình mỗi trang trong một chu kỳ 28 ngày:

| Nhóm | Clicks | Impressions | CTR |
|---|---:|---:|---:|
| Treatment dự kiến | 120 | 6.000 | 2,0% |
| Control dự kiến | 110 | 5.500 | 2,0% |

Đội dự kiến:
- Phân 40 URL vào treatment và 40 URL vào control.
- Treatment nhận title mới mô tả loại sản phẩm và lợi ích lựa chọn.
- Control giữ title hiện tại.
- Primary metric là organic clicks trên mỗi trang trong 28 ngày.
- Secondary metrics là impressions, CTR và average position.
- Guardrails là conversion rate, indexability và lỗi template.
- MDE dự kiến là 8% tăng organic clicks trên mỗi trang.

Sau giai đoạn đo, số liệu trung bình mỗi trang:

| Nhóm | Baseline clicks | Sau thử nghiệm | Thay đổi |
|---|---:|---:|---:|
| Treatment | 120 | 150 | +30 |
| Control | 110 | 121 | +11 |

**Yêu cầu:**

1. Viết giả thuyết đầy đủ từ dữ liệu và thay đổi đã nêu.
2. Nêu H0 và H1.
3. Giải thích vì sao phải dùng nhóm control.
4. Tính CTR baseline của từng nhóm.
5. Tính difference-in-differences trên clicks mỗi trang.
6. Giải thích vì sao chưa thể tuyên bố thử nghiệm thành công chỉ từ point estimate.
7. Liệt kê ít nhất năm yếu tố gây nhiễu cần kiểm tra.
8. Nêu metric và dữ liệu nào cần xem để biết Google đã crawl các trang treatment.
9. Đề xuất điều kiện để rollout title mới.
10. Nêu cách cleanup nếu thử nghiệm dùng URL biến thể riêng.

**Gợi ý tự đối chiếu:**

- H0: thay đổi title không tạo khác biệt về organic clicks trên mỗi trang so với control.
- H1: title mới làm tăng organic clicks trên mỗi trang theo mức dự đoán.
- CTR baseline treatment = 120 / 6.000 = 2,0%.
- CTR baseline control = 110 / 5.500 = 2,0%.
- DiD = (150 - 120) - (121 - 110) = 19 clicks/trang/28 ngày.
- Point estimate vượt MDE 8% nếu so với baseline treatment, nhưng cần confidence interval, kiểm tra data quality, query mix, crawl/index và guardrails.
- Yếu tố gây nhiễu có thể gồm mùa vụ, Google update, khuyến mãi, thay đổi giá, đối thủ, query mix, thiết bị, quốc gia, title rewrite và các thay đổi template.
- Kiểm tra Last crawl, URL Inspection, Page indexing, trạng thái canonical, internal links và rendered page.
- Rollout khi dữ liệu hợp lệ, tác động đủ ý nghĩa thực tế, confidence interval hỗ trợ kết luận và guardrails không bị vi phạm.
- Nếu dùng URL biến thể gần trùng, dùng canonical về URL gốc theo hướng dẫn phù hợp, redirect tạm thời 302 khi cần và dọn URL/script thử nghiệm sau khi kết thúc.

### Câu hỏi củng cố

**Câu 1.** Một giả thuyết SEO tốt cần có gì?

**Gợi ý trả lời:** Đối tượng, thay đổi, cơ chế, metric, mức thay đổi có ý nghĩa, thời gian và guardrails.

**Câu 2.** Vì sao so sánh trước-sau chưa đủ chứng minh nhân quả?

**Gợi ý trả lời:** Vì mùa vụ, đối thủ, cập nhật Google, nhu cầu và các thay đổi khác có thể ảnh hưởng cùng lúc. Nhóm control giúp ước lượng xu hướng nền.

**Câu 3.** SEO page-group experiment khác user-level UX A/B test thế nào?

**Gợi ý trả lời:** Page-group experiment phân nhóm URL để đo crawl/index/search outcomes. UX A/B test phân nhóm người dùng để đo hành vi hoặc conversion; Search Console không tách được biến thể trên cùng URL.

**Câu 4.** Vì sao phải chọn primary metric trước khi chạy?

**Gợi ý trả lời:** Tránh chọn metric có kết quả đẹp sau khi xem dữ liệu và giảm nguy cơ kết luận dương tính giả do thử nhiều chỉ số.

**Câu 5.** MDE có nghĩa gì?

**Gợi ý trả lời:** Mức tác động tối thiểu được xem là có ý nghĩa để phát hiện hoặc đáng đầu tư, xác định trước theo baseline và giá trị kinh doanh.

**Câu 6.** SRM báo hiệu điều gì?

**Gợi ý trả lời:** Tỷ lệ mẫu thực tế lệch đáng kể so với tỷ lệ phân nhóm dự kiến, có thể do randomization, eligibility hoặc tracking lỗi.

**Câu 7.** CTR tăng có luôn chứng minh title mới tốt hơn không?

**Gợi ý trả lời:** Không. Vị trí, query mix, thiết bị, quốc gia, đối thủ và SERP có thể làm CTR thay đổi.

**Câu 8.** Khi nào cần dùng canonical và 302 trong SEO test?

**Gợi ý trả lời:** Với URL biến thể gần trùng, canonical về URL gốc giúp chỉ rõ phiên bản ưu tiên; nếu redirect người dùng tạm thời sang biến thể, Google khuyến nghị 302 thay vì 301.

## 19. Nguồn tham khảo

- **Google Search Central – Minimize A/B testing impact in Google Search:** https://developers.google.com/search/docs/crawling-indexing/website-testing — không cloaking, canonical cho URL biến thể, 302 redirect và thời gian thử nghiệm.
- **Google Search Central – Introduction to structured data:** https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data — phương pháp before-after để đo tác động structured data, chọn trang ổn định và dữ liệu nhiều tháng trong Search Console.
- **Google Search Console Help – Performance report: About the data:** https://support.google.com/webmasters/answer/17011364 — cách dữ liệu Performance được tính, tổng hợp, cập nhật và export.
- **Google Search Console Help – Performance report: Advanced filtering and comparison:** https://support.google.com/webmasters/answer/17011165 — cách lọc và so sánh dữ liệu; tác động của query anonymization và data truncation.
- **Google Search Central – A deep dive into Search Console performance data filtering and limits:** https://developers.google.com/search/blog/2022/10/performance-data-deep-dive — privacy filtering, row limits và khác biệt giữa chart totals với query rows.
- **Microsoft Research – Patterns of Trustworthy Experimentation: During-Experiment Stage:** https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/ — phân loại data quality, outcome, diagnostic và guardrail metrics.
- **Microsoft Research – Alerting in Microsoft’s Experimentation Platform:** https://www.microsoft.com/en-us/research/articles/alerting-in-microsofts-experimentation-platform-exp/ — Sample Ratio Mismatch và kiểm tra chất lượng phân nhóm.

Tài liệu Google giải thích cách thử nghiệm website mà hạn chế ảnh hưởng xấu đến Search và cách đo một số thay đổi cụ thể. Tài liệu Microsoft Research cung cấp nền tảng phương pháp thử nghiệm có kiểm soát, metric và kiểm tra chất lượng dữ liệu. Các phương pháp thống kê cần được điều chỉnh theo đơn vị thử nghiệm, metric và cấu trúc dữ liệu thực tế; không có một ngưỡng cỡ mẫu hoặc thời gian áp dụng cho mọi website.

## Kết luận

Một giả thuyết SEO có thể kiểm chứng phải mô tả nhóm được thử nghiệm, thay đổi, cơ chế, metric chính, mức cải thiện có ý nghĩa, thời gian và guardrails. Thiết kế treatment/control phù hợp, thu thập baseline, kiểm tra cỡ mẫu và kiểm soát mùa vụ, query mix, Google updates cùng chất lượng dữ liệu. Phân biệt thử nghiệm theo nhóm URL để đo tác động SEO với A/B test theo người dùng để đo hành vi tại chỗ. Tuân thủ hướng dẫn Google về cloaking, canonical, redirect tạm thời và cleanup. Khi phân tích, xem effect size, confidence interval, data quality và giá trị kinh doanh; kết quả có thể tích cực, tiêu cực, chưa đủ bằng chứng hoặc không hợp lệ. Báo cáo phải ghi cả giới hạn và điều kiện để người khác có thể đánh giá lại quyết định.

