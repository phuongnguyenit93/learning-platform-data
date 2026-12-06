# Context: tập giá trị bất biến liên quan đến luồng công việc

Trong OpenTelemetry Java, Context là một tập các giá trị ngữ cảnh gắn với luồng công việc đang được thực hiện. Context thường mang span hiện tại, baggage và các thông tin xuyên suốt nhiều lời gọi như mã tương quan của request. Nhờ Context, instrumentation ở các tầng khác nhau có thể biết thao tác hiện tại thuộc trace nào mà không cần truyền Span qua mọi tham số phương thức.

Context có hai đặc điểm cần hiểu rõ. Thứ nhất, đối tượng Context là bất biến: thêm hoặc thay một giá trị sẽ tạo ra Context mới, không sửa Context cũ. Thứ hai, ứng dụng có thể kích hoạt một Context trong phạm vi thực thi bằng Scope; khi Scope đóng, Context trước đó được khôi phục. Sự kết hợp giữa dữ liệu bất biến và phạm vi kích hoạt có kiểm soát giúp Context phù hợp với xử lý lồng nhau và truyền qua tác vụ bất đồng bộ.

Trong ứng dụng Java/Spring Boot, hiểu đúng Context giúp giữ parent span qua các lời gọi nội bộ, tránh mất trace khi chuyển thread, và phân biệt dữ liệu chỉ dùng trong tiến trình với trace context được truyền qua mạng. Bài này trình bày cấu trúc Context, ContextKey, current/root/with/get, Scope, cách truyền Context qua executor và các ranh giới quan trọng khi tích hợp Spring.

## Context lưu những gì?

Context là một container nhỏ chứa các giá trị được truy cập thông qua khóa có kiểu. OpenTelemetry và instrumentation dùng nó để mang các thông tin cần thiết xuyên suốt một luồng thực thi, ví dụ:

- Span hiện tại, để span mới có thể mặc định kế thừa parent và các lời gọi instrumentation tiếp tục cùng trace.
- Baggage hiện tại, nếu ứng dụng đã thiết lập baggage và propagator hỗ trợ truyền nó.
- Các giá trị ngữ cảnh tùy chỉnh của ứng dụng, chẳng hạn request correlation ID hoặc thông tin phân loại luồng công việc không nhạy cảm.

Context không phải là kho dữ liệu nghiệp vụ, session store hoặc bản sao của toàn bộ request. Chỉ nên đặt vào đó các giá trị nhỏ, ổn định trong phạm vi xử lý và thực sự cần được các tầng khác truy cập. Những dữ liệu lớn, đối tượng mutable, entity nghiệp vụ hoặc dữ liệu nhạy cảm nên được truyền qua cơ chế phù hợp của ứng dụng.

Một Context có thể được hình dung như một tập ánh xạ từ ContextKey sang giá trị:

~~~mermaid
flowchart TD
    A["Context hiện tại"] --> B["Span hiện tại"]
    A --> C["Baggage"]
    A --> D["ContextKey của ứng dụng"]
    D --> E["Request correlation ID"]
    D --> F["Thông tin luồng công việc"]
~~~

Context mang nhiều giá trị cùng lúc. Việc thêm một giá trị tùy chỉnh không làm mất span hiện tại nếu Context mới được tạo từ Context hiện tại; ngược lại, tạo từ Context.root() có chủ đích bắt đầu từ Context rỗng và không kế thừa các giá trị trước đó.

## Context là bất biến

Các phương thức như with() không sửa đối tượng Context đang có. Chúng trả về một Context mới có thêm hoặc thay giá trị tương ứng. Context ban đầu vẫn giữ nguyên:

~~~java
Context original = Context.current();
Context enriched = original.with(REQUEST_ID, "req-8421");

// original vẫn không có giá trị REQUEST_ID mới.
// enriched chứa REQUEST_ID = "req-8421".
~~~

Đặc điểm bất biến có một số lợi ích:

- Có thể giữ một Context để dùng về sau mà không lo một tầng khác sửa trực tiếp dữ liệu của nó.
- Các nhánh xử lý có thể tạo Context riêng từ cùng một Context cha.
- Khi truyền Context sang executor, tác vụ nhận một snapshot của các giá trị tại thời điểm capture.
- Việc lồng Scope có thể khôi phục chính xác Context trước đó khi phạm vi con kết thúc.

