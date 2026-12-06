# Thay đổi nhà cung cấp và kiểm tra liên kết dữ liệu sau chuyển đổi

Chuyển từ một nhà cung cấp observability sang nhà cung cấp khác không chỉ là thay endpoint exporter. Hệ thống cần giữ được khả năng nối traces với logs, đối chiếu metrics theo cùng service/environment, duy trì Resource attributes và bảo toàn ngữ nghĩa của dữ liệu trong suốt quá trình chuyển đổi. Nếu chỉ kiểm tra Collector gửi request thành công, nhóm vẫn có thể bỏ sót trace context bị đứt, metric bị đổi temporality, log không còn liên kết với trace hoặc dashboard/alert truy vấn sai schema ở backend mới.

Với ứng dụng Java/Spring Boot, OpenTelemetry tạo một lớp chuẩn hóa ở SDK/Java Agent và OTLP giúp giảm phụ thuộc vào API riêng của từng nhà cung cấp. Tuy nhiên, mỗi backend vẫn có cách xử lý Resource, metric temporality, histogram, logs, sampling, retention, query language và correlation UI khác nhau. Cần lập kế hoạch chuyển đổi theo từng lớp, chạy đối chiếu có kiểm soát và chỉ cutover khi dữ liệu ở đích đáp ứng các tiêu chí đã thống nhất.

## Xác định phạm vi chuyển đổi

Trước khi đổi cấu hình, lập inventory những gì đang phụ thuộc nhà cung cấp hiện tại:

- Ứng dụng Java/Spring Boot, Java Agent/SDK version và OTLP endpoint.
- Collector agent/gateway, receiver, processor, connector và exporter.
- Traces, metrics, logs và các pipeline riêng theo signal.
- Resource attributes, instrumentation scope, semantic conventions và custom attributes.
- Sampling policy, tail sampling, log filtering, metric aggregation và cardinality controls.
- Dashboard, alert, SLO, saved query, recording rule và report.
- Data retention, archive/export, tenant/project, quyền truy cập và audit.
- Alert routing, notification integration, incident runbook và service ownership.
- Liên kết giữa trace, log, metric exemplar, service map và profile nếu có.

Không phải toàn bộ dữ liệu lịch sử đều được chuyển tự động. Một số nhà cung cấp có API export/import hoặc hỗ trợ ingest dữ liệu cũ; một số khác chỉ tiếp nhận dữ liệu mới. Hãy tách rõ **continuity của dữ liệu mới** với **migration của dữ liệu lịch sử**. Nếu lịch sử không được chuyển, giữ backend cũ ở chế độ read-only trong thời gian đã định và cung cấp đường truy cập rõ ràng cho người vận hành.

## Kiến trúc mục tiêu và vai trò của OTLP

Một kiến trúc dễ quản trị là để ứng dụng tiếp tục gửi OTLP tới Collector do tổ chức kiểm soát. Collector sau đó export tới backend cũ, backend mới hoặc cả hai trong giai đoạn đối chiếu. Cách này giới hạn thay đổi ở ứng dụng và cho phép chuyển đổi theo pipeline.

```mermaid
flowchart TB
    A[Java / Spring Boot services] --> B[OTLP]
    B --> C[Collector gateway]
    C --> D[Processors and routing]
    D --> E[Legacy backend]
    D --> F[New backend]
    E --> G[Compare queries and dashboards]
    F --> G
```

Sơ đồ dual-write chỉ dùng trong thời gian migration. Khi backend mới đạt tiêu chí, dừng export sang backend cũ theo kế hoạch và giữ đường truy cập lịch sử nếu cần.

Nếu ứng dụng đang dùng exporter riêng của nhà cung cấp, cần chuyển dần sang OTLP/SDK hoặc Java Agent exporter được hỗ trợ. Tránh đổi đồng thời agent version, instrumentation, Collector topology và backend nếu không cần thiết; quá nhiều thay đổi cùng lúc khiến khó xác định nguyên nhân regression.

## Giữ Resource attributes ổn định

Resource mô tả thực thể tạo telemetry. Đây là chìa khóa để nhóm dữ liệu theo service và liên kết traces, metrics, logs sau khi đổi backend. Hãy xác định một bộ thuộc tính chuẩn, tối thiểu:

- `service.name`: tên service ổn định, không dùng pod name thay thế.
- `service.namespace`: domain hoặc nhóm sở hữu service.
- `service.version`: phiên bản ứng dụng đang chạy.
- `deployment.environment.name`: dev, staging, production hoặc tên môi trường đã thống nhất.
- `cloud.region`, `cloud.provider` hoặc metadata hạ tầng nếu cần.
- `k8s.namespace.name`, `k8s.pod.name` và `host.name` khi có ích cho chẩn đoán.
- `telemetry.sdk.name`, `telemetry.sdk.version` và distribution metadata nếu được phát.

Giữ key và value có semantics nhất quán giữa hai backend. Nếu backend mới dùng tên field khác trong query/UI, thực hiện mapping ở lớp ingest hoặc query, nhưng không làm mất Resource gốc. Tránh đổi `service.name` trong cùng đợt migration trừ khi có chủ đích đổi định danh service; nếu đổi, phải cập nhật dashboard, alert, service map và ownership.

Ví dụ cấu hình Resource processor tại Collector để bổ sung environment khi nguồn chưa gửi thuộc tính:

```yaml
processors:
  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
```

Chỉ bổ sung giá trị ở Collector khi biết chắc nguồn không gửi giá trị đúng. Nếu ứng dụng đã gắn environment riêng, không ghi đè tất cả service bằng một giá trị chung. Kiểm tra kết quả Resource ở cả hai backend sau khi transform.

## Bảo toàn liên kết traces xuyên dịch vụ

Liên kết trace dựa trên Trace ID, Span ID, parent relationship và context propagation. Khi đổi backend, các ID này phải được giữ nguyên; không tạo Trace ID mới tại Collector hoặc thay đổi ID trong quá trình chuyển tiếp.

Với HTTP, các service thường propagate W3C Trace Context qua `traceparent` và có thể dùng `tracestate` nếu hệ thống cần vendor state. Khi dùng OpenTelemetry Java Agent/SDK, kiểm tra propagator được cấu hình nhất quán và các HTTP client/server instrumentation đang hoạt động.

Các kiểm tra quan trọng:

- Trace ID ở service gọi và service nhận giống nhau.
- Parent Span ID của server span downstream trỏ đúng client span upstream theo quan hệ thực tế.
- Span kind và status không bị thay đổi khi export.
- Links trên span được giữ nếu pipeline/backend hỗ trợ.
- `tracestate` không bị loại bỏ ngoài ý muốn; vendor-specific state cần được đánh giá khi rời backend cũ.
- Async executor, messaging và reactive boundary vẫn propagate context đúng.

Không dùng vendor-specific trace ID hoặc URL deep link làm định danh chuẩn. URL mở trace thường thay đổi theo backend; hãy giữ Trace ID và xây link mới ở dashboard/backend đích.

## Liên kết logs với traces

Logs có thể liên kết với traces khi record giữ `trace_id` và `span_id` tương ứng. Sau migration, cần xác minh:

- Log record có cùng Trace ID với trace tương ứng.
- Span ID trỏ tới span tồn tại trong trace khi span context có mặt.
- Severity, timestamp, body và Resource attributes không bị mapping sai.
- Log timestamp và trace timestamp dùng timezone/precision phù hợp.
- Query hoặc UI của backend mới có thể mở trace từ log record hoặc lọc logs theo Trace ID.

Nếu backend mới không tự tạo liên kết từ `trace_id`/`span_id`, có thể cần cấu hình derived field, query link hoặc dashboard link. Đây là chức năng hiển thị ở backend; không được thay đổi giá trị ID trong dữ liệu gốc để phù hợp với URL của nhà cung cấp.

Ví dụ log có trace context dưới dạng structured fields:

```json
{
  "timestamp": "2026-12-05T10:15:30.125Z",
  "severity": "ERROR",
  "body": "Inventory reservation failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "service.name": "orders-api",
  "deployment.environment.name": "production"
}
```

Đây là ví dụ minh họa cấu trúc, không phải định dạng bắt buộc cho mọi backend. Trong OTLP, trace context của log record có thể nằm trong các trường chuyên biệt thay vì attributes JSON. Hãy xác minh cách exporter/parser chuyển đổi và tránh tạo hai nguồn trace ID không đồng nhất.

## Liên kết metrics với traces

