# Instrumentation: phần mã kết nối thao tác được quan sát với API

Trong một ứng dụng Java/Spring Boot, một thao tác nghiệp vụ như tạo đơn hàng có thể gọi nhiều hàm, truy vấn cơ sở dữ liệu và gửi HTTP request tới dịch vụ khác. Muốn biết thao tác đó diễn ra như thế nào, ứng dụng cần tạo ra dữ liệu đo lường tại những điểm có ý nghĩa: bắt đầu và kết thúc công việc, kết quả thành công hay thất bại, thời gian xử lý, cùng ngữ cảnh của lời gọi.

**Instrumentation** là phần mã và thư viện thực hiện việc kết nối các thao tác trong ứng dụng với giao diện OpenTelemetry (OTel) để tạo telemetry. Nó quyết định thao tác nào được quan sát, dữ liệu nào được ghi nhận và mối quan hệ giữa các đơn vị công việc. Trong phạm vi tích hợp OTel vào Java/Spring Boot, instrumentation là cầu nối giữa logic ứng dụng và các API tạo traces, metrics, logs; dữ liệu sau đó được SDK xử lý và xuất tới Collector hoặc hệ thống tiếp nhận.

## Vị trí của instrumentation trong kiến trúc OTel

Instrumentation không phải là nơi lưu trữ hoặc hiển thị telemetry. Nó nằm gần mã ứng dụng và sử dụng OTel API. Một luồng điển hình có thể hình dung như sau:

```mermaid
flowchart LR
    A[Thao tác nghiệp vụ] --> B[Instrumentation]
    B --> C[OpenTelemetry API]
    C --> D[OpenTelemetry SDK]
    D --> E[Exporter / OTLP]
    E --> F[OpenTelemetry Collector]
    F --> G[Backend quan sát]
```

Các phần có trách nhiệm khác nhau:

| Phần | Trách nhiệm |
| --- | --- |
| Mã ứng dụng | Thực hiện nghiệp vụ, ví dụ tạo đơn hàng hoặc tính phí giao hàng. |
| Instrumentation | Chọn điểm đo và gắn dữ liệu quan sát vào thao tác; có thể được thêm tự động hoặc viết thủ công. |
| OTel API | Cung cấp các giao diện để tạo span, ghi metric và phát log theo mô hình OTel. |
| OTel SDK | Hiện thực API; quản lý Resource, sampling, xử lý span/metric/log và exporter. |
| Collector | Nhận, xử lý và định tuyến telemetry tới các đích. |
| Backend | Lưu trữ, truy vấn, hiển thị và cảnh báo trên telemetry. |

Việc tách API khỏi SDK giúp mã instrument không phải phụ thuộc trực tiếp vào backend. Một thư viện có thể gọi OTel API; ứng dụng quyết định SDK và cấu hình xuất dữ liệu phù hợp với môi trường triển khai. Nếu chưa cài SDK, API có thể hoạt động ở chế độ no-op: mã ứng dụng vẫn gọi được API nhưng telemetry không được thu thập và xuất như mong đợi.

## Hai cách tạo instrumentation

### Instrumentation tự động

Instrumentation tự động (automatic instrumentation) bổ sung khả năng quan sát cho các thư viện hoặc framework được hỗ trợ mà không cần chèn lệnh OTel vào từng vị trí trong mã nghiệp vụ. Với Java, OpenTelemetry Java agent thường được gắn vào JVM lúc khởi chạy. Agent sử dụng cơ chế instrumentation ở runtime để quan sát các lời gọi thư viện, ví dụ request HTTP đến/đi, thao tác JDBC hoặc xử lý của một số framework.

Trong ứng dụng Spring Boot, cách này thường tạo được span cho request vào controller, lời gọi HTTP client hoặc truy vấn cơ sở dữ liệu khi phiên bản agent hỗ trợ thư viện tương ứng. Phạm vi cụ thể phụ thuộc phiên bản agent, thư viện, cấu hình và cách ứng dụng khởi chạy. Vì vậy, không nên giả định mọi thư viện hoặc mọi thao tác nghiệp vụ đều được instrument tự động.

