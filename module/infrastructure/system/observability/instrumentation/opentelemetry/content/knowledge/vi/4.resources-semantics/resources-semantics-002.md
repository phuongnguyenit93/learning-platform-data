# Phân biệt resource attributes và thuộc tính của từng sự kiện

OpenTelemetry dùng thuộc tính (attributes) để bổ sung ngữ cảnh cho traces, metrics và logs. Tuy nhiên, không phải mọi thuộc tính đều có cùng phạm vi. **Resource attributes** mô tả thực thể phát ra telemetry, chẳng hạn dịch vụ, tiến trình, container hoặc máy chủ. **Thuộc tính của từng sự kiện** mô tả một thao tác, phép đo hoặc bản ghi log cụ thể, chẳng hạn phương thức HTTP, mã kết quả, loại đơn hàng hoặc lỗi xảy ra trong một lần xử lý.

Đặt thuộc tính đúng phạm vi giúp dữ liệu có thể được nhóm và truy vấn nhất quán. Nếu đưa dữ liệu của từng request vào Resource, mọi telemetry có thể bị gắn sai ngữ cảnh. Nếu đưa thông tin định danh ổn định của dịch vụ vào từng span hoặc từng log, dữ liệu bị lặp và việc phân tích trở nên khó khăn hơn.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, nội dung này tập trung vào ứng dụng Java/Spring Boot phát traces, metrics và logs qua OpenTelemetry SDK hoặc Java agent, sau đó xuất dữ liệu qua Collector.

## 1. Hai câu hỏi khác nhau: ai phát dữ liệu và sự kiện nào đã xảy ra?

Khi đọc một bản ghi telemetry, người vận hành thường cần trả lời hai câu hỏi:

- **Ai hoặc thành phần nào đã phát telemetry?** Đây là vai trò của Resource.
- **Điều gì đã xảy ra trong lần xử lý cụ thể?** Đây là vai trò của thuộc tính gắn với span, log record, metric measurement hoặc span event.

Ví dụ, dịch vụ `checkout-service` chạy phiên bản `2.3.0` trong môi trường `production`. Một request cụ thể gọi HTTP method `POST`, xử lý đơn hàng loại `express` và kết thúc với trạng thái lỗi. Ta có thể biểu diễn:

| Phạm vi | Thuộc tính | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- | --- |
| Resource | `service.name` | `checkout-service` | Dịch vụ phát telemetry |
| Resource | `service.version` | `2.3.0` | Phiên bản đang chạy |
| Resource | `deployment.environment.name` | `production` | Môi trường triển khai |
| Span | `http.request.method` | `POST` | Phương thức của request cụ thể |
| Span | `order.type` | `express` | Loại đơn hàng đang xử lý |
| Span | `error.type` | `PaymentTimeout` | Loại lỗi trong thao tác |
| Log record | `event.name` | `payment.authorization.failed` | Sự kiện được ghi log |
| Metric point | `order.channel` | `mobile` | Chiều phân nhóm phép đo |

Resource attributes có phạm vi gắn với thực thể phát telemetry. Khi một dịch vụ tạo nhiều span và log record, những dữ liệu này có thể dùng chung Resource. Thuộc tính sự kiện có phạm vi hẹp hơn và thay đổi theo thao tác hoặc phép đo.

## 2. Resource trong OpenTelemetry

Resource là tập thuộc tính mô tả thực thể tạo telemetry. Thực thể có thể là một dịch vụ logic, một tiến trình, một container, một pod, một máy ảo hoặc một host. Resource giúp backend biết dữ liệu đến từ đâu mà không cần lặp lại thông tin đó trong từng sự kiện.

Các thuộc tính Resource phổ biến:

| Thuộc tính | Mục đích | Ví dụ |
| --- | --- | --- |
| `service.name` | Tên logic của dịch vụ | `checkout-service` |
| `service.namespace` | Nhóm hoặc miền chứa dịch vụ | `commerce` |
| `service.version` | Phiên bản ứng dụng | `2.3.0` |
| `service.instance.id` | Định danh một instance | `checkout-pod-7f8c9` |
| `deployment.environment.name` | Môi trường triển khai | `production` |
| `host.name` | Tên máy chủ | `node-03` |
| `container.id` | Định danh container | Giá trị do runtime cấp |
| `k8s.namespace.name` | Namespace Kubernetes | `commerce` |
| `k8s.pod.name` | Tên pod | `checkout-7f8c9d` |
| `cloud.region` | Vùng cloud | `ap-southeast-1` |

