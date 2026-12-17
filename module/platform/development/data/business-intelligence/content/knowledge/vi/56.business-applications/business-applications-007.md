# Phân tích năng suất vận hành, chất lượng và thời gian xử lý

> **Chương:** Ứng dụng nghiệp vụ  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Chuyển quy trình vận hành thành câu hỏi phân tích và chỉ số có thể đo lường.
- Xác định sự kiện, mốc thời gian, grain và nguồn dữ liệu cần thu thập.
- Phân biệt throughput, productivity, utilization, cycle time, processing time và waiting time.
- Định nghĩa SLA, percentile, first-pass yield, defect rate, rework rate và backlog aging.
- Xây dựng mô hình dữ liệu cho hồ sơ, sự kiện xử lý, chất lượng, năng lực và lịch làm việc.
- Phân tích năng suất có xét độ phức tạp và cơ cấu công việc.
- Tìm điểm nghẽn bằng phân tích thời gian chờ, hàng đợi, WIP và chuyển giao.
- Thiết kế dashboard cho lãnh đạo vận hành, quản lý nhóm và nhân viên tuyến đầu.
- Kiểm tra chất lượng dữ liệu, tính công bằng và khả năng so sánh giữa các nhóm.
- Đề xuất cải tiến quy trình và xác minh kết quả bằng dữ liệu trước/sau.

## 2. Phân tích vận hành hỗ trợ quyết định nào?

Phân tích vận hành (Operational Performance Analytics) giúp tổ chức hiểu công việc đi qua quy trình như thế nào, mất bao lâu, tạo ra bao nhiêu kết quả, chất lượng ra sao và năng lực hiện tại có đáp ứng nhu cầu hay không.

Một hệ thống BI vận hành cần trả lời bốn nhóm câu hỏi:

1. **Khối lượng và năng suất:** có bao nhiêu yêu cầu đến, bao nhiêu yêu cầu được hoàn thành, năng lực xử lý thay đổi ra sao?
2. **Thời gian:** khách hàng hoặc bộ phận nội bộ phải chờ bao lâu, công đoạn nào gây chậm, tỷ lệ đạt SLA là bao nhiêu?
3. **Chất lượng:** bao nhiêu kết quả đúng ngay lần đầu, bao nhiêu lỗi, hồ sơ phải làm lại hoặc khiếu nại?
4. **Năng lực và cải tiến:** backlog có tăng không, đội nào bị nghẽn, cần thay đổi quy trình, lịch làm việc hay nguồn lực?

### 2.1. Ví dụ theo lĩnh vực

| Lĩnh vực | Đối tượng đo | Quyết định hỗ trợ |
|---|---|---|
| Customer Service | Ticket, cuộc gọi, yêu cầu hỗ trợ | Bố trí ca, giảm thời gian chờ, cải thiện chất lượng |
| Order Fulfillment | Đơn hàng, picking, packing, delivery | Điều phối kho và vận chuyển |
| Finance Operations | Invoice, payment, reconciliation case | Chốt kỳ, giảm hồ sơ tồn và sai sót |
| HR Operations | Hồ sơ tuyển dụng, onboarding, yêu cầu nhân sự | Phân bổ chuyên viên và cải thiện trải nghiệm |
| Sales Operations | Lead routing, quote, contract approval | Rút ngắn thời gian xử lý và tăng khả năng chốt |
| IT Service Desk | Incident, request, change | Đáp ứng SLA và ưu tiên nguồn lực |
| Manufacturing | Work order, defect, rework | Tối ưu năng suất và chất lượng sản xuất |

### 2.2. Không đồng nhất hoạt động với kết quả

Số lần nhấp, số email hoặc số thao tác không nhất thiết phản ánh năng suất. Một nhân viên xử lý ít hồ sơ phức tạp có thể tạo nhiều giá trị hơn người xử lý nhiều hồ sơ đơn giản. Chỉ số cần đo kết quả hoàn thành, chất lượng và độ phức tạp trong ngữ cảnh quy trình.

## 3. Xác định quy trình và phạm vi đo

Trước khi xây dashboard, cần mô tả quy trình từ lúc công việc phát sinh đến khi hoàn thành hoặc bị hủy.

### 3.1. Bản đồ quy trình cơ bản

~~~text
Received
   |
   v
Validated
   |
   v
Queued / Assigned
   |
   v
In Progress
   |
   v
Quality Check
   |
   +------> Rework ------+
   |                     |
   v                     |
Completed <--------------+
   |
   v
Closed
~~~

Quy trình thực tế có thể có nhiều nhánh: chờ khách hàng, chờ phê duyệt, chuyển bộ phận, tạm dừng, từ chối hoặc hủy. Không ép tất cả nghiệp vụ vào một flow đơn giản nếu điều đó làm mất ý nghĩa của các trạng thái.

### 3.2. Xác định điểm bắt đầu và kết thúc

Ví dụ với ticket hỗ trợ:

- Start: thời điểm ticket được tiếp nhận hợp lệ.
- End: thời điểm ticket được giải quyết và đáp ứng điều kiện đóng.
- Reopen: ticket mở lại sau khi đã đóng.
- Pause: thời gian chờ khách hàng hoặc bên thứ ba nếu chính sách SLA cho phép tạm dừng.

Ví dụ với đơn hàng:

