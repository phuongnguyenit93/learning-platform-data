# Cân bằng tải với pipeline không trạng thái

OpenTelemetry Collector có thể chạy thành nhiều replica để nhận và chuyển tiếp telemetry song song. Với **pipeline không trạng thái (stateless)**, mỗi Collector replica xử lý độc lập batch dữ liệu nhận được; request tiếp theo hoặc batch tiếp theo có thể đến replica khác mà không làm sai kết quả. Vì vậy, một load balancer thông thường hoặc Kubernetes Service thường đủ để phân phối OTLP traffic giữa các replica.

Điều kiện quan trọng là pipeline không phụ thuộc vào việc nhiều span hoặc metric point liên quan phải được xử lý trên cùng một instance. Nếu có thành phần cần giữ state xuyên nhiều batch, chẳng hạn tail sampling, service graph hoặc chuyển cumulative/delta, cần thiết kế routing có affinity thay vì phân phối ngẫu nhiên.

## 1. Pipeline không trạng thái là gì?

Một pipeline được xem là không trạng thái trong ngữ cảnh scale ngang khi kết quả xử lý một batch không phụ thuộc vào dữ liệu đã được một replica khác nhận trước đó. Mỗi replica có thể xử lý phần dữ liệu của mình mà không cần chia sẻ bộ nhớ ứng dụng với replica khác.

Ví dụ các thao tác thường có thể phân phối độc lập:

- Nhận OTLP và giải mã payload.
- Thêm hoặc chuẩn hóa Resource/record attributes.
- Lọc record theo điều kiện của chính record đó.
- Batch dữ liệu trong bộ nhớ trước khi export.
- Export dữ liệu đến backend.

Một số processor giữ buffer ngắn hạn, queue hoặc batch trong bộ nhớ. Điều đó không tự động biến pipeline thành stateful theo nghĩa cần affinity. Điểm phân biệt là liệu kết quả có cần thông tin của các batch trước hoặc các record liên quan được gửi đến cùng instance hay không.

| Đặc điểm | Stateless pipeline | Stateful pipeline |
| --- | --- | --- |
| Xử lý batch độc lập | Có | Thường không |
| Cần chia sẻ state giữa replica | Không | Có thể cần hoặc cần routing affinity |
| Có thể phân phối round-robin | Thường có | Có rủi ro sai kết quả |
| Ví dụ | memory_limiter, attributes, resource, filter, batch | tail_sampling, service_graph, cumulative-to-delta |
| Mất state khi replica restart | Không mất state nghiệp vụ xuyên batch vì không có state đó | Có thể mất trace đang chờ, baseline hoặc cache |

Danh sách component chỉ mang tính định hướng. Cần kiểm tra hành vi và phiên bản của từng processor/connector; một component có thể có buffer hoặc state nội bộ dù pipeline tổng thể không cần affinity theo trace.

## 2. Vì sao có thể scale ngang?

Giả sử ba Collector replica cùng chạy một cấu hình stateless. Mỗi replica nhận OTLP batch, áp dụng cùng processor và export đến cùng backend. Vì không cần ghép dữ liệu qua các batch, load balancer có thể chọn bất kỳ replica khỏe mạnh nào.

~~~mermaid
flowchart TD
    A[Spring Boot services] --> B[OTLP load balancer]
    B --> C[Collector replica 1]
    B --> D[Collector replica 2]
    B --> E[Collector replica 3]
    C --> F[Backend]
    D --> F
    E --> F
~~~

Lợi ích chính:

- Tăng throughput bằng cách thêm replica.
- Cô lập lỗi của một instance.
- Triển khai nâng cấp theo rolling update.
- Chia tải CPU, memory và network.
- Cho phép scale theo traffic thay vì tăng kích thước một Collector duy nhất.

Scale ngang không tự làm tăng năng lực backend. Nếu exporter phía Collector hoặc backend là bottleneck, thêm receiver replica có thể chỉ chuyển điểm nghẽn xuống tầng sau.

## 3. Kiến trúc stateless phổ biến

Một mô hình đơn giản là ứng dụng gửi OTLP đến một Kubernetes Service hoặc load balancer nội bộ. Service phân phối kết nối đến các Collector Pod.

