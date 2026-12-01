# Đối chiếu kết quả thực tế với tiêu chí chấp nhận

Trước khi đưa một dịch vụ vào production, đội ngũ cần trả lời một câu hỏi cụ thể: kết quả quan sát được có đáp ứng điều kiện đã thống nhất hay không? Một bài kiểm thử chạy thành công, một dashboard hiển thị màu xanh hoặc một nhóm xác nhận “đã ổn” chưa đủ để đưa ra kết luận nếu không biết tiêu chí nào đang được đánh giá, kết quả lấy từ đâu, trong khoảng thời gian nào và có đúng phiên bản dự kiến triển khai hay không.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, mục tiêu là đánh giá mức sẵn sàng vận hành của dịch vụ trước khi đưa vào production, từ quyền sở hữu, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Đối chiếu kết quả thực tế với tiêu chí chấp nhận giúp biến dữ liệu kiểm thử và vận hành thành quyết định go-live có thể giải thích, kiểm tra và truy vết.

Bài học này hướng dẫn cách xác định nguồn tiêu chí, chuẩn hóa điều kiện đo, thu thập observed results, so sánh kết quả với ngưỡng và phạm vi đã duyệt, xử lý sai lệch và dữ liệu chưa đủ, đánh giá xu hướng, tổng hợp bằng chứng và đưa ra Go/No-go/Conditional Go. Trọng tâm là giữ nguyên tiêu chí đã thống nhất, đánh giá đúng bối cảnh và bảo đảm người ra quyết định hiểu rõ rủi ro còn lại.

## 1. Mục tiêu của việc đối chiếu

Đối chiếu (acceptance evaluation) là quá trình so sánh kết quả quan sát được với một tiêu chí đã xác định trước. Kết quả có thể đến từ test report, telemetry, synthetic transaction, exercise, audit record, vendor evidence hoặc kiểm tra vận hành.

Một lần đối chiếu cần trả lời:

- Tiêu chí nào đang được đánh giá?
- Tiêu chí áp dụng cho service, capability, region, tenant và version nào?
- Kết quả thực tế được thu thập từ nguồn nào?
- Điều kiện đo có tương đương điều kiện mà tiêu chí yêu cầu không?
- Kết quả đạt, không đạt, một phần hay chưa đủ dữ liệu?
- Có sai lệch, giả định hoặc giới hạn nào ảnh hưởng kết luận?
- Rủi ro còn lại có thể chấp nhận theo policy không?
- Ai xác nhận kết quả và ai có thẩm quyền ra quyết định?

### Phân biệt tiêu chí, kết quả và quyết định

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Acceptance criterion | Điều kiện nào phải đạt? | p95 latency của create-order dưới ngưỡng đã duyệt |
| Observed result | Thực tế đo được gì? | p95 latency trong test run là 640 ms |
| Evaluation | Kết quả có đáp ứng criterion không? | Pass trong workload và environment đã khai báo |
| Risk decision | Nếu có gap, tổ chức xử lý thế nào? | Hoãn rollout hoặc chấp nhận rủi ro có điều kiện |
| Go-live decision | Có cho phép triển khai trong scope cụ thể không? | Conditional Go cho canary 5% traffic |

Không gộp các thành phần này thành một trạng thái “approved” chung chung. Một test có thể Fail nhưng risk owner vẫn chấp nhận residual risk nếu policy cho phép; kết quả test vẫn phải giữ là Fail.

### Đối chiếu là bước của vòng đời go-live

Quy trình thường gồm:

1. Xác định tiêu chí và nguồn yêu cầu.
2. Chốt scope, version và điều kiện đo.
3. Thu thập kết quả và metadata.
4. Kiểm tra chất lượng, tính đại diện và tính mới.
5. So sánh với tiêu chí.
6. Ghi deviation, defect hoặc evidence gap.
7. Review residual risk và quyết định.
8. Theo dõi điều kiện sau triển khai.

## 2. Xác định nguồn và thứ tự ưu tiên của tiêu chí chấp nhận

Tiêu chí chấp nhận có thể đến từ nhiều nguồn. Trước khi so sánh, cần xác định nguồn nào có hiệu lực và ai có quyền thay đổi.

### Nguồn tiêu chí

- Business requirement và customer journey.
- SLI/SLO và error budget đã được phê duyệt.
- Service contract, API contract và data contract.
- Security baseline, privacy requirement và policy.
- Capacity model, performance target và quota.
- RTO/RPO, backup và recovery objective.
- Operational readiness checklist và ORR gate.
- Vendor SLA, support plan và maintenance terms.
- Change/release policy và rollback requirement.
- Acceptance criteria của validation plan.
- Regulatory, contractual hoặc internal control requirement.

### Giải quyết tiêu chí mâu thuẫn

Có thể có hai tài liệu đặt ra các ngưỡng khác nhau, ví dụ SLO nội bộ chặt hơn SLA vendor hoặc một runbook dùng timeout cũ hơn API contract. Khi gặp mâu thuẫn:

1. Xác định phiên bản và ngày hiệu lực của từng nguồn.
2. Xác định phạm vi, service và capability mà mỗi tiêu chí áp dụng.
3. Kiểm tra thứ bậc policy và authority được giao.
4. Hỏi owner của tiêu chí để làm rõ.
5. Ghi nhận quyết định giải quyết xung đột và nguồn được chọn.
6. Cập nhật tài liệu chuẩn qua quy trình quản lý thay đổi.

Không tự chọn ngưỡng dễ đạt hơn chỉ vì kết quả hiện tại đang vượt ngưỡng kia.

### Phân loại tiêu chí

