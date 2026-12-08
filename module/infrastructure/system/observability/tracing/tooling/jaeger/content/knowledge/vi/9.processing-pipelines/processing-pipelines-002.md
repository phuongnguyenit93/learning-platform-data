# Thứ tự processor và ảnh hưởng đến dữ liệu được lưu

## Mục tiêu

Jaeger v2 dùng mô hình pipeline của OpenTelemetry Collector để tiếp nhận, xử lý và ghi trace. Một traces pipeline thường nối receiver OTLP với một chuỗi processor rồi chuyển dữ liệu tới storage exporter. Các processor có thể bổ sung resource attributes, chuẩn hóa span attributes, lọc dữ liệu, sampling, giới hạn bộ nhớ hoặc gom batch. Thứ tự của chúng quyết định processor sau nhìn thấy dữ liệu nào và Jaeger cuối cùng lưu được những span nào.

Một pipeline không chỉ là danh sách component. Nó là chuỗi biến đổi dữ liệu có thứ tự. Nếu filter chạy trước khi thêm attribute, filter không thể dựa trên attribute mới đó. Nếu filter loại span lỗi trước tail sampler, tail sampler sẽ không còn thấy span lỗi để giữ trace. Nếu batch chạy trước tail sampling, các span của cùng trace có thể đến tail sampler qua những lô khác nhau và làm việc ra quyết định khó hơn.

Sau bài học, bạn có thể:

- Mô tả đường đi receiver → processors → exporter trong Jaeger v2.
- Đọc thứ tự processor trong `service.pipelines.traces` và dự đoán tác động.
- Phân biệt resource attributes, span attributes, filter, sampling và batch.
- Chọn vị trí phù hợp cho memory limiter, enrichment, filter, tail sampling và batch.
- Giải thích vì sao trace lưu trong Jaeger có thể thiếu span hoặc khác dữ liệu ứng dụng gửi.
- Kiểm chứng thay đổi pipeline bằng trace mẫu, log và metric trước/sau xử lý.

## Dữ liệu đi qua pipeline như thế nào?

Trong cấu hình OpenTelemetry Collector, pipeline traces khai báo receiver, processor và exporter. Receiver tạo dữ liệu đầu vào. Các processor được áp dụng lần lượt theo thứ tự trong danh sách. Exporter cuối cùng nhận kết quả sau khi tất cả processor hoàn tất.

```mermaid
flowchart LR
    A[Ứng dụng OpenTelemetry] -->|OTLP| B[OTLP receiver]
    B --> C[Memory limiter]
    C --> D[Resource / attributes]
    D --> E[Filter / sampling]
    E --> F[Batch processor]
    F --> G[Jaeger storage exporter]
    G --> H[(Trace storage)]
    H --> I[Jaeger Query và UI]
```

Sơ đồ thể hiện một thứ tự minh họa. Pipeline thực tế phải phù hợp với mục tiêu xử lý, component có trong Jaeger binary và đặc tính của storage backend. Jaeger v2 không tự động áp dụng mọi processor có trong một OpenTelemetry Collector distribution khác; hãy xác nhận component được đóng gói và cấu hình của đúng phiên bản đang chạy.

Một pipeline có thể dùng nhiều processor cùng loại với các tên instance khác nhau, ví dụ `attributes/add_environment` và `attributes/normalize_http`. Phần trước dấu `/` là loại component, phần sau là tên instance. Cả hai instance cần được khai báo trong `processors` và được tham chiếu đúng thứ tự trong pipeline.

Ví dụ cấu trúc cơ bản:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Danh sách `processors` có thứ tự thực thi. Không nên sắp xếp theo alphabet hoặc theo thứ tự file YAML; thứ tự trong pipeline mới quyết định luồng dữ liệu. Cùng một processor được khai báo trong file nhưng không xuất hiện trong pipeline sẽ không tham gia xử lý dữ liệu của pipeline đó.

## Vì sao thứ tự processor quan trọng?

Mỗi processor có thể đọc dữ liệu đầu vào, thay đổi dữ liệu, loại bỏ một phần dữ liệu hoặc trì hoãn dữ liệu trước khi chuyển tiếp. Processor kế tiếp nhận kết quả đã được xử lý bởi processor trước.