- Start: đơn hàng được xác nhận.
- End: đơn giao thành công hoặc có trạng thái kết thúc theo policy.
- Cancelled: đơn bị hủy, phải tách khỏi đơn hoàn thành.
- Partial fulfillment: một phần đơn được giao; cần grain dòng hàng hoặc shipment để đo đúng.

### 3.3. Câu hỏi phải chốt với process owner

- Đơn vị công việc là ticket, order, invoice, case hay task?
- Khi nào một đơn vị được tính là đã nhận?
- Khi nào được tính là hoàn thành?
- Có trạng thái tạm dừng hoặc chờ bên ngoài không?
- Hồ sơ mở lại được tính là một lần hoàn thành mới hay cùng một case?
- Công việc bị hủy, duplicate hoặc từ chối được xử lý ra sao?
- SLA dùng giờ làm việc hay giờ lịch?
- Mốc thời gian lấy từ hệ thống nào và timezone nào?
- Có loại công việc khác nhau về độ phức tạp không?

## 4. Nguồn dữ liệu và event log

Phân tích thời gian xử lý cần dữ liệu sự kiện có timestamp, không chỉ một bảng trạng thái hiện tại.

### 4.1. Nguồn dữ liệu

| Nguồn | Trường dữ liệu thường dùng |
|---|---|
| CRM/Case Management | Case ID, received time, status, owner, priority |
| Ticketing/ITSM | Assignment, status history, response, resolution, reopen |
| ERP/Order System | Order ID, order line, fulfillment, cancellation |
| WMS | Pick, pack, staging, dispatch timestamps |
| Finance System | Invoice, approval, payment, reconciliation event |
| HR/Workforce | Shift, roster, leave, team, FTE |
| Quality System | Defect, inspection, rework, complaint, audit result |
| Workflow/Approval | Submit, approve, reject, return, waiting reason |
| Calendar | Working day, holiday, shift, timezone, business hours |

### 4.2. Event log tối thiểu

| Trường | Ý nghĩa |
|---|---|
| event_id | Định danh sự kiện duy nhất |
| case_id | Định danh hồ sơ/công việc |
| event_type | Received, Assigned, Started, Paused, Resumed, Completed... |
| event_timestamp | Thời điểm sự kiện xảy ra |
| actor_id | Người hoặc hệ thống thực hiện |
| team_id | Nhóm chịu trách nhiệm tại thời điểm đó |
| status_from/status_to | Trạng thái trước và sau |
| reason_code | Lý do chuyển trạng thái hoặc chờ |
| source_system | Hệ thống phát sinh sự kiện |
| event_version | Phiên bản hoặc thứ tự sự kiện nếu cần |

Event log phải phân biệt thời điểm sự kiện thực tế với thời điểm dữ liệu được ghi nhận. Ví dụ một sự kiện được đồng bộ trễ có thể có event_timestamp hôm qua nhưng ingested_at hôm nay.

### 4.3. Bảo toàn lịch sử

Không chỉ ghi đè owner hoặc status hiện tại. Muốn phân tích chuyển giao, thời gian chờ, số lần làm lại và lịch sử SLA, phải giữ event history hoặc snapshot theo thiết kế. Mỗi event cần idempotency/deduplication để một sự kiện gửi lại không làm tăng số lần xử lý.

## 5. Grain và mô hình dữ liệu

Các chỉ số vận hành thường có nhiều grain. Nếu nối bảng case với bảng event hoặc defect mà không tổng hợp đúng, số lượng và thời gian có thể bị nhân đôi.

### 5.1. Star schema tham khảo

~~~text
                    Dim_Date
                       |
Dim_Team ---- Fact_Case_Performance ---- Dim_Process
                       |                 |
Dim_Priority -----------|                 |
Dim_Case_Type ----------|                 |
                       |
              Fact_Activity_Event
                       |
                 Dim_Activity

Fact_Quality_Result ---- Dim_Defect_Type
Fact_Workforce_Capacity - Dim_Team / Dim_Shift / Dim_Date
Fact_SLA_Target -------- Dim_Service_Level / Dim_Priority
~~~

### 5.2. Bảng fact và grain

| Bảng | Grain | Nội dung |
|---|---|---|
| Fact_Case | Một dòng mỗi case | Received, completed, current status, type |
| Fact_Activity_Event | Một dòng mỗi event của case | Event timestamp, status, actor, team |
| Fact_Case_Snapshot | Một dòng mỗi case mỗi snapshot date | Backlog và trạng thái tại thời điểm chụp |
| Fact_Quality_Result | Một dòng mỗi lần kiểm tra hoặc defect | Kết quả kiểm tra, defect, severity |
| Fact_Workforce_Capacity | Một dòng mỗi team/shift/date | FTE, available hours, absence |
| Fact_SLA | Một dòng mỗi case hoặc SLA obligation | Due time, pause, met/breached |
| Dim_Process | Một dòng mỗi process/version | Process name, owner, policy |
| Dim_Team | Một dòng mỗi team/version hiệu lực | Team, manager, effective dates |
| Dim_Calendar | Một dòng mỗi ngày/ca | Working hours, holiday, timezone |

### 5.3. Xử lý quan hệ một-nhiều

Một case có thể có nhiều event và nhiều defect. Nếu join trực tiếp ba bảng, case có thể xuất hiện nhiều lần. Nên tính duration ở grain case, tổng hợp event/quality riêng rồi nối qua dimension hoặc bridge phù hợp.

Luôn ghi rõ grain trong metric contract. Ví dụ throughput đếm case hoàn thành; defect count đếm defect; defected case rate đếm case có ít nhất một defect. Ba chỉ số này không thể thay thế nhau.

