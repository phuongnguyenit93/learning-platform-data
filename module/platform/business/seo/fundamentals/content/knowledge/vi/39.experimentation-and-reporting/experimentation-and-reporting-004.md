# Ghép nhóm URL tương đồng và kiểm tra xu hướng trước khi chia nhóm thử nghiệm và đối chứng

Thử nghiệm SEO thường được triển khai trên một tập URL thay vì một trang đơn lẻ. Ví dụ, đội SEO muốn thay đổi cấu trúc tiêu đề của các trang danh mục, bổ sung nội dung hướng dẫn trên trang sản phẩm hoặc điều chỉnh internal links cho một nhóm bài viết. Để biết thay đổi có tạo ra tác động hay không, cần so sánh kết quả của nhóm được áp dụng thay đổi với một nhóm tương đồng không áp dụng thay đổi trong cùng giai đoạn.

Nếu hai nhóm khác nhau ngay từ đầu, kết quả sau thử nghiệm dễ gây hiểu nhầm. Một nhóm có thể có nhiều trang thương hiệu, nhiều impressions, nhu cầu tìm kiếm đang tăng hoặc nội dung mới hơn. Khi nhóm đó tăng traffic sau khi thay đổi, mức tăng có thể đến từ khác biệt sẵn có chứ không phải từ thử nghiệm. Vì vậy, trước khi chia URL thành nhóm thử nghiệm (treatment) và nhóm đối chứng (control), cần xác định tập URL đủ điều kiện, ghép các URL tương đồng thành block, kiểm tra dữ liệu nền và xu hướng lịch sử, rồi mới phân nhóm theo một quy tắc có thể kiểm toán.

Ghép nhóm (matching) giúp các URL có đặc điểm gần nhau được so sánh trong cùng bối cảnh. Kiểm tra xu hướng trước thử nghiệm (pre-trend analysis) giúp phát hiện nhóm đang có quỹ đạo khác nhau trước khi can thiệp. Hai bước này làm giảm nguy cơ nhầm lẫn giữa tác động của thay đổi SEO với mùa vụ, nhu cầu, khác biệt về loại trang hoặc biến động tự nhiên. Sau khi ghép và kiểm tra đạt yêu cầu, việc phân ngẫu nhiên treatment/control trong từng block giúp giảm thiên lệch lựa chọn.

Bài học này hướng dẫn xây dựng tập URL, chọn biến ghép, kiểm tra mức nền và xu hướng, xử lý mùa vụ và ngoại lệ, phân nhóm sau khi hoàn tất pre-trend review, xác định chỉ số, theo dõi và phân tích kết quả. Mục tiêu là tạo thử nghiệm có thể giải thích, lặp lại và đủ bằng chứng để ra quyết định SEO.

Sau bài học, bạn có thể:

- Giải thích vì sao cần ghép URL và kiểm tra xu hướng trước khi chia nhóm.
- Xác định đơn vị thử nghiệm và tập URL đủ điều kiện.
- Phân tầng URL theo loại trang, template, intent, locale và mức độ indexability.
- Chọn biến ghép dựa trên dữ liệu trước can thiệp.
- Tạo block hoặc cặp URL tương đồng.
- Kiểm tra baseline, slope, volatility, seasonality và pre-trend.
- Nhận diện nhóm có xu hướng không tương đồng hoặc dữ liệu không ổn định.
- Xử lý URL ngoại lệ và dữ liệu thiếu theo quy tắc định trước.
- Phân ngẫu nhiên treatment/control sau khi ghép và kiểm tra xu hướng.
- Đánh giá độ cân bằng sau phân nhóm.
- Chọn primary metric, secondary metrics và guardrails.
- Phân tích kết quả bằng so sánh trước/sau và difference-in-differences.
- Kiểm soát nhiễu, contamination và thay đổi đồng thời.
- Lập kế hoạch thử nghiệm, lưu dữ liệu và báo cáo kết quả.

## 1. Vì sao cần ghép nhóm URL trước khi thử nghiệm?

Một thử nghiệm SEO thường so sánh hiệu suất của nhóm trang được thay đổi với nhóm trang không thay đổi. Phép so sánh chỉ có ý nghĩa khi hai nhóm đủ tương đồng về các yếu tố có thể ảnh hưởng kết quả.

### Khác biệt ban đầu tạo ra thiên lệch

Giả sử website có 100 trang danh mục. Nhóm A gồm các danh mục thương hiệu có nhu cầu tìm kiếm cao; nhóm B gồm danh mục sản phẩm ngách, ít impressions và có mùa vụ khác. Nếu thay đổi title cho nhóm A rồi so sánh với nhóm B, mức tăng sau thử nghiệm không thể quy hoàn toàn cho title.

Những khác biệt thường gặp:

- Loại trang và template khác nhau.
- Search intent khác nhau.
- Mức impressions/clicks ban đầu khác nhau.
- Vị trí và độ biến động thứ hạng khác nhau.
- Quốc gia, ngôn ngữ hoặc thiết bị khác nhau.
- Trang mới và trang lâu năm bị trộn lẫn.
- Mức độ internal linking khác nhau.
- Mùa vụ và chu kỳ nhu cầu khác nhau.
- Tình trạng indexability hoặc canonical khác nhau.
- Nội dung, giá, tồn kho hoặc độ mới khác nhau.

### Ghép nhóm giúp so sánh công bằng hơn

Matching không làm hai URL giống hệt nhau. Nó giúp tìm những URL đủ gần nhau trên các đặc điểm quan trọng để có thể so sánh thay đổi theo thời gian.

Ví dụ, khi thử nghiệm bổ sung phần FAQ cho trang sản phẩm, các URL nên được ghép với những URL:
- Cùng loại trang sản phẩm.
- Cùng template hoặc cấu trúc gần tương đương.
- Cùng thị trường và ngôn ngữ.
- Có mức traffic và impressions tương tự.
- Có xu hướng tìm kiếm trước thử nghiệm gần nhau.
- Có trạng thái indexability ổn định.
- Có intent và độ phức tạp nội dung tương đương.

### Matching không thay thế phân ngẫu nhiên

Ghép nhóm giúp tăng tính tương đồng; phân ngẫu nhiên giúp giảm thiên lệch lựa chọn còn lại. Khi có thể, nên ghép các URL thành block hoặc cặp trước, sau đó phân ngẫu nhiên một URL vào treatment và URL còn lại vào control trong từng block.

Không nên tự chọn các URL “dễ tăng” vào treatment và các URL “ổn định” vào control.

## 2. Xác định câu hỏi và đơn vị thử nghiệm

Trước khi lấy danh sách URL, hãy xác định chính xác thay đổi cần kiểm tra và đơn vị được phân nhóm.

### Câu hỏi thử nghiệm

Một câu hỏi tốt xác định:
- Thay đổi nào sẽ được áp dụng?
- Áp dụng cho loại trang nào?
- Kết quả mong muốn là gì?
- So sánh với trạng thái nào?
- Trong khoảng thời gian nào?
- Những điều kiện nào phải giữ ổn định?

