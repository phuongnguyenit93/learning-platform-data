# Telemetry sampling

Trong chương **Logging và telemetry** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **Telemetry sampling** là việc chọn có chủ đích một phần tín hiệu quan sát (*observability signals*) để thu thập, xử lý, chuyển đi hoặc lưu lại nhằm trả lời các câu hỏi về hiệu năng, độ ổn định và sự cố với mức dữ liệu và chi phí hợp lý. Trong phạm vi module về **phân loại và tối thiểu hóa dữ liệu**, sampling cần được đặt cạnh việc kiểm kê, gắn nhãn nhạy cảm, giới hạn mục đích, masking, retention, deletion và bảo vệ log/bản sao/test data trong toàn bộ vòng đời.

Một dịch vụ giao hàng xử lý hàng triệu HTTP requests có thể chọn giữ một tỷ lệ nhỏ distributed traces thành công, nhưng ưu tiên những request có lỗi hoặc rất chậm. Cách đó tiết kiệm collector load, network egress và storage. Tuy nhiên, nếu ứng dụng đã gắn số điện thoại, địa chỉ giao hàng, raw request body hoặc access token vào span/log trước khi quyết định loại trace, dữ liệu nhạy cảm **đã có thể đi vào bộ nhớ, queue hoặc hệ thống khác**. **Sampling không phải masking, anonymization hay authorization** và không hợp thức hóa việc thu thập sai mục đích.

Những con số, giới hạn và tên cấu hình trong bài là ví dụ phục vụ học tập, không phải mặc định an toàn cho mọi hệ thống. Data owner, Security/Privacy và các đội phụ trách observability phải xác định nghĩa vụ, mục đích, retention và nơi nhận phù hợp với bối cảnh thật.

> **Nguyên tắc:** **Không tạo telemetry chứa dữ liệu thừa → dùng field allowlist/sanitization sớm → chỉ lấy mẫu những signals được phép lấy mẫu → kiểm soát đường truyền, nơi nhận, truy cập, retention và xóa.** Đối với sự kiện audit/an ninh mà chính sách yêu cầu ghi đầy đủ, cần một cơ chế đáng tin cậy riêng, không loại ngẫu nhiên như traces chẩn đoán.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt logs, metrics, traces, profiles, business events, audit events và session telemetry.
2. So sánh **filtering, redaction, aggregation, sampling, rate limiting, retention và deletion**.
3. Thiết kế **head sampling, tail sampling, probabilistic, deterministic/hash, rate-based, adaptive, stratified và priority sampling**.
4. Xác định **điểm lấy mẫu trước/sau exporter** và nguy cơ dữ liệu đã rời trust boundary dù trace bị drop.
5. Hiểu **trace context/parent propagation**, sampling decisions xuyên microservices, buffer và late spans.
6. Phân biệt **mẫu thống kê đại diện** với tập traces ưu tiên lỗi, biết cách diễn giải sampling rate và bias.
7. Thiết kế telemetry schema theo **purpose, C/I/A, label, tenant, field-level restrictions và obligations**.
8. Tách security audit bắt buộc khỏi debug/observability sampling.
9. Cấu hình minh họa bằng **YAML, Java/Spring Boot, SQL, JSON, pseudocode và Mermaid**.
10. Hạn chế **high-cardinality labels, raw URL, headers, PII, credentials, tracing baggage và log bodies**.
11. Quản lý buffer, exporter, telemetry vendor, logs, backup, test, TTL, deletion và incident mode.
12. Kiểm thử sampling correctness, pipeline coverage, privacy regressions và hiệu quả vận hành.

## 2. Bản chất telemetry và nguy cơ dữ liệu nhạy cảm

| Signal | Ví dụ | Bề mặt rủi ro |
|---|---|---|
| **Log** | Request failed, exception summary | Stack traces, SQL params, raw body và token |
| **Distributed trace** | Spans HTTP → DB → Kafka | Headers, URL, baggage, attributes và links |
| **Metric** | Request count, latency histogram | Labels chứa email, phone hoặc ID một người |
| **Profile** | CPU/heap allocations | Stack/class/object strings có thể nhạy cảm |
| **Business event** | Giao hàng thành công | Contact, time/location, tenant |
| **Security audit** | Thay đổi quyền truy cập | Identity, resource, action, outcome cần bảo vệ |
| **Session diagnostics** | Session replay/screenshots | Form fields, người dùng và nội dung ảnh |
| **AI telemetry** | Prompt/tool/retrieval spans | Prompt/context, tài liệu nhạy cảm, provider recipient |
| **Synthetic probes** | Health check/canary requests | Test headers, endpoints hoặc tokens |

### 2.1. Không đánh đồng mục đích các loại signal

Latency histogram có thể cần route template và status code, nhưng không cần full recipient_phone. Audit một thay đổi quyền có thể cần actorRef, resourceRef và decisionRef theo scope. Một business event có thể là nguồn giao dịch được giữ theo nghĩa vụ riêng. Cùng ghi vào “telemetry backend” không tạo cùng quyền lấy mẫu hoặc thời hạn giữ.

### 2.2. Identifier gián tiếp vẫn có thể nhạy cảm

Opaque orderRef, traceId, tenantId, IP address, location và correlation IDs có thể liên kết tới cá nhân. Hash hay masked values không tự là dữ liệu vô danh. Giữ classification/provenance thích hợp.

### 2.3. Exception path thường khó kiểm soát

Một lỗi có thể tự đưa user input vào message, JDBC query string, HTTP query parameters hoặc APM breadcrumbs. Cần safe error categories và cố ý không log raw values; sample ít hơn không làm thông tin sai mục đích trở nên hợp lệ.

## 3. Sampling khác gì so với các kỹ thuật tối thiểu hóa?

| Cơ chế | Tác động | Không tự bảo đảm |
|---|---|---|
| Projection/allowlist | Chỉ tạo fields được duyệt | Fields còn lại không còn nhạy cảm |
| Redaction/masking | Loại/che một phần raw content | Raw đã không vào upstream queues |
| Filtering | Loại event/attribute theo predicate | Các kênh khác không ghi lại |
| Sampling | Chọn một phần observations | Mẫu được giữ không chứa PII |
| Aggregation | Tổng hợp counters/distributions | Không thể suy ngược nhóm nhỏ |
| Rate limiting | Bảo vệ quota/throughput | Mẫu thống kê đại diện |
| Deduplication | Giảm records trùng lặp | Giữ được mọi sự kiện hiếm |
| Retention | Định thời hạn giữ | Không thu quá mục đích ban đầu |
| Deletion | Xử lý bản sao hết quyền giữ | Bản đã gửi/backup tự biến mất |
| Authorization | Quy định ai được làm gì | Giảm lượng raw được tạo tự động |

### 3.1. Sampling không thay field-level protection

Một trace giữ lại trong 1% có raw phone vẫn cần bảo vệ như dữ liệu nhạy cảm. Nếu không được phép ghi phone vào telemetry thì phải **loại tại nguồn**, không chỉ giảm xác suất.

### 3.2. Cơ chế kết hợp

Luồng hợp lý thường là **không tạo raw body → allowlist attributes → sanitize → sample eligible diagnostics → batch/export → RBAC/ABAC → retention/deletion**. Những audit events phải đầy đủ có pipeline riêng, vẫn field-minimized và bảo vệ đầy đủ.

## 4. Các câu hỏi trước khi chọn tỷ lệ sample

Không nên đặt tỷ lệ 10% theo cảm tính. Trước tiên định nghĩa:

- Mục đích: performance, fault diagnosis, capacity planning, security investigation hay mandatory audit?
- Loại signal nào có thể sample? Loại nào cần đầy đủ?
- Owner, reviewer, người nhận và nhà cung cấp xử lý là ai?
- Những fields/labels nào cần? Những fields nào không được phép?
- Cần tỷ lệ lỗi tổng thể hay các trace điển hình để debug?
- Độ trễ phát hiện, acceptable loss và độ tin cậy dự kiến?
- Phân chia theo service, route, environment, region, tenant scope?
- Retention schedule, legal hold và dữ liệu backup áp dụng thế nào?
- Khi sampler quá tải hoặc bị tắt, drop policy là gì?
- Tracing SDK, collector và exporter nào có thể ghi raw vào nơi khác?
- Cơ chế kiểm tra privacy, sampling fairness và thống kê nào được duyệt?

### 4.1. Ví dụ hợp đồng telemetry

~~~yaml
telemetry_contract:
  name: order-api-latency
  purpose: request_performance_diagnostics
  owner_role: platform_observability_owner
  signal_types: [trace, metric]
  allowed_attributes:
    - service.name
    - http.route_template
    - http.status_code
    - duration_ms
    - error.category
  forbidden_attributes:
    - raw_request_body
    - authorization_header
    - recipient_phone
    - full_shipping_address
    - payment_credential
    - session_cookie
  sampling_policy_ref: ORDER-TRACE-SAMPLE-DEMO
  retention_schedule_ref: APPROVED_OBSERVABILITY_RETENTION
  approved_recipient: controlled_observability_backend
  access_profile: operations_with_purpose
~~~

Cấu hình trên là **policy mẫu**, không phải cú pháp chuẩn của một SDK hay vendor.

## 5. Đặt sampler ở đâu trong telemetry pipeline?

~~~mermaid
flowchart TD
    A["Business service / sensitive data"] --> B["Instrumentation contract"]
    B --> C["Allowlist and early sanitization"]
    C --> D["Local tracing SDK"]
    D --> E{"Head sampling"}
    E -->|Drop| F["No downstream trace export"]
    E -->|Keep| G["Collector / bounded queue"]
    G --> H["Optional tail decision"]
    H -->|Keep| I["Approved exporter and backend"]
    H -->|Drop| J["Release temporary trace buffer"]
    I --> K["Access controls + retention + deletion"]
    B --> L["Independent required audit pipeline"]
    L --> M["Audit controls: completeness and integrity"]
    C --> N["Safe aggregate metrics"]
    N --> O["Controlled metrics backend"]
~~~

### 5.1. SDK head sampler

Có thể giảm network/collector load từ nguồn nhưng vẫn có khả năng ứng dụng/instrumentation đã đọc fields trước khi quyết định. Kiểm tra nơi tạo attributes, span processor, log appenders và other exporters.

### 5.2. Local/edge collector sampler

Giảm dữ liệu gửi đi xa hơn, nhưng telemetry đã tới local agent/queue và có thể còn trên disk. Giữ local buffers có scope và retention.

### 5.3. Central tail sampler

Có context của nhiều spans, nhưng raw spans thường đã rời service và được buffer trong collector. Nếu collector/vendor nằm ngoài approved data boundary, drop ở tail là **quá muộn** để ngăn chia sẻ dữ liệu thô.

### 5.4. Backend/query sampling

Một dashboard chỉ hiển thị mẫu không ngăn backend đã ingest/index raw. Phân biệt reduction at source và reduction of presentation.

### 5.5. Audit và security signals

Sự kiện audit cần đầy đủ theo policy không nên phụ thuộc trace sampled flag; đi qua pipeline độc lập có completeness monitoring, access, tamper controls và retention phù hợp.

## 6. Bảng so sánh các chiến lược sampling