Ví dụ khởi chạy ứng dụng với Java agent:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -jar app.jar
```

Agent thường có thể cấu hình qua system properties hoặc biến môi trường. Ví dụ trên chỉ minh họa cách gắn agent và địa chỉ OTLP; cần chọn phiên bản agent tương thích với runtime và cấu hình Collector thực tế. `service.name` nhận diện dịch vụ phát telemetry, giúp phân biệt `order-service` với các dịch vụ khác trong cùng hệ thống.

Ưu điểm của automatic instrumentation là triển khai nhanh, bao phủ được nhiều lời gọi thư viện và giảm mã đo lường lặp lại. Hạn chế là agent chỉ hiểu những điểm tích hợp đã được hỗ trợ; nó thường không biết ý nghĩa của một quy tắc nghiệp vụ riêng như “xác nhận tồn kho” hoặc “áp dụng mã giảm giá”.

### Instrumentation thủ công

Instrumentation thủ công (manual instrumentation) là phần mã do nhóm phát triển chủ động viết bằng OTel API. Cách này phù hợp với thao tác nghiệp vụ quan trọng, thư viện nội bộ hoặc đoạn xử lý mà instrumentation tự động không thể diễn giải.

Ví dụ, agent có thể đã tạo span cho request HTTP và truy vấn cơ sở dữ liệu, nhưng không biết đoạn mã nào đại diện cho bước tính tổng tiền đơn hàng. Nhóm phát triển có thể thêm một span `order.calculate-total` để thể hiện ranh giới nghiệp vụ đó.

Hai cách tiếp cận bổ sung cho nhau. Có thể dùng agent để tự động theo dõi các ranh giới framework và dùng mã thủ công để bổ sung ngữ nghĩa nghiệp vụ. Cần kiểm tra các span đã được tạo trước khi thêm span mới, tránh tạo hai span cùng mô tả một HTTP request hoặc một truy vấn cơ sở dữ liệu.

## Dùng OTel API để tạo span

Trong OTel Traces API, `Tracer` tạo span. Mỗi span biểu diễn một thao tác có tên, thời điểm bắt đầu/kết thúc, loại span, thuộc tính, sự kiện và trạng thái. Span có thể là span gốc hoặc span con của một span đang hoạt động trong context hiện tại.

Ví dụ sau tạo span cho một thao tác nghiệp vụ trong Java:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public long calculateOrderTotal(int itemCount) {
    Tracer tracer = GlobalOpenTelemetry.getTracer(
            "com.example.orders", "1.0.0");
    Span span = tracer.spanBuilder("order.calculate-total")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("cart.item_count", (long) itemCount);
        return calculateTotal(itemCount);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

Trong ví dụ:

- `getTracer` lấy tracer theo tên và phiên bản của thư viện instrumentation. Đây là **instrumentation scope**, giúp nhận diện thành phần đã tạo telemetry.
- `spanBuilder` đặt tên và loại span. `INTERNAL` phù hợp với thao tác nội bộ trong ứng dụng.
- `makeCurrent()` đặt span vào context hiện hành trong phạm vi `Scope`, để các thao tác instrument tiếp theo có thể tạo span con.
- `setAttribute` thêm thông tin mô tả thao tác. Thuộc tính nên có kiểu và ý nghĩa ổn định.
- `recordException` và `setStatus` ghi nhận lỗi khi thao tác thất bại.
- `end()` kết thúc span. Đặt lệnh này trong `finally` để span luôn được đóng kể cả khi có ngoại lệ.

Không nên tạo span cho mọi lời gọi hàm nhỏ. Span cần mô tả một đơn vị công việc có ích khi chẩn đoán, chẳng hạn xử lý một yêu cầu, gọi dịch vụ phụ thuộc hoặc thực hiện một bước nghiệp vụ có thời lượng đáng kể. Tên span nên ổn định và mô tả thao tác, ví dụ `order.reserve-inventory`; không đưa mã đơn hàng hoặc giá trị động vào tên vì sẽ làm tăng số tên span và khó tổng hợp.

## Chọn đúng loại span và thông tin cần ghi

OTel định nghĩa các loại span thường gặp:

| Loại span | Dùng khi |
| --- | --- |
| `INTERNAL` | Thực hiện công việc bên trong một tiến trình, chẳng hạn tính tổng tiền hoặc áp dụng chính sách. |
| `SERVER` | Nhận và xử lý một request từ bên ngoài, chẳng hạn endpoint HTTP của Spring Boot. |
| `CLIENT` | Gọi một dịch vụ hoặc hệ thống bên ngoài, chẳng hạn HTTP client hoặc lời gọi tới cơ sở dữ liệu. |
| `PRODUCER` | Gửi một thông điệp hoặc tạo một công việc bất đồng bộ. |
| `CONSUMER` | Nhận và xử lý thông điệp hoặc công việc bất đồng bộ. |

Các instrumentation thư viện thường tự chọn loại span phù hợp. Khi tạo span thủ công, hãy chọn theo vai trò của thao tác thay vì chọn một loại duy nhất cho mọi span.

Một span có thể mang ba nhóm thông tin:

- **Attributes:** mô tả thao tác bằng các cặp key-value, ví dụ loại đơn hàng hoặc số lượng mặt hàng.
- **Events:** ghi lại một sự kiện xảy ra trong vòng đời span, ví dụ bước thử lại hoặc một chuyển trạng thái quan trọng.
- **Status:** cho biết thao tác có lỗi hay không. Chỉ đánh dấu lỗi khi có ngữ nghĩa thất bại phù hợp; không phải mọi kết quả nghiệp vụ như “không tìm thấy sản phẩm” đều mặc nhiên là lỗi kỹ thuật.

Khi có Semantic Conventions phù hợp, hãy ưu tiên tên thuộc tính chuẩn. Với thuộc tính nghiệp vụ riêng, dùng namespace rõ ràng và thống nhất giữa các dịch vụ. Không ghi token, mật khẩu, dữ liệu thanh toán hoặc thông tin cá nhân vào span nếu không có căn cứ và biện pháp bảo vệ phù hợp.

## Dùng OTel API để ghi metrics

Traces giải thích đường đi của một thao tác cụ thể; metrics cho biết xu hướng tổng thể. Instrumentation có thể tạo metric để đo số đơn hàng, số lần thử lại hoặc thời gian xử lý nghiệp vụ.

Ví dụ tạo counter đếm số đơn hàng được tạo:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final Meter meter = GlobalOpenTelemetry.getMeter(
            "com.example.orders", "1.0.0");

    private static final LongCounter ordersCreated = meter
            .counterBuilder("orders.created")
            .setDescription("Number of successfully created orders")
            .setUnit("{order}")
            .build();

    public void recordCreated(String channel) {
        ordersCreated.add(1, Attributes.of(
                AttributeKey.stringKey("order.channel"), channel));
    }
}
```

