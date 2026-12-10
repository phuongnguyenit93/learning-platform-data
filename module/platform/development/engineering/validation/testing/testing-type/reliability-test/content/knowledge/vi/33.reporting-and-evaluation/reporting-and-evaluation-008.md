# Liên kết metric, log, cấu hình và phiên bản phần mềm

## Mục tiêu

Một biểu đồ cho thấy p99 latency tăng, một log ghi nhận timeout và một bản triển khai vừa thay đổi phiên bản có thể cùng xuất hiện trong một thí nghiệm. Tuy nhiên, nếu không chứng minh chúng thuộc cùng một lần chạy, cùng service, cùng khoảng thời gian và cùng cấu hình, nhóm chỉ có ba mảnh thông tin rời rạc. Báo cáo reliability cần liên kết các tín hiệu này để trả lời được điều gì đã xảy ra, thành phần nào bị ảnh hưởng, điều kiện nào tạo ra kết quả và liệu một nhóm khác có thể tái lập phép thử hay không.

Liên kết bằng chứng là việc gắn metric, log, trace, sự kiện fault, cấu hình hiệu lực, phiên bản phần mềm và trạng thái môi trường vào cùng một ngữ cảnh thí nghiệm có thể truy nguyên. Một kết luận như “database latency gây ra queue backlog sau khi triển khai build mới” cần có đường dẫn bằng chứng: build nào đang chạy, cấu hình nào được áp dụng, workload nào được phát, thời điểm fault bắt đầu, metric nào thay đổi, trace nào thể hiện lời gọi chậm và log nào xác nhận lỗi.

Bài học này thuộc chương **Báo cáo và đánh giá** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn thiết kế định danh thí nghiệm, đồng bộ timeline, liên kết metric/log/trace, lưu cấu hình và phiên bản phần mềm, bảo toàn nguồn gốc bằng chứng, kiểm tra chất lượng dữ liệu và xây dựng báo cáo có thể kiểm chứng. Mục tiêu là biến kết quả kiểm thử thành một hồ sơ kỹ thuật nhất quán, đủ tin cậy để phân tích nguyên nhân, so sánh lần chạy và hỗ trợ quyết định reliability.

## 1. Vì sao phải liên kết các loại bằng chứng?

Mỗi nguồn quan sát trả lời một phần khác nhau:

- **Metric** cho biết giá trị và xu hướng theo thời gian: error ratio, latency, throughput, queue age, resource saturation.
- **Log** ghi sự kiện có ngữ cảnh: timeout, retry, state transition, exception, transaction result.
- **Trace** nối các span của một request hoặc workflow qua nhiều service và dependency.
- **Cấu hình** cho biết hệ thống được yêu cầu vận hành như thế nào: timeout, retry, pool size, replica count, feature flag, routing policy.
- **Phiên bản phần mềm** cho biết code và artifact nào thực sự chạy: build, commit, image digest, schema và dependency versions.
- **Workload và fault record** cho biết tải nào được tạo, fault nào được kích hoạt và khi nào.
- **Topology và môi trường** mô tả vị trí, số lượng và quan hệ giữa instance, zone, replica và dependency.

Nếu các nguồn không được liên kết, nhóm dễ đưa ra kết luận sai. Ví dụ, metric database query latency tăng có thể thuộc một cluster khác; log timeout có thể từ một build cũ; config trong repository có thể khác config đang hiệu lực; trace có thể thiếu span do sampling. Việc liên kết giúp phát hiện các sai khác đó trước khi quy kết nguyên nhân.

### Từ tín hiệu tới kết luận

Một chuỗi bằng chứng có thể được biểu diễn như sau:

~~~text
Experiment ID
    |
    +--> Workload profile và fault timeline
    |
    +--> Build / image / dependency versions
    |
    +--> Config snapshot và topology
    |
    +--> Metric time series
    |
    +--> Trace ID / span ID
    |
    +--> Log event / transaction ID
    |
    v
Phân tích cùng khoảng thời gian và cùng phạm vi
    |
    v
Kết luận + giới hạn + bằng chứng có thể truy nguyên
~~~

Mỗi mối liên hệ cần có khóa hoặc quy tắc ghép rõ ràng. Không dựa vào việc hai biểu đồ có hình dạng giống nhau hoặc hai log xuất hiện gần thời điểm nhau để khẳng định chúng thuộc cùng một request hay cùng một nguyên nhân.

## 2. Xác định định danh chung cho thí nghiệm

Bắt đầu bằng một Experiment ID duy nhất cho mỗi lần chạy. ID này xuất hiện trong manifest, fault schedule, workload generator, dashboard annotation, log context và báo cáo cuối.

Nên phân biệt các cấp định danh:

| Định danh | Phạm vi | Mục đích |
|---|---|---|
| Experiment ID | Một chiến dịch kiểm thử | Gom các lần chạy liên quan và yêu cầu |
| Run ID | Một lần thực thi cụ thể | Phân biệt baseline, fault run, recovery run và rerun |
| Phase ID | Một giai đoạn trong run | Đánh dấu warm-up, baseline, fault, recovery |
| Service/Component ID | Thành phần được đo | Gắn tín hiệu với service hoặc dependency |
| Instance ID | Một bản chạy cụ thể | Phân biệt pod, process, node hoặc worker |
| Trace ID | Một request/workflow | Nối các span xuyên service |
| Span ID | Một thao tác trong trace | Xác định lời gọi cụ thể |
| Request/Transaction ID | Một thao tác nghiệp vụ | Đối soát trạng thái và tác dụng phụ |
| Fault ID | Một fault injection | Liên kết hành động gây lỗi và thời gian hiệu lực |
| Config/Build ID | Một cấu hình hoặc artifact | Xác định phiên bản đang chạy |

