# Theo dõi mức ổn định của tín hiệu, instrumentation và thành phần Collector

Một nền tảng OpenTelemetry chỉ đáng tin cậy khi cả ba lớp cùng hoạt động ổn định: ứng dụng tạo traces, metrics và logs đúng ngữ nghĩa; instrumentation trong Java/Spring Boot duy trì cấu hình và context nhất quán; Collector tiếp nhận, xử lý và chuyển tiếp dữ liệu tới backend. Việc Collector trả health check thành công chưa đủ để kết luận toàn bộ hệ thống quan sát đang hoạt động. Cần theo dõi liên tục chất lượng tín hiệu, độ phủ instrumentation và trạng thái từng thành phần Collector.

Đây là bài toán **observability của chính hệ thống observability**. Nhóm vận hành cần biết service nào không phát telemetry, phiên bản Java Agent nào đang chạy, pipeline nào đang drop dữ liệu, exporter nào bị nghẽn và thay đổi gần đây có làm giảm chất lượng tín hiệu hay không. Những thông tin này giúp phát hiện suy giảm trước khi người dùng hoặc đội ứng dụng nhận ra dashboard trống hay trace bị đứt đoạn.

## Ba lớp cần theo dõi

| Lớp | Câu hỏi cần trả lời | Tín hiệu theo dõi |
| --- | --- | --- |
| Tín hiệu | Traces, metrics và logs có đến backend đủ, đúng và đúng thời điểm không? | Accepted/refused, sent/failed, volume, freshness, canary, gaps và chất lượng truy vấn. |
| Instrumentation | Các service có đang dùng đúng SDK/Java Agent, sampler, propagator và semantic conventions không? | Service coverage, version, startup diagnostics, SDK queue/drop, context continuity và schema drift. |
| Collector | Receiver, processor, exporter, connector và extension có hoạt động đúng cấu hình và đủ tài nguyên không? | Process health, component errors, pipeline throughput, queue, memory, CPU, restart và config validity. |

Ba lớp có quan hệ phụ thuộc. Nếu Java Agent không được nạp, Collector có thể vẫn healthy nhưng không nhận spans. Nếu Collector nhận telemetry nhưng exporter lỗi, ứng dụng vẫn phục vụ request bình thường trong khi backend thiếu dữ liệu. Nếu backend ingest thành công nhưng Resource attributes sai, dữ liệu vẫn tồn tại nhưng không thể nhóm theo đúng service hoặc environment.

## Xây dựng bản đồ pipeline và inventory service

Trước khi đặt cảnh báo, cần biết mỗi service gửi signal nào, qua Collector nào và tới backend nào. Bản đồ pipeline tối thiểu nên có:

- Service name, namespace, environment và owner.
- Ngôn ngữ/runtime và cách instrument: Java Agent, SDK hoặc bridge.
- Phiên bản Java Agent, SDK, Spring Boot và thư viện instrumentation quan trọng.
- Endpoint OTLP và protocol mà ứng dụng sử dụng.
- Collector agent/gateway nhận dữ liệu.
- Pipeline traces, metrics, logs và các processor/connector được dùng.
- Exporter/backend, tenant hoặc project đích.
- Chính sách sampling, filtering, retention và mức ưu tiên dữ liệu.

Inventory nên được đối chiếu với dữ liệu thực tế backend nhìn thấy. Danh sách deployment cho biết service dự kiến tồn tại; telemetry cho biết service thực sự đang phát dữ liệu. So sánh hai nguồn giúp tìm service không instrument, cấu hình endpoint sai hoặc Resource attributes không nhất quán.

### Resource attributes hỗ trợ inventory

Với Java/Spring Boot, cần chuẩn hóa tối thiểu các Resource attributes như:

- `service.name`: tên service ổn định, không dùng pod name làm service name.
- `service.namespace`: nhóm hoặc domain sở hữu service.
- `service.version`: phiên bản ứng dụng đang triển khai.
- `deployment.environment.name`: môi trường như dev, staging hoặc production.
- `telemetry.sdk.name` và `telemetry.sdk.version`: SDK tạo telemetry.
- `telemetry.distro.name` và `telemetry.distro.version`: distribution nếu có.
- `host.name`, `k8s.namespace.name`, `k8s.pod.name`: thông tin runtime/node khi phù hợp.

