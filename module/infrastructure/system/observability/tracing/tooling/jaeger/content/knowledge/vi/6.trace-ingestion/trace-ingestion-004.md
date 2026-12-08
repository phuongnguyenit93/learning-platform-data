# Gửi trực tiếp từ SDK so với gửi qua OpenTelemetry Collector

Jaeger v2 tiếp nhận trace qua OTLP. Ứng dụng có thể gửi dữ liệu trực tiếp từ OpenTelemetry SDK tới receiver OTLP của Jaeger, hoặc gửi trước tới một OpenTelemetry Collector rồi Collector chuyển tiếp trace tới Jaeger. Cả hai cách đều dùng cùng mô hình dữ liệu OpenTelemetry; điểm khác biệt nằm ở vị trí xử lý trung gian, cách quản lý pipeline, khả năng đệm dữ liệu và mức độ kiểm soát tập trung.

Gửi trực tiếp giúp kiến trúc gọn và giảm một chặng mạng. Gửi qua Collector bổ sung một lớp thu thập độc lập để gom batch, giới hạn bộ nhớ, retry, làm giàu Resource, sampling hoặc định tuyến dữ liệu. Lựa chọn phù hợp phụ thuộc vào quy mô hệ thống, yêu cầu vận hành và khả năng chấp nhận thêm một thành phần trong đường truyền.

Bài học thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**: Jaeger v2 là backend truy vết phân tán nhận trace qua OpenTelemetry/OTLP, quản lý pipeline tiếp nhận, xử lý, lưu trữ và truy vấn. Bài tập trung vào hai mô hình đưa trace từ ứng dụng tới Jaeger và cách chọn, cấu hình, giám sát chúng.

## 1. Hai mô hình tiếp nhận trace

### 1.1. Gửi trực tiếp từ SDK tới Jaeger

Trong mô hình trực tiếp, OpenTelemetry SDK trong mỗi ứng dụng export span qua OTLP tới Jaeger receiver. Jaeger v2 tiếp nhận span trong traces pipeline, chạy processor đã cấu hình rồi ghi dữ liệu vào storage.

~~~mermaid
flowchart LR
    A["Service A<br/>OpenTelemetry SDK"] -->|"OTLP"| J
    B["Service B<br/>OpenTelemetry SDK"] -->|"OTLP"| J
    C["Service C<br/>OpenTelemetry SDK"] -->|"OTLP"| J
    subgraph J["Jaeger v2"]
        R["OTLP receiver"]
        P["Traces processors"]
        E["Storage exporter"]
        S[("Trace storage")]
        Q["Query API / UI"]
        R --> P --> E --> S --> Q
    end
~~~

Luồng này có ít thành phần:

1. Ứng dụng tạo span và gắn Resource, instrumentation scope.
2. SDK áp dụng sampler và span processor cục bộ.
3. OTLP exporter gửi span trực tiếp tới Jaeger.
4. Jaeger chạy pipeline nhận trace và ghi storage.
5. Query service phục vụ Jaeger UI.

Đây là mô hình thuận tiện cho local development, demo, kiểm thử hoặc một hệ thống nhỏ có ít service và một điểm tiếp nhận trace. Cần bảo đảm từng ứng dụng biết endpoint Jaeger và được cấu hình exporter, protocol, TLS cùng sampling nhất quán.

### 1.2. Gửi qua OpenTelemetry Collector

Trong mô hình Collector, SDK gửi OTLP tới Collector. Collector tiếp nhận, xử lý và chuyển tiếp dữ liệu tới Jaeger:

~~~mermaid
flowchart LR
    A["Service A<br/>OpenTelemetry SDK"] -->|"OTLP"| C
    B["Service B<br/>OpenTelemetry SDK"] -->|"OTLP"| C
    D["Service C<br/>OpenTelemetry SDK"] -->|"OTLP"| C
    subgraph C["OpenTelemetry Collector"]
        R["OTLP receiver"]
        P["Memory limiter / batch / sampling"]
        X["OTLP exporter"]
        R --> P --> X
    end
    C -->|"OTLP"| J
    subgraph J["Jaeger v2"]
        JR["OTLP receiver"]
        JP["Trace pipeline"]
        ST[("Storage")]
        UI["Query API / UI"]
        JR --> JP --> ST --> UI
    end
