# Dựng Jaeger v2 và quan sát trace đầu tiên từ ứng dụng Java

Trong bài thực hành này, bạn sẽ chạy Jaeger v2 ở máy local, cấu hình một ứng dụng Java gửi trace qua OpenTelemetry Protocol (OTLP), tạo request và tìm trace đầu tiên trên Jaeger UI. Mục tiêu là nhìn thấy toàn bộ đường đi của một span: ứng dụng tạo span, Java agent export dữ liệu, Jaeger nhận và lưu trace, rồi Query service trả dữ liệu cho giao diện.

Jaeger v2 sử dụng kiến trúc component và pipeline dựa trên OpenTelemetry Collector. Vì vậy, cần phân biệt cổng OTLP dùng để nhận trace với cổng HTTP của Query/UI dùng để xem trace. Bài lab dùng storage trong bộ nhớ để học luồng dữ liệu; trace sẽ mất khi tiến trình Jaeger khởi động lại. Không dùng cấu hình này cho production.

## 1. Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- Khởi chạy một Jaeger v2 instance local.
- Phân biệt OTLP/gRPC, OTLP/HTTP và Query UI.
- Gắn OpenTelemetry Java agent vào ứng dụng Java có framework được hỗ trợ.
- Cấu hình service name và OTLP endpoint bằng environment variables.
- Tạo request để phát sinh server span.
- Tìm trace theo service và time range trên Jaeger UI.
- Đọc trace ID, span ID, operation, duration, status và resource attributes.
- Chẩn đoán các lỗi thường gặp khi trace không xuất hiện.

## 2. Kiến trúc của bài lab

~~~text
Java application
  |
  | OpenTelemetry Java agent
  v
OTLP/HTTP :4318
  |
  v
Jaeger v2 receiver
  |
  v
batch processor
  |
  v
jaeger_storage_exporter
  |
  v
in-memory storage
  |
  v
Jaeger Query service :16686
  |
  v
Jaeger UI
~~~

| Cổng | Chức năng | Sử dụng |
|---|---|---|
| 4317 | OTLP over gRPC | Ứng dụng gửi trace qua gRPC |
| 4318 | OTLP over HTTP/protobuf | Ứng dụng gửi trace qua HTTP |
| 16686 | Jaeger Query/UI HTTP | Mở giao diện và truy vấn trace |

Ứng dụng trong bài lab gửi OTLP/HTTP tới cổng 4318. Trình duyệt mở Jaeger UI tại cổng 16686. Không cấu hình Java agent gửi trace tới cổng 16686 vì đây là cổng Query/UI, không phải receiver OTLP.

## 3. Chuẩn bị môi trường

Cần có Docker Engine hoặc Docker Desktop, JDK tương thích với ứng dụng Java, một ứng dụng Java có HTTP endpoint và quyền tải OpenTelemetry Java agent từ nguồn phát hành chính thức. Cổng local 16686, 4317 và 4318 cần chưa bị ứng dụng khác chiếm.

~~~powershell
docker version
java -version
~~~

Nếu dùng Maven, xác định đường dẫn JAR đã build. Bài lab không yêu cầu thêm Jaeger-specific client library khi dùng Java agent.

Chọn một Jaeger v2 release và một OpenTelemetry Java agent release phù hợp với JDK cùng framework. Pin tag cụ thể thay vì dùng tag trôi nổi. Ghi lại Jaeger image tag, Java agent version và Java runtime để có thể tái tạo kết quả. Thay các placeholder trong lệnh sau bằng release đã được chọn.

## 4. Tạo cấu hình Jaeger v2 local

Tạo file jaeger-v2.yaml trong thư mục làm việc:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory: {}
  jaeger_query:
    storage:
      traces: local_memory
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
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Cấu hình minh họa tạo backend memory tên local_memory, bật Query HTTP endpoint và nối OTLP receiver qua batch processor tới storage exporter. Component IDs phải khớp giữa phần khai báo và pipeline. Schema, component availability và field có thể thay đổi theo Jaeger v2 release hoặc custom distribution; nếu image đã chọn không nhận một field, đối chiếu sample config của đúng release thay vì đoán tên component khác.

