# Quan hệ giữa trace, log, metric và mã định danh dùng để đối chiếu

Khi một hệ thống phân tán gặp sự cố, mỗi loại dữ liệu quan sát thường trả lời một phần khác nhau của câu hỏi. Metric cho biết độ trễ hoặc tỷ lệ lỗi đang tăng ở đâu; log ghi lại sự kiện và thông tin chi tiết tại thời điểm xử lý; trace cho thấy một request đã đi qua những dịch vụ nào và thời gian được tiêu tốn ở từng thao tác. Muốn điều tra nhanh, cần liên kết được ba tín hiệu này bằng ngữ cảnh và các mã định danh nhất quán.

Trong module Jaeger v2, OpenTelemetry cung cấp cách tạo và truyền ngữ cảnh truy vết giữa các dịch vụ. Jaeger v2 tiếp nhận trace qua OTLP, xử lý pipeline và cung cấp khả năng lưu trữ, truy vấn, hiển thị trace. Log và metric thường được lưu ở backend tương ứng của chúng; trace ID, span ID, resource attributes và metric exemplars giúp điều hướng giữa các backend. Vì vậy, hiểu vai trò của từng tín hiệu và từng loại ID là điều kiện để xây dựng quy trình quan sát có thể điều tra từ cảnh báo đến nguyên nhân.

## 1. Ba tín hiệu quan sát bổ sung cho nhau

### Metric: nhận biết xu hướng và phạm vi ảnh hưởng

Metric là dữ liệu số được tổng hợp theo thời gian. Một metric thường có tên, kiểu dữ liệu, đơn vị và tập thuộc tính (attributes) dùng để phân nhóm. Metric giúp trả lời các câu hỏi như:

- Tỷ lệ request lỗi có tăng không?
- Độ trễ p95 hoặc p99 của API thay đổi như thế nào?
- Số request, số tác vụ đang chờ hoặc mức sử dụng tài nguyên có vượt ngưỡng không?
- Sự cố ảnh hưởng đến một service, một phiên bản hay toàn bộ cụm?

Các loại metric thường gặp gồm counter (giá trị tăng dần), gauge (giá trị tại thời điểm quan sát), histogram (phân phối các phép đo như thời lượng) và những dạng tổng hợp liên quan. Ví dụ, histogram thời lượng HTTP có thể cho thấy p99 tăng từ 200 ms lên 2 giây. Nó xác nhận có vấn đề về độ trễ nhưng tự nó không giải thích request cụ thể nào chậm hoặc dependency nào gây ra độ trễ đó.

### Log: ghi lại sự kiện và chi tiết

Log là bản ghi về một sự kiện xảy ra tại một thời điểm. Log thường có timestamp, mức độ nghiêm trọng, thông điệp và các trường có cấu trúc. Ví dụ, log có thể ghi một lần gọi thanh toán bị timeout, mã phản hồi từ upstream, tên operation và một phần thông tin lỗi.

Log phù hợp để trả lời câu hỏi “điều gì đã xảy ra ở thành phần này?”. Tuy nhiên, khi một request đi qua nhiều dịch vụ, log của từng dịch vụ có thể nằm ở nhiều hệ thống khác nhau. Nếu log không mang ngữ cảnh truy vết hoặc các khóa đối chiếu chung, việc tìm đúng bản ghi liên quan sẽ tốn thời gian.

### Trace: tái dựng hành trình của một request

Trace là tập hợp các span mô tả một hành trình xử lý xuyên qua các thành phần. Mỗi span biểu diễn một thao tác, có thời điểm bắt đầu và kết thúc, trạng thái, thuộc tính và quan hệ với span khác. Trace giúp xác định request đã đi qua service nào, thứ tự gọi, thao tác nào chậm và lỗi xuất hiện ở đâu.

Jaeger tập trung vào tín hiệu trace. Khi cần xem log hoặc metric tương ứng, người vận hành thường mở backend log hoặc metric được tích hợp trong dashboard, sau đó dùng trace ID, span ID, thời gian, service và exemplar để chuyển sang dữ liệu liên quan.

