# Thành phần đã khai báo nhưng chưa được kích hoạt trong service

Trong OpenTelemetry Collector, khai báo một receiver, processor, exporter, connector hoặc extension ở cấp cao nhất chưa có nghĩa là component đó sẽ chạy. Collector cần biết component nào tham gia vào cấu hình đang hoạt động thông qua phần `service`. Receivers, processors và exporters được kích hoạt khi được tham chiếu trong `service.pipelines`; extensions được kích hoạt trong `service.extensions`. Connector còn cần được nối ở cả pipeline nguồn và pipeline đích.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot thường gửi telemetry đến Collector qua OTLP. Nếu receiver đã khai báo nhưng không được pipeline sử dụng, ứng dụng có thể kết nối không thành công. Nếu exporter không được tham chiếu, telemetry có thể được nhận nhưng không đi đến backend. Bài này hướng dẫn đọc component graph, nhận diện khai báo mồ côi, sửa các tham chiếu thiếu và xác minh cấu hình thực sự được kích hoạt.

## 1. Khai báo component và kích hoạt component là hai việc khác nhau

Collector YAML có các nhóm khai báo component ở cấp cao nhất và phần `service` để lắp ghép chúng thành cấu hình thực thi.

```yaml
receivers:
  otlp:
    protocols:
      grpc:

processors:
  batch:

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

Trong ví dụ, ba component được khai báo và đều được kích hoạt vì ID của chúng xuất hiện trong pipeline `traces`:

- `otlp` được kích hoạt bởi `receivers: [otlp]`.
- `batch` được kích hoạt bởi `processors: [batch]`.
- `otlp/backend` được kích hoạt bởi `exporters: [otlp/backend]`.

Nếu bỏ phần `service.pipelines`, các khai báo top-level không tự tạo thành một luồng nhận và gửi telemetry. Cấu hình có thể vẫn là YAML hợp lệ về cú pháp, nhưng không tạo ra pipeline mong muốn.

```mermaid
flowchart TD
    A[Top-level component declarations] --> B{Referenced by service?}
    B -->|Yes| C[Included in active component graph]
    B -->|No| D[Declared but unused]
    C --> E[Collector starts component for pipeline/service]
    D --> F[No intended data flow from this declaration]
```

Không nên đánh đồng “YAML parse được” với “telemetry đang đi qua component”. Cần kiểm tra cả khai báo lẫn tham chiếu.

## 2. Component ID phải khớp chính xác

Component được tham chiếu bằng ID. ID thường có dạng `type` hoặc `type/name`:

| Khai báo top-level | Component ID được tham chiếu |
|---|---|
| `receivers: otlp:` | `otlp` |
| `receivers: otlp/edge:` | `otlp/edge` |
| `processors: batch:` | `batch` |
| `processors: resource/add-env:` | `resource/add-env` |
| `exporters: otlp/backend:` | `otlp/backend` |
| `connectors: spanmetrics:` | `spanmetrics` |
| `extensions: health_check:` | `health_check` |

Tên sau dấu `/` là tên instance tùy chỉnh của component type. Ví dụ `otlp/backend` vẫn là exporter loại `otlp`, còn `backend` là tên instance. Pipeline phải tham chiếu toàn bộ ID, không chỉ component type.

Ví dụ khai báo hai receiver OTLP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

  otlp/edge:
    protocols:
      grpc:
        endpoint: 0.0.0.0:14317
```

Nếu pipeline cần nhận từ receiver thứ hai, phải ghi `otlp/edge`. Tham chiếu `otlp` sẽ kích hoạt receiver đầu tiên, không tự động chọn receiver có tên gần giống.

## 3. Receivers phải được tham chiếu trong pipeline

Receiver chỉ nhận dữ liệu cho những pipeline signal tham chiếu nó. Một receiver OTLP có thể phục vụ traces, metrics và logs, nhưng từng signal cần pipeline tương ứng.

### 3.1. Ví dụ receiver đã khai báo nhưng không hoạt động

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces:
      receivers: [jaeger]
      processors: [batch]
      exporters: [otlp/backend]
