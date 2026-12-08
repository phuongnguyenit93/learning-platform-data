# Baggage, thuộc tính span và dữ liệu nào xuất hiện trong Jaeger

Khi một request đi qua nhiều service, hệ thống cần truyền một số thông tin ngữ cảnh để các thành phần hiểu request đó thuộc luồng xử lý nào. OpenTelemetry cung cấp **trace context** để giữ quan hệ giữa các span và **baggage** để truyền các cặp key-value nhỏ xuyên qua ranh giới dịch vụ. Ngoài ra, mỗi span có thể chứa **attributes**, **events**, trạng thái và các metadata mô tả thao tác.

Ba khái niệm này có liên quan nhưng không đồng nghĩa:

- **Trace context** xác định trace và span hiện tại, giúp dịch vụ phía sau tiếp tục đúng trace.
- **Baggage** mang metadata trong context để thành phần downstream có thể đọc và sử dụng.
- **Span attributes** là dữ liệu được ghi trực tiếp vào một span, vì vậy có thể được lưu và hiển thị trong Jaeger.

Một điểm dễ nhầm là baggage không tự động trở thành span attribute. Việc truyền baggage qua HTTP không có nghĩa giá trị đó sẽ xuất hiện trong Jaeger UI. Nếu cần quan sát một giá trị baggage trong trace, ứng dụng hoặc instrumentation phải chủ động chọn lọc và ghi nó thành span attribute. Jaeger v2 lưu và truy vấn trace; nội dung thực tế hiển thị phụ thuộc vào dữ liệu mà SDK gửi, processor có giữ lại hay không và backend storage hỗ trợ truy vấn những trường nào.

## Phân biệt trace context, baggage và span attributes

| Khái niệm | Mục đích | Phạm vi | Tự xuất hiện trong Jaeger? |
| --- | --- | --- | --- |
| **Trace context** | Truyền trace ID, span ID và cờ truy vết để nối quan hệ giữa các span | Qua các lời gọi và tiến trình | Trace ID, span ID và quan hệ span được lưu cùng trace; header không nhất thiết được hiển thị như một attribute |
| **Baggage** | Truyền metadata nhỏ để service downstream có thể sử dụng | Theo context qua nhiều ranh giới dịch vụ | Không tự động; chỉ xuất hiện nếu được ghi thành span attribute hoặc dữ liệu span khác |
| **Span attributes** | Mô tả thao tác cụ thể, request, dependency và kết quả | Gắn trực tiếp với một span | Có, nếu span được export và attribute không bị xóa trước khi ghi storage |
| **Resource attributes** | Mô tả service hoặc workload tạo telemetry | Dùng chung cho các span từ resource đó | Có thể xuất hiện như metadata service/process hoặc resource của span |
| **Span events** | Ghi mốc sự kiện xảy ra trong vòng đời span | Gắn với một span tại thời điểm cụ thể | Có, nếu event được export và giữ lại |

Ví dụ một request có thể mang trace context và baggage như sau:

~~~text
HTTP request
  traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
  tracestate: vendor=value
  baggage: tenant.tier=gold,experiment.variant=B
~~~

Khi service nhận request, OpenTelemetry propagator đọc các header để khôi phục context. Span server mới kế thừa trace ID và đặt span ID vừa tạo làm parent context cho các thao tác tiếp theo. Baggage có thể được đọc trong service để chọn nhánh xử lý hoặc bổ sung một số thuộc tính đã được cho phép vào span. Nếu không có bước ghi attribute, Jaeger vẫn nhận trace nhưng không nhất thiết nhìn thấy các giá trị baggage.

## W3C Trace Context: traceparent và tracestate

W3C Trace Context là chuẩn phổ biến để truyền thông tin truy vết qua HTTP. Hai header chính là **traceparent** và **tracestate**.

### Header traceparent

Header traceparent chứa bốn phần:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
             |  |                                |                |
             |  trace-id                        parent-id        trace-flags
             version
~~~

