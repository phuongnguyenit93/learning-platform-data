# Vị trí của Jaeger trong luồng thu thập, xử lý, lưu trữ và phân tích trace

Jaeger là nền tảng mã nguồn mở dùng để thu thập, lưu trữ, truy vấn và trực quan hóa distributed trace. Trong hệ thống microservices, một yêu cầu có thể đi qua API Gateway, dịch vụ đơn hàng, thanh toán, kho hàng và nhiều thành phần hạ tầng. Log của từng dịch vụ cho biết điều gì xảy ra tại một điểm; trace liên kết các span của cùng một yêu cầu để cho thấy toàn bộ đường đi, thời gian chờ và quan hệ gọi giữa các dịch vụ.

Jaeger v2 đảm nhiệm phần backend của luồng tracing. Ứng dụng được instrument bằng OpenTelemetry SDK để tạo span và truyền ngữ cảnh; SDK gửi dữ liệu theo OTLP đến Jaeger hoặc một OpenTelemetry Collector đứng phía trước. Jaeger tiếp nhận, xử lý theo pipeline, ghi span vào storage, sau đó cung cấp API và giao diện để tìm kiếm, phân tích trace. Jaeger v2 được xây dựng trên framework OpenTelemetry Collector, vì vậy cấu hình và pipeline của nó dùng mô hình receiver, processor, exporter, connector và extension quen thuộc của Collector.

Bài học này giải thích vị trí của Jaeger trong toàn bộ luồng dữ liệu, vai trò của từng thành phần, cách dữ liệu đi từ ứng dụng đến giao diện truy vấn, cùng các điểm cần kiểm tra khi trace bị thiếu hoặc không đầy đủ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả luồng từ OpenTelemetry SDK đến OTLP receiver, pipeline, storage và Query/UI của Jaeger.
- Phân biệt vai trò collector, query, ingester và all-in-one trong Jaeger v2.
- Giải thích receiver, processor, exporter và extension trong cấu hình Jaeger.
- Chọn backend lưu trữ và nhận biết giới hạn của in-memory storage.
- Hiểu head-based sampling, remote sampling và tail-based sampling.
- Đọc trace, phân tích span và quan hệ giữa các dịch vụ.
- Xác định các điểm có thể làm mất span khi triển khai Jaeger trên Kubernetes.

## 1. Jaeger nằm ở đâu trong kiến trúc observability?

Jaeger là nơi tiếp nhận và phân tích trace. Nó không tự động tạo span thay cho ứng dụng và cũng không phải kho lưu trữ tổng quát cho log hoặc metric. Ứng dụng cần được instrument bằng OpenTelemetry API/SDK hoặc thư viện tương thích trước khi có dữ liệu để gửi.

Luồng phổ biến có thể biểu diễn như sau:

```mermaid
flowchart LR
    A["Ứng dụng A<br/>OpenTelemetry SDK"] -->|OTLP| C["OpenTelemetry Collector<br/>tùy chọn"]
    B["Ứng dụng B<br/>OpenTelemetry SDK"] -->|OTLP| C
    C -->|OTLP| D["Jaeger Collector pipeline"]
    A2["Ứng dụng không qua Collector"] -->|OTLP| D
    D --> E["Trace storage"]
    E --> F["Jaeger Query API"]
    F --> G["Jaeger UI"]
    F --> H["Công cụ / API client"]
    I["Sampling policy"] -.-> A
    I -.-> B
```

Có thể triển khai Collector ở giữa hoặc gửi thẳng đến Jaeger:

- **Ứng dụng → Jaeger:** phù hợp với môi trường nhỏ, ít bước xử lý hoặc khi Jaeger đảm nhiệm luôn việc nhận OTLP.
- **Ứng dụng → OpenTelemetry Collector → Jaeger:** phù hợp khi cần thu thập đồng thời traces, metrics, logs; bổ sung thuộc tính Kubernetes; lọc dữ liệu; áp dụng tail sampling; hoặc định tuyến telemetry đến nhiều backend.
- **Ứng dụng → Collector gateway → Kafka → Jaeger ingester → storage:** phù hợp khi cần một hàng đợi bền vững để hấp thụ lưu lượng tăng đột biến và tách tốc độ nhận dữ liệu khỏi tốc độ ghi storage.

OpenTelemetry Collector phía trước Jaeger là tùy chọn. Jaeger v2 đã đóng gói nhiều thành phần của OpenTelemetry Collector và có thể tự nhận, xử lý, xuất trace. Nếu tổ chức đã có Collector để xử lý nhiều loại telemetry hoặc chuẩn hóa dữ liệu, Collector đó có thể đứng trước Jaeger.

### Jaeger v2 khác gì ở cấp kiến trúc?

Jaeger v2 dùng một binary có thể cấu hình để đảm nhiệm các vai trò khác nhau:

| Vai trò | Trách nhiệm |
|---|---|
| Collector | Nhận span từ ứng dụng và ghi chúng vào storage |
| Query | Cung cấp API và Jaeger UI để tìm kiếm, đọc và trực quan hóa trace |
| Ingester | Đọc span từ Kafka rồi ghi vào storage |
| All-in-one | Chạy chức năng collector và query trong cùng một tiến trình |
| Agent | Chạy gần ứng dụng để chuyển tiếp dữ liệu; với triển khai mới, Jaeger khuyến nghị cân nhắc OpenTelemetry Collector chuẩn cho vai trò này |

Một tiến trình Jaeger có thể chạy all-in-one để thử nghiệm. Khi dùng storage bên ngoài, collector và query có thể tách thành các workload riêng và mở rộng độc lập: collector chịu tải ghi, query chịu tải đọc. Collector và query là các thành phần stateless; trạng thái trace nằm trong storage.

All-in-one dùng in-memory storage phù hợp cho phát triển và kiểm thử. Dữ liệu trong bộ nhớ sẽ mất khi tiến trình khởi động lại và bị giới hạn bởi cấu hình dung lượng. Không nên dùng cấu hình này làm nơi lưu trace production cần giữ lâu dài.

## 2. Từ ứng dụng đến OTLP receiver

### 2.1 Ứng dụng tạo trace và span

Một trace đại diện cho một hành trình xử lý logic, thường tương ứng với một request hoặc một workflow. Trace chứa nhiều span. Mỗi span mô tả một thao tác có thời điểm bắt đầu, thời lượng, trạng thái và ngữ cảnh riêng.

Một span thường có các thành phần:

- **Trace ID:** định danh trace, dùng để liên kết các span thuộc cùng hành trình.
- **Span ID:** định danh duy nhất của span.
- **Parent Span ID:** liên kết span hiện tại với span cha nếu có quan hệ cha-con.
- **Tên và loại span:** ví dụ `HTTP GET /orders` hoặc thao tác truy vấn cơ sở dữ liệu.
- **Thời điểm bắt đầu và thời lượng:** giúp xác định phần nào tiêu tốn thời gian.
- **Resource attributes:** mô tả thực thể phát telemetry, chẳng hạn `service.name`, `service.version`, `deployment.environment.name`, `k8s.namespace.name` và `k8s.pod.name`.
- **Span attributes:** mô tả request hoặc thao tác, chẳng hạn HTTP method, route, status code hay loại truy vấn.
- **Events và status:** ghi sự kiện tại một thời điểm trong span, lỗi hoặc kết quả xử lý.
- **Links:** liên kết đến span khác khi quan hệ không phù hợp với mô hình cha-con, ví dụ các tác vụ bất đồng bộ hoặc fan-in/fan-out.

OpenTelemetry SDK tạo span và truyền trace context qua các ranh giới dịch vụ. Với HTTP, W3C Trace Context thường được biểu diễn qua header `traceparent` và có thể kèm `tracestate`. Nếu một dịch vụ không tiếp nhận hoặc không chuyển tiếp context, trace có thể bị tách thành nhiều trace riêng dù các request có quan hệ nghiệp vụ.

Tên dịch vụ cần ổn định và có ý nghĩa. Đặt `service.name=checkout` giúp nhóm các span theo dịch vụ; dùng tên pod hoặc container làm `service.name` sẽ tạo nhiều danh tính dịch vụ không cần thiết. Pod, namespace, phiên bản và môi trường nên là các thuộc tính bổ sung.

### 2.2 Gửi trace bằng OTLP

Jaeger v2 nhận trace qua OpenTelemetry Protocol (OTLP). Hai cổng mặc định thường gặp là:

| Giao thức | Cổng mặc định | Cách gửi |
|---|---:|---|
| OTLP/gRPC | 4317 | Gọi OTLP TraceService qua gRPC |
| OTLP/HTTP | 4318 | Gửi Protobuf hoặc JSON đến endpoint `/v1/traces` |

