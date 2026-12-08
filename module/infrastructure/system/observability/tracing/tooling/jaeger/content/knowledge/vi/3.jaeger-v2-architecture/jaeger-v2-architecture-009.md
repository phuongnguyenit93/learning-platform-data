# Kiến trúc ghi trực tiếp vào kho dữ liệu

Trong kiến trúc ghi trực tiếp, Jaeger v2 nhận trace qua OpenTelemetry Protocol (OTLP), xử lý dữ liệu trong Collector pipeline rồi gửi span thẳng tới backend lưu trữ. Luồng ghi không đi qua một message broker trung gian như Kafka. Thành phần truy vấn đọc dữ liệu từ kho lưu trữ đó để phục vụ Jaeger Query và giao diện người dùng.

Mô hình này phù hợp khi muốn giảm số thành phần phải vận hành, giảm độ trễ từ lúc nhận telemetry đến lúc dữ liệu có thể truy vấn và giữ đường đi của trace dễ quan sát. Đổi lại, năng lực tiếp nhận phụ thuộc trực tiếp vào khả năng ghi của storage và cơ chế đệm, retry, giới hạn bộ nhớ ở Collector. Khi storage chậm hoặc ngừng hoạt động, áp lực sẽ dội ngược về pipeline ingest nhanh hơn so với kiến trúc có một hàng đợi bền vững đứng giữa.

Jaeger v2 được xây dựng trên OpenTelemetry Collector. Vì vậy, kiến trúc cần được hiểu theo các thành phần receiver, processor, exporter, extension và service pipeline. Tên component, backend và tùy chọn cấu hình cụ thể phụ thuộc bản phân phối Jaeger v2 đang triển khai. Bài này tập trung vào nguyên tắc tổ chức write path và read path, không giả định mọi bản dựng đều có cùng tập storage plugin.

## 1. Luồng dữ liệu tổng thể

Một ứng dụng được instrument bằng OpenTelemetry SDK tạo span trong khi xử lý request. SDK export span qua OTLP/gRPC hoặc OTLP/HTTP đến receiver của Jaeger v2. Receiver giải mã telemetry và đưa dữ liệu vào traces pipeline. Các processor có thể giới hạn bộ nhớ, chuẩn hóa thuộc tính, lọc dữ liệu, lấy mẫu hoặc gom batch. Storage exporter sau đó ghi span trực tiếp vào kho lưu trữ được cấu hình.

```mermaid
flowchart LR
    A[Ứng dụng và OTel SDK] -->|OTLP gRPC / HTTP| B[Jaeger v2 receiver]
    B --> C[Traces pipeline]
    C --> D[Processors<br/>memory limit, filter, batch]
    D --> E[Storage exporter]
    E -->|Ghi trực tiếp| F[(Trace storage)]
    F --> G[Jaeger Query]
    G --> H[Jaeger UI]
```

Write path và read path dùng chung kho lưu trữ nhưng có trách nhiệm khác nhau:

- **Write path** tiếp nhận, kiểm tra, xử lý và ghi span. Nó chịu ảnh hưởng của tốc độ export từ ứng dụng, năng lực xử lý của Collector và độ trễ ghi của storage.
- **Read path** tìm kiếm trace, lấy chi tiết span và cung cấp dữ liệu cho giao diện hoặc API truy vấn. Nó chịu ảnh hưởng của index, truy vấn storage, thời gian lưu trữ và tải người dùng.
- **Storage** là ranh giới lưu giữ dữ liệu chung. Nếu storage không sẵn sàng, cả việc ghi mới lẫn truy vấn có thể bị ảnh hưởng, dù mức độ tác động cụ thể tùy backend.

Ghi trực tiếp không có nghĩa mọi thành phần phải nằm trong cùng một tiến trình. Có thể chạy Collector ingest và Jaeger Query trong cùng một tiến trình cho môi trường nhỏ, hoặc tách chúng thành các deployment riêng để mở rộng và giới hạn tài nguyên độc lập. Điểm cốt lõi là exporter ghi thẳng vào storage mà không cần một broker trung gian làm lớp tiếp nhận bền vững.