```

Ở đây `otlp` đã khai báo nhưng pipeline lại tham chiếu `jaeger`. Nếu `jaeger` không được khai báo ở nơi khác, cấu hình có thể thất bại khi validate hoặc khởi động vì tham chiếu không tồn tại. Nếu `jaeger` là receiver khác có tồn tại, Collector sẽ dùng receiver đó và `otlp` vẫn không được sử dụng.

Sửa bằng cách tham chiếu đúng receiver:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

Nếu cần nhận cả OTLP và Jaeger, cả hai receiver phải được khai báo và liệt kê trong pipeline, đồng thời phải có cấu hình protocol tương ứng.

### 3.2. Một receiver có thể phục vụ nhiều signal pipeline

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]

    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]

    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

Receiver `otlp` được dùng trong cả ba pipeline. Mỗi signal có luồng xử lý riêng. Nếu chỉ khai báo pipeline `traces`, việc ứng dụng gửi metrics hoặc logs đến cùng endpoint không có nghĩa các signal đó sẽ được xử lý bởi pipeline chưa được tạo.

## 4. Processors phải nằm trong danh sách processors của pipeline

Khai báo processor chỉ tạo định nghĩa cấu hình. Processor được sử dụng khi ID của nó xuất hiện trong danh sách `processors` của pipeline.

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024

  batch:
    timeout: 5s

  resource/add-env:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/add-env, batch]
      exporters: [otlp/backend]
```

Trong pipeline trên, cả ba processor đều được kích hoạt và chạy theo thứ tự liệt kê. Nếu bỏ `resource/add-env` khỏi danh sách, Resource attribute `deployment.environment.name` sẽ không được bổ sung bởi processor đó dù phần khai báo vẫn còn trong file.

Một processor có thể được tham chiếu trong nhiều pipeline nếu phù hợp. Cần xem xét semantics và thứ tự riêng của từng pipeline; không giả định việc thêm processor vào một pipeline sẽ tự động thêm nó vào các pipeline còn lại.

## 5. Exporters phải được tham chiếu để dữ liệu có đường ra

Exporter đã khai báo nhưng không nằm trong `exporters` của pipeline sẽ không nhận dữ liệu từ pipeline đó.

Ví dụ exporter bị bỏ quên:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Pipeline chỉ gửi traces đến `debug`. Exporter `otlp/backend` đã khai báo nhưng không được tham chiếu, vì vậy dữ liệu không được gửi đến backend qua exporter đó.

Muốn gửi đến cả backend và debug trong môi trường thử nghiệm:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend, debug]
```

Khi một pipeline có nhiều exporters, telemetry được fan-out đến các exporter đã tham chiếu. Chỉ thêm `debug` trong môi trường kiểm thử phù hợp; dữ liệu debug có thể chứa attributes, body hoặc metadata nhạy cảm.

## 6. Connectors cần được nối ở hai đầu

Connector khác receiver/processor/exporter thông thường vì nó nối pipeline với nhau. Một connector thường được tham chiếu:

- Trong `exporters` của pipeline nguồn, nơi connector nhận dữ liệu.
- Trong `receivers` của pipeline đích, nơi connector phát dữ liệu.

Nếu chỉ khai báo connector hoặc chỉ tham chiếu một phía, luồng nối pipeline sẽ không hoàn chỉnh.

### 6.1. Ví dụ spanmetrics connector thiếu đầu ra

```yaml
connectors:
  spanmetrics:
    histogram:
      explicit:
        buckets: [10ms, 50ms, 100ms, 500ms, 1s]

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend, spanmetrics]

    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

Ở đây traces pipeline gửi spans đến connector `spanmetrics`, nhưng metrics pipeline không tham chiếu connector làm receiver. Metrics được tạo ra không có đường vào pipeline metrics như dự định.

Sửa pipeline metrics:

```yaml
service:
  pipelines:
    metrics:
      receivers: [otlp, spanmetrics]
      processors: [batch]
      exporters: [otlp/backend]
```

Giờ connector được nối từ traces sang metrics. Trong cấu hình thực tế, cần xác nhận connector type và schema có trong Collector distribution đang chạy.

### 6.2. Kiểm tra cả hai phía connector

| Phía | Cần kiểm tra |
|---|---|
| Pipeline nguồn | Connector có nằm trong danh sách `exporters` không? |
| Pipeline đích | Connector có nằm trong danh sách `receivers` không? |
| Signal | Signal đầu vào/đầu ra có đúng với chức năng connector không? |
| Component ID | Cùng một ID connector được tham chiếu ở cả hai phía không? |
| Backend | Pipeline đích có exporter để gửi dữ liệu dẫn xuất không? |

