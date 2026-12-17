# Phân tích sự cố lặp lại và cải tiến quy trình vận hành

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt incident, problem, known error và change trong vận hành BI.
2. Nhận diện sự cố lặp lại qua incident log, cảnh báo, refresh history và phản hồi người dùng.
3. Phân tích tần suất, thời gian gián đoạn, phạm vi ảnh hưởng và xu hướng theo nguyên nhân.
4. Dùng Pareto, 5 Whys, sơ đồ xương cá và timeline để tìm nguyên nhân hệ thống.
5. Phân biệt khôi phục dịch vụ với loại bỏ nguyên nhân gốc.
6. Thiết kế problem record, known-error record và action plan có owner, deadline, mức ưu tiên.
7. Cải tiến runbook, monitoring, alert, retry, orchestration, credentials và data quality gates.
8. Đo hiệu quả bằng MTTA, time to restore, recurrence rate, freshness SLO và các chỉ số vận hành.
9. Tổ chức post-incident review theo hướng không đổ lỗi và theo dõi hành động đến khi hoàn tất.
10. Xây dựng vòng lặp cải tiến liên tục cho hệ thống báo cáo và dữ liệu.

## 1. Vì sao cần phân tích sự cố lặp lại?

Một dashboard có thể được khôi phục sau mỗi lần refresh lỗi, nhưng nếu nguyên nhân vẫn còn thì sự cố sẽ quay lại. Ví dụ, mỗi tháng nhóm vận hành lại đăng nhập bằng tài khoản cá nhân để sửa credential hết hạn. Báo cáo hoạt động trở lại, nhưng quy trình vẫn phụ thuộc vào một người và sự cố sẽ lặp lại khi token hết hạn lần sau.

Trong vận hành Business Intelligence (BI), sự cố lặp lại thường xuất hiện ở:

- Kết nối nguồn, gateway/bridge và credentials.
- Pipeline ingestion, CDC, schema drift và dữ liệu đến muộn.
- Refresh schedule, dependency và watermark.
- Chất lượng dữ liệu, khóa trùng, thiếu bản ghi hoặc sai mapping.
- Semantic model, metric formula, join fanout và filter context.
- RLS/CLS, group membership và quyền service account.
- Hiệu năng query, concurrency, capacity và cache.
- Excel workbook, external links, query refresh và file ownership.

Xử lý từng incident giúp khôi phục hoạt động trước mắt. Phân tích sự cố lặp lại giúp tìm ra yếu tố khiến incident tái diễn và thay đổi cách vận hành để giảm khả năng xảy ra lần nữa.

Phạm vi module BUSINESS_INTELLIGENCE là: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Vì vậy, cải tiến vận hành phải bảo đảm báo cáo ổn định, dữ liệu đáng tin cậy, quyền truy cập đúng và KPI nhất quán.

## 2. Phân biệt incident, problem, known error và change

Các khái niệm này liên quan nhưng phục vụ mục đích khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ BI |
|---|---|---|
| Incident | Sự kiện làm gián đoạn hoặc suy giảm dịch vụ | Refresh Sales dataset thất bại, dashboard stale |
| Problem | Nguyên nhân hoặc nhóm nguyên nhân đứng sau một hay nhiều incident | Credential do người dùng cá nhân sở hữu thường xuyên hết hạn |
| Known error | Problem đã được phân tích, có nguyên nhân hoặc workaround đã biết | Gateway driver không tương thích sau một kiểu nâng cấp |
| Change | Thay đổi có kiểm soát nhằm sửa lỗi hoặc cải thiện hệ thống | Chuyển datasource sang service identity và secret rotation |

Một incident có thể được giải quyết bằng workaround trong khi problem vẫn mở. Ví dụ, thay credential thủ công giúp refresh chạy lại nhưng chưa loại bỏ việc credential phụ thuộc tài khoản cá nhân.

### 2.1. Khi nào tạo problem record?

Nên tạo problem record khi có một trong các dấu hiệu:

- Cùng triệu chứng hoặc nguyên nhân xuất hiện nhiều lần.
- Một incident nghiêm trọng có khả năng tái diễn.
- Workaround tốn nhiều thao tác hoặc phụ thuộc một cá nhân.
- Nhiều report/model cùng chịu một lỗi nguồn hoặc nền tảng.
- Có xu hướng tăng về tần suất, thời gian khôi phục hoặc số người bị ảnh hưởng.
- Một thay đổi nhỏ thường xuyên gây lỗi ở production.

Không cần đợi đủ ba hay năm lần mới mở problem. Một lỗi có tác động lớn hoặc có rủi ro dữ liệu/bảo mật cao cần được điều tra ngay cả khi mới xảy ra một lần.

## 3. Xây dựng dữ liệu đầu vào cho phân tích sự cố

Không thể phân tích xu hướng nếu incident log chỉ ghi “report lỗi” hoặc “đã fix”. Mỗi sự cố cần dữ liệu đủ nhất quán để nhóm có thể nhóm, so sánh và truy nguyên.

### 3.1. Trường thông tin tối thiểu

