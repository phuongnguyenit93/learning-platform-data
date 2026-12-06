# Nhiều pipeline cùng loại và cú pháp type/name

OpenTelemetry Collector có thể chạy nhiều pipeline cùng nhận một loại tín hiệu như traces, metrics hoặc logs. Mỗi pipeline có thể dùng chuỗi receiver, processor và exporter riêng để phục vụ một mục tiêu: xử lý telemetry theo môi trường, tách dữ liệu ứng dụng và hạ tầng, gửi bản lưu trữ với chính sách khác, hoặc tạo metrics dẫn xuất từ traces.

Khi cấu hình nhiều pipeline, cần phân biệt **component ID** với **pipeline ID**. Component ID thường có dạng `type` hoặc `type/name`, ví dụ `otlp`, `otlp/archive`, `batch/traces`. Pipeline ID có dạng `signal` hoặc `signal/name`, ví dụ `traces`, `traces/archive`, `metrics/platform`. Hai loại ID có cú pháp gần giống nhau nhưng thuộc hai vùng cấu hình khác nhau.

## 1. Pipeline trong Collector là gì?

Pipeline là một luồng xử lý cho một signal. Một pipeline cơ bản gồm ba nhóm component:

- **Receiver:** tiếp nhận telemetry từ OTLP, Jaeger, Prometheus hoặc nguồn khác.
- **Processor:** xử lý dữ liệu như batch, lọc, đổi attributes, giới hạn bộ nhớ hoặc sampling.
- **Exporter:** gửi telemetry đến backend hoặc một đích khác.

~~~mermaid
flowchart LR
    A["Receiver"] --> B["Processor 1"]
    B --> C["Processor 2"]
    C --> D["Exporter"]
~~~

Pipeline được khai báo dưới `service.pipelines`. Chỉ khai báo component trong các section `receivers`, `processors`, `exporters` hoặc `connectors` chưa làm component chạy; pipeline trong phần `service` phải tham chiếu component đó.

Một pipeline xử lý đúng một signal: `traces`, `metrics` hoặc `logs`. Component được tham chiếu phải hỗ trợ signal mà pipeline yêu cầu. Ví dụ, không thể đưa một processor chỉ hỗ trợ traces vào pipeline metrics.

## 2. Component ID có dạng type/name

Trong Collector, component được định danh bằng component ID. Cấu trúc tổng quát:

~~~text
<type>
<type>/<name>
~~~

Trong đó:

- `type` là loại component, thường tương ứng với tên factory/component, ví dụ `otlp`, `batch`, `memory_limiter`, `attributes`.
- `name` là tên do người cấu hình đặt để phân biệt nhiều instance cùng loại.
- Phần `/name` là tùy chọn khi chỉ cần một instance của type đó.

Ví dụ:

| Component ID | Diễn giải |
|---|---|
| `otlp` | Một instance receiver hoặc exporter loại OTLP trong section tương ứng |
| `otlp/primary` | Instance OTLP có tên `primary` |
| `otlp/archive` | Instance OTLP có tên `archive` |
| `batch/traces` | Instance batch dành cho nhánh traces |
| `batch/metrics` | Instance batch dành cho nhánh metrics |
| `attributes/redact` | Instance attributes dùng cho chính sách lọc/redaction |

Tên component phải nhất quán giữa nơi định nghĩa và nơi tham chiếu. Ví dụ, nếu khai báo `otlp/archive` trong `exporters`, pipeline phải tham chiếu chính xác `otlp/archive`, không phải `otlp` hoặc `archive`.

Các section component là các namespace theo vai trò. Receiver `otlp` và exporter `otlp` có thể cùng xuất hiện vì một cái được khai báo trong `receivers`, cái còn lại trong `exporters`. Chúng có cấu hình và vai trò riêng dù phần type trùng tên.

## 3. Pipeline ID cũng có dạng signal/name

Trong `service.pipelines`, key pipeline bắt đầu bằng signal:

~~~text
traces
traces/<name>
metrics
metrics/<name>
logs
logs/<name>
~~~

Ví dụ:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/primary]

    traces/archive:
      receivers: [otlp]
      processors: [batch/archive]
      exporters: [otlp/archive]

    metrics/platform:
      receivers: [otlp]
      processors: [batch/metrics]
      exporters: [prometheus]
~~~

Ở đây:

- `traces` và `traces/archive` là hai pipeline khác nhau, cùng xử lý traces.
- `metrics/platform` là pipeline metrics.
- `otlp`, `batch/archive` và `otlp/archive` là component ID được tham chiếu trong từng pipeline.