Các key và semantics cần khớp phiên bản Semantic Conventions đang dùng. Không đưa pod UID, request ID hoặc user ID vào label metric inventory nếu điều đó tạo cardinality cao. Những giá trị định danh instance có thể giữ ở Resource hoặc metadata truy vấn phù hợp, tùy backend.

## Theo dõi chất lượng traces

Traces cần được đánh giá cả về volume và tính toàn vẹn. Một trace có thể xuất hiện nhưng thiếu root span, client span hoặc đoạn async do propagation/sampling không nhất quán.

Các chỉ số vận hành nên xem xét:

- Số spans được receiver chấp nhận và exporter gửi thành công.
- Số spans bị từ chối hoặc drop tại SDK, Collector processor và exporter queue.
- Tỷ lệ trace có server span cho các endpoint quan trọng.
- Tỷ lệ trace lỗi/chậm có đủ spans để điều tra theo chính sách sampling.
- Tỷ lệ trace có parent/child hoặc links hợp lệ ở các luồng xuyên dịch vụ.
- Độ trễ từ thời điểm request đến khi trace truy vấn được ở backend.
- Tỷ lệ spans thiếu các Resource attributes bắt buộc.

Không so sánh trực tiếp tổng spans ở receiver với tổng spans ở backend nếu có sampling, filtering, tail sampling hoặc fan-out. Hãy ghi rõ chính sách dự kiến và so sánh ở các ranh giới phù hợp. Ví dụ, nếu head sampler giữ 10% trace thì lượng spans tới Collector thấp hơn lượng spans được tạo; đây là hành vi có chủ đích, không phải drop bất thường.

### Kiểm tra trace completeness

Chọn một số luồng nghiệp vụ quan trọng, ví dụ HTTP request → service A → service B → database. Tạo canary hoặc synthetic request có marker không nhạy cảm, sau đó xác nhận:

1. Server span của service đầu tiên xuất hiện.
2. Client span thể hiện dependency call.
3. Service nhận request tạo server span với cùng Trace ID.
4. Context được giữ qua executor/message boundary nếu luồng có async.
5. Error status/event xuất hiện đúng khi canary tạo lỗi thử nghiệm.
6. Trace có thể truy vấn trong backend trong thời gian mục tiêu.

Không yêu cầu mọi trace phải chứa cùng số span; sampling, cache hit và code path khác nhau có thể tạo cấu trúc khác. Hãy xác định invariants của từng luồng quan trọng rồi kiểm tra các điều kiện đó.

## Theo dõi chất lượng metrics

Metrics hỗ trợ SLI/SLO, cảnh báo và đánh giá saturation. Những vấn đề cần theo dõi gồm mất điểm đo, scrape/export chậm, cardinality tăng, metric name/type thay đổi và Resource attributes bị thiếu.

Theo dõi:

- Data points được receiver chấp nhận/từ chối và exporter gửi thành công/thất bại.
- Độ trễ từ collection tới khi query được.
- Khoảng trống dữ liệu cho các metric SLI/SLO quan trọng.
- Số lượng series và tốc độ tăng cardinality.
- Tỷ lệ metric thiếu `service.name`, environment hoặc version.
- Thay đổi metric type, unit, temporality hoặc aggregation.
- Lỗi scrape nếu dùng Prometheus receiver hoặc scrape pipeline riêng.

Metrics có thể dùng cumulative hoặc delta temporality. Khi kiểm tra continuity, cần hiểu semantics của instrument và backend. Counter cumulative có thể tiếp tục tăng sau một lần collection bị bỏ nếu process còn giữ state; delta metric bị mất trong lần export có thể không thể tái tạo. Không áp dụng một công thức kiểm tra gap cho mọi loại metric.

