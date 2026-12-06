# Quy ước ngữ nghĩa (semantic conventions) cho thao tác phổ biến

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích semantic conventions giúp các ứng dụng và thư viện đặt tên telemetry nhất quán như thế nào.
- Phân biệt resource attributes, instrumentation scope và attributes gắn với span, metric hoặc log record.
- Chọn tên span, attributes và metric phù hợp cho HTTP, RPC, database, messaging và xử lý lỗi.
- Áp dụng quy ước vào ứng dụng Java/Spring Boot, đồng thời kiểm soát cardinality và dữ liệu nhạy cảm.
- Đánh giá thay đổi phiên bản semantic conventions và kiểm thử dữ liệu trước khi đưa vào production.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất. Semantic conventions là nền tảng giúp các tín hiệu mô tả cùng một thao tác bằng những tên và ý nghĩa có thể hiểu chung, từ đó hỗ trợ chẩn đoán một request đi qua nhiều dịch vụ.

Hãy tưởng tượng hai dịch vụ cùng gọi một API. Dịch vụ thứ nhất ghi span attribute `http.status`, dịch vụ thứ hai ghi `status_code`, còn dịch vụ thứ ba ghi `response`. Dù cả ba trường đều có thể chứa mã HTTP, dashboard và truy vấn dùng chung sẽ phải xử lý nhiều cách đặt tên. Semantic conventions giải quyết vấn đề này bằng cách định nghĩa tên thuộc tính, kiểu dữ liệu và ý nghĩa cho các thao tác phổ biến.

## 1. Semantic conventions là gì?

Semantic conventions (quy ước ngữ nghĩa) là tập hợp quy tắc chuẩn hóa cách mô tả telemetry. Quy ước có thể định nghĩa:

- Tên span và span kind cho một thao tác.
- Tên attribute, kiểu dữ liệu và ý nghĩa của attribute.
- Tên metric, đơn vị, loại instrument và dimensions được khuyến nghị.
- Các trường của log record và cách liên kết log với trace.
- Resource attributes mô tả dịch vụ, môi trường, runtime hoặc nền tảng.

Semantic conventions không phải giao thức truyền dữ liệu và cũng không phải backend lưu trữ. Chúng mô tả ý nghĩa của dữ liệu. OTLP vận chuyển telemetry; SDK và instrumentation tạo dữ liệu theo quy ước; Collector có thể xử lý và định tuyến dữ liệu; backend lưu trữ và cung cấp truy vấn.

Khi nhiều dịch vụ dùng cùng một quy ước, người vận hành có thể áp dụng truy vấn, dashboard và cảnh báo chung. Ví dụ, nếu các HTTP server span đều dùng `http.request.method`, `http.route` và `http.response.status_code`, một truy vấn có thể phân tích lỗi HTTP trên nhiều dịch vụ mà không cần biết từng nhóm đã tự đặt tên trường ra sao.

### 1.1. Quy ước có phạm vi và phiên bản

OpenTelemetry duy trì semantic conventions cho nhiều miền như HTTP, RPC, database, messaging, exception, process, runtime và cloud. Các nhóm quy ước có thể có trạng thái ổn định khác nhau. Tên attribute hoặc metric cũng có thể được cập nhật khi quy ước tiến hóa.

Vì vậy, khi triển khai cần ghi rõ:

1. Nhóm quy ước đang áp dụng, ví dụ HTTP hoặc database.
2. Phiên bản instrumentation library/agent tạo dữ liệu.
3. Tên attribute hoặc metric thực tế được xuất.
4. Trạng thái ổn định và ghi chú migration của quy ước tương ứng.

Một số quy ước cũ được thay thế hoặc đổi tên theo thời gian. Ví dụ, các thuộc tính database cũ như `db.system` có thể xuất hiện trong telemetry của instrumentation đời trước, trong khi quy ước mới hơn dùng các trường cụ thể hơn như `db.system.name`. Không nên đổi tên hàng loạt bằng suy đoán; hãy đối chiếu tài liệu của đúng phiên bản instrumentation và kiểm tra dữ liệu thực tế.

## 2. Phân biệt Resource, Instrumentation Scope và Signal Attributes

Ba lớp thông tin này thường bị nhầm lẫn, nhưng chúng có vòng đời và phạm vi khác nhau.

