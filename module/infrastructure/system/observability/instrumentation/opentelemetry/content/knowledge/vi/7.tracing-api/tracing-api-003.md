# Thiết lập parent tường minh và tạo trace mới với setNoParent

Trong OpenTelemetry, quan hệ parent-child quyết định một span thuộc trace nào và nằm ở vị trí nào trong cây xử lý. Khi một span mới được tạo, OpenTelemetry Java thường lấy parent từ Context hiện tại. Cách này thuận tiện trong luồng xử lý đồng bộ, nhưng có thể không phù hợp khi mã chạy bất đồng bộ, khi cần tiếp tục một Context đã lưu trước đó hoặc khi muốn bắt đầu một trace độc lập.

Tracing API cung cấp hai lựa chọn quan trọng:

- **setParent(Context)** chỉ định rõ Context chứa span cha cho span mới.
- **setNoParent()** yêu cầu span mới không kế thừa parent từ Context hiện tại, vì vậy span trở thành root của một trace mới.

Chọn đúng một trong hai cách giúp kiểm soát ranh giới trace, giữ đúng quan hệ nhân quả và tránh vô tình nối các thao tác độc lập vào cùng một trace. Bài học này tập trung vào OpenTelemetry Java Tracing API trong ứng dụng Java/Spring Boot, bao gồm Context, parent span, remote parent, trace mới, links và cách kiểm chứng kết quả.

## Parent và Context trong mô hình tracing

Một trace biểu diễn hành trình của một yêu cầu hoặc một công việc. Trace thường gồm nhiều spans có quan hệ cha-con. Mỗi span có SpanContext chứa các thông tin định danh và cờ điều khiển:

- **Trace ID:** định danh trace mà span thuộc về.
- **Span ID:** định danh duy nhất của span.
- **Trace flags:** các cờ như sampled, cho biết quyết định lấy mẫu được truyền trong context.
- **Trace state:** dữ liệu trạng thái tùy chọn được truyền cùng trace context theo định dạng W3C hoặc propagator tương ứng.

Parent span là span trực tiếp sinh ra span con. Span con giữ cùng Trace ID với parent và lưu Span ID của parent làm parent span ID. Khi một span mới không có parent hợp lệ, nó trở thành root span và bắt đầu một trace mới với Trace ID mới.

Context là nơi mang Span hiện tại cùng các giá trị ngữ cảnh khác qua các lời gọi trong ứng dụng. Context trong OpenTelemetry Java là immutable: khi đặt một giá trị mới, API tạo Context mới thay vì sửa Context cũ. Việc kích hoạt một Span bằng makeCurrent() đặt Span đó vào Context hiện tại trong phạm vi Scope; đóng Scope sẽ khôi phục Context trước đó.

~~~mermaid
flowchart TD
    A["Trace A"] --> B["Parent span"]
    B --> C["Child span 1"]
    B --> D["Child span 2"]
    D --> E["Child span 2.1"]
    F["Trace B mới"] --> G["Root span độc lập"]
~~~

Hai trace riêng có thể có quan hệ nghiệp vụ với nhau nhưng không dùng chung Trace ID. Khi cần thể hiện quan hệ nhân quả giữa các trace, có thể dùng span links thay vì gán parent giả tạo.

## Parent mặc định: lấy từ Context hiện tại

Nếu không gọi setParent() và cũng không gọi setNoParent(), SpanBuilder sử dụng Context hiện tại để tìm parent. Đây là hành vi mặc định giúp instrumentation lồng nhau tự tạo cây spans:

~~~java
Tracer tracer = openTelemetry.getTracer("com.example.orders");

Span requestSpan = tracer.spanBuilder("process-order").startSpan();
try (Scope scope = requestSpan.makeCurrent()) {
    // Span này tự động lấy requestSpan làm parent.
    Span inventorySpan = tracer.spanBuilder("reserve-inventory").startSpan();
    try (Scope childScope = inventorySpan.makeCurrent()) {
        reserveInventory();
    } finally {
        inventorySpan.end();
    }
} finally {
    requestSpan.end();
}
~~~

