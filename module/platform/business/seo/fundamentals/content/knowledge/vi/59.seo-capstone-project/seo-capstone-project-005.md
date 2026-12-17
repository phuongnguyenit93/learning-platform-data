# Nghiệm thu dự án SEO bằng báo cáo thay đổi KPI, giới hạn đánh giá và kế hoạch theo dõi

Một dự án SEO không kết thúc khi các trang đã được sửa, lỗi kỹ thuật đã được đóng hoặc báo cáo thứ hạng đã tăng. Để nghiệm thu, nhóm cần chứng minh những hạng mục đã cam kết được hoàn thành, so sánh KPI trước và sau theo cùng định nghĩa, giải thích điều gì có thể và chưa thể kết luận từ dữ liệu, rồi bàn giao kế hoạch theo dõi sau dự án.

Nghiệm thu tốt phân biệt ba câu hỏi. **Nhóm đã làm xong những gì?** Đây là câu hỏi về đầu ra và tiêu chí kỹ thuật. **Website đã thay đổi ra sao?** Đây là câu hỏi về kết quả đo lường như clicks, impressions, leads và khả năng lập chỉ mục. **Dự án có tạo ra thay đổi đó hay không?** Đây là câu hỏi về quan hệ nhân quả và cần đánh giá thận trọng hơn, vì nhu cầu thị trường, mùa vụ, đối thủ, tồn kho, quảng cáo và thay đổi từ nền tảng tìm kiếm cũng có thể tác động.

Bài capstone này mô phỏng một dự án SEO tổng hợp cho website thương mại điện tử. Người học sẽ sử dụng dữ liệu giả định để lập báo cáo nghiệm thu, tính thay đổi KPI, đánh giá mức độ hoàn thành, nêu giới hạn quy kết, đề xuất hành động còn lại và thiết kế lịch theo dõi. Tình huống và số liệu hoàn toàn giả định, chỉ phục vụ học tập.

## 1. Mục tiêu của dự án capstone

Sau khi hoàn thành, người học có thể:

- Xác định phạm vi, mục tiêu, KPI và tiêu chí nghiệm thu của một dự án SEO.
- Phân biệt đầu ra dự án, chỉ số dẫn dắt, kết quả SEO và kết quả kinh doanh.
- Tính đúng mức thay đổi tuyệt đối, phần trăm thay đổi và chênh lệch điểm phần trăm.
- So sánh dữ liệu Search Console, analytics và dữ liệu kỹ thuật mà không đánh đồng định nghĩa.
- Đánh giá mức độ đạt mục tiêu theo KPI, nhóm trang và thị trường.
- Giải thích các yếu tố gây nhiễu và giới hạn khi quy kết kết quả cho dự án.
- Viết báo cáo nghiệm thu có bằng chứng, kết luận cân bằng và danh sách việc còn mở.
- Thiết kế kế hoạch theo dõi 30–60–90 ngày, người chịu trách nhiệm và điều kiện kích hoạt điều tra.

## 2. Bối cảnh và phạm vi dự án

Bạn là SEO lead của một doanh nghiệp bán thiết bị gia dụng tại Việt Nam. Website có các trang danh mục, bài viết hướng dẫn và trang sản phẩm. Trước dự án, nhóm phát hiện nhiều URL quan trọng có canonical chưa nhất quán, một số trang thiếu liên kết nội bộ theo ngữ cảnh, nội dung hướng dẫn chưa giải quyết đầy đủ nhu cầu tìm kiếm và trải nghiệm mobile chậm ở một số template.

Doanh nghiệp phê duyệt dự án SEO kéo dài 12 tuần, từ ngày 01/09/2026 đến ngày 23/11/2026. Phạm vi tập trung vào 120 URL ưu tiên và ba nhóm trang chính: danh mục, bài hướng dẫn và sản phẩm.

### Các workstream đã được phê duyệt

| Workstream | Công việc trong phạm vi | Đầu ra cần bàn giao |
|---|---|---|
| Technical SEO | Crawl audit, sửa canonical, xử lý lỗi crawl, rà soát robots/indexability, sitemap và cải thiện template mobile | Báo cáo audit trước/sau, danh sách URL sửa, bằng chứng kiểm thử và change log |
| Nội dung | Lập bản đồ ý định tìm kiếm, cập nhật 20 bài hiện có và xuất bản 8 nội dung mới | Keyword/topic mapping, outline, URL nội dung, người duyệt và nguồn dữ liệu |
| Liên kết nội bộ | Cải thiện điều hướng theo chủ đề, breadcrumb và liên kết theo ngữ cảnh giữa các trang liên quan | Ma trận liên kết, URL nguồn/đích và kết quả crawl sau triển khai |
| Đo lường | Chuẩn hóa baseline, dashboard và báo cáo KPI theo URL, truy vấn, thiết bị và loại trang | Định nghĩa KPI, nguồn dữ liệu, dashboard và tài liệu hướng dẫn đọc báo cáo |

Các hoạt động mua liên kết, thay đổi domain, chuyển CMS và mở thị trường mới không nằm trong phạm vi. Nếu phát sinh yêu cầu ngoài phạm vi, cần ghi thành change request và đánh giá riêng.

### Mốc triển khai

| Giai đoạn | Thời gian | Hoạt động chính |
|---|---|---|
| Khởi động và baseline | Tuần 1–2 | Chốt URL, đo hiện trạng, crawl audit, xác nhận mục tiêu và phân công |
| Thiết kế và chuẩn bị | Tuần 3–4 | Topic mapping, kế hoạch nội dung, thiết kế sửa kỹ thuật và ma trận liên kết |
| Triển khai đợt 1 | Tuần 5–7 | Sửa lỗi ưu tiên, cập nhật template, xuất bản một phần nội dung |
| Triển khai đợt 2 | Tuần 8–10 | Hoàn tất nội dung, liên kết nội bộ và tối ưu mobile |
| Kiểm thử và nghiệm thu | Tuần 11–12 | Crawl lại, kiểm tra indexability, xác minh KPI, tổng hợp bằng chứng và bàn giao |

## 3. KPI, định nghĩa và tiêu chí nghiệm thu

Trước khi đo, nhóm thống nhất định nghĩa để mọi bên hiểu cùng một chỉ số. KPI được chia thành ba lớp:

1. **Đầu ra:** số trang được kiểm tra, số nội dung hoàn tất, số lỗi được xử lý và số liên kết được triển khai.
2. **Kết quả tìm kiếm và kỹ thuật:** clicks, impressions, CTR, vị trí trung bình, indexability, lỗi crawl và Core Web Vitals.
3. **Kết quả kinh doanh:** organic sessions, leads đủ điều kiện và tỷ lệ chuyển đổi.

