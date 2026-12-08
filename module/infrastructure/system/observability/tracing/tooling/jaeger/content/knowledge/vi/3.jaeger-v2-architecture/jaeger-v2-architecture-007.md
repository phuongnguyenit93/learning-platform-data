# Receiver, processor, exporter, connector và extension liên hệ với nhau ra sao

Jaeger v2 được xây dựng trên nền tảng OpenTelemetry Collector. Vì vậy, cấu hình Jaeger v2 sử dụng mô hình component của Collector để tiếp nhận, xử lý, chuyển tiếp và phục vụ dữ liệu telemetry. Năm loại component thường gặp là **receiver**, **processor**, **exporter**, **connector** và **extension**. Chúng có vai trò khác nhau nhưng được ghép lại trong phần `service` để tạo thành một hệ thống chạy hoàn chỉnh.

Với trace, luồng cơ bản là receiver nhận span, processor xử lý span theo thứ tự khai báo, rồi exporter ghi hoặc gửi span đến đích. Connector có thể nối hai pipeline với nhau, ví dụ biến trace thành metric. Extension cung cấp dịch vụ hoặc khả năng dùng chung cho tiến trình Collector, chẳng hạn health check, cấu hình storage của Jaeger hoặc giao diện truy vấn. Hiểu quan hệ này giúp đọc cấu hình Jaeger v2, xác định component nào đang hoạt động và tìm đúng điểm gây mất dữ liệu.

## 1. Mô hình component và pipeline

Một file cấu hình Collector thường có hai phần lớn:

- Các mục khai báo component như `receivers`, `processors`, `exporters`, `connectors` và `extensions`. Mỗi mục mô tả loại component, tên định danh và cấu hình riêng.
- Mục `service` xác định extension nào được bật và các pipeline nào được chạy. Khai báo component ở phần đầu chưa có nghĩa là component đã tham gia xử lý dữ liệu; nó phải được tham chiếu trong `service.extensions` hoặc trong một pipeline.

Đối với pipeline trace, mô hình thông thường là:

```text
                    +--------------------+
                    |      Receiver      |
                    | nhận OTLP từ ứng   |
                    | dụng / Collector   |
                    +---------+----------+
                              |
                              v
                    +--------------------+
                    |     Processor      |
                    | lọc, lấy mẫu, batch|
                    | và làm giàu dữ liệu|
                    +---------+----------+
                              |
                              v
                    +--------------------+
                    |      Exporter      |
                    | ghi hoặc gửi trace |
                    +---------+----------+
                              |
                              v
                       Trace storage
```

Trong cấu hình thực tế, một pipeline có thể có nhiều receiver và nhiều exporter. Receiver có thể cấp dữ liệu cho nhiều pipeline; pipeline có thể gửi dữ liệu đến nhiều exporter. Connector tạo thêm một đường nối giữa pipeline, còn extension cung cấp dịch vụ bên ngoài luồng dữ liệu này.

## 2. Receiver: điểm tiếp nhận telemetry

Receiver nhận dữ liệu từ ứng dụng, agent hoặc một hệ thống telemetry khác. Nó chịu trách nhiệm mở endpoint hoặc kết nối với nguồn dữ liệu, giải mã giao thức và chuyển dữ liệu vào pipeline đúng loại tín hiệu.

Trong Jaeger v2, receiver phổ biến nhất cho trace là `otlp`. OTLP hỗ trợ gRPC và HTTP; các cổng mặc định thường dùng lần lượt là `4317` và `4318`. Cổng thực tế phụ thuộc endpoint được cấu hình và cách Service, Ingress hoặc proxy ánh xạ trong môi trường triển khai.

Ví dụ khai báo receiver OTLP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

Khai báo trên chỉ tạo cấu hình cho receiver. Để receiver thực sự nhận trace, cần thêm nó vào pipeline trong `service.pipelines`:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Một receiver có thể được dùng trong nhiều pipeline. Ví dụ, nếu cùng nguồn OTLP được đưa vào hai pipeline có mục tiêu khác nhau, hãy tham chiếu receiver trong cả hai pipeline và cân nhắc chi phí xử lý, sampling cũng như khả năng trùng lặp dữ liệu ở các đích.

