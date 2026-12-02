# Xử lý dữ liệu không đủ mà không mặc định coi là triển khai an toàn

**Chương: Cổng kiểm soát**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, tập trung vào việc lựa chọn và vận hành các chiến lược Recreate, Rolling Update, Blue-Green và Canary trên Kubernetes hoặc cloud. Trước khi mở rộng một release, hệ thống thường đánh giá health check, error rate, latency, business metric, tính tương thích dữ liệu và trạng thái hạ tầng. Tuy nhiên, các nguồn dữ liệu có thể bị mất, trễ, sai nhãn, thiếu mẫu hoặc không đủ đại diện cho traffic thực tế.

Một quality gate chỉ đáng tin khi dữ liệu đầu vào đủ mới, đủ đầy đủ và đúng phạm vi. **Không có bằng chứng về lỗi không đồng nghĩa có bằng chứng an toàn.** Khi dữ liệu không đủ, trạng thái đúng thường là Unknown hoặc Inconclusive; quyết định mở rộng rollout phải được giữ lại cho đến khi có bằng chứng hợp lệ. Việc thiếu telemetry tự nó chưa luôn chứng minh release lỗi và không nhất thiết buộc rollback ngay lập tức. Cần tách quyết định dừng mở rộng khỏi quyết định chuyển traffic về bản ổn định, dựa trên mức độ rủi ro và các tín hiệu an toàn còn đáng tin cậy.

## 1. Quality gate cần đánh giá bằng chứng, không chỉ giá trị metric

Quality gate là tập điều kiện được xác định trước để quyết định một release có được tiếp tục sang bước tiếp theo hay không. Một gate có thể dùng:

- Health/readiness và trạng thái workload.
- Error rate, latency và saturation.
- Business invariant như tỷ lệ thanh toán thành công hoặc đơn hàng hợp lệ.
- Data/schema compatibility và replication lag.
- Security scan, artifact signature và policy.
- Tình trạng hạ tầng, dependency và khả năng rollback.
- Chất lượng dữ liệu observability dùng để đánh giá các điều kiện trên.

Nếu dashboard không có dữ liệu error rate trong 10 phút vừa qua, không thể diễn giải giá trị đó thành 0%. Nếu synthetic check ngừng chạy, trạng thái dịch vụ không tự động trở thành Healthy. Nếu metrics pipeline bị trễ, một biểu đồ vẫn hiển thị đường thẳng có thể chỉ là sample cũ được giữ lại.

Gate phải trả lời hai câu hỏi:

1. **Điều kiện của release có đạt hay không?**
2. **Bằng chứng dùng để kết luận có đủ tin cậy hay không?**

Chỉ khi cả hai câu hỏi có câu trả lời phù hợp mới được quyết định promotion.

## 2. Phân biệt PASS, FAIL và trạng thái không đủ bằng chứng

Không nên ép mọi kết quả thành Boolean. Một mô hình thực tế có các trạng thái:

| Trạng thái | Ý nghĩa | Quyết định mặc định |
|---|---|---|
| PASS | Bằng chứng hợp lệ và mọi điều kiện bắt buộc đạt | Có thể xem xét promotion |
| FAIL | Bằng chứng hợp lệ cho thấy một điều kiện bắt buộc bị vi phạm | Dừng gate; xử lý hoặc rollback theo policy |
| INCONCLUSIVE | Có dữ liệu nhưng chưa đủ mẫu hoặc chưa đủ độ chắc chắn | Giữ nguyên rollout, thu thập thêm |
| STALE | Có dữ liệu nhưng đã quá thời hạn freshness | Không dùng để promotion; khôi phục nguồn |
| UNKNOWN | Thiếu dữ liệu hoặc không xác định được trạng thái | Không promotion; điều tra |
| NOT_APPLICABLE | Gate không áp dụng theo policy đã khai báo | Bỏ qua có kiểm soát và lưu lý do |

Các trạng thái này không thể thay thế cho nhau. Ví dụ:

- Error rate 0% với 0 request là INCONCLUSIVE, không phải PASS.
- Metrics không được scrape trong 8 phút là STALE hoặc UNKNOWN, không phải PASS.
- Có 10 request và không lỗi có thể chưa đạt minimum sample size.
- Có 10.000 request và error rate vượt hard threshold là FAIL.
- Một gate security được khai báo không áp dụng cho loại artifact cụ thể có thể là NOT_APPLICABLE, nhưng phải có policy cho phép.

### 2.1. Không đủ dữ liệu khác với dữ liệu cho thấy không an toàn