| Trường | Nội dung |
|---|---|
| Incident ID | Mã duy nhất |
| Opened/Detected At | Thời điểm phát hiện |
| Acknowledged At | Thời điểm có người tiếp nhận |
| Restored At | Thời điểm dịch vụ trở lại mức chấp nhận được |
| Resolved At | Thời điểm xử lý hoàn tất |
| Service/Asset | Dashboard, semantic model, pipeline hoặc datasource |
| Environment | Production, UAT hoặc Development |
| Severity/Priority | Mức độ và thứ tự xử lý |
| Symptom | Triệu chứng người dùng hoặc monitoring ghi nhận |
| Category | Connection, refresh, data quality, semantic, security, performance |
| Suspected/Confirmed Cause | Nguyên nhân nghi ngờ/đã xác nhận |
| Workaround | Cách khôi phục tạm thời |
| Resolution | Cách xử lý |
| Impact | Người dùng, báo cáo, kỳ dữ liệu và quyết định bị ảnh hưởng |
| Data Range | Khoảng dữ liệu bị thiếu hoặc sai |
| Owner | Người chịu trách nhiệm |
| Related Problem/Change | Liên kết problem và change record |
| Evidence | Log, query ID, refresh ID, screenshot đã che dữ liệu nhạy cảm |

Nên lưu thời gian theo một chuẩn nhất quán, có timezone rõ ràng. Nếu dashboard phục vụ Việt Nam nhưng log gateway lưu UTC, cần chuyển đổi đúng trước khi tính thời gian phản hồi hoặc thời gian gián đoạn.

### 3.2. Chuẩn hóa taxonomy

Một taxonomy tham khảo:

| Nhóm | Mã | Ví dụ |
|---|---|---|
| Connection | CONN | DNS, firewall, TLS, gateway, driver |
| Identity/Credential | AUTH | OAuth expiry, service principal, secret rotation |
| Ingestion | ING | CDC gap, duplicate event, schema drift |
| Data Quality | DQ | Null, duplicate key, invalid value, reconciliation |
| Refresh/Orchestration | REF | Schedule, dependency, timeout, watermark |
| Semantic/Metric | SEM | Join fanout, DAX, LookML, Tableau calculation |
| Security | SEC | RLS/CLS, access group, export permission |
| Performance | PERF | Query latency, concurrency, capacity |
| Client/Workbook | CLIENT | Excel link, Power Query, cache, ownership |

Mỗi incident nên có một category chính và có thể thêm secondary tags. Không tạo category mới cho mọi sự cố nhỏ vì taxonomy sẽ trở nên khó phân tích. Khi cần thêm nhóm, Data/BI Operations Owner phải thống nhất định nghĩa và cách sử dụng.

### 3.3. Tách symptom, cause và resolution

Ví dụ:

- Symptom: Sales dashboard không cập nhật trước 07:00.
- Cause: upstream ingestion hoàn tất muộn vì source API throttling và không có readiness gate.
- Workaround: chạy lại refresh sau khi nguồn hoàn tất.
- Resolution: điều phối theo trạng thái upstream, bổ sung backoff và cảnh báo trễ.

Nếu ghi cause là “refresh failed”, nhóm sẽ chỉ mô tả lại triệu chứng mà không giải thích vì sao nó xảy ra.

## 4. Đo tần suất và tác động

Số incident đơn thuần không phản ánh đầy đủ mức độ nghiêm trọng. Cần xem đồng thời tần suất, thời gian khôi phục, số người dùng bị ảnh hưởng và rủi ro dữ liệu.

### 4.1. Các phép đo cơ bản

- **Incident count:** số sự cố trong kỳ.
- **Affected users:** số người dùng hoặc nhóm bị ảnh hưởng.
- **Affected assets:** số report/model/pipeline bị ảnh hưởng.
- **Time to acknowledge:** thời gian từ phát hiện tới tiếp nhận.
- **Time to restore:** thời gian từ phát hiện tới khi dịch vụ trở lại mức sử dụng chấp nhận được.
- **Time to resolve:** thời gian từ phát hiện tới khi nguyên nhân được xử lý hoàn tất.
- **Recurrence count:** số lần một problem hoặc cause tái diễn.
- **Data impact window:** khoảng thời gian dữ liệu thiếu, sai hoặc stale.

Trong tài liệu này, MTTR được hiểu là Mean Time to Restore. Một số tổ chức dùng MTTR với nghĩa Mean Time to Resolve; khi báo cáo cần ghi rõ định nghĩa để tránh so sánh sai.

### 4.2. Công thức

\[
\text{MTTA} =
\frac{\sum(\text{Acknowledged At}-\text{Detected At})}
{\text{Số incident được tiếp nhận}}
\]

\[
\text{Mean Time to Restore} =
\frac{\sum(\text{Restored At}-\text{Detected At})}
{\text{Số incident đã khôi phục}}
\]

\[
\text{Recurrence Rate} =
\frac{\text{Incident tái diễn thuộc problem đã biết}}
{\text{Tổng incident trong kỳ}}\times 100\%
\]

