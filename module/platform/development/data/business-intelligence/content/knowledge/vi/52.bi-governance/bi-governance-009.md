# Định kỳ rà soát, hợp nhất và ngừng báo cáo không còn giá trị

## 1. Vì sao cần quản lý vòng đời báo cáo?

Khi BI phát triển, số lượng dashboard, workbook, báo cáo định kỳ và file xuất thường tăng nhanh. Một nhóm có thể tạo báo cáo mới để trả lời một câu hỏi cụ thể, sau đó một nhóm khác tạo báo cáo gần giống với bộ lọc hoặc cách trình bày khác. Theo thời gian, tổ chức có nhiều báo cáo cùng tên, KPI khác định nghĩa, owner không còn làm việc hoặc dữ liệu không được cập nhật.

Danh mục báo cáo lớn không đồng nghĩa với năng lực phân tích tốt. Quá nhiều báo cáo khiến người dùng khó tìm đúng nguồn, làm tăng chi phí refresh và bảo trì, gây nhầm lẫn giữa số liệu chính thức và bản tự xây dựng. Báo cáo cũ vẫn được gửi qua email hoặc lưu trong bookmark có thể tiếp tục ảnh hưởng quyết định dù không còn ai chịu trách nhiệm.

Rà soát định kỳ giúp tổ chức quyết định báo cáo nào cần giữ, cải tiến, hợp nhất, deprecate hoặc retire. Mục tiêu là duy trì một danh mục dễ tìm, đáng tin cậy, có owner và phục vụ quyết định thực tế.

Trong chương **Quản trị BI** của module **BUSINESS_INTELLIGENCE**, hoạt động này kết nối quản trị danh mục, chất lượng dữ liệu, phân phối báo cáo và quản lý thay đổi. Việc ngừng báo cáo phải dựa trên bằng chứng sử dụng, giá trị nghiệp vụ, dependency và nghĩa vụ lưu trữ.

Sau bài học, bạn có thể:

- Lập danh mục và kiểm kê portfolio báo cáo.
- Đánh giá mức sử dụng, giá trị, chất lượng, rủi ro và chi phí vận hành.
- Nhận diện báo cáo trùng lặp hoặc có thể hợp nhất.
- Chọn quyết định giữ, cải tiến, hợp nhất, deprecate hoặc retire.
- Lập kế hoạch chuyển người dùng sang báo cáo thay thế.
- Bảo toàn lịch sử, bằng chứng và dữ liệu cần lưu.
- Quản lý owner, phê duyệt, thông báo và thời điểm ngừng.
- Đo lường hiệu quả sau khi tinh gọn danh mục.

## 2. Phân biệt rà soát, hợp nhất, deprecate và retire

| Hoạt động | Ý nghĩa | Trạng thái sau xử lý |
|---|---|---|
| Review | Đánh giá định kỳ giá trị và tình trạng báo cáo | Giữ nguyên hoặc có quyết định tiếp theo |
| Improve | Sửa nội dung, chất lượng, trải nghiệm hoặc vận hành | Tiếp tục sử dụng |
| Consolidate | Gộp nội dung trùng lặp vào một báo cáo hoặc sản phẩm chung | Một báo cáo chính thay cho nhiều bản |
| Deprecate | Thông báo báo cáo sắp ngừng và yêu cầu chuyển đổi | Chỉ duy trì trong thời gian chuyển tiếp |
| Retire | Ngừng cung cấp, refresh hoặc quyền truy cập theo kế hoạch | Đã ngừng sử dụng, metadata/lịch sử được lưu theo chính sách |

Deprecate và retire không phải cùng một thời điểm. Deprecation tạo khoảng chuyển tiếp để người dùng tìm và xác nhận báo cáo thay thế. Retire là hành động kết thúc sau khi dependency và nghĩa vụ lưu trữ đã được xử lý.

## 3. Xác định phạm vi portfolio cần rà soát

Portfolio báo cáo gồm các sản phẩm mà người dùng dựa vào để xem, phân tích, phân phối hoặc ra quyết định:

- Dashboard và report trên Power BI, Tableau, Looker hoặc Looker Studio.
- Workbook Excel và Google Sheets có công thức, pivot hoặc kết nối dữ liệu.
- Báo cáo PDF, CSV hoặc spreadsheet được gửi định kỳ.
- Báo cáo nhúng trong ứng dụng hoặc cổng thông tin nội bộ.
- Báo cáo cá nhân hoặc nhóm tự tạo nhưng được dùng trong quy trình nghiệp vụ.
- Bản sao, bản thử nghiệm và báo cáo cũ còn được chia sẻ.

