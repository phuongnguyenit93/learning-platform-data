# Làm rõ MTTR đang chỉ sửa chữa, phục hồi hay giải quyết hoàn toàn

Trong báo cáo reliability, một con số thường xuất hiện nổi bật là **MTTR**. Tháng này MTTR giảm từ 52 phút xuống 31 phút; nhóm vận hành được đánh giá là phản ứng nhanh hơn. Nhưng khi hỏi kỹ, mỗi nhóm lại đang đo một mốc khác nhau: có nhóm tính từ lúc alert phát đến khi deploy hotfix, nhóm khác tính từ lúc user impact bắt đầu đến khi checkout trở lại, nhóm khác chỉ dừng đồng hồ khi backlog được xử lý và mọi giao dịch đã đối soát.

Ba con số đó đều có thể hữu ích, nhưng chúng không đo cùng một outcome. Một service có thể được sửa code trong 12 phút, phục hồi user journey trong 20 phút và cần thêm 3 giờ để reconcile dữ liệu. Nếu gọi tất cả là MTTR mà không định nghĩa, dashboard có thể cho thấy “đã phục hồi” trong khi người dùng vẫn chịu ảnh hưởng hoặc dữ liệu vẫn chưa đúng.

MTTR là một acronym bị dùng cho nhiều khái niệm: *Mean Time to Repair*, *Mean Time to Restore/Recovery* và đôi khi *Mean Time to Resolve*. Vì vậy, câu hỏi quan trọng không phải là “MTTR bao nhiêu?” mà là **MTTR đang đo sự kiện bắt đầu nào, kết thúc nào, đơn vị nào và outcome nào?**

Bài học thuộc chương **Đo lường vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

- Phân biệt repair, restore/recovery và resolve.
- Đặt tên metric không mơ hồ thay vì dùng một MTTR chung.
- Định nghĩa start/stop timestamps và clock semantics.
- Đo riêng thời gian phát hiện, phản hồi, containment, service recovery và data/business recovery.
- Tính metric với denominator, severity, cohort, censoring và sample phù hợp.
- Tránh tối ưu MTTR bằng cách đóng incident sớm hoặc che giấu residual impact.
- Thiết kế dashboard và governance cho các recovery-time metrics.

## 1. MTTR không phải một metric có định nghĩa duy nhất

Chữ R trong MTTR thường được diễn giải theo ngữ cảnh. Ba cách dùng phổ biến:

| Cách mở rộng | Câu hỏi được trả lời | Outcome |
|---|---|---|
| **Mean Time to Repair** | Mất bao lâu để sửa thành phần/lỗi? | Technical repair được triển khai. |
| **Mean Time to Restore/Recovery** | Mất bao lâu để khôi phục dịch vụ? | Service/user-facing function trở lại ngưỡng chấp nhận. |
| **Mean Time to Resolve** | Mất bao lâu để giải quyết incident hoàn toàn? | Các điều kiện kết thúc incident theo policy đạt. |

Không có một cách mở rộng duy nhất được mọi tổ chức dùng thống nhất. Một số tài liệu dùng MTTR cho restore, một số dùng repair hoặc resolve. Do đó, tên viết tắt không đủ làm metric contract.

### 1.1. Ví dụ một incident, ba khoảng thời gian

Payment provider timeout làm checkout degradation:

- 09:00 — user impact bắt đầu.
- 09:04 — monitoring phát hiện.
- 09:07 — incident được declare.
- 09:15 — concurrency giảm, blast radius được giới hạn.
- 09:20 — hotfix được deploy.
- 09:25 — checkout SLI trở lại target.
- 12:10 — backlog và payment outcomes được reconcile.
- Ngày hôm sau — postmortem/action plan được phê duyệt.

Từ timeline này có nhiều metric hợp lệ:

- Detection time: 4 phút.
- Declaration/response delay: 3 phút từ detection tới declaration.
- Containment time: 15 phút từ impact start.
- Time to repair: 20 phút từ impact start tới hotfix deploy.
- Time to restore service: 25 phút từ impact start tới service recovery.
- Time to recover data/business state: 190 phút từ impact start tới reconciliation complete.
- Time to resolve incident: tùy policy; có thể là 190 phút hoặc muộn hơn nếu closure criteria yêu cầu thêm.

Nếu chỉ công bố “MTTR = 25 phút”, người đọc có thể hiểu nhầm rằng dữ liệu và giao dịch đã được xử lý hoàn toàn.

### 1.2. Metric phải nói rõ outcome

Thay vì:

> MTTR tháng này là 31 phút.

Nên viết:

> Mean time from first confirmed user impact to restoration of the checkout SLI within its recovery threshold was 31 minutes for resolved SEV-1/SEV-2 incidents in the reporting period. Data reconciliation time is reported separately.

Trong báo cáo tiếng Việt:

> Thời gian trung bình từ lúc xác nhận user impact đầu tiên đến khi checkout SLI trở lại ngưỡng phục hồi là 31 phút đối với các incident SEV-1/SEV-2 đã kết thúc trong kỳ. Thời gian đối soát dữ liệu được đo riêng.

### 1.3. Đừng suy ra performance chỉ từ acronym

Một team có thể có repair time thấp nhưng restore time cao nếu deploy mất ít thời gian nhưng validation/traffic recovery chậm. Ngược lại, service có thể được restore nhanh bằng failover dù root cause chưa được sửa. Hai kết quả phản ánh năng lực khác nhau.

## 2. Phân biệt Repair, Restore/Recovery và Resolve

### 2.1. Repair — sửa nguyên nhân hoặc thành phần

Repair tập trung vào thay đổi kỹ thuật:

- Rollback release gây regression.
- Sửa config.
- Deploy hotfix.
- Thay node/credential.
- Sửa query/index.
- Khắc phục dependency hoặc bug.

**Repair complete** chỉ nói rằng thay đổi kỹ thuật đã được thực hiện và xác minh theo tiêu chí của nó. Nó không tự chứng minh user impact đã kết thúc.

Ví dụ: code fix đã deploy, nhưng cache chưa refresh, traffic vẫn đi qua phiên bản cũ hoặc backlog vẫn còn.

### 2.2. Restore/Recovery — khôi phục chức năng dịch vụ

Restore/recovery tập trung vào outcome:

- User journey hoạt động trở lại.
- SLI/SLO đạt ngưỡng phục hồi.
- Capacity và dependency ổn định.
- Error/latency không còn vượt guard.
- Traffic/tenant/region cần thiết được phục vụ.

Service recovery có thể đạt bằng mitigation, rollback, failover hoặc degraded mode mà chưa sửa root cause.

### 2.3. Resolve — giải quyết incident theo tiêu chí đóng

Resolve có thể bao gồm:

- User-facing service đã phục hồi.
- Backlog/queue đã được xử lý hoặc có kế hoạch rõ.
- Data integrity được xác nhận/đối soát.
- Security/privacy assessment đạt hoặc đã chuyển giao theo policy.
- Customer/support communication được hoàn tất theo yêu cầu.
- Incident Commander/service owner xác nhận closure.

Một tổ chức có thể đóng incident response khi service đã ổn định và chuyển các việc còn lại thành tracked follow-up. Khi đó, resolve phải được định nghĩa rõ; không nhất thiết phải đợi mọi corrective action dài hạn hoàn thành.

### 2.4. Bảng so sánh