Recurrence rate chỉ có ý nghĩa nếu problem/cause được liên kết nhất quán. Không thể tính chính xác nếu mỗi lần xảy ra cùng một lỗi lại được ghi thành một category khác.

### 4.3. Không dùng trung bình một mình

MTTR trung bình có thể bị kéo lên bởi một incident rất dài hoặc che khuất nhiều lỗi nhỏ. Nên xem thêm:

- Median restore time.
- P90/P95 restore time.
- Số incident vượt SLA.
- Thời gian mất dịch vụ theo từng severity.
- Số giờ dữ liệu stale hoặc sai.
- Thời gian người dùng không thể hoàn thành công việc.

Đối với BI, một dashboard có thể vẫn mở được nhưng dữ liệu sai. Vì vậy, availability cần được phân biệt với data correctness và freshness.

## 5. Phân tích Pareto để chọn vấn đề ưu tiên

Pareto giúp xác định một số nhóm nguyên nhân đóng góp phần lớn tần suất hoặc tác động. Đây là công cụ sắp thứ tự điều tra, không phải quy luật bảo đảm mọi hệ thống đều có phân bố 80/20.

Ví dụ dữ liệu giả lập trong một tháng:

| Nhóm nguyên nhân | Số incident | Thời gian khôi phục trung bình (phút) | Tổng phút |
|---|---:|---:|---:|
| Credential hết hạn | 8 | 35 | 280 |
| Nguồn cập nhật trễ | 6 | 55 | 330 |
| Schema drift | 4 | 110 | 440 |
| Duplicate CDC load | 3 | 90 | 270 |
| RLS mapping sai | 2 | 40 | 80 |
| **Tổng** | **23** | — | **1.400** |

Tổng thời gian khôi phục là 1.400 phút, tương đương 23 giờ 20 phút. Thời gian khôi phục trung bình theo bảng là:

\[
1.400/23 \approx 60,9\text{ phút/incident}
\]

### 5.1. Pareto theo tần suất

Ba nhóm đầu theo số lần xảy ra là Credential hết hạn, Nguồn cập nhật trễ và Schema drift:

\[
(8+6+4)/23 \times 100\% \approx 78,3\%
\]

Ba nhóm này chiếm khoảng 78,3% số incident.

### 5.2. Pareto theo thời gian khôi phục

Nếu sắp xếp theo tổng phút:

1. Schema drift: 440 phút.
2. Nguồn cập nhật trễ: 330 phút.
3. Credential hết hạn: 280 phút.
4. Duplicate CDC load: 270 phút.
5. RLS mapping sai: 80 phút.

Ba nhóm đầu chiếm:

\[
(440+330+280)/1.400 \times 100\% = 75\%
\]

Thứ tự ưu tiên theo thời gian tác động khác thứ tự theo tần suất. Schema drift xảy ra ít hơn credential expiry nhưng mỗi lần mất nhiều thời gian hơn. Nhóm vận hành nên kết hợp tần suất, tác động nghiệp vụ, rủi ro dữ liệu và chi phí sửa để quyết định.

### 5.3. Truy vấn Pareto từ incident log

Ví dụ BigQuery SQL dưới đây tính đồng thời thứ hạng theo số lần xảy ra và tổng thời gian khôi phục. Bảng incident_log giả định có một dòng cho mỗi incident đã khôi phục.

~~~sql
WITH by_cause AS (
  SELECT
    primary_cause,
    COUNT(*) AS incident_count,
    AVG(TIMESTAMP_DIFF(restored_at, detected_at, MINUTE))
      AS avg_restore_minutes,
    SUM(TIMESTAMP_DIFF(restored_at, detected_at, MINUTE))
      AS total_restore_minutes
  FROM bi_ops.incident_log
  WHERE detected_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
    AND restored_at IS NOT NULL
  GROUP BY primary_cause
),
ranked AS (
  SELECT
    *,
    RANK() OVER (ORDER BY incident_count DESC) AS frequency_rank,
    SAFE_DIVIDE(
      SUM(incident_count) OVER (
        ORDER BY incident_count DESC, primary_cause
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
      ),
      SUM(incident_count) OVER ()
    ) AS cumulative_frequency_share,
    RANK() OVER (ORDER BY total_restore_minutes DESC) AS impact_rank,
    SAFE_DIVIDE(
      SUM(total_restore_minutes) OVER (
        ORDER BY total_restore_minutes DESC, primary_cause
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
      ),
      SUM(total_restore_minutes) OVER ()
    ) AS cumulative_impact_share
  FROM by_cause
)
SELECT *
FROM ranked
ORDER BY impact_rank, primary_cause;
~~~

Thay tên bảng, cột và khoảng thời gian theo hệ thống thực tế. Cần chuẩn hóa primary_cause trước khi chạy; nếu cùng một nguyên nhân được ghi bằng nhiều nhãn khác nhau, kết quả Pareto sẽ bị chia nhỏ. Truy vấn chỉ tính incident đã khôi phục; incident còn mở phải được theo dõi riêng để không bị hiểu nhầm là không có tác động.

## 6. Tìm nguyên nhân hệ thống, không dừng ở workaround