Đối với metric phục vụ SLO, đặt cảnh báo dựa trên missing data và khả năng tính SLI. Nếu metric nguồn biến mất, alert dựa trên chính metric đó có thể không chạy; cần có tín hiệu độc lập báo mất telemetry.

## Theo dõi chất lượng logs

Logs cần được theo dõi theo severity và khả năng liên kết với trace. Volume tổng có thể tăng trong sự cố nhưng cũng có thể giảm bất thường khi logger level hoặc appender bị thay đổi.

Các kiểm tra hữu ích:

- Số log records được nhận, gửi, từ chối và drop.
- Phân bố DEBUG/INFO/WARN/ERROR theo service.
- Tỷ lệ ERROR logs có `trace_id`/`span_id` khi được tạo trong request context.
- Tỷ lệ log records có Resource attributes chuẩn.
- Kích thước log body, số attributes và các trường có nguy cơ chứa PII/secret.
- Backend ingest latency, rejected records, quota và retention.

Không cảnh báo chỉ dựa trên tổng log volume giảm nếu service có thể ít traffic hơn. Kết hợp với request rate, synthetic canary hoặc một sự kiện định kỳ để phân biệt ít hoạt động với lỗi appender/exporter. Với security/audit logs, cần theo dõi pipeline riêng và đối soát với nguồn sự thật nếu có yêu cầu lưu giữ nghiêm ngặt.

## Theo dõi instrumentation trong Java/Spring Boot

Instrumentation có thể suy giảm mà ứng dụng vẫn chạy bình thường. Các thay đổi như cập nhật Java Agent, đổi Spring Boot, thay HTTP client, thay logging backend hoặc vô tình tạo hai SDK provider có thể làm telemetry biến mất, trùng lặp hoặc sai context.

Các điểm cần theo dõi:

- Java Agent có được nạp đúng JVM và đúng version không.
- Startup log có cảnh báo instrumentation module không tương thích hoặc exporter không khởi tạo không.
- `OTEL_SERVICE_NAME`, Resource attributes, sampler, propagator và OTLP endpoint có đúng môi trường không.
- SDK exporter có queue full, timeout, retry exhaustion hoặc shutdown flush failure không.
- Spring MVC/WebFlux, HTTP client, JDBC, messaging và executor có instrumentation tương ứng không.
- Manual instrumentation có tạo span và kết thúc span trên cả success/failure không.
- Trace context có được truyền qua thread, async callback và messaging boundary không.
- Có hai instrumentation cùng tạo span cho một thao tác, dẫn tới duplicate span không.

### Theo dõi phiên bản và độ phủ instrumentation

Tạo dashboard theo `service.name`, `service.version`, `telemetry.sdk.version` và thông tin distribution phù hợp. Cần biết:

- Bao nhiêu service production đã phát telemetry trong cửa sổ gần nhất.
- Bao nhiêu service đang chạy phiên bản Java Agent/SDK được phê duyệt.
- Bao nhiêu service thiếu Resource attributes bắt buộc.
- Bao nhiêu service không có canary trace/log/metric trong khoảng thời gian dự kiến.
- Bao nhiêu service phát telemetry từ nhiều version cùng lúc trong giai đoạn rollout.

Không chỉ dựa vào `telemetry.sdk.version` để xác định Java Agent version; distribution và agent có thể cung cấp attributes riêng. Dùng deployment metadata làm nguồn chuẩn cho version đã triển khai, sau đó đối chiếu với telemetry thực tế.

### Phát hiện instrumentation bị tắt hoặc không recording

Một ứng dụng có thể gửi request bình thường nhưng không có spans vì:

- Java Agent không được thêm vào JVM startup command.
- SDK không được khởi tạo hoặc ứng dụng dùng `OpenTelemetry.noop()`.
- Sampler loại bỏ toàn bộ trace ngoài dự kiến.
- Exporter endpoint/protocol sai.
- Span không được end nên chưa export.
- Code chạy trong thread/async boundary không có context.
- Instrumentation module không hỗ trợ phiên bản framework/client đang dùng.