## 2. Các thành phần trong write path

### 2.1. Ứng dụng và OTLP receiver

Ứng dụng cần instrumentation để tạo span và thiết lập Resource, đặc biệt là `service.name`. SDK gửi telemetry tới endpoint OTLP mà receiver đang mở. OTLP/gRPC thường dùng cổng 4317 và OTLP/HTTP thường dùng cổng 4318 theo cấu hình phổ biến; cổng thực tế phải khớp với receiver, Service và network policy trong môi trường triển khai.

Ví dụ biến môi trường cho một ứng dụng gửi OTLP/HTTP:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Địa chỉ trên chỉ là ví dụ cho Kubernetes Service có tên tương ứng. Hãy thay bằng hostname, namespace, TLS và đường dẫn endpoint đúng với môi trường. Một số SDK cho phép cấu hình endpoint riêng cho traces; nếu dùng endpoint chung, cần hiểu cách SDK ghép path OTLP/HTTP.

Receiver chịu trách nhiệm nhận và giải mã OTLP. Receiver hoạt động không đồng nghĩa trace đã được lưu bền vững. Dữ liệu còn phải đi qua processor và exporter trước khi backend xác nhận ghi. Do đó, khi thấy request gửi OTLP thành công ở phía ứng dụng, vẫn cần kiểm tra metric, log và trạng thái export ở Collector cũng như dữ liệu thực tế trong Jaeger.

### 2.2. Processor

Processor chạy trên dữ liệu sau khi receiver tiếp nhận và trước khi exporter ghi xuống storage. Một pipeline thường dùng một số processor sau:

| Processor hoặc nhóm xử lý | Mục đích | Điều cần cân nhắc |
| --- | --- | --- |
| `memory_limiter` | Giới hạn bộ nhớ Collector và tạo áp lực ngược khi gần chạm ngưỡng | Đặt ngưỡng dựa trên giới hạn container và chừa bộ nhớ cho runtime |
| `batch` | Gom nhiều span thành lô để giảm số lần gọi storage | Batch lớn tăng hiệu quả ghi nhưng cũng tăng độ trễ và bộ nhớ tạm |
| Attribute/resource processor | Thêm, sửa hoặc xóa thuộc tính | Tránh ghi đè `service.name`, trace context hoặc metadata cần cho điều tra |
| Filter processor | Loại telemetry không cần thiết | Quy tắc sai có thể làm mất span hợp lệ mà không dễ nhận ra |
| Tail sampling processor | Quyết định giữ trace dựa trên các span đã quan sát | Cần giữ các span của cùng trace đủ lâu và định tuyến chúng nhất quán |

Không phải mọi Jaeger v2 distribution đều đóng gói mọi processor. Cần kiểm tra component có trong binary/container image và phiên bản cấu hình đang chạy. Chỉ thêm processor khi đã xác định mục đích, tác động tới dữ liệu và cách giám sát kết quả.

Thứ tự processor có ý nghĩa. Ví dụ, một filter chạy trước sampling có thể loại bỏ span mà chính sách tail sampling cần để đánh giá trace lỗi. Một processor sửa Resource sau khi đã tạo thuộc tính dẫn xuất có thể khiến các trường không còn đồng nhất. Hãy xác định thứ tự theo mục tiêu xử lý, sau đó kiểm thử bằng trace đại diện.

### 2.3. Storage exporter và backend

Storage exporter chuyển dữ liệu span từ pipeline sang giao diện lưu trữ của Jaeger. Backend cụ thể có thể là một loại cơ sở dữ liệu hoặc storage plugin được bản phân phối hỗ trợ. Exporter và storage extension cần tham chiếu cùng cấu hình backend logic để write path ghi đúng nơi mà query path sẽ đọc.

Ở tầng này cần kiểm tra:

- Backend đích, địa chỉ kết nối, TLS, xác thực và quyền ghi.
- Schema hoặc index template cần được tạo trước hay được component tự quản lý.
- Số kết nối đồng thời, giới hạn request, kích thước batch và timeout.
- Cơ chế retry khi backend trả lỗi tạm thời.
- Hành vi khi storage từ chối ghi, hết dung lượng hoặc vượt giới hạn tài nguyên.

Không nên suy ra rằng receiver đã nhận span là exporter đã ghi thành công. Chỉ số export thành công/thất bại, lỗi backend và truy vấn xác nhận trace trong storage mới giúp xác định đầy đủ kết quả.

## 3. Cấu hình pipeline theo mô hình trực tiếp

Jaeger v2 dùng cấu trúc cấu hình kiểu OpenTelemetry Collector. Ví dụ khái niệm dưới đây cho thấy các component được nối với nhau như thế nào; phần khai báo backend được lược giản vì phụ thuộc storage plugin và bản dựng Jaeger đang dùng.

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        # Cấu hình backend cụ thể theo storage plugin được hỗ trợ
        # Ví dụ: endpoint, xác thực, TLS, schema và giới hạn kết nối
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
    limit_percentage: 75
  batch:
    timeout: 1s

exporters:
  jaeger_storage:
    trace_storage: primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage]
```

Đây là sơ đồ cấu hình để giải thích quan hệ giữa các thành phần, không phải cấu hình production có thể áp dụng nguyên trạng. Tên component, trường cấu hình, kiểu backend và mức hỗ trợ của `memory_limiter` hoặc exporter phải được xác minh theo bản Jaeger v2 cụ thể. Không để lại phần backend rỗng khi triển khai thực tế; cần khai báo storage hợp lệ và xác nhận extension được bật.

Hai tham chiếu cần khớp là `trace_storage` của exporter và `storage.traces` của query extension. Nếu exporter ghi vào backend `primary` nhưng Query đọc một backend khác, ứng dụng có thể export thành công mà người dùng vẫn không tìm thấy trace trong UI.

## 4. Write path và read path có thể triển khai độc lập

Trong môi trường thử nghiệm, một tiến trình Jaeger v2 có thể chạy receiver, processor, exporter, storage extension và query extension cùng nhau. Cách này đơn giản để bắt đầu nhưng các thành phần dùng chung CPU, bộ nhớ và vòng đời tiến trình.

Trong môi trường lớn hơn, có thể tách vai trò:

```mermaid
flowchart TB
    subgraph Ingest[Nhóm tiếp nhận]
      LB[OTLP Service / Load Balancer]
      C1[Jaeger v2 ingest replica 1]
      C2[Jaeger v2 ingest replica 2]
      LB --> C1
      LB --> C2
    end
    C1 -->|Storage exporter| S[(Shared trace storage)]
    C2 -->|Storage exporter| S
    subgraph Query[Nhóm truy vấn]
      Q1[Jaeger Query replica 1]
      Q2[Jaeger Query replica 2]
      UI[Jaeger UI / API clients]
      UI --> Q1
      UI --> Q2
    end
    S --> Q1
    S --> Q2