Không phải ứng dụng nào cũng cần tất cả thuộc tính trên. Hãy chọn thuộc tính phản ánh đúng môi trường chạy và có thể được thu thập đáng tin cậy. Với ứng dụng Spring Boot, `service.name`, `service.version` và `deployment.environment.name` thường là điểm khởi đầu hữu ích.

### 2.1 Resource có phạm vi ổn định

Resource mô tả nguồn phát dữ liệu trong một khoảng thời gian xác định. Trong một tiến trình Spring Boot, thông thường mọi span được tạo từ cùng TracerProvider sẽ mang cùng Resource. Metrics và logs cũng có Resource riêng của provider tương ứng.

Một tiến trình có thể phát nhiều sự kiện:

- Request A gọi endpoint `POST /orders`.
- Request B gọi endpoint `GET /orders/{id}`.
- Một tác vụ nền xử lý hàng đợi.
- Một log ghi nhận kết nối database bị timeout.
- Một metric ghi nhận số request đang hoạt động.

Nếu tất cả được phát bởi cùng một dịch vụ và cùng một instance, chúng có thể chia sẻ Resource. Thuộc tính của từng thao tác vẫn khác nhau.

Resource không có nghĩa là mọi thuộc tính đều bất biến vĩnh viễn. Ví dụ, `service.version` thay đổi khi triển khai phiên bản mới và `service.instance.id` thay đổi khi instance được thay thế. Điểm quan trọng là các thuộc tính Resource mô tả danh tính của thực thể phát telemetry trong vòng đời mà Resource đó đại diện, không mô tả từng request riêng lẻ.

### 2.2 Resource được gắn vào telemetry như thế nào?

Trong SDK, Resource được cấu hình ở provider hoặc thành phần tương ứng. Khi SDK xuất dữ liệu, Resource đi kèm các bản ghi telemetry do provider đó quản lý. Backend có thể dùng Resource để lọc hoặc nhóm dữ liệu theo dịch vụ, phiên bản, instance và môi trường.

Java agent thường tự tạo Resource từ các giá trị cấu hình và thông tin môi trường mà nó phát hiện được. Nếu tự cấu hình SDK trong ứng dụng, nhóm phát triển có thể tạo Resource rõ ràng rồi gắn vào provider.

Ví dụ minh họa với OpenTelemetry Java SDK:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;

