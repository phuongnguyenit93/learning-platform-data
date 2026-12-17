# Theo dõi chi phí, dung lượng và nhu cầu mở rộng

> **Chương:** Vận hành  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện các thành phần tạo chi phí trong một hệ thống BI.
- Thu thập dữ liệu chi phí, mức sử dụng và năng lực từ hóa đơn, hệ thống cloud và nền tảng BI.
- Phân bổ chi phí theo môi trường, phòng ban, sản phẩm, workspace, dataset hoặc workload.
- Xây dựng chỉ số unit economics như chi phí trên người dùng hoạt động, truy vấn, refresh và báo cáo.
- Theo dõi utilization, concurrency, query latency, refresh duration, storage growth và capacity headroom.
- Lập ngân sách, dự báo nhu cầu và nhận diện bất thường chi phí.
- Tối ưu mô hình dữ liệu, truy vấn, lịch refresh, license và dung lượng lưu trữ.
- Xác định khi nào cần scale up, scale out, tối ưu hoặc chuyển workload.
- Đánh giá trade-off giữa chi phí, hiệu năng, độ mới dữ liệu và SLA.
- Thiết lập quy trình FinOps và kiểm soát mở rộng có owner, ngân sách và bằng chứng.

## 2. Vì sao phải theo dõi chi phí và năng lực BI?

Một hệ thống BI không chỉ tốn chi phí license của công cụ dashboard. Chi phí thực tế có thể đến từ nhiều lớp:

- License người dùng và quyền truy cập.
- Capacity hoặc tài nguyên xử lý của nền tảng BI.
- Compute của warehouse, database và pipeline.
- Storage cho raw data, warehouse, extract, snapshot và backup.
- Network transfer, API call và data egress.
- Gateway, connector, orchestration và công cụ giám sát.
- Nhân lực vận hành, hỗ trợ và nhà cung cấp.

Khi số người dùng, số dashboard, dữ liệu và tần suất refresh tăng, workload có thể vượt năng lực hiện tại. Hậu quả có thể là truy vấn chậm, refresh trễ, timeout, queue dài hoặc chi phí tăng nhanh hơn giá trị kinh doanh.

Mục tiêu vận hành không phải giảm chi phí bằng mọi giá. Cần duy trì mức dịch vụ phù hợp với quyết định kinh doanh, sử dụng tài nguyên hiệu quả và chỉ mở rộng khi có bằng chứng về nhu cầu.

### 2.1. Ba câu hỏi quản trị

1. **Đang chi bao nhiêu và cho việc gì?** Xác định khoản cố định, khoản biến đổi và workload tạo chi phí.
2. **Năng lực hiện tại còn bao nhiêu?** Đo mức dùng trung bình, peak, concurrency, latency và headroom.
3. **Khi nào cần hành động?** Tối ưu, điều chỉnh lịch, thay đổi license, tăng capacity hay thiết kế lại workload.

## 3. Các thành phần chi phí của hệ thống BI

| Nhóm chi phí | Ví dụ | Đặc điểm |
|---|---|---|
| User licensing | Creator, Explorer, Viewer, Pro hoặc quyền truy cập theo người dùng | Có thể cố định theo số seat hoặc hợp đồng |
| BI capacity | Capacity node, instance hoặc compute tier | Phụ thuộc gói, thời gian sử dụng và mức tải |
| Warehouse/database compute | Query, slot, cluster, virtual warehouse | Thường biến đổi theo thời gian và workload |
| Storage | Warehouse, object storage, extract, snapshot, backup | Tăng theo dung lượng và thời hạn lưu |
| Data integration | ETL/ELT, connector, API, orchestration | Có thể tính theo lượt chạy, volume hoặc compute |
| Network | Egress, cross-region transfer, gateway traffic | Tăng khi dữ liệu di chuyển nhiều |
| Observability | Log, monitoring, tracing và alert | Có thể tăng theo volume log và retention |
| Support/operations | Support plan, managed service, nhân lực | Cố định hoặc phân bổ theo dịch vụ |
| Reliability | Backup, disaster recovery, redundancy | Tăng chi phí để giảm rủi ro gián đoạn |

### 3.1. Fixed, variable và shared cost

- **Fixed cost:** khoản tương đối ổn định trong kỳ, ví dụ gói license tối thiểu hoặc support plan.
- **Variable cost:** thay đổi theo mức dùng, ví dụ warehouse query compute, storage growth hoặc egress.
- **Shared cost:** dùng chung cho nhiều phòng ban hoặc sản phẩm, ví dụ capacity chung, gateway và monitoring.

Không nên gán toàn bộ chi phí shared cho một nhóm chỉ vì nhóm đó có nhiều dashboard. Cần chọn cost driver hợp lý và công bố cách phân bổ.

### 3.2. Tổng chi phí BI

Một mô hình tổng quát:

~~~text
Total BI Cost
  = User Licensing
  + BI Platform Capacity
  + Warehouse / Database Compute
  + Storage
  + Data Integration
  + Network / Egress
  + Monitoring / Support
  + Other Allocated Costs
~~~

Phải thống nhất kỳ tính, đơn vị tiền tệ, thuế, discount, credit, reservation và khoản chi phí được phân bổ. Khi so sánh tháng này với tháng trước, cần cùng phạm vi và cách ghi nhận.

## 4. Lập danh mục chi phí và nguồn dữ liệu

Để giải thích được chi phí, cần kết hợp dữ liệu tài chính với metadata và telemetry kỹ thuật.

### 4.1. Nguồn dữ liệu