~~~mermaid
flowchart LR
    A[Java Agent / SDK] --> B[ClusterIP Service]
    B --> C[Collector Pod A]
    B --> D[Collector Pod B]
    B --> E[Collector Pod C]
    C --> F[OTLP backend]
    D --> F
    E --> F
~~~

Mỗi pod chạy cùng cấu hình receiver, processor và exporter. Không cần sticky session theo Trace ID nếu toàn bộ pipeline thật sự không có thành phần cần ghép dữ liệu liên batch.

Mô hình này phù hợp cho pipeline nhận, enrich đơn giản, filter theo record, batch và export. Khi cần tail sampling hoặc service graph, hãy thêm tầng routing phù hợp trước các Collector có state.

## 4. Cấu hình Collector stateless

Ví dụ pipeline traces, metrics và logs với các processor độc lập theo từng batch:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  resource/defaults:
    attributes:
      - key: deployment.environment.name
        value: production
        action: insert
  batch:
    timeout: 5s
    send_batch_size: 8192

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/defaults, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, resource/defaults, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, resource/defaults, batch]
      exporters: [otlp/backend]
~~~

Cấu hình minh họa cùng một pipeline logic trên mỗi replica. Processor resource dùng `insert` để bổ sung environment nếu nguồn chưa có giá trị; nếu tất cả workload đi qua cùng gateway nhưng thuộc nhiều môi trường, cần tách cấu hình hoặc enrich theo metadata đáng tin cậy thay vì gắn một giá trị production cho mọi nguồn.

`insecure: true` chỉ dành cho môi trường thử nghiệm được kiểm soát. Production cần TLS, xác thực và quản lý certificate phù hợp.

## 5. Kubernetes Service phân phối OTLP traffic

Ví dụ Service nội bộ trỏ đến các Collector Pod có label phù hợp:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: otel-collector
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: otel-collector
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
~~~

Deployment có thể chạy nhiều replica:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-collector
  namespace: observability