Chỉ gọi `recordCreated` sau khi thao tác tạo đơn hàng thành công theo định nghĩa nghiệp vụ. Thuộc tính `order.channel` có thể giúp phân tích theo kênh bán hàng nếu số giá trị của nó được kiểm soát. Không thêm `order.id`, `user.id`, email hoặc mã ngẫu nhiên vào metric labels: mỗi giá trị mới có thể tạo một chuỗi thời gian riêng, khiến cardinality và chi phí lưu trữ tăng mạnh.

Khi cần phân tích phân bố thời gian xử lý, dùng Histogram thay vì chỉ ghi một giá trị trung bình. Chọn instrument theo câu hỏi vận hành: Counter cho tổng số sự kiện, Histogram cho phân bố phép đo, UpDownCounter cho đại lượng tăng giảm và Gauge/Observable instrument cho giá trị được quan sát tại thời điểm thu thập.

## Logs và liên kết với trace

Logs thường đã tồn tại trong ứng dụng thông qua SLF4J và một logging backend. Instrumentation có thể giúp log mang ngữ cảnh trace để người vận hành chuyển từ một span tới những dòng log tương ứng. Với Java agent, khả năng bổ sung trace context vào MDC hoặc tích hợp logging phụ thuộc thư viện và cấu hình đang dùng. OTel cũng có Logs API và mô hình dữ liệu logs để phát hoặc chuyển đổi log theo chuẩn.

