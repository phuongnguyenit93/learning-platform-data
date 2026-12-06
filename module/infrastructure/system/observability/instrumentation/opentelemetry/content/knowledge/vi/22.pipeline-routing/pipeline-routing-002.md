# Gửi một tín hiệu tới nhiều exporter

OpenTelemetry Collector có thể chuyển cùng một luồng telemetry tới nhiều đích nhận. Ví dụ, traces từ ứng dụng Java/Spring Boot có thể được gửi đồng thời tới backend truy vấn trực tiếp và kho lưu trữ dài hạn; metrics có thể đi tới hệ thống giám sát chính và một đích phân tích; logs có thể được chuyển tới hai nền tảng lưu trữ theo yêu cầu vận hành. Trong Collector, cách đơn giản nhất để thực hiện fan-out là khai báo nhiều exporter trong danh sách `exporters` của cùng một signal pipeline.

Fan-out giúp tách ứng dụng khỏi số lượng backend và tập trung việc định tuyến ở Collector. Tuy nhiên, mỗi nhánh tạo thêm lưu lượng, chi phí và một điểm có thể lỗi. Cần hiểu dữ liệu được nhân bản ở đâu, exporter nào nhận loại signal nào, điều gì xảy ra khi một đích chậm hoặc ngừng hoạt động và cách tránh gửi cùng dữ liệu hai lần tới một backend.

## 1. Fan-out là gì?

Fan-out là việc một luồng dữ liệu đầu vào được chuyển tới nhiều nhánh đầu ra. Với Collector, một pipeline có thể tham chiếu một receiver, một chuỗi processor và nhiều exporter. Sau khi dữ liệu đi qua các processor, Collector chuyển cùng luồng dữ liệu tới các exporter đã khai báo.

```mermaid
flowchart LR
    A[Java / Spring Boot] -->|OTLP traces| B[OTLP receiver]
    B --> C[Processors]
    C --> D{Fan-out}
    D --> E[Exporter primary]
    D --> F[Exporter archive]
    E --> G[Backend truy vấn]
    F --> H[Kho lưu trữ dài hạn]
```

Ví dụ, một request tạo ra một trace. Collector nhận trace đó một lần, xử lý qua processor chung rồi gửi tới cả exporter `primary` và `archive`. Ứng dụng chỉ cần gửi telemetry tới Collector; nó không cần biết có bao nhiêu backend ở phía sau.

Fan-out không có nghĩa là hai exporter chia đôi dữ liệu. Trong cấu hình một pipeline với hai exporter, mục đích thông thường là mỗi exporter nhận bản dữ liệu của pipeline để chuyển tới đích riêng. Nếu muốn phân chia dữ liệu theo điều kiện, chẳng hạn một nhóm trace tới backend A và nhóm khác tới backend B, cần dùng filter/routing hoặc các pipeline được thiết kế theo điều kiện đó thay vì hiểu danh sách exporter như cơ chế chia tải.

## 2. Khai báo nhiều exporter trong một pipeline

Mỗi exporter cần có cấu hình riêng ở mục `exporters` cấp cao nhất. Sau đó, liệt kê các component ID trong `service.pipelines.<signal>.exporters`.

Ví dụ gửi traces tới hai backend OTLP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 2s
    send_batch_size: 512
    send_batch_max_size: 1024

exporters:
  otlp/primary:
    endpoint: traces-primary:4317
    tls:
      insecure: true
  otlp/archive:
    endpoint: traces-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/primary, otlp/archive]
