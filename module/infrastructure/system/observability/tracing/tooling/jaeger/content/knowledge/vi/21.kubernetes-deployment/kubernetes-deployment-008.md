# Giới hạn CPU, bộ nhớ và nguy cơ OOM hoặc giới hạn thông lượng

## Mục tiêu

Khi chạy Jaeger v2 trên Kubernetes, resource requests và limits ảnh hưởng trực tiếp tới khả năng nhận OTLP, xử lý span, đọc Kafka, ghi storage và phục vụ truy vấn. Một Pod có thể vẫn `Running` nhưng bị CPU throttling khiến latency tăng; hoặc bị OOMKilled khi bộ nhớ vượt giới hạn cgroup. Cả hai tình huống đều có thể tạo consumer lag, queue backlog, lỗi export và khoảng trống trace.

Jaeger v2 thường được triển khai theo các vai trò Collector, Ingester và Query. Collector nhận trace qua OpenTelemetry/OTLP và chuyển dữ liệu vào pipeline; Ingester đọc Kafka nếu kiến trúc có buffer rồi ghi storage; Query đọc storage và trả kết quả cho UI/API. Mỗi vai trò có profile tài nguyên khác nhau. Gộp nhiều vai trò trong một tiến trình hoặc Pod làm các workload cạnh tranh cùng CPU và memory, vì vậy cần hiểu rõ những component nào đang chạy trong container trước khi đặt limits.

Sau bài học, bạn có thể:

- Phân biệt CPU/memory requests và limits trong Kubernetes.
- Nhận biết CPU throttling, OOMKilled và eviction do node pressure.
- Giải thích các nguồn tiêu thụ bộ nhớ trong Collector, Ingester và Query.
- Đặt resource budgets theo workload và mức tải thực tế.
- Dùng `memory_limiter` đúng vị trí trong OpenTelemetry traces pipeline.
- Điều chỉnh batch, queue và concurrency để tránh tăng memory không kiểm soát.
- Scale Collector/Ingester/Query mà không vượt giới hạn partition hoặc storage.
- Chẩn đoán trace bị mất, lag tăng hoặc Query chậm do thiếu tài nguyên.

## Requests và limits trong Kubernetes

Kubernetes quản lý CPU và memory theo từng container. Một Pod có nhiều container (ví dụ Jaeger cùng sidecar) thì tổng requests/limits của Pod là tổng của các container tương ứng.

| Thuộc tính | CPU | Memory |
|---|---|---|
| `requests` | Mức CPU dùng để scheduler tính toán placement và CPU shares tương đối | Mức memory scheduler dành chỗ trên node |
| `limits` | Mức CPU tối đa theo quota; container có thể bị throttling khi vượt | Giới hạn cứng; vượt mức có thể bị kernel OOM killer kết thúc process |
| Khi thiếu tài nguyên | CPU bị chia sẻ/throttled tùy quota và node load | Container có thể OOMKilled hoặc Pod bị eviction khi node pressure |

CPU request không phải mức CPU tối đa. Nếu container có request `500m` và không có limit, nó có thể dùng hơn nửa core khi node còn CPU. CPU limit `1` giới hạn container ở khoảng một core trung bình theo chu kỳ quota; process không nhất thiết bị dừng mà bị throttled khi chạm quota.

Memory request cũng không phải giới hạn sử dụng. Container có request `1Gi` và limit `2Gi` có thể dùng tới gần 2 GiB trước khi bị OOM kill, nhưng scheduler chỉ tính request khi đặt Pod lên node. Nếu nhiều Pod cùng tăng memory, node có thể chịu áp lực trước khi từng container chạm limit.

### Đơn vị CPU và memory

- `1` CPU tương đương một vCPU/core theo cách Kubernetes biểu diễn.
- `500m` là 500 millicores, tương đương nửa CPU.
- `100m` là một phần mười CPU.
- `Mi` là mebibyte; `Gi` là gibibyte.
- `1Gi` bằng 1024Mi; `1G` là đơn vị thập phân và không đồng nghĩa `1Gi`.

Trong manifest, viết `memory: 1Gi` thay vì `memory: 1G` nếu muốn đơn vị nhị phân rõ ràng. Không đặt giá trị CPU hoặc memory bằng chuỗi không có đơn vị.

## CPU throttling và ảnh hưởng tới throughput

