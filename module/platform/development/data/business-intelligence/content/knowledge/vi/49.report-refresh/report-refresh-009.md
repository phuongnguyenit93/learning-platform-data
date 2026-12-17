# Lập lịch trực vận hành và phân công xử lý khi cập nhật thất bại

Một báo cáo đúng chỉ hữu ích khi dữ liệu được cập nhật đúng hạn và người phụ trách biết phải làm gì khi một bước trong chuỗi cập nhật thất bại. Trong vận hành BI, một lịch refresh đơn lẻ không đủ: dữ liệu nguồn phải sẵn sàng, pipeline phải hoàn tất, semantic model hoặc extract phải cập nhật, dashboard phải truy vấn được dữ liệu mới và lịch gửi báo cáo phải giao tới đúng người nhận.

Bài này hướng dẫn xây dựng lịch vận hành có ca trực, người chịu trách nhiệm chính và dự phòng, SLA, cảnh báo, runbook và quy trình escalation. Trọng tâm là tổ chức con người và công việc để sự cố được phát hiện, phân loại, xử lý, thông báo và bàn giao có bằng chứng.

Cần phân biệt ba kết quả:
- **Data refresh:** dữ liệu hoặc mô hình đã được cập nhật thành công.
- **Report availability:** dashboard/report có thể truy vấn và hiển thị dữ liệu đúng.
- **Report delivery:** email, file hoặc thông báo đã được gửi tới đúng người nhận.

Một data refresh có thể thành công nhưng email delivery thất bại. Ngược lại, email có thể được gửi thành công nhưng chứa dữ liệu cũ do upstream pipeline chưa hoàn tất. Vì vậy, vận hành phải giám sát từng bước và xác nhận freshness bằng timestamp hoặc watermark dữ liệu.

Trong module **BUSINESS_INTELLIGENCE**, quy trình này giúp báo cáo phục vụ quyết định kinh doanh đúng thời điểm, giảm phụ thuộc vào một cá nhân và tạo cơ chế xử lý có thể lặp lại khi cập nhật thất bại.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Lập inventory báo cáo và phân loại mức độ quan trọng.
2. Thiết kế lịch refresh theo dependency và thời hạn sử dụng báo cáo.
3. Phân biệt lịch nạp dữ liệu, refresh model, refresh dashboard và lịch gửi.
4. Xác định SLA, SLO, RTO và ngưỡng freshness phù hợp.
5. Xây dựng lịch trực, on-call, người chính và người dự phòng.
6. Phân công trách nhiệm theo RACI.
7. Thiết lập cảnh báo có ngữ cảnh và runbook.
8. Phân loại lỗi refresh và xác định nhóm xử lý.
9. Retry có giới hạn, tránh chạy trùng hoặc nhân đôi dữ liệu.
10. Escalate theo mức độ ảnh hưởng và thời gian xử lý.
11. Giao tiếp với người dùng khi báo cáo chậm hoặc sai.
12. Bàn giao ca trực và ghi nhận post-incident review.

## 1. Hiểu chuỗi vận hành của một báo cáo

### 1.1. Một báo cáo phụ thuộc nhiều bước

Một dashboard bán hàng có thể phụ thuộc vào:

1. Hệ thống giao dịch xuất dữ liệu.
2. Ingestion job đưa dữ liệu vào raw zone.
3. Transformation job làm sạch và chuẩn hóa.
4. Summary table hoặc data mart được cập nhật.
5. Semantic model hoặc BI extract được refresh.
6. Dashboard query được dữ liệu mới.
7. Scheduled delivery gửi email hoặc file.
8. Người dùng mở báo cáo và đưa ra quyết định.

Nếu bước 3 thất bại, bước 5 có thể vẫn chạy thành công nhưng chỉ lấy dữ liệu cũ. Nếu bước 5 thành công nhưng bước 7 lỗi, dashboard vẫn mới nhưng người nhận không nhận được email.

### 1.2. Sơ đồ dependency

~~~text
Nguồn giao dịch / Files / APIs
             |
             v
       Ingestion job
             |
             v
    Raw data quality checks
             |
             v
   Transformation / Data mart
             |
             v
    Summary table / Warehouse
             |
             v
 Semantic model / Extract refresh
             |
             v
       Dashboard smoke test
             |
             +----------------+
             |                |
             v                v
      Dashboard online   Scheduled delivery
                              |
                              v
                       Email / File / Chat
~~~

Các bước có dependency phải được điều phối theo thứ tự. Không để refresh semantic model chạy trước khi bảng tổng hợp hoàn tất, và không đánh dấu báo cáo sẵn sàng chỉ vì lịch gửi email đã chạy.

### 1.3. Bốn loại lịch cần quản lý riêng

| Loại lịch | Ví dụ | Owner thường gặp |
|---|---|---|
| Source/ingestion schedule | Nạp giao dịch lúc 02:00 | Data engineering |
| Transformation schedule | Cập nhật data mart lúc 03:30 | Data engineering/analytics engineering |
| BI refresh schedule | Refresh Power BI model hoặc Tableau extract lúc 04:30 | BI platform/report owner |
| Delivery schedule | Gửi báo cáo lúc 07:00 | Report owner/BI operations |

Một số nền tảng có thể kết hợp các bước, nhưng trách nhiệm và trạng thái từng bước vẫn cần được theo dõi riêng.

### 1.4. Refresh khác scheduled delivery

- Refresh cập nhật dữ liệu hoặc mô hình mà report truy vấn.
- Scheduled delivery gửi nội dung report theo lịch.
- Dashboard auto refresh có thể chạy lại truy vấn khi người dùng mở trang, nhưng không nhất thiết nạp lại dữ liệu nguồn.
- Data freshness/cache quyết định kết quả truy vấn có được tái sử dụng hay phải truy vấn lại nguồn.

Ví dụ, Power BI semantic model refresh thành công không chứng minh email subscription đã gửi thành công. Tableau extract refresh thành công không chứng minh workbook schedule hoặc notification tới người nhận hoạt động. Looker PDT build hoàn tất không đồng nghĩa scheduled Look delivery đã được gửi.

### 1.5. Phân biệt cách lập lịch theo nền tảng