| Phương pháp | Khi quyết định | Lợi ích | Rủi ro/giới hạn |
|---|---|---|---|
| Bernoulli random | Theo xác suất mỗi eligible event | Dễ ước lượng nếu đúng giả định | Bỏ sót rare events |
| Head-based | Khi trace bắt đầu | Giảm overhead sớm | Không biết kết quả cuối |
| Tail-based | Sau một decision window | Ưu tiên lỗi/slow traces | Buffer, latency, raw collector exposure |
| Deterministic/hash | Dựa trên trace ID/seed | Nhất quán giữa spans | Bias nếu ID kém chất lượng |
| Rate-limit | Giới hạn N events/time | Chống overload | Tỉ lệ giữ phụ thuộc tải |
| Reservoir | Chọn n samples từ stream/window | Bounded memory | Window và inclusion semantics quan trọng |
| Stratified | Chia route/error/service groups | Giữ coverage nhóm hiếm | Cần trọng số |
| Priority | Giữ event theo severity/risk | Debug tốt | Không đại diện tổng thể |
| Adaptive | Tự thay p theo traffic | Linh hoạt chi phí | So sánh thời gian dễ sai |
| Systematic every k-th | Theo thứ tự stream | Dễ cài | Có thể đồng pha chu kỳ |
| Hybrid | Kết hợp nhiều chính sách | Cân bằng câu hỏi | Double sampling, khó tính xác suất |

### 6.1. Chọn theo mục tiêu

Muốn tính error rate tổng thể cần counters/denominators tin cậy hoặc một mẫu xác suất có trọng số. Muốn có trace để debug lỗi hiếm cần error-aware sampling. Muốn phục vụ điều tra truy cập privileged bắt buộc thì cần audit coverage theo policy, không lấy mẫu ngẫu nhiên và hy vọng bắt được sự kiện.

## 7. Bernoulli probabilistic sampling

Mỗi eligible event có biến chỉ thị giữ mẫu \(I_i\) với xác suất \(p_i\). Nếu tất cả cùng xác suất \(p\) và độc lập:

\[
E[n]=Np
\]

\(N\) là tổng số eligible observations, \(n\) là số được giữ.

### 7.1. Ví dụ

Với 1.000.000 trace roots và \(p=0.05\), kỳ vọng giữ 50.000 root traces. Không đảm bảo chính xác 50.000; kích thước lưu thực còn phụ thuộc spans/bytes mỗi trace.

### 7.2. Rare event miss probability

Với \(k\) rare events độc lập, mỗi event giữ xác suất \(p\):

\[
P(\text{không giữ event nào})=(1-p)^k
\]

Nếu chỉ có 10 lỗi và \(p=0.01\), khả năng không có một trace lỗi nào xấp xỉ 90,4%. Một trace sampler 1% **không thể là cơ chế bảo đảm phát hiện mọi lỗi**.

### 7.3. Giả định independence

TraceId-based sampling có cùng quyết định cho mọi spans của trace; tail sampling có điều kiện trên lỗi, latency. Không được áp công thức Bernoulli độc lập như thể mọi span đều random độc lập.

### 7.4. Sampling rate không là privacy guarantee

Dù p rất nhỏ, mọi mẫu được giữ vẫn phải có purpose, label, access, retention và data minimization tương ứng.

## 8. Head-based trace sampling

Head sampling đưa ra quyết định ở đầu trace, dựa trên trace ID, parent decision hoặc metadata hợp lệ đã sẵn có.

### 8.1. Điểm mạnh

- Giảm số spans xuống collector sớm.
- Dễ dự tính load hơn tail sampling có buffer.
- Có thể dùng parent-based trace consistency.
- Hữu ích khi lượng traffic thành công rất cao.

### 8.2. Điểm yếu

- Chưa biết 500 error hoặc slow response sẽ xuất hiện sau đó.
- Error hiếm có thể ở trace bị drop.
- Instrumentation khác vẫn có thể log raw ở đường riêng.
- Parent sampling có thể phụ thuộc upstream trust boundary.
- Chỉ chọn trace root phù hợp; không nên tính mỗi span là independent sample.

### 8.3. Parent-based propagation

Downstream có thể kế thừa sampled flag từ parent để trace có ngữ cảnh nhất quán. Nhưng **remote sampled flag không cấp quyền ghi raw fields** và không thay authorization. Cần sanitize và enforce policy khi crossing trust boundary.

### 8.4. Sampling không đồng nghĩa instrumentation chưa đọc dữ liệu

Có SDK/appender/collector tạo thông tin trước khi biết flag; phải kiểm tra thực tế code/versions và đảm bảo trường cấm không được ghi ngay từ điểm sinh.

## 9. Tail-based trace sampling

Tail sampling ra quyết định sau khi đã thấy một phần/toàn bộ trace trong decision window: lỗi, latency, service hoặc approved attributes.

### 9.1. Dùng khi nào?

- Cần nhiều trace 5xx hoặc exception categories.
- Cần slow traces vượt ngưỡng.
- Cần ưu tiên transaction quan trọng theo policy.
- Muốn giữ một tỷ lệ nhỏ successful traces cho baseline.

### 9.2. Chi phí và giới hạn

- Collector phải nhận và buffer spans trước khi drop.
- Memory/queue/disk buffers có thể giữ dữ liệu nhạy cảm.
- Spans tới muộn có thể không có trong lúc quyết định.
- Collector sharding không nhất quán có thể làm trace phân tán.
- Khi collector quá tải, tail decisions thiếu coverage hoặc buffer eviction.
- Tail output thiên về lỗi nếu ưu tiên lỗi; không tự là mẫu đại diện.

### 9.3. Privacy-first interpretation

Nếu raw token đã được gửi tới vendor collector, tail drop không khiến token chưa từng vượt boundary. Cần allowlist/redaction tại instrumentation/edge trước truyền.

### 9.4. Không gán error rate từ tail sample count

Giữ 100% errors và 1% successes sẽ làm tỉ lệ lỗi trong traces giữ tăng mạnh so với traffic thật. Dùng metric counters/histograms đầy đủ hoặc tính trọng số từ inclusion probabilities đã biết.

## 10. Deterministic sampling bằng hash

Một cách là hash một trace ID đủ ngẫu nhiên thành số trong [0,1), giữ nếu nhỏ hơn \(p\).

### 10.1. Lợi ích

- Các spans có thể được chọn cùng một quyết định khi dùng cùng trace ID.
- Tái hiện được sample decision phục vụ debug và rollout.
- Giảm dependency vào random generator state giữa instances.

### 10.2. Điều kiện cần

Trace IDs phải đủ entropy; thuật toán hash, seed, xử lý numeric unsigned và threshold phải nhất quán. Đừng tạo trace IDs trực tiếp từ phone/email/customer ID.

### 10.3. Sampling theo user ID có thể gây bias

Nếu lựa chọn một nhóm khách cố định, họ bị theo dõi lặp lại, làm tăng linkability và không đại diện cho các khách ngoài nhóm. Chỉ dùng khi có purpose/authority đặc biệt, ưu tiên root trace sampling nếu phù hợp.

### 10.4. Hash không thay confidentiality

Trace ID/seed, dù không phải raw phone, vẫn có thể liên kết qua dịch vụ. Tránh metrics labels ghi ID của từng cá nhân; retention và access vẫn áp dụng.

## 11. Rate-based và reservoir sampling

Một rate limiter giới hạn số events gửi qua một kênh trong mỗi interval; reservoir giữ một lượng mẫu giới hạn trong một window.

### 11.1. Rate limiting

Có thể giới hạn 100 debug events/s từ một category, bảo vệ CPU/network/queue khi error storm. Nhưng khi traffic tăng mạnh, inclusion probability giảm, vì vậy số log được giữ **không cho biết số sự kiện thật**.

### 11.2. Reservoir

Reservoir có thể cho mẫu gần đồng đều trong stream hữu hạn nếu triển khai đúng, nhưng trên infinite stream phải xác định window/rotation. Không tự giữ đúng n mà không tính age/lifetime của buffer.

### 11.3. Resource guardrails

Rate, memory, disk, retry queue và concurrent exporters cần bounded. Dừng debug sampling không được khiến mandatory audit bị drop theo cùng một budget.

### 11.4. Không dùng raw identifiers làm key mặc định

Per-tenant quotas có thể cần cho fairness nhưng identity/tenant vẫn phải được bảo vệ; không ghi customerId hoặc phone vào labels/logs chỉ để rate-limit.

## 12. Stratified và priority sampling

Stratified sampling chia các lớp như route, status, service, environment, tenant tier hoặc latency band; priority sampling giữ các trường hợp có diagnostic value cao.

| Nhóm | Policy minh họa | Mục đích |
|---|---|---|
| HTTP 2xx thông thường | Trace 1% | Baseline |
| 5xx | Giữ nhiều hơn trong budget | Debug error |
| Latency cao | Tail review | Outlier |
| Health check | Bỏ hoặc sampling rất thấp | Giảm noise |
| Business-critical route | Sampling plan riêng | Availability |
| Authorization failure audit | Audit pipeline đầy đủ theo policy | Evidence |
| Synthetic canary | Cấu hình được kiểm chứng | Coverage tests |

### 12.1. Tỷ lệ chỉ là ví dụ

Số 1%, 10% hay 100% không phải mặc định. Risk, volume, SLO, vendor/data location và retention quyết định cấu hình.

### 12.2. Event có thể nằm trong nhiều nhóm

Một slow 5xx ở business-critical route; cần rõ rule precedence và inclusion probability cuối. Không nhân ngẫu nhiên nhiều filters rồi tuyên bố một tỷ lệ không được kiểm chứng.

### 12.3. Độ đại diện

Oversample lỗi làm dashboard trace count không phản ánh traffic distribution. Muốn ước lượng tổng thể, lưu sampling policy/stratum và probabilities hoặc dùng metrics độc lập.

### 12.4. Nhóm nhỏ có thể tiết lộ hành vi

Một stratum theo khách hay location rất hẹp có khả năng inference/linkability; tránh phân quyền dashboard rộng hoặc metric labels xác định người dùng.

## 13. Adaptive sampling

Adaptive sampler điều chỉnh tỷ lệ theo load, error patterns, backlog, memory hoặc incident status để giữ diagnostic value trong budget.

### 13.1. Tín hiệu điều chỉnh

- Collector queue depth, memory and dropped spans.
- Incoming traces/sec và bytes/sec.
- Service error rate hoặc SLO burn từ counters an toàn.
- Coverage từng route/error class.
- Network/storage budget và provider quotas.
- Ingestion latency và overload thresholds.

### 13.2. Thay đổi rate phải được ghi lại

Nếu hôm qua p=0.1 và hôm nay p=0.01, số traces giảm 10 lần không có nghĩa request traffic giảm. Lưu effective p, policy version, start/end time và sampling decision basis.

### 13.3. Incident mode cũng có guardrails

Khi bật high sampling, không tự bật full HTTP bodies hoặc secrets vào traces. Giữ field allowlists, access/retention và scope, giới hạn thời gian, có approval và rollback.

### 13.4. Tránh feedback loop

Nếu adaptive sampler giảm traces khi traffic cao, dashboard dựa trên traces có thể đánh giá traffic giảm rồi tăng sampling sai. Dùng unsampled aggregate counters/metrics hoặc independent control signals để điều khiển.