Không chỉ kiểm kê nội dung trong BI workspace. Một file tải xuống hoặc spreadsheet tham chiếu dữ liệu từ dashboard cũng có thể là consumer phụ thuộc. Cần xác định ranh giới kiểm kê và ghi rõ những loại tài sản chưa thể quan sát tự động.

### 3.1. Chọn chu kỳ rà soát

Tần suất nên dựa trên mức độ quan trọng và tốc độ thay đổi:

| Loại báo cáo | Chu kỳ gợi ý |
|---|---|
| Báo cáo điều hành hoặc chốt sổ | Rà soát hằng quý hoặc khi KPI/quy trình thay đổi |
| Báo cáo vận hành thường xuyên | Rà soát mỗi 6 tháng |
| Báo cáo ít dùng hoặc thử nghiệm | Rà soát mỗi 6–12 tháng |
| Báo cáo có dữ liệu nhạy cảm/quyền đặc biệt | Rà soát theo chính sách bảo mật và khi quyền thay đổi |
| Báo cáo theo chiến dịch/mùa vụ | Rà soát sau khi chiến dịch kết thúc |

Đây là lịch tham khảo. Chủ sở hữu dữ liệu và BI governance cần quy định chu kỳ chính thức theo chính sách, kỳ tài chính và nghĩa vụ lưu trữ của tổ chức.

## 4. Kiểm kê và chuẩn hóa thông tin báo cáo

Trước khi đánh giá, tập hợp metadata của mỗi báo cáo vào catalog hoặc bảng kiểm kê dùng chung.

| Trường | Mục đích |
|---|---|
| report_id | Mã định danh ổn định |
| report_name | Tên báo cáo |
| platform/workspace | Nền tảng và vị trí |
| business_domain | Sales, Finance, Marketing, Operations... |
| purpose | Câu hỏi hoặc quyết định mà báo cáo hỗ trợ |
| audience | Nhóm người dùng mục tiêu |
| report_owner | Người chịu trách nhiệm nội dung |
| technical_owner | Người chịu trách nhiệm kỹ thuật |
| metric_ids | KPI được sử dụng |
| upstream_assets | Nguồn, model và pipeline |
| downstream_consumers | Báo cáo, file hoặc quy trình phụ thuộc |
| refresh_frequency | Tần suất cập nhật |
| last_successful_refresh | Lần cập nhật thành công gần nhất |
| last_accessed_at | Lần sử dụng gần nhất có thể quan sát |
| lifecycle_status | Active, Review, Deprecated, Retired |
| sensitivity | Mức độ nhạy cảm |
| retention_rule | Chính sách lưu giữ liên quan |

Mỗi báo cáo cần có một owner còn hiệu lực. Nếu owner đã chuyển vai trò hoặc rời tổ chức, gán owner tạm thời và yêu cầu domain xác nhận người thay thế trước khi quyết định ngừng.

### 4.1. Không nhầm báo cáo với bản sao

Hai report có tên giống nhau chưa chắc trùng mục đích. Ngược lại, hai report có tên khác nhau vẫn có thể dùng cùng KPI, cùng dữ liệu và cùng audience.

So sánh theo:

- Câu hỏi nghiệp vụ và quyết định được hỗ trợ.
- Metric definition và grain.
- Date dimension, filter mặc định và phạm vi dữ liệu.
- Phân khúc, drill path và mức chi tiết.
- Người dùng và lịch phân phối.
- Nguồn, model và logic tính toán.

Không hợp nhất hai báo cáo chỉ vì tổng KPI giống nhau trong một tháng mẫu. Chúng có thể khác quy tắc ngày, quyền, lịch sử hoặc mức chi tiết.

## 5. Đo lường mức sử dụng

Mức sử dụng là một tín hiệu quan trọng, nhưng không tự nó xác định giá trị. Một báo cáo họp điều hành có thể chỉ được mở vài lần mỗi tháng nhưng hỗ trợ quyết định có tác động lớn. Một dashboard có nhiều lượt xem có thể chỉ được mở tự động hoặc không còn được dùng để ra quyết định.

