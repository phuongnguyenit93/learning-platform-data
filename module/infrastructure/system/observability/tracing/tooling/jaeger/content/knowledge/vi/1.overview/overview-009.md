# Lộ trình học từ môi trường cục bộ đến vận hành Jaeger

## Mục tiêu và kết quả cần đạt

Jaeger v2 là backend truy vết phân tán dựa trên OpenTelemetry Collector. Một hệ thống hoàn chỉnh cần nhiều phần phối hợp: ứng dụng tạo span bằng OpenTelemetry SDK, gửi trace qua OTLP, pipeline tiếp nhận và xử lý dữ liệu, storage lưu trace, còn Jaeger Query và UI giúp tìm kiếm, phân tích. Khi triển khai thật, nhóm vận hành còn phải quản lý sampling, dung lượng, bảo mật, độ sẵn sàng và những trường hợp dữ liệu bị mất trên đường truyền.

Bài học này đưa ra một lộ trình tăng dần từ máy cá nhân tới Kubernetes. Mỗi chặng có mục tiêu, thao tác thực hành và tiêu chí hoàn thành để người học biết mình đã sẵn sàng chuyển sang bước tiếp theo hay chưa.

Sau khi hoàn thành, bạn có thể:

- Tạo trace có ý nghĩa từ một ứng dụng và gửi dữ liệu bằng OTLP tới Jaeger v2.
- Đọc trace, span, resource attributes, quan hệ cha con và các liên kết giữa span.
- Giải thích vai trò của receiver, processor, exporter, storage và query trong pipeline.
- Thiết kế sampling và storage phù hợp với môi trường phát triển hoặc production.
- Triển khai các thành phần Jaeger v2 trong Kubernetes và kiểm tra khả năng hoạt động.
- Khoanh vùng nguyên nhân khi span không xuất hiện, trace không đầy đủ hoặc truy vấn chậm.

## Bức tranh kiến trúc cần nắm

Hãy bắt đầu bằng việc hiểu đường đi của một trace. Ứng dụng dùng SDK hoặc instrumentation để tạo span. OTLP truyền span tới receiver. Pipeline chạy các processor theo thứ tự cấu hình rồi chuyển dữ liệu tới storage exporter. Jaeger Query đọc dữ liệu đã lưu và cung cấp API cho UI.

```mermaid
flowchart LR
    A[Ứng dụng và OpenTelemetry SDK] -->|OTLP gRPC hoặc HTTP| B[Jaeger v2 receiver]
    B --> C[Processors]
    C --> D[Storage exporter]
    D --> E[(Trace storage)]
    E --> F[Jaeger Query API]
    F --> G[Jaeger UI]
```

Jaeger v2 dùng mô hình component và pipeline của OpenTelemetry Collector. Các vai trò trên là ranh giới logic; trong môi trường nhỏ chúng có thể cùng chạy trong một tiến trình, còn môi trường lớn có thể tách collector, query và storage thành các workload riêng tùy kiến trúc được chọn. Việc tách tiến trình không làm thay đổi nguyên tắc dữ liệu phải đi qua các chặng trên.

Một số cổng thường gặp trong cấu hình mặc định là OTLP gRPC `4317`, OTLP HTTP `4318` và giao diện truy vấn Jaeger `16686`. Hãy xác nhận cổng thực tế từ cấu hình triển khai, vì chúng có thể đã được đổi hoặc chỉ bind vào một interface nhất định.

## Chặng 0 — Chuẩn bị kiến thức nền

Trước khi chạy Jaeger, hãy hiểu những khái niệm mà bạn sẽ nhìn thấy trong UI và payload:

| Khái niệm | Ý nghĩa khi điều tra |
|---|---|
| Trace | Một lần thực thi hoặc một hành trình xử lý cần được theo dấu |
| Trace ID | Định danh trace, dùng để liên hệ các span thuộc cùng trace |
| Span | Một operation có thời điểm bắt đầu, kết thúc và metadata |
| Span ID | Định danh một span trong trace |
| Parent span ID | Cho biết span nào trực tiếp tạo ra span hiện tại |
| Span link | Liên kết tới context của span khác, kể cả ở trace khác |
| Resource attributes | Mô tả service và môi trường tạo telemetry, ví dụ `service.name` |
| Span attributes | Mô tả operation, ví dụ HTTP method, route hoặc messaging destination |
| Event | Sự kiện có timestamp nằm bên trong vòng đời span |
| Status | Kết quả operation, có thể biểu thị lỗi |

