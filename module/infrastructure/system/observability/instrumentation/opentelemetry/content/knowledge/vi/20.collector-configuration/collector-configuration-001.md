# Collector là tiến trình độc lập với SDK của ứng dụng

OpenTelemetry Collector là thành phần nhận, xử lý và chuyển tiếp telemetry. Nó chạy như một tiến trình hoặc workload riêng, tách khỏi vòng đời của OpenTelemetry SDK trong ứng dụng Java/Spring Boot. SDK hoặc Java Agent instrument mã ứng dụng, tạo spans/metrics/log records và gửi dữ liệu qua exporter; Collector nhận dữ liệu qua receiver, áp dụng processor rồi chuyển tiếp đến backend bằng exporter.

Sự tách biệt này giúp ứng dụng tập trung vào việc tạo telemetry, còn Collector đảm nhiệm các công việc vận hành tập trung như batch, giới hạn bộ nhớ, lọc, enrich, sampling và định tuyến. Collector có thể chạy trên cùng máy, trong sidecar, DaemonSet hoặc gateway tập trung, nhưng vẫn là một runtime riêng với cấu hình và lifecycle riêng.

## 1. Phân biệt SDK và Collector

SDK và Collector nằm ở hai chặng khác nhau trong pipeline telemetry:

- **OpenTelemetry API/SDK hoặc Java Agent:** hoạt động trong tiến trình JVM. API tạo span, metric instrument và log record; SDK quản lý sampler, processor, reader và exporter. Java Agent có thể tự động instrument thư viện/framework.
- **OpenTelemetry Collector:** hoạt động bên ngoài tiến trình ứng dụng. Nó nhận dữ liệu đã được gửi đến, xử lý theo pipeline và export sang backend bằng exporter.

| Trách nhiệm | Ứng dụng / SDK / Java Agent | OpenTelemetry Collector |
| --- | --- | --- |
| Instrument method và thư viện | Có | Không |
| Tạo span và metric measurement | Có | Không tạo instrumentation cho mã ứng dụng |
| Gắn Context và inject/extract trace context tại ranh giới ứng dụng | Có, qua API hoặc instrumentation | Có thể xử lý metadata trong pipeline, nhưng không thay thế instrumentation tại nguồn |
| Head sampling khi bắt đầu span | SDK Sampler | Không |
| Nhận telemetry qua OTLP | Exporter gửi | Receiver nhận |
| Batch và xử lý dữ liệu tập trung | SDK có processor/reader tương ứng | Có processor cho pipeline Collector |
| Enrich, filter, transform hoặc tail sampling | Có giới hạn theo SDK | Có thể thực hiện bằng processor phù hợp |
| Chuyển tiếp đến nhiều backend | Có thể cấu hình exporter trong ứng dụng | Có thể định tuyến bằng exporter/pipeline |
| Quản lý service Resource | Ứng dụng/SDK thường cung cấp | Có thể bổ sung hoặc chỉnh sửa bằng processor |
| Quản lý MetricReader và log pipeline | Có | Không thay thế reader của SDK |
| Vòng đời | Gắn với JVM/application | Độc lập, có thể triển khai và scale riêng |

Collector không thay thế SDK. Nếu ứng dụng không tạo và gửi telemetry, Collector không thể tự biết các method, request hoặc thao tác nghiệp vụ đã diễn ra bên trong JVM.

## 2. Vì sao Collector chạy riêng?

Nếu mọi ứng dụng tự gửi telemetry trực tiếp đến từng backend, mỗi service phải mang cấu hình exporter, credentials, retry, batching và thay đổi endpoint riêng. Khi hệ thống có nhiều service, việc quản lý các cấu hình này trở nên phân tán.

Đặt Collector ở giữa tạo một điểm tiếp nhận chung:

~~~mermaid
flowchart LR
    A[Spring Boot service A] -->|OTLP| C[OpenTelemetry Collector]
    B[Spring Boot service B] -->|OTLP| C
    D[Worker service] -->|OTLP| C
    C --> E[Trace backend]
    C --> F[Metrics backend]
    C --> G[Log backend]
