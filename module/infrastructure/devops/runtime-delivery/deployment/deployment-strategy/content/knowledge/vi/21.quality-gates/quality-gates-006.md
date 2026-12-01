# Kết hợp kết quả kiểm thử, chỉ báo hệ thống và kiểm tra nghiệp vụ

Một bản phát hành chỉ nên được mở rộng khi có đủ bằng chứng từ ba phía: **kết quả kiểm thử**, **chỉ báo vận hành của hệ thống** và **kiểm tra tính đúng đắn của nghiệp vụ**. Test suite có thể pass nhưng production vẫn gặp timeout do traffic thật; error rate và latency có thể tốt nhưng giao dịch ghi sai số tiền; kiểm tra nghiệp vụ trên vài bản ghi có thể đúng nhưng candidate lại làm tăng tải database tới mức không thể duy trì SLO. Mỗi nguồn bằng chứng trả lời một câu hỏi khác nhau và cần được kết hợp trước khi promotion.

Trong Canary, Blue-Green hoặc Rolling Update, mỗi lần tăng traffic là một quyết định phát hành. Quality gate tổng hợp kết quả unit/integration/contract/e2e test, error rate, latency, saturation, data correctness và các chỉ số nghiệp vụ phù hợp. Gate cần xác định nguồn dữ liệu, ngưỡng, phạm vi, số mẫu, thời gian quan sát và hành động. Error rate thấp nhưng traffic quá ít chưa đủ chứng minh phiên bản an toàn; latency trung bình tốt có thể che p99 rất xấu; dashboard phẳng do telemetry bị ngắt không phải tín hiệu để promote.

Bài này hướng dẫn kết hợp bằng chứng trước và trong rollout trên Kubernetes hoặc cloud: kiểm tra code/artifact đã được test đúng phiên bản, quan sát SLI/SLO và capacity khi nhận traffic thật, rồi xác minh các invariant nghiệp vụ như tính đúng của đơn hàng, số tiền, tồn kho, quyền truy cập và trạng thái workflow. Các ngưỡng số trong ví dụ chỉ minh họa cách xây dựng policy; cần hiệu chỉnh theo SLO, baseline, loại dịch vụ, lưu lượng và mức độ ảnh hưởng thực tế.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt kết quả kiểm thử, chỉ báo hệ thống và kiểm tra nghiệp vụ; hiểu vai trò của từng nguồn bằng chứng.
2. Đánh giá unit, integration, contract, end-to-end, security, performance và migration test theo đúng artifact được phát hành.
3. Định nghĩa error rate, latency, saturation và business invariant với phạm vi đo rõ ràng.
4. Kết hợp ngưỡng tuyệt đối, regression tương đối, số mẫu tối thiểu và thời gian quan sát.
5. Chọn p50, p95, p99, error budget và burn rate phù hợp với loại dịch vụ.
6. Phân biệt warning, hold, promotion block và rollback trigger khi một nguồn dữ liệu thiếu hoặc mâu thuẫn.
7. Thiết kế promotion gate theo từng giai đoạn Canary/Blue-Green/Rolling Update và xác minh nghiệp vụ sau cutover.
8. Tự động hóa quyết định nhưng vẫn có audit, manual override và điều kiện dừng an toàn.

## Kết hợp ba lớp bằng chứng trước promotion

### Kết quả kiểm thử: phiên bản đã được xác minh trước khi nhận traffic chưa?

Kết quả test là bằng chứng đầu tiên. Cần biết test chạy trên commit, build và image digest nào; test suite nào đã chạy; test nào pass, fail, skipped hoặc flaky; môi trường và dữ liệu test có đại diện không. Tối thiểu, release gate thường xem xét:

| Nhóm kiểm thử | Bằng chứng cần xem | Khi nào block release? |
| --- | --- | --- |
| Unit test | Logic từng module, branch quan trọng và kết quả của đúng commit | Test bắt buộc fail hoặc không chạy |
| Integration test | Tương tác database, cache, queue và service dependency | Contract hoặc integration quan trọng fail |
| Contract/API test | Producer-consumer compatibility, schema, enum và error behavior | Consumer được hỗ trợ không tương thích |
| End-to-end/smoke test | Luồng người dùng cốt lõi trên artifact candidate | Luồng critical không hoàn tất |
| Security test | SAST/DAST, dependency scan, secret scan và authorization checks | Finding vượt policy hoặc có lỗ hổng nghiêm trọng |
| Performance/load test | Throughput, latency, resource usage và giới hạn capacity | Không đạt performance budget hoặc gây saturation |
| Migration test | Schema upgrade, backfill, rollback/forward-fix và dữ liệu cũ | Migration không tương thích hoặc dữ liệu sai |

Không dùng riêng line coverage làm bằng chứng chất lượng. Coverage cao không bảo đảm assertion đúng, test data đại diện hoặc các integration quan trọng đã được kiểm tra. Với test flaky, cần phân biệt lỗi sản phẩm với lỗi hạ tầng test; trạng thái chưa xác định nên là `HOLD/UNKNOWN`, không tự động chuyển thành pass.

### Chỉ báo hệ thống: phiên bản mới hoạt động ra sao dưới tải thật?

Sau khi candidate nhận traffic, theo dõi các SLI và operational guardrail:

- Error rate, timeout, retry và tỷ lệ request thành công.
- p50/p95/p99 latency theo route và version.
- CPU throttling, memory, connection pool, queue lag và saturation.
- Dependency latency/error, database query count và cache hit rate.
- Pod restart, OOMKill, readiness failure và rollout progress.
- Telemetry freshness/completeness để bảo đảm dữ liệu quan sát đáng tin.

Các chỉ báo này phát hiện vấn đề mà test trước release không tái tạo được: traffic mix thực tế, dữ liệu lớn, client cũ, dependency biến động hoặc hành vi chỉ xuất hiện ở một region. Các mục tiếp theo của bài trình bày cách định nghĩa threshold, sample floor và observation window cho nhóm chỉ báo này.

### Kiểm tra nghiệp vụ: kết quả tạo ra có đúng không?

HTTP 200 không chứng minh giao dịch đúng. Cần xác định các invariant nghiệp vụ quan trọng và kiểm tra trên dữ liệu đã được phép quan sát:

| Luồng | Invariant/kiểm tra | Dấu hiệu cần dừng |
| --- | --- | --- |
| Tạo đơn hàng | Mỗi yêu cầu nghiệp vụ tạo đúng một order; trạng thái hợp lệ | Order trùng, thiếu order hoặc trạng thái không thể chuyển |
| Thanh toán | Số tiền, currency, idempotency và trạng thái provider khớp | Sai số tiền, charge trùng hoặc payment/order lệch trạng thái |
| Tồn kho | Không bán vượt tồn; reservation được giải phóng đúng | Âm tồn, reservation rò rỉ hoặc cập nhật trùng |
| Phân quyền | User/tenant chỉ đọc và sửa tài nguyên được phép | Cross-tenant access hoặc bypass authorization |
| Event/workflow | Event phản ánh transaction đã commit; consumer xử lý đúng một tác động nghiệp vụ | Event thiếu/trùng, workflow stuck hoặc side effect lặp |
| Báo cáo/đối soát | Aggregate, tổng tiền và số lượng khớp nguồn có thẩm quyền | Sai lệch vượt tolerance đã duyệt |

Chọn kiểm tra theo rủi ro của service. Với dữ liệu nhạy cảm, dùng aggregate, synthetic record hoặc đối soát đã masking; không đưa raw PII vào metric label. Một invariant critical có thể yêu cầu dừng ngay khi có một trường hợp đã xác minh, không đợi error rate tăng.

### Quy tắc kết hợp: không lấy điểm trung bình để bù một lỗi nghiêm trọng

Quality gate nên dùng các điều kiện bắt buộc theo lớp. Ví dụ: test critical phải pass; system guardrail phải nằm trong ngưỡng với đủ mẫu; business invariant phải đúng; telemetry phải fresh. Một kết quả rất tốt ở lớp này không bù cho vi phạm ở lớp khác.

| Test results | System indicators | Business checks | Quyết định gợi ý |
| --- | --- | --- | --- |
| Pass | Pass, đủ mẫu | Pass | Có thể promotion theo stage |
| Fail critical | Bất kỳ | Bất kỳ | Block/rollback theo policy |
| Pass | Error/latency vượt hard threshold | Chưa rõ | Hold hoặc rollback; không promote |
| Pass | Pass | Invariant sai | Dừng ngay theo severity, đối soát và incident |
| Pass | Chưa đủ mẫu/telemetry stale | Chưa đủ dữ liệu | Hold, không tự động promote |
| Chưa xác định do test infra | Pass | Pass | Hold tới khi có kết quả test đáng tin |

Quality gate là cổng an toàn và tính đúng đắn; các chỉ số conversion/revenue có thể cần thời gian dài hơn để kết luận hiệu quả. Không trộn mục tiêu tăng KPI với yêu cầu không gây hại vào một điểm tổng hợp duy nhất.

## 1. Quality gate trong quy trình rollout

### 1.1. Quality gate là gì?

Quality gate là điều kiện cần đạt trước khi chuyển release sang bước tiếp theo. Ví dụ, một candidate bắt đầu nhận 5% traffic; sau khi quan sát đủ thời gian và mẫu, hệ thống đánh giá lỗi, latency và saturation. Nếu đạt gate, traffic tăng lên 10% hoặc 25%. Nếu không đạt, rollout giữ nguyên, giảm tỷ lệ hoặc dừng.

Gate cần có ba phần:

- **Measurement:** đo cái gì, từ nguồn nào, cho version/route/cohort nào.
- **Decision rule:** điều kiện nào là pass, warn, hold hoặc fail.
- **Action:** tăng traffic, tiếp tục quan sát, dừng rollout, tắt feature hoặc rollback.

Một dashboard có metric nhưng không có ngưỡng và hành động chưa phải quality gate. Một câu “theo dõi hệ thống thấy ổn” cũng không đủ để review vì không thể tái lập quyết định.

### 1.2. Quality gate khác với health check

Health check thường trả lời một instance đã khởi động và có thể nhận traffic hay chưa. Quality gate đánh giá chất lượng của release khi đã có traffic thực tế hoặc dữ liệu kiểm thử đại diện.

| Cơ chế | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Startup/readiness probe | Pod đã khởi tạo và có thể nhận request chưa? | Listener, config và local state sẵn sàng |
| Liveness probe | Process có thể tiếp tục chạy không? | Event loop không deadlock |
| Quality gate | Candidate có đủ an toàn để tăng traffic không? | Error rate và p95/p99 nằm trong giới hạn đủ lâu |
| Business acceptance | Thay đổi có đạt mục tiêu nghiệp vụ không? | Conversion hoặc thời gian xử lý cải thiện |

Pod Ready không có nghĩa release đạt quality gate. Ngược lại, một dependency optional có thể lỗi nhưng candidate vẫn đáp ứng các gate quan trọng cho route đang phục vụ.

### 1.3. Gate theo từng bước rollout

Một luồng đơn giản:

```mermaid
flowchart TD
    A[Deploy candidate, chưa nhận traffic] --> B[Startup/readiness và smoke test]
    B --> C[Canary 5%]
    C --> D[Quan sát đủ mẫu và thời gian]
    D --> E{Quality gate}
    E -- Pass --> F[Tăng lên 10% / 25%]
    E -- Warn --> G[Giữ tỷ lệ, điều tra]
    E -- Fail --> H[Giảm traffic hoặc rollback]
    F --> I[Quan sát lại với gate kế tiếp]
    I --> J{Pass ở mọi gate?}
    J -- Có --> K[Promote / hoàn tất rollout]
    J -- Không --> G
```

Mỗi lần tăng traffic làm thay đổi exposure và tải; vì thế cần đánh giá lại sau từng bước. Không nên dùng một lần kiểm tra duy nhất ở 5% để mặc định rằng 100% traffic cũng an toàn.

## 2. Chọn SLI và metric cho quality gate

### 2.1. Service Level Indicator (SLI)

SLI là phép đo định lượng một khía cạnh chất lượng dịch vụ. Ví dụ:

- Availability: tỷ lệ request hợp lệ được xử lý thành công.
- Error rate: tỷ lệ request lỗi theo định nghĩa đã chọn.
- Latency: thời gian phản hồi, thường xem phân vị.
- Correctness: tỷ lệ kết quả đúng hoặc giao dịch được xử lý đúng.
- Freshness: độ trễ cập nhật dữ liệu.
- Queue processing: tuổi message lâu nhất hoặc thời gian hoàn tất task.

Không phải mọi metric đều là SLI. CPU, memory và queue depth thường là chỉ số vận hành/saturation giúp giải thích rủi ro; chúng có thể làm guardrail nhưng không thay thế phép đo trải nghiệm người dùng.

### 2.2. Định nghĩa error rate

Một công thức phổ biến:

\[
ErrorRate = \frac{FailedEligibleRequests}{TotalEligibleRequests} \times 100\%
\]