Experiment ID không thay thế Trace ID. Experiment ID gom các bằng chứng ở cấp chiến dịch; Trace ID nối các bước của một request. Run ID giúp tránh gộp dữ liệu của nhiều lần thực thi trong cùng một experiment.

### Định dạng và quy tắc đặt ID

ID nên:
- Duy nhất trong phạm vi lưu trữ.
- Không chứa secret hoặc dữ liệu cá nhân.
- Có thể truyền qua log, metric annotation và artifact metadata.
- Không thay đổi giữa các nguồn trong cùng một run.
- Có thể tìm kiếm và đối chiếu tự động.
- Không dùng làm metric label nếu tạo cardinality quá cao.

Ví dụ tên dễ đọc:

~~~text
Experiment: REL-2026-041
Run: REL-2026-041-R03
Phase: REL-2026-041-R03-FAULT-02
Fault: FI-DB-LATENCY-02
Build: order-api@sha256:...
Config: cfg-order-api-7f3a...
~~~

Giá trị minh họa không phải quy ước bắt buộc. Nhóm cần chọn một schema thống nhất và lưu schema đó trong hồ sơ thí nghiệm.

## 3. Tạo manifest cho mỗi lần chạy

Run manifest là bản ghi gốc mô tả điều kiện của một lần chạy. Nó giúp người đọc biết dữ liệu thuộc lần chạy nào, ai thực hiện, điều gì được thay đổi và nơi tìm các bằng chứng liên quan.

### Trường thông tin khuyến nghị

| Nhóm | Trường cần lưu |
|---|---|
| Nhận diện | Experiment ID, Run ID, owner, mục tiêu, thời gian |
| Phạm vi | Service, component, dependency, environment, region |
| Workload | Profile ID, arrival rate, concurrency, request mix, dataset |
| Fault | Fault ID, loại fault, target, start/end time, trạng thái |
| Phần mềm | Build ID, commit, image digest, runtime và dependency versions |
| Cấu hình | Config version, effective config digest, feature flags |
| Topology | Instance count, zone, replica, worker, connection pool |
| Quan sát | Metric source, log index, trace backend, sampling policy |
| Thời gian | Clock source, timezone, timestamp precision |
| Kết quả | SLI/SLO, stop condition, run outcome, known limitations |
| Bằng chứng | Link hoặc locator tới dashboard, query, artifact và report |

Manifest nên được tạo trước khi chạy và bổ sung trạng thái thực tế sau khi kết thúc. Phân biệt giá trị dự kiến với giá trị quan sát được; không ghi một cấu hình mong muốn như thể đã được áp dụng thành công.

### Ví dụ manifest

~~~yaml
experiment_id: REL-2026-041
run_id: REL-2026-041-R03
phase_set:
  - baseline
  - fault
  - recovery
service:
  name: order-api
  environment: staging
  region: region-a
workload:
  profile_id: checkout-mix-v4
  target_rate_per_second: 250
  concurrency_limit: 80
fault:
  fault_id: FI-DB-LATENCY-02
  type: dependency-latency
  target: order-database
software:
  build_id: order-api-build-1842
  commit: 8f3c...
  image_digest: sha256:...
configuration:
  config_version: order-api-config-72
  effective_digest: sha256:...
observability:
  metric_source: metrics-prodlike
  log_dataset: reliability-run-logs
  trace_dataset: reliability-run-traces
outcome:
  status: completed
  limitations:
    - one replica was excluded from the test
~~~

Manifest là chỉ mục và mô tả nguồn gốc. Không nhúng toàn bộ log, trace hoặc secret vào manifest; lưu locator và checksum tới artifact được quản lý phù hợp.

## 4. Liên kết metric với Experiment ID và Run ID

Metric thường được tổng hợp theo thời gian và các label như service, environment, region, instance, route hoặc status class. Để liên kết metric với thí nghiệm, có thể dùng annotation, event marker, run metadata hoặc nhãn có cardinality thấp.

### Những trường nên có

- Service và component.
- Environment và region/zone.
- Build version hoặc release ID.
- Config version hoặc config digest ngắn.
- Workload profile.
- Experiment/Run ID nếu hệ thống metric hỗ trợ an toàn.
- Phase marker hoặc fault state.
- Instance/replica khi cần phân tích theo node.

Không thêm Trace ID, Request ID, Transaction ID hoặc user ID làm label cho time series metric thông thường. Các giá trị duy nhất theo request tạo cardinality rất cao, làm tăng chi phí lưu trữ và có thể khiến hệ thống metric quá tải. Dùng log hoặc trace để lưu định danh chi tiết; metric nên giữ chiều phân tích có giới hạn.

### Annotation theo phase