### 5.1. Các chỉ số sử dụng

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Active viewers | Số người dùng duy nhất trong kỳ | Dùng danh tính đã khử định danh nếu phù hợp |
| View sessions | Số phiên xem | Một người có thể tạo nhiều phiên |
| Returning viewers | Người dùng quay lại qua nhiều kỳ | Phản ánh mức sử dụng lặp lại |
| Last meaningful use | Lần sử dụng có ý nghĩa gần nhất | Phân biệt mở tự động với tương tác |
| Exports/downloads | Lượt xuất file | Có thể cho thấy quy trình phụ thuộc |
| Scheduled deliveries | Lịch gửi và người nhận | Một báo cáo ít mở vẫn có thể quan trọng |
| Embedded usage | Mức sử dụng qua ứng dụng nhúng | Có thể không hiện đầy đủ trong log của BI |
| Downstream references | Số file/quy trình tham chiếu | Cần kiểm tra dependency ngoài nền tảng |

Chọn cửa sổ quan sát phù hợp, thường là 90 hoặc 180 ngày, đồng thời xem xét chu kỳ mùa vụ và kỳ báo cáo. Với báo cáo quý hoặc năm, cửa sổ 30 ngày có thể đánh giá sai mức sử dụng.

### 5.2. Ví dụ truy vấn log sử dụng

Giả sử hệ thống có bảng audit.report_usage với các trường report_id, user_key, event_type và event_at:

~~~sql
SELECT
  report_id,
  COUNT(DISTINCT user_key) AS active_viewers,
  SUM(CASE WHEN event_type = 'VIEW' THEN 1 ELSE 0 END) AS view_events,
  SUM(CASE WHEN event_type = 'EXPORT' THEN 1 ELSE 0 END) AS export_events,
  MAX(event_at) AS last_event_at
FROM audit.report_usage
WHERE event_at >= :window_start
  AND event_at < :window_end
GROUP BY report_id;
~~~

Đây là truy vấn minh họa; tên bảng, event type, tham số ngày và cách đếm session tùy nền tảng. Log có thể không bao gồm file đã tải xuống, bản gửi qua email hoặc ứng dụng nhúng. Cần kết hợp telemetry với xác nhận từ owner và người dùng.

Không dùng user_key dạng định danh cá nhân rộng rãi trong báo cáo portfolio nếu không cần. Tổng hợp hoặc giả danh dữ liệu sử dụng theo chính sách quyền riêng tư của tổ chức.

## 6. Đánh giá giá trị nghiệp vụ

Giá trị của báo cáo không chỉ nằm ở số lượt xem. Hãy hỏi báo cáo hỗ trợ quyết định hoặc nghĩa vụ nào:

- Có phục vụ chốt sổ, kiểm toán hoặc tuân thủ không?
- Có hỗ trợ quyết định điều hành, ngân sách hoặc phân bổ nguồn lực không?
- Có giúp theo dõi SLA, rủi ro hoặc hoạt động vận hành trọng yếu không?
- Có là nguồn KPI chính thức đã được chứng nhận không?
- Có phục vụ một nhóm nhỏ nhưng có trách nhiệm đặc biệt không?
- Có thể thay thế bằng báo cáo khác mà không mất chức năng quan trọng không?

### 6.1. Cấp độ quan trọng

| Cấp | Mô tả | Ví dụ |
|---|---|---|
| Critical | Bắt buộc cho quyết định trọng yếu, chốt sổ hoặc kiểm soát | Finance close, risk/compliance |
| High | Hỗ trợ quy trình nghiệp vụ quan trọng | Sales operations daily |
| Medium | Hỗ trợ phân tích và lập kế hoạch | Channel performance |
| Low | Tham khảo, thử nghiệm hoặc ít ảnh hưởng | Bản phân tích cá nhân cũ |

Một báo cáo có ít người xem nhưng được dùng trong kiểm toán, chốt sổ hoặc quy trình pháp lý không nên bị retire chỉ vì usage thấp. Xác định owner và nghĩa vụ trước khi đánh giá.

## 7. Đánh giá chất lượng và chi phí vận hành

Một báo cáo có thể được sử dụng nhiều nhưng không đáng tin cậy. Ngược lại, báo cáo đúng số nhưng tốn nhiều công sức duy trì hoặc phụ thuộc vào một người có thể cần cải tiến.

Đánh giá:

- KPI có định nghĩa rõ và được phê duyệt không?
- Data lineage có truy vết được không?
- Refresh có đáp ứng SLA không?
- Có lỗi lặp lại hoặc chênh lệch với nguồn chuẩn không?
- Có nhiều công thức tính cùng một metric ở các nơi không?
- Có dùng nguồn dữ liệu hoặc connector sắp ngừng không?
- Có chi phí license, compute, extract hoặc vận hành thủ công đáng kể không?
- Có rủi ro quyền truy cập hoặc dữ liệu nhạy cảm không?

