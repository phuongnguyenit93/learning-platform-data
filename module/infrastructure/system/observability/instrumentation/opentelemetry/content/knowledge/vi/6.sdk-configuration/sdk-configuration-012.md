# Tách cấu hình theo môi trường và bảo vệ thông tin xác thực

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao cấu hình OpenTelemetry cần được tách khỏi mã nguồn và thay đổi theo môi trường triển khai.
- Phân loại cấu hình resource, exporter, sampling, propagation, processor và bảo mật.
- Chọn biến môi trường và nguồn cấu hình phù hợp cho ứng dụng Java/Spring Boot.
- Tổ chức endpoint, TLS, xác thực và thông tin xác thực theo nguyên tắc quyền tối thiểu.
- Dùng ConfigMap, Secret hoặc secret manager để cung cấp cấu hình trong môi trường container.
- Kiểm tra cấu hình thực tế, xử lý lỗi export và thay đổi credential an toàn.

## 1. Vì sao cần tách cấu hình theo môi trường?

Một ứng dụng Java/Spring Boot thường chạy ở nhiều môi trường như local, development, staging và production. Mã nghiệp vụ có thể giống nhau, nhưng nơi nhận telemetry, chính sách lấy mẫu, thông tin định danh triển khai và yêu cầu bảo mật sẽ khác nhau.

Ví dụ, khi phát triển trên máy cá nhân, ứng dụng có thể gửi telemetry đến Collector chạy trong Docker Compose. Ở staging, ứng dụng gửi đến Collector của môi trường kiểm thử. Trong production, ứng dụng có thể gửi đến Collector gateway nội bộ qua TLS và xác thực bằng credential do nền tảng cấp.

Nếu endpoint, token hoặc tên môi trường được viết trực tiếp trong mã nguồn, mỗi lần đổi môi trường có thể cần sửa và build lại ứng dụng. Cách này dễ tạo nhầm lẫn, làm lộ thông tin xác thực trong repository và khiến các bản triển khai khó tái lập.

Tách cấu hình giúp:

- Dùng cùng một artifact ứng dụng ở nhiều môi trường.
- Thay đổi endpoint, protocol và chính sách sampling mà không sửa mã nghiệp vụ.
- Quản lý credential độc lập với source code.
- Áp dụng quyền truy cập và chính sách lưu trữ riêng cho từng môi trường.
- Kiểm tra và tái lập cấu hình khi triển khai hoặc xử lý sự cố.

Trong module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, cấu hình phải hỗ trợ ứng dụng Java/Spring Boot phát traces, metrics và logs có ngữ cảnh thống nhất, sau đó chuyển telemetry qua Collector để phục vụ chẩn đoán xuyên dịch vụ.

## 2. Phân loại cấu hình OpenTelemetry

Trước khi chọn nguồn cấu hình, hãy phân loại giá trị cần quản lý. Không phải mọi giá trị đều có cùng vòng đời hoặc mức độ nhạy cảm.

| Nhóm | Ví dụ | Mục đích |
|---|---|---|
| Danh tính dịch vụ | service.name, service.version, service.instance.id | Xác định nguồn phát telemetry |
| Môi trường và hạ tầng | deployment.environment.name, host, container, Kubernetes | Phân biệt nơi ứng dụng đang chạy |
| Exporter | OTLP endpoint, protocol, timeout, compression | Chọn đích và cách truyền telemetry |
| Sampling | Sampler, tỷ lệ lấy mẫu | Kiểm soát lượng trace được giữ |
| Processor và reader | Batch size, queue size, metric export interval | Điều phối dữ liệu trước khi gửi |
| Propagation | Trace Context, Baggage | Truyền ngữ cảnh qua các dịch vụ |
| Bảo mật | TLS certificate, client certificate, token, headers | Xác thực và bảo vệ đường truyền |

Có thể chia các giá trị thành ba nhóm quản trị:

- **Cấu hình thông thường:** endpoint nội bộ, protocol, tên môi trường, chu kỳ export và tỷ lệ sampling. Các giá trị này vẫn cần được kiểm soát, nhưng không phải bí mật xác thực.
- **Thông tin nhạy cảm:** bearer token, API key, mật khẩu, private key và credential. Chỉ cấp cho tiến trình khi cần và phải quản lý bằng secret store hoặc cơ chế tương đương.
- **Metadata runtime:** instance ID, pod name, host name hoặc region. Nền tảng triển khai hoặc resource detector thường cung cấp các giá trị này.

Không nên gom tất cả vào một file cấu hình duy nhất. Việc phân loại giúp áp dụng quyền đọc, cách cập nhật và vòng đời phù hợp cho từng nhóm.

## 3. Nguồn cấu hình trong ứng dụng Java/Spring Boot

OpenTelemetry Java hỗ trợ cấu hình qua biến môi trường và Java system properties. Java agent và SDK autoconfigure thường đọc các thuộc tính chuẩn OTEL_*. Một ứng dụng tự tạo SDK bằng code có thể cần tự đọc cấu hình hoặc dùng module autoconfigure tương ứng; không nên giả định mọi cấu hình môi trường tự động tác động đến mọi cách khởi tạo SDK.

Các nguồn thường gặp:

1. **Biến môi trường:** phù hợp để truyền cấu hình từ Docker, Kubernetes, CI/CD hoặc nền tảng chạy ứng dụng.
2. **Java system properties:** có thể dùng khi khởi chạy JVM bằng tham số -D...; cần hạn chế truyền bí mật qua command line vì thông tin tiến trình có thể bị quan sát.
3. **Cấu hình ứng dụng:** Spring application.yaml hoặc profile có thể quản lý các property riêng của ứng dụng và integration. Tên property, khả năng binding và thứ tự ưu tiên phụ thuộc starter hoặc auto-configuration đang dùng.
4. **Cấu hình trong code:** hữu ích khi cần tạo SDK tùy chỉnh, nhưng nên giữ giá trị thay đổi theo môi trường ở nguồn cấu hình bên ngoài.
5. **Nền tảng quản lý secret:** secret manager, workload identity hoặc secret volume có thể cấp credential và chứng thư trong lúc chạy.

Với OpenTelemetry Java autoconfigure, system properties thường được ưu tiên hơn biến môi trường khi cùng đặt một thuộc tính. Tuy nhiên, Spring configuration, Java agent, starter và code tự tạo SDK có thể có cơ chế binding hoặc ưu tiên riêng. Cần xác minh tài liệu đúng phiên bản và tránh khai báo cùng một giá trị ở nhiều nơi.

Một quy tắc thực hành tốt là chọn một nguồn có thẩm quyền cho từng nhóm cấu hình. Ví dụ, service name và endpoint do deployment cung cấp; secret do secret manager cấp; SDK chỉ đọc và áp dụng các giá trị đó.

## 4. Các biến môi trường OpenTelemetry thường dùng

Các biến dưới đây thuộc nhóm cấu hình phổ biến của OpenTelemetry Java. Mức hỗ trợ thực tế phụ thuộc phiên bản SDK, Java agent, exporter và integration.

| Biến | Ý nghĩa | Ví dụ không nhạy cảm |
|---|---|---|
| OTEL_SERVICE_NAME | Tên logic của dịch vụ | order-service |
| OTEL_RESOURCE_ATTRIBUTES | Các resource attributes bổ sung | service.version=2.3.1,deployment.environment.name=staging |
| OTEL_EXPORTER_OTLP_ENDPOINT | Endpoint OTLP chung | http://otel-collector:4317 |
| OTEL_EXPORTER_OTLP_PROTOCOL | Giao thức OTLP | grpc hoặc http/protobuf |
| OTEL_TRACES_SAMPLER | Chính sách sampling trace | parentbased_traceidratio |
| OTEL_TRACES_SAMPLER_ARG | Tham số cho sampler | 0.10 |
| OTEL_PROPAGATORS | Danh sách propagator | tracecontext,baggage |
| OTEL_EXPORTER_OTLP_TIMEOUT | Thời gian chờ export | 10000 (milliseconds) |
| OTEL_EXPORTER_OTLP_COMPRESSION | Nén payload nếu exporter hỗ trợ | gzip |
| OTEL_METRIC_EXPORT_INTERVAL | Chu kỳ export metric | 60000 (milliseconds) |