Phần sau dấu gạch chéo trong pipeline ID là tên pipeline, không phải component name. `traces/archive` không tham chiếu component `archive`; nó chỉ định danh một pipeline traces tên archive.

Nên đặt tên mô tả mục đích như `traces/primary`, `traces/archive`, `metrics/platform`, `logs/security`. Tên ngắn và nhất quán giúp đọc cấu hình, log khởi động và thông tin chẩn đoán dễ hơn.

## 4. Nhiều pipeline cùng loại có thể có chuỗi xử lý riêng

Một Collector có thể khai báo nhiều pipeline traces. Mỗi pipeline có thể dùng processor và exporter khác nhau.

Ví dụ: pipeline chính gửi trace đến backend truy vấn nhanh; pipeline archive lọc một số attributes rồi gửi đến kho lưu trữ.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter/primary:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  memory_limiter/archive:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  batch/primary:
    timeout: 5s
    send_batch_size: 1024

  batch/archive:
    timeout: 10s
    send_batch_size: 512

  attributes/archive:
    actions:
      - key: user.email
        action: delete
      - key: request.body
        action: delete

exporters:
  otlp/primary:
    endpoint: telemetry-primary:4317
    tls:
      insecure: true

  otlp/archive:
    endpoint: telemetry-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces/primary:
      receivers: [otlp]
      processors: [memory_limiter/primary, batch/primary]
      exporters: [otlp/primary]

    traces/archive:
      receivers: [otlp]
      processors:
        [memory_limiter/archive, attributes/archive, batch/archive]
      exporters: [otlp/archive]
~~~

Đây là ví dụ minh họa. `insecure: true` chỉ phù hợp trong môi trường thử nghiệm hoặc mạng đã được kiểm soát; production cần cấu hình TLS và xác thực phù hợp. Xác minh component và tùy chọn theo distribution/version Collector đang chạy.

Hai pipeline cùng tham chiếu receiver `otlp`, vì vậy dữ liệu nhận từ receiver được đưa vào cả hai pipeline. Đây là fan-out có chủ đích. Pipeline archive có bản xử lý riêng nên việc xóa attributes trong nhánh archive không làm thay đổi dữ liệu đi vào nhánh primary.

## Nhiều exporter trong một pipeline và nhiều pipeline

Hai cách cấu hình này giải quyết hai nhu cầu khác nhau:

- Một pipeline có nhiều exporter: mọi exporter nhận cùng dữ liệu sau cùng chuỗi processor. Cách này phù hợp khi cần gửi cùng một bản telemetry đến nhiều đích.
- Nhiều pipeline cùng signal: mỗi pipeline có chuỗi processor và exporter riêng. Cách này phù hợp khi cần xử lý, lọc hoặc định tuyến các bản dữ liệu theo chính sách khác nhau.

Ví dụ một pipeline fan-out đến hai backend:

~~~yaml
service:
  pipelines:
    traces/dual-export:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/primary, otlp/archive]
~~~

Cả hai exporter nhận dữ liệu sau `memory_limiter` và `batch`. Nếu backend archive cần xóa attributes hoặc dùng policy khác, hãy tạo nhánh pipeline riêng như ví dụ `traces/archive` ở trên.

Một component ID được tham chiếu từ nhiều pipeline có thể được tái sử dụng trong cấu hình, nhưng runtime semantics phụ thuộc loại component. Receiver được dùng chung có thể fan-out dữ liệu đến từng pipeline tham chiếu nó; processor và exporter được xây dựng theo từng pipeline để giữ chuỗi xử lý và trạng thái riêng. Kiểm tra hành vi của component/version cụ thể khi dựa vào queue, state hoặc lifecycle.

## 5. Cùng receiver trong nhiều pipeline không tự chia tải

Đây là điểm dễ cấu hình sai nhất. Nếu hai pipeline cùng signal tham chiếu cùng một receiver ID, receiver có thể đưa dữ liệu đến cả hai pipeline. Nó không tự chọn pipeline A cho một nửa request và pipeline B cho nửa còn lại.

Ví dụ:

~~~yaml
service:
  pipelines:
    traces/one:
      receivers: [otlp]
      processors: [batch/one]
      exporters: [otlp/one]

    traces/two:
      receivers: [otlp]
      processors: [batch/two]
      exporters: [otlp/two]
~~~

Với cấu hình này, cùng một trace được nhận bởi `otlp` có thể đi qua cả hai pipeline. Nếu hai exporter đều gửi đến cùng backend, backend có thể nhận dữ liệu trùng. Nếu exporter gửi đến hai backend khác nhau, đó là hai bản sao có chủ đích.