~~~

Ứng dụng chỉ cần biết endpoint Collector và protocol. Collector chịu trách nhiệm chuyển tiếp đến đích phù hợp. Khi backend thay đổi, có thể cập nhật cấu hình Collector mà không cần sửa từng service, miễn là hợp đồng OTLP giữa ứng dụng và Collector vẫn giữ nguyên.

Collector còn giúp:

- Chuẩn hóa cấu hình export giữa nhiều service.
- Giảm số kết nối trực tiếp từ ứng dụng đến backend.
- Thực hiện batch, retry và giới hạn tài nguyên ở tầng tiếp nhận.
- Bổ sung metadata hạ tầng.
- Lọc dữ liệu trước khi gửi ra ngoài.
- Chia pipeline theo traces, metrics và logs.
- Tách quyền truy cập backend khỏi ứng dụng.

Tuy nhiên, Collector trở thành một thành phần vận hành cần giám sát và có capacity phù hợp. Nó không xóa bỏ chi phí mạng hoặc yêu cầu bảo vệ dữ liệu telemetry.

## 3. Collector là tiến trình riêng, không nhất thiết là máy riêng

“Độc lập với SDK” nói về ranh giới tiến trình và ownership, không bắt buộc Collector phải chạy trên một máy vật lý khác.

Các mô hình triển khai thường gặp:

| Mô hình | Vị trí chạy | Mục đích |
| --- | --- | --- |
| Local process | Cùng host với JVM, tiến trình riêng | Phát triển hoặc máy chủ đơn |
| Sidecar | Container cạnh ứng dụng trong cùng Pod/task | Nhận telemetry qua localhost hoặc mạng nội bộ |
| Node agent | DaemonSet hoặc agent trên mỗi node | Nhận telemetry từ các workload trên node |
| Gateway | Deployment/VM tập trung | Xử lý và định tuyến telemetry của nhiều ứng dụng |

Dù chạy ở vị trí nào, Collector vẫn có binary, cấu hình, tài nguyên và lifecycle riêng. Khởi động hoặc restart Collector không đồng nghĩa JVM ứng dụng phải restart; ngược lại, restart ứng dụng không bắt buộc Collector restart.

## 4. Luồng dữ liệu từ Spring Boot đến backend

Một luồng traces điển hình:

1. Java Agent hoặc SDK tạo span khi ứng dụng xử lý request.
2. Sampler quyết định span có được ghi nhận và sampled hay không.
3. SpanProcessor xử lý span, thường gom batch trước khi export.
4. OTLP exporter gửi span đến Collector.
5. OTLP receiver của Collector tiếp nhận dữ liệu.
6. Processor trong Collector batch, enrich, filter hoặc tail-sample nếu cấu hình.
7. Exporter của Collector gửi dữ liệu đến backend.

Metrics và logs có pipeline riêng nhưng dùng cùng nguyên tắc receiver → processor → exporter.

~~~mermaid
sequenceDiagram
    participant App as Spring Boot / SDK
    participant C as Collector
    participant B as Backend
    App->>App: Instrument request and create telemetry
    App->>App: SDK processor and exporter
    App->>C: OTLP export
    C->>C: Receiver accepts data
    C->>C: Process pipeline
    C->>B: Export telemetry
    B-->>C: Export response
    C-->>App: OTLP response
~~~

Response từ Collector xác nhận việc tiếp nhận theo giao thức; nó không nhất thiết chứng minh backend cuối cùng đã lưu và hiển thị mọi record. Collector có thể buffer, retry hoặc báo partial success tùy pipeline và exporter.

## 5. Các thành phần trong cấu hình Collector

Một cấu hình Collector thường có các nhóm chính:

| Nhóm | Vai trò | Ví dụ |
| --- | --- | --- |
| Receivers | Nhận telemetry từ nguồn | OTLP gRPC, OTLP HTTP, Jaeger, Prometheus |
| Processors | Xử lý dữ liệu trong pipeline | memory_limiter, batch, attributes, resource, filter, tail_sampling |
| Exporters | Gửi dữ liệu đến đích | OTLP, OTLP/HTTP, debug, Prometheus |
| Connectors | Nối pipeline hoặc tạo luồng telemetry từ pipeline khác | spanmetrics, servicegraph tùy distribution |
| Extensions | Chức năng hỗ trợ ngoài pipeline tín hiệu | health_check, pprof, zpages, authentication |
| Service pipelines | Kết nối receiver, processor và exporter cho từng signal | traces, metrics, logs |

