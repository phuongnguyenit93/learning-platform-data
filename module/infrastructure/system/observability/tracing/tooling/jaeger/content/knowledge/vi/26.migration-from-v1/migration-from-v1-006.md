# Thay Jaeger agent cũ bằng mô hình thu thập phù hợp

Bài học này thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, tập trung vào Jaeger v2 như backend truy vết phân tán tiếp nhận trace qua OpenTelemetry/OTLP, quản lý pipeline xử lý, lưu trữ và truy vấn. Khi chuyển từ Jaeger v1, một thay đổi quan trọng là cách ứng dụng gửi span. Jaeger Agent cũ thường chạy cạnh ứng dụng hoặc trên từng máy chủ, nhận dữ liệu theo giao thức Jaeger Thrift rồi chuyển tiếp đến Jaeger Collector. Với kiến trúc mới, nên dùng OpenTelemetry SDK và OpenTelemetry Collector theo mô hình sidecar, DaemonSet, gateway hoặc kết hợp agent-to-gateway tùy nhu cầu.

Mục tiêu không chỉ là thay một container. Cần chọn đúng vị trí thu thập, giao thức, cơ chế làm giàu metadata, chính sách sampling, khả năng retry và cách vận hành khi Collector hoặc Jaeger backend gặp sự cố.

## 1. Vai trò của Jaeger Agent trong kiến trúc cũ

Trong kiến trúc Jaeger v1, ứng dụng được instrument bằng Jaeger client library. Client thường gửi span đến Jaeger Agent ở cùng host hoặc sidecar thông qua UDP. Agent nhận batch Thrift và chuyển tiếp đến Jaeger Collector. Cách triển khai này giúp ứng dụng chỉ cần gửi đến địa chỉ cục bộ, không phải biết địa chỉ của Collector ở xa.

Luồng dữ liệu điển hình:

~~~mermaid
flowchart LR
    APP["Ứng dụng dùng Jaeger client"]
    AGENT["Jaeger Agent v1<br/>Sidecar hoặc host"]
    COLLECTOR["Jaeger Collector v1"]
    STORAGE[("Trace storage")]
    QUERY["Jaeger Query / UI"]

    APP -->|"Jaeger Thrift qua UDP"| AGENT
    AGENT -->|"Forward spans"| COLLECTOR
    COLLECTOR --> STORAGE
    QUERY --> STORAGE
~~~

Agent cũ có các nhiệm vụ chính:

- Nhận span từ Jaeger client qua giao thức Jaeger Thrift, thường là UDP compact hoặc binary.
- Chuyển tiếp span đến Jaeger Collector.
- Cung cấp điểm gửi cục bộ để ứng dụng không phải cấu hình endpoint Collector tập trung.
- Trong một số triển khai, cung cấp thông tin sampling từ xa cho Jaeger client.
- Có thể chạy dạng sidecar trong Pod hoặc tiến trình host-level trên mỗi máy.

Các cổng thường gặp trong hệ thống cũ là UDP 6831 cho Thrift compact và UDP 6832 cho Thrift binary. Việc ứng dụng gửi đến localhost giúp đơn giản hóa cấu hình nhưng tạo thêm một thành phần phải triển khai, giám sát và nâng cấp trên từng host hoặc Pod.

Jaeger client libraries đã bị deprecated và Jaeger Agent v1 cũng không còn được khuyến nghị sử dụng. Jaeger v2 được xây dựng trên framework OpenTelemetry Collector; backend nhận OTLP trực tiếp. Jaeger v2 có thể cấu hình vai trò agent, nhưng tài liệu Jaeger khuyến nghị dùng OpenTelemetry Collector tiêu chuẩn vì cùng một Collector có thể xử lý trace, metrics và logs.

## 2. Mô hình thu thập thay thế

Không có một mô hình duy nhất phù hợp cho mọi môi trường. Hãy chọn dựa trên số lượng ứng dụng, cách chạy workload, nhu cầu thêm Kubernetes metadata, sampling và mức độ tập trung của vận hành.

