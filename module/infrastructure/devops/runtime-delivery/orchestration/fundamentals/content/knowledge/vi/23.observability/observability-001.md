# Phân biệt log, chỉ số, dấu vết phân tán và sự kiện điều phối

## Vì sao cần nhiều tín hiệu quan sát?

Một Kubernetes workload có thể gồm nhiều Pod, Service, node, volume, controller và dependency bên ngoài. Khi người dùng báo request chậm hoặc lỗi, chỉ nhìn trạng thái Pod chưa đủ để xác định nguyên nhân. Pod có thể vẫn Running nhưng ứng dụng trả lỗi; CPU có thể thấp nhưng request đang chờ database; Deployment có thể chưa rollout xong vì Pod Pending; hoặc một request đi qua nhiều service và chỉ một đoạn trong chuỗi bị chậm.

Observability là khả năng suy luận trạng thái bên trong hệ thống từ những tín hiệu mà hệ thống phát ra. Trong vận hành container orchestration, bốn nhóm tín hiệu thường được dùng cùng nhau:

- **Logs (nhật ký):** ghi lại sự kiện hoặc thông tin chi tiết xảy ra tại một thời điểm.
- **Metrics (chỉ số):** biểu diễn số liệu định lượng theo thời gian, thường được tổng hợp để phát hiện xu hướng và cảnh báo.
- **Traces (dấu vết phân tán):** mô tả đường đi và thời gian của một request hoặc operation qua nhiều thành phần.
- **Kubernetes Events (sự kiện điều phối):** ghi nhận điều kiện và hoạt động liên quan đến object như Pod, Job, Deployment, node và volume.

Mỗi loại trả lời một câu hỏi khác nhau. Metrics cho biết vấn đề đang xảy ra ở mức nào và bắt đầu từ khi nào; trace chỉ ra đoạn nào trong luồng request đóng góp vào độ trễ; log cung cấp chi tiết để hiểu hành vi và lỗi; Kubernetes Events cho biết controller hoặc kubelet đã làm gì với workload. Kết hợp chúng giúp chẩn đoán scheduling, discovery, storage, rollout, tự phục hồi và autoscaling.

## 1. Bốn tín hiệu và câu hỏi mà chúng trả lời

| Tín hiệu | Đơn vị quan sát | Câu hỏi chính | Ví dụ |
|---|---|---|---|
| Log | Bản ghi có timestamp và ngữ cảnh | Điều gì đã xảy ra? | Request bị lỗi xác thực, ứng dụng không kết nối được database |
| Metric | Giá trị số theo thời gian | Bao nhiêu, nhanh/chậm tới mức nào, xu hướng ra sao? | Request rate, error rate, CPU, memory, p95 latency |
| Trace | Một trace gồm nhiều span có quan hệ | Request đã đi qua đâu và mất thời gian ở bước nào? | Ingress → frontend → API → database |
| Kubernetes Event | Thông báo gắn với object và hoạt động điều phối | Kubernetes đã quan sát hoặc thực hiện điều gì? | FailedScheduling, BackOff, FailedMount, ScalingReplicaSet |

Có thể nhớ sự khác nhau qua một tình huống: API trả HTTP 500. Metric cho thấy tỷ lệ lỗi tăng từ 0,2% lên 8%; trace cho thấy span gọi database lỗi timeout; log của API ghi timeout cùng trace ID và tên operation; Event của Pod cho thấy container vừa restart vì OOMKilled. Các tín hiệu bổ sung cho nhau để tạo thành một lời giải thích đầy đủ hơn.

Không nên cố dùng một loại tín hiệu để trả lời mọi câu hỏi. Log không thuận tiện để tính tỷ lệ lỗi trên hàng triệu request nếu không có hệ thống phân tích phù hợp; metric thường không chứa đủ chi tiết để hiểu một request cụ thể; trace không thay thế log nghiệp vụ; Event không phải audit trail đầy đủ.

## 2. Logs: ghi lại điều đã xảy ra

Log là các bản ghi mô tả hoạt động của ứng dụng, runtime hoặc thành phần nền tảng. Mỗi bản ghi thường có timestamp, severity, nội dung và các trường ngữ cảnh.

Ví dụ log dạng text:

~~~text
2026-12-02T10:15:31Z ERROR database query timed out after 3s
~~~

Log có cấu trúc giúp máy tìm kiếm và nhóm bản ghi dễ hơn:

~~~json
{
  "timestamp": "2026-12-02T10:15:31.420Z",
  "severity": "ERROR",
  "service.name": "catalog-api",
  "service.version": "2.4.1",
  "environment": "production",
  "message": "database query timed out",
  "operation": "GetProduct",
  "duration_ms": 3000,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

Các trường này là ví dụ minh họa. Tên trường có thể thay đổi theo logging library và schema của tổ chức; điều quan trọng là dùng quy ước nhất quán.

### Log trong container và Kubernetes

Ứng dụng container thường ghi log ra stdout và stderr. Container runtime thu thập các luồng này và kubelet cung cấp chúng qua lệnh kubectl logs khi Pod/container và log file còn tồn tại trên node.

~~~bash
# Xem log của Pod
kubectl logs <pod-name> -n <namespace>

# Chọn container trong Pod nhiều container
kubectl logs <pod-name> -n <namespace> -c <container-name>

# Theo dõi log mới
kubectl logs -f <pod-name> -n <namespace> -c <container-name>

# Xem log của lần chạy container trước sau khi restart
kubectl logs <pod-name> -n <namespace> -c <container-name> --previous

# Lấy log từ Pod thuộc Deployment
kubectl logs deployment/<deployment-name> -n <namespace>
~~~

Lệnh đọc log từ Deployment có thể chọn một Pod phù hợp; nó không tự tổng hợp toàn bộ log của mọi replica. Khi cần so sánh nhiều Pod, hãy liệt kê Pod theo label và truy vấn log tập trung theo service, Pod, container hoặc run ID.

### Vì sao cần hệ thống log tập trung?

Log cục bộ gắn với vòng đời container và node. Log có thể không còn khi Pod bị xóa, node được thay thế hoặc runtime xoay vòng file log. Một workload có nhiều replica cũng khiến việc truy vấn từng Pod trở nên chậm và thiếu nhất quán.

Mô hình phổ biến:

1. Ứng dụng ghi log có cấu trúc ra stdout/stderr.
2. Agent trên node, thường triển khai bằng DaemonSet, thu thập log container.
3. Agent bổ sung metadata như cluster, namespace, Pod, container, node và workload.
4. Log được gửi tới backend tập trung để lưu trữ, tìm kiếm, phân quyền và áp dụng retention.
5. Người vận hành truy vấn log theo thời gian, service, severity, trace ID hoặc run ID.

Sidecar collector cũng có thể được dùng khi ứng dụng ghi file log riêng hoặc cần xử lý đặc thù. Tuy nhiên, sidecar làm tăng tài nguyên và cần phối hợp shutdown, volume và buffer. Với stdout/stderr thông thường, node-level agent thường giảm công việc cấu hình trên từng Pod.

### Ghi log hữu ích và an toàn

Một log vận hành nên có timestamp, severity, service name/version, environment, operation, mã lỗi ổn định và correlation ID khi có. Với workload nền, nên có Job name, run ID, shard ID và checkpoint. Nội dung cần đủ để chẩn đoán nhưng không nên chứa password, access token, private key, session cookie hoặc payload nhạy cảm.

Không ghi một log ERROR cho mọi lần retry tạm thời nếu lỗi đó là hành vi dự kiến; cách ghi log không phù hợp có thể tạo noise và che mất sự cố thật. Dùng severity nhất quán, giới hạn log lặp và ghi rõ lần retry hiện tại cùng nguyên nhân.

## 3. Metrics: đo lường trạng thái theo thời gian

Metric là chuỗi thời gian gồm tên metric, nhãn (labels), timestamp và giá trị. Metrics phù hợp để tổng hợp, so sánh theo thời gian, phát hiện xu hướng và tạo alert.

Các loại metric thường gặp:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Counter | Giá trị chỉ tăng hoặc reset khi process khởi động lại | Tổng request, tổng lỗi, số lần retry |
| Gauge | Giá trị có thể tăng hoặc giảm | Số request đang chạy, memory đang dùng, số Pod Ready |
| Histogram | Phân phối quan sát được theo các bucket và thống kê tổng | Request duration, kích thước response |
| Summary | Thống kê phân vị được tính tại phía instrumented process, cùng count/sum | Quantile latency tại một instance |

Counter thường được truy vấn bằng rate hoặc increase trong một cửa sổ thời gian. Gauge phản ánh trạng thái tại thời điểm lấy mẫu. Histogram cho phép tổng hợp phân phối qua nhiều instance khi dùng bucket tương thích; quantile của Summary thường không thể tổng hợp chính xác giữa nhiều replica.

Ví dụ các metric ứng dụng:

- **http_server_requests_total:** tổng request theo service, method, route và status class.
- **http_server_request_duration_seconds_bucket:** bucket thời gian xử lý request.
- **http_server_active_requests:** số request đang xử lý.
- **process_resident_memory_bytes:** memory resident của process.
- **worker_jobs_processed_total:** số tác vụ nền đã xử lý.

Tên metric ở trên mang tính minh họa; tên thực tế phụ thuộc thư viện instrumentation và quy ước metric.

### Cardinality của labels

Labels giúp lọc và nhóm metric, nhưng mỗi tổ hợp label tạo một time series riêng. Nếu label chứa giá trị gần như duy nhất cho mỗi request như request ID, user ID, email, URL đầy đủ hoặc trace ID, số series có thể tăng rất nhanh.

Nên dùng label có tập giá trị hữu hạn và ổn định như:

- service, environment, namespace, workload.
- HTTP method và status class.
- route template như /products/{id} thay vì URL có ID cụ thể.
- region, cluster hoặc một số loại operation được kiểm soát.

Không đưa dữ liệu cá nhân, token hoặc identifier không giới hạn vào metric labels. Chi tiết theo request phù hợp hơn với log hoặc trace, nơi có thể áp dụng sampling và retention khác.

### RED và USE

Hai nhóm chỉ số giúp chọn metric ban đầu:

| Phương pháp | Thành phần | Dùng để quan sát |
|---|---|---|
| RED | Rate, Errors, Duration | Dịch vụ xử lý bao nhiêu request, có bao nhiêu lỗi và mất bao lâu |
| USE | Utilization, Saturation, Errors | Tài nguyên được sử dụng bao nhiêu, có hàng đợi/bão hòa không và có lỗi phần cứng/tài nguyên không |

Với API, RED thường hữu ích. Với node, CPU, disk, network và pool kết nối, USE giúp phát hiện điểm nghẽn. Cần kết hợp cả hai: CPU cao chưa chắc người dùng đang gặp lỗi, còn latency cao có thể xuất hiện dù CPU thấp nếu request chờ dependency.

## 4. Metrics của Kubernetes và workload

Không phải mọi metric đều đến từ cùng một nguồn:

| Nguồn | Dữ liệu tiêu biểu | Mục đích |
|---|---|---|
| kubelet/cAdvisor hoặc runtime metrics | CPU, memory, container resource usage | Phân tích tài nguyên container/node |
| Metrics Server | CPU và memory usage gần thời điểm hiện tại của Pod/node | Cung cấp Resource Metrics API cho kubectl top và HPA resource metrics |
| kube-state-metrics | Trạng thái object Kubernetes như replicas desired/available, Pod phase, Job conditions | Theo dõi trạng thái điều phối từ Kubernetes API |
| Prometheus hoặc backend metrics | Lưu trữ time series, query, alert và dashboard | Quan sát xu hướng dài hạn và SLO |
| Instrumentation của ứng dụng | Request rate, latency, error, queue depth, business metrics | Quan sát hành vi nghiệp vụ |

Metrics Server không phải hệ thống lưu trữ metrics dài hạn và không thay thế Prometheus hoặc backend quan sát tương đương. Nó cung cấp dữ liệu tài nguyên gần hiện tại qua API để các thành phần như HPA sử dụng.

kube-state-metrics không đo trực tiếp CPU hay memory của container. Nó đọc trạng thái object từ Kubernetes API và chuyển thành metrics. Ví dụ, metric về số replica available cho biết controller đang báo cáo trạng thái gì; metric container CPU cần nguồn resource usage khác.

Một số lệnh hữu ích:

~~~bash
# Xem CPU và memory gần hiện tại của node
kubectl top nodes

# Xem CPU và memory của Pod
kubectl top pods -n <namespace>

# Xem chi tiết từng container trong Pod
kubectl top pods -n <namespace> --containers

# Xem trạng thái replica của Deployment
kubectl get deployment <deployment-name> -n <namespace>

# Xem trạng thái Pod
kubectl get pods -n <namespace> -o wide
~~~

kubectl top yêu cầu Metrics Server hoặc một implementation tương thích cung cấp Resource Metrics API. Nếu lệnh không có dữ liệu, kiểm tra APIService, Metrics Server và kubelet resource metrics; đừng kết luận rằng workload không dùng tài nguyên.

### Metric hỗ trợ autoscaling nhưng không thay thế chẩn đoán

HPA có thể dựa trên resource metrics như CPU/memory hoặc custom/external metrics thông qua các API tương ứng. Metric cần được cấu hình đúng với target, requests và adapter. Một HPA scale lên khi CPU cao không giải thích nguyên nhân CPU cao; trace và log vẫn cần thiết để xác định request hoặc tác vụ nào tạo tải.

Với queue worker, queue depth và age of oldest message có thể phản ánh backlog tốt hơn CPU. Với API, request rate và latency có thể là tín hiệu bổ sung. Khi chọn metric autoscaling, cần kiểm tra độ trễ thu thập, cửa sổ tổng hợp, khả năng scale ổn định và thời gian Pod mới trở nên Ready.

## 5. Traces: theo dõi một request qua nhiều thành phần

Distributed trace mô tả đường đi của một request hoặc operation qua các service. Trace gồm nhiều span; mỗi span đại diện cho một công việc có thời điểm bắt đầu, thời lượng, tên operation, trạng thái và thuộc tính.

Ví dụ:

~~~text
Trace: GET /products/42
  ingress.handle                 120 ms
    frontend.render              18 ms
    catalog-api.GetProduct        95 ms
      cache.lookup                 3 ms
      database.query              82 ms
~~~

Trace cho thấy phần lớn thời gian nằm ở database query. Nếu chỉ nhìn metric latency của API, ta biết API chậm nhưng chưa biết chậm ở cache, database hay dependency khác.

### Trace ID và Span ID

- **Trace ID:** định danh toàn bộ trace, dùng để liên kết các span thuộc cùng một request/operation.
- **Span ID:** định danh một span cụ thể.
- **Parent Span ID:** liên kết span con với span cha.
- **Attributes:** metadata như service, route template, database system hoặc status code.
- **Events trên span:** mốc chi tiết xảy ra trong khoảng thời gian span.
- **Status:** thể hiện kết quả của span theo quy ước instrumentation.

Một request qua frontend, API và database nên giữ cùng trace context để backend tracing dựng đúng quan hệ. Khi gọi service khác qua HTTP, hệ thống thường truyền trace context bằng W3C Trace Context, phổ biến là header traceparent; tracestate có thể mang thông tin vendor bổ sung.

Với message queue hoặc background job, trace context cần được truyền qua message metadata/headers nếu muốn nối trace từ request tạo message tới worker xử lý. Không nên giả định context HTTP tự xuất hiện trong một process khác hoặc trong lần chạy CronJob sau đó.

### Span không phải log

Span ghi lại cấu trúc và thời gian của một operation. Log thường ghi các thông điệp chi tiết tại thời điểm xảy ra. Một span có thể chứa event hoặc link tới log, nhưng không nên nhồi mọi log vào attributes của span. Dữ liệu lớn, nhạy cảm hoặc có cardinality cao không phù hợp với span attributes.

## 6. Instrumentation và OpenTelemetry

OpenTelemetry (OTel) là bộ tiêu chuẩn và công cụ mã nguồn mở để tạo, thu thập, xử lý và xuất traces, metrics và logs. OTel không phải backend lưu trữ hay dashboard; dữ liệu thường được gửi tới một hoặc nhiều backend quan sát.

Các thành phần thường gặp:

| Thành phần | Vai trò |
|---|---|
| API/SDK | Ứng dụng tạo telemetry và quản lý context |
| Auto-instrumentation | Tự động tạo telemetry cho framework/thư viện được hỗ trợ |
| Collector receiver | Nhận telemetry qua OTLP hoặc giao thức khác |
| Collector processor | Batch, filter, enrich, redact hoặc sample theo cấu hình |
| Collector exporter | Gửi telemetry tới backend đích |
| Backend | Lưu trữ, truy vấn, dashboard, alert và trace visualization |

Luồng tổng quát:

~~~mermaid
flowchart LR
    A[Application instrumentation] -->|OTLP| C[OpenTelemetry Collector]
    N[Node and Kubernetes telemetry] --> C
    C --> P[Processors: batch, filter, redact]
    P --> L[Logs backend]
    P --> M[Metrics backend]
    P --> T[Trace backend]
    L --> D[Dashboards and alerting]
    M --> D
    T --> D
~~~

Collector có thể chạy dưới dạng Deployment, DaemonSet hoặc sidecar tùy kiến trúc:

- DaemonSet thu thập telemetry hoặc log gần node, thuận tiện để bổ sung metadata node.
- Deployment tạo gateway tập trung để xử lý, định tuyến và quản lý exporter.
- Sidecar đặt collector gần ứng dụng nhưng tăng số container và tài nguyên trên mỗi Pod.

Không cần dùng tất cả mô hình cùng lúc. Chọn theo lưu lượng telemetry, yêu cầu mạng, khả năng scale và cách quản trị.

### Ví dụ cấu hình ứng dụng gửi OTLP

Một ứng dụng đã được instrument bằng OTel SDK có thể nhận endpoint exporter qua biến môi trường:

~~~yaml
env:
  - name: OTEL_SERVICE_NAME
    value: catalog-api
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://otel-collector.observability.svc:4317
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: grpc
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: deployment.environment=production,service.version=2.4.1
~~~

Đây là phần cấu hình container minh họa; cần ghép vào Pod template thực tế và bảo đảm service otel-collector cùng port OTLP gRPC 4317 tồn tại. Tên service, port và protocol phải khớp với Collector receiver. Nếu dùng OTLP/HTTP, endpoint và port thường khác.

Chỉ đặt các biến môi trường không tự instrument ứng dụng. Ứng dụng phải có SDK, agent hoặc auto-instrumentation tương thích. Cần kiểm tra log exporter và Collector để xác nhận telemetry thực sự được nhận.

## 7. Tương quan log, metric và trace

Ba tín hiệu ứng dụng có giá trị hơn khi liên kết được với nhau:

- Log ghi trace_id và span_id để mở trace từ một lỗi cụ thể.
- Trace có service name, version, namespace và deployment metadata để tìm log liên quan.
- Metric histogram có thể dùng exemplars để trỏ tới một trace đại diện cho một quan sát trong bucket, nếu pipeline và backend hỗ trợ.

Ví dụ luồng điều tra:

1. Dashboard cho thấy p95 latency của catalog-api tăng.
2. Metric lọc theo route cho thấy /products/{id} bị ảnh hưởng.
3. Một exemplar hoặc truy vấn trace tìm được trace chậm.
4. Trace cho thấy span database.query mất 2,4 giây.
5. Log theo trace ID cho thấy database trả lock timeout.
6. Kubernetes Events của database Pod cho thấy node vừa bị áp lực memory hoặc Pod mới đang rollout.

Không phải mọi request đều có trace được lưu vì hệ thống có thể sampling. Khi không tìm thấy trace, tiếp tục dùng metrics, logs và Events; đừng coi việc thiếu trace là bằng chứng request không xảy ra.

## 8. Kubernetes Events: tín hiệu từ bộ máy điều phối

Kubernetes Event là object API mô tả một sự kiện liên quan tới object khác, thường chứa:

- Object được nhắc tới (regarding/involved object), như Pod, Node, Job hoặc Deployment.
- Loại sự kiện, thường là Normal hoặc Warning.
- Reason và message giải thích ngắn gọn.
- Reporting controller/component.
- Thời điểm và thông tin tổng hợp số lần xuất hiện trong một số trường hợp.

Ví dụ:

| Reason | Object thường gặp | Ý nghĩa |
|---|---|---|
| Scheduled | Pod | Scheduler đã gán Pod vào node |
| FailedScheduling | Pod | Không tìm được node phù hợp hoặc bị ràng buộc tài nguyên |
| Pulling / Pulled | Pod | Kubelet đang kéo hoặc đã kéo image |
| FailedMount | Pod | Không mount được volume hoặc Secret/ConfigMap |
| BackOff | Pod | Container restart thất bại và kubelet tăng thời gian chờ |
| Unhealthy | Pod | Readiness/liveness/startup probe thất bại |
| ScalingReplicaSet | Deployment | Deployment controller điều chỉnh ReplicaSet |
| SuccessfulCreate | Job/CronJob | Controller tạo resource thành công |
| BackoffLimitExceeded / DeadlineExceeded | Job | Job vượt giới hạn retry hoặc thời gian hoạt động; đồng thời cập nhật condition Failed |

Events hữu ích để hiểu controller đã quan sát điều gì, nhưng chúng không phải audit log đầy đủ. Event có thể được gộp/tổng hợp, giới hạn tần suất và giữ trong thời gian ngắn tùy cấu hình cluster. Không dùng Events làm nguồn lưu trữ duy nhất cho điều tra dài hạn hoặc tuân thủ.

### Đọc Events

~~~bash
# Xem Event trong namespace
kubectl get events -n <namespace>

# Sắp xếp theo timestamp gần nhất
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp

# Xem Event toàn cluster
kubectl get events -A

# Xem sự kiện và trạng thái gắn với một Pod
kubectl describe pod <pod-name> -n <namespace>

# Xem điều kiện và sự kiện của node
kubectl describe node <node-name>
~~~

Trường thời gian và cách tổng hợp Event có thể khác theo phiên bản Kubernetes. Với Event API hiện đại, các trường như eventTime, series và reportingController được dùng; một số trường timestamp cũ đã bị deprecated. Khi viết automation, nên dùng API schema của phiên bản cluster thay vì phụ thuộc vào chuỗi message hiển thị.

### Events và audit logs khác nhau

Kubernetes Events mô tả hoạt động hoặc điều kiện của object. Audit log của API server ghi lại request tới Kubernetes API theo audit policy, bao gồm actor, verb, resource và kết quả. Hai loại dữ liệu có mục đích khác nhau:

- Event: Pod không schedule được vì thiếu CPU.
- Audit log: một user hoặc service account đã cập nhật Deployment.

Khi cần điều tra ai thay đổi cấu hình hoặc ai xóa resource, cần audit logs; Event không thay thế được dữ liệu đó.

## 9. Phân biệt Event điều phối với event nghiệp vụ

Từ event còn được dùng trong hệ thống event-driven, message broker và event sourcing. Đây không phải cùng khái niệm với Kubernetes Event.

| Khái niệm | Ví dụ | Mục đích |
|---|---|---|
| Kubernetes Event | FailedMount, BackOff | Thông báo điều phối về Kubernetes object |
| Application event | OrderPaid, CacheWarmupCompleted | Ghi nhận sự kiện nghiệp vụ |
| Message/event broker record | Kafka record, queue message | Truyền dữ liệu giữa producer và consumer |
| Audit event | User changed deployment replica count | Ghi lại hành động và actor phục vụ kiểm toán |

Một ứng dụng có thể ghi application event vào log hoặc phát message lên broker. Kubernetes Event không phải nơi lưu event nghiệp vụ và không bảo đảm delivery semantics cho hệ thống message.

## 10. Chẩn đoán theo tín hiệu: Pod Pending

Pod Pending có nghĩa Pod chưa đi vào trạng thái Running; nguyên nhân có thể nằm ở scheduling, volume, image preparation hoặc dependency của node.

Quy trình:

1. Dùng kubectl get pod -o wide để xem Pod đã được gán node chưa.
2. Dùng kubectl describe pod để đọc Events, đặc biệt FailedScheduling, FailedMount hoặc lỗi admission.
3. Xem metrics node để kiểm tra CPU, memory, disk pressure và số lượng Pod.
4. Nếu Pod chưa chạy container, container logs có thể chưa tồn tại; hãy dựa vào Events và trạng thái object.
5. Kiểm tra PVC, StorageClass, topology và access mode nếu Pod chờ volume.

| Tín hiệu | Điều cần tìm |
|---|---|
| Events | FailedScheduling, Insufficient cpu/memory, untolerated taint, FailedMount |
| Metrics | Allocatable và requested resources, node pressure, số Pod |
| Logs | Scheduler/controller logs nếu có quyền truy cập control plane |
| Traces | Thường chưa có trace ứng dụng vì container chưa xử lý request |

Ví dụ:

~~~bash
kubectl get pod <pod-name> -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl describe node <node-name>
kubectl get pvc -n <namespace>
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
~~~

## 11. Chẩn đoán CrashLoopBackOff hoặc container restart

CrashLoopBackOff là trạng thái chờ với backoff sau khi container liên tục kết thúc và được thử khởi chạy lại. Nó mô tả hành vi retry của kubelet, không phải nguyên nhân gốc.

Kết hợp:

- Events để xem BackOff, Unhealthy hoặc lỗi mount; xem Pod container status/lastState để xác định OOMKilled.
- Pod status để xem restart count, lastState và exit code.
- kubectl logs --previous để đọc log của lần chạy trước nếu runtime còn giữ.
- Metrics để xác định memory/CPU tăng bất thường hoặc node pressure.
- Trace để tìm request gây lỗi nếu process còn đủ thời gian xử lý request và telemetry được xuất.

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> -c <container-name> --previous
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl top pod <pod-name> -n <namespace> --containers
~~~

Nếu container bị OOMKilled, log có thể thiếu phần cuối vì process bị kết thúc đột ngột. Hãy đối chiếu lastState, memory limit, memory metrics và node pressure. Nếu lỗi xảy ra trước khi ứng dụng khởi động, Events và container termination state thường hữu ích hơn trace.

## 12. Chẩn đoán request chậm hoặc lỗi trong nhiều service

Với sự cố latency, bắt đầu từ metric để xác định phạm vi và thời điểm:

1. Kiểm tra request rate, error rate và p50/p95/p99 latency.
2. Phân nhóm theo service, route template, status class và phiên bản.
3. Chọn trace đại diện để tìm span chậm hoặc lỗi.
4. Truy vấn log theo trace ID/span ID và time range.
5. Kiểm tra Events quanh thời điểm đó để tìm rollout, Pod restart, node pressure hoặc volume issue.
6. Đối chiếu resource metrics và trạng thái replica để xác định có thiếu capacity hay không.

Ví dụ ma trận:

| Quan sát | Metric | Trace | Log | Kubernetes Event |
|---|---|---|---|---|
| API p95 tăng | Duration histogram | Span API hoặc dependency dài | Timeout, retry, error code | Pod mới rollout hoặc probe thất bại |
| Tỷ lệ 500 tăng | Error counter | Span có status error | Stack trace, exception | Container restart hoặc config mount lỗi |
| Queue backlog tăng | Queue depth, oldest age | Producer/consumer processing span | Message retry, poison message | Worker Pod Pending hoặc scale không đủ |
| Database connection pool cạn | Active/waiting connections | Span chờ lấy connection | Pool exhausted | Database Pod restart hoặc node pressure |

Không kết luận nguyên nhân chỉ từ một metric. Ví dụ CPU thấp nhưng latency cao có thể do I/O wait, lock contention, network hoặc chờ dependency; cần trace và log để khoanh vùng.

## 13. Observability cho rollout và self-healing

Trong rollout, các tín hiệu cần được quan sát cùng lúc:

- Deployment desired/updated/available replicas.
- ReplicaSet mới và cũ, Pod Ready condition.
- Event ScalingReplicaSet, Scheduled, Pulling, Unhealthy hoặc BackOff.
- Thời gian startup và readiness của Pod mới.
- Request rate, error rate, latency và resource usage theo phiên bản.
- Trace và log của request lỗi sau khi phiên bản mới nhận traffic.

Một rollout có thể báo tiến triển nhưng vẫn có regression nghiệp vụ. Readiness chỉ phản ánh tiêu chí do ứng dụng định nghĩa; nếu health endpoint không kiểm tra đúng điều kiện phục vụ, Pod có thể Ready trong khi request thật lỗi.

Khi self-healing thay Pod, Pod UID và địa chỉ IP có thể thay đổi. Không dùng Pod IP làm định danh ổn định trong dashboard hoặc log correlation. Dùng service name, workload name, namespace, version và Pod UID như metadata bổ sung.

## 14. Observability cho autoscaling và capacity

Khi HPA scale workload, cần quan sát:

- Desired replicas so với current/available replicas.
- Metric đang điều khiển autoscaling và giá trị target.
- Thời gian từ khi metric tăng tới khi HPA cập nhật scale.
- Thời gian scheduler tìm node và Pod mới được Ready.
- CPU/memory requests và limits, node allocatable, pending Pods.
- Queue depth hoặc request backlog nếu workload dùng custom metric.

Metrics Server cung cấp resource usage gần hiện tại cho HPA resource metrics; HPA custom/external metrics cần API adapter phù hợp. Nếu metric không có, stale hoặc label không khớp, HPA có thể không tính được desired replicas như mong đợi.

Autoscaling cũng có độ trễ. Một Pod mới phải được schedule, kéo image, mount volume, khởi động và đạt readiness trước khi đóng góp capacity. Với workload warmup lâu, hãy theo dõi thời gian từ scale decision đến Pod Available.

## 15. Chọn sampling và retention phù hợp

Telemetry có chi phí lưu trữ, truyền tải và truy vấn. Cần quyết định mức chi tiết theo mục tiêu:

| Tín hiệu | Chính sách thường cân nhắc |
|---|---|
| Metrics | Lưu time series ở độ phân giải phù hợp; downsample hoặc retention theo nhu cầu trend/SLO |
| Logs | Giữ ERROR/security/audit theo yêu cầu; sampling hoặc giảm verbosity cho log lặp |
| Traces | Head/tail sampling để giữ trace quan trọng và giới hạn volume |
| Kubernetes Events | Thu thập tập trung nếu cần điều tra dài hơn retention mặc định |
| Audit logs | Retention, quyền truy cập và bảo vệ theo yêu cầu quản trị/kiểm toán |

Head sampling quyết định lấy trace ở đầu luồng dựa trên tỷ lệ hoặc thuộc tính ban đầu; nó tiết kiệm tài nguyên nhưng có thể bỏ qua lỗi hiếm. Tail sampling quyết định sau khi đã quan sát trace, có thể ưu tiên giữ trace lỗi hoặc chậm nhưng cần Collector giữ state và đủ tài nguyên.

Sampling làm giảm số trace được lưu. Nếu cần kiểm toán hoặc bảo đảm ghi nhận mọi thao tác, không dùng sampled traces thay thế audit logs.

### Bảo vệ dữ liệu telemetry

Log và trace có thể chứa URL, user identifiers, query parameters hoặc thuộc tính nhạy cảm. Cần:

- Redact hoặc bỏ dữ liệu nhạy cảm trước khi export.
- Không ghi token, mật khẩu hoặc nội dung request không cần thiết.
- Giới hạn quyền truy cập backend theo team/namespace/môi trường.
- Mã hóa kết nối tới Collector và backend khi phù hợp.
- Đặt retention theo mục đích và chính sách dữ liệu.
- Kiểm soát labels/attributes có cardinality cao.

## 16. Alerting và SLI/SLO

Metric thường là đầu vào chính cho alert vì dễ tổng hợp và đánh giá theo cửa sổ thời gian. Alert tốt nên phản ánh tác động hoặc rủi ro dịch vụ, không chỉ cảnh báo mọi thay đổi tài nguyên.

Ví dụ SLI:

- Availability: tỷ lệ request hợp lệ nhận response thành công.
- Latency: tỷ lệ request hoàn tất dưới ngưỡng thời gian.
- Freshness: tuổi của dữ liệu hoặc lần đồng bộ gần nhất.
- Background completion: tỷ lệ Job hoàn thành trong thời hạn.

SLO là mục tiêu cho SLI trong một cửa sổ thời gian. Ví dụ, 99,9% request trong 30 ngày phải thành công; hoặc 99% báo cáo hàng ngày phải hoàn tất trước 06:00 UTC. Chọn SLO theo kỳ vọng người dùng và yêu cầu nghiệp vụ, không chọn chỉ vì metric dễ đo.

Alert có thể được kích hoạt khi error budget burn rate tăng, p95 latency vượt ngưỡng trong đủ thời gian, queue age tăng kéo dài hoặc Job thất bại liên tiếp. Log, trace và Events hỗ trợ điều tra sau alert; không nên tạo alert riêng cho mọi log ERROR nếu không có phân tích về mức độ ảnh hưởng.

## 17. Một quy trình chẩn đoán thống nhất

Khi nhận báo cáo sự cố, có thể làm theo trình tự:

1. **Xác định phạm vi:** service, namespace, cluster, version và khoảng thời gian bị ảnh hưởng.
2. **Xem metrics:** thời điểm bắt đầu, error rate, latency, saturation và số replica.
3. **Xem Kubernetes Events:** rollout, scheduling, restart, probe, storage hoặc node condition.
4. **Mở trace:** xác định service/span đóng góp vào lỗi hoặc độ trễ.
5. **Tìm logs:** dùng trace ID, Pod, run ID và time range để đọc chi tiết.
6. **Kiểm tra thay đổi gần đây:** image/config revision, policy, scaling, node maintenance.
7. **Xác minh giả thuyết:** kiểm tra một luồng hoặc workload bị ảnh hưởng và so sánh với replica khỏe.
8. **Ghi lại kết quả:** nguyên nhân, thời điểm, phạm vi, biện pháp khắc phục và tín hiệu phát hiện sớm hơn.

~~~mermaid
flowchart TD
    I[Nhận cảnh báo hoặc báo cáo lỗi] --> M[Metrics: xác định phạm vi và thời điểm]
    M --> E[Kubernetes Events: kiểm tra điều phối]
    E --> T[Traces: tìm đoạn xử lý chậm/lỗi]
    T --> L[Logs: đọc chi tiết theo trace/run ID]
    L --> H[Kiểm tra giả thuyết và thay đổi gần đây]
    H --> R[Khắc phục, xác minh và ghi nhận]
~~~

Trình tự này là điểm bắt đầu, không phải đường đi bắt buộc cho mọi sự cố. Với Pod Pending, Events có thể là nơi cần xem đầu tiên; với latency tăng nhưng không có lỗi điều phối, metrics và traces thường đưa tới nguyên nhân nhanh hơn.

## 18. Bộ lệnh quan sát workload Kubernetes

~~~bash
# Tổng quan workload
kubectl get deployments,replicasets,pods -n <namespace> -o wide

# Chi tiết Pod, conditions và Events
kubectl describe pod <pod-name> -n <namespace>

# Events của namespace
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp

# CPU/memory gần hiện tại
kubectl top nodes
kubectl top pods -n <namespace> --containers

# Logs hiện tại và lần chạy trước
kubectl logs <pod-name> -n <namespace> -c <container-name>
kubectl logs <pod-name> -n <namespace> -c <container-name> --previous

# Trạng thái rollout
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>

# HPA và metric mục tiêu
kubectl get hpa -n <namespace>
kubectl describe hpa <hpa-name> -n <namespace>

# PVC và volume
kubectl get pvc -n <namespace>
kubectl describe pvc <claim-name> -n <namespace>
~~~

Các lệnh này cung cấp dữ liệu từ Kubernetes API hoặc Metrics API. Chúng không thay thế hệ thống log, metrics và tracing tập trung. Khi cần xem lịch sử dài hơn, đối chiếu nhiều replica hoặc phân tích theo trace ID, hãy truy vấn backend observability tương ứng.

## 19. Các lỗi quan sát thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ dùng kubectl logs | Mất log khi Pod/node bị dọn; khó so sánh nhiều replica | Thu thập log tập trung và gắn metadata |
| Dùng log để tính mọi metric | Truy vấn tốn kém, kết quả khó ổn định | Instrument metric counter/histogram phù hợp |
| Không truyền trace context | Trace bị tách thành nhiều đoạn độc lập | Propagate W3C trace context qua HTTP và message |
| Metric label chứa request/user ID | Cardinality tăng mạnh và tốn tài nguyên | Dùng label có tập giá trị giới hạn |
| Chỉ xem CPU/memory | Bỏ sót latency do I/O, lock hoặc dependency | Kết hợp RED, USE, trace và log |
| Coi Event là audit log | Không biết đầy đủ actor/API request và lịch sử thay đổi | Bật API audit policy và lưu audit log riêng |
| Coi Metrics Server là kho metrics dài hạn | Không có lịch sử đủ để phân tích xu hướng | Dùng Prometheus hoặc backend time-series |
| Không kiểm tra thời gian đồng bộ | Log, trace và Event khó đối chiếu | Đồng bộ clock và dùng timestamp nhất quán |
| Lưu toàn bộ trace không sampling | Chi phí lưu trữ và truyền tải tăng | Chọn head/tail sampling theo nhu cầu |
| Không gắn version/release metadata | Khó so sánh phiên bản lỗi với phiên bản khỏe | Thêm service.version, deployment và release ID |

## 20. Tự kiểm tra mức độ hiểu

1. Metrics trả lời câu hỏi gì tốt nhất? **Đo mức độ, xu hướng và phân phối định lượng theo thời gian như request rate, error rate, latency và resource usage.**
2. Logs khác traces ở điểm nào? **Log là bản ghi chi tiết tại thời điểm; trace mô tả quan hệ và thời gian của các bước xử lý trong một request/operation.**
3. Kubernetes Event có phải audit log không? **Không. Event mô tả hoạt động/điều kiện của object; audit log ghi request tới API server và actor thực hiện.**
4. Metrics Server có lưu metrics dài hạn không? **Không. Nó cung cấp resource metrics gần hiện tại cho các consumer như kubectl top và HPA.**
5. Vì sao không nên dùng request ID làm metric label? **Mỗi giá trị tạo thêm time series, làm cardinality tăng rất lớn.**
6. Trace ID giúp ích gì khi điều tra? **Liên kết các span và log thuộc cùng request hoặc operation.**
7. Vì sao Pod Pending thường chưa có application trace? **Container chưa chạy hoặc chưa xử lý request, nên cần xem Events, scheduler và resource metrics trước.**
8. Head sampling và tail sampling khác nhau thế nào? **Head sampling quyết định ở đầu trace; tail sampling quyết định sau khi quan sát trace để có thể ưu tiên lỗi hoặc latency cao.**
9. Job Complete có chứng minh tác vụ đáp ứng SLO nghiệp vụ không? **Không. Cần đo thời gian hoàn tất, tính đầy đủ của output và các điều kiện nghiệp vụ đã xác định.**

Quan sát workload Kubernetes cần phối hợp logs, metrics, traces và Events. Metrics cho thấy phạm vi và xu hướng; traces chỉ ra đường đi của request; logs giải thích chi tiết; Events cho biết trạng thái và hành động của bộ máy điều phối. Kết hợp telemetry ứng dụng với metrics tài nguyên, trạng thái object và audit logs giúp người vận hành chẩn đoán scheduling, rollout, self-healing, autoscaling và sự cố dependency có căn cứ, đồng thời xây dựng alert theo trải nghiệm người dùng và mục tiêu dịch vụ.
