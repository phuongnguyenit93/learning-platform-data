# Khai báo thành phần và kích hoạt chúng trong service.pipelines hoặc service.extensions

Jaeger v2 sử dụng mô hình cấu hình của OpenTelemetry Collector. Trong mô hình này, khai báo một component ở phần top-level mới chỉ mô tả cách component được cấu hình. Component chỉ tham gia hoạt động khi được kích hoạt trong khối `service`: receiver, processor, exporter và connector được nối vào `service.pipelines`; extension được liệt kê trong `service.extensions`.

Đây là điểm quan trọng khi đọc hoặc viết cấu hình Jaeger v2. Một receiver OTLP có thể được khai báo đúng nhưng ứng dụng vẫn không gửi được trace nếu receiver chưa được thêm vào traces pipeline. Tương tự, extension storage hoặc query có thể có cấu hình đầy đủ nhưng không khởi động nếu chưa được kích hoạt trong `service.extensions`. Cần phân biệt ba việc: khai báo component, tham chiếu component trong service và cấu hình kết nối giữa các component.

## 1. Cấu trúc cấu hình Collector

Một cấu hình Collector thường gồm hai nhóm:

- **Khai báo component** ở top-level: `receivers`, `processors`, `exporters`, `connectors`, `extensions` và một số section khác tùy bản phân phối.
- **Kích hoạt và kết nối component** trong `service`: `pipelines` xác định đường đi của telemetry; `extensions` bật các chức năng dùng chung của tiến trình.

```mermaid
flowchart TB
    subgraph Definitions[Định nghĩa component ở top-level]
      R[receivers]
      P[processors]
      E[exporters]
      C[connectors]
      X[extensions]
    end
    subgraph Service[Khối service kích hoạt component]
      SP[service.pipelines]
      SX[service.extensions]
    end
    R --> SP
    P --> SP
    E --> SP
    C --> SP
    X --> SX
```

Sơ đồ thể hiện nguyên tắc tham chiếu. Connector được khai báo trong `connectors` và thường được nối vào pipeline như một exporter ở pipeline nguồn, đồng thời như một receiver ở pipeline đích. Extension được khai báo trong `extensions` và được bật qua `service.extensions`.

## 2. Component là gì?

| Loại component | Vai trò | Nơi kích hoạt |
| --- | --- | --- |
| Receiver | Nhận telemetry từ ứng dụng hoặc hệ thống khác | `service.pipelines.<signal>.receivers` |
| Processor | Xử lý telemetry trước khi gửi tiếp | `service.pipelines.<signal>.processors` |
| Exporter | Gửi telemetry tới storage hoặc backend đích | `service.pipelines.<signal>.exporters` |
| Connector | Nối đầu ra của một pipeline với đầu vào của pipeline khác | Được tham chiếu ở exporter của pipeline nguồn và receiver của pipeline đích |
| Extension | Cung cấp chức năng dùng chung cho tiến trình Collector | `service.extensions` |

`signal` là loại dữ liệu của pipeline, thường gặp là `traces`, `metrics` hoặc `logs` trong Collector. Jaeger tập trung vào trace; khả năng chạy các pipeline khác tùy component và bản phân phối Jaeger v2 đang sử dụng. Không thể đưa một component chỉ hỗ trợ metrics vào traces pipeline rồi kỳ vọng nó xử lý span.

Ví dụ, OTLP receiver nhận trace, batch processor gom span thành lô và storage exporter ghi trace vào backend. Chúng tạo thành một đường xử lý dữ liệu. Một health check extension lại không nằm giữa receiver và exporter; nó cung cấp endpoint kiểm tra trạng thái của tiến trình và cần được bật riêng.

## 3. Khai báo component ở top-level

Mỗi loại component có section riêng. Cấu hình của component nằm dưới một định danh. Định danh thường có dạng `type` hoặc `type/name`, trong đó phần sau dấu `/` là tên instance tùy chọn.

Ví dụ khai báo receiver OTLP và hai processor:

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
    limit_percentage: 75
  batch:
    timeout: 1s
```

Ở đây `otlp` là ID của receiver; `memory_limiter` và `batch` là ID của hai processor. Cấu hình trên chưa tự bật các component. Chúng chỉ trở thành một phần của tiến trình khi được tham chiếu trong `service.pipelines`.

Tương tự, có thể khai báo storage exporter:

```yaml
exporters:
  jaeger_storage:
    trace_storage: primary
