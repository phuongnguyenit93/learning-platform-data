# Kiểu dữ liệu, đơn vị đo và quy tắc đặt tên

OpenTelemetry thu thập traces, metrics và logs từ nhiều thành phần trong cùng một hệ thống. Để dữ liệu có thể được kết hợp, truy vấn và so sánh, mỗi giá trị cần có kiểu dữ liệu rõ ràng, mỗi phép đo cần khai báo đơn vị phù hợp và mỗi thuộc tính cần tên có ý nghĩa thống nhất.

Trong ứng dụng Java/Spring Boot, các quyết định này xuất hiện ở nhiều nơi: attributes của span, attributes của metric, Resource nhận diện dịch vụ, tên metric, đơn vị của counter hoặc histogram và các trường trong log record. Nếu cùng một ý nghĩa được ghi bằng nhiều tên, nhiều kiểu hoặc nhiều đơn vị, dashboard và cảnh báo sẽ khó dùng chung, dù dữ liệu vẫn được gửi thành công đến Collector.

## 1. Ba khái niệm cần tách biệt

**Kiểu dữ liệu** cho biết giá trị là chuỗi, số nguyên, số thực, boolean hay một danh sách các giá trị cùng kiểu. Ví dụ `order.channel` là chuỗi, `retry.count` là số nguyên và `payment.approved` là boolean.

**Đơn vị đo** cho biết một giá trị số đại diện cho đại lượng nào. Số `250` có thể là 250 mili giây, 250 byte hoặc 250 đơn hàng; chỉ nhìn con số thì không thể diễn giải đúng. Đơn vị gắn với metric instrument và phép đo, không thay thế kiểu dữ liệu.

**Quy tắc đặt tên** giúp người đọc và hệ thống biết một thuộc tính hoặc metric nói về điều gì. Tên nên ổn định, có namespace, nhất quán giữa dịch vụ và phù hợp semantic conventions của OpenTelemetry khi đã có quy ước tương ứng.

Ba khái niệm này bổ sung cho nhau. Ví dụ, metric `orders.processing.duration` có kiểu đo số thực, đơn vị `s`, và có thể mang thuộc tính chuỗi `order.channel` để phân tích theo kênh tạo đơn.

## 2. Kiểu dữ liệu của attributes

OpenTelemetry dùng attributes dạng key-value để mô tả Resource, span, event, metric data point và log record. Kiểu dữ liệu phổ biến gồm:

| Kiểu | Ví dụ | Trường hợp sử dụng |
|---|---|---|
| String | `order.channel = "web"` | Tên thao tác, phương thức HTTP, kênh bán hàng |
| Boolean | `payment.approved = true` | Cờ trạng thái có hai giá trị |
| Integer | `retry.count = 2` | Số lần thử lại, số lượng phần tử |
| Double | `cart.discount_ratio = 0.15` | Tỷ lệ, giá trị đo có phần thập phân |
| Array | `feature.flags = ["coupon", "express"]` | Một tập giá trị đồng kiểu có ý nghĩa rõ ràng |

Attributes có kiểu tĩnh. Cùng một khóa cần giữ nguyên kiểu và ý nghĩa qua các lần phát telemetry. Không ghi `retry.count` lúc là số nguyên, lúc lại là chuỗi như `"2"`; backend có thể xem chúng là hai kiểu dữ liệu khác nhau hoặc từ chối một số bản ghi.

Trong OpenTelemetry Java, `AttributeKey` khai báo kiểu của khóa. Ví dụ:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;

AttributeKey<String> CHANNEL = AttributeKey.stringKey("order.channel");
AttributeKey<Long> RETRY_COUNT = AttributeKey.longKey("retry.count");
AttributeKey<Boolean> APPROVED = AttributeKey.booleanKey("payment.approved");
AttributeKey<Double> DISCOUNT_RATIO =
        AttributeKey.doubleKey("cart.discount_ratio");

Attributes attributes = Attributes.builder()
        .put(CHANNEL, "web")
        .put(RETRY_COUNT, 2L)
        .put(APPROVED, true)
        .put(DISCOUNT_RATIO, 0.15)
        .build();