Một problem có thể có nhiều yếu tố đóng góp. RCA (Root Cause Analysis) cần giải thích cơ chế khiến lỗi xảy ra và vì sao các kiểm soát hiện tại không ngăn được hoặc không phát hiện sớm.

### 6.1. 5 Whys

Ví dụ: dashboard Sales không cập nhật đúng giờ.

1. Vì sao dashboard stale? Vì refresh bắt đầu trước khi mart hoàn tất.
2. Vì sao refresh bắt đầu sớm? Vì lịch được đặt theo giờ cố định, không phụ thuộc trạng thái pipeline.
3. Vì sao không có readiness check? Vì orchestration chỉ theo lịch, không có dependency gate.
4. Vì sao chưa xây dependency gate? Vì SLA chỉ mô tả thời điểm dashboard cần sẵn sàng, chưa mô tả điều kiện dữ liệu nguồn.
5. Vì sao SLA thiếu điều kiện? Vì Data Owner, Data Engineer và BI Owner chưa cùng thống nhất hợp đồng freshness end-to-end.

Nguyên nhân hệ thống không phải “người vận hành quên chạy lại refresh”. Cần cải tiến dependency orchestration, freshness contract và cảnh báo.

### 6.2. Sơ đồ xương cá

Nhóm nguyên nhân theo các nhánh:

- **People:** quyền sở hữu không rõ, thiếu đào tạo, phụ thuộc một cá nhân.
- **Process:** không có change review, runbook lỗi thời, không có escalation.
- **Technology:** gateway, driver, capacity, timeout hoặc connector.
- **Data:** schema drift, duplicate, late-arriving, mapping và grain.
- **Measurement:** SLI/SLO không rõ, alert threshold sai, thiếu data freshness metric.
- **Governance:** owner, access policy, retention hoặc approval chưa đầy đủ.

Không dùng sơ đồ xương cá để liệt kê mọi khả năng rồi kết luận. Mỗi giả thuyết phải có phép kiểm tra hoặc bằng chứng xác nhận/bác bỏ.

### 6.3. Timeline và causal chain

Với incident nghiêm trọng, lập timeline:

| Thời điểm | Sự kiện | Bằng chứng |
|---|---|---|
| 05:00 | Source API bắt đầu trả 429 | API log |
| 05:15 | Ingestion retry liên tục | Orchestrator log |
| 06:00 | Mart chưa hoàn tất | Pipeline status |
| 06:10 | Semantic refresh bắt đầu theo lịch | Refresh history |
| 06:18 | Refresh thành công nhưng dữ liệu thiếu | Row count/freshness |
| 07:00 | Dashboard được người dùng mở | Access log |
| 07:12 | Monitoring phát hiện freshness vượt SLA | Alert event |

Timeline giúp xác định thứ tự nguyên nhân và tác động. Trong ví dụ, refresh success không đồng nghĩa nguồn đã đầy đủ.

### 6.4. Phân biệt nguyên nhân gốc và yếu tố góp phần

- **Root cause:** điều kiện hệ thống nếu được loại bỏ sẽ ngăn chuỗi sự kiện cụ thể.
- **Contributing factor:** yếu tố làm tăng khả năng hoặc mức độ tác động.
- **Detection gap:** vì sao monitoring không phát hiện trước người dùng.
- **Recovery gap:** vì sao khôi phục mất nhiều thời gian.

Ví dụ, schema drift là root cause của lỗi transform; thiếu schema contract là contributing factor; không có alert cho rejected rows là detection gap; không có runbook backfill là recovery gap.

## 7. Problem management và known-error database

### 7.1. Problem record

Một problem record nên có:

- Problem ID và liên kết các Incident ID.
- Mô tả triệu chứng lặp lại.
- Phạm vi asset, user và dữ liệu.
- Tần suất, thời gian tác động và xu hướng.
- Root cause và contributing factors.
- Workaround hiện tại.
- Permanent corrective action.
- Owner, priority, due date.
- Risk nếu chưa xử lý.
- Test chứng minh đã khắc phục.

### 7.2. Known error và workaround

Nếu chưa thể sửa triệt để, ghi known error:

| Trường | Nội dung |
|---|---|
| Known Error ID | KE-014 |
| Problem | Refresh lỗi khi credential của datasource hết hạn |
| Trigger | OAuth token hết hạn |
| Impact | Dataset không cập nhật |
| Workaround | Owner được ủy quyền xác thực lại theo runbook |
| Permanent fix | Chuyển sang identity do tổ chức quản lý và quy trình rotate |
| Risk | Workaround có thể không dùng được khi owner vắng mặt |
| Review date | Ngày rà soát tiếp theo |

Workaround cần có giới hạn, người được phép thực hiện và bước xác minh. Không lưu mật khẩu/token trong known-error record.

### 7.3. Chọn hành động khắc phục

Ưu tiên hành động theo:

1. Mức giảm rủi ro và tác động.
2. Khả năng ngăn tái diễn.
3. Phạm vi hệ thống được cải thiện.
4. Thời gian triển khai.
5. Chi phí và phụ thuộc.
6. Khả năng kiểm chứng hiệu quả.