### 2.1. Resource attributes: ai đang phát telemetry?

Resource mô tả thực thể phát ra telemetry, thường là một service instance hoặc một tiến trình. Resource được dùng chung cho các span, metric và log record phát ra từ resource đó.

| Attribute | Ví dụ | Ý nghĩa |
|---|---|---|
| `service.name` | `orders-api` | Tên dịch vụ ổn định. |
| `service.namespace` | `commerce` | Nhóm hoặc miền chứa dịch vụ. |
| `service.version` | `2.4.1` | Phiên bản ứng dụng. |
| `service.instance.id` | `orders-api-pod-7f9c` | Định danh instance nếu cần phân biệt các bản chạy. |
| `deployment.environment.name` | `production` | Môi trường triển khai. |
| `telemetry.sdk.name` | `opentelemetry` | SDK tạo telemetry. |
| `telemetry.sdk.language` | `java` | Ngôn ngữ của SDK. |
| `telemetry.sdk.version` | phiên bản SDK | Phiên bản SDK đang sử dụng. |

Resource nên chứa thông tin tương đối ổn định trong vòng đời instance. Không đưa `request.id`, `user.id`, URL cụ thể hoặc mã đơn hàng vào resource vì các giá trị này thay đổi theo từng request và làm tăng cardinality.

### 2.2. Instrumentation scope: thành phần nào tạo telemetry?

Instrumentation scope mô tả thư viện hoặc thành phần instrumentation tạo ra telemetry. Nó thường có tên và phiên bản riêng. Ví dụ, một instrumentation cho Spring Web có thể tạo span dưới scope của thư viện instrumentation đó; một thư viện nghiệp vụ khác có scope riêng.

Scope giúp phân biệt dữ liệu do Java agent, instrumentation library hoặc mã ứng dụng tạo ra. Scope không thay thế `service.name`: resource trả lời “dịch vụ nào phát dữ liệu?”, còn scope trả lời “thư viện nào instrument thao tác?”.

### 2.3. Attributes của từng signal: thao tác nào đang diễn ra?

Attributes mô tả một span, phép đo hoặc log record cụ thể. Ví dụ:

| Phạm vi | Ví dụ | Ý nghĩa |
|---|---|---|
| Span | `http.request.method=GET` | Phương thức của request HTTP. |
| Span | `http.response.status_code=503` | Mã phản hồi HTTP. |
| Metric | `http.request.method=GET` | Dimension để nhóm phép đo request. |
| Log record | `event.name=order.payment.failed` | Loại sự kiện được ghi lại. |
| Log record | `error.type=TimeoutException` | Loại lỗi liên quan đến log. |

Một attribute có thể xuất hiện ở nhiều signal nếu quy ước cho phép và có cùng ý nghĩa. Tuy nhiên, không phải mọi attribute đều nên được sao chép sang mọi signal. Metric cần dimensions có tập giá trị hữu hạn; span và log có thể mang chi tiết hơn nhưng vẫn phải kiểm soát chi phí và dữ liệu nhạy cảm.

## 3. Quy ước cho HTTP

HTTP là ranh giới phổ biến trong ứng dụng Spring Boot. Instrumentation có thể tạo server span khi nhận request và client span khi gọi dịch vụ khác.

### 3.1. HTTP server span

HTTP server span đại diện cho việc một dịch vụ xử lý request đến. Span thường có kind `SERVER`. Tên span nên phản ánh method và route template khi route đã được xác định, ví dụ `GET /orders/{orderId}`. Nếu chưa có route template, tên có thể chỉ dựa trên method.

Các attributes thường gặp:

| Attribute | Ví dụ | Ghi chú |
|---|---|---|
| `http.request.method` | `GET`, `POST` | Phương thức HTTP. |
| `http.route` | `/orders/{orderId}` | Route template do framework/router cung cấp. |
| `http.response.status_code` | `200`, `404`, `503` | Mã phản hồi nếu có. |
| `url.scheme` | `https` | Scheme của URL. |
| `server.address` | `orders.internal` | Địa chỉ server theo ngữ cảnh quy ước. |
| `server.port` | `8443` | Cổng server nếu có. |
| `network.protocol.version` | `1.1`, `2` | Phiên bản giao thức mạng. |

