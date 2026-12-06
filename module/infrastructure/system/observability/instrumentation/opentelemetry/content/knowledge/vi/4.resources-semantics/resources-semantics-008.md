# Phạm vi bộ đo lường (instrumentation scope): tên, phiên bản và ý nghĩa

Một ứng dụng Java/Spring Boot có thể phát telemetry từ nhiều nguồn: OpenTelemetry Java Agent instrument Spring MVC và JDBC, một thư viện nội bộ tạo span cho nghiệp vụ đơn hàng, một thư viện khác ghi metric về thanh toán, còn logging integration chuyển log record sang OpenTelemetry. Khi xem trace, metric hoặc log, ta cần biết dữ liệu được phát ra bởi dịch vụ nào và bởi thành phần instrumentation nào.

OpenTelemetry biểu diễn nguồn phát telemetry ở hai cấp khác nhau. **Resource** mô tả thực thể đang chạy, chẳng hạn dịch vụ `orders-api` ở môi trường production. **Instrumentation scope** mô tả thư viện hoặc thành phần instrumentation đã tạo telemetry, chẳng hạn `com.example.orders.instrumentation` phiên bản `2.4.0`. Scope giúp phân biệt nguồn tạo dữ liệu trong cùng một resource và giữ thông tin về cách telemetry được sinh ra.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, scope có ý nghĩa khi thiết kế spans, metrics và logs nhất quán cho ứng dụng Java/Spring Boot. Tên scope cần ổn định, phiên bản scope cần phản ánh phiên bản của instrumentation library, và schema URL cần chỉ ra bộ quy tắc ngữ nghĩa mà dữ liệu tuân theo khi có sử dụng schema tương ứng.

## 1. Instrumentation scope là gì?

Instrumentation scope là thông tin định danh nguồn instrumentation tạo ra một nhóm telemetry. Trong mô hình dữ liệu OpenTelemetry, scope thường có các trường:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `name` | Tên thư viện hoặc thành phần instrumentation | `com.example.orders.instrumentation` |
| `version` | Phiên bản của thư viện instrumentation | `2.4.0` |
| `schema_url` | Địa chỉ schema mô tả quy ước ngữ nghĩa áp dụng cho dữ liệu của scope | URL schema OpenTelemetry tương ứng, nếu có |
| `attributes` | Metadata bổ sung mô tả scope, nếu API và pipeline hỗ trợ | `instrumentation.mode=manual` |

Scope không mô tả một thao tác riêng lẻ. Một scope có thể phát ra nhiều span, metric instrument hoặc log record. Ví dụ, thư viện `com.example.orders.instrumentation` có thể tạo span `order.create`, span `order.validate` và counter `app.orders.created`; tất cả có thể mang cùng thông tin scope.

Scope thường được gắn vào dữ liệu ở dạng `InstrumentationScope` trong mô hình telemetry. Khi xuất qua OTLP, các span, metric hoặc log record được nhóm theo resource và scope tương ứng. Backend có thể dùng metadata này để hiển thị nguồn instrumentation, lọc dữ liệu hoặc hỗ trợ điều tra khi nhiều thư viện cùng phát tín hiệu trong một tiến trình.

## 2. Phân biệt Resource, Scope và thuộc tính của bản ghi

Ba lớp thông tin này trả lời ba câu hỏi khác nhau:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Resource | Thực thể nào đang phát telemetry? | `service.name=orders-api`, `service.version=1.4.0`, `deployment.environment.name=production` |
| Instrumentation scope | Thành phần instrumentation nào tạo telemetry? | `name=com.example.orders.instrumentation`, `version=2.4.0` |
| Span/log/metric attributes | Sự kiện hoặc phép đo cụ thể có đặc điểm gì? | `app.order.channel=web`, `http.request.method=POST`, `error.type=TimeoutException` |

Ví dụ, một tiến trình `orders-api` có thể dùng Java Agent để instrument HTTP và JDBC, đồng thời dùng mã thủ công để tạo span nghiệp vụ. Resource của các tín hiệu có thể giống nhau vì chúng cùng phát ra từ một dịch vụ. Scope có thể khác nhau vì Java Agent và thư viện instrumentation nội bộ là hai nguồn tạo telemetry riêng. Thuộc tính của từng span tiếp tục mô tả thao tác cụ thể.