## 14. Logs sampling: chọn đúng loại log

Logs không có giá trị và nghĩa vụ giống nhau.

### 14.1. Có thể xem xét sampling

- Repetitive debug from healthy requests.
- Request summaries khi đã có counters đầy đủ.
- Lặp lại health checks.
- Noise warnings có safe category và alert counters.

### 14.2. Không nên loại ngẫu nhiên các sự kiện cần đầy đủ

- Privileged access/permission changes.
- Sensitive-data access audit theo nghĩa vụ cụ thể.
- Legal hold hoặc retention policy changes.
- Xác nhận deletion/disposition quan trọng.
- Security configuration mutations.
- Các hồ sơ nghiệp vụ cần toàn vẹn theo approved record schedule.

Sự kiện nào bắt buộc phụ thuộc chính sách/hợp đồng/quy định áp dụng, **không có một danh sách pháp lý chung**. Tách audit logs có schema tối thiểu và integrity controls khỏi debug stream.

### 14.3. Error storms

Có thể giữ bounded error exemplars nhưng counters/alerts cần phản ánh số lỗi đầy đủ. Nếu chỉ giữ 1 lỗi/giây, dashboard phải biết đã drop/aggregate bao nhiêu.

### 14.4. Không lấy mẫu như một cách hợp thức hóa raw body

Nếu log raw authentication header trái policy, lấy mẫu 0,1% vẫn sai; phải sửa logging tại nguồn.

## 15. Metrics: aggregation không đồng nghĩa sampling

Counters và histograms có thể cập nhật cho mọi request rồi phát aggregate theo chu kỳ. Điều này thường tốt cho SLO/error rate hơn extrapolate từ traces đã ưu tiên lỗi.

### 15.1. Metrics an toàn

- service.name, route template, bounded status category.
- Environment, region ở độ hạt được duyệt.
- Operation class và error code không chứa raw user input.
- Aggregated request count và latency histogram.

### 15.2. High-cardinality labels

Không gắn raw customer email, phone, full URL query, session token, orderRef vào metric dimensions không cần. Cardinality tăng chi phí và có thể biến backend metrics thành index người dùng. Ngay cả tenant ID đôi khi cần giới hạn quyền/aggregation.

### 15.3. Metric sampling và profiling

Một số metric collectors có sampling interval, scrape/drop hoặc profiling periodic. Cần biết denominator/time window và phương pháp aggregation trước khi diễn giải.

### 15.4. Exemplars

Histogram có thể liên kết một trace exemplar. Trace ID vẫn là correlation metadata; giao diện phải kiểm tra quyền, trạng thái hết hạn và không mở raw trace nếu người xem không có scope.

## 16. Audit completeness và data minimization đồng thời

**Không sample audit bắt buộc** không có nghĩa ghi toàn bộ payload. Thiết kế audit phải **đầy đủ về events được quy định**, nhưng **tối thiểu về fields**.

### 16.1. Audit schema an toàn

Một audit event có thể chứa actorRef, resourceRef, tenantRef, action, purposeRef, decision, policyVersion, eventAt và correlationRef. Tránh raw passwords, tokens, phone, full request body và nội dung tài liệu nếu không cần.

### 16.2. Tính toàn vẹn và sẵn sàng

Audit pipeline cần quản lý retry, durability, ordering khi cần, anti-tamper controls và alert mất events, độc lập với quotas của debug sampling. Có thể mất log do outages; việc "không sample" vẫn cần kiểm chứng completeness.

### 16.3. Audit không phải nơi chứa bản sao vô hạn

Giữ theo retention/hold được duyệt, quyền hẹp, storage/backup controls và deletion, không dùng lý do “security” để giữ raw telemetry vô thời hạn.

## 17. Trace context, baggage và liên kết xuyên dịch vụ

Một distributed trace có thể đi qua API gateway, Spring Boot service, database client, message broker và service downstream. Sampling decision muốn nhất quán phải hiểu **trace context**.

### 17.1. Trace ID, span ID và sampled flag

Trace ID liên kết các spans của một request. Span ID xác định span cụ thể. Sampled flag trong trace context biểu thị quyết định/ý định lấy mẫu theo cơ chế propagation; **không phải permission hoặc classification**. Một request từ ngoài có sampled flag không làm mọi trường của request được phép đi vào telemetry.

### 17.2. Parent-based policy

Thông thường root sampler quyết định có sample trace không; downstream sử dụng parent context để giữ trace nhất quán. Tuy nhiên, khi crossing trust boundary có thể cần chính sách riêng cho remote parent, tránh việc client kiểm soát chi phí giám sát hoặc đưa raw attributes vào một collector không phù hợp.

### 17.3. Baggage không phải chỗ chứa mọi thông tin nghiệp vụ

Baggage có thể được lan truyền qua HTTP/gRPC/messaging và vượt nhiều services. Không đưa phone, email, address, token, credit data hoặc customer profile vào baggage. Có thể dùng một correlation reference được đánh giá, nhưng cũng phải xem linkability, exposure và TTL.

### 17.4. Async messaging

Một message được publish từ sampled trace có thể được xử lý sau bởi nhiều consumers. Cần xác định linking semantics, parent extraction, queue delay, sampling decision tại consumer và thời hạn. Không coi một message có trace context là quyền đọc raw payload.

### 17.5. Traces thiếu spans có thể do nhiều nguyên nhân

Head drop, tail buffer timeout, late spans, network loss, exporter error và partial instrumentation đều dẫn tới trace incomplete. Không tự chẩn đoán “dịch vụ downstream không chạy” khi chỉ nhìn không có span.

## 18. Sampling quyết định trên root trace, span hay event?

**Đơn vị lấy mẫu** thay đổi ý nghĩa thống kê và diagnostic quality.

| Đơn vị | Mô tả | Điểm cần nhớ |
|---|---|---|
| Root trace | Giữ/bỏ cả trace theo root decision | Phù hợp trace context |
| Span | Giữ từng span độc lập | Có thể làm đứt cấu trúc trace |
| Log event | Mỗi log message có decision | Logs cùng request có thể không đồng bộ |
| Request summary | Chỉ giữ một event cuối request | Không thay toàn distributed trace |
| Session | Chọn một phiên dùng ứng dụng | Cần privacy/consent/context phù hợp |
| Host profiling sample | Chọn theo time interval | Không đại diện number of requests |
| Metric observation | Chọn measurement trước aggregate | Phải biết weights/denominator |

### 18.1. Không nhân xác suất của spans như thể các spans độc lập

Nếu trace giữ 10% và có 20 spans, không thể nói xác suất mỗi trace có đủ spans bằng \(0.1^{20}\) nếu spans cùng kế thừa quyết định của trace. Phải hiểu mechanism thực.

### 18.2. Trace root count khác span count

Có thể một trace giữ 50 spans, một trace khác 2 spans. “Giữ 5% spans” không tương đương “giữ 5% requests”. Khi tính chi phí và coverage cần unit rõ.

### 18.3. Logs-to-trace correlation

Nếu log sample độc lập và trace sample độc lập, nhiều logs sẽ liên kết tới trace không được giữ. Có thể ghi traceId an toàn và sampling metadata để hiểu correlation, nhưng không tự tăng log sampling cho mọi event bắt buộc.

## 19. Trọng số thống kê và ước lượng tổng thể

Khi sample xác suất đúng và có biết inclusion probability \(p_i>0\) của mỗi eligible event, có thể ước lượng một số tổng theo **inverse probability weighting**.

### 19.1. Horvitz–Thompson estimator

Với biến \(y_i\) của event \(i\), tổng được ước lượng:

\[
\widehat{Y}=\sum_{i\in S}\frac{y_i}{p_i}
\]

Nếu \(y_i=1\), có thể ước lượng tổng số events. Nếu chỉ có một tỷ lệ \(p\), \(\widehat{N}=n/p\). Đây là kết quả dựa trên sampling design; không tự hợp lệ cho rate limiting không biết xác suất hoặc tail decisions có bias.

### 19.2. Ví dụ

100 sampled successful traces từ một stratum có \(p=0.02\) có thể đại diện kỳ vọng cho khoảng 5.000 eligible successful requests, **nếu** trace roots là population unit đúng, xác suất áp cho mọi root trong stratum và không có missing/exporter loss khác.

### 19.3. Ước lượng tỷ lệ

Một tỷ lệ như error rate cần numerator và denominator tương thích. Nếu errors sample 100% và successes sample 1%, không được tính errors/total_sampled. Có thể dùng weighted sums hoặc full request/error metric counters, với kiểm tra assumptions.

### 19.4. Công thức variance trong trường hợp đơn giản

Với \(N\) biến độc lập Bernoulli(p) và total count estimator \(n/p\):

\[
\operatorname{Var}(n/p)=N\frac{1-p}{p}
\]

Nếu không biết \(N\), cần ước lượng variance phù hợp; với tail/stratified/cluster sampling dùng thiết kế riêng. Không coi formula này áp cho mọi hệ thống.

### 19.5. Confidence intervals cần ghi rõ assumption

Một dashboard “P95 ước lượng từ traces sampled” có sai số phụ thuộc inclusion, trọng số, traffic burst và missing spans. Không tự hiển thị độ chính xác cao khi chỉ có vài samples.

## 20. Bias trong tail/priority/adaptive sampling

Sampling có điều kiện trên outcome tạo **selection bias**, đôi khi rất hữu ích để debug nhưng không phù hợp thống kê tổng thể.

### 20.1. Ví dụ oversample lỗi

Giả sử hệ thống có 100.000 requests, 1.000 lỗi (1%), 99.000 thành công. Nếu giữ toàn lỗi và 1% thành công, sample dự kiến gồm 1.000 lỗi + 990 thành công. Error fraction trong traces giữ xấp xỉ 50,3%, khác tỷ lệ thật 1%.

### 20.2. “Không thấy lỗi” không chứng minh không lỗi

Head sampler 1% có thể bỏ mọi rare error. Tail sampler nếu collector mất spans hoặc không có status cuối cũng có thể không giữ trace. Dùng counters/alerts độc lập có coverage đã kiểm chứng.

### 20.3. Adaptive policy thay đổi theo thời gian

Nếu p thay theo load, count/p với một p trung bình có thể sai. Ghi effective p hoặc policy version/window/stratum trên sample metadata; không ghi quá nhiều raw identifying attributes để phục vụ thống kê.

### 20.4. Missing-not-at-random

Error storms có thể làm collector đầy queue, khiến dropped spans có xu hướng tập trung đúng lúc sự cố. Sample quan sát được không còn đại diện theo random mechanism. Phải theo dõi collector drop/eviction để biết giới hạn.

### 20.5. Dashboard gắn nhãn đúng

Hiển thị “sampled traces retained”, “estimated requests”, “full metric counters” thành các chỉ số khác nhau, không dùng cùng tên “requests” nếu nguồn/độ tin cậy khác.

## 21. Sampling cho service-level objectives (SLO)

SLO latency/error rate đòi dữ liệu có ý nghĩa về **eligible traffic và denominator**. Sampling traces thường hữu ích để chẩn đoán vì sao SLO xấu, nhưng không nhất thiết là nguồn chính tính SLI.

### 21.1. Metrics làm nền

