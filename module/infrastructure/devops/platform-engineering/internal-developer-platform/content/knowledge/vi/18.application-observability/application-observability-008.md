# Nhận diện dữ liệu trễ hoặc thiếu thay vì hiển thị trạng thái khỏe không có căn cứ

Một lập trình viên triển khai dịch vụ **billing-api** từ golden path của Internal Developer Platform (IDP). Dashboard hiển thị error rate bằng 0, latency không có điểm bất thường và tất cả pod đều Ready. Nhưng lúc 09:15, nhóm hỗ trợ báo khách hàng không thanh toán được. Khi mở sâu hơn, developer phát hiện biểu đồ đã ngừng cập nhật từ 09:02: Collector bị nghẽn hàng đợi và dữ liệu mới chưa tới backend. Dashboard vẫn giữ đường biểu diễn cuối cùng, khiến trạng thái cũ trông như một hệ thống khỏe.

Một tình huống khác: scheduled worker chạy mỗi đêm, không phát metrics trong ngày vì không có lịch chạy. Nếu hệ thống coi mọi khoảng không có sample là outage, nhóm on-call sẽ nhận cảnh báo giả. Hai ví dụ này cùng cho thấy một nguyên tắc: **không có dữ liệu mới không đồng nghĩa với không có lỗi, và cũng không tự động có nghĩa là lỗi**. Muốn diễn giải đúng, nền tảng phải biết tín hiệu nào được kỳ vọng, dữ liệu mới nhất khi nào, độ trễ cho phép là bao nhiêu và pipeline quan sát có đang hoạt động không.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Service catalog mô tả service, owner, workload và môi trường; template thiết lập instrumentation; self-service API và policy quản lý vòng đời; lớp **Quan sát ứng dụng** giúp người dùng đánh giá trạng thái dựa trên dữ liệu đáng tin. Vì vậy, nhận diện telemetry trễ hoặc thiếu phải trở thành một năng lực mặc định của golden path, dashboard và alerting.

Bài học trình bày cách phân biệt **freshness, completeness, availability và correctness**; quản lý event time, observed time và ingest time; phát hiện ingestion lag, scrape/export failure, late arrival và clock skew; định nghĩa kỳ vọng theo loại workload; xây dựng trạng thái FRESH/DELAYED/STALE/MISSING/UNKNOWN/NOT_EXPECTED; thiết kế dashboard, PromQL, alert, reconciliation và kiểm thử. Tên metrics, ngưỡng, YAML và truy vấn là ví dụ minh họa, cần điều chỉnh theo backend, phiên bản và cadence thực tế.

## 1. Không có sample không phải là số 0

Dashboard có thể hiển thị nhiều trạng thái trông gần giống nhau nhưng mang ý nghĩa khác:

- **Giá trị bằng 0:** có dữ liệu đo mới và giá trị thực sự bằng 0.
- **Không có sample:** truy vấn không tìm thấy điểm dữ liệu trong phạm vi chọn.
- **Sample cũ:** có dữ liệu, nhưng điểm cuối cùng đã quá thời hạn freshness.
- **Dữ liệu đang đến trễ:** nguồn đã phát nhưng pipeline chưa chuyển tới backend hoặc chưa hoàn tất xử lý.
- **Không kỳ vọng dữ liệu:** workload không chạy theo lịch hoặc signal không áp dụng trong trạng thái hiện tại.
- **Không xác định:** hệ thống không đủ bằng chứng để kết luận do mất telemetry, lỗi truy vấn, quyền truy cập hoặc trạng thái nguồn.

| Tình huống | Điều dashboard biết | Cách hiển thị phù hợp |
|---|---|---|
| Có sample mới với error count = 0 | Đã quan sát và giá trị bằng 0 | 0 lỗi trong cửa sổ đo |
| Không có request trong cửa sổ | Không có traffic được ghi nhận | Không đủ mẫu hoặc không có traffic |
| Collector mất kết nối | Pipeline không chuyển dữ liệu | Telemetry degraded/unavailable |
| Metric cuối cùng từ 20 phút trước | Dữ liệu đã cũ | Stale — không thể kết luận hiện tại |
| Batch job chỉ chạy lúc 02:00 | Ngoài lịch chạy | Not expected / chờ lịch tiếp theo |
| Backend query timeout | Không lấy được kết quả | Unknown / query unavailable |
| Probe mới thất bại | Có bằng chứng kiểm tra ngoài thất bại | Service check failed |

**Không chuyển null, missing hoặc stale thành 0 để biểu đồ trông liên tục.** Cũng không tô xanh một panel chỉ vì không có alert firing. Trạng thái tốt phải có bằng chứng mới trong phạm vi kỳ vọng đã công bố.

### 1.1. Ví dụ: hai biểu đồ có vẻ giống nhau nhưng khác nghĩa

Giả sử error counter:

~~~text
09:00  0
09:01  0
09:02  0
09:03  no sample
09:04  no sample
09:05  no sample
~~~

Nếu counter tiếp tục được scrape và không tăng, đó là **có dữ liệu mới với giá trị tăng thêm bằng 0**. Nếu scrape/export ngừng, khoảng trống là **không có bằng chứng mới**. Đường nối các điểm cuối cùng có thể làm hai tình huống trông giống nhau; dashboard phải hiển thị timestamp/freshness riêng và phân biệt missing-data state.

### 1.2. Định nghĩa rõ các khái niệm

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Freshness** | Dữ liệu mới nhất có mới đủ không? | Sample mới nhất cách hiện tại 40 giây |
| **Completeness** | Có đủ dữ liệu kỳ vọng không? | 9.800/10.000 events đã được xử lý |
| **Availability** | Nguồn/pipeline có thể cung cấp dữ liệu không? | Collector export thành công |
| **Correctness** | Giá trị và ngữ nghĩa có đúng không? | Timestamp không lệch, counter không double-count |
| **Timeliness** | Dữ liệu tới trước deadline nghiệp vụ không? | Bản tổng hợp có trước 06:00 |
| **Coverage** | Các service/workload cần quan sát có phát tín hiệu không? | 98% production services có heartbeat |

Các khái niệm liên quan nhưng không thay thế nhau. Một pipeline có thể available nhưng dữ liệu vẫn stale; dữ liệu có thể fresh nhưng thiếu 30% partitions; một metric có thể đầy đủ nhưng sai unit hoặc sai identity.

## 2. Xây dựng hợp đồng kỳ vọng dữ liệu

Để biết dữ liệu thiếu, nền tảng phải biết **đáng lẽ phải có gì, từ đâu, với tần suất nào và trễ tối đa bao lâu**. Một rule chung kiểu “mọi metric phải có sample mỗi phút” không phù hợp với HTTP API, worker, batch và preview.

### 2.1. Hợp đồng theo workload profile

| Workload | Tín hiệu kỳ vọng | Cadence/deadline ví dụ | Khi không có dữ liệu |
|---|---|---|---|
| HTTP API production | Service heartbeat, request metrics, collector health | Heartbeat mỗi 30–60 giây | Kiểm tra telemetry và synthetic traffic |
| Background worker | Worker heartbeat, completed jobs, queue age | Heartbeat mỗi 30 giây; job metrics khi xử lý | Phân biệt worker chết với không có job |
| Event consumer | Heartbeat, consumer lag, processed offsets | Theo chu kỳ ngắn, có watermark | Kiểm tra broker, consumer và ingest |
| Scheduled batch | Run-start/run-complete, freshness output | Theo lịch mỗi đêm, deadline 06:00 | Chỉ cảnh báo khi quá deadline |
| Preview environment | Deploy status, smoke-test result, resource state | Sau deploy và theo TTL | Không áp cadence production |
| Local/dev | Instrumentation test khi chạy | Theo phiên phát triển | Không page nếu môi trường không hoạt động |
| Telemetry Collector | Receiver/exporter health, queue/drop, last export | Liên tục hoặc scrape định kỳ | Alert platform pipeline |
| SLO rollup | Cửa sổ tính toán đã định nghĩa | Theo mỗi interval | Đánh dấu chưa đủ dữ liệu |

Các cadence chỉ là ví dụ. Cần định nghĩa **expected cadence, max acceptable delay, grace period, quiet period và lifecycle** theo từng profile. Một service có thể có nhiều signals với cadence khác nhau.

### 2.2. Metadata của telemetry contract

Một profile có thể mô tả:

~~~yaml
# Pseudoconfiguration, không phải schema chuẩn của backend.
telemetryContract:
  id: http-service-v2
  version: 2
  serviceIdentity:
    source: verified-service-catalog
    required: [catalogEntityId, environment, workload]
  signals:
    - id: service-heartbeat
      kind: heartbeat
      expectedEverySeconds: 30
      maxDelaySeconds: 90
      requiredEnvironments: [staging, production]
    - id: http-request-metrics
      kind: event-driven
      maxDelaySeconds: 120
      minimumTrafficRequired: false
    - id: collector-export
      kind: pipeline-health
      expectedEverySeconds: 30
      maxDelaySeconds: 120
  lifecycle:
    previewTtlHours: 48
    ignoreAfterDecommission: true
  missingData:
    state: UNKNOWN
    neverConvertToZero: true
~~~

Đây là hợp đồng khái niệm. Hệ thống thực cần validator và controller thực thi các trường; YAML tự nó không phát heartbeat hoặc giám sát freshness.

### 2.3. Expected signal registry

Nên có registry theo **service ID + workload profile + environment + signal type**, thay vì suy ra kỳ vọng chỉ từ những series đã từng xuất hiện. Nếu series biến mất hoàn toàn, một query dựa trên chính series đó có thể không biết rằng nó từng được mong đợi.

Catalog hoặc telemetry control plane nên biết:

- Service/workload đang active hay đã decommission.
- Environment có được triển khai và có traffic dự kiến không.
- Signal nào bắt buộc theo profile.
- Cadence và deadline của signal.
- Owner và fallback team.
- Phiên bản contract và ngày hiệu lực.
- Ngoại lệ đã được phê duyệt, có TTL và lý do.

Registry cần được đối chiếu với deployment và runtime discovery để không giữ kỳ vọng cho một preview đã hết TTL hoặc bỏ sót workload mới triển khai.

## 3. Phân biệt event time, observed time và ingest time

Một sự kiện telemetry thường có nhiều mốc thời gian khác nhau. Nếu dùng nhầm mốc, freshness có thể bị tính sai.

| Mốc thời gian | Ý nghĩa | Ví dụ |
|---|---|---|
| **Event time / Timestamp** | Thời điểm sự kiện thực sự xảy ra theo nguồn phát | Request kết thúc lúc 09:00:02 |
| **Observed time** | Thời điểm Collector/receiver quan sát hoặc nhận record | Agent nhận lúc 09:00:04 |
| **Ingest time** | Thời điểm backend tiếp nhận/ghi dữ liệu | Backend lưu lúc 09:00:12 |
| **Processing time** | Thời điểm processor hoàn thành xử lý | Enrichment xong lúc 09:00:15 |
| **Query time** | Thời điểm dashboard/alert đánh giá dữ liệu | Query lúc 09:01:00 |

OpenTelemetry Logs Data Model có trường Timestamp và ObservedTimestamp; tùy nguồn, một trong hai có thể không được cung cấp. Metrics và spans có timestamp/temporality riêng. Backend có thể lưu thêm ingest metadata. Cần hiểu đúng semantics của exporter và storage đang dùng.

### 3.1. Tính freshness theo mục tiêu nào?

Có ít nhất hai phép đo:

\[
\text{Source age} = \text{now} - \text{event time}
\]

\[
\text{Delivery lag} = \text{ingest time} - \text{event time}
\]

Source age cho biết dữ liệu phản ánh trạng thái cũ đến đâu. Delivery lag cho biết pipeline mất bao lâu để đưa dữ liệu tới backend. Nếu source clock sai, cả hai có thể bị sai; vì vậy cần thêm observed time/heartbeat và clock health.

Ví dụ:

~~~text
Event occurred:  09:00:00
Collector saw:   09:00:03
Backend ingest:  09:00:10
Dashboard query: 09:00:30

Source age at query = 30 seconds
Delivery lag        = 10 seconds
Collector transit  = 3 seconds
Backend/query gap  = 20 seconds
~~~

Nếu dashboard chỉ nhìn event timestamp, nó có thể nghĩ pipeline trễ 30 giây, trong khi 10 giây là delivery lag và 20 giây còn lại là khoảng thời gian từ ingest đến query. Để debug cần đo từng đoạn.

### 3.2. Clock skew

Nếu đồng hồ ứng dụng chạy nhanh 5 phút, event timestamp có thể nằm trong tương lai. Nếu chạy chậm, dữ liệu trông stale dù vừa được ingest.

Biện pháp:

- Đồng bộ thời gian node/VM/container host bằng cơ chế chuẩn của môi trường.
- Theo dõi clock offset/skew theo host/cluster.
- Giới hạn timestamp tương lai/quá khứ bất thường.
- Lưu event time và observed/ingest time riêng.
- Không âm thầm thay timestamp gốc nếu cần audit; lưu thêm normalized timestamp và lý do.
- Phát finding khi skew vượt ngưỡng.

Không dùng timestamp do client Internet tự gửi làm đồng hồ thẩm quyền cho SLO hoặc retention mà không kiểm tra.

### 3.3. Late-arriving events

Một event có thể đến trễ do queue, retry, offline buffer hoặc network partition. Event-time query có thể thay đổi khi dữ liệu muộn đến; alert đánh giá quá sớm có thể báo thiếu dữ liệu giả.

Cần xác định:

- Allowed lateness/window grace period.
- Watermark hoặc quy tắc đóng cửa sổ tính toán.
- Cách xử lý duplicate/replay.
- Cách cập nhật rollup khi event tới muộn.
- Thời điểm một kết quả được coi là final.
- Khi nào phát alert "late data" và khi nào chỉ hiển thị provisional.

Đối với incident realtime, không nên chờ vô hạn để đủ dữ liệu. Hãy hiển thị **provisional/partial** và freshness, rồi cập nhật khi dữ liệu đến.

## 4. Freshness của từng loại signal

Một dashboard có thể có logs mới nhưng traces cũ, hoặc metrics cập nhật nhưng log pipeline ngừng. **Không nên dùng một timestamp tổng duy nhất cho tất cả signals.**

| Signal | Freshness cần đo | Nguồn bằng chứng |
|---|---|---|
| Application metrics | Timestamp sample cuối theo service/env | Metrics backend và scrape/export health |
| Logs | Event/observed/ingest time cuối | Log receiver/index metadata |
| Traces | Span ingest time và trace completeness theo sampling | Trace backend/Collector |
| Synthetic probes | Thời điểm probe gần nhất và kết quả | Probe scheduler/result store |
| RUM | Thời gian event gần nhất, nhưng có traffic/sampling context | Browser SDK ingestion |
| Kubernetes state | Thời gian watch/cache cập nhật cuối | Cluster observer |
| Collector | Receiver/exporter success, queue, drops | Collector internal telemetry |
| SLO rollup | Cửa sổ được tính và dữ liệu watermark | SLO evaluator |
| Batch output | Data event time và latest successful partition | Pipeline/job metadata |

### 4.1. Freshness không thể chỉ dựa trên timestamp cuối cùng của business event

Một API ít traffic có thể không phát request metrics trong nhiều phút, dù process và telemetry pipeline vẫn hoạt động. Dùng request counter timestamp để quyết định Collector healthy sẽ tạo false positive.

Giải pháp là tách:

- **Workload heartbeat:** service/agent định kỳ chứng minh runtime/SDK còn hoạt động.
- **Business activity:** request/job/event thật.
- **Pipeline heartbeat:** Collector/gateway chứng minh đường vận chuyển và backend ingestion.
- **Synthetic signal:** probe độc lập chứng minh một hành trình mẫu từ vị trí bên ngoài.

Nhờ vậy, "không có business event" không bị nhầm với "không có telemetry".

### 4.2. Heartbeat phải có identity và lifecycle

Một heartbeat hữu ích gồm service ID, environment, component, source identity, timestamp và contract version. Không dùng heartbeat do một process riêng gửi thay cho toàn bộ service mà không biết quan hệ đó.

Khi service scale to zero, heartbeat có thể ngừng theo thiết kế. Registry cần biết trạng thái autoscaling/desired replicas và lịch hoạt động; nếu không, heartbeat absence sẽ báo sai. Với service có nhiều replicas, có thể đo heartbeat ở mức workload hoặc collector, và có thêm readiness/replica count để biết phạm vi.

## 5. Mô hình trạng thái dữ liệu: FRESH, DELAYED, STALE, MISSING, UNKNOWN

Một trạng thái rõ ràng giúp dashboard và alert không tự suy diễn.