Có thể cấu hình endpoint riêng cho từng tín hiệu bằng các biến tương ứng như OTEL_EXPORTER_OTLP_TRACES_ENDPOINT, OTEL_EXPORTER_OTLP_METRICS_ENDPOINT và OTEL_EXPORTER_OTLP_LOGS_ENDPOINT. Cách áp dụng endpoint chung và endpoint riêng cần được kiểm tra theo quy tắc OTLP của SDK đang dùng.

OTLP thường dùng cổng 4317 cho gRPC và 4318 cho HTTP. Cổng chỉ là quy ước triển khai phổ biến; endpoint thực tế phải khớp receiver đang mở trên Collector. Với OTLP/HTTP, đường dẫn theo tín hiệu có thể được tạo từ endpoint gốc hoặc cấu hình riêng theo quy tắc của exporter.

Ví dụ cấu hình một ứng dụng dùng Java agent:

~~~bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,service.version=2.3.1,deployment.environment.name=staging"
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_SAMPLER=parentbased_traceidratio
export OTEL_TRACES_SAMPLER_ARG=0.10
export OTEL_PROPAGATORS=tracecontext,baggage

java -javaagent:/otel/opentelemetry-javaagent.jar -jar order-service.jar
~~~

Ví dụ này dùng endpoint nội bộ trong môi trường thử nghiệm. Production cần cấu hình TLS và xác thực phù hợp. Không sao chép endpoint hoặc chính sách sampling của môi trường local vào production mà chưa đánh giá lưu lượng, yêu cầu bảo mật và chi phí.

## 5. Tách cấu hình local, staging và production

Mỗi môi trường có thể có endpoint và chính sách khác nhau, nhưng danh tính logic của dịch vụ nên nhất quán. Ví dụ, service.name vẫn là order-service ở cả ba môi trường; trường deployment.environment.name thể hiện local, staging hoặc production.

| Thuộc tính | Local | Staging | Production |
|---|---|---|---|
| service.name | order-service | order-service | order-service |
| deployment.environment.name | development | staging | production |
| OTLP endpoint | Collector local | Collector staging | Collector gateway nội bộ |
| Sampling | Có thể lấy toàn bộ trace khi tải nhỏ | Tỷ lệ phù hợp kiểm thử | Theo mục tiêu vận hành và ngân sách |
| Transport | Có thể đơn giản trong máy cá nhân | TLS theo hạ tầng | TLS bắt buộc khi đi qua mạng cần bảo vệ |
| Credential | Có thể không cần hoặc dùng credential thử nghiệm | Credential riêng của staging | Credential production có quyền tối thiểu |
| Retention | Ngắn | Theo nhu cầu kiểm thử | Theo chính sách vận hành và tuân thủ |

Không nên gắn tên môi trường vào service.name, ví dụ order-service-prod và order-service-staging, nếu mục đích chỉ là phân biệt môi trường. Cách đó làm phân mảnh danh tính dịch vụ và khiến truy vấn tổng hợp khó hơn.

Một cấu trúc triển khai có thể lưu cấu hình không nhạy cảm theo từng môi trường trong file hoặc ConfigMap, còn credential và private key được cấp qua secret store riêng. Mã nguồn không cần biết token thực tế hoặc endpoint của mọi môi trường.

## 6. Cấu hình Spring Boot và Java agent

### 6.1. Dùng Java agent

Java agent được nạp trước khi ứng dụng khởi động và có thể tự instrument các framework được hỗ trợ. Các biến OTEL_* thường là cách cấu hình trực tiếp cho agent.

Ví dụ:

~~~bash
OTEL_SERVICE_NAME=order-service \
OTEL_RESOURCE_ATTRIBUTES="service.version=2.3.1,deployment.environment.name=production" \
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.internal:4317 \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
java -javaagent:/otel/opentelemetry-javaagent.jar -jar order-service.jar
~~~

