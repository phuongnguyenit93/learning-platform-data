# Phát hiện khóa không được hỗ trợ, tham chiếu sai và thành phần chưa kích hoạt

Khi cấu hình Jaeger v2, một file YAML có thể trông hợp lệ nhưng pipeline vẫn không hoạt động như mong đợi. Nguyên nhân thường thuộc ba nhóm: **khóa cấu hình không được component hỗ trợ**, **tham chiếu sai ID component hoặc backend**, và **component đã khai báo nhưng chưa được kích hoạt trong `service`**. Ngoài ra, một cấu hình có thể khởi động thành công nhưng dữ liệu vẫn đi sai đường, chẳng hạn receiver nhận trace nhưng exporter ghi vào backend khác với backend mà Query đọc.

Jaeger v2 sử dụng mô hình cấu hình của OpenTelemetry Collector. Vì vậy, cần kiểm tra cả cú pháp YAML, component có trong binary đang chạy, cấu trúc cấu hình của từng component và cách các component được nối trong pipeline. Bài này trình bày cách phân loại lỗi, nhận diện thông báo thường gặp và sửa cấu hình có kiểm soát để tìm đúng nguyên nhân.

## 1. Ba lớp kiểm tra cấu hình

Không phải mọi lỗi cấu hình đều là lỗi cú pháp YAML. Nên tách việc kiểm tra thành ba lớp:

| Lớp | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| Cú pháp và kiểu dữ liệu | YAML có parse được không? Giá trị có đúng kiểu không? | Thụt lề sai, dấu `:` thiếu, dùng chuỗi thay cho danh sách |
| Schema và component | Component có tồn tại trong binary? Khóa có được component hỗ trợ? | Dùng exporter chưa được build kèm, viết sai tên khóa hoặc đặt khóa ở sai cấp |
| Liên kết và kích hoạt | ID có khớp không? Component đã được nối vào pipeline hoặc `service.extensions` chưa? | Pipeline tham chiếu `otlp/receiver` trong khi chỉ khai báo `otlp`; receiver chưa được kích hoạt |

Một file vượt qua lớp cú pháp vẫn có thể thất bại ở lớp schema. Tương tự, cấu hình có thể vượt qua cả hai lớp đầu nhưng không nhận dữ liệu vì component chưa được tham chiếu. Khi chẩn đoán, hãy xác định lỗi đang thuộc lớp nào trước khi thay đổi YAML.

## 2. Nhận biết khóa không được hỗ trợ

Mỗi component có schema cấu hình riêng. Ví dụ, receiver OTLP có các khóa `protocols`, `grpc`, `http` và `endpoint`; batch processor có các khóa như `timeout`, `send_batch_size` và `send_batch_max_size`. Khóa hợp lệ ở một component không nhất thiết hợp lệ ở component khác.

Ví dụ cấu hình sai do đặt tên khóa không đúng:

```yaml
processors:
  batch:
    batch_size: 1024       # Không phải khóa chuẩn send_batch_size
    timeout_seconds: 5    # Không phải khóa timeout
```

Cấu hình đúng theo các khóa thường dùng của batch processor:

```yaml
processors:
  batch:
    send_batch_size: 1024
    timeout: 5s
```

Khi component không nhận ra khóa, Collector có thể báo lỗi dạng `invalid keys`, `unknown field`, `cannot unmarshal` hoặc thông báo tương tự. Câu chữ cụ thể phụ thuộc component, phiên bản và cách cấu hình được giải mã. Một số trường hợp, khóa sai có thể bị bỏ qua hoặc không tạo ra hành vi mà người cấu hình mong đợi; vì thế không nên chỉ dựa vào việc tiến trình khởi động thành công.

### Phân biệt khóa sai và component sai