Resource resource = Resource.getDefault().merge(
    Resource.create(
        Attributes.of(
            AttributeKey.stringKey("service.name"), "checkout-service",
            AttributeKey.stringKey("service.version"), "2.3.0",
            AttributeKey.stringKey("deployment.environment.name"), "production",
            AttributeKey.stringKey("service.namespace"), "commerce"
        )
    )
);

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .build();
```

Ví dụ này cho thấy Resource mặc định có thể được kết hợp với các thuộc tính do ứng dụng khai báo. Trong ứng dụng thực tế, cần quản lý vòng đời provider và đóng nó khi tiến trình dừng. Nếu Java agent hoặc Spring Boot starter đã quản lý SDK, hãy sử dụng cấu hình của cơ chế đó thay vì tạo một TracerProvider độc lập cho từng service.

## 3. Thuộc tính của từng sự kiện

Thuộc tính sự kiện mô tả một thao tác, một bản ghi hoặc một phép đo. Trong OpenTelemetry, thuộc tính có thể xuất hiện ở nhiều nơi và mỗi nơi có ngữ nghĩa riêng.

| Nơi gắn thuộc tính | Phạm vi | Ví dụ |
| --- | --- | --- |
| Span attributes | Một span | `http.request.method=POST` |
| Span event attributes | Một sự kiện bên trong span | `retry.number=2` |
| Log record attributes | Một bản ghi log | `payment.provider=bank-a` |
| Metric measurement attributes | Phép đo được ghi và các điểm dữ liệu sau aggregation | `order.channel=mobile` |
| Resource attributes | Thực thể phát telemetry | `service.name=checkout-service` |

### 3.1 Span attributes

Span attributes mô tả thao tác mà span đại diện. Chúng có thể cho biết endpoint, phương thức HTTP, tên thao tác database, loại nghiệp vụ, trạng thái hoặc nguyên nhân lỗi.

Ví dụ:

```java
span.setAttribute("order.type", "express");
span.setAttribute("order.payment.method", "card");
span.setAttribute("inventory.reservation.result", "success");
```

Các thuộc tính này chỉ có ý nghĩa đối với span đang được cập nhật. Một span khác trong cùng tiến trình có thể mang giá trị khác. Không nên đưa `order.type` hoặc `payment.method` vào Resource vì đó là dữ liệu của thao tác, không phải danh tính dịch vụ.

Span attributes phù hợp để điều tra một trace cụ thể. Tuy nhiên, cần giới hạn số lượng, kích thước và độ nhạy cảm của chúng. Tránh ghi toàn bộ request body, câu lệnh truy vấn có dữ liệu người dùng hoặc các chuỗi định danh bí mật.

### 3.2 Span event attributes

Một span có thể chứa các event đánh dấu mốc quan trọng bên trong thao tác. Event có tên, timestamp và tập attributes riêng.

Ví dụ một span xử lý thanh toán có thể ghi event `payment.retry` khi hệ thống thử lại:

```java
span.addEvent(
    "payment.retry",
    Attributes.of(
        AttributeKey.longKey("retry.number"), 2L,
        AttributeKey.stringKey("retry.reason"), "temporary_unavailable"
    )
);
```

Ở đây, `retry.number` mô tả lần thử lại cụ thể. Nó không phải Resource attribute và cũng không nhất thiết là thuộc tính chung của toàn span. Khi một span có nhiều event, mỗi event có thể mang tập thuộc tính khác nhau.

Event hữu ích để ghi các mốc có ý nghĩa mà không cần tạo một span con cho mọi chi tiết nhỏ. Nếu thao tác có thời lượng riêng, ranh giới bắt đầu/kết thúc và cần quan hệ cha-con rõ ràng, một span con có thể phù hợp hơn.

### 3.3 Log record attributes

Log record mô tả một sự kiện được ghi lại tại một thời điểm. Attributes bổ sung thông tin có cấu trúc cho log, chẳng hạn tên thành phần, loại lỗi, mã kết quả hoặc tên thao tác.

Ví dụ một log lỗi thanh toán có thể mang:

```text
event.name = payment.authorization.failed
payment.provider = bank-a
error.type = PaymentTimeout
retry.number = 2
```

Khi log được phát trong context của span hiện hành, log record có thể mang trace ID và span ID để liên kết với trace. Trace context và log attributes vẫn có vai trò riêng: trace ID liên kết bản ghi với luồng xử lý; các attributes giải thích sự kiện log.

Không nên lặp lại mọi Resource attributes trong nội dung log nếu pipeline đã giữ Resource. Việc lặp lại có thể làm log phình to và gây khác biệt nếu một nguồn cập nhật tên dịch vụ nhưng nguồn khác không cập nhật.

### 3.4 Metric measurement attributes

Metric attributes là các chiều phân nhóm phép đo. Ví dụ, Counter đếm số đơn hàng có thể ghi phép đo với thuộc tính `order.channel` hoặc `order.result`.

```java
Counter processedOrders = meter
    .counterBuilder("orders.processed")
    .setDescription("Number of orders processed")
    .setUnit("{order}")
    .build();

