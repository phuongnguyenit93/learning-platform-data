# Thiết lập mục tiêu dịch vụ về độ mới, độ sẵn sàng và độ chính xác

Một dashboard mở được chưa có nghĩa là dịch vụ BI đang hoạt động tốt. Người dùng có thể nhìn thấy trang nhưng dữ liệu đã cũ từ hôm qua; refresh có thể hoàn tất nhưng một phần giao dịch bị bỏ sót; tổng doanh thu có thể khớp nhưng quyền truy cập của người dùng sai. Để vận hành BI đáng tin cậy, tổ chức cần định nghĩa và đo lường các mục tiêu dịch vụ cụ thể.

Ba nhóm mục tiêu thường cần thống nhất là **độ mới dữ liệu (freshness)**, **độ sẵn sàng dịch vụ (availability)** và **độ chính xác dữ liệu/chỉ số (accuracy)**. Chúng đo các khía cạnh khác nhau. Độ mới trả lời dữ liệu đã cập nhật đủ kịp thời chưa; độ sẵn sàng trả lời người dùng có truy cập và sử dụng dịch vụ được không; độ chính xác trả lời dữ liệu và phép tính có phản ánh đúng thực tế theo định nghĩa đã duyệt không.

Bài học thuộc chương **Vận hành** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn phân biệt SLA, SLO và SLI; xác định cửa sổ dịch vụ, ngưỡng và cách tính; thiết kế mục tiêu theo mức độ quan trọng của báo cáo; theo dõi, cảnh báo và xử lý khi không đạt; đồng thời xây dựng ví dụ vận hành trên Excel, Power BI, Tableau, Looker và các nền tảng dữ liệu liên quan.

Sau khi hoàn thành, người học có thể:

1. Phân biệt SLA, SLO và SLI trong dịch vụ BI.
2. Định nghĩa freshness bằng watermark, thời điểm dữ liệu đến và deadline nghiệp vụ.
3. Xác định availability theo service window, downtime và các loại loại trừ.
4. Thiết lập mục tiêu accuracy bằng đối soát, quy tắc chất lượng và tolerance.
5. Phân biệt accuracy với completeness, validity, consistency và timeliness.
6. Chọn SLO theo mức độ quan trọng và nhu cầu người dùng.
7. Tính error budget và theo dõi xu hướng vi phạm.
8. Thiết kế monitoring, cảnh báo, incident response và báo cáo dịch vụ.

## 1. Vì sao cần mục tiêu dịch vụ BI?

### 1.1. Dashboard là một dịch vụ có nhiều thành phần phụ thuộc

Một báo cáo BI thường phụ thuộc vào nhiều thành phần:

- Hệ thống nguồn như ERP, CRM, POS hoặc ứng dụng vận hành.
- Pipeline trích xuất và nạp dữ liệu.
- Data warehouse, lakehouse hoặc data mart.
- Semantic model, metric và lớp truy vấn.
- Nền tảng BI, gateway, connector và xác thực.
- Lịch refresh, cache và phân phối báo cáo.
- Quyền truy cập và chính sách bảo mật.

Người dùng cảm nhận toàn bộ chuỗi này như một dịch vụ. Dashboard có thể truy cập được nhưng số liệu chưa mới; pipeline có thể thành công nhưng nguồn chưa gửi đủ dữ liệu; model có thể đúng nhưng một measure dùng sai định nghĩa.

Vì vậy, cần đo dịch vụ từ đầu đến cuối thay vì chỉ nhìn trạng thái máy chủ hoặc một lần refresh.

### 1.2. Ba mục tiêu trả lời ba câu hỏi khác nhau

| Mục tiêu | Câu hỏi | Ví dụ |
|---|---|---|
| Freshness | Dữ liệu có mới đúng hạn không? | Báo cáo doanh thu ngày D có dữ liệu tới 23:59 ngày D không? |
| Availability | Người dùng có truy cập được dịch vụ trong thời gian cam kết không? | Dashboard điều hành có mở được trong giờ làm việc không? |
| Accuracy | Dữ liệu và KPI có đúng theo nguồn và định nghĩa được duyệt không? | Net Sales có khớp đối soát sau hoàn trả không? |

Một dịch vụ có thể đạt một mục tiêu nhưng trượt mục tiêu khác. Ví dụ dashboard sẵn sàng 99,9% nhưng freshness chỉ đạt 70% số ngày; hoặc dữ liệu rất mới nhưng phép tính KPI sai.

### 1.3. Mục tiêu cần gắn với quyết định kinh doanh

Không đặt mục tiêu chỉ vì một con số tròn hoặc vì nền tảng có thể đáp ứng. Hãy bắt đầu từ câu hỏi:

- Người dùng cần quyết định gì?
- Dữ liệu chậm bao lâu thì quyết định bị ảnh hưởng?
- Dịch vụ cần hoạt động trong khung giờ nào?
- Sai lệch nào có thể chấp nhận?
- Sai lệch nào buộc phải dừng phát hành hoặc gắn cảnh báo?
- Ai chịu trách nhiệm khi không đạt?

Báo cáo chốt sổ tài chính, dashboard theo dõi vận hành trực tiếp và báo cáo phân tích chiến lược có thể cần các mục tiêu khác nhau.

## 2. Phân biệt SLA, SLO và SLI

### 2.1. SLI — Service Level Indicator

SLI là chỉ số đo lường thực tế của một thuộc tính dịch vụ.

Ví dụ:

- Tỷ lệ lần refresh hoàn tất trước deadline.
- Tỷ lệ phút dịch vụ hoạt động trong service window.
- Tỷ lệ bản ghi đối soát đúng.
- Tỷ lệ KPI trọng yếu nằm trong tolerance.
- Phân vị 95 của thời gian tải dashboard.

SLI cần có công thức, nguồn đo, phạm vi, chu kỳ và quy tắc xử lý dữ liệu thiếu.

### 2.2. SLO — Service Level Objective

SLO là mục tiêu nội bộ cho một SLI trong một cửa sổ đo xác định.

Ví dụ:

- Ít nhất 95% ngày làm việc, dashboard doanh thu phải có watermark tới cuối ngày trước lúc 07:00.
- Availability của dashboard điều hành đạt ít nhất 99,5% trong service window theo tháng.
- 100% KPI tài chính trọng yếu phải vượt qua các kiểm tra đối soát bắt buộc trước khi công bố.

SLO là mục tiêu vận hành để nhóm theo dõi và cải thiện dịch vụ.

### 2.3. SLA — Service Level Agreement

SLA là cam kết dịch vụ đã thống nhất với người dùng hoặc bên liên quan, thường nêu phạm vi, trách nhiệm, cách đo, ngoại lệ và cách xử lý khi không đạt.

SLA có thể chứa một hoặc nhiều SLO, nhưng không phải mọi SLO nội bộ đều trở thành cam kết hợp đồng. Nếu SLA có hệ quả thương mại hoặc pháp lý, phải được các bên có thẩm quyền rà soát.

### 2.4. Mối quan hệ giữa ba khái niệm