Đánh dấu thời điểm:
- Workload bắt đầu.
- Warm-up kết thúc.
- Baseline window bắt đầu/kết thúc.
- Fault được áp dụng và gỡ.
- Failover bắt đầu/kết thúc.
- Recovery được xác nhận.
- Workload dừng.
- Cleanup hoàn tất.

Annotation cần chứa Run ID, Phase ID, Fault ID và timestamp. Khi mở dashboard, người phân tích có thể đặt các đường metric trên cùng timeline với sự kiện thí nghiệm.

### Chọn độ phân giải metric

Độ phân giải phải đủ để nhìn thấy sự kiện cần phân tích. Một metric được scrape mỗi phút có thể bỏ lỡ một spike kéo dài 10 giây. Ngược lại, độ phân giải quá cao làm tăng dung lượng và chi phí.

Ghi rõ:
- Scrape/collection interval.
- Aggregation window.
- Retention.
- Downsampling policy.
- Counter reset handling.
- Histogram bucket configuration.
- Missing sample và stale sample policy.

Khi so sánh hai run, phải kiểm tra độ phân giải và cách tổng hợp giống nhau hoặc ghi rõ khác biệt. Không so sánh p99 được tính từ histogram bucket khác nhau như thể chúng hoàn toàn tương đương.

## 5. Liên kết log với metric và trace

Log cung cấp chi tiết sự kiện. Một log hữu ích cho phân tích reliability thường chứa timestamp, service, instance, severity, event type và các correlation ID cần thiết.

### Trường log khuyến nghị

~~~json
{
  "timestamp": "2026-12-10T03:15:22.481Z",
  "level": "ERROR",
  "service": "order-api",
  "environment": "staging",
  "instance_id": "order-api-7d9f",
  "build_id": "order-api-build-1842",
  "experiment_id": "REL-2026-041",
  "run_id": "REL-2026-041-R03",
  "phase_id": "REL-2026-041-R03-FAULT-02",
  "trace_id": "trace-example",
  "span_id": "span-example",
  "request_id": "req-example",
  "dependency": "order-database",
  "event": "dependency_timeout",
  "duration_ms": 1200,
  "error_class": "timeout"
}
~~~

Ví dụ trên minh họa schema, không phải dữ liệu thật. Tên trường có thể khác giữa hệ thống; điều quan trọng là ý nghĩa và cách truyền nhất quán.

### Structured logging

Ưu tiên log có cấu trúc để truy vấn theo field. Tránh chỉ ghi câu tự do như “database chậm” mà thiếu dependency, duration, request context và lỗi cụ thể.

Nên ghi:
- Bắt đầu/kết thúc thao tác khi cần đo duration.
- Timeout, retry và circuit breaker transition.
- Queue enqueue/dequeue/ack/dead-letter.
- Transaction commit/rollback hoặc kết quả chưa xác định.
- Config reload và version change.
- Instance startup, readiness, liveness và shutdown.
- Fault activation/removal nếu thành phần đó có trách nhiệm ghi nhận.

Không log mọi payload hoặc thông tin xác thực. Chỉ lưu dữ liệu tối thiểu để chẩn đoán và đối soát.

### Truy vấn từ metric tới log

Một quy trình điều tra:
1. Chọn service, route và khoảng thời gian có metric bất thường.
2. Thu hẹp theo instance, zone, build hoặc phase.
3. Tìm log event trong cùng khoảng thời gian và phạm vi.
4. Lấy Trace ID hoặc Request ID từ log.
5. Mở trace để xem đường đi qua các dependency.
6. Đối chiếu fault timeline và config version.
7. Xác minh kết quả nghiệp vụ bằng transaction ID nếu có.

Không dùng timestamp gần nhau làm khóa duy nhất. Nhiều request xảy ra đồng thời; correlation ID mới giúp nối chính xác sự kiện.

## 6. Liên kết distributed trace với request và dependency

Trace mô tả đường đi của một request hoặc workflow qua nhiều service. Mỗi span đại diện cho một thao tác, thường có parent-child relationship, start/end time, status và attributes.

### Trace nên thể hiện gì?

- Request vào gateway và service đầu tiên.
- Các lời gọi downstream.
- Thời gian chờ connection hoặc pool nếu instrumentation hỗ trợ.
- Database query hoặc broker operation.
- Retry attempt và timeout.
- Fallback hoặc short-circuit do circuit breaker.
- Queue publish/consume nếu trace context được truyền qua message.
- Kết quả cuối của journey.

Trace giúp phân biệt service nào tiêu tốn thời gian. Ví dụ, API latency tăng có thể do application processing, connection pool wait, database query hoặc retry. Chỉ metric tổng hợp thường không đủ để tách các phần đó.

### Propagation context

Trace context cần được truyền qua:
- HTTP headers.
- RPC metadata.
- Message headers.
- Background job context.
- Async callback hoặc event handler.

Khi một service không truyền context, trace bị đứt thành nhiều phần. Có thể vẫn liên kết bằng Request ID hoặc message ID, nhưng cần ghi rõ giới hạn.

### Sampling và missing traces

Sampling giúp kiểm soát chi phí nhưng có thể khiến trace của lỗi hiếm không được lưu. Ghi:
- Sampling policy và tỷ lệ.
- Tail-based sampling rule nếu có.
- Quy tắc giữ trace có error hoặc latency cao.
- Trace ingestion loss.
- Span dropped hoặc exporter queue overflow.