| Tín hiệu | Câu hỏi chính | Ví dụ |
|---|---|---|
| Metric | Vấn đề xảy ra thường xuyên đến mức nào và ảnh hưởng rộng ra sao? | p99 HTTP latency tăng, tỷ lệ 5xx tăng |
| Log | Sự kiện hoặc lỗi cụ thể nào đã xảy ra? | Ghi nhận timeout khi gọi payment provider |
| Trace | Request đã đi qua đâu và thời gian bị tiêu tốn ở bước nào? | Span gọi payment chiếm phần lớn thời gian request |

Không tín hiệu nào thay thế hoàn toàn hai tín hiệu còn lại. Metric phát hiện và định lượng xu hướng; trace định vị đoạn xử lý; log bổ sung ngữ cảnh chi tiết của sự kiện.

## 2. Những mã định danh thường gặp

Nhiều hệ thống dùng từ “correlation ID” cho các mã khác nhau. Cần hiểu phạm vi của từng mã trước khi dùng chúng làm khóa tìm kiếm hoặc liên kết.

| Mã định danh | Phạm vi | Mục đích |
|---|---|---|
| `trace_id` | Một trace | Nhóm các span thuộc cùng hành trình truy vết |
| `span_id` | Một span trong trace | Xác định chính xác thao tác được ghi nhận |
| `parent_span_id` | Quan hệ giữa span con và span cha | Lần theo cây span và ngữ cảnh gọi |
| `request_id` | Thường là một request ở một ranh giới ứng dụng | Tìm request trong log hoặc hệ thống gateway |
| `correlation_id` | Một luồng nghiệp vụ hoặc nhóm hoạt động liên quan, tùy quy ước ứng dụng | Ghép nhiều request hoặc sự kiện thuộc cùng nghiệp vụ |
| `message_id` | Một message trong broker hoặc hàng đợi | Nhận diện message cụ thể khi publish/consume |
| `user_id` hoặc `tenant_id` | Một thực thể nghiệp vụ | Phân tích theo người dùng/tenant khi được phép |

`trace_id` và `span_id` là các định danh thuộc mô hình distributed tracing. Theo W3C Trace Context, trace ID có 16 byte (32 ký tự hex) và span ID có 8 byte (16 ký tự hex). Các span trong cùng trace dùng chung trace ID; mỗi span có span ID riêng. `parent_span_id` tham chiếu span cha và không phải một ID dùng chung cho toàn trace.

`request_id` và `correlation_id` thường do ứng dụng, gateway hoặc nền tảng nghiệp vụ quy ước. Một request ID có thể được tạo trước khi trace bắt đầu, có thể tồn tại khi tracing bị tắt, và có thể khác trace ID. Một correlation ID có thể được giữ xuyên qua nhiều request hoặc message trong cùng quy trình nghiệp vụ. Không nên giả định các mã này giống nhau chỉ vì chúng cùng xuất hiện trong log.

Ví dụ, người dùng gửi một yêu cầu tạo đơn hàng. Gateway gán `request_id` cho request HTTP. Ứng dụng tạo trace và ghi `trace_id` cho hành trình xử lý. Sau khi đơn hàng được tạo, một message được gửi sang hệ thống fulfillment; message có `message_id` riêng và vẫn mang correlation ID của đơn hàng. Consumer có thể tạo một trace mới cho tác vụ bất đồng bộ và liên kết nó với trace trước bằng span link hoặc bằng correlation ID trong dữ liệu nghiệp vụ.

## 3. Trace context và propagation

Để các dịch vụ cùng tham gia một trace, chúng phải truyền trace context qua ranh giới giao tiếp. OpenTelemetry cung cấp cơ chế propagation; W3C Trace Context là chuẩn phổ biến cho HTTP. Header `traceparent` mang trace ID, span ID của ngữ cảnh cha và trace flags. `tracestate` có thể mang thông tin bổ sung theo hệ sinh thái tracing.

Ví dụ:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Khi dịch vụ nhận request, instrumentation extract context rồi tạo server span mới. Span mới tiếp tục dùng trace ID hiện tại và tham chiếu span ID từ xa làm parent. Khi dịch vụ gọi downstream, client instrumentation inject context mới vào request đi ra. Quá trình này nối các span thành một trace.

Propagation cần được cấu hình cho mọi loại giao tiếp:

- HTTP truyền context qua header.
- gRPC truyền context qua metadata.
- Message broker cần inject context vào message header lúc publish và extract lúc consume.
- Tác vụ chạy theo lịch hoặc được kích hoạt độc lập cần xác định rõ tạo trace mới hay liên kết với ngữ cảnh trước đó.

