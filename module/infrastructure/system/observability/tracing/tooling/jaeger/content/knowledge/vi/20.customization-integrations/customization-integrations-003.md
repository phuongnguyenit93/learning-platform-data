# Liên kết từ span đến log, dashboard và công cụ nội bộ

Một trace cho biết request đi qua những dịch vụ nào và mỗi bước mất bao lâu. Log cung cấp chi tiết sự kiện tại thời điểm xử lý. Dashboard cho thấy xu hướng và mức độ ảnh hưởng trên nhiều request. Các công cụ nội bộ như service catalog, trang triển khai, runbook hoặc hệ thống incident bổ sung ngữ cảnh vận hành. Khi các hệ thống này chia sẻ cùng định danh dịch vụ và trace context, người trực có thể đi từ một span đang chậm tới log tương ứng, dashboard của dịch vụ và thông tin triển khai liên quan mà không phải tìm thủ công qua nhiều giao diện.

Jaeger v2 tiếp nhận trace theo OpenTelemetry/OTLP và hiển thị trace, span, thuộc tính cùng quan hệ giữa các span. Việc liên kết sang log, dashboard hoặc công cụ nội bộ cần một hợp đồng dữ liệu nhất quán: trace ID, span ID, service name, môi trường, phiên bản triển khai và các thuộc tính có ích cho điều tra. Jaeger là điểm quan sát trace; khả năng tạo deep link tới hệ thống khác còn phụ thuộc giao diện Jaeger, log backend, dashboard và portal nội bộ đang sử dụng. Vì vậy, hãy thiết kế liên kết dựa trên định danh ổn định và xác nhận URL thực tế của từng công cụ.

## 1. Mục tiêu và mô hình liên kết

Giả sử một request thanh toán đi qua `checkout-api`, `payment-api` và một dịch vụ bên thứ ba. Jaeger cho thấy span gọi `payment-api` mất nhiều thời gian. Người trực cần:

- Mở log phát sinh trong đúng trace hoặc span đó.
- Mở dashboard của `payment-api` trong khoảng thời gian request xảy ra.
- Mở trang service catalog để xem owner, repository và dependency.
- Mở deployment history để biết phiên bản vừa được rollout.
- Mở runbook hoặc incident tool để tiếp tục xử lý theo quy trình.

Các liên kết có thể được tổ chức theo sơ đồ:

```mermaid
flowchart LR
    J[Jaeger trace / span]
    J -->|trace_id, span_id| L[Log search]
    J -->|service, environment, time range| D[Service dashboard]
    J -->|service.name| C[Service catalog]
    J -->|service + version + time| R[Release / deployment history]
    J -->|service + operation| B[Runbook / incident tool]
    L -->|trace context| J
```

Liên kết hai chiều thường hữu ích: từ span mở log; từ log mở lại trace. Từ span mở dashboard hoặc service catalog là liên kết một chiều theo ngữ cảnh. Không phải hệ thống nào cũng hỗ trợ liên kết động trực tiếp; có thể triển khai qua data link của dashboard, URL template, plugin giao diện, hoặc một trang portal nội bộ làm lớp điều hướng.

## 2. Chuẩn hóa định danh giữa trace và log

### 2.1. Trace ID và Span ID là khóa tương quan

Mỗi trace có một Trace ID và mỗi span có một Span ID. Trace ID nối các span thuộc cùng một hành trình xử lý; Span ID giúp xác định đúng một thao tác. Khi ứng dụng ghi log trong lúc một span đang active, log nên mang cả hai giá trị:

| Trường | Ý nghĩa | Định dạng thường gặp |
| --- | --- | --- |
| `trace_id` | Trace chứa sự kiện log | 32 ký tự hex, tương ứng 16 byte |
| `span_id` | Span active khi log được ghi | 16 ký tự hex, tương ứng 8 byte |
| `trace_flags` | Cờ trace context, gồm trạng thái sampled | 2 ký tự hex khi được serialize theo W3C |
| `service.name` | Dịch vụ phát log và span | Tên ổn định như `payment-api` |
| `deployment.environment.name` | Môi trường chạy | `production`, `staging` hoặc tên môi trường đã chuẩn hóa |