Dùng counters/histograms an toàn và được thu đầy đủ hoặc method đo được kiểm chứng để tính availability, request error ratio và latency distribution. Loại health checks/non-user traffic theo SLI contract chứ không chỉ theo sampler.

### 21.2. Traces hỗ trợ explainability

Khi error rate tăng, sampled traces của error class giúp tìm slow dependency, exception category và span path. Không cần gắn full customer profile để debug latency.

### 21.3. Low-volume routes

Route ít traffic có thể không có trace nào với head sampling thấp. Dùng stratified/minimum coverage policy hoặc synthetic tests theo purpose, không tự tăng raw payload capture.

### 21.4. SLO và quota không mâu thuẫn nếu phân lớp

Không dùng một storage quota duy nhất làm mất cả metrics, traces và audit. Phân budget/priority theo functional requirement.

## 22. Sampling theo tenant, region và fairness

Một tenant traffic lớn có thể chiếm toàn collector budget khiến tenant nhỏ không được quan sát, trong khi dữ liệu tenant lớn bị lưu nhiều hơn.

### 22.1. Sampling fairness

Có thể phân tầng theo tenant class, route hoặc workload, đặt quota tối thiểu/tối đa theo risk và data purpose. Tuy nhiên không bật arbitrary per-customer telemetry nếu không có thẩm quyền.

### 22.2. Multi-tenant isolation

Từ instrumentation đến collector/backend cần tách tenant scope và quyền query. Sampling không thay tenant-level authorization. Một trace của tenant A không được xem bởi operator/tenant B chỉ vì chung backend.

### 22.3. Key cardinality

Không dùng raw tenant IDs như public metric labels nếu có thể dẫn tới leakage; dùng approved dimensions hoặc scoped labels. Với tracing có thể cần tenantRef để xác minh quyền, nhưng nó là controlled metadata.

### 22.4. Region/data residency

Trước khi gửi telemetry sang centralized vendor phải đánh giá location/provider/recipient và classification. Tail sampling đặt ở vendor có thể đến quá muộn để hạn chế export sensitive raw attributes.

## 23. Confidentiality và bảo vệ fields trước sampling

Việc nên làm nhất là **giảm attributes tại instrumentation** trước khi sample.

### 23.1. Những trường thường phải hạn chế nghiêm ngặt

- Authorization, Cookie, Set-Cookie headers.
- Access tokens, API keys, client secrets, passwords.
- Payment credential và thông tin tài chính nhạy cảm.
- Recipient phone, email, full address, identity documents.
- Raw JSON/body, multipart uploads, request/response attachments.
- SQL bind values, database query literals chứa user input.
- Full URLs có query parameters hoặc path chứa IDs.
- Exception messages không kiểm soát.
- AI prompts/retrieved docs/tool outputs có dữ liệu người dùng.
- Session replay keystrokes, images, forms.

### 23.2. Thay bằng field an toàn hơn

| Không nên ghi mặc định | Thay thế cho purpose chẩn đoán |
|---|---|
| Raw HTTP URL có phone/query | Route template được duyệt |
| Authorization header | Auth decision category/status |
| Full SQL query có literals | Sanitized statement category/query name |
| Customer name/phone | Controlled opaque reference nếu thực sự cần |
| Raw request/response JSON | Payload size, schema version, error code |
| Shipping address | Region coarse-grained nếu purpose cần |
| Unbounded exception text | Bounded error category/class |
| Prompt raw | Model operation category, duration, token counts |
| Body of failed upload | File size/type và validation status |

### 23.3. Redaction phải có default deny cho trường mới

Schema thay đổi có thể sinh field mới trong JSON auto-instrumentation. Nếu dùng blacklist, field mới dễ lọt. Ưu tiên allowlist và contract tests; Unknown labels được review trước khi phát hành.

### 23.4. Không coi regex redaction là hoàn hảo

Regex có thể bỏ qua Unicode, encodings, nested JSON, images, encrypted files, secret formats hoặc rare cases. Redaction nên được thử với synthetic canaries và defense in depth, không thay source field omission.

## 24. Java/Spring Boot: instrumentation an toàn bằng structured fields

Trong Spring Boot, code nên log **category và correlation reference đã đánh giá**, không stringify toàn request object.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public final class SafeOrderTelemetry {
    private static final Logger log =
        LoggerFactory.getLogger(SafeOrderTelemetry.class);

    public void recordLookupResult(
        String operationCategory,
        String httpRouteTemplate,
        String resultCategory,
        long durationMillis
    ) {
        // Inputs must be bounded or chosen from approved enums,
        // not arbitrary user-controlled values.
        String op = allowedOperation(operationCategory);
        String route = allowedRoute(httpRouteTemplate);
        String result = allowedResult(resultCategory);

        log.info(
            "order_lookup op={} route={} outcome={} duration_ms={}",
            op, route, result, durationMillis
        );

        // Never log order entity, request body, phone,
        // address, credentials or raw exception message.
    }

    private String allowedOperation(String value) {
        return "LOOKUP".equals(value) ? "LOOKUP" : "OTHER";
    }

    private String allowedRoute(String value) {
        return "/orders/{orderRef}".equals(value)
            ? "orders_detail"
            : "other_route";
    }

    private String allowedResult(String value) {
        return "SUCCESS".equals(value) ? "SUCCESS"
             : "NOT_FOUND".equals(value) ? "NOT_FOUND"
             : "DENIED".equals(value) ? "DENIED"
             : "ERROR";
    }
}
~~~

### 24.1. Không xem masking ở UI là đủ

Backend logs có thể chạy trước UI, thậm chí khi response không được hiển thị. DTO/tracing instrumentation phải có data contract riêng.

### 24.2. Bounded attributes

Ngay cả trường được phép như operationCategory cũng cần bound/enum, không gắn user input vô hạn làm metrics labels hoặc trace attributes.

### 24.3. Logging framework không tự bảo vệ data

Logback, SLF4J, APM agent hoặc OpenTelemetry đều có thể gửi dữ liệu tới nhiều appenders/exporters. Kiểm tra config, dependency auto-instrumentation và test output đã serialize.

## 25. Java/OpenTelemetry: head sampling ở SDK

Ví dụ Java sau dùng **API quen thuộc của OpenTelemetry Java SDK** để minh họa ý tưởng parent-based trace ID ratio. Dependency, imports, cấu hình SDK và phiên bản thư viện cần kiểm chứng tại dự án thật.

~~~java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

public final class TracingSamplingExample {
    public static SdkTracerProvider createTracerProvider() {
        Sampler probability = Sampler.traceIdRatioBased(0.05);

        Sampler parentAware = Sampler.parentBased(probability);

        return SdkTracerProvider.builder()
            .setSampler(parentAware)
            .build();
    }
}
~~~

### 25.1. Điều gì được quyết định?

Đây là tỷ lệ 5% cho root traces theo logic sampler, với behavior dành cho parent contexts. Nó không có nghĩa 5% logs, metrics, requests trong mọi dịch vụ, hay chỉ 5% dữ liệu nhạy cảm đi qua các thành phần.

### 25.2. Parent từ remote context

Cần xem chính sách tin cậy và chi phí nếu downstream nhận sampled=true từ client ngoài. Có thể điều chỉnh remote parent behavior theo khả năng và security review của SDK/otel setup; không tự áp đặt một cấu hình cho mọi phiên bản.

### 25.3. Exporter và resource chưa có trong snippet

Code chỉ tạo provider với sampler. Một ứng dụng thực cần provider lifecycle, instrumentation, exporter, batching, limits, service resources và cleanup. Không tự xem snippet là cấu hình production.

### 25.4. Không tự gắn sensitive attributes

Tuyệt đối không tạo span.setAttribute cho raw contact/token chỉ vì trace có xác suất bị drop. Giữ source sanitization và span limits.

## 26. Java: sampling bằng xác suất có kiểm soát

Ví dụ thuần Java này minh họa **lấy mẫu diagnostic events độc lập** (không phải quyết định distributed trace nhất quán). Không sử dụng cho audit events bắt buộc.

~~~java
import java.util.concurrent.ThreadLocalRandom;

public final class DiagnosticEventSampler {
    private final double probability;

    public DiagnosticEventSampler(double probability) {
        if (Double.isNaN(probability)
                || probability < 0.0
                || probability > 1.0) {
            throw new IllegalArgumentException("INVALID_PROBABILITY");
        }
        this.probability = probability;
    }

    public boolean shouldKeep() {
        return ThreadLocalRandom.current().nextDouble() < probability;
    }

    public static void main(String[] args) {
        DiagnosticEventSampler sampler =
            new DiagnosticEventSampler(0.05);

        // Only create a safe, bounded event after deciding.
        if (sampler.shouldKeep()) {
            System.out.println(
                "diagnostic_event=ORDER_LOOKUP_OK route=orders_detail"
            );
        }
    }
}
~~~

### 26.1. Khi quyết định ở trước tạo event

Ví dụ không tạo raw payload trước shouldKeep; nhưng thực tế code đã xử lý nghiệp vụ và attributes khác có thể tồn tại ở bộ nhớ. Không coi chọn mẫu là thay access control.

### 26.2. Không dùng random sampler cho log security bắt buộc

Những sự kiện cần đầy đủ phải đi qua pipeline có durability và audit policy riêng.

### 26.3. Đây không phải trace sampler chuẩn

Mỗi lần gọi shouldKeep có quyết định độc lập; nếu gọi trên từng span, trace sẽ bị đứt. Với distributed traces dùng SDK/trace ID/parent propagation phù hợp.

## 27. YAML sampling policy có phân loại và thời hạn

Mẫu dưới đây là **schema minh họa để thảo luận thiết kế**, không phải cấu hình được một OpenTelemetry Collector tự động hiểu.

~~~yaml
telemetry_sampling_policy:
  id: ORDER-OBSERVABILITY-DEMO
  version: 3
  state: illustrative_not_approved
  module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  governance:
    owner_role: platform_observability_owner
    steward_role: telemetry_data_steward
    security_review_role: data_security
    approved_purpose: performance_and_fault_diagnostics
    vendor_recipient_review: required_if_external

  signals:
    traces:
      default_mode: parent_based_trace_id_ratio
      root_probability: 0.05
      tail_evaluation: where_approved
      require_known_route_template: true
    logs:
      debug_sampling: allowed_on_approved_categories
      security_audit_sampling: prohibited_when_full_audit_required
    metrics:
      use_bounded_labels: true
      prefer_aggregate_counters: true
      use_trace_sample_for_sli_denominator: false

  allowed_attributes:
    - service.name
    - http.route_template
    - http.status_code
    - duration_ms
    - error.category
    - deployment.environment

  forbidden_by_default:
    - raw_request_body
    - raw_response_body
    - http.authorization
    - http.cookie
    - customer_email
    - recipient_phone
    - full_shipping_address
    - payment_credential
    - raw_sql_parameters
    - unreviewed_prompt_or_tool_payload

  sampling_rules:
    - group: healthy_high_volume
      mode: probabilistic
      probability: 0.01
    - group: errors_with_safe_metadata
      mode: priority_tail
      quota: approved_bounded_budget
    - group: slow_transactions
      mode: latency_tail
      threshold_ref: approved_latency_policy
    - group: required_security_audit
      mode: dedicated_unsampled_audit_pipeline

  security:
    minimize_before_sampler: true
    prevent_raw_sensitive_fields_at_source: true
    collector_buffer_access: restricted
    cross_tenant_query: prohibited
    trace_context_is_not_authorization: true
    external_egress_requires_policy: true

  retention:
    traces_schedule_ref: APPROVED_TRACE_RETENTION
    diagnostic_logs_schedule_ref: APPROVED_LOG_RETENTION
    security_audit_schedule_ref: APPROVED_AUDIT_RETENTION
    temporary_buffers_ttl: bounded_and_verified
    backups_and_exports: included_in_data_map
    deletion_propagation: required_when_applicable

  quality:
    record_effective_probability: true
    record_sampling_policy_version: true
    monitor_dropped_and_evicted_signals: true
    distinguish_sampled_from_full_counts: true
    test_low_volume_and_error_strata: true
    test_sensitive_canaries: synthetic_only
    review_unknown_labels: true

  incident_mode:
    higher_sampling_requires_approval_and_scope: true
    default_raw_payload_capture: prohibited
    revert_after: approved_short_window

  change_triggers:
    - new_telemetry_field
    - new_provider_or_region
    - new_sdk_or_collector_version
    - retention_or_classification_change
    - error_rate_or_slo_changes
    - privacy_incident
    - high_cardinality_or_queue_overflow