Đây là minh họa lệnh khởi chạy; chứng thư và thông tin xác thực cần được cung cấp qua cơ chế bảo mật của môi trường. Không đặt bearer token hoặc private key trực tiếp trong lệnh shell vì command line có thể xuất hiện trong process listing, log triển khai hoặc lịch sử lệnh.

### 6.2. Dùng Spring Boot integration

Nếu ứng dụng dùng OpenTelemetry Spring Boot starter hoặc integration khác, cần phân biệt:

- Các biến OTEL_* thuộc cấu hình OpenTelemetry chuẩn mà integration có thể hỗ trợ.
- Property riêng của starter có thể dùng tiền tố và cách binding riêng.
- Spring profile có thể thay đổi property của ứng dụng, nhưng không tự động bảo đảm mọi property được chuyển sang SDK.

Ví dụ, ứng dụng có thể dùng biến môi trường để cung cấp endpoint và service name, trong khi application-staging.yaml chỉ chứa các property nghiệp vụ không nhạy cảm. Hãy xác nhận integration thực sự đọc các giá trị đó bằng tài liệu và telemetry đầu ra.

Không nên cấu hình SDK bằng starter, Java agent và code tự tạo cùng lúc nếu chưa xác định rõ quyền sở hữu. Chọn một cơ chế chính để tạo SDK; các thành phần khác chỉ bổ sung instrumentation theo cách tương thích.

### 6.3. Tự cấu hình SDK bằng code

Nếu ứng dụng tự tạo SDK bằng Java builder, có thể đọc các giá trị từ Spring Environment hoặc một lớp cấu hình riêng rồi truyền vào builder. Cách này cho phép kiểm soát chặt chẽ, nhưng nhóm phát triển phải tự quản lý:

- Nguồn và thứ tự ưu tiên của cấu hình.
- Kiểm tra endpoint, protocol và giá trị sampling.
- Tạo exporter và processor.
- Cấp credential, chứng thư và cập nhật credential.
- Đóng provider khi application context dừng.

Không nên tự viết bộ phân tích biến môi trường OTEL_* không đầy đủ nếu OpenTelemetry autoconfigure đã đáp ứng nhu cầu. Nếu tự cấu hình, hãy ghi rõ property nào được hỗ trợ và kiểm thử cấu hình theo từng môi trường.

## 7. Bảo vệ thông tin xác thực

Thông tin xác thực dùng để gửi telemetry có thể cho phép truy cập vào backend hoặc một tenant cụ thể. Nếu token bị lộ, người khác có thể gửi dữ liệu giả, làm tăng chi phí ingest, truy cập dữ liệu hoặc gây nhiễu hoạt động điều tra.

Các nguyên tắc cơ bản:

1. **Không commit secret:** không đặt token, mật khẩu, API key hoặc private key trong source code, file YAML được commit, Docker image hay ví dụ tài liệu.
2. **Dùng secret manager:** cấp credential khi triển khai hoặc lúc chạy bằng secret manager của nền tảng.
3. **Quyền tối thiểu:** credential của ứng dụng chỉ nên có quyền gửi telemetry đến endpoint cần thiết; không dùng tài khoản quản trị backend.
4. **Tách theo môi trường:** development, staging và production cần credential riêng.
5. **Xoay vòng:** có quy trình cấp credential mới, chuyển ứng dụng sang credential mới, xác nhận hoạt động rồi thu hồi credential cũ.
6. **Giới hạn phạm vi:** chỉ cấp quyền đến tenant, endpoint hoặc tín hiệu mà dịch vụ cần.
7. **Kiểm tra rò rỉ:** không ghi header xác thực hoặc giá trị secret vào log, trace, metric hay thông báo lỗi.

Không phải mọi môi trường đều có thể tránh hoàn toàn biến môi trường. Nếu dùng biến môi trường để đưa secret vào tiến trình, hãy giới hạn quyền truy cập máy/container và tránh in toàn bộ environment trong log hoặc trang chẩn đoán. Với hệ thống hỗ trợ, workload identity hoặc secret file được mount chỉ đọc có thể giảm việc lưu credential lâu dài trong cấu hình.