## 7. Extensions phải được kích hoạt trong service.extensions

Extensions không nằm trong danh sách receiver/processor/exporter của signal pipeline. Chúng được bật qua `service.extensions`.

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [health_check]
```

Trong ví dụ, `health_check` được kích hoạt; `pprof` chỉ được khai báo và chưa được bật. Vì vậy endpoint profiling của `pprof` không được mở bởi extension đó.

Để bật cả hai:

```yaml
service:
  extensions: [health_check, pprof]
```

Nếu `service.extensions` bị bỏ qua hoặc để danh sách rỗng, không có extension nào trong phần khai báo được kích hoạt theo cách này. Hãy giới hạn endpoint chẩn đoán như `pprof` và `zpages` ở loopback hoặc mạng quản trị được bảo vệ.

## 8. Extension có thể vừa được bật vừa được component khác tham chiếu

Một số extension cung cấp dịch vụ dùng chung cho component khác. Ví dụ `file_storage` có thể được bật trong `service.extensions` và được exporter tham chiếu làm nơi lưu sending queue:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

Trong trường hợp này, cần cả hai điều kiện: extension được bật trong `service.extensions` và exporter tham chiếu đúng storage ID. Chỉ khai báo `file_storage` mà không bật hoặc không dùng trong cấu hình exporter thì không tạo ra persistent queue mong muốn.

Khả năng sử dụng storage extension phụ thuộc component và phiên bản Collector. Kiểm tra exporter cụ thể có hỗ trợ sending queue storage hay không và cấu hình volume có quyền ghi phù hợp.

## 9. Component graph: cách đọc toàn bộ luồng

Khi rà soát cấu hình, hãy lập đồ thị từ component declarations đến các pipeline:

```mermaid
flowchart TD
    A[receivers.otlp] --> B[traces pipeline]
    A --> C[metrics pipeline]
    A --> D[logs pipeline]
    B --> E[processors: memory_limiter, batch]
    E --> F[exporters: otlp/backend]
    E --> G[connector: spanmetrics]
    G --> C2[metrics pipeline receiver spanmetrics]
    C2 --> H[metrics processors]
    H --> I[metrics exporter]
    J[extensions.health_check] --> K[service.extensions]
```

Đối với mỗi component top-level, cần trả lời:

1. Component ID là gì?
2. Nó được tham chiếu ở đâu trong `service`?
3. Nếu là receiver, signal pipeline nào nhận dữ liệu từ nó?
4. Nếu là processor, pipeline nào áp dụng nó và ở vị trí nào?
5. Nếu là exporter, pipeline nào gửi dữ liệu đến nó?
6. Nếu là connector, pipeline nguồn và pipeline đích là gì?
7. Nếu là extension, nó có nằm trong `service.extensions` và có dependency nào tham chiếu nó không?

Component không có tham chiếu hợp lệ là một khai báo cần xem xét. Có thể xóa nếu không còn nhu cầu, hoặc thêm tham chiếu nếu đó là component bị quên kích hoạt. Không giữ component mồ côi chỉ vì nghĩ rằng Collector sẽ tự động dùng nó.

## 10. Ví dụ cấu hình có nhiều component chưa được kích hoạt

Xét cấu hình:

```yaml
receivers:
  otlp:
    protocols:
      grpc:

  prometheus:
    config:
      scrape_configs: []

processors:
  batch:
  memory_limiter:

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

  debug:
    verbosity: basic

extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Phân tích component:

| Component | Trạng thái | Lý do |
|---|---|---|
| `otlp` receiver | Được kích hoạt | Được tham chiếu trong traces pipeline |
| `prometheus` receiver | Chưa kích hoạt | Không được tham chiếu trong pipeline nào |
| `batch` processor | Được kích hoạt | Được tham chiếu trong traces pipeline |
| `memory_limiter` processor | Chưa kích hoạt | Không được tham chiếu trong pipeline nào |
| `otlp/backend` exporter | Chưa kích hoạt | Không được tham chiếu trong traces pipeline |
| `debug` exporter | Được kích hoạt | Được tham chiếu trong traces pipeline |
| `health_check` extension | Chưa kích hoạt | Không có trong `service.extensions` |