Hãy phân biệt ba tình huống:

- **Không có bằng chứng xấu:** chưa quan sát thấy lỗi, nhưng có thể chưa đủ dữ liệu.
- **Có bằng chứng tốt:** dữ liệu đầy đủ, mới, đại diện và các guardrail đạt.
- **Có bằng chứng xấu:** dữ liệu hợp lệ xác nhận điều kiện vi phạm.

Quality gate chỉ được PASS trong trường hợp thứ hai. Trường hợp đầu tiên phải giữ trạng thái chưa kết luận. Trường hợp thứ ba cần hành động theo mức độ nghiêm trọng.

## 3. Vì sao dữ liệu observability có thể không đủ?

Các nguyên nhân thường gặp:

| Vấn đề | Dấu hiệu | Ảnh hưởng đến gate |
|---|---|---|
| Metrics scrape failure | Target down, series biến mất | Không biết metric hiện tại |
| Pipeline ingestion lag | Timestamp event cũ, dữ liệu đến trễ | Đánh giá nhầm trạng thái quá khứ |
| Sampling | Chỉ một phần trace/request được ghi | Mẫu không đại diện hoặc bỏ sót lỗi hiếm |
| Missing labels | Release ID/region/version rỗng | Không tách được Candidate và Control |
| Cardinality/aggregation error | Series bị drop hoặc gộp sai | Mất phân biệt cohort |
| Clock skew | Timestamp giữa các nguồn lệch nhau | Tương quan sai thứ tự sự kiện |
| Low traffic | Ít request trong cửa sổ | Tỷ lệ error/latency thiếu độ tin cậy |
| Metric reset | Counter reset sau restart | Rate có thể bị tính sai nếu query không phù hợp |
| Collector overload | Buffer drop, exporter queue đầy | Mất mẫu trong giai đoạn tải cao |
| Dashboard stale cache | Biểu đồ chưa cập nhật | Người vận hành thấy dữ liệu cũ như hiện tại |
| Schema change | Tên metric/label thay đổi giữa release | Query trả thiếu series |
| Region partition | Một region không gửi telemetry | Kết luận tổng hợp bỏ sót khu vực |

Sự cố telemetry thường xảy ra đúng lúc hệ thống có tải cao hoặc đang rollout, tức là lúc cần bằng chứng nhất. Do đó, data quality phải là một gate độc lập.

## 4. Định nghĩa evidence contract cho mỗi gate

Mỗi gate nên công bố rõ dữ liệu nào cần có và cách xác minh dữ liệu đó.

Một evidence contract nên gồm:

| Thuộc tính | Nội dung |
|---|---|
| Gate ID | Định danh ổn định |
| Metric/Signal | Metric, event hoặc trạng thái cần đánh giá |
| Scope | Service, release, region, route, cohort hoặc workload |
| Source | Prometheus, tracing, log pipeline, Kubernetes API, synthetic monitor hoặc business system |
| Expected cadence | Chu kỳ cập nhật dự kiến |
| Freshness limit | Tuổi tối đa được chấp nhận |
| Completeness | Tỷ lệ sample/target/region bắt buộc phải có |
| Minimum sample | Số mẫu tối thiểu hoặc điều kiện đủ dữ liệu |
| Aggregation | Cách tính, percentile, window và denominator |
| Threshold | Ngưỡng PASS/FAIL |
| Failure behavior | Cách xử lý khi thiếu, stale hoặc source lỗi |
| Owner | Nhóm chịu trách nhiệm |
| Policy revision | Phiên bản định nghĩa gate |

Không để logic gate phụ thuộc vào một dashboard query không được version hóa. Query, label schema, aggregation window và ngưỡng cần được review như một phần của release policy.

## 5. Kiểm tra freshness: dữ liệu có còn phản ánh hiện tại?

Freshness là độ mới của bằng chứng. Một metric có giá trị hợp lệ về mặt số học nhưng quá cũ không thể xác nhận trạng thái hiện tại.

Ví dụ:

~~~text
now = 10:15:00
last_sample_timestamp = 10:08:00
freshness_limit = 2 minutes

sample_age = 7 minutes
result = STALE
~~~

Cần xác định freshness theo loại tín hiệu:

- Metrics của request rate có thể cần cập nhật mỗi vài chục giây.
- Kubernetes workload status có thể cần được đồng bộ nhanh hơn một số business report.
- Business outcome như refund hoặc chargeback có thể có độ trễ tự nhiên dài hơn.
- Security scan là kết quả theo artifact digest; không nhất thiết phải cập nhật liên tục nhưng phải khớp artifact đang triển khai.
- Replication lag cần timestamp và trạng thái theo từng region.