Một thay đổi nhỏ như thêm freshness alert có thể giảm thời gian phát hiện ngay, trong khi chuyển toàn bộ credential sang workload identity có thể cần dự án lớn hơn. Có thể triển khai biện pháp giảm thiểu trước, sau đó hoàn thành permanent fix theo lộ trình có owner.

## 8. Cải tiến các quy trình BI thường gặp

### 8.1. Credential và kết nối

Sự cố lặp lại:

- OAuth token hết hạn.
- Gateway service chạy bằng tài khoản cá nhân.
- Driver khác version giữa các máy.
- Network allowlist không cập nhật khi đổi endpoint.

Cải tiến:

- Dùng service identity hoặc workload identity được tổ chức quản lý khi nền tảng hỗ trợ.
- Quản lý secret trong secret manager.
- Ghi owner, scope và lịch rotate.
- Theo dõi thời hạn credential và cảnh báo trước.
- Chuẩn hóa driver/connector version.
- Có connection test tự động từ đúng runtime.
- Tài liệu hóa quy trình rotate và rollback.

### 8.2. Ingestion, CDC và data quality

Sự cố lặp lại:

- Duplicate do retry.
- Event đến sai thứ tự.
- Schema drift làm parser loại bản ghi.
- Delete event bị bỏ qua.
- Late-arriving records nằm ngoài refresh window.

Cải tiến:

- Idempotency key và deduplication rule.
- Source sequence/event timestamp cùng ingestion timestamp.
- Schema contract và compatibility check.
- Dead-letter queue hoặc rejected-record table.
- Watermark, overlap và checkpoint cập nhật sau commit.
- Reconciliation row count và business totals.
- Backfill runbook có giới hạn phạm vi và audit trail.

### 8.3. Refresh orchestration

Sự cố lặp lại:

- Downstream refresh chạy trước upstream.
- Retry gây tải tăng hoặc tạo dữ liệu lặp.
- Lịch chạy trùng nhau.
- Refresh timeout trong giờ cao điểm.

Cải tiến:

- Dependency graph và readiness gate.
- Retry có exponential backoff và jitter cho lỗi transient.
- Không retry vô hạn lỗi cấu hình/permission.
- Giới hạn concurrency và tách workload.
- Refresh theo trạng thái dữ liệu thay vì chỉ theo đồng hồ khi phù hợp.
- Kiểm tra watermark và data completeness trước khi công bố.

### 8.4. Semantic model và metric

Sự cố lặp lại:

- Join fanout làm doanh thu tăng.
- Measure khác nhau giữa các dashboard.
- Filter context hoặc date relationship không nhất quán.
- Metric thay đổi nhưng người dùng không được thông báo.

Cải tiến:

- Metric contract có owner, grain, date field và inclusion/exclusion.
- Test khóa, cardinality và relationship.
- Dùng semantic model dùng chung cho KPI chuẩn.
- Regression tests cho measure và các dimension quan trọng.
- Versioning và change review cho breaking semantic changes.
- Reconciliation theo cùng kỳ, timezone và currency.

### 8.5. Security và quyền

Sự cố lặp lại:

- User chuyển phòng ban nhưng group cũ còn tồn tại.
- RLS mapping không cập nhật.
- Service account có quyền rộng.
- Export hoặc subscription gửi nhầm người nhận.

Cải tiến:

- Identity lifecycle đồng bộ với HR/IAM.
- Rà soát group membership định kỳ.
- Test positive/negative bằng persona đại diện.
- Least privilege cho service account.
- Review recipients và owner của subscription.
- Audit export, API và embedded access.

### 8.6. Performance và capacity

Sự cố lặp lại:

- Query chậm khi volume tăng.
- Dashboard quá nhiều visual hoặc truy vấn lặp.
- Extract/PDT build cạnh tranh với refresh khác.
- Capacity quá tải vào giờ báo cáo.

Cải tiến:

- Theo dõi query duration, concurrency và resource usage.
- Xác định query/visual có tác động lớn nhất.
- Tối ưu grain, partition, index hoặc aggregate phù hợp.
- Dùng cache có chủ đích và hiển thị freshness.
- Phân lịch workload nặng.
- Đặt ngưỡng cảnh báo trước khi người dùng bị ảnh hưởng.

## 9. Runbook, automation và phòng ngừa

### 9.1. Runbook tốt phải làm được gì?

Runbook cần giúp người trực có thể:

- Nhận biết triệu chứng và mức độ.
- Xác định dashboard/model/pipeline bị ảnh hưởng.
- Kiểm tra trạng thái dependency.
- Tìm log, refresh ID, query ID và watermark.
- Thực hiện workaround được phép.
- Xác minh dữ liệu sau khôi phục.
- Escalate đúng owner.
- Ghi lại kết quả và thời điểm.

Runbook không nên chứa secret, token hoặc mật khẩu. Các thao tác có rủi ro như replay dữ liệu, xóa partition hoặc thay đổi quyền cần ghi rõ điều kiện và phê duyệt.

