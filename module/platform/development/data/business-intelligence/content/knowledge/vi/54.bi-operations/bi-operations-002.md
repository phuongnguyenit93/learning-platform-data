# Giám sát lịch cập nhật, truy vấn, dung lượng và lỗi truy cập

> **Chương:** Vận hành  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một báo cáo BI có thể vẫn mở được nhưng dữ liệu đã cũ; lịch refresh có thể báo thành công trong khi nguồn chỉ mới nạp một phần; dashboard có thể phản hồi nhanh với một người dùng nhưng chậm khi cả nhóm cùng truy cập. Ngoài ra, dung lượng model tăng dần, query timeout hoặc quyền truy cập bị thay đổi có thể làm gián đoạn quyết định kinh doanh.

Giám sát vận hành BI cần theo dõi cả dữ liệu, truy vấn, tài nguyên và quyền truy cập. Bài này hướng dẫn xây dựng bộ chỉ số vận hành, thiết kế dashboard theo dõi, thiết lập cảnh báo và xử lý sự cố. Các ví dụ áp dụng cho Power BI, Tableau, Looker, Excel và Google Sheets.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt refresh success với data freshness.
2. Đo độ trễ cập nhật, thời lượng refresh và tỷ lệ hoàn thành đúng hạn.
3. Theo dõi query latency, lỗi truy vấn, concurrency và thời gian chờ.
4. Theo dõi capacity, memory, storage, extract/model size và tốc độ tăng trưởng.
5. Phân loại lỗi xác thực, phân quyền, RLS, kết nối và nguồn dữ liệu.
6. Thiết kế SLI/SLO và ngưỡng cảnh báo phù hợp với từng báo cáo.
7. Tổ chức dashboard vận hành và log tập trung.
8. Phân tích nguyên nhân gốc thay vì chỉ khởi động lại refresh.
9. Viết runbook cho các sự cố thường gặp.
10. Theo dõi và cải tiến vận hành sau khi khắc phục.

## 2. Bốn nhóm cần giám sát

| Nhóm | Câu hỏi vận hành | Chỉ số tiêu biểu |
|---|---|---|
| Refresh và freshness | Dữ liệu có cập nhật đúng hạn và đủ không? | Refresh success, duration, lateness, source watermark, data age |
| Query và trải nghiệm | Người dùng có truy vấn và mở báo cáo đủ nhanh không? | P50/P95/P99 latency, timeout, error rate, queue, concurrency |
| Capacity và storage | Nền tảng có đủ tài nguyên và dung lượng không? | CPU/CU, memory, storage, model/extract size, growth, throttling |
| Access và security | Đúng người có truy cập được đúng dữ liệu không? | Authentication failures, permission denied, RLS mismatch, sharing changes |

Không dùng một chỉ số duy nhất để kết luận sức khỏe BI. Ví dụ, refresh success 100% không bảo đảm freshness tốt nếu batch hoàn tất muộn; query latency thấp không chứng minh RLS đúng; storage còn trống không bảo đảm capacity xử lý được tải đồng thời.

## 3. Phân biệt refresh success và data freshness

Hai khái niệm này thường bị nhầm:

- **Refresh success:** tác vụ cập nhật kết thúc mà không báo lỗi.
- **Data freshness:** dữ liệu đang hiển thị phản ánh nguồn mới đến thời điểm nào.

Một refresh có thể thành công nhưng chỉ nạp dữ liệu đến 08:00 trong khi nguồn đã có dữ liệu đến 09:00. Khi đó trạng thái tác vụ là success nhưng dữ liệu vẫn cũ.

### 3.1. Các mốc thời gian cần lưu

| Mốc | Ý nghĩa |
|---|---|
| scheduled_at | Thời điểm dự kiến bắt đầu |
| started_at | Thời điểm tác vụ thực sự bắt đầu |
| completed_at | Thời điểm tác vụ kết thúc |
| source_watermark | Mốc dữ liệu mới nhất đã được nguồn xác nhận |
| loaded_watermark | Mốc dữ liệu mới nhất đã nạp vào BI |
| published_at | Thời điểm nội dung mới sẵn sàng cho người dùng |

Không thay source watermark bằng thời điểm refresh hoàn tất. Hai mốc trả lời hai câu hỏi khác nhau.

### 3.2. Công thức freshness

Tại thời điểm kiểm tra:

\[
\text{Data age} = \text{Current time} - \text{Loaded watermark}
\]

Độ trễ của pipeline:

\[
\text{Pipeline lag} = \text{Source watermark} - \text{Loaded watermark}
\]

Ở đây cần thống nhất cách định nghĩa source watermark và loaded watermark. Nếu loaded watermark là mốc mới nhất đã nạp thì pipeline lag thường không âm; nếu số liệu âm, hãy kiểm tra timezone, clock skew hoặc cách ghi watermark.

Ví dụ:

- Nguồn xác nhận dữ liệu đến 09:00.
- BI đã nạp dữ liệu đến 08:40.
- Thời điểm kiểm tra là 09:10.

Khi đó:

- Pipeline lag = 20 phút.
- Data age = 30 phút.

Refresh có thể báo thành công lúc 09:05, nhưng báo cáo vẫn chưa đạt yêu cầu freshness 15 phút.

## 4. Đo hiệu quả lịch refresh

