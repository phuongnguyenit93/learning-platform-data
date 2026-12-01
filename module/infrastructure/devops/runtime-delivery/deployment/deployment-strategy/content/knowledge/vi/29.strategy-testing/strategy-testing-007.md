# Kiểm tra hệ thống phân tích khi thiếu số liệu hoặc mất nhóm đối chứng

> **Chương:** Kiểm thử chiến lược  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của hệ thống phân tích trong quyết định tiếp tục, tạm dừng hoặc dừng một lần progressive delivery.
2. Phân biệt metric bằng 0 với metric bị thiếu, đến trễ, stale, sai nhãn hoặc không đủ sample.
3. Xác định khi nào nhóm đối chứng (control) không còn hợp lệ hoặc không còn quan sát được.
4. Thiết kế quy tắc chất lượng dữ liệu trước khi tính error rate, latency delta hoặc business metric.
5. Kiểm thử các trạng thái PASS, FAIL, INCONCLUSIVE và ERROR bằng fixture xác định được.
6. Phát hiện sai lệch do traffic mix, sample size, time window, cohort contamination và metric cardinality.
7. Định nghĩa fallback an toàn khi thiếu candidate metric, control metric hoặc cả hai.
8. Kiểm thử end-to-end từ telemetry collector đến analysis engine, release gate và hành động rollout.
9. Tạo fault-injection scenarios để chứng minh hệ thống không tự promotion khi không đủ bằng chứng.
10. Viết test report và runbook để người vận hành hiểu vì sao một quyết định được đưa ra.

## 1. Bối cảnh: hệ thống phân tích đang quyết định điều gì?

Trong Canary hoặc progressive delivery, hệ thống thường so sánh candidate với stable/control trong cùng một khoảng thời gian. Nó có thể đánh giá:

- Tỷ lệ lỗi HTTP hoặc lỗi nghiệp vụ.
- p95/p99 latency.
- Tỷ lệ timeout và retry.
- Tỷ lệ giao dịch thành công.
- Database/queue saturation.
- Một số chỉ số business như tìm kiếm thành công, đơn hàng được tạo hoặc cập nhật catalog.
- Các guardrail tuyệt đối như SLO, error budget hoặc giới hạn tài nguyên.

Kết quả phân tích có thể điều khiển một trong các hành động:

- **Promote:** tăng traffic hoặc chuyển sang bước phát hành tiếp theo.
- **Hold/Pause:** giữ nguyên exposure để chờ thêm dữ liệu hoặc điều tra.
- **Abort/Rollback:** dừng candidate hoặc đưa traffic về stable theo runbook.
- **Inconclusive:** chưa đủ bằng chứng để kết luận an toàn hay có lỗi.

Bài học này tập trung vào tình huống hệ thống phân tích thiếu dữ liệu hoặc mất nhóm đối chứng. Đây là vấn đề về độ tin cậy của quyết định: khi dữ liệu không đủ, hệ thống phải thể hiện rõ trạng thái chưa thể kết luận, không được diễn giải sự vắng mặt của dữ liệu thành kết quả tốt.

### 1.1. Ví dụ tình huống

Một dịch vụ Catalog API triển khai candidate v2 ở mức 10% traffic. Analysis engine dự kiến so sánh candidate với stable v1 trong 10 phút gần nhất.

Trong cửa sổ đó:

- Candidate phát metric bình thường.
- Stable metric bị mất trong 4 phút do scrape target lỗi.
- Một số series candidate không còn label release.
- Dashboard hiển thị error rate stable là 0 vì query trả về empty vector được chuyển thành 0.
- Analysis engine thấy candidate error rate thấp hơn stable và tự động tăng traffic lên 25%.

Quyết định này không hợp lệ. Hệ thống đã so sánh số đo có thật với một giá trị được tạo ra từ dữ liệu thiếu. Mục tiêu của bài thực hành là thiết kế và kiểm thử để tình huống như vậy không thể dẫn tới promotion.

## 2. Phân biệt thiếu dữ liệu với giá trị bằng không

Đây là quy tắc nền tảng của toàn bộ hệ thống phân tích.

| Trạng thái | Ý nghĩa | Ví dụ | Cách xử lý |
|---|---|---|---|
| Observed zero | Có quan sát hợp lệ và giá trị bằng 0 | 0 lỗi trên 2.000 request hợp lệ | Giữ giá trị 0 và kèm sample count |
| Missing | Không có observation | Series không tồn tại | Đánh dấu thiếu |
| Stale | Có dữ liệu cũ nhưng quá hạn | Sample cuối cách hiện tại 8 phút | Không dùng như số đo hiện tại |
| Delayed | Dữ liệu chưa đến đủ | Telemetry pipeline đang trễ | Chờ trong giới hạn đã định |
| Partial | Chỉ có một phần bucket/instance/region | 3/5 Pod có sample | Tính coverage và áp policy |
| Invalid | Giá trị không thể dùng | NaN, infinity, negative count | Đánh dấu invalid |
| Low sample | Có dữ liệu nhưng sample chưa đủ | 4 request trong cửa sổ | Inconclusive |
| Label mismatch | Dữ liệu có nhưng không phân loại được | Thiếu release hoặc cohort label | Không gán nhầm vào control/candidate |

**Không được biến missing thành zero chỉ để biểu đồ hoặc phép tính có kết quả.** Một metric bằng 0 chỉ đáng tin khi hệ thống có bằng chứng rằng nguồn đã được quan sát và denominator phù hợp.

### 2.1. Null, empty series và zero denominator

Ba trường hợp này khác nhau:

- **value = 0:** nguồn có observation và đo được giá trị bằng 0.
- **value = null** hoặc không có series: không có số đo.
- **requests = 0:** không có mẫu để tính tỷ lệ lỗi.

Ví dụ:

\[
error\_rate = \frac{errors}{requests}
\]

Nếu errors = 0 và requests = 0, kết quả không phải 0%; kết quả là không xác định vì không có mẫu.

Nếu errors không có nhưng requests = 1000, vẫn cần biết metric errors có được export đúng không. Không tự suy luận missing error counter đồng nghĩa không có lỗi.

### 2.2. Quy tắc biểu diễn nội bộ

Analysis engine nên giữ metadata cho mỗi observation:

- value.
- status: observed, missing, stale, partial hoặc invalid.
- sample_count/denominator.
- observed_at và window_start/window_end.
- source và query/version.
- series_count hoặc coverage.
- labels dùng để phân loại.
- quality_reason.

Không chỉ trả về một floating-point number. Nếu API nội bộ chỉ trả số, các trạng thái thiếu và invalid dễ bị ép thành zero hoặc bị bỏ qua trong phép tổng hợp.