- **version** xác định phiên bản định dạng header.
- **trace-id** nhận diện trace trên toàn bộ luồng xử lý.
- **parent-id** là span ID của thao tác đã tạo lời gọi hiện tại.
- **trace-flags** chứa cờ như sampled để thể hiện quyết định truy vết được truyền trong context.

Service nhận không nên tự tạo trace ID mới khi request đã có context hợp lệ. OpenTelemetry instrumentation sẽ extract context và tạo span mới với quan hệ cha-con phù hợp. Nếu gateway xóa header hoặc service không dùng propagator tương thích, downstream có thể bắt đầu trace khác và Jaeger sẽ hiển thị các trace rời rạc.

### Header tracestate

**tracestate** mang thông tin vendor-specific đi kèm trace context. Nó có thể được dùng bởi các hệ thống tracing để trao đổi trạng thái bổ sung theo quy ước của vendor. Không dùng tracestate thay cho trace ID, span ID hoặc baggage. Ứng dụng thông thường không cần tự tạo hay sửa tracestate; hãy để propagator xử lý và giữ đúng quy tắc chuẩn.

## Baggage: metadata được truyền xuyên dịch vụ

Baggage là tập hợp các cặp key-value gắn với OpenTelemetry context. Khi propagator hỗ trợ W3C Baggage, các giá trị này có thể được inject vào header HTTP **baggage** và extract ở service nhận. Baggage hữu ích khi một metadata nhỏ cần được truyền qua nhiều service nhưng không phải lúc nào cũng có sẵn trong tham số nghiệp vụ của từng lời gọi.

Ví dụ, một request có thể mang:

~~~http
baggage: tenant.tier=gold,experiment.variant=B
~~~

Service downstream có thể đọc **tenant.tier** để chọn chính sách phục vụ hoặc đọc **experiment.variant** để xác định nhánh thử nghiệm. Các giá trị này đi theo context của request. Nếu một tác vụ bất đồng bộ tạo context mới hoặc không inject/extract baggage, metadata có thể không đến được worker.

### Baggage khác gì span attribute?

Baggage là metadata truyền tải; span attribute là dữ liệu ghi vào một span. Baggage có thể được truyền qua nhiều service mà không được ghi lại vào trace. Ngược lại, một span attribute chỉ gắn với span nơi nó được đặt; nó không tự động truyền sang service tiếp theo.

| Tình huống | Baggage | Span attribute |
| --- | --- | --- |
| Service downstream cần đọc metadata | Phù hợp vì được truyền theo context | Không tự truyền sang service khác |
| Muốn xem giá trị trong span detail của Jaeger | Phải copy có chọn lọc sang span attribute | Được hiển thị nếu được lưu |
| Muốn tránh ghi metadata vào trace | Có thể chỉ truyền trong context | Không dùng attribute cho giá trị đó |
| Cần tìm kiếm trace theo giá trị | Bản thân baggage không tạo điều kiện tìm kiếm trong Jaeger | Có thể dùng làm điều kiện tìm kiếm nếu backend hỗ trợ index trường đó |

Không nên đưa toàn bộ baggage vào mọi span. Baggage có thể đi qua nhiều dịch vụ và tạo ra header lớn; nếu copy tất cả sang mỗi span, kích thước trace, chi phí lưu trữ và rủi ro lộ dữ liệu sẽ tăng nhanh. Chỉ ghi các key được cho phép, có ý nghĩa vận hành và có cardinality phù hợp.

### Đặt và đọc baggage trong Java

Với OpenTelemetry Java API, có thể tạo baggage từ context hiện tại rồi đặt nó thành context active trong một scope:

~~~java
import io.opentelemetry.api.baggage.Baggage;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Baggage baggage = Baggage.current()
    .toBuilder()
    .put("tenant.tier", "gold")
    .put("experiment.variant", "B")
    .build();

try (Scope baggageScope =
         baggage.storeInContext(Context.current()).makeCurrent()) {
    // Các lời gọi được instrument trong scope này có thể truyền baggage
    // nếu propagator đã bật W3C Baggage.
    checkoutService.process();
}
~~~