Bất biến áp dụng cho cấu trúc ánh xạ của Context, không tự biến các object được lưu bên trong thành immutable. Nếu lưu một object mutable rồi thay đổi object đó ở nơi khác, các Context cùng tham chiếu object vẫn có thể nhìn thấy thay đổi. Vì vậy, nên ưu tiên các giá trị nhỏ, bất biến như String, số hoặc identifier.

## ContextKey: khóa có kiểu cho giá trị ngữ cảnh

ContextKey xác định một loại giá trị trong Context. Khóa có kiểu generic giúp mã nguồn nhận lại đúng kiểu dữ liệu thay vì phải ép kiểu từ một Map không định kiểu.

Ví dụ khai báo một khóa dùng chung trong ứng dụng:

~~~java
private static final ContextKey<String> REQUEST_ID =
    ContextKey.named("app.request_id");
~~~

Sau đó có thể tạo Context mới và đọc lại giá trị:

~~~java
Context context = Context.current()
    .with(REQUEST_ID, "req-8421");

String requestId = context.get(REQUEST_ID);
~~~

Nên khai báo ContextKey dưới dạng hằng static dùng chung cho nơi ghi và nơi đọc. Không tạo một khóa mới mỗi lần cần truy cập cùng một giá trị; dùng cùng một đối tượng khóa giúp các thành phần phối hợp rõ ràng và tránh nhầm lẫn giữa các khóa có mục đích khác nhau.

Đặt tên khóa tùy chỉnh có namespace của ứng dụng, ví dụ app.request_id hoặc app.tenant_tier. Không dùng tên có thể xung đột với quy ước hoặc khóa nội bộ của thư viện. Giá trị trong Context chỉ phục vụ truyền thông tin trong tiến trình; nếu cần đưa một giá trị ra khỏi tiến trình, phải chọn cơ chế propagation và chính sách dữ liệu phù hợp.

## Context.current(), Context.root(), with() và get()

Các API thường dùng có vai trò khác nhau:

| API | Ý nghĩa | Tình huống sử dụng |
|---|---|---|
| Context.current() | Lấy Context đang được kích hoạt trên luồng thực thi hiện tại | Đọc span hoặc giá trị ngữ cảnh mà tầng gọi đã thiết lập |
| Context.root() | Lấy Context gốc, không kế thừa giá trị từ Context hiện tại | Bắt đầu một nhánh ngữ cảnh độc lập có chủ đích |
| context.with(key, value) | Tạo Context mới chứa giá trị được thêm hoặc thay thế | Bổ sung correlation ID hoặc giá trị ngữ cảnh |
| context.get(key) | Đọc giá trị theo ContextKey | Lấy lại giá trị đã được tầng trước đặt vào Context |
| context.makeCurrent() | Kích hoạt Context và trả về Scope để khôi phục Context trước đó | Giới hạn thời gian một Context có hiệu lực |

Nếu không có Context nào được kích hoạt, Context.current() trả về Context gốc theo cơ chế ContextStorage đang dùng. Khi đang ở trong một Scope, Context.current() trả về Context đã được kích hoạt bởi Scope đó.

Ví dụ tạo một Context có correlation ID và kích hoạt nó trong phạm vi xử lý:

~~~java
private static final ContextKey<String> REQUEST_ID =
    ContextKey.named("app.request_id");

public void handleRequest(String requestId) {
    Context requestContext = Context.current()
        .with(REQUEST_ID, requestId);

    try (Scope scope = requestContext.makeCurrent()) {
        processOrder();
        writeAuditLog();
    }
}
~~~

Trong phạm vi Scope, các phương thức được gọi bên trong có thể lấy Context.current() và đọc REQUEST_ID mà không cần nhận requestId như một tham số riêng. Khi Scope đóng, Context trước đó được khôi phục, kể cả khi processOrder() hoặc writeAuditLog() ném exception.

Không nên dùng Context.root() một cách tùy tiện trong middleware hoặc trong một request đang tiếp tục trace. Tạo từ root sẽ loại bỏ các giá trị đang có, bao gồm span hiện tại. Chỉ dùng root khi thật sự muốn bắt đầu một luồng ngữ cảnh độc lập hoặc khi tạo Context ban đầu cho việc extract dữ liệu từ carrier.

## Scope và thời gian Context có hiệu lực

Context là dữ liệu bất biến; Scope quản lý việc Context nào đang là current trong một phạm vi thực thi. Gọi makeCurrent() sẽ kích hoạt Context và trả về Scope. Gọi close() trên Scope khôi phục Context đã active trước đó.

