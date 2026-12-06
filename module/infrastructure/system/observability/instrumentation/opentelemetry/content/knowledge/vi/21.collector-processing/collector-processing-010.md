# Tail sampling và yêu cầu trạng thái theo trace

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích tail-based sampling và lý do cần quan sát nhiều span trước khi quyết định giữ hay loại trace.
- Phân biệt head sampling tại SDK với tail sampling tại OpenTelemetry Collector.
- Xác định các điều kiện về Trace ID, Context propagation và định tuyến để một trace được xử lý nhất quán.
- Cấu hình `tail_sampling` processor với chính sách lỗi, độ trễ, thuộc tính, xác suất và loại trừ trace.
- Ước lượng bộ đệm theo lưu lượng trace, `decision_wait`, số span và kích thước dữ liệu.
- Xử lý span đến muộn, decision cache, overflow và shutdown.
- Thiết kế agent-to-gateway architecture có định tuyến theo Trace ID khi cần scale Collector.
- Theo dõi hiệu quả lấy mẫu và kiểm thử trace completeness trước khi triển khai.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất, đồng thời xuất telemetry qua Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

Trong một request phân tán, trace có thể gồm nhiều span từ API gateway, service nghiệp vụ, database client, message broker và worker bất đồng bộ. Nếu quyết định lấy mẫu ngay khi root span bắt đầu, hệ thống chưa biết request có lỗi, chậm hoặc đi qua dependency bất thường hay không. Tail sampling trì hoãn quyết định đến khi đã thu thập đủ một phần hoặc toàn bộ trace trong khoảng chờ, sau đó áp dụng chính sách dựa trên trạng thái của trace.

Điều này đòi hỏi Collector giữ trạng thái tạm thời theo Trace ID. Tất cả span của cùng một trace phải đến cùng một Collector instance để bộ lấy mẫu có thể ghép chúng và ra quyết định nhất quán. Vì vậy tail sampling là bài toán vừa về chính sách lấy mẫu vừa về bộ nhớ, định tuyến, thời gian chờ và tính đầy đủ của trace.

## 1. Tail sampling là gì?

**Head sampling** quyết định ngay khi trace được bắt đầu hoặc khi span được tạo. Cách này tiết kiệm CPU, bộ nhớ và băng thông vì những span bị loại không cần đi tiếp đến Collector. Tuy nhiên, quyết định sớm thường dựa trên Trace ID hoặc tỷ lệ cố định, chưa biết kết quả cuối cùng của request.

**Tail sampling** đợi span đến Collector, nhóm các span theo Trace ID, giữ chúng trong bộ đệm rồi quyết định dựa trên dữ liệu đã nhận. Ví dụ, hệ thống có thể:

- Giữ 100% trace có span `ERROR`.
- Giữ trace có thời lượng trên 1,5 giây.
- Giữ toàn bộ trace của một thao tác thanh toán quan trọng.
- Loại trace health check.
- Chỉ giữ 5% trace bình thường để kiểm soát chi phí.

```mermaid
flowchart TD
    A[Ứng dụng Java / Spring Boot] --> B[OTLP Receiver]
    B --> C[Nhóm span theo Trace ID]
    C --> D[Giữ trace trong bộ đệm]
    D --> E{Đã đến lúc ra quyết định?}
    E -->|Chưa| D
    E -->|Rồi| F[Đánh giá sampling policies]
    F --> G{Giữ trace?}
    G -->|Có| H[Exporter gửi toàn bộ span đã nhận]
    G -->|Không| I[Loại trace]
```

Tail sampling không tạo lại span đã bị loại trước khi đến Collector. Nó chỉ có thể quyết định trên dữ liệu mà processor thực sự nhận được.

`tail_sampling` là component của OpenTelemetry Collector Contrib/Kubernetes distribution và trạng thái traces hiện được công bố là beta. Nếu dùng Collector distribution tối giản, hãy xác minh binary có processor này trước khi triển khai cấu hình.

## 2. Head sampling và tail sampling trong cùng một hệ thống

### 2.1. Giới hạn của head sampling

Nếu Java SDK hoặc Java Agent chỉ export 10% trace, tail sampler chỉ nhìn thấy phần 10% đó. Một request bị head sampler loại từ đầu sẽ không có span để Collector đánh giá, kể cả khi request đó gặp lỗi nghiêm trọng.

Vì vậy, với các trace cần quyết định bằng tail sampling, các service phát span phải được cấu hình để gửi đủ dữ liệu đến tầng tail sampling. Một cấu hình thường dùng là bật sampling đầy đủ ở SDK/agent và để Collector quyết định giữ hay loại trace sau đó.

Ví dụ biến môi trường cho Java Agent/SDK:

```bash
OTEL_TRACES_SAMPLER=always_on
```

Đây là cấu hình minh họa; xác minh sampler và hành vi parent-context của đúng distribution đang dùng. Nếu một service upstream hoặc gateway khác vẫn head-sample và không export span, trace đến tail sampler sẽ không đầy đủ. Kiểm tra cả W3C `traceparent` và sampled flag khi nhiều hệ thống cùng tham gia trace.