```mermaid
flowchart TD
    R[Resource: service.name=orders-api] --> S1[Scope: OpenTelemetry Java Agent]
    R --> S2[Scope: com.example.orders.instrumentation]
    S1 --> A[Span HTTP / JDBC]
    S2 --> B[Span order.create]
    S2 --> C[Metric app.orders.created]
    A --> D[Attributes của span]
    B --> E[Attributes của span]
```

Không dùng `service.name` làm tên instrumentation scope. `service.name` nhận diện dịch vụ trong hệ thống; scope name nhận diện thư viện hoặc thành phần tạo telemetry. Tương tự, tên span như `order.create` mô tả thao tác, không phải tên scope. Nếu đưa tên request, user ID hoặc mã giao dịch vào scope name, metadata bị thay đổi liên tục và làm mất khả năng nhóm dữ liệu.

## 3. Chọn tên scope ổn định và có ý nghĩa

Tên scope nên xác định một thư viện hoặc thành phần instrumentation có trách nhiệm rõ ràng. Với thư viện nội bộ, có thể dùng tên package theo reverse-domain hoặc tên module ổn định:

- `com.example.orders.instrumentation` cho instrumentation dùng chung của dịch vụ đơn hàng.
- `com.example.payments.instrumentation` cho instrumentation nghiệp vụ thanh toán.
- `com.example.platform.messaging` cho thư viện nội bộ instrument message producer và consumer.

Với instrumentation tự viết ngay trong một ứng dụng, hãy chọn tên thể hiện module hoặc package sở hữu phần mã đó. Nếu nhiều lớp dùng chung một tracer và meter do cùng một thư viện quản lý, chúng nên dùng cùng scope identity. Nếu hai thư viện độc lập có vòng đời phát hành riêng, chúng nên có scope riêng để có thể xác định nguồn tạo telemetry.

Tên scope cần tuân theo các nguyên tắc:

1. Không rỗng và ổn định giữa các lần khởi động.
2. Không chứa giá trị theo request, user, tenant, thread hoặc instance.
3. Có thể nhận diện được thư viện hoặc module sở hữu instrumentation.
4. Không dùng `service.name` thay cho tên thư viện.
5. Không đổi tên chỉ vì tên dịch vụ triển khai thay đổi giữa staging và production.

Tránh tạo scope mới cho mỗi lớp hoặc mỗi request nếu chúng thực chất thuộc cùng một thư viện instrumentation. Quá nhiều scope nhỏ khiến metadata khó quản lý và khó hiểu. Ngược lại, một scope chung cho các thư viện độc lập có thể che khuất nguồn phát dữ liệu và làm khó việc nâng cấp riêng lẻ.

## 4. Phiên bản scope phải mô tả đúng điều gì?

Scope version là phiên bản của thư viện instrumentation đã tạo telemetry. Với thư viện nội bộ, có thể dùng phiên bản phát hành của module instrumentation. Với thư viện bên ngoài, dùng phiên bản do nhà phát triển thư viện công bố nếu instrumentation cung cấp thông tin đó.

Không nhầm scope version với:

- **`service.version`:** phiên bản ứng dụng hoặc dịch vụ đang chạy, thuộc Resource.
- **Phiên bản OpenTelemetry API/SDK:** phiên bản dependency cung cấp API hoặc SDK, không tự động là phiên bản của instrumentation library.
- **Phiên bản Java hoặc Spring Boot:** phiên bản runtime/framework, cũng không phải scope version.
- **`service.instance.id`:** định danh một instance đang chạy, thuộc Resource và thường thay đổi khi instance được tạo lại.

Ví dụ một dịch vụ có thể có Resource `service.name=orders-api`, `service.version=1.4.0`; Java Agent có scope version theo bản phát hành agent; thư viện instrumentation nội bộ có scope version `2.4.0`. Các giá trị này cùng tồn tại vì chúng mô tả các khía cạnh khác nhau.

Khi nâng cấp logic instrumentation nhưng không đổi phiên bản dịch vụ, scope version vẫn nên được cập nhật theo phiên bản phát hành của thư viện instrumentation. Điều này giúp so sánh telemetry trước và sau khi thay đổi cách đặt span, thuộc tính hoặc metric. Nếu scope version không được biết, có thể để trống theo khả năng API thay vì tự gán một giá trị không có căn cứ.