### Bộ KPI được phê duyệt

| KPI | Baseline | Mục tiêu nghiệm thu | Nguồn | Cách tính hoặc tiêu chí |
|---|---:|---:|---|---|
| Search clicks toàn website | 48.000 | Tăng ít nhất 12% | Search Console | So sánh hai kỳ 28 ngày cùng bộ lọc |
| Non-brand clicks | 40.000 | Tăng ít nhất 15% | Search Console | Nhóm truy vấn không chứa thương hiệu theo quy tắc phân loại đã chốt |
| Search impressions | 1.600.000 | Tăng ít nhất 8% | Search Console | So sánh cùng property, quốc gia và loại tìm kiếm |
| Organic qualified leads | 1.240 | Tăng ít nhất 15% | Analytics/CRM | Lead đạt định nghĩa chất lượng đã thống nhất |
| URL ưu tiên indexable hợp lệ | 85% (102/120) | Ít nhất 95% | Crawl + URL Inspection | Tỷ lệ URL trong danh sách ưu tiên đáp ứng trạng thái kỹ thuật và mục tiêu lập chỉ mục |
| Lỗi crawl nghiêm trọng trên URL ưu tiên | 36 | Không quá 10 | Crawl + log | Số URL có lỗi nghiêm trọng cần xử lý, loại trừ lỗi đã được xác nhận là chủ đích |
| URL mẫu mobile đạt ngưỡng Core Web Vitals | 48% | Ít nhất 70% | Field data/RUM | Tỷ lệ URL mẫu có dữ liệu field đạt các ngưỡng áp dụng trong kỳ đánh giá |

Mục tiêu là tiêu chí quản trị dự án, không phải cam kết thứ hạng hoặc bảo đảm công cụ tìm kiếm sẽ lập chỉ mục mọi URL. Đối với URL indexable, cần xác định trước danh sách URL ưu tiên và những trang được chủ đích `noindex` hoặc không cần lập chỉ mục. Không thay đổi mẫu số sau khi biết kết quả để làm đẹp tỷ lệ.

### Định nghĩa đo lường

- **Search clicks:** số lần nhấp từ kết quả tìm kiếm Google được ghi nhận trong Search Console.
- **Impressions:** số lần website xuất hiện trong kết quả tìm kiếm theo cách tính của Search Console.
- **CTR:** clicks chia cho impressions; thay đổi CTR cần ghi bằng điểm phần trăm và phần trăm tương đối khi cần.
- **Average position:** vị trí trung bình tổng hợp theo báo cáo; chịu ảnh hưởng cơ cấu truy vấn, URL và loại kết quả.
- **Organic sessions:** phiên được analytics phân loại là organic theo cấu hình channel hiện hành.
- **Qualified lead:** lead đáp ứng điều kiện chất lượng đã được Marketing/Sales thống nhất, không chỉ là mọi lần gửi form.
- **Indexable hợp lệ:** URL có thể được thu thập dữ liệu, không bị chặn ngoài ý muốn, canonical phù hợp và đáp ứng chính sách lập chỉ mục của website. Trạng thái index thực tế vẫn do công cụ tìm kiếm quyết định.
- **Lỗi crawl nghiêm trọng:** lỗi ảnh hưởng khả năng truy cập hoặc xử lý URL ưu tiên, chẳng hạn 5xx, redirect loop, canonical sai diện rộng hoặc chỉ thị chặn ngoài ý muốn.
- **Core Web Vitals đạt:** xác định theo ngưỡng và phương pháp đo hiện hành của nền tảng, dùng field data khi có đủ dữ liệu; không trộn lẫn field data với lab data.

## 4. Bộ dữ liệu nghiệm thu

Hai khoảng thời gian được dùng để so sánh:

- **Baseline:** 04/08/2026–31/08/2026, gồm 28 ngày trước dự án.
- **Kỳ sau dự án:** 27/10/2026–23/11/2026, gồm 28 ngày cuối dự án sau khi các hạng mục chính đã được triển khai.

Các bộ lọc Search Console và analytics được giữ nhất quán về property, quốc gia Việt Nam, tìm kiếm web, nhóm kênh và định nghĩa lead. Đây là hai kỳ liên tiếp trong cùng năm, không phải so sánh cùng kỳ năm trước.

### KPI tìm kiếm và kinh doanh

| Chỉ số | Baseline | Kỳ sau dự án | Thay đổi tuyệt đối | Thay đổi tương đối |
|---|---:|---:|---:|---:|
| Search clicks | 48.000 | 55.200 | +7.200 | +15,0% |
| Search impressions | 1.600.000 | 1.760.000 | +160.000 | +10,0% |
| CTR | 3,00% | 3,14% | +0,14 điểm % | Tăng khoảng 4,5% tương đối |
| Average position | 12,4 | 10,8 | Cải thiện 1,6 vị trí | Không diễn giải như phần trăm tăng trưởng |
| Organic sessions | 62.000 | 69.440 | +7.440 | +12,0% |
| Organic qualified leads | 1.240 | 1.528 | +288 | +23,2% |
| Lead conversion rate | 2,00% | 2,20% | +0,20 điểm % | Tăng khoảng 10,0% tương đối |

CTR được làm tròn đến hai chữ số thập phân. Baseline CTR là 48.000 / 1.600.000 = 3,00%; CTR kỳ sau là 55.200 / 1.760.000 ≈ 3,14%. Tỷ lệ chuyển đổi baseline là 1.240 / 62.000 = 2,00%; kỳ sau là 1.528 / 69.440 ≈ 2,20%.

### Phân đoạn theo truy vấn thương hiệu

| Nhóm truy vấn | Clicks baseline | Clicks kỳ sau | Impressions baseline | Impressions kỳ sau | CTR baseline | CTR kỳ sau |
|---|---:|---:|---:|---:|---:|---:|
| Thương hiệu | 8.000 | 8.000 | 200.000 | 220.000 | 4,00% | 3,64% |
| Không thương hiệu | 40.000 | 47.200 | 1.400.000 | 1.540.000 | 2,86% | 3,06% |
| **Tổng** | **48.000** | **55.200** | **1.600.000** | **1.760.000** | **3,00%** | **3,14%** |

Nhóm non-brand clicks tăng 18%, vượt mục tiêu 15%. Nhóm brand clicks không tăng dù impressions tăng; CTR thương hiệu giảm do số lần hiển thị tăng nhanh hơn clicks. Đây là tín hiệu cần theo dõi, không nên che khuất bằng mức tăng tổng clicks.

### Phân đoạn theo loại trang