~~~

Luồng có thêm một hop:

1. SDK tạo span và gửi tới endpoint Collector.
2. Collector nhận OTLP qua receiver.
3. Processor xử lý batch, giới hạn bộ nhớ, bổ sung metadata hoặc sampling theo cấu hình.
4. Exporter của Collector gửi trace tới OTLP receiver của Jaeger.
5. Jaeger tiếp tục xử lý và lưu trace theo pipeline của chính nó.

Collector không thay thế Jaeger. Collector là lớp thu thập và xử lý telemetry tổng quát; Jaeger là backend lưu trữ và truy vấn trace. Collector có thể chuyển tiếp tới một hoặc nhiều backend hỗ trợ OTLP, trong khi Jaeger đảm nhiệm việc lưu và hiển thị trace.

Jaeger v2 bản thân cũng được xây dựng trên OpenTelemetry Collector. Vì vậy, khi nói “gửi qua Collector” trong bài này, đó là một Collector độc lập đặt trước Jaeger để tạo tầng thu thập riêng; nó không phải receiver nội bộ của Jaeger. [Kiến trúc Jaeger v2](https://www.jaegertracing.io/docs/2.23/architecture/).

## 2. So sánh hai mô hình

| Tiêu chí | SDK gửi trực tiếp tới Jaeger | SDK gửi qua Collector |
|---|---|---|
| Số chặng mạng | Ít hơn | Thêm một chặng từ app tới Collector |
| Cấu hình ứng dụng | Mỗi ứng dụng cần endpoint Jaeger | Ứng dụng chỉ cần endpoint Collector |
| Quản lý pipeline | Phần lớn nằm ở SDK và Jaeger | Có thêm pipeline tập trung tại Collector |
| Batch và memory limit | SDK và pipeline Jaeger xử lý | Collector có thể gom batch và giới hạn bộ nhớ trước Jaeger |
| Retry khi Jaeger tạm thời lỗi | Phụ thuộc exporter/SDK queue | Collector có thể retry và dùng sending queue |
| Làm giàu metadata | Có thể làm ở SDK hoặc Jaeger pipeline | Có thể dùng resource detection và processor ở Collector |
| Tail sampling | Có thể đặt trong pipeline phù hợp của Collector | Collector là vị trí phổ biến để gom span rồi quyết định |
| Nhiều backend | Mỗi SDK có thể cấu hình exporter riêng | Collector có thể fan-out tới nhiều exporter |
| Vận hành | Ít thành phần, dễ bắt đầu | Thêm thành phần, cần giám sát và quản lý năng lực |
| Phù hợp | Local, demo, hệ thống nhỏ | Nhiều service, nhiều cluster, policy tập trung, lưu lượng lớn |

Không có lựa chọn đúng cho mọi hệ thống. Nếu chỉ cần gửi trace từ một ứng dụng tới Jaeger trong môi trường phát triển, gửi trực tiếp thường đủ. Nếu có nhiều service, muốn thay đổi sampling hoặc endpoint mà không phải triển khai lại từng ứng dụng, Collector đem lại điểm điều khiển tập trung.

Cần lưu ý rằng Collector không tự động bảo đảm không mất dữ liệu. Nếu Collector hết bộ nhớ, queue đầy, process bị kill hoặc storage không khả dụng lâu hơn khả năng retry, trace vẫn có thể bị rơi. Hiệu quả của Collector phụ thuộc vào cấu hình queue, retry, persistent storage, tài nguyên và giám sát.

## 3. Mô hình A: cấu hình SDK gửi trực tiếp

Jaeger v2 mặc định mở OTLP/gRPC trên cổng 4317 và OTLP/HTTP trên cổng 4318 khi sử dụng cấu hình khởi động all-in-one tiêu chuẩn. Cổng và receiver thực tế phải khớp với cấu hình Jaeger đang triển khai.

### 3.1. Gửi bằng OTLP/HTTP

Ví dụ ứng dụng và Jaeger chạy trên cùng mạng Docker:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318
OTEL_TRACES_EXPORTER=otlp
~~~

Với OTLP/HTTP, SDK sử dụng đường dẫn signal mặc định, thường là **/v1/traces** khi cấu hình endpoint chung bằng OTEL_EXPORTER_OTLP_ENDPOINT. Một số SDK cho phép cấu hình endpoint riêng cho traces bằng OTEL_EXPORTER_OTLP_TRACES_ENDPOINT; khi dùng endpoint riêng, cần tuân theo quy tắc ghép URL của SDK đó.

### 3.2. Gửi bằng OTLP/gRPC

Ví dụ:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4317
OTEL_TRACES_EXPORTER=otlp
~~~

Một số SDK dùng endpoint gRPC không có scheme hoặc có cách biểu diễn TLS riêng. Hãy tham chiếu tài liệu SDK của ngôn ngữ đang dùng. Không dùng endpoint HTTP cho exporter gRPC hoặc ngược lại.

### 3.3. Gửi từ Kubernetes

Nếu Jaeger chạy trong namespace observability và được expose bằng Service tên jaeger, ứng dụng có thể dùng DNS nội bộ:

~~~yaml
env:
  - name: OTEL_SERVICE_NAME
    value: checkout-api
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: http/protobuf
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://jaeger.observability.svc.cluster.local:4318
~~~

Ưu điểm là ứng dụng gửi thẳng tới Jaeger Service. Nhược điểm là tất cả ứng dụng cần biết endpoint của Jaeger và thay đổi cấu hình khi endpoint hoặc topology thay đổi. Nếu Jaeger chỉ có một receiver endpoint, tải ingest của tất cả service cũng tập trung tại đó.

## 4. Mô hình B: đặt Collector giữa SDK và Jaeger

Trong mô hình này, ứng dụng chỉ cần biết địa chỉ Collector. Collector chịu trách nhiệm gửi tiếp tới Jaeger.

### 4.1. Cấu hình pipeline OTLP tối thiểu

File cấu hình Collector có thể dùng receiver OTLP, memory limiter, batch processor và OTLP exporter:

~~~yaml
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
    spike_limit_mib: 128
  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  otlp/jaeger:
    endpoint: jaeger.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]