Ghi nhận chi phí tương đối theo tần suất refresh, thời gian hỗ trợ, độ phức tạp và tài nguyên. Không cần quy đổi mọi yếu tố thành tiền ngay từ đầu, nhưng cần nhận diện tài sản có chi phí duy trì cao hơn giá trị tạo ra.

## 8. Scorecard đánh giá portfolio

Scorecard giúp sắp xếp ưu tiên rà soát, không thay thế quyết định của owner. Có thể chấm mỗi tiêu chí từ 1 đến 5, trong đó 5 là mức tích cực hơn.

| Tiêu chí | Trọng số | Điểm 5 thể hiện |
|---|---:|---|
| Giá trị/criticality nghiệp vụ | 25% | Hỗ trợ quyết định hoặc kiểm soát trọng yếu |
| Giá trị riêng biệt | 20% | Có mục đích rõ, khó thay thế bằng report khác |
| Độ tin cậy/chất lượng | 20% | KPI được duyệt, test và lineage đầy đủ |
| Mức sử dụng | 15% | Được audience mục tiêu sử dụng phù hợp chu kỳ |
| Quản trị và tuân thủ | 10% | Owner, quyền và retention rõ ràng |
| Khả năng duy trì | 10% | Refresh ổn định, chi phí và độ phức tạp hợp lý |

Công thức:

\[
\text{Score} = \sum_i \left(\frac{\text{Rating}_i}{5}
\times \text{Weight}_i\right)
\]

Kết quả nằm trong khoảng 20–100 nếu mọi tiêu chí được chấm từ 1 đến 5. Nếu tổ chức muốn dùng thang 0–100 đầy đủ, có thể cho phép điểm 0 với định nghĩa rõ.

### 8.1. Cách đọc điểm

Ngưỡng gợi ý để chọn tài sản cần thảo luận:

| Điểm | Hướng xử lý ban đầu |
|---:|---|
| 80–100 | Ưu tiên giữ và tiếp tục chứng nhận |
| 65–79 | Giữ hoặc cải tiến theo vấn đề cụ thể |
| 50–64 | Rà soát khả năng hợp nhất hoặc cải tiến |
| Dưới 50 | Điều tra sâu khả năng deprecate/retire |

Các ngưỡng là gợi ý nội bộ, cần hiệu chỉnh theo domain. Không tự động retire một report vì điểm thấp. Nghĩa vụ pháp lý, kiểm toán, lưu trữ, kiểm soát hoặc dependency trọng yếu là điều kiện chặn quyết định ngừng cho đến khi có owner phê duyệt.

### 8.2. Ví dụ tính điểm

Một báo cáo cũ có điểm:

| Tiêu chí | Rating | Trọng số | Điểm quy đổi |
|---|---:|---:|---:|
| Giá trị nghiệp vụ | 2 | 25 | 10 |
| Giá trị riêng biệt | 1 | 20 | 4 |
| Độ tin cậy | 2 | 20 | 8 |
| Mức sử dụng | 1 | 15 | 3 |
| Quản trị/tuân thủ | 1 | 10 | 2 |
| Khả năng duy trì | 2 | 10 | 4 |
| **Tổng** | | **100** | **31/100** |

Điểm thấp cho thấy cần điều tra và có thể deprecate, nhưng vẫn phải kiểm tra lịch gửi, file phụ thuộc, nghĩa vụ lưu trữ và owner trước khi quyết định.

## 9. Nhận diện báo cáo trùng lặp

Hai báo cáo có thể trùng hoàn toàn hoặc chỉ trùng một phần:

- Trùng mục đích: cùng trả lời một câu hỏi nghiệp vụ.
- Trùng KPI: dùng cùng chỉ số nhưng trình bày khác.
- Trùng dữ liệu: cùng nguồn, cùng grain và cùng bộ lọc.
- Trùng audience: phục vụ cùng nhóm người dùng.
- Trùng lịch phân phối: cùng gửi một nội dung theo hai kênh.
- Trùng logic: sao chép công thức và mapping ở nhiều nơi.

### 9.1. So sánh theo ma trận