OpenTelemetry SDK giữ trace context trong execution context. Log instrumentation hoặc log appender có thể lấy Trace ID và Span ID từ span active và đưa vào structured log. Tên trường trong JSON có thể khác theo logging framework hoặc exporter; nên chuẩn hóa tại ứng dụng hoặc log pipeline về một schema thống nhất như `trace_id`, `span_id`, `trace_flags`, `service.name` và `deployment.environment.name`.

Không tự tạo Trace ID mới cho mỗi dòng log. Dòng log trong cùng một thao tác cần lấy context hiện tại. Nếu không có span active, có thể không có trace ID/span ID; không gán một ID giả vì điều đó tạo liên kết sai.

### 2.2. Ví dụ structured log

Một log JSON có thể trông như sau:

```json
{
  "timestamp": "2026-12-08T15:04:05.123Z",
  "severity": "ERROR",
  "body": "Payment provider request timed out",
  "service.name": "payment-api",
  "deployment.environment.name": "production",
  "service.version": "4.8.2",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01",
  "http.request.method": "POST",
  "http.route": "/payments/{paymentId}",
  "error.type": "TimeoutError"
}
```

Đây là ví dụ schema log đã chuẩn hóa. Hãy giữ nguyên kiểu dữ liệu, tên thuộc tính và cách biểu diễn ID thống nhất giữa ứng dụng, log pipeline và giao diện tìm kiếm. Một số hệ thống log đặt tên trường theo dạng `trace.id`, `span.id` hoặc `traceId`, `spanId`; hãy ánh xạ chúng về một tên canonical ở ingestion hoặc query layer.

### 2.3. Lấy context từ span active

Với OpenTelemetry API trong Python, có thể lấy context từ span hiện tại trước khi ghi log:

```python
from opentelemetry import trace

def current_trace_fields():
    span_context = trace.get_current_span().get_span_context()
    if not span_context.is_valid:
        return {}

    return {
        "trace_id": format(span_context.trace_id, "032x"),
        "span_id": format(span_context.span_id, "016x"),
        "trace_flags": format(int(span_context.trace_flags), "02x"),
    }
```

Hàm trên chỉ tạo các trường tương quan; ứng dụng cần tích hợp kết quả vào structured logger và bảo đảm log được ghi trong context thực thi có span active. Với framework hỗ trợ OpenTelemetry log correlation hoặc logging instrumentation, ưu tiên cơ chế chuẩn của framework để tránh tự duy trì context qua thread, async task hoặc callback.

Với tác vụ nền, message queue hoặc worker, context phải được truyền qua metadata message. Nếu consumer không extract context, log ở worker có thể thiếu trace ID hoặc thuộc một trace khác. Kiểm tra cả producer và consumer khi xây dựng liên kết qua ranh giới bất đồng bộ.

## 3. Tạo liên kết từ span tới log

### 3.1. Điều kiện phía log backend

Để tìm log theo span, log backend phải lưu các trường tương quan dưới dạng có thể lọc hoặc tìm kiếm. Chỉ đưa Trace ID vào phần message dạng text vẫn có thể tìm được trong một số hệ thống, nhưng truy vấn sẽ chậm và khó kiểm soát hơn so với trường structured/indexed.

Hãy xác nhận:

- `trace_id` và `span_id` được parse thành field, không bị gộp vào chuỗi message.
- Kiểu dữ liệu và chữ hoa/chữ thường của hex ID được chuẩn hóa.
- `service.name` và environment dùng cùng quy ước với Resource của span.
- Timestamp của log có timezone rõ ràng và được lưu theo độ chính xác cần thiết.
- Log pipeline không xóa các trường tương quan trong bước parse, redact hoặc enrich.
- Quyền truy cập log được kiểm soát tương tự quyền truy cập trace.

### 3.2. Xây dựng URL tìm log

Mỗi log backend có cách tạo URL tìm kiếm khác nhau. Một liên kết thường cần các tham số:

| Tham số | Mục đích |
| --- | --- |
| Trace ID | Lọc tất cả log trong cùng trace |
| Span ID | Thu hẹp tới log của một span |
| Service | Giới hạn log ở dịch vụ đang xem |
| Environment | Tránh trộn production với staging |
| Time range | Giảm phạm vi tìm kiếm quanh thời điểm span |