~~~

Ý nghĩa các phần:

- **receivers.otlp:** mở cổng OTLP/gRPC và OTLP/HTTP để ứng dụng gửi trace.
- **memory_limiter:** theo dõi mức dùng bộ nhớ và từ chối dữ liệu khi tiến gần giới hạn để tránh Collector tiêu thụ quá nhiều RAM.
- **batch:** gom span thành batch trước khi export, giảm số request và chi phí giao tiếp.
- **otlp/jaeger:** export span bằng OTLP/gRPC tới receiver Jaeger.
- **service.pipelines.traces:** nối receiver, processor và exporter thành pipeline trace.

Các component phải có trong distribution Collector đang dùng. Nếu dùng OpenTelemetry Collector core thay vì contrib hoặc custom distribution, hãy xác nhận exporter, processor và receiver tương ứng đã được đóng gói. Các giá trị memory trong ví dụ chỉ để minh họa; cần điều chỉnh theo giới hạn container và tải thực tế.

### 4.2. Cấu hình ứng dụng gửi tới Collector

Khi ứng dụng chạy trong cùng cluster và Collector có Service tên otel-collector ở namespace observability:

~~~yaml
env:
  - name: OTEL_SERVICE_NAME
    value: checkout-api
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: grpc
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://otel-collector.observability.svc.cluster.local:4317
~~~

Nếu Collector và ứng dụng cùng chạy trong một pod, ứng dụng có thể gửi tới localhost:4317 khi Collector receiver bind trên loopback hoặc địa chỉ phù hợp trong pod network namespace. Nếu Collector là DaemonSet, ứng dụng có thể gửi tới endpoint node-local đã được expose theo mô hình mạng của cluster. Không dùng localhost để trỏ tới một Collector Deployment nằm trong pod khác.

### 4.3. Ví dụ Deployment và Service cho Collector