### 2.2. Khi nào dùng head sampling?

Head sampling phù hợp khi cần giảm tải sớm, khi trace không cần được quyết định theo trạng thái cuối cùng hoặc khi chưa thể vận hành một tầng Collector có state. Tail sampling phù hợp khi cần ưu tiên lỗi, request chậm, thao tác quan trọng hoặc chính sách dựa trên toàn bộ trace.

Không nên chạy một tỷ lệ head sampling thấp trước tail sampling rồi kỳ vọng tail sampler giữ được mọi lỗi. Nếu phải kết hợp hai tầng, hãy mô tả rõ tỷ lệ nào đã bị loại ở upstream và chấp nhận rằng tail sampler chỉ có thể ra quyết định trong tập trace còn lại.

## 3. Trạng thái cần được giữ theo Trace ID

Tail sampler cần hai loại trạng thái liên quan nhưng khác nhau.

### 3.1. Trạng thái xử lý trong Collector

Processor giữ các span đang đến trong bộ đệm, nhóm theo Trace ID và chờ cửa sổ quyết định. Trạng thái này gồm dữ liệu span, thời điểm đến, thời điểm bắt đầu/kết thúc quan sát được và kết quả đánh giá policy.

Trace ID là khóa để nhóm span. Processor tail sampling tự nhóm span theo Trace ID, do đó không cần đặt thêm `groupbytrace` chỉ để nhóm dữ liệu cho processor này.

### 3.2. Trạng thái lan truyền giữa các service

Các service cần truyền W3C Trace Context qua request và message boundary:

- `traceparent` mang Trace ID, Parent Span ID và trace flags.
- `tracestate` mang trạng thái bổ sung của các vendor hoặc sampling implementation.
- Mọi span thuộc cùng một trace phải giữ cùng Trace ID; mỗi span có Span ID riêng và quan hệ parent/child phù hợp.

Tail sampler có thể dùng `trace_state` policy để chọn trace theo giá trị trong `tracestate`. Một feature gate riêng của processor còn cho phép đọc/ghi thông tin probability sampling trong `tracestate`; đây là tính năng alpha, tắt mặc định và phụ thuộc phiên bản. Không nhầm `tracestate` propagation với bộ đệm nội bộ: tail sampler vẫn cần giữ span trong Collector ngay cả khi request không mang `tracestate`.

### 3.3. Vì sao Trace ID affinity là bắt buộc?

Giả sử một trace có 8 span nhưng load balancer phân phối 3 span đến Collector A và 5 span đến Collector B. Mỗi Collector chỉ thấy một phần trace, vì vậy:

- Collector A có thể không nhìn thấy span lỗi ở Collector B.
- Collector B có thể không biết root span hoặc các span cha.
- Policy latency có thể tính thời lượng trên một phần dữ liệu.
- Hai Collector có thể ra quyết định khác nhau cho cùng Trace ID.

Để tail sampling chính xác, mọi span của cùng Trace ID phải đến cùng một tail-sampling instance trong suốt vòng đời trace và cửa sổ xử lý.

## 4. Luồng xử lý của tail_sampling processor

Với chiến lược `trace-complete` mặc định, luồng tổng quát là:

1. Receiver nhận span từ OTLP hoặc receiver traces khác.
2. Processor đọc Trace ID và thêm span vào trace đang chờ tương ứng.
3. Bộ định thời theo dõi cửa sổ `decision_wait` của trace.
4. Khi đến thời điểm quyết định, processor đánh giá các sampling policy trên dữ liệu đã tích lũy.
5. Nếu trace được giữ, các span đã nhận được chuyển đến processor/exporter tiếp theo.
6. Nếu trace bị loại, các span trong bộ đệm được bỏ.
7. Trace data được giải phóng; decision cache có thể giữ lại Trace ID và kết quả để xử lý span đến muộn.

Tail sampler là processor có state. Nó giữ dữ liệu trace trong bộ nhớ trong thời gian chờ; đây là lý do cần tính dung lượng và thiết kế routing trước khi bật ở production.

## 5. Các tham số bộ đệm và thời gian quyết định

| Tham số | Ý nghĩa | Cách chọn |
|---|---|---|
| `decision_wait` | Thời gian chờ trước khi đánh giá trace theo timer trong `trace-complete`. | Dựa trên phân phối thời gian hoàn tất trace và độ trễ đến của span. |
| `num_traces` | Số trace đang được giữ trong bộ đệm. | Ước lượng từ trace mới/giây × thời gian chờ, cộng biên cho burst. |
| `expected_new_traces_per_sec` | Tốc độ trace mới dự kiến, giúp cấp phát cấu trúc dữ liệu. | Dùng số liệu thực tế theo giờ cao điểm; đây không phải hard limit. |
| `decision_cache.sampled_cache_size` | Số Trace ID đã được quyết định giữ mà processor ghi nhớ. | Tăng nếu nhiều span đến muộn của trace đã giữ. |
| `decision_cache.non_sampled_cache_size` | Số Trace ID đã bị loại mà processor ghi nhớ. | Tăng nếu cần bỏ nhất quán các span đến muộn của trace đã loại. |
| `maximum_trace_size_bytes` | Giới hạn kích thước một trace theo cấu hình/phiên bản hỗ trợ. | Dùng để bảo vệ trước trace bất thường quá lớn. |
| `decision_wait_after_root_received` | Cơ chế tăng tốc quyết định sau khi nhận root span ở các phiên bản hỗ trợ. | Dùng thận trọng; root span đến không đồng nghĩa mọi child span đã đến. |