| State | Điều kiện khái niệm | Ý nghĩa cho người dùng |
|---|---|---|
| **FRESH** | Có dữ liệu mới hơn freshness deadline | Có bằng chứng gần hiện tại |
| **DELAYED** | Có dữ liệu nhưng delivery lag vượt ngưỡng cảnh báo, chưa vượt hard deadline | Pipeline chậm; số liệu có thể chưa đầy đủ |
| **STALE** | Điểm cuối cùng cũ hơn max acceptable age | Không thể dùng số liệu đó để kết luận hiện tại |
| **MISSING** | Signal bắt buộc không có trong cửa sổ kỳ vọng | Có thể mất nguồn hoặc pipeline; cần điều tra |
| **UNKNOWN** | Không thể xác định do query/PDP/backend/registry error | Không đủ bằng chứng |
| **NOT_EXPECTED** | Signal không áp dụng ở trạng thái/lịch hiện tại | Không coi là lỗi |
| **PARTIAL** | Một phần partitions/replicas/regions đã tới, phần khác thiếu | Kết quả chưa đầy đủ |
| **RECOVERING** | Dữ liệu mới đã quay lại nhưng chưa đủ cửa sổ xác minh | Chưa đánh dấu hoàn toàn healthy |

State có thể được tính **cho từng signal, service, environment và time window**. Trạng thái tổng của service phải được tổng hợp có quy tắc, không lấy trạng thái xanh nhất.

### 5.1. State machine

~~~mermaid
stateDiagram-v2
    [*] --> UNKNOWN
    UNKNOWN --> FRESH: Valid fresh sample observed
    FRESH --> DELAYED: Delivery lag warning threshold crossed
    DELAYED --> FRESH: Lag returns within budget
    DELAYED --> STALE: Maximum acceptable age exceeded
    FRESH --> STALE: No new sample before deadline
    STALE --> MISSING: Required signal absent beyond missing window
    MISSING --> RECOVERING: New valid sample arrives
    STALE --> RECOVERING: New valid sample arrives
    RECOVERING --> FRESH: Verification window passes
    RECOVERING --> STALE: Freshness fails again
    UNKNOWN --> NOT_EXPECTED: Registry confirms signal not applicable
    NOT_EXPECTED --> UNKNOWN: Signal becomes expected
~~~

Sơ đồ là mô hình logic. Cần xác định thời gian chuyển state, grace period, hysteresis và xử lý out-of-order events. Không để một sample đơn lẻ vừa đến làm dashboard lập tức xanh nếu pipeline vẫn đang catch up.

### 5.2. Tổng hợp trạng thái service

Một ví dụ quy tắc:

- User-facing SLI **FRESH và đạt**: có thể đánh giá service behavior trong cửa sổ.
- User-facing SLI **STALE/MISSING**: trạng thái sức khỏe là **UNKNOWN**, không được ghi HEALTHY.
- Pipeline heartbeat **MISSING** nhưng synthetic check **FAIL**: có bằng chứng service/edge đang có vấn đề và telemetry cũng suy giảm; giữ hai findings riêng.
- Metrics **FRESH** nhưng logs **STALE**: service metrics có thể đánh giá được, nhưng log-based diagnosis bị hạn chế.
- Batch signal **NOT_EXPECTED** trước deadline: không phát alert.
- Một region **PARTIAL**: tổng quan phải hiển thị phạm vi thiếu, không gộp thành global healthy.

Không phải mọi signal có trọng số ngang nhau. SLO/business signal có thể là điều kiện đánh giá impact; pipeline health quyết định độ tin cậy của bằng chứng.

## 6. Pipeline freshness: đo từng chặng, không chỉ nhìn backend

Dữ liệu có thể bị trễ ở nhiều nơi:

~~~mermaid
flowchart LR
    A["Application / SDK"] --> B["Node agent / Collector"]
    B --> C["Local queue / retry buffer"]
    C --> D["Gateway / network"]
    D --> E["Processor / enrichment"]
    E --> F["Backend ingest"]
    F --> G["Index / query availability"]
    G --> H["Dashboard / alert evaluator"]
~~~

| Chặng | Nguyên nhân trễ | Signal nên theo dõi |
|---|---|---|
| App → SDK | Batch export interval, thread blocked | SDK queue, export duration/errors |
| SDK → Collector | Network/DNS/TLS, endpoint lỗi | Receiver accepted/rejected, connection |
| Collector queue | Backpressure, memory limiter, retry | Queue size, oldest item age, drops |
| Gateway | Rate limit, network, authentication | Request latency/status, throttling |
| Processor | Enrichment chậm, batch timeout | Processing duration/queue |
| Backend ingest | Quota, partition, storage pressure | Ingest latency/rejected records |
| Index/query | Index refresh, compaction, query backlog | Data availability lag, query latency |
| Alert evaluator | Evaluation schedule/backlog | Last successful evaluation |
| Dashboard cache | Cache TTL/stale cache | Last refresh, query result timestamp |

Tên metrics nội bộ của Collector và backend thay đổi theo distribution/version. Hãy dùng telemetry contract của chính nền tảng, pin phiên bản và xác minh metrics thật; không copy tên giả định thành alert production.

### 6.1. Heartbeat độc lập với dữ liệu ứng dụng

Một service heartbeat không nên đi qua **chính xác cùng một failure mode duy nhất** như signal đang được kiểm tra mà không có kiểm chứng bổ sung. Nếu mọi heartbeat, logs và metrics đều dùng chung một Collector bị nghẽn, cả ba có thể cùng mất và hệ thống không biết mình đang mù.

Có thể kết hợp:

- Agent/Collector self-telemetry tới một pipeline/platform account riêng.
- Synthetic probe từ control plane hoặc vị trí độc lập.
- Ingest canary với record có ID và timestamp biết trước.
- Backend query canary xác nhận record có thể truy vấn sau ingest.
- Alert evaluator heartbeat để kiểm tra chính bộ máy cảnh báo.

Độc lập không có nghĩa phải xây một hệ thống thứ hai hoàn toàn; cần tránh **một failure domain duy nhất che giấu chính nó**.

### 6.2. Canary record

Một canary có thể gửi record định kỳ với identity của telemetry pipeline, không chứa dữ liệu người dùng:

~~~json
{
  "canaryId": "telemetry-canary-prod-east-1",
  "signal": "ingest-path-check",
  "sequence": 18422,
  "eventTime": "2026-12-01T10:00:00Z",
  "emittedBy": "platform-observability-agent"
}
~~~

Backend query tìm sequence mới nhất, so sánh event/ingest time và kiểm tra record xuất hiện đúng scope. Canary chứng minh **đường đi của loại record đó**, không chứng minh mọi service và mọi partition đều khỏe.

## 7. Prometheus và PromQL: phân biệt zero, absent và stale

Prometheus-compatible systems có một số hành vi cần hiểu:

- Một series có sample value bằng 0 vẫn là series có mặt.
- Khi target scrape lỗi, metric `up` thường tồn tại với giá trị 0 cho lần scrape đó.
- Nếu target bị loại khỏi service discovery hoặc scrape config, series `up` có thể biến mất.
- Instant query có lookback behavior; sample cũ có thể còn được trả trong một khoảng tùy cấu hình.
- Range functions chỉ nhìn samples trong cửa sổ truy vấn.
- Recording rule/query có thể trả empty vector khi không có series.

Vì vậy, cần dùng **cả scrape target health, signal freshness và expected-target inventory**.

### 7.1. Kiểm tra target scrape thất bại

~~~promql
up{job="billing-api", environment="production"} == 0
~~~

Biểu thức này tìm target tồn tại nhưng lần scrape được ghi nhận là thất bại. Nó không phát hiện mọi trường hợp target biến mất khỏi discovery.

### 7.2. Phát hiện series không có sample trong cửa sổ

~~~promql
absent_over_time(
  idp_service_heartbeat_timestamp_seconds{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }[5m]
)
~~~

Kết quả có thể xuất hiện khi không có sample trong cửa sổ. Tuy nhiên, query này chỉ có ý nghĩa nếu **service/environment thực sự được kỳ vọng active**. Nếu dùng cho preview đã hết TTL hoặc batch ngoài lịch chạy, sẽ tạo false positive.

### 7.3. Đo age từ heartbeat timestamp

Giả sử metric gauge lưu Unix timestamp của heartbeat gần nhất:

~~~promql
time()
-
max by (catalog_entity_id, environment) (
  idp_service_heartbeat_timestamp_seconds
)
~~~