Không suy luận rằng không có trace nghĩa là request không xảy ra. Có thể trace đã bị sampling hoặc thất lạc. Metric và log vẫn cần cung cấp bằng chứng độc lập.

### Trace ID không phải nhãn metric

Trace ID nên nằm trong log/trace và có thể được hiển thị như liên kết từ dashboard tới trace backend. Không dùng mỗi Trace ID tạo một time series riêng. Tách vai trò: metric cho xu hướng tổng hợp, trace cho đường đi một request, log cho sự kiện chi tiết.

## 7. Liên kết cấu hình mong muốn với cấu hình hiệu lực

Cấu hình trong repository, template hoặc deployment manifest chưa chắc là cấu hình đang chạy. Runtime có thể nhận override từ environment variable, secret store, control plane, feature flag service, command-line argument hoặc dynamic config.

Báo cáo cần phân biệt:

- **Declared configuration:** cấu hình được khai báo trong source hoặc template.
- **Deployed configuration:** cấu hình được đưa vào deployment.
- **Effective configuration:** giá trị thực tế process đang sử dụng tại thời điểm đo.
- **Dynamic changes:** thay đổi cấu hình xảy ra trong lúc run.

Nếu chỉ lưu file YAML trong repository, nhóm có thể bỏ sót một override timeout hoặc retry được áp dụng trực tiếp trong môi trường.

### Cách chụp cấu hình hiệu lực

Tùy hệ thống, có thể:
- Xuất effective config qua endpoint quản trị được bảo vệ.
- Lưu config version từ control plane.
- Ghi config reload event vào log.
- Tạo snapshot có checksum.
- Ghi feature flag state và version.
- Thu thập các giới hạn runtime như pool size, timeout và concurrency.
- Ghi nguồn cấu hình và thứ tự ưu tiên.

Không thu thập secret, token, private key hoặc giá trị nhạy cảm. Nếu cần chứng minh secret version, lưu identifier/version reference thay vì giá trị bí mật.

### Config digest

Có thể tạo digest từ cấu hình đã chuẩn hóa sau khi loại bỏ hoặc thay thế secret. Digest giúp so sánh hai cấu hình mà không phải công bố nội dung nhạy cảm.

Khi tạo digest:
- Chuẩn hóa thứ tự key và biểu diễn giá trị.
- Ghi rõ trường nào bị loại bỏ hoặc redacted.
- Không dùng digest thay cho bản snapshot nếu cần điều tra chi tiết.
- Giữ snapshot ở kho có kiểm soát truy cập.
- Gắn digest với service, instance group, timestamp và Config ID.

Nếu cấu hình động thay đổi trong run, lưu từng phiên bản cùng thời điểm hiệu lực. Một run có thể có nhiều config version; không gán một digest duy nhất nếu trạng thái đã thay đổi.

## 8. Liên kết phiên bản phần mềm và artifact thực thi

Tên phiên bản như 2.4.1 hoặc latest có thể không đủ để xác định chính xác code đang chạy. Cần liên kết tới artifact bất biến.

### Metadata phần mềm khuyến nghị

- Repository và commit SHA.
- Build ID hoặc pipeline run ID.
- Release/version.
- Container image digest hoặc artifact checksum.
- Runtime version và base image.
- Dependency lockfile hoặc dependency manifest.
- Schema/migration version.
- Feature flag version.
- Build provenance và SBOM nếu quy trình cung cấp.
- Thời điểm build và deploy.
- Deployment revision hoặc rollout ID.

### Tag và digest

Tag image có thể được di chuyển hoặc tái sử dụng. Digest xác định nội dung artifact cụ thể và phù hợp hơn để truy nguyên. Báo cáo nên lưu cả tên/tag dễ đọc và digest bất biến.

Ví dụ:

~~~yaml
software:
  service: order-api
  release: 2.8.0
  commit_sha: 8f3c1a...
  build_id: pipeline-1842
  image: registry.example/order-api:2.8.0
  image_digest: sha256:abc...
  runtime: java-21
  schema_version: order-schema-17
  dependency_manifest: deps-lock-2026-12
~~~

Các giá trị chỉ là minh họa. Không dùng tag latest làm bằng chứng duy nhất.

### Kiểm tra phiên bản thực tế trên mọi instance

Một rollout có thể đang ở trạng thái hỗn hợp: một số instance chạy build mới, một số còn build cũ. Nếu chỉ đọc version từ một instance, báo cáo có thể gán sai kết quả.

Thu thập:
- Build/image digest theo instance.
- Replica/zone membership.
- Thời điểm instance bắt đầu nhận traffic.
- Trạng thái rollout.
- Phiên bản schema và compatibility.
- Số request theo build nếu có thể đo an toàn.

Nếu nhiều phiên bản cùng phục vụ trong một cửa sổ, phân tầng metric và trace theo build. Ghi rõ run có phải thử nghiệm canary hoặc mixed-version hay không.

## 9. Gắn cấu hình và phiên bản với timeline thí nghiệm

Một thay đổi cấu hình hoặc phần mềm có thể là nguyên nhân hoặc yếu tố gây nhiễu. Timeline cần ghi thời điểm giá trị thực tế có hiệu lực, không chỉ thời điểm người vận hành nhấn deploy.