## 3. Vai trò và tính hợp lệ của nhóm đối chứng

### 3.1. Control group là gì?

Trong Canary analysis, control group là phần traffic hoặc cohort đại diện đang chạy phiên bản stable, được dùng làm đối chiếu với candidate trong cùng khoảng thời gian.

Một control hợp lệ cần:
- Được xác định trước khi bắt đầu phân tích.
- Chạy phiên bản stable đã biết.
- Có traffic và workload có thể so sánh.
- Được quan sát trong cùng time window hoặc window có căn chỉnh rõ.
- Có metric labels phân biệt control và candidate.
- Không bị candidate traffic trộn vào.
- Không có thay đổi cấu hình khác biệt ngoài những gì đã ghi nhận.
- Có sample đủ lớn cho kết luận dự kiến.

Control group không đơn thuần là "mọi thứ không phải candidate". Nó phải là nhóm đã được định nghĩa, đo được và không bị contamination.

### 3.2. Những nguyên nhân làm mất control

- Stable Pod/instance ngừng export metrics.
- Route stable về 0% nên không còn sample.
- Stable và candidate dùng chung label khiến series bị gộp.
- Control version bị thay đổi giữa observation window.
- Một deployment khác ghi đè stable backend.
- Traffic cohort được route sai.
- Control có lỗi riêng hoặc đang degraded trước khi thử nghiệm.
- Scrape/remote-write pipeline bị gián đoạn.
- Query lọc nhầm namespace, cluster, region hoặc service.
- Label cardinality hoặc relabeling làm mất identity.

### 3.3. Control mất không có nghĩa candidate tốt

Khi control không còn quan sát được, hệ thống không thể kết luận candidate tốt hơn control. Candidate có thể vẫn được đánh giá bằng absolute guardrail độc lập, nhưng kết quả đó không thay thế phép so sánh tương đối nếu policy yêu cầu control.

Ví dụ:
- Candidate error rate dưới SLO tuyệt đối.
- Control error rate missing.
- Analysis engine không đủ bằng chứng để so sánh regression giữa hai version.
- Có thể giữ candidate ở mức traffic hiện tại nếu policy cho phép, nhưng không được tự động promote dựa trên phép so sánh không tồn tại.

Hành động mặc định an toàn là INCONCLUSIVE và giữ hoặc giảm exposure theo policy đã định trước. Không tự tạo control giả từ dữ liệu candidate.

### 3.4. Historical baseline không phải control tương đương

Historical baseline có thể hữu ích khi control trực tiếp mất, nhưng chỉ khi có quy tắc được định nghĩa trước và đánh giá comparability:

- Cùng service/endpoint và metric definition.
- Traffic mix tương đương.
- Cùng thời điểm trong ngày/ngày trong tuần nếu có seasonality.
- Cấu hình và dependency tương thích.
- Không có incident hoặc maintenance làm baseline bất thường.
- Cửa sổ đủ gần và đủ dài.
- Có uncertainty/variance được tính đến.

Historical baseline không nên được thay thế ngầm cho live control. Kết quả phải ghi rõ phương pháp và hạ mức tin cậy; policy có thể chỉ cho phép dùng nó để cảnh báo, không cho promotion tự động.

## 4. Kiến trúc hệ thống phân tích cần kiểm thử

Một luồng điển hình:

```mermaid
flowchart LR
    A[Stable and candidate workloads] --> B[Metrics and event exporters]
    B --> C[Collector / remote write]
    C --> D[Time-series store]
    D --> E[Query and normalization]
    E --> F[Data quality checks]
    F --> G[Analysis engine]
    G --> H[Release gate]
    H --> I[Promote / Hold / Abort]
    F --> J[Quality status and diagnostics]
    G --> K[Decision record]
```

Mỗi lớp có thể làm mất hoặc biến dạng dữ liệu:

| Lớp | Failure mode | Dấu hiệu |
|---|---|---|
| Application instrumentation | Không export metric | Series biến mất |
| Scrape/collector | Target down, scrape timeout | Scrape gap |
| Remote write | Queue/backpressure/drop | Data arrival delay |
| Time-series store | Query timeout, retention, compaction | Missing range hoặc query error |
| Query layer | Filter/aggregation sai | Sai cohort hoặc zero series |
| Normalization | Missing bị đổi thành 0 | Giá trị giả |
| Analysis engine | Bỏ qua sample thiếu | Decision vẫn pass |
| Release gate | Default action promote | Promotion khi inconclusive |
| UI/audit | Không hiển thị reason | Operator không hiểu quyết định |

Kiểm thử phải bao phủ cả data path lẫn control path. Một query trả đúng null không đủ nếu release gate vẫn diễn giải null thành pass.

## 5. Định nghĩa trạng thái kết quả phân tích

Nên tách rõ chất lượng dữ liệu khỏi kết quả hiệu năng.

### 5.1. Trạng thái chất lượng dữ liệu

| Status | Ý nghĩa | Điều kiện ví dụ |
|---|---|---|
| VALID | Đủ dữ liệu và đạt kiểm tra chất lượng | Fresh, coverage và sample đạt |
| PARTIAL | Có một phần dữ liệu nhưng thiếu coverage | Một số instance/series mất |
| STALE | Observation cũ hơn freshness threshold | Sample cuối quá hạn |
| MISSING | Không có dữ liệu cần thiết | Không có control series |
| INVALID | Dữ liệu sai schema/giá trị/label | NaN hoặc denominator âm |
| QUERY_ERROR | Không truy vấn được nguồn | Timeout/permission/store error |

### 5.2. Trạng thái quyết định rollout

| Decision | Ý nghĩa | Hành động |
|---|---|---|
| PASS | Dữ liệu hợp lệ và các guardrail đạt | Có thể xét promote |
| FAIL | Dữ liệu hợp lệ và có guardrail bị vi phạm | Pause/abort/rollback theo severity |
| INCONCLUSIVE | Dữ liệu không đủ để kết luận | Không promote; giữ hoặc giảm exposure theo policy |
| ERROR | Hệ thống phân tích không thực hiện được | Không promote; báo lỗi hệ thống |
| NOT_APPLICABLE | Metric không áp dụng theo contract | Bỏ qua có lý do đã định nghĩa trước |

MISSING không phải PASS; QUERY_ERROR không phải FAIL của candidate; INCONCLUSIVE không phải PASS hoặc FAIL.

### 5.3. Tách decision từ data quality

