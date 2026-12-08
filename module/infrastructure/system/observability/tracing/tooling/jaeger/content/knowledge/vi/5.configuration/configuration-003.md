# Định danh type/name và sử dụng nhiều cấu hình cho cùng loại thành phần

Jaeger v2 sử dụng kiến trúc dựa trên OpenTelemetry Collector. Cấu hình của Collector được tổ chức quanh các thành phần như receiver, processor, exporter, connector và extension. Mỗi thành phần có một định danh để hệ thống biết cần khởi tạo loại component nào và pipeline nào sẽ sử dụng instance đó.

Trong một hệ thống thực tế, có thể cần nhiều receiver OTLP cùng loại nhưng lắng nghe trên các cổng khác nhau, nhiều exporter cùng loại nhưng gửi đến các đích khác nhau, hoặc nhiều batch processor với kích thước và thời gian gom khác nhau. Cú pháp `type/name` cho phép khai báo các cấu hình riêng biệt cho cùng một loại component. Hiểu rõ type, name và cách pipeline tham chiếu component giúp cấu hình Jaeger v2 rõ ràng, mở rộng được và tránh vô tình dùng chung một instance giữa những luồng cần cách xử lý khác nhau.

## 1. Component ID gồm type và name

Trong cấu hình OpenTelemetry Collector, component ID thường có dạng:

```text
type[/name]
```

- `type` xác định loại component và factory dùng để tạo component, ví dụ `otlp`, `batch`, `memory_limiter`, `kafka` hoặc `jaeger_storage_exporter`.
- `name` là phần định danh tùy chọn để phân biệt nhiều instance cùng type, ví dụ `otlp/public`, `otlp/private`, `batch/short` hoặc `otlp/archive`.
- Nếu không có name, ID chỉ gồm type, ví dụ `otlp` hoặc `batch`. Khi đó cấu hình đang khai báo instance mặc định của loại component đó.

Tên sau dấu `/` là nhãn định danh do người cấu hình đặt. Nó không tự thay đổi hành vi component, không tự chọn port, endpoint, storage hay sampling policy. Hành vi thực tế được quyết định bởi phần cấu hình bên dưới ID.

Ví dụ hai receiver cùng type OTLP:

```yaml
receivers:
  otlp/public:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

  otlp/internal:
    protocols:
      grpc:
        endpoint: 0.0.0.0:5317
```

Ở đây, `otlp/public` và `otlp/internal` đều có type là `otlp`, nhưng là hai component ID riêng. Receiver thứ nhất bật cả gRPC và HTTP trên các cổng phổ biến; receiver thứ hai chỉ bật gRPC trên cổng nội bộ khác. Hậu tố `public` và `internal` giúp người đọc nhận biết mục đích, còn endpoint mới xác định địa chỉ lắng nghe thực tế.

## 2. Phân biệt component type, component ID và pipeline ID

Ba khái niệm này có liên quan nhưng không đồng nghĩa:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Component type | `otlp`, `batch`, `jaeger_storage_exporter` | Loại component mà bản dựng Collector phải hỗ trợ |
| Component ID | `otlp/public`, `batch/fast`, `jaeger_storage_exporter/primary` | Một cấu hình/instance cụ thể của component type |
| Pipeline ID | `traces/public`, `traces/archive` | Một luồng xử lý cho tín hiệu traces với tên tùy chọn |

Trong `receivers`, `processors`, `exporters`, `connectors` và `extensions`, khóa YAML là component ID. Trong `service.pipelines`, khóa là pipeline ID. Pipeline ID bắt đầu bằng loại tín hiệu như `traces`, `metrics` hoặc `logs`; phần tên tùy chọn giúp phân biệt nhiều pipeline cho cùng tín hiệu.

Ví dụ `otlp/public` là receiver ID. `traces/public` là pipeline ID. Hai phần có thể cùng dùng từ `public` để dễ đọc, nhưng không có quan hệ tự động dựa trên tên đó. Pipeline phải tham chiếu receiver bằng chính component ID trong danh sách `receivers`.

## 3. Khai báo nhiều component cùng type

### Nhiều receiver cùng loại

Nhiều receiver cùng type hữu ích khi cần tiếp nhận từ các nhóm client hoặc giao thức khác nhau. Ví dụ, endpoint public có thể nhận OTLP gRPC và HTTP, trong khi endpoint internal chỉ nhận gRPC từ mạng riêng.

```yaml
receivers:
  otlp/public:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

  otlp/internal:
    protocols:
      grpc:
        endpoint: 0.0.0.0:5317
```