| Processor | Tác động chính | Hệ quả phụ thuộc thứ tự |
|---|---|---|
| `memory_limiter` | Bảo vệ tiến trình trước áp lực bộ nhớ | Nên đặt sớm để hạn chế dữ liệu trước các bước tốn bộ nhớ |
| `resource` | Thêm, sửa hoặc xóa resource attributes | Chạy trước filter/sampling nếu các bước đó cần thuộc tính resource mới |
| `attributes` | Sửa span attributes | Chạy trước filter nếu filter dựa vào các attribute được chuẩn hóa |
| `filter` | Loại span hoặc dữ liệu thỏa điều kiện | Chạy trước sampling có thể làm sampling mất tín hiệu; chạy sau sampling có thể làm trace còn thiếu span |
| `tail_sampling` | Quyết định giữ trace sau khi quan sát các span | Cần nhận được các span cần thiết của trace trước khi ra quyết định |
| `batch` | Gom dữ liệu thành batch để gửi downstream | Thường đặt gần cuối pipeline; đặc biệt đặt sau tail sampling |

Thứ tự hợp lý phụ thuộc mục tiêu:

- Nếu muốn filter dựa trên `deployment.environment.name` do pipeline thêm, resource processor phải chạy trước filter.
- Nếu muốn giữ trace có lỗi, không được loại span lỗi trước khi tail sampler đánh giá chính sách lỗi.
- Nếu muốn batch giảm overhead exporter, batch thường chạy sau các bước biến đổi và sampling.
- Nếu filter loại span cha hoặc span con, trace hiển thị trong Jaeger có thể bị đứt dù các span còn lại được lưu thành công.

## Phân biệt resource attributes và span attributes

Resource attributes mô tả nguồn tạo telemetry, thường là service hoặc tiến trình: `service.name`, `service.version`, `deployment.environment.name`, `service.namespace`, `k8s.namespace.name` hoặc `cloud.region`. Các span cùng resource chia sẻ tập thuộc tính này.

Span attributes mô tả một operation cụ thể: `http.request.method`, `http.route`, `http.response.status_code`, `db.system.name` hoặc thuộc tính nghiệp vụ đã được kiểm soát. Một trace có thể chứa nhiều span với attributes khác nhau nhưng cùng resource.

Trong Jaeger, `service.name` có vai trò đặc biệt vì nó được dùng để nhóm span thành service trong truy vấn và giao diện. Nếu processor ghi đè `service.name` sai hoặc đặt một giá trị động khác nhau cho từng request, kết quả tìm kiếm và dependency view sẽ bị phân mảnh. Không dùng request ID, pod UID hoặc user ID làm tên service.

Ví dụ thêm môi trường vào resource:

```yaml
processors:
  resource/add_environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
```

Ví dụ chuẩn hóa một span attribute:

```yaml
processors:
  attributes/normalize_http:
    actions:
      - key: http.route
        action: upsert
        value: /orders/{orderId}
```

Ví dụ trên minh họa cấu trúc component. Trong thực tế, chỉ gán một route chuẩn hóa nếu processor có đủ dữ liệu để xác định route đúng; không gán cùng một route cho mọi span HTTP. Dùng `upsert` sẽ thêm attribute nếu chưa có và cập nhật nếu đã tồn tại, vì vậy cần hiểu rõ có đang ghi đè giá trị do instrumentation tạo ra hay không.

Nếu filter hoặc tail sampler dựa trên resource attributes, hãy bảo đảm các thuộc tính đó được thêm trước bước ra quyết định. Nếu dùng `service.name` để lọc, xác nhận nó đã được SDK gửi đúng hoặc được resource processor chuẩn hóa trước đó.

## Enrichment trước filter: một ví dụ

Giả sử ứng dụng gửi resource có `service.name` nhưng không gắn `deployment.environment.name`. Pipeline cần thêm environment rồi chỉ nhận trace từ môi trường production.

```yaml
processors:
  resource/set_environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert

  filter/keep_production:
    error_mode: ignore
    traces:
      span:
        - 'resource.attributes["deployment.environment.name"] != "production"'

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/set_environment, filter/keep_production, batch]
      exporters: [jaeger_storage_exporter]
```

Với thứ tự này, filter nhìn thấy resource attribute đã được thêm và loại span không thuộc production. Nếu đảo hai processor, filter sẽ đánh giá dữ liệu trước khi có environment attribute; kết quả có thể khác hoàn toàn. Biểu thức filter là OTTL và cần được kiểm tra theo schema của filter processor có trong bản phân phối.