Khi không thấy trace trong Jaeger, cần xác nhận ứng dụng gửi đúng endpoint, giao thức và đường mạng; receiver đang được bật trong pipeline traces; cổng đã được expose đúng; và log/metric của receiver không báo lỗi hoặc từ chối dữ liệu. Một receiver chỉ được khai báo mà không được tham chiếu trong pipeline sẽ không tạo ra luồng tiếp nhận hữu ích.

## 3. Processor: xử lý dữ liệu giữa đầu vào và đầu ra

Processor nhận telemetry từ receiver hoặc connector, xử lý dữ liệu rồi chuyển tiếp cho processor tiếp theo hoặc exporter. Processor được áp dụng theo đúng thứ tự trong danh sách `processors` của pipeline. Thứ tự có thể làm thay đổi kết quả: ví dụ, dữ liệu cần được chuẩn hóa trước khi lọc theo attribute; batch thường được đặt sau các processor biến đổi hoặc lọc.

Một số processor thường gặp:

| Processor | Vai trò | Trường hợp sử dụng |
|---|---|---|
| `memory_limiter` | Giới hạn bộ nhớ sử dụng và tạo áp lực ngược khi tiến trình gần vượt ngưỡng | Bảo vệ Collector khi lưu lượng tăng hoặc backend chậm |
| `batch` | Gom nhiều span thành lô trước khi xuất | Giảm số lần gửi và cải thiện hiệu suất exporter |
| `attributes` | Thêm, cập nhật hoặc xóa span attribute | Chuẩn hóa hoặc loại bỏ trường không cần thiết |
| `resource` | Thay đổi resource attribute | Chuẩn hóa metadata như môi trường hoặc namespace |
| `filter` | Loại bỏ telemetry theo điều kiện | Giảm dữ liệu không cần lưu hoặc chặn dữ liệu không phù hợp |
| `tail_sampling` | Quyết định giữ hay loại trace dựa trên dữ liệu trace đã nhận | Ưu tiên giữ trace có lỗi hoặc độ trễ cao |

Tên component và khả năng sử dụng phụ thuộc bản phân phối Collector được đóng gói trong Jaeger v2. Chỉ khai báo processor có trong binary đang chạy; nếu component không được build kèm, Collector có thể báo lỗi không nhận diện được component khi khởi động.

Ví dụ pipeline dùng `memory_limiter` trước `batch`:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Ở ví dụ này, dữ liệu đi qua `memory_limiter` trước rồi mới được gom lô. Giá trị bộ nhớ và kích thước batch chỉ mang tính minh họa; cần tính theo giới hạn container, tải thực tế và kích thước span. Batch có thể làm tăng độ trễ xuất một lượng nhỏ do chờ gom đủ dữ liệu hoặc hết thời gian flush.

### Sampling và processor

Sampling có thể được thực hiện ở SDK ứng dụng hoặc ở Collector. Head sampling trong SDK quyết định sớm khi tạo trace; dữ liệu không được lấy mẫu thường không được gửi đến Jaeger. Tail sampling trong Collector cần quan sát đủ các span của trace trước khi đưa ra quyết định, do đó thường cần giữ trạng thái và bộ nhớ trong một khoảng thời gian.

Khi dùng `tail_sampling`, cần bảo đảm các span thuộc cùng trace được định tuyến đến cùng collector hoặc cùng nhóm xử lý có trạng thái tương ứng. Nếu các span của một trace bị phân tán sang nhiều instance độc lập, processor có thể chỉ nhìn thấy một phần trace và quyết định sampling không chính xác. Cần cấu hình chính sách, thời gian chờ, giới hạn bộ nhớ và cơ chế định tuyến phù hợp với quy mô triển khai.

Processor có thể làm mất dữ liệu theo chủ đích, ví dụ filter hoặc sampling loại một số span. Vì vậy, khi trace thiếu một đoạn, hãy kiểm tra cả receiver lẫn thứ tự processor và chính sách sampling trước khi kết luận exporter hoặc storage bị lỗi.