Trong đó cần định nghĩa chính xác:

- Request nào được tính vào denominator?
- Status code nào được xem là lỗi?
- Timeout ở client/gateway có được tính không?
- Retry được tính theo attempt hay logical request?
- Request bị hủy bởi client có tính là lỗi không?
- Health check, bot hoặc synthetic traffic có được loại trừ không?

Ví dụ, nếu API trả 4xx do người dùng gửi dữ liệu không hợp lệ, không phải lúc nào cũng là lỗi hệ thống. Tuy nhiên, một đợt release làm tăng 400 do validation thay đổi có thể là regression cần xem xét. Có thể tách 5xx, timeout, 4xx theo nhóm và business failure thay vì gộp mọi status khác 2xx thành một error rate.

### 2.3. Định nghĩa latency

Latency cần xác định điểm bắt đầu và kết thúc. Có thể đo tại gateway, server handler, client hoặc workflow end-to-end. Các phép đo này không tương đương.

Ví dụ:

- Server latency: từ lúc server nhận request tới lúc gửi response.
- End-to-end latency: từ lúc client gửi request tới khi client nhận kết quả.
- Workflow latency: từ lúc task được enqueue tới khi hoàn tất.
- Dependency latency: thời gian một service chờ database hoặc API bên ngoài.

Quality gate nên dùng SLI gần với trải nghiệm hoặc cam kết của service. Trace giúp phân tích nguyên nhân nhưng metric latency tổng hợp mới phù hợp để đánh giá xu hướng và ngưỡng.

### 2.4. Các guardrail bổ sung

Ngoài error rate và latency, tùy dịch vụ có thể cần:

| Guardrail | Vì sao cần |
| --- | --- |
| Saturation: CPU throttling, memory, connection pool | Candidate có thể làm tăng tài nguyên trên mỗi request |
| Dependency error/latency | Phát hiện candidate gây tải hoặc lỗi ở downstream |
| Queue lag/oldest message age | Phát hiện worker mới xử lý chậm hoặc retry nhiều |
| Restart/OOM/Pod Pending | Phát hiện lỗi runtime, resource limit hoặc scheduling |
| Data correctness/duplicate rate | Phát hiện lỗi nghiệp vụ dù HTTP trả thành công |
| Security/authorization event | Dừng sớm khi có truy cập sai phạm vi hoặc lộ dữ liệu |
| Telemetry freshness/completeness | Bảo đảm quyết định dựa trên dữ liệu hiện có |

Không đưa mọi metric vào một biểu thức quá phức tạp. Chọn một tập guardrail nhỏ nhưng có khả năng phát hiện những rủi ro quan trọng nhất; các metric chẩn đoán khác hỗ trợ điều tra.

## 3. Xây dựng ngưỡng error rate

### 3.1. Ngưỡng tuyệt đối

Ngưỡng tuyệt đối đặt giới hạn không được vượt, ví dụ error rate của endpoint thanh toán không được vượt SLO đã công bố. Ngưỡng này bảo vệ mức dịch vụ tối thiểu ngay cả khi Stable cũng đang có lỗi.

Ví dụ minh họa:

```text
Candidate 5xx rate <= 1.0% trong cửa sổ 10 phút
```

Con số 1% không phải chuẩn chung. Một endpoint đọc nội dung có thể có mức chấp nhận khác endpoint tạo giao dịch hoặc cập nhật số dư. Hãy lấy ngưỡng từ SLO, baseline và hậu quả nghiệp vụ.

### 3.2. Ngưỡng regression tương đối so với Stable

Ngưỡng tương đối phát hiện candidate tệ hơn phiên bản hiện tại:

\[
RelativeRegression = CandidateMetric - StableMetric
\]

Với tỷ lệ lỗi, có thể so sánh chênh lệch điểm phần trăm hoặc tỷ số tương đối. Cần ghi rõ cách dùng vì hai cách có ý nghĩa khác nhau.

Ví dụ:

- Stable 5xx = 0,2%.
- Candidate 5xx = 0,7%.
- Chênh lệch = 0,5 điểm phần trăm.
- Tỷ số candidate/stable = 3,5 lần.

Một policy có thể yêu cầu candidate không vượt Stable quá 0,3 điểm phần trăm, đồng thời không vượt ngưỡng tuyệt đối. Khi Stable gần 0, tỷ số tương đối có thể rất lớn và thiếu ổn định; chênh lệch tuyệt đối thường dễ diễn giải hơn.

### 3.3. Kết hợp absolute và relative threshold

Không nên chỉ dùng một loại ngưỡng. Ví dụ:

```text
PASS khi:
  candidate_5xx_rate <= absolute_limit
  AND candidate_5xx_rate - stable_5xx_rate <= allowed_regression

FAIL khi:
  candidate_5xx_rate > critical_absolute_limit
  OR confirmed_critical_error_event
```

Một candidate có thể pass so với Stable nhưng cả hai đang vi phạm SLO. Ngược lại, Stable có lỗi nền thấp và candidate tăng nhẹ nhưng vẫn nằm trong SLO; policy có thể cho phép giữ hoặc promote nếu regression nằm trong budget đã duyệt. Quyết định phải xét cả baseline và mức dịch vụ tối thiểu.

### 3.4. Phân biệt warning, hold và fail

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Pass | Đạt tất cả gate, đủ dữ liệu | Có thể chuyển bước rollout |
| Warning | Có dấu hiệu xấu nhưng chưa vượt stop threshold | Giữ tỷ lệ, điều tra và quan sát thêm |
| Hold / Insufficient data | Chưa đủ mẫu, telemetry stale hoặc kết quả chưa ổn định | Không tăng traffic; chờ hoặc khôi phục dữ liệu |
| Fail | Vượt ngưỡng dừng hoặc có sự kiện nghiêm trọng | Giảm/tắt candidate, rollback theo runbook |

Không coi “không đủ dữ liệu” là Pass. Không coi Warning là lý do tự động rollback nếu policy chỉ yêu cầu giữ tỷ lệ và điều tra.

## 4. Chọn latency threshold và percentile

### 4.1. Vì sao không chỉ dùng average?

Average latency có thể vẫn tốt khi một nhóm nhỏ request rất chậm. Ví dụ 99 request mất 100 ms và một request mất 10 giây; trung bình khoảng 199 ms nhưng một người dùng phải chờ 10 giây. Với hệ thống có tail latency quan trọng, percentile giúp thấy phần đuôi phân phối.