| Nguồn | Thông tin cần lấy |
|---|---|
| Hóa đơn/usage report nhà cung cấp | Chi phí thực tế, SKU, usage quantity, credit và billing period |
| License inventory | User, role, license type, trạng thái và ngày sử dụng gần nhất |
| BI activity log | Report view, query, export, refresh và người dùng hoạt động |
| Warehouse billing/usage | Compute, query duration, bytes scanned, storage và concurrency |
| Pipeline scheduler | Run count, duration, failure, retry và data volume |
| Capacity metrics | CPU/memory hoặc utilization unit, queue, overload và throttling |
| Storage inventory | Dung lượng theo dataset, partition, extract và backup |
| CMDB/data catalog | Owner, environment, criticality và dependency |
| Finance/budget | Cost center, budget, actual, commitment và forecast |

### 4.2. Chuẩn hóa metadata phân bổ

Mỗi workload nên có metadata đủ để xác định ai sở hữu và chi phí thuộc đâu:

- Environment: dev, test, staging hoặc production.
- Service/product: BI service hoặc ứng dụng sử dụng dữ liệu.
- Workspace/project/site.
- Department/cost center.
- Dataset/model/report ID.
- Business owner và technical owner.
- Criticality/SLA.
- Cost allocation tag hoặc billing label.

Nếu thiếu tag, tạo nhóm chi phí chưa phân bổ và giao owner xử lý. Không phân bổ tùy tiện để bảng tổng hợp có vẻ đầy đủ.

### 4.3. Đối soát dữ liệu chi phí

- Đối chiếu tổng usage report với hóa đơn theo billing period.
- Kiểm tra currency, timezone, thuế và credit.
- Tách chi phí một lần khỏi recurring cost.
- Phân biệt reservation/commitment với mức sử dụng thực tế.
- Kiểm tra dữ liệu thiếu tag hoặc ghi nhận trễ.
- Ghi rõ chi phí ước tính và chi phí đã invoice.

## 5. Phân bổ chi phí: showback và chargeback

**Showback** cho nhóm sử dụng biết chi phí mà họ tạo ra hoặc được phân bổ. **Chargeback** đưa khoản chi phí đó vào ngân sách hoặc sổ chi phí của nhóm theo chính sách tài chính.

### 5.1. Các cách phân bổ

| Cost driver | Cách phân bổ | Khi phù hợp |
|---|---|---|
| Số license | Theo seat được cấp hoặc seat hoạt động | Chi phí license theo người dùng |
| Query compute | Theo compute unit, slot time hoặc query cost | Workload warehouse có telemetry |
| Storage | Theo GB/TB-month | Dataset, extract, backup |
| Refresh | Theo thời lượng hoặc compute của từng run | Pipeline có run metadata |
| Capacity | Theo utilization hoặc tỷ trọng workload | Nền tảng BI dùng chung |
| Shared platform | Theo tỷ trọng người dùng, workload hoặc ngân sách đã thỏa thuận | Gateway, monitoring, support |

### 5.2. Ví dụ phân bổ capacity chung

Một capacity có tổng chi phí giả định 1.800 USD/tháng. Theo usage telemetry đã thống nhất:

- Finance dùng 40%.
- Sales dùng 35%.
- Operations dùng 25%.

Phân bổ:

| Nhóm | Tỷ trọng | Chi phí phân bổ |
|---|---:|---:|
| Finance | 40% | 720 USD |
| Sales | 35% | 630 USD |
| Operations | 25% | 450 USD |
| **Tổng** | **100%** | **1.800 USD** |

Đây là showback theo tỷ trọng sử dụng. Nếu chuyển thành chargeback, Finance cần phê duyệt driver, quy tắc làm tròn và cách xử lý phần chi phí nền tảng không thể quy trực tiếp.

### 5.3. Tránh tạo động cơ sai

Nếu tính phí chỉ theo số lần mở dashboard, nhóm có thể hạn chế người dùng truy cập dữ liệu cần thiết. Nếu tính theo số query, nhóm có thể tránh phân tích sâu. Cost driver phải phản ánh mức tiêu thụ tài nguyên và mục tiêu kinh doanh, đồng thời tránh khuyến khích hành vi làm giảm giá trị BI.

## 6. Unit economics cho BI

Unit economics giúp theo dõi chi phí trên một đơn vị hoạt động. Cần định nghĩa mẫu số nhất quán và tránh so sánh các dịch vụ khác nhau như thể có cùng mức giá trị.

### 6.1. Các chỉ số cơ bản

| Chỉ số | Công thức |
|---|---|
| Cost per active user | Chi phí BI được phân bổ / Monthly Active Users |
| Cost per report | Chi phí workload report được phân bổ / Số report hoạt động |
| Cost per query | Compute cost được phân bổ / Số query thành công |
| Cost per refresh | Chi phí compute/orchestration / Số refresh thành công |
| Cost per GB stored | Storage cost / GB-month |
| Cost per business transaction analyzed | Chi phí BI được phân bổ / Số giao dịch phân tích |
| Cost per successful pipeline run | Chi phí pipeline / Số run thành công |

### 6.2. Lưu ý khi diễn giải

- Cost per report chỉ có ý nghĩa nếu cách phân bổ chi phí chung được ghi rõ.
- Cost per user cần phân biệt user được cấp license và user hoạt động.
- Cost per query phải xét độ phức tạp; một query nặng có thể tiêu tốn tài nguyên hơn nhiều query nhỏ.
- Cost per refresh cần tính cả retry và failed run nếu chúng tiêu thụ tài nguyên.
- Không tối ưu một chỉ số đơn lẻ nếu làm giảm SLA hoặc chất lượng quyết định.

### 6.3. Cost-to-value

Ngoài chi phí, có thể theo dõi giá trị tạo ra:

- Thời gian chuẩn bị báo cáo giảm.
- Thời gian ra quyết định rút ngắn.
- Tỷ lệ lỗi thủ công giảm.
- Tỷ lệ người dùng sử dụng KPI chuẩn tăng.
- Quyết định tồn kho/giá bán được cải thiện.
- Báo cáo tuân thủ được hoàn thành đúng hạn.

Không nên quy đổi lợi ích thành tiền nếu không có phương pháp và owner xác nhận. Có thể báo cáo cả cost metric và outcome metric riêng biệt.

## 7. Theo dõi năng lực và utilization

Năng lực (capacity) là khả năng hệ thống xử lý workload trong một khoảng thời gian mà vẫn đáp ứng yêu cầu hiệu năng và độ sẵn sàng.

### 7.1. Các thành phần năng lực

- **CPU/compute:** sức xử lý truy vấn, transform và refresh.
- **Memory:** khả năng giữ model, cache và workload đồng thời.
- **Storage:** dung lượng dữ liệu, extract, log và backup.
- **Concurrency:** số truy vấn hoặc refresh chạy cùng lúc.
- **Throughput:** số query, batch hoặc người dùng được phục vụ trong kỳ.
- **Network:** băng thông và giới hạn kết nối.
- **Quota/rate limit:** giới hạn API, connector hoặc dịch vụ.
- **Queue:** workload chờ tài nguyên trước khi thực thi.

### 7.2. Utilization và headroom

Công thức tham khảo:

~~~text
Peak Utilization (%) = Peak Resource Used / Available Capacity * 100

Capacity Headroom (%) = 100 - Peak Utilization (%)
~~~

Ví dụ capacity có peak utilization 82% thì headroom theo cách tính đơn giản là 18%. Tuy nhiên, cần xét thời gian duy trì peak, queue, latency và loại tài nguyên. Một mức CPU trung bình 40% không loại trừ tình trạng memory hoặc concurrency bị nghẽn.

### 7.3. Theo dõi theo thời gian

Không chỉ xem giá trị trung bình tháng. Theo dõi:

- Average, p95 và peak utilization.
- Số phút/giờ vượt ngưỡng.
- Query latency p50/p95/p99.
- Queue wait time và concurrency.
- Refresh duration và tỷ lệ đúng SLA.
- Memory pressure, spill hoặc throttling nếu nền tảng cung cấp.
- Storage growth và thời gian còn lại trước quota.
- Error/timeout rate.

Đo theo giờ/ngày để phát hiện giờ cao điểm, theo tuần/tháng để nhận diện xu hướng.

## 8. Thiết lập dashboard chi phí và năng lực

Dashboard vận hành nên trả lời được chi phí đang tăng ở đâu, workload nào chiếm tài nguyên và có cần hành động hay không.

### 8.1. Nhóm KPI đề xuất

**Chi phí:**

- Actual spend theo ngày/tháng.
- Budget và forecast.
- Variance tuyệt đối và phần trăm.
- Chi phí theo department, workspace, environment và workload.
- Cost per active user/query/refresh.
- Chi phí chưa phân bổ.

**Năng lực:**

- Peak/average utilization.
- Headroom.
- Concurrency và queue wait.
- Query latency p95.
- Refresh success và duration.
- Storage hiện tại và tốc độ tăng.
- Throttling/timeout/error rate.

**Giá trị và SLA:**

- Số người dùng hoạt động.
- Report adoption.
- Tỷ lệ refresh đúng SLA.
- Thời gian tạo báo cáo.
- Sự cố do thiếu capacity.
- Outcome metric theo use case.

### 8.2. Thiết kế dashboard

- Có bộ lọc kỳ, môi trường, cost center và workload.
- Phân biệt actual, budget, forecast và estimate.
- Cho phép drill từ tổng chi phí đến SKU, query, dataset hoặc run.
- Hiển thị source timestamp và billing period.
- Đánh dấu chi phí chưa phân bổ.
- Dùng cùng currency và quy tắc quy đổi.
- Hiển thị ngưỡng cảnh báo và owner xử lý.
- Tránh trộn cost đã invoice với usage estimate mà không có nhãn.

### 8.3. Ví dụ cảnh báo

- Actual spend vượt 90% budget trước ngày 20 của tháng.
- Forecast cuối tháng vượt budget hơn 10%.
- Peak utilization trên ngưỡng nội bộ liên tục nhiều ngày.
- p95 query latency vượt SLO.
- Refresh SLA giảm dưới mục tiêu.
- Storage tăng nhanh bất thường.
- Cost per active user tăng trong khi số người dùng không tăng.

Ngưỡng cần được xác định theo baseline và SLA của tổ chức, không dùng chung một con số cho mọi hệ thống.

## 9. Lập ngân sách và dự báo

Ngân sách BI nên được xây từ workload dự kiến và cam kết nhà cung cấp, không chỉ lấy chi phí tháng trước nhân 12.

### 9.1. Cấu trúc ngân sách

- License/seat và mức cam kết tối thiểu.
- BI capacity hoặc instance.
- Warehouse compute.
- Storage và backup.
- Data integration/API.
- Network/egress.
- Monitoring/support.
- Dự phòng cho tăng trưởng và sự cố.

### 9.2. Công thức forecast

Một mô hình đơn giản:

~~~text
Forecast Cost
  = Fixed Commitments
  + Forecast Variable Consumption
  + Planned Expansion
  - Expected Credits / Savings
~~~

Forecast variable consumption có thể dựa trên số query, compute unit, số refresh, volume dữ liệu, storage growth hoặc số người dùng dự kiến.

### 9.3. Dự báo dung lượng lưu trữ

~~~text
Forecast Storage
  = Current Storage
  + Average Daily Net Growth * Forecast Days