Ví dụ cấu hình exporter OTLP/HTTP ở phía ứng dụng:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://jaeger-collector:4318/v1/traces
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
OTEL_SERVICE_NAME=checkout
```

Tên host trong ví dụ là DNS Service của Kubernetes hoặc địa chỉ có thể truy cập từ ứng dụng. Khi dùng OTLP/gRPC, endpoint thường là `jaeger-collector:4317`. Hãy đối chiếu giao thức của SDK với receiver được bật ở Jaeger.

Jaeger v2 vẫn có thể bật receiver tương thích với định dạng Jaeger cũ hoặc Zipkin để hỗ trợ hệ thống đang chuyển đổi. Với triển khai mới, nên ưu tiên OTLP để thống nhất instrumentation và tránh phụ thuộc vào các giao thức Jaeger đời cũ đã bị đánh dấu deprecated.

Jaeger chỉ nhận dữ liệu trace qua OTLP. Việc một SDK xuất metric hoặc log đến cùng endpoint không có nghĩa Jaeger sẽ lưu các loại telemetry đó. Metrics và logs cần backend phù hợp; có thể dùng OpenTelemetry Collector để định tuyến chúng đến những backend riêng.

## 3. Pipeline tiếp nhận và xử lý của Jaeger v2

Jaeger v2 dùng cấu hình YAML theo định dạng OpenTelemetry Collector. Một pipeline trace thường có cấu trúc:

```text
Receiver → Processor(s) → Exporter
```

- **Receiver** mở endpoint và giải mã dữ liệu đầu vào, ví dụ OTLP/gRPC hoặc OTLP/HTTP.
- **Processor** xử lý span trước khi xuất, ví dụ gom batch, giới hạn bộ nhớ, bổ sung hoặc xóa thuộc tính, lọc span hay lấy mẫu theo toàn trace.
- **Exporter** gửi span đến đích, ví dụ Jaeger storage hoặc Kafka.
- **Connector** nối các pipeline hoặc chuyển đổi luồng telemetry giữa pipeline.
- **Extension** cung cấp chức năng dùng chung như cấu hình storage, query API/UI, health check hoặc remote sampling.

Trong Jaeger, các thành phần riêng của dự án kết nối pipeline OpenTelemetry với khả năng truy vấn trace:

| Thành phần Jaeger | Chức năng |
|---|---|
| `jaeger_storage` extension | Khai báo và chia sẻ cấu hình các backend lưu trace |
| `jaeger_storage_exporter` | Ghi span vào backend được khai báo trong storage extension |
| `jaeger_query` extension | Mở Query API và giao diện Jaeger UI, đọc dữ liệu từ storage |
| `remote_sampling` extension | Phục vụ cấu hình sampling tập trung cho SDK |
| `adaptive_sampling` processor | Tính xác suất sampling thích ứng theo lưu lượng của dịch vụ và endpoint |

### Ví dụ cấu hình all-in-one tối giản

Cấu hình sau minh họa một pipeline nhận OTLP, gom batch, ghi vào bộ nhớ và phục vụ UI. Nó phù hợp để hiểu mối liên kết giữa các thành phần hoặc thử nghiệm cục bộ; backend bộ nhớ không phải lựa chọn lưu trữ production.

```yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_query:
    storage:
      traces: local_memory
    http:
      endpoint: 0.0.0.0:16686

  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory
```

Lưu cấu hình vào file, mount file vào container nếu chạy trong container, sau đó khởi chạy Jaeger với tham số `--config`:

```bash
jaeger --config /etc/jaeger/config.yaml
```

Trong ví dụ trên, tên `local_memory` phải được dùng thống nhất ở ba nơi: backend trong `jaeger_storage`, storage mà `jaeger_query` đọc và storage mà exporter ghi. Nếu ba thành phần tham chiếu sai tên hoặc query đọc một backend khác, collector có thể nhận span nhưng người dùng không tìm thấy trace trong UI.

### Chọn processor theo mục đích

- **Batch processor:** gom nhiều span trước khi gửi để giảm số lần ghi và tăng hiệu quả xử lý. Batch làm tăng một lượng nhỏ độ trễ chờ gom dữ liệu.
- **Memory limiter:** giúp pipeline phản ứng khi bộ nhớ tiến gần giới hạn, giảm nguy cơ tiến trình bị OOM. Cần đặt giới hạn phù hợp với memory limit của container.
- **Attributes processor:** chuẩn hóa, bổ sung hoặc xóa thuộc tính. Có thể dùng để thêm metadata môi trường hoặc loại bỏ trường nhạy cảm trước khi lưu.
- **Filter processor:** bỏ span hoặc event theo điều kiện. Cấu hình filter sai có thể làm trace thiếu mắt xích và khiến việc điều tra sai lệch.
- **Tail sampling processor:** giữ hoặc loại bỏ trace sau khi đã thu thập đủ các span cần thiết để ra quyết định.

Thứ tự processor có ý nghĩa. Ví dụ, giới hạn bộ nhớ thường nên được áp dụng sớm; sau đó mới xử lý thuộc tính, sampling hoặc batch theo thiết kế pipeline. Không nên thêm filter chỉ để giảm chi phí trước khi xác nhận rằng các span bị lọc không cần cho điều tra.

Cấu hình Jaeger v2 được cung cấp bằng file YAML qua `--config`; các biến môi trường không tự động thay thế cơ chế cấu hình kiểu Jaeger v1. File YAML vẫn có thể tham chiếu biến môi trường theo cú pháp của OpenTelemetry Collector. Các biến `OTEL_*` trong ví dụ exporter ở trên là cấu hình SDK ứng dụng, không phải biến cấu hình backend Jaeger.

## 4. Lưu trữ trace

Sau khi pipeline xuất span, Jaeger Storage Exporter ghi dữ liệu vào backend đã đăng ký trong `jaeger_storage`. Query extension sử dụng cùng cấu hình storage để tìm trace, tải span và hiển thị kết quả.

Một số lựa chọn lưu trữ thường gặp:

| Backend | Khi nào cân nhắc | Điểm cần lưu ý |
|---|---|---|
| Memory | Local development, demo và test | Dữ liệu mất khi tiến trình dừng; dung lượng giới hạn |
| Badger | Triển khai nhỏ, một instance hoặc thử nghiệm có lưu trên đĩa | Gắn với đĩa cục bộ và khó mở rộng ngang như backend phân tán |
| OpenSearch | Hệ thống production cần tìm kiếm và mở rộng theo cụm | Cần quản lý index, shard, replica, dung lượng, bảo mật và retention |
| Elasticsearch | Hệ thống đã vận hành Elasticsearch | Cần kiểm soát mapping, index lifecycle và năng lực ghi/đọc |
| Cassandra | Hệ thống đã có vận hành Cassandra và nhu cầu lưu trữ phân tán | Cần thiết kế schema, capacity và vận hành cụm |
| ClickHouse | Hệ thống muốn thử nghiệm backend phân tích dạng cột | Tình trạng hỗ trợ có thể phụ thuộc phiên bản và feature gate; kiểm tra tài liệu phiên bản đang triển khai |
| Remote Storage API | Muốn tích hợp backend tùy chỉnh qua gRPC | Phải triển khai dịch vụ đáp ứng API storage tương ứng |

Tài liệu Jaeger 2.23 nêu OpenSearch là lựa chọn được nhóm Jaeger khuyến nghị hơn Cassandra cho triển khai production quy mô lớn. Quyết định cuối cùng vẫn cần dựa trên năng lực vận hành, workload tìm kiếm, retention, chi phí và kinh nghiệm của tổ chức.

### Primary storage và archive storage

Jaeger hỗ trợ hai mục đích lưu trữ:

- **Primary storage:** lưu trace mới được ingest và phục vụ tìm kiếm hằng ngày. Thường đặt retention tương đối ngắn để kiểm soát chi phí.
- **Archive storage:** giữ những trace được chọn thủ công, ví dụ trace liên quan đến sự cố hoặc cần phân tích lâu dài. Dữ liệu không tự động chuyển sang archive; người vận hành chủ động lưu trace cần giữ.

Hai vai trò có thể dùng backend khác loại. Ví dụ, primary storage có thể dùng OpenSearch với retention ngắn, còn archive storage dùng backend có thời hạn giữ dài hơn.

### Độ bền dữ liệu và hàng đợi

Có hai mô hình phổ biến:

1. **Collector ghi trực tiếp vào storage:** đơn giản, ít thành phần và dễ vận hành. Storage phải chịu được cả lưu lượng trung bình lẫn đỉnh. Hàng đợi trong bộ nhớ có thể hấp thụ dao động ngắn, nhưng không bảo vệ dữ liệu khi tiến trình mất hoặc storage quá tải kéo dài.
2. **Collector ghi vào Kafka, ingester đọc Kafka rồi ghi storage:** Kafka đóng vai trò hàng đợi bền vững, giúp tách tốc độ nhận span khỏi tốc độ ghi storage và hỗ trợ scale ingester. Cần theo dõi consumer lag, dung lượng và retention của topic, replication, lỗi ghi và khả năng retry.

Cần hiểu rõ thời điểm một span được xem là đã lưu bền vững. Với `jaeger_storage_exporter`, một queue có thể xác nhận span ngay sau khi đưa vào queue, trước khi storage ghi xong. Nếu yêu cầu pipeline phải chờ kết quả ghi, cần cấu hình `wait_for_result: true` theo hướng dẫn Data Durability của Jaeger; cách cấu hình này cũng có ràng buộc với batch processor. Không nên mặc định rằng bật queue đồng nghĩa với bảo đảm không mất dữ liệu.

Để thiết kế durability, cần xác định rõ mục tiêu mất dữ liệu cho phép, thời gian storage có thể gián đoạn, dung lượng buffer, chính sách retry, dead-letter handling và cách phục hồi sau sự cố. Không có cấu hình sampling nào thay thế được cơ chế lưu trữ bền vững.

## 5. Truy vấn và phân tích trace

Jaeger Query đọc dữ liệu từ storage và cung cấp API cùng giao diện web. Các cổng mặc định quan trọng:

| Cổng | Chức năng |
|---:|---|
| 16686/HTTP | Jaeger UI và HTTP query API |
| 16685/gRPC | QueryService gRPC |
| 4317/gRPC | OTLP trace ingestion |
| 4318/HTTP | OTLP trace ingestion |
| 13133/HTTP | Health check khi bật healthcheck extension |
| 8888/HTTP | Metrics của backend để hệ thống Prometheus-compatible scrape |

API truy vấn gRPC được khuyến nghị cho tích hợp lập trình là QueryService v3 trên cổng 16685. HTTP API v3 sử dụng đường dẫn `/api/v3/` trên cổng 16686. Jaeger UI cũng đọc trace qua API truy vấn này.

### Đọc trace theo thứ tự

Khi điều tra một request chậm, hãy đi từ tổng quan đến span cụ thể:

1. Tìm trace theo service, operation, thời gian, duration, trạng thái hoặc tag.
2. Mở trace và xem timeline. Mỗi span được hiển thị theo thời điểm bắt đầu và thời lượng, giúp nhận ra khoảng chờ và các nhánh xử lý song song.
3. Tìm span có duration lớn, trạng thái lỗi hoặc event bất thường.
4. Mở chi tiết span để đọc service, operation, parent, attributes, events, status và links.
5. Lần theo quan hệ cha-con hoặc span link để xác định request đã đi qua thành phần nào.
6. Đối chiếu timestamp, log và metric của cùng dịch vụ để kiểm tra giả thuyết nguyên nhân.

Một span con kéo dài lâu có thể do xử lý nội bộ, gọi dịch vụ khác, truy vấn database hoặc chờ queue. Không nên kết luận một dịch vụ là nguyên nhân chỉ vì span của nó nằm gần cuối trace; hãy xem quan hệ nhân quả và thời gian chờ thực tế.

### Quan hệ giữa các dịch vụ

Jaeger có thể hiển thị System Architecture graph để biểu diễn quan hệ gọi giữa các service. Đây là quan hệ một bước quan sát được từ trace. Nếu đồ thị cho thấy A–B và B–C, điều đó chỉ chứng minh đã quan sát thấy các lời gọi A→B và B→C; không đủ để kết luận một trace cụ thể đi theo chuỗi A→B→C.

Với storage phân tán trong production, việc xây dựng service dependency graph có thể cần tiến trình tổng hợp riêng, chẳng hạn Spark job của dự án `spark-dependencies`, để tính và ghi quan hệ vào storage. Vì vậy, UI không có service graph chưa chắc đồng nghĩa với receiver không nhận trace. Hãy kiểm tra cấu hình và lịch chạy job tổng hợp.

Trace có thể là directed acyclic graph (DAG), không nhất thiết chỉ là cây cha-con. Span links giúp biểu diễn quan hệ giữa các công việc bất đồng bộ hoặc các trace có liên hệ logic mà không có một parent duy nhất.

### Service Performance Monitoring

Jaeger có thể tổng hợp thông tin từ trace thành chỉ số hiệu năng dịch vụ, ví dụ request rate, error rate và latency. Tính năng này thường được gọi là Service Performance Monitoring (SPM) và cần backend metrics tương thích Prometheus được cấu hình để lưu các metric suy ra từ span. Jaeger vẫn là backend trace; không nên coi nó là nơi thay thế Prometheus hoặc hệ thống quản lý log.

## 6. Sampling: kiểm soát lượng trace được giữ

Sampling quyết định trace nào được ghi nhận và chuyển tiếp. Mục tiêu là giảm chi phí instrumentation, network, xử lý và storage trong khi vẫn giữ đủ dữ liệu để điều tra.

### Head-based sampling

Head-based sampling quyết định ngay khi trace bắt đầu, thường được thực hiện trong OpenTelemetry SDK. Ví dụ, xác suất 0,1 nghĩa là trung bình khoảng một trong mười trace được chọn. Quyết định sớm giúp giảm tải từ ứng dụng trở đi, nhưng SDK chưa biết request sẽ kết thúc thành công hay thất bại khi đưa ra quyết định.

Remote sampling là cách quản lý head sampling tập trung. SDK lấy chính sách từ Jaeger qua `remote_sampling` extension. Chính sách có thể được đọc từ file hoặc tính thích ứng theo lưu lượng, và có thể đặt theo service hoặc operation. Các kiểu thường gặp gồm probabilistic sampler và rate-limiting sampler.

### Tail-based sampling

Tail-based sampling chờ đến khi đã thu thập các span của trace rồi mới quyết định giữ hay bỏ. Nhờ biết kết quả cuối, chính sách có thể ưu tiên:

- Trace có span lỗi hoặc status không thành công.
- Trace vượt ngưỡng latency.
- Trace thuộc service hoặc operation quan trọng.
- Một tỷ lệ nhỏ trace bình thường để làm mẫu đối chiếu.

Tail sampling đòi hỏi ứng dụng ghi và xuất nhiều dữ liệu hơn trước khi quyết định. Collector phải giữ trạng thái trace trong bộ nhớ cho đến khi đủ điều kiện ra quyết định, do đó tiêu thụ CPU và RAM cao hơn. Cần điều chỉnh thời gian chờ quyết định, giới hạn bộ nhớ, số trace đồng thời và năng lực xử lý.

Khi chạy nhiều replica tail-sampling collector, các span của cùng một trace phải được định tuyến đến cùng một replica để một bộ xử lý có đủ dữ liệu ra quyết định. Có thể dùng cơ chế load balancing định tuyến theo Trace ID. Nếu span của cùng trace bị chia sang nhiều replica, mỗi replica có thể chỉ nhìn thấy một phần trace và quyết định sampling không chính xác.

### Chọn chiến lược phù hợp

| Nhu cầu | Chiến lược gợi ý |
|---|---|
| Giảm tải sớm cho ứng dụng và storage | Head-based sampling |
| Áp dụng tỷ lệ thống nhất theo service/operation | Remote sampling |
| Ưu tiên trace lỗi hoặc chậm sau khi có kết quả | Tail-based sampling |
| Giữ lượng trace mục tiêu theo lưu lượng từng endpoint | Adaptive sampling |

Sampling là hành vi loại bỏ có chủ đích. Khi điều tra trace bị thiếu, cần kiểm tra sampling policy trước khi kết luận pipeline hoặc storage làm mất dữ liệu. Nếu cần điều tra sự cố hiếm, hãy bảo đảm chính sách vẫn giữ trace lỗi hoặc có cơ chế tăng sampling tạm thời theo quy trình vận hành.

## 7. Đưa Jaeger v2 lên Kubernetes

Jaeger v2 có thể chạy dưới dạng container và được cấu hình bằng YAML. Tài liệu dự án hỗ trợ quản lý Jaeger v2 trên Kubernetes bằng OpenTelemetry Operator hoặc Helm chart.

Một kiến trúc production điển hình có thể gồm:

```mermaid
flowchart TB
    subgraph Workloads["Namespace ứng dụng"]
      A["Service Pods<br/>OpenTelemetry SDK"]
      B["OpenTelemetry Collector<br/>DaemonSet hoặc sidecar"]
      A --> B
    end
    B -->|OTLP| C["Jaeger Collector<br/>Deployment + Service"]
    C -->|ghi trực tiếp| D["OpenSearch / Cassandra<br/>Storage cluster"]
    D --> E["Jaeger Query<br/>Deployment + Service"]
    E --> F["Ingress / Internal UI"]
    C -.-> G["Prometheus"]
    E -.-> G
    C -->|Kafka exporter, tùy chọn| H["Kafka"]
    H -->|Kafka receiver| I["Jaeger Ingester<br/>Deployment"]
    I -->|ghi trace| D