Không dùng một freshness limit cho mọi loại dữ liệu. Một metric có cadence 5 phút không thể bị coi là stale sau 30 giây nếu nguồn vốn không phát nhanh hơn; ngược lại, health check dự kiến mỗi 10 giây mà đã mất 3 phút thì không còn là bằng chứng hiện tại.

### 5.1. Kiểm tra timestamp và clock skew

Khi kết hợp nhiều nguồn, cần biết timestamp là event time, scrape time, ingestion time hay query time.

Nên lưu riêng:

- Event timestamp: lúc sự kiện xảy ra.
- Observation timestamp: lúc collector quan sát.
- Ingestion timestamp: lúc dữ liệu vào pipeline.
- Evaluation timestamp: lúc gate tính kết quả.

Nếu clock của node hoặc service lệch, so sánh thời gian có thể sai. Dùng đồng bộ thời gian đáng tin cậy và ghi nhận mức clock skew. Với gate phụ thuộc thứ tự sự kiện, không chỉ dựa vào timestamp từ một client không tin cậy.

## 6. Kiểm tra completeness và coverage

Completeness là mức độ dữ liệu bắt buộc đã được thu thập. Một dashboard có số liệu nhưng thiếu một region hoặc một route quan trọng vẫn có thể dẫn đến kết luận sai.

Ví dụ release triển khai tại 4 region:

| Region | Telemetry mới | Error metric | Workload state | Gate evidence |
|---|---|---|---|---|
| ap-southeast-1 | Có | Có | Có | Đủ |
| ap-northeast-1 | Có | Có | Có | Đủ |
| eu-west-1 | Không | Thiếu | Có | Không đủ |
| us-east-1 | Có | Có | Có | Đủ |

Nếu cả bốn region là bắt buộc, completeness không đạt. Không được tính coverage bằng cách âm thầm bỏ region đang mất telemetry khỏi mẫu số.

Một công thức minh họa:

~~~text
Evidence coverage =
Số scope có bằng chứng hợp lệ và mới
------------------------------------ × 100%
Tổng scope bắt buộc theo policy
~~~

Scope có thể là region, cluster, route, partition hoặc cohort. Mẫu số phải lấy từ release manifest/policy đã duyệt, không lấy từ số series hiện có vì nguồn dữ liệu mất có thể làm mẫu số tự giảm.

Cần phân biệt:

- Missing source: nguồn không gửi dữ liệu.
- Missing scope: một region/route không được đại diện.
- Missing field: thiếu release ID hoặc label cần thiết.
- Missing sample: cửa sổ không có event.
- Legitimately zero: có bằng chứng rằng không phát sinh event trong cửa sổ.

Zero và missing không giống nhau. Nếu không có request, error count bằng 0 có thể đúng nhưng error rate vẫn không có mẫu số để đánh giá.

## 7. Denominator và minimum sample size

Một tỷ lệ chỉ có ý nghĩa khi denominator hợp lệ.

Ví dụ:

~~~text
Error rate = failed requests / total requests
~~~

Nếu total requests bằng 0, error rate không phải 0%; kết quả là không xác định. Nếu total requests chỉ bằng 3, một request lỗi tạo ra 33,3% nhưng chưa chắc đại diện cho dài hạn. Nếu 100.000 request không có lỗi, bằng chứng mạnh hơn nhưng vẫn cần xem traffic mix và độc lập thống kê.

Mỗi gate cần xác định:

- Minimum request/message count.
- Minimum duration hoặc số chu kỳ nghiệp vụ.
- Số region/replica/cohort tối thiểu.
- Mức traffic share tối thiểu để đánh giá Candidate.
- Cách xử lý traffic rất thấp.
- Cách tính sample độc lập khi request từ cùng user/tenant có tương quan.

Không kéo dài rollout vô hạn để chờ đủ mẫu. Đặt maximum observation window; nếu đến hạn vẫn thiếu mẫu, giữ trạng thái INCONCLUSIVE và escalation để chọn một phương án có kiểm soát.

### 7.1. Ví dụ Wilson interval cho tỷ lệ lỗi

Với tỷ lệ lỗi nhỏ và sample thấp, confidence interval thông thường dựa trên xấp xỉ chuẩn có thể không phù hợp. Có thể dùng Wilson interval hoặc phương pháp phù hợp khác để thể hiện độ bất định.