| Metric | Diễn giải | Dùng khi |
| --- | --- | --- |
| p50 | Một nửa request nhanh hơn hoặc bằng giá trị này | Theo dõi trải nghiệm điển hình |
| p95 | 95% request nhanh hơn hoặc bằng giá trị này | Guardrail latency phổ biến |
| p99 | 99% request nhanh hơn hoặc bằng giá trị này | Phát hiện tail latency nghiêm trọng khi đủ mẫu |
| Max | Request chậm nhất trong cửa sổ | Chẩn đoán; rất nhạy với outlier và sample size |

Không có percentile nào phù hợp cho mọi service. API có SLA p95 có thể dùng p95 làm gate chính; luồng thanh toán hoặc xử lý tương tác nhạy cảm có thể cần p99 cùng timeout/error rate.

### 4.2. Ngưỡng tuyệt đối theo SLO

Ví dụ minh họa:

```text
POST /orders:
  p95 <= 500 ms
  p99 <= 1,200 ms
```

Ngưỡng cần dựa trên SLO và latency budget. Nếu SLO chỉ quy định p95, có thể thêm p99 như guardrail nội bộ nhưng phải xác định cách đo và số mẫu tối thiểu. Đừng đặt p99 quá chặt khi lượng request thấp vì một vài outlier có thể làm metric nhảy mạnh.

### 4.3. Regression latency so với Stable

So sánh candidate với Stable trên cùng route, region và request class. Ví dụ candidate p95 không được tăng quá 15% so với Stable và đồng thời không vượt 500 ms. Dùng cả ngưỡng tương đối và tuyệt đối để tránh tình huống Stable vốn đã chậm khiến candidate được phép chậm hơn nữa.

### 4.4. Histogram và percentile aggregation

Nếu dùng histogram, cần bucket đủ chi tiết quanh ngưỡng SLO. Khi gộp nhiều instance, tính percentile từ histogram buckets đã cộng theo đúng chiều, không lấy trung bình các p95 riêng lẻ của Pod. Percentile của tổng phân phối không bằng trung bình percentile của từng instance.

Với Prometheus histogram, truy vấn tham khảo:

```promql
histogram_quantile(
  0.95,
  sum by (le, service_version, http_route) (
    rate(http_server_duration_seconds_bucket[5m])
  )
)
```

Tên metric/label phụ thuộc instrumentation. Xác minh histogram buckets, route template và version label trước khi dùng truy vấn làm gate tự động.

## 5. Thời gian quan sát và số mẫu tối thiểu

### 5.1. Vì sao cần cả thời gian và sample count?

Chỉ quan sát 10 phút có thể không đủ nếu candidate chỉ nhận vài request. Chỉ đủ 10.000 request cũng có thể không đủ nếu tất cả request tới trong một burst 20 giây và không đại diện cho chu kỳ traffic. Gate cần kết hợp:

- **Minimum sample count:** số request/task tối thiểu cho mỗi nhóm.
- **Observation window:** khoảng thời gian tối thiểu cần theo dõi.
- **Coverage:** các giờ cao điểm, region hoặc loại traffic quan trọng có được đại diện không.
- **Data freshness:** metrics đã ingest đầy đủ và cập nhật gần thời gian thực chưa.

Ví dụ minh họa: chỉ đánh giá gate sau khi candidate có ít nhất 1.000 request hợp lệ và đã quan sát liên tục tối thiểu 10 phút. Đây không phải ngưỡng chung; endpoint ít traffic có thể cần thời gian dài hơn hoặc synthetic/load test bổ sung.

### 5.2. Chọn sample count theo mức rủi ro

Sample count cần xét tỷ lệ lỗi nền, mức regression muốn phát hiện và mức độ nghiêm trọng. Với lỗi hiếm, vài trăm request không đủ chứng minh tỷ lệ lỗi thấp. Với endpoint có traffic rất lớn, một cửa sổ ngắn có thể nhanh chóng đủ mẫu nhưng chưa bao phủ giờ cao điểm.

Không dùng một sample floor chung cho mọi route. Có thể đặt theo nhóm:

- Route critical: sample floor và guardrail riêng.
- Route ít traffic: quan sát lâu hơn, dùng synthetic test hoặc không tự động promote.
- Background job: số task hoàn tất, task duration và oldest message age thay cho HTTP request count.
- Batch workload: số partition/chunk và dữ liệu đại diện đã xử lý.

### 5.3. Tính bất định của tỷ lệ lỗi

Khi số request ít, một lỗi có thể làm tỷ lệ tăng mạnh. Ví dụ 1 lỗi trên 20 request là 5%; 1 lỗi trên 2.000 request là 0,05%. Cùng một số lỗi nhưng ý nghĩa thống kê và rủi ro có thể khác nhau.

Với tỷ lệ lỗi hiếm, xem thêm khoảng tin cậy hoặc giới hạn trên thay vì chỉ điểm ước lượng. Nếu cần ra quyết định thống kê chặt chẽ, chọn phương pháp interval phù hợp với tỷ lệ nhị thức và thiết kế sequential đã định trước. Không coi việc quan sát 0 lỗi trong mẫu nhỏ là bằng chứng tỷ lệ lỗi bằng 0.

### 5.4. Observation window phải bao phủ hành vi cần kiểm tra

Một số lỗi chỉ xuất hiện:

- Khi tải tăng vào giờ cao điểm.
- Sau khi cache hết TTL hoặc cache cold.
- Khi token/session hết hạn.
- Khi batch hoặc scheduled job chạy.
- Khi có retry, redelivery hoặc message cũ.
- Khi một tenant lớn hoặc một region nhận traffic.

Thời gian quan sát nên bao phủ các trigger có liên quan. Nếu không thể chờ hết một chu kỳ nghiệp vụ, dùng test bổ sung và giữ rollout ở phạm vi giới hạn cho tới khi có bằng chứng.

### 5.5. Đừng để các cửa sổ chồng lấn tạo cảm giác đủ mẫu giả

Nếu đánh giá mỗi phút trên cửa sổ 10 phút, hai lần đánh giá liên tiếp dùng 9/10 phút dữ liệu giống nhau. Đây không phải hai mẫu độc lập. Khi dùng thống kê hoặc sequential test, phải tính tới việc quan sát lặp lại và tương quan giữa các cửa sổ. Với gate vận hành đơn giản, có thể yêu cầu điều kiện duy trì qua nhiều cửa sổ nhưng không diễn giải chúng như các mẫu độc lập.

## 6. Error budget và burn rate

### 6.1. Error budget