spec:
  replicas: 3
  selector:
    matchLabels:
      app: otel-collector
  template:
    metadata:
      labels:
        app: otel-collector
    spec:
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:<PINNED_VERSION>
          args: ["--config=/etc/otelcol/config.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
~~~

`<PINNED_VERSION>` là placeholder; thay bằng phiên bản image đã được kiểm thử và ghim cụ thể. Manifest rút gọn này chưa bao gồm ConfigMap, volume, security context, resource requests/limits và probes. Những phần đó cần được bổ sung theo môi trường triển khai.

## 6. Cân bằng tải ở tầng kết nối và vấn đề gRPC

Một load balancer L4 thường phân phối kết nối TCP, không nhất thiết phân phối từng OTLP export request. gRPC thường giữ HTTP/2 connection lâu dài; một JVM có thể gửi nhiều batch qua cùng kết nối và tiếp tục đến cùng Collector Pod trong thời gian dài.

Hệ quả:

- Số kết nối giữa các pod có thể cân bằng nhưng số byte/request không cân bằng.
- Một pod có thể nhận phần lớn traffic từ các JVM có kết nối lâu dài.
- Thêm replica không nhất thiết lập tức chia lại các kết nối hiện hữu.
- Rolling update hoặc pod restart có thể buộc client kết nối lại và tạo phân bố mới.

Khi tải không đều, đo request rate, bytes, CPU, memory và exporter queue theo từng replica. Có thể cân nhắc L7 proxy hỗ trợ gRPC, client-side load balancing hoặc nhiều collector endpoint tùy topology. Không kết luận hệ thống mất cân bằng chỉ từ số lượng connection.

Với OTLP/HTTP, connection reuse cũng có thể khiến một số client tiếp tục dùng cùng backend. Hành vi phụ thuộc load balancer, keep-alive và cách client tạo connection pool.

## 7. Readiness, liveness và graceful shutdown

Load balancer chỉ nên gửi traffic đến Collector sẵn sàng nhận telemetry. Cần phân biệt:

- **Liveness:** tiến trình còn hoạt động hay đã bị treo.
- **Readiness:** instance có thể nhận traffic mới hay không.
- **Graceful shutdown:** ngừng nhận traffic mới, xử lý dữ liệu đang có và đóng exporter trong giới hạn thời gian.

Collector có thể bật health check extension:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
~~~

Kubernetes probe có thể kiểm tra endpoint health check:

~~~yaml
readinessProbe:
  httpGet:
    path: /
    port: 13133
  periodSeconds: 5
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /
    port: 13133
  periodSeconds: 10
  failureThreshold: 3
~~~

Đây là ví dụ khung. Health check extension chủ yếu cho biết trạng thái endpoint/tiến trình theo cấu hình; không nên mặc định nó chứng minh backend cuối cùng đang lưu dữ liệu thành công. Có thể cần thêm monitoring cho exporter failures và queue.

Khi rollout, cấu hình termination grace period đủ để pod rời khỏi Service và flush dữ liệu theo khả năng exporter. Không đặt thời gian chờ dài hơn giới hạn shutdown của nền tảng mà không có lý do.

## 8. Autoscaling theo tải thực tế

Horizontal Pod Autoscaler có thể tăng/giảm số Collector replica theo CPU, memory hoặc custom metrics. CPU đơn lẻ không phải lúc nào cũng phản ánh đúng tải telemetry: exporter có thể nghẽn network, queue có thể tăng trong khi CPU chưa cao.

Các tín hiệu nên xem xét:

- Receiver accepted/refused spans, metric points và log records.
- Exporter send failures, queue size và queue capacity.
- CPU, memory, heap và garbage collection.
- Throughput bytes/request theo từng replica.
- Batch size và export latency.
- Số kết nối gRPC và phân bố traffic.
- Backend ingestion latency và throttling.

Autoscaling cần có headroom và scale-down behavior thận trọng. Nếu giảm replica quá nhanh, các queue trong bộ nhớ của pod bị dừng có thể mất dữ liệu chưa export.

## 9. Backpressure, queue và retry

Stateless không có nghĩa dữ liệu không thể bị mất. Mỗi replica vẫn có queue, batch buffer và exporter riêng. Nếu backend chậm hoặc không sẵn sàng, queue có thể tăng đến giới hạn.

Khi queue đầy:

- Exporter có thể từ chối thêm dữ liệu.
- Batch processor có thể không đẩy batch đi kịp.
- Receiver có thể trả lỗi hoặc từ chối dữ liệu theo tình huống.
- Retry có thể làm tăng áp lực lên Collector và backend.

Cần thiết kế queue, retry, timeout và batch size theo outage budget. Persistent queue chỉ có khi exporter/component và storage extension hỗ trợ; không giả định mọi Collector pipeline đều lưu bền vững.

## 10. Stateless và stateful components cần topology khác nhau

Một pipeline có thể bắt đầu bằng processor stateless nhưng trở thành stateful khi thêm connector hoặc processor cần ghép dữ liệu qua nhiều batch.

| Component/nhóm xử lý | State/affinity cần xem xét |
| --- | --- |
| memory_limiter | Bảo vệ bộ nhớ theo instance; không yêu cầu trace affinity |
| attributes/resource/filter | Thường xử lý độc lập từng record |
| batch | Có buffer theo instance; thường không cần cùng trace đến một replica |
| tail_sampling | Cần thấy các span liên quan của cùng trace trong một state store |
| service_graph connector | Cần ghép span client/server hoặc producer/consumer |
| cumulativetodelta / deltatocumulative | Cần state theo metric stream để tính chênh lệch/tích lũy |
| Stateful cache/aggregation tùy chỉnh | Phụ thuộc key và cách state được quản lý |

Khi pipeline có stateful component, round-robin giữa các replica có thể chia các record liên quan sang nhiều state store độc lập. Kết quả có thể là trace thiếu span, edge service graph không ghép được hoặc metric delta sai.

## 11. Tách tầng stateless và stateful

Một kiến trúc phổ biến là để Collector agent/ingress xử lý các bước stateless, sau đó định tuyến dữ liệu đến gateway pool chứa stateful component.

~~~mermaid
flowchart LR
    A[Java applications] --> B[Stateless Collector tier]
    B --> C[Trace-aware routing]
    C --> D[Stateful gateway 1]
    C --> E[Stateful gateway 2]
    D --> F[Trace / metrics backend]
    E --> F
~~~

Tầng stateless có thể nhận OTLP, enrich metadata, batch và chuyển tiếp. Tầng routing giữ các record cùng key ở cùng downstream instance. Stateful gateway thực hiện tail sampling hoặc service graph.

Không phải hệ thống nào cũng cần hai tầng. Nếu không có stateful component, một pool stateless phía sau Service có thể đơn giản và ít vận hành hơn.

## 12. Routing affinity cho traces khi downstream có state

Nếu downstream cần xử lý toàn bộ trace, các span cùng Trace ID phải đến cùng instance. Một load-balancing exporter trong Collector Contrib có thể định tuyến theo Trace ID đến các gateway.

Ví dụ khung cấu hình:

~~~yaml
exporters:
  loadbalancing/traces:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 1s
        tls:
          insecure: true
    resolver:
      static:
        hostnames:
          - gateway-1.observability.svc.cluster.local:4317
          - gateway-2.observability.svc.cluster.local:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing/traces]