- **Mandatory gate:** điều kiện bắt buộc trước production.
- **Service objective:** mục tiêu chất lượng hoặc vận hành cần đạt.
- **Conditional criterion:** chỉ áp dụng khi profile hoặc điều kiện cụ thể đúng.
- **Advisory/recommended:** khuyến nghị cải thiện, không tự động chặn release.
- **Post-go-live condition:** yêu cầu theo dõi hoặc hoàn thành sau khi rollout trong phạm vi được duyệt.

Gắn nhãn rõ giúp ORR không nhầm một khuyến nghị với hard gate, hoặc xem một nghĩa vụ bắt buộc như việc có thể để lại sau.

### Không thay đổi tiêu chí sau khi thấy kết quả

Nếu ngưỡng cần thay đổi vì requirement sai, workload thay đổi hoặc có bằng chứng mới, thực hiện qua change control:

- Nêu lý do và người đề xuất.
- Đánh giá tác động tới SLO, business risk và các test đã chạy.
- Lấy phê duyệt từ owner có thẩm quyền.
- Ghi version và thời điểm hiệu lực.
- Xác định test nào phải chạy lại.

Giữ lại tiêu chí ban đầu và kết quả đã đánh giá theo tiêu chí đó để bảo toàn lịch sử.

## 3. Chuẩn hóa scope trước khi so sánh

Một kết quả chỉ có thể so sánh với tiêu chí khi hai bên nói về cùng đối tượng và điều kiện. Nếu criterion áp dụng cho production multi-region nhưng test chỉ chạy trên staging một node, kết quả không chứng minh toàn bộ criterion.

### Các chiều scope cần xác nhận

- Service và business capability.
- Component, API, worker hoặc data store.
- Environment: test, staging, pre-production hoặc production.
- Region, zone, cluster, tenant và account.
- Version của application, artifact và platform.
- Configuration, feature flag và policy.
- Dependency/vendor version hoặc endpoint.
- Dataset, payload và test identity.
- Workload profile, concurrency và thời gian đo.

### Ma trận tương đương

| Chiều | Tiêu chí yêu cầu | Kết quả thực tế | Đánh giá |
|---|---|---|---|
| Service | Order Service | Order Service | Khớp |
| Version | Release candidate 3.4.0 | Build 3.4.0-rc2 | Cần xác nhận artifact |
| Environment | Pre-production tương đương production | Staging nhỏ hơn | Có giới hạn |
| Region | Hai region | Một region | Không đủ scope |
| Workload | Peak và burst profile | Steady load | Chưa đại diện |
| Dependency | Payment vendor production path | Sandbox | Cần bằng chứng bổ sung |

Không nhất thiết mọi test phải chạy trên production. Điều quan trọng là ghi rõ khác biệt và chứng minh vì sao môi trường thay thế đủ đại diện cho criterion. Nếu không chứng minh được, kết luận phải phản ánh giới hạn đó.

### Chốt baseline của release

Trước khi bắt đầu đánh giá, lưu:

- Commit hoặc source revision.
- Build number và artifact digest.
- Configuration version.
- Database schema/migration version.
- Runtime và platform version.
- Feature flag state.
- Dependency endpoint/version.
- Deployment topology.

Nếu release candidate thay đổi sau khi test, xác định phạm vi regression và test cần chạy lại. Không chuyển kết quả của build cũ sang build mới chỉ vì tên release giống nhau.

## 4. Viết acceptance criterion đủ rõ để đối chiếu

Một tiêu chí tốt phải mô tả điều kiện, cách đo và kết quả mong đợi. Nếu tiêu chí chỉ có từ “nhanh”, “ổn định”, “an toàn” hoặc “đủ tải”, người đánh giá không thể đưa ra pass/fail nhất quán.

### Thành phần của criterion

- ID ổn định.
- Yêu cầu hoặc risk ID liên quan.
- Đối tượng và scope áp dụng.
- Điều kiện bắt đầu và dữ liệu đầu vào.
- Metric hoặc trạng thái cần quan sát.
- Ngưỡng, khoảng giá trị hoặc rule.
- Measurement window và phương pháp tổng hợp.
- Điều kiện pass/fail.
- Nguồn evidence.
- Owner và reviewer.
- Priority/gate và trigger đánh giá lại.

### Ví dụ tiêu chí đo được

| Câu chữ mơ hồ | Tiêu chí có thể đối chiếu |
|---|---|
| API phải nhanh | p95 latency của create-order không vượt 800 ms trong workload profile đã duyệt |
| Dịch vụ phải ổn định | Availability SLI đạt SLO trong measurement window và không có critical journey failure |
| Queue không được tồn đọng | 99% message critical hoàn tất trước deadline và oldest age không vượt ngưỡng |
| Backup phải tốt | Restore exercise đạt RTO/RPO và data integrity check pass |
| Alert phải hoạt động | Simulation tạo page đúng primary, escalation đúng secondary và runbook truy cập được |
| Rollback phải an toàn | Rehearsal khôi phục version ổn định, dữ liệu nhất quán và business transaction thành công |

Các con số trong ví dụ chỉ để minh họa. Dùng ngưỡng được service owner, business owner và risk authority phê duyệt.

### Ngưỡng cứng, khoảng chấp nhận và xu hướng

Một criterion có thể dùng:

- Threshold: kết quả phải nhỏ hơn/lớn hơn một ngưỡng.
- Range: kết quả nằm trong khoảng hợp lệ.
- Boolean/state: trạng thái đúng/sai, enabled/disabled hoặc có/không.
- Rate: tỷ lệ thành công, lỗi hoặc coverage.
- Percentile: p50, p95, p99 hoặc percentile phù hợp.
- Trend: xu hướng trong một cửa sổ đủ dài.
- Compound rule: nhiều điều kiện cùng phải đạt.

Ví dụ, latency p95 có thể đạt nhưng error rate tăng; một criterion end-to-end có thể yêu cầu cả latency và error rate đạt đồng thời.