## 5. Khai báo scope trong OpenTelemetry Java API

OpenTelemetry API cung cấp cách lấy `Tracer` và `Meter` theo tên và phiên bản instrumentation scope. Nên tạo chúng một lần ở cấp thư viện hoặc thành phần, rồi tái sử dụng thay vì tạo scope mới cho từng thao tác.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.trace.Tracer;

public final class OrderInstrumentation {
    private static final String SCOPE_NAME =
            "com.example.orders.instrumentation";
    private static final String SCOPE_VERSION = "2.4.0";

    private final Tracer tracer;
    private final LongCounter createdOrders;

    public OrderInstrumentation(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(SCOPE_NAME, SCOPE_VERSION);

        Meter meter = openTelemetry.getMeter(SCOPE_NAME, SCOPE_VERSION);
        this.createdOrders = meter.counterBuilder("app.orders.created")
                .setDescription("Số đơn hàng được tạo thành công")
                .setUnit("{order}")
                .build();
    }

    public Tracer tracer() {
        return tracer;
    }

    public void recordCreatedOrder() {
        createdOrders.add(1);
    }
}
```

Trong ví dụ, `SCOPE_NAME` và `SCOPE_VERSION` xác định cùng một thư viện instrumentation cho cả trace và metric. `app.orders.created` là tên metric; nó không phải tên scope. Nếu dịch vụ có một thư viện instrumentation khác, ví dụ module thanh toán, module đó nên lấy tracer và meter bằng scope name/version riêng.

OpenTelemetry API có các overload cho phép cung cấp thêm schema URL. Hãy dùng overload đó khi instrumentation phát dữ liệu theo một semantic schema đã xác định:

```java
Tracer tracer = openTelemetry.getTracer(
        "com.example.orders.instrumentation",
        "2.4.0",
        schemaUrl);