| Thuộc tính | Repair | Restore/Recovery | Resolve |
|---|---|---|---|
| Trọng tâm | Technical change | Service/user outcome | Incident closure criteria |
| Kết thúc khi | Fix/repair được xác minh | Service đạt recovery criteria | Closure policy đạt |
| Có thể xảy ra trước? | Có thể repair trước restore | Có thể restore bằng mitigation trước repair | Thường sau khi response đủ điều kiện kết thúc |
| Root cause cần biết? | Không nhất thiết, có thể workaround | Không nhất thiết | Theo policy; có thể còn postmortem |
| Data reconciliation? | Không tự động bao gồm | Tùy recovery objective | Cần được xử lý hoặc handoff rõ |
| Follow-up actions? | Có thể còn | Có thể còn | Có thể tiếp tục ngoài incident record |

## 3. Dùng metric names rõ thay cho MTTR chung

Một cách thực tế là giữ các khái niệm rõ ràng trong tên metric:

| Metric name gợi ý | Định nghĩa ngắn |
|---|---|
| time_to_detect | Impact/signal onset → detection được xác nhận. |
| time_to_acknowledge | Alert/page → responder acknowledge. |
| time_to_declare | Detection/triage → incident declaration. |
| time_to_contain | Impact onset → propagation/blast radius được giới hạn. |
| time_to_mitigate | Impact onset → mitigation có hiệu lực. |
| time_to_repair | Repair work bắt đầu hoặc impact onset (phải chọn rõ) → repair verified. |
| time_to_restore_service | Impact onset → user-facing service đạt recovery criteria. |
| time_to_recover_data | Impact onset → data/business state được phục hồi/đối soát. |
| time_to_resolve_incident | Incident start → closure criteria đạt. |
| time_to_close_followups | Action created → action verified/closed. |

Tên trên là metric contract gợi ý, không phải một chuẩn acronym bắt buộc. Quan trọng là không đổi định nghĩa ngầm giữa các báo cáo.

### 3.1. Khi nào vẫn dùng từ MTTR?

Nếu tổ chức đã có dashboard MTTR lâu năm, có thể giữ tên hiển thị vì tính liên tục, nhưng phải gắn nhãn đầy đủ:

- MTTR (service restore).
- MTTR (technical repair).
- MTTR (incident resolve).

Không dùng một series mttr_seconds cho nhiều loại outcome.

### 3.2. Một metric — một clock contract

Mỗi metric cần có:

- Start event.
- Stop event.
- Clock timezone/precision.
- Scope/population.
- Inclusion/exclusion.
- Treatment của open incidents.
- Aggregation method.
- Owner và version definition.

### 3.3. Minh họa các clock trên cùng một incident

~~~mermaid
flowchart LR
    A["Impact starts"] --> B["Detected"]
    B --> C["Contained"]
    C --> D["Repair verified"]
    D --> E["Service restored"]
    E --> F["Data recovered"]
    F --> G["Incident resolved"]
    A -. "Time to detect" .-> B
    A -. "Time to contain" .-> C
    A -. "Time to repair" .-> D
    A -. "Time to restore service" .-> E
    A -. "Time to recover data" .-> F
    A -. "Time to resolve" .-> G
~~~

Các mốc trong sơ đồ là ví dụ. Thực tế repair và restore có thể đảo thứ tự; ví dụ failover có thể restore service trước khi root cause được sửa.

## 4. Xác định start time

Start time thường là phần gây tranh luận nhất. Có nhiều mốc:

- Symptom onset.
- First user impact.
- First telemetry signal.
- Alert fired.
- Alert received.
- Responder acknowledged.
- Incident declared.
- First response action.

Chúng không thể thay thế cho nhau.

### 4.1. Impact start

Đo từ lúc user/service impact bắt đầu. Phù hợp với time-to-restore hoặc customer impact duration nếu timestamp có thể xác định.

Thách thức:

- Impact có thể bắt đầu trước alert.
- Telemetry có sampling/ingestion delay.
- User impact có thể xuất hiện theo cohort khác nhau.
- Onset có thể là một khoảng thời gian thay vì một timestamp.

### 4.2. Detection start

Nếu metric đo response sau detection, start có thể là alert fired hoặc alert delivered. Phải phân biệt:

- Signal condition became true.
- Alert evaluation fired.
- Notification delivered.
- Human acknowledged.

Metric từ page delivered tới acknowledge không đo detection latency.

### 4.3. Incident declaration start

Useful cho đo thời gian xử lý sau khi IC/incident process được kích hoạt. Nhưng không phản ánh impact trước khi declare. Nếu dùng để đánh giá operational process, ghi rõ mục đích.

### 4.4. Work start không nên là mặc định

Nếu clock bắt đầu khi kỹ sư mở ticket hoặc bắt đầu sửa, thời gian phát hiện, triage và chờ approval bị loại khỏi số đo. Điều đó có thể làm metric đẹp hơn nhưng che delay thực tế.

### 4.5. Quy tắc cho impact onset không rõ

- Ghi impact_start_estimated và confidence/source.
- Nếu chỉ biết range, lưu earliest/latest bounds.
- Không thay bằng alert time mà không nói rõ.
- Có thể báo metric với start timestamp theo policy và phân tích sensitivity.

## 5. Xác định stop time theo outcome

Stop time phải phản ánh điều metric muốn đo.

### 5.1. Repair verified

Stop khi:

- Fix đã deploy đúng scope.
- Version/config được xác minh.
- Relevant tests/health checks đạt.
- Repair reviewer xác nhận.

Không stop chỉ vì CI/CD pipeline xanh.

### 5.2. Service restored

Stop khi:

- User-facing SLI trở lại recovery threshold.
- Điều kiện duy trì trong observation window đã định.
- Cohort/region cần thiết được kiểm tra.
- No-data/telemetry gaps không bị coi là healthy.
- Critical side effects đã được đánh giá.

### 5.3. Data recovered

Stop khi:

- Backlog/unknown records được reconcile hoặc xử lý theo exception policy.
- Invariants/data consistency được kiểm tra.
- Duplicate/missing effects được xác định.
- Audit trail đầy đủ.
- Residual exceptions có owner và được chấp nhận theo policy.

### 5.4. Incident resolved

Stop khi closure criteria được IC/service owner xác nhận. Nếu các follow-up dài hạn vẫn mở, chúng phải được liên kết và chuyển owner.

### 5.5. Recovery cần observation window

Một phút xanh sau rollback chưa đủ nếu metric có seasonality hoặc delayed failures. Chọn window dựa trên:

- Traffic/business cycle.
- Queue drain time.
- Cache/TTL behavior.
- Retry/backoff horizon.
- Batch/settlement cycle.
- Dependency recovery dynamics.

## 6. Service recovery không đồng nghĩa data recovery

Đây là một phân biệt quan trọng trong incident của payment, order, inventory, event processing và data pipelines.

Ví dụ:

- API trả HTTP 200 trở lại.
- Checkout SLI phục hồi.
- Nhưng 640 logical payment operations vẫn pending/unknown.
- Một số provider callbacks đến muộn.
- Ledger reconciliation chưa hoàn tất.

Trong tình huống này, service có thể đã restored trong khi data/business recovery vẫn đang diễn ra.

### 6.1. Các recovery clocks

| Clock | Start | Stop |
|---|---|---|
| User-facing service restore | First confirmed user impact | User journey đạt recovery SLI |
| Queue/backlog recovery | Backlog vượt recovery threshold | Queue age/depth về ngưỡng vận hành |
| Data recovery/reconciliation | First affected logical record | Records được đối soát và invariants đạt |
| Financial/business recovery | First affected transaction | Financial/settlement exceptions được xử lý theo policy |
| Security recovery | Exposure/detection point theo policy | Containment, scope assessment và required remediation/notification đạt |

Không ép các clocks này thành một con số.

### 6.2. Định nghĩa final state

Với business operation, cần xác định trạng thái:

- Accepted/received.
- In progress.
- Pending/unknown.
- Final success.
- Final failure.
- Rejected/cancelled.
- Reconciliation exception.

Không coi accepted/HTTP 202 là business success nếu contract yêu cầu final outcome.

### 6.3. Recovery theo cohort

Service có thể restored cho web/region A nhưng mobile/region B vẫn lỗi. Metric cần scope rõ và có thể tính:

- Overall service restore.
- Per-region restore.
- Per-tenant/customer cohort restore.
- Per-user-journey restore.

Nếu một cohort quan trọng chưa được kiểm tra, không tuyên bố full recovery.

## 7. Timeline event model

Để tính các metric nhất quán, lưu lifecycle timestamps như event records thay vì chỉ một created_at và closed_at.

### 7.1. Các event timestamps gợi ý

| Field/event | Ý nghĩa |
|---|---|
| impact_started_at | User/service impact bắt đầu (có thể estimated). |
| first_signal_at | Telemetry đầu tiên phản ánh failure. |
| alert_fired_at | Alert rule chuyển firing. |
| alert_delivered_at | Notification được gửi tới channel/on-call. |
| acknowledged_at | Responder acknowledge. |
| declared_at | Incident được declare/assigned severity. |
| contained_at | Propagation/blast radius được giới hạn. |
| mitigated_at | Mitigation đạt outcome đã định. |
| repair_verified_at | Technical repair được xác minh. |
| service_restored_at | User-facing service đạt recovery criteria. |
| data_recovered_at | Data/business reconciliation đạt criteria. |
| resolved_at | Incident closure criteria đạt. |
| closed_at | Record administrative close (có thể sau resolved). |

### 7.2. Không phải event nào cũng có

Một incident có thể:

- Không có repair (chỉ failover/mitigation).
- Không cần data recovery.
- Service restored trước repair.
- Incident declared trước khi impact onset được xác định.
- Resolved trước khi postmortem/follow-up hoàn tất.

Không điền timestamp giả để tránh NULL. Dùng trạng thái not_applicable, unknown hoặc pending phù hợp.

### 7.3. Event time và ingestion time

Lưu cả:

- Thời điểm sự kiện thực sự xảy ra (event time).
- Thời điểm hệ thống nhận/ghi nhận sự kiện (ingestion/recorded time).

Sự khác biệt có thể quan trọng khi alert/log đến muộn hoặc clocks lệch.

### 7.4. Clock skew và timezone

- Chuẩn hóa lưu trữ timestamp theo UTC.
- Giữ source timezone nếu cần audit.
- Đồng bộ clocks trên telemetry producers.
- Ghi precision và known clock skew.
- Không trộn local time và UTC trong cùng phép tính.

### 7.5. Timestamp correction

Nếu impact onset được ước tính lại sau điều tra:

- Giữ original value và revised value.
- Ghi source/reason.
- Lưu người xác nhận và timestamp sửa.
- Recompute metrics theo definition version.

Không sửa âm thầm lịch sử metric.

## 8. Tính duration đúng cách

Với mỗi incident và metric definition, duration cơ bản là:

\[
T_i = t_{\text{stop},i} - t_{\text{start},i}
\]

Đơn vị có thể là seconds/minutes/hours. Lưu duration ở đơn vị chuẩn (ví dụ milliseconds hoặc seconds) và chỉ format khi hiển thị.

### 8.1. Mean

Với N incidents đủ điều kiện:

\[
\text{Mean TTR} = \frac{\sum_{i=1}^{N} T_i}{N}
\]

Mean dễ bị kéo lên bởi một số incident rất dài. Nó hữu ích khi muốn đo tổng thời gian trung bình trên mỗi incident, nhưng không đại diện tốt cho “incident điển hình” nếu distribution lệch.

### 8.2. Median và percentile

- **Median (p50):** một nửa incidents có duration thấp hơn hoặc bằng giá trị này.
- **p75/p90/p95:** cho thấy phần đuôi của distribution.
- **Maximum:** hữu ích để tìm outlier, nhưng nhạy với sample nhỏ.

Nên báo mean cùng median và một percentile phù hợp. Không thay mean bằng median mà vẫn giữ nhãn MTTR.

### 8.3. Không lấy trung bình của các trung bình

Nếu Team A có 5 incidents với mean 10 phút và Team B có 50 incidents với mean 40 phút, mean toàn bộ không phải (10 + 40)/2. Cần tổng duration chia tổng incident count:

\[
\bar{T}_{all} =
\frac{5 \times 10 + 50 \times 40}{55}
\]

Nếu chỉ có team means mà không có counts, không thể tính mean chính xác toàn tổ chức.

### 8.4. Weight theo incident hay theo user impact?

Mean per incident coi incident nhỏ và major incident có trọng số ngang nhau. Nếu mục tiêu là tổng thời gian user bị ảnh hưởng, cần metric khác như customer-impact minutes hoặc affected-operation duration. Không âm thầm weight MTTR theo affected users.

## 9. Population và denominator

Một metric không chỉ có numerator. Phải xác định incident nào được đưa vào denominator.

### 9.1. Inclusion rules

Ghi rõ:

- Severity nào được tính?
- Production incidents hay cả staging?
- Service nào nằm trong scope?
- Major incident có tính một lần hay tách theo service?
- Incident được resolve trong kỳ hay bắt đầu trong kỳ?
- Reopened incidents xử lý thế nào?
- Duplicate/linked incidents có được merge?

### 9.2. Reporting window: opened hay resolved?

Hai lựa chọn trả lời hai câu hỏi khác nhau:

- **Resolved in period:** incidents có stop event trong kỳ. Dễ tính duration hoàn chỉnh nhưng có thể bỏ incident dài đang mở.
- **Started in period:** incidents bắt đầu trong kỳ. Nhiều incident chưa có stop event nên cần xử lý censoring.

Ghi rõ lựa chọn trên dashboard.

### 9.3. Severity mix

MTTR có thể thay đổi chỉ vì tỷ trọng SEV-1/SEV-2/SEV-3 thay đổi. Ví dụ quý này ít major incidents hơn nên mean giảm dù từng severity không cải thiện.

Báo cáo nên phân đoạn theo:

- Severity.
- Service/business criticality.
- Failure category.
- Region/cohort.
- Customer impact level.
- Detection source.

### 9.4. Service-specific clocks

Một major incident có thể ảnh hưởng nhiều services nhưng recovery ở các service khác nhau. Có thể đo:

- Incident-level recovery: toàn bộ incident scope đạt closure/recovery.
- Service-level recovery: từng service đạt recovery criteria.
- Journey-level recovery: từng user journey đạt outcome.

Không đếm một incident ba lần trong tổng số incident nếu đang tính incident-level MTTR. Nếu tính service-level, phải đặt tên metric tương ứng.

## 10. Open incidents và right censoring

Incident chưa resolved tại thời điểm báo cáo không có duration hoàn chỉnh. Nếu chỉ loại chúng khỏi phép tính, dashboard có thể đánh giá quá tốt.

### 10.1. Right-censored observation

Nếu incident bắt đầu lúc 09:00 và vẫn đang mở lúc 10:00, ta biết duration ít nhất là 60 phút, nhưng chưa biết stop time. Đây là một quan sát right-censored.

Không gán duration bằng 60 phút như thể incident đã kết thúc. Cũng không bỏ qua mà không báo.

### 10.2. Báo cáo open incidents riêng

Hiển thị:

- Count đang mở.
- Age hiện tại (elapsed so far).
- Severity.
- Oldest open incident.
- Số incident vượt recovery target.
- Các incident đang bị censored trong reporting window.