### Chỉ định quy tắc biên

Nếu threshold là “không lớn hơn 800 ms”, kết quả đúng bằng 800 ms được xem là đạt. Nếu yêu cầu “nhỏ hơn 800 ms”, kết quả bằng 800 ms không đạt. Dùng từ ngữ toán học rõ ràng và quy định rounding/precision.

## 5. Thu thập observed result và metadata

Kết quả thực tế cần đi kèm metadata để reviewer biết kết quả được tạo ra trong điều kiện nào.

### Metadata tối thiểu

- Result ID và criterion ID.
- Test/run/incident/change ID.
- Service, component, environment và region.
- Application/build/config version.
- Dependency hoặc vendor version.
- Start/end timestamp và timezone.
- Measurement window.
- Workload, dataset và test parameters.
- Source system/query/report.
- Người hoặc automation tạo kết quả.
- Kết quả thô và kết quả tổng hợp.
- Giới hạn, lỗi thu thập hoặc điều kiện bất thường.

### Các nguồn kết quả

- CI/CD và test management.
- Application metrics, logs và distributed traces.
- SLI/SLO dashboard và error budget report.
- Synthetic monitoring và business transaction record.
- Load/performance test report.
- Security scan, penetration test và access audit.
- Backup/restore/failover exercise.
- Paging, incident và change record.
- Vendor status, SLA report và support case.
- Runbook walkthrough và on-call exercise.

### Giữ kết quả gốc

Không chỉ ghi con số cuối cùng. Lưu report, query, log reference hoặc execution record để reviewer có thể xác minh. Nếu kết quả được tổng hợp từ nhiều nguồn, ghi cách tính và nguồn đầu vào.

### Đảm bảo thời gian nhất quán

Chuẩn hóa timestamp về một chuẩn, thường là UTC trong record kỹ thuật. Ghi timezone hiển thị khi báo cáo cho nhóm vận hành. Kiểm tra clock skew và event ingestion delay nếu timeline hoặc latency phụ thuộc thời điểm.

## 6. Đánh giá chất lượng và tính đại diện của kết quả

Observed result có thể đúng về mặt số học nhưng vẫn không đủ tin cậy để hỗ trợ quyết định. Cần kiểm tra chất lượng dữ liệu trước khi so sánh.

### Provenance và integrity

- Nguồn có thẩm quyền và có thể truy xuất không?
- Có run ID, timestamp và scope không?
- Record có bị sửa hoặc mất lịch sử không?
- Có thể liên kết với build, config hoặc change không?
- Người review có thể xem dữ liệu gốc không?

### Completeness

- Có đủ thời gian đo không?
- Có thiếu region, tenant hoặc endpoint không?
- Có bị mất sample hoặc telemetry gap không?
- Có loại trừ request lỗi, timeout hoặc traffic khó không?
- Có bao phủ các bước cuối của business transaction không?

### Representativeness

- Workload có gần với traffic dự kiến không?
- Payload và data volume có tương đương không?
- Dependency có cùng behavior hoặc có mô hình hiệu chỉnh đáng tin không?
- Test có bao gồm warm-up, peak, burst và soak khi cần không?
- Có chạy trong trạng thái hệ thống thực tế cần chứng minh không?

### Freshness

- Kết quả có được tạo sau thay đổi mới nhất không?
- Có thay đổi schema, IAM, certificate, quota hoặc network sau test không?
- Có incident mới làm lộ failure mode chưa được kiểm tra không?
- Cửa sổ quan sát có còn phù hợp với quyết định hiện tại không?

### Independence

Với gate quan trọng, nên có reviewer độc lập hoặc người có chuyên môn khác xác nhận cách đo và kết luận. Người tạo report có thể giải thích kết quả nhưng không phải lúc nào cũng nên là người duy nhất phê duyệt.

### Khi dữ liệu không đủ

Nếu telemetry bị mất, test bị dừng sớm hoặc sample không đại diện, ghi Inconclusive hoặc Blocked tùy nguyên nhân. Không nội suy để tạo kết quả pass nếu phương pháp nội suy chưa được chấp nhận trước.

## 7. Chuẩn hóa cách tính và so sánh

Trước khi so sánh observed result với threshold, xác định cùng cách tính. Hai dashboard có thể hiển thị hai con số khác nhau vì dùng aggregation, denominator hoặc timeframe khác nhau.

### Rate và denominator

Ví dụ success rate:

\[
\text{Success Rate} = \frac{\text{Successful eligible operations}}{\text{Total eligible operations}} \times 100\%
\]

Phải xác định eligible operation. Không loại request thất bại khỏi denominator nếu chúng là một phần của hành trình cần đo.

### Percentile và phân bố

Latency p95 có nghĩa 95% sample có latency nhỏ hơn hoặc bằng giá trị percentile theo cách tính được chọn. Không lấy trung bình của p95 từng phút để thay cho p95 của toàn cửa sổ nếu criterion yêu cầu percentile tổng thể.

Xem thêm:

- Median và p90/p95/p99.
- Histogram bucket và độ phân giải.
- Sample count.
- Phân bố theo endpoint, region và tenant.
- Outlier và long-tail behavior.

### Measurement window

Một SLO theo rolling 30 ngày không thể được chứng minh chỉ bằng một bài load test 10 phút. Test ngắn có thể cung cấp bằng chứng cho một criterion performance cụ thể, nhưng không thay thế cửa sổ đo availability dài hạn.

Ghi rõ:

- Cửa sổ yêu cầu.
- Cửa sổ quan sát thực tế.
- Cách xử lý khoảng thời gian thiếu dữ liệu.
- Có loại trừ maintenance hoặc planned downtime không.
- Mốc bắt đầu/kết thúc và timezone.

### Chuẩn hóa đơn vị

