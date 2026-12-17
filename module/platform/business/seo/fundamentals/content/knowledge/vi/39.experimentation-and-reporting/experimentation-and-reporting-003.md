# Thiết kế thử nghiệm theo nhóm trang và nhóm đối chứng khi phù hợp

Thử nghiệm SEO thường không thể chia người tìm kiếm trong Google Search thành hai nhóm ngẫu nhiên để mỗi nhóm nhìn thấy một phiên bản kết quả khác nhau của cùng một URL. Thay vào đó, đội ngũ thường áp dụng thay đổi cho một nhóm trang (treatment group), giữ một nhóm trang tương đồng ở trạng thái hiện tại (control group), rồi so sánh biến động hiệu suất theo thời gian. Cách làm này giúp đánh giá thay đổi title, nội dung, internal links, template, structured data hoặc quy tắc kỹ thuật trên một tập URL.

Thiết kế theo nhóm trang chỉ đáng tin khi các nhóm đủ tương đồng, phạm vi thay đổi được kiểm soát và dữ liệu trước thử nghiệm được hiểu rõ. Một nhóm treatment có traffic lớn hơn từ đầu, nhiều trang thương mại hơn hoặc được Google crawl thường xuyên hơn có thể tạo ra kết quả khác control dù thay đổi không có tác dụng. Ngược lại, một thay đổi ở navigation, template dùng chung hoặc internal links có thể lan sang nhóm control, làm hai nhóm không còn độc lập.

Không phải thử nghiệm SEO nào cũng cần control group. Nếu phải sửa lỗi bảo mật, noindex ngoài ý muốn, canonical sai trên toàn site hoặc lỗi gây mất dữ liệu, hãy khắc phục theo phạm vi cần thiết thay vì giữ lại một nhóm trang lỗi để làm đối chứng. Với thay đổi toàn website, migration hoặc một URL đơn lẻ không có trang tương đồng, có thể dùng chuỗi thời gian, nhóm đối chứng tổng hợp hoặc phân tích trước/sau với giới hạn được nêu rõ. Mục tiêu là chọn thiết kế phù hợp với câu hỏi, không phải cố tạo ra một A/B test trong mọi tình huống.

Sau bài học, người học có thể:

- Xác định khi nào thử nghiệm theo nhóm trang và control group phù hợp.
- Chọn đơn vị thử nghiệm: URL, cụm URL, template, topic cluster hoặc thị trường.
- Xác định tiêu chí đủ điều kiện và loại trừ URL trước khi phân nhóm.
- Phân bổ ngẫu nhiên, phân tầng hoặc ghép cặp các trang tương đồng.
- Kiểm tra baseline và mức cân bằng giữa treatment/control.
- Chọn primary metric, secondary metrics và guardrails cho SEO.
- Thiết kế thời gian trước thử nghiệm, giai đoạn triển khai và cửa sổ đánh giá.
- Phân tích thay đổi trước/sau và Difference-in-Differences (DiD) đúng giả định.
- Nhận diện contamination, spillover, seasonality và các yếu tố gây nhiễu.
- Xử lý độ trễ crawl/index và xác minh Google đã tiếp nhận thay đổi.
- Đánh giá sample size, power và mức độ bất định trong bối cảnh SEO.
- Chọn phương án thay thế khi không thể có control group tốt.
- Viết experiment brief, theo dõi triển khai và báo cáo quyết định có giới hạn.

## 1. Vì sao thử nghiệm SEO thường dùng nhóm trang?

Trong CRO, hệ thống có thể phân bổ người dùng vào phiên bản A hoặc B của một trang và ghi nhận hành vi sau khi truy cập. Trong SEO, thứ hạng và việc hiển thị kết quả do công cụ tìm kiếm quyết định. Chủ website không kiểm soát trực tiếp việc Google hiển thị phiên bản A cho một nửa người tìm kiếm và phiên bản B cho nửa còn lại.

Vì vậy, thử nghiệm SEO thường phân nhóm ở cấp URL hoặc nhóm trang. Một nhóm nhận thay đổi, nhóm còn lại tiếp tục dùng phiên bản hiện tại. Sau đó so sánh kết quả của hai nhóm trong cùng khoảng thời gian, đồng thời dùng dữ liệu trước thử nghiệm để đánh giá xu hướng ban đầu.

### Ví dụ

Một website có 300 trang danh mục cùng template. Đội SEO muốn kiểm tra title mới có giúp tăng clicks non-brand hay không. Có thể chọn 120 trang đủ điều kiện, phân bổ 60 trang vào treatment và 60 trang vào control. Treatment nhận title mới; control giữ title cũ. Hai nhóm được theo dõi về impressions, clicks, CTR, query mix và các chỉ số bảo vệ.

Nếu chỉ so sánh clicks của treatment sau khi sửa với clicks của control, kết quả có thể sai vì hai nhóm có demand khác nhau. Cần so sánh mức thay đổi so với baseline và kiểm tra các yếu tố khác.

### Câu hỏi mà thiết kế nhóm trang có thể trả lời

- Một quy tắc title mới có cải thiện CTR trên nhóm trang danh mục không?
- Bổ sung nội dung hướng dẫn có làm tăng organic clicks cho nhóm trang sản phẩm không?
- Thêm internal links từ hub có giúp nhóm bài quan trọng được khám phá và nhận traffic tốt hơn không?
- Template mới có cải thiện hiệu suất tìm kiếm so với template cũ không?
- Một thay đổi canonical có làm giảm lỗi URL đại diện trong một nhóm trang đủ điều kiện không?

### Câu hỏi không thể trả lời chỉ bằng một phép so sánh đơn giản

- Thay đổi đó có chắc chắn làm toàn bộ website tăng traffic không?
- Tác động sẽ giống hệt ở mọi thị trường và mọi intent không?
- Một thay đổi có tạo ra toàn bộ doanh thu được ghi nhận trong giai đoạn thử nghiệm không?

Muốn trả lời các câu hỏi rộng hơn cần thiết kế, dữ liệu và giả định bổ sung.

## 2. Khi nào nên dùng control group?

Control group hữu ích khi có thể giữ một nhóm trang tương đồng không nhận thay đổi trong một khoảng thời gian hợp lý và việc giữ nguyên trạng thái không tạo rủi ro cho người dùng hoặc doanh nghiệp.

### Nên cân nhắc control group khi

- Có nhiều URL cùng template hoặc cùng loại nội dung.
- Thay đổi chỉ cần áp dụng cho một phần URL.
- Có thể phân nhóm trước khi biết kết quả.
- Các trang có lịch sử dữ liệu đủ để so sánh.
- Không có thay đổi bắt buộc phải áp dụng ngay cho toàn bộ website.
- Nhóm control có thể tiếp tục hoạt động an toàn và hữu ích.
- Có thể theo dõi treatment và control trong cùng thời gian.

### Không nên giữ control nếu

- Vấn đề liên quan bảo mật, malware, nội dung gây hại hoặc chính sách cần khắc phục ngay.
- Nhóm control đang có lỗi nghiêm trọng như noindex, canonical sai, redirect loop hoặc trang không thể sử dụng.
- Thay đổi là yêu cầu pháp lý, accessibility hoặc thông tin sản phẩm bắt buộc phải chính xác.
- Một lỗi hệ thống ảnh hưởng tất cả URL và trì hoãn sửa lỗi gây thiệt hại.
- Treatment/control không thể tách biệt vì thay đổi tác động toàn site.

### Trường hợp control group không phù hợp

Nếu chỉ có một trang chủ, một landing page độc nhất hoặc một migration áp dụng toàn bộ domain, có thể dùng time-series analysis, interrupted time series, matched external comparison hoặc synthetic control nếu dữ liệu đủ. Báo cáo phải nêu rõ các phương pháp này thường yếu hơn một thử nghiệm ngẫu nhiên được thiết kế tốt về khả năng loại trừ yếu tố gây nhiễu.

## 3. Chọn đúng đơn vị thử nghiệm

Đơn vị thử nghiệm (unit of assignment/analysis) là đối tượng được phân vào treatment hoặc control và được dùng để phân tích kết quả. Chọn sai đơn vị có thể làm các quan sát phụ thuộc lẫn nhau hoặc khiến thay đổi lan qua ranh giới nhóm.

### URL đơn lẻ

Phù hợp khi mỗi URL có thể nhận thay đổi độc lập và các URL không phụ thuộc mạnh vào nhau. Ví dụ thay title của từng trang sản phẩm.

### Nhóm URL cùng template

Phù hợp khi thay đổi được áp dụng ở cấp template, component hoặc quy tắc sinh nội dung. Ví dụ thay breadcrumb component cho nhóm product pages.

### Cụm chủ đề (topic cluster)

Phù hợp khi các trang có liên kết nội bộ và quan hệ chủ đề chặt chẽ. Nếu một bài hub liên kết đến nhiều bài con, phân nhóm cả cụm có thể giảm spillover giữa treatment và control.

