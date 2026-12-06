# Định tuyến theo trace ID khi pipeline có trạng thái

Một số processor của OpenTelemetry Collector cần giữ trạng thái giữa nhiều lần nhận telemetry. Ví dụ điển hình là **tail-based sampling**: Collector phải tập hợp các span thuộc cùng một trace, chờ đủ dữ liệu trong một khoảng thời gian rồi mới quyết định giữ hay loại trace đó. Nếu các span của cùng trace bị phân tán đến nhiều Collector instance, mỗi instance chỉ nhìn thấy một phần trace và có thể đưa ra quyết định sai hoặc không nhất quán.

Khi mở rộng Collector theo chiều ngang, cần định tuyến mọi span có cùng `traceID` đến cùng một instance xử lý trạng thái. Mẫu triển khai phổ biến là hai tầng: Collector tầng đầu nhận OTLP và dùng `load_balancing` exporter với `routing_key: traceID`; các Collector tầng sau chạy `tail_sampling` và xuất trace đã được quyết định đến backend.

## 1. Vì sao pipeline có trạng thái cần định tuyến nhất quán?

Pipeline stateless có thể xử lý từng batch độc lập. Nếu một batch được chuyển sang Collector A và batch kế tiếp sang Collector B, kết quả thường vẫn đúng vì mỗi batch không cần dữ liệu trước đó.

Pipeline stateful cần giữ dữ liệu hoặc quyết định giữa nhiều lần nhận. Ví dụ:

- Tail sampling giữ các span theo trace ID cho đến khi hết `decision_wait`.
- Một số processor chuyển đổi metric cần quan sát chuỗi dữ liệu theo cùng stream hoặc cùng resource.
- Các xử lý gom nhóm theo trace cần biết các span nào thuộc cùng một trace.

Với tail sampling, state được lưu trong bộ nhớ của từng Collector process. Hai replica không tự chia sẻ bản đồ trace đang chờ quyết định. Nếu span đầu của trace đến Collector A, còn span tiếp theo đến Collector B, cả hai chỉ có một phần dữ liệu và không thể đánh giá đầy đủ trace.

## 2. Vì sao load balancer round-robin thông thường không đủ?

Giả sử có hai gateway Collector chạy tail sampling phía sau một Kubernetes Service hoặc load balancer round-robin:

```mermaid
flowchart TD
    A[Application spans] --> LB[Round-robin load balancer]
    LB --> C1[Gateway A: tail_sampling]
    LB --> C2[Gateway B: tail_sampling]
    C1 --> D[Trace backend]
    C2 --> D
```

Một request có thể tạo span ở nhiều dịch vụ. Các OTLP export request đến load balancer có thể được phân phối độc lập: span `A1` của trace T đến Gateway A, còn span `B1` của cùng trace T đến Gateway B. Mỗi gateway chỉ giữ một phần trace T trong bộ nhớ.

Hậu quả có thể gồm:

- Policy dựa trên status hoặc latency không nhìn thấy span chứa lỗi/thời gian chậm.
- Cùng một trace có thể bị chia thành nhiều phần và được xử lý riêng.
- Backend nhận trace thiếu span hoặc thiếu quan hệ cha/con.
- Kết quả sampling khó giải thích vì mỗi replica ra quyết định trên một góc nhìn khác nhau.

Sticky session dựa trên kết nối TCP hoặc source IP cũng không phải giải pháp đáng tin cậy. Nhiều request export có thể dùng các kết nối khác nhau, nhiều dịch vụ có địa chỉ nguồn khác nhau, và một trace vẫn có thể đi qua nhiều kết nối.

## 3. Định tuyến theo trace ID bằng load-balancing exporter

`load_balancing` exporter của OpenTelemetry Collector Contrib dùng consistent hashing để chọn downstream Collector theo routing key. Khi đặt:

```yaml
routing_key: traceID
```

exporter tính đích dựa trên Trace ID của span. Các span có cùng Trace ID được gửi đến cùng backend trong cùng một topology resolver. Điều này tạo locality cần thiết cho các xử lý stateful như tail sampling.