Theo dõi từng lần chạy, không chỉ lưu trạng thái lần gần nhất.

Các chỉ số nên có:

| Chỉ số | Cách tính | Ý nghĩa |
|---|---|---|
| Refresh success rate | Số lần thành công / tổng lần chạy | Độ tin cậy của tác vụ |
| On-time completion | Số lần hoàn tất trước deadline / tổng lần chạy | Khả năng đáp ứng lịch nghiệp vụ |
| Refresh duration | completed_at - started_at | Thời gian chiếm tài nguyên |
| Start delay | started_at - scheduled_at | Độ trễ xếp hàng hoặc khởi chạy |
| Failure count | Số lần thất bại trong cửa sổ | Tần suất lỗi |
| Retry count | Số lần thử lại | Mức độ không ổn định |
| Data age | Current time - loaded watermark | Độ mới người dùng thực nhận |
| Watermark lag | Source watermark - loaded watermark | Phần dữ liệu nguồn chưa có trong BI |

Ví dụ trong một tuần có 20 lần refresh:

- 19 lần thành công.
- 18 lần hoàn tất trước deadline.
- Tổng số lần chạy là 20.

\[
\text{Success rate} = \frac{19}{20} \times 100\% = 95\%
\]

\[
\text{On-time rate} = \frac{18}{20} \times 100\% = 90\%
\]

Không gộp hai tỷ lệ này. Lần chạy thành công nhưng hoàn tất sau deadline vẫn là success, nhưng không phải on-time.

## 5. Theo dõi phụ thuộc và thứ tự pipeline

Một báo cáo thường phụ thuộc vào nhiều tác vụ:

~~~text
Source systems
     |
     v
Ingestion / CDC
     |
     v
Warehouse staging
     |
     v
Transform / Data quality
     |
     v
Semantic model / Extract
     |
     v
Dashboard / Report
     |
     v
Subscription / Distribution
~~~

Khi một dashboard không cập nhật, cần xác định bước nào chưa hoàn thành. Không nên chạy lại tất cả tác vụ nếu lỗi chỉ nằm ở một semantic model hoặc subscription.

Lưu dependency ID, run ID và watermark của từng bước. Một tác vụ downstream chỉ được đánh dấu sẵn sàng khi các dependency bắt buộc đã thành công và data quality gate đạt.

Các tình huống cần theo dõi:

- Ingestion hoàn tất muộn.
- Một partition hoặc một nhóm bảng chưa nạp.
- Incremental refresh bỏ sót bản ghi cập nhật cũ.
- Model refresh bắt đầu trước khi ETL kết thúc.
- Extract build thành công nhưng publish thất bại.
- Dashboard cập nhật nhưng subscription vẫn gửi file cũ.

## 6. Theo dõi hiệu năng truy vấn

Một dashboard có thể tạo nhiều truy vấn. Cần theo dõi theo nhóm thao tác:

- Mở trang dashboard.
- Thay filter hoặc slicer.
- Drill-down và drill-through.
- Chạy Explore hoặc ad hoc query.
- Export dữ liệu.
- Tạo subscription hoặc scheduled delivery.

### 6.1. Query latency

Đo thời gian từ lúc người dùng gửi yêu cầu đến khi kết quả sẵn sàng theo định nghĩa thống nhất. Phân biệt:

- Query execution time tại database.
- Thời gian chờ connection hoặc queue.
- Network/gateway time.
- Thời gian semantic engine xử lý.
- Thời gian render visual ở trình duyệt.

Không gọi tất cả là SQL duration. Một dashboard chậm có thể do visual render, gateway hoặc queue dù SQL ở warehouse chạy nhanh.

### 6.2. Percentile thay vì chỉ dùng trung bình

P50 là median; P95 là mức mà 95% quan sát không vượt quá; P99 thể hiện phần đuôi chậm hơn. Với workload người dùng, P95 thường hữu ích hơn trung bình vì phản ánh trải nghiệm của nhóm chậm.

Ví dụ:

| Metric | Giá trị |
|---|---:|
| P50 | 1,2 giây |
| P95 | 5,8 giây |
| P99 | 12,4 giây |
| Error rate | 1,5% |

P50 thấp nhưng P95 cao cho thấy một nhóm truy vấn, filter hoặc người dùng đang gặp vấn đề. Cần phân tích theo report, query type, source và thời gian.

Không báo P95/P99 từ vài mẫu nhỏ. Ghi số lượng quan sát và cửa sổ đo; nếu lượng request chưa đủ, dùng median, min/max và tiếp tục thu thập.

### 6.3. Các chỉ số query bổ sung

| Chỉ số | Ý nghĩa |
|---|---|
| Query count | Số truy vấn theo thời gian |
| Concurrency | Số truy vấn đồng thời |
| Queue time | Thời gian chờ tài nguyên/connection |
| Timeout rate | Tỷ lệ truy vấn vượt giới hạn thời gian |
| Error rate | Tỷ lệ truy vấn thất bại |
| Rows scanned/returned | Khối lượng dữ liệu xử lý và trả về |
| Bytes scanned | Dung lượng dữ liệu đọc ở warehouse nếu có |
| Cache hit ratio | Tỷ lệ truy vấn được phục vụ từ cache theo định nghĩa nền tảng |
| Cancelled queries | Truy vấn bị người dùng hoặc hệ thống hủy |

