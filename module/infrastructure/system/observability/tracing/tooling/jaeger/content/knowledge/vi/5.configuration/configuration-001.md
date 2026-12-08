# Cấu trúc YAML của Jaeger v2 theo mô hình OpenTelemetry Collector

Jaeger v2 sử dụng kiến trúc OpenTelemetry Collector để tiếp nhận và xử lý telemetry. Vì vậy, file cấu hình của Jaeger v2 được tổ chức theo mô hình component và pipeline của Collector: khai báo receiver, processor, exporter, connector và extension; sau đó ghép chúng trong phần `service` để xác định luồng dữ liệu thực sự chạy.

Với truy vết phân tán, một pipeline traces thường nhận span qua OTLP, xử lý bằng các processor rồi ghi vào backend. Jaeger Query đọc trace từ backend đó để phục vụ API và giao diện. Cấu hình cũng có thể bổ sung pipeline metrics hoặc logs, connector để nối pipeline và extension để cung cấp storage, query hoặc health check. Hiểu cấu trúc YAML giúp xác định dữ liệu đi qua đâu, component nào đang được kích hoạt và vì sao trace có thể không xuất hiện trong giao diện.

## 1. Bố cục cấp cao của file cấu hình

Một file cấu hình Jaeger v2 thường có các nhóm chính sau:

| Nhóm YAML | Vai trò |
|---|---|
| `extensions` | Khai báo các dịch vụ hỗ trợ tiến trình Collector, bao gồm extension storage và query của Jaeger hoặc health check |
| `receivers` | Khai báo điểm nhận telemetry như OTLP/gRPC và OTLP/HTTP |
| `processors` | Khai báo bước xử lý dữ liệu như giới hạn bộ nhớ, batching, lọc và sampling |
| `exporters` | Khai báo đích xuất dữ liệu, ví dụ exporter ghi trace vào Jaeger storage |
| `connectors` | Khai báo component nối pipeline, có thể tổng hợp hoặc chuyển đổi tín hiệu như span thành metric |
| `service` | Kích hoạt extension và nối receiver, processor, exporter, connector thành pipeline hoạt động |

Sơ đồ tổng quát:

```text
jaeger.yaml
|
+-- extensions       Storage, Query, Health check...
+-- receivers        OTLP, Zipkin (nếu được hỗ trợ/cấu hình)...
+-- processors       Memory limiter, batch, filter, sampling...
+-- exporters        Jaeger storage exporter, OTLP exporter...
+-- connectors       Span metrics và connector khác...
|
+-- service
    |-- extensions   Bật extension cần dùng
    |-- pipelines
        |-- traces   Receivers -> Processors -> Exporters
        |-- metrics  Receivers -> Processors -> Exporters
        |-- logs     Receivers -> Processors -> Exporters
```

Không phải mọi bản build Jaeger đều chứa mọi component của OpenTelemetry Collector. Chỉ dùng component có trong binary hoặc distribution đang triển khai; nếu cấu hình tham chiếu component không được đóng gói, Jaeger có thể dừng khi khởi động và báo không nhận diện được component.

## 2. Component ID và quy tắc tham chiếu

Trong YAML, một component được khai báo bằng ID gồm loại component và tên tùy chọn. Ví dụ:

```yaml
receivers:
  otlp:                 # loại receiver: otlp, tên mặc định
  otlp/secondary:       # cùng loại, instance có tên secondary

exporters:
  otlp/forward:         # loại exporter: otlp, tên instance forward
```

`otlp` và `otlp/secondary` là hai instance riêng biệt. Khi tham chiếu trong pipeline, phải dùng đúng ID đã khai báo. Phần tên sau dấu `/` giúp tạo nhiều instance cùng loại với endpoint, giao thức hoặc mục đích khác nhau. Không được tham chiếu một ID chưa khai báo hoặc viết sai tên.

Tên pipeline biểu thị loại tín hiệu và thường là `traces`, `metrics` hoặc `logs`. Một component chỉ xử lý loại tín hiệu mà nó hỗ trợ. Ví dụ, OTLP receiver có thể nhận nhiều loại tín hiệu, nhưng pipeline traces và pipeline metrics vẫn được khai báo riêng để kiểm soát đường đi của từng loại dữ liệu.