~~~

### 27.1. Không có “5% thì được phép gửi PII”

Bất kể root_probability, danh sách forbidden_by_default vẫn được thực thi. Sampling giảm số records, không hạ classification.

### 27.2. Thiết kế danh mục trường có version

Khi Spring Boot/SDK instrumentation mới thêm HTTP headers hoặc DB query fields, contract cần regression test và review; không để automatic capture nới scope.

### 27.3. Những nơi nhận mới là sharing

Chuyển collector từ self-hosted sang vendor SaaS hay region khác là thay đổi recipient/processing, cần data map và controls, không chỉ đổi endpoint URL.

## 28. Collector pipeline và tail sampling: cấu trúc logic

Một collector có thể có receivers, processors, exporters. Thứ tự quyết định **cái gì được giữ trong vùng nào**.

~~~mermaid
flowchart LR
    A["Approved SDK exporter"] --> B["Receiver"]
    B --> C["Early attribute filtering / redaction"]
    C --> D["Memory limiter and bounded queue"]
    D --> E["Trace-aware tail sampler"]
    E --> F["Batch"]
    F --> G["Scoped exporter"]
    G --> H["Controlled telemetry storage"]
~~~

### 28.1. Không giả định pipeline nêu trên luôn tối ưu

Thứ tự processors, tail processor semantics, redaction features và queue behavior tùy product/version. Cần kiểm tra config và test. Quan trọng nhất: dữ liệu không được phép chia sẻ phải bị loại **trước khi vượt trust boundary**.

### 28.2. Trace affinity trong tail sampling

Nếu spans của cùng một trace được đưa tới nhiều collector replicas khác nhau, mỗi instance có thể quyết định từ trace không đầy đủ. Cần routing/affinity/collective design phù hợp và đo incomplete traces.

### 28.3. Bounded tail buffer

Decision window, maximum traces in memory, eviction và late span policy có thể làm thiếu dữ liệu đúng lúc tải cao. Telemetry của sampler phải có health metrics không tạo raw PII.

### 28.4. Early redaction không có nghĩa lưu raw an toàn ở receiver

Receiver có thể đọc serialized payload trước processor; nếu đây là một external vendor, raw đã vượt boundary. Trong trường nhạy cảm, đặt sanitization tại nguồn/edge trước transmission.

## 29. SQL: ước lượng tổng và tỷ lệ từ probability samples

Giả sử một bảng reporting gồm **root trace samples đã được chuẩn hóa an toàn** và mỗi sample có inclusion_probability được ghi đúng theo sampling design.

~~~sql
SELECT
    service_name,
    route_template,
    SUM(1.0 / inclusion_probability) AS estimated_requests,
    SUM(
        CASE
          WHEN result_category = 'ERROR'
          THEN 1.0 / inclusion_probability
          ELSE 0.0
        END
    ) AS estimated_errors
FROM governed_trace_samples
WHERE observed_at >= :window_start
  AND observed_at < :window_end
  AND inclusion_probability > 0.0
  AND sample_unit = 'ROOT_TRACE'
GROUP BY service_name, route_template;
~~~

### 29.1. Các điều kiện trước khi diễn giải

- Mọi eligible event phải có xác suất inclusion được định nghĩa theo design.
- Retained samples phải ghi chính xác probability cuối cùng.
- Không có drop không được ghi nhận do exporter/queue khiến inclusion sai.
- Các event ở cùng nhóm được xử lý đúng sampling unit.
- Không dùng dữ liệu từ tail rules dựa trên outcome nếu không tính đúng inclusion.

### 29.2. Tỷ lệ ước lượng

Có thể tính estimated_errors/estimated_requests khi cả hai dùng cùng population/sampling design. Với data chất lượng cao, nên so với full metrics counters; không giả định ratio of estimates là không bias tuyệt đối.

### 29.3. Không in raw identifiers

service_name và route_template cần allowlist, không dùng raw user URL hoặc query params làm grouping. Nếu output cho external recipient hoặc group quá nhỏ, review inference.

## 30. SQL: phân biệt full traffic counters với trace samples

Một dashboard có thể giữ nguồn metric counters/histogram và nguồn trace exemplars riêng.

~~~sql
SELECT
    minute_bucket,
    service_name,
    route_template,
    SUM(request_count) AS total_requests,
    SUM(error_count) AS total_errors
FROM governed_request_metrics
WHERE minute_bucket >= :window_start
  AND minute_bucket < :window_end
GROUP BY minute_bucket, service_name, route_template;
~~~

Không lấy COUNT(*) của governed_trace_samples thay total_requests khi traces đã sampled hoặc tail biased. Định nghĩa metrics aggregation period, reset semantics, missing scrape handling và source coverage trước khi dùng SLO.

### 30.1. Query này vẫn có giới hạn

Nếu metric ingestion có gap hoặc labels không đầy đủ, counts cũng có bias. “Full counters” nghĩa instrumentation đo đủ population theo contract và hệ thống có giám sát drop/reset; không phải phép màu không thể lỗi.

### 30.2. Số lượng samples cần đi cùng actual rate

Một bảng thêm columns sample_policy_version, effective_p, dropped_by_reason, collector_coverage để giải thích vì sao n thay đổi theo tuần.

## 31. Tỷ lệ effective khi có nhiều tầng sample

Nhiều systems có SDK head sampler rồi collector tiếp tục tail/drop.

### 31.1. Hai phép chọn độc lập đơn giản

Nếu mỗi root trace được giữ ở tầng A với p_A và tầng B độc lập với p_B trên những trace đến B, inclusion tổng gần bằng:

\[
p_{\mathrm{end}}=p_Ap_B
\]

Điều kiện độc lập và cùng population rất quan trọng. Nếu tầng B ưu tiên lỗi hoặc rate-limit theo load, không dùng một p_B cố định cho tất cả traces.

### 31.2. Không thể phục hồi những trace đã bị head drop

Tail sampler không thấy traces bị SDK bỏ từ đầu; không thể giữ mọi lỗi bằng tail sampling nếu upstream head sampling đã drop những lỗi chưa biết. Thiết kế hybrid phải giải quyết tradeoff này bằng metrics/events khác hoặc cơ chế có coverage phù hợp.

### 31.3. Parent propagation làm probability khác giữa spans

Nếu parent từ external có quyết định sampled, inclusion phụ thuộc nguồn và trust boundary. Số root traces được sample và tổng spans được giữ có thể không tỷ lệ đơn giản.

### 31.4. Ghi version và decision reasons

Để giải thích dashboard, lưu sampler path, effective policy version, stratum và decision outcomes dạng metadata an toàn. Không thêm raw identity chỉ để gỡ lỗi sampling.

## 32. Lấy mẫu logs, traces và metrics cùng lúc

Một request thành công có thể:
- Ghi metric count 1 theo route/status.
- Có trace được giữ 1% theo policy.
- Có log debug được giữ bằng rate limit.
- Có security audit event nếu xảy ra action thuộc danh mục bắt buộc.

### 32.1. Đa luồng telemetry không tự loại trùng

Một tracing SDK có thể tự phát spans và application logger cũng ghi correlation ID; APM agent có thể nhận cả hai. Cần inventory producers/exporters để không giữ hai bản cùng raw data.

### 32.2. Cross-signal correlation

Log có traceId nhưng trace bị dropped là hợp lệ nếu log schema/retention cho phép. UI cần thể hiện “trace not sampled/expired” thay vì báo hệ thống downstream không chạy.

### 32.3. Error exemplar vs total error count

Giữ một vài traces lỗi để debug và metric error_count đầy đủ trong budget. Không coi error trace sample count là số sự cố thực.

### 32.4. Quan sát sampler riêng

Sampler health metrics nên có input_events, eligible_events, sampled_events, dropped_by_sampler, dropped_by_overflow, buffer_evictions và unknown_count, với labels an toàn. Không phát raw content trong metrics.

## 33. Profiling, session replay và synthetic telemetry

Không phải tín hiệu nào cũng có cùng đơn vị sampling. CPU profiling thường lấy samples theo thời gian; session replay có thể lấy mẫu theo phiên; synthetic monitoring chủ động tạo requests.

### 33.1. Profiling

CPU/heap sampling có thể chọn một phần stack traces hoặc allocations để ước lượng điểm nóng. Điều đó không thay trace sampling; một profiler có thể đọc strings, class names hoặc heap snapshots chứa dữ liệu nhạy cảm tùy loại công cụ.

### 33.2. Session replay

Session replay có thể ghi keystrokes, text fields, màn hình, ảnh, form input hoặc network activity. Chọn 1% sessions mà không mask fields vẫn tạo bản ghi nhạy cảm trong sessions được chọn. Cần masking từ đầu, region/provider review, user transparency/quyền theo bối cảnh, TTL và không capture những screens/fields không cần.

### 33.3. Synthetic monitoring

Một synthetic request có thể dùng fake account, canary field hoặc test credentials. Không dùng production secret trong synthetic telemetry. Đảm bảo test data và logs có owner/TTL, không vô tình báo động bảo mật hoặc gửi thông tin giả tới đối tác thật.

### 33.4. Sampling theo người dùng có rủi ro fairness

Nếu chọn cùng một nhóm người liên tục, hệ thống có thể quan sát họ nhiều hơn và tăng khả năng liên kết. Xem purpose, consent/legal basis khi áp dụng, session duration, retention và các alternative aggregate methods.

### 33.5. Không nhầm profiler sample count với request rate

Một CPU profiler ghi 100 samples không có nghĩa 100 HTTP requests; phải đọc sampling frequency/time dimension và cách aggregation của tool thực.

## 34. An toàn dữ liệu trong telemetry pipelines và vendors

Một telemetry pipeline có thể gồm ứng dụng, sidecar, collector, queue, data processor, cloud vendor, SIEM, data lake và dashboard. Mỗi thành phần có thể lưu **raw hoặc derived copies**.

### 34.1. Data map cần ghi gì?