Tài liệu processor hiện hành đặt mặc định `decision_wait` là 30 giây và `num_traces` là 50.000. Không nên dựa vào mặc định khi triển khai; cấu hình cần khớp lưu lượng, số span mỗi trace và bộ nhớ được cấp cho Collector.

### 5.1. Ước lượng số trace đang chờ

Ước lượng sơ bộ:

\[
N_{pending} \approx R_{new\ traces} \times T_{wait}
\]

Ví dụ, nếu gateway nhận trung bình 800 trace mới mỗi giây và chờ 20 giây, số trace đang chờ có thể xấp xỉ:

\[
800 \times 20 = 16.000\ trace
\]

Đây chỉ là ước lượng số trace, không phải ước lượng byte. Bộ nhớ thực tế phụ thuộc số span trong mỗi trace, kích thước attributes, events, links và dữ liệu Resource. Cần thêm headroom cho burst, trace dài, span đến muộn và chi phí cấu trúc dữ liệu nội bộ.

### 5.2. Sampling thấp không đồng nghĩa bộ đệm nhỏ

Nếu policy cuối cùng chỉ giữ 5% trace, tail sampler vẫn phải nhận và giữ các trace còn lại trong cửa sổ quyết định để biết trace nào thuộc 5% hoặc có lỗi/latency cao. Vì vậy, bộ nhớ cần thiết dựa trên lưu lượng trace đầu vào, không chỉ số trace được export.

### 5.3. `decision_wait` là một trade-off

Thời gian chờ dài hơn giúp nhận thêm span đến muộn và có thêm dữ liệu để đánh giá latency/status. Đổi lại, số trace đang giữ và độ trễ trước khi export tăng.

Thời gian chờ ngắn giảm bộ nhớ và latency export, nhưng tăng khả năng quyết định trước khi span cuối cùng đến. Hãy đo thời gian hoàn tất trace và độ trễ vận chuyển giữa service, agent, gateway trước khi chọn giá trị.

### 5.4. Overflow và trace quá lớn

Khi bộ đệm đạt `num_traces`, cấu hình `block_on_overflow` quyết định cách xử lý. Theo mặc định hiện hành, processor có thể loại trace cũ nhất để nhường chỗ cho trace mới; nếu bật chặn khi overflow, việc nhận dữ liệu có thể bị trì hoãn. Cả hai lựa chọn đều có ảnh hưởng đến latency và độ đầy đủ.

Một trace có quá nhiều span hoặc payload lớn có thể tiêu thụ phần đáng kể bộ nhớ. Nếu phiên bản hỗ trợ `maximum_trace_size_bytes`, có thể đặt giới hạn để bảo vệ Collector, đồng thời theo dõi trace bị loại do vượt ngưỡng.

## 6. Các sampling policy thường dùng

Tail sampling processor có nhiều loại policy. Các policy top-level thường được kết hợp theo hướng một policy cho phép giữ trace là đủ; policy `drop` là ngoại lệ có thể chủ động loại trace ngay cả khi policy khác muốn giữ. Dùng `and`, `not` hoặc `composite` khi cần logic kết hợp rõ ràng.

| Policy | Dùng khi | Lưu ý |
|---|---|---|
| `status_code` | Giữ trace có span status `ERROR`, `OK` hoặc `UNSET` theo yêu cầu. | Hữu ích để không bỏ lỡ lỗi ở child span. |
| `latency` | Giữ trace có thời lượng vượt ngưỡng. | Dựa trên thời điểm bắt đầu sớm nhất và kết thúc muộn nhất; không cộng thời lượng các span. |
| `string_attribute` | Chọn theo route, service, operation hoặc thuộc tính chuỗi. | Có thể dùng exact match hoặc regex theo cấu hình. |
| `numeric_attribute` | Chọn theo giá trị số như retry count hoặc business score. | Xác định rõ span/resource attribute được dùng. |
| `boolean_attribute` | Giữ trace có cờ nghiệp vụ như `app.force_sample=true`. | Cần kiểm soát ai có quyền đặt cờ này. |
| `probabilistic` | Giữ một tỷ lệ trace theo Trace ID. | Thích hợp làm baseline cho trace bình thường. |
| `span_count` | Giữ trace trong khoảng số span nhất định. | Trace chưa hoàn tất có thể chưa có số span cuối cùng. |
| `rate_limiting` | Giới hạn số span/giây được giữ bằng token bucket. | Có thể cho phép burst theo `burst_capacity`. |
| `bytes_limiting` | Giới hạn băng thông trace theo byte/giây. | Hữu ích khi chi phí downstream phụ thuộc kích thước trace. |
| `trace_state` | Chọn theo key/value trong W3C `tracestate`. | Cần đảm bảo upstream thực sự inject giá trị mong muốn. |
| `trace_flags` | Chọn trace có sampled flag theo điều kiện. | Phụ thuộc trạng thái sampling upstream. |
| `ottl_condition` | Viết điều kiện linh hoạt trên span, resource hoặc span event. | Test expression với dữ liệu thực trước khi rollout. |
| `always_sample` | Giữ toàn bộ trace trong một nhánh policy. | Có thể làm tăng lưu lượng rất lớn. |
| `and`, `not`, `drop`, `composite` | Kết hợp điều kiện, phủ định, loại trừ hoặc phân bổ ngân sách. | Cần kiểm tra thứ tự và semantics quyết định. |