## 6. Phân biệt các loại thời gian

Thời gian là phần dễ bị hiểu sai nhất trong báo cáo vận hành.

| Chỉ số thời gian | Định nghĩa | Ví dụ |
|---|---|---|
| Lead Time | Từ lúc nhu cầu được ghi nhận đến khi kết quả được giao | Request received → delivered |
| Cycle Time | Từ lúc công việc bắt đầu xử lý đến khi hoàn thành | Work started → completed |
| Processing/Touch Time | Thời gian thực sự có hoạt động xử lý | Agent actively working |
| Waiting Time | Thời gian chờ hàng đợi, khách hàng, phê duyệt hoặc hệ thống khác | Queued / waiting approval |
| Handoff Time | Thời gian giữa lúc chuyển nhóm và lúc nhóm mới nhận xử lý | Assigned → accepted |
| Resolution Time | Từ lúc tiếp nhận đến khi giải quyết theo định nghĩa dịch vụ | Ticket opened → resolved |
| Calendar Duration | Thời gian trôi qua theo đồng hồ | 24 giờ liên tục |
| Business Duration | Thời gian tính trong giờ làm việc theo lịch | 8 giờ làm việc/ngày |

### 6.1. Quan hệ giữa processing và waiting

Ở cùng một case và cùng cách tính thời gian:

Total elapsed duration = Active processing time + Waiting time + các khoảng thời gian khác được xác định.

Phải xác định rõ thời gian tạm dừng, chuyển giao, nghỉ ngoài giờ và chờ bên thứ ba thuộc thành phần nào. Không cộng median processing time với median waiting time để suy ra median cycle time vì percentile của tổng không bằng tổng percentile riêng lẻ.

### 6.2. Business calendar

Một SLA 8 giờ làm việc khác SLA 8 giờ lịch. Khi tính business duration, cần có:

- Múi giờ nghiệp vụ.
- Ngày làm việc và ngày nghỉ.
- Giờ mở cửa/đóng cửa.
- Lịch ca và ngày nghỉ đặc biệt.
- Quy tắc tạm dừng SLA.
- Quy tắc xử lý hồ sơ tiếp nhận ngoài giờ.

Không dùng một lịch làm việc chung cho các team có ca khác nhau.

## 7. Đo throughput và khối lượng công việc

Throughput đo số đơn vị công việc hoàn thành trong một khoảng thời gian.

~~~text
Throughput = Completed Work Items / Time Period
~~~

Ví dụ 1.100 case hoàn thành trong 20 ngày làm việc thì throughput trung bình là 55 case/ngày.

### 7.1. Phân biệt arrivals, completions và backlog

- Arrivals: số case mới tiếp nhận.
- Completions: số case hoàn thành theo điều kiện đóng.
- Cancellations: số case hủy hợp lệ.
- Reopens: case mở lại; cần quy tắc tính lại.
- Backlog: case còn mở tại một thời điểm.

Công thức đối soát cơ bản:

~~~text
Closing Backlog
  = Opening Backlog
  + New Arrivals
  - Completed
  - Valid Cancellations
  + Reopened Items
~~~

Công thức phải được điều chỉnh nếu hệ thống có merge, duplicate, chuyển kỳ hoặc thay đổi định nghĩa case.

### 7.2. Throughput theo nhóm

Phân tích theo team, process, case type, priority, shift và location. Không chỉ xem tổng hoàn thành; cần xem chất lượng và độ phức tạp tương ứng.

### 7.3. Đơn vị công việc có trọng số

Nếu loại hồ sơ khác nhau nhiều về độ phức tạp, có thể xây work unit/complexity point được process owner phê duyệt. Ví dụ:

- Hồ sơ đơn giản: 1 điểm.
- Hồ sơ tiêu chuẩn: 2 điểm.
- Hồ sơ phức tạp: 5 điểm.

Tổng work units = tổng điểm của các hồ sơ hoàn thành. Trọng số phải được kiểm chứng bằng thời gian chuẩn hoặc phân tích công việc; không tùy ý gán để làm đẹp năng suất.

## 8. Đo năng suất và productivity

Năng suất vận hành cần phản ánh đầu ra có chất lượng so với nguồn lực sử dụng.

### 8.1. Các cách đo

| Chỉ số | Công thức tham khảo |
|---|---|
| Cases per FTE | Completed cases / Average FTE |
| Work Units per FTE | Completed weighted work units / Average FTE |
| Throughput per Hour | Completed work units / Productive hours |
| Labor Cost per Case | Labor cost / Eligible completed cases |
| First-pass Output | Cases completed without rework |
| Capacity Attainment | Actual output / Planned capacity |

### 8.2. Vì sao không nên chỉ dùng cases per person?

Nếu Team A xử lý hồ sơ đơn giản và Team B xử lý hồ sơ phức tạp, so sánh số case/người có thể gây kết luận bất công. Cần phân tích thêm:

- Case mix và complexity.
- Priority và mức độ khẩn cấp.
- Thời gian chờ do phụ thuộc bên ngoài.
- Số giờ làm việc thực tế và FTE.
- Chất lượng, rework và complaint.
- Vai trò hỗ trợ, mentoring hoặc công việc không trực tiếp tạo case.

### 8.3. Productivity không đồng nghĩa utilization