Cache hit ratio và query count cần được hiểu theo nền tảng. Một nền tảng có thể cache ở nhiều lớp; không so sánh trực tiếp tỷ lệ cache giữa hai công cụ nếu cách tính khác nhau.

## 7. Theo dõi capacity và dung lượng

Theo dõi cả tài nguyên tính toán và dung lượng lưu trữ:

### 7.1. Compute và concurrency

- CPU hoặc compute unit (CU) utilization.
- Memory usage và peak memory.
- Query queue và throttling.
- Số workload đồng thời.
- Thời gian vượt ngưỡng capacity.
- Tài nguyên tiêu thụ theo workspace, model, report hoặc user nếu nền tảng hỗ trợ.

### 7.2. Storage và tăng trưởng

- Kích thước semantic model/import model.
- Kích thước Tableau extract hoặc PDT.
- Số lượng model, extract và bản snapshot.
- Dung lượng log và cache.
- Tốc độ tăng theo ngày/tuần/tháng.
- Dung lượng còn lại và dự báo ngày chạm ngưỡng.

Công thức tăng trưởng trung bình:

\[
\text{Daily growth} =
\frac{\text{Size}_{end} - \text{Size}_{start}}{\text{Number of days}}
\]

Ước lượng số ngày còn lại:

\[
\text{Days to limit} =
\frac{\text{Capacity limit} - \text{Current size}}{\text{Daily growth}}
\]

Chỉ tính khi daily growth dương và tốc độ tăng tương đối ổn định. Nếu daily growth bằng 0 hoặc âm, không chia cho giá trị đó; hãy xem lại cửa sổ đo và dự báo theo kịch bản. Nếu có đợt backfill hoặc thay đổi retention, cần dự báo lại.

### 7.3. Dấu hiệu capacity sắp quá tải

- Query queue tăng liên tục.
- P95/P99 latency tăng cùng lúc với utilization.
- Refresh bị chậm hoặc bị throttling.
- Memory peak lặp lại gần giới hạn.
- Tác vụ nền cạnh tranh với truy vấn người dùng.
- Extract/model refresh thường xuyên vượt cửa sổ vận hành.

Không chỉ tăng capacity ngay khi thấy utilization cao. Trước tiên xác định workload gây tải, truy vấn lặp, refresh trùng lịch, model dư thừa hoặc thiết kế dữ liệu chưa tối ưu.

## 8. Theo dõi lỗi truy cập và phân quyền

Lỗi truy cập cần được phân loại để xử lý đúng:

| Nhóm lỗi | Dấu hiệu | Nơi kiểm tra |
|---|---|---|
| Authentication | Không đăng nhập, token hết hạn, MFA/SSO lỗi | Identity provider, SSO, session |
| Authorization | Đăng nhập được nhưng không có quyền xem nội dung | Workspace/project/folder/content permissions |
| RLS/access filter | Mở được báo cáo nhưng không thấy dòng dữ liệu mong đợi | Role, user attribute, group mapping |
| Data source credentials | BI không kết nối được database | Credential, OAuth, service identity |
| Gateway/Bridge | Nguồn private không truy cập được | Gateway/Bridge health và network |
| License/capacity | Người dùng không mở được tính năng hoặc workload bị giới hạn | License, capacity, tenant/site policy |
| Link/content lifecycle | Link cũ, nội dung đã di chuyển hoặc xóa | Canonical URL, ownership, publish history |

Một báo cáo trống không nhất thiết là lỗi RLS. Có thể filter đang loại hết dữ liệu, nguồn chưa cập nhật hoặc truy vấn thất bại. Kiểm tra query status, filter context và test bằng user role phù hợp.

Không ghi access token, mật khẩu hoặc dữ liệu nhạy cảm vào ticket/log. Khi cần điều tra, dùng event ID, user ID, report ID, timestamp và correlation ID.

## 9. Xây dựng SLI và SLO cho dịch vụ BI

SLI là chỉ số đo dịch vụ; SLO là mục tiêu cần đạt. Mỗi SLO phải có:

- Phạm vi báo cáo hoặc nhóm báo cáo.
- Cửa sổ đo.
- Nguồn dữ liệu đo.
- Cách tính tử số/mẫu số.
- Ngoại lệ và maintenance window.
- Người chịu trách nhiệm.

Ví dụ mục tiêu minh họa cho dashboard quản trị doanh thu:

| SLI | SLO mẫu | Cửa sổ |
|---|---:|---|
| Refresh success rate | ≥ 98% | Theo tháng |
| On-time completion | ≥ 95% | Theo tháng |
| Data age lúc 08:00 | ≤ 90 phút | Ngày làm việc |
| P95 dashboard open | ≤ 5 giây | Theo tuần |
| Query error rate | < 1% | Theo ngày |
| Availability | ≥ 99,5% | Theo tháng |
| Permission incident nghiêm trọng | 0 | Liên tục |

Đây là ngưỡng ví dụ, không phải chuẩn chung cho mọi tổ chức. Báo cáo tồn kho realtime và báo cáo quản trị theo ngày có nhu cầu freshness khác nhau; hãy lấy yêu cầu nghiệp vụ làm cơ sở.