Ví dụ:
- Candidate error rate 2%, control hợp lệ 0,1%, sample đủ: VALID + FAIL.
- Candidate metric hợp lệ, control missing: MISSING + INCONCLUSIVE.
- Cả hai metric hợp lệ, candidate đạt: VALID + PASS.
- Query backend timeout: QUERY_ERROR + ERROR.
- Metric không được yêu cầu cho workload này và đã khai báo N/A: NOT_APPLICABLE.

Thiết kế hai tầng này giúp audit giải thích được hệ thống đã có dữ liệu gì và tại sao chọn hành động đó.

## 6. Quy tắc chất lượng dữ liệu trước khi phân tích

### 6.1. Freshness

Mỗi metric cần freshness threshold dựa trên scrape interval và telemetry latency.

Ví dụ:
- Scrape mỗi 30 giây.
- Pipeline p99 arrival delay 60 giây.
- Freshness threshold cho decision window có thể đặt 120 giây.

Đây chỉ là ví dụ. Không chọn threshold nhỏ hơn độ trễ bình thường của pipeline nếu không muốn tạo false missing. Cũng không đặt threshold quá dài khiến analysis dùng số liệu stale.

Kiểm tra:
- observed_at mới nhất.
- Khoảng cách giữa các sample.
- Arrival delay.
- Window end có nằm trong quá khứ đủ xa để data hoàn tất không.
- Clock skew giữa source và query system.

### 6.2. Coverage

Coverage có thể tính theo số instance/series quan sát được trên số instance/series kỳ vọng:

\[
coverage = \frac{observed\_series}{expected\_series}
\]

Ví dụ 5 Pod kỳ vọng, chỉ 4 Pod có metric hợp lệ thì coverage là 80%. Tuy nhiên, không phải mọi series đều có trọng số ngang nhau. Một Pod xử lý 70% traffic mất metric có thể nghiêm trọng hơn một Pod idle.

Có thể đo thêm:
- Request-weighted coverage.
- Region/zone coverage.
- Endpoint coverage.
- Cohort coverage.
- Time-bucket coverage.

Policy phải nêu coverage dimension nào quyết định validity.

### 6.3. Sample size và denominator

Với error rate, cần cả số lỗi và số request. Với latency percentile, cần số observation đủ lớn và biết cách tính percentile.

Ví dụ:
- 0 lỗi / 10 request không đủ chứng minh regression thấp.
- 0 lỗi / 20.000 request có ý nghĩa hơn, nhưng vẫn cần confidence interval và kiểm tra tính đại diện.
- p99 trên 15 request không ổn định để làm promotion gate.

Không dùng metric aggregate đã mất denominator nếu cần kiểm tra sample adequacy.

### 6.4. Completeness theo thời gian

Một window 10 phút có thể chỉ có dữ liệu 6 phút. Không được chia tổng lỗi cho tổng request của 10 phút nếu phần dữ liệu thiếu không được nhận diện.

Tạo time buckets, ví dụ 1 phút/bucket:
- Xác định bucket kỳ vọng.
- Kiểm tra mỗi bucket có sample.
- Đánh dấu missing bucket.
- Tính coverage theo thời gian.
- Kiểm tra khoảng gap liên tục dài nhất.

Một window có 90% coverage nhưng mất toàn bộ 1 phút đầu khi candidate vừa nhận traffic có thể làm kết quả sai.

### 6.5. Label integrity

Các label quan trọng thường gồm:
- service.
- environment.
- release/version.
- traffic track/cohort.
- region/cluster.
- endpoint hoặc operation.
- status class.

Nếu thiếu label version, không gán series vào stable theo default. Nếu label có giá trị không nằm trong allowlist, đánh dấu invalid/unclassified và phát cảnh báo.

### 6.6. Counter reset và aggregation

Counter có thể reset khi process restart. Query cần xử lý reset đúng. Không cộng các counter raw theo cách gây negative delta hoặc double count.

Kiểm tra:
- Counter reset.
- Duplicate samples.
- Out-of-order sample.
- Histogram bucket consistency.
- Unit mismatch (ms so với seconds).
- Aggregation trước/sau khi chia cohort.
- Cardinality explosion.

## 7. Kiểm tra tính hợp lệ của control group

### 7.1. Control contract

Mỗi experiment/release cần khai báo control contract:

- Control identity/version.
- Routing rule/cohort assignment.
- Expected traffic share hoặc minimum request count.
- Metric set và labels.
- Observation window.
- Config revision.
- Dependency/region scope.
- Exclusion criteria.
- Điều kiện mất control.
- Fallback policy được phê duyệt.

Không suy ra control chỉ từ tên stable nếu routing hoặc label có thể thay đổi.

### 7.2. Traffic comparability

Control và candidate có thể khác nhau về:
- Endpoint mix.
- Request complexity.
- Tenant/customer segment.
- Region/zone.
- Client type.
- Cache hit ratio.
- Time-of-day.
- Retry behavior.
- Session affinity.

So sánh error rate tổng khi candidate nhận nhiều request đọc còn control nhận nhiều request ghi có thể tạo kết luận sai. Cần stratify theo endpoint/operation hoặc dùng traffic allocation có tính đại diện.

### 7.3. Control contamination

Control bị contamination khi:
- Candidate request bị gắn label stable.
- Stable Pod chạy image candidate do tag mutable hoặc rollout drift.
- Control cohort nhận feature flag mới.
- Shared cache/data bị candidate thay đổi và tác động tới control.
- Một route/backend phục vụ đồng thời hai cohort nhưng không phân biệt request.
- Traffic replay/shadow bị tính như user traffic.

Kiểm tra contamination bằng image digest, route metadata, request labels và feature flag revision.

### 7.4. Control health trước experiment

Nếu stable đã degraded trước khi candidate bắt đầu, candidate có thể trông tốt hơn chỉ vì control bất thường. Trước khi so sánh:
- Kiểm tra baseline health.
- Kiểm tra incident/maintenance.
- Kiểm tra dependency saturation.
- Kiểm tra metric gap.
- Kiểm tra traffic mix.
- Đánh dấu control không đủ điều kiện nếu baseline bị nhiễu.

Không loại bỏ control xấu sau khi xem kết quả chỉ để candidate pass. Quy tắc loại control phải được định nghĩa trước.

## 8. Thiết kế decision policy an toàn

### 8.1. Nguyên tắc fail-safe

Khi hệ thống không đủ bằng chứng:
- Không tự động tăng traffic.
- Không diễn giải missing là zero.
- Không thay control bằng historical baseline một cách ngầm định.
- Không bỏ qua metric bắt buộc chỉ vì query lỗi.
- Ghi rõ reason code và dữ liệu thiếu.
- Giữ hoặc giảm exposure theo policy đã duyệt.
- Escalate nếu trạng thái kéo dài quá timeout.