Backend memory chỉ giữ trace trong RAM. Restart hoặc recreate container sẽ làm dữ liệu mất. Mục tiêu ở đây là kiểm tra đường đi OTLP tới Query UI, không phải thực hành durability.

## 5. Khởi chạy Jaeger v2 bằng Docker

Trong PowerShell, nhập tag image đã chọn và chạy container với cấu hình vừa tạo:

~~~powershell
$jaegerVersion = Read-Host "Nhap Jaeger v2 image tag da chon"
$jaegerImage = "jaegertracing/jaeger:" + $jaegerVersion
$jaegerConfig = (Resolve-Path .\jaeger-v2.yaml).Path
docker run --rm --name jaeger-v2 -p 16686:16686 -p 4317:4317 -p 4318:4318 --mount "type=bind,source=$jaegerConfig,target=/etc/jaeger/config.yaml,readonly" $jaegerImage --config=/etc/jaeger/config.yaml
~~~

Lệnh giữ container ở foreground để xem startup logs. Tùy image release, entrypoint hoặc cách truyền config có thể khác; xác nhận cờ config trong hướng dẫn của image đã chọn. Nếu startup báo unknown component hoặc invalid configuration, kiểm tra image có đóng gói jaeger_storage, jaeger_query, jaeger_storage_exporter và memory backend tương ứng không.

Trong terminal khác, kiểm tra container và mở UI:

~~~powershell
docker ps --filter "name=jaeger-v2"
docker port jaeger-v2
~~~

~~~text
http://localhost:16686
~~~

Việc UI mở được mới xác nhận Query/UI endpoint hoạt động; chưa chứng minh receiver OTLP nhận được span.

## 6. Tải OpenTelemetry Java agent

Java agent tự động instrument các framework và thư viện được hỗ trợ, ví dụ một số HTTP server/client, JDBC và messaging libraries. Nhờ vậy, có thể tạo span mà không phải thêm Jaeger-specific SDK vào mã ứng dụng.

Tải agent từ trang phát hành chính thức của OpenTelemetry Java instrumentation. Ví dụ PowerShell:

~~~powershell
$agentVersion = Read-Host "Nhap OpenTelemetry Java agent version da chon"
$agentUrl = "https://github.com/open-telemetry/opentelemetry-java-instrumentation/releases/download/v" + $agentVersion + "/opentelemetry-javaagent.jar"
Invoke-WebRequest -Uri $agentUrl -OutFile .\opentelemetry-javaagent.jar
~~~

Xác minh file đã tải và lưu version/checksum theo quy trình supply-chain của tổ chức. Không tải agent từ mirror không được tin cậy hoặc dùng bản không tương thích với Java runtime.

## 7. Chuẩn bị endpoint Java

Nếu đã có ứng dụng Java, chọn một endpoint HTTP đơn giản, có thể gọi lặp lại và trả response thành công. Ví dụ ứng dụng Spring Boot:

~~~java
@RestController
class DemoController {
    @GetMapping("/hello")
    String hello() {
        return "hello from Java";
    }
}
~~~

Đây là đoạn controller minh họa; nó cần nằm trong Spring Boot application đã có web starter và cấu hình khởi động phù hợp. Java agent có thể tạo server span nếu framework/server version được hỗ trợ.

Để quan sát nhiều span trong cùng trace, có thể gọi thêm một service downstream bằng HTTP client hoặc truy vấn database qua thư viện được agent hỗ trợ. Nếu chỉ có endpoint đơn giản, trace đầu tiên vẫn có thể chỉ gồm một server span; điều đó đủ để xác minh OTLP ingestion.

## 8. Cấu hình Java agent gửi OTLP/HTTP

Chạy ứng dụng từ terminal có các environment variables sau:

~~~powershell
$env:OTEL_SERVICE_NAME = "orders-java"
$env:OTEL_RESOURCE_ATTRIBUTES = "deployment.environment.name=local,service.version=1.0.0"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4318"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "http/protobuf"
$env:OTEL_TRACES_EXPORTER = "otlp"
$env:OTEL_METRICS_EXPORTER = "none"
$env:OTEL_LOGS_EXPORTER = "none"
java -javaagent:.\opentelemetry-javaagent.jar -jar .\target\orders.jar
~~~

Thay đường dẫn JAR bằng artifact thật của ứng dụng. OTEL_SERVICE_NAME đặt tên service; OTEL_RESOURCE_ATTRIBUTES thêm environment và version; OTEL_EXPORTER_OTLP_ENDPOINT chỉ base endpoint; OTEL_EXPORTER_OTLP_PROTOCOL chọn HTTP protobuf; OTEL_TRACES_EXPORTER bật trace exporter.

Với OTLP/HTTP, Java agent dùng base endpoint và tạo signal path phù hợp, thông thường traces được gửi tới /v1/traces. Không tự thêm /v1/traces vào biến generic endpoint này. Nếu dùng biến endpoint riêng cho traces, kiểm tra quy tắc URL của Java agent release đang chạy.

## 9. Gọi endpoint để phát sinh trace

Khi ứng dụng Java đã khởi động, gọi endpoint từ terminal khác. Thay port và path theo ứng dụng thực tế:

~~~powershell
curl.exe -i http://localhost:8080/hello
~~~

Gửi vài request để có dữ liệu dễ tìm:

~~~powershell
1..5 | ForEach-Object { curl.exe -sS http://localhost:8080/hello }
~~~

Mỗi request thành công có thể tạo một server span. Nếu ứng dụng gọi downstream service hoặc database được instrument, trace có thể có thêm client span và span ở service đích.

## 10. Tìm trace đầu tiên trong Jaeger UI

Mở http://localhost:16686. Trong trang Search:

1. Chọn service orders-java.
2. Chọn khoảng thời gian gần đây, ví dụ Last 15 minutes.
3. Nếu cần, chọn operation tương ứng với endpoint.
4. Bấm Find Traces.
5. Mở một kết quả có timestamp trùng với lúc vừa gọi endpoint.

Nếu service không xuất hiện, Jaeger có thể chưa nhận span nào mang service name đó. Nếu service xuất hiện nhưng không có trace trong time range, kiểm tra time range, operation filter, sampling và ingestion.

## 11. Đọc trace và xác minh span

Khi mở trace, kiểm tra:

- Trace ID: định danh chung của trace.
- Service name: phải là orders-java như đã cấu hình.
- Operation name: phản ánh HTTP route hoặc operation do instrumentation tạo.
- Span kind: server span đại diện cho request đi vào ứng dụng.
- Start time và duration: phù hợp thời điểm gửi request.
- Status: OK hoặc ERROR theo kết quả xử lý.
- Attributes: HTTP method, route, status code và resource metadata nếu instrumentation cung cấp.
- Parent/child: đúng nếu ứng dụng gọi service downstream.

Tên span và semantic conventions có thể thay đổi theo instrumentation/version. Hãy dùng dữ liệu thực tế trong trace để hiểu cách ứng dụng được instrument.

~~~text
Trace: orders-java request
|
+-- SERVER  GET /hello
    service.name = orders-java
    http.request.method = GET
    status = OK
    duration = ...
~~~

Nếu endpoint gọi downstream:

~~~text
Trace: orders-java request
|
+-- SERVER  GET /orders/42
    |
    +-- CLIENT  GET inventory-service
    |
    +-- CLIENT  SELECT order
~~~

Sơ đồ chỉ minh họa. Span cụ thể phụ thuộc HTTP client, JDBC driver, framework và instrumentation đang dùng. Nếu thiếu child span, kiểm tra thư viện có được agent instrument và context propagation có hoạt động không.

## 12. Dùng OTLP/gRPC thay cho HTTP

Nếu muốn dùng gRPC, đổi cấu hình Java agent:

~~~powershell
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
~~~

| Protocol | Endpoint local |
|---|---|
| http/protobuf | http://localhost:4318 |
| grpc | http://localhost:4317 |

Không dùng protocol http/protobuf với cổng gRPC hoặc protocol grpc với cổng HTTP. Nếu triển khai TLS, endpoint scheme và certificate trust phải khớp cấu hình receiver. Bài lab local dùng HTTP không mã hóa chỉ để giảm bước cấu hình; không áp dụng trực tiếp qua mạng không tin cậy.

## 13. Ứng dụng chạy trong Docker hoặc Kubernetes

Nếu Java application chạy trong container khác, localhost bên trong container ứng dụng trỏ về chính container đó, không phải Jaeger container. Với Docker Desktop, có thể dùng host.docker.internal nếu Jaeger publish OTLP port ra host. Nếu hai container ở cùng Docker network, dùng tên service/container có DNS trong network, ví dụ http://jaeger-v2:4318.

Trong Kubernetes, dùng Service name của Jaeger/Collector:

~~~text
http://jaeger.observability.svc.cluster.local:4318
~~~

Tên Service, namespace và port phải khớp manifest thực tế. Nếu triển khai tách receiver/collector khỏi Query service, endpoint OTLP phải trỏ tới Service của receiver. Query UI có thể được expose qua ingress riêng.

Kiểm tra Service ports/targetPorts, Pod readiness, NetworkPolicy, DNS, TLS và authentication. Không dùng localhost nếu receiver nằm ở Pod khác.

## 14. Troubleshooting: không thấy trace

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| UI không mở được | Query service chưa chạy hoặc port 16686 chưa publish | Kiểm tra container logs và port mapping |
| UI mở nhưng không có service | Chưa gửi span hoặc endpoint sai | Kiểm tra Java agent startup và OTLP endpoint |
| Connection refused tới 4318 | Receiver không listen hoặc port chưa publish | Kiểm tra receiver config và Docker port |
| HTTP/protocol error | Protocol không khớp cổng | Dùng http/protobuf với 4318 hoặc grpc với 4317 |
| Service có nhưng không có trace | Time range/filter sai hoặc sampling | Mở rộng time range và kiểm tra sampler |
| Trace chỉ có một span | Chỉ có server request instrumentation | Kiểm tra downstream client/JDBC instrumentation |
| Service name không đúng | OTEL_SERVICE_NAME chưa áp dụng | Kiểm tra environment của process Java |
| Trace xuất hiện trễ | Batch, retry hoặc storage visibility | Kiểm tra exporter/receiver logs và query lại |
| 404 ở endpoint OTLP | Gửi sai path hoặc nhầm Query port | Kiểm tra endpoint và signal-specific path |

## 15. Troubleshooting Java agent

Kiểm tra theo thứ tự:

1. File agent tồn tại và là JAR hợp lệ.
2. JVM command có tham số -javaagent trỏ đúng file.
3. Agent version tương thích với JDK.
4. Framework/server/library có instrumentation được hỗ trợ.
5. Endpoint được gọi sau khi app khởi động.
6. Environment variables nằm trong process Java.
7. Agent logs không báo instrumentation hoặc exporter failure.
8. Sampling policy giữ trace.

Nếu ứng dụng chạy dưới service manager, container hoặc IDE, environment variables cần được đặt trong đúng process context. Đặt biến trong một terminal không cập nhật process đã chạy trước đó.

## 16. Trace có nhưng thiếu child span

Server span có thể được tạo tự động trong khi child span không xuất hiện do:

- HTTP client hoặc JDBC driver không được agent instrument.
- Thư viện không nằm trong supported instrumentation.
- Context propagation bị mất giữa thread hoặc async boundary.
- Downstream request không thực sự được gọi.
- Child span bị filter hoặc sampling xử lý khác dự kiến.
- Downstream service không export trace.

Đối chiếu log của cả hai service, kiểm tra W3C trace context propagation và xác nhận trace ID được truyền qua header. Một trace có nhiều service chỉ xuất hiện đầy đủ khi các service liên quan đều instrument và gửi span vào tracing backend có thể truy vấn được.

## 17. Bài tập mở rộng

**Tạo trace lỗi:** tạo endpoint test trả HTTP 500 hoặc ném exception có kiểm soát. Kiểm tra span status, HTTP status attribute và exception event nếu instrumentation cung cấp.

**Thêm downstream call:** cho endpoint gọi HTTP service hoặc database. Kiểm tra parent-child spans, service name và duration từng dependency.

**Dừng Jaeger trong thời gian ngắn:** trong local lab, dừng container rồi gửi request từ ứng dụng. Quan sát exporter retry/failure logs. Khởi động lại Jaeger và kiểm tra trace mới. Với memory backend, dữ liệu cũ mất khi container bị tạo lại; không kỳ vọng trace trước restart tự xuất hiện.

**So sánh OTLP HTTP và gRPC:** gửi cùng workload bằng hai protocol, xác minh cổng, exporter protocol và kết quả trace. Restart ứng dụng sau khi đổi environment variables để process nhận cấu hình mới.

## 18. Chuyển từ local lab sang môi trường dùng chung

Cấu hình local memory phù hợp để học và xác minh kết nối. Trước khi triển khai cho nhóm:

- Chọn storage backend có durability và retention phù hợp.
- Tách receiver, Query và storage theo topology/scale cần thiết.
- Bật TLS và authentication ở các ranh giới mạng phù hợp.
- Giới hạn quyền truy cập Query UI/API.
- Cấu hình resource requests/limits và autoscaling theo tải.
- Theo dõi receiver, processor, exporter, storage và Query metrics.
- Thiết kế sampling có chủ đích.
- Kiểm tra backup, retention và phục hồi.
- Quản lý secrets ngoài file cấu hình công khai.
- Pin Jaeger image và Java agent version.

Không expose OTLP receiver hoặc Query API ra Internet nếu chưa có bảo vệ mạng và danh tính. Trace có thể chứa thông tin nhạy cảm trong attributes, events và exception.

## 19. Dọn dẹp môi trường lab

Khi hoàn thành, dừng Jaeger:

~~~powershell
docker stop jaeger-v2
~~~

Container được chạy với --rm sẽ được xóa sau khi dừng. Giữ lại file cấu hình và Java agent nếu cần tái tạo bài lab; nếu xóa, tuân theo chính sách workspace.

## 20. Checklist xác nhận trace đầu tiên

- Jaeger v2 container khởi động không có lỗi cấu hình.
- Query/UI truy cập được ở cổng 16686.
- OTLP receiver listen trên cổng 4317 và/hoặc 4318.
- Java agent được nạp khi JVM khởi động.
- OTEL_SERVICE_NAME có giá trị dễ nhận biết.
- OTLP endpoint và protocol khớp cổng receiver.
- Ứng dụng nhận request test thành công.
- Jaeger UI tìm thấy service trong time range phù hợp.
- Trace ID và span count được hiển thị.
- Server span có operation, duration và status hợp lý.
- Resource attributes thể hiện đúng service/environment/version.
- Nếu có downstream call, child span và trace context được kiểm tra.
- Đã ghi nhận memory storage là tạm thời và không dùng production.

## 21. Kết luận

Để quan sát trace đầu tiên từ Java, cần nối đúng ba phần: Java agent tạo span, Jaeger v2 nhận OTLP, và Query/UI đọc trace từ storage. Với bài lab local, dùng OTLP/HTTP tại cổng 4318, Jaeger UI tại cổng 16686 và một backend memory để kiểm tra nhanh. Service name cùng resource attributes giúp nhận diện ứng dụng; một request HTTP đơn giản đủ tạo server span đầu tiên.

Khi trace chưa xuất hiện, lần lượt kiểm tra agent được nạp, endpoint/protocol, receiver, sampling, time range và storage. Sau khi thành công, mở rộng bằng downstream calls, trace lỗi và các service khác để quan sát parent-child relationships. Trước khi dùng chung hoặc production, thay memory storage bằng backend bền vững, bổ sung bảo mật, retention, monitoring và quy trình phục hồi.
