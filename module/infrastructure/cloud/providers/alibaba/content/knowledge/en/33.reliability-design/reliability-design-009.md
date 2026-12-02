# Chaos testing và diễn tập lỗi dịch vụ phụ thuộc trên Alibaba Cloud

## 1. Vì sao cần chủ động diễn tập lỗi?

Trong module `CLOUD_PROVIDERS_ALIBABA`, người học xây dựng ứng dụng trên **Alibaba Cloud** từ tài khoản, phân quyền **RAM**, **VPC**, **ECS**, **OSS**, cơ sở dữ liệu đến container **ACK**, serverless và tích hợp sự kiện. Một ứng dụng Spring Boot có thể chạy ổn khi mọi dịch vụ đều khỏe nhưng lại sụp đổ dây chuyền chỉ vì một yêu cầu tới RDS, OSS, Redis/Tair hoặc hệ thống thanh toán bên ngoài chậm vài giây.

**Chaos testing** là quá trình kiểm tra hành vi của hệ thống dưới các điều kiện lỗi được chủ động tạo ra và **được kiểm soát**. **Chaos engineering** tiến xa hơn: đặt giả thuyết về tính ổn định, xác định trạng thái bình thường, bơm lỗi có giới hạn, đo hành vi hệ thống và dùng kết quả để nâng cao khả năng chịu lỗi. Mục đích không phải gây sự cố thật, mà là thu thập bằng chứng rằng một cơ chế bảo vệ thực sự hoạt động.

Bài học thuộc chương **Thiết kế độ tin cậy**, với đề bài trực tiếp **“Chaos testing và diễn tập lỗi dịch vụ phụ thuộc”**. Sau khi học, người học có thể:

1. Xây **dependency map** từ API Java tới RDS, OSS, Redis/Tair, queue, các HTTP service, ACK/ECS và VPC.
2. Đề xuất một **giả thuyết có thể kiểm chứng** với steady-state metrics, mức lỗi, phạm vi và thời gian thử nghiệm.
3. Thiết kế fault injection an toàn ở lớp **stub/proxy ứng dụng**, và hiểu cách mở rộng có kiểm soát bằng **ChaosBlade**, **AHAS** hoặc **Cloud Assistant ECS fault drills**.
4. Thiết lập **timeout, retry budget, circuit breaker, bulkhead, fallback và idempotency** cho các dependency có tính chất khác nhau.
5. Đánh giá hệ thống bằng **CloudMonitor, ARMS, SLS, traces**, alerts, saturation và chỉ số nghiệp vụ, không chỉ xem container còn chạy.
6. Tổ chức **preflight, stop conditions, rollback, cleanup, hậu kiểm** và lưu kết quả thành bộ kiểm thử độ tin cậy lặp lại được.

**Bối cảnh xuyên suốt:** dịch vụ `order-api` chạy trên ACK; một worker Java chạy trên ECS. API đọc tồn kho qua HTTP `inventory-api`, ghi đơn hàng vào **ApsaraDB RDS MySQL**, lưu hóa đơn trên **OSS**, đọc cache qua **Tair/Redis** và phát sự kiện qua một hàng đợi. Mỗi dependency có mức quan trọng, tác động lỗi và cơ chế khôi phục khác nhau.

> **Nguyên tắc an toàn:** mọi lệnh/cấu hình trong bài là **ví dụ học tập**, không phải giấy phép tác động hạ tầng production. Chỉ thực hiện fault injection trên tài nguyên do nhóm có quyền sở hữu/được cho phép. Bắt đầu bằng **mock/stub trên máy phát triển hoặc staging cô lập**, có người giám sát và kế hoạch khôi phục; không diễn tập kernel crash, chia cắt mạng diện rộng, disk exhaustion hay xóa dữ liệu thật trong production.

## 2. Phân biệt chaos testing, load testing, failover testing và DR drills

| Hình thức | Thay đổi có chủ đích | Câu hỏi trả lời | Không nên kết luận |
| --- | --- | --- | --- |
| **Unit/integration fault test** | Mock HTTP trả 503, timeout, exception | Một client/service có fallback và retry đúng không? | Hạ tầng ACK/VPC/RDS thực tế chịu lỗi tốt |
| **Chaos testing** | Bơm lỗi có thời hạn vào dependency/process/network một phạm vi nhỏ | Hệ thống có duy trì chức năng mong đợi khi bị lỗi không? | Mọi loại sự cố đã được bảo vệ |
| **Load/stress test** | Tăng lượng request và mức sử dụng tài nguyên | Capacity/latency thay đổi ra sao theo tải? | Retry/fallback chạy đúng dưới lỗi cụ thể |
| **Fault-tolerance/HA drill** | Mất một instance, Pod hay zone được kiểm soát | Replica/health check/failover có hoạt động không? | Có thể phục hồi sau mất dữ liệu logic |
| **Disaster recovery drill** | Mô phỏng mất cluster/region hoặc phải restore backup | RTO/RPO và khả năng phục hồi end-to-end | Chỉ cần Pod tự restart là xong DR |
| **Security exercise** | Kiểm thử khả năng phát hiện/xử lý hành vi bất thường | Detection và incident response có hiệu quả? | Có thể bỏ qua quy trình phê duyệt khi bơm lỗi |

Một bài chaos test tốt luôn có **hypothesis, measurable steady state, blast-radius constraints và recovery plan**. Chạy `kubectl delete pod` rồi xem Pod mới tự tạo chưa đủ nếu không biết người dùng có bị lỗi, request có mất, queue có trùng và cảnh báo có được gửi.

### 2.1. Hai mức thử nghiệm nên đi theo thứ tự

1. **Ứng dụng:** dùng fake dependency, stub, service virtualisation hoặc proxy chuyên dụng giới hạn request của lab. Bơm HTTP 5xx, độ trễ, connection reset, response malformed, stale data. Đây là điểm xuất phát ít rủi ro, lặp lại nhanh.
2. **Hạ tầng:** sau khi có baseline, admission/namespace isolation và quyền, kiểm tra Pod restart, node/resource contention hoặc network fault trong phạm vi staging. Công cụ có thể tác động kernel/runtime nên cần kiểm soát đặc biệt.

Tăng dần độ thực tế sau mỗi lần đã chứng minh được điều kiện dừng và đường khôi phục. Không đưa ngay một thử nghiệm đa vùng hoặc phá hủy resource vào lịch chaos automation.

## 3. Lập dependency map và xác định tác động kinh doanh

### 3.1. Sơ đồ hệ thống giả định

```mermaid
flowchart LR
    U["Client / ALB"] --> API["order-api (Spring Boot trên ACK)"]
    API --> INV["inventory-api qua HTTP"]
    API --> DB["RDS MySQL - nguồn dữ liệu đơn hàng"]
    API --> CACHE["Tair / Redis - dữ liệu cache"]
    API --> OSS["OSS - file hóa đơn"]
    API --> MQ["Queue / event service"]
    MQ --> WORK["Java worker trên ECS"]
    WORK --> EXT["Payment / email provider"]
    API -.-> OBS["ARMS / SLS / CloudMonitor"]
    WORK -.-> OBS
    INV -.-> OBS
```

Một lỗi của `inventory-api` có thể khiến API chờ đến timeout; nếu HTTP client không có timeout, request threads cạn. Nếu retry không giới hạn, client tăng tải lên dependency đang lỗi. RDS mất kết nối có thể làm giao dịch tạo đơn hàng không commit. OSS trả 503 có thể chặn tạo hóa đơn nhưng **không nhất thiết cần chặn toàn bộ API duyệt danh sách đơn hàng**.

### 3.2. Critical và optional dependencies

| Dependency | Loại nghiệp vụ | Ví dụ khi lỗi | Chính sách an toàn |
| --- | --- | --- | --- |
| **RDS MySQL – tạo đơn hàng** | Critical, authoritative write | DB connection timeout | **Fail closed** với thao tác tạo đơn; không trả “đã tạo thành công” nếu chưa xác minh commit |
| **Inventory HTTP – xác nhận tồn kho** | Critical khi chốt đơn, optional khi hiển thị thông tin | 503 hoặc latency cao | Hiển thị **UNKNOWN** ở UI; không kết luận có hàng và chốt đơn nếu chưa xác nhận |
| **Redis/Tair – cache danh mục** | Optional/read optimisation | Cache unavailable | Cache miss → đọc nguồn chính có rate limit; tránh cache stampede |
| **OSS – upload hóa đơn** | Có thể xử lý async nếu nghiệp vụ cho phép | Upload 5xx/timeout | Outbox/job retry idempotent; công khai trạng thái `PENDING`, không khẳng định file đã có |
| **Queue/Event service** | Critical cho delivery async, tùy yêu cầu | Publish timeout, broker unreachable | Transactional outbox, idempotent consumer, kiểm tra DLQ và backlog |
| **Payment provider** | Critical external side effect | Client timeout sau request thanh toán | Không retry POST mù quáng; kiểm tra payment status qua idempotency key |
| **SLS/monitoring** | Observability dependency | Agent/endpoint lỗi | Không chặn request nghiệp vụ chỉ vì log pipeline tạm trễ; cảnh báo blind spot riêng |
| **ACR** | Dependency deploy/scale | ImagePullBackOff | Node/pod đang chạy có thể tiếp tục; rollout/scale mới bị ảnh hưởng |