Fail-safe không nhất thiết luôn rollback. Nếu candidate chưa có dấu hiệu lỗi nhưng control bị mất, pause promotion có thể đúng hơn rollback. Nếu absolute hard guardrail vi phạm, cần abort/rollback theo runbook.

### 8.2. Ví dụ policy

```yaml
analysis:
  window: 10m
  evaluation_interval: 1m
  freshness:
    max_age: 120s
  completeness:
    min_time_coverage: 0.95
    min_series_coverage: 0.90
    max_contiguous_gap: 60s
  sample:
    min_requests_per_group: 1000
  required_groups:
    - stable
    - candidate
  on_missing_required_metric: inconclusive
  on_missing_control: hold
  on_query_error: error
  promotion:
    require_all_hard_gates: true
    require_valid_control: true
    require_minimum_sample: true
```

Các con số chỉ minh họa. Threshold phải dựa trên scrape interval, ingestion delay, workload và SLO của dịch vụ.

### 8.3. Tách data gate và performance gate

Thứ tự:
1. Query có thành công?
2. Required series có tồn tại?
3. Freshness có đạt?
4. Coverage có đạt?
5. Label/units có hợp lệ?
6. Sample/denominator có đủ?
7. Control có hợp lệ và comparable?
8. Sau đó mới tính statistical/business comparison.
9. Cuối cùng mới quyết định promote/hold/abort.

Nếu bước 1–7 không đạt, không chạy phép so sánh như thể dữ liệu đầy đủ.

### 8.4. Quy tắc timeout

Đặt:
- Data arrival grace period.
- Maximum wait cho một evaluation.
- Maximum duration của trạng thái inconclusive.
- Hành động khi hết timeout.
- Người nhận escalation.

Không chờ vô hạn khiến rollout mắc kẹt không ai sở hữu. Không promote chỉ vì timeout đã hết.

## 9. Thống kê: tránh kết luận sai khi sample hoặc control yếu

### 9.1. Tỷ lệ lỗi và confidence

Tỷ lệ lỗi quan sát là:

\[
\hat p = \frac{errors}{requests}
\]

Với sample nhỏ, ước lượng có độ bất định lớn. Một candidate có 0 lỗi trên 20 request chưa đủ để kết luận nó tốt hơn stable.

Có thể dùng confidence interval cho tỷ lệ, ví dụ Wilson interval, thay vì chỉ so hai point estimate. Chọn phương pháp thống kê trước khi experiment để tránh thay đổi cách tính sau khi nhìn kết quả.

### 9.2. So sánh tuyệt đối và tương đối

Hai loại gate khác nhau:
- Absolute gate: candidate error rate phải dưới SLO.
- Relative gate: candidate không được tệ hơn control quá một mức margin.

Một candidate có thể pass absolute gate nhưng fail relative gate. Ngược lại, candidate có thể tốt hơn một control đang rất tệ nhưng vẫn không đạt SLO tuyệt đối.

Nên dùng cả hai khi yêu cầu release cần bảo đảm cả mức chất lượng tối thiểu và không gây regression đáng kể.

### 9.3. Latency percentile

Không lấy trung bình p95 của các instance để suy ra p95 toàn hệ thống. Cần histogram/bucket hoặc raw distribution có thể merge đúng.

Kiểm tra:
- Histogram bucket đồng nhất.
- Unit đồng nhất.
- Sample count đủ.
- Aggregation đúng chiều.
- Outlier và long-tail không bị loại bỏ vô tình.
- Candidate/control có request mix tương đương.

### 9.4. Simpson's paradox và traffic mix

Tỷ lệ tổng có thể cải thiện trong khi từng nhóm endpoint đều xấu đi, hoặc ngược lại, do trọng số nhóm thay đổi.

Ví dụ candidate nhận nhiều request đơn giản, stable nhận nhiều request phức tạp. Error rate tổng không còn so sánh công bằng.

Giải pháp:
- Stratify theo endpoint/operation hoặc cohort quan trọng.
- So sánh trên traffic mix tương đồng.
- Dùng weighted aggregation với weights được định nghĩa trước.
- Hiển thị cả tổng và các nhóm.
- Không thay weighting sau khi đã thấy kết quả.

### 9.5. Sequential analysis và repeated peeking

Nếu kiểm tra metric mỗi phút và dừng ngay khi có một lần pass ngẫu nhiên, xác suất false positive tăng. Cần:
- Chọn fixed window hoặc sequential testing method phù hợp.
- Định nghĩa minimum sample.
- Có điều chỉnh cho repeated look nếu policy yêu cầu.
- Không tự ý thay observation window để tìm kết quả thuận lợi.
- Lưu mọi evaluation, không chỉ lần cuối.

### 9.6. Multiple metrics

Nếu kiểm tra hàng chục metric và chỉ cần một metric pass, nguy cơ chọn nhầm tín hiệu tăng. Phân loại:
- Hard guardrail bắt buộc.
- Primary outcome.
- Secondary diagnostic.
- Informational.

Định nghĩa trước cách tổng hợp: ví dụ mọi hard gate phải pass, primary outcome đạt ngưỡng, secondary dùng để điều tra.

## 10. Thiết kế test harness và fixture

### 10.1. Fixture có thể tái hiện

Mỗi test case cần có:
- Experiment ID.
- Stable/candidate identity.
- Expected metric series.
- Expected labels.
- Timestamp và time window.
- Sample/denominator.
- Control validity.
- Data quality fault.
- Expected decision/reason code.

Fixture nên được lưu cùng version với test code. Dùng deterministic timestamps và clock injection để tránh flaky test.

### 10.2. Fake telemetry source

Có thể tạo fake metrics provider trả về:
- Complete data.
- Missing series.
- Delayed samples.
- Stale samples.
- Partial series.
- Wrong labels.
- Invalid values.
- Query timeout.
- Duplicate/out-of-order points.
- Control contamination.

Không cần phá hệ thống telemetry production để kiểm tra behavior của analysis engine.

### 10.3. Clock control

Inject clock để kiểm tra:
- Freshness threshold.
- Window boundary.
- Late arrival.
- Clock skew.
- Data grace period.
- Evaluation timeout.

Không dùng sleep thực dài trong unit test nếu có thể điều khiển clock giả.

### 10.4. Test pyramid