~~~

Ví dụ: hiện có 2,4 TB, tăng ròng trung bình 35 GB/ngày. Trong 30 ngày, dung lượng dự báo tăng khoảng 1,05 TB, tổng khoảng 3,45 TB nếu dùng đơn vị thập phân. Cần kiểm tra growth có ổn định hay bị ảnh hưởng bởi backfill, retention hoặc snapshot lớn.

### 9.4. Scenario planning

Lập ít nhất ba kịch bản:

- **Base:** tăng trưởng theo xu hướng hiện tại.
- **High growth:** người dùng, dữ liệu hoặc query tăng nhanh hơn dự kiến.
- **Optimization:** giảm compute/storage nhờ cải tiến model, lịch và retention.

Mỗi kịch bản cần ghi giả định, nguồn số liệu, owner và thời điểm cập nhật.

## 10. Phát hiện bất thường chi phí

Một mức tăng chi phí chưa chắc là bất thường. Có thể do volume kinh doanh tăng, backfill đã được phê duyệt, mở thêm workspace hoặc tăng thời gian lưu dữ liệu.

### 10.1. Các tín hiệu cần kiểm tra

- Chi phí tăng nhưng active user và workload không đổi.
- Query scan volume tăng đột ngột.
- Một job retry nhiều lần hoặc chạy vòng lặp.
- Refresh schedule bị nhân đôi.
- Một workspace/test environment quên tắt.
- Extract hoặc snapshot tăng nhanh.
- Egress tăng do chuyển dữ liệu liên vùng.
- License được cấp nhưng không có hoạt động.
- Capacity bị scale lên nhưng không được scale xuống theo policy.
- Chi phí không có cost center hoặc owner.

### 10.2. Quy trình xử lý cost anomaly

1. Xác nhận số liệu billing đã đủ dữ liệu và đúng kỳ.
2. Xác định dịch vụ, SKU, region, workspace và workload tăng.
3. So sánh usage với baseline, volume và release gần nhất.
4. Kiểm tra retry, schedule, query và storage growth.
5. Xác định tăng trưởng hợp lệ hay lỗi cấu hình.
6. Ước tính tác động đến forecast.
7. Chọn containment an toàn, không làm gián đoạn report trọng yếu.
8. Giao owner và deadline.
9. Theo dõi chi phí sau khi xử lý.

Không tắt workload production chỉ vì chi phí tăng trước khi đánh giá tác động đến SLA và quyết định kinh doanh.

## 11. Tối ưu chi phí compute và truy vấn

Tối ưu nên bắt đầu từ workload tạo chi phí lớn hoặc ảnh hưởng hiệu năng. Cần đo trước/sau để xác nhận cải tiến.

### 11.1. Tối ưu truy vấn

- Chỉ chọn cột cần thiết, tránh quét toàn bảng.
- Lọc dữ liệu sớm khi có thể.
- Kiểm tra partition pruning và clustering/index phù hợp.
- Tránh join gây fanout hoặc xử lý lặp.
- Dùng query folding trong Power Query khi connector hỗ trợ.
- Giảm transform không cần thiết trong lớp BI.
- Dùng aggregate table/materialized view cho truy vấn lặp lại.
- Kiểm tra execution plan và bytes scanned.
- Giới hạn query không có filter hoặc trả dữ liệu quá chi tiết nếu không cần.

### 11.2. Tối ưu semantic model

- Chọn grain phù hợp.
- Loại bỏ cột không dùng và cardinality cao không cần thiết.
- Dùng star schema khi phù hợp.
- Tối ưu measure/calculated field và relationship.
- Tránh tạo nhiều bản sao model không cần thiết.
- Dùng incremental refresh/partition khi dữ liệu phù hợp.
- Tách workload nặng khỏi model phục vụ dashboard tương tác nếu cần.

### 11.3. Cân bằng cache, compute và storage

Cache có thể giảm query compute và latency nhưng cần storage/memory và có rủi ro stale data. Materialized view/aggregate giúp truy vấn nhanh hơn nhưng thêm chi phí refresh và lưu trữ.

Quyết định dựa trên tần suất truy vấn, độ mới dữ liệu, chi phí refresh và SLA. Không bật cache hoặc aggregate cho mọi thứ mà không đo lợi ích.

## 12. Tối ưu refresh và pipeline

Refresh quá thường xuyên có thể tiêu tốn compute mà không tạo thêm giá trị nếu nguồn không có dữ liệu mới.

### 12.1. Phân loại refresh

| Loại | Cách vận hành | Lưu ý chi phí |
|---|---|---|
| Full refresh | Nạp/xử lý toàn bộ phạm vi | Tốn compute và thời gian khi dữ liệu lớn |
| Incremental refresh | Chỉ xử lý phần thay đổi | Cần watermark và xử lý late-arriving data |
| Event-driven | Chạy khi có sự kiện | Tránh trigger lặp và burst quá lớn |
| Scheduled batch | Chạy theo lịch | Gom workload vào cửa sổ phù hợp |
| On-demand | Người dùng yêu cầu | Cần quota, queue và kiểm soát đồng thời |

### 12.2. Cải thiện lịch

- Tránh chạy đồng loạt nhiều refresh nặng vào cùng thời điểm.
- Ưu tiên job theo SLA và dependency.
- Coalesce yêu cầu trùng nếu có thể.
- Bỏ qua refresh khi nguồn không thay đổi nếu cơ chế hỗ trợ.
- Đặt concurrency limit và timeout.
- Giảm retry vô hạn.
- Dùng incremental processing khi đúng nghiệp vụ.
- Theo dõi refresh success, duration và cost per run.