| Nền tảng | Công việc cập nhật dữ liệu | Công việc gửi/phân phối | Điểm cần theo dõi |
|---|---|---|---|
| Power BI | Scheduled refresh của semantic model; kiểm tra gateway, cloud connection và refresh history | Subscription hoặc Power BI app/report sharing | Model refresh success, thời điểm dữ liệu mới, gateway status và delivery status |
| Tableau | Extract refresh schedule trên Server/Cloud; Bridge có thể tham gia khi nguồn nằm trong mạng riêng | Subscription hoặc thông báo theo khả năng triển khai | Extract refresh task, Bridge client, workbook/view và subscription |
| Looker | PDT/aggregate table được duy trì theo persistence strategy hoặc datagroup trigger | Schedule của Look/dashboard gửi kết quả theo lịch | PDT build/cache và scheduled delivery là hai trạng thái khác nhau |
| Looker Studio | Data freshness/cache của data source; extracted data source có lịch hoặc thao tác extract riêng | Scheduled report delivery gửi report theo lịch | Data freshness không phải lịch ETL; delivery không chứng minh upstream mới |
| Excel | Power Query/connection refresh và cập nhật PivotTable theo cấu hình workbook | Chia sẻ workbook hoặc quy trình phân phối tệp riêng | Refresh connection, quyền file, trạng thái query và thời điểm workbook được lưu |

Tên menu, giới hạn lịch và cách theo dõi thay đổi theo phiên bản, license, connector và cấu hình tổ chức. Hãy ghi lại cách triển khai thực tế của từng report trong inventory thay vì giả định mọi nền tảng có cùng một scheduler.

## 2. Lập inventory báo cáo trước khi lập lịch trực

### 2.1. Vì sao cần inventory?

Không thể lập lịch trực hợp lý nếu không biết:
- Báo cáo nào quan trọng.
- Báo cáo nào dùng cùng nguồn.
- Báo cáo nào phụ thuộc job nào.
- Báo cáo nào có thời hạn bắt buộc.
- Ai sở hữu nội dung và dữ liệu.
- Ai có quyền sửa connection hoặc refresh.
- Người dùng nào bị ảnh hưởng khi một nguồn lỗi.

Inventory giúp chọn đúng người nhận cảnh báo và tránh gọi cả nhóm cho một lỗi nhỏ.

### 2.2. Trường thông tin tối thiểu

| Trường | Nội dung |
|---|---|
| Report ID/name | Mã và tên báo cáo |
| Business purpose | Quyết định hoặc quy trình được hỗ trợ |
| Criticality | Mức độ quan trọng |
| Audience | Nhóm người dùng |
| Data owner | Người chịu trách nhiệm dữ liệu nguồn |
| Report owner | Người chịu trách nhiệm report |
| Technical owner | Nhóm vận hành pipeline/model |
| Source systems | Hệ thống nguồn |
| Dependencies | Job, bảng, model, extract, connector |
| Refresh cadence | Tần suất cập nhật |
| Data cutoff | Dữ liệu phải mới đến thời điểm nào |
| Business deadline | Hạn báo cáo phải sẵn sàng |
| SLA/SLO | Mục tiêu dịch vụ |
| Alert channel | Kênh cảnh báo |
| Primary/on-call | Người xử lý chính |
| Backup | Người dự phòng |
| Runbook | Link hướng dẫn xử lý |
| Last verified | Ngày kiểm tra inventory gần nhất |

### 2.3. Phân loại mức độ quan trọng

Có thể dùng bốn mức:

| Mức | Đặc điểm | Ví dụ | Hướng xử lý |
|---|---|---|---|
| P1 – Critical | Ảnh hưởng quyết định hoặc nghĩa vụ trọng yếu, cần dữ liệu đúng hạn | Báo cáo doanh thu điều hành đầu ngày, báo cáo tài chính chốt kỳ | On-call ngay, escalation nhanh |
| P2 – High | Ảnh hưởng hoạt động của một bộ phận lớn | Dashboard bán hàng khu vực | Xử lý trong ca trực, thông báo owner |
| P3 – Normal | Có thể chậm và dùng workaround tạm thời | Báo cáo phân tích tuần | Xử lý theo giờ làm việc/SLA |
| P4 – Low | Báo cáo ad hoc hoặc ít người dùng | Báo cáo thử nghiệm | Queue công việc thông thường |

Criticality phải dựa trên tác động kinh doanh, không dựa vào số lượng chart hoặc độ phức tạp kỹ thuật.

### 2.4. Ghi rõ data cutoff

“Refresh lúc 06:00” không nói rõ dữ liệu phải mới tới lúc nào.

Ví dụ:
- Job chạy lúc 05:00.
- Dữ liệu nguồn chỉ hoàn tất đến 04:00.
- Report refresh lúc 05:30.
- Dashboard hiển thị dữ liệu tới 04:00.

Hãy ghi cutoff rõ ràng như “dữ liệu giao dịch đến hết ngày D-1 theo giờ Việt Nam”. Đây là điều kiện nghiệm thu, không chỉ là timestamp của job.

## 3. Thiết kế lịch refresh theo dependency

### 3.1. Nguyên tắc xếp lịch

1. Xác định thời điểm nguồn hoàn tất.
2. Ước tính thời gian biến đổi và kiểm tra chất lượng.
3. Đặt BI refresh sau khi data mart đã sẵn sàng.
4. Đặt smoke test sau refresh.
5. Đặt delivery sau khi smoke test đạt.
6. Dự phòng thời gian cho retry và escalation.
7. Tránh các job lớn chạy đồng thời gây quá tải nguồn hoặc gateway.
8. Ghi rõ timezone và lịch ngày nghỉ.

Không xếp lịch chỉ theo giờ người dùng muốn nhận báo cáo. Cần tính ngược từ deadline và thời lượng từng bước.

### 3.2. Ví dụ lịch báo cáo hằng ngày

Giả sử báo cáo Sales Overview phải sẵn sàng trước 07:00 theo giờ Việt Nam:

| Thời gian | Công việc | Điều kiện hoàn tất | Nhóm phụ trách |
|---|---|---|---|
| 01:30 | Nguồn đóng batch ngày D-1 | Source watermark đạt cutoff | Source/Data Ops |
| 02:00 | Ingestion | Raw load thành công | Data Engineering |
| 02:45 | Data quality checks | Count, schema, null checks đạt | Data Quality |
| 03:15 | Transformation | Fact và dimension hoàn tất | Analytics Engineering |
| 04:00 | Summary table | Partition D-1 sẵn sàng, đối soát đạt | Data Engineering |
| 04:30 | BI model/extract refresh | Refresh job success | BI Operations |
| 05:15 | Smoke test | KPI và chart chính đúng | Report Owner |
| 05:45 | Scheduled delivery | Email/file gửi thành công | BI Operations |
| 06:00–07:00 | Buffer/escalation | Sẵn sàng xử lý lỗi hoặc thông báo | On-call |

Đây là lịch minh họa. Hãy dùng số đo runtime thực tế và SLA nguồn của tổ chức để điều chỉnh.

### 3.3. Tính buffer

Nếu các bước thường mất:
- Ingestion: 25 phút.
- Transformation: 35 phút.
- Summary: 20 phút.
- BI refresh: 30 phút.
- Smoke test: 15 phút.
- Delivery: 5 phút.