Đảm bảo các nguồn dùng cùng đơn vị: milliseconds/seconds, bytes/GiB, request/second, transaction/minute hoặc percentage. Tránh nhầm decimal và binary units, hoặc nhầm tỷ lệ phần trăm với phần trăm điểm.

### So sánh nhiều chiều

Không chỉ so sánh một giá trị tổng. Với dịch vụ phân vùng, xem:

- Theo region/zone.
- Theo endpoint/business operation.
- Theo tenant hoặc customer tier.
- Theo phiên bản.
- Theo dependency.
- Theo thời gian và workload phase.

Kết quả tổng thể có thể che giấu một phân vùng không đạt.

## 8. Đối chiếu các tiêu chí chức năng và dữ liệu

Functional acceptance cần xác nhận hành vi và kết quả nghiệp vụ đúng, không chỉ API trả status code thành công.

### Business journey

Với mỗi journey:

- Precondition và input có đúng không?
- Các bước có thực hiện theo thứ tự cần thiết không?
- Kết quả cuối có đúng trạng thái nghiệp vụ không?
- Side effect có xảy ra đúng số lần không?
- Dữ liệu có nhất quán giữa các service không?
- Có deadline hoặc freshness objective không?
- Error/timeout có được xử lý theo contract không?

### Data correctness

Đối chiếu:

- Schema và constraint.
- Referential integrity.
- Duplicate và idempotency.
- Ordering và eventual consistency.
- Reconciliation giữa source và downstream.
- Data retention, deletion và masking.
- Migration compatibility và rollback.

Không coi HTTP 200 là bằng chứng một giao dịch thành công nếu business state chưa được xác minh.

### Async processing

Với queue/worker, so sánh:

- Arrival rate và completion rate.
- Backlog và oldest message age.
- Retry count và retry age.
- DLQ count và poison message.
- Duplicate handling và idempotency.
- Processing deadline và business completion.

Một worker có throughput cao nhưng message critical thường xuyên quá deadline vẫn không đạt criterion nghiệp vụ.

## 9. Đối chiếu SLI/SLO và hiệu năng

Kết quả hiệu năng cần gắn với hành trình, workload và điều kiện đo. Mục tiêu là biết dịch vụ đáp ứng nhu cầu trong điều kiện dự kiến và có đủ headroom khi biến động.

### Availability

Xác định:

- Thành công được tính ở cấp request hay business transaction?
- Các lỗi client, server và dependency được xử lý thế nào?
- Partial outage có được phản ánh không?
- Cửa sổ đo và sample có đủ không?
- SLI được lấy từ góc nhìn nội bộ hay user-facing?

### Latency

Đối chiếu percentile theo operation và vùng. Xem cả latency của dependency trên critical path, queue wait time và thời gian xử lý bất đồng bộ nếu business journey không kết thúc ở HTTP response.

### Error rate

Phân loại:

- User/business rejection hợp lệ.
- Validation error.
- Application/server error.
- Dependency error.
- Timeout/cancellation.
- Retry exhaustion.
- Thao tác hoàn tất một phần.

Không gộp mọi response 4xx/5xx thành cùng một nhóm nếu criterion phân biệt chúng.

### Saturation và capacity

Đối chiếu:

- CPU/memory và throttling.
- Connection pool, thread pool và file descriptor.
- Database connection, lock và storage latency.
- Queue depth, consumer lag và worker concurrency.
- Network bandwidth và connection limit.
- Autoscaling response time.
- Quota và rate limit của dependency.

### Error budget

Nếu SLO dùng error budget, tính lượng budget đã tiêu thụ trong đúng measurement window. Phân biệt budget đã tiêu thụ trong test với budget production. Không cộng hai loại như cùng một số liệu.

## 10. Đối chiếu các tiêu chí vận hành

Một service có thể đạt functional/performance test nhưng vẫn chưa sẵn sàng cho đội vận hành. Cần đối chiếu cả khả năng phát hiện, điều tra, ứng phó và phục hồi.

### Ownership và on-call

- Owner có được xác định và có thể liên hệ?
- Primary/secondary có trong lịch trực đúng thời gian?
- Paging có tới đúng người và có acknowledgement?
- Escalation có kích hoạt khi không phản hồi?
- Backup có đủ quyền và đã thực hành?

### Alert và observability

- Alert có phát trong scenario kiểm thử?
- Severity và routing có đúng?
- Dashboard có giúp xác định service, region và dependency?
- Log/metric/trace có correlation context?
- Runbook link có truy cập được?
- Telemetry pipeline có phát hiện mất dữ liệu quan sát?

### Runbook và incident response

- Runbook đúng version và có bước kiểm tra an toàn?
- Người trực có thể thực hiện mà không cần chuyên gia duy nhất?
- Stop condition và escalation rõ?
- Incident commander và communication path có sẵn?
- Handoff có đủ trạng thái và next action?

### Backup và recovery

- Backup job thành công và có retention đúng?
- Restore có được thực hiện và data integrity được kiểm tra?
- RTO/RPO thực tế đạt mục tiêu?
- Failover/failback có được exercise?
- Reconciliation sau recovery có thể hoàn thành?

### Security và access

- Least privilege được kiểm tra bằng identity thực tế?
- Break-glass có approval, MFA, expiry và audit?
- Secret/certificate còn hiệu lực và có rotation plan?
- Audit event được tạo và truy xuất?
- Security alert được route đúng owner?

### Release và rollback

- Artifact/config version khớp kế hoạch?
- Change được phê duyệt?
- Rollback trigger có thể đo?
- Rollback rehearsal đạt tiêu chí?
- Migration có thể roll forward hoặc restore an toàn?
- Post-deployment verification có người sở hữu?

## 11. Đối chiếu dependency và vendor

Dependency có thể có SLA riêng, nhưng tiêu chí go-live cần phản ánh trải nghiệm end-to-end của dịch vụ.