```

Nhóm ingest có thể mở rộng theo lưu lượng OTLP và chi phí xử lý span. Nhóm query có thể mở rộng theo số người dùng, độ phức tạp truy vấn và tải dashboard. Cả hai cùng phụ thuộc storage, vì vậy tăng số replica ingest không tự làm backend ghi nhanh hơn; tăng số replica query cũng không khắc phục được index hoặc storage quá tải.

Khi triển khai tách vai trò, hãy đảm bảo mỗi nhóm dùng đúng cấu hình storage và có network policy cho phép giao tiếp cần thiết. Service OTLP chỉ nên trỏ tới các replica ingest. Query Service chỉ nên công bố giao diện/API truy vấn cho các client được phép. Không đưa cổng ingest công khai ra Internet nếu không có xác thực, TLS và kiểm soát truy cập phù hợp.

## 5. Điều gì xảy ra khi ghi trực tiếp?

Không có broker bền vững ở giữa nghĩa là storage trở thành thành phần quan trọng trong đường ghi đồng bộ của exporter. Một số exporter hoặc SDK có thể có hàng đợi và retry trong bộ nhớ, nhưng các hàng đợi này không tự động trở thành nhật ký bền vững qua restart. Hành vi chính xác phụ thuộc exporter, cấu hình queue và storage plugin.

### 5.1. Storage hoạt động bình thường

Khi backend nhận tải ổn định, exporter ghi batch span xuống storage. Query service có thể tìm trace sau khi dữ liệu được backend ghi và index sẵn sàng. Khoảng trễ từ lúc SDK tạo span tới lúc truy vấn được phụ thuộc batch timeout, lịch export, thời gian mạng, độ trễ ghi và thời gian index của backend.

### 5.2. Storage chậm

Nếu thời gian ghi tăng, exporter có thể phải chờ lâu hơn, queue nội bộ tăng và bộ nhớ Collector tăng. Khi queue đầy hoặc bộ nhớ chạm giới hạn, pipeline có thể bắt đầu từ chối hoặc làm rơi dữ liệu theo hành vi của các component. `memory_limiter` giúp bảo vệ tiến trình, nhưng không tạo thêm năng lực ghi cho storage.

Các biện pháp cần xem xét:

- Đo p95/p99 độ trễ ghi và số lượng request đang chờ ở backend.
- Theo dõi queue size, enqueue failure, export failure và retry ở Collector.
- Điều chỉnh batch size và concurrency trong giới hạn storage chịu được.
- Kiểm tra CPU, bộ nhớ, IOPS, network và giới hạn connection pool.
- Giảm tải telemetry có chủ đích nếu cần, sau khi đánh giá chính sách sampling/filter.

### 5.3. Storage tạm thời không sẵn sàng

Exporter có thể retry các lỗi tạm thời theo cấu hình. Nếu thời gian lỗi dài hơn thời gian queue có thể giữ dữ liệu, queue có thể đầy và span mới có thể bị từ chối hoặc mất. Khi tiến trình Collector restart, dữ liệu chỉ còn trong bộ nhớ có thể biến mất.

Nếu yêu cầu chịu lỗi cần giữ dữ liệu qua restart hoặc mất kết nối storage kéo dài, hãy đánh giá cơ chế persistent sending queue hoặc một kiến trúc có message broker bền vững. Persistent queue phải được hỗ trợ bởi exporter/Collector component, được gắn volume bền vững và có đủ dung lượng. Nó cũng cần được giám sát, backup và kiểm thử phục hồi; bật queue không có nghĩa dữ liệu được đảm bảo tuyệt đối.

### 5.4. Storage từ chối dữ liệu

Backend có thể từ chối ghi do xác thực sai, schema không tương thích, giới hạn kích thước request, hết dung lượng hoặc vượt quota. Retry không sửa được lỗi cấu hình cố định. Cần phân biệt lỗi tạm thời với lỗi không thể retry để tránh tạo vòng lặp gửi lại làm tăng tải.

## 6. Backpressure, retry và giới hạn tài nguyên

Backpressure là cách áp lực từ thành phần phía sau truyền ngược về thành phần phía trước khi tốc độ xử lý không theo kịp tốc độ nhận dữ liệu. Trong kiến trúc ghi trực tiếp, storage chậm làm exporter xử lý chậm; queue và bộ nhớ ở Collector tăng; receiver cuối cùng có thể không tiếp nhận thêm dữ liệu.

Một số nguyên tắc thiết kế:

1. Đặt giới hạn bộ nhớ Collector thấp hơn giới hạn container đủ để runtime và hệ điều hành có khoảng an toàn.
2. Dùng batch để cân bằng số request ghi và độ trễ; đo trước khi tăng kích thước batch.
3. Cấu hình timeout và retry phù hợp với lỗi tạm thời, có exponential backoff và giới hạn thời gian retry.
4. Chỉ bật queue khi biết queue nằm ở đâu, dung lượng bao nhiêu, có bền vững hay không và cách phục hồi khi đầy.
5. Không tăng replica Collector vô hạn nếu storage đã là nút thắt cổ chai.
6. Kiểm tra hành vi khi downstream chậm bằng thử nghiệm có kiểm soát trước khi đưa vào production.

Retry không nên kéo dài vô hạn mà không có giới hạn. Khi backend không thể phục hồi nhanh, retry liên tục có thể làm tăng tải, chiếm kết nối và khiến hệ thống phục hồi chậm hơn. Mặt khác, retry quá ngắn có thể bỏ cuộc trước khi lỗi tạm thời được giải quyết. Chọn chính sách dựa trên mục tiêu mất dữ liệu, độ trễ chấp nhận được và khả năng của storage.

## 7. Mở rộng năng lực ghi và truy vấn

Khả năng ghi tổng thể bị giới hạn bởi thành phần chậm nhất trong chuỗi: receiver, processor, exporter, network hoặc storage. Khi tăng số replica ingest, cần xem xét cách phân phối tải và khả năng backend xử lý thêm kết nối. Nếu tail sampling được dùng, việc phân phối span của cùng trace tới nhiều replica có thể làm chính sách không có đủ dữ liệu để quyết định; cần chiến lược routing theo trace ID hoặc thiết kế phù hợp với processor.

Các yếu tố ảnh hưởng đến storage gồm:

- Số span mỗi giây và kích thước trung bình của span.
- Số thuộc tính, event và độ dài giá trị được lưu.
- Tỷ lệ sampling và filter.
- Thời gian retention và chi phí index.
- Mức độ đồng thời của truy vấn và báo cáo.

Ước lượng sơ bộ lượng dữ liệu thô mỗi ngày có thể bắt đầu từ:

```text
bytes_per_day ~= spans_per_second
                 * average_span_bytes
                 * 86,400