Tổng thời gian xử lý là 130 phút. Cần cộng buffer cho biến động, retry và thời gian người trực phản hồi. Không xếp job cuối cùng sát deadline đến mức một lỗi ngắn cũng làm trễ toàn bộ báo cáo.

### 3.4. Tránh chồng lịch

Nếu nhiều semantic model dùng chung gateway hoặc database:
- Phân tán thời điểm refresh.
- Ưu tiên báo cáo P1.
- Giới hạn số job đồng thời.
- Không chạy full refresh cùng lúc với workload cao nếu có thể tránh.
- Theo dõi queue, gateway capacity, database load và API quota.

Một lịch refresh quá dày có thể làm hệ thống chậm hơn thay vì cập nhật nhanh hơn.

### 3.5. Lịch ngày nghỉ và cuối kỳ

Định nghĩa:
- Báo cáo nào chạy cuối tuần?
- Báo cáo nào bỏ qua ngày nghỉ?
- Báo cáo tháng chạy sau khi đóng sổ hay theo ngày lịch?
- Ai trực trong kỳ chốt tháng/quý?
- Khi nguồn chậm vào ngày lễ, deadline thay đổi thế nào?

Không để lịch tự động giả định mọi ngày đều có cùng thời điểm đóng dữ liệu.

## 4. Xác định SLA, SLO và ngưỡng freshness

### 4.1. Phân biệt SLA và SLO

- **SLA (Service Level Agreement):** cam kết dịch vụ với bên sử dụng, có thể gắn với nghĩa vụ hoặc cách xử lý khi không đạt.
- **SLO (Service Level Objective):** mục tiêu nội bộ để vận hành, ví dụ 99% lần refresh hoàn tất trước 06:30.
- **SLI (Service Level Indicator):** chỉ số đo thực tế, ví dụ tỷ lệ refresh đúng hạn trong 30 ngày.
- **RTO (Recovery Time Objective):** khoảng thời gian tối đa mục tiêu để khôi phục report/service sau sự cố.

Không đặt SLA chỉ dựa trên khả năng kỹ thuật. Cần thống nhất với business owner về thời điểm báo cáo thực sự cần thiết.

Với báo cáo BI, RTO cần nói rõ trạng thái nào được coi là khôi phục: dashboard truy cập được, dữ liệu đạt cutoff tối thiểu, KPI đã đối soát hay scheduled delivery đã gửi lại. Có thể có RTO khác nhau cho việc khôi phục dashboard và việc hoàn tất dữ liệu lịch sử.

### 4.2. Các chỉ số vận hành

| SLI | Cách đo |
|---|---|
| Refresh success rate | Số refresh thành công / tổng refresh hợp lệ |
| On-time refresh rate | Số refresh đạt deadline / tổng refresh |
| Data freshness lag | Thời điểm hiện tại trừ data cutoff/watermark |
| Mean time to detect (MTTD) | Thời gian từ lỗi xảy ra tới lúc phát hiện |
| Mean time to acknowledge | Thời gian từ alert tới lúc người trực nhận |
| Mean time to recover (MTTR) | Thời gian từ sự cố tới lúc dịch vụ phục hồi |
| Delivery success rate | Số lần gửi thành công / tổng lần gửi |
| Reconciliation pass rate | Số lần đối soát đạt / tổng lần kiểm tra |

MTTR cần định nghĩa rõ mốc bắt đầu/kết thúc trong tổ chức. Có thể đo từ lúc incident bắt đầu đến khi report được phục hồi và xác minh.

### 4.3. Ví dụ SLO theo criticality

| Mức | Mục tiêu minh họa | Acknowledge | Escalation |
|---|---|---|---|
| P1 | Báo cáo sẵn sàng trước 07:00, 99% ngày làm việc | 10 phút | 20 phút nếu chưa có hướng xử lý |
| P2 | Sẵn sàng trước 09:00, 98% ngày làm việc | 30 phút trong giờ trực | 60 phút |
| P3 | Trong ngày làm việc, 95% đúng lịch | 4 giờ làm việc | Cuối ngày nếu chưa xử lý |
| P4 | Theo queue, không có deadline cứng | 1 ngày làm việc | Theo backlog |

Đây chỉ là ví dụ để thiết kế mục tiêu. Cần điều chỉnh theo hợp đồng, nhân lực, múi giờ và khả năng phục hồi thực tế. Không dùng bảng này như cam kết mặc định.

### 4.4. Freshness khác refresh success

Refresh job success chỉ cho biết job đã chạy xong theo hệ thống. Data freshness cho biết dữ liệu thực tế mới tới thời điểm nào.

Ví dụ:
- Job hoàn tất lúc 06:00.
- Source watermark chỉ tới 23:00 ngày D-2.
- Báo cáo cần dữ liệu đến hết ngày D-1.

Job có thể success nhưng freshness vẫn fail. Cần kiểm tra watermark hoặc maximum business date, không chỉ status của job.

### 4.5. Xác định ngưỡng stale

Ví dụ:
- P1 daily sales: stale nếu dữ liệu cutoff chậm hơn lịch hơn 60 phút.
- P2 weekly operations: stale nếu chưa cập nhật sau 10:00 ngày làm việc.
- P3 ad hoc: stale nếu quá 24 giờ so với kỳ dữ liệu kỳ vọng.

Ngưỡng phải dựa trên chu kỳ nguồn. Một nguồn chỉ cập nhật mỗi ngày không thể bị đánh giá stale sau 15 phút nếu SLA không yêu cầu near-real-time.

## 5. Lập lịch trực và on-call

### 5.1. Phân biệt ca trực và on-call

- **Ca trực (shift):** người được phân công theo dõi vận hành trong một khoảng thời gian xác định.
- **On-call:** người được gọi khi có cảnh báo hoặc sự cố ngoài lịch trực thông thường.
- **Primary:** người xử lý đầu tiên.
- **Backup:** người thay thế nếu primary không phản hồi, vắng mặt hoặc cần chuyên môn khác.
- **Escalation contact:** người có quyền quyết định hoặc điều phối khi vượt khả năng xử lý của ca trực.

Không nên để một cá nhân vừa là primary, backup và người phê duyệt cho mọi báo cáo trọng yếu.

### 5.2. Thành phần của lịch trực

Lịch trực nên có:
- Ngày và khoảng thời gian.
- Timezone.
- Primary.
- Backup.
- Team lead/escalation contact.
- Phạm vi hệ thống phụ trách.
- Kênh liên hệ.
- Thời gian phản hồi kỳ vọng.
- Quy trình bàn giao.
- Người thay ca khi nghỉ phép.

### 5.3. Ví dụ lịch trực tuần