- Producers/auto-instrumentation libraries.
- Allowed fields và sensitive field labels.
- Collector endpoints, region và processing authority.
- Buffers, queue, retry storage, disk spool.
- Exporter destinations và external vendors.
- Transform/redact/sample stages và thứ tự thực.
- Raw, masked, aggregated, sampled representations.
- Access roles và tenant isolation.
- Retention schedules, archive, backups, deletion.
- Rehydration, query exports và incident evidence.

### 34.2. Một vendor được dùng cho monitoring vẫn là recipient

Nếu traces chứa dữ liệu cá nhân hoặc bí mật kinh doanh, việc gửi sang vendor là chia sẻ/xử lý có scope. Chọn sampling 1% không miễn trách nhiệm về data location, controls, access, subprocessor và retention.

### 34.3. Collector config drift

Một lần upgrade instrumentation có thể tự bật HTTP headers, full URL hoặc SQL query values. Cần field allowlist tests, configuration diff review và runtime synthetic canary checks.

### 34.4. Incident forensic copies

Khi điều tra, có thể export traces vào ticket hoặc notebook. Đây là bản sao mới cần classification, owner, TTL và access. Không forward raw APM snapshots toàn tổ chức.

## 35. Collector buffers, queues và retry copies

Một telemetry signal có thể bị sample/drop sau khi đã được đặt vào buffer. Cần biết **dữ liệu đã tồn tại ở đâu, trong bao lâu, có bị copy sang disk không**.

### 35.1. Những nơi thường bị bỏ sót

| Vị trí | Rủi ro | Kiểm soát |
|---|---|---|
| SDK in-memory queue | Raw attributes tồn trong RAM | Limits, early sanitization |
| Batch processor | Events chờ export | Max batch/age, scoped process memory |
| Tail buffer | Traces chưa quyết định | Decision window, memory bounds |
| Retry queue | Signal bị thất bại gửi đi | TTL, encryption/quota, cleanup |
| Disk spool/WAL | Tạm lưu khi backend outage | Encryption, ACL, retention |
| Kafka/topic | Payload telemetry lâu sống | Broker retention và tenant scope |
| Collector logs | Debug in/out payloads | Không log raw batches |
| DLQ | Failed payload serialization | No raw by default, evidence controls |
| Vendor ingress | Raw dữ liệu trước sampling backend | External recipient review |
| Backup snapshots | Buffer/queue files đã backup | Backup scope và restore deletion gates |

### 35.2. Dropping không luôn xóa memory ngay lập tức

Một sampler quyết định bỏ span không tự bảo đảm mọi reference/buffer đã bị xóa vật lý tức thời. Thiết kế ephemeral lifetime và tránh persistent copies không cần.

### 35.3. Resource pressure

Một tail sampler có thể mất traces do buffer eviction, dẫn tới bias trùng đúng thời điểm incident. Monitoring phải phân biệt policy_drop và overload_drop, nếu không dashboard sẽ đánh giá sai độ tin cậy.

### 35.4. Encrypt không hợp thức hóa giữ lâu

Một queue được mã hóa vẫn là kho dữ liệu có retention/ownership. Có policy cleanup, quyền và audit; không để spool giữ raw vô hạn do exporter fail.

## 36. Retention và xóa dữ liệu telemetry đã lấy mẫu

Khi telemetry đã được giữ, nó trở thành asset với lifecycle riêng. Sampling không tạo retention khác mặc định.

### 36.1. Các record families khác nhau

- Debug traces có thể cần TTL khác security audit.
- System logs có thể khác application exception logs.
- Profiles, session replay và AI traces có thể nhạy cảm hơn metrics aggregates.
- Incident evidence có thể có hold hợp lệ trong case cụ thể.
- Searchable raw traces khác aggregated dashboards.

Không áp một thời hạn do tên công cụ hoặc mức Confidential/Restricted tự quyết định.

### 36.2. Khi purpose kết thúc

Cần xác định log/trace export nào còn, dashboards/snapshots/indexes, collector spools, backups và partner/vendor copies. Disposition theo schedule/holds và actual provider support, không chỉ ẩn trace khỏi UI.

### 36.3. Khi có yêu cầu xóa hợp lệ

Nếu telemetry chứa dữ liệu của subject, cần controlled search/lineage, xem quyền và retention exceptions, xóa hoặc hạn chế xử lý các copies trong scope, theo dõi status và evidence. Không tạo index raw phone trong SIEM chỉ để tìm request deletion.

### 36.4. Deletion vs retention of backups

Một snapshot backup có thể chứa logs đã hết purpose nhưng không hỗ trợ sửa từng record. Cần rotation/access restrictions, restore tombstones và minh bạch về giới hạn vật lý theo chính sách; không tuyên bố erasure tức thì nếu chưa chứng minh.

### 36.5. Sampling policy changes không cấp quyền hồi sinh data

Khi tăng p hôm nay, không được đọc lại raw request bodies lịch sử từ backup để “lấp trace thiếu” nếu không còn purpose/quyền. Historical reprocessing phải kiểm tra current obligations.

## 37. Data subject protection, log redaction và xử lý sai sót

Telemetry thường có identifiers gián tiếp, nên privacy/data-protection work cần đánh giá khả năng nhận diện và quyền truy xuất.

### 37.1. Finding nếu lộ raw PII

Nếu detector phát hiện recipient_phone trong traces, đặt finding kèm source service, attribute path, exporter, label/purpose và evidenceRef có quyền. Sửa instrumentation để không tạo attribute đó, rồi xử lý bản đã lưu theo policy.

### 37.2. Không phụ thuộc regex đơn độc

Phone/email/secret có thể nằm trong nested JSON, URL-encoded query, Unicode, logs từ exception hoặc OCR ảnh. DLP detection là defense-in-depth; field allowlist và source minimization chính yếu hơn.

### 37.3. Tách incident evidence khỏi telemetry thông thường

Nếu một raw trace được lưu làm bằng chứng điều tra, cần case/hold scope, actor rights, retention schedule và minimal evidence, không copy full trace vào chat/ticket rộng.

### 37.4. Không dùng sampling để làm giảm nghĩa vụ xử lý

Một việc thu thập trái purpose dù chỉ 10 records vẫn cần remediation phù hợp. Sampling ratio không làm data owner hết trách nhiệm đối với những records đó.

## 38. Bảo mật trace correlation và truy vấn hậu kỳ

Telemetry backend có thể cho phép truy vấn theo traceId, user attribute, URL hoặc request header. Query capabilities cũng là bề mặt rò.

### 38.1. Need-to-know trên query

Operations có thể xem p95 và error category, nhưng không tự được đọc mọi raw attribute của những traces khác tenant. Áp resource/tenant scope, field-level masking và access audit trên backend nếu hỗ trợ.

### 38.2. Trace links và exemplars

Một metric exemplar link tới trace có thể đưa người xem sang dữ liệu nhạy cảm. Tránh bypass permissions bằng deep link/bearer URLs; trang chi tiết phải reauthorize user.

### 38.3. Query exports và saved dashboards

Export CSV từ tracing backend, screenshot, notebook, email subscriptions và saved query results đều là bản sao mới với purpose/TTL. Đừng để các exports này vượt retention của nguồn mà không review.

### 38.4. Query inference

Nếu dashboard cho phép drill-down tới nhóm rất nhỏ hoặc filter nhiều dimensions, người xem có thể suy ra một customer action dù không thấy raw ID. Cần kiểm tra output grain, low-count suppression và quyền.

## 39. Overload, failures và chế độ an toàn

Sampler phải phản ứng với failures mà **không phá khả năng phát hiện sự cố hoặc mở quyền ghi raw**.

### 39.1. Các failure modes

| Failure | Hiệu ứng | Hành động |
|---|---|---|
| SDK sampler misconfigured | Drop gần hết traces | Test config + health |
| Collector queue full | Overload drop | Metrics/alerts và scoped capacity |
| Tail buffer evicted | Missing rare events | Bound/monitor trace decisions |
| Trace sharding broken | Partial traces | Trace affinity/rebalancing |
| Exporter retries long | Disk raw backlog | TTL, size, encryption, controlled cleanup |
| Vendor outage | Missing observations | Fallback/backpressure theo signal policy |
| Regex sanitizer misses field | Sensitive attribute escapes | Source allowlist, incident |
| Metrics cardinality explosion | Cost/availability | Dimension constraints và alert |
| Remote parent spam sampled=true | High collector load | Trust policy + rate limits |
| Audit pipeline shares debug quota | Critical evidence lost | Separate budgets/durability |
| Retention job fails | Old traces persist | Expired-not-disposed metrics |
| Restore replays old telemetry | Old raw fields served again | Current access/deletion gate |

### 39.2. Fail open vs fail closed

Không có một lựa chọn chung. Với optional debug traces có thể drop khi privacy control không xác minh được, trong khi mandatory audit có thể cần durable queue, alert/fail operation theo thiết kế nghiệp vụ và obligations. Quyết định cần threat model/availability tradeoff được phê duyệt; không tự bật raw logging như fallback.

### 39.3. Không che khoảng trống

Một dashboard mất metrics/trace do collector failure phải hiển thị gap/unknown, không gộp 0 samples thành 0 errors. Có independent health signals khi khả thi.

### 39.4. Không tự scale retention theo load

Để tránh quota, không tự chuyển raw traces lâu hạn sang bucket không được quản trị. Giảm fields, điều chỉnh sampling của dữ liệu eligible và retention đúng schedule.

## 40. Incident mode: tăng sampling có trách nhiệm

Khi sự cố xảy ra, đội vận hành thường muốn bật sampling 100%. Điều đó có thể hữu ích nhưng cũng nhân lượng bản telemetry.

### 40.1. Quy trình trước khi tăng

1. Xác định incidentRef, accountable operator và approved scope.
2. Xem chính xác signal cần tăng: route, service, environment, status category.
3. Xác minh field allowlist/sanitization vẫn hoạt động.
4. Xem collector, storage/vendor egress, memory and quotas.
5. Đặt time window, rollback trigger và owner.
6. Ghi sampling policy version và effective p.
7. Đảm bảo audit security pipeline không bị giảm coverage do quota.
8. Kiểm tra trace completeness/health trong thời gian tăng.
9. Kết thúc incident mode đúng hạn và cleanup extra copies.
10. Review có cần thay instrumentation để tránh raw leakage.

### 40.2. Không phải mọi lỗi cần full body

Lỗi 500 có thể giải thích bằng error code, dependency timeout, method/route, status và sanitized exception type. Raw customer payload thường không thêm nhiều giá trị so với rủi ro.

### 40.3. Tail sampling có thể hữu ích trong incident

Giữ nhiều slow/error traces giúp debug; nhưng collector đã nhận spans. Nếu provider không được phép xử lý dữ liệu thô, phải sanitize trước transport.

### 40.4. Sau sự cố

Đối soát retention của high-volume incident traces, session captures, exports và ticket attachments. Không để “temporary debug mode” trở thành cấu hình vĩnh viễn.

## 41. Đo lường hiệu quả sampling và kiểm thử xác suất

Một policy muốn dự báo chi phí/độ bao phủ cần có **telemetry của chính sampler** và test đúng sampling unit.

### 41.1. Các metrics quan trọng