### 9.2. Tự động hóa có kiểm soát

Có thể tự động:

- Kiểm tra endpoint và datasource health.
- Cảnh báo credential sắp hết hạn.
- Kiểm tra upstream readiness trước refresh.
- So sánh row count và watermark.
- Phát hiện duplicate key hoặc freshness vượt SLA.
- Tạo incident ticket từ alert.
- Chạy lại batch idempotent khi lỗi transient.
- Đính kèm query ID, refresh ID và log reference.

Không tự động retry vô hạn hoặc tự sửa dữ liệu production khi chưa có điều kiện an toàn. Tác vụ destructive, backfill lớn và thay đổi quyền cần approval phù hợp.

### 9.3. Alert phải gắn với hành động

Một alert hữu ích có:

- Tín hiệu và ngưỡng rõ ràng.
- Asset và mức độ ảnh hưởng.
- Owner/rotation nhận cảnh báo.
- Runbook liên quan.
- Hành động tiếp theo.
- Điều kiện đóng hoặc chuyển severity.

Nếu alert không yêu cầu hành động hoặc không có owner, nó có thể tạo alert fatigue. Rà soát alert định kỳ để loại cảnh báo trùng, cảnh báo không còn phù hợp và ngưỡng quá nhạy.

## 10. Đo hiệu quả cải tiến

Không kết thúc problem chỉ vì đã merge code hoặc cập nhật runbook. Cần đo xem sự cố có giảm sau thay đổi không.

### 10.1. Chỉ số vận hành nên theo dõi

| Chỉ số | Cách hiểu |
|---|---|
| Incident count | Số incident theo kỳ và category |
| Repeat incident rate | Tỷ lệ incident thuộc problem đã biết |
| MTTA | Thời gian trung bình từ phát hiện đến tiếp nhận |
| Mean Time to Restore | Thời gian trung bình để khôi phục dịch vụ |
| P90 restore time | 90% incident được khôi phục trong khoảng thời gian này hoặc thấp hơn |
| Freshness SLO attainment | Tỷ lệ kỳ/batch đạt cam kết freshness |
| Refresh success rate | Tỷ lệ lần refresh hoàn tất thành công |
| Data quality pass rate | Tỷ lệ test chất lượng đạt theo mức severity |
| Change failure rate | Tỷ lệ thay đổi gây incident hoặc rollback |
| Alert actionability | Tỷ lệ alert dẫn tới hành động hợp lệ |

### 10.2. SLI và SLO cho BI

- **SLI (Service Level Indicator):** số đo phản ánh chất lượng dịch vụ.
- **SLO (Service Level Objective):** mục tiêu cho SLI trong một khoảng thời gian.
- **SLA (Service Level Agreement):** cam kết dịch vụ chính thức với người sử dụng hoặc đối tác.

Ví dụ SLI/SLO nội bộ:

| SLI | SLO minh họa |
|---|---|
| Daily Sales data freshness | 95% ngày làm việc có dữ liệu trước 07:00 |
| Refresh completion | 99% lịch refresh hoàn tất trong cửa sổ quy định |
| Dashboard availability | 99,5% trong giờ vận hành |
| Critical reconciliation | 100% kỳ phát hành phải PASS trước khi công bố |

Đây là ví dụ để thiết kế mục tiêu, không phải SLA mặc định cho mọi tổ chức. Metric Owner và BI Service Owner cần phê duyệt mục tiêu dựa trên mức độ quan trọng, khả năng nguồn và chi phí vận hành.

### 10.3. Error budget

Nếu SLO freshness là 95% trong 20 ngày làm việc, ngân sách không đạt là:

\[
20 \times (1-0,95)=1\text{ ngày}
\]

Nếu có hai ngày không đạt, nhóm đã vượt error budget của kỳ. Khi đó cần ưu tiên độ ổn định, giảm thay đổi rủi ro hoặc xử lý nguyên nhân nền trước khi bổ sung tính năng mới.

Error budget không cho phép cố ý để dữ liệu sai. Với kiểm soát tài chính, bảo mật hoặc correctness gate, một lỗi Critical có thể phải chặn phát hành ngay dù SLO tổng thể vẫn còn ngân sách.

## 11. Post-incident review không đổ lỗi

Post-incident review tập trung vào cách hệ thống, quy trình và thông tin tương tác dẫn tới kết quả. Mục tiêu là cải thiện khả năng phòng ngừa, phát hiện và khôi phục.

### 11.1. Câu hỏi review

1. Điều gì đã xảy ra và người dùng bị ảnh hưởng ra sao?
2. Monitoring phát hiện khi nào? Người dùng phát hiện khi nào?
3. Timeline và dependency thực tế là gì?
4. Điều gì giúp khôi phục nhanh?
5. Điều gì làm kéo dài thời gian xử lý?
6. Kiểm soát nào thiếu hoặc không hoạt động?
7. Có workaround nào đang che giấu problem?
8. Hành động nào ngăn tái diễn?
9. Làm sao đo được hành động đã hiệu quả?

### 11.2. Không dùng ngôn ngữ đổ lỗi

Tránh kết luận:

- “Người trực quên kiểm tra.”
- “Developer làm sai.”
- “Người dùng filter nhầm.”

Hãy hỏi vì sao quy trình cho phép sai sót đó xảy ra và vì sao không phát hiện sớm:

- Vì sao checklist không nhắc tới credential expiry?
- Vì sao quyền được cấp trực tiếp mà không qua group review?
- Vì sao visual cho phép chọn một filter không tương thích với metric?
- Vì sao pipeline không chặn publish khi reconciliation chưa hoàn tất?

Điều này không loại bỏ trách nhiệm cá nhân. Nó giúp phân tích có bằng chứng và tìm biện pháp kiểm soát hiệu quả thay vì chỉ yêu cầu mọi người cẩn thận hơn.

### 11.3. Action item phải cụ thể

Mỗi action item cần:

- Mô tả thay đổi.
- Owner duy nhất.
- Due date.
- Priority.
- Dependency.
- Bằng chứng hoàn tất.
- Chỉ số xác nhận hiệu quả.

“Cải thiện monitoring” là quá mơ hồ. “Thêm alert khi source watermark trễ hơn SLA 20 phút, gửi BI On-call và Data Owner, liên kết runbook REF-003” là hành động có thể kiểm chứng.

## 12. Quản lý thay đổi và triển khai cải tiến

Một fix có thể tạo incident mới nếu không đánh giá downstream impact.

### 12.1. Quy trình change

1. Mô tả problem và root cause.
2. Đề xuất giải pháp và phạm vi ảnh hưởng.
3. Đánh giá rủi ro dữ liệu, bảo mật và downtime.
4. Tạo test plan và rollback plan.
5. Review bởi owner liên quan.
6. Triển khai Development/Test.
7. Chạy unit, integration, reconciliation và access tests.
8. Phát hành theo cửa sổ được duyệt.
9. Theo dõi sau release.
10. Đóng problem khi có bằng chứng hiệu quả.

### 12.2. Ưu tiên theo mức rủi ro

| Mức | Ví dụ | Cách xử lý |
|---|---|---|
| P1 | Lộ dữ liệu, KPI tài chính sai nghiêm trọng, dashboard điều hành không khả dụng | Chặn ảnh hưởng, xử lý khẩn cấp và review sau incident |
| P2 | Refresh quan trọng trễ, một domain báo cáo không dùng được | Ưu tiên trong chu kỳ vận hành gần nhất |
| P3 | Một nhóm report phụ có lỗi và có workaround | Lập kế hoạch sửa |
| P4 | Cải thiện tài liệu hoặc alert không ảnh hưởng trực tiếp | Đưa vào backlog |

Severity và priority không đồng nghĩa. Severity mô tả mức ảnh hưởng; priority mô tả thứ tự xử lý theo tác động, phụ thuộc và nguồn lực.

### 12.3. Theo dõi sau change

Trong khoảng theo dõi sau triển khai:

- Xác minh alert mới phát hiện đúng tín hiệu.
- Xác minh workaround cũ không còn cần thiết.
- So sánh incident count và restore time với baseline.
- Kiểm tra downstream dashboard và refresh schedule.
- Xác nhận không phát sinh lỗi mới.
- Ghi lại quyết định đóng hoặc mở lại problem.

Không đóng problem ngay khi change được deploy. Hãy đợi đủ chu kỳ refresh hoặc đủ số lần vận hành để có bằng chứng.

## 13. Ví dụ cải tiến một problem lặp lại

Problem: Sales dataset thường stale vào buổi sáng.

**Hiện trạng**

- Nguồn API đôi lúc phản hồi chậm.
- Ingestion retry theo lịch cố định.
- Mart transform chạy theo giờ tĩnh.
- Power BI refresh chạy lúc 06:00 bất kể mart đã hoàn tất hay chưa.
- Monitoring chỉ cảnh báo khi refresh thất bại, không cảnh báo dữ liệu stale.

**Nguyên nhân hệ thống**

- Không có dependency gate giữa ingestion, mart và semantic refresh.
- SLA chỉ đo thời điểm refresh job hoàn tất, chưa đo source watermark.
- Retry không dùng backoff và không phân biệt lỗi transient với lỗi cấu hình.

**Giải pháp**

1. Thêm readiness check cho source batch.
2. Dùng retry có exponential backoff cho lỗi transient.
3. Chỉ chạy mart transform khi ingestion checkpoint đã commit.
4. Chỉ refresh semantic model khi mart quality tests PASS.
5. Ghi data-as-of và source watermark riêng.
6. Cảnh báo khi freshness sắp vượt SLA.
7. Có runbook cho late source và backfill.

**Tiêu chí xác nhận**

- Không refresh downstream khi upstream chưa sẵn sàng.
- Refresh history và source watermark được lưu.
- Critical quality tests chạy trước khi công bố.
- Freshness SLO được đo qua nhiều chu kỳ vận hành.
- Không phát sinh duplicate khi retry.

Giải pháp này cải thiện cả phòng ngừa, phát hiện và khôi phục. Chỉ tăng số lần refresh không xử lý được nguyên nhân và có thể làm tăng tải.