| Nhóm trang | Clicks baseline | Clicks kỳ sau | Impressions baseline | Impressions kỳ sau | CTR baseline | CTR kỳ sau | Average position baseline | Average position kỳ sau |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Danh mục | 20.000 | 24.000 | 600.000 | 660.000 | 3,33% | 3,64% | 11,5 | 9,8 |
| Bài hướng dẫn | 12.000 | 12.600 | 500.000 | 520.000 | 2,40% | 2,42% | 13,8 | 13,2 |
| Sản phẩm | 16.000 | 18.600 | 500.000 | 580.000 | 3,20% | 3,21% | 11,9 | 10,4 |
| **Tổng** | **48.000** | **55.200** | **1.600.000** | **1.760.000** | **3,00%** | **3,14%** | — | — |

Danh mục có mức tăng clicks lớn nhất theo tỷ lệ, sản phẩm tăng 16,25%, còn bài hướng dẫn tăng 5%. Bài hướng dẫn có cải thiện vị trí nhưng mức tăng clicks khiêm tốn; cần kiểm tra truy vấn, độ phù hợp nội dung và cơ cấu nhu cầu để xác định cơ hội tiếp theo.

### Kết quả kỹ thuật và đầu ra

| Hạng mục | Baseline | Kết quả nghiệm thu | Tiêu chí |
|---|---:|---:|---|
| URL ưu tiên indexable hợp lệ | 102/120 (85%) | 114/120 (95%) | Đạt mục tiêu tối thiểu 95% |
| Lỗi crawl nghiêm trọng trên URL ưu tiên | 36 | 8 | Đạt mục tiêu không quá 10 |
| URL mẫu mobile đạt ngưỡng Core Web Vitals | 24/50 (48%) | 36/50 (72%) | Đạt mục tiêu ít nhất 70% |
| Canonical không phù hợp trong danh sách URL ưu tiên | 18 | 3 | Cải thiện 15 URL; 3 trường hợp còn lại có ticket xác minh |
| Trang không có liên kết nội bộ theo ngữ cảnh | 14 | 2 | Hai trang còn lại được ghi nhận là trang phụ, chờ quyết định giữ hoặc hợp nhất |
| Bài hiện có được cập nhật | 0 trong phạm vi dự án | 20 | Hoàn tất theo kế hoạch |
| Nội dung mới được xuất bản | 0 trong phạm vi dự án | 8 | Hoàn tất theo kế hoạch |
| URL ưu tiên được kiểm tra và ghi nhận kết quả crawl | 0 trong hồ sơ dự án | 120 | Có báo cáo trước/sau và trạng thái |

Trong 120 URL ưu tiên, 114 URL đáp ứng tiêu chí indexable của dự án; 6 URL còn lại được giữ ngoài mục tiêu lập chỉ mục theo quyết định về trang lọc hoặc biến thể không có giá trị tìm kiếm độc lập. Người nghiệm thu phải kiểm tra danh sách cụ thể và căn cứ của từng ngoại lệ.

## 5. Bài toán và nhiệm vụ capstone

Hãy lập một báo cáo nghiệm thu gửi cho trưởng bộ phận Marketing và chủ sở hữu website. Báo cáo phải đủ thông tin để người đọc quyết định dự án đã đạt điều kiện nghiệm thu hay chưa, cần giữ lại rủi ro nào và nhóm sẽ theo dõi ra sao.

### Nhiệm vụ A: Tính và xác minh KPI

1. Tính phần trăm thay đổi của clicks, impressions, sessions và qualified leads.
2. Tính CTR của hai kỳ từ clicks và impressions; ghi chênh lệch bằng điểm phần trăm.
3. Tính lead conversion rate từ leads và sessions.
4. So sánh từng KPI với mục tiêu đã phê duyệt.
5. Phân đoạn kết quả theo brand/non-brand và loại trang.
6. Nêu chỉ số nào là kết quả kinh doanh, chỉ số nào là chỉ báo tìm kiếm và chỉ số nào là điều kiện kỹ thuật.

### Nhiệm vụ B: Đánh giá đầu ra và tiêu chí nghiệm thu

1. Đối chiếu từng workstream với đầu ra đã cam kết.
2. Xác định KPI nào đạt, vượt hoặc chưa đạt.
3. Kiểm tra ngoại lệ trong danh sách URL và lỗi crawl còn lại.
4. Đưa ra danh sách bằng chứng cần có để đóng từng hạng mục.
5. Phân biệt hoàn tất công việc với việc công cụ tìm kiếm đã xử lý thay đổi.

### Nhiệm vụ C: Đánh giá giới hạn và yếu tố gây nhiễu

Trong kỳ dự án có các thông tin bổ sung:

- Tỷ lệ sản phẩm có hàng tăng từ 91% trong baseline lên 96% trong kỳ sau.
- Ngân sách quảng cáo tìm kiếm tăng 20% trong giai đoạn sau; ngân sách chiến dịch thương hiệu tăng nhiều hơn chiến dịch non-brand.
- Một số đối thủ triển khai khuyến mại trong hai tuần cuối của kỳ sau.
- Dự án không có nhóm URL đối chứng được phân bổ ngẫu nhiên; phần lớn thay đổi được triển khai theo từng template.
- Kỳ sau là giai đoạn cuối dự án, không phải cùng kỳ năm trước; chưa có bộ dữ liệu đủ dài để loại trừ toàn bộ mùa vụ.

Hãy giải thích những yếu tố này có thể ảnh hưởng tới clicks, impressions, leads hoặc conversion rate như thế nào. Nêu điều gì có thể kết luận và điều gì chưa thể quy trực tiếp cho dự án.

### Nhiệm vụ D: Viết kết luận nghiệm thu

Đề xuất một trong các trạng thái:

- **Đạt:** các tiêu chí cốt lõi và bằng chứng nghiệm thu đều đáp ứng.
- **Đạt có điều kiện:** phần lớn tiêu chí đạt nhưng còn ngoại lệ hoặc công việc có thời hạn cần theo dõi.
- **Chưa đạt:** còn thiếu tiêu chí trọng yếu, bằng chứng không đủ hoặc có lỗi nghiêm trọng chưa được xử lý.

Nêu rõ lý do, điều kiện đóng các ngoại lệ, người chịu trách nhiệm và thời hạn.

### Nhiệm vụ E: Thiết kế kế hoạch theo dõi

Lập kế hoạch 30–60–90 ngày sau nghiệm thu. Xác định KPI, nguồn, tần suất, owner, ngưỡng cảnh báo và hành động khi có biến động. Kế hoạch cần bao gồm technical SEO, nội dung, liên kết nội bộ, hiệu suất tìm kiếm và kết quả kinh doanh.