```

`otlp/primary` và `otlp/archive` là hai exporter instance khác nhau, mỗi instance có endpoint riêng. Danh sách exporter trong pipeline traces chứa cả hai ID, nên dữ liệu traces sau processor được chuyển tới hai nhánh.

Các địa chỉ và `insecure: true` chỉ minh họa cho môi trường thử nghiệm. Production cần cấu hình TLS, xác thực và network policy phù hợp cho từng đích. Nếu hai backend dùng credential hoặc CA khác nhau, cấu hình riêng trên từng exporter.

## 3. Component ID phải duy nhất và đúng loại

Collector định danh component bằng `type` hoặc `type/name`. Ví dụ:

| Component ID | Ý nghĩa |
|---|---|
| `otlp/primary` | OTLP exporter gửi tới backend chính |
| `otlp/archive` | OTLP exporter gửi tới kho lưu trữ |
| `debug/inspect` | Debug exporter dùng để quan sát dữ liệu |
| `prometheus/metrics` | Prometheus exporter instance cho metrics |

Phần trước dấu `/` xác định loại component; phần sau là tên instance. Mỗi ID phải được khai báo ở phần `exporters` và tham chiếu đúng trong pipeline. Không thể tham chiếu `otlp/archvie` nếu ID đã khai báo là `otlp/archive`.

Exporter cũng phải hỗ trợ signal của pipeline. Một exporter traces không thể được thêm vào metrics pipeline chỉ vì nó dùng cùng giao thức OTLP. Nếu dùng một loại exporter cho nhiều signal, kiểm tra component đó có hỗ trợ từng signal và khai báo đúng instance/configuration.

## 4. Fan-out traces, metrics và logs

Mỗi signal có thể có nhiều exporter riêng. Một cấu hình đầy đủ có thể gửi traces, metrics và logs tới hai hệ thống telemetry:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 2s

exporters:
  otlp/primary:
    endpoint: telemetry-primary:4317
    tls:
      insecure: true
  otlp/secondary:
    endpoint: telemetry-secondary:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/primary, otlp/secondary]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/primary, otlp/secondary]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/primary, otlp/secondary]
```

Ví dụ giả định cả hai OTLP exporter instance và backend đều hỗ trợ ba signal. Nếu backend chỉ hỗ trợ traces hoặc metrics, không thêm exporter đó vào pipeline signal không được hỗ trợ. Trong thực tế, có thể dùng exporter riêng cho từng signal và từng đích để kiểm soát endpoint, protocol và authentication rõ ràng hơn.

Không phải mọi ứng dụng đều gửi đủ ba signal. Pipeline Collector chỉ xử lý dữ liệu thực sự được receiver nhận; khai báo `logs` pipeline không tự tạo log record nếu ứng dụng không export logs hoặc Collector không có receiver đọc log.

## 5. Processor chung được chạy trước khi fan-out

Trong một pipeline, các processor được khai báo trong danh sách `processors` xử lý dữ liệu trước khi chuyển tới exporter. Vì vậy, khi một pipeline có nhiều exporter, các nhánh thường nhận dữ liệu đã qua cùng chuỗi processor.

Ví dụ, nếu Collector xóa `user.email` trước batch rồi gửi tới hai backend, cả hai nhánh đều nhận dữ liệu đã xóa attribute đó:

```yaml
processors:
  attributes/redact:
    actions:
      - key: user.email
        action: delete
  batch:
    timeout: 1s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/redact, batch]
      exporters: [otlp/primary, otlp/archive]
```

Đây là lựa chọn phù hợp khi chính sách xử lý giống nhau cho mọi đích. Nếu backend archive được phép giữ một số thuộc tính nội bộ còn backend truy vấn không được phép nhận chúng, không thể đặt một processor chung để vừa giữ vừa xóa khác nhau cho hai nhánh. Cần tách thành các pipeline có chuỗi processor riêng hoặc thiết kế routing/transform phù hợp.

## 6. Khi mỗi nhánh cần xử lý khác nhau

Nếu mỗi backend cần dữ liệu khác nhau, có thể tạo nhiều pipeline cùng signal và dùng chung receiver. Mỗi pipeline có processor và exporter riêng:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch/primary:
    timeout: 1s
  attributes/archive:
    actions:
      - key: archive.retention_class
        value: long_term
        action: upsert
  batch/archive:
    timeout: 5s