~~~mermaid
sequenceDiagram
    participant A as Luồng xử lý
    participant C as ContextStorage
    A->>C: Context.current() = Context A
    A->>C: Context B.makeCurrent()
    Note over A,C: Scope B đang mở
    A->>C: Context.current() = Context B
    A->>C: Scope B.close()
    A->>C: Context.current() = Context A
~~~

Luôn đóng Scope bằng try-with-resources:

~~~java
Context context = Context.current().with(REQUEST_ID, "req-8421");

try (Scope scope = context.makeCurrent()) {
    callInventoryService();
}
// Context trước đó được khôi phục ở đây.
~~~

Không giữ Scope mở lâu hơn phạm vi cần thiết. Scope thường dựa trên ContextStorage gắn với luồng thực thi hiện tại; để Scope mở qua nhiều tác vụ hoặc đóng sai thứ tự có thể làm rò Context sang phần việc khác. Try-with-resources giúp Scope đóng cả khi có return hoặc exception.

Context có thể được lồng nhau:

~~~java
try (Scope requestScope = requestContext.makeCurrent()) {
    processRequest();

    try (Scope childScope = childContext.makeCurrent()) {
        processChildOperation();
    }

    // Context của requestScope lại là current tại đây.
}
~~~

Khi childScope đóng, Context của requestScope được khôi phục. Khi requestScope đóng, Context có trước requestScope được khôi phục. Thứ tự đóng Scope phải ngược với thứ tự mở.

## Context và Span hiện tại

OpenTelemetry Java lưu Span hiện tại trong Context. Khi một span được kích hoạt bằng makeCurrent(), các lời gọi instrumentation bên dưới có thể lấy Span.current() hoặc đọc Span từ Context.current(). Khi tạo span mới mà không chỉ định parent tường minh, SpanBuilder dùng Context hiện tại để xác định parent.

Ví dụ:

~~~java
Span serverSpan = tracer.spanBuilder("handle-order").startSpan();
try (Scope scope = serverSpan.makeCurrent()) {
    Span current = Span.current();
    Span child = tracer.spanBuilder("load-customer").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        customerRepository.load();
    } finally {
        child.end();
    }
} finally {
    serverSpan.end();
}
~~~

Context không phải SpanContext. SpanContext chỉ chứa thông tin định danh trace/span và các cờ liên quan; Context là container rộng hơn có thể chứa Span cùng các giá trị khác. Khi cần truyền trace qua HTTP hoặc messaging, propagator trích xuất/inject các trường được chuẩn hóa như traceparent, tracestate và baggage. Không serialize toàn bộ Context Java để gửi qua mạng.

## Truyền Context qua executor và thread pool

Trong Java, ContextStorage mặc định thường dựa trên ThreadLocal. Context.current() vì thế gắn với luồng đang chạy. Khi gửi một Runnable sang thread pool, ThreadLocal của thread nhận không tự động mang Context từ thread gửi.

Nếu không truyền Context, span mới được tạo trong Runnable có thể trở thành root hoặc nối nhầm vào Context cũ còn sót lại trên thread nhận. Hãy capture Context tại nơi tạo tác vụ và wrap Runnable bằng Context đó:

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    Span child = tracer.spanBuilder("process-background-task").startSpan();
    try (Scope scope = child.makeCurrent()) {
        processBackgroundTask();
    } finally {
        child.end();
    }
}));
~~~

Context.wrap(Runnable) tạo một Runnable bao quanh tác vụ gốc. Khi tác vụ chạy, Context được capture sẽ được kích hoạt trong lúc thực thi và được khôi phục khi tác vụ kết thúc, kể cả khi có exception.

Có thể truyền Context tường minh vào Callable theo cách tương tự:

~~~java
Context captured = Context.current();

Future<OrderResult> future = executor.submit(
    captured.wrap(() -> orderService.processInBackground())
);
~~~

Điểm quan trọng là capture đúng thời điểm. Nếu cần tác vụ kế thừa request hiện tại, hãy gọi Context.current() và wrap tác vụ trước khi rời khỏi phạm vi Context của request. Nếu wrap sau khi request Scope đã đóng, Context được capture có thể không còn span cha mong muốn.

Không giữ Scope của request mở để chờ thread pool hoàn tất. Hãy truyền Context snapshot qua wrapper; Scope của request và Scope của tác vụ được quản lý độc lập trên từng luồng. Khi dùng framework có instrumentation hoặc cơ chế context propagation riêng, hãy ưu tiên tích hợp được hỗ trợ thay vì tự wrap nhiều lần.