Canary request theo lịch và kiểm tra span marker ở backend là cách phát hiện sớm hơn việc chờ người dùng báo trace trống. Với mỗi service quan trọng, định nghĩa một kỳ vọng canary phù hợp với traffic và sampling policy.

## Theo dõi trạng thái Collector process

Collector là workload production và cần được giám sát như mọi dịch vụ khác. Theo dõi tối thiểu:

- CPU, memory/RSS, runtime heap và garbage collection nếu có.
- Process uptime, restart count, OOMKilled và exit reason.
- Receiver accepted/refused theo signal.
- Processor dropped/refused theo component và signal nếu có metric.
- Exporter sent/failed, retry và export latency.
- Exporter queue size/capacity và enqueue failures.
- Persistent queue disk usage, I/O latency và lỗi storage.
- Số pipeline/replica và phân phối tải giữa các instance.

Tên internal metrics có thể thay đổi theo Collector version/distribution và feature gate. Xác minh metric thực tế trên binary đang chạy trước khi xây dashboard. Không hard-code một tên metric chỉ vì nó xuất hiện trong tài liệu của phiên bản khác.

Ví dụ các truy vấn PromQL khi internal metrics của Collector được expose với các tên phổ biến:

```promql
# Tỷ lệ receiver refused trên tổng số spans receiver đã xử lý trong 5 phút
sum(rate(otelcol_receiver_refused_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_receiver_accepted_spans[5m]))
  + sum(rate(otelcol_receiver_refused_spans[5m])),
  1
)

# Tỷ lệ exporter send failures trên tổng số spans đã gửi hoặc thất bại
sum(rate(otelcol_exporter_send_failed_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_exporter_sent_spans[5m]))
  + sum(rate(otelcol_exporter_send_failed_spans[5m])),
  1
)

# Mức sử dụng queue theo tỷ lệ capacity
max by (exporter) (
  otelcol_exporter_queue_size
  / clamp_min(otelcol_exporter_queue_capacity, 1)
)
```

Các biểu thức là mẫu để bắt đầu; kiểm tra metric names, labels và semantics trên Collector version thực tế. Với queue, cần lọc theo exporter/instance khi muốn xác định replica hoặc backend cụ thể. Không cộng counter của nhiều instance rồi so với một capacity đơn lẻ.

## Theo dõi từng loại component Collector

### Receiver

Receiver là điểm tiếp nhận dữ liệu. Theo dõi accepted/refused theo traces, metrics, logs và protocol. Nếu accepted không tăng, kiểm tra client, endpoint, network, TLS/authentication và pipeline reference. Nếu refused tăng, kiểm tra memory pressure, rate limit, payload hoặc receiver error.

### Processor

Processor có thể lọc, biến đổi, sampling, enrich, batch hoặc giới hạn bộ nhớ. Theo dõi dropped/refused, latency và trạng thái queue/state nếu component hỗ trợ. Khi dữ liệu biến mất, xác minh processor có được khai báo trong đúng pipeline, đúng thứ tự và đúng điều kiện. Đặc biệt theo dõi tail sampling decision, late spans, memory usage và cardinality.

### Exporter

Exporter gửi dữ liệu tới backend. Theo dõi sent/failed, queue size/capacity, enqueue failures, retry và backend response. Phân biệt lỗi tạm thời như timeout/429/503 với lỗi cấu hình như endpoint hoặc credential sai. Queue tăng liên tục cho thấy throughput export không theo kịp ingest.

### Connector

Connector nối pipeline nguồn và đích hoặc chuyển đổi tín hiệu. Kiểm tra connector được tham chiếu như exporter ở pipeline nguồn và receiver ở pipeline đích. Theo dõi throughput ở cả hai pipeline và xác minh signal đầu vào/đầu ra. Với `spanmetrics` hoặc `servicegraph`, theo dõi cardinality và memory/state vì connector có thể tạo metrics từ traces.

### Extension