Ví dụ: “Việc bổ sung một đoạn mô tả độc nhất và liên kết tới hướng dẫn chọn sản phẩm trên trang danh mục có làm tăng organic clicks trên mỗi URL đủ điều kiện so với các trang tương đồng không thay đổi hay không?”

### Đơn vị thử nghiệm

Đơn vị có thể là:
- URL riêng lẻ.
- Nhóm URL.
- Template.
- Category hoặc section.
- Locale.
- Nhóm website hoặc subdomain.

Chọn đơn vị theo cách thay đổi được triển khai. Nếu nội dung thay đổi theo từng URL, có thể thử nghiệm ở cấp URL. Nếu thay đổi được đưa vào một template dùng chung và không thể bật/tắt theo URL, đơn vị phù hợp có thể là nhóm template hoặc cluster.

### Tránh contamination

Contamination xảy ra khi nhóm đối chứng bị ảnh hưởng bởi thay đổi dành cho nhóm thử nghiệm hoặc ngược lại.

Ví dụ:
- Thay đổi navigation toàn site làm cả hai nhóm nhận thêm internal links.
- Một component dùng chung được sửa và vô tình tác động control.
- Nội dung ở trang treatment được liên kết từ trang control.
- Cùng một category page chứa sản phẩm hoặc module được thay đổi cho cả hai nhóm.

Nếu không thể cô lập thay đổi, cần đổi đơn vị thử nghiệm, dùng rollout theo cluster hoặc thiết kế khác phù hợp.

## 3. Xác định tập URL đủ điều kiện

Tập URL ban đầu (eligible population) là toàn bộ URL có thể tham gia thử nghiệm theo mục tiêu và điều kiện đã định. Cần xác định tập này trước khi matching để tránh lựa chọn URL sau khi đã nhìn thấy kết quả thuận lợi.

### Điều kiện đủ điều kiện

Tùy thử nghiệm, URL có thể cần:
- Thuộc đúng loại trang.
- Đang hoạt động trên production.
- Có nội dung và mục tiêu ổn định.
- Được index hoặc có trạng thái indexability phù hợp với mục tiêu.
- Có dữ liệu đủ để đo baseline.
- Không đang redirect hoặc canonical sang URL khác.
- Không nằm trong chiến dịch migration.
- Không có lỗi kỹ thuật chưa xử lý.
- Không có thay đổi lớn khác được lên lịch.
- Có thể áp dụng treatment mà không làm hỏng chức năng.

### Những URL thường cần loại trừ hoặc phân tầng riêng

- URL mới xuất bản, chưa có đủ dữ liệu lịch sử.
- URL đang redirect hoặc thay đổi slug.
- URL noindex theo chủ đích.
- URL canonical sang trang khác.
- URL có traffic rất thấp hoặc dữ liệu không ổn định.
- URL đang bị lỗi server hoặc crawl.
- Trang hết sản phẩm hoặc không còn cung cấp.
- URL chịu tác động từ một chiến dịch riêng.
- Trang có sự kiện hoặc mùa vụ đặc biệt.
- URL đã nằm trong một thử nghiệm khác.

Loại trừ phải có lý do và được ghi lại. Không loại URL chỉ vì hiệu suất thấp hoặc vì dự đoán nó sẽ làm kết quả xấu.

### Giữ danh sách đóng băng

Sau khi chốt eligible population:
- Lưu danh sách URL.
- Ghi ngày trích xuất.
- Ghi quy tắc lọc.
- Ghi lý do loại trừ.
- Ghi phiên bản dữ liệu.
- Không thêm hoặc bỏ URL tùy ý sau khi biết kết quả.

Nếu cần thay đổi phạm vi, ghi phiên bản mới và giải thích ảnh hưởng tới thiết kế.

## 4. Phân tầng URL trước khi ghép

Không nên ghép tất cả URL trên website với nhau. Hãy chia chúng thành các strata (tầng) tương đồng trước.

### Các chiều phân tầng phổ biến

| Chiều | Ví dụ nhóm |
|---|---|
| Page type | Product, category, article, location |
| Template | Template A, template B |
| Search intent | Informational, commercial, transactional |
| Locale/market | vi-VN, en-US, ko-KR |
| Device focus | Mobile-heavy, desktop-heavy |
| Indexability | Indexable, excluded by design |
| Topic/category | Điện tử, gia dụng, phần mềm |
| Lifecycle | Evergreen, seasonal, launch |
| Business role | High-conversion, informational |
| Content format | Text, video, tool, comparison |

### Vì sao phân tầng quan trọng?

Một trang sản phẩm và một bài hướng dẫn có thể cùng nhận 1.000 impressions mỗi tuần, nhưng chúng phục vụ intent và có cấu trúc SERP khác nhau. Ghép chỉ dựa trên traffic sẽ không đủ.

### Phân tầng không nên quá nhỏ

Nếu tạo quá nhiều tầng, mỗi tầng có thể chỉ còn một hoặc hai URL, khiến việc tạo cặp và phân ngẫu nhiên khó thực hiện. Chỉ dùng những chiều thực sự ảnh hưởng tới kết quả thử nghiệm.

### Thứ tự ưu tiên

Thông thường, nên ưu tiên:
1. Loại trang và template.
2. Locale/thị trường.
3. Search intent và chủ đề.
4. Trạng thái kỹ thuật/indexability.
5. Mức nền và xu hướng lịch sử.
6. Các thuộc tính bổ sung có ảnh hưởng rõ.

## 5. Chọn biến để ghép URL

Biến ghép (matching variables) là các đặc điểm đo được trước khi can thiệp. Chỉ dùng dữ liệu trước thử nghiệm để ghép; không dùng kết quả sau khi treatment bắt đầu.

### Nhóm biến kỹ thuật

- HTTP status.
- Canonical status.
- Indexability.
- Robots/noindex.
- Template.
- Internal link depth.
- Crawl frequency nếu có dữ liệu.
- Structured data type.
- Rendering method.
- Page speed hoặc Core Web Vitals theo phạm vi phù hợp.

### Nhóm biến tìm kiếm

- Organic clicks.
- Impressions.
- CTR.
- Average position.
- Số query có impressions.
- Tỷ trọng branded/non-branded.
- Phân bố quốc gia.
- Phân bố thiết bị.
- Search appearance.
- Độ biến động theo tuần.

### Nhóm biến nội dung

- Chủ đề.
- Search intent.
- Độ mới.
- Nội dung chính và độ sâu.
- Số lượng heading hoặc section quan trọng.
- Có video, ảnh, bảng hay FAQ.
- Tính chất evergreen/seasonal.
- Tác giả hoặc nguồn chuyên môn khi phù hợp.

Không nên dùng số từ đơn thuần làm đại diện cho chất lượng. Chỉ dùng độ dài nội dung khi nó có ý nghĩa trong bối cảnh loại trang cụ thể.

### Nhóm biến kinh doanh