**Không phải mọi dependency đều nên có fallback trả dữ liệu giả.** Fallback hợp lệ cho read-only UI có thể là “tình trạng chưa xác định”; fallback giả thành công ở thanh toán hoặc tạo đơn hàng là lỗi nhất quán dữ liệu nghiêm trọng.

### 3.3. Xác định failure mode

Trong checklist, mô tả lỗi cụ thể chứ không ghi chung “RDS lỗi”:

- **Latency:** tăng 100–1500 ms hoặc vượt client deadline.
- **Error:** HTTP 429, 500, 503; SQL transient connection timeout; OSS 5xx.
- **Availability:** connection refused, DNS failure, TLS handshake error hoặc broker unavailable.
- **Partial availability:** 10% request lỗi trên một instance, một AZ bị mất, một số shard chậm.
- **Stale data:** cache trả bản ghi cũ, replica lag.
- **Resource exhaustion:** thread/connection pool đầy, CPU throttling, disk/IO bị treo.
- **Data consistency:** request đã commit nhưng client nhận timeout; event được phát hai lần.

Mỗi loại lỗi cần giả thuyết khác nhau. Ví dụ “HTTP 503” dễ phát hiện hơn “request bị treo chưa timeout”; thử mỗi lỗi riêng trước khi kết hợp.

## 4. Đặt giả thuyết và steady-state metrics

### 4.1. Mẫu một thí nghiệm có thể kiểm chứng

Giả thuyết cho `inventory-api`:

> **Khi 20% request kiểm tra tồn kho từ canary staging nhận HTTP 503 trong 3 phút, `order-api` vẫn phục vụ trang danh sách đơn hàng với tỷ lệ thành công tối thiểu 99%, p95 dưới 400 ms; riêng bước xác nhận tồn kho phải trả trạng thái rõ ràng “không xác định”, không bán quá tồn, không làm cạn connection pool.**

Giả định các chỉ số và giới hạn được lấy từ baseline của **môi trường lab**, không phải SLA chung. Giả thuyết đủ tốt phải ghi:

1. **Target:** một endpoint/dependency, deployment, namespace và canary cohort xác định.
2. **Steady state:** SLI trước lỗi, cửa sổ đo và traffic/độ tải tối thiểu.
3. **Fault model:** loại lỗi, tỷ lệ, độ trễ, thời lượng và kỹ thuật áp dụng.
4. **Expected behavior:** API nào nên thành công, API nào được fail fast.
5. **Guardrails:** threshold abort, max duration, người có quyền stop và rollback.
6. **Telemetry:** metrics/logs/traces, alert receiver, trace correlation ID.
7. **Recovery:** tắt fault, chờ circuit breaker half-open rồi verify.
8. **Evidence:** bảng before/during/after và giả thuyết PASS/FAIL/INCONCLUSIVE.

### 4.2. Chọn SLIs và error budget

| SLI | Cách đo | Giá trị ví dụ trong lab |
| --- | --- | --- |
| Availability endpoint đọc | Số HTTP responses hợp lệ theo hợp đồng / số request hợp lệ | ≥ 99% trong cửa sổ 3 phút có traffic đủ lớn |
| Error rate business write | Số đơn sai/trùng/không hoàn tất / tổng đơn thử | **0 lỗi sai dữ liệu** trong test |
| Latency p95/p99 | Percentile latency từ ARMS/PTS/metric hoặc client | p95 đọc ≤ 400 ms theo baseline |
| Retry amplification | Tổng downstream attempts / số user request ban đầu | ≤ 2 attempts/request trên read-only request thử |
| In-flight requests | Request/connections đang chờ dependency | Không vượt capacity pool |
| Circuit breaker state | CLOSED, OPEN, HALF_OPEN và số rejected calls | OPEN khi vượt ngưỡng, hồi phục khi dependency khỏe |
| Saturation | CPU, heap, thread pools, HikariCP connections, queue depth | Không cạn liên tục hoặc gây ảnh hưởng endpoint khác |
| Alert latency | Thời gian từ lỗi có điều kiện tới thông báo đúng người | ≤ thời hạn on-call đã đặt |
| Recovery time | Từ khi dừng bơm lỗi đến khi SLI hồi phục | Ví dụ ≤ 2 phút trong staging |

**SLO** có thể là “99,9% request hợp lệ trong tháng” còn **error budget** là phần không đáp ứng cho phép. Một cửa sổ chaos test chỉ 3 phút không chứng minh SLO tháng, nhưng có thể đo khả năng chịu lỗi trong điều kiện cụ thể. Không chọn p95 thấp hơn bình thường chỉ để thí nghiệm “thất bại đẹp mắt”; benchmark trước.

### 4.3. Đo baseline thật trước khi inject

Chạy một kịch bản workload ổn định đủ thời gian trong staging:

```text
Baseline window: 10 phút
Traffic: 50 requests/second qua test client (ví dụ)
Read order success rate: 99.95%
Read order p95: 160 ms
Inventory calls: 1 request per user request
DB pool active connections: 8/30
Memory/CPU: trong ngưỡng ổn định
Alert: không có cảnh báo lỗi

Đây là dữ liệu mô phỏng để giải thích cách ghi kết quả,
không phải số đo thu được từ Alibaba Cloud.
```

Trong một thử nghiệm, cố giữ **workload, dataset, image digest, config revision và thời gian** đủ ổn định để suy luận tác động của lỗi. Nếu HPA vừa scale, database migration đang chạy hoặc mạng staging đã lỗi trước khi inject, kết quả dễ gây hiểu nhầm.

## 5. Preflight và giới hạn ảnh hưởng (blast radius)

### 5.1. Danh sách bắt buộc trước khi tạo lỗi

- **Môi trường:** bắt đầu trên local test/staging; phân biệt rõ resource ID, RAM account, region, ACK cluster và namespace. Không chọn `kube-system` hay shared production nodes.
- **Scope:** chỉ 1 Pod/canary label, 1 test-only dependency hoặc một nhóm request có header riêng; không target mọi IP/pod/người dùng.
- **Dữ liệu:** dùng tài khoản sandbox, dữ liệu giả lập; không bơm lỗi vào thanh toán thật, DB production hoặc object khách hàng.
- **Giới hạn:** có max duration, percent lỗi và concurrency bounds, cùng *hard stop* bằng timeout/hủy thí nghiệm.
- **Dự phòng:** lệnh/quy trình cleanup đã thử, quyền stop không phụ thuộc cùng đường mạng đang bị fault.
- **Quan sát:** dashboards hiển thị live, ARMS/SLS/CloudMonitor data và on-call đã xác nhận.
- **Phê duyệt:** ticket, chủ sở hữu service/dependency, người chịu trách nhiệm an toàn và stop operator.
- **Triển khai:** release/backup/maintenance windows không trùng bài test; không thay image và schema trong lúc đo.
- **Rollback:** biết thay đổi manifest/network/rule/process nào cần khôi phục, không chỉ “đợi lỗi tự hết”.
- **Dừng sớm:** abort nếu tác động vượt cohort, mất bảo đảm dữ liệu, 5xx tăng ngoài dự đoán hoặc telemetry mất.

### 5.2. Stop conditions phải cụ thể

Một bảng **ví dụ đào tạo**, cần hiệu chỉnh theo baseline và SLO thật:

| Điều kiện | Ngưỡng dừng thử nghiệm | Vì sao |
| --- | --- | --- |
| Error rate endpoint không thuộc scope | > 2% trong 60 giây có đủ mẫu | Chặn ảnh hưởng lan sang workload khác |
| p95 latency endpoint chủ chốt | > 800 ms trong 60 giây | Phát hiện cascade |
| HikariCP active/maximum | > 90% trong 30 giây | Tránh DB pool starvation |
| Queue backlog | > 2 lần baseline và còn tăng | Tránh backlog khó phục hồi |
| Duplicate order/payment | **Bất kỳ lỗi xác nhận nào** | Dừng ngay vì vi phạm dữ liệu |
| Không thể đọc metrics/alert | Mất quan sát > 30 giây | Không tiếp tục khi không đo được tác động |
| Bất kỳ traffic production nào bị ảnh hưởng | > 0 request xác nhận ngoài scope | Dừng ngay nếu lab đáng lẽ cô lập |
| Thời gian inject | Tối đa 3 phút | Giới hạn blast radius theo thời gian |

**Stop condition không chỉ là cảnh báo.** Cần cơ chế thao tác stop/rollback bằng quyền được phân công và đường điều khiển còn khả dụng nếu lỗi cắt network đang thử.

## 6. Công cụ diễn tập lỗi phù hợp trên Alibaba Cloud

### 6.1. Ma trận công cụ

| Công cụ | Lớp lỗi phù hợp | Ưu điểm | Điều kiện/giới hạn |
| --- | --- | --- | --- |
| **Mock/stub/WireMock/MockServer** | HTTP 4xx/5xx, delayed response, malformed payload | Rẻ, cô lập, dễ chạy CI | Không kiểm chứng mạng cloud thật |
| **Proxy fault trong staging** như Toxiproxy | Latency, reset, timeout TCP một kết nối | Thử client timeout/pool thực hơn stub | Phải bảo đảm ứng dụng chỉ dùng proxy test |
| **ChaosBlade** mã nguồn mở | Pod/container/node/network/CPU/IO/JVM theo executor | Có CLI/Operator và nhiều fault modes | Cần quyền đặc biệt, tương thích ACK/runtime, phạm vi hẹp |
| **AHAS Chaos Engineering** | Drill có agent/probe, topology và orchestration theo chức năng đang khả dụng | Có trải nghiệm console tích hợp trên ECS/ACK | Xác minh trạng thái sản phẩm, edition, region, module được cấp quyền |
| **ECS Cloud Assistant fault drills** | CPU, memory, network, process, disk, instance | Có plugin/sandbox scenarios chính thức trên ECS | Có thể gây downtime; không dùng trên ECS mang dữ liệu quan trọng |
| **Kubernetes/ACK primitives** | Replica loss, scheduling, drain/canary | Sẵn có, dễ quan sát Kubernetes Events | Không phải mô phỏng mọi lỗi; thao tác nhầm có thể ảnh hưởng cluster |
| **PTS/load generator** | Giữ workload ổn định và đo ảnh hưởng | Đo latency/throughput dưới lỗi | Không tự tạo dependency fault nếu không phối hợp công cụ khác |
| **ARMS/SLS/CloudMonitor** | Observability và cảnh báo | Ghi bằng chứng trước/during/after | Chúng không thay injector hoặc kiểm chứng nghiệp vụ |

**AHAS:** tài liệu vẫn mô tả **Chaos Engineering** và các probe cho ECS/ACK, nhưng một số module AHAS trước đây đã chuyển dịch/ngừng hoạt động. Không mặc định mọi tính năng AHAS, Sentinel hoặc “traffic protection” vẫn được cung cấp trong cùng UI. Kiểm tra tài liệu/console và khả năng mua theo account/region đang dùng; dùng MSE/Microservice Governance cho những tính năng đã được chuyển dịch nếu phù hợp.

### 6.2. ECS Cloud Assistant fault drills

Tài liệu Alibaba Cloud ECS cập nhật 2026 mô tả các plugin **Cloud Assistant** thực hiện các kịch bản như high CPU, OOM, network packet loss, latency, IO load và downtime. Plugin có thao tác **inject** và **recover**, ví dụ dạng tổng quát:

```text
# Mô tả interface của plugin, KHÔNG phải lệnh thực hành để chạy trực tiếp.
CloudAssistantFaultPlugin(
  target = one-authorized-disposable-ECS,
  scenario = "network-latency" or "high-cpu",
  action = "inject",
  bounded_params = reviewed-test-values
)

CloudAssistantFaultPlugin(
  target = same-ECS,
  action = "recover"
)
```

Tài liệu có plugin `ecsgo-scarlet` cảnh báo rõ **không dùng trên production hoặc máy có dữ liệu quan trọng**. Một số kịch bản kernel panic có thể restart host; chúng **không phù hợp** làm bước mở đầu trong bài học. Nếu làm lab ECS, chọn **instance disposable**, backup/network cô lập, Cloud Assistant status normal và chỉ làm theo tham số/recover lệnh chính thức của **plugin/version** đang chạy.

### 6.3. ChaosBlade trên ACK

ChaosBlade/ChaosBlade Operator có thể mô phỏng fault ở Node, Pod, Container, Network, Process, CPU, Memory hoặc Disk. Một số kịch bản Kubernetes còn thay PodSpec, DNS hoặc resource settings và có thể ảnh hưởng nhiều Pod nếu selector rộng. Kiểm tra:

1. Cluster/namespace staging riêng, Kubernetes version/runtime tương thích.
2. Operator/CRD và executor được cài theo tài liệu dự án **đã pin version**.
3. RBAC tối thiểu, admission policy cấm injection vào namespaces hệ thống.
4. Selector labels và exact target Pod/Deployment đã review.
5. Experiment timeout, cách query status, **destroy/recover** và bước verify Kubernetes.
6. Khả năng kết nối tới API server và quyền stop từ bên ngoài failure scope.

Không dùng một ví dụ `blade create` nhắm vào node production: các fault về network/DNS/disk có thể ảnh hưởng cả workload ngoài bài thử. Đối với bài đầu, chỉ cần dùng mock/test proxy, **không bắt buộc** cài ChaosBlade.

## 7. Thiết kế một experiment manifest có thể review

Để tự động hóa nội bộ, có thể chuẩn hóa metadata thí nghiệm. **Đây là schema tự định nghĩa của nhóm**, không phải CRD hoặc API chính thức của AHAS/ChaosBlade:

```yaml
apiVersion: training.example/v1
kind: ChaosExperimentPlan
metadata:
  name: inventory-503-canary
  owner: order-platform
  ticket: "CHAOS-LAB-007"
spec:
  environment: staging
  account: "sandbox-only"
  region: ap-southeast-1
  target:
    service: inventory-api
    namespace: order-staging
    cohortHeader: "X-Chaos-Lab: inventory-503-007"
  hypothesis: "Read API remains available; inventory is UNKNOWN"
  steadyState:
    requestRateRps: 50
    readSuccessRateMinimum: 0.99
    readP95MsMaximum: 400
  fault:
    type: http-503
    ratio: 0.20
    maxDurationSeconds: 180
  abortConditions:
    unrelatedEndpointErrorRateMaximum: 0.02
    paymentDuplicateCountMaximum: 0
    lostTelemetrySecondsMaximum: 30
  evidence:
    - application-metrics
    - arms-traces
    - structured-logs
    - business-consistency-report
  cleanup:
    method: "disable-fault-on-test-stub"
    owner: "sre-oncall"
```

Schema này cần bộ validator riêng trước khi dùng tự động. Một dòng YAML ở `metadata` **không tự cưỡng chế blast radius**; hệ thống injector, admission controller, network và quyền cũng phải thực thi hạn mức. Thuộc tính `arms-traces` chỉ là nhãn evidence minh họa; không phải tên API ARMS.

### 7.1. Experiment review gate

Một PR mô tả thí nghiệm nên kiểm tra:

- Target có đúng **sandbox/staging namespace**, không dùng wildcard cross-account/cross-region?
- Lỗi có TTL ngắn và cleanup action đã thử?
- Có **steady state metrics**, minimum sample count và điều kiện abort?
- Có owner và on-call sẵn sàng?
- Có kiểm soát dữ liệu ngoài scope, PII, payment và RDS writes?
- Có thể phân biệt **mất quan sát** với “không có lỗi” không?
- Có kế hoạch rollback config sau khi thí nghiệm kết thúc?

## 8. Lớp bảo vệ ứng dụng: timeout, retry, circuit breaker, bulkhead và fallback

### 8.1. Cơ chế nào giải quyết lỗi nào?