~~~mermaid
flowchart TD
    SLI["SLI<br/>Chỉ số đo thực tế"] --> SLO["SLO<br/>Mục tiêu nội bộ"]
    SLO --> SLA["SLA<br/>Cam kết với bên sử dụng"]
    SLI --> R["Monitoring và báo cáo"]
    SLO --> A["Cảnh báo khi có nguy cơ trượt mục tiêu"]
    SLA --> E["Thông báo, xử lý và trách nhiệm đã thỏa thuận"]
~~~

Ví dụ:

| Thành phần | Ví dụ freshness |
|---|---|
| SLI | Tỷ lệ ngày có watermark dữ liệu tới 23:59 hôm trước trước 07:00 |
| SLO | Ít nhất 95% ngày làm việc trong tháng |
| SLA | Cam kết báo cáo cho Ban điều hành được cập nhật trước 07:00 trong ít nhất 95% ngày làm việc, theo lịch đã thống nhất |

### 2.5. Không dùng một từ “SLA” cho mọi con số

Khi tài liệu ghi “SLA 99%”, người vận hành cần biết 99% của điều gì, đo ở đâu và trong khoảng thời gian nào. Cần ghi rõ:

- SLI và công thức.
- SLO hoặc ngưỡng SLA.
- Service window và lịch nghiệp vụ.
- Cửa sổ đo.
- Mẫu số và quy tắc loại trừ.
- Nguồn dữ liệu đo.
- Owner và cách xử lý vi phạm.

## 3. Thiết kế danh mục dịch vụ và service tier

### 3.1. Không phải báo cáo nào cũng cần cùng một SLO

Phân tầng dịch vụ giúp phân bổ nguồn lực theo tác động kinh doanh.

| Tier | Loại dịch vụ | Ví dụ | Đặc điểm |
|---|---|---|---|
| Tier 1 — Critical | Hỗ trợ quyết định trọng yếu hoặc vận hành liên tục | Dashboard điều hành, cảnh báo tồn kho trọng yếu | Mục tiêu chặt, giám sát liên tục, incident ưu tiên cao |
| Tier 2 — Business | Báo cáo quản trị định kỳ | Sales performance, budget vs actual | Có lịch cập nhật và service window rõ |
| Tier 3 — Analytical | Phân tích khám phá hoặc báo cáo ít khẩn cấp | Phân tích chiến dịch, workbook chuyên đề | Mục tiêu linh hoạt hơn, hỗ trợ theo giờ làm việc |
| Tier 4 — Personal/Experimental | Bản nháp và phân tích cá nhân | Sandbox, prototype | Không có cam kết Production; giới hạn audience |

Tier là phân loại vận hành, không phải phân loại bảo mật. Một workbook cá nhân vẫn có thể chứa dữ liệu Restricted và cần bảo vệ tương ứng.

### 3.2. Tiêu chí xếp tier

Đánh giá:

- Tác động nếu báo cáo ngừng hoạt động.
- Thời gian người dùng có thể chờ dữ liệu.
- Số lượng người dùng và phạm vi phòng ban.
- Mức nhạy cảm và yêu cầu kiểm soát.
- Có quy trình thay thế thủ công hay không.
- Thời điểm quyết định hoặc chốt sổ.
- Chi phí vận hành để đáp ứng mục tiêu.

Không xếp tier chỉ dựa trên số lượt xem. Một báo cáo ít người dùng nhưng là bằng chứng kiểm soát tài chính có thể có criticality cao.

### 3.3. Danh mục dịch vụ

Mỗi tài sản Production quan trọng nên có service record:

| Trường | Nội dung |
|---|---|
| Service ID | Mã định danh dịch vụ |
| Service name | Tên report/dashboard/model |
| Business purpose | Quyết định hoặc quy trình được hỗ trợ |
| Tier | Mức độ quan trọng |
| Owner | Service Owner hoặc Report Owner |
| Data Owner | Người chịu trách nhiệm miền dữ liệu |
| Source | Hệ thống nguồn và semantic model |
| Audience | Nhóm người dùng |
| Service window | Thời gian cam kết |
| Freshness SLO | Mục tiêu độ mới |
| Availability SLO | Mục tiêu độ sẵn sàng |
| Accuracy controls | Quy tắc và tolerance |
| Support path | Kênh tiếp nhận sự cố |
| Review date | Ngày rà soát mục tiêu |

## 4. Thiết lập mục tiêu freshness

### 4.1. Freshness là gì?

Freshness mô tả mức độ mới của dữ liệu tại thời điểm người dùng truy cập hoặc tại deadline đã thống nhất.

Không nên chỉ nhìn thời điểm refresh job hoàn tất. Một job có thể chạy thành công nhưng dữ liệu nguồn chưa chứa giao dịch mới nhất. Cần đo tới **watermark nghiệp vụ** hoặc thời điểm dữ liệu thực sự đại diện.

Ví dụ:

- Refresh hoàn tất lúc 06:10.
- Bản ghi mới nhất có event time là 18:00 hôm trước.
- Nguồn giao dịch đóng sổ lúc 23:59.
- Dashboard công bố lúc 06:15.

Job thành công không đồng nghĩa dữ liệu đã đầy đủ tới cuối ngày.

### 4.2. Phân biệt các mốc thời gian

| Mốc | Ý nghĩa |
|---|---|
| Event time | Thời điểm sự kiện xảy ra trong nghiệp vụ |
| Source commit time | Thời điểm nguồn ghi nhận dữ liệu |
| Ingestion time | Thời điểm dữ liệu vào nền tảng BI |
| Transformation time | Thời điểm xử lý dữ liệu hoàn tất |
| Model refresh time | Thời điểm semantic model hoặc extract được cập nhật |
| Publish time | Thời điểm người dùng có thể xem phiên bản mới |
| Watermark | Mốc dữ liệu được xác nhận là đã xử lý đầy đủ theo quy tắc |

Các mốc có thể khác nhau. Ghi nhận chúng giúp xác định độ trễ ở nguồn, pipeline, model hay nền tảng hiển thị.

### 4.3. Chọn định nghĩa freshness phù hợp

Có nhiều cách đo:

**Age of data**

Thời gian từ mốc dữ liệu mới nhất tới thời điểm đo:

- Data age = Measurement time − Data watermark.

Cách này hữu ích với dashboard cập nhật liên tục.

**Deadline compliance**

Tỷ lệ kỳ dữ liệu được cập nhật trước deadline:

- Freshness compliance = Số kỳ đạt deadline / Tổng số kỳ phải cập nhật × 100%.

Cách này phù hợp với báo cáo hằng ngày hoặc hằng tháng.

**End-to-end latency**

Thời gian từ sự kiện ở nguồn tới khi dữ liệu được công bố:

- End-to-end latency = Publish time − Event time hoặc source commit time.

Cần chọn mốc bắt đầu thống nhất và giải thích sự khác biệt giữa event time và commit time.

### 4.4. Xác định watermark đáng tin cậy

Watermark cần dựa trên tín hiệu chứng minh dữ liệu đã hoàn tất tới một mốc, chẳng hạn:

- Batch ID đã được nguồn xác nhận.
- Partition hoặc file manifest đã đến đủ.
- Control total của nguồn khớp.
- Tất cả partition cần thiết đã nạp thành công.
- Quy tắc late-arriving data đã qua thời gian chờ.
- Pipeline ghi nhận trạng thái hoàn tất.