processedOrders.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("order.channel"), "mobile",
        AttributeKey.stringKey("order.result"), "success"
    )
);
```

Backend có thể tổng hợp số đơn theo channel hoặc result. Những thuộc tính này trở thành chiều dữ liệu của metric sau quá trình aggregation. Nếu thêm `order.id`, mỗi đơn hàng có thể tạo một chuỗi thời gian riêng, khiến cardinality tăng rất lớn.

Metric attributes cần được lựa chọn nghiêm ngặt hơn span attributes vì mỗi tổ hợp thuộc tính có thể tạo một chuỗi thời gian hoặc series riêng. Hãy ưu tiên các tập giá trị nhỏ, ổn định như `payment.method`, `region` hoặc `result` khi chúng thực sự cần thiết.

## 4. Phân biệt Resource, Context và Instrumentation Scope

Resource không phải là context của trace và cũng không phải instrumentation scope. Ba khái niệm này thường xuất hiện cùng nhau trong telemetry nhưng trả lời các câu hỏi khác nhau.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Resource | Thực thể nào phát telemetry? | `service.name=checkout-service` |
| Context | Thao tác hiện tại thuộc trace/span nào? | Trace ID, span ID, baggage |
| Instrumentation scope | Thư viện nào tạo telemetry? | `com.example.checkout`, phiên bản `1.2.0` |

**Resource** thường gắn với dịch vụ hoặc tiến trình. **Context** mang ngữ cảnh thực thi qua các ranh giới thread, request và dịch vụ. **Instrumentation scope** định danh thư viện hoặc thành phần instrumentation đã phát telemetry.

Ví dụ, một span có thể đồng thời có:

- Resource: `service.name=checkout-service`, `service.version=2.3.0`.
- Context: trace ID và span ID của request hiện hành.
- Instrumentation scope: `com.example.checkout`, phiên bản `1.2.0`.
- Span attributes: `order.type=express`, `http.request.method=POST`.

Không nên đưa trace ID vào Resource vì trace ID thay đổi theo từng trace. Không nên đưa tên thư viện instrumentation vào Resource nếu mục đích là xác định nguồn tạo telemetry ở cấp thư viện; đó là vai trò của instrumentation scope.

Resource cũng không tự động được truyền qua HTTP header như trace context. Khi dịch vụ A gọi dịch vụ B, trace context có thể được inject để B tiếp tục trace. Dịch vụ B vẫn phát telemetry với Resource của chính nó, ví dụ `service.name=payment-service`. Nhờ vậy, một trace có thể chứa span từ nhiều Resource khác nhau.

## 5. Semantic conventions áp dụng ở đúng phạm vi

Semantic conventions là các quy ước chuẩn hóa tên thuộc tính, tên span, metric và cấu trúc dữ liệu cho công nghệ hoặc miền nghiệp vụ. Quy ước giúp backend có thể truy vấn cùng một cách giữa các ứng dụng.

Một số ví dụ:

| Phạm vi | Thuộc tính theo quy ước | Mục đích |
| --- | --- | --- |
| Resource | `service.name` | Nhận diện dịch vụ |
| Resource | `service.version` | Nhận diện phiên bản |
| Resource | `deployment.environment.name` | Nhận diện môi trường |
| HTTP span | `http.request.method` | Phương thức request |
| HTTP span | `http.response.status_code` | Mã trạng thái response |
| HTTP span | `url.path` | Đường dẫn URL theo quy ước áp dụng |
| Database span | `db.system.name` | Hệ quản trị database |
| Error | `error.type` | Loại lỗi |

Tên thuộc tính và trạng thái ổn định có thể thay đổi theo phiên bản semantic conventions. Khi triển khai, hãy tham khảo quy ước của phiên bản OpenTelemetry đang dùng và tránh tự đặt tên thay thế nếu đã có thuộc tính chuẩn tương đương.

Semantic conventions không tự quyết định thuộc tính là Resource hay span attribute chỉ dựa vào tên. Phạm vi được xác định bởi định nghĩa của thuộc tính. Ví dụ, `service.name` là Resource attribute; `http.request.method` thuộc ngữ cảnh thao tác HTTP. Gắn một thuộc tính đúng tên nhưng sai phạm vi vẫn tạo ra dữ liệu khó hiểu hoặc không tương thích với truy vấn.

## 6. Cách quyết định một thuộc tính thuộc Resource hay sự kiện

Trước khi thêm một thuộc tính, hãy tự hỏi:

1. Giá trị này mô tả dịch vụ hoặc instance phát telemetry trong suốt vòng đời của Resource không?
2. Giá trị này có thay đổi giữa các request, span, log hoặc phép đo không?
3. Người vận hành muốn lọc dữ liệu theo nguồn phát hay theo thao tác đã xảy ra?
4. Thuộc tính này có cardinality cao hoặc chứa dữ liệu nhạy cảm không?
5. Semantic conventions có định nghĩa sẵn tên và phạm vi cho thuộc tính này không?

Có thể dùng quy tắc thực tế sau:

| Câu hỏi | Nên dùng |
| --- | --- |
| Dịch vụ nào phát dữ liệu? | Resource: `service.name` |
| Phiên bản dịch vụ nào đang chạy? | Resource: `service.version` |
| Instance hoặc pod nào phát dữ liệu? | Resource: `service.instance.id`, `k8s.pod.name` |
| Request dùng HTTP method nào? | Span attribute |
| Một thao tác thanh toán thất bại vì sao? | Span attribute hoặc log attribute |
| Metric cần nhóm theo kênh bán hàng nào? | Metric measurement attribute |
| Lần retry thứ mấy trong span? | Span event attribute hoặc span attribute tùy ngữ nghĩa |
| Thư viện instrumentation nào tạo span? | Instrumentation scope |

Nếu giá trị thay đổi theo request hoặc theo từng sự kiện, đó thường không phải Resource attribute. Nếu giá trị nhận diện dịch vụ, instance hoặc môi trường phát telemetry, Resource thường là vị trí phù hợp.

## 7. Cấu hình Resource trong Java/Spring Boot

Khi dùng OpenTelemetry Java agent, Resource có thể được cấu hình qua biến môi trường:

```bash
OTEL_SERVICE_NAME=checkout-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.3.0,deployment.environment.name=production
```

`OTEL_SERVICE_NAME` đặt tên logic cho dịch vụ. `OTEL_RESOURCE_ATTRIBUTES` bổ sung các Resource attributes khác. Theo quy tắc cấu hình OpenTelemetry, giá trị `OTEL_SERVICE_NAME` được ưu tiên cho `service.name` khi có xung đột với thuộc tính cùng tên trong `OTEL_RESOURCE_ATTRIBUTES`.

Với Java agent, có thể truyền các biến này vào container hoặc cấu hình deployment. Với SDK tự quản lý trong ứng dụng Spring Boot, Resource có thể được tạo trong cấu hình bean và gắn vào provider. Cần tránh để agent và một SDK tự tạo cùng phát telemetry độc lập nếu mục tiêu là một pipeline thống nhất.

### 7.1 Phân biệt service.name và service.instance.id

Hai thuộc tính này thường bị dùng nhầm:

- `service.name` nhận diện dịch vụ logic. Mọi replica của cùng một dịch vụ nên dùng cùng tên.
- `service.instance.id` phân biệt từng instance. Mỗi replica hoặc tiến trình có thể có giá trị riêng.

Ví dụ:

| Instance | `service.name` | `service.instance.id` |
| --- | --- | --- |
| Pod A | `checkout-service` | `checkout-7f8c9` |
| Pod B | `checkout-service` | `checkout-4b2d1` |
| Pod C | `checkout-service` | `checkout-a83e0` |

Nếu đặt pod name vào `service.name`, backend có thể hiểu mỗi pod là một dịch vụ khác nhau, làm phân mảnh dashboard và cảnh báo. Nếu đặt cùng một instance ID cho mọi replica, người vận hành sẽ khó xác định instance gây lỗi.

### 7.2 Môi trường và phiên bản

`deployment.environment.name` phân biệt staging, production hoặc môi trường khác theo quy ước của tổ chức. `service.version` cho phép so sánh hành vi giữa các phiên bản phát hành.

Không nên gắn build timestamp hoặc commit hash vào `service.name`. Những giá trị đó thuộc về phiên bản hoặc metadata triển khai nếu cần thiết. Tên dịch vụ cần ổn định để dashboard và cảnh báo có thể theo dõi qua nhiều lần release.

## 8. Cardinality và chi phí dữ liệu

Cardinality là số lượng tổ hợp giá trị thuộc tính có thể xuất hiện trong dữ liệu. Vấn đề đặc biệt quan trọng với metrics vì mỗi tổ hợp thuộc tính có thể tạo một series riêng.

Giả sử metric `http.server.request.duration` có hai thuộc tính:

- `http.request.method`: 4 giá trị.
- `http.response.status_code`: 5 nhóm giá trị.

Số tổ hợp tối đa theo hai chiều này là 20. Nếu thêm `user.id` với 100.000 giá trị, số tổ hợp lý thuyết có thể tăng lên đến 2.000.000. Dữ liệu và chi phí truy vấn tăng rất nhanh.

Resource attributes cũng có thể ảnh hưởng đến cách backend phân vùng hoặc nhóm dữ liệu. Ví dụ, `service.instance.id` có thể tạo nhiều nhóm theo instance, nhưng đó là điều có chủ đích khi cần phân tích replica. Hãy tránh thêm các giá trị thay đổi theo từng request vào Resource vì chúng làm Resource không còn mô tả một thực thể ổn định.

Một số nguyên tắc kiểm soát:

- Không dùng request ID, user ID, order ID hoặc session ID làm metric attributes.
- Không đưa URL đầy đủ có query string hoặc mã định danh vào tên span.
- Dùng route template thay cho đường dẫn chứa ID thực tế khi phù hợp.
- Giới hạn độ dài và số lượng attributes trên span, log và event.
- Chỉ giữ Resource attributes cần thiết cho việc định danh và phân tích môi trường.
- Đánh giá cardinality trước khi thêm dimension mới vào metric.

Span attributes có thể chấp nhận một số giá trị có độ phân biệt cao hơn metric dimensions, nhưng vẫn phải tuân thủ giới hạn lưu trữ, chính sách riêng tư và chi phí backend.

## 9. Xử lý Resource và attributes trong Collector

OpenTelemetry Collector có các processor để chỉnh sửa dữ liệu trước khi xuất đến backend. Cần phân biệt thao tác trên Resource với thao tác trên thuộc tính của span, log hoặc metric.

- **Resource processor** thao tác với Resource attributes, ví dụ thêm hoặc cập nhật `deployment.environment.name`.
- **Attributes processor** thao tác với attributes của span, log record hoặc datapoint tùy pipeline và cấu hình.
- **Transform processor** cho phép biến đổi dữ liệu theo biểu thức và ngữ cảnh của tín hiệu.
- **Filter processor** có thể loại bỏ telemetry theo điều kiện phù hợp.

Ví dụ cấu hình Resource processor minh họa:

```yaml
processors:
  resource/add_environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/add_environment, batch]
      exporters: [otlp/backend]
