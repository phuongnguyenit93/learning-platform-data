# Xuất trực tiếp tới backend và xuất qua Collector

Khi tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot, sau khi SDK hoặc Java Agent tạo traces, metrics và logs, hệ thống cần chuyển các tín hiệu đó đến nơi lưu trữ và phân tích. Có hai cách bố trí phổ biến: ứng dụng xuất trực tiếp đến backend hỗ trợ OpenTelemetry Protocol (OTLP), hoặc ứng dụng gửi dữ liệu đến OpenTelemetry Collector rồi Collector chuyển tiếp đến backend. Cả hai cách đều có thể dùng cùng API, SDK, instrumentation và định dạng OTLP; điểm khác nhau nằm ở vị trí tiếp nhận, xử lý và quản lý luồng dữ liệu.

Lựa chọn kiến trúc ảnh hưởng đến cấu hình ứng dụng, bảo mật, độ tin cậy khi backend gián đoạn, khả năng thay đổi nhà cung cấp, chi phí vận hành và cách áp dụng chính sách telemetry trên nhiều dịch vụ. Với một hệ thống Java/Spring Boot có nhiều dịch vụ, cần đánh giá cả số lượng nguồn phát, loại backend, yêu cầu xử lý tập trung và năng lực vận hành Collector trước khi quyết định.

## Hai cách xuất telemetry

**Xuất trực tiếp** nghĩa là exporter trong SDK hoặc Java Agent gửi telemetry thẳng đến endpoint của backend. Backend phải tiếp nhận được giao thức và tín hiệu mà ứng dụng xuất. Đường đi có ít thành phần trung gian, dễ bắt đầu với một dịch vụ hoặc một backend đơn giản.

~~~mermaid
flowchart LR
    A["Ứng dụng Java / Spring Boot"] --> B["OpenTelemetry SDK / Java Agent"]
    B -->|"OTLP"| C["Backend telemetry"]
    C --> D["Truy vấn và dashboard"]
~~~

**Xuất qua Collector** nghĩa là ứng dụng gửi OTLP đến Collector. Collector nhận dữ liệu, chạy các processor đã cấu hình rồi chuyển tiếp qua exporter đến một hoặc nhiều backend. Collector tạo một điểm kiểm soát tập trung cho luồng telemetry.

~~~mermaid
flowchart LR
    A["Ứng dụng Java / Spring Boot"] --> B["OpenTelemetry SDK / Java Agent"]
    B -->|"OTLP"| C["OpenTelemetry Collector"]
    C --> D["Trace backend"]
    C --> E["Metrics backend"]
    C --> F["Logs backend"]
    D --> G["Truy vấn và dashboard"]
    E --> G
    F --> G
~~~

Trong cả hai sơ đồ, OpenTelemetry SDK hoặc Agent vẫn là thành phần tạo và xuất dữ liệu từ ứng dụng. Collector không thay thế instrumentation trong ứng dụng; nó tiếp nhận dữ liệu đã được tạo và thực hiện xử lý, định tuyến hoặc chuyển đổi theo cấu hình.

## Xuất trực tiếp tới backend

Với cách xuất trực tiếp, ứng dụng cấu hình endpoint của backend. Nếu backend hỗ trợ OTLP/gRPC, SDK có thể gửi qua gRPC; nếu backend hỗ trợ OTLP/HTTP, SDK có thể gửi qua HTTP với định dạng protobuf. Cần kiểm tra tài liệu backend để biết endpoint, giao thức, loại tín hiệu, phương thức xác thực và giới hạn ingest mà dịch vụ đó hỗ trợ.

Ví dụ cấu hình Java Agent gửi traces và metrics trực tiếp đến một endpoint OTLP/gRPC:

~~~bash
OTEL_SERVICE_NAME=checkout-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.3.0,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=https://telemetry-backend.example:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
~~~

Địa chỉ trong ví dụ là endpoint minh họa; phải thay bằng địa chỉ thật do backend cung cấp. Nếu dùng OTLP/HTTP, có thể cấu hình giao thức và endpoint HTTP tương ứng:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://telemetry-backend.example
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
~~~

Với OTLP/HTTP, khi dùng endpoint chung, SDK xây dựng đường dẫn theo từng tín hiệu, chẳng hạn /v1/traces, /v1/metrics và /v1/logs. Nếu cấu hình endpoint riêng cho một tín hiệu, cần cung cấp URL đầy đủ theo quy tắc của SDK và backend. Không được giả định mọi backend dùng cùng một đường dẫn hoặc hỗ trợ cả ba tín hiệu.