## 3. Cấu hình receiver OTLP

Receiver là điểm đầu vào của pipeline. Trong Jaeger v2, OTLP thường là giao thức chính để ứng dụng OpenTelemetry gửi span. Có thể bật cả gRPC và HTTP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

Các cổng `4317` và `4318` là cổng mặc định phổ biến cho OTLP/gRPC và OTLP/HTTP. Trong Docker hoặc Kubernetes, cổng container có thể được ánh xạ qua host port hoặc Service. Endpoint `0.0.0.0` cho phép receiver lắng nghe trên các interface của container; khi cần giới hạn truy cập, hãy cấu hình mạng, firewall, TLS và chính sách expose phù hợp.

Khai báo receiver chưa đủ để dữ liệu đi vào xử lý. Receiver phải được tham chiếu trong pipeline ở `service.pipelines`. Ví dụ, `otlp` cần xuất hiện trong danh sách `receivers` của pipeline traces. Nếu ứng dụng gửi đến cổng không được mở hoặc dùng sai giao thức, receiver không thể tiếp nhận span.

## 4. Cấu hình processor và thứ tự xử lý

Processor được khai báo ở cấp cao nhất rồi được liệt kê theo thứ tự trong pipeline. Các processor phổ biến cho traces gồm:

| Processor | Mục đích |
|---|---|
| `memory_limiter` | Giữ mức sử dụng bộ nhớ trong giới hạn, giảm nguy cơ Collector bị OOM khi lưu lượng tăng |
| `batch` | Gom span thành lô để giảm số lần ghi hoặc gửi |
| `attributes` | Thêm, cập nhật hoặc xóa span attribute |
| `resource` | Chuẩn hóa resource attribute như môi trường hoặc namespace |
| `filter` | Loại telemetry theo điều kiện |
| `tail_sampling` | Quyết định giữ trace dựa trên thuộc tính hoặc trạng thái được quan sát trong trace |

Ví dụ:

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

Pipeline chạy processor theo thứ tự được liệt kê: `memory_limiter` trước, `batch` sau. Giá trị `limit_mib` và `send_batch_size` trong ví dụ chỉ là giá trị minh họa; cần điều chỉnh theo giới hạn bộ nhớ, tốc độ span, kích thước dữ liệu và khả năng backend. Không phải mọi processor đều có trong mọi bản build, vì vậy hãy xác nhận component khả dụng theo phiên bản Jaeger v2 đang dùng.

Thứ tự xử lý ảnh hưởng trực tiếp đến kết quả. Ví dụ, nếu cần loại một attribute nhạy cảm trước khi xuất dữ liệu, processor xóa attribute phải nằm trước exporter. Nếu filter được đặt trước bước chuẩn hóa attribute, điều kiện lọc phải dùng đúng tên và giá trị ở thời điểm đó. Với tail sampling, các span của cùng trace cần được định tuyến đến cùng bộ xử lý có trạng thái để chính sách sampling nhìn thấy đủ dữ liệu.

## 5. Cấu hình storage và exporter của Jaeger

Jaeger v2 tách cấu hình backend lưu trữ và component ghi dữ liệu. Storage extension khai báo backend có tên; Jaeger storage exporter tham chiếu backend đó để ghi span. Jaeger Query cũng cần đọc cùng backend.

Ví dụ dùng memory storage cho thử nghiệm local:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
```

Ở đây, `primary` là tên backend. Exporter dùng `trace_storage: primary` để ghi trace vào backend đó. Cấu hình memory phù hợp cho thử nghiệm nhanh hoặc môi trường tạm thời; dữ liệu không bền vững qua vòng đời tiến trình và không thích hợp cho production cần giữ trace lâu dài.

Khi dùng backend phân tán, phần cấu hình dưới `backends` phụ thuộc storage plugin và phiên bản Jaeger. Ví dụ Elasticsearch/OpenSearch cần URL cluster, thông tin xác thực, TLS và các tùy chọn index phù hợp; các backend khác có cấu trúc riêng. Không sao chép cấu hình của một plugin sang plugin khác. Hãy tham chiếu đúng tài liệu storage của phiên bản đang triển khai và quản lý mật khẩu bằng secret hoặc biến môi trường.

## 6. Cấu hình Jaeger Query và health check

Jaeger Query cung cấp API tìm kiếm và giao diện người dùng. Query phải trỏ đến backend chứa trace. Ví dụ:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
```