Kubernetes Secret là cơ chế phân phối dữ liệu nhạy cảm, nhưng dữ liệu Secret được biểu diễn dạng base64 trong manifest và không mặc nhiên được mã hóa at rest trong mọi cluster. Cần bật mã hóa dữ liệu trong etcd theo chính sách nền tảng, giới hạn RBAC, tránh đưa secret vào Git và dùng cơ chế quản lý secret phù hợp.

## 8. Cấp credential cho OTLP exporter

Exporter có thể cần header xác thực hoặc chứng thư để kết nối với Collector/backend. Cách cấu hình phụ thuộc giao thức và exporter.

### 8.1. Header xác thực

OTLP exporter có thể hỗ trợ headers qua cấu hình như OTEL_EXPORTER_OTLP_HEADERS. Ví dụ giá trị có thể có cấu trúc Authorization=Bearer [TOKEN]; phần [TOKEN] phải được thay bằng secret cấp lúc chạy, không ghi giá trị thật vào repository hoặc tài liệu triển khai.

Nếu dùng biến môi trường, có thể để nền tảng lấy giá trị từ secret manager rồi gán vào OTEL_EXPORTER_OTLP_HEADERS. Không in biến này trong log startup và không đưa header vào span attributes.

Một số backend yêu cầu header tenant hoặc header riêng. Đây là yêu cầu phụ thuộc nhà cung cấp; chỉ cấu hình khi backend yêu cầu và xác minh đúng tên header, định dạng cùng phạm vi quyền.

### 8.2. TLS và chứng thư máy chủ

TLS mã hóa đường truyền và giúp client xác minh danh tính máy chủ. Với endpoint HTTPS hoặc OTLP gRPC bảo mật, client cần tin cậy chứng thư máy chủ theo trust store hoặc CA được cấu hình.

Các biến cấu hình OTLP Java có thể bao gồm:

- OTEL_EXPORTER_OTLP_CERTIFICATE: đường dẫn CA hoặc chứng thư dùng để xác minh máy chủ, theo hỗ trợ của exporter.
- OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE: chứng thư client khi dùng mutual TLS.
- OTEL_EXPORTER_OTLP_CLIENT_KEY: private key tương ứng với chứng thư client.

Không đặt private key trực tiếp trong biến cấu hình dạng văn bản hoặc commit vào repository. Hãy mount file chứng thư từ secret store với quyền đọc tối thiểu, giới hạn người dùng của container và bảo vệ bản sao trên node.

Không tắt xác minh chứng thư trong production để xử lý nhanh lỗi TLS. Hãy kiểm tra hostname, chuỗi CA, thời hạn chứng thư, đồng hồ hệ thống và cấu hình trust store.

### 8.3. Ví dụ Kubernetes tham chiếu ConfigMap và Secret

Đoạn manifest dưới đây minh họa cách tách cấu hình thông thường và header xác thực. Secret chỉ được tham chiếu; nội dung credential không xuất hiện trong manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  labels:
    app: order-service
spec:
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      containers:
        - name: app
          image: example/order-service:2.3.1
          env:
            - name: OTEL_SERVICE_NAME
              value: order-service
            - name: OTEL_RESOURCE_ATTRIBUTES
              value: service.version=2.3.1,deployment.environment.name=production
            - name: OTEL_EXPORTER_OTLP_ENDPOINT
              value: https://otel-gateway.internal:4317
            - name: OTEL_EXPORTER_OTLP_PROTOCOL
              value: grpc
            - name: OTEL_EXPORTER_OTLP_HEADERS
              valueFrom:
                secretKeyRef:
                  name: otel-exporter-auth
                  key: otlp-headers
~~~

Secret otel-exporter-auth phải được tạo và quản lý bằng quy trình bảo mật của cluster. Giá trị otlp-headers chứa header theo định dạng exporter yêu cầu; không hiển thị giá trị này trong manifest hoặc log. Trong môi trường dùng mTLS, có thể mount chứng thư và private key từ Secret volume ở chế độ chỉ đọc, sau đó cấu hình exporter trỏ đến đường dẫn file.

## 9. Bảo vệ đường đi telemetry qua Collector