```

Đây là đoạn minh họa processor và pipeline traces; receiver, exporter cùng các component khác phải được khai báo trong cấu hình triển khai đầy đủ. Processor cần có trong distribution Collector đang chạy.

Chỉ thêm Resource attribute ở Collector khi giá trị thực sự áp dụng cho nguồn phát dữ liệu được xử lý. Nếu một gateway nhận telemetry từ nhiều môi trường hoặc dịch vụ, gán cứng `production` cho tất cả có thể làm sai dữ liệu. Tốt hơn là truyền Resource chính xác từ ứng dụng hoặc dùng metadata detector phù hợp với hạ tầng.

Không dùng Resource processor để biến thuộc tính request thành Resource. Ví dụ, `http.request.method` phải tiếp tục thuộc span của request, không phải thuộc tính nhận diện dịch vụ.

## 10. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đưa `request.id` vào Resource | Resource thay đổi theo request, khó nhóm dữ liệu | Gắn vào span hoặc log record nếu chính sách cho phép |
| Dùng pod name làm `service.name` | Mỗi replica bị coi như một dịch vụ khác nhau | Dùng tên dịch vụ logic và tách instance ID |
| Đưa `service.version` vào từng span thủ công | Lặp dữ liệu và dễ lệch giữa các span | Đặt ở Resource |
| Đưa `user.id` vào metric attributes | Cardinality tăng mạnh và có thể lộ dữ liệu cá nhân | Dùng dimension có miền giá trị nhỏ; cân nhắc trace/log có kiểm soát |
| Đưa trace ID vào Resource | Mọi trace có thể bị gắn nhầm một định danh nguồn | Trace ID thuộc Span Context |
| Nhầm instrumentation scope với Resource | Mất khả năng phân biệt thư viện tạo telemetry | Dùng instrumentation scope name/version |
| Ghi cùng một thuộc tính ở nhiều phạm vi | Truy vấn không rõ giá trị nào có thẩm quyền | Xác định một phạm vi chuẩn theo ngữ nghĩa |
| Gán môi trường cứng tại Collector gateway | Dữ liệu từ nhiều môi trường bị phân loại sai | Gắn metadata đúng từ nguồn hoặc detector |

Một lỗi phổ biến khác là coi Resource attributes và span attributes như hai map tùy ý có thể thay thế cho nhau. Dù đều là key-value, chúng có vòng đời, phạm vi và mục đích khác nhau. Backend có thể cung cấp cú pháp truy vấn riêng cho từng phạm vi; gắn sai phạm vi khiến truy vấn không trả về dữ liệu như mong đợi.

## 11. Ví dụ tổng hợp: một request tạo nhiều tín hiệu

Giả sử một request `POST /orders` đến `checkout-service`, xử lý đơn hàng express, gọi dịch vụ thanh toán và ghi nhận kết quả thành công.

Resource của tiến trình:

```text
service.name = checkout-service
service.namespace = commerce
service.version = 2.3.0
deployment.environment.name = production
service.instance.id = checkout-7f8c9
```

Span server của request:

```text
name = POST /orders
http.request.method = POST
http.response.status_code = 201
order.type = express
```

Span client gọi dịch vụ thanh toán:

```text
name = POST payment authorization
server.address = payment-service
payment.method = card
```

Span event khi xác nhận đơn hàng:

```text
event.name = order.confirmed
order.result = success
```

Log record:

```text
event.name = order.confirmed
order.channel = mobile
trace_id = <trace-id>
span_id = <span-id>
```

Metric measurement:

```text
metric = orders.processed
value = 1
attributes:
  order.channel = mobile
  order.result = success