### 12.3. Không giảm refresh bằng cách làm sai freshness

Nếu dashboard cần dữ liệu mỗi 15 phút để điều hành, không tự đổi thành mỗi ngày chỉ để giảm compute. Hãy trao đổi với Business Owner về freshness requirement và cân nhắc tách KPI cần realtime khỏi báo cáo phân tích lịch sử.

## 13. Tối ưu storage và vòng đời dữ liệu

Storage cost không chỉ là dữ liệu fact hiện hành. Extract, staging, snapshot, backup, log và bản export cũng chiếm dung lượng.

### 13.1. Các biện pháp

- Áp dụng retention schedule đã được phê duyệt.
- Xóa staging và temporary file khi hết thời hạn.
- Partition theo thời gian và archive dữ liệu ít truy cập nếu phù hợp.
- Loại bỏ bản extract/model/report không còn owner hoặc consumer.
- Nén hoặc chọn format lưu trữ hiệu quả.
- Giảm duplicate snapshot và bản sao không cần thiết.
- Theo dõi storage theo dataset, environment và owner.
- Kiểm tra backup retention và khả năng restore.

Không xóa dữ liệu chỉ vì ít được truy cập. Phải kiểm tra nghĩa vụ pháp lý, audit, nhu cầu lịch sử và legal hold.

### 13.2. Tiering

Có thể chia:

- Hot: truy cập thường xuyên, yêu cầu latency thấp.
- Warm: truy cập định kỳ, chấp nhận latency cao hơn.
- Cold/archive: ít truy cập, phục vụ lưu hồ sơ hoặc phục hồi.

Chọn tier theo pattern truy cập, chi phí truy xuất, thời gian khôi phục và policy. Chi phí lưu thấp hơn có thể đi kèm phí retrieval hoặc thời gian truy cập lâu hơn.

## 14. Quản lý license và mức sử dụng

License không sử dụng là một nguồn lãng phí, nhưng thu hồi nhầm license có thể làm gián đoạn người dùng hoặc vi phạm mô hình cấp quyền.

### 14.1. License inventory

Theo dõi:

- User được cấp license nào.
- Role thực tế và công việc cần làm.
- Lần hoạt động gần nhất.
- Workspace/report quan trọng đang dùng.
- License assignment owner.
- Ngày gia hạn và cam kết tối thiểu.
- Người dùng nghỉ việc/chuyển vai trò.
- Tính năng cần license cao hơn.

### 14.2. Quy trình tối ưu

1. Lấy danh sách license assignment và activity.
2. Xác định user không hoạt động theo cửa sổ thời gian đã thống nhất.
3. Gửi owner xác nhận nhu cầu trước khi thu hồi.
4. Kiểm tra report, subscription, ownership và automation phụ thuộc.
5. Chuyển quyền sở hữu tài sản nếu cần.
6. Thu hồi hoặc đổi license theo policy.
7. Theo dõi tác động và ghi nhận tiết kiệm thực tế.

Không dùng tài khoản dùng chung để giảm số license nếu điều đó làm mất audit hoặc vi phạm điều khoản sử dụng.

### 14.3. Không so sánh license chỉ theo tên

Các gói Creator/Explorer/Viewer, Pro/PPU hoặc capacity-based có quyền và điều kiện khác nhau. Phải đối chiếu hợp đồng, feature, giới hạn và cách cấp phép hiện hành của tổ chức.

## 15. Khi nào cần mở rộng capacity?

Mở rộng khi năng lực hiện tại không còn đáp ứng workload dự kiến sau khi đã xử lý các nguyên nhân lãng phí hoặc thiết kế kém. Không chỉ dựa vào một thời điểm CPU tăng cao.

### 15.1. Tín hiệu mở rộng

- Utilization cao kéo dài trong các khung giờ quan trọng.
- Headroom giảm dưới ngưỡng nội bộ.
- Query p95/p99 vượt SLO dù đã tối ưu.
- Queue wait hoặc throttling tăng.
- Refresh thường xuyên trễ SLA.
- Concurrency tăng và người dùng gặp timeout.
- Storage tiến gần quota hoặc thời gian lưu giữ bắt buộc không còn chỗ.
- Dự báo tăng trưởng vượt năng lực trước kỳ cao điểm.
- Workload mới đã được phê duyệt nhưng không thể đáp ứng bằng tài nguyên hiện tại.

### 15.2. Kiểm tra trước khi scale

1. Xác nhận telemetry và billing đúng.
2. Tách bottleneck CPU, memory, storage, concurrency, network hoặc quota.
3. Kiểm tra query/model/pipeline có thể tối ưu không.
4. Loại bỏ workload trùng, refresh thừa và license không dùng.
5. Xem xét điều chỉnh lịch hoặc tách workload.
6. Dự báo peak theo kế hoạch kinh doanh.
7. So sánh chi phí scale với lợi ích/SLA.
8. Chạy thử hoặc benchmark nếu có thể.
9. Phê duyệt ngân sách và owner.
10. Đặt tiêu chí scale-down/review sau khi mở rộng.

### 15.3. Scale up, scale out và tách workload

- **Scale up:** tăng cấu hình tài nguyên của một instance/capacity.
- **Scale out:** thêm node/instance hoặc phân tán workload nếu nền tảng hỗ trợ.
- **Workload isolation:** tách workload tương tác, refresh nặng, thử nghiệm hoặc khách hàng lớn.
- **Architecture optimization:** chuyển transform về warehouse, aggregate hoặc thay đổi thiết kế dữ liệu.

Không phải nền tảng BI nào cũng cho phép người dùng tự scale theo cùng cách. Quyền, giới hạn và mô hình tính phí phụ thuộc dịch vụ/hợp đồng.