Ví dụ URL template mang tính khái niệm:

```text
https://logs.example.internal/search
  ?trace_id={trace_id}
  &span_id={span_id}
  &service={service.name}
  &from={start_time}
  &to={end_time}
```

Đây không phải endpoint chung cho mọi log backend. Hãy thay bằng URL/query syntax được hệ thống log của tổ chức hỗ trợ. Encode từng giá trị query parameter bằng URL encoding; không nối chuỗi đầu vào thô vào URL. Nếu backend hỗ trợ tìm theo Trace ID nhưng không theo Span ID, bỏ tham số span hoặc để người dùng mở kết quả trace rồi lọc tiếp.

### 3.3. Mở log từ giao diện Jaeger

Có nhiều cách tạo liên kết từ một span:

1. Dùng tính năng link hoặc custom link của giao diện nếu release Jaeger đang chạy có hỗ trợ và cấu hình cho phép.
2. Dùng một portal nội bộ nhận Trace ID, Span ID, service và thời gian, sau đó điều hướng tới log backend.
3. Tạo liên kết trong hệ thống quan sát bên ngoài, nơi Jaeger trace được hiển thị cùng log data source.

Không mặc định Jaeger UI tự sinh liên kết tới bất kỳ log backend nào. Kiểm tra khả năng của phiên bản UI, plugin hoặc portal đang triển khai. Nếu UI không hỗ trợ URL template theo span attributes, có thể cung cấp liên kết từ dashboard hoặc trang điều tra nội bộ có quyền truy cập Jaeger và log backend.

## 4. Tạo liên kết từ log trở lại Jaeger trace

Log thường là nơi người vận hành bắt đầu điều tra: một dòng `ERROR`, một request ID hoặc một cảnh báo. Khi log chứa Trace ID, có thể thêm data link mở trace tương ứng.

Một URL Jaeger UI thường có dạng đường dẫn trace theo ID, nhưng base path và route có thể thay đổi khi đặt sau ingress, reverse proxy hoặc giữa các phiên bản. Hãy mở một trace trong UI của release đang chạy, sao chép URL thật và dùng nó làm mẫu. Ví dụ minh họa:

```text
https://jaeger.example.internal/trace/{trace_id}
```

Không hard-code URL minh họa trước khi xác nhận route của deployment. Nếu Jaeger được mount dưới path prefix, link phải giữ prefix đó. Nếu hệ thống có nhiều cluster hoặc tenant, cần đưa environment/cluster vào link để tránh mở trace cùng ID ở sai nơi.

Ví dụ cấu hình data link trong một log viewer có hỗ trợ URL template:

```text
Label: Open trace in Jaeger
URL:   https://jaeger.example.internal/trace/${__value.raw}
Field: trace_id
```

Tên biến `${__value.raw}` chỉ là cú pháp minh họa của một số dashboard/log viewer; thay bằng cú pháp data link thực tế của công cụ. Khi tạo link, kiểm tra trace ID hợp lệ và escape giá trị. Nếu log không có Trace ID, không hiển thị link hoặc điều hướng tới trang tìm kiếm với bộ lọc khác.

## 5. Liên kết từ span tới dashboard

Dashboard giúp trả lời câu hỏi liệu span chậm là một request cá biệt hay phản ánh vấn đề rộng hơn. Khi mở dashboard từ span, nên mang theo ngữ cảnh đủ để dashboard lọc đúng dịch vụ và thời gian.

### 5.1. Các thuộc tính hữu ích

Các thuộc tính thường có ích cho liên kết dashboard:

| Thuộc tính | Nguồn | Cách sử dụng |
| --- | --- | --- |
| `service.name` | Resource | Chọn dashboard hoặc biến service |
| `deployment.environment.name` | Resource | Chọn môi trường |
| `service.version` | Resource | Lọc phiên bản ứng dụng |
| `k8s.namespace.name` | Resource | Xác định namespace |
| `k8s.deployment.name` | Resource | Chọn workload |
| `http.route` | Span | Lọc route template |
| `http.request.method` | Span | Lọc method |
| `span.start_time` | Span timestamp | Xác định cửa sổ thời gian |
| `span.duration` | Span | Đối chiếu latency và percentile |