Lưu ý: ví dụ này chỉ phù hợp khi mọi dữ liệu đi vào pipeline thực sự thuộc production hoặc khi pipeline đã được tách theo môi trường. Nếu gán `production` cho mọi span mà không xác minh nguồn, filter không còn phân loại dữ liệu thực mà chỉ đóng dấu giả. Trong hệ thống nhiều môi trường, lấy environment từ resource đáng tin cậy của SDK, Kubernetes metadata hoặc một gateway đã xác thực nguồn dữ liệu.

## Filter làm thay đổi những gì được lưu

Filter processor có thể loại span dựa trên resource, span attributes, span name, status hoặc các điều kiện OTTL được hỗ trợ. Một span bị filter loại sẽ không tới exporter của pipeline đó. Vì Jaeger chỉ truy vấn dữ liệu đã ghi, span bị loại không thể xuất hiện trong UI.

Ví dụ loại các health-check span:

```yaml
processors:
  filter/drop_health_checks:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
        - 'attributes["url.path"] == "/ready"'
```

Các điều kiện trong cùng danh sách span filter được dùng như điều kiện loại. Cần xác minh tên attribute thực tế từ instrumentation; `http.route` thường là route template, còn `url.path` có thể chứa path cụ thể. Nếu ứng dụng không gửi attribute đó, điều kiện sẽ không khớp như mong đợi.

Filter span riêng lẻ có thể làm trace thiếu một phần. Ví dụ loại span server của `/health` nhưng vẫn giữ client span gọi endpoint đó có thể để lại một cạnh không có đích hiển thị. Nếu muốn loại toàn bộ trace theo tiêu chí, cần thiết kế điều kiện ở mức trace hoặc sampling phù hợp thay vì xóa tùy tiện từng span.

`error_mode: ignore` điều khiển cách processor xử lý lỗi khi đánh giá biểu thức; nó không có nghĩa “bỏ qua filter” hoặc “giữ mọi span lỗi”. Chọn error mode theo yêu cầu an toàn dữ liệu và giám sát lỗi OTTL. Không đặt điều kiện phức tạp mà không có kiểm thử trên payload mẫu.

### Hậu quả khi filter đặt sai vị trí

| Thứ tự | Kết quả có thể xảy ra |
|---|---|
| Enrichment → Filter | Filter có thể dùng metadata vừa được thêm |
| Filter → Enrichment | Span bị loại trước khi enrichment chạy; dữ liệu còn lại mới được thêm metadata |
| Filter → Tail sampling | Tail sampler không nhìn thấy span đã bị loại, kể cả span lỗi dùng làm tín hiệu |
| Tail sampling → Filter | Tail sampler ra quyết định trên trace đầy đủ hơn, nhưng filter sau đó vẫn có thể làm trace đã chọn bị thiếu span |
| Filter trước batch | Chỉ dữ liệu còn lại mới được gom batch và export |

## Sampling và vị trí của tail sampling

Head sampling thường diễn ra tại SDK trước khi span được gửi tới Jaeger. Khi SDK quyết định không sample một trace, các span có thể không được export tới receiver. Pipeline phía Jaeger không thể giữ lại span mà nó chưa nhận.

Tail sampling diễn ra ở Collector sau khi các span đến. Processor có thể đợi quan sát trace rồi quyết định giữ trace dựa trên lỗi, latency, attributes hoặc xác suất. Cách này phù hợp khi muốn ưu tiên trace chậm hoặc lỗi, nhưng cần bộ nhớ, thời gian chờ và phân phối đúng các span của cùng trace tới cùng một sampler instance.