| Mô hình | Vị trí Collector | Điểm mạnh | Hạn chế và lưu ý |
|---|---|---|---|
| Gửi OTLP trực tiếp | Ứng dụng gửi thẳng đến Jaeger v2 | Ít thành phần, ít hop, dễ bắt đầu | Ứng dụng phải biết endpoint backend; ít điểm xử lý trung gian |
| Sidecar | Một Collector trong mỗi Pod hoặc cạnh ứng dụng | Cô lập theo ứng dụng, endpoint cục bộ, dễ áp dụng cấu hình riêng | Tốn tài nguyên theo số Pod; nhiều cấu hình cần quản lý |
| DaemonSet agent | Một Collector trên mỗi node | Tái sử dụng Collector cho các Pod trên node, phù hợp thu thập host và Kubernetes metadata | Cần cấu hình địa chỉ node và bảo vệ cổng nhận; Pod di chuyển node sẽ đổi agent |
| Gateway | Một hoặc nhiều Collector tập trung trong cluster | Quản lý pipeline, retry và egress tập trung; scale độc lập | Cần quản lý tải và tính sẵn sàng; gateway là điểm nhận chung |
| Agent-to-gateway | Sidecar/DaemonSet gửi đến gateway | Kết hợp thu thập cục bộ với xử lý tập trung, thuận lợi cho tail sampling | Nhiều tầng hơn, cần định tuyến và vận hành phức tạp hơn |

### 2.1. Gửi OTLP trực tiếp đến Jaeger v2

Nếu ứng dụng đã dùng OpenTelemetry SDK và không cần Collector trung gian để lọc, làm giàu, batch hoặc retry riêng, có thể gửi OTLP thẳng đến Jaeger v2.

Jaeger v2 hỗ trợ:

- OTLP gRPC tại cổng 4317.
- OTLP HTTP tại cổng 4318, endpoint traces là /v1/traces.

Ví dụ cấu hình SDK dùng OTLP gRPC:

~~~bash
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc.cluster.local:4317
~~~

Với OTLP HTTP/protobuf:

~~~bash
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc.cluster.local:4318
~~~

Tên Service trong ví dụ cần thay bằng Service thực tế của Jaeger v2. Với production, dùng TLS và xác thực phù hợp thay cho HTTP không mã hóa. Kiểm tra SDK của ngôn ngữ đang dùng để bảo đảm biến môi trường và protocol được hỗ trợ.

Mô hình trực tiếp phù hợp với hệ thống nhỏ, số lượng ứng dụng vừa phải hoặc môi trường mà ứng dụng được phép kết nối trực tiếp đến Jaeger. Khi cần gom nhiều nguồn, che dữ liệu nhạy cảm, thêm metadata hoặc quản lý retry tập trung, nên đặt Collector ở giữa.

## 3. OpenTelemetry Collector dạng sidecar

Sidecar chạy cùng Pod với ứng dụng. Hai container chia sẻ network namespace của Pod, vì vậy ứng dụng có thể gửi OTLP đến localhost. Collector nhận trace, thực hiện processor cần thiết rồi chuyển đến Jaeger v2.

~~~mermaid
flowchart LR
    subgraph POD["Kubernetes Pod"]
      APP["Ứng dụng<br/>OpenTelemetry SDK"]
      SIDE["OpenTelemetry Collector<br/>Sidecar"]
      APP -->|"OTLP qua localhost"| SIDE
    end
    SIDE -->|"OTLP/gRPC"| J["Jaeger v2 Collector"]
    J --> S[("Storage")]
~~~

Ưu điểm của sidecar:

- Mỗi ứng dụng có endpoint cục bộ ổn định.
- Có thể đặt giới hạn CPU/memory và cấu hình riêng theo workload.
- Có thể thêm processor để lọc thuộc tính, batch hoặc enrich dữ liệu.
- Ứng dụng không cần biết địa chỉ gateway hoặc Jaeger backend.

Hạn chế:

- Mỗi Pod có thêm một container, làm tăng tổng CPU, memory và chi phí scheduling.
- Cấu hình và phiên bản Collector có thể phân tán trên nhiều workload.
- Khi số Pod tăng nhanh, số Collector sidecar cũng tăng theo.
- Kubernetes Attributes Processor không hỗ trợ mô hình sidecar theo ma trận triển khai hiện hành của OpenTelemetry; nếu cần tự động gắn metadata Kubernetes theo Pod IP, hãy cân nhắc DaemonSet hoặc gateway.

Ví dụ biến môi trường cho ứng dụng trong Pod có sidecar:

~~~yaml
env:
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: grpc
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://127.0.0.1:4317
~~~

Ví dụ pipeline Collector sidecar:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  otlp/jaeger:
    endpoint: jaeger-collector.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]
~~~