Scope bảo đảm baggage chỉ active trong khoảng xử lý được chỉ định; khi thoát scope, context trước đó được khôi phục. Không đặt baggage vào static mutable field hoặc ThreadLocal tự quản lý vì request đồng thời có thể làm rò ngữ cảnh giữa các luồng.

Để đọc baggage ở service downstream:

~~~java
String tenantTier = Baggage.current().getEntryValue("tenant.tier");
if (tenantTier != null) {
    // Dùng giá trị đã được xác thực cho quyết định nghiệp vụ phù hợp.
}
~~~

Baggage là dữ liệu đến từ request hoặc service upstream. Không xem giá trị baggage như một danh tính đã được xác thực hoặc một quyền truy cập. Nếu dùng nó để chọn tenant, phân quyền hoặc quyết định giá, hãy xác minh giá trị bằng nguồn tin cậy của ứng dụng.

### Bật W3C baggage propagation

Với OpenTelemetry Java agent, có thể chỉ định propagator rõ ràng:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

Với SDK tự khởi tạo, cần cấu hình context propagator có cả W3C Trace Context và W3C Baggage:

~~~java
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;

ContextPropagators propagators = ContextPropagators.create(
    TextMapPropagator.composite(
        W3CTraceContextPropagator.getInstance(),
        W3CBaggagePropagator.getInstance()
    )
);

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setPropagators(propagators)
    .build();
~~~

Đây là phần cấu hình cho SDK do ứng dụng tự quản lý. Nếu framework starter hoặc Java agent đã quản lý SDK toàn cục, hãy cấu hình propagator qua cơ chế của thành phần đó thay vì tạo thêm một SDK khác.

## Thuộc tính span: dữ liệu được ghi trực tiếp vào trace

Span attributes là các cặp key-value có kiểu, mô tả một thao tác cụ thể. Chúng là nguồn dữ liệu chính để người vận hành hiểu span đang làm gì, gọi dependency nào, kết quả ra sao và request được xử lý trong điều kiện nào.

Ví dụ một span HTTP có thể chứa:

~~~text
Span: HTTP GET /orders/{orderId}
  http.request.method = "GET"
  http.route = "/orders/{orderId}"
  server.address = "orders-api"
  http.response.status_code = 200
  service.name = "orders-api"
  deployment.environment.name = "production"
~~~

Các tên thuộc tính thực tế nên theo OpenTelemetry Semantic Conventions tương ứng với phiên bản instrumentation. Không tự đặt tên thay thế cho thuộc tính chuẩn nếu đã có semantic convention phù hợp. Ví dụ HTTP convention hiện hành dùng các key như **http.request.method**, **http.response.status_code**, **url.path**, **http.route** hoặc **server.address** tùy loại span và ngữ cảnh.

### Resource attributes và span attributes

Resource attributes mô tả thực thể tạo telemetry, chẳng hạn service, container, Pod hoặc môi trường. Chúng thường được gắn vào các span do cùng resource tạo ra.

Ví dụ resource:

~~~text
service.name = "checkout-api"
service.version = "1.4.2"
deployment.environment.name = "production"
k8s.namespace.name = "commerce"
k8s.pod.name = "checkout-api-7c9d8f6d7b-x2abc"
~~~

Span attributes mô tả một thao tác hoặc request cụ thể:

~~~text
http.request.method = "POST"
http.route = "/checkout"
http.response.status_code = 503
error.type = "upstream_timeout"
retry.count = 2
~~~

Trong Jaeger, resource/service metadata giúp nhận diện workload và phân biệt môi trường hoặc phiên bản. Span attributes giúp hiểu chi tiết một thao tác. Không dùng resource attributes cho giá trị thay đổi theo từng request như request ID, trace ID hoặc user ID.

### Semantic conventions

OpenTelemetry Semantic Conventions chuẩn hóa tên thuộc tính cho HTTP, database, RPC, messaging, exception và nhiều loại hoạt động khác. Dùng convention thống nhất giúp Jaeger UI, query, dashboard và các hệ thống telemetry khác có thể diễn giải dữ liệu nhất quán.