### Các mốc cần lưu

- Build được tạo và artifact được xác định.
- Deployment bắt đầu và kết thúc.
- Instance mới ready và nhận traffic.
- Config version được tải.
- Feature flag thay đổi.
- Workload bắt đầu và đạt steady state.
- Fault được áp dụng/gỡ.
- Breaker hoặc failover chuyển trạng thái.
- Recovery được xác nhận.
- Cleanup hoàn tất.

### Phân biệt thời điểm control plane và data plane

Lệnh deploy có thể hoàn tất ở control plane trước khi mọi instance chạy build mới. Config store có thể báo version mới trong khi process chưa reload. Fault controller có thể báo đã gỡ rule trong khi sidecar còn giữ cấu hình cũ.

Ghi cả:
- Thời điểm yêu cầu thay đổi.
- Thời điểm control plane xác nhận.
- Thời điểm instance nhận thay đổi.
- Thời điểm hành vi thực tế quan sát được.

Điều này đặc biệt quan trọng khi phân tích propagation delay, rollout và fault removal.

## 10. Đồng bộ thời gian giữa các nguồn

Liên kết metric, log và trace phụ thuộc vào timestamp. Nếu đồng hồ các node lệch nhau, timeline có thể cho thấy nguyên nhân xảy ra sau kết quả hoặc trace span con có thời điểm trước span cha.

### Những yếu tố cần ghi

- Timezone chuẩn, ưu tiên timestamp UTC trong artifact.
- Clock synchronization source.
- Độ lệch đồng hồ ước lượng theo host/instance.
- Timestamp event time và ingestion time.
- Độ chính xác timestamp.
- Quy tắc xử lý event đến muộn.
- Monotonic clock dùng để đo duration nếu có.

Event time là thời điểm sự kiện thực sự xảy ra; ingestion time là lúc hệ thống quan sát nhận được bản ghi. Hai mốc có thể khác đáng kể khi collector hoặc network bị chậm.

### Kiểm tra clock skew

Trước và sau run:
- Kiểm tra trạng thái đồng bộ đồng hồ trên các node liên quan.
- Ghi offset ước lượng.
- So sánh timestamp của một sự kiện có thể quan sát ở nhiều lớp.
- Xác minh thứ tự parent/child trong trace.
- Ghi nhận khoảng dữ liệu có timestamp không đáng tin.

Không sửa timestamp gốc trong artifact để làm timeline trông hợp lý. Nếu cần hiệu chỉnh, giữ timestamp gốc, ghi offset và tạo trường normalized timestamp riêng.

## 11. Liên kết fault event với bằng chứng quan sát

Mỗi fault injection cần có Fault ID, target, tham số, thời điểm hiệu lực và kết quả cleanup. Điều này cho phép phân biệt lỗi do thí nghiệm tạo ra với lỗi nền hoặc lỗi không liên quan.

### Fault record cần có

| Trường | Ý nghĩa |
|---|---|
| Fault ID | Định danh duy nhất |
| Run/Phase ID | Lần chạy và giai đoạn |
| Target | Service, node, dependency hoặc route |
| Fault type | Latency, packet loss, process stop, resource pressure... |
| Parameters | Mức độ, thời lượng, phạm vi |
| Requested time | Thời điểm gửi lệnh |
| Effective time | Thời điểm fault thực sự có tác động |
| Removed time | Thời điểm fault được gỡ |
| Verification | Bằng chứng fault đã được áp dụng/gỡ |
| Owner | Người hoặc automation chịu trách nhiệm |

Gắn Fault ID vào annotation và event log. Nếu metric không hỗ trợ label Fault ID do cardinality, dùng event marker hoặc metadata bên ngoài để ghép theo thời gian và target.

### Phân biệt fault injection với failure tự nhiên

Trong một run có thể xảy ra lỗi ngoài kế hoạch. Ghi riêng:
- Fault được chủ động tạo.
- Failure phát sinh do hệ thống phản ứng với fault.
- Failure nền không liên quan.
- Hành động manual của người vận hành.
- Thay đổi cấu hình hoặc topology khác.

Không tự động gán mọi lỗi xuất hiện sau fault là hậu quả của fault. Cần bằng chứng theo timeline, target, trace và control run.

## 12. Bảo đảm dữ liệu quan sát đầy đủ và nhất quán

Một báo cáo có thể trông đầy đủ nhưng thực tế thiếu mẫu hoặc bị mất log trong giai đoạn hệ thống quá tải. Cần kiểm tra chất lượng nguồn trước khi sử dụng làm bằng chứng.

### Kiểm tra metric

- Có khoảng trống trong time series không?
- Counter có reset do process restart không?
- Histogram bucket có thay đổi giữa run không?
- Label có bị đổi tên hoặc cardinality tăng bất thường không?
- Aggregation có bỏ mất instance lỗi không?
- Scrape/exporter có bị quá tải?
- Downsampling có làm mất spike cần phân tích?

### Kiểm tra log

- Có dropped log hoặc ingestion delay không?
- Log sampling có thay đổi?
- Field schema có ổn định?
- Timestamp có hợp lệ?
- Có log duplicate do retry/forwarding?
- Có redact field làm mất correlation cần thiết?
- Log pipeline có backlog trong fault window?