Với cách đo theo thời gian:

\[
\text{Availability} =
\frac{\text{Eligible time - Downtime}}{\text{Eligible time}} \times 100\%
\]

Với cách đo theo request:

\[
\text{Query error rate} =
\frac{\text{Failed requests}}{\text{Total requests}} \times 100\%
\]

Phải ghi rõ dùng time-based hay request-based availability và loại request nào được tính. Không trộn hai cách tính trong cùng một chuỗi SLO.

### 9.1. Phân biệt availability và freshness

Availability trả lời hệ thống có dùng được không. Freshness trả lời dữ liệu có đủ mới không.

Dashboard mở thành công nhưng hiển thị dữ liệu từ hôm qua có availability tốt nhưng freshness không đạt. Ngược lại, warehouse có dữ liệu mới nhưng BI service không mở được thì freshness ở nguồn tốt nhưng availability của báo cáo không đạt.

## 10. Thiết kế dashboard vận hành BI

Dashboard vận hành nên trả lời nhanh ba câu hỏi:

1. Có dịch vụ hoặc báo cáo nào đang lỗi?
2. Nguyên nhân nằm ở refresh, query, capacity hay access?
3. Ai đang xử lý và khi nào cần escalate?

### 10.1. Bố cục gợi ý

**Hàng KPI tổng quan**

- Refresh success rate.
- Reports meeting freshness SLO.
- P95 query latency.
- Capacity peak.
- Access error count.

**Khu vực refresh**

- Lịch dự kiến và thời điểm chạy thực tế.
- Trạng thái từng pipeline/model.
- Duration, start delay, watermark và số lần retry.
- Lần thành công gần nhất.

**Khu vực query**

- P50/P95/P99 theo report.
- Query count, error, timeout và concurrency.
- Top truy vấn hoặc dashboard chậm.

**Khu vực capacity**

- Compute/memory theo thời gian.
- Model/extract size và growth.
- Queue, throttling và tài nguyên theo workload.

**Khu vực access**

- Authentication failure.
- Permission denied.
- RLS/access filter mismatch.
- Thay đổi nhóm, role và sharing gần đây.

### 10.2. Bộ lọc dashboard

- Environment: Dev, Test, Production.
- Platform: Power BI, Tableau, Looker, Excel/Sheets.
- Workspace/site/project.
- Report/model/data source.
- Owner/team.
- Time range và timezone.
- Severity và incident status.

Không đưa query text, tên khách hàng hoặc thông tin nhạy cảm vào dashboard vận hành cho người xem rộng. Chỉ hiển thị dữ liệu cần thiết để chẩn đoán.

## 11. Thu thập telemetry và chuẩn hóa dữ liệu vận hành

Nên có một bảng sự kiện hoặc mô hình vận hành chuẩn hóa:

| Trường | Mô tả |
|---|---|
| event_time_utc | Thời điểm sự kiện |
| platform | Power BI, Tableau, Looker hoặc spreadsheet |
| environment | Dev, Test, Production |
| resource_type | Pipeline, model, report, query, capacity, user |
| resource_id | ID ổn định của tài nguyên |
| owner | Nhóm chịu trách nhiệm |
| event_type | Refresh, query, access, capacity, storage |
| status | Success, Failed, Warning, Throttled |
| duration_ms | Thời lượng nếu có |
| metric_value | Giá trị đo |
| source_watermark | Mốc dữ liệu nguồn |
| loaded_watermark | Mốc dữ liệu đã nạp |
| error_code | Mã lỗi nếu có |
| correlation_id | Liên kết sự kiện liên quan |

Giữ raw telemetry riêng trước khi chuẩn hóa. Không phải nền tảng nào cũng có cùng field; đừng biến field không tồn tại thành số 0 vì sẽ làm sai dashboard.

### 11.1. Chất lượng của chính dữ liệu monitoring

Monitoring cũng cần được giám sát:

- Collector/API có chạy đúng lịch không?
- Có khoảng trống log không?
- Timestamp có đồng bộ UTC không?
- Có trùng event do retry/at-least-once delivery không?
- Resource ID có được ánh xạ đúng owner không?
- Có sự kiện nào đến muộn không?

Nếu collector ngừng hoạt động, dashboard có thể hiển thị “không có lỗi” dù thực tế không nhận được log. Phải có chỉ số telemetry pipeline health và cảnh báo khi dữ liệu monitoring bị stale.

## 12. Thiết lập cảnh báo có ích

Một cảnh báo nên có:

- Điều kiện kích hoạt.
- Ngưỡng và thời gian duy trì.
- Resource bị ảnh hưởng.
- Mức độ nghiêm trọng.
- Owner/on-call.
- Hướng dẫn kiểm tra ban đầu.
- Link dashboard/runbook.
- Điều kiện đóng hoặc tự phục hồi.

Ví dụ quy tắc minh họa:

| Alert | Điều kiện | Severity |
|---|---|---|
| Refresh missed | Chưa bắt đầu sau deadline + grace period | Warning |
| Refresh failed | Tác vụ quan trọng thất bại | High |
| Freshness breach | Data age vượt SLO trong 2 lần kiểm tra liên tiếp | High |
| Query latency | P95 vượt ngưỡng trong 15 phút và có đủ mẫu | Warning |
| Query error spike | Error rate vượt ngưỡng trên số request tối thiểu | High |
| Capacity pressure | Utilization cao kéo dài kèm queue/throttling | High |
| Storage forecast | Dự báo chạm giới hạn trong thời gian cần xử lý | Warning |
| Access anomaly | Có thay đổi quyền nhạy cảm ngoài change window | Critical |
| Monitoring gap | Collector không gửi heartbeat | High |