Không cần biến quality gate thành một bài thống kê phức tạp, nhưng phải tránh quy tắc kiểu “không thấy lỗi thì PASS” khi số request quá ít. Đặt minimum sample và ngưỡng thực tiễn trước khi chạy.

## 8. Sampling và khả năng bỏ sót lỗi

Tracing hoặc log pipeline thường sampling để giảm chi phí. Sampling có thể bỏ sót lỗi nếu:

- Chỉ lấy mẫu ngẫu nhiên với tỷ lệ thấp.
- Lỗi hiếm hoặc chỉ xuất hiện trong một route.
- Candidate có traffic share nhỏ.
- Error trace không được ưu tiên giữ lại.
- Sampling rate khác nhau giữa Control và Candidate.

Một số biện pháp:

- Giữ 100% error logs có cấu trúc phù hợp khi chi phí cho phép.
- Dùng tail-based sampling để ưu tiên trace chậm hoặc lỗi.
- Giữ sampling policy nhất quán giữa các nhóm.
- Theo dõi số trace được giữ và sampling rate theo release.
- Dùng metrics counter cho tổng số request/error thay vì suy tỷ lệ từ sampled traces.
- Không coi số trace sampled là denominator của toàn bộ traffic nếu chưa hiệu chỉnh.

Metrics tổng hợp và traces phục vụ hai mục tiêu khác nhau. Metrics thường phù hợp để đo tỷ lệ toàn cục; traces giúp điều tra đường đi và nguyên nhân của từng request. Không thay thế metric denominator bằng số trace được sample.

## 9. Phát hiện Sample Ratio Mismatch và mất cân bằng cohort

Trong Canary hoặc A/B-style rollout, tỷ lệ phân bổ thực tế có thể lệch với policy.

Ví dụ dự kiến Candidate 10%, Control 90%, nhưng dữ liệu ghi nhận Candidate 2%. Nguyên nhân có thể là:

- Routing rule không áp dụng.
- Label release ID bị thiếu.
- Một số request bị drop trước instrumentation.
- Candidate không Ready trong một phần cửa sổ.
- Gateway cache cấu hình cũ.
- Traffic targeting hoặc tenant distribution thay đổi.

Cần kiểm tra ratio trên đơn vị phù hợp: request, user, tenant, message hoặc partition tùy thiết kế. Nếu mỗi user gửi nhiều request, số request không tương đương số đơn vị randomization độc lập.

Nếu SRM chưa giải thích được, gate không nên PASS. Có thể giữ rollout ở mức hiện tại hoặc pause để xác minh assignment/routing. Không điều chỉnh ngưỡng sau khi xem kết quả chỉ để làm tỷ lệ đạt.

## 10. Data quality gate nên chạy trước outcome gate

Một chuỗi gate có thể chia thành hai lớp:

**Evidence/data gate**

- Nguồn dữ liệu hoạt động.
- Timestamp đủ mới.
- Coverage đủ scope.
- Labels và schema đúng.
- Denominator hợp lệ.
- Sample size đạt.
- Sampling và aggregation không làm sai diễn giải.

**Release outcome gate**

- Error rate dưới ngưỡng.
- Latency trong SLO.
- Business metric đạt.
- Resource và saturation an toàn.
- Data compatibility đạt.
- Security và health đạt.

Nếu evidence/data gate không đạt, outcome gate phải trả UNKNOWN/STALE/INCONCLUSIVE thay vì PASS. Không được lấy một metric khác đang khỏe để thay thế một gate bắt buộc bị thiếu, trừ khi policy đã định nghĩa nguồn dự phòng tương đương và cách sử dụng.

## 11. Hợp nhất nhiều gate mà không che giấu trạng thái thiếu

Một release có nhiều gate. Cần quy định thứ tự ưu tiên:

- Bất kỳ hard safety gate nào FAIL thì kết quả tổng thể FAIL.
- Nếu không có hard FAIL nhưng một gate bắt buộc UNKNOWN/STALE/INCONCLUSIVE, kết quả tổng thể không thể PASS.
- Chỉ khi mọi gate bắt buộc PASS hoặc NOT_APPLICABLE hợp lệ mới có thể xem xét promotion.
- Gate informational có thể cảnh báo mà không chặn nếu policy cho phép.
- NOT_APPLICABLE phải có lý do và policy revision, không được tự gán để bỏ qua lỗi dữ liệu.

Ví dụ:

| Gate | Kết quả | Trạng thái tổng hợp |
|---|---|---|
| Artifact signature | PASS | |
| Workload readiness | PASS | |
| Candidate error rate | UNKNOWN (metrics missing) | |
| p95 latency | PASS | |
| Database compatibility | PASS | **Không đủ điều kiện promotion** |

Một kết quả tổng hợp nên giữ lại trạng thái từng gate và lý do. Không chỉ trả một chữ “Blocked” mà không cho biết gate nào thiếu dữ liệu.

## 12. Fail closed cho promotion, nhưng chọn hành động vận hành theo rủi ro

“Fail closed” trong quality gate nghĩa là thiếu bằng chứng thì không cấp quyền promotion. Nó không có nghĩa mọi lần mất telemetry đều phải lập tức tắt toàn bộ hệ thống hoặc rollback mọi region.

Phân biệt các hành động:

| Hành động | Khi phù hợp |
|---|---|
| Hold | Giữ rollout ở đúng trạng thái hiện tại, chờ nguồn dữ liệu khôi phục trong thời gian ngắn |
| Pause | Ngừng mở rộng traffic hoặc wave tiếp theo |
| Reduce exposure | Giảm Candidate về mức đã được policy cho phép hoặc ngừng nhận traffic mới |
| Rollback | Đưa traffic/workload về stable khi có bằng chứng lỗi, rủi ro không thể chấp nhận hoặc policy yêu cầu |
| Escalate | Chuyển người có thẩm quyền quyết định khi hết observation window hoặc có xung đột tín hiệu |
| Resume | Chỉ tiếp tục sau khi evidence gate hợp lệ và các gate bắt buộc đạt |

Quy tắc thực tế:

- Nếu Candidate chưa nhận traffic và evidence source mất: không bắt đầu rollout.
- Nếu Canary đang ở mức nhỏ và telemetry mất: pause mở rộng; đánh giá mức exposure hiện tại và các tín hiệu độc lập còn lại.
- Nếu Candidate có hard safety violation đã xác nhận: dừng/rollback theo incident policy, không chờ telemetry phục hồi.
- Nếu telemetry mất lâu ở dịch vụ critical và không thể xác minh rủi ro: áp dụng chính sách bảo thủ đã định trước, có thể rút Candidate khỏi traffic.
- Nếu lỗi nằm ở observability pipeline nhưng health/business signals độc lập vẫn đủ tin cậy, vẫn phải tuân thủ evidence contract; chỉ được dùng nguồn thay thế nếu policy đã phê duyệt.
- Không giữ Candidate vô thời hạn trong trạng thái không quan sát được.

Điểm quan trọng: không dùng “không thấy lỗi” làm lý do mở rộng khi dữ liệu không còn được thu thập.

## 13. Phân loại gate theo mức độ rủi ro

Không phải gate nào cũng có cùng mức nghiêm trọng.

| Tier | Ví dụ | Khi dữ liệu thiếu |
|---|---|---|
| Critical safety | Data loss, security boundary, payment correctness, destructive migration | Chặn promotion; áp dụng incident/rollback policy nếu không thể bảo đảm an toàn |
| Availability/SLO | Error rate, latency, health, capacity | Pause promotion; đánh giá tín hiệu độc lập và exposure |
| Business outcome | Conversion, transaction success, fulfillment | Inconclusive; giữ cohort và thu thập thêm theo cửa sổ định trước |
| Operational advisory | CPU trend, cost trend, warning metric | Cảnh báo/escalate theo policy; không tự bỏ qua gate bắt buộc khác |

Một gate Critical không nên được “bù” bằng nhiều gate PASS ít quan trọng. Ví dụ image signature PASS và CPU tốt không bù được việc không xác định được migration có làm mất dữ liệu hay không.

## 14. Nguồn dự phòng và xác minh chéo

Có thể thiết kế nguồn evidence dự phòng, nhưng phải chứng minh chúng đo cùng điều cần đo.

Ví dụ:

- Prometheus metrics chính mất, có thể dùng telemetry từ gateway nếu cùng định nghĩa request/error và có release label.
- Kubernetes API cho biết Pod Ready, nhưng không thay thế được external LB target health.
- Synthetic check có thể xác nhận đường đi cơ bản, nhưng không thay thế business metric của toàn bộ traffic.
- Log-based error count có thể đối chiếu metrics, nhưng cần biết sampling/drop rate và schema.
- Database audit/transaction counters có thể kiểm tra business write, nhưng không thay thế latency của API.

Mỗi nguồn dự phòng cần có:

- Owner và health status.
- Freshness và completeness threshold.
- Mapping định nghĩa metric.
- Phạm vi region/route/release.
- Cách xử lý khi nguồn chính và phụ mâu thuẫn.

Không dùng “majority vote” máy móc giữa các nguồn nếu chúng đo những khái niệm khác nhau. Khi tín hiệu xung đột, trả Inconclusive và điều tra.

## 15. Ví dụ policy quality gate

Policy minh họa:

~~~yaml
apiVersion: delivery.example.io/v1
kind: QualityGatePolicy
metadata:
  name: catalog-canary
spec:
  release:
    service: catalog-api
    candidateExposure: 10
  evidence:
    freshness:
      metricsMaxAgeSeconds: 90
      workloadMaxAgeSeconds: 30
    coverage:
      requiredRegions:
        - ap-southeast-1
        - ap-northeast-1
      minimumRegionCoveragePercent: 100
    sample:
      minimumRequests: 5000
      minimumObservationSeconds: 600
  gates:
    - id: artifact-signature
      tier: critical
      required: true
      onMissing: block
    - id: candidate-error-rate
      tier: availability
      required: true
      thresholdPercent: 1
      onMissing: inconclusive
    - id: p95-latency
      tier: availability
      required: true
      maximumMs: 500
      onMissing: inconclusive
    - id: business-integrity
      tier: critical
      required: true
      onMissing: block
  decision:
    unknownAction: hold
    staleAction: pause
    inconclusiveAction: hold
    hardFailAction: stop-and-assess-rollback
    maximumHoldSeconds: 900
~~~

Đây là ví dụ policy cho một hệ thống điều phối release, không phải schema Kubernetes chuẩn. Ngưỡng và hành động phải được điều chỉnh theo SLO, traffic và mức độ quan trọng của dịch vụ.

Policy nên tách onMissing khỏi hardFailAction. Thiếu dữ liệu là một loại kết quả; dữ liệu hợp lệ cho thấy lỗi là loại kết quả khác. Quyết định rollback có thể phụ thuộc thêm vào exposure, impact và các tín hiệu safety còn lại.

## 16. Pseudocode đánh giá gate

Ví dụ logic tổng quát:

~~~text
function evaluateGate(evidence, policy, now):
    if evidence.sourceUnavailable:
        return UNKNOWN

    if evidence.sampleTimestamp is missing:
        return UNKNOWN

    if now - evidence.sampleTimestamp > policy.freshnessLimit:
        return STALE

    if evidence.schemaVersion != policy.expectedSchema:
        return UNKNOWN

    if evidence.criticalEventConfirmed and evidence.eventSourceValid:
        return FAIL

    if evidence.hardThresholdEvidenceValid and evidence.value violates policy.hardThreshold:
        return FAIL

    if evidence.scopeCoverage < policy.minimumCoverage:
        return INCONCLUSIVE

    if evidence.denominator is missing or evidence.denominator == 0:
        return INCONCLUSIVE

    if evidence.sampleCount < policy.minimumSample:
        return INCONCLUSIVE

    if evidence.confidenceRequirement is not satisfied:
        return INCONCLUSIVE

    return PASS
~~~

Đây là pseudocode minh họa. Một hard safety event đã được xác minh bằng nguồn hợp lệ có thể tạo FAIL ngay cả khi sample thống kê chưa đạt minimum; ngược lại, một tỷ lệ tính từ mẫu quá nhỏ không nên tự động trở thành kết luận thống kê. Hệ thống thực tế cần xử lý kiểu dữ liệu, đơn vị đo, timestamp, counter reset, missing series, aggregation window và nguồn dữ liệu cụ thể.

Hàm tổng hợp:

~~~text
function aggregateRequiredGates(results):
    if any required gate == FAIL:
        return FAIL

    if any required gate in [UNKNOWN, STALE, INCONCLUSIVE]:
        return HOLD

    if every required gate in [PASS, approved NOT_APPLICABLE]:
        return PASS

    return HOLD
~~~

Không để giá trị null, NaN hoặc query error bị ép về 0 trước khi đánh giá. Nếu query engine trả lỗi hoặc không có series, phải giữ nguyên thông tin về missing data.

## 17. Theo dõi gate trong pipeline và Kubernetes

Một release pipeline có thể chia các bước:

1. Validate artifact và policy.
2. Deploy Candidate vào scope nhỏ.
3. Đợi startup/readiness và workload stabilization.
4. Kiểm tra evidence pipeline đang hoạt động.
5. Thu thập metrics trong observation window.
6. Đánh giá data quality.
7. Đánh giá outcome/guardrail.
8. Promotion, hold, pause hoặc rollback.
9. Lưu kết quả và audit record.