```

Java API cũng cung cấp các kiểu khóa cho mảng như `stringArrayKey`, `longArrayKey`, `doubleArrayKey` và `booleanArrayKey`. Giá trị mảng cần đồng kiểu. Chỉ dùng array khi danh sách đó có ý nghĩa ổn định và cần thiết cho việc truy vấn; không nhét cả một object nghiệp vụ tùy ý vào attribute.

Không có kiểu object lồng nhau tổng quát cho attributes. Nếu cần mô tả một cấu trúc, hãy chọn các trường riêng có tên rõ ràng, dùng event/body có cấu trúc phù hợp, hoặc lưu chi tiết trong hệ thống dữ liệu nghiệp vụ và chỉ ghi một định danh an toàn khi có nhu cầu. Tránh biến một object lớn thành chuỗi JSON trong attribute vì khó truy vấn, khó kiểm soát kích thước và có thể làm lộ dữ liệu không cần thiết.

## 3. Chọn nơi đặt attributes: Resource, span, metric hay log

Cùng một khóa có thể xuất hiện ở nhiều tín hiệu, nhưng cần đặt đúng phạm vi:

| Phạm vi | Mô tả | Ví dụ |
|---|---|---|
| Resource attributes | Nhận diện thực thể phát telemetry, thường ổn định trong vòng đời tiến trình | `service.name`, `service.version`, `deployment.environment.name` |
| Span attributes | Mô tả một thao tác cụ thể trong trace | `http.request.method`, `order.channel`, `payment.method` |
| Metric attributes | Phân nhóm phép đo theo các chiều có tập giá trị kiểm soát | `http.request.method`, `order.channel`, `region` |
| Log attributes | Bổ sung ngữ cảnh cho một sự kiện log | `order.channel`, `error.type`, `event.name` |

Resource không phải là nơi chứa mọi thông tin. `service.name` thường phù hợp ở cấp Resource vì nó nhận diện tiến trình/dịch vụ. `order.id` mô tả một đơn hàng cụ thể, vì vậy không nên đặt làm Resource attribute của cả dịch vụ. `order.channel` có thể đặt trên span và metric nếu nó mô tả thao tác và có tập giá trị hữu hạn.

Ví dụ tạo Resource cho ứng dụng checkout:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

Resource resource = Resource.getDefault().merge(
        Resource.create(Attributes.of(
                AttributeKey.stringKey("service.name"), "checkout-api",
                AttributeKey.stringKey("service.version"), "1.4.2",
                AttributeKey.stringKey("deployment.environment.name"), "production"
        ))
);
```

Khi cấu hình SDK, Resource này được gắn với provider tương ứng để các tín hiệu phát ra nhận diện đúng dịch vụ. Trong triển khai dùng Java agent hoặc Spring Boot starter, Resource thường được cấu hình qua thuộc tính hoặc biến môi trường; tránh khai báo cùng một giá trị ở nhiều nơi với giá trị khác nhau.

## 4. Đơn vị đo cho metrics

Metric instrument ghi nhận giá trị số. Đơn vị giúp người nhận hiểu giá trị đó biểu diễn đại lượng gì và chuyển đổi hoặc hiển thị nhất quán. OpenTelemetry khuyến nghị dùng đơn vị tương thích UCUM (Unified Code for Units of Measure) và ghi đơn vị trong metadata của metric instrument.

| Đại lượng | Đơn vị thường dùng | Ví dụ |
|---|---|---|
| Thời gian | `s` | `orders.processing.duration` đo bằng giây |
| Dữ liệu | `By` | `http.response.body.size` đo bằng byte |
| Số lượng có đối tượng đếm | `{request}`, `{order}` | Số request hoặc đơn hàng |
| Tỷ lệ không có thứ nguyên | `1` | Tỷ lệ lỗi hoặc tỷ lệ sử dụng CPU |
| Phần trăm | Thường biểu diễn tỷ lệ từ 0 đến 1 với đơn vị `1` | `0.25` tương ứng 25% |