Ví dụ Kubernetes đơn giản cho Collector gateway:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-collector
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: otel-collector
  template:
    metadata:
      labels:
        app: otel-collector
    spec:
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:0.120.0
          args:
            - --config=/etc/otelcol/config.yaml
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
          volumeMounts:
            - name: config
              mountPath: /etc/otelcol
              readOnly: true
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 768Mi
      volumes:
        - name: config
          configMap:
            name: otel-collector-config
---
apiVersion: v1
kind: Service
metadata:
  name: otel-collector
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: otel-collector
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
~~~

Ví dụ trên giả định ConfigMap **otel-collector-config** đã chứa file **config.yaml** với pipeline ở mục trước. Image tag cần được ghim theo phiên bản đã kiểm thử; không nên tự động nâng cấp Collector trong production mà chưa xác nhận tính tương thích cấu hình và component. Hai replica minh họa khả năng tiếp nhận qua Service; chúng cần cấu hình giống nhau và có đủ tài nguyên. Với tail sampling, việc phân phối span của cùng trace đến cùng Collector thường cần chiến lược load balancing theo TraceId hoặc tầng gateway chuyên dụng.

## 5. Những khả năng Collector bổ sung

### 5.1. Batch và giảm overhead

Nếu SDK gửi nhiều request nhỏ, Collector có thể gom span trong một khoảng thời gian hoặc tới một ngưỡng kích thước nhất định. Batch giảm số lần gọi exporter và giúp backend nhận dữ liệu hiệu quả hơn.

Batch không tự tăng dung lượng lưu trữ và không phải cơ chế persistence. Khi Collector bị dừng đột ngột, batch đang nằm trong RAM có thể mất. Chọn timeout và kích thước batch cần cân bằng giữa throughput, latency và mức sử dụng bộ nhớ.

### 5.2. Retry và sending queue

Khi Jaeger tạm thời không nhận được dữ liệu, exporter của Collector có thể retry theo chính sách cấu hình. Sending queue giúp tách tốc độ tiếp nhận khỏi tốc độ gửi tới backend. Khi queue đầy, Collector có thể từ chối hoặc làm rơi dữ liệu tùy cấu hình và hành vi exporter.

Ví dụ cấu hình queue/retry cho exporter OTLP:

~~~yaml
exporters:
  otlp/jaeger:
    endpoint: jaeger.observability.svc.cluster.local:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      queue_size: 5000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
~~~

Đây là ví dụ cấu hình cần xác minh theo phiên bản Collector đang chạy. Queue mặc định thường ở bộ nhớ; nếu Collector bị restart, dữ liệu trong queue có thể mất. Một số exporter hỗ trợ persistent storage queue qua storage extension, nhưng cần cấu hình extension và volume riêng. Không nên coi retry trong RAM là bảo đảm giao nhận bền vững.

Nếu Jaeger ngừng nhận trong thời gian dài hơn max_elapsed_time hoặc queue đầy, trace vẫn có thể bị loại. Theo dõi exporter send failures, queue size/capacity, retry count và dropped items để phát hiện tình trạng này.

### 5.3. Làm giàu Resource và metadata

Collector có thể thêm hoặc chuẩn hóa Resource attribute bằng processor hoặc detector, ví dụ thông tin Kubernetes, cluster, namespace và môi trường. Điều này giúp giảm việc cấu hình thủ công giống nhau ở mọi ứng dụng.

Cần tránh ghi đè các thuộc tính nhận dạng do SDK cung cấp nếu chưa có quy tắc rõ ràng. Đặc biệt, service.name nên được ứng dụng đặt nhất quán; metadata pod có thể được bổ sung từ Kubernetes Attributes Processor khi Collector xác định chính xác pod nguồn.

### 5.4. Sampling

Head sampling thường được thực hiện trong SDK trước khi span rời khỏi ứng dụng. Collector không thể khôi phục span đã bị SDK loại bỏ.

Tail sampling cần xem xét trace sau khi đã nhận nhiều span, vì vậy Collector thường là vị trí phù hợp để triển khai. Để quyết định theo toàn trace, cần đảm bảo các span của cùng TraceId được định tuyến tới cùng collector instance hoặc một tầng tail-sampling được thiết kế cho việc này. Nếu span bị chia ra nhiều instance, chính sách có thể ra quyết định trên dữ liệu không đầy đủ.