Không lấy MAX(event_timestamp) làm watermark duy nhất nếu giao dịch có thể đến muộn hoặc một partition chưa được nạp.

### 4.5. Ví dụ freshness cho báo cáo doanh thu hằng ngày

Giả định:

- Nguồn chốt dữ liệu ngày D vào 00:30 ngày D+1.
- Pipeline hoàn tất trước 06:15.
- Dashboard phải sẵn sàng lúc 07:00.
- Watermark cần đạt 23:59:59 ngày D.
- Service chạy từ thứ Hai tới thứ Sáu, trừ ngày nghỉ đã công bố.
- Mục tiêu: ít nhất 95% ngày dịch vụ trong tháng đạt deadline.

Một ngày chỉ được tính là đạt khi cả hai điều kiện đúng:

1. Watermark dữ liệu đã tới hết ngày D.
2. Người dùng truy cập được phiên bản mới trước 07:00.

Nếu refresh job hoàn tất lúc 06:20 nhưng watermark mới tới 22:00 ngày D, ngày đó không đạt freshness.

### 4.6. Chọn ngưỡng theo loại dữ liệu

| Loại báo cáo | Định nghĩa phù hợp | Ví dụ mục tiêu |
|---|---|---|
| Gần thời gian thực | Age hoặc end-to-end latency | P95 latency dưới 10 phút |
| Hằng ngày | Watermark trước deadline | 95% ngày làm việc trước 07:00 |
| Hằng tuần | Kỳ dữ liệu hoàn tất trước giờ phát hành | 98% kỳ trước 09:00 thứ Hai |
| Hằng tháng | Kỳ chốt hoàn tất sau close calendar | Theo lịch Finance đã duyệt |
| Ad hoc | Thời điểm snapshot được ghi rõ | Không cam kết refresh định kỳ |

Các giá trị là ví dụ để thiết kế SLO, không phải chuẩn áp dụng cho mọi tổ chức.

### 4.7. Late-arriving data và dữ liệu được điều chỉnh

Một giao dịch có thể được ghi nhận sau khi kỳ báo cáo đã công bố. Cần xác định:

- Có chờ một khoảng ổn định trước khi chốt watermark không?
- Giao dịch đến muộn được đưa vào kỳ nào?
- Có chạy lại lịch sử hay tạo adjustment riêng?
- Dashboard có hiển thị trạng thái preliminary/final không?
- Người dùng được thông báo thế nào khi số liệu kỳ trước thay đổi?

Freshness đạt không có nghĩa dữ liệu sẽ không bao giờ được điều chỉnh. Cần tách trạng thái dữ liệu tạm thời và dữ liệu đã chốt nếu nghiệp vụ yêu cầu.

## 5. Thiết lập mục tiêu availability

### 5.1. Availability là gì?

Availability đo khả năng người dùng được phép truy cập và sử dụng dịch vụ trong khoảng thời gian đã cam kết.

Với BI, cần xác định một transaction người dùng có ý nghĩa, ví dụ:

- Mở được dashboard.
- Tải được trang chính.
- Truy vấn KPI trọng yếu thành công.
- Người dùng thuộc nhóm hợp lệ được xác thực và xem dữ liệu.
- Report không trả lỗi khiến tác vụ chính không thể hoàn thành.

Chỉ ping được máy chủ hoặc HTTP 200 chưa chắc chứng minh dashboard có thể sử dụng.

### 5.2. Xác định service window

Service window là khoảng thời gian được dùng làm mẫu số đo availability.

Ví dụ:

- Tier 1: 24 giờ mỗi ngày, 7 ngày mỗi tuần.
- Tier 2: 06:00–20:00 ngày làm việc.
- Tier 3: 08:00–18:00 ngày làm việc.
- Báo cáo chốt tháng: cửa sổ đặc biệt quanh lịch close.

Nếu dịch vụ chỉ cam kết trong giờ làm việc, không tính toàn bộ 24 giờ vào mẫu số. Nếu người dùng được kỳ vọng truy cập 24/7, phải đo theo cửa sổ đó.

### 5.3. Công thức availability

Trong cửa sổ đo:

- Availability (%) = (Eligible service minutes − Unplanned downtime minutes) / Eligible service minutes × 100%.

Trong đó:

- Eligible service minutes là số phút nằm trong service window.
- Unplanned downtime là thời gian dịch vụ không đáp ứng định nghĩa sử dụng đã thống nhất.
- Planned maintenance chỉ được loại trừ nếu đã được định nghĩa trong SLA/SLO và thông báo đúng quy định.

Không tùy ý loại trừ mọi sự cố do nguồn dữ liệu hoặc bên thứ ba. Nếu người dùng không thể dùng dịch vụ vì dependency lỗi, đó vẫn có thể là downtime theo cam kết end-to-end.

### 5.4. Ví dụ tính availability

Giả định dịch vụ cam kết hoạt động 24/7 trong tháng 30 ngày:

- Eligible minutes = 30 × 24 × 60 = 43.200 phút.
- Downtime không kế hoạch = 90 phút.
- Availability = (43.200 − 90) / 43.200 × 100% ≈ 99,792%.

Nếu mục tiêu là 99,5%, kết quả tháng này đạt mục tiêu.

Nếu service window chỉ là 10 giờ mỗi ngày trong 22 ngày làm việc:

- Eligible minutes = 22 × 10 × 60 = 13.200 phút.
- Downtime 90 phút.
- Availability = (13.200 − 90) / 13.200 × 100% ≈ 99,318%.

Cùng một downtime nhưng kết quả khác vì cửa sổ cam kết khác. Vì vậy, luôn công bố service window cùng tỷ lệ availability.

### 5.5. Định nghĩa downtime có thể sử dụng

Có thể xác định downtime khi một hoặc nhiều giao dịch kiểm tra trọng yếu thất bại liên tục trong khoảng thời gian đã định:

- Dashboard không mở được.
- Truy vấn KPI chính thất bại.
- Người dùng hợp lệ không thể xác thực.
- Dịch vụ trả dữ liệu lỗi hoặc không thể hoàn tất tác vụ chính.

Cần quy định thời gian phát hiện, thời điểm bắt đầu và kết thúc downtime, cách xử lý lỗi đơn lẻ và cách xác nhận khôi phục.

### 5.6. Availability khác freshness

Dashboard có thể mở bình thường nhưng dữ liệu cũ. Khi đó availability có thể đạt còn freshness trượt.

Ngược lại, pipeline có thể đã cập nhật dữ liệu nhưng nền tảng BI không truy cập được. Khi đó freshness của dữ liệu nền có thể đạt nhưng availability của report không đạt.

Nên đo và báo cáo hai chỉ số riêng.

## 6. Thiết lập mục tiêu accuracy

### 6.1. Accuracy trong BI là gì?

Accuracy phản ánh mức độ dữ liệu hoặc chỉ số khớp với thực tế được xác nhận bởi nguồn có thẩm quyền và định nghĩa nghiệp vụ đã duyệt.

Không nên tuyên bố “độ chính xác 99,9%” nếu chưa nêu:

- Đối tượng được đo là bản ghi, trường hay KPI.
- Nguồn tham chiếu nào được xem là đúng.
- Phương pháp lấy mẫu hoặc đối soát.
- Tolerance cho sai số làm tròn hoặc quy đổi.
- Cách xử lý dữ liệu thiếu, trễ và điều chỉnh.
- Trọng số của các trường hoặc chỉ số trọng yếu.

### 6.2. Phân biệt accuracy với các chiều chất lượng khác

| Chiều chất lượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Accuracy | Giá trị phản ánh đúng nguồn/sự kiện | Số tiền trên BI khớp giao dịch được ghi nhận |
| Completeness | Có đủ bản ghi/trường bắt buộc | Không thiếu file bán hàng của một cửa hàng |
| Validity | Giá trị tuân thủ miền và định dạng | Ngày hợp lệ, mã tiền tệ được hỗ trợ |
| Consistency | Các hệ thống hoặc biểu diễn không mâu thuẫn | Tổng theo vùng khớp tổng toàn công ty |
| Uniqueness | Không có bản ghi trùng theo khóa nghiệp vụ | Mỗi order line chỉ xuất hiện một lần |
| Timeliness | Dữ liệu đến đúng lúc cần dùng | Batch hoàn tất trước deadline |
| Referential integrity | Khóa tham chiếu hợp lệ | Mọi ProductKey tìm được dimension tương ứng |

Một bộ dữ liệu có thể đầy đủ nhưng sai giá trị; có thể chính xác ở từng bản ghi nhưng thiếu nhiều bản ghi; có thể hợp lệ về định dạng nhưng không đúng nghiệp vụ.

### 6.3. Đối soát với nguồn có thẩm quyền

Chọn nguồn tham chiếu theo từng KPI:

- Net Sales tài chính: sổ cái hoặc nguồn doanh thu đã được Finance xác nhận.
- Orders: hệ thống quản lý đơn hàng.
- Inventory: nguồn tồn kho theo định nghĩa snapshot.
- Customer count: quy tắc định danh khách hàng đã thống nhất.
- SLA vận hành: hệ thống ghi nhận sự kiện vận hành.

Không so sánh hai nguồn chỉ vì cùng có cột tên Revenue. Phải xác nhận grain, trạng thái, ngày ghi nhận, currency, timezone và quy tắc bao gồm/loại trừ.

### 6.4. Các phép kiểm tra accuracy

- So khớp bản ghi theo business key.
- So khớp giá trị trường trọng yếu.
- Đối soát tổng tiền hoặc số lượng.
- So sánh phân bố theo ngày, khu vực và trạng thái.
- Kiểm tra phép tính metric với ví dụ chuẩn.
- Xác nhận các adjustment và late-arriving data.
- Kiểm tra dimension mapping và duplicate.

### 6.5. Công thức đo cần nêu rõ mẫu số

Một số SLI có thể dùng:

- Record match rate = Số bản ghi kiểm tra khớp nguồn tham chiếu / Tổng bản ghi được kiểm tra × 100%.
- Reconciliation variance = Giá trị BI − Giá trị control.
- Relative variance (%) = (Giá trị BI − Giá trị control) / Giá trị control × 100%, khi mẫu số khác 0 và phép so sánh có ý nghĩa.
- Rule conformance = Số lần kiểm tra đạt / Tổng lần kiểm tra được thực hiện × 100%.

Rule conformance không đồng nghĩa accuracy. Một rule có thể chạy thành công nhưng rule được định nghĩa sai. Metric Owner và Data Owner cần xác nhận tính đúng đắn của rule.

### 6.6. Tolerance và mức độ nghiêm trọng

Không phải mọi chênh lệch đều được xử lý như nhau:

- Rounding variance: sai khác nhỏ do làm tròn theo quy tắc.
- Timing variance: giao dịch nằm khác thời điểm chốt giữa hai nguồn.
- Mapping variance: mã dimension hoặc đơn vị chưa được ánh xạ.
- Logic variance: công thức hoặc điều kiện lọc khác nhau.
- Missing/duplicate records: thiếu hoặc nhân bản dữ liệu.
- Unauthorized change: dữ liệu hoặc measure bị sửa không được duyệt.

Đặt tolerance theo từng metric. Với KPI tài chính trọng yếu, có thể yêu cầu khớp tuyệt đối sau khi áp dụng cùng quy tắc ghi nhận, hoặc chỉ cho phép sai số làm tròn được phê duyệt. Với chỉ số vận hành, tolerance có thể khác tùy quy trình.

### 6.7. Ví dụ accuracy của Net Sales

Giả định đối soát một ngày:

| Thành phần | Giá trị |
|---|---:|
| Gross Sales từ control | 1.200.000.000 VND |
| Discount | 80.000.000 VND |
| Recognized Returns | 20.000.000 VND |
| Net Sales control | 1.100.000.000 VND |
| Net Sales trên BI | 1.100.500.000 VND |
| Variance | +500.000 VND |
| Relative variance | Khoảng +0,0455% |

Cách tính:

- Net Sales control = 1.200.000.000 − 80.000.000 − 20.000.000 = 1.100.000.000 VND.
- Variance = 1.100.500.000 − 1.100.000.000 = 500.000 VND.
- Relative variance = 500.000 / 1.100.000.000 × 100% ≈ 0,0455%.

Nếu tolerance đã duyệt là ±0,05%, phép đối soát này nằm trong tolerance. Tuy nhiên, vẫn phải kiểm tra nguyên nhân chênh lệch và xác nhận không có lỗi tập trung ở một cửa hàng hoặc nhóm giao dịch. Một tổng số nằm trong tolerance không chứng minh mọi bản ghi đều đúng.

### 6.8. Không dùng trung bình để che lỗi trọng yếu

Nếu 99,9% bản ghi khớp nhưng 0,1% còn lại là giao dịch giá trị rất lớn hoặc dữ liệu nhạy cảm, rủi ro có thể vẫn nghiêm trọng.

Báo cáo accuracy nên phân tách:

- Tổng thể.
- KPI trọng yếu.
- Nhóm nguồn hoặc khu vực.
- Loại lỗi.
- Severity.
- Giá trị tiền hoặc số lượng bị ảnh hưởng.

## 7. Thiết kế SLO tổng hợp cho một dịch vụ BI

### 7.1. Ví dụ service profile

Giả định dịch vụ Sales Executive Dashboard có:

- Tier 1 trong giờ điều hành.
- Audience là Ban điều hành và Sales Manager.
- Dữ liệu bán hàng cập nhật mỗi ngày.
- Dashboard cần sẵn sàng trước 07:00 ngày làm việc.
- KPI Net Sales phải được đối soát với control đã duyệt.

Mẫu SLO:

| Thuộc tính | SLI | SLO ví dụ | Cửa sổ đo |
|---|---|---|---|
| Freshness | Tỷ lệ ngày watermark tới 23:59 hôm trước trước 07:00 | ≥ 95% | Ngày làm việc trong tháng |
| Availability | Tỷ lệ phút dịch vụ hoạt động trong service window | ≥ 99,5% | Tháng |
| Accuracy | Đối soát Net Sales với control theo tolerance được duyệt | 100% kỳ phát hành phải qua kiểm tra bắt buộc | Mỗi ngày/kỳ phát hành |
| Performance | P95 thời gian tải trang chính | ≤ 8 giây | 30 ngày |
| Refresh reliability | Tỷ lệ batch refresh thành công trong số batch đến hạn | ≥ 98% | 30 ngày |