Extension hỗ trợ các chức năng như health check, authentication, file storage hoặc profiling. Kiểm tra extension được bật trong `service.extensions`, endpoint quản trị không bị expose ngoài ý muốn và storage/authentication hoạt động. Health extension không chứng minh exporter/backend healthy.

## Bảng tín hiệu vận hành Collector

| Thành phần | Dấu hiệu ổn định | Dấu hiệu suy giảm | Hành động điều tra |
| --- | --- | --- | --- |
| Receiver | Accepted tăng theo tải dự kiến, refused thấp. | Accepted bằng 0 hoặc refused tăng. | Endpoint, protocol, auth, network và pipeline wiring. |
| Processor | Drop theo policy dự kiến, latency và memory ổn định. | Drop ngoài dự kiến, state tăng, CPU/memory tăng. | Điều kiện filter/sampling, thứ tự và component config. |
| Exporter | Sent tăng, failures thấp, queue drain. | Queue tăng, retry/send failures kéo dài. | Backend latency, rate limit, credentials, consumers và queue. |
| Connector | Dữ liệu tới pipeline đích đúng signal. | Pipeline đích trống hoặc cardinality tăng mạnh. | Component ID, source/destination signal và dimensions. |
| Extension | Storage/auth/health hoạt động đúng mục tiêu. | Storage error, auth failure hoặc endpoint mở rộng. | Mount/permissions, credential, bind address và network policy. |
| Process | CPU/memory/restarts trong baseline. | OOMKilled, restart loop, GC hoặc saturation cao. | Sizing, memory limiter, queue, stateful processors và tải. |

## Thiết kế SLI/SLO cho pipeline telemetry

Không cần một SLO duy nhất cho toàn bộ telemetry. Chọn SLI theo mục đích và signal. Một số ví dụ:

| SLI | Công thức/định nghĩa | Lưu ý |
| --- | --- | --- |
| Receiver acceptance | Accepted / (Accepted + Refused) trong cửa sổ. | Đo tại receiver; không chứng minh backend ingest. |
| Export success | Sent / (Sent + Send failed) trong cửa sổ. | Cần hiểu retry và partial success semantics. |
| Telemetry freshness | Thời gian từ canary emit tới khi query được. | Đo end-to-end bằng canary marker. |
| Service instrumentation coverage | Service có telemetry hợp lệ / service dự kiến phát telemetry. | Cần inventory service độc lập. |
| Trace completeness | Canary traces đáp ứng các span/relationship invariant / tổng canary traces. | Không yêu cầu trace có số span cố định nếu code path khác nhau. |
| Metric continuity | Khoảng collection/export thiếu của metric SLI/SLO. | Phụ thuộc temporality và collection interval. |
| Log delivery | Records ưu tiên cao được backend ingest / records được tạo theo canary/nguồn đối chiếu. | Cần phân biệt filtering có chủ đích với drop ngoài ý muốn. |

Các tỷ lệ acceptance/success ở từng chặng chỉ là SLI cục bộ. Để đo delivery end-to-end, cần canary hoặc cơ chế đối chiếu nguồn/đích. Không nhân các tỷ lệ cục bộ một cách máy móc nếu các counter có semantics khác nhau hoặc có sampling/aggregation ở giữa.

### Đặt mục tiêu và cửa sổ đo

Mục tiêu phụ thuộc mức quan trọng của service, signal và chi phí backend. Ví dụ, một hệ thống có thể yêu cầu canary traces của luồng thanh toán truy vấn được trong vòng một phút, trong khi debug logs có thể chấp nhận lọc theo policy. Các con số cụ thể cần được thống nhất với owner và kiểm chứng bằng tải thực.

Sử dụng cửa sổ đủ dài để tránh alert do burst ngắn nhưng đủ ngắn để phát hiện sự cố trước khi hết ngân sách. Kết hợp alert theo tỷ lệ lỗi, số lượng tuyệt đối và độ mới của dữ liệu; một service ít traffic có thể có tỷ lệ bất thường từ chỉ một record.

## Canary và synthetic telemetry