Nếu mục tiêu là nhận OTLP traces, áp dụng memory limiter và batch, sau đó gửi đến backend đồng thời bật health check, phần `service` cần được sửa:

```yaml
service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Receiver Prometheus và exporter debug vẫn chưa được sử dụng; có thể bỏ khai báo nếu không cần. Không cần kích hoạt mọi component chỉ vì chúng tồn tại trong file.

## 11. Pipeline signal không tự xuất hiện chỉ vì receiver hỗ trợ signal đó

Receiver OTLP có thể hỗ trợ traces, metrics và logs. Tuy nhiên, mỗi signal cần pipeline riêng trong `service.pipelines` để xử lý và export.

Ví dụ chỉ có:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp/backend]
```

thì chỉ traces pipeline được khai báo. Nếu Java SDK cũng gửi metrics và logs đến cùng OTLP endpoint, Collector không tự suy ra rằng phải tạo metrics/logs pipelines. Hãy khai báo chúng khi ứng dụng thực sự gửi các signal đó:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      exporters: [otlp/backend]
```

Pipeline có thể dùng processor list riêng theo signal. Không cần sao chép một cấu hình giống hệt nếu signal đó không được ứng dụng phát ra.

## 12. Component declaration không bảo đảm component có trong distribution

Ngay cả khi ID được tham chiếu đúng, Collector vẫn cần binary có component type tương ứng. Các distribution khác nhau có thể đóng gói tập receivers, processors, exporters, connectors và extensions khác nhau.

Ví dụ, một cấu hình dùng `filelog`, `spanmetrics` hoặc extension chỉ có trong distribution Contrib/custom có thể không chạy với binary Core không chứa component đó. Đây là lỗi component availability, khác với lỗi component đã khai báo nhưng chưa được kích hoạt.

Khi kiểm tra:

- Xác nhận image/binary Collector đang chạy.
- Xác nhận component type được build vào distribution đó.
- Xác nhận schema config đúng với version.
- Sau đó mới kiểm tra component ID và references trong `service`.

## 13. Phát hiện component mồ côi trong quá trình review

Có thể review thủ công bằng cách đối chiếu từng nhóm khai báo với `service`:

| Nhóm khai báo | Vị trí tham chiếu cần tìm |
|---|---|
| `receivers` | `service.pipelines.*.receivers` |
| `processors` | `service.pipelines.*.processors` |
| `exporters` | `service.pipelines.*.exporters` |
| `connectors` | `service.pipelines.*.exporters` và `service.pipelines.*.receivers` |
| `extensions` | `service.extensions` |

Với connector, kiểm tra đủ cả hai đầu. Với extension như `file_storage`, ngoài `service.extensions`, kiểm tra component khác có tham chiếu extension theo ID hay không.

Một quy trình review hữu ích:

1. Liệt kê component IDs ở top-level.
2. Liệt kê tất cả component IDs trong từng pipeline.
3. Liệt kê extension IDs trong `service.extensions`.
4. Đối chiếu ID chính xác, bao gồm phần tên sau dấu `/`.
5. Đánh dấu component không được tham chiếu.
6. Với connector, kiểm tra pipeline nguồn và pipeline đích.
7. Quyết định xóa component không cần hoặc kích hoạt component bị bỏ quên.
8. Validate lại cấu hình sau khi chỉnh sửa.

Không nên chỉ tìm kiếm chuỗi `otlp` trong file để kết luận receiver hoặc exporter đã hoạt động. Cùng một tên có thể xuất hiện trong endpoint, comment hoặc một component khác; cần đọc đúng cấu trúc YAML và vị trí tham chiếu.

## 14. Xác minh bằng validate và runtime evidence

Lệnh validate của Collector kiểm tra cú pháp và tính hợp lệ của cấu hình theo binary/version đang dùng, ví dụ:

```bash
otelcol validate --config=collector.yaml
```

Với Contrib distribution, binary có thể là `otelcol-contrib`; một số image tùy chỉnh có tên khác. Dùng đúng executable tương ứng với môi trường triển khai. Validate giúp phát hiện YAML sai, component type không có hoặc reference không hợp lệ, nhưng không thay thế kiểm tra luồng telemetry thực tế.

Sau khi khởi động:

1. Kiểm tra Collector startup logs để biết receiver/exporter/extension nào được khởi tạo.
2. Kiểm tra health endpoint nếu `health_check` đã được bật.
3. Gửi OTLP test data vào receiver đang được pipeline tham chiếu.
4. Xác nhận processor có tác dụng, ví dụ Resource attribute được bổ sung.
5. Xác nhận exporter nhận và gửi telemetry đến backend.
6. Nếu dùng connector, xác nhận signal dẫn xuất xuất hiện trong pipeline đích.
7. Nếu dùng extension, gọi endpoint hoặc kiểm tra chức năng extension tương ứng.

Không suy luận component đã hoạt động chỉ từ việc Collector process đang chạy. Một Collector có thể khởi động thành công nhưng cấu hình vẫn thiếu pipeline hoặc thiếu đường export mà ứng dụng cần.

## 15. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Ứng dụng không kết nối được OTLP receiver | Receiver chỉ khai báo, không được gắn vào pipeline | Thêm ID receiver vào `service.pipelines.*.receivers` |
| Collector nhận traces nhưng backend không có dữ liệu | Exporter chưa được tham chiếu hoặc endpoint sai | Kiểm tra pipeline exporters và exporter logs |
| Resource attribute không xuất hiện | Processor resource đã khai báo nhưng không được gắn vào pipeline | Thêm processor ID vào đúng pipeline |
| Debug exporter không in dữ liệu | Exporter debug không nằm trong pipeline | Thêm ID debug vào `exporters` khi kiểm thử |
| Health endpoint không mở | Extension chưa có trong `service.extensions` | Kích hoạt extension trong service |
| Spanmetrics không tạo metrics | Connector thiếu ở đầu nhận của metrics pipeline hoặc thiếu đầu xuất của traces pipeline | Kiểm tra cả hai tham chiếu connector |
| Metrics hoặc logs không đến Collector pipeline | Chưa khai báo pipeline signal tương ứng | Tạo pipeline metrics/logs nếu cần |
| Tham chiếu component không tồn tại | Sai component ID hoặc component type không có trong distribution | Đối chiếu ID và Collector build/version |
| Collector báo component unused | Khai báo không được dùng trong service | Xóa khai báo hoặc thêm tham chiếu có chủ đích |
| Component hoạt động nhưng xử lý sai | Processor order hoặc pipeline signal không đúng | Kiểm tra graph và thứ tự component |

## 16. Quy trình triển khai

Khi cấu hình Collector cho ứng dụng Java/Spring Boot:

1. Xác định signal ứng dụng sẽ gửi: traces, metrics, logs hoặc kết hợp.
2. Khai báo receiver phù hợp với protocol và network topology.
3. Tạo pipeline riêng cho từng signal cần tiếp nhận.
4. Thêm receiver ID vào pipeline tương ứng.
5. Thêm processor IDs theo đúng thứ tự cần xử lý.
6. Thêm exporter ID để tạo đường ra backend.
7. Nếu dùng connector, nối nó ở `exporters` của pipeline nguồn và `receivers` của pipeline đích.
8. Nếu dùng extension, thêm ID vào `service.extensions` và cấu hình các component cần tham chiếu nó.
9. Loại bỏ hoặc giải thích các component top-level không được tham chiếu.
10. Validate bằng đúng Collector distribution/version.
11. Khởi động Collector và kiểm tra startup/runtime evidence.
12. Gửi telemetry thử từ ứng dụng và xác nhận dữ liệu đến backend.

## 17. Những điểm cần ghi nhớ

- Khai báo top-level chỉ định nghĩa component; `service` mới lắp ghép và kích hoạt chúng.
- Receivers, processors và exporters phải được tham chiếu trong các danh sách tương ứng của `service.pipelines`.
- Extensions phải được thêm vào `service.extensions`.
- Connector thường cần được tham chiếu ở cả `exporters` của pipeline nguồn và `receivers` của pipeline đích.
- Component ID phải khớp đầy đủ, kể cả tên tùy chỉnh sau dấu `/`.
- Receiver hỗ trợ nhiều signals không tự tạo pipeline cho mọi signal; traces, metrics và logs cần pipeline tương ứng.
- Component khai báo nhưng không dùng có thể là cấu hình mồ côi; xóa hoặc kích hoạt có chủ đích.
- Component được tham chiếu vẫn phải có trong Collector distribution và version đang chạy.
- Validate cấu hình và kiểm tra runtime data flow; Collector process chạy không chứng minh mọi pipeline hoạt động.