### Template hoặc category

Phù hợp khi thay đổi ở cấp danh mục hoặc cấu trúc điều hướng. Tuy nhiên, số template/category có thể ít, làm sample size ở cấp cụm nhỏ.

### Thị trường hoặc locale

Có thể dùng khi website có nhiều thị trường tương đối độc lập và cùng thay đổi ở một locale. Cần kiểm tra sự khác biệt về demand, ngôn ngữ, mùa vụ, sản phẩm và cạnh tranh trước khi xem các thị trường là đối chứng.

### Chọn đơn vị theo nơi thay đổi thực sự diễn ra

Nếu thay đổi áp dụng ở cấp template, đừng phân tích từng URL như các quan sát độc lập hoàn toàn mà bỏ qua việc chúng cùng chịu một thay đổi. Nếu một thay đổi internal links tác động cả cluster, có thể cần phân nhóm cluster thay vì URL. Phân tích phải phản ánh cấu trúc phụ thuộc của dữ liệu.

## 4. Xác định câu hỏi, giả thuyết và phạm vi

Một thử nghiệm bắt đầu bằng câu hỏi cụ thể, không phải bằng ý tưởng “thử xem có tốt hơn không”.

### Cấu trúc giả thuyết

```text
Vì [bằng chứng hiện tại], chúng tôi tin rằng [thay đổi]
trên [đơn vị/phạm vi treatment] sẽ cải thiện [primary metric]
so với [control] trong [cửa sổ đánh giá], bởi vì [cơ chế tác động].
Chúng tôi sẽ bảo vệ [guardrails] và kiểm tra [yếu tố gây nhiễu].
```

### Ví dụ

“Vì title hiện tại của các trang danh mục không nêu thuộc tính lựa chọn mà người tìm kiếm quan tâm, chúng tôi tin rằng title mới có cấu trúc ‘loại sản phẩm + thuộc tính chính + thương hiệu’ sẽ tăng CTR non-brand của nhóm danh mục treatment so với nhóm control. Chúng tôi sẽ đo clicks, impressions và CTR từ Search Console, phân tích theo nhóm query cố định, đồng thời bảo vệ organic conversion rate và tính chính xác của title.”

### Xác định phạm vi trước khi phân nhóm

Ghi rõ:

- Domain/property và quốc gia/ngôn ngữ.
- Loại trang/template.
- Điều kiện URL đủ điều kiện.
- Khoảng thời gian baseline.
- Ngày dự kiến triển khai và cửa sổ đánh giá.
- Search type và thiết bị chính.
- Nhóm query hoặc intent mục tiêu.
- Các URL loại trừ và lý do.

### Đăng ký trước (pre-registration)

Trước khi xem kết quả, ghi primary metric, cách tính, phân nhóm, thời lượng, MDE hoặc ngưỡng thực tiễn, guardrails và quy tắc dừng. Điều này giảm nguy cơ chọn metric hoặc segment có kết quả thuận lợi sau khi đã xem dữ liệu.

## 5. Xác định tập URL đủ điều kiện

Không nên chọn URL chỉ vì chúng có hiệu suất tốt hoặc dễ cho thấy uplift. Tạo danh sách ứng viên bằng quy tắc khách quan và lưu snapshot trước khi phân nhóm.

### Tiêu chí đủ điều kiện thường dùng

- URL thuộc đúng template hoặc loại trang.
- Trang đang hoạt động và trả response mong đợi.
- Nội dung có intent và mục tiêu tương đồng.
- Trang đã tồn tại đủ lâu để có dữ liệu baseline phù hợp.
- Trang được kỳ vọng xuất hiện trên Search nếu thử nghiệm liên quan index/visibility.
- Không có thay đổi lớn khác đang chờ triển khai.
- Có đủ dữ liệu để phân tầng hoặc matching nếu cần.

### Tiêu chí loại trừ

- URL mới xuất bản nhưng chưa có baseline phù hợp.
- Trang đang trong migration hoặc có canonical/redirect đặc biệt.
- Trang sắp ngừng kinh doanh, hết hàng dài hạn hoặc sắp bị xóa.
- Trang có campaign hoặc promotion riêng không thể kiểm soát.
- Trang bị ảnh hưởng bởi sự cố kỹ thuật đang điều tra.
- URL có lượng dữ liệu quá thấp so với tiêu chí phân tích đã định.

Không loại URL sau khi xem kết quả chỉ vì chúng làm uplift thấp đi. Mọi quy tắc loại trừ phải được xác định trước hoặc ghi rõ là quyết định sau phân tích exploratory.

### Population, eligible set và sample

Phân biệt:

- **Population:** toàn bộ tập trang mà kết quả có thể muốn áp dụng.
- **Eligible set:** các URL đáp ứng điều kiện tham gia thử nghiệm.
- **Assigned sample:** URL được phân vào treatment/control.
- **Exposed sample:** URL treatment thực sự được triển khai và được Google crawl/tiếp nhận ở mức quan sát được.
- **Analyzed sample:** URL được đưa vào phân tích theo quy tắc đã đăng ký.

Ví dụ có 2.000 category pages trong population, 600 URL đủ điều kiện, 300 treatment và 300 control. Sau triển khai, Google crawl lại 260 URL treatment. Cần báo cáo rõ các tập này; không gọi cả 300 URL treatment là đã được Google exposure đầy đủ.

## 6. Thu thập dữ liệu baseline

Baseline giúp kiểm tra hai nhóm có tương đồng và xu hướng trước thử nghiệm có đủ gần nhau hay không.

### Nguồn dữ liệu

- Google Search Console: clicks, impressions, CTR, average position, query/page, country, device và search type.
- Web analytics: organic sessions, landing page, key events, conversion và revenue theo cấu hình.
- Crawler: status, canonical, robots, title, headings, internal links và indexability signals.
- Server/CDN logs: request của Googlebot, response status, crawl timing và lỗi server.
- CMS/product database: template, ngày xuất bản/cập nhật, giá, tồn kho và trạng thái trang.
- Release history: thay đổi code, nội dung, navigation, tracking và campaign.

### Chọn khoảng baseline

Khoảng baseline cần đủ dài để thể hiện biến động bình thường và bao phủ chu kỳ có liên quan. Có thể dùng nhiều tuần hoặc nhiều tháng tùy traffic, seasonality và độ trễ chuyển đổi. Không có một khoảng cố định phù hợp mọi website.

Với SEO, nên kiểm tra ít nhất:

- Xu hướng theo tuần hoặc ngày.
- Các ngày lễ/promotion trong giai đoạn.
- Mức độ biến động của impressions/clicks.
- Query mix và page mix.
- Tỷ lệ URL có dữ liệu đủ.
- Những thay đổi kỹ thuật đã xảy ra.

### Chỉ số baseline để so sánh nhóm

| Nhóm | Chỉ số gợi ý |
|---|---|
| Search demand/visibility | Impressions, clicks, CTR, average position theo query/page. |
| Traffic/business | Organic sessions, conversions, revenue/qualified leads. |
| Technical | Response status, canonical, robots, crawl frequency, indexability. |
| Page characteristics | Template, content length/coverage, age, internal links, inventory. |
| Market | Country, device, brand/non-brand, intent, seasonality. |

### Lưu snapshot baseline

Ghi property, date range, timezone, filters, dimensions, metric definitions, URL list và thời điểm export. Nếu dữ liệu được xử lý hoặc nhóm query bằng rule, lưu rule/version để có thể tái lập.

## 7. Chọn cách tạo nhóm treatment và control

Có nhiều cách phân nhóm. Nên ưu tiên phương pháp giảm thiên lệch lựa chọn và giữ các nhóm đủ tương đồng.

### Phân bổ ngẫu nhiên ở cấp URL

Nếu các URL đủ tương đồng và có thể nhận treatment độc lập, randomize URL vào treatment/control. Randomization giúp cân bằng cả yếu tố đã biết và chưa biết theo kỳ vọng khi sample đủ lớn.

Ví dụ:

```text
Eligible URLs: 400 category pages
Random seed: 2026-12-15
Treatment: 200 URLs
Control: 200 URLs
Assignment file: experiment-SEO-014-assignment.csv
```

Lưu seed, danh sách URL và thời điểm phân bổ để có thể kiểm tra lại. Không tái randomize sau khi nhìn thấy hiệu suất.

### Phân tầng rồi randomize (stratified randomization)

Khi URL có khác biệt lớn, chia thành strata trước rồi randomize trong từng nhóm. Các biến phân tầng có thể gồm:

- Template hoặc category.
- Baseline clicks/impressions.
- Country/locale.
- Mobile/desktop mix.
- Brand/non-brand mix.
- Intent.
- Tuổi trang hoặc trạng thái tồn kho.

Ví dụ chia category thành nhóm traffic cao/trung bình/thấp, sau đó chia ngẫu nhiên 50/50 trong từng tầng. Cách này giúp hai nhóm cân bằng tốt hơn ở các đặc điểm quan trọng.