### Các khía cạnh cần so sánh

- Availability và partial degradation.
- Latency và timeout.
- Quota, concurrency và burst limit.
- Error mapping và throttling.
- Support response và escalation.
- Maintenance/deprecation.
- Data durability, RTO/RPO và recovery.
- Region/failure domain và fourth-party dependency.

### Vendor SLA không thay thế SLI nội bộ

Vendor có thể báo availability đạt SLA trong khi service vẫn có lỗi do client timeout, quota, network hoặc cấu hình. Dùng synthetic monitoring và internal telemetry để kiểm chứng operation thực tế.

### Evidence thay thế

Nếu chưa thể test trực tiếp dependency, có thể xem contract, status history, synthetic result, architecture review hoặc sandbox test. Ghi rõ phạm vi và giới hạn. Không kết luận test production path đã pass nếu chỉ có bằng chứng sandbox.

## 12. Đánh giá tính ổn định của kết quả

Một kết quả đơn lẻ có thể đạt do may mắn, sample nhỏ hoặc workload không đủ khó. Với tiêu chí quan trọng, cần xem độ biến động và tính lặp lại.

### Lặp lại test

- Chạy nhiều lần khi test có yếu tố biến động.
- Giữ nguyên build/config hoặc ghi rõ thay đổi.
- So sánh kết quả giữa các lần chạy.
- Ghi flaky behavior và nguyên nhân chưa rõ.
- Không chỉ giữ lần chạy tốt nhất.

### Sample size và confidence

Tỷ lệ thành công 100% trên 20 request không cung cấp cùng mức tin cậy với 100% trên hàng triệu request. Ghi sample count và thời gian đo. Khi cần đánh giá thống kê, chọn phương pháp và mức confidence phù hợp với rủi ro.

### Variance và outlier

Xem xét:

- Standard deviation hoặc khoảng phân bố khi hữu ích.
- Percentile và tail latency.
- Thời gian warm-up và cache effect.
- Traffic mix.
- Autoscaling delay.
- Dependency fluctuation.
- Test harness bottleneck.

Nếu một lần chạy không đạt, không được bỏ qua chỉ vì lần tiếp theo pass. Cần giải thích biến động và xác định liệu criterion có yêu cầu mọi lần chạy đạt hay một tỷ lệ đạt trong một quy trình lặp đã định.

### So sánh baseline

So sánh với:

- Acceptance threshold.
- Baseline trước thay đổi.
- Phiên bản production hiện tại.
- SLO và error budget.
- Kết quả load/failure test trước đó.

Một phiên bản có thể vẫn dưới threshold nhưng suy giảm đáng kể so với baseline. Đó là tín hiệu cần điều tra ngay cả khi criterion tuyệt đối chưa fail.

## 13. Phân loại kết quả đánh giá

Sử dụng trạng thái nhất quán để không che giấu dữ liệu thiếu hoặc kết quả không đạt.

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Pass | Kết quả đáp ứng criterion với evidence phù hợp | Reviewer xác nhận và lưu evidence |
| Fail | Kết quả không đáp ứng criterion | Tạo defect/finding, đánh giá risk và retest |
| Partial | Một phần scope đạt, phần khác chưa đạt | Ghi rõ phạm vi đạt/chưa đạt và giới hạn rollout nếu phù hợp |
| Inconclusive | Kết quả hoặc evidence không đủ để kết luận | Thu thập thêm dữ liệu hoặc chọn phương pháp khác |
| Blocked | Không thể thực hiện vì prerequisite/dependency | Gỡ blocker hoặc đánh giá residual risk |
| Not Run | Chưa thực hiện | Lập lịch hoặc quyết định ngoại lệ |
| N/A | Criterion không áp dụng, có rationale | Reviewer xác nhận applicability |
| Accepted Risk | Chưa đạt nhưng residual risk được chấp nhận đúng thẩm quyền | Theo dõi mitigation và expiry |

### Partial không phải Pass

Nếu test đạt ở region A nhưng chưa chạy ở region B, kết quả tổng thể chỉ có thể được ghi Partial hoặc Inconclusive theo quy tắc đã định. Không tổng hợp thành Pass cho toàn service.

### N/A không phải cách bỏ qua

N/A cần điều kiện áp dụng được xác định từ service profile và người xác nhận. Nếu thiếu dữ liệu về việc criterion có áp dụng hay không, dùng Inconclusive hoặc Blocked.

### Accepted Risk không thay đổi observed result

Giữ kết quả Fail/Partial/Blocked ban đầu và ghi riêng risk decision. Điều này bảo đảm người review sau hiểu điều gì đã được kiểm chứng và điều gì được chấp nhận.

## 14. Đánh giá deviation và tolerance

Không phải mọi sai lệch đều có cùng mức ảnh hưởng. Cần xác định tolerance đã được định nghĩa trước hay đang được đề xuất sau khi kết quả xuất hiện.

### Deviation record

Ghi:

- Criterion ID và version.
- Expected result/threshold.
- Actual result.
- Mức deviation.
- Scope và thời gian ảnh hưởng.
- Nguồn dữ liệu và giới hạn.
- Nguyên nhân đã xác nhận hoặc giả thuyết.
- Risk/impact.
- Mitigation.
- Owner, due date và decision authority.

### Tolerance band

Một số tiêu chí có thể định nghĩa trước vùng dung sai, ví dụ:

- Target: p95 latency không quá 700 ms.
- Warning band: trên 700 ms tới 750 ms.
- Fail threshold: trên 750 ms.

Nếu dùng warning band, quy định rõ điều kiện và người review. Không tạo tolerance band sau khi kết quả fail nếu chưa có phê duyệt và phân tích tác động.

### Phân biệt deviation với measurement error