### Nhiệm vụ F: Soạn báo cáo điều hành

Viết phần tóm tắt 250–350 từ, bao gồm mục tiêu, kết quả nổi bật, trạng thái nghiệm thu, giới hạn quy kết và ba ưu tiên tiếp theo. Phần tóm tắt phải có thể đọc độc lập mà không cần xem toàn bộ bảng dữ liệu.

## 6. Cách tính và diễn giải KPI

### Phần trăm thay đổi

Với chỉ số có giá trị tăng/giảm thông thường:

\[
\text{Thay đổi tương đối (\%)} = \frac{\text{Kỳ sau} - \text{Baseline}}{\text{Baseline}} \times 100
\]

Ví dụ với Search clicks:

\[
\frac{55.200 - 48.000}{48.000} \times 100 = 15\%
\]

### Chênh lệch điểm phần trăm

Với tỷ lệ như CTR hoặc conversion rate, cần phân biệt điểm phần trăm với phần trăm tương đối.

\[
\text{Chênh lệch điểm \%} = \text{Tỷ lệ kỳ sau} - \text{Tỷ lệ baseline}
\]

CTR tăng từ 3,00% lên khoảng 3,14%, tức tăng 0,14 điểm phần trăm. Tăng tương đối khoảng 4,5%. Hai cách diễn đạt trả lời hai câu hỏi khác nhau và không nên dùng thay thế nhau.

### Mức tăng tuyệt đối

\[
\text{Mức tăng tuyệt đối} = \text{Kỳ sau} - \text{Baseline}
\]

Qualified leads tăng 288 lead. Con số này giúp hiểu quy mô thay đổi; phần trăm tăng giúp so sánh giữa các KPI có quy mô khác nhau.

### Vị trí trung bình

Vị trí trung bình giảm từ 12,4 xuống 10,8, tức cải thiện 1,6 vị trí theo cách diễn giải của chỉ số này. Không nên tính phần trăm tăng trưởng vị trí và coi nó là KPI độc lập. Cần đọc cùng clicks, impressions, CTR, truy vấn và cơ cấu trang vì average position có thể thay đổi khi tập truy vấn thay đổi.

### Đọc KPI theo tầng

| Tầng | Ví dụ | Câu hỏi nghiệm thu |
|---|---|---|
| Đầu ra | 20 bài cập nhật, 8 bài mới, 120 URL được crawl | Đã hoàn thành đúng phạm vi, chất lượng và bằng chứng chưa? |
| Điều kiện kỹ thuật | 95% URL ưu tiên indexable, lỗi crawl còn 8 | Trang có thể được truy cập và xử lý đúng theo mục tiêu không? |
| Hiệu suất tìm kiếm | Clicks +15%, non-brand clicks +18%, impressions +10% | Website có tiếp cận thêm nhu cầu phù hợp không? |
| Hành vi và kinh doanh | Sessions +12%, leads +23,2%, conversion rate +0,20 điểm % | Lưu lượng có hỗ trợ kết quả kinh doanh không? |

Đầu ra đạt không tự động chứng minh kết quả kinh doanh sẽ tăng. Kết quả tìm kiếm tăng cũng không đảm bảo doanh thu tăng nếu sản phẩm hết hàng, giá không cạnh tranh hoặc quy trình chuyển đổi có vấn đề.

## 7. Đánh giá kết quả so với mục tiêu

### Bảng KPI nghiệm thu

| KPI | Mục tiêu | Kết quả | Trạng thái | Nhận xét |
|---|---:|---:|---|---|
| Search clicks | +12% | +15,0% | Đạt | Vượt mục tiêu 3 điểm phần trăm |
| Non-brand clicks | +15% | +18,0% | Đạt | Tăng trưởng đến từ nhóm truy vấn không thương hiệu |
| Impressions | +8% | +10,0% | Đạt | Phạm vi hiển thị tăng |
| Organic qualified leads | +15% | +23,2% | Đạt | Vượt mục tiêu; cần xem xét ảnh hưởng tồn kho và quảng cáo |
| URL ưu tiên indexable | Ít nhất 95% | 95% | Đạt | 114/120 URL; cần lưu danh sách 6 ngoại lệ |
| Lỗi crawl nghiêm trọng | Không quá 10 | 8 | Đạt | Còn 8 lỗi cần được phân loại và theo dõi |
| URL mẫu mobile đạt CWV | Ít nhất 70% | 72% | Đạt | 36/50 URL mẫu; tiếp tục theo dõi field data |

Theo dữ liệu tổng hợp, tất cả KPI định lượng đã đạt ngưỡng được phê duyệt. Tuy nhiên, nghiệm thu cuối cùng còn phụ thuộc vào việc kiểm tra bằng chứng đầu ra, tính hợp lệ của danh sách URL, việc xử lý ngoại lệ và chất lượng bàn giao. Không nên chỉ đánh dấu đạt dựa trên bảng tổng hợp nếu thiếu báo cáo crawl, danh sách URL hoặc nguồn dữ liệu gốc.

### Diễn giải theo nhóm trang

- **Danh mục:** clicks tăng 20%, impressions tăng 10% và average position cải thiện 1,7 vị trí. Đây là nhóm có kết quả nổi bật; cần kiểm tra những danh mục nào đóng góp chính và liệu mức tăng có tập trung vào một vài URL.
- **Bài hướng dẫn:** clicks tăng 5%, thấp hơn mức tăng tổng thể; vị trí cải thiện 0,6. Nội dung mới có thể cần thêm thời gian để tích lũy tín hiệu. Cần xem từng chủ đề, truy vấn và mức độ đáp ứng ý định.
- **Sản phẩm:** clicks tăng 16,25%, impressions tăng 16%. Tồn kho cải thiện có thể giúp trải nghiệm và chuyển đổi; cần tách ảnh hưởng kinh doanh khỏi đóng góp của SEO.

### Diễn giải theo truy vấn

Non-brand clicks tăng 18%, vượt mục tiêu và cho thấy mức tăng không chỉ dựa vào nhu cầu tìm kiếm thương hiệu. Tuy nhiên, brand impressions tăng 10% trong khi brand clicks không đổi, khiến CTR giảm từ 4,00% xuống 3,64%. Cần kiểm tra phân phối truy vấn, vị trí, quảng cáo và SERP thương hiệu để hiểu lý do.

## 8. Kiểm tra bằng chứng trước khi ký nghiệm thu

Người nghiệm thu cần kiểm tra nguồn gốc và phạm vi của từng bằng chứng.

### Bằng chứng kỹ thuật