Muốn chia dữ liệu thành các tập khác nhau, cần có cơ chế routing/filtering rõ ràng hoặc các nguồn/endpoint riêng. Chỉ đổi tên pipeline không tạo ra điều kiện phân chia dữ liệu.

## 6. Chia dữ liệu bằng receiver riêng và endpoint riêng

Một cách đơn giản để phân chia nguồn là dùng hai receiver instance với endpoint khác nhau. Producer gửi nhóm dữ liệu phù hợp đến endpoint tương ứng.

~~~yaml
receivers:
  otlp/primary:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

  otlp/archive:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4327

processors:
  batch/primary: {}
  batch/archive: {}

exporters:
  otlp/primary:
    endpoint: telemetry-primary:4317
    tls:
      insecure: true

  otlp/archive:
    endpoint: telemetry-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces/primary:
      receivers: [otlp/primary]
      processors: [batch/primary]
      exporters: [otlp/primary]

    traces/archive:
      receivers: [otlp/archive]
      processors: [batch/archive]
      exporters: [otlp/archive]
~~~

Ở đây hai pipeline nhận dữ liệu từ hai cổng OTLP khác nhau. Producer phải được cấu hình để gửi đúng loại dữ liệu đến đúng endpoint. Cách này chia nguồn ở phía gửi, không tự phân loại theo attribute của từng span.

Nếu cả hai receiver được producer gửi cùng một trace, trace vẫn xuất hiện ở cả hai pipeline. Cần định nghĩa rõ nguồn nào gửi vào endpoint nào.

## 7. Chia dữ liệu theo thuộc tính bằng routing hoặc filter

Khi một luồng đầu vào cần được phân loại theo attributes, dùng component routing/filter phù hợp với Collector distribution và phiên bản.

Ví dụ mục tiêu:

- Trace có `deployment.environment.name=production` đi đến pipeline production.
- Trace của môi trường staging đi đến pipeline staging.
- Log audit được gửi đến backend có retention riêng.
- Một số attributes nhạy cảm bị loại khỏi nhánh archive.

Cần xác định component nào thực hiện quyết định và ở bước nào. Routing có thể được thực hiện bằng connector hoặc processor tùy loại component, phiên bản và yêu cầu signal. Đọc cấu hình component tương ứng trước khi chọn cú pháp OTTL hoặc routing table.

Không đặt cùng một receiver vào hai pipeline rồi kỳ vọng Collector tự phân loại theo attribute. Nếu cả hai pipeline nhận toàn bộ dữ liệu, việc phân loại phải được thực hiện rõ ràng trong từng nhánh hoặc ở một routing component trước khi phân phối.

Với hai nhánh cần dữ liệu loại trừ nhau, kiểm thử điều kiện để bảo đảm một record chỉ đi vào nhánh dự kiến. Với nhánh archive cần bản sao đầy đủ, có thể chủ động fan-out trước rồi áp dụng filter riêng cho từng bản.

## 8. Component ID được khai báo và tham chiếu ở đâu?

Collector có hai phần cấu hình chính:

1. Các section gốc khai báo component và cấu hình của chúng.
2. `service` kích hoạt component bằng cách tham chiếu ID trong pipeline.

Ví dụ:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc: {}

processors:
  batch/traces:
    timeout: 5s

exporters:
  debug/traces:
    verbosity: basic

service:
  pipelines:
    traces/diagnostic:
      receivers: [otlp]
      processors: [batch/traces]
      exporters: [debug/traces]
~~~

Các tham chiếu phải khớp hoàn toàn với ID đã khai báo:

| Khai báo | Tham chiếu đúng |
|---|---|
| `receivers.otlp` | `receivers: [otlp]` |
| `processors.batch/traces` | `processors: [batch/traces]` |
| `exporters.debug/traces` | `exporters: [debug/traces]` |

Nếu pipeline tham chiếu một ID không được khai báo, Collector không thể xây dựng pipeline. Nếu khai báo component nhưng không tham chiếu trong `service.pipelines`, component đó không tham gia pipeline đang chạy.

## 9. Một component có thể được dùng trong nhiều pipeline không?

Một component ID có thể được tham chiếu từ nhiều pipeline nếu component đó hỗ trợ các signal và cách sử dụng tương ứng. Ví dụ, receiver OTLP có thể là đầu vào cho pipeline traces, metrics và logs.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch/traces:
    timeout: 5s
  batch/metrics:
    timeout: 30s
  batch/logs:
    timeout: 5s

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch/traces]
      exporters: [otlp]

    metrics:
      receivers: [otlp]
      processors: [batch/metrics]
      exporters: [otlp]

    logs:
      receivers: [otlp]
      processors: [batch/logs]
      exporters: [otlp]