Resource attributes mô tả dịch vụ hoặc môi trường phát telemetry; span attributes mô tả thao tác cụ thể. Đặt các thuộc tính dùng chung ở Resource khi chúng đúng với toàn bộ span của resource. Đừng lặp một giá trị resource trên mọi span nếu không cần thiết.

### 5.2. Chọn time range phù hợp

Một span có thời điểm bắt đầu và thời lượng. Dashboard nên mở khoảng thời gian bao quanh span, ví dụ vài phút trước và sau thời điểm đó. Với một request dài, khoảng thời gian nên bao phủ toàn bộ span cộng thêm một phần ngữ cảnh để thấy thay đổi trước/sau.

URL template khái niệm:

```text
https://metrics.example.internal/d/checkout/overview
  ?var-service={service.name}
  &var-environment={deployment.environment.name}
  &from={start_time_minus_5m}
  &to={end_time_plus_5m}
```

Các tên `var-service`, `from` và `to` phải khớp dashboard cụ thể. Hãy xác nhận timezone, đơn vị timestamp và cách dashboard diễn giải thời gian tương đối. Không truyền thời điểm theo microsecond vào một tham số đang mong đợi millisecond.

### 5.3. Dashboard cần có panel tương ứng

Một dashboard dịch vụ hữu ích khi mở từ span nên có:

- Request rate và tỷ lệ lỗi theo service/route.
- Latency p50, p95, p99 và phân bố thời lượng.
- Saturation của CPU, bộ nhớ, thread/worker pool và connection pool.
- Số lần retry, timeout và lỗi downstream.
- Metric phụ thuộc như database latency hoặc queue backlog.
- Deployment marker hoặc phiên bản ứng dụng theo thời gian.

Nếu dashboard không hỗ trợ lọc theo `http.route`, hãy liên kết tới dashboard service tổng thể thay vì tạo một URL chứa biến không được dashboard hiểu. Đảm bảo tên biến và label của metric tuân theo cùng semantic convention.

## 6. Liên kết tới công cụ nội bộ

Ngoài log và dashboard, span thường chứa đủ ngữ cảnh để mở các công cụ nội bộ. Ví dụ, một span của `payment-api` có thể dẫn tới service catalog, deployment history, repository, runbook hoặc incident record.

| Công cụ | Dữ liệu cần để tạo liên kết | Mục đích |
| --- | --- | --- |
| Service catalog | `service.name`, owner/team | Xem chủ sở hữu, dependency, repository và kênh hỗ trợ |
| Deployment history | `service.name`, `service.version`, cluster, environment, thời gian | Xác định release đang chạy lúc request phát sinh |
| Runbook portal | Service, operation hoặc error type | Mở hướng dẫn xử lý phù hợp |
| Incident management | Service, environment, Trace ID, thời gian | Tạo hoặc mở incident với bằng chứng trace |
| Source browser | Repository, commit SHA, service version | Mở mã nguồn đúng phiên bản |
| Kubernetes console | Cluster, namespace, workload, Pod | Kiểm tra trạng thái workload và rollout |

Ưu tiên tạo URL dựa trên định danh ổn định. Ví dụ, `service.name` nên trỏ tới một service catalog entry duy nhất. Nếu tên service chỉ duy nhất trong một môi trường, thêm environment hoặc cluster vào khóa tìm kiếm.

Ví dụ URL template nội bộ:

```text
https://catalog.example.internal/services/{service.name}
https://deployments.example.internal/history/{service.name}?env={deployment.environment.name}
https://runbooks.example.internal/search?service={service.name}&operation={span.name}
https://k8s.example.internal/clusters/{k8s.cluster.name}/namespaces/{k8s.namespace.name}/workloads/{k8s.deployment.name}
```

Đây là địa chỉ minh họa, không phải URL của một hệ thống cụ thể. Hãy dùng base URL, route và query parameter do chủ sở hữu công cụ nội bộ cung cấp. Một trang portal có thể nhận context JSON đã được xác thực rồi tự tạo các liên kết đích; cách này giúp tập trung quy tắc URL và quyền truy cập ở một nơi.