Utilization là tỷ lệ thời gian/tài nguyên được dùng cho workload đã định nghĩa. Productivity là đầu ra trên nguồn lực. Utilization cao nhưng rework nhiều có thể là quy trình kém; utilization thấp có thể do thời gian chờ nguồn hoặc workload không đều.

Không đặt mục tiêu tối đa hóa utilization 100% liên tục vì sẽ làm giảm headroom xử lý biến động và tăng queue.

## 9. Cycle time, lead time và phân phối thời gian

Average cycle time dễ bị ảnh hưởng bởi một số case rất lâu. Nên xem cả median và percentile.

### 9.1. Percentile

- P50: một nửa số case hoàn thành trong khoảng thời gian này hoặc ngắn hơn.
- P90: 90% case hoàn thành trong khoảng thời gian này hoặc ngắn hơn.
- P95: 95% case hoàn thành trong khoảng thời gian này hoặc ngắn hơn.

Ví dụ P50 = 2 ngày và P90 = 7 ngày cho thấy phần lớn case nhanh hơn 2 ngày, nhưng nhóm chậm nhất có thể kéo dài đáng kể.

### 9.2. Phân tích theo cohort

Đo cycle time theo ngày/tuần tiếp nhận, loại case, priority, team và process version. Khi so sánh, dùng cùng định nghĩa start/end và cùng business calendar.

### 9.3. Open cases và right-censoring

Nếu chỉ tính cycle time của case đã hoàn thành, các case đang mở lâu có thể bị bỏ qua, làm báo cáo có vẻ nhanh hơn thực tế. Cần báo cáo riêng:

- Cycle time của cohort đã hoàn thành.
- Age của backlog hiện tại.
- Số case đang mở vượt ngưỡng.
- Case quá hạn và thời gian đã chờ.

Không gán cycle time hoàn tất cho case chưa đóng. Với phân tích nâng cao có thể dùng survival analysis, nhưng dashboard vận hành thường cần backlog age và overdue distribution dễ hành động.

## 10. SLA và thời gian phản hồi

SLA (Service Level Agreement) quy định mức dịch vụ cần đạt, ví dụ thời gian phản hồi đầu tiên hoặc thời gian giải quyết.

### 10.1. Tách các loại SLA

| Loại | Ví dụ |
|---|---|
| First Response SLA | Phản hồi đầu tiên trong 2 giờ làm việc |
| Resolution SLA | Giải quyết trong 2 ngày làm việc |
| Fulfillment SLA | Giao đơn trong 24 giờ |
| Approval SLA | Phê duyệt trong 8 giờ làm việc |
| Data Refresh SLA | Dataset cập nhật trước 07:00 mỗi ngày |

Không gộp first response và resolution thành một tỷ lệ SLA duy nhất nếu chúng có mục tiêu khác nhau.

### 10.2. Công thức SLA attainment

~~~text
SLA Attainment
  = Eligible Obligations Met Within SLA
    / Total Eligible Obligations * 100%
~~~

Phải xác định eligible obligations, loại trừ hợp lệ, pause rule, timezone và timestamp. Một case có thể có nhiều SLA obligation; khi đó grain là obligation chứ không phải case.

### 10.3. Breach analysis

Phân tích breach theo:

- Priority và case type.
- Team, shift và location.
- Process step.
- Waiting reason.
- Source channel.
- Customer segment.
- Handoff count.
- Workload tại thời điểm tiếp nhận.

Mục tiêu là tìm nguyên nhân hệ thống, không chỉ đếm người có nhiều case breach.

## 11. Chất lượng: lỗi, rework và first-pass yield

Năng suất cao không có ý nghĩa nếu kết quả sai và phải làm lại.

### 11.1. Chỉ số chất lượng

| KPI | Định nghĩa |
|---|---|
| First Pass Yield (FPY) | Tỷ lệ case đạt chuẩn ngay lần đầu, không cần rework |
| Rework Rate | Tỷ lệ case phải xử lý lại ít nhất một lần |
| Defect Rate | Tỷ lệ sản phẩm/case có ít nhất một defect theo tiêu chí |
| Defect Count | Tổng số defect được ghi nhận |
| Complaint Rate | Tỷ lệ case/order phát sinh khiếu nại hợp lệ |
| Error Escape Rate | Tỷ lệ lỗi lọt qua kiểm tra và được phát hiện ở bước sau |
| Right First Time | Kết quả đúng ngay lần đầu theo tiêu chuẩn nghiệp vụ |

### 11.2. Công thức tham khảo

~~~text
First Pass Yield
  = Cases Completed Without Rework / Eligible Completed Cases * 100%

Rework Rate
  = Cases Requiring Rework / Eligible Completed Cases * 100%

Defected Case Rate
  = Distinct Cases With At Least One Defect / Eligible Cases Checked * 100%
~~~

Một case có thể có nhiều defect, nên Defect Count không nhất thiết bằng số defected cases. Phải phân biệt số lỗi với tỷ lệ case có lỗi.

### 11.3. Phân loại lỗi

Dùng taxonomy được kiểm soát: data entry, process deviation, system failure, missing document, wrong calculation, packaging/fulfillment, compliance hoặc customer communication. Mỗi defect nên có severity, stage phát hiện, root cause category và disposition.

Không dùng số lỗi thô để so sánh nhóm có số lượng case kiểm tra khác nhau; cần tỷ lệ trên mẫu số phù hợp.

## 12. Backlog, WIP và aging