`http.route` nên là route template, không phải URL có ID thực tế. Ví dụ `/orders/{orderId}` phù hợp để nhóm metric; `/orders/928173` có thể tạo một giá trị mới cho mỗi request. Nếu framework không cung cấp route template, không nên tự đưa raw path vào `http.route`.

### 3.2. HTTP client span

HTTP client span đại diện cho lời gọi đi từ ứng dụng đến dịch vụ hoặc endpoint khác. Span thường có kind `CLIENT`. Các thuộc tính hữu ích gồm method, URL hoặc scheme phù hợp, địa chỉ server, cổng, mã phản hồi và thông tin mạng theo quy ước phiên bản đang dùng.

Không ghi query string hoặc URL đầy đủ nếu chúng có thể chứa token, email, thông tin cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm. `url.full` có thể hữu ích khi đã được lọc và kiểm soát, nhưng không nên thu thập mù quáng.

### 3.3. HTTP metrics

HTTP semantic conventions định nghĩa các metric như `http.server.request.duration` và `http.client.request.duration`; các phép đo thời gian thường dùng đơn vị giây. Instrumentation có thể ghi histogram để thể hiện phân bố latency.

Dimensions nên gồm các trường có tập giá trị hợp lý như method, route template, status code hoặc thuộc tính mạng được quy ước. Không dùng request ID, raw URL hoặc query string làm metric dimension.

### 3.4. Ví dụ request xuyên dịch vụ

Giả sử `web-api` nhận `POST /orders`, sau đó gọi `inventory-api` để kiểm tra tồn kho. Trace có thể gồm:

```text
web-api
  SERVER POST /orders
    INTERNAL order.reserve
      CLIENT GET inventory-api/items/{sku}
```

Các span cần có cùng trace context xuyên HTTP boundary. Server span của `web-api` mô tả request đến; span nội bộ mô tả nghiệp vụ; client span mô tả lời gọi đi. Instrumentation HTTP tự động thường đã tạo server/client span. Mã nghiệp vụ chỉ nên thêm span nội bộ khi cần ngữ nghĩa mà instrumentation kỹ thuật chưa cung cấp.

## 4. Quy ước cho RPC

RPC convention mô tả lời gọi thủ tục từ xa, thường gặp ở gRPC hoặc framework RPC khác. Span client/server phản ánh thao tác gọi method trên một service.

Các thuộc tính thường gặp trong quy ước RPC gồm:

| Attribute | Ví dụ | Ý nghĩa |
|---|---|---|
| `rpc.system` | `grpc` | Hệ thống RPC. |
| `rpc.service` | `inventory.v1.InventoryService` | Tên service được gọi. |
| `rpc.method` | `GetItem` | Tên method. |
| `rpc.response.status_code` | mã trạng thái RPC | Kết quả theo hệ thống RPC. |

Tên và trạng thái của một số thuộc tính RPC có thể thay đổi theo phiên bản conventions. Kiểm tra schema của instrumentation đang dùng trước khi viết truy vấn phụ thuộc vào tên trường.

Không nhầm status code của RPC với HTTP status code. Một gateway có thể nhận HTTP 200 nhưng RPC phía sau thất bại; cần xem span ở đúng ranh giới để biết thao tác nào lỗi. Với gRPC, status code của RPC thường cung cấp ngữ nghĩa lỗi cụ thể hơn HTTP status đơn thuần.

## 5. Quy ước cho database

Database instrumentation thường được cung cấp bởi Java agent hoặc instrumentation tương ứng với JDBC/driver. Span mô tả thao tác client truy cập cơ sở dữ liệu.

### 5.1. Attributes phổ biến

| Attribute | Ví dụ | Ý nghĩa |
|---|---|---|
| `db.system.name` | `postgresql` | Hệ quản trị database. |
| `db.namespace` | `orders` | Database hoặc namespace theo ngữ cảnh quy ước. |
| `db.operation.name` | `SELECT` | Thao tác database. |
| `server.address` | `db.internal` | Địa chỉ server database nếu có. |
| `server.port` | `5432` | Cổng server. |
| `db.query.text` | câu truy vấn đã xử lý | Nội dung truy vấn nếu được phép và cấu hình thu thập. |