## Context trong CompletableFuture và callback

CompletableFuture có thể thực thi callback trên thread gọi hoặc thread pool khác tùy phương thức và trạng thái future. Không nên giả định callback luôn chạy trên thread đã tạo future.

Ví dụ truyền Context vào tác vụ bất đồng bộ:

~~~java
Context captured = Context.current();

CompletableFuture<Void> result = CompletableFuture.runAsync(
    captured.wrap(() -> {
        Span span = tracer.spanBuilder("generate-invoice").startSpan();
        try (Scope scope = span.makeCurrent()) {
            invoiceService.generate();
        } finally {
            span.end();
        }
    }),
    executor
);
~~~

Context được capture trước khi gửi tác vụ. Khi Runnable chạy, wrapper kích hoạt Context đó, vì vậy span generate-invoice có thể tiếp tục trace đang hoạt động tại thời điểm capture. Nếu tác vụ cần một trace mới độc lập, hãy thiết kế parent của span một cách tường minh thay vì vô tình kế thừa Context.

Với callback không thể wrap trực tiếp, có thể kích hoạt Context trong callback:

~~~java
Context captured = Context.current();

future.whenComplete((value, error) -> {
    try (Scope scope = captured.makeCurrent()) {
        if (error != null) {
            recordFailure(error);
        } else {
            continueWorkflow(value);
        }
    }
});
~~~

Scope đóng ngay sau khi callback hoàn tất và khôi phục Context trước đó trên thread callback. Nếu callback tiếp tục tạo một tác vụ async khác, capture Context trong phạm vi callback đó và truyền tiếp một cách có chủ đích.

## Context trong Spring MVC và Spring WebFlux

Với Spring MVC chạy theo mô hình servlet và thread-per-request, Java Agent hoặc Spring Boot instrumentation có thể tự động tạo server span, kích hoạt Context trong lúc xử lý request và khôi phục Context khi request hoàn tất. Mã nghiệp vụ thường chỉ cần tạo span con hoặc đọc Span.current() trong phạm vi đã được instrument.

Spring WebFlux và các ứng dụng reactive có thể chuyển việc xử lý qua nhiều thread. Reactor có Reactor Context riêng; không nên coi Reactor Context và OpenTelemetry Context là cùng một đối tượng. Instrumentation phù hợp có nhiệm vụ kết nối Context giữa các toán tử reactive và ContextStorage tại thời điểm callback thực thi. Nếu tự tạo operator hoặc scheduler, cần kiểm tra cơ chế context propagation đang được bật và cách tích hợp hiện tại hỗ trợ.

Trước khi tự wrap mọi callback trong một ứng dụng Spring, hãy xác định Java Agent, starter hoặc instrumentation đã làm context propagation cho framework chưa. Việc tự thêm lớp truyền Context trùng lặp có thể làm mã khó hiểu và gây sai phạm vi kích hoạt nếu wrapper được đặt sai thời điểm.

## Context trong tiến trình và propagation qua dịch vụ

Context là đối tượng Java dùng trong tiến trình hiện tại. Nó không tự đi qua HTTP, gRPC, Kafka hoặc message broker. Để tiếp tục trace giữa các dịch vụ, OpenTelemetry dùng TextMapPropagator để inject thông tin cần thiết vào carrier ở phía gửi và extract ở phía nhận.

~~~mermaid
flowchart LR
    A["Context trong service A"] --> B["Propagator inject"]
    B --> C["HTTP headers / message metadata"]
    C --> D["Propagator extract"]
    D --> E["Context mới trong service B"]
~~~

Ở phía gửi, propagator lấy SpanContext và các dữ liệu được cấu hình để ghi vào carrier, ví dụ HTTP headers. Ở phía nhận, propagator đọc carrier và tạo Context mới chứa remote SpanContext. Service B kích hoạt Context trích xuất rồi tạo server/consumer span tiếp nối trace.

Không truyền nguyên object Context qua mạng hoặc lưu Context Java vào database để khôi phục sau này. Nếu cần lưu thông tin tương quan của một tác vụ dài hạn, hãy lưu các trường propagation được hỗ trợ và tuân thủ chính sách bảo mật; khi xử lý lại, extract thành Context mới theo propagator.

## Phân biệt Context và Baggage

Context là container trong tiến trình; Baggage là một tập cặp key-value có thể được truyền qua các ranh giới dịch vụ khi propagator baggage được cấu hình. Baggage thường được lưu trong Context nhưng có API và quy tắc riêng.