Bạn cũng cần hiểu context propagation. W3C Trace Context truyền trace context qua header HTTP hoặc message metadata để các service có thể nối tiếp cùng một trace. Với hệ thống message broker, phải bảo đảm context được inject vào từng message và extract tại consumer. Baggage có thể truyền metadata xuyên service, nhưng cần kiểm soát kích thước và tránh đưa dữ liệu nhạy cảm vào đó.

**Bài kiểm tra đầu vào:** giải thích được vì sao một HTTP request có thể tạo nhiều span, vì sao `service.name` phải ổn định và vì sao một span không có parent vẫn có thể là root span hợp lệ.

## Chặng 1 — Chạy Jaeger v2 trên máy cá nhân

### Mục tiêu

Tạo một môi trường thử nghiệm có thể khởi động và dừng nhanh, gửi trace từ ứng dụng cục bộ và xem kết quả trong Jaeger UI. Ở bước này, ưu tiên xác nhận luồng OTLP hoạt động trước khi tối ưu cấu hình.

### Chuẩn bị

- Docker hoặc một runtime container tương thích.
- Một ứng dụng nhỏ có OpenTelemetry SDK hoặc instrumentation tự động.
- Bản phân phối Jaeger v2 và cấu hình mẫu đi kèm đúng phiên bản đó.
- Một cổng localhost dành cho OTLP và một cổng dành cho Jaeger UI.

Chọn phiên bản Jaeger v2 cụ thể và ghim version hoặc image digest trong môi trường học. Không dùng tag trôi nổi cho bài thực hành có yêu cầu tái lập, vì cấu hình và component được đóng gói có thể thay đổi theo bản phát hành.

### Khởi chạy và gửi trace đầu tiên

Khởi động Jaeger v2 với cấu hình local phù hợp. Môi trường học có thể dùng memory storage để giảm số thành phần cần cài. Kiểu storage này thường mất dữ liệu khi tiến trình khởi động lại, vì vậy chỉ phù hợp cho thử nghiệm ngắn.