## 4. Exporter: gửi telemetry đến đích

Exporter nhận dữ liệu đã qua processor và gửi dữ liệu đến hệ thống đích. Đích có thể là backend lưu trace, một Collector khác hoặc một hệ thống metric/log. Trong Jaeger v2, exporter lưu trữ Jaeger thường được cấu hình để ghi trace vào backend đã khai báo trong storage extension.

Ví dụ exporter Jaeger tham chiếu backend tên `primary`:

```yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: primary
```

Giá trị `primary` là tên backend được định nghĩa trong cấu hình storage của Jaeger. Exporter cần được tham chiếu trong pipeline traces; nếu chỉ khai báo mà không xuất hiện trong `service.pipelines.traces.exporters`, nó không nhận span từ pipeline đó.

Một pipeline có thể có nhiều exporter. Ví dụ, trace có thể vừa được ghi vào storage để truy vấn trong Jaeger, vừa được chuyển tiếp đến một Collector khác để xử lý thêm. Fan-out này làm tăng lưu lượng và chi phí; cần xem xét retry, timeout, backpressure và khả năng exporter chậm ảnh hưởng đến pipeline.

Exporter có thể báo lỗi do backend không khả dụng, thông tin xác thực sai, TLS không khớp, hết kết nối, giới hạn dung lượng hoặc timeout. Hãy theo dõi metric sent/failed của exporter và log lỗi. Nếu receiver accepted tăng nhưng exporter sent không tăng, đường xử lý phía sau receiver cần được kiểm tra.

## 5. Connector: nối các pipeline và chuyển đổi tín hiệu

Connector là component đặc biệt đóng vai trò exporter ở pipeline đầu ra và receiver ở pipeline đầu vào. Nhờ vậy, nó có thể nhận dữ liệu từ một pipeline, thực hiện tổng hợp hoặc chuyển đổi, rồi cung cấp dữ liệu cho pipeline khác. Connector không đơn thuần là một processor đặt giữa hai processor; nó tạo ranh giới giữa các pipeline.

Ví dụ thường gặp là `spanmetrics`: connector nhận span từ pipeline traces, tổng hợp các chỉ số như số lượng request, lỗi và histogram độ trễ, sau đó phát metric vào pipeline metrics.

```text
Pipeline traces
  OTLP receiver
      |
  processors
      |
  +---+----------------------------+
  |                                |
  v                                v
jaeger_storage_exporter        spanmetrics connector
  |                                |
  v                                v
Jaeger trace storage         Pipeline metrics
                                  |
                              metrics exporter
                                  |
                                  v
                           Metrics backend
```

Khai báo connector và tham chiếu nó ở hai pipeline theo hai vai trò:

```yaml
connectors:
  spanmetrics:
    namespace: traces

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter, spanmetrics]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [otlp/metrics]
```

Trong cấu hình hoàn chỉnh, cần khai báo thêm exporter `otlp/metrics` với endpoint của metrics Collector hoặc backend tương ứng. Cấu hình connector và các trường hỗ trợ thay đổi theo phiên bản component; ví dụ trên minh họa quan hệ pipeline, không phải một file triển khai hoàn chỉnh có thể áp dụng nguyên trạng. Connector `spanmetrics` cũng phải có trong bản phân phối Collector đang chạy.

Connector hữu ích khi cần tạo metric từ trace hoặc nối các pipeline tín hiệu. Pipeline traces vẫn có thể gửi span đến Jaeger storage trong khi cùng dữ liệu được đưa qua connector để tạo metric. Hai nhánh có mục đích riêng: trace lưu lại chi tiết từng lần thực thi, metric cung cấp số liệu tổng hợp theo thời gian.

## 6. Extension: dịch vụ hỗ trợ vòng đời Collector