Nếu SLO availability là 99,9% trong một kỳ, error budget là phần lỗi tối đa tương ứng 0,1% request hợp lệ trong kỳ đó. Release tiêu thụ error budget khi tạo thêm lỗi. Một đợt rollout không nên tiếp tục tăng traffic nếu đang làm burn rate vượt mức policy.

### 6.2. Burn rate

Burn rate so sánh tốc độ tiêu thụ error budget hiện tại với tốc độ cho phép theo SLO. Burn rate 1 nghĩa là đang tiêu thụ budget đúng tốc độ tương ứng với SLO; burn rate 10 nghĩa là tiêu thụ nhanh gấp 10 lần tốc độ đó.

Có thể dùng burn-rate alert ở nhiều cửa sổ để phát hiện cả sự cố nhanh và suy giảm kéo dài. Quality gate có thể yêu cầu candidate không làm burn rate vượt ngưỡng đã duyệt.

### 6.3. Không thay thế version comparison bằng SLO tổng

SLO toàn service có thể vẫn đạt khi Stable chiếm 95% traffic và Candidate chỉ chiếm 5%. Vì vậy, gate nên có cả:

- Service-level SLO/error budget để bảo vệ toàn hệ thống.
- Candidate-vs-Stable regression để phát hiện lỗi riêng của bản mới.
- Absolute threshold cho các lỗi nghiêm trọng.

Khi traffic candidate còn thấp, error budget toàn service có thể che khuất regression. Cần phân tích theo version nhưng không quên tổng thể service.

## 7. So sánh candidate và Stable công bằng

### 7.1. Phân đoạn đúng

So sánh theo các chiều có thể ảnh hưởng kết quả:

- Service version và image digest.
- Route/method hoặc job type.
- Region/availability zone.
- Client version/platform.
- Tenant tier hoặc cohort đã được phê duyệt.
- Request size, item count hoặc workload class.
- Feature flag/config revision.

Không tạo metric label với ID gần như duy nhất như trace ID, order ID hoặc raw user ID. Dùng dimension có cardinality giới hạn; chi tiết từng request thuộc logs/traces.

### 7.2. Traffic mix có thể làm sai so sánh

Candidate có thể nhận phần lớn request đơn giản, hoặc ngược lại chỉ nhận tenant lớn. Error rate và latency thô khi đó không cùng điều kiện. Có thể so sánh theo từng phân đoạn rồi tổng hợp theo trọng số phù hợp, hoặc dùng routing để phân phối candidate/stable trên các cohort tương đồng.

Không thay đổi cách phân nhóm giữa các bước mà không ghi lại. Sticky routing/session affinity có thể khiến một nhóm người dùng chỉ gặp một version; điều này hữu ích cho consistency nhưng cần biết khi tính traffic share.

### 7.3. Kiểm tra dependency và saturation

Candidate có thể có error rate thấp nhưng tạo gấp đôi query tới database, làm tăng tải chung. Theo dõi dependency call rate, DB connection, queue lag, cache miss và CPU throttling theo version nếu có thể. Nếu dependency shared bị ảnh hưởng, dừng tăng traffic trước khi lỗi lan sang Stable.

### 7.4. Gắn release và config metadata

Ghi `service.version`, image digest, release ID, rollout revision, config revision và feature variant. Nếu version mới đi cùng migration hoặc flag change, cần tách timeline để xác định yếu tố gây regression. Không dùng image tag có thể bị ghi đè làm bằng chứng duy nhất.

## 8. Quy tắc quyết định promotion

### 8.1. Ví dụ quality gate theo giai đoạn

Bảng dưới đây chỉ là mẫu để nhóm thiết kế policy:

| Giai đoạn | Traffic candidate | Điều kiện trước khi tăng | Hành động nếu chưa đạt |
| --- | ---: | --- | --- |
| Smoke | 0% user traffic | Startup/readiness, synthetic test và dependency check đạt | Không mở traffic |
| Canary 1 | 5% | Đủ 1.000 request hoặc thời gian tối thiểu 10 phút; 5xx dưới absolute limit; p95 trong SLO | Hold hoặc rollback theo severity |
| Canary 2 | 10–25% | Đủ mẫu ở route quan trọng; không có regression vượt budget; saturation ổn định | Giữ tỷ lệ, điều tra |
| Expansion | 50% | Bao phủ thêm region/cohort; p95/p99 và dependency guardrail đạt | Không tăng thêm |
| Full rollout | 100% | Gate toàn bộ đạt, error budget không bị burn vượt policy | Dừng rollout/rollback |

Sample count và thời gian phải được tính theo traffic thực tế. Với route critical hoặc ít traffic, cần gate riêng. Không tăng tỷ lệ chỉ vì đã hết thời gian nếu sample floor chưa đạt.

### 8.2. Một biểu thức gate có thể đọc được

Ví dụ policy minh họa:

```text
PROMOTE candidate when all are true:
  telemetry_freshness <= 2 minutes
  candidate_requests >= 1000
  observation_duration >= 10 minutes
  candidate_5xx_rate <= 1.0%
  candidate_5xx_rate - stable_5xx_rate <= 0.3 percentage points
  candidate_p95 <= 500 ms
  candidate_p95 / stable_p95 <= 1.15
  no critical safety event
  dependency_saturation within approved limits

HOLD when:
  sample floor not met OR telemetry stale OR metric uncertain

FAIL when:
  critical event OR hard SLO threshold breached
  OR sustained regression exceeds stop threshold
```

Các giá trị trên là ví dụ, không phải mặc định production. Trong triển khai thật, cần định nghĩa cách xử lý khi Stable metric bằng 0, khi denominator bằng 0, khi route không có traffic và khi metric không tồn tại.

### 8.3. Critical event có thể override metric tổng

Một trường hợp đã xác minh về cross-tenant data exposure, giao dịch sai số tiền, mất dữ liệu hoặc bypass authorization có thể đủ để dừng ngay. Không đợi error rate hoặc latency vượt ngưỡng. Các sự kiện critical phải được định nghĩa riêng và có owner/incident policy.

### 8.4. Hold không đồng nghĩa rollback

Nếu sample chưa đủ hoặc telemetry chậm, hành động đúng thường là giữ nguyên tỷ lệ hoặc pause ramp-up. Rollback chỉ cần khi có lỗi đã vượt điều kiện dừng hoặc mức rủi ro không thể chấp nhận. Phân biệt rõ để hệ thống tự động không rollback chỉ vì traffic thấp hoặc metric chưa được ingest.

## 9. Cửa sổ quan sát và cách đánh giá liên tục

### 9.1. Rolling window

