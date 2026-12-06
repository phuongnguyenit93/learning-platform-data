# Số đo tích lũy và yêu cầu trạng thái khi phân chia tải

Khi triển khai OpenTelemetry Collector theo chiều ngang, nhiều Collector instance cùng nhận và xử lý telemetry để tăng thông lượng và khả năng chịu lỗi. Với metrics, việc phân chia tải cần chú ý đến **aggregation temporality** và trạng thái mà một số processor duy trì giữa các lần nhận dữ liệu. Nếu các điểm đo liên tiếp của cùng một metric stream đi đến nhiều Collector khác nhau, phép chuyển đổi hoặc tổng hợp dựa trên lịch sử có thể sai, mất điểm đầu hoặc tạo chuỗi thời gian không liên tục.

Metrics có thể được xuất theo dạng cumulative hoặc delta. Cumulative mang giá trị tích lũy từ thời điểm bắt đầu của stream; delta mang phần thay đổi trong một khoảng thời gian. Một số backend chấp nhận cả hai, một số pipeline cần chuyển đổi. Các processor như cumulative-to-delta phải nhớ điểm đo trước đó để tính chênh lệch. Vì vậy, mọi điểm đo của cùng stream cần đến cùng processor instance theo đúng thứ tự, hoặc hệ thống phải có cơ chế state sharing phù hợp.

Bài này giải thích cumulative và delta temporality, metric stream identity, các processor có trạng thái, affinity khi load balancing, cách dùng consistent hashing giữa Collector agent và gateway, ảnh hưởng của scale/restart/rebalance, sharding Prometheus scrape và cách kiểm thử tính liên tục của metrics.

## Vì sao phân chia tải metrics cần giữ trạng thái?

Collector stateless có thể nhận một record, xử lý độc lập rồi chuyển tiếp. Nhưng một số phép xử lý metrics cần so sánh điểm hiện tại với điểm trước đó. Ví dụ, để chuyển cumulative counter thành delta, processor phải nhớ giá trị cumulative trước của đúng metric stream.

~~~mermaid
flowchart LR
    A["Metric stream từ một JVM"] --> B["Load balancer"]
    B --> C["Collector gateway A"]
    B --> D["Collector gateway B"]
    C --> E["State A"]
    D --> F["State B"]
    E --> G["Delta / cumulative conversion"]
    F --> G
~~~

Nếu điểm đầu của stream đến Collector A nhưng điểm kế tiếp đến Collector B, hai instance không có cùng lịch sử. Collector B không thể biết giá trị trước đó mà A đã nhận. Tùy processor và loại metric, điểm đầu có thể bị bỏ qua, được xem như điểm bắt đầu mới hoặc tạo kết quả không chính xác.

Yêu cầu cốt lõi là **affinity theo metric stream**: các điểm liên tiếp của một stream phải được gửi đến cùng instance có trạng thái. Affinity cần ổn định trong thời gian processor phải giữ lịch sử, đồng thời giữ thứ tự dữ liệu.

Không phải mọi metrics pipeline đều cần affinity. Nếu chỉ nhận và chuyển tiếp cumulative metrics đến backend hỗ trợ cumulative, Collector có thể xử lý từng batch độc lập hơn. Affinity trở nên quan trọng khi pipeline có phép chuyển đổi, tổng hợp hoặc dedup dựa trên lịch sử.

## Cumulative và delta temporality

Aggregation temporality mô tả cách một metric data point biểu diễn giá trị theo thời gian. Hai dạng phổ biến là cumulative và delta:

| Đặc điểm | Cumulative | Delta |
|---|---|---|
| Phạm vi giá trị | Tích lũy từ start time đến thời điểm kết thúc | Phần thay đổi trong một khoảng thời gian |
| Điểm đo kế tiếp | Thường tăng hoặc giữ nguyên với monotonic sum, trừ khi reset | Chỉ biểu diễn lượng phát sinh trong khoảng mới |
| Cần giữ lịch sử ở nơi nhận? | Backend có thể tính rate từ các điểm cumulative | Backend cần cộng/tổng hợp các khoảng delta phù hợp |
| Khi mất một điểm | Điểm sau vẫn chứa tổng tích lũy kể từ start time | Phần của khoảng bị mất có thể không khôi phục được |
| Chuyển đổi | Cần lưu điểm trước để tính delta | Cần state để tái tạo cumulative |

Ví dụ một counter đếm số đơn hàng:

| Thời điểm | Cumulative | Delta trong khoảng |
|---|---:|---:|
| 10:00 | 120 | Chưa tính được nếu chưa có baseline trước đó |
| 10:01 | 128 | 8 |
| 10:02 | 135 | 7 |
| 10:03 | 141 | 6 |

Cumulative cho biết tổng từ thời điểm bắt đầu; delta cho biết số đơn hàng mới trong từng khoảng. Không cộng các giá trị cumulative liên tiếp với nhau vì sẽ đếm lặp phần đã được cộng trước đó. Với delta, cần cộng các khoảng không chồng lấn để có tổng trong một cửa sổ thời gian.

### Start time và reset

Sum, Histogram và ExponentialHistogram data point có thể mang start time và end time. Start time giúp phân biệt một stream tiếp tục với stream mới hoặc counter reset. Gauge chỉ biểu diễn thời điểm đo và không dùng cặp thời gian này theo cùng semantics. Khi tiến trình khởi động lại, SDK có thể bắt đầu một stream mới với start time mới. Backend cần xử lý reset theo semantics của metric thay vì coi mọi lần giá trị giảm là lỗi.

Nếu một collector stateful nhận stream giữa chừng mà chưa từng thấy điểm cumulative trước đó, nó không có baseline để tính delta. Nếu start time thay đổi, processor cần nhận diện đó là một chu kỳ mới. Đây là lý do trạng thái và thứ tự nhận dữ liệu quan trọng.

### Metric nào có temporality?

Sum, Histogram và ExponentialHistogram có aggregation temporality trong mô hình metrics. Gauge biểu diễn giá trị tại thời điểm đo và không có cumulative/delta temporality theo cùng cách. Khi kiểm tra cấu hình, không áp dụng quy tắc chuyển đổi cumulative/delta cho mọi metric type.

## Metric stream identity

Affinity phải dựa trên một khóa ổn định để nhận diện đúng stream. Một metric stream thường được phân biệt bởi các thông tin như:

- Resource attributes.
- Instrumentation scope name/version.
- Metric name, type và unit.
- Data point attributes.
- Các đặc điểm aggregation liên quan.

Ví dụ, hai JVM cùng phát metric http.server.request.duration nhưng có service.instance.id khác nhau là hai nguồn stream độc lập. Nếu bỏ mất instance identity và backend gộp chúng thành cùng một series, dữ liệu có thể xung đột hoặc bị cộng sai tùy backend.

Resource thường chứa service.name, service.namespace, service.instance.id, môi trường, cluster và region. Với một tiến trình, các thuộc tính này thường ổn định trong suốt vòng đời chạy. service.instance.id cần phân biệt các instance đồng thời của cùng service.

Nếu load balancer chỉ hash service.name, mọi replica của một service có thể đi vào cùng một Collector. Cách này giữ affinity nhưng làm giảm khả năng phân tải giữa các instance. Hash theo Resource có thể phân phối các instance khác nhau trong khi giữ tất cả stream của cùng Resource trên cùng một gateway. Hãy xác minh routing key mà load balancing exporter hỗ trợ trong Collector version đang dùng.

## Processor nào cần trạng thái?

Các thao tác sau có thể cần trạng thái giữa các lần nhận dữ liệu:

| Thành phần hoặc thao tác | Trạng thái cần giữ | Vì sao cần affinity |
|---|---|---|
| Cumulative-to-delta conversion | Giá trị và thời điểm trước của từng metric stream | Phải so sánh điểm hiện tại với baseline đúng |
| Delta-to-cumulative conversion | Tổng tích lũy theo stream | Phải cộng các khoảng delta theo thứ tự |
| Stateful metric aggregation | Bộ tích lũy và cửa sổ theo stream/dimension | Các điểm của cùng nhóm phải gặp cùng state |
| Deduplication theo stream | Dấu vết điểm đã nhận hoặc sequence/time state | Các bản sao cần được so sánh trong cùng phạm vi state |
| Tail sampling cho traces | Các span thuộc một trace trong cửa sổ quyết định | Cần đưa toàn bộ trace đến cùng sampler |

Tên component, trạng thái hỗ trợ và chi tiết state có thể thay đổi theo Collector distribution/version. Ví dụ **cumulativetodelta** là processor dùng để chuyển cumulative sums/histograms sang delta và duy trì trạng thái cho các stream được xử lý. Kiểm tra tài liệu của đúng version, đặc biệt các metric type được hỗ trợ và hành vi với điểm đầu.