CPU limit được Kubernetes thực thi qua cơ chế quota của Linux cgroups. Khi container dùng hết quota trong một chu kỳ, các thread có thể bị tạm dừng cho tới chu kỳ tiếp theo. Điều này gọi là CPU throttling.

CPU throttling có thể xảy ra dù node còn CPU trống, vì container đã chạm quota riêng. Hệ quả với Jaeger thường là:

- Collector xử lý OTLP chậm hơn, batch processor và exporter queue tăng.
- Kafka producer chậm publish, khiến queue phía Collector đầy và retry tăng.
- Ingester decode/convert span chậm, consumer lag tăng và offset tiến chậm.
- Storage exporter không đủ CPU để encode bulk request hoặc xử lý response.
- Query chậm serialize kết quả, dựng trace tree và trả response lớn.
- Health/readiness probes có thể timeout nếu cấu hình quá chặt so với CPU budget.

Không nên chỉ tăng replica khi CPU throttling do limit quá thấp. Nếu mọi replica đều bị throttled, thêm replica có thể làm tăng tổng demand và gây áp lực lên broker/storage mà không giải quyết giới hạn CPU mỗi Pod.

### Khi nào nên đặt CPU limit?

CPU limit giúp cô lập workload và bảo vệ node trước một container tiêu thụ CPU không giới hạn. Tuy nhiên, limit quá thấp tạo throttling định kỳ và làm latency khó dự đoán. Với workload observability nhạy latency, nhiều tổ chức đặt CPU request rõ ràng và chọn limit đủ headroom hoặc quản lý quota ở cấp node/namespace theo policy của nền tảng.

Không có một mức CPU limit đúng cho mọi vai trò. Collector thường chịu burst OTLP và encode/export; Ingester chịu decode, batch và storage client; Query chịu search, JSON serialization và trace visualization. Đo từng vai trò bằng tải thực tế trước khi chọn request/limit.

## Memory limit, OOMKilled và node pressure

Memory limit là giới hạn cứng ở cấp container. Nếu memory usage vượt khả năng cấp phát trong cgroup, kernel có thể chọn process trong cgroup để OOM kill. Kubernetes sau đó thường hiển thị container termination reason là `OOMKilled` và restart container nếu restart policy cho phép.

OOM không chỉ đến từ Go heap. Bộ nhớ container có thể gồm:

- Heap của process và dữ liệu object đang sống.
- Stack của goroutine/thread.
- Buffer OTLP/gRPC, Kafka fetch và producer.
- Batch processor, exporter queue và dữ liệu đang chờ retry.
- Storage client, bulk request/response và compression buffers.
- Cache, index metadata, mmap và native allocations.
- Sidecar hoặc process khác trong cùng container (nếu image có nhiều process).

### OOMKilled khác eviction

| Tình trạng | Nguyên nhân | Dấu hiệu thường gặp |
|---|---|---|
| Container `OOMKilled` | Container vượt memory cgroup limit hoặc bị kernel OOM kill | `lastState.terminated.reason: OOMKilled`, exit code thường là 137 |
| Pod bị `Evicted` | Node chịu memory/disk/PID pressure và kubelet chọn Pod để evict | Pod phase `Failed`, reason `Evicted`, event mô tả node pressure |
| Process tự thoát | Ứng dụng gọi exit hoặc crash vì lỗi khác | Termination reason có thể là `Error`, log có panic/fatal |
| Liveness probe restart | Probe thất bại liên tục, kubelet restart container | Events có `Liveness probe failed`; không nhất thiết là OOM |

Exit code 137 thường liên quan SIGKILL, nhưng không đủ để kết luận OOM. Hãy kiểm tra termination reason, Pod events, node events và log trước khi container restart. Nếu node pressure gây eviction, tăng container memory limit có thể không giải quyết được; cần xem capacity và requests toàn node.

### QoS class và eviction

Kubernetes gán QoS class cho Pod dựa trên requests/limits của tất cả container:

- **Guaranteed:** mọi container đều có CPU và memory request bằng limit, với các giá trị hợp lệ.
- **Burstable:** có ít nhất một request/limit nhưng không đáp ứng điều kiện Guaranteed.
- **BestEffort:** không khai báo CPU/memory request hoặc limit cho container nào.