Ví dụ một dòng log trong lúc xử lý request có thể mang các trường `trace_id` và `span_id`. Khi các trường này khớp với trace, người vận hành có thể tìm log phát sinh trong cùng một lần xử lý. Không nên tự tạo trace ID ngẫu nhiên trong logger; hãy lấy context do OTel quản lý để giữ liên kết đúng.

Không phải cứ cài OTel là mọi logger hiện có tự động trở thành OTel logs. Cần xác định rõ đang dùng logging bridge, appender, agent instrumentation hay Logs API, và tránh xuất cùng một bản ghi qua nhiều đường gây trùng lặp.

## Context: giữ quan hệ cha-con giữa các thao tác

Span chỉ tạo thành một trace có ý nghĩa khi quan hệ giữa chúng được giữ đúng. Khi một span đang hoạt động, lệnh `makeCurrent()` đưa span đó vào context hiện hành. Span được tạo bên trong phạm vi context sẽ mặc định liên kết với span hiện tại, trừ khi mã chủ động chỉ định parent khác hoặc bắt đầu trace mới.

Trong xử lý đồng bộ, `try-with-resources` giúp khôi phục context trước đó khi kết thúc phạm vi. Với xử lý bất đồng bộ, context không tự động được bảo đảm truyền qua mọi executor, callback hoặc ranh giới thread. Cần dùng cơ chế context propagation được thư viện OTel hoặc framework hỗ trợ, hoặc bọc tác vụ để context hiện tại được khôi phục khi tác vụ chạy. Nếu quên truyền context, span con có thể trở thành trace độc lập hoặc mất quan hệ với request ban đầu.

Khi gọi HTTP sang dịch vụ khác, instrumentation phía client thường chèn W3C Trace Context vào header; instrumentation phía server trích xuất context để tiếp tục trace. Với giao thức hoặc thư viện riêng, nhóm phát triển có thể cần cấu hình propagator và thao tác inject/extract phù hợp. Tránh tự viết cơ chế truyền trace ID song song với OTel vì dễ tạo context không nhất quán.

## Resource và instrumentation scope

Hai khái niệm này thường bị nhầm lẫn khi đọc telemetry:

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| Resource | Thực thể phát telemetry, thường là dịch vụ hoặc tiến trình đang chạy. | `service.name=order-service`, `service.version=2.4.0`, môi trường `production`. |
| Instrumentation scope | Thư viện hoặc thành phần instrumentation tạo telemetry. | `com.example.orders` phiên bản `1.0.0`. |

Resource giúp backend biết dữ liệu đến từ dịch vụ và môi trường nào. Instrumentation scope giúp biết thư viện nào đã tạo span hoặc metric. Không dùng tên tracer để thay thế `service.name`, và không đặt thông tin phiên bản thư viện instrumentation vào Resource nếu ý nghĩa thực tế của nó là scope.

## Ranh giới giữa instrumentation tự động và thủ công trong Spring Boot

Một cách triển khai thực tế là để agent quan sát các ranh giới kỹ thuật và bổ sung span thủ công cho các bước nghiệp vụ:

```text
HTTP request vào Spring Boot
  └─ SERVER span (agent)
      └─ order.create (manual)
          ├─ inventory.reserve (manual hoặc instrumentation thư viện)
          │   └─ HTTP CLIENT span (agent, nếu client được hỗ trợ)
          └─ database operation (JDBC span, nếu driver được hỗ trợ)
```