Extension cung cấp chức năng hỗ trợ cho tiến trình Collector và các component khác. Extension không nằm trong chuỗi receiver → processor → exporter của pipeline. Nó được bật trong `service.extensions` và thường có vòng đời khởi động, phục vụ và dừng cùng tiến trình Collector.

Ví dụ extension phổ biến là `health_check`, `pprof` và `zpages` để hỗ trợ kiểm tra sức khỏe, profiling hoặc quan sát nội bộ. Jaeger v2 còn sử dụng các extension riêng để cấu hình storage và cung cấp chức năng truy vấn.

Trong cấu hình Jaeger v2, có thể gặp các vai trò sau:

| Component | Vai trò trong Jaeger v2 | Thành phần liên hệ |
|---|---|---|
| `jaeger_storage` extension | Khai báo backend lưu trace có tên để các component Jaeger tham chiếu | `jaeger_storage_exporter`, `jaeger_query` |
| `jaeger_storage_exporter` exporter | Ghi span vào backend đã chọn | Backend được khai báo bởi `jaeger_storage` |
| `jaeger_query` extension | Cung cấp API truy vấn và giao diện Jaeger dựa trên backend được cấu hình | Backend trace và cấu hình query |
| `health_check` extension | Cung cấp endpoint kiểm tra sức khỏe tiến trình | Probe của Kubernetes hoặc hệ thống giám sát |

Điểm cần nhớ là cùng một backend có thể được exporter dùng để ghi và Query dùng để đọc. Nếu exporter ghi vào backend `primary` nhưng Query đọc backend khác, dữ liệu có thể đã được lưu thành công mà người dùng vẫn không tìm thấy trong UI.

## 7. Ghép các component trong cấu hình Jaeger v2