Đơn vị có phân biệt chữ hoa/chữ thường. Ví dụ `By` là byte; không tùy ý đổi thành `by` hoặc `bytes` nếu convention yêu cầu đơn vị chuẩn. Các đơn vị dạng `{request}` hoặc `{order}` biểu thị số lượng của một đối tượng cụ thể, giúp người đọc phân biệt với một số vô hướng không thứ nguyên.

Ví dụ ghi thời gian xử lý bằng giây:

```java
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.Meter;

Meter meter = openTelemetry.getMeter("com.acme.checkout", "1.0.0");

DoubleHistogram duration = meter.histogramBuilder("orders.processing.duration")
        .setDescription("Thời gian xử lý đơn hàng")
        .setUnit("s")
        .build();

long startedAt = System.nanoTime();
// Thực hiện thao tác nghiệp vụ.
long elapsedNanos = System.nanoTime() - startedAt;
double elapsedSeconds = elapsedNanos / 1_000_000_000.0;
duration.record(elapsedSeconds);
```

`System.nanoTime()` phù hợp để đo khoảng thời gian trong cùng tiến trình vì nó dùng đồng hồ đơn điệu. Chuyển nanosecond sang giây trước khi ghi vì instrument khai báo `s`. Không khai báo đơn vị là giây nhưng ghi trực tiếp giá trị mili giây; dashboard sẽ hiển thị sai ba bậc độ lớn.

Đơn vị của metric là metadata của instrument. Không cần nhúng đơn vị vào tên metric như `orders.processing.duration.seconds` nếu convention dùng tên `orders.processing.duration` và đơn vị `s`. Cách này giữ tên metric ổn định khi cần chuyển đổi đơn vị biểu diễn hoặc chuẩn hóa dữ liệu.

## 5. Kiểu số và lựa chọn metric instrument

Metrics API dùng giá trị số nguyên hoặc số thực tùy instrument. Chọn kiểu dựa trên đại lượng:

- Dùng counter số nguyên khi đếm sự kiện rời rạc như số đơn hàng hoặc số lần retry.
- Dùng histogram số thực khi ghi thời gian, kích thước hoặc phân bố của một đại lượng có thể có phần thập phân.
- Dùng up/down counter khi giá trị có thể tăng và giảm, như số request đang xử lý.
- Dùng observable gauge khi cần đọc giá trị hiện tại tại thời điểm SDK thu thập, như số kết nối đang mở.

Không dùng metric string để lưu trạng thái tùy ý. Nếu cần phân nhóm, đưa trạng thái vào attribute với tập giá trị hữu hạn, còn giá trị đo vẫn là số. Ví dụ, `orders.created` có thể ghi số lượng bằng counter và dùng `order.channel` để phân biệt `web`, `mobile` hoặc `store`.

## 6. Quy tắc đặt tên attributes

Tên attribute cần dễ đọc, ổn định và có namespace. OpenTelemetry Semantic Conventions sử dụng cấu trúc phân cấp với dấu chấm để nhóm lĩnh vực, ví dụ:

- `http.request.method`
- `http.response.status_code`
- `server.address`
- `db.system.name`
- `messaging.destination.name`
- `service.name`
- `deployment.environment.name`

Các phần của tên thường dùng chữ thường; từ ghép trong một phần dùng dấu gạch dưới, còn dấu chấm phân tách namespace. Vì vậy, `http.response.status_code` phù hợp với quy ước hơn các biến thể tự đặt như `HTTPStatus`, `http-status` hoặc `http.statusCode`.

Khi có semantic convention cho thuộc tính, hãy dùng đúng tên, kiểu và ý nghĩa được định nghĩa. Ví dụ, không dùng `http.status` để thay thế `http.response.status_code`, và không gán một ý nghĩa nghiệp vụ riêng vào một khóa chuẩn đã có nghĩa khác. Tên giống nhau nhưng ý nghĩa hoặc kiểu khác nhau sẽ làm truy vấn liên dịch vụ thiếu tin cậy.