Khi requestSpan được makeCurrent(), lời gọi spanBuilder tiếp theo nhìn thấy requestSpan trong Context.current(). Vì vậy inventorySpan trở thành span con mà không cần truyền parent thủ công.

Cách mặc định phù hợp khi:

- Mã xử lý đang chạy trong cùng luồng hoặc execution context có Scope được quản lý đúng.
- Instrumentation của framework đã kích hoạt server span trước khi gọi mã nghiệp vụ.
- Mã con được gọi trong phạm vi Context mà parent đã được đặt current.

Tuy nhiên, nếu Context không được truyền qua ranh giới bất đồng bộ, span mới có thể không tìm thấy parent dự kiến hoặc lấy nhầm Context hiện tại. Trong trường hợp đó, nên giữ Context tại điểm bắt đầu công việc và dùng setParent(context) khi tạo span sau này.

## Thiết lập parent tường minh với setParent(Context)

setParent(Context) cho phép chỉ định Context mà span mới phải kế thừa, không phụ thuộc Context hiện tại tại thời điểm gọi startSpan(). Điều này hữu ích khi một thao tác được thực hiện ở nơi khác trong chương trình, sau một hàng đợi, callback hoặc executor, nhưng vẫn cần nối về span đã khởi tạo công việc.

Ví dụ tạo span con từ Context đã lưu:

~~~java
Tracer tracer = openTelemetry.getTracer("com.example.orders");

Span parent = tracer.spanBuilder("process-order").startSpan();
Context parentContext = parent.storeInContext(Context.root());

// Ở một bước xử lý khác, Context hiện tại có thể đã thay đổi.
try {
    Span child = tracer.spanBuilder("write-order-audit")
        .setParent(parentContext)
        .startSpan();
    try {
        writeAuditRecord();
    } finally {
        child.end();
    }
} finally {
    parent.end();
}
~~~

Ví dụ dùng storeInContext() để tạo Context chứa parent mà không thay đổi Context.current(). Parent được kết thúc sau khi công việc con hoàn tất, nhờ đó timeline phản ánh đúng vòng đời của thao tác. Nếu thiết kế nghiệp vụ yêu cầu parent kết thúc trước khi child bắt đầu, SpanContext vẫn có thể được dùng làm parent, nhưng timeline có thể thể hiện parent kết thúc sớm hơn child; hãy cân nhắc cách backend hiển thị quan hệ này.

Nếu muốn một span con vừa là parent cho các span tiếp theo, vừa cung cấp Context cho mã bên trong, hãy kích hoạt span đó:

~~~java
Span child = tracer.spanBuilder("reserve-inventory")
    .setParent(parentContext)
    .startSpan();
try (Scope scope = child.makeCurrent()) {
    callInventoryService();
} finally {
    child.end();
}
~~~

setParent() nhận một Context, không nhận trực tiếp Span. Nếu đã có Span cha và muốn tạo Context chứa span đó, có thể dùng span.storeInContext(context) hoặc kích hoạt span rồi lấy Context.current(). Cách thứ hai thường dễ đọc khi phạm vi xử lý đồng bộ; cách thứ nhất hữu ích khi cần xây dựng Context tường minh mà không thay đổi Context hiện tại.

Điểm quan trọng là Context được truyền vào phải chứa đúng SpanContext của parent mong muốn. Nếu truyền Context.root() hoặc Context không có span hợp lệ, span mới sẽ không có parent hợp lệ và trở thành root theo hành vi của SDK.

## Tạo trace mới độc lập với setNoParent()

Trong một số tình huống, công việc mới có liên quan về nghiệp vụ đến request hiện tại nhưng không nên nằm trong cùng trace. Ví dụ:

- Một tác vụ tổng hợp chạy nền sau khi request đã hoàn tất.
- Một batch job xử lý nhiều bản ghi từ nhiều trace khác nhau.
- Một workflow được kích hoạt bởi nhiều sự kiện độc lập.
- Một thao tác kiểm tra hoặc bù trừ cần được quan sát như một đơn vị công việc riêng.

Nếu gọi spanBuilder khi Context hiện tại vẫn chứa một span, span mới mặc định sẽ trở thành con của span đó. Dùng setNoParent() để chủ động bắt đầu trace mới:

~~~java
Span reconciliationSpan = tracer.spanBuilder("nightly-reconciliation")
    .setNoParent()
    .startSpan();

try (Scope scope = reconciliationSpan.makeCurrent()) {
    reconcilePendingOrders();
} finally {
    reconciliationSpan.end();
}
~~~

Ngay cả khi đang ở trong một request có active span, setNoParent() vẫn yêu cầu tạo root span độc lập. Root span nhận Trace ID mới và không kế thừa parent span ID, trace flags hay trace state từ Context hiện tại. Sampler xử lý span này theo chính sách dành cho root span, thay vì quyết định parent-based dựa trên parent của trace cũ.

setNoParent() không có nghĩa là tắt tracing, bỏ export hoặc bỏ sampling. Nó chỉ thay đổi quan hệ parent của span mới. Root span vẫn được sampler đánh giá, được ghi nhận nếu được lấy mẫu và được exporter gửi đi theo cấu hình SDK.

## So sánh setParent() và setNoParent()

| Cách tạo span | Parent được sử dụng | Trace ID | Khi nên dùng |
|---|---|---|---|
| Không gọi phương thức parent | Span trong Context hiện tại nếu có | Theo trace hiện tại; nếu không có parent hợp lệ thì tạo trace mới | Luồng xử lý lồng nhau thông thường |
| setParent(context) | Span trong Context được chỉ định | Kế thừa Trace ID của parent hợp lệ | Nối span về parent đã lưu hoặc Context được truyền qua ranh giới |
| setNoParent() | Không có parent | Tạo Trace ID mới | Bắt đầu trace độc lập, không phụ thuộc Context hiện tại |

Không nên gọi setParent() rồi setNoParent() trên cùng một SpanBuilder như một cách dự phòng. Hãy chọn một chiến lược parent rõ ràng cho từng span để tránh mã khó đọc và phụ thuộc vào thứ tự gọi. Nếu cần parent tường minh, cung cấp Context chứa parent; nếu cần root độc lập, gọi setNoParent().

## Tiếp tục trace từ Context được trích xuất qua mạng

Trong hệ thống phân tán, parent có thể đến từ một dịch vụ khác. Propagator đọc trace context từ header hoặc carrier của giao thức và tạo Context chứa SpanContext từ xa. Khi tạo server span thủ công, truyền Context đã trích xuất vào setParent():

~~~java
Context extractedContext = openTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(Context.root(), requestHeaders, getter);

Span serverSpan = tracer.spanBuilder("GET /orders")
    .setParent(extractedContext)
    .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    handleOrdersRequest();
} finally {
    serverSpan.end();
}
~~~

Trong ví dụ, requestHeaders là carrier chứa header truyền context, còn getter là TextMapGetter tương ứng với kiểu carrier. Với HTTP, W3C Trace Context thường dùng header traceparent và tracestate. Việc trích xuất cần dùng propagator đã cấu hình cho OpenTelemetry instance đang chạy.

Nếu dùng Spring Boot starter hoặc Java Agent đã tự động instrument server framework, instrumentation thường đã trích xuất context và tạo server span. Khi đó, mã nghiệp vụ chỉ cần tạo span con theo Context hiện tại; không nên tự tạo thêm một server span thứ hai cho cùng một request nếu không có chủ đích. Nếu tự viết instrumentation cho server hoặc giao thức riêng, cần bảo đảm chỉ có một nơi chịu trách nhiệm tạo span biên và trích xuất context.

Không nên dùng setNoParent() cho server span chỉ vì không muốn kế thừa một Context mà bạn chưa kiểm tra. Làm vậy sẽ cắt đứt trace xuyên dịch vụ. Trước hết cần xác định header có được truyền, propagator có đọc đúng carrier và Context trích xuất có SpanContext hợp lệ hay không.

## Dùng links khi công việc mới có nhiều nguyên nhân

Parent-child thể hiện một quan hệ cây: một span có tối đa một parent. Nhưng một batch hoặc workflow có thể được kích hoạt bởi nhiều message, nhiều request hoặc nhiều trace khác nhau. Không nên chọn tùy tiện một span làm parent nếu các nguyên nhân đều quan trọng.