Canary giúp kiểm tra đường đi end-to-end độc lập với health check. Một canary có thể phát span, metric hoặc log marker định kỳ qua cùng cấu hình SDK/Collector/backend với workload thật.

Thiết kế canary tốt cần:

- Marker cố định, không chứa PII hoặc secret.
- Service/environment riêng hoặc attributes dễ lọc.
- Tần suất đủ để phát hiện outage nhưng không tạo volume đáng kể.
- Query backend tự động với cửa sổ thời gian rõ ràng.
- Cảnh báo khi marker không xuất hiện hoặc freshness vượt ngưỡng.
- Theo dõi cả traces, metrics và logs nếu cả ba signal đều quan trọng.

Canary không thay thế kiểm tra dữ liệu thật. Nó xác nhận một luồng đại diện có thể hoạt động; một số instrumentation cụ thể hoặc route đặc biệt vẫn có thể hỏng. Kết hợp canary với inventory coverage và telemetry self-metrics.

## Theo dõi thay đổi cấu hình và phiên bản

Mức ổn định thường suy giảm sau thay đổi: nâng Java Agent, đổi Spring Boot, thay Collector distribution, thêm processor, đổi endpoint hoặc sửa sampling policy. Mỗi thay đổi cần có version, owner, thời điểm, phạm vi rollout và cách rollback.

Theo dõi:

- Collector version/distribution và image digest.
- Java Agent/SDK version theo service.
- Config revision hoặc Git commit đã triển khai.
- Component list, feature gate và extension được bật.
- Thay đổi sampler, propagator, Resource attributes và semantic conventions.
- Thay đổi backend endpoint, TLS/authentication và queue/storage.
- Số instance đã cập nhật so với tổng số instance dự kiến.

Không ghi secret hoặc nội dung credential vào config revision metadata. Chỉ lưu hash/commit ID và thông tin version không nhạy cảm.

## Nâng cấp theo từng giai đoạn

Không nên nâng toàn bộ Java Agent/SDK và Collector cùng lúc nếu cần khả năng quy trách nhiệm khi tín hiệu suy giảm. Một quy trình an toàn có thể:

1. Đọc release notes và compatibility matrix của Java Agent, SDK, Collector distribution và backend exporter.
2. Kiểm tra thay đổi API, semantic conventions, default sampler, protocol và feature gates.
3. Validate cấu hình Collector bằng đúng binary/version đích.
4. Chạy integration test cho traces, metrics, logs, propagation, events và exception.
5. Triển khai Collector canary hoặc một nhóm service nhỏ.
6. So sánh accepted/refused, sent/failed, queue, resource usage và canary freshness với baseline.
7. Mở rộng rollout theo từng nhóm nếu không có regression.
8. Dừng rollout và rollback khi SLI vượt ngưỡng hoặc dữ liệu bị sai semantics.
9. Xác nhận tất cả replica đã về version mục tiêu và inventory được cập nhật.

Khi thay đổi semantic conventions, có thể cần giai đoạn chuyển tiếp để dashboard/query hiểu cả key cũ và mới. Tránh đổi key Resource quan trọng đồng thời với nâng cấp exporter nếu không có kế hoạch tương thích.

## Phát hiện drift và sai lệch cấu hình

Drift xảy ra khi các instance của cùng service hoặc Collector không còn cùng cấu hình/version dự kiến. Ví dụ, một số pod dùng sampler 10%, số khác dùng 100%; một gateway replica có receiver TLS còn replica khác không; hoặc một service vẫn gửi tới endpoint cũ.

Phát hiện drift bằng cách:

- So sánh deployment/config revision với metadata telemetry.
- Group theo `service.version`, SDK/distro version và environment.
- Theo dõi số instance chưa cập nhật sau rollout.
- Kiểm tra endpoint và protocol trong config đã resolve mà không log secret.
- So sánh pipeline/component inventory giữa các replica.
- Cảnh báo khi cùng service name có nhiều version ngoài giai đoạn rollout cho phép.

Một số khác biệt có thể có chủ đích, như canary version hoặc rolling update. Cần gắn rollout window và expected version set để tránh alert sai.