```

Định nghĩa này cho biết exporter ghi trace vào backend logic tên `primary`. Backend đó phải được cấu hình bởi storage extension tương ứng và extension phải được kích hoạt. Cú pháp chi tiết của backend phụ thuộc storage plugin có trong bản Jaeger v2 được đóng gói; không nên sao chép một khối backend từ phiên bản khác mà chưa kiểm tra tính tương thích.

## 4. Kích hoạt receiver, processor và exporter trong service.pipelines

`service.pipelines` mô tả các đường xử lý dữ liệu. Mỗi pipeline có một loại tín hiệu và danh sách component theo thứ tự xử lý:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage]
```

Pipeline `traces` ở ví dụ này có luồng:

1. Receiver `otlp` tiếp nhận trace.
2. Processor `memory_limiter` bảo vệ bộ nhớ của tiến trình.
3. Processor `batch` gom span thành lô.
4. Exporter `jaeger_storage` ghi trace vào backend `primary`.

Thứ tự processor trong danh sách là thứ tự xử lý. Nếu thêm filter, transform hoặc sampling, cần đặt chúng đúng vị trí và đánh giá tác động. Ví dụ, filter loại span trước tail sampling có thể khiến chính sách lấy mẫu không còn đủ dữ liệu để nhận diện trace lỗi.

Chỉ component được liệt kê trong pipeline mới tham gia pipeline đó. Nếu cấu hình có receiver `otlp` nhưng `service.pipelines.traces.receivers` không tham chiếu nó, receiver sẽ không được dùng để tiếp nhận trace qua pipeline này. Nếu exporter được khai báo nhưng không được đưa vào `exporters`, span sẽ không đi tới backend thông qua pipeline đó.

Một pipeline cần có receiver và exporter phù hợp với mục tiêu xử lý. Nếu chỉ khai báo receiver mà không có exporter đích, không có đường hoàn chỉnh để gửi dữ liệu ra ngoài. Tương tự, processor không tự nhận telemetry nếu không được đặt trong một pipeline.

## 5. Kích hoạt extension trong service.extensions

Extension là component cung cấp chức năng cho toàn bộ tiến trình hoặc cho một nhóm chức năng khác. Chúng không được nối vào chuỗi receiver → processor → exporter như một bước xử lý span. Các extension được khai báo trong section `extensions` và được kích hoạt bằng danh sách `service.extensions`.

Ví dụ minh họa một cấu hình Jaeger storage và query extension:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        # Cấu hình backend theo storage plugin được hỗ trợ
  jaeger_query:
    storage:
      traces: primary

service:
  extensions: [jaeger_storage, jaeger_query]
```

Trong ví dụ, `jaeger_storage` extension đăng ký backend logic `primary`; `jaeger_query` được cấu hình đọc trace từ backend đó. Danh sách `service.extensions` yêu cầu Collector khởi tạo các extension này khi service chạy. Nếu bỏ một extension khỏi danh sách, việc chỉ khai báo section ở top-level không có nghĩa extension sẽ được bật.

Với extension health check hoặc profiling, nguyên tắc cũng giống vậy:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [health_check, pprof]
```

Đây là ví dụ theo cấu trúc Collector. Chỉ sử dụng `health_check` hoặc `pprof` nếu component có trong bản Jaeger v2 đang chạy và các trường cấu hình phù hợp với phiên bản đó. Endpoint profiling nên giới hạn trong phạm vi quản trị tin cậy; không công bố rộng ra mạng không tin cậy.

Một extension có thể cung cấp tài nguyên mà component khác cần. Ví dụ, Jaeger Query cần tham chiếu storage backend để đọc trace. Vì vậy, hãy kiểm tra cả hai điều kiện: extension được bật và các tham chiếu backend của extension khớp với exporter.

## 6. Kết nối connector giữa các pipeline

Connector là thành phần nối hai pipeline. Nó được khai báo trong section `connectors`, nhưng ID connector được tham chiếu ở hai vị trí:

- Như một exporter của pipeline nguồn.
- Như một receiver của pipeline đích.

Ví dụ khái niệm:

```yaml
connectors:
  example_connector:
    # Các tùy chọn tùy connector cụ thể

service:
  pipelines:
    traces/source:
      receivers: [otlp]
      processors: [batch]
      exporters: [example_connector]
    metrics/derived:
      receivers: [example_connector]
      processors: [batch]
      # prometheus cần được khai báo trong section exporters riêng
      exporters: [prometheus]
```

Ví dụ trên chỉ minh họa cách tham chiếu connector ở hai pipeline, không chỉ định một connector cụ thể có sẵn trong Jaeger v2. Connector thực tế phải hỗ trợ loại tín hiệu đầu ra và đầu vào tương ứng, đồng thời phải được đóng gói trong bản phân phối. Nếu connector chỉ được khai báo nhưng không được tham chiếu ở cả hai đầu cần thiết, nó không tạo ra luồng dữ liệu mong muốn.