### 10.3. Survival analysis khi cần phân tích sâu

Với population lớn và nhiều incident còn mở, survival analysis (ví dụ Kaplan–Meier) có thể ước lượng xác suất incident chưa phục hồi theo thời gian, có xét censored observations. Cần người hiểu phương pháp, assumptions và cohort; không dùng đường Kaplan–Meier như một con số MTTR đơn giản.

### 10.4. Incident chưa bao giờ phục hồi

Nếu service bị decommission, workload được chuyển hoặc incident được supersede, định nghĩa terminal state. Không tự coi administrative closure là recovery.

## 11. Reopened incidents, recurrence và duplicate records

Incident có thể được đánh dấu resolved rồi user impact quay lại.

### 11.1. Reopen

Nếu cùng failure/impact quay lại trong một cửa sổ đã định nghĩa:

- Có thể reopen cùng incident.
- Có thể tạo linked incident nếu scope/failure mode khác.
- Ghi reopen event và reason.
- Không xóa resolved timestamp cũ.

Metric nên lưu các interval:

- Initial impact → first restore.
- Reopen → second restore.
- Total user-impact time, nếu có khoảng gián đoạn thực tế.

### 11.2. Flapping service

Nếu service liên tục vượt/đạt recovery threshold, không nên chọn một phút xanh ngắn để dừng clock. Dùng sustained recovery window và ghi các lần regression.

### 11.3. Merge/duplicate

Hai ticket có thể cùng một incident; hoặc một incident có nhiều service records. Định nghĩa canonical incident ID và linked records. Tránh double-count.

### 11.4. Recurrence sau closure

Nếu cùng root cause tái diễn sau khi incident đóng, có thể là incident mới nhưng phải link recurrence. MTTR của từng incident vẫn riêng; recurrence rate đo hiệu quả prevention/learning khác.

## 12. Wall-clock time, active work time và pause rules

Trong incident management, thời gian trôi qua và thời gian con người trực tiếp làm việc là hai đại lượng khác nhau.

### 12.1. Wall-clock elapsed

Đo thời gian thực từ start đến stop, bao gồm:

- Chờ approval.
- Chờ vendor.
- Chờ maintenance window.
- Overnight/weekend.
- Handoff giữa ca.
- Thời gian không có người thao tác.

Đây thường là góc nhìn phù hợp để đánh giá user/service recovery.

### 12.2. Active work time

Đo effort thực tế của người/nhóm, có thể hữu ích cho capacity planning và process improvement. Không thay thế wall-clock recovery time.

### 12.3. Có nên pause clock khi chờ vendor?

Không pause user-impact clock. Người dùng vẫn bị ảnh hưởng trong lúc chờ vendor.

Có thể ghi riêng:

- Vendor wait duration.
- Approval wait duration.
- Maintenance-window wait.
- Internal execution time.

Điều này giúp phân tích dependency delay mà không che thời gian user impact.

### 12.4. Business hours vs 24x7

Service có thể có support coverage theo giờ, nhưng user impact vẫn xảy ra ngoài giờ. Nếu tính business-hours response time, đặt metric riêng và giữ elapsed clock.

### 12.5. Pause clock cho planned work

Nếu incident chuyển sang planned maintenance, ghi trạng thái và scope. Không tùy ý pause để cải thiện MTTR. Chỉ loại thời gian planned nếu metric contract nói rõ và báo cáo song song elapsed customer-impact duration.

## 13. Các metric bổ trợ MTTR

MTTR không giải thích toàn bộ lifecycle. Một dashboard vận hành nên kết hợp các clock:

| Metric | Công thức khái niệm | Câu hỏi |
|---|---|---|
| **MTTD** | Impact/signal onset → detection | Bao lâu mới nhận biết? |
| **MTTA** | Alert delivered → acknowledged | Bao lâu có người nhận? |
| **Time to declare** | Detection → incident declared | Bao lâu kích hoạt response structure? |
| **Time to contain** | Impact onset → blast radius limited | Bao lâu giới hạn propagation? |
| **Time to mitigate** | Impact onset → mitigation effective | Bao lâu giảm impact? |
| **Time to repair** | Defined repair start → repair verified | Bao lâu sửa kỹ thuật? |
| **Time to restore service** | Impact onset → service recovery | Bao lâu user journey phục hồi? |
| **Time to recover data** | Affected record → data/business recovery | Bao lâu state được reconcile? |
| **Time to resolve** | Incident start → closure criteria | Bao lâu incident đạt điều kiện kết thúc? |

### 13.1. Không nhầm MTTD và MTTA

MTTD kết thúc khi failure được phát hiện. MTTA kết thúc khi người trực acknowledge alert. Alert có thể phát trong vài giây nhưng page delivery/acknowledgement mất nhiều phút; hai metrics cần tách.

### 13.2. Containment có thể trước mitigation hoặc restore

Containment giới hạn propagation/blast radius. Mitigation giảm user impact. Restore đưa service về recovery threshold. Các mốc có thể gần nhau nhưng không đồng nghĩa.

### 13.3. Data recovery là clock độc lập

Với event-driven/financial systems, service availability có thể phục hồi nhanh hơn nhiều so với reconciliation. Báo riêng để không che residual business risk.

## 14. Không tối ưu MTTR bằng cách tạo hành vi sai

Metric trở thành target có thể bị gaming nếu định nghĩa hoặc incentives không tốt.

### 14.1. Các cách làm đẹp MTTR không phản ánh recovery

- Bắt đầu clock ở thời điểm declare thay vì impact onset.
- Dừng clock ngay khi deploy hotfix.
- Đóng incident khi SLI xanh một phút.
- Chuyển data reconciliation sang ticket khác nhưng không báo.
- Hạ severity để incident biến mất khỏi major-incident metric.
- Chia một incident dài thành nhiều incident nhỏ.
- Pause clock trong lúc chờ vendor dù user impact tiếp tục.

### 14.2. Guardrails

- Công bố clock contract.
- Lưu timestamp gốc và lịch sử sửa.
- Theo dõi reopened incidents.
- Báo open/censored incidents.
- Phân đoạn severity/service.
- Đo service và data recovery riêng.
- Kết hợp customer impact minutes và recurrence.
- Review outliers, không chỉ mean.

### 14.3. Không dùng MTTR để xếp hạng cá nhân

MTTR phụ thuộc severity, architecture, dependency, traffic, detection quality và customer impact. Dùng để cải thiện hệ thống/đội ngũ, không quy trách nhiệm cá nhân hoặc thưởng phạt đơn giản.

## 15. Service recovery criteria cần được định nghĩa trước

Nếu không có recovery criteria, stop timestamp dễ bị quyết định tùy ý trong incident.

### 15.1. Recovery contract

Một service recovery contract nên nêu:

- User journey/SLI.
- Threshold và observation window.
- Region/tenant/client cohort.
- Minimum sample/coverage.
- Error/latency/availability conditions.
- Dependency health.
- Queue/backlog limits.
- Data invariants liên quan.
- Owner có thẩm quyền xác nhận.

### 15.2. Ví dụ checkout

> Checkout được xem là restored khi logical checkout success đạt SLO đã duyệt trong 15 phút liên tục, với sample count tối thiểu theo policy, tại các region và client cohorts nằm trong incident scope; pending/unknown payment vượt deadline không được tính là success; telemetry freshness phải đạt; không có duplicate/missing payment effect chưa được xử lý.

Ngưỡng 15 phút chỉ là ví dụ. Observation window phải phản ánh traffic, retry horizon và business behavior.

### 15.3. Service restored và incident resolved có thể khác