Trong kiến trúc nhiều dịch vụ, ứng dụng thường gửi telemetry đến Collector agent hoặc gateway nội bộ. Collector tiếp nhận dữ liệu, xử lý và xuất đến backend. Đây là điểm phù hợp để tập trung một số chính sách bảo mật và quản trị.

Một luồng minh họa:

~~~text
Spring Boot service
  | OTLP + TLS + credential có quyền gửi
  v
OpenTelemetry Collector gateway
  | xác thực nguồn gửi
  | lọc dữ liệu nhạy cảm
  | giới hạn và định tuyến
  | OTLP + TLS + credential backend
  v
Observability backend
~~~

Các nguyên tắc thiết kế:

- Chỉ mở receiver Collector trên mạng hoặc interface cần thiết.
- Bật TLS và xác thực khi telemetry đi qua ranh giới mạng hoặc tenant cần bảo vệ.
- Dùng credential riêng cho ứng dụng gửi vào Collector và credential riêng cho Collector gửi đến backend.
- Giới hạn quyền và phạm vi của từng credential.
- Chỉ cho phép ứng dụng truy cập endpoint Collector cần thiết; không cấp quyền quản trị backend.
- Dùng processor lọc hoặc xóa thuộc tính nhạy cảm trước khi xuất dữ liệu.
- Theo dõi lỗi xác thực, lỗi export và lượng dữ liệu bị từ chối.

Collector không tự động làm dữ liệu an toàn chỉ vì nó nằm trong mạng nội bộ. Cần bảo vệ cả receiver, exporter, file cấu hình, secret và quyền truy cập máy chạy Collector.

## 10. Nguyên tắc giảm thiểu dữ liệu nhạy cảm

Telemetry thường đi qua nhiều dịch vụ và được lưu ở hệ thống tập trung. Dữ liệu đưa vào span, log hoặc metric có thể được sao chép đến nhiều backend và tồn tại theo retention policy.

Không thu thập các giá trị sau nếu không có nhu cầu được phê duyệt:

- Password, access token, refresh token, API key và session cookie.
- Private key, credential database và secret của workload.
- Số thẻ thanh toán, dữ liệu xác thực thanh toán hoặc thông tin cá nhân không cần thiết.
- Nội dung request/response có thể chứa dữ liệu nhạy cảm.
- Query string hoặc URL chứa token và định danh cá nhân.

Ưu tiên route đã chuẩn hóa như /orders/{orderId} thay cho URL thực chứa mã định danh. Với thông tin cần tương quan, dùng mã giả danh hoặc thuộc tính có phạm vi và thời hạn phù hợp theo chính sách dữ liệu. Không đưa dữ liệu bí mật vào Baggage vì Baggage có thể được truyền xuyên nhiều dịch vụ.

Lọc dữ liệu càng gần nguồn càng tốt. Có thể bổ sung lớp lọc tại Collector để phòng ngừa, nhưng không nên phụ thuộc hoàn toàn vào backend để ẩn trường sau khi dữ liệu đã được ingest.

## 11. Sampling và cấu hình theo tải

Sampling là cấu hình có ảnh hưởng trực tiếp đến lượng trace được gửi và lưu. Môi trường local có thể lấy mẫu toàn bộ trace để gỡ lỗi; production thường cần chính sách dựa trên lưu lượng, yêu cầu điều tra và chi phí.

Ví dụ:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Ví dụ này đặt tỷ lệ lấy mẫu 10% cho quyết định theo trace ID trong trường hợp phù hợp; parent-based sampler còn tuân theo quyết định của span cha. Giá trị phải được cân nhắc với chính sách sampling xuyên dịch vụ để tránh các dịch vụ trong cùng trace đưa ra quyết định không nhất quán.

Một số điểm cần lưu ý:

- Tỷ lệ thấp có thể làm mất trace của sự cố hiếm.
- Lấy mẫu toàn bộ ở lưu lượng cao có thể tăng chi phí và tải.
- Tail sampling tại Collector cần nhận đủ span của một trace và cần tài nguyên giữ dữ liệu chờ quyết định.
- Metric tổng hợp thường vẫn cần được theo dõi để đánh giá xu hướng toàn bộ lưu lượng.
- Không dùng tỷ lệ trace được lấy mẫu để suy ra trực tiếp tỷ lệ lỗi toàn hệ thống nếu chưa hiệu chỉnh theo chính sách sampling.