## 7. Thiết kế hợp đồng thuộc tính để tạo link

Liên kết bền vững phụ thuộc vào một bộ thuộc tính được đặt tên và chuẩn hóa. Có thể xây dựng hợp đồng tối thiểu như sau:

| Nhóm | Trường đề xuất | Nơi đặt | Yêu cầu |
| --- | --- | --- | --- |
| Trace context | `trace_id`, `span_id`, `trace_flags` | Log record; Trace/Span context | Giữ định dạng ID chuẩn và không tự tạo giá trị |
| Service | `service.name`, `service.version` | Resource | Ổn định, không chứa ID request |
| Environment | `deployment.environment.name` | Resource | Dùng danh mục giá trị thống nhất |
| Runtime | `k8s.cluster.name`, `k8s.namespace.name`, `k8s.deployment.name` | Resource | Chỉ ghi khi có ngữ cảnh Kubernetes tương ứng |
| Operation | `http.route`, `http.request.method`, `span.name` | Span | Ưu tiên route template, tránh URL chứa ID động |
| Error | `error.type`, status và event | Span/event/log | Không đưa nội dung nhạy cảm vào thuộc tính |
| Correlation nghiệp vụ | ID không nhạy cảm đã được cho phép | Span/log | Chỉ dùng khi có chính sách dữ liệu rõ ràng |

Không dùng Trace ID, Span ID, user ID hoặc order ID làm label metric có cardinality cao. Chúng phù hợp cho log search và trace correlation; metric nên dùng dimension có giới hạn như service, route template, method, status class và environment.

### 7.1. Tránh dữ liệu nhạy cảm trong URL

URL thường được ghi vào browser history, proxy access log, audit log và hệ thống phân tích. Không đưa token, session ID, email, số thẻ, thông tin xác thực hoặc nội dung request vào query parameter. Chỉ truyền các ID quan sát được phép sử dụng như Trace ID và Span ID. Nếu một công cụ nội bộ yêu cầu dữ liệu nhạy cảm, hãy dùng cơ chế xác thực và truyền dữ liệu phía server thay vì đặt nó trong URL.

### 7.2. Chuẩn hóa và kiểm tra giá trị

Trước khi tạo link:

- Kiểm tra Trace ID/Span ID có đúng độ dài và chỉ chứa ký tự hex hợp lệ.
- URL-encode từng path segment hoặc query parameter.
- Dùng allowlist cho host đích; không lấy hostname từ span attribute tùy ý để tránh open redirect hoặc SSRF.
- Bỏ link nếu service hoặc environment chưa có mapping.
- Không tạo link nếu người dùng không có quyền xem công cụ đích.
- Ghi nhận phiên bản của URL template để có thể thay đổi route mà không sửa instrumentation.

## 8. Tạo lớp điều hướng dùng chung

Khi có nhiều hệ thống đích, nên đặt quy tắc liên kết trong một lớp điều hướng thay vì hard-code nhiều URL trong ứng dụng. Lớp này có thể là portal nội bộ hoặc một service tạo deep link.

Luồng khái niệm:

```mermaid
sequenceDiagram
    participant U as Người trực
    participant J as Jaeger UI
    participant P as Observability portal
    participant L as Log backend
    participant D as Dashboard
    participant C as Service catalog
    U->>J: Mở trace và chọn span
    J->>P: Mở link với trace/span/service context
    P->>P: Kiểm tra ID, environment và quyền truy cập
    P-->>U: Hiển thị các đích liên quan
    U->>L: Mở log đã lọc theo trace/span
    U->>D: Mở dashboard theo service/time range
    U->>C: Mở service owner và runbook
```

Portal có thể nhận một payload tối thiểu:

```json
{
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "service_name": "payment-api",
  "environment": "production",
  "start_time": "2026-12-08T15:04:05.123Z",
  "duration_ms": 850,
  "operation": "POST /payments/{paymentId}"
}
```

Payload chỉ mang context quan sát đã được cho phép. Portal cần xác thực người dùng, kiểm tra mapping service/environment, tạo URL an toàn và áp dụng quyền của từng công cụ. Không tin payload do client gửi; validate lại các trường và không cho phép caller chỉ định một host bất kỳ.