- Báo cáo crawl trước/sau với cùng cấu hình, user-agent, phạm vi URL và giới hạn tốc độ.
- Danh sách 120 URL ưu tiên, canonical hiện tại, status code, robots, indexability và sitemap.
- URL Inspection hoặc báo cáo phù hợp cho các URL quan trọng; ghi thời điểm kiểm tra vì trạng thái có thể thay đổi.
- Log hoặc bằng chứng kiểm tra các lỗi crawl nghiêm trọng đã đóng.
- Báo cáo Core Web Vitals/RUM, số URL mẫu, nguồn field data và khoảng thời gian.
- Ticket, pull request, commit hoặc change log cho thay đổi template và cấu hình.

### Bằng chứng nội dung

- Danh sách 20 bài cập nhật và 8 URL mới.
- Bản đồ chủ đề/ý định tìm kiếm và lý do chọn từng URL.
- Người viết, người duyệt chuyên môn, ngày xuất bản và nguồn dữ liệu.
- Kiểm tra title, H1, nội dung chính, metadata, hình ảnh, liên kết và khả năng đọc trên mobile.
- Bằng chứng không có nội dung trùng lặp không cần thiết hoặc tuyên bố thiếu căn cứ.

### Bằng chứng liên kết nội bộ

- Ma trận URL nguồn, URL đích, anchor text và vị trí liên kết.
- Báo cáo crawl thể hiện liên kết được phát hiện và không dẫn tới URL lỗi.
- Danh sách trang còn thiếu liên kết theo ngữ cảnh cùng quyết định giữ, hợp nhất hoặc bổ sung.

### Bằng chứng đo lường

- Báo cáo Search Console và analytics đã xuất, ghi rõ property, bộ lọc và ngày lấy dữ liệu.
- Định nghĩa organic channel, qualified lead và key event.
- Đối soát một mẫu lead với CRM để xác nhận sự kiện và chất lượng.
- Dashboard có thể tái tạo số liệu trong bảng nghiệm thu.
- Ghi chú độ trễ dữ liệu, ngưỡng báo cáo, consent và các giới hạn của nền tảng.

## 9. Giới hạn đánh giá và quy kết tác động

Kết quả sau dự án là bằng chứng cho thấy KPI đã thay đổi trong kỳ đánh giá. Để khẳng định dự án tạo ra toàn bộ thay đổi đó, cần thiết kế đo lường có khả năng tách ảnh hưởng của các yếu tố khác. Trong tình huống này, có một số giới hạn quan trọng.

### Không có nhóm đối chứng ngẫu nhiên

Các thay đổi được triển khai trên nhiều template theo từng đợt. Không có nhóm URL được phân bổ ngẫu nhiên và giữ nguyên mọi điều kiện. Do đó, không thể xác định chính xác bao nhiêu phần trăm mức tăng clicks hoặc leads chỉ do dự án SEO.

Có thể tăng độ tin cậy bằng cách:

- So sánh cohort URL đã được tối ưu với nhóm URL tương đồng chưa triển khai, nếu có.
- Dùng chuỗi thời gian trước/sau và đánh dấu chính xác ngày phát hành từng hạng mục.
- Phân đoạn theo template, truy vấn, thiết bị và thị trường.
- Đối chiếu với dữ liệu cùng kỳ năm trước và xu hướng nhu cầu bên ngoài.
- Ghi rõ các thay đổi khác trong doanh nghiệp và SERP.

### Tồn kho và khả năng cung ứng thay đổi

Tỷ lệ sản phẩm có hàng tăng từ 91% lên 96%. Điều này có thể làm tăng khả năng người dùng tìm được sản phẩm có thể mua, cải thiện tỷ lệ chuyển đổi hoặc giảm tình trạng trang sản phẩm không đáp ứng nhu cầu. Đây là yếu tố kinh doanh có thể góp phần vào mức tăng leads.

Để phân tích sâu, cần so sánh sản phẩm luôn có hàng với sản phẩm thay đổi trạng thái tồn kho, đồng thời kiểm tra giá, khuyến mại và trang đích. Không quy toàn bộ mức tăng qualified leads cho SEO khi điều kiện cung ứng cũng cải thiện.

### Ngân sách quảng cáo và nhu cầu thương hiệu

Ngân sách quảng cáo tìm kiếm tăng 20%, đặc biệt ở chiến dịch thương hiệu. Quảng cáo có thể ảnh hưởng cách người dùng tương tác với SERP, mức độ nhận biết và phân phối truy vấn thương hiệu. Search clicks trong Search Console vẫn là clicks tự nhiên, nhưng hành vi tìm kiếm thương hiệu và tổng nhu cầu có thể chịu tác động của marketing.

Cần đối chiếu chi tiêu quảng cáo, impressions/clicks trả phí, xu hướng truy vấn thương hiệu và dữ liệu CRM. Không cộng clicks trả phí vào KPI organic.

### Khuyến mại của đối thủ

Khuyến mại trong hai tuần cuối có thể làm thay đổi CTR, mức giá cạnh tranh và quyết định mua. Tác động có thể khác nhau theo danh mục và sản phẩm. Nên lưu ảnh chụp SERP, giá và ưu đãi trong giai đoạn đó; xem các URL bị ảnh hưởng và không bị ảnh hưởng.

### So sánh hai kỳ không loại trừ mùa vụ

Baseline và kỳ sau đều có 28 ngày, nhưng không phải cùng kỳ năm trước. Việc so sánh giúp theo dõi trước/sau trong cùng năm, song không tự loại trừ mùa vụ hoặc biến động nhu cầu. Cần bổ sung dữ liệu cùng kỳ năm trước, dữ liệu xu hướng và các mốc kinh doanh để đánh giá độ bền của mức tăng.

### Độ trễ lập chỉ mục và tích lũy hiệu suất

Một số nội dung mới hoặc cập nhật có thể chưa được thu thập dữ liệu, lập chỉ mục hoặc tích lũy đủ impressions trong kỳ. Vì vậy, 28 ngày cuối dự án có thể chưa phản ánh đầy đủ hiệu quả dài hạn. Trạng thái indexability kỹ thuật và trạng thái được lập chỉ mục thực tế cần được báo cáo riêng.

### Không suy diễn quan hệ nhân quả từ tương quan

Nếu clicks tăng sau khi sửa title, điều đó chưa chứng minh title là nguyên nhân duy nhất. Nếu Core Web Vitals cải thiện cùng lúc với traffic, không thể tự kết luận cải thiện tốc độ đã làm thứ hạng tăng. Cần bằng chứng theo nhóm URL, thời điểm, mức thay đổi và các yếu tố thay thế.

## 10. Kết luận nghiệm thu mẫu