Đây là ví dụ lab để minh họa luồng dữ liệu. Không sử dụng tls.insecure: true trong production. Hãy cấu hình TLS, xác thực, sending queue, retry, resource limit và probes theo yêu cầu thực tế. Địa chỉ 0.0.0.0 cho receiver chỉ có nghĩa lắng nghe trên các interface của Pod; hãy giới hạn khả năng truy cập bằng network policy và không công bố cổng sidecar ra ngoài nếu không cần.

## 4. OpenTelemetry Collector dạng DaemonSet

DaemonSet tạo một Collector trên mỗi Kubernetes node đủ điều kiện. Ứng dụng gửi OTLP đến địa chỉ của node đang chạy Pod; Collector trên node nhận trace rồi chuyển tiếp đến gateway hoặc Jaeger.

~~~mermaid
flowchart TD
    subgraph NODE1["Node 1"]
      APP1["Pod A"]
      AGENT1["Collector DaemonSet"]
      APP1 --> AGENT1
    end
    subgraph NODE2["Node 2"]
      APP2["Pod B"]
      AGENT2["Collector DaemonSet"]
      APP2 --> AGENT2
    end
    AGENT1 --> GW["Gateway Collector"]
    AGENT2 --> GW
    GW --> J["Jaeger v2"]
    J --> S[("Storage")]
~~~

DaemonSet phù hợp khi cần:

- Một Collector gần ứng dụng trên mỗi node.
- Thu thập host metrics, kubelet metrics hoặc log file cùng với trace.
- Thêm metadata Kubernetes bằng Kubernetes Attributes Processor.
- Giảm số lượng Collector so với sidecar trong cluster có nhiều Pod trên mỗi node.

Cần chú ý cách ứng dụng tìm địa chỉ node. Một cách phổ biến là truyền node IP vào Pod qua Downward API rồi cấu hình OTLP endpoint đến node IP trên cổng của Collector. Không giả định localhost của ứng dụng là localhost của DaemonSet: hai Pod khác nhau có network namespace khác nhau.

Ví dụ khai báo node IP:

~~~yaml
env:
  - name: NODE_IP
    valueFrom:
      fieldRef:
        fieldPath: status.hostIP
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://$(NODE_IP):4317
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: grpc
~~~

Collector DaemonSet cần bind receiver vào interface phù hợp để Pod trên node truy cập được. Chỉ mở cổng trong phạm vi mạng nội bộ cần thiết, cấu hình NetworkPolicy hoặc firewall theo khả năng của nền tảng, và cân nhắc TLS hoặc mTLS nếu dữ liệu đi qua ranh giới tin cậy.

Kubernetes Attributes Processor cần quyền đọc metadata từ Kubernetes API. Cấp RBAC tối thiểu, cấu hình association phù hợp và kiểm tra rằng span được gắn đúng namespace, Pod, container và node. Tránh chạy nhiều Collector cùng thu thập một nguồn dữ liệu node hoặc cluster nếu điều đó tạo bản ghi trùng lặp.

## 5. OpenTelemetry Collector dạng gateway

Gateway là một hoặc nhiều Collector chạy như dịch vụ tập trung. Ứng dụng hoặc Collector agent gửi OTLP đến Service chung; gateway thực hiện pipeline xử lý và xuất đến Jaeger v2.

~~~mermaid
flowchart TD
    A["Ứng dụng / SDK"]
    B["OTLP Service"]
    G1["Gateway Collector 1"]
    G2["Gateway Collector 2"]
    J["Jaeger v2"]
    S[("Storage")]

    A --> B
    B --> G1
    B --> G2
    G1 --> J
    G2 --> J
    J --> S
~~~

Ưu điểm:

- Một điểm cấu hình cho filter, batch, retry, routing và chính sách bảo mật.
- Có thể scale gateway độc lập với ứng dụng.
- Dễ quản lý egress đến Jaeger và backend storage.
- Ứng dụng không phải lưu endpoint Jaeger cụ thể nếu Service gateway ổn định.

Hạn chế là gateway nhận tải từ nhiều ứng dụng nên cần sizing và giám sát kỹ. Cấu hình Service load balancing thông thường có thể phân phối span của cùng trace đến các gateway khác nhau. Với pipeline không dùng tail sampling, điều này có thể chấp nhận được. Với tail sampling, phải định tuyến theo Trace ID để mọi span của một trace đến cùng một processor instance.

Ví dụ gateway Deployment có thể dùng OpenTelemetry Collector Helm Chart ở mode Deployment. Chart cho phép cấu hình mode là daemonset, deployment hoặc statefulset; lựa chọn mode phải theo topology mong muốn. Đối với gateway stateless không dùng tail sampling, nhiều replica sau Kubernetes Service là mô hình phổ biến.