Xuất trực tiếp có ít chặng mạng hơn và cấu hình tương đối đơn giản. Tuy nhiên, mỗi ứng dụng phải biết endpoint, giao thức và thông tin xác thực của backend. Khi thay backend, thêm một đích nhận hoặc áp dụng quy tắc lọc dữ liệu, cấu hình có thể phải thay đổi ở nhiều dịch vụ. Backend cũng cần cho phép kết nối từ mạng ứng dụng; điều này có thể không phù hợp với chính sách mạng của tổ chức.

SDK thường có cơ chế gom lô và gửi bất đồng bộ, nhưng khả năng lưu dữ liệu khi tiến trình ứng dụng dừng hoặc backend mất kết nối có giới hạn. Cấu hình exporter của ứng dụng không mặc nhiên tạo ra một hàng đợi bền vững dùng chung cho toàn hệ thống. Nếu backend tạm ngừng nhận dữ liệu, một phần telemetry có thể bị trễ hoặc mất sau khi bộ đệm và thời gian retry hữu hạn cạn hết.

## Xuất qua OpenTelemetry Collector

Khi xuất qua Collector, ứng dụng chỉ cần gửi OTLP đến Collector gần nhất hoặc đến một endpoint gateway được quản lý tập trung. Collector có thể chạy dưới dạng agent cạnh ứng dụng, daemon trên từng máy hoặc gateway dùng chung cho nhiều ứng dụng.

Các thành phần chính của Collector:

- **Receiver:** mở endpoint và tiếp nhận dữ liệu, ví dụ OTLP qua gRPC hoặc HTTP.
- **Processor:** xử lý dữ liệu trước khi gửi, ví dụ batch, memory limiter, lọc thuộc tính, thêm thuộc tính, biến đổi dữ liệu hoặc tail sampling.
- **Exporter:** gửi dữ liệu đến backend hoặc một hệ thống tiếp nhận tiếp theo.
- **Extension:** bổ sung chức năng vận hành như health check, xác thực hoặc lưu trữ cho hàng đợi, tùy bản phân phối Collector.
- **Pipeline:** nối receiver, processor và exporter cho từng tín hiệu traces, metrics hoặc logs.

Ví dụ cấu hình Collector nhận OTLP và gửi ba tín hiệu đến các backend:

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
  batch:

exporters:
  otlp/traces:
    endpoint: trace-backend:4317
    tls:
      insecure: true
  otlp/metrics:
    endpoint: metrics-backend:4317
    tls:
      insecure: true
  otlp/logs:
    endpoint: logs-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs]
~~~

Đây là cấu hình minh họa cho môi trường thử nghiệm. Các backend phải thực sự hỗ trợ OTLP/gRPC tại endpoint tương ứng và bản phân phối Collector phải chứa những receiver, processor, exporter được khai báo. Trong môi trường production, cần cấu hình TLS và xác thực phù hợp; không dùng insecure: true trên kết nối đi qua mạng không tin cậy.

Ứng dụng Java/Spring Boot lúc này trỏ đến Collector thay vì backend:

~~~bash
OTEL_SERVICE_NAME=checkout-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.3.0,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
~~~

Collector có thể chuẩn hóa thuộc tính, loại bỏ trường nhạy cảm, giới hạn dữ liệu, chia tuyến traces/metrics/logs đến các backend riêng, hoặc gửi cùng một tín hiệu đến nhiều đích nếu cấu hình cho phép. Khi thay backend, nhóm vận hành có thể đổi exporter ở Collector mà không cần cập nhật endpoint trong từng ứng dụng. Điều này giảm số cấu hình phân tán và giúp nhóm nền tảng quản lý chính sách telemetry nhất quán.

Collector cũng có thể retry và sử dụng sending queue. Nếu bật hàng đợi bền vững bằng thành phần lưu trữ phù hợp, dữ liệu đã được xếp hàng có thể tồn tại qua một số lần Collector khởi động lại. Tuy nhiên, độ bền phụ thuộc cấu hình queue, storage, dung lượng đĩa, chính sách retry và khả năng backend tiếp nhận lại. Batch hoặc queue trong bộ nhớ không bảo đảm dữ liệu được giữ qua sự cố tiến trình hay máy chủ. Collector cũng không phải backend lưu trữ dài hạn: dữ liệu cuối cùng vẫn cần được chuyển đến nơi có chức năng lưu, lập chỉ mục và truy vấn.

## Các kiểu triển khai Collector