- **Khóa sai:** loại component đã tồn tại, nhưng trường bên trong không thuộc schema của component đó. Ví dụ `batch_size` thay vì `send_batch_size`.
- **Component không tồn tại:** cấu hình khai báo một loại component mà binary hiện tại không chứa, chẳng hạn một exporter hoặc processor chỉ có trong distribution khác.
- **Khóa đặt sai cấp:** trường có thể hợp lệ nhưng được đặt nhầm dưới `service`, `receivers` hoặc một component khác.
- **Sai kiểu dữ liệu:** schema yêu cầu duration như `5s` nhưng YAML cung cấp giá trị không thể chuyển đổi; hoặc yêu cầu danh sách nhưng lại nhận chuỗi đơn.

Ví dụ endpoint thuộc protocol của receiver OTLP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
```

Đặt `endpoint` ngang hàng với `protocols` sẽ làm thay đổi cấu trúc dữ liệu mà receiver nhận được. Khi gặp lỗi, hãy đối chiếu đường dẫn đầy đủ của khóa trong tài liệu component đúng phiên bản, không chỉ tìm từ khóa giống tên.

## 3. Kiểm tra component có được binary hỗ trợ không

Jaeger v2 được đóng gói với một tập component cụ thể. Không thể giả định mọi receiver, processor, exporter, connector hoặc extension có trong mọi bản OpenTelemetry Collector đều có mặt trong Jaeger binary đang chạy.

Ví dụ, file YAML có thể khai báo:

```yaml
exporters:
  some_backend_exporter:
    endpoint: backend.example:1234
```

Nếu binary không có factory cho loại exporter đó, tiến trình có thể báo lỗi không nhận diện component hoặc không tạo được cấu hình. Tên `some_backend_exporter` ở ví dụ chỉ là placeholder; hãy dùng đúng component được hỗ trợ trong Jaeger distribution của môi trường.

Khi xác minh component:

1. Ghi lại phiên bản Jaeger và loại binary/container image đang chạy.
2. Đọc tài liệu cấu hình Jaeger v2 tương ứng với phiên bản đó.
3. Xác nhận component thuộc distribution được đóng gói, thay vì suy luận từ tài liệu của Collector Contrib hoặc một bản Collector khác.
4. Đọc log khởi động để tìm component ID và loại component bị từ chối.
5. Nếu cần đổi component, kiểm tra cấu hình thay thế có tương thích với pipeline và backend hiện tại không.

Không nên thay Jaeger binary bằng một Collector distribution khác chỉ để làm cho một component lạ được nhận diện nếu chưa đánh giá các extension riêng của Jaeger như storage và query. Các component Jaeger-specific phải có trong binary cuối cùng.

## 4. Phát hiện tham chiếu sai component ID

Trong Collector, ID component có dạng `type` hoặc `type/name`. Phần tên sau dấu `/` là một phần của ID. Khi khai báo và tham chiếu, tên phải khớp chính xác.

Ví dụ khai báo:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
```

Pipeline sau đây tham chiếu sai receiver ID:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp/receiver]  # Sai: ID này chưa được khai báo
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Sửa thành ID đã khai báo:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Một số lỗi tham chiếu phổ biến:

| Tham chiếu | Nguyên nhân | Cách sửa |
|---|---|---|
| `otlp/receiver` nhưng chỉ khai báo `otlp` | Tên instance không khớp | Dùng `otlp` hoặc khai báo đúng instance `otlp/receiver` |
| `batch` trong pipeline nhưng không có `processors.batch` | Component chưa được khai báo | Khai báo processor `batch` hoặc bỏ khỏi pipeline nếu không cần |
| `jaeger_storage_exporter` nhưng exporter có tên `jaeger_storage_exporter/primary` | Thiếu phần tên instance | Tham chiếu đầy đủ `jaeger_storage_exporter/primary` |
| `spanmetrics` trong pipeline metrics nhưng connector chưa được khai báo | Connector ID không tồn tại | Khai báo `connectors.spanmetrics` và nối cả hai pipeline |