## 14. Bài thực hành: phân tích incident lặp lại của BI Operations

Một nhóm vận hành BI tổng hợp incident trong một tháng. Các số liệu sau là dữ liệu giả lập:

| Nhóm nguyên nhân | Số incident | Thời gian khôi phục trung bình (phút) |
|---|---:|---:|
| Credential hết hạn | 8 | 35 |
| Nguồn cập nhật trễ | 6 | 55 |
| Schema drift | 4 | 110 |
| Duplicate CDC load | 3 | 90 |
| RLS mapping sai | 2 | 40 |

Yêu cầu:

1. Tính tổng incident và tổng thời gian khôi phục.
2. Tính Mean Time to Restore của toàn bộ incident theo dữ liệu đã cho.
3. Xếp hạng nguyên nhân theo tần suất.
4. Xếp hạng nguyên nhân theo tổng thời gian khôi phục.
5. Tính tỷ lệ incident của ba nhóm có tần suất cao nhất.
6. Tính tỷ lệ thời gian khôi phục của ba nhóm có tổng phút cao nhất.
7. Chọn hai problem cần ưu tiên và giải thích theo tác động.
8. Với một problem được chọn, viết 5 Whys hoặc sơ đồ xương cá.
9. Đề xuất một workaround và một permanent corrective action.
10. Viết ba action items có owner, due date và cách đo hiệu quả.
11. Chọn ít nhất hai SLI và đề xuất SLO phù hợp với báo cáo.
12. Xác định điều kiện cần đạt trước khi đóng problem.

### Gợi ý tự đối chiếu

- Tổng incident = **23**.
- Tổng thời gian khôi phục = **1.400 phút**.
- Mean Time to Restore ≈ **60,9 phút/incident**.
- Ba nhóm nhiều incident nhất chiếm **78,3%** tần suất.
- Ba nhóm có tổng thời gian khôi phục cao nhất chiếm **75%** tổng thời gian.
- Schema drift có tần suất thấp hơn credential expiry nhưng gây tổng thời gian khôi phục cao hơn.
- Ưu tiên cần cân nhắc thêm mức độ nhạy cảm của dữ liệu và ảnh hưởng quyết định, không chỉ dựa vào Pareto.

## 15. Checklist đóng problem và cải tiến

### Dữ liệu và phân tích

- [ ] Incident log có category, timestamp, asset, impact và owner.
- [ ] Symptom, cause, workaround và resolution được tách riêng.
- [ ] Có liên kết các incident thuộc cùng problem.
- [ ] Đã phân tích tần suất, thời gian khôi phục và xu hướng.
- [ ] Root cause có bằng chứng, không chỉ là giả thuyết.

### Hành động cải tiến

- [ ] Có permanent corrective action hoặc known-error/workaround được quản lý.
- [ ] Runbook được cập nhật.
- [ ] Monitoring và alert có owner, ngưỡng và hành động.
- [ ] Automation có retry/idempotency và guardrail phù hợp.
- [ ] Change được review, test và có rollback.
- [ ] Action item có owner, deadline và tiêu chí hoàn tất.

### Xác nhận hiệu quả

- [ ] Regression tests PASS.
- [ ] Data correctness và freshness được xác minh.
- [ ] Có baseline trước và sau thay đổi.
- [ ] Đã theo dõi đủ chu kỳ vận hành.
- [ ] Recurrence rate hoặc thời gian khôi phục cải thiện theo mục tiêu.
- [ ] Người dùng và owner liên quan được thông báo.
- [ ] Problem chỉ đóng khi có bằng chứng; nếu chưa loại bỏ nguyên nhân thì giữ trạng thái Open/Monitoring.

## Ghi nhớ

**Khôi phục dashboard chỉ giải quyết incident; cải tiến vận hành phải làm giảm khả năng incident quay lại.** Hãy chuẩn hóa incident log, nhóm theo nguyên nhân, ưu tiên bằng cả tần suất và tác động, tìm root cause, quản lý problem và known error, rồi cải tiến runbook, monitoring, orchestration, chất lượng dữ liệu và quyền truy cập. Chỉ đóng problem khi hành động đã triển khai và có dữ liệu vận hành chứng minh hiệu quả.

## Tài liệu tham khảo

- [Google SRE Book — Postmortem Culture: Learning from Failure](https://sre.google/sre-book/postmortem-culture/)
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/)
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)
- [Google SRE Book — Eliminating Toil](https://sre.google/sre-book/eliminating-toil/)
- [Atlassian — Incident management](https://www.atlassian.com/incident-management)
- [Atlassian — Problem management](https://www.atlassian.com/itsm/problem-management)
- [Microsoft Learn — Power BI refresh troubleshooting](https://learn.microsoft.com/power-bi/connect-data/refresh-troubleshooting-refresh-scenarios)
- [Microsoft Learn — Monitor and optimize Power BI](https://learn.microsoft.com/power-bi/guidance/power-bi-optimization)
- [Google Cloud — Looker system activity](https://cloud.google.com/looker/docs/system-activity)