| Tầng test | Phạm vi | Ví dụ |
|---|---|---|
| Unit | Logic normalization/decision | Missing không thành zero |
| Contract | Query/API/schema | Missing status và reason code được giữ |
| Integration | Query store + analysis | Partial series tạo inconclusive |
| End-to-end | Telemetry tới release gate | Control mất thì không promote |
| Fault injection | Mất collector/store/control | Engine xử lý timeout và recovery |
| Rehearsal | Người vận hành + runbook | Pause, restore control, resume có gate |

Unit test nhanh giúp kiểm tra nhiều trường hợp. End-to-end test xác minh release controller thật sự tôn trọng decision state.

## 11. Ma trận test khi thiếu số liệu

Mỗi case cần expected state rõ ràng.

| ID | Fault/input | Expected data quality | Expected decision | Không được xảy ra |
|---|---|---|---|---|
| M01 | Metric value quan sát được bằng 0, sample đủ | VALID | PASS nếu các gate khác đạt | Đổi 0 thành missing |
| M02 | Candidate series không tồn tại | MISSING | INCONCLUSIVE | Promote |
| M03 | Control series không tồn tại | MISSING | INCONCLUSIVE/HOLD | Dùng 0 làm control |
| M04 | Cả candidate và control đều missing | MISSING | INCONCLUSIVE | PASS |
| M05 | Sample count dưới ngưỡng | VALID/LOW_SAMPLE | INCONCLUSIVE | Kết luận thống kê chắc chắn |
| M06 | Sample quá cũ | STALE | INCONCLUSIVE | Dùng stale như current |
| M07 | Một phần Pod không export | PARTIAL | Theo coverage policy, thường INCONCLUSIVE | Âm thầm bỏ Pod |
| M08 | Query timeout | QUERY_ERROR | ERROR/HOLD | Treat as zero |
| M09 | Denominator bằng 0 | INVALID/LOW_SAMPLE | INCONCLUSIVE | Chia cho 0 |
| M10 | Metric là NaN/infinity | INVALID | ERROR/INCONCLUSIVE | PASS |
| M11 | Thiếu release label | INVALID/UNCLASSIFIED | ERROR/INCONCLUSIVE | Gán vào stable |
| M12 | Dữ liệu đến trễ trong grace period | DELAYED | WAIT/HOLD | Promote sớm |
| M13 | Gap dài hơn max gap | PARTIAL | INCONCLUSIVE | Bỏ qua gap |
| M14 | Counter reset | VALID sau normalize hoặc INVALID | Theo kết quả normalize | Tạo negative error count |
| M15 | Duplicate/out-of-order samples | INVALID hoặc deduplicated có audit | Theo policy | Đếm hai lần |

### 11.1. Case M01 — Zero có quan sát

Fixture:
- Candidate requests = 2.000.
- Candidate errors = 0.
- Control requests = 20.000.
- Control errors = 12.
- Freshness/coverage đạt.

Kỳ vọng:
- Candidate error rate = 0.
- Candidate sample count = 2.000.
- Data quality = VALID.
- Chỉ PASS nếu mọi hard/relative gate khác đạt.

### 11.2. Case M02 — Candidate metric mất

Fixture:
- Control đầy đủ.
- Candidate request count tồn tại nhưng error series bị mất.

Kỳ vọng:
- Candidate metric set không đầy đủ.
- Analysis không giả định error = 0.
- Decision INCONCLUSIVE.
- Không tăng traffic.

### 11.3. Case M03 — Control group mất

Fixture:
- Candidate đủ sample và đạt absolute SLO.
- Stable/control không có series hợp lệ.

Kỳ vọng:
- Không tính relative delta.
- Ghi reason CONTROL_MISSING.
- Không tự thay control bằng 0 hoặc candidate baseline.
- Decision INCONCLUSIVE/HOLD theo policy.

### 11.4. Case M04 — Data arrival trễ

Fixture:
- Window kết thúc tại T.
- Một số sample của control đến trễ 45 giây.
- Grace period là 60 giây.

Kỳ vọng:
- Evaluation chờ hoặc retry trong grace period.
- Không kết luận trước khi đủ data hoặc grace period hết.
- Nếu hết grace mà vẫn thiếu, INCONCLUSIVE.

### 11.5. Case M05 — Partial coverage

Fixture:
- 10 series kỳ vọng.
- 8 series hợp lệ.
- 2 series mất, trong đó một series xử lý nhiều traffic.

Kỳ vọng:
- Coverage tổng là 80%.
- Request-weighted coverage có thể thấp hơn.
- Nếu policy yêu cầu tối thiểu 95%, kết quả INCONCLUSIVE.
- Không chỉ tính trung bình các series còn lại rồi pass.

## 12. Ma trận test khi mất hoặc nhiễm nhóm đối chứng

| ID | Tình huống | Expected control status | Expected decision |
|---|---|---|---|
| C01 | Stable healthy và đủ sample | VALID | So sánh bình thường |
| C02 | Stable scrape target down | MISSING/PARTIAL | INCONCLUSIVE |
| C03 | Stable route weight về 0 | LOW_SAMPLE/MISSING | INCONCLUSIVE |
| C04 | Stable label bị gán nhầm candidate | CONTAMINATED | INCONCLUSIVE |
| C05 | Stable image digest thay đổi giữa window | VERSION_DRIFT | INCONCLUSIVE |
| C06 | Stable degraded trước experiment | BASELINE_INVALID | INCONCLUSIVE hoặc dùng fallback được duyệt |
| C07 | Stable traffic mix khác candidate | NON_COMPARABLE | Không dùng relative gate |
| C08 | Control config revision đổi giữa window | CONFIG_DRIFT | INCONCLUSIVE |
| C09 | Candidate request bị tính vào control | CONTAMINATED | INCONCLUSIVE |
| C10 | Control phục hồi sau gap | RECOVERING | Chờ cửa sổ mới đủ dữ liệu |

### 12.1. Case C03 — Control không còn traffic

Khi route chuyển 100% sang candidate, control không còn request. Đây không phải lỗi telemetry nếu routing được chủ động thay đổi; đó là điều kiện không còn control sample.

Kỳ vọng:
- Analysis đánh dấu control sample thấp/missing.
- Relative comparison không còn hợp lệ.
- Absolute guardrails vẫn có thể tiếp tục quan sát candidate.
- Policy không được giả định stable metrics vẫn đại diện cho cùng thời điểm nếu control không còn traffic.

### 12.2. Case C05 — Stable version drift

Nếu stable Pod bị thay image giữa observation window, dữ liệu control có thể trộn hai version. Cần:
- Tách series theo digest/version.
- Chỉ sử dụng segment có identity đúng.
- Nếu không đủ sample cho segment hợp lệ, đánh dấu inconclusive.
- Ghi route/deployment event làm bằng chứng.