### Ghép cặp (matched pairs)

Khi sample nhỏ hoặc URL có đặc điểm khác nhau, ghép các trang tương đồng theo baseline và thuộc tính. Trong mỗi cặp, phân ngẫu nhiên một trang vào treatment, trang còn lại vào control.

Các biến matching có thể gồm:

- Clicks/impressions baseline.
- CTR và average position.
- Template, intent và topic.
- Quốc gia và thiết bị.
- Tuổi trang.
- Số internal links và độ sâu crawl.
- Giá/tồn kho đối với ecommerce.

Matching chỉ cân bằng những biến đã đo và đưa vào quy tắc. Nó không tự loại bỏ yếu tố gây nhiễu chưa quan sát.

### Ghép nhóm theo cluster

Nếu các URL tương tác mạnh qua internal links hoặc dùng chung template, randomize cả cluster vào một nhóm. Ví dụ 20 cụm category, 10 treatment và 10 control. Cần lưu ý số cluster mới là số đơn vị phân bổ độc lập; 500 URL trong 10 cluster không tương đương 500 đơn vị độc lập.

### Chọn phương pháp phù hợp

| Tình huống | Phương pháp gợi ý | Lưu ý |
|---|---|---|
| Nhiều URL tương đồng, thay đổi độc lập | Randomization cấp URL | Kiểm tra contamination và balance. |
| URL khác nhau theo template/traffic | Stratified randomization | Định nghĩa strata trước. |
| Sample vừa/nhỏ, có cặp tương đồng | Matched pairs | Matching theo biến quan trọng và randomize trong cặp. |
| Nội dung/liên kết lan giữa các URL | Cluster randomization | Cần đủ số cluster. |
| Chỉ một site hoặc một template duy nhất | Time series/DiD hoặc đối chứng tổng hợp | Kết luận có giới hạn hơn. |

## 8. Kiểm tra cân bằng treatment/control trước khi chạy

Sau khi phân nhóm, kiểm tra xem hai nhóm có khác biệt lớn ngay từ đầu không. Đây là bước trước khi triển khai treatment.

### So sánh metric baseline

Tạo bảng cho treatment/control:

- Số URL.
- Tổng và trung bình clicks/impressions.
- CTR và phân bố average position.
- Organic sessions/conversions nếu có.
- Số ngày có dữ liệu.
- Tỷ lệ URL có impressions/clicks bằng 0.
- Template, intent, country và device mix.
- Tuổi trang và số internal links.

### So sánh xu hướng, không chỉ giá trị tổng

Hai nhóm có thể cùng 1.000 clicks/tuần nhưng một nhóm đang tăng, nhóm kia đang giảm. Xem biểu đồ theo thời gian trước thử nghiệm để đánh giá xu hướng. Với DiD, giả định quan trọng là xu hướng của hai nhóm sẽ tương đồng nếu không có treatment.

### Kiểm tra standardized differences khi phù hợp

Với các biến nền, có thể dùng standardized mean difference để đánh giá mức lệch giữa hai nhóm. Không nên chỉ dựa vào kiểm định significance của baseline; sample lớn có thể làm khác biệt nhỏ trở nên có ý nghĩa thống kê, còn sample nhỏ có thể không phát hiện khác biệt quan trọng.

### Khi nhóm mất cân bằng

- Randomize lại trước khi triển khai nếu chưa khóa assignment và chưa xem outcome.
- Phân tầng theo biến tạo mất cân bằng.
- Dùng matched pairs.
- Điều chỉnh bằng baseline metric/covariates trong mô hình phân tích nếu có chuyên môn.
- Thu hẹp population để có nhóm tương đồng hơn.
- Ghi rõ giới hạn nếu không thể khắc phục.

Không loại bỏ URL chỉ vì chúng có kết quả xấu trong treatment sau khi thử nghiệm đã bắt đầu.

## 9. Chọn primary metric cho SEO page-group test

Primary metric cần phản ánh trực tiếp giả thuyết và được chọn trước khi chạy.

### Ví dụ theo loại thay đổi

| Thay đổi | Primary metric có thể phù hợp | Guardrails/metric phụ |
|---|---|---|
| Title/snippet | CTR của query/page group cố định | Clicks, impressions, position, conversion. |
| Nội dung đáp ứng intent | Clicks hoặc impressions của nhóm query mục tiêu | CTR, organic conversion, content quality. |
| Internal links | Clicks/impressions của nhóm URL đích | Crawl discovery, depth, indexability. |
| Template category | Organic clicks/session theo nhóm category | Canonical, status, conversion, performance. |
| Structured data | Clicks/CTR của search appearance liên quan khi dữ liệu có | Eligibility, validation errors, content accuracy. |
| Performance change | Field performance metric đã chọn hoặc business metric phù hợp | Crawl/render, conversion, UX. |

### Chọn metric ở đúng cấp

Nếu thay đổi ở nhóm URL, primary metric có thể là clicks hoặc impressions tổng/chuẩn hóa theo URL, nhưng cần xác định cách tổng hợp. Không lấy tổng clicks nếu số URL hoặc ngày exposure giữa nhóm khác nhau mà không điều chỉnh.

### Clicks, impressions và CTR

- Clicks phản ánh lượt nhấp từ Search trong phạm vi Search Console.
- Impressions phản ánh cơ hội hiển thị được ghi nhận.
- CTR là clicks chia impressions.

CTR có thể tăng trong khi clicks giảm nếu impressions giảm nhiều hơn. Impressions có thể tăng vì query mix mở rộng. Phân tích các metric cùng nhau.

### Average position

Average position là chỉ số tổng hợp, nhạy với query mix, loại kết quả và phạm vi báo cáo. Không dùng làm KPI duy nhất hoặc coi là vị trí cố định của mọi người tìm kiếm.

### KPI kinh doanh downstream

Organic sessions, leads, transactions và revenue có thể được dùng làm secondary metrics hoặc guardrails. Với volume thấp và độ trễ dài, chúng có thể không đủ power làm primary metric cho thử nghiệm ngắn.

## 10. Xác định cách tổng hợp và chuẩn hóa dữ liệu

Các nhóm có thể có số URL, impressions hoặc ngày exposure khác nhau. Cần chọn phương pháp tổng hợp phù hợp và ghi rõ mẫu số.

### Tổng metric

Tổng clicks hoặc impressions phù hợp khi nhóm có phạm vi cố định, số URL tương đương và cửa sổ quan sát giống nhau. Nếu số URL khác nhau, tổng có thể phản ánh quy mô hơn là hiệu quả.

### Metric trung bình trên mỗi URL

\[
\text{Clicks per URL} = \frac{\text{Total clicks}}{\text{Number of eligible URLs}}
\]

Có thể hữu ích khi số URL hai nhóm khác nhau, nhưng trung bình nhạy với các URL có traffic rất cao và URL không có dữ liệu.

### Metric trên mỗi ngày hoặc tuần

Chuẩn hóa theo số ngày quan sát khi thời lượng khác nhau, nhưng cần xử lý seasonality và ngày trong tuần. Không so sánh giai đoạn 10 ngày với 30 ngày bằng tổng tuyệt đối.

### Tỷ lệ tổng hợp và trung bình tỷ lệ

CTR gộp được tính bằng tổng clicks chia tổng impressions. Đây khác với trung bình CTR của từng URL. Chọn cách phù hợp với câu hỏi và giữ nhất quán.

### Log/transform hoặc mô hình đếm

Clicks và impressions thường lệch, có nhiều giá trị thấp và một số trang rất lớn. Với phân tích chuyên sâu, có thể dùng log transform, mô hình Poisson/negative binomial hoặc mô hình phân cấp phù hợp. Không áp dụng công thức thống kê phức tạp nếu không kiểm tra giả định và cấu trúc dữ liệu.

### Zero values và URL không có dữ liệu

Phân biệt URL không có impressions với URL bị thiếu dữ liệu do lỗi export hoặc property. Không thay missing data bằng 0. Ghi quy tắc xử lý zero và missing trước khi phân tích.

## 11. Thiết kế cửa sổ thời gian

Thử nghiệm SEO cần bao phủ biến động tìm kiếm bình thường và độ trễ xử lý của công cụ tìm kiếm.

### Các giai đoạn

1. **Baseline period:** đo trước khi triển khai.
2. **Implementation period:** triển khai và QA treatment.
3. **Crawl/exposure period:** chờ và xác minh Google crawl lại các URL.
4. **Evaluation period:** đo outcome sau khi treatment được tiếp nhận ở mức đủ để đánh giá.
5. **Post-test monitoring:** theo dõi sau quyết định/rollout.

### Không bắt đầu cửa sổ đánh giá chỉ từ ngày deploy