Ví dụ trên mô tả cách phân chia trách nhiệm, không phải cấu trúc span bắt buộc. Nếu agent đã tạo span cho lời gọi HTTP hoặc JDBC, không cần tạo thêm một span thủ công trùng lặp quanh đúng lời gọi đó. Span thủ công nên giải thích ý nghĩa nghiệp vụ bao quanh các thao tác kỹ thuật.

Trước khi thêm instrumentation, hãy kiểm tra phiên bản Java agent, framework/client/driver đang dùng và cấu hình exporter. Nếu ứng dụng tự khởi tạo OTel SDK thay vì dùng SDK được agent cung cấp, cần có chủ đích rõ ràng để tránh cấu hình hai SDK hoặc hai pipeline xuất telemetry cùng lúc. Trong Spring Boot, cũng cần bảo đảm việc khởi tạo instrumentation diễn ra đúng vòng đời ứng dụng và không tạo lại provider hoặc meter ở mỗi request.

## Kiểm tra instrumentation có hoạt động đúng

Một bài kiểm tra hữu ích nên xác minh cả sự hiện diện lẫn ý nghĩa của dữ liệu:

1. Gửi một request đại diện qua endpoint Spring Boot.
2. Kiểm tra trace có span server và các span con dự kiến; tên span ổn định, loại span phù hợp và quan hệ cha-con đúng.
3. Gây ra một lỗi có kiểm soát trong môi trường kiểm thử; xác minh span ghi nhận lỗi và được kết thúc.
4. Thực hiện một thao tác nghiệp vụ thành công; xác minh counter tăng đúng một lần và thuộc tính metric có số lượng giá trị được kiểm soát.
5. Tìm log tương ứng và xác minh `trace_id`/`span_id` nếu logging pipeline đã cấu hình liên kết.
6. Kiểm tra dữ liệu được xuất tới Collector và backend; xác minh Resource nhận diện đúng dịch vụ và instrumentation scope nhận diện đúng thư viện.

Khi kiểm thử mã instrumentation thủ công, có thể cấu hình SDK và exporter dành cho kiểm thử để quan sát span hoặc metric được tạo mà không cần phụ thuộc vào backend production. Bài kiểm thử nên kiểm tra hành vi quan sát có ý nghĩa, ví dụ span được đóng khi xảy ra exception hoặc counter chỉ tăng khi đơn hàng được tạo thành công.

## Nguyên tắc thiết kế instrumentation

- Đặt điểm đo ở ranh giới có ý nghĩa: request, lời gọi phụ thuộc, bước nghiệp vụ hoặc tác vụ bất đồng bộ.
- Dùng automatic instrumentation cho thư viện được hỗ trợ; bổ sung manual instrumentation khi cần ngữ nghĩa mà agent không thể biết.
- Đặt tên span và metric ổn định, dễ hiểu; không đưa ID duy nhất hoặc dữ liệu đầu vào động vào tên.
- Ưu tiên Semantic Conventions và thống nhất namespace cho thuộc tính nghiệp vụ riêng.
- Giữ context xuyên qua HTTP, messaging và executor; kiểm tra quan hệ cha-con khi xử lý bất đồng bộ.
- Giới hạn cardinality của metric và chỉ ghi thuộc tính thực sự cần cho chẩn đoán.
- Bảo vệ dữ liệu nhạy cảm, tránh ghi bí mật vào attributes, events hoặc logs.
- Theo dõi sampling và chi phí instrumentation; không giả định mọi span đều được giữ hoặc xuất.
- Tránh instrument trùng một thao tác đã được agent hoặc thư viện tích hợp tự động theo dõi.

Instrumentation tốt làm cho hành vi của ứng dụng có thể được quan sát mà không làm lu mờ logic nghiệp vụ. Khi tích hợp OpenTelemetry vào Java/Spring Boot, hãy bắt đầu bằng các ranh giới kỹ thuật được agent hỗ trợ, sau đó thêm span và metric thủ công cho các quyết định nghiệp vụ quan trọng. Kiểm tra context, tên thuộc tính, trạng thái lỗi và dữ liệu xuất thực tế để bảo đảm traces, metrics và logs cùng mô tả đúng một luồng xử lý.