Exporter cần biết danh sách downstream Collector thông qua resolver. Các lựa chọn thường dùng gồm:

- `static`: khai báo danh sách hostname/port cố định.
- `dns`: phân giải một hostname thành danh sách địa chỉ, thường dùng với Kubernetes headless Service.
- `k8s`: khám phá endpoint Kubernetes khi component/version đang dùng hỗ trợ resolver này.

Định tuyến theo trace ID không phải round-robin theo batch. Một trace ID cụ thể luôn được hash đến một backend trong cùng cấu hình resolver. Phân phối tổng thể thường cân bằng giữa nhiều trace, nhưng một trace lớn vẫn tập trung vào một Collector vì không thể chia trace đó mà vẫn giữ state cục bộ.

## 4. Kiến trúc hai tầng cho tail sampling

Mô hình triển khai thường dùng:

```mermaid
flowchart TD
    APP[Java / Spring Boot services] --> T1[Collector tier 1: OTLP receiver]
    T1 --> H[load_balancing exporter<br/>routing_key = traceID]
    H --> G1[Gateway 1: tail_sampling]
    H --> G2[Gateway 2: tail_sampling]
    H --> G3[Gateway N: tail_sampling]
    G1 --> BE[Trace backend]
    G2 --> BE
    G3 --> BE
```

Tầng đầu không đưa ra quyết định tail sampling. Nó nhận telemetry từ ứng dụng rồi phân phối spans theo Trace ID đến tầng sau. Mỗi gateway tầng sau giữ state và thực hiện tail sampling cho các trace được định tuyến đến nó.

Các bước:

1. Java/Spring Boot SDK hoặc Java agent gửi OTLP đến endpoint tập trung của Collector tầng đầu.
2. Receiver OTLP của tầng đầu nhận spans.
3. `load_balancing` exporter hash mỗi span theo Trace ID và chọn gateway đích.
4. Tất cả spans có cùng Trace ID được chuyển đến cùng gateway khi danh sách backend và cấu hình hash ổn định.
5. `tail_sampling` trên gateway tập hợp spans, chờ `decision_wait`, đánh giá policies và quyết định giữ/bỏ trace.
6. Các trace được giữ mới đi qua batch processor và exporter đến backend.

Có thể đặt nhiều Collector tầng đầu để mở rộng điểm nhận OTLP. Các instance tầng đầu phải dùng cùng routing key và cùng danh sách downstream theo thứ tự/định danh nhất quán để một Trace ID được ánh xạ giống nhau từ mọi instance.

## 5. Cấu hình Collector tầng đầu

Ví dụ dùng static resolver với hai gateway tail-sampling:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512

exporters:
  load_balancing:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 5s
        tls:
          insecure: true
    resolver:
      static:
        hostnames:
          - tail-sampler-1.observability.svc:4317
          - tail-sampler-2.observability.svc:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter]
      exporters: [load_balancing]
```

Trong ví dụ, `load_balancing` là exporter type hiện hành theo quy ước tên lower_snake_case. Một số release cũ dùng alias `loadbalancing`; alias cũ đã được đánh dấu deprecated trong tài liệu upstream mới, vì vậy nên xác minh tên component của distribution/version đang triển khai.

`protocol.otlp` cấu hình template exporter OTLP mà load-balancing exporter dùng cho từng downstream. Không đặt một `endpoint` cố định ở đây vì load-balancing exporter thay endpoint bằng địa chỉ backend được resolver chọn. `tls.insecure: true` chỉ minh họa cho môi trường thử nghiệm; production cần TLS và xác thực phù hợp.

### Dùng DNS resolver trong Kubernetes

Nếu gateway được triển khai sau headless Service, có thể dùng DNS resolver để lấy danh sách địa chỉ:

```yaml
exporters:
  load_balancing:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 5s
        tls:
          insecure: true
    resolver:
      dns:
        hostname: tail-sampler-headless.observability.svc.cluster.local
        port: 4317