Tên attribute database đã trải qua thay đổi giữa các thế hệ semantic conventions. Các hệ thống cũ có thể phát `db.system`, `db.name` hoặc `db.statement`; các quy ước mới hơn dùng tên cụ thể hơn. Khi nâng cấp instrumentation, hãy kiểm tra mapping và migration note trước khi thay truy vấn hoặc dashboard.

### 5.2. Bảo vệ nội dung truy vấn

SQL có thể chứa literal, email, token hoặc dữ liệu khách hàng. Không bật thu thập câu truy vấn đầy đủ mà không đánh giá chính sách bảo mật. Ưu tiên thông tin thao tác và loại database; nếu cần query text, hãy dùng cơ chế sanitization hoặc opt-in phù hợp để loại bỏ literal nhạy cảm.

Span name nên phản ánh thao tác ổn định, không chứa câu SQL đầy đủ hoặc giá trị bind parameter. Metrics database nên tập trung vào thời gian, lỗi và số thao tác với dimensions có giới hạn.

### 5.3. Database metrics

Các quy ước database client có metric như `db.client.operation.duration`, thường đo thời gian thao tác theo giây. Dùng histogram để phân tích phân bố latency. Có thể nhóm theo hệ quản trị, operation hoặc server phù hợp; tránh dùng query text, table name động hoặc connection ID làm dimensions nếu tạo cardinality cao.

## 6. Quy ước cho messaging

Messaging bao gồm gửi, nhận và xử lý message qua broker hoặc nền tảng hàng đợi. Các hệ thống thường gặp gồm Kafka, RabbitMQ, JMS và các dịch vụ cloud messaging.

### 6.1. Attributes và thao tác

Các thuộc tính thường gặp:

| Attribute | Ví dụ | Ý nghĩa |
|---|---|---|
| `messaging.system` | `kafka` | Hệ thống messaging. |
| `messaging.destination.name` | `orders.created` | Topic, queue hoặc destination. |
| `messaging.operation.type` | `publish`, `process` | Loại thao tác messaging. |
| `messaging.message.id` | ID do broker cấp | Định danh message khi phù hợp. |
| `messaging.consumer.group.name` | `billing-workers` | Nhóm consumer nếu có. |

Các attribute cụ thể phụ thuộc loại broker và phiên bản conventions. Không đưa message body hoặc dữ liệu bí mật vào span attributes. Message ID có thể có cardinality cao; chỉ thu thập khi có ích cho điều tra và không dùng làm metric dimension.

### 6.2. Producer, consumer và batch

Producer span mô tả thao tác gửi message; consumer span mô tả nhận hoặc xử lý message. Tùy mô hình broker, có thể có span riêng cho receive và process. Context thường được inject vào message headers để consumer extract và tiếp tục trace.

Khi một consumer xử lý một message, parent-child có thể diễn tả quan hệ trực tiếp. Khi một batch chứa nhiều message từ nhiều trace, một span duy nhất không thể có nhiều parent; span links có thể thể hiện các quan hệ nguồn. Hãy dựa vào instrumentation của broker và semantics của thao tác để chọn mô hình phù hợp.

### 6.3. Messaging metrics

Metrics messaging có thể đo thời gian publish/process, số message, kích thước batch hoặc backlog tùy hệ thống. Dùng destination, operation và consumer group khi tập giá trị có giới hạn. Không dùng message ID hoặc payload làm dimensions.

## 7. Quy ước cho exception và lỗi

Khi thao tác phát sinh lỗi, telemetry cần thể hiện cả loại thao tác và kết quả lỗi. Với traces, exception thường được ghi thành event trên span với các thuộc tính như:

| Attribute | Ví dụ | Ý nghĩa |
|---|---|---|
| `exception.type` | `java.net.SocketTimeoutException` | Kiểu exception. |
| `exception.message` | `Read timed out` | Thông điệp lỗi nếu được phép ghi. |
| `exception.stacktrace` | stack trace đã xử lý | Stack trace nếu được cấu hình và được phép. |
| `error.type` | loại lỗi theo convention của thao tác | Loại lỗi phục vụ phân tích. |

