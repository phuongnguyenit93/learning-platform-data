# Tránh tự động quay lui liên tục khi chỉ báo dao động

## 1. Vấn đề: rollout bị flapping giữa triển khai và rollback

Một quality gate tự động thường đọc metric rồi quyết định tiếp tục rollout, giữ nguyên trạng thái hoặc rollback. Nếu quyết định chỉ dựa trên một lần đo hoặc một ngưỡng duy nhất, hệ thống có thể liên tục đổi hướng khi metric dao động quanh ngưỡng.

Ví dụ p95 latency của Canary lần lượt là 298 ms, 305 ms, 297 ms, 309 ms trong khi ngưỡng rollback là 300 ms. Nếu mỗi lần vượt ngưỡng đều kích hoạt rollback ngay, rollout có thể bị hủy bởi một spike ngắn. Sau rollback, traffic và cache thay đổi khiến metric phục hồi; pipeline lại tự thử cùng candidate và gặp đúng dao động đó.

Hiện tượng này thường gọi là **flapping**. Nó làm giảm độ tin cậy của automation, tạo thêm tải do restart/cutover, làm mất thời gian điều tra và có thể khiến người vận hành bỏ qua cảnh báo vì hệ thống báo động quá thường xuyên.

Mục tiêu của quality gate là phân biệt tín hiệu xấu có ý nghĩa với nhiễu đo lường, đồng thời phản ứng ngay khi có rủi ro nghiêm trọng. Cần có khoảng ổn định, nhiều mức quyết định, đủ mẫu, nhiều tín hiệu độc lập và giới hạn số hành động tự động.

## 2. Hiểu nhiễu, false positive và hysteresis

### 2.1. Nguồn gây dao động

Metric có thể dao động dù bản phát hành không có regression thực sự:

- Request volume thấp khiến một vài request chậm làm p95/p99 thay đổi lớn.
- Traffic mix thay đổi giữa các cửa sổ: route nặng, tenant lớn hoặc cache miss tăng.
- Scrape interval, scrape gap, counter reset hoặc telemetry đến trễ.
- Warm-up sau khi Pod khởi động: cache lạnh, JIT, connection pool hoặc DNS chưa ổn định.
- Autoscaling và rebalance làm traffic phân bố lại.
- Background job, batch, GC pause hoặc noisy neighbor tạo spike ngắn.
- Canary và Stable nhận population khác nhau.
- Metric được tổng hợp từ các instance với bucket hoặc label không nhất quán.

Một lần vượt ngưỡng không tự chứng minh candidate gây ra lỗi. Nhưng nhiều lần đo tốt cũng không đủ chứng minh an toàn nếu sample quá nhỏ hoặc metric thiếu.

### 2.2. False positive và false negative

- **False positive:** gate kết luận release xấu và rollback dù biến động chỉ là nhiễu hoặc sự kiện không liên quan.
- **False negative:** gate bỏ qua regression thật vì cửa sổ quá dài, ngưỡng quá lỏng, sample không đại diện hoặc metric không đo đúng tác động.

Giảm flapping không có nghĩa là trì hoãn mọi rollback. Mục tiêu là chọn phản ứng tương xứng với mức độ và độ chắc chắn của bằng chứng.

### 2.3. Hysteresis là gì?

Hysteresis dùng ngưỡng hoặc điều kiện khác nhau cho hai chiều chuyển trạng thái. Ví dụ:

- Chỉ promotion khi p95 dưới 300 ms trong các cửa sổ quan sát liên tiếp.
- Chỉ abort khi p95 vượt 450 ms trong nhiều lần đo liên tiếp.
- Vùng giữa 300–450 ms dẫn tới HOLD để tiếp tục quan sát.

Nếu dùng một ngưỡng 300 ms cho cả promotion và rollback, metric dao động quanh 300 ms có thể khiến gate đổi trạng thái liên tục. Vùng HOLD tạo khoảng đệm để hệ thống không phản ứng quá mức với biến động nhỏ.