- Tỷ lệ chuyển đổi.
- Giá trị đơn hàng.
- Availability/tồn kho.
- Giá hoặc khuyến mãi.
- Vai trò trong funnel.
- Mức độ quan trọng của sản phẩm.

Nếu thử nghiệm có mục tiêu SEO nhưng giá và tồn kho biến động mạnh, các biến kinh doanh này có thể gây nhiễu và cần được kiểm soát hoặc ghi nhận.

## 6. Chọn khoảng thời gian baseline

Baseline là giai đoạn trước khi treatment được triển khai. Cần đủ dữ liệu để hiểu mức nền và xu hướng, đồng thời tránh chọn một giai đoạn bất thường.

### Chọn khoảng thời gian

Cân nhắc:
- Chu kỳ tuần và ngày trong tuần.
- Mùa vụ theo ngành.
- Lịch khuyến mãi.
- Ngày lễ và sự kiện.
- Chu kỳ xuất bản/cập nhật.
- Độ trễ dữ liệu của công cụ.
- Mức traffic và độ biến động của URL.

Với nhiều website, dữ liệu theo tuần trong một số tuần liên tiếp có thể giúp giảm nhiễu theo ngày. Khoảng 6–12 tuần có thể là điểm khởi đầu để quan sát xu hướng ngắn hạn, nhưng không phải quy tắc chung. Website có mùa vụ mạnh hoặc chu kỳ dài cần khoảng baseline dài hơn, có thể phải so sánh cùng kỳ năm trước.

### Không chọn baseline theo kết quả mong muốn

Không chọn một tuần traffic thấp bất thường làm baseline chỉ để làm mức tăng sau thử nghiệm trông lớn hơn. Nếu có sự kiện bất thường, hãy ghi rõ và quyết định xử lý theo quy tắc đã định trước.

### Chốt thời điểm dữ liệu

Search Console và các hệ thống analytics có thể có độ trễ xử lý. Khi trích dữ liệu:
- Chọn ngày cuối đã hoàn tất.
- Ghi thời điểm trích xuất.
- Dùng cùng timezone.
- Không so một giai đoạn đầy đủ với một giai đoạn còn thiếu dữ liệu.
- Lưu query và bộ lọc đã dùng.

## 7. Ghép URL thành block hoặc cặp tương đồng

Sau khi phân tầng và chọn biến, tạo các block hoặc matched pairs.

### Exact matching

Exact matching ghép URL có cùng giá trị ở một số thuộc tính quan trọng:
- Cùng page type.
- Cùng locale.
- Cùng template.
- Cùng intent.
- Cùng trạng thái indexability.

Sau đó dùng các biến định lượng như impressions hoặc trend để tìm URL gần nhau.

Exact matching phù hợp khi có nhiều URL trong từng nhóm. Nếu điều kiện quá chặt, có thể không tìm được đủ cặp.

### Nearest-neighbor matching

Nearest-neighbor matching tìm URL có khoảng cách gần nhất trên một tập biến đã chuẩn hóa.

Ví dụ, có thể ghép theo:
- Log impressions trung bình.
- Log clicks trung bình.
- CTR.
- Average position.
- Độ dốc xu hướng.
- Độ biến động.
- Tỷ trọng mobile.
- Số query.

Cần chuẩn hóa thang đo trước khi tính khoảng cách vì impressions có thể lớn hơn CTR nhiều bậc. Không để một biến có đơn vị lớn chi phối toàn bộ kết quả.

### Ghép cặp hay ghép block?

- Matched pair: mỗi cặp gồm hai URL gần nhau.
- Matched block: một nhóm có từ ba URL trở lên với đặc điểm gần nhau.
- Stratified group: nhóm theo các tầng rồi phân ngẫu nhiên trong từng tầng.

Matched pairs dễ kiểm tra và giải thích. Matched blocks phù hợp khi có nhiều URL tương đồng và muốn phân bổ nhiều hơn một URL cho mỗi nhánh.

### Ví dụ bảng ghép

| Block | URL | Page type | Locale | Baseline impressions/tuần | Trend |
|---|---|---|---|---:|---|
| B01 | /category/a/ | Category | vi-VN | 1.020 | Ổn định |
| B01 | /category/b/ | Category | vi-VN | 1.010 | Ổn định |
| B02 | /category/c/ | Category | vi-VN | 2.400 | Tăng nhẹ |
| B02 | /category/d/ | Category | vi-VN | 2.360 | Tăng nhẹ |
| B03 | /category/e/ | Category | vi-VN | 870 | Giảm theo mùa |
| B03 | /category/f/ | Category | vi-VN | 890 | Giảm theo mùa |

Các số liệu là ví dụ minh họa. URL trong cùng block cần gần nhau cả về thuộc tính nền và xu hướng, không chỉ một chỉ số.

### Ghi rõ biến nào quan trọng hơn

Không phải mọi biến cần có trọng số ngang nhau. Nếu thử nghiệm thay đổi title, query mix, CTR và vị trí baseline có thể quan trọng. Nếu thử nghiệm thay đổi internal linking, cấu trúc site và mức độ liên kết nội bộ có thể cần ưu tiên.

Ghi lý do chọn biến và quy tắc ghép để người khác có thể tái lập.

## 8. Kiểm tra mức nền sau khi ghép

Sau khi tạo block, cần kiểm tra các URL trong block có thực sự tương đồng hay không.

### So sánh baseline

- Trung bình hoặc median clicks.
- Trung bình hoặc median impressions.
- CTR.
- Average position.
- Số query.
- Phân bố thiết bị.
- Phân bố quốc gia.
- Tỷ lệ branded queries.
- Conversion rate nếu có.
- Các biến kỹ thuật và nội dung.

### Dùng median khi phân phối lệch

Một URL có traffic rất lớn có thể kéo trung bình lên cao. Median có thể giúp nhìn nhóm điển hình tốt hơn. Không chọn mean hoặc median tùy theo kết quả mong muốn; hãy chọn theo phân phối và dùng nhất quán.

### Chuẩn hóa theo URL

Nếu nhóm có số URL khác nhau, tổng clicks có thể gây sai lệch. Có thể so:
- Trung bình clicks trên mỗi URL.
- Median clicks trên mỗi URL.
- Tỷ lệ URL có tăng trưởng.
- Tổng clicks nhưng phải kiểm soát số URL và quy mô nhóm.

Với các thử nghiệm SEO, nên báo cáo cả kết quả tổng và phân phối ở cấp URL để tránh một trang lớn chi phối toàn nhóm.

### Đánh giá độ cân bằng

Có thể dùng standardized mean difference (SMD) hoặc chênh lệch tương đối để đánh giá các biến định lượng sau matching. SMD nhỏ thường gợi ý hai nhóm cân bằng hơn, nhưng không có một ngưỡng duy nhất phù hợp cho mọi thiết kế. Mức 0,1 đôi khi được dùng làm mốc tham khảo trong phân tích matching; không nên xem đây là tiêu chí tự động bảo đảm tính tương đồng.