Ngày deploy cho biết thay đổi đã có trên server, không chứng minh Google đã crawl hoặc xử lý nội dung mới. Cần ghi crawl logs, URL Inspection hoặc dữ liệu phù hợp để ước lượng exposure. Không phải lúc nào cũng biết chính xác thời điểm Google dùng thay đổi trong ranking.

### Bao phủ chu kỳ tuần và mùa vụ

Với traffic có khác biệt ngày thường/cuối tuần, cửa sổ nên bao phủ các chu kỳ tương đồng. Với sản phẩm theo mùa hoặc campaign, dùng baseline và control để giảm nhiễu, đồng thời ghi event calendar.

### Thời lượng không có con số chung

Thời lượng phụ thuộc crawl frequency, số URL, demand, variance, độ trễ chuyển đổi và MDE. Ghi tiêu chí kết thúc theo dữ liệu và rủi ro, không đặt một số ngày cố định cho mọi thử nghiệm.

## 12. Difference-in-Differences (DiD)

DiD so sánh mức thay đổi trước/sau của treatment với mức thay đổi trước/sau của control. Phương pháp giúp loại bớt những biến động chung mà hai nhóm cùng chịu, nếu các giả định phù hợp.

### Công thức đơn giản

\[
\text{DiD} = (T_{after} - T_{before}) - (C_{after} - C_{before})
\]

Trong đó T là metric treatment, C là metric control.

### Ví dụ số

| Nhóm | Clicks/tuần trước | Clicks/tuần sau | Thay đổi |
|---|---:|---:|---:|
| Treatment | 1.000 | 1.250 | +250 |
| Control | 900 | 990 | +90 |

\[
\text{DiD} = (1.250 - 1.000) - (990 - 900) = 160
\]

Ước tính treatment có thêm 160 clicks/tuần so với mức thay đổi quan sát ở control, trong phạm vi và giả định của ví dụ. Đây không tự động là tác động nhân quả chắc chắn.

### DiD theo tỷ lệ/phần trăm

Khi quy mô baseline khác nhiều, có thể xem xét mô hình log hoặc tỷ lệ thay đổi thay vì chênh lệch tuyệt đối. Lựa chọn phải dựa trên câu hỏi, phân phối dữ liệu và giả định; không trộn cách tính sau khi đã thấy kết quả.

### Giả định xu hướng song song

Giả định quan trọng là nếu không có treatment, xu hướng outcome của hai nhóm sẽ tương đồng. Có thể kiểm tra bằng nhiều điểm dữ liệu trước thử nghiệm, đồ thị xu hướng và kiến thức về nhóm trang. Không thể chứng minh giả định chỉ bằng một lần kiểm tra; cần lập luận và ghi giới hạn.

### Các giả định và rủi ro khác

- Không có thay đổi khác tác động riêng đến treatment đúng thời điểm triển khai.
- Không có spillover lớn từ treatment sang control.
- Cách đo và thành phần nhóm ổn định theo thời gian.
- Không có lựa chọn lại nhóm dựa trên outcome sau treatment.
- Không có cú sốc demand/stock/price chỉ xảy ra ở một nhóm.

### Nhiều kỳ trước và sau

Với dữ liệu theo tuần/ngày, có thể dùng mô hình DiD với fixed effects theo URL và thời gian, hoặc event-study để xem xu hướng trước/sau. Những mô hình này cần hiểu cấu trúc dữ liệu, cluster standard errors và giả định; không nên coi là phép tính tự động từ spreadsheet.

## 13. Kiểm tra xu hướng trước thử nghiệm

Nếu treatment đã tăng nhanh hơn control trước ngày deploy, mức tăng sau đó có thể tiếp tục dù không có thay đổi. Đây là lý do cần nhiều điểm baseline.

### Đồ thị xu hướng

Vẽ metric theo tuần cho hai nhóm trong giai đoạn baseline. Kiểm tra:

- Hướng tăng/giảm.
- Biến động theo mùa và ngày trong tuần.
- Các đợt spike/outage.
- Khoảng cách giữa hai nhóm.
- Thay đổi thành phần URL hoặc query.

### Placebo date

Có thể chọn một ngày giả trong giai đoạn baseline và kiểm tra liệu mô hình có “phát hiện tác động” trước khi treatment xảy ra không. Nếu thường xuyên thấy uplift giả, thiết kế hoặc mô hình có thể chưa đáng tin.

### Pre-trend không song song

Nếu xu hướng trước khác rõ:

- Ghép cặp/stratify lại trước khi chạy nếu chưa triển khai.
- Chọn control khác.
- Điều chỉnh covariates hoặc mô hình theo thời gian khi có chuyên môn.
- Thu hẹp scope.
- Chuyển sang time-series hoặc synthetic control nếu phù hợp.
- Báo cáo kết quả là exploratory với giới hạn.

Không cố làm cho biểu đồ trông song song bằng cách bỏ các tuần không thuận lợi sau khi xem outcome.

## 14. Kiểm soát seasonality và yếu tố gây nhiễu

Search demand và hiệu suất trang thay đổi theo mùa, khuyến mãi, tồn kho, tin tức, đối thủ và SERP. Control group giúp hấp thụ các yếu tố chung nhưng không tự loại bỏ yếu tố chỉ tác động đến một nhóm.

### Event calendar

Ghi ngày:

- Promotion/discount và chiến dịch marketing.
- Ngày lễ, mùa mua sắm và mùa vụ ngành.
- Thay đổi giá, tồn kho hoặc catalog.
- Release code, CMS, template hoặc navigation.
- Migration, redirect, robots/canonical change.
- Google Search status/ranking updates khi có thông tin xác thực.
- Outage, lỗi server, consent hoặc tracking.
- Hoạt động PR hoặc chiến dịch thương hiệu.

### Các yếu tố gây nhiễu theo loại trang

| Yếu tố | Vì sao gây nhiễu | Cách xử lý |
|---|---|---|
| Tồn kho sản phẩm | Trang hết hàng có thể mất demand hoặc conversion | Ghép cặp theo availability; ghi thay đổi stock. |
| Giá/promotion | Tăng clicks và conversion độc lập với SEO change | Dùng promotion chung hoặc segment theo trạng thái. |
| Tuổi trang | Trang mới và cũ có xu hướng khác nhau | Phân tầng/matching theo tuổi. |
| Brand demand | Một nhóm có thể chứa nhiều brand query hơn | Phân tích brand/non-brand riêng. |
| Internal links | Thay đổi có thể lan sang control | Cluster assignment hoặc ghi spillover. |
| Template release | Có thể ảnh hưởng đồng thời nhiều metric | Ghi release calendar, tránh chồng lấn. |
| SERP feature | Thay đổi diện mạo kết quả ảnh hưởng CTR | Phân tích search appearance và query group. |

### Không kiểm soát được hết mọi yếu tố

Mục tiêu là xác định các yếu tố quan trọng, giảm sai lệch và nêu phần còn không chắc chắn. Không tuyên bố “đã loại hết seasonality” chỉ vì dùng control group.

## 15. Tránh contamination và spillover

Contamination xảy ra khi control nhận một phần treatment hoặc treatment bị ảnh hưởng bởi thay đổi ngoài thiết kế. Spillover là tác động lan từ đơn vị được xử lý sang đơn vị khác.

### Ví dụ spillover trong SEO

- Thêm internal link từ homepage đến trang treatment làm thay đổi đường dẫn crawl của nhiều trang control.
- Thay navigation dùng chung cho toàn bộ site nhưng chỉ gắn nhãn một nhóm URL là treatment.
- Một bài hub treatment liên kết đến các bài con control.
- Thay template chung khiến control cũng nhận thay đổi dù URL không nằm trong danh sách deploy.
- Một thay đổi sitemap tác động cả hai nhóm.

### Cách giảm spillover

- Chọn unit ở cấp cluster/template thay vì URL khi thay đổi lan rộng.
- Tách treatment/control theo nhóm nội dung độc lập.
- Không thay global navigation trong thử nghiệm chỉ định một nhóm URL.
- Lưu danh sách URL và rule áp dụng treatment.
- Crawl kiểm tra cả treatment và control sau deploy.
- Ghi mọi thay đổi chung và phân tích mức độ exposure.

### Khi spillover không thể tránh

Nếu thay đổi tác động toàn site, control group URL có thể không còn là đối chứng hợp lệ. Chọn phương pháp khác như interrupted time series, external comparison hoặc rollout theo giai đoạn với giới hạn được mô tả.

## 16. Xác minh treatment đã được triển khai và Google đã crawl

Một thử nghiệm SEO có thể thất bại ở bước triển khai dù giả thuyết đúng. Cần phân biệt code đã deploy, URL đã nhận treatment và Google đã crawl lại.

### Kiểm tra deployment

- URL treatment trả response mong đợi.
- Title/content/template mới xuất hiện trong HTML phù hợp.
- Không có lỗi render hoặc JavaScript.
- Control không bị thay đổi ngoài kế hoạch.
- Cache/CDN đã cập nhật theo chính sách.
- Release timestamp và version được lưu.