Backlog là công việc chưa hoàn tất tại một thời điểm. WIP (Work in Progress) là phần công việc đang được xử lý. Hai khái niệm cần được định nghĩa theo trạng thái nghiệp vụ.

### 12.1. Chỉ số backlog

- Opening backlog.
- New arrivals.
- Completed.
- Cancelled/closed as invalid.
- Reopened.
- Closing backlog.
- Backlog aging.
- Overdue backlog.
- WIP theo stage/team.

### 12.2. Aging bucket

Ví dụ bucket: 0–2 ngày, 3–5 ngày, 6–10 ngày, trên 10 ngày. Ngưỡng phải dựa trên SLA và đặc điểm quy trình.

### 12.3. Little's Law

Trong một hệ thống ổn định, quan hệ gần đúng:

~~~text
WIP = Throughput Rate * Average Flow Time
~~~

Nếu throughput là 50 case/ngày và thời gian flow trung bình là 4 ngày, WIP cân bằng xấp xỉ 200 case. Khi WIP tăng mà throughput không tăng, flow time có xu hướng kéo dài.

Little's Law cần điều kiện hệ thống đủ ổn định và định nghĩa cùng phạm vi; không áp dụng máy móc cho kỳ có biến động lớn hoặc backlog đang tăng mạnh.

## 13. Phân tích điểm nghẽn và chuyển giao

Thời gian tổng dài có thể do một công đoạn hoặc thời gian chờ giữa các công đoạn.

### 13.1. Phân rã theo process step

| Công đoạn | Active time | Waiting time | Câu hỏi |
|---|---:|---:|---|
| Intake/Validation | 20 phút | 2 giờ | Thiếu dữ liệu đầu vào? |
| Assignment | 10 phút | 5 giờ | Queue hay routing chậm? |
| Processing | 60 phút | 1 ngày | Thiếu kỹ năng hoặc công cụ? |
| Approval | 15 phút | 1,5 ngày | Người duyệt quá tải? |
| Quality Check | 20 phút | 3 giờ | Lỗi lặp lại hoặc tiêu chí chưa rõ? |

Bảng này là ví dụ minh họa. Thời gian cần được tính từ event timestamp và phân loại waiting reason có kiểm soát.

### 13.2. Handoff

Theo dõi số lần chuyển team, thời gian chờ nhận việc và tỷ lệ chuyển trả. Handoff nhiều có thể phản ánh phân công sai, thiếu thông tin hoặc ranh giới trách nhiệm không rõ.

### 13.3. Process mining

Event log có case ID, activity, timestamp và actor có thể dùng để dựng luồng thực tế. So sánh process thực tế với quy trình chuẩn để tìm:

- Rework loop.
- Bước bị bỏ qua.
- Phê duyệt ngoài luồng.
- Chuyển giao quá nhiều.
- Thời gian chờ bất thường.
- Case đi qua nhánh không cần thiết.

Process mining cần event log đủ chất lượng và quyền truy cập phù hợp; không suy luận quy trình từ timestamp thiếu hoặc không nhất quán.

## 14. Phân khúc và so sánh công bằng

So sánh năng suất cần kiểm soát case mix và điều kiện làm việc.

### 14.1. Các chiều phân tích

- Process/case type.
- Priority và severity.
- Complexity band.
- Team/shift/location.
- Channel/source.
- Customer/product segment.
- New vs experienced staff.
- Workday, holiday và seasonality.
- System/process version.

### 14.2. Chuẩn hóa trước khi so sánh

- Dùng cùng định nghĩa start/end.
- Dùng cùng lịch làm việc hoặc quy đổi rõ.
- Chuẩn hóa FTE và giờ làm thực tế.
- Phân nhóm complexity.
- Tách thời gian chờ ngoài khả năng kiểm soát.
- Theo dõi chất lượng song song với throughput.
- Tránh xếp hạng cá nhân dựa trên dữ liệu chưa điều chỉnh.

Không suy ra nhân viên kém năng suất chỉ từ số case thấp nếu người đó nhận case phức tạp hơn hoặc làm nhiệm vụ hỗ trợ không được ghi nhận.

### 14.3. Mix-adjusted performance

Có thể dùng trọng số độ phức tạp hoặc mô hình thống kê để so sánh sau khi kiểm soát case mix. Cần công bố phương pháp và không biến điểm điều chỉnh thành một chỉ số bí mật dùng để đánh giá nhân sự.

## 15. Thiết kế dashboard vận hành

Dashboard cần hỗ trợ hành động theo cấp độ, không chỉ mô tả tình hình.

### 15.1. Executive Operations Overview

- Arrivals, completions và backlog trend.
- SLA attainment.
- Median/P90 cycle time.
- First-pass yield và defect rate.
- Cost/productivity theo quy tắc đã duyệt.
- Capacity và rủi ro vận hành.
- Các process có xu hướng xấu.

### 15.2. Operations Manager Dashboard

- Throughput theo team/shift.
- WIP và backlog aging.
- SLA breach theo priority/type.
- Processing vs waiting time.
- Handoff và rework.
- Capacity utilization và staffing plan.
- Case cần escalation.

### 15.3. Quality Dashboard

- Defect rate và defect count.
- FPY và rework.
- Defect taxonomy.
- Lỗi theo process step.
- Error escape và complaint.
- Corrective action owner/status.

### 15.4. Frontline Work Queue