- Number eligible root traces/events.
- Number retained theo policy/stratum.
- Effective p theo time window.
- SDK drops vs collector drops/queue evictions.
- Trace completeness and late spans.
- Exporter success/failure, bytes in/out.
- Collector memory/CPU/disk spool.
- High-cardinality attribute violations.
- Sensitive synthetic canaries detected.
- Required audit coverage và gaps.
- Storage volume, retention lag, copy count.

### 41.2. Test tỷ lệ với khoảng chấp nhận

Với Bernoulli p=0.1 trên N=100.000 synthetic independent root trace IDs, kỳ vọng n=10.000, standard deviation:

\[
\sigma=\sqrt{Np(1-p)}\approx94.9
\]

Có thể test tỉ lệ với tolerance có căn cứ thống kê; không assert phải đúng tuyệt đối 10.000. Tập mẫu test phải dùng trace IDs phù hợp và không tự ép distribution.

### 41.3. Test rare events

Nếu policy cần giữ high-priority errors, tạo synthetic error traces ở các routes/sources để kiểm tra actual tail decisions khi buffer có tải và late spans. Không chỉ test bình thường 2xx.

### 41.4. Test effective inclusion

Khi sampling nhiều tầng, test policy combinations và parent behavior. Không dựa vào p trong config mà bỏ qua exported/retained counts.

### 41.5. Không đánh giá privacy bằng volume giảm

Giảm 90% bytes không chứng minh không có PII. Test explicitly forbidden attributes ở output cuối và ở pre-export trust boundaries.

## 42. Ma trận kiểm thử telemetry sampling

| Trường hợp | Kết quả mong đợi |
|---|---|
| HTTP 2xx lớn, ratio sampling | Retained rate gần design trong tolerance |
| Trace 5xx hiếm và tail priority | Có coverage theo policy và quota |
| Head sampler bỏ trace lỗi | Metrics vẫn ghi actual error count |
| Trace có nhiều spans | Parent/trace decision nhất quán theo contract |
| Remote sampled flag từ client lạ | Không cấp thêm quyền/raw fields |
| TraceId kém ngẫu nhiên | Sampling distribution test phát hiện lệch |
| Producer/consumer async link | Propagation/retention đúng scope |
| Collector replicas chia spans cùng trace | Incomplete trace detection/routing |
| Tail buffer timeout | Coverage/late span status đúng |
| Collector overload | Drop/eviction được đo và cảnh báo |
| Adaptive p thay mỗi giờ | Dashboard không nhầm traffic với sample count |
| Error oversampling | SLI không dùng raw error fraction của sample |
| Head 10%, downstream 20% | Effective rate được tính đúng khi assumptions thỏa |
| Rate limiter giữ tối đa N logs | Counter phản ánh tất cả eligible errors nếu cần |
| Reservoir trên window | Inclusion method và window được test |
| Metrics có email trong label | Privacy regression FAIL |
| Raw URL query chứa phone | Sanitized route template, không export raw |
| Authorization header captured | Field forbidden, FAIL |
| SQL bind parameter có token | Không log raw query literals |
| Unknown field mới trong DTO | Không tự vào allowlist |
| Exception message chứa customer data | Safe error category hoặc filter |
| Trace ID được dùng như user key | Linkability review |
| RAG prompt/context trong span | Không raw ngoài scope |
| Session replay có form field nhạy cảm | Mask/exclude trước capture |
| Profiling snapshot chứa raw string | Review source/tool/retention |
| Collector disk spool raw quá TTL | Retention/cleanup FAIL |
| Exporter retry queue bị đầy | Gap alert, không silently success |
| Vendor mới ở region khác | Recipient/data map review |
| Query dashboard cross-tenant | Authorization DENY |
| Trace exemplar link bypass permissions | DENY |
| Saved report/export chứa raw traces | Export lifecycle controls |
| Debug logging tăng 100% khi incident | Time-boxing, no raw fields |
| Mandatory audit bị sample bởi trace flag | FAIL |
| Audit pipeline downtime | Completeness gap alerts |
| Sampling config rollback | Policy version/metrics giải thích đúng |
| Synthetic canary secret xuất trong backend | Privacy incident/regression FAIL |
| Xóa trace rồi còn search index/cached export | Deletion propagation incomplete |
| Vendor backend delete API accepted | Pending until actual outcome |
| Backup restore hồi sinh trace đã disposed | Restore gate FAIL |
| Log level DEBUG bị bật toàn app | Guardrails/approval bắt buộc |
| Full metrics nhưng missing scrapes | SLI quality gap displayed |
| Small group metric dimension | Inference/aggregation review |
| Quarantine raw event trong SIEM | Evidence retention/owner kiểm soát |
| No samples because sampler offline | Dashboard shows UNKNOWN, không “0 errors” |

### 42.1. Unit test chưa đủ

Một hàm random trả tỷ lệ gần p chưa chứng minh dữ liệu được sanitize trước exporter hoặc audit được bảo vệ. Cần integration test từ instrumentation → collector → backend.

### 42.2. Test negative và positive

Cần chứng minh retained traces hữu ích cho mục đích debug, đồng thời raw credential/PII không lọt ra ngoài. Một sampler luôn drop tất cả traces có thể trông an toàn nhưng không đáp ứng observability requirement.

### 42.3. Test dùng dữ liệu giả

Không đưa số thẻ/token production hoặc thông tin khách thật vào file test để kiểm tra scanner. Dùng synthetic canary đã được duyệt và môi trường kiểm soát.

## 43. Case study: telemetry sampling cho hệ thống giao hàng

### 43.1. Bối cảnh

Một hệ thống gồm API Gateway, Order Service (Spring Boot), Delivery Service, Payments Adapter, Kafka, Redis, PostgreSQL, OpenTelemetry Collector và observability backend. Dịch vụ xử lý nhiều request đọc trạng thái đơn, ít lỗi kết nối và một số workflow thanh toán quan trọng.

Nguồn dữ liệu nghiệp vụ có orderRef, recipient_phone, shipping_address, payment_credential và support_note ở các nhãn khác nhau. Theo purpose chẩn đoán API, telemetry **chỉ cần** route template, status category, duration, service/dependency names và error category.

### 43.2. Thiết kế sai

- Application logger serialize OrderEntity chứa phone/address.
- HTTP instrumentation ghi full URL và Authorization header.
- Mọi request ghi debug body; collector tail sampling 1%.
- Team thấy backend chỉ lưu 1% nên cho rằng đã minimization.
- Alert error rate tính bằng error traces / total retained traces.
- Incident mode bật 100% sampling cả môi trường.
- Stored raw traces được export sang ticket và backup lâu hạn.

Vấn đề: raw fields đã vượt boundary trước tail drop, retention và sharing sai, selection bias, không có audit pipeline riêng, số liệu lỗi không đáng tin.

### 43.3. Thiết kế cải tiến

1. Data owner và platform xác định approved telemetry schema/field profiles.
2. Bỏ raw body, phone, address, credential, token khỏi instrumentation; dùng route template, status và bounded error types.
3. Giữ metric counters/histograms đủ coverage cho SLI; labels có cardinality limits.
4. Dùng SDK head sampler có tỷ lệ minh họa phù hợp traffic cho root traces; propagate parent theo policy.
5. Nếu cần tail priority cho error/slow traces, tổ chức ingress/edge và buffer theo trust boundary, không kỳ vọng tail drop ngăn raw egress.
6. Có separate mandatory audit channel cho sensitive access/right changes, với full event coverage theo contract và fields tối thiểu.
7. Lưu sample probability/policy version cho dashboard; không tính error rate bằng raw sample fractions.
8. Thiết lập per-service/route quotas, resource limits, dropping/eviction metrics và active coverage alerts.
9. Retention khác nhau theo signal families; logs/traces/export/retry buffers có TTL và copy inventory.
10. Khi incident tăng sampling có approval/time window; không mở raw capture.
11. Chạy synthetic canary để xác nhận secret không lọt tới backend.
12. Đối soát backups, saved reports, BI exports, traces cũ và provider deletion khi purpose hết.

### 43.4. So sánh kỳ vọng sau cải tiến

| Nhu cầu | Nguồn đáp ứng | Cách kiểm chứng |
|---|---|---|
| Tỷ lệ lỗi chung | Metrics full counters | Denominator/error count nhất quán |
| Điều tra slow requests | Tail/priority traces | Có representative slow examples |
| Tối ưu lưu trữ | Head sampling/bounded buffers | Bytes/queue giảm theo kỳ vọng |
| Không xuất raw contact | Source allowlist/sanitization | Synthetic canary và field scan |
| Truy cập theo tenant | Backend RBAC/ABAC | Deny tests |
| Bằng chứng thay quyền | Audit pipeline riêng | Coverage/integrity test |
| Không giữ vô hạn | Retention/deletion plan | Expired assets và copies được đối soát |
| Incident mode an toàn | Scoped/time-limited policy | Actual policy version và rollback |

### 43.5. Bài học

Giảm volume có ích, nhưng **lượng dữ liệu ít hơn không tự là dữ liệu được phép thu**. Hệ thống tốt dùng telemetry cần thiết, sampling đúng câu hỏi, thống kê trung thực và lifecycle đầy đủ.

## 44. Metrics, cost và operational dashboard

Một dashboard cho sampling nên trả lời ít nhất bốn điều: **đã lấy mẫu bao nhiêu, đã bỏ vì policy hay overload, mẫu có đại diện không, và dữ liệu có đúng phạm vi không**.

| KPI | Diễn giải |
|---|---|
| Eligible root trace count | Population theo unit và contract |
| Retained trace count | Kết quả sample thực |
| Effective head/tail p | Theo window/stratum |
| Dropped by policy | Giảm dữ liệu chủ động |
| Dropped by overload/error | Khoảng trống quan sát |
| Collector input/output bytes | Tải và chi phí |
| Tail buffer evictions | Loss ở decision stage |
| Trace completeness | Diagnostic usefulness |
| Metric scrape/counter gaps | Độ tin cậy SLI |
| Attribute cardinality budget violations | Cost/privacy risk |
| Sensitive canary violations | Data minimization regression |
| Unknown/unclassified fields | Governance backlog |
| Audit event coverage | Bằng chứng bắt buộc |
| Retention-expired-not-deleted | Lifecycle backlog |
| Vendor/export copies tracked | Recipient/data map |
| Incident mode active duration | Time-boxing |
| Cross-tenant access attempts | Security monitoring |
| Policy versions/rollbacks | Change control |

### 44.1. Không đặt mức chi phí cố định

Vendor prices, ingestion limits, region và formats có thể thay đổi. Tính storage/network/processing TCO dựa trên dữ liệu và hợp đồng hiện hành, không lấy một con số giả định làm lý do bỏ audit.

### 44.2. p giảm có thể tăng bias

Một team có thể tối ưu cost bằng cách hạ p, nhưng giảm coverage tuyến ít traffic, rare errors và quality of sampling. Đánh giá tradeoffs cùng observability owner và data protection.

### 44.3. Không để dashboards hiển thị sensitive labels

Even aggregated metrics có thể suy ngược khi group nhỏ. Áp access controls, aggregation granularity và field allowlist cho dashboards/exports.

## 45. Anti-patterns cần tránh