Tail sampling là ví dụ về affinity ở traces: routing theo Trace ID để tất cả span của trace đến cùng Collector. Với metrics, khóa affinity phải nhận diện metric stream, thường dựa trên Resource hoặc instance identity. Không dùng Trace ID làm khóa cho metrics vì một metric stream không thuộc về một trace duy nhất.

## Cumulative-to-delta cần baseline liên tục

Giả sử một JVM phát cumulative counter với các điểm 100, 108, 115. Processor cần tính:

- Delta thứ nhất: 108 - 100 = 8.
- Delta thứ hai: 115 - 108 = 7.

Nếu điểm 100 và 108 đến Collector A, còn 115 đến Collector B, B không có giá trị 108. B không thể tính delta thứ hai đúng. Nếu B xem 115 là baseline đầu tiên, điểm đó có thể bị bỏ qua; nếu coi 115 là delta, kết quả sẽ sai nghiêm trọng.

~~~mermaid
sequenceDiagram
    participant SDK as Java SDK
    participant LB as Load balancer
    participant A as Collector A
    participant B as Collector B
    SDK->>LB: Cumulative 100
    LB->>A: Cumulative 100
    A->>A: Lưu baseline 100
    SDK->>LB: Cumulative 108
    LB->>A: Cumulative 108
    A->>A: Delta = 8
    SDK->>LB: Cumulative 115
    LB->>B: Cumulative 115
    B->>B: Không có baseline 108
~~~

Ví dụ này minh họa việc mất affinity. Nếu dùng processor chuyển đổi stateful, cần đảm bảo cả ba điểm đến cùng processor instance. Không thể sửa lỗi này chỉ bằng cách tăng batch size; batching không thay thế state continuity.

## Kiến trúc agent và gateway Collector

Một mô hình thường dùng là Collector agent gần ứng dụng và một cụm Collector gateway:

~~~mermaid
flowchart TD
    A["Spring Boot instance A"] --> B["Local / node Collector"]
    C["Spring Boot instance B"] --> D["Local / node Collector"]
    E["Spring Boot instance C"] --> F["Local / node Collector"]
    B --> G["Consistent hashing by Resource"]
    D --> G
    F --> G
    G --> H["Gateway Collector 1"]
    G --> I["Gateway Collector 2"]
    G --> J["Gateway Collector 3"]
    H --> K["Stateful metrics processor"]
    I --> K
    J --> K
    K --> L["Metrics backend"]
~~~

Agent nhận dữ liệu từ ứng dụng trong phạm vi ổn định như sidecar hoặc node. Agent sau đó gửi metrics đến gateway bằng load balancing exporter có routing key ổn định. Gateway thực hiện processor cần state. Với mỗi Resource, consistent hashing đưa các điểm đo đến cùng gateway trong điều kiện membership của cụm không đổi.

Nếu không cần stateful conversion, ứng dụng có thể gửi OTLP đến Collector service load-balanced thông thường, miễn là backend xử lý được dữ liệu và mỗi stream không bị xung đột. Nhưng khi thêm processor có state, cần thiết kế lại đường đi để giữ affinity.

## Dùng load balancing exporter cho metric affinity

Collector Contrib có load balancing exporter hỗ trợ định tuyến dữ liệu đến một nhóm Collector downstream. Với metrics, routing key cần dựa trên Resource hoặc khóa ổn định phù hợp với metric stream. Ví dụ minh họa ở Collector agent:

~~~yaml
exporters:
  loadbalancing/metrics:
    routing_key: resource
    protocol:
      otlp:
        timeout: 5s
        tls:
          insecure: true
    resolver:
      static:
        hostnames:
          - otel-gateway-1:4317
          - otel-gateway-2:4317
          - otel-gateway-3:4317

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing/metrics]
~~~

Ví dụ dùng routing_key resource để hash Resource attributes. Các gateway phải có endpoint OTLP/gRPC tương ứng và cho phép kết nối từ agent. Cấu hình resolver và protocol phụ thuộc version của load balancing exporter; hãy kiểm tra component docs và validate bằng đúng binary.

Ở gateway, processor stateful được đặt sau receiver:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
  cumulativetodelta:
  batch:

exporters:
  otlphttp/metrics-backend:
    endpoint: https://metrics.example.net

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, cumulativetodelta, batch]
      exporters: [otlphttp/metrics-backend]
~~~

Đây là cấu hình minh họa vị trí processor; cần xác nhận processor có trong distribution, hỗ trợ loại metric đang gửi và backend nhận delta temporality. Nếu backend yêu cầu cumulative, không chuyển đổi sang delta trừ khi có bước chuyển đổi phù hợp hoặc backend chấp nhận delta.