| Cơ chế | Mục đích | Sai lầm dễ gặp |
| --- | --- | --- |
| **Timeout/deadline** | Chặn dependency treo làm cạn request threads | Chỉ timeout ở gateway, HTTP client không có deadline |
| **Retry có giới hạn** | Khôi phục transient 5xx/network jitter | Retry POST không idempotent, retry nhiều tầng dẫn tới bão request |
| **Exponential backoff + jitter** | Giãn lần thử, tránh synchronized retry | Mọi client cùng retry sau đúng 1 giây |
| **Circuit breaker** | Mở mạch để fail fast khi failure rate/slow calls cao | Fallback trả thành công giả, cửa sổ metrics quá nhỏ |
| **Bulkhead** | Giới hạn concurrency và cách ly tài nguyên | Để một dependency lỗi chiếm hết thread pool |
| **Rate limiter** | Giảm request upstream/downstream theo budget | Đặt limit thấp hơn nhu cầu bình thường làm trễ mọi người dùng |
| **Fallback/graceful degradation** | Duy trì chức năng không thiết yếu bằng trạng thái hạn chế | Dùng stale data cho quyết định thanh toán/tồn kho |
| **Outbox/idempotency** | Bảo đảm side effects không trùng khi retry/replay | Tin rằng HTTP timeout nghĩa là server chưa commit |
| **Load shedding/backpressure** | Từ chối tải dư thừa trước khi cascade | Cho request chờ vô hạn làm memory/queue tăng |

Một hệ thống có **3 tầng**, mỗi tầng retry 3 lần, có thể tạo tới **27 attempts** cho một request ở backend cuối trong đường đi đơn giản; đó là lý do phải **đặt retry budget end-to-end**, không chỉ số retries cục bộ.

### 8.2. Tính toán deadline

Ví dụ mục tiêu client trả response trong **1.000 ms**:

```text
Gateway total deadline           = 1000 ms
Request validation/auth          = 100 ms
Inventory HTTP client timeout    = 300 ms
RDS operation reserve            = 350 ms
Serialization/queue margin       = 150 ms
Remaining buffer                 = 100 ms

Một retry thứ hai mất 300 ms có thể không còn phù hợp
nếu request đã tiêu hết phần lớn deadline.
```

Đây là ví dụ ngân sách thời gian, không phải cách đo latency độc lập thực tế. Với **parallel calls**, tổng elapsed time không đơn giản bằng tổng từng chặng; phải lấy **remaining deadline** từ context request, kiểm tra connection acquisition timeout và tránh thread pool chờ lâu.

### 8.3. Giới hạn retry theo phương thức

- `GET /inventory/{sku}` đọc trạng thái: có thể retry **một lần** cho lỗi tạm thời, nếu API thực sự idempotent và không có side effect.
- `POST /payments`: chỉ retry khi provider có **idempotency key** và contract cho phép; timeout không chứng minh chưa charge.
- `PUT OSS object`: kiểm tra ETag/version/checksum và tính idempotency của request, multipart upload session; không upload trùng file vô kiểm soát.
- `INSERT order`: nếu client nhận timeout sau commit, phải tra order bằng request ID/idempotency key trước khi tạo lại.
- Publish queue: phải có event ID và duplicate detection ở consumer.

## 9. Spring Boot 3 + Resilience4j: ví dụ bảo vệ dependency HTTP

### 9.1. Chuẩn bị dependency

Trong ứng dụng Java 21 + Spring Boot 3, dùng phiên bản **Resilience4j tương thích** do dependency management của dự án chọn. Với Maven:

```xml
<!-- Phần dependencies minh họa, version/BOM được quản lý ở dự án. -->
<dependencies>
  <dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-spring-boot3</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-aop</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
</dependencies>
```

Cần chọn version `resilience4j-spring-boot3` hợp với Spring Boot 3 và quản lý bằng version/BOM trong `dependencyManagement`. Nếu dùng **WebFlux/Reactor**, bổ sung module `resilience4j-reactor` và kiểm tra cách dùng reactive annotations; ví dụ dưới đây dành cho **Spring MVC đồng bộ**.

### 9.2. Cấu hình theo từng dependency

Ví dụ `application.yaml`:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      inventoryRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallRateThreshold: 60
        slowCallDurationThreshold: 350ms
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
        registerHealthIndicator: false
  retry:
    instances:
      inventoryRead:
        maxAttempts: 2
        waitDuration: 100ms
        enableExponentialBackoff: true
        exponentialBackoffMultiplier: 2
        retryExceptions:
          - java.io.IOException
          - org.springframework.web.client.ResourceAccessException
  bulkhead:
    instances:
      inventoryRead:
        maxConcurrentCalls: 12
        maxWaitDuration: 0ms

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

Các ngưỡng là ví dụ cho staging, phải tinh chỉnh theo workload. **Không expose Actuator metrics/public internet không có xác thực**. `registerHealthIndicator: false` ở đây tránh biến trạng thái circuit breaker OPEN thành kết luận Kubernetes liveness không khỏe: nếu liveness liên tục restart Pod chỉ vì upstream lỗi, cascade có thể nặng hơn.

**Timeout HTTP client phải cấu hình riêng.** `CircuitBreaker` và `Bulkhead` không tự bảo đảm socket/read timeout. Với lời gọi đồng bộ, `TimeLimiter` không nên được thêm tùy tiện rồi kỳ vọng nó ngắt mọi blocking socket; đặt connect/read/response timeout đúng trên RestClient/HTTP client.

### 9.3. Java code: fallback đọc, không làm giả đơn hàng

```java
import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import io.github.resilience4j.retry.annotation.Retry;
import io.github.resilience4j.bulkhead.annotation.Bulkhead;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class InventoryReadClient {
    private final RestClient restClient;

    public InventoryReadClient(RestClient.Builder builder) {
        // Base URL phải trỏ tới inventory stub trên staging
        // hoặc inventory service đã được phân quyền ở production.
        this.restClient = builder
            .baseUrl("http://inventory-api.order-staging.svc.cluster.local")
            .build();
    }

    public enum Availability { AVAILABLE, UNAVAILABLE, UNKNOWN }

    public record InventoryView(String sku, Availability availability) {}

    @Retry(name = "inventoryRead")
    @CircuitBreaker(name = "inventoryRead", fallbackMethod = "fallback")
    @Bulkhead(name = "inventoryRead")
    public InventoryView getForDisplay(String sku) {
        // Chỉ dùng cho màn hình đọc trạng thái; REST client
        // còn cần connect/read timeout riêng, cấu hình bên ngoài.
        return restClient.get()
            .uri("/inventory/{sku}", sku)
            .retrieve()
            .body(InventoryView.class);
    }

    private InventoryView fallback(String sku, Throwable error) {
        // Không được suy UNKNOWN là AVAILABLE khi xác nhận đơn.
        return new InventoryView(sku, Availability.UNKNOWN);
    }
}
```

**Giới hạn ví dụ:** URL đang là **namespace staging**, chỉ dùng trong bài lab. Ở production, cấu hình qua property/Service Discovery/HTTPS theo yêu cầu. Đoạn mã sẽ chạy khi app có RestClient và các dependencies phù hợp, nhưng chưa khai báo timeout/socket policy và exception classification đầy đủ. `fallback` có thể xử lý cả exception không dự kiến; thực tế nên hạn chế theo loại lỗi, phân biệt malformed response/bug, và ghi telemetry có giới hạn. **Không dùng kết quả `UNKNOWN` để quyết định đặt hàng**, vì ví dụ chỉ dành cho read-only display.

### 9.4. Một bẫy: annotation order và retry counting

Resilience4j áp dụng các aspects theo cấu hình/phiên bản; việc gắn cả `@Retry`, `@CircuitBreaker` và `@Bulkhead` **không tự định nghĩa thứ tự nghiệp vụ mong muốn**. Tùy thứ tự, circuit breaker có thể đếm mỗi attempt hoặc mỗi user request, fallback có thể trả giá trị trước khi retry được áp dụng. Trong bài thực hành phải đo:

- Mỗi user request tạo bao nhiêu downstream attempts?
- Lỗi 503/timeout có được tính vào circuit breaker hay bị fallback che?
- OPEN xảy ra sau bao nhiêu request, có đúng `minimumNumberOfCalls`?
- Bulkhead có chặn khi đạt concurrency và trả trạng thái dễ hiểu?
- Khi dependency khỏe lại, HALF_OPEN có probe và chuyển CLOSED đúng?

Nếu cần kiểm soát chặt chẽ thứ tự, dùng **functional decoration** thay cho annotation hoặc cấu hình aspect order theo tài liệu đang dùng. Không kết luận chỉ từ YAML rằng số attempts sẽ đúng.

## 10. Thí nghiệm 1: inventory HTTP trả lỗi và chậm