Một số nhóm thuộc tính thường gặp:

| Nhóm | Ví dụ thuộc tính | Ý nghĩa |
| --- | --- | --- |
| Service/resource | **service.name**, **service.version**, **deployment.environment.name** | Nhận diện service, phiên bản và môi trường |
| HTTP | **http.request.method**, **http.response.status_code**, **http.route** | Phương thức, kết quả và route của request |
| Network | **server.address**, **server.port**, **network.peer.address** | Đầu cuối mạng hoặc peer liên quan |
| Database | **db.system.name**, **db.operation.name**, **db.namespace** | Hệ quản trị, thao tác và namespace database |
| RPC | **rpc.system**, **rpc.method**, **rpc.response.status_code** | Giao thức và thao tác RPC |
| Messaging | **messaging.system**, **messaging.destination.name**, **messaging.operation.type** | Broker, destination và thao tác message |
| Error | **error.type**, **exception.type** | Loại lỗi hoặc exception |

Tên thuộc tính có thể thay đổi giữa semantic convention cũ và mới. Hãy dùng tài liệu và instrumentation version mà ứng dụng đang triển khai; không trộn tên cũ/mới tùy tiện trong cùng một hệ thống.

## Events, status, links và cấu trúc trace

Ngoài attributes, span còn có những trường quan trọng khác:

- **Name** mô tả thao tác, ví dụ **POST /checkout** hoặc **inventory.reserve**.
- **Kind** cho biết vai trò của span như INTERNAL, SERVER, CLIENT, PRODUCER hoặc CONSUMER.
- **Start/end time** xác định thời điểm bắt đầu và kết thúc; duration được suy ra từ hai mốc này.
- **Status** cho biết span thành công, lỗi hoặc chưa đặt trạng thái. Với lỗi, SDK có thể đặt ERROR và ghi exception event.
- **Events** ghi các mốc có timestamp bên trong span, ví dụ exception, retry hoặc một bước nghiệp vụ.
- **Links** liên kết span với span/context khác mà không bắt buộc tạo quan hệ parent-child, hữu ích cho xử lý bất đồng bộ hoặc fan-in/fan-out.

Ví dụ tạo event và đánh dấu lỗi bằng OpenTelemetry Java:

~~~java
Span span = tracer.spanBuilder("payment.charge").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.addEvent("payment.request.sent");
    paymentClient.charge();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR, "payment request failed");
    throw exception;
} finally {
    span.end();
}
~~~

Event có thể xuất hiện trong phần chi tiết span của Jaeger. Event không giống log record độc lập: nó gắn với vòng đời một span, có timestamp và attributes. Nếu cần lưu nội dung log đầy đủ hoặc stack trace dài, hãy dùng log backend và liên kết log với trace ID/span ID.

## Dữ liệu nào thực sự xuất hiện trong Jaeger UI?

Jaeger UI hiển thị dữ liệu trace mà Jaeger Query đọc được từ storage. Những trường thường thấy gồm:

| Khu vực UI | Dữ liệu có thể xuất hiện | Nguồn |
| --- | --- | --- |
| Danh sách service | Service name | Resource attribute **service.name** và dữ liệu span đã lưu |
| Danh sách operation | Tên operation/span và loại span | Span name, kind và dữ liệu đã index |
| Kết quả tìm trace | Trace ID, thời gian, duration, số span, service/operation và một số tag | Trace/span trong storage và các trường được backend hỗ trợ tìm kiếm |
| Timeline | Thứ tự span, quan hệ cha-con, thời gian bắt đầu, duration | Trace ID, span ID, parent span ID và timestamp |
| Chi tiết span | Span name/kind, status, attributes, events, links và resource/process metadata | Dữ liệu span được export và lưu |
| Đồ thị dependency | Quan hệ service gọi service | Các span client/server và dữ liệu dependency được backend/job hỗ trợ |