Trong OpenTelemetry Java API, `span.recordException(error)` có thể ghi exception event. Nếu thao tác thất bại, span status có thể được đặt thành `ERROR` theo ngữ nghĩa của thao tác. Không đặt mọi exception bị bắt và xử lý thành lỗi của toàn bộ request nếu ứng dụng đã phục hồi thành công.

Stack trace và exception message có thể chứa SQL, đường dẫn nội bộ, dữ liệu request hoặc thông tin bí mật. Cần lọc dữ liệu và phân quyền truy cập. Không đưa exception message vào metric label vì vừa có cardinality cao vừa có nguy cơ lộ dữ liệu.

## 8. Quy ước cho process và runtime Java

Resource attributes giúp phân biệt telemetry theo runtime và môi trường. Với ứng dụng Java, các thuộc tính process/runtime có thể mô tả tên và phiên bản runtime, process ID hoặc thông tin hệ điều hành tùy quy ước và instrumentation hỗ trợ.

Ví dụ:

| Attribute | Ví dụ | Ý nghĩa |
|---|---|---|
| `process.runtime.name` | `OpenJDK Runtime Environment` | Tên runtime Java. |
| `process.runtime.version` | phiên bản runtime | Phiên bản Java runtime. |
| `process.pid` | PID của tiến trình | Định danh process trong môi trường host. |
| `os.type` | `linux` | Loại hệ điều hành. |
| `host.name` | tên host | Máy hoặc node nơi process chạy. |

Không phải mọi resource detector đều thu thập cùng một tập thuộc tính. Trong container hoặc Kubernetes, thông tin host, container và pod có thể khác nhau tùy quyền truy cập và detector. Chỉ thêm detector cần thiết và kiểm tra xem dữ liệu có làm lộ topology nội bộ vượt quá phạm vi được phép hay không.

## 9. Áp dụng conventions trong Java/Spring Boot

### 9.1. Ưu tiên instrumentation có sẵn cho thao tác kỹ thuật

OpenTelemetry Java agent và instrumentation libraries thường đã tạo span cho HTTP, JDBC, messaging hoặc framework phổ biến. Các instrumentation này có thể áp dụng semantic conventions cho đúng loại thao tác.

Trước khi viết custom span cho một lời gọi HTTP hoặc JDBC, hãy kiểm tra agent đã tạo span hay chưa. Nếu tự tạo thêm span cho cùng thao tác, trace có thể có hai span tương đương và gây khó hiểu. Dùng custom span cho ranh giới nghiệp vụ mà instrumentation kỹ thuật không thể suy ra.

### 9.2. Custom span cho thao tác nghiệp vụ

Ví dụ một span nội bộ cho thao tác giữ hàng:

```java
Span span = tracer.spanBuilder("order.reserve")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    span.setAttribute("app.order.channel", channel);
    span.setAttribute("app.inventory.policy", policyName);
    inventoryService.reserve(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Ví dụ giả định `tracer` đã được inject từ OpenTelemetry API. `app.order.channel` và `app.inventory.policy` là thuộc tính riêng của ứng dụng, không phải thuộc tính semantic convention chung. Nhóm nên dùng namespace riêng, mô tả rõ ý nghĩa và giữ tập giá trị có kiểm soát. Không thêm order ID vào tên span hoặc metric dimensions.

### 9.3. Custom metrics

Nếu không có metric convention phù hợp cho một phép đo nghiệp vụ, có thể tạo metric riêng với tên và đơn vị rõ ràng:

```java
DoubleHistogram processingDuration = meter.histogramBuilder(
        "app.order.processing.duration")
    .setDescription("Time spent processing an order")
    .setUnit("s")
    .build();

processingDuration.record(durationSeconds, Attributes.of(
    AttributeKey.stringKey("app.order.channel"), channel));