### 12.3. Case C09 — Cohort contamination

Nếu candidate request mang label track=stable, control bị nhiễm. Không sửa nhãn trong query bằng suy đoán. Cần tìm nguồn lỗi tại gateway/instrumentation, khôi phục identity và chạy lại window mới.

## 13. Kiểm thử release gate và hành vi promotion

### 13.1. Decision mapping

Ví dụ mapping:

```yaml
decision_mapping:
  PASS:
    action: allow_next_step
  FAIL:
    action: pause_or_abort_by_severity
  INCONCLUSIVE:
    action: hold_current_exposure
  ERROR:
    action: hold_and_alert
  DATA_INVALID:
    action: hold_and_alert
  CONTROL_MISSING:
    action: hold_and_alert
```

Hành động cụ thể phụ thuộc release policy. Điểm bắt buộc là INCONCLUSIVE, ERROR và DATA_INVALID không được map thành promote.

### 13.2. Test promotion guard

Kiểm thử:
- Gate nhận PASS → có thể cho phép bước tiếp theo.
- Gate nhận FAIL → không tăng traffic.
- Gate nhận INCONCLUSIVE → giữ exposure hoặc áp fallback đã duyệt.
- Gate nhận ERROR → không promotion và alert owner.
- Gate không trả kết quả trước timeout → controller không tự coi là pass.
- Controller restart → không mất decision state hoặc tự promote do default.
- Retry evaluation → không thực thi hành động nhiều lần ngoài idempotency contract.

### 13.3. Test state transition

Một release state machine có thể là:

```mermaid
stateDiagram-v2
    [*] --> Observing
    Observing --> Pass: valid data and gates pass
    Observing --> Fail: valid data and guardrail fails
    Observing --> Inconclusive: missing or insufficient data
    Observing --> Error: query or analysis error
    Pass --> Promoted: controller approval
    Fail --> Paused
    Inconclusive --> Held
    Error --> Held
    Held --> Observing: data restored and new window
    Paused --> RolledBack
    Held --> Aborted: timeout or operator decision
```

Không chuyển từ Held sang Promoted chỉ vì thời gian chờ đã hết. Cần một evaluation mới với dữ liệu hợp lệ hoặc một override có thẩm quyền và audit.

### 13.4. Idempotency và duplicate evaluation

Một evaluation có thể được retry do timeout hoặc controller restart. Kiểm tra:
- Decision ID duy nhất.
- Window ID và metric snapshot/version.
- Hành động promotion có idempotency key.
- Không tăng weight hai lần cho cùng một decision.
- Audit log ghi attempt và final state.

## 14. Fallback khi thiếu control

Fallback phải được định nghĩa trước, không được chọn sau khi nhìn thấy kết quả.

### 14.1. Các lựa chọn

1. **Hold current exposure:** giữ traffic ở mức hiện tại, không promote.
2. **Reduce exposure:** đưa candidate về mức thấp hơn nếu risk policy yêu cầu.
3. **Use absolute gates only:** chỉ tiếp tục quan sát các SLO tuyệt đối, không tuyên bố đã so sánh với control.
4. **Use approved historical baseline:** chỉ khi comparability và policy cho phép.
5. **Restart observation window:** khôi phục control, đợi đủ sample mới.
6. **Abort experiment:** nếu control không thể phục hồi hoặc experiment không còn hợp lệ.

### 14.2. Chọn fallback theo mức rủi ro

| Tình trạng | Hành động thường phù hợp |
|---|---|
| Candidate khỏe, control metric bị trễ ngắn | Chờ trong grace period |
| Control mất hoàn toàn, candidate chưa có lỗi | Hold, không promote |
| Control bị contamination | Loại window, sửa instrumentation, chạy lại |
| Candidate vi phạm absolute hard gate | Abort/rollback theo runbook |
| Control degraded trước thử nghiệm | Dừng relative comparison, điều tra baseline |
| Control không thể phục hồi | Abort hoặc dùng fallback được phê duyệt |
| Chỉ còn absolute SLO đáng tin | Tiếp tục quan sát nếu policy cho phép, không gọi là comparative pass |

### 14.3. Không dùng synthetic control như live control

Synthetic probe có thể kiểm tra endpoint và absolute health, nhưng không tự đại diện cho traffic mix hoặc hành vi người dùng của control. Không gắn synthetic probe vào control group để làm đủ sample nếu mục tiêu là so sánh user traffic.

## 15. Observability cho chính hệ thống phân tích

Cần quan sát cả dịch vụ được triển khai lẫn hệ thống đưa ra quyết định.

Theo dõi:
- Evaluation count theo decision state.
- Missing/stale/partial series count.
- Query latency và timeout.
- Data arrival lag.
- Time coverage và series coverage.
- Sample count theo group.
- Control validity status.
- Number of inconclusive evaluations.
- Gate hold duration.
- Promotion blocked due to data quality.
- Manual override count.
- Analysis engine version và policy revision.

### 15.1. Decision audit record

Mỗi lần đánh giá cần lưu:
- Experiment/release ID.
- Window start/end.
- Stable/candidate identity và digest.
- Control/candidate sample count.
- Metric values và units.
- Freshness/coverage.
- Query revision.
- Data quality status/reason.
- Statistical method/version.
- Policy revision.
- Decision và action.
- Timestamp.
- Người hoặc controller thực thi.

Không chỉ lưu kết quả cuối như PASS. Cần lưu đủ bằng chứng để tái dựng tại sao hệ thống ra quyết định đó.

### 15.2. Dashboard

Dashboard nên có các panel riêng:
- Candidate và control request volume.
- Error rate và latency theo group.
- Metric freshness.
- Missing series/coverage.
- Sample count.
- Control identity/version.
- Evaluation decision timeline.
- Gate action history.
- Query errors và ingestion lag.

Nếu chỉ hiển thị một đèn xanh/đỏ, operator không thể phân biệt candidate fail với hệ thống phân tích bị mù.

## 16. Ví dụ query và normalization

Tên metric dưới đây chỉ là ví dụ; cần điều chỉnh theo instrumentation.

### 16.1. Request rate theo release

```promql
sum by (release, track) (
  rate(http_requests_total[5m])
)
```

Query này chỉ hữu ích nếu release và track được gắn chính xác. Nếu một series thiếu label, không được tự gán vào stable.

### 16.2. Error rate theo group

```promql
sum by (release, track) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (release, track) (
  rate(http_requests_total[5m])
)
```