### 10.1. Thiết kế thử nghiệm an toàn

**Target:** `inventory-api` là một **stub riêng trong namespace staging**; `order-api` staging được cấu hình gọi stub, không dùng dịch vụ thật. Injector đổi hành vi **của stub** theo một nhóm request có header `X-Chaos-Lab`, không tác động traffic production.

Các bước:

1. Xác minh namespace, endpoint và cấu hình của client: dependency thật **không** bị thay DNS/route.
2. Thiết lập workload `GET /orders` và `GET /inventory` ổn định 10 phút, ghi baseline.
3. Staging stub trả bình thường cho request không có test header.
4. Trong **3 phút**, với cohort lab, stub trả 503 cho 20% request; sau đó thử fixed delay 1.200 ms vượt timeout 300 ms.
5. Theo dõi p95 API, retry count, circuit state, HikariCP/HTTP pool và error log.
6. Kết thúc thử nghiệm bằng cách **tắt test mode của stub**; xác minh mọi traffic trở về baseline và circuit breaker CLOSED.
7. Lưu số request, số lần retry/failed, alerts, time to recover và kết luận so với giả thuyết.

```mermaid
sequenceDiagram
    autonumber
    participant C as Test client
    participant A as order-api staging
    participant I as inventory-api test stub
    participant O as ARMS/SLS
    C->>A: GET /inventory/SKU-1 (X-Chaos-Lab)
    A->>I: GET /inventory/SKU-1
    I-->>A: 503 hoặc response trễ hơn timeout
    A->>O: retry/circuit-breaker metrics & trace
    A-->>C: UNKNOWN (chỉ hiển thị)
    Note over A,I: Sau TTL, stub về trạng thái healthy
    C->>A: GET /inventory/SKU-1
    A->>I: GET /inventory/SKU-1
    I-->>A: 200 với availability thật
    A-->>C: Kết quả từ dependency
```

### 10.2. Dự đoán PASS/FAIL

**PASS khi:**

- API đọc có thể trả `UNKNOWN` hoặc degraded response đã được contract chấp nhận, **không chờ vô hạn**.
- Không có lệnh tạo đơn hoặc thanh toán nào được xác nhận thành công dựa trên tồn kho chưa kiểm chứng.
- Retry ở mức đã thiết kế, không tạo amplification quá budget.
- Circuit breaker chuyển đúng trạng thái sau đủ mẫu; bulkhead chặn khi hết slot.
- Dependency hồi phục và circuit tự trở về CLOSED theo ngưỡng; không cần restart ứng dụng.
- Cảnh báo và dashboard thể hiện sự cố với độ trễ đã đặt; không lộ thông tin nhạy cảm.

**FAIL khi:** request threads cạn, 5xx lan sang API không liên quan, timeout không phát huy tác dụng, dữ liệu đơn hàng sai, circuit vẫn OPEN dù dependency khỏe, hoặc không có telemetry.

**INCONCLUSIVE khi:** lượng request quá ít để circuit breaker mở, metric bị thiếu, test header không đến stub hoặc fault injector không thực sự tạo lỗi. Không ghi “PASS” chỉ vì không thấy lỗi.

## 11. Thí nghiệm 2: RDS/MySQL chậm hoặc cạn connection pool

### 11.1. Vì sao đây là lỗi khác HTTP 503?

Với RDS, một query chạy lâu có thể giữ **DB connection**; nhiều request đồng thời tạo pool starvation dù CPU ứng dụng thấp. Nếu retry query/transaction không hiểu commit semantics, có thể tạo dữ liệu trùng hoặc deadlock nặng hơn.

Không tắt RDS production hoặc thực hiện query khóa bảng lớn để “test”. Trong staging có thể dùng:

- **Fake repository/JDBC proxy** trả lỗi `SQLTransientConnectionException` hoặc mô phỏng mất connection.
- Dataset nhỏ, một query chậm có kiểm soát trong **database staging riêng**.
- Test container/local MySQL riêng cho integration test.
- Giới hạn concurrent requests và duration để không cạn resource chung.

### 11.2. Giả thuyết

> Khi một phần query tồn kho vào RDS staging vượt 300 ms, `order-api` áp dụng query timeout/connection pool limit và trả lỗi nghiệp vụ rõ ràng. Endpoint độc lập như `GET /health/readiness` và các request không dùng DB phải giữ khả năng phục vụ trong phạm vi thiết kế. Không có transaction được xác nhận thành công khi commit chưa được xác minh.

**Theo dõi:** HikariCP active/idle/pending, connection acquisition timeout, JDBC query latency, RDS QPS/CPU/IOPS, thread dumps khi an toàn, HTTP p95, transaction rollback count và alert dependency. Không đánh giá chỉ bằng `pod Ready=TRUE`.

### 11.3. Hành vi kỳ vọng

- Có **connection timeout**, query/read timeout phù hợp, pool size/queue giới hạn.
- Không mở quá nhiều connection vì mỗi retry tạo thêm connection mới không kiểm soát.
- Khi dependency không khỏe, **fail fast** với lỗi đọc có thể retry ở phía client nếu contract cho phép.
- Với write transaction, cần đánh giá **commit outcome** trước khi retry; dùng business idempotency key và unique constraint.
- Sau khi hết fault, pool phục hồi, request latency trở về baseline mà không cần tăng ECS/ACK replicas vô hạn.
- Kết quả phải ghi cả **liệu backup/PITR có cần không**; connection timeout thường không cần restore database, trừ khi sự cố gây corrupt dữ liệu.

## 12. Thí nghiệm 3: OSS trả 503 hoặc upload timeout

### 12.1. Phân biệt download và upload

| Thao tác | Lỗi giả lập | Điều cần chứng minh |
| --- | --- | --- |
| `GET Object` | 503/throttling/latency | Retry hạn chế, trả trạng thái đọc thất bại rõ ràng, không chặn API không liên quan |
| `PUT Object` | Response timeout sau upload có thể đã thành công | Kiểm tra object/version/checksum trước khi upload lại |
| Multipart upload | Một part lỗi | Retry part idempotent theo SDK, hủy multipart upload dang dở theo policy |
| `List Objects` | API bị throttled | Phân trang, backoff, không list toàn bucket liên tục |
| OSS credential/KMS denied | 403/AccessDenied | Không retry 403 vô hạn; kiểm tra RAM/KMS và dừng nghiệp vụ an toàn |

Nếu tạo hóa đơn có thể **bất đồng bộ**, hệ thống có thể commit đơn hàng với trạng thái `INVOICE_PENDING`, đẩy công việc vào outbox, retry có giới hạn và chuyển DLQ khi quá thời gian. **Không trả file URL thành công** khi chưa chắc object đã tồn tại.

### 12.2. Kịch bản lab

1. Tạo **fake OSS adapter** trong integration test hoặc bucket staging chứa dữ liệu giả. Không sửa policy bucket production.
2. Inject lỗi 503 cho 20% `GET`, upload timeout tại client cho một số `PUT` trong adapter.
3. Kiểm tra RetryPolicy/OSS SDK, số attempts và metric của file.
4. Với mỗi object, đối chiếu **version ID/ETag/checksum** và application metadata trong DB.
5. Xác nhận không có object trùng với business ID, không có orphan multipart uploads chưa xử lý theo lịch.
6. Disable fault, chạy reconciliation job và xác minh hóa đơn được tạo đủ **một bản logic**.

**Không nhầm ETag với checksum tổng thể trong mọi trường hợp**, đặc biệt với multipart uploads; kiểm tra cơ chế checksum được OSS/SDK hỗ trợ.

## 13. Thí nghiệm 4: cache Tair/Redis unavailable hoặc dữ liệu stale

### 13.1. Lỗi cache có thể làm quá tải database

Khi Redis/Tair unavailable, ứng dụng thường fallback đọc RDS. Nếu **1.000 request/giây** đồng loạt đọc cùng một khóa, RDS có thể nhận một lượng request chưa từng được thiết kế chịu, gây cascade. Vì vậy **fallback vào DB** phải kèm:

- **Per-key request coalescing/single-flight** hoặc giới hạn concurrency.
- Rate limiting và caching TTL có jitter để giảm cache stampede.
- Bulkhead riêng cho read DB fallback.
- Đo RDS connection pool, QPS, p95 trước khi bật fallback cho mọi endpoint.
- Chọn stale cache **chỉ** với dữ liệu không quyết định tiền/đơn hàng, có TTL tuổi dữ liệu tối đa công khai.

### 13.2. Bài lab