Không phải distribution Collector nào cũng đóng gói mọi component. Bản core, contrib và các bản phân phối vendor có thể có tập receiver/processor/exporter khác nhau. Cần xác nhận component có mặt trong binary đang chạy trước khi triển khai cấu hình.

## 6. Receiver: điểm vào của telemetry

Receiver xác định cách Collector nhận dữ liệu. OTLP receiver phổ biến cho ứng dụng OpenTelemetry SDK/Java Agent.

Ví dụ nhận cả gRPC và HTTP:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
~~~

- gRPC thường dùng cổng 4317.
- HTTP/protobuf thường dùng cổng 4318.
- Ứng dụng phải chọn protocol phù hợp với receiver.
- Endpoint bind và network policy quyết định workload nào có thể kết nối.

Bind 0.0.0.0 cho phép receiver lắng nghe trên các interface của container/host. Trong môi trường production, hãy kiểm soát exposure bằng private network, firewall, network policy, TLS và authentication phù hợp. Không mở receiver telemetry công khai chỉ để tiện kết nối.

## 7. Processor: xử lý trước khi export

Processor thực hiện các thao tác trên telemetry sau khi receiver tiếp nhận. Một pipeline có thể chứa nhiều processor theo thứ tự cấu hình.

Một số processor thường gặp:

- **memory_limiter:** bảo vệ Collector khi bộ nhớ tiến gần giới hạn.
- **batch:** gom dữ liệu thành batch trước khi export.
- **resource:** thêm, cập nhật hoặc xóa Resource attributes.
- **attributes:** chỉnh sửa attributes của span, metric hoặc log theo cấu hình.
- **filter:** loại dữ liệu không cần thiết theo điều kiện.
- **tail_sampling:** chọn trace sau khi đã thu thập span trong một cửa sổ chờ.

Processor không tự chạy chỉ vì component được khai báo ở đầu file. Nó phải được tham chiếu trong pipeline của signal tương ứng.

Thứ tự processor có ý nghĩa. Ví dụ, memory limiter thường được đặt sớm để bảo vệ tài nguyên; batch thường được đặt sau các bước filter/enrich cần thiết. Với tail sampling, cần bảo đảm các span cùng trace đến cùng Collector instance.

## 8. Exporter: gửi telemetry đến backend

Exporter là thành phần chuyển tiếp dữ liệu ra đích. Collector có thể export đến một backend OTLP khác, Prometheus endpoint hoặc các hệ thống được distribution hỗ trợ.

Ví dụ dùng debug exporter trong môi trường phát triển:

~~~yaml
exporters:
  debug:
    verbosity: basic
~~~

Trong production, thay debug exporter bằng exporter thực tế, ví dụ:

~~~yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: false
~~~

Ví dụ chỉ minh họa endpoint và TLS. Cấu hình production cần khai báo CA, authentication hoặc client certificate theo yêu cầu của backend. Không đặt credentials trực tiếp trong file cấu hình được commit vào repository.

## 9. Service pipeline kết nối các component

Component được định nghĩa ở cấp cao nhất nhưng chỉ hoạt động khi được gắn vào service.pipelines. Mỗi signal có pipeline riêng.

Ví dụ cấu hình cơ bản:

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

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

Cấu hình này nhận cả OTLP/gRPC và OTLP/HTTP, rồi chuyển ba signal đến debug exporter. Nó phù hợp để xác minh đường đi dữ liệu trong môi trường thử nghiệm. Khi triển khai thực tế, cần chọn exporter, TLS, authentication, resource limits và pipeline processor phù hợp.