Tên `primary` phải khớp backend được khai báo trong `jaeger_storage`. Nếu exporter ghi vào backend `primary` nhưng Query đọc backend khác hoặc backend không tồn tại, trace có thể được ghi ở nơi khác mà không xuất hiện trong giao diện đang mở.

Có thể bật health check extension để Kubernetes hoặc hệ thống giám sát kiểm tra trạng thái tiến trình:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check, jaeger_storage, jaeger_query]
```

Extension cần được khai báo và kích hoạt trong `service.extensions`. Mở cổng health check ra ngoài cluster chỉ khi có nhu cầu; thông thường nên giới hạn endpoint này trong mạng nội bộ. Health check cho biết trạng thái mà extension báo cáo, không thay thế việc kiểm tra receiver, exporter, storage và khả năng truy vấn end-to-end.

## 7. Ví dụ cấu hình Jaeger v2 hoàn chỉnh cho local

Ví dụ sau kết hợp các phần vừa trình bày thành một cấu hình đơn giản. Nó dùng memory storage để thử nghiệm, nhận trace qua OTLP, xử lý bằng memory limiter và batch, ghi trace bằng Jaeger storage exporter, đồng thời bật Query và health check.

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

Đọc cấu hình theo luồng dữ liệu:

1. `receivers.otlp` mở endpoint gRPC và HTTP để ứng dụng gửi trace.
2. Pipeline `traces` nhận dữ liệu từ `otlp`.
3. `memory_limiter` kiểm soát bộ nhớ, sau đó `batch` gom span thành lô.
4. `jaeger_storage_exporter` ghi span vào backend `primary`.
5. `jaeger_query` đọc trace từ backend `primary` để phục vụ API và UI.
6. `health_check`, `jaeger_storage` và `jaeger_query` được kích hoạt bởi `service.extensions`.

Đây là cấu hình minh họa cho môi trường local; cần kiểm tra các component có trong distribution cụ thể trước khi chạy. Không dùng memory storage cho hệ thống cần dữ liệu bền vững. Trong môi trường production, thay backend bằng storage phù hợp, bổ sung TLS/xác thực, cấu hình tài nguyên, retention, giám sát và chính sách truy cập.

## 8. Kết nối pipeline traces với metrics bằng connector

Jaeger có thể dùng connector để tạo metric tổng hợp từ span. Một ví dụ là `spanmetrics`, nhận dữ liệu từ pipeline traces và phát metric sang pipeline metrics. Pipeline traces có thể đồng thời ghi trace vào storage và gửi span đến connector.

```yaml
connectors:
  spanmetrics:
    namespace: traces

exporters:
  otlp/metrics:
    endpoint: metrics-collector:4317
    tls:
      insecure: true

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

Đoạn cấu hình trên chỉ minh họa cách nối hai pipeline. Cần ghép nó vào file cấu hình đầy đủ, bảo đảm các component `otlp`, `memory_limiter`, `batch` và `jaeger_storage_exporter` đã được khai báo. `metrics-collector:4317` là endpoint mẫu; cấu hình TLS phải phù hợp với đích thực tế. Component connector và các trường cấu hình được hỗ trợ phụ thuộc phiên bản Collector được đóng gói. Pipeline metrics cần một backend nhận metric; việc tạo metric không tự động khiến Jaeger UI có thể truy vấn metric nếu chưa cấu hình metrics backend tương ứng.

Connector hoạt động như exporter ở pipeline traces và receiver ở pipeline metrics. Vì vậy, phải tham chiếu cùng ID `spanmetrics` ở cả hai phía. Nếu thiếu một phía, metric không được chuyển đến pipeline đích.

## 9. Biến môi trường và quản lý cấu hình theo môi trường