Không phải mọi attribute đều tự động trở thành trường tìm kiếm có index. Khả năng lọc theo tag phụ thuộc backend storage, cấu hình index và phiên bản Jaeger. Một attribute có thể hiển thị khi mở span detail nhưng không xuất hiện trong danh sách điều kiện tìm kiếm. Hãy phân biệt **được lưu**, **được hiển thị** và **được lập chỉ mục để tìm kiếm**.

### Baggage có xuất hiện trong Jaeger không?

Thông thường, baggage chỉ được truyền trong context. Nếu ứng dụng không ghi baggage thành span attribute hoặc event, Jaeger không có dữ liệu đó để hiển thị. Ví dụ:

~~~text
HTTP request:
  traceparent: ...
  baggage: tenant.tier=gold

Span được export:
  name = "checkout.process"
  attributes:
    http.request.method = "POST"
    service.name = "checkout-api"
~~~

Trong trường hợp này, downstream có thể đọc **tenant.tier=gold**, nhưng Jaeger chỉ thấy những trường thực sự có trong span. Nếu cần xem tier trong trace, ứng dụng có thể ghi một attribute đã được cho phép:

~~~java
String tier = Baggage.current().getEntryValue("tenant.tier");
if (tier != null) {
    span.setAttribute("tenant.tier", tier);
}
~~~

Sau khi span được export và lưu, attribute **tenant.tier** có thể xuất hiện trong chi tiết span. Nó chỉ tìm kiếm được theo tag nếu storage/query backend hỗ trợ index attribute đó.

## Chọn dữ liệu nào nên ghi vào span

Không nên ghi tất cả thông tin có sẵn vào span. Mỗi attribute làm tăng kích thước trace và có thể làm tăng chi phí storage/index. Hãy chọn dữ liệu giúp trả lời câu hỏi vận hành:

- Request đang thực hiện thao tác gì?
- Service hoặc dependency nào được gọi?
- Kết quả HTTP/RPC/database ra sao?
- Có retry, timeout hoặc exception không?
- Request thuộc môi trường, phiên bản hoặc nhánh xử lý nào?

Ví dụ các thuộc tính hữu ích:

~~~text
service.name = "checkout-api"
http.request.method = "POST"
http.route = "/checkout"
http.response.status_code = 503
payment.provider = "provider-a"
retry.count = 2
experiment.variant = "B"
~~~

Giữ tên route dạng template như **/orders/{orderId}** thay vì URL có ID cụ thể. Dùng các giá trị có cardinality vừa phải cho thuộc tính được tìm kiếm thường xuyên. Với ID duy nhất, chỉ ghi khi có lý do điều tra rõ ràng, cân nhắc dùng structured metadata hoặc liên kết đến hệ thống khác.

### Dữ liệu không nên đưa vào baggage hoặc span

Không truyền hoặc ghi các giá trị nhạy cảm như:

- Access token, session cookie, API key, mật khẩu hoặc private key.
- Số thẻ thanh toán, dữ liệu định danh cá nhân hoặc thông tin xác thực.
- Toàn bộ request/response body khi chứa dữ liệu người dùng.
- Thông tin bí mật của tenant hoặc dữ liệu nội bộ không cần thiết cho vận hành.

Baggage có thể được forward qua nhiều service và ra ngoài ranh giới trust nếu request gọi hệ thống khác. Một service nhận baggage không đáng tin cậy cũng có thể ghi giá trị đó vào log hoặc span. Vì vậy, chỉ cho phép các key cụ thể qua ranh giới dịch vụ, giới hạn kích thước và không dùng baggage như nơi lưu dữ liệu nghiệp vụ.

### Cardinality và chi phí index

Cardinality là số lượng giá trị khác nhau mà một thuộc tính có thể nhận. **service.name** thường có cardinality thấp và ổn định; **user.id**, **request.id**, **trace.id** hoặc URL chứa ID có thể có cardinality rất cao.

Nếu lập chỉ mục quá nhiều attribute có cardinality cao, backend có thể tốn nhiều bộ nhớ, dung lượng và thời gian truy vấn. Hãy ưu tiên index các trường thường dùng để lọc như service, operation, status, môi trường hoặc một số thuộc tính nghiệp vụ có tập giá trị hữu hạn. Chỉ index trường bổ sung sau khi đo tác động và xác định use case.