## 16. Dự báo tăng trưởng và capacity planning

Capacity planning kết hợp tăng trưởng kinh doanh, dữ liệu và mức sử dụng hệ thống.

### 16.1. Các biến dự báo

- Số người dùng hoạt động.
- Số report/dashboard và lượt xem.
- Số query và concurrency peak.
- Số refresh và data volume mỗi lần.
- Tốc độ tăng storage.
- Số tenant/workspace/project.
- Tần suất cập nhật nguồn.
- Mùa vụ và các kỳ cao điểm.
- Dự án hoặc KPI mới được phê duyệt.

### 16.2. Dự báo theo kịch bản

Có thể dùng:

~~~text
Forecast Workload
  = Current Workload * (1 + Growth Rate) ^ Number of Periods
~~~

Công thức này chỉ phù hợp khi giả định tăng trưởng gần theo cấp số nhân và growth rate ổn định. Với workload mùa vụ, cần dùng lịch sử theo mùa và forecast theo từng giai đoạn.

### 16.3. Dự phòng năng lực

Không vận hành ở 100% utilization liên tục. Cần headroom cho burst, backfill, incident, refresh trễ và tăng trưởng bất ngờ. Mức dự phòng phụ thuộc SLO, khả năng autoscale, thời gian cấp thêm capacity và mức quan trọng của báo cáo.

## 17. Quy trình FinOps và quản trị mở rộng

FinOps là cách phối hợp Finance, Engineering và Business để hiểu, tối ưu và chịu trách nhiệm về chi phí công nghệ.

### 17.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Finance/FinOps | Ngân sách, forecast, billing reconciliation và cost policy |
| BI Platform Owner | Capacity, license, performance và vận hành |
| Data Engineering | Warehouse, pipeline, storage và query cost |
| BI Developer | Semantic model, report, cache và workload |
| Business/Data Owner | Giá trị sử dụng, SLA và ưu tiên đầu tư |
| Procurement/Vendor Manager | Hợp đồng, renewal, discount và commitment |
| Security/Compliance | Retention, access và yêu cầu kiểm soát |

### 17.2. Nhịp quản trị

- Hàng ngày: anomaly, capacity alert, refresh failure và quota.
- Hàng tuần: top cost workload, utilization, queue và hành động tối ưu.
- Hàng tháng: actual vs budget, showback/chargeback, license và forecast.
- Hàng quý: capacity plan, contract/renewal, architecture và nhu cầu kinh doanh.

Nhịp cụ thể phụ thuộc quy mô và độ biến động workload. Sự cố vượt ngưỡng cần xử lý ngay, không chờ kỳ review tiếp theo.

### 17.3. Quy trình phê duyệt mở rộng

1. Người yêu cầu nêu workload, nhu cầu và thời điểm cần.
2. BI Platform/Data Engineering cung cấp telemetry và bottleneck.
3. Team đánh giá tối ưu trước khi tăng tài nguyên.
4. Dự báo chi phí và benefit theo kịch bản.
5. Business Owner xác nhận SLA/giá trị.
6. Finance phê duyệt ngân sách.
7. Platform Owner triển khai và kiểm thử.
8. Theo dõi sau scale và review lại sau thời gian đã định.

## 18. Áp dụng trên các nền tảng BI

Giá, license, SKU, capacity và cách tính usage thay đổi theo edition, region, hợp đồng và thời điểm. Không dùng ví dụ chi phí trong bài như bảng giá chính thức; hãy lấy billing export và hợp đồng hiện hành làm nguồn kiểm soát.

### 18.1. Power BI

- Theo dõi license assignment, workspace, semantic model refresh và capacity metrics nếu môi trường có capacity.
- Phân biệt chi phí license theo user với chi phí capacity.
- Kiểm tra model size, refresh duration, concurrency, throttling và query performance.
- Tối ưu DAX, relationship, cardinality, aggregation và incremental refresh.
- Rà soát workspace/test asset không còn sử dụng.
- Đối chiếu license/capacity theo tenant setting và hợp đồng hiện hành.

### 18.2. Tableau

- Theo dõi Creator/Explorer/Viewer assignment theo hợp đồng.
- Kiểm tra workbook/view usage, extract size và extract refresh duration.
- Theo dõi tài nguyên Tableau Server hoặc usage/consumption theo Tableau Cloud plan.
- Tối ưu workbook, data source, filter, extract và query.
- Dọn workbook/extract không còn owner sau khi xác nhận consumer.
- Đánh giá nhu cầu license và capacity theo mô hình triển khai thực tế.

### 18.3. Looker

- Theo dõi usage của Explore, dashboard, query và scheduled delivery.
- Đối chiếu chi phí nền tảng Looker với compute của warehouse phía dưới.
- Kiểm tra PDT, aggregate table, datagroup và query cache.
- Tối ưu LookML, SQL, join và materialization.
- Theo dõi warehouse slot/compute/storage theo project hoặc workload.
- Đánh giá concurrency và query performance ở cả Looker lẫn warehouse.

### 18.4. Looker Studio

- Kiểm tra report usage, connector và data source.
- Theo dõi chi phí phát sinh ở BigQuery hoặc nguồn dữ liệu phía dưới nếu có.
- Tối ưu query, extract, filter và data freshness.
- Kiểm tra quota connector/API và chi phí query lặp.
- Phân biệt khả năng của Looker Studio và Looker; không cộng gộp hai sản phẩm thành một mô hình license.

### 18.5. Excel và Power Query