Có hai kiểu bố trí thường gặp; chúng có thể kết hợp trong cùng một hệ thống.

| Kiểu | Vị trí và phạm vi | Phù hợp khi |
|---|---|---|
| Agent | Collector chạy gần ứng dụng, chẳng hạn sidecar trong pod hoặc daemon trên node; nhận telemetry từ workload tại cùng máy hoặc cụm | Cần giảm số kết nối từ ứng dụng đến gateway, thu thập thêm telemetry của máy/node hoặc xử lý bước đầu gần nguồn |
| Gateway | Một nhóm Collector chạy như dịch vụ độc lập; nhiều ứng dụng hoặc agent gửi dữ liệu đến nhóm này | Cần định tuyến tập trung, quản lý credentials, chia tải, tail sampling hoặc xuất đến nhiều backend |

~~~mermaid
flowchart TB
    subgraph Workloads["Các workload"]
      A["order-service"] --> CA["Collector agent"]
      B["inventory-service"] --> CB["Collector agent"]
      C["payment-service"] --> CC["Collector agent"]
    end
    CA --> G["Collector gateway"]
    CB --> G
    CC --> G
    G --> T["Trace backend"]
    G --> M["Metrics backend"]
    G --> L["Logs backend"]
~~~

Agent có thể chuyển tiếp telemetry đến gateway để gateway thực hiện chính sách tập trung. Với tail sampling, các spans của cùng một trace phải được định tuyến đến cùng một bộ xử lý lấy mẫu; vì vậy cần thiết kế routing hoặc load balancing theo trace ID, đồng thời dự trù bộ nhớ và thời gian chờ cho các spans đến muộn. Nếu mỗi span của một trace đi đến một gateway khác nhau, quyết định sampling có thể thiếu dữ liệu và tạo kết quả không nhất quán.

Gateway tập trung cần được triển khai có dự phòng, giám sát và mở rộng theo tải. Một Collector đơn lẻ trở thành điểm lỗi và điểm nghẽn mới. Với nhiều replica, cần kiểm tra cách phân phối kết nối, affinity theo trace khi dùng tail sampling, khả năng xử lý khi một replica mất và cấu hình queue của từng replica.

## So sánh trực tiếp và qua Collector

| Tiêu chí | Xuất trực tiếp | Xuất qua Collector |
|---|---|---|
| Số chặng truyền | Ít hơn, ứng dụng kết nối backend | Thêm một chặng đến Collector trước backend |
| Cấu hình ứng dụng | Mỗi ứng dụng biết endpoint và thông tin xác thực của backend | Ứng dụng chủ yếu biết endpoint OTLP của Collector |
| Thay backend | Có thể phải đổi cấu hình ở nhiều ứng dụng | Thường đổi exporter ở Collector |
| Xử lý tập trung | Phụ thuộc khả năng của backend và SDK | Có thể áp dụng processor, routing và chính sách chung |
| Gửi nhiều đích | Ứng dụng cần cấu hình nhiều exporter hoặc cơ chế tương ứng | Collector có thể fan-out theo pipeline và exporter |
| Bảo mật mạng | Ứng dụng cần quyền kết nối trực tiếp đến backend | Có thể giới hạn backend chỉ nhận kết nối từ Collector |
| Hàng đợi và retry | Chủ yếu dựa vào exporter và bộ đệm trong ứng dụng | Có thể quản lý retry, sending queue và persistent storage tại Collector |
| Thành phần phải vận hành | Ít thành phần hơn | Phải triển khai, nâng cấp, mở rộng và giám sát Collector |
| Tail sampling và biến đổi | Khả năng tại SDK hoặc backend có giới hạn theo sản phẩm | Có thể thực hiện ở Collector với pipeline và tài nguyên phù hợp |

Collector tạo thêm một điểm phụ thuộc nên cần tính đến tính sẵn sàng. Nếu ứng dụng không kết nối được Collector, exporter phía ứng dụng vẫn chỉ có bộ đệm và retry hữu hạn. Vì vậy, đặt Collector vào giữa không tự động làm telemetry không mất dữ liệu. Cần xác định mức chấp nhận mất dữ liệu, thời gian backend có thể ngừng nhận, dung lượng queue, chính sách retry và hành vi khi queue đầy.

## Chọn kiến trúc theo nhu cầu

Xuất trực tiếp thường hợp lý khi số ứng dụng còn ít, chỉ có một backend nhận OTLP, endpoint có thể truy cập an toàn từ ứng dụng, không cần lọc hoặc định tuyến phức tạp và nhóm phát triển muốn giảm số thành phần phải vận hành. Đây cũng có thể là lựa chọn phù hợp cho thử nghiệm ban đầu hoặc một dịch vụ độc lập.