Kết quả là age theo giây, với điều kiện metric value là timestamp epoch đáng tin và không bị clock skew. Không nhầm nó với timestamp của sample scrape. Nếu exporter gửi timestamp của event cũ lặp lại, scrape vẫn fresh nhưng heartbeat payload đã stale.

### 7.4. Đo tuổi sample được scrape gần nhất

~~~promql
time()
-
timestamp(
  idp_service_heartbeat_timestamp_seconds{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }
)
~~~

Hàm timestamp trả timestamp của sample được lưu trong time series, không phải giá trị heartbeat. Điều này trả lời “backend có sample scrape mới không?”, khác với “heartbeat event bên trong sample có mới không?”. Hai phép đo giúp phân biệt **scrape mới nhưng source payload cũ**.

### 7.5. Phát hiện không có target mong đợi

Một biểu thức `absent(up{...})` có thể phát hiện không có series matching, nhưng query cố định không biết toàn bộ target kỳ vọng nếu service discovery thay đổi. Với IDP, nên so sánh **expected target inventory** với observed targets bằng registry/controller hoặc recording metric có danh sách target được quản lý.

Không tạo một series giả bằng cách ép mọi missing value thành 0 mà không giữ trạng thái nguồn; việc đó có thể biến “không tồn tại” thành “đã đo và bằng 0”.

### 7.6. Cẩn thận với query có vector rỗng

Các phép chia ratio có thể trả empty vector hoặc NaN khi denominator không có. Không dùng `or vector(0)` một cách mù quáng cho mọi SLI. Nếu cần hiển thị fallback, hãy tạo một **state series riêng** hoặc query status riêng với ngữ nghĩa “insufficient data”, không biến empty thành 0% error.

## 8. Logs và traces: observed time và ingest lag

Logs thường đến trễ do batching, file tailing, retry, disk buffer hoặc backpressure. Traces có thể đến từng batch spans; một trace chỉ đầy đủ sau khi các service hoàn tất và export.

### 8.1. Logs

Nên theo dõi riêng:

- Event timestamp mới nhất.
- Observed timestamp mới nhất ở receiver/Collector.
- Ingest timestamp mới nhất ở backend.
- Index/searchable timestamp nếu backend tách ingest và query availability.
- Queue age/drop/error của agent/Collector.
- Số records trễ ngoài allowed lateness.

Một query “last 5 minutes” theo event time có thể không thấy log mới ingest nhưng mang event time cũ. Dashboard cần có thể xem **ingest-time window** cho troubleshooting pipeline.

### 8.2. Traces

Không có trace cho một request không nhất thiết là trace pipeline lỗi vì sampling có thể loại request. Cần theo dõi:

- SDK/Collector spans received/exported/rejected.
- Tail-sampling decision counts theo policy.
- Queue/backpressure/dropped spans.
- Ingest-to-query lag.
- Trace completeness nếu backend có khả năng đo.
- Synthetic traces hoặc canary spans được cấu hình để luôn giữ.

**Không dùng “không tìm thấy trace” làm heartbeat duy nhất.** Sampling, propagation và traffic thấp đều có thể làm trace không xuất hiện.

### 8.3. Logs và traces không phải audit stream được đảm bảo

Nếu nghiệp vụ yêu cầu bằng chứng không mất, hãy dùng audit/event pipeline có durability, delivery semantics, integrity và reconciliation riêng. Best-effort telemetry có thể sample/drop hoặc hết retention; không nên gọi đó là nguồn sự thật duy nhất cho approval hoặc resource provisioning history.

## 9. Stream processing, watermark và dữ liệu đến muộn

Với Kafka/Flink hoặc các pipeline event-driven, freshness không chỉ là timestamp cuối mà còn là **event-time watermark và consumer lag**.

### 9.1. Các khái niệm

- **Event time:** thời điểm nghiệp vụ/event xảy ra.
- **Processing time:** thời điểm consumer xử lý.
- **Ingest/arrival time:** thời điểm event tới broker hoặc processor.
- **Watermark:** ước lượng tiến độ event-time, dùng để biết hệ thống có thể coi một cửa sổ đã đủ hoàn tất đến đâu.
- **Consumer lag:** khoảng cách offset hoặc lượng backlog, tùy broker/metric.
- **Allowed lateness:** khoảng trễ chấp nhận để event muộn vẫn cập nhật kết quả.

Consumer lag thấp không luôn có nghĩa event-time freshness tốt; producer có thể ngừng gửi, khiến consumer không có backlog nhưng dữ liệu nghiệp vụ không được tạo. Ngược lại, lag tăng nhẹ nhưng watermark vẫn nằm trong deadline có thể chưa ảnh hưởng người dùng.

### 9.2. Watermark và completeness

Một cửa sổ 09:00–09:05 có thể chưa hoàn tất lúc 09:05 nếu event tới muộn. Hệ thống có thể đánh dấu:

- **PROVISIONAL:** kết quả tạm thời, có thể thay đổi.
- **FINAL:** watermark vượt end time cộng allowed lateness.
- **INCOMPLETE:** một hoặc nhiều partitions/source không đáp ứng.
- **UNKNOWN:** watermark hoặc pipeline status không khả dụng.

Không hiển thị provisional aggregation như kết quả cuối cùng. Với dashboard realtime, người dùng vẫn có thể xem giá trị tạm nhưng cần thấy trạng thái và độ trễ.

### 9.3. Đo lag nhiều chiều

| Metric | Câu hỏi |
|---|---|
| Consumer offset lag | Còn bao nhiêu messages chưa xử lý? |
| Oldest event age | Event cũ nhất đang chờ bao lâu? |
| Processing duration | Consumer xử lý một event mất bao lâu? |
| Watermark lag | Event-time progress chậm hơn wall clock bao nhiêu? |
| Partition completeness | Có partition nào không tiến triển? |
| Late event count | Bao nhiêu events vượt expected lateness? |
| Output freshness | Kết quả cuối cùng mới tới thời điểm nào? |

Đối với dữ liệu theo partition, tổng hợp toàn pipeline có thể che một partition bị kẹt. Cần top-N/alert theo partition hoặc source đã được quản lý, tránh tạo cardinality không giới hạn từ key động.

## 10. Batch và scheduled workloads: dữ liệu thiếu theo deadline

Với job chạy theo lịch, không nên áp quy tắc “không có sample trong 5 phút thì MISSING”. Cần biết **lịch dự kiến, thời điểm bắt đầu, deadline và grace period**.

### 10.1. Ví dụ lịch batch

~~~yaml
scheduledWorkload:
  id: nightly-invoice-summary
  serviceId: svc_invoice_worker
  environment: production
  schedule: "0 2 * * *"
  timezone: UTC
  expectedCompletionBy: "06:00"
  gracePeriodMinutes: 15
  signals:
    - run-start
    - run-complete
    - output-freshness
    - record-count
  missingRunState: MISSING_AFTER_DEADLINE
~~~

Cron và timezone trong ví dụ cần được hiểu theo scheduler thực tế; daylight saving/timezone và lịch nghỉ có thể ảnh hưởng. Với deadline 06:00, trước 06:15 có thể là “chưa đến hạn” hoặc “đang chạy”; sau grace period không có run-complete mới là missing/late theo contract.

### 10.2. Run heartbeat và completion event

Một scheduled job nên phát:
- Run ID và schedule ID.
- Expected start/deadline.
- Started timestamp.
- Completed timestamp.
- Terminal outcome: succeeded/failed/cancelled.
- Output watermark/freshness.
- Record/partition counts hoặc checksum theo mục đích.

Nếu job chết trước khi phát run-start, scheduler/controller cần là nguồn kỳ vọng độc lập. Nếu chỉ dựa vào heartbeat bên trong process, process chết thì không thể tự thông báo.

### 10.3. Data freshness khác job success

Một job có thể exit 0 nhưng output không đầy đủ hoặc chứa dữ liệu cũ. Cần kiểm tra:

- Latest business event time trong output.
- Expected partitions/files/records.
- Completeness theo source.
- Data quality validation.
- Consumer downstream đã nhận phiên bản mới chưa.

**Process succeeded** không nhất thiết bằng **data fresh and complete**.

## 11. Synthetic checks và canary data để xác nhận đường đi

Synthetic probes và canary records bổ sung bằng chứng độc lập khi traffic thấp hoặc pipeline im lặng.

### 11.1. Synthetic service check

Một probe có thể kiểm tra DNS/TLS/HTTP, xác thực theo cơ chế test, schema và hậu điều kiện an toàn. Cần xác định:
- Probe chạy từ region/vị trí nào.
- Target/service/environment.
- Chu kỳ và timeout.
- Tài khoản/dữ liệu test được quản lý.
- Không tạo giao dịch thật hoặc gây side effect.
- Kết quả có thể truy vấn và timestamp rõ.