W3C Baggage có thể truyền các cặp key/value đi kèm context, chẳng hạn một mã quy trình nghiệp vụ. Baggage không phải trace ID, không tự động trở thành span attribute hoặc trường log. Ứng dụng cần chủ động đưa giá trị cần thiết vào log hoặc span. Chỉ truyền dữ liệu cần thiết và không đưa token, mật khẩu hay thông tin cá nhân nhạy cảm vào baggage.

Nếu một proxy xóa `traceparent`, một consumer không extract context, hoặc một dịch vụ tạo trace mới không chủ đích, trace có thể bị tách. Trong trường hợp đó, correlation ID nghiệp vụ có thể vẫn giúp tìm các sự kiện liên quan, nhưng không thay thế được quan hệ span và thời gian trong trace.

## 4. Gắn trace context vào log

Một log có thể được đối chiếu trực tiếp với trace khi nó mang `trace_id` và `span_id` tương ứng. Khi log được phát ra trong lúc một span đang active, thư viện logging tích hợp với OpenTelemetry có thể lấy context hiện tại và thêm các trường này vào bản ghi. Với OpenTelemetry Logs Data Model, các trường tương ứng thường được biểu diễn là `TraceId`, `SpanId` và `TraceFlags`.

Ví dụ một log JSON có cấu trúc:

```json
{
  "timestamp": "2026-12-08T10:15:30.125Z",
  "severity": "ERROR",
  "service.name": "payment-service",
  "service.version": "2.4.1",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-8f31c2",
  "message": "Payment provider timed out",
  "error.type": "UpstreamTimeout",
  "http.response.status_code": 504
}
```

Các giá trị trên chỉ là ví dụ minh họa. Khi dùng thực tế, tên trường cần nhất quán với schema của log backend và quy ước của tổ chức. Trường `service.name` cho biết dịch vụ phát log; `trace_id` đưa người vận hành đến trace; `span_id` giúp xác định span gần nhất với sự kiện; `request_id` hỗ trợ tìm kiếm theo quy ước của ứng dụng.

Nếu log được ghi khi không có span active, trace ID và span ID có thể rỗng. Đây là trường hợp bình thường đối với log khởi động ứng dụng, tác vụ độc lập hoặc thành phần chưa được instrument. Không nên gán một trace ID tùy ý chỉ để làm cho mọi log có cùng cấu trúc. Với công việc bất đồng bộ, hãy truyền context qua message hoặc ghi correlation ID thích hợp.

Khi cấu hình liên kết từ log backend sang Jaeger, có thể dùng `trace_id` làm giá trị mở trace và `span_id` làm vị trí tham chiếu đến span nếu giao diện hỗ trợ. Trước khi tạo liên kết, cần xác minh định dạng ID, tên trường, môi trường và địa chỉ Jaeger tương ứng. Một trace ID hợp lệ ở môi trường staging không nên vô tình mở sang Jaeger production.

## 5. Liên kết metric với trace bằng exemplars

Metric thường là dữ liệu đã tổng hợp. Một histogram về HTTP request duration có thể chứa hàng nghìn phép đo trong một khoảng thời gian; hệ thống lưu metric không giữ một trace riêng cho từng phép đo. **Exemplar** cung cấp một mẫu tham chiếu từ phép đo metric đến trace context liên quan, thường gồm trace ID và đôi khi cả span ID cùng giá trị quan sát.

Ví dụ, dashboard cho thấy p99 của `http.server.request.duration` tăng cao. Nếu backend metric lưu exemplar và giao diện hỗ trợ exemplar, người vận hành có thể chọn một điểm mẫu trên biểu đồ rồi mở trace tương ứng trong Jaeger. Trace giúp xác định request mẫu đã đi qua service nào và span nào chiếm thời gian.

Luồng khái niệm:

```mermaid
flowchart TD
    A[Metric dashboard phát hiện p99 tăng] --> B[Chọn exemplar của phép đo]
    B --> C[Lấy trace_id và span_id]
    C --> D[Mở trace trong Jaeger]
    D --> E[Xác định span hoặc dependency chậm]
    E --> F[Tìm log theo trace_id/span_id]
    F --> G[Đọc lỗi và sự kiện chi tiết]
```