Đừng nhầm tên loại component với ID đầy đủ. Hai exporter cùng loại `otlp` nhưng có tên instance khác nhau có thể gửi đến hai endpoint riêng; pipeline phải tham chiếu đúng instance mà nó cần dùng.

## 5. Phân biệt khai báo và kích hoạt component

Một component xuất hiện ở cấp cao nhất chưa có nghĩa là nó đã chạy. Collector chỉ tạo pipeline từ các tham chiếu trong phần `service`.

Ví dụ receiver đã được khai báo:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
```

Nhưng nếu pipeline traces chỉ tham chiếu receiver khác:

```yaml
service:
  pipelines:
    traces:
      receivers: [zipkin]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

thì receiver `otlp` không tham gia pipeline traces. Ứng dụng gửi OTLP đến cổng 4317 có thể không nhận được dữ liệu như mong đợi. Cần thêm `otlp` vào danh sách receiver của pipeline và bảo đảm component `zipkin` cũng chỉ tồn tại nếu thực sự cần dùng.

Extension cũng cần được kích hoạt riêng. Ví dụ, khai báo:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
```

nhưng không thêm `health_check` vào `service.extensions` thì endpoint health check sẽ không được khởi động. Tương tự, Jaeger storage và query extensions phải được khai báo và kích hoạt theo cấu hình Jaeger v2 tương ứng.

Connector có hai vai trò trong hai pipeline: nó xuất dữ liệu từ pipeline nguồn và nhận dữ liệu ở pipeline đích. Nếu chỉ nối connector ở một phía, đường chuyển đổi không hoàn chỉnh. Ví dụ:

```yaml
connectors:
  spanmetrics: {}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, spanmetrics]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [otlp/metrics]
```

Đoạn trên chỉ minh họa cách nối connector; các component còn lại như `otlp`, `batch`, `jaeger_storage_exporter` và `otlp/metrics` phải được khai báo đầy đủ. `spanmetrics` cần có trong distribution và cấu hình cụ thể phải khớp phiên bản component.

## 6. Phát hiện cấu hình storage và Query không thống nhất

Một lỗi có thể không làm Jaeger dừng khởi động: exporter ghi trace thành công vào một backend, nhưng Query đọc backend khác. Khi đó, receiver và exporter có thể hoạt động bình thường, trong khi Search vẫn không tìm thấy trace.

Ví dụ cấu hình không thống nhất:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory: {}
      secondary:
        memory: {}
  jaeger_query:
    storage:
      traces: secondary

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
```

