# Tính độc lập với nhà cung cấp và giới hạn của khả năng tương tác

OpenTelemetry (OTel) giúp ứng dụng tạo, xử lý và truyền traces, metrics, logs theo các giao diện và quy ước mở. Nhờ đó, nhóm phát triển có thể thay đổi hệ thống thu thập hoặc nền tảng quan sát mà ít phải sửa mã nguồn ứng dụng. Tuy nhiên, OTel không làm cho mọi backend trở nên tương đương. Hai hệ thống cùng nhận OTLP vẫn có thể lưu trữ, diễn giải, truy vấn và hiển thị dữ liệu khác nhau.

Trong ứng dụng Java/Spring Boot, cách tổ chức thường gặp là dùng OpenTelemetry API hoặc Java agent để tạo telemetry, gửi OTLP đến OpenTelemetry Collector, rồi để Collector chuyển dữ liệu đến một hoặc nhiều backend. Muốn thiết kế có tính độc lập thực tế, cần hiểu rõ phần nào được chuẩn hóa và phần nào vẫn phụ thuộc nhà cung cấp.

## 1. Phân biệt tính độc lập và khả năng tương tác

**Tính độc lập với nhà cung cấp (vendor independence)** là khả năng giữ phần lớn mã instrumentation và luồng thu thập khi thay đổi nhà cung cấp backend. Ứng dụng phụ thuộc vào API, SDK và giao thức mở thay vì gọi trực tiếp SDK độc quyền của một sản phẩm.

**Khả năng tương tác (interoperability)** là khả năng các thành phần khác nhau trao đổi và hiểu dữ liệu theo những hợp đồng chung. Khả năng này có nhiều mức: một hệ thống có thể nhận được gói dữ liệu, phân tích đúng cấu trúc của gói, rồi vẫn diễn giải ý nghĩa hoặc cung cấp chức năng khác hệ thống còn lại.

Cần phân biệt ba kết quả:

- **Tương thích giao thức:** hai đầu có thể trao đổi dữ liệu qua OTLP hoặc giao thức truyền context được hỗ trợ.
- **Tương thích dữ liệu:** hai đầu hiểu các trường, kiểu dữ liệu, đơn vị đo và quy ước thuộc tính theo cùng cách.
- **Tương đương chức năng:** hai backend cung cấp cách lưu trữ, truy vấn, sampling, cảnh báo, dashboard và thời hạn lưu dữ liệu tương đương.

OpenTelemetry chuẩn hóa mạnh hai lớp đầu ở những phạm vi được đặc tả. Nó không cam kết lớp thứ ba. Vì vậy, “có thể gửi dữ liệu sang backend khác” không đồng nghĩa “mọi dashboard và cảnh báo sẽ hoạt động y hệt sau khi chuyển đổi”.

## 2. Những lớp tạo nên khả năng độc lập

| Lớp | Hợp đồng chung của OpenTelemetry | Mức độ di chuyển và giới hạn |
|---|---|---|
| API instrumentation | API tạo span, metric và log record; ứng dụng gọi các giao diện chuẩn | Cao nếu mã ứng dụng chỉ dùng API chuẩn. Mã gọi trực tiếp SDK hoặc API độc quyền vẫn bị ràng buộc |
| SDK | Cấu hình provider, sampler, processor, exporter và xử lý dữ liệu | Khá cao khi dùng SDK tương thích; hành vi còn phụ thuộc phiên bản, cấu hình và tính năng SDK |
| Semantic conventions | Tên thuộc tính, ý nghĩa và cách mô tả tài nguyên, span, metric, sự kiện | Tăng khả năng hiểu chung; vẫn có khác biệt khi convention thay đổi phiên bản hoặc backend ánh xạ khác nhau |
| Context propagation | Truyền trace context và baggage qua ranh giới tiến trình, thường dùng W3C Trace Context | Cao khi mọi dịch vụ và thư viện cùng hỗ trợ; có thể đứt trace nếu một thành phần không truyền hoặc ghi đè context |
| OTLP | Định dạng và giao thức gửi traces, metrics, logs | Cao giữa các thành phần hỗ trợ cùng phiên bản và kiểu truyền; không bảo đảm backend giữ mọi trường hoặc có cùng cách truy vấn |
| Collector | Receiver, processor, exporter và pipeline xử lý telemetry | Tạo điểm chuyển đổi và định tuyến trung lập; thành phần mở rộng, cấu hình và phân phối Collector có thể khác nhau |
| Backend | Lưu trữ, truy vấn, cảnh báo, dashboard và phân tích | Thấp nhất: đây thường là lớp mang nhiều đặc trưng riêng của nhà cung cấp |