Rolling window như 5 hoặc 10 phút giúp gate phản ứng với sự cố gần thời điểm hiện tại. Cửa sổ ngắn phản ứng nhanh nhưng nhạy với nhiễu và sample ít; cửa sổ dài ổn định hơn nhưng phát hiện chậm. Có thể kết hợp:

- Short window để phát hiện lỗi đột biến.
- Long window để xác nhận regression kéo dài.
- Minimum sample để tránh quyết định từ lượng traffic quá nhỏ.

### 9.2. Consecutive windows

Một policy có thể yêu cầu ngưỡng warning xuất hiện trong 2 hoặc 3 cửa sổ liên tiếp trước khi hold hoặc fail. Điều này giảm flapping do một spike ngắn. Với hard SLO breach hoặc critical event, không cần chờ nhiều cửa sổ.

### 9.3. Không peek tùy tiện vào hiệu quả thống kê

Quality gate vận hành thường dùng ngưỡng SLO và regression để bảo vệ hệ thống. Nếu gate còn dùng kiểm định thống kê lặp lại để tuyên bố một biến thể tốt hơn, cần thiết kế sequential testing/alpha spending hoặc phương pháp phù hợp. Không dừng sớm mỗi khi p-value vừa nhỏ hơn 0,05 rồi coi kết quả là kết luận cuối cùng.

### 9.4. Telemetry freshness và completeness

Trước khi tính gate, xác minh:

- Metrics timestamp gần thời gian hiện tại.
- Ingestion pipeline không bị mất dữ liệu.
- Version label và route label có mặt.
- Request counter và latency histogram cùng phạm vi.
- Không có exporter/collector outage làm metric phẳng giả tạo.
- Không có thay đổi sampling ảnh hưởng denominator.

Nếu dữ liệu không đáng tin, trạng thái gate là `HOLD/UNKNOWN`, không phải `PASS`. Cần cảnh báo riêng cho quality-gate evaluator và telemetry pipeline.

## 10. Tự động hóa quality gate

### 10.1. Các thành phần

Một hệ thống tự động có thể gồm:

1. Rollout controller tạo candidate và điều chỉnh traffic weight.
2. Metrics backend thu thập request/error/latency/saturation.
3. Trace/log backend hỗ trợ điều tra, không nhất thiết làm denominator.
4. Gate evaluator truy vấn metrics và đánh giá policy.
5. Action controller promote, pause hoặc rollback theo kết quả.
6. Audit store ghi quyết định, dữ liệu và actor.

Gate evaluator nên có timeout, retry giới hạn và xử lý `UNKNOWN`. Không nên mặc định pass nếu metrics backend không phản hồi.

### 10.2. Trạng thái quyết định

Có thể dùng các trạng thái:

- `PASS`: đủ dữ liệu và tất cả điều kiện đạt.
- `WARN`: metric có dấu hiệu suy giảm nhưng chưa vượt ngưỡng dừng.
- `HOLD`: thiếu mẫu, telemetry stale hoặc cần quan sát thêm.
- `FAIL`: vi phạm hard threshold hoặc safety condition.
- `ERROR`: evaluator không thể chạy hoặc policy/query lỗi.

`ERROR` và `HOLD` không được chuyển thành `PASS`. Quy định rõ fail-safe behavior: dừng tăng traffic và báo người trực; với một số hệ thống, giữ candidate ở tỷ lệ hiện tại trong thời gian ngắn có thể chấp nhận, nhưng không tự promote.

### 10.3. Audit decision

Mỗi lần đánh giá cần lưu:

- Release ID, application version, image digest và rollout stage.
- Thời điểm bắt đầu/kết thúc observation window.
- Query/policy version và metric source.
- Numerator, denominator, percentile và giá trị threshold.
- Trạng thái `PASS/WARN/HOLD/FAIL/ERROR`.
- Hành động thực hiện và traffic weight trước/sau.
- Người override, lý do và ticket/incident nếu có.

Lưu snapshot giá trị metric hoặc liên kết truy vấn có thể tái lập. Không chỉ lưu một dòng “promotion succeeded”.

### 10.4. Manual override

Manual override có thể cần thiết khi có sự kiện nghiệp vụ hoặc metric chưa phản ánh đầy đủ. Tuy nhiên, override phải:

- Có người đủ thẩm quyền.
- Có lý do và change/incident ID.
- Có phạm vi và thời hạn cụ thể.
- Không được bỏ qua hard safety event như rò rỉ dữ liệu hoặc giao dịch sai nghiêm trọng.
- Được ghi audit và review sau release.

Không dùng override thường xuyên để né gate đang đặt sai. Nếu gate tạo quá nhiều false positive, sửa policy qua quy trình review và versioning.

## 11. Ví dụ cấu hình promotion policy

Một file YAML minh họa cấu trúc policy:

```yaml
qualityGate:
  name: orders-api-canary
  service: orders-api
  environment: production
  candidateVersion: "2.8.1"
  requiredTestSuites:
    - unit
    - integration
    - contract
    - e2e-smoke
    - migration-compatibility
  businessChecks:
    - name: duplicate_order_rate
      operator: eq
      threshold: 0
      severity: critical
    - name: payment_amount_mismatch_count
      operator: eq
      threshold: 0
      severity: critical
  stages:
    - trafficPercent: 5
      observation:
        minDuration: 10m
        minRequests: 1000
        telemetryMaxAge: 2m
      checks:
        - metric: http_5xx_rate
          operator: lte
          threshold: 0.01
        - metric: http_p95_latency_ms
          operator: lte
          threshold: 500
        - metric: candidate_vs_stable_5xx_delta
          operator: lte
          threshold: 0.003
      onInsufficientData: HOLD
      onFailure: ROLLBACK
    - trafficPercent: 25
      observation:
        minDuration: 15m
        minRequests: 5000
      checks:
        - metric: dependency_saturation
          operator: lte
          threshold: 0.8
      onInsufficientData: HOLD
      onFailure: PAUSE
```

Đây là schema minh họa, không phải cấu hình trực tiếp cho Argo Rollouts, Flagger hoặc một controller cụ thể. Cần xác định metric type, đơn vị, label selectors, cách tính delta, precedence giữa các stage và hành động khi evaluator lỗi. Trong YAML thật, tỷ lệ `0.01` phải được hiểu thống nhất là 1% chứ không phải 0,01 điểm phần trăm.

### 11.1. Áp dụng quality gate theo deployment strategy