| Ngày | Ca sáng 06:00–14:00 | Ca chiều 14:00–22:00 | Backup |
|---|---|---|---|
| Thứ Hai | An | Bình | Chi |
| Thứ Ba | Bình | Chi | An |
| Thứ Tư | Chi | An | Bình |
| Thứ Năm | An | Chi | Bình |
| Thứ Sáu | Bình | An | Chi |
| Thứ Bảy | On-call theo lịch | On-call theo lịch | Team lead |
| Chủ Nhật | On-call P1 | On-call P1 | Team lead |

Tên trong bảng chỉ là ví dụ. Lịch thực tế cần cân bằng tải, giờ nghỉ, ngày nghỉ và quy định lao động. Không thiết kế một lịch yêu cầu nhân viên trực liên tục hoặc không có người dự phòng.

### 5.4. Nguyên tắc công bằng

- Luân phiên ca ngoài giờ.
- Công bố lịch trước một khoảng thời gian đủ để chuẩn bị.
- Ghi nhận ngày nghỉ và người thay thế.
- Không phân công người thiếu quyền truy cập hệ thống.
- Có backup độc lập.
- Xác định giới hạn số incident một người xử lý đồng thời.
- Có cơ chế nghỉ bù hoặc hỗ trợ theo chính sách công ty.

### 5.5. Primary và backup phải có khả năng hành động

Backup không chỉ là tên trong bảng. Họ cần:
- Có quyền xem trạng thái job.
- Có quyền truy cập dashboard và runbook.
- Biết cách nhận alert.
- Có quyền liên hệ owner nguồn.
- Được hướng dẫn các thao tác an toàn.
- Biết ai có quyền approve/deploy/retry.

Nếu backup không thể hành động khi primary vắng mặt, đó chưa phải là backup vận hành thực sự.

## 6. Phân công trách nhiệm bằng RACI

### 6.1. RACI là gì?

- **R – Responsible:** người trực tiếp thực hiện.
- **A – Accountable:** người chịu trách nhiệm cuối cùng và phê duyệt.
- **C – Consulted:** người cần được hỏi ý kiến.
- **I – Informed:** người cần được thông báo.

Mỗi công việc nên có một A rõ ràng. Có thể có nhiều R/C/I.

### 6.2. Ma trận RACI mẫu

| Công việc | BI Ops | Data Eng | Report Owner | Data Owner | Team Lead |
|---|---|---|---|---|---|
| Duy trì lịch refresh | R | C | A | I | I |
| Kiểm tra source ingestion | I | R/A | I | C | I |
| Sửa transformation job | I | R | C | A | I |
| Sửa semantic model/extract | R | C | A | C | I |
| Xác nhận KPI đúng | C | C | R | A | I |
| Gửi thông báo incident | R | I | C | I | A |
| Escalation P1 | R | C | C | C | A |
| Đóng incident | R | C | A | C | I |
| Post-incident review | R | R | C | C | A |

Đây là ví dụ. Cần điều chỉnh theo cấu trúc tổ chức. Tránh để nhiều vai trò cùng A khiến không ai chịu trách nhiệm cuối cùng.

### 6.3. Phân biệt owner theo từng lớp

Một report có thể có:
- Business owner: chịu trách nhiệm mục đích và cách dùng.
- Metric owner: chịu trách nhiệm định nghĩa KPI.
- Report owner: chịu trách nhiệm nội dung và filter.
- Data owner: chịu trách nhiệm nguồn và chất lượng dữ liệu.
- Platform owner: chịu trách nhiệm gateway, connector, workspace hoặc nền tảng.

Khi refresh fail, phân loại theo lớp để gọi đúng người. BI Ops không nên tự sửa logic nghiệp vụ hoặc cấp quyền nguồn ngoài thẩm quyền.

## 7. Thiết lập alert và runbook

### 7.1. Alert cần có ngữ cảnh

Một cảnh báo hữu ích cần gồm:
- Tên job/report.
- Environment/workspace.
- Run ID.
- Scheduled time.
- Start/end time.
- Trạng thái và error message.
- Data cutoff/watermark gần nhất.
- Criticality.
- Primary và backup.
- Link runbook.
- Link log hoặc monitoring.
- Lần retry gần nhất.

Alert chỉ ghi “Refresh failed” không đủ để người trực quyết định hành động.

### 7.2. Tránh alert noise

- Gộp các lỗi lặp lại cùng root cause.
- Không gửi một alert cho mỗi partition fail nếu đó là cùng một job.
- Có ngưỡng retry trước khi page người trực nếu lỗi transient.
- Tách warning với critical incident.
- Tự đóng alert khi job phục hồi và kiểm tra đạt.
- Không im lặng bỏ qua lỗi kéo dài chỉ vì đã có một alert đầu tiên.

### 7.3. Runbook tối thiểu

Mỗi job P1/P2 cần có runbook gồm:
1. Mục đích job.
2. Owner và backup.
3. Dependency upstream/downstream.
4. Lịch chạy và deadline.
5. Data cutoff kỳ vọng.
6. Cách kiểm tra log.
7. Cách phân loại lỗi.
8. Thao tác retry an toàn.
9. Điều kiện không được retry.
10. Cách đối soát sau khi chạy lại.
11. Kênh escalation.
12. Cách thông báo người dùng.
13. Quy trình rollback hoặc workaround.
14. Link tài liệu kỹ thuật và ticket liên quan.

### 7.4. Runbook phải khớp quyền thực tế

Không viết “operator chọn Refresh” nếu người trực không có quyền đó. Kiểm tra:
- Quyền trên workspace/project.
- Quyền refresh semantic model/extract.
- Quyền gateway/connection.
- Quyền sửa credentials.
- Quyền xem log.
- Quyền deploy hoặc rollback.

Nếu thao tác cần admin, ghi rõ người hoặc nhóm admin cần liên hệ. Không chia sẻ password, token hoặc secret trong runbook.

## 8. Phân loại lỗi refresh

### 8.1. Lỗi upstream/source

Ví dụ:
- File chưa được tải lên.
- API rate limit.
- Database unavailable.
- Batch nguồn chưa đóng.
- Schema thay đổi.
- Source permission bị thu hồi.

Hướng xử lý:
- Kiểm tra source status và watermark.
- Xác nhận pipeline nguồn.
- Liên hệ source owner.
- Chỉ chạy lại BI refresh sau khi nguồn sẵn sàng.

### 8.2. Lỗi transformation/data quality

Ví dụ:
- SQL lỗi.
- Duplicate key.
- Null vượt ngưỡng.
- Schema mismatch.
- Partition thiếu.
- Tổng doanh thu lệch.

Hướng xử lý:
- Dừng downstream refresh nếu dữ liệu chưa đạt.
- Lưu log và sample lỗi.
- Gọi Data Engineering/Analytics Engineering.
- Không bỏ qua quality gate để kịp deadline nếu có nguy cơ báo sai số liệu.