Exemplar không phải bản sao đầy đủ của trace và cũng không bảo đảm mọi phép đo đều có một exemplar. Nó là liên kết mẫu giúp chuyển từ dữ liệu tổng hợp sang một ví dụ cụ thể. Khả năng hiển thị và truy vấn exemplar phụ thuộc SDK, cấu hình metric reader/exporter, backend metric và dashboard.

Khi metric được xuất qua OpenTelemetry, cấu hình pipeline cần bảo toàn exemplar nếu backend và exporter hỗ trợ. Nếu exemplar bị loại bỏ trong một bước chuyển đổi, metric vẫn có thể hiển thị bình thường nhưng đường dẫn từ biểu đồ đến trace sẽ không hoạt động.

### Không dùng trace ID làm nhãn metric

Không nên thêm `trace_id`, `span_id`, `request_id` hoặc `user_id` có giá trị thay đổi liên tục làm metric label. Mỗi giá trị mới có thể tạo thêm một time series, làm tăng cardinality, tiêu thụ bộ nhớ và chi phí truy vấn. Metric nên dùng các thuộc tính có tập giá trị giới hạn và ổn định, ví dụ `service.name`, `http.request.method`, route đã chuẩn hóa, status class hoặc tên môi trường.

Exemplar giải quyết nhu cầu liên kết mà không biến mỗi trace thành một chuỗi thời gian riêng. Metric vẫn được tổng hợp theo nhãn có cardinality phù hợp; exemplar gắn một số phép đo được chọn với trace tương ứng.

## 6. Chuẩn hóa thuộc tính để đối chiếu xuyên tín hiệu

Các tín hiệu chỉ ghép nối tốt khi cùng mô tả một service và môi trường theo cách nhất quán. OpenTelemetry dùng resource attributes để mô tả nguồn phát telemetry. Những thuộc tính thường hữu ích gồm:

| Thuộc tính | Ý nghĩa | Tác dụng khi đối chiếu |
|---|---|---|
| `service.name` | Tên dịch vụ | Nhóm trace, log và metric theo service |
| `service.namespace` | Không gian tên của dịch vụ | Phân biệt các service trùng tên ở hệ thống khác nhau |
| `service.version` | Phiên bản ứng dụng | So sánh lỗi hoặc độ trễ sau khi triển khai |
| `deployment.environment.name` | Môi trường triển khai | Tránh nhầm dữ liệu dev, staging và production |
| `k8s.namespace.name` | Kubernetes namespace | Khoanh vùng workload |
| `k8s.pod.name` | Tên Pod | Điều tra một instance cụ thể khi cần |
| `cloud.region` | Vùng hạ tầng | So sánh hành vi giữa các region |

Hãy đặt `service.name` ổn định cho mỗi dịch vụ và dùng cùng quy ước trong log, metric và trace. Không nên dùng Pod name làm danh tính chính của service vì Pod có thể thay đổi sau khi rollout hoặc reschedule. Pod name vẫn hữu ích để điều tra instance cụ thể, nhưng cần kết hợp với service identity.

Các trường có giá trị động như URL chứa ID tài nguyên nên được chuẩn hóa thành route template, ví dụ `/orders/{orderId}`. Điều này giúp operation name và metric label có tập giá trị ổn định, đồng thời tránh làm lộ dữ liệu nghiệp vụ trong telemetry.

## 7. Quy trình điều tra từ metric đến log qua Jaeger

Một quy trình thực tế có thể bắt đầu từ cảnh báo metric và kết thúc ở log của span gây lỗi:

1. **Phát hiện bằng metric.** Dashboard hoặc alert cho thấy tỷ lệ lỗi, p95/p99 latency, saturation hoặc số lượng request thay đổi bất thường. Ghi lại service, operation, môi trường và khoảng thời gian.
2. **Chọn trace đại diện.** Nếu có exemplar, mở trace từ exemplar. Nếu không, dùng Jaeger tìm theo service, operation, thời gian, duration và tag phù hợp. Nếu đã có trace ID trong log, tìm trực tiếp theo ID.
3. **Đọc trace trong Jaeger.** Xác định root span, tìm span lỗi hoặc span có thời lượng bất thường, rồi lần theo parent-child và các dependency. Kiểm tra cả client span lẫn server span ở hai đầu lời gọi.
4. **Mở log liên quan.** Dùng `trace_id` để lọc các log của toàn trace; dùng thêm `span_id` để thu hẹp vào một thao tác. Đối chiếu timestamp, severity, error type và service identity.
5. **Kiểm tra phạm vi.** So sánh trace và log với metric theo service, version, route và môi trường. Xác định lỗi chỉ xảy ra ở một instance, một phiên bản hay trên toàn bộ dịch vụ.
6. **Xác minh giả thuyết.** Dùng nhiều trace và log liên quan để kiểm tra nguyên nhân. Một exemplar là mẫu đại diện, không đủ để khẳng định mọi request đều có cùng hành vi.