Không cảnh báo chỉ vì một request chậm đơn lẻ. Dùng cửa sổ thời gian, số mẫu tối thiểu, mức độ ảnh hưởng và suppression trong maintenance window để giảm alert noise.

### 12.1. Severity và phản hồi

| Mức | Tác động | Phản hồi gợi ý |
|---|---|---|
| Critical | Rò rỉ dữ liệu, truy cập trái phép, nhiều báo cáo điều hành ngừng hoạt động | Kích hoạt incident response ngay |
| High | Báo cáo trọng yếu không cập nhật hoặc nhiều người không truy cập được | On-call xử lý trong ca trực |
| Medium | Một nhóm báo cáo chậm, có workaround | Tạo incident và theo dõi |
| Low | Cảnh báo dung lượng sớm hoặc lỗi đơn lẻ đã tự phục hồi | Ghi nhận và xử lý theo kế hoạch |

Thời gian phản hồi cụ thể phải được tổ chức quy định trong SLA/on-call policy.

## 13. Runbook: refresh thất bại hoặc trễ

**Triệu chứng:** refresh không chạy, chạy thất bại hoặc hoàn tất sau deadline.

Các bước:

1. Xác định report/model/pipeline và run ID bị ảnh hưởng.
2. So sánh scheduled_at, started_at, completed_at và source watermark.
3. Kiểm tra dependency upstream có hoàn tất không.
4. Kiểm tra error code/message, credential và kết nối nguồn.
5. Kiểm tra gateway/Bridge, network và database availability.
6. Kiểm tra thay đổi schema, column type hoặc query gần nhất.
7. Xác định có thể retry an toàn không; tránh chạy trùng tác vụ không idempotent.
8. Sau khi khắc phục, chạy lại tác vụ theo runbook.
9. Đối soát row count, control totals và watermark.
10. Cập nhật incident, nguyên nhân gốc và hành động phòng ngừa.

Không retry liên tục khi chưa biết nguyên nhân. Retry có thể làm tăng tải hoặc tạo dữ liệu trùng nếu pipeline không idempotent.

### 13.1. Refresh thành công nhưng dữ liệu vẫn cũ

Nếu run status là Success nhưng data age hoặc watermark lag vượt SLO:

1. So sánh source watermark, loaded watermark và published_at.
2. Kiểm tra ingestion có nạp đủ partition/batch hay chỉ hoàn tất một phần.
3. Kiểm tra incremental refresh window có bỏ sót bản ghi được cập nhật muộn không.
4. Xác nhận model refresh chạy sau khi upstream ETL và data quality gate hoàn tất.
5. Kiểm tra filter ngày, timezone, clock skew và logic chọn watermark.
6. Đối chiếu số dòng và control totals ở nguồn với dữ liệu đã nạp.
7. Chỉ chạy backfill hoặc refresh lại sau khi xác định phạm vi dữ liệu thiếu và cách chạy an toàn.
8. Xác nhận loaded watermark tiến lên và dashboard hiển thị đúng mốc dữ liệu.

Không sửa timestamp hiển thị để làm báo cáo trông mới hơn. Data-as-of phải phản ánh mốc dữ liệu thực sự đã được nạp và kiểm tra.

## 14. Runbook: truy vấn hoặc dashboard chậm

**Triệu chứng:** P95/P99 tăng, timeout hoặc người dùng phản ánh dashboard chậm.

1. Xác định report, page, visual, filter và thời gian xảy ra.
2. So sánh P50/P95/P99 và số lượng request.
3. Xác định chậm ở render, semantic engine, gateway hay database.
4. Kiểm tra query plan, bytes scanned, partition pruning và join.
5. Kiểm tra concurrency, queue, capacity và throttling.
6. So sánh workload trước/sau release.
7. Kiểm tra cache hit, nhưng xác nhận freshness không bị vi phạm.
8. Thử với filter phổ biến và một filter có cardinality cao.
9. Áp dụng tối ưu hoặc rollback nếu release mới gây suy giảm.
10. Đo lại trên cùng workload để xác nhận cải thiện.

Không kết luận database là nguyên nhân chỉ từ thời gian mở dashboard. Dùng telemetry ở từng lớp để khoanh vùng.

## 15. Runbook: capacity hoặc storage gần giới hạn

**Triệu chứng:** utilization cao, query bị queue/throttle, refresh kéo dài hoặc dung lượng sắp đầy.

1. Xác định thời điểm và tài nguyên chạm ngưỡng.
2. Phân rã workload theo model, report, refresh, query hoặc user nếu có dữ liệu.
3. Kiểm tra tác vụ trùng lịch hoặc refresh không cần thiết.
4. Kiểm tra model/extract tăng bất thường, duplicate snapshot hoặc retention.
5. Xác định truy vấn scan dữ liệu quá rộng.
6. Đánh giá aggregate, incremental refresh, partition và model pruning.
7. Dọn tài nguyên hết hạn theo retention policy đã duyệt.
8. Chỉ tăng capacity sau khi đã xác định nhu cầu và chi phí.
9. Kiểm tra queue, refresh duration và storage forecast sau thay đổi.