Service owner có thể xác nhận service restored, trong khi IC giữ incident ở Monitoring vì backlog/data/security checks chưa xong. Dashboard phải hiển thị hai trạng thái riêng.

### 15.4. Recovery criteria phải có owner

Service owner chịu trách nhiệm SLI/service outcome; data owner xác nhận data integrity; security owner xác nhận security assessment khi liên quan; IC điều phối closure theo policy.

## 16. Severity, impact và phân đoạn cohort

MTTR giữa các incident không thể so sánh công bằng nếu không hiểu severity và scope.

### 16.1. Phân đoạn tối thiểu

- Severity tại thời điểm incident (và severity cuối nếu thay đổi).
- Service/critical journey.
- Failure category.
- Region/zone.
- Customer/tenant cohort.
- Detection source.
- Business hours/24x7 nếu có metric response coverage.
- Data/security impact flag.

### 16.2. Severity reclassification

Incident có thể được nâng/hạ severity khi evidence mới xuất hiện. Lưu:

- Initial severity.
- Severity history và timestamps.
- Final severity.
- Reason/approver.

Chọn rõ dùng initial severity hay final severity trong report. Có thể hiển thị cả hai để tránh việc reclassification làm thay đổi lịch sử một cách khó hiểu.

### 16.3. Không gộp mọi severity thành một target

SEV-1 có thể yêu cầu response structure và escalation khác SEV-3. Một MTTR tổng hợp có thể hữu ích cho portfolio nhưng không thay thế percentile/mean theo severity.

### 16.4. Cohort bị ảnh hưởng

Nếu incident chỉ ảnh hưởng một tenant lớn, duration per incident không cho thấy tổng customer impact. Bổ sung:

- Affected tenants/users.
- Affected logical operations.
- Customer-impact minutes.
- Affected regions/journeys.

Không dùng những con số này làm trọng số MTTR trừ khi định nghĩa metric khác rõ ràng.

## 17. Customer-impact duration và customer-impact minutes

Thời gian service bị ảnh hưởng và tổng lượng impact không giống nhau.

### 17.1. Incident impact duration

Đo từ first user impact tới recovery của cohort/scope đã xác định. Nếu impact xuất hiện theo từng cohort, có thể có nhiều start/stop intervals.

### 17.2. Customer-impact minutes

Một metric khác có thể ước tính:

\[
\text{Customer-impact minutes} =
\sum_{c} \text{Affected customers}_{c}
\times \text{Impact minutes}_{c}
\]

Đây là tổng exposure ước lượng, không phải MTTR. Nếu một incident ảnh hưởng 10.000 users trong 5 phút, customer-impact minutes là 50.000.

### 17.3. Partial degradation

Service có thể không hoàn toàn down:

- 10% requests fail.
- Một tenant bị starvation.
- p99 latency vượt business deadline.
- Chỉ mobile checkout lỗi.

Recovery start/stop phải dựa trên SLI/cohort thresholds, không chỉ binary up/down.

### 17.4. Impact intervals

Nếu impact tăng/giảm nhiều lần, lưu các intervals thay vì chỉ một start/stop. Có thể báo:

- Total impacted duration.
- First impact to final sustained recovery.
- Number of regressions/reopens.

Chọn metric phù hợp câu hỏi và tránh cộng chồng các intervals.

## 18. Dashboard cho các recovery-time metrics

Một dashboard nên cho thấy lifecycle thay vì một ô MTTR duy nhất.

### 18.1. Executive view

- Mean/median/p90 time to restore service.
- Time to contain.
- Time to recover data/business state.
- Open incidents và oldest age.
- Reopened incident rate.
- Customer-impact minutes.
- Severity distribution.
- Reporting window và denominator.

### 18.2. Operational view

- Detection → acknowledgement → declaration.
- Declaration → containment.
- Containment → mitigation.
- Mitigation → service restore.
- Service restore → data recovery.
- Data recovery → incident resolve.
- Active/open incidents theo elapsed age.
- Vendor/approval wait durations.

### 18.3. Distribution view

Dùng histogram/box plot hoặc percentile trend để phát hiện:

- Long-tail incidents.
- Outliers.
- Severity mix changes.
- Service cohorts có recovery chậm.
- Reopen/regression.

### 18.4. Annotate changes

Đánh dấu:

- Severity policy change.
- Clock definition/version change.
- Incident tooling migration.
- New service/cohort included.
- Timestamp backfill/correction.
- Metric instrumentation change.

Nếu definition thay đổi, không nối trend như thể các điểm có cùng semantics.

## 19. PromQL minh họa cho repair/restore/recovery clocks

Các metric dưới đây là tên giả định. Cần instrument event durations khi clock hoàn tất; không suy ra duration bằng cách trừ hai gauge không cùng semantics.

### 19.1. Mean time to restore service

Giả sử instrumentation ghi histogram khi mỗi incident service-scope đạt recovery:

~~~promql
sum by (severity) (
  increase(incident_time_to_restore_service_seconds_sum[30d])
)
/
clamp_min(
  sum by (severity) (
    increase(incident_time_to_restore_service_seconds_count[30d])
  ),
  1
)
~~~

Đây là mean của các observations được ghi trong 30 ngày, không nhất thiết là incidents bắt đầu trong 30 ngày. Metric contract phải xác định event inclusion theo completion time hay start time.

### 19.2. p90 time to restore service

~~~promql
histogram_quantile(
  0.90,
  sum by (le, severity) (
    rate(incident_time_to_restore_service_seconds_bucket[30d])
  )
)
~~~

Với số incident nhỏ, rate trên 30 ngày có thể không ổn định. Có thể dùng increase trên một reporting window phù hợp và hiển thị sample count.

### 19.3. Mean time to repair

~~~promql
sum by (service) (
  increase(incident_time_to_repair_seconds_sum[30d])
)
/
clamp_min(
  sum by (service) (
    increase(incident_time_to_repair_seconds_count[30d])
  ),
  1
)
~~~

Metric này chỉ meaningful nếu repair start/stop được định nghĩa riêng và incidents có repair được instrument nhất quán.

### 19.4. Open incident age

~~~promql
max by (severity, service) (
  incident_open_age_seconds
)

sum by (severity, service) (
  incident_open{state="open"}
)
~~~

Gauge age phải được cập nhật liên tục từ canonical start event. Open age là elapsed so far, không phải completed MTTR.

### 19.5. Recovery backlog age

~~~promql
max by (service, queue, region) (
  recovery_queue_oldest_age_seconds
)

sum by (service, region) (
  recovery_operations{state="unknown"}
)
~~~

Đây là data/business recovery signal, không nên trộn với service restore duration.

### 19.6. Guardrail no-data

~~~promql
absent(incident_time_to_restore_service_seconds_count)

max by (service) (
  time() - last_incident_metric_update_timestamp_seconds
)
~~~

Metric vắng mặt hoặc stale có thể do không có incident mới, instrumentation lỗi hoặc scrape failure. Cần phân biệt expected inactivity với telemetry failure bằng heartbeat/recording pipeline health.

## 20. SQL tính duration và phân phối

Ví dụ dùng schema PostgreSQL giả định:

- incidents: incident_id, service, severity_initial, severity_final, state, impact_started_at, alert_delivered_at, acknowledged_at, contained_at, repair_verified_at, service_restored_at, data_recovered_at, resolved_at, closed_at.
- incident_events: incident_id, event_type, event_at, recorded_at, source, confidence.

### 20.1. Mean/median/p90 service restore cho incidents resolved trong kỳ