exporters:
  otlp/primary:
    endpoint: traces-primary:4317
    tls:
      insecure: true
  otlp/archive:
    endpoint: traces-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces/primary:
      receivers: [otlp]
      processors: [batch/primary]
      exporters: [otlp/primary]
    traces/archive:
      receivers: [otlp]
      processors: [attributes/archive, batch/archive]
      exporters: [otlp/archive]
```

Ở đây cùng receiver đưa dữ liệu vào hai pipeline traces. Nhánh primary dùng batch riêng; nhánh archive thêm thuộc tính và dùng batch khác. Đây là fan-out ở mức pipeline, phù hợp khi cần xử lý khác nhau trước khi xuất.

Khi receiver được tham chiếu trong nhiều pipeline, cần tính đến việc cùng dữ liệu được chuyển vào từng pipeline. Nếu hai pipeline cùng export vào một backend và cùng tenant, dữ liệu có thể bị lưu trùng. Tách pipeline không tự động có nghĩa là chia dữ liệu; nó thường tạo thêm một đường xử lý cho cùng luồng đầu vào.

## 7. Phân biệt fan-out với load balancing

Fan-out gửi một bản dữ liệu tới nhiều đích để phục vụ các mục tiêu song song. Load balancing phân phối các phần tử hoặc request giữa nhiều đích để chia tải. Hai mục tiêu khác nhau:

| Mục tiêu | Fan-out | Load balancing |
|---|---|---|
| Mỗi dữ liệu đầu vào | Gửi tới mọi nhánh đã cấu hình | Thường được gửi tới một nhánh được chọn |
| Mục đích | Sao chép, lưu trữ hoặc phân tích song song | Chia tải và tăng năng lực xử lý |
| Chi phí | Tăng theo số nhánh nhận | Phân bổ tải giữa các đích |
| Rủi ro | Duplicate nếu các nhánh cùng ghi một đích | Phân phối không đều hoặc mất cân bằng |

Nếu cần gửi mọi trace tới backend truy vấn và archive, dùng fan-out. Nếu có ba endpoint tương đương và muốn chia tải giữa chúng, dùng cơ chế load balancing/exporter phù hợp với kiến trúc Collector thay vì liệt kê ba exporter trong cùng pipeline, vì danh sách đó mang ý nghĩa gửi tới cả ba.

## 8. Nhiều exporter không tạo bảo đảm giao dịch nguyên tử

Hai exporter độc lập không tạo thành một giao dịch hai pha. Không có bảo đảm rằng hoặc cả hai backend nhận dữ liệu, hoặc không backend nào nhận. Một nhánh có thể thành công trong khi nhánh kia lỗi, timeout hoặc bị từ chối.

Ví dụ:

- Backend primary nhận trace và trả thành công.
- Backend archive đang bảo trì và từ chối request.
- Collector ghi nhận lỗi ở nhánh archive; dữ liệu có thể được retry theo cấu hình exporter/queue, hoặc bị mất nếu retry/queue không còn khả năng tiếp tục.

Không nên suy luận từ dashboard primary rằng archive cũng đã nhận đủ dữ liệu. Cần quan sát từng exporter branch và xác minh tại từng backend.

Hành vi retry, queue và báo lỗi cụ thể phụ thuộc exporter, exporter helper, phiên bản Collector và cấu hình. Một nhánh lỗi không biến fan-out thành cơ chế rollback nhánh đã thành công. Hãy thiết kế kiểm tra tính đầy đủ ở từng đích nếu dữ liệu có yêu cầu lưu trữ hoặc tuân thủ quan trọng.

## 9. Queue, retry và backpressure của từng nhánh

Exporter có thể sử dụng sending queue và retry theo cấu hình/component hỗ trợ. Trong fan-out, mỗi nhánh có endpoint, tốc độ ingest, timeout và tình trạng sẵn sàng riêng. Một backend chậm có thể làm queue của nhánh đó tăng dù nhánh khác vẫn hoạt động tốt.

Các yếu tố cần theo dõi:

- Queue occupancy và capacity của từng exporter.
- Export request rate, latency, retry và failed requests theo từng đích.
- Số phần tử bị drop khi queue đầy hoặc retry hết hạn.
- CPU, memory và network của Collector.
- Kích thước payload gửi tới từng backend.
- Tỷ lệ dữ liệu thực tế xuất hiện ở từng đích.

Nếu một nhánh chậm kéo dài, cần quyết định có tiếp tục giữ dữ liệu, giảm tải, tạm ngắt nhánh hay chấp nhận mất dữ liệu theo chính sách. Queue trong bộ nhớ có thể mất dữ liệu khi Collector restart; persistent queue cần storage và cấu hình riêng, đồng thời phải đánh giá độ bền, duplicate và dung lượng đĩa.

Không tăng queue vô hạn để che backend không đủ năng lực. Queue lớn hơn có thể trì hoãn thời điểm đầy nhưng cũng tăng memory/disk use và thời gian dữ liệu nằm chờ.

## 10. Tác động tài nguyên khi thêm exporter

Mỗi exporter bổ sung thêm công việc mã hóa, network request, authentication, retry và theo dõi trạng thái. Nếu gửi cùng một trace tới ba backend, lưu lượng outbound có thể gần gấp ba so với một backend, chưa tính khác biệt nén và payload.

Ví dụ ước lượng đơn giản: nếu một pipeline nhận 20 MB telemetry mỗi giây và fan-out tới hai backend, tổng dữ liệu logic cần chuyển ra có thể xấp xỉ 40 MB/giây trước khi tính compression, protocol overhead và retry. Collector cần đủ network, CPU và khả năng xử lý để duy trì cả hai nhánh.

Khi thêm exporter, cần đánh giá:

- Network egress và băng thông giữa Collector với từng backend.
- CPU serialize/compress và TLS handshake.
- Bộ nhớ cho batch và sending queue.
- Disk nếu dùng persistent queue.
- Export latency và timeout riêng từng đích.
- Chi phí ingest, lưu trữ và truy vấn ở backend.
- Hệ quả của retry khi một backend bị chậm.

Thêm một nhánh không chỉ là thêm một dòng YAML. Cần kiểm thử tải khi tất cả nhánh hoạt động và khi một nhánh lỗi.

## 11. Tránh gửi duplicate tới cùng backend

Duplicate có thể xảy ra nếu cùng dữ liệu được gửi tới cùng backend qua nhiều đường:

- Hai exporter instance trỏ tới cùng endpoint/tenant.
- Một pipeline fan-out tới primary và archive nhưng hai endpoint thực tế cùng ghi một hệ thống.
- Cùng receiver được đưa vào hai pipeline, cả hai cùng export tới một đích.
- Ứng dụng gửi trực tiếp tới backend và đồng thời gửi qua Collector tới chính backend đó.
- Retry sau lỗi phản hồi không rõ backend đã nhận hay chưa.

Trước khi thêm exporter, ghi rõ đích vật lý, tenant/project, dataset và retention policy. Hai hostname khác nhau có thể cùng ghi vào một tenant; hai endpoint giống nhau cũng có thể dùng namespace khác nhau. Kiểm tra tại backend bằng trace ID, metric identity hoặc log event ID trong môi trường thử nghiệm.

Không dựa vào việc exporter có tên khác nhau để kết luận dữ liệu không trùng. Component ID chỉ phân biệt cấu hình trong Collector; nó không tạo namespace mới ở backend.

## 12. Resource và attributes giữa các nhánh

Với một pipeline và processor chung, các exporter thường nhận cùng Resource và data point/span/log attributes sau xử lý. Điều này giúp các backend có cùng `service.name`, `service.version`, `service.instance.id`, trace ID và metric dimensions.

Nếu các backend có yêu cầu metadata khác nhau, cần xác định liệu có nên sửa dữ liệu theo từng nhánh hay không. Ví dụ, một backend nội bộ có thể cần thêm `export.destination=archive`; backend bên ngoài không nên nhận thuộc tính nội bộ đó. Hãy dùng pipeline riêng và processor riêng nếu cần biến đổi theo đích.

Không sửa `service.name` chỉ để phân biệt exporter. Resource mô tả service phát telemetry; tên backend/đích xuất là thông tin routing khác. Nếu cần theo dõi nhánh, dùng metrics/logs nội bộ của Collector hoặc metadata có chủ đích, không làm sai identity của nguồn.

## 13. Bảo mật và dữ liệu nhạy cảm

Fan-out làm tăng số hệ thống nhận dữ liệu, vì vậy cần xem xét quyền truy cập và chính sách dữ liệu cho từng backend. Một đích archive có thể có thời gian lưu dài hơn; một backend bên ngoài có thể có vùng lưu trữ hoặc người dùng truy cập khác.

Trước khi thêm nhánh:

- Xác định loại dữ liệu nào được phép gửi tới backend đó.
- Xóa hoặc làm mờ thuộc tính nhạy cảm trước khi fan-out nếu tất cả đích đều phải tuân thủ cùng chính sách.
- Nếu chính sách khác nhau theo backend, tách pipeline và áp dụng redaction/filter riêng trước exporter.
- Dùng TLS và credential riêng cho từng đích.
- Giới hạn quyền đọc secret và cấu hình endpoint.
- Không gửi payload, token hoặc thông tin cá nhân vào debug exporter ở production.
- Kiểm tra retention, residency và quyền truy cập ở từng backend.

Nếu cần redaction khác nhau, processor chung trước fan-out không đủ. Cần branch-specific pipeline để dữ liệu được xử lý đúng trước khi tới từng đích. Không gửi dữ liệu nhạy cảm tới mọi backend rồi trông chờ backend tự loại bỏ.

## 14. Fan-out có chọn lọc

Không phải lúc nào cũng cần gửi toàn bộ dữ liệu tới tất cả exporter. Có thể cần gửi traces lỗi tới kho điều tra, còn traces bình thường chỉ tới backend chính; hoặc chỉ gửi một nhóm metrics tới hệ thống archive. Khi đó cần filter hoặc routing dựa trên thuộc tính và chính sách rõ ràng.

Các cách tiếp cận:

- Dùng filter processor để loại bỏ dữ liệu không cần thiết trước một pipeline.
- Tạo nhiều pipeline cùng signal với processor riêng để mỗi nhánh nhận dữ liệu theo chính sách.
- Dùng routing connector/component phù hợp với phiên bản Collector để phân phối theo điều kiện.
- Thực hiện sampling trước hoặc tại Collector theo mục tiêu, nhưng phải hiểu tác động tới trace completeness.

Danh sách nhiều exporter trong cùng pipeline là fan-out không điều kiện: mọi dữ liệu đi qua pipeline được gửi tới các exporter đó. Nếu cần điều kiện, phải cấu hình component routing/filter tương ứng. Không dùng nhiều exporter trong một list như thể đó là danh sách backend để load balance hoặc rule engine.

## 15. Ví dụ: traces tới backend truy vấn và archive

Một dịch vụ Spring Boot gửi OTLP tới Collector. Collector chuẩn hóa Resource/attributes chung, gom batch rồi gửi traces tới hai đích:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  attributes/common:
    actions:
      - key: telemetry.pipeline
        value: application-traces
        action: upsert
  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024

exporters:
  otlp/query:
    endpoint: traces-query:4317
    tls:
      insecure: true
  otlp/archive:
    endpoint: traces-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/common, batch]
      exporters: [otlp/query, otlp/archive]
```