| Thuộc tính | Report A | Report B | Nhận xét |
|---|---|---|---|
| Mục đích | Theo dõi doanh thu vùng | Theo dõi doanh thu vùng | Trùng |
| KPI | Net Revenue, Order Count | Net Revenue, Order Count | Trùng |
| Grain | Ngày + vùng | Ngày + vùng | Trùng |
| Date dimension | accounting_date | order_date | Cần chuẩn hóa trước khi gộp |
| Filter | Region, Channel | Region | B có thể là tập con |
| Audience | Sales managers | Regional managers | Có giao nhau |
| Refresh | Mỗi giờ | Hằng ngày | Có khác biệt SLA |
| Owner | Sales Ops | Regional BI | Cần thống nhất owner |

Không hợp nhất ngay khi phát hiện nhiều điểm giống nhau. Trước tiên phải giải quyết khác biệt về định nghĩa, ngày, quyền, freshness và mục đích.

### 9.2. Tạo nhóm ứng viên hợp nhất

Có thể nhóm report theo:

- Domain và mục đích.
- Metric IDs.
- Semantic model/data source.
- Grain và date dimension.
- Audience.
- Tần suất refresh và delivery.

Nhóm BI lập danh sách ứng viên, sau đó owner nghiệp vụ xác nhận báo cáo nào là bản chính và tính năng nào cần giữ.

## 10. Chọn hành động phù hợp

Sau khi thu thập bằng chứng, chọn một trong các quyết định:

| Quyết định | Khi phù hợp | Điều kiện |
|---|---|---|
| Keep | Giá trị cao, có audience và owner | Duy trì SLA, test và rà soát |
| Improve | Giá trị còn nhưng chất lượng/trải nghiệm yếu | Có backlog, owner và hạn xử lý |
| Consolidate | Có báo cáo trùng hoặc phân mảnh | Có bản đích đáp ứng nhu cầu và quyền |
| Deprecate | Có phương án thay thế, cần thời gian chuyển | Có thông báo, thời hạn và hỗ trợ |
| Retire | Không còn nhu cầu và không còn dependency/obligation | Đã phê duyệt, lưu trữ và kiểm tra quyền |

Không ép mọi báo cáo vào quyết định Keep hoặc Delete. Có thể giữ báo cáo trong thời gian ngắn để phục vụ mùa vụ, kỳ kiểm toán hoặc migration.

## 11. Quy trình hợp nhất báo cáo

Hợp nhất có nghĩa là chuyển người dùng và chức năng cần thiết sang một báo cáo hoặc sản phẩm chung. Không phải sao chép tất cả chart vào một dashboard lớn.

### Bước 1 — Chọn report đích

Chọn report có owner, metric contract, chất lượng, quyền và refresh phù hợp. Nếu không có bản nào đạt, cải tiến hoặc xây report đích trước khi retire các bản cũ.

### Bước 2 — Lập bảng mapping chức năng

| Nhu cầu hiện tại | Report nguồn | Cách xử lý trong report đích |
|---|---|---|
| KPI doanh thu theo vùng | Regional Sales | Giữ metric và thêm drill Region |
| So sánh theo kênh | Sales Overview | Dùng Channel filter chuẩn |
| Export theo tháng | Legacy workbook | Tạo export có kiểm soát |
| Quyền từng đơn vị | Regional Sales | Áp dụng row-level access đã kiểm thử |

### Bước 3 — Xác nhận metric và quyền

Đối soát công thức, date dimension, grain, filter và access scope. Người dùng cũ phải nhận được kết quả tương đương hoặc hiểu rõ điểm khác biệt có chủ đích.

### Bước 4 — Chạy song song

Trong khoảng chuyển tiếp, so sánh report cũ và report đích theo các kỳ, phân khúc và tài khoản đại diện. Ghi lại khác biệt và người phê duyệt.

### Bước 5 — Chuyển consumer

Cập nhật link, bookmark, subscription, tài liệu hướng dẫn, file tham chiếu và lịch gửi. Ghi nhận nhóm nào đã chuyển.

### Bước 6 — Deprecate bản cũ

Thông báo ngày ngừng, đặt banner hoặc mô tả thay thế, giới hạn tạo dependency mới và theo dõi truy cập còn lại.

## 12. Quy trình deprecate có thời hạn

Deprecation là giai đoạn thông báo và chuyển đổi trước khi retire.

Thông tin cần công bố:

- Report ID và tên báo cáo cũ.
- Lý do deprecate.
- Report đích hoặc cách lấy dữ liệu thay thế.
- Ngày bắt đầu deprecation.
- Ngày dự kiến retire.
- Owner hỗ trợ chuyển đổi.
- Các khác biệt về KPI, filter, quyền hoặc lịch gửi.
- Cách yêu cầu ngoại lệ nếu còn nhu cầu hợp lệ.