Các con số trên là ví dụ. Cần kiểm chứng với khả năng nền tảng, độ trễ nguồn và nhu cầu nghiệp vụ trước khi cam kết.

### 7.2. Accuracy có thể là gate thay vì tỷ lệ trung bình

Với KPI trọng yếu, cách phù hợp có thể là điều kiện phát hành:

- Nếu đối soát bắt buộc đạt: publish trạng thái Certified.
- Nếu đối soát không đạt: giữ báo cáo ở trạng thái Warning/Preliminary hoặc ngừng phát hành KPI bị ảnh hưởng.
- Nếu có ngoại lệ được duyệt: ghi rõ giá trị, nguyên nhân, owner và thời hạn khắc phục.

Không nên lấy trung bình accuracy nhiều ngày để bù cho một ngày có lỗi nghiêm trọng.

### 7.3. Chọn mục tiêu khả thi

SLO cần cân bằng giữa nhu cầu và chi phí. Để tăng freshness từ 07:00 lên 06:00 có thể cần nguồn gửi sớm hơn, tăng năng lực xử lý hoặc thay đổi kiến trúc. Availability 99,99% có thể đòi hỏi dự phòng, giám sát và vận hành tốn kém hơn nhiều so với 99,5%.

Hãy thử đo baseline trước, xác định khoảng cách và xây lộ trình cải thiện. Không cam kết mức mà tổ chức không thể đo hoặc không có nguồn lực để duy trì.

## 8. Error budget và quản lý vi phạm SLO

### 8.1. Error budget là gì?

Error budget là mức lỗi hoặc thời gian không đạt mục tiêu được phép trong một cửa sổ đo, suy ra từ SLO.

Nếu SLO availability là 99,5%, phần không đạt cho phép là 0,5% thời gian trong cửa sổ đo.

### 8.2. Ví dụ error budget

Với service 24/7 trong tháng 30 ngày:

- Tổng thời gian = 43.200 phút.
- SLO availability = 99,5%.
- Error budget = 43.200 × 0,5% = 216 phút.

Nếu đã dùng 150 phút downtime, còn 66 phút error budget trong tháng.

Với service window 13.200 phút mỗi tháng, cùng SLO 99,5%:

- Error budget = 13.200 × 0,5% = 66 phút.

Không so sánh error budget nếu cửa sổ đo khác nhau.

### 8.3. Freshness error budget

Với SLO freshness đạt 95% của 20 ngày làm việc:

- Tổng số kỳ = 20.
- Số kỳ phải đạt = 19.
- Error budget = 1 kỳ không đạt.

Nếu có hai ngày trễ deadline, SLO tháng đã bị trượt. Có thể theo dõi burn rate để cảnh báo sớm trước khi hết budget.

### 8.4. Accuracy budget cần thận trọng

Accuracy không phải lúc nào cũng phù hợp với error budget dạng phần trăm thời gian. Với KPI tài chính trọng yếu, một kỳ sai có thể cần chặn phát hành dù tỷ lệ lỗi trung bình cả tháng rất thấp.

Có thể dùng:

- Tolerance theo metric.
- Số lần đối soát thất bại.
- Giá trị chênh lệch tuyệt đối.
- Severity và số người dùng bị ảnh hưởng.
- Gate bắt buộc trước publish.

### 8.5. Khi error budget cạn

Một chính sách vận hành có thể:

- Ưu tiên xử lý reliability trước tính năng mới.
- Tạm dừng release có rủi ro cao.
- Tăng kiểm thử hoặc quan sát sau triển khai.
- Phân tích nguyên nhân lặp lại.
- Đầu tư vào dependency hoặc kiến trúc gây lỗi.
- Điều chỉnh SLO nếu baseline hoặc nhu cầu thay đổi, có phê duyệt và truyền thông.

Không hạ SLO sau khi đã trượt chỉ để báo cáo đạt. Thay đổi mục tiêu phải có lý do, version và ngày hiệu lực.

## 9. Monitoring và cảnh báo

### 9.1. Đo từ đầu đến cuối

Một chuỗi giám sát có thể theo dõi:

1. Nguồn đã hoàn tất batch chưa?
2. File/partition cần thiết đã đến đủ chưa?
3. Pipeline ingestion có thành công không?
4. Transformation và quality checks có đạt không?
5. Semantic model/extract đã refresh chưa?
6. Dashboard truy cập được không?
7. KPI trọng yếu có đối soát không?

Nếu chỉ monitor refresh job, có thể bỏ sót trường hợp job thành công nhưng dữ liệu thiếu hoặc sai.

### 9.2. Các loại cảnh báo

| Loại | Điều kiện | Ví dụ hành động |
|---|---|---|
| Early warning | Có nguy cơ trễ deadline | Báo khi nguồn chưa đến gần giờ cutoff |
| Freshness breach | Watermark không đạt deadline | Thông báo Data Operations và Report Owner |
| Availability incident | Transaction người dùng thất bại | Tạo incident theo tier |
| Accuracy breach | Control total vượt tolerance | Chặn publish KPI trọng yếu, điều tra |
| Repeated failure | Nhiều lần refresh/job thất bại | Escalate tới owner dependency |
| SLO burn rate | Error budget bị tiêu thụ nhanh | Ưu tiên reliability và đánh giá release |

### 9.3. Cảnh báo phải có owner và hành động

Mỗi cảnh báo cần ghi:

- Service ID và môi trường.
- SLI bị ảnh hưởng.
- Thời điểm bắt đầu.
- Mức độ nghiêm trọng.
- Kết quả đo và ngưỡng.
- Dependency liên quan.
- Owner nhận cảnh báo.
- Runbook hoặc bước xử lý đầu tiên.
- Kênh escalation.

Cảnh báo không có owner hoặc không nêu hành động thường tạo nhiễu hơn là giúp xử lý sự cố.

### 9.4. Tránh alert fatigue

Không gửi cảnh báo cho mọi lần retry thành công. Có thể dùng:

- Ngưỡng kéo dài.
- Gom nhóm lỗi cùng nguyên nhân.
- Suppression khi incident đã mở.
- Cảnh báo theo burn rate.
- Phân tầng theo service tier.
- Tóm tắt theo ngày cho lỗi không khẩn cấp.

Không suppression lỗi bảo mật hoặc sai lệch dữ liệu nghiêm trọng chỉ vì đã có nhiều cảnh báo khác.

## 10. Quy trình incident khi không đạt mục tiêu

### 10.1. Phân loại sự cố

Một ma trận tham khảo:

| Severity | Tác động | Ví dụ |
|---|---|---|
| SEV1 | Dịch vụ trọng yếu ngừng hoặc dữ liệu sai nghiêm trọng, ảnh hưởng quyết định lớn | Dashboard điều hành không dùng được; KPI tài chính sai |
| SEV2 | Một nhóm lớn hoặc một domain bị ảnh hưởng | Refresh chậm, nhiều report không cập nhật |
| SEV3 | Một report hoặc nhóm nhỏ bị ảnh hưởng, có workaround | Một tab lỗi nhưng KPI chính vẫn dùng được |
| SEV4 | Lỗi nhỏ hoặc yêu cầu thông tin | Metadata thiếu, vấn đề hiển thị ít ảnh hưởng |

Tổ chức cần định nghĩa tiêu chí severity, người chỉ huy và thời gian phản hồi cho từng tier.

### 10.2. Các bước xử lý

1. Phát hiện qua monitoring hoặc người dùng.
2. Xác nhận phạm vi và SLI bị ảnh hưởng.
3. Phân loại severity và chỉ định Incident Lead.
4. Thông báo owner và audience bị ảnh hưởng.
5. Khống chế tác động: giữ dữ liệu cũ có nhãn, tạm ngừng publish hoặc hạn chế truy cập nếu cần.
6. Điều tra nguồn, pipeline, model, nền tảng và quyền.
7. Khôi phục dịch vụ hoặc phát hành lại sau kiểm tra.
8. Đối soát dữ liệu và xác nhận độ chính xác.
9. Đóng incident khi có bằng chứng và người có trách nhiệm xác nhận.
10. Thực hiện post-incident review và hành động phòng ngừa.

### 10.3. Không che giấu dữ liệu cũ

Nếu freshness trượt, không nên hiển thị dữ liệu cũ như thể vừa cập nhật. Có thể:

- Hiển thị Last updated và Data through.
- Gắn trạng thái Delayed hoặc Preliminary.
- Nêu rõ kỳ dữ liệu còn thiếu.
- Chỉ giữ số liệu cũ nếu nghiệp vụ cho phép và người dùng được cảnh báo.
- Chặn KPI nhạy cảm hoặc quyết định quan trọng khi không còn đáng tin cậy.

### 10.4. Khi accuracy không đạt

Nếu KPI trọng yếu không khớp control:

- Không phát hành như số liệu đã chứng nhận.
- Xác định lỗi là nguồn, mapping, join, logic hay thời điểm ghi nhận.
- Ghi nhận phạm vi và giá trị bị ảnh hưởng.
- Thông báo Metric Owner và Data Owner.
- Sửa và chạy lại kiểm tra.
- Lưu bằng chứng trước/sau và người duyệt.

Không tự điều chỉnh số liệu bằng tay trong dashboard để làm cho tổng khớp mà không sửa nguyên nhân ở nguồn hoặc logic.

## 11. Vai trò và trách nhiệm vận hành SLO

### 11.1. Service Owner

Service Owner chịu trách nhiệm tổng thể về mục tiêu dịch vụ, phạm vi, audience, review và phối hợp xử lý khi SLO không đạt. Với dashboard nghiệp vụ, vai trò này có thể là Report Owner hoặc một người được chỉ định riêng.

### 11.2. Data Owner và Metric Owner

- Data Owner xác nhận nguồn dữ liệu, mục đích và mức ảnh hưởng khi dữ liệu không đạt.
- Metric Owner xác nhận định nghĩa KPI, control và tolerance.
- Data Steward duy trì quality rules, lineage và evidence.

### 11.3. Data/BI Operations

- Theo dõi pipeline, refresh, query và platform health.
- Phản ứng cảnh báo theo runbook.
- Ghi nhận downtime và freshness lag.
- Phối hợp khôi phục và xác minh sau sự cố.
- Duy trì dashboard vận hành và báo cáo SLO.

### 11.4. Platform Admin và Security

Platform Admin vận hành nền tảng, kết nối và quyền kỹ thuật. Security tham gia khi incident liên quan truy cập trái phép, dữ liệu nhạy cảm hoặc kiểm soát bảo mật. Không giao toàn bộ trách nhiệm freshness hoặc accuracy cho Platform Admin nếu nguyên nhân nằm ở nguồn nghiệp vụ hoặc định nghĩa metric.

### 11.5. Ma trận RACI tham khảo

| Hoạt động | Service Owner | Data Owner | Metric Owner | Data Steward | BI Ops/Developer | Platform Admin |
|---|---|---|---|---|---|---|
| Đề xuất SLO | A | C | C | C | R | C |
| Định nghĩa freshness SLI | A | C | I | C | R | C |
| Định nghĩa availability SLI | A | I | I | I | R | C |
| Định nghĩa accuracy control | C | C | A | R | R | I |
| Theo dõi pipeline/refresh | I | I | I | C | A/R | C |
| Theo dõi platform availability | I | I | I | I | R | A/R |
| Xác nhận KPI sai lệch | I | C | A | R | R | I |
| Thông báo người dùng | A | C | C | I | R | I |
| Rà soát SLO định kỳ | A | C | C | R | R | C |

RACI là mẫu. Nếu một vai trò vừa A vừa R trong cùng ô, người đó chịu trách nhiệm cuối cùng và trực tiếp thực hiện. Tổ chức có thể tách Data Engineering và BI Operations nếu hai nhóm khác nhau.

## 12. Báo cáo dịch vụ và rà soát mục tiêu

### 12.1. Báo cáo định kỳ

Một báo cáo dịch vụ nên hiển thị:

- SLO và SLI theo kỳ.
- Freshness compliance và các lần trễ.
- Availability và downtime.
- Accuracy/reconciliation status.
- Error budget còn lại.
- Incident theo severity.
- Top dependency gây lỗi.
- Hành động khắc phục và owner.
- Thay đổi SLO hoặc service window.

### 12.2. Phân tích theo xu hướng

Không chỉ báo cáo tỷ lệ tháng. Cần xem:

- Lỗi tập trung vào ngày chốt hoặc giờ cao điểm không?
- Freshness trễ do nguồn hay do pipeline?
- Availability giảm do gateway, connector hay truy vấn?
- Accuracy lỗi ở một cửa hàng, khu vực hay loại giao dịch?
- Một thay đổi release có làm tăng lỗi không?
- Error budget bị tiêu thụ nhanh hơn so với kỳ trước không?

Xu hướng giúp cải thiện nguyên nhân gốc thay vì chỉ xử lý từng incident.

### 12.3. Rà soát và thay đổi SLO

Rà soát khi:

- Nhu cầu kinh doanh thay đổi.
- Nguồn dữ liệu hoặc kiến trúc thay đổi.
- Service tier thay đổi.
- Baseline cho thấy mục tiêu không khả thi hoặc quá dễ.
- Có sự cố lớn hoặc thay đổi dependency.
- Audience và service window thay đổi.

Mỗi thay đổi cần version, effective date, người phê duyệt và thông báo tới người dùng bị ảnh hưởng.

## 13. Ví dụ thiết kế service objective từ đầu đến cuối

### 13.1. Bối cảnh

Một doanh nghiệp bán lẻ có Sales Executive Dashboard phục vụ lãnh đạo và quản lý vùng. Dashboard dùng dữ liệu đơn hàng, hoàn trả và cửa hàng. Dữ liệu cập nhật hằng ngày; người dùng cần xem trước cuộc họp buổi sáng.

### 13.2. Service profile