## 6. Kết hợp agent-to-gateway

Khi vừa cần Collector cục bộ vừa cần xử lý tập trung, có thể dùng mô hình hai tầng:

1. Agent chạy dạng DaemonSet hoặc sidecar nhận OTLP từ ứng dụng.
2. Agent thêm metadata cơ bản, giới hạn bộ nhớ và batch nhỏ.
3. Agent chuyển tiếp OTLP đến gateway.
4. Gateway thực hiện filter, transform, tail sampling hoặc chính sách tập trung.
5. Gateway gửi trace đến Jaeger v2 qua OTLP.

Mô hình này hữu ích khi tổ chức cần giữ egress tập trung, xử lý sampling dựa trên toàn trace hoặc bảo vệ credential backend ở gateway. Agent chỉ cần cấu hình đơn giản, còn pipeline phức tạp đặt ở gateway.

Khi dùng tail sampling, cấu hình load-balancing exporter ở tầng agent để route theo Trace ID. Nếu chỉ dùng round-robin, span của một trace có thể bị tách ra nhiều gateway và mỗi gateway chỉ nhìn thấy một phần trace. Khi đó policy như giữ trace lỗi hoặc trace chậm có thể đưa ra quyết định sai.

Cần thiết kế số gateway, memory và decision_wait theo trace rate. Mỗi gateway phải có đủ tài nguyên để giữ trace trong thời gian chờ. Agent-to-gateway tăng độ phức tạp, nên chỉ nên dùng khi các lợi ích về sampling, network isolation, metadata hoặc quản trị egress xứng đáng với chi phí vận hành.

## 7. Chuyển ứng dụng từ Jaeger client sang OpenTelemetry SDK

Việc thay Agent và thay client library có liên quan nhưng là hai thay đổi khác nhau. Agent chỉ là điểm nhận và forward; SDK trong ứng dụng mới là nơi tạo span, gán resource attributes, truyền context và quyết định head sampling.

Jaeger client libraries đã nghỉ hưu. Với ứng dụng mới, dùng OpenTelemetry API, SDK và instrumentation. Với ứng dụng đang dùng OpenTracing, có thể chuyển dần qua OpenTelemetry SDK và OpenTracing bridge/shim trong ngôn ngữ có hỗ trợ.

Các bước chuyển đổi:

1. **Kiểm kê client cũ.** Ghi nhận ngôn ngữ, phiên bản Jaeger client, cấu hình agent endpoint, sampling strategy, baggage, tags, logs/events và context propagation.
2. **Chọn SDK đích.** Chọn OpenTelemetry SDK và instrumentation phù hợp ngôn ngữ; xác nhận các semantic conventions và exporter cần thiết.
3. **Chuẩn hóa resource attributes.** Bảo đảm có service.name, service version, deployment environment và metadata phù hợp. Dùng tên service nhất quán để Jaeger UI nhóm đúng dịch vụ.
4. **Chọn mô hình Collector.** Quyết định direct OTLP, sidecar, DaemonSet, gateway hoặc agent-to-gateway theo nhu cầu.
5. **Cấu hình OTLP.** Chọn gRPC 4317 hoặc HTTP 4318, đặt endpoint và protocol trong SDK, kiểm tra TLS và xác thực.
6. **Kiểm tra propagation.** Xác minh trace context W3C Trace Context được truyền qua HTTP, messaging và async boundaries. Nếu cần tương thích với hệ thống OpenTracing cũ, xác định rõ bridge và định dạng propagation.
7. **Kiểm tra sampling.** So sánh head sampling và tail sampling hiện tại; ghi lại tỷ lệ mong đợi, hành vi với lỗi và span chậm.
8. **Chuyển từng workload.** Bắt đầu với một dịch vụ ít rủi ro, kiểm tra trace ID, parent-child, links, baggage và service.name rồi mở rộng dần.

Không nên chỉ đổi endpoint mà không kiểm tra context propagation. Nếu một service tạo trace mới thay vì tiếp tục trace context, Jaeger sẽ hiển thị nhiều trace rời rạc dù mọi span đều được gửi thành công.

## 8. Ví dụ cấu hình pipeline OTLP tối giản

Ví dụ sau cho một Collector trung gian nhận OTLP gRPC và xuất đến Jaeger v2. Nó có thể được dùng làm cấu hình khởi đầu cho gateway hoặc agent; endpoint, resource limit và bảo mật cần được điều chỉnh theo cách triển khai.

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
    limit_mib: 1024
  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  otlp/jaeger:
    endpoint: jaeger-collector.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]