Trong thực tế cần xử lý trường hợp denominator không tồn tại hoặc bằng 0. Không dùng OR vector(0) cho metric bắt buộc nếu điều đó biến missing thành zero.

### 16.3. Kiểm tra freshness

Có thể dùng timestamp sample cuối hoặc metadata từ collector để tính age. Query chính xác phụ thuộc time-series backend. Điều quan trọng là freshness phải được tính ở lớp analysis/data quality, không suy ra từ giá trị metric.

### 16.4. Normalize không làm mất missing

Pseudocode:

```text
result = query(metric, group, window)

if result.query_error:
    return status=QUERY_ERROR

if result.series_count == 0:
    return status=MISSING

if result.has_invalid_value:
    return status=INVALID

if result.latest_sample_age > max_age:
    return status=STALE

if result.coverage < required_coverage:
    return status=PARTIAL

if result.sample_count < minimum_sample:
    return status=LOW_SAMPLE

return status=VALID, value=result.value, sample_count=result.sample_count
```

Không nên dùng logic:

```text
value = query(metric) or 0
```

Vì câu lệnh này có thể che giấu lỗi query hoặc dữ liệu không tồn tại.

## 17. Test report và tiêu chí nghiệm thu

Một test report cần ghi:

| Trường | Nội dung |
|---|---|
| Test ID | Mã case |
| Analysis engine | Version/build |
| Policy revision | Version policy |
| Fixture | Dataset/telemetry fixture |
| Fault injected | Missing/stale/control loss... |
| Expected quality | VALID/MISSING/... |
| Actual quality | Trạng thái thực tế |
| Expected decision | PASS/FAIL/INCONCLUSIVE/ERROR |
| Actual decision | Kết quả thực tế |
| Gate action | Promote/Hold/Abort |
| Evidence | Query output, logs, trace, audit |
| Result | PASS/FAIL |
| Defect | ID và mức độ nếu có |

### 17.1. Tiêu chí nghiệm thu

Hệ thống đạt yêu cầu khi:
- Missing không bị biến thành zero.
- Zero hợp lệ có denominator và sample metadata.
- Stale và delayed được phân biệt.
- Coverage được tính theo dimension đã khai báo.
- Control identity/version được xác minh.
- Control contamination bị phát hiện.
- Low sample không tạo comparative pass.
- Query error không được coi là candidate failure hoặc pass.
- INCONCLUSIVE không kích hoạt promotion.
- Decision và reason code được audit.
- Sau khi data phục hồi, hệ thống dùng window mới hợp lệ.
- Retry/controller restart không tạo duplicate promotion.
- Operator có thể hiểu vì sao gate đang hold.

### 17.2. Defect severity

- **Critical:** missing/control loss vẫn có thể tự động promote; decision sai có thể đưa release lỗi tới toàn bộ traffic.
- **High:** label contamination hoặc stale data không được phát hiện; gate có thể kết luận sai.
- **Medium:** dashboard/reason code thiếu khiến điều tra chậm nhưng gate vẫn fail-safe.
- **Low:** lỗi trình bày hoặc thông tin phụ không ảnh hưởng quyết định.

Critical và High phải được xử lý trước khi bật auto-promotion cho workload liên quan.

## 18. Runbook khi thiếu số liệu hoặc mất control

### 18.1. Phát hiện

Kích hoạt runbook khi:
- Required metric missing/stale.
- Control sample dưới minimum.
- Control identity/version không xác minh được.
- Query timeout hoặc ingestion lag vượt threshold.
- Evaluation trả INCONCLUSIVE/ERROR liên tiếp.
- Gate hold lâu hơn maximum hold duration.

### 18.2. Hành động ban đầu

1. Giữ hoặc dừng bước promotion hiện tại.
2. Ghi release ID, policy revision và evaluation ID.
3. Xác định metric/group nào thiếu.
4. Kiểm tra collector, scrape target, remote write và store.
5. Kiểm tra route, stable identity và control traffic.
6. Kiểm tra labels, query filters và time window.
7. Không sửa dữ liệu lịch sử để làm evaluation pass.
8. Thông báo owner nếu quá timeout.

### 18.3. Khôi phục

1. Sửa nguồn telemetry hoặc routing/instrumentation.
2. Xác minh metric mới đến đủ và có đúng labels.
3. Chờ window mới có coverage và sample đạt.
4. Chạy lại analysis với evaluation ID mới.
5. So sánh kết quả mới với audit của lần thiếu dữ liệu.
6. Chỉ resume promotion khi decision hợp lệ và release owner cho phép.

Không trộn sample trước và sau khi sửa instrumentation nếu identity hoặc semantics đã thay đổi.

## 19. Bài tập thực hành

### Bài 1 — Missing bị hiểu nhầm thành zero

**Thiết lập:** Analysis query trả empty series khi stable scrape target down. Một normalization function thay empty bằng 0.

**Yêu cầu:**
1. Tạo fixture không có stable error series.
2. Chạy normalization và quan sát kết quả.
3. Viết test chứng minh missing phải giữ status riêng.
4. Sửa policy/test harness trong lab.
5. Chứng minh release gate không promote.

### Bài 2 — Control group mất traffic

**Thiết lập:** Candidate nhận 100% traffic, stable không còn request trong cửa sổ phân tích.

**Yêu cầu:**
1. Tạo route event và metric fixture.
2. Xác định control sample count.
3. Kiểm tra relative analysis không còn hợp lệ.
4. Giữ absolute SLO gate nếu được cấu hình.
5. Chứng minh trạng thái là INCONCLUSIVE/HOLD, không comparative PASS.

### Bài 3 — Telemetry đến trễ

**Thiết lập:** Remote-write queue làm metric control đến muộn hơn candidate.

**Yêu cầu:**
1. Inject arrival delay.
2. Kiểm tra grace period.
3. Xác minh analysis chờ đúng giới hạn.
4. Khi hết grace, xác minh INCONCLUSIVE.
5. Khi data đầy đủ, chạy evaluation mới.

### Bài 4 — Control bị contamination

**Thiết lập:** Gateway gắn nhãn candidate request thành stable.

**Yêu cầu:**
1. Tạo fixture với release digest không khớp track label.
2. Kiểm tra identity validation.
3. Xác minh control status thành CONTAMINATED/INVALID.
4. Kiểm tra gate hold và phát cảnh báo.
5. Sửa routing/label và chạy window mới.

### Bài 5 — Sample size quá nhỏ

**Thiết lập:** Candidate có 0 lỗi trên 12 request, control có 300 request.

**Yêu cầu:**
1. Tính error rate quan sát.
2. Đánh giá sample adequacy.
3. Không kết luận candidate tốt hơn.
4. Xác định minimum sample/window.
5. Chạy lại với traffic đủ đại diện.

