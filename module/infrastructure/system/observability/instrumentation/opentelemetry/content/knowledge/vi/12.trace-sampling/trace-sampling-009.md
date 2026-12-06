# Yêu cầu dữ liệu hội tụ khi lấy mẫu cuối luồng tại Collector

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao tail sampling cần nhìn thấy các span thuộc cùng một trace trước khi quyết định.
- Thiết kế pipeline để tất cả span của một trace hội tụ tại cùng một tail-sampling Collector instance.
- Phân biệt load balancing thông thường với định tuyến nhất quán theo trace ID.
- Dùng OpenTelemetry Collector load-balancing exporter để phân phối trace đến pool xử lý tail sampling.
- Chọn vị trí đặt tail-sampling processor trong kiến trúc agent, gateway và Collector pool.
- Ước lượng `decision_wait`, `num_traces`, tốc độ trace mới và bộ nhớ cần thiết.
- Nhận biết lỗi do trace bị chia giữa các Collector, span đến muộn, thay đổi membership hoặc head sampling quá sớm.
- Kiểm thử tính hội tụ và chất lượng quyết định sampling trong môi trường nhiều dịch vụ.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất, sau đó xuất telemetry qua Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

Tail sampling quyết định giữ hay loại bỏ một trace sau khi Collector đã thu thập các span của trace đó. Ví dụ, hệ thống có thể giữ trace nếu request bị lỗi, mất hơn một giây hoặc có thuộc tính nghiệp vụ cần điều tra. Muốn quyết định đúng, tail sampler cần thấy đủ những span có liên quan. Nếu span của cùng một trace bị gửi đến nhiều Collector instance độc lập, mỗi instance chỉ nhìn thấy một phần trace và có thể đưa ra quyết định sai.

Vì vậy, **tính hội tụ dữ liệu** là điều kiện kiến trúc cốt lõi: mọi span có cùng trace ID phải đến cùng một tail-sampling decision point trong khoảng thời gian cần thiết để quyết định. Bài học tập trung vào cách định tuyến, bố trí Collector và vận hành pool để giữ điều kiện đó.

## 1. Vì sao tail sampling cần toàn bộ trace?

Head sampling quyết định khi span bắt đầu. Tail sampling đợi đến khi có đủ dữ liệu hơn để đánh giá các đặc điểm của trace, chẳng hạn:

- Có span nào kết thúc với status `ERROR` hay không.
- Tổng thời gian của trace có vượt ngưỡng latency hay không.
- Trace có span mang thuộc tính cụ thể, ví dụ loại thao tác thanh toán hoặc tên dịch vụ quan trọng.
- Trace có thuộc nhóm cần lấy mẫu theo tỷ lệ nền hay không.

Các điều kiện này có thể chỉ xuất hiện ở một span con hoặc ở phần cuối của request. Ví dụ, `orders-api` hoàn thành bình thường nhưng lời gọi `payment-api` bị timeout. Nếu tail sampler chỉ nhận được span của `orders-api`, nó có thể không biết trace thực tế có lỗi ở downstream.

### 1.1. Tail-sampling processor giữ trạng thái theo trace ID

Tail-sampling processor lưu các span đã nhận theo trace ID trong một khoảng thời gian. Khi đến thời điểm quyết định, processor đánh giá các policy trên tập span đã thu thập và chọn giữ hoặc loại bỏ trace.

Do processor giữ state cục bộ trong bộ nhớ của Collector instance, hai instance độc lập không tự chia sẻ toàn bộ tập span đang chờ quyết định. Nếu một trace bị chia ra, không instance nào có đủ dữ liệu để đánh giá chính xác toàn trace.

### 1.2. Ví dụ trace bị chia

Giả sử một request tạo ra các span:

```text
Trace T-123
  orders-api: SERVER POST /orders
  orders-api: INTERNAL order.submit
  inventory-api: CLIENT GET /items/{sku}
  inventory-api: SERVER GET /items/{sku}
  payment-api: CLIENT POST /authorizations
  payment-api: SERVER POST /authorizations  status=ERROR
```

Nếu ba span đầu đến Collector A và các span thanh toán đến Collector B:

- Collector A không thấy lỗi thanh toán.
- Collector B không thấy toàn bộ thời gian và cấu trúc trace.
- Hai Collector có thể đánh giá cùng trace ID như hai tập dữ liệu không đầy đủ.
- Backend có thể nhận trace thiếu span; dù các phần được giữ vẫn mang cùng trace ID, các span đã bị một sampler loại bỏ không thể được khôi phục ở backend.

Chỉ định tuyến cùng trace ID đến một tail-sampling instance mới cho phép processor đánh giá các span như một đơn vị.

## 2. Nguyên tắc hội tụ theo trace ID

Để tail sampling hoạt động đúng trong một pool nhiều Collector instance, cần bảo đảm:

1. Các span thuộc cùng trace có cùng trace ID xuyên suốt quá trình propagation.
2. Trước tail-sampling processor, có một tầng định tuyến phân phối theo trace ID.
3. Tất cả span của trace đó được chuyển đến cùng Collector instance trong thời gian trace đang được tích lũy và quyết định.
4. Collector nhận trace có đủ thời gian và dung lượng để chờ các span đến.
5. Thay đổi pool hoặc triển khai lại Collector không làm chia trace đang hoạt động ngoài kiểm soát.

Đây là yêu cầu định tuyến theo khóa ổn định. Round robin thông thường chỉ phân phối request hoặc batch lần lượt giữa các endpoint; nó không bảo đảm hai batch chứa span của cùng trace đến cùng instance.

### 2.1. Trace ID là khóa định tuyến

Trace ID là định danh chung của một trace, được giữ khi context được truyền qua các dịch vụ. Load-balancing exporter của OpenTelemetry Collector có thể dùng `routing_key: traceID` để chọn đích dựa trên trace ID.

Khi dùng consistent hashing, cùng một trace ID thường được ánh xạ đến cùng một endpoint trong cùng cấu hình membership. Các trace khác nhau có thể được phân phối trên nhiều Collector instance để tăng năng lực xử lý.

Không định tuyến theo:

- Span ID, vì mỗi span trong trace có span ID khác nhau.
- Service name, vì một trace có thể đi qua nhiều service.
- Pod name hoặc hostname của ứng dụng, vì một trace có thể đi qua nhiều instance.
- Request arrival order, vì các span có thể đến không theo thứ tự.

Trace ID là khóa phù hợp để giữ mọi span của một trace cùng đích.

## 3. Kiến trúc Collector có tầng định tuyến và tầng tail sampling

Một kiến trúc phổ biến có thể gồm ba lớp:

```mermaid
flowchart TD
    A[Java/Spring Boot services<br/>OTel SDK or Java Agent]
    B[Agent or regional Collector<br/>receive and batch]
    C[Trace-aware routing<br/>loadbalancing exporter: traceID]
    D1[Tail-sampling Collector A<br/>stateful processor]
    D2[Tail-sampling Collector B<br/>stateful processor]
    D3[Tail-sampling Collector C<br/>stateful processor]
    E[Trace backend]
    A --> B
    B --> C
    C --> D1
    C --> D2
    C --> D3
    D1 --> E
    D2 --> E
    D3 --> E
```

Vai trò từng lớp:

- **Ứng dụng/Java agent:** tạo span, truyền trace context và export OTLP.
- **Agent hoặc regional Collector:** nhận telemetry gần nguồn, xử lý batch cơ bản và chuyển tiếp đến tầng định tuyến.
- **Trace-aware routing Collector:** chọn tail-sampling instance dựa trên trace ID.
- **Tail-sampling Collector pool:** tích lũy span, đánh giá policy và export trace được giữ.
- **Backend:** lưu trữ, truy vấn và hiển thị trace.

Với tải nhỏ, một Collector instance có thể vừa nhận OTLP vừa chạy tail-sampling processor. Khi cần scale ngang, tách tầng định tuyến và pool xử lý giúp kiểm soát rõ nơi thực hiện consistent routing.

## 4. Load balancing thông thường không đủ

Một load balancer HTTP/TCP thông thường có thể phân phối kết nối hoặc request đến các pod theo round robin. Tuy nhiên, các span của cùng trace có thể được export theo nhiều batch, nhiều kết nối hoặc từ nhiều service instance khác nhau.

Ví dụ:

```text
Batch 1: trace T-123, spans from orders-api  ---> Collector A
Batch 2: trace T-123, spans from inventory   ---> Collector B
Batch 3: trace T-123, spans from payment     ---> Collector A
```

Dù cả ba batch đến cùng một Kubernetes Service, load balancer không nhất thiết chọn cùng pod. Tail sampler ở A và B sẽ có state riêng, không thể tự hợp nhất phần trace đang chờ quyết định.

### 4.1. Session affinity theo kết nối cũng chưa đủ

Sticky session hoặc connection affinity có thể giữ một kết nối đến cùng pod, nhưng một trace có thể được tạo từ nhiều process, nhiều HTTP client connection và nhiều Collector agent. Giữ kết nối không tương đương giữ trace ID.

### 4.2. Định tuyến phải diễn ra trước tail sampler

Tầng trace-aware routing phải đứng trước các tail-sampling processor trong đường đi của trace. Nếu đã chạy tail sampling ở các Collector rời rạc trước khi định tuyến, dữ liệu đã bị phân mảnh và tầng sau không thể khôi phục đầy đủ những span đã bị loại bỏ.

## 5. Load-balancing exporter của OpenTelemetry Collector

OpenTelemetry Collector có load-balancing exporter để định tuyến telemetry đến nhiều downstream Collector endpoint. Với tail sampling, cấu hình cần chọn trace ID làm routing key.

Ví dụ cấu hình minh họa ở Collector định tuyến:

```yaml
exporters:
  loadbalancing:
    routing_key: traceID
    protocol:
      otlp:
        tls:
          insecure: true
    resolver:
      static:
        hostnames:
          - tail-sampler-a:4317
          - tail-sampler-b:4317
          - tail-sampler-c:4317

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15
  batch:

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing]
```

Đây là ví dụ rút gọn cho Collector distribution có load-balancing exporter và OTLP protocol configuration tương ứng. Cần khai báo receiver, processor, TLS và các component khác đầy đủ theo phiên bản Collector đang triển khai. `insecure: true` chỉ minh họa kết nối thử nghiệm không xác thực TLS; production cần cấu hình CA, TLS/mTLS và xác thực phù hợp.

Điểm quyết định là `routing_key: traceID`. Exporter dùng trace ID để chọn một endpoint trong danh sách. Các span của cùng trace ID được định tuyến đến cùng đích khi membership/ring ổn định.

### 5.1. Chọn resolver

Resolver cung cấp danh sách downstream endpoint cho load-balancing exporter. Tùy môi trường, có thể dùng:

- **Static resolver:** danh sách hostname/port được khai báo rõ trong cấu hình.
- **DNS resolver:** lấy danh sách endpoint từ DNS; cần bảo đảm DNS trả về các địa chỉ instance thực sự.

Trong Kubernetes, nếu dùng DNS resolver để khám phá từng pod, thường cần một headless Service hoặc cơ chế service discovery trả về các pod IP. Một ClusterIP Service thông thường có thể chỉ trả về virtual IP; khi đó exporter không nhìn thấy danh sách pod để tự phân phối theo trace ID. Hãy xác minh kết quả DNS từ chính pod Collector.

### 5.2. Không đặt một round-robin Service giữa routing exporter và tail samplers

Load-balancing exporter đã chọn endpoint theo trace ID. Nếu endpoint được cấu hình lại là một VIP round robin, các kết nối hoặc request tiếp theo vẫn có thể đi đến pod khác và phá vỡ tính hội tụ.

Hãy để exporter biết các downstream instance cần chọn, hoặc dùng một lớp định tuyến khác có khả năng consistent hashing theo trace ID. Không ẩn pool tail sampler sau một địa chỉ chỉ phân phối ngẫu nhiên.

## 6. Cấu hình tail-sampling processor ở downstream

Collector nhận dữ liệu sau tầng routing mới chạy tail-sampling processor. Ví dụ:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15
  tail_sampling:
    decision_wait: 30s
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
          threshold_ms: 1000
      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [debug]