Ví dụ khái niệm về thứ tự:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/set_environment, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
```

Tail sampling processor phải được cấu hình riêng với các policy cần dùng; đoạn YAML chỉ minh họa vị trí tương đối. Đặt batch sau tail sampling là quy tắc quan trọng vì tail sampler cần quan sát span trước khi quyết định. Nếu batch processor đặt trước, việc chia span thành các batch có thể làm chậm hoặc làm sai giả định về trace hoàn chỉnh của sampling processor.

Trong môi trường nhiều replica, tail sampling cần bảo đảm tất cả span có cùng Trace ID được định tuyến tới cùng instance có trạng thái. Nếu một phần span tới replica A và phần khác tới replica B, mỗi instance có thể ra quyết định dựa trên trace không đầy đủ. Thường cần một lớp load balancing có routing theo Trace ID trước tail sampler. Hãy xác minh các component routing và tail sampling có trong Jaeger/Collector distribution đang triển khai.

Nếu filter đặt trước tail sampling, mọi span bị loại không thể được dùng làm tín hiệu sampling. Ví dụ policy giữ trace có `StatusCode=ERROR` sẽ không hoạt động như mong đợi nếu processor trước đó đã loại span lỗi. Nếu filter đặt sau tail sampling, trace được chọn vẫn có thể mất span bị filter, nên kết quả trong Jaeger không còn phản ánh nguyên vẹn trace mà sampler đã đánh giá.

## Batch và memory limiter

### Memory limiter đặt sớm

Memory limiter theo dõi mức sử dụng bộ nhớ của tiến trình và có thể từ chối dữ liệu mới hoặc kích hoạt backpressure khi vượt ngưỡng. Đặt nó sớm trong pipeline để hạn chế dữ liệu trước các processor có thể giữ hoặc tạo thêm dữ liệu trong bộ nhớ.

Ví dụ:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256
```

Các giá trị phải dựa trên memory limit của container/pod, heap hoặc RSS thực tế và bộ nhớ cần cho storage exporter. `limit_mib` không nên đặt cao hơn nhiều so với giới hạn container; nếu tiến trình bị OOM kill trước khi limiter phản ứng, processor không thể bảo vệ dữ liệu. Memory limiter có thể từ chối một phần dữ liệu để giữ tiến trình hoạt động, vì vậy cần theo dõi refused spans và retry/backpressure ở client.

### Batch thường đặt cuối

Batch processor gom span trước khi gửi tới exporter, giảm số lần gọi downstream và tăng hiệu quả truyền/ghi. Nó thường đặt sau các processor enrichment, filter và sampling để dữ liệu được quyết định trước khi gom batch.

```yaml
processors:
  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024
```

`send_batch_size` là ngưỡng kích hoạt gửi batch, không phải giới hạn cứng. `send_batch_max_size` đặt giới hạn tối đa số span trong batch. `timeout` buộc gửi batch khi lưu lượng thấp. Tăng batch có thể giảm overhead nhưng tăng độ trễ chờ, bộ nhớ và kích thước request gửi exporter.

Một số exporter như Jaeger storage exporter còn có batching và queue riêng. Không nên bật nhiều lớp batching mà không hiểu tác động tổng thể. Đặc biệt, cấu hình durability của `jaeger_storage_exporter` có thể yêu cầu không dùng Collector batch processor. Hãy làm theo hướng dẫn delivery guarantees của Jaeger v2 cho đúng kiểu storage và chế độ queue; không sao chép pipeline mẫu từ Collector khác mà bỏ qua ngữ nghĩa xác nhận ghi.

## Ví dụ pipeline tổng hợp

Ví dụ sau minh họa một pipeline có memory limiter, thêm resource attribute, chuẩn hóa span attribute, lọc health check và batch trước storage exporter. Giả sử `jaeger_storage` extension và backend `primary` đã được khai báo ở phần cấu hình storage.

```yaml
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
    spike_limit_mib: 256

  resource/add_environment:
    attributes:
      - key: deployment.environment.name
        value: staging
        action: upsert

  attributes/normalize_route:
    actions:
      - key: app.component
        action: upsert
        value: checkout

  filter/drop_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'

  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/add_environment, attributes/normalize_route, filter/drop_health, batch]
      exporters: [jaeger_storage_exporter]
```

Đọc pipeline theo thứ tự:

1. OTLP receiver nhận span từ SDK hoặc Collector upstream.
2. Memory limiter bảo vệ tiến trình trước áp lực bộ nhớ.
3. Resource processor thêm `deployment.environment.name=staging`.
4. Attributes processor thêm `app.component=checkout` vào span.
5. Filter loại span health check dựa trên `http.route`.
6. Batch gom các span còn lại trước exporter.
7. Jaeger storage exporter ghi dữ liệu vào backend `primary`.