### Kiểm tra trace

- Sampling policy có bao phủ lỗi và latency cao?
- Span có bị thiếu hoặc bị drop?
- Context propagation có đứt tại queue hoặc async boundary?
- Parent-child timestamp có hợp lý?
- Exporter có backlog hoặc mất dữ liệu?
- Có trace trùng do retry hoặc instrumentation?

### Data quality status

Mỗi nguồn có thể được đánh giá:
- **Complete:** đủ dữ liệu theo yêu cầu của run.
- **Partial:** thiếu một phần nhưng phạm vi thiếu được xác định.
- **Unavailable:** không thể sử dụng.
- **Unknown:** chưa có bằng chứng về độ đầy đủ.

Nếu metric hoặc trace quan trọng ở trạng thái Partial, báo cáo phải nêu giới hạn kết luận. Không biến khoảng trống dữ liệu thành số zero hoặc giả định rằng không có sự kiện.

## 13. Liên kết SLI/SLO với dữ liệu nguồn

SLI là chỉ số được định nghĩa từ dữ liệu quan sát; báo cáo cần cho biết công thức và nguồn tạo ra nó.

Ví dụ, request success ratio có thể là:

\[
SLI_{\mathrm{success}} =
\frac{\text{Good logical requests}}
{\text{Eligible logical requests}}
\]

Cần ghi:
- Good request được định nghĩa thế nào.
- Eligible request nào nằm trong mẫu số.
- Retry attempt có được đếm riêng hay gộp theo logical request.
- Timeout và cancellation được phân loại ra sao.
- Nguồn counter nào cung cấp numerator/denominator.
- Khoảng thời gian và cách xử lý missing sample.
- Phiên bản query hoặc dashboard tính SLI.

### Metric nguồn và SLI dẫn xuất

Một SLI có thể được tính từ nhiều metric hoặc event. Lưu truy vấn, biểu thức, dashboard version hoặc code revision dùng để tính. Nếu công thức thay đổi, kết quả của các run trước và sau không còn so sánh trực tiếp nếu không tính lại trên dữ liệu gốc.

Đối với latency, ghi rõ percentile được tính trên logical request hay attempt, histogram aggregation và cửa sổ. Đối với task completion, xác định task được tính hoàn tất tại thời điểm nào và cách xử lý task retry.

### SLO và error budget

Liên kết SLI với SLO target và cửa sổ đánh giá. Một metric tốt hơn baseline chưa chắc đạt SLO; một metric xấu hơn baseline vẫn có thể nằm trong SLO. Báo cáo cần trình bày cả hai:
- Thay đổi so với baseline.
- Mức đáp ứng SLO.

Nếu run là fault injection có chủ đích, ghi rõ SLO nào được kỳ vọng duy trì, SLO nào được phép suy giảm trong phạm vi thử và stop condition nào bảo vệ môi trường.

## 14. Bảo toàn nguồn gốc và tính toàn vẹn của bằng chứng

Bằng chứng reliability có thể được dùng cho quyết định phát hành, thay đổi kiến trúc hoặc đánh giá rủi ro. Người đọc cần biết artifact đến từ đâu, được tạo khi nào và có bị thay đổi sau khi thu thập không.

### Provenance

Mỗi artifact nên có:
- Artifact ID.
- Experiment ID và Run ID.
- Nguồn tạo.
- Thời gian thu thập.
- Phiên bản schema/tool.
- Query hoặc cách trích xuất.
- Người/automation tạo.
- Checksum hoặc digest khi phù hợp.
- Classification và retention.

### Tính toàn vẹn

Có thể dùng checksum để phát hiện file thay đổi sau khi lưu. Checksum không chứng minh nội dung đúng, nhưng hỗ trợ xác minh artifact không bị sửa ngoài quy trình.

Quy trình tốt:
1. Thu thập artifact từ nguồn xác định.
2. Lưu bản gốc ở kho có quyền truy cập phù hợp.
3. Tính checksum.
4. Ghi checksum và locator vào manifest.
5. Tạo bản đã redact hoặc trích xuất riêng cho báo cáo nếu cần.
6. Giữ liên kết giữa bản gốc và bản trình bày.

Không sửa trực tiếp log gốc để che secret hoặc làm đẹp dữ liệu. Tạo bản sanitized có nguồn gốc rõ và giữ bản gốc theo chính sách bảo mật.

### Chain of custody

Với bằng chứng quan trọng, ghi ai đã thu thập, ai đã chuyển, ai đã phân tích và khi nào. Quy trình này giúp xác định trách nhiệm và phát hiện sai lệch trong quá trình xử lý. Mức độ nghiêm ngặt tùy rủi ro và yêu cầu kiểm toán của tổ chức.

## 15. Bảo mật và quyền riêng tư khi liên kết dữ liệu

Metric, log và trace có thể chứa thông tin nhạy cảm:
- Access token, cookie, API key hoặc header xác thực.
- Email, số điện thoại, địa chỉ hoặc định danh người dùng.
- Nội dung request/response.
- SQL query hoặc dữ liệu nghiệp vụ.
- Hostname, topology và chi tiết nội bộ.
- Payload chứa dữ liệu khách hàng.