Có thể hình dung ranh giới trách nhiệm như sau:

```mermaid
flowchart LR
    A["Java / Spring Boot"] --> B["OpenTelemetry API hoặc Java Agent"]
    B --> C["OpenTelemetry SDK"]
    C -->|"OTLP"| D["OpenTelemetry Collector"]
    D --> E["Backend A"]
    D --> F["Backend B"]
    E --> G["Truy vấn, dashboard, cảnh báo A"]
    F --> H["Truy vấn, dashboard, cảnh báo B"]
```

Ứng dụng và Collector có thể giữ hợp đồng trao đổi ổn định trong khi backend thay đổi. Những truy vấn, dashboard và quy tắc cảnh báo thường cần được chuyển đổi hoặc viết lại ở lớp backend.

## 3. Phần nào thường di chuyển tốt?

### 3.1. Instrumentation dùng API chuẩn

Khi mã Java tạo span qua OpenTelemetry API, mã đó mô tả hoạt động của ứng dụng mà không cần biết dữ liệu cuối cùng được lưu ở đâu.

```java
Tracer tracer = GlobalOpenTelemetry.getTracer("com.example.orders", "1.0.0");

Span span = tracer.spanBuilder("order.reserve").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("order.type", orderType);
    reserveOrder();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

Trong ví dụ, span mô tả thao tác nghiệp vụ và thuộc tính `order.type` có số lượng giá trị tương đối giới hạn. Các thư viện được instrument và hỗ trợ context có thể tạo span con trong cùng trace. Mã ứng dụng không cần gọi SDK riêng của backend.

Khi dùng OpenTelemetry Java agent, nhiều thư viện Java phổ biến có thể được instrument tự động. Nhóm vận hành có thể cấu hình agent và endpoint OTLP bên ngoài ứng dụng. Cách này giảm lượng mã instrumentation thủ công, nhưng vẫn cần kiểm tra phiên bản agent, thư viện, framework và các điểm tích hợp thực tế.

### 3.2. Truyền telemetry bằng OTLP

OTLP (OpenTelemetry Protocol) là giao thức chuẩn để truyền traces, metrics và logs đến Collector hoặc backend hỗ trợ OTLP. Hai kiểu truyền phổ biến là gRPC và HTTP với Protobuf. Các cổng mặc định thường dùng là 4317 cho OTLP/gRPC và 4318 cho OTLP/HTTP.

Ví dụ cấu hình một ứng dụng Spring Boot chạy cùng Java agent:

```bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Có thể đặt cấu hình qua biến môi trường:

```bash
OTEL_SERVICE_NAME=orders-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=staging,service.version=1.4.0
```

Tên service và các resource attributes giúp phân biệt dịch vụ, môi trường và phiên bản khi dữ liệu đi qua nhiều thành phần. Trong môi trường thật, endpoint cần được bảo vệ bằng TLS và cơ chế xác thực phù hợp; không đặt token hoặc thông tin bí mật trong mã nguồn hay thuộc tính telemetry.

### 3.3. Dùng Collector làm ranh giới xuất dữ liệu

Collector nhận telemetry từ ứng dụng, xử lý theo pipeline rồi xuất đến backend. Khi ứng dụng chỉ gửi OTLP đến Collector, thay đổi backend thường chỉ cần điều chỉnh cấu hình exporter tại Collector.