- Inject connection refused/timeout vào **test Redis endpoint** hoặc fake CacheRepository trong staging.
- Giữ traffic vào endpoint catalog ở mức đã định; đo ratio cache hit/miss, RDS QPS và request latency.
- Kiểm tra circuit breaker của cache OPEN và không kéo cạn RDS pool.
- Hồi phục cache, xác minh reconnect, reload và không phục vụ dữ liệu stale quá giới hạn.

**Không thực hiện `FLUSHALL`, xóa dữ liệu Tair/Redis thật hoặc shutdown instance** chỉ để mô phỏng lỗi; những hành động đó là kiểm thử phá hủy dữ liệu, không cần cho mục tiêu fault tolerance cơ bản.

## 14. Thí nghiệm 5: queue/event service timeout và xử lý trùng

### 14.1. Những trường hợp thực tế

- Producer publish event thành công nhưng **không nhận ACK**, nên có nguy cơ retry và tạo duplicate.
- Consumer xử lý xong business transaction nhưng crash **trước khi ACK**, nên message được giao lại.
- Broker unavailable, backlog tăng; worker ECS/ACK bị restart.
- Dead-letter queue quá lớn hoặc retry delay bị cấu hình quá ngắn.
- Thứ tự message thay đổi giữa partitions/consumer groups tùy service và mode.

### 14.2. Giả thuyết dữ liệu

> Dù một event `order.created` được giao hai lần, hệ thống chỉ tạo **một** tác động nghiệp vụ (một bản ghi shipment, một khoản thanh toán), và sau 2 phút broker giả lập lỗi rồi phục hồi, backlog giảm về mức baseline trong thời hạn đã đặt.

Một consumer mẫu phải dùng **idempotency key** và transaction/unique constraint:

```text
receive(event):
    require event.id and event.business_key
    begin transaction
      if processed_events contains event.id:
          commit no-op
          ack message
          return
      perform business operation with unique business_key constraint
      record processed_events(event.id)
    commit transaction
    ack message

Nếu commit xong nhưng ACK thất bại, event được nhận lại và
processed_events/unique constraint ngăn trùng tác động.
```

Đây là pseudocode: thứ tự DB commit/ACK cần phù hợp broker và consumer; nếu ghi sang hệ thống ngoài (payment/email), dùng idempotency key phía đối tác hoặc cơ chế xác nhận trạng thái riêng. Không khẳng định **exactly-once business semantics** chỉ vì broker có tính năng exactly-once ở một lớp transport.

### 14.3. Metrics cần thu

**Produce success/timeout, consumer lag, DLQ depth, retries, processing age, duplicate suppressions, error budget và business reconciliation**. Khi fault được tắt, backlog có thể mất nhiều phút để xử lý; kết thúc injector **không có nghĩa dịch vụ đã hồi phục hoàn toàn**.

## 15. Thí nghiệm 6: mất một Pod hoặc một ECS worker

### 15.1. Mục đích

Khác với HTTP dependency fault, kiểm thử mất replica trả lời liệu **high availability, scheduling, readiness, PDB, anti-affinity, node capacity và SLB/ALB health checks** có đáp ứng yêu cầu hay không.

**Kịch bản ít rủi ro:** ở cluster ACK staging riêng, chọn deployment có ít nhất hai Pod và đủ tài nguyên dự phòng. Bằng công cụ chaos được cấp quyền, mô phỏng gián đoạn **một Pod canary** trong thời lượng được giới hạn, không xóa namespace hay sửa node control plane.

### 15.2. Các lệnh quan sát an toàn

```bash
# Chỉ đọc trên cluster staging có kubeconfig đúng.
kubectl config current-context
kubectl get pods -n order-staging -l app=order-api -o wide
kubectl get deployment -n order-staging order-api
kubectl get poddisruptionbudgets -n order-staging
kubectl get events -n order-staging --sort-by=.lastTimestamp
kubectl top pods -n order-staging
```

Chỉ thực hiện thao tác fault/termination với **ChaosBlade/AHAS hoặc phương pháp được phê duyệt**, selector chính xác, TTL và recovery đã xác minh. **PodDisruptionBudget** điều chỉnh các voluntary disruptions do Kubernetes Eviction API, nhưng **không bảo vệ mọi kiểu xóa Pod trực tiếp, process crash hoặc node failure**. Đừng nhầm Pod count đủ với phân tán AZ đủ.

### 15.3. Kiểm chứng

1. ALB/SLB không còn gửi request tới Pod không Ready.
2. Còn ít nhất số endpoint healthy cần cho SLO.
3. Scheduler tạo Pod mới, image có thể pull từ ACR và ServiceAccount/Secrets còn hợp lệ.
4. Các request in-flight có timeout/termination grace và không tạo dữ liệu trùng.
5. Worker có checkpoint/idempotency khi restart.
6. Metrics 5xx, p95, HPA, alert và thời gian hồi phục được ghi lại.

Các thao tác sửa network/kernel/CSI/SLB-managed resources trên ACK được Alibaba Cloud xếp loại **high-risk**. Không dùng chúng làm bài lab mới bắt đầu, kể cả khi có quyền cluster-admin.

## 16. Observability và bằng chứng đo trước–trong–sau

### 16.1. Một dashboard đủ ba mặt

**Trải nghiệm người dùng (RED):** requests, errors, duration theo endpoint và cohort. **Tài nguyên (USE):** utilization, saturation, errors của CPU, memory, connection pools và network. **Nghiệp vụ:** đơn hàng đã commit, số thanh toán xác nhận, hóa đơn đã tạo, duplicate event và queue lag.

Trên Alibaba Cloud có thể kết hợp:

- **ARMS Application Monitoring:** topological dependencies, JVM, HTTP/RPC latency, errors, tracing và dependency call metrics khi đã instrument.
- **CloudMonitor:** ECS CPU/memory/disk/network, ALB/SLB/RDS/OSS metrics và alerts theo loại sản phẩm.
- **Simple Log Service (SLS):** structured JSON logs với `trace_id`, `fault_experiment_id`, `service` và `environment`. Không ghi token/PII trong log.
- **PTS hoặc test client:** phát tải ổn định và so sánh p95/p99, error distribution theo cohort.
- **Kubernetes:** Events, Pod readiness, rollout, autoscaling, resource pressure, restart count.
- **Application data:** row counts/idempotency ledger, payment confirmations, OSS object checksums và DLQ.

### 16.2. Correlation ID và timeline

Ví dụ log **giả lập**:

```json
{
  "timestamp": "2026-11-29T07:31:04.000Z",
  "service": "order-api",
  "environment": "staging",
  "trace_id": "f7ce32fb5d144a10b7b3a02771c1a983",
  "experiment_id": "CHAOS-LAB-007",
  "dependency": "inventory-api",
  "operation": "readStock",
  "outcome": "fallback_unknown",
  "attempts": 2,
  "duration_ms": 315,
  "circuit_state": "OPEN",
  "message": "Inventory unavailable, read-only fallback applied"
}
```

Nên ghi **chính xác thời gian bắt đầu/stop injector**, Git commit/image digest, test cohort, lỗi bơm thực tế và **thời gian telemetry có độ trễ**. ARMS có thể thu thập metrics theo chu kỳ; nếu fault chỉ kéo dài vài giây, dashboard có thể không hiển thị rõ. Chọn độ dài thử nghiệm và query time window phù hợp.

### 16.3. Bảng so sánh giả lập

| SLI | Trước lỗi | Trong lỗi | Sau dừng lỗi | Kết luận |
| --- | ---: | ---: | ---: | --- |
| Read API success | 99,95% | 99,4% | 99,96% | PASS nếu đạt ngưỡng 99% |
| Read API p95 | 160 ms | 340 ms | 165 ms | PASS nếu dưới 400 ms |
| Inventory downstream failure | 0% | 20% | 0% | Inject đã có hiệu lực |
| Retry attempts/request | 1,0 | 1,18 | 1,0 | PASS nếu dưới retry budget |
| DB pool max saturation | 27% | 41% | 28% | Không xuất hiện cascade |
| Duplicate payment/order | 0 | 0 | 0 | Đạt điều kiện toàn vẹn |
| Time to recover | — | — | 48 giây | PASS nếu dưới 2 phút |

Bảng này **chỉ minh họa cách báo cáo**, không phải kết quả từ hệ thống thật. **Không có cảnh báo** trong thí nghiệm khi cần cảnh báo là **một phát hiện cần sửa**, không được tính là thành công.

## 17. Quy trình thực thi một chaos drill có kiểm soát