Hai receiver có thể được đưa vào hai pipeline khác nhau để áp dụng processor, sampling hoặc exporter riêng. Nếu cả hai endpoint được publish ra cùng một host hoặc Pod, cần bảo đảm các cổng không xung đột và network policy cho phép đúng nguồn kết nối.

### Nhiều processor cùng loại

Một loại processor có thể có nhiều cấu hình. Ví dụ, hai batch processor dùng timeout và batch size khác nhau:

```yaml
processors:
  batch/interactive:
    timeout: 1s
    send_batch_size: 512

  batch/bulk:
    timeout: 5s
    send_batch_size: 2048
```

Tên `interactive` và `bulk` chỉ mô tả ý định. Tham số `timeout` và `send_batch_size` mới quyết định hành vi gom batch. Các processor được gắn vào pipeline theo đúng ID, theo thứ tự xử lý mà pipeline khai báo.

### Nhiều exporter cùng loại

Nhiều exporter cùng type cho phép gửi dữ liệu đến các đích hoặc với cấu hình xác thực khác nhau:

```yaml
exporters:
  otlp/primary:
    endpoint: collector-primary:4317
    tls:
      insecure: false

  otlp/secondary:
    endpoint: collector-secondary:4317
    tls:
      insecure: false
```

Hai exporter đều là type `otlp`, nhưng có endpoint riêng. Một pipeline có thể tham chiếu cả hai exporter nếu cần fan-out dữ liệu đến nhiều đích. Khi làm vậy, cần tính đến việc cùng một trace sẽ được gửi đến cả hai nơi, chi phí mạng và lưu trữ tăng lên, cũng như chính sách bảo mật của từng đích.

## 4. Pipeline tham chiếu component bằng ID đầy đủ

Khai báo component trong phần cấp cao nhất chưa có nghĩa component sẽ tự chạy. Component cần được tham chiếu trong `service.pipelines` hoặc `service.extensions` phù hợp. Tên tham chiếu phải khớp chính xác với component ID đã khai báo.

Ví dụ:

```yaml
receivers:
  otlp/public:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
  otlp/internal:
    protocols:
      grpc:
        endpoint: 0.0.0.0:5317

processors:
  memory_limiter/common:
    check_interval: 1s
    limit_mib: 1024
  batch/interactive:
    timeout: 1s
    send_batch_size: 512
  batch/bulk:
    timeout: 5s
    send_batch_size: 2048

exporters:
  jaeger_storage_exporter/primary:
    trace_storage: primary

service:
  pipelines:
    traces/public:
      receivers: [otlp/public]
      processors: [memory_limiter/common, batch/interactive]
      exporters: [jaeger_storage_exporter/primary]

    traces/internal:
      receivers: [otlp/internal]
      processors: [memory_limiter/common, batch/bulk]
      exporters: [jaeger_storage_exporter/primary]
```

Đây là ví dụ minh họa cách đặt ID và nối pipeline. Phần storage backend `primary` cần được khai báo bằng extension/cấu hình storage phù hợp với bản dựng Jaeger v2 đang dùng; ví dụ không phải một file cấu hình production hoàn chỉnh. Cần xác nhận `jaeger_storage_exporter` và các component khác có trong binary/image cụ thể.

Trong ví dụ, hai pipeline nhận trace từ hai receiver khác nhau và dùng hai batch processor khác nhau. Cả hai cùng tham chiếu `memory_limiter/common` và `jaeger_storage_exporter/primary`. Việc dùng chung ID thể hiện ý định dùng cùng một component instance/cấu hình ở những pipeline đó. Nếu cần hành vi hoặc trạng thái tách biệt, hãy khai báo ID riêng, chẳng hạn `memory_limiter/public` và `memory_limiter/internal`.

## 5. Khi nào nên dùng chung ID và khi nào cần ID riêng?

Có hai cách tổ chức thường gặp:

| Nhu cầu | Cách cấu hình | Ví dụ |
|---|---|---|
| Nhiều pipeline cần dùng cùng cấu hình/instance | Khai báo một ID và tham chiếu ID đó ở nhiều pipeline | `memory_limiter/common` |
| Mỗi luồng cần cấu hình độc lập | Khai báo nhiều ID cùng type, mỗi ID có tham số riêng | `batch/interactive`, `batch/bulk` |
| Cần gửi dữ liệu đến nhiều đích | Khai báo nhiều exporter cùng type và tham chiếu các ID cần dùng | `otlp/primary`, `otlp/secondary` |
| Cần nhận trên nhiều endpoint | Khai báo nhiều receiver cùng type, mỗi receiver có endpoint riêng | `otlp/public`, `otlp/internal` |