| Chiến lược | Gate trước khi chuyển traffic | Gate trong/sau chuyển traffic |
| --- | --- | --- |
| Recreate | Kiểm tra artifact, migration compatibility, startup/readiness, smoke test và dependency trước khi dừng bản cũ | Sau khi version mới nhận traffic, theo dõi error/latency và có ngưỡng rollback; lưu ý có thể có khoảng downtime nên cần xác minh nhanh các luồng cốt lõi |
| Rolling Update | Xác nhận Pod mới Ready, contract tương thích với Pod cũ và capacity đủ cho `maxSurge` | Phân đoạn metric theo ReplicaSet/version; giữ gate trong lúc hai version cùng nhận request; không chỉ nhìn metric tổng |
| Blue-Green | Kiểm tra Green bằng smoke/synthetic test, schema và dependency; xác nhận Blue vẫn có thể rollback | Sau cutover, theo dõi Green theo traffic thật; giữ rollback window và xác minh Blue đọc được dữ liệu do Green tạo nếu phải quay lại |
| Canary | Kiểm tra smoke test và chọn cohort/traffic ban đầu có kiểm soát | Áp dụng sample floor, observation window và guardrail ở từng mức 1/5/10/25/50%; chỉ tăng khi gate pass |

Quality gate cần theo đúng cơ chế chuyển traffic. Với Recreate, không có giai đoạn hai ReplicaSet cùng chia traffic như Rolling Update; với Blue-Green, smoke test trên Green chưa thay thế quan sát sau cutover; với Canary, mỗi lần tăng weight là một quyết định promotion mới. Trong mọi trường hợp, kiểm tra migration, queue/worker và side effect dùng chung trước khi cho phép rollback hoặc tăng traffic.

## 12. Tình huống vận hành

### Tình huống A — Error rate thấp nhưng sample quá ít

Canary nhận 5 request trong 10 phút, không có lỗi. Dashboard hiển thị error rate 0%. Nhóm phát hành muốn tăng lên 50%.

**Cách xử lý:** gate trả `HOLD` vì sample floor chưa đạt. Không thể suy ra tỷ lệ lỗi thực bằng 0 từ 5 request. Giữ traffic nhỏ, tăng thời gian quan sát hoặc dùng synthetic/load test bổ sung nếu phù hợp.

### Tình huống B — Candidate tốt hơn Stable nhưng cả hai vi phạm SLO

Stable 5xx là 2%, Candidate 1,5%, trong khi hard SLO threshold là 1%.

**Cách xử lý:** candidate có regression tương đối tốt hơn Stable nhưng vẫn không đạt ngưỡng tuyệt đối. Không tự động promote chỉ vì candidate ít lỗi hơn. Đánh giá nguyên nhân sự cố nền và quyết định release theo policy.

### Tình huống C — p95 đạt nhưng p99 tăng mạnh

Candidate p95 gần Stable nhưng p99 tăng từ 900 ms lên 4 giây. Lỗi tập trung ở tenant có dữ liệu lớn.

**Cách xử lý:** giữ tỷ lệ và phân đoạn theo tenant/workload class. Kiểm tra trace và dependency latency. Nếu p99 là guardrail đã định trước và vượt ngưỡng, không promote dù p95 đạt.

### Tình huống D — Metrics pipeline bị stale

Collector mất kết nối 5 phút, dashboard hiển thị error rate phẳng ở 0%. Gate evaluator vẫn chạy.

**Cách xử lý:** telemetry freshness/completeness thất bại nên gate là `HOLD` hoặc `ERROR`. Không promote. Khôi phục pipeline, xác định khoảng dữ liệu thiếu và đánh giá lại bằng dữ liệu hợp lệ.

### Tình huống E — Regression chỉ xuất hiện ở một region

Candidate có error rate tổng thấp, nhưng region C có 5xx tăng gấp 4 lần do kết nối tới dependency khu vực đó.

**Cách xử lý:** gate phải có phân đoạn region cho luồng quan trọng. Giữ hoặc giảm traffic ở region C, kiểm tra dependency và routing. Không để số liệu tốt ở các region khác che khuất sự cố cục bộ.

### Tình huống F — Traffic tăng làm dependency shared quá tải

Candidate không có lỗi ở 5%, nhưng khi lên 25%, số truy vấn DB tăng và connection pool gần cạn.

**Cách xử lý:** đặt saturation/dependency guardrail bên cạnh error/latency. Dừng tăng traffic, đánh giá query count và capacity. Có thể tối ưu code hoặc giới hạn rollout; không đợi tới khi 5xx tăng mới phản ứng.

### Tình huống G — Gate dao động giữa Pass và Fail

Error rate thay đổi mạnh theo từng cửa sổ 1 phút do lượng request thấp.

**Cách xử lý:** dùng sample floor, cửa sổ dài hơn, hysteresis hoặc nhiều cửa sổ liên tiếp; critical event vẫn dừng ngay. Không tăng traffic dựa trên một cửa sổ Pass đơn lẻ.

### Tình huống H — Metrics tốt nhưng integration test chưa chạy

Candidate có error rate và latency tốt ở Canary 5%, nhưng pipeline bỏ qua integration test do môi trường test bị lỗi.

**Cách xử lý:** không xem trạng thái skipped là pass. Giữ rollout ở mức hiện tại hoặc đưa về 0 tùy policy; khôi phục test environment và chạy lại suite bắt buộc trên đúng image digest. Nếu không thể chạy test, cần quyết định exception có thẩm quyền và ghi audit; không tự động promote.

### Tình huống I — API thành công nhưng dữ liệu nghiệp vụ sai

Candidate trả 201 cho mọi request tạo đơn, error rate thấp, nhưng đối soát phát hiện một số đơn có tổng tiền khác với payment provider.

**Cách xử lý:** business invariant bị vi phạm nên dừng candidate theo severity, bảo toàn trace/log và đối soát order/payment. Kiểm tra currency, rounding, retry và idempotency. Không dùng HTTP success để kết luận release đạt chất lượng.

## 13. Runbook khi quality gate không đạt

| Bước | Hành động | Bằng chứng cần lưu |
| --- | --- | --- |
| 1. Xác định stage | Candidate version, traffic weight, route và region | Release ID, rollout stage |
| 2. Kiểm tra dữ liệu | Freshness, completeness, numerator/denominator và sample count | Query snapshot và data timestamp |
| 3. Phân loại gate | Warning, Hold, Fail hay evaluator Error | Policy version và metric values |
| 4. Giữ traffic | Ngăn tăng weight khi chưa đủ bằng chứng | Traffic weight trước/sau |
| 5. Điều tra | So sánh Stable/Candidate, trace, logs và dependency | Trace/log links, giả thuyết |
| 6. Containment | Pause, giảm candidate, tắt flag hoặc rollback theo severity | Actor, thời điểm và hành động |
| 7. Xác minh | Đo lại error, latency, saturation và SLO | Dashboard sau containment |
| 8. Quyết định | Sửa lỗi, thử lại hoặc kết thúc release | Owner, approver và ticket |
| 9. Ghi audit | Lưu metric, query, threshold và override nếu có | Gate decision record |