Xuất qua Collector phù hợp hơn khi có nhiều dịch vụ, nhiều backend hoặc yêu cầu quản lý tập trung. Các dấu hiệu thường gặp gồm:

- Backend nằm trong mạng riêng và không muốn mở quyền truy cập từ mọi workload.
- Cần thay backend, chuyển nhà cung cấp hoặc gửi telemetry đến nhiều đích mà không sửa từng ứng dụng.
- Cần lọc dữ liệu nhạy cảm, chuẩn hóa resource attributes, giới hạn cardinality hoặc áp dụng chính sách sampling thống nhất.
- Cần tail sampling để giữ trace có lỗi hoặc độ trễ cao sau khi đã quan sát nhiều spans.
- Cần tập trung credentials, TLS, retry, queue, routing và kiểm soát chi phí.
- Cần tiếp nhận telemetry từ nhiều loại workload, không chỉ Java/Spring Boot.

Không phải hệ thống nào cũng cần triển khai đầy đủ agent và gateway ngay từ đầu. Có thể bắt đầu bằng một Collector gateway có dự phòng, sau đó thêm agent khi cần thu thập dữ liệu tại node hoặc giảm kết nối trực tiếp từ workload. Quyết định nên dựa trên yêu cầu vận hành thực tế và năng lực đội ngũ, vì mỗi tầng mới đều cần tài nguyên, cập nhật phiên bản và giám sát.

## Ví dụ áp dụng cho hệ thống đơn hàng

Giả sử order-service, inventory-service và payment-service đều chạy Spring Boot. Ban đầu, cả ba dịch vụ xuất traces và metrics trực tiếp đến cùng một backend OTLP. Cách này dễ triển khai, nhưng khi nhóm vận hành muốn gửi traces đến một hệ thống, metrics đến hệ thống khác và loại bỏ thuộc tính chứa dữ liệu nhạy cảm, cấu hình phải thay đổi trên từng dịch vụ hoặc phụ thuộc khả năng của backend.

Khi chuyển sang Collector, ba ứng dụng cùng gửi OTLP đến endpoint Collector. Collector nhận traces, metrics và logs, áp dụng memory limiter và batch, lọc thuộc tính không được phép xuất, rồi định tuyến từng tín hiệu đến backend tương ứng. Nếu cần giữ trace có lỗi hoặc độ trễ cao, gateway có thể thực hiện tail sampling sau khi các spans của cùng trace được gom đúng cách.

Người vận hành theo dõi sức khỏe Collector, lượng dữ liệu nhận/gửi, lỗi export, độ dài queue và mức sử dụng CPU/bộ nhớ. Khi backend bảo trì, queue và retry có thể hấp thụ một phần gián đoạn theo giới hạn đã đặt. Sau khi backend hoạt động lại, Collector tiếp tục gửi phần dữ liệu còn trong queue. Nếu thời gian gián đoạn vượt khả năng lưu hàng đợi hoặc dung lượng đầy, hệ thống vẫn có thể mất dữ liệu; cảnh báo phải giúp phát hiện tình trạng này sớm.

## Di chuyển từ xuất trực tiếp sang Collector

Việc chuyển đổi nên thực hiện từng bước để so sánh dữ liệu và hạn chế khoảng trống quan sát:

1. **Kiểm tra backend và workload:** xác nhận backend hiện nhận được những tín hiệu nào, endpoint OTLP đang dùng, service.name và resource attributes có nhất quán không.
2. **Triển khai Collector thử nghiệm:** bật receiver OTLP, pipeline cần thiết, exporter đến backend hiện tại và health check. Cấu hình TLS/xác thực phù hợp với môi trường.
3. **Chuyển một workload canary:** đổi endpoint của một dịch vụ sang Collector, giữ nguyên service identity, instrumentation và sampling ban đầu để có thể so sánh.
4. **Đối chiếu dữ liệu:** kiểm tra số lượng traces, metrics, logs, thuộc tính, trace context, độ trễ ingest, lỗi export và dashboard. Lưu ý các khác biệt do sampling hoặc batch.
5. **Mở rộng theo nhóm dịch vụ:** cập nhật cấu hình các workload theo từng đợt, theo dõi Collector và backend sau mỗi đợt.
6. **Bật chính sách tập trung:** sau khi đường truyền ổn định mới thêm lọc, biến đổi, tail sampling, fan-out hoặc queue bền vững; thay đổi từng nhóm chính sách để dễ xác định nguyên nhân khi dữ liệu sai lệch.
7. **Dọn cấu hình cũ:** gỡ endpoint và credentials không còn dùng khỏi ứng dụng, cập nhật tài liệu vận hành và quy trình xử lý sự cố.