### 6.1. Ví dụ: giữ trace lỗi, trace chậm và một mẫu trace bình thường

```yaml
processors:
  tail_sampling:
    decision_wait: 15s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    decision_cache:
      sampled_cache_size: 100000
      non_sampled_cache_size: 200000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow-traces
        type: latency
        latency:
          threshold_ms: 1500

      - name: keep-critical-operation
        type: string_attribute
        string_attribute:
          key: app.operation.tier
          values: [critical]

      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
```

Trong ví dụ, trace được giữ nếu policy lỗi, latency, thao tác quan trọng hoặc baseline xác suất chọn nó. Điều này cho phép giữ toàn bộ lỗi và request chậm, đồng thời chỉ giữ một phần trace bình thường.

### 6.2. Ví dụ: loại health check bằng drop policy

```yaml
processors:
  tail_sampling:
    decision_wait: 10s
    policies:
      - name: drop-health-checks
        type: drop
        drop:
          drop_sub_policy:
            - name: health-routes
              type: string_attribute
              string_attribute:
                key: http.route
                values: ["/health", "/ready", "/metrics"]

      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
```

`drop` policy biểu diễn rõ điều kiện loại trace và có thể thắng các policy giữ khác. Trước khi dùng, xác minh route attribute mà instrumentation thực sự phát; nếu framework phát URL path thay vì route template, hãy điều chỉnh key/giá trị cho đúng.

### 6.3. Kết hợp điều kiện AND

Ví dụ chỉ giữ trace chậm của service `checkout`:

```yaml
- name: slow-checkout
  type: and
  and:
    and_sub_policy:
      - name: checkout-service
        type: string_attribute
        string_attribute:
          key: service.name
          values: [checkout]
      - name: latency-over-threshold
        type: latency
        latency:
          threshold_ms: 1000
```

Policy `and` yêu cầu tất cả sub-policy khớp. Dùng `not` để đảo kết quả của một policy. Tránh các dạng `invert_match` cũ khi đã có `drop` hoặc `not` rõ nghĩa trong phiên bản đang chạy.

### 6.4. Probabilistic policy và hash salt

Policy `probabilistic` thường dựa trên hash của Trace ID (mặc định dùng FNV-1a với `hash_salt`) để chọn một tỷ lệ trace. Nó không cần đợi toàn bộ trace để biết kết quả xác suất, nhưng khi đã dùng tail sampler, policy này có thể phối hợp với policy latency/status trên cùng bộ đệm.

Nếu dùng probabilistic sampling ở nhiều collector hoặc tầng khác nhau, hãy kiểm tra cách phối hợp hash salt và sampling context. Không giả định hai sampler độc lập sẽ giữ cùng một tập trace nếu cấu hình khác nhau.

### 6.5. Policy dựa trên W3C TraceState

Nếu upstream đã inject một key/value trong `tracestate`, có thể chọn trace dựa trên key đó:

```yaml
- name: keep-priority-tenant
  type: trace_state
  trace_state:
    key: tenant
    values: [priority, regulated]
```

`trace_state` policy chỉ khớp khi giá trị thực sự có trong context được propagate. Không đưa token, dữ liệu cá nhân hoặc business payload vào `tracestate`; chỉ dùng metadata ngắn, có chủ đích và được các thành phần trong hệ thống hiểu thống nhất.

### 6.6. Dừng đánh giá sau policy đầu tiên

Một số phiên bản có `sample_on_first_match` để quyết định ngay khi policy khớp. Điều này có thể giảm công đánh giá, nhưng khiến policy sau không được chạy. Không kết hợp tùy chọn này với feature gate `processor.tailsamplingprocessor.usetracestate`, vì việc tính sampling threshold hiệu lực cần xem xét tất cả policy có thể giữ trace.

### 6.7. Rate limiting và composite policy

`rate_limiting` dùng token bucket để giới hạn số span mỗi giây, có refill liên tục và dung lượng burst. `bytes_limiting` giới hạn kích thước dữ liệu được giữ theo byte/giây. Đây là chính sách kiểm soát ngân sách, không phải một tỷ lệ phần trăm cố định.

`composite` có thể sắp xếp các sub-policy và phân bổ ngân sách bằng `max_total_spans_per_second`/`rate_allocation`. Dùng nó khi có ngân sách span rõ ràng cho nhiều nhóm trace. Kiểm tra cấu hình và feature/version của Collector vì cách tính ngân sách có thể thay đổi theo số shard và chính sách.

