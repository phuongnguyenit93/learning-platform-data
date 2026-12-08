# Giới hạn bộ nhớ khi xử lý trace lớn hoặc tail sampling

## Mục tiêu

Trace phân tán có thể chứa hàng chục hoặc hàng nghìn span, mỗi span lại có attributes, events, links và resource metadata. Khi xử lý trace lớn hoặc dùng tail sampling, Collector phải giữ dữ liệu trong bộ nhớ đủ lâu để ghép các span thuộc cùng trace và đưa ra quyết định giữ hay loại trace. Nếu số trace đồng thời, kích thước span hoặc thời gian chờ tăng vượt dự tính, bộ nhớ có thể tăng nhanh, gây GC liên tục, queue đầy, OOMKilled hoặc mất trace.

Jaeger v2 là backend truy vết phân tán dựa trên OpenTelemetry Collector. Tail sampling thường được thực hiện ở Collector gateway bằng `tail_sampling` processor trước khi trace được chuyển tới Jaeger. Cần phân biệt cơ chế này với head sampling tại SDK: head sampling quyết định sớm khi span được tạo, còn tail sampling đợi dữ liệu của trace tới Collector rồi mới quyết định. Jaeger storage chỉ lưu dữ liệu đã được gửi tới nó; nó không thể khôi phục span đã bị loại ở SDK hoặc ở tail sampler.

Bài học tập trung vào:

- Ước lượng số trace đang hoạt động và bộ nhớ cần thiết cho tail sampling.
- Cân bằng `decision_wait`, `num_traces` và `expected_new_traces_per_sec`.
- Giới hạn memory bằng `memory_limiter`, queue và Kubernetes resource limits.
- Định tuyến toàn bộ span của một Trace ID tới cùng tail sampler.
- Xử lý trace lớn, span có payload nặng và span đến muộn.
- Scale, rollout và restart Collector mà không làm mất trace đang chờ quyết định.
- Theo dõi dấu hiệu memory pressure, sampling drop và queue backlog.

## Tail sampling giữ dữ liệu trong bộ nhớ như thế nào?

Tail sampling cần quan sát các span của một trace trước khi quyết định. Khi span đầu tiên của Trace ID đến, processor tạo trạng thái cho trace đó và giữ các span tiếp theo trong bộ nhớ. Sau khoảng `decision_wait`, processor đánh giá các policy đã cấu hình, sau đó gửi trace được chọn tới exporter hoặc loại trace theo quyết định.

```mermaid
flowchart LR
    A[SDK / Agent] --> B[OTLP Receiver]
    B --> C[Memory Limiter]
    C --> D[Tail Sampling]
    D -->|Được chọn| E[Batch / Exporter]
    D -->|Không được chọn| F[Drop có chủ đích]
    E --> G[Jaeger v2]
    G --> H[(Trace Storage)]
```

Mỗi trace đang chờ quyết định tiêu thụ memory theo số span, kích thước attribute/event, cấu trúc nội bộ và overhead của processor. Ngoài trace buffer, process còn dùng memory cho receiver, exporter queues, batch, caches, runtime, goroutine và network buffers.

Ba tham số tail sampler cần hiểu:

| Tham số | Vai trò | Tác động tới memory |
|---|---|---|
| `decision_wait` | Thời gian chờ thu thập span trước khi ra quyết định | Tăng thời gian chờ làm số trace đồng thời tăng |
| `num_traces` | Sức chứa tối đa theo số trace mà processor quản lý | Tăng capacity cho phép giữ nhiều trace hơn nhưng cần thêm memory |
| `expected_new_traces_per_sec` | Ước lượng tốc độ trace mới để processor chuẩn bị cấu trúc nội bộ | Là tham số sizing/hint, không phải rate limit hay giới hạn cứng |

`num_traces` đếm trace, không đếm span và cũng không giới hạn byte. Hai trace cùng chiếm một slot có thể khác nhau rất lớn về memory nếu một trace có 5 span còn trace kia có 2.000 span và nhiều event. Vì vậy, không thể chọn `num_traces` chỉ dựa trên số trace/giây mà bỏ qua kích thước trace.