```

Đây là ví dụ metric tùy chỉnh. Nếu OpenTelemetry đã có semantic convention phù hợp cho thao tác kỹ thuật, nên dùng convention đó thay vì tạo tên metric mới. Metric tùy chỉnh cần có đơn vị, mô tả, loại instrument và dimensions nhất quán.

### 9.4. Spring Observation và Micrometer

Spring Observation có thể tạo metrics và tracing thông qua handlers. Khi dùng Micrometer Tracing bridge với OpenTelemetry, span do Observation tạo có thể được chuyển sang OpenTelemetry tracing implementation. Các conventions của Spring/Micrometer có thể ánh xạ sang một tập thuộc tính hoặc tên metric riêng; không nên giả định mọi tên đều trùng với OpenTelemetry semantic conventions.

Nếu cần dữ liệu theo quy ước OTel, hãy kiểm tra mapping do phiên bản bridge/instrumentation tạo ra. Với thao tác nghiệp vụ, ObservationConvention hoặc OTel API có thể được dùng để chuẩn hóa tên và attributes. Cần tránh để Spring Observation, Java agent và custom instrumentation cùng tạo span cho một boundary mà không có chủ ý.

## 10. Cardinality, quyền riêng tư và chất lượng dữ liệu

Semantic conventions chuẩn hóa tên và ý nghĩa; chúng không tự bảo đảm dữ liệu an toàn hoặc chi phí thấp. Mỗi signal cần có quy tắc riêng.

### 10.1. Cardinality

Cardinality là số lượng giá trị khác nhau của một dimension hoặc tổ hợp dimensions. Metric có cardinality cao có thể làm tăng số time series, bộ nhớ và chi phí truy vấn.

| Giá trị | Dùng cho metrics? | Dùng cho traces/logs? |
|---|---|---|
| HTTP method | Thường phù hợp | Phù hợp |
| Route template | Thường phù hợp nếu route được chuẩn hóa | Phù hợp |
| HTTP status code | Thường phù hợp | Phù hợp |
| Order channel với tập hữu hạn | Có thể phù hợp | Phù hợp |
| Request ID | Không | Chỉ khi cần và được kiểm soát |
| User ID/email | Không | Tránh hoặc chỉ dùng theo chính sách dữ liệu nghiêm ngặt |
| Raw URL/query string | Thường không | Chỉ khi đã lọc và có lý do rõ ràng |
| Exception message | Không | Cần lọc trước khi ghi |

### 10.2. Dữ liệu nhạy cảm

Không thu thập token, password, cookie, authorization header, payload thanh toán hoặc dữ liệu cá nhân chỉ vì instrumentation có thể đọc được chúng. Hãy xác định trường nào được phép thu thập, lọc tại ứng dụng hoặc Collector và giới hạn quyền truy cập backend.

Collector processor có thể lọc hoặc xóa attribute, nhưng dữ liệu nhạy cảm đã rời khỏi ứng dụng vẫn có thể đi qua mạng hoặc xuất hiện trong log trung gian. Kiểm soát ngay tại nguồn luôn cần thiết.

### 10.3. Tính nhất quán giữa các signal

Resource identity nên nhất quán giữa traces, metrics và logs. Nếu traces dùng `service.name=orders-api` nhưng metrics dùng tên khác, người vận hành khó đối chiếu. Tương tự, tên route hoặc operation nên có cùng ý nghĩa ở span và metric khi cùng mô tả một thao tác.

Không ép tất cả attributes xuất hiện trên mọi signal. Hãy chọn theo mục tiêu: resource nhận diện dịch vụ; span attributes mô tả thao tác; metric attributes tạo dimensions truy vấn; log attributes mô tả sự kiện cụ thể.

## 11. Migration và kiểm thử semantic conventions

### 11.1. Kiểm kê trước khi nâng cấp

Khi nâng Java agent, instrumentation library hoặc Spring Boot, cần kiểm tra thay đổi semantic conventions. Một phiên bản mới có thể đổi tên attribute, thay đổi span name, thêm trường hoặc thay đổi trạng thái ổn định.

Quy trình migration nên gồm:

1. Lưu lại phiên bản agent, SDK, instrumentation libraries và Spring Boot.
2. Thu mẫu telemetry trước nâng cấp: span names, attributes, metric names, units và resource.
3. Đọc ghi chú migration của đúng phiên bản, đặc biệt các quy ước được chuyển đổi hoặc có opt-in.
4. Chạy test với phiên bản mới và so sánh dữ liệu thực tế.
5. Cập nhật dashboard, alert, truy vấn và chính sách lọc nếu schema thay đổi.
6. Triển khai theo từng môi trường và theo dõi dữ liệu thiếu/trùng sau nâng cấp.

Một số instrumentation có cơ chế opt-in để chuyển từ quy ước cũ sang quy ước mới. Tên biến và giá trị hỗ trợ phụ thuộc component/version; hãy dùng tài liệu migration của component thay vì sao chép cấu hình từ một phiên bản khác.

### 11.2. Kiểm thử nội dung span

Với instrumentation thủ công, dùng in-memory exporter hoặc test SDK để xác minh:

- Span name và span kind đúng với thao tác.
- Attribute dùng đúng tên, kiểu dữ liệu và ý nghĩa.
- Resource và instrumentation scope được gắn đúng.
- Parent/child hoặc span links phản ánh quan hệ thực tế.
- Status và exception event được ghi nhận đúng.
- Không có dữ liệu nhạy cảm hoặc cardinality ngoài dự kiến.

Với Java agent, chạy integration test trong JVM có gắn agent và kiểm tra span từ HTTP, JDBC, messaging. Không chỉ kiểm tra số lượng span; cần xác minh schema và quan hệ giữa các span.

### 11.3. Kiểm thử metrics và logs

Với metrics, xác minh tên, đơn vị, instrument type, attributes và số chuỗi thời gian. Với logs, xác minh timestamp, severity, body, resource, instrumentation scope và trace context khi có span hiện hành. Kiểm tra cùng một thao tác không bị xuất hai metric hoặc log record do nhiều đường instrumentation.

## 12. Những lỗi thiết kế thường gặp

- **Đưa mọi thông tin vào resource.** Resource mô tả service instance; request ID và user ID thuộc phạm vi thao tác.
- **Dùng raw URL làm route.** Route template giúp nhóm dữ liệu; URL động có thể làm tăng cardinality và lộ dữ liệu.
- **Dùng query text làm span name.** Tên span cần ổn định; query text có thể chứa literal nhạy cảm.
- **Dùng exception message làm metric label.** Giá trị này có cardinality cao và có thể chứa dữ liệu bí mật.
- **Tự đặt lại tên attribute đã có semantic convention.** Điều này làm giảm khả năng dùng chung dashboard và truy vấn.
- **Giả định tên attribute cũ vẫn đúng sau nâng cấp.** Cần kiểm tra migration và telemetry thực tế.
- **Tạo custom span cho thao tác agent đã instrument.** Có thể tạo span trùng hoặc làm sai cấu trúc trace.
- **Cho rằng Collector sẽ sửa mọi schema không nhất quán.** Collector có thể xử lý dữ liệu, nhưng quy ước đúng cần được áp dụng từ nguồn.

## 13. Checklist tự đánh giá

- [ ] Tôi phân biệt semantic conventions với OTLP, SDK, Collector và backend.
- [ ] Tôi phân biệt resource, instrumentation scope và attributes của từng signal.
- [ ] Tôi biết các thuộc tính HTTP cơ bản và dùng route template thay cho raw path.
- [ ] Tôi nhận biết được thuộc tính RPC, database và messaging phù hợp với thao tác.
- [ ] Tôi biết cách ghi exception event và status mà không làm lộ thông tin nhạy cảm.
- [ ] Tôi đặt resource attributes nhất quán cho traces, metrics và logs.
- [ ] Tôi chọn dimensions có cardinality hợp lý cho metrics.
- [ ] Tôi kiểm tra instrumentation có sẵn trước khi viết custom span.
- [ ] Tôi kiểm thử tên, kind, attributes, resource, scope và quan hệ span.
- [ ] Tôi có quy trình kiểm tra migration khi nâng agent, SDK hoặc framework.

## Kết luận

Semantic conventions giúp telemetry của ứng dụng Java/Spring Boot có tên và ý nghĩa nhất quán giữa HTTP, RPC, database, messaging, exception và runtime. Để dùng đúng, cần tách resource attributes, instrumentation scope và attributes của từng signal; chọn route, operation và dimensions ổn định; kiểm soát cardinality và dữ liệu nhạy cảm; đồng thời theo dõi thay đổi quy ước khi nâng phiên bản. Instrumentation tự động nên đảm nhiệm các thao tác kỹ thuật đã được hỗ trợ, còn custom span và metric bổ sung ngữ nghĩa nghiệp vụ có giá trị. Khi schema được kiểm thử và quản lý, traces, metrics và logs có thể được liên kết và truy vấn hiệu quả qua Collector và backend.