Không nên cố định địa chỉ backend, mật khẩu hoặc endpoint khác nhau giữa local, staging và production trong cùng một bản YAML. OpenTelemetry Collector hỗ trợ nội suy biến môi trường trong cấu hình. Ví dụ:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: ${env:OTLP_GRPC_ENDPOINT}

exporters:
  otlp/forward:
    endpoint: ${env:UPSTREAM_OTLP_ENDPOINT}
```

Khi chạy, tiến trình cần được cấp các biến `OTLP_GRPC_ENDPOINT` và `UPSTREAM_OTLP_ENDPOINT`. Cú pháp và khả năng phân giải biến phải khớp phiên bản Collector đang dùng. Không ghi secret trực tiếp vào file cấu hình được commit; dùng Secret của Kubernetes, secret manager hoặc cơ chế bảo mật được môi trường hỗ trợ. Biến môi trường cũng cần được bảo vệ khỏi việc in ra log hoặc lộ qua thông tin chẩn đoán.

Có thể duy trì một cấu trúc chung và cung cấp giá trị khác nhau cho từng môi trường:

| Môi trường | Storage | Endpoint nhận OTLP | Mục tiêu |
|---|---|---|---|
| Local | Memory hoặc backend thử nghiệm | Cổng localhost đã publish | Kiểm tra nhanh pipeline và UI |
| Staging | Backend dùng chung cho kiểm thử | DNS Service trong cluster | Kiểm tra tích hợp và tải gần thực tế |
| Production | Backend bền vững, có HA và retention | Endpoint nội bộ có kiểm soát truy cập | Vận hành liên tục và điều tra sự cố |

Giá trị cụ thể của từng môi trường cần được quản lý tập trung và review cùng thay đổi cấu hình. Hạn chế tạo nhiều file YAML gần giống nhau nhưng khác biệt không được kiểm soát, vì dễ khiến pipeline giữa các môi trường lệch nhau.

## 10. Triển khai cấu hình trong Docker và Kubernetes

Trong Docker, file YAML thường được mount vào container dưới dạng read-only và truyền cho tiến trình Jaeger bằng cơ chế nạp cấu hình của binary đang sử dụng. Cần publish các cổng OTLP và Query mà máy host cần truy cập. Nếu ứng dụng cũng chạy trong Docker network, ứng dụng thường dùng tên service và cổng nội bộ thay vì `localhost`.

Trong Kubernetes, cấu hình có thể được lưu trong ConfigMap rồi mount vào Pod. Endpoint receiver nên bind vào interface phù hợp để các Pod khác truy cập qua Kubernetes Service. Backend storage và thông tin xác thực nên được cấu hình riêng; Secret được mount hoặc đưa vào môi trường theo chính sách của cluster. Khi thay ConfigMap, cần xác định Jaeger có hỗ trợ reload cấu hình hay cần rollout Pod để tiến trình nạp cấu hình mới.

Một số lưu ý khi đưa YAML vào Kubernetes:

- ConfigMap chỉ nên chứa cấu hình không bí mật; password, token và certificate private key cần lưu trong Secret hoặc secret manager.
- Service chỉ expose những cổng cần thiết, ví dụ OTLP/gRPC, OTLP/HTTP, Query UI/API và health check nếu cần.
- Readiness/liveness probe phải kiểm tra đúng endpoint và có timeout phù hợp với thời gian khởi động.
- Resource requests/limits phải tương thích với memory limiter và lưu lượng span dự kiến.
- Nhiều replica của Collector cần cân nhắc định tuyến theo trace ID khi sử dụng tail sampling để các span cùng trace đến cùng bộ xử lý.
- Backend phải được cấu hình bền vững và có retention; không dùng memory storage nếu cần giữ trace sau khi Pod khởi động lại.

## 11. Kiểm tra cấu hình và chẩn đoán lỗi YAML

Khi Jaeger không khởi động hoặc trace không xuất hiện, hãy kiểm tra theo thứ tự:

1. **Cú pháp YAML:** thụt lề bằng dấu cách nhất quán, không dùng tab, tên khóa và kiểu dữ liệu đúng.
2. **Component tồn tại:** receiver, processor, exporter, connector và extension phải có trong binary Jaeger v2 đang chạy.
3. **ID tham chiếu hợp lệ:** mọi ID trong pipeline hoặc `service.extensions` phải khớp component đã khai báo.
4. **Pipeline có đủ thành phần:** pipeline traces phải có receiver và exporter phù hợp; processor có thể là danh sách rỗng nếu cấu hình cho phép, nhưng phải cân nhắc xử lý batch và giới hạn bộ nhớ.
5. **Backend thống nhất:** exporter và Query phải trỏ đến cùng backend logic.
6. **Endpoint và mạng:** cổng được bind, publish và cho phép truy cập từ đúng nơi gửi dữ liệu.
7. **Cấu hình phiên bản:** trường cấu hình và component phải được hỗ trợ bởi bản Jaeger v2 đang triển khai.

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Jaeger dừng ngay khi khởi động | YAML sai cú pháp, component không tồn tại hoặc trường không hợp lệ | Đọc log khởi động, sửa cấu trúc và đối chiếu schema phiên bản |
| Receiver không nhận trace | Receiver chưa được nối vào pipeline, endpoint sai hoặc cổng không mở | Kiểm tra `service.pipelines.traces.receivers`, giao thức và mạng |
| Span được nhận nhưng không ghi được | Processor loại dữ liệu hoặc exporter/storage lỗi | Kiểm tra thứ tự processor, log exporter và metric sent/failed |
| Trace được ghi nhưng UI không thấy | Query đọc sai backend, retention hoặc khoảng thời gian không phù hợp | Đối chiếu `trace_storage` và `jaeger_query.storage.traces`, mở rộng Lookback |
| Metrics không xuất hiện | Connector không được nối ở cả hai pipeline hoặc metrics exporter/backend lỗi | Kiểm tra `exporters` của traces, `receivers` của metrics và endpoint metrics |
| Health endpoint không truy cập được | Extension chưa bật hoặc bind sai địa chỉ/cổng | Kiểm tra `service.extensions`, endpoint và Kubernetes Service/probe |

Không nên sửa nhiều phần cùng lúc khi chưa xác định lỗi. Hãy thay đổi một nhóm cấu hình, khởi động lại hoặc reload theo cơ chế hỗ trợ, rồi kiểm tra log và metric để biết kết quả. Lưu lại phiên bản cấu hình hoạt động tốt để có thể rollback khi cần.

## 12. Checklist review trước khi áp dụng

- [ ] Cấu trúc YAML hợp lệ và được kiểm tra bằng đúng binary/phiên bản Jaeger v2.
- [ ] Mọi component được khai báo đều có trong distribution đang triển khai.
- [ ] Receiver được nối vào pipeline traces và endpoint phù hợp với client.
- [ ] Processor đúng thứ tự; sampling và filter phù hợp mục tiêu quan sát.
- [ ] Exporter ghi đến backend mong muốn và có cấu hình kết nối cần thiết.
- [ ] Jaeger Query đọc đúng backend mà exporter sử dụng.
- [ ] Connector được nối vào pipeline nguồn và pipeline đích nếu có sử dụng.
- [ ] Extension cần thiết đã được bật trong `service.extensions`.
- [ ] Secret, TLS, quyền truy cập và cổng mạng được cấu hình an toàn.
- [ ] Bộ nhớ, CPU, retention, batching và khả năng mở rộng đáp ứng lưu lượng dự kiến.
- [ ] Có metric và log để phát hiện receiver refused, exporter failed, lỗi storage và lỗi truy vấn.

Khi đọc một file cấu hình Jaeger v2, hãy bắt đầu từ `service` để hiểu pipeline nào đang chạy và component nào được bật, sau đó lần theo từng ID về phần khai báo ở cấp cao nhất. Cách đọc này cho thấy rõ đường đi của trace từ OTLP receiver qua processor đến storage exporter, đồng thời làm rõ cách Query, connector và extension tham gia vào hệ thống. YAML chỉ mô tả cấu hình; khả năng hoạt động thực tế còn phụ thuộc component có trong binary, endpoint có thể truy cập, backend sẵn sàng và dữ liệu được gửi đúng giao thức.