```

Đây chỉ là ước lượng dữ liệu span đầu vào. Dung lượng thực tế còn có thể lớn hơn do index, replica, metadata, WAL, compaction và overhead của backend; đồng thời có thể giảm nhờ sampling, compression hoặc chính sách retention. Cần đo kích thước span thực tế và benchmark backend thay vì dùng công thức này làm sizing cuối cùng.

Query workload có thể cạnh tranh tài nguyên với ingest nếu cùng storage cluster. Truy vấn trace dài, tìm kiếm theo tag có cardinality cao hoặc dashboard refresh liên tục có thể tăng tải index. Hãy giới hạn thời gian truy vấn mặc định, retention, quyền tìm kiếm và tần suất dashboard; theo dõi riêng độ trễ đọc và ghi.

## 8. Các điểm giám sát cần có

Giám sát kiến trúc ghi trực tiếp cần bao phủ cả ba lớp: ứng dụng, Collector và storage.

| Lớp | Tín hiệu cần theo dõi | Dấu hiệu bất thường |
| --- | --- | --- |
| Ứng dụng/SDK | Số span tạo, số lần export, lỗi export, thời gian shutdown/flush | Ứng dụng tạo span nhưng exporter không gửi được |
| Receiver | Số request OTLP, lỗi decode, request bị từ chối | Sai protocol, sai endpoint hoặc client không tương thích |
| Processor | Số span vào/ra, số span bị filter, quyết định sampling, bộ nhớ | Dữ liệu bị loại ngoài dự kiến hoặc memory pressure |
| Exporter | Số span gửi thành công/thất bại, retry, queue size, độ trễ export | Storage chậm, lỗi xác thực hoặc queue đầy |
| Storage | Latency đọc/ghi, lỗi, connection pool, disk, CPU, memory, index lag | Nút thắt cổ chai hoặc backend sắp hết tài nguyên |
| Query | Latency tìm trace, lỗi API, timeout và tải đồng thời | UI chậm dù ingest vẫn hoạt động |

Tên metric cụ thể phụ thuộc phiên bản Collector, exporter và backend. Hãy khám phá metric endpoint của chính bản triển khai, ghi lại các metric quan trọng vào dashboard và đặt cảnh báo theo baseline. Không gắn nhãn metric bằng Trace ID hoặc Span ID vì cardinality sẽ tăng rất nhanh.

## 9. Chẩn đoán sự cố theo đường đi của dữ liệu

Khi trace không xuất hiện, lần lượt xác định dữ liệu đã đi tới đâu. Tránh bắt đầu bằng việc thay đổi sampling hoặc tăng replica trước khi biết điểm thất bại.

| Triệu chứng | Kiểm tra | Hướng xử lý ban đầu |
| --- | --- | --- |
| Không có request tới receiver | OTLP endpoint, DNS, port, TLS, network policy và receiver protocol | Sửa endpoint hoặc đường mạng; xác nhận receiver đang lắng nghe |
| Receiver nhận nhưng pipeline không có span | Cấu hình traces pipeline, processor filter và lỗi giải mã | Kiểm tra pipeline được kích hoạt và quy tắc filter |
| Processor nhận nhưng exporter không ghi | Exporter backend reference, credentials, TLS và lỗi component | Sửa cấu hình storage hoặc quyền ghi |
| Exporter báo thành công nhưng UI không tìm thấy trace | Query đang trỏ tới đúng backend chưa; index/visibility delay và time range | So sánh cấu hình storage của exporter/query và truy vấn theo Trace ID |
| Trace xuất hiện thiếu span | Sampling, filter, queue overflow, SDK flush và export error | Kiểm tra số span vào/ra từng lớp và chính sách sampling |
| Trace xuất hiện trễ | Batch timeout, retry, queue backlog, storage index lag | Đo độ trễ từng lớp và giảm nút thắt cổ chai |
| Collector tăng bộ nhớ hoặc restart | Queue, batch, memory limiter, giới hạn container | Giảm tải có kiểm soát, điều chỉnh batch và tăng năng lực phù hợp |
| Storage từ chối ghi liên tục | Quota, dung lượng, schema, kích thước batch và connection limit | Khắc phục nguyên nhân backend; phân loại lỗi trước khi retry |
| Query chậm khi ingest tăng | Tải đọc/ghi chung, index, truy vấn rộng và retention | Tối ưu query/index hoặc tách tài nguyên query và ingest |

Một phép thử hữu ích là tạo một trace kiểm thử có Trace ID đã biết, chứa một root span và vài span con, rồi theo dõi qua metric receiver, processor, exporter và storage. Nếu exporter báo lỗi, tập trung vào write path. Nếu exporter ghi thành công nhưng Query không thấy, xác minh backend logic và read path. Nếu span không tới exporter, xem processor và sampling. Cách này giúp thu hẹp vùng lỗi mà không thay đổi nhiều thành phần cùng lúc.

## 10. Bảo mật và độ bền của đường ghi

Đường OTLP và kết nối storage đều mang dữ liệu quan sát có thể nhạy cảm. Cần bật TLS khi đi qua mạng không tin cậy, dùng xác thực phù hợp, giới hạn quyền ghi của ingest và quyền đọc của query. Tránh công bố endpoint OTLP và giao diện quản trị rộng hơn nhu cầu thực tế.

Các nguyên tắc nên áp dụng:

- Dùng TLS/mTLS hoặc cơ chế bảo vệ tương đương cho kết nối giữa ứng dụng, Collector và storage theo yêu cầu môi trường.
- Cấp quyền tối thiểu: ingest chỉ có quyền ghi; query chỉ có quyền đọc nếu backend hỗ trợ tách quyền.
- Loại bỏ token, cookie, mật khẩu và dữ liệu cá nhân khỏi span attributes, events và baggage.
- Đặt retention và chính sách xóa dữ liệu phù hợp với yêu cầu vận hành và bảo vệ dữ liệu.
- Kiểm thử backup/restore và phục hồi storage; queue tạm không thay thế backup.
- Giám sát chứng chỉ, credential rotation, lỗi xác thực và thay đổi schema.

Độ bền dữ liệu không chỉ phụ thuộc việc exporter nhận phản hồi thành công. Cần hiểu backend xác nhận ghi ở thời điểm nào, replication và durability của backend được cấu hình ra sao, cũng như khả năng khôi phục sau sự cố. Với hệ thống yêu cầu không mất dữ liệu khi storage gián đoạn, hãy xác định rõ RPO/RTO và thử nghiệm kiến trúc đáp ứng các mục tiêu đó.

## 11. Khi nào nên dùng ghi trực tiếp?

| Tiêu chí | Ghi trực tiếp vào storage |
| --- | --- |
| Độ trễ ingest tới storage | Thường thấp hơn do ít lớp trung gian |
| Độ phức tạp vận hành | Ít thành phần hơn, không phải vận hành broker riêng |
| Phụ thuộc storage | Cao; storage chậm hoặc lỗi tác động trực tiếp đến ingest |
| Đệm khi backend gián đoạn | Phụ thuộc queue/retry được cấu hình; queue bộ nhớ không bền vững qua restart |
| Khả năng phát lại dữ liệu | Hạn chế nếu không có persistent queue hoặc log bền vững |
| Phù hợp | Môi trường có storage ổn định, yêu cầu vận hành gọn và chấp nhận cơ chế backpressure tương ứng |

Ghi trực tiếp là lựa chọn hợp lý khi backend có năng lực và độ sẵn sàng phù hợp, đường mạng ổn định và đội vận hành muốn giữ kiến trúc đơn giản. Nếu cần hấp thụ burst lớn, cô lập ingest khỏi storage, phát lại dữ liệu hoặc chịu gián đoạn backend dài, cần đánh giá persistent queue hoặc kiến trúc broker trung gian. Quyết định nên dựa trên yêu cầu mất dữ liệu, độ trễ, throughput và chi phí vận hành thực tế.

## 12. Quy trình triển khai và kiểm chứng

Một quy trình triển khai có thể thực hiện theo thứ tự sau:

1. **Chọn storage backend.** Xác nhận Jaeger v2 distribution hỗ trợ backend đó, đánh giá dung lượng, retention, index, xác thực và độ sẵn sàng.
2. **Khai báo storage.** Cấu hình storage extension và kiểm tra kết nối từ môi trường Jaeger v2.
3. **Nối exporter và query.** Đảm bảo storage exporter ghi vào đúng backend logic mà Query extension đọc.
4. **Bật OTLP receiver.** Chỉ mở protocol và port cần thiết; cấu hình Service, TLS và quyền truy cập.
5. **Thêm processor tối thiểu.** Bắt đầu với bảo vệ bộ nhớ và batch; chỉ thêm filter hoặc sampling sau khi đã có trace kiểm thử.
6. **Gửi trace mẫu.** Tạo trace có nhiều span, Resource `service.name`, attributes và status để kiểm tra cả write path lẫn read path.
7. **Kiểm thử lỗi storage.** Trong môi trường lab, làm backend chậm hoặc tạm ngắt kết nối để quan sát retry, queue, backpressure, memory và hành vi mất dữ liệu.
8. **Đo tải và mở rộng.** Tăng throughput theo từng bước, theo dõi độ trễ export, storage và query trước khi tăng replica.
9. **Thiết lập cảnh báo.** Cảnh báo khi export lỗi, queue tăng, memory gần giới hạn, storage latency cao hoặc query timeout.
10. **Ghi lại giới hạn vận hành.** Tài liệu hóa RPO/RTO, retention, quy trình phục hồi và người chịu trách nhiệm cho storage.

Khi hoàn tất, người vận hành phải chứng minh được một span đi từ ứng dụng qua OTLP receiver, processor và storage exporter tới đúng backend, sau đó được truy vấn lại bằng Jaeger Query. Đồng thời, cần biết điều gì xảy ra khi storage chậm, mất kết nối hoặc từ chối ghi. Đó là cơ sở để quyết định liệu kiến trúc ghi trực tiếp có đáp ứng được yêu cầu độ trễ, khả năng chịu lỗi và chi phí vận hành của hệ thống hay không.