~~~

Trong ví dụ, một receiver OTLP nhận ba signal và mỗi signal đi qua pipeline riêng. Các processor có tên riêng để dễ điều chỉnh chu kỳ batch theo signal. Exporter OTLP cũng được tham chiếu trong cả ba pipeline.

Khả năng dùng chung phụ thuộc vai trò và hỗ trợ signal của component. Không phải mọi receiver, processor hoặc exporter đều hỗ trợ cả ba signal. Cần kiểm tra component type, distribution và version trước khi tham chiếu.

## 10. Thứ tự processor trong từng pipeline

Danh sách processor được khai báo theo thứ tự xử lý. Thứ tự ảnh hưởng kết quả.

Ví dụ:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  attributes/redact:
    actions:
      - key: user.email
        action: delete

  batch:
    timeout: 5s

service:
  pipelines:
    logs/security:
      receivers: [otlp]
      processors: [memory_limiter, attributes/redact, batch]
      exporters: [otlp/security]
~~~

Trong pipeline này, memory limiter được đặt trước các bước xử lý khác, attributes processor loại trường được chọn và batch gom dữ liệu trước export.

Không tráo thứ tự processor mà không xem xét semantics. Ví dụ, sampling trước hay sau một processor sửa attributes có thể làm policy sampling nhìn thấy các giá trị khác nhau. Filter trước batch cũng có thể thay đổi kích thước batch và lượng dữ liệu được gửi.

## 11. Connector và pipeline liên kết với nhau

Connector là component có thể đóng vai trò exporter ở pipeline nguồn và receiver ở pipeline đích. Nó nối các pipeline hoặc tạo signal dẫn xuất.

Ví dụ khái niệm:

~~~yaml
connectors:
  spanmetrics/checkout:
    # Cấu hình connector phụ thuộc phiên bản và component được cài đặt.

service:
  pipelines:
    traces/checkout:
      receivers: [otlp]
      processors: [batch/traces]
      exporters: [spanmetrics/checkout, otlp/traces]

    metrics/derived:
      receivers: [spanmetrics/checkout]
      processors: [batch/metrics]
      exporters: [otlp/metrics]
~~~

Trong ví dụ, connector spanmetrics nhận traces từ pipeline traces và phát metrics sang pipeline metrics. Cùng một connector ID xuất hiện ở hai vai trò: exporter của pipeline nguồn và receiver của pipeline đích.

Connector không phải là tên pipeline. ID của connector vẫn tuân theo cú pháp component `type/name`. Chỉ dùng connector đã có trong distribution và kiểm tra cấu hình bắt buộc của đúng phiên bản.

## 12. Quy tắc đặt tên để dễ vận hành

Nên dùng quy ước nhất quán để người vận hành nhận ra signal, mục đích và vai trò:

| Loại ID | Ví dụ | Ý nghĩa |
|---|---|---|
| Receiver | `otlp/edge` | OTLP receiver ở tầng edge |
| Receiver | `otlp/archive-input` | Receiver cho luồng archive |
| Processor | `batch/traces` | Batch cho traces |
| Processor | `attributes/log-redact` | Lọc attributes log |
| Exporter | `otlp/primary` | Backend chính |
| Exporter | `otlp/archive` | Backend lưu trữ |
| Pipeline | `traces/primary` | Pipeline traces chính |
| Pipeline | `traces/archive` | Pipeline traces archive |
| Pipeline | `logs/security` | Pipeline logs bảo mật |

Một vài nguyên tắc:

- Dùng chữ thường và từ ngắn, có ý nghĩa.
- Tránh đặt hai instance cùng type có tên gần giống nhưng mục đích không rõ.
- Dùng cùng hậu tố cho các component thuộc một nhánh khi điều đó giúp đọc cấu hình.
- Không dùng tên pipeline làm component ID.
- Không giả định phần name có ý nghĩa đặc biệt với Collector; đó chủ yếu là nhãn để định danh instance.
- Giữ tên ổn định để log khởi động và cảnh báo dễ đối chiếu.