Chỉ thu thập dữ liệu cần cho mục tiêu reliability. Dùng masking/redaction trước khi chia sẻ artifact rộng hơn. Áp dụng:
- Role-based access control.
- Encryption khi truyền và lưu.
- Retention có thời hạn.
- Audit log cho truy cập artifact.
- Secret scanning hoặc kiểm tra trước khi export.
- Quy trình xóa an toàn khi hết retention.
- Tách artifact gốc và bản chia sẻ.

Không đưa secret vào Experiment ID, label metric hoặc tên artifact. Không dùng user ID làm metric label. Nếu cần liên kết một người dùng thử, dùng định danh giả lập hoặc token hóa theo quy tắc đã phê duyệt.

## 16. Ví dụ thực hành: điều tra p99 tăng sau khi triển khai

Giả sử sau một rollout, p99 của API tạo đơn tăng từ 450 ms lên 1,8 giây và timeout xuất hiện nhiều hơn. Nhóm cần xác định liệu thay đổi đến từ build mới, cấu hình retry, database hay workload.

### Hồ sơ run

- Experiment ID: REL-2026-041.
- Run ID: REL-2026-041-R03.
- Service: order-api.
- Build cũ: order-api-build-1838.
- Build mới: order-api-build-1842.
- Config version mới: order-api-config-72.
- Workload profile: checkout-mix-v4.
- Fault ID: FI-DB-LATENCY-02.
- Phase: baseline, rollout, fault, recovery.

### Chuỗi bằng chứng

1. Dashboard annotation cho thấy p99 bắt đầu tăng sau khi build mới nhận traffic.
2. Metric theo build cho thấy instance build mới có connection pool wait cao hơn.
3. Log có structured event ghi nhận acquisition timeout tới order-database.
4. Trace cho thấy thời gian chờ connection tăng trước khi query được gửi.
5. Effective config snapshot cho thấy max pool size và timeout khác với baseline.
6. Build manifest xác nhận image digest và dependency version thực tế.
7. Fault timeline cho thấy database latency injection bắt đầu muộn hơn thời điểm p99 đã tăng.
8. Control run không có fault nhưng dùng build/config mới vẫn có pool wait cao.

Từ các bằng chứng này, nhóm có cơ sở cho rằng thay đổi config hoặc build có liên quan tới pool wait trước khi fault injection bắt đầu. Fault sau đó làm vấn đề nặng thêm. Nếu chỉ xem biểu đồ p99 và log timeout, nhóm có thể quy nhầm toàn bộ nguyên nhân cho fault database.

### Kết luận có giới hạn

Báo cáo nên ghi:
- Build/config nào có dấu hiệu liên quan.
- Metric và trace hỗ trợ kết luận.
- Khoảng thời gian và instance bị ảnh hưởng.
- Khác biệt workload hoặc topology.
- Nguồn nào bị thiếu hoặc sampling.
- Cần chạy lại control để tách riêng tác động của build và config nếu hai yếu tố được thay đổi cùng lúc.

Không kết luận build là nguyên nhân duy nhất nếu build và config được thay đổi đồng thời mà không có run đối chứng.

## 17. Quy trình điều tra từ một metric bất thường

Một quy trình lặp lại được giúp các nhóm phân tích nhất quán:

~~~text
Phát hiện metric bất thường
          |
          v
Chọn Experiment ID / Run ID / phase
          |
          v
Xác định service, instance, build và config
          |
          v
Mở log trong cùng time window và scope
          |
          v
Lấy Trace ID / Request ID / Transaction ID
          |
          v
Theo trace qua dependency và queue
          |
          v
Đối chiếu fault event và config timeline
          |
          v
Kiểm tra data quality và control run
          |
          v
Viết kết luận, giới hạn và evidence links
~~~

### Các câu hỏi cần trả lời

- Metric có đúng service, environment và run không?
- Build/config nào đang thực sự hiệu lực?
- Sự kiện bắt đầu trước hay sau fault?
- Instance nào bị ảnh hưởng và instance nào không?
- Trace có cho thấy đường đi và thời gian chờ?
- Log có xác nhận cùng request/transaction không?
- Workload có tương đương với baseline?
- Telemetry có đầy đủ trong fault window?
- Có control run hoặc bằng chứng độc lập hỗ trợ?
- Kết luận có vượt quá điều dữ liệu chứng minh không?

Nếu không trả lời được một câu hỏi quan trọng, ghi đó là giới hạn hoặc giả thuyết cần kiểm chứng.

## 18. Cấu trúc báo cáo có thể truy nguyên

Một báo cáo reliability nên chứa phần tóm tắt và đường dẫn tới bằng chứng gốc.

### Nội dung tối thiểu

1. Mục tiêu, giả thuyết và phạm vi.
2. Experiment ID, Run ID và phase.
3. Workload, dataset và fault timeline.
4. Topology và môi trường.
5. Build, image digest, dependency và schema versions.
6. Config version và effective config digest.
7. SLI/SLO và công thức tính.
8. Metric trước/trong/sau fault.
9. Log/trace minh họa các sự kiện quan trọng.
10. Data quality và sampling limitations.
11. Kết quả, nguyên nhân có bằng chứng và giả thuyết chưa xác nhận.
12. Rủi ro, hành động tiếp theo và owner.
13. Evidence index, locator và checksum.

### Evidence index mẫu