Với dữ liệu giả định trong tình huống, trạng thái phù hợp là **Đạt có điều kiện**.

Lý do:

- Tất cả KPI định lượng đã đạt hoặc vượt mục tiêu được phê duyệt.
- Các đầu ra chính về nội dung, kỹ thuật, liên kết nội bộ và đo lường đã được ghi nhận là hoàn thành.
- Còn 8 lỗi crawl nghiêm trọng cần phân loại, xử lý hoặc có chấp thuận giữ lại bằng văn bản.
- Còn 3 trường hợp canonical chưa phù hợp và 2 trang chưa có liên kết nội bộ theo ngữ cảnh; cần owner và hạn xử lý rõ.
- Cần xác minh hồ sơ 6 URL được chủ đích giữ ngoài chỉ mục và lưu căn cứ cho từng URL.
- Các yếu tố tồn kho, quảng cáo, khuyến mại đối thủ và thiếu nhóm đối chứng làm giới hạn khả năng quy kết mức tăng cho riêng dự án SEO.

### Điều kiện để chuyển sang nghiệm thu cuối cùng

1. Có danh sách 8 lỗi crawl, mức độ, quyết định sửa/giữ và người chịu trách nhiệm.
2. Ba trường hợp canonical còn lại được kiểm tra và đóng hoặc có lý do ngoại lệ được phê duyệt.
3. Hai trang thiếu liên kết được đánh giá để bổ sung, hợp nhất hoặc ghi rõ lý do không cần liên kết.
4. Sáu URL không lập chỉ mục được xác nhận là chủ đích, đúng canonical và không chứa trang quan trọng bị loại nhầm.
5. Dashboard và báo cáo KPI được đối chiếu với nguồn dữ liệu gốc.
6. Chủ sở hữu website nhận kế hoạch theo dõi và xác nhận người phụ trách sau dự án.

Nếu các điều kiện này được hoàn tất và có bằng chứng, biên bản có thể chuyển sang “Đạt”. Nếu xuất hiện lỗi nghiêm trọng như trang sản phẩm chủ lực bị chặn lập chỉ mục hoặc số liệu KPI không thể tái tạo, cần mở lại đánh giá và không ký nghiệm thu cuối cùng cho tới khi xử lý.

## 11. Kế hoạch theo dõi 30–60–90 ngày

Kết thúc dự án không có nghĩa ngừng theo dõi. SEO cần thời gian để phát hiện lỗi hồi quy, xác định xu hướng và cập nhật nội dung khi nhu cầu thay đổi.

### Ngày 1–30: Ổn định và xác minh

| Hạng mục | Chỉ số/tín hiệu | Tần suất | Owner | Hành động khi có vấn đề |
|---|---|---|---|---|
| Crawl và indexability | Status, canonical, robots, URL Inspection và sitemap | Hàng tuần | Technical SEO | Mở ticket P0/P1 nếu URL ưu tiên bị chặn hoặc trả lỗi |
| Tracking | Organic sessions, qualified leads, event coverage | Hàng tuần | Analytics | Kiểm tra tag, consent, attribution và đối soát CRM |
| Search performance | Clicks, impressions, CTR và vị trí theo URL/query | Hàng tuần | SEO Analyst | Phân đoạn nếu giảm liên tục hoặc có nhóm URL giảm bất thường |
| Core Web Vitals | LCP, INP, CLS theo field data và template | Hai tuần/lần | Frontend + SEO | Kiểm tra RUM, lỗi JS và hồi quy sau deploy |
| Ngoại lệ nghiệm thu | 8 lỗi crawl, 3 canonical, 2 trang thiếu link, 6 URL ngoài chỉ mục | Hàng tuần đến khi đóng | Project Owner | Cập nhật trạng thái, bằng chứng và hạn |

Đầu ra giai đoạn: báo cáo ổn định sau triển khai, danh sách ngoại lệ đã đóng hoặc được chấp thuận và xác nhận dashboard hoạt động.

### Ngày 31–60: Đánh giá hiệu suất theo nhóm

| Hạng mục | Chỉ số/tín hiệu | Tần suất | Owner | Hành động |
|---|---|---|---|---|
| Nội dung mới/cập nhật | Index status, impressions, clicks, truy vấn và phản hồi người dùng | Hai tuần/lần | Content SEO | Cập nhật nội dung khi có khoảng trống bằng chứng hoặc ý định |
| Non-brand | Clicks, impressions, CTR và vị trí theo topic cluster | Hàng tuần | SEO Analyst | Xác định chủ đề tăng/giảm và URL đóng góp |
| Danh mục/sản phẩm | Organic landing sessions, leads, tồn kho và conversion rate | Hàng tuần | SEO + E-commerce | Phân tích cùng dữ liệu giá, tồn kho và ưu đãi |
| Internal links | Trang mồ côi, depth, link errors và click path | Hàng tháng | Technical SEO | Bổ sung liên kết theo ngữ cảnh và sửa URL lỗi |
| Thị trường | Brand/non-brand demand, đối thủ và SERP | Hàng tháng | SEO Lead | Điều chỉnh kế hoạch theo nhu cầu và thay đổi SERP |

Đầu ra giai đoạn: báo cáo hiệu suất theo cụm nội dung và đề xuất tối ưu tiếp theo, kèm bằng chứng theo URL/truy vấn.

### Ngày 61–90: Đánh giá độ bền và lập kế hoạch quý tiếp theo

| Hạng mục | Chỉ số/tín hiệu | Tần suất | Owner | Hành động |
|---|---|---|---|---|
| KPI kinh doanh | Qualified leads, conversion rate và chất lượng lead | Hàng tháng | Marketing + Sales Ops | Đối soát CRM và đánh giá đóng góp organic |
| KPI tìm kiếm | Clicks, impressions, CTR, non-brand và phân đoạn trang | Hàng tháng | SEO Lead | So sánh với baseline, cùng kỳ năm trước nếu có |
| Chất lượng kỹ thuật | Indexability, crawl errors, CWV và lỗi sau deploy | Hàng tháng | Technical SEO | Đưa lỗi hồi quy vào backlog theo mức độ |
| Chất lượng nội dung | Độ đầy đủ, nguồn, cập nhật, cannibalization và hiệu suất | Hàng tháng | Content Lead | Làm mới, hợp nhất hoặc mở rộng nội dung có căn cứ |
| Kế hoạch quý | Cơ hội, rủi ro, nguồn lực, ngân sách và mục tiêu | Cuối kỳ | SEO Lead + Sponsor | Đề xuất roadmap mới và tiêu chí đo |