~~~mermaid
flowchart TD
    M[Đọc metric và kiểm tra sample] --> C{Có lỗi nghiêm trọng?}
    C -->|Có| A[ABORT ngay]
    C -->|Không| H{Đủ mẫu và telemetry mới?}
    H -->|Không| W[HOLD, chờ dữ liệu]
    H -->|Có| G{Đạt ngưỡng promotion?}
    G -->|Có, liên tiếp đủ lần| P[PASS / tăng rollout]
    G -->|Chưa| F{Vượt ngưỡng abort đủ bền?}
    F -->|Có| A
    F -->|Không| W
    W --> M
~~~

## 3. Thiết kế ba vùng PASS, HOLD và ABORT

### 3.1. Không ép mọi tín hiệu thành true/false

Quality gate nên có ít nhất ba kết quả:

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| **PASS** | Đủ mẫu, telemetry hợp lệ và chỉ báo nằm trong vùng chấp nhận | Cho phép bước rollout tiếp theo |
| **HOLD** | Chưa đủ bằng chứng hoặc chỉ báo đang dao động trong vùng không rõ ràng | Giữ traffic/replica ở mức hiện tại, tiếp tục đo hoặc điều tra |
| **ABORT** | Có bằng chứng regression nghiêm trọng hoặc vi phạm điều kiện an toàn | Dừng promotion và kích hoạt rollback/mitigation theo runbook |

HOLD không phải thất bại. Nó là quyết định đúng khi traffic chưa đủ, metric stale, canary đang warm-up hoặc kết quả nằm giữa ngưỡng promotion và abort.

### 3.2. Ví dụ vùng ngưỡng latency

Giả sử SLO và baseline của một API cho phép thiết kế gate minh họa:

| p95 Canary | Diễn giải | Quyết định |
| --- | --- | --- |
| Dưới hoặc bằng 350 ms | Trong vùng tốt | Có thể PASS nếu đủ sample và các gate khác đạt |
| Trên 350 ms đến dưới 500 ms | Vùng dao động/chưa rõ | HOLD, giữ nguyên traffic |
| Từ 500 ms trở lên trong điều kiện sustained | Regression đáng kể | ABORT nếu đủ sample và đã loại trừ lỗi đo |

Các ngưỡng cần được lấy từ SLO, baseline theo route và business impact. Không dùng 350/500 ms làm chuẩn chung cho mọi dịch vụ.

### 3.3. Kết hợp ngưỡng tuyệt đối và regression so với Stable

Một candidate có thể vi phạm SLO tuyệt đối dù Stable cũng đang chậm. Ngược lại, candidate có thể chậm hơn Stable đáng kể nhưng vẫn nằm dưới SLO.

Nên kiểm tra cả:

- **Absolute threshold:** candidate có còn đáp ứng SLO hay không.
- **Relative regression:** candidate có tệ hơn Stable cùng population bao nhiêu phần trăm.
- **Business invariant:** có dữ liệu sai, giao dịch trùng hoặc lỗi nghiệp vụ không.

Ví dụ: p95 Canary phải dưới 400 ms và không cao hơn p95 Stable quá 15%. Nếu Stable cũng vượt SLO, không nên tự động coi Canary đạt chỉ vì chênh lệch nhỏ; cần HOLD hoặc áp dụng incident policy.

## 4. Dùng cửa sổ ổn định, số lần vi phạm và cooldown

Khi tăng Canary từ 1% lên 5%, hệ thống cần thời gian để traffic, cache, connection pool, autoscaling và telemetry ổn định. Khoảng quan sát này gọi là stabilization window. Thời gian cần dựa trên warm-up, chu kỳ scrape, độ trễ telemetry, sample size và chu kỳ nghiệp vụ. Sau 5 phút nhưng chỉ có 12 request, p99 vẫn có thể không đáng tin.