### 8.3. Lỗi BI connection/credentials

Ví dụ:
- OAuth hết hiệu lực.
- Gateway offline.
- Service account thiếu quyền.
- Dataset/table đổi tên.
- Connector lỗi.
- Credential owner rời tổ chức.

Hướng xử lý:
- Xác định danh tính dùng để kết nối.
- Kiểm tra quyền nguồn.
- Gọi platform/data admin.
- Reconnect theo runbook.
- Test bằng tài khoản phù hợp.

Không tự thay credentials bằng tài khoản cá nhân để làm cho job chạy lại nếu không có phê duyệt.

### 8.4. Lỗi capacity/performance/timeout

Ví dụ:
- Database quá tải.
- Gateway thiếu tài nguyên.
- Query timeout.
- Extract hoặc semantic model quá lớn.
- Nhiều refresh chạy đồng thời.
- API quota bị vượt.

Hướng xử lý:
- Kiểm tra queue và concurrency.
- Xem query duration và resource utilization.
- Dời job không trọng yếu.
- Tối ưu query hoặc refresh window.
- Escalate platform owner nếu lỗi kéo dài.

### 8.5. Lỗi delivery

Ví dụ:
- Refresh thành công nhưng email gửi thất bại.
- Người nhận bị xóa khỏi distribution list.
- File export vượt giới hạn.
- Mail gateway từ chối.
- Scheduled subscription bị disable.

Hướng xử lý:
- Xác nhận report data đã mới và smoke test đạt.
- Kiểm tra recipient, subscription và delivery log.
- Gửi lại theo kênh được phê duyệt.
- Không refresh lại model nếu chỉ lỗi delivery.

### 8.6. Lỗi một phần (partial success)

Ví dụ:
- 9/10 partition refresh thành công.
- Một table trong semantic model lỗi.
- Một số tile trong dashboard bị lỗi.
- Một recipient không nhận được email.

Không đánh dấu toàn bộ báo cáo success nếu một thành phần bắt buộc chưa đạt. Ghi rõ phần thành công, phần thất bại và phạm vi người dùng bị ảnh hưởng.

## 9. Quy trình xử lý khi refresh thất bại

### 9.1. Bước 1 – Nhận alert và xác nhận

Người trực:
1. Nhận alert.
2. Ghi thời điểm nhận.
3. Acknowledge incident.
4. Kiểm tra job/report ID.
5. Xác định criticality và deadline.
6. Kiểm tra có incident tương tự đang mở không.

Không retry ngay khi chưa biết job thất bại ở bước nào.

### 9.2. Bước 2 – Xác định phạm vi

Hỏi:
- Một report hay nhiều report?
- Một source hay tất cả source?
- Một partition hay toàn model?
- Một user hay mọi user?
- Data refresh hay delivery?
- Dữ liệu nguồn đã mới chưa?
- Có thay đổi schema hoặc credentials gần đây không?

Phạm vi giúp chọn nhóm xử lý và tránh thay đổi không cần thiết.

### 9.3. Bước 3 – Phân loại root cause sơ bộ

| Nhóm | Dấu hiệu | Owner chính |
|---|---|---|
| Source unavailable | Không kết nối được nguồn | Source/Data Ops |
| Pipeline incomplete | Watermark chưa đạt | Data Engineering |
| Data quality failed | Count/sum/schema không đạt | Data Quality/Data Engineering |
| BI credentials | OAuth/IAM/gateway | Platform Admin |
| Query timeout | Runtime tăng, capacity cao | BI/Data Platform |
| Schema drift | Field missing/type mismatch | Data Owner + BI Developer |
| Delivery failure | Data mới nhưng không gửi được | BI Ops/Email Admin |

Nếu chưa rõ, giữ trạng thái Investigating và thu thập log thay vì đoán root cause.

### 9.4. Bước 4 – Quyết định retry hay dừng

Retry chỉ phù hợp khi:
- Lỗi có tính tạm thời.
- Nguồn đã sẵn sàng.
- Job có tính idempotent hoặc có cơ chế bảo vệ duplicate.
- Không có job khác đang chạy cùng phạm vi.
- Retry không làm vượt quota hoặc gây tải nguy hiểm.
- Có giới hạn số lần và khoảng cách retry.

Không retry mù khi:
- Schema sai.
- Credential bị thu hồi.
- Data quality fail.
- Partition đã ghi một phần nhưng không rõ trạng thái.
- Query gây quá tải.
- Job có thể ghi trùng.
- Cần thay đổi logic hoặc quyền.

### 9.5. Bước 5 – Retry có kiểm soát

Một chính sách mẫu:
- Lần 1: sau 5 phút với lỗi transient.
- Lần 2: sau 15 phút.
- Lần 3: sau 30 phút.
- Sau 3 lần thất bại: dừng tự retry và escalate.

Khoảng thời gian này chỉ là ví dụ. Điều chỉnh theo SLA, retry-after từ API, thời lượng job và chính sách nền tảng. Với lỗi quota/rate limit, tôn trọng thời gian retry do nguồn trả về. Có thể thêm jitter ngẫu nhiên nhỏ để nhiều job không đồng loạt retry cùng thời điểm sau một sự cố chung.

Trước retry:
1. Xác nhận lần chạy trước đã kết thúc.
2. Kiểm tra dữ liệu/partition đã ghi một phần chưa.
3. Xác nhận job có thể chạy lại an toàn.
4. Chọn đúng phạm vi retry.
5. Ghi run ID mới và liên kết với incident.
6. Theo dõi tới khi job và downstream hoàn tất.

### 9.6. Bước 6 – Xác minh sau retry

Không đóng incident chỉ vì trạng thái job là Success.

Kiểm tra:
- Data cutoff/watermark.
- Số dòng.
- Tổng chỉ số.
- Partition mới nhất.
- Data quality checks.
- Model/extract refresh.
- Dashboard smoke test.
- Scheduled delivery nếu thuộc phạm vi.

### 9.7. Bước 7 – Cập nhật người dùng và đóng incident

Ghi:
- Nguyên nhân đã xác định.
- Phạm vi ảnh hưởng.
- Dữ liệu đã phục hồi đến thời điểm nào.
- Report đã được xác minh hay chưa.
- Có cần gửi lại báo cáo không.
- Có workaround hoặc hạn chế còn lại không.

Chỉ đóng incident khi owner xác nhận kết quả đúng hoặc quy trình đóng incident của tổ chức cho phép kết thúc ở trạng thái có rủi ro đã được chấp nhận.

## 10. Cây quyết định xử lý lỗi