Không cần thêm connector nếu mục tiêu chỉ là nhận OTLP và ghi trace vào Jaeger storage. Hãy bắt đầu bằng pipeline traces đơn giản, sau đó chỉ thêm connector khi cần chuyển đổi hoặc kết nối luồng dữ liệu giữa các pipeline.

## 7. Định danh component và nhiều instance cùng loại

Một Collector có thể cần nhiều instance của cùng loại component, ví dụ hai OTLP receiver lắng nghe trên các địa chỉ hoặc cổng khác nhau. Khi đó, dùng component ID có tên instance:

```yaml
receivers:
  otlp/public:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
  otlp/internal:
    protocols:
      grpc:
        endpoint: 127.0.0.1:14317

service:
  pipelines:
    traces:
      receivers: [otlp/public, otlp/internal]
      processors: [batch]
      exporters: [jaeger_storage]
```

Trong trường hợp này, `otlp/public` và `otlp/internal` là hai instance khác nhau của cùng loại receiver `otlp`. Cả hai được kích hoạt vì đều xuất hiện trong danh sách receiver của pipeline. Tên instance giúp cấu hình nhiều listener mà không trùng ID.

Một số lưu ý khi đặt ID:

- Phần loại component phải đúng với component builder được hỗ trợ.
- Phần tên instance phải nhất quán ở nơi khai báo và nơi tham chiếu.
- Không khai báo hai component cùng ID trong một section.
- Không nhầm ID component với tên pipeline; `traces` là pipeline mặc định theo signal, còn `traces/source` là pipeline có tên instance.
- Tên instance nên phản ánh vai trò hoặc luồng dữ liệu, không nên chứa thông tin bí mật.

## 8. Ví dụ cấu hình Jaeger v2 tổng hợp

Ví dụ sau ghép receiver, processor, storage exporter, storage extension, query extension và khối `service`. Phần cấu hình backend được để dưới dạng chú thích vì phải thay bằng cấu hình hợp lệ của storage plugin đã chọn.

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
    limit_percentage: 75
  batch:
    timeout: 1s

exporters:
  jaeger_storage:
    trace_storage: primary

extensions:
  jaeger_storage:
    backends:
      primary:
        # Thay bằng cấu hình backend hợp lệ cho distribution đang dùng
  jaeger_query:
    storage:
      traces: primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage]