Thay vì abort ngay khi một lần đo vượt ngưỡng, có thể yêu cầu điều kiện xuất hiện trong N lần liên tiếp hoặc K trên M lần gần nhất. Ví dụ: đánh giá mỗi phút; abort khi p95 vượt ngưỡng nghiêm trọng trong 3 lần liên tiếp hoặc ít nhất 4 trong 5 lần; promotion yêu cầu 3 lần liên tiếp đạt vùng PASS. Đây là tham số minh họa; metric có autocorrelation mạnh nên các cửa sổ liên tiếp không phải quan sát độc lập.

Dùng cửa sổ ngắn để phát hiện spike và cửa sổ dài để xác nhận regression kéo dài. Với lỗi không khẩn cấp, có thể yêu cầu cả hai cùng vượt ngưỡng mới rollback tự động. Critical invariant hoặc lỗi an toàn có thể bỏ qua debounce và abort ngay.

Sau HOLD, promotion hoặc rollback, không chạy lại cùng một quyết định ở mỗi lần poll. Đợi telemetry/traffic ổn định, ghi release ID và action ID. Không tự động triển khai lại cùng artifact sau rollback nếu chưa có điều tra/phê duyệt. Cooldown ngăn action lặp do controller retry, nhưng không được bỏ qua critical alert.

## 5. Đủ sample và kiểm tra chất lượng telemetry

Với p99, khoảng 1% mẫu nằm phía trên percentile. Nếu Canary chỉ nhận vài chục request, p99 thay đổi mạnh theo từng request. Trước khi gate quyết định, kiểm tra request count theo route/cohort, hiển thị count cạnh p95/p99, xác nhận traffic đại diện và đợi đủ sample. Nếu chưa đủ, trả HOLD thay vì PASS hay ABORT chỉ từ percentile nhiễu.

Telemetry không hợp lệ khi metric không có sample mới, scrape bị lỗi ở một phần Pod, counter reset, series biến mất, histogram bucket không đồng nhất giữa version, label version/route/region bị thiếu, hoặc query trả NaN/Inf/empty vector. Thiếu dữ liệu không phải latency bằng 0 hay error rate bằng 0; gate phải trả HOLD/INCONCLUSIVE và báo telemetry health.

Stable và Canary cần được so sánh trên cùng route/method, region, tenant tier, payload class, cache hit/miss, bucket boundaries và cửa sổ có traffic mix gần tương đương. Không lấy trung bình p95/p99 của từng Pod; hãy gộp histogram bucket tương thích rồi mới tính quantile. Phân tích riêng route/version/region để tránh route traffic lớn che khuất route ít dùng nhưng quan trọng.

## 6. Dùng nhiều tín hiệu thay vì một metric đơn lẻ

| Nhóm | Chỉ báo | Điều cần phát hiện |
| --- | --- | --- |
| Latency | p50, p95, p99, tỷ lệ vượt threshold | Regression hiệu năng và tail latency |
| Reliability | 5xx, timeout, retry, connection error | Request thất bại |
| Saturation | CPU, memory, throttling, pool usage, queue lag | Candidate hoặc dependency sắp quá tải |
| Business | Payment success, order completion, duplicate, invariant | Tác động nghiệp vụ |
| Health | Readiness, restart, crash loop, unavailable replica | Instance không thể phục vụ |
| Telemetry | Sample count, scrape success, metric freshness | Bằng chứng có đáng tin không |

Không dùng weighted score để cho latency tốt bù cho double charge hoặc dữ liệu sai. Tách hard safety gates (data corruption, security exposure, duplicate payment, authorization bypass), performance/reliability gates (latency, error rate, saturation, retry) và evidence gates (sample size, telemetry freshness, population comparability). Hard safety gate có thể ABORT ngay; performance gate dùng hysteresis; evidence thiếu thì HOLD.