| Thuộc tính | Giá trị mẫu |
|---|---|
| Service ID | BI-SALES-EXEC |
| Tier | Tier 1 |
| Service window | 06:00–20:00, ngày làm việc |
| Freshness deadline | 07:00 |
| Required watermark | 23:59:59 ngày trước |
| Availability SLO | 99,5% trong service window |
| Freshness SLO | 95% ngày làm việc trong tháng |
| Accuracy gate | Net Sales phải qua đối soát control trước khi chứng nhận |
| Performance SLO | P95 trang chính dưới 8 giây |
| Owner | Sales Report Owner |
| Data Owner | Sales Data Owner |
| Metric Owner | Sales Finance Controller |
| Support | BI Operations |

### 13.3. Ví dụ đánh giá một ngày

Giả định:

- Batch nguồn hoàn tất lúc 05:20.
- Ingestion hoàn tất lúc 05:45.
- Transformation và quality checks hoàn tất lúc 06:05.
- Semantic model refresh hoàn tất lúc 06:20.
- Watermark đạt cuối ngày hôm trước.
- Dashboard sẵn sàng lúc 06:25.
- Đối soát Net Sales có variance 0,02%, trong tolerance 0,05%.

Kết quả:

- Freshness: đạt vì watermark và publish time đều trước deadline.
- Availability: đạt nếu dashboard có thể truy cập trong service window.
- Accuracy: đạt nếu đối soát được Metric Owner chấp thuận và không có lỗi nghiêm trọng ở phân đoạn dữ liệu.
- Performance: chỉ kết luận đạt sau khi đo P95 theo cửa sổ đã quy định.

### 13.4. Ví dụ ngày không đạt

Giả định pipeline hoàn tất lúc 06:10 nhưng thiếu file của hai cửa hàng. Watermark không thể xác nhận toàn bộ nguồn tới cuối ngày trước. Dashboard vẫn mở được và hiển thị tổng số liệu hiện có.

Kết quả:

- Availability có thể đạt.
- Freshness không đạt.
- Completeness không đạt.
- Accuracy chưa thể chứng nhận cho tổng doanh thu toàn hệ thống.

Hành động: gắn trạng thái Delayed/Partial, nêu rõ hai cửa hàng thiếu dữ liệu, thông báo owner, không trình bày số liệu như tổng đã hoàn tất. Khi file đến, nạp lại, đối soát và cập nhật trạng thái.

## 14. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Dashboard mở được nhưng số liệu cũ | Chỉ đo availability, không đo watermark | Thêm freshness SLI end-to-end |
| Refresh thành công nhưng thiếu dữ liệu | Job status không kiểm tra completeness | Kiểm tra manifest, partition và control total |
| Availability tháng cao nhưng người dùng vẫn bị gián đoạn | Service window hoặc transaction chưa phù hợp | Định nghĩa user journey và cửa sổ đo |
| Accuracy 99,9% nhưng KPI vẫn sai | Chỉ đo rule pass rate hoặc lấy trung bình | Đối soát KPI trọng yếu và phân tích severity |
| Tỷ lệ availability không thể so sánh | Mỗi nhóm dùng service window khác | Công bố cửa sổ và mẫu số |
| Alert quá nhiều | Thiếu severity, deduplication và owner | Gom nhóm, burn-rate alert và runbook |
| SLO liên tục bị trượt | Mục tiêu không khả thi hoặc dependency yếu | Đo baseline và cải thiện bottleneck |
| SLO quá dễ đạt | Mục tiêu không phản ánh nhu cầu người dùng | Rà soát service tier và impact |
| Dữ liệu trễ nhưng vẫn hiển thị như mới | Thiếu trạng thái Delayed/Preliminary | Hiển thị watermark và cảnh báo |
| KPI sai nhưng vẫn được publish | Không có accuracy gate | Chặn chứng nhận khi control thất bại |
| Error budget bị dùng hết nhưng vẫn phát hành tính năng | Không có policy reliability | Gắn release policy với error budget |
| Sự cố đóng mà không có bài học | Thiếu post-incident review | Ghi nguyên nhân, action, owner và deadline |

## 15. Checklist thiết lập mục tiêu dịch vụ

### 15.1. Định nghĩa dịch vụ

- [ ] Có Service ID, mục đích và audience.
- [ ] Có Service Owner, Data Owner và Metric Owner.
- [ ] Có service tier và service window.
- [ ] Có dependency map từ nguồn tới dashboard.
- [ ] Có support path và runbook.

### 15.2. Freshness

- [ ] Event time, source commit time và ingestion time được phân biệt.
- [ ] Watermark có quy tắc xác nhận rõ.
- [ ] Deadline và lịch ngày làm việc được thống nhất.
- [ ] Late-arriving data và backfill có chính sách.
- [ ] Đo end-to-end tới lúc người dùng có thể xem.
- [ ] Có trạng thái Delayed/Partial/Preliminary.

### 15.3. Availability

- [ ] Service window và eligible minutes được định nghĩa.
- [ ] User transaction được chọn để đo.
- [ ] Downtime start/end và planned maintenance có quy tắc.
- [ ] Availability được tách khỏi freshness.
- [ ] Có monitoring và incident owner.
- [ ] Có ngưỡng và cách báo cáo theo kỳ.

### 15.4. Accuracy và chất lượng

- [ ] Có nguồn tham chiếu có thẩm quyền.
- [ ] Metric definition và grain được duyệt.
- [ ] Có reconciliation rule và tolerance theo KPI.
- [ ] Completeness, validity, uniqueness và consistency được đo riêng.
- [ ] KPI trọng yếu có gate trước publish.
- [ ] Sai lệch có severity, owner và evidence.

### 15.5. SLO và vận hành

- [ ] Mỗi SLI có công thức và nguồn đo.
- [ ] SLO có cửa sổ đo và mục tiêu.
- [ ] SLA được phê duyệt nếu có cam kết với bên sử dụng.
- [ ] Error budget và burn rate được theo dõi phù hợp.
- [ ] Alert có owner, severity và hành động.
- [ ] Có incident response và post-incident review.
- [ ] Có lịch rà soát SLO và thông báo thay đổi.

## 16. Bài tập thực hành

Một doanh nghiệp bán lẻ vận hành dashboard doanh thu toàn quốc. Dashboard phải sẵn sàng trước 07:00 mỗi ngày làm việc, dữ liệu phải tới hết ngày trước, và Net Sales cần đối soát với control của Finance. Dịch vụ cam kết hoạt động trong service window 06:00–20:00 các ngày làm việc.

Giả định một tháng có 22 ngày làm việc, mỗi ngày có 14 giờ service window. Các bài độc lập trừ khi đề bài yêu cầu dùng cùng dữ kiện.

### Bài 1 — Phân biệt SLA, SLO và SLI

Viết một SLI, SLO và SLA cho freshness của dashboard. Nêu công thức, cửa sổ đo và đối tượng nhận cam kết.

### Bài 2 — Tính freshness compliance

Trong 22 ngày làm việc, dashboard đạt watermark và deadline ở 21 ngày. Tính freshness compliance. Nếu SLO là 95%, dịch vụ đạt hay trượt?