~~~text
Refresh hoặc delivery thất bại
              |
              v
       Xác định bước lỗi
        /      |       \
       /       |        \
    Source   BI refresh  Delivery
      |         |          |
      v         v          v
 Nguồn đã    Credentials?  Data/report
 sẵn sàng?   Schema?       đã được xác minh?
   |         Capacity?          |
   v             |              v
 Chờ/sửa        v             Gửi lại
 upstream    Phân loại lỗi    theo policy
               |
               v
       Có phải lỗi transient?
           /         \
         Có           Không
         |              |
         v              v
  Retry có giới hạn   Dừng retry,
  và idempotent       gọi owner
         |              |
         +------+-------+
                |
                v
       Kiểm tra watermark,
       count, KPI, dashboard
                |
                v
       Đạt SLA và data quality?
           /          \
         Có            Không
         |               |
         v               v
    Đóng incident    Escalate,
    ghi bằng chứng   thông báo trễ
~~~

## 11. Escalation theo mức độ ảnh hưởng

### 11.1. Khi nào cần escalate?

Escalate khi:
- Không có người acknowledge trong thời gian quy định.
- Đã hết retry budget.
- Sắp vượt deadline báo cáo.
- Lỗi nằm ngoài quyền của ca trực.
- Có nguy cơ số liệu sai hoặc lộ dữ liệu.
- Nhiều báo cáo phụ thuộc cùng nguồn bị ảnh hưởng.
- Cần quyết định dùng workaround hoặc dừng phát hành.

### 11.2. Ma trận escalation mẫu

| Mức | Người nhận đầu tiên | Tiếp theo | Điều kiện |
|---|---|---|---|
| P1 | Primary on-call | Team lead + Data/Platform owner | Không acknowledge trong 10 phút hoặc ảnh hưởng lan rộng |
| P2 | Primary on-call | Report owner/Team lead | Không có tiến triển trong 60 phút |
| P3 | Owner trong giờ làm việc | Team lead | Có nguy cơ trễ SLA trong ngày |
| P4 | Backlog owner | Team lead theo review | Theo lịch xử lý thông thường |

Điều chỉnh thời gian theo SLO và chính sách tổ chức. Sự cố bảo mật hoặc số liệu có nguy cơ gây quyết định sai phải escalate ngay, không chờ hết retry.

### 11.3. Escalation phải chuyển đủ ngữ cảnh

Khi chuyển cho nhóm khác, gửi:
- Incident ID.
- Report/job ID.
- Criticality và deadline.
- Thời điểm bắt đầu.
- Error message và log.
- Dependency đã kiểm tra.
- Retry đã thực hiện.
- Data cutoff hiện tại.
- Phạm vi người dùng ảnh hưởng.
- Việc cần nhóm nhận thực hiện.
- Người đang điều phối incident.

Không chỉ gửi ảnh chụp lỗi mà thiếu bước tái hiện và dữ liệu liên quan.

## 12. Giao tiếp khi báo cáo bị trễ

### 12.1. Thông báo ban đầu

Thông báo sớm khi:
- P1/P2 có nguy cơ trễ deadline.
- Dashboard hiển thị dữ liệu chưa đủ cutoff.
- Số liệu chưa được đối soát.
- Scheduled delivery thất bại.

Nội dung:
- Báo cáo nào bị ảnh hưởng.
- Dữ liệu đang mới tới thời điểm nào.
- Tác động tới người dùng.
- Trạng thái xử lý.
- Thời điểm cập nhật tiếp theo.
- Kênh liên hệ.

Không cam kết ETA chính xác nếu chưa có bằng chứng về thời gian phục hồi.

### 12.2. Không phát hành dữ liệu chưa được xác minh

Nếu dashboard có dữ liệu mới một phần:
- Gắn trạng thái stale/partial nếu hệ thống hỗ trợ.
- Tạm dừng scheduled delivery nếu có nguy cơ người dùng hiểu nhầm.
- Thông báo rõ kỳ dữ liệu còn thiếu.
- Không thay số liệu bằng 0 để che lỗi nguồn.
- Không sửa thủ công số liệu trong dashboard mà không có audit trail.

### 12.3. Thông báo phục hồi

Khi phục hồi:
- Nêu thời điểm dữ liệu đã cập nhật tới.
- Nêu report/dashboard đã được kiểm tra.
- Xác nhận delivery đã gửi lại nếu cần.
- Nêu phần còn thiếu hoặc hạn chế.
- Đóng incident theo quy trình.

## 13. Bàn giao giữa các ca trực

### 13.1. Thời điểm bàn giao

Bàn giao:
- Cuối mỗi ca.
- Khi primary chuyển incident cho backup.
- Trước ngày nghỉ hoặc thay đổi lịch.
- Khi có deploy hoặc thay đổi lịch refresh lớn.

Không chờ đến cuối ca mới báo một incident P1 đang kéo dài.

### 13.2. Nội dung handoff

| Trường | Nội dung |
|---|---|
| Open incidents | Incident chưa đóng |
| Criticality | P1/P2/P3/P4 |
| Current status | Investigating/Mitigating/Monitoring/Resolved |
| Impact | Report và người dùng bị ảnh hưởng |
| Last successful run | Run ID và thời gian |
| Current watermark | Data cutoff hiện tại |
| Actions taken | Các bước đã thực hiện |
| Retry budget | Đã retry bao nhiêu lần, còn bao nhiêu |
| Next action | Việc tiếp theo và người thực hiện |
| Escalation | Nhóm/người đang được gọi |
| Deadline | Mốc cần cập nhật tiếp |
| Evidence | Link log, ticket, dashboard |

### 13.3. Xác nhận nhận bàn giao

Người nhận cần:
1. Đọc incident và runbook.
2. Xác nhận hiểu trạng thái.
3. Xác nhận quyền truy cập.
4. Xác nhận next action và deadline.
5. Nhận trách nhiệm theo lịch.
6. Ghi thời điểm nhận.

Một dòng “đã bàn giao” không đủ nếu người nhận chưa biết việc tiếp theo.

## 14. Post-incident review và cải tiến

### 14.1. Khi nào cần review?

Nên tổ chức review khi:
- P1/P2 xảy ra.
- Vi phạm SLA/SLO.
- Lỗi lặp lại.
- Có số liệu sai đã được sử dụng để ra quyết định.
- Retry gây duplicate hoặc mất dữ liệu.
- Không có owner hoặc backup sẵn sàng.
- Alert không phát hiện sự cố đúng lúc.

### 14.2. Nội dung review

1. Timeline sự cố.
2. Root cause.
3. Phạm vi ảnh hưởng.
4. Vì sao alert không phát hiện sớm hơn.
5. Vì sao retry/escalation mất thời gian.
6. Quyền hoặc runbook còn thiếu.
7. Kiểm thử nào đã thiếu.
8. Hành động khắc phục.
9. Owner và deadline từng hành động.
10. Cách xác nhận hành động đã hoàn tất.