Với thuộc tính riêng của miền nghiệp vụ, dùng namespace của miền hoặc tổ chức, ví dụ `order.channel`, `payment.method` hoặc `checkout.experiment_group`. Tránh các tên quá chung như `type`, `name`, `value`, `status` vì không thể biết chúng mô tả đối tượng nào khi dữ liệu được hợp nhất từ nhiều dịch vụ.

Tên attribute là một phần của hợp đồng dữ liệu. Sau khi dashboard, alert và truy vấn phụ thuộc vào nó, đổi tên có thể ảnh hưởng đến người dùng dữ liệu. Nếu phải đổi, cần có kế hoạch migration, cập nhật consumer và tránh để cùng một khóa mang hai nghĩa trong giai đoạn chuyển tiếp.

## 7. Quy tắc đặt tên metrics

Tên metric nên mô tả đại lượng được đo, dùng chữ thường và phân cấp bằng dấu chấm. Ưu tiên tên có nghĩa miền rõ ràng và phù hợp semantic conventions khi metric thuộc một miền đã được chuẩn hóa.

Ví dụ:

| Tên metric | Đơn vị | Ý nghĩa |
|---|---|---|
| `http.server.request.duration` | `s` | Phân bố thời gian xử lý request HTTP ở server |
| `http.server.active_requests` | `{request}` | Số request server đang xử lý |
| `db.client.operation.duration` | `s` | Thời gian thao tác database phía client |
| `orders.created` | `{order}` | Số đơn hàng được tạo |
| `orders.processing.duration` | `s` | Phân bố thời gian xử lý đơn hàng |

Không đưa tên dịch vụ, môi trường hoặc instance vào tên metric nếu những giá trị đó có thể biểu diễn bằng Resource attributes. Ví dụ, không tạo riêng `checkout_api_orders_created` và `payment_api_orders_created` chỉ để phân biệt dịch vụ; hãy dùng tên metric phù hợp và Resource `service.name`.

Tránh đưa kiểu instrument hoặc đơn vị vào tên nếu metadata đã thể hiện thông tin đó. Tên metric không nên đổi giữa counter và histogram nếu ý nghĩa phép đo vẫn giống nhau; việc thay instrument có thể thay đổi cách backend tổng hợp và truy vấn, nên cần xem như thay đổi hợp đồng dữ liệu.

## 8. Cardinality và bảo vệ dữ liệu

Mỗi tổ hợp giá trị attributes của metric có thể tạo một chuỗi thời gian riêng. Nếu thêm `order.id`, `user.id`, email hoặc URL động, số tổ hợp có thể tăng theo số giao dịch thay vì theo một tập chiều hữu hạn. Đây là cardinality cao, làm tăng dung lượng lưu trữ, chi phí truy vấn và nguy cơ hệ thống metrics quá tải.

Ví dụ nên dùng:

| Attribute | Phù hợp với metric? | Lý do |
|---|---|---|
| `order.channel = web/mobile/store` | Có | Tập giá trị nhỏ và ổn định |
| `http.request.method = GET/POST/...` | Có | Tập giá trị giới hạn, theo convention |
| `http.response.status_code` | Thường có | Tập mã trạng thái hữu hạn |
| `order.id = 8f...` | Không | Mỗi đơn hàng có thể tạo một giá trị riêng |
| `user.email = ...` | Không | Cardinality cao và chứa dữ liệu cá nhân |
| `url.full = ...` | Thường không | Có thể chứa ID, query và giá trị động |

Trace attributes có thể mang nhiều chi tiết hơn metrics để hỗ trợ điều tra một request, nhưng vẫn cần giới hạn kích thước và tránh ghi dữ liệu nhạy cảm. Baggage có thể được truyền qua nhiều dịch vụ nên cần đặc biệt thận trọng. Không đưa token, mật khẩu, dữ liệu thanh toán hoặc thông tin cá nhân vào attributes nếu không có cơ sở và biện pháp bảo vệ phù hợp.

## 9. Semantic conventions: hợp đồng ngữ nghĩa dùng chung