## Đưa baggage vào span attributes một cách có kiểm soát

Nếu muốn dùng baggage để truyền metadata nhưng chỉ ghi một phần vào Jaeger, hãy dùng allowlist. Ví dụ chỉ sao chép **tenant.tier** và **experiment.variant**, bỏ qua mọi key khác:

~~~java
Span span = tracer.spanBuilder("checkout.process").startSpan();
try (Scope scope = span.makeCurrent()) {
    Baggage baggage = Baggage.current();

    String tenantTier = baggage.getEntryValue("tenant.tier");
    if (tenantTier != null) {
        span.setAttribute("tenant.tier", tenantTier);
    }

    String variant = baggage.getEntryValue("experiment.variant");
    if (variant != null) {
        span.setAttribute("experiment.variant", variant);
    }

    checkoutService.process();
} finally {
    span.end();
}
~~~

Đây là ví dụ minh họa việc copy có chọn lọc tại một span. Nếu cần áp dụng thống nhất trên nhiều service, có thể xây dựng helper hoặc instrumentation chung, nhưng cần bảo đảm allowlist, kiểm tra giá trị và giới hạn độ dài. Không tự động copy toàn bộ baggage ở mọi span.

Một cách khác là dùng OpenTelemetry Collector processor để thêm, đổi tên hoặc xóa span attributes dựa trên chính sách. Processor chỉ xử lý dữ liệu span đã nhận; nó không thể khôi phục baggage nếu ứng dụng chưa inject hoặc collector chưa nhận được header/context đó. Hãy kiểm tra component có trong distribution đang chạy và cấu hình xử lý dữ liệu trước exporter Jaeger.

## Context propagation qua HTTP, RPC và message broker

### HTTP

Với HTTP client/server instrumentation, OpenTelemetry thường tự inject **traceparent**, **tracestate** và **baggage** nếu các propagator tương ứng được bật. Nếu tự viết middleware, dùng TextMapPropagator API để inject/extract thay vì tự ghép header.

Các proxy và gateway phải giữ các header tracing cần thiết. Nếu cần loại bỏ baggage từ client bên ngoài vì lý do bảo mật, có thể tạo một ranh giới tin cậy: extract trace context theo chính sách, lọc baggage, rồi inject lại các key được phép trước khi gọi service nội bộ.

### RPC

Với gRPC, metadata được dùng để truyền trace context và baggage. Cần bật instrumentation/interceptor ở cả client và server, đồng thời bảo đảm metadata không bị xóa khi đi qua proxy. Tên metadata và cách mã hóa do propagator quản lý.

### Message broker

Producer cần inject context vào message headers trước khi publish; consumer extract context trước khi tạo span xử lý. Với message được xử lý sau thời gian dài, baggage vẫn là metadata tại thời điểm publish; hãy cân nhắc dữ liệu có còn hợp lệ khi consumer chạy hay không.

Nếu consumer gom nhiều message từ các trace khác nhau, dùng span links để liên kết nhiều context nguồn. Không gộp các baggage khác nhau thành một giá trị duy nhất nếu không có quy tắc nghiệp vụ rõ ràng.

### Tác vụ bất đồng bộ và thread pool

Context trong thread hiện tại không tự động xuất hiện trong mọi thread mới. Với executor hoặc callback bất đồng bộ, dùng context task wrapping hoặc instrumentation tương ứng để truyền context. Nếu chỉ truyền trace ID bằng biến riêng nhưng không truyền span context, parent relationship và baggage có thể không nhất quán.