Metrics thường không chứa Trace ID như một dimension vì cardinality sẽ tăng rất cao. Một số hệ thống dùng exemplars để gắn một measurement với Trace ID/Span ID mẫu. Nếu cả SDK/Collector và backend hỗ trợ exemplars, kiểm tra:

- Exemplar được export và backend lưu giữ.
- Trace ID trong exemplar tồn tại ở trace backend.
- Query từ metric point mở đúng trace hoặc trace search tương ứng.
- Sampling policy không loại toàn bộ trace được exemplar tham chiếu.
- Backend mới có thể giữ exemplar sau khi chuyển temporality/aggregation.

Không thêm Trace ID làm label thông thường để thay thế exemplar. Nếu backend cũ và mới hỗ trợ exemplar khác nhau, ghi rõ giới hạn trong dashboard và giữ dữ liệu gốc ở OTLP nếu có thể.

## Đối chiếu semantics của metrics

Metrics là khu vực dễ phát sinh sai lệch dù số liệu nhìn qua có vẻ tương tự. Cần so sánh:

- Instrument type: counter, up/down counter, gauge, histogram.
- Unit và description.
- Temporality: cumulative hay delta.
- Aggregation và histogram bucket boundaries.
- Start timestamp/reset behavior của cumulative streams.
- Resource attributes và metric attributes.
- Naming convention và mapping giữa metric name cũ/mới.
- Cardinality và cách backend xử lý label dimensions.

Nếu backend mới tự chuyển histogram sang dạng native hoặc đổi bucket layout, phân vị p95/p99 có thể khác dù cùng nguồn đo. So sánh đúng loại aggregation và cửa sổ thời gian; không kết luận dữ liệu bị mất chỉ từ việc tên metric hoặc cấu trúc query khác nhau.

Đối với counter, xác định backend query dùng rate/increase và cách xử lý reset. Đối với delta temporality, xác minh exporter/backend có chuyển đổi hoặc lưu delta đúng semantics. Đối với histogram, kiểm tra bucket boundaries, count, sum và cách tính quantile.

## Giữ semantics của logs

Hai backend có thể ánh xạ severity khác nhau hoặc xử lý body/attributes khác nhau. Trước cutover, so sánh:

- Severity text và severity number.
- Event timestamp và observed timestamp.
- Structured body so với string body.
- Resource attributes so với log attributes.
- Trace ID/Span ID và flags.
- Exception type, message, stack trace và redaction.
- Parser, multiline handling và field extraction.
- Retention, index policy và access control.

Đặc biệt kiểm tra logs có body là JSON hoặc nested attributes. Backend mới có thể parse thành fields khác với backend cũ. Nếu dashboard/alert dựa trên field đã parse, cần cập nhật query và test với record đại diện.

## Dual-write để đối chiếu trước cutover

Trong một cửa sổ migration, Collector có thể gửi cùng telemetry tới hai backend. Ví dụ minh họa:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  batch:
    timeout: 5s