Synthetic pass chứng minh hành trình mẫu từ điểm đo đó; không bảo đảm mọi người dùng, route hoặc tenant đều khỏe.

### 11.2. Telemetry canary

Một canary record có ID/sequence known, được phát định kỳ qua cùng một đường ingest mà cần kiểm tra. Backend xác minh record xuất hiện trong thời gian dự kiến.

~~~json
{
  "canaryId": "telemetry-canary-prod-east-1",
  "signal": "ingest-path-check",
  "sequence": 18422,
  "eventTime": "2026-12-01T10:00:00Z",
  "emittedBy": "platform-observability-agent"
}
~~~

Canary cần tránh chứa PII/secret và không được tính vào service business metrics. Nó chứng minh **đường canary** đang hoạt động; cần thêm mapping/coverage để đảm bảo từng tenant/partition/service thực sự được theo dõi.

### 11.3. Failure domain độc lập

Nếu canary, app telemetry, Collector health và dashboard đều phụ thuộc cùng một backend, backend hỏng có thể khiến mọi thứ biến mất mà không có cảnh báo. Có thể dùng một health channel/platform monitor riêng hoặc external probe để phát hiện tình trạng backend/query/alert evaluator. Không cần nhân đôi toàn bộ hệ thống, nhưng phải có bằng chứng ngoài failure domain chính.

## 12. Alerting cho stale và missing data

Một alert về dữ liệu trễ cần nói rõ **signal nào, nguồn nào, service nào, trễ bao lâu và ảnh hưởng gì**. Không dùng một rule chung cho mọi profile.

### 12.1. Các loại alert

| Alert | Trigger | Người nhận thường phù hợp |
|---|---|---|
| Source heartbeat missing | Service/agent không phát heartbeat đúng hạn | Service owner hoặc runtime owner |
| Collector export delayed | Queue age/export lag vượt budget | Platform observability |
| Backend ingest delayed | Record tới backend trễ | Backend/observability operator |
| Query/index unavailable | Data đã ingest nhưng không truy vấn được | Observability backend on-call |
| Business data stale | Output không mới trước deadline | Data/service owner |
| Partial partition | Một nguồn/partition không tiến triển | Owner của pipeline/source |
| Synthetic probe failed | Hành trình mẫu không đạt | Service/edge on-call |
| Alert evaluator stale | Rules không được evaluate đúng hạn | Platform alerting |
| Expected target missing | Deployment/catalog mong đợi nhưng runtime không có | Service/platform owner |

### 12.2. Severity theo tác động và độ tin cậy

- **Page:** mất dữ liệu quan sát trên hệ thống critical đến mức không thể xác minh trạng thái hoặc đã có synthetic/business evidence về user impact.
- **Warning/ticket:** pipeline chậm nhưng vẫn trong grace period hoặc có nguồn thay thế.
- **Informational:** signal không áp dụng hoặc workload ngoài lịch.
- **Security/operations incident:** metadata spoofing, tenant routing sai hoặc data integrity risk.

Không page chỉ vì một metric business event không xuất hiện nếu service không có traffic dự kiến. Cũng không bỏ qua telemetry loss của tier-1 service nếu nó làm on-call mất khả năng xác minh incident.

### 12.3. Hysteresis và recovery

Dùng grace period, pending duration, recovery window và debounce để tránh flapping:

1. Chuyển DELAYED khi lag vượt warning threshold.
2. Chuyển STALE khi vượt max acceptable age.
3. Chuyển MISSING sau missing window nếu signal vẫn được kỳ vọng.
4. Khi dữ liệu trở lại, vào RECOVERING.
5. Chỉ trở lại FRESH sau một số mẫu/cửa sổ xác minh hợp lệ.
6. Giữ incident về telemetry loss riêng nếu cần review, dù service SLI đã phục hồi.

## 13. PromQL minh họa cho stale/missing

Giả sử nền tảng công bố metric heartbeat và registry trạng thái active. Tên metric dưới đây là **hợp đồng nội bộ minh họa**, không phải mặc định Prometheus hoặc OpenTelemetry.

### 13.1. Heartbeat age vượt ngưỡng

~~~promql
time()
-
max by (catalog_entity_id, environment) (
  idp_service_heartbeat_timestamp_seconds{
    environment="production"
  }
)
> 120
~~~

Rule chỉ phù hợp với các service có heartbeat kỳ vọng mỗi 30 giây và max delay 120 giây theo profile đã chọn. Nếu heartbeat series mất hẳn, biểu thức có thể trả empty vector; cần thêm expected-target inventory và absent detection.

### 13.2. Không có heartbeat trong cửa sổ

~~~promql
absent_over_time(
  idp_service_heartbeat_timestamp_seconds{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }[5m]
)
~~~

Cần kiểm tra registry xác nhận service còn active và heartbeat đang expected. Không gắn rule này cho mọi service chỉ dựa trên tên.

### 13.3. Target scrape lỗi

~~~promql
up{
  job="billing-api",
  environment="production"
} == 0
~~~

Đây là trường hợp target được scrape nhưng scrape thất bại. Nếu target biến mất khỏi discovery, cần phát hiện riêng bằng expected inventory.

### 13.4. Ingest lag

Giả sử backend lưu metric gauge là độ trễ giữa ingest time và event time:

~~~promql
max by (tenant_id, signal_type, region) (
  idp_telemetry_ingest_lag_seconds
)
~~~

Nếu cần p95 lag, phải có histogram/summary được định nghĩa đúng; không lấy p95 của từng partition rồi average thành p95 toàn pipeline.

### 13.5. Late event ratio

~~~promql
sum(
  rate(idp_telemetry_late_events_total{
    environment="production"
  }[10m])
)
/
clamp_min(
  sum(
    rate(idp_telemetry_events_received_total{
      environment="production"
    }[10m])
  ),
  0.000001
)
~~~

Query chỉ là tỷ lệ event được đánh dấu late trong số event nhận, không cho biết đầy đủ completeness nếu có event **chưa tới**. Missing event không thể đếm bằng chính counter nhận event; cần expected counts/watermarks/heartbeats hoặc source reconciliation.

### 13.6. Không dùng fallback zero bừa bãi

Không viết:

~~~promql
absent_over_time(idp_service_heartbeat_timestamp_seconds[5m]) or vector(0)
~~~

rồi coi giá trị 0 là healthy. Fallback vector không mang đầy đủ identity/expected scope và dễ che mất trạng thái missing. Nếu cần state series, hãy phát một metric trạng thái từ evaluator có registry làm nguồn, hoặc tạo query riêng giữ nguyên semantics.

## 14. Dashboard: luôn hiển thị giá trị cùng freshness và coverage

Một panel chỉ có con số mà không có timestamp có thể khiến người xem hiểu nhầm. Mỗi dashboard service nên có một vùng **data quality/freshness** rõ ràng.

| Vùng | Nội dung | Mục đích |
|---|---|---|
| Service identity | Service ID, environment, owner, profile version | Biết đúng scope |
| User-facing SLI | Error/latency/business outcome | Đánh giá impact khi dữ liệu đủ |
| Freshness summary | Last event, observed, ingest, query timestamp | Biết số liệu mới đến đâu |
| Pipeline health | Collector queue/export, ingest/index lag | Xác định dữ liệu bị kẹt ở đâu |
| Coverage | Expected vs observed signals/partitions/regions | Biết phần nào còn thiếu |
| Missing-data state | FRESH/DELAYED/STALE/MISSING/UNKNOWN | Không hiển thị xanh vô căn cứ |
| Synthetic checks | Last probe, region, result | Bằng chứng độc lập |
| Change markers | Deploy/config/collector version | Liên hệ sự thay đổi |
| Actions | Runbook, owner, retry/diagnostic path | Bước tiếp theo |

### 14.1. Hiển thị timestamp và age

Ví dụ:

~~~text
Service: billing-api / production

HTTP request metrics: FRESH
  last event:   09:14:58 UTC
  last ingest:  09:15:01 UTC
  age:          12s

Application logs: DELAYED
  last event:   09:14:40 UTC
  last ingest:  09:15:03 UTC
  delivery lag: 23s

Distributed traces: STALE
  last searchable span: 09:11:10 UTC
  age: 4m
  reason: collector export queue above threshold

Synthetic probe: PASS
  last check: 09:15:05 UTC