## Ước lượng số trace đang hoạt động

Một ước lượng ban đầu cho số trace cần giữ đồng thời là:

```text
active_traces ≈ new_traces_per_second × decision_wait_seconds
```

Đây là ước lượng trung bình. Khi sizing production, dùng tốc độ trace mới ở peak, cộng headroom cho burst, độ lệch phân phối và trace đến muộn. Số trace mới là số Trace ID khác nhau bắt đầu trong một giây, không phải số span/giây.

Ví dụ:

- Peak có 6.000 trace mới mỗi giây.
- `decision_wait` là 8 giây.
- Số trace hoạt động ước lượng: 6.000 × 8 = 48.000 trace.
- Nếu thêm 25% headroom, capacity ban đầu khoảng 60.000 trace.

Con số này chỉ là điểm bắt đầu. Nếu trace thường kéo dài lâu hơn cửa sổ chờ, hoặc có burst đồng thời, cần đo actual active traces và điều chỉnh.

### Ước lượng bộ nhớ

Có thể dùng mô hình gần đúng:

```text
tail_sampling_memory ≈
    active_traces × average_in_memory_bytes_per_trace
    + decision_cache_memory
    + receiver_and_exporter_queues
    + runtime_and_other_overhead
```

Ví dụ minh họa:

- 48.000 trace hoạt động.
- Kích thước trung bình trong bộ nhớ là 20 KiB/trace.
- Phần trace buffer xấp xỉ 960.000 KiB, tức khoảng 938 MiB.
- Chưa tính decision cache, queue, batch, Go runtime, GC headroom và trace lớn bất thường.

Nếu overhead và các buffer khác chiếm thêm một lượng đáng kể, container có thể cần vài GiB. Không dùng phép tính trung bình này làm giới hạn production cuối cùng; hãy đo working set dưới tải đại diện, gồm p95/p99 kích thước trace và burst.

### Đo kích thước trace thực tế

Kích thước trace tăng theo:

- Số span trong trace.
- Số lượng và độ dài attribute values.
- Số span events và event attributes.
- Số links và metadata đi kèm.
- Số resource attributes lặp lại hoặc được giữ trong object graph.
- Kích thước payload trước/sau decode và representation trong processor.

Một trace có ít span nhưng chứa stack trace, SQL statement hoặc payload JSON lớn vẫn có thể chiếm nhiều memory. Không đưa dữ liệu nhạy cảm vào span chỉ để tăng khả năng debug; dùng allowlist attribute và giới hạn độ dài.

## Chọn `decision_wait`

`decision_wait` quyết định tail sampler chờ bao lâu kể từ khi bắt đầu nhận một trace trước khi đánh giá policy. Thời gian dài hơn giúp thu được nhiều span hơn, đặc biệt khi các service có độ trễ hoặc span được gửi không đồng thời. Đổi lại, nhiều trace cùng tồn tại trong bộ nhớ và trace chỉ được chuyển tiếp sau khi hết thời gian chờ.

| `decision_wait` | Lợi ích | Chi phí/rủi ro |
|---|---|---|
| Ngắn | Giảm memory và độ trễ ra quyết định | Có thể quyết định trước khi span lỗi hoặc span cuối đến |
| Trung bình | Cân bằng completeness và memory | Cần đo độ trễ phân phối span thực tế |
| Dài | Có thêm thời gian thu thập span đến muộn | Tăng active traces, memory và latency ingest-to-storage |

Chọn giá trị theo p95/p99 thời gian hoàn thành trace và độ trễ export của các service. Nếu trace thường kéo dài 3 giây nhưng có span gửi trễ tới 7 giây, đặt 2 giây sẽ khiến tail sampler quyết định quá sớm. Ngược lại, đặt 60 giây trong hệ thống có hàng nghìn trace mới mỗi giây có thể làm active trace buffer tăng rất lớn.

`decision_wait` không phải timeout của HTTP request hoặc timeout của storage write. Đây là thời gian processor giữ trace trước khi quyết định sampling.

## Chọn `num_traces` và `expected_new_traces_per_sec`