Đặt các biến môi trường OTLP cho ứng dụng nếu SDK hỗ trợ cấu hình qua environment variables:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=local,service.version=0.1.0
```

Với OTLP/HTTP, endpoint chung thường là địa chỉ gốc của receiver; exporter tự thêm đường dẫn signal tương ứng. Nếu cấu hình endpoint riêng cho traces, hãy dùng đúng dạng endpoint mà SDK yêu cầu. Với OTLP/gRPC, dùng endpoint gRPC và protocol tương ứng thay vì gửi HTTP/protobuf tới cổng gRPC.

Tạo một luồng xử lý dễ nhận biết, ví dụ `GET /checkout` gọi `inventory`, sau đó gọi `payment`. Tạo span cho request vào, mỗi lời gọi service và operation truy cập dữ liệu. Gắn `service.name`, version và environment vào resource; gắn route, method và kết quả operation vào span attributes. Chủ động tạo một trường hợp lỗi trong môi trường thử nghiệm để quan sát status và event.

### Xác minh

1. Mở Jaeger UI trên địa chỉ và cổng đã cấu hình.
2. Chọn đúng service `checkout`, đặt khoảng thời gian có chứa lần gọi thử và tìm trace.
3. Mở trace, kiểm tra Trace ID, thời lượng, span cha và các span con.
4. Chọn một span để xem attributes, events, status và resource information.
5. Gọi lại request với trường hợp lỗi và xác nhận span thể hiện lỗi ở đúng operation.
6. Khởi động lại Jaeger để quan sát hành vi của storage local; với memory storage, dữ liệu thử nghiệm thường không được giữ lại.

**Tiêu chí hoàn thành:** có thể tạo lại một trace đã biết, tìm đúng trace trong UI và giải thích được ít nhất một cạnh cha con cùng một span lỗi.

## Chặng 2 — Hiểu và cấu hình pipeline Jaeger v2

Sau khi luồng local hoạt động, chuyển trọng tâm sang pipeline. Một pipeline traces thường gồm:

- **Receiver:** tiếp nhận dữ liệu, ví dụ OTLP qua gRPC hoặc HTTP.
- **Processor:** xử lý dữ liệu trước khi xuất, ví dụ giới hạn bộ nhớ, gom batch, thêm hoặc sửa attributes, lọc và sampling.
- **Exporter:** chuyển span tới storage backend hoặc một đích telemetry khác được hỗ trợ.
- **Extension:** cung cấp dịch vụ bổ trợ như health check hoặc truy vấn storage tùy cấu hình.

Ví dụ dưới đây chỉ thể hiện phần liên kết component trong pipeline; một cấu hình chạy được còn cần khai báo receiver, processor, exporter, storage extension và query extension tương ứng với bản Jaeger v2 đang dùng.

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Thứ tự processor có ý nghĩa. Memory limiter thường được đặt sớm để giảm nguy cơ tiến trình cạn bộ nhớ; batch processor thường gom dữ liệu trước khi export để giảm overhead. Processor làm giàu hoặc chuẩn hóa attributes cần chạy trước bước phụ thuộc vào các attributes đó. Filter đặt sai vị trí có thể loại bỏ span mà bạn vẫn mong đợi sẽ được lưu.

Đọc cấu hình mẫu của đúng phiên bản để xác định tên component, trường cấu hình và storage backend được đóng gói. Không sao chép một file cấu hình từ bản Jaeger cũ hoặc từ một OpenTelemetry Collector distribution khác mà không xác minh component có tồn tại trong binary Jaeger v2 đang chạy.

### Thực hành thay đổi pipeline

1. Bắt đầu với receiver OTLP và storage local.
2. Thêm batch processor, khởi động lại và xác nhận trace vẫn xuất hiện.
3. Thêm memory limiter theo cấu hình được hỗ trợ, quan sát log và metric của collector.
4. Thử một processor thêm resource attribute cho environment hoặc cluster.
5. Thử filter trên một môi trường riêng, gửi hai nhóm span và xác nhận nhóm bị lọc không còn tới storage.
6. Nếu bản phân phối có debug exporter, dùng nó trong môi trường học để quan sát span tại một điểm của pipeline.

Mỗi lần chỉ thay đổi một nhóm cấu hình. Lưu lại cấu hình trước và sau, log khởi động, số trace gửi đi và số trace truy vấn được. Cách này giúp phân biệt lỗi do receiver, processor hay exporter.

**Tiêu chí hoàn thành:** có thể chỉ ra component nào tiếp nhận, biến đổi và lưu span; biết kiểm tra lỗi cấu hình component và xác minh dữ liệu sau mỗi thay đổi.

## Chặng 3 — Đọc trace và phân tích quan hệ service

Khi đã gửi được dữ liệu, hãy học cách đặt câu hỏi từ trace thay vì chỉ quan sát một timeline.

### Đọc một trace có hệ thống

1. Xác định service và operation bắt đầu request.
2. Đọc thứ tự span, quan hệ cha con và thời lượng từng operation.
3. Tìm span có thời lượng lớn hoặc chờ đợi bất thường; xác định đó là thời gian xử lý nội bộ hay thời gian chờ dependency.
4. Kiểm tra status, exception event và attributes để tìm nguyên nhân lỗi.
5. Theo dõi các span đi qua service khác để xác định dependency nào đóng góp nhiều nhất vào latency.
6. Kiểm tra links khi operation có nhiều nguồn nhân quả, chẳng hạn consumer xử lý batch message hoặc một workflow fan-in.

Một span dài không tự động chứng minh service đó có vấn đề. Nó có thể bao gồm thời gian chờ network, queue, lock hoặc dependency. So sánh thời lượng với các span con và ngữ cảnh thực thi trước khi kết luận.

### Chuẩn hóa metadata

`service.name` là thuộc tính nền tảng để nhóm dữ liệu theo service. Đặt tên ổn định, có ý nghĩa và thống nhất giữa các replica. Đưa version, deployment environment, namespace hoặc cluster vào resource attributes phù hợp. Tránh dùng pod ID, request ID hoặc user ID làm `service.name`, vì chúng làm phân mảnh kết quả tìm kiếm.

Attributes của span nên giúp trả lời câu hỏi vận hành. Với HTTP, cân nhắc method, route đã chuẩn hóa, status code và server/client span kind. Với messaging, ghi nhận system, destination và các thuộc tính message phù hợp với semantic conventions. Tránh ghi URL có query chứa token, nội dung request, thông tin cá nhân hoặc dữ liệu bí mật.

### Phân tích quan hệ service

Jaeger cho phép tìm trace theo service, operation, thời gian và các điều kiện metadata mà storage/query hỗ trợ. Dùng trace thực tế để xác định service gọi service nào, dependency nào nằm trên critical path và lỗi bắt đầu ở đâu. Nếu triển khai có thành phần tạo service dependency graph hoặc metrics từ span, hãy dùng chúng để xem xu hướng tổng thể; xác nhận kết luận bằng trace mẫu vì một đồ thị tổng hợp không giải thích toàn bộ từng request.

Đừng dùng trace thay cho metrics. Metrics phù hợp để theo dõi tỷ lệ lỗi, throughput, latency percentile và SLO theo thời gian. Logs bổ sung thông tin sự kiện chi tiết. Traces giải thích đường đi của một operation qua nhiều thành phần. Kết hợp ba loại telemetry bằng trace ID và metadata tương quan đã được chuẩn hóa.

**Bài thực hành:** tạo ba service `frontend`, `catalog` và `inventory`. Gửi một request thành công, một request chậm và một request lỗi. Tìm trace tương ứng, chỉ ra service gây lỗi và dependency chiếm phần lớn thời gian. Ghi lại bằng chứng từ span attributes, status và timeline.

## Chặng 4 — Thiết kế sampling và storage

### Sampling

Nếu mọi span đều được giữ lại, lưu lượng lớn có thể làm tăng chi phí mạng, CPU, bộ nhớ và storage. Sampling kiểm soát tỷ lệ dữ liệu được ghi nhận, nhưng phải giữ đủ mẫu để điều tra lỗi và đánh giá độ tin cậy.

| Cách tiếp cận | Thời điểm quyết định | Điểm mạnh | Giới hạn cần hiểu |
|---|---|---|---|
| Head sampling ở SDK | Khi span hoặc trace bắt đầu | Giảm dữ liệu ngay từ nguồn, đơn giản và tiết kiệm tài nguyên phía sau | Chưa biết kết quả cuối của request khi quyết định |
| Parent-based sampling | Dựa trên quyết định của parent, kết hợp sampler cho root | Giữ tính nhất quán tốt hơn giữa các service cùng trace | Cần propagation đúng và cấu hình sampler thống nhất |
| Tail sampling tại Collector | Sau khi Collector quan sát các span của trace | Có thể ưu tiên trace lỗi, trace chậm hoặc điều kiện đã biết sau xử lý | Tốn bộ nhớ, tạo độ trễ và cần định tuyến span cùng Trace ID về cùng nơi ra quyết định |

Trong môi trường local, có thể bắt đầu bằng sampling 100% để dễ học và xác minh. Khi chuyển sang production, chọn tỷ lệ dựa trên lưu lượng, ngân sách và mục tiêu điều tra. Parent-based sampler kết hợp tỷ lệ cho root là một lựa chọn phổ biến để các service giữ quyết định nhất quán. Nếu cần tail sampling, kiểm tra processor có trong bản phân phối, giới hạn bộ nhớ, thời gian chờ quyết định và cơ chế phân phối trace theo Trace ID.

Span link nối các trace không có nghĩa tail sampler sẽ tự động giữ hoặc loại bỏ mọi trace được liên kết như một nhóm. Nếu yêu cầu điều tra phụ thuộc vào nhiều trace liên quan, hãy thiết kế chính sách rõ ràng và kiểm tra hành vi bằng dữ liệu thử nghiệm.

### Storage

Memory storage hữu ích cho local development nhưng không bền vững qua restart và không phù hợp làm nơi lưu trữ production. Khi chọn backend lưu trữ, đánh giá:

- Khả năng ghi và truy vấn ở lưu lượng đỉnh.
- Độ bền dữ liệu, replication, backup và quy trình phục hồi.
- Retention, chính sách xóa và chi phí theo dung lượng.
- Độ trễ truy vấn theo khoảng thời gian và bộ lọc thường dùng.
- Khả năng mở rộng, nâng cấp và tương thích với phiên bản Jaeger v2.
- Bảo mật kết nối, xác thực, phân quyền và quản lý secret.

Jaeger v2 sử dụng storage component được cấu hình trong pipeline. Hãy xác minh backend và extension có trong bản phân phối đang triển khai, sau đó chạy thử tải ghi và truy vấn trên dữ liệu gần với thực tế. Không giả định rằng một backend có trong một Collector distribution khác cũng được đóng gói trong Jaeger binary.

**Tiêu chí hoàn thành:** giải thích được trade-off giữa head và tail sampling, chọn được chính sách lưu trữ theo yêu cầu và chứng minh dữ liệu vẫn truy vấn được sau khi workload được khởi động lại.

## Chặng 5 — Đưa Jaeger v2 lên Kubernetes

### Phác thảo kiến trúc

Trong Kubernetes, ứng dụng thường gửi OTLP tới một OpenTelemetry Collector agent hoặc gateway, rồi gateway chuyển dữ liệu tới Jaeger v2. Có thể cấu hình ứng dụng gửi trực tiếp tới Jaeger nếu quy mô và yêu cầu vận hành cho phép. Storage nên được chọn theo yêu cầu độ bền và tải truy vấn; không coi filesystem tạm của container là nơi lưu trace lâu dài.

```mermaid
flowchart TB
    subgraph Cluster[Kubernetes cluster]
      A[Workload ứng dụng] -->|OTLP| B[Collector agent hoặc gateway]
      B -->|OTLP| C[Jaeger v2 ingest pipeline]
      C --> D[Storage exporter]
      E[Jaeger Query và UI] --> F[(Storage backend)]
      D --> F
    end
    U[Người vận hành] -->|Truy vấn qua ingress nội bộ hoặc port-forward| E