~~~yaml
experiment_id: REL-2026-041
run_id: REL-2026-041-R03
artifacts:
  - artifact_id: METRIC-01
    type: dashboard-export
    source: metrics-backend
    scope: order-api
    phase: fault
    locator: dashboards/REL-2026-041-R03
    quality: complete
  - artifact_id: LOG-02
    type: structured-log-query
    source: log-store
    scope: order-api
    phase: fault
    locator: queries/REL-2026-041-R03-timeouts
    quality: partial
  - artifact_id: TRACE-03
    type: trace-set
    source: trace-backend
    scope: checkout-journey
    phase: fault
    locator: traces/REL-2026-041-R03
    quality: complete
  - artifact_id: CONFIG-01
    type: effective-config
    source: runtime-config-export
    scope: order-api
    phase: baseline-and-fault
    locator: configs/order-api-config-72
    quality: complete
  - artifact_id: BUILD-01
    type: build-provenance
    source: release-pipeline
    scope: order-api
    phase: all
    locator: builds/order-api-build-1842
    quality: complete
~~~

Locator là đường dẫn nội bộ minh họa. Trong báo cáo thật, dùng liên kết hoặc định danh mà người có quyền có thể mở. Không chép dữ liệu nhạy cảm vào evidence index.

## 19. Những sai lầm thường gặp

**Chỉ lưu ảnh chụp dashboard.** Ảnh không đủ để truy vấn lại hoặc kiểm tra cách tính. Lưu query, time range, source và export dữ liệu khi cần.

**Không có Run ID.** Baseline và fault run dễ bị trộn. Tạo ID riêng cho từng lần thực thi và phase.

**Dùng timestamp làm khóa duy nhất.** Nhiều request xảy ra đồng thời và đồng hồ có thể lệch. Dùng correlation ID cùng timestamp.

**Dùng Trace ID làm metric label.** Cardinality tăng rất lớn. Giữ trace ID trong trace/log và chỉ liên kết từ dashboard.

**Chỉ lưu config trong repository.** Runtime override có thể khác. Lưu effective config version/digest và thời điểm áp dụng.

**Chỉ lưu software tag.** Tag có thể bị di chuyển. Lưu commit, build ID và artifact digest.

**Không phân biệt yêu cầu thay đổi với thời điểm có hiệu lực.** Control plane và data plane có thể lệch. Ghi thời điểm rollout/config thực tế tới instance.

**Không kiểm tra sampling và data loss.** Trace hoặc log thiếu có thể làm kết luận sai. Báo data quality theo từng nguồn.

**Gộp nhiều build trong một metric.** Kết quả có thể che khác biệt phiên bản. Phân tầng theo build khi có mixed-version.

**Gắn mọi lỗi sau fault cho fault.** Lỗi có thể bắt đầu trước đó hoặc do thay đổi khác. Dùng timeline, control run và bằng chứng độc lập.

**Đưa secret hoặc dữ liệu cá nhân vào artifact.** Báo cáo có thể làm lộ thông tin. Redact, giới hạn quyền và giữ retention phù hợp.

**Kết luận vượt quá bằng chứng.** Correlation không tự chứng minh causation. Ghi rõ quan sát, suy luận, giả thuyết và giới hạn.

## 20. Checklist liên kết metric, log, cấu hình và phiên bản

- [ ] Experiment ID, Run ID và Phase ID duy nhất, được truyền nhất quán.
- [ ] Workload, fault, environment và topology được mô tả trong manifest.
- [ ] Build ID, commit, image digest và dependency versions được lưu.
- [ ] Config version và effective config snapshot/digest được ghi theo thời điểm.
- [ ] Metric có service, environment, instance/build scope và phase annotation phù hợp.
- [ ] Metric không dùng ID duy nhất gây cardinality cao.
- [ ] Log có timestamp, event type, service, instance và correlation IDs.
- [ ] Trace context được truyền qua HTTP/RPC/message/async boundary.
- [ ] Sampling policy và trace/log loss được ghi rõ.
- [ ] Fault ID liên kết với target, tham số và thời gian hiệu lực.
- [ ] Clock source, timezone, skew và event/ingestion time được phân biệt.
- [ ] SLI có công thức, query version, mẫu số và nguồn dữ liệu.
- [ ] Data quality của metric, log và trace được đánh giá.
- [ ] Artifact có provenance, locator, access control và checksum khi phù hợp.
- [ ] Secret và dữ liệu cá nhân được redact theo chính sách.
- [ ] Kết luận phân biệt sự kiện quan sát được, suy luận và giả thuyết.
- [ ] Báo cáo có thể truy ngược từ kết luận tới nguồn bằng chứng.
- [ ] Người khác có đủ manifest và điều kiện để tái lập hoặc kiểm tra run.

Liên kết metric, log, cấu hình và phiên bản phần mềm giúp mỗi kết luận reliability có ngữ cảnh và nguồn gốc rõ ràng. Khi Experiment ID và Run ID nối các nguồn, timestamp được đồng bộ, config hiệu lực và artifact thực thi được ghi chính xác, đồng thời chất lượng dữ liệu được kiểm tra, nhóm có thể giải thích sự cố, phân biệt tác động của fault với thay đổi khác và tái lập phép thử bằng bằng chứng có thể truy nguyên.