Khi node thiếu tài nguyên, QoS class và mức sử dụng so với request ảnh hưởng thứ tự eviction cùng OOM score. BestEffort thường có rủi ro bị evict cao nhất; Burstable có thể bị evict khi dùng vượt request; Guaranteed được bảo vệ tốt hơn nhưng không miễn nhiễm với node-level OOM trong mọi tình huống. Không đặt tất cả workload thành Guaranteed chỉ để đổi thứ tự eviction nếu điều đó làm scheduler không thể đặt Pod hoặc gây lãng phí tài nguyên.

## Những nguồn tiêu thụ bộ nhớ theo vai trò Jaeger

### Collector

Collector nhận nhiều request OTLP đồng thời. Bộ nhớ tăng theo số span đang xử lý, kích thước attributes/events, batch size, exporter queue, retry và network buffers. Nếu có Kafka exporter, producer queue và batch trước Kafka cũng cần memory. Nếu gửi thẳng storage, storage exporter queue và bulk buffers là nguồn tiêu thụ đáng kể.

Khi lưu lượng tăng đột biến, memory có thể tăng nhanh trước khi CPU đạt đỉnh. Batch lớn giảm overhead request nhưng giữ nhiều span hơn trong bộ nhớ và làm tăng thời gian chờ flush. Queue quá lớn có thể biến một outage ngắn thành memory exhaustion nếu không có backpressure.

### Ingester

Ingester đọc record từ Kafka, decode OTLP, chuyển đổi span và ghi storage. Memory phụ thuộc số partition đang consume, fetch size, số record in-flight, queue/batcher của storage exporter và kích thước bulk write.

Khi dùng `wait_for_result` để giữ offset cho tới khi storage ghi xong, số partition đang được consume ảnh hưởng số record có thể đồng thời chờ batcher. Tăng partition có thể tăng concurrency và batcher occupancy; điều này cũng làm tăng memory cần thiết. Tăng Ingester replica không thể vượt số partition của consumer group.

Nếu storage chậm, queue tăng và consumer lag tăng. Khi queue bị giới hạn, backpressure làm receiver chậm lại, đây là hành vi có chủ đích để tránh memory tăng vô hạn. Không tắt giới hạn queue chỉ để làm lag dashboard giảm.

### Query

Query phục vụ tìm trace, đọc Trace ID và các API phụ trợ. Truy vấn time range rộng, limit lớn hoặc trace có rất nhiều span có thể tạo response và object graph lớn trong memory. Nhiều request Search đồng thời cũng tăng heap và CPU.

Query thường không có cùng profile với Collector. Tăng tài nguyên Collector không giải quyết Query OOM; hãy đo và cấu hình độc lập. Giới hạn truy vấn, lookback, response size và concurrency có thể hiệu quả hơn chỉ tăng memory limit.

## Đặt resource requests/limits theo vai trò

Ví dụ dưới đây chỉ minh họa cách khai báo tài nguyên. Các con số không phải sizing mặc định cho mọi Jaeger deployment; hãy thay bằng kết quả đo của cluster.

### Collector Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-collector
  namespace: observability
spec:
  replicas: 3
  selector:
    matchLabels:
      app: jaeger-collector
  template:
    metadata:
      labels:
        app: jaeger-collector
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/config.yaml"]
          resources:
            requests:
              cpu: "500m"
              memory: "768Mi"
            limits:
              cpu: "2"
              memory: "1536Mi"
```

Collector cần đủ CPU cho ingest peak và đủ memory cho in-flight batches/queues. Nếu OTLP traffic có burst lớn, hãy xem xét thêm replica, batch tuning và exporter queue thay vì chỉ tăng memory limit.

### Ingester Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-ingester
  namespace: observability
spec:
  replicas: 3
  selector:
    matchLabels:
      app: jaeger-ingester
  template:
    metadata:
      labels:
        app: jaeger-ingester
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/ingester.yaml"]
          resources:
            requests:
              cpu: "1"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "2Gi"
```

Ingester cần CPU cho decode và storage write, memory cho Kafka fetch và exporter batch. Số replica phải được đối chiếu với partition count và khả năng ghi của storage. Nếu storage là nút thắt, scale Ingester quá mức có thể làm storage bị quá tải hơn.

