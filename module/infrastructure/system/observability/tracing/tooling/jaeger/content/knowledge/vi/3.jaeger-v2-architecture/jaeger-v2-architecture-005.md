# Chế độ all-in-one và trường hợp sử dụng phù hợp

Jaeger v2 có thể chạy dưới dạng một tiến trình all-in-one để tiếp nhận trace, ghi dữ liệu vào storage và phục vụ truy vấn qua Jaeger UI. Đây là cách triển khai gọn để bắt đầu với OpenTelemetry/OTLP, kiểm thử instrumentation, trình diễn trace phân tán hoặc chạy một môi trường quan sát nhỏ. Khi hiểu rõ các thành phần được gộp, đặc tính storage và giới hạn mở rộng, nhóm vận hành có thể chọn đúng thời điểm chuyển sang kiến trúc collector/query tách biệt.

Trong Jaeger v2, all-in-one là một **vai trò triển khai** của cùng binary Jaeger, không phải một sản phẩm hay một protocol riêng. Binary Jaeger được xây dựng trên framework OpenTelemetry Collector và có thể chạy với các vai trò khác nhau bằng cấu hình. Vai trò all-in-one kết hợp collector và query trong cùng một process. [Kiến trúc Jaeger v2](https://www.jaegertracing.io/docs/2.23/architecture/).

## 1. All-in-one gồm những thành phần nào?

Trong một triển khai all-in-one thông thường, cùng một process đảm nhiệm hai nhóm chức năng:

- **Collector:** nhận span từ ứng dụng qua OTLP hoặc receiver được cấu hình, chạy các processor trong traces pipeline và ghi span vào storage.
- **Query:** đọc trace từ storage, cung cấp query API và giao diện Jaeger UI để tìm kiếm, xem timeline, quan hệ cha-con và lỗi.

Storage là nơi lưu dữ liệu mà hai nhóm chức năng cùng sử dụng. Cấu hình all-in-one mặc định của Jaeger v2 dùng storage trong bộ nhớ. Vì vậy, một container có thể cung cấp cả endpoint tiếp nhận trace lẫn UI để xem trace mà không cần triển khai riêng collector, query service hoặc database bên ngoài. [Jaeger v2 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/).

~~~mermaid
flowchart TB
    A["Ứng dụng đã instrument bằng OpenTelemetry"] -->|"OTLP gRPC :4317 hoặc HTTP :4318"| B
    subgraph B["Một process Jaeger v2 — all-in-one"]
        C["OTLP receiver"]
        D["Processor pipeline"]
        E["Jaeger storage exporter"]
        F[("Storage backend")]
        G["Jaeger Query API"]
        H["Jaeger UI"]
        C --> D --> E --> F
        F --> G --> H
    end
    U["Người vận hành"] -->|"HTTP :16686"| H
~~~

Luồng dữ liệu cơ bản:

1. Ứng dụng tạo span bằng OpenTelemetry SDK và gửi span tới endpoint OTLP.
2. OTLP receiver trong Jaeger tiếp nhận dữ liệu.
3. Processor thực hiện các bước đã cấu hình, chẳng hạn gom batch, giới hạn bộ nhớ hoặc làm giàu thuộc tính.
4. Jaeger storage exporter ghi span vào backend được khai báo.
5. Query service đọc trace từ cùng backend và trả kết quả cho UI hoặc query API.

All-in-one **không có nghĩa mọi chức năng của hệ thống quan sát đều nằm trong Jaeger**. Ứng dụng vẫn cần instrumentation để tạo span. Jaeger đảm nhiệm backend truy vết; nếu cần thu thập log, metric, làm giàu telemetry ở node hoặc xử lý dữ liệu chung cho nhiều loại tín hiệu, có thể đặt OpenTelemetry Collector riêng trước Jaeger. Jaeger v2 vốn đã là một bản phân phối dựa trên OpenTelemetry Collector, nên Collector bổ sung chỉ cần thiết khi kiến trúc thu thập yêu cầu nó. [Kiến trúc Jaeger v2](https://www.jaegertracing.io/docs/2.23/architecture/).

## 2. Chạy all-in-one để phát triển và kiểm thử

Cách nhanh nhất là chạy image Jaeger v2 chính thức:

~~~bash
docker run --rm --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

Sau khi container khởi động:

- Mở **http://localhost:16686** để truy cập Jaeger UI.
- Gửi OTLP/gRPC tới **localhost:4317**.
- Gửi OTLP/HTTP tới **localhost:4318**.

Ví dụ cấu hình endpoint cho ứng dụng dùng OpenTelemetry SDK hỗ trợ biến môi trường:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
~~~

Nếu SDK chạy trong container khác trên cùng Docker network, hãy dùng tên service/container có thể phân giải trên network đó thay cho **localhost**. Bên trong container ứng dụng, **localhost** trỏ về chính container ứng dụng.

Ứng dụng phải được instrument trước khi gửi trace. Chỉ khởi chạy Jaeger không tự động tạo span cho request. Khi SDK export qua OTLP, Jaeger có thể nhận và hiển thị trace nếu endpoint, protocol, sampling và pipeline đều phù hợp. Tài liệu Getting Started của Jaeger v2 cung cấp lệnh chạy container và các cổng thường dùng cho ví dụ này. [Jaeger v2 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/).

### 2.1. Các cổng thường gặp

| Cổng | Giao thức | Mục đích |
|---|---|---|
| 4317 | OTLP/gRPC | Ứng dụng gửi trace bằng gRPC |
| 4318 | OTLP/HTTP | Ứng dụng gửi trace bằng HTTP/protobuf |
| 16686 | HTTP | Jaeger UI và query API HTTP |

Chỉ công bố những cổng thực sự cần dùng. Trong môi trường phát triển, có thể bind cổng trên máy local. Trong cluster, nên dùng Service nội bộ cho OTLP và chỉ mở UI qua đường truy cập quản trị có kiểm soát.

## 3. Storage quyết định khả năng giữ dữ liệu

All-in-one có thể dùng storage trong bộ nhớ, Badger hoặc backend bên ngoài tùy bản phân phối và cấu hình. Lựa chọn storage ảnh hưởng trực tiếp đến độ bền dữ liệu, giới hạn dung lượng và khả năng chạy nhiều replica.

### 3.1. In-memory storage

In-memory storage giữ trace trong RAM của process Jaeger. Đây là cấu hình mặc định của all-in-one khi chạy theo hướng dẫn khởi động nhanh.

Ưu điểm:

- Không cần cài database hoặc dịch vụ lưu trữ riêng.
- Khởi động nhanh, ít thành phần phải cấu hình.
- Phù hợp với demo, bài thực hành, kiểm thử tích hợp và môi trường CI có vòng đời ngắn.

Giới hạn:

- Trace mất khi process dừng, container bị xóa hoặc pod được tạo lại.
- Dữ liệu chỉ tồn tại trong bộ nhớ của instance đang nhận span.
- Dung lượng RAM tăng theo số trace, kích thước span và lưu lượng.
- Khi giới hạn số trace được cấu hình, lượng thời gian lịch sử thực tế còn truy vấn được phụ thuộc vào tốc độ trace đi vào.

Có thể đặt giới hạn số trace trong cấu hình storage:

~~~yaml
jaeger_storage:
  backends:
    dev_store:
      memory:
        max_traces: 100000
~~~

**max_traces** giới hạn số trace được giữ trong memory backend; đây không phải cam kết về thời gian lưu theo giờ hoặc ngày. Với lưu lượng cao, cửa sổ dữ liệu truy vấn được có thể ngắn hơn nhiều so với môi trường ít request. Memory backend được thiết kế để bắt đầu nhanh và dữ liệu sẽ mất khi process kết thúc, do đó không phù hợp với yêu cầu lưu trace bền vững trong production. [Memory storage](https://www.jaegertracing.io/docs/2.23/storage/memory/).

### 3.2. Badger storage

Badger là lựa chọn lưu trữ nhúng dùng file cục bộ, phù hợp khi cần giữ dữ liệu qua lần khởi động lại mà chưa muốn vận hành một cụm storage bên ngoài. Trong Jaeger v2, all-in-one dùng Badger có thể phục vụ khối lượng dữ liệu vừa phải.

Cần tính đến các giới hạn:

- Dữ liệu gắn với một instance và filesystem cục bộ.
- Cần quản lý đường dẫn dữ liệu, quyền truy cập, dung lượng đĩa, backup và phục hồi.
- Không thể dùng nhiều replica độc lập để chia tải và cùng truy vấn một kho Badger cục bộ.
- Hỏng node hoặc mất persistent volume có thể làm mất dữ liệu nếu chưa có bản sao lưu.

Kiến trúc Jaeger v2 nêu rõ all-in-one với Badger có thể dùng cho production ở quy mô dữ liệu vừa phải, nhưng bị giới hạn ở một instance và không mở rộng ngang được. Cần đánh giá dung lượng, tính sẵn sàng và quy trình backup trước khi chọn phương án này. [Kiến trúc Jaeger v2](https://www.jaegertracing.io/docs/2.23/architecture/).

### 3.3. External storage

All-in-one cũng có thể dùng backend lưu trữ bên ngoài được Jaeger v2 hỗ trợ. Khi đó collector và query trong process cùng tham chiếu một backend dùng chung. Cách này giúp trace tồn tại độc lập với vòng đời của process và cho phép chạy nhiều instance all-in-one nếu backend hỗ trợ truy cập đồng thời.

Tuy nhiên, gộp collector và query vẫn có các đánh đổi:

- Mỗi replica chạy đồng thời đường ghi và đường đọc.
- Khó phân bổ tài nguyên riêng cho ingest và query.
- Chính sách mạng, xác thực và quyền truy cập của hai luồng khó tách riêng.
- Một đợt nâng cấp hoặc sự cố process tác động đồng thời tới tiếp nhận và truy vấn trên replica đó.

Nếu cần nhiều replica và backend bên ngoài, all-in-one có thể là lựa chọn hợp lệ ở quy mô phù hợp. Khi cần điều khiển tải ghi/đọc độc lập hoặc áp dụng chính sách bảo mật riêng, nên tách collector và query. [Kiến trúc Jaeger v2](https://www.jaegertracing.io/docs/2.23/architecture/).

## 4. Cấu hình Jaeger v2 và pipeline all-in-one

Jaeger v2 dùng YAML theo định dạng cấu hình của OpenTelemetry Collector. Cấu hình mô tả receiver, processor, exporter, connector và extension. Trong đó:

- **jaeger_storage** khai báo backend trace và chia sẻ cấu hình storage cho các thành phần Jaeger.
- **jaeger_storage_exporter** ghi span vào backend đã khai báo.
- **jaeger_query** mở query API và giao diện Jaeger UI.
- **receivers.otlp** tiếp nhận trace từ OpenTelemetry SDK.
- **processors** định nghĩa các bước xử lý trong pipeline.

Một cấu hình storage trong bộ nhớ có thể khai báo backend tên **dev_store**:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      dev_store:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: dev_store
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  jaeger_storage_exporter:
    trace_storage: dev_store

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Đây là cấu hình minh họa cho pipeline trace tối thiểu với memory backend. Khi sử dụng cấu hình thực tế, cần xác nhận các component có trong bản phân phối Jaeger đang chạy và kiểm tra schema cấu hình theo phiên bản. Jaeger Query tham chiếu backend bằng tên **dev_store**; exporter cũng ghi vào chính backend đó. Vì vậy, dữ liệu collector ghi ra là dữ liệu query đọc được.

Nếu muốn dùng cấu hình all-in-one tích hợp sẵn trong binary, có thể chạy image mặc định như ví dụ ở phần trước. Nếu cần thay đổi một vài giá trị mà chưa muốn tạo file YAML riêng, Jaeger v2 hỗ trợ override bằng cờ **--set**. Ví dụ:

~~~bash
jaeger --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317
~~~

Khi cần chuyển sang role khác hoặc khai báo pipeline/storage riêng, cung cấp file cấu hình qua **--config**. Jaeger v2 không đọc các biến môi trường cấu hình theo cách Jaeger v1 từng hỗ trợ; file YAML có thể tham chiếu biến môi trường bằng cú pháp cấu hình của Collector. Các biến **OTEL_*** điều khiển OpenTelemetry SDK vẫn có thể được SDK sử dụng để gửi trace tới Jaeger. [Cấu hình Jaeger v2](https://www.jaegertracing.io/docs/2.23/deployment/configuration/).

## 5. Triển khai all-in-one trên Kubernetes

Với môi trường học tập hoặc demo trong cluster, có thể chạy một Deployment và một Service. Ví dụ sau dùng memory storage mặc định, một replica và image được ghim phiên bản để dễ tái lập.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
  namespace: observability
spec:
  replicas: 1
  selector:
    matchLabels:
      app: jaeger
  template:
    metadata:
      labels:
        app: jaeger
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
            - name: ui
              containerPort: 16686
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

Các giá trị tài nguyên trong ví dụ chỉ để minh họa cú pháp; cần đo lưu lượng và mức tiêu thụ thực tế để chọn request/limit phù hợp. Một trace có nhiều span hoặc nhiều thuộc tính có thể tiêu tốn bộ nhớ lớn hơn nhiều so với trace đơn giản.

Tạo Service nội bộ để ứng dụng trong cluster gửi OTLP và người vận hành truy cập UI:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
    - name: ui
      port: 16686
      targetPort: ui
~~~

Ứng dụng trong namespace khác có thể gửi trace tới DNS dạng **jaeger.observability.svc.cluster.local:4317** hoặc dùng endpoint HTTP tương ứng trên cổng 4318. Có thể dùng Ingress hoặc reverse proxy để truy cập UI, nhưng cần giới hạn quyền truy cập theo mô hình bảo mật của cluster.

### 5.1. Những điều cần lưu ý khi chạy trong Kubernetes

- Với memory storage, pod bị restart hoặc reschedule sẽ làm mất trace đã lưu trong RAM. PVC không làm memory backend trở nên bền vững.
- Không tăng **replicas** cho memory all-in-one để mong các replica chia sẻ cùng trace. Mỗi process có kho RAM riêng; query có thể đến replica không nhận span và không tìm thấy trace.
- Nếu cần dữ liệu tồn tại qua lần khởi động lại, hãy chọn storage có độ bền phù hợp và cấu hình volume hoặc backend ngoài theo đúng loại storage.
- Nếu dùng Badger trên volume, duy trì một instance có quyền sở hữu dữ liệu rõ ràng; không mount cùng một thư mục Badger cho nhiều replica để ghi đồng thời.
- Chỉ mở cổng OTLP cho workload cần gửi trace; chỉ mở UI cho nhóm vận hành.
- Theo dõi CPU, memory, dung lượng storage, lỗi export, queue và số span bị từ chối để phát hiện quá tải.

Tài liệu Jaeger v2 hướng dẫn triển khai Kubernetes bằng OpenTelemetry Operator hoặc Helm chart dành cho Jaeger v2. Các manifest ở trên giúp hiểu mô hình một Deployment/Service đơn giản; với môi trường dùng chung, nên cân nhắc phương thức quản lý và nâng cấp phù hợp của cluster. [Triển khai Jaeger v2 trên Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/).

## 6. Khi nào nên chọn all-in-one?

All-in-one phù hợp khi ưu tiên tốc độ triển khai, ít thành phần và quy mô trace nằm trong khả năng của một process.

| Tình huống | Mức độ phù hợp | Lý do |
|---|---|---|
| Lập trình viên chạy Jaeger trên laptop | Rất phù hợp | Chỉ cần một container để gửi và xem trace |
| Demo hoặc workshop về distributed tracing | Rất phù hợp | Dễ khởi tạo, xóa và chạy lại môi trường |
| Kiểm thử tích hợp trong CI | Rất phù hợp | Có thể chạy tạm thời và truy vấn trace trước khi kết thúc job |
| Môi trường QA nhỏ, dữ liệu có thể tái tạo | Phù hợp | Vận hành đơn giản; cần chấp nhận mất dữ liệu khi restart nếu dùng memory |
| Hệ thống nội bộ ít lưu lượng, cần lưu dữ liệu qua restart | Có điều kiện | Có thể cân nhắc Badger hoặc external storage, đồng thời đánh giá giới hạn instance |
| Production cần HA, lưu giữ dài hạn và tải lớn | Thường không phù hợp với memory all-in-one | Cần storage bền vững, khả năng mở rộng và phục hồi rõ ràng |
| Production cần scale ingest và query độc lập | Không phù hợp về mặt vận hành | Tách collector/query giúp scale và áp dụng chính sách riêng |

### 6.1. All-in-one trong phát triển và CI

Trong phát triển, kỹ sư có thể chạy một container Jaeger cục bộ rồi cấu hình ứng dụng export OTLP tới container. Khi cần kiểm tra trace, mở UI và xác nhận:

- Service xuất hiện với tên mong muốn.
- Span server/client có quan hệ cha-con.
- Các lời gọi tới database hoặc service phụ thuộc có span tương ứng.
- Attribute và status có đủ thông tin để phân tích lỗi.
- Trace được hiển thị trong khoảng thời gian kiểm thử.

Trong CI, nên khởi chạy Jaeger như một dependency của test job, chờ endpoint sẵn sàng, chạy workload, truy vấn trace cần xác minh rồi mới dừng container. Vì memory storage mất dữ liệu khi process kết thúc, không thể dựa vào container đã dừng để xem lại trace sau job.

### 6.2. All-in-one cho môi trường nhỏ

Một hệ thống nội bộ có lưu lượng thấp có thể dùng all-in-one với backend bền vững nếu bản phân phối hỗ trợ backend đó và đội vận hành chấp nhận giới hạn của mô hình một process. Cần có quy trình giám sát, backup, phục hồi, cập nhật phiên bản và kiểm soát truy cập.

Nếu dùng Badger, mô hình này bị giới hạn ở một instance. Nếu dùng external storage dùng chung, có thể chạy nhiều all-in-one replica, nhưng collector và query vẫn mở rộng cùng nhau. Quyết định cần dựa trên tải ghi, tải truy vấn, yêu cầu sẵn sàng và chính sách bảo mật.

## 7. Khi nào nên tách collector và query?

Trong mô hình tách vai trò, collector nhận trace và ghi storage; query phục vụ UI/API từ cùng backend. Các nhóm có thể mở rộng từng phần theo nhu cầu:

~~~mermaid
flowchart LR
    A["Ứng dụng"] --> B["Collector replica 1..N"]
    B --> C[("Storage dùng chung")]
    C --> D["Query replica 1..N"]
    D --> E["Jaeger UI / Query API"]
    F["Người vận hành"] --> E
~~~

Tách vai trò phù hợp khi:

- Lưu lượng ingest tăng nhanh nhưng lượng truy vấn không tăng tương ứng, hoặc ngược lại.
- Query nặng ảnh hưởng tới tài nguyên tiếp nhận span.
- Cần chính sách mạng, xác thực hoặc quyền truy cập khác nhau cho đường ghi và đường đọc.
- Cần triển khai nhiều collector để tiếp nhận lưu lượng, trong khi số query replica được điều chỉnh theo số người dùng.
- Cần tổ chức lưu trữ bền vững và vận hành HA.

Collector và query đều có thể chạy nhiều instance khi dùng external storage phù hợp. Tách chúng giúp scale hai hướng độc lập. Với all-in-one dùng backend bên ngoài, việc scale ngang cũng có thể thực hiện, nhưng mỗi replica vẫn chạy cả collector lẫn query. [Kiến trúc Jaeger v2](https://www.jaegertracing.io/docs/2.23/architecture/).

### 7.1. Dùng Kafka khi cần lớp đệm bền vững

Ở kiến trúc ghi trực tiếp, collector gửi span tới storage. Collector có thể dùng queue trong bộ nhớ để làm phẳng các đợt tăng tải ngắn, nhưng nếu lưu lượng tăng kéo dài và storage không theo kịp, dữ liệu có thể bị rơi.

Khi cần tách thời điểm tiếp nhận khỏi thời điểm ghi storage, có thể đặt Kafka giữa collector và ingester:

1. Collector nhận OTLP từ ứng dụng và ghi span vào Kafka.
2. Kafka giữ dữ liệu trong thời gian cấu hình, tạo lớp đệm bền vững giữa hai nhóm dịch vụ.
3. Ingester đọc span từ Kafka và ghi vào storage.
4. Có thể tăng số ingester để tăng khả năng xử lý dữ liệu, tùy partition và năng lực backend.

Mô hình này thêm thành phần cần vận hành như Kafka, topic, partition, retention, consumer lag và giám sát lỗi. Nó hữu ích khi yêu cầu chống mất dữ liệu trong các đợt tải hoặc tách ingestion khỏi storage trở nên quan trọng hơn sự đơn giản của all-in-one. [Kiến trúc Jaeger v2 — Direct storage và Kafka](https://www.jaegertracing.io/docs/2.23/architecture/).

## 8. Giới hạn vận hành và cách xử lý sự cố

All-in-one giảm số thành phần nhưng cũng gom nhiều trách nhiệm vào một process. Khi điều tra sự cố, cần xem xét cả đường nhận trace lẫn đường truy vấn.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| UI mở được nhưng không thấy trace | Ứng dụng chưa instrument, endpoint OTLP sai, sampler loại span hoặc pipeline chưa ghi storage | Kiểm tra SDK exporter, protocol/cổng, receiver, processor và exporter |
| Trace biến mất sau khi restart | Đang dùng memory storage | Chọn backend bền vững nếu cần giữ dữ liệu qua restart |
| Một số truy vấn không tìm thấy trace khi có nhiều replica | Mỗi replica dùng memory storage riêng | Dùng storage dùng chung hoặc chạy một replica |
| Container bị OOMKilled | Memory storage tăng theo tải, giới hạn trace quá cao hoặc span quá lớn | Kiểm tra memory usage, đặt **max_traces**, giảm dữ liệu không cần thiết và điều chỉnh giới hạn tài nguyên |
| Ingest chậm hoặc span bị rơi | Storage không theo kịp lưu lượng hoặc queue bị đầy | Theo dõi lỗi exporter, queue, latency ghi storage và cân nhắc Kafka |
| UI phản hồi chậm khi tải trace cao | Query tranh chấp CPU/memory với ingest trong cùng process | Tách collector/query hoặc bổ sung tài nguyên và đo lại |
| Chỉ có trace từ một phần service | Context propagation hoặc cấu hình exporter giữa các service không đồng nhất | Kiểm tra OTLP endpoint, propagator, sampling và lỗi gửi span |

Một số nguyên tắc xử lý:

- Xác nhận ứng dụng thực sự tạo span trước khi điều tra storage.
- Kiểm tra receiver OTLP có đúng protocol và endpoint mà SDK sử dụng.
- Kiểm tra traces pipeline có nối receiver, processor và exporter.
- Kiểm tra storage exporter có ghi thành công và query extension trỏ tới đúng backend.
- Đối chiếu thời điểm restart với thời điểm trace biến mất để nhận diện memory storage.
- Khi tăng tài nguyên, quan sát cả CPU, memory và tốc độ ghi storage; tăng RAM đơn thuần không giải quyết được backend ghi chậm kéo dài.
- Nếu cần giữ trace trong thời gian bảo trì hoặc restart, phải dùng storage bền vững; memory backend không thể đáp ứng yêu cầu này.

### 8.1. Sampling và giới hạn dữ liệu

All-in-one chỉ lưu những span đã đến được pipeline. Nếu SDK dùng head sampling và loại trace trước khi export, Jaeger không thể phục hồi span đó. Nếu cấu hình tail sampling trong Collector pipeline, cần kiểm tra thời gian chờ, bộ nhớ và việc gom span của cùng trace. Tail sampling có thể tăng mức tiêu thụ tài nguyên đáng kể, nhất là khi tất cả ingest và query đang chạy trong một process.

Không nên coi memory storage là kho lưu trữ lịch sử. Số trace giữ lại phụ thuộc giới hạn cấu hình và tốc độ tiếp nhận. Đối với điều tra production, cần xác định retention, backend bền vững, sampling policy và khả năng khôi phục dữ liệu trước khi chọn mô hình.

### 8.2. Bảo mật endpoint

Không công khai trực tiếp OTLP receiver hoặc Jaeger UI ra Internet nếu chưa có lớp kiểm soát phù hợp. Trong Kubernetes, ưu tiên Service nội bộ và NetworkPolicy để giới hạn workload được gửi trace. Với UI, dùng ingress/reverse proxy có xác thực, TLS và quyền truy cập dành cho nhóm vận hành. Không đưa dữ liệu nhạy cảm vào span attribute hoặc log debug chỉ để tiện kiểm tra.

## 9. Quy trình chọn mô hình triển khai

Có thể quyết định theo thứ tự sau:

1. **Xác định mục tiêu:** chỉ cần xem trace trong lúc phát triển, cần lưu trace cho QA, hay cần vận hành backend production.
2. **Xác định yêu cầu dữ liệu:** trace có thể mất khi restart không; cần giữ trong bao lâu; có cần backup và phục hồi không.
3. **Ước lượng tải:** số span mỗi giây, kích thước span, tỷ lệ sampling, số người truy vấn và thời gian truy vấn.
4. **Chọn storage:** memory cho môi trường tạm thời; Badger cho trường hợp một instance với khối lượng vừa phải; external storage khi cần chia sẻ dữ liệu và mở rộng.
5. **Chọn vai trò:** all-in-one khi muốn vận hành gọn; tách collector/query khi cần scale độc lập hoặc tách quyền truy cập.
6. **Đánh giá buffer:** nếu storage không thể hấp thụ đỉnh ingest hoặc cần lớp đệm bền vững, cân nhắc Kafka và ingester.
7. **Kiểm thử sự cố:** restart process, storage chậm, mất kết nối, tăng tải và truy vấn đồng thời để xác nhận hành vi thực tế.

Không có một ngưỡng lưu lượng chung để quyết định lúc nào phải bỏ all-in-one. Quyết định nên dựa trên số liệu quan sát được: mức dùng CPU/RAM, độ trễ ingest, lỗi exporter, queue, tốc độ truy vấn, dung lượng storage và mục tiêu sẵn sàng của hệ thống.

## 10. Checklist trước khi sử dụng all-in-one

- [ ] Đã xác nhận all-in-one kết hợp collector và query trong một process.
- [ ] Ứng dụng đã instrument bằng OpenTelemetry và gửi đúng endpoint OTLP.
- [ ] Các cổng 4317, 4318 và 16686 được mở đúng phạm vi cần thiết.
- [ ] Đã hiểu memory storage làm mất trace khi process kết thúc.
- [ ] Đã đặt giới hạn trace và tài nguyên phù hợp với môi trường thử nghiệm.
- [ ] Nếu cần dữ liệu bền vững, đã chọn backend và kế hoạch backup phù hợp.
- [ ] Trong Kubernetes, không nhân bản memory all-in-one với kỳ vọng các pod chia sẻ trace.
- [ ] Đã kiểm tra traces pipeline, storage exporter và query backend.
- [ ] Đã giới hạn quyền truy cập vào OTLP receiver và Jaeger UI.
- [ ] Đã xác định tiêu chí chuyển sang collector/query tách biệt hoặc thêm Kafka.

## Tài liệu tham khảo

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 — Memory Storage](https://www.jaegertracing.io/docs/2.23/storage/memory/)
- [Jaeger v2 — Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/)