Sampling nên là cấu hình theo môi trường hoặc workload, có thể thay đổi qua deployment mà không cần sửa logic nghiệp vụ.

## 12. Xoay vòng credential và cập nhật cấu hình

Credential cần được thay trước khi hết hạn hoặc ngay khi có dấu hiệu bị lộ. Một quy trình xoay vòng an toàn có thể gồm:

1. Tạo credential mới với cùng phạm vi quyền cần thiết hoặc phạm vi hẹp hơn.
2. Cấp credential mới vào secret manager hoặc kho bí mật của nền tảng.
3. Cập nhật secret reference hoặc file được mount cho ứng dụng/Collector.
4. Khởi động lại hoặc reload thành phần theo khả năng hỗ trợ của integration.
5. Kiểm tra exporter gửi thành công và backend nhận telemetry.
6. Thu hồi credential cũ sau khi các instance đã chuyển đổi.
7. Theo dõi lỗi xác thực và kiểm tra không còn workload dùng credential cũ.

Không phải exporter hoặc integration nào cũng tự nạp lại secret khi file hoặc biến môi trường thay đổi. Biến môi trường của một tiến trình đang chạy thường không tự cập nhật khi Secret được sửa. Hãy xác định rõ cơ chế reload hoặc rollout restart của nền tảng.

Khi thay chứng thư TLS, cần tính đến thời gian overlap giữa CA/chứng thư cũ và mới nếu hạ tầng hỗ trợ. Cập nhật client và server theo thứ tự tương thích để tránh gián đoạn export.

## 13. Kiểm tra cấu hình thực tế

Một file cấu hình đúng cú pháp chưa chứng minh ứng dụng đã gửi telemetry thành công. Cần kiểm tra từ tiến trình Java đến Collector và backend.

Quy trình kiểm tra:

1. **Xác nhận nguồn cấu hình:** xác định ứng dụng dùng Java agent, starter hay SDK tự cấu hình.
2. **Kiểm tra danh tính:** xác nhận service.name, service.version và deployment.environment.name đúng.
3. **Kiểm tra endpoint:** hostname, port, protocol và đường dẫn OTLP phải khớp receiver.
4. **Kiểm tra TLS:** xác minh CA, hostname, thời hạn chứng thư và cấu hình mTLS nếu có.
5. **Kiểm tra xác thực:** xác nhận credential được cấp đúng và không xuất hiện trong log.
6. **Tạo telemetry thử:** gửi request tạo span, phát metric và log theo cấu hình ứng dụng.
7. **Kiểm tra Collector:** xem receiver có nhận dữ liệu, processor có loại bỏ dữ liệu ngoài dự kiến và exporter có lỗi không.
8. **Kiểm tra backend:** xác nhận traces, metrics và logs xuất hiện với resource attributes mong đợi.
9. **Kiểm tra shutdown:** xác nhận dữ liệu trong batch được flush trong thời hạn cho phép.

Không in toàn bộ biến môi trường hoặc system properties để chẩn đoán nếu chúng có thể chứa secret. Hãy kiểm tra tên biến, trạng thái có/không và giá trị không nhạy cảm; che hoặc loại bỏ header xác thực và đường dẫn bí mật khỏi log.