```

DNS resolver định kỳ làm mới danh sách địa chỉ từ hostname. Headless Service cần trả về các endpoint gateway cần thiết; một ClusterIP Service thông thường thường chỉ cung cấp một địa chỉ ảo và không biểu diễn trực tiếp từng replica cho consistent routing. Kiểm tra DNS resolution trong chính network namespace của Collector.

## 6. Cấu hình Collector tầng sau với tail_sampling

Gateway tầng sau nhận spans đã được phân phối theo Trace ID. Tail sampling processor giữ trạng thái trace trong bộ nhớ và đánh giá policy sau khoảng chờ.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048

  tail_sampling:
    decision_wait: 15s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow-traces
        type: latency
        latency:
          threshold_ms: 1000

  batch:
    timeout: 5s

exporters:
  otlp:
    endpoint: traces-backend.observability.svc:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
```

Ví dụ minh họa giữ trace có span lỗi hoặc có latency vượt ngưỡng. Cú pháp policy và các trường cấu hình phải được kiểm tra theo phiên bản tail_sampling processor trong binary. Đặt `tail_sampling` trước `batch` để batch chỉ gom các spans còn lại sau quyết định sampling.

`decision_wait` là thời gian processor chờ thêm spans trước khi ra quyết định. `num_traces` giới hạn số trace state có thể giữ; `expected_new_traces_per_sec` giúp ước lượng tải trace mới. Các con số trong ví dụ không phải cấu hình mặc định cho mọi hệ thống; phải sizing theo tốc độ trace, số span mỗi trace, kích thước attribute và thời gian chờ.

## 7. Không để head sampling loại trace trước Collector

Tail sampling chỉ có thể đánh giá những spans đã được gửi đến Collector. Nếu SDK/Java agent đã loại trace ở đầu nguồn bằng head sampling, Collector không thể khôi phục những spans chưa từng được export.

Với kiến trúc cần tail sampling:

- Cấu hình SDK/agent để ghi và export các trace ứng viên đến Collector.
- Tránh tỷ lệ head sampling thấp trước tầng tail sampling.
- Xác minh parent-based sampling không vô tình loại spans do remote parent có sampled flag false.
- Để tail-sampling gateway thực hiện quyết định giữ/bỏ theo policy cuối.

Ví dụ cấu hình Java agent có thể dùng sampler `always_on` cho giai đoạn đầu:

```bash
OTEL_TRACES_SAMPLER=always_on
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-agent-or-tier1:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

`always_on` có thể làm tăng mạnh lượng telemetry gửi đi vì mọi trace ứng viên được ghi nhận. Cần sizing SDK, agent/Collector tầng đầu, mạng và tail-sampling gateway cho tải đầy đủ. Chỉ bật tail sampling ở Collector mà vẫn để SDK head-sample mạnh sẽ khiến policy tail không nhìn thấy toàn bộ trace.

## 8. Vì sao phải giữ mọi span của trace trên cùng gateway?

Giả sử trace T gồm ba spans:

| Span | Dịch vụ | Thời điểm gửi | Gateway mong muốn |
|---|---|---|---|
| `A` | `checkout-api` | 10:00:00.100 | Gateway 1 |
| `B` | `payment-api` | 10:00:00.250 | Gateway 1 |
| `C` | `inventory-worker` | 10:00:02.000 | Gateway 1 |

Khi cả ba span có cùng Trace ID, `routing_key: traceID` sẽ đưa chúng về cùng backend Collector. Gateway 1 có thể nhìn thấy toàn bộ trace trước khi decision window kết thúc và đánh giá status/latency trên một trace hoàn chỉnh.

Nếu `A` đến Gateway 1, còn `B` và `C` đến Gateway 2, mỗi tail sampler có thể kết luận dựa trên dữ liệu thiếu. Ví dụ Gateway 1 không thấy lỗi của payment; Gateway 2 không thấy request gốc và có thể thiếu thời lượng tổng thể. Cả hai có thể drop trace hoặc xuất những mảnh không nhất quán.

## 9. Chọn decision_wait và dung lượng trace state

`decision_wait` phải đủ dài để các dịch vụ downstream và worker bất đồng bộ có thời gian gửi spans. Nếu quá ngắn, spans đến muộn có thể không được tính vào quyết định ban đầu. Nếu quá dài, processor giữ state lâu hơn, tăng memory footprint và độ trễ trước khi trace được xuất.

Khi sizing:

1. Đo tốc độ trace mới ở giờ cao điểm.
2. Đo phân bố thời gian từ span đầu tiên đến span cuối cùng của trace.
3. Chọn `decision_wait` dựa trên tail latency của thời gian hoàn tất trace và mức trễ telemetry có thể chấp nhận.
4. Ước lượng số trace đồng thời cần giữ, tối thiểu xét tốc độ trace mới nhân với cửa sổ chờ và thêm headroom cho burst.
5. Ước lượng memory theo số trace, số spans/trace và kích thước attributes/events.
6. Theo dõi eviction, drop, queue pressure và memory usage khi chạy tải thật.

Ví dụ nếu hệ thống có khoảng 800 trace mới mỗi giây và `decision_wait` 15 giây, số trace đang chờ có thể xấp xỉ 12.000 trong điều kiện đều; burst, trace dài và spans đến trễ đòi hỏi headroom lớn hơn. Không dùng phép nhân này như sizing cuối cùng nếu chưa đo kích thước state thực tế.

## 10. Topology thay đổi có thể làm đổi tuyến

Consistent hashing giúp các instance tầng đầu có cùng resolver view ánh xạ một trace ID đến cùng gateway. Tuy nhiên, khi danh sách backend thay đổi do scale up/down, deploy hoặc DNS cập nhật, một phần routing keys có thể được ánh xạ sang backend khác.

Rủi ro đặc biệt xuất hiện khi topology thay đổi trong lúc một trace vẫn đang được gửi:

- Span đầu được gửi theo danh sách gateway cũ.
- Backend membership thay đổi.
- Span đến muộn được gửi theo danh sách mới và có thể đến gateway khác.
- Hai gateway có state riêng nên trace bị chia trong khoảng chuyển tiếp.

Giảm rủi ro bằng cách:

- Giữ danh sách backend và cấu hình resolver đồng nhất giữa mọi tier-1 replica.
- Tránh thay đổi membership liên tục trong cửa sổ tail-sampling đang xử lý.
- Dùng rollout/scale có kiểm soát, quan sát DNS propagation và thời gian drain.
- Giữ gateway cũ đủ lâu để xử lý trace đang chờ khi kiến trúc cho phép.
- Kiểm thử tình huống scale và deploy trong khi có trace dài hoặc async.

Nếu danh sách backend thay đổi thường xuyên và cần trace được dispatch nguyên tử trước khi chọn backend, có thể đánh giá `groupbytrace` processor ở tầng phù hợp. Processor này cần giữ trace trong bộ nhớ, tăng latency và phải có trong binary; nó không thay thế việc bảo đảm các spans ban đầu đến được cùng một tầng có khả năng gom nhóm.

## 11. Các trường hợp cần routing key khác

`traceID` phù hợp cho spans và logs có trace context, nhưng không phải routing key chung cho mọi signal.

| Dữ liệu hoặc xử lý | Routing key cần xem xét | Lý do |
|---|---|---|
| Tail sampling traces | `traceID` | Mọi span của trace phải đến cùng tail sampler |
| Logs liên kết trace | `traceID` | Log record có Trace ID có thể đi cùng trace tương ứng |
| Span metrics theo service | `service` | Giữ spans của cùng service trên cùng Collector để aggregation nhất quán |
| Metrics stream | `streamID` hoặc key phù hợp với semantics metric | Giữ các điểm của cùng stream ở một nơi; tuân thủ single-writer principle |
| Metrics theo tên metric | `metric` | Phù hợp một số xử lý cần gom theo metric name |

Load-balancing exporter không hỗ trợ `traceID` làm routing key cho metrics. Không đưa metrics vào pipeline định tuyến `traceID` với kỳ vọng chúng sẽ được chia đúng. Khi xuất metrics từ nhiều Collector, cần đặc biệt chú ý single-writer principle để tránh nhiều writer cập nhật cùng một time series.

## 12. Định tuyến theo trace ID không phải routing processor

Collector có các processor/connector routing để phân loại dữ liệu theo điều kiện hoặc attributes. Chúng giải quyết bài toán khác với load-balancing exporter:

- Routing processor/connector chọn pipeline hoặc đích theo điều kiện dữ liệu.
- `load_balancing` exporter chọn downstream Collector theo routing key và resolver.
- `routing_key: traceID` dùng để duy trì locality của cùng trace trên nhiều gateway instance.

Nếu chỉ cần gửi log theo `severity` hoặc theo `service.name`, routing theo attribute có thể phù hợp. Nếu cần tail sampler nhận toàn bộ spans của một trace, dùng load-balancing exporter theo Trace ID ở tầng trước stateful processor.

## 13. Quan sát exporter và tail-sampling gateway

Không chỉ kiểm tra backend có trace hay không. Cần theo dõi cả tầng định tuyến và tầng giữ state.

Ở tầng đầu:

- Số downstream backends được resolver phát hiện.
- Độ trễ export đến từng backend.
- Lỗi gửi, retry và queue đầy.
- DNS/resolver update và thời điểm thay đổi backend list.
- Tỷ lệ tải giữa các gateway; hashing dựa trên key chứ không đo load thực của backend.

Load-balancing exporter có các internal metrics như `otelcol_loadbalancer_num_backends` và `otelcol_loadbalancer_backend_latency` trong các phiên bản cung cấp chúng. Tên và labels cần kiểm tra theo version.

Ở tầng tail sampling:

- Số trace đang được giữ và số quyết định được đưa ra.
- Số trace bị eviction hoặc drop do capacity/memory.
- Thời gian chờ quyết định và độ trễ export sau sampling.
- Memory usage, queue size, exporter failures và Collector restarts.
- Tỷ lệ trace được giữ theo từng policy.

Nếu một gateway nhận tải cao bất thường, kiểm tra phân bố trace IDs, trace lớn, topology resolver và việc một dịch vụ tạo lượng trace áp đảo. Consistent hashing phân phối các keys, không chia nhỏ một trace lớn ra nhiều gateway.

## 14. Resilience, queue và lỗi gateway

Load-balancing exporter có exporter con cho từng endpoint downstream. Queue, retry và timeout có thể được cấu hình ở exporter tổng thể và ở OTLP exporter con. Cần đọc tài liệu đúng phiên bản vì các mặc định và hỗ trợ persistent queue có thể khác nhau.

Các điểm cần thiết kế:

- Timeout phải đủ cho network và tải nhưng không giữ request quá lâu.
- Retry cần có giới hạn và backoff để không khuếch đại sự cố.
- Sending queue hấp thụ outage ngắn nhưng tiêu tốn memory hoặc disk.
- Khi endpoint downstream biến mất, resolver cần cập nhật backend list; static resolver yêu cầu cập nhật cấu hình thủ công.
- Khi mọi endpoint đều lỗi và retry cạn, telemetry vẫn có thể mất.
- Khi backend được thêm/bớt, consistent hash ring có thể remap một phần trace IDs.

Không giả định load-balancing exporter tự động chuyển dữ liệu sang endpoint khỏe khác trong mọi lỗi. Xác nhận chính sách retry, queue và resolver trong phiên bản đang chạy; kiểm thử khi một gateway dừng đột ngột.

## 15. Bảo mật đường truyền giữa các tầng

Hai tầng Collector thường nằm trong mạng nội bộ, nhưng OTLP giữa các tầng vẫn cần kiểm soát:

- Dùng TLS hoặc mTLS nếu yêu cầu bảo mật của cluster/region cần xác thực hai chiều.
- Chỉ mở cổng OTLP cho các tier hoặc workload được phép.
- Quản lý certificate và rotation theo lifecycle gateway.
- Không dùng `tls.insecure: true` trong production nếu không có quyết định bảo mật rõ ràng.
- Hạn chế debug exporter và verbose logs vì chúng có thể in telemetry nhạy cảm.
- Bảo vệ resolver/DNS/Kubernetes permissions để tránh định tuyến đến endpoint ngoài dự kiến.

## 16. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Một trace xuất hiện thiếu spans | Spans bị chia giữa nhiều tail-sampling gateway | Kiểm tra `routing_key`, first-tier path và resolver view |
| Tail sampler drop trace cần giữ | Span lỗi/slow đến sau decision hoặc bị head-sampled trước đó | Kiểm tra SDK sampler, `decision_wait` và span arrival time |
| Một gateway quá tải | Trace ID phân phối lệch, có trace rất lớn hoặc backend list không đồng nhất | Theo dõi backend latency, memory và resolver membership |
| Cùng trace xuất hiện ở hai gateway | Tier-1 replicas có resolver/config khác nhau hoặc topology đổi giữa trace | So sánh config hash, DNS results và thời điểm scale |
| Load-balancing exporter không khởi động | Thiếu component trong binary hoặc resolver không tìm thấy endpoint | Kiểm tra `otelcol components`, DNS/RBAC và startup logs |
| Gateway downstream không nhận OTLP | Sai port, protocol, TLS hoặc network policy | Kiểm tra receiver OTLP và kết nối từ tier 1 |
| Trace bị mất khi gateway restart | Tail-sampling state nằm trong memory hoặc queue chưa bền vững | Kiểm tra restart, sending queue và khả năng replay |
| Thêm replica làm nhiều trace thiếu span trong thời gian ngắn | Consistent hash remap keys khi backend membership đổi | Kiểm soát rollout/scale và theo dõi trace trong decision window |
| Metrics bị duplicate/out-of-order | Nhiều Collector cùng ghi một metric stream | Thiết kế routing theo service/stream và single-writer |
| Logs không đi cùng trace | Log không có Trace ID hoặc context không được inject | Kiểm tra log correlation và `traceID` availability |

## Checklist triển khai

- [ ] Xác định processor nào cần toàn bộ dữ liệu của cùng trace hoặc stream.
- [ ] Đặt stateful tail sampling ở tầng gateway sau bộ định tuyến trace-aware.
- [ ] Dùng `load_balancing` exporter với `routing_key: traceID` cho traces.
- [ ] Đảm bảo mọi spans của trace đi qua cùng tier-1 routing path.
- [ ] Đồng bộ resolver/backend membership và cấu hình giữa các tier-1 replicas.
- [ ] Chọn static, DNS/headless hoặc Kubernetes resolver phù hợp.
- [ ] Cấu hình SDK/agent để không head-sample mất các trace cần tail sampling.
- [ ] Sizing `decision_wait`, `num_traces`, memory và queue theo tải thực tế.
- [ ] Đặt `tail_sampling` trước `batch` trong pipeline gateway.
- [ ] Có kế hoạch cho topology changes, rollout, drain và late spans.
- [ ] Không dùng `traceID` routing cho metrics; tuân thủ single-writer principle.
- [ ] Theo dõi backend count, backend latency, queue, dropped/evicted traces và export failures.
- [ ] Kiểm thử gateway failure, resolver update, scale up/down và trace dài/async.
- [ ] Bảo vệ OTLP giữa các tầng bằng network policy và TLS phù hợp.

Định tuyến theo trace ID giúp giữ toàn bộ spans của một trace trên cùng Collector instance để tail sampling và các xử lý stateful có đủ dữ liệu. Mẫu hai tầng dùng `load_balancing` exporter ở tầng đầu và `tail_sampling` ở tầng sau giải quyết việc phân phối theo Trace ID, trong khi vẫn cho phép mở rộng gateway. Để vận hành ổn định, cần giữ resolver đồng nhất, tránh head sampling trước Collector, sizing trace state và kiểm soát thay đổi topology cũng như lỗi downstream.

## Tài liệu tham khảo

- [OpenTelemetry Collector: Gateway deployment pattern](https://opentelemetry.io/docs/collector/deploy/gateway/)
- [OpenTelemetry Collector Contrib: Load Balancing Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter)
- [OpenTelemetry Collector: Agent-to-gateway deployment pattern](https://opentelemetry.io/docs/collector/deploy/other/agent-to-gateway/)
- [OpenTelemetry Collector Contrib: Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