Tail sampling sử dụng bộ nhớ để giữ trace trong khoảng chờ quyết định; cần cấu hình decision wait, số trace giữ, chính sách khi quá tải và giới hạn bộ nhớ. Không bật tail sampling chỉ vì Collector đã được triển khai; phải đo lưu lượng và xác định tiêu chí giữ trace như lỗi, latency cao hoặc loại service cần theo dõi.

### 5.5. Fan-out và nhiều backend

Một Collector có thể export cùng trace tới nhiều backend, ví dụ Jaeger và một hệ thống phân tích khác, nếu các exporter và pipeline được cấu hình phù hợp. Điều này tránh việc từng ứng dụng phải duy trì nhiều exporter độc lập.

Fan-out có thể làm tăng băng thông, CPU và áp lực lên queue. Nếu một backend chậm, cần hiểu cách exporter và pipeline xử lý lỗi để không ảnh hưởng ngoài dự kiến tới các backend khác. Không đưa dữ liệu nhạy cảm tới một đích mới nếu chưa có chính sách truy cập và retention phù hợp.

## 6. Chọn kiểu triển khai Collector: sidecar, agent hay gateway

Collector có thể chạy ở nhiều vị trí. Mỗi cách đặt Collector tạo ra một ranh giới mạng và phạm vi quản lý khác nhau.

| Kiểu triển khai | Vị trí | Ưu điểm | Đánh đổi |
|---|---|---|---|
| Sidecar | Cùng pod với ứng dụng | Endpoint local, cấu hình gần workload, cách ly theo pod | Tăng số container và tài nguyên theo số pod |
| Agent/DaemonSet | Một Collector trên mỗi node | Ứng dụng gửi tới Collector node-local, giảm số gateway | Cần định tuyến đúng node, quản lý tải và metadata node |
| Gateway/Deployment | Một nhóm Collector tập trung | Quản lý policy, sampling và export tập trung | Thêm hop mạng, cần scale và HA |
| Direct-to-Jaeger | Không có Collector độc lập | Đơn giản và ít hop | Mỗi ứng dụng phụ thuộc trực tiếp vào Jaeger endpoint |

Trong hệ thống Kubernetes lớn, mô hình agent + gateway thường được dùng: agent nhận telemetry gần ứng dụng, gateway xử lý sampling hoặc định tuyến tập trung, rồi chuyển tới Jaeger. Với hệ thống nhỏ, gateway duy nhất có thể đủ nhưng cần đánh giá khả năng chịu lỗi và giới hạn tài nguyên.

Nếu Collector chạy dạng DaemonSet, cần cấu hình ứng dụng tìm đúng endpoint node-local. Không mặc định dùng IP node hoặc localhost nếu pod network không cho phép. Có thể dùng Downward API để lấy node name, service discovery hoặc cơ chế node-local endpoint phù hợp với cluster.

## 7. Bảo mật và mạng giữa SDK, Collector và Jaeger

Mỗi hop OTLP là một ranh giới giao tiếp cần được bảo vệ:

- **SDK → Collector:** chỉ cho phép workload hợp lệ gửi telemetry. Trong cluster, dùng Service nội bộ và NetworkPolicy; với giao tiếp qua node hoặc mạng khác, cân nhắc TLS/mTLS.
- **Collector → Jaeger:** cấu hình TLS, xác thực và DNS theo endpoint Jaeger. Nếu dùng **insecure: true**, chỉ áp dụng trong mạng lab hoặc môi trường tin cậy đã được kiểm soát.
- **Jaeger UI:** chỉ công bố cho người vận hành qua ingress hoặc reverse proxy có xác thực và TLS.

OTLP receiver mở trên 0.0.0.0 có thể nhận kết nối trên mọi interface của container. Phạm vi truy cập thực tế phụ thuộc Service, NetworkPolicy, firewall và cấu hình TLS. Không công khai cổng 4317/4318 hoặc UI ra Internet chỉ để kiểm tra nhanh.

Trace có thể chứa URL, query, user ID, thông tin lỗi và dữ liệu nghiệp vụ. Trước khi bật debug exporter hoặc gửi trace tới nhiều backend, cần kiểm soát thuộc tính nhạy cảm và quyền truy cập dữ liệu.