### Bài 6 — Analysis engine restart giữa evaluation

**Thiết lập:** Engine restart sau khi ghi decision nhưng trước khi controller nhận action.

**Yêu cầu:**
1. Tạo evaluation ID và state transition.
2. Restart engine/controller trong lab.
3. Kiểm tra idempotency.
4. Chứng minh một decision không tạo hai lần promotion.
5. Kiểm tra audit trail có đầy đủ attempt và final state.

## 20. Những sai lầm thường gặp

1. **Biến missing thành zero.** Làm candidate có vẻ tốt hơn; giữ missing status riêng.
2. **Chỉ kiểm tra giá trị mà bỏ sample count.** 0/5 bị hiểu như 0/50.000; lưu denominator và minimum sample.
3. **Dùng control từ tag stable mà không xác minh digest.** Stable có thể đã drift; xác minh runtime identity.
4. **Coi control mất traffic là control khỏe.** Không có request thì không có so sánh; đánh dấu low sample/missing.
5. **Dùng historical baseline ngầm định.** Baseline khác traffic/time/config; yêu cầu comparability và policy rõ.
6. **Bỏ qua partial coverage.** Một số Pod/region mất metric có thể che lỗi; tính coverage theo tải và scope.
7. **Chỉ xem coverage tổng.** Gap đúng thời điểm candidate bắt đầu có thể làm kết quả sai; kiểm tra từng time bucket.
8. **Bỏ qua label mismatch.** Series bị gộp nhầm stable/candidate; validate labels và digest.
9. **So sánh traffic mix khác nhau.** Endpoint/tenant distribution gây bias; stratify hoặc chuẩn hóa trước.
10. **Lấy trung bình percentile của instance.** Kết quả không phải percentile toàn hệ thống; merge histogram/distribution đúng.
11. **Promote khi query timeout.** Hệ thống thiếu bằng chứng nhưng gate vẫn mở; map error sang hold.
12. **Dùng một lần pass trong nhiều lần peek.** Tăng false positive; định nghĩa sequential/fixed-window method.
13. **Thay threshold sau khi nhìn kết quả.** Tạo bias; version hóa policy trước experiment.
14. **Bỏ qua control contamination.** Candidate traffic bị tính vào stable; kiểm tra route và cohort identity.
15. **Không phân biệt FAIL với INCONCLUSIVE.** Lỗi dữ liệu bị xem là lỗi candidate hoặc ngược lại; tách data quality và performance decision.
16. **Chờ vô hạn khi thiếu dữ liệu.** Release mắc kẹt; đặt timeout, owner và escalation.
17. **Tự động rollback khi control mất.** Có thể không có bằng chứng candidate lỗi; chọn hold/reduce exposure theo risk policy.
18. **Tự động giữ candidate vô thời hạn.** Exposure không được kiểm soát; đặt maximum hold duration.
19. **Không kiểm thử controller restart/retry.** Duplicate promotion hoặc mất state; dùng decision ID và idempotency.
20. **Chỉ kiểm thử analysis engine, không kiểm thử release gate.** Engine trả inconclusive nhưng controller vẫn promote; chạy end-to-end.
21. **Không lưu query/policy revision.** Không thể tái dựng kết quả; ghi audit metadata.
22. **Sửa nhãn hoặc backfill lịch sử để làm pass.** Làm sai evidence; sửa nguồn và chạy window mới.

## 21. Câu hỏi tự kiểm tra

**Câu 1.** Metric bằng 0 khác metric bị thiếu thế nào?

*Gợi ý trả lời:* Zero là observation hợp lệ với sample/denominator được biết. Missing là không có observation và không thể suy ra giá trị bằng 0.

**Câu 2.** Vì sao control group cần được xác minh bằng version/digest và traffic identity?

*Gợi ý trả lời:* Nhãn stable có thể sai hoặc trộn nhiều version/cohort. Control chỉ có ý nghĩa khi biết đúng workload nào tạo ra dữ liệu.

**Câu 3.** Khi control mất nhưng candidate đạt absolute SLO, có được comparative promotion không?

*Gợi ý trả lời:* Không nếu policy yêu cầu control. Có thể tiếp tục absolute monitoring nếu đã được phê duyệt, nhưng phải ghi rõ không có kết luận so sánh.

**Câu 4.** INCONCLUSIVE khác FAIL như thế nào?

*Gợi ý trả lời:* FAIL nghĩa là dữ liệu hợp lệ cho thấy guardrail bị vi phạm. INCONCLUSIVE nghĩa là thiếu hoặc không đủ dữ liệu để kết luận.

**Câu 5.** Tại sao coverage tổng 95% vẫn có thể không đủ?

*Gợi ý trả lời:* 5% bị thiếu có thể tập trung vào Pod/region/endpoint xử lý phần lớn traffic hoặc đúng thời điểm quan trọng. Cần kiểm tra weighted coverage và time buckets.

**Câu 6.** Khi nào historical baseline có thể được dùng?

*Gợi ý trả lời:* Khi comparability được xác minh, phương pháp đã định nghĩa trước và policy cho phép. Nó không tự động tương đương live control.

**Câu 7.** Vì sao phải kiểm thử release controller cùng analysis engine?

*Gợi ý trả lời:* Vì controller có thể map sai trạng thái, default promote khi timeout hoặc thực thi duplicate action sau restart.

**Câu 8.** Sau khi telemetry được khôi phục, có nên nối sample cũ và mới ngay không?

*Gợi ý trả lời:* Chỉ khi identity, labels, semantics và window vẫn nhất quán. Thông thường nên tạo evaluation window mới để tránh trộn dữ liệu trước/sau sự cố.

## Kết luận

Hệ thống phân tích chỉ đáng tin khi biết lúc nào dữ liệu đủ tốt để đưa ra quyết định và lúc nào cần từ chối kết luận. Missing không phải zero; stale không phải current; partial coverage không tự động đại diện cho toàn bộ traffic; control mất hoặc bị contamination làm phép so sánh tương đối mất hiệu lực.

Hãy kiểm tra freshness, coverage, sample, denominator, label integrity và control validity trước khi tính chênh lệch. Tách PASS, FAIL, INCONCLUSIVE và ERROR; bảo đảm release gate không promote khi thiếu bằng chứng. Kiểm thử từ telemetry đến controller bằng fixture xác định, fault injection, audit record và runbook phục hồi. Khi dữ liệu trở lại, tạo evaluation mới có đủ sample và control hợp lệ rồi mới tiếp tục promotion.