Nếu kết quả khác thường, xác minh:

- Query hoặc aggregation có đúng không?
- Clock hoặc telemetry có lệch không?
- Test harness có nghẽn không?
- Có thay đổi environment không?
- Sample có bị thiếu hoặc duplicate không?

Chỉ kết luận measurement error khi có bằng chứng. Không loại bỏ kết quả bất lợi bằng cách gọi nó là nhiễu.

## 15. Xử lý kết quả không đạt

Kết quả Fail cần được chuyển thành hành động có thể theo dõi.

### Phân loại nguyên nhân

- Product defect.
- Configuration error.
- Environment mismatch.
- Dependency/vendor limitation.
- Capacity/performance bottleneck.
- Missing operational control.
- Invalid test/data/harness.
- Requirement/criterion conflict.
- Evidence/telemetry gap.

### Quy trình xử lý

1. Bảo toàn execution record và evidence gốc.
2. Xác định criterion, risk và scope bị ảnh hưởng.
3. Phân loại severity/priority.
4. Tìm nguyên nhân đã xác nhận và giả thuyết.
5. Chỉ định owner, mitigation và due date.
6. Xác định test/retest cần chạy.
7. Đánh giá ảnh hưởng tới lịch go-live.
8. Review lại kết quả và residual risk.

### Retest

Sau khi sửa:

- Ghi build/config mới.
- Chạy lại criterion thất bại.
- Chạy regression cho phần liên quan.
- So sánh kết quả trước/sau.
- Thu evidence mới.
- Reviewer xác nhận.

Không ghi đè kết quả fail cũ. Lịch sử cần thể hiện lỗi đã xảy ra và cách nó được xử lý.

### Khi chưa thể sửa

Cân nhắc:

- Giảm scope/capability.
- Dùng feature flag hoặc degraded mode.
- Rollout theo canary.
- Thêm monitoring và người trực.
- Hoãn go-live.
- Chấp nhận residual risk nếu policy cho phép.

Các lựa chọn này cần decision authority và điều kiện cụ thể. Không dùng workaround nếu nó tạo rủi ro dữ liệu hoặc bảo mật lớn hơn.

## 16. Tổng hợp kết quả theo gate và mức rủi ro

Một dashboard có 95% item pass vẫn có thể không sẵn sàng nếu 5% còn lại chứa một hard gate về dữ liệu hoặc security. Cần tổng hợp theo gate và risk tier, không chỉ theo tỷ lệ hoàn thành.

### Các chiều tổng hợp

- Số criterion applicable và trạng thái.
- Mandatory gate pass/fail/blocked.
- Finding theo Critical/High/Medium/Low.
- Residual risk và risk acceptance đang hiệu lực.
- Evidence gap và evidence quá hạn.
- Scope đã được kiểm chứng.
- Defect mở và retest status.
- Owner, due date và blocker.
- Mức sẵn sàng của on-call, support và recovery.

### Ma trận quyết định tham khảo

| Kết quả | Gate bắt buộc | Residual risk | Quyết định đề xuất |
|---|---|---|---|
| Tất cả đạt | Pass | Trong ngưỡng | Go |
| Một số mục khuyến nghị chưa đạt | Pass | Có owner và kế hoạch | Go kèm action |
| Gap giới hạn, có guardrail | Pass hoặc exception được phép | Được chấp nhận đúng thẩm quyền | Conditional Go |
| Gate critical fail | Fail | Không thể kiểm soát | No-go |
| Evidence quan trọng thiếu | Chưa xác định | Không đủ cơ sở | Deferred/No-go theo policy |
| Một phần region/capability chưa đạt | Partial | Có thể giới hạn scope | Go chỉ trong scope đã chứng minh nếu được duyệt |

### Không dùng điểm trung bình để bù hard gate

Một service có thể pass nhiều tiêu chí nhưng vẫn không đạt điều kiện triển khai vì không có khả năng restore dữ liệu hoặc không thể phát hiện security incident. Hard gate phải được xem độc lập.

## 17. Đối chiếu kết quả trong canary và progressive rollout

Go-live có thể diễn ra theo nhiều giai đoạn. Mỗi giai đoạn cần tiêu chí riêng và điều kiện mở rộng hoặc dừng.

### Trước canary

- Các mandatory gate đã đạt.
- Artifact/config được xác nhận.
- Baseline production hiện tại được lưu.
- Canary scope và traffic limit rõ.
- Dashboard/alert và on-call sẵn sàng.
- Rollback trigger và authority đã xác định.

### Trong canary

So sánh:

- Error rate và latency với baseline.
- Business transaction success.
- Saturation và dependency behavior.
- Queue age/backlog.
- Data correctness và side effect.
- Alert volume và actionable page.
- Metric theo region/tenant/version.

### Điều kiện mở rộng

Chỉ mở rộng khi:

- Measurement window đủ dài theo kế hoạch.
- Metric nằm trong ngưỡng.
- Không có critical incident hoặc data integrity issue.
- Không có unexpected alert/noise hoặc saturation.
- Owner/reviewer xác nhận evidence.

### Điều kiện dừng/rollback

- SLI vượt stop threshold.
- Business transaction sai hoặc mất dữ liệu.
- Dependency throttling hoặc retry storm.
- Error budget burn vượt policy.
- Alert/telemetry không hoạt động.
- Không có người chịu trách nhiệm xử lý.

Không mở rộng chỉ vì canary “chưa có ai phàn nàn”. Cần xem telemetry và business result trong đúng cửa sổ.

## 18. Đối chiếu kết quả sau go-live

Một số tiêu chí chỉ có thể được xác minh đầy đủ trong production. Sau khi rollout, cần so sánh actual production behavior với tiêu chí và baseline đã duyệt.

### Production verification