Có thể tạo root span mới bằng setNoParent() rồi thêm links đến các SpanContext đã kích hoạt công việc:

~~~java
SpanContext firstMessageContext = firstMessageSpan.getSpanContext();
SpanContext secondMessageContext = secondMessageSpan.getSpanContext();

Span batchSpan = tracer.spanBuilder("process-message-batch")
    .setNoParent()
    .addLink(firstMessageContext)
    .addLink(secondMessageContext)
    .startSpan();

try (Scope scope = batchSpan.makeCurrent()) {
    processBatch();
} finally {
    batchSpan.end();
}
~~~

Span links thể hiện mối liên hệ với các span khác mà không biến chúng thành parent. Batch span vẫn thuộc trace mới; các links giữ thông tin tham chiếu đến các trace nguồn. Cách này phù hợp khi một thao tác có nhiều nguyên nhân hoặc khi không thể biểu diễn quan hệ bằng một cây parent-child duy nhất.

Links không thay thế Context propagation. Nếu một request HTTP chỉ tiếp tục một trace cha, dùng Context được trích xuất và setParent(). Nếu một batch hợp nhất nhiều message độc lập, tạo root span và dùng links để lưu các quan hệ nguồn.

## Parent ảnh hưởng đến sampling như thế nào?

Sampler quyết định một span có được ghi nhận và xuất đi hay không. Với parent-based sampler, quyết định sampling của span con thường dựa trên sampled flag của parent. Khi setParent(context) với parent hợp lệ, span mới tiếp tục quyết định sampling của trace cha theo cấu hình parent-based.

Khi setNoParent(), span mới không kế thừa quyết định sampling của Context hiện tại. Sampler xử lý nó như một root span, thường áp dụng nhánh root sampler đã cấu hình. Điều này có thể khiến một tác vụ nền được lấy mẫu độc lập với request đã tạo ra tác vụ đó.

Không dùng setNoParent() chỉ để cố tăng tỷ lệ trace được giữ lại. Việc tạo root trace mới thay đổi quan hệ nhân quả và có thể làm mất khả năng điều tra xuyên dịch vụ. Hãy cấu hình sampler phù hợp với mục tiêu quan sát; chỉ tách trace khi ranh giới nghiệp vụ hoặc mô hình xử lý thực sự yêu cầu.

## Mẫu xử lý an toàn với try/finally

Mọi span đã start phải được end đúng một lần, kể cả khi có exception. Khi span cần là parent cho thao tác con, hãy mở Scope để đặt span vào Context trong phạm vi cần thiết:

~~~java
Span span = tracer.spanBuilder("calculate-shipping")
    .setParent(parentContext)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    calculateShipping();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Với root span độc lập, thay setParent(parentContext) bằng setNoParent(). Không giữ Scope lâu hơn phạm vi xử lý vì Context hiện tại có thể rò sang công việc khác, đặc biệt trong thread pool hoặc luồng bất đồng bộ. Đóng Scope khôi phục Context trước đó; end() kết thúc vòng đời span.

Nếu tác vụ được chuyển sang executor hoặc callback, hãy capture Context tại nơi khởi tạo công việc và truyền Context đó một cách tường minh, hoặc dùng cơ chế context propagation của thư viện/framework. Không dựa vào việc một ThreadLocal tự động đi theo tác vụ sang thread khác.

## Kiểm thử quan hệ parent và trace độc lập

Có thể dùng InMemorySpanExporter trong kiểm thử để xác minh trace ID và parent span ID mà không cần backend bên ngoài. Ví dụ kiểm tra một span con được gắn parent tường minh:

~~~java
Span parent = tracer.spanBuilder("parent").startSpan();
Context parentContext = parent.storeInContext(Context.root());

Span child = tracer.spanBuilder("child")
    .setParent(parentContext)
    .startSpan();
child.end();
parent.end();

// Lấy các SpanData từ exporter để kiểm tra:
// child.traceId == parent.traceId
// child.parentSpanId == parent.spanId
~~~