## 9. Triển khai liên kết trong dashboard và log viewer

### 9.1. Data link theo Trace ID

Trong Grafana hoặc một dashboard có hỗ trợ data links, có thể tạo link từ field `trace_id` sang Jaeger. Cấu hình cụ thể phụ thuộc phiên bản Grafana và data source. Ý tưởng là:

1. Panel hiển thị log có field `trace_id`.
2. Data link đọc giá trị field của dòng log được chọn.
3. URL template tạo đường dẫn tới Jaeger UI của đúng environment.
4. Người dùng mở trace và kiểm tra span liên quan.

Hãy thử link với Trace ID thực tế, xác nhận URL encoding, base path và quyền truy cập. Nếu dashboard dùng nhiều Jaeger environment, thêm biến environment hoặc datasource để chọn đúng endpoint.

### 9.2. Link từ span sang dashboard

Nếu giao diện trace hoặc plugin có hỗ trợ custom links, cấu hình URL template dựa trên `service.name`, `deployment.environment.name` và thời điểm span. Nếu không, dùng portal hoặc trang dashboard có ô tìm kiếm theo service và time range. Tránh gắn link tới một dashboard chung mà không truyền ngữ cảnh nếu người trực phải tự chọn lại nhiều bộ lọc.

### 9.3. Link tới runbook và deployment

Service catalog thường là nơi thích hợp để quản lý mapping service → owner/repository/runbook. Instrumentation chỉ cần phát `service.name` và `service.version`; portal có thể tra mapping theo catalog. Điều này tránh phải nhúng URL của từng hệ thống nội bộ vào từng ứng dụng và cho phép đổi đường dẫn khi công cụ được thay thế.

## 10. Kiểm thử liên kết end-to-end

Thực hiện thử nghiệm với một request trong môi trường staging:

1. Tạo request có server span và ít nhất một downstream span.
2. Ghi một structured log bên trong span active, có `trace_id` và `span_id`.
3. Gửi trace qua OTLP tới Jaeger v2 và gửi log tới log backend.
4. Mở trace trong Jaeger, ghi lại Trace ID, Span ID, service, environment và thời gian.
5. Từ log viewer, mở data link tới Jaeger và xác nhận trace đúng được mở.
6. Từ trace/span, mở log search và xác nhận kết quả chứa đúng log record.
7. Mở dashboard với service và time range của span; kiểm tra các panel có dữ liệu phù hợp.
8. Mở service catalog, deployment history và runbook; xác nhận service/version/environment dẫn tới đúng entry.
9. Thử một trace ở staging và một trace ở production để bảo đảm link không đi nhầm environment.
10. Thử trường thiếu, ID không hợp lệ và người dùng không có quyền; link phải ẩn hoặc trả lỗi kiểm soát được.

### Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- |
| Log có Trace ID và Span ID hợp lệ | Mở đúng trace và span liên quan | URL đích và ID trên Jaeger UI |
| Log chỉ có Trace ID | Mở trace, không ép chọn span cụ thể | Trace ID khớp |
| Không có span active | Log không chứa ID giả; không hiển thị link trace | Structured log và UI |
| Sai service/environment | Không mở dashboard/catalog của môi trường khác | Kết quả mapping và URL |
| Trace đã hết retention | Hiển thị trạng thái không tìm thấy hoặc hết hạn rõ ràng | Phản hồi query |
| Người dùng thiếu quyền log | Đích từ chối truy cập theo RBAC | Audit/access log |
| URL có ký tự đặc biệt | Tham số được encode đúng | URL sau khi mở |
| Route UI Jaeger thay đổi | Link template được cập nhật tập trung | Kiểm thử regression |