```

Các span từ `checkout-service` mang Resource của dịch vụ checkout. Span do `payment-service` phát mang Resource của payment. Chúng vẫn có thể cùng thuộc một trace nhờ context propagation. Metrics và logs cũng mang Resource của thực thể phát chúng, trong khi attributes mô tả thao tác hoặc phép đo tương ứng.

Nhờ phân chia đúng phạm vi, người vận hành có thể lọc tất cả telemetry theo `service.name`, so sánh phiên bản bằng `service.version`, xem riêng request lỗi qua span attributes và tính tỷ lệ đơn hàng theo `order.channel` bằng metric attributes.

## 12. Checklist thiết kế thuộc tính

Trước khi phát một thuộc tính mới, hãy kiểm tra:

- [ ] Thuộc tính mô tả thực thể phát telemetry hay một sự kiện cụ thể?
- [ ] Nếu là Resource, giá trị có ổn định trong vòng đời của service/instance không?
- [ ] Nếu là thuộc tính sự kiện, nó đã được gắn vào đúng span, span event, log record hoặc metric measurement chưa?
- [ ] Tên và kiểu dữ liệu có tuân thủ semantic conventions không?
- [ ] Có đang lặp lại Resource attributes trong mọi span hoặc log không cần thiết không?
- [ ] Metric attributes có cardinality giới hạn không?
- [ ] Có chứa token, dữ liệu cá nhân hoặc thông tin nhạy cảm không?
- [ ] Các dịch vụ Java/Spring Boot có dùng cùng quy ước tên và giá trị không?
- [ ] Collector có đang biến đổi đúng phạm vi dữ liệu không?
- [ ] Backend có thể truy vấn và nhóm dữ liệu theo mục đích vận hành không?

Resource attributes giúp định danh nguồn phát telemetry một cách nhất quán; thuộc tính của từng sự kiện giải thích điều gì xảy ra trong một thao tác hoặc phép đo cụ thể. Khi giữ đúng ranh giới này, traces, metrics và logs của ứng dụng Java/Spring Boot có thể được nhóm theo dịch vụ và môi trường, đồng thời vẫn giữ đủ chi tiết để chẩn đoán request xuyên dịch vụ.