### Chọn routing key

| Routing key | Hành vi khái quát | Khi cân nhắc |
|---|---|---|
| resource | Hash các Resource attributes | Giữ metric streams của cùng Resource trên một gateway và phân tán các instance khác nhau |
| service | Dựa trên service.name | Gom cùng service vào một gateway; đơn giản nhưng có thể tạo hotspot |
| traceID | Dựa trên Trace ID | Phù hợp traces và tail sampling, không phù hợp để nhận diện metric stream |

Danh sách routing key và cách hash phụ thuộc load balancing exporter version. Không giả định mọi lựa chọn đều hỗ trợ mọi signal. Với metrics, cần chọn khóa ổn định trong toàn bộ thời gian stateful processor cần lịch sử.

Nếu Resource thiếu service.instance.id và nhiều tiến trình có Resource giống nhau, các stream độc lập có thể bị hash vào cùng một gateway. Điều này không nhất thiết phá affinity nhưng có thể tạo va chạm series ở backend nếu identity không phân biệt. Bổ sung instance identity duy nhất và xác minh Resource trước khi scale.

## Vì sao Kubernetes Service round-robin chưa đủ?

Kubernetes Service hoặc load balancer L4 thường phân phối kết nối hoặc luồng mạng đến các pod. Với gRPC, một client channel có thể giữ kết nối lâu dài đến một gateway, khiến dữ liệu tạm thời có vẻ sticky. Tuy nhiên, khi kết nối được tạo lại, pod bị thay thế hoặc endpoint thay đổi, stream có thể chuyển sang instance khác.

Affinity theo connection không đồng nghĩa affinity theo metric stream. Một JVM có thể tạo nhiều kết nối; nhiều metric stream có thể đi qua cùng connection; khi reconnect, baseline trong processor phía sau không được chuyển theo kết nối. Nếu pipeline cần state, hãy dùng routing key ổn định thay vì dựa vào việc round-robin vô tình giữ một connection.

Có thể dùng consistent hashing ở lớp Collector agent/gateway hoặc một cơ chế sharding có hiểu biết về identity. Với triển khai Kubernetes, kiểm tra endpoint discovery, readiness, DNS resolver và hành vi khi pod scale up/down.

## Scale, rebalance và restart làm thay đổi state thế nào?

State của processor thường nằm trong bộ nhớ của Collector instance. Khi cụm thay đổi membership:

- Thêm gateway có thể làm một số Resource hash sang instance mới.
- Xóa gateway hoặc pod bị lỗi làm stream được gán lại.
- Restart gateway làm mất baseline trong bộ nhớ nếu processor không hỗ trợ persistence.
- Thay đổi routing key hoặc Resource attributes có thể chuyển stream sang instance khác.
- Thay đổi resolver hoặc thứ tự endpoint có thể làm thay đổi ring/hash mapping tùy implementation.

Consistent hashing giảm số lượng key bị chuyển khi membership thay đổi, nhưng không bảo đảm state được di chuyển. Khi stream chuyển sang instance mới, processor có thể cần xây dựng baseline lại. Với cumulative-to-delta, điểm đầu tiên trên instance mới thường không đủ thông tin để tính chênh lệch so với điểm trước khi chuyển.

Quy trình rollout nên:

1. Thay đổi từng phần nhỏ của gateway pool.
2. Dừng nhận stream mới ở instance sắp loại bỏ khi có cơ chế drain phù hợp.
3. Cho các batch đang xử lý hoàn tất và flush exporter.
4. Cập nhật resolver/membership có kiểm soát.
5. Theo dõi stream bị reset, điểm đầu bị bỏ qua và lỗi out-of-order.
6. Xác nhận dữ liệu ổn định trước khi tiếp tục thay đổi instance khác.

Drain giúp giảm mất dữ liệu đang nằm trong queue nhưng không tự chuyển state processor sang gateway mới. Nếu yêu cầu không được gián đoạn baseline, cần một kiến trúc có state persistence/sharing được hỗ trợ hoặc giữ stream trên cùng instance trong suốt vòng đời cần thiết.

## Prometheus scrape và sharding target

Metrics được thu thập bằng Prometheus scrape có một vấn đề khác: nếu nhiều Collector replica chạy cùng cấu hình scrape và cùng nhìn thấy một target, tất cả có thể scrape target đó. Khi các replica export về cùng backend, một metric series có thể bị gửi lặp.

Giải pháp thường dùng:

- Chia target rõ ràng giữa các Collector instance.
- Dùng Prometheus-compatible target allocator để phân công scrape targets.
- Đảm bảo mỗi target chỉ được scrape bởi số replica dự kiến.
- Nếu có HA pair cố ý scrape cùng target, cấu hình backend dedup theo cơ chế được hỗ trợ và phân biệt replica identity.
- Không xóa các label nhận diện replica trước khi backend có thể deduplicate.

Sharding scrape targets là phân công ai thu thập target nào; metric affinity là giữ các điểm liên tiếp của cùng stream ở cùng processor. Hai vấn đề có liên quan nhưng không giống nhau. Target allocator giúp tránh nhiều Collector cùng scrape một target, còn load balancing theo Resource giúp stream đã thu thập đi đến đúng gateway có state.

## Resource identity và tránh trùng series

Backend metrics thường xác định một time series bằng metric name cùng các dimensions/labels, trong đó Resource attributes có thể được chuyển thành labels. Nếu hai process độc lập phát cùng metric nhưng thiếu instance identity, backend có thể coi chúng là cùng một series.

Ví dụ hai replica:

| Resource | Metric | Ý nghĩa |
|---|---|---|
| service.name=orders, service.instance.id=pod-a | orders.processed=12 | Stream của replica A |
| service.name=orders, service.instance.id=pod-b | orders.processed=9 | Stream của replica B |

Khi truy vấn ở cấp service, backend có thể tổng hợp hai series theo service.name. Giữ instance identity ở dữ liệu lưu trữ giúp tránh xung đột và vẫn cho phép aggregate ở tầng query.

Không loại bỏ service.instance.id trước khi lưu chỉ để dashboard có ít series hơn. Nếu cần giảm cardinality, đánh giá dimension nào thực sự có giá trị, nhưng không gộp các nguồn độc lập có cùng tên metric vào một stream không phân biệt.

## Chọn temporality theo backend và pipeline

Trước khi chọn cumulative hay delta, kiểm tra:

- Backend nhận loại temporality nào?
- Exporter của SDK hoặc bridge có cấu hình temporality preference không?
- Collector có processor chuyển đổi tương ứng và có trong distribution không?
- Processor có hỗ trợ metric type đang phát không?
- Pipeline có đảm bảo affinity và thứ tự không?
- Khi restart hoặc rebalance, state được xử lý thế nào?

OpenTelemetry Java SDK OTLP metrics exporter có thể cung cấp lựa chọn temporality preference qua biến **OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE** hoặc system property tương ứng, với các giá trị như **cumulative**, **delta** và **lowmemory** tùy version. Ví dụ:

~~~bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
~~~

Giá trị mặc định và metric type chịu ảnh hưởng cần được kiểm tra trong tài liệu của SDK đang dùng. Cấu hình này chỉ áp dụng cho OTLP metrics exporter có hỗ trợ preference đó. Với Spring Boot/Micrometer, đường metrics có thể đi qua MeterRegistry và exporter khác; không giả định property của Java OTLP exporter điều khiển Micrometer registry.

Nếu backend hỗ trợ cumulative và không có nhu cầu chuyển đổi, giữ cumulative thường giảm yêu cầu stateful conversion ở Collector. Nếu backend yêu cầu delta, đặt conversion ở tầng có affinity ổn định. Nếu cần chuyển delta sang cumulative, bảo đảm state và thứ tự tương tự; không chia stream ngẫu nhiên qua nhiều processor.

## Theo dõi tình trạng stateful metrics

Khi vận hành cụm, theo dõi cả health của Collector và chất lượng dữ liệu:

- Số metric data points nhận và export theo từng instance.
- Export errors, refused data points và dropped data.
- Queue size, queue capacity và send latency.
- Số stream mới xuất hiện sau rollout hoặc restart.
- Dấu hiệu reset start time hoặc counter reset bất thường.
- Out-of-order samples và duplicate samples ở backend.
- Phân bố Resource/routing key giữa gateway instances.
- Tỷ lệ CPU/memory không cân bằng giữa các gateway.

Một gateway nhận phần lớn Resource có thể trở thành hotspot dù tổng số replica nhiều. Kiểm tra hash distribution và các service có nhiều metrics nhất. Nếu route theo service.name, mọi instance cùng service có thể dồn về một gateway; cân nhắc Resource routing khi cần phân tán theo instance.

## Kiểm thử affinity và tính liên tục

Tạo một metric counter có Resource identity cố định và gửi các điểm cumulative theo thứ tự. Ví dụ:

| Sequence | Resource identity | Cumulative value | Delta mong đợi |
|---|---|---:|---:|
| 1 | service=orders, instance=pod-a | 100 | Baseline |
| 2 | service=orders, instance=pod-a | 108 | 8 |
| 3 | service=orders, instance=pod-a | 115 | 7 |
| 4 | service=orders, instance=pod-b | 40 | Stream riêng/baseline |

Các bước:

1. Gửi toàn bộ điểm của pod-a qua cùng routing key và xác nhận chúng đến một gateway.
2. Kiểm tra delta sau conversion là 8 và 7.
3. Gửi stream pod-b với Resource identity khác và xác nhận được xử lý như stream độc lập.
4. Thử bỏ một điểm, gửi điểm out-of-order và quan sát processor/backend.
5. Restart gateway hoặc thay đổi membership trong môi trường test.
6. Xác nhận hành vi với điểm đầu sau khi stream được gán lại.
7. Kiểm tra không có duplicate series do nhiều Collector cùng scrape một target.
8. Đo phân bố tải và xác nhận không có gateway bị hotspot.

Không chỉ kiểm tra số điểm ở exporter. Truy vấn backend để so sánh timestamp, start time, temporality, Resource labels và giá trị sau tổng hợp.

## Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Delta đầu tiên sau khi chuyển gateway bị thiếu | Instance mới chưa có cumulative baseline | Kiểm tra routing affinity và state của cumulative-to-delta |
| Counter bị reset sau rollout | Stateful processor mất state hoặc stream đổi gateway | So sánh start time, gateway identity và thời điểm rollout |
| Giá trị metric tăng gấp đôi | Nhiều Collector scrape cùng target hoặc duplicate stream | Kiểm tra target assignment, Resource và backend labels |
| Metrics của một service dồn vào một gateway | Routing key chỉ dùng service.name | Kiểm tra hash key; cân nhắc Resource/instance affinity |
| Delta âm hoặc bất thường | Điểm out-of-order, reset hoặc stream bị trộn | Kiểm tra timestamps, start time và series identity |
| Gateway mới nhận stream nhưng không có baseline | Consistent hash remap key khi membership đổi | Kiểm tra ring/resolver và rollout events |
| Backend báo out-of-order samples | Nhiều collector gửi cùng series hoặc thứ tự bị đảo | Kiểm tra scrape duplication, retry và concurrent paths |
| Một metric series gộp nhiều replica | Resource thiếu service.instance.id hoặc label bị loại | Kiểm tra Resource trước/sau exporter |
| Collector CPU/memory lệch lớn | Phân bố Resource hash không đều hoặc một service quá lớn | Kiểm tra routing distribution và stream volume |
| Tail sampling thiếu span trong trace | Trace được route đến nhiều gateway khác nhau | Dùng Trace ID affinity cho traces, tách với metrics routing |

## Checklist triển khai

- Xác định backend mong muốn cumulative hay delta cho từng metric type.
- Xác định processor nào giữ state và stream identity mà nó dùng.
- Chọn routing key ổn định cho toàn bộ thời gian processor cần lịch sử.
- Giữ Resource attributes và service.instance.id đầy đủ, duy nhất.
- Đặt stateful processor ở tầng Collector nhận stream đã được affinity.
- Dùng consistent hashing hoặc cơ chế sharding phù hợp thay cho round-robin ngẫu nhiên.
- Tách routing key cho traces và metrics; traceID phù hợp tail sampling, Resource/instance identity phù hợp metric streams.
- Kiểm tra membership changes, restart, drain và state reset.
- Shard Prometheus scrape targets để tránh nhiều Collector cùng scrape một target ngoài chủ đích.
- Kiểm tra temporality, start time, ordering, duplicate và out-of-order samples tại backend.
- Theo dõi queue, exporter errors, dropped data và phân bố tải.
- Kiểm thử scale up/down và restart trong staging trước production.

Cumulative metrics chứa tổng giá trị từ start time nên có thể được backend xử lý mà không cần Collector tính chênh lệch, trong khi delta metrics biểu diễn phần thay đổi của từng khoảng. Khi pipeline dùng processor stateful để chuyển đổi hoặc tổng hợp, các điểm của cùng metric stream phải có affinity và thứ tự ổn định. Phân phối theo Resource/instance identity bằng consistent hashing, kiểm soát scrape sharding và lập kế hoạch cho restart/rebalance giúp cụm Collector mở rộng mà vẫn giữ tính liên tục và độ chính xác của metrics.