Ví dụ lệnh quan sát:

~~~bash
kubectl rollout status deployment/catalog-api -n production
kubectl get deployment catalog-api -n production
kubectl get pods -n production -l app=catalog-api
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Các lệnh này chỉ xác minh trạng thái Kubernetes. Chúng không chứng minh metrics pipeline, external LB, business metric hoặc data compatibility đã đạt. Cần kết hợp nguồn evidence theo contract.

Trong GitOps, desired state có thể tiếp tục áp dụng cấu hình Candidate nếu pipeline chỉ đổi status ở nơi khác. Khi pause/rollback, cần cập nhật nguồn điều khiển hoặc cơ chế promotion để tránh controller tự đưa release trở lại.

## 18. Quan sát và cảnh báo chất lượng dữ liệu

Dashboard nên hiển thị riêng trạng thái dữ liệu và trạng thái release.

| Nhóm | Metric/Signal |
|---|---|
| Source health | Scrape success, exporter up, collector queue/drop |
| Freshness | Age of latest sample/event theo source và scope |
| Completeness | Expected targets/scopes so với observed |
| Sampling | Sample rate, dropped spans/logs và error sampling |
| Schema | Missing labels, unknown metric version |
| Query health | Query error, timeout, no data và evaluation duration |
| Gate result | PASS/FAIL/UNKNOWN/STALE/INCONCLUSIVE |
| Decision | Hold, pause, reduce exposure, rollback hoặc resume |
| Audit | Release ID, policy revision, evidence window và actor |

Cảnh báo cần phân biệt “giá trị metric vượt ngưỡng” với “không thể tính metric”. Nếu alert chỉ kiểm tra error rate lớn hơn threshold, khi series biến mất có thể không phát cảnh báo. Cần có alert riêng cho no data, scrape failure và stale series.

Tránh coi metric no-data là healthy bằng cách dùng giá trị mặc định 0 trong dashboard hoặc alert expression. Nếu cần hiển thị 0 cho mục đích trực quan, phải giữ một signal riêng cho tình trạng thiếu dữ liệu và không dùng giá trị thay thế đó cho promotion gate.

## 19. Runbook xử lý gate khi dữ liệu không đủ

**Bước 1 – Xác định gate bị thiếu**

- Ghi gate ID, release ID, region, route và observation window.
- Xác định kết quả là UNKNOWN, STALE hay INCONCLUSIVE.
- Kiểm tra đây là gate Critical, SLO hay business outcome.

**Bước 2 – Kiểm tra nguồn evidence**

- Xác minh scrape target, exporter, collector và query engine.
- Kiểm tra ingestion lag, dropped samples và clock skew.
- Kiểm tra labels/schema có đổi theo release không.
- Kiểm tra scope bắt buộc có bị thiếu không.

**Bước 3 – Giữ trạng thái rollout**

- Không promotion khi gate bắt buộc chưa PASS.
- Pause wave hoặc giữ Candidate ở exposure hiện tại theo policy.
- Không tự chuyển missing metric thành 0.
- Không tự giảm scope hoặc mẫu số để làm coverage đạt.

**Bước 4 – Đánh giá safety còn lại**

- Kiểm tra hard safety signals độc lập.
- Kiểm tra health, error logs, synthetic transaction và business invariant.
- Xác định exposure hiện tại và blast radius.
- Nếu có hard failure đã xác nhận, dừng/rollback theo incident policy.
- Nếu không có hard failure nhưng không đủ bằng chứng, giữ hold và escalation.

**Bước 5 – Khôi phục và xác minh dữ liệu**

- Khôi phục collector/query/label pipeline.
- Xác nhận dữ liệu mới đến đúng release, scope và timestamp.
- Kiểm tra completeness, freshness, denominator và sample size.
- Đánh giá lại toàn bộ observation window theo policy; không trộn sample cũ và mới nếu semantics khác nhau.

**Bước 6 – Quyết định**

- Resume khi evidence gate và outcome gate đều PASS.
- Tiếp tục hold nếu chưa đủ sample nhưng còn trong maximum hold window.
- Escalate khi quá hạn hoặc nguồn không thể khôi phục.
- Rollback/reduce exposure nếu policy hoặc risk assessment yêu cầu.
- Ghi rõ người ra quyết định và lý do.

## 20. Bài thực hành: mô phỏng dữ liệu metrics bị mất trong Canary