~~~

Số liệu là giả định. Việc synthetic PASS không xóa trạng thái trace STALE; dashboard phải hiển thị cả hai sự thật.

### 14.2. No Data khác No Traffic

- **No Traffic:** pipeline fresh, heartbeat/ingest canary healthy, nhưng không có business requests.
- **No Data:** signal expected nhưng backend không có sample.
- **Stale Data:** có sample nhưng cũ.
- **Query Error:** backend không thể trả kết quả.
- **Not Expected:** signal không áp dụng theo profile/lifecycle.

Các trạng thái này cần icon/màu/label khác nhau, có tooltip giải thích và timestamp. Không dùng màu xanh cho cả No Traffic, No Data và FRESH.

## 15. Đo completeness và đối soát nguồn

Freshness trả lời dữ liệu có mới; completeness trả lời có đủ dữ liệu. Một pipeline có thể ingest đều đặn nhưng bỏ sót một partition hoặc một phần event.

### 15.1. Các cách đo completeness

| Phương pháp | Khi phù hợp | Giới hạn |
|---|---|---|
| Expected count vs received count | Batch/event source có count đáng tin | Count có thể thay đổi/đến muộn |
| Partition/offset reconciliation | Stream processing | Offset không luôn bằng business completeness |
| Sequence gap detection | Event có sequence/monotonic ID | Cần xử lý reset/replay |
| Checksum/manifest | File/data pipeline | Không chứng minh nội dung đúng |
| Heartbeat per source/partition | Phát hiện nguồn im lặng | Heartbeat không chứng minh business events đầy đủ |
| Synthetic/canary | Kiểm tra đường đi | Chỉ đại diện canary path |
| Business outcome reconciliation | Payment/order/provisioning | Cần nguồn sự thật nghiệp vụ đáng tin |

### 15.2. Expected vs observed partitions

Ví dụ pipeline nhận dữ liệu từ 12 partitions; 11 đã cập nhật, partition 7 không tiến triển. Nếu chỉ hiển thị latest timestamp toàn pipeline, 11 partitions có thể che mất partition bị kẹt.

Dashboard nên hiển thị:
- Expected partition count.
- Observed active partition count.
- Oldest watermark/lag.
- Partitions missing/stale.
- Latest successful output timestamp.
- Owner và link tới runbook.

Không tạo metric label không giới hạn từ mọi key/record ID. Với partition ID hữu hạn và được quản lý, dimension có thể phù hợp; với customer ID/event ID thì không.

### 15.3. Reconciliation pseudocode

~~~text
for each active telemetry contract:
    expected = registry.expectedSignals(service, environment, now)
    observed = queryBackendFreshnessAndCoverage(expected)

    for each signal in expected:
        if signal.lifecycle == NOT_EXPECTED:
            publishState(signal, NOT_EXPECTED)
            continue

        if queryBackendUnavailable:
            publishState(signal, UNKNOWN)
            raiseFinding("OBSERVABILITY_QUERY_UNAVAILABLE")
            continue

        if observed.sampleAge > signal.maxAcceptableAge:
            publishState(signal, STALE)
            raiseFinding("TELEMETRY_STALE")

        if observed.missingPartitions > 0:
            publishState(signal, PARTIAL)
            raiseFinding("TELEMETRY_INCOMPLETE")

        if observed.deliveryLag > signal.warningDelay:
            publishState(signal, DELAYED)

        if observed.isFresh and observed.isComplete:
            publishState(signal, FRESH)

    resolveOwnerFromVerifiedCatalog()
    publishFreshnessStateToServiceCatalog()
~~~

Đây là pseudocode, không phải implementation. Phải định nghĩa thứ tự ưu tiên state, watermark, grace period và xử lý nhiều điều kiện đồng thời; ví dụ vừa STALE vừa PARTIAL có thể cần giữ cả hai findings thay vì chỉ một state.

## 16. SLO cho freshness và timeliness

Một service có thể có availability SLO tốt nhưng data freshness không đạt. Với data products, queue consumers và scheduled workflows, **freshness SLI** có thể là một mục tiêu quan trọng.

### 16.1. Freshness SLI

Một định nghĩa đơn giản:

\[
\text{Freshness age} = \text{now} - \text{latest valid event time}
\]

Có thể định nghĩa:

\[
\text{Freshness SLI} =
\frac{\text{Số cửa sổ mà age} \leq \text{threshold}}
{\text{Tổng số cửa sổ kỳ vọng}}
\]

Ví dụ mục tiêu: 99% cửa sổ 5 phút của production event pipeline có watermark trễ không quá 2 phút. Mẫu số chỉ gồm cửa sổ **được kỳ vọng hoạt động**; không tính thời gian service đã decommission hoặc batch ngoài lịch.

### 16.2. Timeliness theo deadline

Với batch job, một SLI dễ hiểu hơn có thể là:

\[
\text{On-time completion ratio} =
\frac{\text{Số run hoàn tất trước deadline}}
{\text{Số run được lên lịch và đủ điều kiện}}
\]

Phải quy định cách tính:
- Run bị hủy có tính vào denominator không?
- Lịch bị suspend bởi owner có được loại không?
- Một run retry có đếm nhiều lần không?
- Output sai chất lượng nhưng job exit 0 có được coi là good không?
- Deadline thay đổi có được version hóa không?

### 16.3. Alert theo SLO freshness

Không page vì một cửa sổ bị trễ vài giây nếu service có grace period. Alert nên xét:
- Age/watermark so với threshold.
- Số partitions/regions bị ảnh hưởng.
- Business deadline còn bao lâu.
- Completeness và output freshness.
- Có nguồn thay thế/synthetic evidence không.
- Service tier/owner/on-call hiện hành.

## 17. Các nguyên nhân dữ liệu trễ hoặc thiếu và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần tìm |
|---|---|---|
| App metrics stale, logs fresh | Scrape/export metrics lỗi | Scrape target, SDK metrics exporter |
| Logs stale, traces fresh | Node log agent hoặc stdout tailer lỗi | Agent offsets, file permissions |
| Tất cả signals stale | Collector/gateway/network/backend outage | Independent canary, queue, exporter errors |
| Event time mới nhưng ingest trễ | Buffer/retry/backpressure | Event-to-ingest lag theo chặng |
| Ingest fresh nhưng query stale | Index refresh/query layer backlog | Ingest vs searchable timestamp |
| Một region missing | Network/cluster/replica/route issue | Region-specific heartbeat/probe |
| Một partition stale | Consumer/broker partition stuck | Watermark/offset per partition |
| Service ít traffic | Không có business events | Heartbeat và synthetic checks |
| Batch missing sau deadline | Scheduler/job failed | Run history, expected schedule |
| Timestamps ở tương lai | Clock skew hoặc producer bug | Node clock offset, raw/observed times |
| Data duplicated | Retry/replay/at-least-once delivery | Event IDs, dedup counters |
| Dashboard chỉ stale khi dùng role thấp | Permission/filter/cache issue | Query scope and authorization status |
| Alert evaluator không cập nhật | Rule engine backlog/failure | Last evaluation timestamp, scheduler health |
| Preview bị báo missing | Contract không theo TTL/lifecycle | Catalog lifecycle and expected registry |

### 17.1. Quy trình triage theo thứ tự

1. **Xác minh scope:** service ID, tenant, environment, workload, profile và trạng thái lifecycle.
2. **Kiểm tra expected signal:** signal có được kỳ vọng trong thời gian này không?
3. **Xem last event/observed/ingest/query timestamps:** dữ liệu mất ở nguồn hay chặng sau?
4. **Kiểm tra heartbeat/canary độc lập:** có bằng chứng pipeline vẫn chạy?
5. **Kiểm tra queue, retry, drop và exporter errors:** tìm backpressure.
6. **Kiểm tra clock skew và late arrivals:** event time có đáng tin?
7. **Kiểm tra coverage:** region/partition/replica nào thiếu?
8. **Xác minh user-facing impact:** synthetic, SLI, business outcomes.
9. **Route tới owner đúng:** service team, collector, backend, source platform hay data pipeline.
10. **Chỉ đánh dấu recovered sau verification window:** không chỉ vì một sample vừa xuất hiện.

## 18. Alert context và runbook cho dữ liệu stale

Một alert tốt cần mang cả **data freshness status** và **service impact status**. Ví dụ:

~~~yaml
# Alert payload minh họa.
alert:
  ruleId: telemetry.signal.stale.v2
  state: FIRING
  serviceId: svc_billing_01
  environment: production
  signal: application-logs
  freshness:
    state: STALE
    lastEventTime: "2026-12-01T09:02:00Z"
    lastObservedTime: "2026-12-01T09:02:03Z"
    lastIngestTime: "2026-12-01T09:02:10Z"
    ageSeconds: 420
    allowedAgeSeconds: 120
  pipeline:
    lastSuccessfulExport: "2026-12-01T09:02:08Z"
    queueOldestAgeSeconds: 390
    droppedRecords: 0
  serviceImpact:
    syntheticState: PASS
    userFacingSloState: FRESH
  ownerResolution: platform-observability-oncall
  runbookRef: runbook://otel/stale-signal/v2
~~~

Payload là ví dụ. `droppedRecords=0` không chứng minh không mất record nếu counter không được cập nhật hoặc pipeline ngừng; cần state/freshness của chính pipeline telemetry.

### 18.1. Decision tree

~~~mermaid
flowchart TD
    A["Signal stale/missing"] --> B{"Signal expected now?"}
    B -->|No| C["NOT_EXPECTED; no incident"]
    B -->|Yes| D{"Query backend available?"}
    D -->|No| E["UNKNOWN; alert backend/query owner"]
    D -->|Yes| F{"Independent canary fresh?"}
    F -->|No| G["Investigate collector/gateway/backend"]
    F -->|Yes| H{"Source heartbeat fresh?"}
    H -->|No| I["Investigate app/agent/runtime source"]
    H -->|Yes| J{"Business activity expected?"}
    J -->|No| K["No traffic; retain pipeline healthy state"]
    J -->|Yes| L["Check event lag, partitions, sampling, mapping"]
    G --> M["Verify service impact with synthetic/SLI"]
    I --> M
    L --> M
    M --> N["Assign owner; recover only after fresh window"]
~~~

### 18.2. Runbook cần có

- Signal ID, contract version và expected cadence.
- Service/catalog ID, tenant, environment và workload.
- Last event/observed/ingest/index timestamp.
- Query/Collector/agent health và canary result.
- Expected vs observed coverage/partition counts.
- Clock skew, late-arrival allowance và watermark.
- User-facing SLI/synthetic status.
- Safe diagnostics và quyền cần thiết.
- Escalation theo owner resolver.
- Recovery criteria và verification window.

Không đề nghị restart service chỉ vì telemetry stale. Nếu vấn đề nằm ở backend index, restart application có thể làm mất buffer hoặc tạo thêm tải.

## 19. Đưa freshness vào golden path và service catalog

Developer không nên tự đoán vì sao dashboard trống. Khi tạo service từ template, IDP có thể tự đăng ký telemetry expectations và hiển thị status.

### 19.1. Workflow

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant IDP as IDP Portal/API
    participant Catalog as Service Catalog
    participant Deploy as Deployment Pipeline
    participant Obs as Observability Platform
    participant Reconcile as Freshness Reconciler

    Dev->>IDP: Create service from golden path
    IDP->>Catalog: Register identity, owner, profile, environment
    IDP->>Obs: Register expected signals and cadence
    Deploy->>Obs: Emit telemetry and deployment markers
    Obs-->>Reconcile: Observed event/ingest timestamps
    Reconcile->>Catalog: Publish freshness/coverage state
    Catalog-->>Dev: Dashboard with freshness and missing-data explanation
~~~

### 19.2. Trang catalog hiển thị trạng thái

Một trang service có thể cho biết:

| Trường | Ví dụ |
|---|---|
| Service | billing-api |
| Environment | production |
| Profile | http-service-v2 |
| Metrics | FRESH — sample 15 giây trước |
| Logs | DELAYED — ingest lag 45 giây |
| Traces | STALE — sample searchable cuối 7 phút trước |
| Synthetic | PASS — probe 30 giây trước |
| Coverage | 2/2 regions; 1/1 workload |
| Owner | Payments Team |
| Runbook | Stale telemetry / collector pipeline |

Đây là **trạng thái theo từng signal**. Không ép tất cả thành một badge “Healthy” nếu trace stale nhưng metrics fresh; cần hiển thị phạm vi khả năng chẩn đoán bị suy giảm.

### 19.3. Lifecycle và exception

- Khi preview được tạo: đăng ký kỳ vọng sau deploy/smoke test.
- Khi scale-to-zero: điều chỉnh heartbeat expectation theo desired state.
- Khi batch ngoài lịch: NOT_EXPECTED.
- Khi decommission: ngừng kỳ vọng sau thời điểm có hiệu lực.
- Khi rollout: cho phép grace period để agent/Collector khởi động.
- Khi maintenance: exception có owner, reason, expiry; không silence vô thời hạn.
- Khi service chuyển owner: cập nhật routing nhưng giữ contract history.

## 20. Độ tin cậy của freshness evaluator

Nếu evaluator là thành phần tính state, chính evaluator cũng cần được quan sát.

### 20.1. Theo dõi chính evaluator

- Last successful evaluation timestamp.
- Expected contract count vs evaluated count.
- Evaluation lag/queue depth.
- Query errors/timeouts.
- Registry sync age/version.
- Number of UNKNOWN/STALE/MISSING states.
- State transition errors và stale cache.
- Notification delivery/alert rule evaluation health.

Nếu evaluator không chạy, trạng thái cuối có thể bị giữ lại. Dashboard phải cho biết **state calculated at** và tuổi của evaluation, không coi kết quả cũ là mới.

### 20.2. Fail-safe semantics

- Không lấy stale cached state làm healthy.
- Nếu registry không cập nhật, trạng thái có thể UNKNOWN cho các resource mới hoặc vừa decommission.
- Nếu query backend unavailable, không kết luận source missing.
- Nếu PDP không hoạt động, không nới quyền chỉ để lấy dữ liệu.
- Nếu canary thất bại, đánh dấu pipeline suspect và giữ service behavior state riêng.
- Nếu state computation bị trễ, thông báo last evaluation age.

**UNKNOWN là kết quả hợp lệ** khi hệ thống không đủ bằng chứng. Mục tiêu là nói thật về mức độ chắc chắn, không phải luôn phải tạo một màu xanh/đỏ.

## 21. Kiểm thử freshness, missing-data và recovery

Chỉ test alert rule với metric có giá trị không đủ. Cần tạo tình huống **zero, absent, stale, late, partial, query error và not expected**.

| Tình huống | Kết quả mong đợi | Kiểm chứng |
|---|---|---|
| Heartbeat fresh | FRESH | Event timestamp và ingest age |
| Heartbeat payload cũ nhưng scrape mới | STALE source, scrape fresh | So sánh metric value với sample timestamp |
| Metric value bằng 0 nhưng sample mới | Fresh zero | Không báo missing |
| Không có business traffic, heartbeat fresh | No Traffic, telemetry healthy | Tách business signal/pipeline |
| Heartbeat biến mất ở service active | MISSING sau grace | Expected registry |
| Service preview hết TTL | NOT_EXPECTED | Catalog lifecycle |
| Batch trước deadline | NOT_EXPECTED/WAITING | Schedule registry |
| Batch quá deadline không completion | MISSING/LATE | Scheduler/run metadata |
| Collector queue tăng | DELAYED | Oldest queue age |
| Collector export fail | Pipeline degraded | Export errors/canary |
| Backend ingest fresh nhưng index chậm | Query availability delayed | Ingest vs searchable timestamp |
| Query backend timeout | UNKNOWN | Query health |
| Event tới muộn trong allowed lateness | PARTIAL/PROVISIONAL | Watermark |
| Event tới sau final window | Late event finding | Late-arrival policy |
| Một partition bị kẹt | PARTIAL | Per-partition watermark |
| Clock skew tương lai | Timestamp anomaly | Clock offset validation |
| Clock skew quá khứ | Source age cảnh báo đúng | Observed/ingest comparison |
| Duplicate/replay event | Dedup/reconciliation | Event ID/sequence |
| Synthetic probe fail, app metrics absent | External check failure + telemetry context | Independent probe |
| Synthetic pass nhưng logs stale | Hai state riêng | Dashboard consistency |
| Alert evaluator ngừng chạy | Evaluator stale/UNKNOWN | Last evaluation timestamp |
| Registry sync trễ | UNKNOWN/registry degraded | Version and sync age |
| Sample trở lại sau outage | RECOVERING rồi FRESH | Verification window |
| Sample mới chỉ từ một region | PARTIAL | Coverage state |
| Alert auto-resolve khi series biến mất | Test phải fail | Missing-data semantics |
| Role không có quyền query | Authorization error, không gán MISSING | PEP/PDP status |
| Cache trả state cũ | State age hiển thị hoặc cache invalidation | Cache freshness |
| Rollup tạo từ late data | Provisional/final cập nhật đúng | Watermark and recalculation |