Trong giai đoạn chuyển đổi, tránh để cùng một ứng dụng gửi trùng một tín hiệu trực tiếp và qua Collector trong thời gian dài, vì backend có thể ghi nhận dữ liệu trùng, tăng chi phí và làm sai số liệu. Nếu cần chạy song song để so sánh, hãy giới hạn thời gian và nhận diện rõ nguồn dữ liệu.

## Bảo mật, độ tin cậy và vận hành

Đường truyền trực tiếp và đường truyền qua Collector đều cần TLS, xác thực, phân quyền và kiểm soát mạng. Với Collector, có thể tập trung credential của backend tại tầng gateway để ứng dụng không phải giữ secret của nhiều hệ thống đích. Tuy nhiên, endpoint nhận OTLP của Collector cũng cần xác thực và giới hạn nguồn gửi; không nên để receiver mở công khai mà không có biện pháp bảo vệ.

Telemetry có thể chứa URL, thuộc tính request, thông tin người dùng hoặc dữ liệu nghiệp vụ. Cần xác định dữ liệu nào được phép xuất, loại bỏ hoặc che trường nhạy cảm trước khi dữ liệu rời khỏi ranh giới tin cậy, và giới hạn quyền truy cập backend. Không nên dùng user ID, order ID hay giá trị biến thiên cao làm nhãn metric vì có thể tạo cardinality lớn và tăng chi phí lưu trữ.

Khi dùng Collector, cần giám sát tối thiểu:

- Tỷ lệ receiver nhận dữ liệu và exporter gửi thành công.
- Số lần retry, lỗi gửi, số phần tử bị loại bỏ và trạng thái queue.
- CPU, bộ nhớ, dung lượng đĩa và số kết nối đang mở.
- Độ trễ từ lúc ứng dụng phát dữ liệu đến lúc backend truy vấn được.
- Tình trạng receiver, processor, exporter và các endpoint health check.

Đặt batch size, memory limit, queue capacity và retry theo lưu lượng đo được. Queue quá nhỏ có thể đầy trong đợt backend gián đoạn; queue quá lớn có thể tiêu thụ hết bộ nhớ hoặc đĩa. Nếu dùng persistent queue, phải kiểm tra storage còn dung lượng, quyền ghi, vòng đời dữ liệu và hành vi khi node mất hoàn toàn. Cần có cảnh báo cho Collector và kiểm thử tình huống backend chậm hoặc ngừng nhận.

## Danh sách kiểm tra trước khi đưa vào production

- Xác nhận backend hỗ trợ OTLP và đúng giao thức, endpoint cho từng tín hiệu.
- Chuẩn hóa service.name, service.namespace, service.version và deployment environment.
- Kiểm tra traces, metrics, logs được gửi đúng pipeline và truy vấn được ở backend.
- Với Collector, xác minh receiver, processor và exporter đều có trong bản phân phối đang triển khai.
- Cấu hình TLS, xác thực, phân quyền và giới hạn truy cập cho cả endpoint ứng dụng và Collector.
- Đặt sampling, lọc dữ liệu nhạy cảm, giới hạn cardinality và retention theo yêu cầu.
- Xác định hành vi khi backend hoặc Collector mất kết nối, bao gồm retry, queue, dung lượng và cảnh báo.
- Triển khai Collector có dự phòng và khả năng mở rộng phù hợp với tải; kiểm tra routing theo trace khi dùng tail sampling.
- Kiểm thử canary, so sánh dữ liệu và cập nhật quy trình vận hành trước khi chuyển toàn bộ workload.

Xuất trực tiếp giúp kiến trúc gọn và dễ bắt đầu khi ứng dụng có thể kết nối an toàn đến một backend OTLP. Xuất qua Collector bổ sung một lớp quản lý luồng dữ liệu, cho phép chuẩn hóa, lọc, định tuyến, sampling và quản lý giao nhận tập trung. Lựa chọn phù hợp phụ thuộc vào số lượng dịch vụ, yêu cầu bảo mật, số backend, mức độ xử lý telemetry và khả năng vận hành hạ tầng. Dù chọn cách nào, cần kiểm chứng toàn bộ đường đi từ exporter trong ứng dụng đến dữ liệu có thể truy vấn ở backend.