### 14.3. Blameless review

Tập trung vào điều kiện hệ thống và quy trình:
- Lịch có thiếu buffer không?
- Dependency có được khai báo không?
- Alert có đủ ngữ cảnh không?
- Người trực có quyền hành động không?
- Có backup không?
- Runbook có cập nhật không?
- Retry có an toàn không?

Mục tiêu là giảm xác suất lặp lại, không tìm người để quy trách nhiệm cá nhân.

### 14.4. Theo dõi hành động cải tiến

Mỗi action item cần:
- Mô tả cụ thể.
- Owner.
- Due date.
- Priority.
- Link incident.
- Tiêu chí nghiệm thu.
- Trạng thái.

Không đóng post-incident review chỉ vì đã họp xong; phải theo dõi hành động đến khi có bằng chứng hoàn thành.

## 15. Tình huống thực hành: báo cáo Sales Overview bị trễ

Báo cáo Sales Overview cần sẵn sàng lúc 07:00 mỗi ngày làm việc. Chuỗi cập nhật gồm:
- Source batch đóng lúc 01:30.
- Ingestion lúc 02:00.
- Transformation lúc 03:15.
- Summary table lúc 04:00.
- Power BI semantic model refresh lúc 04:30.
- Smoke test lúc 05:15.
- Email delivery lúc 05:45.

Một ngày, Power BI refresh thất bại lúc 04:40 với thông báo gateway timeout. Watermark của summary table đã tới hết ngày hôm trước. Dashboard online vẫn đang hiển thị dữ liệu hôm trước. Người nhận email chưa nhận báo cáo.

### 15.1. Phân loại sự cố

- Source: đã hoàn tất.
- Transformation: đã hoàn tất.
- Summary: đã hoàn tất và watermark đúng.
- BI refresh: thất bại do gateway timeout.
- Dashboard: dữ liệu cũ.
- Delivery: chưa nên gửi vì report chưa được xác minh.

Criticality là P1 nếu báo cáo này phục vụ điều hành đầu ngày.

### 15.2. Hành động của primary

1. Acknowledge alert.
2. Kiểm tra gateway status và refresh history.
3. Xác nhận không có refresh cùng model đang chạy.
4. Kiểm tra gateway queue và các model khác.
5. Liên hệ platform owner nếu gateway unavailable.
6. Nếu lỗi transient và gateway phục hồi, retry một lần theo runbook.
7. Theo dõi refresh tới khi hoàn tất.
8. Kiểm tra data cutoff, count và Net Sales.
9. Mở dashboard Production và smoke test.
10. Chỉ sau khi đạt mới kích hoạt delivery.

### 15.3. Escalation

Nếu gateway chưa phục hồi trong 20 phút hoặc nguy cơ trễ 07:00:
- Escalate Team Lead và Platform Owner.
- Thông báo report owner.
- Gửi thông báo người dùng về nguy cơ trễ.
- Đánh giá workaround được phê duyệt, ví dụ dùng dashboard nguồn đã xác minh hoặc báo cáo dự phòng.

Không tự export dữ liệu từ nguồn khác nếu định nghĩa KPI chưa được đối soát.

### 15.4. Đóng incident

Ghi:
- Gateway timeout và nguyên nhân.
- Run ID thất bại và run ID retry.
- Thời điểm refresh thành công.
- Watermark dữ liệu.
- Kết quả đối soát.
- Thời điểm email được gửi lại.
- Người xác nhận report.
- Action item để giảm gateway contention nếu có.

## 16. Lỗi vận hành thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ theo dõi trạng thái refresh cuối | Không biết upstream đã hoàn tất chưa | Giám sát từng dependency và watermark |
| Nhầm refresh với delivery | Email được gửi nhưng dữ liệu cũ | Tách trạng thái data refresh và delivery |
| Không có inventory report | Không biết ai bị ảnh hưởng | Lập inventory và criticality |
| Không ghi data cutoff | Job success nhưng dữ liệu chưa đủ kỳ | Kiểm tra business watermark |
| Lịch không có buffer | Một lỗi nhỏ làm trễ toàn bộ | Tính runtime và retry reserve |
| Nhiều job chạy cùng lúc | Gateway/database quá tải | Stagger schedule và giới hạn concurrency |
| Không có primary/backup | Alert không có người xử lý | Duy trì rota và backup thực sự |
| Backup thiếu quyền | Không thể tiếp quản incident | Kiểm tra quyền trước khi đưa vào rota |
| Retry vô hạn | Quá tải và tạo lỗi lặp | Giới hạn retry budget và backoff |
| Retry job không idempotent | Dữ liệu bị nhân đôi | Replace partition/MERGE và kiểm tra trạng thái ghi |
| Retry khi source chưa sẵn sàng | Lặp lại lỗi không cần thiết | Chờ upstream và xác nhận watermark |
| Bỏ qua data quality để kịp giờ | Báo cáo sai tới người dùng | Giữ quality gate và thông báo trễ |
| Chỉ xem status Success | KPI vẫn có thể stale hoặc sai | Smoke test và đối soát |
| Alert thiếu runbook | Người trực mất thời gian tìm cách xử lý | Gắn runbook và log vào alert |
| Escalation không có ngữ cảnh | Nhóm nhận phải điều tra lại | Chuyển Incident ID, log, retry và watermark |
| Không thông báo người dùng | Người dùng tiếp tục dùng số liệu cũ | Gửi thông báo stale/delay rõ ràng |
| Không handoff incident mở | Ca sau lặp lại điều tra | Dùng mẫu handoff có next action |
| Đóng incident quá sớm | Lỗi delivery hoặc downstream còn tồn tại | Kiểm tra end-to-end trước khi đóng |
| Không có postmortem | Lỗi lặp lại | Theo dõi action item sau sự cố |

## 17. Bài tập thực hành

Dùng tình huống Sales Overview ở mục 15.

**Câu 1.** Phân biệt data refresh, report availability và report delivery.

**Câu 2.** Vì sao cần inventory báo cáo trước khi lập lịch trực?

**Câu 3.** Nêu bốn mức criticality và cách ưu tiên xử lý.

**Câu 4.** Vì sao cần ghi data cutoff ngoài giờ refresh?

**Câu 5.** Xác định dependency trong chuỗi Sales Overview.

**Câu 6.** Tính tổng thời gian xử lý theo lịch ví dụ và giải thích vì sao cần buffer.

**Câu 7.** Phân biệt SLA, SLO, SLI và RTO.

**Câu 8.** Nêu các chỉ số vận hành để theo dõi chất lượng dịch vụ refresh.

**Câu 9.** Phân biệt ca trực, on-call, primary, backup và escalation contact.