~~~

Exporter này là component của Collector Contrib; cần xác nhận nó có trong distribution đang chạy và cấu hình khớp phiên bản. Cấu hình ví dụ minh họa định tuyến traces theo Trace ID. Production cần TLS và xác thực phù hợp.

Khi danh sách backend thay đổi, resolver cập nhật membership và hashing có thể phân phối lại một phần trace. Nếu membership thay đổi trong lúc trace đang được thu thập, một số span có thể đến instance mới trong khi span trước đó vẫn ở instance cũ. Cần đánh giá hành vi rebalancing và thời gian sống của trace.

## 13. Metrics cần routing theo metric stream khi processor có state

Với cumulative/delta conversion hoặc aggregation cần state, các điểm dữ liệu thuộc cùng metric stream phải đến cùng instance xử lý. Key phù hợp thường dựa trên Resource identity, metric name và attribute set, tùy processor và cách xác định stream.

Không dùng round-robin độc lập cho từng metric point nếu downstream cần giữ baseline hoặc cộng dồn theo stream. Cần chọn routing key có thể giữ affinity cho cùng series, và xác nhận load-balancing component hỗ trợ key đó. Nếu không thể định tuyến chính xác, hãy đặt stateful processing ở một tầng có ownership/partitioning phù hợp.

## 14. Thay đổi replica và consistency

Horizontal scaling thường làm thay đổi membership của pool. Với stateless pipeline, việc thêm/bớt replica chỉ ảnh hưởng phân phối tải; không làm mất state nghiệp vụ xuyên batch.

Với stateful pipeline, thay đổi membership có thể chuyển một số key sang instance khác. Các rủi ro:

- State cũ còn ở replica trước nhưng record mới đến replica mới.
- Tail sampler không còn đủ span để quyết định.
- Service graph không ghép được hai phía request.
- Delta conversion mất baseline và tạo kết quả không đầy đủ.
- Cache chưa hết TTL bị phân mảnh theo topology mới.

Giải pháp có thể gồm drain trước khi scale-down, routing ổn định, TTL phù hợp, consistent hashing và chấp nhận một khoảng warm-up sau khi rebalance. Không giải pháp nào tự động chuyển toàn bộ in-memory state sang replica mới nếu component không hỗ trợ state migration.

## 15. High availability không đồng nghĩa exactly-once

Nhiều Collector replica tăng khả năng tiếp nhận khi một instance lỗi, nhưng không tự bảo đảm mỗi telemetry record được xử lý đúng một lần.

Khi exporter retry hoặc client gửi lại sau timeout, record có thể được nhận lại tùy semantics của tầng truyền. Khi pod restart, batch/queue chỉ nằm trong memory có thể mất. Backend cũng có thể áp dụng deduplication hoặc xử lý idempotency theo cách riêng.

Nên thiết kế theo khả năng at-least-once/best-effort thực tế của pipeline và backend, không giả định exactly-once nếu không có cơ chế đảm bảo rõ ràng. Theo dõi duplicate, dropped data và retry để đánh giá tác động.

## 16. Kiểm thử cân bằng tải

Trước khi triển khai rộng, kiểm thử các tình huống:

1. Gửi traffic đều từ nhiều JVM và xác nhận mỗi replica nhận dữ liệu.
2. Tăng tải đột biến và theo dõi CPU, memory, queue.
3. Dừng một replica và xác nhận Service loại endpoint không khỏe.
4. Rolling update và kiểm tra graceful shutdown.
5. Làm chậm backend để quan sát backpressure và retry.
6. Tăng/giảm replica và đo lại phân bố traffic.
7. Nếu có stateful tier, xác nhận các span cùng Trace ID đi đến cùng instance.
8. Kiểm tra trace/service graph/metric output sau khi scale.
9. Đo dropped/refused telemetry trong thời gian failover.
10. Xác nhận Resource identity không bị trộn giữa service.