- Synthetic journey từ network path đại diện.
- Real user/business transaction metrics.
- SLI/SLO và error budget.
- Capacity, autoscaling và quota.
- Dependency latency/error/throttling.
- Queue backlog và processing deadline.
- Alert routing và on-call acknowledgement.
- Data consistency và reconciliation.

### Observation window

Xác định trước:

- Thời gian theo dõi.
- Traffic hoặc transaction volume tối thiểu.
- Các business cycle phải bao phủ.
- Người chịu trách nhiệm.
- Điều kiện mở rộng, giữ nguyên hoặc rollback.
- Cách kết thúc enhanced monitoring.

Một giờ không có lỗi có thể chưa đủ cho dịch vụ có batch chạy mỗi đêm hoặc chu kỳ thanh toán theo tuần.

### So sánh với baseline

Giữ baseline của version trước và candidate mới. Theo dõi thay đổi về:

- Latency distribution.
- Error rate và business success.
- Resource utilization.
- Dependency behavior.
- Queue completion và freshness.
- Alert volume.

Nếu traffic hoặc điều kiện bên ngoài khác nhau, ghi rõ trước khi kết luận regression hoặc improvement.

## 19. Lập báo cáo đối chiếu kết quả

Báo cáo cần giúp người không trực tiếp chạy test hiểu tiêu chí, kết quả, bằng chứng, sai lệch và tác động tới quyết định.

### Cấu trúc báo cáo

- Service/release/environment/scope.
- Ngày đánh giá và người tham gia.
- Baseline artifact/config.
- Danh sách criteria và nguồn.
- Observed results và measurement window.
- Evidence references.
- Evaluation status.
- Deviation, defect, blocker và limitation.
- Residual risk và risk acceptance.
- Gate summary.
- Go/no-go recommendation.
- Owner, action và due date.
- Decision authority và sign-off.

### Bảng kết quả

| Criterion | Expected | Actual | Status | Evidence | Owner |
|---|---|---|---|---|---|
| AC-01 Availability | Theo SLO đã duyệt | Giá trị đo và window | Pass/Fail | Dashboard/report | SRE |
| AC-02 p95 latency | Ngưỡng đã duyệt | Percentile và sample | Pass/Fail | Load report | Performance owner |
| AC-03 Restore | RTO/RPO mục tiêu | Thời gian và integrity result | Pass/Fail | Restore report | Data owner |
| AC-04 Alert routing | Primary/secondary nhận đúng | Paging event | Pass/Fail | Paging record | Operations |

Không điền số liệu ví dụ vào báo cáo thực tế. Actual phải lấy từ nguồn đã xác minh.

### Executive summary

Tóm tắt:

- Scope đã kiểm chứng.
- Số gate đạt/chưa đạt.
- Rủi ro critical/high còn mở.
- Evidence gap chính.
- Recommendation và điều kiện.
- Người có quyền quyết định.

Không chỉ đưa một tỷ lệ pass tổng thể mà bỏ qua gate và risk.

## 20. Ví dụ: đối chiếu kết quả go-live của Order Service

Giả sử Order Service xử lý tạo đơn, thanh toán, lưu database và phát event cho inventory worker. Kế hoạch chấp nhận đã xác định các tiêu chí về business journey, latency, queue, restore, alert và rollback.

### Kết quả thu thập

| Criterion | Expected | Actual | Đánh giá |
|---|---|---|---|
| Create-order journey | Order/payment state nhất quán | E2E test và reconciliation đạt | Pass |
| p95 create-order latency | Không vượt 800 ms trong peak profile | 760 ms, đủ sample theo test plan | Pass |
| Payment dependency | Error/timeout trong giới hạn | Một số timeout tăng khi burst | Fail hoặc Partial theo rule đã định |
| Queue oldest age | Không vượt deadline critical | p99 age vượt ngưỡng trong burst | Fail |
| Database restore | Đạt RTO/RPO | Restore chưa chạy trên version candidate | Blocked/Inconclusive |
| Alert routing | Page đúng primary và escalation secondary | Simulation đạt | Pass |
| Rollback | Khôi phục version ổn định và xác minh giao dịch | Rehearsal đạt | Pass |

### Phân tích

- Functional journey đạt trong test bình thường nhưng dependency timeout tăng khi burst.
- Queue backlog cho thấy worker không drain đủ nhanh dưới điều kiện đó.
- Restore chưa được thực hiện trên version candidate nên chưa có bằng chứng recovery đầy đủ.
- Alert routing và rollback rehearsal đã được xác minh.

Không thể dùng số lượng tiêu chí pass để kết luận service sẵn sàng nếu restore là mandatory gate hoặc queue deadline ảnh hưởng business-critical transaction.

### Các phương án

1. Hoãn production để điều chỉnh retry/concurrency, chạy lại burst test và restore exercise.
2. Giới hạn rollout ở capability không ghi dữ liệu critical nếu kiến trúc và business cho phép.
3. Conditional Go chỉ khi policy cho phép, queue guardrail hoạt động, restore gap không vi phạm hard gate và risk owner có thẩm quyền chấp nhận.

### Quyết định minh họa

Nếu restore là hard gate theo criticality, quyết định là No-go cho production write path tới khi restore evidence đạt. Team xử lý retry/concurrency, xác minh queue drain và chạy restore trên version candidate. Sau khi reviewer xác nhận evidence mới, ORR được mở lại.

Ví dụ cho thấy kết quả cần được đọc cùng criterion, scope, risk và gate; một nhóm kết quả tốt không bù được một điều kiện bắt buộc chưa đạt.

## 21. Mẫu acceptance evaluation record

Mẫu YAML dưới đây minh họa cách lưu expected result, observed result, evidence và evaluation riêng biệt:

~~~yaml
acceptance_evaluation:
  id: "EVAL-ORDER-GOLIVE-008"
  service: "order-service"
  release: "3.4.0"
  environment: "pre-production"
  evaluated_at: "2026-12-01T09:00:00Z"
  evaluator: "reliability-validation-owner"
criteria:
  - criterion_id: "AC-PERF-01"
    source: "order-service-slo"
    scope:
      operation: "create-order"
      region: "primary"
      workload: "peak-profile-v2"
    expected:
      metric: "p95_latency_ms"
      operator: "<="
      threshold: 800
      window: "15m"
    observed:
      value: 760
      sample_count: 120000
      window_start: "2026-12-01T08:00:00Z"
      window_end: "2026-12-01T08:15:00Z"
    status: "pass"
    evidence_ref: "LOAD-REPORT-ORDER-882"
    reviewer: "performance-reviewer"
  - criterion_id: "AC-REC-01"
    source: "approved-recovery-objective"
    expected:
      rto_minutes: 30
      rpo_minutes: 5
    observed: null
    status: "blocked"
    blocker: "Restore exercise not run on candidate version"
    owner: "database-service-owner"
decision:
  recommendation: "no-go"
  authority: "release-go-no-go-authority"
  rationale: "Mandatory recovery criterion remains unverified"
  next_review_condition: "Restore exercise and data validation pass"
~~~

Các ID, ngưỡng, thời gian và tên role là ví dụ. Trong hệ thống thật, expected threshold phải lấy từ nguồn đã duyệt, còn observed value phải trỏ tới report gốc.

## 22. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận kết quả thực tế đã được so sánh với tiêu chí đúng phiên bản, đúng scope và có đủ bằng chứng để đưa ra quyết định.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| Acceptance criteria register | Nguồn, version, scope, threshold và gate |
| Release baseline | Commit, artifact, config, schema và dependency version |
| Execution records | Run ID, environment, workload, thời gian và người thực hiện |
| Observed result reports | Kết quả gốc, aggregation, sample và measurement window |
| Evidence register | Source, provenance, timestamp, access và reviewer |
| Scope/equivalence assessment | Khác biệt giữa test environment và target production |
| Evaluation matrix | Expected, actual, status, deviation và owner |
| Defect/deviation register | Finding, severity, mitigation, retest và due date |
| Risk acceptance | Residual risk, approver, guardrail và expiry |
| Go-live report | Gate summary, recommendation và decision authority |
| Canary/production observation plan | Metric, window, owner và stop/rollback trigger |
| Sign-off/decision record | Quyết định, phạm vi, điều kiện và evidence tham chiếu |

### Câu hỏi ORR

- Tiêu chí có nguồn và phiên bản có hiệu lực không?
- Expected và actual có cùng scope, unit, timeframe và measurement method không?
- Kết quả có đúng release candidate và configuration không?
- Sample, workload và environment có đủ đại diện không?
- Evidence có provenance, integrity và freshness phù hợp không?
- Kết quả Fail, Partial, Blocked và Inconclusive có được giữ đúng trạng thái không?
- Sai lệch có risk, owner, mitigation và retest plan không?
- Mandatory gate có đạt hoặc có quyết định ngoại lệ được phép không?
- Residual risk có người chấp nhận đúng thẩm quyền không?
- Canary/production observation có metric, window và stop trigger không?
- Người ra quyết định có thể truy vết kết luận tới evidence không?

Nếu expected criteria hoặc observed result không truy xuất được, ORR chưa có cơ sở để ghi nhận tiêu chí đó là Pass.

## 23. Checklist trước khi chốt kết quả go-live

Trước khi trình quyết định:

- [ ] Nguồn và version của acceptance criteria đã được xác nhận.
- [ ] Mandatory gate, objective, conditional và advisory item được phân loại.
- [ ] Scope của criterion và observed result được chuẩn hóa.
- [ ] Release baseline gồm artifact, config, schema và dependency version.
- [ ] Measurement window, timezone, unit và aggregation được xác định.
- [ ] Actual result có source, run ID, sample và metadata.
- [ ] Evidence được kiểm tra provenance, integrity, completeness và freshness.
- [ ] Workload/environment khác biệt được đánh giá về tính đại diện.
- [ ] Functional/data correctness được kiểm tra ở business level.
- [ ] SLI/SLO, latency, error, saturation và capacity được đối chiếu.
- [ ] Alert, on-call, runbook, recovery và rollback có kết quả exercise.
- [ ] Dependency/vendor quota, support và failure behavior được xem xét.
- [ ] Pass/Fail/Partial/Blocked/Inconclusive/N/A/Accepted Risk được phân biệt.
- [ ] Deviation và defect có owner, severity, mitigation và retest.
- [ ] Gate critical không bị bù bằng tỷ lệ pass tổng thể.
- [ ] Risk acceptance có authority, scope, expiry và guardrail.
- [ ] Canary/production observation có window, owner và stop trigger.
- [ ] Báo cáo và decision record liên kết tới evidence.

## Kết luận

Đối chiếu kết quả thực tế với tiêu chí chấp nhận đòi hỏi cùng một định nghĩa về scope, version, workload, thời gian và phương pháp đo. Evidence cần có nguồn gốc, đủ mới, đại diện cho điều kiện cần chứng minh và có thể được reviewer kiểm tra. Kết quả phải giữ đúng trạng thái Pass, Fail, Partial, Blocked hoặc Inconclusive; quyết định chấp nhận rủi ro được ghi riêng và đúng thẩm quyền.

Khi expected criteria, observed result, deviation, residual risk và go-live decision được liên kết rõ ràng, ORR có thể xác định dịch vụ đã đáp ứng điều kiện triển khai hay còn cần khắc phục. Sau khi go-live, cùng tiêu chí và baseline tiếp tục được dùng để theo dõi canary, xác minh production và quyết định mở rộng hoặc rollback an toàn.