~~~

Trong pipeline:

- otlp nhận trace qua gRPC và HTTP.
- memory_limiter bảo vệ Collector khi bộ nhớ tiến gần giới hạn.
- batch gom span trước khi gửi để giảm overhead.
- otlp/jaeger xuất trace đến endpoint OTLP của Jaeger v2.

Cấu hình ví dụ dùng tls.insecure: true để đơn giản hóa lab. Production phải cấu hình TLS/mTLS và xác thực phù hợp. Nếu Collector nhận cả logs và metrics, khai báo pipeline riêng cho từng signal; không đưa logs hoặc metrics vào traces pipeline.

## 9. Các bước chuyển đổi Jaeger Agent an toàn

Một đợt chuyển đổi có thể triển khai theo các bước tuần tự sau:

### Bước 1: Kiểm kê nơi Agent đang chạy

Tìm các sidecar jaeger-agent, DaemonSet hoặc tiến trình host. Ghi nhận:

- Namespace, Deployment, StatefulSet và Pod sử dụng Agent.
- Endpoint cục bộ, UDP port và reporter endpoint của Agent.
- Sampling config, remote sampling endpoint và các tag bổ sung.
- Số lượng span, CPU/memory, network policy và log lỗi.
- Ứng dụng nào còn dùng Jaeger client hoặc Thrift exporter.

### Bước 2: Chọn mô hình thu thập mới

- Chọn sidecar khi muốn cô lập theo ứng dụng và cấu hình cục bộ.
- Chọn DaemonSet khi muốn một agent trên mỗi node và cần host/Kubernetes metadata.
- Chọn gateway khi muốn tập trung pipeline và egress.
- Chọn agent-to-gateway khi cần cả thu thập gần ứng dụng lẫn tail sampling tập trung.
- Chọn direct OTLP khi ứng dụng có thể gửi đến Jaeger v2 và không cần Collector trung gian.

### Bước 3: Triển khai song song

Cài Collector mới với Service hoặc endpoint riêng. Kiểm tra receiver OTLP, pipeline, exporter và kết nối đến Jaeger v2. Gửi trace thử có trace ID đã biết để xác nhận đường đi mới hoạt động trước khi chuyển ứng dụng thật.

### Bước 4: Chuyển một workload thử nghiệm

Cập nhật SDK hoặc cấu hình exporter của một dịch vụ sang OTLP. So sánh số trace, span, service.name, lỗi, sampling và latency với hệ thống cũ. Nếu có dual-write trong giai đoạn đối chiếu, phải đánh dấu dữ liệu thử và tránh cộng gộp hai luồng như hai request độc lập.

### Bước 5: Mở rộng theo nhóm

Chuyển từng namespace hoặc nhóm dịch vụ. Theo dõi receiver accepted/refused spans, exporter sent/send_failed, queue, CPU, memory, trace completeness và query latency. Đặc biệt kiểm tra những dịch vụ có async, retry hoặc nhiều nhánh.

### Bước 6: Thu hồi Agent cũ

Chỉ gỡ sidecar/DaemonSet Agent khi không còn ứng dụng gửi đến endpoint cũ, sampling remote cũ đã được thay thế và đường OTLP mới ổn định. Xác nhận không còn UDP traffic đến cổng Agent trước khi thu hồi tài nguyên. Giữ lại cấu hình cũ trong thời gian rollback đã thống nhất.

## 10. Lỗi thường gặp khi thay Agent

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Ứng dụng gửi OTLP nhưng Jaeger không có trace | Sai endpoint, protocol hoặc cổng Service | Kiểm tra OTEL_EXPORTER_OTLP_ENDPOINT, 4317/4318 và receiver logs |
| Trace bị chia thành nhiều trace nhỏ | Context propagation bị mất giữa các service | Kiểm tra traceparent, baggage và OpenTelemetry instrumentation |
| Không còn Kubernetes metadata | Dùng sidecar nhưng mong Kubernetes Attributes Processor tự map Pod | Chuyển sang DaemonSet/gateway phù hợp hoặc thiết kế enrichment khác |
| Span bị từ chối | Collector quá tải, payload không hợp lệ hoặc memory limit | Kiểm tra receiver refused, memory limiter và log |
| Queue tăng liên tục | Gateway hoặc Jaeger backend không theo kịp ingest | Kiểm tra exporter queue, retry, storage write và tài nguyên |
| Tail sampling giữ thiếu trace lỗi | Span cùng trace đi đến nhiều gateway hoặc đến sau decision wait | Route theo Trace ID, kiểm tra decision_wait và cache |
| Trace trùng lặp sau migration | Ứng dụng đồng thời gửi cả đường cũ và đường mới | Kiểm tra dual-write, trace ID và thời điểm cutover |
| Agent cũ vẫn nhận UDP | Một workload chưa chuyển exporter hoặc config chưa cập nhật | Tìm traffic đến 6831/6832 và xác định Pod nguồn |