- Case được giao.
- Priority và due time.
- Waiting reason.
- Next action.
- Age và SLA countdown.
- Thông tin cần bổ sung.
- Quyền xem theo role/team.

### 15.5. Quy tắc thiết kế

- Ghi rõ kỳ, timezone và source_as_of.
- Hiển thị định nghĩa KPI và mẫu số.
- Dùng median/P90 bên cạnh average.
- Phân biệt active time với elapsed time.
- Có drill từ KPI xuống process step/case theo quyền.
- Không hiển thị dữ liệu cá nhân không cần thiết.
- Đánh dấu dữ liệu stale hoặc incomplete.
- Dùng ngưỡng cảnh báo theo SLA và baseline.

## 16. Vận hành và nhịp review

### 16.1. Theo dõi hàng ngày

- Arrivals, completions và backlog.
- Case gần đến hạn hoặc quá hạn.
- Pipeline/queue theo stage.
- Refresh và freshness của dashboard.
- Defect nghiêm trọng và incident.
- Staffing/shift coverage.

### 16.2. Review hàng tuần

- Throughput và cycle time theo team/case mix.
- SLA breach và waiting reason.
- Rework, defect và complaint.
- Handoff và bottleneck.
- Backlog aging.
- Action owner và due date.

### 16.3. Review hàng tháng/quý

- Xu hướng productivity và quality.
- Process change impact.
- Capacity forecast.
- Cost per case/work unit.
- Customer outcome.
- Kiểm tra lại metric contract, SLA và target.
- Đánh giá cải tiến đã triển khai.

Không dùng dashboard như công cụ chỉ để giám sát cá nhân. Mục đích là hiểu hệ thống, cải thiện luồng công việc và hỗ trợ quyết định quản trị công bằng.

## 17. Data quality và governance

### 17.1. Các kiểm tra bắt buộc

- Case ID duy nhất theo grain.
- Event timestamp hợp lệ và theo thứ tự logic.
- Event type nằm trong taxonomy.
- Status transition hợp lệ.
- Completed case có completed_at.
- Reopen có event tương ứng.
- Pause/resume có reason code.
- Team/owner mapping có effective date.
- SLA calendar đúng timezone và holiday.
- Defect/rework liên kết đúng case.
- FTE/shift hours không trùng hoặc thiếu.
- Event ingestion không trùng.

### 17.2. Đối soát

Đối chiếu tổng case nhận, hoàn thành, hủy và backlog với hệ thống nguồn. Đối chiếu SLA với timestamp và calendar. Đối chiếu work hours với roster/HR ở mức tổng hợp phù hợp.

### 17.3. Quyền riêng tư và mục đích sử dụng

Dữ liệu vận hành có thể chứa thông tin khách hàng và nhân viên. Chỉ thu thập trường cần thiết, giới hạn quyền, đặt retention, aggregate theo nhóm và thông báo mục đích. Tránh hiển thị ranking cá nhân nếu không có mục đích và phê duyệt hợp lệ.

## 18. Áp dụng trên Excel, Power BI, Tableau và Looker

### 18.1. Excel

- Power Query nhập case/event/roster và chuẩn hóa kiểu dữ liệu.
- Excel Table lưu danh mục case type, priority và reason code.
- PivotTable phân tích throughput, backlog và SLA.
- COUNTIFS/SUMIFS tính volume theo trạng thái và kỳ.
- MEDIAN/PERCENTILE tính phân phối thời gian trên tập dữ liệu phù hợp.
- Power Pivot/Data Model liên kết case, event, date và team.
- Dùng Data Validation để hạn chế nhập status/reason không hợp lệ.

Không tính cycle time bằng cách trừ hai timestamp nếu nghiệp vụ yêu cầu business hours mà chưa áp dụng calendar.

### 18.2. Power BI

- Xây star schema với fact case, event, quality và workforce.
- Dùng measure riêng cho throughput, SLA, FPY, rework và backlog.
- Tạo calendar có working day/holiday khi cần.
- Dùng snapshot fact cho backlog history.
- Kiểm tra relationship để tránh nhân đôi case.
- Dùng RLS theo team/location và xác nhận scope.
- Theo dõi refresh và performance.

### 18.3. Tableau

- Chuẩn hóa published data source và dimension status.
- Dùng LOD/table calculation có kiểm tra grain.
- Phân tích distribution và percentile theo case type.
- Tạo dashboard theo vai trò và action.
- Kiểm tra filter context và extract freshness.
- Không join event-level với defect-level trước khi tổng hợp.

### 18.4. Looker

- Định nghĩa measure/dimension trong LookML.
- Khai báo relationship cardinality chính xác.
- Dùng Explore theo case, event, quality và capacity.
- Dùng derived table/PDT khi cần tổng hợp event.
- Dùng user attributes/access filters để giới hạn dữ liệu.
- Kiểm tra query performance và content validation.

### 18.5. Nguyên tắc xuyên nền tảng

Metric contract phải thống nhất. Một report tính SLA theo giờ lịch trong khi report khác tính theo giờ làm việc sẽ không thể so sánh chỉ vì cùng tên SLA Attainment.

## 19. Ví dụ thực hành: hiệu suất xử lý yêu cầu trong tháng

Một bộ phận Operations xử lý case nội bộ trong tháng có 20 ngày làm việc. Dữ liệu tổng hợp giả định:

- Backlog đầu kỳ: 250 case.
- Case mới tiếp nhận: 1.200 case.
- Case hoàn thành: 1.100 case.
- Case hủy hợp lệ: 20 case.
- SLA obligations đủ điều kiện: 1.000.
- SLA đạt: 920.
- Case hoàn thành không cần rework: 990.
- Case cần rework: 110.
- Case có ít nhất một defect được ghi nhận: 44.
- Tổng giờ xử lý chủ động: 880 giờ.
- Năng lực làm việc khả dụng của 10 FTE: 1.600 giờ.
- Tổng complexity points của case hoàn thành: 1.540.
- Backlog cuối kỳ được phân nhóm tuổi: 0–2 ngày: 140; 3–5 ngày: 100; 6–10 ngày: 60; trên 10 ngày: 30.

Các chỉ số thời gian từ cùng cohort case hoàn thành:

- Average elapsed cycle time: 3,0 ngày làm việc.
- Average active processing time: 0,1 ngày làm việc (0,8 giờ).
- Average waiting time: 2,9 ngày làm việc.
- P50 cycle time: 2,4 ngày làm việc.
- P90 cycle time: 6,8 ngày làm việc.

Giả định thời gian active và waiting được phân rã trên cùng định nghĩa và cùng tập case; không cộng percentile riêng lẻ để suy ra percentile tổng.

### 19.1. Yêu cầu thực hành

1. Tính backlog cuối kỳ và kiểm tra phương trình đối soát.
2. Tính throughput trung bình mỗi ngày làm việc.
3. Tính tỷ lệ SLA attainment.
4. Tính First Pass Yield, Rework Rate và Defected Case Rate.
5. Tính productivity theo case/FTE và complexity point/FTE.
6. Tính utilization từ giờ xử lý chủ động và giờ khả dụng.
7. Tính tỷ lệ backlog trên 5 ngày.
8. Giải thích chênh lệch giữa average, P50 và P90 cycle time.
9. Xác định rủi ro vận hành và đề xuất hành động.
10. Nêu các kiểm tra cần làm trước khi kết luận nhóm nào có năng suất thấp.

### 19.2. Tự đối chiếu

**Backlog cuối kỳ**

250 + 1.200 − 1.100 − 20 = 330 case.

Tổng aging bucket = 140 + 100 + 60 + 30 = 330 case, khớp backlog cuối kỳ.

**Throughput**

1.100 / 20 = 55 case/ngày làm việc.

**SLA attainment**

920 / 1.000 × 100% = 92%.

**First Pass Yield**

990 / 1.100 × 100% = 90%.

**Rework Rate**

110 / 1.100 × 100% = 10%.

**Defected Case Rate**

44 / 1.100 × 100% = 4%, giả định 1.100 case đều đã được kiểm tra theo cùng tiêu chí.

**Productivity**

- Case/FTE/tháng = 1.100 / 10 = 110.
- Complexity points/FTE/tháng = 1.540 / 10 = 154.

**Utilization theo giờ xử lý chủ động**

880 / 1.600 × 100% = 55%.

Đây là touch-time utilization theo định nghĩa bài tập, không phải toàn bộ thời gian làm việc của nhân viên.

**Backlog trên 5 ngày**

(60 + 30) / 330 × 100% ≈ 27,27%.

### 19.3. Diễn giải và hành động

- Backlog tăng từ 250 lên 330 case, tăng ròng 80 case trong kỳ. Arrivals bình quân 60 case/ngày, trong khi completions là 55 case/ngày; cần xem xét năng lực hoặc biến động nhu cầu.
- SLA đạt 92%; cần phân tích 80 SLA obligations bị breach theo priority, waiting reason, team và process step.
- FPY 90% và rework 10% cho thấy cần tìm nhóm lỗi và công đoạn tạo rework.
- P90 là 6,8 ngày, cao hơn đáng kể P50 2,4 ngày; cần phân tích nhóm case kéo dài và backlog aging.
- Utilization touch-time 55% không tự chứng minh thừa nhân lực. Có thể còn thời gian họp, đào tạo, hỗ trợ, chờ hệ thống hoặc workload không đều.
- So sánh team cần điều chỉnh complexity, case mix, shift, thời gian chờ ngoài kiểm soát và chất lượng.

Tất cả số liệu là giả định học tập. Trong thực tế, phải xác nhận mẫu số, calendar, phạm vi case và cách tính giờ trước khi báo cáo.

## 20. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Throughput tăng nhưng chất lượng giảm | Chỉ tối ưu số lượng | Theo dõi FPY, defect và rework song song |
| Cycle time thấp bất thường | Chỉ tính case hoàn thành, bỏ backlog cũ | Báo cáo backlog age và cohort |
| SLA không khớp hệ thống nguồn | Khác business calendar hoặc pause rule | Chuẩn hóa lịch và timestamp |
| Case bị đếm nhiều lần | Join event/defect gây fanout | Tổng hợp về đúng grain |
| Team bị xếp hạng sai | Case mix khác nhau | Complexity adjustment và phân khúc |
| Utilization 100% kéo dài | Thiếu headroom và queue | Cân bằng năng lực và nhu cầu |
| Average đẹp nhưng P90 xấu | Một nhóm case kéo dài | Phân tích percentile và tail cases |
| Rework bị bỏ sót | Không lưu reopen/rework event | Bổ sung event history |
| Backlog không đối soát | Thiếu cancellation/reopen | Dùng phương trình movement đầy đủ |
| Wait time bị tính vào touch time | Không phân loại trạng thái | Ghi pause/wait reason |
| Quality rate sai | Đếm defect thay vì case có defect | Phân biệt defect count và defected case |
| So sánh nhân viên không công bằng | Bỏ qua công việc hỗ trợ và độ phức tạp | Chuẩn hóa workload và mục đích đo |
| Dashboard dữ liệu cũ | Refresh chậm nhưng không có freshness | Hiển thị source_as_of và stale status |
| Process map không khớp thực tế | Thiếu event hoặc status transition | Đối chiếu event log và process owner |
| Tăng năng suất nhưng SLA giảm | Workload ưu tiên sai hoặc thiếu capacity | Cân bằng throughput, SLA và quality |