### Kiểm tra crawl

- Log Googlebot theo URL và timestamp.
- URL Inspection cho mẫu URL khi phù hợp.
- Tỷ lệ URL treatment được crawl lại.
- So sánh crawl treatment với control.
- Ghi URL không crawl lại hoặc bị lỗi.

### Kiểm tra indexability

- HTTP status.
- Robots meta và X-Robots-Tag.
- Canonical.
- Robots.txt access.
- Nội dung render và internal links.
- Sitemap membership khi phù hợp.

### Định nghĩa exposure trước

Có thể đặt ngưỡng coverage như tỷ lệ URL treatment được Google crawl lại trước khi mở cửa sổ đánh giá. Ngưỡng cần dựa vào loại thay đổi, volume và mức rủi ro; không dùng một tỷ lệ cố định cho mọi thử nghiệm.

### Không nhầm crawl với index hoặc ranking

Googlebot tải URL không có nghĩa URL chắc chắn được index hoặc dùng toàn bộ thay đổi để xếp hạng. Crawl là tín hiệu exposure kỹ thuật; index và Search performance cần theo dõi riêng.

## 17. Cân nhắc sample size và statistical power

Thử nghiệm SEO theo nhóm trang thường có sample nhỏ, metric đếm lệch và biến động theo thời gian. Tính sample size đơn giản như CRO user-level A/B test có thể không áp dụng trực tiếp.

### Các yếu tố ảnh hưởng

- Số URL hoặc số cluster độc lập.
- Baseline clicks/impressions và variance giữa URL.
- Mức độ tương quan trong cùng template/cluster.
- MDE hoặc mức thay đổi có ý nghĩa thực tế.
- Độ dài baseline và evaluation window.
- Crawl coverage và độ trễ exposure.
- Số lượng metric/segment được kiểm tra.

### Không đếm mỗi ngày như một đơn vị độc lập

Một URL được đo trong 30 ngày tạo ra 30 quan sát theo thời gian nhưng không tương đương 30 URL độc lập. Các quan sát cùng URL thường tương quan. Cần dùng phương pháp phân tích phản ánh repeated measures hoặc cấu trúc panel.

### Cluster size và design effect

Nếu randomize theo cluster, số cluster quan trọng hơn tổng số URL. Nhiều URL trong cùng cluster có thể có kết quả tương quan. Cần cân nhắc intracluster correlation và design effect khi ước lượng power.

### Ước lượng bằng dữ liệu lịch sử

Có thể dùng baseline historical variance, placebo tests hoặc simulation trên dữ liệu lịch sử để ước lượng khả năng phát hiện tác động. Với thiết kế phức tạp, nhờ analyst/statistician xem xét mô hình và sample plan.

### Khi sample không đủ

- Tăng số URL đủ điều kiện nếu vẫn giữ tính tương đồng.
- Kéo dài thời gian trong giới hạn seasonality và thay đổi khác.
- Chọn primary metric gần cơ chế tác động hơn.
- Dùng matching/stratification để giảm variance.
- Chọn MDE có ý nghĩa kinh doanh và thực tế.
- Báo cáo inconclusive thay vì khẳng định không có tác động.

Không tăng sample bằng cách thêm các trang không cùng intent/template chỉ để đạt số lượng.

## 18. Phân tích dữ liệu theo URL và theo nhóm

Nên lưu dữ liệu ở cấp URL trước khi tổng hợp để có thể kiểm tra phân bố, outliers và thay đổi thành phần nhóm.

### Bảng dữ liệu cấp URL

Các trường gợi ý:

| Field | Ý nghĩa |
|---|---|
| url | URL canonical hoặc key ổn định của trang. |
| group | Treatment hoặc control. |
| stratum/pair_id | Tầng hoặc cặp matching. |
| template/topic | Nhóm trang/chủ đề. |
| period | Tuần hoặc ngày. |
| clicks | GSC clicks. |
| impressions | GSC impressions. |
| ctr | Clicks/impressions theo phạm vi đã chọn. |
| avg_position | Average position với giới hạn diễn giải. |
| sessions/conversions | Analytics outcomes nếu có. |
| crawled_after | Trạng thái/ngày crawl lại nếu xác định được. |
| inventory/status | Tồn kho hoặc trạng thái URL nếu liên quan. |

### Tổng hợp theo nhóm và thời gian

Tính tổng, trung bình hoặc tỷ lệ theo cách đã định trước. Luôn giữ số URL và số URL có dữ liệu ở mỗi kỳ để phát hiện composition changes.

### Phân tích phân bố

Xem median, quartiles và phân bố theo URL, không chỉ average. Một vài trang lớn có thể chi phối tổng clicks; cần kiểm tra kết quả có phụ thuộc một URL bất thường không.

### Phân tích query mix

Nếu title/content mở rộng phạm vi query, impressions và clicks có thể thay đổi do trang bắt đầu xuất hiện cho truy vấn mới. Có thể báo cáo:

- Query set cố định trước thử nghiệm.
- Query mới xuất hiện sau treatment.
- Brand/non-brand.
- Intent hoặc topic.
- Query có giá trị kinh doanh cao.

Không loại query mới khỏi toàn bộ báo cáo; hãy tách chúng thành phần khám phá để hiểu cơ chế.

### Xử lý URL bị xóa hoặc thay đổi canonical

Nếu URL bị xóa, redirect hoặc canonical sang trang khác trong thử nghiệm, ghi lý do và xử lý theo quy tắc đã định trước. Không âm thầm loại URL khỏi mẫu sau khi thấy kết quả.

## 19. So sánh trước/sau và DiD trong thực tế

Một phân tích tối thiểu nên trình bày baseline, post-period và chênh lệch của cả hai nhóm.

### Bảng phân tích chuẩn

| Nhóm | Baseline | Post-period | Absolute change | Relative change |
|---|---:|---:|---:|---:|
| Treatment |  |  |  |  |
| Control |  |  |  |  |
| DiD | — | — |  | — |

### Ví dụ

Treatment tăng từ 8.000 lên 9.200 clicks (+1.200, +15%). Control tăng từ 7.500 lên 7.875 (+375, +5%). DiD tuyệt đối là `1.200 - 375 = 825 clicks` trong phạm vi kỳ đo. Relative changes gợi ý treatment tăng nhanh hơn control, nhưng phải xem xu hướng trước, query mix và exposure.

### Cách diễn giải

“Trong giai đoạn đánh giá, clicks của treatment tăng 15%, control tăng 5%; chênh lệch thay đổi tuyệt đối là 825 clicks theo đơn vị tổng hợp của kỳ. Kết quả phù hợp với giả thuyết, nhưng cần xem xu hướng pre-period, crawl coverage và promotion trước khi kết luận tác động.”

### Không chỉ báo cáo một con số DiD

Báo cáo thêm:

- Số URL/cluster trong mỗi nhóm.
- Baseline và post-period cụ thể.
- Số URL treatment được crawl lại.
- Pre-trend.
- Metric và công thức tổng hợp.
- Confidence interval/uncertainty nếu mô hình cho phép.
- Các yếu tố gây nhiễu và giới hạn.

## 20. Phương pháp thay thế khi không có control group tốt

Control group không phải điều kiện bắt buộc của mọi phân tích. Chọn phương pháp thay thế phù hợp và giảm mức khẳng định nhân quả.

### Interrupted time series

Đo metric nhiều thời điểm trước và sau một thay đổi tại một mốc rõ ràng. Phân tích xem mức hoặc xu hướng có thay đổi sau can thiệp không. Cần đủ điểm dữ liệu trước/sau, xử lý seasonality và ghi các sự kiện đồng thời.

### Matched external comparison

So sánh với một website, thị trường hoặc tập trang bên ngoài có đặc điểm gần giống nhưng không nhận thay đổi. Khó đảm bảo hoàn toàn tương đồng và dữ liệu thường không đầy đủ; cần mô tả cách chọn đối chứng.

### Synthetic control

Tạo một đối chứng tổng hợp từ nhiều đơn vị không bị treatment, kết hợp trọng số để mô phỏng xu hướng trước của đơn vị được can thiệp. Phương pháp cần đủ đơn vị so sánh và chuyên môn phân tích; không phải lựa chọn mặc định cho mọi SEO project.

### Staggered rollout

Triển khai theo các đợt cho nhóm trang khác nhau. Các nhóm chưa nhận thay đổi có thể tạm thời làm comparison cho nhóm đã nhận. Cần kiểm soát thời điểm, hiệu ứng thời gian và việc các nhóm có thể khác nhau.

### Before/after đơn giản

Dùng khi không có lựa chọn khác, nhưng chỉ nên mô tả là biến động quan sát sau thay đổi. Không khẳng định nguyên nhân duy nhất nếu không loại trừ được seasonality, demand và thay đổi khác.