### 12.1. Ví dụ thông báo

~~~text
Thông báo: Regional Sales Legacy sẽ ngừng sử dụng

Báo cáo thay thế: Sales Overview — tab Regional
Ngày bắt đầu deprecation: 01/07/2026
Ngày dự kiến retire: 01/08/2026

Người dùng cần:
- Chuyển bookmark sang Sales Overview.
- Kiểm tra bộ lọc Region và accounting_date.
- Cập nhật spreadsheet hoặc lịch gửi đang tham chiếu báo cáo cũ.
- Liên hệ Report Owner nếu có quy trình chưa chuyển được.

Owner: Sales BI
~~~

Mốc ngày là ví dụ. Thời gian chuyển tiếp thực tế cần phù hợp lịch chốt số, chu kỳ nghiệp vụ và số lượng consumer.

### 12.2. Theo dõi mức độ chuyển đổi

Trong thời gian deprecation, theo dõi:

- Số user đã dùng report đích.
- Số subscription đã chuyển.
- Số file hoặc quy trình còn tham chiếu report cũ.
- Lượt truy cập report cũ sau ngày thông báo.
- Các yêu cầu ngoại lệ còn mở.

Nếu vẫn có người dùng hợp lệ, tìm hiểu nhu cầu trước khi ngừng. Có thể cần bổ sung chức năng cho report đích hoặc gia hạn deprecation.

## 13. Retire an toàn

Chỉ retire sau khi owner xác nhận không còn nhu cầu hoặc dependency chưa xử lý.

Checklist trước khi retire:

1. Xác nhận business owner và report owner phê duyệt.
2. Kiểm tra upstream/downstream dependency.
3. Kiểm tra subscription, scheduled export và email distribution.
4. Kiểm tra embedded report, API và spreadsheet tham chiếu.
5. Xác nhận người dùng đã chuyển sang phương án thay thế.
6. Xác định dữ liệu, snapshot, release note và bằng chứng cần lưu.
7. Kiểm tra retention, legal hold, audit và chính sách lưu trữ.
8. Thu hồi quyền truy cập và dừng refresh theo kế hoạch.
9. Cập nhật catalog sang Retired và ghi ngày hiệu lực.
10. Xác nhận liên kết cũ có thông báo thay thế hoặc xử lý phù hợp.

Không xóa bảng nguồn hoặc semantic model chỉ vì một dashboard đã retire. Các tài sản đó có thể còn được báo cáo khác sử dụng.

## 14. Lưu trữ, retention và audit

Retire report không đồng nghĩa xóa mọi dấu vết. Tùy chính sách, cần lưu:

- Bản phát hành cuối hoặc file đã công bố.
- Report ID, version và owner.
- Metric contract và data dictionary tại thời điểm ngừng.
- Release note và thông báo deprecation.
- Bằng chứng phê duyệt.
- Snapshot hoặc kết quả đối soát cần cho audit.
- Dependency đã xử lý và report thay thế.
- Ngày ngừng refresh, ngày thu hồi quyền và ngày retire.

### 14.1. Phân biệt archive và active

Archive phục vụ tra cứu lịch sử, audit hoặc tái lập kết quả; không nên tiếp tục xuất hiện như lựa chọn báo cáo đang hoạt động. Gắn trạng thái rõ ràng, giới hạn quyền và ghi chú data as of.

Không giữ bản archive lâu hơn hoặc ngắn hơn quy định của tổ chức. Retention phụ thuộc yêu cầu pháp lý, tài chính, hợp đồng và chính sách dữ liệu. Nếu có legal hold hoặc yêu cầu điều tra, không xóa tài sản liên quan cho đến khi người có thẩm quyền cho phép.

## 15. Quản lý dependency ngoài nền tảng BI

Một dashboard có thể không có lượt xem nhưng vẫn là nguồn cho spreadsheet, email hoặc ứng dụng khác. Vì vậy, trước khi retire cần rà soát cả dependency không được ghi tự động:

- URL được nhúng trong intranet hoặc ứng dụng.
- Workbook dùng connector hoặc export của report.
- Google Sheets/Excel lấy dữ liệu qua API hoặc file định kỳ.
- Scheduled email gửi cho nhóm lãnh đạo.
- Tài liệu quy trình có ảnh chụp hoặc liên kết report.
- Script tự động tải file hoặc đọc endpoint.

Gửi yêu cầu xác nhận đến owner của các quy trình liên quan và lưu phản hồi. Nếu không thể quan sát đầy đủ dependency, giữ thời gian deprecation dài hơn hoặc chọn disable có kiểm soát trước khi xóa hẳn.