## Chẩn đoán khi baggage hoặc attribute không xuất hiện

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Downstream không đọc được baggage | Propagator baggage chưa bật hoặc header bị proxy xóa | Kiểm tra **OTEL_PROPAGATORS**, header baggage ở đầu gửi/nhận và middleware |
| Trace liên tục nhưng baggage mất | Trace context được truyền, baggage propagator không được cấu hình | Bật W3C Baggage ở SDK/agent và kiểm tra cấu hình receiver/client |
| Baggage đến downstream nhưng không thấy trong Jaeger | Chưa copy baggage thành span attribute/event | Kiểm tra code tạo span và attribute thực tế được export |
| Attribute có trong span nhưng không tìm kiếm được | Backend chưa index trường đó hoặc query không hỗ trợ | Mở span detail, kiểm tra storage/index mapping và khả năng search theo tag |
| Attribute biến mất sau Collector | Processor xóa, lọc hoặc giới hạn thuộc tính | Kiểm tra thứ tự pipeline, transform/filter processor và exporter |
| Một số span có baggage, span khác không có | Code chỉ copy baggage ở một số span hoặc context bị mất ở async boundary | Kiểm tra scope, executor, callback và vị trí tạo span |
| Header baggage quá lớn hoặc request bị từ chối | Có quá nhiều key/value hoặc giá trị quá dài | Giới hạn số entry/kích thước và chỉ truyền key cần thiết |
| Giá trị baggage không đáng tin cậy | Client có thể tự gửi header baggage | Xác thực/allowlist giá trị tại trust boundary trước khi dùng |

Quy trình kiểm tra:

1. Tạo một request thử với baggage key/value không nhạy cảm, ví dụ **tenant.tier=gold**.
2. Kiểm tra ứng dụng gửi có đặt baggage vào context trước khi gọi downstream không.
3. Quan sát header baggage ở request đi ra và request đi vào service nhận.
4. Xác nhận service nhận đọc được giá trị qua **Baggage.current()**.
5. Nếu muốn thấy trong Jaeger, kiểm tra code có ghi giá trị vào span attribute hay không.
6. Tìm trace theo service và thời gian, mở span detail để xác nhận attribute đã được lưu.
7. Nếu attribute không có, kiểm tra processor, exporter, storage và cấu hình index/query.

Trace context và baggage là hai lớp dữ liệu độc lập. Nếu trace ID đã nối đúng nhưng baggage không đến, điều tra baggage propagator. Nếu baggage đã đến service nhưng không xuất hiện trong Jaeger, điều tra bước ghi span attribute. Nếu attribute được ghi trong span nhưng không tìm kiếm được, kiểm tra khả năng index của storage.

## Thực hành tốt

- Dùng W3C Trace Context để truyền trace ID và parent span context giữa các service.
- Bật W3C Baggage chỉ khi có nhu cầu truyền metadata nhỏ qua context.
- Xem baggage là dữ liệu đầu vào có thể không đáng tin cậy; xác thực giá trị trước khi dùng cho quyết định quan trọng.
- Chỉ truyền các key cần thiết và giới hạn kích thước baggage.
- Không đưa token, cookie, thông tin định danh cá nhân hoặc dữ liệu bí mật vào baggage.
- Chỉ copy baggage được allowlist sang span attributes khi có use case quan sát cụ thể.
- Dùng OpenTelemetry Semantic Conventions cho HTTP, database, RPC và messaging attributes.
- Đặt **service.name**, phiên bản và môi trường trong resource attributes; đặt dữ liệu request trong span attributes.
- Ưu tiên attribute có cardinality thấp cho tìm kiếm; tránh index các ID duy nhất nếu không có lý do rõ ràng.
- Dùng events cho mốc quan trọng trong span và log backend cho nội dung log chi tiết.
- Kiểm tra attribute có được lưu, hiển thị và lập chỉ mục hay không; đây là ba khả năng khác nhau.
- Kiểm tra processor và storage vì dữ liệu có thể bị xóa hoặc không được index trước khi xuất hiện trong Jaeger.

## Tài liệu tham khảo

- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry – Baggage](https://opentelemetry.io/docs/concepts/signals/baggage/)
- [OpenTelemetry Java – API](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry Java – Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [W3C – Trace Context](https://www.w3.org/TR/trace-context/)
- [W3C – Baggage](https://www.w3.org/TR/baggage/)
- [OpenTelemetry – Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