Đừng chỉ kiểm tra số request đến từng pod. Cần kiểm tra cả dữ liệu cuối cùng, exporter queue, lỗi gửi và kết quả xử lý stateful nếu có.

## 17. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Một Collector nhận phần lớn traffic | gRPC connection lâu dài hoặc ít client connection | Kiểm tra L4/L7 balancing, client pools và bytes/request |
| Thêm replica nhưng throughput không tăng | Backend hoặc exporter là bottleneck | Theo dõi tầng sau, scale backend hoặc điều chỉnh batch |
| Trace bị thiếu span khi scale out | Span cùng trace bị gửi đến stateful replica khác nhau | Dùng Trace ID affinity trước tail sampling/service graph |
| Delta metric sai sau rebalance | Metric stream chuyển sang instance khác, mất baseline | Route theo stream identity hoặc đặt lại state có kiểm soát |
| Dữ liệu mất khi pod terminate | Queue chỉ ở memory hoặc shutdown không đủ thời gian | Drain, tăng grace period và dùng persistent queue nếu hỗ trợ |
| Pod khỏe nhưng backend không có dữ liệu | Readiness chỉ kiểm tra process, exporter lỗi | Theo dõi exporter failures và end-to-end telemetry |
| Traffic dồn vào một pod | Load balancer phân phối theo connection | Đo connection lifetime và chọn cơ chế balancing phù hợp |
| Service graph tăng unpaired spans | Client/server spans bị chia replica hoặc context thiếu | Trace-aware routing và kiểm tra propagation |
| CPU/memory tăng đột ngột | Batch/queue quá lớn hoặc retry storm | Giới hạn queue, batch và backoff |
| Autoscaler scale xuống làm mất batch | Pod bị dừng khi queue chưa flush | Scale-down stabilization và graceful drain |

## 18. Checklist triển khai

- [ ] Xác định pipeline có cần state xuyên nhiều batch hay không.
- [ ] Chỉ dùng round-robin/load balancing thông thường cho pipeline thực sự stateless.
- [ ] Chạy nhiều Collector replica cùng cấu hình và cùng phiên bản.
- [ ] Dùng Service/LB nội bộ và giới hạn network exposure.
- [ ] Kiểm tra gRPC connection stickiness và phân bố bytes/request.
- [ ] Cấu hình readiness, liveness và graceful shutdown.
- [ ] Đặt CPU/memory requests/limits và theo dõi queue.
- [ ] Scale theo throughput, queue và exporter errors, không chỉ CPU.
- [ ] Thiết kế timeout, retry, batch và persistent queue theo yêu cầu.
- [ ] Tách stateless ingress khỏi stateful gateway khi cần.
- [ ] Route cùng Trace ID đến cùng tail sampler/service graph instance.
- [ ] Route cùng metric stream đến cùng processor khi state cần affinity.
- [ ] Đánh giá rebalancing khi thêm/bớt replica.
- [ ] Kiểm thử failover, rolling update và scale-down.
- [ ] Theo dõi accepted/refused/dropped data và backend ingestion.
- [ ] Không giả định HA đồng nghĩa exactly-once delivery.

Cân bằng tải hiệu quả bắt đầu bằng việc xác định pipeline có state hay không. Với pipeline stateless, các Collector replica có thể xử lý batch độc lập và nhận traffic qua Service hoặc load balancer thông thường. Khi thêm tail sampling, service graph hoặc metric temporality conversion, cần giữ affinity theo Trace ID hoặc metric stream identity để dữ liệu liên quan đến cùng state đến đúng instance. Kết hợp readiness, graceful shutdown, queue monitoring và kiểm thử rebalance giúp mở rộng Collector mà vẫn kiểm soát độ tin cậy của telemetry.

## Tài liệu tham khảo

- [OpenTelemetry Collector deployment patterns](https://opentelemetry.io/docs/collector/deploy/)
- [OpenTelemetry Collector load-balancing exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter)
- [OpenTelemetry Collector components](https://opentelemetry.io/docs/collector/components/)