### Query Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-query
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: jaeger-query
  template:
    metadata:
      labels:
        app: jaeger-query
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/query.yaml"]
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "2Gi"
```

Query sizing phụ thuộc Search concurrency, trace size, storage latency và response payload. Nếu Query bị OOM do truy vấn rộng, giảm `limit`, lookback hoặc concurrency trước khi tăng vô hạn memory.

Các ví dụ Deployment trên minh họa resources block và tách vai trò. Để chạy được, cần bổ sung volume/config mounts, ports, probes, service accounts, security context, labels/selectors và cấu hình Jaeger component tương ứng. Không dùng cùng một config bật tất cả role trong mọi Pod nếu mục tiêu là scale độc lập.

## Dùng memory_limiter trong OpenTelemetry pipeline

`memory_limiter` processor giúp giảm nguy cơ Collector vượt memory budget. Nó theo dõi memory usage của process và từ chối tạm thời dữ liệu khi vượt soft limit; ở hard limit, processor có thể kích hoạt GC và tiếp tục từ chối data cho tới khi memory giảm.

Trong traces pipeline, đặt `memory_limiter` đầu tiên trong danh sách processor để áp dụng backpressure sớm, trước batch và exporter queue:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1200
    spike_limit_mib: 200
  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Ví dụ đặt `limit_mib` thấp hơn memory limit của container để chừa chỗ cho runtime, network buffers và phần memory không được processor quan sát. `spike_limit_mib` là phần headroom cho spike; soft limit hiệu dụng thấp hơn hard limit theo spike allowance. Chọn các giá trị theo memory limit và peak thực tế, không sao chép 1200/200 cho container bất kỳ.

`memory_limiter` không phải thay thế Kubernetes memory limit. Kubernetes vẫn là giới hạn cuối cùng ở cgroup. Processor chỉ tạo backpressure trong pipeline; nếu ứng dụng gửi lại dữ liệu, retry budget và buffer của sender vẫn phải đủ. Nếu queue downstream quá lớn hoặc component không tôn trọng lỗi retryable, memory vẫn có thể tăng.

### Vị trí processor và batching

Đặt memory limiter trước batch processor. Nếu batch processor chạy trước, dữ liệu đã được gom vào batch và chiếm memory trước khi limiter có thể kiểm soát. Với nhiều pipeline, cấu hình limiter cho từng pipeline phù hợp và theo dõi tổng memory process.

Batch processor có các setting:

- `timeout`: thời gian tối đa chờ trước khi gửi batch.
- `send_batch_size`: ngưỡng kích hoạt gửi batch.
- `send_batch_max_size`: giới hạn cứng số item trong batch nếu được đặt.

Tăng batch size có thể cải thiện throughput nhờ giảm số request, nhưng tăng memory và latency. Nếu dùng Jaeger Ingester với Kafka và `wait_for_result`, tuân thủ cấu hình durability của Jaeger; không thêm Batch Processor vào Ingester pipeline nếu nó làm offset được đánh dấu trước khi storage write hoàn tất.

## Queue, concurrency và backpressure

Queue giúp hấp thụ burst nhưng tiêu thụ memory hoặc disk. Cần xác định queue được tính theo số request, số item hay bytes. Với span có kích thước biến động, queue theo bytes thường dễ dự đoán memory hơn queue theo số batch.

Nguyên tắc vận hành:

- Đặt queue capacity đủ cho burst ngắn, không dùng queue để che thiếu throughput kéo dài.
- Ưu tiên persistent queue khi dữ liệu phải sống qua process restart và component hỗ trợ.
- Dùng block/backpressure khi cần bảo toàn dữ liệu và upstream có retry.
- Dùng reject/drop có kiểm soát khi queue đầy nếu yêu cầu latency buộc phải ưu tiên availability; phải theo dõi dropped spans.
- Đặt batch max size theo memory budget và giới hạn bulk của storage.
- Tăng exporter consumers có kiểm soát; quá nhiều concurrent writes có thể làm storage chậm hơn.

Với Kafka Ingester, partition count quyết định số consumer concurrency tối đa của group. Với storage exporter `wait_for_result`, partition count cũng ảnh hưởng số record đồng thời chờ batcher. Tăng partitions và concurrency sẽ tăng memory in-flight; sizing phải xem cả broker, Ingester và storage.

## CPU và memory autoscaling

Horizontal Pod Autoscaler (HPA) thường dùng CPU utilization so với CPU request. Vì vậy, nếu không đặt CPU request, metric utilization có thể không tính được theo cách mong muốn. HPA CPU target cũng không phản ánh trực tiếp Kafka lag, storage latency hoặc Query concurrency.

Chiến lược theo vai trò:

| Vai trò | Tín hiệu scale hữu ích | Giới hạn cần nhớ |
|---|---|---|
| Collector | CPU, OTLP request rate, exporter queue, send failures | Storage/Kafka có thể là nút thắt phía sau |
| Ingester | Kafka consumer lag, records/bytes consumed, storage write latency | Replica hữu ích bị giới hạn bởi partition count |
| Query | CPU, request rate, p95 latency, concurrent searches, memory working set | Storage query capacity và response size cũng giới hạn |

Memory utilization không phải lúc nào cũng là tín hiệu HPA tốt. Process có thể giữ heap đã cấp phát sau khi workload giảm; scale theo memory có thể không scale down. Nếu memory tăng do queue backlog, cần giải quyết throughput hoặc backpressure thay vì chỉ thêm Pod.

Với Kafka Ingester, có thể dùng lag metric/KEDA hoặc custom metrics để scale theo backlog. Đặt max replicas không vượt quá số partition có ý nghĩa, và đảm bảo storage có thể nhận thêm concurrent writes. Với Collector, HPA theo CPU hoặc request rate có thể phù hợp nếu Kafka/storage downstream đủ capacity.

## Readiness, liveness và resource limits

CPU throttling có thể làm probe chậm. Probe timeout quá ngắn có thể khiến Pod liên tục bị restart dù process vẫn hoạt động. Liveness nên phát hiện process bị kẹt; readiness nên phản ánh khả năng nhận traffic theo vai trò. Không nên để liveness probe thất bại chỉ vì storage tạm thời lỗi nếu restart không giúp phục hồi.

Khuyến nghị:

- Dùng `startupProbe` nếu component cần thời gian khởi động hoặc khởi tạo storage connection.
- Đặt `timeoutSeconds` và `failureThreshold` dựa trên latency khi node chịu tải, không chỉ lúc idle.
- Readiness của Collector cần phản ánh component có thể nhận/export theo kiến trúc; cân nhắc ngừng nhận traffic khi downstream không thể xử lý và queue sắp đầy.
- Với Ingester, readiness phải tránh báo healthy khi consumer không tiến offset hoặc backend không thể ghi, nếu readiness signal có thể đo điều đó.
- Tránh liveness probe kiểm tra trực tiếp mọi dependency bên ngoài; outage storage không nhất thiết có nghĩa process Jaeger cần restart.

## Quy trình sizing tài nguyên

1. **Tách vai trò:** xác định Pod chạy Collector, Ingester, Query hay nhiều component trong cùng process.
2. **Tạo baseline:** gửi traffic đại diện với span size và attributes gần production.
3. **Đo CPU:** ghi nhận average, p95, peak và CPU throttled time trong tải thường/peak.
4. **Đo memory:** theo dõi working set, RSS/heap nếu có, peak và queue occupancy.
5. **Đo downstream:** Kafka produce/consume rate, consumer lag, storage write/query latency.
6. **Đặt requests:** dựa trên mức sử dụng ổn định để scheduler đặt Pod trên node phù hợp.
7. **Đặt limits:** chọn CPU limit đủ headroom; memory limit phải vượt peak có dự phòng nhưng không vượt node capacity.
8. **Thêm memory limiter:** đặt dưới container memory limit để xử lý spike trước OOM.
9. **Kiểm thử burst và outage:** quan sát queue growth, backpressure, retry và recovery.
10. **Kiểm tra drain:** xác nhận component có thể xử lý backlog nhanh hơn tốc độ dữ liệu mới.
11. **Thiết lập alerts:** CPU throttling, OOMKilled, memory working set, queue full, Kafka lag và storage errors.
12. **Lặp lại sau thay đổi:** phiên bản Jaeger, instrumentation, span attributes và traffic profile có thể đổi resource usage.

Không sizing theo một lần đo lúc idle. Dùng peak và p95 trong tải đại diện, cộng headroom cho burst, rolling update và node scheduling.

## Chẩn đoán bằng kubectl và metrics

### Kiểm tra trạng thái Pod và termination reason

```bash
kubectl get pods -n observability -o wide
kubectl describe pod jaeger-collector-xxxxx -n observability
kubectl get pod jaeger-collector-xxxxx -n observability \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" reason="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{" restarts="}{.restartCount}{"\n"}{end}'
```

`describe` cho biết events, restart count, requests/limits và trạng thái container. JSONPath giúp kiểm tra termination reason trước đó. Nếu `lastState` rỗng, container chưa có lần termination trước.

### Kiểm tra CPU và memory hiện tại

```bash
kubectl top pods -n observability
kubectl top pod jaeger-collector-xxxxx -n observability --containers
```

`kubectl top` cần Metrics Server và cho số liệu gần hiện tại; nó không thay thế metrics lịch sử. Dùng Prometheus/cAdvisor hoặc nền tảng metrics để xem trend và peak.

Các metric thường hữu ích:

| Metric | Ý nghĩa |
|---|---|
| `container_cpu_usage_seconds_total` | CPU time đã tiêu thụ |
| `container_cpu_cfs_throttled_seconds_total` | Thời gian CPU bị throttled bởi quota |
| `container_cpu_cfs_throttled_periods_total` | Số chu kỳ bị throttled |
| `container_memory_working_set_bytes` | Working set memory của container |
| `container_memory_rss` | Resident memory theo cgroup metric có sẵn |
| `kube_pod_container_status_restarts_total` | Số lần container restart |
| `kube_pod_container_status_last_terminated_reason` | Lý do termination gần nhất khi kube-state-metrics cung cấp |

Metric names có thể khác theo cAdvisor, kubelet và phiên bản monitoring stack. Dùng label namespace, pod, container để lọc đúng workload.

### Phân biệt CPU saturation với throttling

CPU usage thấp hơn limit không loại trừ throttling. Một container có thể dùng hết quota trong một phần chu kỳ rồi bị dừng, khiến average CPU trông thấp. Kiểm tra tỷ lệ chu kỳ bị throttled và thời gian throttled cùng p95 latency.

Nếu CPU usage cao nhưng throttling thấp, process có thể bị giới hạn bởi node contention, lock, I/O hoặc downstream wait. Nếu throttling cao, thử tăng CPU limit hoặc bỏ limit theo policy được phê duyệt, sau đó so sánh latency và throughput.

### Phân biệt OOM với memory leak

Một spike memory ngắn do batch lớn không giống leak tăng đều theo thời gian. So sánh working set, process heap/GC metrics, queue size và request rate. Nếu memory tăng theo queue backlog rồi giảm sau khi drain, có thể là buffering. Nếu memory tăng liên tục dù traffic ổn định và queue không đổi, cần điều tra retained objects, cache hoặc leak.

## Bảng troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Collector OOMKilled khi traffic burst | Batch/queue quá lớn, memory limiter thiếu hoặc container limit thấp | Giảm batch/queue, đặt memory_limiter và tăng headroom có đo lường |
| Collector CPU throttling, OTLP latency tăng | CPU limit thấp hoặc concurrency quá cao | Đo throttled time, tăng CPU budget hoặc scale Collector |
| Kafka producer queue tăng | Collector CPU thiếu, broker chậm hoặc network lỗi | Kiểm tra CPU, producer errors, broker throughput và queue capacity |
| Ingester OOM khi storage chậm | Fetch/in-flight records và exporter batch tích lũy | Giảm batch/fetch/concurrency, đặt queue byte limit và khôi phục storage |
| Ingester lag tăng nhưng CPU thấp | Storage write chậm, partition bị pause hoặc partition assignment lệch | Kiểm tra storage latency, group assignment, topic/partition/offset |
| Thêm Ingester replica không giảm lag | Replica vượt partition count hoặc storage đã bão hòa | So sánh active consumers, partition count và storage capacity |
| Query OOM khi Search rộng | Lookback/limit lớn, trace nhiều span hoặc concurrency cao | Giới hạn query, giảm response size và scale Query có kiểm soát |
| Pod bị Evicted dù container chưa chạm memory limit | Node memory/disk/PID pressure | Kiểm tra node conditions, requests và tổng tải node |
| Pod restart liên tục do probe | CPU throttling hoặc probe timeout quá chặt | Điều chỉnh probe và resource budget; kiểm tra events |
| Queue đầy sau outage storage | Retry kéo dài hơn capacity queue hoặc recovery throughput thấp | Tăng persistent capacity, kiểm tra retry và drain rate |
| Trace bị thiếu sau OOM | Queue memory mất khi process bị kill hoặc exporter chưa xác nhận write | Dùng persistent buffer/Kafka và delivery guarantees phù hợp |

## Thực hành có hướng dẫn

### Bài 1: quan sát CPU throttling

1. Triển khai Collector với CPU request/limit thấp trong môi trường test.
2. Tạo tải OTLP ổn định rồi tăng dần concurrency.
3. Theo dõi CPU usage, throttled periods và export latency.
4. Tăng CPU limit hoặc điều chỉnh request theo policy của cluster.
5. So sánh throughput, p95 latency và throttled time.

### Bài 2: tạo memory pressure có kiểm soát

1. Chạy Collector với memory limit phù hợp và memory_limiter thấp hơn limit.
2. Tạo span có nhiều attributes/events hoặc tăng batch size trong môi trường test.
3. Quan sát memory working set và phản ứng của memory_limiter.
4. Kiểm tra receiver/exporter errors và sender retries.
5. Xác nhận container không bị OOMKilled trong kịch bản limiter hoạt động đúng.

### Bài 3: Ingester lag và storage bottleneck

1. Tạo Kafka topic với partition count đã biết.
2. Chạy Ingester với số replica phù hợp.
3. Giảm tốc độ ghi storage trong môi trường test.
4. Quan sát consumer lag, exporter queue và memory.
5. Thay đổi batch/concurrency từng bước, không thay nhiều biến cùng lúc.
6. Khôi phục storage và đo thời gian drain backlog.

### Bài 4: phân biệt OOMKilled và eviction

1. Trong namespace test, đặt memory limit thấp để tái hiện OOMKilled.
2. Kiểm tra `lastState.terminated.reason` và Pod events.
3. Quan sát riêng một tình huống node pressure/eviction nếu có môi trường lab phù hợp.
4. So sánh reason, events và node conditions.
5. Viết lại cách xác định nguyên nhân trước khi thay resource limit.

**Kết quả mong đợi:** có thể xác định đúng container/role bị giới hạn, phân biệt throttling với OOM/eviction và chọn thay đổi resource, queue hoặc concurrency dựa trên metrics.

## Checklist trước khi triển khai production

- [ ] Collector, Ingester và Query được tách vai trò hoặc đã tính tổng resource khi gộp.
- [ ] CPU/memory requests được khai báo cho mọi container.
- [ ] CPU limits có đủ headroom để tránh throttling kéo dài.
- [ ] Memory limits vượt peak working set có dự phòng phù hợp.
- [ ] `memory_limiter` đặt trước batch processor trong pipeline phù hợp.
- [ ] Memory limiter thấp hơn container limit và được sizing theo spike.
- [ ] Batch size, exporter queue và Kafka fetch được giới hạn theo byte/memory budget.
- [ ] Ingester replica được đối chiếu với Kafka partition count.
- [ ] Storage có capacity cho concurrency và bulk size dự kiến.
- [ ] HPA có CPU requests và tín hiệu scale phản ánh đúng nút thắt.
- [ ] Readiness/liveness/startup probes chịu được tải và startup thực tế.
- [ ] Có cảnh báo CPU throttling, memory working set, OOMKilled, eviction và restarts.
- [ ] Có cảnh báo exporter queue full, Kafka consumer lag và storage write failures.
- [ ] Đã load test burst, storage outage và backlog drain trong staging.
- [ ] Đã xác nhận trace vẫn tìm được sau rollout/restart và không có data loss ngoài chính sách.

## Nguyên tắc ghi nhớ

CPU limit gây throttling khi container chạm quota; memory limit là giới hạn cứng có thể dẫn tới OOMKilled. Requests phục vụ scheduling và ảnh hưởng QoS/eviction, không thay thế limits. Collector tiêu thụ memory ở OTLP buffers, batches và exporter queues; Ingester ở Kafka fetch, in-flight records và storage batches; Query ở search results và trace graphs. Đặt memory_limiter đầu pipeline, giới hạn batch/queue, scale theo đúng tín hiệu và đo CPU throttling cùng memory working set. Phân biệt OOMKilled với node eviction trước khi thay đổi tài nguyên.

## Tài liệu tham khảo

- [Kubernetes Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests, limits, CPU throttling và memory enforcement.
- [Kubernetes Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/) — Guaranteed, Burstable và BestEffort.
- [Kubernetes Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — eviction khi node thiếu memory, disk hoặc PID resources.
- [OpenTelemetry Collector Memory Limiter Processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/memorylimiterprocessor) — soft/hard memory limits và backpressure.
- [OpenTelemetry Collector Batch Processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/batchprocessor) — batch timeout và kích thước batch.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — component pipelines, processors, exporters và storage.
- [Jaeger v2 Kafka Storage](https://www.jaegertracing.io/docs/2.23/storage/kafka/) — Ingester, partitions và storage throughput.