Kiểm tra root span độc lập:

~~~java
Span active = tracer.spanBuilder("active-request").startSpan();
try (Scope scope = active.makeCurrent()) {
    Span independent = tracer.spanBuilder("background-task")
        .setNoParent()
        .startSpan();
    independent.end();
} finally {
    active.end();
}

// Khi kiểm tra SpanData:
// independent.traceId khác active.traceId
// independent.parentSpanId là giá trị invalid/root
~~~

Đoạn kiểm tra trên mô tả các điều kiện cần xác nhận; tên API lấy SpanData và exporter phụ thuộc cách test SDK được cấu hình. Ngoài kiểm tra ID, nên xác nhận:

- Span con có đúng parent span ID và trace ID.
- Root span không nhận parent ngoài ý muốn từ Context.current().
- Links chứa đúng SpanContext nguồn khi dùng batch hoặc workflow nhiều nguyên nhân.
- Span được end ngay cả khi thao tác ném exception.
- Context cũ được khôi phục sau khi Scope đóng.
- Sampling và exporter hoạt động đúng với cả trace tiếp tục và trace mới.

## Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Span con xuất hiện thành root | Context không được kích hoạt hoặc không được truyền qua thread/executor | Capture Context và dùng setParent(context), hoặc sửa context propagation |
| Span mới nối nhầm vào request đang chạy | SpanBuilder mặc định lấy Context.current() | Dùng setParent(context) đúng parent hoặc setNoParent() nếu thực sự cần trace mới |
| Trace xuyên dịch vụ bị đứt | Dùng setNoParent() ở biên nhận request hoặc không extract header | Kiểm tra propagator, carrier và Context được trích xuất |
| Background job không có quan hệ với request gốc | Context bị mất khi chuyển sang executor hoặc queue | Truyền Context hoặc SpanContext qua metadata của công việc |
| Batch span có một parent không đại diện cho các message còn lại | Chọn một message làm parent dù batch có nhiều nguồn | Tạo root span bằng setNoParent() và addLink() tới từng nguồn |
| Trace ID khác mong đợi | Context truyền vào không chứa SpanContext hợp lệ hoặc đã chủ động tạo root | Kiểm tra parent context và phương thức parent của SpanBuilder |
| Span tồn tại lâu hoặc Context rò rỉ | Scope không được đóng hoặc span không được end | Dùng try-with-resources cho Scope và finally cho end() |

## Danh sách kiểm tra khi chọn parent

- Xác định span mới là phần tiếp nối của một trace hiện có hay là một công việc độc lập.
- Nếu tiếp nối, xác định đúng Context chứa parent span và dùng setParent(context) khi cần chỉ định tường minh.
- Nếu không gọi phương thức parent, xác nhận Context.current() đang chứa parent mong muốn.
- Nếu tạo trace độc lập, dùng setNoParent() để bỏ qua Context hiện tại.
- Nếu có nhiều nguồn kích hoạt, cân nhắc root span mới cùng links thay vì chọn một parent tùy ý.
- Ở biên dịch vụ, trích xuất W3C Trace Context hoặc propagator tương ứng trước khi tạo server span thủ công.
- Không tạo server span trùng khi Java Agent hoặc Spring Boot instrumentation đã làm việc đó.
- Đóng Scope và kết thúc span đúng vòng đời, kể cả khi có exception.
- Kiểm thử Trace ID, Span ID, parent span ID, links và sampling bằng dữ liệu span thực tế.

setParent(Context) giúp mã Java chỉ định rõ span cha mà một thao tác cần nối vào, đặc biệt hữu ích khi Context được lưu hoặc truyền qua ranh giới bất đồng bộ. setNoParent() tạo root span và trace ID mới, ngay cả khi Context hiện tại đang có một span hoạt động. Dùng parent mặc định cho luồng lồng nhau thông thường, parent tường minh cho luồng cần kiểm soát Context và root độc lập cho công việc có ranh giới riêng. Khi nhiều trace cùng kích hoạt một công việc, links giữ quan hệ nhân quả mà không ép chúng vào một cây parent-child duy nhất.