Exporter ghi vào `primary`, còn Query đọc `secondary`. Nếu mục tiêu là xem trace vừa ghi, hai tham chiếu cần thống nhất:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
```

Trong cấu hình thực tế, backend có thể là Elasticsearch, OpenSearch hoặc storage khác được Jaeger hỗ trợ. Hãy so sánh tên backend và các tham số kết nối ở hai phía. Nếu dùng cùng tên nhưng khác cluster hoặc namespace, dữ liệu vẫn có thể tách biệt. Cần xác nhận endpoint, tenant/index, thông tin xác thực và cấu hình TLS.

## 7. Kiểm tra cấu hình trước khi chạy

Quy trình xác minh nên bắt đầu từ binary Jaeger v2 thực tế, vì component và schema phụ thuộc phiên bản:

1. Ghi lại image tag hoặc phiên bản binary đang chạy; tránh dùng `latest` làm bằng chứng về phiên bản đã kiểm thử.
2. Xem trợ giúp CLI của đúng binary để xác nhận cách truyền file cấu hình và các lệnh được hỗ trợ.
3. Đọc file YAML để kiểm tra thụt lề, dấu câu, kiểu dữ liệu và các ID tham chiếu.
4. Đối chiếu từng component với tài liệu Jaeger v2 cùng phiên bản và distribution đang dùng.
5. Khởi chạy trong môi trường local hoặc staging, quan sát log từ đầu đến khi pipeline sẵn sàng.
6. Gửi một trace thử nghiệm và xác minh nó xuất hiện trong Jaeger Query.

Ví dụ kiểm tra CLI trước khi chạy:

```bash
jaeger --help
```

Nếu binary của phiên bản đang dùng hỗ trợ tham số `--config`, có thể khởi chạy với file cấu hình cụ thể theo cách sau:

```bash
jaeger --config ./jaeger.yaml
```

Tên lệnh, tham số và cơ chế kiểm tra cấu hình phải được xác nhận bằng trợ giúp của binary Jaeger đang triển khai. Không giả định một lệnh `validate` của bản OpenTelemetry Collector khác có thể xác minh đầy đủ Jaeger v2: validator generic có thể không có các component Jaeger-specific, dẫn đến kết quả không tương ứng với binary thực tế.

Khởi động thành công là một bước kiểm tra, không phải bằng chứng pipeline end-to-end đã hoạt động. Sau khi khởi động, cần gửi trace OTLP và kiểm tra Search, trace view, log exporter cùng metric receiver/exporter.

## 8. Đọc thông báo lỗi và tìm đúng khóa hoặc ID

Thông báo lỗi thường chứa tên component hoặc đường dẫn cấu hình. Khi đọc log, tập trung vào:

- Loại component và instance ID, ví dụ `otlp`, `batch` hoặc `jaeger_storage_exporter`.
- Đường dẫn khóa gây lỗi, ví dụ `protocols.grpc.endpoint` hoặc `send_batch_size`.
- Loại lỗi: không nhận diện component, khóa không hợp lệ, không giải mã được giá trị, không tìm thấy ID tham chiếu hoặc không khởi tạo được backend.
- Giai đoạn phát sinh: parse cấu hình, tạo component, nối pipeline, khởi động extension hay xử lý dữ liệu lúc runtime.

Không nên sửa theo phỏng đoán từ một dòng log rút gọn. Đọc phần nguyên nhân đi kèm, đối chiếu đường dẫn khóa và component version, sau đó chỉ thay đổi phần liên quan. Nếu log nói component không tồn tại, việc đổi một khóa bên trong component sẽ không giải quyết được lỗi factory.

## 9. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Bước xác minh |
|---|---|---|
| Jaeger thoát ngay khi khởi động | YAML sai cú pháp, khóa không hợp lệ hoặc component không được hỗ trợ | Đọc log khởi động, xác định giai đoạn parse hay tạo component và kiểm tra schema đúng phiên bản |
| Báo không tìm thấy component | Sai loại component hoặc binary không chứa component | Xác minh component ID, image tag và danh sách component của distribution |
| Báo không tìm thấy receiver/processor/exporter | ID trong pipeline khác ID khai báo | So sánh chính xác `type/name` ở hai nơi |
| Không nhận trace dù cổng mở | Receiver chưa được kích hoạt trong pipeline hoặc client dùng sai giao thức | Kiểm tra `service.pipelines.traces.receivers`, endpoint và protocol |
| Receiver accepted tăng nhưng exporter sent không tăng | Processor loại dữ liệu, exporter lỗi hoặc pipeline chưa nối đúng | Kiểm tra thứ tự processor, log exporter và metric sent/failed |
| Exporter sent tăng nhưng Search không có trace | Query đọc sai backend, sai tenant/index hoặc khoảng thời gian không phù hợp | So sánh storage exporter với Query, mở rộng Lookback và kiểm tra retention |
| Health check không phản hồi | Extension chưa bật hoặc endpoint bind/cổng không đúng | Kiểm tra `service.extensions`, endpoint và Service/probe của Kubernetes |
| Metric không được tạo từ trace | Connector chưa được nối đủ hai pipeline hoặc metrics exporter không hoạt động | Kiểm tra connector ở exporter của traces và receiver của metrics |

### Quy trình lần theo đường dữ liệu

```text
Ứng dụng
   |
   v
OTLP receiver ---- Không nhận? Kiểm tra endpoint, protocol, pipeline
   |
   v