## 21. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Case ID trùng | Phát hiện duplicate theo grain |
| **AC-02** | Event ID trùng | Deduplicate, không tăng event count |
| **AC-03** | Event timestamp sai thứ tự | Đưa vào exception |
| **AC-04** | Case thiếu received_at | Không tính lead time |
| **AC-05** | Completed case thiếu completed_at | Bị chặn hoặc đánh dấu lỗi dữ liệu |
| **AC-06** | Case reopen | Lịch sử và cách tính completion đúng policy |
| **AC-07** | Case cancelled | Loại khỏi completed theo quy tắc |
| **AC-08** | Backlog reconciliation | Opening + arrivals − closures khớp closing |
| **AC-09** | Throughput | Đếm distinct completed work item |
| **AC-10** | Complexity points | Dùng version trọng số đã duyệt |
| **AC-11** | Productivity/FTE | FTE và kỳ được chuẩn hóa |
| **AC-12** | Cycle time | Start/end event đúng |
| **AC-13** | Processing time | Chỉ tính khoảng active theo định nghĩa |
| **AC-14** | Waiting time | Phân loại đúng pause/wait reason |
| **AC-15** | Business calendar | Tính đúng giờ làm việc, ngày nghỉ và timezone |
| **AC-16** | SLA pause | Chỉ pause khi đủ điều kiện policy |
| **AC-17** | SLA attainment | Eligible obligations và denominator đúng |
| **AC-18** | P50/P90 | Percentile tính trên cohort hợp lệ |
| **AC-19** | Open case aging | Hiển thị riêng, không giả lập completed cycle |
| **AC-20** | First Pass Yield | Loại case rework đúng |
| **AC-21** | Rework rate | Đếm distinct case có rework |
| **AC-22** | Defect rate | Phân biệt defect count và defected case |
| **AC-23** | Event/defect join | Không nhân đôi case hoặc duration |
| **AC-24** | Team comparison | Có case mix và complexity context |
| **AC-25** | Capacity utilization | Available hours và productive hours đúng |
| **AC-26** | Handoff analysis | Team transition và wait duration đúng |
| **AC-27** | Dashboard freshness | Có source timestamp và stale indicator |
| **AC-28** | RLS | User chỉ xem phạm vi team/location được phép |
| **AC-29** | Platform parity | KPI khớp metric contract giữa các công cụ |
| **AC-30** | Business sign-off | Process Owner xác nhận metric và hành động phù hợp |

Mỗi test cần lưu metric version, process version, kỳ, timezone, filter context, expected/actual, người thực hiện, bằng chứng và PASS/FAIL.

## 22. Checklist trước khi phát hành và ghi nhớ

### 22.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Process scope** | Start/end, status và exception được xác định |
| **Event log** | Có case ID, event type, timestamp và actor |
| **Grain** | Fact case, event, quality và capacity được tách rõ |
| **Time definition** | Lead, cycle, touch, wait và business duration thống nhất |
| **Calendar/SLA** | Timezone, shift, holiday và pause rule đúng |
| **Throughput** | Arrivals, completions, cancellation và reopen đối soát |
| **Productivity** | FTE, complexity và case mix được xem xét |
| **Quality** | FPY, defect, rework và complaint có mẫu số rõ |
| **Backlog** | WIP, aging và overdue được theo dõi |
| **Bottleneck** | Có phân tích wait, handoff và process step |
| **Fairness** | Không xếp hạng sai do khác biệt workload |
| **Dashboard** | Có view phù hợp executive, manager và frontline |
| **Data quality** | Duplicate, null, timestamp và status được kiểm tra |
| **Security/privacy** | Quyền, mục đích và dữ liệu hiển thị phù hợp |
| **Refresh** | Freshness, SLA và owner rõ |
| **Validation** | KPI được process owner xác nhận |

### 22.2. Ghi nhớ

Phân tích năng suất vận hành phải kết hợp throughput, thời gian, chất lượng và năng lực. Cycle time không phải processing time; thời gian chờ và chuyển giao có thể chiếm phần lớn trải nghiệm. Average cần được xem cùng median, P90 và backlog aging. SLA phải dùng đúng business calendar và pause rule.

Năng suất cần xét độ phức tạp, case mix, FTE và chất lượng. Không tối đa hóa số lượng bằng cách tạo rework hoặc bỏ qua lỗi. Mô hình dữ liệu phải giữ đúng grain và event history để tránh nhân đôi case, sai thời gian hoặc mất khả năng giải thích.

**Chỉ dùng KPI vận hành để so sánh và cải tiến khi định nghĩa, mẫu số, lịch làm việc, chất lượng dữ liệu và bối cảnh workload đã được xác nhận; mục tiêu cuối cùng là cải thiện kết quả quy trình và trải nghiệm, không phải tối đa hóa một con số đơn lẻ.**