Ví dụ cấu hình tail sampling:

```yaml
processors:
  tail_sampling:
    decision_wait: 8s
    num_traces: 60000
    expected_new_traces_per_sec: 6000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000
      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
```

Đây là ví dụ cho OpenTelemetry Collector có build chứa `tail_sampling` processor. Các policy minh họa giữ trace lỗi, trace chậm và một tỷ lệ ngẫu nhiên làm baseline; khi có nhiều policy, trace phù hợp một policy có thể được giữ theo semantics kết hợp của processor. Hãy xác minh policy semantics và schema đúng phiên bản đang chạy. Jaeger v2 dựa trên Collector framework, nhưng không nên giả định mọi binary hoặc custom distribution đều đóng gói mọi Contrib processor. Nếu Jaeger image không có `tail_sampling`, chạy một OTel Collector gateway phù hợp phía trước Jaeger và export OTLP tới Jaeger v2.

### `num_traces` là sức chứa, không phải sampling rate

`num_traces` giới hạn số trace được processor quản lý đồng thời. Nếu đặt thấp hơn số trace thực tế trong cửa sổ `decision_wait`, processor có thể không giữ được đầy đủ trạng thái trace; kết quả có thể là sampling decision không đầy đủ hoặc trace bị loại theo hành vi của processor/phiên bản. Không dùng `num_traces` để điều khiển tỷ lệ sampling.

Chọn capacity lớn hơn active trace estimate ở peak với headroom. Sau đó kiểm tra memory usage; nếu memory vượt ngân sách, cần giảm `decision_wait`, giảm payload hoặc phân shard, không chỉ tăng `num_traces`.

### `expected_new_traces_per_sec` là sizing hint

Tham số này mô tả tốc độ trace mới dự kiến để processor chuẩn bị cấu trúc dữ liệu. Nó không giới hạn tốc độ ingest và không thay thế `num_traces`. Đặt quá thấp so với peak có thể khiến processor phải mở rộng cấu trúc nội bộ dưới tải; đặt quá cao có thể dành nhiều memory hơn cần thiết. Dùng số đo trace mới/giây thay vì số span/giây.

## Giữ quyết định nhất quán với late spans

Một trace có thể tiếp tục gửi span sau khi tail sampler đã đưa ra quyết định. `decision_cache` lưu quyết định đã chọn hoặc không chọn để span đến muộn có thể được xử lý nhất quán hơn thay vì bị đánh giá như một trace hoàn toàn mới.

Ví dụ:

```yaml
processors:
  tail_sampling:
    decision_wait: 10s
    num_traces: 80000
    expected_new_traces_per_sec: 7000
    decision_cache:
      sampled_cache_size: 50000
      non_sampled_cache_size: 50000
    policies:
      - name: errors
        type: status_code
        status_code:
          status_codes: [ERROR]
```

Decision cache chỉ lưu quyết định theo Trace ID, không giữ toàn bộ span của trace vô thời hạn. Cache lớn hơn tăng memory. Cache quá nhỏ có thể khiến late spans đến sau khi entry bị loại khỏi cache không còn nhận được quyết định trước đó. Chọn kích thước theo late-span window, trace rate và memory budget.

Không thể khắc phục mọi span đến muộn bằng cách tăng cache. Nếu span đến sau thời gian chờ rất lâu, cần cải thiện propagation, clock synchronization, exporter retry và latency giữa các service.

## Định tuyến mọi span của một trace tới cùng sampler

Tail sampling là xử lý có trạng thái theo Trace ID. Nếu span đầu của một trace đến sampler A nhưng span lỗi đến sampler B, mỗi sampler chỉ thấy một phần trace và có thể đưa ra quyết định khác nhau. Điều này làm trace thiếu span, sampling không đúng policy hoặc tạo dữ liệu không nhất quán.

Với nhiều sampler replica, cần trace-aware routing: mọi span có cùng Trace ID phải được gửi tới cùng instance. Một mô hình phổ biến là OpenTelemetry Collector gateway phía trước dùng load-balancing exporter với `routing_key: traceID`:

```yaml
exporters:
  loadbalancing:
    routing_key: traceID
    protocol:
      otlp:
        tls:
          insecure: true
    resolver:
      dns:
        hostname: tail-sampler-headless.observability.svc.cluster.local
        port: 4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing]
```

Đây là ví dụ cho gateway Collector; cần điều chỉnh resolver, TLS và component version. Tail sampler instances ở đích phải có cùng policy và cấu hình tương thích. `routing_key: traceID` giúp chọn đích theo Trace ID; không dùng `service` hoặc `random` key cho pipeline cần ghép đủ trace.

Nếu dùng Kafka làm buffer, cần bảo đảm partitioning/consumer assignment cũng giữ được affinity theo Trace ID. Chỉ việc dùng Kafka topic không tự đảm bảo tất cả span của một trace tới cùng tail sampler. Xác minh key/partition strategy của producer và cách consumer group phân phối partition.

### Scale sampler và thay đổi membership

Load-balancing exporter thường dùng consistent hashing hoặc cơ chế resolver để phân phối Trace ID tới endpoint. Khi thêm/bớt replica, mapping có thể thay đổi. Trace đang nằm trong bộ nhớ của sampler cũ có thể không còn nhận được các span tiếp theo ở cùng instance nếu routing table thay đổi giữa trace.

Vì vậy:

- Tránh HPA thay đổi số sampler liên tục theo dao động ngắn.
- Dùng rollout có kiểm soát và thời gian drain phù hợp với `decision_wait` cùng late-span window.
- Giữ resolver ổn định; không thay endpoint list quá thường xuyên.
- Theo dõi active traces và pending decisions trước khi terminate Pod.
- Kiểm thử rebalance khi sampler scale up/down.
- Chấp nhận rằng tail-sampler in-memory state không tự được chuyển sang replica mới.

## Memory limiter và backpressure

`memory_limiter` processor giúp Collector từ chối tạm thời dữ liệu khi memory vượt ngưỡng mềm và kích hoạt GC khi cần. Đặt limiter trước `tail_sampling` để kiểm soát memory trước khi processor bắt đầu giữ trace:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 3500
    spike_limit_mib: 500
  tail_sampling:
    decision_wait: 8s
    num_traces: 60000
    expected_new_traces_per_sec: 6000
    policies:
      - name: errors
        type: status_code
        status_code:
          status_codes: [ERROR]
```

Ví dụ đặt hard limit 3.500 MiB và spike allowance 500 MiB; soft limit xấp xỉ 3.000 MiB. Đây chỉ là con số minh họa. Đặt `limit_mib` thấp hơn Kubernetes memory limit để chừa chỗ cho runtime, queues và memory ngoài phạm vi processor đo được.

Khi vượt soft limit, memory limiter trả lỗi retryable về upstream để tạo backpressure; ở hard limit, processor có thể kích hoạt GC và tiếp tục từ chối dữ liệu. Sender/agent cần có retry và buffer đủ để nhận lại batch. Nếu upstream không retry hoặc buffer cũng đầy, trace vẫn có thể bị mất. Memory limiter không phải một kho lưu trữ và không bảo đảm durability.

### Thứ tự processor

Một pipeline tail sampling có thể có cấu trúc:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/jaeger]
```

Memory limiter đứng trước tail sampling để giảm nguy cơ buffer trace làm process vượt memory budget. Batch thường đặt sau tail sampling để gom những trace đã được chọn trước khi export. Không đặt Batch Processor trước tail sampler chỉ để giảm số request nếu điều đó làm tăng thời gian span nằm trong memory hoặc gây khó kiểm soát backpressure. Kiểm tra semantics của pipeline và delivery guarantees theo component/version.

## Giới hạn kích thước trace và span payload

Tail sampling chỉ có thể ra quyết định theo dữ liệu nó nhận. Nếu trace có payload quá lớn, hãy giảm kích thước từ nguồn:

- Chỉ ghi attributes có giá trị cho điều tra.
- Không ghi raw request/response body, SQL parameter, token hoặc secret.
- Giới hạn số event và links trên mỗi span ở SDK nếu có thể.
- Đặt attribute value length limit trong SDK.
- Dùng allowlist/redaction cho header HTTP và database attributes.
- Loại bỏ metadata trùng lặp hoặc không cần thiết ở Collector.
- Tránh gắn object JSON lớn vào một attribute dạng string.

OpenTelemetry SDK Span Limits có thể giới hạn số attributes, events, links và độ dài attribute value. Các giới hạn này nên được đặt ở instrumentation/SDK để không tạo payload lớn ngay từ đầu. Collector transform/filter có thể loại bỏ hoặc làm sạch attribute trước storage, nhưng nếu tail sampling policy cần attribute đó thì phải giữ lại cho tới khi quyết định hoàn tất.

### Thứ tự xử lý attribute

Nếu policy tail sampling dựa trên `http.response.status_code`, `error.type` hoặc một business attribute, đừng xóa attribute đó trước tail sampler. Có thể:

1. Redact secret ngay khi nhận để bảo đảm không giữ dữ liệu nhạy cảm.
2. Giữ các attributes cần cho policy.
3. Đưa ra sampling decision.
4. Xóa hoặc rút gọn các attributes không cần cho truy vấn/storage ở processor sau sampling.

Không dùng transform sau sampling để xóa thông tin mà policy cần trước khi quyết định.

## Head sampling và tail sampling phối hợp

Head sampling quyết định ở SDK khi trace bắt đầu, thường dựa trên parent-based hoặc probabilistic policy. Tail sampling quyết định ở Collector sau khi nhận span trong một cửa sổ thời gian.

| Cơ chế | Thời điểm quyết định | Dữ liệu processor thấy | Tác động memory |
|---|---|---|---|
| Head sampling | Tại SDK/span creation | Chỉ các trace/span được SDK ghi nhận và export | Giảm lượng dữ liệu gửi đi sớm |
| Tail sampling | Sau khi Collector nhận span và chờ `decision_wait` | Các span đã được gửi tới tail sampler | Phải giữ trạng thái trace trong memory |

Nếu SDK head-sample bỏ trace trước khi export, tail sampler không thể khôi phục trace đó. Khi muốn tail sampling có quyền chọn trace lỗi/chậm, cấu hình SDK/agent upstream để gửi đầy đủ trace cần xét, thường dùng sampler phù hợp như always-on hoặc parent-based với sampling ratio 100% trong phạm vi pipeline đó. Điều này tăng ingest bandwidth và memory, nên phải có capacity tương ứng.

Không nhầm Jaeger remote sampling strategy với tail sampling. Remote sampling cung cấp chiến lược sampling cho SDK và thường quyết định trước khi span được gửi; tail sampling là xử lý stateful ở Collector sau khi nhận trace.

## Kubernetes resource limits và scale

Tail sampler là workload memory-intensive. Requests/limits phải dựa trên peak active traces, kích thước trace, caches và queue, không chỉ CPU trung bình.