Ứng dụng cấu hình OTLP HTTP Protobuf tới Collector:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Collector nhận HTTP Protobuf ở cổng `4318` và xuất OTLP gRPC tới hai backend ở cổng `4317`. Cấu hình `insecure: true` chỉ minh họa môi trường thử nghiệm; production cần TLS và xác thực riêng. Cả hai backend nhận cùng traces sau processor chung.

## 16. Ví dụ: một signal tới hai exporter khác loại

Một pipeline metrics có thể gửi tới hai exporter khác loại nếu cả hai hỗ trợ metrics. Ví dụ gửi metrics tới một OTLP backend và một Prometheus exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:
    timeout: 5s

exporters:
  otlp/metrics_backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: true
  prometheus/metrics:
    endpoint: 0.0.0.0:9464

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/metrics_backend, prometheus/metrics]
```

OTLP exporter gửi metric data tới backend; Prometheus exporter expose endpoint để Prometheus scrape. Đây là hai cách phân phối khác nhau cho cùng một luồng metrics. Cần kiểm tra Prometheus exporter của Collector distribution đang dùng và quy tắc chuyển đổi tên/unit/temporality của phiên bản đó. Không giả định metric name và histogram representation sẽ giống hệt OTLP.

## 17. Kiểm thử từng nhánh exporter

Sau khi cấu hình fan-out, xác minh mỗi nhánh độc lập. Không chỉ kiểm tra một backend.

Quy trình kiểm thử:

1. Gửi một trace có trace ID biết trước từ ứng dụng Java/Spring Boot.
2. Xác nhận Collector nhận trace qua receiver.
3. Kiểm tra debug output hoặc telemetry nội bộ để xác nhận dữ liệu qua processor chung.
4. Truy vấn backend primary và xác nhận trace ID xuất hiện đúng một lần theo semantics backend.
5. Truy vấn backend archive và xác nhận cùng trace ID xuất hiện.
6. So sánh Resource, attributes, events, links và timestamps giữa hai đích.
7. Ngắt một backend trong môi trường thử nghiệm; quan sát nhánh còn lại, lỗi export, retry và queue.
8. Khôi phục backend lỗi và xác nhận dữ liệu có được retry hay phần bị mất cần được ghi nhận.
9. Kiểm tra trường hợp hai exporter vô tình trỏ cùng tenant để phát hiện duplicate.
10. Đo CPU, memory, network egress và export latency khi cả hai nhánh hoạt động.

Với metrics, dùng một tập measurement có count/sum biết trước và xác nhận từng backend nhận đúng kiểu, unit và temporality. Với logs, gửi một log marker duy nhất và kiểm tra số bản ghi ở mỗi đích. Nếu backend chuyển đổi định dạng, so sánh semantics thay vì chỉ so tên field.

## 18. Theo dõi sức khỏe từng nhánh

Mỗi exporter cần có cách giám sát riêng. Các tín hiệu vận hành nên bao gồm:

- Export success/failure theo exporter instance.
- Request latency và số lần retry.
- Queue size, queue capacity và số phần tử bị drop.
- Số liệu receiver accepted/refused.
- Bộ nhớ Collector và tình trạng memory limiter.
- Network egress theo đích.
- Độ trễ từ thời điểm nhận tới thời điểm backend truy vấn được dữ liệu.

Tên internal metrics của Collector có thể thay đổi theo phiên bản và distribution. Hãy kiểm tra telemetry nội bộ của binary đang chạy và gắn nhãn/Resource đủ để phân biệt exporter branch. Không đưa credential hoặc dữ liệu nhạy cảm vào label.

Nếu một backend có SLA khác, đặt alert riêng cho nhánh đó. Không dùng trạng thái thành công của primary để suy ra archive đang khỏe.

## 19. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chỉ một backend nhận được dữ liệu | Exporter ID sai, exporter không hỗ trợ signal hoặc endpoint lỗi | Kiểm tra component ID, exporter logs và endpoint của từng nhánh |
| Cả hai backend đều nhận dữ liệu hai lần | Hai pipeline hoặc exporter path cùng ghi một đích | Vẽ lại routing, kiểm tra tenant/dataset và trace ID |
| Primary hoạt động, archive bị trễ | Archive backend chậm, queue đầy hoặc retry kéo dài | Kiểm tra queue, retry, export latency và capacity archive |
| Một exporter làm tăng memory Collector | Queue/buffer của nhánh chậm tăng | Đặt giới hạn queue, persistent storage phù hợp và backpressure policy |
| Hai backend có Resource khác nhau ngoài dự kiến | Dùng pipeline/processor riêng hoặc mapping khác nhau | So sánh Resource và processor chain từng nhánh |
| Archive thiếu attribute | Processor chung đã xóa hoặc transform trước fan-out | Dùng pipeline riêng nếu chính sách cần dữ liệu khác nhau |
| Backend nhận sai histogram/name | Exporter chuyển đổi OTLP sang định dạng khác | Kiểm tra mapping, temporality, unit và native histogram support |
| Dữ liệu mất khi một backend ngừng lâu | Queue không đủ hoặc retry hết hạn | Đánh giá persistent queue, capacity và retention |
| Băng thông tăng mạnh sau thêm exporter | Fan-out nhân lưu lượng outbound | Ước lượng bytes/s, đo egress và đánh giá lại số đích |
| Một nhánh không có alert nhưng dữ liệu đã mất | Chỉ giám sát backend chính | Tạo health/lag/error monitoring cho từng exporter |

## 20. Checklist trước production

- [ ] Mỗi exporter instance có component ID duy nhất và được khai báo đầy đủ.
- [ ] Mỗi exporter hỗ trợ signal của pipeline.
- [ ] Danh sách exporter biểu diễn fan-out có chủ đích, không bị hiểu nhầm là load balancing.
- [ ] Đã xác định mỗi nhánh ghi tới backend, tenant và dataset nào.
- [ ] Processor chung chỉ áp dụng biến đổi đúng cho mọi đích.
- [ ] Nếu cần xử lý khác nhau, đã tách pipeline/processor theo nhánh.
- [ ] TLS, CA, headers và credential được cấu hình riêng theo đích.
- [ ] Queue, retry, timeout và persistent storage phù hợp với SLA từng backend.
- [ ] Đã đánh giá CPU, memory, network egress và ingest cost khi fan-out.
- [ ] Đã kiểm tra duplicate do nhiều pipeline hoặc nhiều exporter path.
- [ ] Đã xác minh traces/metrics/logs tại từng backend.
- [ ] Có dashboard/alert riêng cho export failure, lag, queue và dropped data từng nhánh.
- [ ] Đã thử tình huống một backend lỗi và khôi phục.
- [ ] Có kế hoạch rollback exporter branch khi cần.

## 21. Nguyên tắc thiết kế

Để gửi một tín hiệu tới nhiều exporter, khai báo từng exporter instance ở top-level và liệt kê tất cả component ID trong `service.pipelines.<signal>.exporters`. Các exporter trong cùng pipeline nhận dữ liệu sau chuỗi processor chung. Cách này phù hợp khi các đích cần cùng một nội dung telemetry; nếu mỗi đích cần filter, redaction hoặc transform khác nhau, hãy tạo các pipeline cùng signal với processor riêng.

Fan-out là sao chép dữ liệu tới nhiều đích, không phải load balancing và cũng không phải giao dịch nguyên tử. Mỗi nhánh có endpoint, TLS, queue, retry, khả năng ingest và trạng thái lỗi riêng. Hãy xác định rõ backend/tenant, tránh nhiều đường cùng ghi một đích, theo dõi từng exporter và kiểm thử cả khi một nhánh ngừng hoạt động. Với thiết kế có ownership và giám sát rõ ràng, Collector có thể phân phối traces, metrics hoặc logs từ ứng dụng Java/Spring Boot tới nhiều hệ thống mà vẫn kiểm soát được tính toàn vẹn, chi phí và độ trễ.