Dùng chung ID giảm lặp cấu hình và giúp các pipeline có chung một định nghĩa. Tuy nhiên, không nên dùng chung chỉ vì hai component cùng type. Một processor có trạng thái hoặc một component giữ tài nguyên nội bộ có thể có hành vi chia sẻ khi cùng instance được dùng ở nhiều pipeline. Nếu cần tách biệt về chính sách, bộ đệm hoặc vòng đời, tạo ID riêng và kiểm tra cách component quản lý trạng thái.

Ngược lại, khai báo nhiều ID không tự tạo thêm năng lực nếu các cấu hình giống hệt nhau và không có nhu cầu tách luồng. Mỗi instance có thể tiêu thụ thêm bộ nhớ, socket, connection pool hoặc tài nguyên khác. Chỉ tách khi có mục tiêu vận hành rõ ràng.

## 6. Áp dụng với Jaeger v2 storage

Jaeger v2 sử dụng các component của OpenTelemetry Collector để nhận, xử lý và xuất trace. Storage được cấu hình thông qua extension Jaeger storage; exporter tham chiếu backend storage bằng tên backend. Đây là hai lớp định danh khác nhau:

- `jaeger_storage` là component extension được khai báo trong `extensions` và được bật trong `service.extensions`.
- Tên backend như `primary` là khóa trong cấu hình của extension storage.
- `jaeger_storage_exporter/primary` là exporter ID; trường `trace_storage: primary` trỏ exporter đến backend có tên `primary`.

Ví dụ khái niệm:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        # Cấu hình backend được hỗ trợ, ví dụ backend lưu trữ đã chọn.
      archive:
        # Cấu hình backend archive nếu bản dựng và backend hỗ trợ.

exporters:
  jaeger_storage_exporter/primary:
    trace_storage: primary

  jaeger_storage_exporter/archive:
    trace_storage: archive

service:
  extensions: [jaeger_storage]
  pipelines:
    traces/live:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter/primary, jaeger_storage_exporter/archive]