Đây là cấu hình minh họa để học thứ tự, không phải policy dùng chung cho mọi môi trường. Trong triển khai thực tế, không gán `staging` cho tất cả dữ liệu nếu receiver nhận nhiều môi trường. Không thêm `app.component=checkout` cho mọi span nếu pipeline nhận nhiều service. Tách pipeline theo nguồn hoặc dùng attributes đáng tin cậy để enrichment đúng đối tượng. Xác minh các component processor có trong Jaeger binary cụ thể trước khi chạy.

## Pipeline khác nhau có thể lưu dữ liệu khác nhau

Một receiver có thể được dùng trong nhiều pipeline traces độc lập. Mỗi pipeline có danh sách processor và exporter riêng. Dữ liệu gửi vào receiver có thể được chuyển tới các pipeline tùy cấu hình; mỗi pipeline xử lý bản dữ liệu theo chuỗi processor riêng. Điều này hữu ích khi cần một đường lưu trace đầy đủ cho điều tra và một đường khác lọc hoặc biến đổi cho mục đích khác, nhưng làm tăng tải và cần tránh ghi trùng ngoài ý muốn.

Ví dụ về mặt khái niệm:

```yaml
service:
  pipelines:
    traces/full:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]

    traces/filtered:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_health, batch]
      exporters: [secondary_exporter]
```

Tên pipeline có thể có suffix để tạo nhiều pipeline cùng signal. Tuy nhiên, exporter và backend thứ hai phải được khai báo và hỗ trợ trong distribution. Không tạo hai pipeline cùng ghi vào một backend nếu không có chủ đích, vì có thể tạo dữ liệu trùng hoặc làm tăng chi phí.

## Kiểm chứng tác động của thứ tự

Trước khi đưa processor mới vào production, tạo một tập trace kiểm thử có các trường hợp khác nhau:

- Một trace thành công với route thông thường.
- Một trace có span status ERROR.
- Một trace chậm vượt ngưỡng latency dự kiến.
- Một trace có health-check span.
- Một trace có resource attributes đầy đủ và một trace thiếu environment.

Gửi cùng tập dữ liệu qua các cấu hình pipeline khác nhau trong staging. Với mỗi cấu hình, ghi lại số span nhận, số span bị filter, số trace được sampling giữ lại, số span export và số span có thể truy vấn trong Jaeger.

| Thử nghiệm | Thứ tự A | Thứ tự B | Điều cần quan sát |
|---|---|---|---|
| Filter theo environment | Resource → Filter | Filter → Resource | Filter có thấy attribute được thêm không |
| Tail sampling trace lỗi | Filter → Tail sampling | Tail sampling → Filter | Policy có còn nhìn thấy span lỗi không |
| Batch và tail sampling | Batch → Tail sampling | Tail sampling → Batch | Sampler có nhận đủ span và ra quyết định đúng không |
| Filter health span | Filter → Batch | Batch → Filter | Số span gửi exporter và trace có bị thiếu span không |

Không chỉ so sánh số trace. Mở một vài trace đại diện và kiểm tra span cha con, status, attributes, events, resource và links. Một pipeline có thể giữ đúng số trace nhưng loại mất span quan trọng khiến trace không còn đủ ngữ cảnh điều tra.

## Chẩn đoán khi dữ liệu lưu khác dữ liệu gửi

| Triệu chứng trong Jaeger | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Thiếu toàn bộ trace của một môi trường | Filter chạy trước enrichment hoặc environment attribute sai | Kiểm tra thứ tự resource processor và điều kiện OTTL |
| Trace có nhưng thiếu span health hoặc dependency | Filter loại span theo route/name/status | Kiểm tra filter conditions và trace gốc từ SDK |
| Trace lỗi không được giữ | Filter trước tail sampling loại span lỗi hoặc sampler policy sai | Kiểm tra thứ tự filter/tail sampler và policy |
| Trace được giữ nhưng thiếu một số span | Filter sau sampling, head sampling upstream hoặc export lỗi | So sánh dữ liệu đầu vào và đầu ra ở từng bước |
| `service.name` bị phân mảnh | Resource processor ghi đè hoặc thêm giá trị không ổn định | Kiểm tra resource attributes trước/sau enrichment |
| Collector tăng memory hoặc OOM | Batch/queue lớn, tail sampling buffer hoặc lưu lượng vượt capacity | Kiểm tra memory limiter, batch, tail sampler và queue |
| Exporter ghi ít hơn receiver nhận | Processor loại span hoặc exporter/storage gặp lỗi | Kiểm tra drop/refused counters, exporter errors và storage latency |
| Trace không đầy đủ khi scale tail sampler | Span cùng Trace ID tới nhiều replica | Kiểm tra routing theo Trace ID và load-balancing layer |