Thực hiện trong lab hoặc staging với Stable và Candidate. Dùng traffic tổng hợp; không tắt telemetry production hoặc tạo sự cố trên dịch vụ thật.

**Bước 1 – Thiết lập policy**

- Chọn một release và hai cohort Control/Candidate.
- Định nghĩa error rate, p95 latency và business invariant.
- Đặt freshness limit, coverage, minimum sample và maximum hold.
- Phân loại gate Critical và Availability.

**Bước 2 – Chạy Canary bình thường**

- Mở Candidate ở tỷ lệ nhỏ.
- Thu thập metrics theo release ID.
- Xác nhận data quality gate PASS.
- Xác nhận outcome gate đánh giá đúng mẫu và threshold.

**Bước 3 – Mô phỏng missing data**

- Ngừng gửi một metric từ Candidate trong lab.
- Làm một region không có sample.
- Giữ dashboard hiển thị dữ liệu cuối cùng để kiểm tra stale detection.
- Xác nhận gate trả UNKNOWN hoặc STALE, không trả PASS.

**Bước 4 – Mô phỏng low sample**

- Giảm traffic Candidate xuống dưới minimum sample.
- Xác nhận error rate 0% không được coi là đủ bằng chứng.
- Xác nhận trạng thái INCONCLUSIVE và maximum hold được áp dụng.

**Bước 5 – Mô phỏng hard failure**

- Tạo error rate vượt hard threshold bằng lỗi giả lập.
- Xác nhận gate FAIL dù các metric khác đang PASS.
- Kiểm tra hành động stop/rollback theo policy.

**Bước 6 – Khôi phục evidence**

- Khôi phục collector và metric labels.
- Xác minh freshness, coverage và denominator.
- Chạy lại observation window theo đúng policy.
- Chỉ resume khi gate bắt buộc PASS.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Release | Release ID, Candidate exposure và wave |
| Gate | Gate ID, tier và policy revision |
| Evidence source | Nguồn, owner và query/version |
| Freshness | Sample timestamp, age và limit |
| Completeness | Scope bắt buộc, scope quan sát và coverage |
| Sample | Denominator, sample count và minimum |
| Data quality | Missing, stale, sampling, schema hoặc clock skew |
| Outcome | PASS / FAIL / UNKNOWN / STALE / INCONCLUSIVE |
| Decision | Hold / Pause / Reduce exposure / Rollback / Resume |
| Recovery | Nguồn đã phục hồi và cửa sổ dữ liệu mới |
| Kết luận | Pass / Fail / Inconclusive và rủi ro còn lại |

## 21. Tiêu chí hoàn thành

Một quality gate xử lý dữ liệu không đủ đúng cách khi nhóm vận hành chứng minh được:

- PASS, FAIL, UNKNOWN, STALE, INCONCLUSIVE và NOT_APPLICABLE có định nghĩa riêng.
- Mọi gate bắt buộc có evidence contract, owner, scope và policy revision.
- Freshness, completeness, timestamp và schema được kiểm tra trước khi đánh giá outcome.
- Missing, null, NaN, no series và denominator bằng 0 không bị ép thành giá trị an toàn.
- Minimum sample, observation window và coverage được xác định trước.
- Sampling và SRM được xem xét khi đánh giá Canary.
- Data quality gate chạy trước outcome gate.
- Gate tổng hợp không cho phép UNKNOWN/STALE/INCONCLUSIVE biến thành PASS.
- Thiếu bằng chứng chặn promotion; hành động hold/pause/reduce exposure/rollback được chọn theo tier rủi ro.
- Nguồn dự phòng chỉ được dùng khi policy xác định tính tương đương và cách xử lý xung đột.
- Có maximum hold window, escalation và audit record.
- Chỉ resume khi evidence mới, hợp lệ và các outcome gate bắt buộc đạt.

Quality gate không được kết luận an toàn chỉ vì chưa nhìn thấy lỗi. Dữ liệu phải đúng phạm vi, đủ mới, đủ đầy đủ và có mẫu số phù hợp trước khi dùng để đánh giá release. Khi thiếu bằng chứng, hệ thống cần giữ lại quyền promotion và chọn hành động theo mức rủi ro; khi có bằng chứng vi phạm rõ ràng, cần dừng hoặc rollback theo policy. Cách phân biệt này giúp rollout tránh cả hai sai lầm: mở rộng khi không biết tình trạng thực tế và rollback mù quáng chỉ vì một nguồn telemetry tạm thời gặp sự cố.