| Khái niệm | Mục đích | Tự động truyền qua mạng? |
|---|---|---|
| Context | Mang span hiện tại và các giá trị ngữ cảnh trong tiến trình | Không; cần propagator cho các trường được hỗ trợ |
| SpanContext | Định danh trace/span, trace flags và trace state | Có thể được inject/extract qua Trace Context propagator |
| Baggage | Mang các cặp key-value cần truyền giữa dịch vụ | Có, nếu baggage propagator được bật và cấu hình |
| ContextKey tùy chỉnh | Truy cập giá trị tùy chỉnh trong Context của ứng dụng | Không tự động; phải ánh xạ rõ sang carrier nếu thật sự cần truyền |

Không đưa secret, access token, email, số điện thoại hoặc dữ liệu cá nhân vào Baggage nếu không có thiết kế bảo vệ rõ ràng. Baggage có thể đi qua nhiều dịch vụ và xuất hiện ở các thành phần ngoài phạm vi ban đầu. Với correlation ID, hãy đánh giá xem chỉ cần trong tiến trình hay cần truyền liên dịch vụ; nếu cần truyền, dùng header/propagator phù hợp và xác thực dữ liệu đầu vào.

## Những lỗi thường gặp khi dùng Context

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Span trong thread pool trở thành root | Thread nhận không có Context của thread gửi | Capture Context và dùng Context.wrap(Runnable/Callable) |
| Span nối vào request trước đó | Scope không được đóng hoặc ContextStorage bị dùng sai | Dùng try-with-resources và kiểm tra thứ tự đóng Scope |
| Giá trị custom key không đọc được | Nơi ghi và nơi đọc dùng ContextKey khác nhau hoặc Context chưa được kích hoạt | Dùng một khóa static dùng chung và kiểm tra Context hiện tại |
| Tạo Context mới nhưng nơi khác không thấy giá trị | Chỉ gọi with() nhưng không kích hoạt Context mới hoặc không truyền nó | Gọi makeCurrent() trong phạm vi phù hợp hoặc truyền Context rõ ràng |
| Mất trace khi gọi service khác | Nhầm Context trong tiến trình với propagation qua mạng | Kiểm tra propagator inject/extract và carrier |
| Context bị mất trong WebFlux | Callback chuyển thread nhưng cơ chế Reactor/OpenTelemetry context propagation chưa hoạt động | Kiểm tra instrumentation và tích hợp Reactor |
| Context chứa dữ liệu cũ | Capture Context sai thời điểm hoặc giữ tham chiếu object mutable | Capture tại điểm tạo tác vụ và ưu tiên giá trị bất biến |

## Nguyên tắc thiết kế Context trong ứng dụng Java/Spring Boot

- Dùng Context.current() để đọc Context đang có trong phạm vi thực thi.
- Dùng Context.with() để tạo bản Context mới; nhớ rằng with() không tự kích hoạt Context đó.
- Dùng ContextKey có kiểu và khai báo khóa dùng chung một lần.
- Kích hoạt Context bằng makeCurrent() trong Scope ngắn, rõ ràng và luôn đóng Scope.
- Capture Context trước khi gửi Runnable/Callable sang executor hoặc callback async.
- Không giữ Scope mở qua thread, thời gian chờ hoặc vòng đời request không cần thiết.
- Không dùng Context như kho lưu trữ dữ liệu nghiệp vụ hoặc nơi chứa object lớn/mutable.
- Phân biệt Context, SpanContext và Baggage.
- Dùng propagator để truyền trace context qua HTTP hoặc messaging; không serialize Context Java.
- Kiểm tra instrumentation Spring MVC, WebFlux, Java Agent hoặc starter trước khi tự triển khai context propagation.
- Tránh đưa secret và dữ liệu cá nhân vào Context hoặc Baggage.

Context giúp các tầng trong ứng dụng Java/Spring Boot chia sẻ thông tin liên quan đến cùng một luồng công việc mà không phải truyền từng giá trị qua mọi lời gọi. Tính bất biến giúp tạo các snapshot an toàn; Scope xác định Context nào đang có hiệu lực; Context.wrap giúp truyền snapshot qua tác vụ bất đồng bộ. Khi vượt qua ranh giới dịch vụ, propagator chuyển những trường được hỗ trợ sang carrier và tạo Context mới ở phía nhận. Phân biệt rõ ba cơ chế này giúp trace tiếp tục đúng luồng, tránh rò Context giữa các request và giữ dữ liệu ngữ cảnh ở đúng phạm vi.