### Bài 3 — Tính availability

Có 3 lần gián đoạn không kế hoạch: 12 phút, 18 phút và 25 phút trong tháng. Tính eligible service minutes, downtime và availability. So sánh với SLO 99,5%.

### Bài 4 — Đánh giá freshness dù refresh thành công

Một ngày, refresh hoàn tất lúc 06:20 nhưng thiếu dữ liệu của hai cửa hàng; watermark chưa đạt hết ngày trước. Dashboard mở được lúc 06:25. Xác định mục tiêu nào đạt/trượt và trạng thái nên hiển thị.

### Bài 5 — Đánh giá accuracy

Finance control có Net Sales 1.100.000.000 VND; BI hiển thị 1.100.500.000 VND. Tính variance tuyệt đối và tương đối. Nếu tolerance là ±0,05%, kết quả có nằm trong tolerance không? Nêu các kiểm tra tiếp theo.

### Bài 6 — Thiết kế SLO theo tier

Đề xuất freshness, availability và accuracy control cho ba dịch vụ: dashboard điều hành, báo cáo ngân sách tháng và workbook phân tích cá nhân. Giải thích sự khác nhau về service window và support.

### Bài 7 — Thiết kế cảnh báo và incident

Một pipeline có nguy cơ trễ deadline, sau đó accuracy check thất bại. Thiết kế cảnh báo sớm, cảnh báo vi phạm, người nhận, hành động và quy trình khôi phục.

### Bài 8 — Lập service profile

Tạo service profile cho một dashboard gồm Service ID, purpose, tier, owner, source, service window, SLI, SLO, tolerance, support path, monitoring và review date.

## 17. Gợi ý tự đối chiếu

### Bài 1

Ví dụ:

- SLI: số ngày watermark tới 23:59:59 ngày trước và dashboard sẵn sàng trước 07:00 chia tổng ngày làm việc cần cập nhật.
- SLO: ít nhất 95% ngày làm việc trong tháng đạt điều kiện.
- SLA: cam kết với Ban điều hành rằng dashboard có dữ liệu hoàn tất trước 07:00 trong ít nhất 95% ngày làm việc, theo lịch đã công bố.

SLA cần ghi rõ lịch nghỉ, ngoại lệ, người nhận thông báo và cách xử lý khi không đạt.

### Bài 2

Freshness compliance = 21 / 22 × 100% ≈ 95,45%.

Nếu SLO là 95%, kết quả đạt. Tuy nhiên, vẫn phải xem ngày trượt, nguyên nhân và tác động; tỷ lệ đạt không làm mất nhu cầu xử lý ngày dữ liệu bị thiếu.

### Bài 3

- Eligible service minutes = 22 × 14 × 60 = 18.480 phút.
- Downtime = 12 + 18 + 25 = 55 phút.
- Availability = (18.480 − 55) / 18.480 × 100% ≈ 99,702%.

Kết quả cao hơn 99,5%, nên đạt SLO theo giả định service window và quy tắc downtime đã nêu.

### Bài 4

- Availability: có thể đạt vì dashboard mở được và người dùng truy cập được.
- Freshness: trượt vì watermark chưa tới hết ngày trước.
- Completeness: trượt vì thiếu hai cửa hàng.
- Accuracy: chưa được chứng nhận cho tổng toàn quốc vì nguồn đối soát chưa đầy đủ.

Nên hiển thị Delayed/Partial, ghi rõ hai cửa hàng thiếu dữ liệu và watermark hiện tại. Không trình bày tổng hiện có như số liệu cuối cùng.

### Bài 5

- Variance = 1.100.500.000 − 1.100.000.000 = 500.000 VND.
- Relative variance = 500.000 / 1.100.000.000 × 100% ≈ 0,0455%.
- Vì 0,0455% nhỏ hơn 0,05%, kết quả nằm trong tolerance.

Tiếp tục kiểm tra giao dịch hoàn trả, rounding, thời điểm ghi nhận, duplicate, missing records và phân bố chênh lệch theo cửa hàng/khu vực. Metric Owner phải xác nhận tolerance và chấp nhận kết quả theo chính sách.

### Bài 6

Một hướng tham khảo:

| Dịch vụ | Freshness | Availability | Accuracy |
|---|---|---|---|
| Dashboard điều hành | Hằng ngày trước giờ họp hoặc gần thời gian thực theo nhu cầu | Service window rộng, ưu tiên cao | KPI trọng yếu phải qua control gate |
| Báo cáo ngân sách tháng | Theo lịch close và deadline Finance | Tập trung quanh kỳ chốt và giờ làm việc | Đối soát với nguồn Finance được duyệt |
| Workbook cá nhân | Snapshot hoặc cập nhật theo nhu cầu | Best effort, không cam kết Production | Người dùng xác nhận nguồn và công thức trước khi dùng |

Không gán cùng một SLO cho ba loại dịch vụ vì tác động và nhu cầu khác nhau.

### Bài 7

- Cảnh báo sớm khi source batch chưa đến gần cutoff.
- Cảnh báo freshness breach khi watermark không đạt deadline.
- Cảnh báo accuracy breach khi control vượt tolerance.
- Data Operations nhận lỗi pipeline; Data Steward nhận lỗi chất lượng; Metric Owner và Data Owner nhận sai lệch KPI; Report Owner thông báo người dùng.
- Gắn nhãn Delayed/Partial hoặc chặn publish khi KPI trọng yếu không đạt.
- Điều tra nguồn, ingestion, transformation, model và control.
- Nạp bù, chạy lại kiểm tra, đối soát và chỉ công bố khi người có thẩm quyền xác nhận.

### Bài 8

Service profile nên có:

| Trường | Ví dụ |
|---|---|
| Service ID | BI-SALES-EXEC |
| Purpose | Theo dõi Net Sales và hiệu quả bán hàng |
| Tier | Tier 1 |
| Owner | Sales Report Owner |
| Source | Curated Sales Model |
| Service window | 06:00–20:00 ngày làm việc |
| Freshness SLI/SLO | Watermark tới hết ngày trước trước 07:00; đạt ≥95% ngày làm việc |
| Availability SLI/SLO | Eligible minutes trừ downtime; ≥99,5% |
| Accuracy | Net Sales đối soát với Finance control trong tolerance đã duyệt |
| Support path | BI Operations / Data Operations |
| Monitoring | Batch, watermark, refresh, user transaction, reconciliation |
| Review date | Ngày rà soát mục tiêu tiếp theo |

Các giá trị là ví dụ. Owner phải xác nhận lịch, tolerance, nguồn tham chiếu và khả năng vận hành trước khi công bố thành SLA.

**Ghi nhớ:** Một mục tiêu dịch vụ BI phải có định nghĩa, công thức, cửa sổ đo, nguồn đo, ngưỡng và người chịu trách nhiệm. Đo freshness bằng watermark và deadline; đo availability bằng user transaction trong service window; đo accuracy bằng đối soát với nguồn có thẩm quyền và quy tắc đã duyệt. Tách ba mục tiêu này giúp phát hiện đúng loại lỗi, cảnh báo đúng người và giữ báo cáo đáng tin cậy khi phục vụ quyết định kinh doanh.