## 14. Chẩn đoán lỗi cấu hình thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không thấy telemetry ở Collector | SDK chưa được khởi tạo, exporter bị tắt hoặc endpoint sai | Xác nhận cơ chế khởi tạo, exporter và endpoint |
| Lỗi kết nối hoặc timeout | Sai hostname/port, DNS, firewall hoặc Collector không sẵn sàng | Kiểm tra mạng, receiver và protocol |
| Lỗi TLS handshake | CA không được tin cậy, hostname sai hoặc chứng thư hết hạn | Kiểm tra trust chain, SAN, thời hạn và đồng hồ |
| HTTP 401/403 hoặc lỗi xác thực | Token thiếu, hết hạn hoặc sai phạm vi quyền | Kiểm tra secret reference và quyền gửi |
| Chỉ có traces nhưng thiếu metrics/logs | Provider hoặc exporter của tín hiệu đó chưa được bật | Kiểm tra cấu hình exporter theo từng signal |
| Resource hiện sai môi trường | Biến cấu hình bị ghi đè hoặc detector trả giá trị khác | Kiểm tra nguồn và thứ tự ưu tiên |
| Trace ít hơn mong đợi | Sampler loại trace hoặc parent context không được truyền | Kiểm tra sampler và propagation |
| Dữ liệu mất khi ứng dụng dừng | Batch chưa flush, timeout ngắn hoặc shutdown cưỡng bức | Kiểm tra graceful shutdown và timeout |
| Secret xuất hiện trong log | In cấu hình hoặc header khi khởi động | Loại bỏ log nhạy cảm, xoay vòng credential bị lộ |

Khi điều tra, thay đổi từng nhóm cấu hình có kiểm soát. Nếu đồng thời đổi endpoint, protocol, TLS và credential, sẽ khó xác định yếu tố gây lỗi.

## 15. Danh sách kiểm tra trước khi triển khai production

- [ ] service.name ổn định giữa các môi trường; môi trường được biểu diễn bằng deployment.environment.name.
- [ ] Endpoint và protocol OTLP khớp receiver Collector.
- [ ] Exporter chỉ bật các tín hiệu ứng dụng thực sự cần gửi.
- [ ] TLS và xác thực được bật theo yêu cầu mạng và tenant.
- [ ] Credential production được cấp từ secret manager hoặc nền tảng, không nằm trong repository hay image.
- [ ] Credential có quyền tối thiểu và được tách khỏi staging/development.
- [ ] Private key và certificate được lưu, mount và phân quyền phù hợp.
- [ ] Sampling phù hợp lưu lượng và mục tiêu điều tra.
- [ ] Không có token, cookie, mật khẩu hoặc dữ liệu cá nhân không cần thiết trong telemetry.
- [ ] Collector có chính sách lọc, giới hạn tài nguyên, retry và giám sát lỗi export.
- [ ] Có quy trình xoay vòng credential và thu hồi credential cũ.
- [ ] Có kiểm tra telemetry sau triển khai và trong graceful shutdown.

## 16. Nguyên tắc vận hành cấu hình

Hãy quản lý cấu hình OpenTelemetry như một phần của cấu hình runtime của ứng dụng. Giữ danh tính dịch vụ và resource attributes nhất quán; đặt endpoint, protocol, sampling và batch theo môi trường; cấp credential qua cơ chế quản lý bí mật; dùng TLS và quyền tối thiểu khi truyền telemetry qua mạng.

Với Java/Spring Boot, cần xác định rõ ứng dụng dùng Java agent, starter hay SDK tự cấu hình để tránh nhiều nguồn cùng khởi tạo hoặc ghi đè cấu hình. Kiểm tra tài liệu theo đúng phiên bản, vì khả năng binding property và reload secret phụ thuộc integration.

Cuối cùng, xác minh dữ liệu thực tế từ ứng dụng qua Collector đến backend. Một cấu hình được coi là vận hành tốt khi telemetry có đúng danh tính, được truyền an toàn, không chứa bí mật ngoài ý muốn, có thể truy vấn và có quy trình cập nhật credential rõ ràng.

## Kết luận

Cấu hình OpenTelemetry cần tách khỏi mã nguồn để cùng một ứng dụng Java/Spring Boot có thể chạy an toàn trong nhiều môi trường. Các biến OTEL_*, Java system properties, Spring integration và cấu hình SDK cung cấp những cách thiết lập khác nhau; cần hiểu rõ cơ chế ưu tiên của từng integration. Endpoint, protocol, resource, sampling và processor là cấu hình runtime; token, private key và credential phải được cấp qua secret manager hoặc cơ chế bảo mật của nền tảng. TLS, quyền tối thiểu, lọc dữ liệu, xoay vòng credential và kiểm tra toàn pipeline giúp bảo vệ telemetry từ ứng dụng qua Collector đến backend.