## 8. Chẩn đoán khi dùng trực tiếp hoặc qua Collector

Khi trace không xuất hiện trong Jaeger, kiểm tra theo từng chặng thay vì chỉ nhìn UI.

| Hiện tượng | Gửi trực tiếp | Gửi qua Collector |
|---|---|---|
| Không có trace | Kiểm tra SDK sampler, exporter, endpoint và OTLP receiver Jaeger | Kiểm tra SDK có gửi tới Collector; sau đó kiểm tra receiver, pipeline và exporter Collector |
| Lỗi kết nối | DNS, port, protocol, TLS của Jaeger | DNS/port/TLS ở cả SDK→Collector và Collector→Jaeger |
| Trace chỉ có một phần span | SDK sampling hoặc exporter queue | SDK sampling, Collector sampling, queue, retry, tail-sampling routing |
| Trace xuất hiện trễ | SDK batch/queue hoặc pipeline/storage Jaeger | SDK batch, Collector batch/queue/retry và Jaeger pipeline |
| Resource thiếu metadata | Cấu hình Resource trong SDK hoặc processor Jaeger | Resource SDK và processor/detector của Collector |
| Jaeger bị quá tải | Nhiều ứng dụng gửi trực tiếp, receiver/storage không theo kịp | Kiểm tra Collector capacity, queue, exporter và Jaeger capacity |
| Sau khi restart mất dữ liệu | Memory storage Jaeger hoặc SDK queue chưa export | SDK queue, Collector queue, Collector persistent queue và storage Jaeger |

### 8.1. Kiểm tra theo thứ tự

Với gửi trực tiếp:

1. Xác nhận SDK thực sự tạo span và sampler giữ trace.
2. Kiểm tra OTLP endpoint, protocol và TLS.
3. Kiểm tra Jaeger receiver đang mở đúng cổng.
4. Kiểm tra traces pipeline có nối receiver, processor và storage exporter.
5. Kiểm tra storage và query backend.

Với Collector:

1. Kiểm tra SDK export tới đúng Collector endpoint.
2. Kiểm tra Collector receiver nhận được OTLP.
3. Kiểm tra pipeline có đủ receiver, processor và exporter.
4. Kiểm tra memory limiter, batch, queue và retry có từ chối hoặc làm rơi span không.
5. Kiểm tra Collector exporter có kết nối tới Jaeger receiver.
6. Kiểm tra pipeline và storage của Jaeger.
7. Đối chiếu số liệu accepted, sent, failed và refused spans ở từng chặng.

Có thể bật debug exporter tạm thời trong môi trường lab để xem Collector có nhận span và nội dung Resource/Scope/Span hay không. Chỉ bật trong thời gian cần thiết vì log span có thể chứa dữ liệu nhạy cảm và tạo lượng log lớn.

### 8.2. Metrics cần theo dõi ở Collector

Các metric nội bộ của Collector giúp phát hiện lỗi trước khi trace biến mất hoàn toàn. Tùy phiên bản và cấu hình telemetry của Collector, tên metric cụ thể có thể khác, nhưng các nhóm sau cần được theo dõi:

- Số span receiver đã nhận và số span bị từ chối.
- Số span exporter gửi thành công, lỗi và retry.
- Sending queue size so với capacity.
- Bộ nhớ Collector và số lần memory limiter từ chối dữ liệu.
- CPU, số request OTLP và độ trễ export.
- Consumer lag nếu có Kafka hoặc message queue.

Khi queue tiến sát capacity hoặc exporter failures tăng, cần kiểm tra backend, network và tốc độ ingest. Chỉ tăng queue_size có thể trì hoãn thời điểm đầy queue; nó không giải quyết nguyên nhân nếu Jaeger hoặc storage liên tục xử lý chậm hơn tốc độ đầu vào.

## 9. Quy trình thực hành so sánh hai mô hình

Thực hiện cùng một workload trong hai lần chạy để so sánh công bằng.

### Lần A: SDK gửi trực tiếp