```

Ở đây `schemaUrl` phải là URL schema thực sự áp dụng cho telemetry của scope, được chọn theo phiên bản quy ước ngữ nghĩa mà thư viện tuân theo. Không điền URL tùy ý hoặc dùng URL tài liệu chung chỉ để làm trường metadata có giá trị. Nếu không áp dụng schema cụ thể, dùng overload không có schema URL.

Các API logs và khả năng gắn scope metadata có thể khác theo phiên bản OpenTelemetry API và logging integration. Khi tạo log record qua OpenTelemetry Logs API hoặc bridge, cần bảo đảm logger được lấy từ cùng instrumentation scope mà thư viện sở hữu. Nếu logging backend tự động thêm trace context, đó là thông tin liên kết log với trace; nó không thay thế metadata scope.

## 6. Scope cho Tracer, Meter và Logger

OpenTelemetry sử dụng scope identity xuyên các tín hiệu để nhận diện nguồn instrumentation:

- **Tracer:** tạo span. Tên scope cho biết thư viện nào tạo các span đó.
- **Meter:** tạo instrument như counter, histogram và observable gauge. Scope cho biết thư viện nào định nghĩa và ghi các phép đo.
- **Logger:** tạo log record qua OpenTelemetry Logs API. Scope cho biết thư viện nào phát ra log record.

Một thư viện có thể dùng cùng tên và phiên bản scope cho tracer, meter và logger của nó. Điều này giúp backend nhóm các tín hiệu theo nguồn instrumentation. Không nên dùng một scope name duy nhất cho toàn bộ dịch vụ nếu các thư viện nội bộ có trách nhiệm và vòng đời phát hành khác nhau.

Ví dụ: Java Agent có thể tạo HTTP span; `com.example.orders.instrumentation` tạo span nghiệp vụ và counter đơn hàng; logging integration của ứng dụng phát log record. Khi phân tích dữ liệu, Resource nhận diện `orders-api`, còn scope metadata giúp xác định thành phần nào tạo từng nhóm span, metric hoặc log.

Không phải mọi logging framework đều phát OpenTelemetry log record trực tiếp. SLF4J, Logback hoặc Log4j 2 có thể được nối qua appender/bridge hoặc được Java Agent instrument để thêm trace context. Cần phân biệt việc thêm `trace_id`/`span_id` vào log với việc tạo log record mang instrumentation scope metadata.

## 7. Schema URL và semantic conventions

Semantic conventions định nghĩa tên và ý nghĩa chuẩn của thuộc tính cho các miền như HTTP, database, messaging, RPC, process và service. Ví dụ, các thuộc tính HTTP chuẩn giúp nhiều ứng dụng dùng cùng cách biểu diễn phương thức, route, trạng thái và thông tin server. Nhờ đó, backend và dashboard có thể phân tích dữ liệu từ nhiều ngôn ngữ và framework nhất quán hơn.

Schema URL chỉ ra schema mô tả cấu trúc và ý nghĩa của thuộc tính được dùng trong telemetry. Trong OpenTelemetry, schema URL có thể gắn với Resource hoặc Instrumentation Scope. Nó giúp downstream biết dữ liệu đang tuân theo phiên bản schema nào và có cơ sở để chuyển đổi khi schema thay đổi.

Phân biệt:

- Resource schema URL mô tả schema của resource attributes.
- Instrumentation scope schema URL mô tả schema áp dụng cho telemetry do scope đó phát ra.
- Semantic convention là tập quy tắc đặt tên và ý nghĩa thuộc tính; schema URL tham chiếu một bản schema cụ thể khi có.

Không phải mọi instrumentation đều cần tự đặt schema URL. Nếu thư viện sử dụng semantic conventions nhưng API hoặc phiên bản hiện tại không khai báo schema URL, dữ liệu vẫn có thể được phát; tuy nhiên, việc chuyển đổi schema tự động ở downstream có thể bị hạn chế. Hãy theo hướng dẫn của thư viện và phiên bản semantic conventions đang dùng.

Khi schema thay đổi tên thuộc tính hoặc ý nghĩa trường, không nên đổi tên tùy tiện trong mã nguồn và giả định backend sẽ hiểu. Cần xác định phiên bản schema nguồn, công cụ chuyển đổi có hỗ trợ hay không, và cách dashboard/query cũ sẽ hoạt động sau chuyển đổi. Nếu cần duy trì tương thích, có thể phải chuyển đổi tại Collector hoặc cập nhật consumer theo lộ trình.

## 8. Scope attributes và metadata bổ sung

Một số phiên bản API hoặc pipeline hỗ trợ scope attributes để bổ sung metadata về instrumentation library. Ví dụ có thể mô tả chế độ instrumentation hoặc loại module. Những thuộc tính này thuộc scope, không thuộc từng span hay metric datapoint.

Chỉ thêm scope attributes khi chúng ổn định và có ích cho việc nhận diện hoặc phân tích nguồn instrumentation. Không đưa vào scope attributes các giá trị thay đổi theo request như user ID, tenant ID, trace ID, URL đầy đủ hoặc mã đơn hàng. Các giá trị đó không mô tả thư viện và sẽ làm metadata bị phân mảnh.

Nếu cần mô tả môi trường, cluster hoặc phiên bản dịch vụ, hãy dùng Resource attributes phù hợp. Nếu cần mô tả một thao tác, hãy dùng span/log/metric attributes theo semantic conventions. Nếu API đang dùng chưa hỗ trợ scope attributes, không nên mô phỏng chúng bằng cách gắn cùng một thuộc tính lên mọi span chỉ để tạo cảm giác tương đương.

## 9. Cách kiểm tra scope trong dữ liệu đã xuất

Khi kiểm tra trace, metric hoặc log tại backend, hãy chọn một thao tác có thể nhận diện, ví dụ `POST /orders`, rồi xác nhận các lớp metadata:

1. Resource có `service.name=orders-api` và `service.version` đúng với bản triển khai.
2. Server span do agent tạo mang scope tương ứng với instrumentation agent.
3. Span nghiệp vụ `order.create` mang scope của thư viện instrumentation nội bộ.
4. Metric `app.orders.created` được nhóm dưới scope của cùng thư viện đã định nghĩa instrument.
5. Scope version phản ánh bản phát hành instrumentation; resource service version phản ánh bản phát hành ứng dụng.
6. Schema URL xuất hiện đúng nơi nếu scope hoặc resource đã khai báo schema.

Nếu backend không hiển thị scope metadata, hãy kiểm tra dữ liệu OTLP thô hoặc công cụ xem telemetry trung gian để xác định metadata bị mất ở exporter, Collector, chuyển đổi định dạng hay backend. Không kết luận scope không tồn tại chỉ vì giao diện backend ẩn trường đó.

Các vấn đề thường gặp:

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Nhiều telemetry có cùng scope name dù đến từ các thư viện khác nhau | Dùng chung tên scope không đúng trách nhiệm | Xác định nơi tạo tracer/meter/logger và tách scope theo thư viện |
| Scope name thay đổi giữa các request | Tên được tạo từ giá trị động | Dùng hằng số ổn định ở cấp instrumentation library |
| Scope version trùng với `service.version` | Nhầm phiên bản thư viện với phiên bản dịch vụ | Kiểm tra metadata scope và resource riêng biệt |
| Không thấy scope version | Không cung cấp version hoặc backend ẩn trường | Kiểm tra API khởi tạo tracer/meter và OTLP payload |
| Thuộc tính chuẩn có tên không đồng nhất | Các instrumentation dùng schema/convention khác nhau | Xem schema URL, semantic convention version và cấu hình chuyển đổi |
| Log không có scope metadata | Logging path không tạo OTel log record hoặc bridge không giữ scope | Kiểm tra logging integration và dữ liệu log record thực tế |

## 10. Thiết kế scope cho ứng dụng Java/Spring Boot

Với một dịch vụ Spring Boot, có thể áp dụng các nguyên tắc sau:

1. Để Java Agent dùng scope của instrumentation mà agent quản lý; không đổi tên scope agent thành tên dịch vụ.
2. Tạo scope riêng cho thư viện instrumentation nghiệp vụ do nhóm phát triển sở hữu, ví dụ `com.example.orders.instrumentation`.
3. Dùng cùng scope name/version cho tracer và meter thuộc cùng thư viện.
4. Cập nhật scope version theo vòng đời phát hành của thư viện instrumentation; quản lý `service.version` độc lập theo phiên bản ứng dụng.
5. Chỉ đặt schema URL khi dữ liệu tuân theo schema cụ thể và có thể xác định phiên bản.
6. Giữ scope attributes ở mức metadata ổn định, không chứa thông tin theo request hoặc dữ liệu nhạy cảm.
7. Xác minh scope metadata trên traces, metrics và logs sau khi đi qua Collector và tới backend.

Trong hệ thống nhiều dịch vụ, quy ước tên scope nên được tài liệu hóa và dùng nhất quán. Một thư viện instrumentation dùng chung giữa nhiều dịch vụ có thể giữ cùng scope name/version, trong khi Resource của từng dịch vụ vẫn khác nhau. Cách này cho phép so sánh cách thư viện tạo telemetry giữa các dịch vụ và nhận diện tác động của một lần nâng cấp instrumentation.

## 11. Checklist trước khi phát hành instrumentation

- Tên scope xác định đúng thư viện hoặc module tạo telemetry và ổn định qua các lần khởi động.
- Scope version là phiên bản instrumentation library, không phải `service.version`, Java version hay OpenTelemetry SDK version.
- Resource attributes nhận diện đúng dịch vụ, phiên bản và môi trường triển khai.
- Span names mô tả thao tác; span attributes mô tả ngữ cảnh của thao tác; scope name không chứa giá trị động.
- Tracer và meter của cùng thư viện dùng scope identity nhất quán.
- Logger hoặc logging bridge giữ được scope metadata nếu phát OpenTelemetry log records.
- Schema URL được đặt đúng nơi và trỏ tới schema thực sự áp dụng; không điền URL tùy ý.
- Scope attributes chỉ chứa metadata ổn định, có ích và không nhạy cảm.
- Collector và backend giữ lại scope/resource metadata cần cho truy vấn và điều tra.

Khi Resource cho biết telemetry đến từ `orders-api`, instrumentation scope cho biết thành phần nào đã tạo nó, còn thuộc tính của bản ghi giải thích thao tác cụ thể. Giữ ba lớp này tách bạch giúp traces, metrics và logs có nguồn gốc rõ ràng, dễ so sánh giữa các thư viện và đáng tin cậy hơn khi nâng cấp instrumentation trong ứng dụng Java/Spring Boot.