## Runbook khi tín hiệu suy giảm

Khi dashboard cho thấy telemetry giảm hoặc mất:

1. Xác định signal, service, environment, Collector instance và thời điểm bắt đầu.
2. Kiểm tra canary freshness và inventory coverage.
3. Kiểm tra ứng dụng có request/traffic hay không; tránh nhầm traffic thấp với lỗi instrumentation.
4. Kiểm tra Java Agent/SDK version, startup logs, sampler và exporter queue/drop.
5. Kiểm tra receiver accepted/refused ở Collector.
6. Kiểm tra processor drop/filter/sampling và component errors.
7. Kiểm tra exporter queue, retry, sent/failed và backend response.
8. Kiểm tra backend ingest, tenant, indexing, retention và query.
9. Đối chiếu với config revision và deployment vừa thay đổi.
10. Khôi phục theo đúng chặng, sau đó xác nhận canary và SLI trở lại baseline.

Không restart hàng loạt Collector hoặc Java service trước khi thu thập counter, logs và config revision. Restart có thể làm mất queue trong RAM hoặc state của tail sampling, khiến bằng chứng về nguyên nhân biến mất.

## Lỗi thường gặp khi giám sát hệ thống observability

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ monitor health endpoint | Không phát hiện receiver/exporter hoặc backend lỗi. | Thêm self-metrics và canary end-to-end. |
| Không có inventory service | Không biết service nào đáng lẽ phải phát telemetry. | Đối chiếu deployment inventory với telemetry thực tế. |
| Counter so sánh khác semantics | Báo drop giả do sampling, batch hoặc aggregation. | Định nghĩa ranh giới và semantics cho từng SLI. |
| Chỉ theo dõi tổng volume | Không phát hiện một signal/service cụ thể biến mất. | Chia theo signal, service, environment và pipeline. |
| Không theo dõi version | Regression sau upgrade khó truy nguyên. | Gắn version/config revision vào dashboard và rollout. |
| Alert trên log volume tuyệt đối | False positive khi traffic thay đổi. | Chuẩn hóa theo request rate và severity. |
| Không kiểm tra trace completeness | Trace có mặt nhưng thiếu spans/context. | Dùng canary và invariant theo luồng quan trọng. |
| Restart để xử lý mọi lỗi | Mất queue/state và che nguyên nhân. | Thu thập bằng chứng, xử lý theo hop và restart có kiểm soát. |

## Checklist vận hành định kỳ

- Inventory service và pipeline được cập nhật theo deployment thực tế.
- Traces, metrics và logs có dashboard accepted/refused/sent/failed/freshness.
- Canary end-to-end chạy và có alert khi dữ liệu biến mất.
- Trace completeness được kiểm tra cho luồng nghiệp vụ quan trọng.
- Metrics SLI/SLO có continuity và cardinality trong ngân sách.
- Logs được theo dõi theo severity và chính sách audit/security.
- Java Agent/SDK versions và Resource attributes được kiểm kê.
- Collector receiver, processor, exporter, connector và extension có trạng thái/metric phù hợp.
- CPU, memory, queue, disk, restart và OOM được theo dõi.
- Config revision, image digest và rollout status được lưu.
- Upgrade được canary, so sánh baseline và có rollback.
- Runbook xác định thứ tự chẩn đoán từ JVM tới backend.

Theo dõi mức ổn định của tín hiệu, instrumentation và thành phần Collector giúp đội vận hành biết dữ liệu có được tạo, tiếp nhận, xử lý và truy vấn đúng hay không. Hãy kết hợp inventory service, Resource/version metadata, internal telemetry của Collector, kiểm tra instrumentation Java và canary end-to-end. Đặt SLI theo từng signal, phân biệt sampling có chủ đích với drop ngoài ý muốn, theo dõi drift sau thay đổi và nâng cấp theo từng giai đoạn. Khi có sự cố, lần theo từng chặng từ JVM tới backend để tìm đúng điểm suy giảm và khôi phục mà không làm mất thêm state hoặc queue đang chờ.