## 11. Chẩn đoán liên kết bị hỏng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Log không có `trace_id` | Log được ghi ngoài span context hoặc logger không được tích hợp | Kiểm tra span active và log instrumentation |
| Trace ID có nhưng không tìm thấy trace | Sampling, retention, export lỗi hoặc sai environment | Tìm theo Trace ID trong đúng Jaeger endpoint và time range |
| Mở trace nhưng không thấy log | Log pipeline chưa nhận field, mapping sai hoặc log bị trễ | Tìm trực tiếp theo Trace ID trong log backend |
| Link mở sai span | Dùng Trace ID thay cho Span ID hoặc context bị ghi sai | Đối chiếu span context và parent-child relationship |
| Dashboard không có dữ liệu | Time range, timezone, service label hoặc biến dashboard sai | Mở dashboard thủ công và so sánh từng tham số |
| Catalog không tìm thấy service | `service.name` không theo naming convention hoặc thiếu mapping | Đối chiếu Resource và catalog key |
| Link trả 404 sau rollout | UI base path hoặc route đã đổi | Sao chép URL trace từ giao diện release hiện tại |
| Link dẫn sang environment khác | Mapping host không xét environment/cluster | Kiểm tra allowlist và key định tuyến |
| URL hỏng khi có ký tự đặc biệt | Query/path parameter chưa được encode | Kiểm tra URL encoding |
| Người dùng thấy dữ liệu ngoài quyền | Portal hoặc deep link bỏ qua RBAC của hệ thống đích | Kiểm tra SSO, authorization và audit log |

Khi link hỏng, tách vấn đề thành ba phần: dữ liệu tương quan có được tạo đúng không, URL template có tạo địa chỉ đúng không, và người dùng có quyền truy cập đích không. Đừng sửa instrumentation nếu lỗi chỉ nằm ở base path của Jaeger UI hoặc mapping dashboard.

## 12. Bảo mật và quyền truy cập

Trace, log và dashboard có thể chứa thông tin nhạy cảm. Một liên kết thuận tiện không được mở rộng quyền truy cập vượt chính sách của hệ thống đích.

- Không đưa access token, cookie, mật khẩu, session secret hoặc dữ liệu cá nhân vào span attributes, log fields hay URL.
- Giữ quyền truy cập Jaeger, log backend, dashboard và portal theo cùng mô hình SSO/RBAC của tổ chức.
- Dùng allowlist host và route cho deep link; không cho span attribute điều khiển hostname đích.
- Encode và validate Trace ID, Span ID, service name, environment và mọi query parameter.
- Không nhúng thông tin xác thực vào URL; dùng session/SSO của công cụ đích.
- Ghi audit event khi portal tạo hoặc mở liên kết tới dữ liệu nhạy cảm nếu chính sách yêu cầu.
- Áp dụng retention nhất quán và hiểu rằng trace có thể hết hạn trước log hoặc ngược lại.

Trace ID không phải credential và không tự cấp quyền xem trace. Tuy nhiên, ID có thể giúp tìm dữ liệu nội bộ, vì vậy vẫn cần tránh công bố tùy tiện trong log công khai hoặc URL có thể bị chia sẻ ngoài tổ chức.

## 13. Checklist triển khai

- [ ] Ứng dụng tạo span bằng OpenTelemetry và truyền context qua HTTP/message boundary.
- [ ] Structured log lấy `trace_id`, `span_id` và `trace_flags` từ span context active.
- [ ] `service.name`, environment và version được chuẩn hóa giữa trace, log và dashboard.
- [ ] Log backend index các trường trace/span ID và timestamp.
- [ ] Jaeger UI deep link được xác nhận từ URL thật của release và base path hiện tại.
- [ ] Log viewer có data link quay về Jaeger theo Trace ID.
- [ ] Link từ span tới log được hỗ trợ bởi UI/plugin hoặc portal tích hợp đã được kiểm thử.
- [ ] Dashboard nhận đúng service, environment và time range.
- [ ] Service catalog, deployment history và runbook dùng mapping service ổn định.
- [ ] URL parameter được encode, host đích nằm trong allowlist và không chứa bí mật.
- [ ] Quyền truy cập của từng hệ thống đích vẫn được thực thi.
- [ ] Đã kiểm thử trường thiếu, trace hết retention, sai environment và người dùng thiếu quyền.

Liên kết tốt giữa span, log, dashboard và công cụ nội bộ biến trace thành điểm bắt đầu của quy trình điều tra thống nhất. Khi định danh được chuẩn hóa, URL được quản lý tập trung và quyền truy cập được giữ ở hệ thống đích, người vận hành có thể chuyển từ một span bất thường sang bằng chứng log, xu hướng metric và ngữ cảnh triển khai một cách nhanh chóng, chính xác.