Đánh giá regression so với Stable nhưng không quên SLO: candidate không vượt absolute SLO, không regression quá mức cho phép, error budget burn rate không tăng nguy hiểm và business KPI không suy giảm ngoài ngưỡng. Khi toàn hệ thống đang có incident, gate có thể HOLD promotion. Không tự động rollback candidate nếu sự cố đến từ dependency chung và candidate không làm tình hình xấu hơn; cần policy rõ.

## 7. State machine chống flapping

| Trạng thái | Mục đích | Hành động được phép |
| --- | --- | --- |
| PRECHECK | Xác minh artifact, config, telemetry và rollback target | Chưa chuyển traffic |
| WARMUP | Candidate vừa nhận traffic | Chờ khởi tạo và warm-up |
| OBSERVE | Thu sample và đánh giá gate | Giữ nguyên traffic |
| PASS | Đủ điều kiện tiếp tục | Tăng một bước traffic |
| HOLD | Thiếu mẫu hoặc metric nằm vùng không rõ | Không tăng/giảm traffic tự động |
| ABORT | Có regression đủ nghiêm trọng | Dừng promotion |
| ROLLBACK | Thực hiện hành động quay về stable | Một rollback action cho một release attempt |
| COOLDOWN | Chờ hệ thống ổn định sau action | Không tự thử lại cùng artifact |
| MANUAL_REVIEW | Cần người vận hành quyết định | Chờ xác nhận/điều tra |
| COMPLETE | Rollout hoàn tất | Theo dõi sau release |

~~~mermaid
stateDiagram-v2
    [*] --> PRECHECK
    PRECHECK --> WARMUP: precheck pass
    PRECHECK --> HOLD: telemetry/config chưa sẵn sàng
    WARMUP --> OBSERVE: warm-up complete
    OBSERVE --> PASS: đủ mẫu và gate đạt liên tiếp
    OBSERVE --> HOLD: thiếu mẫu hoặc vùng không rõ
    OBSERVE --> ABORT: sustained regression
    OBSERVE --> ABORT: critical safety violation
    HOLD --> OBSERVE: có dữ liệu mới hợp lệ
    PASS --> WARMUP: tăng traffic một bước
    PASS --> COMPLETE: đạt full rollout
    ABORT --> ROLLBACK: policy cho phép
    ABORT --> MANUAL_REVIEW: nguyên nhân chưa rõ
    ROLLBACK --> COOLDOWN: action hoàn tất
    COOLDOWN --> MANUAL_REVIEW: cần điều tra trước retry
    MANUAL_REVIEW --> PRECHECK: tạo release attempt mới đã duyệt
    COMPLETE --> [*]
~~~

Controller cần lưu release ID, artifact digest, rollout attempt ID, trạng thái và thời điểm vào trạng thái, số lần PASS/vi phạm liên tiếp, sample count, query result, telemetry freshness, action ID và lý do quyết định. Khi controller restart, đọc state đã lưu; không reset failure counter hoặc tự khởi tạo rollout mới.

Rollback có thể gồm chuyển traffic, scale candidate, cập nhật stable revision và ghi event. Dùng action ID duy nhất theo release attempt; kiểm tra action đã hoàn tất hay đang chạy trước khi retry. Một release attempt chỉ được tự động rollback một lần; sau đó chuyển COOLDOWN/MANUAL_REVIEW.

## 8. Thiết kế ngưỡng và ví dụ policy

Giả sử API orders có SLO p95 dưới 400 ms và error rate dưới 1%. Policy minh họa:

| Điều kiện | PASS | HOLD | ABORT |
| --- | --- | --- | --- |
| Request count trong 5 phút | Ít nhất 1.000 | Dưới 1.000 | Không dùng count thấp làm ABORT |
| p95 latency | ≤ 350 ms | >350 và <500 ms | ≥500 ms trong 3/5 lần đo |
| 5xx rate | ≤0,5% | >0,5 và <2% | ≥2% trong 2 cửa sổ liên tiếp |
| Relative p95 regression | ≤10% so với Stable | >10 và <30% | ≥30% và sustained |
| Business invariant | Không vi phạm | Telemetry chưa đủ | Vi phạm nghiêm trọng: abort ngay |
| Telemetry freshness | Dữ liệu mới, đủ series | Stale/missing | Không tự ABORT chỉ vì no-data; alert telemetry |