Khi chuyển sang OTLP, hãy phân biệt lỗi mạng với lỗi dữ liệu. Nếu receiver accepted tăng nhưng exporter sent không tăng, vấn đề có thể ở pipeline hoặc backend. Nếu cả hai tăng nhưng trace vẫn thiếu, kiểm tra sampling, context propagation, late spans và thời điểm truy vấn.

## 11. Chọn mô hình theo nhu cầu

| Điều kiện triển khai | Mô hình nên chọn |
|---|---|
| Ít ứng dụng, có thể kết nối trực tiếp đến Jaeger | Direct OTLP |
| Mỗi workload cần cấu hình riêng, ưu tiên endpoint localhost | Sidecar |
| Cần thu host metrics/logs và Kubernetes metadata theo node | DaemonSet |
| Cần quản trị pipeline và egress tập trung | Gateway |
| Cần tail sampling tập trung, lọc hoặc enrichment ở quy mô lớn | Agent-to-gateway với định tuyến theo Trace ID |
| Có workload cũ chưa thể đổi ngay | Kế hoạch chuyển đổi theo giai đoạn, giữ đường tương thích tạm thời được hỗ trợ và có thời hạn |

Lựa chọn tốt phụ thuộc vào cách vận hành thực tế. Sidecar dễ cô lập nhưng tốn tài nguyên theo Pod. DaemonSet tiết kiệm hơn khi có nhiều Pod trên node nhưng đòi hỏi quản lý địa chỉ node và bảo vệ endpoint. Gateway đơn giản hóa quản trị tập trung nhưng cần sizing và HA. Agent-to-gateway mạnh hơn cho pipeline phức tạp, đổi lại cần nhiều thành phần và routing nhất quán.

## 12. Checklist nghiệm thu migration

- [ ] Đã kiểm kê mọi Jaeger Agent v1 và workload gửi đến Agent.
- [ ] Đã chọn mô hình direct OTLP, sidecar, DaemonSet, gateway hoặc agent-to-gateway dựa trên nhu cầu.
- [ ] Ứng dụng sử dụng OpenTelemetry SDK/exporter phù hợp và endpoint OTLP đúng.
- [ ] Trace context được truyền xuyên dịch vụ; trace ID và parent-child relationship còn đúng.
- [ ] Resource attributes, đặc biệt service.name, được chuẩn hóa.
- [ ] Sampling policy, remote sampling và hành vi late span đã được kiểm tra.
- [ ] TLS, authentication, network policy và quyền truy cập Collector đã được cấu hình.
- [ ] Collector có memory limiter, batch, retry/queue và resource limits phù hợp.
- [ ] Đã theo dõi accepted/refused spans, sent/send_failed, queue và trace completeness.
- [ ] Không còn workload gửi đến Agent cũ trước khi gỡ sidecar hoặc DaemonSet.
- [ ] Có kế hoạch rollback và thời điểm thu hồi endpoint cũ rõ ràng.

## Tài liệu tham khảo

- [Jaeger 2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger 2.23 — APIs và giao thức ingest](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger — Download và vòng đời Jaeger Agent v1](https://www.jaegertracing.io/download/)
- [Jaeger — Migration to OpenTelemetry SDK](https://www.jaegertracing.io/sdk-migration/)
- [OpenTelemetry Collector — Agent deployment pattern](https://opentelemetry.io/docs/collector/deploy/agent/)
- [OpenTelemetry Collector — Gateway deployment pattern](https://opentelemetry.io/docs/collector/deploy/gateway/)
- [OpenTelemetry Collector — Agent-to-gateway deployment pattern](https://opentelemetry.io/docs/collector/deploy/other/agent-to-gateway/)
- [OpenTelemetry Collector — Install with Kubernetes](https://opentelemetry.io/docs/collector/install/kubernetes/)
- [OpenTelemetry Collector — Kubernetes components and deployment patterns](https://opentelemetry.io/docs/platforms/kubernetes/collector/components/)