Đầu ra giai đoạn: báo cáo 90 ngày, đánh giá mức độ bền vững của kết quả, danh sách rủi ro còn lại và roadmap quý tiếp theo.

## 12. Ngưỡng cảnh báo và quy trình phản ứng

Ngưỡng cảnh báo cần được điều chỉnh theo quy mô và độ biến động thực tế của website. Có thể dùng ngưỡng khởi điểm sau, sau đó hiệu chỉnh bằng dữ liệu lịch sử.

| Tín hiệu | Ngưỡng cảnh báo gợi ý | Kiểm tra đầu tiên | Người nhận cảnh báo |
|---|---|---|---|
| Search clicks | Giảm trên 15% so với cùng kỳ 28 ngày hoặc giảm liên tục hai tuần ở nhóm URL trọng yếu | Search Console theo query/page/device; kiểm tra filter và dữ liệu hoàn tất | SEO Lead |
| Organic sessions | Giảm trên 15% trong khi Search clicks không giảm tương ứng | Analytics tag, consent, channel grouping, redirect | Analytics Owner |
| URL ưu tiên indexable | Tỷ lệ giảm dưới 95% hoặc một URL kinh doanh trọng yếu bị loại ngoài ý muốn | URL Inspection, robots, canonical, status | Technical SEO |
| Crawl errors nghiêm trọng | Tăng trên 20% so với baseline hoặc xuất hiện lỗi 5xx diện rộng | Log, server status, CDN và deploy gần nhất | Dev/IT |
| Mobile CWV | Tỷ lệ URL đạt giảm dưới 70% hoặc LCP/INP xấu đi rõ theo template | RUM, CrUX, waterfall và JS errors | Frontend Owner |
| Qualified leads | Giảm trên 15% trong khi sessions ổn định | Form, CRM mapping, CTA, chất lượng lead và tồn kho | Marketing + Analytics |

Không tự động kết luận có sự cố chỉ vì một ngày biến động. Với ngưỡng theo 28 ngày, cần xem mức độ, phạm vi và tính liên tục. Lỗi chặn crawl, trang sản phẩm chủ lực trả 5xx hoặc tracking ngừng ghi nhận có thể cần phản ứng ngay dù chưa đủ thời gian quan sát xu hướng.

### Quy trình phản ứng

1. Ghi nhận thời điểm, nguồn cảnh báo, phạm vi URL và chỉ số bị ảnh hưởng.
2. Xác nhận dữ liệu và bộ lọc; loại trừ lỗi báo cáo.
3. Phân đoạn theo URL, query, device, country và template.
4. Đối chiếu change log, deploy, nội dung, giá, tồn kho, quảng cáo và thay đổi SERP.
5. Mở giả thuyết, chỉ định owner và bằng chứng cần thu thập.
6. Thực hiện sửa có kiểm soát, ghi phiên bản và chuẩn bị rollback khi cần.
7. Kiểm tra sau sửa, cập nhật ticket và theo dõi KPI.

## 13. Mẫu báo cáo nghiệm thu

Sử dụng cấu trúc sau để báo cáo cho sponsor và các nhóm liên quan.

```text
BÁO CÁO NGHIỆM THU DỰ ÁN SEO

1. Thông tin dự án
- Tên dự án:
- Website/thị trường:
- Thời gian:
- Phạm vi URL:
- Project owner:
- Ngày báo cáo:

2. Mục tiêu và phạm vi
- Mục tiêu đã phê duyệt:
- Workstream:
- Nội dung ngoài phạm vi:

3. Kết quả KPI
- KPI / baseline / target / actual / delta / status:
- Nguồn dữ liệu:
- Khoảng thời gian và bộ lọc:

4. Đầu ra và bằng chứng
- Technical SEO:
- Nội dung:
- Liên kết nội bộ:
- Đo lường:
- Link/ticket/evidence:

5. Đánh giá và giới hạn
- Kết quả đã xác nhận:
- Yếu tố có thể góp phần:
- Giới hạn quy kết:
- Rủi ro còn lại:

6. Trạng thái nghiệm thu
- Đạt / Đạt có điều kiện / Chưa đạt:
- Điều kiện còn mở:
- Owner và hạn:

7. Kế hoạch theo dõi
- KPI và ngưỡng cảnh báo:
- Tần suất:
- Owner:
- Mốc 30/60/90 ngày:

8. Quyết định và xác nhận
- Sponsor:
- Project owner:
- Ngày xác nhận:
```

### Ví dụ tóm tắt điều hành

Trong 12 tuần, dự án SEO đã triển khai audit và sửa kỹ thuật cho 120 URL ưu tiên, cập nhật 20 bài, xuất bản 8 nội dung mới, cải thiện liên kết nội bộ và chuẩn hóa báo cáo. So với baseline 28 ngày, Search clicks tăng 15%, non-brand clicks tăng 18%, impressions tăng 10%, organic sessions tăng 12% và qualified leads tăng 23,2%. Tỷ lệ URL ưu tiên indexable đạt 95%, lỗi crawl nghiêm trọng giảm từ 36 xuống 8, còn tỷ lệ URL mẫu mobile đạt Core Web Vitals tăng từ 48% lên 72%. Tất cả KPI định lượng đã đạt ngưỡng phê duyệt. Đề xuất nghiệm thu có điều kiện do còn 8 lỗi crawl cần phân loại, 3 trường hợp canonical, 2 trang thiếu liên kết theo ngữ cảnh và 6 URL được giữ ngoài chỉ mục cần hồ sơ xác nhận. Mức tăng sau dự án chưa thể quy hoàn toàn cho SEO vì tồn kho cải thiện, ngân sách quảng cáo tăng, đối thủ khuyến mại và không có nhóm đối chứng ngẫu nhiên. Nhóm sẽ đóng ngoại lệ, xác minh dashboard và tiếp tục theo dõi KPI trong 30–60–90 ngày, tập trung vào non-brand, bài hướng dẫn, mobile và qualified leads.

## 14. Sơ đồ nghiệm thu và theo dõi

```mermaid
flowchart TD
    A[Chốt phạm vi và KPI đã phê duyệt] --> B[Thu thập baseline và dữ liệu kỳ sau]
    B --> C[Kiểm tra định nghĩa, bộ lọc và nguồn]
    C --> D[Đối chiếu KPI với mục tiêu]
    D --> E[Kiểm tra đầu ra và bằng chứng]
    E --> F[Đánh giá ngoại lệ và rủi ro]
    F --> G[Phân tích yếu tố gây nhiễu và giới hạn quy kết]
    G --> H{Đủ điều kiện nghiệm thu?}
    H -- Chưa --> I[Giao owner, hạn và tiêu chí đóng]
    I --> E
    H -- Có điều kiện --> J[Biên bản nghiệm thu có điều kiện]
    H -- Đạt --> K[Biên bản nghiệm thu]
    J --> L[Kế hoạch theo dõi 30-60-90 ngày]
    K --> L
    L --> M[Dashboard, cảnh báo và rà soát định kỳ]
    M --> N[Roadmap SEO tiếp theo]
```