1. Khởi chạy Jaeger v2 và xác nhận OTLP receiver sẵn sàng.
2. Cấu hình SDK export OTLP trực tiếp tới Jaeger.
3. Tạo workload gồm nhiều request hoặc operation.
4. Mở Jaeger UI và xác nhận service, trace, span và quan hệ cha-con.
5. Ghi lại số trace, thời gian xuất hiện và lỗi export từ SDK.

### Lần B: SDK gửi qua Collector

1. Khởi chạy Collector với OTLP receiver và exporter trỏ tới Jaeger.
2. Chuyển endpoint trong SDK từ Jaeger sang Collector.
3. Giữ nguyên workload và sampling ở SDK.
4. Xác nhận Collector nhận span và export thành công.
5. Mở Jaeger UI, xác nhận trace và so sánh độ trễ, batch và số liệu exporter.

### Tiêu chí đánh giá

| Tiêu chí | Cách quan sát |
|---|---|
| Độ trễ ingest | Thời gian từ lúc tạo span tới khi tìm thấy trace trong UI |
| Tính đầy đủ | Số span/trace nhận được so với workload và sampling policy |
| Khả năng phục hồi | Hành vi khi Jaeger tạm dừng rồi hoạt động lại |
| Tài nguyên | CPU/RAM của ứng dụng, Collector và Jaeger |
| Độ phức tạp | Số endpoint, config và thành phần phải quản lý |
| Khả năng thay đổi policy | Có thể đổi sampling, batch, routing mà không cập nhật mọi ứng dụng hay không |

Để so sánh có ý nghĩa, giữ nguyên sampling, workload, storage và khoảng thời gian truy vấn. Nếu thay đổi nhiều biến cùng lúc, không thể xác định chênh lệch do Collector hay do cấu hình khác.

## 10. Nguyên tắc lựa chọn

- Chọn **SDK gửi trực tiếp** khi cần cấu hình tối giản, ít service, môi trường local hoặc một Jaeger endpoint ổn định.
- Chọn **Collector** khi cần chuẩn hóa endpoint, tập trung quản lý batch, retry, metadata, sampling hoặc định tuyến.
- Dùng **agent/sidecar** khi cần xử lý gần workload, giảm phụ thuộc vào một gateway duy nhất hoặc áp dụng metadata node/pod.
- Dùng **gateway** khi cần policy tập trung, scale ingest độc lập và kiểm soát dữ liệu trước khi vào Jaeger.
- Dùng **persistent queue** khi cần giữ dữ liệu qua restart Collector và exporter hỗ trợ storage extension phù hợp; phải kiểm thử backup, disk và hành vi phục hồi.
- Dù chọn mô hình nào, vẫn cần kiểm tra Jaeger storage, retention và sampling; thêm Collector không tự biến backend thành hệ thống lưu trữ bền vững.

## 11. Checklist triển khai

- [ ] Đã chọn mô hình gửi trực tiếp hoặc qua Collector theo yêu cầu vận hành.
- [ ] SDK tạo span, đặt service.name và cấu hình sampling đúng.
- [ ] OTLP protocol, endpoint, port và TLS khớp ở mỗi chặng.
- [ ] Jaeger v2 có OTLP receiver và traces pipeline hoạt động.
- [ ] Nếu dùng Collector, receiver, processors và exporter đã được nối đúng.
- [ ] Batch, memory limiter, queue và retry được cấu hình theo năng lực thực tế.
- [ ] Nếu dùng tail sampling, span cùng trace được định tuyến đúng nơi ra quyết định.
- [ ] NetworkPolicy, TLS và quyền truy cập giới hạn các endpoint OTLP.
- [ ] Có metrics để theo dõi accepted, refused, sent, failed spans và queue.
- [ ] Đã kiểm thử khi Jaeger hoặc Collector tạm thời mất kết nối.
- [ ] Đã hiểu queue trong RAM có thể mất dữ liệu khi Collector restart.
- [ ] Đã xác định cách backup, retention và phục hồi dữ liệu ở storage backend.

## Tài liệu tham khảo

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [OpenTelemetry — Collector](https://opentelemetry.io/docs/collector/)
- [OpenTelemetry — Collector Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry — OTLP Exporter Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector Contrib — Kubernetes Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/k8sattributesprocessor/)