```

Đây là pipeline minh họa để giải thích các tham số; `debug` chỉ phù hợp kiểm thử và quan sát, không phải backend production. Các policy trong danh sách thường được kết hợp theo logic OR: trace được giữ nếu thỏa ít nhất một policy. Cấu hình thực tế phải dùng các component có trong Collector distribution và đúng schema phiên bản đang chạy.

### 6.1. `decision_wait`

`decision_wait` là khoảng thời gian processor chờ thu thập span của trace trước khi đánh giá policy. Nếu đặt quá ngắn, các span downstream hoặc span kết thúc muộn có thể chưa đến khi quyết định được đưa ra.

Nếu đặt quá dài:

- Trace ở trạng thái chờ lâu hơn trước khi export.
- Số trace đang được giữ trong bộ nhớ tăng.
- Độ trễ trước khi trace xuất hiện ở backend tăng.

Hãy đo thời gian request, độ trễ export từ SDK, batch interval, network latency và độ trễ giữa các service để chọn giá trị phù hợp.

### 6.2. `num_traces`

`num_traces` giới hạn số trace processor giữ trạng thái đồng thời. Cần ước lượng số trace mới đến trong khoảng `decision_wait`, cộng thêm biên cho burst và trace kéo dài.

Một ước lượng ban đầu:

```text
traces_waiting ≈ new_traces_per_second × decision_wait_seconds
```

Ví dụ 1.000 trace mới/giây và `decision_wait` 30 giây tạo khoảng 30.000 trace đang chờ trong điều kiện lưu lượng đều. Cấu hình `num_traces` cần cao hơn mức dự kiến và có headroom cho burst. Đây chỉ là ước lượng; trace có thể kéo dài qua cửa sổ chờ và mỗi trace có số span/byte khác nhau.

### 6.3. `expected_new_traces_per_sec`

Tham số này giúp processor ước lượng tốc độ trace mới để tổ chức dữ liệu nội bộ. Hãy đặt gần với tải thực tế và cập nhật khi traffic thay đổi đáng kể. Nó không thay thế giới hạn `num_traces` hoặc giám sát bộ nhớ.

### 6.4. Policy phụ thuộc vào dữ liệu hội tụ

Policy `status_code` cần thấy span có status lỗi; policy `latency` cần đủ timestamp để đánh giá thời lượng; policy thuộc tính cần span mang attribute tương ứng. Nếu span chứa tín hiệu quyết định bị định tuyến sang Collector khác, tail sampler có thể không giữ trace dù toàn trace thực tế thỏa policy.

## 7. Head sampling ở SDK và Collector tail sampling

Tail sampling chỉ có thể đánh giá những span thực sự đến Collector. Nếu SDK hoặc Java agent đã drop span trước khi export, Collector không thể khôi phục chúng.

Khi muốn tail sampler quyết định trên trace đầy đủ:

- Cấu hình SDK/agent để ghi và export các span thuộc tập trace cần xét.
- Tránh ratio head sampling thấp trước tail sampler nếu mục tiêu là giữ trace lỗi/slow mà head sampler đã loại bỏ.
- Đảm bảo các service tham gia trace dùng chính sách head sampling tương thích.
- Dùng trace-aware routing để mọi span đến cùng downstream tail sampler.

Trong một kiến trúc đơn giản, các SDK có thể dùng `AlwaysOn` để chuyển đầy đủ spans đến Collector, sau đó tail sampling giảm dữ liệu trước backend. Với hệ thống có nhiều trust domain hoặc nguồn traffic không đồng nhất, cần thiết kế parent/sampling policy rõ ràng; không mặc định remote sampled flag từ mọi nguồn đều đáng tin.

Head sampling và tail sampling có thể kết hợp, nhưng mọi head decision drop sẽ làm mất cơ hội tail sampler đánh giá trace đó. Hãy xác định rõ lớp nào có quyền loại bỏ dữ liệu và lý do vận hành của từng lớp.

## 8. Span đến muộn và thứ tự đến không đảm bảo

Các span của một trace không nhất thiết đến Collector theo thứ tự bắt đầu. Downstream service có thể hoàn tất sau upstream; exporter batch, retry, mạng và queue cũng làm thay đổi thứ tự đến.

Tail sampler dùng `decision_wait` để chờ dữ liệu hội tụ trong một cửa sổ. Nếu span đến sau khi trace đã được quyết định:

- Span muộn có thể không được tính vào policy đã đánh giá.
- Trace export có thể thiếu một phần span.
- Hành vi xử lý late span phụ thuộc phiên bản processor và cấu hình cache/decision liên quan.

Không giả định tăng `decision_wait` vô hạn là giải pháp. Hãy đo phân bố độ trễ span đến, điều chỉnh timeout, cải thiện exporter/queue và bảo đảm routing ổn định. Khi dùng các tính năng cache cho quyết định hoặc trace muộn, kiểm tra tài liệu phiên bản Collector cụ thể.

## 9. Scale ngang tail-sampling Collector

Tail-sampling processor giữ state trong bộ nhớ của từng instance. Khi tăng hoặc giảm số replica, consistent hash ring có thể thay đổi và một số trace ID mới có thể được ánh xạ sang endpoint khác.

### 9.1. Thay đổi membership

Khi thêm hoặc bỏ endpoint:

- Các trace mới có thể được ánh xạ theo ring mới.
- Trace đang được tích lũy có thể có span đến các endpoint khác nhau nếu routing membership thay đổi giữa chừng.
- Collector cũ có thể còn state chờ quyết định trong khi endpoint mới đã nhận các span tiếp theo.

Vì vậy, rollout hoặc scale event cần có kế hoạch. Tránh thay đổi membership liên tục khi trace có thời lượng dài hoặc `decision_wait` lớn.

### 9.2. Drain và rollout

Một quy trình triển khai có kiểm soát có thể gồm:

1. Ngừng đưa trace mới đến instance sắp dừng theo cơ chế discovery/routing phù hợp.
2. Giữ instance cũ đủ lâu để xử lý các trace đang chờ và export kết quả.
3. Theo dõi số trace pending, queue và export failure trước khi terminate.
4. Cập nhật membership/ring và xác nhận routing mới.
5. Chạy synthetic trace xuyên nhiều service để kiểm tra tất cả span hội tụ về một instance.

Thời gian drain phải dựa trên `decision_wait`, thời gian export và đặc điểm trace; không dùng một khoảng cố định cho mọi workload. Nếu platform hỗ trợ graceful shutdown, cấu hình thời gian shutdown đủ dài và kiểm tra hành vi thực tế.

### 9.3. Không scale chỉ dựa vào CPU

Tail sampler có thể bị giới hạn bởi bộ nhớ, số trace đang chờ, số span mỗi trace và chi phí đánh giá policy. Theo dõi đồng thời:

- Số trace đang được processor giữ.
- Bộ nhớ heap/RSS và số lần memory limiter kích hoạt.
- Span ingest rate và trace arrival rate.
- Số trace được sample/drop theo policy.
- Queue, retry, export latency và failed spans.
- Tỷ lệ trace thiếu span hoặc có span đến muộn.

## 10. Kubernetes và service discovery

Trong Kubernetes, cần phân biệt địa chỉ service với danh sách pod endpoint.

- Một ClusterIP Service cung cấp virtual IP; lưu lượng có thể được phân phối đến pod theo cơ chế mạng của cluster.
- Headless Service có thể trả về địa chỉ pod qua DNS, giúp resolver khám phá từng downstream instance.
- Static resolver có thể dùng cho môi trường nhỏ hoặc danh sách endpoint quản lý thủ công.

Nếu load-balancing exporter cần tự chọn tail-sampler pod theo trace ID, nó phải biết danh sách endpoint đích. Hãy xác minh DNS response từ routing Collector; không suy luận chỉ từ tên Service trong YAML.

Ví dụ tên DNS minh họa:

```text
tail-sampler-headless.observability.svc.cluster.local
```

Tên thực tế phụ thuộc namespace, Service và cluster domain. Cấu hình resolver phải trỏ đến endpoint discovery có thể trả về từng pod, không chỉ một VIP round robin.

### 10.1. Multi-zone và multi-region

Nếu trace có thể đi qua nhiều zone hoặc region, chọn một vùng xử lý tail sampling cho mỗi trace hoặc dùng routing phân tầng:

1. Chọn regional pool theo nguồn hoặc chính sách data residency.
2. Trong region, định tuyến theo trace ID đến một tail-sampling instance.
3. Sau quyết định, export trace đến backend tập trung hoặc backend theo vùng.

Không để một phần span đi vào tail sampler ở region A và phần còn lại vào region B. Nếu cần chuyển vùng, phải có thiết kế routing/state rõ ràng; processor độc lập không tự chia sẻ pending trace state qua region.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Round robin đến nhiều tail-sampling pod | Span của cùng trace bị chia giữa các instance. | Định tuyến consistent theo trace ID trước processor. |
| Dùng `routing_key: service` hoặc `spanID` | Các service/span của cùng trace có thể đi đến đích khác nhau. | Dùng `routing_key: traceID`. |
| Đặt tail sampler ở agent/sidecar riêng từng service | Mỗi sampler chỉ thấy phần trace cục bộ. | Đưa trace đến một tầng routing và pool tail sampling dùng chung. |
| Tail sampler chạy trước load balancing | State được tạo ở nhiều instance trước khi định tuyến. | Định tuyến trước, tail sampling sau. |
| SDK head sampling drop phần lớn spans | Collector không đủ dữ liệu để đánh giá trace. | Giữ spans ứng viên ở SDK cho đến tail-sampling tier. |
| `decision_wait` quá ngắn | Span downstream đến muộn sau quyết định. | Đo arrival latency và điều chỉnh cửa sổ chờ. |
| `num_traces` quá thấp | Processor chịu áp lực state/memory và có thể không giữ đủ trace. | Ước lượng capacity, tăng headroom và scale có kiểm soát. |
| DNS chỉ trả ClusterIP | Exporter không thấy danh sách pod để consistent routing. | Dùng headless discovery hoặc static endpoint list. |
| Scale/rollout đột ngột | Ring thay đổi trong lúc trace đang chờ. | Drain instance và quản lý membership theo kế hoạch. |

## 12. Kiểm thử tính hội tụ

Không thể xác nhận tail-sampling architecture chỉ bằng cách kiểm tra Collector nhận OTLP hoặc backend có một vài trace. Cần kiểm thử rõ ràng việc định tuyến theo trace ID.

### 12.1. Synthetic trace xuyên nhiều service

Tạo một request đi qua ít nhất ba service, sinh nhiều span ở các service và gắn cùng trace ID qua propagation. Ghi nhận endpoint tail-sampler đã nhận từng span. Kết quả mong đợi: tất cả span cùng trace ID đến một Collector instance.

### 12.2. Kiểm thử policy dựa trên span downstream

Tạo một trace trong đó span ở service cuối có status `ERROR`, còn các span upstream không lỗi. Xác nhận tail sampler giữ toàn bộ trace sau khi nhận span downstream. Nếu trace bị drop, kiểm tra:

- Span lỗi có đến cùng tail-sampler instance không?
- Span có đến trước khi hết `decision_wait` không?
- SDK có head-sample/drop span trước khi export không?
- Policy có đúng status/attribute và pipeline có chạy đúng processor không?

### 12.3. Kiểm thử phân phối trên pool

Gửi nhiều trace ID khác nhau và xác nhận chúng được phân phối trên nhiều instance. Sau đó gửi nhiều span có cùng trace ID qua nhiều request/batch và xác nhận chúng vẫn đến cùng một instance.

### 12.4. Kiểm thử span đến muộn

Tạo một service downstream có thời gian xử lý dài hơn bình thường. Điều chỉnh `decision_wait` để quan sát khác biệt giữa span đến trước và sau quyết định. Xác nhận policy có đủ dữ liệu trong cửa sổ dự kiến và ghi nhận tỷ lệ late span.

### 12.5. Kiểm thử scale và rollout

Thêm/bớt một tail-sampling replica trong môi trường test. Kiểm tra trace đang chờ, routing ring, drain behavior và trace mới. Không đưa rollout vào production trước khi xác nhận cách platform xử lý endpoint cũ và endpoint mới.

## 13. Quy trình triển khai

1. **Đo workload.** Ước lượng trace/giây, span/trace, bytes/trace và độ trễ span đến.
2. **Chọn điểm quyết định.** Xác định Collector tier duy nhất sở hữu tail-sampling state cho mỗi trace.
3. **Thiết kế routing.** Dùng trace-aware load balancing với trace ID làm routing key.
4. **Xác minh service discovery.** Bảo đảm resolver nhìn thấy từng downstream instance và không chỉ một VIP round robin.
5. **Cấu hình tail sampler.** Chọn `decision_wait`, `num_traces`, `expected_new_traces_per_sec` và policy theo mục tiêu.
6. **Giữ dữ liệu ứng viên ở SDK.** Tránh head sampling loại bỏ spans trước khi tail sampler đánh giá.
7. **Bảo vệ tài nguyên.** Dùng memory limiter, batch, queue và exporter retry phù hợp; đo heap/RSS.
8. **Kiểm thử hội tụ.** Xác nhận cùng trace ID đến cùng instance, kể cả span từ service cuối.
9. **Lập kế hoạch rollout.** Drain state cũ và thay đổi membership có kiểm soát.
10. **Giám sát vận hành.** Theo dõi pending traces, late spans, policy outcomes, memory và export failures.

## 14. Những nhầm lẫn thường gặp

- **Tail sampler có thể tự ghép spans từ nhiều Collector.** Processor giữ state cục bộ; cần định tuyến hội tụ trước khi xử lý.
- **Cùng một Kubernetes Service nghĩa là cùng một Collector instance.** Service có thể phân phối các request đến pod khác nhau.
- **Sticky connection bảo đảm trace affinity.** Trace có thể đi qua nhiều kết nối và nhiều process; routing key phải là trace ID.
- **Định tuyến theo service name là đủ.** Một trace thường đi qua nhiều service; cần dùng trace ID.
- **Đặt tail sampling ở mỗi sidecar sẽ tăng khả năng nhìn thấy trace.** Sidecar riêng lẻ thường chỉ thấy một phần trace.
- **Tăng `decision_wait` giải quyết mọi span muộn.** Cửa sổ dài hơn tăng memory và latency; cần đo arrival delay và sửa pipeline.
- **Tăng replica luôn an toàn.** Thay đổi membership có thể remap trace đang chờ; cần drain và rollout có kế hoạch.
- **Tail sampling khôi phục được span đã bị SDK drop.** Collector chỉ đánh giá dữ liệu đã nhận.
- **Backend thiếu span chắc chắn là lỗi query.** Có thể trace bị chia, span đến muộn, bị head-sample hoặc bị loại bởi policy.

## 15. Checklist tự đánh giá

- [ ] Tôi giải thích được vì sao tail sampling cần đủ spans của một trace.
- [ ] Tôi định tuyến theo trace ID trước tail-sampling processor.
- [ ] Tôi phân biệt consistent routing với round robin và sticky connection.
- [ ] Tôi biết load-balancing exporter và `routing_key: traceID`.
- [ ] Tôi đặt tail-sampling processor ở downstream Collector đã nhận trace hội tụ.
- [ ] Tôi cấu hình và hiểu `decision_wait`, `num_traces` và `expected_new_traces_per_sec`.
- [ ] Tôi giữ spans ứng viên ở SDK để tail sampler có dữ liệu đánh giá.
- [ ] Tôi hiểu rủi ro span đến muộn và thay đổi membership.
- [ ] Tôi xác minh Kubernetes resolver nhìn thấy từng pod endpoint.
- [ ] Tôi kiểm thử cùng trace ID đến cùng instance trong cả tải thường và rollout.

## Kết luận

Tail sampling chỉ đưa ra quyết định đáng tin khi Collector nhìn thấy đủ dữ liệu của trace. Trong kiến trúc nhiều instance, mọi span có cùng trace ID phải được định tuyến đến cùng tail-sampling processor; round robin, sticky connection hoặc định tuyến theo service không bảo đảm điều đó. OpenTelemetry Collector load-balancing exporter với routing key `traceID` là một cách triển khai phổ biến, kết hợp với service discovery trả về từng downstream endpoint. Sau khi dữ liệu hội tụ, tail sampler cần cửa sổ `decision_wait`, dung lượng `num_traces` và năng lực xử lý phù hợp với tốc độ trace. Hãy kiểm thử bằng trace xuyên nhiều service, span lỗi ở downstream, span đến muộn và rollout pool để xác nhận quyết định sampling phản ánh toàn bộ trace.