## 9. Kiểm tra xu hướng trước khi chia treatment/control

Đây là bước trọng tâm trước khi phân nhóm. Hai URL có mức traffic tương tự trong một tuần vẫn có thể có quỹ đạo khác nhau. Cần kiểm tra chuỗi thời gian lịch sử để xác định các URL trong block có xu hướng đủ tương đồng.

### Vì sao pre-trend quan trọng?

Giả sử hai nhóm có cùng 1.000 impressions trong tuần cuối baseline:
- Nhóm A tăng đều từ 700 lên 1.000.
- Nhóm B giảm đều từ 1.300 xuống 1.000.

Nếu chia treatment/control ngay, nhóm A có thể tiếp tục tăng và nhóm B tiếp tục giảm ngay cả khi không có thay đổi SEO. So sánh kết quả sau đó sẽ nhầm xu hướng sẵn có với tác động treatment.

### Các yếu tố cần kiểm tra

- Level: mức impressions/clicks nền.
- Slope: xu hướng tăng/giảm.
- Volatility: độ biến động.
- Seasonality: mẫu lặp theo tuần/tháng/mùa.
- Outliers: điểm bất thường.
- Missingness: dữ liệu thiếu.
- Change points: thời điểm có thay đổi cấu trúc.
- Query mix: thành phần truy vấn có thay đổi không.

### Vẽ chuỗi thời gian

Vẽ dữ liệu theo ngày hoặc tuần cho từng URL và cho trung bình từng block:
- Đặt cùng trục thời gian.
- Đánh dấu các lần deploy.
- Đánh dấu ngày lễ hoặc chiến dịch.
- Hiển thị trung bình trượt khi phù hợp.
- Không làm mượt quá mức khiến mất biến động thật.
- Xem cả nhóm và từng URL.

### Kiểm tra slope

Có thể ước tính độ dốc tuyến tính của metric trong giai đoạn baseline. Hai URL có slope gần nhau thường phù hợp hơn hai URL có hướng thay đổi trái ngược.

Tuy nhiên, slope tuyến tính không mô tả tốt mọi chuỗi thời gian. Nếu dữ liệu có mùa vụ, biến động theo chiến dịch hoặc nhiều điểm gãy, cần xem biểu đồ và phân tích theo giai đoạn thay vì chỉ dựa vào một hệ số.

### Parallel pre-trends

Trong thiết kế difference-in-differences, giả định quan trọng là nếu không có treatment, xu hướng của hai nhóm sẽ tương tự nhau. Kiểm tra pre-trend giúp đánh giá giả định này trước khi can thiệp.

Không có kiểm định thống kê nào chứng minh chắc chắn hai nhóm sẽ tiếp tục song song trong tương lai. Cần kết hợp:
- Biểu đồ xu hướng.
- So sánh slope.
- So sánh biến động.
- Kiểm tra các kỳ trước nữa nếu có.
- Kiến thức về mùa vụ và thay đổi kinh doanh.

Không diễn giải p-value lớn trong kiểm định pre-trend là bằng chứng đủ mạnh rằng hai nhóm tương đương. Mẫu nhỏ có thể không đủ power để phát hiện khác biệt.

### Khi xu hướng không tương đồng

Có thể:
- Ghép lại với URL khác.
- Tách thành block riêng.
- Mở rộng baseline nếu có dữ liệu phù hợp.
- Loại block theo tiêu chí định trước.
- Chuyển sang thiết kế khác nếu không thể tạo nhóm đối chứng đáng tin.

Không xóa URL chỉ vì xu hướng của nó làm kết quả thử nghiệm khó đẹp.

## 10. Xử lý mùa vụ và các điểm bất thường

Mùa vụ có thể ảnh hưởng mạnh tới tìm kiếm. Một nhóm URL về quà tặng có thể tăng trước lễ, trong khi nhóm nội dung hướng dẫn kỹ thuật ổn định quanh năm.

### Nhận diện seasonality

- So sánh cùng kỳ năm trước nếu có.
- Kiểm tra ngày lễ và kỳ nghỉ.
- Xem chu kỳ tuần.
- Xem mùa cao điểm theo ngành.
- Kiểm tra chiến dịch quảng cáo hoặc khuyến mãi.
- So sánh query trend.
- Xem dữ liệu tồn kho và giá.

### Ghép theo mùa vụ

Ưu tiên ghép các URL có:
- Cùng loại nhu cầu theo mùa.
- Cùng thời điểm xuất hiện cao điểm.
- Cùng chu kỳ sản phẩm.
- Cùng mức độ phụ thuộc sự kiện.
- Cùng phạm vi thị trường.

Không ghép trang sản phẩm theo mùa với trang evergreen chỉ vì baseline tuần cuối gần bằng nhau.

### Outliers

Một outlier có thể đến từ:
- Một bài báo bất ngờ tạo traffic.
- Sự kiện thời sự.
- Một campaign viral.
- Lỗi tracking.
- Deploy lỗi.
- Một truy vấn tăng đột biến.
- Sự cố SERP hoặc hệ thống.

Cần xác minh nguồn gốc. Nếu loại khỏi matching, ghi rõ quy tắc và lý do trước khi chia nhóm. Có thể giữ URL trong tập theo dõi riêng thay vì xóa khỏi mọi phân tích.

## 11. Kiểm tra chất lượng dữ liệu trước khi phân nhóm

Matching tốt vẫn có thể thất bại nếu dữ liệu đầu vào không nhất quán.

### Kiểm tra URL identity

- Chuẩn hóa protocol và hostname.
- Xác định URL canonical mong muốn.
- Xử lý trailing slash.
- Xử lý query parameters.
- Xác định redirect.
- Tránh đếm nhiều biến thể của cùng một nội dung như nhiều đơn vị độc lập.
- Kiểm tra URL thay đổi trong baseline.

### Kiểm tra dữ liệu Search Console

- Đúng property.
- Đúng search type.
- Đúng quốc gia và thiết bị.
- Cùng timezone và khoảng ngày.
- Dùng ngày dữ liệu đã hoàn tất.
- Ghi nhận giới hạn query rows và dữ liệu ẩn.
- Chú ý dữ liệu được gán theo URL hoặc canonical theo cách công cụ báo cáo.
- Lưu bộ lọc và cách export.

### Kiểm tra analytics

- Organic channel được định nghĩa nhất quán.
- Consent và tracking không thay đổi giữa baseline.
- Không có duplicate events.
- Landing page mapping đúng.
- Timezone nhất quán.
- Bot/internal traffic được xử lý theo cùng quy tắc.

### Kiểm tra crawl

- HTTP status ổn định.
- Canonical và robots không thay đổi ngoài dự kiến.
- Không có lỗi server.
- Internal links ổn định.
- Nội dung chính có thể render.
- Không có migration hoặc template change đang diễn ra.

### Xử lý missing data