**Câu 10.** Xây dựng RACI cho một lần refresh semantic model thất bại do gateway.

**Câu 11.** Alert refresh fail cần có những thông tin gì?

**Câu 12.** Phân loại lỗi source, transformation, credentials, capacity và delivery.

**Câu 13.** Khi nào được retry và khi nào phải dừng retry?

**Câu 14.** Vì sao job success chưa đủ để đóng incident?

**Câu 15.** Khi nào cần escalate ngay mà không chờ hết retry budget?

**Câu 16.** Nêu nội dung handoff giữa hai ca trực.

**Câu 17.** Khi nào nên tổ chức post-incident review?

### Gợi ý tự đối chiếu

1. Data refresh cập nhật dữ liệu/model; availability xác nhận report truy vấn được; delivery xác nhận nội dung được gửi tới người nhận.
2. Để biết mức độ quan trọng, dependency, owner, deadline và phạm vi ảnh hưởng.
3. P1 critical, P2 high, P3 normal, P4 low; ưu tiên theo tác động kinh doanh và deadline.
4. Timestamp job không chứng minh dữ liệu đã đủ tới kỳ nghiệp vụ yêu cầu.
5. Source → ingestion → quality → transformation → summary → semantic model → smoke test → delivery.
6. Theo bảng lịch, tổng thời gian xử lý là 130 phút; buffer dành cho biến động, retry và escalation.
7. SLA là cam kết dịch vụ; SLO là mục tiêu vận hành; SLI là chỉ số đo thực tế; RTO là thời gian mục tiêu để khôi phục dịch vụ sau sự cố.
8. Success rate, on-time rate, freshness lag, MTTD, acknowledge time, MTTR, delivery success và reconciliation pass rate.
9. Ca trực là khoảng thời gian làm việc; on-call là người được gọi; primary xử lý đầu tiên; backup thay thế; escalation contact điều phối.
10. BI Ops kiểm tra refresh và điều phối; Platform Owner xử lý gateway; Report Owner xác nhận KPI; Team Lead chịu trách nhiệm escalation.
11. Job/report ID, run ID, scheduled time, error, watermark, criticality, owner, runbook và log.
12. Phân loại theo nơi lỗi phát sinh và giao đúng nhóm owner.
13. Retry lỗi transient, job idempotent, nguồn sẵn sàng, không có run trùng và còn retry budget; dừng với schema, credential, quality hoặc lỗi ghi không an toàn.
14. Vì có thể sai cutoff, thiếu partition, KPI lệch hoặc delivery chưa thành công.
15. Khi có nguy cơ bảo mật, số liệu sai ảnh hưởng quyết định, lan rộng hoặc sắp vượt deadline P1.
16. Incident mở, impact, status, last run, watermark, actions, retry budget, next action, owner, escalation và deadline.
17. Với P1/P2, vi phạm SLO, lỗi lặp lại, số liệu sai đã được sử dụng hoặc quy trình có lỗ hổng.

### Checklist nghiệm thu lịch trực và xử lý refresh thất bại

- [ ] Inventory report có owner, criticality và audience.
- [ ] Dependency source → pipeline → BI → delivery được ghi rõ.
- [ ] Có data cutoff và business deadline.
- [ ] Lịch refresh dùng timezone thống nhất.
- [ ] Có buffer cho retry và escalation.
- [ ] Tránh job lớn chồng lịch gây quá tải.
- [ ] Có lịch ngày nghỉ và cuối kỳ.
- [ ] Có SLA/SLO/SLI rõ ràng.
- [ ] Có RTO và trạng thái phục hồi được định nghĩa cho report quan trọng.
- [ ] Có primary và backup cho từng ca.
- [ ] Người trực có đủ quyền và runbook.
- [ ] Có escalation contact.
- [ ] RACI xác định một Accountable cho mỗi công việc.
- [ ] Alert có run ID, error, watermark, criticality và runbook.
- [ ] Retry policy có giới hạn và backoff.
- [ ] Job retry có tính idempotent hoặc cơ chế chống ghi trùng.
- [ ] Có điều kiện dừng retry.
- [ ] Có quality gate trước khi phát hành report.
- [ ] Có smoke test KPI và dashboard.
- [ ] Delivery được kiểm tra riêng với data refresh.
- [ ] Có thông báo stale/delay cho người dùng.
- [ ] Có mẫu handoff cho incident chưa đóng.
- [ ] Có post-incident review và action owner.
- [ ] Lịch trực được rà soát khi nhân sự hoặc hệ thống thay đổi.

## 18. Tài liệu tham khảo và nguồn triển khai

- [Microsoft Learn — Configure scheduled refresh](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-scheduled-refresh): lịch refresh semantic model, thông tin xác thực và giới hạn vận hành.
- [Microsoft Learn — Refresh data in Power BI](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-data): các loại refresh và cách theo dõi lịch sử.
- [Tableau Help — Schedule Extract Refreshes](https://help.tableau.com/current/server/en-us/schedule_add.htm): tạo lịch refresh extract trên Tableau Server.
- [Tableau Help — Refresh Extracts](https://help.tableau.com/current/pro/desktop/en-us/extracting_refresh.htm): full và incremental extract refresh.
- [Google Cloud — Schedule delivery of reports](https://docs.cloud.google.com/looker/docs/scheduling-and-sending-dashboards): lập lịch gửi dashboard/Look trong Looker và quản lý delivery.
- [Google Cloud — Datagroups](https://docs.cloud.google.com/looker/docs/datagroups): đồng bộ PDT cache với quy trình cập nhật dữ liệu.
- [Google Cloud — Looker System Activity](https://docs.cloud.google.com/looker/docs/system-activity): theo dõi hoạt động và hiệu năng instance.
- [Google Cloud — BigQuery jobs monitoring](https://docs.cloud.google.com/bigquery/docs/monitoring): giám sát job, thời gian chạy và trạng thái truy vấn.
- [Google SRE — Incident Management Guide](https://sre.google/workbook/incident-response/): phân vai incident commander, communications và operations.
- [Google SRE — Being On-Call](https://sre.google/workbook/on-call/): tổ chức on-call, giảm alert noise và duy trì khả năng phản hồi.

**Ghi nhớ:** Lịch refresh phải đi theo dependency và data cutoff, có buffer trước deadline. Mỗi báo cáo quan trọng cần primary, backup, owner, runbook và escalation path. Khi thất bại, xác định đúng bước lỗi, retry có giới hạn và an toàn, kiểm tra watermark/KPI/dashboard trước khi gửi lại, rồi bàn giao incident có next action rõ ràng. Một báo cáo chỉ được xác nhận hoàn tất khi dữ liệu đúng, report sẵn sàng và delivery cần thiết đã được kiểm tra.