Ví dụ cấu hình rút gọn cho một Collector:

```yaml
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
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Đây là cấu hình minh họa: endpoint, chứng thư, xác thực, giới hạn tài nguyên và các processor phải được điều chỉnh theo môi trường triển khai. Không phải bản phân phối Collector nào cũng đóng gói cùng một tập receiver, processor và exporter. Cần xác nhận thành phần được dùng có trong bản build đang chạy.

Collector cũng có thể lọc, thêm hoặc chuẩn hóa thuộc tính, định tuyến dữ liệu đến nhiều đích và áp dụng một số chính sách xử lý. Tuy nhiên, việc biến đổi phải được kiểm soát: xóa nhầm thuộc tính có thể làm mất khả năng liên kết trace, còn thêm nhãn có cardinality cao có thể làm tăng mạnh chi phí lưu trữ và truy vấn.

## 4. Vì sao khả năng tương tác vẫn có giới hạn?

### 4.1. Giao thức chung không đồng nghĩa ngữ nghĩa giống nhau

OTLP giúp chuẩn hóa cách biểu diễn và truyền dữ liệu. Backend vẫn có thể có quy tắc riêng về ánh xạ trường, lưu trữ, chỉ mục, truy vấn hoặc bỏ qua thuộc tính mà nó không hỗ trợ. Một lần export thành công chỉ chứng minh dữ liệu đã được chấp nhận ở mức giao thức; nó chưa chứng minh dữ liệu được diễn giải đầy đủ.

Ví dụ, hai backend đều nhận một span có status lỗi, exception event và các thuộc tính HTTP. Một backend có thể tự động hiển thị lỗi theo nhóm; backend còn lại có thể yêu cầu truy vấn hoặc cấu hình riêng. Dữ liệu đầu vào tương tự nhưng trải nghiệm phân tích không nhất thiết giống nhau.

### 4.2. Semantic conventions có phiên bản và phạm vi

Semantic conventions quy định tên và ý nghĩa của thuộc tính dùng trong telemetry, chẳng hạn thông tin về service, HTTP, database, messaging và runtime. Dùng đúng convention giúp công cụ và người vận hành hiểu dữ liệu nhất quán hơn.

Tuy vậy:

- Convention có thể được cập nhật; tên thuộc tính, trạng thái ổn định và cách diễn giải có thể thay đổi theo phiên bản.
- Instrumentation cũ và mới có thể phát ra các tên thuộc tính khác nhau trong cùng hệ thống.
- Backend có thể chỉ nhận diện một tập thuộc tính nhất định hoặc ánh xạ chúng sang mô hình riêng.
- Thuộc tính tùy chỉnh do ứng dụng tự đặt không tự động có ý nghĩa chung giữa các nhóm hoặc sản phẩm.

Nên ưu tiên semantic conventions phù hợp với phiên bản instrumentation đang dùng. Với thuộc tính riêng, hãy đặt tên có namespace rõ ràng, mô tả ý nghĩa, kiểu dữ liệu và vòng đời; tránh tái sử dụng tên chuẩn cho một ý nghĩa khác.

### 4.3. Mô hình metrics có những khác biệt khó quy đổi

Metrics có thể khác nhau về loại instrument, aggregation, temporality, đơn vị và cách xử lý histogram. Một backend có thể lưu histogram theo bucket tường minh; backend khác có thể chuyển đổi hoặc lưu theo mô hình khác. Điều đó ảnh hưởng đến percentile, phép tổng hợp và truy vấn sau khi di chuyển.

Cũng cần chú ý cardinality. Một metric có nhãn chứa user ID, order ID hoặc URL đầy đủ có thể tạo ra số chuỗi thời gian rất lớn. Backend có giới hạn cardinality và chính sách tính phí khác nhau, nên cùng một luồng metrics có thể có chi phí hoặc mức độ đầy đủ khác nhau.

Khi chuyển backend, hãy kiểm tra tối thiểu:

- Tên metric, mô tả và đơn vị.
- Kiểu instrument và phép aggregation.
- Cumulative hay delta temporality.
- Cấu trúc histogram và cách tính percentile.
- Tập nhãn, cardinality và chính sách loại bỏ dữ liệu.

### 4.4. Sampling ảnh hưởng đến dữ liệu có thể quan sát

Head sampling quyết định giữ hay bỏ trace từ sớm; tail sampling có thể quyết định sau khi Collector đã quan sát các span cần thiết. Khi một span đã bị loại bỏ trước khi đến backend, backend không thể khôi phục span đó từ dữ liệu còn lại.

Các backend có thể cung cấp thuật toán, giao diện và chính sách sampling riêng. Nếu ứng dụng, Collector và backend cùng thực hiện sampling, cần xác định rõ nơi ra quyết định để tránh tỷ lệ giữ dữ liệu khó giải thích. Với tail sampling, cần đánh giá bộ nhớ, độ trễ, khả năng gom đủ span và cách định tuyến các span của cùng trace đến cùng nơi xử lý.

### 4.5. Context propagation có thể bị đứt ở ranh giới dịch vụ

W3C Trace Context định nghĩa cách truyền trace context qua header HTTP. Khi mọi dịch vụ và thư viện đều đọc, giữ và chuyển tiếp context, trace có thể nối xuyên dịch vụ dù mỗi dịch vụ dùng backend khác nhau.

Trace có thể bị tách khi một thành phần:

- Không hỗ trợ propagation hoặc không được instrument.
- Tạo context mới thay vì tiếp tục context nhận được.
- Không truyền header qua gateway, message broker hoặc hàng đợi.
- Dùng định dạng propagation khác mà không có cấu hình tương thích.
- Chạy tác vụ bất đồng bộ nhưng không truyền context sang executor hoặc thread phù hợp.

Baggage có thể mang thông tin bổ sung qua các dịch vụ, nhưng cần giới hạn kích thước và nội dung. Không đưa mật khẩu, token, dữ liệu cá nhân hoặc thông tin nhạy cảm vào baggage hay span attributes. Chỉ chấp nhận và chuyển tiếp context từ nguồn đáng tin cậy theo chính sách của hệ thống.

### 4.6. Logs không tự động được liên kết giống nhau ở mọi backend

OpenTelemetry hỗ trợ mô hình dữ liệu logs và có thể gắn trace ID, span ID cùng resource attributes vào log record. Tuy nhiên, ứng dụng cần cấu hình bridge hoặc appender phù hợp để log thực sự mang context. Backend có thể ánh xạ severity, body, attributes và timestamp theo cách riêng.

Vì vậy, việc xuất logs thành công chưa đảm bảo chức năng nhảy từ log sang trace hoạt động. Cần xác minh các trường định danh được giữ nguyên và backend có hỗ trợ liên kết chúng.

### 4.7. Truy vấn, cảnh báo và dashboard thường mang tính đặc thù

Các sản phẩm quan sát có thể khác nhau về:

- Ngôn ngữ truy vấn và cách tổng hợp dữ liệu.
- Cơ chế tạo alert, cửa sổ đánh giá và xử lý missing data.
- Cách hiển thị service map, trace waterfall và dependency.
- Retention, phân tầng lưu trữ, quyền truy cập và phân quyền theo tenant.
- Cách tính phí theo volume, cardinality, số truy vấn hoặc thời gian lưu.

Những cấu hình này thường không nằm trong hợp đồng OTLP. Khi thay backend, nhóm cần lập danh mục và chuyển đổi chúng riêng.

## 5. Thiết kế ứng dụng Java/Spring Boot để dễ thay đổi backend

Một thiết kế có tính di động nên giữ ranh giới giữa mã nghiệp vụ, instrumentation, truyền dữ liệu và phân tích ở backend.

1. **Dùng OpenTelemetry API trong mã ứng dụng.** Tránh gọi trực tiếp API tracing hoặc metrics độc quyền trong logic nghiệp vụ. Nếu cần tính năng riêng của nhà cung cấp, đặt nó sau một adapter có ranh giới rõ ràng.
2. **Chọn một chiến lược instrumentation nhất quán.** Có thể dùng Java agent cho thư viện được hỗ trợ và API thủ công cho nghiệp vụ riêng. Kiểm tra xung đột nếu đồng thời dùng agent, starter hoặc SDK được cấu hình riêng.
3. **Chuẩn hóa resource attributes.** Thống nhất service name, service version, deployment environment và các thuộc tính nhận diện cần thiết. Không dùng các giá trị thay đổi theo từng request làm resource attributes.
4. **Ưu tiên semantic conventions.** Dùng tên thuộc tính chuẩn đúng ngữ nghĩa; ghi lại phiên bản convention và cách xử lý thuộc tính tùy chỉnh.
5. **Gửi OTLP đến Collector.** Để thông tin endpoint backend, chứng thư và thông tin xác thực ở cấu hình triển khai phù hợp. Ứng dụng không nên phải biết truy vấn hay cấu trúc lưu trữ của backend.
6. **Kiểm soát context và dữ liệu nhạy cảm.** Kiểm thử propagation qua HTTP, messaging và tác vụ bất đồng bộ; lọc dữ liệu bí mật trước khi export.
7. **Đặt cấu hình trong quản lý phiên bản.** Lưu cấu hình agent, SDK và Collector cùng quy trình triển khai; ghi rõ phiên bản và thay đổi cấu hình.
8. **Kiểm thử bằng dữ liệu thật đại diện.** Xác minh trace xuyên dịch vụ, metrics, logs, lỗi, sampling và các thuộc tính quan trọng ở đích nhận.

Cũng cần tránh hai cấu hình SDK cùng tranh quyền sở hữu provider hoặc tạo nhiều luồng telemetry trùng lặp. Với Spring Boot, kiểm tra thứ tự khởi tạo, cách cấu hình logging và context propagation của các executor, scheduler hoặc thư viện reactive mà ứng dụng đang dùng.

## 6. Ma trận đánh giá khi thay backend

| Hạng mục | Câu hỏi cần xác minh | Rủi ro khi di chuyển |
|---|---|---|
| Instrumentation | Mã ứng dụng có chỉ dùng OpenTelemetry API không? Agent có hỗ trợ phiên bản Java và thư viện đang chạy không? | Phải sửa mã hoặc thay đổi cấu hình instrument |
| OTLP | Backend mới hỗ trợ signal, transport và phiên bản dữ liệu nào? Có giữ các trường quan trọng không? | Export thành công nhưng thiếu dữ liệu |
| Resource và attributes | Tên, kiểu và ý nghĩa các thuộc tính có được giữ nguyên không? | Mất khả năng lọc hoặc nhóm dữ liệu |
| Traces | Parent-child, status, events, links và trace ID có được bảo toàn không? | Trace không đầy đủ hoặc sai quan hệ |
| Metrics | Temporality, histogram, đơn vị và cardinality có tương thích không? | Số liệu hoặc percentile thay đổi |
| Logs | Trace ID, span ID, severity và timestamp có được ánh xạ đúng không? | Mất liên kết log-trace |
| Sampling | Quyết định sampling được thực hiện ở đâu và theo chính sách nào? | Thiếu trace hoặc tỷ lệ giữ dữ liệu khác dự kiến |
| Context propagation | Header và context có đi qua mọi ranh giới dịch vụ không? | Trace bị đứt |
| Backend features | Truy vấn, alert, dashboard, retention và quyền truy cập đã được chuyển đổi chưa? | Vận hành bị gián đoạn dù telemetry vẫn đến |

Không nên chỉ dùng trạng thái “export thành công” làm tiêu chí nghiệm thu. Cần so sánh ý nghĩa của dữ liệu và khả năng sử dụng dữ liệu trong các tình huống chẩn đoán thực tế.

## 7. Ví dụ: chuyển từ backend A sang backend B

Giả sử các dịch vụ Spring Boot đang gửi telemetry trực tiếp đến backend A. Nếu ứng dụng đã phụ thuộc vào SDK độc quyền của A, việc chuyển đổi có thể yêu cầu thay thư viện, sửa mã instrumentation, cấu hình lại exporter và kiểm thử toàn bộ ứng dụng.

Nếu các dịch vụ dùng OpenTelemetry API hoặc Java agent và gửi OTLP đến Collector, quy trình có thể gọn hơn:

1. Kiểm kê traces, metrics, logs, resource attributes, semantic conventions và các thuộc tính tùy chỉnh đang phát ra.
2. Xác nhận backend B nhận được các signal cần thiết qua OTLP, cùng yêu cầu TLS, xác thực và giới hạn dữ liệu.
3. Cấu hình exporter của Collector trỏ đến B. Nếu cần so sánh, có thể định tuyến có kiểm soát đến cả A và B trong một khoảng thời gian; phải tính đến chi phí, dữ liệu nhạy cảm và khác biệt sampling.
4. Tạo một luồng yêu cầu kiểm thử đi qua nhiều dịch vụ. Đối chiếu trace ID, quan hệ span, status, exception, thời lượng và thuộc tính quan trọng.
5. So sánh metrics theo cùng cửa sổ thời gian, đơn vị và phương pháp tổng hợp; kiểm tra histogram, percentile và cardinality.
6. Kiểm tra log có trace ID và span ID, rồi xác nhận chức năng liên kết log-trace ở backend B.
7. Chuyển đổi truy vấn, dashboard, alert, retention và quyền truy cập; chạy song song các kịch bản chẩn đoán trước khi ngừng backend A.

Có thể giữ cấu hình OTLP ở phía ứng dụng ổn định và thay đổi tuyến xuất tại Collector. Đây là lợi ích lớn của ranh giới trung lập. Dù vậy, truy vấn và quy tắc cảnh báo vẫn cần được kiểm tra riêng vì chúng thuộc lớp chức năng của backend.

## 8. Checklist trước khi tuyên bố hệ thống có tính độc lập

- [ ] Mã nghiệp vụ không gọi trực tiếp API độc quyền của backend.
- [ ] Ứng dụng dùng OpenTelemetry API, SDK hoặc agent với phiên bản được kiểm soát.
- [ ] Traces, metrics và logs được gửi qua OTLP đến Collector hoặc đích hỗ trợ chuẩn.
- [ ] Resource attributes và semantic conventions được thống nhất, có tài liệu.
- [ ] Context propagation hoạt động qua HTTP, messaging và tác vụ bất đồng bộ.
- [ ] Sampling có một chính sách rõ ràng và có thể giải thích.
- [ ] Thuộc tính telemetry không chứa bí mật và không tạo cardinality ngoài kiểm soát.
- [ ] Collector có cấu hình receiver, processor, exporter và bảo mật được kiểm thử.
- [ ] Có kiểm thử xác minh nội dung dữ liệu ở backend thay thế.
- [ ] Truy vấn, dashboard, alert, retention và quyền truy cập có kế hoạch chuyển đổi.

## 9. Kết luận

OpenTelemetry làm giảm sự phụ thuộc nhà cung cấp bằng cách chuẩn hóa API, SDK, mô hình telemetry, semantic conventions, context propagation và OTLP. Collector cung cấp một điểm tiếp nhận và định tuyến giúp ứng dụng không phải gắn chặt với endpoint của từng backend.

Giới hạn xuất hiện ở nơi hợp đồng chung kết thúc: cách backend ánh xạ dữ liệu, mô hình metrics, sampling, truy vấn, cảnh báo, dashboard, retention và chi phí. Vì vậy, mục tiêu thực tế là giữ instrumentation và đường truyền telemetry đủ trung lập, đồng thời quản lý rõ các phần phụ thuộc backend. Một hệ thống chỉ được xem là di chuyển tốt khi dữ liệu sau chuyển đổi vẫn giữ đúng ngữ nghĩa và hỗ trợ được các tình huống vận hành cần thiết.