Nếu một signal không có pipeline, Collector không tự động chuyển signal đó chỉ vì receiver đã được khai báo. Ví dụ, chỉ có pipeline traces thì metrics và logs gửi đến receiver không có pipeline tương ứng sẽ không được xử lý như mong đợi.

## 10. Ứng dụng Java/Spring Boot chỉ cần export đến Collector

Khi dùng Java Agent, ứng dụng có thể cấu hình endpoint OTLP trỏ đến Collector.

Ví dụ dùng HTTP/protobuf:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
~~~

Ví dụ dùng gRPC:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
~~~

Các biến bật exporter cho từng signal cần khớp với phiên bản Java Agent/SDK và pipeline ứng dụng thực sự sử dụng. Nếu ứng dụng không phát logs bằng OpenTelemetry Logs SDK hoặc logging bridge tương ứng, đặt logs exporter không tự chuyển mọi log framework thành OTLP LogRecord.

Với endpoint HTTP chung, exporter thêm path theo signal. Nếu cấu hình endpoint riêng cho traces/metrics/logs, dùng URL đầy đủ với path tương ứng như /v1/traces, /v1/metrics hoặc /v1/logs.

## 11. Resource của ứng dụng và Resource processor của Collector

Ứng dụng thường là nơi tốt nhất để đặt danh tính service vì nó biết service name và version:

- service.name
- service.version
- service.instance.id
- deployment.environment.name

Collector có thể bổ sung metadata hạ tầng mà ứng dụng không biết, chẳng hạn thông tin cluster, namespace, node hoặc vùng triển khai, nếu receiver/processor và môi trường cung cấp được dữ liệu đó.

Không nên dựa vào Collector để tự suy ra chính xác mọi service identity. Nếu nhiều ứng dụng gửi telemetry qua cùng gateway, Resource từ nguồn phải đủ để phân biệt service và instance. Enrich ở Collector cần tránh ghi đè giá trị đáng tin cậy bằng dữ liệu chung hoặc sai.

## 12. Collector không tự tạo trace cho request

Collector nhận các span đã được SDK/agent tạo. Nó có thể biến đổi attributes, loại bỏ span, thêm metadata hoặc áp dụng tail sampling; nó không quan sát trực tiếp method Java để tự tạo span nghiệp vụ.

Nếu không có Java Agent, framework instrumentation hoặc mã dùng OpenTelemetry API, Collector sẽ không tự biết một request đi qua controller, service hay database như thế nào.

Vì vậy, cần cấu hình hai phía:

- Ở ứng dụng: instrument, tạo Context, sampling ban đầu và export.
- Ở Collector: receive, process, route và export.

Một Collector đang chạy khỏe không chứng minh ứng dụng đã instrument đúng. Tương tự, span được tạo trong JVM không đảm bảo Collector/backend đang nhận được dữ liệu.

## 13. Triển khai Collector kiểu sidecar, agent và gateway

### Sidecar

Collector chạy cạnh ứng dụng trong cùng Pod hoặc task. Ứng dụng gửi telemetry đến địa chỉ nội bộ, thường là localhost hoặc service name của sidecar.

Ưu điểm: đường truyền ngắn, cấu hình gần workload và có thể cô lập theo ứng dụng. Đổi lại, mỗi Pod có thêm tài nguyên và cần quản lý nhiều Collector instance.

### Node agent

Một Collector chạy trên mỗi node nhận telemetry từ các ứng dụng trên node đó. Mô hình này giảm số Collector so với sidecar và thuận tiện thu thập metadata hạ tầng.

Cần cấu hình routing và bảo mật để telemetry của các workload không bị trộn hoặc gửi sai đích.

### Gateway

Nhiều ứng dụng gửi telemetry đến một nhóm Collector gateway. Gateway thực hiện xử lý tập trung và export đến backend.

Mô hình này dễ quản lý credentials và pipeline tập trung, nhưng cần scale, load balance và dự phòng để tránh trở thành điểm nghẽn hoặc điểm lỗi đơn.

~~~mermaid
flowchart TD
    A[Application Pods] --> B[Node Collector agents]
    B --> C[Collector gateway pool]
    C --> D[Telemetry backends]
~~~