## 13. Lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Collector báo component không tồn tại | Pipeline tham chiếu sai ID | So sánh ID trong section khai báo và pipeline |
| Hai pipeline cùng nhận toàn bộ dữ liệu | Cùng tham chiếu một receiver, không có routing/filter | Kiểm tra receiver ID và điều kiện phân luồng |
| Dữ liệu bị gửi hai lần | Hai pipeline cùng export về một backend | Kiểm tra exporter list và luồng ingest |
| Pipeline không khởi động | Component không hỗ trợ signal của pipeline | Kiểm tra receiver/processor/exporter compatibility |
| Component được khai báo nhưng không chạy | Chưa được tham chiếu trong service | Kiểm tra service.pipelines |
| Cấu hình nhánh archive làm đổi dữ liệu nhánh chính | Dùng chung một pipeline hoặc nhầm luồng xử lý | Tách processor chain theo pipeline |
| Cùng một component ID bị khai báo lặp | ID trùng trong cùng nhóm component | Đổi tên instance và sửa tham chiếu |
| Connector không phát signal đích | Chưa nối connector vào pipeline nguồn và pipeline đích | Kiểm tra hai vai trò exporter/receiver |
| Pipeline mới làm tăng CPU/memory | Fan-out thêm bản sao hoặc thêm processor/exporter | Đo throughput, queue và resource theo pipeline |

## 14. Kiểm tra cấu hình trước khi chạy

Trước khi triển khai, xác minh cấu hình bằng lệnh validate của đúng bản Collector, ví dụ:

~~~bash
otelcol validate --config=collector.yaml
~~~

Tên executable có thể khác theo distribution, chẳng hạn bản contrib hoặc bản đóng gói riêng. Dùng đúng binary được triển khai để tránh validate bằng một bản có danh sách component khác.

Sau khi cấu hình hợp lệ:

1. Kiểm tra log khởi động để biết pipeline nào được khởi tạo.
2. Gửi một trace, metric và log thử vào từng receiver.
3. Xác nhận mỗi record đến đúng pipeline và exporter.
4. Kiểm tra có fan-out ngoài ý muốn hay không.
5. Kiểm tra filter/routing có phân loại đúng theo attributes.
6. Theo dõi queue, export failures, memory và CPU.
7. Kiểm tra shutdown/restart để xác nhận exporter flush theo chính sách.

Một cấu hình YAML hợp lệ về cú pháp vẫn có thể sai về logic, ví dụ hai pipeline cùng nhận toàn bộ dữ liệu nhưng người vận hành tưởng rằng chúng chia tải. Hãy kiểm thử bằng dữ liệu mẫu có thể nhận diện được nguồn và nhánh.

## 15. Checklist thiết kế nhiều pipeline cùng loại

- [ ] Đã phân biệt component ID `type/name` và pipeline ID `signal/name`.
- [ ] Mỗi component được khai báo với ID duy nhất trong nhóm tương ứng.
- [ ] Mọi ID tham chiếu trong pipeline khớp chính xác ID khai báo.
- [ ] Pipeline key bắt đầu bằng đúng signal: traces, metrics hoặc logs.
- [ ] Mọi component trong pipeline hỗ trợ signal tương ứng.
- [ ] Đã xác định receiver nào được dùng chung giữa nhiều pipeline.
- [ ] Hiểu rằng receiver dùng chung có thể fan-out dữ liệu vào tất cả pipeline tham chiếu nó.
- [ ] Đã cấu hình routing/filter nếu muốn chia dữ liệu thành các tập khác nhau.
- [ ] Processor chain và thứ tự processor được xác định riêng cho từng pipeline.
- [ ] Exporter của các nhánh không vô tình cùng gửi đến một backend.
- [ ] Connector được nối đúng vai trò exporter và receiver.
- [ ] Đã validate bằng đúng Collector distribution/version.
- [ ] Đã kiểm thử dữ liệu đi qua từng pipeline và đo tải sau khi thêm nhánh.

## 16. Kết luận

Collector dùng component ID để định danh receiver, processor, exporter và connector; cú pháp thường là `type` hoặc `type/name`. Pipeline ID nằm dưới `service.pipelines` và bắt đầu bằng signal, có thể thêm tên như `traces/archive` hoặc `logs/security`.

Nhiều pipeline cùng signal giúp tách chuỗi xử lý, exporter và chính sách dữ liệu. Tuy nhiên, cùng tham chiếu một receiver không có nghĩa là chia tải; nó có thể đưa cùng dữ liệu vào mọi pipeline được nối. Muốn phân chia dữ liệu, cần cấu hình routing/filter hoặc receiver/endpoint riêng. Đặt tên component và pipeline rõ ràng, kiểm tra khả năng hỗ trợ signal, validate bằng đúng phiên bản Collector và thử nghiệm từng nhánh sẽ giúp cấu hình dễ đọc, tránh duplicate ingestion và kiểm soát tải tốt hơn.