exporters:
  otlp/legacy:
    endpoint: legacy-otlp.example.internal:4317
    tls:
      ca_file: /etc/otelcol/certs/legacy-ca.crt
  otlp/target:
    endpoint: target-otlp.example.internal:4317
    tls:
      ca_file: /etc/otelcol/certs/target-ca.crt

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/legacy, otlp/target]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/legacy, otlp/target]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/legacy, otlp/target]
```

Ví dụ yêu cầu Collector distribution có các component `otlp` tương ứng và chứng chỉ CA đã được mount. Endpoint, TLS, authentication và exporter options cần điều chỉnh theo backend. Dual-write làm tăng network, Collector CPU, exporter queue và chi phí ingest gần gấp đôi trong trường hợp gửi toàn bộ dữ liệu tới cả hai đích; cần giới hạn thời gian và theo dõi riêng lỗi từng exporter.

Hai exporter có thể thành công/thất bại độc lập. Một backend có thể nhận đủ dữ liệu trong khi backend kia bị queue đầy. Không dùng một chỉ số exporter tổng hợp để kết luận cả hai đích đều healthy; dashboard cần phân biệt `otlp/legacy` và `otlp/target`.

### Tránh so sánh dữ liệu bị sampling khác nhau

Nếu hai backend nhận dữ liệu từ cùng một pipeline sau cùng sampling processor, tập dữ liệu sẽ gần tương đương trước khi backend áp dụng xử lý riêng. Nếu mỗi backend có sampling, retention hoặc ingest filter riêng, số lượng records sẽ khác. Ghi rõ chính sách tại từng điểm để phân biệt khác biệt có chủ đích với lỗi delivery.

Không chạy hai sampler độc lập ở hai nhánh dual-write nếu mục tiêu là so sánh cùng một tập traces. Hãy đặt sampling trước fan-out hoặc đảm bảo policy giống nhau; nếu không, chênh lệch không còn phản ánh riêng chất lượng backend.

## Đối chiếu dữ liệu bằng canary

Canary tạo telemetry có marker ổn định để kiểm tra cả hai backend. Một canary hữu ích nên:

- Có service name và environment riêng hoặc marker attribute dễ truy vấn.
- Phát span, log và metric có nội dung/giá trị đã biết.
- Dùng Trace ID duy nhất cho mỗi lần chạy và ghi lại timestamp.
- Có một span downstream hoặc dependency call để kiểm tra trace continuity.
- Có log record gắn đúng Trace ID/Span ID.
- Có metric exemplar nếu hệ thống hỗ trợ.
- Được query tự động ở cả backend cũ và mới.

So sánh kết quả theo cùng cửa sổ thời gian, service, environment và marker. Kiểm tra số lượng canary, độ trễ ingest, Resource attributes, Trace ID, span hierarchy, log correlation và metric value. Canary không chứng minh mọi workload đều tương thích, nhưng giúp phát hiện lỗi đường đi cơ bản sau mỗi thay đổi.

## Đối chiếu volume và chất lượng dữ liệu

Không chỉ so sánh tổng record count. Với mỗi signal, so sánh các chiều sau:

| Signal | Kiểm tra volume | Kiểm tra chất lượng/liên kết |
| --- | --- | --- |
| Traces | Spans received/exported, traces sampled, traces queryable. | Trace ID, parent-child, links, status, events và Resource. |
| Metrics | Data points, series count, scrape/export gaps. | Type, unit, temporality, histogram buckets, Resource và exemplars. |
| Logs | Records theo severity, ingest rate và rejected records. | Timestamp, body, severity, Resource, trace_id/span_id và parsed fields. |

Số lượng giữa hai backend có thể lệch do batching, retry, duplicate delivery, sampling, retention, indexing delay hoặc cách backend đếm. Chọn một cửa sổ đủ dài để loại trừ ingest delay và xác định tolerance trước khi so sánh. Nếu cần đối soát chặt hơn, dùng canary có số lượng xác định và query theo marker thay vì chỉ so sánh tổng volume production.

## Chuyển dashboard, alert và SLO

Backend mới thường có query language, metric naming, label model và alert semantics riêng. Trước cutover:

- Chuyển dashboard theo từng nhóm người dùng và use case.
- Kiểm tra query trả cùng ý nghĩa, không chỉ cùng tên hiển thị.
- Chuyển alert rule, threshold, evaluation window và no-data behavior.
- Kiểm tra notification routing, escalation, silence và maintenance window.
- Xác minh SLI/SLO tính trên cùng cửa sổ và population.
- Tạo link từ log sang trace, từ metric exemplar sang trace và service map nếu backend hỗ trợ.
- Ghi lại các tính năng không tương đương giữa hai backend.

Alert mới nên chạy ở chế độ shadow hoặc thông báo tới kênh test trong giai đoạn đối chiếu. Tránh bật đồng thời hai hệ thống alert production với cùng rule nếu chưa có kế hoạch chống duplicate notification. Khi cutover, chuyển ownership rõ ràng và xác nhận đường escalation.

## Data retention và lịch sử sau migration

Retention khác nhau có thể làm người dùng tưởng dữ liệu bị mất sau cutover. Xác minh:

- Retention theo signal và tier (hot/warm/archive).
- Chính sách downsampling hoặc rollup của metrics.
- Index lifecycle và log archive.
- Trace sampling/retention và giới hạn search window.
- Khả năng export/import historical data.
- Quyền truy cập read-only vào backend cũ trong giai đoạn chuyển tiếp.
- Thời điểm tắt hợp đồng hoặc xóa tenant cũ.

Nếu không migrate lịch sử, ghi rõ ngày bắt đầu dữ liệu mới ở backend đích và nơi tra cứu dữ liệu cũ. Không xóa backend cũ ngay sau khi cutover nếu vẫn cần phục vụ incident investigation, audit hoặc yêu cầu retention. Lịch sử traces/logs có thể tốn kém khi chuyển vì volume lớn; quyết định dựa trên nhu cầu truy vấn và chính sách lưu giữ.

## Bảo mật và quyền truy cập

Chuyển nhà cung cấp là thời điểm cần rà soát lại data residency, region, encryption, identity, access control và secret management. Kiểm tra:

- OTLP exporter dùng TLS và xác minh certificate/hostname.
- API token/credential mới được lưu trong Secret/secret manager, không commit vào repository.
- Quyền ghi telemetry tách khỏi quyền đọc dashboard và quản trị tenant.
- RBAC của backend mới giữ nguyên nguyên tắc least privilege.
- PII/secret redaction và attribute filtering tương đương hoặc chặt hơn.
- Region, retention và xử lý dữ liệu phù hợp yêu cầu tổ chức.
- Credential backend cũ được thu hồi sau khi không còn dùng.

Không gửi profile, log hoặc trace payload nhạy cảm tới backend mới trước khi xác minh data processing và access policy. Trong giai đoạn dual-write, dữ liệu được nhân đôi sang hai nhà cung cấp; phải đánh giá phạm vi chia sẻ và thời gian lưu ở cả hai nơi.

## Kế hoạch cutover theo giai đoạn

Một quy trình thực tế có thể gồm các giai đoạn sau:

### Giai đoạn 1: khảo sát và baseline

- Lập inventory service, signal, pipeline, dashboard, alert và retention.
- Ghi baseline volume, freshness, drop/refusal và query latency.
- Chọn service canary và các trace/log/metric mẫu.
- Xác định mục tiêu, tolerance và rollback trigger.

### Giai đoạn 2: xác minh tương thích

- Kiểm tra OTLP protocol, Resource attributes và semantic conventions.
- Kiểm tra metric temporality, histogram, logs mapping và trace context.
- Validate Collector config và exporter authentication/TLS.
- Xác minh backend query, retention, RBAC và data region.

### Giai đoạn 3: dual-write có giới hạn

- Bật exporter tới backend mới cho canary service hoặc tỷ lệ workload nhỏ.
- So sánh accepted/refused, sent/failed, queue và ingest freshness.
- Kiểm tra cross-signal correlation và dashboard/alert shadow.
- Theo dõi CPU, memory, network và chi phí tăng thêm.

### Giai đoạn 4: mở rộng và cutover

- Mở rộng theo nhóm service sau khi tiêu chí canary đạt.
- Chuyển dashboard, alert và runbook theo nhóm owner.
- Chuyển endpoint/exporter chính sang backend mới.
- Theo dõi sát lỗi, missing data, query và notification trong cửa sổ cutover.
- Giữ backend cũ read-only hoặc dual-write trong thời gian chuyển tiếp đã định.

### Giai đoạn 5: kết thúc migration

- Xác nhận toàn bộ service và pipeline đã chuyển.
- Đối chiếu dữ liệu lịch sử và retention.
- Thu hồi credential cũ, tắt exporter cũ và hạ tầng không còn dùng.
- Lưu compatibility matrix, config revision, quyết định và các giới hạn còn lại.
- Kết thúc dual-write để tránh chi phí trùng lặp.

## Tiêu chí rollback

Đặt rollback trigger trước khi bắt đầu. Một số điều kiện có thể yêu cầu dừng cutover:

- Tỷ lệ exporter failure hoặc queue saturation vượt ngưỡng đã định.
- Canary không xuất hiện ở backend mới trong cửa sổ mục tiêu.
- Trace context bị đứt hoặc logs không liên kết với trace.
- Metric SLI/SLO sai semantics, missing data hoặc alert không hoạt động.
- Backend mới không đáp ứng ingest throughput, query latency hoặc retention.
- Credential/TLS/RBAC hoặc data residency không đạt yêu cầu.
- Chi phí dual-write hoặc ingest vượt ngân sách.

Rollback cần khôi phục exporter/endpoint cũ, cấu hình dashboard/alert và routing theo trạng thái trước cutover. Giữ lại dữ liệu đã gửi tới backend mới theo chính sách; không xóa ngay vì có thể cần điều tra. Sau rollback, xác nhận canary ở backend cũ và ghi lại nguyên nhân để điều chỉnh kế hoạch.

## Checklist kiểm tra liên kết dữ liệu sau chuyển đổi

**Traces**

- Trace ID và Span ID được giữ nguyên.
- Parent-child relationship và links còn đúng.
- W3C `traceparent` propagation hoạt động xuyên service.
- Status, events, attributes và Resource được giữ.
- Sampling policy và trace completeness được so sánh.

**Metrics**

- Metric type, unit, temporality và aggregation tương thích.
- Histogram buckets/count/sum và query percentile được đối chiếu.
- Resource/attributes không bị đổi hoặc mất.
- Exemplars được giữ và liên kết tới trace nếu được hỗ trợ.
- Cardinality và series count nằm trong ngân sách.

**Logs**

- Timestamp, severity, body và structured attributes được giữ.
- `trace_id`/`span_id` trỏ tới trace/span đúng.
- Parser, exception fields và redaction tương đương.
- Query link từ log sang trace hoạt động.
- Logs ưu tiên cao và audit retention được xác minh.

**Backend và vận hành**

- Canary end-to-end xuất hiện ở đích trong thời gian mục tiêu.
- Dashboard, alert, SLO và notification đã được chuyển và test.
- Retention và historical access được công bố rõ.
- TLS, credential, RBAC và data region được kiểm tra.
- Exporter queue, failures, ingest latency và chi phí được theo dõi.
- Rollback trigger và người chịu trách nhiệm đã được xác định.

## Lỗi thường gặp khi thay đổi nhà cung cấp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ đổi endpoint exporter | Dữ liệu tới backend nhưng dashboard/alert và correlation không hoạt động. | Chuyển cả schema mapping, query, alert và cross-signal links. |
| Đổi `service.name` trong lúc cutover | Service history bị chia thành hai nhóm. | Giữ Resource identity hoặc có mapping chuyển tiếp. |
| Không kiểm tra metric temporality | Counter/rate bị sai hoặc histogram khác kết quả. | Đối chiếu temporality, aggregation và bucket boundaries. |
| Backend mới không parse trace IDs trong logs | Không mở được trace từ log. | Cấu hình derived fields/query links và test bằng canary. |
| Dual-write vô thời hạn | Chi phí tăng, dữ liệu phân tán và alert trùng. | Đặt thời hạn, owner và tiêu chí kết thúc dual-write. |
| So sánh volume khi sampling khác nhau | Kết luận nhầm backend bị drop dữ liệu. | Đồng nhất sampling trước fan-out và ghi nhận policy. |
| Xóa backend cũ ngay sau cutover | Mất đường tra cứu lịch sử. | Giữ read-only theo retention và incident policy. |
| Không có rollback trigger | Sự cố migration kéo dài và khó quyết định dừng. | Đặt ngưỡng định lượng và owner trước khi cutover. |

## Nguyên tắc hoàn tất chuyển đổi

- Ứng dụng tiếp tục phát OTLP theo contract đã kiểm thử.
- Resource identity và trace context được giữ xuyên các service.
- Traces, metrics và logs được đối chiếu bằng canary và query thực tế.
- Metric semantics, log fields và correlation được xác minh ở backend mới.
- Dashboard, alert, SLO, retention và access policy đã được chuyển.
- Dual-write chỉ tồn tại trong cửa sổ có mục tiêu và có ngày kết thúc.
- Backend cũ được giữ hoặc loại bỏ theo quyết định lịch sử/retention rõ ràng.
- Có rollback và runbook cho owner vận hành.

Thay đổi nhà cung cấp chỉ hoàn tất khi dữ liệu mới không chỉ được ingest mà còn giữ được ngữ nghĩa và mối liên kết cần thiết để vận hành. Hãy dùng OTLP và Resource conventions làm lớp hợp đồng ổn định, kiểm tra trace context giữa services, đối chiếu metrics theo temporality/aggregation, giữ liên kết logs qua Trace ID/Span ID và xác minh dashboard/alert ở backend đích. Dual-write, canary và tiêu chí rollback giúp chuyển đổi theo từng giai đoạn; việc giữ lịch sử, credential và retention cần được xử lý rõ trước khi ngừng nhà cung cấp cũ.