~~~sql
WITH completed AS (
    SELECT
        incident_id,
        service,
        COALESCE(severity_final, severity_initial) AS severity,
        EXTRACT(EPOCH FROM (service_restored_at - impact_started_at))
            AS restore_seconds
    FROM incidents
    WHERE service_restored_at >= :period_start
      AND service_restored_at < :period_end
      AND impact_started_at IS NOT NULL
      AND service_restored_at >= impact_started_at
)
SELECT
    service,
    severity,
    COUNT(*) AS incident_count,
    AVG(restore_seconds) AS mean_restore_seconds,
    percentile_cont(0.50) WITHIN GROUP (ORDER BY restore_seconds)
        AS median_restore_seconds,
    percentile_cont(0.90) WITHIN GROUP (ORDER BY restore_seconds)
        AS p90_restore_seconds
FROM completed
GROUP BY service, severity
ORDER BY service, severity;
~~~

Đây là cohort theo service_restored_at trong kỳ. Nếu muốn incidents bắt đầu trong kỳ, thay cohort condition và xử lý incidents chưa có stop event riêng.

### 20.2. So sánh repair, service restore và data recovery

~~~sql
SELECT
    incident_id,
    service,
    EXTRACT(EPOCH FROM (repair_verified_at - impact_started_at))
        AS time_to_repair_seconds,
    EXTRACT(EPOCH FROM (service_restored_at - impact_started_at))
        AS time_to_restore_service_seconds,
    EXTRACT(EPOCH FROM (data_recovered_at - impact_started_at))
        AS time_to_recover_data_seconds,
    EXTRACT(EPOCH FROM (resolved_at - impact_started_at))
        AS time_to_resolve_incident_seconds
FROM incidents
WHERE impact_started_at IS NOT NULL
ORDER BY impact_started_at DESC;
~~~

NULL có thể nghĩa là not applicable, unknown hoặc chưa hoàn tất; production schema nên có status/quality flag để phân biệt.

### 20.3. Liệt kê open incidents và elapsed age

~~~sql
SELECT
    incident_id,
    service,
    severity_initial,
    state,
    impact_started_at,
    EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - impact_started_at))
        AS elapsed_age_seconds
FROM incidents
WHERE state IN ('open', 'monitoring')
  AND impact_started_at IS NOT NULL
ORDER BY elapsed_age_seconds DESC;
~~~

Elapsed age không được đưa vào mean completed duration như một observation hoàn chỉnh.

### 20.4. Reopen events

~~~sql
SELECT
    incident_id,
    COUNT(*) FILTER (WHERE event_type = 'reopened') AS reopen_count,
    MIN(event_at) FILTER (WHERE event_type = 'reopened') AS first_reopened_at,
    MAX(event_at) FILTER (WHERE event_type = 'reopened') AS last_reopened_at
FROM incident_events
GROUP BY incident_id
HAVING COUNT(*) FILTER (WHERE event_type = 'reopened') > 0;
~~~

### 20.5. Data recovery gap sau service restore

~~~sql
SELECT
    incident_id,
    service,
    EXTRACT(EPOCH FROM (data_recovered_at - service_restored_at))
        AS data_recovery_gap_seconds
FROM incidents
WHERE service_restored_at IS NOT NULL
  AND data_recovered_at IS NOT NULL
  AND data_recovered_at >= service_restored_at
ORDER BY data_recovery_gap_seconds DESC;
~~~

Gap này cho biết data recovery tiếp tục bao lâu sau service restore; nó không phải toàn bộ time-to-recover-data.

## 21. Data model và metric contract

Nên tách incident record, lifecycle events và duration observations.

### 21.1. Incident entity

Các thuộc tính:

- Incident ID/canonical ID.
- Service(s), severity history.
- Start estimate/source/confidence.
- Impact scope/cohorts.
- Current state.
- Linked incidents/recurrence.
- Owner/IC.

### 21.2. Event entity

Mỗi lifecycle event:

- Incident ID.
- Event type.
- Event time.
- Recorded time.
- Actor/source.
- Scope.
- Confidence/quality.
- Correction history.

### 21.3. Duration observation

Mỗi duration observation cần:

- Metric name/version.
- Start event/time.
- Stop event/time.
- Duration/unit.
- Service/cohort/severity.
- Inclusion status.
- Censoring/status.
- Data quality/confidence.

### 21.4. Không lưu một cột MTTR duy nhất

Một cột mttr_minutes mất thông tin:

- R là repair hay restore?
- Start từ impact hay declare?
- Có bao gồm data recovery?
- Metric definition version nào?
- Open incidents bị loại ra sao?

Lưu raw timestamps/events và tính duration theo versioned contract.

## 22. Metric contract template

~~~yaml
metric:
  name: time_to_restore_service
  display_name: 'Time to restore service'
  purpose: 'Measure user-facing service recovery after confirmed impact'
  unit: seconds
  start_event:
    field: impact_started_at
    definition: 'First confirmed user-facing impact in the incident scope'
    estimated_allowed: true
    confidence_required: true
  stop_event:
    field: service_restored_at
    definition: 'Recovery criteria met for the affected service/cohort'
    sustained_window: 'Defined by service recovery policy'
  population:
    severity:
      - SEV1
      - SEV2
    environment: production
    cohort: 'Incidents with service restoration completed in reporting window'
  exclusions:
    - 'Duplicate incident records merged into canonical incident'
    - 'Non-production events'
  open_incidents:
    treatment: 'Report elapsed age separately; do not treat as completed duration'
  aggregation:
    primary: mean
    additional:
      - median
      - p90
      - sample_count
  segmentation:
    - service
    - severity_final
    - region
    - failure_category
  quality:
    require_source_timestamps: true
    preserve_corrections: true
    no_data_is_zero: false
  owner: 'Reliability engineering'
  definition_version: 1
~~~

### 22.1. Metric contract phải được version

Nếu thay start/stop semantics, denominator hoặc severity mapping, tăng definition version và annotate dashboard. Không so sánh trực tiếp các kỳ có semantics khác nhau mà không giải thích.

### 22.2. Metric owner

Owner chịu trách nhiệm:

- Definition và business purpose.
- Data source/quality.
- Instrumentation.
- Review cadence.
- Dashboard/alert.
- Change log.

## 23. Case study: MTTR giảm nhưng data recovery tăng

### 23.1. Tình huống

Payment provider timeout trong giờ cao điểm. Retry amplification làm outbound pool bão hòa. Nhóm giảm concurrency và rollback config, checkout phục hồi nhanh. Tuy nhiên, một số logical payment operations đã được provider capture nhưng service chưa nhận confirmation.

**Timeline giả định:**

| Thời điểm UTC | Event |
|---|---|
| 09:00 | First confirmed checkout impact. |
| 09:04 | Alert fired. |
| 09:07 | Incident declared. |
| 09:15 | Concurrency reduction limits propagation. |
| 09:20 | Hotfix deployed. |
| 09:25 | Checkout SLI restored and sustained. |
| 12:10 | Payment reconciliation completed for incident cohort. |
| 13:00 | Incident closure criteria accepted. |

### 23.2. Các duration

| Metric | Duration |
|---|---:|
| Time to detect | 4 phút |
| Detection to declaration | 3 phút |
| Time to contain | 15 phút |
| Time to repair | 20 phút |
| Time to restore service | 25 phút |
| Time to recover data | 190 phút |
| Time to resolve incident | 240 phút |

### 23.3. Dashboard sai sẽ nói gì?

Nếu dashboard chỉ ghi “MTTR = 25 phút”, leadership có thể hiểu rằng mọi thứ đã hoàn tất. Nếu dùng resolved_at, MTTR có thể là 240 phút nhưng không cho biết checkout đã phục hồi ở phút 25.

### 23.4. Dashboard tốt sẽ nói gì?