- Kiểm tra query refresh, workbook size, Data Model và Pivot cache.
- Đánh giá file trùng, workbook không còn owner và query chạy lặp.
- Tối ưu Power Query folding và chỉ tải dữ liệu cần thiết.
- Kiểm tra lịch refresh trên nền tảng lưu trữ/dịch vụ được tổ chức sử dụng.
- Tránh để nhiều workbook cùng quét toàn bộ nguồn hoặc refresh đồng thời.
- Theo dõi license Microsoft 365 theo hợp đồng và nhóm tính năng thực sự cần.

## 19. Ví dụ thực hành: BI service vượt ngân sách và gần hết capacity

Một doanh nghiệp theo dõi chi phí BI hàng tháng. Các con số dưới đây là giả định phục vụ bài tập, không phải báo giá của Power BI, Tableau, Looker hoặc nhà cung cấp cloud.

### 19.1. Chi phí tháng hiện tại

| Thành phần | Chi phí giả định |
|---|---:|
| 120 user licenses × 20 USD | 2.400 USD |
| BI capacity | 1.800 USD |
| Warehouse compute | 950 USD |
| Storage | 300 USD |
| Network/egress | 150 USD |
| Support/operations | 400 USD |
| **Tổng** | **6.000 USD** |

Ngân sách tháng là 5.500 USD.

- Variance = 6.000 − 5.500 = 500 USD vượt ngân sách.
- Variance % = 500 / 5.500 × 100 ≈ 9,09%.
- Có 100 monthly active users, cost per active user = 6.000 / 100 = 60 USD.

Nếu có 40 report hoạt động, phép chia 6.000 / 40 = 150 USD/report chỉ là chi phí bình quân phân bổ đơn giản, không phải chi phí biên để tạo thêm một report.

### 19.2. Năng lực hiện tại

- Peak utilization: 84% trong bốn tuần liên tiếp.
- Capacity headroom theo công thức đơn giản: 16%.
- Query p95: 8,2 giây, trong khi SLO nội bộ là 5 giây.
- Refresh đúng SLA: 92%, mục tiêu là 98%.
- Storage tăng 18% so với tháng trước.

Dữ liệu cho thấy cả chi phí và hiệu năng đều cần được điều tra. Không thể kết luận chỉ cần mua thêm capacity vì query/model hoặc lịch refresh có thể đang kém hiệu quả.

### 19.3. Yêu cầu thực hành

1. Xác định thành phần chi phí cố định, biến đổi và shared.
2. Tính variance và cost per active user.
3. Đề xuất cách phân bổ capacity chung cho các phòng ban.
4. Xác định telemetry cần thu thập để tìm workload tạo chi phí.
5. Đưa ra ít nhất ba biện pháp tối ưu compute/storage/license.
6. Đặt điều kiện để quyết định scale up hoặc scale out.
7. Đề xuất budget forecast cho ba kịch bản.
8. Nêu owner và cadence theo dõi sau khi tối ưu hoặc mở rộng.

### 19.4. Tự đối chiếu

Một phương án hợp lý:

- Kiểm tra billing export, license assignment, query compute và storage growth để xác nhận nguyên nhân vượt 500 USD.
- Rà soát 20 license không hoạt động, nhưng chỉ thu hồi sau khi owner xác nhận và kiểm tra cam kết hợp đồng. Nếu đơn giá giả định 20 USD/seat và có thể giảm thực chi, mức tiết kiệm tối đa theo phép tính là 400 USD/tháng.
- Kiểm tra query scan, refresh trùng và model có thể incremental/aggregate. Nếu warehouse compute giảm giả định 20%, tiết kiệm 190 USD/tháng trên khoản 950 USD.
- Tổng tiết kiệm giả định là 590 USD, chi phí sau tối ưu là 5.410 USD, thấp hơn ngân sách 5.500 USD khoảng 90 USD. Kết quả thực tế phải được xác nhận qua billing sau thay đổi.
- Tuy nhiên, peak utilization 84%, p95 8,2 giây và refresh SLA 92% vẫn chưa đạt SLO. Cần kiểm tra bottleneck và thử tối ưu workload trước; nếu các chỉ số tiếp tục vượt ngưỡng sau tối ưu, lập business case tăng capacity.
- Nếu mở rộng, dự báo thêm chi phí, đặt owner, thời hạn review và điều kiện scale-down khi tải giảm.

Không được kết luận đã tiết kiệm 590 USD trước khi hóa đơn/usage thực tế xác nhận. Các con số chỉ minh họa cách tính.

## 20. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chi phí tăng nhưng không rõ owner | Thiếu tag/cost allocation | Bổ sung metadata và nhóm chưa phân bổ |
| License nhiều nhưng ít người dùng | Không rà soát assignment/activity | Review với owner và tối ưu seat |
| Query compute tăng đột ngột | Query scan lớn hoặc vòng lặp | Phân tích top query và execution plan |
| Refresh queue kéo dài | Nhiều job nặng cùng thời điểm | Điều phối lịch và concurrency |
| Capacity đầy giờ cao điểm | Peak workload vượt headroom | Tối ưu trước, sau đó đánh giá scale |
| Dashboard chậm dù CPU trung bình thấp | Nghẽn memory, queue, network hoặc source | Đo từng resource và latency |
| Storage tăng bất thường | Snapshot, extract hoặc staging không được dọn | Kiểm tra retention và duplicate |
| Tiết kiệm license nhưng người dùng bị gián đoạn | Thu hồi không có xác nhận | Kiểm tra role, owner và dependency |
| Scale lên nhưng hiệu năng không cải thiện | Bottleneck ở query/model/source | Tìm đúng bottleneck trước khi scale |
| Scale xuống gây timeout | Không tính peak và seasonality | Dùng telemetry theo giờ và forecast |
| Cache giảm compute nhưng dữ liệu cũ | Freshness policy không phù hợp | Cân bằng cache TTL và SLA |
| Showback gây tranh cãi | Cost driver thiếu minh bạch | Công bố phương pháp và đối soát |
| Dự báo sai | Không xét seasonality/backfill/commitment | Xây scenario và ghi giả định |
| Chi phí Looker bị hiểu sai | Chỉ nhìn platform fee, bỏ warehouse | Đối chiếu cả platform và compute nguồn |
| Workbook refresh quá nhiều | Nhiều bản sao query cùng nguồn | Chuẩn hóa nguồn và lịch refresh |