Nếu một URL thiếu dữ liệu:
- Xác định nguyên nhân.
- Không tự điền số 0 nếu số 0 có nghĩa khác với dữ liệu bị thiếu.
- Đặt ngưỡng completeness.
- Ghi rõ URL bị loại hoặc được giữ.
- Áp dụng cùng quy tắc cho treatment và control.

## 12. Sau khi kiểm tra xu hướng, mới chia treatment và control

Khi block đã được ghép và pre-trend đạt yêu cầu, tiến hành phân nhóm.

### Phân ngẫu nhiên trong từng block

Với matched pair:
- Chọn ngẫu nhiên một URL vào treatment.
- URL còn lại vào control.
- Lưu seed hoặc kết quả randomization.
- Không đổi nhánh sau khi thấy dữ liệu.

Với matched block có nhiều URL:
- Phân bổ ngẫu nhiên số URL theo tỷ lệ đã định.
- Giữ cân bằng giữa các block.
- Không để toàn bộ URL lớn rơi vào cùng một nhánh.

### Vì sao randomization sau matching?

Matching tạo các nhóm có đặc điểm tương đồng; randomization quyết định URL nào nhận treatment. Nếu tự chọn URL có tiềm năng tăng cao vào treatment, kết quả sẽ bị selection bias.

### Khi nào cần cluster randomization?

Nếu thay đổi được triển khai theo category, template hoặc section, các URL trong cùng cluster có thể bị ảnh hưởng cùng lúc. Khi đó nên phân nhóm ở cấp cluster thay vì từng URL.

Ví dụ:
- Một template mới áp dụng cho tất cả trang sản phẩm thuộc category A.
- Navigation thay đổi cho toàn bộ một thư mục.
- Internal links được cập nhật đồng loạt trong một section.

Không phân ngẫu nhiên từng URL nếu code deploy không thể tách treatment/control thực tế.

### Lưu randomization record

Ghi:
- Block ID.
- URL.
- Nhánh được phân.
- Ngày phân nhóm.
- Phương pháp.
- Seed hoặc file kết quả.
- Người tạo.
- Phiên bản tập URL.

## 13. Kiểm tra độ cân bằng sau khi chia nhóm

Sau randomization, cần xác minh treatment và control vẫn cân bằng trên các biến quan trọng.

### Các kiểm tra

- Số lượng URL.
- Page type/template.
- Locale/market.
- Baseline clicks và impressions.
- CTR và average position.
- Trend slope.
- Volatility.
- Query mix.
- Device mix.
- Indexability.
- Conversion hoặc business value.

### Nếu mất cân bằng

Randomization có thể tạo mất cân bằng ngẫu nhiên, nhất là khi số URL ít. Có thể:
- Chạy lại randomization theo quy tắc đã định trước.
- Dùng constrained randomization.
- Ghép pair rồi randomize trong pair.
- Điều chỉnh phân tích bằng baseline covariates.
- Tăng số block hoặc số cluster nếu khả thi.

Không tiếp tục đổi nhóm cho tới khi có kết quả mong muốn. Quy tắc chấp nhận và cách xử lý mất cân bằng cần được ghi trước.

## 14. Chọn metric cho thử nghiệm SEO

Metric phải gắn với thay đổi. Không chọn chỉ số sau khi đã xem kết quả.

### Primary metric

Chọn một metric chính để trả lời câu hỏi thử nghiệm. Ví dụ:
- Thay đổi title: CTR hoặc clicks trong phạm vi query/page phù hợp.
- Bổ sung nội dung: impressions/clicks trên nhóm query mục tiêu, kèm kiểm tra intent.
- Cải thiện internal links: crawl discovery, impressions hoặc clicks theo trang đích.
- Sửa lỗi indexability: tỷ lệ URL đủ điều kiện được crawl/index theo mục tiêu.

### Secondary metrics

- Organic sessions.
- Engaged sessions.
- Conversions.
- Query coverage.
- CTR.
- Average position.
- Indexing status.
- Internal link discovery.
- Rich result appearance nếu phù hợp.

### Guardrail metrics

Guardrails giúp phát hiện tác động phụ:
- Conversion rate.
- Revenue hoặc lead quality.
- Bounce/engagement theo định nghĩa nội bộ.
- Core Web Vitals.
- Error rate.
- Indexability.
- Crawl budget indicators khi phù hợp.
- Tỷ lệ trang bị lỗi hoặc mất nội dung.

### Đo ở cấp URL và cấp nhóm

Báo cáo:
- Trung bình hoặc median trên mỗi URL.
- Tổng của nhóm.
- Phân phối thay đổi giữa các URL.
- Tỷ lệ URL tăng/giảm.
- Kết quả theo block hoặc page type.

Không chỉ báo cáo tổng traffic nếu một URL lớn có thể chi phối toàn bộ nhóm.

## 15. Thời gian thử nghiệm và thời điểm bắt đầu đo

Trong SEO, thay đổi cần được crawl, render và xử lý trước khi tác động đầy đủ tới kết quả tìm kiếm. Thời điểm deploy không phải lúc mọi URL đã nhận treatment trong mắt crawler.

### Ghi các mốc thời gian

- Ngày phân nhóm.
- Ngày deploy.
- Ngày xác minh treatment đã hiển thị.
- Ngày crawler bắt đầu thu thập lại nếu có dữ liệu.
- Ngày nội dung hoặc template được xử lý.
- Ngày bắt đầu cửa sổ đo chính.
- Ngày kết thúc.

### Không bắt đầu đo quá sớm

Nếu một phần URL treatment chưa được crawl hoặc render, nhóm thử nghiệm chưa thực sự nhận cùng treatment. Cần:
- Xác minh deployment.
- Kiểm tra mẫu URL.
- Theo dõi crawl/index.
- Định nghĩa quy tắc exposure.
- Ghi URL chưa được xử lý.

### Chọn thời lượng

Thời lượng phụ thuộc:
- Tốc độ crawl.
- Tần suất tìm kiếm.
- Số URL.
- Mức biến động.
- Mùa vụ.
- Độ lớn tác động mong đợi.
- Độ trễ conversion.
- Mức độ thay đổi nội dung.

Không có một số tuần cố định áp dụng cho mọi thử nghiệm SEO. Chọn khoảng đo trước khi bắt đầu và tránh dừng sớm chỉ vì kết quả tạm thời thuận lợi.

## 16. Phân tích kết quả bằng so sánh trước/sau

Một cách đơn giản là so sánh thay đổi của treatment và control trong cùng khoảng thời gian.

### Difference-in-differences

Công thức:

\[
DiD = (T_{after} - T_{before}) - (C_{after} - C_{before})
\]

Trong đó:
- T_before: metric trung bình của treatment trước thử nghiệm.
- T_after: metric trung bình của treatment sau thử nghiệm.
- C_before: metric trung bình của control trước thử nghiệm.
- C_after: metric trung bình của control sau thử nghiệm.

### Ví dụ minh họa

Giả sử metric là impressions trung bình mỗi URL mỗi tuần:

| Nhóm | Trước | Sau | Thay đổi |
|---|---:|---:|---:|
| Treatment | 1.000 | 1.120 | +120 |
| Control | 980 | 1.030 | +50 |

DiD = 120 - 50 = +70 impressions trung bình mỗi URL mỗi tuần.

Diễn giải: treatment tăng thêm 70 impressions/URL/tuần so với mức thay đổi quan sát ở control, nếu giả định thiết kế phù hợp được đáp ứng. Đây là ví dụ giả định, không phải kết quả thực tế hoặc bằng chứng rằng mọi thử nghiệm sẽ tạo mức tăng tương tự.

### Giới hạn của DiD

- Cần xu hướng trước can thiệp đủ tương đồng.
- Không được có tác động lan sang control.
- Không có thay đổi khác chỉ ảnh hưởng một nhóm.
- Cách đo và thành phần URL phải ổn định.
- Cần xem xét thay đổi về query mix và mùa vụ.

DiD không tự động loại bỏ mọi bias. Nếu parallel trends không hợp lý, kết quả cần được diễn giải thận trọng hoặc dùng thiết kế khác.

## 17. Cỡ mẫu, độ biến động và khả năng phát hiện tác động

Một thử nghiệm với quá ít URL có thể không phân biệt được tác động thật với nhiễu. Không nên chọn số lượng URL chỉ vì đó là số trang sẵn có.

### Các yếu tố ảnh hưởng cỡ mẫu

- Baseline traffic.
- Phương sai giữa URL.
- Tương quan giữa URL trong cùng block.
- Mức tác động tối thiểu có ý nghĩa (minimum detectable effect).
- Số block/cluster độc lập.
- Tỷ lệ URL bị thiếu dữ liệu.
- Mức độ seasonality.
- Độ dài cửa sổ đo.

### Mức tác động tối thiểu có ý nghĩa

MDE là mức cải thiện nhỏ nhất mà doanh nghiệp xem là đủ quan trọng để triển khai. MDE cần được xác định trước, dựa trên giá trị kinh doanh, chi phí triển khai và khả năng đo.

### Không chỉ nhìn số URL

100 URL trong cùng một template và cùng một category có thể không tương đương 100 đơn vị độc lập. Các trang có thể chia sẻ query, internal links, demand và thay đổi template. Nếu phân nhóm theo cluster, số cluster độc lập quan trọng hơn số URL thô.

### Nếu mẫu nhỏ

- Dùng matched pairs và báo cáo kết quả từng cặp.
- Kéo dài baseline nếu hợp lý.
- Giảm số biến ghép xuống các biến quan trọng.
- Dùng thử nghiệm lặp lại ở nhiều đợt.
- Ghi rõ độ bất định.
- Không tuyên bố chắc chắn khi dữ liệu chưa đủ.

## 18. Kiểm soát yếu tố gây nhiễu

Một thử nghiệm có thể bị ảnh hưởng bởi thay đổi không nằm trong treatment.

### Các yếu tố thường gặp

- Google core update hoặc spam update.
- Mùa vụ và ngày lễ.
- Thay đổi nhu cầu tìm kiếm.
- Đối thủ ra mắt hoặc cập nhật nội dung.
- PR, social hoặc paid campaigns.
- Backlinks mới.
- Thay đổi giá và tồn kho.
- Thay đổi navigation/internal links.
- Migration hoặc deploy khác.
- Thay đổi analytics/consent.
- SERP features mới.
- Thay đổi thuật toán hoặc hệ thống của search engine.

### Cách kiểm soát

- Đóng băng thay đổi không cần thiết trong cửa sổ thử nghiệm.
- Ghi change log.
- Theo dõi nguồn traffic khác.
- Ghi nhận chiến dịch marketing.
- Dùng control cùng thị trường và thời điểm.
- Phân tích theo query và page type.
- Đánh dấu sự kiện bất thường.
- Thực hiện sensitivity analysis nếu cần.

Không thể kiểm soát mọi yếu tố. Cần ghi rõ yếu tố nào có thể gây nhiễu và mức độ ảnh hưởng tới kết luận.

## 19. Tránh selection bias, regression to the mean và contamination

### Selection bias

Xảy ra khi URL được chọn vào treatment khác có hệ thống so với URL control. Ví dụ, chọn các trang có traffic giảm mạnh để sửa rồi so với trang ổn định; một phần mức tăng sau đó có thể là hồi quy về trung bình.

Giải pháp:
- Xác định eligible population trước.
- Ghép theo biến baseline.
- Kiểm tra trend.
- Randomize trong block.
- Không thay nhánh sau khi biết kết quả.

### Regression to the mean

Một URL có thể có tuần traffic thấp bất thường rồi tự trở lại mức thông thường. Nếu chọn URL đúng lúc đáy để treatment, mức tăng tiếp theo có thể bị nhầm là hiệu quả.

Giải pháp:
- Dùng nhiều kỳ baseline.
- Kiểm tra outliers.
- So với control tương đồng.
- Không chọn theo một thời điểm bất thường.

### Contamination

Control bị ảnh hưởng bởi treatment do template chung, internal links, nội dung liên kết chéo hoặc người dùng chia sẻ thay đổi.

Giải pháp:
- Xác định đơn vị triển khai.
- Phân nhóm ở cấp cluster nếu cần.
- Tránh thay đổi toàn site trong thử nghiệm.
- Ghi nhận liên kết và module dùng chung.
- Theo dõi exposure thực tế.

## 20. Quy trình thử nghiệm từ matching tới báo cáo

~~~mermaid
flowchart TD
    A[Định nghĩa câu hỏi và đơn vị thử nghiệm] --> B[Xác định eligible URL population]
    B --> C[Phân tầng theo loại trang, locale và intent]
    C --> D[Chọn biến matching từ dữ liệu pre-treatment]
    D --> E[Tạo matched pairs hoặc blocks]
    E --> F[Kiểm tra baseline và pre-trends]
    F --> G{Block đủ tương đồng?}
    G -- Không --> H[Ghép lại, tách tầng hoặc loại theo tiêu chí định trước]
    H --> E
    G -- Có --> I[Randomize treatment/control trong block]
    I --> J[Kiểm tra balance sau phân nhóm]
    J --> K[Chốt metric, guardrails và thời gian đo]
    K --> L[Deploy và xác minh exposure]
    L --> M[Thu thập dữ liệu sau thử nghiệm]
    M --> N[Phân tích effect, uncertainty và confounders]
    N --> O[Báo cáo, quyết định và lưu hồ sơ]
~~~

### Giai đoạn 1: Design

- Viết câu hỏi và giả thuyết.
- Xác định đơn vị thử nghiệm.
- Chốt eligible population.
- Phân tầng URL.

### Giai đoạn 2: Matching và pre-trend

- Chọn biến matching.
- Tạo block/cặp.
- Kiểm tra baseline.
- Vẽ trend lịch sử.
- Xử lý outliers và mùa vụ.
- Xác nhận block đủ tương đồng.

### Giai đoạn 3: Assignment