- Service restore: 25 phút.
- Data recovery: 190 phút.
- Incident resolve: 240 phút.
- Repair verified: 20 phút.
- Residual follow-up actions: tracked separately.

### 23.5. Quyết định quản trị

Không nên ép mọi team tối ưu một MTTR. Cần xác định outcome nào là mục tiêu:

- Giảm user downtime → time to restore service.
- Giảm thời gian sửa lỗi → time to repair.
- Giảm financial/data exposure → time to recover data/business state.
- Giảm incident coordination tail → time to resolve/close.

## 24. Sai lầm thường gặp khi dùng MTTR

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng MTTR không giải nghĩa chữ R. | Team đo các outcome khác nhau. | Dùng tên đầy đủ và metric contract. |
| Start clock lúc declare. | Bỏ qua impact trước declaration. | Báo riêng impact-to-restore và declare-to-response. |
| Stop clock lúc deploy fix. | Nhầm repair với recovery. | Xác nhận user-facing SLI. |
| Stop khi dashboard xanh một phút. | Che flapping/regression. | Observation window phù hợp. |
| Bỏ data reconciliation. | Che business/data impact. | Time to recover data riêng. |
| Bỏ incidents đang mở. | Mean bị bias thấp. | Báo open count/elapsed age, xử lý censoring. |
| Gộp severity. | Severity mix che trend. | Segment theo severity/service. |
| Average of averages. | Mean toàn tổ chức sai. | Aggregate sum durations / count. |
| Pause khi chờ vendor. | Che user-impact elapsed time. | Đo wall-clock và wait components riêng. |
| Đóng incident sớm để đạt target. | Incentive sai. | Closure criteria và reopen tracking. |
| Chỉ nhìn mean. | Long-tail bị che. | Median/p90/distribution. |
| Thay định nghĩa mà không annotate. | Trend không so sánh được. | Version metric contract. |

## 25. Tóm tắt clock contract trước khi đưa vào dashboard

Trước khi công bố metric, xác nhận rằng start/stop events phản ánh đúng outcome và population. Time to repair phải kết thúc ở repair verification; time to restore service phải kết thúc khi user-facing recovery criteria đạt; time to recover data phải kết thúc khi business/data invariants được xác minh; time to resolve phải theo closure policy.

Các clocks có thể kết thúc ở những thời điểm khác nhau. Vì vậy, lưu lifecycle timestamps riêng, báo cả completed durations lẫn open-incident elapsed age, phân đoạn severity/service/cohort và ghi rõ definition version. Phần tiếp theo chuyển các nguyên tắc này thành governance, dashboard và quy trình cải tiến.

## 26. Metric review và governance

Recovery-time metrics có thể ảnh hưởng tới mục tiêu của service teams, SRE và leadership. Vì vậy, định nghĩa và cách sử dụng phải được quản trị như một sản phẩm dữ liệu.

### 26.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| **Metric owner** | Định nghĩa outcome, clock, population và aggregation. |
| **Incident management owner** | Bảo đảm lifecycle events được ghi nhất quán. |
| **Service owner** | Xác nhận recovery criteria và service scope. |
| **Data/platform owner** | Bảo đảm event timestamps và telemetry quality. |
| **Reliability lead** | Review trends, outliers và metric interpretation. |
| **Leadership** | Dùng metric để ưu tiên cải tiến, không tạo incentive gaming. |

### 26.2. Review cadence

- Hàng tháng: sample count, distribution, open incidents, data quality.
- Hàng quý: clock definitions, severity mix, service cohorts và metric usefulness.
- Sau major incident: timestamp corrections, reopened events và recovery criteria gaps.
- Sau tooling migration: event mapping, data backfill và comparability.

### 26.3. Definition change process

Khi thay đổi:

1. Ghi vấn đề của definition cũ.
2. Đề xuất start/stop/population mới.
3. Tính thử trên sample lịch sử nếu có thể.
4. So sánh old/new series và nêu impact.
5. Version metric contract.
6. Annotate dashboard/report.
7. Thông báo tới consumers.

Không thay định nghĩa giữa kỳ rồi so sánh trước/sau như cùng một metric.

### 26.4. Auditability

Mỗi giá trị duration quan trọng nên truy ngược được:

- Incident ID.
- Start/stop event.
- Source timestamps.
- Corrections.
- Definition version.
- Inclusion/exclusion reason.

### 26.5. Privacy và access

Dashboard tổng hợp không cần lộ raw customer identifiers. Link tới incident evidence phải theo access policy; metric labels không nên chứa PII hoặc high-cardinality identifiers.

## 27. Dùng recovery-time metrics để cải thiện đúng năng lực

Một con số dài không tự cho biết cần làm gì. Phân tích các thành phần của clock.

### 27.1. Nếu time to detect cao

Kiểm tra:

- SLI coverage.
- Alert thresholds/evaluation windows.
- Telemetry freshness/no-data.
- Synthetic monitoring.
- Customer report dependency.
- Service ownership.

### 27.2. Nếu time to acknowledge cao

Kiểm tra:

- On-call coverage.
- Paging delivery.
- Escalation policy.
- Alert routing/ownership.
- Alert fatigue.
- Handoff/timezone coverage.

### 27.3. Nếu time to contain cao

Kiểm tra:

- Blast-radius controls.
- Runbook action clarity.
- Permission/JIT/approval delay.
- Safe degraded modes.
- Decision rights.
- Dependency isolation.

### 27.4. Nếu time to repair cao

Kiểm tra:

- Reproduction/debugging capability.
- Deployment/rollback pipeline.
- Change risk.
- Test environment/data.
- Code ownership.
- Vendor/third-party fix dependencies.

### 27.5. Nếu time to restore service cao dù repair nhanh

Kiểm tra:

- Cache/config propagation.
- Traffic shifting.
- Queue drain/capacity.
- Dependency recovery.
- Canary/observation window.
- User journey verification.

### 27.6. Nếu data recovery time cao

Kiểm tra:

- Stable operation references.
- Idempotency/replay semantics.
- Reconciliation automation.
- Ledger/provider access.
- Exception ownership.
- Manual review throughput.
- Data correctness evidence.

### 27.7. Nếu time to resolve dài sau service recovery

Kiểm tra:

- Closure criteria có quá mơ hồ?
- Security/data review có owner và SLA?
- Customer communications còn mở?
- Evidence/handoff thiếu?
- Incident record chờ administrative close?

Không tối ưu bằng cách bỏ các bước bắt buộc; hãy làm rõ ownership và parallelize các công việc có thể.

## 28. Runbook nhanh: định nghĩa và báo cáo MTTR

~~~text
1. NAME THE OUTCOME
   Repair, service restore, data recovery or incident resolve?

2. DEFINE THE CLOCK
   Exact start event and stop event.

3. DEFINE THE POPULATION
   Severity, service, environment, cohort and reporting window.

4. DEFINE OPEN/REOPEN RULES
   Completed, censored, reopened, merged and not-applicable.

5. PRESERVE RAW EVENTS
   Event time, recorded time, source, confidence and correction history.

6. CALCULATE DISTRIBUTION
   Mean, median, p90 and sample count; avoid average of averages.

7. SEGMENT
   Severity, service, failure category, region and data/business impact.

8. SHOW COMPLEMENTARY CLOCKS
   Detect, acknowledge, declare, contain, mitigate, repair,
   restore service, recover data and resolve.

9. EXPOSE RESIDUAL IMPACT
   Open incident age, backlog, unknown outcomes and customer-impact minutes.

10. REVIEW THE CAUSES
    Identify which lifecycle segment contributes most to elapsed time.

11. GOVERN THE DEFINITION
    Version contract, annotate changes and assign an owner.