Quy trình khoanh vùng:

1. Xác nhận SDK đã gửi trace và OTLP receiver đã nhận.
2. Kiểm tra thứ tự processor đúng như `service.pipelines.traces`.
3. Kiểm tra cấu hình và log của từng processor, đặc biệt filter và sampling.
4. Đối chiếu số span vào/ra processor bằng metric telemetry của Collector.
5. Kiểm tra exporter queue, lỗi ghi và storage backend.
6. Tìm trace trong Jaeger bằng Trace ID, service và time range phù hợp.
7. Mở JSON hoặc span details để xác định thuộc tính nào đã bị thay đổi hoặc span nào bị thiếu.

Metric và tên counter cụ thể phụ thuộc component/version. Hãy khám phá metrics endpoint của Jaeger v2 đang chạy thay vì giả định mọi distribution phát cùng tên metric.

## Nguyên tắc thiết kế pipeline

- Đặt memory limiter sớm để bảo vệ tiến trình.
- Làm giàu và chuẩn hóa resource/span attributes trước các processor phụ thuộc vào chúng.
- Đặt filter sau khi đã có đủ metadata cần dùng cho điều kiện lọc.
- Đừng loại span lỗi hoặc span quan trọng trước khi tail sampler đánh giá trace.
- Đặt tail sampling trước batch processor và định tuyến các span cùng Trace ID tới cùng sampler instance.
- Đặt batch gần cuối để gom dữ liệu đã được biến đổi và chọn lọc.
- Hiểu queue/batch tích hợp trong exporter và yêu cầu durability của Jaeger v2.
- Theo dõi số span bị loại, refused data, queue, memory, export error và storage write latency.
- Kiểm thử thứ tự bằng trace mẫu trước khi áp dụng vào production.

## Checklist review

- [ ] Receiver và exporter được nối trong đúng traces pipeline.
- [ ] Danh sách processor trong pipeline có thứ tự rõ ràng và được review.
- [ ] Memory limiter chạy trước các bước giữ hoặc biến đổi nhiều dữ liệu.
- [ ] Resource attributes được thêm trước filter/sampling nếu policy cần dùng chúng.
- [ ] `service.name` ổn định và không bị ghi đè sai.
- [ ] Filter có điều kiện dựa trên attributes thực sự tồn tại trong span.
- [ ] Đã đánh giá ảnh hưởng của filter tới quan hệ cha con và trace completeness.
- [ ] Tail sampling nhìn thấy các span cần thiết và được route theo Trace ID khi scale.
- [ ] Batch nằm sau tail sampling và phù hợp với exporter/storage durability mode.
- [ ] Đã kiểm thử trace thành công, lỗi, chậm và health check.
- [ ] Đã so sánh số span trước/sau processor và xác nhận dữ liệu trong Jaeger.
- [ ] Component processor tồn tại trong Jaeger binary đang triển khai.

## Nguyên tắc ghi nhớ

Processor chạy theo thứ tự khai báo trong traces pipeline; kết quả của bước trước là đầu vào của bước sau. Enrichment phải chạy trước filter nếu filter cần metadata mới. Filter có thể làm trace thiếu span. Tail sampling cần nhìn thấy các span quan trọng và thường đặt trước batch. Memory limiter bảo vệ pipeline từ sớm, còn batch thường nằm gần exporter. Hãy kiểm tra dữ liệu trước/sau từng bước để biết chính xác vì sao Jaeger lưu một tập span khác với dữ liệu ứng dụng đã tạo.

## Tài liệu tham khảo

- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — khai báo receiver, processor, exporter và traces pipeline.
- [OpenTelemetry Collector Configuration](https://opentelemetry.io/docs/collector/configuration/) — cấu trúc component và thứ tự pipeline.
- [OpenTelemetry Collector Processors](https://opentelemetry.io/docs/collector/components/processor/) — memory limiter, attributes, resource, filter, batch và sampling processors.
- [OpenTelemetry Filter Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/filterprocessor) — điều kiện OTTL và hành vi loại span.
- [OpenTelemetry Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor) — policy, buffering và yêu cầu định tuyến trace.
- [Jaeger Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/) — tương tác giữa pipeline, batching và storage exporter.