Ví dụ Deployment cho một tail-sampling gateway:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tail-sampler
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: tail-sampler
  template:
    metadata:
      labels:
        app: tail-sampler
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: otel-collector
          image: otel/opentelemetry-collector-contrib:<pinned-version>
          args: ["--config=/etc/otel/config.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
          resources:
            requests:
              cpu: "1"
              memory: 4Gi
            limits:
              cpu: "2"
              memory: 5Gi
```

Đây là ví dụ cấu trúc; chọn image version đã pin và bảo đảm image có `tail_sampling`, `memory_limiter` cùng exporter cần thiết. Nếu dùng Jaeger v2 binary làm sampler, xác minh build chứa đúng processor. Với nhiều sampler replica, expose chúng qua service/discovery phù hợp với trace-aware routing; không gửi trực tiếp ngẫu nhiên tới ClusterIP mà bỏ qua yêu cầu affinity.

### Tránh OOM trong rolling update

Khi Pod bị terminate, các trace đang chờ trong tail sampler chủ yếu nằm trong memory của process. Restart có thể làm mất trace chưa đến quyết định hoặc chưa export. Persistent queue phía exporter thường chỉ lưu batch sau khi processor đã quyết định; nó không tự persist toàn bộ active trace state bên trong tail sampler.

Để giảm rủi ro:

- Dùng `terminationGracePeriodSeconds` đủ dài cho `decision_wait`, export timeout và drain.
- Ngừng nhận trace mới trước khi dừng sampler nếu kiến trúc cho phép.
- Giữ routing tới sampler cũ ổn định trong giai đoạn drain.
- Chờ active traces giảm hoặc hết decision window trước khi terminate.
- Dùng PodDisruptionBudget và rollout `maxUnavailable` phù hợp.
- Kiểm thử restart/rollout khi đang có trace dài và traffic peak.
- Dùng upstream durable buffer nếu yêu cầu phục hồi cao, đồng thời bảo đảm buffer có trace-aware partitioning.

Không có bảo đảm rằng tăng termination grace period sẽ giữ mọi trace nếu process bị OOM kill hoặc node mất đột ngột. Đối với tail sampling, memory headroom và tránh OOM quan trọng hơn việc chỉ tăng thời gian shutdown.

## Theo dõi memory và tail-sampling health

Giám sát tail sampling cần kết hợp process metrics, processor metrics và end-to-end signal:

| Tín hiệu | Ý nghĩa | Cảnh báo khi |
|---|---|---|
| Process memory/working set | Tổng memory của Collector | Tiến gần soft/hard memory limit |
| GC frequency/pause | Áp lực lên runtime | GC liên tục và latency tăng |
| Active traces | Số trace đang chờ quyết định | Gần `num_traces` capacity |
| Sampled/not-sampled decisions | Kết quả theo policy | Tỷ lệ thay đổi bất thường hoặc trace lỗi bị loại |
| Decision latency | Thời gian từ nhận trace tới quyết định | Tăng vượt `decision_wait` dự kiến |
| Late spans/cache behavior | Span đến sau decision | Late span tăng hoặc cache miss tăng |
| Receiver refused spans | Backpressure từ memory limiter | Tăng kéo dài hoặc sender retry không theo kịp |
| Exporter queue size/capacity | Dữ liệu chờ gửi tới Jaeger | Queue tiến sát capacity |
| OOM/restarts | Process bị kill hoặc restart | Bất kỳ OOMKilled nào ở tail sampler |

Tên metric cụ thể phụ thuộc phiên bản Collector và processor. Kiểm tra telemetry endpoint của đúng binary thay vì copy tên metric từ bản khác. Dùng histogram và counter để phân biệt tăng lưu lượng bình thường với processor đang bị quá tải.

Đặc biệt, theo dõi tỷ lệ trace lỗi có mặt trong Jaeger bằng synthetic trace có chủ đích. Một tail sampler có thể vẫn trả health 200 trong khi active trace capacity đã đầy hoặc policy không còn giữ trace lỗi như mong muốn.

## Quy trình sizing và tuning

1. Đo distinct trace rate trung bình, peak và burst duration.
2. Đo p50/p95/p99 số span trên mỗi trace và kích thước span/trace trong memory.
3. Đo độ trễ span tới sampler và thời gian hoàn thành trace.
4. Chọn `decision_wait` dựa trên p99 span arrival, cộng một khoảng headroom hợp lý.
5. Tính active trace estimate bằng peak trace rate nhân decision window.
6. Đặt `num_traces` cao hơn estimate theo burst headroom, rồi kiểm tra memory thực tế.
7. Đặt `expected_new_traces_per_sec` theo tốc độ trace mới đo được.
8. Đặt decision cache theo tỷ lệ late spans và memory budget.
9. Cấu hình `memory_limiter` trước tail sampler và Kubernetes limit cao hơn hard threshold.
10. Đảm bảo trace-aware routing tới đúng sampler replica.
11. Chạy load test có trace lớn, span đến muộn và lỗi storage.
12. Scale sampler theo active traces/memory/CPU nhưng tránh rebalance quá thường xuyên.
13. Kiểm thử rollout/restart trong lúc active trace buffer đang có dữ liệu.
14. Đối chiếu trace lỗi/chậm kỳ vọng với trace thực tế trong Jaeger.

Chỉ thay đổi một nhóm tham số mỗi lần. Nếu giảm `decision_wait`, kiểm tra completeness; nếu tăng `num_traces`, kiểm tra memory; nếu tăng replicas, kiểm tra partition/routing affinity và storage capacity.

## Chẩn đoán sự cố

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra/xử lý |
|---|---|---|
| Tail sampler OOMKilled | `num_traces`, `decision_wait` hoặc trace payload quá lớn | Giảm active trace window/payload, scale shard và tăng memory có đo lường |
| Active traces chạm `num_traces` | Capacity thấp hơn peak trace rate × decision window | Tính lại peak distinct traces/s và headroom |
| Trace lỗi không xuất hiện | Policy sai, attribute lỗi không tới sampler hoặc SDK head sampling đã loại | Kiểm tra policy, span status/tags và SDK sampler |
| Trace chỉ có một phần span | Các span cùng Trace ID tới nhiều sampler hoặc decision quá sớm | Kiểm tra trace-aware routing và `decision_wait` |
| Late spans bị xử lý không nhất quán | Decision cache nhỏ hoặc span đến quá trễ | Kiểm tra late-span distribution và cache sizing |
| Memory tăng dù trace rate ổn định | Trace lớn hơn dự kiến, queue/cache tăng hoặc memory leak | Đo span count, payload size, cache và exporter queues |
| GC liên tục, throughput giảm | Heap gần giới hạn và quá nhiều active trace | Giảm payload, tune wait/capacity và scale sampler |
| Memory limiter từ chối dữ liệu | Process vượt soft limit | Kiểm tra peak, retry upstream và limiter threshold |
| Tăng replicas nhưng trace vẫn thiếu span | Load balancing không theo Trace ID hoặc rebalance giữa trace | Dùng `routing_key: traceID`, kiểm tra resolver/member changes |
| Rolling update làm mất trace đang chờ | In-memory state của tail sampler bị hủy | Drain trước terminate, giảm disruption và dùng durable upstream buffer |
| Jaeger nhận ít trace hơn dự kiến | Tail policy loại trace hoặc exporter queue/retry lỗi | Đối chiếu sampled decisions, exporter errors và canary traces |
| Query thấy trace nhưng thiếu attributes cần thiết | Transform/filter xóa attribute trước khi sampling hoặc export | Giữ policy attributes tới sau quyết định, kiểm tra pipeline order |

Quy trình khoanh vùng:

1. Xác định trace thiếu span từ SDK head sampling, routing hay tail policy.
2. Kiểm tra memory working set, active traces, `num_traces` và GC.
3. Kiểm tra `decision_wait` so với p99 span arrival.
4. Xác nhận mọi span cùng Trace ID được định tuyến tới cùng sampler.
5. Kiểm tra memory limiter refusals, upstream retry và queue capacity.
6. Kiểm tra late-span decision cache và processor logs.
7. Kiểm tra exporter queue, Jaeger ingest và storage write errors.
8. Đối chiếu canary trace lỗi/chậm với policy dự kiến.

## Thực hành có hướng dẫn

### Bài 1: ước lượng memory cho tail sampling

1. Đo distinct trace rate trong giờ cao điểm.
2. Chọn `decision_wait` dựa trên thời gian hoàn thành trace p99.
3. Tính active traces và chọn `num_traces` có headroom.
4. Đo kích thước trace p95/p99 và ước lượng buffer memory.
5. So sánh với Kubernetes memory limit và đặt memory limiter.

### Bài 2: policy giữ trace lỗi và trace chậm

1. Cấu hình policy status code ERROR và latency threshold.
2. Gửi trace thành công, trace lỗi và trace chậm có kiểm soát.
3. Kiểm tra trace được giữ trong Jaeger theo policy.
4. Thay đổi `decision_wait` và quan sát late spans.
5. Xác nhận head sampling upstream không loại trace trước tail sampler.

### Bài 3: kiểm tra trace affinity

1. Chạy hai tail sampler replica.
2. Đặt load-balancing exporter với `routing_key: traceID` ở gateway.
3. Gửi nhiều span thuộc cùng một Trace ID qua nhiều Collector instances.
4. Kiểm tra tất cả span của trace tới cùng sampler.
5. Scale replica trong staging và quan sát tác động rebalance tới trace đang hoạt động.

### Bài 4: mô phỏng memory pressure và restart

1. Tạo trace lớn với nhiều span/events trong môi trường test.
2. Theo dõi active traces, memory và GC.
3. Giảm `num_traces` hoặc tăng `decision_wait` từng bước để quan sát pressure.
4. Kích hoạt memory limiter và xác nhận upstream nhận backpressure/retry.
5. Thực hiện rolling restart khi có trace đang chờ và ghi nhận giới hạn durability.
6. Điều chỉnh drain và rollout để giảm số trace bị mất.

Không tạo OOM hoặc restart storm trong production để thực hiện bài tập.

## Checklist production

- [ ] Tail sampling được đặt trong Collector gateway có component hỗ trợ đúng phiên bản.
- [ ] SDK head sampling không loại trace cần được đánh giá ở tail sampler.
- [ ] `decision_wait` dựa trên p99 span arrival và trace completion time.
- [ ] `num_traces` được tính theo peak distinct traces/s × decision window và có headroom.
- [ ] `expected_new_traces_per_sec` dựa trên trace rate, không phải span rate.
- [ ] Đã đo p95/p99 kích thước trace và span payload.
- [ ] Decision cache được sizing theo late-span behavior và memory budget.
- [ ] Mọi span cùng Trace ID tới cùng sampler replica.
- [ ] Resolver/load balancing và scale events không phá trace affinity ngoài dự kiến.
- [ ] `memory_limiter` đứng trước `tail_sampling`.
- [ ] Kubernetes memory limit có headroom trên limiter hard threshold.
- [ ] Batch/queue/fetch buffers được tính vào tổng memory budget.
- [ ] Attributes cần cho sampling policy được giữ tới khi quyết định xong.
- [ ] Secret, token và payload nhạy cảm được loại bỏ/redact trước khi lưu trace.
- [ ] Có metrics cho active traces, decisions, memory, GC, refused spans và exporter queues.
- [ ] Có synthetic error/slow traces để kiểm chứng policy.
- [ ] Rolling update có drain strategy và PDB phù hợp.
- [ ] Đã kiểm thử OOM, late spans, rebalance và restart trong staging.

## Nguyên tắc ghi nhớ

Tail sampling giữ các span của trace trong memory cho tới khi hết `decision_wait`; số trace đồng thời xấp xỉ tốc độ trace mới nhân thời gian chờ. `num_traces` là capacity theo trace, không phải byte limit, còn `expected_new_traces_per_sec` là sizing hint. Giữ mọi span cùng Trace ID trên một sampler, đặt `memory_limiter` trước tail sampler và giới hạn payload/queues. Head sampling có thể loại dữ liệu trước khi tail sampler nhìn thấy; restart có thể làm mất active trace state trong memory. Sizing phải dựa trên peak trace rate, kích thước trace p95/p99, late spans và rollout behavior.

## Tài liệu tham khảo

- [OpenTelemetry Collector Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor) — `decision_wait`, `num_traces`, expected trace rate, policies và decision cache.
- [OpenTelemetry Collector Memory Limiter Processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/memorylimiterprocessor) — soft/hard memory limits, spike allowance và backpressure.
- [OpenTelemetry Collector Load Balancing Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter) — routing theo Trace ID để giữ trace affinity.
- [OpenTelemetry Collector Resiliency](https://opentelemetry.io/docs/collector/resiliency/) — queues, retry, backpressure và durability.
- [OpenTelemetry Trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/) — sampling, span limits và SDK behavior.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — component pipelines, receivers, processors và exporters trong Jaeger v2.
- [Jaeger Sampling](https://www.jaegertracing.io/docs/2.23/sampling/) — sampling strategies và phân biệt sampling tại SDK với xử lý phía collector.