Ví dụ dưới đây minh họa một cấu hình tối giản cho trace: receiver OTLP tiếp nhận dữ liệu, processor giới hạn bộ nhớ và gom lô, exporter ghi vào backend memory, còn các extension cung cấp storage, query và health check.

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
  jaeger_storage:
    backends:
      primary:
        memory: {}
  jaeger_query:
    storage:
      traces: primary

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
    limit_mib: 512
  batch:
    send_batch_size: 1024

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  extensions: [health_check, jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Đọc cấu hình theo thứ tự sau:

1. `extensions.jaeger_storage` tạo backend có tên `primary`; ở ví dụ này backend là memory, phù hợp thử nghiệm ngắn hạn.
2. `extensions.jaeger_query` cấu hình truy vấn trace từ backend `primary`.
3. `receivers.otlp` mở endpoint nhận OTLP/gRPC và OTLP/HTTP.
4. `processors` định nghĩa hai bước xử lý dữ liệu; thứ tự trong pipeline là `memory_limiter` rồi `batch`.
5. `exporters.jaeger_storage_exporter` ghi trace vào backend `primary`.
6. `service.extensions` bật ba extension; `service.pipelines.traces` nối receiver, processor và exporter thành luồng trace thực tế.

Backend memory thường không phù hợp lưu trữ bền vững trong production vì dữ liệu phụ thuộc vòng đời tiến trình và giới hạn bộ nhớ. Khi triển khai thực tế, chọn backend được hỗ trợ, cấu hình dung lượng, xác thực, TLS, retention và tài nguyên phù hợp. Các component và trường cấu hình phải tồn tại trong đúng bản Jaeger v2 đang dùng; hãy xác nhận với tài liệu phiên bản và binary triển khai.

## 8. Khai báo component khác với kích hoạt component

Một lỗi cấu hình phổ biến là thấy component có mặt trong YAML rồi cho rằng nó đã chạy. Trong mô hình Collector, cần phân biệt hai bước:

- **Khai báo:** tạo cấu hình cho component dưới khóa `receivers`, `processors`, `exporters`, `connectors` hoặc `extensions`.
- **Kích hoạt và nối dây:** tham chiếu component trong `service.pipelines` hoặc `service.extensions`.

Ví dụ, receiver `otlp` có thể được khai báo đúng nhưng nếu pipeline traces không liệt kê `otlp` trong `receivers`, nó không được dùng bởi pipeline đó. Tương tự, `health_check` cần có trong `service.extensions` mới được khởi động. Connector cần xuất hiện trong danh sách exporter của pipeline nguồn và receiver của pipeline đích.

Component được định danh theo loại và tên. Ví dụ `otlp` là receiver loại OTLP với tên mặc định; `otlp/metrics` là một instance khác của cùng loại exporter OTLP. Tên định danh được dùng khi tham chiếu trong pipeline. Điều này cho phép cấu hình nhiều instance cùng loại với endpoint hoặc mục đích khác nhau, miễn là tên không trùng và component được hỗ trợ.

## 9. Chẩn đoán sự cố dựa trên quan hệ component

| Hiện tượng | Điểm cần kiểm tra | Cách xác minh |
|---|---|---|
| Ứng dụng không gửi được OTLP | Receiver, endpoint, giao thức và Service/Ingress | Kiểm tra cấu hình endpoint, log receiver, cổng và kết nối mạng |
| Receiver nhận nhưng không có trace trong UI | Pipeline traces, processor, exporter và storage/query | Kiểm tra component được tham chiếu trong `service`, log processor/exporter và backend đọc/ghi |
| Một phần span biến mất | Filter, sampling, tail sampling và định tuyến trace | Kiểm tra thứ tự processor, chính sách sampling, memory pressure và phân phối trace giữa collector |
| Exporter báo lỗi | Endpoint/backend, TLS, xác thực, timeout và retry | Đọc log exporter, metric sent/failed và sức khỏe backend |
| Không có metric từ trace | Connector, pipeline metrics và exporter metrics | Xác nhận connector nằm trong exporter của traces và receiver của metrics; kiểm tra metrics backend |
| Health check không hoạt động | Extension chưa được bật hoặc endpoint không truy cập được | Kiểm tra `service.extensions`, địa chỉ bind, cổng và probe của Kubernetes |
| Trace đã ghi nhưng Query không tìm thấy | Cấu hình backend của exporter và Query không đồng nhất | Đối chiếu tên backend được tham chiếu ở exporter và `jaeger_query` |

Nên lần theo luồng theo từng ranh giới: ứng dụng → receiver → processor → exporter → storage → Query. Nếu cần metric từ trace, kiểm tra thêm nhánh connector → pipeline metrics → metrics exporter. Với mỗi chặng, dùng log và metric nội bộ để xác định dữ liệu đã được nhận, xử lý, gửi hoặc từ chối ở đâu.

## 10. Danh sách kiểm tra khi thiết kế pipeline

- Receiver đã được khai báo, kích hoạt trong đúng pipeline và mở endpoint phù hợp với ứng dụng.
- Processor đã được khai báo trong đúng pipeline; thứ tự phù hợp với yêu cầu lọc, sampling, làm giàu và batching.
- Exporter trỏ đến đúng đích; cấu hình timeout, retry, TLS và xác thực phù hợp.
- Connector được nối ở cả pipeline nguồn và pipeline đích, đồng thời component có trong bản phân phối.
- Extension cần thiết đã được kích hoạt trong `service.extensions` và endpoint được bảo vệ phù hợp.
- Jaeger storage exporter và Jaeger Query cùng tham chiếu đúng backend.
- Tài nguyên CPU/bộ nhớ, giới hạn hàng đợi, sampling và dung lượng storage đáp ứng lưu lượng dự kiến.
- Log và metric nội bộ đủ để phát hiện receiver refused, exporter failed, lỗi processor và backend quá tải.
- Tên component, cấu trúc YAML và trường cấu hình được xác nhận theo phiên bản Jaeger v2 triển khai.

Khi nắm được quan hệ giữa các component, có thể đọc cấu hình Jaeger v2 như một đồ thị xử lý: receiver tạo đầu vào, processor biến đổi dữ liệu, exporter chuyển dữ liệu đến đích, connector nối các pipeline và extension cung cấp dịch vụ hỗ trợ. `service` là nơi kích hoạt và kết nối các phần đó thành hệ thống thực sự hoạt động.