## 21. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Nhập billing data | Có billing period, currency và source |
| **AC-02** | Đối soát hóa đơn | Tổng actual khớp nguồn tài chính trong tolerance |
| **AC-03** | Cost không có owner/tag | Được đưa vào nhóm chưa phân bổ |
| **AC-04** | Phân loại fixed/variable/shared | Quy tắc được ghi rõ |
| **AC-05** | Showback theo department | Tổng phân bổ khớp shared cost |
| **AC-06** | Tính cost per active user | Mẫu số MAU đúng định nghĩa |
| **AC-07** | Tính cost per query | Chỉ rõ query count và compute allocation |
| **AC-08** | Tính cost per refresh | Có cả run thành công và failed run theo policy |
| **AC-09** | Dashboard actual vs budget | Variance tuyệt đối/phần trăm đúng |
| **AC-10** | Forecast tháng | Có fixed, variable, commitment và giả định |
| **AC-11** | Cost anomaly | Cảnh báo theo baseline và ngưỡng |
| **AC-12** | Query compute tăng | Truy được top workload gây tăng |
| **AC-13** | License không hoạt động | Có owner xác nhận trước khi thu hồi |
| **AC-14** | Peak utilization cao | Có duration, resource và headroom |
| **AC-15** | Query p95 vượt SLO | Có trace/workload để điều tra |
| **AC-16** | Refresh SLA giảm | Xác định job, dependency và duration |
| **AC-17** | Storage tăng nhanh | Có phân tích dataset/partition |
| **AC-18** | Refresh trùng lịch | Có queue/coalesce/concurrency policy |
| **AC-19** | Cache thay đổi | Freshness vẫn đáp ứng yêu cầu |
| **AC-20** | Retention dọn dữ liệu | Không xóa dữ liệu còn nghĩa vụ giữ |
| **AC-21** | Tối ưu query | Có baseline và đo trước/sau |
| **AC-22** | Tối ưu semantic model | KPI và kết quả không thay đổi ngoài dự kiến |
| **AC-23** | Incremental refresh | Watermark và late-arriving data đúng |
| **AC-24** | Scale up/out | Có bottleneck, business case và approval |
| **AC-25** | Scale down | Không vi phạm peak/SLA và có rollback |
| **AC-26** | Capacity forecast | Có base/high/optimization scenarios |
| **AC-27** | Mở rộng workload | Có owner, budget và review date |
| **AC-28** | Platform cost mapping | Phân biệt license, capacity và source compute |
| **AC-29** | Sau tối ưu | Billing/usage xác nhận savings thực tế |
| **AC-30** | Review định kỳ | Có action, owner, due date và kết quả |

Mỗi test cần lưu kỳ billing, environment, workload, cost center, metric definition, expected/actual, người thực hiện, bằng chứng và PASS/FAIL. Không ghi secret hoặc thông tin thanh toán nhạy cảm vào test log.

## 22. Checklist trước khi mở rộng và ghi nhớ

### 22.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Cost inventory** | Biết các khoản license, capacity, compute, storage, network và support |
| **Billing source** | Actual được đối soát với nguồn tài chính |
| **Ownership/tags** | Workload có owner, environment và cost center |
| **Allocation** | Showback/chargeback có driver minh bạch |
| **Unit economics** | Có cost per user/query/refresh phù hợp |
| **Budget/forecast** | Có actual, variance và kịch bản |
| **Anomaly** | Có baseline, threshold và người xử lý |
| **Capacity metrics** | Có utilization, headroom, latency, queue và concurrency |
| **SLA** | Có freshness, refresh và performance target |
| **Optimization** | Đã xem query, model, schedule, cache và storage |
| **Licensing** | Seat được cấp phù hợp nhu cầu và hợp đồng |
| **Scale decision** | Có bottleneck, growth forecast và business case |
| **Approval** | Business, Platform và Finance đồng ý |
| **Implementation** | Có rollout, monitoring và scale-down plan |
| **Savings validation** | Savings được xác nhận từ usage/billing |
| **Review cadence** | Có lịch theo dõi và action owner |

### 22.2. Ghi nhớ

Quản lý chi phí và năng lực BI phải kết hợp dữ liệu tài chính với telemetry kỹ thuật và mức độ quan trọng của quyết định kinh doanh. Chi phí gồm license, capacity, compute, storage, integration, network và vận hành. Năng lực cần được nhìn qua utilization, headroom, concurrency, latency, queue, refresh SLA và storage growth.

Trước khi mở rộng, xác định workload gây nghẽn và tối ưu truy vấn, semantic model, refresh, cache, storage hoặc license. Chỉ scale khi nhu cầu kéo dài, SLO bị ảnh hưởng hoặc forecast cho thấy năng lực sẽ không đáp ứng tăng trưởng. Mọi quyết định cần có owner, ngân sách, phương án theo dõi và điều kiện review/scale-down.

**Chỉ mở rộng capacity khi có bằng chứng về bottleneck và nhu cầu kinh doanh, đã xem xét các phương án tối ưu, đồng thời chi phí tăng thêm được phê duyệt và theo dõi bằng kết quả thực tế.**