## 16. Phân vai và phê duyệt

| Vai trò | Trách nhiệm |
|---|---|
| BI governance | Đặt chu kỳ, tiêu chí và theo dõi portfolio |
| Report owner | Đánh giá mục đích, audience và đề xuất quyết định |
| Business owner | Xác nhận giá trị và nhu cầu nghiệp vụ |
| Data/metric owner | Xác nhận định nghĩa KPI và nguồn dữ liệu |
| Technical owner | Kiểm tra dependency, refresh và khả năng retire |
| Security/Compliance | Xác nhận quyền, retention và nghĩa vụ kiểm soát |
| Consumer representative | Xác nhận chức năng cần giữ và khả năng chuyển |

### 16.1. Nguyên tắc phê duyệt

- Report owner đề xuất hành động.
- Business owner xác nhận giá trị và người dùng.
- Data/metric owner xác nhận tác động lên KPI.
- Technical owner xác nhận dependency và kế hoạch kỹ thuật.
- Security/Compliance xác nhận nghĩa vụ nếu có dữ liệu nhạy cảm hoặc yêu cầu lưu trữ.
- BI governance ghi quyết định và theo dõi thời hạn.

Không để người tạo report tự retire tài sản có người dùng hoặc nghĩa vụ quan trọng mà không có owner phê duyệt.

## 17. Đo lường hiệu quả tinh gọn portfolio

Sau mỗi chu kỳ, đo kết quả để biết hoạt động rà soát có cải thiện hệ thống không.

| Chỉ số | Cách đo | Mục tiêu |
|---|---|---|
| Active report count | Số report đang hoạt động | Hiểu quy mô portfolio |
| Duplicate report rate | Tỷ lệ report có mục đích/KPI trùng đáng kể | Giảm phân mảnh |
| Owner coverage | Tỷ lệ report có owner hợp lệ | Tăng trách nhiệm |
| Certified report ratio | Tỷ lệ report đáp ứng tiêu chí tin cậy | Tăng chất lượng |
| Deprecated migration rate | Tỷ lệ consumer chuyển sang report đích | Theo dõi chuyển đổi |
| Retired report count | Số report đã retire theo phê duyệt | Theo dõi vòng đời |
| Refresh cost | Tài nguyên hoặc thời gian refresh | Giảm tải vận hành |
| Support effort | Thời gian xử lý lỗi/yêu cầu | Giảm chi phí duy trì |
| Search success | Người dùng tìm được report phù hợp | Cải thiện khả năng khám phá |

Không đặt mục tiêu giảm số lượng report bằng mọi giá. Nếu portfolio giảm nhưng người dùng tạo nhiều spreadsheet riêng hoặc mất báo cáo kiểm soát, chất lượng BI có thể xấu đi.

## 18. Ví dụ rà soát portfolio

Một domain Sales có bốn báo cáo:

| Report | Active viewers/90 ngày | Last meaningful use | Đặc điểm |
|---|---:|---|---|
| Sales Overview | 80 | Hôm qua | KPI chuẩn, refresh mỗi giờ, owner rõ |
| Regional Sales Weekly | 8 | Tuần trước | KPI gần giống Sales Overview, filter vùng |
| Legacy Sales Excel | 2 | 120 ngày trước | Công thức thủ công, không có owner hiện hành |
| Finance Close | 5 | Cuối tháng trước | Dùng chốt sổ, có yêu cầu lưu trữ |

Đánh giá ban đầu:

- Sales Overview: giữ và tiếp tục chứng nhận.
- Regional Sales Weekly: kiểm tra khả năng hợp nhất bằng tab/drill theo vùng; xác nhận khác biệt ngày và quyền trước khi chuyển.
- Legacy Sales Excel: ứng viên deprecate, nhưng phải tìm file consumer, lịch gửi và xác nhận không còn quy trình phụ thuộc.
- Finance Close: giữ dù usage thấp vì có criticality và retention requirement.

Ví dụ cho thấy số người xem không đủ để quyết định. Báo cáo Finance Close có ít người xem nhưng phục vụ quy trình chốt sổ; Legacy Sales Excel có thể ít giá trị nhưng vẫn cần kiểm tra các phụ thuộc ẩn trước khi retire.

## 19. Bài tập thực hành

Một portfolio có ba báo cáo:

| Report | Người xem/90 ngày | Mục đích | Owner | Dependency |
|---|---:|---|---|---|
| Marketing Performance | 45 | Theo dõi hiệu quả kênh | Marketing BI | 2 subscription |
| Campaign ROI Old | 4 | Theo dõi ROI chiến dịch | Không còn owner | 1 spreadsheet export |
| Finance Revenue Close | 6 | Chốt doanh thu tháng | Finance Controller | Lưu hồ sơ kiểm toán |

Thông tin bổ sung:

- Marketing Performance và Campaign ROI Old dùng cùng conversion value, nhưng khác attribution model.
- Campaign ROI Old không có owner hiện hành và lần sử dụng có ý nghĩa gần nhất cách đây 150 ngày.
- Spreadsheet export của Campaign ROI Old được một nhóm phân tích sử dụng trong quy trình lập kế hoạch.
- Finance Revenue Close chỉ mở vào kỳ chốt sổ và phải lưu theo chính sách của tổ chức.

Yêu cầu:

1. Nêu thông tin còn cần thu thập trước khi quyết định retire.
2. Xác định báo cáo nào có khả năng hợp nhất và điều kiện cần đáp ứng.
3. Giải thích vì sao không thể gộp hai báo cáo Marketing chỉ dựa trên cùng conversion value.
4. Đề xuất owner tạm thời cho Campaign ROI Old và cách tìm owner chính thức.
5. Lập kế hoạch deprecation có thời hạn cho Campaign ROI Old.
6. Nêu cách xử lý spreadsheet export đang phụ thuộc.
7. Giải thích vì sao Finance Revenue Close cần được giữ dù usage thấp.
8. Xác định dữ liệu và bằng chứng cần archive.
9. Chọn chỉ số đo hiệu quả sau khi hợp nhất.
10. Xác định các vai trò phải phê duyệt trước khi retire.

### Đáp án tự đối chiếu

| Report | Hướng xử lý gợi ý | Điều kiện |
|---|---|---|
| Marketing Performance | Keep hoặc Improve | Giữ owner, kiểm tra attribution và chất lượng |
| Campaign ROI Old | Deprecate rồi cân nhắc Retire | Chuẩn hóa attribution, chuyển spreadsheet, tìm consumer và xin phê duyệt |
| Finance Revenue Close | Keep | Giữ theo nghĩa vụ chốt sổ, audit và retention |

Không hợp nhất Marketing Performance với Campaign ROI Old trước khi giải quyết khác biệt attribution model. Spreadsheet export cần owner xác nhận, chuyển sang nguồn hoặc report đích và kiểm tra kết quả trước khi dừng bản cũ. Có thể đo duplicate report rate, consumer migration rate, owner coverage, refresh cost và support effort sau hợp nhất.

## 20. Checklist và ghi nhớ

- [ ] Đã kiểm kê dashboard, workbook, scheduled report, export và embedded report.
- [ ] Mỗi report có report ID, owner, purpose và audience.
- [ ] Đã chọn cửa sổ sử dụng phù hợp mùa vụ và chu kỳ nghiệp vụ.
- [ ] Đã đánh giá usage cùng business value, criticality và compliance.
- [ ] Đã kiểm tra chất lượng, lineage, refresh và chi phí vận hành.
- [ ] Đã xác định báo cáo trùng theo KPI, grain, date dimension, filter và audience.
- [ ] Có quyết định Keep, Improve, Consolidate, Deprecate hoặc Retire.
- [ ] Report đích đã được kiểm thử và owner phê duyệt trước khi chuyển.
- [ ] Subscription, spreadsheet, API, embedded link và dependency ngoài BI đã được rà soát.
- [ ] Có thời hạn deprecation và hướng dẫn chuyển đổi.
- [ ] Đã kiểm tra retention, audit, legal hold và snapshot cần lưu.
- [ ] Quyền truy cập và refresh được thu hồi/dừng đúng kế hoạch.
- [ ] Catalog cập nhật trạng thái, ngày retire và report thay thế.
- [ ] Đã đo migration, duplicate rate, owner coverage và chi phí sau rà soát.

Rà soát portfolio BI không phải cuộc thi giảm số lượng dashboard. Hãy đánh giá đồng thời mức sử dụng, giá trị quyết định, độ tin cậy, criticality, dependency và chi phí duy trì. Hợp nhất khi các báo cáo thực sự tương thích về KPI, grain, thời gian và quyền; deprecate để người dùng có thời gian chuyển; chỉ retire sau khi owner phê duyệt, dependency được xử lý và nghĩa vụ lưu trữ được bảo đảm.