## 21. Thử nghiệm thay đổi ở cấp toàn website

Một số thay đổi không thể áp dụng cho một phần URL mà không tạo trải nghiệm hoặc cấu trúc thiếu nhất quán.

### Ví dụ

- Thay đổi navigation toàn site.
- Chuyển domain hoặc protocol.
- Thay CMS hoặc rendering framework.
- Thay robots.txt hoặc sitemap strategy toàn cục.
- Thay schema dùng chung cho toàn template.
- Thay cấu trúc URL trên toàn bộ catalog.

### Thiết kế phù hợp

- Chạy pilot trên một phần site nếu kiến trúc cho phép.
- Staggered rollout theo template/locale/category.
- Interrupted time series với nhiều điểm baseline.
- Matched market hoặc synthetic control nếu có dữ liệu tốt.
- Theo dõi guardrails và rollback triggers.

### Không giữ lỗi để tạo control

Nếu thay đổi là sửa lỗi nghiêm trọng, triển khai cho toàn bộ phạm vi bị ảnh hưởng. Dùng dữ liệu lịch sử, control bên ngoài hoặc monitoring để đánh giá; không trì hoãn bảo vệ người dùng chỉ để có nhóm đối chứng.

## 22. Thiết kế thử nghiệm internal linking và topic cluster

Internal links tạo mối liên hệ giữa các URL, nên spillover là rủi ro lớn.

### Xác định unit

Nếu thêm link từ hub đến nhiều bài con, có thể randomize cả topic cluster. Nếu thay anchor trên một số trang độc lập, URL-level có thể phù hợp hơn.

### Chọn metric

- Crawl discovery/frequency cho URL mục tiêu.
- Clicks/impressions của nhóm URL đích.
- Organic sessions hoặc conversion downstream.
- Internal link depth và số referring internal pages.

### Control

Control giữ nguyên cấu trúc link trong thời gian thử nghiệm. Kiểm tra các link mới không vô tình xuất hiện qua navigation, related content hoặc sitemap generator.

### Giới hạn

Googlebot crawl behavior có thể thay đổi theo nhiều yếu tố. Crawl frequency không phải mục tiêu kinh doanh cuối và không bảo đảm ranking. Đọc cùng indexability và organic performance.

## 23. Thiết kế thử nghiệm nội dung và title

Nội dung có thể thay đổi đồng thời nhiều yếu tố: intent coverage, độ sâu, freshness, title, heading, internal links và structured data. Cần xác định phần thay đổi để diễn giải được kết quả.

### Title test

- Chọn nhóm trang có intent và template tương đồng.
- Xác định primary metric là CTR hoặc clicks theo query group.
- Giữ nội dung và các yếu tố khác ổn định nếu muốn đo riêng title.
- Theo dõi query mix và position.
- Kiểm tra title hiển thị thực tế có thể bị Google viết lại.

### Content test

- Xác định khoảng nội dung cần bổ sung.
- Giữ cấu trúc và mục tiêu trang nhất quán.
- Xác định query group hoặc user task cần đáp ứng.
- Có reviewer chuyên môn để bảo đảm độ chính xác.
- Theo dõi cả visibility và conversion quality.

### Không dùng nội dung mỏng hoặc sai làm control

Nếu control có nội dung gây hiểu lầm, lỗi thời nguy hiểm hoặc vi phạm chính sách, cần sửa thay vì duy trì vì mục đích thử nghiệm.

## 24. Thử nghiệm template, structured data và technical SEO

Các thay đổi kỹ thuật có thể tác động trên diện rộng và cần guardrails mạnh.

### Template test

Chọn nhóm URL dùng cùng template, kiểm tra render, HTML, status, canonical, robots, internal links, performance và content output. Nếu component dùng chung, đảm bảo control thực sự không nhận thay đổi.

### Structured data test

Chỉ thử schema phản ánh chính xác nội dung hiển thị và đủ điều kiện theo hướng dẫn. Primary metric có thể là clicks/CTR của search appearance liên quan nếu Search Console cung cấp dữ liệu. Theo dõi validation errors, eligibility và nội dung sai lệch.

### Canonical/robots/indexability

Không nên cố tình làm một nhóm URL bị canonical sai hoặc noindex để so sánh với nhóm đúng nếu việc đó gây hại và không có cơ sở an toàn. Các thử nghiệm kỹ thuật phải được review kỹ, có staging, canary và rollback plan. Lỗi đã biết cần được khắc phục theo ưu tiên.

### Performance test

Có thể rollout tối ưu ảnh hoặc script theo nhóm template. Đo field Core Web Vitals và performance metrics theo nguồn/thiết bị, đồng thời kiểm tra Search performance và conversion. Lab test đơn lẻ không đại diện trải nghiệm thực tế.

## 25. Quản lý nhiều thử nghiệm đồng thời

Nhiều thử nghiệm có thể cùng chạy trên website, nhưng nếu tác động đến cùng URL, audience hoặc metric, kết quả có thể tương tác.

### Experiment registry

Trước khi khởi chạy, kiểm tra registry để biết:

- URL/page group có đang nằm trong thử nghiệm khác không.
- Template hoặc component dùng chung có bị thay đổi không.
- Audience/locale/device có chồng lấn không.
- Primary metric có bị tác động bởi một thử nghiệm khác không.
- Có release hoặc campaign lớn cùng thời điểm không.

### Ma trận tương tác

| Thử nghiệm A | Thử nghiệm B | Rủi ro |
|---|---|---|
| Title test trên category | CTA test trên cùng category | Có thể độc lập tương đối nếu CTA không ảnh hưởng Search; vẫn cần phân tích outcome chung. |
| Internal links trên hub | Content test trên bài con | Spillover và thay đổi discovery. |
| Template test | Performance test cùng component | Khó tách tác động và có thể ảnh hưởng cả control. |
| Form test | Pricing page test cùng funnel | Tương tác conversion downstream. |

### Cách giảm tương tác

- Xếp lịch tuần tự.
- Chọn các URL/page groups độc lập.
- Dùng factorial design khi đủ năng lực và sample.
- Ghi rõ interaction hypotheses.
- Dùng experiment registry và release calendar.

## 26. Experiment brief cho page-group test

Mẫu dưới đây giúp thống nhất thiết kế trước khi triển khai.

```markdown
# Experiment ID: EXP-SEO-PAGEGROUP-001

## Business/SEO question
Title mới có cải thiện CTR non-brand cho nhóm category pages không?

## Hypothesis
Title mô tả loại sản phẩm và thuộc tính lựa chọn sẽ tăng CTR
trong nhóm query mục tiêu so với title hiện tại.

## Population / eligible set
- Population: toàn bộ category pages dùng template CategoryV2.
- Eligible: URL active, canonical self, có baseline data và không có release riêng.
- Exclusions: URL campaign, URL sắp ngừng và trang đang migration.

## Unit of assignment
URL, phân tầng theo baseline clicks, template sub-type và intent.

## Treatment / control
- Treatment: title theo cấu trúc mới.
- Control: giữ title hiện tại.
- Allocation: 50/50 randomization trong từng stratum.

## Primary metric
GSC CTR trên query group non-brand đã định nghĩa trước.

## Secondary metrics
Clicks, impressions, average position, organic sessions.

## Guardrails
Organic conversion rate, canonical, indexability, title accuracy.

## Baseline / evaluation
[Date range, timezone, MDE, sample plan, exposure threshold, duration]

## Confounders
Promotion, stock, demand, SERP changes, site releases.

## QA and rollout
Verify treatment/control HTML, crawl logs, Search Console and rollback plan.

## Owners
DRI, SEO analyst, developer, reviewer and approver.
```

Các trường trong ngoặc vuông cần được điền bằng dữ liệu của dự án. Không lấy allocation 50/50 hoặc primary metric trong ví dụ làm chuẩn cho mọi thử nghiệm.

## 27. Báo cáo kết quả thử nghiệm theo nhóm trang

Một báo cáo cần giúp người đọc hiểu cách phân nhóm, mức độ exposure, dữ liệu và giới hạn.

### Cấu trúc báo cáo

1. Experiment ID và câu hỏi.
2. Giả thuyết và thay đổi.
3. Population, eligible set và số URL treatment/control.
4. Phương pháp phân nhóm và balance check.
5. Baseline và post-period.
6. Ngày deploy và crawl coverage.
7. Primary metric, secondary metrics và guardrails.
8. Kết quả theo nhóm và DiD nếu phù hợp.
9. Pre-trend, query mix và confounders.
10. Uncertainty, giới hạn và data quality.
11. Quyết định ship/monitor/iterate/keep control/rollback.
12. Owner, approver, rollout và ngày xem lại.

### Mẫu bảng kết quả

| Metric | Treatment before | Treatment after | Control before | Control after | DiD/notes |
|---|---:|---:|---:|---:|---|
| Clicks |  |  |  |  |  |
| Impressions |  |  |  |  |  |
| CTR |  |  |  |  |  |
| Organic sessions |  |  |  |  |  |
| Conversion rate |  |  |  |  |  |
| URL crawled after change |  |  |  |  |  |