```

Sơ đồ là một phương án triển khai logic. Số deployment, service và replica phụ thuộc lưu lượng, cách phân chia component của bản Jaeger v2 và backend storage đã chọn. Đọc cấu hình mẫu và hướng dẫn triển khai đúng phiên bản trước khi chuyển thành manifest hoặc Helm values.

### Các bước triển khai

1. Tạo namespace riêng cho telemetry và cấp service account với quyền tối thiểu.
2. Cấu hình Jaeger v2 bằng ConfigMap hoặc cơ chế quản lý cấu hình phù hợp; giữ mật khẩu, token và chứng thư trong Secret hoặc secret manager.
3. Tạo Service nội bộ cho OTLP receiver và Query API. Chỉ mở các cổng thực sự cần thiết.
4. Cấu hình ứng dụng hoặc Collector gateway trỏ tới DNS Service ổn định trong cluster.
5. Kết nối storage backend bền vững; kiểm tra TLS, xác thực, network policy và quyền truy cập.
6. Thiết lập readiness/liveness probe theo endpoint mà phiên bản triển khai hỗ trợ. Dùng resource requests/limits và kiểm tra hành vi khi đạt giới hạn bộ nhớ.
7. Cấu hình replica, disruption budget và autoscaling theo tải thực tế. Với pipeline có trạng thái hoặc tail sampling, kiểm tra yêu cầu affinity và phân phối trace trước khi tăng replica.
8. Đưa UI sau cơ chế truy cập nội bộ hoặc xác thực phù hợp. Không công khai query endpoint ra Internet nếu chưa có kiểm soát truy cập.
9. Chạy kiểm thử smoke test từ một pod ứng dụng, sau đó xác minh trace trong UI.

### Những điều phải xác nhận trước khi production

- Các service gửi tới đúng OTLP endpoint, protocol và TLS mode.
- Service discovery, DNS, NetworkPolicy và firewall cho phép lưu lượng cần thiết.
- Jaeger collector có đủ CPU, memory và khả năng export theo tải đỉnh.
- Storage có dung lượng, replication, backup, retention và cảnh báo.
- Query API có kiểm soát truy cập và giới hạn tài nguyên truy vấn.
- Cấu hình sampling giữ lại đủ trace lỗi và trace quan trọng theo mục tiêu vận hành.
- Thay đổi cấu hình có thể rollback; nâng cấp version đã được thử trên môi trường staging.

**Tiêu chí hoàn thành:** ứng dụng trong cluster gửi trace qua OTLP, người vận hành tìm được trace trong Jaeger, storage giữ dữ liệu qua vòng đời pod và các kiểm soát truy cập hoạt động đúng.

## Chặng 6 — Vận hành và chẩn đoán mất dữ liệu

Khi trace không xuất hiện, hãy lần theo từng chặng của đường dữ liệu. Tránh bắt đầu bằng việc sửa UI hoặc tăng sampling nếu chưa biết dữ liệu mất ở đâu.

| Chặng | Triệu chứng | Kiểm tra ưu tiên |
|---|---|---|
| Instrumentation | Không có span hoặc thiếu service | SDK được khởi tạo chưa, sampler có loại span không, `service.name` có đúng không |
| SDK exporter | Span có trong process nhưng không được gửi | Endpoint, protocol, TLS, timeout, retry, batch queue và flush khi shutdown |
| Network | Export timeout hoặc connection refused | DNS, Service, port, NetworkPolicy, firewall và certificate |
| Receiver | Collector không nhận dữ liệu | Receiver có bind đúng interface, protocol và port không; xem log và metric receiver |
| Processor | Một số span biến mất | Filter, sampling, memory limiter, transform và dropped data counter |
| Exporter | Pipeline nhận span nhưng không ghi được | Backend endpoint, credential, retry queue, timeout và lỗi export |
| Storage | Ghi có vẻ thành công nhưng không tìm thấy trace | Index hoặc tenant, retention, write failure, clock và điều kiện truy vấn |
| Query/UI | Trace có trong storage nhưng kết quả tìm kiếm trống hoặc chậm | Khoảng thời gian, service filter, quyền truy cập, query latency và tình trạng backend |

### Quy trình điều tra có thể lặp lại

1. Ghi lại thời điểm request, service, environment và Trace ID nếu ứng dụng có log ID đó.
2. Kiểm tra SDK exporter log và metric để xác định span đã được tạo và gửi hay chưa.
3. Kiểm tra metric receiver của Collector/Jaeger, số span nhận vào và lỗi decode hoặc protocol.
4. Kiểm tra processor có dropped spans, sampling hoặc giới hạn bộ nhớ làm giảm dữ liệu không.
5. Kiểm tra exporter queue, retry, timeout và lỗi ghi storage.
6. Truy vấn trực tiếp theo Trace ID hoặc service/time range phù hợp; xác nhận backend có dữ liệu.
7. Nếu dữ liệu tồn tại nhưng UI không hiển thị, kiểm tra Query API, quyền truy cập và bộ lọc.
8. Sau khi sửa, gửi một trace kiểm thử có định danh rõ ràng và xác minh lại toàn bộ đường đi.

### Metric và tín hiệu vận hành cần theo dõi

Theo dõi CPU, memory, restart và saturation của collector; số span nhận, số span export, lỗi export, retry, queue size, dropped data và độ trễ pipeline. Theo dõi storage write latency, query latency, dung lượng, lỗi backend và tuổi dữ liệu. Tên metric cụ thể phụ thuộc phiên bản và component, vì vậy hãy kiểm tra telemetry endpoint và tài liệu của bản đang chạy thay vì giả định mọi metric đều có cùng tên.

Thiết lập cảnh báo dựa trên xu hướng và ngưỡng có ý nghĩa với tải thực tế. Ví dụ: queue liên tục tăng, export failure kéo dài, dropped spans khác không, storage gần đầy hoặc query latency vượt mục tiêu. Một cảnh báo CPU đơn lẻ thường không đủ để kết luận trace bị mất; cần đối chiếu với các tín hiệu ở những chặng kế tiếp.

### Bài tập sự cố

Trong staging, tạo một trace kiểm thử định kỳ có service và operation dễ nhận diện. Sau đó lần lượt mô phỏng các tình huống an toàn: cấu hình sai endpoint, chặn kết nối OTLP, thêm filter loại một nhóm span và làm backend storage tạm thời không khả dụng. Với mỗi tình huống, ghi nhận:

- Chặng đầu tiên phát hiện lỗi.
- Log và metric xác nhận lỗi.
- Dữ liệu bị mất, bị trễ hay chỉ không truy vấn được.
- Hành động khôi phục và cách xác minh dữ liệu mới đã đi qua thành công.

Không dùng thao tác phá hủy storage hoặc xóa dữ liệu production để mô phỏng. Các thử nghiệm fault injection cần giới hạn trong môi trường có thể phục hồi.

## Dự án tổng kết — Từ máy cá nhân tới cluster

Hãy xây dựng một hệ thống nhỏ gồm ba service và hoàn thành các mốc sau:

| Mốc | Việc cần làm | Bằng chứng bàn giao |
|---|---|---|
| 1. Local | Khởi chạy Jaeger v2, instrument ba service và gửi OTLP | Trace thành công hiển thị đủ các service |
| 2. Phân tích | Tạo request chậm và request lỗi, đọc timeline và metadata | Ghi chú chỉ rõ span và dependency gây ra vấn đề |
| 3. Pipeline | Thêm processor và xác minh ảnh hưởng từng bước | Cấu hình có kiểm soát cùng log/metric kiểm thử |
| 4. Sampling | So sánh 100% sampling với chính sách tiết kiệm dữ liệu | Kết quả về tỷ lệ trace giữ lại và khả năng tìm lỗi |
| 5. Storage | Chuyển sang backend bền vững được Jaeger v2 hỗ trợ | Trace còn truy vấn được sau khi workload restart |
| 6. Kubernetes | Triển khai receiver, query và kết nối storage trong cluster | Smoke test từ pod ứng dụng và kết quả trong UI |
| 7. Vận hành | Mô phỏng một lỗi ingest và lần theo pipeline | Runbook có triệu chứng, bằng chứng, khắc phục và xác minh |

Chỉ coi dự án hoàn thành khi người khác có thể tái lập triển khai từ cấu hình đã lưu, gửi một trace kiểm thử và dùng runbook để xác định chặng gây lỗi. Ghi lại phiên bản Jaeger, phiên bản SDK, cấu hình pipeline, backend storage, chính sách sampling và các giả định tải để kết quả có thể lặp lại.

## Lịch học gợi ý

Với người đã biết cơ bản về HTTP và container, có thể chia lộ trình thành sáu buổi. Điều chỉnh thời lượng theo kinh nghiệm và độ phức tạp của ứng dụng.

| Buổi | Trọng tâm | Kết quả |
|---|---|---|
| 1 | Khái niệm trace/span và chạy local | Tìm được trace đầu tiên |
| 2 | Instrumentation, propagation và đọc trace | Phân tích được request qua nhiều service |
| 3 | Jaeger v2 pipeline và processors | Giải thích được đường ingest |
| 4 | Sampling, storage và truy vấn | Chọn được chính sách phù hợp với tải thử nghiệm |
| 5 | Kubernetes và bảo mật | Triển khai được môi trường staging |
| 6 | Metrics, sự cố và runbook | Chẩn đoán được một lỗi ingest có kiểm soát |

## Nguyên tắc khi chuyển sang production

- Ghim phiên bản Jaeger, SDK và cấu hình; thử nâng cấp trước trên staging.
- Chuẩn hóa `service.name`, resource attributes và propagation giữa các service.
- Giữ sampling nhất quán theo trace và kiểm tra hành vi tail sampling khi scale collector.
- Dùng storage bền vững với retention, backup và cảnh báo dung lượng rõ ràng.
- Bảo vệ OTLP và Query API bằng TLS, xác thực, phân quyền và network policy phù hợp.
- Theo dõi số span nhận, export, dropped, queue, lỗi backend và độ trễ truy vấn.
- Không đưa secret, token hoặc dữ liệu cá nhân vào span attributes, events hay baggage.
- Có trace kiểm thử và runbook để xác minh toàn bộ đường dữ liệu sau mỗi thay đổi.

## Tài liệu tham khảo

- [Jaeger v2 Documentation](https://www.jaegertracing.io/docs/2.23/) — tổng quan kiến trúc, cấu hình, triển khai và vận hành Jaeger v2.
- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — các thành phần collector, query và storage.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu hình component và pipeline theo bản phát hành.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/) — instrumentation, SDK, context propagation và OTLP.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/) — receiver, processor, exporter, extension và pipeline.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/) — trace, span, context, links và sampling API.