## 7. Thứ tự processor và dữ liệu context

Tail sampler gom span vào batch mới theo Trace ID. Việc tái tạo batch làm mất một số context ban đầu, vì vậy hãy chạy các processor cần Resource/context trước tail sampler.

Ví dụ thứ tự cho gateway:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - memory_limiter
        - k8sattributes
        - tail_sampling
        - batch
      exporters: [otlp]
```

- `memory_limiter` nên đứng đầu pipeline để bảo vệ Collector.
- `k8sattributes` hoặc processor cần metadata/context nên chạy trước `tail_sampling`.
- `tail_sampling` ra quyết định sau khi đã tích lũy span.
- `batch` và exporter chạy sau sampling để xử lý/export các trace đã giữ.

Không đặt `k8sattributes` sau tail sampler rồi kỳ vọng processor đó luôn có context gốc cần thiết. Nếu policy dùng Resource attribute, hãy xác nhận attribute đã được gắn trước khi tail sampler đánh giá.

## 8. Kiến trúc agent-to-gateway để scale tail sampling

Trong triển khai nhỏ, một Collector instance có thể nhận OTLP, chạy tail sampler và export backend. Khi cần scale theo chiều ngang, không thể dùng round-robin thông thường trước tail sampler vì các span cùng trace có thể rơi vào các instance khác nhau.

Mẫu triển khai phổ biến:

```mermaid
flowchart LR
    A[Java service A] --> E[Agent Collector]
    B[Java service B] --> E
    C[Java service C] --> F[Agent Collector]
    E -->|route by traceID| G[Gateway 1: tail sampling]
    E -->|route by traceID| H[Gateway 2: tail sampling]
    F -->|route by traceID| G
    F -->|route by traceID| H
    G --> I[OTLP Backend]
    H --> I
```

Agent Collector dùng `load_balancing` exporter với `routing_key: traceID` để định tuyến toàn bộ span của một trace đến cùng gateway. Gateway mới chạy tail sampling.

### 8.1. Agent Collector: định tuyến theo Trace ID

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
    resolver:
      dns:
        hostname: otel-gateway-headless
        port: 4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter]
      exporters: [load_balancing]
```

Ví dụ dùng DNS resolver tới headless service của gateway. Cấu hình TLS, timeout, queue và resolver theo môi trường thực tế. Tên component và cấu trúc cấu hình cần khớp Collector distribution đang dùng.

### 8.2. Gateway Collector: nhận trace đã được phân vùng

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
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1500
      - name: baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