- Randomize treatment/control trong block.
- Lưu randomization record.
- Kiểm tra balance.
- Chốt metric và thời gian đo.

### Giai đoạn 4: Execution

- Triển khai treatment.
- Xác minh exposure.
- Giữ control ổn định.
- Theo dõi lỗi kỹ thuật và contamination.

### Giai đoạn 5: Analysis

- Thu thập dữ liệu.
- So sánh trước/sau.
- Tính DiD hoặc phương pháp phù hợp.
- Kiểm tra guardrails.
- Phân tích theo block và URL.
- Ghi giới hạn.

### Giai đoạn 6: Decision

- Roll out, iterate hoặc không triển khai.
- Ghi quyết định.
- Lưu dữ liệu và change log.
- Lên kế hoạch theo dõi.

## 21. Ví dụ thực hành: ghép nhóm trang danh mục

Một website thương mại điện tử muốn thử nghiệm bổ sung mô tả độc nhất và liên kết tới hướng dẫn chọn sản phẩm trên trang danh mục.

### Phạm vi

- Tập đủ điều kiện: 60 trang danh mục đang hoạt động.
- Cùng locale tiếng Việt.
- Không có migration hoặc lỗi indexability đang mở.
- Có dữ liệu Search Console theo tuần trong giai đoạn baseline.
- Mỗi trang có nội dung và truy vấn liên quan.

### Phân tầng

Chia theo:
- Nhóm sản phẩm.
- Template.
- Search intent.
- Mức traffic.
- Mùa vụ.

### Ghép block

Tạo 30 cặp URL có:
- Impressions nền gần nhau.
- CTR và average position tương tự.
- Xu hướng impressions/clicks gần nhau.
- Cùng loại nhu cầu và mùa vụ.
- Trạng thái canonical/indexability ổn định.

### Kiểm tra pre-trend

Vẽ 8–12 tuần dữ liệu theo tuần cho từng cặp. Nếu một URL tăng mạnh còn URL kia giảm liên tục, ghép lại hoặc tách thành block khác. Khoảng 8–12 tuần chỉ là ví dụ thiết kế; cần kéo dài hơn nếu ngành có chu kỳ dài hoặc dữ liệu quá nhiễu.

### Chia nhóm

Trong từng cặp:
- Chọn ngẫu nhiên một URL vào treatment.
- URL còn lại vào control.
- Lưu randomization record.

Treatment nhận phần mô tả và liên kết mới. Control giữ nguyên trong thời gian thử nghiệm.

### Đo lường

Primary metric: impressions trung bình mỗi URL mỗi tuần cho nhóm query mục tiêu, nếu mục tiêu là tăng khả năng hiển thị. Secondary metrics: clicks, CTR, query coverage và engaged sessions. Guardrails: conversion rate, lỗi trang, Core Web Vitals và indexability.

### Diễn giải

Nếu treatment tăng nhiều hơn control và pre-trends đủ tương đồng, kết quả hỗ trợ giả thuyết nội dung bổ sung có tác động tích cực. Cần xem độ bất định, thay đổi query mix và các yếu tố khác trước khi triển khai toàn bộ.

## 22. Ví dụ thực hành: thử nghiệm title trên nhóm bài viết

Một website xuất bản muốn kiểm tra cấu trúc title mới cho bài hướng dẫn. Một số bài có lượng impressions lớn, số khác có traffic thấp.

### Điều kiện ghép

- Cùng loại bài hướng dẫn.
- Cùng chủ đề hoặc intent gần nhau.
- Cùng locale.
- Độ tuổi bài viết tương tự.
- Baseline impressions và clicks gần nhau.
- CTR và position không quá khác biệt.
- Xu hướng theo tuần tương đồng.
- Không có bài đang được cập nhật nội dung đồng thời.

### Pre-trend

Kiểm tra:
- CTR theo tuần.
- Impressions và clicks.
- Query mix.
- SERP features.
- Tỷ lệ branded/non-branded.
- Thay đổi title trước đây.

Nếu một nhóm bài đã có CTR tăng trước thử nghiệm, không nên để toàn bộ nhóm đó vào treatment.

### Randomization

Ghép các bài thành cặp, sau đó randomize một bài mỗi cặp vào treatment. Chỉ title được thay đổi; giữ nguyên nội dung, schema và internal links nếu đó là thiết kế thử nghiệm.

### Primary metric

CTR trên query/page scope phù hợp. Tuy nhiên, CTR có thể thay đổi khi query mix hoặc position thay đổi. Vì vậy cần báo cáo impressions, clicks, position và query composition như các biến giải thích.

## 23. Mẫu URL inventory và matching matrix

~~~text
EXPERIMENT ID:
EXPERIMENT NAME:
OWNER:
QUESTION:
HYPOTHESIS:
UNIT OF RANDOMIZATION:
TREATMENT DEFINITION:
CONTROL DEFINITION:

ELIGIBLE POPULATION
- Extraction date:
- Property:
- Locale:
- Page types:
- Inclusion rules:
- Exclusion rules:
- Total eligible URLs:
- Excluded URLs and reasons:

MATCHING VARIABLES
- Page type/template:
- Locale/market:
- Search intent/topic:
- Baseline clicks:
- Baseline impressions:
- CTR:
- Average position:
- Query mix:
- Device mix:
- Indexability:
- Trend slope:
- Volatility:
- Seasonality:

MATCHED BLOCK
- Block ID:
- URL:
- Matching distance/criteria:
- Baseline period:
- Pre-trend result:
- Outlier/missing data:
- Accepted/rejected:
- Reason:

ASSIGNMENT
- URL:
- Block ID:
- Treatment/control:
- Randomization date:
- Random seed or record:
- Assignment owner:

MEASUREMENT
- Primary metric:
- Secondary metrics:
- Guardrails:
- Pre-period:
- Exposure date:
- Measurement window:
- Analysis method:
- Known confounders:
- Final decision:
~~~

### Matching matrix tối giản

| Block ID | URL | Template | Locale | Baseline level | Trend slope | Volatility | Pre-trend | Assignment |
|---|---|---|---|---:|---:|---:|---|---|
| B01 | /category/a/ | Category A | vi-VN | 1.020 | Ổn định | Thấp | Pass | Treatment |
| B01 | /category/b/ | Category A | vi-VN | 1.010 | Ổn định | Thấp | Pass | Control |
| B02 | /article/c/ | Article A | vi-VN | 650 | Tăng nhẹ | Trung bình | Pass | Control |
| B02 | /article/d/ | Article A | vi-VN | 670 | Tăng nhẹ | Trung bình | Pass | Treatment |

Số liệu và nhánh trong bảng chỉ minh họa cách lưu. Trong thử nghiệm thực tế, assignment phải được tạo ngẫu nhiên và lưu lại, không gán thủ công theo ví dụ.

## 24. Mẫu báo cáo pre-trend trước khi chia nhóm

~~~text
PRE-TREND REVIEW
Experiment ID:
Review date:
Baseline start/end:
Data extraction timestamp:
Timezone:
Metric definitions:

POPULATION
Eligible URLs:
Matched blocks:
URLs excluded:
Missing data rate:

BALANCE
Page type/template:
Locale:
Baseline clicks:
Baseline impressions:
CTR:
Average position:
Query mix:
Device mix:
Indexability:

TREND CHECK
- Level similarity:
- Slope similarity:
- Volatility:
- Seasonality:
- Outliers:
- Change points:
- Missing periods:
- Parallel pre-trend assessment:

DECISION
- Accept block:
- Rematch:
- Separate stratum:
- Exclude with reason:

REVIEWERS
SEO owner:
Analytics reviewer:
Technical reviewer:
Approval:
~~~

### Quyết định pre-trend

- **Pass:** mức nền và xu hướng đủ tương đồng theo tiêu chí đã định.
- **Rematch:** cần ghép với URL khác.
- **Separate stratum:** có đặc điểm riêng cần phân tích thành tầng.
- **Exclude:** không đủ điều kiện theo quy tắc định trước.
- **Pending:** dữ liệu chưa đầy đủ hoặc có sự kiện chưa rõ.

Không biến Pass thành cam kết hai nhóm sẽ có xu hướng giống hệt sau thử nghiệm. Đây là đánh giá dựa trên dữ liệu lịch sử và giả định thiết kế.

## 25. Báo cáo và lưu hồ sơ thử nghiệm

Một báo cáo tốt giúp người đọc hiểu cách nhóm URL được tạo, tại sao có thể so sánh và mức độ chắc chắn của kết luận.

### Báo cáo cần có

- Câu hỏi và giả thuyết.
- Đơn vị thử nghiệm.
- Eligible population.
- Quy tắc phân tầng và matching.
- Biến ghép.
- Baseline period.
- Pre-trend plots và kết luận.
- Randomization method.
- Treatment/control assignment.
- Exposure verification.
- Primary/secondary/guardrail metrics.
- Kết quả theo nhóm và theo URL.
- Phương pháp phân tích.
- Confounders và deviations.
- Giới hạn và độ bất định.
- Quyết định tiếp theo.

### Lưu hồ sơ

- URL inventory.
- Matching matrix.
- Pre-trend report.
- Randomization record.
- Deployment/change log.
- Raw exports.
- Analysis file.
- Final report.
- Approval/decision record.

Giữ dữ liệu theo quyền truy cập phù hợp và chính sách lưu trữ. Không đưa dữ liệu cá nhân hoặc thông tin bí mật vào bộ dữ liệu thử nghiệm nếu không cần thiết.

## 26. Những sai lầm thường gặp

- **Ghép chỉ theo traffic:** bỏ qua intent, template và xu hướng.
- **Trộn nhiều loại trang:** tạo khác biệt cấu trúc giữa hai nhóm.
- **Dùng dữ liệu sau treatment để matching:** gây leakage và selection bias.
- **Chia nhóm trước khi kiểm tra xu hướng:** có thể phân bổ nhóm đang tăng vào treatment.
- **Chỉ xem một tuần baseline:** dễ bị ảnh hưởng bởi outlier.
- **Bỏ qua mùa vụ:** nhầm thay đổi nhu cầu với tác động SEO.
- **Dùng average mà không xem phân phối:** một URL lớn chi phối nhóm.
- **Không chuẩn hóa biến:** một metric có thang đo lớn chi phối matching distance.
- **Không ghi lý do loại URL:** tạo cơ hội lựa chọn mẫu theo kết quả.
- **Tự chọn treatment/control:** tạo selection bias.
- **Không randomize trong block:** bỏ qua lợi ích của matching.
- **Randomize ở cấp URL dù deploy theo template:** gây contamination.
- **Không kiểm tra balance sau randomization:** hai nhánh vẫn có thể lệch.
- **Bỏ qua pre-trend:** giả định xu hướng song song mà không có bằng chứng.
- **Dùng p-value như bằng chứng tương đương:** bỏ qua power và độ bất định.
- **Dừng thử nghiệm khi kết quả vừa có lợi:** tăng nguy cơ kết luận sai.
- **Thay đổi nhiều yếu tố cùng lúc:** không biết yếu tố nào tạo tác động.
- **Không xác minh exposure:** URL treatment chưa thực sự nhận thay đổi.
- **Chỉ báo cáo tổng clicks:** che giấu phân phối kết quả giữa các URL.
- **Không lưu randomization record:** không thể tái lập.
- **Không ghi confounders:** kết luận vượt quá bằng chứng.

## Checklist trước khi chia nhóm thử nghiệm và đối chứng

- [ ] Câu hỏi, giả thuyết và đơn vị thử nghiệm được xác định.
- [ ] Tập URL đủ điều kiện được chốt trước khi xem kết quả.
- [ ] Quy tắc loại trừ có lý do và được lưu.
- [ ] URL được phân tầng theo page type, template, locale và intent.
- [ ] Biến matching chỉ dùng dữ liệu trước can thiệp.
- [ ] Baseline period đủ dài để quan sát chu kỳ liên quan.
- [ ] Dữ liệu Search Console/analytics có timezone và bộ lọc nhất quán.
- [ ] URL identity, canonical và indexability được xác minh.
- [ ] Matching matrix được tạo và lưu.
- [ ] Baseline level và phân phối được kiểm tra.
- [ ] Trend slope và volatility được xem xét.
- [ ] Seasonality, outliers và change points được đánh giá.
- [ ] Parallel pre-trends được xem xét trước khi chia nhóm.
- [ ] Block không đạt được ghép lại hoặc xử lý theo quy tắc định trước.
- [ ] Treatment/control được randomize trong block.
- [ ] Randomization record được lưu.
- [ ] Balance sau phân nhóm được kiểm tra.
- [ ] Primary metric, secondary metrics và guardrails được chốt.
- [ ] Thời gian exposure và measurement window được định nghĩa.
- [ ] Contamination và confounders có kế hoạch kiểm soát.
- [ ] Có owner, reviewer và kế hoạch báo cáo.

## Ghi nhớ

Để thử nghiệm SEO có thể đưa ra kết luận đáng tin, hãy xác định tập URL đủ điều kiện và đơn vị thử nghiệm trước, phân tầng theo loại trang, template, locale và intent, rồi ghép URL dựa trên các biến nền như clicks, impressions, CTR, query mix, trạng thái kỹ thuật và xu hướng lịch sử. Trước khi chia treatment/control, kiểm tra level, slope, volatility, seasonality, outliers và parallel pre-trends; ghép lại hoặc tách tầng khi các URL không đủ tương đồng. Sau đó randomize trong từng block, kiểm tra balance, chốt metric và guardrails, xác minh exposure rồi mới đo kết quả. Lưu URL inventory, matching matrix, pre-trend report và randomization record để có thể kiểm toán. Matching và pre-trend không bảo đảm loại bỏ mọi nhiễu, nhưng giúp giảm thiên lệch và làm rõ giới hạn của kết luận SEO.