| Anti-pattern | Hậu quả | Cách cải thiện |
|---|---|---|
| Sampling 1% nên cho phép log phone | Vẫn thu PII trái scope | Field omission trước sampler |
| Tail sampling tại vendor rồi coi không chia sẻ | Raw đã rời trust boundary | Sanitization tại source/edge |
| Mask ở dashboard | Raw vẫn nằm trong backend | Sanitize trước export |
| Dùng SELECT * trong telemetry export | Sao dữ liệu thừa | Approved projections |
| Dùng full URL làm metric label | Token/PII, cardinality | Route template |
| Cho customerId vào baggage | Leak qua microservices | Controlled trace context |
| Remote sampled flag cho phép raw span | Trust abuse | Separate field/auth policy |
| Tính error rate trên tail sampled traces | Bias | Full counters hoặc weights |
| Count spans = count requests | Sai đơn vị | Root trace unit |
| Đặt p nhưng không đo effective p | Ảo giác kiểm soát | Runtime metrics |
| Double sample không tính probability | Ước lượng sai | End-to-end inclusion |
| Drop errors bằng random sampling | Bỏ rare incidents | Risk-aware trace plan |
| Không có sample ở route ít traffic | Blind spot | Stratified/diagnostic plan |
| Giữ 100% errors không quota | Overload và chi phí | Bounded policy + full counters |
| Sampling audit permissions | Mất bằng chứng | Separate required audit |
| Audit chứa raw request body | Overcollection | Minimal audit schema |
| Collector buffer raw vô hạn | Tạo kho phụ | TTL, memory/disk controls |
| Retry/queue drop không monitoring | Data gaps | Policy vs overload metrics |
| Auto-instrumentation thêm fields | Dữ liệu mới lọt | Contract tests và review |
| DLP regex được coi hoàn hảo | Bỏ encoded/complex data | Allowlist + tests |
| Tăng 100% khi incident không thời hạn | Phơi nhiễm dài | Scoped approval/rollback |
| Hash phone rồi cho vào trace | Linkability | Opaque controlled refs |
| Tracing backend chung tenant không ACL | Cross-tenant leak | Resource/field authorization |
| Export traces vào chat để debug | New copy | Controlled incident evidence |
| Xóa UI record rồi báo data deleted | Cached/backups vẫn tồn tại | Data lineage + verification |
| Backup restore telemetry cũ public | Hồi sinh data cũ | Current IAM/deletion gate |
| 0 traces nghĩa 0 errors | Collector offline có thể | Unknown/coverage alerts |
| Hardcode p theo chi phí hôm nay | Không theo SLO/incident | Governance/versioning |
| Không biết sampling unit | Sai thống kê | Document design |
| Sample rare group theo user cố định | Fairness/linkability | Trace-level/approved stratification |

## 46. Bài tập tình huống

### Tình huống A — Tail sampler giữ 1% nhưng exporter nhận raw token

**Câu hỏi:** Công ty có giảm được exposure trước vendor chưa?

**Gợi ý:** Chưa. Tail decision xảy ra sau receiver; bỏ token tại source/edge, kiểm tra retained data và incident.

### Tình huống B — Error rate 80% từ traces

Collector giữ 100% lỗi và 2% thành công. Dashboard tính error traces / all retained traces.

**Câu hỏi:** Tại sao 80% không phản ánh error rate thật?

**Gợi ý:** Selection bias. Dùng counters đầy đủ hoặc weighted estimator với known inclusion probabilities.

### Tình huống C — Tất cả client set sampled=true

Một SDK phía ngoài gửi remote parent sampled flag, downstream cứ tăng trace volume.

**Câu hỏi:** Cần kiểm soát gì?

**Gợi ý:** Remote trust policy, rate/resource guardrails, sanitization và không dùng sampled flag làm permission.

### Tình huống D — Một request 40 spans, sampler 10%

Một engineer nói xác suất trace đầy đủ là 0.1 mũ 40.

**Câu hỏi:** Sai chỗ nào?

**Gợi ý:** Với root/parent-based sampling, spans cùng trace có thể kế thừa quyết định; không independent.

### Tình huống E — Metrics có customer_email

Team muốn chỉ giữ 1% metrics để giảm cardinality.

**Câu hỏi:** Có giải quyết dữ liệu nhạy cảm không?

**Gợi ý:** Không đầy đủ. Loại raw identity khỏi metric labels tại nguồn, dùng approved bounded dimensions.

### Tình huống F — Collector mất spans lúc incident

Error storms làm disk spool full, một số traces được giữ nhưng thiếu spans.

**Câu hỏi:** Dashboard nên báo gì?

**Gợi ý:** Queue/eviction loss và incomplete trace coverage; không coi mẫu đại diện.

### Tình huống G — Audit event bị trace sampler drop

Thay đổi quyền admin chỉ được ghi dưới dạng trace span với p=0.01.

**Câu hỏi:** Rủi ro?

**Gợi ý:** Mất bằng chứng security change. Tách mandatory audit với field-minimized schema và durable pipeline.

### Tình huống H — Incident mode không reset

Debug traces 100% chạy nhiều tuần, thêm raw request body trong lúc điều tra.

**Câu hỏi:** Remediation?

**Gợi ý:** Dừng raw capture, owner/incident scope, rollback, cleanup old copies, tests và time-boxed future policy.

### Tình huống I — RAG prompt trong trace

Một tracing agent auto capture full prompt và retrieved context rồi gửi third-party collector.

**Câu hỏi:** Tail drop có đủ không?

**Gợi ý:** Không. Cần source omission, ACL trước retrieval, provider review và protected handling của bản đã gửi.

### Tình huống J — p thay đổi nhưng báo traffic giảm

Ngày đầu giữ 10%, hôm sau 1%. Raw trace count giảm 90%.

**Câu hỏi:** Có thể nói requests giảm 90% không?

**Gợi ý:** Không. So full metrics counters hoặc weighted estimates, ghi effective p theo window.

### Tình huống K — Logs không có exception nhạy cảm khi thử đơn giản

Scanner chỉ regex phone, không thấy secrets trong base64 query hoặc nested JSON.

**Câu hỏi:** Có thể coi logs an toàn?

**Gợi ý:** Không. Coverage hạn chế; source allowlist, parser/context tests, unknown fields.

### Tình huống L — Traces đã xóa nhưng export dashboard còn

Team xóa records trong tracing backend, nhưng CSV tải vào ticket và backups vẫn còn.

**Câu hỏi:** Đã hoàn thành deletion chưa?

**Gợi ý:** Chưa thể kết luận. Có data map/copy inventory, retention, audit và actual verification theo scope.

### Tình huống M — Session replay 1% có mật khẩu trong form

**Câu hỏi:** Sampling có giảm nhu cầu mask không?

**Gợi ý:** Không. Field masking/exclusion ở capture layer, access/retention và session policy.

### Tình huống N — Zero samples từ service nhỏ

Một low-volume route không có trace trong 24 giờ, nhưng metrics cho thấy có requests.

**Câu hỏi:** Có phải instrumentation hỏng?

**Gợi ý:** Chưa chắc; ước lượng probability no-sample, kiểm tra policy/health, cân nhắc stratified coverage.

## 47. Checklist triển khai Telemetry sampling

### 47.1. Mục đích và data contract

- [ ] Mỗi signal có owner, purpose, consumer/recipient và retention.
- [ ] Có field-level classification và các fields bị cấm mặc định.
- [ ] Không dùng sampling thay projection/masking hoặc authorization.
- [ ] Có data map cho producers, SDKs, collectors, vendors, queues và backups.
- [ ] Có source/edge sanitization trước external egress.
- [ ] Có safe error categories, route templates, bounded labels.
- [ ] Phân biệt metric counts, trace exemplars và audit events.
- [ ] Tách audit đầy đủ theo policy khỏi optional debug sampling.

### 47.2. Sampling design

- [ ] Xác định population unit: root trace, span, log event, session hay profiling sample.
- [ ] Chọn head/tail/random/rate/stratified/adaptive theo mục đích.
- [ ] Biết khi nào sampling xảy ra và dữ liệu đã đi qua đâu.
- [ ] Có parent-context/trust propagation policy.
- [ ] Dùng trace IDs đủ ngẫu nhiên, không tạo từ raw user identifiers.
- [ ] Có rule precedence và quotas cho error/slow/critical routes.
- [ ] Theo dõi effective p, policy version, time window và strata.
- [ ] Không suy traffic/error rate trực tiếp từ prioritized samples.
- [ ] Có khả năng giải thích statistical assumptions và bias.
- [ ] Có plan cho rare events và low-volume routes.

### 47.3. Collector và dữ liệu nhạy cảm

- [ ] Collector buffers/retry queues có memory/disk bounds và TTL.
- [ ] Tail buffers có health/incomplete trace metrics.
- [ ] Không raw body/headers/SQL bind/prompt contents ngoài policy.
- [ ] DLP/synthetic canary tests cho attributes tại source và backend.
- [ ] Metrics labels có cardinality và privacy controls.
- [ ] Baggage không chứa secrets hoặc full personal data.
- [ ] Vendors/regions được đánh giá như recipients.
- [ ] Dashboard/export có RBAC/ABAC và cross-tenant isolation.
- [ ] Incident mode tăng sampling có approval, scope, rollback và no raw-capture mặc định.

### 47.4. Vòng đời và kiểm chứng

- [ ] Traces, diagnostic logs, audit logs, profiles và sessions có retention riêng.
- [ ] Có data map cho queues, caches, SIEM, exports, backups và partner/provider copies.
- [ ] Có quy trình deletion/correction và actual outcome evidence theo scope.
- [ ] Restore/replay áp current labels, permissions và deletion state.
- [ ] Có monitoring expired-not-deleted và temporary copies.
- [ ] Có unit/integration/E2E tests cho sampling distribution và trace completeness.
- [ ] Có tests với synthetic PII/secret canaries, không dùng production secrets.
- [ ] Có alert collector outage/queue eviction/unknown coverage.
- [ ] Có kiểm thử field schema drift khi instrumentation/SDK nâng phiên bản.
- [ ] Dashboard luôn phân biệt sampled count, weighted estimate và full counter.
- [ ] Có owner/review khi thay tỷ lệ, provider, retention hoặc data classification.
- [ ] Không tuyên bố an toàn chỉ vì lượng telemetry đã giảm.

---

**Điểm cần ghi nhớ:** **Telemetry sampling** là công cụ lựa chọn mẫu để quan sát hệ thống với mức tài nguyên và dữ liệu hợp lý; không phải kỹ thuật xóa hoặc vô danh dữ liệu. **Head sampling** giảm truyền dữ liệu sớm nhưng không biết kết quả cuối; **tail sampling** ưu tiên trace lỗi/chậm nhưng phải nhận và buffer dữ liệu trước quyết định; **priority/stratified/adaptive sampling** hữu ích cho chẩn đoán song có thể tạo thiên lệch. Muốn dùng mẫu để ước lượng tổng thể phải hiểu **sampling unit, inclusion probability, bias, missing data và mẫu số**; đối với SLO nên ưu tiên nguồn aggregate metrics có coverage đã kiểm chứng. Trong module phân loại và tối thiểu hóa dữ liệu, nguyên tắc quan trọng nhất là **bỏ trường nhạy cảm tại nguồn, kiểm soát nơi nhận và bản sao, tách audit bắt buộc khỏi debug sampling, hạn quyền và thực thi retention/xóa trên toàn bộ telemetry lifecycle**.