Các giá trị là ví dụ để minh họa cách tạo vùng ngưỡng. SLO, traffic, mức độ quan trọng và baseline thực tế phải quyết định con số cuối cùng.

~~~yaml
qualityGate:
  evaluationInterval: 1m
  stabilizationWindow: 5m
  minimumSamples:
    requests: 1000
  promotion:
    consecutivePasses: 3
    p95MaxMs: 350
    errorRateMax: 0.005
    relativeP95RegressionMax: 0.10
  hold:
    p95BelowAbortMs: 500
    onInsufficientSamples: true
    onStaleTelemetry: true
  abort:
    p95MinMs: 500
    requiredBreaches: 3
    evaluationCount: 5
    errorRateMin: 0.02
    consecutiveErrorWindows: 2
    immediateOn:
      - data_integrity_violation
      - security_exposure
      - duplicate_payment
  rollback:
    maxAutomaticActionsPerAttempt: 1
    cooldown: 15m
    requireNewAttemptForRetry: true
~~~

Đây là policy minh họa, không phải schema Kubernetes chuẩn. Controller cần validate kiểu dữ liệu, so sánh ngưỡng và lưu trạng thái theo release attempt. Không dùng nguyên xi các con số nếu chưa có SLO và baseline.

Nếu evaluation interval là 1 phút và abort cần 3 lần vi phạm trong 5 lần đánh giá, thời gian phản ứng thường cần vài phút, cộng thời gian query/telemetry delay và thực hiện rollback. Với lỗi nghiêm trọng, không chờ đủ cửa sổ; dùng critical override để dừng traffic hoặc disable feature ngay.

## 9. PromQL hỗ trợ quality gate

### 9.1. p95 theo version và route