### 17.1. Runbook theo thời gian

```mermaid
flowchart TD
    R["Review hypothesis, blast radius và ticket"] --> B["Baseline: traffic + metrics + service health"]
    B --> G{"Guardrails, rollback, on-call đã sẵn?"}
    G -->|Không| STOP["Không inject; hoàn thành preflight"]
    G -->|Có| INJ["Bơm lỗi trong staging/canary, TTL ngắn"]
    INJ --> WATCH["Theo dõi SLI, alert, dữ liệu, dependency"]
    WATCH --> AB{"Chạm stop condition?"}
    AB -->|Có| REC["Stop ngay, recover injector, ghi evidence"]
    AB -->|Không| END{"Hết TTL?"}
    END -->|Chưa| WATCH
    END -->|Rồi| REC
    REC --> VERIFY["Verify circuit/pool/queues/data + SLO"]
    VERIFY --> POST["Review hypothesis; ticket cải tiến"]
```

**Pha 0 – Phê duyệt:** scope, experiment owner, test environment, stop operator, SLO và deadline.

**Pha 1 – Baseline:** kiểm tra dependency healthy, đủ load, image digest/Git SHA cố định, dữ liệu sandbox, dashboard/alerts và contact người trực.

**Pha 2 – Fault injection:** bật lỗi có TTL qua stub/proxy; ghi experiment ID. Chỉ 1 loại lỗi và một cohort ở thử nghiệm đầu. Không biến test thành một chuỗi tác vụ ngẫu nhiên không có dữ liệu đối chứng.

**Pha 3 – Quan sát:** theo dõi user-facing SLI, saturation, downstream attempts, idempotency/replay và phạm vi lan truyền. Kiểm tra thực sự có fault như mong muốn; nếu không có, kết quả **INCONCLUSIVE**.

**Pha 4 – Stop/recover:** tắt injector bằng đường điều khiển an toàn, kiểm tra config/route/process/namespace trở về trạng thái ban đầu. **Xóa thí nghiệm khỏi tool không đủ** nếu tài nguyên bị đổi còn tồn tại.

**Pha 5 – Verification:** theo dõi ít nhất tới khi backlog tiêu hết, circuit closed, metrics về baseline, các business checks pass.

**Pha 6 – Review:** lưu bằng chứng, root causes, action items có owner/deadline; quyết định nâng mức độ thử nghiệm hay giữ bài ở staging.

### 17.2. Checklist cleanup

- [ ] Fault đã bị disable/destroy, không còn mock rule hoặc proxy test trỏ production.
- [ ] Network policy/route/SG giữ đúng cấu hình trước test.
- [ ] Không còn Pod stuck, CPU load generator, resource limit tạm hoặc ChaosBlade experiment active.
- [ ] Circuit breaker/HTTP pool/HikariCP phục hồi trong ngưỡng.
- [ ] Hàng đợi không có backlog/DLQ tăng bất thường.
- [ ] Không mất/trùng các sự kiện nghiệp vụ được đánh dấu bằng idempotency key.
- [ ] Secrets/test headers/tokens đã được xử lý theo policy.
- [ ] Dashboard/alert trở về trạng thái bình thường, không bị silence vĩnh viễn.
- [ ] Lưu kết quả, action items và cleanup evidence ở kho nội bộ.

## 18. Những lỗi thiết kế resilience thường bị chaos testing phát hiện

| Triệu chứng | Root cause khả dĩ | Hướng sửa |
| --- | --- | --- |
| Một HTTP dependency chậm kéo toàn bộ API p95 lên cao | Read timeout quá dài hoặc không có | Cấu hình connect/read timeout + global deadline |
| Retry tăng 5xx/CPU của dependency | Retry không giới hạn hoặc nhiều tầng retry | Budget, backoff/jitter, idempotency, circuit |
| Circuit breaker không mở | Minimum calls chưa đủ, lỗi bị fallback che | Kiểm tra aspect order và metrics theo instance |
| Circuit breaker OPEN làm Pod restart liên tục | Liveness gắn trạng thái dependency | Chỉ dùng liveness cho sức khỏe nội bộ, readiness theo policy |
| Cache hỏng làm RDS quá tải | Cache stampede | Bulkhead, single-flight, rate limit và bounded fallback |
| Queue phục hồi nhưng có order trùng | At-least-once delivery + consumer không idempotent | Outbox, dedupe, unique constraints |
| OSS upload timeout nhưng DB báo invoice READY | Không xác minh object outcome | Metadata state machine + checksum/version reconciliation |
| Một Pod chết kéo toàn hệ thống | Replica cùng node/AZ, thiếu capacity, readiness sai | Anti-affinity/topology spread, PDB, autoscaling review |
| API trả 200 nhưng thanh toán không có | Fallback làm giả business success | Fail closed ở writes, status rõ ràng, reconciliation |
| Không có alert lúc fault | Alert chỉ theo infrastructure metric, không có business SLI | ARMS/SLS/API error-rate + minimum sample count |
| Fault chỉ ảnh hưởng một số request, báo cáo “PASS 100%” | Nhầm test cohort hoặc không đo exposure | Cohort tagging, request counts, injection confirmation |
| Sau destroy vẫn lỗi | Injector còn network rule/worker/backlog | Post-cleanup checklist và recheck |
| Không thể dừng injector | Stop path cùng dependency đang bị cắt | Out-of-band control, TTL và người chịu trách nhiệm |

## 19. Bảo mật, chi phí và governance của chaos experiments

### 19.1. Quyền tối thiểu

- **RAM:** tách người xem metrics, người bật experiment và người thay network/ECS; không dùng root AccessKey cho chaos automation.
- **Kubernetes RBAC:** giới hạn experiment controller theo namespace/kind. ChaosBlade Operator có thể cần quyền đặc biệt, vì vậy phải xét kỹ cluster-wide impact.
- **Data protection:** chỉ dùng sandbox data, che `Authorization`/cookie/PII, không log request body nhạy cảm hoặc tạo traffic thanh toán thật.
- **Network:** injector ở staging/VPC riêng, hạn chế egress; không thay shared security group/SLB/ACK control-plane configuration.
- **Audit:** ticket, Git PR, API audit (ActionTrail), service events, time UTC, identity và scope.
- **Separation of duties:** người đề xuất lỗi, người phê duyệt và người stop có vai trò rõ.
- **Kill switch:** có TTL kỹ thuật và cơ chế abort chủ động; nếu mất console quyền thao tác, thử nghiệm phải tự hết hoặc có đường cứu dự phòng đã thử.

### 19.2. Tính chi phí

Chi phí gồm compute của staging/canary, traffic test, ALB, OSS/RDS API calls, CloudMonitor/ARMS/SLS storage, PTS, ChaosBlade operator pods hoặc dịch vụ AHAS theo plan. Một retry storm có thể tăng hóa đơn API và write load; một load test chưa giới hạn có thể tạo log volume lớn.

Ước lượng:

```text
experiment_cost ≈
  environment_compute_minutes
  + test_traffic_and_egress
  + downstream_api_requests_and_storage
  + monitoring_log_ingest_and_retention
  + tool_subscription_if_any
  + engineering_and_recovery_time
```

Đặt **budget/time cap**, test data size và notification cho billing anomalies. Không tạo ECS/RDS mới rồi quên xóa sau lab; dọn theo tài sản đã được tạo **riêng cho thí nghiệm**, không xóa tài nguyên khác vì tên giống nhau.

### 19.3. Đưa vào CI/CD dần dần

1. **Per-PR:** unit/integration fault tests với mock 503, timeout và duplicate delivery; chạy nhanh, không cần cloud credentials.
2. **Nightly staging:** controlled canary drills với test proxy/stub và một nhóm metric; lưu report.
3. **Pre-release:** validate rollback, circuit breaker and queue idempotency với image digest đang được định promote.
4. **Quarterly game day:** diễn tập có on-call, một số fault hạ tầng staging, review runbook, RTO/MTTR và alert escalation.
5. **Production controlled experiments:** chỉ cân nhắc khi tổ chức trưởng thành, có cơ chế chấp thuận riêng, latency/error budget guardrails, canary scope nhỏ và kill switch đã chứng minh; **không phải yêu cầu của bài lab này**.

## 20. Bài thực hành, thang nghiệm thu và câu hỏi ôn tập

### 20.1. Bài A — dependency map

Vẽ dependency graph của `order-api` như mục 3; với mỗi dependency ghi:

- Read/write hay side effect? Đồng bộ hay bất đồng bộ?
- Là **critical** hay **optional** với từng endpoint?
- Failure modes nào có thể xảy ra: 503, timeout, lag, stale data?
- Timeout và retry budget là bao nhiêu?
- Có fallback nào an toàn không? Nếu không, trả trạng thái gì?
- Có metrics/alert và ID để đối soát business result không?

### 20.2. Bài B — controlled 503 trong staging

1. Tạo test-only `inventory-api` stub và bảo đảm production không route vào đó.
2. Chạy 10 phút baseline với read API và workload không chứa dữ liệu thật.
3. Inject 20% HTTP 503 qua stub cho cohort có test header trong 3 phút.
4. Kiểm tra `@Retry`, `@CircuitBreaker`, `@Bulkhead` bằng metrics và traces; xác nhận số downstream attempts thực tế.
5. Tắt fault, chờ circuit half-open/closed; ghi recovery time.
6. Đánh giá **PASS/FAIL/INCONCLUSIVE** so với giả thuyết, không chỉ nhìn HTTP 200.

### 20.3. Bài C — timeout và dữ liệu quan trọng

1. Giả lập HTTP response của inventory chậm hơn client deadline; đo thread/connection usage.
2. Mô phỏng request thanh toán được provider nhận nhưng client timeout; thiết kế idempotency key và API tra trạng thái, **không tạo charge thật**.
3. Với một event `order.created`, giả lập duplicate delivery; chứng minh unique constraint/outbox chặn trùng.
4. Xác minh **không có dữ liệu bị xác nhận thành công giả** khi dependency unavailable.

### 20.4. Bài D — ACK/ECS reliability ở mức an toàn

1. Đọc trạng thái Pod, Deployment, PDB, replicas và capacity trong namespace staging.
2. Soạn experiment plan để một Pod canary không Ready trong thời lượng ngắn bằng công cụ được phép; **không thực thi** nếu chưa có approval.
3. Mô tả metrics cần đo cho ALB/Service, readiness, p95, scheduling và recovery.
4. Đọc hướng dẫn chính thức ECS Cloud Assistant fault drills và chọn một kịch bản phù hợp với **disposable ECS**; không thực hiện OS crash trên hệ thống có dữ liệu quan trọng.
5. Lập thao tác recover/cleanup và người chịu trách nhiệm trước khi bắt đầu.

### 20.5. Bài E — báo cáo và vòng cải tiến

Dùng mẫu:

```yaml
experiment_id: CHAOS-LAB-007
owner: order-platform
environment: staging
target: inventory-api-test-stub
fault: "20% HTTP 503 for 180 seconds"
hypothesis: "Read API remains usable; no false order success"
baseline:
  error_rate_pct: 0.05
  p95_ms: 160
during_fault:
  error_rate_pct: 0.6
  p95_ms: 340
after_fault:
  error_rate_pct: 0.04
  p95_ms: 165
data_integrity:
  duplicate_orders: 0
  false_success: 0
result: PASS  # Chỉ được ghi sau khi đã đo và đối chiếu thực tế
cleanup_verified: true
followups:
  - "Make HTTP connect/read timeout explicit"
  - "Add alert on missing dependency telemetry"
```

Mẫu là **dữ liệu minh họa**; khi dùng thật phải kèm links dashboard/traces, Git revision, time range và người xác nhận.

**Đạt yêu cầu** khi có: dependency map, giả thuyết đo được, baseline, scope/stop conditions, fault injection có chứng cứ, kết quả before/during/after, quy trình khôi phục, và **ít nhất một improvement ticket** có owner. Nếu chưa có ACK/ECS, bài hoàn thành ở mức **simulation/integration test**, không được ghi “đã diễn tập hạ tầng thật”.

### 20.6. Câu hỏi ôn tập

1. Chaos testing khác kiểm thử tải và DR drill ở điểm nào?
2. Một HTTP dependency 503 có nhất thiết phải làm endpoint tạo đơn thất bại? Endpoint hiển thị thì sao?
3. Vì sao `@CircuitBreaker` không thay client socket timeout?
4. Bão retry có thể xuất hiện thế nào khi nhiều tầng cùng retry?
5. Nếu request thanh toán timeout sau khi provider đã charge, retry POST có thể gây gì?
6. Tại sao fallback `AVAILABLE` khi inventory outage là hành vi nguy hiểm?
7. Cách chứng minh circuit breaker đã OPEN đúng ngưỡng và phục hồi qua HALF_OPEN?
8. Vì sao HPA/PDB không bảo đảm mọi loại Pod/node failure đều không gián đoạn?
9. Tại sao phải có stop condition và người có quyền stop ngoài failure scope?
10. Hết thời gian fault injection có đồng nghĩa queue backlog và business consistency đã phục hồi?
11. Tại sao **Synced/Healthy trên Kubernetes** không đủ để kết luận trải nghiệm người dùng tốt?
12. Điều kiện nào làm kết quả thí nghiệm **INCONCLUSIVE** thay vì PASS?

## 21. Tài liệu tham khảo

- [Alibaba Cloud Well-Architected Framework — Stability design and fault drills](https://www.alibabacloud.com/help/en/well-architected/design-scheme.md): nguyên tắc stability, fault injection, DR và game-day.
- [Alibaba Cloud ECS — Fault drills](https://www.alibabacloud.com/help/en/ecs/user-guide/fault-drill/): các nhóm scenario và cơ chế Cloud Assistant plugin/recover.
- [Alibaba Cloud ECS — High CPU utilization fault drill](https://www.alibabacloud.com/help/en/ecs/user-guide/drills-on-cpu-resources-drills-on-cpu-resources): kịch bản CPU với Cloud Assistant trên ECS test.
- [Alibaba Cloud ECS — High I/O load drills](https://www.alibabacloud.com/help/en/ecs/user-guide/high-io-load-drills): injection và recovery I/O, giới hạn vận hành.
- [Alibaba Cloud ECS — ecsgo-scarlet fault drills](https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-cloud-assistant-plug-in-ecsgo-scarlet-to-perform-ecs-fault-drills): cảnh báo không chạy trên production hoặc host có dữ liệu quan trọng.
- [Alibaba Cloud ACK — High-risk operations](https://www.alibabacloud.com/help/en/ack/product-overview/before-you-start): các thao tác trên ACK có nguy cơ gây gián đoạn lớn.
- [Alibaba Cloud AHAS — Manage probes](https://help.aliyun.com/en/ahas/user-guide/manage-probes): probe cho ECS/ACK và chaos engineering.
- [Alibaba Cloud AHAS — Product overview](https://help.aliyun.com/en/ahas/product-overview/what-is-ahas): tính năng hiện hành và những phần chuyển sang MSE.
- [Alibaba Cloud AHAS — Product announcements](https://help.aliyun.com/en/ahas/product-overview/announcements/): thông báo chuyển dịch/ngừng module.
- [Alibaba Cloud ARMS — Alert metrics for application monitoring](https://www.alibabacloud.com/help/en/arms/application-monitoring/developer-reference/alert-rule-metrics): dependency call errors, JVM, latency và metrics.
- [Alibaba Cloud ARMS — Alert event analysis](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/alarm-event-analysis): đánh giá cảnh báo sai và mẫu tối thiểu.
- [ChaosBlade Operator — official repository](https://github.com/chaosblade-io/chaosblade-operator): phạm vi lỗi Pod/Node/Container, cài đặt và trạng thái experiment.
- [ChaosBlade — official releases](https://github.com/chaosblade-io/chaosblade/releases): version và khả năng hỗ trợ, không dùng cú pháp từ bản cũ mặc định.
- [Resilience4j — Spring Boot 3 getting started](https://resilience4j.readme.io/docs/getting-started-3): retry, circuit breaker, bulkhead, time limiter và annotations.
- [Resilience4j — official project](https://github.com/resilience4j/resilience4j): resilience patterns, Java và Spring Boot.
- [Spring Cloud CircuitBreaker — Resilience4j reference](https://docs.spring.io/spring-cloud-circuitbreaker/docs/current/reference/html/spring-cloud-circuitbreaker-resilience4j.html): cấu hình, health và metrics.

*Tài liệu soạn theo nguồn tham khảo đến **29/11/2026**. Các phiên bản ACK, AHAS/MSE, ChaosBlade, Cloud Assistant plugins, Resilience4j và các quota/giá có thể thay đổi. Trước khi vận hành, xác nhận availability theo region/edition và thử trước trên môi trường sandbox. Đây là bước viết Markdown; vòng Content QA học thuật được tổ chức riêng ở bước tiếp theo.*