### Cách viết kết luận

“Nhóm treatment có clicks tăng nhanh hơn control trong cửa sổ đánh giá. Kết quả phù hợp với giả thuyết title mới, nhưng 10% URL chưa được crawl lại và query mix thay đổi ở một số category. Chưa đủ cơ sở rollout toàn bộ; tiếp tục monitor nhóm URL còn lại và phân tích non-brand commercial queries trước ngày quyết định tiếp theo.”

Tránh viết “thử nghiệm chứng minh title mới làm ranking tăng” nếu dữ liệu chỉ cho thấy clicks thay đổi và còn yếu tố gây nhiễu.

## 28. Case study: thử nghiệm title trên nhóm trang danh mục

### Bối cảnh giả định

Website ecommerce có 600 trang danh mục thuộc ba template con. Đội SEO muốn kiểm tra title mới có cải thiện clicks non-brand không. Sau khi loại trang mới, URL campaign và category không còn hoạt động, còn 240 URL đủ điều kiện. Các URL được phân tầng theo template, baseline clicks và intent, sau đó chia 120 treatment và 120 control.

Baseline 8 tuần:

| Metric | Treatment | Control |
|---|---:|---:|
| URL | 120 | 120 |
| Clicks/tuần | 12.000 | 11.800 |
| Impressions/tuần | 400.000 | 393.333 |
| CTR | 3,0% | 3,0% |
| Average position | 8,2 | 8,3 |

Treatment nhận title mới; control giữ nguyên. Trong giai đoạn sau, có một promotion chung và Google crawl lại 108/120 URL treatment. Control được crawl bình thường.

### Kết quả giả định

| Metric | Treatment trước | Treatment sau | Control trước | Control sau |
|---|---:|---:|---:|---:|
| Clicks/tuần | 12.000 | 13.800 | 11.800 | 12.390 |
| Impressions/tuần | 400.000 | 450.000 | 393.333 | 410.000 |
| CTR | 3,0% | 3,07% | 3,0% | 3,02% |

### Nhiệm vụ

1. Kiểm tra baseline có cân bằng về tổng quan không.
2. Tính absolute và relative change của clicks từng nhóm.
3. Tính DiD tuyệt đối cho clicks/tuần.
4. Giải thích vì sao impressions tăng có thể góp phần làm clicks tăng.
5. Đánh giá 12 URL chưa crawl lại ảnh hưởng đến exposure.
6. Đề xuất phân tích query mix, template và device.
7. Xác định các yếu tố cần kiểm tra trước khi rollout.
8. Viết kết luận và decision rule.

### Gợi ý tự đối chiếu

Treatment tăng 1.800 clicks/tuần (+15%); control tăng 590 clicks/tuần (+5%). DiD tuyệt đối là `1.800 - 590 = 1.210 clicks/tuần`. Impressions treatment tăng 12,5%, control tăng khoảng 4,2%; CTR chỉ tăng nhẹ. Điều này cho thấy phần tăng clicks có thể đến từ nhiều cơ hội hiển thị hơn, không chỉ CTR. Cần kiểm tra query mix, promotion, pre-trend và 90% crawl coverage. Có thể tiếp tục monitor hoặc rollout có điều kiện nếu primary metric đạt ngưỡng đã định và guardrails tốt; không kết luận nhân quả chỉ từ bảng tổng hợp.

## 29. Case study: internal links theo topic cluster

### Bối cảnh giả định

Một website nội dung có 40 topic clusters, mỗi cluster gồm một hub và 8–15 bài con. Nhiều bài con có impressions nhưng ít clicks và ít đường dẫn nội bộ. Đội SEO muốn thử thêm liên kết ngữ cảnh từ hub đến bài con theo một cấu trúc chuẩn.

Hai mươi cluster được chọn đủ điều kiện và ghép cặp theo topic, baseline clicks, số bài con và tuổi nội dung. Trong mỗi cặp, một cluster được phân vào treatment và cluster còn lại vào control. Treatment nhận internal links mới; control giữ cấu trúc hiện tại.

### KPI và guardrails

- Primary metric: clicks non-brand của các URL bài con trong cluster.
- Secondary: impressions, crawl discovery, organic sessions.
- Guardrails: không có broken links, anchor không gây hiểu lầm, không giảm hiệu suất hub, không phát sinh vòng lặp điều hướng.

### Nhiệm vụ

1. Vì sao cluster là đơn vị phù hợp hơn URL đơn lẻ?
2. Kiểm tra matching giữa các cặp cluster.
3. Xác định contamination có thể xảy ra qua navigation và related posts.
4. Đề xuất cách ghi crawl exposure.
5. Chọn cách phân tích nếu chỉ có 10 cặp cluster.
6. Đánh giá giới hạn power và mức độ khái quát.
7. Viết điều kiện ship cho các cluster còn lại.

### Gợi ý tự đối chiếu

Internal links trong cùng topic cluster có thể tác động qua lại, nên phân nhóm cluster giúp giảm spillover. Với chỉ 10 cặp, số đơn vị độc lập nhỏ; không nên coi hàng trăm URL là sample độc lập. Có thể dùng paired analysis hoặc mô hình phù hợp, nhưng cần báo cáo uncertainty và giới hạn. Kiểm tra các link toàn site/related posts không vô tình đưa treatment vào control. Nếu kết quả tích cực nhưng chưa đủ chắc, rollout theo giai đoạn và tiếp tục đo.

## 30. Quy trình thiết kế thử nghiệm theo nhóm trang

1. Xác định câu hỏi và mục tiêu SEO/kinh doanh.
2. Chọn thay đổi có thể triển khai và đo riêng.
3. Xác định population và tiêu chí eligible/exclusion.
4. Chọn unit of assignment phù hợp với phạm vi thay đổi.
5. Thu thập baseline và event calendar.
6. Chọn randomization, stratification, matching hoặc cluster assignment.
7. Kiểm tra cân bằng và pre-trend.
8. Định nghĩa primary metric, secondary metrics và guardrails.
9. Xác định MDE, sample plan, cửa sổ thời gian và exposure criteria.
10. QA treatment/control, tracking, crawlability và indexability.
11. Triển khai treatment và lưu release evidence.
12. Xác minh Google crawl lại và theo dõi data quality.
13. Phân tích theo nhóm, thời gian, query mix và confounders.
14. Tính DiD hoặc mô hình phù hợp khi giả định đáp ứng.
15. Đưa ra quyết định có giới hạn và lưu experiment record.
16. Rollout, monitor hoặc rollback theo điều kiện đã duyệt.

### Sơ đồ quy trình

```mermaid
flowchart TD
    A[Viết câu hỏi và giả thuyết] --> B[Xác định population và eligible URLs]
    B --> C[Chọn unit: URL, template hoặc cluster]
    C --> D[Thu thập baseline và event calendar]
    D --> E[Randomize / Stratify / Match]
    E --> F[Kiểm tra balance và pre-trend]
    F --> G{Nhóm đủ tương đồng?}
    G -->|Không| H[Điều chỉnh nhóm hoặc chọn phương pháp khác]
    H --> E
    G -->|Có| I[Đăng ký metric, guardrails và decision rules]
    I --> J[QA và deploy treatment]
    J --> K[Xác minh crawl/exposure và control integrity]
    K --> L[Thu thập post-period data]
    L --> M[Phân tích outcome, DiD và confounders]
    M --> N{Bằng chứng và guardrails đạt?}
    N -->|Có| O[Ship / Rollout theo giai đoạn]
    N -->|Chưa đủ| P[Monitor / Iterate / Inconclusive]
    N -->|Không| Q[Keep control / Rollback]
    O --> R[Theo dõi và lưu learning]
    P --> R
    Q --> R
```

## 31. Những sai lầm thường gặp