```

Đoạn trên minh họa cách tách exporter ID với tên backend; phần backend có chủ ý để trống vì cấu trúc chi tiết phụ thuộc storage engine. Nếu định nghĩa nhiều exporter để ghi cùng dữ liệu vào nhiều backend, phải đánh giá chính sách retention, chi phí, quyền truy cập và khả năng query từng backend. Không nên giả định tên `archive` tự động tạo chính sách lưu trữ dài hạn.

## 7. Component type phải có trong bản dựng

Định danh hợp lệ về cú pháp chưa bảo đảm component type tồn tại trong binary. OpenTelemetry Collector có thể được đóng gói theo nhiều distribution khác nhau. Jaeger v2 cũng có các component riêng để tích hợp storage và query. Một cấu hình có `kafka`, `someprocessor` hoặc exporter tùy chọn sẽ không khởi động nếu image đang dùng không chứa factory tương ứng.

Khi cần dùng component mới:

1. Xác định tên type chính xác theo component documentation của phiên bản.
2. Kiểm tra Jaeger v2 distribution đang dùng có đóng gói component đó không.
3. Kiểm tra schema cấu hình của đúng phiên bản; tên field và giá trị hợp lệ có thể thay đổi.
4. Tạo component ID với name rõ mục đích nếu cần nhiều instance.
5. Tham chiếu đúng ID trong pipeline hoặc extension list.
6. Khởi động trong môi trường kiểm thử và đọc lỗi cấu hình trước khi triển khai rộng.

Không thể thêm một component chỉ bằng cách đặt tên type tùy ý trong YAML. Nếu component không có trong binary, cần chọn distribution phù hợp hoặc xây dựng image có component được yêu cầu theo quy trình của dự án.

## 8. Đặt tên để cấu hình dễ bảo trì

Tên component nên mô tả vai trò, luồng hoặc đích sử dụng. Một quy ước nhất quán giúp người vận hành đọc được cấu hình mà không phải suy luận từ endpoint:

| Loại component | Ví dụ ID | Ý nghĩa |
|---|---|---|
| Receiver | `otlp/public` | Endpoint nhận từ client public |
| Receiver | `otlp/internal` | Endpoint nhận từ mạng nội bộ |
| Processor | `batch/interactive` | Gom batch cho luồng tương tác |
| Processor | `batch/bulk` | Gom batch cho luồng khối lượng lớn |
| Exporter | `otlp/primary` | Gửi đến collector chính |
| Exporter | `otlp/secondary` | Gửi đến collector phụ |
| Storage exporter | `jaeger_storage_exporter/primary` | Ghi vào backend storage primary |

Một số nguyên tắc:

- Dùng tên ngắn, có nghĩa và nhất quán giữa môi trường.
- Tránh tên chung chung như `one`, `two`, `test2` khi không giải thích được vai trò.
- Không nhét port hoặc secret vào name; các giá trị cấu hình thuộc field riêng.
- Không tái sử dụng một tên cho hai mục đích khác nhau chỉ để giữ file ngắn.
- Giữ nguyên ID giữa khai báo và tham chiếu; kiểm tra lỗi chính tả và dấu gạch dưới.
- Khi đổi tên ID, cập nhật mọi pipeline và extension reference đang dùng ID đó.

## 9. Lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Pipeline báo không tìm thấy receiver/exporter | Pipeline tham chiếu sai hoặc thiếu name | Đối chiếu component ID ở phần khai báo với danh sách pipeline |
| Hai cấu hình cùng type ghi đè hoặc xung đột | Dùng trùng YAML key/component ID | Đặt name riêng cho từng cấu hình, ví dụ `otlp/public` và `otlp/internal` |
| Component type không được hỗ trợ | Binary không chứa factory tương ứng | Kiểm tra distribution và phiên bản Jaeger v2/Collector |
| Pipeline nhận sai endpoint | Dùng ID receiver khác với ý định hoặc cấu hình endpoint không đúng | Kiểm tra receiver ID và endpoint của chính instance đó |
| Hai pipeline có cùng hành vi ngoài dự kiến | Cùng tham chiếu một component ID dùng chung | Tạo ID riêng khi cần tham số hoặc trạng thái độc lập |
| Dữ liệu bị gửi đến nhiều nơi | Pipeline liệt kê nhiều exporter | Xác minh fan-out có chủ đích và tính chi phí/retention |
| Exporter không ghi đúng backend | Nhầm exporter ID với backend name | Kiểm tra `trace_storage` trỏ đến khóa backend trong extension |
| Pipeline không chạy dù component đã khai báo | Component chưa được tham chiếu trong service | Thêm ID vào đúng `service.pipelines` hoặc `service.extensions` |

Khi gặp lỗi khởi động, hãy đọc thông báo cấu hình của Collector/Jaeger trước. Những lỗi như component không tồn tại, ID không hợp lệ, tham chiếu thiếu hoặc field sai schema thường xuất hiện ngay khi cấu hình được nạp. Không nên sửa nhiều tên cùng lúc vì sẽ khó xác định tham chiếu nào gây lỗi.

## 10. Quy trình xây dựng cấu hình nhiều instance

Một quy trình an toàn để thêm nhiều cấu hình cho cùng type:

1. Xác định nhu cầu tách biệt: endpoint, protocol, batch policy, đích export hay chính sách lưu trữ.
2. Chọn component type đã có trong Jaeger v2 distribution.
3. Đặt component ID theo `type/name`; bảo đảm name mô tả vai trò.
4. Khai báo mỗi ID đúng một lần với cấu hình đầy đủ.
5. Tham chiếu ID chính xác trong pipeline tương ứng.
6. Kiểm tra thứ tự processor và danh sách exporter; xác nhận fan-out nếu có nhiều đích.
7. Kiểm tra extension/backend reference, đặc biệt khi exporter Jaeger storage dùng tên backend.
8. Nạp cấu hình trong môi trường kiểm thử, xem log khởi động và gửi trace thử đến từng receiver.
9. Truy vấn trace trong Jaeger để xác minh dữ liệu đến đúng storage và không bị gửi lặp ngoài ý muốn.
10. Theo dõi CPU, bộ nhớ, connection, queue và dropped spans sau khi đưa cấu hình vào hoạt động.

## 11. Tóm tắt

Component ID của OpenTelemetry Collector có dạng `type[/name]`. Type chọn loại component; name phân biệt nhiều cấu hình/instance cùng type. Pipeline ID là định danh riêng cho luồng traces, metrics hoặc logs. Khai báo component chưa làm nó tự chạy: pipeline và service extension phải tham chiếu đúng ID.

Trong Jaeger v2, cách đặt tên này giúp tổ chức nhiều OTLP receiver, batch processor, exporter và storage exporter. Dùng chung một ID khi muốn chia sẻ component instance; tạo ID riêng khi cần endpoint, tham số hoặc trạng thái độc lập. Luôn xác minh component có trong bản dựng, phân biệt exporter ID với storage backend name và kiểm tra toàn bộ tham chiếu trước khi triển khai.