```

Đây là ví dụ cấu trúc để học cách kích hoạt component, không phải file cấu hình production hoàn chỉnh. Để chạy được, phải thay phần backend bằng cấu hình hợp lệ, xác nhận exporter và extension có trong Jaeger binary/image, đồng thời kiểm tra schema cấu hình đúng phiên bản. Nếu bản phân phối dùng storage backend hoặc component ID khác, cần điều chỉnh cả phần khai báo và tham chiếu.

Điểm cần đối chiếu trong ví dụ:

| Khai báo | Tham chiếu kích hoạt | Kết quả |
| --- | --- | --- |
| `receivers.otlp` | `service.pipelines.traces.receivers` | Nhận trace OTLP |
| `processors.memory_limiter` | `service.pipelines.traces.processors` | Bảo vệ bộ nhớ pipeline |
| `processors.batch` | `service.pipelines.traces.processors` | Gom span thành batch |
| `exporters.jaeger_storage` | `service.pipelines.traces.exporters` | Ghi trace vào backend logic `primary` |
| `extensions.jaeger_storage` | `service.extensions` | Khởi tạo storage backend |
| `extensions.jaeger_query` | `service.extensions` | Khởi tạo khả năng truy vấn dùng backend `primary` |

## 9. Lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Ứng dụng gửi OTLP nhưng receiver không nhận | Receiver được khai báo nhưng không nằm trong traces pipeline; sai port hoặc protocol | Kiểm tra `service.pipelines.traces.receivers`, endpoint và log khởi động |
| Processor không chạy | ID processor không được liệt kê hoặc viết sai | Đối chiếu section `processors` với danh sách `service.pipelines.traces.processors` |
| Trace không được ghi | Exporter chưa được kích hoạt hoặc pipeline không tham chiếu exporter | Kiểm tra `service.pipelines.traces.exporters` và lỗi exporter |
| Storage extension không khởi động | Extension thiếu trong `service.extensions` hoặc backend config không hợp lệ | Kiểm tra extension ID, backend và log khởi tạo |
| Query không tìm thấy dữ liệu | Query extension chưa bật hoặc đọc backend khác exporter | Đối chiếu `service.extensions` và tên backend logic |
| Connector không truyền dữ liệu | Chỉ nối một đầu hoặc signal không tương thích | Kiểm tra connector được dùng ở exporter pipeline nguồn và receiver pipeline đích |
| Collector báo component không tồn tại | Component không có trong binary/image hoặc sai loại ID | Kiểm tra distribution và tên component được hỗ trợ |
| Cấu hình hợp lệ nhưng component không hoạt động như mong muốn | Pipeline đúng loại signal nhưng component không hỗ trợ signal đó hoặc thứ tự xử lý không phù hợp | Kiểm tra capability và thứ tự receiver/processor/exporter |

Một lỗi thường gây nhầm lẫn là khai báo component nhưng quên kích hoạt. Hãy kiểm tra cả hai phần của cấu hình thay vì chỉ tìm thấy tên component trong YAML. Một lỗi khác là bật extension nhưng quên cấu hình extension phụ thuộc, ví dụ query extension trỏ tới backend logic không tồn tại.

## 10. Quy trình kiểm tra cấu hình

Trước khi triển khai cấu hình mới, thực hiện kiểm tra theo thứ tự:

1. **Xác nhận component có sẵn.** Kiểm tra Jaeger v2 binary/image đang dùng chứa receiver, processor, exporter, connector và extension được yêu cầu.
2. **Kiểm tra section khai báo.** Đảm bảo mỗi component nằm đúng section top-level và có cấu hình hợp lệ theo phiên bản.
3. **Kiểm tra component ID.** So khớp tên ở nơi khai báo với tên được tham chiếu trong `service`.
4. **Kiểm tra traces pipeline.** Đảm bảo receiver, processor và exporter được nối đúng thứ tự và đúng loại tín hiệu.
5. **Kiểm tra extension.** Đảm bảo extension cần thiết được liệt kê trong `service.extensions` và các tham chiếu nội bộ hợp lệ.
6. **Kiểm tra connector nếu có.** Đảm bảo nó nối đúng exporter của pipeline nguồn với receiver của pipeline đích.
7. **Kiểm tra backend.** Xác nhận storage exporter và query extension cùng tham chiếu backend logic dự kiến.
8. **Khởi động trong môi trường kiểm thử.** Đọc log khởi động để phát hiện component không tồn tại, lỗi schema, sai endpoint hoặc backend không sẵn sàng.
9. **Gửi trace thử.** Xác nhận OTLP receiver nhận dữ liệu, pipeline xử lý và trace có thể được truy vấn.
10. **Kiểm tra lỗi và metric.** Theo dõi số span vào/ra, export failure, queue, memory và lỗi storage sau khi thay đổi cấu hình.

Nếu phiên bản Jaeger v2 cung cấp lệnh kiểm tra hoặc xác thực cấu hình, dùng đúng lệnh theo tài liệu của phiên bản đó. Không giả định lệnh của một bản OpenTelemetry Collector đầy đủ cũng có mặt trong Jaeger distribution. Kiểm tra cấu hình tĩnh cũng không thay thế việc khởi động thử và gửi trace mẫu, vì một số lỗi chỉ xuất hiện khi component kết nối tới endpoint hoặc backend thực tế.

## 11. Nguyên tắc ghi nhớ

- Khai báo component ở top-level chỉ định nghĩa cách cấu hình; `service` mới quyết định component nào được chạy.
- Receiver, processor và exporter phải được nối trong `service.pipelines` của đúng signal.
- Extension phải được kích hoạt trong `service.extensions`.
- Connector cần được nối ở đầu ra pipeline nguồn và đầu vào pipeline đích.
- Component ID phải khớp chính xác giữa khai báo và tham chiếu; nhiều instance cùng loại dùng ID có phần tên sau dấu `/`.
- Storage exporter và query extension phải trỏ tới cùng backend logic để trace ghi vào có thể được tìm thấy.
- Chỉ dùng component thực sự có trong Jaeger v2 distribution đang triển khai và xác nhận schema theo phiên bản.

Khi nắm rõ sự khác nhau giữa khai báo và kích hoạt, người vận hành có thể đọc cấu hình Jaeger v2 theo đường đi của telemetry, tìm nhanh nguyên nhân receiver không nhận dữ liệu, processor không chạy, exporter không ghi hoặc extension không khởi động. Đây là nền tảng để cấu hình pipeline OTLP, storage và query một cách có thể kiểm chứng.