Semantic conventions định nghĩa tên, kiểu dữ liệu, ý nghĩa và ngữ cảnh sử dụng của attributes hoặc metrics trong các lĩnh vực phổ biến như HTTP, database, RPC, messaging, runtime và cloud. Chúng giúp nhiều instrumentation phát ra dữ liệu có thể được truy vấn bằng cùng một dashboard và quy tắc cảnh báo.

Khi dùng semantic conventions:

1. Chọn convention phù hợp với thao tác và phiên bản thư viện đang sử dụng.
2. Dùng đúng tên attribute, kiểu dữ liệu và ý nghĩa đã quy định.
3. Kiểm tra trạng thái ổn định của convention nếu nó ảnh hưởng đến schema hoặc dashboard.
4. Không trộn quy ước cũ và mới mà không có kế hoạch chuyển đổi.
5. Với trường riêng, chọn namespace rõ ràng và ghi tài liệu về kiểu, đơn vị, cardinality và chủ sở hữu.

Ví dụ, instrumentation HTTP nên dùng các thuộc tính HTTP đã được định nghĩa thay vì tự tạo `requestMethod`, `http.method` hoặc `status`. Instrumentation database nên dùng convention database tương ứng thay vì dùng một khóa `db` chung cho cả hệ quản trị, operation và tên bảng.

## 10. Ví dụ kết hợp trong ứng dụng Spring Boot

Một bước xử lý đơn hàng có thể ghi span attributes và metric attributes cùng một quy ước:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.trace.Span;

public final class OrderTelemetry {
    private static final AttributeKey<String> CHANNEL =
            AttributeKey.stringKey("order.channel");

    private final LongCounter created;
    private final DoubleHistogram duration;

    public OrderTelemetry(Meter meter) {
        this.created = meter.counterBuilder("orders.created")
                .setUnit("{order}")
                .build();
        this.duration = meter.histogramBuilder("orders.processing.duration")
                .setUnit("s")
                .build();
    }

    public void record(String channel, double elapsedSeconds) {
        Attributes attributes = Attributes.of(CHANNEL, channel);
        Span.current().setAttribute(CHANNEL, channel);
        created.add(1, attributes);
        duration.record(elapsedSeconds, attributes);
    }
}
```

Trong ví dụ, `order.channel` là chuỗi có tập giá trị giới hạn, `orders.created` đếm đơn hàng với đơn vị `{order}`, còn `orders.processing.duration` ghi thời gian theo giây. `Span.current()` lấy span đang có trong context; nếu không có span hợp lệ, lời gọi không tạo ra một span mới. Trong ứng dụng thực tế, nên inject `Meter` hoặc đối tượng telemetry vào component Spring thay vì tạo SDK hoặc provider bên trong lớp nghiệp vụ.

## Checklist trước khi phát telemetry

- [ ] Mỗi attribute có kiểu dữ liệu rõ ràng và giữ kiểu ổn định.
- [ ] Dùng đúng phạm vi: Resource cho danh tính nguồn, span cho thao tác, metric cho chiều phân nhóm, log cho sự kiện.
- [ ] Metric instrument khai báo đơn vị phù hợp với giá trị thực sự được ghi.
- [ ] Tên metric và attribute tuân theo semantic conventions khi có quy ước tương ứng.
- [ ] Tên tùy chỉnh có namespace, chữ thường và ý nghĩa được tài liệu hóa.
- [ ] Không nhúng đơn vị hoặc tên môi trường vào metric name khi có thể biểu diễn bằng metadata.
- [ ] Metric attributes có cardinality hữu hạn; không dùng ID giao dịch hoặc dữ liệu cá nhân làm chiều phân nhóm.
- [ ] Đã kiểm tra dashboard và truy vấn khi đổi tên, kiểu hoặc đơn vị.
- [ ] Không ghi token, mật khẩu hoặc dữ liệu nhạy cảm vào attributes hay baggage.

Khi kiểu dữ liệu, đơn vị và tên được thống nhất từ lúc instrument, telemetry có thể được hợp nhất qua nhiều dịch vụ mà không phải đoán ý nghĩa từng trường. Đây là nền tảng để so sánh độ trễ, theo dõi lỗi và điều tra trace xuyên dịch vụ một cách đáng tin cậy.