~~~

### Checklist trước khi công bố

- [ ] MTTR đã được mở rộng rõ thành repair/restore/resolve?
- [ ] Start event có ý nghĩa với outcome?
- [ ] Stop event có recovery/closure criteria?
- [ ] Impact onset uncertainty được giữ?
- [ ] Wall-clock và active work time được phân biệt?
- [ ] Open incidents/censoring được báo?
- [ ] Reopened/merged incidents có quy tắc?
- [ ] Severity/service/cohort được phân đoạn?
- [ ] Mean đi kèm median/p90/sample count?
- [ ] Average of averages đã được tránh?
- [ ] Data recovery được đo riêng khi cần?
- [ ] No-data và missing timestamps không bị coi là zero?
- [ ] Metric definition/version có thể truy xuất?

## 29. Bài tập tự kiểm tra và đáp án

### Bài 1 — MTTR là gì?

Một dashboard ghi MTTR = 24 phút nhưng không nói chữ R là gì. Có đủ để đánh giá reliability không?

**Đáp án:** Không. Cần biết repair, restore/recovery hay resolve; start/stop event, population và outcome.

### Bài 2 — Repair vs restore

Hotfix deploy sau 10 phút nhưng checkout SLI chỉ trở lại target sau 25 phút. Hai metric nào cần ghi?

**Đáp án:** Time to repair và time to restore service. Không dừng restore clock ở thời điểm deploy.

### Bài 3 — Service vs data recovery

API đã khỏe nhưng 500 payment operations vẫn pending/unknown. Service đã restored có đồng nghĩa incident đã resolved không?

**Đáp án:** Không nhất thiết. Service restore và data/business recovery là clocks riêng; closure policy quyết định resolve.

### Bài 4 — Start time

User impact bắt đầu 09:00, alert phát 09:05, incident declare 09:10. Time to restore service nên bắt đầu từ đâu?

**Đáp án:** Từ first confirmed user impact nếu mục tiêu là đo user-facing recovery. Detection/declaration delays đo riêng.

### Bài 5 — Stop time

Pipeline deploy fix thành công nhưng backlog chưa drain. Có thể dừng time to restore service không?

**Đáp án:** Chỉ nếu service recovery criteria không bao gồm backlog và user journey đã đạt. Nếu backlog còn ảnh hưởng user/business outcome, chưa đạt criteria tương ứng.

### Bài 6 — Vendor wait

Incident chờ vendor 2 giờ. Có nên pause elapsed user-impact clock?

**Đáp án:** Không. Báo wall-clock elapsed và vendor-wait component riêng.

### Bài 7 — Mean of means

Team A có 2 incidents, mean 10 phút; Team B có 8 incidents, mean 30 phút. Mean toàn bộ?

**Đáp án:** (2×10 + 8×30) / 10 = 26 phút, không phải 20 phút.

### Bài 8 — Severity mix

MTTR toàn công ty giảm vì quý này không có SEV-1. Có thể kết luận response tốt hơn?

**Đáp án:** Chưa. Cần so sánh theo severity/service và xem population mix.

### Bài 9 — Open incident

Incident đã mở 90 phút nhưng chưa restore. Có đưa 90 phút vào mean completed MTTR không?

**Đáp án:** Không coi là completed observation. Báo elapsed age và right-censored status riêng.

### Bài 10 — Reopen

Incident resolved rồi impact quay lại 5 phút sau. Nên xóa resolved timestamp cũ?

**Đáp án:** Không. Ghi reopen event, preserve history và áp dụng rule reopen/linked incident nhất quán.

### Bài 11 — Median

Một incident kéo dài 20 giờ làm mean tăng mạnh, median gần như không đổi. Điều này nói gì?

**Đáp án:** Distribution có long tail/outlier. Báo cả mean và median/p90, điều tra incident dài; không bỏ outlier tùy tiện.

### Bài 12 — MTTA vs MTTD

Alert phát trong 1 phút nhưng on-call acknowledge sau 8 phút. Metric nào dài?

**Đáp án:** Detection time khoảng 1 phút nếu start semantics phù hợp; acknowledge time tính từ notification delivery tới acknowledge là 8 phút. Tách hai clocks.

### Bài 13 — Containment

Blast radius được giới hạn ở phút 12, service restore ở phút 25. Containment time và restore time có bằng nhau không?

**Đáp án:** Không. Containment là giới hạn propagation; restore là user-facing recovery.

### Bài 14 — Impact onset uncertain

Telemetry chỉ chứng minh impact xảy ra trong khoảng 09:00–09:05. Nên ghi start nào?

**Đáp án:** Ghi estimated onset/range, source/confidence và policy chọn timestamp cho calculation; giữ uncertainty để phân tích sensitivity.

### Bài 15 — Administrative close

Incident record được đóng lúc 17:00 nhưng service restored lúc 10:00 và resolve criteria đạt 11:00. Time to resolve là bao nhiêu?

**Đáp án:** Theo resolve clock là từ start tới 11:00. 17:00 là administrative close time, báo riêng.

### Bài 16 — Customer impact

Incident A ảnh hưởng 10.000 users trong 5 phút; incident B ảnh hưởng 100 users trong 60 phút. MTTR per incident là gì và metric nào thể hiện exposure?

**Đáp án:** Duration lần lượt 5 và 60 phút; customer-impact minutes lần lượt 50.000 và 6.000, là metric exposure riêng.

### Bài 17 — No-data

Dashboard không có recovery observation trong tháng. Có thể báo MTTR = 0?

**Đáp án:** Không. Có thể là không có incidents đủ điều kiện hoặc instrumentation lỗi. Báo no observations/no-data và kiểm tra pipeline.

### Bài 18 — Definition change

Từ tháng này start time đổi từ incident declared sang impact onset. Có thể so sánh trend trực tiếp với tháng trước?

**Đáp án:** Không nếu không annotate/recompute. Version contract, tính song song hoặc giải thích break in series.

### Bài 19 — Data recovery gap

Service restore ở phút 20, data recovered ở phút 200. Data recovery gap sau restore là bao lâu?

**Đáp án:** 180 phút. Total time to recover data từ impact onset là 200 phút.

### Bài 20 — Chọn metric cho mục tiêu

Leadership muốn giảm thời gian người dùng không thể checkout. Nên dùng repair time hay service restore time?

**Đáp án:** Time to restore service từ first confirmed user impact tới recovery criteria. Repair time là metric bổ trợ để hiểu tiến độ technical fix.

## 30. Kết luận

MTTR chỉ có ý nghĩa khi biết chữ R đang đo repair, service restore/recovery hay incident resolve. Một incident có thể được sửa kỹ thuật trước khi user journey phục hồi, service có thể phục hồi trước khi dữ liệu được reconcile, và incident response có thể kết thúc trước khi các corrective actions dài hạn hoàn tất nếu chúng đã được handoff có trách nhiệm.

Định nghĩa clock contract với start event, stop event, scope, population, denominator, open-incident treatment và aggregation. Lưu lifecycle timestamps thay vì một cột MTTR duy nhất; báo mean cùng median/p90 và sample count; phân đoạn severity/service/cohort; giữ open incidents và reopened events trong visibility. Không pause wall-clock user impact vì chờ vendor, không coi no-data là recovery và không dùng một phút xanh để đóng clock.

Hãy đo time to detect, acknowledge, contain, repair, restore service, recover data và resolve incident như các outcome bổ sung nhau. Khi dashboard cho thấy rõ từng clock và residual impact, tổ chức có thể cải thiện đúng năng lực đang yếu thay vì tối ưu một con số MTTR mơ hồ.