~~~promql
histogram_quantile(
  0.95,
  sum by (le, version, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Đảm bảo histogram bucket tương thích giữa các Pod và version. Không lấy trung bình p95 từng Pod.

### 9.2. Sample count

~~~promql
sum by (version, route) (
  increase(http_request_duration_seconds_count[5m])
)
~~~

Gate phải kiểm tra count trước khi diễn giải percentile. Nếu query không trả series, phân biệt no traffic với scrape failure và telemetry missing.

### 9.3. Error rate

~~~promql
sum by (version, route) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (version, route) (
  rate(http_requests_total[5m])
)
~~~

Metric label cần khớp instrumentation. Xử lý trường hợp mẫu số bằng 0/series rỗng như INCONCLUSIVE, không biến thành error rate bằng 0.

### 9.4. Relative regression và telemetry freshness

Có thể lấy p95 theo version rồi so candidate với stable trong cùng route/region. Cần xử lý khi stable value bằng 0 hoặc thiếu series; không chia trực tiếp mà không kiểm tra. Nếu traffic mix khác nhau, relative comparison có thể gây kết luận sai. Theo dõi thời điểm sample mới nhất và scrape health; metric cũ không được coi là kết quả hiện tại.

## 10. Áp dụng theo Recreate, Rolling Update, Blue-Green và Canary

### 10.1. Recreate

Recreate có thời gian không có phiên bản phục vụ hoặc giảm capacity trong lúc thay Pod. Nếu gate dao động và liên tục rollback/recreate, downtime và cache warm-up có thể lặp lại.

Precheck schema, readiness và rollback artifact trước khi dừng phiên bản cũ. Dùng startup/warm-up gate trước khi mở request. Không tự động bắt đầu lại Recreate sau rollback chỉ vì metric phục hồi; giới hạn một attempt và yêu cầu review trước lần thử tiếp theo.

### 10.2. Rolling Update

Readiness và Deployment controller có thể giữ Pod cũ nếu Pod mới chưa Ready. Quality gate cần phân biệt Pod readiness với chất lượng nghiệp vụ. Theo dõi error/latency theo version, giữ maxUnavailable/maxSurge phù hợp capacity, dùng stabilization và consecutive failure cho promotion/abort. Không để liveness/readiness flap khiến Pod liên tục restart.

### 10.3. Blue-Green

Blue-Green có bước chuyển route; rollback cũng là một lần chuyển route. Nếu threshold dao động quanh điểm cutover, route có thể liên tục đổi qua lại giữa hai môi trường. Chỉ cutover sau warm-up và synthetic test; dùng vùng ngưỡng khác nhau cho cutover và rollback; giữ Blue đủ capacity trong rollback window; sau rollback khóa auto-cutover của cùng attempt và yêu cầu điều tra.

### 10.4. Canary

Canary thường có nhiều bước tăng traffic. Mỗi bước cần stabilization window và sample gate riêng. Không tăng tỷ lệ khi sample chưa đủ; giữ nguyên weight khi HOLD; abort khi regression sustained hoặc có critical violation; không tự quay lại cùng candidate sau rollback nếu chưa tạo attempt mới; so sánh cùng route/region/workload và cùng histogram schema.

## 11. Argo Rollouts và Kubernetes progressive delivery

### 11.1. AnalysisTemplate

Argo Rollouts có AnalysisTemplate/AnalysisRun để đánh giá metric trong quá trình rollout. Có thể cấu hình chu kỳ, số lần chạy, điều kiện thành công/thất bại và giới hạn lỗi liên tiếp.

Ví dụ minh họa:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: orders-canary-gate
  namespace: prod
spec:
  metrics:
    - name: canary-error-rate
      interval: 1m
      count: 5
      successCondition: result[0] < 0.005
      failureCondition: result[0] >= 0.02
      failureLimit: 2
      consecutiveErrorLimit: 2
      provider:
        prometheus:
          address: http://prometheus.monitoring.svc:9090
          query: |
            sum(rate(http_requests_total{
              version="canary",
              status=~"5.."
            }[5m]))
            /
            sum(rate(http_requests_total{
              version="canary"
            }[5m]))
~~~

Ví dụ cần điều chỉnh theo phiên bản Argo Rollouts và metric thật. Phải kiểm tra hành vi của failureLimit, consecutiveErrorLimit, count và kết quả no-data trong phiên bản đang dùng. Một AnalysisTemplate không tự thay thế toàn bộ hysteresis policy: sample count, stabilization sau traffic step, critical override, cooldown và giới hạn retry có thể cần thêm metric hoặc controller logic.

### 11.2. Không nhầm Analysis inconclusive với success

Nếu Prometheus trả empty vector hoặc metric stale, query có thể không đánh giá được. Cấu hình điều kiện để kết quả này thành Inconclusive/Hold theo policy; không để empty vector bị ép thành 0 và được coi là PASS.

### 11.3. Abort không nhất thiết là rollback database

Argo Rollouts có thể abort rollout và đưa traffic về stable theo cấu hình strategy. Điều đó không tự hoàn tác schema migration, message đã phát hoặc side effect bên ngoài. Runbook phải xác định riêng ứng dụng, route, feature flag và dữ liệu.

## 12. Critical override: trường hợp không chờ stabilization

Hysteresis phù hợp với metric hiệu năng nhiễu, không được làm chậm phản ứng với lỗi an toàn nghiêm trọng:

- Phát hiện mất hoặc hỏng dữ liệu.
- Payment bị charge trùng hoặc sai số tiền.
- Authorization bypass hoặc lộ dữ liệu giữa tenant.
- Ghi sai invariant không thể tự sửa.
- Candidate gây crash loop toàn bộ replica hoặc không còn khả năng phục vụ.
- Lỗi làm vượt giới hạn an toàn/hợp đồng pháp lý.

Trong các trường hợp này, gate phải có đường ABORT ngay, đồng thời ghi bằng chứng và thực hiện mitigation phù hợp. Không chờ 3/5 cửa sổ.

Critical override cần tránh false trigger từ metric không đáng tin. Ví dụ duplicate payment nên dựa trên event/ledger có xác nhận, không chỉ một log message có thể bị phát lặp. Xác định nguồn dữ liệu có thẩm quyền và điều kiện kích hoạt cụ thể.

## 13. Rollback có thể tạo thêm rủi ro

Rollback không phải hành động miễn phí:

- Chuyển traffic về stable có thể tạo burst.
- Pod stable có thể chưa đủ capacity.
- Cache và connection pool phải warm lại.
- Message/queue đang xử lý có thể tiếp tục tạo side effect.
- Database schema mới có thể không tương thích với code cũ.
- Region khác có thể đã nhận dữ liệu do candidate ghi.

Trước khi auto rollback, xác minh stable còn capacity, artifact/config stable còn khả dụng, schema và dữ liệu tương thích với stable, không có migration phá hủy đang chạy và rollback action có thể thực hiện idempotently.

Nếu rollback ứng dụng không an toàn, có thể cần tắt feature flag, cô lập route, pause consumer hoặc roll forward. Không tự động chạy down migration phá hủy chỉ vì quality gate báo fail.

## 14. Runbook xử lý gate dao động

### Bước 1 – Giữ nguyên rollout

1. Đưa rollout về trạng thái HOLD.
2. Giữ nguyên traffic weight và không promotion thêm.
3. Xác nhận chưa có rollback action đang chạy.
4. Ghi release ID, version, region và thời điểm metric dao động.

### Bước 2 – Kiểm tra bằng chứng

1. Kiểm tra sample count, metric freshness và scrape health.
2. So p50/p95/p99, error/timeout và throughput.
3. Phân đoạn theo route, region, tenant tier và version.
4. Kiểm tra traffic mix, warm-up, autoscaling và dependency.
5. Xác minh histogram bucket và cách aggregation.

### Bước 3 – Chọn quyết định

- PASS nếu đủ mẫu, đạt vùng tốt liên tiếp và mọi hard gate đạt.
- HOLD nếu vùng metric chưa rõ, sample thiếu hoặc telemetry không đáng tin.
- ABORT nếu regression sustained hoặc critical override kích hoạt.

### Bước 4 – Nếu rollback

1. Thực hiện đúng một rollback action cho release attempt.
2. Xác nhận route/feature flag đã về trạng thái stable.
3. Theo dõi stable capacity, cache warm-up và business KPI.
4. Đối soát dữ liệu/side effect do candidate tạo.
5. Chuyển COOLDOWN rồi MANUAL_REVIEW; không tự retry cùng artifact.

### Bước 5 – Kết thúc điều tra

1. Xác định nguyên nhân là regression, traffic shift hay telemetry noise.
2. Điều chỉnh instrumentation hoặc gate nếu cần.
3. Tạo release attempt mới với revision/approval rõ ràng.
4. Ghi decision log và bài học sau rollout.

## 15. Bài thực hành: ngăn rollback loop khi p95 dao động

**Bối cảnh:** orders API triển khai Canary v2. p95 dao động quanh ngưỡng promotion; một số cửa sổ thiếu request. Hệ thống tự động rollback ngay khi p95 vượt ngưỡng và tự triển khai lại sau khi metric phục hồi.

### Phần A – Tái hiện flapping

1. Tạo chuỗi metric p95 dao động quanh ngưỡng.
2. Mô phỏng controller rollback ở một lần vượt ngưỡng.
3. Cho metric phục hồi sau rollback.
4. Quan sát pipeline tự thử lại cùng artifact.
5. Ghi số lần cutover/rollback và tác động lên availability.

**Kết quả cần ghi:** timeline flapping và nguyên nhân.

### Phần B – Thêm hysteresis và HOLD

1. Tạo ngưỡng promotion và abort khác nhau.
2. Thêm vùng HOLD giữa hai ngưỡng.
3. Thêm stabilization window sau mỗi lần tăng traffic.
4. Yêu cầu đủ sample và telemetry mới.
5. Yêu cầu nhiều lần PASS liên tiếp trước promotion và nhiều lần vi phạm trước abort.

**Kết quả cần ghi:** policy threshold, sample rule và decision timeline.

### Phần C – Giới hạn hành động tự động

1. Lưu trạng thái theo release attempt.
2. Thêm action ID để rollback idempotent.
3. Giới hạn một rollback tự động cho mỗi attempt.
4. Thêm cooldown và yêu cầu attempt mới được phê duyệt.
5. Mô phỏng controller restart để xác minh state không bị reset.

**Kết quả cần ghi:** state transition log và số action trùng.

### Phần D – Kiểm tra critical override

1. Mô phỏng spike latency ngắn và xác nhận HOLD thay vì rollback ngay.
2. Mô phỏng payment duplicate hoặc data invariant violation.
3. Xác nhận critical override ABORT ngay, không chờ stabilization.
4. Kiểm tra stable capacity và rollback compatibility.
5. Đánh giá lại guardrail bằng sample và business evidence.

**Tiêu chí hoàn thành:** người học phân biệt được nhiễu với regression sustained; thiết kế PASS/HOLD/ABORT có hysteresis; kiểm soát sample và telemetry; ngăn rollback action lặp; và vẫn phản ứng ngay với lỗi an toàn nghiêm trọng.

## 16. Checklist chống rollback liên tục

### Ngưỡng và bằng chứng

- [ ] Có ngưỡng promotion và abort riêng, cùng vùng HOLD.
- [ ] Có absolute SLO và relative comparison với Stable.
- [ ] Có sample count tối thiểu theo route/cohort.
- [ ] Telemetry stale, missing hoặc no-data không được coi là PASS.
- [ ] Histogram được gộp đúng và bucket tương thích.
- [ ] Stable/Canary được so sánh trên population tương đương.

### Thời gian và hysteresis

- [ ] Có stabilization window sau mỗi traffic step.
- [ ] Có consecutive pass/failure hoặc K-of-M evaluation.
- [ ] Có cửa sổ ngắn và dài cho metric phù hợp.
- [ ] Có cooldown sau HOLD/rollback và không bỏ qua critical alert.
- [ ] Thời gian phản ứng phù hợp mức độ rủi ro.

### State và action

- [ ] State machine có PRECHECK/WARMUP/OBSERVE/PASS/HOLD/ABORT/ROLLBACK.
- [ ] State được persist theo release attempt.
- [ ] Rollback action có ID và idempotency.
- [ ] Có giới hạn số rollback tự động cho mỗi attempt.
- [ ] Không tự triển khai lại cùng artifact sau rollback.
- [ ] Có MANUAL_REVIEW và decision log.

### Safety và recovery

- [ ] Có critical override cho data/security/payment/invariant.
- [ ] Stable đủ capacity nhận traffic khi rollback.
- [ ] Schema/data tương thích với stable.
- [ ] Rollback route, application, feature flag và database được phân biệt.
- [ ] Có runbook HOLD, ABORT, rollback và điều tra.

**Ghi nhớ:** metric dao động quanh một ngưỡng không nên khiến rollout đổi trạng thái liên tục. Hãy dùng hysteresis với vùng PASS/HOLD/ABORT, yêu cầu đủ sample và telemetry mới, chờ stabilization, kết hợp nhiều tín hiệu và lưu state theo release attempt. Giới hạn rollback tự động và không retry cùng artifact sau rollback; đồng thời giữ critical override để dừng ngay khi dữ liệu, bảo mật hoặc nghiệp vụ trọng yếu bị đe dọa.