```

Các thành phần thường được bố trí như sau:

- **OpenTelemetry Collector dạng DaemonSet hoặc sidecar:** nhận telemetry gần workload, bổ sung metadata Kubernetes như namespace, pod và node, rồi gửi về gateway hoặc Jaeger.
- **OpenTelemetry Collector dạng gateway (tùy chọn):** tập trung xử lý, định tuyến và tail sampling trước khi gửi đến Jaeger.
- **Jaeger Collector Deployment:** nhận OTLP và ghi trace. Có thể tăng replica khi tải ingest tăng.
- **Jaeger Query Deployment:** phục vụ UI và API. Có thể scale độc lập với collector khi nhiều người dùng truy vấn.
- **Storage:** OpenSearch, Elasticsearch hoặc Cassandra được vận hành như dịch vụ riêng hoặc cụm có trạng thái. Cần theo dõi dung lượng, shard, replica, I/O và retention.
- **Kafka (tùy chọn):** đặt giữa collector và ingester để buffer dữ liệu khi cần tách ingest khỏi storage.
- **Ingress hoặc gateway nội bộ:** kiểm soát truy cập UI/API, TLS và xác thực.

### Những điểm cấu hình cần chú ý

1. **ConfigMap:** lưu file YAML của Jaeger v2 và mount vào container. Khởi chạy binary với đường dẫn cấu hình đã mount bằng `--config`.
2. **Secret:** lưu mật khẩu storage, chứng thư TLS và thông tin xác thực. Không ghi credential trực tiếp vào ConfigMap hoặc image.
3. **Service và DNS:** ứng dụng phải gọi đúng Service và cổng OTLP của Jaeger Collector. Kiểm tra NetworkPolicy, DNS, Ingress và firewall nếu kết nối thất bại.
4. **Resource requests/limits:** cấp CPU và RAM phù hợp cho collector, đặc biệt khi dùng tail sampling hoặc queue lớn. Theo dõi OOMKilled và throttling.
5. **Autoscaling:** scale collector theo lưu lượng ingest và query theo tải đọc. Scale tail-sampling collector cần giữ định tuyến theo Trace ID.
6. **Probes:** bật healthcheck extension và cấu hình readiness/liveness phù hợp. Health check v2 mặc định thường được phục vụ trên cổng 13133, đường dẫn `/status`.
7. **Metrics và logs:** scrape metrics backend trên cổng 8888; thu stdout/stderr của container để quan sát lỗi receiver, processor, exporter và query.
8. **Bảo mật:** dùng TLS hoặc mTLS cho kết nối cần bảo vệ; giới hạn mạng truy cập UI và OTLP; bật xác thực ở query endpoint hoặc đặt sau proxy xác thực.
9. **Retention và backup:** đặt thời hạn lưu phù hợp với yêu cầu điều tra, quyền riêng tư và chi phí. Có kế hoạch phục hồi storage và kiểm tra khả năng đọc dữ liệu sau nâng cấp.

Khi triển khai all-in-one trên Kubernetes để demo, cần nhớ rằng pod bị thay thế có thể làm mất dữ liệu memory. Với production, tách workload và dùng backend bền vững có chiến lược backup/retention rõ ràng.

## 8. Chẩn đoán trace bị thiếu hoặc không đầy đủ

Khi trace không xuất hiện trong UI, hãy xác định dữ liệu biến mất ở đoạn nào: ứng dụng, đường truyền OTLP, receiver, processor, exporter, storage hay query. Kiểm tra theo từng ranh giới sẽ giúp thu hẹp nguyên nhân nhanh hơn.

| Triệu chứng | Khu vực cần kiểm tra | Cách xác minh |
|---|---|---|
| Không có trace mới | SDK và kết nối OTLP | Kiểm tra instrumentation, exporter endpoint, protocol, DNS, port 4317/4318, TLS và lỗi export ở ứng dụng |
| Chỉ thấy một phần dịch vụ | Context propagation | Kiểm tra header `traceparent`, middleware instrumentation và việc tạo span ở từng service |
| Trace có span nhưng thiếu một số thao tác | Sampling hoặc processor | Kiểm tra head/tail sampling, filter processor, điều kiện lọc attribute và thời gian chờ tail sampling |
| Collector nhận dữ liệu nhưng UI không tìm thấy | Exporter, storage và query | Kiểm tra log lỗi ghi, retry, queue, quyền truy cập storage, index, alias và cấu hình storage mà query sử dụng |
| Trace biến mất khi tải tăng | Năng lực pipeline/storage | Kiểm tra CPU, RAM, OOM, queue đầy, exporter retry, storage latency, Kafka consumer lag và dropped-span metrics |
| Trace chỉ có sau một khoảng trễ | Batch, queue hoặc backend | Kiểm tra batch timeout, queue depth, retry/backoff, Kafka lag và thời gian refresh/index của storage |
| Service graph trống | Dependency aggregation | Kiểm tra dữ liệu trace giữa các service, service name và job tổng hợp dependency |
| Timeline có thứ tự thời gian bất thường | Đồng hồ và quan hệ span | Kiểm tra NTP/clock drift, parent context và cảnh báo clock skew adjustment của Jaeger |

### Quy trình điều tra đề xuất

**Bước 1 — Tạo một request có thể tái hiện.** Ghi lại thời điểm, service, operation và Trace ID nếu ứng dụng có thể log trace context. Dùng một request kiểm thử để so sánh trước và sau mỗi thay đổi.

**Bước 2 — Xác nhận ứng dụng đã tạo span.** Bật log exporter hoặc debug tạm thời ở SDK/Collector phù hợp. Kiểm tra `service.name`, Trace ID, span count và sampling decision. Nếu SDK không tạo span hoặc đã loại trace ở head sampling, Jaeger sẽ không thể hiển thị dữ liệu đó.

**Bước 3 — Kiểm tra đường truyền đến receiver.** Xác minh DNS Service, port, giao thức, endpoint HTTP `/v1/traces`, TLS và NetworkPolicy. Kiểm tra receiver có bật trong `service.pipelines.traces` hay không.

**Bước 4 — Kiểm tra pipeline.** Đọc log của receiver, processor và exporter; quan sát số span nhận, số span xuất, lỗi xử lý, queue capacity và retry. Rà soát filter/attributes processor để tìm điều kiện có thể loại span.

**Bước 5 — Kiểm tra storage.** Xác minh Jaeger có thể kết nối và ghi vào backend, index được tạo, dung lượng còn đủ, credential hợp lệ và chính sách retention chưa xóa dữ liệu. Nếu dùng Kafka, kiểm tra topic, replication, retention và consumer lag của ingester.

**Bước 6 — Kiểm tra Query/UI.** Đảm bảo `jaeger_query.storage.traces` trỏ đến đúng backend mà exporter đang ghi. Mở rộng khoảng thời gian tìm kiếm, kiểm tra đúng service name và dùng Query API nếu cần phân biệt lỗi giao diện với lỗi truy vấn.

**Bước 7 — Đối chiếu sampling và context.** Nếu trace có span gốc nhưng thiếu dịch vụ phía sau, xác minh trace context có được truyền qua HTTP, gRPC, message queue hoặc tác vụ bất đồng bộ không. Nếu chỉ thiếu một số trace, đối chiếu sampling policy trước khi điều tra lỗi ghi.

Một lưu ý quan trọng: filter processor có thể chủ động bỏ span và làm trace bị đứt; tail sampling có thể chưa đưa ra quyết định nếu chưa đủ span hoặc hết thời gian chờ; storage có thể nhận dữ liệu nhưng query không đọc đúng backend. Ba tình huống này tạo ra biểu hiện gần giống nhau trên UI nhưng cần cách xử lý khác nhau.

## 9. Ví dụ phân tích một request checkout chậm

Giả sử người dùng gửi yêu cầu checkout và trace thể hiện các span sau:

| Service | Operation | Duration | Quan sát |
|---|---|---:|---|
| api-gateway | `POST /checkout` | 1.8 s | Span gốc |
| order-service | `CreateOrder` | 1.6 s | Gọi payment và inventory |
| payment-service | `AuthorizePayment` | 1.2 s | Có span con gọi nhà cung cấp thanh toán |
| inventory-service | `ReserveStock` | 120 ms | Hoàn tất nhanh |
| database | `SELECT inventory` | 15 ms | Không phải đoạn chiếm thời gian lớn |

Cách phân tích:

1. Mở trace và nhìn timeline để xác định span nào chiếm phần lớn 1,8 giây.
2. Mở `AuthorizePayment` và span con để xác định thời gian nằm ở xử lý nội bộ hay lời gọi ra ngoài.
3. Kiểm tra attributes như HTTP status, retry count, endpoint và vùng triển khai; tránh ghi token hoặc dữ liệu cá nhân vào span.
4. So sánh trace thành công và trace chậm để tìm khác biệt về retry, lỗi upstream hoặc thời gian chờ.
5. Kiểm tra log và metric của payment-service trong cùng khoảng thời gian để xác nhận nguyên nhân.

Trong ví dụ, `payment-service` có thời lượng lớn nhất và database inventory chỉ mất 15 ms. Đây là nơi nên điều tra tiếp, nhưng cần xem span con và tín hiệu liên quan trước khi kết luận. Nếu không thấy trace lỗi trong Jaeger, hãy kiểm tra sampling policy có giữ span lỗi hay không.

## 10. Checklist vận hành

Trước khi đưa Jaeger v2 vào production, hãy xác nhận:

- [ ] Ứng dụng dùng OpenTelemetry SDK và đặt `service.name` ổn định.
- [ ] Trace context được truyền qua HTTP, gRPC và các ranh giới bất đồng bộ.
- [ ] OTLP endpoint, port, protocol và TLS khớp với receiver.
- [ ] Pipeline khai báo đúng receiver, processor và exporter.
- [ ] `jaeger_storage`, exporter và `jaeger_query` tham chiếu cùng backend trace.
- [ ] Backend storage có retention, capacity, replica và backup phù hợp.
- [ ] Sampling policy được hiểu rõ và có cách giữ trace lỗi quan trọng.
- [ ] Queue, retry, Kafka lag và dropped spans được giám sát.
- [ ] Collector và query có thể scale độc lập khi cần.
- [ ] Kubernetes probes, resource limits, Secret, NetworkPolicy và TLS được cấu hình.
- [ ] UI/API chỉ mở cho nhóm người dùng được phép.
- [ ] Có request kiểm thử định kỳ để phát hiện sớm lỗi ingest hoặc query.

## Kết luận

Jaeger v2 nằm ở phía backend của distributed tracing: nó nhận span do ứng dụng instrument tạo ra, xử lý dữ liệu qua pipeline theo mô hình OpenTelemetry Collector, ghi trace vào storage và cung cấp Query API/UI để điều tra. Hiểu rõ ranh giới giữa SDK, receiver, processor, exporter, storage và query là nền tảng để thiết kế hệ thống có thể mở rộng và chẩn đoán chính xác khi trace bị thiếu. Khi vận hành trên Kubernetes, cần quan tâm đồng thời đến định tuyến OTLP, năng lực collector, durability của storage, sampling, bảo mật và giám sát.

## Tài liệu tham khảo

- [Jaeger v2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23 — APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2.23 — Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2.23 — Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2.23 — Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/)
- [Jaeger v2.23 — Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/data-durability/)