Processors -------- Span bị loại? Kiểm tra filter, sampling, thứ tự
   |
   v
Storage exporter -- Ghi thất bại? Kiểm tra log, TLS, backend, retry
   |
   v
Trace storage ----- Đúng backend/tenant/index chưa?
   |
   v
Jaeger Query ------ Đọc đúng backend và khoảng thời gian chưa?
   |
   v
Jaeger UI
```

Metric nội bộ của Collector có thể hỗ trợ phân biệt receiver đã nhận span và exporter đã gửi span. Một số tên metric thường gặp là `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans`, `otelcol_exporter_sent_spans` và `otelcol_exporter_send_failed_spans`; tên cụ thể có thể thay đổi theo phiên bản và cấu hình telemetry. Kết hợp metric với log giúp tìm ranh giới đầu tiên mà dữ liệu bị dừng.

## 10. Thực hành sửa ba lỗi cấu hình thường gặp

Giả sử một file cấu hình local gặp ba vấn đề: batch processor dùng khóa sai, pipeline tham chiếu nhầm receiver ID và OTLP receiver chưa được kích hoạt. Cách xử lý:

1. Đọc log khởi động để xác định khóa batch bị từ chối hoặc không có tác dụng.
2. Đối chiếu cấu hình batch theo phiên bản component và sửa thành `send_batch_size` cùng `timeout` đúng kiểu duration.
3. So sánh ID receiver trong `receivers` với ID trong `service.pipelines.traces.receivers`; sửa để trùng nhau.
4. Xác nhận pipeline traces thực sự liệt kê `otlp` và exporter storage mong muốn.
5. Khởi động lại bằng đúng binary Jaeger v2, kiểm tra log không còn lỗi cấu hình.
6. Gửi một trace thử nghiệm và tìm theo service trong Jaeger UI.
7. Nếu trace vẫn không xuất hiện, tiếp tục kiểm tra exporter, backend và Query; không quay lại sửa khóa đã được xác minh.

Sau khi sửa, lưu cấu hình đã kiểm thử cùng phiên bản Jaeger, endpoint, backend và kết quả gửi trace. Điều này giúp phân biệt thay đổi YAML với thay đổi image hoặc storage khi lỗi tái diễn.

## 11. Checklist review cấu hình

- [ ] YAML parse được và thụt lề đúng.
- [ ] Các khóa nằm đúng cấp và đúng schema của component.
- [ ] Component có trong binary/distribution Jaeger v2 đang chạy.
- [ ] Mọi ID `type/name` trong pipeline khớp với ID khai báo.
- [ ] Receiver và exporter đã được nối vào pipeline traces phù hợp.
- [ ] Extension cần thiết đã được liệt kê trong `service.extensions`.
- [ ] Connector được tham chiếu ở cả pipeline nguồn và pipeline đích.
- [ ] Jaeger storage exporter và Query sử dụng cùng backend logic, tenant và index cần thiết.
- [ ] Sampling/filter không loại dữ liệu mà bài kiểm tra cần quan sát.
- [ ] Endpoint, giao thức, TLS, cổng và quyền truy cập phù hợp với nơi gửi dữ liệu.
- [ ] Log khởi động sạch lỗi cấu hình và trace thử nghiệm xuất hiện trong Search.
- [ ] Phiên bản Jaeger và file cấu hình đã kiểm thử được ghi nhận cùng nhau.

Khi cấu hình Jaeger v2, hãy xác minh riêng cú pháp, schema, component ID và trạng thái kích hoạt. Sau đó kiểm tra đường dữ liệu từ receiver đến Query bằng một trace thử nghiệm. Cách kiểm tra theo lớp giúp phân biệt lỗi cấu hình tĩnh với lỗi xảy ra khi xử lý dữ liệu, đồng thời rút ngắn thời gian chẩn đoán khi Jaeger không nhận hoặc không hiển thị trace.