### 21.1. Fault-injection E2E tối thiểu

1. Chặn OTLP export trong staging, xác minh queue/lag/drop và alert platform.
2. Dừng scrape target nhưng giữ workload chạy, xác minh up=0 hoặc target missing.
3. Gửi heartbeat payload cũ trong sample scrape mới.
4. Gửi heartbeat mới nhưng dừng business traffic, xác minh No Traffic chứ không No Data.
5. Tạo timestamp tương lai và quá khứ, kiểm tra skew guard.
6. Đẩy events qua queue với delay có kiểm soát, kiểm tra watermark/allowed lateness.
7. Ngắt một partition, xác minh PARTIAL và đúng owner.
8. Làm backend index chậm trong khi ingest vẫn nhận, kiểm tra ingest vs query freshness.
9. Tắt alert evaluator, xác minh last-evaluation age.
10. Xóa preview theo TTL, xác minh expected signal chuyển NOT_EXPECTED.
11. Chạy batch trước và sau deadline, xác minh missing-state đúng lịch.
12. Phục hồi pipeline nhưng chỉ gửi một sample, xác minh RECOVERING chứ chưa FRESH.
13. Tạo query permission denial, xác minh UNKNOWN/ACCESS_DENIED không bị nhầm MISSING.
14. Dùng canary độc lập khi primary telemetry backend lỗi, xác minh failure-domain separation.

## 22. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Không có sample được hiển thị là 0 | Dashboard tạo healthy giả | Phân biệt zero/empty/stale |
| Một TTL áp cho mọi signal | False positives với batch, false negatives với API | Contract theo workload |
| Chỉ nhìn event timestamp | Nhầm clock skew với pipeline lag | Event/observed/ingest/query times |
| Scrape mới nghĩa là payload mới | Sample lặp lại heartbeat cũ | Đo cả sample timestamp và payload timestamp |
| Dùng business counter làm pipeline heartbeat | Traffic thấp bị báo telemetry outage | Heartbeat độc lập |
| Dùng trace absence để báo service down | Sampling gây false positive | Pipeline health và synthetic |
| Dùng absent query không có expected inventory | Alert service đã decommission | Registry/lifecycle |
| Chỉ nhìn latest timestamp toàn cluster | Partition/region lỗi bị che | Per-partition/per-region coverage |
| Backend ingest thành công nghĩa query được | Index lag không được phát hiện | Searchable timestamp/canary query |
| Metric mất là alert resolved | Che mất pipeline outage | Missing-data state riêng |
| Ép empty vector thành zero | No Data biến thành healthy | State series rõ nghĩa |
| Clock skew không được theo dõi | Freshness/retention sai | Time sync và skew monitoring |
| Late events bị coi là duplicate hoặc bỏ | Completeness sai | Watermark/allowed lateness |
| Batch không có heartbeat ngoài lịch bị page | Alert noise | Schedule-aware expectation |
| Preview hết TTL vẫn bị alert | Noise và owner confusion | Lifecycle-aware registry |
| State evaluator không được monitor | Dashboard giữ trạng thái cũ | Last evaluation age |
| Cache giữ state xanh cũ | Người dùng tin dữ liệu stale | Auth/freshness-aware cache |
| Một sample mới làm state xanh ngay | Recovery giả khi backlog còn | RECOVERING và verification window |
| Chỉ test happy path | Không phát hiện zero/absent/stale | Fault-injection matrix |
| Dashboard không hiển thị timestamp | Không biết dữ liệu cũ đến đâu | Freshness/coverage panel |

## 23. Checklist phát hành freshness contract

Trước khi công bố telemetry profile hoặc golden path mới, hãy xác nhận:

1. **Expected signals:** signal nào bắt buộc cho workload/environment này?
2. **Cadence:** tần suất, max delay, grace period và deadline đã được công bố?
3. **Identity:** service/tenant/env/component/region/partition mapping có đáng tin?
4. **Timestamps:** event, observed, ingest, index/query và evaluator times có phân biệt?
5. **Clock:** nguồn thời gian và clock skew monitoring có sẵn?
6. **Pipeline:** SDK, Collector, queue, gateway, processor, backend và index có freshness metrics?
7. **Independent evidence:** heartbeat, canary, synthetic và backend query check có failure domain phù hợp?
8. **States:** zero, no traffic, delayed, stale, missing, partial, unknown, not expected và recovering được phân biệt?
9. **Lifecycle:** scale-to-zero, preview TTL, decommission, maintenance và batch schedule có được xử lý?
10. **Stream semantics:** watermark, allowed lateness, duplicate/replay và finality có rõ?
11. **Dashboard:** mỗi signal có last timestamp, age, coverage và explanation?
12. **Alerts:** severity, owner, grace, hysteresis, missing-data behavior và recovery window?
13. **SLO:** freshness/timeliness/completeness có mục tiêu và denominator phù hợp?
14. **Access:** query denial không bị nhầm với missing data; tenant scope được bảo vệ?
15. **Reconciliation:** expected registry và observed runtime/telemetry được đối soát?
16. **Evaluator health:** last evaluation, registry sync và query availability được monitor?
17. **Cost:** heartbeat/canary/series không tạo cardinality hoặc ingest vô hạn?
18. **Tests:** có fault-injection cho zero, absent, stale, late, partial, query error và recovery?

### Bài tập thực hành: điều tra dashboard xanh nhưng dữ liệu đã ngừng cập nhật

IDP vận hành **billing-api** production, **invoice-worker** chạy batch lúc 02:00 UTC và preview environments có TTL 48 giờ. Lúc 09:15, dashboard billing-api vẫn hiển thị error rate 0, nhưng logs/metrics ngừng cập nhật từ 09:02. Synthetic probe vẫn PASS; Collector queue oldest age tăng. Invoice-worker chưa có sample trong buổi sáng, còn một preview đã bị decommission từ hôm trước nhưng alert heartbeat vẫn firing.

Hãy giải quyết:

**A — Billing API:** xác định vì sao zero error không có nghĩa service đang khỏe; phân biệt event time, scrape time, ingest time và query time. Đề xuất state riêng cho metrics, logs, traces và synthetic.

**B — Collector:** thiết kế alert DELAYED/STALE/MISSING theo queue age, last export và canary; chỉ rõ owner là Platform Observability hay service team.

**C — Batch worker:** xây expected schedule, deadline, grace period và run-complete signal. Giải thích khi nào là NOT_EXPECTED, khi nào là MISSING.

**D — Preview:** cập nhật expected registry theo TTL/decommission; bảo đảm alert cũ được resolve có căn cứ và không ảnh hưởng service production.

**E — Recovery:** sau khi Collector hoạt động lại, backlog gửi dữ liệu cũ trong 3 phút. Thiết kế RECOVERING, late-arrival handling và điều kiện chuyển FRESH.

**F — Dashboard:** tạo bảng trạng thái gồm FRESHNESS, COVERAGE, LAST EVENT, LAST INGEST, LAST EVALUATION, USER IMPACT và OWNER.

**G — Validation:** viết ít nhất mười test E2E cho zero vs absent, scrape fail, event late, clock skew, partition missing, query timeout, evaluator outage, preview expiry, batch deadline và recovery.

Đầu ra cần có telemetry contract YAML, state machine, ví dụ PromQL cho heartbeat/absent/ingest lag, decision tree cho stale signal, routing matrix và test matrix. Đánh giá thành công khi developer **không thể nhầm dữ liệu cũ với dữ liệu khỏe**, và biết rõ cần xử lý service, telemetry pipeline hay lịch chạy của workload.

**Nhận diện dữ liệu trễ hoặc thiếu là điều kiện để mọi dashboard và SLO có ý nghĩa.** Khi IDP công bố kỳ vọng theo workload, theo dõi riêng event/observed/ingest/query time, đối soát completeness, có heartbeat và canary độc lập, đồng thời hiển thị FRESH/DELAYED/STALE/MISSING/UNKNOWN/NOT_EXPECTED đúng ngữ nghĩa, nền tảng sẽ không tô xanh hệ thống chỉ vì không còn dữ liệu mới. Developer có thể đánh giá đúng mức độ chắc chắn, tìm đúng owner và khôi phục telemetry hoặc dịch vụ dựa trên bằng chứng.