```

Đây là cấu hình minh họa. Gateway cần đủ CPU/memory cho toàn bộ trace đầu vào, kể cả trace cuối cùng bị loại. Không dùng service load balancer round-robin ở giữa agent và tail sampler nếu nó có thể phân tán các span cùng Trace ID.

### 8.3. Khi scale gateway cần giữ ổn định routing

Consistent hashing phụ thuộc danh sách backend. Khi thêm/bớt gateway, thay đổi DNS membership hoặc rollout khiến ring thay đổi, một trace đang diễn ra có thể có span mới được route sang instance khác. Điều này làm giảm độ đầy đủ của trace trong giai đoạn chuyển tiếp.

Để giảm rủi ro:

- Dùng service discovery ổn định và kiểm soát rollout gateway.
- Tránh thay đổi membership liên tục trong thời gian trace dài.
- Dùng headless service hoặc cơ chế resolver phù hợp để load-balancing exporter thấy danh sách backend.
- Kiểm tra sticky routing khi scale/rolling update.
- Ưu tiên một gateway tail-sampling có đủ tài nguyên nếu chưa có chiến lược phân vùng và vận hành nhiều gateway đáng tin cậy.

## 9. Span đến muộn và decision cache

Không phải span nào cũng đến đúng thứ tự. Queue, retry, async messaging, network delay hoặc service shutdown có thể khiến child span đến sau khi tail sampler đã ra quyết định.

`decision_cache` lưu Trace ID cùng kết quả sampling để span đến muộn có thể theo cùng quyết định:

- `sampled_cache_size`: giữ kết quả cho trace đã được chọn.
- `non_sampled_cache_size`: giữ kết quả cho trace đã bị loại.

Cache chỉ lưu quyết định, không lưu toàn bộ span của trace. Nếu cache đầy và một Trace ID bị đẩy khỏi LRU, span đến rất muộn có thể bị coi như trace mới và tạo quyết định thứ hai. Kích thước cache cần dựa trên số trace và tỷ lệ span đến muộn quan sát được; tài liệu processor khuyến nghị cache thường lớn hơn đáng kể `num_traces` nếu muốn giữ quyết định lâu hơn bộ đệm span.

### 9.1. Phân biệt ba tình huống

1. Span đến trước quyết định: được thêm vào trace đang đợi và có thể ảnh hưởng kết quả policy.
2. Span đến sau quyết định khi Trace ID còn trong cache: kế thừa kết quả đã lưu; không làm thay đổi quyết định ban đầu.
3. Span đến sau khi kết quả bị loại khỏi cache: có thể được xử lý như trace mới, tạo khả năng thiếu span hoặc quyết định không nhất quán.

Tăng `decision_wait` có thể giảm late span, nhưng làm tăng bộ nhớ. Tăng decision cache giúp duy trì kết quả cho span đến muộn sau khi trace data đã được giải phóng. Cần theo dõi cả hai thay vì chỉ tăng một tham số.

## 10. Sampling strategy và thời điểm ra quyết định

Trong phiên bản processor hiện hành, `trace-complete` là sampling strategy mặc định. Processor đánh giá dữ liệu trace đã tích lũy trên timer sau `decision_wait`; một số phiên bản còn hỗ trợ `decision_wait_after_root_received` để rút ngắn thời gian chờ sau khi nhận root span.

Một strategy khác là `span-ingest`, đánh giá từng batch span khi nhận. Kết quả terminal có thể được chốt sớm; kết quả chưa đủ điều kiện sẽ được finalize khi cleanup mà không đánh giá lại toàn bộ trace như `trace-complete`. Strategy này không hỗ trợ các stateful policies và từ chối một số policy không tương thích; chỉ dùng khi đã kiểm tra danh sách policy hỗ trợ của đúng phiên bản.

Không bật chế độ quyết định sớm chỉ để giảm latency mà chưa đo thời gian child span đến. Root span có thể đến đầu tiên trong khi các downstream span vẫn đang chạy.

## 11. Shutdown, restart và tính bền vững

Tail sampler giữ trace pending trong bộ nhớ. Khi Collector dừng hoặc restart:

- Trace đã được quyết định và export có thể đã rời pipeline.
- Trace đang pending có thể được quyết định từ dữ liệu đã nhận hoặc bị loại tùy cấu hình và thời điểm shutdown.
- Process crash có thể làm mất toàn bộ pending trace đang nằm trong memory.

`drop_pending_traces_on_shutdown` cho phép cấu hình hành vi loại pending trace khi shutdown thay vì ra quyết định trên phần dữ liệu đang có. Hãy kiểm tra semantics của phiên bản triển khai và thiết kế graceful termination/drain phù hợp.

Một số phiên bản có `tail_storage` extension sau feature gate. Đây là tính năng phụ thuộc phiên bản/implementation; không mặc định rằng nó đã được bật hoặc cung cấp khả năng phục hồi giống một hệ thống lưu trữ bền vững hoàn chỉnh. Dù có storage, routing theo Trace ID và tính nhất quán giữa gateway vẫn phải được thiết kế.

## 12. Theo dõi tail sampler

Đừng chỉ theo dõi tỷ lệ trace được giữ. Cần giám sát việc bộ đệm có đủ chỗ, timer có xử lý kịp và span đến muộn có thường xuyên xuất hiện hay không.

Các internal metrics có thể có trong tail sampling processor gồm:

| Metric | Ý nghĩa | Cách dùng |
|---|---|---|
| `otelcol_processor_tail_sampling_new_trace_id_received` | Số Trace ID mới được nhận. | Theo dõi tốc độ trace đầu vào và burst. |
| `otelcol_processor_tail_sampling_sampling_trace_dropped_too_early` | Trace bị loại khỏi bộ đệm trước khi được lấy mẫu. | Cảnh báo overflow/thiếu capacity; tăng `num_traces` hoặc giảm `decision_wait` sau khi đo. |
| `otelcol_processor_tail_sampling_sampling_trace_removal_age` | Tuổi của trace khi bị loại khỏi buffer. | So sánh với `decision_wait` để phát hiện trace có nguy cơ bị evict sớm. |
| `otelcol_processor_tail_sampling_sampling_decision_timer_latency` | Thời gian xử lý một lượt timer/decision. | Kiểm tra processor có chậm hơn tốc độ đến của trace hay không. |
| `otelcol_processor_tail_sampling_sampling_late_span_age` | Độ trễ của span đến sau quyết định. | Đánh giá cửa sổ chờ và kích thước decision cache. |
| `otelcol_processor_tail_sampling_global_count_traces_sampled` | Tổng số trace được giữ/loại theo kết quả. | Tính tỷ lệ sampling thực tế. |
| `otelcol_processor_tail_sampling_count_traces_sampled` | Kết quả theo policy. | Xem policy nào đang chọn nhiều trace. |

Tên metric, stability và feature gate có thể thay đổi theo phiên bản Collector. Kiểm tra internal telemetry của đúng distribution. Một số thống kê span/byte cần bật feature gate alpha.

### 12.1. Chỉ số cần đặt cảnh báo

- Trace bị dropped too early tăng liên tục hoặc khác 0 trong giờ cao điểm.
- Decision timer latency tăng và tiến gần thời gian chờ.
- Late span age có percentile cao gần hoặc vượt `decision_wait`.
- Số trace pending tăng nhanh, memory limiter liên tục tạo backpressure.
- Tỷ lệ sampled đột ngột tăng/giảm so với policy dự kiến.
- Exporter queue, retry hoặc backend rejection tăng sau tail sampler.

Nếu `sampling_trace_dropped_too_early` tăng, tăng `num_traces` có thể giúp nhưng cũng làm tăng bộ nhớ. Giảm `decision_wait` cũng giảm số trace pending nhưng có thể làm trace thiếu span. Cần đối chiếu cả hai với dữ liệu late-span và memory.

## 13. Kiểm thử chính sách và trace completeness

Nên kiểm thử tail sampling bằng trace có cấu trúc xác định thay vì chỉ gửi request ngẫu nhiên.

### 13.1. Bộ test cơ bản

| Kịch bản | Dữ liệu test | Kết quả mong đợi |
|---|---|---|
| Trace bình thường | Các span OK, thời lượng thấp, không thuộc nhóm quan trọng. | Chỉ được giữ theo baseline probability/rate. |
| Trace lỗi | Một child span có status ERROR. | Được giữ bởi status policy. |
| Trace chậm | Root/child spans tạo tổng thời lượng vượt ngưỡng. | Được giữ bởi latency policy. |
| Health check | Route khớp drop policy. | Bị loại dù policy baseline có thể chọn. |
| Trace critical | Có business attribute `app.operation.tier=critical`. | Được giữ theo attribute policy. |
| Trace phân tán | Span từ nhiều service có cùng Trace ID. | Tất cả span đến cùng gateway và được quyết định cùng nhau. |
| Span đến muộn | Child span đến sau decision. | Theo decision cache nếu Trace ID còn trong cache. |
| Overflow | Tạo trace mới vượt `num_traces`. | Quan sát hành vi block/evict đúng cấu hình và internal metrics. |
| Shutdown | Dừng Collector khi trace còn pending. | Hành vi phù hợp `drop_pending_traces_on_shutdown` và graceful drain. |

### 13.2. Kiểm tra Trace ID và parent relationship

Tạo request qua ít nhất hai service và kiểm tra backend:

- Các span thuộc request có cùng Trace ID.
- Span cha/con có Parent Span ID đúng.
- Span lỗi ở downstream xuất hiện trong trace được giữ.
- Không có hai bản trace cùng Trace ID được quyết định bởi hai gateway khác nhau.
- Resource attributes và service identity còn nguyên sau processor.

### 13.3. Kiểm tra chính sách bằng dữ liệu thật

Attributes của Java Agent/Spring Boot instrumentation phụ thuộc framework và phiên bản. Trước khi dùng `http.route`, `service.name`, `app.operation.tier` hoặc status attribute trong policy, hãy quan sát OTLP span thực tế để xác nhận key, type và vị trí (Resource hay Span attribute).

Không viết policy dựa trên key đoán từ tên endpoint. Một key sai có thể khiến policy không bao giờ khớp, làm tỷ lệ sampling thực tế khác thiết kế.

## 14. Quy trình triển khai an toàn

1. **Kiểm kê trace volume.** Đo trace mới/giây, số span/trace, kích thước span và phân phối thời gian hoàn tất.
2. **Xác định trace cần giữ.** Ghi rõ lỗi, latency, operation quan trọng, baseline và điều kiện loại.
3. **Bảo đảm không bị head-drop.** Kiểm tra sampler ở Java SDK/Agent và upstream service.
4. **Bảo đảm propagation.** Kiểm tra W3C `traceparent`, Trace ID và parent relationship xuyên service.
5. **Chọn topology.** Một gateway có đủ tài nguyên hoặc agent-to-gateway với traceID routing.
6. **Cấu hình processor.** Đặt `memory_limiter` đầu tiên, gắn metadata trước tail sampler và exporter/batch phía sau.
7. **Ước lượng bộ nhớ.** Dùng trace rate × decision wait làm điểm xuất phát, sau đó đo trên tải thực.
8. **Đặt decision cache.** Dựa trên tỷ lệ và tuổi của late span.
9. **Chạy canary.** So sánh tỷ lệ lỗi/latency được giữ, trace completeness, memory và dropped-too-early.
10. **Scale có kiểm soát.** Kiểm thử traceID affinity qua rollout, scale-out và thay đổi backend membership.
11. **Đặt cảnh báo.** Theo dõi overflow, timer latency, late spans, exporter queue và memory.
12. **Ghi lại policy version.** Lưu cấu hình và lý do từng policy để có thể so sánh kết quả trước/sau thay đổi.

## 15. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Trace lỗi không được giữ | Span lỗi bị head-sample trước Collector, status attribute không đúng hoặc policy sai key. | Kiểm tra SDK sampler, OTLP span và `status_code` policy. |
| Trace chỉ có một phần span | Round-robin phân phối cùng Trace ID sang nhiều Collector hoặc span đến sau decision. | Route bằng Trace ID; điều chỉnh `decision_wait` và cache. |
| Trace chậm bị bỏ | `decision_wait` quá ngắn hoặc một số span chưa đến khi timer chạy. | Đo late span age và tăng cửa sổ chờ phù hợp. |
| Bộ nhớ tăng cao | Trace rate/burst cao, trace nhiều span, payload lớn hoặc decision wait dài. | Điều chỉnh `num_traces`, wait, giới hạn kích thước trace và tài nguyên gateway. |
| `sampling_trace_dropped_too_early` tăng | Buffer đầy, trace bị evict trước quyết định. | Tăng capacity hoặc giảm wait sau khi xem memory headroom. |
| Trace bị giữ nhiều hơn dự kiến | Nhiều policy OR cùng khớp hoặc drop policy không đúng key. | Kiểm tra policy decision metrics và dùng `and`/`drop` rõ ràng. |
| Trace bị loại dù policy khác chọn giữ | `drop` policy khớp và có quyền loại. | Kiểm tra điều kiện drop và policy precedence. |
| Span đến muộn tạo quyết định khác | Decision cache tắt/nhỏ hoặc cache đã evict Trace ID. | Tăng cache theo late-span volume và xác minh routing. |
| Metadata Kubernetes biến mất | `k8sattributes` chạy sau tail sampler. | Chuyển processor cần context lên trước tail sampler. |
| Sau scale-out trace bị phân mảnh | Ring/backend membership thay đổi trong lúc trace đang chạy. | Ổn định routing, rollout có kiểm soát và test sticky routing. |
| Backend không nhận trace đã giữ | Exporter queue, retry, TLS hoặc backend lỗi sau tail sampler. | Theo dõi exporter riêng; tail sampling chỉ quyết định giữ/loại, không bảo đảm backend nhận thành công. |

## 16. Những nhầm lẫn thường gặp

- **Tail sampling có thể phục hồi span đã bị SDK loại.** Nó chỉ đánh giá dữ liệu đến được Collector.
- **Chỉ cần cùng một Trace ID là đủ.** Cần mọi span được route đến cùng tail-sampling instance và đến trong cửa sổ xử lý.
- **`decision_wait` bảo đảm trace hoàn chỉnh.** Nó chỉ đặt giới hạn chờ; span đến muộn vẫn có thể xảy ra.
- **Sampling 5% chỉ cần buffer 5% lưu lượng.** Tail sampler vẫn phải quan sát các trace đầu vào trước khi quyết định.
- **Cần `groupbytrace` trước `tail_sampling`.** Tail sampling processor tự nhóm span theo Trace ID.
- **Có thể scale gateway bằng round-robin.** Tail sampling yêu cầu traceID affinity.
- **Decision cache giữ toàn bộ trace.** Cache chỉ lưu kết quả cho Trace ID, không lưu span payload.
- **Policy status code giống sampled flag.** `status_code` chọn theo trạng thái span; `trace_flags` kiểm tra cờ sampled từ context.
- **Collector giữ trace nghĩa là backend chắc chắn nhận.** Exporter/network/backend vẫn có thể lỗi sau quyết định sampling.
- **Tail sampling áp dụng cho metrics và logs.** Processor này xử lý traces; metrics/logs cần pipeline và chính sách riêng.

## 17. Checklist tự đánh giá

- [ ] Tôi giải thích được khác biệt giữa head sampling và tail sampling.
- [ ] Tôi biết SDK không được loại trước những span cần tail sampler đánh giá.
- [ ] Tôi xác nhận các span trong trace giữ cùng Trace ID và parent relationship đúng.
- [ ] Tôi định tuyến tất cả span của một trace đến cùng Collector instance.
- [ ] Tôi chọn `decision_wait` theo thời gian hoàn tất và độ trễ span đến.
- [ ] Tôi ước lượng `num_traces` theo trace rate, wait và burst.
- [ ] Tôi hiểu các policy status, latency, attributes, probabilistic, rate limiting và drop.
- [ ] Tôi biết `drop` có thể loại trace dù policy khác muốn giữ.
- [ ] Tôi đặt processor cần Resource/context trước `tail_sampling`.
- [ ] Tôi cấu hình decision cache cho span đến muộn.
- [ ] Tôi kiểm thử overflow, shutdown, restart và gateway scale-out.
- [ ] Tôi giám sát dropped-too-early, timer latency, late span age và memory.

## Kết luận

Tail sampling cho phép quyết định giữ trace dựa trên lỗi, latency, thuộc tính nghiệp vụ hoặc ngân sách thay vì chỉ lấy mẫu ngay khi request bắt đầu. Đổi lại, Collector phải giữ trạng thái theo Trace ID, chờ span đến và có đủ bộ nhớ cho toàn bộ lưu lượng trong cửa sổ quyết định. Yêu cầu quan trọng nhất là tất cả span của một trace phải đến cùng tail-sampling instance; khi scale gateway, cần định tuyến theo Trace ID bằng load-balancing exporter. Hãy phối hợp SDK sampling, Context propagation, `decision_wait`, buffer capacity, decision cache và processor order, sau đó kiểm chứng bằng trace đa service và internal metrics trước khi đưa policy vào production.

## Tài liệu tham khảo

- [OpenTelemetry Collector Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [OpenTelemetry Collector: Agent-to-Gateway Deployment Pattern](https://opentelemetry.io/docs/collector/deploy/other/agent-to-gateway/)
- [OpenTelemetry Collector Load Balancing Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter)