Ví dụ: metric của `order-service` báo p99 tăng mạnh sau một lần triển khai. Exemplar mở ra một trace có root span `POST /orders`; span con gọi `payment-service` mất gần hết thời gian. Trong Jaeger, span server của payment có status `ERROR`. Người vận hành lấy trace ID và span ID để tìm log, phát hiện nhiều bản ghi `UpstreamTimeout` cùng thời điểm. So sánh `service.version` cho thấy lỗi tập trung ở phiên bản mới. Ba tín hiệu cùng đưa ra bằng chứng: metric phát hiện thay đổi, trace xác định dependency, log nêu lỗi cụ thể.

## 8. Cấu hình tích hợp trong kiến trúc Jaeger v2

Jaeger v2 nhận trace qua pipeline dựa trên OpenTelemetry Collector. Receiver tiếp nhận OTLP; processor có thể batch, giới hạn bộ nhớ, lọc hoặc sampling; exporter chuyển trace đến backend storage được cấu hình. Query service và Jaeger UI giúp tìm kiếm, đọc span và phân tích service graph.

Log và metric có thể đi qua cùng hệ sinh thái OpenTelemetry Collector nhưng thường được định tuyến đến backend riêng. Một kiến trúc quan sát điển hình có dạng:

```mermaid
flowchart LR
    A[Ứng dụng và OpenTelemetry SDK] --> B[OpenTelemetry Collector]
    B -->|Traces qua OTLP| C[Jaeger v2]
    B -->|Logs| D[(Log backend)]
    B -->|Metrics| E[(Metrics backend)]
    C --> F[Jaeger UI]
    D --> G[Log explorer]
    E --> H[Metrics dashboard]
    H -. exemplar trace context .-> F
    G -. trace_id và span_id .-> F
```

Jaeger v2 cung cấp backend truy vết; không nên hiểu sơ đồ tích hợp là Jaeger tự lưu trữ toàn bộ log và metric. Việc điều hướng giữa các giao diện phụ thuộc backend, dashboard, schema trường và cấu hình data source. Cần cấu hình URL liên kết và quy tắc trích xuất ID đúng với môi trường đang vận hành.

Ở Kubernetes, hãy thống nhất resource attributes giữa các workload và cấu hình OTLP endpoint đến Service ổn định. Kiểm tra NetworkPolicy, DNS, TLS và authentication giữa ứng dụng với collector. Nếu collector có nhiều replica, bảo đảm sampling và định tuyến trace được thiết kế phù hợp. Theo dõi dropped spans, lỗi export, hàng đợi, bộ nhớ và tình trạng storage; mất trace có thể làm hỏng liên kết từ log hoặc exemplar dù metric vẫn còn.

## 9. Các lỗi thường gặp khi tương quan dữ liệu

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Log không có `trace_id` | Log phát ra ngoài span context hoặc logging bridge chưa tích hợp | Kiểm tra active span tại thời điểm ghi log và cấu hình logging instrumentation |
| Log có ID nhưng không mở được trace | Trace chưa được export, bị sampling, hết retention hoặc URL Jaeger sai | Tìm trực tiếp theo trace ID trong đúng môi trường và khoảng thời gian |
| Log và trace dùng ID khác nhau | Context bị mất, ứng dụng tự sinh ID riêng hoặc trường bị ánh xạ sai | Kiểm tra inject/extract, schema log và cách tạo request/correlation ID |
| Metric có nhưng không có exemplar | SDK/backend không tạo hoặc không lưu exemplar; sampling không chọn mẫu | Kiểm tra cấu hình metric SDK, exporter và hỗ trợ exemplar của backend |
| Metric dashboard không mở được Jaeger | URL liên kết hoặc mapping trace ID sai | Kiểm tra data source, template URL, tên trường và môi trường |
| Có trace nhưng thiếu span ở một service | Instrumentation hoặc propagation chưa đầy đủ; sampling không nhất quán | Kiểm tra span ở hai đầu giao tiếp, `traceparent` và collector pipeline |
| Tìm log theo trace ID trả về quá nhiều bản ghi | Trường ID không được index hoặc truy vấn không giới hạn thời gian/service | Lọc thêm service, time range và span ID; tối ưu index phù hợp |
| Metric backend quá tải | Dùng ID có cardinality cao làm label | Loại bỏ trace/request/user ID khỏi metric labels; dùng exemplar để liên kết |