## 15. Checklist trước khi ký nghiệm thu

### Phạm vi và đầu ra

- [ ] Phạm vi website, thị trường, URL và workstream khớp tài liệu phê duyệt.
- [ ] Các đầu ra kỹ thuật, nội dung, liên kết và đo lường có danh sách cụ thể.
- [ ] Các thay đổi ngoài phạm vi được ghi thành change request hoặc loại khỏi nghiệm thu.
- [ ] Có người phụ trách và bằng chứng cho từng đầu ra.

### KPI và dữ liệu

- [ ] Baseline và kỳ sau có cùng số ngày hoặc có giải thích rõ khác biệt.
- [ ] Property, bộ lọc, quốc gia, thiết bị và định nghĩa chỉ số nhất quán.
- [ ] Phần trăm thay đổi và điểm phần trăm được tính đúng.
- [ ] Clicks, sessions, leads và conversion rate không bị đánh đồng.
- [ ] Dashboard có thể tái tạo số liệu từ nguồn gốc.
- [ ] Các KPI đạt/chưa đạt được báo cáo đầy đủ, không chỉ chọn số tích cực.

### Chất lượng kỹ thuật và nội dung

- [ ] URL ưu tiên có status, canonical, robots và indexability phù hợp.
- [ ] Lỗi crawl còn lại có mức độ, owner và hạn.
- [ ] Các URL ngoài chỉ mục có lý do và phê duyệt.
- [ ] Nội dung đã được duyệt, có nguồn và không chứa tuyên bố thiếu căn cứ.
- [ ] Liên kết nội bộ hoạt động, đúng ngữ cảnh và không tạo vòng lặp hoặc trang lỗi.
- [ ] Core Web Vitals được báo cáo đúng nguồn field/lab và phạm vi mẫu.

### Giới hạn và kế hoạch tiếp theo

- [ ] Yếu tố gây nhiễu như mùa vụ, quảng cáo, tồn kho và đối thủ được nêu.
- [ ] Kết luận không quy toàn bộ thay đổi cho SEO khi chưa có bằng chứng nhân quả.
- [ ] Trạng thái nghiệm thu và điều kiện còn mở được ghi rõ.
- [ ] Kế hoạch 30–60–90 ngày có KPI, nguồn, owner và tần suất.
- [ ] Ngưỡng cảnh báo và quy trình phản ứng được thống nhất.
- [ ] Chủ sở hữu website xác nhận người nhận trách nhiệm sau dự án.

## 16. Rubric đánh giá capstone

| Tiêu chí | Trọng số | Đạt tốt khi |
|---|---:|---|
| Tính KPI và kiểm tra dữ liệu | 20% | Tính đúng delta, phần trăm và điểm phần trăm; nêu nguồn và định nghĩa |
| Đánh giá đầu ra và nghiệm thu | 20% | Đối chiếu đầy đủ workstream, bằng chứng và ngoại lệ |
| Phân tích kết quả SEO | 15% | Phân đoạn theo truy vấn, loại trang và chỉ số, giải thích đúng giới hạn |
| Giới hạn quy kết | 20% | Nhận diện yếu tố gây nhiễu, phân biệt tương quan và nhân quả |
| Kế hoạch theo dõi | 15% | Có mốc 30–60–90, KPI, owner, tần suất và ngưỡng hành động |
| Báo cáo điều hành | 10% | Rõ trạng thái, bằng chứng, rủi ro và quyết định cần thiết |

Bài làm không đạt nếu chỉ tuyên bố KPI tăng nên dự án thành công, bỏ qua bằng chứng đầu ra, hoặc khẳng định SEO tạo ra toàn bộ mức tăng leads mà không xem yếu tố gây nhiễu. Bài làm tốt cho phép người khác tái tạo phép tính, kiểm tra nguồn và hiểu điều kiện của quyết định nghiệm thu.

## 17. Lỗi thường gặp khi nghiệm thu dự án SEO

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ báo cáo traffic tổng | Che khuất nhóm trang hoặc truy vấn không đạt | Phân đoạn theo URL, query, device, market và loại trang |
| So sánh kỳ không tương đương | Kết quả có thể bị mùa vụ hoặc số ngày làm sai lệch | Chuẩn hóa cửa sổ và bổ sung so sánh cùng kỳ năm trước |
| Dùng điểm phần trăm như phần trăm tương đối | Diễn giải sai mức thay đổi tỷ lệ | Báo cáo cả tỷ lệ gốc và chênh lệch điểm phần trăm |
| Coi indexable là đã được lập chỉ mục | Đánh giá quá mức trạng thái tìm kiếm | Báo cáo riêng điều kiện kỹ thuật và trạng thái index thực tế |
| Coi số lượng nội dung là chất lượng | Khuyến khích xuất bản nhiều nhưng thiếu giá trị | Kiểm tra độ phù hợp, nguồn, tính nguyên bản và phản hồi |
| Đóng ticket khi chưa có kiểm thử | Lỗi có thể tái xuất hiện hoặc chưa được sửa | Dùng tiêu chí nghiệm thu và bằng chứng sau triển khai |
| Quy toàn bộ kết quả cho dự án | Bỏ qua tồn kho, quảng cáo, thị trường và đối thủ | Nêu giới hạn và dùng cohort/chuỗi thời gian khi có thể |
| Ngừng theo dõi ngay sau khi ký | Không phát hiện hồi quy hoặc kết quả suy giảm | Duy trì dashboard, cảnh báo và lịch 30–60–90 ngày |

## Kết luận

Nghiệm thu dự án SEO cần kết hợp bằng chứng đầu ra, thay đổi KPI và đánh giá giới hạn. Bảng trước/sau cho biết kết quả quan sát được; phân đoạn theo truy vấn và nhóm trang cho biết kết quả đến từ đâu; kiểm tra kỹ thuật và nội dung chứng minh các hạng mục đã được triển khai; phân tích yếu tố gây nhiễu giúp tránh quy kết quá mức. Khi trạng thái nghiệm thu đi kèm danh sách ngoại lệ, người chịu trách nhiệm và kế hoạch theo dõi 30–60–90 ngày, dự án có thể được bàn giao rõ ràng và kết quả SEO tiếp tục được quản trị sau khi giai đoạn triển khai kết thúc.