- **Chọn control sau khi xem kết quả:** tạo thiên lệch lựa chọn. Xác định và lưu control trước khi triển khai.
- **So sánh nhóm có intent khác nhau:** demand và CTR khác bản chất. Phân tầng/matching theo intent và query mix.
- **Chỉ so sánh clicks sau thử nghiệm:** bỏ qua baseline. So sánh trước/sau và control.
- **Coi URL là đơn vị độc lập dù cùng cluster:** đánh giá thấp tương quan. Chọn unit theo phạm vi tác động.
- **Randomize sau khi biết URL nào tốt:** treatment/control không còn ngẫu nhiên. Lưu seed và assignment trước.
- **Không xác định eligible set:** sample thay đổi theo thời gian. Chốt tiêu chí và snapshot URL.
- **Loại URL xấu sau khi thử:** làm sai kết quả. Tuân thủ exclusion rule đã đăng ký.
- **Dùng một tuần baseline:** có thể bỏ lỡ chu kỳ. Chọn khoảng đại diện theo seasonality.
- **Không kiểm tra pre-trend:** DiD có thể sai giả định. Xem nhiều điểm trước can thiệp.
- **Dùng DiD như bằng chứng nhân quả chắc chắn:** bỏ qua giả định và spillover. Ghi điều kiện và giới hạn.
- **Không kiểm tra crawl exposure:** Google chưa thấy treatment. Theo dõi logs/URL inspection và coverage.
- **Nhầm crawl với index:** crawl không đảm bảo index. Theo dõi riêng từng lớp.
- **Chọn CTR nhưng bỏ qua clicks:** CTR tăng có thể đi cùng clicks giảm. Đọc metric theo KPI tree.
- **Dùng average position đơn lẻ:** query mix làm sai diễn giải. Phân tích query/page group.
- **Gộp brand và non-brand:** che lấp thay đổi nhu cầu thương hiệu. Tách segment.
- **Không ghi promotion/tồn kho:** yếu tố kinh doanh gây nhiễu. Lưu event calendar và segment.
- **Thay đổi navigation trong khi chỉ định một nhóm URL:** treatment lan sang control. Cluster assignment hoặc chọn thiết kế khác.
- **Giữ lỗi nghiêm trọng ở control:** gây hại cho người dùng và doanh nghiệp. Khắc phục ngay, dùng phương pháp thay thế.
- **Đếm ngày như đơn vị độc lập:** đánh giá sai sample size. Xử lý repeated measures và clustering.
- **Coi nhiều URL trong một cluster là nhiều đơn vị độc lập:** power bị phóng đại. Tính theo cluster khi randomize cluster.
- **Kéo dài thử nghiệm vô hạn:** tăng cơ hội bị nhiễu. Đặt duration và decision rule trước.
- **Không báo cáo missing data:** mẫu phân tích bị hiểu sai. Tách zero, missing và excluded.
- **Khái quát kết quả cho toàn site:** bỏ qua template/locale. Nêu điều kiện áp dụng và xác nhận thêm.
- **Rollout 100% không có guardrails:** mở rộng rủi ro. Dùng canary/phased rollout khi cần.

## 32. Checklist trước, trong và sau thử nghiệm

### Trước thử nghiệm

- [ ] Câu hỏi và giả thuyết cụ thể, có thể bác bỏ.
- [ ] Đã xác định khi nào control group phù hợp.
- [ ] Population, eligible set và exclusions được ghi.
- [ ] Unit of assignment phản ánh phạm vi thay đổi.
- [ ] Có URL list và assignment snapshot.
- [ ] Baseline đủ đại diện và có event calendar.
- [ ] Treatment/control được randomize, stratify hoặc match hợp lý.
- [ ] Balance và pre-trend được kiểm tra.
- [ ] Primary metric, secondary metrics và guardrails được đăng ký.
- [ ] MDE/sample plan/duration/exposure threshold có cơ sở.
- [ ] Có owner, reviewer, QA và rollback plan.

### Trong thử nghiệm

- [ ] Treatment được deploy đúng.
- [ ] Control không nhận treatment ngoài ý muốn.
- [ ] URL status, canonical, robots và render đạt.
- [ ] Theo dõi Google crawl/exposure.
- [ ] Tracking và Search Console data được kiểm tra.
- [ ] Promotion, release và sự cố được ghi lại.
- [ ] Không thay metric hoặc exclusion rule tùy tiện.
- [ ] Guardrails được theo dõi.

### Sau thử nghiệm

- [ ] Data quality và sample được xác nhận.
- [ ] Phân tích treatment/control trước và sau.
- [ ] Pre-trend, query mix và spillover được xem xét.
- [ ] DiD/mô hình được dùng đúng giả định.
- [ ] Uncertainty và giới hạn được ghi.
- [ ] Quyết định ship/monitor/iterate/keep control/rollback có lý do.
- [ ] Có rollout/rollback owner và follow-up date.
- [ ] Experiment record và learning được lưu.

## 33. Tự kiểm tra kiến thức

1. Vì sao thử nghiệm SEO thường phân nhóm URL thay vì randomize người tìm kiếm trên SERP?
2. Khi nào control group phù hợp và khi nào không nên giữ control?
3. Unit of assignment khác unit of analysis như thế nào?
4. Khi nào nên randomize URL, stratify, matching hoặc cluster?
5. Vì sao phải xác định eligible set trước khi phân nhóm?
6. Population, eligible set, assigned sample và exposed sample khác nhau ra sao?
7. Cần thu thập những dữ liệu nào trong baseline?
8. Làm thế nào kiểm tra treatment/control balance và pre-trend?
9. Primary metric cần được chọn theo nguyên tắc nào?
10. Vì sao clicks, impressions, CTR và average position phải được đọc cùng nhau?
11. Difference-in-Differences tính như thế nào?
12. Giả định parallel trends có ý nghĩa gì?
13. Contamination và spillover xảy ra thế nào trong internal linking test?
14. Vì sao ngày deploy không đồng nghĩa ngày Google exposure?
15. Vì sao không đếm mỗi ngày như một URL độc lập?
16. Khi nào dùng interrupted time series hoặc synthetic control?
17. Cần làm gì khi sample hoặc số cluster quá nhỏ?
18. Vì sao không nên giữ lỗi bảo mật/noindex nghiêm trọng ở control?
19. Làm thế nào quản lý nhiều thử nghiệm có URL hoặc template chồng lấn?
20. Một báo cáo SEO page-group test cần có những phần nào?

Người học đạt yêu cầu khi có thể thiết kế một thử nghiệm theo nhóm trang với nhóm đối chứng phù hợp, giải thích cách phân nhóm, kiểm tra baseline, chọn KPI, đánh giá exposure, phân tích khác biệt và nêu giới hạn nhân quả.

## 34. Nguyên tắc áp dụng vào thử nghiệm SEO

Chọn control group khi có thể giữ một tập trang tương đồng, an toàn và không nhận treatment trong cùng thời gian. Xác định đơn vị thử nghiệm theo phạm vi tác động: URL cho thay đổi độc lập, template hoặc cluster cho thay đổi dùng chung hay có spillover. Chốt population, eligible set, exclusions và URL assignment trước khi triển khai.

Thu thập baseline đủ đại diện, kiểm tra balance và pre-trend, ghi event calendar. Chọn một primary metric sát giả thuyết, các metric hỗ trợ và guardrails. Phân tích treatment/control theo cùng cửa sổ, cùng định nghĩa và cùng segment; dùng DiD khi giả định phù hợp và nêu rõ giới hạn. Không coi các ngày đo trên cùng URL là quan sát độc lập, cũng không coi nhiều URL trong cùng cluster là nhiều đơn vị độc lập khi randomize cluster.

Theo dõi ngày deploy, crawl coverage, canonical, robots, status và render để biết treatment đã được tiếp nhận đến đâu. Kiểm tra query mix, seasonality, promotion, stock, release và spillover. Nếu không có control group tốt, dùng time series, staggered rollout hoặc phương pháp đối chứng khác với mức khẳng định thận trọng. Không giữ lại lỗi nghiêm trọng chỉ để tạo đối chứng.

Cuối cùng, báo cáo số URL ở từng giai đoạn, phương pháp phân nhóm, baseline, kết quả, uncertainty, guardrails, confounders và quyết định. Rollout theo giai đoạn khi rủi ro cao; lưu experiment record và bài học có điều kiện áp dụng. Một thử nghiệm tốt không chỉ cho biết metric thay đổi bao nhiêu mà còn giải thích vì sao phép so sánh đáng tin, phần nào chưa chắc chắn và quyết định nào phù hợp tiếp theo.

## 35. Tài liệu tham khảo

- Google Search Central, [Website testing](https://developers.google.com/search/docs/fundamentals/website-testing): hướng dẫn thử nghiệm website, A/B testing, redirect, canonical và tránh cloaking.
- Google Search Console Help, [Performance report (Search results)](https://support.google.com/webmasters/answer/7576553): clicks, impressions, CTR, average position và cách phân đoạn.
- Google Search Central, [Debugging drops in Google Search traffic](https://developers.google.com/search/docs/monitor-debug/debugging-search-traffic-drops): điều tra biến động clicks và impressions.
- Google Search Central, [How to specify a canonical URL](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): quản lý canonical và URL tương đồng.
- Google Search Central, [Build and submit a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap): quản lý sitemap và URL cần được khám phá.
- Google Search Central, [Core Web Vitals report](https://developers.google.com/search/docs/monitor-debug/core-web-vitals): dữ liệu field và trải nghiệm trang.
- Google Search Central, [How Google Search works](https://developers.google.com/search/docs/fundamentals/how-search-works): các giai đoạn crawling, indexing và serving kết quả.
- Google Analytics Help, [Traffic acquisition report](https://support.google.com/analytics/answer/12923437): phân tích traffic sessions theo channel/source/medium.