Có thể kết hợp nhiều tầng, ví dụ ứng dụng → node agent → gateway → backend. Mỗi tầng cần xác định rõ nhiệm vụ để tránh batch, retry, transform hoặc sampling lặp không cần thiết.

## 14. Quản lý cấu hình và lifecycle riêng

Collector có file cấu hình, biến môi trường, image/binary version và lifecycle độc lập với ứng dụng. Thay đổi cấu hình Collector có thể yêu cầu reload hoặc restart tùy cách triển khai và khả năng hỗ trợ của distribution.

Khi nâng cấp Collector:

- Kiểm tra component có còn tồn tại và giữ cấu hình tương thích không.
- Đọc release notes của distribution.
- Validate cấu hình trước rollout.
- Triển khai canary hoặc theo từng nhóm.
- Theo dõi receiver errors, exporter failures, memory và queue.
- Giữ phương án rollback về cấu hình/binary đã biết hoạt động.

Ứng dụng cũng có lifecycle riêng. Khi JVM shutdown, SDK nên flush/shutdown exporter trong giới hạn thời gian được cấp. Collector cần đủ thời gian nhận batch cuối và chuyển tiếp. Không giả định việc dừng một bên tự động bảo đảm dữ liệu phía bên kia đã được lưu bền vững.

## 15. Collector tạm ngừng hoạt động thì sao?

Nếu Collector không sẵn sàng, exporter trong ứng dụng có thể gặp timeout hoặc lỗi kết nối. Batch processor và exporter thường có queue/retry theo cấu hình và giới hạn implementation, nhưng không bảo đảm lưu telemetry vô hạn.

Hậu quả có thể gồm:

- Queue trong SDK đầy và span mới bị loại.
- Export retry làm tăng áp lực CPU/network.
- Metrics collection hoặc log export bị gián đoạn.
- Collector restart làm mất dữ liệu đang nằm trong bộ nhớ nếu chưa được xử lý bền vững.
- Backend không nhận được telemetry trong khoảng outage.

Giải pháp vận hành:

- Đặt timeout, queue và retry phù hợp ở SDK/exporter.
- Dùng Collector replicas hoặc gateway pool khi cần HA.
- Theo dõi receiver accepted/refused và exporter send failures.
- Cấu hình persistent queue nếu exporter/distribution hỗ trợ và yêu cầu durability cần thiết.
- Đảm bảo shutdown có thời gian flush hợp lý.
- Thiết kế alert cho mất telemetry, không chỉ cho lỗi ứng dụng.

Collector là tầng trung gian giúp giảm coupling, nhưng không mặc định là message broker bền vững. Mức độ đảm bảo dữ liệu phụ thuộc queue, storage extension, exporter và cấu hình thực tế.

## 16. Bảo mật giữa ứng dụng và Collector

Telemetry có thể chứa dữ liệu nghiệp vụ, identifiers và thông tin lỗi. Kết nối ứng dụng đến Collector cần được bảo vệ theo mô hình triển khai.

Các điểm cần xem xét:

- Dùng private network hoặc loopback khi Collector ở cùng host/Pod.
- Dùng TLS khi dữ liệu đi qua mạng không tin cậy.
- Xác thực client nếu receiver được chia sẻ giữa nhiều workload.
- Giới hạn địa chỉ bind và network policy.
- Không đưa token hoặc secret vào span/log attributes.
- Quản lý certificate và credentials qua secret manager.
- Phân quyền pipeline/exporter để tránh gửi telemetry sang backend ngoài dự kiến.

Nếu Collector nhận dữ liệu từ nhiều tenant hoặc nhóm service, cần xác định cách cô lập dữ liệu và routing. Không coi OTLP receiver là endpoint công khai không cần kiểm soát.

## 17. Debug khi ứng dụng không thấy telemetry ở backend

Điều tra theo từng chặng để xác định lỗi nằm ở nguồn, đường truyền hay Collector:

1. Xác nhận Java Agent hoặc SDK thực sự tạo span/metric/log.
2. Kiểm tra sampler có DROP trace hay không.
3. Kiểm tra exporter endpoint và protocol.
4. Xác nhận ứng dụng phân giải được hostname Collector.
5. Kiểm tra receiver đúng cổng và bind interface.
6. Kiểm tra Collector có pipeline cho signal đó không.
7. Xem log/metric nội bộ của Collector để phát hiện refused data hoặc exporter errors.
8. Kiểm tra exporter backend, TLS, authentication và endpoint.
9. Xác nhận backend lưu và hiển thị dữ liệu.
10. Kiểm tra Resource để tìm đúng service/instance.

Nếu Collector nhận traces nhưng không có metrics, kiểm tra pipeline metrics và cấu hình metrics exporter ở ứng dụng. Nếu Collector không nhận gì, kiểm tra exporter, network và receiver trước khi sửa code instrumentation.

## 18. Lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Ứng dụng kết nối bị refused | Collector chưa chạy hoặc receiver bind sai interface | Kiểm tra process, endpoint và port |
| HTTP 404 | Sai OTLP HTTP path | Dùng /v1/traces, /v1/metrics, /v1/logs theo signal |
| gRPC unavailable | Sai protocol hoặc proxy không hỗ trợ HTTP/2 | Khớp exporter với receiver và kiểm tra HTTP/2 |
| Traces có nhưng metrics/logs không có | Thiếu exporter hoặc pipeline của signal | Kiểm tra cấu hình từng signal |
| Collector báo component không tồn tại | Binary không chứa receiver/processor/exporter đó | Dùng distribution phù hợp hoặc thay component được hỗ trợ |
| Telemetry bị refused khi tải cao | Memory limiter hoặc queue/capacity chạm giới hạn | Sizing Collector, scale và xem lại batch |
| Backend không thấy service name đúng | Resource thiếu hoặc bị ghi đè | Kiểm tra Resource tại nguồn và processor |
| Có dữ liệu lặp | Nhiều đường export hoặc nhiều pipeline gửi cùng dữ liệu | Xác định một đường ownership/export rõ |
| Mất dữ liệu khi Collector restart | Queue chỉ nằm trong bộ nhớ | Xem xét persistent queue và HA nếu cần |
| Collector chạy nhưng không có span | Ứng dụng chưa instrument hoặc sampler loại span | Kiểm tra agent/SDK và sampler tại nguồn |

## 19. Checklist triển khai

- [ ] Phân biệt rõ SDK/Java Agent trong JVM và Collector process riêng.
- [ ] Ứng dụng tạo telemetry và export đến đúng Collector endpoint.
- [ ] Collector có receiver đúng protocol và port.
- [ ] Mỗi signal cần nhận đều có service pipeline.
- [ ] Pipeline tham chiếu đúng receiver, processor và exporter.
- [ ] Component được hỗ trợ bởi Collector distribution đang chạy.
- [ ] Resource service identity được đặt tại nguồn và không bị ghi đè sai.
- [ ] Processor có thứ tự phù hợp, memory limiter được cân nhắc đặt sớm.
- [ ] Exporter Collector có endpoint, TLS và authentication phù hợp.
- [ ] Sidecar/agent/gateway được chọn theo topology và yêu cầu vận hành.
- [ ] Có capacity, queue, retry và HA phù hợp với outage budget.
- [ ] Có giám sát nội bộ cho receiver, processor, exporter và Collector resources.
- [ ] Có phương án shutdown/flush và nâng cấp/rollback.
- [ ] Kiểm thử end-to-end cho traces, metrics và logs.

OpenTelemetry SDK hoặc Java Agent tạo telemetry bên trong JVM; Collector là tiến trình riêng nhận và xử lý dữ liệu đã export. Sự phân tách này giúp ứng dụng giữ instrumentation và ngữ nghĩa nghiệp vụ, trong khi Collector quản lý các concern vận hành tập trung như batch, enrich, filter, sampling và routing. Khi cấu hình rõ receiver, processor, exporter và pipeline cho từng signal, hệ thống Java/Spring Boot có thể thay đổi backend và mở rộng hạ tầng telemetry mà không phải đưa toàn bộ trách nhiệm vận chuyển vào từng ứng dụng.