Một số giới hạn cần tính đến:

- **Sampling:** trace có thể không được lưu dù log hoặc metric vẫn tồn tại. Quyết định head sampling được truyền qua trace flags; tail sampling cần nhận đủ span của cùng trace.
- **Retention:** log, metric và trace có thể có thời hạn lưu khác nhau. Một log cũ còn tồn tại nhưng trace tương ứng đã bị xóa, hoặc ngược lại.
- **Đồng bộ thời gian:** đồng hồ lệch giữa node có thể khiến việc đối chiếu theo timestamp khó chính xác. Dùng đồng bộ thời gian trên hạ tầng và ưu tiên ID khi đã có.
- **Bảo mật:** trace, log và baggage có thể chứa dữ liệu nhạy cảm. Cần giới hạn trường thu thập, quyền truy cập và thời hạn lưu.
- **Định dạng:** ID phải được chuẩn hóa, giữ nguyên ký tự và không bị cắt ngắn hoặc chuyển chữ hoa/thường sai cách trong pipeline.

## 10. Thực hành tốt

- Dùng OpenTelemetry SDK và propagator thống nhất giữa các dịch vụ; kiểm tra context propagation qua HTTP, gRPC và message broker.
- Đưa `trace_id` và `span_id` vào log có cấu trúc khi có span context active; giữ thêm `request_id` hoặc `correlation_id` khi nghiệp vụ cần phạm vi rộng hơn.
- Chuẩn hóa `service.name`, `service.version`, namespace và environment trên cả ba tín hiệu.
- Dùng metric labels có cardinality thấp; không dùng trace ID, span ID, request ID hay user ID làm nhãn metric.
- Bật và bảo toàn exemplars nếu metric backend và dashboard hỗ trợ; kiểm thử thao tác từ exemplar đến đúng trace trong Jaeger.
- Cấu hình liên kết từ log explorer sang Jaeger theo `trace_id`, đồng thời hỗ trợ `span_id` khi giao diện cho phép.
- Đồng bộ sampling và propagation để trace không bị đứt; hiểu rõ trace không xuất hiện có thể do sampling hoặc retention.
- Đặt tên route và operation ổn định; không đưa ID tài nguyên động vào metric label hoặc span name.
- Không ghi token, mật khẩu, nội dung request nhạy cảm hoặc dữ liệu cá nhân không cần thiết vào log, span attributes hay baggage.
- Kiểm tra liên kết trong từng môi trường và từng phiên bản dashboard; xác minh URL, quyền truy cập và retention định kỳ.

## 11. Tóm tắt

Metric cho biết xu hướng và mức độ ảnh hưởng; log ghi lại sự kiện cụ thể; trace tái dựng hành trình xử lý. `trace_id` nhận diện một trace, `span_id` nhận diện một thao tác, còn `request_id` và `correlation_id` là những mã do ứng dụng hoặc nghiệp vụ quy ước với phạm vi riêng. Không nên coi chúng là các tên gọi khác nhau của cùng một ID.

OpenTelemetry giúp truyền trace context và gắn ID vào log; metric exemplars tạo liên kết mẫu từ phép đo đã tổng hợp đến trace. Trong kiến trúc Jaeger v2, trace được tiếp nhận và truy vấn tại Jaeger, còn log và metric thường nằm trong backend riêng. Khi điều tra, hãy dùng metric để phát hiện, exemplar hoặc trace ID để mở trace, rồi dùng span ID và log để tìm chi tiết. Chuẩn hóa resource attributes, giữ cardinality metric ở mức hợp lý và hiểu các giới hạn do sampling, retention, thời gian và bảo mật sẽ giúp ba tín hiệu bổ sung cho nhau một cách tin cậy.