Không thay threshold ngay trong lúc gate fail chỉ để rollout tiếp tục. Nếu phát hiện threshold sai, dừng promotion, review policy và tạo revision mới có người duyệt.

## 14. Checklist quality gate

### Trước khi mở candidate traffic

- [ ] Xác định SLI chính cho error, latency và saturation.
- [ ] Định nghĩa numerator, denominator, status/error classification và route scope.
- [ ] Chọn absolute threshold và allowed regression so với Stable.
- [ ] Chọn p95/p99 hoặc metric latency phù hợp SLO.
- [ ] Đặt minimum sample count và minimum observation duration.
- [ ] Xác định các giờ/region/cohort/workload cần được bao phủ.
- [ ] Có telemetry freshness/completeness gate.
- [ ] Có critical safety trigger không phụ thuộc metric tổng.
- [ ] Có hành động Pass/Warn/Hold/Fail/Error rõ ràng.
- [ ] Kiểm thử query, unit, label và policy evaluator trước production.

### Trong rollout

- [ ] So sánh Candidate và Stable trên cùng route/traffic class khi có thể.
- [ ] Hiển thị request count cùng error rate và percentile.
- [ ] Theo dõi p95/p99, dependency saturation và queue lag.
- [ ] Không promote khi sample chưa đủ hoặc telemetry stale.
- [ ] Đánh giá lại sau mỗi lần tăng traffic.
- [ ] Ghi release/config/flag revision và traffic weight.
- [ ] Có người trực và khả năng pause/rollback.

### Sau rollout hoặc rollback

- [ ] Xác minh SLO và guardrail toàn service.
- [ ] Xác minh candidate không còn nhận traffic ngoài phạm vi dự kiến.
- [ ] Lưu metric snapshot, query, policy version và quyết định.
- [ ] Ghi nhận false positive/false negative và điều chỉnh gate qua review.
- [ ] Theo dõi đủ thời gian để phát hiện lỗi trễ hoặc batch/queue effects.

## 15. Bài tập thực hành

### Bài tập 1 — Viết gate cho error rate

Stable có 5xx rate 0,2%, Candidate có 0,6%. Policy cho phép regression tối đa 0,25 điểm phần trăm và hard limit là 1%. Candidate có 2.000 request trong 10 phút. Gate nên trả trạng thái nào?

**Gợi ý:** Candidate tăng 0,4 điểm phần trăm so với Stable, vượt allowed regression 0,25 nhưng vẫn dưới hard limit 1%. Nếu policy định nghĩa regression vượt ngưỡng là Fail, không promote; có thể Hold/Fail tùy severity/action đã ghi trước. Không tự chọn trạng thái sau khi xem kết quả.

### Bài tập 2 — Kết hợp p95, p99 và sample floor

Candidate có p95 420 ms, p99 2.100 ms; Stable có p95 400 ms, p99 900 ms. Số request Candidate mới là 80. Hãy nêu lý do chưa nên promote và dữ liệu cần thêm.

**Gợi ý:** p95 tăng 5%, p99 tăng mạnh hơn gấp đôi; sample 80 có thể chưa đủ cho p99 ổn định. Giữ tỷ lệ, thu thập thêm mẫu, phân đoạn route/tenant và mở trace chậm. Nếu p99 hard limit đã bị vượt, hành động theo policy dù sample floor chưa đạt.

### Bài tập 3 — Chọn observation window

Một dịch vụ có traffic cao điểm vào 9–11 giờ và một batch chạy lúc 2 giờ sáng. Rollout bắt đầu lúc 14 giờ. Một cửa sổ 15 phút có đủ chứng minh release an toàn không? Hãy đề xuất kế hoạch quan sát.

**Gợi ý:** chưa bao phủ peak hoặc batch. Có thể giữ rollout ở tỷ lệ nhỏ qua các chu kỳ liên quan, chạy synthetic/load test đại diện và đặt gate riêng cho batch worker. Nêu rõ phạm vi hành vi chưa quan sát.

### Bài tập 4 — Telemetry stale

Gate evaluator nhận error rate bằng 0% nhưng timestamp metric đã cũ 4 phút, trong khi policy cho phép tối đa 1 phút. Hãy quyết định và giải thích.

**Gợi ý:** trạng thái `HOLD` hoặc `ERROR`, không phải Pass. Dừng tăng traffic, khôi phục pipeline và xác minh completeness trước khi đánh giá lại.

### Bài tập 5 — Thiết kế promotion stage

Thiết kế các bước 5% → 10% → 25% → 50% → 100% cho API tạo đơn hàng. Mỗi bước cần nêu sample floor, observation duration, error threshold, p95/p99 và dependency guardrail. Giải thích cách xử lý khi một region không đủ traffic.

**Gợi ý:** dùng policy khác nhau theo traffic volume nhưng cùng SLO; không coi thiếu mẫu là Pass. Với region ít traffic, quan sát lâu hơn hoặc chạy synthetic test bổ sung; không gộp region nếu việc gộp che khuất lỗi cục bộ.

## Ghi nhớ

- Quality gate là phép đo, điều kiện quyết định và hành động rõ ràng trước khi tăng traffic.
- Readiness chỉ xác nhận instance có thể nhận traffic; nó không chứng minh release đạt SLO.
- Error rate phải có numerator, denominator và phân loại lỗi; latency phải xác định điểm đo và percentile.
- Kết hợp ngưỡng tuyệt đối với regression so với Stable để không bỏ qua sự cố nền hoặc regression mới.
- Cần cả sample floor, observation window, coverage và telemetry freshness; thiếu dữ liệu là Hold/Unknown, không phải Pass.
- p95/p99 và saturation/dependency guardrail giúp phát hiện vấn đề bị che bởi average hoặc error rate tổng.
- Đánh giá lại sau mỗi lần tăng traffic; 5% ổn định không bảo đảm 100% ổn định.
- Tự động hóa phải có trạng thái Pass/Warn/Hold/Fail/Error, audit và fail-safe behavior.
- Critical safety event có thể dừng ngay mà không chờ đủ mẫu hoặc hết observation window.
- Mọi ngưỡng ví dụ phải được hiệu chỉnh theo SLO, baseline, traffic và hậu quả nghiệp vụ của dịch vụ.