Không xóa extract hoặc model chỉ vì dung lượng lớn khi chưa xác định owner, dependency và retention requirement.

## 16. Runbook: người dùng không truy cập được báo cáo

**Triệu chứng:** người dùng không đăng nhập được, thấy access denied hoặc dashboard trống.

1. Xác định user ID, report ID, timestamp và error code.
2. Phân biệt authentication với authorization.
3. Kiểm tra identity provider, MFA, session và license.
4. Kiểm tra workspace/project/folder/app audience.
5. Kiểm tra semantic model/data source permission.
6. Kiểm tra RLS/access filter/user attribute bằng tài khoản test cùng vai trò.
7. Kiểm tra link có trỏ đến đúng môi trường và nội dung còn tồn tại.
8. Kiểm tra credential/gateway nếu lỗi xảy ra khi refresh hoặc query.
9. Cấp quyền qua quy trình được duyệt, không cấp Admin tạm thời để né lỗi.
10. Xác minh bằng tài khoản người dùng đại diện và ghi lại thay đổi.

Nếu nghi ngờ rò rỉ dữ liệu hoặc RLS sai, xử lý như sự cố bảo mật; có thể tạm dừng phân phối báo cáo cho đến khi xác nhận phạm vi an toàn.

## 17. Quan sát vận hành trên Power BI / Microsoft Fabric

Các nguồn thường dùng:

- **Refresh history:** trạng thái, thời gian bắt đầu/kết thúc và chi tiết lỗi refresh của semantic model.
- **Power BI activity log:** hoạt động người dùng và thao tác nội dung; hữu ích để điều tra publish, view, export và thay đổi.
- **On-premises data gateway monitoring:** trạng thái gateway, kết nối và lỗi liên quan đến nguồn private.
- **Fabric Capacity Metrics app:** phân tích mức sử dụng capacity và workload trên Fabric capacity khi được hỗ trợ.
- **Workspace/semantic model settings:** lịch refresh, credentials, parameters và quyền.
- **Microsoft Purview/Entra logs:** bổ sung sự kiện audit, sign-in và thay đổi identity.

Quy trình:

1. Xem refresh history và lấy run/error detail.
2. Đối chiếu watermark của warehouse với watermark trong semantic model.
3. Kiểm tra gateway status và connection credentials.
4. Xem activity log để xác định thay đổi hoặc thao tác người dùng liên quan.
5. Dùng Capacity Metrics app để tìm thời điểm workload tăng, throttling hoặc quá tải nếu dùng Fabric capacity tương thích.
6. Kiểm tra workspace roles, app audience, semantic model permissions và RLS.
7. Sau khi sửa, chạy refresh/test và xác nhận report app hiển thị dữ liệu mới.

RLS trong Power BI giới hạn dữ liệu cho người có workspace role Viewer; Admin, Member và Contributor có quyền chỉnh sửa nội dung không bị giới hạn theo cách người xem Viewer thông thường. Khi kiểm tra RLS, dùng role người xem thực tế.

Tài liệu Microsoft:

- [Configure scheduled refresh](https://learn.microsoft.com/power-bi/connect-data/refresh-scheduled-refresh)
- [Troubleshoot refresh scenarios](https://learn.microsoft.com/power-bi/connect-data/refresh-troubleshooting-refresh-scenarios)
- [Monitor and optimize on-premises data gateway](https://learn.microsoft.com/data-integration/gateway/service-gateway-monitor)
- [Fabric Capacity Metrics app](https://learn.microsoft.com/fabric/enterprise/metrics-app)
- [Track user activities in Power BI](https://learn.microsoft.com/power-bi/enterprise/service-admin-auditing)

## 18. Quan sát vận hành trên Tableau

Các nguồn thường dùng:

- **Background Tasks for Extracts:** theo dõi tác vụ extract refresh và lỗi background job.
- **Background Tasks for Non Extracts:** theo dõi một số tác vụ nền khác.
- **Admin Views:** theo dõi traffic, performance, workbook usage và hoạt động site.
- **Activity Log:** xem sự kiện chi tiết khi deployment/license hỗ trợ.
- **Tableau Bridge client status:** theo dõi kết nối tới nguồn private từ Tableau Cloud.
- **Data source refresh schedules:** kiểm tra full/incremental refresh, thời gian và kết quả.

Quy trình:

1. Kiểm tra Backgrounder queue và tác vụ refresh thất bại.
2. Xác định extract, workbook và data source liên quan.
3. Kiểm tra Bridge client, network và credentials nếu nguồn private.
4. So sánh Live và Extract để xác định chậm ở truy vấn nguồn hay refresh extract.
5. Dùng Admin Views/Activity Log để xác định workbook, user và thời điểm.
6. Kiểm tra project permissions và quyền data source khi người dùng bị access denied.
7. Xác minh refresh và workbook sau khi khắc phục.

Tableau Server và Tableau Cloud có bộ công cụ quản trị khác nhau; một số khả năng log chi tiết phụ thuộc license/edition. Không mặc định mọi site đều có Activity Log hoặc cùng retention.

Tài liệu Tableau:

- [Monitor Extract Refreshes](https://help.tableau.com/current/server/en-us/adminview_background_tasks.htm)
- [Tableau Cloud Admin Views](https://help.tableau.com/current/online/en-us/adminview.htm)
- [Tableau Bridge](https://help.tableau.com/current/online/en-us/to_bridge.htm)
- [Activity Log overview](https://help.tableau.com/current/online/en-us/activity_log_overview.htm)

## 19. Quan sát vận hành trên Looker

Các nguồn thường dùng:

- **System Activity:** query history, user activity, content usage, schedules và performance.
- **Query History:** thời lượng, SQL, trạng thái và chi tiết truy vấn tùy quyền.
- **PDT Event Log:** theo dõi quá trình build persistent derived tables.
- **Schedules / Schedule History:** theo dõi delivery, owner, recipient và lỗi.
- **Database monitoring:** CPU, connection, queue, query plan và warehouse load.

Quy trình:

1. Xác định Explore, dashboard hoặc Look gây chậm.
2. Kiểm tra query history và SQL được sinh ra.
3. Xem database query plan, warehouse queue và connection.
4. Kiểm tra PDT build/rebuild và trigger/datagroup liên quan nếu có.
5. Kiểm tra query result cache và freshness policy.
6. Kiểm tra schedule history, recipient và delivery destination.
7. Kiểm tra model access, user attributes, access filters và folder permissions.
8. Đo lại sau tối ưu và xác nhận không đổi logic KPI.

System Activity hữu ích cho monitoring nhưng không thay thế toàn bộ audit/compliance log. Quyền xem System Activity cần được giới hạn vì có thể hiển thị thông tin truy vấn hoặc filter nhạy cảm.

Tài liệu Looker:

- [System Activity pages](https://docs.cloud.google.com/looker/docs/system-activity-pages)
- [Query History](https://docs.cloud.google.com/looker/docs/query-history)
- [Persistent Derived Tables](https://docs.cloud.google.com/looker/docs/derived-tables)
- [Schedules and deliveries](https://docs.cloud.google.com/looker/docs/scheduling-and-sending-dashboards)

## 20. Quan sát Excel, Power Query và Google Sheets

### 20.1. Excel và Power Query

Theo dõi:

- Query refresh status và lỗi của từng query.
- Connection, credential và nguồn file/database.
- Thời gian refresh và dung lượng workbook/Data Model.
- Query dependency và query chỉ tạo connection.
- Workbook owner và vị trí lưu.
- Refresh khi mở file hoặc refresh theo cơ chế được nền tảng hỗ trợ.

Khi workbook được nạp dữ liệu vào worksheet hoặc Data Model, người dùng có thể đang xem snapshot của lần refresh trước. Không đánh đồng việc file mở được với dữ liệu mới nhất.

### 20.2. Google Sheets

Theo dõi:

- Formula error, connected data refresh và connector status.
- Apps Script executions, trigger failures và quota.
- Owner, sharing permissions và file location.
- Connected Sheets refresh status nếu dùng.
- External data source authorization và credential.

Một trigger chạy dưới tài khoản cá nhân có thể hỏng khi owner bị suspend hoặc mất quyền nguồn. Chuyển ownership hoặc thiết kế automation theo danh tính được tổ chức quản lý; kiểm tra lại trigger sau thay đổi.

Tài liệu Google:

- [Refresh data in Power Query](https://support.microsoft.com/excel/refresh-an-external-data-connection-in-excel)
- [Apps Script quotas and limits](https://developers.google.com/apps-script/guides/services/quotas)
- [Installable Apps Script triggers](https://developers.google.com/apps-script/guides/triggers/installable)
- [Connected Sheets](https://support.google.com/docs/answer/9702507)

## 21. Ví dụ phân tích một ngày vận hành

Giả sử dashboard Sales Performance có các dữ kiện:

| Chỉ số | Kết quả | Mục tiêu minh họa trong ngày |
|---|---:|---:|
| Refresh runs | 10 | 10 lịch dự kiến |
| Refresh success | 9/10 | 10/10 |
| On-time completion | 8/10 | ≥ 9/10 |
| Latest loaded watermark | 07:40 | ≥ 08:00 |
| Current check time | 09:00 | — |
| Query P95 | 6,2 giây | ≤ 5 giây |
| Query error rate | 0,8% | < 1% |
| Capacity peak | 92% | < 85% trong giờ cao điểm |
| Access denied | 12 lần | Điều tra nếu tăng bất thường |

Đánh giá:

1. Refresh success = 9/10 = 90%; thấp hơn mục tiêu 100% trong ví dụ.
2. On-time completion = 8/10 = 80%; thấp hơn mục tiêu 90%.
3. Data age = 09:00 - 07:40 = 80 phút. Nếu freshness SLO là 60 phút thì vi phạm.
4. Query P95 = 6,2 giây, vượt mục tiêu 5 giây.
5. Error rate = 0,8%, đang dưới ngưỡng 1%, nhưng cần tiếp tục theo dõi.
6. Capacity peak = 92%, vượt ngưỡng cảnh báo 85%; kiểm tra queue và throttling để xác định ảnh hưởng thực tế.
7. 12 lần access denied cần phân nhóm theo user, resource và error code; không tự động kết luận là tấn công.

Không cộng các lần refresh độc lập vào một tỷ lệ mà không xác định cùng loại workload, cùng cửa sổ và cùng định nghĩa. Nếu 10 runs gồm nhiều model với SLA khác nhau, cần phân tích riêng theo model hoặc nhóm báo cáo.

## 22. Quy trình xử lý incident và cải tiến

Một incident vận hành nên đi qua các bước:

1. **Detect:** cảnh báo hoặc người dùng báo lỗi.
2. **Triage:** xác định phạm vi, severity, báo cáo và người bị ảnh hưởng.
3. **Contain:** hạn chế tác động, ví dụ tạm dừng subscription sai hoặc ngừng publish dữ liệu không an toàn.
4. **Diagnose:** kiểm tra log, run ID, query history, capacity và thay đổi gần nhất.
5. **Mitigate:** khôi phục dịch vụ hoặc cung cấp workaround được duyệt.
6. **Verify:** xác nhận freshness, số liệu, quyền và hiệu năng.
7. **Communicate:** cập nhật trạng thái và thời gian dự kiến.
8. **Resolve:** đóng incident khi tiêu chí phục hồi đạt.
9. **Review:** tìm nguyên nhân gốc và hành động phòng ngừa.

Post-incident review nên ghi:

- Timeline.
- Báo cáo, user và dữ liệu bị ảnh hưởng.
- Nguyên nhân gốc và yếu tố góp phần.
- Cách phát hiện và thời gian phát hiện.
- Hành động khắc phục.
- Việc cần tự động hóa hoặc cải thiện alert.
- Owner và deadline cho từng hành động.

Không đóng incident chỉ vì dashboard mở lại. Cần xác nhận dữ liệu đúng, refresh không còn thiếu, quyền truy cập an toàn và downstream delivery đã hoạt động.

## 23. Checklist nghiệm thu giám sát BI

### Refresh và freshness

- [ ] Có lịch dự kiến, deadline và grace period?
- [ ] Lưu started_at, completed_at và run ID?
- [ ] Có source watermark và loaded watermark?
- [ ] Tính riêng success rate, on-time rate và data age?
- [ ] Có kiểm tra dependency và late-arriving data?
- [ ] Có cảnh báo refresh miss/failure và freshness breach?

### Query và capacity

- [ ] Có latency theo thao tác và P95/P99 khi đủ mẫu?
- [ ] Có query count, timeout, error và concurrency?
- [ ] Có queue, throttling, CPU/CU và memory?
- [ ] Theo dõi model/extract size và growth?
- [ ] Có phân tích workload trước khi tăng capacity?

### Access và monitoring pipeline

- [ ] Phân loại authentication, authorization, RLS và connection error?
- [ ] Có test bằng tài khoản/role đại diện?
- [ ] Có log actor, resource, timestamp và error code?
- [ ] Có giám sát collector/telemetry heartbeat?
- [ ] Có bảo vệ log và loại bỏ secret khỏi log?

### Vận hành

- [ ] Có dashboard vận hành và owner rõ?
- [ ] Alert có severity, owner, runbook và điều kiện đóng?
- [ ] Có quy trình incident, escalation và post-incident review?
- [ ] Có kiểm tra sau khi khắc phục?
- [ ] Có lưu release/change record liên quan?

**Ghi nhớ:** Vận hành BI tốt cần biết dữ liệu mới đến đâu, truy vấn mất bao lâu, tài nguyên còn bao nhiêu và người dùng có đúng quyền hay không. Hãy đo các tín hiệu này theo cùng định nghĩa và cửa sổ thời gian, cảnh báo theo tác động nghiệp vụ, rồi xử lý bằng runbook có bằng chứng. Một dashboard vận hành đáng tin cậy cũng phải tự giám sát nguồn telemetry của chính nó.

**Tài liệu tham khảo chính thức:**

- [Power BI scheduled refresh](https://learn.microsoft.com/power-bi/connect-data/refresh-scheduled-refresh)
- [Power BI refresh troubleshooting](https://learn.microsoft.com/power-bi/connect-data/refresh-troubleshooting-refresh-scenarios)
- [On-premises data gateway monitoring](https://learn.microsoft.com/data-integration/gateway/service-gateway-monitor)
- [Fabric Capacity Metrics app](https://learn.microsoft.com/fabric/enterprise/metrics-app)
- [Tableau Background Tasks for Extracts](https://help.tableau.com/current/server/en-us/adminview_background_tasks.htm)
- [Tableau Cloud Admin Views](https://help.tableau.com/current/online/en-us/adminview.htm)
- [Tableau Bridge](https://help.tableau.com/current/online/en-us/to_bridge.htm)
- [Looker System Activity](https://docs.cloud.google.com/looker/docs/system-activity-pages)
- [Looker Query History](https://docs.cloud.google.com/looker/docs/query-history)
- [Looker Persistent Derived Tables](https://docs.cloud.google.com/looker/docs/derived-tables)
- [Excel external data connections](https://support.microsoft.com/excel/refresh-an-external-data-connection-in-excel)
- [Google Apps Script quotas](https://developers.google.com/apps-script/guides/services/quotas)
- [Connected Sheets](https://support.google.com/docs/answer/9702507)
